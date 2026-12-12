# Validate message schema trước khi xử lý

Một message đi vào ứng dụng qua queue, webhook, API nội bộ hay luồng tích hợp vẫn là dữ liệu không tin cậy. Message có thể được gửi bởi một producer bị xâm nhập, một phiên bản dịch vụ cũ, một đối tác cấu hình sai hoặc một tác nhân cố tình tạo payload bất thường. Nếu consumer đọc trực tiếp các trường rồi thực hiện nghiệp vụ, dữ liệu sai cấu trúc có thể làm hỏng trạng thái, vượt qua kiểm tra quyền, kích hoạt injection hoặc khiến dịch vụ tiêu thụ quá nhiều tài nguyên.

Validate schema trước khi xử lý nghĩa là kiểm tra message có đúng hợp đồng đã công bố hay không trước khi dùng dữ liệu đó để gọi nghiệp vụ hoặc tạo tác dụng phụ. Hợp đồng cần quy định rõ loại message, phiên bản, trường bắt buộc, kiểu dữ liệu, giới hạn độ dài và số lượng, tập giá trị được phép cũng như cấu trúc của các object lồng nhau. Đây là một ranh giới bảo mật của ứng dụng, không chỉ là bước kiểm tra chất lượng dữ liệu.

Schema validation không chứng minh message đến từ người gửi hợp lệ, người gửi có quyền thực hiện hành động, hay nội dung đã an toàn khi hiển thị trong HTML. Những việc đó cần kiểm tra riêng. Một message hợp schema vẫn có thể chứa một mã hóa đơn không tồn tại, tham chiếu tài nguyên của tenant khác hoặc văn bản độc hại được thiết kế để tấn công hệ thống nhận tiếp theo.

## 1. Đặt schema validation đúng vị trí trong luồng xử lý

Một consumer an toàn nên đi qua các bước có ranh giới rõ ràng:

1. Xác thực kênh nhận và danh tính producer bằng cơ chế của hệ thống truyền tin, chẳng hạn TLS/mTLS, credential của broker hoặc chữ ký webhook.
2. Kiểm tra metadata truyền tải, content type và giới hạn kích thước message trước khi phân tích nội dung. Nếu có nén, giới hạn cả kích thước sau giải nén.
3. Giải mã đúng encoding được hỗ trợ, thường là UTF-8, rồi parse cú pháp JSON hoặc định dạng đã thỏa thuận.
4. Validate cấu trúc và kiểu dữ liệu theo schema gắn với loại message và phiên bản của nó.
5. Kiểm tra quy tắc nghiệp vụ, tính hợp lệ của tham chiếu và quyền của producer đối với hành động được yêu cầu.
6. Xử lý idempotency, thực hiện nghiệp vụ trong transaction phù hợp, sau đó mới acknowledge message.

```mermaid
flowchart TD
    A[Nhận message] --> B[Xác thực kênh và giới hạn byte]
    B --> C[Giải mã và parse]
    C --> D[Validate schema và version]
    D --> E[Kiểm tra nghiệp vụ và quyền]
    E --> F[Idempotency và transaction]
    F --> G[Acknowledge]
    B -->|Không hợp lệ| X[Quarantine hoặc DLQ]
    C -->|Lỗi encoding hoặc cú pháp| X
    D -->|Sai schema hoặc version| X
    E -->|Không đủ điều kiện hoặc quyền| X
```

Không thực hiện cập nhật cơ sở dữ liệu, gửi email, gọi dịch vụ thanh toán hay phát message tiếp theo trước khi message vượt qua các bước kiểm tra cần thiết. Nếu một message không hợp lệ được retry vô hạn, nó có thể trở thành poison message và làm nghẽn partition hoặc hàng đợi. Hãy phân loại lỗi: lỗi dữ liệu/schema thường là lỗi không thể tự khắc phục bằng retry, nên được cách ly hoặc đưa vào dead-letter queue (DLQ) theo chính sách; lỗi hạ tầng tạm thời có thể retry với backoff và giới hạn số lần.

## 2. Thiết kế hợp đồng message rõ ràng và có phiên bản

Một event nên có envelope ổn định để consumer biết đang nhận loại dữ liệu nào. Ví dụ:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_7f2c91",
  "type": "invoice.created",
  "occurredAt": "2026-12-12T09:30:00Z",
  "payload": {
    "invoiceId": "inv_4821",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

Trong hợp đồng này, `schemaVersion` chọn phiên bản schema, `eventId` hỗ trợ nhận diện và chống xử lý lặp, `type` xác định ý nghĩa event, `occurredAt` là thời điểm theo định dạng đã thống nhất, còn `payload` chứa dữ liệu nghiệp vụ. Tên trường và ý nghĩa của chúng phải nhất quán giữa producer và consumer. Không dùng một trường chung chung như `data` để chứa nhiều hình dạng payload không liên quan mà không có discriminator rõ ràng.

Schema nên xác định tối thiểu các quy tắc sau:

- Trường bắt buộc và trường tùy chọn. Phân biệt rõ trường bị thiếu với trường có giá trị `null`; hai trạng thái này chỉ tương đương nếu hợp đồng quy định như vậy.
- Kiểu dữ liệu chính xác: string, integer, boolean, array, object. Tránh nhận một giá trị lúc là số, lúc là chuỗi chỉ vì thư viện có thể tự chuyển đổi.
- Miền giá trị: `const` hoặc `enum` cho loại event, trạng thái và mã tiền tệ; `minimum`, `maximum`, `minLength`, `maxLength` và `maxItems` cho giới hạn.
- Cấu trúc lồng nhau và chính sách với thuộc tính không được khai báo. Với message có tác động bảo mật hoặc tài chính, schema đóng thường phù hợp: từ chối trường ngoài hợp đồng.
- Quy tắc định dạng có ý nghĩa, ví dụ timestamp theo RFC 3339, cùng giới hạn kích thước tổng thể của message.

Ví dụ dưới đây mô tả hợp đồng cho event `invoice.created` bằng JSON Schema 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["schemaVersion", "eventId", "type", "occurredAt", "payload"],
  "properties": {
    "schemaVersion": { "const": 1 },
    "eventId": {
      "type": "string",
      "pattern": "^evt_[A-Za-z0-9_-]{1,64}$"
    },
    "type": { "const": "invoice.created" },
    "occurredAt": {
      "type": "string",
      "format": "date-time",
      "maxLength": 40
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": ["invoiceId", "amountMinor", "currency"],
      "properties": {
        "invoiceId": {
          "type": "string",
          "pattern": "^inv_[A-Za-z0-9_-]{1,64}$"
        },
        "amountMinor": {
          "type": "integer",
          "minimum": 0,
          "maximum": 1000000000000
        },
        "currency": { "enum": ["VND", "USD"] }
      }
    }
  }
}
```

`additionalProperties: false` ở cả envelope và `payload` ngăn producer tự ý thêm trường mà consumer chưa hiểu. `amountMinor` biểu diễn số tiền theo đơn vị nhỏ nhất để tránh sai số số thực; giới hạn trên cũng giúp tránh nhận số quá lớn. Pattern của ID được neo ở cả đầu và cuối chuỗi, đồng thời giới hạn độ dài. Schema có `format: date-time` nên thư viện validate phải bật hỗ trợ format; không nên mặc định rằng mọi JSON Schema validator đều kiểm tra format theo cùng một cách.

Chỉ dùng schema cục bộ đã được kiểm soát phiên bản. Không tải `$ref` từ URL do message cung cấp hoặc cho phép payload chọn schema tùy ý; hành vi đó có thể mở đường cho truy cập mạng ngoài dự kiến, thay đổi hợp đồng trong lúc chạy hoặc tiêu thụ tài nguyên không kiểm soát.

## 3. Giới hạn và parse dữ liệu trước khi validate schema

Schema chỉ có thể kiểm tra object sau khi parser đã tạo ra nó. Vì vậy, trước `JSON.parse`, ứng dụng vẫn phải giới hạn dữ liệu thô. Một message có thể rất lớn, bị nén với tỷ lệ bất thường, chứa encoding sai hoặc có cấu trúc lồng nhau sâu. Chỉ đặt `maxLength` trong schema không bảo vệ được bước đọc và parse toàn bộ byte đầu vào.

Với JSON qua queue hoặc webhook, hãy thống nhất `Content-Type` và charset được hỗ trợ, giới hạn byte trước khi parse, từ chối encoding không hợp lệ và bắt lỗi cú pháp. Nếu cho phép nén, áp dụng giới hạn cho cả dữ liệu nén lẫn dữ liệu sau giải nén. Với parser hoặc định dạng hỗ trợ cấu trúc lồng nhau phức tạp, cần thêm giới hạn độ sâu và số phần tử. Không tự đoán encoding hoặc âm thầm thay ký tự lỗi bằng ký tự thay thế.

Một chi tiết dễ bỏ qua là JSON cho phép parser phổ biến xử lý object có khóa trùng lặp theo quy tắc riêng; `JSON.parse` của JavaScript giữ giá trị xuất hiện sau cùng. JSON Schema kiểm tra object sau parse nên không phát hiện được khóa trùng trong byte gốc. Nếu chữ ký, chính sách hoặc nhiều implementation khác nhau phụ thuộc vào cách diễn giải duy nhất, hãy dùng parser có khả năng từ chối duplicate keys hoặc một định dạng canonical được quy định rõ.

## 4. Ví dụ validate trước khi consumer dùng message

Ví dụ Node.js dưới đây dùng Ajv với JSON Schema 2020-12. Schema được biên dịch một lần khi khởi động dịch vụ; mỗi message chỉ cần chạy hàm validate đã biên dịch. `ajv-formats` cung cấp kiểm tra định dạng `date-time`.

```javascript
import { TextDecoder } from "node:util";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

const MAX_MESSAGE_BYTES = 64 * 1024;

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  removeAdditional: false,
  useDefaults: false,
  ownProperties: true
});
addFormats(ajv);

const invoiceCreatedSchema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  type: "object",
  additionalProperties: false,
  required: ["schemaVersion", "eventId", "type", "occurredAt", "payload"],
  properties: {
    schemaVersion: { const: 1 },
    eventId: { type: "string", pattern: "^evt_[A-Za-z0-9_-]{1,64}$" },
    type: { const: "invoice.created" },
    occurredAt: { type: "string", format: "date-time", maxLength: 40 },
    payload: {
      type: "object",
      additionalProperties: false,
      required: ["invoiceId", "amountMinor", "currency"],
      properties: {
        invoiceId: { type: "string", pattern: "^inv_[A-Za-z0-9_-]{1,64}$" },
        amountMinor: {
          type: "integer",
          minimum: 0,
          maximum: 1000000000000
        },
        currency: { enum: ["VND", "USD"] }
      }
    }
  }
};

const validateInvoiceCreated = ajv.compile(invoiceCreatedSchema);

export function decodeAndValidateMessage(rawBody) {
  if (!(rawBody instanceof Uint8Array)) {
    return { ok: false, reason: "invalid_body_type" };
  }

  if (rawBody.byteLength > MAX_MESSAGE_BYTES) {
    return { ok: false, reason: "message_too_large" };
  }

  let jsonText;
  try {
    jsonText = new TextDecoder("utf-8", { fatal: true }).decode(rawBody);
  } catch {
    return { ok: false, reason: "invalid_utf8" };
  }

  let message;
  try {
    message = JSON.parse(jsonText);
  } catch {
    return { ok: false, reason: "invalid_json" };
  }

  if (!validateInvoiceCreated(message)) {
    const firstError = validateInvoiceCreated.errors?.[0];
    return {
      ok: false,
      reason: "schema_invalid",
      diagnostic: firstError
        ? { path: firstError.instancePath, rule: firstError.keyword }
        : undefined
    };
  }

  return { ok: true, value: message };
}
```

Các tùy chọn `coerceTypes: false`, `removeAdditional: false` và `useDefaults: false` giữ cho bước validate không âm thầm sửa message. Nếu consumer tự chuyển chuỗi `"125000"` thành số, xóa trường lạ hoặc tự thêm giá trị mặc định, producer và consumer có thể hiểu khác nhau về message đã được chấp nhận. Hãy yêu cầu producer gửi đúng hợp đồng; nếu cần chuyển đổi phiên bản, thực hiện bằng một bước migration riêng, có kiểm soát và có thể kiểm thử.

Sau khi hàm trả `ok: true`, consumer vẫn cần kiểm tra producer được phép phát loại event này, tham chiếu hóa đơn có thuộc tenant hiện tại không, và `eventId` đã được xử lý chưa. Danh tính producer và ngữ cảnh tenant phải đến từ kênh đã xác thực hoặc cấu hình đáng tin cậy, không lấy quyền từ một trường `tenantId` tùy ý trong payload. Dùng `eventId` hoặc khóa idempotency phù hợp để một message được gửi lại không tạo giao dịch hay tác dụng phụ lần thứ hai.

Chỉ đưa các trường đã được xác thực vào đối tượng nghiệp vụ mà ứng dụng tự xây dựng. Tránh merge đệ quy object không tin cậy vào cấu hình, session hoặc object đặc quyền; tránh dùng dữ liệu message làm tên thuộc tính, đường dẫn file, câu lệnh shell hay câu truy vấn được ghép chuỗi. Schema giảm bề mặt dữ liệu đầu vào, còn cách sử dụng dữ liệu vẫn phải an toàn.

## 5. Phân biệt schema validation với các kiểm soát dữ liệu khác

Các kiểm soát thường xuất hiện cùng nhau nhưng giải quyết những vấn đề khác nhau:

| Kiểm soát | Câu hỏi cần trả lời | Ví dụ với message |
|---|---|---|
| Parse | Byte đầu vào có đúng cú pháp và encoding đã thỏa thuận không? | UTF-8 hợp lệ và JSON parse được. |
| Input/schema validation | Dữ liệu có đúng cấu trúc, kiểu, miền giá trị và giới hạn không? | `amountMinor` là integer trong miền cho phép; `payload` có đủ trường. |
| Canonicalization | Có cần đưa các biểu diễn tương đương về một dạng chuẩn đã định nghĩa không? | Chuẩn hóa mã định danh hoặc timestamp theo quy ước nghiệp vụ trước khi so sánh. |
| Semantic/business validation | Giá trị có hợp lệ trong trạng thái và ngữ cảnh nghiệp vụ hiện tại không? | Hóa đơn tồn tại, chưa bị hủy và thuộc đúng tenant. |
| Authentication/authorization | Ai gửi message và danh tính đó có quyền thực hiện hành động không? | Producer của dịch vụ billing được phép phát `invoice.created`. |
| Sanitization | Có cần loại bỏ hoặc biến đổi nội dung theo một chính sách cụ thể không? | Loại bỏ metadata không được phép trong một trường văn bản tự do theo quy tắc nghiệp vụ. |
| Output encoding | Dữ liệu sẽ được biểu diễn an toàn trong ngữ cảnh đích như thế nào? | Encode khi hiển thị HTML; encode thành phần URL; serialize đúng JSON. |

Schema validation không thay thế canonicalization, sanitization hay output encoding. Không có một hàm “sanitize mọi thứ” dùng an toàn cho HTML, JavaScript, URL, SQL và shell cùng lúc. Nếu message chứa văn bản được hiển thị trong trang web, consumer phải encode theo đúng ngữ cảnh tại điểm render. `JSON.stringify` tạo biểu diễn JSON hợp lệ nhưng không tự biến chuỗi thành HTML an toàn. Nếu message cung cấp tên file hoặc lệnh, hãy thiết kế giao diện nhận ID/enum đã allowlist thay vì cho phép truyền đường dẫn hay câu lệnh tùy ý.

Canonicalization cũng cần quy tắc rõ ràng. Không tự ý trim, đổi chữ hoa/thường hoặc chuẩn hóa Unicode cho mọi trường; thao tác đó có thể làm thay đổi ID, chữ ký hoặc ý nghĩa dữ liệu. Với webhook có chữ ký trên raw body, xác minh chữ ký theo đúng byte và thuật toán mà nhà cung cấp quy định trước khi parse hoặc biến đổi nội dung. Nếu giao thức ký trên canonical JSON, producer và consumer phải dùng cùng một chuẩn canonicalization đã được chỉ định.

Với message tham chiếu tệp, schema nên nhận một `objectId` hoặc mã tham chiếu do hệ thống cấp, cùng các metadata có giới hạn như kích thước khai báo và loại nội dung dự kiến. Không chấp nhận đường dẫn filesystem tùy ý. Dịch vụ lưu trữ vẫn phải kiểm tra quyền truy cập, kích thước thực, nội dung thực tế và quét tệp theo chính sách; `mediaType` do producer khai báo không chứng minh byte của tệp có loại đó.

## 6. Quản lý lỗi, DLQ và log an toàn

Phân loại lỗi giúp consumer phục hồi đúng cách và tránh biến dữ liệu độc hại thành sự cố kéo dài:

- Sai encoding, JSON hỏng, message vượt giới hạn, thiếu trường bắt buộc, sai kiểu hoặc schema version không hỗ trợ: xem là lỗi message; từ chối hoặc cách ly theo chính sách, không retry vô hạn.
- Producer không có quyền phát event hoặc tham chiếu không hợp lệ: từ chối xử lý, ghi nhận sự kiện bảo mật phù hợp và cách ly nếu cần điều tra.
- Database tạm thời không sẵn sàng hoặc dịch vụ phụ thuộc timeout: retry có backoff, giới hạn số lần và bảo đảm idempotency.
- Lỗi không xác định: áp dụng giới hạn retry, cảnh báo và chuyển sang quy trình xử lý lỗi có kiểm soát; không bỏ qua lỗi rồi acknowledge như thể nghiệp vụ đã thành công.

Chỉ acknowledge message lỗi sau khi thông tin cần thiết đã được ghi bền vững vào nơi cách ly/DLQ theo chính sách. Nếu không thể ghi DLQ, cần giữ khả năng retry hoặc dừng luồng phù hợp; acknowledge sớm có thể làm mất message. Với message hợp lệ, acknowledge sau khi transaction nghiệp vụ và dấu idempotency đã được commit theo thiết kế.

Log nên ghi mã message do broker cấp, loại event nếu đã xác thực, phiên bản schema, consumer, mã lỗi và thời điểm. Không ghi toàn bộ raw payload, token, thông tin cá nhân, bí mật hoặc giá trị trường nhạy cảm vào log. Chẩn đoán từ validator cần được giới hạn và lọc; không trả stack trace, schema nội bộ hoặc chi tiết triển khai cho producer bên ngoài. Nếu DLQ cần lưu raw message để điều tra, giới hạn quyền truy cập, mã hóa, đặt thời hạn lưu và có quy trình xóa phù hợp.

Theo dõi số lượng message bị từ chối theo loại lỗi, schema version và consumer để phát hiện producer lệch hợp đồng hoặc hoạt động bất thường. Tránh dùng event ID, email hay giá trị do người gửi kiểm soát làm nhãn metric có cardinality cao. Cảnh báo khi tỷ lệ lỗi tăng đột ngột hoặc DLQ tích tụ vượt ngưỡng.

## 7. Tiến hóa schema mà không làm suy yếu kiểm soát

Schema là hợp đồng giữa các dịch vụ có thể được triển khai ở thời điểm khác nhau. Cần có chính sách tương thích được thống nhất giữa producer, consumer và nhóm vận hành:

- Tăng phiên bản khi thay đổi có thể làm consumer cũ diễn giải sai dữ liệu, đổi ý nghĩa trường hoặc thay đổi kiểu/miền giá trị theo cách không tương thích.
- Chỉ thêm trường tùy chọn vào phiên bản hiện tại khi chính sách tương thích cho phép và tất cả consumer liên quan xử lý được trường đó. Với schema đóng dùng `additionalProperties: false`, việc thêm trường thường cần phối hợp phát hành hoặc một version mới.
- Không đổi ý nghĩa của trường cũ trong cùng một version. Nếu cần chuyển đổi, phát hành schema mới và duy trì consumer tương thích trong khoảng thời gian chuyển tiếp đã định.
- Từ chối version chưa được hỗ trợ theo hành vi rõ ràng; không tự chọn schema gần giống hoặc bỏ qua bước validate.
- Nếu cần extension, tạo một vùng `extensions` riêng với quy tắc về tên khóa, kiểu, kích thước và số lượng. Không mở toàn bộ envelope cho các thuộc tính tùy ý chỉ để thuận tiện mở rộng.

Có thể dùng schema registry để lưu schema bất biến theo version, kiểm tra tương thích khi CI/CD đăng ký schema mới và giúp producer/consumer tham chiếu cùng một hợp đồng. Registry phải được bảo vệ bằng quyền truy cập; consumer nên pin hoặc tải schema đã xác minh theo version, không để payload tự quyết định URL của schema.

## 8. Kiểm thử ranh giới message

Kiểm thử cần chứng minh cả message hợp lệ được xử lý đúng lẫn message sai không tạo tác dụng phụ. Một bộ kiểm thử thực tế nên bao gồm:

- Message hợp lệ với từng version còn được hỗ trợ.
- Thiếu từng trường bắt buộc; trường `null` ở nơi chỉ chấp nhận string hoặc integer; sai kiểu và giá trị ngoài enum.
- Thuộc tính không khai báo ở envelope và object lồng nhau; chuỗi quá dài, mảng quá nhiều phần tử, số âm hoặc số vượt giới hạn.
- Timestamp sai định dạng, schema version không biết, loại event không khớp schema và payload là `null`, array hoặc primitive thay vì object.
- Byte UTF-8 sai, JSON hỏng, body vượt giới hạn, payload nén có kích thước sau giải nén quá lớn và cấu trúc lồng nhau vượt giới hạn parser.
- Khóa JSON trùng lặp nếu giao thức yêu cầu từ chối chúng; kiểm tra chữ ký trên đúng raw body nếu message có chữ ký.
- Message gửi lặp, producer sai quyền, tham chiếu tài nguyên của tenant khác và lỗi phụ thuộc xảy ra giữa transaction.

Với mọi trường hợp bị từ chối, xác nhận rằng không có bản ghi nghiệp vụ, thanh toán, thông báo hay event tiếp theo nào được tạo. Kiểm thử hợp đồng giữa producer và consumer giúp phát hiện thay đổi schema trước khi triển khai. Có thể bổ sung fuzz test cho parser và validator ở ranh giới nhận dữ liệu để tìm các trường hợp bất thường mà fixture thủ công bỏ sót.

## Checklist trước khi đưa consumer vào vận hành

- [ ] Xác định producer, loại event, schema version và encoding được hỗ trợ.
- [ ] Giới hạn byte, kích thước sau giải nén, độ sâu và số lượng phần tử phù hợp với năng lực dịch vụ.
- [ ] Parse có bắt lỗi; schema kiểm tra trường bắt buộc, kiểu, miền giá trị, trường lạ và object lồng nhau.
- [ ] Validator không tự ép kiểu, xóa trường hoặc thêm mặc định ngoài ý muốn.
- [ ] Kiểm tra nghiệp vụ, danh tính producer, quyền tenant và idempotency sau khi message qua schema.
- [ ] Message sai được cách ly có kiểm soát; lỗi tạm thời có retry giới hạn; acknowledge đúng thời điểm.
- [ ] Log và DLQ không làm lộ bí mật hoặc dữ liệu cá nhân ngoài chính sách.
- [ ] Dữ liệu được encode theo ngữ cảnh khi xuất sang HTML, JavaScript, URL, JSON, SQL hoặc shell.
- [ ] Có kiểm thử hợp đồng và quy trình phát hành schema version.

Một consumer chỉ nên chuyển message sang bước nghiệp vụ khi nó đã vượt qua kiểm tra truyền tải, parse, schema, ngữ nghĩa và quyền tương ứng. Giữ các bước này độc lập giúp xác định rõ lỗi nằm ở đâu, giảm nguy cơ injection và ngăn dữ liệu sai định dạng tạo tác dụng phụ trong hệ thống.
