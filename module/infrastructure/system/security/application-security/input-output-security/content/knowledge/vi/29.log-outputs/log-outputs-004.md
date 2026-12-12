# Giới hạn độ dài message và field

## Mục tiêu và phạm vi

Log giúp vận hành, phát hiện sự cố và điều tra bảo mật, nhưng bản thân log cũng là một đầu ra nhận dữ liệu không tin cậy. Một request có thể chứa chuỗi dài hàng megabyte, nhiều field lồng nhau, stack trace bất thường hoặc ký tự điều khiển. Nếu ứng dụng ghi nguyên văn dữ liệu đó, một người gửi có thể làm tăng chi phí lưu trữ và indexing, làm nghẽn queue, tạo log giả nhiều dòng, che khuất sự kiện thật hoặc khiến dashboard và hệ thống cảnh báo không xử lý nổi.

Giới hạn độ dài message và từng field là một phần của thiết kế logging an toàn. Cần đặt ngân sách cho mỗi field, toàn bộ event, số field, độ sâu object, số phần tử array và tốc độ phát log. Việc giới hạn phải giữ được thông tin vận hành quan trọng, không làm hỏng Unicode, không tạo log injection và không vô tình giữ lại một phần secret sau khi cắt chuỗi.

Bài học thuộc chương **Output cho log** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Với log, cần coi message, field, exception và metadata là các sink riêng: chỉ ghi dữ liệu cần thiết, chuẩn hóa hoặc encode theo định dạng log, giới hạn kích thước và bảo vệ dữ liệu nhạy cảm.

Nguyên tắc cốt lõi:

- Dùng structured logging với schema và field allowlist; tránh nối chuỗi tùy ý.
- Giới hạn theo byte UTF-8 ở wire/storage boundary, đồng thời có thể giới hạn thêm số ký tự hoặc số phần tử theo nghiệp vụ.
- Đặt cả per-field limit và tổng event limit; giới hạn số field, độ sâu và array length.
- Redact hoặc loại bỏ secret trước khi truncate; tốt nhất không đưa secret vào logger ngay từ đầu.
- Giữ Unicode hợp lệ và đánh dấu rõ field đã bị truncate.
- Neutralize control characters ở log format phù hợp; không để input tạo thêm log record.
- Có quota/rate limit cho log ingestion và quy trình riêng cho audit event quan trọng.

## 1. Vì sao cần giới hạn độ dài log?

Log thường đi qua nhiều thành phần: ứng dụng, logging agent, queue, collector, parser, index, search cluster, alerting và archive. Một message quá dài có thể bị cắt ở các tầng khác nhau, làm mất phần thông tin quan trọng hoặc khiến mỗi thành phần xử lý một bản khác nhau.

Các rủi ro thường gặp:

- **Resource exhaustion**: message lớn làm tăng RAM, CPU, network traffic, queue backlog, storage và chi phí indexing.
- **Log flooding**: một request tạo rất nhiều field, array item hoặc exception line khiến log volume tăng nhanh.
- **Log injection**: CR/LF hoặc control character làm một message giả xuất hiện như event riêng, gây nhầm lẫn khi điều tra.
- **Alert evasion**: attacker đẩy thông tin quan trọng ra sau giới hạn cắt của collector hoặc dashboard.
- **Secret leakage**: stack trace, request body, URL hoặc object serialization vô tình ghi token, cookie, password và dữ liệu cá nhân.
- **Parser failure**: JSON/log parser từ chối event quá lớn, lồng quá sâu hoặc có cấu trúc bất thường.
- **Cardinality explosion**: field tự do hoặc dữ liệu quá dài được dùng làm metric label, index key hoặc aggregation dimension.

Giới hạn log không thay thế giới hạn request. Nếu ứng dụng nhận một body rất lớn rồi mới truncate khi ghi log, request vẫn có thể tiêu thụ tài nguyên trước đó. Cần giới hạn đầu vào ở gateway/parser và chỉ ghi một bản tóm tắt có kiểm soát.

## 2. Phân biệt giới hạn field và giới hạn event

Một event có thể gồm message và nhiều field. Chỉ giới hạn tổng event là chưa đủ vì một field có thể chiếm gần hết ngân sách; chỉ giới hạn từng field cũng chưa đủ vì attacker có thể gửi hàng nghìn field nhỏ.

| Giới hạn | Phạm vi | Ví dụ mục đích |
| --- | --- | --- |
| Message bytes | Nội dung message chính | Không cho exception message hoặc mô tả tự do quá lớn. |
| Field bytes | Mỗi string field | Giới hạn URL, user-agent, filename, input excerpt hoặc error detail. |
| Event bytes | Toàn bộ event sau serialization | Bảo đảm event vừa giới hạn của logger, queue và collector. |
| Field count | Số field trong một event | Ngăn object tùy ý có hàng nghìn property. |
| Array item count | Số phần tử trong field dạng danh sách | Ngăn validation error hoặc header list quá lớn. |
| Object depth | Độ sâu object lồng nhau | Ngăn cấu trúc đệ quy và parser tốn tài nguyên. |
| Stack bytes/lines | Stack trace hoặc exception chain | Giữ chẩn đoán có giới hạn và tránh log tràn. |
| Rate/volume | Số event hoặc byte theo thời gian | Ngăn log flood và bảo vệ pipeline. |

Ngân sách phải được đặt ở nơi gần nhất với giới hạn downstream. Ví dụ collector có thể chỉ nhận event tối đa 256 KiB; ứng dụng nên đặt event cap thấp hơn để còn chỗ cho metadata và serialization overhead. Không giả định giới hạn của logger, queue và backend giống nhau.

### 2.1. Đơn vị đo: byte, code point hay ký tự hiển thị?

Ba khái niệm này khác nhau:

- **Byte**: đơn vị được truyền và lưu. UTF-8 dùng từ một đến bốn byte cho mỗi Unicode code point.
- **Code point**: một giá trị Unicode; một ký tự ngoài ASCII có thể cần nhiều byte UTF-8.
- **Grapheme cluster**: đơn vị người đọc thường cảm nhận là một ký tự; một ký tự nhìn thấy có thể gồm nhiều code point, ví dụ chữ cái cộng dấu kết hợp hoặc emoji có sequence.

Giới hạn ở queue, file và network nên được đo bằng byte sau khi encode đúng format, thường là UTF-8. Giới hạn hiển thị hoặc nghiệp vụ có thể cần thêm code point/grapheme count. Không dùng `string.length` trong JavaScript làm byte count: nó đếm UTF-16 code unit, không phải byte UTF-8 và cũng không luôn tương ứng số ký tự người dùng nhìn thấy.

### 2.2. Đặt ngân sách có chủ đích

Không có một con số tối đa đúng cho mọi hệ thống. Chọn limit dựa trên:

- Giới hạn event của logger/agent/queue/index.
- Loại log: application, access, security, audit hay diagnostic.
- Nhu cầu tìm kiếm và điều tra: field nào cần đầy đủ, field nào chỉ cần summary.
- Tần suất event và số lượng tenant/user.
- Định dạng serialization, compression và metadata overhead.
- Khả năng lưu trữ, retention, indexing và chi phí.

Ví dụ một hệ thống có thể đặt message tối đa 8 KiB, string field thông thường 2 KiB, error stack 16 KiB, tối đa 40 field và toàn event tối đa 32 KiB. Đây chỉ là bộ số minh họa; cần đo với pipeline thực tế và dành headroom cho envelope/metadata.

Không nâng limit chỉ để một event lớn lọt qua. Nếu cần giữ bằng chứng dài, dùng kho evidence riêng có kiểm soát truy cập, mã hóa, retention và audit; log vận hành chỉ ghi reference ID và summary.

## 3. Thiết kế schema và field allowlist

Structured logging tách event thành các field có tên và kiểu rõ ràng, ví dụ:

```json
{
  "event": "file_upload_rejected",
  "requestId": "req_7f2c9b",
  "tenantId": "tenant_42",
  "reason": "file_too_large",
  "fileBytes": 12582912,
  "message": "Upload rejected by size policy"
}
```

Schema giúp áp dụng limit theo loại field. `event`, `reason` và status nên là enum/giá trị hữu hạn; `fileBytes` là số nguyên không âm; `requestId` có grammar và độ dài cố định; `message` là string có giới hạn. Không serialize toàn bộ request, ORM entity hoặc object do client cung cấp.

### 3.1. Field allowlist

Với mỗi event, định nghĩa:

- Các field bắt buộc và tùy chọn.
- Kiểu dữ liệu và miền giá trị.
- Giới hạn byte/ký tự hoặc số phần tử.
- Có chứa dữ liệu nhạy cảm không.
- Cách redact, truncate hoặc loại bỏ.
- Có được dùng làm metric label/index dimension không.

Ví dụ:

| Field | Kiểu | Xử lý |
| --- | --- | --- |
| `event` | Enum | Chỉ nhận event name đã định nghĩa; không truncate tùy tiện. |
| `requestId` | String có grammar | Validate độ dài/charset; nếu sai thì bỏ hoặc tạo ID nội bộ mới. |
| `tenantId` | Identifier | Lấy từ principal đã xác thực; không tin giá trị client gửi. |
| `reason` | Enum | Map exception/domain result sang mã hữu hạn. |
| `userInputExcerpt` | String không tin cậy | Redact trước, neutralize control characters, truncate theo byte và đánh dấu. |
| `errors` | Array | Giới hạn số phần tử và mỗi item; dùng mã lỗi thay message tùy ý. |
| `stack` | Diagnostic text | Chỉ ở log nội bộ có quyền hẹp; giới hạn bytes/lines và retention. |

Field không nằm trong schema nên bị loại bỏ hoặc chuyển qua một vùng `extra` có giới hạn chặt. Không cho client gửi tên field tùy ý để logger tự thêm property.

### 3.2. Không serialize object tùy ý

Tránh các cách ghi log như:

```ts
// Không nên: object có thể rất lớn, lồng sâu hoặc chứa secret.
logger.info({ request: req, body: req.body, user });

// Không nên: serialize toàn bộ object không kiểm soát.
logger.info(JSON.stringify(errorOrRequest));
```

Request object có thể chứa socket, headers, cookies, session, body, file buffer, circular reference hoặc getter có side effect. Exception object có thể giữ raw SQL, URL, credential hoặc dữ liệu do attacker kiểm soát.

Hãy tạo log DTO nhỏ từ allowlist:

```ts
logger.info({
  event: "profile_update_rejected",
  requestId: validatedRequestId,
  actorId: actor.id,
  reason: "invalid_display_name",
  field: "displayName"
}, "Request validation failed");
```

Chỉ đưa vào logger các giá trị đã được chọn và giới hạn. Không serialize nguyên object rồi hy vọng redaction ở collector sẽ loại được mọi secret.

## 4. Truncate đúng cách

Truncate là cắt nội dung khi vượt giới hạn. Cần xác định cắt theo byte hay ký tự, giữ phần nào và đánh dấu ra sao. Với log pipeline, byte cap thường là ràng buộc quan trọng nhất.

### 4.1. Đo UTF-8 bytes

Ví dụ trong JavaScript/TypeScript:

```ts
const encoder = new TextEncoder();

function truncateUtf8(value: string, maxBytes: number): string {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 0) {
    throw new RangeError("invalid maxBytes");
  }

  let result = "";
  let usedBytes = 0;
  const suffix = "…";
  const suffixBytes = encoder.encode(suffix).length;

  for (const codePoint of value) {
    const size = encoder.encode(codePoint).length;
    if (usedBytes + size > maxBytes) {
      if (usedBytes + suffixBytes <= maxBytes) result += suffix;
      return result;
    }
    result += codePoint;
    usedBytes += size;
  }

  return result;
}
```

Vòng lặp theo code point nên không cắt đôi surrogate pair và chỉ thêm suffix nếu suffix còn vừa ngân sách byte. Hàm minh họa có chi phí tạo byte array cho từng code point; với throughput cao, có thể dùng helper tối ưu đã được kiểm thử hoặc encoder streaming. Nếu trải nghiệm người dùng yêu cầu không cắt giữa một grapheme cluster, dùng grapheme segmentation rồi vẫn kiểm tra byte cap.

Không dùng `value.slice(0, maxBytes)` để giới hạn byte. Nó cắt theo UTF-16 code unit và có thể làm hỏng ký tự ngoài BMP hoặc vượt ngân sách UTF-8.

### 4.2. Đánh dấu truncation

Người đọc log cần biết nội dung có bị cắt. Có thể ghi metadata riêng:

```json
{
  "message": "Invalid uploaded document…",
  "messageTruncated": true,
  "messageOriginalBytes": 18432
}
```

`messageOriginalBytes` chỉ là số đo, không chứa nội dung gốc. Không dùng suffix như `...` làm dấu hiệu duy nhất vì nội dung thật cũng có thể kết thúc bằng dấu đó.

Với field có ý nghĩa định danh như request ID, tenant ID, account ID hoặc event name, không nên truncate vì hai giá trị khác nhau có thể trở thành cùng prefix. Validate grammar/độ dài; nếu sai thì bỏ field, ghi reason code hoặc tạo identifier nội bộ.

### 4.3. Truncate sau redaction

Thứ tự xử lý quan trọng. Nếu cắt chuỗi trước rồi mới redaction, secret có thể bị chia ở ranh giới khiến pattern detector không nhận ra. Ví dụ token dài bị cắt giữa chuỗi hoặc password nằm sau prefix đã bị cắt.

Thứ tự khuyến nghị:

1. Chọn field được phép log; loại bỏ field nhạy cảm ngay từ đầu.
2. Áp dụng redaction theo schema cho giá trị cần giữ một phần.
3. Neutralize control characters theo format log.
4. Truncate theo byte/giới hạn field.
5. Serialize bằng structured logger và kiểm tra tổng event bytes.

Redaction bằng regex chỉ là lớp bổ sung, không thay thế allowlist. Nếu không thể xác định chắc chắn một field có thể chứa secret, không ghi giá trị đó; ghi loại, độ dài hoặc mã trạng thái thay thế.

### 4.4. Không làm mất dấu bằng chứng quan trọng

Với security/audit event, giữ các field cốt lõi ở dạng có cấu trúc: event type, actor, resource, outcome, timestamp, request ID và reason code. Không để một message tự do dài đẩy các field này ra khỏi giới hạn event.

Nếu cần giữ phần nội dung dài để điều tra, lưu vào evidence store riêng theo quy trình được phê duyệt và chỉ ghi reference ID trong log. Không tăng vô hạn message cap hoặc ghi nguyên request body vào event thường.

## 5. Neutralize control characters và ngăn log injection

Log injection xảy ra khi input chứa newline hoặc control character làm sai cấu trúc bản ghi. Ví dụ, một filename có CR/LF có thể tạo dòng log giả trong hệ thống log dạng text. ANSI escape có thể làm terminal hiển thị màu hoặc ghi đè nội dung; delimiter hoặc tab có thể phá định dạng CSV/TSV.

### 5.1. Ưu tiên structured logging

Structured logger serialize field thành JSON hoặc format có escaping đúng. Newline bên trong một JSON string phải được biểu diễn dưới dạng escape thay vì trở thành một record mới. Hãy dùng serializer của logger, không tự nối JSON bằng chuỗi.

Ví dụ:

```ts
logger.warn({
  event: "upload_rejected",
  filename: safeFilenameForLog,
  reason: "unsupported_extension"
}, "Upload rejected");
```

Không tự thêm `\n` vào message để chia nhiều dòng cho dễ đọc. Một event nên là một record; stack trace nếu cần phải được ghi vào field có giới hạn và serializer xử lý newline.

### 5.2. Plain-text log và terminal

Nếu buộc phải ghi log dạng text, neutralize CR, LF, NUL, tab và control characters theo format. Có thể thay bằng khoảng trắng hoặc ký hiệu hiển thị. Không chỉ xóa `\n` mà bỏ `\r`; một số parser/terminal có thể diễn giải carriage return riêng.

ANSI escape sequence và Unicode line separator cũng cần được cân nhắc nếu log được xem trong terminal hoặc parser nhiều dòng. Chính sách phải nhất quán giữa ứng dụng và collector.

Không dùng HTML entity encoding để chống log injection. `&lt;` hoặc `&#10;` không có ý nghĩa bảo vệ trong mọi log format; cần encode/escape theo format thực tế.

### 5.3. Không tin log field đã an toàn vì nguồn là nội bộ

Dữ liệu từ database, message queue, upstream API hoặc tên file đã lưu vẫn có thể bắt nguồn từ user input. Khi ghi log, coi mọi field có nguồn bên ngoài là untrusted dù nó đi qua nhiều service.

## 6. Giới hạn message, exception và stack trace

Message tự do hữu ích cho con người nhưng khó kiểm soát hơn event code và field schema. Nên dùng event name/reason code ổn định, message ngắn và field có kiểu rõ.

### 6.1. Message template cố định

Ưu tiên:

```ts
logger.warn({
  event: "payment_declined",
  reason: "issuer_unavailable",
  paymentId: safePaymentId
}, "Payment attempt was declined");
```

Tránh nội suy toàn bộ input vào message:

```ts
// Không nên: input có thể rất dài hoặc chứa control characters/secret.
logger.warn(`Payment failed for ${request.body.email}: ${error.message}`);
```

Nếu cần một excerpt để điều tra, đặt nó trong field riêng có redaction, control-character handling và byte limit. Message chính vẫn nên ngắn, ổn định và không chứa dữ liệu nhạy cảm.

### 6.2. Exception chain

Exception có thể chứa cause lồng nhau, SQL, path, URL, input hoặc stack trace dài. Không gọi `JSON.stringify(error)` hoặc serialize mọi property của exception. Chọn các thuộc tính cần thiết:

- Error class hoặc mã lỗi nội bộ đã map sang enum.
- Service/operation đang chạy.
- Request/correlation ID.
- Stack trace chỉ trong log nội bộ có quyền hẹp, giới hạn bytes và số dòng.
- Cause chain có giới hạn độ sâu và số phần tử.

Không đưa exception message thô vào response client. Không log toàn bộ error object nếu logger serializer có thể mở rộng `cause`, custom properties hoặc request context.

### 6.3. Stack trace dài

Giới hạn stack trace theo byte và số dòng. Giữ phần đầu hữu ích cho vị trí lỗi; nếu cần giữ nguyên stack đầy đủ cho sự cố nghiêm trọng, gửi tới diagnostic store có retention và quyền riêng. Ghi `stackTruncated=true`, số dòng gốc nếu biết và reference ID khi có bản đầy đủ.

Không để một exception do input gây ra sinh hàng nghìn nested cause hoặc line dài không giới hạn. Giới hạn depth, line count, line bytes và tổng stack bytes.

## 7. Giới hạn object, array và serialization

Structured logging không có nghĩa là có thể ghi object tùy ý. Serializer phải xử lý dữ liệu có giới hạn:

- Số property tối đa trên event.
- Độ sâu object tối đa.
- Số phần tử array tối đa.
- Độ dài key và string value.
- Số byte tổng sau JSON serialization.
- Chu kỳ/circular reference và object có getter/proxy.
- Kiểu đặc biệt như Buffer, stream, file handle, Error, Date và BigInt.

Không cố serialize file buffer hoặc stream để log. Ghi byte count, MIME detection result, checksum nếu thực sự cần và object reference theo policy.

### 7.1. Không serialize trước rồi mới cắt chuỗi JSON tùy tiện

Cắt chuỗi JSON đã serialize có thể làm JSON không hợp lệ, mất dấu ngoặc hoặc cắt giữa escape sequence. Collector có thể từ chối cả event. Cũng không cắt raw JSON bytes mà không hiểu cấu trúc.

Thay vào đó:

1. Xây dựng event từ schema allowlist.
2. Giới hạn từng field và collection trước serialization.
3. Serialize bằng logger.
4. Đo kích thước event thực tế.
5. Nếu vượt event cap, loại bỏ field optional theo thứ tự ưu tiên đã định hoặc tạo compact fallback event.

Compact fallback nên giữ event name, timestamp, request ID, severity, outcome và reason code; ghi `eventTruncated=true` hoặc `droppedFields` theo enum. Không bỏ các field audit bắt buộc.

### 7.2. Thứ tự ưu tiên field

Đặt mức ưu tiên:

- **Bắt buộc**: event type, timestamp, severity, request/correlation ID, outcome và mã lỗi.
- **Quan trọng**: actor/resource reference đã được phép log, service/route template, tenant scope.
- **Tùy chọn**: user-agent excerpt, filename excerpt, message detail, debug context.
- **Không ghi**: password, token, cookie, private key, raw file content, secret hoặc dữ liệu không cần thiết.

Nếu event vượt cap, chỉ loại field optional đã xác định; không cắt ngẫu nhiên JSON hoặc bỏ các field cốt lõi.

## 8. Field đặc thù và dữ liệu nhạy cảm

Mỗi field có kiểu rủi ro khác nhau. Một limit chung cho tất cả field có thể làm mất dữ liệu cần thiết hoặc giữ quá nhiều dữ liệu nhạy cảm.

| Field | Rủi ro | Cách xử lý |
| --- | --- | --- |
| URL | Query có token/PII, URL rất dài, fragment và control chars | Parse URL; bỏ query/fragment nhạy cảm hoặc allowlist parameter; giới hạn độ dài. |
| Filename/path | CR/LF, traversal string, path nội bộ, Unicode confusable | Ghi basename/opaque object ID; không ghi absolute path; giới hạn bytes. |
| User-agent | Dễ giả mạo và có thể rất dài | Giới hạn bytes; coi là untrusted; không dùng làm identity. |
| User input | Secret, PII, markup, control chars, payload dài | Mặc định không log raw; nếu cần excerpt, redact và truncate. |
| Identifier | Có thể dùng để correlation và authorization | Validate grammar/length; không truncate gây collision. |
| Header | Cookie, Authorization, API key và header tùy ý | Allowlist header cần thiết; redact secret; giới hạn tổng và từng value. |
| Validation errors | Nhiều lỗi, field name/value lớn | Giới hạn số lỗi, field path và reason code; không ghi raw value mặc định. |
| Stack trace | Nhiều dòng, path/source detail và cause chain | Chỉ log nội bộ; giới hạn line/depth/bytes và quyền truy cập. |

Không ghi toàn bộ request headers để thuận tiện debug. Thường chỉ cần method, route template, status, request ID, content length và một số header allowlist đã được redact.

## 9. Log event budget và fallback

Toàn event cần có ngân sách sau serialization. Ví dụ policy minh họa:

| Thành phần | Ngân sách ví dụ |
| --- | ---: |
| Message | 2 KiB |
| String field thông thường | 1 KiB |
| Error stack | 8 KiB |
| Field count | 40 |
| Array field | 20 phần tử |
| Object depth | 4 cấp |
| Toàn event | 16 KiB |

Các con số chỉ là ví dụ. Event cap phải nhỏ hơn hoặc bằng giới hạn an toàn của logger/transport/collector và có headroom cho timestamp, level, service metadata và JSON escaping.

### 9.1. Compact fallback event

Nếu event sau serialization vượt cap:

- Bỏ các field optional theo thứ tự ưu tiên.
- Truncate field tự do theo byte cap và đánh dấu.
- Giới hạn array/object trước khi serialize.
- Nếu vẫn vượt cap, phát một fallback event nhỏ với event type, request ID, severity và reason code.
- Không retry vô hạn bằng cách gửi event đầy đủ qua một queue khác.

Fallback cần được đo bằng metric để biết schema hoặc producer đang phát quá nhiều dữ liệu. Không âm thầm bỏ toàn bộ event vì điều đó làm mất khả năng giám sát.

### 9.2. Log pipeline cũng cần giới hạn

Ứng dụng cần giới hạn event, nhưng collector và backend cũng phải có:

- Maximum line/event bytes.
- Maximum nested depth, field count và array length.
- Queue capacity, backpressure và drop policy.
- Per-service/per-tenant ingest rate hoặc byte quota.
- Retention và index policy.
- Dead-letter hoặc quarantine cho record không parse được.

Không để một service gửi event quá lớn làm nghẽn pipeline dùng chung cho audit hoặc security alerts.

## 10. Logging quan trọng và logging best-effort

Không phải mọi log có cùng yêu cầu độ tin cậy:

- **Diagnostic/application log**: thường best-effort; lỗi ghi log không nên làm request nghiệp vụ thất bại, nhưng phải có metric cho dropped events.
- **Security telemetry**: cần đảm bảo event quan trọng được gửi tới pipeline được bảo vệ, có queue/retry và alert khi mất dữ liệu.
- **Audit record**: có thể là một phần của transaction hoặc yêu cầu tuân thủ; cần thiết kế durability, integrity, ordering và failure semantics riêng.

Không dùng giới hạn message như lý do bỏ audit event bắt buộc. Với audit, schema nên nhỏ, cố định và có field bắt buộc; payload dài được tham chiếu qua evidence store có kiểm soát. Nếu không thể ghi audit record bắt buộc, hệ thống cần chính sách fail-closed hoặc tạm dừng thao tác nhạy cảm tùy nghiệp vụ.

## 11. Ví dụ triển khai

### 11.1. Chuẩn hóa field text và truncate UTF-8

```ts
const encoder = new TextEncoder();

function normalizeLogText(value: string, maxBytes: number) {
  // Neutralize control characters for a single-line log field.
  const normalized = value.replace(/[\u0000-\u001F\u007F-\u009F\u2028\u2029]/gu, " ");
  const truncated = truncateUtf8(normalized, maxBytes);
  return {
    value: truncated,
    truncated: truncated !== normalized,
    originalBytes: encoder.encode(normalized).length
  };
}
```

Ví dụ này dành cho một field text đơn dòng. Nếu dùng JSON structured logging, serializer vẫn phải escape ký tự theo JSON; bước neutralization là lớp bổ sung cho log viewer/terminal. Không áp dụng helper này cho identifier hoặc field có grammar riêng; những field đó cần validate và từ chối giá trị sai.

Để tránh xử lý một string cực lớn trong helper, giới hạn request/input trước đó và cân nhắc hàm đo/truncate streaming hoặc helper đã tối ưu. `originalBytes` ở ví dụ được tính trên giá trị đã normalize; nếu cần số byte ban đầu, tính trước normalization nhưng không giữ raw value trong log.

### 11.2. Structured event với field budget

```ts
const message = normalizeLogText(errorSummary, 2048);
const userAgent = normalizeLogText(request.headers["user-agent"] ?? "", 512);

logger.warn({
  event: "request_validation_failed",
  requestId: validatedRequestId,
  reason: "invalid_payload",
  message: message.value,
  messageTruncated: message.truncated,
  messageBytes: message.originalBytes,
  userAgent: userAgent.value,
  userAgentTruncated: userAgent.truncated
}, "Request validation failed");
```

Ví dụ không ghi request body hoặc Authorization/Cookie header. `errorSummary` phải được tạo từ reason code hoặc dữ liệu đã redact; không lấy trực tiếp exception message tùy ý. Logger/transport vẫn cần event-level cap sau serialization.

### 11.3. Giới hạn số lỗi validation

```ts
const MAX_ERRORS = 20;
const errors = validationResult.errors.slice(0, MAX_ERRORS).map(error => ({
  field: truncateUtf8(validateFieldPath(error.path), 128),
  reason: mapValidationReason(error.code)
}));

logger.info({
  event: "request_validation_failed",
  errorCount: validationResult.errors.length,
  errors,
  errorsTruncated: validationResult.errors.length > MAX_ERRORS
}, "Request rejected by validation");
```

`validateFieldPath` và `mapValidationReason` là helper minh họa; field path phải được giới hạn và không chứa raw value. Ghi tổng số lỗi và cờ truncation giúp biết danh sách đã bị rút gọn mà không log mọi input.

## 12. Kiểm thử giới hạn độ dài và field

Test phải xác minh cả nội dung sau xử lý và kích thước event cuối cùng. Một số trường hợp cần có:

| Test input | Kỳ vọng |
| --- | --- |
| String ASCII đúng giới hạn | Giữ nguyên. |
| String dài hơn giới hạn một byte | Truncate theo policy, đánh dấu rõ. |
| Tiếng Việt nhiều byte UTF-8 | Không vượt byte cap, không hỏng ký tự. |
| Emoji ngoài BMP | Không tạo lone surrogate hoặc ký tự thay thế do cắt sai. |
| Grapheme gồm base + combining mark | Hành vi cắt được xác định; nếu cần UX, không cắt giữa grapheme. |
| CR/LF, NUL, tab và ANSI escape | Không tạo record giả hoặc phá terminal format. |
| String chứa token/secret | Secret bị loại/redact trước truncation. |
| Array có hàng nghìn item | Giới hạn số item và đánh dấu phần bị bỏ. |
| Object lồng rất sâu/circular | Không gây stack overflow hoặc serializer hang. |
| Exception chain rất dài | Giới hạn depth, line count và stack bytes. |
| Event có nhiều field nhỏ | Event-level cap vẫn được áp dụng. |
| Field identifier vượt độ dài | Validate/reject/omit, không truncate tạo collision. |

### 12.1. Test byte boundary

Với mỗi field cap, kiểm tra:

- Kích thước bằng đúng cap.
- Kích thước cap + 1 byte.
- Ký tự cuối cần 2, 3 hoặc 4 byte UTF-8.
- Suffix truncation có nằm trong ngân sách không.
- Serializer JSON có tăng kích thước do escaping hay không.
- Tổng event sau serialization vẫn dưới event cap.

Không chỉ kiểm tra `string.length`; dùng byte count của UTF-8 output thực tế. Nếu log collector nhận compressed payload, vẫn phải giới hạn event logical bytes trước compression vì một event nhỏ sau nén có thể giải nén thành dữ liệu lớn.

### 12.2. Test log injection

Đưa canary có CR/LF, tab, NUL, ANSI escape và Unicode line separator vào các field untrusted. Sau khi log và ingest:

- Một event đầu vào vẫn tương ứng một record logic.
- Không xuất hiện event giả với severity/event name do input tạo.
- JSON parser đọc được record.
- Terminal viewer không bị đổi màu/ghi đè nội dung ngoài policy.
- Field vẫn có thể tìm kiếm đúng sau normalization.

### 12.3. Test redaction và failure path

- Secret ở đầu, giữa và cuối field đều bị loại/redact trước truncate.
- Secret bị chia qua ranh giới cap không lọt qua.
- Logger lỗi hoặc queue đầy không làm mất audit event bắt buộc mà không có cảnh báo.
- Diagnostic log có thể drop theo policy nhưng dropped counter tăng.
- Event fallback vẫn giữ request ID, event code và outcome.
- Log không chứa raw request body, cookie, authorization header hoặc file bytes.

## 13. Giám sát và vận hành

Theo dõi các metric hữu hạn:

- Số event bị truncate và tỷ lệ theo event type/field.
- Số event bị compact fallback hoặc drop.
- Event bytes p50/p95/p99 và tỷ lệ vượt cap.
- Số field/array item bị loại.
- Queue depth, ingestion latency và collector parse failures.
- Redaction count theo rule code, không theo raw secret.
- Audit write failures và security telemetry delivery failures.

Không dùng raw field value làm metric label. Dùng event type, service, severity, reason code và policy version có cardinality giới hạn.

Nếu một field thường xuyên bị truncate, xem lại schema: có thể đang log sai dữ liệu, dùng message thay cho code hoặc ghi cả object. Không tự tăng giới hạn mà chưa đánh giá tác động tới storage, queue và downstream.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Chỉ giới hạn toàn event | Một field có thể chiếm hết ngân sách và làm mất field quan trọng. | Đặt per-field và event-level cap. |
| Chỉ giới hạn từng field | Hàng nghìn field nhỏ vẫn tạo event rất lớn. | Giới hạn field count, arrays, depth và event bytes. |
| Dùng `string.length` làm byte limit | Unicode UTF-8 có thể vượt ngân sách hoặc bị cắt sai. | Đo byte sau UTF-8 encoding. |
| Cắt chuỗi theo UTF-16 index | Có thể tách surrogate pair hoặc grapheme. | Truncate theo UTF-8 boundary/code point; cân nhắc grapheme. |
| Truncate trước redaction | Secret bị cắt có thể không còn khớp rule redaction. | Loại/redact trước, truncate sau. |
| Serialize toàn request/error object | Log quá lớn và lộ token, cookie, body hoặc dữ liệu nội bộ. | Tạo event DTO theo allowlist. |
| Cắt raw JSON string sau serialization | JSON có thể không hợp lệ và collector từ chối event. | Giới hạn field trước serialize, compact fallback theo schema. |
| Chỉ bỏ LF mà giữ CR/control chars | Log injection hoặc terminal manipulation vẫn có thể xảy ra. | Structured serialization và neutralize control characters. |
| Truncate identifier | Hai ID khác nhau có thể thành cùng prefix. | Validate/reject identifier sai; không cắt tùy tiện. |
| Log stack trace vô hạn | Queue/index/storage bị quá tải và có thể lộ path/secret. | Giới hạn bytes, lines, depth và quyền truy cập. |
| Tăng message cap để giữ evidence | Tăng rủi ro DoS và chi phí toàn pipeline. | Evidence store riêng, log chỉ giữ reference. |
| Bỏ log khi vượt cap mà không metric | Mất khả năng quan sát âm thầm. | Fallback event nhỏ và dropped/truncated metrics. |

## 15. Checklist review

- [ ] Mỗi event dùng schema/field allowlist và message template ngắn.
- [ ] Có per-field byte limit, event byte limit, field count, array count và object depth limit.
- [ ] Byte cap được đo trên UTF-8 output thực tế, không dùng số ký tự làm đại diện.
- [ ] Request/parser có giới hạn trước khi logging; không đợi log truncation để kiểm soát input lớn.
- [ ] Secret và PII không cần thiết bị loại bỏ hoặc redact trước khi truncate.
- [ ] Truncation giữ Unicode hợp lệ, có marker/metadata và không áp dụng tùy tiện cho identifier.
- [ ] Control characters, CR/LF, ANSI escape và line separator được xử lý theo log format.
- [ ] Structured logger serializer được dùng; không tự nối JSON hoặc log record.
- [ ] Không serialize nguyên request, session, ORM entity, file buffer hoặc exception object.
- [ ] Stack trace/cause chain có giới hạn bytes, lines, depth và quyền truy cập.
- [ ] Event cap có headroom cho JSON escaping và metadata; compact fallback giữ field bắt buộc.
- [ ] Audit event quan trọng có durability/failure policy riêng; diagnostic logs có drop metrics.
- [ ] Collector, queue và index cũng có event size, depth, field count, rate và storage limits.
- [ ] Có test UTF-8 boundary, control characters, redaction order, large arrays, deep objects và event cap.
- [ ] Metrics không dùng raw user input làm label; log retention và access được kiểm soát.

## Kết luận

Giới hạn độ dài message và field giúp log giữ được cấu trúc, chi phí dự đoán được và khả năng điều tra ngay cả khi dữ liệu đầu vào do attacker kiểm soát. Hãy dùng structured logging với schema allowlist, giới hạn từng field cùng tổng event, đo byte UTF-8 thay vì chỉ đếm ký tự, và giới hạn cả arrays, object depth, stack trace cùng tốc độ phát log. Loại bỏ hoặc redact secret trước khi neutralize control characters và truncate; đánh dấu rõ phần bị cắt, không truncate identifier và không cắt JSON tùy tiện sau serialization. Với bằng chứng dài hoặc audit bắt buộc, dùng kho lưu riêng và quy trình durability phù hợp thay vì nới vô hạn giới hạn log vận hành.
