# Quản lý kiểu dữ liệu, lỗi và bất đồng bộ qua ranh giới ngôn ngữ

## Bối cảnh và mục tiêu

Một lời gọi từ Swift vào Kotlin, từ Dart vào Kotlin/Swift hay từ TypeScript vào native module có thể rất ngắn nhưng đi qua hai hệ kiểu, hai mô hình thực thi và hai cách quản lý tài nguyên.
Nếu số nguyên lớn bị chuyển qua `Double`, caller có thể nhận một ID khác mà không thấy exception.
Nếu `null` vừa nghĩa “không có dữ liệu” vừa nghĩa “đã lỗi”, UI có thể hiển thị trống thay vì cho người dùng sửa.
Nếu task bị hủy trước khi native handle được trả về, một wrapper trông đúng vẫn có thể để công việc chạy vô chủ.

Bài thuộc chương **Chia sẻ mã và tích hợp** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành app Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền, đồng thời chọn mức chia sẻ mã phù hợp.
Trọng tâm là bảo toàn **ý nghĩa giá trị, kết quả và thứ tự sự kiện** khi qua ranh giới ngôn ngữ.
Bài không hướng dẫn lại cách chia port storage/network hay đóng gói framework; những phần đó là bối cảnh để hợp đồng liên ngôn ngữ được kiểm chứng.

Sau bài học, bạn có thể:

1. Tách kiểu nội bộ, kiểu công khai và biểu diễn truyền qua bridge.
2. Viết quy tắc range, precision, đơn vị, absence, ordering và ownership cho dữ liệu.
3. Thiết kế các kết quả không tạo trạng thái mâu thuẫn và giữ được unknown values có chủ đích.
4. Phân biệt lỗi nghiệp vụ, lỗi thực thi, lỗi protocol, cancellation và kết quả side effect chưa rõ.
5. Chuyển callback một lần thành `suspend`, `async` hoặc `Future/Promise` với một điểm kết thúc được bảo vệ.
6. Xử lý race khi cancel, timeout, callback và đăng ký native handle xảy ra đồng thời hoặc reentrant.
7. Thiết kế stream có sequence, replay, buffering, terminal và cleanup rõ.
8. Áp dụng cùng nguyên tắc cho Kotlin/Swift, Flutter platform channels, React Native native module và C ABI khi phù hợp.
9. Tạo bảng test vector, kiểm round-trip và fault injection để bắt sai lệch ngữ nghĩa.
10. Đánh giá thay đổi contract bằng evidence thay vì chỉ thấy codegen hoặc compiler không báo lỗi.

Tình huống xuyên suốt là ứng dụng giả định **Phiếu Công Việc**.
Nhân viên mở phiếu, nhập phép đo, sửa ghi chú, tạo tệp tóm tắt và theo dõi tiến trình đồng bộ.
Các tên `WorkTicket`, `TicketInterop`, `NativeTicket`, số phiên bản, IDs, số liệu và timelines là dữ liệu giáo dục, không mô tả một SDK hoặc dự án thật.
Code có nhãn skeleton/pseudocode nhằm giải thích contract, chưa được build hoặc thực thi trong bước soạn bài.
Không có ghi chú bổ sung riêng của nhiệm vụ.

## 1. Ranh giới ngôn ngữ là ranh giới ngữ nghĩa

### 1.1. Cùng tên kiểu chưa chắc cùng tập giá trị

`Int` có thể là 32 bit trong một API và là kiểu phụ thuộc kiến trúc trong API khác.
`number` của JavaScript không phải số nguyên 64 bit chính xác.
`String` của hai ngôn ngữ có thể đếm độ dài theo đơn vị khác nhau.
Một collection read-only có thể vẫn nhìn thấy dữ liệu mutable đang bị producer thay đổi.

Khi truyền dữ liệu, cần bảo toàn cả **giá trị**, **ý nghĩa** và **điều kiện sử dụng**.
Một chuỗi đường dẫn giống hệt sau round-trip vẫn không chứng minh file tồn tại khi consumer mở nó.
Một số milliseconds round-trip đúng nhưng bị caller hiểu thành seconds vẫn sai contract.
Kiểu compile-time chỉ bao phủ một phần của vấn đề.

| Khía cạnh | Câu hỏi phải trả lời | Ví dụ lỗi |
|---|---|---|
| Tập giá trị | Giá trị nhỏ nhất, lớn nhất, có NaN/Infinity không? | Revision lớn bị làm tròn |
| Biểu diễn | Số, chuỗi decimal, bytes hay object? | Chuỗi `"0012"` mất số 0 đầu |
| Ý nghĩa | ID, lượng đo, tiền, instant hay duration? | Epoch milliseconds hiểu thành seconds |
| Absence | Thiếu, null, rỗng, chưa tải khác nhau thế nào? | PATCH vô tình xóa ghi chú |
| Ownership | Bản sao, borrowed view hay handle? | Native buffer đã giải phóng |
| Thời gian | Callback có thể tới trước khi `start` trả về? | Mất handle khi cancel |
| Lỗi | Điều gì là expected outcome? | User cancel thành lỗi crash |
| Phiên bản | Consumer cũ gặp field/case mới làm gì? | Unknown status bị coi là success |

### 1.2. Ba lớp kiểu dữ liệu

Một domain model giàu kiểu có thể dùng value class, sealed hierarchy hoặc generic nội bộ.
Kiểu công khai cho consumer nên phản ánh nhu cầu ổn định của API.
Biểu diễn truyền qua bridge phải thuộc tập mà transport/export mechanism hỗ trợ.
Ba lớp không nhất thiết giống hệt nhau.

```text
Domain:
  TicketId, Revision, Quantity, Patch<Note>, DomainOutcome

Public facade:
  TicketSnapshot, UpdateTicketRequest, UpdateTicketOutcome

Bridge representation:
  schemaVersion, decimal strings, tagged records, bounded arrays
```

Mapping có chủ đích giúp giữ invariant domain mà không ép mọi construct nội bộ xuất qua foreign interface.
Ngược lại, mapping quá tùy tiện có thể tạo hai hệ model lệch nhau.
Đặt test ở các điểm chuyển đổi và giữ một nguồn đặc tả về ý nghĩa field.

### 1.3. Tách source compatibility, transport compatibility và behavior

Một thay đổi có thể không làm caller compile lỗi nhưng vẫn thay hành vi.
Ví dụ thêm giá trị enum mới không đổi method signature, song caller cũ dùng nhánh mặc định “thành công” có thể xử lý sai.
Thêm timeout mặc định ngắn hơn cũng không đổi kiểu trả về nhưng thay khả năng hoàn tất thao tác.

| Loại tương thích | Điều cần kiểm |
|---|---|
| Source | Caller có biên dịch với signature mới không? |
| Export/ABI | Symbol, layout, calling convention có còn đúng không? |
| Codec/schema | Producer và consumer có encode/decode được không? |
| Semantics | Cùng input có giữ postcondition và meaning không? |
| Temporal | Ordering, cancellation, timeout, replay có giữ contract không? |
| Persisted data | Representation cũ còn đọc và diễn giải đúng không? |

Không nên dùng một câu “backward compatible” mà không nói lớp nào.
Một app cùng đóng gói code hai phía vẫn có dữ liệu đã lưu bởi version cũ, callback đang chờ hoặc cache được khôi phục sau update.
Contract cần nhìn cả thời gian sống của dữ liệu, không chỉ lần build hiện tại.

### 1.4. Một operation có bốn identity khác nhau

Để tránh trộn ý nghĩa, phân biệt:

- `logicalOperationId`: ý định nghiệp vụ bền, có thể sống qua retry/process restart.
- `requestId`: một lần gọi boundary cụ thể.
- `attemptId`: một lần thử execution hoặc network cho logical operation.
- `subscriptionId`: một phiên quan sát stream, không phải business mutation.

Hai request khác nhau có thể tham gia cùng logical operation.
Một subscription mới sau mở lại màn không tạo business operation mới.
Một retry không nên dùng ID của view hoặc callback pointer làm khóa dữ liệu bền.
Những identity này có lifetime và mục đích khác nhau, cần ghi trong schema thay vì dùng chung trường `id` mơ hồ.

### 1.5. Hợp đồng theo ba chiều

Một đặc tả đủ dùng bao gồm:

```text
VALUE:
  Schema, ranges, units, null/missing, unknown handling.

OUTCOME:
  Success, expected failure, execution failure, cancellation,
  unknown side-effect result, diagnostics policy.

TIME:
  Start/registration, callback context, ordering, completion count,
  cancel races, timeout, teardown and resource lifetime.
```

Một DTO đúng nhưng không quy định callback có thể gọi mấy lần chưa phải hợp đồng async đầy đủ.
Một cancellation policy rõ nhưng không bảo toàn revision 64 bit cũng chưa đủ.
Tư duy ba chiều giúp người review tìm vùng thiếu trước khi code được đưa vào app.

## 2. Đặc tả dữ liệu cho Phiếu Công Việc

### 2.1. Các hành vi được dùng làm ví dụ

App cần ba nhóm operation:

1. Đọc một snapshot phiếu theo ID và revision.
2. Áp dụng thay đổi ghi chú với ba khả năng: giữ nguyên, xóa hoặc đặt giá trị.
3. Tạo tệp tóm tắt, quan sát progress và nhận handle đầu ra.

Những hành vi này được chọn để minh họa kiểu, lỗi và async.
Chúng không yêu cầu một framework cụ thể hay một thiết kế storage/network cụ thể.
Domain quyết định điều kiện nghiệp vụ; boundary quyết định cách thể hiện chúng cho các ngôn ngữ.

### 2.2. Bảng contract đầu vào

| Field | Ý nghĩa | Biểu diễn boundary đề xuất trong ví dụ |
|---|---|---|
| `schemaVersion` | Phiên bản schema của envelope | Signed integer nhỏ, giá trị đã hỗ trợ |
| `requestId` | Correlate một lời gọi | Chuỗi opaque, không rỗng, giới hạn độ dài |
| `ticketId` | Định danh phiếu | Chuỗi canonical; không ép sang số |
| `expectedRevision` | Revision phải khớp | Decimal string nonnegative, nằm trong signed 64-bit |
| `notePatch` | Giữ/xóa/đặt ghi chú | Tagged union có invariant rõ |
| `measurement` | Giá trị đo có đơn vị | Decimal string và unit code theo domain |
| `timeoutMillis` | Ngân sách chờ local | Integer có range đã định; không phải deadline remote |
| `ownerGeneration` | Phiên owner trong process | Giá trị opaque hoặc integer bounded theo contract |

`ownerGeneration` giúp tránh áp kết quả vào phiên mới nhưng không phải chứng cứ phân quyền server.
Không truyền token hoặc native object vào mọi DTO chỉ để tiện callback.
Càng ít dữ liệu vượt boundary, càng dễ kiểm ownership và chẩn đoán.

### 2.3. Những điều schema không tự bảo đảm

Một schema JSON có thể giới hạn kiểu và required fields.
Nó không tự chứng minh `ticketId` thuộc account hiện tại, file handle chưa hết hạn hoặc callback chạy đúng actor.
Một generated binding có thể kiểm shape nhưng không biết revision phải tăng theo nghiệp vụ.

Vì vậy validation có hai phần:

- **Structural validation:** field đúng kiểu, range, format và tổ hợp hợp lệ.
- **Contextual validation:** request hợp lệ trong state/owner/capability hiện tại.

Structural validation thường đặt tại boundary trước khi gọi native SDK hoặc use case.
Contextual validation thuộc owner có quyền quyết định, có thể cần kiểm lại sau suspension.
Không đẩy mọi kiểm tra vào UI vì UI không phải caller duy nhất của module.

### 2.4. Viết invariant thay vì mô tả mơ hồ

Ví dụ cho `notePatch`:

```text
kind = KEEP:
  value must be absent.
kind = CLEAR:
  value must be absent.
kind = SET:
  value must be a valid string, including empty only if policy permits.
Unknown kind:
  reject update with UNSUPPORTED_PATCH_KIND.
```

Nếu serializer không giữ được “absent”, một DTO fixed-field có thể dùng field `value` nullable với quy tắc riêng, ví dụ KEEP/CLEAR yêu cầu null và SET yêu cầu non-null.
Điều quan trọng là chọn một biểu diễn cụ thể rồi áp dụng nhất quán, không trộn hai quy ước giữa producer và consumer.
Null trong SET không được ngầm hiểu là CLEAR nếu contract không nói vậy.

### 2.5. Ghi test vector cùng đặc tả

```text
V01: KEEP, no value               -> no change
V02: CLEAR, no value              -> remove note
V03: SET, value="Kiểm tra lại"    -> set exact text
V04: SET, no value                -> invalid shape
V05: KEEP, value="unexpected"     -> invalid shape
V06: unknown kind="MERGE"         -> unsupported patch kind
```

Test vector nhỏ giúp hai phía ngôn ngữ đối chiếu cùng ý nghĩa.
Không chờ tới E2E mới phát hiện Kotlin coi null là giữ nguyên còn Swift coi null là xóa.
Vector cũng là đầu vào cho migration khi schema thay đổi.

## 3. Số nguyên, số thực và decimal

### 3.1. Precision là điều kiện của kiểu định danh

JavaScript `Number` có giới hạn safe integer là `2^53 - 1`, tức `9007199254740991`.
Một giá trị ngoài miền safe integer có thể vẫn được biểu diễn nhưng không còn bảo đảm phân biệt mọi số nguyên liên tiếp.
Với ID hoặc revision, sai một đơn vị đã là sai dữ liệu.
[MDN — Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER)

Ví dụ giáo dục:

```javascript
const rounded = Number("9007199254740993");
// rounded cannot preserve this integer exactly.

const exactText = "9007199254740993";
// Keep the decimal representation until parsed by an exact integer type.
```

Không sửa lỗi bằng cách gọi `String(number)` sau khi number đã bị làm tròn.
Phải giữ representation chính xác từ lúc encode ở producer.
Nếu bridge có hỗ trợ BigInt theo version thì cũng cần contract cụ thể; không giả mọi transport/Codegen/JSON chấp nhận BigInt.

### 3.2. Decimal string cần grammar và range

Dùng chuỗi số giúp tránh precision loss nhưng không tự tạo validation.
Quy định rõ có cho dấu cộng, số 0 đầu, dấu cách, exponent, dấu thập phân hoặc giá trị âm không.
Trong ví dụ revision:

```text
Grammar: 0 or a non-zero digit followed by digits.
Allowed range: 0 .. 9223372036854775807.
No whitespace, plus sign, exponent or leading zeros except "0".
Canonical encoding: plain base-10 digits.
```

`"0007"`, `"+7"`, `"7.0"` và `"7e0"` có thể cùng được một parser rộng hiểu là 7 nhưng không thuộc grammar này.
Canonical representation hữu ích cho equality, digest và idempotency payload comparison.
Không dùng parser chấp nhận quá rộng rồi hy vọng mọi consumer canonicalize giống nhau.

### 3.3. Parse chính xác ở Kotlin

```kotlin
// Hàm thuần minh họa; không phụ thuộc API platform.
fun parseRevision(raw: String): Long? {
    if (raw.isEmpty()) return null
    if (raw == "0") return 0L
    if (raw[0] !in '1'..'9') return null
    if (raw.any { it !in '0'..'9' }) return null
    return raw.toLongOrNull()
}
```

Hàm trả null chỉ có nghĩa input revision không hợp lệ theo grammar/range đã nêu.
Khi đưa lên public API, map null thành một typed validation issue thay vì để caller nhầm với “không có phiếu”.
Không parse qua `Double` rồi chuyển về `Long`, vì precision có thể mất trước khi range check.
Nếu domain có range nhỏ hơn signed 64-bit, thêm kiểm domain sau parse.

### 3.4. Parse và giữ text ở TypeScript

```typescript
function isCanonicalRevision(raw: unknown): raw is string {
  if (typeof raw !== 'string') return false;
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) return false;
  if (raw.length < 19) return true;
  if (raw.length > 19) return false;
  return raw <= '9223372036854775807';
}
```

So sánh lexicographic ở đây chỉ được dùng sau khi đã kiểm toàn chữ số và cùng độ dài ở nhánh 19 chữ số.
Nó không phải quy tắc so sánh số tổng quát cho mọi chuỗi.
Nếu runtime hỗ trợ BigInt và transport đã quy định, có thể parse để tính toán; nếu chỉ cần gửi và so identity, giữ canonical string thường đủ.
Type guard không biến dữ liệu server thành đã được phân quyền hoặc revision thành còn mới.

### 3.5. Overflow khi tính toán vẫn cần kiểm

Một revision parse được ở max không thể cộng 1 trong signed 64-bit mà không có policy.
Không dựa mặc định overflow của ngôn ngữ để quyết định nghiệp vụ.
Cần giới hạn domain hoặc phép cộng có kiểm, rồi trả lỗi rõ khi vượt miền.

| Tình huống | Chính sách có thể định nghĩa |
|---|---|
| Revision ở max | Không nhận mutation, yêu cầu quy trình migrate/rotate theo hệ thống |
| Byte count vượt range | Reject input hoặc chọn representation lớn hơn |
| Duration nhân đổi đơn vị tràn | Kiểm trước phép nhân, không wrap |
| Unsigned native value vượt signed range | Giữ string/bytes hoặc trả range error |
| Truncate sang 32 bit | Cấm silent narrowing ở boundary |

Một test max chỉ kiểm parse chưa đủ; thêm test operation dùng giá trị đó.
`Long.MAX_VALUE + 1` có thể tạo kết quả khác giữa các cơ chế kiểm overflow, nên contract phải độc lập hành vi mặc định.
Không âm thầm clamp revision về max vì nó làm mất khả năng phát hiện thay đổi.

### 3.6. Số thực phải định nghĩa finite và độ chính xác cần giữ

Phép đo nhiệt độ hay tọa độ có thể dùng floating point nếu sai số được domain chấp nhận.
Tuy vậy, input phải phân biệt giá trị hữu hạn, NaN, positive/negative infinity và sentinel.
NaN không nên đi vào logic sắp xếp hoặc equality mà caller tưởng là số đo bình thường.

JSON chuẩn không có literal NaN/Infinity.
Một codec binary có thể truyền được chúng nhưng không có nghĩa domain chấp nhận.
Định nghĩa policy trước khi encode: reject, map sang trạng thái unavailable hoặc dùng representation riêng có tag, tùy meaning.
Không đổi NaN thành 0 vì 0 có thể là số đo thật.
[RFC 8259 — JSON numbers](https://www.rfc-editor.org/rfc/rfc8259)

### 3.7. Decimal exact cần scale và rounding

Với số tiền hoặc lượng đo phải chính xác theo đơn vị thập phân, chọn integer minor units hoặc decimal representation có scale.
Cả hai đều cần đơn vị, range và rounding policy.
Chuỗi `"12.30"` có thể khác `"12.3"` nếu scale mang ý nghĩa đo lường, hoặc tương đương nếu canonical policy loại trailing zero.

Ví dụ giả định:

```text
Quantity:
  unscaled = "1230"
  scale = 2
  unit = "kg"
Meaning:
  12.30 kg
Rules:
  scale allowed: 0..3 for this domain
  rounding: performed only by a named conversion operation
  representation never inferred from device locale
```

Không dùng dấu phẩy/thập phân theo locale trong boundary payload.
UI có thể hiển thị `12,30 kg` ở tiếng Việt nhưng wire contract vẫn dùng format canonical đã định.
Không tự làm tròn ở mỗi lần qua bridge; làm tròn nhiều lần có thể thay kết quả cuối.

### 3.8. Equality của số cần ý nghĩa nghiệp vụ

`0.1 + 0.2` trong binary floating point không phải cách chứng minh decimal exact.
Với phép đo, equality có thể dùng tolerance theo đơn vị và thiết bị.
Với revision, equality phải exact.
Với tiền, equality dựa representation canonical và currency/scale theo contract.

Không đặt một epsilon chung cho mọi field số.
Một epsilon hợp lý cho nhiệt độ không hợp lý cho latitude hoặc giá trị tài chính.
Boundary nên giữ dữ kiện đủ để domain chọn phép so sánh đúng, không làm tròn để “hai phía nhìn giống nhau”.

## 4. Null, missing, default và empty

### 4.1. Optional không phải một state machine đầy đủ

`T?` hoặc `Optional<T>` thường diễn tả có/không có giá trị.
Nếu cần phân biệt chưa tải, không tìm thấy, không có quyền và lỗi, dùng một outcome/state riêng.
Không để caller suy state từ việc một field nullable bằng null.

| Trường hợp | Meaning cần giữ | Biểu diễn nên cân nhắc |
|---|---|---|
| Phiếu chưa có ảnh | Absence hợp lệ | `photo = null` trong snapshot |
| Phiếu chưa tải | Trạng thái UI/execution | `Loading` ngoài DTO phiếu |
| Không có quyền đọc ảnh | Kết quả truy cập | `AccessDenied` |
| Backend trả thiếu required field | Protocol violation | Decode failure |
| PATCH không sửa ghi chú | Không gửi thay đổi | `Keep` hoặc field absent theo schema |
| PATCH xóa ghi chú | Thay đổi có chủ đích | `Clear` hoặc explicit null theo schema |

Một boolean `hasValue` đi với `value?` có thể tạo trạng thái mâu thuẫn nếu không có invariant.
Tagged union hoặc constructor/factory giới hạn tổ hợp giúp giảm rủi ro.
Nếu transport buộc dùng record phẳng, validate ngay khi decode.

### 4.2. Default có thể làm mất thông tin

Giả sử producer cũ không gửi `isApproved`; consumer mới mặc định false.
Điều đó chỉ đúng nếu “producer không biết approval” thực sự có nghĩa “chưa approved”.
Nếu unknown phải chặn hành động, default false có thể che việc thiếu thông tin hoặc tạo UX sai.

Default không chỉ là tiện ích constructor.
Nó là một quy tắc compatibility và phải được review như business behavior.
Khi đổi serializer, kiểm cấu hình encode default values, explicit nulls và unknown keys để không âm thầm đổi semantics.
Một dữ liệu decode thành object hợp lệ cú pháp vẫn có thể thiếu dữ kiện bắt buộc cho operation.

### 4.3. `undefined` không đi qua mọi codec như `null`

JavaScript object có property với `undefined` khác property không tồn tại trong một số thao tác.
Khi JSON serialization, nhiều trường undefined bị bỏ; trong array, hành vi có thể khác.
Không lấy hành vi serializer mặc định làm đặc tả PATCH.

```typescript
// Domain-owned representation, not a promise of Codegen support.
type NotePatch =
  | { kind: 'keep' }
  | { kind: 'clear' }
  | { kind: 'set'; value: string };
```

Trước khi truyền qua native spec, map union này thành schema mà toolchain thật hỗ trợ.
Codegen TypeScript có tập kiểu riêng; một type hợp lệ trong TypeScript không tự được mọi generator chấp nhận.
Giữ mapping tại một adapter thay vì để từng component tự xây dictionary tùy ý.

### 4.4. Collection rỗng khác collection thiếu

Snapshot có `attachments: []` có thể khẳng định đã biết phiếu không có attachment.
`attachments: null` có thể nghĩa không được trả về ở projection hiện tại nếu contract chọn vậy.
Field absent có thể nghĩa producer cũ chưa hỗ trợ.
Nếu app không cần phân biệt, có thể normalize, nhưng phải ghi quyết định đó.

Không normalize trước khi biết meaning.
Một API paging trả array rỗng cùng `nextCursor` không null có thể hợp lệ hoặc là protocol issue theo contract.
Không kết thúc paging chỉ vì array rỗng nếu contract định nghĩa cursor mới là dấu hiệu còn dữ liệu.
Tổ hợp field cần được kiểm cùng nhau.

### 4.5. Test absence theo cả chiều gửi và nhận

Bộ test tối thiểu cho field optional nên có:

1. Field bị thiếu.
2. Field có explicit null.
3. Field có empty string/empty collection.
4. Field có giá trị hợp lệ.
5. Field sai kiểu.
6. Field đúng kiểu nhưng không hợp domain.
7. Round-trip qua producer/consumer cũ và mới.

Không chỉ test JSON bằng mắt.
Có serializer bỏ null mặc định và decoder dùng default, khiến round-trip mất distinction dù cả hai bước không throw.
So expected semantics sau decode, không chỉ so object có được tạo hay không.

## 5. Chuỗi, Unicode, thời gian và collections

### 5.1. Độ dài chuỗi phải nói đơn vị

Một emoji có thể dùng nhiều code point; một ký tự người dùng nhìn thấy có thể gồm base character và combining marks.
UTF-8 byte count, UTF-16 code unit count và grapheme cluster count có thể khác nhau.
Nếu Android giới hạn 100 code units còn Swift giới hạn 100 ký tự nhìn thấy, cùng input có thể bị chấp nhận khác nhau.

Với giới hạn transport, thường cần byte budget sau encoding.
Với UX, thường cần quy tắc liên quan ký tự người dùng cảm nhận.
Với identifier, có thể chọn grammar ASCII hẹp nếu nghiệp vụ phù hợp.
Không cắt một chuỗi UTF-8 ở byte bất kỳ rồi kỳ vọng luôn tạo text hợp lệ.

### 5.2. Normalization và equality cần có chủ đích

Hai chuỗi Unicode có thể trông giống nhau nhưng dùng chuỗi code point khác nhau.
Nếu cần canonical equality, chọn normalization policy ở một boundary được xác định.
Không tự normalize dữ liệu chữ ký, mật khẩu hoặc payload có yêu cầu byte-exact nếu contract không cho phép.

Với ghi chú, giữ nguyên text người dùng có thể là lựa chọn đúng.
Với ID, grammar canonical giúp tránh ambiguity.
Với tìm kiếm, normalization/case folding có thể là một projection khác, không làm thay bản gốc.
Đừng dùng lowercasing theo locale thiết bị làm canonical ID của hệ thống.

### 5.3. Null byte và encoding ở C boundary

Chuỗi có U+0000 có thể đi qua object string nhưng bị C API dùng null-terminated string nhìn như kết thúc sớm.
Nếu API cần text tùy ý, pointer cộng length thường rõ hơn một `char*` không length.
Encoding phải được ghi, ví dụ UTF-8, và decoder cần policy khi byte sequence không hợp lệ.

Không truyền pointer vào buffer tạm rồi giữ nó sau khi hàm trả về.
Không dùng số ký tự như byte length nếu UTF-8 có multibyte.
Nếu contract cấm null byte trong identifier, validate trước khi gọi native thay vì để C library xử lý âm thầm.

### 5.4. Instant, local date và duration là các loại khác nhau

```text
Instant:
  Một thời điểm trên timeline, ví dụ UTC epoch milliseconds.

Local date:
  Ngày lịch, ví dụ 2030-06-21, không tự có múi giờ.

Local appointment:
  Thành phần ngày/giờ + zone ID + policy khi gap/fold.

Duration:
  Độ dài thời gian với đơn vị, không phải timestamp.
```

Một ngày hạn nộp không nên bị chuyển thành nửa đêm UTC rồi hiển thị lùi ngày ở múi giờ khác nếu meaning ban đầu là ngày lịch.
Một timeout không nên so với wall clock có thể bị người dùng chỉnh khi cần đo elapsed time.
Boundary giữ đúng loại thời gian giúp tránh các lỗi chỉ xuất hiện khi locale/timezone đổi.

### 5.5. Đơn vị nằm trong tên hoặc schema

`timestamp: 1700000000` chưa cho biết seconds hay milliseconds.
`duration: 500` chưa cho biết ms, seconds hay ticks.
Chọn tên như `createdAtEpochMillis`, `timeoutMillis` hoặc một record có unit rõ; tránh cùng field đổi đơn vị theo platform.

Nếu dùng số thực seconds, precision ở timestamp xa có thể khác yêu cầu milliseconds exact.
Nếu đổi đơn vị bằng phép nhân, kiểm overflow.
Nếu dùng ISO string, quy định offset, fractional precision và parser acceptance, không chỉ ghi “ISO format”.
Localized display string không phải representation canonical.

### 5.6. Collection là snapshot hay view sống?

Kotlin `List` read-only chỉ hạn chế API mutation qua reference đó, không bảo đảm nguồn underlying không bị đổi.
Swift array có value semantics trong ngôn ngữ nhưng một bridge object có thể giữ reference tới mutable native data.
Một DTO immutable nông vẫn có thể chứa phần tử mutable.

Quy định một trong các cách:

- Snapshot độc lập tại thời điểm trả về.
- Immutable shared object với lifetime rõ.
- Live view cần synchronization/owner riêng.
- Stream snapshot mới khi nguồn thay đổi.

Với UI đa nền tảng, snapshot immutable thường dễ hiểu và test hơn live collection.
Nếu chọn live view để giảm copy, phải nêu access rules và invalidation; không để consumer tưởng đã nhận dữ liệu ổn định.

### 5.7. Ordering và map keys

Map/dictionary không nên được dùng để biểu diễn thứ tự nghiệp vụ nếu contract không cam kết.
Nếu cần danh sách đo theo thời gian, trả array có ordering key và tie-breaker rõ.
Nếu cần map, giới hạn key type có thể biểu diễn được qua codec; heterogeneous key dễ tạo khác biệt giữa ngôn ngữ.

Một JSON object có key trùng có thể bị parser xử lý khác nhau.
Producer nên phát key duy nhất; consumer cần policy reject hoặc xử lý rõ cho dữ liệu không đáng tin.
Không dùng thứ tự serialize của dictionary như cơ sở ký/digest nếu chưa có canonicalization được đặc tả.
[RFC 8259 — Objects and interoperability](https://www.rfc-editor.org/rfc/rfc8259)

### 5.8. Tập dữ liệu lớn cần giới hạn và pagination

Type `List<Ticket>` không giới hạn số phần tử hay kích thước từng field.
Một bridge có thể nhận payload quá lớn gây copy/memory pressure dù schema đúng.
Định nghĩa maximum count, maximum byte budget và cách trả một phần nếu use case cần.

Không lẫn partial result với failure.
Nếu API cho pagination, `items`, `nextCursor` và snapshot/revision semantics phải rõ để tránh lặp/mất phần tử khi nguồn đổi.
Không expose native cursor đang gắn connection nếu consumer không sở hữu lifetime connection đó.
Boundary ổn định nên trả value hoặc opaque cursor có thời hạn theo contract.
## 6. Enum, union, generic và object identity

### 6.1. Enum nội bộ đóng, protocol có thể mở

Một enum trong cùng compilation unit thường được caller xem là tập hữu hạn đã biết.
Một status từ backend, plugin binary hoặc dữ liệu cũ có thể có giá trị mà consumer hiện tại chưa biết.
Cần chọn closed protocol hay extensible protocol theo field, không theo sở thích cú pháp.

| Field | Unknown policy có thể phù hợp |
|---|---|
| Màu nhãn không quan trọng | Giữ raw code, hiển thị nhãn chung |
| Trạng thái đồng bộ mới | Hiển thị unknown/pending, không coi đã xác nhận |
| Hành động xóa dữ liệu | Reject nếu consumer không hiểu |
| Mã đơn vị phép đo | Không tự đổi thành đơn vị mặc định |
| Loại bản ghi cần migration | Dừng xử lý phần bị ảnh hưởng, giữ dữ liệu gốc |

Unknown không tự là lỗi nghiêm trọng, cũng không tự là success.
Policy phải giữ invariant của operation.
Với field dùng để quyết định side effect, cách xử lý thường thận trọng hơn field chỉ dùng trình bày.

### 6.2. Không dùng ordinal làm wire code

Ordinal phụ thuộc thứ tự khai báo và dễ đổi khi thêm enum case.
Nếu dùng số làm protocol code, gán explicit numeric code ổn định hoặc dùng string code đã quản lý.
Đổi tên symbol nội bộ không nhất thiết phải đổi wire code.

```kotlin
enum class TicketStatus(val wireCode: String) {
    DRAFT("draft"),
    PENDING("pending"),
    CONFIRMED("confirmed")
}
```

Với schema mở, parser cần một model giữ unknown raw code thay vì `valueOf()` trực tiếp.
Nếu code raw được log, giới hạn độ dài và lọc nội dung; đừng cho một field unknown tùy ý trở thành đường đưa dữ liệu lớn vào telemetry.
Không thêm case `UNKNOWN` rồi bỏ mất raw value nếu nó cần cho tương thích hoặc chẩn đoán.

### 6.3. Tagged union giữ trạng thái hợp lệ

Một record `{success, value?, error?}` cho phép các tổ hợp như success=true nhưng error cũng có hoặc success=false mà không có thông tin lỗi.
Union tách kết quả theo tag làm invariant rõ hơn.
Nếu transport cần record phẳng, decoder phải kiểm tổ hợp ngay trước khi tạo domain result.

```typescript
type UpdateOutcome =
  | { kind: 'updated'; revision: string }
  | { kind: 'conflict'; currentRevision: string }
  | { kind: 'invalid'; issues: ReadonlyArray<FieldIssue> }
  | { kind: 'denied' };

type FieldIssue = {
  field: 'note' | 'measurement';
  code: string;
};
```

Đây là model TypeScript do app sở hữu, không khẳng định mọi native codegen hỗ trợ trực tiếp union đó.
Schema bridge có thể dùng `kind` cộng các field nullable rồi map vào union này sau validation.
Điểm cần giữ là `updated` không thể thiếu revision và không đồng thời là conflict.

### 6.4. Generic đẹp trong nội bộ có thể khó dùng ở foreign API

Một `Result<Page<Map<Key, Value>>>` có thể phù hợp abstraction nội bộ nhưng tạo export phức tạp hoặc mất type information ở bridge.
Cân nhắc concrete DTO cho các use case công khai quan trọng.
Không xóa hết generic trong code nội bộ chỉ vì một boundary không hỗ trợ.

Với Kotlin/Native qua Objective-C interop, phải inspect mapping và generated interface; Kotlin construct không tự thành Swift construct tương đương.
Tài liệu mapping nêu enum class, suspend, primitive boxing và các giới hạn như inline classes trong cơ chế export đó.
[Khả năng tương tác Kotlin với Swift/Objective-C](https://kotlinlang.org/docs/native-objc-interop.html)

Một facade nhỏ giúp giới hạn phần phải chuyển đổi.
Nếu thay export mechanism, chạy consumer compile và semantic vectors lại thay vì suy rằng API mới có cùng naming, nullability và async semantics.

### 6.5. Object identity không nên là business identity

Hai object khác địa chỉ có thể đại diện cùng phiếu/revision.
Một object được bridge qua runtime có thể có wrapper mới; so reference identity không bảo đảm so đúng thực thể nghiệp vụ.
Dùng ID và version theo contract cho equality/caching.

Không truyền native pointer dưới dạng số JavaScript để caller tự giữ.
Pointer không phải ID bền, có thể hết lifetime, tái sử dụng hoặc không biểu diễn chính xác trong number.
Nếu cần giữ resource, dùng opaque handle registry có owner, generation và invalidation rõ.

### 6.6. Mutable object xuyên boundary làm khó reasoning

Nếu Swift nhận object Kotlin rồi giữ trong UI trong khi Kotlin mutate nó, observation và synchronization phải có cơ chế cụ thể.
Không giả `val` ở field ngoài làm mọi object bên trong immutable.
Đặt boundary ở snapshot giúp consumer đọc một trạng thái nhất quán.

Nếu cần command để thay đổi, gửi command riêng thay vì expose setter mọi property.
Command có thể kiểm expected revision và trả outcome.
Một API nhiều setter nhỏ dễ tạo trạng thái nửa cập nhật và nhiều crossing, nhất là khi caller khác ngôn ngữ không hiểu transaction semantics.

### 6.7. Handle registry là protocol có state

Một handle `file:H7` có thể đại diện file hoặc resource native.
Registry phải kiểm resource còn sống, thuộc owner nào và caller được phép thao tác gì.
ID nên opaque; không để caller dựng path bằng ghép chuỗi handle.

```text
create -> LIVE(owner, generation, resource)
read   -> validate LIVE and owner, then perform operation
close  -> LIVE -> CLOSED, idempotent by contract
read after close -> HANDLE_CLOSED
owner teardown -> invalidate or transfer per explicit policy
unknown handle -> HANDLE_NOT_FOUND
```

Nếu close được phép đồng thời read, cần policy rõ: read đang chạy được hoàn tất, bị hủy hay giữ lease.
Một boolean closed không tự bảo vệ race với giải phóng native memory.
Registry state và resource lifetime phải cùng được quản lý trong một synchronization scheme.

## 7. Thiết kế lỗi như một phần của contract

### 7.1. Không phải mọi kết quả không thành công đều là exception

User hủy chọn ảnh, expected revision bị cũ hoặc field không hợp lệ là những outcome mà app phải chủ động xử lý.
Exception phù hợp cho một số lỗi thực thi hoặc cơ chế API có contract throwing rõ.
Cách biểu diễn có thể khác giữa ngôn ngữ, nhưng meaning phải giữ.

| Nhóm | Ví dụ | Meaning cho caller |
|---|---|---|
| Business rejection | Conflict, invalid input | Sửa dữ liệu hoặc quyết định mới |
| Environment failure | Không đủ storage, SDK unavailable | Thay điều kiện hoặc thử lại có giới hạn |
| Protocol violation | Payload sai schema, hai kết quả mâu thuẫn | Không dùng dữ liệu như hợp lệ |
| Cancellation | Owner không còn chờ/đã yêu cầu dừng | Kết thúc theo cancellation policy |
| Outcome unknown | Side effect có thể đã xảy ra | Reconcile identity, không đoán rollback |
| Programmer defect | Invariant nội bộ bị phá | Chẩn đoán và sửa lỗi, không giả success |
| Fatal process failure | Native crash, memory corruption | Có thể không truyền thành error bình thường |

Một catch-all trả `false` làm mất các lựa chọn đó.
Một error class quá chi tiết theo SDK lại buộc caller hiểu infrastructure.
Thiết kế taxonomy theo những quyết định khác nhau mà consumer cần thực hiện.

### 7.2. Error envelope giữ code và ngữ cảnh an toàn

```json
{
  "kind": "failed",
  "error": {
    "category": "protocol",
    "code": "INVALID_REVISION_REPRESENTATION",
    "operationStage": "decode_response",
    "requestId": "REQ-41",
    "diagnosticRef": "DIAG-7"
  }
}
```

Envelope là ví dụ giáo dục.
Nó không cần chứa raw exception, stack trace, token hoặc body server.
`diagnosticRef` trỏ tới dữ liệu kỹ thuật được bảo vệ theo quy trình, không là một credential mở quyền xem lỗi.
`requestId` giúp nối sự kiện, không chứng minh authorization.

### 7.3. Code ổn định, message dùng cho con người

Caller không nên parse `localizedDescription`, exception message hoặc chuỗi được vendor trả để quyết định retry.
Message có thể đổi theo locale, version và cách bọc exception.
Dùng code machine-readable và map presentation ở app.

Một error code cũng cần version policy.
Không tái sử dụng code cũ cho meaning mới chỉ vì tên nghe gần giống.
Nếu code được deprecate, giữ mapping trong thời gian consumer còn hỗ trợ.
Nếu không biết code mới, có fallback an toàn nhưng không đổi nó thành một code thành công.

### 7.4. Retryability là policy theo operation

Một field `retryable=true` có thể hữu ích như gợi ý, nhưng không đủ để tự động retry mọi nơi.
Cần biết operation có side effect, đã gửi tới đâu, có idempotency và ngân sách retry gì.
Một lỗi transient của load snapshot khác timeout sau submit mutation.

```text
Can retry automatically when:
  error class is eligible
  AND operation identity/payload policy permits
  AND owner/session still valid
  AND retry budget remains
  AND delay/rate-limit constraints are honored
```

Nếu native adapter chỉ biết SDK timeout nhưng không biết remote commit, nó nên giữ stage/unknown outcome thay vì nói chắc “chưa xảy ra”.
Không gộp timeout vào validation error hoặc cancel để tiện UI.
Mất distinction làm app có thể tạo operation mới sai lúc.

### 7.5. Expected error data phải có invariant

Conflict cần current revision hoặc một cách reload rõ.
Validation issues cần field/code có giới hạn và không chứa toàn bộ dữ liệu cá nhân người dùng nhập.
Permission error có thể cần user action phù hợp, nhưng không ép tất cả OS permission state thành cùng một enum nếu meaning khác.

Nếu thiếu field cần thiết cho error, đó có thể là protocol violation của error envelope.
Đừng để lỗi decode error lại bị map thành business error ngẫu nhiên.
Một parser lỗi cần giữ tầng: không đọc được response hợp lệ khác với response hợp lệ nói operation bị từ chối.

### 7.6. Không map fatal runtime failures thành trạng thái bình thường

Một C++ access violation hoặc native memory corruption không nhất thiết được catch như exception ngôn ngữ quản lý.
Một Objective-C exception không phải cơ chế lỗi dự kiến giống Swift `Error`.
Một exception Kotlin vượt foreign boundary ngoài contract có thể làm process kết thúc.

Boundary nên ngăn những exception expected vượt qua bằng cách map có chủ đích.
Điều đó không có nghĩa catch mọi `Throwable` hoặc crash signal rồi tiếp tục như app còn lành lặn.
Chỉ chuyển những failure được API/runtime cho phép xử lý an toàn; giữ diagnostics và sửa invariant thay vì “hồi sinh” state hỏng.

### 7.7. Cause chain và privacy

App cần root cause để sửa lỗi, nhưng public contract không cần mang nguyên object exception xuyên runtime.
Giữ cause ở lớp diagnostics, map code ở boundary và nối bằng diagnostic reference.
Lọc dữ liệu trước khi gửi telemetry, không chỉ che khi hiển thị.

Các trường dễ lộ gồm full URL có query signature, file path có tên người, SQL statement chứa giá trị, raw HTTP body và token trong nested error.
Một logger generic `error.toString()` có thể lộ những trường đó dù DTO ngoài đã sạch.
Kiểm cả success và failure path vì crash report thường tự ghi context rộng.

## 8. Lỗi đi qua Kotlin/Swift, Dart và JavaScript

### 8.1. Kotlin/Native qua Objective-C export

Trong cơ chế Objective-C interop truyền thống, `@Throws` tham gia quy tắc ánh xạ exception thành NSError/Swift throws theo khai báo được hỗ trợ.
Suspend có quy tắc export riêng qua completion/async và cancellation.
Không suy mọi exception Kotlin tự biến thành Swift Error có thể catch an toàn.
[Quy tắc interop Kotlin/Native](https://kotlinlang.org/docs/native-objc-interop.html)

Thiết kế một expected domain result thường giúp giảm dependency vào exception hierarchy xuyên boundary.
Nếu chọn throwing API, ghi các loại exception được công bố, inspect generated interface và compile consumer thực.
Đừng dùng `@Throws(Exception::class)` như cách tránh suy nghĩ về taxonomy.

### 8.2. Một facade kết quả cụ thể

```kotlin
// DTO dành cho facade, cần validation invariant ở factory/decoder.
enum class UpdateCode {
    UPDATED,
    CONFLICT,
    INVALID,
    DENIED
}

data class UpdateReply(
    val code: UpdateCode,
    val revisionText: String?,
    val issues: List<FieldIssue>
)

data class FieldIssue(
    val field: String,
    val code: String
)
```

Record này dễ minh họa export hơn một generic result sâu, nhưng có thể tạo tổ hợp sai.
Ví dụ UPDATED cần revision hợp lệ và issues rỗng; INVALID cần issues theo policy; DENIED không được mang dữ liệu phiếu nhạy cảm.
Dùng constructor/factory giới hạn visibility hoặc decoder kiểm invariant trước khi map sang model consumer.
Không coi `data class` tự bảo vệ domain semantics.

### 8.3. Swift map sang enum của consumer

```swift
// Pseudocode mapping; imported names lấy từ interface thật.
enum TicketUpdateOutcome {
    case updated(revision: String)
    case conflict(currentRevision: String)
    case invalid(issues: [TicketFieldIssue])
    case denied
}

enum InteropProtocolError: Error {
    case malformedOutcome(code: String)
    case unsupportedOutcome(code: String)
}
```

Swift mapper trả enum chỉ sau khi các field thỏa invariant.
Nếu generated enum/class khác shape dự đoán, sửa mapper theo API thật; không nhét những casts không an toàn vào từng View.
Unknown outcome phải có policy riêng cho schema mở; enum Swift nội bộ có thể có `.unknown(rawCode)` nếu use case cho phép.
Không dùng `.denied` để che một lỗi decode vì hai trạng thái dẫn tới hành động khác nhau.

### 8.4. Dart `PlatformException` là envelope vận chuyển lỗi

Platform channel có cơ chế trả error envelope; Dart có thể nhận `PlatformException`.
Code/details cần được module định nghĩa và validation theo schema, không parse message để đoán user cancel.
Nếu native trả cancellation qua result union thay vì error, giữ thống nhất trên Android/iOS.

```dart
sealed class TicketFailure {
  const TicketFailure();
}

final class TicketProtocolFailure extends TicketFailure {
  const TicketProtocolFailure(this.code);
  final String code;
}

final class TicketUnavailable extends TicketFailure {
  const TicketUnavailable(this.reason);
  final String reason;
}
```

Các kiểu này thuộc app Dart; mapping từ `PlatformException` phải kiểm code/details có đúng type không.
Nếu native module thiếu, phân biệt integration unavailable với một business denial.
Không bắt mọi exception Dart rồi đổi thành “không có phiếu”.

### 8.5. Promise rejection không thay tagged business outcome

JavaScript Promise chỉ có fulfilled/rejected; business outcome bên trong fulfilled có thể vẫn là conflict hoặc validation rejection theo contract app chọn.
Native module có thể reject cho lỗi execution/protocol, còn expected domain outcomes là tagged data.
Cách chọn cần nhất quán và được typed wrapper diễn giải.

```typescript
async function updateTicket(input: UpdateInput): Promise<UpdateOutcome> {
  const raw: unknown = await nativeAdapter.update(encodeInput(input));
  return decodeUpdateOutcome(raw);
}
```

`decodeUpdateOutcome` phải làm runtime validation.
Một type assertion `raw as UpdateOutcome` chỉ đổi cách compiler nhìn dữ liệu; nó không kiểm native đã trả đúng shape.
Khi rejection không có schema đúng, map thành protocol/integration failure với safe diagnostics thay vì cố đọc `error.code` không kiểm.

### 8.6. Chọn một chính sách cancellation công khai

Có thể biểu diễn user cancellation như outcome, còn task cancellation bằng exception/cancellation của runtime.
Điều đó hợp lý khi hai meaning khác nhau: người dùng hủy modal là kết quả của tương tác; owner task bị hủy là điều khiển lifetime.
Cũng có API chọn một kiểu cancelled chung, nhưng phải nêu semantics.

| Sự kiện | Ví dụ contract |
|---|---|
| User bấm Cancel trong picker | `PickOutcome.CancelledByUser` |
| View task bị hủy | Propagate task cancellation và cleanup |
| App session kết thúc | `Interrupted(SessionEnded)` hoặc cancel scope |
| Timeout budget hết | `TimedOut` kèm stage/unknown side effect |
| SDK tự ngắt vì resource mất | `Unavailable`/execution failure phù hợp |

Đừng map cả năm thành cùng message “Có lỗi, thử lại”.
Consumer cần biết có nên retry, giữ dữ liệu, bỏ UI update hay hỏi người dùng.
Một outcome công khai chỉ hữu ích nếu producer cả hai platform dùng cùng meaning.

## 9. Mô hình trạng thái cho một thao tác bất đồng bộ

### 9.1. Async là hợp đồng về thời gian, không chỉ kiểu trả về

`Future`, `Promise`, `suspend` hay `async` nói caller có thể chờ bất đồng bộ.
Chúng không tự nói operation bắt đầu khi nào, có thể callback đồng bộ không, hủy có propagate không hoặc ai giữ native handle.
Đặc biệt, SDK callback có thể gọi callback ngay trong `start()` nếu có kết quả cache.

Một wrapper đúng phải xử lý cả synchronous completion và asynchronous completion.
Nếu nó gán `pending` sau khi gọi SDK, callback đồng bộ có thể chạy trước state được cài.
Nếu nó giữ lock trong lúc gọi SDK, callback reentrant có thể deadlock.
Thiết kế state trước khi viết cú pháp continuation.

### 9.2. State machine tối thiểu

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Starting: register consumer state
    Starting --> Running: handle installed
    Starting --> Succeeded: synchronous result wins
    Starting --> Failed: start throws or callback fails
    Starting --> Cancelled: cancel wins before handle install
    Running --> Succeeded: result wins
    Running --> Failed: execution failure wins
    Running --> Cancelled: cancellation wins
    Succeeded --> Released: delivery and cleanup
    Failed --> Released: delivery and cleanup
    Cancelled --> Released: cancellation cleanup
```

Một terminal state là Succeeded/Failed/Cancelled theo contract này.
`Released` mô tả lifecycle tài nguyên nội bộ, không phải một business outcome mới.
Có thể cleanup hoàn tất sau delivery; nếu vậy phải có owner cho cleanup còn chạy và không truy cập consumer đã kết thúc.
Một state machine khác có thể phù hợp, nhưng invariants phải tương đương về ownership và completion.

### 9.3. Exactly-once delivery khác exactly-once effect

Boundary có thể bảo đảm mỗi request local chỉ delivery một terminal result.
Điều đó không bảo đảm server hoặc SDK side effect chỉ xảy ra một lần khi retry.
Effect semantics phụ thuộc operation identity, transactional/idempotency contract và recovery của hệ thống thực hiện.

```text
Local delivery invariant:
  terminalDeliveryCount(requestId) <= 1.

Resource invariant:
  every acquired resource is transferred or released.

Business effect invariant:
  enforced by domain/backend protocol, not by continuation alone.
```

Không dùng single-completion guard làm bằng chứng mutation remote là exactly-once.
Ngược lại, backend idempotency không bảo vệ Swift continuation bị resume hai lần.
Hai lớp cần các phép kiểm riêng.

### 9.4. Liveness: tối đa một lần chưa đủ

Một wrapper dùng atomic flag có thể ngăn double completion nhưng vẫn không bao giờ hoàn tất nếu SDK im lặng.
Safety nói điều xấu không xảy ra; liveness nói điều cần xảy ra cuối cùng có đường đạt tới.
Contract async cần cả hai trong phạm vi nó cam kết.

Nếu SDK không bảo đảm callback, wrapper có thể cần timeout, explicit cancel hoặc owner teardown để kết thúc chờ.
Timeout không chứng minh side effect chưa xảy ra.
Nếu operation dài hạn không thể hoàn tất trong một request, có thể trả operation ID và quan sát trạng thái bền thay vì giữ continuation vô hạn.

### 9.5. Linearization point của race

Khi success và cancel cùng tới, cần một điểm quyết định duy nhất xem transition nào thắng.
Điểm đó có thể là compare-and-set, một critical section hoặc message được xử lý bởi một actor/serial executor.
Không để từng callback tự kiểm một boolean rồi sửa sau ở hai bước tách rời.

```text
Incorrect:
  if (!finished) {
    finished = true
    deliver(result)
  }

Required concept:
  atomically claim terminal transition
  then perform delivery outside critical section
```

Một boolean `volatile` chỉ có visibility theo mô hình cụ thể, không tự biến check-then-set thành atomic.
Một actor serialize state nhưng nếu transition chia qua `await`, reentrancy có thể cho state thay giữa chừng.
Giữ transition ngắn và không suspend ở giữa quyết định invariant.

### 9.6. Không gọi code ngoại lai trong lock

Callback consumer có thể reenter module, gọi cancel, bắt đầu request khác hoặc dispose owner.
SDK cancel cũng có thể gọi callback đồng bộ.
Nếu gọi những hàm đó trong lock không hỗ trợ reentrancy hoặc giữ state chưa nhất quán, deadlock và corruption dễ xuất hiện.

Một pattern reasoning:

1. Trong critical section: kiểm state, chuyển state, lấy actions cần làm.
2. Rời critical section.
3. Gọi SDK cancel, unregister, resume/deliver hoặc cleanup.
4. Nếu action thất bại, xử lý theo policy không đảo terminal result tùy tiện.

Actions có thể cần thread/actor riêng.
Không tạo action closure giữ consumer lâu hơn cần thiết; sau khi lấy ra để delivery, gỡ reference khỏi state owner nếu contract cho phép.
Đây là nguyên tắc thiết kế, không thay review API threading của SDK cụ thể.
## 10. Race khó: hủy trước khi native handle được đăng ký

### 10.1. Wrapper ngây thơ bị mất cancellation

```text
handle = null
start callback operation
cancel handler runs -> handle is null, does nothing
SDK returns handle H1
wrapper stores H1
operation continues without any later cancellation
```

Race này có thể xuất hiện dù cancel handler và callback đều đúng riêng lẻ.
Vấn đề là trạng thái “cancel đã yêu cầu nhưng handle chưa có” không được lưu.
Một optional handle không đủ biểu diễn lifecycle đăng ký.
Cần một cancellation latch hoặc state có thể ghi nhớ yêu cầu trước khi handle được cài.

### 10.2. Bốn trạng thái đăng ký có ích

```text
EMPTY:
  chưa có handle, chưa yêu cầu cancel
INSTALLED(H):
  handle đã được cài
CANCELLED_BEFORE_INSTALL:
  cancel đã thắng; handle đến sau phải bị cancel ngay
CLOSED:
  lifecycle đăng ký đã kết thúc theo contract
```

Các trạng thái có thể gộp với operation state machine lớn hơn.
Chúng được tách ở đây để làm rõ một vấn đề: install và cancel phải đồng bộ với nhau.
Nếu cancel thấy EMPTY, nó không được quên yêu cầu.
Nếu install thấy CANCELLED_BEFORE_INSTALL, nó phải trả action cancel H thay vì giữ H như đang chạy.

### 10.3. Cancellation latch minh họa bằng Kotlin

```kotlin
// Minh họa riêng cho Kotlin/JVM vì dùng synchronized.
// Không phải drop-in implementation cho Kotlin/Native.
interface NativeCancelHandle {
    fun cancel()
}

class CancellationLatch {
    private val lock = Any()
    private var cancelRequested = false
    private var installed: NativeCancelHandle? = null

    fun install(handle: NativeCancelHandle) {
        val cancelNow = synchronized(lock) {
            check(installed == null) { "handle already installed" }
            if (cancelRequested) {
                true
            } else {
                installed = handle
                false
            }
        }
        if (cancelNow) handle.cancel()
    }

    fun cancel() {
        val toCancel = synchronized(lock) {
            if (cancelRequested) return@synchronized null
            cancelRequested = true
            installed.also { installed = null }
        }
        toCancel?.cancel()
    }
}
```

Latch lưu cancel trước install và gọi native cancel ngoài lock.
Nó chỉ minh họa race đăng ký; production cần thêm lifecycle close, thread yêu cầu của SDK, xử lý exception cancel và invariant một handle đúng operation.
Nếu `install` được gọi hai lần sau cancel, ví dụ này không dùng một cờ “đã install” riêng để bắt cả hai lần; implementation hoàn chỉnh phải cấm hoặc xử lý rõ.
Không lấy snippet rút gọn làm chứng minh state machine đầy đủ.

### 10.4. Synchronous completion trước khi start trả handle

Một SDK có thể callback success rồi mới trả handle.
Lúc install, operation đã terminal; handle không nên được giữ như một operation active.
Tùy SDK, handle sau completion có thể cần dispose, không cần gì hoặc cancel có thể sai semantics.
Contract phải biết cách release post-completion handle.

```text
T0: state = STARTING
T1: SDK start(callback)
T2: callback success fires synchronously
T3: state -> SUCCEEDED, result delivered once
T4: SDK start returns H1
T5: install observes terminal -> release/ignore H1 by SDK contract
```

Không mặc định `cancel()` luôn là `dispose()`.
Một số handle hủy công việc, một số chỉ unsubscribe, một số đóng resource; gọi sai sau success có thể làm mất output hoặc gây lỗi.
Tách `cancelWork` và `releaseRegistration` nếu SDK phân biệt.

### 10.5. Start ném lỗi sau callback

SDK lỗi có thể callback success rồi ném exception trong `start` do lỗi implementation hoặc cleanup.
Wrapper cần giữ single-terminal invariant: không delivery failure lần hai.
Nhưng cũng không bỏ diagnostics của exception sau terminal.

Một policy có thể là giữ terminal đã thắng, ghi late execution defect với request ID và cleanup những resource còn lại.
Nếu state có thể đã hỏng nghiêm trọng, xử lý theo runtime/process policy phù hợp; không giả mọi exception đều có thể tiếp tục an toàn.
Test trường hợp này với fake giúp xác minh wrapper không double-resume, nhưng không tạo lời hứa rằng SDK thực luôn phục hồi được.

### 10.6. Cancel handler có thể chạy đồng thời callback

Cancellation callback của runtime có thể được gọi khi SDK callback đang chạy trên thread khác.
Register/unregister hoặc cancel của SDK phải phù hợp thread-safety contract.
Nếu SDK yêu cầu main thread, cancellation action phải được dispatch đúng chỗ với owner còn sống.

Kotlin `suspendCancellableCoroutine` dành cho callback một lần và tài liệu nhấn mạnh register/unregister của external API phải thread-safe vì cancellation có thể xảy ra đồng thời callback.
API này cũng có prompt cancellation guarantee; việc gọi resume không có nghĩa caller chắc chắn nhận success nếu job bị hủy trước khi tiếp tục thực thi.
[API suspendCancellableCoroutine](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/suspend-cancellable-coroutine.html)

Vì vậy resource trả về cần có phương án release nếu result được tạo nhưng không tới caller do cancellation.
Đừng chỉ bảo vệ completion count mà bỏ ownership của value bị rơi trong race.
Một value chứa handle/file khác một số nguyên vô hại về cleanup.

### 10.7. Timeout tham gia cùng cuộc đua

Timeout, cancel và SDK result có thể cùng đến.
Chúng phải tranh một terminal transition chung, không có ba cờ độc lập được kiểm rời rạc.
Khi timeout thắng, operation có thể vẫn cần cancel best-effort và late-result cleanup.

Nếu SDK success thắng trước timeout nhưng delivery còn đang chờ UI queue, policy cần rõ caller có nhận result không khi owner đã hủy.
Runtime có thể có guarantee riêng như prompt cancellation; wrapper phải tương thích thay vì tự hứa stronger guarantee.
Tách **native completed**, **terminal claimed** và **consumer resumed** giúp phân tích chính xác điểm gián đoạn.

## 11. Callback một lần thành coroutine, async và Promise

### 11.1. Kotlin: cancellation là control flow cần bảo toàn

Một adapter gọi suspend API trong `try/catch` phải phân biệt `CancellationException` với error cần map.
Nếu catch rộng rồi đổi cancellation thành `Offline`, worker có thể retry khi scope đã kết thúc.
Không dùng `runBlocking` trên UI thread để làm API foreign trông synchronous.

```kotlin
suspend fun loadTicket(id: String): LoadOutcome {
    return try {
        repository.load(id)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (failure: TicketTransportException) {
        LoadOutcome.Unavailable(failure.safeCode)
    }
}
```

Đây là skeleton với types do dự án định nghĩa.
Không catch mọi lỗi lập trình thành Unavailable nếu không có policy.
Nếu repository có side effect bền, cancellation của caller không được tự xóa operation; state durable có owner khác theo contract nghiệp vụ.

### 11.2. Kotlin resource handoff cần xét prompt cancellation

Giả sử callback trả một native resource sau khi đã mở.
Coroutine có thể bị hủy sau resume nhưng trước khi caller dùng resource.
Nếu wrapper chuyển ownership ngay khi gọi resume mà không có cancellation cleanup, resource có thể bị mất owner.

Một implementation cần dùng API continuation/cancellation phù hợp version để đóng value khi resume bị bỏ hoặc dùng protocol transfer/ack rõ.
Không đưa một snippet `continuation.resume(resource)` đơn giản làm mẫu production cho resource-sensitive API.
Tài liệu API của coroutines mô tả những cơ chế xử lý resource khi cancellation xảy ra ở thời điểm handoff; phải chọn overload và semantics đúng version.
[Quản lý callback và cancellation trong coroutines](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/suspend-cancellable-coroutine.html)

Nếu value là file handle opaque do registry sở hữu, registry có thể giữ ownership cho tới khi consumer claim hoặc hết hạn.
Cách đó giảm rủi ro resource raw bị rơi nhưng tạo thêm state và cleanup policy cần kiểm.
Không có giải pháp miễn phí; chọn theo loại resource và yêu cầu lifetime.

### 11.3. Swift checked continuation kiểm misuse, không tự thiết kế protocol

`withCheckedThrowingContinuation` giúp chuyển callback thành async trong Swift.
Developer vẫn phải bảo đảm continuation được resume đúng một lần và có đường kết thúc.
Nếu cancellation xảy ra, task cancellation handler cần được nối với state owner/native handle theo contract.
[Apple — withCheckedThrowingContinuation](https://developer.apple.com/documentation/swift/withcheckedthrowingcontinuation(isolation:function:_:))

Không dùng `if continuation != nil` từ nhiều queue như một atomic guard.
Không dùng checked continuation rồi bỏ qua cảnh báo misuse vì “SDK đôi khi callback hai lần”.
SDK có thể lỗi; wrapper phải bảo vệ consumer và ghi diagnostics phù hợp.

### 11.4. Swift: cancellation handler và đăng ký operation

Shape khái niệm:

```swift
// Pseudocode: OperationBox là state machine thread-safe do app thiết kế.
func makeSummary(input: SummaryInput) async throws -> SummaryFile {
    let box = OperationBox<SummaryFile>()
    return try await withTaskCancellationHandler {
        try await withCheckedThrowingContinuation { continuation in
            box.installContinuation(continuation)
            box.startNative(input: input)
        }
    } onCancel: {
        box.requestCancellation()
    }
}
```

`OperationBox` không phải type có sẵn của Swift.
Nó phải xử lý cancel trước installContinuation, callback synchronous, handle tới sau cancel, terminal arbitration và cleanup.
`onCancel` có thể chạy trong ngữ cảnh không trùng actor của mutable UI state; cần synchronization/isolation phù hợp thay vì truy cập trực tiếp field MainActor không được phép.
Không đánh `@unchecked Sendable` để im compiler nếu chưa chứng minh các quy tắc đó.

### 11.5. Actor reentrancy cần được xem như một race có kiểm soát

Actor bảo vệ truy cập state theo isolation, nhưng method có thể nhường tại `await`.
Sau await, state có thể khác lúc trước.
Một transition kiểm request còn active rồi await rồi delivery cần kiểm lại hoặc đổi thiết kế để compare-and-apply không bị chia.

```text
Actor method:
  check request R active
  await external work
  another message cancels R and starts R2
  resume old method
  MUST NOT publish R as if R2 were still R
```

Không đặt mọi công việc trong MainActor để “an toàn” nếu nó gồm parsing/CPU nặng.
Isolate mutable state ở owner phù hợp, marshal UI delivery về MainActor và giữ operation identity qua suspension.
Actor là công cụ synchronization, không thay state machine hoặc business authorization.

### 11.6. Promise không có cancellation tích hợp theo mọi API

JavaScript Promise không có một cơ chế hủy native operation chung chỉ bằng bỏ reference.
`AbortController` là giao thức được nhiều API dùng, nhưng native module phải chủ động hỗ trợ hoặc adapter phải nối signal tới cancel method.
Không giả `Promise.race` với timeout đã cancel công việc thua cuộc.

```typescript
// Shape app-owned; adapter must implement real cancellation semantics.
interface NativeSummaryAdapter {
  start(input: SummaryRequest): {
    requestId: string;
    result: Promise<SummaryOutcome>;
    cancel(): void;
  };
}
```

Nếu cancel chỉ ngừng delivery ở JS mà native vẫn làm việc, contract phải ghi vậy và có cleanup owner.
Nếu result đã tạo file, bỏ Promise không xóa file tự động.
Có thể dùng opaque request ID để `cancel(requestId)` qua module; ID cần validation và lifecycle, không phải một string vô nghĩa.

### 11.7. Dart Future và cancellation token

Dart `Future` mô tả một kết quả eventual, không tự là native cancellation handle.
Nếu app cần hủy, API wrapper có thể trả một operation object gồm future và cancel theo contract.
Một timeout của Future không tự biết cách hủy camera, file copy hoặc vendor SDK.

```dart
abstract interface class SummaryOperation {
  Future<SummaryOutcome> get result;
  Future<void> cancel();
}
```

`cancel()` phải idempotent theo policy và phân biệt cancel acknowledgement với native work đã dừng thật nếu SDK chỉ best-effort.
Khi runtime/isolate kết thúc, native owner còn sống hay bị detach cần được thiết kế rõ.
Không giữ callback tới messenger đã bị teardown rồi hy vọng Future còn nhận được kết quả.

### 11.8. Không biến operation dài hạn thành continuation vô hạn

Một summary local ngắn có thể phù hợp request/response.
Một upload hoặc job sống qua process death thường cần durable operation state và API query/observe.
Continuation chỉ tồn tại trong memory không thể đại diện trạng thái bền sau app restart.

```text
startDurableOperation(command) -> operationId
queryOperation(operationId) -> snapshot
observeOperation(operationId) -> stream while consumer lives
cancelOperation(operationId) -> cancellation intent/result under business policy
```

Đó là contract shape, không hướng dẫn lại scheduler hay storage.
Điểm quan trọng là async handle local và logical operation bền có owner khác nhau.
Khi UI observer bị hủy, durable operation có thể tiếp tục nếu policy nói vậy.

## 12. Stream qua boundary: dữ liệu, thứ tự và giới hạn

### 12.1. Stream không chỉ là callback được gọi nhiều lần

Một stream cần xác định lúc subscribe có nhận snapshot hiện tại không, thứ tự ra sao, error có terminal không và lúc unsubscribe ai tháo native listener.
Nếu producer có thể emit trước khi subscribe trả token, race đăng ký handle giống operation một lần vẫn tồn tại.
Nếu event có resource, drop policy cũng phải cleanup resource bị bỏ.

| Thành phần contract | Câu hỏi |
|---|---|
| Start | Subscribe có kích hoạt native work hay chỉ quan sát work có sẵn? |
| Initial state | Có replay giá trị hiện tại? Có thể chưa có giá trị không? |
| Ordering | Theo producer, per-operation hay không bảo đảm? |
| Identity | Subscription ID, operation ID và sequence nào được gửi? |
| Buffer | Giới hạn theo count/bytes? Drop/block/fail khi đầy? |
| Terminal | Completed/failed/cancelled có nhận đúng một lần không? |
| Teardown | Unsubscribe ngừng delivery, ngừng work hay cả hai? |

Không chọn `AsyncStream`, `Flow` hay EventEmitter trước rồi để mặc định thư viện quyết định mọi semantics.
Định nghĩa yêu cầu lossless/latest-state/best-effort trước, sau đó chọn abstraction phù hợp.

### 12.2. State stream khác event log

Progress hiện tại thường có thể coalesce: 10%, 11%, 12% có thể chỉ cần UI nhận 12%.
Một event “attachment đã commit” hoặc “quyền bị thu hồi” có thể không được bỏ nếu nó làm thay đổi state machine.
Một event log audit cần thứ tự và khả năng replay khác UI state stream.

Không dùng một StateFlow hoặc latest-only buffer để thay mọi loại stream.
Không dùng một unbounded queue cho progress để bảo đảm “không mất gì” rồi làm app tăng RAM.
Tên `observe` chưa nói đủ; docs phải nêu meaning của từng event và policy khi consumer chậm.

### 12.3. Sequence number cần scope

```json
{
  "operationId": "OP-72",
  "subscriptionId": "SUB-3",
  "sequence": "18",
  "kind": "progress",
  "completedBytes": "5242880",
  "totalBytes": "8388608"
}
```

Sequence trên là ví dụ.
Phải nói nó tăng theo operation hay subscription, có reset sau process restart không và có gap hợp lệ do conflation không.
Nếu sequence chỉ tồn tại trong một native session, không dùng nó làm revision dữ liệu bền.
Với sequence lớn đi qua JS, áp cùng precision policy như revision.

### 12.4. Terminal event không được bị progress ghi đè

Một buffer latest-only có thể giữ terminal rồi bị callback progress trễ ghi đè nếu không kiểm state.
Khi terminal đã thắng, producer không được phát progress như operation đang chạy.
Consumer cũng nên nhận diện sequence/session để không hiển thị trạng thái lùi.

```text
Progress(90) -> Completed(fileHandle)
Late Progress(95) -> rejected as stale for this terminal operation
```

Nếu SDK có thể tiếp tục progress sau cancel, adapter phải filter theo operation state.
Không dựa UI tự bỏ event để thay cleanup native producer.
Terminal transition là một invariant ở owner, không chỉ quy tắc render.

### 12.5. Buffer bounded phải nói điều gì xảy ra khi đầy

| Policy | Hợp với | Rủi ro cần kiểm |
|---|---|---|
| Drop oldest | Latest progress/state | Không làm mất terminal hoặc resource cần cleanup |
| Drop newest | Giữ backlog cũ theo use case | UI có thể nhận state quá trễ |
| Suspend/block producer | Producer có backpressure và thread cho phép | Không block UI/native callback quan trọng |
| Fail stream | Không được mất event nhưng không thể tiếp tục | Cần recovery/replay và error rõ |
| Persist/replay | Event quan trọng cần bền | Chi phí storage, ordering và authorization |

Không mọi native callback API cho phép suspend producer.
Nếu callback đến từ realtime/audio thread hoặc OS delegate có thời hạn, cần enqueue nhẹ vào boundary có budget thay vì block.
Policy phải phù hợp thread contract thực, không chỉ API stream ở ngôn ngữ đích.

### 12.6. Buffer count chưa đủ nếu payload có kích thước biến thiên

100 event nhỏ khác 100 event chứa ảnh.
Giới hạn có thể cần cả số phần tử và byte budget, hoặc cấm binary lớn trong event.
Nếu event chỉ mang file handle, registry vẫn cần quota/lifetime cho file phía dưới.

Không giảm copy bằng cách trả borrowed buffer rồi để consumer giữ lâu hơn callback.
Nếu giữ borrowed data, phải copy trong lifetime được phép hoặc có cơ chế pin/lease rõ.
Zero-copy là một lựa chọn ownership phức tạp cần evidence, không phải mặc định tốt hơn cho mọi bridge.

### 12.7. Teardown cần chặn event cũ đúng phiên

Unsubscribe có thể đua với callback đã queued.
Quy định liệu callback đang chạy được hoàn tất hay mọi delivery sau acknowledgement phải bị chặn.
Nếu chỉ best-effort, consumer phải giữ subscription generation để bỏ event cũ, đồng thời producer tháo resource đúng cách.

```text
SUB-3 unsubscribed
SUB-4 subscribed to the same operation
queued event for SUB-3 arrives
must not be delivered as an event belonging to SUB-4
```

Không dùng một global listener mutable mà callback cũ đọc “listener hiện tại”.
Nó có thể gửi event phiên cũ vào consumer mới.
Capture subscription identity bất biến và kiểm state registry trước delivery.

### 12.8. Kết thúc stream khác kết thúc công việc

Màn hình ngừng observe không nhất thiết cancel upload bền.
Operation hoàn tất không nhất thiết mọi observer đã nhận terminal nếu runtime bị dừng.
Một stream state có replay snapshot khi subscribe lại có thể giúp consumer biết outcome mới nhất.

Contract nên tách `unsubscribe` khỏi `cancelOperation` nếu hai hành động có meaning khác nhau.
Đừng dùng `onTermination` của stream để xóa business operation một cách vô điều kiện.
Nếu stream duy nhất sở hữu sensor session, unsubscribe có thể dừng sensor; nếu chỉ là observer của outbox, nó thường chỉ dừng observation.
## 13. Áp dụng theo cơ chế interop thực tế

### 13.1. Kotlin/Swift: kiểm interface được sinh

Trong Objective-C framework interop, Swift nhìn API được export, không phải nguyên Kotlin source.
Type boxing, naming, nullability, enum và generic có thể khác cách tác giả Kotlin hình dung.
Một API `suspend` có thể xuất theo completion-handler/async convention được toolchain hỗ trợ, nhưng cancellation propagation phải được kiểm theo bridge cụ thể.

Tạo một consumer Swift nhỏ để gọi model, đọc optional, xử lý outcome và kích hoạt cancellation.
Lưu interface/header như review artifact nếu hữu ích, nhưng không biến generated private internals thành contract.
Khi đổi compiler/export mechanism, chạy consumer đó và các semantic vectors lại.
Không chỉ nhìn Kotlin compile PASS.

### 13.2. Map snapshot thành value của consumer

```swift
// Model Swift-owned cho presentation/domain consumer.
struct TicketSnapshotValue: Sendable, Equatable {
    let ticketID: String
    let revision: String
    let note: String?
    let status: TicketStatusValue
}

enum TicketStatusValue: Sendable, Equatable {
    case draft
    case pending
    case confirmed
    case unknown(String)
}
```

Mapper từ generated Kotlin object phải validate revision text và chọn unknown policy.
Nếu source object có mutable nested list, mapper tạo snapshot phù hợp thay vì chỉ sao reference rồi gọi nó immutable.
`Sendable` ở value Swift không tự làm object Kotlin bên dưới thread-safe; không giữ object không được chứng minh an toàn trong value gửi qua actor.
Cách tốt thường là map sang các field value thực sự cần dùng.

### 13.3. Không expose coroutine scope cho caller foreign tùy ý

Một scope là owner của task và failure propagation, không chỉ một utility chạy async.
Cho Swift hoặc JS trực tiếp giữ scope nội bộ có thể làm caller cancel toàn bộ shared graph hoặc tạo task không theo policy.
Expose operation/subscription handle giới hạn thay vì toàn bộ runtime primitive.

Nếu app cần inject scope từ composition root, giữ trách nhiệm đó ở lớp tích hợp có owner rõ.
UI không nên tự tạo scope global cho mỗi lần gọi vì muốn tránh cancellation.
Contract facade nói operation thuộc screen, session hay app; implementation phải theo đúng lifetime đó.

### 13.4. Flutter StandardMessageCodec không phải JSON text

Standard platform channel codec truyền các giá trị được hỗ trợ như bool, số, string, byte buffers, list và map, với mapping platform cụ thể.
Dart int ở các miền khác nhau có thể được nhận như Int hoặc Long ở Kotlin; Swift dùng các wrapper Foundation/typed data theo bảng mapping.
Nếu native ép thẳng `as Int` cho một field có thể là Long, integration có thể lỗi ở những giá trị lớn.
[Flutter — Platform channels and supported data types](https://docs.flutter.dev/platform-integration/platform-channels)

Đừng dùng giả định của JSON để mô tả mọi codec.
Đồng thời đừng vì codec hỗ trợ số 64 bit ở một platform mà bỏ policy end-to-end nếu dữ liệu còn đi qua JS hoặc JSON ở bước khác.
Tập giá trị được bảo toàn bằng giao của mọi đoạn trong đường đi, không bằng khả năng mạnh nhất của một đoạn.

### 13.5. Dart decoder nên kiểm kiểu và semantics

```dart
// Ví dụ decoder rút gọn cho field revision dạng string.
String requireRevision(Object? value) {
  if (value is! String) {
    throw const FormatException('revision must be a string');
  }
  final syntax = RegExp(r'^(0|[1-9][0-9]*)$');
  if (!syntax.hasMatch(value)) {
    throw const FormatException('invalid revision syntax');
  }
  if (value.length > 19 ||
      (value.length == 19 &&
       value.compareTo('9223372036854775807') > 0)) {
    throw const FormatException('revision out of range');
  }
  return value;
}
```

Decoder không nhận `7` number thay cho `"7"` nếu schema đã chọn string.
Tự coercion quá rộng có thể che producer sai version hoặc field dùng nhầm đơn vị.
Ở wrapper app, chuyển FormatException thành protocol failure an toàn, không đưa raw payload vào message.
Nếu dùng Pigeon typed binding, vẫn cần kiểm semantic range và cross-field invariants mà schema type không diễn đạt.

### 13.6. Pigeon giảm mismatch, không tạo hành vi native

Generated binding giúp đồng bộ shape và tên method khi dùng đúng schema và version generator.
Nó không tự triển khai error policy, native cancel, file ownership hoặc terminal arbitration.
Generated files cũ và native binary mới có thể tạo mismatch nếu pipeline không quản lý chúng cùng nhau.

Giữ source schema, generator version và quy trình regenerate có thể kiểm trong CI.
Chạy compile consumer và bridge integration cho Android/iOS.
Nếu API schema đổi, xem cả semantics của optional/default và error envelope, không chỉ diff code generated.
Một response typed vẫn có thể chứa revision không canonical hoặc `completedBytes > totalBytes`.

### 13.7. React Native Codegen có tập kiểu được hỗ trợ riêng

Turbo Native Module thường bắt đầu từ typed spec TypeScript/Flow, qua Codegen tạo interface native rồi viết implementation Android/iOS.
TypeScript language đầy đủ rộng hơn tập kiểu mà một version generator chấp nhận.
Dùng appendix/type mapping của đúng RN version và inspect output thật.
[React Native — Native Modules introduction](https://reactnative.dev/docs/turbo-native-modules-introduction)

Không viết union phức tạp trong spec rồi khẳng định Codegen sẽ nhận chỉ vì `tsc` nhận.
Có thể giữ union giàu kiểu ở app wrapper và dùng record concrete tại native boundary.
Runtime decoder vẫn cần cho dữ liệu ngoài kiểm soát hoặc schema có khả năng lệch version.
Native implementation không được tin input chỉ vì JS caller được type-check lúc build.

### 13.8. Native runtime bị hủy cần detach delivery

React Native reload/runtime teardown hoặc Flutter engine detach có thể kết thúc nơi nhận callback.
Native task có thể còn chạy theo owner khác.
Adapter cần ngừng gọi vào runtime đã chết và giải phóng bridge references.

Nếu operation phải tiếp tục bền, nó ghi trạng thái ở owner bền và consumer mới query/subscribe lại.
Nếu operation chỉ thuộc runtime, teardown phải cancel/cleanup theo contract.
Đừng giữ một callback function hoặc messenger static để “chờ runtime quay lại”; callback đó không tự trở thành callback của runtime mới.
Generation và owner registry cần phân biệt hai phiên.

### 13.9. C ABI: lỗi phải là dữ liệu và ownership phải tường minh

Khi gọi thư viện C/C++ qua FFI/JNI hoặc wrapper native, không cho exception C++ đi qua C ABI mà consumer không hiểu.
C API thường trả status code và output parameter, với hàm release rõ.
Header phải ghi buffer encoding, length, allocator và thread/callback rules.

```c
/* API giáo dục, không phải thư viện đã triển khai. */
typedef struct ticket_summary_handle ticket_summary_handle;

typedef enum {
    TICKET_OK = 0,
    TICKET_INVALID_INPUT = 1,
    TICKET_UNAVAILABLE = 2,
    TICKET_INTERNAL_ERROR = 3
} ticket_status;

ticket_status ticket_make_summary(
    const unsigned char* input_utf8,
    size_t input_length,
    ticket_summary_handle** out_handle
);

void ticket_summary_release(ticket_summary_handle* handle);
```

Contract cần nói output handle là null khi failure, ai cấp phát, release có chấp nhận null không và caller có được gọi từ nhiều thread không.
Một status OK mà out_handle null là protocol violation, không phải success rỗng nếu contract cấm.
Wrapper C++ cần bắt các exception được xử lý và chuyển status; không giả có thể tiếp tục sau memory corruption.

### 13.10. Borrowed và owned buffer cần được ghi tại hàm

Một `const uint8_t*` có thể chỉ đọc trong thời gian gọi, có thể sống tới callback hoặc tới khi release handle.
`const` chỉ nói không sửa qua pointer đó, không nói lifetime.
Nếu native giữ input sau khi API return, cần copy hoặc một cơ chế ownership transfer/pin đã định.

Không dùng allocator A để free memory do allocator B cấp nếu API không cho phép.
Không trả pointer tới stack/local buffer.
Nếu consumer cần copy data, cung cấp length và cách đọc an toàn; nếu cần stream, thiết kế pull/chunk protocol có backpressure thay vì một pointer khổng lồ.
Những quy tắc đó vẫn quan trọng khi FFI bindings được sinh tự động.

## 14. Thread, actor và reentrancy

### 14.1. Async không tự đồng nghĩa background

Một async function có thể làm CPU work trên caller executor trước khi tới suspension đầu tiên.
Một method channel có thể dispatch handler theo task queue cấu hình, nhưng native UI API vẫn có yêu cầu main thread.
Một callback có thể đến từ arbitrary vendor queue.

Ghi riêng ba việc:

1. Context nơi caller gọi vào boundary.
2. Context native work được bắt đầu/thực hiện.
3. Context terminal/event được delivery tới consumer.

Đừng dùng một câu “thread-safe” để thay cả ba.
Thread-safe có thể nghĩa gọi đồng thời không làm hỏng state; nó không bảo đảm UI delivery ở main actor hoặc ordering giữa nhiều callback.
Một API serialized nhưng callback reentrant vẫn cần consumer được chuẩn bị.

### 14.2. Quy định reentrancy tại API

Một callback có thể được gọi ngay trước `start()` trả về.
Consumer có thể gọi `cancel()` từ trong callback.
Dispose có thể gọi unregister, unregister lại kích hoạt terminal callback.
Nếu không phân tích, code có thể deadlock hoặc truy cập state đã xóa.

| Tình huống | Thiết kế cần bảo vệ |
|---|---|
| Callback trong start | State/continuation cài trước external call |
| Cancel trong callback | Terminal state đã claim, cancel idempotent |
| Unregister gọi callback | Không giữ lock, late callback không delivery lần hai |
| Delivery gọi start mới | Pending slot cũ không bị dùng cho request mới |
| Cleanup gọi code app | Không truy cập consumer reference đã release |

Một state machine tốt giữ nội bộ nhất quán trước khi gọi ra ngoài.
Không giữ lock chỉ để “không ai thay đổi” trong khi thực hiện SDK call có thể callback ngược.
Nếu SDK cần serial queue, gửi actions vào queue đó sau khi state transition đã ghi nhận.

### 14.3. UI delivery và compare-and-apply

Sau khi map result trên background, app thường dispatch về UI.
Trong khoảng chờ UI queue, user có thể mở phiếu khác hoặc đổi account.
Kiểm generation trước dispatch chưa đủ nếu state lại đổi trước lúc closure chạy.

```text
Background maps R1 for ticket A, generation 4.
Checks generation 4 is current.
Enqueues UI closure.
User switches to generation 5.
UI closure runs.
Required: compare request/owner again at state application point.
```

Có thể tránh race bằng state owner có API compare-and-apply nguyên tử trong isolation domain của UI.
Không cần giữ lock qua render; chỉ kiểm identity và cập nhật state trong cùng serialized owner.
Server authorization vẫn độc lập; generation local chỉ bảo vệ hiển thị/caching đúng phiên.

### 14.4. Race không chỉ là nhiều thread

Ngay một main actor cũng có thể interleave qua await.
Ngay một JS event loop cũng có thể nhận Promise cũ sau khi state đã đổi.
Ngay một Dart isolate cũng có thể xử lý timeout rồi nhận event native trễ.
Không cần data race ở mức bộ nhớ để có stale-result bug.

Phân biệt memory safety/thread race với logical race/order race.
Actor và single-thread execution giúp một lớp, nhưng operation ID, generation và state transition vẫn cần.
Test scheduler điều khiển thứ tự giúp bắt những lỗi này mà không đòi chạy hàng nghìn vòng ngẫu nhiên.

### 14.5. Không dùng delay để suy ordering guarantee

Nếu API không cam kết order, việc test 10 lần nhận đúng order không làm nó có guarantee.
Nếu cần order theo operation, thêm sequence hoặc serialize tại adapter.
Nếu event đến từ nhiều nguồn, quy định merge policy và tie-breaker.

Delay 100 ms trong test thường chỉ làm race hiếm hơn.
Dùng barrier, latch, manual callback và virtual scheduler để tạo chính xác các interleaving cần kiểm.
Device/integration test vẫn cần cho SDK thread behavior, nhưng deterministic unit tests giúp kiểm state machine đầy đủ hơn.

## 15. Contract evolution và validation qua nhiều phiên bản

### 15.1. Additive chưa chắc an toàn

Thêm optional field có thể ít phá parser hơn xóa field, nhưng default và meaning vẫn có thể đổi behavior.
Thêm enum case có thể làm caller cũ đi nhánh không mong muốn.
Thêm error code có thể làm retry policy cũ xử lý quá rộng.

Một compatibility matrix nên ghi ít nhất:

| Producer | Consumer | Kỳ vọng |
|---|---|---|
| N | N | Contract hiện tại |
| N-1 | N | Dữ liệu/caller cũ theo cửa sổ hỗ trợ |
| N | N-1 | Nếu có triển khai lệch version cần hỗ trợ |
| Persisted N-1 | Consumer N | Migration hoặc decode compatibility |
| Unknown future value | Consumer N | Fallback/reject theo field policy |

Không phải mọi app cần mọi cặp.
App cùng binary có thể không cần runtime producer cũ, nhưng vẫn cần persisted data cũ.
Một OTA layer hoặc plugin host phát hành riêng có thể cần cặp lệch version rộng hơn, với điều kiện distribution thực cho phép.

### 15.2. Version number không thay capability negotiation

Một `schemaVersion=3` chỉ hữu ích nếu có bảng version được hỗ trợ và meaning rõ.
Nếu feature optional, capability flag có thể nói operation nào có implementation.
Không dùng flag để hứa một native method tồn tại trong binary cũ.

Handshake nên nhỏ và không chứa secret:

```json
{
  "contractVersion": 3,
  "capabilities": ["ticket_snapshot", "note_patch", "summary_cancel"],
  "maxInlinePayloadBytes": 65536
}
```

Đây là contract giả định.
Capability đã quảng cáo phải có test phù hợp, không được luôn trả true mặc định.
Nếu handshake không tương thích, fail riêng feature hoặc yêu cầu update theo product policy, tránh crash toàn app nếu có thể.

### 15.3. Decoder strict ở đâu, tolerant ở đâu?

Strict decoding giúp bắt input sai, nhưng reject mọi unknown field có thể làm additive evolution khó.
Tolerant decoding giúp tương thích, nhưng bỏ qua field quyết định bảo mật hoặc side effect có thể sai.
Chọn policy theo field và envelope, không dùng “be liberal” như một quy tắc không điều kiện.

Ví dụ app có thể bỏ unknown metadata display field, nhưng reject unknown command kind.
Có thể giữ unknown status raw để hiển thị chưa hiểu, nhưng không thực thi một hành động mới.
Có thể cho optional field absent với default đã xác nhận, nhưng required receipt ID absent là protocol violation.
Viết những lựa chọn này trong schema/test vectors.

### 15.4. Error code evolution cần consumer policy

Nếu thêm `STORAGE_TEMPORARILY_LOCKED`, caller cũ biết retry mọi `STORAGE_*` bằng prefix có thể tạo retry sai.
Đừng dùng prefix như taxonomy có tính bảo đảm nếu contract không định nghĩa.
Có thể cung cấp category ổn định cùng code cụ thể, nhưng category cũng cần semantics rõ.

Unknown error nên giữ diagnostic reference và một fallback presentation an toàn.
Automatic retry chỉ xảy ra nếu policy đủ thông tin, không vì error không được biết nên “thử lại xem sao”.
Không đổi raw code thành text địa phương trong producer rồi buộc consumer reverse-map.

### 15.5. Golden vectors không đóng băng mọi byte không cần thiết

Golden test có thể so serialized bytes khi protocol yêu cầu canonical encoding.
Nếu chỉ yêu cầu semantic equality và serializer cho phép thứ tự field khác, so byte có thể fail vô ích.
Chọn oracle phù hợp.

```text
Exact-byte oracle:
  encoding/signature/canonical payload requires identical bytes.

Semantic oracle:
  decoded value, units, absence, ordering and outcomes must match.

Temporal oracle:
  terminal count, ordering, cancellation and cleanup must match.
```

Không dùng snapshot test khổng lồ để thay những assertions invariant quan trọng.
Một golden file mới được accept tự động có thể hợp thức hóa regression nếu reviewer không hiểu thay đổi.
Giữ vectors nhỏ, có tên theo meaning và expected rõ.

## 16. Một ví dụ hoàn chỉnh ở mức contract

### 16.1. Tạo tệp tóm tắt phiếu

Operation `makeSummary` nhận snapshot và tạo một file tóm tắt local.
Nó có thể mất vài giây, phát progress và trả handle tới file app quản lý.
User có thể rời màn hoặc cancel; task có thể timeout; native callback có thể trễ.

Giới hạn giả định:

- Input inline tối đa 64 KiB UTF-8 trong ví dụ, không phải ngưỡng platform chung.
- Mỗi request có ID riêng, chỉ một terminal outcome.
- Progress latest-state có thể coalesce; terminal không được bỏ.
- Native cancellation là best-effort, không hứa ngừng ngay lập tức.
- Handle đầu ra thuộc registry cho tới khi consumer claim hoặc expiry theo policy.
- Cancel trước terminal làm consumer nhận cancelled; file tạo muộn được cleanup.

Giới hạn được chọn để có bài tập cụ thể.
Sản phẩm thực phải xác định budget và lifecycle theo workload, SDK và yêu cầu người dùng.
Không áp ngưỡng 64 KiB như giới hạn của Flutter, RN hoặc KMP.

### 16.2. Request envelope

```json
{
  "contractVersion": 3,
  "requestId": "REQ-S72",
  "ownerGeneration": "12",
  "ticket": {
    "ticketId": "TK-0042",
    "revision": "9007199254740993",
    "note": "Kiểm tra van trước khi chạy",
    "measurement": {
      "unscaled": "1230",
      "scale": 2,
      "unit": "kPa"
    }
  },
  "timeoutMillis": 10000
}
```

`ticketId` giữ số 0 đầu; revision vượt JS safe integer được giữ bằng string; measurement có scale/unit; timeout có đơn vị.
Generation là snapshot owner local, không mang token.
Decoder kiểm size sau encoding thực, grammar và cross-field invariants trước khi native work bắt đầu.

### 16.3. Result envelope

```json
{
  "requestId": "REQ-S72",
  "kind": "completed",
  "summary": {
    "handle": "summary:H91",
    "byteCount": "148320",
    "mediaType": "application/pdf",
    "sourceTicketId": "TK-0042",
    "sourceRevision": "9007199254740993"
  }
}
```

Source identity giúp app đối chiếu tệp được tạo từ snapshot nào.
Nếu phiếu đổi trong lúc tạo, UI có thể hiển thị tệp của revision cũ có nhãn rõ hoặc tạo lại theo policy; không tự gán sourceRevision mới cho file cũ.
Handle registry kiểm owner/lifetime, không cho caller ghép path từ text.
Byte count là metadata cần xác minh theo operation thực nếu nó quan trọng cho integrity.

### 16.4. Failure và cancellation

```text
INVALID_INPUT:
  không bắt đầu native work; trả field issues có giới hạn.
BUSY:
  không nhận request mới theo single-flight policy.
TIMED_OUT:
  terminal timeout theo local wait budget;
  native cancellation best-effort và late-result cleanup.
CANCELLED:
  owner đã yêu cầu hủy trước terminal winner;
  không coi output trễ là completed cho consumer mới.
EXECUTION_FAILED:
  mã lỗi ổn định, diagnostic reference; không raw file content.
```

Vì đây là tạo file local, recovery khác upload remote.
Nếu file đã được claim trước cancellation, cancel operation không nhất thiết xóa file consumer đang sở hữu.
Contract cần điểm chuyển ownership rõ để không có hai bên cùng cho mình quyền xóa.
Không dùng cùng policy cho file chưa claim và attachment đã commit vào phiếu.

### 16.5. Timeline success không gián đoạn

```text
1. Wrapper validates request and installs consumer state.
2. Native start returns Hnative; registration owner installs it.
3. Progress 10, 40, 80 is emitted with sequence.
4. Native creates file; registry registers output handle H91.
5. Success claims terminal transition.
6. Wrapper delivers completed envelope once.
7. Consumer validates source identity and claims output handle.
8. Native registration/listeners are released.
```

Delivery success và claim file là hai bước khác nhau trong thiết kế ví dụ.
Nếu consumer biến mất giữa chúng, registry vẫn có owner/expiry để cleanup hoặc recovery theo policy.
Một API khác có thể chuyển ownership ngay tại delivery, nhưng phải xử lý resource handoff race của runtime.
Điều cần học là làm rõ điểm chuyển thay vì để file sống theo may rủi.

### 16.6. Timeline cancel trước handle

```text
1. Consumer state installed; state STARTING.
2. Task cancellation arrives; terminal CANCELLED wins.
3. Cancellation latch remembers cancel-before-install.
4. Native start returns Hnative.
5. Install observes cancelled state; native cancel is requested.
6. Native later returns a temporary file.
7. Late result is not delivered; file follows cleanup policy.
8. Repeated cancel/callback cannot create a second terminal result.
```

Oracle không chỉ là UI hết spinner.
Nó gồm completion count, handle action, file cleanup và không áp dữ liệu vào request mới.
Test cần kiểm từng invariant với fake callbacks điều khiển được, sau đó vài integration cases với SDK thật.

### 16.7. Timeline owner đổi trong lúc UI delivery queued

```text
1. REQ-S72 belongs to generation 12.
2. Native completes; wrapper maps result.
3. UI delivery is enqueued.
4. User logs out; generation becomes 13.
5. Another account logs in; generation becomes 14.
6. UI owner runs compare-and-apply for generation 12.
7. Delivery is rejected for active UI; file remains assigned to its original owner policy.
```

Không gắn file vào tài khoản mới vì đó là account hiện tại lúc callback.
Không xóa dữ liệu đã claim của owner cũ nếu retention policy yêu cầu giữ; chỉ xử lý phần output chưa được chuyển quyền theo contract.
Kiểm local owner không thay kiểm quyền khi dữ liệu được gửi backend.
## 17. Kiểm thử bằng test vector và interleaving

### 17.1. Test round-trip phải so meaning

Một phép round-trip thường là encode ở ngôn ngữ A, decode ở B, encode lại rồi decode ở A.
Nó hữu ích nhưng không đủ nếu cả hai phía cùng sai một đơn vị hoặc cùng bỏ field.
Cần expected value độc lập được ghi trước.

```text
Input semantic value:
  revision = exact integer 9007199254740993
  timeout = 1500 milliseconds
  notePatch = CLEAR

A -> B -> A must preserve:
  exact revision digits and range
  timeout meaning of 1.5 seconds
  CLEAR, not KEEP and not SET empty string
```

Nếu oracle chỉ so serialized output của cùng mapper, một bug đối xứng có thể pass.
Dùng vectors do contract định nghĩa và gọi từ cả consumer/native.
Một test cross-language compile giúp bắt signature; một test vector runtime giúp bắt semantics; không thay nhau.

### 17.2. Bộ vector số và absence

| ID | Input | Expected |
|---|---|---|
| VAL-01 | Revision `"0"` | Hợp lệ, canonical zero |
| VAL-02 | Revision `"9007199254740993"` | Giữ chính xác qua mọi lớp |
| VAL-03 | Revision signed 64-bit max | Parse hợp lệ; cộng tiếp cần policy riêng |
| VAL-04 | Max + 1 dạng decimal text | Range failure, không wrap |
| VAL-05 | `"01"`, `"+1"`, `"1e0"` | Reject theo grammar revision ví dụ |
| VAL-06 | Numeric revision thay string | Protocol shape failure |
| VAL-07 | Measurement NaN | Reject hoặc explicit unavailable theo contract |
| VAL-08 | Decimal 1230/scale2/unit kPa | Meaning 12.30 kPa |
| VAL-09 | KEEP không value | Không sửa note |
| VAL-10 | CLEAR không value | Xóa note |
| VAL-11 | SET với empty string | Theo policy empty string, không tự thành CLEAR |
| VAL-12 | SET thiếu value | Invalid patch shape |

Các expected là đặc tả, chưa phải kết quả đã chạy.
Nếu domain khác chọn grammar hoặc empty policy khác, đổi vectors có chủ đích và giữ hai phía đồng bộ.
Không làm parser chấp nhận input rộng hơn chỉ để một test cũ pass nếu contract đã đổi ngược lại.

### 17.3. Bộ vector Unicode, thời gian và collections

| ID | Tình huống | Oracle cần ghi |
|---|---|---|
| VAL-13 | Emoji nhiều code point | Text round-trip; length rule theo đơn vị đã chọn |
| VAL-14 | Combining marks | Giữ nguyên hoặc normalize theo policy, không ngầm đổi |
| VAL-15 | Text chứa U+0000 qua C API | Không truncate âm thầm; reject/length-aware theo contract |
| VAL-16 | UTF-8 invalid bytes | Decode failure hoặc replacement policy đã định |
| VAL-17 | Local date qua múi giờ khác | Không đổi ngày lịch |
| VAL-18 | Duration đổi ms sang ns | Kiểm overflow và meaning |
| VAL-19 | List rỗng và list absent | Giữ distinction nếu schema yêu cầu |
| VAL-20 | Mutable source đổi sau return | Snapshot consumer không đổi nếu đã hứa snapshot |
| VAL-21 | Unknown status display | Fallback/raw code đúng policy |
| VAL-22 | Unknown destructive command | Reject; không thực thi default action |
| VAL-23 | Dictionary ordering khác | Không làm đổi meaning nếu order không là contract |
| VAL-24 | Duplicate JSON key | Policy reject/handling rõ, không phụ thuộc parser ngẫu nhiên |

Với normalization, đặt expected rõ bằng code points hoặc fixture bytes khi cần.
Một screenshot trông giống không chứng minh payload exact.
Với local date, test nhiều timezone giúp lộ việc vô tình chuyển thành instant.

### 17.4. Bộ interleaving cho operation một lần

| ID | Thứ tự sự kiện được điều khiển | Invariant |
|---|---|---|
| TIME-01 | Start -> success -> handle return | Không giữ registration active sau terminal |
| TIME-02 | Cancel -> continuation install | Consumer kết thúc theo policy, không bị bỏ quên |
| TIME-03 | Start -> cancel -> handle install | Cancel được nhớ và áp lên handle tới sau |
| TIME-04 | Success và cancel cùng chờ barrier | Một terminal winner theo arbitration |
| TIME-05 | Error -> late success | Một delivery, cleanup late value |
| TIME-06 | Success -> start throws | Không delivery failure lần hai, có diagnostics |
| TIME-07 | Timeout -> native success | Không đổi terminal tùy tiện, cleanup rõ |
| TIME-08 | Cancel gọi SDK, SDK callback reentrant | Không deadlock/double completion |
| TIME-09 | Callback delivery gọi dispose | State nhất quán trước external call |
| TIME-10 | UI queued -> owner đổi -> apply | Stale result không áp vào owner mới |
| TIME-11 | Resume resource -> task canceled before receive | Resource vẫn có cleanup/owner |
| TIME-12 | Native runtime teardown -> callback | Không gọi runtime đã hết hiệu lực |

Không cần mọi test chạy thread thật.
Manual scheduler và fake SDK có thể giữ callback, chọn lúc trả handle và tạo callback đồng bộ.
Threaded stress test có ích bổ sung nhưng không thay tập interleaving có expected rõ.

### 17.5. Fake SDK nên có quyền điều khiển những gì?

Một test harness hữu ích có các nút:

```text
startMayCompleteSynchronously
returnHandleNow / returnHandleLater
emitSuccess(value)
emitFailure(error)
emitDuplicateTerminal
emitProgress(sequence, value)
throwDuringStart
cancelMayCallbackSynchronously
recordCancelCalls
recordUnregisterCalls
recordReleasedValues
```

Harness cần ghi request identity riêng để callback cũ không vô tình gắn vào operation mới.
Không làm fake luôn dễ tính hơn SDK: nếu SDK callback có thể reentrant, fake phải có mode đó.
Không làm fake chứa toàn bộ implementation production rồi test chỉ lặp lại cùng logic.
Điều khiển events và quan sát invariant là seam quan trọng.

### 17.6. Assertions có ý nghĩa hơn đếm callback tổng

Kiểm tối thiểu:

1. Terminal delivery count cho từng request không vượt một.
2. Request cần kết thúc có đường kết thúc trong scenario.
3. Mọi acquired resource được transfer hoặc release đúng một ownership path.
4. Cancel/unregister action có thể gọi idempotent theo contract.
5. Không còn listener/continuation giữ consumer sau teardown.
6. Late result không dùng owner/current request mutable mới.
7. Error code/stage đúng; không lộ payload trong diagnostics.
8. Business identity không đổi chỉ vì retry hoặc observation mới.

“Có 10 callback” không nói callback nào terminal, thuộc request nào hoặc có tạo duplicate side effect không.
Một counter chung toàn test có thể che một request bị treo và request khác double-complete.
Luôn group assertions theo request/subscription identity.

### 17.7. Integration test ở cả hai phía

Unit tests của mapper không chứng minh native codec/export thật làm đúng.
Thêm một native echo/fixture endpoint chỉ trong test harness để gửi vectors qua binding thực.
Không cần đưa debug backdoor đó vào release API.

Với Kotlin/Swift, consumer compile và runtime test import artifact thật.
Với Flutter, test cả Dart decoder và Kotlin/Swift handler qua channel thật.
Với RN, dùng spec/generated interface đúng version và runtime device/simulator phù hợp.
Với C ABI, test allocator/release, length/encoding và callback thread contract, có công cụ memory diagnostics khi cần.

### 17.8. Giới hạn evidence phải được ghi

Một round-trip trên simulator không chứng minh mọi native device lifecycle.
Một fake cancellation test không chứng minh SDK thực hỗ trợ cancel mạnh.
Một compile test không chứng minh không có memory leak.

Report ngắn nên nêu build/toolchain, schema version, export mechanism, test layer và limitation.
Nếu chưa chạy, ghi NOT_RUN.
Nếu không thể xác minh một guarantee vì SDK đóng, giữ UNKNOWN và chọn mitigation hoặc scope phù hợp.
Đừng đổi câu “đã thiết kế test” thành “đã kiểm chứng”.

## 18. Debugging theo lớp dữ liệu và thời gian

### 18.1. Khi giá trị sai nhưng không có exception

Ví dụ revision thay từ `9007199254740993` thành `9007199254740992`.
Tìm điểm đầu tiên representation mất exactness bằng fixture, không log toàn dữ liệu người dùng.
Ghi type và canonical test value ở từng stage trong môi trường test.

```text
Producer domain exact value
  -> producer encoder output
  -> codec/export representation
  -> consumer decoder input
  -> consumer mapped value
  -> presentation formatting
```

Nếu sai trước codec, sửa mapper producer.
Nếu representation đúng nhưng consumer ép sang number, sửa decoder/contract consumer.
Nếu UI format làm tròn nhưng domain vẫn đúng, đó là presentation issue khác với dữ liệu đã hỏng.
Không sửa bằng cách tăng số chữ số hiển thị khi nguồn đã mất precision.

### 18.2. Khi async treo

Kiểm request state, continuation đã cài chưa, native handle có được đăng ký không và SDK có callback guarantee gì.
Phân biệt “không có kết quả vì operation còn chạy” với “đã terminal nhưng delivery bị mất”.
Một log stage có request ID giúp tìm khoảng trống.

Các câu hỏi ưu tiên:

- Start có throw trước khi wrapper cài error path không?
- Callback synchronous có chạy trước pending state không?
- Cancel có xảy ra trước handle install và bị quên không?
- Timeout có claim terminal nhưng không resume consumer không?
- Runtime teardown có làm nơi nhận không còn tồn tại không?
- Cleanup có deadlock vì gọi SDK trong lock không?

Đừng chỉ tăng timeout để che state machine không có liveness.
Nếu native work hợp lệ cần lâu hơn, đổi budget/contract có lý do; nếu delivery bị mất, sửa ownership và transition.

### 18.3. Khi continuation bị resume hai lần

Tìm mọi terminal path: success, error, timeout, cancel, finally và owner teardown.
Một `finally` gọi completion sau catch là nguồn lỗi dễ thấy; hai callback trên hai queue là nguồn khó hơn.
Tạo reproducer deterministic cho đúng thứ tự.

Đưa mọi terminal path qua một arbitration owner.
Không thêm nhiều boolean độc lập ở từng branch rồi hy vọng không trùng.
Sau khi terminal thắng, mọi late value vẫn phải cleanup; chỉ bỏ lệnh resume chưa đủ nếu callback tạo resource.
Giữ diagnostics về duplicate SDK callback để theo dõi root cause nhưng không đưa lỗi đó thành terminal thứ hai.

### 18.4. Khi stream phát dữ liệu cũ

Ghi subscription ID, operation ID, sequence, owner generation và event kind đã lọc payload.
Kiểm callback capture identity cũ hay đọc global listener hiện tại.
Kiểm replay policy có phát lại state phù hợp hay một event one-shot không nên replay.

Nếu SUB-3 đã close nhưng event của nó đi vào SUB-4, sửa registry/delivery identity.
Nếu source replay snapshot revision cũ rồi snapshot mới, consumer cần policy thứ tự/revision, không chỉ bỏ mọi replay.
Không dùng timestamp wall clock làm thứ tự tuyệt đối nếu producer nhiều clock và không có đồng bộ.

### 18.5. Khi lỗi biến thành trạng thái không liên quan

Theo chain mapping từng lớp: native error -> bridge envelope -> app error -> UI state.
Tìm nơi một catch-all đổi mọi lỗi thành offline/cancelled/notFound.
Mỗi mapping cần giữ những distinction ảnh hưởng hành động caller.

Một protocol error từ missing receipt không nên thành denied.
Một user cancel không nên thành SDK unavailable.
Một task cancellation không nên bị retry như transient network error.
Sau khi sửa, thêm vector cho code/details malformed để decoder không tự tin vào error envelope sai.

### 18.6. Incident record không chứa payload nhạy cảm

```text
Incident: INTEROP-EXAMPLE-04
Contract version: 3
Consumer/native builds: exact IDs in real report
Operation: makeSummary
Request: opaque test ID
Stage: cancellation before handle install
Expected: cancellation remembered; handle canceled after return
Actual: fill after reproducer execution
State sequence: STARTING -> CANCELLED; handle later installed as RUNNING
Evidence: sanitized state trace + deterministic test
Owner: boundary implementation owner
Status: INVESTIGATING / FIXED_WITH_EVIDENCE
```

Mẫu là dữ liệu giả định.
Log thực cần tránh note, file content, token, full signed URL và đường dẫn riêng tư.
Giữ đủ metadata để tìm artifact và reproduction mà không thu thêm dữ liệu người dùng ngoài mục đích.

## 19. Bài tập độc lập A–J

### 19.1. Quy ước làm bài

Mỗi nhánh A–J là một tình huống riêng; không cộng request, file hoặc số event giữa các nhánh.
Số liệu là synthetic và đã ghi đơn vị.
Khi đề thiếu guarantee của SDK, đáp án đúng có thể là UNKNOWN cần xác minh, không tự bịa semantics.
Phần tự đối chiếu ở mục 20; hãy làm đề trước khi đọc.

Nộp ba phần cho mỗi nhánh: dữ kiện/giả định, quyết định hoặc tính toán và oracle kiểm chứng.
Với câu hỏi code, có thể dùng pseudocode state machine miễn rõ synchronization và ownership.
Không cần một project framework hoàn chỉnh để giải thích contract.

### 19.2. A — Revision và coercion

Native producer có revision exact `9007199254740993` trong signed 64-bit.
JS adapter nhận một string, gọi `Number(raw)`, rồi gọi `String(value)` để gửi lại.
Một parser khác nhận `"0007"`, `"7e0"`, `"+7"`, `"7.0"`, `"7"` và dùng quy tắc revision canonical ở mục 3.

Yêu cầu:

1. Vì sao chuyển string -> number -> string không giữ được revision đầu tiên?
2. Những input trong danh sách parser nào được chấp nhận theo grammar bài?
3. Có nên tự clamp max + 1 về signed 64-bit max không?
4. Viết ba assertions cho round-trip exactness và range.

### 19.3. B — PATCH ghi chú ba trạng thái

Phiếu ban đầu có note `"Van số 2"`.
Ba request độc lập lần lượt dùng KEEP, CLEAR và SET `""`.
Contract của nhánh này cho phép empty string như một giá trị note hợp lệ và phân biệt nó với null.
Một decoder hiện dùng `value ?? oldValue` cho mọi request.

Yêu cầu:

1. Note cuối đúng của từng request độc lập là gì?
2. Decoder hiện tại làm sai case nào và vì sao?
3. SET thiếu value phải là outcome gì?
4. Đề xuất một tagged representation không nhầm clear/keep.

### 19.4. C — Decimal và đơn vị

Một measurement có `unscaled="12345"`, `scale=3`, unit `kg`.
UI tiếng Việt muốn hiển thị hai chữ số thập phân bằng rounding half-up trong phép hiển thị này.
Boundary vẫn cần giữ original exact value và scale.
Một adapter khác gửi `12.345` binary float rồi mọi consumer tự làm tròn tùy locale.

Yêu cầu:

1. Giá trị exact theo kg là bao nhiêu?
2. Kết quả hiển thị hai chữ số theo quy tắc đề là gì?
3. Có nên ghi đè original thành giá trị đã hiển thị không?
4. Vì sao locale display và canonical payload cần tách?

### 19.5. D — Cancel trước handle install

SDK `start()` giữ callback rồi sẽ trả handle H1, nhưng test harness tạm dừng trước return.
Swift task bị hủy trong khoảng đó.
Wrapper chỉ có `var handle: Handle?`; cancel handler gọi `handle?.cancel()` và không lưu trạng thái khác.
Sau đó SDK trả H1 và wrapper gán vào field.

Yêu cầu:

1. Native operation có chắc đã nhận cancel không?
2. Cần state gì để nhớ yêu cầu hủy?
3. Viết timeline đúng khi H1 tới sau cancel.
4. Có nên gọi `H1.cancel()` trong lock không nếu cancel có thể callback đồng bộ?
5. Cần xử lý file SDK trả muộn ra sao?

### 19.6. E — Synchronous callback và double terminal

Trong một request riêng, SDK gọi success ngay trong `start()`.
Success trả file F1; wrapper claim success và delivery.
Sau đó `start()` ném exception, rồi timeout timer đã đặt cũng chạy.
Đề cho contract giữ terminal transition đầu tiên đã claim, còn late execution defect được diagnostics.

Yêu cầu:

1. Consumer nhận bao nhiêu terminal result và loại gì?
2. Exception và timeout sau success được xử lý thế nào?
3. Nếu consumer bị hủy trước khi thật sự nhận F1, resource ownership cần bảo vệ gì?
4. Assertions nào ngoài completion count cần có?

### 19.7. F — Stream buffer và terminal

Producer phát 240 progress updates trong một giây.
UI consumer chỉ có thể xử lý 30 updates/giây.
Trong mô hình đơn giản này, không tính chi phí scheduling và mỗi event đã enqueue chiếm 200 bytes.
Giả sử producer/consumer giữ tốc độ đó trong 10 giây, bắt đầu queue rỗng và dùng unbounded queue.
Một event Completed tới cuối giây thứ 10, sau đó SDK lỗi phát một Progress trễ.

Yêu cầu:

1. Backlog progress sau 1 giây và 10 giây là bao nhiêu event?
2. Memory tối thiểu của backlog sau 10 giây theo mô hình đề là bao nhiêu bytes/MB thập phân?
3. Nếu progress là latest-state, chọn policy nào để tránh backlog?
4. Completed và Progress trễ cần xử lý thế nào?
5. Vì sao không áp drop policy đó cho mọi audit event?

### 19.8. G — Actor và stale UI apply

Request R1 tải phiếu A, generation 5.
Mapper kiểm generation 5 còn current rồi enqueue closure về MainActor.
Trước khi closure chạy, user mở phiếu B và generation tăng 6.
Closure R1 sau đó gán state không kiểm lại.

Yêu cầu:

1. Có cần data race nhiều thread để lỗi này xảy ra không?
2. Check nào đang bị tách khỏi apply?
3. Đề xuất compare-and-apply trong owner UI.
4. Actor isolation có tự bảo đảm request cũ không overwrite request mới không?

### 19.9. H — Error mapping qua ba lớp

Native trả error envelope có code `INVALID_REVISION_REPRESENTATION`, category `protocol`, request ID đúng.
Dart wrapper catch mọi PlatformException và trả `TicketNotFound`.
UI vì vậy hiển thị “Phiếu không tồn tại”.
Một case độc lập khác native trả unknown code `SDK_TEMP_PAUSED` với category `environment`, không có dữ kiện retry safety của operation.

Yêu cầu:

1. Case đầu sai meaning ở lớp nào?
2. Nên map thế nào để UI không đưa kết luận sai về phiếu?
3. Unknown environment code có tự động được retry không?
4. Cần giữ diagnostics gì và loại dữ liệu nào không gửi qua UI?

### 19.10. I — C ABI và lifetime

C API nhận `const char* input` không có length và giữ pointer sau khi hàm trả về.
Wrapper truyền pointer tới buffer UTF-8 tạm, trong text có một U+0000 ở giữa.
API trả status OK nhưng output handle null, trong khi contract nói OK bắt buộc có handle.
Không có hàm release được tài liệu hóa.

Yêu cầu:

1. Có những vấn đề riêng nào về encoding/lifetime/outcome/ownership?
2. `const` có bảo đảm buffer còn sống không?
3. API nên nhận pointer/length và ownership ra sao?
4. Wrapper có được coi OK/null là success không?
5. Có đủ evidence để tích hợp resource này vào app chưa?

### 19.11. J — Coverage và quyết định

Một contract suite giả định có 60 cases bắt buộc:

| Nhóm | Planned | PASS | FAIL | NOT_RUN |
|---|---:|---:|---:|---:|
| Value mapping | 24 | 23 | 1 | 0 |
| Error mapping | 12 | 12 | 0 | 0 |
| Async/stream | 18 | 16 | 1 | 1 |
| Consumer integration | 6 | 4 | 0 | 2 |

Value FAIL là revision lớn bị làm tròn.
Async FAIL là cancel-before-handle bị mất; NOT_RUN là cleanup resource trong prompt cancellation race.
Hai consumer NOT_RUN thuộc iOS release binding.
Gate của tình huống yêu cầu mọi invariant precision và resource/cancellation cốt lõi đạt, cùng Android/iOS consumer integration có evidence.

Yêu cầu:

1. Tính tổng PASS, FAIL, NOT_RUN và pass rate trên planned.
2. Tính pass rate trên executed; nó khác gì và có che NOT_RUN không?
3. Quyết định có thể ACCEPT không?
4. Nêu thứ tự sửa/kiểm ưu tiên và đầu ra cần trước xem lại.
## 20. Tự đối chiếu A–J

### 20.1. A — Giữ exactness từ điểm encode đầu tiên

`9007199254740993` vượt miền safe integer của JS Number.
Sau khi parse qua Number, một chuỗi trả lại chỉ phản ánh số đã làm tròn, không khôi phục thông tin đã mất.
Giữ canonical decimal string qua boundary hoặc dùng exact integer protocol thực được hỗ trợ.

Trong danh sách `"0007"`, `"7e0"`, `"+7"`, `"7.0"`, `"7"`, chỉ `"7"` hợp grammar của bài.
Không clamp max+1: đó là input ngoài range, cần range/protocol failure.
Clamp tạo một revision khác và che producer/caller sai.

Assertions tham khảo:

```text
decode(encode("9007199254740993")) == "9007199254740993"
parse("9223372036854775807") succeeds exactly
parse("9223372036854775808") fails without wrap/clamp
```

Thêm assertion consumer không convert revision sang Number trước compare/serialize.
Nếu chỉ UI hiển thị dạng rút gọn, domain representation vẫn giữ exact text.
Không dùng formatted label làm key hoặc expectedRevision gửi ngược.

### 20.2. B — KEEP, CLEAR và SET rỗng khác nhau

Ba request độc lập đều bắt đầu từ `"Van số 2"`:

| Request | Note cuối đúng |
|---|---|
| KEEP | `"Van số 2"` |
| CLEAR | null/absence note theo domain |
| SET `""` | Empty string hợp lệ, khác null |

`value ?? oldValue` không biểu diễn CLEAR đúng vì null/no value lại giữ note cũ.
Nếu SET thiếu value cũng được fallback oldValue, nó còn che một invalid shape.
SET thiếu value phải bị từ chối trước mutation; không được tự chuyển thành KEEP/CLEAR.

Tagged representation `{kind:"keep"}`, `{kind:"clear"}`, `{kind:"set",value:""}` giữ meaning rõ.
Nếu transport fixed-field dùng value nullable, invariant phải quy định KEEP/CLEAR value=null và SET value non-null.
Đừng mix fixed-field null convention với absent-field convention giữa hai phía.

### 20.3. C — Exact 12.345 kg, hiển thị 12,35 kg theo quy tắc đề

```text
unscaled 12345 / 10^3 = 12.345 kg.
Hiển thị 2 chữ số thập phân, half-up:
  12.345 -> 12.35 kg.
Theo format tiếng Việt minh họa:
  12,35 kg.
```

Original không nên bị ghi đè bởi rounding chỉ dành cho hiển thị.
Giữ unscaled/scale/unit để lần tính toán hoặc xuất dữ liệu khác dùng exact value.
Nếu có một operation nghiệp vụ làm tròn để lưu, nó phải được gọi tên và có policy riêng.

Locale format là presentation; canonical payload không phụ thuộc máy đang dùng dấu phẩy hay dấu chấm.
Binary float không bảo đảm decimal exact, và rounding tùy consumer có thể làm hai nền tảng khác nhau.
Không infer unit từ locale hoặc label hiển thị.

### 20.4. D — Cancellation phải được latch

Không chắc native nhận cancel: cancel handler thấy handle null và quên yêu cầu.
Khi H1 được gán sau đó, không còn sự kiện cancel nào bắt buộc chạy lại.
Cần state như CANCELLED_BEFORE_INSTALL hoặc cờ cancelRequested được đồng bộ với install.

Timeline đúng:

```text
STARTING, continuation/consumer state đã cài.
Cancel claims terminal CANCELLED and records cancelRequested.
Consumer is completed according to cancellation contract once.
SDK returns H1.
Install observes cancelRequested -> schedules H1.cancel outside lock.
Late SDK file -> no terminal delivery; cleanup/registry policy handles file.
```

Không gọi H1.cancel trong lock nếu nó có thể callback đồng bộ.
Trong lock chỉ lấy action cần làm; sau đó gọi ở thread/queue SDK yêu cầu.
File trễ vẫn có owner: release/xóa hoặc đưa vào recovery hợp lệ theo contract, không gán vào request/tài khoản mới.

### 20.5. E — Một success terminal, late defect vẫn có diagnostics

Theo policy đề, success đầu tiên đã claim nên consumer có tối đa một terminal success.
Exception sau đó không delivery failure lần hai; timeout cũng không thay terminal đã thắng.
Chúng được nhận diện là late event/defect và cleanup timer/registration theo policy.

Nếu caller bị hủy trước khi nhận F1, cần bảo vệ resource handoff theo runtime và registry/ownership contract.
Không giả lời gọi resume đồng nghĩa consumer đã nhận quyền sở hữu.
F1 phải được transfer đúng hoặc release bởi owner còn hiệu lực.

Ngoài completion count, kiểm F1 không orphan, timer bị hủy/released, native registration không giữ consumer, không deadlock khi reentrant và diagnostics không chứa nội dung file.
Nếu start exception chỉ ra state native không an toàn, xử lý theo runtime policy; single-terminal rule không bảo đảm mọi defect có thể phục hồi bình thường.

### 20.6. F — Backlog tăng 210 event mỗi giây trong mô hình đề

```text
Producer rate = 240 event/s.
Consumer rate = 30 event/s.
Backlog growth = 240 - 30 = 210 event/s.

After 1 s = 210 progress events.
After 10 s = 2100 progress events.

Backlog memory = 2100 × 200 = 420000 bytes.
Decimal MB = 420000 / 1000000 = 0.42 MB.
```

Đây là mức tối thiểu theo mô hình event 200 bytes, chưa gồm queue/object/runtime overhead.
Completed được mô tả riêng, không cộng vào backlog progress đã hỏi.
Nếu queue tiếp tục cùng tốc độ, tăng không giới hạn theo thời gian.

Với latest-state progress, dùng bounded/conflated state để giữ giá trị mới nhất phù hợp UI rate.
Terminal phải đi qua state machine riêng hoặc cơ chế không bị progress drop/overwrite.
Progress trễ sau Completed bị từ chối là stale.
Audit event có yêu cầu lossless/replay không thể dùng cùng drop policy chỉ vì UI progress làm được; cần buffer/persistence/recovery tương ứng.

### 20.7. G — Logical race tồn tại dù chỉ một actor

Không cần memory data race nhiều thread.
Check generation ở background và apply ở UI là hai thời điểm tách rời; generation có thể đổi giữa chúng.
Một main actor tuần tự vẫn có thể chạy action mở B trước closure R1.

Compare-and-apply cần diễn ra tại owner state UI:

```text
on UI owner:
  if currentGeneration == resultGeneration
     and activeRequestId == R1
     and activeTicketId == A:
       apply mapped result
  else:
       discard UI delivery and handle unclaimed resource by policy
```

Actor isolation bảo vệ truy cập state, không tự biết result nào thuộc intent hiện tại.
Operation identity/generation và post-await validation vẫn cần.
Nếu một durable side effect của R1 hợp lệ đã hoàn tất, nó có thể cập nhật repository owner của nó, nhưng không được render như dữ liệu B.

### 20.8. H — Protocol failure bị map sai thành not found

Lỗi nằm ở catch-all của Dart wrapper: `PlatformException` được chuyển không điều kiện thành TicketNotFound.
UI vì vậy đưa kết luận sai về existence của phiếu.
Map code/category đã validate thành protocol/integration failure và presentation an toàn như không thể đọc phản hồi, cùng diagnostic reference nếu cần.

Unknown environment code không tự cho phép retry.
Cần biết operation có side effect không, stage, owner/session, retry budget và idempotency policy.
Fallback có thể là error chung an toàn, giữ raw code giới hạn trong diagnostics và không tạo operation mới tùy tiện.

Giữ request ID, build/contract version, stage và diagnostic reference phù hợp.
Không đưa raw stack, note, file path, token hoặc body nhạy cảm vào UI/analytics.
Nếu error envelope sai shape, ghi protocol failure của error mapping thay vì truy cập field không kiểm.

### 20.9. I — C API hiện thiếu contract cần thiết

Có ít nhất bốn vấn đề độc lập:

1. Null-terminated input có thể truncate ở U+0000, không giữ text đầy đủ.
2. Pointer tới buffer tạm bị giữ sau return nên lifetime không hợp lệ.
3. OK nhưng output null vi phạm invariant success của API.
4. Không có quy tắc release nên output ownership chưa rõ.

`const` không bảo đảm lifetime, chỉ hạn chế sửa qua pointer theo type đó.
API nên nhận pointer cộng byte length và encoding, đồng thời ghi rõ nó chỉ borrow trong call hay copy/nhận ownership để dùng lâu hơn.
Nếu trả resource, có hàm release của đúng allocator/SDK và thread/lifetime contract.

Wrapper không coi OK/null là success; map protocol/internal failure phù hợp và không dereference null.
Chưa đủ evidence để tích hợp resource vào luồng cốt lõi; cần làm rõ và kiểm các guarantee trước.
Một binding generator chỉ sinh call signature, không sửa ownership thiếu trong C API.

### 20.10. J — 55/60 PASS vẫn chưa qua gate

```text
PASS = 23 + 12 + 16 + 4 = 55.
FAIL = 1 + 0 + 1 + 0 = 2.
NOT_RUN = 0 + 0 + 1 + 2 = 3.
Planned = 60.
Executed = PASS + FAIL = 57.

Pass rate / planned = 55 / 60 × 100 ≈ 91.67%.
Pass rate / executed = 55 / 57 × 100 ≈ 96.49%.
```

Hai tỷ lệ dùng mẫu số khác nhau và phải được ghi đúng nhãn.
96,49% trên executed không làm ba NOT_RUN thành PASS.
Gate precision/resource/cancellation và iOS consumer integration chưa đạt nên quyết định là HOLD/không ACCEPT trong scope đề.

Ưu tiên sửa exact revision mapping và cancel-before-handle, đồng thời thiết kế test resource handoff còn thiếu.
Sau đó chạy các vectors/interleavings liên quan và iOS release binding integration trên artifact đúng.
Cần evidence Actual, build/toolchain, cleanup/ownership và owner review; không chỉ sửa count để tổng PASS đẹp hơn.

## 21. Hồ sơ contract và điều kiện bàn giao

### 21.1. Một contract card cho từng operation

Không phải mọi method cần một tài liệu nhiều trang.
Nhưng operation qua ngôn ngữ có side effect hoặc async nên có một card ngắn đủ cho người khác triển khai cùng meaning.
Card có thể nằm trong API docs, schema hoặc test specification miễn truy vết được.

```text
Operation:
Consumer(s) / producer(s):
Contract/export mechanism/version:

VALUE:
  Required/optional fields, units, range and canonical encoding.
  Null/missing/empty/default semantics.
  Unknown fields/cases policy.
  Payload size/count limits.

OUTCOME:
  Success postcondition.
  Expected business outcomes.
  Execution/protocol errors and safe diagnostic fields.
  Cancellation and unknown side-effect outcome.

TIME:
  Start and synchronous-callback possibility.
  Owner, native handle and registration rules.
  Delivery context/order/terminal count.
  Timeout/cancel arbitration and late result cleanup.
  Stream replay/buffer/teardown when applicable.

EVIDENCE:
  Semantic vectors, interleavings, consumer compile/runtime results.
  Artifact/toolchain scope and unresolved unknowns.
  Maintainer/reviewer and change triggers.
```

Một card có trường trống quan trọng là tín hiệu cần làm rõ, không tự hiểu thành mặc định framework.
Nếu SDK guarantee không có, ghi UNKNOWN hoặc best-effort đúng phạm vi.
Không thêm lời hứa mạnh hơn khả năng của native API chỉ để public facade gọn hơn.

### 21.2. Checklist giá trị

- [ ] Kiểu nội bộ, public facade và bridge representation được phân biệt.
- [ ] Số nguyên có width/range và không bị đi qua floating point ngoài ý muốn.
- [ ] Decimal có scale, unit, range và rounding policy theo operation.
- [ ] NaN/Infinity/negative zero được xét khi có thể xuất hiện.
- [ ] Null, missing, empty và default có meaning rõ.
- [ ] Tagged outcome/patch không tạo tổ hợp mâu thuẫn không được kiểm.
- [ ] Unicode length/encoding/normalization được định nghĩa theo nhu cầu.
- [ ] Instant/local date/duration không bị trộn và đơn vị không suy từ platform.
- [ ] Collection có ordering, snapshot/mutability và size budget.
- [ ] Enum unknown/ordinal policy rõ theo field.
- [ ] Handle/binary có owner, lifetime và release/claim contract.
- [ ] Decoder kiểm structural và contextual validation ở đúng owner.

### 21.3. Checklist lỗi và bất đồng bộ

- [ ] Business rejection, execution failure, protocol violation và cancellation không bị gộp tùy tiện.
- [ ] Timeout không được xem như bằng chứng remote rollback.
- [ ] Error code ổn định; message/localization không là machine contract.
- [ ] Raw native exception không bị đưa qua UI như dữ liệu tùy ý.
- [ ] Có một arbitration point cho terminal transition.
- [ ] Cancel trước continuation/handle install được ghi nhớ.
- [ ] Callback synchronous và reentrant được hỗ trợ theo contract SDK.
- [ ] SDK cancel/unregister/consumer delivery không được gọi trong lock gây reentrancy nguy hiểm.
- [ ] Resource tạo nhưng không tới consumer có cleanup owner.
- [ ] Có liveness path khi SDK im lặng hoặc owner teardown.
- [ ] Task/Promise/Future cancellation được nối thật hoặc công bố best-effort.
- [ ] UI compare-and-apply diễn ra tại state owner, không chỉ check trước dispatch.

### 21.4. Checklist stream và evidence

- [ ] State stream, event log và durable operation observation được phân biệt.
- [ ] Replay, sequence scope, ordering và gap policy được định nghĩa.
- [ ] Buffer có giới hạn count/bytes hoặc cấm payload lớn phù hợp.
- [ ] Drop/coalesce không làm mất terminal hoặc resource cần release.
- [ ] Unsubscribe khác cancel operation khi meaning khác nhau.
- [ ] Callback cũ không đọc global listener mới để delivery sai phiên.
- [ ] Round-trip vectors có oracle độc lập về semantics.
- [ ] Interleavings được kiểm bằng manual scheduler/fake có khả năng reentrant.
- [ ] Consumer compile và binding runtime được kiểm theo Android/iOS artifact thực.
- [ ] Report phân biệt PASS, FAIL, UNKNOWN và NOT_RUN.
- [ ] Thay version/schema/export mechanism có trigger chạy lại evidence bị ảnh hưởng.
- [ ] Không tuyên bố code skeleton hoặc expected table là kết quả đã thực thi.

### 21.5. Khi nào đủ để nhận một contract?

Một contract đủ để tích hợp khi consumer có thể dùng nó mà không phải đoán range, absence, lỗi và lifetime.
Các invariant cốt lõi phải có evidence tương xứng; phần unknown phải được xử lý bằng scope, mitigation hoặc quyết định chờ.
Một score tổng hoặc phần trăm test pass không được bù precision loss, double completion hay resource ownership chưa được bảo vệ trong luồng bắt buộc.

Điều kiện kỹ thuật trong bài là cách lập hồ sơ và kiểm chứng, không thay quy trình release cụ thể của tổ chức.
Với sản phẩm thật, người chịu trách nhiệm cần xem artifact, platform và dữ liệu mà người dùng thực sẽ nhận.
Không khẳng định hỗ trợ toàn nền tảng từ một mapper test ở một ngôn ngữ.

## 22. Nguồn đối chiếu và cách áp dụng

Các tài liệu sau đã được mở khi soạn ngày 15/12/2026.
Các nhánh tài liệu hiện hành và khả năng export/Codegen thay đổi theo toolchain; khi triển khai cần chọn đúng version dự án.
Bài không chạy Gradle, Xcode, Kotlin/Swift/Dart/TypeScript project hay thiết bị trong bước viết này.
Các test vectors và timelines là đặc tả học tập, không phải kết quả kiểm thử đã chạy.

| Chủ đề | Tài liệu | Dùng để kiểm điều gì |
|---|---|---|
| Kotlin/Native foreign mapping | [Interop với Swift/Objective-C](https://kotlinlang.org/docs/native-objc-interop.html) | Type mapping, export, naming, exception/suspend conventions |
| Callback thành coroutine | [suspendCancellableCoroutine](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines/suspend-cancellable-coroutine.html) | Cancellation race, prompt cancellation và resource handoff |
| Flutter channel representation | [Platform channels](https://docs.flutter.dev/platform-integration/platform-channels) | Codec-supported values, native mappings và threading |
| React Native generated boundary | [Native Modules introduction](https://reactnative.dev/docs/turbo-native-modules-introduction) | Typed spec, Codegen và native implementation |
| Swift callback bridge | [withCheckedThrowingContinuation](https://developer.apple.com/documentation/swift/withcheckedthrowingcontinuation(isolation:function:_:)) | Continuation API và contract theo toolchain |
| Swift concurrency model | [The Swift Programming Language — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) | Task, actor, cancellation và isolation |
| JavaScript exact integers | [Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER) | Safe integer range và precision |
| JSON data interchange | [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259) | Number/string/object semantics và interoperability |

Khi luyện trên một project được phép, chọn đúng một operation liên ngôn ngữ đang dùng.
Viết contract card, lập 6–10 semantic vectors quan trọng nhất và ba interleavings có rủi ro cao nhất.
Kiểm interface/binding thật từ phía consumer trước khi tối ưu số dòng wrapper.
Nếu phát hiện một guarantee không có trong SDK, ghi lại và đổi public contract hoặc implementation để lời hứa khớp khả năng.

Giá trị cần được giữ đúng, lỗi cần dẫn tới hành động đúng và bất đồng bộ cần có owner cùng điểm kết thúc rõ.
Kotlin/Swift, Dart/native, TypeScript/native hay C ABI đều cần ba điều đó dù cú pháp khác nhau.
Một boundary tốt cho phép hai ngôn ngữ cộng tác mà không buộc người dùng trả giá bằng dữ liệu sai, tác vụ vô chủ hoặc trạng thái thành công không có bằng chứng.
