# Ngăn hai lần chạy ghi đè lẫn nhau ngoài ý muốn

Một pipeline có thể đọc, chuẩn hóa, lọc, biến đổi, nhóm, join và tổng hợp **đúng từng dòng**, nhưng vẫn công bố báo cáo sai nếu **hai lần chạy cùng ghi vào một đích**. Ví dụ job tổng kết doanh thu ngày 28/11 đang chạy chậm; một lần backfill với dữ liệu mới hơn hoàn tất trước và công bố báo cáo chính xác. Vài phút sau, job cũ kết thúc và ghi đè bảng báo cáo bằng dữ liệu đã lỗi thời. Không có exception; cả hai task đều log “SUCCESS”, nhưng người dùng lại thấy số liệu **đi lùi**.

Trong chương **Công bố đầu ra** của module **DATA_PROCESSING**, bài này thiết kế cách phân biệt **lần chạy (run)**, **lần thử lại (attempt)**, **phiên bản dữ liệu nguồn**, **artifact đã tạo** và **phiên bản đang được công bố**. Người học sẽ sử dụng Java 17 Collections và Stream API để mô phỏng hai run tranh nhau công bố, rồi phân tích cách triển khai đúng trên database, object storage, batch, streaming và hệ phân tán có checkpoint, retry, fencing và backpressure.

> **Nguyên tắc:** tạo output và **công bố output cho người đọc** là hai thao tác khác nhau. Mọi lần chạy có thể chuẩn bị dữ liệu trong vùng riêng; chỉ một giao thức commit có kiểm tra **đích, phiên bản cơ sở, quyền sở hữu và thứ tự chính sách** mới được thay đổi phiên bản công khai. “Job hoàn tất sau cùng” không tự có quyền ghi đè.

## 1. Một lỗi ghi đè không mong muốn

Một job xuất tổng tiền theo ngày ra `reports/daily/2026-11-28.json`:

```text
09:00  Run A: đọc source snapshot S1
09:02  Run B: backfill/correction, đọc snapshot S2
09:10  Run B hoàn tất, công bố total=8.500.000 cent (S2)
09:12  Run A hoàn tất, ghi vào cùng đường dẫn
09:12  Người dùng đọc total=8.000.000 cent (S1) -> LÙI DỮ LIỆU
```

Đây là **race ở ranh giới công bố**, không đơn giản là lỗi cộng số học. Nếu cả hai cùng ghi file tại đường dẫn cố định, kết quả còn có thể bị trộn một phần: header của B, phần dữ liệu của A, hoặc manifest trỏ tới những file không thuộc cùng một snapshot. Với database, hai transaction ghi riêng từng partition rồi job đánh dấu “DONE” có thể khiến báo cáo **nửa v1, nửa v2**.

Hành vi đúng phải được lựa chọn trước:

- **Không cho phép hai run cùng thay thế đích:** run đến sau bị từ chối nếu đích đã thay đổi.
- **Cho phép run có quyền cao hơn thay thế run cũ:** nhưng phải kiểm thứ tự phiên bản được coordinator cấp, độ đầy đủ và phiên bản nguồn.
- **Giữ cả hai output bất biến:** người đọc chọn một phiên bản được công bố qua manifest/active pointer.
- **Cho phép hai run ở hai phạm vi độc lập:** ví dụ tenant A và B, hoặc hai ngày không trùng cửa sổ, nếu không cùng sửa một tài nguyên dùng chung.

Không có một policy phù hợp với mọi báo cáo. **Điểm bắt buộc** là policy phải được diễn đạt bằng dữ liệu và điều kiện commit, không bằng hy vọng scheduler hiếm khi khởi chạy trùng.

## 2. Tách sáu danh tính dễ bị nhầm

| Danh tính | Ví dụ | Mục đích |
|---|---|---|
| **Pipeline/job ID** | `daily-revenue` | Loại công việc và logic nghiệp vụ |
| **Run ID** | `run-20261129-021` | Một lần thực hiện logic trên một phạm vi/snapshot đã chốt |
| **Attempt ID** | `attempt-3` | Lượt thử lại của cùng run/chunk sau lỗi |
| **Publication target** | `(tenant=T1, dataset=daily-revenue, date=2026-11-28)` | Tài nguyên logic người đọc yêu cầu |
| **Artifact/version ID** | `artifact-a91/manifest-sha256:...` | Nội dung bất biến được chuẩn bị |
| **Active publication revision** | `revision=18` | Trạng thái đang được công bố của target |

Một run có thể có **nhiều attempt** và tạo nhiều file tạm; một target có thể trải qua **nhiều run được công bố**; một run cũng có thể tạo nhiều target hoặc part output. Không lấy `attemptId` làm khóa nghiệp vụ duy nhất của phiên bản đã công bố: retry sẽ có attempt mới và tạo ra bản ghi “mới” dù thực ra là cùng một tác động.

### Tên file chưa đủ nhận diện bản có hiệu lực

`reports/daily/current.json` là một **địa chỉ mà reader tra**. Nó không nói hiện có phiên bản nào, nguồn nào, transform nào, đã kiểm đủ partition chưa. Một publication record tốt nên có:

```text
targetKey          = (tenant, dataset, date)
runId              = run-20261129-021
sourceSnapshotId   = snapshot-S2
referenceSnapshot  = catalog-v17
transformVersion   = transform-v4
artifactId         = artifact-a91
artifactChecksum   = sha256:...
publicationRevision= 18
publicationEpoch   = 42
committedAt        = ...
status             = COMMITTED
```

**Không dùng `committedAt` làm thứ tự nghiệp vụ duy nhất.** Đồng hồ giữa worker có thể lệch, và một run cũ có thể được hoàn tất/ghi muộn hơn một run mới. Tương tự, `runId` dạng UUID hoặc timestamp không tự chứng minh dữ liệu mới hơn. Cần một **thứ tự được cấp quyền và có ngữ nghĩa**: generation/epoch từ coordinator, source cutoff có thể so sánh, version correction hoặc chính sách ưu tiên được công bố.

## 3. Khi nào thực sự có hai run xung đột?

Hai run xung đột nếu chúng cùng thay đổi **cùng một trạng thái có hiệu lực**, không nhất thiết cùng tên file vật lý.

| Run A | Run B | Có thể chạy song song? | Điều kiện |
|---|---|---|---|
| Báo cáo T1/ngày 28 | Báo cáo T2/ngày 28 | Thường có | Tenant tách biệt ở dữ liệu, target và quyền ghi |
| Báo cáo ngày 28 | Báo cáo ngày 29 | Có thể | Không cùng cập nhật `latest`/index/cursor chưa được bảo vệ |
| Tính snapshot v1 | Backfill snapshot v2 cùng target | Có thể **chuẩn bị**, tranh quyền **publish** | Chỉ một active pointer mỗi thời điểm |
| Hai retry của cùng run | Cùng artifact, cùng target | Có thể chịu retry | Same run + same canonical content -> idempotent |
| Hai run cập nhật cùng partition của một bảng | Cùng target range | Xung đột | Cần transaction/version guard hoặc tách staging |
| Hai run cập nhật hai partition khác nhau | Bảng/manifest chung | Phụ thuộc | Part có thể riêng nhưng manifest chung cần đồng bộ |
| Một run overwrite toàn bộ dataset | Run khác append theo ngày | Xung đột tiềm ẩn | Rewrite có thể xóa append của run kia |
| Streaming window UPSERT | Batch backfill cùng window | Xung đột | Quyền sở hữu output/version/correction policy phải rõ |

**Granularity của khóa công bố** cần khớp đối tượng mà người đọc thấy là một tổng thể. Nếu người đọc tải **toàn bộ tháng** bằng một manifest, hai run cùng cập nhật các ngày khác nhau nhưng **cùng ghi đè manifest tháng** vẫn có thể xóa mất entry của nhau. Vì vậy “file part độc lập” không có nghĩa “publication metadata độc lập”.

### Kiểm tra vùng ghi chồng lấn

Ví dụ hai job:

```text
A: overwrite dataset=T1.dailyRevenue, dates=[2026-11-01, 2026-11-30]
B: overwrite dataset=T1.dailyRevenue, dates=[2026-11-28, 2026-11-28]
```

Hai phạm vi chồng lấn. Nếu lock/commit chỉ khóa theo `jobId`, A và B vẫn có thể giẫm lên nhau. Có thể phải khóa/kiểm metadata **theo target partition hoặc dataset manifest** và xác định hành vi khi cập nhật nhiều partition. Bài toán này tương tự write-set conflict trong transaction và optimistic concurrency ở table formats.

## 4. Bốn bất biến của công bố đầu ra

Thiết kế đúng cần ít nhất bốn bất biến:

1. **Isolation của chuẩn bị:** run A không ghi vào part/staging thuộc run B; artifact đã được kiểm chứng là bất biến.
2. **Atomic visibility:** người đọc thấy một **phiên bản trọn vẹn**, không thấy một nửa của A và một nửa của B khi cùng target yêu cầu nhất quán.
3. **Conditional publication:** run chỉ thay active version khi **revision cơ sở vẫn như kỳ vọng** và vẫn thỏa chính sách thứ tự/quyền sở hữu.
4. **Idempotent retry:** cùng run, cùng artifact/payload nếu gửi lại thao tác publish thì **không sinh thêm một publication có hiệu lực**; nếu cùng ID nhưng nội dung khác, phải báo conflict.

Khi một hệ cần audit, thêm:

5. **History không bị xóa ngầm:** giữ publication record, artifact ID, checksum và lý do supersede/rollback trong thời hạn quy định.
6. **Recovery được:** sau timeout không rõ commit, có thể đọc lại registry/active pointer và nhận diện run đã publish, bị thay thế hay chưa commit.
7. **Fencing stale writer:** worker đã mất quyền, hoặc run có generation thấp hơn active, không được ghi đè phiên bản đang có hiệu lực.

Không coi “đã dùng transaction” là đủ nếu transaction chỉ bảo vệ **một row** mà job còn sửa nhiều file/object ngoài database. Cũng không coi “đã lấy distributed lock” là đủ nếu worker cũ vẫn có request in-flight ở sink sau khi lease hết.

## 5. Thiết kế hai pha: chuẩn bị bất biến rồi commit con trỏ

Một cách tiếp cận có thể dùng cho nhiều loại sink:

```text
                        RUN A                    RUN B
                           |                        |
                 build/stage A              build/stage B
                           |                        |
                 checksum/count A           checksum/count B
                           |                        |
                 manifest A (ready)         manifest B (ready)
                           |                        |
                           +------ CONFLICT? -------+
                                       |
                                 CAS active pointer
                                       |
                           +-----------+-----------+
                           |                       |
                      one COMMITTED          other CONFLICT
                           |                       |
                    readers see one          artifact vẫn còn
                    complete version         để reconcile/retry
```

**Phase 1 — Prepare:** mỗi run ghi vào prefix/namespace bất biến riêng, ví dụ:

```text
staging/daily-revenue/T1/2026-11-28/run-A/attempt-1/part-000
staging/daily-revenue/T1/2026-11-28/run-A/attempt-1/part-001
staging/daily-revenue/T1/2026-11-28/run-B/attempt-1/part-000
...
```

Khi mọi part bắt buộc đã ghi bền, run kiểm **row counts, checksum, schema, source snapshot, reference version, rejected branch và manifest**. Lúc này status là `PREPARED`/**chưa công bố**. Reader **không** quét `staging/` để lấy dữ liệu.

**Phase 2 — Commit:** coordinator kiểm `targetKey`, `expectedBaseRevision`, authority/generation và nội dung prepared, rồi **atomically** thay phiên bản active hoặc trả `CONFLICT`. Reader lấy **active manifest** rồi đọc các part trong manifest ấy; không đọc một số part của A cùng part của B.

### Không nhầm prepare/commit này với transaction 2PC tổng quát

Hai pha ở đây là **mẫu công bố snapshot qua manifest/pointer**; không mặc nhiên tương đương distributed two-phase commit giữa nhiều database/broker. Sự nguyên tử đến từ **một ranh giới metadata/active-pointer có conditional update**, và việc mọi part đã hoàn tất **trước** khi con trỏ được thay. Nếu metadata store không hỗ trợ atomic conditional write, mẫu trên không tự tạo bảo đảm.

### Vì sao cần artifact immutable?

Nếu sau khi publish một run vẫn sửa `artifact-A/part-001`, active pointer không đổi nhưng reader thấy nội dung biến đổi. Phải bảo đảm part được publish **không bị sửa**; nếu cần correction thì tạo artifact/manifest **mới** và commit một revision mới. Cùng tên file vật lý có thể có versioning ở object store, nhưng hợp đồng reader phải cố định **đúng version ID** chứ không lấy “latest content” tùy thời điểm.

## 6. Compare-and-swap: ngăn “ai kết thúc cuối ghi đè”

Một target lưu:

```text
target=(T1,dailyRevenue,2026-11-28)
activeRevision=17
activeArtifact=artifact-S1
activeGeneration=40
```

Run A và B cùng đọc `activeRevision=17` rồi tạo artifact của riêng mình. Khi publish, cả hai yêu cầu:

```text
publish(
    target,
    expectedRevision=17,
    newArtifact,
    runGeneration
)
```

**Compare-and-swap (CAS)** tại nơi lưu active metadata bảo đảm chỉ một run có thể chuyển `17 → 18`; run kia thấy revision đã khác, **không được mù quáng thử lại bằng `expectedRevision=18`** nếu chưa đánh giá lại quyền publish. Điều kiện `generation > activeGeneration` có thể chặn run cũ khi nó hoàn tất sau run mới.

### CAS bảo vệ gì và không bảo vệ gì?

- CAS giải quyết **mất cập nhật ở metadata** khi hai run cùng nhắm một revision.
- CAS không tự kiểm **artifact có đủ part, checksum đúng và hợp đồng dữ liệu đúng**.
- CAS không chứng minh run mới hơn **có dữ liệu nghiệp vụ tốt hơn**. Generation phải được một coordinator đáng tin cấp theo **policy**; nếu source snapshot S2 không thực sự đầy đủ, không được chỉ vì generation lớn mà công bố.
- CAS một **active pointer** không tự tạo transaction với một external API hoặc nhiều pointer không nằm trong cùng transactional store.
- CAS thất bại không mặc nhiên là “run lỗi”; run có thể hoàn tất bước tính toán nhưng bị `PUBLICATION_CONFLICT` và cần theo dõi riêng.

### Các outcome cần phân biệt

| Kết quả publish | Ý nghĩa | Hành động |
|---|---|---|
| `PUBLISHED` | Artifact của run vừa trở thành phiên bản active | Lưu receipt và kiểm reader visibility |
| `ALREADY_PUBLISHED` | Cùng run/content đã có commit record | Trả lại receipt cũ; không commit lần hai |
| `ALREADY_PUBLISHED_BUT_SUPERSEDED` | Run từng publish nhưng target hiện đã có bản khác | Không chiếm lại active; trả lịch sử |
| `CONFLICT_BASE_REVISION` | Target thay đổi so với base mà run đọc | Dừng publish, refresh và đánh giá policy |
| `CONFLICT_STALE_GENERATION` | Run không đủ quyền/thứ tự để thay current | Không ghi đè; đánh dấu superseded |
| `CONFLICT_SAME_RUN_DIFFERENT_CONTENT` | Cùng run ID nhưng artifact không giống | Quarantine/điều tra, không lấy last writer |
| `UNKNOWN_COMMIT` | Caller timeout khi gửi commit | Đọc registry/receipt bằng run ID rồi reconcile |

Đừng biến mọi trường hợp thành `boolean success`: “tính xong nhưng bị cạnh tranh publish” cần ghi nhận khác “không ghi được dữ liệu” hoặc “đã commit nhưng ACK mất”.

## 7. Java 17: mô phỏng hai run tranh quyền công bố

Ví dụ có thể biên dịch thành một file `PublicationRaceDemo.java` trên Java 17. Ta giả lập một nơi lưu metadata gồm:

- `staged`: artifact đã chuẩn bị theo `(target,runId)`; cùng ID khác content bị từ chối.
- `active`: phiên bản công khai hiện hành cho mỗi target.
- `history`: một publication receipt cho mỗi `(target,runId)` đã commit.
- `publish`: thực hiện nguyên tử trong **một JVM** bằng `synchronized`, kiểm `expectedRevision` và `generation` trước khi thay active.

Đây là mô hình **không bền và không phân tán**. Nó chỉ minh họa quy tắc đúng, không thay thế transaction/conditional writes của DB hoặc object store.

### 7.1. Khai báo khóa, artifact, kết quả commit

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class PublicationRaceDemo {
    record Target(String tenantId, String dataset, String period) {
        Target {
            if (tenantId == null || tenantId.isBlank()
                    || dataset == null || dataset.isBlank()
                    || period == null || period.isBlank()) {
                throw new IllegalArgumentException("Invalid target");
            }
        }
    }

    record RunKey(Target target, String runId) {}

    record Artifact(
        Target target,
        String runId,
        String artifactId,
        String checksum,
        String sourceSnapshot,
        String transformVersion,
        long generation
    ) {
        Artifact {
            Objects.requireNonNull(target, "target");
            if (runId == null || runId.isBlank()
                    || artifactId == null || artifactId.isBlank()
                    || checksum == null || checksum.isBlank()
                    || sourceSnapshot == null || sourceSnapshot.isBlank()
                    || transformVersion == null
                    || transformVersion.isBlank()
                    || generation <= 0) {
                throw new IllegalArgumentException("Invalid artifact");
            }
        }

        RunKey runKey() {
            return new RunKey(target, runId);
        }
    }

    record Published(long revision, long generation, Artifact artifact) {}

    enum Status {
        PUBLISHED,
        ALREADY_PUBLISHED,
        ALREADY_PUBLISHED_BUT_SUPERSEDED,
        CONFLICT_BASE_REVISION,
        CONFLICT_STALE_GENERATION
    }

    record Decision(
        Status status,
        Published record,
        boolean currentlyActive
    ) {}

    static final class PublicationStore {
        private final Map<RunKey, Artifact> staged = new HashMap<>();
        private final Map<Target, Published> active = new HashMap<>();
        private final Map<RunKey, Published> history = new HashMap<>();

        synchronized void stage(Artifact artifact) {
            Objects.requireNonNull(artifact, "artifact");
            Artifact previous =
                staged.putIfAbsent(artifact.runKey(), artifact);
            if (previous != null && !previous.equals(artifact)) {
                throw new IllegalStateException(
                    "SAME_RUN_DIFFERENT_ARTIFACT"
                );
            }
        }

        synchronized Published active(Target target) {
            return active.get(target);
        }

        synchronized int publicationCount() {
            return history.size();
        }

        synchronized Decision publish(
                Artifact artifact, long expectedRevision) {
            Objects.requireNonNull(artifact, "artifact");
            if (expectedRevision < 0) {
                throw new IllegalArgumentException("Invalid revision");
            }

            // Phải có artifact chuẩn bị sẵn, đúng nội dung canonical.
            if (!artifact.equals(staged.get(artifact.runKey()))) {
                throw new IllegalStateException("NOT_PREPARED_OR_CONFLICT");
            }

            Published current = active.get(artifact.target());
            Published oldCommit = history.get(artifact.runKey());

            // Retry được nhận ra TRƯỚC khi so base revision.
            if (oldCommit != null) {
                if (!oldCommit.artifact().equals(artifact)) {
                    throw new IllegalStateException(
                        "COMMITTED_CONTENT_CONFLICT"
                    );
                }
                boolean stillActive = oldCommit.equals(current);
                return new Decision(
                    stillActive
                        ? Status.ALREADY_PUBLISHED
                        : Status.ALREADY_PUBLISHED_BUT_SUPERSEDED,
                    oldCommit, stillActive
                );
            }

            long revision = current == null ? 0L : current.revision();
            long generation = current == null ? 0L : current.generation();

            if (revision != expectedRevision) {
                return new Decision(
                    Status.CONFLICT_BASE_REVISION, current, false
                );
            }
            if (artifact.generation() <= generation) {
                return new Decision(
                    Status.CONFLICT_STALE_GENERATION, current, false
                );
            }

            Published next = new Published(
                Math.addExact(revision, 1L),
                artifact.generation(),
                artifact
            );
            // Cùng một critical section: history và active cùng đổi.
            history.put(artifact.runKey(), next);
            active.put(artifact.target(), next);
            return new Decision(Status.PUBLISHED, next, true);
        }
    }

    public static void main(String[] args) throws Exception {
        Target target = new Target(
            "T1", "daily-revenue", "2026-11-28"
        );
        PublicationStore store = new PublicationStore();

        // Hai run đọc cùng active revision 0.
        Artifact older = new Artifact(
            target, "run-A", "artifact-A", "sha-A",
            "snapshot-S1", "transform-v4", 1
        );
        Artifact newer = new Artifact(
            target, "run-B", "artifact-B", "sha-B",
            "snapshot-S2", "transform-v4", 2
        );
        store.stage(older);
        store.stage(newer);

        ExecutorService workers = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        Decision da;
        Decision db;
        try {
            Future<Decision> fa = workers.submit(() -> {
                start.await();
                return store.publish(older, 0L);
            });
            Future<Decision> fb = workers.submit(() -> {
                start.await();
                return store.publish(newer, 0L);
            });
            start.countDown();
            da = fa.get();
            db = fb.get();
        } finally {
            start.countDown();
            workers.shutdown();
        }

        int wins = (da.status() == Status.PUBLISHED ? 1 : 0)
                 + (db.status() == Status.PUBLISHED ? 1 : 0);
        if (wins != 1
                || store.active(target).revision() != 1L
                || store.publicationCount() != 1) {
            throw new AssertionError("Lost CAS race protection");
        }

        Artifact winner =
            da.status() == Status.PUBLISHED ? older : newer;
        if (store.publish(winner, 0L).status()
                != Status.ALREADY_PUBLISHED) {
            throw new AssertionError("Same run replay was not idempotent");
        }

        // Run có thế hệ 3 được phép thay target sau khi đọc base revision 1.
        Artifact approvedSuccessor = new Artifact(
            target, "run-C", "artifact-C", "sha-C",
            "snapshot-S3", "transform-v4", 3
        );
        store.stage(approvedSuccessor);
        if (store.publish(approvedSuccessor, 1L).status()
                != Status.PUBLISHED
                || store.active(target).revision() != 2L) {
            throw new AssertionError("Explicit successor failed");
        }

        // Retry của run cũ trả receipt, KHÔNG giành lại active.
        if (store.publish(winner, 0L).status()
                != Status.ALREADY_PUBLISHED_BUT_SUPERSEDED
                || store.active(target).revision() != 2L) {
            throw new AssertionError("Old run overwrote a successor");
        }

        // Cùng run ID nhưng checksum/nội dung khác: không cho stage.
        Artifact changed = new Artifact(
            target, winner.runId(), "altered-artifact", "DIFFERENT",
            winner.sourceSnapshot(), "transform-v4",
            winner.generation()
        );
        boolean conflictDetected = false;
        try {
            store.stage(changed);
        } catch (IllegalStateException expected) {
            conflictDetected = true;
        }
        if (!conflictDetected) {
            throw new AssertionError("Same-run conflict was hidden");
        }
        System.out.println("Publication race and retry policies hold.");
    }
}
```

### 7.2. Phân tích điều ví dụ chứng minh

Hai tác vụ `fa` và `fb` cùng khởi phát sau một latch, cùng yêu cầu `expectedRevision=0`. Do `publish` được tuần tự hóa trong một critical section, **một** tác vụ xuất bản revision 1; tác vụ còn lại nhận `CONFLICT_BASE_REVISION`. Nếu run A thắng đầu tiên, **run B thế hệ 2 vẫn có thể bị conflict** và phải đánh giá lại. Bài **không** tuyên bố generation lớn nhất sẽ tự động thắng mọi race; đó là một chính sách khác, phải được triển khai bằng coordinator, preemption hoặc giao thức rebase có kiểm định.

Run C được chấp nhận chỉ vì trong **mô phỏng** ta chủ động đưa nó vào với generation 3 và base revision 1. Trong production, quyền tạo successor phải đến từ scheduler/policy có kiểm chứng, không để mỗi worker tự cấp số generation cao rồi cưỡng ép publish.

Retry cùng run sau khi đã commit không sinh revision mới. Nếu run C đã thay active, retry của run trước chỉ trả **lịch sử publication cũ**, không chiếm lại target. Phân biệt `ALREADY_PUBLISHED` và `ALREADY_PUBLISHED_BUT_SUPERSEDED` giúp caller không thông báo sai “run của tôi hiện đang active” trong khi nó chỉ từng được công bố.

### 7.3. Giới hạn của mẫu Java

1. `synchronized`/`HashMap` chỉ bảo vệ thread **trong một JVM**, không đủ cho nhiều máy.
2. Ba map không bền; crash tiến trình có thể mất registry/active và làm cùng run được công bố lại.
3. Chưa có network, manifest hay kiểm checksum thật; `stage` giả định artifact đã được xác nhận.
4. `generation` do caller cung cấp; production cần **cấp phát, lưu và xác thực quyền** qua coordinator tin cậy.
5. `SourceSnapshot S2/S3` chỉ là chuỗi; code không tự kiểm nguồn S3 đầy đủ hoặc tương thích với S2.
6. Mỗi run chỉ công bố một target; nhiều target cần ranh giới transaction/manifest nhóm riêng.
7. Không có logic thu hồi quyền khi owner lease hết hay commit request còn pending; hệ phân tán cần **fencing** tại nơi ghi.
8. Không có cleanup/version retention hay authorization. Gỡ artifact đã publish khi reader còn pin nó sẽ làm báo cáo lỗi.

**Trọng tâm mẫu:** không cần biết task nào chạy nhanh hơn để bảo vệ target khỏi ghi đè không chủ đích; cần một **atomic conditional commit** và registry để phân biệt retry với run cạnh tranh.

## 8. Transaction trong database: thực hiện CAS thật

Đối với một database có transaction/row locking phù hợp, có thể lưu metadata:

```sql
-- Ví dụ PostgreSQL, không phải cú pháp SQL chung.
CREATE TABLE publication_targets (
    target_key            TEXT PRIMARY KEY,
    active_revision       BIGINT NOT NULL DEFAULT 0,
    active_generation     BIGINT NOT NULL DEFAULT 0,
    active_artifact_id    TEXT,
    active_run_id         TEXT,
    CHECK (active_revision >= 0),
    CHECK (active_generation >= 0)
);

CREATE TABLE publication_history (
    target_key         TEXT NOT NULL,
    run_id             TEXT NOT NULL,
    committed_revision BIGINT NOT NULL,
    generation         BIGINT NOT NULL,
    artifact_id        TEXT NOT NULL,
    checksum           TEXT NOT NULL,
    source_snapshot    TEXT NOT NULL,
    transform_version  TEXT NOT NULL,
    committed_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (target_key, run_id),
    UNIQUE (target_key, committed_revision)
);

CREATE TABLE prepared_artifacts (
    target_key         TEXT NOT NULL,
    run_id             TEXT NOT NULL,
    artifact_id        TEXT NOT NULL,
    checksum           TEXT NOT NULL,
    source_snapshot    TEXT NOT NULL,
    transform_version  TEXT NOT NULL,
    ready              BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (target_key, run_id)
);
```

**Khởi tạo target row** theo khóa trong một transaction an toàn trước khi chạy publish; ví dụ:

```sql
INSERT INTO publication_targets(target_key)
VALUES (:target_key)
ON CONFLICT (target_key) DO NOTHING;
```

Nếu hai job cùng khởi tạo, unique primary key phân xử. **Không** tự tạo hai row “target rỗng” vì cùng logical target có hai cách biểu diễn khác nhau; chuẩn hóa `target_key`, namespace/tenant và quyền truy cập.

### Giao thức publish trong một transaction

Một triển khai đơn giản có thể:

1. `BEGIN`. Khóa target row bằng `SELECT ... FOR UPDATE`.
2. Đọc `publication_history` theo `(targetKey,runId)`. Nếu đã commit, kiểm artifact ID/checksum/source/transform rồi trả **receipt lịch sử** theo nghĩa idempotent; không update active.
3. Kiểm `prepared_artifacts.ready=TRUE`, artifact ID, checksum và mọi validation bắt buộc; **không** tin một cờ ready nếu artifact bên ngoài chưa thật sự hoàn tất.
4. So `active_revision` với `expectedRevision` và `active_generation` với generation được cấp bởi coordinator. Nếu mismatch, **rollback/return conflict**.
5. Thay active pointer và chèn publication history **trong cùng transaction**. Kiểm affected rows, commit; có thể lưu result receipt trong history.
6. Nếu `COMMIT` timeout không rõ kết quả, query lại `publication_history(target,runId)` và active pointer. **Không tạo run ID mới khi retry cùng publish**.

Ví dụ câu `UPDATE` kiểm cùng lúc revision và generation:

```sql
UPDATE publication_targets
SET active_revision    = active_revision + 1,
    active_generation  = :new_generation,
    active_artifact_id = :new_artifact_id,
    active_run_id      = :new_run_id
WHERE target_key = :target_key
  AND active_revision = :expected_revision
  AND active_generation < :new_generation
RETURNING active_revision;
```

**Chỉ commit nếu đúng một row được cập nhật** và publication history phù hợp đã được chèn trong cùng transaction. Nếu không, trả conflict; không chạy tiếp một `UPDATE` không điều kiện.

### CAS cần phối hợp với registry lũy đẳng

Chỉ có lệnh `UPDATE ... WHERE active_revision=:expected` không đủ cho retry sau khi commit: lần retry cầm revision cũ sẽ thấy 0 row affected rồi không biết mình **đã thắng trước đó** hay chưa. Registry `publication_history` giải quyết phân biệt:

```text
same target + same run + same artifact:
    đã có receipt -> ALREADY_PUBLISHED, không update active

same target + same run + artifact khác:
    CONFLICT, không lấy last-write-wins

run khác, target revision đã đổi:
    CONFLICT_BASE_REVISION
```

Transaction bảo đảm cập nhật **active target row và publication history** là nguyên tử trong database ấy. Nhưng artifact ngoài DB vẫn cần **immutable storage/manifest**, và source offset hoặc broker checkpoint **không tự nằm trong cùng transaction** nếu ở hệ khác.

### Lưu ý isolation và concurrency

`SELECT FOR UPDATE` tuần tự hóa các publisher của cùng target row trong PostgreSQL. Nếu một hệ dùng optimistic `UPDATE WHERE revision` không khóa trước, điều kiện update vẫn phải được backend đảm bảo **nguyên tử**; tránh `SELECT revision` rồi `UPDATE` không điều kiện. Với transaction isolation, deadlock/serialization failure có thể xảy ra; retry **cả transaction** với cùng run ID và content, không retry nửa câu lệnh sau khi mất kết nối.

Một target có thể có nhiều part/partition output. Đảm bảo **manifest đại diện toàn bộ target** đã được xác nhận trước khi ghi active; không update từng file rồi tuyên bố transaction metadata đã bảo vệ tất cả file.

## 9. Object storage: immutable part + manifest + conditional pointer

Khi xuất báo cáo thành CSV, Parquet hoặc JSON trên object storage, cần phân biệt **vùng tạo dữ liệu**, **phiên bản hoàn chỉnh** và **địa chỉ reader nhìn thấy**:

```text
objects/
  datasets/revenue/T1/2026-11-28/
    runs/run-A/
      parts/part-000.parquet
      parts/part-001.parquet
      manifest.json
    runs/run-B/
      parts/part-000.parquet
      parts/part-001.parquet
      manifest.json
    active.json   <--- một pointer phiên bản có điều kiện
```

Một manifest có thể mô tả:

```json
{
  "target": "T1/daily-revenue/2026-11-28",
  "runId": "run-B",
  "sourceSnapshotId": "S2",
  "referenceSnapshotId": "catalog-v17",
  "transformVersion": "transform-v4",
  "schemaVersion": 3,
  "partCount": 2,
  "rowCount": 125000,
  "totalCents": 8500000,
  "parts": [
    {"object": "runs/run-B/parts/part-000.parquet", "checksum": "sha256:part0"},
    {"object": "runs/run-B/parts/part-001.parquet", "checksum": "sha256:part1"}
  ]
}
```

Các chuỗi checksum ở ví dụ là **minh họa cấu trúc**, không phải mã băm SHA-256 thực. Khi triển khai, phải dùng checksum thực, độ dài/thuật toán đúng, và có thể cần row count, schema fingerprint, source partition ranges, rejected count và aggregate verification để phát hiện một part bị thiếu hoặc ghi nhầm.

### Reader phải đọc phiên bản nào?

Reader:

1. Đọc **một lần** active pointer hoặc metadata revision đã commit.
2. Pin `manifestId/objectVersionId` của revision ấy.
3. Đọc **đúng danh sách part** trong manifest đã pin; kiểm checksum/schema khi cần.
4. Không chuyển sang `active` mới **giữa chừng** rồi ghép part của hai phiên bản.

Nếu query dài, revision active có thể thay đổi trong lúc query đang đọc. Vì artifact **bất biến**, query vẫn có thể hoàn tất trên bản đã pin. Vì thế cần retention/reference counting/TTL phù hợp để **không xóa part cũ khi reader còn dùng**.

### Atomic rename không phải API phổ dụng

Với một filesystem có điều kiện atomic rename được bảo đảm, có thể viết file tạm rồi rename để công bố **một file**. Tuy nhiên:

- Rename trên object storage **không nhất thiết là thao tác atomic rename**; một số hệ mô phỏng rename bằng copy/delete.
- Rename một file không tạo atomic publish **cho hàng trăm part**.
- `Files.move(..., ATOMIC_MOVE)` của Java chỉ có ý nghĩa khi provider/filesystem hỗ trợ và còn những giới hạn về ghi bền, cleanup và race.
- Nếu dùng tên cố định và thao tác **overwrite** không điều kiện, run A có thể ghi đè B kể cả mỗi file được thay nguyên tử.

Với nhiều file, nên có **manifest immutable + một commit point** cho metadata được mọi reader tuân thủ.

### Conditional write và ETag/version

Nhiều object store có cơ chế **conditional put** như `If-Match`/ETag hoặc version precondition; semantics cụ thể **phụ thuộc provider, API và cấu hình**. Nếu nó bảo đảm điều kiện nguyên tử ở cùng một object, có thể cập nhật `active.json` dựa trên version đang đọc. Nếu không có CAS thích hợp, đặt active pointer ở database/coordinator có transaction thay vì tự làm:

```text
GET active.json -> revision 17
PUT active.json -> revision 18   // blind overwrite: SAI
```

Hai client cùng thấy 17 có thể đều PUT 18. Một conditional PUT hợp lệ phải kiểm **expected object generation/ETag** tại chính backend; không phải `GET` rồi `PUT` bằng code client không có điều kiện. Khi active pointer còn chưa tồn tại, cơ chế `If-None-Match` hoặc insert-if-absent cũng cần đúng ngữ nghĩa.

### Object phiên bản được ghi ra phải không đổi

Đừng dùng `runs/run-A/parts/part-000` làm chỗ mà attempt 2 có thể **overwrite khác nội dung** sau khi manifest đã pin. Có thể dùng attempt-scoped immutable path, rồi chỉ chọn **một** attempt thành artifact committed; hoặc content-addressed object với checksum được xác minh. Cần ràng buộc `same artifact key → same content`, nếu khác phải conflict.

## 10. Ghi đè toàn dataset khác ghi một partition

Một lần chạy xuất ra 100 part, nhưng báo cáo có thể gồm nhiều target:

```text
dataset=monthly-revenue
  tenant=T1
  month=2026-11
    day=01
    day=02
    ...
    day=30
```

Hai lựa chọn thường gặp:

**A. Một manifest cấp tháng:** mọi ngày thuộc **cùng một snapshot tháng**. Run thay ngày 28 phải tạo manifest tháng mới, kế thừa những part ngày khác hoặc tạo lại, rồi CAS **con trỏ tháng**. Nếu run khác vừa thêm ngày 29, không được publish manifest ngày 28 trên **base cũ** và vô tình xóa ngày 29.

**B. Manifest cấp ngày:** mỗi ngày có active pointer riêng. Có thể cập nhật hai ngày độc lập, nhưng một query yêu cầu **snapshot tháng nhất quán** cần một cơ chế chụp vector phiên bản hoặc metadata root chung. Chỉ đọc “current của từng ngày” ở những thời điểm khác nhau có thể tạo tập dữ liệu lai.

### Không chạy DELETE theo wildcard trước khi commit

Mẫu nguy hiểm:

```text
Run A: DELETE reports/daily/2026-11-28/*
Run B: WRITE reports/daily/2026-11-28/part-000
Run A: WRITE reports/daily/2026-11-28/part-000
Run B: COMMIT -> reader thấy part của A
```

Xóa một prefix dùng chung để “dọn trước khi chạy” có thể xóa output của run khác hoặc version đang được reader sử dụng. Hãy ghi vào **run-scoped staging**; chỉ xóa artifact **không còn được reference** sau khi đã kiểm manifest registry, retention và quyền sở hữu cleanup.

### Ghi tăng dần và ghi thay thế có write-set khác nhau

- **Append-only dataset:** các run độc lập có thể thêm event khác nhau, nhưng duplicate event cần identity/idempotency. Hai run append cùng chunk không được tự tạo hai bản sao.
- **Replace partition:** cần CAS/version trên partition đích hoặc table snapshot, tránh run cũ thay bản mới.
- **Merge/UPSERT:** cần khóa entity/output và version guard; một giao dịch có thể sửa nhiều partition, cần consistency boundary.
- **Overwrite table:** phải có transaction/pointer snapshot cho toàn table; không tự coi từng part/row update là commit toàn bộ.

Định nghĩa rõ **write set** và **đơn vị atomic visibility** trước khi cho các job chạy song song.

## 11. Hai run tính trên source snapshot khác nhau

**Run mới hơn về thời gian bắt đầu không nhất thiết có snapshot “tốt hơn”.** Ví dụ:

```text
Run A: snapshot S1, source watermark 10:00, generation 18
Run B: snapshot S2, source watermark 10:15, generation 19
Run C: backfill lịch sử S0 với correction nghiệp vụ, generation 20
```

Nếu policy của dataset là **latest ingest snapshot** thì B có thể thay A, nhưng C dùng source cutoff cũ không được ghi đè snapshot hiện hành nếu không có chế độ **correction**. Nếu policy là **corrected historical truth**, C có thể có quyền tạo revision mới cho giai đoạn lịch sử, nhưng phải được coordinator chấp thuận và có provenance rõ.

### Tạo một thứ tự công bố có ngữ nghĩa

Các tín hiệu có thể có:

- `coordinatorGeneration` tăng đơn điệu cho mỗi publication target.
- `sourceSnapshotId` và **source cutoff/offset vector** có thể kiểm tính đầy đủ.
- `referenceSnapshotId`, `transformVersion` và schema version.
- `correctionRevision`/backfill approval từ một quy trình có audit.
- `ownerEpoch` để fence worker cũ trong cùng một lần xử lý.

**Generation không tự suy ra từ `Instant.now()`.** Một coordinator có thể cấp thế hệ theo thứ tự mong muốn, nhưng vẫn cần kiểm version của nguồn, chính sách dữ liệu và chất lượng output trước khi công bố. Nếu hai source snapshots không thể so sánh tuyến tính (vector offsets từ nhiều partition), phải định nghĩa rõ điều kiện “newer”, không chỉ so một con số tùy tiện.

### Khi nào tự động rebase được?

Run B thất bại CAS vì run A đã commit. Đừng mặc định sửa expected revision từ 17 thành 18 và gọi lại. **Rebase** chỉ an toàn nếu:

1. Đã đọc trạng thái mới nhất và đánh giá **run B có quyền thay thế** theo policy.
2. Artifact B đầy đủ với **source snapshot/transform/reference version** đúng, không bị lạc hậu theo ràng buộc nghiệp vụ.
3. Nếu B chỉ thay một phần, đã **merge/rebuild** trên manifest mới để không xóa output A cần giữ.
4. Đã kiểm mọi side effect gắn với artifact/commit có idempotency.
5. Coordinator cấp expected revision/generation mới một cách audit được.

Nếu không thỏa, **đánh dấu `SUPERSEDED` hoặc `PUBLICATION_CONFLICT`**, giữ artifact để điều tra hoặc cleanup theo retention.

## 12. Batch: overlapping scheduler run và backfill

Batch thường có hai loại chồng lấn:

- **Chồng lấn lịch chạy:** lịch 09:00 chưa hoàn tất, lịch 09:15 đã bắt đầu cùng ngày.
- **Chồng lấn sửa lịch sử:** backfill ngày 28 đang chạy trong khi job hằng ngày chuẩn bị cập nhật cùng bảng/manifest.

Một workflow robust:

```text
1. Coordinator tạo runId + target scope + source snapshot + generation.
2. Worker xử lý chunks ở staging theo runId/attemptId.
3. Mỗi chunk có partId, input range, checksum, output count.
4. Chỉ khi tất cả chunk/quarantine branches bắt buộc đã xác nhận,
   ghi manifest READY bất biến.
5. Publication coordinator đọc current revision của target,
   kiểm generation/cutoff/quality, thực hiện CAS.
6. Ghi publication receipt; chỉ khi commit an toàn mới đánh dấu
   RUN_PUBLISHED, còn RUN_COMPUTED chỉ nghĩa đã tính xong.
```

### Chunk hoàn tất không theo thứ tự

```text
chunk [0,100)     COMMITTED
chunk [100,200)   RUNNING
chunk [200,300)   COMMITTED
chunk [300,400)   COMMITTED
```

Không cho manifest của run đánh dấu `complete=true` khi chunk `[100,200)` còn thiếu. Với progress tuần tự, **contiguous confirmed frontier** chỉ tới 100, không phải 400. Nếu workload có range độc lập, có thể lưu một **set confirmed ranges** bền, sau đó manifest verify mọi range cần thiết đã có và không nhân/chồng sai; không dùng `maxCompletedOffset` để coi lỗ hổng đã được giải quyết.

### Hai attempts cùng một chunk

Với speculative execution, worker A và B có thể tính cùng chunk. Mỗi attempt ghi vào **attempt-scoped path**. Commit protocol chọn **một kết quả hợp lệ cho `(runId,chunkId,transformVersion)`**, xác minh input/source snapshot/checksum; nếu hai attempts sinh khác nội dung, phát hiện nondeterminism/conflict. Không append cả hai part rồi coi chúng là hai chunk độc lập.

### Publish “một bảng” khi có nhiều file/partition

Reader có thể cần xem tất cả part của snapshot v23 **cùng nhau**. Một manifest cấp run/dataset và một active pointer cung cấp ranh giới công bố logic; riêng việc từng worker ghi file thành công không đủ. Với output vào database, có thể dùng bảng staging phiên bản hóa, transaction metadata chuyển `active_run_id`, view/query chỉ lọc active version; phải kiểm isolation và retention của row staging.

## 13. Streaming: cạnh tranh giữa online job và backfill

Streaming có thể ghi liên tục các **phiên bản kết quả theo key/window**, trong khi batch chạy lại lịch sử để sửa số liệu. Hai job có thể ghi vào cùng bảng:

```text
online streaming:
  window=(T1,BOOK,10:00,10:05), outputVersion=102
  total=8000

backfill:
  cùng window, đọc snapshot cũ hơn, outputVersion=4
  total=7500

Nếu sink chọn "last write wins" theo arrival:
  backfill đến cuối -> total=7500 (SAI theo policy hiện hành)
```

### Versioned UPSERT theo target key

Đối với materialized view mỗi window:

```text
resultKey = (tenant,group,windowStart,windowEnd)
incoming:
  sourceRevision
  outputVersion
  writerEpoch
  runId
  payload

if writer không còn quyền / version cũ:
  reject STALE
else if cùng version + cùng payload:
  idempotent replay
else if cùng version + payload khác:
  conflict
else:
  replace current atomically theo contract
```

**Không dùng `runGeneration` đơn độc thay thế `outputVersion`.** Một online run có thể phát nhiều UPDATE cho cùng cửa sổ khi event đến trễ; một batch correction có thể cần tạo **đời kết quả mới** theo policy riêng. Phải xác định thứ tự đa chiều hoặc **một nguồn quyền ghi** cho output key trong giai đoạn chuyển giao.

### Hai mô hình vận hành thường an toàn hơn

**Mô hình A — Blue/green materialization:**

```text
online view v1 ----- active
backfill xây view v2 tại namespace riêng
validate v2 trên cùng snapshot/cutoff
freeze/coordinate handoff of new updates
CAS active pointer -> v2
resume online updates vào v2 theo checkpoint tương thích
```

Nếu backfill snapshot tại cutoff T, trong lúc xây v2 online vẫn nhận event sau T. Muốn v2 thực sự cập nhật, phải có **replay delta/changelog từ T** hoặc một barrier đảm bảo không bỏ những update mới sau snapshot. Chuyển pointer mà không catch up sẽ làm số liệu lùi dù CAS đúng.

**Mô hình B — Versioned conditional writes per key:**

Hai writer có thể ghi vào bảng chung nếu sink **atomically** kiểm source revision, writer ownership và correction version trên mỗi result key. Các phép ghi cũ bị từ chối, nhưng cần chính sách xử lý update phát ra từ những writer khác nhau và cách chuyển quyền/timer/state.

### Watermark không thay generation hoặc fencing

Watermark cho biết tiến độ **event-time** để trigger/cleanup window, không chứng minh quyền công bố. Một run có watermark lớn hơn có thể vẫn dùng reference snapshot sai hoặc data gap; một historical correction có event-time cũ có thể được phép publish phiên bản mới theo cơ chế riêng. Cần **provenance, source offset/cutoff, event-time policy và publication authority** đồng thời.

### CDC DELETE và ghi đè phiên bản cũ

Nếu entity đã nhận DELETE revision 7, UPSERT revision 6 từ run cũ không được làm entity hồi sinh. Giữ tombstone/version fence, không xóa hết metadata khi delete. Với delta/patch không giao hoán, chỉ CAS vào kết quả cuối không chứng minh đã áp đầy đủ các revision trung gian; cần restore/replay hoặc state transition có phiên bản đúng.

## 14. Hệ phân tán: lease không thay thế fencing

Khi coordinator giao một partition/run cho worker A, A có thể tạm dừng rất lâu do GC, mạng hoặc treo process. Lease hết hạn, coordinator cấp lại cho B:

```text
epoch 7: worker A có quyền publish target T
        A gửi yêu cầu ghi nhưng chưa nhận phản hồi

lease của A hết
epoch 8: worker B nhận quyền, build artifact mới
        B publish revision 21

worker A thức dậy và retry request từ epoch 7
        -> nếu sink không kiểm epoch, A có thể ghi đè B.
```

Một distributed lock trong coordinator nói “hiện chỉ B có lease” **không tự ngăn A**. Worker A có thể đã gửi request trước khi hết lease; request đến sink sau request của B. **Fencing token** là thế hệ tăng, được kiểm **tại nơi ghi có hiệu lực**:

```text
conditionalPublish(target, artifact, expectedRevision,
                   ownerEpoch, coordinatorGeneration)

Sink:
  reject nếu ownerEpoch không còn hợp lệ cho target
  reject nếu base revision sai
  reject nếu generation không đủ quyền/thứ tự
  chỉ commit qua atomic metadata boundary
```

**Epoch khác publication revision.** Epoch là quyền thực thi của một owner; revision là thứ tự các lần target đã được công bố. Một epoch có thể chạy nhiều phiên bản kết quả hoặc không publish lần nào; hai khái niệm phải được quản lý độc lập.

### Sửa lỗi “check lock trước, ghi sau”

Mẫu sai:

```text
if coordinator.currentOwner(target) == me:
    overwrite(target, artifact)   // không có điều kiện tại sink
```

Giữa hai thao tác, quyền có thể đổi. Cần **atomic compare-and-write** tại sink hoặc gateway được sink tôn trọng, chứ không phải một lần kiểm bên ngoài. Với API bên thứ ba không hỗ trợ fencing/conditional update, có thể phải serial hóa mọi tác động qua một owner/gateway bền, dùng idempotency key, hoặc công bố giới hạn bảo đảm rõ ràng.

### Rescale: mapping thay đổi nhưng target không thay đổi

Khi tăng từ 4 lên 8 worker:

- Keyed/window state có thể đổi chủ, nhưng **publication target** vẫn là dataset/tenant/partition logic.
- Restore phải mang theo source offsets, window timers, output versions, pending writes và manifest references khi cần.
- Một worker mới **không được mặc định activeRevision=0** vì state cục bộ mới rỗng.
- Checkpoint/lease và active pointer thuộc những cơ chế riêng; cần phối hợp để không tiếp tục output đã bị supersede hoặc bỏ input chưa an toàn.
- Nếu dùng hash, partition key/version cần tương thích; thay đổi normalized key có thể làm hai worker nghĩ mình sở hữu hai khóa khác nhau cho cùng business target.

## 15. Công bố nhiều bảng hoặc nhiều đích cùng một run

Một run có thể tạo ba sản phẩm:

```text
Run R:
  revenue_by_day
  revenue_by_product
  anomaly_report
```

Nếu run công bố lần lượt:

```text
1. revenue_by_day v18     COMMITTED
2. revenue_by_product v18 COMMITTED
3. anomaly_report v18     FAILED
```

Reader thấy **một phần phiên bản v18**, trong khi business có thể yêu cầu cả ba báo cáo thuộc cùng một snapshot. CAS riêng cho từng target **không tạo atomic publication nhóm**.

### Root manifest cho bộ kết quả thống nhất

Một cách thiết kế là tạo **cả bộ artifact bất biến**, rồi công bố **một root manifest**:

```json
{
  "publicationSet": "monthly-finance/T1/2026-11",
  "runId": "run-R",
  "revision": 18,
  "sourceSnapshot": "S5",
  "datasets": {
    "revenue_by_day": "manifest-day-v18",
    "revenue_by_product": "manifest-product-v18",
    "anomaly_report": "manifest-anomaly-v18"
  }
}
```

Reader pin **một root revision** rồi đọc các manifest con tương ứng. Chỉ khi cả ba artifact được xác nhận sẵn sàng mới CAS root pointer. Như vậy reader tuân thủ giao thức không thấy một bộ kết quả nửa v17 nửa v18. Nếu các API đích buộc công bố riêng, không thể đạt atomic visibility chỉ bằng JSON manifest trừ khi **reader thực sự đi qua root manifest** và các part chưa bị lộ qua đường khác.

### Ghi sang DB, broker và object storage

Transaction PostgreSQL không tự rollback thông điệp đã phát tới broker hoặc object store. Có thể cần:

- **Transactional outbox** trong DB để lưu intent phát sau commit.
- **Idempotent consumer/inbox** để delivery lặp không tạo nhiều hiệu lực.
- **Publication ledger** ghi trạng thái từng sink/target, có receipts và dependency.
- **Saga/compensation** cho thao tác thực sự đã xảy ra không thể rollback chung.
- **Root manifest/active pointer** cho nhóm dữ liệu mà reader cần nhìn đồng bộ.

Đừng viết `status=RUN_PUBLISHED` ngay sau khi **sink đầu tiên** thành công nếu hợp đồng đòi tất cả đích. Có thể dùng `COMPUTED`, `PREPARED`, `PARTIALLY_PUBLISHED`, `RECONCILE_REQUIRED`, `PUBLISHED` với bằng chứng và hành động phục hồi cho từng trạng thái.

## 16. Commit đã xảy ra nhưng ACK mất: phục hồi thế nào?

Giả sử run B đã gửi yêu cầu CAS revision 17→18, backend commit thành công nhưng client timeout. Client chỉ thấy **UNKNOWN_COMMIT**.

```text
Run B:
  PUT/UPDATE expectedRev=17
  |            \
  |             backend COMMIT revision=18
  |
  +--- connection timeout trước ACK
       caller không thể biết thành công hay thất bại
```

**Không được** tạo `run-C` và gửi một bản mới chỉ vì B timeout. Một thuật toán recovery:

1. Đọc `publication_history(target,runB)` hoặc commit marker tương đương.
2. Nếu có record với **cùng artifact/checksum/source/transform**, B đã publish; trả receipt cũ.
3. Nếu record có cùng run ID nhưng content khác, báo `SAME_RUN_DIFFERENT_CONTENT`.
4. Nếu chưa có record, đọc active revision/generation và kiểm trạng thái prepared.
5. Nếu active vẫn ở base cũ và run còn quyền, retry CAS **cùng run ID, cùng artifact**.
6. Nếu active đã đổi do run khác, phân loại `CONFLICT/SUPERSEDED`; **không tự nâng expectedRevision** rồi ghi đè.
7. Nếu backend phản hồi không nhất quán hoặc không thể tra marker, giữ trạng thái `RECONCILE_REQUIRED` và không khẳng định publish success.

### Retry sau khi active đã bị thay thế

Run B có thể thực sự đã publish revision 18, sau đó run C publish 19; khi B retry vì mất ACK, active hiện là C. Nếu chỉ xem active pointer, B tưởng mình chưa từng publish. **Publication history** giúp trả `ALREADY_PUBLISHED_BUT_SUPERSEDED`. Không được dùng việc B từng publish làm lý do đưa artifact B trở lại active.

### Idempotency key và retention

Một khóa như `(targetKey,runId)` phải ổn định qua retry. Registry/receipt phải được giữ đủ lâu theo:

- Thời gian chạy và retry của scheduler.
- Khả năng restart/replay source.
- Thời gian đối soát sau sự cố.
- Retention của artifact và nguồn.
- Backfill/historical corrections.

Nếu xóa history quá sớm, cùng run có thể bị coi như run chưa công bố; cần archival hoặc một cơ chế chống replay khác. Không tuyên bố idempotency vô hạn khi chỉ giữ marker vài phút.

## 17. Chạy song song không nhất thiết phải khóa toàn job

Một cách ngăn ghi đè là **không cho chạy trùng job** bằng distributed lock. Điều này có thể đơn giản nhưng cũng có nhược điểm:

- Một backfill của T1/ngày 28 có thể chặn cả job T2/ngày 29 dù target độc lập.
- Lease hết, hai worker có thể chạy chồng lấn; nếu thiếu fencing thì lock không bảo đảm output.
- Lock dài khi job tốn nhiều giờ làm giảm throughput; một owner mất mạng có thể giữ lock tới timeout.
- Một run vẫn có thể **ghi nhầm target** do bug, dù nó là run duy nhất theo job ID.

Nên phân biệt:

**Admission policy:** có cho phép nhiều run tính toán cùng lúc không?

**Publication policy:** một run được thay trạng thái active của target theo điều kiện nào?

Hai lớp có thể kết hợp:

| Chiến lược | Thích hợp | Giới hạn |
|---|---|---|
| Không cho job overlap | Job độc lập với một output cố định, chi phí không lớn | Không tự bảo vệ stale writer sau mất lock |
| Lock theo target | Một thời điểm chỉ một run chủ động publish target | Cần lease/fencing và xử lý target nhiều partition |
| Optimistic CAS | Nhiều run chuẩn bị song song, chỉ một commit theo base | Run thất bại publish vẫn tốn compute; cần conflict handling |
| Immutable snapshot + pointer | Đầu ra nhiều file, reader cần snapshot nhất quán | Metadata store và reader phải tuân thủ pointer contract |
| Per-key conditional UPSERT | Streaming/materialized view cập nhật liên tục | Phải có version/ownership trên từng key |
| Root manifest transaction | Nhiều bảng cần một version chung | Không bao trùm reader đi đường vòng hoặc external side effect |

**Khuyến nghị thiết kế:** với output đắt và run overlap hiếm, có thể ngăn overlap sớm để giảm chi phí; vẫn cần **conditional commit tại sink** như tuyến phòng vệ cuối. Với backfill và online processing cần đồng thời, ưu tiên output immutable/versioned và giao thức publish tách khỏi compute.

## 18. Điều gì xảy ra khi hai run có output thực sự giống nhau?

Hai run A và B khác `runId` nhưng tạo cùng checksum và cùng snapshot/version. Có thể chọn:

- **Content deduplication:** cùng artifact byte-for-byte dùng chung content-addressed storage.
- **Publication deduplication:** chính sách cho phép coi run B là no-op vì target đang có **nội dung tương đương**.
- **Lưu audit của hai run** nhưng chỉ một active revision nếu policy không cần publish lại.

Tuy nhiên, **cùng checksum** không chứng minh hai run có cùng quyền ghi, cùng provenance hoặc đúng hợp đồng: cùng dữ liệu có thể xuất phát từ hai tenant/cutoff khác nhau; một hash cần thuật toán/canonicalization có kiểm tra. Nếu một run chưa được phê duyệt, nó không được tự nhận quyền bằng cách chỉ ra checksum giống run đã công bố.

Ngược lại, **cùng `runId` nhưng checksum khác** là tình huống cần xem như conflict/nondeterminism hoặc một **version mới được cấp có chủ đích**. Không tự chấp nhận “last attempt wins” vì một task đã dùng reference snapshot khác, làm tròn khác hoặc map iteration không ổn định.

### Byte-identical và semantic-equivalent khác nhau

Hai file Parquet có thể khác byte do compression/order/metadata nhưng biểu diễn cùng dữ liệu nghiệp vụ. Nếu cần quyết định semantic equivalence, phải có canonical sort/row hash và định nghĩa grain, null, numeric precision, schema version. Ngược lại, checksum giống nhau về bytes nhưng dữ liệu có thể **thiếu input** do hai run cùng bỏ một partition; do đó còn phải đối soát **completeness**.

## 19. Lỗi logic vẫn có thể “publish đúng cách”

Một thuật toán CAS tuyệt đối đúng chỉ đảm bảo **không ghi đè bất ngờ** ở metadata. Nó không sửa được kết quả sai do:

- Dùng `sku` thay vì `(tenantId,sku)` khi join, gây cross-tenant match.
- Dimension N:1 có duplicate key, phép join làm nhân doanh thu.
- Khử replay bằng `amountCents` khiến hai giao dịch hợp lệ bị gộp.
- Lấy trung bình của các trung bình nhóm mà không dùng trọng số.
- Mất sự kiện late trong streaming do watermark/allowed lateness sai.
- Tràn `long` hoặc làm tròn tiền không đúng.
- Một batch chunk bị bỏ qua khi chỉ nhìn `maxCompletedOffset`.
- Đọc nhiều source/reference không cùng snapshot/cutoff.

Do đó, **điều kiện để cho phép publish** phải kiểm cả:

1. **Data completeness:** đủ input ranges/partitions, source snapshot đã chốt.
2. **Data correctness:** schema, validation/reject policy, uniqueness/cardinality và thống kê đối soát.
3. **Determinism/reproducibility:** transform/reference version, event-time/window policy, output grain.
4. **Authority/order:** expected base revision, generation/epoch và policy correction.
5. **Sink readiness:** artifact/manifest sẵn sàng, checksum, memory/quota và permission.

Không nên publish một artifact bị thiếu 10% input chỉ vì run ấy có generation cao nhất.

## 20. Cleanup, retention và backpressure khi nhiều run cùng tồn tại

Tách staging khỏi publication bảo vệ người đọc, nhưng cũng tạo nhiều artifact **chưa được chọn**. Một pipeline chạy hằng giờ, mỗi run tạo 50 GiB, sẽ hết quota nếu mọi run bị conflict đều giữ output vĩnh viễn.

| Tài nguyên | Nguy cơ | Cách quản lý |
|---|---|---|
| Run staging bytes | Nhiều run overlap cùng tạo dữ liệu lớn | Quota per dataset/tenant, giới hạn outstanding runs |
| Prepared artifacts không publish | Conflict/superseded tạo rác | Retention theo trạng thái, cleanup có điều kiện |
| Artifact đã publish cũ | Reader còn pin manifest v18 | Không xóa trước khi hết reader retention/cutoff |
| Publication history | Registry tăng theo run | Archival theo retry/backfill/audit horizon |
| Active pointer cache | Worker/reader giữ version cũ | TTL/invalidation có policy và version pinning |
| Part upload in-flight | Crash trước manifest | Bounded upload concurrency, abort/cleanup attempts |
| Commit request UNKNOWN | Caller không biết publish đã xảy ra | Query registry, không phát run ID mới liên tục |
| Backfill conflict backlog | Nhiều run đều thua CAS | Scheduler coalesce/hủy run lỗi thời trước compute |
| Checkpoint và CDC state | Cần replay để catch-up | Quota, retention và tránh đẩy progress vượt output an toàn |

### Garbage collection của artifact không được chạy bằng wildcard

Một GC hợp lý:

1. Liệt kê artifacts từ **registry/manifest references** có thẩm quyền.
2. Xác định active và những revision cũ còn reader đang dùng hoặc còn trong retention.
3. Chọn artifact **không còn tham chiếu** và đã quá thời hạn cleanup.
4. Xác minh không có run đang PREPARE/COMMIT/UNKNOWN cần artifact đó.
5. Xóa đúng artifact/part được định danh, có audit và khả năng retry.

Không dùng `DELETE staging/*` như một bước mặc định của run mới. Một run khác có thể đang dùng staging cùng prefix do lỗi namespace; xóa wildcard còn có thể đụng cả artifact của lần retry hoặc reader cũ.

### Concurrency limit không giải quyết conflict publication

Một `ThreadPoolExecutor(4)` hoặc `Semaphore(4)` bảo vệ số task/requests đồng thời, **không tự ngăn hai job riêng ghi vào cùng target**. Ngược lại, CAS bảo vệ publication metadata, không giới hạn bytes staging hay số DB connection. Nên có **cả admission/backpressure** và **conditional commit**.

Khi không đủ tài nguyên, đừng tăng quota để cứ tính lại các run chắc chắn không còn quyền publish. Có thể **cancel/coalesce run đã superseded** nếu biết chắc không còn output phụ thuộc hoặc nghĩa vụ side effect; cancellation vẫn cần được xử lý theo protocol, không tùy ý ACK nguồn hay xóa work đang UNKNOWN_COMMIT.

## 21. Giám sát và kiểm toán quyền công bố

Một dashboard chỉ báo `job_success=1` sẽ che mất việc một run **tính xong nhưng không trở thành active**. Nên đo:

| Metric / audit field | Mục đích |
|---|---|
| `runs_started` / `runs_computed` | Số run bắt đầu và tính xong |
| `runs_prepared` | Artifact/manifest đã xác nhận nhưng chưa công bố |
| `runs_published` | Số run trở thành active tại một thời điểm |
| `publication_conflicts{reason}` | CAS base mismatch, stale generation, same-run payload conflict |
| `publication_replay_hits` | Retry được trả receipt cũ |
| `publication_superseded_count` | Run từng publish hoặc prepared nhưng không còn active |
| `active_revision` / `active_generation` | Trạng thái công bố theo target |
| `stale_owner_fenced_writes` | Số thao tác ghi từ owner epoch cũ bị chặn |
| `publish_commit_unknown_count` | Số transaction chưa rõ outcome |
| `manifest_part_count` / `manifest_missing_parts` | Completeness của snapshot |
| `artifact_checksum_mismatches` | Phát hiện artifact không giống manifest |
| `source_snapshot_id` / `reference_snapshot_id` | Truy vết provenance, nên là audit/log field thay vì metric label cardinality cao |
| `prepared_not_published_bytes` | Dung lượng staging chưa công bố |
| `old_active_artifacts_retained` | Artifact cũ còn được reader pin |
| `read_snapshot_mismatch` | Reader ghép part của hai revision |
| `sink_commit_lag` / `checkpoint_lag` | Phần tính xong nhưng chưa bền hoặc chưa chốt nguồn |
| `reconciliation_mismatches` | Sai lệch số liệu sau publication |

### Truy vết một lần thay active

Một audit record có thể chứa:

```text
eventType=PUBLICATION_COMMITTED
targetKey=(T1,daily-revenue,2026-11-28)
oldRevision=17
newRevision=18
oldArtifact=artifact-A
newArtifact=artifact-B
runId=run-B
generation=42
sourceSnapshot=S2
transformVersion=v4
referenceSnapshot=catalog-v17
manifestChecksum=sha256:...
coordinatorDecision=APPROVED_CORRECTION
committedAt=...
```

Lưu log/audit có phân quyền; không lấy số tài khoản, event ID cá nhân hay payload nhạy cảm làm metric label. Với một lần rollback/correction có chủ đích, **tạo publication revision mới** với `reason`/`approvedBy` phù hợp thay vì xóa lịch sử làm người đọc không thể giải thích vì sao số liệu đổi.

### Tách ba loại “thành công”

```text
COMPUTE_SUCCEEDED: các chunk đã tính đúng theo contract
PUBLISH_SUCCEEDED: active pointer/manifest đã commit
DELIVERY_SUCCEEDED: downstream reader/consumer đã nhận/áp hiệu lực
```

Chúng không tương đương. Một run có thể compute thành công nhưng publish conflict; một snapshot đã được publish nhưng dashboard cache vẫn chưa refresh; broker có thể nhận event nhưng warehouse consumer chưa commit. **Chỉ gắn nhãn SUCCESS cho đúng phạm vi được xác nhận.**

## 22. Ma trận kiểm thử hai run cạnh tranh và phục hồi

### Bộ kiểm thử điều kiện công bố

| Tình huống | Cách tạo | Kỳ vọng |
|---|---|---|
| Một run bình thường | PREPARE + CAS đúng revision | PUBLISHED, active tăng đúng một |
| Hai run cùng base | A và B cùng `expectedRevision=17` | Một PUBLISHED, một CONFLICT; không lost update |
| Run cũ hoàn tất sau | B generation 20 publish, A gen 19 đến sau | A không ghi đè B |
| Run mới hơn thua race | A gen 19 publish trước, B gen 20 cùng base | B conflict; chỉ rebase sau policy review |
| Retry cùng run/content | Gửi publish hai lần | Receipt cũ, không tăng revision |
| Retry sau supersede | A từng publish, B đã thay active | A trả ALREADY_PUBLISHED_BUT_SUPERSEDED |
| Cùng run khác checksum | Replay run ID với artifact khác | Conflict, không âm thầm chọn cuối |
| Same checksum khác run | Hai run độc lập tạo byte-identical | Chỉ no-op nếu policy cho phép, vẫn giữ provenance |
| Artifact chưa đủ part | Một chunk bị thiếu | Không được đánh dấu READY hoặc publish |
| Checksum không khớp | Một part bị sửa sau manifest | Fail/alert, không phục vụ snapshot lỗi |
| Target khác tenant | T1 và T2 cùng ngày | Không ghi nhầm tenant, có thể publish độc lập |
| Target ngày khác nhau | A ngày 28, B ngày 29 | Có thể độc lập nếu manifest root không xung đột |
| Hai run sửa manifest tháng | A sửa ngày 28, B sửa ngày 29 cùng base | CAS chặn mất entry; loser merge/rebuild |
| Overwrite và append chồng lấn | A rewrite table, B append partition | Conflict write-set được phát hiện |
| Staging chung prefix | Hai attempts dùng cùng path | Test phải bác bỏ cấu hình; tách namespace |
| Worker A mất lease | B epoch mới publish, A còn request | Sink fence A |
| Commit thành công nhưng ACK mất | Cắt response ngay sau backend commit | Query history, trả receipt cũ |
| History có, active đã đổi | C đã supersede B | B không giành lại pointer |
| DB transaction rollback | Lỗi sau active update trước history insert | Cả active/history rollback |
| DB transaction commit timeout | Kết quả không rõ | Retry cùng run ID, đọc commit record |
| Object pointer không có CAS | Hai client `GET→PUT` không điều kiện | Test chứng minh lỗi; dùng conditional write |
| Reader đang pin revision cũ | Run mới publish và GC bắt đầu | Reader hoàn tất từ parts cũ được giữ |
| Mixed-part snapshot | Reader đổi active giữa query | Reader pin manifest một lần, không trộn |
| Backfill vs online stream | Backfill source cutoff cũ publish sau | Version/owner policy chặn stale write |
| Blue/green handoff | Backfill đến T, online có delta sau T | Replay/catch-up đầy đủ rồi mới swap |
| Streaming late UPDATE | Window v1→v2→v3 | Sink giữ bản mới, không cộng snapshots |
| CDC DELETE stale UPSERT | DELETE rev7, UPSERT rev6 tới sau | Tombstone/version guard chặn hồi sinh |
| Nhiều bảng root manifest | Một dataset con upload chưa đủ | Không publish root mới |
| Quota staging đầy | Nhiều runs PREPARED | Backpressure/fail an toàn, không xóa active |
| Crash trước pointer | Artifacts xong nhưng chưa active | Reader tiếp tục thấy phiên bản cũ |
| Crash sau pointer | Active đã đổi, worker chưa checkpoint | Registry/replay không publish lần hai |

### Kiểm thử bổ sung với ví dụ Java

Trong `main` của `PublicationRaceDemo` đã kiểm hai run tranh cùng revision và một successor được phép. Có thể thêm logic sau, **vẫn trong cùng `main`**:

```java
// Run đã thua CAS không được phép tự nâng base để ghi đè.
Artifact loser =
    da.status() == Status.PUBLISHED ? newer : older;
Decision staleAttempt = store.publish(loser, 0L);
if (staleAttempt.status() != Status.CONFLICT_BASE_REVISION) {
    throw new AssertionError("Losing run stole the target");
}

// Mỗi tenant có target độc lập.
Target anotherTenant = new Target(
    "T2", "daily-revenue", "2026-11-28"
);
Artifact isolated = new Artifact(
    anotherTenant, "run-T2", "artifact-T2", "sha-T2",
    "snapshot-S1", "transform-v4", 1L
);
store.stage(isolated);
if (store.publish(isolated, 0L).status() != Status.PUBLISHED
        || store.active(anotherTenant).revision() != 1L
        || store.active(target).revision() != 2L) {
    throw new AssertionError("Tenant isolation failed");
}
```

**Lưu ý quan trọng:** code ở ví dụ trước dùng `synchronized` nên test chỉ xác minh atomicity **trong một JVM**. Không dùng nó như bằng chứng tính đúng của một distributed lock, transaction SQL thật hoặc object-store conditional PUT. Production cần test với backend thực, nhiều process/node, network partition, mất ACK ở commit, crash sau pointer update, source replay và stale owner.

### Test đối soát dữ liệu, không chỉ metadata

Sau khi chạy hai execution plans/runs, cần so **same snapshot/cutoff**:

- Unique input records được chấp nhận, invalid/rejected và duplicate counts.
- Reference snapshot và transform/schema version.
- Group/join cardinality; output row count và sum/cents đúng grain.
- Manifest partCount, checksums, min/max keys hoặc source range coverage.
- Active artifact đang được reader dùng và lịch sử những revision đã thay.
- Result sau crash/retry bằng bản tính lại trên snapshot chuẩn.

Không chỉ kiểm “activeRevision tăng 1” rồi bỏ qua dữ liệu thực. Một run thiếu part hoặc join nhân số dòng vẫn có thể qua CAS mà báo cáo sai.

## 23. Checklist thiết kế chống ghi đè giữa các run

1. **Publication target key** đã phân biệt dataset, tenant, phân vùng/ngày và phạm vi snapshot đúng mức reader cần chưa?
2. **Run ID và attempt ID** đã tách biệt? Retry cùng run có giữ artifact/version hoặc phát hiện conflict khi nội dung khác không?
3. **Source snapshot/cutoff** có được chốt, kiểm đầy đủ và gắn với transform/reference/schema version không?
4. **Output được staging riêng và bất biến**? Không worker nào ghi vào phần của run khác hoặc sửa part đã publish chứ?
5. **Manifest READY** có đòi đủ mọi chunk, rejected branch, checksum và cardinality, không chỉ thấy file tồn tại không?
6. **Reader** có pin một active manifest revision và chỉ đọc part của revision đó không?
7. **Active pointer** có atomic conditional update/CAS tại backend đáng tin, kể cả lần đầu target chưa tồn tại không?
8. **Expected base revision** có được kiểm, tránh `GET→blind PUT` hoặc `SELECT→unconditional UPDATE` không?
9. **Generation/authority** có do coordinator cấp theo chính sách thay vì đo bằng giờ hoàn tất của worker không?
10. **CAS conflict** có làm run dừng publish và đánh giá lại, không tự rebase mù quáng không?
11. **Same-run retry** có publication history/receipt bền, phân biệt còn active với đã bị supersede không?
12. **Unknown commit** có readback registry/marker hoặc retry cùng khóa, không tạo run ID mới để “thử lại” không?
13. **Lease/fencing** có ngăn worker cũ ghi tại sink sau rebalance/rescale không?
14. **Ghi nhiều partition** có phát hiện write-set overlap và tránh xóa entry của run khác khỏi manifest root không?
15. **Nhiều dataset** có một root commit boundary khi reader đòi snapshot đồng nhất, không công bố nửa bộ kết quả không?
16. **Batch parallel chunks** có confirmed-range coverage/frontier và commit marker trước khi publish toàn run không?
17. **Streaming/window/CDC** có versioned output, tombstone, late updates và policy quyền ghi với backfill không?
18. **Blue/green cutover** có catch-up delta từ source cutoff, không bỏ event khi đổi active version không?
19. **Cleanup/retention** có giữ artifact đang active, reader còn pin, run UNKNOWN và receipt còn trong replay horizon không?
20. **Backpressure và quota** có giới hạn staging bytes, outstanding runs, sink in-flight và conflict retry budget không?
21. **Observability** có phân biệt COMPUTED, PREPARED, PUBLISHED, CONFLICT, SUPERSEDED và UNKNOWN_COMMIT không?
22. **Bảo mật** có quyền publish theo tenant/dataset, hạn chế copy/manifest và audit các lần override/correction không?
23. **Fault injection** đã kiểm hai run cùng base, stale owner, mất ACK sau commit, partial manifest, active pointer race và mixed reader snapshot chưa?
24. **Cam kết đối với người dùng** đã nói rõ một revision công bố thể hiện snapshot/cutoff nào, và khi nào bản sửa lịch sử có quyền supersede không?

## 24. Kết luận

**Ngăn hai lần chạy ghi đè lẫn nhau ngoài ý muốn** không chỉ là thêm một khóa cho scheduler hay đổi tên file tạm. Đó là việc **xác định ranh giới quyền công bố**: target có khóa logic đầy đủ, mỗi run có ID/provenance ổn định, mỗi artifact được chuẩn bị bất biến, và một bước **atomic conditional commit** kiểm base revision, authority/generation cùng quyền owner trước khi thay phiên bản active. Publication history giúp retry không nhân tác động và giúp phân biệt một run **đã từng publish** với một run **đang active**.

Trong DATA_PROCESSING, nguyên tắc ấy phải xuyên suốt **batch, incremental, streaming và hệ phân tán**: các chunk độc lập cần manifest hoàn chỉnh; late-event/CDC cần result version và tombstone; backfill và online job phải có handoff/catch-up; nhiều worker cần fencing; nhiều dataset cần root publication boundary khi người đọc đòi snapshot nhất quán. Khi kết hợp **idempotent sink, checkpoint, đối soát dữ liệu, quota và kiểm thử crash/race**, pipeline có thể cho phép nhiều run tính toán song song nhưng chỉ công bố **những phiên bản được phép, đầy đủ và có thể truy vết**, không âm thầm ghi đè kết quả mới bằng dữ liệu cũ.
