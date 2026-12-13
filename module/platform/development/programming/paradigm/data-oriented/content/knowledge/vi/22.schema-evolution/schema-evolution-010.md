# Lưu dấu nguồn gốc và xác minh kết quả di trú

Trong chương **Tiến hóa lược đồ** của **Data-Oriented Programming (DOP)**, thay đổi schema không đơn thuần là đổi tên cột hoặc chuyển JSON từ phiên bản 1 sang phiên bản 2. Khi hệ thống thật đang lưu hàng triệu bản ghi, di trú (*migration*) còn đặt ra hai câu hỏi quan trọng:

1. **Giá trị mới đến từ đâu?** Nó được lấy từ bản ghi nguồn nào, phiên bản schema nào, quy tắc chuyển đổi nào, bảng tra cứu nào và đợt chạy nào?
2. **Làm sao chứng minh dữ liệu mới đúng?** Có đủ bản ghi không, có bị lặp hoặc mất quan hệ không, mọi giá trị đã chuyển đúng đơn vị và ý nghĩa nghiệp vụ chưa, và có thể kiểm tra lại sau vài tháng không?

Nếu chỉ ghi dữ liệu đích rồi đánh dấu “migration thành công”, ta có thể phát hiện quá muộn rằng trường `currency` đã được đoán sai, các sự kiện có cùng ID bị ghi đè, hoặc một phần batch bị bỏ qua sau khi worker chết. Khi đó không biết bản ghi đích nào đến từ nguồn nào, việc sửa lỗi và khôi phục có thể rất tốn kém.

**Lưu dấu nguồn gốc dữ liệu** (*provenance* hoặc *data lineage*) cung cấp bằng chứng về đường đi của dữ liệu. **Xác minh kết quả di trú** (*migration verification/reconciliation*) kiểm tra kết quả dựa trên các bất biến và nguồn chứng cứ độc lập. Hai việc bổ trợ nhau: provenance giúp trả lời “vì sao và từ đâu”, còn verification trả lời “đã chuyển đúng và đầy đủ chưa”.

Bài học thuộc module `DATA_ORIENTED_PROGRAMMING`: biểu diễn hợp đồng tường minh, giảm trạng thái biến đổi khó kiểm soát và tách xử lý khỏi mô hình dữ liệu; đồng thời xét hiệu năng theo cách bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD khi phù hợp. Ví dụ trọng tâm sử dụng **TypeScript/Node.js**, kèm SQL minh họa và quy trình triển khai cho hệ thống đang chạy. Các con số minh họa không được coi là số đo production.

**Sau bài học**, bạn có thể: thiết kế manifest của một lần di trú; giữ lineage ở cấp lần chạy, bản ghi và trường; đóng băng phiên bản nguồn, code và dữ liệu tra cứu; định nghĩa bất biến về số lượng, định danh, nội dung và quan hệ; thực hiện đối soát độc lập với thuật toán chuyển đổi; xử lý batch, retry, CDC, cutover và rollback; quản lý kiểm toán, bảo mật, retention và hiệu năng.

## 1. Di trú đúng là một biến đổi có bằng chứng

Xét phép di trú từ schema `S1` sang `S2`. Một cách diễn đạt đơn giản:

\[
T_{v,r}:S_1\longrightarrow S_2
\]

Trong đó `v` là **phiên bản quy tắc chuyển đổi**, `r` là **ảnh chụp của dữ liệu tham chiếu** (mapping, danh mục, tỷ giá, timezone rules hoặc cấu hình nghiệp vụ) được dùng ở lần chạy đó.

Với một bản ghi nguồn `x`, phép biến đổi tạo:

\[
y = T_{v,r}(x).
\]

Muốn có thể kiểm tra lại, hệ thống cần lưu đủ bằng chứng để xác định:

- `x` thuộc nguồn, snapshot và schema version nào;
- `T` cụ thể là version/commit/artifact nào;
- `r` là bản tra cứu bất biến nào;
- `y` được ghi vào target nào, bằng key nào;
- lần chạy (`runId`), thời điểm và kết quả kiểm chứng là gì;
- nếu `x` bị bỏ, gộp hoặc tách, quyết định đó được ghi theo hợp đồng nào.

```mermaid
flowchart TD
    S["Source snapshot S1"] --> T["Transform version T"]
    R["Reference-data snapshot R"] --> T
    T --> O["Staging target S2"]
    S --> L["Provenance / lineage"]
    R --> L
    T --> L
    O --> L
    S --> V["Independent reconciliation"]
    O --> V
    L --> V
    V -->|"PASS"| C["Cutover / commit"]
    V -->|"FAIL"| F["Quarantine / sửa / chạy lại"]
```

**Di trú thành công** không chỉ là không có exception. Nó đòi hoàn thành đúng phạm vi, giữ các bất biến đã công bố, xác minh được dữ liệu và có quyết định vận hành rõ ràng trước khi ứng dụng chuyển sang schema mới.

## 2. Phân biệt provenance, lineage, audit log và verification

Các khái niệm liên quan nhưng không hoán đổi cho nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| **Provenance** | Bản ghi hoặc field này có nguồn gốc gì? | `price.currency` lấy từ rule `currency-rule-17` |
| **Lineage** | Dữ liệu đã đi qua những phép biến đổi và kho nào? | Source V1 → normalize → enrich → target V2 |
| **Migration manifest** | Đợt chạy nào, với input/code/rules phiên bản nào? | `run-2026-12-a`, source snapshot, code digest |
| **Audit log** | Ai làm gì, lúc nào, với quyết định/trạng thái nào? | Operator phê duyệt cutover, thời điểm ghi |
| **Verification** | Kết quả có đúng các bất biến cần thiết không? | Không thiếu ID, tổng số tiền theo đơn vị đúng |
| **Monitoring** | Trong khi chạy và sau cutover có phát sinh vấn đề không? | Backfill lag, mismatch, dead-letter count |

Một nhật ký kiểu “worker X chạy vào 10:00 và thành công” không thể thay lineage cấp bản ghi. Ngược lại, một `sourceId` trong target không chứng minh toàn bộ tập dữ liệu đã được di trú. **Hai cấp bằng chứng phải cùng tồn tại**.

Provenance không phải một cách bảo đảm dữ liệu nguồn tự động đúng. Nếu nguồn đã mang đơn vị tiền tệ sai hoặc mapping được phê duyệt sai, lineage có thể giúp xác định nguyên nhân, nhưng kết quả vẫn sai nghiệp vụ. **Bằng chứng nguồn gốc và bằng chứng tính đúng là hai lớp khác nhau.**

## 3. Chọn độ hạt của dấu nguồn gốc

Không nhất thiết mỗi byte output đều cần một trace riêng. Có thể chọn các cấp:

### Cấp lần chạy (run-level)

Một manifest ghi `runId`, phạm vi dữ liệu, snapshot nguồn, phiên bản transform, quy tắc tham chiếu, thời điểm bắt đầu/kết thúc và kết quả kiểm tra.

### Cấp batch/chunk

Ghi `chunkId`, dải key/snapshot cursor, số bản ghi đọc/ghi/loại, checksum/fingerprint, retry và checkpoint. Hữu ích để tiếp tục từ đoạn lỗi và khoanh vùng mismatch.

### Cấp bản ghi (row-level)

Ghi quan hệ `sourceSystem + sourceRecordId → targetSystem + targetRecordId`, phiên bản schema, hash/fingerprint và tình trạng `MIGRATED`/`REJECTED`. Khi thay đổi 1→N hay N→1 cần một bảng cạnh nhiều-một/nhiều-nhiều, không thể dùng đúng một `sourceId` trong target.

### Cấp trường (field-level)

Ghi những trường rủi ro cao: `target.currency` đến từ quy tắc nào, `target.total` tổng hợp từ các cột nào, `target.timestampUtc` phụ thuộc phiên bản timezone rule nào. Không cần lưu một bản sao mọi giá trị nếu mapping và phiên bản có thể tra cứu bền vững.

| Cấp | Chi phí lưu/quan sát | Khi đặc biệt có ích |
|---|---|---|
| Run | Thấp | Vận hành, tái lập pipeline |
| Batch | Trung bình | Retry, checkpoint, đối soát incremental |
| Row | Có thể lớn | Điều tra bản ghi lỗi, bằng chứng đầy đủ |
| Field | Có thể rất lớn | Enrichment, nguồn ghép nhiều nơi, quy định kiểm toán |

**Chọn theo rủi ro và yêu cầu truy vết.** Với một triệu bản ghi đơn giản, lưu một manifest cộng cạnh row-level và field mapping chuẩn có thể hợp lý hơn lưu 30 trace cho mọi field. Với dữ liệu tài chính hoặc pháp lý, độ hạt và thời hạn retention có thể phải chi tiết hơn.

## 4. Một đồ thị lineage chứ không chỉ một ID nguồn

Với phép chuyển 1→1, một record target có thể tham chiếu một record source. Nhưng schema evolution thường phức tạp hơn:

```text
Case 1: Đổi cấu trúc 1 → 1
  LegacyOrder#A  ──convert──> OrderV2#A

Case 2: Tách 1 → N
  LegacyUser#B   ──split───> Profile#B
                  └────────> Preferences#B

Case 3: Hợp nhất N → 1
  Invoice#C ─┐
  Payment#P ─┼──join/aggregate──> Settlement#S
  Refund#R  ─┘
```

Tư duy graph:

- **Node** đại diện nguồn, target, schema version, snapshot, transform artifact hoặc reference-data snapshot.
- **Edge** đại diện phép đọc, lọc, chuẩn hóa, join, tách, gộp, copy hoặc quyết định bỏ bản ghi.
- **Metadata trên edge** có thể là `runId`, quy tắc, transformVersion, phạm vi và chất lượng dữ liệu.

Nếu một target được tạo từ ba nguồn, chỉ lưu một `sourceId` sẽ bỏ mất hai nguồn còn lại. Nếu một nguồn bị tách thành hai target, chỉ lưu `targetId` cuối cũng không phản ánh toàn bộ phép biến đổi.

**Không dùng offset vật lý thay cho ID có nghĩa lâu dài.** Trong ECS/chunk hoặc mảng SoA, entity có thể chuyển vị trí sau compaction. Lineage cần persistent ID và ánh xạ rõ từ ID logic sang slot runtime của lần lưu/tải, không coi dense index là danh tính bền vững.

## 5. Ví dụ xuyên suốt: bổ sung tiền tệ vào trường giá

Hệ thống cũ lưu bản ghi giá:

```ts
type LegacyPriceV1 = Readonly<{
  schemaVersion: 1;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  amountMinor: number;
  capturedAtMs: number;
}>;
```

`amountMinor` là **số nguyên theo đơn vị nhỏ nhất của loại tiền tại thời điểm bản ghi được tạo**. Nhưng schema V1 lại **không lưu mã tiền tệ**. Schema V2 muốn có:

```ts
type Money = Readonly<{
  currency: "VND" | "USD";
  minorUnits: number;
}>;

type PriceV2 = Readonly<{
  schemaVersion: 2;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  capturedAtMs: number;
  price: Money;
  provenance: Readonly<{
    sourceSchemaVersion: 1;
    sourceSnapshotId: string;
    sourceDigest: string;
    migrationRunId: string;
    transformVersion: string;
    ruleSnapshotId: string;
    currencyRuleId: string;
  }>;
}>;
```

**Không thể suy ra `currency` chỉ từ `amountMinor`.** Số 5.000 không có nghĩa rõ nếu không biết đây là 5.000 đồng hay 5.000 đơn vị nhỏ nhất của USD. Nếu một cửa hàng từng đổi loại tiền theo thời gian, thậm chí tra `tenantId → currency hiện tại` cũng có thể sai cho bản ghi lịch sử.

Ví dụ này yêu cầu một **ảnh chụp quy tắc tiền tệ theo thời gian hiệu lực**, được kiểm tra độc lập với phép di trú. Không có rule đúng, bản ghi phải được cách ly hoặc đợi bổ sung dữ liệu; **không tự gán mặc định** để làm cho đối soát “đủ số lượng”.

### Bảng mapping field

| Target V2 | Nguồn | Phép biến đổi | Bằng chứng |
|---|---|---|---|
| `sourceSystem` | `V1.sourceSystem` | Copy có validation | Source key |
| `recordId` | `V1.recordId` | Copy có validation | Source key |
| `tenantId` | `V1.tenantId` | Copy | V1 snapshot |
| `capturedAtMs` | `V1.capturedAtMs` | Copy, giữ epoch UTC ms | V1 snapshot |
| `price.minorUnits` | `V1.amountMinor` | Copy **không đổi số** | Fingerprint V1 |
| `price.currency` | Rule khớp tenant **và thời điểm** | Enrichment, không đoán | Rule ID + rule snapshot |
| `provenance.*` | Run manifest, source và rules | Gắn nguồn gốc | Run ID, version, digest |

**Quan trọng:** đây là thao tác **gắn mã tiền tệ**, không phải đổi tỷ giá. Nếu yêu cầu chuyển VND sang USD, phải có nguồn tỷ giá, ngày hiệu lực và quy tắc làm tròn riêng, và điều kiện đối soát cũng phải thay đổi.

## 6. Chứng cứ tối thiểu của một lần chạy

Một `migration manifest` nên lưu:

| Trường | Ý nghĩa |
|---|---|
| `runId` | Định danh duy nhất đợt chạy |
| `migrationName`, `transformVersion` | Chương trình/quy tắc đã dùng |
| `codeDigest` | Digest của artifact hoặc commit được triển khai |
| `sourceSchemaVersion`, `targetSchemaVersion` | Hai hợp đồng dữ liệu |
| `sourceSnapshotId`, `sourceWatermark` | Tập nguồn nhất quán được xử lý |
| `referenceSnapshotId`, `referenceDigest` | Mapping/lookup bất biến |
| `selectionPredicate` hoặc `range` | Phạm vi được phép di trú |
| `startedAt`, `finishedAt` | Thời gian thực thi (khác event timestamp) |
| `sourceCount`, `targetCount`, `rejectedCount` | Tài liệu đối soát |
| `verificationReportId`, `status` | Bằng chứng PASS/FAIL, người phê duyệt |
| `operator/actor` | Ai hoặc hệ tự động nào kích hoạt, nếu cần |

Không nên chỉ giữ text `"main"` hay `"latest-rules"`: các nhãn có thể trỏ tới phiên bản khác trong tương lai. **Định danh bất biến** (artifact digest, snapshot ID/version được bảo vệ) cần được lưu cùng run.

**Hai đồng hồ khác nhau:** `capturedAtMs` thuộc dữ liệu nghiệp vụ nguồn; `startedAt/finishedAt` là thời điểm job xử lý. Không ghi đè event timestamp của bản ghi để “đánh dấu đã di trú”, vì nó đổi ngữ nghĩa dữ liệu.

### Trạng thái run gợi ý

```text
PLANNED
  → SNAPSHOT_READY
  → BACKFILLING
  → VERIFYING
  → VERIFIED
  → CUTOVER
  → COMPLETED

Lỗi ở bước bất kỳ → FAILED / QUARANTINED / ROLLED_BACK
```

Từ `BACKFILLING` sang `VERIFIED` phải là **chuyển trạng thái có điều kiện**: tất cả chunk cần thiết đã commit, không còn lỗi bắt buộc, báo cáo đối soát hợp lệ và những nguồn tham chiếu đã được giữ cố định.

## 7. Snapshot và tính tái lập là một phần của provenance

Muốn chạy lại và có cùng kết quả, không đủ để giữ source ID. Cần biết **phiên bản dữ liệu tại thời điểm chạy**.

Giả sử bản ghi `order-7` được sửa sau khi migration khởi động. Nếu worker A đọc phiên bản cũ còn worker B đọc phiên bản mới, một `sourceCount` bằng nhau chưa chứng minh hai phía nói về cùng dữ liệu. Một snapshot/transaction isolation phù hợp, versioned export hoặc checkpoint+CDC có thứ tự sẽ giúp xác định ranh giới nguồn.

Một transform lý tưởng là **hàm xác định**:

\[
y=T(x,\ \text{ruleSnapshot},\ \text{transformVersion}).
\]

Không đưa các yếu tố thay đổi ngầm vào kết quả:

- `Date.now()` được dùng làm event time mà không có hợp đồng;
- gọi API tỷ giá “mới nhất” trong từng vòng lặp;
- thứ tự duyệt `Map`/database không được chỉ định nhưng tác động đến output;
- số ngẫu nhiên không có seed;
- quy tắc timezone và thư viện phụ thuộc vào phiên bản môi trường không được ghi nhận.

Nếu cần tạo `migratedAt`, ghi vào **metadata của run** hoặc trường audit riêng. Không dùng nó thay timestamp nghiệp vụ.

### Source hash không tự tạo snapshot

Digest giúp phát hiện thay đổi **so với bytes được băm**, nhưng nếu source record biến đổi mà job chỉ băm sau khi đọc dữ liệu mới thì digest vẫn “đúng” với bản mới đó. Cần kết hợp hash với **snapshot identity, isolation và manifest**. Cũng cần phân biệt hash của raw wire bytes với hash của một cấu trúc **đã chuẩn hóa**; hai giá trị có phạm vi chứng minh khác nhau.

## 8. Thiết kế xác minh nhiều lớp, không chỉ đếm hàng

Một đợt di trú đáng tin cần kiểm tra theo nhiều cấp:

| Lớp | Bất biến quan trọng | Lỗi được phát hiện |
|---|---|---|
| **Coverage** | Mọi nguồn thuộc scope được xử lý hoặc được liệt kê là rejected | Bỏ sót chunk, sai cursor |
| **Uniqueness** | Source key không bị lặp ngoài hợp đồng | Retry ghi duplicate |
| **Cardinality** | 1→1: đúng một target trên mỗi source hợp lệ | Mất/thừa hàng |
| **Structural** | Target đúng schema V2, field bắt buộc và kiểu | Bản ghi thiếu currency |
| **Semantic** | Giá trị giữ nguyên đúng nghĩa hoặc được đổi theo rule | Sai currency, đơn vị, timezone |
| **Referential** | Khóa ngoại và quan hệ entity còn hợp lệ | Orphan, mapping ID sai |
| **Aggregates** | Tổng theo **cùng đơn vị**, group và thời điểm | Sai số, mất nhóm |
| **Provenance** | Mọi target truy được source, code và rule snapshot | Không tái lập được |
| **Operational** | Checkpoint, CDC, cutover, retry không làm hỏng kết quả | Dual-write divergence |

Nếu 100 nguồn được chuyển thành 100 target, chưa chắc đúng. Có thể một nguồn bị nhân đôi và một nguồn khác mất; tổng số hàng vẫn 100. Nếu tổng tiền trước và sau bằng nhau, hai giao dịch có thể bị đổi giá trị cho nhau; tổng vẫn giữ nguyên. Vì thế **row count và aggregate chỉ là kiểm tra hỗ trợ**.

### Phải tính đúng cardinality của phép biến đổi

Với phép 1→1 trong ví dụ giá, `targetCount = validSourceCount` là hợp đồng phù hợp. Nhưng nếu tách một bản ghi thành hai loại output, hoặc gộp nhiều nguồn vào một target, **không được dùng tiêu chí bằng số hàng**. Cần một mô tả `expectedEdges` và các bất biến theo key/quan hệ tương ứng.

## 9. TypeScript: mô hình nguồn, rules và context bất biến

Các đoạn code từ mục này tới mục 12 tạo thành **một module TypeScript Node.js**. Ví dụ ưu tiên tính kiểm chứng, dùng `node:crypto` để sinh fingerprint và `node:assert/strict` trong kiểm thử. Dữ liệu nguồn được coi là `unknown` tại ranh giới, sau validation mới chuyển thành `LegacyPriceV1`.

```ts
import { createHash } from "node:crypto";
import assert from "node:assert/strict";

type Currency = "VND" | "USD";

type LegacyPriceV1 = Readonly<{
  schemaVersion: 1;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  amountMinor: number;
  capturedAtMs: number;
}>;

type CurrencyRule = Readonly<{
  ruleId: string;
  tenantId: string;
  currency: Currency;
  validFromMs: number; // Inclusive.
  validUntilMs: number | null; // Exclusive; null = không giới hạn.
}>;

type RuleSnapshot = Readonly<{
  snapshotId: string;
  rules: ReadonlyArray<CurrencyRule>;
}>;

type RunContext = Readonly<{
  runId: string;
  sourceSnapshotId: string;
  ruleSnapshotId: string;
  transformVersion: "price-v1-to-v2@1";
}>;

type PriceV2 = Readonly<{
  schemaVersion: 2;
  sourceSystem: string;
  recordId: string;
  tenantId: string;
  capturedAtMs: number;
  price: Readonly<{
    minorUnits: number;
    currency: Currency;
  }>;
  provenance: Readonly<{
    sourceSchemaVersion: 1;
    sourceSnapshotId: string;
    sourceDigest: string;
    migrationRunId: string;
    transformVersion: string;
    ruleSnapshotId: string;
    currencyRuleId: string;
  }>;
}>;

const TOKEN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function requireToken(value: unknown, field: string): string {
  if (typeof value !== "string" || !TOKEN.test(value)) {
    throw new Error(field + ": invalid identifier");
  }
  return value;
}
```

Trong ví dụ, token dùng một tập ký tự ASCII hạn chế để giảm nhập nhằng khi kết hợp ID và log. Đây **không phải** quy tắc áp dụng cho mọi hệ thống: nếu domain dùng Unicode ID, hãy định nghĩa normalization và cách so sánh riêng. `Readonly` của TypeScript không làm dữ liệu từ database/mạng trở thành bất biến ở runtime; snapshot phải được bảo đảm bởi hạ tầng và quy trình.

## 10. Validation nguồn và bản ghi fingerprint xác định

Mục tiêu là từ chối source sai cấu trúc **trước khi** tạo target. Trường `amountMinor` là số nguyên an toàn, không âm; `capturedAtMs` là số nguyên an toàn theo UTC milliseconds. Mã sau còn từ chối `-0` ở `amountMinor` vì wire contract muốn một biểu diễn duy nhất cho số không.

```ts
function parseV1(input: unknown): LegacyPriceV1 {
  if (!isRecord(input)) {
    throw new Error("Source must be an object");
  }
  const keys = [
    "schemaVersion", "sourceSystem", "recordId",
    "tenantId", "amountMinor", "capturedAtMs"
  ];
  if (Object.keys(input).length !== keys.length ||
      keys.some((key) =>
        !Object.prototype.hasOwnProperty.call(input, key))) {
    throw new Error("Source fields do not match V1");
  }
  if (input.schemaVersion !== 1) {
    throw new Error("Unsupported source schemaVersion");
  }

  const sourceSystem = requireToken(
    input.sourceSystem, "sourceSystem"
  );
  const recordId = requireToken(input.recordId, "recordId");
  const tenantId = requireToken(input.tenantId, "tenantId");

  if (typeof input.amountMinor !== "number" ||
      !Number.isSafeInteger(input.amountMinor) ||
      input.amountMinor < 0 ||
      Object.is(input.amountMinor, -0)) {
    throw new Error("Invalid source amountMinor");
  }
  if (typeof input.capturedAtMs !== "number" ||
      !Number.isSafeInteger(input.capturedAtMs) ||
      input.capturedAtMs < 0) {
    throw new Error("Invalid capturedAtMs");
  }

  return {
    schemaVersion: 1,
    sourceSystem,
    recordId,
    tenantId,
    amountMinor: input.amountMinor,
    capturedAtMs: Object.is(input.capturedAtMs, -0)
      ? 0 : input.capturedAtMs
  };
}

function sourceKey(row: LegacyPriceV1): string {
  // Dùng tuple JSON để tránh nhập nhằng khi ghép chuỗi ID.
  return JSON.stringify([row.sourceSystem, row.recordId]);
}

function sourceDigest(row: LegacyPriceV1): string {
  // Fingerprint của V1 đã validation, KHÔNG phải hash
  // của raw bytes mà hệ thống nguồn từng gửi.
  const canonical = JSON.stringify([
    "legacy-price-v1",
    row.sourceSystem,
    row.recordId,
    row.tenantId,
    row.amountMinor,
    row.capturedAtMs
  ]);
  return createHash("sha256")
    .update(canonical, "utf8")
    .digest("hex");
}
```

**Định nghĩa digest phải được version hóa.** Cùng một object có thể có nhiều cách chuyển thành byte: thứ tự field, Unicode normalization, cách viết số và phiên bản thư viện. Ví dụ cố định **thứ tự và các kiểu của tuple JSON**, chỉ áp dụng cho dữ liệu V1 đã được validate; nếu dùng nhiều ngôn ngữ, hãy định nghĩa canonical byte format độc lập, kèm golden vectors.

**Digest không phải chữ ký**, không chứng minh nguồn đáng tin và không có nghĩa là dữ liệu đã ẩn danh. Với ID có miền nhỏ, kẻ quan sát có thể đoán input và tính lại hash; cần đánh giá quyền truy cập, retention, HMAC/chữ ký và bảo vệ audit log nếu threat model yêu cầu.

## 11. Snapshot quy tắc lịch sử và phép di trú xác định

Một cửa hàng có thể dùng VND trước mốc `t0` và USD từ `t0` trở đi. Quy tắc được định nghĩa bằng khoảng nửa mở `[validFromMs, validUntilMs)`; tại ranh giới, chỉ rule mới được áp dụng.

```ts
function ruleAt(
  source: LegacyPriceV1,
  snapshot: RuleSnapshot
): CurrencyRule {
  const matches = snapshot.rules.filter((rule) => {
    if (!Number.isSafeInteger(rule.validFromMs) ||
        rule.validFromMs < 0 ||
        (rule.validUntilMs !== null &&
          (!Number.isSafeInteger(rule.validUntilMs) ||
           rule.validUntilMs <= rule.validFromMs))) {
      throw new Error("Invalid historical currency rule");
    }
    return rule.tenantId === source.tenantId &&
      source.capturedAtMs >= rule.validFromMs &&
      (rule.validUntilMs === null ||
       source.capturedAtMs < rule.validUntilMs);
  });
  if (matches.length !== 1) {
    throw new Error(
      "Expected exactly one currency rule for source record"
    );
  }
  return matches[0];
}

function migrateOne(
  raw: unknown,
  snapshot: RuleSnapshot,
  run: RunContext
): PriceV2 {
  if (snapshot.snapshotId !== run.ruleSnapshotId) {
    throw new Error("Rule snapshot mismatch");
  }
  const source = parseV1(raw);
  const rule = ruleAt(source, snapshot);
  if (rule.currency !== "VND" && rule.currency !== "USD") {
    throw new Error("Unsupported currency");
  }

  return {
    schemaVersion: 2,
    sourceSystem: source.sourceSystem,
    recordId: source.recordId,
    tenantId: source.tenantId,
    capturedAtMs: source.capturedAtMs,
    price: {
      minorUnits: source.amountMinor, // Không chuyển tỷ giá!
      currency: rule.currency
    },
    provenance: {
      sourceSchemaVersion: 1,
      sourceSnapshotId: run.sourceSnapshotId,
      sourceDigest: sourceDigest(source),
      migrationRunId: run.runId,
      transformVersion: run.transformVersion,
      ruleSnapshotId: snapshot.snapshotId,
      currencyRuleId: rule.ruleId
    }
  };
}
```

Trong production, cần **xác thực toàn bộ rule snapshot từ nguồn được phê duyệt**: mã tiền hợp lệ, rule ID duy nhất, khoảng hiệu lực đúng, không có đoạn giao nhau cho cùng tenant và tính đầy đủ đối với phạm vi nguồn. Code trên kiểm tra interval khi duyệt và phát hiện **0 hoặc nhiều hơn 1 rule khớp cho mỗi record đang di trú**, nhưng không thay thế audit toàn bộ bảng quy tắc.

Nếu snapshot chỉ được gắn một `snapshotId` tùy ý mà nội dung vẫn bị thay đổi tại chỗ, tính tái lập bị phá vỡ. Cần một immutable artifact, digest được kiểm tra hoặc storage version có retention được bảo vệ.

## 12. Đối soát bản ghi: không chỉ gọi lại chính hàm migrate

Nếu verifier chỉ chạy `migrateOne(source)` lần thứ hai rồi so với output, **hai lần có thể cùng mắc một lỗi nghiệp vụ**. Một chiến lược tốt là kết hợp:

1. **Bất biến độc lập trên cột:** ID, số tiền theo minor units và timestamp giữ nguyên.
2. **Bất biến provenance:** đúng run, snapshot, digest và rule ID.
3. **Coverage/uniqueness:** không thiếu hoặc lặp source key.
4. **Oracle độc lập:** golden cases được chuyên gia miền kiểm tra, SQL/dataset đối soát hoặc một implementation khác.

Đoạn dưới kiểm tra các invariant về từng trường và lineage. Nó còn dùng cùng `ruleAt`, vì vậy **chưa phải oracle độc lập hoàn toàn cho quy tắc tiền tệ**; bài sẽ bổ sung golden cases và đối soát ngoài code ở các mục tiếp theo.

```ts
type CheckReport = Readonly<{
  passed: boolean;
  sourceCount: number;
  targetCount: number;
  verifiedCount: number;
  issues: ReadonlyArray<string>;
}>;

function verifyMigration(
  sourceInputs: ReadonlyArray<unknown>,
  targets: ReadonlyArray<PriceV2>,
  rules: RuleSnapshot,
  run: RunContext
): CheckReport {
  const issues: string[] = [];
  const addIssue = (message: string) => {
    // Production nên có bộ đếm đầy đủ + sample có giới hạn.
    if (issues.length < 100) issues.push(message);
  };

  if (rules.snapshotId !== run.ruleSnapshotId) {
    addIssue("Rule snapshot differs from run manifest");
  }
  const sourceByKey = new Map<string, LegacyPriceV1>();
  for (const raw of sourceInputs) {
    try {
      const source = parseV1(raw);
      const key = sourceKey(source);
      if (sourceByKey.has(key)) {
        addIssue("Duplicate source key");
      } else {
        sourceByKey.set(key, source);
      }
    } catch {
      addIssue("Invalid source row");
    }
  }

  const seenTargets = new Set<string>();
  let verifiedCount = 0;
  for (const target of targets) {
    // Ở boundary production: validate schema V2 trước khi
    // truyền dữ liệu chưa tin cậy vào hàm đối soát typed này.
    const key = JSON.stringify([
      target.sourceSystem, target.recordId
    ]);
    if (seenTargets.has(key)) {
      addIssue("Duplicate target key");
      continue;
    }
    seenTargets.add(key);

    const source = sourceByKey.get(key);
    if (!source) {
      addIssue("Target without matching source");
      continue;
    }

    try {
      const rule = ruleAt(source, rules);
      const p = target.provenance;
      const correct =
        target.schemaVersion === 2 &&
        target.tenantId === source.tenantId &&
        target.capturedAtMs === source.capturedAtMs &&
        target.price.minorUnits === source.amountMinor &&
        target.price.currency === rule.currency &&
        p.sourceSchemaVersion === 1 &&
        p.sourceSnapshotId === run.sourceSnapshotId &&
        p.sourceDigest === sourceDigest(source) &&
        p.migrationRunId === run.runId &&
        p.transformVersion === run.transformVersion &&
        p.ruleSnapshotId === run.ruleSnapshotId &&
        p.currencyRuleId === rule.ruleId;

      if (!correct) {
        addIssue("Target differs from required invariants");
      } else {
        verifiedCount++;
      }
    } catch {
      addIssue("Cannot verify mapping or target");
    }
  }

  for (const key of sourceByKey.keys()) {
    if (!seenTargets.has(key)) {
      addIssue("Source without corresponding target");
    }
  }
  if (sourceInputs.length !== targets.length) {
    addIssue("Source/target count mismatch");
  }
  return {
    passed: issues.length === 0,
    sourceCount: sourceInputs.length,
    targetCount: targets.length,
    verifiedCount,
    issues
  };
}
```

**Quan trọng về production:** hàm này trình bày phép kiểm trên các object V2 đã được schema-validated và một tập dữ liệu trong bộ nhớ. Một bản ghi target không đáng tin có thể thiếu `provenance`; decoder/schema validator phải từ chối nó **trước** khi gọi verifier hoặc verifier phải bắt lỗi cấu trúc bên ngoài. Khi chạy trên hàng trăm triệu dòng, phải streaming theo key/chunk, không tải toàn bộ vào `Map`.

## 13. Golden cases và kiểm thử lỗi cố ý

Để test độc lập với cách chọn rule, ta cần **sự thật được chuyên gia nghiệp vụ phê duyệt trước**. Ví dụ tenant `shopA` dùng VND cho bản ghi có `capturedAtMs < t0` và USD từ `t0`; tenant `shopB` luôn dùng USD trong phạm vi snapshot.

```ts
const t0 = 1_760_000_000_100;
const rules: RuleSnapshot = {
  snapshotId: "currency-rules-2026q4-v7",
  rules: [
    {
      ruleId: "shopA-before",
      tenantId: "shopA",
      currency: "VND",
      validFromMs: 0,
      validUntilMs: t0
    },
    {
      ruleId: "shopA-after",
      tenantId: "shopA",
      currency: "USD",
      validFromMs: t0,
      validUntilMs: null
    },
    {
      ruleId: "shopB-all",
      tenantId: "shopB",
      currency: "USD",
      validFromMs: 0,
      validUntilMs: null
    }
  ]
};

const run: RunContext = {
  runId: "run-042",
  sourceSnapshotId: "legacy-export-2026-12-13-a",
  ruleSnapshotId: rules.snapshotId,
  transformVersion: "price-v1-to-v2@1"
};

const rawSources: unknown[] = [
  {
    schemaVersion: 1,
    sourceSystem: "billing",
    recordId: "price101",
    tenantId: "shopA",
    amountMinor: 5000,
    capturedAtMs: t0 - 1
  },
  {
    schemaVersion: 1,
    sourceSystem: "billing",
    recordId: "price102",
    tenantId: "shopA",
    amountMinor: 2500,
    capturedAtMs: t0
  },
  {
    schemaVersion: 1,
    sourceSystem: "billing",
    recordId: "price103",
    tenantId: "shopB",
    amountMinor: 1999,
    capturedAtMs: t0 + 100
  }
];

const migrated = rawSources.map(
  (source) => migrateOne(source, rules, run)
);

assert.deepStrictEqual(
  migrated.map((item) => item.price.currency),
  ["VND", "USD", "USD"]
);
assert.deepStrictEqual(
  migrated.map((item) => item.price.minorUnits),
  [5000, 2500, 1999]
);
assert.equal(verifyMigration(
  rawSources, migrated, rules, run
).passed, true);

// Tiêm lỗi: sửa giá nhưng giữ nguyên lineage.
const altered = [...migrated];
altered[0] = {
  ...altered[0],
  price: { ...altered[0].price, minorUnits: 9000 }
};
assert.equal(verifyMigration(
  rawSources, altered, rules, run
).passed, false);

// Không tự suy ra tiền tệ cho tenant chưa có rule.
assert.throws(() => migrateOne({
  schemaVersion: 1,
  sourceSystem: "billing",
  recordId: "unknown1",
  tenantId: "shopMissing",
  amountMinor: 10,
  capturedAtMs: t0
}, rules, run));
```

**Giá trị của golden case:** mốc đúng `t0`, hai đồng tiền khác nhau và ranh giới lịch sử được **xác định độc lập** với thuật toán. Nếu code sửa nhầm `<` thành `<=`, test trường hợp `capturedAtMs=t0` sẽ phát hiện. Nên bổ sung các ca không có rule, hai rule giao nhau, timestamp sai, source trùng, source bị sửa trong lúc đọc, và target có `ruleSnapshotId` không khớp.

## 14. Aggregate, hash và sampling: hiểu đúng giới hạn

Một hệ thống lớn thường dùng nhiều tầng đối soát:

| Kỹ thuật | Phát hiện được | Không chứng minh được |
|---|---|---|
| Đếm hàng | Thiếu/thừa về tổng lượng | Hai bản ghi tráo nhau |
| Đếm theo tenant/date/status | Lệch phân bố | Sai value giữa hai hàng cùng nhóm |
| Tổng `minorUnits` theo currency | Lệch tổng trong một loại tiền | Hai giao dịch cộng/trừ bù nhau |
| Min/max, null count, distinct count | Một số lỗi miền/range | Mọi lỗi theo hàng |
| Hash của biểu diễn canonical | Dữ liệu khác so với cùng format đã băm | Ý nghĩa nghiệp vụ, nguồn đáng tin |
| Hash theo chunk/key range | Khoanh vùng mismatch | Tự động tìm nguyên nhân chi tiết |
| Sampling có stratification | Lỗi trên nhóm rủi ro nếu sample trúng | Toàn bộ population |
| Kiểm tra 1→1 theo ID | Mất/lặp/đổi hàng | Rule sai cho tất cả hàng |

**Không cộng tiền của các loại currency khác nhau** rồi gọi là “tổng tài chính”. `5000 VND + 2500 USD` không có tổng meaningful nếu chưa xác định tỷ giá và thời điểm. Trong ví dụ, có thể group theo `currency` để đối soát số đơn vị nhỏ và đếm số bản ghi, nhưng vẫn cần kiểm tra từng trường hoặc golden cases.

### Hash cần đặc tả canonical bytes

Nếu dùng checksum tổng dạng XOR hay cộng hash từng record, một số thay đổi có thể triệt tiêu nhau hoặc tạo trùng. Digest mật mã như SHA-256 giảm rủi ro va chạm thực dụng, nhưng **không thay thế oracle ngữ nghĩa và không chứng minh nguồn không bị sửa trước khi băm**. Khi tạo digest toàn dataset:

- chọn chính xác các field nằm trong digest;
- cố định schema/version, encoding UTF-8, xử lý null, số, Unicode;
- quyết định thứ tự (sort theo stable key hay Merkle tree theo chunk);
- phân biệt hash canonical object với hash raw wire/file;
- lưu run/snapshot ID bên cạnh digest;
- bảo vệ manifest khỏi bị sửa sau khi verification.

Đối với bảng có hàng triệu record, **hash theo chunk** giúp khoanh vùng thay vì luôn băm lại toàn bộ. Tuy nhiên phải giữ quy tắc ranh giới chunk cố định hoặc content-addressed, nếu không hai lần chạy khó so sánh.

## 15. SQL đối soát độc lập với đường biến đổi TypeScript

Giả sử staging đã được ghi vào các bảng tương ứng `legacy_price_v1`, `price_v2_staging` và `currency_rules_snapshot`. Đoạn SQL dưới đây minh họa **PostgreSQL**, không phải script tạo schema thực tế; tên bảng và cột cần được ánh xạ vào hệ thống thật trước khi chạy.

### 15.1. Tìm nguồn bị thiếu đích

```sql
SELECT s.source_system, s.record_id
FROM legacy_price_v1 AS s
LEFT JOIN price_v2_staging AS t
  ON t.source_system = s.source_system
 AND t.record_id = s.record_id
 AND t.migration_run_id = :run_id
WHERE s.snapshot_id = :source_snapshot_id
  AND t.record_id IS NULL;
```

Điều kiện kỳ vọng cho migration 1→1 **không có rejected records được chấp nhận** là query trả 0 hàng. Nếu policy cho phép cách ly một số hàng, phải so với bảng rejected có lý do và trạng thái xử lý; không được coi chúng là “đã di trú”.

### 15.2. Tìm bản ghi đích không thuộc nguồn

```sql
SELECT t.source_system, t.record_id
FROM price_v2_staging AS t
LEFT JOIN legacy_price_v1 AS s
  ON s.source_system = t.source_system
 AND s.record_id = t.record_id
 AND s.snapshot_id = :source_snapshot_id
WHERE t.migration_run_id = :run_id
  AND s.record_id IS NULL;
```

Nếu target có extra rows, có thể là stale data từ run khác, ghép sai key hoặc phạm vi snapshot không khớp. Không tự xóa ngay trước khi lưu bằng chứng; cần điều tra trước.

### 15.3. Kiểm tra giá trị và sự lựa chọn rule

```sql
SELECT
    s.source_system, s.record_id,
    s.amount_minor AS source_amount,
    t.amount_minor AS target_amount
FROM legacy_price_v1 AS s
JOIN price_v2_staging AS t
  ON t.source_system = s.source_system
 AND t.record_id = s.record_id
 AND t.migration_run_id = :run_id
WHERE s.snapshot_id = :source_snapshot_id
  AND (
      s.amount_minor IS DISTINCT FROM t.amount_minor
      OR s.captured_at_ms IS DISTINCT FROM t.captured_at_ms
      OR s.tenant_id IS DISTINCT FROM t.tenant_id
  );
```

Một phép kiểm nguồn rule độc lập hơn nên dùng **bảng quy tắc lịch sử đã phê duyệt** trong database và so với `t.currency/rule_id`, đồng thời kiểm tra mỗi source match **đúng một** rule:

```sql
SELECT s.source_system, s.record_id, COUNT(r.rule_id) AS matches
FROM legacy_price_v1 AS s
LEFT JOIN currency_rules_snapshot AS r
  ON r.snapshot_id = :rule_snapshot_id
 AND r.tenant_id = s.tenant_id
 AND s.captured_at_ms >= r.valid_from_ms
 AND (
      r.valid_until_ms IS NULL
      OR s.captured_at_ms < r.valid_until_ms
 )
WHERE s.snapshot_id = :source_snapshot_id
GROUP BY s.source_system, s.record_id
HAVING COUNT(r.rule_id) <> 1;
```

**Lưu ý:** SQL này giả định `rule_id` không null và source key duy nhất ở snapshot. Nếu hai bản ghi nguồn trùng key, phép `GROUP BY` có thể che lỗi; hãy **kiểm tra uniqueness riêng** bằng constraint hoặc truy vấn đếm trùng. Ngoài ra, quy tắc SQL và TypeScript vẫn có thể cùng dựa vào một bảng mapping **sai nghiệp vụ**; cần đối chiếu với golden cases/hồ sơ phê duyệt nguồn, không chỉ hai implementation.

### 15.4. Kiểm tra tổng theo đơn vị

```sql
SELECT
    currency,
    COUNT(*) AS row_count,
    SUM(amount_minor::numeric) AS total_minor_units
FROM price_v2_staging
WHERE migration_run_id = :run_id
GROUP BY currency
ORDER BY currency;
```

Tổng theo currency có thể so với tổng nguồn **sau khi gắn currency bằng bảng rule độc lập và cùng snapshot**. Dùng `numeric` trong SQL để hạn chế tràn kiểu integer aggregate không chủ đích; yêu cầu độ chính xác và phạm vi phụ thuộc DB/schema cụ thể.

Không có một query đối soát nào thay thế được **toàn bộ chiến lược kiểm thử**. Coverage, uniqueness, column comparison, currency rule, aggregate, mẫu được phê duyệt và giám sát sau cutover cần được xem cùng nhau.

## 16. Lưu metadata và cạnh lineage một cách bền vững

Metadata không nên tồn tại chỉ trong bộ nhớ một worker hoặc log text ngắn hạn. Tối thiểu cần các bản ghi run và quan hệ source→target có khả năng truy vấn lại sau khi job kết thúc.

Ví dụ một mô hình PostgreSQL **minh họa**:

```sql
CREATE TABLE migration_runs (
    run_id               TEXT PRIMARY KEY,
    migration_name       TEXT NOT NULL,
    source_snapshot_id   TEXT NOT NULL,
    rule_snapshot_id     TEXT NOT NULL,
    transform_version    TEXT NOT NULL,
    code_digest          CHAR(64) NOT NULL,
    status               TEXT NOT NULL
                         CHECK (status IN (
                           'PLANNED', 'SNAPSHOT_READY', 'BACKFILLING',
                           'VERIFYING', 'VERIFIED', 'CUTOVER',
                           'COMPLETED', 'FAILED', 'QUARANTINED',
                           'ROLLED_BACK'
                         )),
    started_at           TIMESTAMPTZ NOT NULL,
    finished_at          TIMESTAMPTZ,
    verification_report  TEXT
);

CREATE TABLE migration_lineage (
    run_id               TEXT NOT NULL
                         REFERENCES migration_runs(run_id),
    source_system        TEXT NOT NULL,
    source_record_id     TEXT NOT NULL,
    target_system        TEXT NOT NULL,
    target_record_id     TEXT NOT NULL,
    transform_kind       TEXT NOT NULL
                         CHECK (transform_kind IN (
                           'ONE_TO_ONE', 'SPLIT', 'MERGE'
                         )),
    source_digest        CHAR(64) NOT NULL,
    target_digest        CHAR(64) NOT NULL,
    rule_id              TEXT,
    PRIMARY KEY (
      run_id, source_system, source_record_id,
      target_system, target_record_id
    )
);

CREATE INDEX migration_lineage_target_lookup
ON migration_lineage (
  run_id, target_system, target_record_id
);
```

Bảng `migration_lineage` mô hình hóa **cạnh**, không phải “mỗi nguồn chỉ có một target”. Với migration 1→1, thêm invariant/constraint riêng rằng một source key có đúng một target trong run và một target không có nhiều nguồn ngoài hợp đồng. Với SPLIT/MERGE, tập cạnh được phép có cardinality khác.

**Đây không phải schema triển khai đầy đủ**: production còn phải cân nhắc index theo phạm vi truy vấn, partition/retention, quyền sửa, idempotency key, unique target business key, transaction, đối chiếu với các bảng staging và tốc độ ghi. Một số hệ thống có thể để bản ghi run trong database nhưng lưu fingerprint/manifest bằng object storage bất biến để giảm tải.

### Provenance và dữ liệu nghiệp vụ là hai đối tượng khác nhau

Không nên cho phần nghiệp vụ sửa trực tiếp `sourceDigest`, `ruleSnapshotId` hoặc `migrationRunId` như những field bình thường. Có thể đặt provenance trong bảng riêng liên kết target ID, để migration metadata không trở thành trạng thái mutable của mọi object miền.

Khi cần truy vấn nguồn gốc một giá trị, hệ thống có thể trả:

```text
target: price_v2/billing/price102
field:  price.currency = "USD"
  ├── source: legacy_price_v1/billing/price102
  ├── capturedAtMs: 1760000000100
  ├── transform: price-v1-to-v2@1
  ├── rule: shopA-after
  ├── ruleSnapshot: currency-rules-2026q4-v7
  ├── sourceSnapshot: legacy-export-2026-12-13-a
  └── run: run-042
```

Đây là lời giải thích có thể kiểm tra, không phải một ghi chú kiểu “được migration tự động”.

## 17. Xử lý phép biến đổi 1→N, N→1 và bản ghi bị loại

Bài ví dụ giá có cardinality **1→1**. Nhưng tiến hóa schema có thể cần tách, gộp hoặc loại bản ghi.

### 17.1. Tách một nguồn thành nhiều target

Legacy `User` chứa profile và settings. V2 tách thành `Profile` và `Preferences`. Với mỗi source hợp lệ:

\[
\operatorname{expectedTargets}(x)
=\{\operatorname{Profile}(x),\operatorname{Preferences}(x)\}.
\]

Verifier cần kiểm tra **đủ cả hai target**, quan hệ user ID, field mapping và constraint của từng schema; không chỉ kiểm tra tổng target gấp đôi nguồn vì hai output có thể bị lặp ở user này và thiếu ở user khác.

### 17.2. Gộp nhiều nguồn thành một target

Nếu một `Settlement` tổng hợp invoice, payment và refund, lineage phải liệt kê **tập nguồn tham gia**. Để kiểm chứng:

- Quy tắc join và key phải nhất quán;
- không được mất sự kiện, trừ khi đó là policy được khai báo;
- số tiền có dấu và đơn vị được xử lý đúng;
- ID của settlement được tạo xác định hoặc có mapping bền vững;
- một sự kiện không được tính nhiều lần do retry.

### 17.3. Nguồn bị loại theo quy tắc nghiệp vụ

Một bản ghi bị đánh dấu deleted trước khi snapshot có thể không cần xuất sang target. Nhưng nếu policy nói “loại những hàng đã xóa”, phải ghi được **vì sao và theo phiên bản trạng thái nào**.

```text
source_population = migrated_sources
                  ∪ accepted_skips
                  ∪ rejected_sources

Ba tập phải rời nhau và bao phủ đúng phạm vi đầu vào.
```

Với migration yêu cầu **toàn bộ source hợp lệ 1→1**, `accepted_skips` rỗng và `rejected_sources` phải bằng 0 trước cutover. Với migration có phép lọc cố ý, đếm source/target phải áp dụng **hàm số lượng kỳ vọng theo từng loại nguồn**, không phải một tỷ lệ phỏng đoán.

**Quarantine không phải success.** Việc một record có lý do từ chối giúp vận hành tốt hơn, nhưng không tự làm cho snapshot đích đầy đủ nếu sản phẩm không chấp nhận mất record đó.

## 18. Luồng triển khai: expand → backfill → verify → cutover → contract

Trong hệ thống đang phục vụ người dùng, tiến hóa schema có thể thực hiện qua các pha:

```mermaid
flowchart TD
    A["Expand: thêm schema V2 không phá V1"] --> B["Chụp source/rule snapshot"]
    B --> C["Backfill dữ liệu lịch sử vào staging V2"]
    C --> D["Đồng bộ thay đổi sau snapshot (nếu nguồn còn ghi)"]
    D --> E["Đối soát đầy đủ + kiểm tra ngữ nghĩa"]
    E --> F{"Tất cả điều kiện cutover đạt?"}
    F -->|"Không"| X["Cách ly, sửa, chạy lại / dừng cutover"]
    F -->|"Có"| G["Cutover có kiểm soát"]
    G --> H["Giám sát divergence và rollback window"]
    H --> I["Contract: bỏ đường cũ sau khi an toàn"]
```

**Expand:** thêm cột/bảng và adapter V2, vẫn cho reader/writer V1 chạy theo hợp đồng cũ; tránh triển khai phá tương thích ngay.

**Backfill:** chuyển dữ liệu lịch sử theo snapshot hoặc phạm vi được chỉ định. Mỗi chunk có checkpoint và lineage.

**Verify:** thực hiện các phép kiểm count/uniqueness/field/semantic/relationship, đối chiếu với oracle và kiểm tra phần thay đổi mới.

**Cutover:** chuyển reader/writer sang V2 khi điều kiện đủ; thao tác này có kế hoạch chuyển lưu lượng, giám sát và rollback hoặc forward-fix.

**Contract:** xóa code/cột V1 khi không còn client phụ thuộc và dữ liệu đã được lưu/khôi phục theo chính sách.

Đây là một **mẫu triển khai**, không phải thứ tự duy nhất cho mọi hệ. Với file ETL offline, có thể không cần dual-read/CDC; với dịch vụ có lượng ghi lớn và yêu cầu không downtime, cần bổ sung chiến lược đồng bộ và isolation chặt chẽ.

## 19. Backfill khi nguồn vẫn được cập nhật: checkpoint và CDC

Một snapshot tại thời điểm `W0` không chứa các thay đổi phát sinh sau đó. Nếu worker di trú hàng giờ trong khi nguồn vẫn nhận sự kiện mới, chỉ hoàn thành backfill của snapshot **không đủ để cutover**.

Một chiến lược:

1. Chụp nguồn có version nhất quán tại `W0`.
2. Bắt đầu đọc change log/CDC từ **offset tương ứng**, theo cơ chế database đảm bảo không có khoảng trống giữa snapshot và stream thay đổi.
3. Backfill từ snapshot, ghi staging theo source key và version.
4. Phát lại các sự kiện sau `W0` theo thứ tự cần thiết tới staging.
5. Theo dõi độ trễ CDC và xác minh staging đã bắt kịp mức watermark đủ cho cutover.
6. Tạm chặn ghi hoặc dùng giao thức chuyển writer rõ ràng để tránh mất các thay đổi tại ranh giới cutover.

```text
Tại W0: snapshot nguồn -------- backfill ------------------+
                                                           |
CDC:             change-101, change-102, ..., change-199 --+
                                                           v
                                             Staging V2 đã reconcile
                                                           |
                                               Cutover tại W1
```

### Không nhầm các loại thời điểm

- **Event time**: khi sự kiện xảy ra theo dữ liệu nghiệp vụ;
- **Source commit order/LSN/offset**: thứ tự thay đổi được DB/change log công bố;
- **Migration processing time**: khi worker xử lý sự kiện;
- **Cutover watermark**: mốc đã áp dụng đầy đủ các thay đổi nguồn.

Không dùng `capturedAtMs` làm **thứ tự commit** nếu một sự kiện được sửa muộn hoặc được ghi lại với event time cũ. CDC cần một cơ chế offset/version từ nguồn đủ mạnh để phân biệt cập nhật và loại bỏ duplicate/stale event.

### Insert, update và delete

Đừng chỉ xử lý insert. Một CDC event có thể:

- cập nhật bản ghi đã backfill;
- xóa bản ghi, yêu cầu tombstone hoặc loại target theo policy;
- đổi tenant hoặc field tham gia mapping, khiến currency rule cũ không còn phù hợp;
- đến lặp vì cơ chế giao hàng at-least-once;
- đến muộn hơn về thời gian xử lý nhưng mang source version cũ.

**Biện pháp:** lưu source version/offset đã áp dụng cho mỗi key, áp dụng update theo thứ tự hợp lệ, chống lặp và đối soát trạng thái đích ở watermark cuối. Một số pipeline cần **hàng đợi theo key** hoặc transaction để bảo đảm atomicity của thay đổi nhiều hàng.

## 20. Retry, idempotency và checkpoint phải có hợp đồng

Worker có thể chết sau khi ghi target nhưng **trước khi ghi checkpoint**. Khi khởi động lại, nó đọc lại batch cũ. Nếu thao tác ghi không idempotent, target có thể bị nhân đôi.

Với migration 1→1, chọn key bền vững:

\[
K=(\text{migrationRunId},\text{sourceSystem},\text{sourceRecordId}).
\]

Trong cùng một run, kết quả cho `K` phải là **một target xác định**. Có thể dùng upsert hoặc insert-if-absent, nhưng:

- Nếu target đã tồn tại với cùng source digest, transform version, rule snapshot và canonical target digest, retry có thể coi là **đã xử lý**.
- Nếu target đã tồn tại nhưng payload/digest **khác**, phải báo **conflict**. Đừng âm thầm overwrite rồi làm mất bằng chứng lỗi.
- Nếu transform hoặc rule snapshot thay đổi, đó **không còn là cùng kết quả dự kiến**; dùng run/version mới hoặc quy trình sửa có lịch sử rõ.

### Mô hình transaction theo chunk

```text
BEGIN TRANSACTION
  1. Upsert các target của chunk theo stable key.
  2. Với key đã tồn tại, xác minh dữ liệu giống expected.
  3. Ghi lineage + digest cho từng target.
  4. Ghi chunk checkpoint (range, count, version, status).
COMMIT

Chỉ ACK batch sau khi COMMIT thành công.
```

Nếu target data và checkpoint nằm ở hai hệ thống **không có transaction chung**, không thể giả định bốn bước trên atomic. Cần một giao thức như transactional outbox, idempotent sink, log bền vững hoặc đối soát/replay có kiểm soát.

**Idempotency không đồng nghĩa exactly-once delivery.** Hệ thống có thể giao lại message nhiều lần; mục tiêu là kết quả đã commit ở target **tương đương xử lý một lần**. Đây là hợp đồng end-to-end, không phải tính năng tự động của queue.

### Chunk ID không nên chỉ là thứ tự worker

Chọn checkpoint từ stable key range, snapshot cursor hoặc source log position. Nếu hai lần chạy chia chunk khác nhau, một `chunkIndex=7` không nói lên cùng tập dữ liệu. Lưu `sourceSnapshotId`, dải key và/hoặc danh sách nguồn, số lượng và digest để xác định chính xác chunk.

## 21. Conflict và dữ liệu thay đổi trong lúc di trú

Trong triển khai online, V1 và V2 có thể cùng tồn tại một thời gian. Nếu ứng dụng mới ghi V2 còn ứng dụng cũ ghi V1, một chính sách “lấy bản ghi có timestamp mới nhất” có thể làm mất dữ liệu:

```text
V1 source: version=12, amountMinor=1000
V2 target: version=12, 1000

Client mới sửa V2 thành 1200.
Worker CDC của V1 chuyển lại version=12, 1000.

Nếu worker upsert vô điều kiện → ghi đè thay đổi mới.
```

Các chiến lược rõ ràng hơn:

- **Một source of truth cho mỗi giai đoạn**: chỉ V1 được ghi trong backfill; V2 là projection cho tới cutover.
- **Dual-write có giao thức:** nếu cần ghi hai schema, định nghĩa một transaction hoặc outbox và xử lý retry/failure.
- **Version/epoch monotonic:** chỉ áp dụng event nếu phiên bản lớn hơn phiên bản đã áp dụng cho key; không dựa vào đồng hồ tường khác nhau nếu không có bảo đảm.
- **Chuyển quyền writer tại cutover:** định nghĩa mốc, chặn writer cũ hoặc cho writer cũ chuyển qua adapter tương thích.
- **Detect divergence:** đối soát shadow read giữa V1 và V2 trước/sau cutover theo phạm vi có kiểm soát.

**Provenance trong trường hợp conflict** phải ghi rõ cả hai giá trị/phiên bản và **quy tắc giải quyết**, không chỉ lưu kết quả cuối. Đặc biệt với tiền, quyền truy cập hoặc trạng thái quan trọng, tự chọn “last write wins” có thể không đúng nghiệp vụ.

## 22. Kiểm tra toàn vẹn quan hệ, không chỉ dữ liệu từng hàng

Một record V2 có thể đúng từng field mà vẫn làm hỏng quan hệ hệ thống. Ví dụ `order.customerId` trỏ tới customer không tồn tại sau khi chia bảng; hoặc `payment.invoiceId` được đổi nhầm khi tái đánh số.

Các nhóm kiểm tra quan hệ:

| Bất biến | Ví dụ |
|---|---|
| **Referential integrity** | Mỗi `order.customerId` có customer tương ứng |
| **Uniqueness** | ID nghiệp vụ không trùng trong scope |
| **Cardinality** | Mỗi invoice có số line items đúng |
| **Ordering** | Sequence event vẫn tăng đúng theo nguồn |
| **Domain invariant** | Tổng line items = invoice amount theo quy tắc rounding |
| **Temporal consistency** | Bản ghi quan hệ có hiệu lực cùng khoảng thời gian |
| **Cross-table aggregate** | Count theo tenant và trạng thái khớp dữ liệu nguồn |
| **Snapshot consistency** | Các bảng được đối soát ở cùng watermark/snapshot |

### Một ví dụ về di trú quan hệ trong ECS

Hệ ECS cũ lưu các component trong dense arrays. Khi compact/migrate sang archetype khác, các offset thay đổi. Kiểm chứng chỉ so `Position[]` và `Health[]` theo thứ tự index có thể so **nhầm entity**. Cần:

1. Gắn từng component với **persistent entity ID** hoặc mapping đã kiểm chứng.
2. Bảo đảm mỗi entity có đúng tập component theo schema mới.
3. Kiểm tra quan hệ entity-parent, ownership, liên kết giữa component.
4. Không dùng generational runtime handle của world cũ như persistent ID của world mới.
5. Giữ snapshot/chunk version trong khi đọc; structural changes phải có barrier.

Tư duy DOP giúp tách dữ liệu logic khỏi vị trí lưu trữ; kiểm chứng phải làm việc trên **danh tính và hợp đồng**, không chỉ so byte ở cùng offset.

## 23. Property-based và metamorphic tests cho phép di trú

Sau golden cases, có thể thử nhiều nguồn hợp lệ với các bất biến tổng quát. Ví dụ dưới đây tiếp nối code TypeScript ở mục 9–13, dùng nhiều kích thước batch và vị trí quanh mốc đổi currency.

```ts
for (let n = 0; n <= 200; n++) {
  const batch: LegacyPriceV1[] = [];
  for (let i = 0; i < n; i++) {
    batch.push({
      schemaVersion: 1,
      sourceSystem: "billing",
      recordId: "case_" + i,
      tenantId: i % 3 === 0 ? "shopB" : "shopA",
      amountMinor: (i * 37) % 10_000,
      capturedAtMs: t0 + (i % 5) - 2
    });
  }

  const targets = batch.map(
    (source) => migrateOne(source, rules, run)
  );
  const report = verifyMigration(batch, targets, rules, run);
  assert.equal(report.passed, true);
  assert.equal(report.sourceCount, n);
  assert.equal(report.targetCount, n);
  assert.equal(report.verifiedCount, n);

  // Xóa một target → coverage phải FAIL.
  if (n > 0) {
    const dropped = targets.slice(1);
    assert.equal(
      verifyMigration(batch, dropped, rules, run).passed,
      false
    );
    // Lặp một target → uniqueness phải FAIL.
    assert.equal(
      verifyMigration(batch, [...targets, targets[0]],
        rules, run).passed,
      false
    );
  }
}
```

### Những quan hệ metamorphic đáng thử

- **Permutation:** hoán vị thứ tự input độc lập không đổi tập target theo stable key; nếu output là list yêu cầu thứ tự, phải chọn quy tắc sort rõ.
- **Duplicate:** đưa cùng source key hai lần phải bị báo trùng, không tự nhân số lượng.
- **Rule version:** đổi `ruleSnapshotId` mà không đổi manifest phải fail.
- **Historical boundary:** một source tại `t0-1` và một source tại `t0` chọn hai rule được phê duyệt khác nhau.
- **Source mutation:** sửa `amountMinor` của cùng source key sau snapshot làm fingerprint khác; không cho ghi đè lặng lẽ.
- **Retry:** chạy lại cùng chunk/run cho kết quả canonical và lineage giống lần trước.
- **Invalid input:** timestamp âm, source thiếu field, amount là Infinity hoặc không có rule đều bị từ chối.
- **Missing/extra target:** verifier phải phát hiện, dù tổng nhóm tình cờ khớp.

Property-based testing không thay oracle miền. Nếu code source và test cùng gọi một `ruleAt` bị sai lịch sử, một loạt test vẫn có thể PASS. Do đó **golden cases phải được phê duyệt độc lập**, và với hệ nhiều ngôn ngữ nên có decoder/SQL/reference implementation khác để đối chiếu.

### Fuzzing các ranh giới nhận dữ liệu

Đối với raw JSON/binary input, thêm malformed/truncated records, field không mong đợi, ID trùng, string dài bất thường, số lớn hơn `Number.MAX_SAFE_INTEGER`, UTF-8 lỗi, count khai báo quá lớn và dữ liệu liên quan nhiều source. Decoder phải **hoặc** trả giá trị hợp lệ đã validate **hoặc** trả lỗi rõ, không tạo target nửa hợp lệ và không vượt memory/time budget.

## 24. Bản ghi lỗi và cách ly không được che giấu

Một record không thể di trú vì thiếu currency rule, timestamp hỏng hoặc mapping mơ hồ cần có một trạng thái truy vết rõ:

```text
sourceKey: [billing, price104]
runId: run-042
sourceSnapshotId: legacy-export-2026-12-13-a
errorCode: NO_MATCHING_CURRENCY_RULE
severity: BLOCKING
attempts: 2
resolution: NEEDS_REFERENCE_DATA
lastAttemptAt: ...

Không ghi payload bí mật vào log lỗi.
```

Các loại lỗi có thể phân biệt:

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Input không hợp đồng | `amountMinor` là chuỗi | Quarantine, xác minh nguồn |
| Thiếu mapping | Không tìm thấy currency rule | Bổ sung/duyệt snapshot, chạy run mới |
| Mapping mơ hồ | Hai rule cùng match một thời điểm | Sửa bảng hiệu lực, không tự chọn |
| Integrity error | Target duplicate key hoặc FK hỏng | Dừng chunk, đối soát lại |
| Hạ tầng tạm thời | DB timeout, network reset | Retry có backoff/idempotence |
| Version conflict | CDC cũ hơn target hiện tại | Áp dụng policy theo version, ghi sự kiện |
| Transform bug | Giá trị bị scale sai | Dừng cutover, đổi transform version, chạy lại |

**Không sử dụng `catch { return null; }` một cách bừa bãi.** Nếu policy cho phép skip, phải ghi lý do và đưa số lượng rejected/accepted-skipped vào phương trình coverage. Đối với migration bắt buộc 1→1, một rejection là lý do **FAIL** cho tới khi được xử lý hợp lệ.

### Error budget khác với correctness budget

Với một báo cáo phân tích không trọng yếu, sản phẩm có thể chấp nhận tỷ lệ source bị bỏ dưới ngưỡng có phê duyệt. Với hồ sơ thanh toán hoặc dữ liệu kiểm toán, **ngưỡng mất dữ liệu có thể bằng 0**. Tỷ lệ lỗi “thấp” không tự chứng minh migration đúng; ngưỡng phải gắn mục tiêu kinh doanh, nghĩa vụ pháp lý và kiểu dữ liệu.

## 25. Cutover cần điều kiện có thể kiểm chứng

Không nên chuyển tất cả request sang schema V2 chỉ vì job báo “100% progress”. Một bảng điều kiện đề xuất:

| Điều kiện | Ví dụ tiêu chí |
|---|---|
| Scope nguồn đã đóng băng | Có `sourceSnapshotId` và phạm vi rõ |
| Backfill đủ | Tất cả chunk cần thiết commit thành công |
| CDC bắt kịp | Offset/watermark tới mốc đã định; không còn gap |
| Coverage | Không missing/extra/duplicate source keys |
| Semantic checks | Golden cases, field invariants, totals theo đơn vị PASS |
| Referential integrity | Không orphan hoặc mapping sai ngoài ngoại lệ được phê duyệt |
| Provenance completeness | Target truy được source, transform và rule snapshot |
| Error handling | Rejected/ambiguous có quyết định chính thức |
| Reader compatibility | Client và API hiện hành xử lý V2 đúng |
| Operational metrics | Latency, error rate, memory, CDC lag trong giới hạn |
| Rollback/forward plan | Có phương án với điều kiện kích hoạt rõ |
| Approval | Chủ dữ liệu và người chịu trách nhiệm ký duyệt khi cần |

Một sự kiện `VERIFIED` nên gắn **report ID, watermark, số nguồn/đích và các kiểm tra đã chạy**. Nếu dữ liệu tiếp tục thay đổi sau khi kiểm tra, report phải nói rõ **phiên bản snapshot mà nó chứng minh**. Không thể lấy một PASS cũ rồi coi dữ liệu vài giờ sau vẫn được chứng minh đúng nếu chưa có đối soát phần delta.

### Shadow reads và so sánh song song

Trước cutover, có thể để một phần traffic đọc cả V1 và V2 ở chế độ shadow rồi so theo semantic contract. Khi so:

- căn theo cùng source version/epoch, không so dữ liệu lệch thời điểm;
- chuẩn hóa những khác biệt format được cho phép;
- không cho đường shadow gây side effect nghiệp vụ;
- phân loại mismatch theo tenant/field/transform version;
- ẩn dữ liệu nhạy cảm trong telemetry.

Shadow read hữu ích để thấy những case không có trong fixture, nhưng **không thay** đối soát toàn bộ population hoặc test migration trước đó.

## 26. Rollback, forward-fix và di trú không thể đảo ngược

Không phải mọi phép biến đổi đều có hàm ngược:

\[
T^{-1}(T(x))=x.
\]

Nếu V2 gộp nhiều field, làm tròn số, bỏ trường, xóa danh tính tham chiếu hoặc kết hợp nhiều nguồn, có thể không thể phục hồi chính xác V1 từ V2. **Không được hứa rollback đơn giản bằng cách chạy transform ngược** khi thông tin đã mất.

### Ba mức khôi phục cần phân biệt

1. **Rollback code/traffic:** chuyển reader/writer về phiên bản ứng dụng cũ trong khi dữ liệu V1 vẫn còn và phù hợp.
2. **Rollback target staging:** bỏ phiên bản V2 chưa công bố, chạy lại bằng transform đã sửa; chỉ khi nguồn snapshot và lineage còn bảo toàn.
3. **Rollback dữ liệu sau cutover:** phức tạp nhất; có thể đã có writes chỉ tồn tại ở V2, do đó cần đồng bộ ngược có hợp đồng hoặc **forward-fix** sang V2 đúng.

Ví dụ chuyển currency theo lịch sử mà không có rule chính xác: sau cutover có thể cần sửa trực tiếp các record V2 từ một snapshot tham chiếu mới. Hãy tạo **run sửa chữa riêng**, ghi provenance nối với bản ghi V2 trước và nguồn V1 gốc, thay vì thay đổi payload và xóa dấu vết.

### Plan tối thiểu

```text
Trước cutover:
  Giữ V1 trong retention window được chấp thuận.
  Chốt snapshot và kết quả verification.
  Thử chuyển traffic/rollback ở môi trường đại diện.

Trong cutover:
  Có điều kiện dừng, feature flags/routing rõ.
  Giám sát delta và stale writes.

Sau cutover:
  Nếu PASS ổn định → contract theo chính sách.
  Nếu FAIL nghiêm trọng → dừng ghi, khoanh vùng,
                         rollback code hoặc forward-fix có lineage.
```

Không kéo dài thời gian lưu dữ liệu V1 chỉ để “phòng xa” nếu xung đột quy định retention/quyền xóa. Kế hoạch khôi phục phải dung hòa **bảo mật, tuân thủ và yêu cầu kỹ thuật**.

## 27. Bảo mật và quyền riêng tư trong provenance

Lineage thường chứa ID người dùng, nguồn hệ thống, timestamp, digest, mapping và dữ liệu có thể liên kết ngược tới hồ sơ. Điều này có giá trị kiểm toán nhưng cũng tạo rủi ro:

- **Không ghi toàn bộ payload** vào audit log khi chỉ cần ID, digest và reason code.
- **Hash không phải ẩn danh tuyệt đối**: dữ liệu có miền nhỏ (email phổ biến, số tài khoản có pattern) có thể bị đoán và băm thử; cần cân nhắc HMAC hoặc tokenization.
- **Giới hạn quyền truy cập:** developer xem trạng thái run có thể không cần xem raw dữ liệu khách hàng.
- **Tách operational logs khỏi audit evidence**: logs có thể xoay vòng, còn bằng chứng migration có retention/immutability được thiết kế riêng.
- **Bảo vệ integrity của manifest:** một digest lưu cạnh một payload do cùng actor có thể sửa không tạo bằng chứng chống giả mạo. Có thể cần immutable object storage, chữ ký hoặc kiểm soát phân quyền tách biệt.
- **Right-to-delete và retention:** dữ liệu nguồn và liên kết provenance có thể phải được xóa hoặc thay thế theo chính sách pháp lý. Đừng giữ bản sao PII vô thời hạn “để audit”.
- **Secrets:** tuyệt đối không đặt token/API keys trong thông điệp lỗi hoặc ví dụ dump dữ liệu nguồn.

### Provenance có thể giữ giá trị mà không lưu nguyên mọi trường

Một nguồn gốc cấp trường có thể lưu:

```text
target.field = price.currency
derivedFrom = historical-currency-rule
ruleId = shopA-after
sourceRecordRef = protected reference
runId = run-042
```

Thay vì lưu lại cả record nguồn. Tuy nhiên, nếu sau này cần chứng minh số tiền lịch sử, phải bảo đảm **nơi lưu source snapshot hoặc bằng chứng hợp lệ vẫn còn trong retention**. Cần thiết kế cân bằng giữa khả năng truy vết và nguyên tắc tối thiểu hóa dữ liệu.

## 28. Hiệu năng và DOD: lineage không được phá locality

Lưu provenance cấp record có thể tăng đáng kể lượng ghi. Nếu migration chuyển 10 triệu row và mỗi cạnh lineage lưu nhiều chuỗi, metadata có thể tiêu tốn hàng GiB. Cần nghĩ theo **dữ liệu và mẫu truy cập**, không tạo hàng triệu object JavaScript chỉ để giữ các trường lặp lại rồi hi vọng GC xử lý tốt.

Một số kỹ thuật:

| Kỹ thuật | Lợi ích có thể có | Đánh đổi |
|---|---|---|
| **Batching** | Giảm round-trip DB, ghi theo chunk | RAM tạm và thời gian chờ một batch |
| **Prepared statements/bulk writes** | Giảm overhead từng hàng | Phải kiểm soát transaction và lỗi một phần |
| **Lineage manifest theo run** | Không lặp codeVersion/ruleSnapshot trên mọi hàng | Lookup qua run khi truy vết |
| **Digest theo chunk** | Khoanh vùng kiểm chứng | Cần định nghĩa key range/canonical |
| **Dictionary encoding** | Giảm lặp sourceSystem/ruleId trong staging tạm | Thêm dictionary và quy tắc version |
| **Primitive arrays/SoA** | Duyệt ID, offset, amount liên tục | Khó hơn khi field không đồng đều, variable-length string |
| **Backpressure** | Không giữ vô hạn batches | Có thể giảm throughput peak |
| **Parallel workers** | Chia phạm vi để xử lý nhiều core | Quyền ghi, DB contention, checkpoint và merge |

### Bố cục nào phù hợp?

Với một batch lớn, các cột `recordId, amountMinor, capturedAtMs` có thể được đọc tuyến tính và xử lý theo chunk. Quy tắc tiền tệ có thể được chuẩn bị thành một chỉ mục theo tenant và khoảng thời gian hiệu lực, thay vì `filter` toàn bộ bảng rule cho từng record như **code giáo dục ở mục 11**.

Nhưng tối ưu lookup phải giữ nguyên ý nghĩa: chọn **đúng một rule hiệu lực**; index không được che trường hợp rule chồng nhau. Khi có N nguồn, M rules, phép scan tuyến tính per-row có thể có chi phí gần `O(N×M)`. Một chỉ mục tenant→interval đã kiểm chứng có thể giảm công việc, nhưng vẫn phải đo cả chi phí xây index và sử dụng RAM.

### Không giữ toàn bộ dataset trong một Map

`verifyMigration` minh họa ở mục 12 tạo `Map` cho toàn bộ nguồn. Với dữ liệu thực sự lớn, nên dùng:

1. Phân vùng ổn định theo key và source snapshot;
2. Streaming sorted merge hoặc SQL joins có index;
3. Bảng staging và kiểm tra uniqueness ở database;
4. Hash/chunk summaries để khoanh vùng trước khi so từng hàng;
5. Bounded queue, bộ đệm tái sử dụng có lifetime rõ.

Đối với các mảng nhị phân/SoA, tăng locality có thể hữu ích cho bước kiểm tra số học, nhưng **SIMD không tự xác minh được provenance**: luật nghiệp vụ, truy vấn reference data, so ID và audit vẫn cần logic chính xác. Mọi tối ưu phải so với baseline **cùng hợp đồng validation và verification**.

### Ví dụ ngân sách bộ nhớ

Giả sử giữ 1.000.000 bản ghi trong RAM, chỉ một cột `amountMinor` dạng 64-bit đã chiếm khoảng **8 MB dữ liệu thô**. Nếu tạo một triệu object cùng các chuỗi provenance và `Map`, footprint có thể lớn hơn nhiều lần do header, pointer, string và GC metadata. Đây là **giả thuyết về chi phí cần đo**, không phải con số overhead cố định cho mọi V8/JVM.

## 29. Quan sát vận hành: biết migration đang đúng đến đâu

Một dashboard migration hữu ích nên phân biệt **tiến độ**, **chất lượng** và **sẵn sàng cutover**:

| Chỉ số | Ý nghĩa |
|---|---|
| `source_rows_in_scope` | Tổng nguồn theo snapshot |
| `processed_rows` | Số nguồn đã được đọc/xử lý |
| `migrated_rows` | Số nguồn tạo target hợp lệ |
| `rejected_rows` | Số nguồn cách ly cùng reason |
| `duplicate_source_keys` | Phát hiện lỗi đầu vào |
| `missing_target_keys` | Coverage 1→1 chưa đạt |
| `unexpected_target_keys` | Target không thuộc snapshot |
| `field_mismatch_count` | Lỗi về giá trị/ý nghĩa |
| `missing_or_overlapping_rules` | Quy tắc mapping không đủ/không nhất quán |
| `chunk_retry_count` | Bất ổn hạ tầng hoặc idempotency |
| `cdc_lag`, `applied_watermark` | Staging đã bắt kịp nguồn chưa |
| `lineage_coverage_ratio` | Tỷ lệ target có provenance đầy đủ |
| `verification_passed` | Kết quả của báo cáo theo snapshot/run |
| `memory_peak`, `job_latency` | Tài nguyên và hiệu năng |

**Không diễn giải `processed_rows / source_rows` thành mức độ chính xác.** Một job có thể xử lý 100% source nhưng chuyển sai currency cho 20% record. Hãy hiển thị verification riêng, phân loại mismatch theo tenant, date range, transformVersion và ruleId để việc khoanh vùng có hiệu quả.

Khi một alert xảy ra, report nên chỉ tới **run ID, snapshot ID, chunk range và reason code**, không phải tự dump toàn bộ raw payload. Phần điều tra chi tiết chỉ mở với người có quyền.

## 30. Những ngộ nhận thường gặp

**“Có `sourceId` trong target nghĩa là provenance đã đầy đủ.”** Không. Cần nguồn/version, transform, reference data, run và trường hợp nhiều nguồn/nhiều target.

**“Row count bằng nhau là di trú đúng.”** Không. Có thể vừa thiếu vừa trùng hoặc tráo các giá trị mà count không đổi.

**“Hash khớp thì dữ liệu chắc chắn đúng nghiệp vụ.”** Không. Hash chỉ chứng minh sự bằng nhau của biểu diễn được băm theo cách xác định; một mapping sai có thể tạo hash nhất quán của dữ liệu sai.

**“Băm một ID nghĩa là không còn dữ liệu cá nhân.”** Không. Hash của định danh dễ đoán có thể liên kết/truy ngược; cần privacy review.

**“Timestamp lúc migrate tương đương timestamp sự kiện.”** Không. Hai loại thời điểm có ý nghĩa khác nhau và không được tráo.

**“Có thể tự gán một currency mặc định để đối soát đủ số hàng.”** Không nếu không có căn cứ nghiệp vụ. Thiếu rule là vấn đề dữ liệu cần xử lý, không phải giá trị đoán.

**“Một lần chạy lại cùng code luôn cho cùng kết quả.”** Không nếu source, lookup snapshot, timezone database, thứ tự hoặc side effect thay đổi.

**“Verifier chạy lại transform là kiểm tra độc lập.”** Chỉ phần nào. Hai đường có thể chung bug; cần invariants/golden cases/implementation độc lập.

**“Một lần backfill đủ để cutover dù nguồn vẫn ghi.”** Không. Cần CDC, watermark hoặc cơ chế dừng ghi/phân ranh transaction phù hợp.

**“Retry at-least-once có thể bảo đảm exactly-once bằng cách tăng counter.”** Không. Cần idempotent writes, stable key và quản lý transaction/commit.

**“Quarantine nghĩa là đã chuyển thành công.”** Không. Rejected phải có quyết định về completeness; không âm thầm chuyển sang PASS.

**“Sau cutover chạy ngược transform là rollback.”** Không mặc định. Dữ liệu có thể đã mất, schema mới có writes không thể biểu diễn bằng schema cũ.

**“Generational entity ID đủ để restore mọi quan hệ ECS.”** Không. Cần persistent identity và mapping thành component/offset trong world mới.

**“Audit log có thể giữ mọi payload vô hạn để tiện điều tra.”** Không. Phải cân đối access control, retention, deletion và bí mật.

**“Thêm nhiều worker không ảnh hưởng tính đúng.”** Chưa chắc. Key ranges, snapshot, mapping version, checkpoint và quyền ghi có thể xung đột khi chạy song song.

**“Benchmark chỉ đo thời gian transform, không cần verification.”** Không công bằng nếu verification là một phần bắt buộc của pipeline đạt chuẩn vận hành.

## 31. Bài tập và tình huống áp dụng

### Tình huống A — Currency bị suy từ cấu hình hiện tại

Một tenant đã đổi VND sang USD năm trước. Migration đọc `tenant.currency` hiện tại và gán USD cho **mọi** giao dịch lịch sử. Row count, unique key và tổng `amountMinor` đều đúng. Điều gì sai?

> **Gợi ý:** Giá trị `currency` sai theo thời gian hiệu lực. Cần nguồn rule lịch sử được phê duyệt, snapshot/version, test ở thời điểm đổi đơn vị và đối soát theo currency. Provenance phải cho thấy rule nào đã dùng.

### Tình huống B — Mất một hàng và lặp một hàng

Nguồn có 1.000.000 row, target cũng có 1.000.000 row. Nhưng một source key biến mất và một key khác được ghi hai lần. Cần kiểm gì thêm?

> **Gợi ý:** So stable key bằng full outer join hoặc đối soát chunk, uniqueness và coverage. Tổng count không đủ; kiểm tra source→target cardinality 1→1.

### Tình huống C — Transform thay đổi nhưng giữ nguyên run

Nhóm sửa lỗi làm tròn trong code, triển khai bản mới rồi tiếp tục cùng `runId` mà không đổi manifest. Sau này không ai biết target nào dùng bản cũ hay mới.

> **Gợi ý:** Ghi code digest/transformVersion bất biến; không trộn hai semantics vào một run không phân biệt. Có thể tạo run sửa hoặc ghi segment/version rõ, đối soát riêng.

### Tình huống D — Nguồn thay đổi trong lúc backfill

Worker A đọc source snapshot đầu ngày; worker B đọc bản ghi đã được cập nhật chiều chiều cùng ngày. Cả hai ghi staging nhưng không ghi source version.

> **Gợi ý:** Cần snapshot/isolation nhất quán hoặc chiến lược CDC có watermark và thứ tự commit. Provenance chỉ ID không đủ để phân biệt hai phiên bản dữ liệu.

### Tình huống E — Worker chết giữa transaction

Worker đã ghi 500 row vào target rồi mất kết nối trước khi lưu checkpoint. Lần chạy lại đọc lại 500 source ấy. Làm sao tránh duplicate?

> **Gợi ý:** Stable idempotency key theo run+source key; transaction chunk khi có thể, hoặc sink idempotent và đối chiếu payload/digest khi retry. Không overwrite âm thầm nếu khác nội dung.

### Tình huống F — Tách bảng người dùng

Schema V1 có một bảng User; V2 tách Profile và Preferences. Một target Profile đúng nhưng Preferences thiếu ở 3% user. Tổng số user trên Profile vẫn bằng nguồn.

> **Gợi ý:** Kiểm tra expectedEdges per source, không chỉ số hàng Profile. Lineage phải có cả hai target của mỗi source hợp lệ.

### Tình huống G — Golden hash vẫn PASS nhưng dữ liệu sai

Hai nhóm dùng cùng hàm biến đổi sai unit, tạo ra output giống nhau nên digest của chúng khớp. Vì sao hash không đủ?

> **Gợi ý:** Hash so cùng bytes, không xác nhận công thức nghiệp vụ. Cần golden cases và oracle độc lập về đơn vị, scale, timezone hoặc currency.

### Tình huống H — ECS lưu dense index làm ID

Ứng dụng lưu entity index 42 vào file. Sau khi load và compact, index 42 thuộc entity khác nhưng số 42 vẫn round-trip chính xác.

> **Gợi ý:** Numeric equality không có nghĩa bảo toàn identity. Lưu persistent ID, xây lại mapping tới runtime handle/component và kiểm tra quan hệ entity.

### Tình huống I — CDC chứa delete và update đến muộn

Sau backfill, một event delete đã được áp dụng, rồi một update mang source version cũ đến trễ và tạo lại record.

> **Gợi ý:** Theo dõi source version/offset monotonic theo key, tombstone và thứ tự commit. Không coi processing timestamp là bằng chứng event mới hơn.

### Tình huống J — Audit log chứa raw PII

Một pipeline log toàn bộ dữ liệu nguồn để dễ debug, trong khi compliance yêu cầu xóa hồ sơ theo thời hạn.

> **Gợi ý:** Tối thiểu hóa dữ liệu lineage, hạn chế quyền, lưu reference/digest phù hợp, thiết kế retention/deletion. Hash không tự bảo đảm ẩn danh.

### Tình huống K — Rollback sau khi V2 đã nhận ghi mới

V2 đã trở thành nguồn ghi chính và nhận một số field mà V1 không biểu diễn được. Nhóm đề xuất “chạy migration ngược” để rollback.

> **Gợi ý:** Không có bảo đảm phép nghịch đảo. Cần kế hoạch chuyển traffic, giữ nguồn theo retention, đồng bộ writes mới hoặc forward-fix có audit. Ưu tiên không làm mất dữ liệu mới.

### Tình huống L — Migration báo PASS dù có 12 rejected

Verifier ghi `sourceCount=1000, targetCount=988, rejected=12` và tự PASS vì “đã xử lý 100%”. Dữ liệu liên quan đến thanh toán yêu cầu 1→1 không mất hàng.

> **Gợi ý:** Đã xử lý không đồng nghĩa đã chuyển thành công. Với hợp đồng 1→1 và ngưỡng lỗi bằng 0, còn rejected là FAIL, không cutover. Giải quyết và chạy lại với bằng chứng mới.

## 32. Checklist triển khai và xác minh di trú

1. **Định nghĩa schema V1/V2:** cấu trúc, kiểu, đơn vị, field bắt buộc, optional và version.
2. **Xác định phép biến đổi:** copy, rename, normalize, enrich, split, merge, delete/skip.
3. **Ghi hợp đồng cardinality:** mỗi source hợp lệ phải tạo bao nhiêu target và quan hệ nào?
4. **Ghi ổn định ID nguồn/đích:** dùng khóa nghiệp vụ/persistent ID, không dùng offset vật lý.
5. **Chụp source snapshot:** isolation, phạm vi và watermark có thể kiểm chứng.
6. **Chụp dữ liệu tham chiếu:** rule snapshot/version/digest được phê duyệt, không tra “latest”.
7. **Version hóa transform:** code artifact digest, cấu hình và dependency ảnh hưởng semantics.
8. **Thiết kế manifest:** runId, source/rule snapshot, version, scope và trạng thái.
9. **Thiết kế lineage:** run-level, chunk-level, row-level và field-level khi cần.
10. **Không bịa default:** dữ liệu thiếu/ambiguous cần policy, quarantine và bằng chứng.
11. **Viết validation runtime:** source sai kiểu/length/range bị từ chối trước khi ghi.
12. **Dùng staging hoặc target version rõ:** không ghi đè nguồn trực tiếp khi chưa có kế hoạch.
13. **Thiết kế stable checkpoint:** key range/source offset, chunk count, digest và commit.
14. **Idempotency và retry:** cùng key/run phải có cùng output; conflict không bị che.
15. **Nếu nguồn còn ghi, xử lý CDC:** insert/update/delete, version và watermark.
16. **Đối soát count + uniqueness + key coverage:** không chỉ tổng row.
17. **Đối soát field và quan hệ:** ID, timestamp, currency, FK, ordering và constraints.
18. **Đối soát aggregate theo đúng đơn vị:** không cộng lẫn currency hoặc schema khác scale.
19. **Có golden cases độc lập:** mốc hiệu lực, giá trị biên, ID và quy tắc nghiệp vụ.
20. **Thử property/metamorphic/fuzz:** duplicate, thiếu, sai mapping, input quá lớn, lỗi parse.
21. **Ghi báo cáo verification:** run/snapshot/watermark, nguồn/đích, mismatch và bằng chứng.
22. **Xác định cutover gate:** owner phê duyệt, shadow read, CDC bắt kịp và monitor.
23. **Có rollback/forward-fix:** không giả định phép biến đổi có hàm ngược.
24. **Bảo vệ audit/provenance:** access control, tamper resistance, retention và privacy.
25. **Giữ ngân sách tài nguyên:** batching, backpressure, giới hạn RAM, thời gian và I/O.
26. **Benchmark end-to-end:** tính cả snapshot, transform, lineage, verify và cutover checks.
27. **Vận hành theo version:** không dùng báo cáo PASS cũ cho dữ liệu thuộc watermark mới.
28. **Đóng vòng sau triển khai:** giám sát divergence, lưu run report và chỉ contract V1 khi an toàn.

## Kết luận

**Lưu dấu nguồn gốc và xác minh kết quả di trú** biến việc thay schema từ một script ghi dữ liệu thành một **quá trình có thể giải thích, kiểm tra và phục hồi**. Nguồn gốc phải cho biết bản ghi mới được tạo từ dữ liệu, snapshot, code, quy tắc và lần chạy nào. Xác minh phải vượt qua kiểm tra số hàng: cần bao phủ stable key, tính duy nhất, giá trị có ý nghĩa nghiệp vụ, quan hệ, phiên bản, bảng tra cứu và bằng chứng từ oracle độc lập.

Trong DOP, việc biểu diễn data contract, transform, provenance và verification tường minh giúp tách logic khỏi vị trí lưu trữ, hạn chế mutation ẩn và làm các lỗi chuyển đổi có thể tái lập. Trong DOD, batch, SoA, ECS và truy cập theo chunk có thể giúp pipeline quy mô lớn chạy hiệu quả, nhưng chỉ khi snapshot, quyền sở hữu, checkpoint và mapping ID vẫn đúng. **Một migration chỉ thật sự sẵn sàng cutover khi dữ liệu đích được chứng minh đầy đủ và tương đương theo hợp đồng, mọi ngoại lệ được xử lý minh bạch, và hệ thống có dấu vết đủ tin cậy để giải thích kết quả về sau.**
