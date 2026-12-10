# Tổng hợp chỉ số theo nhóm và kiểm soát bộ nhớ

## Mục tiêu bài học

Trong module **DATA_QUALITY**, viết một quy tắc Java kiểm tra giá trị đơn lẻ là việc tương đối dễ; nhưng khi cần tổng hợp kết quả cho **hàng triệu bản ghi, hàng nghìn tenant, các cửa sổ thời gian, nhiều nhóm nghiệp vụ và nhiều phiên bản rule**, hệ thống có thể sai số đếm hoặc hết bộ nhớ dù từng predicate đều đúng. Ví dụ, dùng `Collectors.groupingBy(..., toList())` tạo một danh sách toàn bộ bản ghi cho mỗi nhóm; với dữ liệu tăng liên tục, **RAM tăng theo số bản ghi**, không chỉ số nhóm cần báo cáo.

Bài thuộc chương **Triển khai với Java**, chủ đề **“Tổng hợp chỉ số theo nhóm và kiểm soát bộ nhớ”**. Ta xây dựng mô hình **Java 17** sử dụng kiểu khóa nhóm tường minh, bộ đếm có thể hợp nhất, **rule outcomes PASS/FAIL/UNKNOWN/NOT_APPLICABLE**, phân tầng tenant/window/segment, kiểm soát source manifest độc lập và **quality gate**. Tập dữ liệu giả lập 32 đơn hàng giúp kiểm chứng các con số, rồi mở rộng sang cách giới hạn memory, chọn chiến lược spill/external state, xử lý uniqueness, late data, replay và CDC corrections. **PostgreSQL** được dùng để đối chiếu semantics; trọng tâm triển khai của bài vẫn là Java.

Người học có thể:

1. Phân biệt **số bản ghi**, **số lần đánh giá rule**, **số lần vi phạm** và **số logical records bị ảnh hưởng**, cùng mẫu số tương ứng.
2. Viết **grouped aggregation** theo nhiều chiều mà không giữ tất cả event objects trong các `List`.
3. Dùng `record` làm khóa nhóm bất biến, `long`/`Math.addExact` để kiểm tràn số, và kiểm invariants khi merge các bộ đếm.
4. Tách `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, cùng **rule không chạy**, để không cho thiếu evidence biến thành “chất lượng tốt”.
5. Tính chính xác **weighted rule pass rate**, **all-rules-clean record rate** và **source completeness**.
6. Đánh giá bảy rules thuộc sáu chiều dữ liệu; phân biệt hard errors với soft monitoring.
7. Giải thích vì sao **uniqueness** cần state theo business key, prepass/sort/DB unique constraint, không thể xác định từ các counters đã cộng.
8. Ước lượng heap theo **cardinality của group keys**, measurement overhead và peak memory; áp **budget, backpressure, eviction có điều kiện và spill**.
9. Chọn merge strategy an toàn khi xử lý song song hoặc partitioned aggregation; tránh data race, double counting và mất retraction.
10. Thiết kế metrics/tracing, benchmark, golden tests và runbook khi Java job sai mẫu số hoặc OOM.

**Giả định:** Java 17, mã nguồn trong bài là **ví dụ độc lập có thể lưu thành một file Java**. Source manifest, ID, ledger amount, customer reference, policy thresholds và số đo memory đều là **fixture minh họa**; không phải benchmark production hoặc policy tự động hợp lệ cho mọi nghiệp vụ. Các phép so sánh Java/SQL cần được chấp thuận bởi owner của source và rule.

---

## 1. Đặt đúng “grain” trước khi chọn `groupingBy`

Một report “quality 92% của tenant A trong W1” phải nêu rõ **92% của cái gì**:

- **Logical event:** một đơn hàng/phiên bản có business key xác định.
- **Rule observation:** một kết quả áp một rule trên một event đủ điều kiện.
- **Failed finding:** một lần event vi phạm một rule; một event có thể có nhiều findings.
- **Affected event:** một logical event có **ít nhất một** finding trong bộ rules bắt buộc.
- **Eligible population:** những event thuộc phạm vi rule, có thể khác nhau giữa rules.
- **Source population:** những event **đáng lẽ phải có**, phải căn cứ manifest/offset độc lập, không suy từ số event đã vào Java job.
- **Group:** phạm vi tổng hợp, ví dụ `(window_id,tenant_id)` hoặc `(window_id,tenant_id,segment)`.

Ví dụ, một order có `amount=-20` và ledger=100 có **hai lỗi**: số tiền không hợp lệ và sai so với sổ cái. Nếu group giữ `failFindings=2`, nhưng `affectedEvents=1` thì **cả hai số đều đúng**, chỉ trả lời hai câu hỏi khác nhau.

### 1.1. Ba tỷ lệ không được gộp thành một “quality score” tùy tiện

| Metric | Tử số / mẫu số | Ý nghĩa |
| --- | --- | --- |
| **Rule pass share** | PASS rule observations / (PASS+FAIL+UNKNOWN) eligible rule observations | Tỷ phần đã xác minh PASS trong các đơn vị đánh giá rule. |
| **Observed pass rate** | PASS / (PASS+FAIL) | Chỉ trên kết quả đã phân loại, **bỏ UNKNOWN**; không đủ cấp full quality gate nếu thiếu evidence. |
| **All-rules-clean record rate** | Số records thuộc publish scope có đủ required verdicts, không FAIL/UNKNOWN / số logical records thuộc publish scope | Bao nhiêu business records sạch theo toàn bộ bộ rule. |
| **Source completeness** | Số expected IDs được nhận và đối chiếu / số expected IDs từ source manifest | Pipeline có nhận đúng nguồn không? |

Một phép `AVG(perTenantRate)` khác `SUM(pass)/SUM(eligible)` nếu các tenant có denominator khác. **Macro-average** có thể phục vụ mục đích riêng (mỗi tenant một trọng số), nhưng không được dán nhãn “tỷ lệ PASS trên tất cả rule observations”.

### 1.2. Bốn trạng thái verdict và nghĩa của UNKNOWN

| Trạng thái | Eligibility | Đếm vào PASS | Đếm finding |
| --- | --- | --- | --- |
| `PASS` | Có | Có | Không |
| `FAIL` | Có | Không | Có |
| `UNKNOWN` | Có nhưng thiếu nguồn truth/evidence để xác minh | Không | **Không phải FAIL đã xác minh** |
| `NOT_APPLICABLE` | Không | Không | Không |

**NOT_EVALUATED** còn nguy hiểm hơn: một rule đáng lẽ chạy nhưng không sinh bất cứ verdict nào. Không phát hiện nó bằng `Map<Rule,Counter>` sinh từ **chính các rule đã chạy**; phải có **expected rule assignment/manifest** độc lập và kiểm coverage theo từng event×rule.

### 1.3. Mô hình cộng dồn an toàn

Nếu không có duplicate result rows, mỗi event có đúng một outcome cho mỗi required rule:

\[
N_{\mathrm{outcomes}}
=N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}
+N_{\mathrm{UNKNOWN}}+N_{\mathrm{NA}}.
\]

Đồng thời:

\[
N_{\mathrm{eligible\ observations}}
=N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}+N_{\mathrm{UNKNOWN}}.
\]

Một group có `eligible=0` phải trả **NO_ELIGIBLE/NULL rate**, không là PASS 100%. Nếu source manifest chưa final, dù nhóm hiện tại có 0 FAIL cũng không được gọi dữ liệu đủ tốt.

Với một group gồm \(N\) business records thuộc publish scope và \(A\) unique affected IDs (có ít nhất một FAIL), **không** suy `clean=N-A` nếu còn UNKNOWN hoặc required rules chưa chạy. Chỉ suy được khi **đã xác nhận mọi record có đủ verdicts, không UNKNOWN**.

---

## 2. Mô hình 32 events để kiểm chứng grouped aggregation

### 2.1. Phân nhóm và eligibility

Fixture tạo **32 logical orders** với hai kỳ W1/W2 và hai tenant A/B. Mỗi cặp `(window,tenant)` chứa **8 event IDs**. Mã số lẻ đến từ kênh `API`, mã số chẵn đến từ `BATCH`. Một event bị `CANCELLED` ở cuối mỗi nhóm (n=8,16,24,32).

| Window | Tenant | n trong fixture | Tổng event | SETTLED | CANCELLED | Phân theo segment |
| --- | --- | --- | ---: | ---: | ---: | --- |
| W1 | A | 1–8 | **8** | **7** | **1** | API4 + BATCH4 |
| W1 | B | 9–16 | **8** | **7** | **1** | API4 + BATCH4 |
| W2 | A | 17–24 | **8** | **7** | **1** | API4 + BATCH4 |
| W2 | B | 25–32 | **8** | **7** | **1** | API4 + BATCH4 |
| **Tổng** | | 1–32 | **32** | **28** | **4** | API16 + BATCH16 |

Bảy rule bên dưới chỉ áp dụng cho **SETTLED** theo hợp đồng fixture. Những order CANCELLED vẫn phải có source/identity controls riêng trong hệ thật; không suy chúng luôn miễn trừ chất lượng.

### 2.2. Bảy rules, sáu chiều chất lượng

| Rule | Chiều | Điều kiện áp dụng | FAIL khi | Criticality |
| --- | --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | Completeness | SETTLED | customer_id NULL/blank | P1 |
| `AMOUNT_POSITIVE` | Validity | SETTLED | amount NULL hoặc ≤0 | **P0 hard** |
| `CURRENCY_ALLOWED` | Validity | SETTLED | currency NULL hoặc ngoài VND/USD | P1 |
| `LEDGER_MATCH` | Accuracy | SETTLED, ledger truth final | amount khác ledger_amount | **P0 hard** |
| `CUSTOMER_FK` | Consistency | SETTLED và customer_id hiện diện | Parent không tồn tại trong master theo tenant/event-time | P1 |
| `ORDER_KEY_UNIQUE` | Uniqueness | SETTLED | business order key trùng namespace window/tenant | P1 |
| `RECEIVED_ON_TIME` | Timeliness | SETTLED, event/received timestamps có evidence | received_at > event_time + 10 phút | P1 |

`CUSTOMER_FK` trả NOT_APPLICABLE cho SETTLED thiếu customer_id vì **không có khóa để tra parent**, trong khi `CUSTOMER_REQUIRED` trả FAIL. Nếu reference master chưa finalized, với key hiện diện nó phải trả UNKNOWN, không tự tạo FAIL/PASS. Ledger thiếu truth cũng phải UNKNOWN thay vì mặc định amount correct.

### 2.3. Source data có chủ đích các trường hợp lỗi

| Trường hợp | Event IDs | Số FAIL observations |
| --- | --- | ---: |
| Thiếu customer ID | E003, E012, E019, E027 | **4** |
| Amount ≤0 | E005, E014, E022, E030 | **4** |
| Currency không hợp lệ | E007, E015, E026 | **3** |
| Amount khác ledger | E005, E010, E014, E022, E029, E030 | **6** |
| Customer reference sai | E011, E021, E028 | **3** |
| Business key trùng | E001/E002, E013/E014, E025/E026 | **6** (3 duplicate groups) |
| Đến muộn quá 10 phút | E004, E018, E031 | **3** |
| **Tổng** | | **29 rule findings** |

Một số event xuất hiện ở **nhiều nhóm lỗi**: E005, E014, E022, E030 đồng thời amount-invalid và ledger-mismatch; E014 còn có duplicate; E026 trùng key và sai currency. Vì vậy **29 findings trên 23 distinct affected event IDs**. Có **5 SETTLED events** hoàn toàn sạch theo bảy rules: **E006, E009, E017, E020, E023**.

### 2.4. Các tổng dự kiến để tự đối chiếu

| Mục | Kết quả |
| --- | ---: |
| Source logical events | **32** |
| SETTLED / CANCELLED | **28 / 4** |
| Số rule families | **7** |
| Rule verdict rows | **32×7=224** |
| NOT_APPLICABLE | **32** (28 do 4 CANCELLED ×7, thêm 4 FK thiếu ID) |
| Eligible rule observations | **192** |
| PASS | **163** |
| FAIL / findings | **29** |
| UNKNOWN | **0** |
| Distinct affected SETTLED events | **23** |
| All-rules-clean SETTLED events | **5** |
| Hard-rule finding occurrences | **10** |

Từ đó:

\[
\text{Rule-observation verified PASS share}
=\frac{163}{192}\times100\%\approx84{,}90\%.
\]

\[
\text{All-rules-clean record rate}
=\frac{5}{28}\times100\%\approx17{,}86\%.
\]

Hai số không mâu thuẫn: **một record có thể PASS nhiều rule nhưng FAIL một hoặc nhiều rule khác**.

### 2.5. Kỳ vọng theo window × tenant

| Window/Tenant | Source | Eligible rule outcomes | PASS | FAIL | N/A | Distinct affected | Clean SETTLED | P0 findings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **W1/A** | 8 | 48 | **41** | **7** | 8 | **6** | **1** | **2** |
| **W1/B** | 8 | 48 | **40** | **8** | 8 | **6** | **1** | **3** |
| **W2/A** | 8 | 48 | **43** | **5** | 8 | **4** | **3** | **2** |
| **W2/B** | 8 | 48 | **39** | **9** | 8 | **7** | **0** | **3** |
| **Tổng** | **32** | **192** | **163** | **29** | **32** | **23** | **5** | **10** |

Trong mỗi scope có **7 SETTLED**, mỗi SETTLED luôn eligible cho 6 rules, và chỉ **6/7** eligible cho FK vì đúng một SETTLED thiếu customer ID: `7×6+6=48`. Một CANCELLED tạo 7 N/A, một missing customer tạo thêm FK N/A: **8 N/A trên 56 verdict rows mỗi scope**.

### 2.6. Tách segment API và BATCH để phát hiện mix shift

| Segment | Source | SETTLED | Eligible rule observations | PASS | FAIL | N/A | Verified PASS share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **API** (n lẻ) | **16** | **16** | **109** | **95** | **14** | **3** | **87,16%** |
| **BATCH** (n chẵn) | **16** | **12** | **83** | **68** | **15** | **29** | **81,93%** |
| **Tổng** | **32** | **28** | **192** | **163** | **29** | **32** | **84,90%** |

API có 16 SETTLED và 3 record thiếu customer_id nên FK eligible=13: `16×6+13=109`. BATCH có 12 SETTLED và một record thiếu customer_id: `12×6+11=83`. Chỉ lấy trung bình `(87,16+81,93)/2=84,545%` **không phải** population pass rate 84,90% vì hai segment có mẫu số khác.

---

## 3. Từ `groupingBy(toList())` đến bộ đếm cộng dồn

### 3.1. Cách viết dễ hết bộ nhớ

~~~java
// Ví dụ thiết kế không phù hợp với nguồn rất lớn:
Map<String,List<Order>> byTenant = orders.stream()
    .collect(Collectors.groupingBy(Order::tenant));

// Mọi Order của mỗi tenant vẫn bị giữ trong heap.
// Nếu orders đã là List lớn, bạn giữ cả List nguồn
// lẫn các List tham chiếu, tăng object overhead.
~~~

Những nguồn tăng liên tục khiến `toList()` giữ **O(N) tham chiếu** tới các records, trong khi yêu cầu nghiệp vụ chỉ cần **counter theo số group keys**. Nếu mỗi record có payload JSON lớn, việc giữ bản ghi còn có thể làm sống lâu object graph của payload, tăng GC.

Không nên dùng `parallelStream().collect(groupingBy(toList()))` để giải quyết vấn đề; xử lý song song không làm dữ liệu biến mất khỏi heap và có thể tăng allocation/merge overhead.

### 3.2. Thay bằng accumulator theo khóa nhóm

~~~java
record GroupKey(
    String windowId,String tenantId
) {}

final class CountAccumulator {
    long total;
    long settled;
    long pass;
    long fail;
    long unknown;
    long notApplicable;

    void onEvent(boolean eligible) {
        total = Math.addExact(total,1);
        if (eligible) settled = Math.addExact(settled,1);
    }

    void onVerdict(Verdict verdict) {
        switch (verdict) {
            case PASS ->
                pass = Math.addExact(pass,1);
            case FAIL ->
                fail = Math.addExact(fail,1);
            case UNKNOWN ->
                unknown = Math.addExact(unknown,1);
            case NOT_APPLICABLE ->
                notApplicable = Math.addExact(
                    notApplicable,1
                );
        }
    }
}

// Dùng một bộ đếm cho mỗi group key, không giữ List<Order>.
Map<GroupKey,CountAccumulator> metrics = new HashMap<>();
GroupKey key = new GroupKey(order.window(),order.tenant());
metrics.computeIfAbsent(
    key,ignored->new CountAccumulator()
).onEvent(order.isSettled());
~~~

`CountAccumulator` có thể nhận tất cả verdicts và tổng hợp theo `(window,tenant)`. Tuy nhiên **không được** tăng `affectedEvents` mỗi lần rule FAIL: một event có nhiều FAIL. Phải tính **record-level flag** sau khi đánh giá đủ required rules của event, rồi tăng `affectedEvents` **một lần**.

### 3.3. Cardinality quyết định kích thước Map

Với `G` distinct group keys, dạng Map→Counter thường giữ O(G) state, **không phải O(N)** nếu mỗi event được xử lý rồi bỏ. Nhưng khi key là `(event_id,rule_id)` hoặc phân nhóm theo email/timestamp millisecond, `G≈N`, nên **Map vẫn có thể tăng gần bằng toàn bộ dữ liệu**. Khóa phải được chọn theo metric contract, không lấy bất kỳ field sẵn có nào làm dimension.

Cần có hai ngưỡng:

- **Logical group budget:** số group keys được chấp nhận theo hợp đồng business và policy (tenant/window/segment combinations).
- **Heap budget:** memory đo từ runtime, gồm key strings, entries, object headers, bảng băm, transient objects, queues, GC overhead và event iterator.

Giới hạn mỗi nhóm có bao nhiêu records **không** giới hạn tổng state nếu số group keys không giới hạn. Ngược lại, giới hạn 100 groups không bảo đảm đủ khi một group chứa quá nhiều **key-frequency state** để kiểm uniqueness.

### 3.4. Immutable keys và mutable values

Java `record GroupKey` có `equals/hashCode` theo trường, phù hợp làm key Map nếu các trường thực sự ổn định. Đừng dùng mutable `List` hoặc object có fields thay đổi sau khi insert làm key: `hashCode` đổi gây lookup thất bại. Accumulator value có thể mutable khi aggregation theo luồng tuần tự; nếu chạy song song, phải dùng **thread-confined maps + merge**, `ConcurrentHashMap` với compound operations atomic đúng, hoặc synchronization, không chia sẻ một accumulator không thread-safe rồi hy vọng kết quả đúng.

### 3.5. Kết hợp nhiều trục mà không tạo tích Descartes vô hạn

Một bộ report thường cần các cấp:

- `(window,tenant)`: 4 groups trong fixture.
- `(window,tenant,segment)`: 8 groups.
- `(window,tenant,rule_id)`: 4×7=28 rule metrics.
- `(window)`: 2 groups, tính từ số đếm raw hoặc merge các group child.
- `(all)`: 1 group.

Không tạo tổ hợp mọi giá trị nhãn động nếu không cần. Đặc biệt **không dùng event_id/customer_id/source_record_ref làm metric label**, vừa tăng cardinality vừa có nguy cơ lộ PII qua telemetry. Các nhãn từ nguồn cần allowlist, normalization và rate limits.

---

## 4. Kiến trúc xử lý chính xác và có kiểm soát bộ nhớ

~~~mermaid
flowchart TD
    A["Independent source manifest / expected keys"] --> B["Snapshot identity and dedup/version check"]
    S["Replayable source events"] --> B
    B --> C["Prepass uniqueness group state or DB index"]
    C --> D["Stream each logical event and rule outcomes"]
    D --> E["Record-level flags once per event"]
    E --> F["Bounded group + rule accumulators"]
    E --> G["Optional bounded triage sample"]
    F --> H["Raw counters and denominator reconciliation"]
    G --> I["Investigation only, not population counts"]
    A --> H
    H --> J{"Rule coverage / memory / source evidence valid?"}
    J -->|No| K["HOLD_EVIDENCE / spill or rebuild"]
    J -->|Yes| L{"Verified hard-rule failures?"}
    L -->|Yes| M["BLOCK_PUBLISH"]
    L -->|No| N["Soft-failure/quarantine policy"]
    N --> O["Controlled release and audit"]
~~~

### 4.1. Vì sao xử lý uniqueness thành một công đoạn riêng?

Các rule như `AMOUNT_POSITIVE` hoặc `CUSTOMER_REQUIRED` có thể đánh giá **mỗi event riêng lẻ** với bộ nhớ O(1) cho predicate. Nhưng `ORDER_KEY_UNIQUE` phụ thuộc **các event khác trong cùng namespace**. Nếu đọc E001, chưa biết E002 cũng mang key trùng, việc trả PASS ngay cho E001 sẽ sai. Có ba mô hình đúng:

1. **Hai lượt đọc (two-pass)**: lượt 1 đếm `(snapshot,tenant,window,business_key)`; lượt 2 phát verdict cho từng event theo group sizes.
2. **External indexed state**: dùng DB unique constraint, RocksDB/state store hoặc key-value store đã có cơ chế revision/retraction, truy vấn group membership mà không giữ tất cả keys trong JVM heap.
3. **External sorting/partitioning**: sort/partition theo business key, duy trì group state tại thời điểm đọc; với order đúng, có thể phát verdict sau khi group đóng.

Không được nói một map đếm `(window,tenant)` là đủ để kết luận uniqueness. Nếu prepass dùng `HashMap<business_key, count>`, bộ nhớ của bước này vẫn **O(K)** với `K` là số business keys khác nhau; nếu K quá lớn phải dùng external state/sort hoặc spill.

### 4.2. Để bộ nhớ thực sự có giới hạn

- **Đọc record một lần mỗi lượt**, không lưu toàn bộ event objects trong một `List`.
- **Đặt budget số group keys**, áp dụng trên `computeIfAbsent` và có đường fallback khi vượt.
- **Giới hạn số sample events**, ví dụ top-K theo severity bằng heap cỡ K; không giữ toàn bộ findings trong sample buffer.
- **Externalize uniqueness/reference state** nếu không thể giới hạn trong heap.
- **Flush/evict** chỉ khi window đã thực sự final theo source manifest + watermark + correction policy.
- **Snapshot/revision/CDC** cần state cập nhật có retraction, không chỉ cộng thêm FAIL mới.
- **Backpressure** theo input rate, map cardinality, heap occupancy và downstream write throughput.
- **Persist intermediate counters** bằng transaction/outbox nếu spill hoặc chạy lại; không xóa state trước khi commit.
- **Kiểm source coverage**, rule coverage và exact identity parity khi tổng hợp xong.

### 4.3. Bằng chứng phải được giữ tách khỏi counters

Nếu report chỉ lưu `pass=163` và `fail=29`, nó chưa thể chỉ ra IDs lỗi hoặc correction path. Bài này tập trung **RAM của Java metric aggregator**: luồng findings đầy đủ có thể đi vào **persistent evidence sink** như DB/table/outbox có identity+version; bộ đếm theo group và **mẫu lỗi bounded** mới ở heap. Không hiểu “không giữ findings trong RAM” là “bỏ findings khỏi hệ thống”.

## 5. Java 17: chương trình tổng hợp theo nhóm và phát hiện state vượt budget

Chương trình này tự sinh nguồn theo fixture ở phần 2, không phụ thuộc JDBC, Spring hay các thư viện bên ngoài. **Luồng tổng hợp chính** không giữ `List<Event>`; mỗi event đi qua bộ đánh giá một lần. Riêng uniqueness có một **prepass trên cùng nguồn có thể đọc lại**, sử dụng `Map<UniqueKey,Long>` cho 25 business keys trong fixture. Nếu dataset thật có quá nhiều business keys, hãy **thay prepass in-heap bằng external index/sort/state store**, không tăng giới hạn heap vô điều kiện.

**Một ngoại lệ có chủ đích:** mã nguồn giữ một tập expected event IDs nhỏ trong bộ nhớ để tự kiểm nghiệm đủ 32 source IDs. Đây là **fixture verifier O(N)**, *không* phải chiến lược kiểm manifest trên tỷ bản ghi. Với dữ liệu lớn, exact identity reconciliation phải làm theo phân vùng ở nguồn có thẩm quyền hoặc external key store. Mục tiêu O(G) ở đây áp dụng cho **metric aggregation**, không tự khẳng định mọi stage trong pipeline đều O(G).

### 5.1. Mã Java 17 đầy đủ

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Supplier;

public class BoundedGroupedDataQuality {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    enum Rule {
        CUSTOMER_REQUIRED(false),
        AMOUNT_POSITIVE(true),
        CURRENCY_ALLOWED(false),
        LEDGER_MATCH(true),
        CUSTOMER_FK(false),
        ORDER_KEY_UNIQUE(false),
        RECEIVED_ON_TIME(false);

        private final boolean hard;
        Rule(boolean hard) {
            this.hard = hard;
        }
        boolean hard() {
            return hard;
        }
    }

    record Event(
        int n,String id,String window,String tenant,
        String segment,String status,String customerId,
        BigDecimal amount,BigDecimal ledger,
        String currency,String businessKey,
        Instant eventAt,Instant receivedAt
    ) {
        boolean settled() {
            return "SETTLED".equals(status);
        }
    }

    record Scope(String window,String tenant) {}

    record SegmentScope(Scope scope,String segment) {}

    record RuleScope(Scope scope,Rule rule) {}

    record UniqueKey(
        String window,String tenant,String businessKey
    ) {}

    record Outcome(Verdict verdict,String reasonCode) {}

    record Problem(
        String eventId,boolean hasHard,
        int findingCount,List<String> reasonRuleIds
    ) {}

    interface FindingSink {
        void emit(Event source,Rule rule,String reason);
    }

    static final int MAX_SCOPES=64;
    static final int MAX_SEGMENT_SCOPES=128;
    static final int MAX_RULE_SCOPES=512;
    static final int MAX_UNIQUE_KEYS=1000;
    static final int SAMPLE_LIMIT_PER_SCOPE=2;

    // Duyệt theo severity và số findings:
    // comparator trả phần tử TỆ HƠN đứng trước trong heap.
    static final Comparator<Problem> WORST_FIRST =
        Comparator.comparing(Problem::hasHard)
            .thenComparingInt(Problem::findingCount)
            .thenComparing(
                Problem::eventId,
                Comparator.reverseOrder()
            );

    static void require(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static long increment(long value) {
        return Math.addExact(value,1L);
    }

    static <K,V> V getOrCreate(
        Map<K,V> map,K key,int maxGroups,
        Supplier<V> factory
    ) {
        V value=map.get(key);
        if (value!=null) return value;
        if (map.size()>=maxGroups) {
            throw new IllegalStateException(
                "GROUP_CARDINALITY_LIMIT"
            );
        }
        return map.computeIfAbsent(key,k->factory.get());
    }

    static class Counts {
        long pass,fail,unknown,na;

        void add(Verdict verdict) {
            switch (verdict) {
                case PASS -> pass=increment(pass);
                case FAIL -> fail=increment(fail);
                case UNKNOWN -> unknown=increment(unknown);
                case NOT_APPLICABLE -> na=increment(na);
            }
        }

        long eligible() {
            return Math.addExact(
                Math.addExact(pass,fail),unknown
            );
        }

        long total() {
            return Math.addExact(eligible(),na);
        }

        void merge(Counts other) {
            pass=Math.addExact(pass,other.pass);
            fail=Math.addExact(fail,other.fail);
            unknown=Math.addExact(
                unknown,other.unknown
            );
            na=Math.addExact(na,other.na);
        }
    }

    static final class ScopeCounts extends Counts {
        long sourceEvents,settledEvents;
        long affectedEvents,cleanEvents,hardFindings;

        void onSource(Event e) {
            sourceEvents=increment(sourceEvents);
            if (e.settled()) {
                settledEvents=increment(settledEvents);
            }
        }

        void onEventResult(
            Event e,boolean hasFail,
            boolean hasUnknown,long hardCount
        ) {
            if (!e.settled()) return;
            if (hasFail) {
                affectedEvents=increment(affectedEvents);
            }
            if (!hasFail && !hasUnknown) {
                cleanEvents=increment(cleanEvents);
            }
            hardFindings=Math.addExact(
                hardFindings,hardCount
            );
        }

        void merge(ScopeCounts other) {
            super.merge(other);
            sourceEvents=Math.addExact(
                sourceEvents,other.sourceEvents
            );
            settledEvents=Math.addExact(
                settledEvents,other.settledEvents
            );
            affectedEvents=Math.addExact(
                affectedEvents,other.affectedEvents
            );
            cleanEvents=Math.addExact(
                cleanEvents,other.cleanEvents
            );
            hardFindings=Math.addExact(
                hardFindings,other.hardFindings
            );
        }
    }

    // "Nguồn manifest" được khai báo riêng, KHÔNG
    // dựng bằng cách đếm events đã đọc.
    static Map<Scope,Set<String>> manifest() {
        Map<Scope,Set<String>> expected=new HashMap<>();
        expected.put(
            new Scope("W1","A"),
            Set.of(
                "E001","E002","E003","E004",
                "E005","E006","E007","E008"
            )
        );
        expected.put(
            new Scope("W1","B"),
            Set.of(
                "E009","E010","E011","E012",
                "E013","E014","E015","E016"
            )
        );
        expected.put(
            new Scope("W2","A"),
            Set.of(
                "E017","E018","E019","E020",
                "E021","E022","E023","E024"
            )
        );
        expected.put(
            new Scope("W2","B"),
            Set.of(
                "E025","E026","E027","E028",
                "E029","E030","E031","E032"
            )
        );
        return Map.copyOf(expected);
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static Event event(int n) {
        String window=n<=16 ? "W1" : "W2";
        String tenant=(n<=8 || n>=17 && n<=24)
            ? "A" : "B";
        String segment=n%2==1 ? "API" : "BATCH";
        String status=Set.of(8,16,24,32).contains(n)
            ? "CANCELLED" : "SETTLED";
        String id=String.format(
            Locale.ROOT,"E%03d",n
        );

        String customerId=
            Set.of(3,12,19,27).contains(n)
                ? null
                : n==11 ? "B999"
                : n==21 ? "A999"
                : n==28 ? "B999"
                : tenant.equals("A") ? "A001" : "B001";

        BigDecimal amount=
            n==5 ? money("-20.00")
            : n==14 || n==30 ? money("0.00")
            : n==22 ? money("-10.00")
            : n==10 ? money("90.00")
            : n==29 ? money("110.00")
            : money("100.00");

        String currency=
            n==7 ? "XXX"
            : n==15 ? null
            : n==26 ? "EUR"
            : "VND";

        String businessKey=
            n==1 || n==2 ? "DUP-W1-A"
            : n==13 || n==14 ? "DUP-W1-B"
            : n==25 || n==26 ? "DUP-W2-B"
            : "ORD-"+id;

        String date=window.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        Instant eventAt=Instant.parse(
            date+"T02:00:00Z"
        );
        String receiveTime=
            n==4 ? "02:17:00Z"
            : n==18 ? "02:13:00Z"
            : n==31 ? "02:25:00Z"
            : "02:06:00Z";

        return new Event(
            n,id,window,tenant,segment,status,
            customerId,amount,money("100.00"),
            currency,businessKey,eventAt,
            Instant.parse(date+"T"+receiveTime)
        );
    }

    // Dòng nguồn có thể đọc lại hai lần trong fixture.
    // Production cần replayable source snapshot, hoặc
    // external sort/state để dùng 2-pass.
    static void replaySource(
        java.util.function.Consumer<Event> consumer
    ) {
        for (int n=1;n<=32;n++) {
            consumer.accept(event(n));
        }
    }

    static UniqueKey uniqueKey(Event e) {
        return new UniqueKey(
            e.window(),e.tenant(),e.businessKey()
        );
    }

    static Map<UniqueKey,Long> prepassUniqueKeys() {
        Map<UniqueKey,Long> frequencies=new HashMap<>();
        replaySource(e->{
            if (!e.settled()) return;
            UniqueKey key=uniqueKey(e);
            if (!frequencies.containsKey(key)
                && frequencies.size()>=MAX_UNIQUE_KEYS) {
                throw new IllegalStateException(
                    "UNIQUE_STATE_EXCEEDS_HEAP_BUDGET"
                );
            }
            frequencies.merge(
                key,1L,(a,b)->Math.addExact(a,b)
            );
        });
        return frequencies;
    }

    static Outcome outcome(
        Event e,Rule rule,
        Map<UniqueKey,Long> frequencies,
        boolean masterFinal
    ) {
        if (!e.settled()) {
            return new Outcome(
                Verdict.NOT_APPLICABLE,"ORDER_CANCELLED"
            );
        }

        return switch (rule) {
            case CUSTOMER_REQUIRED -> {
                boolean missing=e.customerId()==null
                    || e.customerId().trim().isEmpty();
                yield missing
                    ? new Outcome(
                        Verdict.FAIL,"REQUIRED_ID_MISSING"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case AMOUNT_POSITIVE -> {
                boolean invalid=e.amount()==null
                    || e.amount().signum()<=0;
                yield invalid
                    ? new Outcome(
                        Verdict.FAIL,"AMOUNT_NOT_POSITIVE"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case CURRENCY_ALLOWED -> {
                boolean invalid=e.currency()==null
                    || !Set.of("VND","USD")
                        .contains(e.currency());
                yield invalid
                    ? new Outcome(
                        Verdict.FAIL,"CURRENCY_NOT_ALLOWED"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case LEDGER_MATCH -> {
                if (e.ledger()==null) {
                    yield new Outcome(
                        Verdict.UNKNOWN,
                        "LEDGER_EVIDENCE_MISSING"
                    );
                }
                boolean mismatch=e.amount()==null
                    || e.amount().compareTo(
                        e.ledger()
                    )!=0;
                yield mismatch
                    ? new Outcome(
                        Verdict.FAIL,
                        "AMOUNT_LEDGER_MISMATCH"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case CUSTOMER_FK -> {
                if (e.customerId()==null
                    || e.customerId().trim().isEmpty()) {
                    yield new Outcome(
                        Verdict.NOT_APPLICABLE,
                        "NO_PARENT_KEY_TO_CHECK"
                    );
                }
                if (!masterFinal) {
                    yield new Outcome(
                        Verdict.UNKNOWN,
                        "REFERENCE_NOT_FINAL"
                    );
                }
                boolean valid=e.tenant().equals("A")
                        && "A001".equals(e.customerId())
                    || e.tenant().equals("B")
                        && "B001".equals(e.customerId());
                yield valid
                    ? new Outcome(Verdict.PASS,"CHECK_OK")
                    : new Outcome(
                        Verdict.FAIL,"PARENT_NOT_FOUND"
                    );
            }

            case ORDER_KEY_UNIQUE -> {
                if (e.businessKey()==null) {
                    yield new Outcome(
                        Verdict.FAIL,"ORDER_KEY_MISSING"
                    );
                }
                long members=frequencies.getOrDefault(
                    uniqueKey(e),0L
                );
                yield members>1
                    ? new Outcome(
                        Verdict.FAIL,"DUPLICATE_ORDER_KEY"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case RECEIVED_ON_TIME -> {
                if (e.eventAt()==null
                    || e.receivedAt()==null) {
                    yield new Outcome(
                        Verdict.UNKNOWN,
                        "TIME_EVIDENCE_MISSING"
                    );
                }
                boolean late=e.receivedAt().isAfter(
                    e.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                );
                yield late
                    ? new Outcome(
                        Verdict.FAIL,"SLA_LATE_ARRIVAL"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }
        };
    }

    static void offerSample(
        PriorityQueue<Problem> heap,Problem candidate
    ) {
        if (heap.size()<SAMPLE_LIMIT_PER_SCOPE) {
            heap.offer(candidate);
        } else if (
            WORST_FIRST.compare(candidate,heap.peek())>0
        ) {
            heap.poll();
            heap.offer(candidate);
        }
    }

    static String rate(long pass,long eligible) {
        if (eligible==0) return "N/A";
        return BigDecimal.valueOf(pass)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(eligible),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static ScopeCounts mustFind(
        Map<Scope,ScopeCounts> map,Scope key
    ) {
        ScopeCounts c=map.get(key);
        if (c==null) {
            throw new AssertionError(
                "MISSING_GROUP_"+key
            );
        }
        return c;
    }

    static void expectScope(
        Map<Scope,ScopeCounts> groups,
        Scope key,
        long pass,long fail,long affected,
        long clean,long hard
    ) {
        ScopeCounts c=mustFind(groups,key);
        require(
            c.sourceEvents==8
            && c.settledEvents==7
            && c.pass==pass
            && c.fail==fail
            && c.unknown==0
            && c.na==8
            && c.total()==56
            && c.eligible()==48
            && c.affectedEvents==affected
            && c.cleanEvents==clean
            && c.hardFindings==hard,
            "SCOPE_METRICS_MISMATCH_"+key
        );
    }

    static void expectRule(
        Map<Rule,Counts> counters,Rule rule,
        long pass,long fail,long na
    ) {
        Counts c=counters.get(rule);
        require(
            c!=null && c.pass==pass
            && c.fail==fail && c.unknown==0
            && c.na==na && c.total()==32,
            "RULE_COUNTER_MISMATCH_"+rule
        );
    }

    public static void main(String[] args) {
        Map<Scope,Set<String>> expected=manifest();

        // Fixture verifier: expected IDs nhỏ trong RAM.
        // Với nguồn lớn phải externalize exact ID-set check.
        Map<Scope,Set<String>> unmatched=new HashMap<>();
        expected.forEach(
            (key,ids)->unmatched.put(
                key,new HashSet<>(ids)
            )
        );

        Map<UniqueKey,Long> duplicateSizes=
            prepassUniqueKeys();

        // Chỉ giữ counters, không giữ List<Event> lịch sử.
        Map<Scope,ScopeCounts> byScope=new HashMap<>();
        Map<SegmentScope,ScopeCounts> bySegmentScope=
            new HashMap<>();
        Map<RuleScope,Counts> byRuleScope=new HashMap<>();
        Map<Rule,Counts> byRule=new EnumMap<>(Rule.class);
        Map<Scope,PriorityQueue<Problem>> triage=
            new HashMap<>();

        Counts grand=new Counts();
        ScopeCounts overall=new ScopeCounts();

        // Console output chỉ là DEMO; production phải
        // gửi findings tới durable idempotent evidence sink.
        FindingSink sink=(e,rule,reason)->
            System.out.printf(
                "FINDING %s/%s/%s %s %s%n",
                e.window(),e.tenant(),e.id(),
                rule,reason
            );

        replaySource(e->{
            Scope scope=new Scope(
                e.window(),e.tenant()
            );
            SegmentScope segmentScope=
                new SegmentScope(scope,e.segment());

            Set<String> remaining=unmatched.get(scope);
            require(
                remaining!=null && remaining.remove(e.id()),
                "SOURCE_KEY_MISSING_OR_DUPLICATED"
            );

            ScopeCounts scopeCounts=getOrCreate(
                byScope,scope,MAX_SCOPES,
                ScopeCounts::new
            );
            ScopeCounts segmentCounts=getOrCreate(
                bySegmentScope,segmentScope,
                MAX_SEGMENT_SCOPES,
                ScopeCounts::new
            );

            scopeCounts.onSource(e);
            segmentCounts.onSource(e);
            overall.onSource(e);

            boolean hasFail=false;
            boolean hasUnknown=false;
            long hardCount=0;
            List<String> reasonRules=new ArrayList<>(7);

            for (Rule rule:Rule.values()) {
                Outcome result=outcome(
                    e,rule,duplicateSizes,true
                );
                Verdict verdict=result.verdict();

                scopeCounts.add(verdict);
                segmentCounts.add(verdict);
                grand.add(verdict);
                overall.add(verdict);

                getOrCreate(
                    byRuleScope,new RuleScope(scope,rule),
                    MAX_RULE_SCOPES,Counts::new
                ).add(verdict);

                byRule.computeIfAbsent(
                    rule,k->new Counts()
                ).add(verdict);

                if (verdict==Verdict.FAIL) {
                    hasFail=true;
                    if (rule.hard()) {
                        hardCount=increment(hardCount);
                    }
                    reasonRules.add(rule.name());
                    sink.emit(e,rule,result.reasonCode());
                } else if (verdict==Verdict.UNKNOWN) {
                    hasUnknown=true;
                }
            }

            scopeCounts.onEventResult(
                e,hasFail,hasUnknown,hardCount
            );
            segmentCounts.onEventResult(
                e,hasFail,hasUnknown,hardCount
            );
            overall.onEventResult(
                e,hasFail,hasUnknown,hardCount
            );

            if (hasFail) {
                PriorityQueue<Problem> heap=getOrCreate(
                    triage,scope,MAX_SCOPES,
                    ()->new PriorityQueue<>(WORST_FIRST)
                );
                offerSample(
                    heap,new Problem(
                        e.id(),hardCount>0,
                        reasonRules.size(),
                        List.copyOf(reasonRules)
                    )
                );
            }
        });

        // Không dùng target count thay expected manifest.
        for (Set<String> missing:unmatched.values()) {
            require(
                missing.isEmpty(),
                "EXPECTED_SOURCE_KEYS_NOT_RECEIVED"
            );
        }

        require(
            byScope.size()==4
            && bySegmentScope.size()==8
            && byRuleScope.size()==28
            && duplicateSizes.size()==25,
            "CARDINALITY_FIXTURE_MISMATCH"
        );

        expectScope(
            byScope,new Scope("W1","A"),
            41,7,6,1,2
        );
        expectScope(
            byScope,new Scope("W1","B"),
            40,8,6,1,3
        );
        expectScope(
            byScope,new Scope("W2","A"),
            43,5,4,3,2
        );
        expectScope(
            byScope,new Scope("W2","B"),
            39,9,7,0,3
        );

        expectRule(
            byRule,Rule.CUSTOMER_REQUIRED,24,4,4
        );
        expectRule(
            byRule,Rule.AMOUNT_POSITIVE,24,4,4
        );
        expectRule(
            byRule,Rule.CURRENCY_ALLOWED,25,3,4
        );
        expectRule(
            byRule,Rule.LEDGER_MATCH,22,6,4
        );
        expectRule(
            byRule,Rule.CUSTOMER_FK,21,3,8
        );
        expectRule(
            byRule,Rule.ORDER_KEY_UNIQUE,22,6,4
        );
        expectRule(
            byRule,Rule.RECEIVED_ON_TIME,25,3,4
        );

        require(
            overall.sourceEvents==32
            && overall.settledEvents==28
            && overall.affectedEvents==23
            && overall.cleanEvents==5
            && overall.hardFindings==10,
            "RECORD_METRIC_TOTALS"
        );

        require(
            grand.total()==224
            && grand.pass==163
            && grand.fail==29
            && grand.unknown==0
            && grand.na==32
            && grand.eligible()==192,
            "RULE_OBSERVATION_TOTALS"
        );

        // Phân đoạn API/BATCH tính từ raw additive
        // counters, KHÔNG lấy AVG của phần trăm.
        Map<String,ScopeCounts> bySegment=new TreeMap<>();
        for (Map.Entry<SegmentScope,ScopeCounts> entry
                :bySegmentScope.entrySet()) {
            ScopeCounts c=bySegment.computeIfAbsent(
                entry.getKey().segment(),
                k->new ScopeCounts()
            );
            c.merge(entry.getValue());
        }

        ScopeCounts api=bySegment.get("API");
        ScopeCounts batch=bySegment.get("BATCH");
        require(
            api.sourceEvents==16
            && api.settledEvents==16
            && api.pass==95 && api.fail==14
            && api.na==3 && api.eligible()==109,
            "API_SEGMENT_COUNTS"
        );
        require(
            batch.sourceEvents==16
            && batch.settledEvents==12
            && batch.pass==68 && batch.fail==15
            && batch.na==29 && batch.eligible()==83,
            "BATCH_SEGMENT_COUNTS"
        );

        Map<Scope,List<String>> sampleIds=new HashMap<>();
        for (Map.Entry<Scope,PriorityQueue<Problem>> e
                :triage.entrySet()) {
            List<Problem> sample=new ArrayList<>(
                e.getValue()
            );
            sample.sort(WORST_FIRST.reversed());
            sampleIds.put(
                e.getKey(),
                sample.stream()
                    .map(Problem::eventId).toList()
            );
        }

        require(
            sampleIds.get(
                new Scope("W1","A")
            ).equals(List.of("E005","E001"))
            && sampleIds.get(
                new Scope("W1","B")
            ).equals(List.of("E014","E010"))
            && sampleIds.get(
                new Scope("W2","A")
            ).equals(List.of("E022","E018"))
            && sampleIds.get(
                new Scope("W2","B")
            ).equals(List.of("E030","E029")),
            "BOUNDED_RISK_SAMPLE"
        );

        System.out.printf(
            "SOURCE=%d SETTLED=%d CANCELLED=%d "
            +"SCOPES=%d SEGMENT_SCOPES=%d "
            +"RULE_SCOPES=%d UNIQUE_KEYS=%d%n",
            overall.sourceEvents,overall.settledEvents,
            overall.sourceEvents-overall.settledEvents,
            byScope.size(),bySegmentScope.size(),
            byRuleScope.size(),duplicateSizes.size()
        );

        System.out.printf(
            "VERDICTS=%d PASS=%d FAIL=%d "
            +"UNKNOWN=%d N_A=%d ELIGIBLE=%d "
            +"PASS_SHARE=%s%n",
            grand.total(),grand.pass,grand.fail,
            grand.unknown,grand.na,grand.eligible(),
            rate(grand.pass,grand.eligible())
        );

        System.out.printf(
            "AFFECTED=%d CLEAN=%d HARD=%d "
            +"CLEAN_RATE=%s%n",
            overall.affectedEvents,overall.cleanEvents,
            overall.hardFindings,
            rate(overall.cleanEvents,overall.settledEvents)
        );

        for (Map.Entry<String,ScopeCounts> e
                :bySegment.entrySet()) {
            ScopeCounts c=e.getValue();
            System.out.printf(
                "%s PASS=%d FAIL=%d ELIGIBLE=%d "
                +"RATE=%s%n",
                e.getKey(),c.pass,c.fail,c.eligible(),
                rate(c.pass,c.eligible())
            );
        }

        System.out.println(
            "ALL_BOUNDED_GROUP_FIXTURE_CHECKS_PASS"
        );
    }
}
~~~

### 5.2. Kết quả cần quan sát

Chương trình in **29 dòng `FINDING ...`** chứa các ID giả lập cùng reason code, sau đó là phần tổng hợp:

~~~text
SOURCE=32 SETTLED=28 CANCELLED=4 SCOPES=4 SEGMENT_SCOPES=8 RULE_SCOPES=28 UNIQUE_KEYS=25
VERDICTS=224 PASS=163 FAIL=29 UNKNOWN=0 N_A=32 ELIGIBLE=192 PASS_SHARE=84.90%
AFFECTED=23 CLEAN=5 HARD=10 CLEAN_RATE=17.86%
API PASS=95 FAIL=14 ELIGIBLE=109 RATE=87.16%
BATCH PASS=68 FAIL=15 ELIGIBLE=83 RATE=81.93%
ALL_BOUNDED_GROUP_FIXTURE_CHECKS_PASS
~~~

**Thứ tự các dòng `FINDING`** đến từ nguồn fixture chạy tuần tự và thứ tự enum; không nên coi thứ tự ấy là API contract khi chuyển sang parallel executor. Dòng in `FINDING` chỉ chứng minh luồng **không giữ toàn bộ findings trong RAM**, **không** phải lưu bền: production phải thay `FindingSink` bằng **transactional append-only findings store/outbox** có khóa run–event–rule–version, retry/idempotency và kiểm source/consumer permissions.

### 5.3. Những điểm bảo vệ độ đúng có trong mã

- `Scope`, `SegmentScope`, `RuleScope` và `UniqueKey` đều là immutable Java records.
- `getOrCreate` có **cardinality budget**; vượt budget thì dừng có tín hiệu, không âm thầm bỏ group.
- `Counts` lưu **raw integers**, chỉ tính phần trăm khi xuất báo cáo.
- `Math.addExact` phát hiện tràn `long` thay vì cho counter wrap về âm.
- `onEventResult` ghi `affectedEvents` **một lần sau khi đánh giá hết bảy rules**, không mỗi lần FAIL.
- `ScopeCounts.merge` cộng tất cả counters và event-level counts; merge chỉ hợp lệ với **partitions rời nhau ở logical record grain**.
- `CUSTOMER_FK` phân biệt missing ID (N/A) với authority missing (UNKNOWN).
- `ORDER_KEY_UNIQUE` lấy group size từ **prepass** theo namespace; không đoán dựa trên dòng đến trước.
- `sampleIds` giữ tối đa hai records mỗi scope, ưu tiên hard findings; toàn bộ findings vẫn đi tới sink.
- Fixture `manifest()` là nguồn expected IDs **không tính lại từ observed events**, chống source gap/duplicate trong demo.
- Assertions kiểm **bốn scope, bảy rules, hai segment**, số event sạch, hard findings, key cardinality và sample ranking.

### 5.4. Giới hạn của chương trình minh họa

**Không được suy từ dòng `ALL_BOUNDED_GROUP_FIXTURE_CHECKS_PASS` rằng pipeline production đã được đảm bảo.** Demo giả định:

1. Có một source snapshot có thể replay hai lượt, **không có late arrivals trong lúc chạy**.
2. `manifest()` chứa danh sách 32 IDs trong RAM chỉ để kiểm thử; production phải dùng external expected IDs/checksum có thẩm quyền.
3. Prepass uniqueness `Map<UniqueKey,Long>` chỉ có **25 unique keys**; production có thể có hàng triệu đến tỷ keys.
4. Customer master và ledger truth là giá trị giả định, không truy cập hệ authority thật.
5. Một thread đánh giá các events, không có concurrent modifications hoặc retry.
6. `FindingSink` in console chứ không có transactional commit, source lineage, security hoặc retention.
7. Một missing whole event được phát hiện khi exact manifest verifier còn đủ ID set; không đo ingestion completeness cho partitions không có trong manifest.
8. Java `String.trim()` và SQL `BTRIM` không hoàn toàn giống nhau trên mọi Unicode whitespace; cần golden tests theo normalization contract.
9. Hard quality gate/partial publication chưa được thực thi thành action; bài ở phần sau sẽ đặt decision policy.

Tư duy cần giữ: **bộ nhớ metric aggregator có thể được giới hạn theo G**, nhưng **toàn bộ pipeline** vẫn cần chiến lược dữ liệu bền vững cho source identity, duplicates, references, findings và corrections. Không được chuyển chi phí RAM sang một nơi thiếu kiểm soát rồi gọi là tối ưu.

## 6. PostgreSQL: bộ kiểm chéo có cùng ngữ nghĩa với Java

Ví dụ PostgreSQL dưới đây giúp người học kiểm **kết quả nhóm và tập keys**, không thay thế bài Java. Các bảng là **TEMP VIEW**, chạy trong một session PostgreSQL 14+. Không cần đọc bảng bên ngoài, không có PII hoặc kết nối production.

### 6.1. Sinh 32 logical events từ định nghĩa độc lập

~~~sql
CREATE TEMP VIEW dq_java_source AS
WITH n AS (
    SELECT
        i,
        'E'||LPAD(i::text,3,'0') AS event_id,
        CASE WHEN i<=16 THEN 'W1' ELSE 'W2' END
            AS window_id,
        CASE
            WHEN i BETWEEN 1 AND 8
              OR i BETWEEN 17 AND 24 THEN 'A'
            ELSE 'B'
        END AS tenant_id
    FROM GENERATE_SERIES(1,32) AS x(i)
),
base AS (
    SELECT
        n.*,
        CASE WHEN MOD(i,2)=1
             THEN 'API' ELSE 'BATCH' END AS segment,
        CASE WHEN i IN (8,16,24,32)
             THEN 'CANCELLED' ELSE 'SETTLED'
        END AS order_status,
        CASE WHEN i<=16 THEN DATE '2026-12-09'
             ELSE DATE '2026-12-10'
        END AS event_date
    FROM n
)
SELECT
    b.i,b.event_id,b.window_id,b.tenant_id,
    b.segment,b.order_status,
    CASE
        WHEN b.i IN (3,12,19,27) THEN NULL::text
        WHEN b.i=11 THEN 'B999'
        WHEN b.i=21 THEN 'A999'
        WHEN b.i=28 THEN 'B999'
        WHEN b.tenant_id='A' THEN 'A001'
        ELSE 'B001'
    END AS customer_id,
    CASE
        WHEN b.i=5 THEN -20::numeric
        WHEN b.i IN (14,30) THEN 0::numeric
        WHEN b.i=22 THEN -10::numeric
        WHEN b.i=10 THEN 90::numeric
        WHEN b.i=29 THEN 110::numeric
        ELSE 100::numeric
    END AS amount,
    100::numeric AS ledger_amount,
    CASE
        WHEN b.i=7 THEN 'XXX'
        WHEN b.i=15 THEN NULL::text
        WHEN b.i=26 THEN 'EUR'
        ELSE 'VND'
    END AS currency,
    CASE
        WHEN b.i IN (1,2) THEN 'DUP-W1-A'
        WHEN b.i IN (13,14) THEN 'DUP-W1-B'
        WHEN b.i IN (25,26) THEN 'DUP-W2-B'
        ELSE 'ORD-'||b.event_id
    END AS business_order_key,
    (b.event_date::text||' 09:00:00+07')
        ::timestamptz AS event_time,
    CASE
        WHEN b.i=4 THEN
            TIMESTAMPTZ '2026-12-09 09:17:00+07'
        WHEN b.i=18 THEN
            TIMESTAMPTZ '2026-12-10 09:13:00+07'
        WHEN b.i=31 THEN
            TIMESTAMPTZ '2026-12-10 09:25:00+07'
        ELSE
            (b.event_date::text||' 09:06:00+07')
                ::timestamptz
    END AS received_at
FROM base b;
~~~

### 6.2. Kiểm population theo scope trước khi tính các rule

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS source_events,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) AS settled_events,
    COUNT(*) FILTER (
        WHERE order_status='CANCELLED'
    ) AS cancelled_events
FROM dq_java_source
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    segment,
    COUNT(*) AS events,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) AS settled
FROM dq_java_source
GROUP BY segment
ORDER BY segment;
~~~

Kỳ vọng mỗi scope có `8 source events, 7 SETTLED và 1 CANCELLED`. Segment API gồm **16 events/16 SETTLED**, BATCH gồm **16 events/12 SETTLED**. Trong production, `COUNT(DISTINCT event_id)` phải dùng **composite identity** theo tenant/source/version nếu ID không toàn cục.

### 6.3. Tính feature về uniqueness theo đúng namespace

~~~sql
CREATE TEMP VIEW dq_java_features AS
SELECT
    s.*,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) OVER (
        PARTITION BY
            window_id,tenant_id,business_order_key
    ) AS settled_group_size
FROM dq_java_source s;
~~~

Trong fixture, ba duplicate groups size2. Mỗi group có **hai failed records**, nên `ORDER_KEY_UNIQUE` có **6 FAIL**, không phải **3 FAIL**. Nếu join parent reference tạo fanout **trước** window function, group size có thể bị tăng giả; hãy kiểm source grain và join cardinality.

### 6.4. Đánh giá bảy rules thành dạng dài

~~~sql
CREATE TEMP VIEW dq_java_rule_verdicts AS
SELECT
    s.window_id,s.tenant_id,s.segment,
    s.event_id,s.order_status,
    v.rule_id,v.verdict
FROM dq_java_features s
CROSS JOIN LATERAL (
    VALUES
    (
        'CUSTOMER_REQUIRED'::text,
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'AMOUNT_POSITIVE',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.amount IS NULL OR s.amount<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'CURRENCY_ALLOWED',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.currency IS NULL
              OR s.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'LEDGER_MATCH',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.ledger_amount IS NULL
                THEN 'UNKNOWN'
            WHEN s.amount IS DISTINCT FROM s.ledger_amount
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'CUSTOMER_FK',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN
                (
                    s.tenant_id='A'
                    AND s.customer_id='A001'
                )
              OR (
                    s.tenant_id='B'
                    AND s.customer_id='B001'
                )
                THEN 'PASS'
            ELSE 'FAIL'
        END
    ),
    (
        'ORDER_KEY_UNIQUE',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.business_order_key IS NULL
              OR s.settled_group_size>1
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'RECEIVED_ON_TIME',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.event_time IS NULL
              OR s.received_at IS NULL
                THEN 'UNKNOWN'
            WHEN s.received_at >
                 s.event_time+INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END
    )
) AS v(rule_id,verdict);
~~~

Giả định **customer master cuối cùng được xác minh và ledger truth final** giống Java demo. Nếu evidence chưa final, truy vấn này cần phát UNKNOWN theo rule contract; không chấm FK PASS/FAIL chỉ từ một literal whitelist khi production chưa có authority snapshot.

### 6.5. SQL đối chiếu toàn bộ số đếm

~~~sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na_count
FROM dq_java_rule_verdicts
GROUP BY rule_id
ORDER BY rule_id;

SELECT
    window_id,tenant_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (WHERE verdict='PASS') AS passes,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS failures,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS affected_events,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE verdict='PASS')
        /NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_java_rule_verdicts
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

Kỳ vọng **7 dòng rule metrics**, **4 dòng scope metrics**. Các số phải khớp bảng ở phần 2: **224 verdict rows, 163 PASS, 29 FAIL, 32 N/A, 0 UNKNOWN**; từng scope **56 verdicts và 8 N/A**.

### 6.6. SQL kiểm rule-execution coverage theo expected source IDs

~~~sql
WITH expected_scopes(window_id,tenant_id,expected) AS (
    VALUES
      ('W1'::text,'A'::text,8),
      ('W1','B',8),
      ('W2','A',8),
      ('W2','B',8)
),
source_counts AS (
    SELECT window_id,tenant_id,
           COUNT(*) AS source_rows
    FROM dq_java_source
    GROUP BY window_id,tenant_id
),
outcome_counts AS (
    SELECT window_id,tenant_id,
           COUNT(*) AS outcome_rows
    FROM dq_java_rule_verdicts
    GROUP BY window_id,tenant_id
)
SELECT
    e.window_id,e.tenant_id,e.expected,
    COALESCE(s.source_rows,0) AS source_rows,
    COALESCE(v.outcome_rows,0) AS outcome_rows,
    CASE
        WHEN COALESCE(s.source_rows,0)<>e.expected
            THEN 'BLOCK_SOURCE_COVERAGE'
        WHEN COALESCE(v.outcome_rows,0)<>e.expected*7
            THEN 'HOLD_RULE_EXECUTION'
        ELSE 'COUNTS_RECONCILED'
    END AS state
FROM expected_scopes e
LEFT JOIN source_counts s
  ON s.window_id=e.window_id
 AND s.tenant_id=e.tenant_id
LEFT JOIN outcome_counts v
  ON v.window_id=e.window_id
 AND v.tenant_id=e.tenant_id
ORDER BY e.window_id,e.tenant_id;
~~~

Bốn scopes dự kiến đều `COUNTS_RECONCILED`. Nhưng **count equality chưa chứng minh exact IDs hoặc đúng event×rule keys**: một bản ghi thiếu và một bản ghi thừa có thể bù nhau. Muốn kiểm toán đầy đủ cần independent manifest ID set, exact key-set diffs, version/revision và kiểm uniqueness per event×rule. Source manifest từ `dq_java_source` không được coi là nguồn độc lập.

### 6.7. Dạng group hợp nhất `GROUPING SETS`

~~~sql
SELECT
    CASE WHEN GROUPING(window_id)=1
         THEN '(ALL_WINDOWS)'
         ELSE window_id
    END AS window_scope,
    CASE WHEN GROUPING(tenant_id)=1
         THEN '(ALL_TENANTS)'
         ELSE tenant_id
    END AS tenant_scope,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible_count
FROM dq_java_rule_verdicts
GROUP BY GROUPING SETS (
    (window_id,tenant_id),
    (window_id),
    ()
)
ORDER BY window_scope,tenant_scope;
~~~

Ở grand total: `pass_count=163, fail_count=29, eligible_count=192`. Java `ScopeCounts.merge` chỉ tương đương `GROUPING SETS` khi các phân vùng hợp nhất **không chồng logical event IDs**, rule policy/version giống nhau và không bỏ thiếu rule measurements.

---

## 7. Kích thước bộ nhớ: đếm nhóm và đo runtime chứ không chỉ đo rows

### 7.1. Một mô hình chi phí để ước lượng sơ bộ

Giả sử:

- `N`: số event được xử lý trong một snapshot.
- `G`: số khóa nhóm metric đang sống.
- `K`: số business keys cần state cho uniqueness.
- `R`: số rule IDs/versions được bật ở thời điểm tính.
- `S`: tổng số sample events được giữ trong heap.
- `B`: số event nằm trong input batch/queue cùng lúc.

Một ước lượng bậc lớn cho JVM heap:

\[
M_{\mathrm{heap}}
\approx G \cdot m_{\mathrm{group}}
+K\cdot m_{\mathrm{uniqueness}}
+S\cdot m_{\mathrm{sample}}
+B\cdot m_{\mathrm{event}}
+M_{\mathrm{runtime}}.
\]

`m_group` và `m_uniqueness` **không phải kích cỡ một `long`**. Map entry có hash/node/table, key object, String/byte arrays, alignment/padding, value object, load factor và overhead JVM; còn có temporary allocations, allocator fragmentation và GC headroom.

Ví dụ minh họa đơn giản: nếu giả định **200 byte cho mỗi group state** và có **2.000.000 group keys**, riêng phép nhân tuyến tính đã **400 MB** trước overhead và nhiều bước khác. Đây **không phải con số đã đo bằng JVM** và tuyệt đối không dùng làm capacity commitment. Heap cần benchmark với JDK, compressed oops, GC, key lengths, distribution và implementation thực tế.

### 7.2. Sai lầm đặt budget bằng số event mỗi nhóm

Nếu tenant A có 10 triệu orders và tenant B có 10 đơn, báo cáo **hai bộ đếm** có thể vẫn nhỏ. Ngược lại, nếu mỗi event có một `session_id` khác nhau và ta group theo `session_id`, chỉ vài triệu events cũng có thể tạo vài triệu map entries.

Khi tăng chiều group từ `(window,tenant)` sang `(window,tenant,source,domain,rule,region,device_type,producer_id)`, số nhóm tiềm năng có thể gần **tích** các cardinalities. Thực tế có thể thưa, nhưng việc không biết cardinality trước là **rủi ro tài nguyên**.

**Đo và bảo vệ:**

- `distinct_group_keys_current` và tốc độ tăng.
- `distinct_business_keys_current` của uniqueness state.
- Heap used/committed/max, old-gen occupancy, allocation rate.
- `GC pause p95/p99`, full GC count, safepoint/latency.
- Buffer size, queue depth, spill bytes, off-heap/direct memory.
- Top heavy-hitter groups (skew) và histogram records/group.
- Reference/manifest state size, sample K và write backlog.
- `expected_groups_for_policy` và hạn mức mới được phê duyệt.

### 7.3. Java MemoryMXBean: phép đo thực hiện được

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public class HeapObservation {
    public static void reportHeap(String stage) {
        MemoryUsage heap=ManagementFactory
            .getMemoryMXBean()
            .getHeapMemoryUsage();

        long used=heap.getUsed();
        long committed=heap.getCommitted();
        long max=heap.getMax();

        System.out.printf(
            "%s heap_used=%d heap_committed=%d heap_max=%d%n",
            stage,used,committed,max
        );
    }
}
~~~

**`heap_max=-1` có thể nghĩa max không được xác định** trong một số môi trường, không thực hiện phép chia used/max khi max≤0. Phép đo `used` tại một thời điểm **không phải kích thước chính xác của Map**; GC timing, JIT warmup và buffers ảnh hưởng kết quả. `Runtime.totalMemory()-freeMemory()` cũng chỉ là indicator heap occupancy, không đo toàn bộ RSS, direct buffers, mmap hoặc external state.

**Đừng gọi `System.gc()` thường xuyên để “cố gắng tiết kiệm RAM”**. Nó không sửa O(G)/O(K) state growth và có thể gây độ trễ, throughput kém. Kiểm memory leak bằng heap histogram/profiler và so allocation/retained size theo workload lặp lại.

### 7.4. Budget cần tính với headroom

Một policy minh họa:

- `group_key_limit=500_000` dựa trên data scale dự báo; vượt ngưỡng phải **spill/externalize hoặc HOLD**, không silently drop.
- `max_inflight_batches=8`, `batch_size=1000`; phải tính object và payload per batch.
- `sample_limit_per_scope=2` nhưng số scopes cũng được budget.
- `heap_pressure_soft_threshold=70%`: giảm intake/flush khi còn an toàn.
- `heap_pressure_hard_threshold=85%`: backpressure và đóng scopes/trigger spill có kiểm soát.
- `full_reconcile_cadence` theo độ trọng yếu và state drift.

Các ngưỡng trên chỉ là **ví dụ thiết kế**, không phải threshold tối ưu mặc định. Phải đo trong môi trường thực, tính non-heap memory, GC và scheduler. **Không tiếp tục ingestion khi state rơi vào trạng thái chưa xác minh rồi gắn kết quả PARTIAL như FULL**.

### 7.5. Nhận diện code gây state explosion

| Code pattern | Độ phức tạp memory thường gặp | Vấn đề |
| --- | --- | --- |
| `groupingBy(key,toList())` | O(N) references + data graph | Giữ mọi events. |
| `collect(toMap(eventId,event))` | O(N) | Giữ bản ghi mỗi ID. |
| `stream.distinct()` | O(unique keys) | Cần state để nhớ các khóa đã thấy. |
| `stream.sorted().limit(K)` | Có thể O(N) | `sorted` cần chứa/sắp xếp toàn nguồn trước giới hạn. |
| `PriorityQueue(K)` cập nhật liên tục | O(K) | Bounded top-K, nhưng sample không phải full findings. |
| `groupingBy(key,counting())` | O(G) | Group key cardinality vẫn có thể O(N). |
| `HashMap<businessKey,count>` uniqueness | O(K) | Không phù hợp khi business keys cực lớn mà không spill. |
| `ConcurrentHashMap<Key,LongAdder>` | O(G), nhiều objects | An toàn một số updates nhưng không bảo vệ memory/budget. |
| External sort/partitioned aggregation | RAM giới hạn theo buffers/chunk | Đổi thành IO/latency, phải xử lý retry và dữ liệu skew. |

Đừng thay `List<Event>` bằng `HashMap<EventId,Event>` rồi tuyên bố memory-bounded. Chỉ đổi cấu trúc mà không đổi số object được giữ có thể khiến RAM còn tăng hơn.

---

## 8. Chunking, spill và external state cho dữ liệu lớn

### 8.1. Đọc từng chunk, không tự biến chunk thành bản ghi lâu dài

Mẫu pseudo-Java cho đọc batch:

~~~java
// Pseudocode: repository và Aggregator là interfaces hệ thật.
while (repository.hasNextPage()) {
    List<Event> chunk=repository.nextPage(1_000);
    for (Event e:chunk) {
        aggregator.accept(e);
    }
    // Giải phóng reference chunk sau khi các kết quả
    // đã được flush/commit phù hợp contract.
}
~~~

**Chunking giới hạn B**, không giới hạn `G` hoặc `K`. Nếu `aggregator.accept(e)` thêm một `GroupKey` mới vào Map mỗi lần, Map vẫn tăng vĩnh viễn. Nếu `aggregator` chứa `List<Event>` bên trong, paging không giúp.

Đọc chunk trong DB cần **stable snapshot isolation** hoặc keyset pagination/CDC boundary; `OFFSET/LIMIT` trên bảng đang ghi có thể bỏ qua hoặc lặp bản ghi. Nếu source không replay được, **two-pass uniqueness** phải thay bằng external keyed state hoặc snapshot lưu bền.

### 8.2. Spill đúng nghĩa không làm mất exactness

Một phương án:

1. Chọn **partition function ổn định** trên canonical business group key, ví dụ hash(key) mod P.
2. Chuyển các events/group contributions đến partition owners; bảo đảm **mọi members cần so uniqueness** vào cùng partition.
3. Ghi **immutable spill chunks** kèm source/offset/checksum, áp backpressure nếu disk gần đầy.
4. Sort hoặc aggregate trong từng partition, dùng memory budget được kiểm soát.
5. Ghi partial counters cùng manifest/chunk IDs; nếu retry phải dedup theo chunk identity/sequence.
6. Merge partial counters cho **disjoint source records và cùng rule policy**, kiểm exact population.
7. Khi một key có skew cực lớn, có chiến lược subpartition an toàn cho associative metrics nhưng **không tách uniqueness group rồi tự kết luận độc lập**.
8. Cleanup spill chỉ sau khi outputs, source checkpoints và audit đã commit.

### 8.3. External uniqueness bằng database constraint

Nếu business contract yêu cầu **tối đa một active order key** theo tenant/window, một bảng với unique constraint hiệu lực:

~~~sql
CREATE TEMP TABLE dq_unique_key_state (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    business_order_key text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    PRIMARY KEY (
        window_id,tenant_id,business_order_key
    )
);
~~~

Bảng này minh họa **trạng thái phải có nếu hệ thống không cho phép trùng khóa**; fixture cố ý có duplicate groups nên **không thể insert thẳng cả 32 events** mà vẫn PASS unique constraint. Khi ghi gặp conflict, phải giữ **record gốc và duplicate candidate** trong findings/quarantine; không silently overwrite key rồi đánh dấu dữ liệu hợp lệ.

Nếu dữ liệu cần **phát hiện trùng tồn tại** thay vì ngăn mới, có thể dùng source snapshot query group-by/external state để tính count members. State chỉ lưu một row/key không đủ để báo verdict cho cả **hai thành viên duplicate** nếu không có reverse index.

### 8.4. Khi nào có thể dùng approximate statistics?

Có thể dùng sketch để **profiling ước lượng** số lượng distinct keys ở tập không trọng yếu, nếu có error statement và nguồn kiểm toán độc lập. Nhưng dùng HyperLogLog hoặc Bloom filter làm **bằng chứng không có duplicate P0** là sai: false positives/approximation có thể che/đánh dấu sai business identities. Hard uniqueness cần constraint hoặc exact state/validation theo hợp đồng.

---

## 9. Parallel aggregation: đừng đánh đổi tính đúng lấy throughput

### 9.1. Data race với accumulator mutable

~~~java
Map<Scope,ScopeCounts> shared=new HashMap<>();

// KHÔNG làm vậy với nhiều threads mà thiếu synchronization:
// shared.computeIfAbsent(key,k->new ScopeCounts()).add(PASS);
//
// HashMap không thread-safe; ScopeCounts.add() cũng không
// có atomic compound invariants cho concurrent writers.
~~~

Ngay cả dùng `ConcurrentHashMap` cho map, thao tác tăng `pass` và `fail` trong cùng accumulator có thể bị mất update khi nhiều threads cùng sửa `long`. `LongAdder` giảm contention cho từng counter nhưng không giải quyết **cross-counter snapshot consistency**, missing rule coverage hay memory cardinality.

### 9.2. Cách được ưu tiên: local accumulators rồi merge

~~~java
// Skeleton: mỗi worker sở hữu một Map riêng;
// mỗi logical source event chỉ thuộc một worker.
Map<Scope,ScopeCounts> workerA=new HashMap<>();
Map<Scope,ScopeCounts> workerB=new HashMap<>();

// Sau khi cả hai workers hoàn tất và không còn ghi:
for (Map.Entry<Scope,ScopeCounts> e
        :workerB.entrySet()) {
    workerA.computeIfAbsent(
        e.getKey(),k->new ScopeCounts()
    ).merge(e.getValue());
}
~~~

**Điều kiện đúng:** phân vùng records phải **rời nhau theo business identity/revision**; mọi event×rule verdict được tính đúng một lần. Nếu retry của cùng source event rơi cả hai workers rồi merge, `SUM` các counters sẽ **double count**. Cần dedup hoặc transaction/revision fencing ở trước phần tổng hợp.

### 9.3. Tính chất toán học của bộ đếm

Với các nhóm raw **không trùng records**, một vector bộ đếm:

\[
C=(N_{\mathrm{source}},N_{\mathrm{settled}},
N_{\mathrm{pass}},N_{\mathrm{fail}},
N_{\mathrm{unknown}},N_{\mathrm{NA}},
N_{\mathrm{affected}},N_{\mathrm{clean}},
N_{\mathrm{hard}})
\]

có thể cộng vector từng thành phần: `merge(merge(A,B),C)=merge(A,merge(B,C))` khi không tràn số. Nhưng **không được merge tỷ lệ đã làm tròn** để tính tỷ lệ tổng: phải cộng tử/mẫu raw.

Và **uniqueness verdicts không tự thành phép cộng khi key group bị cắt giữa partitions**. Hai workers mỗi người thấy một `order_key` một lần có thể đều PASS, trong khi global group có size2 phải FAIL cả hai. Cần **prepass global**, key partitioning hoặc shared authoritative state trước khi phát verdict.

### 9.4. Tránh tràn số và sai số floating point

- Một `int` tối đa khoảng 2,1 tỷ; một run dài có thể vượt, nên dùng `long` cho counts.
- `long` cũng có giới hạn; `Math.addExact` buộc lộ tràn thay vì wrap.
- Dùng `BigDecimal` cho tiền và tỷ lệ báo cáo cần rounding xác định, không tự cộng tiền VND/USD.
- `double` dùng cho telemetry không trọng yếu có thể chấp nhận khi công bố sai số, nhưng **không** làm nguồn truth cho money/threshold critical.
- So threshold trên **raw count hoặc exact numeric**, chỉ round khi hiển thị.
- Khi merge partial states, kiểm max count, dấu không âm, `pass+fail+unknown+na=expected observations` và nguồn record identity không bị nhân.

---

## 10. Window lifecycle, watermark và dữ liệu đến muộn

### 10.1. Không thể xóa một group ngay khi có tín hiệu watermark sơ bộ

Giả sử W1 kết thúc 09:00 theo event time và SLA 10 phút, nhưng một event W1 đến muộn hôm sau. Nếu xóa `byScope[W1,A]` ngay khi wall clock sang 09:10, bản correction có thể tạo group W1 mới chưa bao gồm lịch sử: report W1/A có thể bị đếm lại từ 0 và sai.

Cần một **lifecycle có bằng chứng**:

1. Source manifest/partition offsets cho W1 đã final hay chưa?
2. Consumer có chấp nhận late data, backfill, CDC correction đến thời điểm nào?
3. Watermark có là **event-time completeness signal** hay chỉ heuristic?
4. External uniqueness/reference state đã được snapshot bền chưa?
5. Group counters đã persist với source/rule/evaluator versions và checksum chưa?
6. Downstream đã nhận final result và cần restatement nếu window mở lại không?
7. State eviction có tuân thủ retention và replay contract không?

**Eviction giảm memory nhưng không được làm mất khả năng sửa kết quả đúng.** Nếu late event xuất hiện sau eviction, phải **reopen/rebuild từ source snapshot** hoặc update một external state có version; không tạo báo cáo chắp vá.

### 10.2. Ghi snapshot revisions và không viết đè lịch sử

Nên lưu:

| Trường | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| `scope_id` | W1/A | Đơn vị group. |
| `source_snapshot_id` | src-W1-A-v1 | Bản nguồn đã đánh giá. |
| `rule_policy_version` | dq-v1 | Điều kiện applicability và predicate. |
| `reference_snapshot_id` | customer-master-v2 | Truth source đúng as-of. |
| `evaluation_id` | eval-20261209-1 | Kết quả của một lần chạy. |
| `group_revision` | 1 | Có correction thì phát revision2. |
| `source_expected_ids_checksum` | source-attested | Không dùng target tự chứng minh. |
| `pass/fail/unknown/na` | raw counts | Không chỉ phần trăm. |
| `hard_rule_failures` | 2 | Quality gate. |
| `publication_decision` | BLOCK | Không đồng nhất với run success. |

Nếu một correction đổi `amount=-20→100`, phải retract contributions cũ cho `AMOUNT_POSITIVE` và `LEDGER_MATCH` rồi add contributions mới. Chỉ cộng PASS mới sẽ để cả hai FAIL cũ tồn tại; số verdict observations tăng sai dù số business records không đổi.

### 10.3. CDC UPDATE/DELETE ảnh hưởng cả keys khác

- `UPDATE` thay customer ID có thể đổi required và FK; reference master đổi có thể ảnh hưởng nhiều children **không đổi payload**.
- `DELETE` một member của duplicate group size2 có thể làm **member còn lại** chuyển FAIL→PASS.
- `UPSERT` source revision thấp hơn current state không được ghi đè revision mới hơn.
- `DELETE tombstone` cần retention đủ dài để replay cũ không resurrect business key.
- `LATE INSERT` vào W1 dù được nhận ở W2 phải cập nhật W1 counters và giữ timeliness breach lịch sử.

Vì vậy muốn incremental chính xác cần **per-record state, reverse dependency indexes, group-level invalidation, source checkpoint và periodic full reconciliation**. Chỉ có một Map `(window,tenant)→counter` không đủ để trừ đúng contributions khi event bị sửa nếu không lưu old verdict/lineage ở external store.

### 10.4. Quy tắc giữ/thu hồi bộ nhớ theo trạng thái cửa sổ

| Trạng thái | Hành động |
| --- | --- |
| **OPEN** | Tiếp nhận, cập nhật, chưa công bố final. |
| **WATERMARK_REACHED** | Có thể báo sơ bộ; không tự xóa late backlog. |
| **SOURCE_FINALIZED** | Đối soát manifest/offsets, exact IDs và required rules. |
| **RECONCILED** | Persist snapshot outcome, checksums, dependency state. |
| **PUBLISHED** | Consumer ACK theo version; vẫn có correction window. |
| **EVICTABLE** | External evidence đủ để replay/reopen hoặc thời hạn correction đã đóng hợp lệ. |
| **REOPENED** | Tạo revision mới, reconcile old/new verdict keys và notify consumers. |

Mất group state khi không có nguồn khôi phục đáng tin cậy phải thành **HOLD_EVIDENCE**, không phải PASS_FULL.

## 11. Giới hạn mẫu điều tra nhưng không giới hạn bằng chứng vi phạm

### 11.1. Top-K theo severity khác với đếm đầy đủ

Bộ mẫu Java dùng **`PriorityQueue` tối đa hai `Problem` cho mỗi scope**. Thứ tự ưu tiên: có P0 hard-rule violation trước; cùng mức thì nhiều findings hơn trước; nếu vẫn hòa thì `event_id` tăng dần. Bảng kết quả:

| Scope | Sample #1 | Sample #2 | Findings liên kết trong mẫu | Full findings |
| --- | --- | --- | ---: | ---: |
| **W1/A** | E005 (amount + ledger) | E001 (duplicate) | **3** | **7** |
| **W1/B** | E014 (amount + ledger + duplicate) | E010 (ledger) | **4** | **8** |
| **W2/A** | E022 (amount + ledger) | E018 (late) | **3** | **5** |
| **W2/B** | E030 (amount + ledger) | E029 (ledger) | **3** | **9** |
| **Tổng** | | **8 sampled events** | **13 sample-linked findings** | **29 full findings** |

Mẫu không có E002, E026 hay nhiều issues khác **không làm mất full findings**. Nếu `FindingSink` không persist mọi FAIL, ta không thể nói đã lưu đầy đủ bằng chứng dù accumulator đếm 29 FAIL.

### 11.2. SQL đối chiếu thứ hạng độc lập

~~~sql
WITH affected AS (
    SELECT
        window_id,tenant_id,event_id,
        COUNT(*) AS failed_rules,
        BOOL_OR(
            rule_id IN (
                'AMOUNT_POSITIVE','LEDGER_MATCH'
            )
        ) AS has_hard
    FROM dq_java_rule_verdicts
    WHERE verdict='FAIL'
    GROUP BY window_id,tenant_id,event_id
),
ranked AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY window_id,tenant_id
            ORDER BY
                has_hard DESC,failed_rules DESC,event_id
        ) AS sample_rank
    FROM affected a
)
SELECT
    window_id,tenant_id,sample_rank,
    event_id,has_hard,failed_rules
FROM ranked
WHERE sample_rank<=2
ORDER BY window_id,tenant_id,sample_rank;
~~~

Kỳ vọng đúng **8 dòng**, với IDs trong bảng phần 11.1. Tie-breaker ổn định giúp replay cùng snapshot cho cùng mẫu. Trong production, `event_id` nên là opaque identity, không chứa PII trên log hoặc URL.

### 11.3. Chọn đúng cấu trúc theo mục tiêu

| Mục tiêu | Giải pháp | Hạn chế |
| --- | --- | --- |
| Top 10 lỗi cần xử lý trước | Per-scope heap `PriorityQueue(10)` | Không đại diện thống kê population. |
| Ví dụ cân bằng giữa tenants | Quota K/tenant hoặc stratified sampling | Cần xác suất chọn khi muốn suy prevalence. |
| Đếm **mọi** lỗi | Counters trên toàn FAIL/verdicts | Không thay thế kho finding chi tiết. |
| Truy toàn bộ lỗi của một ID | Indexed persistent findings store | Cần ACL, version và retention. |
| Khẳng định không có duplicate P0 | Exact group constraint/index | Approximate sketch không đủ. |
| Xác nhận lỗi đã sửa | Reconcile old/new finding sets | Cần source, rule và reference versions. |

**Không dùng `sorted().limit(K)` trên full stream rồi gọi RAM O(K)**: phần sort có thể giữ mọi element. Heap O(K) chỉ giới hạn mẫu; số scopes và lưu trữ toàn bộ findings vẫn cần giải pháp riêng.

---

## 12. Quality gate phải kết hợp số đếm với nguồn bằng chứng

### 12.1. Hai tầng quyết định

**Tầng thực thi/đối soát:** source manifest đã final? exact IDs và expected rules đủ? có source revisions/CDC gap, UNKNOWN, result chưa commit hoặc group state bị bỏ qua do vượt budget?

**Tầng chất lượng:** trong các controls đã xác minh, có hard-rule FAIL? Soft findings cần quarantine không? Consumer có phê duyệt partial publish đúng scope không?

Một run có thể **RECONCILED nhưng BLOCK_PUBLISH** vì P0. Ngược lại 0 FAIL nhưng thiếu evidence/rule execution phải **HOLD_EVIDENCE**, không phải PASS_FULL.

### 12.2. SQL minh họa gate theo scope

~~~sql
WITH gate_counts AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS failures,
        COUNT(*) FILTER (
            WHERE verdict='UNKNOWN'
        ) AS unknown,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
              AND rule_id IN (
                  'AMOUNT_POSITIVE','LEDGER_MATCH'
              )
        ) AS hard_failures
    FROM dq_java_rule_verdicts
    GROUP BY window_id,tenant_id
)
SELECT
    window_id,tenant_id,
    failures,unknown,hard_failures,
    CASE
        WHEN hard_failures>0
            THEN 'BLOCK_PUBLISH'
        WHEN unknown>0
            THEN 'HOLD_EVIDENCE'
        WHEN failures>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS outcome_only_gate
FROM gate_counts
ORDER BY window_id,tenant_id;
~~~

Khi **source và rule coverage được xác nhận riêng**, cả bốn scope đều **BLOCK_PUBLISH** do P0 findings **2, 3, 2, 3**. Cột tên `outcome_only_gate` cố ý nhấn mạnh query chưa tự chứng minh manifest/exact rule set; không dùng nó làm toàn bộ production gate.

### 12.3. Lưu raw numerator/denominator và provenance

~~~text
DATA_QUALITY / JAVA_GROUP_METRIC
dataset=orders_fixture
scope=W2/tenant_A
source_snapshot_id=fixture-W2-A-v1
rule_policy_version=dq-v1
reference_snapshot_id=customer-ref-v1
evaluator_version=java17-lesson-v1
grain=logical_order_event
manifest_expected_events=8
source_events=8
settled_events=7
cancelled_events=1
rule_observation_count=56
rule_eligible=48
pass=43
fail=5
unknown=0
not_applicable=8
distinct_affected_events=4
all_rules_clean_settled=3
hard_findings=2
verified_pass_share_pct=89.58
execution_state=RECONCILED
publication_gate=BLOCK_PUBLISH
triage_sample_count=2
full_finding_count=5
~~~

**43/48≈89,58%** PASS rule observations vẫn không cấp quyền phát hành W2/A khi E022 có hai P0 findings. **3/7 SETTLED records sạch** là metric khác; không tính bằng 7 trừ 5 rule findings.

### 12.4. Không để telemetry trở thành nguồn OOM/PII leak thứ hai

Không dùng customer_id, email, số điện thoại, source_record_ref, raw payload hoặc arbitrary request ID làm metric labels. Chúng vừa làm series cardinality nổ, vừa có nguy cơ lộ dữ liệu. Dùng nhãn allowlist và phân quyền dashboards; evidence chi tiết ở kho mã hóa với opaque refs và ACL. Khi số tenant quá lớn, không tự thêm hàng triệu tenant labels để “quan sát chi tiết”; tổ chức drilldown có kiểm soát.

## 13. Benchmark và đo scaling đúng cách

### 13.1. Đo cả độ đúng lẫn tài nguyên

| Nhóm | Chỉ số | Lý do |
| --- | --- | --- |
| **Correctness** | Source ID-set parity, expected rule×event coverage, exact finding-set parity | Tối ưu không được sai kết quả. |
| **Cardinality** | Active `Scope`/`RuleScope`/`UniqueKey`, growth rate | Dự báo heap. |
| **Heap** | Used/committed/max, allocations/s, retained bytes, GC pause p99 | Tìm giữ object và GC pressure. |
| **Non-heap** | Direct buffers, external store cache, RSS, spill storage | Heap thấp vẫn có thể OOM container. |
| **Throughput** | Events/s, rule observations/s, external state IOPS | Đo chi phí thực tế. |
| **Latency** | p50/p95/p99 ingest-to-quality-gate, query/sink delays | Không chỉ CPU trung bình. |
| **Recovery** | Rebuild time, checkpoint lag, duplicate retries | Xác minh sau crash. |
| **Economics** | Cost/million events, bytes read/spilled, storage retention | So phương án khả thi. |

Fixture **32 events** chỉ kiểm toán logic, **không phải benchmark** cho hàng triệu bản ghi. Muốn benchmark phải cố định source snapshot, rule policy, JDK, heap/GC, key length, cardinality distribution, tenant skew, concurrency và output sink, rồi lặp nhiều lần.

### 13.2. Ma trận load-test đề xuất

| Kịch bản | Scale / điều kiện | Điều cần kiểm |
| --- | --- | --- |
| A: Ít nhóm | 10 triệu events, vài chục groups | Counters gần O(G), throughput theo N. |
| B: Nhiều nhóm | 10 triệu events, hàng triệu group keys | Budget/spill/heap p99. |
| C: Uniqueness keys cao | Hàng chục triệu business keys | In-heap prepass hay external index? |
| D: Skew | Một tenant chứa 90% events | Hotspot, queue latency, fairness. |
| E: Late correction | UPDATE/DELETE sau watermark | Retract/rebuild và parity. |
| F: Source gap | Thiếu manifest partition | HOLD_EVIDENCE, không PASS giả. |
| G: Retry storm | Duplicate events và slow sink | Idempotency, no double count, backlog bounded. |
| H: Missing authority | Ledger/reference unavailable | UNKNOWN, không 100% pass giả. |

Các con số trên là **kịch bản thử nghiệm**, không phải throughput claim. Đo memory peak/GC, số groups tăng, bytes spilled, sink latency, cold/warm cache và đối soát exact outputs dưới cùng policy.

### 13.3. Benchmark song song không chỉ so tốc độ

Tăng workers từ 1 lên 4 rồi 16 có thể:

- Tạm giữ **workers × active group states** trước khi merge.
- Tăng merge overhead, allocations và GC.
- Làm trùng source events nếu partition/retry identity sai.
- Phá uniqueness khi cùng business key chia nhiều workers.
- Làm external sink thành bottleneck, tăng queue backlog.
- Yêu cầu checkpoint fencing và idempotent business effects.
- Khi một worker chưa đánh giá đủ rules, global output vẫn phải HOLD.

Chỉ chọn mức concurrency sau khi kiểm **per-event/rule parity, distinct affected IDs và source manifest** ở từng cấu hình.

### 13.4. Chiến lược theo mức rủi ro

| Điều kiện | Giải pháp nên cân nhắc | Cần chứng minh |
| --- | --- | --- |
| Group cardinality bounded | `HashMap<GroupKey,Counters>` | Heap stable và coverage. |
| Key cardinality cao | External state/sort/partition | Exactness và recovery. |
| Windows reopen thường xuyên | Versioned durable snapshots | Không mất correction history. |
| Top-K triage | Per-scope `PriorityQueue` | K bounded, findings đầy đủ ngoài RAM. |
| Nhiều CPU cores | Local counters + safe merge | Disjoint identities, uniqueness global. |
| Profile phân bố | Sampling/sketch có sai số công bố | Không thay hard controls. |
| Critical data publish | Full logical rule coverage + manifest gate | Không bỏ sót rare P0. |

---

## 14. Golden tests và mutation tests

### 14.1. Bộ golden cases theo fixture

| Case | Dữ liệu / thao tác | Kết quả cần giữ |
| --- | --- | --- |
| G01 | Sinh n=1..32. | **32 logical events**, unique IDs. |
| G02 | Chia window. | **16 events mỗi W1/W2**. |
| G03 | Chia tenant. | **8 events mỗi window/tenant**. |
| G04 | Chia segment odd/even. | **16 API, 16 BATCH**. |
| G05 | CANCELLED n8/16/24/32. | **28 SETTLED, 4 CANCELLED**. |
| G06 | 7 rules trên 32 events. | **224 verdict rows**. |
| G07 | 4 CANCELLED. | **28 N/A** cho 7 rules. |
| G08 | Thiếu ID n3,12,19,27. | Required FAIL4, FK N/A4 thêm. |
| G09 | Customer FK authority. | **21 PASS,3 FAIL,8 N/A**. |
| G10 | Amount validity. | **24 PASS,4 FAIL,4 N/A**. |
| G11 | Currency validity. | **25 PASS,3 FAIL,4 N/A**. |
| G12 | Ledger accuracy. | **22 PASS,6 FAIL,4 N/A**. |
| G13 | Uniqueness theo 3 groups. | **22 PASS,6 FAIL,4 N/A**. |
| G14 | Timeliness. | **25 PASS,3 FAIL,4 N/A**. |
| G15 | Customer required. | **24 PASS,4 FAIL,4 N/A**. |
| G16 | Count conservation. | **163 PASS+29 FAIL+0 UNKNOWN+32 N/A=224**. |
| G17 | Eligible rule observations. | **192**. |
| G18 | Distinct affected SETTLED. | **23**, không phải 29. |
| G19 | Clean SETTLED IDs. | **E006,E009,E017,E020,E023**, tổng 5. |
| G20 | W1/A. | PASS41 FAIL7 N/A8 affected6 clean1 hard2. |
| G21 | W1/B. | PASS40 FAIL8 N/A8 affected6 clean1 hard3. |
| G22 | W2/A. | PASS43 FAIL5 N/A8 affected4 clean3 hard2. |
| G23 | W2/B. | PASS39 FAIL9 N/A8 affected7 clean0 hard3. |
| G24 | RuleScope Map. | **28 entries**. |
| G25 | SegmentScope Map. | **8 entries**. |
| G26 | Uniqueness keys. | **25 distinct keys** trên 28 SETTLED. |
| G27 | API aggregate. | PASS95 FAIL14 N/A3 eligible109. |
| G28 | BATCH aggregate. | PASS68 FAIL15 N/A29 eligible83. |
| G29 | Manifest exact keys. | Nhận đúng một lần mọi expected ID. |
| G30 | E014. | **3 findings, 1 affected event**. |
| G31 | E026. | **2 findings, 1 affected event**. |
| G32 | Top-K W1/A. | E005 rồi E001. |
| G33 | Top-K W1/B. | E014 rồi E010. |
| G34 | Top-K W2/A. | E022 rồi E018. |
| G35 | Top-K W2/B. | E030 rồi E029. |
| G36 | Bounded samples. | 8 events, 13 linked findings, full29. |
| G37 | Ledger truth bị thiếu. | LEDGER_MATCH UNKNOWN, không PASS. |
| G38 | Reference chưa final. | CUSTOMER_FK UNKNOWN khi key hiện diện. |
| G39 | Eligible=0. | Rate NO_ELIGIBLE, không 100%. |
| G40 | Vượt MAX_SCOPES. | Fail/fallback, không drop. |
| G41 | `Math.addExact` vượt giới hạn. | Throw, không wrap âm. |
| G42 | Source event retry. | Detect/dedup, không double count. |
| G43 | Hai workers cùng event. | Merge không nhân population. |
| G44 | Partition split duplicate key. | Vẫn 6 uniqueness FAIL sau global reconciliation. |
| G45 | Late event sau state eviction. | Reopen/rebuild/hold. |
| G46 | Reference change không có child CDC. | Dependency invalidation. |
| G47 | Source manifest chưa final. | HOLD_EVIDENCE. |
| G48 | Rule không chạy. | Coverage FAIL dù 0 findings. |
| G49 | `sorted().limit(K)` trên toàn nguồn. | Không gọi memory O(K). |
| G50 | P0 finding + high pass share. | **BLOCK_PUBLISH**. |

G01–G36 có oracle từ fixture, SQL và Java; G37–G50 là **yêu cầu fault-injection/production integration tests**, không tự tuyên bố đã runtime-executed vì có bảng expected.

### 14.2. Các mutation phải bị bắt

1. Tăng `affectedEvents` ở mỗi FAIL ⇒ E014 bị đếm ba lần.
2. Bỏ N/A của CANCELLED ⇒ total outcomes sai.
3. Quên `IS NULL` khi kiểm currency ⇒ E015 lọt FAIL.
4. Check missing ID chỉ với `==""` ⇒ bỏ qua NULL.
5. Gọi FK FAIL khi customer ID thiếu ⇒ double count completeness.
6. Suy accuracy từ validity ⇒ bỏ lỗi E010/E029.
7. Đổi `isAfter(deadline)` thành ≥ ⇒ ranh 10 phút sai.
8. Bỏ window hoặc tenant khỏi UniqueKey ⇒ trùng giả.
9. Chỉ tính uniqueness tại lần thấy member đầu ⇒ E001 PASS sai.
10. Tách duplicate group qua workers nhưng không global reconcile.
11. Bỏ budget Map khi group dimension tăng mạnh.
12. Đổi heap K thành append `List<Problem>` không giới hạn.
13. Dùng parallel stream sửa cùng `ScopeCounts` không khóa.
14. Merge cùng source partition hai lần sau retry.
15. Thay `Math.addExact` bằng cộng không kiểm overflow.
16. Coi UNKNOWN là PASS khi ledger/master unavailable.
17. Evict W1 trước khi correction window đóng.
18. Dùng `AVG(scopeRate)` làm overall PASS share.
19. Dùng số sampled findings13 làm full finding count29.
20. Chỉ so source count, không kiểm exact ID set.
21. Bỏ expected rule coverage nhưng gắn PASS_FULL nếu 0 FAIL.
22. Dùng source customer ID làm metric label hoặc sample URL.
23. Chạy `System.gc()` thay vì sửa O(G)/O(K) retained state.
24. Tự nới hard rule threshold khi CPU cao.

## 15. Runbook vận hành khi Java metric job gặp sự cố

### 15.1. Sự cố A — RAM tăng đều dù events đã xử lý xong

**Dấu hiệu:** heap used và old-gen occupancy tăng theo giờ, GC pause kéo dài, trong khi downstream chỉ cần vài tỷ lệ.

1. Kiểm `distinct_group_keys`, `distinct_uniqueness_keys` và số cửa sổ active.
2. Dùng heap histogram/profiler nếu được phép, xác định `List<Event>` hoặc Map entries retained.
3. Tìm `groupingBy(toList())`, `distinct()`, `sorted()` hoặc queues không giới hạn.
4. Kiểm cardinality của dynamic dimensions và key normalization.
5. Đối chiếu `MAX_SCOPES`/`MAX_UNIQUE_KEYS` với source expected distribution.
6. Nếu uniqueness state quá lớn, chuyển external index/sort/state store; không bỏ rule.
7. Giảm active windows bằng finality/reopen policy đã xác minh, không chỉ wall clock.
8. Backpressure/controlled spill hoặc hold khi vượt budget; tuyệt đối không drop metric records âm thầm.
9. Kiểm sink retry backlog: IO chậm có thể giữ transient objects lâu.
10. Re-run fixed snapshot và so **exact finding IDs, counters, source manifest** trước khi đưa thay đổi vào production.

### 15.2. Sự cố B — FAIL findings đúng nhưng affected events sai

**Dấu hiệu:** Java báo 29 FAIL nhưng `affectedEvents=29` hoặc clean events âm.

1. Kiểm business grain của một event trong từng window/tenant.
2. `onEventResult` phải chạy **sau** bảy rules và **một lần/event**.
3. E005, E014, E022, E030 có amount+ledger failures; E014 thêm uniqueness.
4. E026 có currency invalid và duplicate; không được đếm thành hai affected events.
5. So SQL `COUNT(DISTINCT event_id) FILTER (WHERE FAIL)` theo đúng namespace.
6. Kiểm event retry/dedup cùng source revision và checkpoint.
7. Clean chỉ trên **SETTLED đã chạy đủ rules, không FAIL/UNKNOWN**.
8. Báo ba metric riêng `ruleFindings=29`, `affectedEvents=23`, `cleanSettled=5`.
9. Thêm test multi-rule và correction/retraction vào CI.
10. Không “sửa” bằng cách chia số findings cho số rules bình quân.

### 15.3. Sự cố C — parallel executor nhanh hơn nhưng uniqueness sai

**Dấu hiệu:** sau khi tăng workers, uniqueness FAIL giảm từ 6 xuống 2 hoặc 0.

1. Xác nhận tất cả members cùng business key có vào cùng partition/chung state không.
2. Kiểm worker có trả PASS trước khi biết global group size.
3. HOLD publication của affected scope, không nới quality gate để “chạy kịp”.
4. Full snapshot reconciliation hoặc indexed group-state query để tính membership.
5. Re-evaluate **mọi members** trong các duplicate groups theo cùng policy/source version.
6. So exact event×rule outcomes, không chỉ tổng FAIL.
7. Kiểm source partition retry có nhân đôi events ở aggregate merge không.
8. Thử skew/hot-key, shard resize, rebalance và worker crash.
9. Cân nhắc key-partitioning hoặc two-phase external state.
10. Chỉ mở gate sau parity, source coverage và finding evidence đầy đủ.

### 15.4. Sự cố D — BATCH có tỷ lệ PASS thấp hơn API

**Dấu hiệu:** API 87,16%, BATCH 81,93%.

1. Kiểm eligible denominator, không lấy 16 source events làm mẫu số mọi rule.
2. BATCH có bốn CANCELLED; API không có, nên population composition khác.
3. BATCH có nhiều amount/ledger fail hơn, cần xem rule-level contributions.
4. Kiểm mapping segment theo nguồn, không tự suy từ odd/even ở hệ thật.
5. Phân tầng theo window/tenant/producer để tránh compositional bias.
6. Không suy ngay “BATCH pipeline kém hơn”; xem source truth và upstream root cause.
7. Nếu muốn fairness macro average, ghi rõ business weighting policy.
8. Kiểm hard findings độc lập; không cho average score che P0.
9. Gán remediation theo owner và consumer contract, không chỉ ngưỡng chung.
10. Lưu numerator, denominator, scope và rule version cho từng báo cáo.

### 15.5. Sự cố E — một window đã được evict nhưng có correction

**Dấu hiệu:** nhận CDC UPDATE cho W1 sau khi `byScope` không còn W1; dữ liệu mới tạo một group với counts rất thấp.

1. Dừng publication và ghi `HOLD_EVIDENCE` cho revision liên quan.
2. Xác minh source change sequence, old/new event revision, tombstone và original event time.
3. Tìm durable W1 snapshot/manifest và version của rule/reference.
4. Reopen hoặc rebuild toàn affected scope; không cộng correction vào group rỗng rồi báo final.
5. Retract old verdict contributions; add new verdicts với đúng eligibility.
6. Với uniqueness hoặc FK, invalidated related members/children dù payload chúng không đổi.
7. So nguồn/source counts, exact event–rule set với full snapshot oracle.
8. Giữ timeliness breaches lịch sử; correction đến muộn không đổi thành on-time.
9. Persist corrected group revision, notify downstream consumers và lấy ACK.
10. Chỉ evict lại khi closure/retention policy đủ bằng chứng.

---

## 16. Những lỗi Java triển khai thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| `groupingBy(...,toList())` trên tập dữ liệu lớn. | O(N) retained RAM. | Counters O(G), bounded input chunks. |
| `HashMap` có group key cardinality không giới hạn. | Group count≈event count. | Budget/spill/external grouping. |
| Giữ raw `Event` trong mẫu. | PII leak và object retention. | Opaque refs, top-K bounded. |
| `sorted().limit(10)` được coi O(10). | Sort có thể giữ toàn bộ nguồn. | PriorityQueue(K)/external top-K. |
| `int` cho counters dài ngày. | Overflow 32-bit. | `long` và `Math.addExact`. |
| `double` làm tiền/threshold truth. | Sai precision/rounding. | BigDecimal, currency contract. |
| Trung bình các tỷ lệ đã ROUND. | Sai global pass rate. | Merge raw counts trước khi chia. |
| Đếm từng FAIL thành affected event. | Double-count multi-rule failures. | Event-level flag sau all required rules. |
| N/A của CANCELLED tính PASS. | Tỷ lệ tốt giả. | Explicit applicability. |
| Missing ledger/reference được coi PASS. | Evidence gap bị che. | UNKNOWN/HOLD_EVIDENCE. |
| Rule không chạy không tạo alarm. | Coverage mất mà dashboard đẹp. | Expected rule×event matrix. |
| `String.trim()` được xem tương đương mọi chuẩn Unicode. | SQL/Java lệch missing logic. | Normalization golden tests. |
| Dùng `equals` hoặc `==` cho giá trị BigDecimal. | Khác scale/object gây sai. | `compareTo` theo contract. |
| Chia sẻ mutable `HashMap` cho parallel threads. | Race/lost updates. | Thread-confined maps, safe merge. |
| `ConcurrentHashMap` nhưng accumulator value không thread-safe. | Lost increments. | Atomic update hoặc partition ownership. |
| Merge source partition hai lần. | Double count. | Idempotent chunk IDs/checkpoints. |
| Uniqueness theo thứ tự đọc. | Member đầu có thể PASS sai. | Global key-group state trước verdict. |
| Evict state chỉ theo đồng hồ. | Mất late corrections. | Manifest finality, reopen & durable snapshot. |
| Log customer/email vào metric labels. | Series explosion/PII. | Allowlisted dimensions. |
| Chỉ đo heap used, quên off-heap/RSS. | OOM khó chẩn đoán. | JVM + OS metrics và profiling. |
| Gọi `System.gc()` để chữa OOM. | Không sửa giữ state vô hạn. | Sửa ownership, budget, lifecycle. |
| 0 FAIL sau timeout ⇒ PASS. | Publish thiếu evidence. | Rule execution coverage. |
| Vượt budget rồi bỏ group. | Metrics mất records âm thầm. | Fail fast/spill/rebuild rồi reconcile. |
| Sketch ước lượng dùng chứng minh không duplicate. | False outcomes có thể xảy ra. | Exact hard constraint. |
| Bounded sample K dùng làm full finding count. | Under-report. | Persist full findings ngoài heap. |
| Chỉ so tổng FAIL với SQL. | Cùng tổng nhưng sai event IDs. | Exact event×rule verdict parity. |
| Hard P0 bị đánh giá qua average score. | Publish record nguy hiểm. | Independent hard veto và audit. |

## 17. Bài tập thực hành

Dùng chương trình `BoundedGroupedDataQuality` và các TEMP views SQL từ phần 5–6. Thử thay đổi fixture trên **bản sao thử nghiệm** hoặc sửa Java code được lưu riêng cho người học, không chạm dữ liệu production. Khi kiểm expected counts, hãy khôi phục fixture gốc trước khi so với bảng đáp án.

1. **Định nghĩa:** phân biệt source event, rule observation, failed finding và affected event.
2. **Grain:** tại sao `COUNT(*)` số findings khác `COUNT(DISTINCT event_id)`?
3. **Eligible:** PASS, FAIL, UNKNOWN, N/A đóng góp mẫu số như thế nào?
4. **NOT_EVALUATED:** tại sao không hiện thành một giá trị từ những rows đã persist?
5. **GroupKey:** chọn composite grain cho báo cáo tenant/window và explain `equals/hashCode` của Java record.
6. **Mutation:** sửa trường của object làm Map key sau khi insert có thể dẫn tới lỗi gì?
7. **Completeness:** ví dụ nào cho thấy `COUNT(received)` không chứng minh source đã đủ?
8. **Source manifest:** tại sao expected IDs không được suy từ target vừa đọc?
9. **SQL NULL:** `NULL NOT IN ('VND','USD')` có TRUE không? Vì sao cần `IS NULL`?
10. **BigDecimal:** tại sao dùng `compareTo` thay `equals` khi so 100.0 và 100.00?
11. **Invalid data:** tại sao một event thiếu customer ID là required FAIL nhưng FK N/A?
12. **Unknown:** nếu ledger truth không có, có được coi mismatch FAIL hoặc PASS không?
13. **Data generation:** bao nhiêu events thuộc mỗi window/tenant trong fixture?
14. **Segment:** API và BATCH được phân từ mã số như thế nào?
15. **Status:** liệt kê bốn CANCELLED event IDs; tổng SETTLED?
16. **Rules:** liệt kê đủ bảy rule IDs và sáu chiều DATA_QUALITY.
17. **Customer required:** IDs nào thiếu customer ID và số FAIL?
18. **Amount validity:** IDs nào amount ≤0?
19. **Currency validity:** IDs nào currency ngoài whitelist hoặc NULL?
20. **Ledger mismatch:** liệt kê đủ sáu event IDs; giải thích vì sao khác validity.
21. **Reference FK:** những event IDs nào tham chiếu parent không tồn tại?
22. **Uniqueness:** liệt kê ba duplicate groups và sáu affected IDs.
23. **Timeliness:** event IDs nào nhận sau deadline 10 phút?
24. **Output conservation:** chứng minh 32 events×7 rules=224 verdicts.
25. **N/A:** chứng minh 32 N/A gồm CANCELLED và FK missing keys.
26. **Eligible:** chứng minh eligible observations=192.
27. **Global pass:** tính rule-observation pass share với 163/192.
28. **Distinct affected:** tại sao 29 findings chỉ trên 23 events?
29. **Clean records:** liệt kê năm SETTLED sạch và tỷ lệ trên 28.
30. **P0 gate:** có bao nhiêu hard findings trên toàn fixture?
31. **Scope W1/A:** xác nhận PASS41, FAIL7, N/A8, affected6, clean1, hard2.
32. **Scope W1/B:** xác nhận PASS40, FAIL8, N/A8, affected6, clean1, hard3.
33. **Scope W2/A:** xác nhận PASS43, FAIL5, N/A8, affected4, clean3, hard2.
34. **Scope W2/B:** xác nhận PASS39, FAIL9, N/A8, affected7, clean0, hard3.
35. **Window totals:** W1 và W2 mỗi window có bao nhiêu PASS/eligible?
36. **Segments:** vì sao API eligible109 còn BATCH eligible83?
37. **Segments:** tính 95/109 và 68/83; tại sao trung bình hai tỷ lệ không bằng 163/192?
38. **Cardinality:** vì sao `byScope.size()=4`, `bySegmentScope.size()=8`, `byRuleScope.size()=28`?
39. **Unique state:** 28 SETTLED events nhưng chỉ 25 distinct `UniqueKey`, vì sao?
40. **Memory:** so `groupingBy(key,toList())` với `Map<Key,Counters>` về retained memory.
41. **Budget:** khi `getOrCreate` chạm max, nên xử lý thế nào thay vì bỏ qua event?
42. **Overflow:** `Math.addExact` báo điều gì? Tại sao `LongAdder` không tự thay chất lượng của các phép kiểm?
43. **Samples:** vì sao cần heap K thay vì `sorted().limit(K)`?
44. **Sample W1/A:** chọn hai IDs nào, số findings chúng liên kết?
45. **Sample W1/B:** chọn hai IDs nào, số findings chúng liên kết?
46. **Sample W2/A:** chọn hai IDs nào, số findings chúng liên kết?
47. **Sample W2/B:** chọn hai IDs nào, số findings chúng liên kết?
48. **Full vs sample:** có bao nhiêu sampled events, sampled findings và full findings?
49. **Sample bias:** risk-ranked sample có suy được prevalence toàn population không?
50. **Parallel:** tại sao chia uniqueness members vào hai workers rồi merge counters có thể sai?
51. **Safe merge:** những điều kiện nào để cộng các local `ScopeCounts` là hợp lệ?
52. **Checkpoint:** crash sau ghi một nửa results nhưng trước checkpoint có thể tạo lỗi gì?
53. **Late event:** window đã evict, nhận UPDATE của bản ghi cũ thì xử lý thế nào?
54. **DELETE:** nếu xóa một member duplicate pair, verdict của member kia có thể đổi không?
55. **Reference change:** parent bị inactive ảnh hưởng children ra sao khi source child không đổi?
56. **Memory measurement:** so heap used và RSS, vì sao cả hai cần được theo dõi?
57. **Benchmark:** thiết kế hai workload cùng số events nhưng cardinality nhóm khác nhau.
58. **Security:** vì sao không dùng customer ID làm metric label hoặc in raw payload trong sample?
59. **Quality gate:** W2/A PASS share khoảng 89,58% nhưng có được PASS_FULL không?
60. **Đề tổng kết:** thiết kế một pipeline Java17 cho 100 triệu events/ngày với per-tenant/window/rule metrics, exact source manifest, uniqueness, bounded sampling, source corrections, memory budget, checkpoint và gate; ghi rõ state nào cần externalize.

### Đáp án nhanh và mốc đối chiếu

**Nguồn và nhóm:** 32 events, W1=16, W2=16; mỗi tenant/window **8**, trong đó SETTLED7 và CANCELLED1. API (odd IDs) **16 SETTLED**, BATCH (even IDs) **12 SETTLED/4 CANCELLED**. Có **4 scope groups**, **8 scope–segment groups**, **28 scope–rule groups** và **25 unique business keys** trong prepass.

**Bảy rules theo số lần quan sát:**

| Rule | PASS | FAIL | UNKNOWN | N/A | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| CUSTOMER_REQUIRED | **24** | **4** | 0 | **4** | 28 |
| AMOUNT_POSITIVE | **24** | **4** | 0 | **4** | 28 |
| CURRENCY_ALLOWED | **25** | **3** | 0 | **4** | 28 |
| LEDGER_MATCH | **22** | **6** | 0 | **4** | 28 |
| CUSTOMER_FK | **21** | **3** | 0 | **8** | **24** |
| ORDER_KEY_UNIQUE | **22** | **6** | 0 | **4** | 28 |
| RECEIVED_ON_TIME | **25** | **3** | 0 | **4** | 28 |
| **Tổng** | **163** | **29** | **0** | **32** | **192** |

N/A gồm **4 CANCELLED×7 rules=28**, cộng **4 customer IDs thiếu khiến FK N/A**, tổng **32**. **163/192≈84,90%** là rule-observation verified PASS share. Có **23 affected SETTLED IDs** và chỉ **E006, E009, E017, E020, E023** hoàn toàn sạch; **5/28≈17,86%** all-rules-clean SETTLED rate. Hai tỷ lệ **không đồng nghĩa**.

**Theo window và tenant:**

| Scope | PASS / eligible | Fail findings | Affected | Clean SETTLED | Hard |
| --- | --- | ---: | ---: | ---: | ---: |
| W1/A | **41/48=85,42%** | 7 | 6 | 1 | 2 |
| W1/B | **40/48=83,33%** | 8 | 6 | 1 | 3 |
| W2/A | **43/48=89,58%** | 5 | 4 | 3 | 2 |
| W2/B | **39/48=81,25%** | 9 | 7 | 0 | 3 |

W1 có **81 PASS/96 eligible=84,38%**; W2 có **82 PASS/96 eligible=85,42%**. API **95/109=87,16%**, BATCH **68/83=81,93%**; không dùng `AVG` hai tỷ lệ làm global percentage. Tổng **10 hard findings** khiến cả bốn scopes BLOCK_PUBLISH trong policy fixture.

**Các IDs lỗi:**

- Required: E003, E012, E019, E027.
- Amount≤0: E005, E014, E022, E030.
- Invalid currency: E007, E015, E026.
- Ledger mismatch: E005, E010, E014, E022, E029, E030.
- Orphan customer: E011, E021, E028.
- Duplicate order keys: E001/E002, E013/E014, E025/E026.
- Late: E004, E018, E031.

**Bounded triage:** mỗi scope chọn K=2; W1/A E005/E001, W1/B E014/E010, W2/A E022/E018, W2/B E030/E029. **8 sample events giữ 13 finding references**, trong khi full sink vẫn phải persist **29 findings**. Sample risk-ranked không có tính ngẫu nhiên để ước lượng prevalence.

**Quy tắc memory:** Map counters cần O(G) state theo số group keys, nhưng uniqueness prepass cần O(K) keyed state và fixture manifest verifier giữ O(N) IDs để minh họa exact reconciliation. Với dữ liệu lớn cần external manifest/index, external sort/state store hoặc partitioning + spill; dùng `System.gc()` không sửa O(G)/O(K). Không được evict trước finality/replay contract, không được parallel merge những partitions chứa trùng business events.

**Quy tắc correctness:** nếu source/reference thiếu hoặc rule chưa chạy ⇒ UNKNOWN/NOT_EVALUATED/HOLD_EVIDENCE theo applicability; nếu có P0 hard fail ⇒ BLOCK_PUBLISH; một mẫu có vẻ tốt hoặc một phần trăm cao không thay thế manifest, exact rule coverage hoặc source truth.

## Ghi nhớ

**Tổng hợp chỉ số theo nhóm trong Java cần giữ đúng cả mẫu số lẫn ngân sách bộ nhớ.** Dùng immutable group keys, raw `long` counters, `Math.addExact`, record-level flags, có khả năng merge và tách `PASS/FAIL/UNKNOWN/NOT_APPLICABLE`. **Không giữ toàn bộ source events bằng `groupingBy(toList())` nếu chỉ cần counters**, nhưng cũng không cho rằng một `HashMap` đã “bounded” khi số khóa nhóm tăng không kiểm soát. Uniqueness, reference integrity và source manifest cần state/bằng chứng riêng: two-pass, external index, spill hoặc durable source snapshots. Mẫu lỗi được giới hạn K chỉ hỗ trợ **điều tra**, không thay thế full findings; eviction hoặc parallelism không được làm mất corrections và rule coverage. Với **DATA_QUALITY**, tối ưu chỉ có ý nghĩa khi các kết quả Java vẫn **chính xác theo logical grain, tái lập được, truy vết được và bảo vệ quality gates**.
