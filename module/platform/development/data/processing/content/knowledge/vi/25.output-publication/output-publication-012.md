# Thiết kế khả năng quay lại phiên bản kết quả đã được xác nhận

Trong một pipeline **DATA_PROCESSING**, dữ liệu được chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc một engine batch/streaming phân tán. Kết quả thường được **công bố** tới dashboard, API, báo cáo hoặc các hệ thống khác. Tuy nhiên, một bản kết quả mới có thể sai sau khi được đưa vào sử dụng: phép join nhân đôi fact, bảng tham chiếu lỗi, quy tắc lọc đổi không đúng, một partition chưa hoàn thành hoặc cửa sổ thời gian bị gán sai.

Khi ấy, nhóm vận hành cần **quay lại một phiên bản kết quả trước đó đã được kiểm tra và xác nhận**, thay vì tiếp tục cho người dùng đọc bản nghi ngờ trong lúc điều tra. Muốn rollback an toàn, cơ chế phải được thiết kế **từ lúc công bố đầu ra**, chứ không đợi đến ngày sự cố.

Bài thuộc chương **Công bố đầu ra** này trình bày cách tạo **kết quả bất biến có phiên bản**, lưu **chứng cứ xác nhận**, quản lý **con trỏ phiên bản đang phục vụ**, rollback bằng **conditional activation**, và kiểm soát **reader consistency, checkpoint, cache, correction, dữ liệu đến muộn, tác động bên ngoài và vòng đời lưu trữ**. Nội dung đặt trong phạm vi batch, micro-batch, streaming, xử lý phân tán và kiểm chứng kết quả của **DATA_PROCESSING**.

**Nguyên tắc:** thường không cần sửa file/bảng của bản mới cho giống bản cũ. Một kiến trúc dễ kiểm chứng hơn là **giữ mỗi kết quả đã chốt ở một phiên bản bất biến**, rồi **chuyển một tham chiếu công bố** từ version nghi ngờ sang **một version cũ đã xác nhận, còn nguyên vẹn và vẫn được phép phục vụ**, bằng thao tác atomic hoặc có điều kiện theo khả năng storage.

## 1. Tình huống: bản doanh thu R2 có lỗi sau công bố

Một pipeline tính doanh thu theo vùng:

~~~text
Input snapshot S-71
  -> validate/dedup
  -> temporal join bảng giá P-42
  -> group by region / sum
  -> output snapshot R1
  -> validate / seal
  -> published pointer sales/current = R1
~~~

Một bản release sau đó thay quy tắc và công bố R2:

| Version | VN | SG | Trạng thái lúc công bố |
|---|---:|---:|---|
| R1 | 200.00 | 120.00 | VERIFIED |
| R2 | 200.00 | 240.00 | VERIFIED theo các kiểm tra đã cấu hình |

Một ngày sau, phát hiện R2 đã nhân đôi các đơn ở SG vì hai bản giá hiệu lực cùng lúc. Mục tiêu là:

1. Ngừng phục vụ R2 tại phạm vi bị ảnh hưởng.
2. Chọn R1 **nếu R1 còn phù hợp với ngữ nghĩa báo cáo hiện tại** và các kiểm tra bổ sung.
3. Chuyển alias `sales/current` về R1.
4. **Giữ nguyên R2** và provenance để tìm nguyên nhân, đối soát người đã đọc.
5. Không gửi lại thanh toán/email hoặc sửa offset nguồn chỉ vì đổi alias.
6. Khi tính được R3 đã sửa lỗi, tạo và công bố **R3 mới**, không ghi đè R1.

**Đã xác nhận không đồng nghĩa luôn đúng mãi mãi.** R2 từng vượt qua bộ kiểm tra cũ nhưng vẫn có lỗi chưa được kiểm tra. Tương tự, R1 có thể không còn đáp ứng giới hạn staleness hoặc schema hiện tại. Rollback cần **đánh giá lại đích**, không chỉ chọn version cũ nhất.

## 2. Phân biệt rollback công bố, khôi phục và tính lại

| Hoạt động | Điều thay đổi | Điều không tự làm |
|---|---|---|
| **Publication rollback** | Pointer/alias của kết quả đang phục vụ | Không undo nguồn hoặc external side effects |
| **Checkpoint recovery** | State xử lý và source positions của job | Không nhất thiết đổi published result |
| **Replay/recompute** | Tính lại đầu vào theo quy tắc được chọn | Không tự công bố atomic |
| **Correction/retraction** | Đóng góp hoặc revision kết quả | Không phải luôn quay toàn bộ dataset về bản cũ |
| **Deployment rollback** | Version code đang chạy | Không sửa output sai đã được ghi |
| **Schema rollback** | API/format hay migration | Không tự bảo đảm dữ liệu vẫn tương thích |
| **Compensation** | Hành động bù trừ một side effect | Không xóa lịch sử nghiệp vụ đã xảy ra |

**Rollback công bố** thường xảy ra ở ranh giới **serving/read**. Nếu `sales/current` quay về R1, source log, checkpoint của stream và các artifact R2 vẫn giữ nguyên trừ khi có một **kế hoạch riêng** được phê duyệt.

Nếu hệ thống chỉ có **một bảng kết quả bị UPDATE trực tiếp** và không giữ snapshot/history, việc quay về có thể đòi **recompute, restore backup hoặc compensation**. Không thể hứa rollback tức thì nếu chưa thiết kế lưu các phiên bản trước.

## 3. Ba cấu phần của kiến trúc có thể rollback

~~~mermaid
flowchart TD
    S[Source snapshot / source offsets] --> P[Processing pipeline]
    R[Rule + reference versions] --> P
    P --> T[Stage output R2]
    T --> V[Validate / reconcile]
    V -->|PASS| Z[Seal immutable result R2]
    V -->|FAIL| E[Reject / investigate]
    Z --> C[Conditional activation]
    O[Previously verified R1] --> C
    C --> A[Published pointer sales/current]
    A --> Q[API / dashboard readers]
    A --> H[Audit + activation history]
~~~

1. **Immutable result artifact:** tập rows/files và manifest của một version, ví dụ `sales/R1/part-0000.jsonl`, có checksum và schema.
2. **Verification receipt:** bằng chứng version được xử lý đầy đủ và vượt bộ kiểm tra `validationPolicy=v5`, kèm khả năng đánh dấu phiên bản không còn an toàn để phục vụ.
3. **Published pointer/alias:** bản ghi nhỏ `logicalDataset → snapshotId` kèm `generation`, cập nhật có điều kiện và ghi audit.

Minh họa:

~~~text
Trước rollback:
  current = {snapshotId: R2, generation: 12}
  R1 [immutable, retained]
  R2 [immutable, retained]

Sau rollback:
  current = {snapshotId: R1, generation: 13}
  R1 [immutable, retained]
  R2 [immutable, retained for investigation]
~~~

**Generation tăng** dù snapshot ID quay về R1. Nhờ vậy, hệ phân biệt được **R1 kích hoạt lần đầu** với **R1 được kích hoạt lại sau rollback**.

## 4. Năm bất biến nền tảng

### A. Pointer chỉ trỏ đến artifact đầy đủ và được phép

~~~text
published.snapshotId
   ∈ immutableRetainedAndCurrentlyEligibleSnapshots
~~~

Không chuyển pointer đến một prefix mới ghi 7/10 files hoặc result đã bị thu hồi vì sai nghiệp vụ.

### B. Snapshot đã seal không bị sửa

~~~text
snapshotId -> contentDigest + schemaVersion + sourceManifest + ruleSet
~~~

Không dùng cùng một `snapshotId` cho hai nội dung khác nhau. Muốn sửa báo cáo phải tạo version/revision mới và giữ lineage.

### C. Mọi activation có điều kiện theo generation

~~~text
activate(target=R1, expectedGeneration=12)
  succeeds only if currentGeneration == 12
  newGeneration = 13
~~~

Nếu có job khác đồng thời muốn publish R3, chỉ một thao tác thắng. Thao tác thua phải **đọc lại state và quyết định lại**, không retry mù.

### D. Mỗi request chỉ dùng một snapshot nhất quán

Một API request không được lấy header của R2 và tổng của R1 vì pointer đổi giữa hai lần truy vấn. Reader cần pin version một lần hoặc dùng isolation tương đương.

### E. Audit phải giải thích được mọi lần công bố

Giữ version trước/sau, generation trước/sau, lý do, incident/approval, thời điểm, scope, verification receipt, kết quả conditional update và trạng thái sau khi xác minh.

Nếu pointer và audit nằm ở hai hệ khác nhau, một update pointer thành công **không tự làm audit ở hệ kia thành công**. Cần transactional outbox, reconciliation hoặc giao thức có bảo đảm tương xứng.

## 5. Thế nào là “phiên bản đã được xác nhận”?

| Tầng xác nhận | Câu hỏi | Chứng cứ |
|---|---|---|
| Input completeness | Đã đọc đủ snapshot/ranges? | File manifest, source offsets, input counts |
| Task/partition completion | Mọi chunk bắt buộc đã commit? | Chunk IDs và partial receipts |
| Validation/schema | Schema có đúng contract? | Schema version, nullability, contract tests |
| Dedup | Một logical event đóng góp đúng? | Event keys, duplicate/conflict counts |
| Business reconciliation | Count/sum/filter có đúng? | Group totals, reference implementation |
| Join/reference | Có duplicate temporal keys? | Reference snapshot, valid-time checks |
| Numeric/time | Precision, timezone, window có đúng? | Rule/config digest |
| Output integrity | Tất cả object/files đầy đủ? | Content hashes, row counts |
| Required side outputs | Quarantine/corrections đã commit? | Side-output receipts |
| Reader compatibility | API và dashboard đọc được bản cũ? | Compatibility matrix |
| Security/scope | Có quyền phục vụ version này? | Tenant/ACL policy |
| Rollback suitability | Có đáp ứng freshness và ràng buộc hiện tại? | Staleness, legal validity, approval |

Một artifact có `VERIFIED` ở quá khứ có thể bị gắn `REVOKED_FOR_SERVING` sau khi phát hiện lỗi. **Không sửa xóa lịch sử kiểm tra cũ**; ghi thêm decision mới cho biết lúc nào và vì sao không còn đủ điều kiện.

### Verification receipt minh họa

~~~yaml
verificationId: "verify-sales-R1-v5"
snapshotId: "sales/R1"
contentDigest: "<sha256-of-sealed-output>"
sourceManifestId: "orders-S71"
ruleSetId: "sales-rule-v1"
referenceSnapshotId: "price-P42"
validationPolicyVersion: "sales-validation-v5"
inputCompleteness: PASS
aggregateReconciliation: PASS
outputIntegrity: PASS
consumerCompatibility: PASS
overall: PASS
verifiedAt: "2026-11-15T23:10:00Z"
~~~

Checksum ở đây là placeholder; hệ thật phải tính checksum thực, bảo vệ receipt và xác nhận nó đến từ một verifier đáng tin.

## 6. Manifest của một phiên bản kết quả

~~~yaml
manifestVersion: "1"
snapshotId: "sales/R1"
logicalDataset: "sales-by-region"
status: SEALED
sourceManifestId: "orders-S71"
ruleDigest: "<canonical-rule-digest>"
referenceSnapshotId: "price-P42"
schemaVersion: "sales-region-v2"
numericPolicy: "BigDecimal-scale2-HALF_EVEN"
timezone: "UTC"
files:
  - path: "sales/R1/part-0000.jsonl"
    objectVersion: "immutable-revision-6"
    sha256: "<computed-digest-0>"
    expectedRows: 8
  - path: "sales/R1/part-0001.jsonl"
    objectVersion: "immutable-revision-3"
    sha256: "<computed-digest-1>"
    expectedRows: 6
expectedTotalRows: 14
validationReceiptId: "verify-sales-R1-v5"
publicationHistoryRef: "sales-publication-journal"
~~~

**Output manifest** mô tả nội dung version đã chốt; **input/run manifest** giải thích đã dùng những nguồn, rule, schema và tham chiếu nào để tính ra version đó. Kết nối cả hai để vừa rollback vừa kiểm toán kết quả.

Trước khi kích hoạt lại một bản cũ, xác minh:

- Các object versions/chunks và checksum còn tồn tại, đọc được.
- Schema và API reader hiện nay vẫn hỗ trợ.
- Tenant scope và quyền sử dụng còn hợp lệ.
- Rule/reference snapshot gắn với version không bị tuyên bố bất hợp lệ cho mục đích phục vụ.
- Verification receipt còn truy cập được, version đáp ứng policy hiện tại.
- Retention/grace period đủ để các request đọc lâu không bị mất file.

## 7. Hai trục trạng thái: artifact readiness và serving selection

Một lifecycle thường thấy:

~~~text
PLANNED -> PROCESSING -> STAGED -> VALIDATING
                                   |
                       FAIL ------+------ PASS
                         |                 |
                      REJECTED          VERIFIED -> SEALED
                                           |
                                        INACTIVE
                                           |
                                        ACTIVE
                                           |
                                        INACTIVE
                                           |
                                      ACTIVE AGAIN
~~~

Nên tách:

1. **Artifact readiness:** `STAGED / VERIFIED / SEALED / REVOKED / DELETED`.
2. **Serving selection:** `ACTIVE / INACTIVE`, cùng activation generation.

Nhờ đó R1 có thể vẫn **SEALED, INACTIVE**, rồi quay lại **ACTIVE** mà không cần ghi lại bytes. R2 có thể đã được SEALED và từng ACTIVE, nhưng bị **REVOKED_FOR_SERVING** và giữ để điều tra.

Không sử dụng một trường `status=COMPLETED` duy nhất để vừa biểu diễn dữ liệu đã ghi đủ, vừa biểu diễn kiểm thử hợp lệ, vừa biểu diễn đang được phục vụ.

## 8. Quy trình công bố ban đầu để hỗ trợ rollback về sau

1. Tạo `snapshotId` và source/run metadata bất biến.
2. Ghi output vào **staging riêng**, có attempt ID; không đụng published files.
3. Chờ đủ mọi partition/chunk và required side outputs.
4. Đối soát input, dedup, join cardinality, group totals, window finality và schema.
5. Seal manifest, checksums và content objects; bảo đảm khả năng đọc.
6. Ghi verification receipt gắn với validation policy rõ.
7. Kiểm tra schema, quyền, reader compatibility, cache và retention.
8. Đọc current pointer với generation.
9. Conditional activate target chỉ khi current generation khớp.
10. Ghi audit/activation event bền vững.
11. Sau switch, kiểm tra reader thực sự lấy đầy đủ một snapshot.
12. Giữ phiên bản trước trong retention, không GC ngay khi superseded.

**Không đổi pointer trước khi output đã seal.** Một thành công ghi manifest không có nghĩa toàn bộ result files đã hoàn tất nếu không kiểm tra chúng.

## 9. Runbook rollback có kiểm soát

1. **Phạm vi:** xác định dataset, tenant, report date, API namespace hoặc window bị ảnh hưởng.
2. **Chặn publisher lỗi:** ngăn job tiếp tục tự động promote R2 sau rollback.
3. **Đọc current pointer:** lấy `snapshotId` và `generation` hiện tại.
4. **Chọn target:** phiên bản đã xác nhận, đầy đủ, tương thích và còn được phép.
5. **Kiểm tra target:** object checksum, source manifest, verification và staleness policy.
6. **Đánh giá consumers:** API contract, cache/CDN, exports, downstream mirror và external effects.
7. **Conditional switch:** từ `R2/g12` về `R1/g13` bằng CAS/transaction.
8. **Nếu conflict:** đọc lại current, không tự overwrite một quyết định publish khác.
9. **Xác minh traffic:** response version, dữ liệu, cache và alert sau switch.
10. **Ghi audit và incident:** before/after, approval, reason, scope, receipt.
11. **Xử lý các bên đã tiêu thụ R2:** notify, correction hoặc restatement theo protocol.
12. **Fix-forward:** tạo R3 từ quy tắc đã sửa, xác nhận và publish sau, không sửa R1.

Rollback pointer **không tự xóa CSV R2 đã tải**, không hoàn trả tác động giao dịch và không đưa consumer offsets về vị trí cũ.

## 10. Atomic conditional pointer switch và ngăn lost update

~~~text
CURRENT = {version: R2, generation: 12}

Request A: rollback to R1, expectedGeneration=12
Request B: promote R3, expectedGeneration=12

Chỉ một request được thành công:
  nếu A thắng -> CURRENT={R1,13}
  B phải đọc lại và quyết định có nên promote R3 nữa không
~~~

Tại sao generation tăng ngay cả khi quay về R1? Vì hiện tượng **ABA**:

~~~text
R1/g7 -> R2/g8 -> R1/g9

Current version ID lại là R1,
nhưng không giống trạng thái đã quan sát ở generation=7.
~~~

Chỉ so `versionId` mà bỏ generation có thể làm một yêu cầu cũ ghi nhầm lên trạng thái mới.

### Pseudo SQL dùng một transaction

~~~sql
BEGIN TRANSACTION;

UPDATE published_dataset
SET snapshot_id = :target_id,
    generation = generation + 1
WHERE dataset_id = :dataset_id
  AND generation = :expected_generation
  AND snapshot_id = :expected_snapshot_id;

-- Nếu số rows cập nhật khác 1: ROLLBACK, trả CONFLICT.
-- Trước/đồng thời phải xác minh target đủ điều kiện theo
-- transaction isolation / constraint của database.

INSERT INTO publication_audit(
  dataset_id, from_id, to_id, from_generation,
  to_generation, approval_id, reason
) VALUES (
  :dataset_id, :expected_snapshot_id, :target_id,
  :expected_generation, :expected_generation + 1,
  :approval_id, :reason
);

COMMIT;
~~~

Đây là **pseudo SQL**, không phải lệnh chạy nguyên trạng cho mọi hệ quản trị. Cách kiểm tra affected rows, validation lock, foreign key, MVCC và transaction isolation tùy DB. Nếu `UPDATE` không đổi row nhưng code vẫn commit một audit “đã rollback”, lịch sử bị sai.

**Transaction ở DB A chỉ atomic trong DB A.** Nếu audit notification cần ghi ở một dịch vụ khác, cân nhắc transactional outbox/consumer idempotent hoặc reconciler bền vững.


## 11. Cách triển khai theo loại storage và serving

| Nơi công bố | Cách có thể rollback | Điều kiện cần kiểm tra |
|---|---|---|
| Object store + manifest | Pointer/current manifest trỏ immutable prefix | Conditional update, ETag/version, cache, retention |
| Relational DB | Bảng active revision + transactional audit | MVCC, isolation, row lock hoặc optimistic concurrency |
| Lakehouse/table snapshots | View/alias/snapshot reference theo engine | Time-travel retention và schema evolution |
| Search index | Đổi alias index v2 về index v1 | Atomic alias operation thực tế, index lifecycle |
| HTTP/API | Reader dùng published revision ID | ETag, cache key, request consistency |
| Dashboard/materialized view | Chọn dataset version/commit ID | Reader refresh, historical exports |
| Append-only event sink | Phát revision/retraction/compensation | Pointer không thu hồi event đã phát |
| Multi-region serving | Conditional switch và propagation protocol | Replication delay, split-brain và consistency |

### Object store: không giả định đổi tên thư mục là atomic

Một số object store không hỗ trợ atomic directory rename. Một kiến trúc khả thi là **ghi mọi object dưới prefix versioned bất biến**, chốt manifest, rồi cập nhật một **pointer object nhỏ** bằng điều kiện `If-Match`/ETag hoặc cơ chế tương đương **nếu provider thực sự hỗ trợ**.

Trước khi dùng:

- Kiểm tra conditional update của pointer có chống ghi đè đồng thời không.
- Xác nhận reader có được bảo đảm nhất quán khi đọc pointer/manifest hay không.
- Không giả định mọi vùng/replica/CDN thấy bản mới cùng lúc.
- Cache pointer và cache immutable artifact phải được cấu hình riêng.
- Giữ các object của R1/R2 đủ lâu cho request đã pin chúng.
- Xử lý object versioning/garbage collection không dựa vào directory listing mơ hồ.

### Database: transaction chỉ bao phủ trạng thái nằm trong DB đó

Với DB hỗ trợ MVCC và transaction, có thể giữ một bảng `published_dataset` chứa `active_snapshot_id` và `generation`, cùng audit row trong **cùng transaction**. Tuy nhiên, nếu output files ở object store thì DB transaction **không thể tự rollback việc upload các file**. Cần seal output trước, xác minh read-after-publish và giữ immutable artifacts.

### Multi-region: rollback có thể không đồng thời được mọi nơi nhìn thấy

Nếu vùng A đã đổi pointer về R1 nhưng vùng B còn replica/cache R2, hai người dùng có thể thấy hai version. Cần xác định rõ mức bảo đảm:

- **Eventual consistency:** chấp nhận một giai đoạn chuyển tiếp có độ trễ; cung cấp version trong response.
- **Strong/linearizable publication:** phục vụ qua một điểm quyết định nhất quán hoặc protocol tương đương.
- **Fail-closed:** nếu rollback do rủi ro nghiêm trọng, có thể tạm ngừng trả kết quả ở vùng chưa được xác minh.
- **Regional pinning:** mọi request trong một vùng chỉ đọc artifact có thể truy cập tại vùng đó.

Không tuyên bố có *rollback toàn cầu tức thì* nếu hệ chỉ có update pointer từng vùng một cách không đồng bộ.

## 12. Người đọc phải pin một version trong toàn request

Một request có hai phép đọc:

~~~text
Request Q:
  Query #1: header từ sales/current -> R2
  Operator rollback current R2 -> R1
  Query #2: totals từ sales/current -> R1

Response Q = header R2 + totals R1
~~~

Đây là **mixed-version read**. Reader nên:

1. Đọc `current` đúng **một lần** tại đầu request, nhận `snapshotId` và `generation`.
2. Pin snapshot ID cho mọi query/file hoặc dùng transaction snapshot isolation tương đương.
3. Trả version/generation trong response metadata để điều tra sau sự cố.
4. Dùng cache key có version, tránh ghép cache header R2 với cache values R1.
5. Đừng xóa artifact đang được request cũ sử dụng; áp retention/grace period hoặc reader leases.
6. Nếu caller yêu cầu strict freshness hay monotonic reads, thiết kế thêm session token/semantic contract.

Ví dụ response:

~~~text
GET /reports/sales/current

200 OK
X-Dataset-Version: sales/R1
X-Publication-Generation: 13
ETag: "representation-specific-validator"

{
  "version": "sales/R1",
  "generation": 13,
  "totals": {"VN": "200.00", "SG": "120.00"}
}
~~~

`ETag` phải phù hợp representation HTTP thực tế; không tùy ý sao chép digest của file nội bộ nếu API có format/metadata khác.

**Một người đọc** có thể hoàn thành request đã pin R2 ngay sau khi rollback, trong khi request mới dùng R1. Nếu cần chặn R2 vì lý do bảo mật, phải có thêm cơ chế revoke/deny hay traffic gate; pointer switch một mình không hủy các request đang chạy.

## 13. Java 17: mô phỏng publication pointer và rollback có kiểm soát

Ví dụ độc lập minh họa:

- Hai **snapshot logic bất biến** được tính từ kết quả đã gom nhóm.
- Mỗi snapshot có **content digest SHA-256** tính từ các trường cố định và bản đồ tổng được sort theo khóa.
- `VerificationReceipt` mô phỏng chứng cứ xác nhận; registry từ chối target không vượt kiểm tra.
- Một `AtomicReference` giữ **pointer, generation và activation history** cùng một đối tượng trạng thái bất biến.
- Khi công bố R1→R2 rồi rollback R2→R1, cả R1 lẫn R2 được giữ.
- Một yêu cầu cũ dùng expected generation=2 bị từ chối sau khi current chuyển tới generation=3.

**Phạm vi giới hạn:** đây là simulation **trong một JVM**, không có storage bền vững, xác thực receipt, transaction ngoài tiến trình, broker hoặc multi-node fencing. `AtomicReference` không tự cung cấp atomic distributed publication.

Lưu thành file `VerifiedPublicationRollbackDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicReference;

public final class VerifiedPublicationRollbackDemo {

    record Snapshot(
            String id,
            String sourceManifestId,
            String ruleVersion,
            Map<String, BigDecimal> totals,
            String sha256) {
        Snapshot {
            Objects.requireNonNull(id);
            Objects.requireNonNull(sourceManifestId);
            Objects.requireNonNull(ruleVersion);
            Objects.requireNonNull(totals);
            Objects.requireNonNull(sha256);
            if (id.isBlank() || sourceManifestId.isBlank()
                    || ruleVersion.isBlank()) {
                throw new IllegalArgumentException("Missing metadata");
            }
            totals = Map.copyOf(totals);
        }
    }

    // Mô phỏng receipt đã được tạo bởi một verifier đáng tin.
    record Receipt(
            String snapshotId,
            String expectedDigest,
            boolean inputComplete,
            boolean reconciled,
            boolean eligibleForServing) {}

    record Activation(
            long generation,
            String fromSnapshotId,
            String toSnapshotId,
            String reason) {}

    record State(
            String activeSnapshotId,
            long generation,
            List<Activation> history) {
        State {
            history = List.copyOf(history);
        }
    }

    static void appendText(MessageDigest md, String text) {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        md.update(ByteBuffer.allocate(4)
                .putInt(bytes.length).array());
        md.update(bytes);
    }

    static String digest(
            String id, String source, String rule,
            Map<String, BigDecimal> totals) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            appendText(md, "SNAPSHOT-V1");
            appendText(md, id);
            appendText(md, source);
            appendText(md, rule);
            new TreeMap<>(totals).forEach((region, amount) -> {
                appendText(md, region);
                appendText(md, amount.toPlainString());
            });
            return HexFormat.of().formatHex(md.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    static Snapshot create(
            String id, String source, String rule,
            Map<String, BigDecimal> amounts) {
        Map<String, BigDecimal> normalized = new TreeMap<>();
        amounts.forEach((region, amount) -> {
            if (region == null || region.isBlank()
                    || amount == null || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid total");
            }
            normalized.put(region,
                    amount.setScale(2, RoundingMode.UNNECESSARY));
        });
        return new Snapshot(
                id, source, rule, normalized,
                digest(id, source, rule, normalized));
    }

    static final class PublicationRegistry {
        private final Map<String, Snapshot> snapshots;
        private final Map<String, Receipt> receipts;
        private final AtomicReference<State> state =
                new AtomicReference<>(new State("NONE", 0L, List.of()));

        PublicationRegistry(
                List<Snapshot> snapshotList,
                List<Receipt> receiptList) {
            Map<String, Snapshot> byId = new HashMap<>();
            for (Snapshot s : snapshotList) {
                if (byId.putIfAbsent(s.id(), s) != null) {
                    throw new IllegalArgumentException("Duplicate ID");
                }
            }
            Map<String, Receipt> byReceiptId = new HashMap<>();
            for (Receipt r : receiptList) {
                if (byReceiptId.putIfAbsent(r.snapshotId(), r) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate receipt");
                }
            }
            this.snapshots = Map.copyOf(byId);
            this.receipts = Map.copyOf(byReceiptId);
        }

        State readState() {
            return state.get();
        }

        Snapshot readPinnedSnapshot(State observed) {
            return snapshots.get(observed.activeSnapshotId());
        }

        boolean stillRetains(String id) {
            return snapshots.containsKey(id);
        }

        State activate(
                String targetId, long expectedGeneration,
                String reason) {
            if (reason == null || reason.isBlank()) {
                throw new IllegalArgumentException("Missing reason");
            }

            Snapshot target = snapshots.get(targetId);
            Receipt receipt = receipts.get(targetId);
            if (target == null || receipt == null
                    || !receipt.inputComplete()
                    || !receipt.reconciled()
                    || !receipt.eligibleForServing()
                    || !Objects.equals(
                            receipt.expectedDigest(), target.sha256())
                    || !Objects.equals(
                            target.sha256(),
                            digest(target.id(),
                                   target.sourceManifestId(),
                                   target.ruleVersion(),
                                   target.totals()))) {
                throw new IllegalStateException(
                        "Target has no valid verification: " + targetId);
            }

            for (;;) {
                State before = state.get();
                if (before.generation() != expectedGeneration) {
                    throw new ConcurrentModificationException(
                            "Stale publication generation");
                }

                List<Activation> audit =
                        new ArrayList<>(before.history());
                audit.add(new Activation(
                        before.generation() + 1,
                        before.activeSnapshotId(),
                        targetId, reason));
                State after = new State(
                        targetId,
                        before.generation() + 1,
                        audit);

                if (state.compareAndSet(before, after)) {
                    return after;
                }
                // Có update đồng thời: đọc lại;
                // chỉ tiếp tục nếu expected generation vẫn đúng.
            }
        }
    }

    public static void main(String[] args) {
        Snapshot r1 = create(
                "R1", "orders-S71", "sales-rule-v1",
                Map.of(
                        "VN", new BigDecimal("200.00"),
                        "SG", new BigDecimal("120.00")));
        Snapshot r2 = create(
                "R2", "orders-S72", "sales-rule-v2",
                Map.of(
                        "VN", new BigDecimal("200.00"),
                        "SG", new BigDecimal("240.00")));

        Receipt check1 =
                new Receipt("R1", r1.sha256(), true, true, true);
        Receipt check2 =
                new Receipt("R2", r2.sha256(), true, true, true);

        PublicationRegistry registry =
                new PublicationRegistry(
                        List.of(r1, r2), List.of(check1, check2));

        State first = registry.activate("R1", 0L, "initial");
        State second = registry.activate(
                "R2", first.generation(), "release-v2");
        State rollback = registry.activate(
                "R1", second.generation(), "incident-rollback");

        State readerPinned = registry.readState();
        Snapshot serving = registry.readPinnedSnapshot(readerPinned);

        boolean staleRejected = false;
        try {
            registry.activate("R2", 2L, "stale-request");
        } catch (ConcurrentModificationException expected) {
            staleRejected = true;
        }

        System.out.println(
                "GENERATIONS=" + first.generation()
                + "," + second.generation()
                + "," + rollback.generation());
        System.out.println(
                "ACTIVE=" + readerPinned.activeSnapshotId()
                + " totals=" + new TreeMap<>(serving.totals()));
        System.out.println(
                "HISTORY_SIZE=" + readerPinned.history().size());
        System.out.println("STALE_REJECTED=" + staleRejected);
        System.out.println(
                "R2_RETAINED=" + registry.stillRetains("R2"));
    }
}
~~~

Output:

~~~text
GENERATIONS=1,2,3
ACTIVE=R1 totals={SG=120.00, VN=200.00}
HISTORY_SIZE=3
STALE_REJECTED=true
R2_RETAINED=true
~~~

### Phân tích các đặc điểm quan trọng

1. `create` chuẩn hóa tiền ở scale 2 và digest theo **thứ tự region có sort**, không dựa vào thứ tự duyệt `HashMap`.
2. `Snapshot` giữ bản sao Map bất biến. `Map.copyOf` không bảo đảm iteration order, nên output kiểm tra/sắp xếp bằng `TreeMap`.
3. `Receipt` mô phỏng kết quả xác nhận từ verifier. Trong hệ thật **không được tin chỉ vì caller truyền `true`**: cần xác thực nguồn, policy và chữ ký/quyền của receipt.
4. `AtomicReference<State>` giữ **pointer + history cùng một state immutable**, nên trong demo việc đổi pointer và thêm audit là một CAS.
5. `expectedGeneration` phát hiện yêu cầu cũ. Một request thua CAS **không** ghi đè quyết định mới.
6. Reader nhận `State` một lần rồi resolve snapshot ID cố định; không truy vấn current thêm khi đọc nội dung.
7. R2 được giữ để phân tích. Rollback **không xóa dữ liệu R2** hoặc hoàn tác những ai từng đọc R2.
8. Nếu muốn chặn R2 sau incident, cần **thêm registry eligibility/revocation động** có kiểm tra trước activation. Mã mẫu chỉ có receipt giả lập ban đầu.
9. Toàn bộ state mất khi JVM thoát. Production cần durable transactional pointer, object store/table history, audit và cơ chế phân quyền.
10. Mã không xử lý external side effects, streaming state, source checkpoint hoặc multi-region consistency; chúng là vấn đề khác được thiết kế kèm theo cơ chế publication.


## 14. Batch: rollback một kết quả tổng hợp nhiều partition

Giả sử job batch có 4 input chunks và 2 output partitions:

~~~text
Immutable source manifest M-71:
  C0, C1, C2, C3

Task results:
  C0 -> partial P0
  C1 -> partial P1
  C2 -> partial P2
  C3 -> partial P3

Merge / global validation
  -> result snapshot R2: out-0000, out-0001
  -> validate + seal
  -> activate pointer
~~~

Nếu C2 bị lỗi nhưng coordinator công bố R2 từ C0/C1/C3, R2 **không đủ input**. Một rollback về R1 có thể phục hồi dashboard nhanh, nhưng root cause vẫn phải được xử lý trước khi tạo R3.

### Quy trình công bố batch an toàn

1. Manifest nguồn chốt tập chunk/range cần xử lý theo snapshot.
2. Task output ghi dưới namespace có `runId/chunkId/attemptId`.
3. Trước merge, mỗi chunk bắt buộc có đúng **một committed logical partial**; retry không được cộng cả attempt cũ lẫn mới.
4. Global aggregation theo contract, ví dụ cộng `BigDecimal`; với average merge `sum + count` chứ không cộng local averages.
5. Kiểm tra đủ nhóm, count, duplicate identities, input/output digest và các nhánh quarantine.
6. Ghi final output version riêng và **seal manifest** sau khi mọi file tồn tại.
7. Chỉ sau đó cho phép `current` trỏ tới version mới.
8. Giữ version cũ trong rollback retention.

### Chỉ rollback một partition output được không?

Thường **không thể** chỉ đổi `out-0001` về file R1 nếu schema/rule và các phần khác của R2 không tương thích. Nếu output version là **một dataset logic**, rollback toàn bộ con trỏ về **một snapshot nhất quán** dễ chứng minh hơn.

Rollback theo partition hoặc tenant chỉ hợp lệ khi contract chủ động chia dataset thành những đơn vị có thể công bố độc lập, với **manifest version-vector** hoặc phạm vi đích rõ. Nếu join/grouping yêu cầu toàn cục, thay riêng một phần có thể khiến báo cáo vừa chứa rule cũ vừa chứa rule mới.

## 15. Streaming: rollback published result khác restore processing checkpoint

Trong streaming, tiến độ thường gồm:

~~~text
Source:
  P0 nextOffset = 1700
  P1 nextOffset = 1400

Processing state:
  keyed state snapshot K-58
  window state checkpoint W-58
  watermark/timers checkpoint T-58

Serving:
  published result revision R2, generation=12
~~~

Khi phát hiện R2 sai và chuyển pointer về R1/g13:

- **Source offsets không tự lùi** về checkpoint cũ.
- State processor vẫn có thể tiếp tục tính với quy tắc hoặc reference sai.
- Job còn chạy có thể **tự publish R3** và ghi đè rollback nếu thiếu điều phối publisher.
- Một window mới có thể đã phát correction từ R2, trong khi reader sau rollback chỉ nhìn R1.
- Downstream đã tiêu thụ changelog R2 không tự hiểu việc con trỏ đổi.

### Ba chiến lược khôi phục cần phân biệt

| Mục tiêu | Chiến lược | Điều kiện |
|---|---|---|
| Phục hồi **serving** tức thời | Quay current pointer về R1 | R1 còn hợp lệ, API có versioned snapshots |
| Khôi phục **processing state** | Restore checkpoint/savepoint với source offsets tương thích | Checkpoint còn, sink/output replay idempotent |
| Sửa **kết quả lịch sử** | Replay/backfill và công bố R3/correction revision | Immutable input, rule/ref version, reconciliation |

Không được thực hiện “rollback output” rồi **reset consumer offsets** tùy ý để thử tính lại: nếu sink không idempotent, dữ liệu có thể bị tính hai lần; nếu log hết retention, replay có thể thất bại; nếu state dùng checkpoint khác offset, kết quả sẽ không nhất quán.

### Tạm dừng publisher khi incident

Một quy trình có thể đặt **publication gate** theo dataset/epoch, trong khi luồng tính toán tiếp tục chạy nhưng **không được promote** version mới. Cần xác định ai được mở gate, những version nào còn eligible và cách xử lý kết quả đã tính trong thời gian tạm dừng.

## 16. Windowed aggregates: quay về một snapshot cũ có thể làm lùi dữ liệu hợp lệ

Một window `[10:00,10:05)` đã công bố:

~~~text
W1 rev1: 100 (provisional)
W1 rev2: 120 (late event hợp lệ)
W1 rev3: 150 (correction hợp lệ)
~~~

Nếu rev3 sai do join, quay thẳng về rev1 có thể bỏ mất **late event hợp lệ của rev2**. Khi đích là *kết quả đúng cuối cùng*, rollback cần chọn revision đã xác nhận **và** kiểm tra tính đầy đủ về event-time/window policy.

### Trạng thái cửa sổ nào cần giữ?

- Group key và window ID với quy tắc biên `[start,end)`.
- Event-time và timezone business, không phải thời điểm rollback.
- Source offset vector, watermark/allowed lateness và finality state.
- Dedup state, current contributions và revision.
- Reference as-of/history snapshot; correction có ảnh hưởng tới group nào.
- Đã publish provisional/final hay adjusted revision.
- Quy tắc đọc: consumer muốn phiên bản historical hay phiên bản hiện hành?

Nếu bản cũ chỉ được coi là **safety fallback**, có thể tạm phục vụ nó với trạng thái `STALE_FALLBACK` và thông báo dữ liệu có thể thiếu cập nhật hợp lệ, thay vì gọi nó là bản final mới.

### Append-only changelog không thể rollback bằng pointer đơn thuần

Nếu downstream đã nhận:

~~~text
+100 for W1
+20 for W1
+30 for W1
~~~

Nó có thể đang giữ tổng 150. Việc website đổi pointer về W1 rev2=120 không tự gửi `-30` cho downstream. Cần một **retraction/upsert correction** theo version protocol, hoặc bắt consumer tự đồng bộ lại từ snapshot đã được chỉ định.

## 17. Incremental processing: giới hạn rollback của một materialized view

Một materialized view được cập nhật gia tăng có thể được mô tả:

~~~text
R1 = aggregate(E1..E100)
R2 = R1 + delta(E101..E110)
R3 = R2 + delta(E111..E120)
~~~

Nếu delta của E105 bị tính sai, R2 và R3 có thể cùng sai. Quay pointer về R1 phục vụ một trạng thái cũ nhưng **không sửa bản chất state dùng để tính R3**.

Có thể chọn:

- **Freeze serving tại R1:** ngắn hạn, minh bạch độ cũ.
- **Replay from safe checkpoint:** khôi phục state/offset và xử lý lại delta đúng theo version.
- **Rebuild snapshot:** tính lại từ input bất biến + rule đã sửa.
- **Apply inverse/retraction:** nếu có current-contribution ledger và phép toán hỗ trợ, thu hồi đóng góp sai rồi thêm đúng.

### Không phải phép aggregate nào cũng có phép trừ

- Sum/count có thể cập nhật bằng delta với event identity và idempotency.
- Average cần giữ `sum + count`, không trừ một “average cũ” đơn giản.
- Min/max khi record cực trị bị rút có thể phải tìm lại cực trị kế tiếp.
- Exact distinct cần state của các giá trị/đếm tham chiếu, không chỉ một số distinct.
- Median/top-K/session merge thường cần cấu trúc state hoặc recompute.
- Join 1–N cần kiểm soát cardinality; một correction có thể ảnh hưởng nhiều output rows.

**Chọn rollback granularity dựa trên đơn vị kết quả và khả năng xây dựng lại state.** Việc output có một con trỏ phiên bản không làm cho mọi phép incremental update có thể đảo ngược.

## 18. Concurrency: ngăn publisher cũ tự kích hoạt bản không an toàn

Một sự cố điển hình:

~~~text
09:00 Job A bắt đầu build R2
09:05 Operator thấy R2 lỗi, rollback R2 -> R1
09:06 Job A vẫn chạy/callback muộn và promote R2 lần nữa
~~~

Chỉ có CAS generation **chưa đủ nếu publisher có thể đọc lại generation mới và tự promote R2**. Cần **publication eligibility/quarantine/gate** theo incident:

1. Gắn R2 `REVOKED_FOR_SERVING` hoặc chặn rule/code version lỗi.
2. Đóng publish gate của luồng tự động liên quan, hoặc tăng fencing epoch.
3. Mọi publisher trước activation phải kiểm tra eligibility ở **cùng ranh giới quyết định**.
4. Approval có thời hạn và scope cụ thể; không cho dùng token cũ sau incident.
5. Khi R3 đã được xác nhận, mở gate bằng thao tác có audit.

### ABA và fencing

Version ID có thể quay lại R1, nhưng generation vẫn tăng. Worker mang `expectedGeneration=12` phải bị từ chối khi current đã lên g13, kể cả current có cùng target mà worker từng thấy. Nếu worker được cấp **publication epoch/lease**, commit còn phải kiểm tra epoch để chặn publisher cũ.

### Publication race với rollback

Nếu rollback A và publish R3 B cùng lúc, không có quy tắc “thao tác mới nhất theo wall clock luôn thắng” đáng tin cậy. Nên định nghĩa:

- Conflict detection qua CAS.
- Ai có thẩm quyền ưu tiên khi incident mở.
- Trạng thái gate/quarantine và quyền approve.
- Retry sau conflict là **quyết định nghiệp vụ mới**, không phải loop ghi cho tới khi thắng.

## 19. Scope rollback: toàn dataset, tenant, ngày hay window?

Rollback toàn bộ bảng `sales` về bản tháng trước có thể bỏ mất dữ liệu mới hợp lệ của các tenant không bị ảnh hưởng. Cần cân nhắc **đơn vị công bố**:

| Phạm vi rollback | Điển hình | Rủi ro |
|---|---|---|
| Toàn dataset | Report snapshot tổng thể | Dữ liệu hợp lệ mới bị ẩn cùng dữ liệu sai |
| Theo report date | Báo cáo doanh thu từng ngày | Join/correction liên ngày có thể phụ thuộc nhau |
| Theo tenant | Multi-tenant reporting | Scope identity/ACL, cross-tenant aggregate |
| Theo region | Materialized region totals | Tổng toàn quốc có thể trộn versions |
| Theo window | Streaming window output | Late event state và watermark |
| Theo partition/chunk | Batch partition độc lập | Một kết quả logic có thể phụ thuộc nhiều partitions |
| Theo result key | Upsert document/group | Cần contribution ledger và conditional revision |

Một **version vector** có thể mô tả:

~~~text
sales/current:
  tenant=T1, date=D -> snapshot R1
  tenant=T2, date=D -> snapshot R2
  tenant=T1, date=D+1 -> snapshot R4
~~~

Nhưng khi một API query **gộp nhiều tenant/ngày/region**, phải định nghĩa snapshot nhất quán cho toàn query, thay vì cộng bất kỳ các version độc lập. Có thể dùng một **release manifest cấp cao** chốt toàn bộ vector và một pointer tới manifest đó.

### Phân rã scope theo business invariant

Nếu rule tính giá chiết khấu theo **tổng doanh thu toàn công ty**, kết quả tenant T1 có thể phụ thuộc T2; rollback chỉ T1 có thể tạo vi phạm invariant. Nếu mỗi tenant được xử lý hoàn toàn độc lập, rollback theo tenant có thể giảm phạm vi ảnh hưởng. Phải **chứng minh dependency graph**, không chọn granularity chỉ dựa trên bố cục file.

## 20. Downstream consumer đã nhìn thấy bản sai thì sao?

Giả sử:

~~~text
R2 đã được:
  - dashboard hiển thị 5 phút
  - API client tải về CSV
  - data warehouse ingest và tạo báo cáo phụ
  - một hệ thống gửi thông báo tới khách hàng

Operator rollback current -> R1
~~~

Pointer đổi **không thu hồi** những kết quả đã lan truyền. Cần một hợp đồng để downstream biết version bị thu hồi:

- **Versioned API/event:** truyền `datasetId, snapshotId, publicationGeneration`.
- **Publication/revocation event:** thông báo `R2 revoked` và `R1 reactivated` theo thứ tự đáng tin.
- **Idempotent consumer:** consumer có stable snapshot/version keys, không trộn dữ liệu khi re-ingest.
- **Resync endpoint:** downstream có thể tải lại snapshot target và đối soát count/checksum.
- **Acknowledgement/observability:** biết bên nào đã nhận bản điều chỉnh hoặc chưa.
- **Audit exports:** các CSV/PDF đã phát hành có thể cần thông báo corrected report, không được nói chúng tự biến mất.

### At-least-once notifications

Một publication event có thể được gửi lại hoặc đến muộn. Dùng `generation`/`eventId` để consumer bỏ qua event trùng và phát hiện event cũ. Khi cần ordering mạnh, dùng event log/transactional outbox và quy tắc xử lý không cho một notification cũ ghi lùi current state.

### Không đồng nhất API rollback và nghiệp vụ correction

Một hệ thống thanh toán đã chấp nhận số tiền theo R2 không thể “đổi pointer” để hoàn tiền. Cần compensation hoặc giao dịch điều chỉnh theo chính sách riêng. Tác động ngoài có thể là không thể đảo ngược hoặc chỉ đảo được bằng một event nghiệp vụ mới.

## 21. Cache, CDN và dữ liệu đã được pin

Rollback alias trong storage có thể rất nhanh nhưng cache vẫn trả R2:

~~~text
Backend pointer -> R1/g13
CDN /reports/current cache -> R2/g12 (TTL 10 phút)
Client local cache -> R2 (chưa refresh)
~~~

Thiết kế nên phân biệt:

- **Mutable current pointer:** TTL ngắn, conditional refresh hoặc invalidation đáng tin.
- **Immutable version content:** có thể cache lâu theo `snapshotId/digest` vì không sửa.
- **Reader/session pin:** request đang sử dụng R2 có thể hoàn tất mà không trộn R1.
- **Emergency revocation:** nếu bản cũ nguy hiểm/bị rò rỉ, cần gate/deny ở read path chứ không chỉ đợi TTL.
- **Browser/mobile offline:** không thể buộc mọi client đã tải R2 lập tức quên nó; cần version metadata và notification/refresh policy.

### Chứng cứ sau switch

Kiểm tra nhiều tầng: pointer store, API response header, CDN edge, regional replicas, sampled client versions, dashboard refresh và downstream acknowledgement. Một probe gọi thẳng DB thấy R1 **không đủ** để tuyên bố mọi người dùng đã thấy rollback.

## 22. Giới hạn: rollback không thể đảo những side effects đã phát sinh

Một batch báo cáo có thể đồng thời kích hoạt:

~~~text
Report published R2
  -> send invoices
  -> compute loyalty points
  -> notify partner API
  -> trigger an external transfer
~~~

Nếu R2 sai, chuyển report pointer về R1 **không** làm các lệnh trên tự hoàn tác. Cần tách:

| Hành động | Cách ứng xử khi rollback |
|---|---|
| Read-only dashboard/query | Chuyển reader sang verified snapshot |
| Idempotent upsert view | Upsert/revision hoặc rebuild theo version |
| Append-only event | Phát correction/retraction được version hóa |
| Email/webhook đã gửi | Gửi thông báo sửa nếu cần, không thể thu hồi bytes đã nhận |
| Invoice/financial action | Đối soát và compensation theo quy định nghiệp vụ |
| External API có idempotency key | Kiểm tra phạm vi, thời hạn và receipt trước khi gọi lại |

### Tách hai đường công bố

Một thiết kế có thể có:

1. **Publish analytical snapshot** có thể rollback bằng pointer.
2. **Execute business side effects** có approval, outbox, idempotency key và compensation policy riêng.

Nếu side effects phụ thuộc report, cần bản ghi rõ `triggeredBySnapshotId` để sau sự cố có thể xác định các tác động cần correction. Không chạy lại job xuất report với tất cả external operations được bật chỉ để tạo một CSV đúng.


## 23. Schema evolution và khả năng phục vụ một bản kết quả cũ

Rollback R2→R1 có thể **làm dữ liệu quay về schema cũ**:

~~~text
R1 schema:
  region: string
  revenue: decimal(18,2)

R2 schema:
  region: string
  revenue: decimal(18,2)
  currency: string   (new required field for API v2)
~~~

Nếu API hiện tại đã bắt buộc `currency` trong mọi response, R1 chưa có trường này. Reader có thể parse fail hoặc âm thầm gán default sai.

### Các hướng thiết kế

| Hướng | Điều kiện |
|---|---|
| **Schema backward compatibility** | Reader mới có thể đọc R1 bằng một adapter đã xác minh |
| **Canonical serving schema** | Mỗi snapshot được chuyển thành schema ổn định với version converter |
| **Multi-version readers** | API hỗ trợ cả v1/v2, version trả trong response |
| **Rollback API + snapshot cùng nhau** | Có release bundle và atomic/controlled cutover phù hợp |
| **Không rollback trực tiếp** | Phải tính lại bản tương thích hoặc sử dụng safe-mode nếu R1 không đáp ứng |

Không giả định schema v2 luôn đọc được v1. Cần test nullable/default, renamed fields, decimal units, enum, timezone, số học và composite key.

### Compatibility matrix

~~~text
                   Consumer C1  Consumer C2  Consumer C3
Snapshot R1            PASS         PASS         FAIL
Snapshot R2            PASS         PASS         PASS
Snapshot R3            PASS         PASS         PASS

Rollback R2 -> R1 chỉ phù hợp nếu:
  - C3 được rollback/adapter tương thích, hoặc
  - C3 không thuộc phạm vi phục vụ, hoặc
  - có một phương án target khác.
~~~

**Đã xác nhận theo schema của ngày công bố** không tự chứng minh **còn tương thích với consumer hiện tại**. Vì vậy kiểm tra khả năng rollback cần là một phần của deployment/contract test, không chỉ dùng khi có incident.

## 24. Retention, quyền truy cập và tính bất biến dài hạn

Nếu xóa R1 ngay sau khi R2 được công bố, đến lúc xảy ra lỗi sẽ không còn version để rollback. Ngược lại, giữ mọi output vĩnh viễn không phải luôn hợp lệ hoặc hiệu quả.

Cần một chính sách giữ bản dựa trên:

- **Rollback window:** cần quay lại bao nhiêu ngày/phiên bản?
- **Audit/reporting obligations:** có cần giải thích dữ liệu đã phục vụ ở thời điểm nào?
- **Storage quota:** mỗi snapshot bao nhiêu bytes, có dedup/compression?
- **Current readers:** có request/session/job downstream còn pin version cũ?
- **Legal retention/delete:** có dữ liệu cá nhân bắt buộc xóa hoặc không được phục vụ lại?
- **Encryption and key availability:** giữ object nhưng mất key giải mã vẫn không rollback được.
- **Schema/code adapters:** có còn converter cần để phục vụ bản cũ?
- **Reference/input manifests:** giữ phiên bản output nhưng xóa provenance sẽ làm audit/recompute khó.

### GC và rollback eligibility

Một lifecycle có thể:

~~~text
R1 SEALED, ACTIVE
   -> R2 ACTIVE / R1 ROLLBACK_CANDIDATE
   -> after rollback window: R1 RETENTION_ELIGIBLE
   -> no reader leases, no audit hold, no legal hold
   -> artifact deletion approved
   -> R1 unavailable for future rollback
~~~

Không chỉ dựa vào `current != R1` rồi xóa R1. Trước xóa cần đảm bảo **không còn pointer/versioned client hợp lệ** tham chiếu R1 và không có yêu cầu giữ lại.

### Đã xóa hợp lệ thì không được tuyên bố rollback khả thi

Nếu snapshot cũ đã bị xóa vì nghĩa vụ bảo mật/quyền riêng tư, không được sao chép trái phép để “giữ đường lùi”. Cơ chế nên trả `ROLLBACK_TARGET_UNAVAILABLE` cùng lý do phù hợp, và chuyển sang recompute theo dữ liệu còn được phép hoặc safe-mode được duyệt.

### Ký và bảo vệ provenance

Digest giúp kiểm tra content không bị thay đổi khi còn bản gốc; nó không tự chứng minh ai đã tạo hoặc phê duyệt. Nếu có yêu cầu chống sửa trái phép, bảo vệ verification receipts và publication journal bằng quyền ghi chặt, append-only history hoặc chữ ký số theo chính sách.

**Không lưu secrets, token hay raw PII trong public manifest/API headers.** Metadata cũng có thể nhạy cảm, cần phân quyền và phân loại.

## 25. Crash matrix: điều gì có thể lỗi tại ranh giới publication?

| Điểm lỗi | Hậu quả nếu thiết kế sai | Kiểm soát |
|---|---|---|
| Upload R2 mới có 7/10 files | Reader đọc output thiếu | Stage→seal→verify→activate |
| Manifest có tên nhưng content bị overwrite | Rollback ra bytes khác | Immutable object versions + digest |
| Verify fail nhưng pointer vẫn chuyển | Công bố dữ liệu chưa đáng tin | Activation gate và receipt bắt buộc |
| Hai publisher cạnh tranh | Lost update | CAS expected generation, conflict response |
| Rollback và auto-publisher chạy đồng thời | R2 xuất hiện lại | Quarantine/gate/fencing |
| Pointer update thành công, audit mất | Không giải thích được lịch sử | Transaction/outbox/reconciliation |
| Audit ghi thành công, pointer update fail | Audit nói rollback giả | Cùng transaction hoặc phân biệt `REQUESTED`/`COMMITTED` |
| Switch R2→R1 nhưng cache giữ R2 | Một số client vẫn thấy bản sai | Invalidation/version response/fail-closed |
| Replica chưa có R1 | Region trả lỗi sau rollback | Preflight object replication/availability |
| Reader đọc pointer hai lần | Response trộn R1 và R2 | Pin snapshot per request |
| Xóa R1 trong lúc request đang đọc | Lỗi 404/partial output | Grace period/reader leases |
| R1 schema không tương thích | Reader crash hoặc hiểu sai | Contract test/adapter/version bundle |
| R1 quá cũ | Kết quả hợp lệ nhưng vi phạm freshness SLA | Staleness policy và cảnh báo |
| Rollback data nhưng stream vẫn chạy code lỗi | Job tiếp tục tạo version sai | Pause publisher/restore state/fix-forward |
| Source checkpoint bị reset không kiểm soát | Replay trùng hoặc mất sự kiện | Tách publication rollback khỏi replay |
| R2 đã phát event downstream | Downstream vẫn giữ bản sai | Revocation/correction event, resync |
| External side effects đã xảy ra | Giao dịch/email không thể đảo bằng pointer | Compensation/idempotency workflow |
| Storage retention hết | Không còn target | Archive/rollback budget hoặc báo unavailable |
| Operator dùng approval cũ | Rollback sai scope | Generation+approval TTL+RBAC |
| Manifest/current version bị chỉnh tay | Không còn audit và provenance | Immutable ACL, conditional writes, alerts |

### Đặt trạng thái đúng khi thất bại

Một phép rollback có thể là:

~~~text
REQUESTED
  -> PREFLIGHT_PASSED
  -> SWITCH_COMMITTED
  -> READERS_VERIFIED
  -> DOWNSTREAM_NOTIFIED
  -> CLOSED

hoặc:
  -> BLOCKED_TARGET_INVALID
  -> CONFLICT_REEVALUATE
  -> SWITCH_FAILED
  -> PARTIALLY_PROPAGATED
  -> VERIFICATION_FAILED
~~~

Không gọi rollback `SUCCESS` chỉ vì command trả HTTP 200 nếu pointer không đổi hoặc reader vẫn phục vụ R2. Định nghĩa **thời điểm hoàn thành** theo các điều kiện yêu cầu, tách switch-committed và propagation-verified.

## 26. Quan sát vận hành và SLO rollback

Một số metric theo dataset/scope, hạn chế cardinality:

| Metric | Câu hỏi |
|---|---|
| `published_generation` | Generation đang phục vụ là bao nhiêu? |
| `published_snapshot_age_seconds` | Kết quả đang được phục vụ cũ bao lâu? |
| `published_snapshot_validation_age_seconds` | Đã bao lâu từ lần xác nhận gần nhất? |
| `publication_activation_total{outcome}` | Activate thành công, conflict, invalid? |
| `publication_rollback_total{outcome}` | Có bao nhiêu rollback và kết cục? |
| `publication_candidate_valid_total` | Có bao nhiêu target còn eligible? |
| `publication_pointer_conflicts_total` | Có race/lost-update được phát hiện? |
| `publication_manifest_integrity_failures_total` | Snapshot thiếu hoặc checksum sai? |
| `publication_audit_reconciliation_failures_total` | Pointer và audit có lệch? |
| `publication_reader_version_mismatch_total` | Request đọc trộn version? |
| `publication_reader_snapshot_missing_total` | Reader gặp 404/không đọc được target? |
| `publication_cache_stale_reads_total` | Cache vẫn trả version bị revoke? |
| `publication_replica_lag_seconds` | Vùng nào còn chậm cập nhật? |
| `publication_rollback_preflight_seconds` | Mất bao lâu xác minh target? |
| `publication_rollback_switch_seconds` | Thời gian switch con trỏ? |
| `publication_rollback_propagation_seconds` | Bao lâu reader chuyển sang bản an toàn? |
| `publication_downstream_ack_backlog` | Còn downstream chưa nhận correction? |
| `publication_retained_verified_versions` | Còn bao nhiêu bản để rollback? |
| `publication_retention_deadline_seconds` | Bản được cần cho rollback có sắp hết hạn? |
| `publication_schema_compatibility_failures_total` | Rollback target không dùng được với reader? |
| `publication_business_reconciliation_mismatches_total` | Tổng/group/count sau rollback có sai? |

Không đưa eventId, customerId hoặc snapshot ID có cardinality không giới hạn vào metric labels. Snapshot ID có thể hiện trong audit/event/log đủ quyền, còn metric tổng hợp theo logical dataset/class/stage.

### SLO mẫu cần tùy chỉnh theo hệ thống

- **RTO serving rollback:** từ lúc quyết định có hiệu lực tới khi một tỷ lệ người đọc xác định sử dụng target an toàn.
- **Integrity:** không request nào trộn data từ hai snapshot trong một representation bắt buộc nhất quán.
- **Availability:** reader không gặp missing object/chunk sau activation.
- **Auditability:** mọi activation được ghi với generation, actor, reason và receipt.
- **Reversibility horizon:** luôn giữ ít nhất một target được xác nhận và tương thích trong khoảng retention đã cam kết.
- **Downstream propagation:** các consumer bắt buộc nhận revision/correction trong hạn mức đã định.

**Không đặt SLO như con số thực tế của dự án khi chưa đo**; có thể bắt đầu bằng mục tiêu thử nghiệm, rồi xác định SLO từ tải, cache, đa vùng và yêu cầu nghiệp vụ.

## 27. Ma trận kiểm thử publication rollback

| Ca thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Công bố R1 lần đầu | Target verified, current NONE/g0 | R1/g1 ACTIVE |
| Công bố R2 | R2 đầy đủ và verified | R2/g2 ACTIVE |
| Rollback về R1 | Current R2/g2, R1 eligible | R1/g3 ACTIVE, R2 vẫn tồn tại |
| Yêu cầu cũ | Expected generation g2 sau g3 | Conflict, không ghi đè |
| Target không tồn tại | Snapshot R9 | Bị từ chối |
| Target chưa seal | R3 thiếu một chunk | Không activate |
| Receipt giả/chưa PASS | R4 có marker verified không đáng tin | Bị gate từ chối |
| Checksum sai | Một file R1 thay bytes | Không rollback vào R1 |
| Snapshot revoked | R1 bị phát hiện có bug | Bị từ chối dù từng verified |
| Bị xóa do retention | R1 không còn storage object | Rollback unavailable |
| Schema khác | R1 thiếu field required của reader | Preflight fail hoặc adapter đã test |
| Vi phạm freshness | R1 quá cũ cho SLA | Reject/cảnh báo safe fallback theo policy |
| Hai publisher đồng thời | A và B cùng expected g2 | Chỉ một activation thắng |
| ABA | R1/g1→R2/g2→R1/g3 | Request expected g1 không hợp lệ |
| Crash trước CAS | R2 staged nhưng chưa switch | Current vẫn R1 |
| Crash sau CAS | Pointer đổi, process chết | Durable journal vẫn đúng |
| Audit failure | Pointer đã commit nhưng notification lỗi | Outbox/reconciliation xử lý |
| Read giữa switch | Q bắt đầu đọc trước rollback | Q dùng snapshot đã pin, không trộn |
| Cache CDN cũ | Edge còn R2 sau rollback | Có policy purge/revoke và metric |
| Multi-region lag | Vùng B chưa nhận R1 | Preflight/propagation hoặc fail-closed |
| Reader đang pin R2 | GC dự kiến xóa R2 | Grace/lease giữ tới khi an toàn |
| Hot correction | Stream muốn lại promote R2 sau revoke | Gate/fencing chặn |
| Checkpoint không đổi | Chỉ rollback phục vụ report | Source offsets giữ nguyên |
| Checkpoint cần restore | Recompute R3 sau bug state | Replay idempotent với state đúng |
| Late event hợp lệ | R2 chứa cập nhật window | R1 fallback có nhãn staleness và correction plan |
| Grouped aggregate | Source chunks có missing partition | Validation không chấp nhận R2 incomplete |
| Join nhân bản ghi | Reference valid times overlap | Reconciliation detect/rollback R1 |
| Cross-tenant isolation | R1 của tenant A, reader tenant B | Chặn scope trái quyền |
| Partial rollback | Chỉ đổi SG sang R1 | Không trộn global result nếu contract không hỗ trợ |
| Report export | CSV R2 đã tải | Không tuyên bố đã thu hồi, có correction flow |
| Downstream changelog | Consumer đã áp +30 của R2 | Phát retraction/upsert hoặc resync |
| External payment | R2 từng kích hoạt thanh toán | Không tự phát lại/undo bằng pointer |
| Concurrent sessions | Các reader thấy g2 hoặc g3 | Mỗi request nhất quán và có version |
| Empty snapshot hợp lệ | R1 là báo cáo rỗng đã xác nhận | Không nhầm rỗng với thiếu dữ liệu |
| Zero valid rollback candidates | R1 cũng bị revoke | Không giả rollback thành công |
| Valid target restored | R1/g3 served | Totals và schema khớp receipt |
| Java demo | R1→R2→R1 | Generations 1,2,3; stale rejected |

### Property/invariant tests

~~~text
For every committed activation A:
    A.generation = previous.generation + 1
    A.targetSnapshot is immutable and eligible
    A.targetSnapshot verification receipt is valid
    pointer and audit have the same committed decision

For every API response Q:
    all rows/chunks in Q belong to Q.snapshotId
    Q.snapshotId was retained for the duration of Q

For every logical report:
    count/aggregate of selected snapshot
        = validated snapshot result under pinned contract
~~~

Test under concurrent writers, random process crashes, delayed cache refresh, object deletion and dependency failure. Chỉ kiểm tra một lệnh đổi pointer trong môi trường rỗng **không đủ** để chứng minh hệ production rollback an toàn.

## 28. Runbook thực hiện rollback trong sự cố

### Giai đoạn A — Phát hiện và cô lập

1. Xác nhận các phép đối soát/alert cho thấy version hiện tại có vấn đề; thu thập evidence.
2. Xác định **logical dataset, scope, current snapshot và generation**.
3. Chặn auto-publisher/code path có thể tiếp tục công bố phiên bản sai; ghi incident/publish gate.
4. Giữ artifact/version nghi ngờ và audit; không xóa để “sửa nhanh”.
5. Lập danh sách consumer, exports, caches và side effects có thể đã nhận dữ liệu sai.

### Giai đoạn B — Chọn target được xác nhận

6. Liệt kê rollback candidates còn được phép phục vụ.
7. Chọn target theo verification receipt, source completeness, checksum, schema, quyền, freshness và retention.
8. Kiểm tra target trên staging/read-only endpoint, so group totals và schema contract.
9. Xác minh artifact đã sẵn ở tất cả vùng phục vụ cần thiết.
10. Lấy approval/incident ID nếu chính sách yêu cầu; ghi expected generation.

### Giai đoạn C — Chuyển công bố

11. Conditional switch pointer/alias trong một giao thức atomic có audit.
12. Nếu conflict, **dừng và đánh giá lại**, không blind retry.
13. Kiểm tra pointer/generation mới và audit commit.
14. Probe API/dashboard/cache/replica với version metadata, kiểm tra không mixed-version.
15. Khi cần, invalidate cache hoặc fail-closed endpoints chưa theo kịp.
16. Theo dõi read errors, staleness, rollback propagation và downstream acknowledgements.

### Giai đoạn D — Đối soát và fix-forward

17. Công bố phạm vi đã rollback và **thời kỳ dữ liệu nào có thể cũ**.
18. Thông báo/correction cho downstream đã tiêu thụ bản bị thu hồi.
19. Đánh giá compensation cho external side effects tách biệt khỏi pointer rollback.
20. Sửa root cause ở logic, reference, checkpoint/state hoặc data source.
21. Tạo version mới R3 ở staging, chốt source/rule/ref version, chạy validation đầy đủ.
22. Mở publish gate có kiểm soát rồi công bố R3 theo expected generation.
23. Lưu incident timeline, before/after manifests, approval, hashes và result reconciliation.
24. Chỉ kết luận đóng incident khi đạt serving/correctness/consumer acceptance criteria.

Một kết quả có thể là **POINTER_SWITCHED_BUT_PROPAGATION_PENDING** hoặc **BLOCKED_NO_ELIGIBLE_TARGET**. Báo trung thực trạng thái quan trọng hơn một chữ “rollback success” khi vẫn còn người dùng nhận bản sai.

## 29. Những sai lầm thường gặp

1. **Ghi đè kết quả cũ bằng kết quả mới:** không còn bản ổn định để quay lại.
2. **Đổi pointer trước khi seal đủ files:** reader nhìn output thiếu.
3. **Coi `VERIFIED` là bảo đảm vĩnh viễn:** bộ kiểm tra cũ có thể bỏ sót lỗi.
4. **Chọn bản cũ nhưng không kiểm tra staleness/schema:** có thể thay một lỗi bằng lỗi khác.
5. **Coi deployment rollback là data rollback:** code cũ không xóa kết quả đã ghi sai.
6. **Reset source offset khi chỉ cần rollback report:** dễ tạo replay trùng và state lệch.
7. **Không lưu source/rule/reference version:** khó giải thích R1 khác R2.
8. **Chỉ đổi version ID mà không có generation:** gặp ABA/lost update.
9. **Blind retry khi CAS conflict:** có thể overwrite quyết định xử lý incident khác.
10. **Để auto-publisher tiếp tục promote bản lỗi:** rollback không bền.
11. **Ghi audit sau pointer không có recovery:** crash làm mất history.
12. **Cho reader lấy current pointer nhiều lần:** response trộn version.
13. **Không giữ artifact cho reader đã pin:** request đang chạy bị mất file.
14. **Dựa vào atomic directory rename chưa được storage bảo đảm:** cutover có thể không atomic.
15. **Đổi alias ở DB rồi giả mọi CDN/region đã cập nhật:** dữ liệu cũ vẫn hiện.
16. **Giữ R1 nhưng xóa decryption key/adapter:** không thể phục vụ lại.
17. **Xóa snapshot ngay khi INACTIVE:** không còn rollback window.
18. **Giữ mọi dữ liệu mãi để rollback:** có thể vi phạm quyền và retention.
19. **Tạo partial rollback SG trong aggregate có ràng buộc toàn cục:** trộn logic khác version.
20. **Không kiểm tra temporal join/window khi chọn bản cũ:** dữ liệu có thể thiếu late events hợp lệ.
21. **Coi pointer rollback là rollback changelog đã gửi:** downstream không tự retract.
22. **Không thông báo exports/consumers:** bên ngoài tiếp tục dùng R2.
23. **Quay lại snapshot cũ nhưng stream state đang tiếp tục sai:** version mới lại bị lỗi.
24. **Bỏ qua idempotency khi recompute R3:** dễ tính đôi event.
25. **Coi mọi side effect đều reversible:** email/giao dịch đã xảy ra không biến mất.
26. **Chỉ đo thời gian pointer CAS:** bỏ qua cache/reader propagation và RTO thực.
27. **Không có fallback khi mọi candidate bị revoke:** hệ thống vẫn quảng cáo rollback.
28. **Không đối soát count/sums sau rollback:** pointer đúng nhưng bản dữ liệu có thể thiếu.
29. **Nhầm `versionId` với thời điểm business data mới nhất:** version cũ có thể mang snapshot nguồn khác.
30. **Gọi hoàn tất khi chỉ switch pointer:** còn consumer, cache và audit cần được xác minh.

## 30. Checklist thiết kế khả năng quay lại kết quả đã xác nhận

- [ ] Đã định nghĩa chính xác **logical dataset, scope và contract công bố**.
- [ ] Output được ghi theo **immutable snapshot/version ID**, không overwrite bản đã seal.
- [ ] Có output manifest đủ files/chunks, checksums, schema, source/rule/reference versions.
- [ ] Có verification receipt đáng tin, nêu validation policy và kết quả đối soát.
- [ ] Có tiêu chí **eligible for serving** và cơ chế revoke một bản từng verified.
- [ ] Có pointer/alias `current` tách biệt khỏi artifact, kèm generation.
- [ ] Pointer activation/rollback dùng CAS, conditional write hoặc transaction có hiệu lực.
- [ ] Mọi activation có audit bền vững, approval/incident/scope và before/after metadata.
- [ ] Có publish gate/fencing để publisher cũ không tự promote version lỗi sau rollback.
- [ ] Có preflight xác minh target còn nguyên vẹn, đọc được, đúng quyền và freshness.
- [ ] Có kiểm thử schema/consumer compatibility cho **rollback candidates** chứ không chỉ bản mới.
- [ ] Reader pin một snapshot cho mỗi request/transaction, không trộn versions.
- [ ] Cache/CDN/replica có chính sách invalidation, version metadata và propagation checks.
- [ ] Retention giữ target đủ lâu, không GC khi còn reader lease hoặc audit hold.
- [ ] Với batch, chỉ seal khi mọi chunk/partial/side outputs bắt buộc đã commit.
- [ ] Với streaming, tách publication pointer khỏi source checkpoint và keyed/window state.
- [ ] Với windows, có policy late event, provisional/final/revision và staleness fallback.
- [ ] Với incremental aggregates, có contribution state/retraction hoặc recompute khi cần.
- [ ] Rollback scope phù hợp dependency graph giữa tenant, region, window và report.
- [ ] Downstream nhận publication/revocation events có generation và cơ chế resync.
- [ ] Không coi pointer switch là undo external emails, payments hay append-only changelogs.
- [ ] Có workflow compensation/correction riêng cho side effects đã xảy ra.
- [ ] Có kiểm thử concurrent writers, ABA, crash, missing file, stale cache và schema mismatch.
- [ ] Có metric rollback outcome, reader version, audit consistency, retained candidates và propagation.
- [ ] Có runbook chọn target, chuyển, verify, notify downstream và fix-forward version mới.
- [ ] Không tuyên bố rollback hoàn tất khi còn target invalid, pointer conflict hoặc consumer chưa cập nhật theo SLA.

**Ghi nhớ:** Khả năng **quay lại phiên bản kết quả đã được xác nhận** phải được thiết kế tại **ranh giới công bố**, bằng **snapshot bất biến có provenance và kiểm chứng**, **con trỏ đang phục vụ có generation và thao tác atomic/conditional**, cùng **reader pinning, retention, audit, quyền truy cập và kế hoạch downstream correction**. Trong **DATA_PROCESSING**, rollback nhanh chỉ là phần phục hồi khả năng phục vụ; để thực sự khôi phục độ tin cậy, phải kiểm tra **tính đúng của source/rule/state, các cửa sổ và phép tổng hợp, checkpoint, những dữ liệu đã phát tán và các tác động nghiệp vụ** trước khi kết luận sự cố đã được giải quyết.
