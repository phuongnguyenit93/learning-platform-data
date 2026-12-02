# Ghi nhận phiên bản nguồn, lược đồ, cấu hình và quy tắc xử lý

> **Chương:** Chất lượng và truy vết  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **định danh nguồn**, **phiên bản/snapshot nguồn**, **phiên bản lược đồ**, **bản chụp cấu hình**, **phiên bản quy tắc nghiệp vụ**, **phiên bản mã triển khai**, **phiên bản dữ liệu tham chiếu** và **phiên bản đầu ra**.
2. Giải thích tại sao `filePath`, thời điểm chạy hoặc `git branch` không đủ để khẳng định một báo cáo có thể tái hiện; cần ràng buộc với nội dung bất biến, artifact và các dependency.
3. Thiết kế `RunManifest` có fingerprint/checksum, source ranges, schema/rule/config versions, input/output counts, `SUM/COUNT` theo nhóm, trạng thái xuất bản và liên kết lineage.
4. Xây dựng biểu diễn canonical, SHA-256 và checksum theo **byte**, chỉ rõ điều gì thực sự được hash (raw input, bản ghi đã chuẩn hóa, artifact hay output).
5. Phân biệt thay đổi lược đồ *backward/forward compatible*, thay đổi cấu hình vận hành và thay đổi quy tắc làm biến đổi ý nghĩa kết quả.
6. Viết ví dụ Java 17 dùng `BigDecimal`, `Instant`, `TreeMap` và Stream API để tính partial aggregate theo chunk, tạo manifest, đối chiếu nguồn–đích với oracle vòng lặp độc lập, kiểm tra fingerprint ổn định khi đổi thứ tự input đã mang ordinal.
7. Thiết kế lineage cho pipeline `read → validate → normalize → filter → dedup → join/enrich → groupBy → publish`, bao gồm thay đổi CDC/revision, bản ghi bị từ chối và dữ liệu tham chiếu temporal.
8. Nêu yêu cầu về checkpoint, replay, late events, distributed partition ownership, retry, atomic publication, phân quyền và bí mật cấu hình mà Java Collections/Stream API **không tự cung cấp**.
9. Lập ma trận kiểm thử reproducibility, completeness, compatibility, integrity, conflict và recovery cho batch/streaming/phân tán.

## 2. Vì sao đúng code nhưng khác phiên bản vẫn cho kết quả khác?

Giả sử cùng một job tính doanh thu từ bảng Payment của ngày 29/11/2026:

```text
Lần A, chạy lúc 10:00:
  payments-2026-11-29.csv
  schema payment-v1
  config prod.yml
  rule revenue-paid-v1
  reference customers-current
  output revenue.csv = 185.50

Lần B, chạy lúc 15:00:
  cùng đường dẫn payments-2026-11-29.csv
  schema payment-v2
  cùng tên config prod.yml (nhưng giá trị đã đổi)
  rule revenue-paid-v2
  reference customers-current (đã cập nhật)
  output revenue.csv = 205.50
```

Nếu chỉ lưu `jobName` và `runAt`, không thể biết số tiền khác vì **dữ liệu nguồn thay đổi**, **parser/schema khác**, **rule tính toán đổi** hay **reference data được cập nhật**. Hai lần cùng `git commit` vẫn có thể khác output nếu cấu hình và tham chiếu khác nhau.

**Tính tái hiện (reproducibility)** đòi hỏi có thể xác định đủ mọi **đầu vào có ảnh hưởng đến kết quả** tại một thời điểm cụ thể, không chỉ nhớ tên file.

```mermaid
flowchart TD
    S["Source snapshot + source content fingerprint"] --> R["Processing run"]
    H["Schema ID + fingerprint + parser version"] --> R
    C["Effective configuration snapshot + digest"] --> R
    B["Business rule version + artifact digest"] --> R
    D["Code/dependency/container build"] --> R
    X["Reference data snapshot / as-of"] --> R
    R --> O["Canonical output + checksum"]
    R --> M["Run manifest / lineage edges"]
    O --> M
    M --> P["Published report version"]
```

**Version là danh tính bất biến của một trạng thái được định nghĩa**, không phải đơn thuần một nhãn đặt cho tiện. Nhãn `latest` hoặc `prod` là **con trỏ có thể đổi**, không phải bản chụp dùng làm căn cứ đối soát.

## 3. Sáu trục phiên bản cần ghi nhận riêng

| Trục | Ví dụ metadata | Câu hỏi nó giải đáp | Điều không nên dùng thay thế |
|---|---|---|---|
| **Nguồn** | `sourceId`, `snapshotId`, object generation, byte checksum, offset range | Đã đọc chính xác những byte/event nào? | File path hoặc mốc thời gian duy nhất |
| **Lược đồ** | `schemaId`, fingerprint, parser/codec version | Đã hiểu field/kiểu/null/default theo quy tắc nào? | Chỉ số cột trong CSV |
| **Cấu hình** | `configVersion`, effective non-secret config digest | Batch size, timezone, flags và giới hạn khi chạy là gì? | Tên file `prod.yml` |
| **Quy tắc** | `ruleId`/`ruleVersion`, bản mô tả chuẩn, rule artifact hash | Payment nào được tính và aggregate thế nào? | Ghi `"current rules"` |
| **Triển khai** | Git commit toàn vẹn, build/artifact SHA-256, dependency lock, runtime | Mã máy và thư viện nào thực thi rule? | Tên branch hoặc version ứng dụng chung chung |
| **Tham chiếu** | Dimension snapshot, FX table version, as-of timestamp | Join/enrich dùng trạng thái dữ liệu ngoài nào? | Truy vấn bảng `customers_current` lúc replay |

Ngoài sáu trục này còn có:

- **Run/attempt identity**: `jobId`, `runId`, `attemptId`, `partitionId` để phân biệt những lượt thực thi.
- **Output identity**: `reportVersion`, output content checksum, manifest generation và publication pointer.
- **Event business identity**: `eventId`, `paymentId`, `revision`; khác với ID nguồn/chunk/task.
- **Validation/quality policy version**: có thể nằm trong rule/config, nhưng phải giải thích rõ nếu nó thay đổi tập dữ liệu chấp nhận.

Không gộp mọi phiên bản vào một chuỗi `"version=1"` mơ hồ: version của thứ gì, trong phạm vi nào, bất biến bằng cơ chế nào?

## 4. Phiên bản nguồn: địa chỉ không đủ để tái hiện

### File/object trong batch

Một nguồn có thể là:

```text
sourceId        = payments-daily
logicalDate     = 2026-11-29
uri             = s3://data/payments/2026-11-29.csv
objectVersionId = 3Lg... (giá trị do object store cung cấp)
byteSize        = 24382940
rawSha256       = <SHA-256 thực sự tính trên đúng bytes nguồn>
schemaId        = payment-v1
```

Các giá trị trên chỉ là **ví dụ hình dạng manifest**, không khẳng định object/version cụ thể tồn tại.

- **URI** định vị object, có thể bị ghi đè.
- **Object version/generation** giúp truy đúng phiên bản khi storage hỗ trợ và chưa bị dọn.
- **Raw SHA-256** kiểm chứng byte đúng với version đã chọn.
- **Size** giúp phát hiện thiếu/truncated data nhanh nhưng không đủ chứng minh toàn vẹn.
- **ETag** có semantics riêng theo hệ lưu trữ, *không mặc định* là MD5/SHA của nội dung.
- **Last-modified timestamp** không phải khóa bất biến hay checksum.

Nếu nguồn là SQL, cần định nghĩa snapshot transaction/LSN/binlog position, isolation và vùng dữ liệu đã đọc; cùng câu query không đảm bảo cùng tập kết quả khi bảng thay đổi.

### Kafka/CDC/streaming source

Với topic hoặc changelog, metadata thường cần:

```text
clusterId/topicId
topicName/partition
startOffsetInclusive/endOffsetExclusive
schemaId per record or event
eventId / revision / eventTime
retention / source incarnation / log generation
checkpoint or snapshot epoch
```

Offset phải được gắn với **đúng cluster/topic/partition và trạng thái nguồn**; `offset=100` không tự xác định một event trên mọi hệ. Nếu log đã bị retention/xóa hoặc topic được tạo lại, lưu offset đơn lẻ không đủ để replay.

### Raw hash và normalized-content hash khác nhau

Giả sử hai CSV có newline LF và CRLF, hoặc thứ tự cột khác nhưng semantic data giống nhau:

- `rawSha256` của **byte file gốc** có thể khác.
- `canonicalRecordSha256` sau parse/normalize/sort theo quy tắc có thể giống.

Cả hai hữu ích nhưng trả lời **hai câu hỏi khác nhau**. Không gọi checksum của các record đã chuẩn hóa là “hash của file nguồn gốc” nếu không tính từ bytes thực của file.

## 5. Phiên bản lược đồ: kiểu dữ liệu và ý nghĩa parse

Một `schemaVersion` cần chỉ rõ *schema nào* đã dùng để diễn giải raw input. Ví dụ:

```text
payment-v1:
  eventId: string, required
  customerId: string, required
  status: enum(PAID, PENDING)
  amountUsd: decimal(scale=2), nonnegative
  eventTime: instant UTC

payment-v2:
  eventId: string, required
  customerId: string, required
  status: enum(PAID, PENDING, REFUNDED)
  amount: decimal(scale=2)
  currency: string, required
  eventTime: instant UTC
```

Đổi tên `amountUsd` sang `amount` + `currency` là thay đổi schema; nó còn tác động đến rule vì tổng tiền chỉ còn có nghĩa khi currency được chuẩn hóa.

### Ba câu hỏi compatibility

- **Backward compatibility**: reader mới có thể hiểu data được writer cũ tạo không?
- **Forward compatibility**: reader cũ có thể hiểu data writer mới không?
- **Full compatibility**: cả hai chiều có phù hợp với quy tắc được chọn không?

Khả năng tương thích **phụ thuộc định dạng và quy ước evolvability** (Avro/Protobuf/JSON Schema/CSV), các ràng buộc required/default, schema registry và cách mapping field. Không khẳng định “thêm cột luôn an toàn” nếu parser đọc CSV theo vị trí hoặc consumer từ chối cột lạ.

### Schema fingerprint

`schemaId` là nhãn; `schemaFingerprint` là digest của **biểu diễn schema canonical đã được định nghĩa**. Khi registry cung cấp ID/numeric fingerprint, phải ghi cả registry namespace/subject và version theo semantics của hệ đó.

Một hash của chuỗi schema tự viết, dù ổn định, chỉ chứng minh chuỗi đó không đổi. Nó không bảo đảm thư viện parser, coercion, timezone hay default behavior giống nhau; cần ghi phiên bản codec/implementation nếu ảnh hưởng kết quả.

## 6. Cấu hình thực sự sử dụng: effective snapshot, không chỉ tên file

Một job có thể hợp nhất cấu hình từ:

```text
default config
  + environment profile
  + deployment variables
  + command-line overrides
  + feature flags
  + dynamic configuration service
  + secrets references
  = effective configuration khi chạy
```

Manifest nên ghi bản chụp **đã giải quyết ưu tiên (effective)**, có kiểu và phiên bản. Nếu chỉ ghi path `config/prod.yml`, hai lần chạy có thể dùng cùng path nhưng khác nội dung do deployment hay biến môi trường.

### Phân loại cấu hình

| Loại | Ví dụ | Tác động |
|---|---|---|
| **Semantic config** | timezone cho businessDay, currency, rounding mode | Có thể đổi kết quả nghiệp vụ |
| **Execution config** | chunk size, số worker, batch flush interval | Thường chỉ đổi cách thực thi, nhưng vẫn cần test invariants |
| **Fault tolerance config** | retry budget, checkpoint interval, dedup TTL | Có thể ảnh hưởng mức độ đầy đủ/tính một lần |
| **External dependency** | reference dataset version, schema registry, API endpoint/contract | Có thể đổi kết quả enrichment |
| **Secret/credential** | token, password, KMS key | **Không ghi giá trị bí mật** vào manifest/log |

Một thay đổi `chunkSize=3 → 4` **nên không đổi** `SUM/COUNT` nếu phép toán kết hợp/merge chính xác; tuy vậy cần ghi vì nó có thể ảnh hưởng memory, tiến độ và khả năng truy lỗi. Với floating-point, thứ tự cộng có thể làm khác bit kết quả; với BigDecimal và scale cố định trong ví dụ, phép cộng tiền tệ có tính tái hiện tốt hơn.

### Hash cấu hình không được làm lộ bí mật

- Chỉ đưa các trường **đã được phép** vào biểu diễn có thể kiểm toán.
- Với secrets, ghi **reference/version của secret** hoặc metadata truy cập được kiểm soát, không chứa raw secret.
- **Băm một secret yếu** không biến nó thành dữ liệu công khai an toàn: người xem có thể thử đoán/offline dictionary.
- Redact access tokens, API keys, personal data trước khi ghi log và báo cáo.
- Nếu dynamic flag đổi giữa job, phải chốt **configuration epoch/snapshot** hoặc ghi phiên bản theo từng partition/chunk; không giả định cùng một lần chạy dùng cùng cờ nếu chưa khóa.

## 7. Quy tắc nghiệp vụ và phiên bản mã chạy không đồng nghĩa

Một rule định nghĩa *ngữ nghĩa*:

```text
ruleId      = revenue-paid
ruleVersion = v1
predicate   = status == PAID
groupKey    = customerId
measure     = SUM(amountUsd), COUNT(PAID events)
currency    = USD
amountScale = 2
```

Còn mã chạy có thể là:
 
```text
gitCommit          = <commit bất biến>
artifactSha256     = <hash của JAR/container image thật>
dependencyLockHash = <hash file khóa dependency>
javaRuntime        = 17.x + vendor/build (nếu ảnh hưởng)
ruleSpecSha256     = <hash của canonical rule spec>
```

**Một rule version có thể có nhiều bản triển khai** (ví dụ tối ưu thuật toán vẫn giữ ngữ nghĩa); ngược lại cùng binary có thể xử lý theo rule khác nếu rule do cấu hình quyết định. Vì vậy cần lưu **cả định danh ngữ nghĩa lẫn định danh thực thi**.

### Chỉ ghi tên rule chưa đủ

Một record `ruleVersion=v1` không chứng minh binary đang chạy thực sự áp đúng v1. Hệ production có thể:
- Ký/pin artifact của rule, tạo digest từ bytes triển khai.
- Gắn build provenance (commit, dependencies, image digest).
- Kiểm soát deployment/feature flag theo epoch.
- Chạy test đối chiếu oracle/acceptance tests.
- Ghi lại mọi tham số quy tắc làm thay đổi tập accepted/aggregated.

Trong ví dụ Java dưới đây, `ruleSpecSha256` **chỉ hash văn bản rule chuẩn đã khai báo**, không giả làm checksum thực tế của mã bytecode/JAR.

## 8. Khung lineage: input, transformation, output và manifest

Một lineage graph tối thiểu:

```mermaid
flowchart LR
    SRC["Source snapshot v1 + checksum"] --> PARSE["parse(schema-v1)"]
    SCH["Schema fingerprint"] --> PARSE
    PARSE --> VALID["validate + normalize"]
    CFG["Effective config digest"] --> VALID
    VALID --> FILTER["filter(status=PAID)"]
    RULE["Rule version + artifact digest"] --> FILTER
    FILTER --> AGG["groupBy(customerId) + SUM/COUNT"]
    AGG --> STG["Versioned output staging"]
    STG --> PUB["Published report + checksum"]
    SRC --> MAN["Run/Output manifest"]
    SCH --> MAN
    CFG --> MAN
    RULE --> MAN
    AGG --> MAN
    PUB --> MAN
```

Một lineage edge cần trả lời:
- **Bản ghi/bảng nào là nguồn?** Phiên bản, phạm vi, snapshot/offset.
- **Công đoạn nào đã biến đổi?** Stage ID, rule/config/artifact version.
- **Điều gì bị lọc hoặc từ chối?** Outcome, error code, source locator.
- **Bản ghi nào đóng góp vào nhóm?** `eventId`/revision → `customerId` → amount/count.
- **Đầu ra nào nhận kết quả?** Report version, file/partition/checksum/sink transaction.
- **Có thể khôi phục lại không?** Raw source còn hay không, reference snapshot còn hay không, code/codec/rules được lưu ở đâu.

Không bắt buộc phải ghi từng cạnh lineage của hàng tỷ record vào một bảng RAM; có thể kết hợp **lineage cấp dataset/job/chunk** với provenance per-record trong audit/error/ledger theo ngân sách lưu trữ và yêu cầu tuân thủ.

## 9. Ví dụ xuyên suốt: snapshot Payment, rule PAID và nhóm khách

Giả sử source snapshot bất biến gồm **7 payment**, thứ tự trong `List` cố tình khác `sourceOrdinal`:

| sourceOrdinal | eventId | customerId | status | amountUsd | eventTime UTC |
|---:|---|---|---|---:|---|
| 4 | e-04 | c-02 | PAID | 5.00 | 10:04 |
| 1 | e-01 | c-01 | PAID | 100.00 | 10:01 |
| 5 | e-05 | c-03 | PENDING | 999.00 | 10:05 |
| 3 | e-03 | c-02 | PAID | 40.00 | 10:03 |
| 7 | e-07 | c-03 | PAID | 7.50 | 10:07 |
| 2 | e-02 | c-01 | PAID | 20.50 | 10:02 |
| 6 | e-06 | c-03 | PAID | 12.50 | 10:06 |

Mọi thời điểm thuộc ngày `2026-11-29`; `eventTime` được biểu diễn bằng `Instant` và chuỗi ISO-8601 `Z`. Các trường ID được giới hạn ký tự ASCII để canonical serialization đơn giản có thể kiểm chứng (không cho dấu `|` hoặc newline trong ID).

Hợp đồng demo:
- `schemaId=payment-v1`, tất cả record được validate (kể cả PENDING).
- `ruleVersion=revenue-paid-v1`: chỉ PAID đóng góp, group theo `customerId`.
- `configVersion=cfg-chunk-v1`, `chunkSize=3`, dùng chunked partial merge.
- `sourceId=payments-daily`, `snapshotId=demo-snapshot-2026-11-29-v1`; hai ID này **là nhãn giả lập**, không chứng minh nguồn lưu trữ bất biến.
- `codeBuild=demo-java17-build-v1`, `referenceSnapshotId=NONE` vì demo không join data bên ngoài.
- SHA-256 tính trên canonical source records, canonical schema text, canonical config text, rule spec text và canonical output; **không** tuyên bố hash raw bytes của một file CSV bên ngoài.

Kết quả kỳ vọng:

| customerId | SUM(amountUsd) | COUNT(PAID) |
|---|---:|---:|
| c-01 | 120.50 | 2 |
| c-02 | 45.00 | 2 |
| c-03 | 20.00 | 2 |
| **Tổng** | **185.50** | **6** |

Các invariant:

\[
\mathrm{recordsRead}=7
=\mathrm{paid}(6)+\mathrm{filtered}(1),
\]

\[
\sum_k\mathrm{groupCount}[k]=6,\qquad
\sum_k\mathrm{groupSum}[k]=185.50.
\]

## 10. Java 17 hoàn chỉnh: canonical fingerprints, manifest và đối soát

Lưu chương trình sau thành `ProcessingLineageExample.java`. Không cần dependency ngoài Java 17.

**Ý đồ kiểm chứng:** việc đảo thứ tự `List` không thay digest canonical **khi mỗi record giữ đúng `sourceOrdinal`**, còn đổi `chunkSize` từ 3 sang 4 sẽ làm đổi **config digest** nhưng phải giữ nguyên kết quả doanh thu. Code tính kết quả bằng chunk + Stream API, đối chiếu vòng lặp trực tiếp và ba `Stats` kỳ vọng.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ProcessingLineageExample {
    enum Status { PAID, PENDING }

    record Payment(
        long sourceOrdinal,
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    record ConfigSnapshot(String version, int chunkSize) {}

    record RunManifest(
        String runId,
        String sourceId,
        String snapshotId,
        String canonicalSourceSha256,
        String schemaId,
        String schemaSha256,
        String configVersion,
        String configSha256,
        String ruleVersion,
        String ruleSpecSha256,
        String codeBuild,
        String referenceSnapshotId,
        long recordsRead,
        long recordsValidated,
        long paidRecords,
        long filteredRecords,
        long outputGroups,
        BigDecimal totalAmountUsd,
        String resultSha256
    ) {}

    static final String SCHEMA_SPEC =
        "SCHEMA-V1\n"
        + "schemaId=payment-v1\n"
        + "sourceOrdinal=int64-positive\n"
        + "eventId=ascii-id\n"
        + "customerId=ascii-id\n"
        + "status=PAID|PENDING\n"
        + "amountUsd=decimal-scale-2-nonnegative\n"
        + "eventTime=instant-utc\n";

    static final String RULE_SPEC =
        "RULE-SPEC-V1\n"
        + "ruleVersion=revenue-paid-v1\n"
        + "eligible=status:PAID\n"
        + "groupKey=customerId\n"
        + "metrics=SUM(amountUsd),COUNT(PAID events)\n"
        + "amountScale=2\n";

    static Payment p(
            long ordinal, String id, String customer,
            Status status, String amount, String utcTime) {
        return new Payment(
            ordinal, id, customer, status,
            new BigDecimal(amount), Instant.parse(utcTime)
        );
    }

    static void validate(Payment p) {
        if (p == null
                || p.sourceOrdinal() <= 0
                || p.eventId() == null
                || !p.eventId().matches("e-[0-9]{2}")
                || p.customerId() == null
                || !p.customerId().matches("c-[0-9]{2}")
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().scale() != 2
                || p.amountUsd().signum() < 0
                || p.eventTime() == null) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static void validateSource(List<Payment> source) {
        if (source == null) {
            throw new IllegalArgumentException("NULL_SOURCE");
        }
        Set<Long> ordinals = new HashSet<>();
        Set<String> eventIds = new HashSet<>();
        for (Payment payment : source) {
            validate(payment);
            if (!ordinals.add(payment.sourceOrdinal())
                    || !eventIds.add(payment.eventId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_SOURCE_ORDINAL_OR_EVENT_ID");
            }
        }
    }

    static String configCanonical(ConfigSnapshot config) {
        if (config == null || config.version() == null
                || !config.version().matches("cfg-chunk-v[0-9]+")
                || config.chunkSize() <= 0) {
            throw new IllegalArgumentException("INVALID_CONFIG");
        }
        return "CONFIG-SPEC-V1\n"
            + "configVersion=" + config.version() + "\n"
            + "chunkSize=" + config.chunkSize() + "\n";
    }

    // Chỉ hash String canonical định nghĩa ở đây,
    // không giả làm raw-file SHA của một external object.
    static String sha256(String canonicalText)
            throws NoSuchAlgorithmException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(canonicalText.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    }

    static String canonicalSource(List<Payment> source) {
        StringBuilder out = new StringBuilder(
            "SOURCE-CANONICAL-V1\n");
        source.stream()
            .sorted(Comparator.comparingLong(Payment::sourceOrdinal))
            .forEach(payment -> out
                .append(payment.sourceOrdinal()).append('|')
                .append(payment.eventId()).append('|')
                .append(payment.customerId()).append('|')
                .append(payment.status().name()).append('|')
                .append(payment.amountUsd().toPlainString()).append('|')
                .append(payment.eventTime().toString()).append('\n'));
        return out.toString();
    }

    // Job thực thi: mỗi chunk tạo partial SUM/COUNT;
    // merge theo customerId bằng phép cộng có kiểm soát.
    static Map<String, Stats> aggregateByChunks(
            List<Payment> source, int chunkSize) {
        if (chunkSize <= 0) {
            throw new IllegalArgumentException("INVALID_CHUNK_SIZE");
        }
        Map<String, Stats> totals = new TreeMap<>();
        for (int start = 0; start < source.size();) {
            int end = start
                + Math.min(chunkSize, source.size() - start);
            Map<String, Stats> partial = source.subList(start, end)
                .stream()
                .filter(p -> p.status() == Status.PAID)
                .collect(Collectors.toMap(
                    Payment::customerId,
                    p -> new Stats(p.amountUsd(), 1L),
                    Stats::plus,
                    TreeMap::new
                ));
            partial.forEach((customer, stats) ->
                totals.merge(customer, stats, Stats::plus));
            start = end;
        }
        return totals;
    }

    // Oracle độc lập với chunked Stream pipeline.
    static Map<String, Stats> directOracle(
            List<Payment> source) {
        Map<String, Stats> out = new TreeMap<>();
        for (Payment payment : source) {
            validate(payment);
            if (payment.status() == Status.PAID) {
                out.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1L),
                    Stats::plus
                );
            }
        }
        return out;
    }

    // Output canonical có thứ tự cố định + newline LF.
    static String canonicalOutput(Map<String, Stats> totals) {
        StringBuilder out = new StringBuilder(
            "RESULT-CANONICAL-V1\ncustomerId|sumUsd|count\n");
        new TreeMap<>(totals).forEach((customer, stats) ->
            out.append(customer).append('|')
                .append(stats.sumUsd().toPlainString()).append('|')
                .append(stats.count()).append('\n'));
        return out.toString();
    }

    static BigDecimal sumAmounts(Map<String, Stats> totals) {
        return totals.values().stream()
            .map(Stats::sumUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
    }

    static long sumCounts(Map<String, Stats> totals) {
        return totals.values().stream()
            .mapToLong(Stats::count)
            .reduce(0L, Math::addExact);
    }

    static void require(boolean condition, String code) {
        if (!condition) {
            throw new AssertionError(code);
        }
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        List<Payment> source = List.of(
            p(4, "e-04", "c-02", Status.PAID,
                "5.00", "2026-11-29T10:04:00Z"),
            p(1, "e-01", "c-01", Status.PAID,
                "100.00", "2026-11-29T10:01:00Z"),
            p(5, "e-05", "c-03", Status.PENDING,
                "999.00", "2026-11-29T10:05:00Z"),
            p(3, "e-03", "c-02", Status.PAID,
                "40.00", "2026-11-29T10:03:00Z"),
            p(7, "e-07", "c-03", Status.PAID,
                "7.50", "2026-11-29T10:07:00Z"),
            p(2, "e-02", "c-01", Status.PAID,
                "20.50", "2026-11-29T10:02:00Z"),
            p(6, "e-06", "c-03", Status.PAID,
                "12.50", "2026-11-29T10:06:00Z")
        );

        // Validation toàn snapshot trước filter, kể cả PENDING.
        validateSource(source);
        ConfigSnapshot config = new ConfigSnapshot(
            "cfg-chunk-v1", 3);
        ConfigSnapshot otherConfig = new ConfigSnapshot(
            "cfg-chunk-v2", 4);

        String sourceDigest = sha256(canonicalSource(source));
        String schemaDigest = sha256(SCHEMA_SPEC);
        String configDigest = sha256(configCanonical(config));
        String ruleDigest = sha256(RULE_SPEC);

        Map<String, Stats> computed = aggregateByChunks(
            source, config.chunkSize());
        Map<String, Stats> oracle = directOracle(source);
        Map<String, Stats> expected = Map.of(
            "c-01", new Stats(new BigDecimal("120.50"), 2L),
            "c-02", new Stats(new BigDecimal("45.00"), 2L),
            "c-03", new Stats(new BigDecimal("20.00"), 2L)
        );

        long paidCount = source.stream()
            .filter(p -> p.status() == Status.PAID)
            .count();
        long filteredCount = source.size() - paidCount;
        String resultDigest = sha256(canonicalOutput(computed));

        RunManifest manifest = new RunManifest(
            "demo-run-001",
            "payments-daily",
            "demo-snapshot-2026-11-29-v1",
            sourceDigest,
            "payment-v1",
            schemaDigest,
            config.version(),
            configDigest,
            "revenue-paid-v1",
            ruleDigest,
            "demo-java17-build-v1",
            "NONE",
            source.size(),
            source.size(),
            paidCount,
            filteredCount,
            computed.size(),
            sumAmounts(computed),
            resultDigest
        );

        // Kiểm tra input order List khác source ordinal
        // nhưng cùng canonical source fingerprint.
        List<Payment> reordered = new ArrayList<>(source);
        Collections.reverse(reordered);
        validateSource(reordered);
        boolean sameSourceDigest =
            sourceDigest.equals(sha256(canonicalSource(reordered)));

        // Cấu hình chunkSize khác tạo config fingerprint khác
        // nhưng không được làm khác kết quả nghiệp vụ.
        Map<String, Stats> otherResult = aggregateByChunks(
            source, otherConfig.chunkSize());
        boolean sameOutput = computed.equals(otherResult)
            && resultDigest.equals(
                sha256(canonicalOutput(otherResult)));
        boolean differentConfig = !configDigest.equals(
            sha256(configCanonical(otherConfig)));

        require(source.size() == 7
            && paidCount == 6 && filteredCount == 1,
            "SOURCE_COUNTS");
        require(computed.equals(oracle)
            && computed.equals(expected)
            && sumCounts(computed) == 6
            && sumAmounts(computed).compareTo(
                new BigDecimal("185.50")) == 0, "RECONCILIATION");
        require(sameSourceDigest && sameOutput
            && differentConfig, "VERSION_INVARIANTS");
        require(manifest.sourceId().equals("payments-daily")
            && manifest.snapshotId().equals(
                "demo-snapshot-2026-11-29-v1")
            && manifest.referenceSnapshotId().equals("NONE")
            && manifest.recordsValidated() == 7
            && manifest.outputGroups() == 3
            && manifest.canonicalSourceSha256().length() == 64
            && manifest.schemaSha256().length() == 64
            && manifest.configSha256().length() == 64
            && manifest.ruleSpecSha256().length() == 64
            && manifest.resultSha256().length() == 64,
            "MANIFEST_INTEGRITY");

        System.out.println(
            "Rows=7 Validated=7 Paid=6 Filtered=1");
        new TreeMap<>(computed).forEach((customer, stats) ->
            System.out.println(
                customer
                + " sum=" + stats.sumUsd().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Total=185.50 Groups=3");
        System.out.println(
            "Source/Schema/Config/Rule/Result SHA-256: 64 hex each");
        System.out.println(
            "ReorderedSourceSameDigest=" + sameSourceDigest);
        System.out.println(
            "DifferentChunkConfigSameOutput=" + sameOutput);
        System.out.println(
            "ConfigFingerprintChanged=" + differentConfig);
        System.out.println("Reconciled=true");
    }
}
```

Kết quả dự kiến (phần fingerprint được kiểm tra độ dài chứ không in giá trị):

```text
Rows=7 Validated=7 Paid=6 Filtered=1
c-01 sum=120.50 count=2
c-02 sum=45.00 count=2
c-03 sum=20.00 count=2
Total=185.50 Groups=3
Source/Schema/Config/Rule/Result SHA-256: 64 hex each
ReorderedSourceSameDigest=true
DifferentChunkConfigSameOutput=true
ConfigFingerprintChanged=true
Reconciled=true
```

**Ranh giới chính xác của ví dụ:**

- SHA-256 tính trên **chuỗi canonical do chương trình quy định và encode UTF-8**. Để ghi `rawSha256` trong hệ thật, phải hash **chính bytes nguồn** trước hoặc tại ranh giới parser; không suy raw checksum từ `Payment`.
- `schemaDigest` và `ruleDigest` là fingerprint **mô tả** schema/rule, **không phải chứng thực mã parser/JAR tuân thủ chúng**.
- `sourceId/snapshotId/codeBuild` trong demo là nhãn giả lập; trong production cần trỏ tới object generation, commit/build artifact/digest bất biến và retention phù hợp.
- `referenceSnapshotId=NONE` là cố ý vì không thực hiện enrich/join; nếu có lookup dữ liệu ngoài phải ghi phiên bản tham chiếu thực.
- `RunManifest` chỉ được tạo **trong RAM**. Chưa có staging, atomic publish, checkpoint hoặc transaction. Nó minh họa **các trường cần ghi**, không tạo một output đã xuất bản.
- Việc đảo vị trí phần tử trong `List` không đổi digest vì canonical form có `sourceOrdinal` duy nhất và sort theo ordinal; nếu business semantics phụ thuộc thứ tự vật lý không được ghi trong ordinal, không thể suy tính tương đương như vậy.
## 11. Phân tích ví dụ: fingerprint khác output và run identity

Chương trình ở mục 10 ghi nhận **năm digest có mục đích khác nhau**:

| Digest | Nội dung được hash | Phát hiện thay đổi gì? |
|---|---|---|
| `canonicalSourceSha256` | 7 record đã validate, sort theo `sourceOrdinal`, biểu diễn chuẩn và UTF-8 | Thay đổi record, ordinal, amount, status hoặc eventTime trong canonical input |
| `schemaSha256` | `SCHEMA_SPEC` có schema ID, kiểu và điều kiện scale | Thay đổi bản mô tả schema đã pin |
| `configSha256` | `configVersion` và `chunkSize` | Thay đổi bản chụp cấu hình thực thi |
| `ruleSpecSha256` | `RULE_SPEC` về PAID, khóa nhóm và metrics | Thay đổi bản mô tả quy tắc |
| `resultSha256` | Các dòng summary sort theo customer ID, tiền `toPlainString` và LF | Thay đổi kết quả đã chuẩn hóa hoặc serialization output |

Bằng cách thay `chunkSize=3` thành `4`, chương trình chứng minh:

```text
configSha256(v1) != configSha256(v2)
aggregate(source, v1) == aggregate(source, v2)
resultSha256(v1) == resultSha256(v2)
```

Đó là một **metamorphic invariant**: cấu hình thuần vận hành đổi nhưng kết quả kinh doanh không đổi. Ngược lại, nếu đổi quy tắc từ `PAID` sang `PAID hoặc PENDING`, tổng chắc chắn đổi vì bản ghi PENDING amount 999.00 sẽ được tính. Nếu code vẫn áp rule cũ trong khi `ruleVersion` đã đổi nhãn, manifest sai — **không có checksum tự động sửa lỗi mâu thuẫn giữa metadata và code**.

### Run ID không phải result ID

Hai lượt thực thi có thể có `runId` khác nhau nhưng cùng:

```text
source version + schema/rule/config/reference version
→ cùng output canonical SHA-256
```

Một lượt bị retry có thể tạo `attemptId` mới nhưng phải xử lý **một kết quả logic duy nhất** cho cùng job/chunk/snapshot theo giao thức.

Ngược lại, nếu hai job khác nhau tình cờ tạo cùng chuỗi tổng hợp `c-01,120.50,2` thì `resultSha256` giống nhau **không chứng minh chúng đọc cùng nguồn**. Phải kiểm tra source, version và scope trong manifest chứ không chỉ result digest.

### Một checksum không là bằng chứng chống sửa đổi ác ý

SHA-256 kiểm tra tính đồng nhất theo byte của dữ liệu đã băm. Nếu kẻ có quyền sửa **cả file và checksum** thì hai thứ vẫn có thể khớp. Với yêu cầu chống sửa đổi, cần lưu manifest vào kho kiểm toán hạn chế ghi, chữ ký số/HMAC theo kiến trúc phù hợp, provenance build và quyền kiểm soát truy cập. Hash nội dung không thay thế authentication hoặc authorization.

## 12. Canonicalization: định nghĩa chính xác bytes trước khi băm

`SHA-256` hoạt động trên bytes, trong khi ứng dụng thường nghĩ bằng JSON/YAML/Object/Map. Hai biểu diễn có cùng dữ liệu logic nhưng khác thứ tự field, khoảng trắng hay normalization có **hash khác nhau**.

### Một hợp đồng canonical tối thiểu

Cần chốt:

1. **Các trường được đưa vào hash** và thứ tự cố định; không vô tình bỏ `status`/`revision` khi chúng ảnh hưởng kết quả.
2. **Thứ tự bản ghi**: `sourceOrdinal` nếu input có thứ tự; key/ordinal có tie-break nếu không; phải kiểm uniqueness trước sort.
3. **Encoding**: UTF-8; tránh lệ thuộc default charset.
4. **Newline**: LF hoặc quy tắc khác cố định, không dùng line separator của OS khi băm.
5. **Định dạng thời gian**: `Instant` UTC ISO-8601 và precision thống nhất.
6. **Định dạng số**: `BigDecimal` scale/rounding rõ; không tự xuất `1E+3` khi schema yêu cầu decimal string.
7. **Null/empty**: phân biệt thiếu field, empty string, zero, null, dữ liệu lỗi.
8. **Unicode normalization**: NFC/NFD chỉ khi business contract yêu cầu, không tự đổi raw ID.
9. **Ký tự phân cách**: escape hoặc length-prefix để không có hai bộ field khác nhau cùng serialized text.
10. **Domain separation**: nhận diện kiểu hash, ví dụ `SOURCE-CANONICAL-V1` vs `RESULT-CANONICAL-V1`.
11. **Phiên bản canonicalizer**: nếu đổi cách biểu diễn, đổi version và ghi migration.
12. **Cách xử lý bản ghi trùng/invalid**: không âm thầm loại trước khi tính raw input fingerprint.

### Vì sao delimiter đơn giản có thể đụng nhau?

Với `String.join("|", ...)`:

```text
fields A = ["a|b", "c"] → "a|b|c"
fields B = ["a", "b|c"] → "a|b|c"
```

Hai record khác nhau cùng canonical string là **lỗi serialization**, không phải va chạm mật mã SHA-256. Demo tránh lỗi bằng cách **ràng buộc ID regex ASCII không chứa dấu `|`**, các field khác có định dạng bị giới hạn. Với nguồn bất kỳ, nên dùng serializer canonical được định nghĩa rõ, length-prefix encoding hoặc binary format có schema.

Ví dụ ý tưởng length-prefix:

```text
lenUtf8(field1):field1 + lenUtf8(field2):field2 + ...
```

Độ dài phải tính theo **byte UTF-8**, không dùng `String.length()` khi chứa Unicode. Nếu có nullable field, cần marker riêng để phân biệt null với empty.

### Hash raw bytes và hash semantic data cùng tồn tại

Một manifest hữu ích có thể lưu:

```text
rawInputSha256
canonicalizerId/canonicalizerVersion
normalizedRecordsSha256
schemaId/schemaFingerprint
processedOutputSha256
```

Nếu raw digest khác nhưng normalized digest giống, có thể nguyên nhân chỉ là newline/encoding/format; nếu normalized digest khác, cần tra ở field/record. Việc dùng **hai digest không có nghĩa source gốc vẫn tồn tại** để replay: cần retention và immutable storage.

## 13. Mẫu RunManifest ở dạng YAML/JSON: có phạm vi và version

Dưới đây là **mẫu minh họa schema manifest**, không phải file cần tạo, và giá trị `<...>` là placeholder phải thay bằng metadata thực khi triển khai:

```yaml
manifestSchemaVersion: "run-manifest-v1"
jobId: "revenue-daily-2026-11-29"
runId: "run-001"
attemptId: "attempt-003"
status: "VALIDATED"

input:
  sourceId: "payments-daily"
  sourceSnapshotId: "demo-snapshot-2026-11-29-v1"
  sourceUri: "example://payments/daily"
  sourceObjectVersion: "<actual-immutable-object-generation>"
  rawByteSha256: "<hash-over-actual-raw-bytes>"
  canonicalRecordSha256: "<hash-over-canonical-records>"
  canonicalizerVersion: "source-canonical-v1"
  ranges:
    - partition: "file-part-0"
      firstOrdinal: 1
      lastOrdinalInclusive: 7
  recordsRead: 7

interpretation:
  schemaId: "payment-v1"
  schemaFingerprint: "<schema-digest>"
  parserArtifactSha256: "<actual-parser-artifact-digest>"
  configVersion: "cfg-chunk-v1"
  effectiveConfigSha256: "<config-digest>"
  ruleVersion: "revenue-paid-v1"
  ruleSpecSha256: "<rule-spec-digest>"
  implementationBuildSha256: "<actual-jar-image-digest>"
  referenceSnapshots: []
  timezone: "UTC"

quality:
  recordsValidated: 7
  recordsRejected: 0
  recordsFiltered: 1
  recordsPaid: 6
  distinctBusinessEvents: 7
  outputGroups: 3
  paidAmountUsd: "185.50"
  perGroupReconciliationSha256: "<canonical-stats-digest>"

output:
  reportVersion: "revenue-2026-11-29-v1"
  outputSchemaId: "revenue-summary-v1"
  canonicalOutputSha256: "<output-digest>"
  fileBytes: "<measured-size>"
  outputState: "STAGED"

publication:
  committedManifestId: null
  publishedAtUtc: null
```

### Phân biệt trạng thái manifest

Một state machine dễ kiểm soát:

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> RUNNING: khóa version/snapshot
    RUNNING --> STAGED: ghi partial output
    STAGED --> VALIDATED: kiểm coverage/SUM/COUNT/checksum
    VALIDATED --> PUBLISHED: commit manifest + pointer phiên bản
    RUNNING --> FAILED: lỗi / cancel
    STAGED --> FAILED: không đạt kiểm chứng
    VALIDATED --> FAILED: publish failure không thể hoàn tất
    PUBLISHED --> [*]
    FAILED --> [*]
```

Trên thực tế, khi publish timeout nhưng outcome không chắc chắn, phải **kiểm tra trạng thái đã commit** trước khi đổi sang FAILED/retry; không tự ghi đè bản published chỉ vì client không nhận response.

### Output version nên bất biến

Một cách triển khai là ghi:

```text
/reports/revenue/2026-11-29/version-v1/...
/reports/revenue/2026-11-29/version-v2/...
/reports/revenue/2026-11-29/CURRENT  → version-v2
```

Thư mục `version-v1` giữ nguyên; pointer `CURRENT` đổi atomically theo khả năng backend (ví dụ compare-and-set/fencing trong catalog). Nếu source và rules đổi, tạo version mới để người đọc và kiểm toán so sánh. **Đừng âm thầm overwrite một file cùng tên rồi làm mất kết quả cũ**.

## 14. Lineage cấp dataset, chunk, record và field

Không phải mọi bài toán đều phải lưu lineage chi tiết đến từng field ở cùng mức lưu trữ. Chọn độ chi tiết theo nhu cầu debug, tuân thủ và chi phí.

| Mức | Câu hỏi | Metadata đại diện |
|---|---|---|
| **Dataset/run** | Báo cáo được tạo từ những nguồn/schema/rules nào? | Manifest, source snapshot IDs, output version |
| **Partition/chunk** | Partial này đọc phạm vi nào, attempt nào? | `partitionId`, offsets/ranges, `chunkId`, checksums |
| **Record** | Payment e-02 góp vào nhóm nào? | `sourceLocator`, `eventId`, `revision`, `customerId` |
| **Field** | `amountUsd` được suy từ field gốc nào và quy tắc nào? | Input field path, normalization rule, currency/FX version |
| **Business effect** | Payment đã commit vào sink mấy lần hợp lệ? | Idempotency key, transaction/event ledger, effect version |

### Record envelope mang provenance

Một thiết kế DTO có thể là:

```java
record SourceLocator(
    String sourceId,
    String sourceVersion,
    String partition,
    long sourceOrdinal
) {}

record RecordEnvelope<T>(
    SourceLocator locator,
    String schemaId,
    String ruleVersion,
    String configDigest,
    T payload
) {}
```

Khi `filter` loại PENDING, ta vẫn có thể ghi audit:

```text
source=payments-daily
version=snapshot-v1
ordinal=5
eventId=e-05
stage=filter-paid
rule=revenue-paid-v1
outcome=FILTERED_BY_STATUS
```

Nhờ đó **không có output row** không bị hiểu nhầm là **input row đã mất**.

### Field lineage khi normalize/join

Ví dụ `output.revenueUsd` có thể đến từ:

```text
source.payment.amount
 + source.payment.currency
 + fxRates(snapshotId, asOfDate, currencyPair)
 + round(ruleVersion, mode, scale)
 → normalizedPayment.amountUsd
 → SUM(groupBy(customerId))
 → output.revenueUsd
```

Nếu thay FX snapshot, cùng Payment raw có thể cho kết quả khác dù code/schema không đổi. **Lineage chỉ hữu ích khi chỉ rõ cả dependency tham chiếu**.

### Không lưu dữ liệu nhạy cảm quá mức

Lineage thường chứa nguồn, khóa cá nhân, rule, địa chỉ object và ID nội bộ. Nếu phải audit, đặt ACL/retention, tránh lưu payload PII tràn lan trong log; dùng business-key token/pseudonym có thể kiểm toán khi phù hợp. SHA-256 của một email/phone entropy thấp **không tự biến nó thành an toàn để công khai**.

## 15. Chọn phiên bản nào khi schema, config và rule cùng thay đổi?

Thay đổi có thể thuộc ba nhóm:

| Tình huống | Version cần tăng/pin | Output có thể đổi? | Hành động kiểm chứng |
|---|---|---|---|
| Thêm field optional nhưng reader bỏ qua | Schema/codec | Có thể không | Compatibility tests + canonical field inclusion policy |
| `amountUsd` string → decimal scale 2 | Schema + parser | Có | Golden record parse tests và SUM/COUNT |
| Đổi timezone business day | Config semantic | Có | Test ranh giới ngày/DST/window |
| Đổi chunk size 3 → 4 | Config execution | **Không nên**, nếu contract không đổi | Metamorphic test partial merge |
| Tăng parallelism 1 → 8 | Config execution | Không nên với phép cộng decimal đúng | Test race, order-dependent logic và overflow |
| PAID-only → include REFUNDED với dấu âm | Rule + schema nếu thêm enum | Có | Expected output & sign/retraction tests |
| Đổi dedup TTL | Config fault tolerance | Có khi replay ngoài TTL | Replay horizon test |
| Thay source object cùng path | Source version/raw hash | Có | Diff input records/manifest |
| Đổi phiên bản bảng khách hàng | Reference snapshot | Có | As-of join/backfill test |
| Thay codec JSON/CSV | Parser/implementation artifact | Có thể | Round-trip và schema contract tests |
| Chỉ sửa log text | Code build | Thường không | Source/output equivalence và artifact pin |
| Đổi comparator xuất CSV | Output spec/config/rule | Hash output đổi | Deterministic ordering test |

Một thay đổi không làm output khác trong dữ liệu mẫu **không chứng minh** nó không làm đổi output trên mọi input. Cần có contract và bộ test đại diện các tình huống biên.

### Hiệu lực phiên bản (effective interval)

Một số rule chỉ có hiệu lực từ một mốc:

```text
rule v1 effective [2026-11-01T00:00Z, 2026-12-01T00:00Z)
rule v2 effective [2026-12-01T00:00Z, +infinity)
```

Phải xác định rule chọn theo **eventTime, processingTime, businessDate** hay thời điểm job chạy. Nếu backfill sự kiện tháng 11 vào tháng 12 mà vô tình áp v2 theo processingTime, cùng record có thể được tính khác lần chạy gốc. Manifest phải ghi rule version đã **thực sự chọn** cho tập event hoặc phạm vi áp dụng, không chỉ rule “đang mới nhất”.

## 16. CDC và correction: phân biệt delivery, business entity và revision

Trong Change Data Capture hoặc nguồn event update, cùng một payment có thể có nhiều bản thay đổi:

```text
delivery A:
  paymentId=p-01, revision=1, customer=c-01, amount=100.00

delivery B:
  paymentId=p-01, revision=2, customer=c-02, amount=120.00

delivery C (replay):
  paymentId=p-01, revision=2, customer=c-02, amount=120.00
```

Có ba đơn vị khác nhau:

- **Delivery**: bản ghi đến một lần, C vẫn là một delivery vật lý.
- **Revision**: trạng thái mới của payment, A và B khác revision hợp lệ.
- **Effective current state**: chỉ revision=2 của p-01 đóng góp khi báo cáo trạng thái hiện hành.

Nếu báo cáo hiện hành dùng `SUM/COUNT` theo khách:

```text
Trước correction (rev1):
  c-01 += 100.00, count += 1

Sau correction (rev2):
  c-01 -= 100.00, count -= 1
  c-02 += 120.00, count += 1

Replay rev2:
  no-op (đã áp cùng revision và payload)
```

Không thể dùng `Set<Payment>` rồi cộng toàn bộ các revision như payment mới. Cần state/ledger theo `paymentId`, số revision monotonic hoặc cơ chế ordering/fencing; nếu nhận hai payload khác nhau cùng revision, phải có conflict policy tường minh.

### Version của nguồn khi CDC và late event

- `source partition/offset` định vị delivery log.
- `paymentId + revision` định danh trạng thái nghiệp vụ.
- `ruleVersion` xác định cách xử lý correction.
- `referenceSnapshot/effective date` xác định enrich cho bản revision đó.
- `windowStart` xác định cửa sổ event-time chịu ảnh hưởng.
- `resultVersion` xác định bản đã công bố sau correction.

Nếu eventTime thay đổi giữa revision, correction có thể phải **rút đóng góp từ cửa sổ cũ và thêm vào cửa sổ mới**. Lineage phải giữ cả `before` và `after` hoặc đủ state để thực hiện retraction.

## 17. Coverage, quality counters và đối soát theo từng stage

Một manifest không chỉ nên lưu version. Nó cũng cần chứng minh **đã xử lý đầy đủ** phần dữ liệu thuộc phạm vi được công bố.

Một pipeline điển hình:

```mermaid
flowchart LR
    A["Source rows read"] --> B["Parse/validate"]
    B -->|Valid| C["Normalize"]
    B -->|Invalid| E["Error / quarantine"]
    C --> D["Business dedup"]
    D -->|Unique| F["Filter PAID"]
    D -->|Duplicate| G["Duplicate ledger"]
    F -->|Eligible| H["Join/enrich → groupBy"]
    F -->|Filtered| I["Filtered audit"]
    H --> J["Partial SUM/COUNT"]
    J --> K["Reconcile → output manifest"]
```

Cần phân biệt ít nhất:
- `recordsRead`: record đầu vào thuộc source scope.
- `recordsParsed` và `recordsRejectedParse`.
- `recordsValidated`, `recordsRejectedValidation`.
- `duplicateDeliveries`, `uniqueBusinessEvents`.
- `recordsFilteredByBusinessRule`.
- `recordsAcceptedToAggregation`.
- `recordsMissingReference` / `joinCardinalityViolations`.
- `effectiveContributions` và `retractedContributions` nếu có correction.
- `groupsProduced`, `SUM/COUNT` theo group.
- `records/bytesWritten` và `publishedArtifactCount`.

### Bất biến được phát biểu trên đúng phạm vi

Khi mọi input đọc được đều thuộc đúng một trong hai nhóm parse thành công hoặc parse lỗi:

\[
\mathrm{recordsRead}
=\mathrm{recordsParsed}+\mathrm{recordsRejectedParse}.
\]

Khi mọi record parsed đều valid hoặc invalid:

\[
\mathrm{recordsParsed}
=\mathrm{recordsValidated}+\mathrm{recordsRejectedValidation}.
\]

Khi mọi validated delivery được phân thành unique hoặc duplicate:

\[
\mathrm{recordsValidated}
=\mathrm{uniqueEvents}+\mathrm{duplicateDeliveries}.
\]

Nếu policy PAID/PENDING được áp lên **unique valid events**:

\[
\mathrm{uniqueEvents}
=\mathrm{acceptedForAggregation}+\mathrm{filtered}.
\]

Sau khi mỗi accepted payment góp đúng một nhóm, không có join fan-out:

\[
\sum_k\mathrm{groupCount}[k]
=\mathrm{acceptedForAggregation}.
\]

Những phương trình này phải điều chỉnh nếu có trạng thái khác, error side output, streaming inflight, join 1:N hoặc CDC retractions. Không ép mọi trường hợp thành `SUM(count)==inputRecords`.

### Tổng toàn cục không đủ phát hiện sai nhóm

Một lỗi chuyển 20.50 USD từ c-01 sang c-02 **không đổi tổng 185.50**, nhưng báo cáo theo khách sai. Nên đối chiếu:
- Tập key trước/sau.
- `SUM/COUNT` từng key.
- Tập `eventId`/revision đã tính (hoặc digest/checksum theo partition).
- Source coverage/chunk ranges.
- Version dependencies, chứ không chỉ một số doanh thu toàn cục.

### Reconciliation checkpoint

Nếu job đang chạy dở, có thể có record `inFlight`, error chưa xử lý hoặc partial chưa commit. Không tuyên bố `recordsRead=accepted+rejected` cho toàn job nếu phần input chưa được phân loại. Manifest cần state `RUNNING/PARTIAL` rõ; chỉ chuyển `VALIDATED` khi đủ phạm vi và các bất biến áp dụng được.

## 18. Dữ liệu tham chiếu: as-of join phải có snapshot

Một pipeline enrich Payment với customer tier, exchange rate hay product category có thể phụ thuộc **bảng dimension thay đổi theo thời gian**.

Ví dụ:

```text
payment e-01:
  eventTime = 2026-11-29T10:01Z
  customerId = c-01

dimension customer_tier:
  c-01 GOLD  valid [2026-11-01, 2026-11-20)
  c-01 SILVER valid [2026-11-20, 2026-12-10)
  c-01 GOLD  valid [2026-12-10, +infinity)
```

Nếu rule yêu cầu **tier tại eventTime**, chọn SILVER ở 29/11, không dùng `customers_current` khi replay tháng 12 (lúc đó có thể là GOLD). Cần ghi:

```text
dimensionDatasetId
dimensionSnapshotId / dimensionVersion
asOfPolicy = payment.eventTime
joinKey = customerId
effectiveInterval = [validFrom, validTo)
missingReferencePolicy
multipleMatchPolicy
referenceSchemaVersion
```

### Join cardinality và overlap

Nếu dimension có hai record c-01 cùng hiệu lực tại 29/11 do lỗi dữ liệu, join 1:2 có thể **nhân đôi Payment** khi groupBy sau join. Cần:
- Xác định `expectedCardinality=0..1` hoặc `exactly 1`.
- Kiểm tra không overlap của interval nếu policy yêu cầu.
- Ghi `JOIN_REFERENCE_MISSING` hoặc `JOIN_CARDINALITY_VIOLATION`.
- Không dùng `findFirst()` trên nguồn không xác định thứ tự để “chọn đại một bản”.
- Đối soát revenue trước/sau enrich nếu enrich không được đổi số tiền.

### Snapshot của hệ ngoài

Nếu gọi dịch vụ HTTP lấy customer tier từng record mà service có thể thay đổi giữa job, việc lưu duy nhất URL không đủ tái hiện. Cân nhắc:
- Versioned API hoặc snapshot/bulk extract.
- Cache pinned theo version/effective date.
- Response digest/lookup ledger nếu cho phép retention và bảo mật.
- Cơ chế replay khi service cũ không còn hỗ trợ version.
- Timeout/rate limit không biến lookup thất bại thành “không có reference”.

## 19. Manifest và trạng thái công bố khi có retry/crash

Một job batch hoặc streaming có nhiều mốc lỗi:

| Mốc lỗi | Nguy cơ | Hành vi cần thiết |
|---|---|---|
| Sau đọc nguồn, trước validate | Nguồn đã tiến nhưng chưa có effect | Replay/đọc lại từ source version/offset |
| Sau validate, trước partial write | Kết quả chỉ nằm trong RAM | Không ACK/chốt chunk như thành công |
| Sau ghi partial staging, trước checksum | File dở dang | Giữ trạng thái STAGED/FAILED, không publish |
| Sau partial commit, trước coordinator nhận kết quả | Retry tạo hai attempts | Chọn một winner theo chunk logical ID |
| Sau đủ partial nhưng trước reconciliation | Có thể thiếu/gộp trùng range | Kiểm source coverage, schema/rule/config consistency |
| Sau reconciliation, trước publish | Output hợp lệ nhưng chưa nhìn thấy | Retry atomic manifest/pointer có idempotency |
| Sau publish thành công nhưng response timeout | Client không biết commit đã xảy ra | Query committed state trước khi retry, không publish hai version trùng |
| Source ACK sau sink commit chưa chạy | Replay event | Sink ledger/transaction chống double effect |
| Config/rule đổi giữa chạy | Các chunk không cùng epoch | Fencing/khóa snapshot hoặc tách report version |

### Logical job ID, run ID, attempt ID và commit winner

```text
jobId = revenue-daily-2026-11-29
sourceSnapshotId = snapshot-v1
reportVersion = v1
chunkId = 0007

attempt-A → staged part-A / checksum-A
attempt-B → staged part-B / checksum-B

coordinator:
  claim chunkId=0007 by one eligible attempt
  reject duplicate winner
  verify checksum & source range
  publish exactly one accepted partial for chunkId=0007
```

Không dùng `Set<Stats>` để gộp partial vì **hai chunk khác nhau hoàn toàn có thể cùng `SUM/COUNT`**. Phải dựa trên **logical chunk identity và ownership/fencing**, không dựa vào equality của số tiền.

### Atomic publication phụ thuộc storage

Trên filesystem, object store hoặc database, cơ chế “atomic” khác nhau. Có thể dùng rename nguyên tử nếu filesystem bảo đảm, compare-and-set pointer, transaction catalog hoặc immutable manifest với generation check. **Không tự giả định mọi `rename`/`put` có cùng tính nguyên tử hay durability**.

Cần ghi `publishedAt`, `manifestId`, output checksum, writer attempt, source/rule/config snapshot và điều kiện chuyển `CURRENT`. Kết quả đã staged không mặc nhiên là published.
## 20. Streaming và event time: phiên bản đi cùng offset, window và watermark

Một streaming job không có một “file đầu vào duy nhất” như batch. Đầu vào có thể là các partition bất tận, checkpoint theo thời gian và keyed/window state thay đổi liên tục.

### Các loại mốc không được trộn lẫn

| Mốc | Ví dụ | Ý nghĩa |
|---|---|---|
| `sourceOffset` | `topicA/partition-0/offset-101` | Vị trí delivery ở một log/partition cụ thể |
| `checkpointId` | `checkpoint-0042` | Bản chụp state + source progress đã được xác nhận theo protocol |
| `eventTime` | `2026-11-29T10:04Z` | Thời điểm nghiệp vụ của sự kiện |
| `watermark` | `2026-11-29T10:05Z` | Ước lượng tiến độ event-time để xác định cửa sổ có thể hoàn tất |
| `windowStart/windowEnd` | `[10:00,10:05)` | Phạm vi gom nhóm theo thời gian |
| `ruleEpoch/configEpoch` | `rules-v3/cfg-19` | Bộ rule/config có hiệu lực cho phần dữ liệu |
| `outputVersion` | `window-c01-1000-v2` | Bản kết quả đã công bố/được correction |
| `sinkTransactionId` | `tx-...` | Hiệu lực commit ở sink cụ thể |

Gọi `Subscription.request(100)` của Java Flow hoặc nhận 100 event bằng Java Stream **không phải checkpoint**. Số record đã vào RAM cũng **không** chứng minh record đã được ghi bền vững.

### Ví dụ event đến lệch thứ tự

```text
offset 100 → eventTime 10:04 → window [10:00,10:05)
offset 101 → eventTime 10:01 → window [10:00,10:05)
offset 102 → eventTime 10:07 → window [10:05,10:10)
```

Nếu watermark qua 10:05 và window đầu đã xuất bản, một event đến muộn có thể yêu cầu **version mới/retraction** tùy allowed lateness. Manifest cho window nên chứa:

```text
windowKey = (customerId, windowStart, windowEnd)
timeZone/ruleEpoch
inputSourceRanges / checkpointId
watermarkAtEmission
lateEventPolicyVersion
outputVersion / updateKind (UPSERT, DELETE, RETRACT...)
resultSha256
```

### Không tự thay rule cho event cũ theo “current”

Giả sử rule-v2 được triển khai lúc 10:08, nhưng event có `eventTime=10:03` đến muộn. Tùy hợp đồng:
- Áp rule theo **event-time effective interval** → event 10:03 có thể dùng rule-v1.
- Áp rule theo **processing epoch** → event đến lúc 10:08 dùng rule-v2.
- Áp rule đóng băng theo **report window version** → phải dùng rule đã pin cho window.

Cả ba có thể xuất hiện trong hệ thống khác nhau, nhưng phải có **quy tắc chọn tường minh và ghi vào lineage**. Không lấy version “mới nhất” mà không hỏi chính sách.

### Retention và khả năng replay

Checkpoint lưu offset và state không đủ nếu source log đã hết retention, reference snapshot bị xóa hoặc rule JAR cũ không còn. Muốn bảo đảm backfill/tái hiện trong 90 ngày, phải giữ đủ **source + dependencies + code + config + metadata** tối thiểu 90 ngày theo chính sách phù hợp.

## 21. Phân tán: nhất quán phiên bản qua nhiều partition

Trong hệ phân tán, nguy cơ đáng kể là mỗi worker áp một phiên bản khác nhau trong cùng một report mà coordinator không phát hiện.

Ví dụ:

```text
Task A đọc partition 0:
  schema-v1, rule-v1, cfg-v1 → partialA

Task B đọc partition 1:
  schema-v1, rule-v2, cfg-v1 → partialB

Coordinator merge partialA + partialB:
  output có thể đúng cú pháp nhưng ngữ nghĩa pha trộn!
```

### Pin phiên bản trước khi chạy

Một job context được tạo ở đầu lượt xử lý:

```text
JobContext:
  jobId/runId
  inputSnapshotManifestId
  schemaFingerprint
  effectiveConfigDigest
  ruleArtifactDigest + ruleVersion
  implementationBuildDigest
  referenceSnapshotIds
  outputSchemaId + publicationPolicyVersion
```

Mỗi task/chunk ghi lại các dependency đã **thực sự sử dụng**. Coordinator chỉ chấp nhận partial vào cùng report nếu chúng tương thích với job context theo chính sách; nếu có planned migration giữa chừng, cần report version hoặc epoch rõ ràng.

### Phân vùng input phải phủ đúng toàn bộ phạm vi

Ví dụ ba chunk:

```text
C1: source ordinal [1, 101)
C2: source ordinal [101, 201)
C3: source ordinal [201, 301)
```

Khoảng nửa mở `[start,end)` dễ kiểm tra ghép nối: `end(C1)==start(C2)` và `end(C2)==start(C3)`. Nhưng nếu source có ordinal không liên tục hoặc nhiều partition, phải kiểm coverage theo **source semantics thực** chứ không ép tất cả khoảng vào dãy integer liên tiếp.

Với Kafka, theo dõi `(topicId,partition,startOffset,endOffsetExclusive)` và snapshot/epoch phù hợp. Với file, theo dõi byte ranges/record ordinals và parser boundary. Không suy byte offset từ `String.length()`; CSV multiline có physical line khác logical record.

### Rebalance và speculative attempts

Hai worker có thể nhận cùng partition/chunk trong lúc rescale hoặc retry:
- Cần **task/partition epoch** hoặc fencing token.
- Chỉ một owner/attempt được commit tại một thời điểm nếu sink yêu cầu.
- Partial của owner cũ phải bị từ chối sau khi epoch đã đổi.
- Coordinator lưu winner, input range, checksum và rule/config fingerprint.
- Việc worker hoàn thành nhanh hơn không quyết định ai đúng.

### Hot key và state locality

Nếu 80% record thuộc một `customerId`, một reducer có thể quá tải. Có thể dùng partial aggregate/salting nếu phép merge chính xác; nhưng schema/rule versions phải nhất quán và CDC revision vẫn cần quyền sở hữu/key ordering. Lưu metadata **partial aggregation stage** để biết output cuối được hợp nhất từ những range nào.

## 22. Thu thập version runtime và bảo vệ metadata

Ngay cả khi đã pin source/schema/rules, một build có thể chạy khác do runtime và phụ thuộc bên ngoài. Nên quyết định mức cần ghi theo rủi ro:

```text
application:
  gitCommit / gitTree
  artifactDigest / containerImageDigest
  dependencyLockDigest / SBOM reference
  javaVendorAndVersion
  parserCodecVersion
  os/architecture (khi ảnh hưởng kết quả)
  nativeLibraryVersions (nếu sử dụng)

runtime:
  jobStartTimeUtc
  executionConfigDigest
  effectiveFeatureFlagSnapshot
  timezone/locale/charset
  resourceLimits, partitionCount, chunkSize
  sourceConnectorVersion / sinkConnectorVersion
```

Không phải mọi thay đổi OS/CPU đều làm đổi kết quả, nhưng khi dùng floating-point, timezone database, native parsers hoặc phép tổng hợp không kết hợp, môi trường có thể ảnh hưởng reproducibility.

### Không dùng nhãn động thay cho artifact digest

`docker:image:latest`, `branch=main` hoặc `dependency=1.+` là **con trỏ có thể thay đổi**. Ghi image digest, git commit đầy đủ, resolved dependencies và rule artifact version được pin. Một lockfile chỉ ghi dependency chưa chắc đủ nếu artifact bị thay thế ở repository không đáng tin.

### Manifest phải tự có version schema

Nếu bản manifest thay đổi cấu trúc theo thời gian, thêm `manifestSchemaVersion` và migration reader. Không để một consumer cũ hiểu sai `inputRows` của manifest mới thành `acceptedRows`. Versioning của metadata chính là một phần của data lineage.

### Bảo mật và trách nhiệm của metadata

Manifest có thể tiết lộ:
- ID khách hàng, tên bucket/path, database/table nội bộ.
- Endpoint dịch vụ, tenant ID, rule nhạy cảm.
- Secret reference/version hoặc cấu trúc môi trường sản xuất.
- Thông tin lỗi chứa payload cá nhân.

Cần ACL, audit log, retention, encryption khi cần và lọc field phù hợp. **Không ghi password, access token hoặc private key**, kể cả dưới dạng hash dễ brute-force. Nếu cần chứng thực nguồn manifest, dùng chữ ký/HMAC/append-only ledger theo chính sách bảo mật; SHA-256 thông thường chỉ chứng minh byte integrity khi digest được giữ đáng tin cậy.

### Data lineage không cấp quyền đọc dữ liệu tự động

Một người được xem lineage graph không nhất thiết được phép tải raw Payment hoặc snapshot chứa PII. URL trong manifest cần được bảo vệ bằng authorization ở tầng storage/catalog, không đặt permanent presigned URL vào metadata được chia sẻ rộng.

## 23. Điều tra sai lệch: so hai manifest theo thứ tự có nguyên nhân

Khi hai báo cáo cùng ngày cho doanh thu khác nhau, không bắt đầu bằng suy đoán “Stream API xử lý không ổn”. Hãy so:

```text
(1) Input scope/snapshot/range/raw hash
     ↓
(2) Schema fingerprint + parser artifact
     ↓
(3) Effective config + semantic flags/timezone
     ↓
(4) Rule version/spec + code artifact
     ↓
(5) Reference snapshots/as-of join
     ↓
(6) Validation/filter/dedup/join counters
     ↓
(7) Per-key SUM/COUNT + record IDs
     ↓
(8) Output canonical hash + publication state
```

### Ví dụ hai manifest

```text
Manifest A:
  sourceCanonicalSha256 = SHA_A
  schemaSha256 = SCH_1
  configSha256 = CFG_1
  ruleSpecSha256 = RULE_1
  resultSha256 = OUT_A
  recordsRead=7, paid=6, filtered=1, total=185.50

Manifest B:
  sourceCanonicalSha256 = SHA_A
  schemaSha256 = SCH_1
  configSha256 = CFG_2
  ruleSpecSha256 = RULE_1
  resultSha256 = OUT_A
  recordsRead=7, paid=6, filtered=1, total=185.50
```

Kết luận có căn cứ: **input/schema/rule/output canonical không đổi**, config thay. Cần diff `CFG_1/CFG_2` để xác định chunk size/parallelism hay một biến khác; không khẳng định hai run giống hệt chỉ vì doanh thu bằng nhau.

Nếu `resultSha256` đổi trong khi tất cả input, schema, rule, config, reference và code digest **đều giống**, cần điều tra:
- Thứ tự output không deterministic (`HashMap` iteration, race).
- Canonicalizer hoặc runtime dependency chưa được pin.
- External I/O/cache trả kết quả không version.
- Side effect hoặc state từ lần chạy trước.
- Lỗi đồng bộ, số học hoặc thiếu source coverage.
- Những phụ thuộc chưa được ghi vào manifest.

### Kỹ thuật khoanh vùng

- Diff source ranges, object generations và raw bytes trước khi decode.
- Chạy parser cùng schema trên fixture nhỏ, so record envelopes.
- So validation/reject counts và error codes theo stage.
- Truy ngược một `customerId` sai: từ output → contributing event IDs/revisions → source locator.
- Dùng checksum theo chunk/per-key để tìm vùng sai nhanh.
- Nếu chỉ một partition sai, xem attempt/winner, version drift, hot key và checkpoint gap.
- Khi fix, tạo **reportVersion mới**, không làm mất bằng chứng bản cũ.

## 24. Ma trận kiểm thử phiên bản, lineage và reproducibility

| Ca | Thay đổi/tác động | Kỳ vọng |
|---|---|---|
| Input giữ nguyên, chạy lại | Cùng source/schema/config/rule | Digest canonical, per-key SUM/COUNT giống nhau |
| Đảo thứ tự List nhưng giữ ordinal | Cùng tập Payment | Digest source canonical và output giống ở ví dụ |
| Đổi một amount | e-02 20.50 → 21.50 | Source digest, c-01 SUM và output digest đổi |
| Đổi eventTime | e-02 time đổi | Source digest đổi; output summary có thể giữ nguyên nếu rule không dùng time |
| Đổi một customerId | e-02 c-01 → c-02 | Grand total có thể không đổi, per-key và output digest phải đổi |
| Đổi status PENDING → PAID | e-05 amount 999.00 | Rule output/COUNT đổi, source digest đổi |
| Đổi chunkSize 3 → 4 | Execution config | Config digest đổi, summary không đổi |
| Đổi rule PAID-only | Include status khác | Rule version/digest và expected output phải đổi |
| Đổi rule text nhưng code không đổi | Metadata drift | Test semantic/spec consistency, không tin chỉ nhãn |
| Đổi schema ID nhưng text không đổi | Alias/version rename | Manifest phản ánh identity; compatibility policy xem xét |
| Đổi schema field type | decimal → floating point | Schema digest đổi, kiểm precision/parse |
| Thêm field optional | Payment v2 | Reader compatibility test theo định dạng |
| Cột CSV đổi vị trí | Reader theo index | Test phát hiện parse sai và yêu cầu schema |
| Input có duplicate eventId | Hai record trong snapshot | Demo fail, không âm thầm cộng trùng |
| Cùng eventId khác payload | Conflict | Quarantine/fail theo contract, không giữ tùy ý |
| Decimal sai scale | `20.5` thay `20.50` | Validation fail theo demo |
| Input null field | `customerId=null` | Reject rõ, giữ source locator |
| Unicode canonical | NFC/NFD | Theo policy normalization hoặc digest phân biệt |
| Canonical delimiter collision | ID chứa `|` | Serializer phải escape/length-prefix; demo regex reject |
| File LF vs CRLF | Same semantic CSV | Raw bytes hash khác; normalized digest có thể giống |
| Hash object ETag | Storage multipart object | Không giả định ETag là SHA/MD5 |
| Reference snapshot đổi | Tier/FX bảng khác | Manifest pin version, as-of join kiểm lại |
| Temporal join overlap | Hai record valid cùng time | Báo cardinality violation |
| Config flag đổi giữa job | Chunk A/B khác epoch | Reject mixed partial hoặc chia report epoch |
| Code artifact đổi | Build v1 → v2 | Ghi artifact digest, chạy equivalence/acceptance tests |
| Source log retention hết | Replay offset không còn | Báo không thể tái hiện từ nguồn, không bịa thành công |
| Partial chunk retry | Hai attempts cùng chunk | Chọn đúng một winner, không double SUM |
| Hai chunk khác nhau same Stats | `SUM/COUNT` giống nhau | Giữ cả hai vì chunkId khác |
| Chunk ranges overlap | Mất completeness | Reconciliation FAIL trước publish |
| Chunk range thiếu | Gap | Không publish như báo cáo hoàn chỉnh |
| Sink commit xong mất ACK | Replay | Idempotent effect theo business ID |
| Output staging dở | Crash trước checksum | Không chuyển PUBLISHED |
| Manifest pointer race | Hai report versions publish | CAS/fencing theo backend |
| Streaming late event | Window đã công bố | Versioned correction theo policy |
| CDC change customer | rev1→rev2 | Retract cũ/add mới, update lineage |
| Hash đúng nhưng manifest bị sửa | Kẻ tấn công sửa cả hai | Integrity trust cần signatures/ACL |
| Secrets vào manifest | In config raw | Test redaction/quyền và chặn ghi |
| Re-run khác output cùng mọi digest | Nondeterministic/dependency thiếu | Báo lỗi, truy root cause; không giả vờ reproducible |
| Output số tiền bằng nhau nhưng ID khác | Hoán đổi đóng góp theo khách | Per-key + lineage tests phát hiện |
| Chỉ terminal `Stream.collect` thành công | Không có sink commit | Không được báo published |

### Test ở nhiều cấp

**Unit test:** canonicalization, schema/rule/config version parsing, SHA-256 byte encoding, validation, decimal precision, duplicate detection, mapper và expected manifest fields.

**Metamorphic/property test:** reorder input giữ ordinal; thay chunk size/parallelism; so kết quả per-key; cố thay field/bản ghi; test decoder canonical round-trip và escaping.

**Integration test:** versioned object store/registry, reference snapshot, staging/atomic publication, CAS/fencing, checkpoint, restore/replay, loss of response after commit.

**Governance/security test:** quyền truy cập manifest, retention, secret redaction, tamper detection, audit log và khả năng tái hiện khi một artifact đã hết hạn.

## 25. Chỉ số giám sát và cổng chất lượng trước publish

Metrics có thể chia thành bốn nhóm:

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| **Input coverage** | `sourceRecordsExpected/Read`, ranges, byte count | Có đọc đúng phạm vi không? |
| **Quality** | `parseRejected`, `validationRejected`, `duplicateCount`, `referenceMisses` | Có dữ liệu bị thiếu/lỗi hay conflict không? |
| **Processing** | `processedByRuleVersion`, `stageLatency`, `retryAttempts`, `inFlight` | Có version drift, lỗi hiệu năng hoặc retry không? |
| **Business reconciliation** | `PAID_COUNT`, per-key `SUM`, output rows, result digest | Kết quả số liệu có đúng không? |
| **Publication** | `stagedParts`, `validatedParts`, `committedManifestVersion` | Bản cuối đã publish an toàn chưa? |
| **Lineage completeness** | `missingSourceVersion`, `unknownRuleDigest`, `unversionedReferenceLookups` | Có dependency chưa được pin không? |

### Gating theo hợp đồng, không phải một ngưỡng tùy tiện

Ví dụ report tài chính có thể yêu cầu:
- 100% source ranges/chunks thuộc snapshot được xử lý hoặc được đánh dấu reject theo chính sách.
- Không có `UNKNOWN_SCHEMA`, `RULE_VERSION_MISMATCH` hoặc `JOIN_CARDINALITY_VIOLATION` chưa xử lý.
- `sum(groupCount)`, per-key totals và output checksum đối chiếu PASS.
- Tất cả partial cùng schema/config/rule/reference epoch được phép.
- Không có manifest staging bị coi là published.
- Artifact source/code/reference vẫn có thể truy cập trong retention được cam kết.

Một pipeline analytics không nhạy cảm có thể chấp nhận một tỷ lệ reject **theo policy phiên bản hóa**; phải ghi rõ denominator, phạm vi và lý do, không tự chọn ngưỡng “dưới 5% là ổn” cho mọi tình huống.

### Metric không thay thế dữ liệu gốc

Nhiều checksum/digest và counters giống nhau vẫn có thể bỏ qua một vấn đề nếu schema đánh giá thiếu field quan trọng hoặc có một sự kiện sai đóng góp và một sự kiện khác bù đúng amount. Cần truy xuất record-level provenance/ledger với quyền phù hợp để điều tra.

### Cảnh báo và nguồn bằng chứng

Alert có thể kích hoạt khi:
- Version không thuộc tập được phê duyệt.
- Source/manifest checksum mismatch.
- Có partition không tiến triển hoặc checkpoint chậm.
- Một chunk có nhiều “winner” hoặc fencing thất bại.
- Output fingerprint đổi khi input/dependency identity được cho là giống hệt.
- Số duplicate/validation error tăng bất thường.
- Canonicalizer mới phát output khác golden fixtures.

Alert nên liên kết tới `runId`, `manifestId`, `jobVersion`, stage và error code; không đẩy toàn bộ Payment chứa PII vào metric labels.

## 26. Quy trình xây dựng lineage thực tế theo từng bước

1. **Định nghĩa output contract trước:** số liệu nào được công bố, group keys, đơn vị tiền tệ, độ chính xác, time window, thứ tự và update/retraction semantics.
2. **Phân loại dependency:** raw source, schema/parser, rule, config, code/dependencies, reference, sink schema và publication policy.
3. **Chốt namespace và format của từng version:** `sourceId + generation`, `schema subject/version`, `ruleId/version`, `configDigest`, `artifact digest`.
4. **Pin source snapshot hoặc offset ranges:** đủ retention và source incarnation/partition IDs; không đọc “latest” trong một run cần tái hiện.
5. **Pin các bộ rule/config/reference có hiệu lực:** bao gồm dynamic flags, temporal joins và code artifact.
6. **Định nghĩa canonical serialization:** field order, encoding, newline, null, numeric/timezone, delimiter escaping, version; phân biệt raw vs normalized hash.
7. **Gắn lineage envelope:** source locator, schema/rule/config ID, event/revision ID ở ranh giới ingest/normalize.
8. **Tách error/filtered/duplicate khỏi accepted:** giữ metrics và error records để không nhầm 0 output với lỗi.
9. **Thiết kế partial aggregate + manifest:** chunk ID/ranges, worker attempt, content checksum, count, SUM, dependency digest.
10. **Ngăn mixed-version merge:** coordinator xác minh mọi partial tương thích với job context và ownership.
11. **Đối soát độc lập:** source coverage, per-key SUM/COUNT, count theo stage, numeric precision, record IDs và expected schema.
12. **Ghi output staging bất biến:** file/schema version và checksum; không cho reader coi staging là published.
13. **Publish bằng commit protocol phù hợp storage:** transaction/CAS/manifest pointer/fencing, idempotent retry.
14. **Gắn lifecycle/retention:** giữ input, reference và code trong thời gian tái hiện cần thiết; kiểm tra quyền truy cập.
15. **Kiểm thử fault injection:** crash trước/giữa/sau sink commit, source replay, retry cùng chunk, rescale, late events.
16. **Điều tra khi lệch:** diff manifest theo input→schema→config→rule→reference→output; tạo report version mới khi sửa lỗi.
17. **Không tự nhận STEP QA khác:** bước tạo Markdown và đánh dấu `WRITTEN` chỉ là trạng thái soạn file; kiểm tra học thuật/publish là công đoạn sau theo quy trình.

### Checklist manifest tối thiểu cho một báo cáo đã publish

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Đã đọc dữ liệu nào? | Source snapshot/version + ranges + raw/normalized digest được phân biệt |
| Schema thực sự là gì? | Schema ID/fingerprint + parser/codec version |
| Rule/config nào có hiệu lực? | Effective config digest + rule version/artifact |
| Có dùng bảng tham chiếu không? | Reference snapshot + as-of policy hoặc `NONE` |
| Code nào thực thi? | Commit/build artifact digest + dependencies quan trọng |
| Đủ dữ liệu chưa? | Coverage/quality counters, chunk manifest và checksum |
| Kết quả số liệu đúng chưa? | Per-key SUM/COUNT + independent oracle/acceptance tests |
| Ai được commit? | Winner/fencing/transaction record |
| Đầu ra có phiên bản không? | Output schema, report version, result checksum |
| Đã công bố an toàn chưa? | Committed manifest + pointer version/published state |
| Có replay được không? | Retention/raw source/reference/rule artifact/offset |
| Có bảo vệ metadata không? | ACL, secret redaction, integrity/audit policy |

## 27. Các anti-pattern thường gặp và cách sửa

### 27.1. Chỉ lưu đường dẫn hoặc tên file

**Sai:** `source="payments.csv"`. File có thể bị ghi đè.

**Sửa:** ghi `sourceId, object generation/snapshotId, raw byte checksum, size, source range` và giữ bản nguồn bất biến trong retention.

### 27.2. Chỉ lưu `gitBranch=main`

**Sai:** branch có thể trỏ sang commit khác.

**Sửa:** pin commit/build artifact digest, dependency lock, rule artifact và runtime quan trọng.

### 27.3. Dùng `config=prod.yml`

**Sai:** overrides, environment variables, feature flags có thể khác.

**Sửa:** snapshot effective config (không chứa bí mật) và digest; giữ secret references/version dưới ACL.

### 27.4. Lấy `current` reference khi replay

**Sai:** khách đã đổi tier hoặc tỷ giá mới được dùng cho event cũ.

**Sửa:** reference snapshot/as-of join với effective interval và version được pin; lỗi missing/overlap phải rõ.

### 27.5. Gộp mọi bản ghi trùng bằng Set

**Sai:** Java `equals/hashCode` không nhất thiết cùng business ID/revision; một correction hợp lệ có thể bị bỏ hoặc bị cộng hai lần.

**Sửa:** ledger theo business key, revision/state transition, conflict detection và idempotent sink.

### 27.6. Hash output mà không định nghĩa canonicalizer

**Sai:** `HashMap` iteration order, locale, CRLF và decimal formatting khiến cùng kết quả logic có digest khác.

**Sửa:** canonical schema/order/encoding/number/time/normalization + canonicalizer version, golden fixtures.

### 27.7. Coi hash schema/rule text là hash binary

**Sai:** code triển khai có thể không khớp tài liệu.

**Sửa:** ghi **cả spec fingerprint và artifact digest/build provenance**, kiểm acceptance tests.

### 27.8. Merge partial theo output values

**Sai:** hai chunk khác nhau có cùng `Stats` có thể bị loại, cùng chunk retry có thể bị tính hai lần.

**Sửa:** logical chunkId, source range, attemptId, fencing/winner và manifest.

### 27.9. Dùng result digest làm bằng chứng đầy đủ input

**Sai:** mất một giao dịch 10.00 và cộng trùng giao dịch 10.00 khác có thể giữ grand total.

**Sửa:** source coverage, per-group stats, event IDs/provenance, validation/filter/duplicate counters.

### 27.10. Gọi `PUBLISHED` ngay khi write thành công

**Sai:** có thể còn partial thiếu, checksum lỗi hoặc response mất sau commit.

**Sửa:** staged → reconciled → committed manifest → published pointer; retry idempotent theo report version.

### 27.11. Dùng clock của job làm event time

**Sai:** backfill/replay đổi ngày/cửa sổ khi chạy lại.

**Sửa:** lưu eventTime gốc, timezone, watermark/lateness policy và rule effective interval.

### 27.12. Đưa secret/PII vào manifest rồi chỉ băm

**Sai:** có thể lộ thông tin hoặc bị đoán từ hash.

**Sửa:** redact và phân quyền, lưu secret reference/version, tách nội dung nhạy cảm khỏi metadata rộng quyền.

## 28. Bài tập vận dụng

**Bài 1 — Phân loại phiên bản.** Cho các trường `sourceUri`, `sourceVersionId`, `rawSha256`, `schemaId`, `featureFlagVersion`, `ruleVersion`, `jarSha256`, `referenceSnapshot` và `reportVersion`. Phân chúng thành sáu trục dependency và hai trục run/output; giải thích cái nào có thể thay đổi khi chỉ retry worker.

**Bài 2 — Chạy ví dụ Java 17.** Chạy `ProcessingLineageExample`, kiểm `SUM/COUNT` 185.50/6. Thay `chunkSize=3` thành 1, 2, 4 và 7, ghi các config digest khác nhau, chứng minh output canonical giữ nguyên. Với một đầu vào rất lớn, cần bổ sung giới hạn bộ nhớ/partial state nào?

**Bài 3 — Đổi amount.** Thay e-02 amount từ `20.50` thành `21.50`. Dự đoán source digest, result digest, `SUM(c-01)` và overall SUM; những digest schema/config/rule nào **không cần đổi**?

**Bài 4 — Đổi trường không ảnh hưởng aggregate.** Thay eventTime e-02 từ 10:02 thành 10:03 (không đổi status, amount, customer). Giải thích vì sao `canonicalSourceSha256` đổi nhưng `resultSha256` trong rule mẫu có thể giữ nguyên. Nếu rule chuyển sang tumbling windows, điều kiện nào khiến kết quả thay đổi?

**Bài 5 — Nhầm raw và canonical hash.** Có hai CSV chứa cùng record nhưng một file LF, một file CRLF. Hash raw bytes khác; giải thích điều kiện khiến normalized digest giống. Đề xuất metadata cần ghi để không làm mất bằng chứng file nào đã đọc.

**Bài 6 — Delimiter collision.** Nếu cho phép eventId chứa `|`, hãy chứng minh hai bộ field khác nhau có thể tạo cùng chuỗi canonical bằng phép nối `|`. Thiết kế escaping hoặc length-prefix theo UTF-8, thêm test round-trip và cập nhật `canonicalizerVersion`.

**Bài 7 — Schema migration.** Payment v2 đổi `amountUsd` thành `amount` + `currency`. Viết migration rule v1→v2 và compatibility tests, xử lý dữ liệu USD/VND. Vì sao chỉ đổi tên schema không đủ?

**Bài 8 — Rule effective time.** Rule-v2 bắt đầu hiệu lực 01/12/2026. Một eventTime=29/11 được replay vào 03/12. Chọn rule theo event time và theo processing time, phân tích output khác nhau; ghi policy trong manifest.

**Bài 9 — Feature flag drift.** Partition A bật `includeRefunded=false`, B bật true trong cùng report. Thiết kế cơ chế pin config epoch, từ chối mixed partial và chạy migration tạo version mới khi thật sự cần đổi rule.

**Bài 10 — Reference temporal join.** Customer c-01 GOLD đến 20/11, SILVER từ 20/11. Payment có eventTime 29/11 nhưng job replay ngày 15/12 sau khi dimension đổi lại GOLD. Chọn tier đúng và metadata cần giữ; thêm test dimension interval overlap.

**Bài 11 — CDC correction.** Payment p-01 rev1 có 100 USD cho c-01, rev2 có 120 USD cho c-02, rev2 được replay. Tính retraction/add và COUNT per key; thiết kế idempotent key, latest revision store và lineage before/after.

**Bài 12 — Hai chunk same Stats.** Hai chunk khác nhau cùng `SUM=200,COUNT=5`. Một chunk chạy lại hai attempt. Vì sao dùng `Set<Stats>` sẽ làm thiếu doanh thu nhưng cộng mọi partial sẽ nhân đôi? Thiết kế chunk manifest và winner/fencing.

**Bài 13 — Thử nghiệm publish crash.** Viết timeline: crash khi staged file được 70%, crash sau checksum trước manifest, crash sau publish trước response. Với mỗi mốc, xác định trạng thái durable, điều kiện retry và đường khôi phục.

**Bài 14 — Streaming checkpoint.** Partition có offsets 40,41,42; sink đã commit 40/42 nhưng 41 còn pending. `nextOffset` nào an toàn để checkpoint nếu không có durable handoff khác? Sau 41 commit thì sao? Vì sao việc nhận `onNext` hoặc `request(n)` không thay câu trả lời?

**Bài 15 — Reproducibility investigation.** Hai manifest khác `configSha256` và `resultSha256`, cùng `source/schema/rule/artifact`. Lập trình tự điều tra config semantic, nondeterministic ordering, reference snapshot bị thiếu và numeric precision; đưa bằng chứng cần thu thập.

**Bài 16 — Retention và bảo mật.** Quy định cần replay trong 180 ngày nhưng source log retention 30 ngày và rule JAR cũ bị xóa sau 60 ngày. Đề xuất retention plan, ACL, artifact mirror, secret-reference policy và cách trả lời trung thực khi thiếu dependency nên không thể tái hiện.

**Bài 17 — Ma trận quality.** Với 10.000 input gồm 100 parse errors, 50 validation errors trong số parsed, 200 duplicate deliveries trong số validated, 900 PENDING trong số unique: tính `recordsParsed`, `recordsValidated`, `uniqueEvents` và `acceptedPaid` theo giả định chỉ có PAID/PENDING; viết bất biến group count, thêm trường hợp join fan-out khiến bất biến phải đổi.

**Bài 18 — Thiết kế tổng hợp.** Xây pipeline `read → parse → validate → normalize → dedup → enrich → groupBy → publish` cho `DATA_PROCESSING`. Tạo manifest schema, source/chunk lineage envelope, effective config snapshot, schema/rule/reference versions, canonicalizer, error side output, per-key SUM/COUNT, checkpoint policy và publication state machine. Mô tả cách tái chạy cùng một snapshot để chứng minh report mới có cùng canonical digest khi mọi dependency đã pin.

### Ghi nhớ

**Một kết quả chỉ có thể được đối soát và tái hiện đáng tin khi biết chính xác phiên bản của nguồn, lược đồ, cấu hình, quy tắc, mã thực thi và dữ liệu tham chiếu đã tạo ra nó.** `runId` mô tả một lượt chạy; `sourceVersion` mô tả input; `ruleVersion` mô tả ý nghĩa xử lý; `outputVersion` mô tả bản được công bố. SHA-256 chỉ có ý nghĩa khi đã định nghĩa **đúng bytes được hash**, canonicalization và nơi giữ digest đáng tin cậy. Trong `DATA_PROCESSING`, hãy bảo toàn provenance qua filter/join/aggregation, ghi đủ coverage và `SUM/COUNT` theo khóa, chống trùng khi retry và chỉ publish sau reconciliation. **Manifest là bằng chứng kỹ thuật của một pipeline đã kiểm chứng, không phải vật thay thế dữ liệu nguồn, checkpoint, idempotent sink hay kiểm toán bảo mật.**
