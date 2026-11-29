# Giữ nguồn đầu vào và phiên bản quy tắc để tái hiện kết quả

Trong **DATA_PROCESSING**, một kết quả tổng hợp có thể đúng ở lần chạy đầu nhưng **không thể giải thích hoặc tái tạo** vài tuần sau. Ví dụ báo cáo doanh thu ngày 15/11 được tính từ đơn hàng, bảng giá, tỷ giá và quy tắc lọc đơn. Ngày hôm sau một số đơn bị sửa, bảng giá cập nhật, source log bị dọn, ứng dụng triển khai code mới. Nếu chỉ lưu file tổng cuối cùng, không biết **đã đọc những bản ghi nào** và **đã dùng chính xác quy tắc nào**, nhóm vận hành không thể xác minh một kết quả bị khiếu nại.

Bài thuộc chương **Bảo đảm kết quả** hướng dẫn cách lưu **nguồn đầu vào có thể truy lại** và **phiên bản đầy đủ của quy tắc xử lý** để kết quả chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp có thể được **tính lại, so sánh và kiểm toán**. Nội dung dùng Java Collections và Stream API, đồng thời áp dụng cho **batch, micro-batch, streaming và xử lý phân tán**, bao gồm checkpoint, event time, dữ liệu đến muộn, CDC, trạng thái, backpressure và an toàn khi replay.

**Nguyên tắc:** kết quả không chỉ phụ thuộc vào mã nguồn. Muốn tái hiện phải cố định **đầu vào, phiên bản quy tắc, dữ liệu tham chiếu, phạm vi thời gian, môi trường thực thi và cách công bố kết quả**. Lưu tên job hoặc số phiên bản ứng dụng là chưa đủ.

## 1. Câu chuyện xuyên suốt: cùng báo cáo, hai số doanh thu

Một hệ thống tính doanh thu theo vùng từ ba fact:

| Event ID | Vùng | Event time | Giá trị sau chuẩn hóa |
|---|---|---|---:|
| E1 | VN | 10:01 UTC | 200.00 |
| E2 | SG | 10:02 UTC | 120.00 |
| E3 | VN | 10:03 UTC | 50.00 |

Quy tắc đầu tiên, `sales-min-v1`, chỉ nhận fact có `amount >= 100.00`. Từ snapshot ba bản ghi trên, kết quả:

~~~text
VERSION sales-min-v1
VN = 200.00
SG = 120.00
acceptedFactCount = 2
~~~

Sau đó đội nghiệp vụ đổi ngưỡng thành `amount >= 150.00`, đặt phiên bản `sales-min-v2`. Dùng **cùng snapshot**, kết quả:

~~~text
VERSION sales-min-v2
VN = 200.00
SG = 0 (không có nhóm SG trong output sparse)
acceptedFactCount = 1
~~~

Nếu chỉ lưu “job=sales-report” và “ngày=15/11”, hai lần chạy đều có vẻ là cùng báo cáo nhưng không cùng phép tính. Ngược lại, nếu quy tắc giữ v1 mà một fact nguồn bị sửa E2 từ 120.00 thành 180.00, kết quả cũng thay đổi dù **code không đổi**.

### Bốn câu hỏi cần trả lời khi nhận yêu cầu tái tính

1. **Nguồn:** những bytes/rows/events nào, thuộc snapshot hay những offset ranges nào, đã được xem là input hợp lệ?
2. **Quy tắc:** áp dụng version nào của filter, dedup, null policy, join, window, số học, rounding và correction?
3. **Tham chiếu:** dùng bảng giá, tỷ giá, category mapping, reference snapshot nào và chúng có thể bị sửa hồi tố không?
4. **Công bố:** output cũ được giữ, thay thế hay tạo bản điều chỉnh mới? Làm sao tránh ghi trùng khi replay?

Thiếu một câu trả lời, việc chạy lại thành công không chứng minh kết quả tái hiện được.

## 2. Phân biệt khả năng tái hiện và các loại bảo đảm kết quả

| Mức | Điều cần bảo đảm | Ví dụ | Giới hạn |
|---|---|---|---|
| **Tái hiện logic** (*semantic reproducibility*) | Cùng số liệu theo hợp đồng nghiệp vụ | Tổng tiền theo vùng giống nhau | Thứ tự row hoặc bytes file có thể khác |
| **Tái hiện bit-for-bit** | Bytes đầu ra, thứ tự, format và hash giống hệt | File CSV có hash giống nhau | Phải cố định serialization, sort, runtime, metadata |
| **Tái hiện as-known-at** | Dùng những phiên bản mà hệ thống đã biết tại mốc chốt | Báo cáo đã khóa lúc 23:59 | Cần system/knowledge history hoặc snapshot |
| **Tính lại theo lịch sử đã điều chỉnh** | Dùng dữ liệu/quy tắc hợp lệ **mới nhất được cho phép** | Báo cáo restatement | Có thể khác báo cáo cũ một cách đúng đắn |
| **Khả năng giải thích** (*auditability*) | Truy được input, rule, exception, output | Điều tra vì sao E3 bị lọc | Có provenance không có nghĩa tính lại được |
| **Khôi phục xử lý** (*recoverability*) | Tiếp tục từ checkpoint sau crash | Stream consumer restore state | Checkpoint không tự chứa đầy đủ nguồn lịch sử để backfill |
| **Idempotent replay** | Chạy lại không tạo thêm tác động nghiệp vụ sai | Không cộng E1 hai lần vào doanh thu | Không đồng nghĩa output byte-for-byte giống |

**Cùng input và rule** thường là điều kiện cần, nhưng chưa đủ cho bitwise reproducibility nếu thứ tự duyệt không ổn định, tính `double` sai số khác, API bên ngoài trả khác hoặc thư viện/runtime đổi.

Trước khi thiết kế, chọn mức bảo đảm **phù hợp mục đích**:

- Dashboard có thể cần semantic reproducibility, không cần thứ tự physical rows.
- Báo cáo tài chính cần snapshot/chính sách có chứng cứ, correction và audit rõ.
- Điều tra bug có thể cần cả nguồn raw, code artifact và input order để tái hiện interleaving.
- Kết quả đã được ký số có thể yêu cầu **byte-identical** khi serialize và bảo toàn metadata.

## 3. Phương trình phụ thuộc và đường đi provenance

Một kết quả có thể hình dung:

\[
R =
F(D,\;V_{\text{rule}},\;V_{\text{schema}},\;V_{\text{reference}},
V_{\text{code}},\;C,\;E,\;P)
\]

Trong đó:

- `D`: tập dữ liệu đầu vào theo **snapshot/range chính xác**.
- `V_rule`: phiên bản quy tắc nghiệp vụ và tham số của chúng.
- `V_schema`: schema/decoder/normalization contract.
- `V_reference`: snapshot hoặc lịch sử hiệu lực của các bảng join/lookup.
- `V_code`: code artifact, thư viện/logic triển khai.
- `C`: cấu hình ảnh hưởng nghĩa, ví dụ timezone/window/watermark/null policy.
- `E`: môi trường, numeric semantics, locale, timezone database, external services.
- `P`: chính sách xử lý duplicate, late correction, lỗi và commit.

Đây là **mô hình khái niệm**, không phải một API có đủ các biến đó. Những tham số không ảnh hưởng kết quả không nhất thiết phải đóng băng, nhưng cần **chứng minh được** chúng thực sự không ảnh hưởng mức tái hiện mong muốn.

~~~mermaid
flowchart TD
    S[Input snapshot / source positions] --> M[Run manifest]
    R[Rule set + config version] --> M
    D[Schema / parser version] --> M
    L[Reference snapshot + policy] --> M
    C[Code artifact + dependencies] --> M
    M --> P[Processing run: filter / join / aggregate]
    P --> O[Output staging + checksums]
    O --> V[Reconciliation / validation]
    V --> A[Atomic publish / versioned result]
    A --> H[Audit lineage + replay recipe]
    M --> H
~~~

**Run manifest** là bản ghi có định danh của “công thức chạy” và các input đã chốt. Đó là **hợp đồng tái tính**, không chỉ là tập log debug.

## 4. Nguồn đầu vào phải được định nghĩa theo phạm vi chính xác

Đặt tên nguồn `orders` chưa đủ. Cần biết **lúc nào và bao nhiêu dữ liệu**.

| Kiểu nguồn | Khóa nhận diện input khả dụng | Điều phải xác minh |
|---|---|---|
| File/object store | Object key + **immutable version ID** hoặc content digest | Content không bị ghi đè, đủ file trong snapshot |
| Table snapshot | Snapshot/transaction ID, commit version, table/schema | Engine hỗ trợ đọc lại version, retention đủ |
| Broker log | Topic + partition + **start/end next-offset** | Log retention, gaps/transaction isolation, schema và headers |
| CDC stream | Source DB instance + commit log position/ranges + snapshot handoff | Bootstrap không mất update, transaction order và tombstones |
| HTTP/API | Response snapshot/version hoặc raw response đã lưu bền vững | API hiện tại không đủ để replay lịch sử |
| Event stream không kết thúc | Checkpoint position theo từng partition, event-time/late policy | Không có một EOF toàn cục để gọi là full input |
| Object listing thay đổi | Manifest danh sách object bất biến | Listing “đúng thời điểm” không phải snapshot nếu object còn đến |

**Path không phải phiên bản.** `s3://bucket/orders.csv` có thể trỏ tới bytes khác ngày hôm sau nếu object có thể overwrite. Một tên bảng SQL hoặc endpoint API cũng không chứng minh snapshot có thể truy lại.

### Manifest hữu hạn theo file

Ví dụ một ngày batch có manifest như sau (các digest/ID là **minh họa định dạng**, không phải digest đã được tính từ một file thực):

~~~yaml
runId: report-2026-11-15-v1
input:
  kind: immutable-file-manifest
  snapshotId: orders-2026-11-15-final
  files:
    - path: data/orders/part-0001.jsonl
      objectVersion: revision-0007
      byteLength: 174380
      contentSha256: "<sha256-calculated-from-object-bytes>"
      expectedRecords: 950
    - path: data/orders/part-0002.jsonl
      objectVersion: revision-0004
      byteLength: 162170
      contentSha256: "<sha256-calculated-from-object-bytes>"
      expectedRecords: 870
  expectedTotalRecords: 1820
~~~

Các dấu ngoặc nhọn/tên giả chỉ là **giá trị thay thế**; hệ thật phải điền giá trị đã kiểm tra. Danh sách file cần được chốt trước khi chạy nếu business contract yêu cầu *complete snapshot*; không cho worker tự tìm “mọi file hiện có” mà không có mốc hoàn tất nguồn.

### Tính bất biến phải được thực thi

- Ghi object theo tên/content version mới thay vì overwrite dữ liệu đã chốt.
- Đọc bằng immutable version ID/content digest và so lại bytes/size khi cần.
- Quy định storage retention, access control và chính sách xóa phù hợp pháp lý.
- Nếu dùng database time travel, kiểm tra phiên bản đó **vẫn đọc được** khi cần replay.
- Với nguồn chỉ có stream, ghi phạm vi offset và bảo đảm log còn lưu, hoặc archive input cần thiết sang kho bền vững.

Một snapshot ID tự tạo **không có giá trị** nếu cùng ID sau đó trả dữ liệu khác mà không có kiểm soát.

## 5. Streaming: vector offset thay vì một con số chung

Ví dụ consumer xử lý một topic ba partition. Một khoảng input hữu hạn để replay có thể là:

~~~json
{
  "topic": "orders",
  "ranges": [
    {"partition": 0, "startOffset": 100, "endNextOffset": 180},
    {"partition": 1, "startOffset": 80, "endNextOffset": 130},
    {"partition": 2, "startOffset": 300, "endNextOffset": 340}
  ],
  "readIsolation": "committed-transactional-records",
  "schemaVersion": "orders-event-v3"
}
~~~

Quy ước `[startOffset,endNextOffset)`: đọc từ vị trí start đến **trước** vị trí endNextOffset trên từng partition. Số offset của P0 **không** có thứ tự toàn cục so với offset của P1. Số record thực đọc **không nhất thiết bằng end-start** vì log gaps, compaction, transactional control records hoặc cơ chế connector.

### Ghi gì để tái hiện một cửa sổ stream?

Không chỉ cần source offset ranges. Với phép windowed aggregation:

- Key và event-time của từng fact; timezone/window assigner.
- Watermark generation/idle partition và allowed lateness.
- Dedupe state/replay horizon, trigger và trạng thái output provisional/final.
- Lookup/reference versions tại thời điểm tính.
- Các late/correction events được chấp nhận trước cutoff.
- Source/side-input position và state snapshot tại checkpoint, nếu replay bắt đầu giữa luồng.

Ví dụ muốn tính lại window `[10:00,10:05)`, chỉ lấy các event có event time trong window từ một khoảng log tùy ý có thể **thiếu late records** đến sau đó. Phạm vi replay cần dựa trên **source positions và policy finality**, không chỉ filter timestamp.

### Committed position khác fetched position

- **Fetched:** broker đã gửi cho consumer.
- **Admitted/processed:** worker đã nhận và thực hiện logic.
- **Sink committed:** kết quả bắt buộc đã ghi an toàn.
- **Source checkpointed:** vị trí đã chốt để phục hồi.

Nếu checkpoint `nextOffset=180` nhưng thực tế record tại 179 chưa ghi sink, replay từ 180 có thể mất event. Một manifest replay không nên ghi “xử lý đủ tới 180” chỉ vì đã fetch tới đó.

## 6. Snapshot đồng thời nhiều nguồn phải nhất quán

Join đơn hàng với bảng giá là trường hợp một input **không đủ**:

~~~text
orders snapshot O-71
price reference snapshot P-42
currency rates snapshot FX-13
rule set R-9
~~~

Một record order có thể được làm giàu theo:

- Latest reference tại **processing time**.
- Reference có hiệu lực tại **event time**.
- Snapshot reference được biết tại **cutoff report time**.

Ba cách có thể tạo kết quả khác nhau dù cùng order source. Manifest phải ghi **phương pháp lookup** và version/snapshot/history tương ứng, không chỉ ghi `priceTable=products`.

### Reference update trong lúc batch đang chạy

Nếu cache giá refresh v42→v43 giữa batch:

~~~text
50% orders dùng reference v42
50% orders dùng reference v43
~~~

Một batch cần snapshot thống nhất thường phải **pin** v42 hoặc v43 cho toàn run. Nếu dùng current-at-lookup chủ động, cần ghi **ref version theo từng fact** hoặc snapshot tương đương; chỉ một field `referenceSnapshotId` ở run có thể nói dối.

### CDC và sửa hồi tố

Một bản giá có `validFrom=10:02` nhưng CDC tới consumer lúc 10:08. Muốn tái hiện report as-known-at 10:06 phải biết **những gì nguồn đã ghi nhận tại cutoff**; muốn tính lại lịch sử điều chỉnh sau 10:08 thì có thể dùng phiên bản mới. Vì vậy một hệ bitemporal có thể phải giữ:

- **Valid time**: lúc giá có hiệu lực nghiệp vụ.
- **Knowledge/system time**: lúc phiên bản được nguồn ghi nhận/commit.
- Quy tắc xử lý transaction order/CDC lag.
- Cutoff hoặc reference snapshot tương ứng.

Không lấy timestamp **consumer nhận CDC** làm commit time của DB nếu hợp đồng đòi chính xác ở nguồn.

## 7. “Phiên bản quy tắc” phải rộng hơn số version trong tên class

Một rule set có thể gồm:

| Thành phần | Ví dụ | Khi quên version sẽ ra sao? |
|---|---|---|
| Filter | Chỉ nhận `amount >= 100` | Đếm sai khi ngưỡng đổi |
| Dedup identity | `(tenant,eventId)` | Bản ghi có thể bị đếm lặp hoặc bỏ |
| Conflict rule | Same ID khác payload → quarantine | Replay có thể âm thầm “last wins” |
| Mapping | Mã vùng X→VN | Group revenue chuyển vùng |
| Parse/normalize | Cách cắt khoảng trắng, Unicode, số âm | Key/amount thay đổi |
| Join policy | As-of event time hoặc latest | Chọn phiên bản giá khác |
| Null/missing policy | Missing price → PENDING hay 0 | Sai số tiền/tình trạng |
| Window | Tumbling 5 phút theo timezone nào | Gán event sang nhóm khác |
| Lateness | Cho phép correction trong 24 giờ | Chốt output khác |
| Numeric | `BigDecimal` scale/rounding/mode | Chênh số tiền |
| Time/calendar | Múi giờ, lịch DST, ngày kinh doanh | Ngày báo cáo khác |
| Aggregation | Revenue trước/sau refund/return | Tổng khác |
| Serialization | Thứ tự fields, decimal format, charset | File hash khác |
| Error handling | Fail fast hay quarantine | Số record hợp lệ khác |
| Output update | Append, upsert, retraction | Replay có thể double count |

`ruleVersion="v3"` chỉ hữu ích nếu có cơ chế ánh xạ **bất biến** từ ID đó đến nội dung rule, tham số và code thực thi. Nếu dashboard cho phép sửa tham số “ngưỡng” tại chỗ mà vẫn giữ tên v3, phiên bản không còn giá trị để tái hiện.

### Rule ID và rule digest

- **Rule ID:** tên có nghĩa để người dùng nhận ra, ví dụ `sales-min-v1`.
- **Rule digest:** dấu vân tay nội dung rule đã được chuẩn hóa (ví dụ SHA-256 trên JSON/YAML canonical).
- **Rule artifact:** dữ liệu và code/thư viện thực thi được lưu lại để rebuild, không chỉ digest.

Digest giúp **kiểm tra** nội dung không đổi; **không phải bản sao nội dung**. Nếu rule artifact đã bị xóa, giữ một hash không đủ để tái tính.

## 8. Code artifact và dependency version là một phần phép tính

Hai bản deployment cùng tên `release-1.4` có thể khác kết quả nếu:

- Có hotfix trực tiếp nhưng không thay version.
- Artifact được build lại với thư viện parser khác.
- Mã dùng default locale/timezone của host.
- Các tùy chọn JVM/DB driver đổi cách parse hoặc serialization.
- Một endpoint feature flag bật/tắt động.
- Aggregation dùng thứ tự thực thi không xác định của parallel stream.

Một manifest production có thể lưu:

~~~yaml
processing:
  ruleSetId: sales-min-v1
  ruleDigest: "<sha256-of-canonical-rule-config>"
  codeArtifact: sales-report-image@sha256:<container-image-digest>
  schemaVersion: sales-event-v3
  configDigest: "<sha256-of-effective-semantic-config>"
  javaVersion: "17"
  zoneId: "UTC"
  decimalPolicy: "BigDecimal-scale2-HALF_EVEN"
  dedupPolicyVersion: "tenant-eventId-v2"
  lateEventPolicyVersion: "window-5m-late24h-v1"
  referenceSnapshotId: pricing-snapshot-42
~~~

Các dấu digest trong ví dụ là **placeholder**, không phải checksum xác thực. `javaVersion=17` là thông tin hữu ích nhưng không đủ cho bitwise reproduction; khi cần, còn phải pin runtime image, các phụ thuộc có thể ảnh hưởng, Unicode/CLDR/tzdb, timezone, charset, collation và kiến trúc.

### Version dữ liệu khác version phần mềm

Việc nâng thư viện hoặc code có thể không đổi nghĩa phép tính. Ngược lại, một sửa tham số `minimumAmount` dù code artifact giữ nguyên **vẫn là thay quy tắc**. Vì vậy version **code** và version **rule/config** cần tách biệt, mỗi thứ có digest và vòng đời độc lập.

## 9. Tính quyết định (*determinism*) không chỉ là dùng cùng input

Một hàm được tái hiện nếu cùng input và contract phụ thuộc cố định tạo ra cùng kết quả theo mức so sánh đã chọn. Các nguồn bất định phổ biến:

| Nguồn bất định | Ví dụ sai | Cách xử lý |
|---|---|---|
| Đồng hồ hiện tại | `Instant.now()` trong rule filter | Dùng asOf/cutoff cố định trong manifest |
| Random | `new Random()` không seed | Pin seed/algorithm, hoặc không dùng random |
| Thứ tự Map/Set | Ghi CSV theo iteration `HashMap` | Sort output theo comparator cố định |
| Concurrency | Reducer ghi shared mutable map | Pure functions/collectors/partition ownership |
| Floating point | Cộng `double` theo thứ tự bất kỳ | Dùng `BigDecimal`/số nguyên minor units khi phù hợp |
| External lookup | Query API latest lúc replay | Snapshot/version hoặc lưu response |
| Timezone/locale | `LocalDate.now()` theo zone host | Chốt ZoneId/locale và parse contract |
| Null/fallback | Giá thiếu tự biến thành 0 | Version hóa missing policy |
| Approximate algorithms | Sampling/Sketch với seed ngẫu nhiên | Pin seed và library/merge policy; nêu tolerance |
| Sort ties | Sort chỉ theo timestamp có giá trị trùng | Dùng total deterministic tie-breaker |
| Nondeterministic UDF | UDF đọc file/env hiện tại | Đưa dependency vào manifest hoặc làm pure |
| Stream arrivals | Watermark/trigger do processing time | Giữ replay trace/state hoặc xác định mức semantic reproducibility |

### Ví dụ thứ tự cộng `double`

~~~text
1e16 + (-1e16) + 1  => 1
1e16 + (1 + -1e16)  => 0 (do làm tròn)
~~~

Với `double`, tính kết hợp toán học của số thực không luôn giữ đúng trong máy tính. Nếu kết quả tài chính yêu cầu số chính xác, dùng `BigDecimal` hoặc số nguyên minor units, quy định scale/rounding và kiểm soát overflow.

### Không trộn “semantic equality” với byte equality

Hai output:

~~~text
VN,200.0
SG,120.00
~~~

và

~~~text
SG,120.00
VN,200.00
~~~

có thể cùng ý nghĩa nghiệp vụ **nếu decimal scale/ordering không phải contract**, nhưng bytes khác. Nếu cần byte-identical file, phải sort record theo khóa, canonical decimal/string encoding, newline, header, schema và metadata để hash ổn định.

## 10. Manifest có thể là “recipe” của một lần chạy

Một run manifest mẫu:

~~~yaml
manifestVersion: "1"
runId: "sales-daily-2026-11-15-r1"
mode: batch
semanticContract: "sales-by-region-v2"
inputSnapshot:
  snapshotId: "orders-2026-11-15-final"
  contentDigest: "<sha256-of-immutable-input>"
  expectedRecords: 1820
  schemaId: "order-event-v3"
reference:
  snapshotId: "price-book-42"
  lookupPolicy: "valid-time-as-of-event-time"
processing:
  ruleSetId: "sales-min-v1"
  ruleDigest: "<sha256-of-canonical-rule>"
  codeArtifactDigest: "<sha256-of-deployed-artifact>"
  effectiveConfigDigest: "<sha256-of-config>"
  eventTimeZone: "UTC"
  numericPolicy: "BigDecimal-scale2-HALF_EVEN"
output:
  target: "sales-region/dt=2026-11-15/run=r1"
  format: "canonical-jsonl-v1"
  expectedRows: 14
  contentDigest: "<sha256-of-committed-output>"
  commitId: "publish-r1"
validation:
  inputCountChecked: true
  outputHashChecked: true
  reconciliationPassed: true
~~~

**Mỗi field có thể được giải thích:** nếu source version sai, hash không khớp; nếu rule bị đổi, rule digest không khớp; nếu output khác, cần xác định là lỗi, correction được phép hay khác biệt serialization.

### Hai trạng thái manifest

- **Planned/attempt manifest:** ghi trước chạy, chứa những nguồn và rule **dự kiến**, cùng attempt ID; output chưa biết.
- **Committed/run manifest:** chỉ phát hành sau khi input đã xác minh, xử lý thành công, output/side outputs đã commit; có output hash/count và trạng thái.

Không tạo manifest `COMPLETED` khi source chưa chốt hoặc sink chưa commit. Nếu cần kết quả từng phần, phải ghi rõ `PARTIAL`, missing partitions và chính sách sử dụng.

### Tập hợp side outputs

Một pipeline có nhánh quarantine/DLQ cũng cần version và số lượng bản ghi đã rẽ nhánh. Nếu quy tắc fail/quarantine đổi, số record “được xử lý hợp lệ” có thể khác. Run manifest cần ghi cả **required side output**, không chỉ output thành công.

## 11. Content digest, integrity và canonical serialization

Để xác minh cùng input bytes:

1. Đọc nguồn **theo version** đã định.
2. Tính SHA-256 trên bytes và so với giá trị đã ghi.
3. Kiểm tra kích thước và format/schema.
4. Xác minh **đủ tập file/partition** theo manifest.
5. Nếu có chunk, kiểm chứng checksum từng chunk và manifest root tương ứng.

Hash bảo đảm khả năng **phát hiện thay đổi khi có đủ source** theo giả định cryptographic, nhưng không tự nói input đúng nghiệp vụ hoặc manifest không bị giả mạo. Trong hệ cần chống sửa trái phép, cân nhắc **ký số/audit append-only và quyền truy cập** để bảo vệ manifest.

### Chuẩn hóa trước khi hash có đánh đổi

- Hash raw bytes có thể thấy thay đổi vô nghĩa về xuống dòng/space nếu source đổi format.
- Hash normalized records giúp so semantic input, nhưng phải pin **normalization rule**.
- Nếu sắp xếp trước hash, sẽ không còn phát hiện thay đổi **thứ tự nguồn**, điều này có thể sai với event delta.
- Nếu dùng Map/Set không có thứ tự định nghĩa rồi hash, checksum có thể thay ngẫu nhiên giữa lần chạy.

Có thể lưu cả hai: `rawContentSha256` để bảo toàn bytes và `canonicalLogicalDigest` để đối soát ngữ nghĩa, với định nghĩa rõ thứ tự/duplicates.

### Độ dài và phân tách trường

Không nên nối `tenantId + "|" + eventId` rồi hash nếu chuỗi có thể chứa `|`: `("A|B","C")` và `("A","B|C")` có thể tạo cùng chuỗi. Dùng encoding có **length prefix**, schema-defined binary format hoặc canonical JSON với escaping đúng và version định dạng.

## 12. Java 17: tái chạy snapshot bất biến với rule version được ghim

Ví dụ độc lập dưới đây dùng **Java 17** để:

- Giữ một danh sách fact bất biến làm snapshot mẫu.
- Validate dữ liệu và phát hiện trùng `(tenantId,eventId)`.
- Ghim `ruleSetId` và ngưỡng lọc `minimumAmount`.
- Tính tổng theo `region` bằng `BigDecimal`.
- Tính checksum input theo **thứ tự nguồn đã chốt** và encoding có length prefix.
- Tính checksum quy tắc và output theo thứ tự khóa ổn định.
- Chạy lại cùng input+rule để so output; đổi rule để thấy khác biệt **có chủ ý**.

**Giới hạn của demo:** nguồn nằm trong List, không phải immutable object storage; không có DB, checkpoint hoặc sink bền vững. Nó minh họa **hợp đồng tính quyết định và provenance** trong một JVM, không phải exactly-once end-to-end.

Lưu thành `ReproducibleBatchDemo.java`:

~~~java
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class ReproducibleBatchDemo {

    record EventKey(String tenantId, String eventId) {}

    record Fact(
            String tenantId,
            String eventId,
            Instant occurredAt,
            String region,
            BigDecimal amount) {

        Fact {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(amount, "amount");
            if (tenantId.isBlank() || eventId.isBlank()
                    || region.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid fact");
            }
        }
    }

    record Snapshot(String id, List<Fact> facts) {
        Snapshot {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(facts, "facts");
            if (id.isBlank()) {
                throw new IllegalArgumentException("Missing snapshot ID");
            }
            facts = List.copyOf(facts);
        }
    }

    record RuleSet(String id, BigDecimal minimumAmount) {
        RuleSet {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(minimumAmount, "minimumAmount");
            if (id.isBlank() || minimumAmount.signum() < 0) {
                throw new IllegalArgumentException("Invalid rule");
            }
        }
    }

    record Report(
            String snapshotId,
            String ruleSetId,
            String inputSha256,
            String ruleSha256,
            int acceptedCount,
            Map<String, BigDecimal> byRegion,
            String outputSha256) {}

    // Không nối chuỗi bằng dấu phân cách mơ hồ.
    static void hashText(MessageDigest digest, String value) {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(4)
                .putInt(encoded.length)
                .array());
        digest.update(encoded);
    }

    static String sha256Hex(MessageDigest digest) {
        byte[] bytes = digest.digest();
        return java.util.HexFormat.of().formatHex(bytes);
    }

    static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    static String decimal(BigDecimal value) {
        // Canonical nội bộ của ví dụ; business thực có thể
        // yêu cầu currency scale và rounding policy riêng.
        return value.stripTrailingZeros().toPlainString();
    }

    static String hashInput(Snapshot snapshot) {
        MessageDigest digest = sha256();
        hashText(digest, "FACTS-V1-ORDERED");
        hashText(digest, String.valueOf(snapshot.facts().size()));

        // Thứ tự List là một phần input contract của ví dụ.
        for (Fact fact : snapshot.facts()) {
            hashText(digest, fact.tenantId());
            hashText(digest, fact.eventId());
            hashText(digest, fact.occurredAt().toString());
            hashText(digest, fact.region());
            hashText(digest, decimal(fact.amount()));
        }
        return sha256Hex(digest);
    }

    static String hashRule(RuleSet rule) {
        MessageDigest digest = sha256();
        hashText(digest, "RULES-V1");
        hashText(digest, rule.id());
        hashText(digest, decimal(rule.minimumAmount()));
        return sha256Hex(digest);
    }

    static String hashOutput(
            Map<String, BigDecimal> totals, int acceptedCount) {

        MessageDigest digest = sha256();
        hashText(digest, "OUTPUT-V1-SORTED-BY-REGION");
        hashText(digest, String.valueOf(acceptedCount));

        new TreeMap<>(totals).forEach((region, amount) -> {
            hashText(digest, region);
            hashText(digest, decimal(amount));
        });
        return sha256Hex(digest);
    }

    static Report evaluate(Snapshot snapshot, RuleSet rule) {
        // Kiểm tra toàn bộ input TRƯỚC khi lọc;
        // tránh duplicate bị che bởi filter mới.
        Set<EventKey> seen = new HashSet<>();
        for (Fact fact : snapshot.facts()) {
            if (!seen.add(
                    new EventKey(fact.tenantId(), fact.eventId()))) {
                throw new IllegalStateException(
                        "Duplicate source identity: " + fact.eventId());
            }
        }

        List<Fact> accepted = snapshot.facts().stream()
                .filter(fact -> fact.amount().compareTo(
                        rule.minimumAmount()) >= 0)
                .toList();

        Map<String, BigDecimal> grouped = accepted.stream()
                .collect(Collectors.groupingBy(
                        Fact::region,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Fact::amount,
                                BigDecimal::add)));

        Map<String, BigDecimal> stable = Map.copyOf(grouped);

        return new Report(
                snapshot.id(),
                rule.id(),
                hashInput(snapshot),
                hashRule(rule),
                accepted.size(),
                stable,
                hashOutput(stable, accepted.size()));
    }

    public static void main(String[] args) {
        Snapshot snapshot = new Snapshot(
                "orders-snapshot-001",
                List.of(
                        new Fact("T1", "E1",
                                Instant.parse("2026-11-15T10:01:00Z"),
                                "VN", new BigDecimal("200.00")),
                        new Fact("T1", "E2",
                                Instant.parse("2026-11-15T10:02:00Z"),
                                "SG", new BigDecimal("120.00")),
                        new Fact("T1", "E3",
                                Instant.parse("2026-11-15T10:03:00Z"),
                                "VN", new BigDecimal("50.00"))));

        RuleSet v1 = new RuleSet(
                "sales-min-v1", new BigDecimal("100.00"));
        RuleSet v2 = new RuleSet(
                "sales-min-v2", new BigDecimal("150.00"));

        Report first = evaluate(snapshot, v1);
        Report replay = evaluate(snapshot, v1);
        Report changedRule = evaluate(snapshot, v2);

        System.out.println("REPLAY_MATCH=" + first.equals(replay));
        System.out.println(
                "V1 accepted=" + first.acceptedCount()
                + " totals=" + new TreeMap<>(first.byRegion()));
        System.out.println(
                "V2 accepted=" + changedRule.acceptedCount()
                + " totals=" + new TreeMap<>(changedRule.byRegion()));
        System.out.println(
                "SAME_INPUT=" + first.inputSha256().equals(
                        changedRule.inputSha256()));
        System.out.println(
                "SAME_RULE=" + first.ruleSha256().equals(
                        changedRule.ruleSha256()));
    }
}
~~~

Output có ý nghĩa:

~~~text
REPLAY_MATCH=true
V1 accepted=2 totals={SG=120.00, VN=200.00}
V2 accepted=1 totals={VN=200.00}
SAME_INPUT=true
SAME_RULE=false
~~~

Nếu giữ cùng rule và snapshot, cả `inputSha256`, `ruleSha256` và `outputSha256` phải giống nhau trong phạm vi canonicalization của chương trình. Khi đổi v1→v2, **input không đổi** nhưng **rule digest** và output thay đổi — đây là một **restatement có kiểm soát**, không phải pipeline tự nhiên mất tính quyết định.

### Những điều ví dụ chưa làm

- Không tự xác minh bytes của nguồn trên filesystem; `Snapshot.id` là tên do code cung cấp.
- Không có reference temporal lookup; khi thêm join cần pin snapshot/historical policy.
- Không lưu code artifact digest hay effective config từ môi trường thật.
- Không xử lý input chia partition, late events, watermark và checkpoint.
- Không chống thay đổi nguồn giữa hai lần load; chỉ minh họa dùng một List bất biến trong một lần chạy.
- `BigDecimal` được canonicalize qua `stripTrailingZeros`; nếu scale là nghĩa nghiệp vụ bắt buộc, phải đổi canonical policy.
- Nếu cần byte-identical file, cần thêm quy tắc sort rows, serialize, encoding, newline và metadata.
- Không gửi output ra sink nên không chứng minh idempotent commit.
- `Map.copyOf` không hứa iteration order; hàm output checksum **sort bằng `TreeMap`** trước khi hash.
- Kiểm tra duplicate theo `(tenantId,eventId)` chỉ là một hợp đồng mẫu; nguồn khác có thể dùng event ID toàn cục hoặc versioned events.

## 13. Tái chạy batch: từ run manifest đến kết quả đối soát

Một quy trình tái tính đáng tin cậy nên có **hai nhánh khác nhau**: tính toán trong môi trường kiểm chứng và công bố kết quả cho người dùng.

~~~mermaid
flowchart TD
    A[Chọn run đã commit] --> B[Đọc immutable run manifest]
    B --> C[Kiểm tra còn đủ input + reference + rule + code]
    C --> D[Pin snapshot / artifact / effective config]
    D --> E[Đọc dữ liệu và xác minh hash/record count]
    E --> F[Chạy processing trong staging cô lập]
    F --> G[So semantic/byte outputs + side outputs]
    G --> H{Đúng hợp đồng?}
    H -->|Khớp| I[Lưu verification report]
    H -->|Sai| J[Lưu diff + điều tra]
    I --> K{Có yêu cầu publish?}
    K -->|Không| L[Giữ nguyên output production]
    K -->|Có| M[Approval/policy + atomic publish version mới]
~~~

### Quy trình từng bước

1. **Tìm đúng run:** chọn `runId`, `manifestVersion` và trạng thái đã commit. Không chọn “bản báo cáo mới nhất” theo tên file tùy ý.
2. **Kiểm tra tiền điều kiện:** mọi input object versions và schema/decoder artifact còn truy cập được; reference snapshots/rule artifacts không bị sửa tại chỗ.
3. **Xác minh nguồn:** đọc theo danh sách và thứ tự trong manifest, tính checksum, kiểm tra size/count, phát hiện thiếu/thừa file và duplicate source ranges.
4. **Dựng môi trường tương thích:** cố định image/code digest, effective config, timezone, locale, numeric and output contracts.
5. **Tái xử lý tách biệt:** không ghi vào sink nghiệp vụ đang live; ghi vào staging namespace mới theo `replayRunId`.
6. **Đối soát nhiều lớp:** số input, hợp lệ/quarantine/duplicate, tổng từng nhóm, state version, final output và hash.
7. **Ghi kết quả xác minh:** `REPLAY_MATCHED`, `SEMANTIC_MATCHED_WITH_FORMAT_DIFF` hoặc `REPLAY_MISMATCH`, kèm manifest của chính lần replay.
8. **Nếu cần điều chỉnh:** công bố revision mới theo chính sách, không overwrite âm thầm hoặc gọi lại API có side effect thiếu idempotency.

### Cần lưu cả “tại sao một fact bị loại”

Một sự kiện không có trong output có thể do:

- Không có trong source snapshot;
- bị lọc theo `minimumAmount`;
- bị dedup với một event có ID trùng;
- parse/schema không hợp lệ;
- thiếu reference nên PENDING/UNMATCHED;
- đến muộn quá horizon;
- bị routing/quarantine bởi một rule khác.

Vì vậy khi điều tra, chỉ so checksum của file tổng cuối **không đủ**. Cần số lượng và lý do theo stage, version policy, và khả năng truy vết một fact logic qua các nhánh.

## 14. Streaming replay: snapshot trạng thái và source-range vector

Trong stream liên tục, một công việc có thể không bao giờ “kết thúc”. Muốn tái hiện một khoảng hữu hạn phải định nghĩa **ranh giới bắt đầu, ranh giới kết thúc và trạng thái ở biên**.

Một checkpoint của một processor stateful có thể bao gồm:

~~~text
Checkpoint C-42:
  input P0 nextOffset = 700
  input P1 nextOffset = 900
  reference CDC logPosition = LSN-88
  dedup state checkpoint = D-42
  keyed/window state checkpoint = W-42
  watermark/timer state = T-42
  output committed checkpoint = O-42

Replay to C-43:
  input P0 up to nextOffset = 730
  input P1 up to nextOffset = 920
  reference changes up to LSN-95
~~~

Nếu chọn khởi động lại từ checkpoint C-42, phải khôi phục **đúng state tương ứng**, không khôi phục state mới từ C-43 trong khi đọc lại offset cũ mà không có cơ chế được định nghĩa. Ngược lại, muốn tái tính từ **đầu lịch sử**, có thể dựng lại state từ input đầy đủ và rule version, nhưng chi phí rất lớn.

### Checkpoint không phải archive replay vĩnh viễn

Một checkpoint phục vụ **khôi phục gần hiện tại** có thể bị thay thế/xóa theo retention. Một source log cũng có thể được compacted hoặc xóa event cũ. Nếu muốn replay một năm sau, cần một **replay archive** theo chính sách lưu trữ lâu dài, không suy rằng checkpoint hoặc consumer offset bảo đảm dữ liệu còn tồn tại.

Đặc biệt với CDC, một compacted topic hiện tại có thể tái dựng **latest state** nhưng không giữ mọi phiên bản giá lịch sử; không đủ để tái hiện temporal join có sửa hồi tố.

### Chọn semantic replay

- **Recovery replay:** lặp lại records chưa commit sau crash, giữ logical output tương đương; idempotency tại sink.
- **Audit replay:** dựng bản kết quả đã chốt theo rule/reference/source snapshot cũ.
- **Reprocessing with new rules:** dùng cùng input nhưng phiên bản mới, ghi output mới và diff với bản cũ.
- **Historical correction:** kết hợp late events/ref updates được phép, phát retraction/upsert hoặc restatement.
- **Forensic trace replay:** cần mô phỏng thứ tự xử lý/side effects nhằm tái hiện lỗi đua; đầu vào + rule chưa chắc đủ nếu không giữ trace interleaving.

Không gọi các chế độ này cùng một tên “chạy lại” rồi kỳ vọng kết quả luôn giống nhau.

## 15. Java 17: kiểm tra tập offset-range theo partition

Ví dụ `OffsetRangeManifestDemo.java` minh họa cách mô tả khoảng input **theo từng topic/partition**, kiểm tra các range hợp lệ và tạo biểu diễn ổn định cho manifest.

Đây là **ví dụ cho metadata**; không tự đọc broker và không dùng range arithmetic để tính chính xác số records trong log bị compacted.

~~~java
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class OffsetRangeManifestDemo {

    record TopicPartition(String topic, int partition) {
        TopicPartition {
            Objects.requireNonNull(topic, "topic");
            if (topic.isBlank() || partition < 0) {
                throw new IllegalArgumentException(
                        "Invalid topic/partition");
            }
        }
    }

    record OffsetRange(
            TopicPartition owner, long startOffset, long endNextOffset) {
        OffsetRange {
            Objects.requireNonNull(owner, "owner");
            if (startOffset < 0 || endNextOffset < startOffset) {
                throw new IllegalArgumentException("Invalid offset range");
            }
        }

        boolean isEmpty() {
            return startOffset == endNextOffset;
        }
    }

    static List<OffsetRange> canonicalize(List<OffsetRange> ranges) {
        Objects.requireNonNull(ranges, "ranges");

        Set<TopicPartition> seen = new HashSet<>();
        for (OffsetRange range : ranges) {
            Objects.requireNonNull(range, "range");
            if (!seen.add(range.owner())) {
                throw new IllegalArgumentException(
                        "Duplicate range for " + range.owner());
            }
        }

        return ranges.stream()
                .sorted(Comparator
                        .comparing((OffsetRange r) -> r.owner().topic())
                        .thenComparingInt(r -> r.owner().partition()))
                .toList();
    }

    public static void main(String[] args) {
        List<OffsetRange> fixed = canonicalize(List.of(
                new OffsetRange(
                        new TopicPartition("orders", 2), 300, 340),
                new OffsetRange(
                        new TopicPartition("orders", 0), 100, 180),
                new OffsetRange(
                        new TopicPartition("orders", 1), 80, 130)));

        for (OffsetRange range : fixed) {
            System.out.printf("%s/P%d: [%d,%d)%n",
                    range.owner().topic(),
                    range.owner().partition(),
                    range.startOffset(),
                    range.endNextOffset());
        }

        System.out.println(
                "RANGE_COUNT=" + fixed.size());
    }
}
~~~

Output minh họa ổn định:

~~~text
orders/P0: [100,180)
orders/P1: [80,130)
orders/P2: [300,340)
RANGE_COUNT=3
~~~

**Không suy record count bằng cách cộng `endNextOffset-startOffset`** trong mọi nguồn: offsets là vị trí log, không phải ID liên tục của business events. Ngoài range cần ghi source cluster/instance, isolation level, consumer-group semantics, topic identity và schema version. Với nhiều ranges cho cùng partition ở các giai đoạn khác nhau, phải xác định chính sách gộp/overlap thay vì dùng ví dụ đơn giản này.

## 16. Rule evolution và schema evolution phải được quản trị tách biệt

Giả sử input từ version schema v1 có field:

~~~json
{"eventId":"E1","amount":"200.00","currency":"USD"}
~~~

Schema v2 đổi thành:

~~~json
{"id":"E1","amountMinorUnits":20000,"currency":"USD"}
~~~

Nếu replay bằng **decoder chỉ hiểu v2**, event cũ có thể bị đọc sai hoặc bị loại. Quy tắc lọc `amount >= 100` cũng có thể sai đơn vị nếu parser lấy `20000` mà coi là major units.

### Cần pin schema và decoder/adapter

- Schema ID hoặc immutable schema content.
- Encoding, charset, decimal/currency units, nullable fields và default semantics.
- Version của parser/normalizer/migration function.
- Những field được bỏ/đổi tên và cách giữ unknown fields.
- Event key schema và stable partitioning serialization.
- Validation policy: reject/quarantine/migrate tại thời điểm nào?

Một chiến lược là dựng **canonical logical event** phiên bản ổn định từ raw bytes và parser có version. Nhưng nếu chỉ lưu canonical event, có thể không tái hiện được một bug parser trong quá khứ. Nếu cần forensic/audit, có thể giữ cả **raw source snapshot** lẫn **normalized snapshot** theo retention phù hợp.

### Quy tắc cũ trên schema mới không luôn tương đương

Ngay cả khi chương trình compile, ý nghĩa có thể đổi khi:

- Trường tiền chuyển từ double sang BigDecimal;
- timestamp chuyển từ local time sang UTC;
- null trước đây được coi là “không có” nhưng schema mới gán default;
- giới hạn độ dài/Unicode normalization thay đổi;
- composite key có thêm tenant ID;
- enum mới khiến rule cũ rơi vào default branch.

Khi đổi schema/rule, chạy **golden datasets** qua phiên bản cũ và mới, ghi expected differences thay vì chỉ nhìn compiler có báo lỗi không.

## 17. External API và biến động dữ liệu tham chiếu

Một phép lookup trực tiếp tới endpoint `GET /rates/latest` không đủ để tái hiện:

~~~text
11:00: API trả USD/VND = 25.200
11:10: API trả USD/VND = 25.250
Replay hôm sau: API trả 25.300
~~~

Cùng fact, cùng application code vẫn có thể tạo tổng khác.

Các lựa chọn:

| Nhu cầu | Cách đáp ứng |
|---|---|
| Reproduce y hệt report cũ | Pin tỷ giá/reference snapshot ID được lưu |
| Dùng lịch sử tại event time | Lookup versioned by valid time, có lưu lịch sử |
| As-known-at cutoff | Bitemporal reference/commit-version snapshot |
| API không hỗ trợ lịch sử | Lưu response có provenance và quyền sử dụng phù hợp |
| API chỉ có “latest” | Chỉ hứa current-at-processing-time, không hứa replay lịch sử |
| API lỗi khi chạy lại | Không tự biến missing/timeout thành giá 0 hoặc dữ liệu mới |

Nếu dùng cache, ghi cache/reference version thực sự được dùng khi output đòi historical replay. Cache TTL không chứng minh một phiên bản nguồn đã được chốt; worker khác nhau có thể nhìn các snapshot khác.

### Quy tắc được triển khai qua feature flag

Nếu một feature flag thay đổi giữa batch mà manifest chỉ ghi “flag enabled vào cuối run”, sẽ không thể tái hiện những fact đã xử lý khi flag còn disabled. Có thể:

- **Pin effective configuration cho cả run**; hoặc
- Ghi **version/decision provenance theo fact** khi hợp đồng cho phép config thay đổi online.

Giữ một Git commit hash không ghi lại quyết định của remote feature flag là chưa đủ.

## 18. Timestamp, timezone, cửa sổ và late events

Một sự kiện có thể chứa:

~~~text
occurredAt = 2026-11-15T23:59:30Z
ingestedAt = 2026-11-16T00:01:00Z
processedAt = 2026-11-16T00:01:20Z
~~~

Nếu báo cáo nhóm theo ngày UTC, event thuộc **15/11**; nếu theo giờ Việt Nam (UTC+7), event thuộc **16/11**. Hai kết quả có thể đều đúng dưới hai chính sách khác nhau.

Cần lưu:

- `ZoneId` nghiệp vụ và calendar/version nếu cần.
- Dùng event time hay ingestion/processing time để gán ngày/window?
- Window type: tumbling, sliding, session; duration, offset, start/end convention.
- Allowed lateness/horizon và waterfall/watermark trigger policy.
- Khi late record tới sau publish: drop có audit, side output, upsert/retraction hay bản báo cáo điều chỉnh?
- Cutoff của input snapshot và **thời điểm hệ thống biết reference**.

Một replay byte-for-byte có thể cần giữ cả thứ tự các trigger/timers nếu output bao gồm các bản cập nhật tạm thời của streaming; chỉ giữ **final aggregate semantic state** có thể ít ràng buộc hơn.

### “Window đã final” không đồng nghĩa lịch sử bất biến tuyệt đối

Một watermark chỉ là cam kết theo **chính sách quan sát thời gian và độ trễ**, không chứng minh sẽ không có backfill hay bản sửa reference trong tương lai. Nếu nguồn cho phép correction 30 ngày, retention và manifest phải nêu rõ việc tính lại sau cửa sổ đã công bố được quản lý như thế nào.

## 19. Output versioning và atomic publish để replay không phá dữ liệu live

Một rủi ro nghiêm trọng: người vận hành chạy lại report cũ nhưng pipeline **ghi trực tiếp vào bảng tổng đang phục vụ production**.

~~~text
Production report v1 (đã chốt)
      |
      +-- Replay job ghi DELETE + INSERT trực tiếp
                |
                +-- job lỗi giữa chừng
                      -> người dùng nhìn dữ liệu thiếu/trộn version
~~~

Nên tách **compute** và **publication**:

1. Gán `replayRunId` riêng; không dùng lại cùng job attempt ID.
2. Đọc immutable source và pinned rule/reference.
3. Ghi output vào **staging** có namespace riêng.
4. Đối soát count, sums, checksum, side outputs và manifest.
5. Đánh dấu staging ready; công bố **atomic theo khả năng storage**, ví dụ đổi pointer tới snapshot đã commit.
6. Nếu cần thay report, lưu bản cũ và tạo revision/new commit ID có lineage.
7. Retry publish phải idempotent; không tăng bản báo cáo mới vô hạn chỉ vì ACK thất lạc.

### Các kiểu sink khác nhau

| Sink | Hướng xử lý replay |
|---|---|
| File/object store | Ghi vào prefix/version mới; commit manifest/pointer sau khi đủ files |
| Database upsert | Khóa `(reportId,revision,groupKey)` và transactional/conditional writes |
| Append-only changelog | Event correction có stable ID, sequence và semantics retract/add |
| External payment/notification API | Tách replay analytics khỏi side effects, idempotency key và kiểm soát quyền |
| Streaming dashboard | Upsert current state và giữ audit revision cho mỗi correction |

Gọi một transaction theo từng record **không** có nghĩa toàn bộ report được publish atomically. Phải xác định mức atomicity theo **bản kết quả logic**.

## 20. Crash matrix: đúng thứ tự nhưng vẫn cần idempotency

| Thời điểm lỗi | Nguy cơ | Phòng tránh |
|---|---|---|
| Source đã đọc, chưa ghi staging | Replay từ vị trí an toàn | Không commit source quá sớm |
| Một nửa output staging đã viết | Publish thiếu | Manifest staging + atomic finalize |
| Sink đã commit, checkpoint chưa commit | Replay ghi trùng | Idempotent output key/revision/transaction |
| Checkpoint tiến, sink chưa commit | Bỏ mất output | Coordinated checkpoint/commit protocol |
| Quarantine cần ghi nhưng ghi lỗi | Bỏ record sai không có audit | Required side-output commit theo hợp đồng |
| Rule artifact bị thay trong run | Một report có hai logic | Pin effective config/artifact trước chạy |
| Reference CDC đến trễ | Join khác khi replay | Snapshot/history version, correction policy |
| Worker rebalance | Hai worker cùng ghi | Fencing/generation và restore state |
| Retention source đã hết | Không có bytes cần tái tính | Archive/backfill hoặc báo không thể replay |
| Manifest ghi `COMPLETED` sớm | Báo thành công giả | Chỉ finalize sau sink + validation commit |

**“Exactly-once processing” phải được định nghĩa theo phạm vi:** một broker có thể bảo đảm transaction bên trong broker, nhưng không tự khiến mọi API/DB ngoài trở thành atomic. Tính tái hiện output và tính idempotent side effects là **hai vấn đề riêng** cần giải cùng nhau.

## 21. Đối soát theo nhiều tầng để tìm nguồn sai khác

Với batch hữu hạn, một bảng đối soát minh họa:

~~~text
INPUT PHYSICAL RECORDS:              10.000
  parse_invalid:                       100
  parsed_valid:                       9.900

VALID PARSED RECORDS:
  logical_duplicate:                    40
  unique_valid:                        9.860

UNIQUE VALID:
  accepted_by_rule:                   9.000
  filtered_by_rule:                     800
  pending_or_quarantined_reference:       60

AGGREGATED OUTPUT:
  current_contribution_facts:         9.000
  group_count:                           12
~~~

Bảng chỉ minh họa các trạng thái **được phân loại loại trừ nhau** ở một checkpoint. Nếu policy cho phép một fact **PENDING** rồi sau đó thành MATCHED, không được cộng hai lần nó khi đối soát snapshot hiện hành.

### Những bất biến quan trọng

~~~text
inputPhysicalRecords =
    parseInvalid + parsedValid

parsedValid =
    duplicatesExcluded + uniqueValid

uniqueValid =
    accepted + filtered + pendingOrQuarantined

finalAggregate(group) =
    SUM(currentContribution(uniqueEventId, group))
~~~

Các đẳng thức cần được thiết kế theo **chính sách nghiệp vụ cụ thể**: chẳng hạn explode một order thành nhiều line items sẽ thay đổi grain và output count; không thể đòi số records sau `flatMap` bằng số order đầu vào.

### So sánh theo mức

1. **Source integrity:** bytes/digests, snapshot versions, tập files/ranges.
2. **Schema:** record count, parse failures, null/invalid distributions.
3. **Logic:** accepted/filtered/dedup/conflict per reason.
4. **Reference:** matched/unmatched, version/as-of consistency.
5. **Aggregate:** totals/min/max/count, group-key universe.
6. **Output:** normalized rows, serial order, hash, revision/commit ID.
7. **Side effects:** các bản correction/quarantine đã commit hợp lệ.

Khi output khác, việc kiểm tra từ tầng nguồn xuống dần giúp khoanh vùng thay vì tùy tiện tăng retry hoặc bỏ qua sai khác.

## 22. Lưu trữ, vòng đời và hạn chế quyền truy cập

Giữ nguồn để tái hiện **không** đồng nghĩa được phép giữ mọi thông tin vĩnh viễn.

Một chính sách retention phải cân bằng:

- **Thời hạn cần kiểm toán/replay:** có phải dựng lại báo cáo tháng trước hay năm trước?
- **Nguồn có thể xóa:** log broker, database time travel, object lifecycle.
- **Dữ liệu cá nhân/nhạy cảm:** quyền truy cập, mục đích xử lý, xóa theo yêu cầu và quy định.
- **Encryption và key management:** lưu ở đâu, ai có thể giải mã/khôi phục?
- **Chi phí:** raw payload lớn, storage tiering, dedup object, compression.
- **Khả năng khôi phục:** có kiểm tra định kỳ rằng archive thật sự đọc và giải mã được không?
- **Phụ thuộc rule/reference:** giữ input mà xóa rule artifact hoặc giá lịch sử vẫn không replay đủ.
- **Quyền công bố lại:** code hoặc policy cũ có thể bị vô hiệu vì yêu cầu tuân thủ.

### Một chính sách có thể phân tầng

| Tầng | Ví dụ mục đích | Điều kiện |
|---|---|---|
| Hot processing state | Retry trong vài giờ/ngày | Checkpoint, state TTL và broker lag |
| Replay input archive | Tái hiện báo cáo trong thời hạn | Immutable snapshots + hashes, có kiểm soát |
| Audit metadata | Giải thích đã dùng gì mà không giữ toàn bộ payload | Manifest, policy versions, counts, digests |
| Controlled deletion | Xóa dữ liệu theo quyền và quy định | Ghi rõ khả năng replay bị giảm, không lén giữ bản không được phép |

Nếu dữ liệu phải được xóa hợp lệ, có thể **không còn được phép** tái hiện bit-for-bit báo cáo chứa nội dung đó. Cần báo rõ trạng thái `REPLAY_UNAVAILABLE_DUE_TO_RETENTION` hoặc lý do tương đương, và giữ mức chứng cứ **được phép** thay vì tự sao chép dữ liệu để né yêu cầu xóa.

### Digest có thể vẫn nhạy cảm

Một hash của trường có miền giá trị nhỏ (ví dụ một số loại trạng thái) có thể bị dò. Không coi mọi digest đều ẩn danh. Cần chính sách phân quyền, salt/HMAC khi phù hợp, log hygiene và không đưa payload chứa dữ liệu nhạy cảm vào metrics labels.

## 23. Chứng cứ và chuỗi trách nhiệm (*audit lineage*)

Một kết quả tổng hợp có thể có lineage:

~~~text
Report R1
 ├── source snapshot O-71
 │    ├── file object/version A
 │    ├── file object/version B
 │    └── source schema orders-v3
 ├── reference snapshot P-42
 ├── rule artifact sales-min-v1 + digest
 ├── code artifact digest
 ├── runtime/config snapshot
 ├── excluded records + reason counts
 ├── output commit ID C-218
 └── verifier V-1: semantic MATCHED
~~~

Cần phân biệt **hệ thống biết đường dẫn tới artifact** và **hệ thống thực sự còn truy cập/đọc được artifact**. Một audit log có tên source nhưng bytes đã hết retention vẫn có thể giúp giải thích, nhưng không đủ để rebuild.

### Bảo vệ manifest khỏi chỉnh sửa ngoài ý muốn

- Chỉ người/role được phép mới tạo/công bố run manifest.
- Lưu version bất biến hoặc append-only history thay vì sửa ghi đè.
- Có thể ký manifest/output digest trong hệ cần tamper evidence.
- Ghi người/tác vụ đã phê duyệt restatement và vì sao.
- Tách identity của job, attempt, source snapshot, result revision và audit verification.
- Không ghi secret/API token vào manifest; chỉ ghi reference tới secret version khi an toàn và cần thiết.

Một hash **không thể thay thế kiểm soát truy cập**: ai có thể thay cả data lẫn expected hash vẫn có thể làm hệ thống tự kiểm tra thành công nếu manifest không được bảo vệ.

## 24. Case study: tái hiện báo cáo doanh thu sau một bản sửa giá hồi tố

Giả sử báo cáo ngày D đã chốt lúc 23:59 theo:

~~~text
Fact input snapshot O-71
Price reference snapshot P-42
RuleSet sales-min-v1
Code artifact A-7
Output report R1
~~~

Ngày D+1, source nhận giá sửa hồi tố từ thời điểm trong ngày D và tạo reference snapshot P-43. Có hai nhu cầu khác nhau:

### Yêu cầu A: chứng minh R1 đã tính đúng theo dữ liệu biết lúc chốt

- Đọc lại `O-71`, `P-42`, `sales-min-v1` và `A-7`.
- Chạy trong staging, đối soát count/totals và output digest.
- Nếu khớp, ghi verification report liên kết `R1`.
- **Không** thay R1 chỉ vì hiện nay bảng giá P-43 mới hơn.

### Yêu cầu B: phát hành báo cáo điều chỉnh dùng giá hợp lệ mới

- Giữ fact snapshot `O-71` theo chính sách, chọn reference `P-43`.
- Giữ rule cũ hay nâng rule phải được chỉ định rõ.
- Ghi manifest **mới** và kết quả `R2`, cùng phần chênh lệch theo group và lý do.
- Công bố R2 theo approval/commit policy; ghi `supersedes R1` nếu tương ứng.
- Người dùng có thể xem R1 as-known-at và R2 restated mà không trộn hai version.

Nếu doanh thu R2 thấp hơn, không tự kết luận R1 xử lý sai tại thời điểm công bố. Có thể R1 là snapshot lịch sử hợp lệ còn R2 là bản điều chỉnh. **Tính đúng phải gắn với version và ngữ nghĩa report**.

### Nếu E2 bị xóa hợp lệ khỏi archive

Quy trình phải áp dụng chính sách retention/quyền tương ứng. Không được dùng bản sao trái phép để “tái hiện cho bằng được”; có thể chỉ xác minh phần metadata còn cho phép và thông báo giới hạn khả năng replay.

## 25. Metrics và cảnh báo khả năng tái hiện

| Metric/kiểm tra | Ý nghĩa |
|---|---|
| `manifest_missing_fields_total` | Run thiếu provenance bắt buộc |
| `input_snapshot_verification_failures_total` | Source version/hash không khớp |
| `input_snapshot_missing_objects_total` | File/range không còn đọc được |
| `input_manifest_record_count_diff` | Count không khớp hợp đồng |
| `rule_artifact_resolution_failures_total` | Rule ID không còn nội dung |
| `rule_digest_mismatches_total` | Rule bị thay hoặc canonicalization sai |
| `code_artifact_missing_total` | Không còn image/binary cần replay |
| `reference_snapshot_missing_total` | Bảng tham chiếu cũ không còn |
| `replay_started_total{mode}` | Mức sử dụng replay theo chế độ |
| `replay_finished_total{status}` | MATCHED/MISMATCHED/UNAVAILABLE |
| `replay_output_semantic_diff_total` | Đầu ra khác theo business contract |
| `replay_output_byte_diff_total` | Bytes khác dù có thể semantic equal |
| `replay_duration_seconds` | Thời gian tái tính |
| `replay_oldest_reproducible_age_days` | Horizon replay còn thực sự truy cập được |
| `report_restatement_total{reason}` | Bản điều chỉnh có ghi nhận lý do |
| `checkpoint_state_restore_failures_total` | Phục hồi streaming state lỗi |
| `output_publication_failures_total` | Publish thiếu/transaction lỗi |
| `result_idempotency_conflicts_total` | Result version/key bị tranh chấp |
| `audit_manifest_signature_failures_total` | Chứng cứ bị sai hoặc không xác thực |

**Không dùng `eventId`, `customerId` hoặc `runId` với cardinality không giới hạn làm nhãn metric**. Chi tiết một run có thể được lưu ở log/audit database hoặc trace theo quyền truy cập.

### Cảnh báo ưu tiên

- Retention của source sắp ngắn hơn audit/replay horizon đã hứa.
- Rule hoặc code artifact được tham chiếu trong manifest sắp bị dọn.
- Input object version không còn truy cập được dù report vẫn thuộc thời hạn tái tính.
- Một run được đánh dấu `COMPLETED` nhưng thiếu output digest/commit chứng thực.
- Replay cùng snapshot và rule cho kết quả semantic khác.
- Một bản report bị publish với hai manifest IDs không tương thích.
- Sink có correction đã ghi nhưng checkpoint/trạng thái result revision không phù hợp.
- Bất kỳ rule set nào có thể bị chỉnh sửa tại chỗ mà vẫn giữ nguyên ID/digest.

## 26. Ma trận kiểm thử tái hiện kết quả

| Ca kiểm thử | Dữ liệu/thao tác | Kỳ vọng |
|---|---|---|
| Cùng input + rule | Replay v1 hai lần | Semantic output và digest ổn định |
| Rule version đổi | v1 min100 → v2 min150 | Same input hash, different rule/output |
| Rule ID giữ, nội dung bị sửa | Thay threshold nhưng không đổi ID | Digest mismatch, không coi là cùng rule |
| Input file bị overwrite | Cùng path nhưng bytes khác | Input digest/version mismatch |
| Thiếu một object | Manifest hai file, storage còn một | Fail với reason; không publish FULL |
| File có thêm record | Object version mới nhưng ID snapshot cũ | Verify fail hoặc tạo snapshot mới |
| Input file order đổi | Hai files cùng bytes khác order | Theo ordering contract: raw ordered digest khác hoặc semantic compare |
| Trùng input range | Hai chunk overlap | Phát hiện double count bằng manifest/source positions |
| Trùng event ID | Hai fact same namespace/eventId | Dedup/conflict policy đúng |
| Same ID khác payload | E1 amount 100 rồi 200 | Conflict; không last-arrival-wins tùy tiện |
| Schema version cũ | Input v1, decoder v2 | Dùng adapter pinned hoặc báo unsupported |
| Numeric scale đổi | 100.0 vs 100.00 | Theo decimal canonical/numeric contract |
| Floating-point parallelism | Đảo thứ tự tổng double | Nêu tolerance hoặc dùng số học chính xác |
| HashMap iteration đổi | Export group không sort | Byte check phát hiện; sort canonical |
| Timestamp không có zone | Locale/host khác | Fail hoặc timezone rule pinned |
| API latest đổi giá | Replay hôm sau | Không gọi là reproducible nếu không pin reference |
| Cache refresh giữa batch | Một nửa fact dùng ref v42, còn lại v43 | Detect mixed reference hoặc per-fact provenance |
| CDC lag/sửa hồi tố | Price valid time cũ, commit mới | As-known-at vs restated khác đúng hợp đồng |
| Tombstone/delete | Reference hiện hành bị xóa | Replay lịch sử theo retention/validity |
| Fact đến muộn | Event time trong window cũ | Late policy và correction được version hóa |
| Watermark khác | Trigger time/interleaving khác | Phân biệt final semantic và byte trace |
| Consumer restart | Restore state + offset checkpoint | Không mất/nhân contributions |
| Offset hai partition | P0/100, P1/200 | Không coi 200 là global cursor |
| Offset gap do compaction | end-start khác records | Không lấy offset diff làm count |
| Sink ghi rồi crash | Replay event | Idempotent upsert/correct aggregate |
| Checkpoint trước sink | Crash ở ranh giới lỗi | Không mất output trong accepted protocol |
| Output staging một nửa | Job lỗi giữa ghi | Không publish half result |
| Quarantine sink lỗi | Record invalid chưa audit commit | Không mark full success nếu side output required |
| Worker rebalance | Old owner vẫn ghi | Fencing/conditional write |
| Cấu hình flag đổi | Config trong lúc run | Snapshot pin hoặc per-fact decision version |
| Missing code artifact | Đã hết retention image | Báo REPLAY_UNAVAILABLE, không giả kết quả |
| Storage không được phép truy cập | Quyền đã thu hồi hợp lệ | Không bypass kiểm soát bảo mật |
| Right-to-delete | Payload bị xóa theo chính sách | Giảm mức reproduction và báo giới hạn |
| Semantic equal, bytes khác | Đổi row order | Phân loại đúng mức match |
| Restatement hợp lệ | Cùng fact, ref v42→v43 | Tạo R2, giữ lineage R1 |
| Input rỗng đã chốt | Không có records | Output rỗng đúng contract, manifest vẫn đầy đủ |
| Source idle nhưng chưa final | Không có message tạm thời | Không coi nguồn đã kết thúc |

### Kiểm thử bất biến

Với một input snapshot hữu hạn và **định nghĩa trạng thái loại trừ lẫn nhau**:

~~~text
expectedSourcePositions = consumedSourcePositions (theo manifest)
verifiedInputDigest = declaredInputDigest

parsedValid + parseInvalid = physicalInputRecords
uniqueValid + duplicatesExcluded = parsedValid
accepted + filtered + pendingOrQuarantined = uniqueValid

aggregate(groups) = SUM(current contributions of unique accepted facts)
committedOutputDigest = declaredOutputDigest
replaySemanticResult = originalSemanticResult
    WHEN all semantic dependencies are identical
~~~

Các đẳng thức phải được điều chỉnh nếu `flatMap` làm đổi grain, join có nhiều kết quả hoặc window có retraction/correction. Không thể chỉ đếm cuối pipeline và bỏ qua nguồn/chunk bị mất.

## 27. Sai lầm thường gặp

1. **Chỉ lưu số tổng cuối cùng:** không biết tập fact nào đã tạo số đó.
2. **Chỉ lưu source path, không lưu object version/digest:** file có thể bị overwrite.
3. **Chỉ lưu “đã đọc topic orders”** mà không lưu topic/partition/offset ranges.
4. **Coi consumer offset là timestamp toàn cục:** sai với nhiều partition.
5. **Lấy fetched position làm committed position:** crash có thể bỏ event.
6. **Coi checkpoint là archive lâu dài:** log/checkpoint có retention riêng.
7. **Giữ ID rule mà cho sửa nội dung tại chỗ:** ID không bảo đảm cùng công thức.
8. **Chỉ pin code Git commit:** effective config, thư viện và remote feature flag có thể đổi.
9. **Không version hóa schema/parser:** replay input cũ có thể bị giải mã sai.
10. **Không pin reference lookup:** latest API làm output đổi dù input facts không đổi.
11. **Gọi mọi temporal join là latest lookup:** ngữ nghĩa as-of và as-known-at khác nhau.
12. **Sử dụng `Instant.now()` trong rule không ghi cutoff:** replay phụ thuộc đồng hồ.
13. **Dùng `HashMap` iteration làm thứ tự xuất file:** byte hash có thể khác.
14. **Dùng `double` rồi đòi bitwise sum bất kể thứ tự parallel reduce:** không bảo đảm.
15. **So hash nhưng không còn input bytes:** không thể tính lại chỉ từ digest.
16. **Hash normalized data mà không version hóa normalizer:** cùng bytes có thể có digest logic khác.
17. **Dùng offset end-start như số events:** sai với gap/compaction/transactions.
18. **Chỉ đối soát total, không đối soát nhóm/reason:** lỗi có thể bù trừ.
19. **Quên duplicate/event identity:** replay có thể double count.
20. **Không lưu quarantine/side output:** không giải thích record đã bị loại.
21. **Khởi chạy replay trực tiếp vào production sink:** có thể xóa/trộn kết quả đang phục vụ.
22. **Gọi publish completed trước atomic commit:** người dùng nhìn half result.
23. **Cho rằng exactly-once trong broker đồng nghĩa API ngoài exactly-once:** không có transaction xuyên hệ.
24. **Không giữ code/rule/reference artifact theo retention cam kết:** đến lúc cần replay thì không còn.
25. **Giữ payload nhạy cảm vô hạn để “dễ audit”:** có thể vi phạm quyền/bảo mật.
26. **Coi SHA-256 là xác thực nguồn chân lý:** manifest/hash vẫn có thể bị sửa nếu không bảo vệ.
27. **Gộp historical verification với restatement:** một phép phải tái tạo cũ, phép kia chủ động đổi dữ liệu.
28. **Gọi byte-different là sai business:** có thể chỉ thay serialization/row order.
29. **Gọi semantic-equal là byte-identical:** không đúng nếu yêu cầu ký số hoặc kiểm tra file hash.
30. **Không công bố giới hạn khả năng replay khi dữ liệu bị xóa hợp lệ:** làm người dùng hiểu lầm về bằng chứng.

## 28. Checklist triển khai khả năng tái hiện kết quả

- [ ] Đã chọn mức bảo đảm: semantic, byte-identical, as-known-at hay restatement.
- [ ] Mỗi run có một `runId` và immutable **input snapshot/source-range manifest**.
- [ ] Input version có thể truy cập lại theo retention đã cam kết.
- [ ] Có content digests, bytes/size, expected record counts và kiểm tra đủ danh sách objects/ranges.
- [ ] Với stream, lưu topic/partition/start/endNextOffset và source/log identity chính xác.
- [ ] Nếu stateful, có checkpoint gồm source positions, keyed/window/dedup/reference state tương thích.
- [ ] Đã pin `ruleSetId` **và** nội dung/digest bất biến.
- [ ] Có schema/decoder, code artifact, dependencies và effective semantic config version.
- [ ] Đã ghi reference snapshot/history và temporal lookup policy.
- [ ] Mọi logic phụ thuộc thời gian có ZoneId, calendar, watermark/lateness và cutoff rõ.
- [ ] Numeric precision/rounding/overflow/null/conflict/dedup policies được version hóa.
- [ ] Với output bytes, có canonical row order/encoding/decimal/metadata policy.
- [ ] External API/feature flags có version hoặc response/provenance đủ để tái tính.
- [ ] Có phân loại MATCHED, SEMANTIC_MATCHED, DIFF và REPLAY_UNAVAILABLE theo nguyên nhân.
- [ ] Đã đối soát input, parse, dedup, filter, join, aggregate và side outputs.
- [ ] Replay chạy trong staging cô lập, không tạo side effects ngoài ý muốn.
- [ ] Publish kết quả có transaction/version/atomic pointer và idempotency.
- [ ] Correction/restatement phát hành revision mới và giữ lineage với báo cáo cũ.
- [ ] Có chính sách retention thống nhất giữa raw data, normalized data, rule, schema, code và reference.
- [ ] Có bảo vệ truy cập, mã hóa, xử lý xóa dữ liệu và audit manifest changes.
- [ ] Đã kiểm tra restore/replay sau crash, rebalance, CDC lag, late event, ref backdate và source log expiration.
- [ ] Có theo dõi report reproducibility horizon và cảnh báo artifact sắp bị xóa.
- [ ] Đã chạy golden datasets/so sánh với reference implementation theo đúng phiên bản hợp đồng.
- [ ] Không công bố `COMPLETED` khi thiếu input, rule, output hoặc required side-output đã commit.

**Ghi nhớ:** Muốn **tái hiện kết quả**, không đủ để “chạy lại chương trình”. Cần có **đầu vào xác định và còn truy cập được, phiên bản quy tắc bất biến, reference và schema đúng thời điểm, môi trường tính toán phù hợp và manifest chứng minh output đã commit**. Trong **DATA_PROCESSING**, cách làm này giúp giải thích vì sao một fact được lọc, vì sao tổng của một cửa sổ thay đổi, phân biệt báo cáo lịch sử với bản điều chỉnh và replay batch/streaming an toàn mà không mất hoặc nhân dữ liệu.

