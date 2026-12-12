# Test payload quá lớn, quá sâu và malformed

Payload đầu vào không chỉ nguy hiểm vì chứa giá trị sai. Một request có thể đúng định dạng nhưng quá lớn, lồng quá sâu, chứa quá nhiều phần tử hoặc buộc parser tiêu thụ CPU và bộ nhớ vượt mức dự kiến. Payload malformed cũng có thể làm các tầng proxy, framework và ứng dụng diễn giải cùng dữ liệu theo những cách khác nhau.

Kiểm thử input cần chứng minh ứng dụng xử lý an toàn cả ba nhóm: payload vượt giới hạn kích thước, payload có cấu trúc quá sâu/phức tạp và payload sai cú pháp/encoding. Mục tiêu là từ chối sớm, có giới hạn tài nguyên ở từng tầng, không tạo side effect khi parse thất bại và trả lỗi nhất quán. Việc kiểm tra schema sau khi parse không thay thế giới hạn ở parser, vì tài nguyên có thể đã bị tiêu thụ trong lúc parse.

## 1. Phân biệt ba nhóm payload cần kiểm thử

| Nhóm | Ví dụ | Rủi ro chính |
|---|---|---|
| Quá lớn | Body vượt byte limit, file quá lớn, field text rất dài | Cạn bộ nhớ, disk, băng thông hoặc connection |
| Quá sâu/quá phức tạp | Object lồng nhiều tầng, mảng lớn, quá nhiều node/part | Parser chậm, stack/resource exhaustion, validation tốn kém |
| Malformed | JSON/XML sai cú pháp, UTF-8 lỗi, percent encoding sai, multipart thiếu boundary | Parser exception, parser differential, bypass validation hoặc lỗi xử lý không nhất quán |

Ba nhóm có thể kết hợp. Một JSON body vừa lớn vừa lồng sâu; một multipart body có hàng nghìn part nhỏ; một XML document có cấu trúc hợp lệ nhưng làm parser mở rộng entity hoặc truy cập tài nguyên ngoài. Test nên kiểm tra từng chiều riêng và một số tổ hợp đại diện.

## 2. Xác định giới hạn ở từng ranh giới

Không có một `max body size` duy nhất bảo vệ toàn bộ request pipeline. Một request đi qua nhiều tầng và mỗi tầng có tài nguyên, parser và semantics riêng:

1. CDN, load balancer hoặc reverse proxy nhận byte từ mạng.
2. HTTP server xử lý request line, header và body stream.
3. Middleware giải nén, decode charset hoặc chuyển đổi representation.
4. Body parser tạo object, field hoặc file part.
5. Schema validator kiểm tra kiểu, độ dài, độ sâu và quan hệ field.
6. Business logic gọi database, filesystem, queue hoặc service ngoài.

Đặt giới hạn phù hợp ở mỗi tầng. Proxy có thể chặn body tổng thể, nhưng không biết số field hoặc độ sâu JSON. Schema validator biết field length, nhưng chỉ chạy sau khi parser đã tạo cấu trúc. Multipart parser cần giới hạn riêng cho file, field, part và header của từng part.

Giới hạn nên dựa trên nhu cầu nghiệp vụ và đo đạc thực tế. Ví dụ, endpoint cập nhật profile có thể chỉ cần vài chục kilobyte; endpoint import tài liệu có thể cần giới hạn lớn hơn và xử lý streaming riêng. Không dùng một ngưỡng rất cao chung cho mọi route.

## 3. Đo kích thước bằng byte, không chỉ bằng ký tự

HTTP body được truyền dưới dạng byte. Số ký tự Unicode và số byte UTF-8 không giống nhau: một ký tự có thể chiếm nhiều byte. Vì vậy, giới hạn request body phải được áp dụng trên số byte nhận thực tế; giới hạn field theo số ký tự là một quy tắc bổ sung sau khi decode.

Ví dụ trong JavaScript:

~~~js
const value = 'Xin chào';
const characterCount = [...value].length;
const byteCount = Buffer.byteLength(value, 'utf8');
~~~

Không dựa duy nhất vào `Content-Length`: header có thể thiếu với request streaming/chunked, không đáng tin nếu có proxy trung gian hoặc không phản ánh kích thước sau giải nén. Server phải đếm byte thực tế khi đọc stream và dừng khi vượt giới hạn.

Nếu chấp nhận `Content-Encoding` như gzip hoặc br, cần giới hạn cả dữ liệu truyền vào và dữ liệu sau giải nén. Một body nén nhỏ có thể bung ra rất lớn. Giới hạn tỷ lệ nén, thời gian giải nén và tổng byte sau giải nén theo khả năng của stack; nếu endpoint không cần compressed request, có thể từ chối encoding đó.

## 4. Xác định ngân sách request theo endpoint

Một hợp đồng API nên nêu rõ các giới hạn có thể kiểm thử:

| Thành phần | Ví dụ giới hạn cần đặt |
|---|---|
| Request line và URL | Độ dài URL, số query parameter |
| Request headers | Tổng byte header, số header, độ dài từng value |
| Body tổng thể | Byte tối đa trước và sau giải nén |
| JSON | Byte, nesting depth, số object key, số array item, độ dài string |
| URL-encoded form | Byte, parameter count, key/value length, nesting nếu parser hỗ trợ |
| Multipart | Tổng byte, số part, file count, file size, field count/size, part header size |
| XML | Byte, depth, element/node count, attribute count, text size và entity policy |
| Xử lý sau parse | CPU/time budget, số truy vấn, số file và số side effect |

Giới hạn phải được kiểm tra ở cả request bình thường và request lỗi. Ví dụ body 64 KiB được chấp nhận nhưng 64 KiB + 1 byte phải bị từ chối; một field vừa đúng độ dài tối đa phải được xử lý nhất quán với field vượt giới hạn một ký tự hoặc một byte.

## 5. Kiểm thử payload quá lớn

Các ca kiểm thử cơ bản:

- Body rỗng, body nhỏ và body đúng bằng giới hạn.
- Body vượt giới hạn đúng một byte.
- Body lớn hơn nhiều lần giới hạn nhưng vẫn nằm trong mức an toàn của test environment.
- Body không có `Content-Length` hoặc được gửi theo chunked transfer.
- `Content-Length` khai báo không khớp số byte thực tế.
- Nhiều request đồng thời, mỗi request gần chạm giới hạn.
- Field text dài, tên field dài, array lớn và nhiều query parameter.
- File upload đúng giới hạn và vượt giới hạn.
- Body nén có kích thước sau giải nén vượt ngưỡng.

Không cần gửi payload cực lớn để chứng minh kiểm soát. Dùng kích thước ngay dưới, đúng bằng và ngay trên giới hạn; đo thời gian, memory và phản hồi. Test stress quy mô lớn nên chạy riêng trong môi trường kiểm soát để tránh làm ảnh hưởng hệ thống dùng chung.

Khi body vượt giới hạn, server nên dừng đọc/parse sớm theo khả năng framework, giải phóng stream/socket đúng cách và trả lỗi `413 Content Too Large`. Không lưu một phần payload như thể đó là request hợp lệ và không chạy business logic.

## 6. Cấu hình body parser có giới hạn

Ví dụ Express cho endpoint chỉ nhận JSON và không cần compressed request body:

~~~js
app.post(
  '/api/profile',
  express.json({
    type: 'application/json',
    limit: '64kb',
    strict: true,
    inflate: false
  }),
  (req, res) => {
    const input = validateProfile(req.body);
    return res.json(await updateProfile(input));
  }
);
~~~

Trong ví dụ, `limit` giới hạn body mà parser đọc; `inflate: false` từ chối body có content encoding cần giải nén. Nếu sản phẩm cần gzip/br, cấu hình hỗ trợ có chủ đích và xác minh giới hạn sau giải nén của đúng phiên bản middleware. Proxy vẫn cần giới hạn byte truyền vào và timeout.

`strict: true` trong Express JSON parser giới hạn JSON cấp cao nhất ở object hoặc array. Nó không giới hạn độ sâu, số key hoặc kích thước từng field. Những giới hạn đó phải được thực thi bằng parser hỗ trợ depth/token limits hoặc một bước kiểm tra phù hợp trước khi tạo cấu trúc lớn.

Không cài một parser global rộng cho mọi endpoint nếu có route nhận multipart, XML hoặc raw bytes. Chọn parser theo Content-Type của endpoint, từ chối media type không hỗ trợ và không fallback sang parser khác khi parse thất bại.

## 7. Kiểm thử độ sâu và độ phức tạp của JSON

JSON có thể hợp lệ về cú pháp nhưng vẫn có cấu trúc quá sâu hoặc quá lớn. Ví dụ một object lồng object nhiều tầng, array chứa rất nhiều item hoặc object có hàng chục nghìn key.

Các chiều cần kiểm thử:

- Maximum nesting depth của object và array.
- Tổng số node/token trong document.
- Số key trong một object và tổng số key.
- Số phần tử trong từng array và tổng số phần tử.
- Độ dài từng string và tổng độ dài string.
- Số và độ lớn của numeric value.
- Duplicate key và key không thuộc schema.

Giới hạn depth sau khi `JSON.parse` hoàn tất có thể hữu ích cho validation nghiệp vụ, nhưng không bảo vệ parser khỏi chi phí đã phát sinh trong lúc tạo object. Với dữ liệu không tin cậy, ưu tiên parser/tokenizer có thể dừng khi vượt depth, token count hoặc string length; kết hợp body byte limit để chặn trước.

Nếu dùng parser không hỗ trợ depth limit, cần cân nhắc thay parser hoặc dùng streaming/token-based validation. Một bước scan JSON bằng regex không phải parser an toàn vì dấu ngoặc có thể xuất hiện bên trong string, escape sequence và Unicode.

## 8. Schema validation đệ quy sau parse

Sau khi parser đã tạo cấu trúc trong giới hạn, schema cần kiểm tra cả object lồng nhau và array. Không chỉ xác nhận field cấp cao nhất.

Ví dụ schema đơn giản:

~~~js
const orderSchema = {
  type: 'object',
  additionalProperties: false,
  required: ['items'],
  properties: {
    items: {
      type: 'array',
      maxItems: 50,
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['sku', 'quantity'],
        properties: {
          sku: { type: 'string', maxLength: 40 },
          quantity: { type: 'integer', minimum: 1, maximum: 20 },
          options: {
            type: 'array',
            maxItems: 10,
            items: { type: 'string', maxLength: 30 }
          }
        }
      }
    }
  }
};
~~~

Đây là schema minh họa theo kiểu JSON Schema. Validator cần được cấu hình giới hạn phù hợp và schema không nên cho phép recursive reference không giới hạn. `maxItems`, `maxLength`, `additionalProperties: false` và required fields giúp giới hạn hình dạng dữ liệu; vẫn cần body/depth/token limits ở parser.

Không tự động ép kiểu hoặc bỏ field sai rồi tiếp tục nếu điều đó làm thay đổi ý nghĩa request. Quy định rõ field không biết bị từ chối hay bỏ qua, duplicate key được xử lý ra sao và `null` có khác field bị thiếu hay không.

## 9. Duplicate JSON keys và parser differential

Một JSON object có thể chứa cùng key nhiều lần trong raw text. Các parser hoặc thư viện có thể giữ giá trị đầu tiên, giá trị cuối cùng hoặc hành xử khác nhau. Nếu WAF, gateway và ứng dụng không thống nhất, một tầng có thể kiểm tra giá trị này trong khi tầng sau dùng giá trị khác.

Với field quan trọng như `role`, `tenantId`, `amount`, `permissions` hoặc `redirect`, nên từ chối duplicate key ở tầng parse hoặc dùng parser có chính sách duplicate rõ ràng. Không dựa vào kết quả mặc định của `JSON.parse` nếu cần phát hiện duplicate, vì object sau parse không còn thể hiện số lần key xuất hiện.

Kiểm thử duplicate key ở các vị trí lồng nhau, không chỉ object cấp cao nhất. Đồng bộ parser và policy giữa gateway, service và consumer; không để một tầng canonicalize khác tầng còn lại.

## 10. Kiểm thử URL-encoded form và query parameter

Form parser có thể tạo object lồng nhau tùy cấu hình. Một request chứa nhiều key, key lặp hoặc tên field có cú pháp bracket có thể tạo cấu trúc sâu và nhiều node.

Kiểm thử:

- Parameter count ngay dưới, đúng bằng và vượt limit.
- Key/value dài, key rỗng và field rỗng.
- Scalar key bị lặp nhiều lần.
- Bracket notation lồng sâu nếu parser hỗ trợ nested object.
- Percent encoding sai như `%`, `%2` hoặc byte sequence UTF-8 không hợp lệ.
- Dấu `+`, `%2B`, ký tự Unicode và double-encoding.
- Tên field có dấu chấm, bracket hoặc key đặc biệt theo semantics của parser.

Đặt `parameterLimit`, giới hạn body bytes và cấu hình parser ở chế độ đơn giản nếu không cần nested form. Với scalar parameter, từ chối key lặp; với list parameter, giới hạn số phần tử và validate từng phần tử.

Không decode percent encoding nhiều lần. Parse URL/form đúng một lần bằng thư viện chuẩn, sau đó validate giá trị đã decode. Nếu các tầng proxy và ứng dụng decode khác số lần, có nguy cơ validation bypass.

## 11. Kiểm thử multipart và file upload

Multipart không chỉ có một giới hạn file size. Một request có thể chứa rất nhiều part nhỏ, field text rất dài, filename dài hoặc part header lớn.

Đặt và kiểm thử riêng:

- Tổng body byte.
- Số file tối đa.
- Kích thước mỗi file.
- Số field văn bản và kích thước mỗi field.
- Tổng số part.
- Độ dài tên field và filename.
- Kích thước header của mỗi part.
- Thời gian upload và số upload đồng thời.

Boundary phải có và body phải khớp cú pháp multipart. Test boundary thiếu, malformed, trùng lặp hoặc kết thúc không đúng; parser phải từ chối và dọn file tạm. Không tự tách multipart bằng cách tìm chuỗi boundary trong body.

Ví dụ cấu hình Multer:

~~~js
const upload = multer({
  storage: multer.diskStorage({
    destination: '/srv/app/quarantine',
    filename: (_req, _file, callback) => {
      callback(null, crypto.randomUUID());
    }
  }),
  limits: {
    fileSize: 10 * 1024 * 1024,
    files: 3,
    fields: 10,
    parts: 13,
    fieldNameSize: 100,
    fieldSize: 16 * 1024
  }
});
~~~

Các con số chỉ là ví dụ. Kiểm tra tài liệu phiên bản middleware đang dùng để hiểu chính xác từng limit, hành vi khi vượt ngưỡng và cách dọn file tạm. File được upload vẫn cần kiểm tra nội dung thực, lưu ngoài web root và xử lý trong vùng quarantine.

## 12. Kiểm thử XML và parser an toàn

XML có nhiều tính năng parser có thể làm tăng chi phí hoặc mở truy cập tài nguyên ngoài nếu cấu hình không an toàn. Ngoài body byte limit, kiểm thử cần bao gồm:

- Tài liệu malformed: tag đóng thiếu, nesting sai, attribute không hợp lệ.
- Độ sâu element, số node, số attribute và độ dài text.
- DTD và external entity phải bị vô hiệu hóa nếu ứng dụng không có use case rõ ràng.
- Không cho parser truy cập file hoặc URL bên ngoài qua entity/resolver.
- Giới hạn entity expansion, thời gian parse và bộ nhớ.
- Namespace, encoding declaration và byte sequence không hợp lệ.

Dùng XML parser có cấu hình an toàn, tắt DTD/external entities và đặt giới hạn depth/node/size nếu thư viện hỗ trợ. Không dùng regex để lọc `DOCTYPE` hoặc entity trước khi parse; parser có thể diễn giải cú pháp khác với bộ lọc.

Nếu endpoint không cần XML, từ chối media type XML. Nếu cần, chỉ chấp nhận loại XML cụ thể và validate schema sau khi parse an toàn.

## 13. Malformed encoding và cú pháp sai

Malformed input không nên làm process crash, lộ stack trace hoặc tiếp tục với một giá trị đã bị decode một phần. Các trường hợp cần test:

- JSON thiếu dấu ngoặc, dấu phẩy thừa, string chưa đóng hoặc escape sequence sai.
- UTF-8 có continuation byte sai, sequence bị cắt hoặc encoding không được hỗ trợ.
- Percent encoding không đầy đủ hoặc biểu diễn byte không hợp lệ.
- Multipart thiếu boundary, delimiter không đóng hoặc part header sai.
- XML sai cấu trúc, encoding declaration không khớp byte và entity bị cấm.
- `Content-Type` không khớp body hoặc charset không được hỗ trợ.
- `Content-Encoding` không hỗ trợ, dữ liệu nén hỏng hoặc stream bị cắt.

Quy định rõ charset được chấp nhận. Với API JSON, thường yêu cầu UTF-8; từ chối byte sequence không hợp lệ thay vì âm thầm thay bằng ký tự thay thế nếu điều đó có thể làm thay đổi giá trị được kiểm tra.

Không thử lần lượt nhiều parser hoặc charset cho đến khi một cách parse thành công. Fallback tự động có thể khiến gateway và ứng dụng diễn giải cùng request khác nhau.

## 14. Timeout và giới hạn tài nguyên sau parse

Một payload có thể nhỏ nhưng tốn nhiều CPU khi parse, validate hoặc xử lý nghiệp vụ. Giới hạn kích thước cần đi cùng:

- Timeout đọc request và timeout xử lý parser.
- Giới hạn CPU hoặc concurrency cho tác vụ parse nặng.
- Giới hạn số node, số phần tử và độ sâu đệ quy.
- Giới hạn số truy vấn database và số lần gọi service ngoài.
- Giới hạn kích thước output sau transform/decompression.
- Cancellation khi client ngắt kết nối, nhưng vẫn phải dọn tài nguyên đúng cách.

Không thực hiện tác vụ đồng bộ nặng trên event loop hoặc request thread nếu có thể làm nghẽn toàn bộ service. Đối với import lớn, dùng streaming hoặc job nền có quota thay vì parse toàn bộ vào RAM trong một request.

Timeout không thay thế byte/depth limit. Một parser có thể tiêu thụ nhiều bộ nhớ trước khi timeout; ngược lại, một payload nhỏ nhưng gây vòng lặp nghiệp vụ có thể cần execution budget riêng.

## 15. Kiểm tra lỗi và bảo đảm không có side effect

Khi parse hoặc validation thất bại, request phải dừng trước khi cập nhật database, ghi file chính thức, phát event hoặc gọi payment/email provider.

Một pipeline phù hợp:

1. Kiểm tra method, media type, header và request size.
2. Đọc stream có byte limit và timeout.
3. Decode theo charset được hỗ trợ; giải nén có giới hạn nếu được phép.
4. Parse bằng parser có depth/token/part limits.
5. Validate schema, field length, enum và cross-field rules.
6. Kiểm tra authentication, authorization và business invariants.
7. Chỉ sau đó mới thực hiện side effect trong transaction hoặc workflow có kiểm soát.

Phản hồi lỗi nên nhất quán:

| Trường hợp | HTTP status thường dùng |
|---|---|
| Body vượt giới hạn | `413 Content Too Large` |
| JSON/XML/form/multipart malformed | `400 Bad Request` |
| Media type hoặc charset không hỗ trợ | `415 Unsupported Media Type` |
| Parse thành công nhưng schema/field không hợp lệ | `400` hoặc `422 Unprocessable Content` theo hợp đồng API |
| Rate limit hoặc quota bị vượt | `429 Too Many Requests` |
| Parser/service tạm thời không khả dụng | `5xx` phù hợp, không giả làm lỗi input |

Không trả raw parser exception, stack trace, đường dẫn nội bộ hoặc payload đầy đủ cho client. Log request ID, route, parser, loại lỗi và kích thước đã redaction; không ghi token, password hoặc nội dung nhạy cảm.

## 16. Bộ test boundary và malformed

Với mỗi limit, tạo bộ test ba điểm: ngay dưới, đúng bằng và ngay trên giới hạn. Ví dụ nếu `maxItems = 50`, test 49, 50 và 51 phần tử. Với body byte limit, test theo byte thực tế sau encoding, không chỉ số ký tự.

| Khu vực | Ca hợp lệ | Ca phải bị từ chối |
|---|---|---|
| Body | Dưới/đúng byte limit | Vượt byte limit, stream quá lâu |
| JSON | Schema hợp lệ, depth và item count trong ngưỡng | Malformed, quá sâu, quá nhiều token, duplicate key nếu policy cấm |
| Form | Parameter hợp lệ và số lượng trong ngưỡng | Duplicate scalar, quá nhiều key, percent encoding sai |
| Multipart | Boundary đúng, file/field trong limit | Boundary sai, quá nhiều part, file/field quá lớn |
| XML | Document hợp lệ, DTD policy đúng | Malformed, DTD/entity bị cấm, depth/node vượt ngưỡng |
| Encoding | UTF-8 hợp lệ theo hợp đồng | Byte sequence sai, charset không hỗ trợ, double decode |
| Concurrency | Số request đồng thời trong quota | Burst vượt quota, timeout, worker saturation |

Ngoài status code, xác minh:

- Không có database write, file publish, queue event hoặc external call khi input bị từ chối.
- Memory/CPU/latency vẫn trong ngân sách dự kiến.
- Connection, stream, temporary file và parser resource được giải phóng.
- Error response không chứa stack trace hoặc dữ liệu nhạy cảm.
- Proxy, gateway và application thống nhất cách hiểu body, encoding và duplicate field.

## 17. Fuzzing và property-based testing

Fuzzing giúp tìm tổ hợp malformed mà test viết tay dễ bỏ sót. Ưu tiên fuzz parser boundary và schema validator trong môi trường test có giới hạn tài nguyên.

Các chiến lược hữu ích:

- Mutation-based fuzzing: thay đổi byte, delimiter, escape sequence, boundary và encoding của mẫu hợp lệ.
- Grammar-based fuzzing: tạo JSON, XML, form hoặc multipart theo grammar rồi biến đổi depth, node count và nesting.
- Property-based testing: sinh nhiều cấu trúc hợp lệ/sai và kiểm tra invariant của validator.
- Differential testing: so sánh cách proxy, parser và application diễn giải cùng một corpus.
- Regression corpus: lưu mẫu đã gây lỗi để chạy lại sau khi nâng phiên bản parser.

Các property nên kiểm tra:

- Input vượt giới hạn luôn bị từ chối trước business side effect.
- Parser không crash process với malformed input.
- Mọi input được chấp nhận đều có cấu trúc nằm trong giới hạn đã công bố.
- Parse cùng một request qua các instance cùng version cho kết quả nhất quán.
- Việc từ chối không để lại file tạm hoặc transaction mở.
- Thời gian và bộ nhớ không tăng mất kiểm soát theo depth/item count trong miền được chấp nhận.

Fuzzer có thể tạo input rất lớn hoặc treo parser. Chạy trong container/worker riêng, đặt CPU/memory/time limit, giới hạn số testcase và không dùng dữ liệu production nhạy cảm.

## 18. Ví dụ test với Supertest

Ví dụ minh họa kiểm tra body limit cho Express route đã cấu hình `express.json({ limit: '64kb' })`:

~~~js
import request from 'supertest';
import { app } from '../app.js';

describe('POST /api/profile body limits', () => {
  it('accepts a body within the configured limit', async () => {
    const response = await request(app)
      .post('/api/profile')
      .set('Content-Type', 'application/json')
      .send({ displayName: 'An' });

    expect(response.status).toBe(200);
  });

  it('rejects a body larger than the configured limit', async () => {
    const body = { note: 'x'.repeat(70 * 1024) };
    const response = await request(app)
      .post('/api/profile')
      .set('Content-Type', 'application/json')
      .send(body);

    expect(response.status).toBe(413);
  });
});
~~~

Test này minh họa body lớn hơn limit; khi kiểm thử chính xác ranh giới byte, serialize JSON thành Buffer và đo `Buffer.byteLength` để tạo mẫu ngay dưới, đúng bằng và vượt một byte. Cũng cần kiểm tra middleware lỗi của framework có ánh xạ lỗi entity-too-large thành 413 và không chạy route handler.

Đối với depth, duplicate key và malformed UTF-8, tạo raw byte body thay vì dùng `.send(object)`, vì client test library sẽ serialize object và có thể loại bỏ cấu trúc lỗi mà bạn muốn kiểm tra. Dùng parser test harness có thể nhận raw bytes và giới hạn thời gian.

## 19. Lỗi kiểm thử thường gặp

| Cách làm sai | Vì sao chưa đủ | Cách làm tốt hơn |
|---|---|---|
| Chỉ test schema field sau parse | Parser đã tiêu thụ tài nguyên trước validation | Giới hạn byte/depth/token ở parser |
| Chỉ kiểm tra `Content-Length` | Header có thể thiếu hoặc không phản ánh byte sau giải nén | Đếm byte stream thực tế và giới hạn decompressed size |
| Chỉ giới hạn tổng body | Một body nhỏ vẫn có thể chứa rất nhiều field/node | Giới hạn parameter, part, node, depth và item count |
| Chỉ test JSON malformed | Form, multipart, XML và encoding có parser riêng | Test từng media type endpoint hỗ trợ |
| Chỉ test một payload lớn cực đoan | Không xác định chính xác boundary và hành vi sát ngưỡng | Test dưới, bằng và trên limit |
| Dùng regex để kiểm tra nesting | Không hiểu string, escape và grammar | Dùng parser/tokenizer đúng định dạng |
| Fallback sang parser/charset khác khi lỗi | Tạo parser differential | Từ chối representation sai hợp đồng |
| Chỉ assert HTTP 400/413 | Request có thể đã tạo side effect trước khi lỗi | Kiểm tra database, file, queue và external calls |
| Chạy fuzz không giới hạn | Fuzzer có thể làm cạn chính môi trường test | Sandbox, quota và timeout |

## 20. Checklist triển khai và kiểm thử

- [ ] Xác định body/header/query limits riêng cho từng endpoint.
- [ ] Đếm byte thực tế; không dựa riêng vào `Content-Length`.
- [ ] Giới hạn cả compressed bytes và decompressed bytes; đặt timeout giải nén.
- [ ] Cấu hình parser đúng Content-Type, charset và encoding được hỗ trợ.
- [ ] Đặt JSON depth/token/key/array/string limits trước hoặc trong parse khi có thể.
- [ ] Validate nested object/array theo schema sau parse; giới hạn recursion và item count.
- [ ] Phát hiện duplicate key/parameter theo policy và thống nhất giữa các tầng.
- [ ] Giới hạn form parameter, multipart file/field/part/header và XML node/depth.
- [ ] Tắt DTD/external entity và resolver ngoài trong XML parser nếu không cần.
- [ ] Từ chối malformed encoding, body sai cú pháp và media type không hỗ trợ; không fallback parser.
- [ ] Trả 400/413/415/422/429 phù hợp; không lộ parser stack trace.
- [ ] Bảo đảm validation/parse failure xảy ra trước mọi side effect.
- [ ] Dọn stream, transaction, file tạm và tài nguyên parser khi request thất bại.
- [ ] Test dưới/bằng/trên từng giới hạn và test concurrent requests.
- [ ] Fuzz trong môi trường cô lập có CPU, memory và time budget.
- [ ] Lưu regression corpus và chạy lại sau khi nâng parser/framework.
- [ ] Theo dõi tỷ lệ 4xx, parser latency, memory, timeout và request bị giới hạn.

Kiểm thử payload quá lớn, quá sâu và malformed phải bao phủ toàn bộ đường đi từ byte nhận vào đến parser, schema và business logic. Giới hạn byte không thay thế giới hạn depth/token/part; schema validation sau parse không bảo vệ parser khỏi chi phí đã phát sinh. Hãy đặt ngân sách theo endpoint, từ chối input sai hợp đồng sớm, bảo đảm không có side effect khi parse thất bại và dùng boundary test cùng fuzzing có kiểm soát để phát hiện lỗi trước production.
