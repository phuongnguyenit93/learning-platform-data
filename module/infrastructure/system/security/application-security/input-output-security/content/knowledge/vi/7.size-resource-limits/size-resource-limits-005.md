# Chống parser bomb và input gây CPU exhaustion

Bài học thuộc phạm vi `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, trong chương **Kích thước và tài nguyên**. Phạm vi này thiết kế kiểm soát cho dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection và XSS, xử lý tệp nguy hiểm, đồng thời hạn chế rò rỉ dữ liệu qua log, API và shell.

Parser bomb là đầu vào được tạo ra để khiến parser hoặc bước xử lý tiếp theo tiêu tốn tài nguyên vượt xa kích thước hay giá trị thực tế của dữ liệu. Một request nhỏ có thể tạo ra cây dữ liệu rất sâu, số lượng nút rất lớn, khối dữ liệu sau giải nén khổng lồ hoặc một phép tính có thời gian chạy tăng nhanh theo kích thước đầu vào. Khi CPU, bộ nhớ, số luồng hoặc hàng đợi bị chiếm dụng, ứng dụng có thể chậm, hết tài nguyên hoặc ngừng phục vụ request hợp lệ. Đây là một dạng từ chối dịch vụ ở tầng ứng dụng (application-layer denial of service).

Mục tiêu phòng thủ là **đặt giới hạn trước và trong lúc parse, sau đó tiếp tục giới hạn mọi thao tác trên cấu trúc đã parse**. Chỉ kiểm tra kích thước file hoặc xác thực schema sau khi parser hoàn tất thường là quá muộn: parser có thể đã tiêu tốn phần lớn CPU và bộ nhớ. Giới hạn phải áp dụng theo từng request và tổng thể hệ thống, từ gateway đến parser, worker và sink cuối cùng.

## 1. Vì sao đầu vào có thể khuếch đại chi phí xử lý

Kích thước byte không phản ánh đầy đủ chi phí xử lý. Một số định dạng nén hoặc cấu trúc lồng nhau có thể biểu diễn một lượng công việc rất lớn trong một đầu vào nhỏ. Chi phí còn phụ thuộc vào thuật toán của parser, số lượng đối tượng được tạo, độ sâu đệ quy, số lần backtracking, số bước giải nén và các thao tác tiếp theo trên dữ liệu.

Ví dụ, một JSON có thể chứa nhiều tầng object hoặc array lồng nhau. Parser có thể phải tạo hàng nghìn đối tượng, còn validator hoặc serializer đệ quy có thể tràn stack khi đi qua cây quá sâu. Một archive nén có thể chứa rất nhiều entry hoặc dữ liệu giải nén lớn hơn nhiều so với kích thước ban đầu. Một biểu thức chính quy có cấu trúc backtracking có thể mất thời gian tăng rất nhanh khi chuỗi đầu vào dài hơn một chút. Các tình huống này có thể làm cạn tài nguyên dù request không lớn theo giới hạn byte thông thường.

Các nguồn khuếch đại thường gặp:

- **Độ sâu cấu trúc:** JSON, XML, YAML, multipart hoặc object graph có nhiều lớp lồng nhau.
- **Số lượng phần tử:** array lớn, object có quá nhiều property, hàng triệu token nhỏ hoặc multipart có quá nhiều part.
- **Độ dài trường:** chuỗi, tên khóa, số dạng văn bản hoặc header quá dài khiến parser và validator phải xử lý nhiều dữ liệu.
- **Giải nén:** gzip, ZIP, định dạng tài liệu hoặc ảnh có dữ liệu sau giải nén lớn hơn nhiều so với dữ liệu nhận được.
- **Đệ quy và tham chiếu:** parser xử lý entity, reference, nested archive hoặc cấu trúc có thể dẫn đến mở rộng lặp lại.
- **Thuật toán có độ phức tạp cao:** regex backtracking, validator/schema đệ quy, thuật toán so khớp hoặc sắp xếp không phù hợp với dữ liệu lớn.
- **Fan-out:** một input tạo ra nhiều truy vấn, tác vụ, tiến trình hoặc lời gọi dịch vụ phía sau.

Một parser an toàn không chỉ cần từ chối cú pháp sai. Nó cần có giới hạn có thể cấu hình và hành vi dự đoán được khi đầu vào đạt giới hạn.

## 2. Phân biệt giới hạn đầu vào, giới hạn parser và validation

Ba lớp kiểm soát có vai trò khác nhau:

| Lớp | Câu hỏi | Ví dụ giới hạn | Thời điểm |
|---|---|---|---|
| Giới hạn tiếp nhận | Có nên nhận thêm dữ liệu này không? | Số byte request, header, timeout, tốc độ nhận | Trước và trong lúc đọc request |
| Giới hạn parser | Parser được phép tạo cấu trúc và tiêu tốn bao nhiêu tài nguyên? | Độ sâu, số token, số part, kích thước giải nén, thời gian parse | Trong lúc parse hoặc giải nén |
| Validation nghiệp vụ | Cấu trúc đã parse có hợp lệ với chức năng không? | Số item tối đa, trường bắt buộc, miền giá trị, quan hệ giữa trường | Sau khi parse có giới hạn |

Validation không thay thế giới hạn parser. Ví dụ, kiểm tra `items.length <= 100` sau `JSON.parse()` không bảo vệ parser khỏi một body JSON khổng lồ hoặc một cấu trúc lồng quá sâu. Tương tự, schema validator chạy đệ quy có thể tự trở thành nguồn CPU exhaustion nếu không giới hạn độ sâu và số nút.

Canonicalization giúp thống nhất biểu diễn trước khi so sánh hoặc kiểm tra; nó không tự giới hạn chi phí parse. Sanitization giữ lại cấu trúc được cho phép trong nội dung có định dạng; nó cũng có thể tiêu tốn tài nguyên và cần giới hạn đầu vào. Output encoding bảo vệ dữ liệu ở ngữ cảnh đầu ra, không phải biện pháp chống parser bomb. Mỗi kỹ thuật giải quyết một vấn đề riêng và cần phối hợp với giới hạn tài nguyên.

## 3. Thiết kế ngân sách tài nguyên theo từng tầng

Không có một con số giới hạn phù hợp cho mọi hệ thống. Giá trị cần dựa trên hợp đồng API, dữ liệu hợp lệ lớn nhất, năng lực máy chủ, số request đồng thời và mức chi phí của parser. Hãy xác định ngân sách rõ ràng cho từng loại request và giới hạn tổng thể để nhiều request hợp lệ riêng lẻ không cộng dồn thành sự cố.

Một luồng kiểm soát tham khảo:

```mermaid
flowchart TD
    A[Client / nguồn không tin cậy] --> B[Gateway: byte, header, timeout, rate]
    B --> C[Parser: depth, tokens, parts, expansion]
    C --> D[Validation: schema, số phần tử, miền giá trị]
    D --> E[Business logic: CPU, fan-out, deadline]
    E --> F[Database / file / process]
    F --> G[Response có giới hạn và log an toàn]
    C -->|Vượt giới hạn| H[Từ chối và giải phóng tài nguyên]
    D -->|Không hợp lệ| H
    E -->|Hết ngân sách| H
```

Ngân sách nên bao gồm:

- **Byte:** kích thước request, body sau giải nén, từng file và tổng kích thước của mọi phần.
- **Cấu trúc:** độ sâu tối đa, số token/nút, số property, số phần tử array, số part và độ dài tên khóa/chuỗi.
- **Thời gian:** thời gian nhận request, parse, giải nén, validate và xử lý nghiệp vụ.
- **Bộ nhớ:** bộ nhớ tối đa cho một request, một parser hoặc một worker.
- **Đồng thời:** số tác vụ parse nặng, số worker, độ dài hàng đợi và số request trên mỗi client hoặc tài khoản.
- **Công việc phát sinh:** số truy vấn, số lời gọi dịch vụ, số file được mở hoặc số tiến trình được tạo từ một request.

Áp dụng cả giới hạn tuyệt đối và giới hạn tổng hợp. Ví dụ, một request được phép có tối đa 20 file, nhưng tổng kích thước tất cả file vẫn phải nằm trong ngân sách request. Một archive có giới hạn kích thước giải nén mỗi entry nhưng cũng cần giới hạn tổng kích thước giải nén và số entry. Chỉ giới hạn từng phần tử sẽ không ngăn được việc gửi rất nhiều phần tử nhỏ.

Đặt giới hạn tại gateway có thể từ chối sớm, nhưng backend vẫn cần giới hạn riêng vì request nội bộ, batch job hoặc đường gọi khác có thể bỏ qua gateway. Các tầng phải có hợp đồng nhất quán về đơn vị đo, thời điểm áp dụng và cách xử lý khi vượt ngưỡng.

## 4. Giới hạn độ sâu và kích thước cấu trúc JSON

JSON thường được dùng trong API và message queue. Một JSON body có thể chứa object, array, chuỗi và số lồng nhau. Độ sâu lớn có thể làm parser, validator, mapper, logger hoặc serializer dùng đệ quy vượt stack. Số lượng nút lớn có thể làm tăng bộ nhớ và thời gian duyệt, ngay cả khi độ sâu không lớn.

### Các giới hạn cần xác định

Với mỗi endpoint nhận JSON, hãy cân nhắc:

- Số byte tối đa của body trước khi parse.
- Độ sâu object/array tối đa mà hợp đồng API cần hỗ trợ.
- Tổng số token hoặc node tối đa trong một document.
- Số property tối đa trên mỗi object và tổng số property.
- Số phần tử tối đa trong mỗi array và tổng số phần tử.
- Độ dài tối đa của chuỗi, tên khóa và biểu diễn số.
- Số lượng khóa trùng lặp và chính sách từ chối khóa trùng.
- Thời gian và bộ nhớ tối đa cho parse, validate, mapping và serialize.

JSON Schema có các keyword như `maxItems`, `maxProperties`, `maxLength` và `maximum` để ràng buộc dữ liệu theo schema. Tuy nhiên, JSON Schema chuẩn không cung cấp một keyword `maxDepth` phổ quát để bảo đảm parser đã giới hạn độ sâu ngay trong lúc đọc byte. Độ sâu và số token cần được giới hạn ở parser hoặc streaming layer; schema validation sau parse chỉ là lớp bổ sung.

### Giới hạn ngay trong parser

Ưu tiên parser hỗ trợ giới hạn độ sâu, số token, kích thước chuỗi và thời gian xử lý. Nếu dùng streaming parser, có thể dừng ngay khi số tầng lồng hoặc số token vượt ngân sách, trước khi tạo toàn bộ cây object trong bộ nhớ.

Ví dụ dưới đây mô tả hợp đồng của một parser có giới hạn; tên hàm là minh họa, cần thay bằng API thực tế của thư viện được chọn:

```js
const limits = {
  maxBodyBytes: 1_000_000,
  maxDepth: 32,
  maxTokens: 50_000,
  maxStringBytes: 64_000,
  maxObjectProperties: 200,
  maxArrayItems: 500
};

// Parser phải thực thi các giới hạn trong lúc đọc stream.
const value = await boundedJsonParser.parse(requestStream, limits);
```

Đây là pseudocode thể hiện yêu cầu đối với parser, không phải API có sẵn của JavaScript. Cần kiểm tra tài liệu thư viện để xác nhận giới hạn được áp dụng trong lúc parse và lỗi vượt giới hạn sẽ dừng việc đọc/giải mã. Không được giả định rằng một tùy chọn có tên `maxDepth` tồn tại trong mọi thư viện.

### Kiểm tra cấu trúc sau parse như lớp phòng thủ bổ sung

Nếu đã có object JSON, ứng dụng có thể duyệt cấu trúc theo cách lặp (iterative) để giới hạn độ sâu và số node trước khi chạy business logic. Cách này tránh dùng thêm đệ quy trong chính validator:

```js
function assertBoundedJsonTree(root, maxDepth = 32, maxNodes = 50_000) {
  const stack = [{ value: root, depth: 0 }];
  let visited = 0;

  while (stack.length > 0) {
    const current = stack.pop();
    visited += 1;

    if (visited > maxNodes || current.depth > maxDepth) {
      throw new Error("JSON structure exceeds limits");
    }

    const value = current.value;
    if (value === null || typeof value !== "object") {
      continue;
    }

    const children = Array.isArray(value)
      ? value
      : Object.values(value);

    for (const child of children) {
      stack.push({ value: child, depth: current.depth + 1 });
    }
  }
}
```

Đoạn kiểm tra này chạy sau khi object đã được tạo. Nó hữu ích để giới hạn các bước tiếp theo và phát hiện cấu trúc ngoài hợp đồng, nhưng **không thay thế giới hạn độ sâu trong parser**: `JSON.parse()` đã hoàn thành trước khi hàm trên được gọi. Nếu dữ liệu không tin cậy có thể làm parser tiêu tốn quá nhiều tài nguyên, phải giới hạn byte và dùng parser có khả năng dừng sớm hoặc cô lập bước parse trong worker/process có ngân sách.

### Schema phải giới hạn cả chiều rộng lẫn chiều sâu

Ví dụ schema khái quát:

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["name", "items"],
  "properties": {
    "name": { "type": "string", "maxLength": 80 },
    "items": {
      "type": "array",
      "maxItems": 100,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "properties": {
          "code": { "type": "string", "maxLength": 40 },
          "quantity": { "type": "integer", "minimum": 1, "maximum": 1000 }
        },
        "required": ["code", "quantity"]
      }
    }
  }
}
```

Schema giới hạn trường và số phần tử theo nghiệp vụ. Nếu schema có `$ref`, recursive reference hoặc cấu trúc lồng tùy biến, validator vẫn cần ngân sách độ sâu, số bước và thời gian. Không cho phép người gửi tự cung cấp schema hoặc biểu thức validation tùy ý nếu hệ thống không có sandbox và giới hạn tương ứng.

## 5. Chống giải nén và archive bomb

Định dạng nén giúp tiết kiệm băng thông nhưng có thể khuếch đại dữ liệu rất lớn sau giải nén. Rủi ro xuất hiện ở HTTP content encoding, gzip, ZIP, tài liệu Office, PDF, ảnh và các định dạng chứa nội dung nén bên trong.

Không chỉ kiểm tra kích thước nén. Hãy giới hạn:

- Kích thước dữ liệu nén nhận vào.
- Tổng byte sau giải nén và byte sau giải nén của từng entry.
- Tỷ lệ giữa kích thước sau và trước giải nén, dùng như tín hiệu bổ sung.
- Số entry, số tầng archive lồng nhau và số file được xử lý.
- Độ sâu thư mục, độ dài tên entry và số metadata cần parse.
- Thời gian CPU, thời gian thực và bộ nhớ của tác vụ giải nén.

Tỷ lệ nén không đủ làm giới hạn duy nhất. Một archive có thể có tỷ lệ thấp nhưng tổng dữ liệu vẫn rất lớn; nhiều entry nhỏ có thể cộng dồn thành khối lượng đáng kể. Ngược lại, một số dữ liệu hợp lệ có tỷ lệ nén cao. Cần kết hợp giới hạn tuyệt đối, số lượng entry, thời gian và ngân sách tổng.

Giải nén theo stream và dừng ngay khi chạm ngưỡng; tránh đọc toàn bộ kết quả vào RAM trước khi kiểm tra. Không tự động giải nén archive lồng nhau không giới hạn. Nếu nghiệp vụ cần archive lồng, đặt giới hạn tầng và tổng ngân sách cho toàn bộ cây archive.

Khi giải nén file, không dùng tên entry do người gửi kiểm soát làm đường dẫn trực tiếp. Chuẩn hóa và kiểm tra đường dẫn cuối cùng nằm trong thư mục đích; xử lý symlink, tên trùng, dấu phân cách và race condition. Không cho phép ghi đè file nhạy cảm hoặc tạo đường dẫn thoát khỏi thư mục lưu trữ. Dùng thư mục tạm riêng với quyền tối thiểu, sau đó chỉ đưa file đã kiểm tra vào vùng lưu trữ chính.

## 6. XML, YAML và parser có tham chiếu hoặc mở rộng

Một số định dạng hỗ trợ entity, alias, reference hoặc cấu trúc lồng có thể mở rộng thành dữ liệu lớn hơn nhiều so với văn bản ban đầu. XML có thể sử dụng DTD và external entity; YAML có thể có alias và anchor. Cấu hình parser không an toàn có thể khiến một tài liệu nhỏ tạo ra nhiều bản sao dữ liệu, truy cập tài nguyên bên ngoài hoặc tiêu tốn CPU/bộ nhớ lớn.

Biện pháp phòng thủ:

- Với XML không cần DTD, tắt DTD và external entity; tắt XInclude nếu ứng dụng không dùng. Không cho parser truy cập file hoặc mạng theo khai báo trong tài liệu không tin cậy.
- Nếu nghiệp vụ cần entity hoặc reference, giới hạn số lượng, độ sâu, tổng kích thước mở rộng và thời gian xử lý; xác minh thư viện hỗ trợ các giới hạn đó.
- Với YAML, giới hạn alias/anchor, độ sâu, số node và kích thước scalar; cân nhắc dùng một tập con đơn giản của định dạng nếu không cần tính năng mở rộng.
- Không dùng parser cấu hình có quyền truy cập filesystem hoặc mạng rộng khi xử lý tài liệu do người dùng gửi.
- Giữ thư viện parser được cập nhật và chạy xử lý tài liệu trong môi trường hạn chế quyền.

Việc tắt external entity còn giúp giảm rủi ro truy cập tài nguyên nội bộ (XXE), nhưng không thay thế giới hạn tài nguyên. Một tài liệu không truy cập mạng vẫn có thể tiêu tốn CPU hoặc bộ nhớ qua cấu trúc lồng và mở rộng nội bộ.

## 7. Chống ReDoS và thuật toán xử lý có độ phức tạp cao

Regular Expression Denial of Service (ReDoS) xảy ra khi một regex có hành vi backtracking quá nhiều trên một chuỗi được tạo có chủ đích. Một biểu thức nhìn ngắn có thể khiến thời gian khớp tăng rất nhanh khi đầu vào dài hoặc gần khớp nhưng thất bại ở cuối. Nếu regex được dùng trong đường xử lý request, nhiều request có thể chiếm CPU của worker.

Nguyên tắc giảm rủi ro:

- Không nhận regex tùy ý từ người dùng trừ khi có nhu cầu rõ ràng và môi trường thực thi được cô lập.
- Ưu tiên parser chuyên dụng hoặc thao tác chuỗi có độ phức tạp dễ dự đoán cho định dạng có cấu trúc.
- Tránh các nhóm lặp lồng nhau hoặc nhánh có thể khớp cùng một đoạn theo nhiều cách; review regex có khả năng backtracking.
- Giới hạn độ dài chuỗi trước khi áp dụng regex và dùng engine có bảo đảm thời gian tuyến tính khi phù hợp.
- Nếu phải dùng engine có backtracking, đặt timeout hoặc giới hạn thực thi trong worker có thể kết thúc. Không dựa vào một timer trong cùng event loop để ngắt một phép tính đồng bộ đang chặn event loop.

Rủi ro thuật toán không chỉ nằm ở regex. Một validator có thể lặp qua cùng một cây dữ liệu nhiều lần; thao tác so sánh hoặc sắp xếp có thể trở nên đắt khi số phần tử tăng; một request có thể kích hoạt hàng nghìn truy vấn hoặc lời gọi dịch vụ. Hãy đánh giá độ phức tạp của toàn bộ pipeline, không chỉ parser ban đầu.

## 8. Tệp ảnh, PDF và định dạng đa phương tiện

Tệp có thể chứa kích thước khai báo, metadata, frame, layer, page hoặc object stream khiến parser cấp phát tài nguyên lớn. Ảnh có kích thước pixel rất lớn dù file nén nhỏ; ảnh động có nhiều frame; PDF có nhiều page hoặc object; tài liệu có nhiều embedded file hoặc cấu trúc tham chiếu phức tạp.

Với ảnh, giới hạn kích thước byte, chiều rộng, chiều cao, tổng số pixel, số frame, tổng dung lượng sau decode và thời gian xử lý. Kiểm tra các giá trị trước khi cấp phát buffer lớn nếu thư viện cho phép. Không chỉ tin metadata khai báo; parser cần xác minh tính nhất quán trong lúc đọc dữ liệu.

Với PDF và tài liệu, giới hạn số page, object, embedded file, kích thước stream giải nén, độ sâu cấu trúc và thời gian render/convert. Dùng thư viện được cập nhật, chạy trong worker hoặc sandbox không có quyền truy cập dữ liệu nhạy cảm hay mạng nội bộ. Nếu chức năng chỉ cần trích xuất văn bản, tránh render đầy đủ mọi trang hoặc thực thi macro/script.

Tách parser đa phương tiện khỏi tiến trình web chính giúp lỗi hoặc tác vụ tốn tài nguyên không làm cạn toàn bộ worker phục vụ API. Worker cần giới hạn CPU, memory, số tác vụ đồng thời và thời gian; khi hết ngân sách, kết thúc tác vụ và dọn file tạm.

## 9. Multipart, API và công việc phát sinh

Một request multipart có thể chứa nhiều part, header part dài, nhiều trường trùng tên hoặc nhiều file. Giới hạn số part, số file, kích thước từng file, tổng kích thước, độ dài header part và thời gian đọc. Dùng parser streaming để không giữ toàn bộ body trong bộ nhớ. Kiểm tra cấu trúc và từ chối trường trùng lặp nếu hợp đồng API yêu cầu một giá trị duy nhất.

Với API JSON, giới hạn độ sâu, số phần tử và số trường như phần trước. Với API truy vấn hoặc filter, giới hạn độ sâu truy vấn, số node, số nhánh, kích thước page và tổng chi phí dự kiến. Nếu một request có thể gọi nhiều dịch vụ, đặt giới hạn fan-out và deadline tổng; không để mỗi bước tự tạo thêm công việc mà không tính vào ngân sách request.

Các biện pháp vận hành quan trọng:

- Dùng queue có giới hạn và backpressure; từ chối hoặc trì hoãn công việc mới khi hàng đợi đầy.
- Giới hạn số worker thực hiện parse nặng và số tác vụ đồng thời trên mỗi tenant/client.
- Áp dụng rate limit theo danh tính, địa chỉ mạng hoặc quota phù hợp; tránh chỉ dựa vào IP nếu người dùng dùng chung NAT.
- Gắn deadline tổng cho request và truyền thời hạn còn lại tới các dịch vụ phía sau.
- Hủy các tác vụ con khi request bị hủy hoặc deadline hết, nếu thư viện hỗ trợ cancellation.
- Dùng process/container riêng với CPU, memory và filesystem hạn chế cho parser rủi ro cao.

Rate limit không thay thế giới hạn chi phí mỗi request. Một request duy nhất vẫn có thể làm cạn CPU nếu parser không có ngân sách; ngược lại, giới hạn mỗi request không ngăn được nhiều request vừa phải chạy đồng thời vượt năng lực tổng thể.

## 10. Ví dụ thiết kế một pipeline có giới hạn

Một pipeline nhận JSON và tệp đính kèm có thể thực hiện các bước sau:

1. Gateway giới hạn kích thước header/body, thời gian nhận, số request đồng thời và tốc độ gửi.
2. Server đọc body theo stream; bộ đếm byte dừng ngay khi vượt giới hạn. Không buffer vô hạn rồi mới kiểm tra.
3. Parser JSON có giới hạn độ sâu, token, độ dài chuỗi và số phần tử; parser multipart giới hạn part, header và tổng kích thước file.
4. Ứng dụng validate schema và quy tắc nghiệp vụ trên object đã parse; các bước duyệt cây có giới hạn node và dùng vòng lặp khi cấu trúc có thể sâu.
5. Tệp được lưu tạm với tên do máy chủ tạo, phân tích trong worker bị giới hạn tài nguyên và chỉ chuyển sang vùng lưu trữ chính sau khi kiểm tra.
6. Business logic giới hạn số truy vấn, fan-out, thời gian và bộ nhớ; không để một input kích hoạt công việc không giới hạn.
7. Response chỉ chứa trường cần thiết; log ghi mã lỗi, kích thước, thời gian và mã tương quan, không ghi toàn bộ body hoặc bí mật.

Ví dụ minh họa bộ đọc stream có giới hạn byte trong Node.js:

```js
async function readBodyWithLimit(stream, maxBytes) {
  const chunks = [];
  let totalBytes = 0;

  for await (const chunk of stream) {
    totalBytes += chunk.length;
    if (totalBytes > maxBytes) {
      throw new Error("Request body exceeds byte limit");
    }
    chunks.push(chunk);
  }

  return Buffer.concat(chunks, totalBytes);
}
```

Đoạn mã chỉ minh họa giới hạn byte khi đọc stream; nó vẫn buffer toàn bộ body trong RAM tối đa bằng `maxBytes`. Với tệp lớn hoặc luồng có thể xử lý trực tiếp, hãy chuyển dữ liệu qua stream tới parser hoặc vùng lưu tạm có giới hạn thay vì giữ toàn bộ trong bộ nhớ. Việc kiểm tra byte không thay thế giới hạn độ sâu, số token, thời gian parse hoặc giới hạn sau giải nén.

## 11. Xử lý khi vượt giới hạn

Khi một giới hạn bị vượt, ứng dụng cần dừng công việc sớm, giải phóng tài nguyên và trả kết quả nhất quán. Không cố gắng tiếp tục parse phần còn lại sau khi parser đã báo vượt giới hạn. Không tự động nới giới hạn hoặc retry cùng input vì điều đó có thể lặp lại chi phí.

Tùy hợp đồng API, có thể trả `413 Payload Too Large` khi body vượt giới hạn kích thước, `400 Bad Request` khi cú pháp hoặc framing không hợp lệ, hoặc `422 Unprocessable Content` khi cấu trúc hợp lệ về cú pháp nhưng vi phạm schema/nghiệp vụ. Dùng `429 Too Many Requests` khi áp dụng quota hoặc rate limit. Không đưa stack trace, nội dung parser nội bộ hoặc chi tiết cấu hình nhạy cảm vào response.

Log và metric nên ghi nhận:

- Mã tương quan request, endpoint và loại parser.
- Kích thước byte nhận vào và kích thước sau giải nén nếu có.
- Độ sâu, số token/part/node hoặc số lượng phần tử tại thời điểm dừng, nếu parser cung cấp.
- Thời gian parse/validate, CPU và bộ nhớ theo worker hoặc tác vụ.
- Loại giới hạn bị vượt và mã lỗi đã phân loại.
- Tỷ lệ request bị từ chối, độ dài hàng đợi và số worker bận.

Không ghi toàn bộ request body, token, mật khẩu, cookie, nội dung tệp hoặc dữ liệu cá nhân chỉ để chẩn đoán. Nếu cần mẫu tái hiện, lưu trong hệ thống kiểm thử có kiểm soát, che dữ liệu nhạy cảm, giới hạn quyền truy cập và thời hạn lưu. Log có cấu trúc cũng cần giới hạn độ dài trường và xử lý ký tự điều khiển để tránh log injection.

## 12. Kiểm thử và rà soát giới hạn

Giới hạn cần được kiểm thử ở ngay ngưỡng, dưới ngưỡng và vượt ngưỡng. Không chỉ xác nhận response code; cần đo thời gian, CPU, memory, khả năng giải phóng tài nguyên và ảnh hưởng đến request hợp lệ chạy đồng thời.

Ma trận kiểm thử nên bao gồm:

| Loại đầu vào | Trường hợp cần thử | Kết quả mong đợi |
|---|---|---|
| JSON | Độ sâu sát ngưỡng và vượt ngưỡng; array/object rất rộng; chuỗi dài; nhiều token | Parser dừng đúng giới hạn, không tràn stack hoặc tăng bộ nhớ không kiểm soát |
| Schema | Recursive reference, nhiều lỗi validation, trường thừa và trường lặp | Validator có giới hạn bước/thời gian; lỗi được trả có kiểm soát |
| Nén/archive | Dữ liệu nén nhỏ nhưng giải nén lớn; nhiều entry; archive lồng; entry rất lớn | Dừng theo byte tổng, số entry, tầng lồng và thời gian |
| XML/YAML | Entity/alias/reference nhiều, cấu trúc sâu, tài liệu lớn | External access bị tắt nếu không cần; mở rộng và độ sâu bị giới hạn |
| Regex | Chuỗi dài, trường hợp gần khớp và đầu vào biên | Thời gian xử lý ổn định; engine hoặc timeout ngăn tác vụ kéo dài |
| Ảnh/PDF | Kích thước khai báo lớn, nhiều frame/page/object, metadata phức tạp | Parser chạy trong ngân sách và worker có thể kết thúc khi quá hạn |
| Multipart | Nhiều part, header dài, file lớn, tổng file lớn | Streaming parser dừng khi vượt số part/byte/time |
| Tải đồng thời | Nhiều request mỗi request ở sát giới hạn | Queue, concurrency và quota bảo vệ năng lực tổng thể |

Thực hiện kiểm thử tải và fuzzing trong môi trường riêng có quota; không chạy corpus gây tốn tài nguyên trên production. Lưu các trường hợp đã phát hiện thành regression test. Khi nâng cấp parser, runtime hoặc proxy, chạy lại kiểm thử vì hành vi và chi phí xử lý có thể thay đổi.

## 13. Sai lầm thường gặp

| Sai lầm | Vì sao không đủ | Cách xử lý |
|---|---|---|
| Chỉ giới hạn kích thước request | Input nhỏ có thể mở rộng thành cấu trúc hoặc dữ liệu rất lớn | Giới hạn byte, depth, token, node, expansion và thời gian |
| Parse xong mới kiểm tra độ sâu | Parser đã phải tạo cấu trúc và có thể cạn tài nguyên | Dùng parser/streaming layer có giới hạn trong lúc parse; kiểm tra sau parse chỉ bổ sung |
| Chỉ đặt `maxItems` trong schema | Không giới hạn độ sâu parser, token hoặc chi phí validate | Kết hợp giới hạn parser với schema và ngân sách validator |
| Chỉ dùng tỷ lệ nén | Không giới hạn tổng byte, entry hoặc archive lồng | Dùng cả giới hạn tuyệt đối, tổng, số lượng, tầng và thời gian |
| Chạy parser nặng trong web worker chính | Một tác vụ đồng bộ có thể chặn nhiều request | Cô lập worker/process và giới hạn CPU, memory, concurrency |
| Đặt timeout nhưng không thể hủy công việc | Timer không ngắt được phép tính đồng bộ đang chặn event loop | Dùng API hỗ trợ cancellation hoặc worker/process có thể kết thúc |
| Chỉ rate limit theo IP | Một request có thể rất đắt; nhiều người dùng có thể chung IP | Giới hạn chi phí mỗi request và quota theo danh tính/tài nguyên |
| Log toàn bộ input khi lỗi | Có thể gây rò rỉ dữ liệu và làm log phình lớn | Log metadata, mã lỗi, kích thước và correlation ID |

## 14. Checklist thiết kế và review

- [ ] Có giới hạn byte cho request, header, body, từng file và tổng file.
- [ ] Có giới hạn độ sâu, số token/node, số property, số item và độ dài chuỗi cho parser phù hợp.
- [ ] Giới hạn được áp dụng trong lúc parse/stream, trước khi tạo toàn bộ cấu trúc lớn.
- [ ] Validator và mapper có giới hạn độ sâu, số bước và thời gian riêng.
- [ ] Giải nén có giới hạn byte trước/sau, tỷ lệ bổ trợ, số entry, tầng lồng và thời gian.
- [ ] XML/YAML parser không mở rộng entity/alias hoặc truy cập tài nguyên ngoài hợp đồng.
- [ ] Regex và thuật toán xử lý có độ phức tạp dự đoán được; input có giới hạn độ dài.
- [ ] Parser ảnh/PDF/tệp chạy với quyền tối thiểu và ngân sách CPU/memory riêng.
- [ ] Có queue, backpressure, concurrency limit, deadline và cơ chế hủy tác vụ.
- [ ] Hành vi khi vượt ngưỡng nhất quán, dừng sớm và giải phóng tài nguyên.
- [ ] Log/metric đủ giám sát nhưng không lưu raw payload hoặc bí mật không cần thiết.
- [ ] Có kiểm thử ngay dưới, tại và trên ngưỡng; có regression test sau khi cập nhật parser.

## Kết luận

Parser bomb và input gây CPU exhaustion khai thác khoảng cách giữa kích thước đầu vào với chi phí parse hoặc xử lý mà nó tạo ra. Phòng thủ cần giới hạn theo nhiều chiều: byte, độ sâu, số nút/token, kích thước sau giải nén, thời gian, bộ nhớ, concurrency và công việc phát sinh. Đặt giới hạn ngay tại parser hoặc streaming layer để dừng sớm; tiếp tục giới hạn schema validation và business logic; cô lập parser rủi ro cao; đồng thời theo dõi và kiểm thử hành vi khi vượt ngưỡng. Với JSON, kiểm tra độ sâu sau `JSON.parse()` chỉ là lớp bổ sung, vì parser đã chạy xong. Thiết kế an toàn phải bảo đảm một input không thể buộc ứng dụng thực hiện lượng công việc vượt quá ngân sách đã định.
