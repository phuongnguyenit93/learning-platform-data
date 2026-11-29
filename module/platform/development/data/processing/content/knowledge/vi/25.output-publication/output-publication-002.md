# Phân biệt bổ sung, thay thế và cập nhật theo khóa

## 1. Tính toán đúng nhưng công bố sai vẫn có thể làm kết quả sai

Trong **DATA_PROCESSING**, pipeline đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc các nền tảng batch, streaming và xử lý phân tán. Kết quả cuối không chỉ phụ thuộc thuật toán tính toán; nó còn phụ thuộc vào **cách công bố** (publication) xuống database, file, object storage hoặc luồng sự kiện.

Giả sử một báo cáo doanh thu theo vùng được tính chính xác. Một số lỗi sau vẫn có thể xảy ra:

- Mỗi lần retry, job **chèn thêm** cùng bốn dòng tổng hợp, khiến consumer cộng hai lần.
- Job chạy lại duy nhất ngày 29/11 nhưng **ghi đè cả bảng** chứa kết quả của 365 ngày.
- Job **upsert** hai vùng đang còn đơn nhưng quên xóa vùng không còn đơn; dòng cũ vẫn hiện.
- Hai worker ghi cùng một khóa: revision cũ hoàn thành sau revision mới và **ghi lùi trạng thái**.
- Một tập kết quả nhiều partition bị công bố **dở dang**; consumer đọc nửa mới, nửa cũ.
- Sink đã ghi nhưng checkpoint nguồn chưa chốt; replay tạo **side effect trùng**.
- Một sự kiện đến muộn làm thay đổi cửa sổ đã công bố nhưng hệ thống không có quy tắc **đính chính**.

Ba mô hình thường gặp:

- **Append (bổ sung)**: thêm một fact/event/row mới, không tự sửa hoặc xóa row trước.
- **Replace/overwrite (thay thế)**: công bố một **tập kết quả hoàn chỉnh** thay cho tập cũ trong một **phạm vi (scope)** xác định.
- **Upsert (cập nhật theo khóa)**: insert khi khóa chưa có, update khi khóa đã có; xóa cần một **delete/tombstone** hoặc quy tắc tương đương.

**Điểm trọng tâm:** append một ảnh mới không có nghĩa thay ảnh cũ; upsert các khóa được gửi **không** có nghĩa xóa những khóa không được gửi; replace toàn scope **không** có nghĩa được phép thay mọi scope khác.

Bài học đi từ hợp đồng đầu ra, ví dụ số học, Java 17 minh họa ba mô hình, đến consistency, retry, checkpoint, phân tán, window và kiểm thử.

## 2. Bảng so sánh append, replace và upsert

| Tiêu chí | Append | Replace | Upsert |
| --- | --- | --- | --- |
| Đơn vị tác động | Một fact/event mới | **Toàn tập** của publication scope | Những **khóa** được nêu |
| Dữ liệu cũ | Giữ nguyên, thêm row | Thay bằng tập mới trong scope | Khóa được cập nhật đổi giá trị; khóa không nhắc đến giữ nguyên |
| Khóa chính | Event/operation ID để chống trùng khi retry | Scope + result version + commit ID | Stable output key + key revision/sequence |
| Trường hợp điển hình | Audit log, immutable facts, signed deltas | Báo cáo snapshot của ngày/kỳ | Current entity, materialized view, keyed aggregate |
| Xóa một group biến mất | Không tự xóa | Group không có trong snapshot mới sẽ biến mất | Phải gửi DELETE/tombstone |
| Replay của thao tác cũ | Có thể append thêm một row | Có thể idempotent với cùng scope/version/payload | Có thể idempotent với cùng key/revision/payload |
| Atomic nhiều key | Không tự bảo đảm | Có thể đạt bằng transaction/manifest commit | Thường chỉ atomic từng key nếu sink hỗ trợ |
| Phương thức consumer | Đọc event log/fold deltas/chọn version | Đọc đúng bản snapshot committed | Đọc current rows hoặc áp changelog |
| Rủi ro phổ biến | Đếm trùng các ảnh tổng hợp | Xóa nhầm phạm vi, công bố dở | Stale key, thiếu tombstone, revision cũ ghi đè |

Tên API như `INSERT`, `mode("overwrite")` hay `ON CONFLICT UPDATE` **không tự chứng minh tính đúng**. Cần biết sink hỗ trợ transaction, khóa duy nhất, khả năng thay partition, cách đọc snapshot và chính sách retry cụ thể.

## 3. Chốt grain, key, scope và version trước khi ghi

Các khóa khác nhau trả lời những câu hỏi khác nhau:

| Khái niệm | Ví dụ | Mục đích |
| --- | --- | --- |
| Source event ID | `(sourceId,eventId)` | Khử retry cùng sự kiện |
| Entity key | `(tenantId,orderId)` | Chọn current revision, retract giá trị cũ |
| Output key | `(businessDate,tenantId,region,currency)` | Một row aggregate hiện hành |
| Publication scope | `(reportId,businessDate,ruleVersion)` | Tập kết quả cần replace |
| Source cut | `snapshot-2026-11-29-0215` | Chốt tập input có thẩm quyền |
| Result version | `v1,v2,v3` | Lịch sử bản công bố/correction |
| Key revision | `revision=11` của HCM | Thứ tự thay đổi một output key |
| Writer epoch | `lease-epoch=42` | Chặn writer đã mất quyền |
| Attempt ID | `attempt-2` | Truy vết lần thực thi, **không phải business version** |

**Grain** nghĩa là một output row đại diện đúng một cái gì: một giao dịch, một đơn hiện hành, một nhóm theo ngày, một cửa sổ event time hay một delta. Khóa cần đầy đủ các chiều phân biệt. Nếu output key chỉ gồm `region`, kết quả HCM của ngày sau sẽ đè ngày trước, hoặc tenant B sẽ đè tenant A.

### 3.1. Bốn kiểu version không được đánh đồng

- **Revision của entity**: thứ tự thay đổi của một đơn `(tenantId,orderId)`.
- **Revision của output key**: thứ tự các kết quả cập nhật cho một nhóm `(date,tenant,region,currency)`.
- **Result version**: phiên bản của **toàn bộ snapshot báo cáo**.
- **Attempt ID**: lần chạy kỹ thuật, có thể thay khi retry **cùng một logical operation**.

Ví dụ worker P1 retry ba lần không có nghĩa báo cáo nghiệp vụ phải tăng thêm ba version. Một version mới chỉ được tạo khi contract/source cut/correction hợp lệ yêu cầu.

### 3.2. Snapshot đầy đủ khác partial

Nếu P1 chỉ tính doanh thu HCM, nó có thể phát **partial aggregate**. Nó không có quyền replace toàn báo cáo bao gồm HCM, HN và DN, trừ khi contract tuyên bố scope chỉ là dữ liệu của riêng P1. Khi muốn công bố **full snapshot**, phải đối soát đủ tất cả source partitions và key coverage trước khi thay.

## 4. Ví dụ xuyên suốt: snapshot v1 được đính chính thành v2

Báo cáo đơn hàng hiện hành của **tenant A**, ngày **2026-11-29**, tất cả tiền tính bằng **USD cents**. Đầu vào đã xử lý duplicate/revision theo `(tenantId,orderId)`; các đơn dưới đây đều `CONFIRMED`.

### 4.1. Snapshot đầu tiên (v1)

| Order | Region | Amount cents |
| --- | --- | ---: |
| O01 | HCM | 10000 |
| O02 | HCM | 20000 |
| O03 | HN | 12000 |

Kết quả v1:

| Group | Sum | Count |
| --- | ---: | ---: |
| A/HCM | 30000 | 2 |
| A/HN | 12000 | 1 |
| **Tổng** | **42000** | **3** |

### 4.2. Snapshot sau correction (v2)

O02 sửa tiền từ 20000 xuống 15000; O03 đổi vùng HN thành DN đồng thời sửa tiền từ 12000 xuống 8000.

| Order | Region | Amount cents |
| --- | --- | ---: |
| O01 | HCM | 10000 |
| O02 | HCM | 15000 |
| O03 | DN | 8000 |

Kết quả v2:

| Group | Sum | Count |
| --- | ---: | ---: |
| A/HCM | 25000 | 2 |
| A/DN | 8000 | 1 |
| **Tổng** | **33000** | **3** |

So với v1:

- HCM phải thành `(25000,2)`, giảm 5000.
- HN **không còn xuất hiện**.
- DN phải xuất hiện với `(8000,1)`.
- Tổng tiền giảm 9000, số đơn vẫn là 3.

### 4.3. Append hai ảnh snapshot vào cùng bảng

~~~text
v1: A/HCM 30000 2
v1: A/HN  12000 1
v2: A/HCM 25000 2
v2: A/DN   8000 1
~~~

Nếu consumer cộng mọi row như những đóng góp độc lập:

\[
42000+33000=75000
\]

thì **sai** so với trạng thái hiện hành v2 là 33000. Append snapshots chỉ hợp lệ nếu có `resultVersion` và consumer biết **chọn một version hoàn chỉnh**, không cộng mọi ảnh.

### 4.4. Replace đúng phạm vi

Sau khi v2 được commit, **tập current rows của phạm vi ngày** chỉ gồm A/HCM và A/DN. A/HN cũ **biến mất**, không cần một thao tác xóa riêng trên từng group nếu replace thực sự bao trùm scope.

### 4.5. Upsert nhưng quên HN

~~~text
A/HCM = 25000
A/HN  = 12000  <- stale row
A/DN  =  8000
~~~

Tổng bị thành 45000 thay vì 33000. Upsert HCM và DN **không tự động xóa HN**. Cần gửi delete/tombstone cho HN, hoặc thay snapshot toàn scope.

## 5. Append: thêm facts hoặc change events không sửa dòng trước

### 5.1. Khi nào append phù hợp?

- **Immutable facts**: mỗi event ID mô tả một nghiệp vụ mới, ví dụ một giao dịch có định danh riêng.
- **Audit trail**: lưu từng thay đổi, gồm `sourceVersion,operationType,who/when` nếu được phép.
- **Signed delta stream**: mỗi delta `+/-amount` có định danh và consumer biết fold vào state.
- **Result history**: lưu lại mọi report version, consumer chỉ đọc bản đã commit được chỉ định.
- **Final-only window**: một event-time window được phát đúng một lần theo chính sách và correction ngoài hạn được giải quyết riêng.

### 5.2. Append không idempotent mặc định

~~~text
Attempt 1: append E01 thành công
ACK bị mất
Attempt 2: append E01 lại
Output có thể chứa E01 hai lần
~~~

Một cơ chế idempotent có thể dùng `(sourceId,eventId)`, unique constraint, transactional append hoặc consumer dedup. Nếu lấy `attemptId` mới làm định danh sự kiện, mỗi lần retry tạo **một logical fact mới sai**.

### 5.3. Append changelog không giống append current snapshots

Một event log có thể chứa:

~~~text
O02 revision 1: HCM amount=20000
O02 revision 2: HCM amount=15000
O03 revision 1: HN amount=12000
O03 revision 2: DN amount=8000
~~~

Dữ liệu trên là **lịch sử**, không phải bốn đơn khác nhau. Consumer cần chọn current revision, hoặc dùng `UPDATE_BEFORE/UPDATE_AFTER` hay delta/retraction có nghĩa rõ. Cộng tất cả amount sẽ làm sai báo cáo.

Nếu muốn khai thác event log để tái tạo trạng thái, phải chốt **ordering và replay horizon**, giải quyết tombstone, idempotency và giao thức checkpoint. Append không thay thế bước dựng current state.

## 6. Replace: thay toàn tập trong một phạm vi có thẩm quyền

Replace xuất bản một **snapshot hoàn chỉnh** cho một scope, thay cho tập cũ của scope đó. Scope có thể là:

- Toàn `(reportId,businessDate,ruleVersion)`.
- Một output partition `(businessDate,tenantId)` nếu candidate chứa **toàn bộ** dữ liệu của partition đó.
- Một snapshot window/kỳ đã được chốt.
- Một thế hệ manifest dẫn đến một tập file kết quả.

### 6.1. Không overwrite quá rộng

Nếu bảng lưu 365 ngày và job chỉ recompute 29/11:

- **Đúng**: thay scope ngày 29/11.
- **Sai**: xóa toàn bảng 365 ngày rồi chỉ ghi dữ liệu ngày 29/11.
- **Sai**: append v2 vào cùng partition mà consumer vẫn cộng các rows v1.

Nêu chính xác phạm vi `WHERE businessDate=...` hoặc cơ chế partition replacement của sink; đừng viết mỗi “overwrite”.

### 6.2. Staging rồi commit một lần

~~~mermaid
flowchart TD
    A["Chốt source cut, rule, scope"] --> B["Ghi toàn bộ candidate v2 vào staging"]
    B --> C["Kiểm tra manifest, sum/count, key, checksum"]
    C --> D{"Quality gate PASS?"}
    D -- "Không" --> E["Không đổi bản đang công bố"]
    D -- "Có" --> F["Atomic/conditional commit result v2"]
    F --> G["Consumer chỉ đọc bản v2 đã commit"]
    G --> H["Dọn staging và bản cũ theo retention"]
~~~

Một tập nhiều file trên object storage **không tự được thay nguyên tử** chỉ vì từng file ghi thành công. Có thể cần transaction log hoặc **atomic manifest pointer**. Với database, cần transaction hoặc cơ chế swap/partition replacement thực sự đúng mức cô lập.

### 6.3. Delete-then-insert dễ làm consumer thấy khoảng trống

~~~text
DELETE rows for report day=29
-- crash sau DELETE đã commit
INSERT rows for day=29 chưa chạy
~~~

Nếu DELETE và INSERT không có transaction hay versioned swap, consumer có thể thấy bảng rỗng hoặc thiếu nhóm. Cách an toàn là **staging đầy đủ → quality gate → publish pointer/transaction một lần**, sau đó mới dọn bản cũ.

### 6.4. Full replace phải có chứng cứ full

Một candidate có sum/count nội bộ cân bằng vẫn có thể **thiếu P2**. Cần source manifest/cut độc lập, đủ source partitions và các đối chiếu grain, key, currency, schema/rule/reference versions. Nếu không có bằng chứng về completeness, không được ghi `FINAL` chỉ vì job đã xuất một số file.

## 7. Upsert: thay đúng khóa và xử lý xóa một cách tường minh

### 7.1. Stable output key là điều kiện bắt buộc

Một khóa có thể là:

\[
K=(businessDate,tenantId,region,currency,ruleVersion).
\]

Không dùng `region` trần vì lẫn ngày/tenant/currency. Không dùng `attemptId` như một phần của business key vì retry sẽ sinh **khóa mới** thay vì cập nhật giá trị cũ.

### 7.2. Upsert phải có revision guard khi nguồn có cập nhật

~~~text
HCM revision 10: amount=30000
HCM revision 11: amount=25000
~~~

Nếu RPC của revision 10 hoàn thành sau RPC của revision 11, một sink “last arrival wins” có thể **lùi về 30000**. Quy tắc an toàn khi revision có thứ tự thẩm quyền:

- `incomingRevision > currentRevision`: nhận nếu dữ liệu hợp lệ.
- `incomingRevision == currentRevision`, cùng payload: **retry idempotent**.
- `incomingRevision == currentRevision`, khác payload: **conflict**.
- `incomingRevision < currentRevision`: **stale**, từ chối hoặc bỏ theo chính sách có quan sát.

Không dùng giờ máy của worker làm business order nếu hợp đồng cần revision nguồn; đồng hồ có thể lệch và completion order không ổn định.

### 7.3. Tombstone cần giữ đủ lâu

Khi HN biến mất:

~~~text
key=(day=2026-11-29,tenant=A,region=HN,currency=USD)
revision=2
operation=DELETE
~~~

Nếu chỉ xóa vật lý row HN rồi không giữ revision guard, một bản upsert revision 1 đến muộn có thể **phục sinh HN**. Tombstone chứa key và revision giúp từ chối bản cũ. Retention của tombstone cần bao phủ replay horizon hoặc phải có guard lâu bền khác.

### 7.4. Upsert nhiều khóa không đồng nghĩa replace toàn scope

Để chuyển từ v1 sang v2 phải thực hiện:

~~~text
UPSERT HCM=(25000,2)
DELETE HN
UPSERT DN=(8000,1)
~~~

Mỗi thao tác có thể atomic **theo một khóa**, nhưng consumer đọc giữa ba thao tác vẫn có thể thấy ảnh pha trộn. Nếu báo cáo đòi **snapshot nhiều khóa nhất quán**, cần transaction đa dòng, ghi versioned rows rồi chuyển published pointer, hoặc changelog có transaction/commit marker.

### 7.5. Đổi khóa cần rút đóng góp cũ

Khi O03 chuyển HN→DN:

\[
\Delta HN=(-12000,-1),\qquad
\Delta DN=(+8000,+1).
\]

Một upsert chỉ ở DN không biết gì về HN nếu operator không giữ **before state**. Phải tính retraction/correction đúng theo entity key, hoặc recompute và replace full snapshot của phạm vi.

## 8. Bảng lựa chọn theo cách consumer đọc

| Nhu cầu | Mode ưu tiên cân nhắc | Điều kiện |
| --- | --- | --- |
| Lưu lịch sử giao dịch immutable | Append | Event ID, replay dedup |
| Bảng current entity | Upsert | Entity key, revision guard, tombstone |
| Báo cáo đầy đủ một ngày | Replace | Đủ input, quality gate, atomic/versioned publish |
| Recompute ngày cũ khi late event đến | Replace phiên bản mới | Consumer chọn latest committed version |
| Chỉ các nhóm thay đổi được gửi | Upsert | Có cả tập keys cần delete |
| Aggregate stream phát deltas | Append có signed changes | Idempotent delta ID, consumer hiểu fold |
| Aggregate stream phát current totals | Upsert | Stable group/window key, monotonic revision |
| Cần current snapshot xuyên nhiều nhóm | Replace hoặc multi-key transaction | Upsert rời rạc chưa đủ |
| Dữ liệu được tách nhiều file | Replace manifest | Không để consumer đọc staging |
| Bản báo cáo phải có audit mọi lần sửa | Append history + published pointer | Không cộng các snapshots như facts |

**Quy tắc:** hãy viết xuống hợp đồng consumer rằng dữ liệu là **fact mới**, **ảnh snapshot** hay **changelog/delta**, và cùng thống nhất cách nhận biết phiên bản đã commit. Không để consumer suy ngữ nghĩa từ tên file hay tên API.


## 9. Java 17: ba mode trong một ví dụ tự chứa

Chương trình sau mô phỏng một sink trong **một JVM**, bằng Java 17 và Java Collections. Mục đích là nhìn rõ **hệ quả logic của từng kiểu ghi**, không phải triển khai database hoặc broker thực.

- `AppendAudit` chỉ cho phép **một eventId gắn với một payload**. Retry cùng ID/payload là no-op; cùng ID khác nội dung bị từ chối. Đây là hành vi **idempotent append do ta thêm vào**, không phải tính chất của mọi append sink.
- `ReplaceStore` giữ **một snapshot hoàn chỉnh cho mỗi Scope**. Candidate phải khớp `expectedSum/expectedCount`, không chứa group ngoài scope, và có version tăng đơn điệu. Retry cùng version/payload được phép.
- `UpsertStore` giữ **latest revision theo GroupKey**. Sự kiện xóa là tombstone kèm revision; stale update bị từ chối.
- Mã mô phỏng đúng trường hợp HCM sửa giá trị, HN bị xóa và DN được thêm vào.
- Kết quả cần được đối chiếu với snapshot v2 từ bảng ở mục 4.

### 9.1. Mã chạy độc lập trên Java 17

~~~java
import java.time.LocalDate;
import java.util.*;

public final class PublicationModesExample {
    private PublicationModesExample() {}

    private static void required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing " + field);
        }
    }

    public record Scope(LocalDate day, String ruleVersion) {
        public Scope {
            Objects.requireNonNull(day, "day");
            required(ruleVersion, "ruleVersion");
        }
    }

    public record GroupKey(
            Scope scope,
            String tenantId,
            String region,
            String currency) {
        public GroupKey {
            Objects.requireNonNull(scope, "scope");
            required(tenantId, "tenantId");
            required(region, "region");
            required(currency, "currency");
        }
    }

    public record Totals(long sumMinor, long count) {
        public Totals {
            // Ví dụ: nhóm đơn active có sum>=0, count>0.
            // Refund/delta âm cần contract khác.
            if (sumMinor < 0 || count <= 0) {
                throw new IllegalArgumentException(
                        "Invalid group totals");
            }
        }
    }

    public record AuditEvent(String eventId, String payload) {
        public AuditEvent {
            required(eventId, "eventId");
            required(payload, "payload");
        }
    }

    public static final class AppendAudit {
        private final Map<String, AuditEvent> events =
                new LinkedHashMap<>();

        public synchronized void append(AuditEvent event) {
            Objects.requireNonNull(event, "event");
            AuditEvent previous = events.putIfAbsent(
                    event.eventId(), event);

            if (previous != null && !previous.equals(event)) {
                throw new IllegalStateException(
                        "Conflicting event ID: " + event.eventId());
            }
        }

        public synchronized List<AuditEvent> readAll() {
            return List.copyOf(events.values());
        }
    }

    public record PublishedSnapshot(
            long version,
            Map<GroupKey, Totals> groups) {
        public PublishedSnapshot {
            if (version <= 0) {
                throw new IllegalArgumentException(
                        "version must be positive");
            }
            groups = Map.copyOf(
                    Objects.requireNonNull(groups, "groups"));
        }
    }

    public static final class ReplaceStore {
        private final Map<Scope, PublishedSnapshot> latest =
                new HashMap<>();

        // Thay toàn bộ các group của một scope sau
        // khi candidate vượt các kiểm tra nội bộ.
        public synchronized void publish(
                Scope scope,
                long version,
                Map<GroupKey, Totals> completeGroups,
                long expectedSum,
                long expectedCount) {

            Objects.requireNonNull(scope, "scope");
            Map<GroupKey, Totals> immutable = Map.copyOf(
                    Objects.requireNonNull(
                            completeGroups, "completeGroups"));

            long actualSum = 0L;
            long actualCount = 0L;

            for (var entry : immutable.entrySet()) {
                if (!entry.getKey().scope().equals(scope)) {
                    throw new IllegalArgumentException(
                            "Row outside publication scope");
                }

                actualSum = Math.addExact(
                        actualSum, entry.getValue().sumMinor());
                actualCount = Math.addExact(
                        actualCount, entry.getValue().count());
            }

            if (actualSum != expectedSum
                    || actualCount != expectedCount) {
                throw new IllegalStateException(
                        "Candidate fails sum/count quality gate");
            }

            PublishedSnapshot candidate =
                    new PublishedSnapshot(version, immutable);
            PublishedSnapshot previous = latest.get(scope);

            if (previous != null) {
                if (version == previous.version()
                        && candidate.equals(previous)) {
                    return; // Retry cùng nội dung.
                }
                if (version <= previous.version()) {
                    throw new IllegalStateException(
                            "Stale or conflicting result version");
                }
            }

            // Atomic reference replacement chỉ bên trong JVM.
            latest.put(scope, candidate);
        }

        public synchronized PublishedSnapshot current(
                Scope scope) {
            return latest.get(scope);
        }
    }

    public record VersionedRow(
            long revision,
            Totals value,
            boolean deleted) {
        public VersionedRow {
            if (revision <= 0) {
                throw new IllegalArgumentException(
                        "revision must be positive");
            }
            if ((deleted && value != null)
                    || (!deleted && value == null)) {
                throw new IllegalArgumentException(
                        "Invalid tombstone/value combination");
            }
        }
    }

    public static final class UpsertStore {
        private final Map<GroupKey, VersionedRow> rows =
                new HashMap<>();

        public synchronized void apply(
                GroupKey key, VersionedRow incoming) {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(incoming, "incoming");

            VersionedRow previous = rows.get(key);

            if (previous != null) {
                if (incoming.revision() < previous.revision()) {
                    throw new IllegalStateException(
                            "Stale keyed update for " + key);
                }

                if (incoming.revision() == previous.revision()) {
                    if (incoming.equals(previous)) {
                        return; // Retry không làm đổi state.
                    }
                    throw new IllegalStateException(
                            "Conflicting revision for " + key);
                }
            }

            // Giữ cả tombstone để ngăn replay cũ phục sinh.
            rows.put(key, incoming);
        }

        public synchronized Map<GroupKey, Totals> visible(
                Scope scope) {
            Objects.requireNonNull(scope, "scope");
            Map<GroupKey, Totals> result = new HashMap<>();

            for (var entry : rows.entrySet()) {
                if (entry.getKey().scope().equals(scope)
                        && !entry.getValue().deleted()) {
                    result.put(
                            entry.getKey(),
                            entry.getValue().value());
                }
            }
            return Map.copyOf(result);
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Scope scope = new Scope(
                LocalDate.of(2026, 11, 29),
                "confirmed-v1");

        GroupKey hcm = new GroupKey(
                scope, "A", "HCM", "USD");
        GroupKey hn = new GroupKey(
                scope, "A", "HN", "USD");
        GroupKey dn = new GroupKey(
                scope, "A", "DN", "USD");

        // APPEND: event ID trùng cùng nội dung là retry.
        AppendAudit audit = new AppendAudit();
        audit.append(new AuditEvent("E01", "O01-confirmed"));
        audit.append(new AuditEvent("E02", "O02-confirmed"));
        audit.append(new AuditEvent("E03", "O03-confirmed"));
        audit.append(new AuditEvent("E01", "O01-confirmed"));

        check(audit.readAll().size() == 3,
                "Duplicate append was not suppressed");

        Map<GroupKey, Totals> v1 = Map.of(
                hcm, new Totals(30000L, 2L),
                hn, new Totals(12000L, 1L));
        Map<GroupKey, Totals> v2 = Map.of(
                hcm, new Totals(25000L, 2L),
                dn, new Totals(8000L, 1L));

        // REPLACE: bản v2 chứa đúng hai nhóm hiện hành.
        ReplaceStore replacements = new ReplaceStore();
        replacements.publish(
                scope, 1L, v1, 42000L, 3L);
        replacements.publish(
                scope, 2L, v2, 33000L, 3L);
        replacements.publish(
                scope, 2L, v2, 33000L, 3L);

        PublishedSnapshot published =
                replacements.current(scope);
        check(published.version() == 2L
                && published.groups().equals(v2)
                && !published.groups().containsKey(hn),
                "Replace kept a stale group");

        // UPSERT: cập nhật HCM, xóa HN và thêm DN.
        UpsertStore upserts = new UpsertStore();
        upserts.apply(
                hcm, new VersionedRow(
                        1L, new Totals(30000L, 2L), false));
        upserts.apply(
                hn, new VersionedRow(
                        1L, new Totals(12000L, 1L), false));

        upserts.apply(
                hcm, new VersionedRow(
                        2L, new Totals(25000L, 2L), false));
        upserts.apply(
                hn, new VersionedRow(2L, null, true));
        upserts.apply(
                dn, new VersionedRow(
                        1L, new Totals(8000L, 1L), false));

        // Retry cùng revision/payload phải là no-op.
        upserts.apply(
                hcm, new VersionedRow(
                        2L, new Totals(25000L, 2L), false));

        check(upserts.visible(scope).equals(v2),
                "Upsert view differs from expected v2");

        boolean staleRejected = false;
        try {
            upserts.apply(
                    hn, new VersionedRow(
                            1L, new Totals(12000L, 1L), false));
        } catch (IllegalStateException expected) {
            staleRejected = true;
        }

        check(staleRejected,
                "Old update resurrected a deleted key");

        System.out.println(
                "APPEND_EVENTS=" + audit.readAll().size());
        System.out.println(
                "REPLACE_VERSION=" + published.version());
        System.out.println(
                "REPLACE_GROUPS=" + published.groups().size());
        System.out.println(
                "UPSERT_EQUALS_REPLACE="
                        + upserts.visible(scope).equals(v2));
        System.out.println(
                "HN_TOMBSTONED="
                        + !upserts.visible(scope).containsKey(hn));
        System.out.println(
                "STALE_REJECTED=" + staleRejected);
    }
}
~~~

### 9.2. Kết quả dự kiến

~~~text
APPEND_EVENTS=3
REPLACE_VERSION=2
REPLACE_GROUPS=2
UPSERT_EQUALS_REPLACE=true
HN_TOMBSTONED=true
STALE_REJECTED=true
~~~

`REPLACE_GROUPS=2` nghĩa là **hai row aggregate**, không phải hai đơn hàng. Hai nhóm A/HCM và A/DN có `sum(count)=3` vì tổng cộng vẫn có ba đơn.

### 9.3. Tính đúng của ví dụ không được diễn giải quá mức

- `AppendAudit` tự bổ sung cơ chế dedup theo event ID. **Append sink thật có thể vẫn thêm trùng** nếu không có unique constraint/transaction/consumer dedup.
- `ReplaceStore.publish` chỉ cập nhật tham chiếu immutable map bằng `synchronized` trong một JVM. **Không có transaction bền vững**, source manifest hoặc storage commit nào trong code.
- `UpsertStore` tuần tự hóa cập nhật từng key, nhưng **không cập nhật HCM, HN, DN như một transaction nhiều khóa**. Consumer có thể nhìn thấy ảnh trung gian.
- `VersionedRow(deleted=true)` giữ revision của tombstone. Nếu xóa revision guard quá sớm, replay event cũ có thể phục sinh key.
- `Totals` coi kết quả group đơn active là sum không âm và count dương. Với return/refund hoặc signed delta, **cần hợp đồng khác**; âm delta không có nghĩa là lỗi dữ liệu.
- `Math.addExact` trong quality gate không cho `long` âm thầm tràn. Nếu báo cáo có nhiều currency, không cộng chúng khi chưa chuẩn hóa đơn vị và reference version.
- `Map.copyOf` ngăn sửa ngầm kết quả đã công bố trong JVM; không tự có checksum, WAL, checkpoint, ACL hay fencing giữa máy.

### 9.4. Tại sao `HashMap.putAll` không phải upsert production?

`putAll` có thể thay giá trị theo khóa **trong bộ nhớ**, nhưng không cung cấp:

- Quy tắc chọn revision cũ/mới.
- Idempotency khi chạy lại source.
- Một transaction bền vững ở sink.
- Unique constraint do server xác nhận.
- Delete/tombstone và chống phục sinh.
- Atomic nhiều khóa.
- Fencing ngăn writer đã mất quyền.

Dùng các cấu trúc Java Collections để **hiểu thuật toán**, sau đó thiết kế publish protocol theo tính năng thật của database/broker/object store.

## 10. Batch: replace scope sau quality gate

Một job batch có thể đọc một snapshot hữu hạn và cần xuất báo cáo ngày. Khi đó **replace bản hoàn chỉnh** thường dễ xác định:

1. Chốt input snapshot, source manifest và rule/reference version.
2. Mỗi worker tính partial vào staging, gắn `partitionId` và `attemptId`.
3. Chọn **một committed partial cho mỗi partition logic**.
4. Merge và đối soát `sum/count`, output grain, unique groups, currency.
5. Viết candidate output vào một version mới.
6. Quality gate kiểm tra **đủ source partitions** và dữ liệu hợp lệ.
7. Chuyển published pointer/transaction một lần, với version guard/fencing.
8. Giữ bản cũ trong retention để rollback và audit nếu cần.

Một worker chỉ có 20% input không được replace **cả** báo cáo nếu còn thiếu 80%. Nếu đầu ra theo từng tenant/day và mỗi worker có đủ **một tenant/day riêng**, có thể replace từng scope con với manifest thích hợp.

### 10.1. Partial được tính chưa có nghĩa partial đã commit

~~~text
Read input -> computed in RAM
            -> written to staging
            -> selected as committed partial
            -> all partitions covered
            -> global result validated
            -> publication committed
~~~

Crash ở mỗi điểm tạo hậu quả khác nhau. Nếu job đã ghi staging nhưng chết trước commit, consumer không được coi staging là FINAL. Nếu sink commit thành công nhưng ACK thất lạc, retry phải có cách nhận diện cùng logical publication.

## 11. Streaming và micro-batch: snapshot, delta và current value

Một stream có các micro-batch:

~~~text
Micro-batch 1: HCM nhận +100
Micro-batch 2: HCM nhận +50
Current total: HCM=150
~~~

Ba cách phát:

- **Append facts/deltas:** phát `+100` và `+50` với operation IDs duy nhất; consumer fold thành 150.
- **Upsert current value:** phát `HCM=100` rồi `HCM=150` với revision tăng.
- **Replace một snapshot đã chốt:** xuất bản full current state theo một source cut/epoch đã xác định.

**Sai:** append hai ảnh `HCM=100` và `HCM=150` rồi consumer cộng thành 250. Phải phân biệt một **đóng góp mới** với một **ảnh trạng thái mới**.

### 11.1. Ranh giới micro-batch không phải ranh giới nghiệp vụ

Một micro-batch có thể chứa nửa đầu của một cửa sổ count/event time. Nếu job replace toàn window sau mỗi micro-batch nhưng bản đang có chưa đủ dữ liệu, phải gắn trạng thái **PRELIMINARY**. Không gọi snapshot dở là FINAL chỉ vì micro-batch kết thúc.

### 11.2. Một stream không có EOF toàn cục

Trong streaming vô hạn, “kết quả cuối” phải chỉ một **source offset cut, event-time window hoặc commit epoch**. Upsert keyed aggregates phù hợp cho dashboard current view, còn replace có thể phù hợp cho snapshot định kỳ hoặc bản correction sau khi cửa sổ đã chốt. Append change log phù hợp khi consumer cần lịch sử và có đủ state để tái dựng.

## 12. Event-time window và sự kiện đến muộn

Với một window:

\[
W=[startInclusive,endExclusive)
\]

Output key có thể là:

\[
(tenantId,groupKey,windowStart,windowEnd,currency,ruleVersion).
\]

Nếu có late event còn nằm trong **allowed lateness** của window, aggregate đã phát có thể thay đổi:

- Nếu phát **append** các snapshot, consumer phải chọn version mới nhất hoặc hiểu retract; không cộng hai tổng tuyệt đối.
- Nếu phát **upsert**, cần revision tăng theo `(groupKey,window)`.
- Nếu phát **replace**, cần candidate window/kỳ **hoàn chỉnh** và atomic publish.
- Nếu chỉ phát `FINAL` một lần, chính sách phải nói rõ xử lý event nằm ngoài grace.

**Watermark** là tín hiệu tiến độ event time theo một chính sách, không phải source offset hay bằng chứng tuyệt đối mọi event trước đó đã đến. Late correction sau FINAL thường là một **result version mới**; không nên giả nó là retry cùng snapshot/rule/source cut cũ.

### 12.1. Khi dimension/version đổi

Một báo cáo doanh thu theo `customerTier` có thể phải được tính lại khi bảng tham chiếu tier thay đổi. Nếu một đơn chuyển từ GOLD sang SILVER, cần rút contribution khỏi GOLD và cộng SILVER hoặc replace snapshot đúng scope. Phải lưu `dimensionVersion` hoặc `asOfTime` để giải thích vì sao tập nhóm thay đổi.

### 12.2. Khi một group biến mất

Một group không còn record eligible có thể **không xuất hiện trong kết quả aggregate mới**. Nếu sink dùng upsert, đây **không phải một lệnh xóa**. Cần so danh sách keys cũ/mới hoặc nhận delta/tombstone có thẩm quyền. Nếu sink dùng replace đúng scope, group cũ sẽ biến mất sau khi commit.


## 13. Retry, checkpoint và commit là một hợp đồng

### 13.1. Bốn mốc không tương đương

| Mốc | Ý nghĩa | Đã được công bố an toàn? |
| --- | --- | --- |
| **READ** | Reader nhận event từ source | Chưa |
| **COMPUTED** | Worker tính map/sum trong RAM | Chưa |
| **STAGED** | Candidate/partial được ghi ở khu vực chờ | Chưa chắc |
| **VALIDATED** | Quality gate PASS | Chưa, nếu chưa commit |
| **PUBLISHED** | Sink xác nhận commit/version có thẩm quyền | Có trong phạm vi giao thức sink |
| **SOURCE CHECKPOINTED** | Source position và state được chốt nhất quán | Cần kiểm tra cùng ranh giới với output |

Một pipeline nhận event từ log, tính aggregate trong RAM rồi commit source offset **trước khi** sink có kết quả bền vững có thể **mất đóng góp** sau crash. Ngược lại, nếu sink đã append thành công nhưng checkpoint nguồn chưa tiến, replay có thể tạo **bản sao**.

**Exactly-once end-to-end không tự được tạo ra** từ `upsert`, `ConcurrentHashMap` hay source offset. Nó phụ thuộc giao thức connector nguồn, state backend, checkpoint, sink transaction/idempotency và consumer.

### 13.2. Append sau ACK thất lạc

~~~text
Source event E01 -> sink append thành công
ACK bị mất
Worker retry E01
~~~

Nếu không có stable event ID và dedup, sink có thể ghi hai bản E01. Một `attemptId` mới không được làm logical event ID mới. Khi sink có unique key/transaction hoặc consumer dedup đủ retention, retry có thể trở thành no-op.

### 13.3. Replace sau crash

~~~text
Candidate v2 được staging, quality gate PASS
Commit v2 thành công
Worker crash trước khi nhận ACK
Worker retry cùng (scope, resultVersion, payload)
~~~

Nếu sink nhận diện cùng logical publication, retry có thể trả kết quả đã commit mà **không tạo thêm phiên bản**. Nếu mỗi lần retry tự tăng version, một lỗi kỹ thuật sẽ bị hiểu sai thành nhiều bản correction nghiệp vụ.

### 13.4. Upsert sau khôi phục checkpoint cũ

~~~text
HN revision 2 = DELETE đã commit
Worker restart từ state/offset trước đó
Replay HN revision 1 = 12000
~~~

Nếu tombstone/revision guard còn hiệu lực, revision 1 bị từ chối. Nếu logic chỉ dùng `put(key,value)`, HN có thể bị **phục sinh** dù correction đã công bố.

**Checkpoint phải bao gồm thông tin cần cho phép so version, dedup, keyed state, open windows/timers và source positions** theo giao thức engine. Không checkpoint chỉ `sum` rồi giả có thể tiếp tục đúng khi sự kiện bị replay.

## 14. Xử lý phân tán: chỉ một partial và một lần commit có thẩm quyền

Một report có ba source partitions `P0,P1,P2`. Worker A ghi partial P1 rồi chết trước khi scheduler nhận ACK; worker B chạy lại P1:

~~~text
P1 attempt-1 => (sum=7000,count=3)
P1 attempt-2 => (sum=7000,count=3)
~~~

Cộng cả hai partial là **sai**, dù `sum/count` có tính kết hợp. Giải pháp:

1. Chốt `sourceSnapshotId`, `ruleVersion`, expected partition manifest.
2. Mỗi worker ghi partial vào staging, có `partitionId` và `attemptId`.
3. Chọn đúng **một committed partial** cho mỗi `(logicalRun,snapshotId,partitionId,ruleVersion)`.
4. Merge những partial hợp lệ, kiểm tra đủ coverage và không có partition chồng.
5. Đối soát `sum/count`, số keys, grain, currency và điều kiện dữ liệu.
6. Ghi candidate `resultVersion` mới vào staging.
7. Commit version bằng transaction/manifest pointer có điều kiện.
8. Cho consumer đọc bản vừa commit, không đọc attempt/staging dở dang.

### 14.1. Fencing owner cũ

Worker A có epoch 41, bị pause do GC/network. Scheduler giao ownership cho B epoch 42, B publish v3. A tỉnh lại và cố publish v2.

Sink cần kiểm tra **fencing token/owner epoch/monotonic result version** tại ranh giới commit. Nếu chỉ ghi “last arrival wins”, A có thể ghi đè bản mới. Kiểm tra trạng thái worker ở dashboard **không đủ** để chặn side effect đã gửi.

### 14.2. Repartition không đổi business grain

Scale 4→12 workers làm đổi số partition vật lý, nhưng **cùng input cut/rule** phải cho kết quả nghiệp vụ tương đương. Nếu P1 được chia thành P1a/P1b, phải chứng minh tập mới **không chồng và bao phủ đủ** P1 cũ. Không merge đồng thời P1 và P1a/P1b nếu chúng cùng chứa record.

### 14.3. Hot key và contention

Nếu 90% events thuộc HCM, nhiều workers upsert HCM có thể tranh chấp và gửi updates cũ/mới khác thứ tự. Local pre-aggregation có thể giảm write amplification, nhưng cần giải quyết **dedup/revision theo OrderKey** và phát delta đúng trước khi tổng hợp theo RegionKey. Không tự salt revision của cùng entity sang nhiều owner không phối hợp.

## 15. Các sink khác nhau hỗ trợ những ranh giới khác nhau

| Sink | Append | Replace | Upsert | Điều phải kiểm chứng |
| --- | --- | --- | --- | --- |
| Database quan hệ | Insert event rows | Delete+insert trong transaction/partition swap nếu hỗ trợ | Unique-key update với version guard | Isolation, constraint, multi-row transaction |
| Object storage | Ghi objects mới | Versioned files và manifest/transaction log | Không có row-upsert mặc định trên object thường | Atomic published pointer, reader snapshot |
| Event broker | Append changelog | Không thường thay toàn log | Compacted keyed topic/tombstone để consumer dựng view | Partition ordering, compaction, retention |
| Key-value store | Insert keyed facts mới | Namespace/version swap nếu hỗ trợ | Conditional put/CAS per key | Stale revision, transaction nhiều key |
| Search/index | Thêm document | Reindex và chuyển alias nếu hỗ trợ | Index theo stable document ID | Refresh visibility, delete, concurrency |

Bảng này mô tả **nguyên lý**, không cam kết cụ thể cho một nhà cung cấp/phiên bản. Một broker log compacted có thể vẫn giữ nhiều versions trên đĩa theo retention, còn **upsert view** là trạng thái mới nhất mà consumer dựng theo key. Object storage chỉ có file write hoàn tất **không tự thay nguyên tử nhiều file**.

### 15.1. SQL minh họa stable key

~~~sql
CREATE TABLE daily_totals (
    business_date DATE NOT NULL,
    tenant_id VARCHAR(80) NOT NULL,
    region VARCHAR(80) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    sum_minor BIGINT NOT NULL,
    order_count BIGINT NOT NULL,
    result_revision BIGINT NOT NULL,
    PRIMARY KEY (
        business_date, tenant_id, region, currency
    )
);
~~~

Đây là bảng ví dụ, không phải schema production đã xét mọi yêu cầu. Cú pháp upsert/conditional update khác nhau giữa database. Ý tưởng nghiệp vụ khi cần commit cả v2:

~~~text
BEGIN TRANSACTION
  VERIFY source cut, writer epoch, expected result revision
  UPSERT HCM = (25000,2)
  DELETE HN (kèm version guard)
  UPSERT DN = (8000,1)
  VERIFY result count/sum và key coverage
COMMIT
~~~

Đoạn trên là **pseudo-transaction**, không phải SQL có thể chạy nguyên văn. Nếu sink không có transaction đa khóa, dùng versioned snapshot/published manifest để consumer không thấy nửa cũ nửa mới.

### 15.2. Không nên chỉ giữ current view nếu cần audit

Bảng current HCM=25000 không cho biết trước đó là 30000 và vì sao giảm. Có thể giữ **append-only audit/changelog** chứa source cut, event IDs, entity/key revisions, rule version, commit ID, cùng một **materialized current view** dùng upsert. Hai sản phẩm có grain và cách đọc khác nhau.

### 15.3. Dọn versions cũ cần xét active readers

Sau khi đổi published pointer v1→v2, có thể vẫn có consumer đang đọc v1 theo một snapshot cũ. Xóa file v1 ngay có thể làm reader thất bại giữa chừng. Cần retention/GC phù hợp với active readers, rollback và checkpoint; công bố v2 không có nghĩa mọi file của v1 an toàn để xóa.

## 16. Consumer phải hiểu hợp đồng dữ liệu

Producer cần nêu rõ trong schema/manifest:

- Đây là **fact immutable**, **absolute current snapshot** hay **signed delta/changelog**?
- Consumer đọc tất cả rows hay chỉ `latest committed resultVersion`?
- Khóa output bao gồm tenant/date/currency/window/rule nào?
- Update/delete và tombstone mang ý nghĩa gì?
- Một bản correction sau FINAL thay snapshot hay cộng delta?
- Đọc nhiều GroupKey có cần **cùng commit epoch** không?
- Có được đọc staging/partial attempts chưa commit không?
- Nếu nhận lại cùng event/change, consumer dedup theo trường nào?

### 16.1. Atomic ghi từng key không tự là atomic đọc toàn scope

Một database có thể commit mỗi row atomic, nhưng reader đọc HCM ở t1 rồi HN ở t2 vẫn có thể lấy **hai versions khác nhau**. Một file mới hoàn chỉnh không đảm bảo một bảng gồm 100 file đã đổi version cùng lúc. Muốn một ảnh nhất quán, cần **snapshot isolation/transaction/manifest selection** theo khả năng sink.

### 16.2. Phân biệt absolute value và delta

Nếu producer phát hai giá trị current `HCM=100` và `HCM=150`, consumer chỉ nên chọn version mới nhất để current=150. Nếu producer phát delta `+100` rồi `+50` với operation IDs riêng, consumer có thể fold thành 150. **Append absolute totals rồi cộng các totals** sẽ thành 250 — sai semantics.

### 16.3. Version toàn cục và version từng key

Cùng một bản báo cáo có thể gồm HCM revision 7, DN revision 2, nhưng thuộc **resultVersion 15**. Nếu consumer chỉ xem `max(keyRevision)` sẽ không xác định được các keys cùng thuộc một snapshot. Cần một publication marker/version chung khi báo cáo cần tính nhất quán toàn cục.


## 17. Metrics và quan sát vận hành

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `current_published_version_by_scope` | Bản nào đang hiện hành? |
| `publication_commit_duration` | Commit mất bao lâu? |
| `publication_commit_failures` | Bao nhiêu lần validate PASS nhưng publish FAIL? |
| `candidate_staging_age` | Có candidate bị bỏ quên ở staging? |
| `append_duplicate_suppressed` | Có bao nhiêu retry cùng event ID được khử? |
| `append_event_id_conflicts` | Cùng ID nhưng nội dung khác xuất hiện? |
| `upsert_stale_rejections` | Có revision cũ cố ghi? |
| `upsert_same_revision_conflicts` | Cùng key/version mà khác payload? |
| `tombstones_written` / `tombstone_age` | Xóa key và giữ version guard bao lâu? |
| `keys_inserted/updated/deleted` | Vì sao kích thước current view thay đổi? |
| `expected/committed_source_partitions` | Full replace có đủ đầu vào không? |
| `aggregate_sum_diff` / `aggregate_count_diff` | Số học có khớp manifest/đối chứng? |
| `output_key_duplicates` | Có hai row current cho một business key? |
| `fencing_rejections` | Writer mất lease có bị chặn? |
| `sink_retry_count` / `idempotency_hit_count` | Replay có gây side effect? |
| `consumer_visible_result_version` | Consumer đã nhìn thấy version nào? |
| `source_checkpoint_age` | Nếu restart sẽ replay đến đâu? |
| `late_correction_count` | Đã sửa bao nhiêu báo cáo/window? |
| `storage_version_count` / `gc_lag` | Bản cũ và tombstones có làm phình storage? |

Đo cả **tốc độ công bố** lẫn **độ trễ, correctness và tính sẵn có**. Một sink ghi 10.000 rows/giây nhưng giữ stale groups hoặc mất commit marker không phải thành công.

Không gắn `eventId` hoặc `orderId` làm labels trực tiếp của metric cardinality lớn; dùng trace/log/quarantine, manifest và lineage được bảo vệ để truy chi tiết.

## 18. Ma trận kiểm thử ba phương thức

| Tình huống | Điều kiện PASS |
| --- | --- |
| Append event ID mới | Có thêm đúng một logical fact |
| Retry append cùng ID/payload | Không thêm logical fact nếu contract yêu cầu idempotency |
| Append cùng ID khác payload | Conflict |
| Append hai ảnh v1 và v2 | Consumer không cộng cả hai thành current |
| Replace v1→v2 | Current scope chỉ chứa keys v2 |
| HN không còn trong v2 | HN cũ biến mất sau replace |
| Replace ngày 29 | Không xóa ngày 28, 30 hoặc tenant khác |
| Replace thiếu source P2 | Không publish |
| Replace candidate sai sum/count | Quality gate FAIL |
| Retry replace cùng version/payload | No-op |
| Replace cùng version nhưng payload khác | Conflict |
| Replace version cũ sau bản mới | Từ chối |
| Upsert key mới | Insert đúng current row |
| Upsert revision cao hơn | Update đúng current value |
| Retry cùng key/revision/payload | No-op |
| Cùng key/revision, payload khác | Conflict |
| Key revision cũ tới muộn | Stale reject |
| Upsert tombstone | Key biến mất khỏi visible view |
| Replay trước tombstone | Key không phục sinh |
| Chuyển HN→DN | Có delete HN và insert DN |
| Crash giữa ba keyed updates | Không tuyên bố snapshot global FINAL nếu chưa commit đủ |
| Source amount 0 | Count vẫn tăng nếu record eligible |
| Hai currency | Không cộng trực tiếp khác đơn vị |
| Source offset commit trước sink | Crash test phát hiện mất đóng góp |
| Sink commit trước checkpoint | Replay không nhân side effects |
| Writer cũ sau mất lease | Fencing chặn |
| Late event sau window FINAL | Có correction hoặc side-output theo policy |
| Window PRELIMINARY rồi FINAL | Consumer không cộng hai ảnh tuyệt đối |
| Thay worker/partition count | Cùng cut/rule cho cùng business result |
| Consumer đọc latest version | Không thấy staging/partial dở |
| Candidate rỗng hợp lệ | Full replace có thể tạo empty snapshot nếu đủ source coverage |
| Tombstone bị GC | Replay cũ không được phép phục sinh trong horizon đã chốt |

### 18.1. Bất biến của append

1. Mỗi logical event ID có tối đa một đóng góp được công nhận trong phạm vi dedup.
2. Retry cùng ID/payload không đổi current state khi consumer đã xử lý một lần.
3. Event ID trùng khác payload phải phát hiện xung đột, không tự chọn theo arrival order.
4. Append absolute snapshots không được diễn giải như cộng các delta.

### 18.2. Bất biến của replace

1. Sau khi commit version v, **toàn bộ tập visible trong scope bằng đúng candidate v**.
2. Các scope ngoài phạm vi replace giữ nguyên.
3. Candidate vượt source completeness, sum/count, uniqueness và quality gate trước commit.
4. Cùng `(scope,version,payload)` được retry không tạo một bản công bố logic khác.
5. Version thấp hơn hoặc writer cũ không thể ghi đè bản đã commit mới.

### 18.3. Bất biến của upsert

1. Mỗi key chỉ có một giá trị hiện hành có revision cao nhất được chấp nhận, hoặc tombstone.
2. Key/revision giống nhưng payload khác là conflict.
3. Key **không xuất hiện trong thao tác** không tự bị xóa.
4. Tombstone/version guard ngăn stale replay trong thời hạn bảo đảm.
5. Atomic per-key không chứng minh ảnh hiện hành nhiều khóa là snapshot nhất quán.

### 18.4. Property-based và fault injection

Một bộ kiểm thử tốt nên tạo nhiều thứ tự delivery từ cùng logical changes:

- Hoán đổi thứ tự revision và phát lại một revision nhiều lần.
- Gửi cùng operation ID với hai payload khác nhau.
- Crash sau sink commit nhưng trước ACK/offset checkpoint.
- Crash giữa ghi file v2 và commit manifest.
- Crash giữa UPSERT HCM, DELETE HN và UPSERT DN.
- Gửi update revision thấp hơn sau tombstone.
- Chạy lại cùng source cut/rule với số worker khác nhau.
- Tạo keys cùng region nhưng khác ngày/tenant/currency.
- Cho worker epoch cũ và mới cùng cố công bố.
- Chèn late event hoặc dimension correction sau FINAL.
- Dùng số tiền lớn để kiểm tra overflow `long` và chính sách decimal.
- Để consumer đọc giữa các keyed writes nhằm xác minh yêu cầu consistency.

Ví dụ Java ở mục 9 là mô phỏng **một JVM**, chưa chứng minh được atomic commit/transaction của sink thực. Cần thử cả connector và consumer thật trong bài kiểm thử tích hợp.

## 19. Bài thực hành có đáp án

### 19.1. Tính lại báo cáo doanh thu theo ngày

V1 có HCM=30000, HN=12000. V2 có HCM=25000, DN=8000. Nếu cả hai là **full snapshots** thì mode nào phù hợp?

**Đáp án:** **Replace scope ngày** với resultVersion mới thường rõ nhất. Upsert cũng có thể đúng khi gửi **update HCM, delete HN, insert DN** và có consistency phù hợp. Append hai ảnh chỉ đúng khi consumer chọn version, không cộng chúng.

### 19.2. Upsert rồi HN vẫn còn trên dashboard

V2 upsert HCM và DN, HN không được gửi.

**Đáp án:** Upsert không tự xóa row vắng mặt. Cần DELETE/tombstone cho HN hoặc replace toàn bộ scope.

### 19.3. Hai worker cùng revision nhưng số tiền khác nhau

Worker A gửi HCM revision 11 sum 25000, worker B gửi HCM revision 11 sum 27000.

**Đáp án:** **Conflict**, không chọn ngẫu nhiên worker đến sau. Phải đối chiếu source cut, rule version, entity/delta lineage và revision authority.

### 19.4. Một event append đã thành công nhưng ACK mất

Producer retry E01 với cùng ID.

**Đáp án:** Chỉ an toàn nếu sink/consumer có idempotency theo E01. Nếu append mới mỗi lần, dữ liệu trùng có thể xuất hiện.

### 19.5. Replace làm mất ngày khác

Job chỉ tính 29/11 nhưng overwrite toàn bảng kết quả 365 ngày.

**Đáp án:** Sai publication scope. Chỉ thay partition/ngày liên quan hoặc commit snapshot version có manifest phù hợp.

### 19.6. Vì sao ba keyed operations không tự thành một snapshot?

Sau khi cập nhật HCM, consumer đọc trước lúc xóa HN.

**Đáp án:** Nó có thể thấy **HCM của v2 và HN của v1**. Cần transaction nhiều khóa hoặc versioned publish pointer khi báo cáo yêu cầu atomic snapshot.

### 19.7. Window phát preliminary và correction

Window 10:00–10:10 phát tổng 100, rồi tổng 120 khi late event đến.

**Đáp án:** Nếu phát **hai ảnh tuyệt đối**, consumer chọn bản 120 có version cao hơn. Nếu là **delta**, cần `+100` và `+20` với operation IDs duy nhất. Append 100 rồi 120 và cộng thành 220 là sai.

### 19.8. Tombstone bị dọn quá sớm

HN bị xóa revision 20, tombstone mất sau một giờ. Hai ngày sau nguồn replay revision 19.

**Đáp án:** Nếu không có revision guard bền vững khác, HN có nguy cơ phục sinh. Retention phải phù hợp với replay horizon hoặc có cơ chế ngăn stale update khác.

### 19.9. Worker tăng từ 4 lên 12

Cùng source cut, rule và scope nhưng số worker khác.

**Đáp án:** Output phải tương đương theo business grain và số học đã chốt. Thay parallelism không tự yêu cầu một business result version khác; retry/repartition phải giữ coverage và không double-count partial.

### 19.10. Muốn vừa audit vừa xem current balance

**Đáp án:** Dùng **append-only change log** cho lịch sử và một **upsert materialized view** cho trạng thái hiện hành, hoặc versioned snapshots nếu cần đọc nguyên kỳ. Phải nêu rõ hai sản phẩm có semantics khác nhau.

## 20. Checklist triển khai publication mode

- **Grain:** Output row là fact, entity current, keyed aggregate, window hay delta?
- **Mode:** Chọn append, replace hay upsert theo semantics, không theo tên API?
- **Key:** Có đủ tenant, ngày, currency, region, window và ruleVersion?
- **Scope:** Replace tác động ngày/tenant/partition nào; candidate có đầy đủ scope?
- **Completeness:** Source manifest, cut, reference versions, partial coverage đã chốt?
- **Numerics:** Sum/count, amount=0, null, overflow, currency/rounding được kiểm chứng?
- **Version:** Phân biệt source revision, output-key revision, result version và attempt ID?
- **Delete:** Một group biến mất có tombstone/delete hoặc full replace?
- **Retry:** Stable operation ID; ACK thất lạc không tạo thêm đóng góp?
- **Ordering:** Update cũ tới muộn bị từ chối; cùng revision khác payload bị phát hiện?
- **Atomicity:** Cần atomic per-key hay snapshot nhiều keys; sink hỗ trợ thật sự?
- **Publication:** Staging → quality gate → conditional commit; consumer không đọc bản dở?
- **Checkpoint:** Source positions, state và sink side effects có ranh giới nhất quán?
- **Streaming:** Watermark, late correction, PRELIMINARY/FINAL và tombstone có contract?
- **Distributed:** Ownership, partial retry, rebalance, fencing và commit registry?
- **Consumer:** Có biết chọn latest committed version hoặc fold delta/changelog?
- **Retention:** Có giữ history, tombstone và manifest đủ cho replay/rollback?
- **Verification:** Có test missing DELETE, stale revision, overwrite sai scope, multi-key crash, retry và consumer readback?

**Kết luận:** **Bổ sung (append)** phù hợp với những fact/change có ID và ý nghĩa độc lập; **thay thế (replace)** phù hợp khi có thể tạo **một tập kết quả hoàn chỉnh** của scope xác định và công bố nó nhất quán; **cập nhật theo khóa (upsert)** phù hợp với **trạng thái hiện hành trên khóa ổn định**, nhưng cần revision guard, delete/tombstone và ranh giới công bố nhiều khóa khi có yêu cầu. Trong DATA_PROCESSING, tính đúng không dừng ở `collect()` hoặc `groupingBy()`: cần thiết kế **grain, scope, version, checkpoint, transaction và cách consumer đọc** để pipeline Java Collections/Stream API, batch, streaming và phân tán không làm mất, nhân đôi hoặc công bố sai kết quả.
