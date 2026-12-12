# Giới hạn depth, size và thời gian parse

Serialization chuyển dữ liệu trong bộ nhớ thành một định dạng có thể lưu trữ hoặc truyền qua mạng. Deserialization đọc định dạng đó và tạo lại object, array, string hoặc cấu trúc tương ứng. Đây là ranh giới quan trọng giữa dữ liệu bên ngoài và bộ nhớ của ứng dụng. Một payload có cú pháp hợp lệ vẫn có thể tiêu thụ quá nhiều CPU, RAM, stack, file descriptor hoặc thời gian xử lý.

Kẻ tấn công không cần gửi một payload sai cú pháp. Một JSON document rất sâu, một array có hàng triệu phần tử, một string khổng lồ, một XML có cấu trúc phức tạp, một YAML có alias lặp hoặc một file nén có tỷ lệ giải nén cực lớn đều có thể làm parser hoặc các bước xử lý tiếp theo cạn tài nguyên. Đây là nhóm rủi ro thường được gọi là parser resource exhaustion hoặc deserialization denial of service.

Cần áp dụng giới hạn ở nhiều lớp: giới hạn byte trước khi parse, giới hạn kích thước sau giải nén, giới hạn depth và số node/token trong parser, giới hạn độ dài string và collection, cùng deadline thời gian và concurrency. Validation schema sau khi parse vẫn cần thiết, nhưng không thể thay thế giới hạn parser vì ứng dụng có thể đã tiêu tốn hết tài nguyên trước khi tới bước validation.

Bài học này trình bày cách thiết kế ngân sách tài nguyên cho quá trình parse, chọn giới hạn phù hợp theo endpoint và định dạng, xử lý parser đồng bộ/streaming, tránh các dạng payload gây bùng nổ tài nguyên và kiểm thử các ranh giới một cách có kiểm soát.

## 1. Vì sao dữ liệu hợp lệ vẫn có thể nguy hiểm?

Parser phải đọc byte, nhận diện token, tạo cấu trúc và cấp phát bộ nhớ. Sau khi parse, ứng dụng thường còn phải validate schema, chuyển đổi kiểu, resolve reference, tính toán hoặc lưu dữ liệu. Một payload có thể hợp lệ về cú pháp nhưng vượt xa khả năng tài nguyên mà endpoint được thiết kế để cung cấp.

Ví dụ các dạng đầu vào:

| Dạng dữ liệu | Cấu trúc gây tốn tài nguyên | Hậu quả có thể xảy ra |
|---|---|---|
| JSON sâu | Object hoặc array lồng nhiều tầng | Đệ quy sâu, stack exhaustion, parser chậm |
| JSON rộng | Object có rất nhiều key hoặc array có nhiều phần tử | Tốn RAM, CPU và thời gian validate |
| String lớn | Một field chứa hàng chục MB text | Cấp phát bộ nhớ lớn, copy nhiều lần |
| Token lớn | Number, key hoặc string không có giới hạn | Parser và validator xử lý quá lâu |
| XML phức tạp | Node sâu/rộng, entity hoặc DTD | Tăng bộ nhớ, CPU hoặc truy cập tài nguyên ngoài |
| YAML alias | Nhiều alias tham chiếu tới cấu trúc lặp | Mở rộng cấu trúc lớn hoặc xử lý graph phức tạp |
| Payload nén | Kích thước sau giải nén lớn hơn nhiều so với dữ liệu truyền | Decompression bomb và disk/memory exhaustion |
| Object graph | Reference, polymorphic type hoặc vòng lặp | Tạo object không mong muốn, recursion hoặc gadget chain |

Không nên đánh giá độ an toàn chỉ bằng việc parser trả về thành công. Một payload có thể parse được nhưng tiêu tốn hàng giây CPU, hàng trăm MB RAM hoặc tạo một object graph mà các bước tiếp theo xử lý theo cấp số nhân.

Mục tiêu không phải đặt giới hạn nhỏ nhất có thể. Mục tiêu là xác định hợp đồng dữ liệu thực sự của endpoint, cấp đủ ngân sách cho request hợp lệ và từ chối sớm dữ liệu vượt ngân sách trước khi nó ảnh hưởng đến dịch vụ.

## 2. Bốn loại ngân sách cần có

Một thiết kế tốt tách ít nhất bốn loại giới hạn:

1. **Size budget:** số byte nhận vào, số byte sau giải nén, độ dài token/string và kích thước object.
2. **Structure budget:** độ sâu lồng nhau, số node, số field, số phần tử collection và số reference.
3. **Time budget:** thời gian đọc body, thời gian parse, thời gian validate và deadline tổng của request.
4. **Concurrency budget:** số request đang parse đồng thời, số worker và tổng tài nguyên dành cho parser.

Các giới hạn bổ sung có thể cần theo định dạng: số entity XML, số YAML alias, số archive entry, số multipart part, số trường lặp, độ dài số, kích thước binary field hoặc số loại polymorphic được phép.

| Lớp | Câu hỏi cần trả lời | Ví dụ kiểm soát |
|---|---|---|
| Transport | Client có thể gửi bao nhiêu byte? | Request body limit, read timeout |
| Decompression | Dữ liệu mở rộng thành bao nhiêu byte? | Expanded size cap, ratio cap |
| Parser | Cấu trúc phức tạp đến đâu? | Max depth, token, node, alias |
| Schema | Giá trị nghiệp vụ có hợp lệ không? | Required fields, enum, range, array length |
| Processing | Các bước sau parse có thể chạy bao lâu? | Deadline, bounded work, cancellation |
| Runtime | Bao nhiêu request cùng parse? | Semaphore, worker pool, queue limit |

Một size limit ở transport không thay thế structure limit. Một payload nhỏ có thể lồng rất sâu. Ngược lại, một JSON phẳng có thể chứa một array cực rộng. Cần kiểm soát các chiều độc lập.

## 3. Giới hạn byte trước khi parse

Bước đầu tiên là giới hạn kích thước request body trước khi chuyển toàn bộ nội dung thành string hoặc object. Nếu ứng dụng đọc toàn bộ body vào RAM rồi mới kiểm tra length, giới hạn được áp dụng quá muộn.

Các nguyên tắc:

- Đặt maximum request body size tại edge/proxy và application server.
- Đếm byte thực nhận từ stream, không tin riêng Content-Length do client khai báo.
- Áp dụng limit cả khi request dùng chunked transfer hoặc streaming.
- Dừng đọc ngay khi vượt giới hạn; hủy stream và giải phóng buffer.
- Không nối các chunk vào một buffer không giới hạn.
- Giới hạn header riêng với body; header size không nằm trong body budget.
- Chọn giới hạn riêng cho endpoint JSON nhỏ, upload lớn và streaming.

Ví dụ pseudocode đọc stream có giới hạn:

~~~javascript
async function readBodyWithLimit(stream, maxBytes, signal) {
  const chunks = [];
  let total = 0;

  for await (const chunk of stream) {
    if (signal?.aborted) {
      throw new Error("request_aborted");
    }

    total += chunk.byteLength;
    if (total > maxBytes) {
      throw new Error("body_too_large");
    }

    chunks.push(chunk);
  }

  return concatenate(chunks, total);
}
~~~

Đây là pseudocode. Trong ứng dụng thật, cần dùng API stream của runtime, hủy stream khi vượt giới hạn và bảo đảm các chunk đã lưu được giải phóng. Nếu mục tiêu là streaming parse, không cần giữ toàn bộ chunks trong RAM; có thể đưa từng chunk cho parser có giới hạn.

### Không tin Content-Length

Content-Length là metadata của request, không phải bằng chứng rằng body thực tế có đúng số byte đó. Request có thể không có Content-Length, có framing khác hoặc đi qua proxy đã buffer/chuyển đổi. Server phải enforce limit trên số byte thực tế được nhận và xử lý framing theo HTTP server/proxy.

Nếu Content-Length lớn hơn limit, có thể từ chối sớm. Nếu nhỏ hơn nhưng stream thực tế vượt limit, vẫn phải dừng khi đếm byte đạt ngưỡng. Không cho phép body vô hạn chỉ vì header thiếu hoặc không đáng tin.

## 4. Byte, ký tự và kích thước sau giải nén

Độ dài string trong ngôn ngữ lập trình không nhất thiết bằng số byte truyền qua mạng. Unicode có thể dùng nhiều byte trong UTF-8; một số runtime đếm UTF-16 code units, code points hoặc byte tùy API. Cần xác định rõ từng giới hạn đang đo đại lượng nào.

Nên phân biệt:

- **Wire bytes:** số byte nhận qua network.
- **Decompressed bytes:** số byte sau giải nén.
- **Decoded characters:** số ký tự sau giải mã charset.
- **Parser tokens/nodes:** số phần tử cấu trúc mà parser tạo.
- **In-memory size:** dung lượng thực tế object và overhead runtime.

Không thể suy ra in-memory size chỉ từ byte JSON. Một JSON nhỏ có thể tạo rất nhiều object và property; mỗi object có overhead riêng. Một string có thể bị copy nhiều lần trong decoder, parser, validator và application model.

### Payload nén và decompression bomb

Nếu API chấp nhận gzip, brotli hoặc định dạng nén khác, phải giới hạn cả compressed size lẫn expanded size. Một payload nhỏ trên mạng có thể mở rộng thành dữ liệu rất lớn.

Kiểm soát cần có:

- Giới hạn số byte nén nhận vào.
- Giới hạn tổng byte sau giải nén.
- Giới hạn tỷ lệ mở rộng nếu phù hợp với định dạng và workload.
- Giới hạn thời gian giải nén.
- Giới hạn số lớp nén hoặc archive lồng nhau.
- Giải nén theo stream với counter, không ghi vô hạn vào RAM hoặc disk.
- Dừng ngay khi expanded size hoặc deadline vượt ngưỡng.

Không chỉ kiểm tra file extension hoặc Content-Type để quyết định nội dung có nén hay không. Xác định encoding từ giao thức được hỗ trợ và xử lý lỗi framing rõ ràng.

## 5. Giới hạn độ sâu cấu trúc (maximum depth)

Depth là số tầng lồng nhau trong cấu trúc dữ liệu. Ví dụ object chứa object khác, hoặc array chứa object rồi object lại chứa array. Một payload có thể rất nhỏ nhưng tạo chuỗi lồng sâu đến hàng nghìn tầng.

Độ sâu lớn có thể gây:

- Stack overflow trong parser đệ quy.
- Tăng chi phí traversal và validation.
- Recursion error khi serialize lại hoặc log object.
- Khó khăn khi mapping sang model hoặc database.
- Tăng chi phí xử lý nếu mỗi tầng kích hoạt validation hoặc transformation.

Cần xác định cách đếm depth rõ ràng. Một quy ước phổ biến là root container có depth 1; mỗi object/array lồng bên trong tăng depth thêm 1. Tuy nhiên parser khác nhau có thể định nghĩa khác, nên test phải khớp implementation thực tế.

Ví dụ cấu trúc:

~~~json
{
  "profile": {
    "preferences": {
      "display": {
        "theme": "dark"
      }
    }
  }
}
~~~

Nếu root object là depth 1, profile là depth 2, preferences depth 3 và display depth 4. Một giới hạn maxDepth=4 sẽ chấp nhận cấu trúc này theo quy ước trên; parser khác có thể tính root khác nên cần xác minh.

### Đặt giới hạn ở parser, không chỉ sau parse

Nếu parser tạo xong object graph rồi ứng dụng mới duyệt để đếm depth, payload đã có thể làm parser tràn stack hoặc tiêu tốn bộ nhớ. Ưu tiên parser có tùy chọn maximum depth hoặc streaming parser cho phép đếm depth trong lúc đọc token.

Nếu parser không có depth limit:

- Giới hạn byte trước parse.
- Cân nhắc parser streaming hoặc parser khác có giới hạn rõ.
- Chạy parse trong worker/process có giới hạn stack, memory và thời gian nếu dữ liệu rủi ro cao.
- Không tự viết một regex để đếm ngoặc trước parse; chuỗi JSON, escape và grammar lồng nhau khiến cách làm này không đáng tin.
- Kiểm tra depth trong bước tokenization/parser thay vì chỉ ở model đã tạo.

Không nâng giới hạn depth chỉ để chấp nhận một payload lỗi. Hãy xác định độ sâu tối đa mà schema nghiệp vụ thực sự cần.

## 6. Giới hạn độ rộng, số node và số phần tử

Depth không đủ. Một object ở depth thấp vẫn có thể chứa hàng trăm nghìn key; một array phẳng vẫn có thể chứa hàng triệu phần tử.

Cần giới hạn:

- Số property tối đa trong một object.
- Số phần tử tối đa trong một array.
- Tổng số node/token trong toàn document.
- Tổng số key và tổng độ dài key.
- Số collection lồng nhau.
- Số reference/alias nếu định dạng hỗ trợ.
- Số multipart part hoặc archive entry nếu parser xử lý các container này.

Ví dụ một array có 500.000 phần tử primitive không sâu nhưng vẫn tốn RAM, CPU cho validation và có thể tạo hàng trăm nghìn database operation. Một object có rất nhiều key ngắn cũng có overhead lớn hơn nhiều so với số byte văn bản.

Schema validation sau parse nên có giới hạn maxItems, maxProperties, maxLength và các constraint tương tự. Tuy nhiên, nếu parser đã tạo toàn bộ collection trước khi schema validator chạy, cần thêm parser-level token/node limit hoặc streaming validation để dừng sớm.

## 7. Giới hạn độ dài token và field

Một document có thể không lớn tổng thể nhưng chứa một token đơn cực dài. Ví dụ key dài, string lớn hoặc số có hàng triệu chữ số.

Giới hạn nên có:

- Maximum string length theo field.
- Maximum property/key length.
- Maximum numeric token length.
- Maximum binary/base64 field size.
- Maximum tổng số ký tự và byte sau decode.
- Maximum số phần tử trong danh sách enum hoặc map.

Kiểm tra theo field sau parse giúp bảo vệ nghiệp vụ, nhưng parser vẫn phải đọc token trước khi tạo string. Với field có khả năng rất lớn, dùng parser streaming có token length limit hoặc giới hạn tổng body nhỏ đủ để ngăn token quá lớn.

Đối với số, không chỉ kiểm tra giá trị sau khi chuyển kiểu. Một numeric literal có hàng triệu chữ số có thể làm parser tốn CPU hoặc bị làm tròn khi chuyển sang floating-point. Đặt giới hạn độ dài literal, kiểm tra range và dùng decimal/integer representation phù hợp với hợp đồng dữ liệu.

## 8. Giới hạn thời gian parse và tổng deadline

Một request có thể có kích thước dưới maximum nhưng vẫn khiến parser tốn CPU rất lâu do cấu trúc phức tạp, token bất thường hoặc thuật toán có độ phức tạp cao. Vì vậy cần time budget.

Phân biệt:

- **Read timeout:** giới hạn thời gian client gửi body.
- **Parse deadline:** giới hạn thời gian parser xử lý dữ liệu.
- **Validation deadline:** giới hạn thời gian kiểm tra schema và business rules.
- **Request deadline:** tổng thời gian từ khi nhận request đến khi kết thúc xử lý.
- **Queue wait deadline:** giới hạn thời gian chờ worker parser.

Không cộng các timeout riêng thành các khoảng độc lập không giới hạn. Các bước phải dùng chung một deadline tổng hoặc ngân sách còn lại. Nếu body đã mất gần hết request budget, parser không được tự bắt đầu một deadline mới dài hơn.

### Parser đồng bộ và timeout

Một điểm dễ bỏ sót: một số API parse đồng bộ, ví dụ một lời gọi parse JSON toàn bộ trong event loop, không thể bị một timer trong cùng event loop ngắt giữa chừng. Nếu parse đang chiếm CPU, callback timeout có thể không được chạy cho tới khi parse kết thúc.

Để enforce thời gian cho công việc CPU-bound:

- Dùng parser streaming có cancellation hoặc giới hạn công việc nếu có.
- Chạy parse trong worker thread/process có thể terminate.
- Đặt memory/CPU quota ở process/container khi phù hợp.
- Truyền deadline từ request xuống worker.
- Giới hạn kích thước và cấu trúc trước khi đưa vào parser.
- Khi hết deadline, hủy công việc và bỏ kết quả parse dở.

Không dựa vào Promise.race với timer để kết luận một hàm parse đồng bộ đã bị dừng. Promise có thể trả timeout cho caller nhưng tác vụ CPU vẫn tiếp tục chiếm event loop hoặc worker.

## 9. Streaming parse và backpressure

Streaming parser đọc và xử lý từng phần dữ liệu thay vì giữ toàn bộ document trong bộ nhớ. Đây là lựa chọn phù hợp với file hoặc payload lớn nếu định dạng và nghiệp vụ cho phép xử lý tuần tự.

Lợi ích:

- Giảm peak memory.
- Có thể kiểm tra size, depth và token count trong khi đọc.
- Có thể dừng ngay khi vượt budget.
- Hỗ trợ backpressure giữa network, parser và downstream.
- Không phải tạo toàn bộ object graph nếu ứng dụng chỉ cần một số record.

Tuy nhiên streaming không tự bảo đảm an toàn. Một parser streaming vẫn có thể cho phép token rất dài, depth lớn hoặc tổng số record không giới hạn. Phải cấu hình counter và deadline.

Mô hình:

~~~text
Request stream
     |
     v
Byte counter + body deadline
     |
     v
Decompression limit (if enabled)
     |
     v
Streaming parser
  - max depth
  - max token length
  - max node count
  - parse deadline
     |
     v
Schema validation per record
     |
     v
Bounded queue / downstream consumer
~~~

Backpressure cần được giữ xuyên suốt. Nếu parser nhanh hơn database hoặc queue downstream, không tích lũy mọi record trong một mảng không giới hạn. Dùng bounded queue, tạm dừng đọc khi downstream bận và hủy stream nếu deadline hoặc quota vượt ngưỡng.

## 10. Schema validation phải đi cùng parser limits

Parser xác nhận cú pháp và tạo cấu trúc. Schema validation kiểm tra dữ liệu có đúng hình dạng nghiệp vụ hay không. Hai bước có mục tiêu khác nhau.

Ví dụ schema có thể yêu cầu:

- items là array tối đa 100 phần tử.
- name là string tối đa 120 ký tự.
- quantity là integer trong một range xác định.
- metadata chỉ chứa một tập key được phép.
- tags có số phần tử và độ dài từng tag giới hạn.
- Không cho phép field lạ hoặc polymorphic type không được khai báo.

Schema validation giúp giới hạn cấu trúc ứng dụng chấp nhận, nhưng không thay parser limits. Nếu parser đã tạo một array vài triệu phần tử, validator có thể tiêu tốn thêm RAM và CPU khi từ chối.

Cách tốt nhất là đưa một số constraint vào streaming parser hoặc decoder khi hỗ trợ, sau đó chạy schema validation đầy đủ trên object đã parse. Với payload lớn, validate từng record hoặc từng chunk thay vì đợi toàn bộ document.

## 11. Các định dạng cần chú ý riêng

### JSON

JSON có object, array, string, number, boolean và null. Đặt giới hạn body bytes, depth, tổng token/node, object properties, array items, string/key length và numeric token length. Quyết định cách xử lý duplicate keys; không để các tầng khác nhau chọn giá trị khác nhau. Không dùng một parser tạo object graph không giới hạn rồi mới kiểm tra.

Một số JSON parser mặc định không cung cấp mọi loại limit. Kiểm tra tài liệu thư viện; nếu thiếu depth/token cap, cân nhắc streaming parser hoặc cô lập việc parse trong worker có giới hạn.

### XML

XML có thể tham chiếu entity và DTD. Với dữ liệu không tin cậy, tắt DTD và external entity resolution nếu nghiệp vụ không cần. Điều này giúp ngăn XXE và một số dạng entity expansion. Cũng cần giới hạn document size, depth, node count, attribute count, text node size và thời gian parse.

Nếu cần xử lý DTD vì tương thích, phải có policy riêng, resolver allowlist, không truy cập file/network tùy ý và giới hạn entity expansion. Không bật external entity chỉ để parser chấp nhận mọi tài liệu.

### YAML

YAML hỗ trợ anchor và alias, có thể tạo graph tham chiếu hoặc mở rộng cấu trúc. Cần giới hạn alias count, expansion size, depth và node count; cân nhắc tắt alias nếu ứng dụng không cần. Chỉ dùng safe loader không thực thi object constructor tùy ý. Không dùng YAML loader cho phép instantiate class theo tag do input cung cấp.

### Binary serialization và object mapping

Định dạng binary có thể có length prefix, nested message, reference hoặc type metadata. Kiểm tra length trước khi cấp phát buffer, giới hạn nesting/repeated fields và chỉ cho phép type đã định nghĩa. Tránh generic object deserialization có thể instantiate class tùy ý hoặc kích hoạt gadget chain. Dùng DTO/schema cố định và mapping tường minh.

### Archive và file container

Archive không phải serialization format của object, nhưng thường được xử lý cùng pipeline upload. Giới hạn số entry, tổng expanded bytes, kích thước mỗi entry, độ sâu đường dẫn và thời gian giải nén. Chống path traversal, symlink escape và nested archive expansion.

## 12. Tránh polymorphic deserialization không kiểm soát

Một số serializer cho phép payload chỉ định type/class sẽ được khởi tạo. Nếu ứng dụng tin type metadata từ input, client có thể yêu cầu tạo class ngoài hợp đồng, dẫn tới hành vi constructor, callback hoặc gadget chain ngoài dự kiến.

Nguyên tắc:

- Không bật default typing hoặc arbitrary type resolution cho dữ liệu không tin cậy.
- Dùng DTO và schema cố định.
- Nếu polymorphism cần thiết, dùng discriminator nằm trong allowlist type cụ thể.
- Map discriminator sang constructor do ứng dụng kiểm soát.
- Không resolve class name từ chuỗi tùy ý hoặc tên package trong payload.
- Kiểm tra version và field trước khi chuyển sang model nghiệp vụ.
- Giới hạn depth/size/time giống mọi định dạng khác.

Parser resource limits không thay thế việc kiểm soát type. Một payload nhỏ vẫn có thể gây hành vi nguy hiểm nếu nó được phép chọn class không an toàn.

## 13. Chọn limit theo hợp đồng endpoint

Không có một con số depth, size hoặc timeout phù hợp cho mọi endpoint. Cần căn cứ vào dữ liệu hợp lệ lớn nhất, độ trễ mạng, khả năng server, giới hạn proxy và chi phí downstream.

Ví dụ ma trận chính sách minh họa:

| Loại endpoint | Body budget | Structure budget | Time budget |
|---|---|---|---|
| JSON API nhỏ | Vài trăm KB hoặc thấp hơn theo hợp đồng | Depth thấp, array/property count nhỏ | Deadline ngắn |
| Bulk import | Lớn hơn, có quota riêng | Streaming, giới hạn record và field | Deadline dài hơn nhưng hữu hạn |
| Webhook | Giới hạn chặt theo provider | Schema cố định, ít depth | Read/parse deadline ngắn |
| Config upload | Kích thước nhỏ/vừa | Giới hạn alias/depth/field | Parse deadline ngắn |
| XML document | Theo loại tài liệu | DTD/entity policy, depth/node cap | Worker deadline |
| File archive | Compressed và expanded size riêng | Entry count/path depth | Extraction deadline |

Con số thực tế phải được đo và ghi vào hợp đồng API. Cân nhắc cả p95/p99 kích thước và thời gian xử lý của traffic hợp lệ, sau đó thêm headroom có giới hạn. Không chọn ngưỡng chỉ dựa trên request lớn nhất từng thấy trong một lần chạy test.

### Ngân sách tổng

Một request có thể dùng chung một deadline:

~~~text
Request deadline
  |
  +-- read body
  |
  +-- decompress (if applicable)
  |
  +-- parse
  |
  +-- schema validation
  |
  +-- application processing
  |
  +-- response
~~~

Mỗi bước tiêu thụ một phần ngân sách. Khi deadline hết, request cần dừng, worker được hủy và tài nguyên được giải phóng. Các tác vụ nền dài hạn cần chuyển sang job có quota và lifecycle riêng, không giữ request đồng bộ vô hạn.

## 14. Concurrency và tổng tài nguyên parser

Một request riêng lẻ có thể nằm trong mọi limit nhưng nhiều request đồng thời vẫn làm cạn hệ thống. Nếu mỗi parser được phép dùng 100 MB và 200 request cùng parse, tổng nhu cầu có thể vượt xa RAM sẵn có.

Cần:

- Giới hạn số parse job đồng thời.
- Dùng worker pool có kích thước cố định.
- Giới hạn queue length và queue wait time.
- Áp dụng per-user/tenant quota nếu phù hợp.
- Dừng nhận thêm công việc khi service quá tải.
- Không tạo một worker/process mới cho mỗi request không giới hạn.
- Đo memory, CPU và latency theo loại payload.
- Giữ capacity cho request thông thường và health/control traffic.

Khi queue đầy, trả lỗi quá tải có kiểm soát hoặc yêu cầu retry sau theo hợp đồng. Không xếp hàng vô hạn vì điều đó chỉ chuyển resource exhaustion từ parser sang queue.

## 15. Xử lý lỗi parse và giải phóng tài nguyên

Khi một limit bị vượt, ứng dụng cần kết thúc xử lý có kiểm soát:

1. Ngừng nhận thêm byte hoặc token.
2. Hủy stream/decompressor/parser nếu API hỗ trợ.
3. Đóng file/stream và giải phóng buffer.
4. Dừng worker/process parse nếu đã hết deadline.
5. Dọn file tạm hoặc object trung gian.
6. Không đưa object parse dở vào business logic.
7. Ghi metric và event lỗi có mã nguyên nhân.
8. Trả response lỗi phù hợp mà không lộ stack trace hoặc nội dung nhạy cảm.

Phân biệt các loại lỗi giúp vận hành và client hiểu đúng:

| Nguyên nhân | Phản hồi có thể dùng | Ghi chú |
|---|---|---|
| Body vượt byte limit | 413 Content Too Large | Từ chối trước hoặc trong lúc đọc |
| Cú pháp không hợp lệ | 400 Bad Request | Không ghi raw payload vào response |
| Depth/node/token limit | 400 hoặc lỗi validation theo API contract | Có thể dùng mã lỗi nội bộ riêng |
| Parse deadline hết sau khi body đã nhận đủ | 400/422 theo hợp đồng dữ liệu hoặc 503 nếu server tạm quá tải | Chỉ dùng 408 khi request message chưa được nhận đủ trong thời gian chờ; không nhầm với upstream 504 |
| Quá tải worker/queue | 429 hoặc 503 | Có thể kèm Retry-After nếu phù hợp |
| Giải nén vượt expanded limit | 413 hoặc lỗi nội dung theo contract | Không tiếp tục ghi file |

Status code phải phù hợp với giao thức và API contract. Không trả chi tiết parser nội bộ, đường dẫn file hoặc stack trace cho client. Không retry tự động payload đã vượt limit mà không thay đổi request.

## 16. Kiểm thử giới hạn và hành vi biên

Bộ test cần kiểm tra cả trường hợp ngay dưới, đúng bằng và vượt giới hạn. Chỉ test payload nhỏ hợp lệ không chứng minh limit được enforce.

| Nhóm | Test case | Kết quả mong đợi |
|---|---|---|
| Body size | N bytes, N+1 bytes | N được xử lý; N+1 bị từ chối |
| Chunked body | Stream vượt limit dù không có Content-Length đáng tin | Parser dừng khi byte counter vượt ngưỡng |
| Decompression | Compressed nhỏ, expanded vượt cap | Giải nén dừng và cleanup |
| Depth | Depth max và max+1 | Giới hạn được áp dụng trong parse |
| Width | Array/object đúng limit và vượt limit | Dừng trước khi tạo collection quá lớn |
| Token length | String/key/number ở giới hạn và vượt | Từ chối token quá dài |
| Node count | N và N+1 node | Không tạo object graph vượt budget |
| Parse time | Payload gây parse chậm trong harness | Deadline kết thúc công việc thực sự |
| Cancellation | Client disconnect trong khi parse stream | Worker/stream được hủy |
| Concurrency | Nhiều request đồng thời | Worker pool và queue giữ giới hạn |
| Format-specific | XML entity, YAML alias, archive entry | Policy riêng được enforce |
| Schema | Field sai kiểu hoặc vượt maxItems | Validator từ chối trước business operation |
| Cleanup | Lỗi giữa parse hoặc decompression | File tạm, buffer và permit được giải phóng |

### Test depth có kiểm soát

Có thể tạo JSON nested bằng test generator với độ sâu N và N+1, nhưng không cần tạo payload cực đoan trên production. Xác nhận parser từ chối ngay tại depth limit, không stack overflow và không để worker bị treo.

### Test size và decompression

Dùng fixture nhỏ trong CI để kiểm tra byte counter. Đối với expanded-size limit, dùng dữ liệu test có tỷ lệ nén cao nhưng tổng kích thước được kiểm soát. Không tạo file khổng lồ hoặc chạy stress test trên production.

### Test thời gian thực

Đo thời gian wall-clock và CPU. Nếu parse chạy trong worker, xác nhận timeout thực sự terminate hoặc cancel worker. Nếu chỉ Promise/caller nhận timeout trong khi CPU tiếp tục chạy, test phải coi đó là lỗi kiểm soát tài nguyên.

## 17. Quan sát và vận hành

Theo dõi metric theo endpoint và loại dữ liệu:

- Body bytes nhận được và expanded bytes sau giải nén.
- Parse duration và validation duration.
- Số lần vượt depth, node, token và size limit.
- Worker utilization, queue depth và queue wait time.
- CPU/memory theo parse job hoặc worker pool.
- Timeout/cancellation count.
- Tỷ lệ parse error theo content type/version.
- Số file tạm và dung lượng storage đang dùng.

Không dùng raw user input làm metric label vì cardinality có thể tăng không giới hạn. Không ghi toàn bộ payload, secret hoặc nội dung cá nhân vào log để debug parser. Ghi request ID, endpoint template, content type, số byte, loại limit bị vượt và phiên bản parser là đủ trong nhiều trường hợp.

Khi thay parser hoặc nâng version, so sánh phân bố latency, memory, parse failures và limit violations trên traffic hợp lệ. Không tăng limit tự động chỉ vì một client liên tục gửi payload lớn; xác minh hợp đồng và nhu cầu sản phẩm trước.

## 18. Checklist triển khai

- [ ] Có body byte limit ở edge/proxy và application server.
- [ ] Đếm byte thực nhận, không chỉ tin Content-Length.
- [ ] Có expanded-size cap khi hỗ trợ compression.
- [ ] Có giới hạn depth được enforce trong parser hoặc streaming tokenization.
- [ ] Có giới hạn object properties, array items và tổng node/token.
- [ ] Có giới hạn string, key, numeric token và binary field length.
- [ ] Schema validation có maxLength, maxItems, maxProperties và range phù hợp.
- [ ] Parse/validation dùng deadline hữu hạn và deadline tổng của request.
- [ ] Parser đồng bộ không bị hiểu nhầm là có thể dừng bằng timer trong cùng event loop.
- [ ] Công việc CPU-bound rủi ro cao chạy trong worker/process có thể terminate và có quota.
- [ ] Streaming parser có backpressure, counter và cancellation.
- [ ] XML DTD/external entity được tắt nếu không cần; YAML alias/type constructor được kiểm soát.
- [ ] Không deserialize arbitrary class/type từ metadata do client gửi.
- [ ] Có giới hạn concurrency, queue length và queue wait time.
- [ ] Lỗi limit dừng parse, giải phóng buffer/file tạm và không đưa object dở vào business logic.
- [ ] Có test N/N+1 cho size, depth, width, token và expanded bytes.
- [ ] Có test timeout thực sự dừng CPU work, cancellation và cleanup.
- [ ] Metric/log không chứa raw payload hoặc dữ liệu nhạy cảm không cần thiết.

Giới hạn depth, size và thời gian parse là một phần của hợp đồng bảo mật cho mọi endpoint nhận dữ liệu có cấu trúc. Hãy giới hạn byte trước parse, kiểm soát kích thước sau giải nén, áp dụng depth/node/token/field limits trong lúc parser làm việc và dùng deadline cùng concurrency cap để bảo vệ tổng tài nguyên. Schema validation tiếp tục kiểm tra ý nghĩa nghiệp vụ sau đó; nó không thay thế các giới hạn cần thiết để parser có thể từ chối dữ liệu quá lớn hoặc quá phức tạp một cách an toàn.
