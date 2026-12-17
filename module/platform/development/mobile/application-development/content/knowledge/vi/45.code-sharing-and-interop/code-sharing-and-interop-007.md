# Kiểm thử tương đương hành vi trên hai nền tảng

Một thư viện dùng chung có thể trả cùng kết quả trong unit test nhưng ứng dụng Android và iOS vẫn hành xử khác nhau khi người dùng thao tác thật. Một wrapper Swift có thể bỏ mất error code; một serializer có thể làm tròn identifier lớn; một callback tới muộn có thể sửa state của tài khoản mới; một màn hình có thể báo đã lưu trước khi dữ liệu nằm trên đĩa. Ngược lại, hai app có thể khác control, hình thức hộp thoại hoặc thứ tự callback hệ thống mà vẫn đáp ứng cùng một hợp đồng người dùng.

Bài thuộc chương **Chia sẻ mã và tích hợp** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Kiểm thử tương đương hành vi trên hai nền tảng”**.

Trọng tâm là xây một bộ kiểm thử có thể giải thích **điều gì phải giống, khác biệt nào được phép, quan sát ở boundary nào và bằng chứng nào đủ để kết luận**. Bài không triển khai lại resource manager hay quy trình publish AAR/XCFramework. Những thành phần đó chỉ được nhìn như đối tượng cần kiểm từ phía consumer Android/iOS.

Toàn bộ FieldCore, tài khoản, bản ghi, tiền tệ thử nghiệm, revision, thời gian và trace dưới đây là fixture tổng hợp. Không có hệ thống thật được chạy khi soạn tài liệu. Code là khung thiết kế chưa build; expected outputs không phải kết quả quan sát. SPECIAL_NOTE được truyền rỗng, không có dữ liệu tình huống bổ sung bắt buộc.

## 1. Mục tiêu và câu hỏi của bộ kiểm thử

Sau bài, người học có thể:

1. Viết hợp đồng tương đương theo đầu vào, kết quả, side effect và thời gian.
2. Phân biệt equality, equivalence, conformance, compatibility và UX parity.
3. Chọn oracle độc lập thay vì chỉ so hai implementation với nhau.
4. Chạy cùng test vectors qua shared core và native consumers.
5. Chuẩn hóa trace có kiểm soát mà không che lỗi dữ liệu hoặc thứ tự.
6. Kiểm async bằng causal order, terminal outcome và quiescence có giới hạn.
7. Điều khiển clock, random, ID, transport và callback schedule trong test.
8. Kiểm numeric precision, nullability, Unicode, ordering và date/time ở boundary.
9. Thiết kế fault scripts cho local commit, ACK mất, cancellation và account switch.
10. Tách logic tests khỏi adapter, device UI, lifecycle và resource evidence.
11. Phân loại sai khác thật, sai khác được phép, lỗi harness và thiếu coverage.
12. Liên kết báo cáo Android/iOS với cùng contract, vectors và artifact đang được kiểm.

### 1.1. Sản phẩm đầu ra

Bộ nộp gồm contract versioned, corpus test vectors, runner mỗi nền tảng, observation schema, comparator, fault scripts và report. Một bảng “Android PASS / iOS PASS” không đủ nếu không biết hai cột đã chạy cùng dữ kiện hay so cùng semantics.

Bộ kiểm thử phải trả lời được một câu cụ thể, chẳng hạn:

> Với cùng bản nháp, cùng chính sách làm tròn và cùng lịch phản hồi, consumer Android và consumer iOS có đưa ra cùng số tiền, mã lỗi, trạng thái lưu và số tác động nghiệp vụ được phép hay không?

### 1.2. Hai kết luận phải giữ riêng

- **Conformance:** mỗi implementation đáp ứng contract/oracle.
- **Equivalence:** các observations đã định nghĩa của hai implementation tương đương.

Hai implementation cùng sai có thể tương đương với nhau nhưng đều không conform. Một implementation conform còn implementation kia thiếu test thì chưa đủ kết luận equivalence. Vì vậy report cần hai lớp kết quả, không gộp thành một tỷ lệ pass duy nhất.

## 2. Tương đương không có nghĩa mọi thứ giống từng byte

### 2.1. Năm mức so sánh

| Mức | Ví dụ | Cách kiểm |
| --- | --- | --- |
| Equality chính xác | Error code, note ID, tiền minor units | So giá trị/bytes theo contract |
| Semantic equivalence | JSON object khác thứ tự key | Parse typed data rồi so field |
| Temporal equivalence | Commit trước feedback trên cả hai OS | Kiểm quan hệ happens-before |
| Capability equivalence | Hai cách trình bày cùng permission outcome | Map theo policy giữ đủ thông tin |
| Experience parity | Người dùng hoàn tất cùng task | UI/accessibility/device evidence |

Không dùng một comparator tổng quát cho cả năm mức. Pixel comparison phù hợp một số regression visual trong cùng target; nó không xác minh authorization hoặc duplicate mutation. So DTO phù hợp logic; nó không chứng minh người dùng VoiceOver bấm được nút Submit.

### 2.2. Mô hình toán học vừa đủ

Gọi I là input, E là môi trường được ghi rõ, S là lịch stimulus/fault và A/P là hai implementation. Runner thu observations O:

```text
OA = observe(run(Android, I, EAndroid, S))
OP = observe(run(iOS, I, EiOS, S))

Android conformance: Contract(I, S, OA) == true
iOS conformance:     Contract(I, S, OP) == true
Pair equivalence:    Relation(Normalize(OA), Normalize(OP)) == true
```

EAndroid và EiOS không thể giống toàn bộ vì OS khác nhau. Ta cố định các yếu tố có thể ảnh hưởng semantics: catalog, account, clock policy, network script, locale input và protocol version. Khác biệt còn lại phải được ghi vào support matrix và equivalence relation.

Normalization không được sửa kết quả. Nó chỉ bỏ sự khác biệt được contract cho phép, ví dụ đường dẫn temporary root đổi nhưng asset ID và ownership vẫn phải giống. Một normalizer bỏ mọi error code sẽ làm test vô dụng.

### 2.3. Quan hệ tương đương phải có phạm vi

Ví dụ hợp lệ:

```text
Trong test VALIDATION-01:
  error codes và field paths phải giống chính xác;
  message tiếng Việt/Anh không so chuỗi tại domain layer;
  cả hai UI phải trình bày lỗi ở field title;
  font và system keyboard không yêu cầu giống pixel.
```

Ví dụ không đủ:

```text
Android và iOS đều không crash nên tương đương.
```

Không crash chỉ là một observation. Một app im lặng bỏ bản nháp vẫn có thể không crash, nhưng vi phạm dữ liệu nghiêm trọng.

### 2.4. Không hợp thức hóa mọi khác biệt của OS

Một số khác biệt là thật sự không tránh được, chẳng hạn share sheet hoặc scheduling nền. Nhưng “do OS” không cho phép app đổi account scope, báo synced trước ACK hay bỏ error code. Adapter phải giữ các invariant portable và thể hiện limitation tường minh.

Nếu sản phẩm yêu cầu guarantee không thể có trên một target, test nên cho thấy requirement chưa khả thi. Không xóa assertion chỉ để hai cột đều xanh.

## 3. Fixture xuyên suốt: FieldCore Inspection Draft

### 3.1. Use case

FieldCore cung cấp logic cho ứng dụng ghi nhận hạng mục kiểm tra. Android và iOS có UI riêng hoặc UI chia sẻ tùy sản phẩm, nhưng cùng dùng hợp đồng dữ liệu và use case lưu/gửi bản nháp.

Một draft có:

- Account ID và Draft ID dạng chuỗi opaque.
- Title và body.
- Quantity nguyên.
- Unit price theo minor units của tiền tệ thử nghiệm `TST`.
- Thuế suất fixture 750 basis points, tức 7,5%.
- Local sequence, server revision và sync state.
- Asset ID tùy chọn do app sở hữu.

`TST` là tiền tệ học tập có 100 minor units cho một major unit. Đây không phải hướng dẫn tính thuế hay quy tắc của một quốc gia. Quy tắc làm tròn dưới đây do lab chọn để kiểm chính xác cross-runtime.

### 3.2. Dữ liệu gốc

```json
{
  "accountId": "ACCOUNT-A",
  "draftId": "DRAFT-420",
  "title": "Kiểm tra bơm",
  "body": "Có rung nhẹ khi khởi động.",
  "quantity": 3,
  "unitPriceMinor": "1999",
  "currency": "TST",
  "taxBasisPoints": 750,
  "assetId": null,
  "localSequence": "4",
  "serverRevision": "7"
}
```

Các integer có thể đi qua nhiều runtime được wire contract biểu diễn thành decimal string. Quantity và taxBasisPoints nhỏ nằm trong phạm vi đã giới hạn nên dùng JSON number nguyên. Không parse draftId như số dù nó có thể chứa toàn chữ số.

### 3.3. Quy tắc giá trị và validation

| Field | Policy fixture |
| --- | --- |
| Title | Bắt buộc sau khi bỏ U+0020, tab, CR, LF ở hai đầu |
| Body | Giữ nguyên code points, không auto trim |
| Quantity | Integer từ 1 đến 99, inclusive |
| Unit price | Decimal string minor units, từ 0 đến 1.000.000.000 |
| Currency | Chỉ TST trong contract v1 |
| Tax | 750 basis points cố định trong corpus chính |
| Asset ID | Null nghĩa không có ảnh, empty string không hợp lệ |
| Account/Draft ID | Non-empty opaque string, so chính xác |

Không dùng `trim()`/`isBlank()` theo default của từng ngôn ngữ mà chưa đối chiếu whitespace policy. Lab cố ý nêu tập ký tự cụ thể để phép so không phụ thuộc một default Unicode/culture khác.

Validation trả danh sách lỗi theo thứ tự field cố định: identity, title, quantity, price, currency, asset. Trong cùng field, code precedence cũng cố định. Message được localize ở UI; error code và field path là portable contract.

### 3.4. Expected tiền của fixture gốc

```text
subtotalMinor = quantity × unitPriceMinor
              = 3 × 1999 = 5997

taxMinor = floor((subtotalMinor × 750 + 5000) / 10000)
         = floor((4497750 + 5000) / 10000)
         = 450

totalMinor = 5997 + 450 = 6447
```

Làm tròn half-up áp cho số không âm, một lần trên subtotal của draft. Không làm tròn thuế từng unit rồi nhân quantity. Hai cách có thể cho kết quả khác, nên unit tests phải có vector phân biệt chúng.

### 3.5. Hợp đồng lưu/gửi tối thiểu

```text
Editing -> SavingLocal -> PendingSync -> Sending -> Synced
                     \-> LocalSaveFailed
Sending -> RetryWaiting | AuthRequired | Conflict | Rejected
```

Quan sát quan trọng là local commit, durable queue, request identity, server mutation và persisted ACK. Bài không thiết kế toàn bộ thuật toán outbox; test harness xem implementation đang có đáp ứng các điều kiện đã nêu hay không.

- UI “Đã lưu trên thiết bị” chỉ xuất hiện sau local commit.
- Retry cùng logical operation giữ operation ID và immutable payload.
- Synced chỉ sau canonical ACK được persist và không còn edit mới chưa xử lý.
- Conflict giữ local/server snapshots đủ để người dùng quyết định.
- Account switch không làm callback cũ ghi vào scope mới.

## 4. Contract và oracle: ai quyết định expected?

### 4.1. Oracle không phải implementation được kiểm

Nếu expected total gọi chính hàm `calculateTotal()` của shared core, test chỉ xác nhận hàm giống chính nó. Nếu Android và iOS cùng gọi một bug rounding trong shared code, differential comparison cũng không phát hiện.

Oracle có thể là bảng kết quả được tính và review độc lập, một reference model đơn giản, contract của backend test hoặc invariant được chứng minh. Chọn loại oracle cho từng nhóm; không cần một engine phức tạp duy nhất cho mọi test.

### 4.2. Ba lớp bảo vệ

1. **Golden vectors đã review:** input và expected nhỏ, có phép tính giải thích.
2. **Reference model độc lập:** thực hiện semantics tối thiểu bằng cách khác, không import production function.
3. **Relational properties:** invariant và metamorphic relations trên nhiều input/schedule.

Các lớp bổ sung nhau. Golden corpus dễ review nhưng không bao hết tổ hợp; properties tìm nhiều boundary nhưng property sai vẫn cho false confidence; reference model cũng có thể có bug nên cần example và review.

### 4.3. Quy trình chốt expected

```text
Requirement/policy -> contract version
                  -> vector input
                  -> independent expected derivation
                  -> reviewer checks arithmetic/semantics
                  -> corpus version/hash
                  -> runners consume immutable vector
```

Khi Android fail, không tự đổi golden expected cho khớp Android rồi gọi iOS sai. Đầu tiên xác minh requirement, oracle và implementation. Thay expected là một contract/test-data change có lý do và review riêng.

### 4.4. Expected cho lỗi

Ví dụ title rỗng và quantity 0 cùng lúc:

```json
{
  "errors": [
    {"field": "title", "code": "TITLE_REQUIRED"},
    {"field": "quantity", "code": "QUANTITY_OUT_OF_RANGE"}
  ],
  "totalMinor": null,
  "sideEffects": []
}
```

Không so native exception message vì nó có thể đổi theo OS/runtime/locale. Nhưng không map mọi exception thành VALIDATION_FAILED nếu contract cần biết field nào và người dùng sửa gì.

### 4.5. Contract version và test version

Contract version mô tả behavior. Corpus version mô tả tập vectors. Runner version mô tả cách điều khiển và quan sát. Comparator version mô tả relation/normalization. Cần ghi cả bốn để kết quả có thể đọc lại.

Một thay đổi comparator từ exact errors sang unordered set có thể đổi kết quả mà app không đổi. Nếu error order là yêu cầu UI/contract, thay đổi đó là nới kiểm tra, không phải một tối ưu kỹ thuật vô hại.

## 5. Corpus test vectors dùng chung

### 5.1. Một vector là một hợp đồng có thể chạy

```json
{
  "caseId": "EQ-MONEY-001",
  "contractVersion": "fieldcore-behavior-v1",
  "kind": "validate-and-price",
  "input": {
    "accountId": "ACCOUNT-A",
    "draftId": "DRAFT-420",
    "title": "Kiểm tra bơm",
    "body": "Có rung nhẹ khi khởi động.",
    "quantity": 3,
    "unitPriceMinor": "1999",
    "currency": "TST",
    "taxBasisPoints": 750,
    "assetId": null
  },
  "expected": {
    "errors": [],
    "subtotalMinor": "5997",
    "taxMinor": "450",
    "totalMinor": "6447"
  }
}
```

Case ID ổn định giúp đối chiếu hai report. Không dùng tên method test làm identity duy nhất vì tên có thể được wrapper đổi. Vector không mang token, endpoint production hoặc command shell; runner chỉ hiểu schema đã allowlist.

### 5.2. Bộ boundary nhỏ có thể tính bằng tay

| Case | Quantity | Unit minor | Subtotal | Tax 7,5% half-up | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| EQ-MONEY-001 | 3 | 1999 | 5997 | 450 | 6447 |
| EQ-MONEY-002 | 1 | 20 | 20 | 2 | 22 |
| EQ-MONEY-003 | 2 | 10 | 20 | 2 | 22 |
| EQ-MONEY-004 | 1 | 19 | 19 | 1 | 20 |
| EQ-MONEY-005 | 1 | 0 | 0 | 0 | 0 |
| EQ-MONEY-006 | 99 | 1000000000 | 99000000000 | 7425000000 | 106425000000 |

Case 002/003 cho cùng subtotal và phải cùng tax. Chúng cũng phát hiện làm tròn từng unit: 10 × 7,5% làm tròn thành 1, nhân hai vẫn 2 trong ví dụ đó, nên riêng hai case này chưa phân biệt hết policy. Thêm vector quantity 2, unit 7: subtotal 14, tax 1, total 15; làm tròn từng unit thành 1 rồi nhân sẽ tax 2 và fail.

Ghi phép tính độc lập cho từng giá trị lớn. Phạm vi max của fixture được chọn để multiplication vừa trong signed 64-bit, không dựa vào overflow wrap như một hành vi hợp lệ.

### 5.3. Vectors sai dữ liệu

| Case | Input khác fixture | Expected portable |
| --- | --- | --- |
| EQ-VAL-001 | Title chỉ U+0020/tab/CR/LF | TITLE_REQUIRED |
| EQ-VAL-002 | Quantity=0 | QUANTITY_OUT_OF_RANGE |
| EQ-VAL-003 | Quantity=100 | QUANTITY_OUT_OF_RANGE |
| EQ-VAL-004 | Unit price="-1" | PRICE_FORMAT_INVALID hoặc range theo precedence đã chốt |
| EQ-VAL-005 | Unit price="01" | PRICE_FORMAT_INVALID trong v1 canonical integer policy |
| EQ-VAL-006 | Currency="USD" | CURRENCY_UNSUPPORTED |
| EQ-VAL-007 | AssetId="" | ASSET_ID_INVALID |
| EQ-VAL-008 | Title rỗng, quantity=0 | Hai lỗi theo thứ tự field |

Để corpus chạy được, lựa chọn ở EQ-VAL-004 phải được chốt, không giữ chữ “hoặc” trong expected machine-readable. Lab chọn **PRICE_FORMAT_INVALID** vì parser chỉ nhận `0` hoặc chữ số đầu 1–9 rồi các chữ số còn lại; dấu âm không thuộc format hợp lệ.

Policy này cũng từ chối `+1`, `1.0`, `1e3` và whitespace quanh số. Đây là contract wire của lab; UI có thể parse text người dùng theo locale trước khi tạo DTO canonical, nhưng boundary đó có test riêng.

### 5.4. Missing, null và empty

```text
assetId omitted  -> trong v1, decoder dùng default null nếu contract cho phép
assetId: null    -> không có attachment
assetId: ""      -> lỗi ASSET_ID_INVALID
assetId: "A-01"  -> opaque asset ID hợp lệ
```

Không để Android decoder cho missing thành empty còn Swift wrapper cho missing thành null rồi coi hai behavior tương đương. Quyết định nằm ở schema/contract. Golden vectors phải có cả raw wire input lẫn expected domain khi kiểm decoder.

Unknown enum/field cũng cần policy. Lab cho phép bỏ qua unknown additive fields nhưng từ chối unknown currency/status có ý nghĩa nghiệp vụ. Không dùng default SYNCED cho một status không hiểu.

### 5.5. Fixture quản lý theo version

```text
BehaviorCorpus/
  contract-v1/
    schema.json
    vectors/
      money.json
      validation.json
      wire-boundaries.json
      async-scenarios.json
    expected/
      reviewed-observations.json
    corpus-manifest.json
```

Đây là cấu trúc đề xuất để triển khai, không yêu cầu tạo các file khi đang soạn bài. Manifest ghi case IDs, contract/corpus version, digest và policy notes. Không đọc vector qua đường dẫn tùy ý từ thiết bị sản phẩm; test app dùng bundle/test resources được quản lý.

### 5.6. Cùng corpus không đồng nghĩa copy thủ công hai lần

Một nguồn vector được đóng gói vào Android test resources và iOS test bundle theo build workflow. Mỗi runner xuất digest corpus đã đọc. Nếu Android đọc v1 còn iOS đọc một bản cũ, comparator trả PAIR_INCOMPLETE hoặc CORPUS_MISMATCH, không so hai output như cùng input.

Nếu resource loader khác nhau, test loader bằng sentinel case và case count. Một test suite iOS chạy zero vectors không được báo equivalence PASS chỉ vì runner exit 0.

## 6. Observation schema: quan sát đủ và đúng boundary

### 6.1. Output của runner

```json
{
  "runId": "RUN-ANDROID-001",
  "caseId": "EQ-MONEY-001",
  "platform": "android",
  "contractVersion": "fieldcore-behavior-v1",
  "corpusDigest": "DIGEST_FROM_REAL_CORPUS",
  "runnerVersion": "runner-v1",
  "subject": {
    "libraryVersion": "candidate-version",
    "artifactDigest": "DIGEST_FROM_REAL_ARTIFACT",
    "consumerBuild": "BUILD_ID"
  },
  "observation": {
    "errors": [],
    "subtotalMinor": "5997",
    "taxMinor": "450",
    "totalMinor": "6447"
  },
  "execution": {
    "status": "NOT_RUN",
    "durationMs": null
  }
}
```

Các giá trị DIGEST/BUILD là placeholder, không phải hash thật. Status NOT_RUN bảo vệ người đọc khỏi nhầm ví dụ expected với execution. Khi runner thực thi, nó điền result, timestamps theo policy và observation thật.

### 6.2. Kết quả không chỉ là return value

Với use case SaveDraft, cần quan sát:

- Return/result code cho caller.
- Local row và queue row sau commit/reopen.
- Event cho UI: saved locally, pending, error.
- Số request đã gửi và identity/payload của từng request.
- Số mutation server và canonical revision.
- State sau callback/ACK/restore.
- Resource counters khi case có ownership contract.

Một function trả Success trong cả hai app không đủ nếu iOS thiếu queue row. Một UI label “Đã lưu” không đủ nếu Android transaction chưa commit.

### 6.3. Quan sát authoritative source

| Claim | Nguồn evidence phù hợp |
| --- | --- |
| Local commit | Store integration assertion/reopen |
| Server mutation count | Test server state/receipt ledger |
| Không stale UI update | UI/state trace sau fence boundary |
| Không còn listener | Native adapter counter/diagnostic |
| Error mapping | Public consumer API result |
| Task hoàn thành | Runner terminal observation, không chỉ log start |
| User thao tác được | Device UI/accessibility task evidence |

Log hỗ trợ correlation nhưng không thay mọi nguồn authoritative. Event `db_commit_success` do app tự emit trước commit sẽ làm trace đẹp mà dữ liệu vẫn sai; test phải đọc lại store.

### 6.4. Correlation và opaque identities

Mỗi action có scenario ID, logical operation ID và scope generation. Random UUID thật có thể khác giữa platform; normalizer có thể map theo lần cấp ID trong scenario nếu identity chỉ là opaque token. Nhưng nó phải giữ quan hệ bằng nhau/khác nhau và scope.

Ví dụ request attempt 1/2 phải cùng logical operation token. Nếu normalizer thay mọi UUID bằng `<id>`, hai operation khác nhau dùng sai key có thể trông giống nhau. Bản đồ token cần bijection trong phạm vi case và phải phát hiện reuse không hợp lệ.

### 6.5. Không ghi dữ liệu nhạy cảm để có diff đẹp

Corpus dùng synthetic data nên có thể giữ payload trong test evidence hạn chế. Production telemetry chỉ nên ghi code/count/correlation cần thiết, không chép raw note, credential hoặc file path. Không bật test hook trong build người dùng chỉ để tiện lấy state.

Hook đọc queue, inject callback hay đổi clock phải nằm trong test composition, không expose như bridge công khai cho runtime không tin cậy. Đây là boundary của harness, không phải feature sản phẩm.

## 7. Comparator và normalizer có allowlist

### 7.1. So structured data, không so JSON text trực tiếp

JSON object là tập name/value không có thứ tự, còn array giữ thứ tự. Vì vậy hai object khác thứ tự key có thể tương đương, nhưng array lỗi/step không được tự sort nếu contract coi thứ tự có nghĩa. [RFC 8259 — JSON values, objects and arrays](https://www.rfc-editor.org/rfc/rfc8259.html).

Comparator parse JSON theo schema, từ chối duplicate keys/invalid types theo policy và so typed values. Không round-trip qua floating-point trung gian cho decimal string ID hoặc amount. Pretty-print/canonical serialization có thể giúp diff, nhưng không thay validation schema.

### 7.2. Bảng policy từng field

| Path | Rule | Không được làm |
| --- | --- | --- |
| observation.totalMinor | Exact decimal string canonical | Convert Double rồi format |
| observation.errors | Ordered list theo field/code | Sort để che order drift |
| events[*].logicalOperationId | Map opaque token giữ equality | Thay tất cả bằng một token |
| debug.nativeThreadName | Bỏ khỏi domain comparison | Suy domain đúng từ thread name |
| asset.relativeKey | Exact opaque ID | Bỏ vì path khác |
| asset.temporaryRoot | Cho phép bỏ ở layer được định nghĩa | Bỏ ownership/sandbox scope |
| localizedMessage | So ở UI locale test riêng | Dùng message làm domain code |
| timestamp | Relation/duration theo policy | Xóa mọi timestamp vô điều kiện |

### 7.3. Normalizer mẫu

```kotlin
@Serializable
data class MoneyObservation(
    val errors: List<FieldError>,
    val subtotalMinor: String?,
    val taxMinor: String?,
    val totalMinor: String?
)

@Serializable
data class FieldError(val field: String, val code: String)

fun compareMoney(
    expected: MoneyObservation,
    actual: MoneyObservation
): List<String> = buildList {
    if (expected.errors != actual.errors) add("errors")
    if (expected.subtotalMinor != actual.subtotalMinor) add("subtotalMinor")
    if (expected.taxMinor != actual.taxMinor) add("taxMinor")
    if (expected.totalMinor != actual.totalMinor) add("totalMinor")
}
```

Đây là comparator nhỏ cho một schema, không xử lý arbitrary JSON. Nó cho path mismatch để report dễ đọc. Runners thực phải decode bằng policy đã pin và kiểm dạng canonical integer trước khi gọi comparator.

### 7.4. Diff nên nói chênh lệch có ý nghĩa

```text
CASE: EQ-MONEY-007
PATH: observation.taxMinor
EXPECTED: "1"
ANDROID: "1"
IOS: "2"
RELATION: exact minor units
CLASSIFICATION: behavior mismatch
LIKELY BOUNDARY: per-unit vs per-draft rounding
```

Không chỉ ghi “assert failed at line 83”. Diff phải liên kết contract clause và raw evidence để người review biết đây là lỗi tiền, không phải whitespace log.

### 7.5. Test comparator bằng negative controls

Một comparator chưa từng thấy fail có thể không kiểm gì. Tạo mutation của observation: đổi ID, thêm duplicate event, đảo error order, làm mất queue row, đổi null thành empty và tăng amount một minor unit.

Mỗi mutation phải bị phát hiện ở path đúng. Ngược lại, đổi thứ tự JSON object keys hoặc native debug thread label được allowlist phải không tạo behavior mismatch. Đây là kiểm chất lượng test harness có tác dụng, không phải test chỉ mirror implementation sản phẩm.

### 7.6. Tránh normalization theo kết quả mong muốn

Nếu iOS trả error khác, đừng thêm rule map nó sang code Android chỉ để suite xanh. Hỏi contract có thật cho phép hai code khác nhau không, UI có giữ được ý nghĩa cần thiết không và rule có áp nhất quán cho mọi input không.

Một compatibility adapter có thể map native errors về domain code; normalizer test không nên thay adapter làm việc đó. Nếu mapping là hành vi sản phẩm, nó phải chạy trong subject và được test như một phần implementation.

## 8. Các khác biệt dữ liệu cần vectors riêng

### 8.1. Số nguyên và floating-point

Wire IDs có thể lớn hơn vùng integer biểu diễn chính xác của một số runtime. JavaScript Number, Kotlin Long, Swift Int64 và JSON parsers không có cùng default range/representation. Dùng string cho opaque identity hoặc exact integer theo schema thay vì để từng consumer tự đoán.

Với amount, minor units string/64-bit arithmetic giúp tránh 0.1 + 0.2 style rounding trong tính tiền. Không dùng tolerance 0.01 cho money khi contract là exact minor units; một minor unit sai vẫn là lỗi.

### 8.2. Overflow và parser format

Input `9223372036854775808` vượt signed 64-bit phải bị từ chối rõ nếu contract dùng Int64, không wrap thành số âm hoặc clamp. Fixture max 1.000.000.000 có range nhỏ hơn nhiều; parser kiểm range sau khi kiểm format và trước arithmetic.

Test giá trị ngay dưới/đúng/ngay trên boundary, leading zero, dấu cộng, exponent, decimal point, empty, whitespace và Unicode digits. Lab chỉ nhận ASCII decimal digits trong wire price, tránh một parser chấp nhận chữ số khác còn parser kia không.

### 8.3. Nullability ở public consumer API

Kotlin nullable export qua Swift/Objective-C hoặc wrapper có thể thành optional/type wrapper khác. Test source consumer thực gọi API với null/missing theo contract, nhận đúng error hoặc default, không chỉ test Kotlin nội bộ.

Empty collection khác null collection; field missing khác field present null nếu schema yêu cầu. Snapshot comparator không được serialize cả hai thành `[]` để che mismatch. Hãy có vector ba nhánh với expected khác nhau khi contract phân biệt chúng.

### 8.4. Unicode và độ dài

Chuỗi nhìn giống nhau có thể có code points khác nhau. UTF-16 code units, Unicode scalar values và grapheme clusters cũng có cách đếm khác nhau. Nếu title có giới hạn ký tự, phải nói giới hạn theo đơn vị nào rồi kiểm emoji, combining marks và tiếng Việt.

Lab title-required chỉ dùng whitespace policy xác định, không có max-length để tránh một requirement ngầm. Khi thêm max-length, corpus phải có boundary theo đơn vị đã chọn. Không viết `String.length` ở Kotlin và `String.count` ở Swift rồi mặc định semantics bằng nhau.

### 8.5. Ordering và collation

Nếu UI yêu cầu sort theo title, culture/collation khác nhau có thể đổi thứ tự. Chốt key và tie-breaker: ví dụ normalized search key theo policy, sau đó ID ordinal. Nếu thứ tự không là requirement, comparator có thể so set IDs nhưng phải kiểm duplicates bằng multiset/cardinality.

Sort output để bỏ qua thứ tự mà không kiểm duplicates có thể làm mất lỗi: [A,A,B] và [A,B] trở thành cùng set dù một app tạo duplicate row. Tương đương tập hợp không đồng nghĩa tương đương số lượng.

### 8.6. Date/time và locale

Tách Instant UTC, local date, local time, zone ID và formatted display. Một ngày kiểm tra `2026-12-15` không tự là midnight UTC. Nếu parse thành Date ở một target rồi format ở zone khác, ngày có thể đổi.

Corpus thời gian cần fixed zone/clock và policy cho DST gap/overlap nếu có scheduling. UI locale có thể khác nhưng domain instant phải giống. Không so chuỗi hiển thị dd/MM với MM/dd ở layer domain; cũng không bỏ test UI locale vì domain timestamp đúng.

### 8.7. Serialization unknown fields/enum

Test additive field, unknown enum, malformed JSON, duplicate keys và missing required field. Pin decoder configuration để hai target không một bên strict, một bên silent default mà report vẫn gọi cùng behavior.

Nếu contract cho backward compatibility với unknown optional fields, conformance test phải chứng minh field đó không làm thay đổi meaning của known fields. Nếu unknown enum nghĩa chưa hỗ trợ, UI cần trạng thái rõ và không gửi mutation làm hỏng dữ liệu cũ.

## 9. Tương đương theo thời gian và thứ tự nhân quả

### 9.1. Không so toàn bộ log bằng arrival order

Hai events độc lập có thể đến theo thứ tự khác vì scheduler khác nhau. Nhưng event “UI báo saved” không được xuất hiện trước “local commit” chỉ vì OS gọi callback nhanh hơn. Cần phân biệt total order tùy ý với causal order bắt buộc.

```mermaid
flowchart LR
    A[Save requested] --> B[Local transaction committed]
    B --> C[UI saved locally]
    B --> D[Queue eligible]
    D --> E[Request sent]
    E --> F[Server mutation committed]
    F --> G[Canonical ACK received]
    G --> H[ACK persisted locally]
    H --> I[UI synced]
```

C và D có thể được log theo thứ tự khác nếu contract không đòi một thứ tự giữa chúng. B phải đứng trước cả hai. Không sort toàn trace theo event name vì nó sẽ làm I-before-H trông bình thường.

### 9.2. Trace có identity và local sequence

```json
{
  "eventId": "E4",
  "kind": "local_commit",
  "scenarioId": "EQ-ASYNC-001",
  "logicalOperationId": "OP-1",
  "scopeGeneration": "12",
  "localSequence": "5",
  "monotonicOffsetMs": 18,
  "dependsOn": ["E1"]
}
```

`dependsOn` trong fixture/harness thể hiện quan hệ cần kiểm, không phải app tự khai rồi được tin vô điều kiện. Test tạo edge từ stimulus và authoritative observations: commit acknowledgement của store, response của server và UI render checkpoint.

Sequence trong một recorder có thể giúp tìm event trước/sau, nhưng recorder phải serialize append hoặc có event IDs/happens-before rõ. Đồng hồ wall-clock giữa Android device, iOS device và server không được trừ trực tiếp để suy latency chính xác.

### 9.3. Temporal assertions tối thiểu

```text
must_occur_once(local_commit for OP-1)
must_precede(local_commit, ui_saved_locally)
must_precede(server_commit, ack_received)
must_precede(ack_persisted, ui_synced)
never(ui_synced while newer_unacknowledged_edit_exists)
never(callback_applied with inactive_scope_generation)
```

“Occur once” áp cho logical event đã định nghĩa, không áp cho log transport có retry. Request sent có thể nhiều lần; server mutation phải một lần theo idempotency contract. Một event log bị duplicate không tự chứng minh side effect duplicate; kiểm nguồn authoritative để phân loại.

### 9.4. Terminal outcome và quiescence

Một test async cần biết khi nào đủ quan sát để kết luận. “Đợi đến khi mọi queue rỗng” không phù hợp với listener hoặc retry timer sống lâu. “Sleep 500 ms” có thể quá ngắn trên CI hoặc quá dài khi suite có nhiều case.

Lab định nghĩa quiescence theo scenario: đã nhận terminal outcome cho operation được quan tâm, store transaction đã commit, UI đã render checkpoint và không còn callback được harness lên lịch trước mốc kiểm. Các service dài hạn còn active theo policy được loại khỏi điều kiện hoàn tất, nhưng phải được cleanup ở teardown.

Nếu điều kiện chưa xảy ra trước deadline test, kết quả TIMEOUT/BLOCKED/FAIL theo nguyên nhân. Không tự gán terminal state chỉ để runner thoát. Deadline của test là cơ chế bảo vệ harness, không phải behavior timeout của sản phẩm.

### 9.5. Timing tolerance cần đơn vị và lý do

Với logic retry, fixed virtual clock cho phép so due time chính xác. Với UI device, có thể kiểm event nằm trong ngân sách product đã chốt, nhưng không đòi hai nền tảng hoàn thành ở cùng millisecond.

Tolerance phải chỉ rõ absolute/relative và metric. Một tolerance 50 ms cho animation không được áp sang tiền, ID hoặc event ordering. Nếu product chưa có budget, report observation và uncertainty; không tự bịa threshold rồi gọi framework đạt chuẩn.

### 9.6. Partial-order comparator

```text
Input:
  semantic events keyed by (kind, logical operation, phase)
  required edges from scenario contract

Checks:
  required events exist with allowed cardinality
  no forbidden event appears
  every required edge is respected
  terminal state and authoritative side effects conform
  independent events may interleave
```

Đây là một relation có chủ ý, không phải bỏ mọi thứ tự. Nếu event không có correlation, comparator nên báo OBSERVABILITY_INSUFFICIENT thay vì đoán event nào tương ứng.

## 10. Điều khiển nondeterminism trong test

### 10.1. Các dependency cần inject

| Nguồn biến thiên | Test double/fixture | Điều còn phải kiểm thật |
| --- | --- | --- |
| Clock | Fixed/virtual clock | OS time/lifecycle integration |
| Random jitter | Seeded random hoặc fixed values | Distribution/rate behavior khi cần |
| ID generator | Sequence generator | Uniqueness/security của generator thật |
| Network | Scripted transport/server | HTTP/native stack/auth integration |
| Storage | Fake cho unit, disk store cho integration | Transaction/durability/device I/O |
| Callback queue | Controlled scheduler | Native threading/cancellation |
| Locale/time zone | Explicit configuration | UI formatting/settings changes |
| Capability | Typed fake outcomes | Permission/hardware/system UI thật |

Inject không có nghĩa mọi thứ phải fake trong mọi layer. Unit test cô lập logic, integration test thay fake bằng adapter thật theo một biến chủ đích. Report ghi composition của mỗi run.

### 10.2. ID generator xác định

```kotlin
interface OperationIds {
    fun next(): String
}

class SequenceIds(private val prefix: String) : OperationIds {
    private var counter = 0
    override fun next(): String = "$prefix-${++counter}"
}
```

Helper chỉ dùng trong runner serialize của lab. Nếu test gọi concurrent, counter cần synchronization hoặc harness cấp ID theo logical stimulus. Không copy generator dễ đoán này vào production security-sensitive identity.

Với sequence IDs, Android và iOS có thể cùng tạo OP-1 cho cùng logical action. Test vẫn phải kiểm retry không gọi `next()` lần nữa. Cùng ID string trong hai process test không tự chứng minh ID policy của sản phẩm an toàn.

### 10.3. Random seed không đủ để tái lập schedule

Cùng seed nhưng hai runtime dùng thuật toán random khác có thể cho dãy khác. Nếu mục tiêu là parity của retry policy, cung cấp dãy jitter fixture hoặc định nghĩa thuật toán portable/versioned; không dựa `Random(seed)` của mỗi ngôn ngữ luôn giống nhau.

Tương tự, seed của property generator không đảm bảo test concurrent có cùng interleaving. Lưu **generated input và schedule đã dùng**, không chỉ seed. Seed giúp truy xuất, minimized case mới là evidence dễ review.

### 10.4. Controlled transport

```kotlin
sealed interface TransportStep {
    data class Reply(val code: Int, val body: String) : TransportStep
    data object TimeoutBeforeReceive : TransportStep
    data object CommitThenDropResponse : TransportStep
    data object HoldUntilReleased : TransportStep
}

interface ScriptedTransport {
    suspend fun send(request: RecordedRequest): RecordedResponse
    fun releaseBarrier(name: String)
    fun requests(): List<RecordedRequest>
}
```

Đây là contract harness. CommitThenDropResponse cần test server có state/receipt, không thể thực hiện đúng chỉ bằng một client fake throw Timeout. Request log ghi immutable semantic payload, operation ID và attempt để đối chiếu.

### 10.5. Virtual time trong Kotlin coroutines

`runTest` hỗ trợ virtual time/skip delays cho code dùng test scheduler. Delay trên dispatcher không gắn scheduler đó vẫn có thể chạy thời gian thật; vì vậy inject dispatcher/scheduler của subject có chủ ý. [Kotlin — runTest](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/kotlinx.coroutines.test/run-test.html).

```kotlin
@Test
fun retryIsNotSentBeforeDueTime() = runTest {
    val harness = makeSyncHarness(
        scheduler = testScheduler,
        jitterValuesMs = listOf(1000L)
    )
    harness.server.timeoutBeforeReceiveOnce()
    harness.subject.submit(validDraft())
    runCurrent()
    assertEquals(1, harness.transport.requests().size)

    advanceTimeBy(999)
    runCurrent()
    assertEquals(1, harness.transport.requests().size)

    advanceTimeBy(1)
    runCurrent()
    assertEquals(2, harness.transport.requests().size)
}
```

Các helpers là API cần triển khai trong test project. Due time 1000 ms là fixture của case, không phải backoff khuyến nghị chung. `runCurrent` xử lý công việc ở thời điểm hiện tại theo scheduler để test không giả advance time tự hoàn tất mọi coroutine.

### 10.6. Native callback không tự trở thành virtual

Android executor, Swift Task, DispatchQueue hoặc callback OS thật có thể nằm ngoài test clock. Unit test dùng adapter fake có scheduler điều khiển; native integration test dùng expectation/idling/checkpoint với deadline hữu hạn.

Không gọi `advanceUntilIdle()` rồi tuyên bố OS background task đã chạy. Một native event không thuộc virtual scheduler cần driver riêng và evidence riêng. Nếu behavior OS không deterministic, tách exploratory run và không gọi NOT_REPRODUCED là PASS.

## 11. Chạy shared tests và native consumer tests

### 11.1. Cùng common test trên nhiều target

Trong KMP, common tests dùng `kotlin.test` có thể chạy qua target runners, còn platform-specific tests kiểm logic/adapter của target. Chạy JVM unit test và Kotlin/Native test là hai execution khác nhau; Swift consumer test lại kiểm thêm exported API/wrapper. [Kotlin Multiplatform — Test your multiplatform app](https://kotlinlang.org/docs/multiplatform/multiplatform-run-tests.html).

```text
commonTest vector suite
  -> JVM/Android-host execution
  -> Kotlin/Native iOS simulator execution

Android app consumer suite
  -> public Android facade + actual adapter

iOS Swift consumer suite
  -> exported framework + Swift wrapper + actual adapter
```

Một source test chung giảm duplicated expectations nhưng không thay native consumer surface. Sai nullability hoặc error mapping ở Swift wrapper có thể không xuất hiện khi gọi Kotlin function trực tiếp từ Kotlin/Native test.

### 11.2. Shared arithmetic implementation minh họa

```kotlin
data class PriceResult(
    val subtotalMinor: Long,
    val taxMinor: Long,
    val totalMinor: Long
)

fun calculateFixturePrice(quantity: Int, unitPriceMinor: Long): PriceResult {
    require(quantity in 1..99)
    require(unitPriceMinor in 0L..1_000_000_000L)
    val subtotal = quantity.toLong() * unitPriceMinor
    val tax = (subtotal * 750L + 5000L) / 10_000L
    return PriceResult(subtotal, tax, subtotal + tax)
}
```

Đây là implementation mẫu của policy không âm đã chốt. Test không gọi hàm này để tạo expected. Nếu logic production dùng decimal library khác, runner vẫn so public outputs exact theo cùng vectors.

### 11.3. Common vector runner

```kotlin
class PriceVectorTests {
    @Test
    fun reviewedVectorsConform() {
        val vectors = reviewedPriceVectors()
        check(vectors.isNotEmpty())
        for (vector in vectors) {
            val actual = calculateFixturePrice(
                vector.quantity,
                vector.unitPriceMinor.toLong()
            )
            assertEquals(vector.expectedSubtotal, actual.subtotalMinor.toString(), vector.id)
            assertEquals(vector.expectedTax, actual.taxMinor.toString(), vector.id)
            assertEquals(vector.expectedTotal, actual.totalMinor.toString(), vector.id)
        }
    }
}
```

`reviewedPriceVectors()` là loader test cần hiện thực từ corpus hoặc immutable fixture code đã review. Kiểm số case và digest, không chỉ `isNotEmpty`. Nếu loader iOS đọc thiếu một nhóm vectors, report coverage phải phát hiện.

### 11.4. Android consumer boundary

Android suite gọi facade mà app thật dùng, không import internal helper chỉ để tránh mapping. Có ít nhất một instrumented integration case dùng actual storage/dispatcher để kiểm thread và lifecycle boundary.

```kotlin
@Test
fun androidFacadePreservesExactMoneyAndErrorCodes() {
    val facade = createAndroidConsumerFacadeForTest()
    val report = facade.evaluate(validWireDraft())
    assertEquals("6447", report.totalMinor)
    assertEquals(emptyList(), report.errors)
}
```

Đây là test skeleton. Factories và DTO tùy API của subject. Không đánh Android device PASS nếu chỉ chạy local JVM; ghi runner type, API/device và build mode thật.

### 11.5. Swift consumer boundary

```swift
func testSwiftConsumerPreservesExactMoneyAndErrorCodes() throws {
    let consumer = makeSwiftConsumerForTest()
    let observation = try consumer.evaluate(validWireDraftFixture())

    XCTAssertEqual(observation.totalMinor, "6447")
    XCTAssertEqual(observation.errors, [])
}
```

`makeSwiftConsumerForTest()` phải import framework/package thật và wrapper đúng version. API generated từ Kotlin có tên/type phụ thuộc toolchain/export mode nên bài dùng facade test-neutral để tập trung contract. Không tự bịa một signature Swift rồi gọi đó là bằng chứng interop đã compile.

### 11.6. Async test trên Swift

Một test async nên await operation hoặc dùng XCTest expectation phù hợp callback, có timeout rõ và kiểm fulfill cardinality/late event. Không block main thread bằng semaphore khi callback cần main actor để hoàn tất.

```swift
func testLateResultDoesNotChangeNewScope() async throws {
    let harness = makeControlledConsumerHarness()
    let oldRequest = try await harness.beginRequest(account: "ACCOUNT-A")
    await harness.switchAccount(to: "ACCOUNT-B")
    await harness.deliverSuccess(for: oldRequest)
    let state = await harness.observedState()

    XCTAssertEqual(state.accountID, "ACCOUNT-B")
    XCTAssertFalse(state.appliedOldScopeResult)
}
```

Helpers điều khiển callback schedule, không giả làm OS permission prompt. Native adapter integration cần một run riêng để chứng minh callback thật đi qua đúng facade/thread/fence.

### 11.7. Wrapper là subject, không phải test utility vô hình

Nếu Swift wrapper đổi errors sang string, default null hoặc cancel behavior, nó là một phần hành vi sản phẩm. Ghi wrapper version/digest và chạy vectors qua wrapper. Không normalize lỗi wrapper trong comparator rồi kết luận shared library đúng toàn bộ.

Tương tự Flutter/React Native/MAUI consumers có thể thêm serialization, event conversion và lifecycle glue. Test tại public boundary của app/module mà người dùng feature thật gọi, sau đó dùng layer tests để khoanh nguồn sai khác.

## 12. Conformance suite cho platform adapters

### 12.1. Một interface, nhiều implementation

Shared code có thể phụ thuộc NoteStore, AssetGateway, PermissionGateway hoặc BackgroundScheduler. Cùng interface compile được chỉ chứng minh shape API, chưa chứng minh semantics. Một adapter ghi async mà trả về trước commit có thể phá durable-save contract dù chữ ký `save()` giống adapter còn lại.

Tạo một suite chạy với factory:

```kotlin
interface NoteStoreContractFixture {
    suspend fun createEmptyStore(): TestNoteStore
    suspend fun reopen(store: TestNoteStore): TestNoteStore
    suspend fun injectFailure(point: StoreFaultPoint)
}

suspend fun assertSaveSurvivesReopen(fixture: NoteStoreContractFixture) {
    val first = fixture.createEmptyStore()
    first.save(validDraft())
    first.close()
    val reopened = fixture.reopen(first)
    assertEquals(validDraft(), reopened.load("ACCOUNT-A", "DRAFT-420"))
}
```

Suite cần lifecycle helper phù hợp store thật, không giữ handle đã close làm authority. Skeleton truyền test store để factory biết temporary location; implementation nên dùng opaque fixture location riêng, không để domain giữ native DB object.

### 12.2. Storage equivalence

Contract storage cần định nghĩa:

- Save trả về khi transaction nào đã commit.
- Note và pending operation có atomicity nào.
- Account scope được enforce ở query/update nào.
- Order query có stable tie-breaker không.
- Empty/null/default round-trip ra sao.
- Reopen/backup/migration nằm trong support nào.
- Failure có để lại partial row hoặc trạng thái recoverable không.

So logical rows và invariants, không so file SQLite/Core Data bytes hoặc số page. Hai persistence engine có thể khác cấu trúc nhưng phải giữ cùng business meaning. Không dùng in-memory fake để kết luận disk durability.

### 12.3. Permission equivalence

Không ép mọi OS về granted/denied boolean. Contract có thể giữ states `notDetermined`, `authorized`, `limited`, `denied`, `restricted`, `unavailable` và recovery actions theo capability.

Equivalence relation đặt ở product outcome: user được phép chọn một ảnh trong phạm vi đã cấp; denial không làm mất draft; app không lặp prompt vô hạn. Android và iOS có thể có state khác nhưng đều phải conform policy của capability.

Một mapping “limited -> authorized” có thể chỉ đúng nếu use case không cần full library và UI vẫn biết hạn chế. Nếu downstream cần phân biệt, mapping đó làm mất meaning và phải fail conformance.

### 12.4. Background scheduler equivalence

Không yêu cầu Android và iOS chạy một job ở cùng timestamp thực. Contract portable phù hợp hơn có thể là:

```text
enqueue intent is durable under supported conditions
same logical work is not duplicated by repeated signal
OS may delay execution
when app gets a valid opportunity, eligible work can progress
UI keeps pending state until canonical outcome
foreground recovery is available
```

Test adapter kiểm registration, constraints và callback/expiration trên target. Test domain kiểm work không mất khi scheduler chưa chạy. Nếu nghiệp vụ thật đòi deadline chính xác không thể đáp ứng ở một OS, báo contract gap thay vì nới comparator thành “eventually maybe”.

### 12.5. Share/picker equivalence

Một API mở system UI không luôn cung cấp cùng final outcome. Contract có thể yêu cầu payload đúng ID, UI mở được, dismiss không đổi selection/draft và unsupported có fallback. Không dùng `success=true` chung nếu một side chỉ biết request đã được handed off.

UI automation có thể thao tác Cancel/Back khác nhau, nhưng assertion portable giữ same selected ID/body/query. Native outcome chi tiết được ghi riêng, không xóa để tạo cảm giác hai OS cung cấp cùng receipt.

### 12.6. Resource observations

Bài này không viết lại cleanup protocol, nhưng suite phải kiểm các kết quả cần thiết: listener count quay về baseline, native source ngừng theo policy, callback stale không mutate state và một terminal outcome cho operation.

Không lấy “shared stream im lặng” làm bằng chứng native listener đã unregister. Actual adapter có counter/profiler hoặc test hook thích hợp. Không so memory footprint Android/iOS bằng một con số tuyệt đối rồi gọi một side leak; so retained resource trend theo baseline và policy của từng runtime.

### 12.7. Error taxonomy của adapter

| Lỗi native | Domain observation cần giữ | Native detail ghi ở đâu? |
| --- | --- | --- |
| User dismiss | Không side effect ngoài contract | Diagnostic outcome typed |
| Permission denied | Capability + recovery action | Platform report |
| Hardware unavailable | UNAVAILABLE, fallback | Device metadata |
| Timeout chưa rõ side effect | UNKNOWN/RECONCILE, không giả chưa gửi | Operation trace |
| Validation reject | Field/code ổn định | Safe error payload |
| Owner ended | CANCELLED/DISPOSED theo contract | Scope generation trace |

Native exception text không là localization key. Error cause có thể được giữ trong diagnostics scrubbed, còn user-facing message xuất phát từ domain code/policy phù hợp.

## 13. Fault scripts cho hành vi offline và side effect

### 13.1. Tại sao phải chỉ đúng boundary?

“Network error” quá rộng. Lỗi trước khi server nhận request khác với response bị mất sau commit. Một suite chỉ throw timeout trước send sẽ không tìm được duplicate mutation khi retry.

Fault script gắn với phase semantic:

```text
F1: before local transaction commit
F2: after local commit, before scheduler signal
F3: before server receive
F4: after server mutation commit, before response
F5: after response, before local ACK commit
F6: after local ACK commit, before UI render
```

Mỗi phase có expected observations riêng. Harness phải báo fault đã thực sự kích hoạt, không chỉ script được cấu hình. Nếu barrier không được hit, test là INVALID_RUN/NOT_REPRODUCED theo loại thử, không là PASS.

### 13.2. Trace F1: local transaction fail

Input là fixture DRAFT-420, edit local sequence từ 4 sang 5. Inject failure giữa note update và pending-operation insert trong cùng transaction.

Expected ở cả hai target:

- Không UI saved-locally event.
- Không note seq 5 thiếu pending operation.
- Store ở state trước transaction hoặc recovery state contract cho phép.
- Caller nhận LOCAL_SAVE_FAILED.
- User content đang nhập được giữ theo UX policy để thử lại, không bị báo đã durable.

Đọc logical database sau reopen. Một exception từ fake DAO chứng minh control flow của caller, nhưng không chứng minh engine rollback; disk integration run mới kiểm transaction thật.

### 13.3. Trace F2: commit xong, signal chưa chạy

```text
save draft + pending operation commits
process/test subject is stopped before scheduler signal
new subject opens same store
foreground recovery scans pending operations
```

Expected pending work tồn tại và được tìm lại. Scheduler queue không là nguồn duy nhất của ý định cần gửi. Nếu Android tiếp tục còn iOS mất work vì chỉ giữ Task trong memory, pair mismatch nằm ở durability boundary, không phải OS scheduling policy.

### 13.4. Trace F4: commit server rồi drop response

Fixture server bắt đầu revision 7. OP-1 gửi một update hợp lệ, server apply thành revision 8 và lưu receipt, rồi response bị drop. Client retry cùng OP-1.

| Observation | Expected |
| --- | --- |
| Transport attempts | 2 trong script này |
| Distinct logical operation IDs | 1 |
| Immutable payload fingerprint | Giống qua retry |
| Server mutation count | 1 |
| Server final revision | 8 |
| Local final revision sau reconcile | 8 |
| Final state | Synced nếu không có edit mới |

Hai request không phải hai tác động nghiệp vụ. Comparator phải giữ attempt count theo script và mutation count riêng. Không giảm mọi event về “operation success” rồi mất khả năng thấy duplicate server write.

### 13.5. Trace F5: nhận ACK nhưng local commit fail

Server đã ở r8; client có response nhưng transaction ACK fail do I/O fixture. Expected local chưa báo synced, operation còn đủ identity để reconcile/retry cùng key, không tạo OP-2 cho cùng payload chỉ vì process restart.

Sau store phục hồi và cùng receipt được xử lý, local hội tụ r8. Không dùng response memory đã mất như bằng chứng persisted ACK. Nếu test chỉ đọc state object trước đóng process, nó chưa chạm lỗi cần kiểm.

### 13.6. Edit mới khi request cũ đang bay

```text
T0: seq 5 payload A sealed as OP-1
T1: OP-1 sent
T2: user edits to payload B, seq 6
T3: ACK OP-1 canonical A, revision 8
```

Expected desired B vẫn còn, base/ACK cho A được ghi đúng và state tiếp tục pending cho seq 6. Không yêu cầu local_seq giống server_revision; hai số khác authority. Request tiếp theo có ID mới và revision kỳ vọng mới theo contract.

Test chạy cùng schedule ở cả hai consumers. Nếu một side bị ACK ghi đè B, đó là behavior mismatch dù cuối cùng cả hai đều có label “Synced”. Oracle xác định sequence mới chưa được xác nhận không được mất.

### 13.7. Conflict và lựa chọn người dùng

Server trả revision mismatch với current snapshot R. Expected cả hai giữ local L và base B, error code/conflict field đúng, không tự chọn theo client timestamp.

Nếu Android UI có dialog còn iOS có detail screen, đó có thể là UX khác được phép. Cả hai cần cho user xem đủ dữ liệu, chọn/chỉnh resolution và giữ precondition khi gửi lại. Test domain so resolution command; UI tests kiểm task completion/accessibility riêng.

## 14. Cancellation, stale callback và lifecycle schedules

### 14.1. Cùng lịch semantic, khác callback OS

Một scenario không nên ghi `onPause` cho cả hai OS. Ghi “owner không còn được phép nhận result”, “window không visible” hoặc “account generation đổi”, sau đó platform driver thực hiện transition phù hợp.

```text
START request under ACCOUNT-A generation 12
BARRIER before result delivery
SWITCH active account to ACCOUNT-B generation 13
DELIVER old result for generation 12
ASSERT no write/render in ACCOUNT-B scope
```

Unit harness trực tiếp đổi scope; device test thực hiện flow logout/login được app hỗ trợ. Hai tests có giá trị khác nhau và không thay nhau.

### 14.2. Race cancel-vs-success

Tối thiểu chạy ba lịch:

1. Success commit xảy ra trước cancel request.
2. Cancel được xác nhận trước success callback.
3. Cancel và callback cạnh tranh ở cùng barrier, scheduler chọn từng thứ tự.

Contract phải nói terminal outcome và side effects được phép ở mỗi phase. Không bắt cancel luôn rollback một server mutation đã commit. Nếu outcome chưa biết, state reconciliation phù hợp hơn một boolean cancelled.

### 14.3. Cardinality của completion

```text
per logical request:
  terminal consumer completion count <= 1
  no state write after owner invalidation unless scoped reconciliation allows
  native cleanup/reconcile follows capability contract
```

Một callback success rồi failure không được làm Promise/continuation settle hai lần. Test helper cố tình phát callback lặp/out-of-order để kiểm guard, rồi integration test xác nhận native adapter không giữ pending callback vô hạn.

Không chỉ assert final success: completion count 2 có thể gây crash trong runtime khác hoặc duplicate UI action dù snapshot cuối giống.

### 14.4. Rotation và view recreation

Android Activity recreation và iOS layout/scene behavior không tương đương một-một. Driver cần ghi exact action và điều thực sự xảy ra: page/view model instance đổi hay không, process ID có đổi không, state lấy từ đâu.

Portable assertions có thể là draft ID giữ nguyên, nội dung đã local commit còn, không duplicate submission, không callback vào owner cũ và resource count theo policy. Không yêu cầu cùng số lifecycle events ở hai OS.

### 14.5. Process death khác graceful close

Test graceful close kiểm explicit cleanup/fencing. Test process death kiểm persisted state, queue/reconciliation và không giả native handle cũ còn dùng được. OS có thể kết thúc process mà không chạy cleanup cuối; không viết assertion rằng dispose chắc chắn đã được gọi.

Đối với deterministic relaunch do test harness, ghi đúng loại termination. System-initiated termination không xảy ra trong exploratory attempt thì kết quả NOT_REPRODUCED. Không suy mọi OS memory-pressure behavior từ force-stop hoặc user force-quit.

### 14.6. Repeated lifecycle và soak

Lặp open/use/close với fixture, xen kẽ background/foreground và callbacks muộn. Kiểm active resources/requests/listeners không tăng ngoài policy, state owner không bị giữ sai và stale-callback count có thể giải thích.

Số vòng là tham số test được chốt theo mục tiêu, không phải bằng chứng statistical reliability toàn user base. Report số vòng, thời lượng, seed/schedules và observed trend. Một app không crash sau 20 vòng vẫn có thể có leak chậm chưa thấy.

### 14.7. Thread/actor observations

Domain output có thể đúng trong test đơn luồng nhưng adapter update UI sai thread. Native consumer suite cần assertion/diagnostic rằng UI state đi qua executor phù hợp, không block thread cần callback và không deadlock khi bridge reentrant.

Không so tên thread Android với queue label iOS. So invariant: work nặng không block UI theo workload, UI mutation đúng isolation và callback không gây state race. Profiler/device evidence hỗ trợ những claim không thấy trong pure unit test.

## 15. UI và accessibility: cùng task, không ép cùng control

### 15.1. Đặt task contract trước locator

Một task UI của FieldCore:

```text
Mở DRAFT-420
Thay title bằng chuỗi chỉ khoảng trắng theo policy
Bấm Lưu
Đọc lỗi title
Sửa thành "Kiểm tra bơm"
Lưu offline
Xác nhận local saved
Rời và mở lại draft
```

Expected gồm ID draft, field error, content, local persistence và khả năng hoàn tất bằng touch/screen reader. Android có thể dùng Compose/Views, iOS dùng SwiftUI/UIKit; locator và gesture khác nhau nhưng semantic task giữ nguyên.

### 15.2. Test bridge từ domain error tới UI

Domain trả `TITLE_REQUIRED` ở field `title`. Android/iOS UI phải map tới field tương ứng, không đổi thành lỗi network hoặc một generic alert khó sửa. Message có thể khác theo locale, nhưng người dùng phải hiểu hành động cần làm.

UI test kiểm focus/error announcement khi validation fail, label/role và khả năng sửa rồi lưu. Unit test chỉ xác nhận error code không đủ để chứng minh user với VoiceOver/TalkBack hoàn tất task.

### 15.3. Stable identity trong UI automation

Dùng semantic/test IDs gắn với logical item ID, không dùng row index hoặc title có thể trùng. Khi list filter/sort/reuse, test phải chọn DRAFT-420 đúng ID và kiểm detail đúng ID.

Tọa độ chỉ phù hợp một số exploratory action có ghi môi trường; nó không phải locator bền vững cho parity suite. Native control labels có thể localize, vì vậy automation contract nên tách test identity khỏi user-facing text một cách hợp lý.

### 15.4. Allowed visual differences

```text
Allowed:
  native navigation/back conventions
  system keyboard/share/permission presentation
  platform typography/safe area within design policy

Required:
  same actionable data and validation meaning
  no inaccessible critical action
  correct selected/draft/account identity
  save/sync feedback reflects actual state
```

Nếu sản phẩm có design system yêu cầu một layout cụ thể, thêm visual baseline riêng cho từng platform/device class. Không lấy “native convention” làm lý do cho nút biến mất khi font lớn hoặc không có accessible label.

### 15.5. State restoration nhìn từ người dùng

Task restoration cần kiểm cả UI context lẫn durable data. Nếu navigation context mất nhưng draft vẫn có trong danh sách, durable-data assertion có thể PASS trong khi “quay lại đúng editor” fail theo requirement. Report hai tiêu chí riêng.

Không gọi toàn bộ recovery PASS chỉ vì database row tồn tại; cũng không nói mất dữ liệu chỉ vì app về Home trong một tình huống OS không giữ task. Chỉ rõ expected nào thuộc contract sản phẩm và expected nào phụ thuộc OS support.

### 15.6. Performance là budget, không phải equality

Hai app không cần cùng duration. Chúng cần đáp ứng workload/budget riêng đã chốt cho support matrix và không có regression ngoài policy. Ghi build mode, device tier, thermal state, cache, dataset, repetitions và công cụ.

Một latency difference có thể là dấu hiệu cần profile, không tự là equivalence failure nếu relation cho phép và cả hai đạt product target. Ngược lại, cùng chậm vượt target vẫn là conformance fail cả hai dù pair durations gần nhau.

### 15.7. Không suy latency từ log khác clock

Duration trong cùng process dùng monotonic clock. Server commit timestamp và device timestamp không cùng clock authority; trừ hai giá trị có thể chứa skew. Đo round-trip trong client và server processing duration riêng khi có instrumentation hợp lệ.

Với offline work, tách thời gian người dùng không có mạng, thời gian chờ OS cấp opportunity và thời gian xử lý khi eligible. Một average enqueue-to-ACK không phân nhóm có thể khiến scheduler policy trông như network bug.

## 16. Property-based và metamorphic testing

### 16.1. Từ ví dụ sang lớp input

Golden vectors kiểm các điểm đã biết. Property-based testing sinh input trong miền contract rồi kiểm invariant/reference model. Nó hữu ích cho numeric boundary, Unicode, collection ordering và state transitions.

Generator không nên sinh dữ liệu tùy ý không có semantics rồi coi mọi rejection là pass. Chia valid/invalid generators, ghi domain constraints và kiểm cả acceptance lẫn rejection. Khi fail, lưu input/schedule tối thiểu sau shrink để chạy lại trên Android/iOS.

### 16.2. Properties của money fixture

Với quantity 1..99 và unit 0..1.000.000.000:

- Subtotal bằng quantity × unit, không overflow trong miền đã chốt.
- Tax không âm và total bằng subtotal + tax.
- Cùng subtotal có cùng tax khi currency/rate/policy giống.
- Unit tăng khi quantity cố định không làm total giảm.
- Unit bằng 0 cho subtotal/tax/total bằng 0.
- Kết quả là integer minor units canonical, không dấu cộng/leading zero.

Không dùng “tax luôn bằng subtotal × 0.075 dưới dạng Double” làm oracle; đó có thể đưa sai rounding vào property. Reference model integer/rational độc lập và hand-reviewed boundaries vẫn cần giữ.

### 16.3. Metamorphic relation có điều kiện

Nếu input biến đổi theo một cách biết trước nhưng khó có expected toàn bộ, ta kiểm quan hệ kết quả. Ví dụ đổi title hợp lệ không đổi money; thêm unknown optional wire field không đổi known-field observation nếu decoder policy cho phép.

Không khẳng định tính tuyến tính của total khi có rounding. `total(q=2,u=7)` không nhất thiết bằng hai lần `total(q=1,u=7)`: policy làm tròn một lần trên subtotal tạo tax 1 so với 2. Đây là ví dụ property hấp dẫn nhưng sai.

### 16.4. Properties của identity và serialization

- Encode/decode hợp lệ giữ ID nguyên vẹn.
- Hai ID khác nhau không bị canonicalizer map thành một ID.
- JSON object key permutation không đổi decoded semantics.
- Array permutation chỉ không đổi kết quả nếu contract định nghĩa unordered input.
- Null/missing/empty giữ sự phân biệt đã chốt.
- Một raw number lớn không được âm thầm parse thành rounded opaque ID.

Round-trip property một mình không phát hiện encoder và decoder cùng sai theo cùng cách. Phải kết hợp golden wire vectors và consumer interoperability, ví dụ Swift đọc payload do Android test tạo và ngược lại khi đó là một phần contract.

### 16.5. State-machine model testing

Tạo reference model nhỏ chỉ giữ states/invariants, không chứa network implementation. Generator sinh command sequence hợp lệ và một số invalid transitions:

```text
CreateDraft
EditTitle
SaveLocal
StartSend
LoseResponse
RetrySameOperation
ReceiveAck
EditWhileSending
SwitchAccount
DeliverOldCallback
ReopenStore
```

Sau mỗi step, assert state conform và side-effect count trong giới hạn. Mỗi implementation nhận cùng semantic command sequence qua driver. Một model không cần mô phỏng UI control tree để tìm lỗi ACK ghi đè edit mới.

### 16.6. Shrinking schedule

Một failing sequence 120 bước khó đọc. Shrink bằng cách bỏ command không cần, giảm số item/payload và giữ causal barriers khiến lỗi vẫn xảy ra. Kết quả tốt có thể chỉ còn StartSend → Edit → Ack.

Không shrink bằng cách bỏ requirement assertion hoặc đổi expected cho dễ pass. Lưu cả seed gốc, minimized input, contract version và schedule. Sau khi sửa, thêm minimized case vào regression corpus để bug không phụ thuộc generator tìm lại.

### 16.7. Mutation testing cho suite

Các mutation có ý nghĩa:

| Mutation subject/harness | Suite phải bắt bằng gì? |
| --- | --- |
| Làm tròn thuế từng unit | Money vector q2/u7 |
| Title trim khác whitespace policy | Validation whitespace vectors |
| Đổi retry operation ID | Transport identity assertions |
| UI saved trước commit | Partial-order assertion |
| ACK overwrite newer edit | Edit-in-flight schedule |
| Xóa null thành empty | Wire/nullability vectors |
| Bỏ account generation fence | Late callback schedule |
| Comparator sort mọi event | Negative control event ordering |

Không cần chạy mutation framework lớn để có giá trị ban đầu. Một vài seeded defects có chủ ý chứng minh các hard gates thực sự được kiểm. Ghi mutation test trong môi trường test, không đưa fault hook vào release app.

## 17. Thiết kế pair runner và CI report

### 17.1. Pair identity

Một pair hợp lệ có cùng contract/corpus/scenario và subject revision tương ứng. Android artifact digest và iOS artifact digest thường khác nhau vì target binary khác; điều cần kiểm là cả hai được liên kết với candidate/source/build intent đã chọn, không ép hash hai artifact bằng nhau.

```text
PAIR ID: PAIR-CANDIDATE-17
CONTRACT: fieldcore-behavior-v1
CORPUS DIGEST: same reviewed corpus
SCENARIO SCHEDULE: EQ-ASYNC-004-v2
ANDROID SUBJECT: artifact/build identity
IOS SUBJECT: artifact/build identity
COMPARATOR: relation-v3
```

Nếu chỉ có Android result, pair status là INCOMPLETE. Không tính iOS missing như zero failures.

### 17.2. Các lane kiểm thử

```mermaid
flowchart TD
    C[Contract + corpus validation] --> H[Harness negative controls]
    H --> K[Common vectors on supported runtimes]
    K --> A[Android public consumer suite]
    K --> I[Swift public consumer suite]
    A --> P[Pair comparator + conformance report]
    I --> P
    P --> D[Target device/lifecycle/UI evidence]
    D --> G[Behavior gate decision]
```

Đây là flow kiểm behavior. Chi tiết tạo/publish AAR/XCFramework thuộc pipeline thư viện; bài chỉ yêu cầu subject identity đi xuyên tới report và consumer test thật dùng candidate đó.

### 17.3. Không dùng retry CI để biến flaky test thành xanh

Nếu một case fail rồi rerun pass, ghi cả hai execution. Rerun giúp phân loại infrastructure/flake, không xóa fail khỏi lịch sử. Có thể quarantine một noncritical flaky case theo policy có owner/deadline, nhưng hard gate data/account/side-effect không được tự bỏ qua vì “thi thoảng mới fail”.

Flake có thể là product race thật. So trace barriers, test fixture isolation và observed state trước khi tăng timeout. Một timeout tăng từ 1 giây lên 30 giây có thể che deadlock hoặc chỉ che máy CI chậm; cần bằng chứng để phân biệt.

### 17.4. Isolation giữa các case

Mỗi case có store temporary namespace, account fixture, server receipt ledger và ID generator được reset. Teardown đóng store/subscriptions và xác nhận không còn work ngoài policy.

Nếu case trước để pending callback, case sau có thể fail ngẫu nhiên hoặc pass nhờ dữ liệu cũ. Chạy suite theo thứ tự đảo/randomized order để tìm hidden dependency, nhưng lưu thứ tự thật khi fail. Không dùng một shared singleton state không reset trong runner.

### 17.5. Coverage accounting

```text
Expected case IDs: 48
Android executed IDs: 48
 iOS executed IDs: 46
Missing on iOS: EQ-047, EQ-048
Pair status: INCOMPLETE
```

Con số này là ví dụ report, không phải execution trong tài liệu. Coverage phải tính case identity, target, layer và criticality. Một vector chạy 100 lần không bù cho một critical scenario chưa chạy.

Nếu một case N/A trên target, nêu requirement/capability khiến nó không áp dụng và relation thay thế nếu có. Không dùng N/A cho iPad popover chỉ vì chưa có iPad trong khi sản phẩm tuyên bố hỗ trợ tablet.

### 17.6. Artifact của report

Lưu raw observations scrubbed, normalized observations, comparator diff, contract/corpus digests, runner/harness version, environment fingerprint và authoritative store/server snapshots cần thiết. Report HTML/Markdown chỉ là view; raw evidence giúp điều tra comparator hoặc schema bug sau này.

Không cần gom mọi build log nhiều megabyte vào một trang. Link evidence có access/retention phù hợp và ghi checksum của bundle nếu dùng. Không tự viết URL giả cho report chưa có.

### 17.7. Gate decision

- **PASS:** từng side conform, pair relation đạt, coverage critical đủ, evidence hợp lệ.
- **FAIL:** có invariant/expected vi phạm với run hợp lệ.
- **INCOMPLETE:** thiếu side/case/layer bắt buộc.
- **BLOCKED:** môi trường/capability cần thiết chưa có.
- **INVALID_RUN:** fault chưa hit, corpus sai, subject identity không khớp hoặc harness lỗi.
- **NOT_REPRODUCED:** exploratory condition cần thiết chưa xảy ra.

Định nghĩa này không biến infrastructure thành product pass/fail. Report có thể nói Android conformance PASS, iOS BLOCKED, pair INCOMPLETE; đó là kết luận chính xác hơn một nhãn xanh chung.

## 18. Triage khi hai nền tảng cho kết quả khác nhau

### 18.1. Trình tự điều tra

1. Kiểm pair identity: cùng corpus/contract/schedule và candidate không.
2. Kiểm run hợp lệ: fault/barrier/case count có thật không.
3. Kiểm oracle/reference model với phép tính hoặc policy độc lập.
4. So raw observations trước normalization.
5. Khoanh layer bằng shared-core, public-consumer và adapter tests.
6. Reproduce minimized input/schedule trên target.
7. Sửa đúng implementation/contract/harness rồi giữ regression case.

Không bắt đầu bằng “iOS khác Android nên iOS sai”. Có thể Android đang sai, cả hai cùng sai khác cách hoặc comparator đang bỏ mất một field cần thiết.

### 18.2. Ma trận phân loại mismatch

| Conformance Android | Conformance iOS | Pair | Diễn giải |
| --- | --- | --- | --- |
| PASS | PASS | PASS | Đạt relation trong scope đã chạy |
| FAIL | FAIL | PASS | Hai bên cùng sai, oracle bắt được |
| PASS | FAIL | FAIL | Khoanh iOS/consumer path rồi xác minh |
| FAIL | PASS | FAIL | Khoanh Android/consumer path rồi xác minh |
| PASS | PASS | FAIL | Relation/allowed difference hoặc observations chưa đúng |
| UNKNOWN | UNKNOWN | PASS | Differential alone chưa đủ correctness |
| PASS | BLOCKED | INCOMPLETE | Chưa có bằng chứng pair |

Dòng cả hai conform mà pair fail thường chỉ ra relation quá chặt, policy cho phép nhiều outcomes hoặc test inputs/environment chưa được match. Không tự nới relation trước khi đọc contract.

### 18.3. Định vị qua ba observations

Nếu common core trên JVM và Native đều conform, Android consumer conform nhưng Swift consumer fail, nghi ngờ exported API/wrapper/serialization hoặc actual adapter iOS. Nếu cả core targets cùng fail một money vector, shared algorithm/oracle là nơi điều tra trước.

Đây là heuristic, không phải bằng chứng tuyệt đối. Native runtime dependency hoặc compiler bug có thể tồn tại; giữ raw result và tạo repro nhỏ trước khi quy trách nhiệm cho framework/toolchain.

### 18.4. Sửa contract có kiểm soát

Có khi test làm lộ requirement mơ hồ, ví dụ order của errors chưa được chốt. Đội có thể quyết định contract mới, cập nhật vectors/consumers và migration note nếu cần. Nhưng phải ghi đây là behavior change, không sửa expected âm thầm để giữ tên test cũ.

Nếu old app/backend/data phụ thuộc order/error semantics, compatibility còn cần đánh giá. Test tương đương giúp phát hiện drift; nó không tự quyết định drift đó có được sản phẩm chấp nhận hay không.

## 19. Ma trận 48 ca kiểm thử tương đương hành vi

Các mã **EQ-001…EQ-048** là test designs, chưa thực thi; trạng thái mặc định **NOT_RUN**. Chúng là mã quản lý suite, có thể tham chiếu một hoặc nhiều vector chi tiết như EQ-MONEY-001. Mỗi execution cần platform/layer/build/environment, expected/observed và evidence.

### 19.1. Contract, oracle và dữ liệu (EQ-001…EQ-012)

| Mã | Tình huống | Assertion portable | Lớp chính |
| --- | --- | --- | --- |
| EQ-001 | Corpus manifest/schema | Case IDs duy nhất, version/digest hợp lệ | Harness |
| EQ-002 | Empty/missing vector bundle | Không zero-test PASS | Harness |
| EQ-003 | Fixture money gốc | 5997/450/6447 exact | Core |
| EQ-004 | Half-up boundary subtotal 20 | Tax 2, total 22 | Core |
| EQ-005 | Per-unit rounding trap q2/u7 | Tax 1, total 15 | Core |
| EQ-006 | Max range fixture | 99000000000/7425000000/106425000000 | Core |
| EQ-007 | Invalid price formats | Code/precedence đúng, không parse lỏng | Wire/core |
| EQ-008 | Null/missing/empty asset | Phân biệt theo schema v1 | Wire |
| EQ-009 | Title whitespace policy | Cùng valid/invalid và error path | Core |
| EQ-010 | Unicode normalization/length boundary nếu có | Không lẫn code unit/grapheme | Wire/UI |
| EQ-011 | Collection order và duplicates | Tie-breaker/cardinality đúng | Core/UI |
| EQ-012 | Local date/instant/zone | Không đổi ngày hoặc parse theo locale ngầm | Wire/core |

### 19.2. Public consumers và comparator (EQ-013…EQ-024)

| Mã | Tình huống | Assertion portable | Lớp chính |
| --- | --- | --- | --- |
| EQ-013 | Common suite trên JVM/Native | Cùng vectors conform ở mỗi runtime | Shared tests |
| EQ-014 | Android public facade | Money/errors không mất ở mapping | Consumer |
| EQ-015 | Swift public wrapper | Nullability/errors/exact integer giữ | Consumer |
| EQ-016 | Unknown optional wire field | Known semantics giữ theo policy | Wire |
| EQ-017 | Unknown enum bắt buộc | Không silent default sang success | Wire |
| EQ-018 | JSON object key permutation | Tương đương semantic | Comparator |
| EQ-019 | Error array bị đảo | Bị phát hiện khi order là contract | Comparator |
| EQ-020 | Opaque ID normalization | Giữ equality/distinctness/scope | Comparator |
| EQ-021 | Amount đổi một minor unit | Negative control phải fail | Comparator |
| EQ-022 | Null bị đổi empty | Negative control phải fail | Comparator |
| EQ-023 | Normalizer bỏ ownership field | Harness review/test phát hiện | Harness |
| EQ-024 | Cả hai subject cùng bug | Oracle fail dù differential pass | Oracle |

### 19.3. Async, persistence và side effects (EQ-025…EQ-036)

| Mã | Tình huống | Assertion portable | Lớp chính |
| --- | --- | --- | --- |
| EQ-025 | Local transaction failure F1 | Không false saved/partial queue | Store |
| EQ-026 | Commit xong chưa signal F2 | Reopen tìm được pending work | Store/recovery |
| EQ-027 | Timeout trước receive F3 | Retry giữ operation identity | Sync |
| EQ-028 | Commit server rồi drop response F4 | 2 attempts, 1 mutation, r8 | Server contract |
| EQ-029 | ACK local commit fail F5 | Không false synced, reconcile được | Store/sync |
| EQ-030 | UI saved trước commit | Temporal negative control fail | Trace/UI |
| EQ-031 | ACK overwrite edit mới | Desired seq mới không mất | Sync |
| EQ-032 | Conflict local/remote | Giữ B/L/R và error meaning | Sync/UI |
| EQ-033 | Callback duplicate | Một terminal completion | Bridge |
| EQ-034 | Cancel-vs-success schedules | Outcome/side effect theo phase | Bridge |
| EQ-035 | Account switch trước result | Không write/render sang scope mới | Consumer/security |
| EQ-036 | Retry due time | Không send sớm, virtual schedule đúng | Policy |

### 19.4. Native behavior, UX và evidence (EQ-037…EQ-048)

| Mã | Tình huống | Assertion portable | Lớp chính |
| --- | --- | --- | --- |
| EQ-037 | Rotation/view recreation | Draft/selection theo contract, không duplicate | Device/UI |
| EQ-038 | Process relaunch | Durable data/queue còn, không giả cleanup | Device/store |
| EQ-039 | Permission denied/limited | Typed state/fallback đủ meaning | Adapter/device |
| EQ-040 | Background opportunity bị delay | Pending đúng, foreground recovery | Adapter/device |
| EQ-041 | Share/picker dismiss | Payload đúng, draft/selection giữ | Adapter/UI |
| EQ-042 | Listener unsubscribe | Native count về baseline theo policy | Adapter |
| EQ-043 | UI thread/actor boundary | Không unsafe mutation/deadlock | Native consumer |
| EQ-044 | TalkBack/VoiceOver task | Hoàn tất cùng task và hiểu error | Accessibility |
| EQ-045 | Large font/locale/landscape | Critical action còn dùng được | UI |
| EQ-046 | Pair thiếu iOS/case/digest mismatch | INCOMPLETE/INVALID_RUN, không PASS | Report |
| EQ-047 | Flaky rerun | Giữ fail history, owner/triage rõ | CI |
| EQ-048 | Artifact/contract/corpus provenance | Report trỏ đúng subject và relation | Evidence |

### 19.5. Không đếm test thay cho coverage

Ma trận có 48 case designs, không phải 48 tests đã pass. Một số cần nhiều execution: EQ-034 có ít nhất ba schedules; EQ-037 cần target configurations; EQ-044 cần hai screen readers. Case ID tổng hợp không được che mất các execution bắt buộc.

Coverage report nên có dimension: behavior clause, data partition, schedule, platform, runtime/consumer layer và device class. Dùng risk để chọn tổ hợp, ghi rationale cho phần không chạy; không thử mọi tích Descartes vô hạn mà không có mục tiêu.

### 19.6. Required subset cho demo ban đầu

Nếu timebox nhỏ, demo tối thiểu gồm EQ-003/005/008/014/015/021/025/028/031/035/041 và report coverage. Những ca còn lại vẫn NOT_RUN, không gọi toàn suite hoàn tất.

Subset này kiểm một money trap, một wire trap, hai native consumer surfaces, một comparator negative control, transaction, retry side effect, edit-in-flight, account fence và system UI state. Production scope có thể cần nhiều critical cases khác theo requirement thật.

## 20. Bài tập A–H: tự thiết kế và đọc diff

Các bài là nhánh độc lập, không cộng revision/attempt hoặc số liệu giữa nhánh. Mỗi bài nộp contract clause, expected độc lập, observation cần thu, normalization cho phép và cách kiểm trên cả hai target.

### 20.1. Bài A — Hai implementation cùng sai tiền

Android và iOS đều tính quantity 2, unitPriceMinor 7, tax 750 basis points. Cả hai trả subtotal 14, tax 2, total 16. Differential comparator báo bằng nhau.

Hãy xác định conformance/pair status, expected đúng và một test negative control giúp ngăn lỗi này được gọi PASS. Nêu vì sao cùng shared function không đủ làm oracle.

### 20.2. Bài B — ID lớn qua wrapper

Wire fixture có `externalId="9007199254740993"`. Android giữ nguyên chuỗi; một wrapper khác parse qua floating-point rồi trả `"9007199254740992"`. Comparator hiện tại thay mọi ID bằng `<id>`.

Hãy sửa observation/comparator policy, nêu assertion identity và boundary cần kiểm. ID này là opaque string; không cần tính toán trên nó.

### 20.3. Bài C — Error order và localized message

Expected errors theo contract:

```json
[
  {"field":"title","code":"TITLE_REQUIRED"},
  {"field":"quantity","code":"QUANTITY_OUT_OF_RANGE"}
]
```

Android trả đúng order, message tiếng Việt. iOS trả order ngược, message tiếng Anh. Một người đề xuất sort errors và bỏ messages trước so. Chọn phần nào hợp lệ ở domain layer, phần nào làm yếu contract và UI test nào vẫn cần.

### 20.4. Bài D — Trace khác thứ tự

```text
Android:
  save_requested -> local_commit -> queue_eligible -> ui_saved -> send

iOS:
  save_requested -> local_commit -> ui_saved -> queue_eligible -> send
```

Contract chỉ yêu cầu local_commit trước queue_eligible/ui_saved và queue_eligible trước send. Hai trace có tương đương không? Thêm một trace fail mà comparator partial-order phải bắt, không chỉ so terminal state.

### 20.5. Bài E — ACK mất sau server commit

Server r7 nhận OP-1, apply r8 rồi drop response. Android retry OP-1; iOS tạo OP-2 cùng payload. Test server có dedup theo operation key và revision check theo contract.

Nêu observations cần lấy để phân biệt attempts, logical operations và mutations. Nếu iOS OP-2 bị revision mismatch nên mutation count vẫn 1, behavior có tự nhiên đạt không?

### 20.6. Bài F — Rerun xanh

EQ-035 account callback fail một lần trên iOS, rerun pass. Android pass. CI hiện chỉ giữ execution cuối và report pair PASS. Hãy sửa report policy, nêu bước triage và vì sao tăng timeout không giải quyết được một stale write đã quan sát.

### 20.7. Bài G — Background timing

Android test chạy sync sau 12 giây, iOS sau 4 phút khi app ở nền. Cả hai giữ pending state và cuối cùng persist ACK. Product chưa chốt deadline; suite đang assert hai duration lệch dưới 1 giây.

Xác định assertion nào cần xem lại, claim nào có thể kết luận và dữ liệu còn thiếu. Nếu product thực sự cần một deadline không thể đạt ở iOS target, có được xóa timing test rồi gọi parity pass không?

### 20.8. Bài H — Zero tests trên iOS

Android runner đọc 48 case IDs. iOS test bundle path sai nên đọc zero vectors, test loop không chạy và exit 0. Pair report chỉ so số failures, cả hai bằng 0.

Thiết kế corpus/coverage handshake, expected status và một test harness negative control. Nêu vì sao “build iOS thành công” không sửa được lỗi evidence này.

## 21. Phần tự đối chiếu bài tập

### 21.1. Bài A

Expected subtotal 14; tax half-up trên subtotal là floor((14×750+5000)/10000)=1; total 15. Cả hai **conformance FAIL**, differential equality có thể PASS nhưng gate tổng FAIL. Golden q2/u7 và oracle integer/rational độc lập bắt được lỗi làm tròn từng unit.

Negative control có thể thay observation tax từ 1 sang 2 và kiểm comparator/oracle fail tại taxMinor. Không tạo expected bằng hàm production đang sai, vì như vậy golden mất tính độc lập.

### 21.2. Bài B

Opaque externalId cần so exact string. Dùng observation raw wire và public-wrapper output, không parse qua floating-point; nếu normalizer map token, nó chỉ được map generated opaque IDs theo bijection có quan hệ, không bỏ mất một external ID contract yêu cầu giữ nguyên.

Sửa comparator để thay một chữ số bị phát hiện. Test encode/decode cross-consumer và wrapper thực là cần thiết; core Kotlin/Swift có thể đúng nhưng conversion layer vẫn làm tròn.

### 21.3. Bài C

Bỏ localized message khỏi domain exact comparison hợp lệ vì error code/field là contract portable; message kiểm riêng theo UI locale/accessibility. Sort error list không hợp lệ khi order đã được chốt. iOS conformance fail về order.

UI vẫn cần kiểm errors hiện đúng field, focus/announcement và người dùng sửa được cả hai. Cùng code không chứng minh error bị gắn vào đúng control.

### 21.4. Bài D

Hai trace được cho là tương đương theo partial order đã nêu. queue_eligible và ui_saved độc lập với nhau sau commit trong contract này.

Trace `save_requested -> ui_saved -> local_commit -> queue_eligible -> send` fail vì feedback trước commit. Trace cuối cùng vẫn Pending/Synced đúng không bù được việc đã báo saved khi data chưa durable.

### 21.5. Bài E

Thu request key/fingerprint từng attempt, server receipt/mutation ledger, revision và local outcome/error. Android giữ một logical operation với hai attempts, một mutation. iOS tạo operation mới là contract fail ngay cả nếu revision check tình cờ ngăn mutation thứ hai.

Revision mismatch có thể tạo conflict giả và làm user phải xử lý việc chính họ đã gửi thành công. Idempotency và concurrency precondition giải quyết hai vấn đề khác nhau; không lấy một cơ chế tình cờ che cơ chế kia để gọi đúng.

### 21.6. Bài F

Giữ cả fail và rerun pass, pair gate chưa PASS cho hard invariant account isolation. Khoanh input/schedule/subject/harness, tái hiện callback sau scope switch và kiểm raw store/UI observations. Nếu fail hợp lệ, tạo defect và regression schedule.

Tăng timeout có thể đổi thời điểm race nhưng không làm một cross-account write đã xảy ra trở thành hợp lệ. Rerun xanh là dữ kiện về tính không ổn định, không là bằng chứng fail trước không tồn tại.

### 21.7. Bài G

Assertion lệch duration dưới 1 giây chưa có cơ sở product và không phản ánh OS scheduling contract. Có thể kết luận pending/ACK behavior trong các execution đã chạy nếu evidence hợp lệ, đồng thời report durations riêng.

Cần requirement timing, support matrix, execution opportunity/conditions và nhiều observation phù hợp để quyết định. Nếu deadline là hard requirement nhưng target không đáp ứng, đó là conformance/feasibility gap cần đổi thiết kế/requirement có thẩm quyền; không xóa test âm thầm.

### 21.8. Bài H

Runner xuất expected/executed case IDs, corpus digest và count; comparator kiểm set equality/coverage trước đọc failure count. iOS zero vectors là INVALID_RUN hoặc INCOMPLETE theo policy, pair không PASS.

Negative control làm loader trả empty hoặc digest khác phải bị harness gate chặn. Build iOS chỉ chứng minh compile/package, không chứng minh vector đã chạy hoặc behavior conform.

## 22. Một lượt chạy end-to-end của bộ kiểm thử

### 22.1. Chuẩn bị manifest của pair

Bắt đầu từ candidate đã có identity, không rebuild tùy tiện giữa hai executions mà không đổi run metadata. Nếu cần sửa app/harness, tạo run mới và giữ liên kết tới lỗi cũ.

```json
{
  "pairId": "PAIR-DEMO-001",
  "contractVersion": "fieldcore-behavior-v1",
  "corpusVersion": "corpus-v1",
  "corpusDigest": "COMPUTED_DIGEST",
  "comparatorVersion": "relation-v1",
  "requiredCaseIds": ["EQ-003", "EQ-005", "EQ-028", "EQ-035"],
  "targets": {
    "android": {"buildId": "ACTUAL_ANDROID_BUILD"},
    "ios": {"buildId": "ACTUAL_IOS_BUILD"}
  }
}
```

Manifest này minh họa subset demo, không tự gán PASS. Thực thi đầy đủ ma trận cần requiredCaseIds theo scope đã chốt. Không dùng wildcard “all” nếu report không lưu expansion cụ thể ở thời điểm chạy.

### 22.2. Preflight runner

Runner kiểm schema version, corpus digest, duplicate case IDs, platform capabilities cần thiết và subject identity trước khi chạy. Nó tạo temporary store/server namespace riêng cho run, reset clock/ID/random fixtures và kiểm baseline resource counters nếu suite cần.

Một preflight fail phải dừng dependent execution và ghi lý do. Nếu không có iOS device cho case cần real share UI, không thay bằng fake mà vẫn giữ label DEVICE. Có thể chạy phần logic còn độc lập, nhưng pair coverage giữ phần BLOCKED.

### 22.3. Chu trình một case

```text
load vector and expected contract clauses
create isolated composition
verify initial state
install fault script and barriers
send semantic stimuli through public consumer entry point
wait for defined checkpoints/terminal condition
read authoritative store/server/resource observations
capture UI state when required
validate conformance against oracle
write raw observation and execution metadata
cleanup and verify no unexpected work/resources remain
```

Nếu cleanup fail, report giữ cả behavior result lẫn cleanup result. Case tiền có thể conform nhưng teardown leak làm run không đủ sạch cho case tiếp; không để error cleanup che mất diff gốc.

### 22.4. Pair aggregation

```text
for every required case execution:
  require Android result exists
  require iOS result exists
  require matching contract/corpus/scenario identity
  require both runs valid
  validate each side against oracle
  apply only approved normalization
  compare according to relation for this case
  attach mismatch paths and raw evidence references
```

Aggregate không tự biến unavailable capability thành empty observation. Missing field có thể là schema error hoặc observation gap; nó không tương đương null trừ khi contract nói rõ.

### 22.5. Report ví dụ có một mismatch

| Case | Android conform | iOS conform | Pair | Phát hiện |
| --- | --- | --- | --- | --- |
| EQ-003 | PASS | PASS | PASS | Fixture gốc đúng |
| EQ-005 | PASS | FAIL | FAIL | iOS tax=2, expected=1 |
| EQ-028 | PASS | PASS | PASS | Hai attempts, một mutation |
| EQ-035 | PASS | BLOCKED | INCOMPLETE | iOS scope driver chưa có |

Bảng là **kết quả giả định để đọc report**, không phải execution của repository. Gate tổng chưa PASS vì vừa có mismatch vừa thiếu critical case. Một average 75% hoặc ba ô xanh không thay được hai vấn đề đó.

### 22.6. Defect từ report

```text
DEFECT: EQ-PRICE-ROUNDING
CONTRACT CLAUSE: tax rounded once on draft subtotal, half-up nonnegative
CASE/VECTOR: EQ-005 / q=2, unit=7, rate=750 bps
ANDROID OBSERVATION: subtotal=14, tax=1, total=15
IOS OBSERVATION: subtotal=14, tax=2, total=16
EXPECTED DERIVATION: floor((14*750+5000)/10000)=1
PAIR IDENTITIES: [actual metadata from run]
MINIMAL REPRO: evaluate price vector through Swift public wrapper
LIKELY BOUNDARY: wrapper recalculates per-unit tax
REGRESSION: same golden vector in common and public-consumer suites
```

Likely boundary là giả thuyết triage, không kết luận trước khi đọc implementation. Có thể wrapper không tính lại mà parser/formatter làm sai; raw observation theo từng boundary giúp xác định.

### 22.7. Sau khi sửa

Chạy minimized case trên layer bị ảnh hưởng, sau đó các required checks liên quan đã chốt: golden money corpus, native consumer mapping và pair comparison. Không cần lặp mọi hardware test nếu thay đổi là arithmetic thuần và không đụng adapter; cũng không bỏ consumer test nếu bug nằm ở wrapper.

Report mới liên kết defect/run trước, ghi artifact/runner/corpus versions và observed result. Không sửa file report cũ từ FAIL thành PASS. Lịch sử giúp hiểu một release candidate nào đã được kiểm và một fix nào thực sự đóng lỗi.

## 23. Những sai lầm làm suite cho kết luận sai

### 23.1. Chỉ so Android với iOS

Differential testing tìm drift, không tự chứng minh correctness. Hai side có thể cùng dùng shared bug. Golden/reference model/invariants độc lập là lớp bắt buộc cho những behavior có expected xác định như tiền, validation và side-effect count.

### 23.2. Dùng một side làm baseline bất biến

Nếu Android đang được phát hành lâu hơn, nó có giá trị compatibility reference nhưng không mặc nhiên là requirement đúng. Bug cũ có thể đang tồn tại. Phân biệt “phải giữ behavior cũ vì compatibility” với “đây là behavior nghiệp vụ mong muốn”; quyết định sửa có thể cần migration/product review.

### 23.3. So JSON bytes hoặc sort mọi thứ

So bytes fail vì key order/format không có ý nghĩa; sort mọi array lại che lỗi order/cardinality. Parse typed schema, dùng field policy và negative controls để comparator vừa đủ chặt.

### 23.4. Tolerance quá rộng

Tolerance có lý do ở latency hoặc một số tính toán floating-point khoa học, nhưng exact money/ID/revision/error code không được hưởng tolerance chung. Một số nhỏ bị sai vẫn có thể gây tác động nghiệp vụ lớn.

### 23.5. Sleep thay synchronization

Sleep dài làm suite chậm và vẫn flaky. Chờ authoritative checkpoint/expectation hoặc virtual scheduler phù hợp. Khi test cần OS behavior exploratory, ghi điều kiện thật có xảy ra không thay vì kéo sleep rồi tự gọi PASS.

### 23.6. Normalizer làm việc của sản phẩm

Mapping error/native null/ID sai trong comparator che bug adapter. Chỉ normalize khác biệt được phép của observations. Transformation cần để sản phẩm đúng phải nằm trong subject và có test riêng.

### 23.7. Common test pass được suy thành Swift integration pass

Kotlin/Native test runner không gọi cùng exported surface mà app Swift dùng nếu test viết hoàn toàn bằng Kotlin. Wrapper, nullability, callback completion và package integration cần consumer test thực. Tương tự Android local JVM không thay actual Android storage/system API.

### 23.8. Zero vectors hoặc missing target vẫn xanh

Exit code 0 và failure count 0 không đảm bảo test đã chạy. Kiểm case IDs/count/digest/target completion. Pair cần hai phía đầy đủ theo scope, không dùng denominator chỉ gồm tests tình cờ thực thi.

### 23.9. Rerun xóa fail

Giữ fail history, phân loại flake/infrastructure/product race bằng evidence. Một hard invariant fail hợp lệ không được loại chỉ vì lần sau pass. Quarantine phải có policy/owner/deadline và không dùng để phát hành qua data/account gate.

### 23.10. So lifecycle callbacks một-một

OS lifecycle không có mapping một-một. So semantic owner transition, persisted state, stale-callback behavior và resource policy. Ghi platform action thực; không gọi rotation là process death hoặc harness terminate là system memory-pressure kill.

### 23.11. Final state đúng che feedback sai

Nếu UI báo saved trước commit rồi cuối cùng commit thành công, final snapshot có thể đúng nhưng temporal contract fail. Nếu user rời app ngay sau feedback, dữ liệu có thể mất. Giữ partial-order assertions cho những feedback có ý nghĩa bảo toàn dữ liệu.

### 23.12. Observability hook làm thay behavior

Logging synchronously, extra locks hoặc debug-only storage có thể đổi schedule và che race. Giữ hook nhẹ, biết overhead, chạy một số checks trên release-like build và đối chiếu native profiler khi cần. Không dùng instrumentation đầy đủ làm bằng chứng performance đại diện mà không ghi ảnh hưởng.

## 24. Deliverables, milestones và rubric

### 24.1. Milestone 0 — Contract và oracle

Nộp behavior clauses, allowed differences và independent expected derivations. Review được các câu như saved, synced, cancelled và unsupported nghĩa chính xác gì. Exit: không còn expected dạng “giống Android” mà không có rationale.

### 24.2. Milestone 1 — Corpus và comparator

Nộp schema/version/digest, golden vectors, field comparison policy và negative controls. Exit: comparator bắt được amount +1, ID drift, error order, missing queue và forbidden temporal order; key permutation được phép không tạo false fail.

### 24.3. Milestone 2 — Core và public consumers

Chạy common corpus trên runtimes được hỗ trợ, rồi Android facade và Swift wrapper thật. Exit: loader coverage không zero/missing, result giữ exact values/error semantics và report có subject identity.

### 24.4. Milestone 3 — Async và adapter contracts

Nộp fault schedules, barriers, virtual-time tests và actual-store/native-adapter runs cần thiết. Exit: commit/feedback order đúng, ACK lost không duplicate, edit mới không mất, callback cũ không vượt scope.

### 24.5. Milestone 4 — Device task parity

Chạy lifecycle/system UI/accessibility tasks trên support matrix đã chọn. Exit: mỗi platform có observed result, các limitation OS không bị gọi nhầm PASS và UI có thể hoàn tất task cốt lõi.

### 24.6. Milestone 5 — Pair report và decision

Nộp raw/normalized observations, diff paths, coverage, defect ledger và gate decision. Exit: một reviewer chưa xem code vẫn biết đã kiểm behavior gì trên target nào, còn unknown gì và vì sao kết luận được đưa ra.

### 24.7. Bộ artifact phải nộp

1. Contract và allowed-difference table.
2. Corpus vectors/schema/manifest và expected derivations.
3. Android/iOS runners với test composition được ghi rõ.
4. Public-consumer tests, không chỉ internal helper calls.
5. Comparator/normalizer policy và negative-control report.
6. Fault scripts, minimized schedules và seeds/generated inputs khi có.
7. Store/server/resource/UI observations authoritative.
8. Environment/subject/corpus/comparator identities.
9. Pair coverage/conformance/equivalence report.
10. Defect triage, limitations và follow-up owner.

Không cần xây một framework test tổng quát trước khi có vài case quan trọng. Một suite nhỏ với oracle rõ, fault đúng boundary và evidence đúng consumer có giá trị hơn một comparator JSON tùy ý không biết requirement.

### 24.8. Rubric

| Tiêu chí | Trọng số | Bằng chứng |
| --- | ---: | --- |
| Contract/oracle độc lập | 20% | Behavior clauses, calculations, allowed differences |
| Corpus/data boundaries | 20% | Golden vectors, exact precision/null/Unicode policies |
| Async/side-effect semantics | 25% | Partial order, fault schedules, mutation/store assertions |
| Native consumer/device coverage | 20% | Android facade, Swift wrapper, actual target evidence |
| Comparator/report quality | 15% | Negative controls, diffs, identities, honest coverage |

Hard gates: không false saved/synced, không duplicate business mutation trong contract, không cross-account result application, không làm mất exact identity/money và không báo pair PASS khi thiếu critical execution. Điểm trình bày hoặc số lượng tests không bù hard gate fail.

### 24.9. Giới hạn của bài và kết luận thực hành

Các code snippets, **48 ca EQ**, fault schedules, bảng report và **8 bài tập A–H** là học liệu thiết kế, chưa được build/chạy trên SDK, thiết bị hoặc backend trong repository. Người học cần hiện thực helpers, pin API/toolchain, chạy subject thật và điền observed outputs trước khi tuyên bố suite đạt. Content QA chuyên môn thuộc bước tiếp theo của quy trình.

Kiểm thử tương đương hành vi có giá trị khi nó giữ cả hai câu hỏi: **mỗi nền tảng có đúng hợp đồng không và hai nền tảng có cùng meaning ở những điểm cần giống không**. Hãy chốt oracle, quan sát boundary thật, cho phép khác biệt OS có lý do và bảo vệ các invariant không được đánh đổi. Khi một diff xảy ra, bộ kiểm thử phải giúp tìm đúng layer và cung cấp một repro đủ nhỏ để sửa, thay vì chỉ đưa ra hai cột màu đỏ/xanh.
