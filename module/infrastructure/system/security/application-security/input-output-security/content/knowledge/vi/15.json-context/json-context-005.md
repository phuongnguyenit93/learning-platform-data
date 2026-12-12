# Giới hạn depth, size và số phần tử

JSON là định dạng trao đổi dữ liệu phổ biến, nhưng cú pháp JSON hợp lệ không đồng nghĩa payload an toàn để xử lý. Một request có thể chứa hàng triệu phần tử nhỏ, object lồng rất sâu, chuỗi cực dài hoặc cấu trúc khiến parser và các bước xử lý phía sau tiêu tốn nhiều CPU, bộ nhớ và I/O. Nếu ứng dụng parse toàn bộ rồi mới kiểm tra, tài nguyên có thể đã bị sử dụng trước khi validation chạy.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **JSON context** và tập trung vào việc giới hạn độ sâu, kích thước và số phần tử khi nhận hoặc tạo JSON. Mục tiêu là xác định ngân sách cấu trúc rõ ràng ở boundary, dừng xử lý trước khi vượt ngân sách, giữ hợp đồng nhất quán giữa gateway, parser, business layer và API, đồng thời tránh để dữ liệu JSON gây cạn tài nguyên hoặc làm sai lệch cách các hệ thống diễn giải cùng một payload.

## 1. JSON hợp lệ vẫn có thể gây cạn tài nguyên

JSON mô tả object, array, string, number, boolean và null. Bản thân định dạng không đặt một giới hạn chung phù hợp cho mọi ứng dụng về số byte, độ sâu, số phần tử hay độ dài chuỗi. Các parser và runtime có giới hạn riêng; một số parser tạo toàn bộ cây object trong bộ nhớ, trong khi parser streaming có thể xử lý từng token. Vì vậy, giới hạn phải do ứng dụng định nghĩa theo use case và thực thi ở nơi có thể dừng sớm.

Ví dụ các payload có thể hợp lệ về cú pháp nhưng không an toàn:

- Một array chứa hàng trăm nghìn identifier, khiến validation và truy vấn phía sau thực hiện quá nhiều thao tác.
- Một object lồng nhiều tầng, khiến parser hoặc hàm duyệt đệ quy vượt giới hạn stack.
- Một string rất dài, làm tăng bộ nhớ khi decode, copy, normalize, log hoặc serialize.
- Một object có số lượng key rất lớn, làm tăng chi phí hash, cấp phát và kiểm tra schema.
- Một array gồm nhiều object nhỏ; mỗi object riêng lẻ hợp lệ nhưng tổng số node vượt ngân sách.
- Một JSON nhỏ được nén trong HTTP hoặc archive nhưng có kích thước lớn sau giải nén.
- Một payload được chấp nhận ở gateway nhưng bị parser hoặc service phía sau diễn giải khác về duplicate key, encoding hoặc giới hạn.

Đây là vấn đề kiểm soát tài nguyên và tính nhất quán dữ liệu. Kiểm tra JSON parse thành công chỉ chứng minh cú pháp được parser chấp nhận; nó không chứng minh request có kích thước, độ phức tạp hoặc ý nghĩa nghiệp vụ được phép.

## 2. Xác định ngân sách JSON theo nhiều chiều

Không dùng một giới hạn duy nhất như “body tối đa 1 MB” để đại diện cho mọi rủi ro. Một payload nhỏ về byte vẫn có thể chứa nhiều token; một payload ít phần tử có thể chứa string rất dài. Hãy xác định ngân sách độc lập cho từng chiều:

| Giới hạn | Đo lường | Mục đích |
|---|---|---|
| Body bytes | Số byte thực tế nhận từ transport | Giới hạn dữ liệu truyền và bộ nhớ đầu vào. |
| Decoded bytes | Số byte sau giải nén hoặc giải mã lớp truyền tải | Ngăn payload nén nhỏ nhưng bung ra rất lớn. |
| Nesting depth | Số tầng object/array lồng nhau | Ngăn cấu trúc sâu gây tràn stack hoặc tăng chi phí duyệt. |
| Token count | Số token JSON parser đọc được | Giới hạn tổng độ phức tạp cú pháp. |
| Array length | Số item trong từng array | Giới hạn collection cục bộ. |
| Object properties | Số key/value trong từng object | Giới hạn số trường của một object. |
| Total nodes | Tổng object, array và giá trị lá | Giới hạn toàn bộ cây JSON. |
| Total properties | Tổng số property trên mọi object | Ngăn nhiều object nhỏ cộng lại tạo cấu trúc quá lớn. |
| String length | Độ dài mỗi key và value theo đơn vị đã định nghĩa | Ngăn trường riêng lẻ quá lớn. |
| Total string bytes | Tổng byte của key và string value | Giới hạn bộ nhớ và chi phí xử lý văn bản. |
| Number length/range | Số chữ số và miền số được phép | Ngăn số cực dài, mất precision hoặc overflow nghiệp vụ. |
| Processing budget | Thời gian, CPU, memory và thao tác downstream | Giới hạn chi phí thực tế sau parse. |

Các con số cần được chọn theo chức năng. Ví dụ, endpoint tìm kiếm có thể cho phép một object filter nông với vài chục key; endpoint import có thể cần batch lớn hơn nhưng xử lý streaming và chạy theo job có quota. Không sao chép cùng một ngưỡng cho mọi endpoint mà không xét tải và chi phí.

### 2.1. Giới hạn cục bộ và giới hạn tổng

Giới hạn cục bộ áp dụng cho từng collection: mỗi array không quá N item, mỗi object không quá M property. Giới hạn tổng áp dụng cho toàn bộ payload: tổng node, tổng property, tổng string bytes và token count không vượt ngân sách.

Chỉ giới hạn cục bộ là chưa đủ. Một payload có thể chứa nhiều array, mỗi array dưới ngưỡng nhưng tổng item vượt rất xa dự kiến. Chỉ giới hạn tổng cũng chưa đủ: một array duy nhất quá lớn có thể tạo chi phí tập trung hoặc kích hoạt truy vấn batch quá nặng. Kết hợp hai loại cùng với body bytes và depth.

### 2.2. Định nghĩa rõ đơn vị đếm

Hãy ghi rõ:

- Byte được đếm trước hay sau giải nén, và encoding nào được yêu cầu.
- Độ dài string tính theo byte UTF-8, Unicode code point hay code unit của runtime.
- Depth tính root là 0 hay 1; chỉ object/array có làm tăng depth không.
- Token count tính cả dấu phân cách, tên key và scalar token hay chỉ giá trị.
- Node count có tính object, array, key và scalar riêng hay không.
- Array length có tính null và item lặp không.

Không có một quy ước đếm node phổ quát. Điều quan trọng là parser, validator và các tầng giám sát dùng cùng định nghĩa để ngưỡng không bị hiểu khác nhau.

## 3. Giới hạn byte trước khi parse toàn bộ

Giới hạn body phải được áp dụng khi nhận dữ liệu, trước khi parser materialize toàn bộ JSON. Ở HTTP boundary:

1. Chỉ nhận content type được endpoint hỗ trợ, thường là application/json hoặc media type JSON đã được công bố.
2. Kiểm tra Content-Length nếu có, nhưng vẫn đếm byte thực tế khi đọc stream vì header có thể vắng mặt hoặc không phản ánh chính xác dữ liệu đã được proxy xử lý.
3. Dừng đọc và từ chối khi vượt byte budget.
4. Áp dụng timeout và giới hạn tốc độ nhận dữ liệu để chống slow request.
5. Nếu body được nén, giới hạn cả compressed bytes lẫn decoded bytes sau giải nén.

Content-Length là thông tin hữu ích để từ chối sớm, nhưng không phải bằng chứng duy nhất về kích thước. Với chunked transfer hoặc pipeline có proxy, ứng dụng phải kiểm soát số byte thực tế. Nếu gateway giải nén trước ứng dụng, cần xác định lớp nào chịu trách nhiệm đếm compressed và decoded size.

Không đọc body không giới hạn vào một buffer rồi mới kiểm tra chiều dài. Body reader nên dừng ngay khi ngân sách bị vượt. Khi từ chối, đóng hoặc drain kết nối theo hành vi an toàn của server để không làm phát sinh tài nguyên giữ lại vô hạn.

## 4. Giới hạn depth, token và số phần tử trong parser

### 4.1. Độ sâu lồng nhau

Depth là số tầng cấu trúc object/array từ root đến phần tử hiện tại. Một JSON có thể lồng array trong object, object trong array và tiếp tục như vậy. Parser đệ quy có thể dùng call stack tỷ lệ với depth; parser không đệ quy vẫn có thể cần bộ nhớ cho stack nội bộ và cây kết quả.

Đặt max depth theo schema thực tế. Một API hồ sơ có thể chỉ cần vài tầng; một bộ lọc truy vấn phức tạp có thể cần sâu hơn nhưng phải có giới hạn và ngữ pháp rõ. Từ chối cấu trúc vượt depth trước khi chuyển nó vào business logic. Không tăng depth limit chỉ để chấp nhận payload không được thiết kế.

### 4.2. Token count

Token count giới hạn tổng số đơn vị cú pháp parser phải xử lý. Một payload có thể có nhiều token ngay cả khi mỗi array/object nhỏ. Ví dụ, một array gồm nhiều object có vài property sẽ tạo số token tăng theo số item và field.

Parser streaming thường cung cấp callback hoặc iterator theo token. Có thể tăng bộ đếm khi đọc mỗi token và dừng khi vượt ngưỡng. Cách này kiểm soát được chi phí parse tốt hơn việc parse toàn bộ rồi đếm cây object.

### 4.3. Array length và object property count

Kiểm tra số phần tử của từng array và số property của từng object. Nếu parser có tùy chọn giới hạn collection, cấu hình ở parser. Nếu không, dùng streaming parser để đếm trước khi lưu từng phần tử vào collection. Với JSON.parse tạo object hoàn chỉnh, kiểm tra sau parse vẫn cần thiết cho schema nhưng không bảo vệ hoàn toàn giai đoạn parse.

### 4.4. Tổng node và tổng property

Một payload có thể có nhiều nhánh lồng nhỏ. Hãy theo dõi tổng số object, array, scalar và property theo định nghĩa của hệ thống. Đặt max total nodes và max total properties để ngăn việc chia payload thành nhiều collection nhỏ nhằm vượt qua giới hạn cục bộ.

## 5. Ví dụ kiểm tra sau parse

Trong một số ứng dụng, JSON body được parse bởi framework trước khi controller nhận object. Khi đó, kiểm tra schema và cấu trúc sau parse vẫn cần thiết để ngăn dữ liệu lớn đi sâu vào business layer. Ví dụ TypeScript dưới đây minh họa giới hạn array, object, depth, node, property và string:

~~~ts
type JsonLimits = {
  maxDepth: number;
  maxNodes: number;
  maxArrayItems: number;
  maxObjectProperties: number;
  maxTotalProperties: number;
  maxStringCodePoints: number;
};

function exceedsCodePointLimit(value: string, maximum: number): boolean {
  let count = 0;
  for (const codePoint of value) {
    count += 1;
    if (count > maximum) return true;
  }
  return false;
}

function enforceJsonLimits(root: unknown, limits: JsonLimits): void {
  const rootDepth =
    root !== null && typeof root === "object" ? 1 : 0;
  const stack: Array<{ value: unknown; depth: number }> = [
    { value: root, depth: rootDepth }
  ];
  let scheduledNodes = 1;
  let totalProperties = 0;

  function push(value: unknown, depth: number): void {
    if (scheduledNodes >= limits.maxNodes) {
      throw new RangeError("JSON có quá nhiều node");
    }
    scheduledNodes += 1;
    const isContainer = value !== null && typeof value === "object";
    stack.push({ value, depth: depth + (isContainer ? 1 : 0) });
  }

  while (stack.length > 0) {
    const current = stack.pop()!;
    if (current.depth > limits.maxDepth) {
      throw new RangeError("JSON lồng quá sâu");
    }

    const value = current.value;
    if (typeof value === "string") {
      if (exceedsCodePointLimit(value, limits.maxStringCodePoints)) {
        throw new RangeError("String quá dài");
      }
      continue;
    }

    if (Array.isArray(value)) {
      if (value.length > limits.maxArrayItems) {
        throw new RangeError("Array có quá nhiều phần tử");
      }
      for (let index = 0; index < value.length; index += 1) {
        push(value[index], current.depth);
      }
      continue;
    }

    if (value !== null && typeof value === "object") {
      let localProperties = 0;
      for (const key in value) {
        if (!Object.prototype.hasOwnProperty.call(value, key)) continue;
        const descriptor = Object.getOwnPropertyDescriptor(value, key);
        if (!descriptor || !descriptor.enumerable) continue;
        if (!Object.prototype.hasOwnProperty.call(descriptor, "value")) {
          throw new TypeError("Không chấp nhận accessor trong JSON object");
        }

        localProperties += 1;
        totalProperties += 1;
        if (
          localProperties > limits.maxObjectProperties ||
          totalProperties > limits.maxTotalProperties
        ) {
          throw new RangeError("JSON có quá nhiều property");
        }
        if (exceedsCodePointLimit(key, limits.maxStringCodePoints)) {
          throw new RangeError("Tên key quá dài");
        }
        push(descriptor.value, current.depth);
      }
    }
  }
}
~~~

Đây là ví dụ kiểm tra một object JSON-like sau khi parse, không phải parser streaming. Hàm đếm code point bằng iterator và dừng ngay khi vượt giới hạn, không tạo mảng trung gian. Depth trong ví dụ tính root object/array là 1; scalar không làm tăng depth, còn mỗi object/array lồng bên trong tăng thêm một tầng. Hàm giả định dữ liệu không có vòng tham chiếu và không thực thi getter. Object do JSON.parse tạo ra không chứa getter do payload JSON định nghĩa, nhưng object được tạo từ code nội bộ có thể có accessor hoặc prototype tùy chỉnh.

Quan trọng: giới hạn sau parse không thể ngăn parser đã tiêu tốn bộ nhớ để tạo object. Nếu cần bảo vệ parser, dùng body limit và parser hỗ trợ max depth/token/collection hoặc streaming parser. Kiểm tra sau parse là lớp bảo vệ bổ sung cho schema và business logic.

## 6. Parse JSON streaming khi payload lớn

Streaming parser đọc dữ liệu theo token hoặc sự kiện thay vì materialize toàn bộ cây JSON. Ứng dụng có thể đếm byte, depth, token, array item, object property và string length ngay trong lúc đọc. Khi bất kỳ ngân sách nào vượt ngưỡng, parser dừng và request bị từ chối.

Một luồng streaming có thể thực hiện:

1. Nhận byte stream với body limit và timeout.
2. Decode UTF-8 ở chế độ nghiêm ngặt theo hợp đồng.
3. Parser phát token: start object, key, scalar, start array, end array, end object.
4. Cập nhật depth, token count, item count, property count và string bytes.
5. Kiểm tra schema tại vị trí tương ứng; dừng ngay khi cấu trúc sai hoặc vượt giới hạn.
6. Chỉ chuyển record hợp lệ sang bước xử lý tiếp theo, với batch size và transaction được kiểm soát.

Streaming không tự động làm hệ thống an toàn. Nếu ứng dụng giữ mọi record đã đọc trong một mảng lớn, tổng bộ nhớ vẫn tăng theo payload. Nếu mỗi token kích hoạt một truy vấn hoặc message, chi phí downstream vẫn có thể vượt ngân sách. Cần kết hợp backpressure, batch limit, concurrency limit và quota.

Với endpoint cần xử lý toàn bộ object như một đơn vị nguyên tử, streaming parser vẫn có thể kiểm tra trước khi commit; lưu tạm vào staging hoặc buffer có giới hạn rồi thực hiện transaction. Không phát side effect không thể đảo ngược trước khi biết toàn bộ payload hợp lệ nếu hợp đồng yêu cầu all-or-nothing.

## 7. Kiểm tra schema và semantics sau giới hạn cấu trúc

Giới hạn size và depth chỉ trả lời payload có nằm trong ngân sách không. Schema validation tiếp tục kiểm tra:

- Chỉ có các key được phép; trường bắt buộc và nullable được phân biệt rõ.
- Kiểu từng field đúng hợp đồng; không tự ép chuỗi thành số hoặc boolean theo cách mơ hồ.
- Array item có kiểu, miền giá trị và uniqueness theo chính sách.
- Object lồng có schema riêng và depth được giới hạn theo cấu trúc thực tế.
- Number có giới hạn chữ số, range và precision; không để parser hoặc client mất chính xác số lớn.
- String có encoding hợp lệ, độ dài và quy tắc Unicode rõ ràng.
- Các trường có quan hệ nghiệp vụ được kiểm tra ở business layer.

Không dùng object JSON trực tiếp làm model database hoặc merge vào object cấu hình. Dùng DTO/schema theo từng use case và ánh xạ tường minh các field được phép. Điều này giảm mass assignment và ngăn key ngoài hợp đồng tác động đến thuộc tính nội bộ.

## 8. Duplicate key và khác biệt parser

JSON object được mô tả như tập các member name/value, nhưng khi cùng một key xuất hiện nhiều lần, các parser có thể giữ giá trị đầu, giá trị cuối, giữ tất cả hoặc từ chối. Ví dụ:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Nếu gateway, lớp xác minh chữ ký, parser ứng dụng và service downstream xử lý duplicate key khác nhau, các tầng có thể đưa ra quyết định khác nhau về cùng payload. Điều này có thể gây bypass validation, sai lệch authorization hoặc lỗi đối chiếu chữ ký.

Đối với API nhạy cảm, chính sách rõ ràng thường là từ chối duplicate object keys. Chọn parser hoặc chế độ strict có thể phát hiện trùng key; nếu parser mặc định không hỗ trợ, cân nhắc parser streaming hoặc validator trước khi tạo object thông thường. Không giả định JSON.parse sẽ báo lỗi khi key lặp; hành vi phổ biến là giữ giá trị xuất hiện sau cùng.

Kiểm thử duplicate key cần đi qua cùng pipeline production: proxy/gateway, signature verification, body parser và business service. Nếu một hệ thống ký payload thô, quy tắc canonical JSON và cách xử lý duplicate key phải thống nhất với bên ký và bên xác minh.

## 9. UTF-8, string và số trong JSON

### 9.1. Encoding văn bản

JSON trao đổi qua mạng thường được mã hóa UTF-8. Boundary cần xử lý byte sequence không hợp lệ theo chính sách rõ ràng; với API nhạy cảm, nên từ chối malformed UTF-8 thay vì thay thế âm thầm bằng U+FFFD nếu việc thay thế có thể làm thay đổi identifier hoặc nội dung đã ký. Giới hạn string theo byte và theo đơn vị ký tự mà hợp đồng quy định; không dùng một phép đếm duy nhất cho cả payload và giao diện.

### 9.2. String length

Giới hạn riêng từng string và tổng string bytes. Một key cũng là string và cần có giới hạn. Nếu dùng Unicode code point count cho hợp đồng API, vẫn cần byte limit để kiểm soát bộ nhớ. Nếu giới hạn nội dung hiển thị, có thể cần grapheme cluster ở tầng trình bày; điều này khác với giới hạn parser.

### 9.3. Number precision và range

JSON number không mang thông tin kiểu integer/decimal hoặc precision/scale. JavaScript client thường parse number thành IEEE 754 double, nên số nguyên lớn có thể mất chính xác. Đặt giới hạn số chữ số và miền giá trị; với ID lớn hoặc số tiền cần chính xác, cân nhắc chuỗi số theo định dạng invariant hoặc cấu trúc có unit/currency rõ ràng. Không cho phép NaN hoặc Infinity trong JSON chuẩn; serializer và parser phải tuân thủ cú pháp JSON.

## 10. Nén, giải nén và payload mở rộng

Một body nén có thể rất nhỏ khi truyền nhưng tạo ra dữ liệu lớn sau giải nén. Nếu gateway hoặc ứng dụng tự động giải nén, giới hạn cả kích thước compressed và decoded. Cần timeout, giới hạn tỷ lệ nén hoặc tổng output bytes, và dừng giải nén ngay khi vượt ngân sách.

Tương tự, nếu JSON chứa dữ liệu base64 hoặc một trường biểu diễn nội dung nén, giới hạn encoded length và decoded length. Không tin rằng một string base64 nhỏ hoặc một archive entry đơn lẻ sẽ luôn có kích thước an toàn sau giải mã. Tránh decode hoặc decompress toàn bộ vào memory khi có thể stream qua bộ đếm byte.

## 11. Giới hạn chi phí sau parse

Một JSON có 100 item có thể kích hoạt 100 truy vấn, 100 message hoặc 100 lời gọi API ngoài. Ngân sách parser cần nối với ngân sách nghiệp vụ:

- Dùng batch query để tránh N+1 query.
- Giới hạn số record được tạo hoặc cập nhật trong một use case.
- Đặt concurrency limit cho lời gọi dịch vụ ngoài.
- Dùng pagination hoặc job nền có quota cho danh sách lớn.
- Áp dụng rate limit theo actor, API key hoặc tenant.
- Đặt timeout và cancellation cho tác vụ xử lý.
- Kiểm tra authorization trên từng đối tượng hoặc tập đối tượng theo chính sách.

Không chuyển một payload quá lớn sang hàng trăm job nền mà không giới hạn queue, worker concurrency và quota. Việc đưa xử lý sang bất đồng bộ không loại bỏ rủi ro cạn tài nguyên; nó chỉ chuyển ngân sách sang thành phần khác.

### 11.1. Giới hạn JSON đầu ra

Giới hạn cần áp dụng cho cả response. Một truy vấn trả về hàng trăm nghìn record, một object ORM có quan hệ lồng nhiều tầng hoặc một trường văn bản rất dài có thể khiến serializer tạo response lớn và tiêu tốn bộ nhớ. Hãy:

- Dùng response DTO/projection chỉ chứa field cần thiết; không serialize trực tiếp toàn bộ object nội bộ hoặc graph quan hệ.
- Phân trang và giới hạn page size ở phía server; không để client yêu cầu kích thước trang không giới hạn.
- Giới hạn số item, depth và độ dài string trước khi serialize.
- Nếu serialize streaming, đếm output bytes và dừng theo ngân sách; áp dụng backpressure và timeout.
- Xác định cách xử lý khi lỗi xảy ra sau khi response stream đã bắt đầu, vì một JSON document bị cắt giữa chừng sẽ không còn parse được.

Với luồng dữ liệu lớn, có thể dùng pagination, export job hoặc định dạng record-oriented như NDJSON nếu API contract cho phép. Không đổi định dạng response tùy tiện vì client cần biết cách đọc từng record và xử lý lỗi/partial output. Tránh serialize object graph có vòng tham chiếu hoặc lazy-loading không kiểm soát; chọn rõ dữ liệu cần trả về và giới hạn truy vấn ngay từ database.

## 12. Phản hồi lỗi và logging

Phân loại lỗi giúp client và vận hành hiểu điều gì đã xảy ra:

- Body vượt byte limit: có thể trả 413 theo hợp đồng API.
- JSON sai cú pháp, UTF-8 lỗi hoặc duplicate key bị cấm: trả lỗi request không hợp lệ.
- Depth, token, array hoặc property vượt giới hạn: trả lỗi cấu trúc hoặc validation theo quy ước API.
- Schema đúng nhưng hành động không được phép: trả lỗi nghiệp vụ hoặc authorization phù hợp.

Thông báo không nên tiết lộ stack trace, tên parser nội bộ, đường dẫn filesystem hoặc toàn bộ payload. Có thể trả mã lỗi ổn định và mô tả ngắn như “Payload vượt giới hạn cấu trúc”. Chi tiết phục vụ điều tra được ghi có kiểm soát.

Log nên ghi endpoint/use case, correlation ID, actor đã xác minh nếu có, loại giới hạn, ngưỡng cấu hình, số lượng quan sát được và kết quả xử lý. Không log toàn bộ JSON có thể chứa token, mật khẩu, dữ liệu cá nhân hoặc bí mật. Giới hạn kích thước log và rate limit log lỗi lặp lại để tránh biến logging thành một điểm cạn tài nguyên khác.

Khi từ chối payload, bảo đảm không có side effect đã xảy ra ngoài hợp đồng. Nếu xử lý batch từng phần, phải quy định rõ tính nguyên tử, kết quả từng item và cách retry an toàn. Không trả lỗi chung sau khi đã ghi một phần dữ liệu mà không có cơ chế đối soát.

## 13. Kiểm thử giới hạn JSON

Kiểm thử nên bao gồm giá trị ngay dưới, đúng bằng và ngay trên mỗi ngưỡng. Test cả cấu trúc cục bộ và tổng thể:

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Body bytes | Body dưới max, đúng max và vượt max một byte. | Đếm byte thực tế; dừng đọc khi vượt. |
| Decoded bytes | Body nén nhỏ nhưng giải nén vượt ngưỡng. | Từ chối theo decoded size; không bung toàn bộ vào memory. |
| Depth | Cấu trúc ở max depth và sâu hơn một tầng. | Parser dừng an toàn; không tràn stack. |
| Token count | Nhiều scalar hoặc key/value nhỏ. | Tổng token không vượt ngân sách. |
| Array length | Array rỗng, max - 1, max, max + 1 item. | Chính sách min/max được áp dụng chính xác. |
| Object properties | Object có số key tại và vượt ngưỡng. | Từ chối khi vượt giới hạn cục bộ. |
| Total nodes/properties | Nhiều nhánh nhỏ cộng lại vượt ngưỡng tổng. | Bị từ chối dù mỗi nhánh riêng lẻ hợp lệ. |
| String length | Key/value dài theo byte và code point. | Mỗi đơn vị được kiểm tra đúng hợp đồng. |
| Numeric input | Số có nhiều chữ số, số lớn, exponent và giá trị biên. | Không mất precision; từ chối ngoài range. |
| Duplicate keys | Cùng key xuất hiện nhiều lần ở các vị trí lồng. | Bị từ chối hoặc xử lý theo một chính sách thống nhất. |
| Encoding | UTF-8 malformed và Unicode edge cases. | Từ chối hoặc xử lý theo hợp đồng, không biến đổi âm thầm. |
| Streaming | Parser dừng giữa stream khi token/depth vượt limit. | Không đọc hoặc materialize phần còn lại; không side effect. |
| Downstream cost | Mỗi item kích hoạt truy vấn/job/API call. | Batch, concurrency, quota và timeout được áp dụng. |
| Repeated requests | Nhiều payload tối đa liên tiếp. | Rate limit và quota bảo vệ năng lực dịch vụ. |
| Failure atomicity | Item lỗi ở giữa batch hoặc lỗi trước commit. | Không có cập nhật một phần ngoài hợp đồng. |

Ngoài unit test cho schema, cần integration test với body reader, parser, proxy/gateway và database driver thật. Đo CPU, memory và thời gian xử lý ở payload sát ngưỡng để xác nhận ngưỡng phù hợp. Kiểm thử cả HTTP, webhook, message queue, import và công cụ nội bộ nếu chúng cùng gọi use case.

## 14. Checklist thiết kế và review

1. Endpoint có giới hạn body bytes và đếm byte thực tế khi đọc stream không?
2. Nếu có compression, compressed size và decoded size đều được giới hạn chưa?
3. Parser có giới hạn depth, token count, array length, property count và string length không?
4. Có giới hạn tổng node, tổng property và tổng string bytes để ngăn nhiều nhánh nhỏ cộng dồn không?
5. Đơn vị đếm byte, code point, depth, token và node đã được định nghĩa rõ chưa?
6. Parser có thể dừng sớm khi vượt ngưỡng, hay ứng dụng chỉ kiểm tra sau khi parse toàn bộ?
7. Duplicate object keys được từ chối hoặc xử lý thống nhất giữa gateway, parser và service chưa?
8. Schema có allowlist field, kiểm tra kiểu/range và ngăn mass assignment không?
9. Number precision, Unicode và malformed UTF-8 có chính sách rõ ràng không?
10. Số phần tử có tạo chi phí downstream; batch, concurrency, rate limit, quota và timeout có phù hợp không?
11. Lỗi có phản hồi an toàn, log có giới hạn và request thất bại có tránh side effect ngoài ý muốn không?
12. Kiểm thử có bao phủ biên max - 1/max/max + 1, nesting, token, duplicate key, nén và nhiều request liên tiếp không?

JSON context an toàn cần ngân sách rõ ràng cho byte, depth, token, array, object, string và tổng cấu trúc. Áp dụng giới hạn càng sớm càng tốt trong body reader và parser; sau đó xác thực schema, quyền và quy tắc nghiệp vụ trước khi tạo side effect. Khi mọi tầng dùng cùng định nghĩa và có kiểm thử ở các ranh giới, một payload JSON hợp lệ về cú pháp cũng phải nằm trong ngân sách xử lý mà ứng dụng có thể kiểm soát.
