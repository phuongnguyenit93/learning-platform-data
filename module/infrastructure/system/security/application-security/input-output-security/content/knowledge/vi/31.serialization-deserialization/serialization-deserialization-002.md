# Không deserialize object không tin cậy tùy ý

## Mục tiêu

Serialization chuyển dữ liệu hoặc trạng thái thành một biểu diễn có thể lưu trữ hay truyền qua mạng. Deserialization đọc biểu diễn đó và tái tạo dữ liệu trong chương trình. Một số định dạng chỉ mô tả dữ liệu đơn giản; một số định dạng native có thể tái tạo object graph, lựa chọn class, gọi hook trong vòng đời object hoặc kích hoạt hành vi của thư viện khi giải mã.

Nếu ứng dụng deserialize object tùy ý từ request, message queue, file upload, cache hoặc service khác, dữ liệu đầu vào có thể khiến runtime khởi tạo kiểu ngoài dự kiến, chạy logic trong quá trình khôi phục object hoặc tiêu thụ quá nhiều CPU/bộ nhớ. Đây là rủi ro deserialization không an toàn.

Sau bài học này, bạn có thể:

- Phân biệt data parsing với việc khôi phục object graph có hành vi.
- Giải thích gadget chain và vì sao native object serialization mở rộng bề mặt tấn công.
- Tránh deserialize dữ liệu không tin cậy bằng cơ chế native tùy ý.
- Chọn định dạng dữ liệu đơn giản cùng schema và DTO rõ ràng.
- Giới hạn type, kích thước, độ sâu, số phần tử và tài nguyên xử lý.
- Lập kế hoạch thay thế định dạng legacy và kiểm thử trust boundary.

## 1. Vì sao deserialize object tùy ý nguy hiểm

Một bộ giải mã object có thể làm nhiều việc hơn đọc chuỗi, số và danh sách. Tùy runtime và định dạng, nó có thể:

- Khôi phục class theo tên hoặc type metadata nằm trong dữ liệu.
- Tạo object graph gồm nhiều object lồng nhau và tham chiếu qua lại.
- Gọi constructor đặc biệt, callback, hook hoặc phương thức phục hồi trạng thái.
- Gán field riêng tư hoặc trạng thái nội bộ mà code ứng dụng bình thường không cho phép.
- Gọi logic của thư viện khi object được khôi phục, kiểm tra, so sánh, chuyển thành chuỗi hoặc bị hủy.

Nếu người gửi kiểm soát object graph, họ có thể tìm cách kết hợp các class có sẵn trong ứng dụng hoặc dependency để kích hoạt hành vi ngoài ý muốn. Một tập hợp class và phương thức có thể bị kết hợp thành chuỗi hành vi được gọi là *gadget chain*. Tác động có thể bao gồm thực thi mã, truy cập file, gọi mạng, thay đổi trạng thái hoặc từ chối dịch vụ, tùy runtime, class có sẵn, quyền tiến trình và cấu hình.

Không cần ứng dụng tự viết một hàm thực thi lệnh trong deserializer mới có rủi ro. Chỉ cần thư viện trong classpath hoặc dependency có hook bị kích hoạt trong quá trình khôi phục object là đã có thể tạo bề mặt khai thác.

**Nguyên tắc:** dữ liệu từ bên ngoài chỉ nên được parse thành cấu trúc dữ liệu đơn giản, sau đó kiểm tra và ánh xạ rõ ràng sang model nội bộ. Không để dữ liệu tự quyết định class hoặc hành vi được khởi tạo.

## 2. Phân biệt parsing dữ liệu với khôi phục object graph

Hai cách tiếp cận có khác biệt quan trọng:

| Cách tiếp cận | Hành vi | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Parse JSON thành map/list/string/number/boolean/null | Tạo cấu trúc dữ liệu đơn giản | Schema sai, dữ liệu quá lớn/sâu, giá trị ngoài phạm vi |
| Parse CSV thành các hàng và ô | Tạo dữ liệu dạng bảng | Số hàng/cột lớn, kiểu và nội dung không hợp lệ |
| Parse Protobuf theo schema đã biên dịch | Đọc các field theo schema | Kích thước, cardinality, enum chưa biết, parser resource exhaustion |
| Deserialize native object graph | Có thể khôi phục class, tham chiếu và hook | Type confusion, gadget chain, side effect và từ chối dịch vụ |
| Deserialize với polymorphic type metadata | Dữ liệu có thể chọn subtype/class | Khởi tạo kiểu ngoài allowlist hoặc kiểu có hành vi nguy hiểm |

Định dạng dữ liệu đơn giản thường dễ kiểm tra hơn, nhưng không tự động an toàn. JSON vẫn có thể chứa object sâu, mảng khổng lồ, số ngoài phạm vi hoặc type metadata mà một thư viện ánh xạ thành class. Protobuf vẫn có thể làm parser tiêu thụ tài nguyên nếu không giới hạn kích thước và số field lặp.

Điểm quan trọng là giới hạn dữ liệu ở dạng khai báo và kiểm tra trước khi dùng. Tránh cơ chế mà input có thể yêu cầu runtime tạo bất kỳ class nào có thể truy cập.

## 3. Các định dạng native cần tránh với dữ liệu không tin cậy

Nhiều runtime có cơ chế serialization dành cho object nội bộ hoặc lưu trữ tạm giữa các thành phần cùng quyền kiểm soát. Không nên coi chúng là định dạng trao đổi an toàn cho dữ liệu do người dùng hoặc hệ thống bên ngoài cung cấp.

| Công nghệ/định dạng | Rủi ro chính | Hướng xử lý |
| --- | --- | --- |
| Java native serialization (`ObjectInputStream`) | Khôi phục object graph và kích hoạt hook trong class có trên classpath | Không dùng với dữ liệu không tin cậy; chuyển sang định dạng data-only và DTO |
| .NET `BinaryFormatter` | Cơ chế deserialization không an toàn, có thể kích hoạt hành vi từ object graph | Không dùng; thay bằng serializer dữ liệu có schema và type rõ |
| Python `pickle` | Unpickling có thể thực thi hành vi tùy ý trong quá trình khôi phục | Không unpickle dữ liệu do người dùng hoặc nguồn không tin cậy cung cấp |
| PHP `unserialize()` với object | Có thể kích hoạt magic method và object injection | Tránh deserialize object không tin cậy; dùng JSON hoặc định dạng dữ liệu đơn giản |
| Ruby `Marshal.load` | Khôi phục object native và có thể gọi hook | Không dùng cho dữ liệu không tin cậy; dùng định dạng data-only |
| YAML loader không an toàn | Có thể hỗ trợ tag/type và object construction tùy loader | Dùng safe loader, sau đó vẫn validate schema và giới hạn tài nguyên |

Tên hàm hoặc định dạng không đủ để kết luận an toàn. Hãy kiểm tra chính xác API, phiên bản, tùy chọn type resolution, hook và hành vi mặc định của thư viện đang dùng. Với định dạng native legacy, lựa chọn an toàn thường là thay thế hoàn toàn thay vì cố tìm một cờ cấu hình để biến nó thành định dạng trao đổi đáng tin cậy.

## 4. Gadget chain và side effect trong quá trình deserialize

Một object có thể có logic chạy khi được tạo hoặc phục hồi. Ví dụ ở mức khái niệm:

- Một class khôi phục trạng thái rồi thực hiện thao tác đọc file.
- Một class thực hiện lookup hoặc gọi dịch vụ khi thuộc tính được truy cập.
- Một class gọi parser hoặc expression engine trên dữ liệu được lưu trong object.
- Một class tự chuyển đổi thành chuỗi hoặc kiểm tra equality bằng cách gọi logic phức tạp.

Nếu deserializer cho phép input chọn hoặc kết hợp các class này, một object graph có thể khiến nhiều hành vi nối tiếp nhau. Đây là lý do một dependency tưởng như không liên quan tới upload hoặc API vẫn có thể ảnh hưởng an toàn deserialization.

Rủi ro phụ thuộc vào:

1. Những class nào có mặt trong runtime và dependency.
2. Deserializer có cho phép input chọn type hay không.
3. Hook nào được gọi trong quá trình khôi phục object.
4. Quyền filesystem, network và database của tiến trình.
5. Phiên bản runtime và thư viện có bản vá hay không.

Không nên cố đánh giá an toàn chỉ bằng cách tìm các class “nguy hiểm” đã biết. Dependency mới có thể bổ sung gadget khác. Giảm bề mặt bằng cách không deserialize object tùy ý và chạy tiến trình với quyền tối thiểu hiệu quả hơn việc duy trì danh sách class nguy hiểm.

## 5. Thiết kế định dạng data-only và schema rõ ràng

Với API, message queue hoặc file trao đổi, ưu tiên định dạng chỉ mô tả dữ liệu. Ví dụ, JSON có thể biểu diễn object bằng field cố định, array, string, number, boolean và null.

Một message có schema:

```json
{
  "message_type": "invoice.created",
  "schema_version": 1,
  "invoice_id": "inv_2048",
  "customer_id": "cus_123",
  "amount_minor": 125050,
  "currency": "VND",
  "created_at": "2026-12-12T12:37:00Z"
}
```

Schema nên xác định:

- Field bắt buộc/tùy chọn và chính sách field không biết.
- Kiểu dữ liệu, enum, pattern, độ dài và miền min/max.
- Cardinality và độ sâu tối đa của array/object.
- Quy tắc biểu diễn tiền tệ, timestamp, ID và binary data.
- Version và quy tắc tương thích khi producer thay đổi.
- Trường nào được phép ảnh hưởng tới hành động nghiệp vụ.

Không thêm type metadata cho phép payload gửi tên class rồi yêu cầu thư viện tự khởi tạo subtype tùy ý. Nếu polymorphism là yêu cầu nghiệp vụ, dùng discriminator enum do ứng dụng định nghĩa, ánh xạ từng giá trị sang DTO cụ thể bằng code cố định.

## 6. Parse JSON thành dữ liệu chưa tin cậy rồi validate

Ví dụ không an toàn về mặt thiết kế là parse JSON rồi tự động ánh xạ mọi type metadata vào class hoặc entity nội bộ. Cách tốt hơn là parse thành cấu trúc dữ liệu đơn giản, validate, sau đó tạo DTO bằng cách chọn field rõ ràng.

Ví dụ pseudocode TypeScript:

```typescript
type CreateInvoiceInput = {
  invoiceId: string;
  customerId: string;
  amountMinor: number;
  currency: "VND" | "USD";
};

function parseCreateInvoice(rawBody: string): CreateInvoiceInput {
  const value: unknown = JSON.parse(rawBody);

  if (!isPlainRecord(value)) {
    throw new ValidationError("Expected an object");
  }

  const invoiceId = requireString(value.invoice_id, 1, 64);
  const customerId = requireString(value.customer_id, 1, 64);
  const amountMinor = requireSafeInteger(value.amount_minor, 0, MAX_AMOUNT);
  const currency = requireEnum(value.currency, ["VND", "USD"] as const);

  return { invoiceId, customerId, amountMinor, currency };
}
```

Các hàm `isPlainRecord`, `requireString`, `requireSafeInteger` và `requireEnum` đại diện cho validator theo schema. Trong triển khai thật, cần xác định cách xử lý field thừa, `null`, object có prototype đặc biệt, số ngoài phạm vi và lỗi parse. Không dùng kết quả parse trực tiếp làm entity có quyền hoặc hành vi trong domain.

Khi DTO đã hợp lệ, vẫn cần kiểm tra authorization và invariant nghiệp vụ. Schema validation không chứng minh người gửi có quyền tạo invoice cho `customer_id` đó.

## 7. Polymorphic deserialization và type metadata

Một số serializer hỗ trợ polymorphic deserialization để một field cơ sở có thể khôi phục nhiều subtype. Cơ chế có thể dùng tên class, assembly, package, type ID hoặc metadata tương đương nằm trong payload.

Nếu payload quyết định type tự do, người gửi có thể yêu cầu khởi tạo class không nằm trong thiết kế của endpoint. Rủi ro tăng khi runtime có nhiều dependency và class có hook hoặc side effect.

Nếu polymorphism thực sự cần thiết:

- Dùng discriminator enum ổn định như `"kind": "card_payment"` thay vì tên class runtime.
- Ánh xạ từng discriminator sang một DTO cụ thể bằng bảng ánh xạ cố định.
- Từ chối discriminator không biết; không fallback sang class tùy ý.
- Tắt auto type resolution hoặc default typing cho input không tin cậy.
- Không cho payload chỉ định assembly, namespace, module hoặc class name.
- Kiểm tra schema của từng subtype độc lập.
- Chỉ chuyển DTO sang domain object sau khi xác minh quyền và invariant.

Ví dụ:

```typescript
switch (message.kind) {
  case "card_payment":
    return parseCardPaymentDto(message);
  case "bank_transfer":
    return parseBankTransferDto(message);
  default:
    throw new ValidationError("Unsupported message kind");
}
```

Danh sách subtype được quyết định bởi code ứng dụng. Không thực hiện `import(message.className)`, reflection hoặc class lookup theo chuỗi nhận từ payload.

## 8. YAML, XML và các parser có tính năng mở rộng

### 8.1. YAML safe loader

YAML có tag và khả năng biểu diễn cấu trúc phức tạp. Một số loader hỗ trợ tạo object hoặc gọi constructor theo tag. Với dữ liệu không tin cậy, dùng chế độ safe load chỉ tạo kiểu dữ liệu cơ bản mà thư viện hỗ trợ; không bật arbitrary object construction.

Safe loader vẫn không thay schema validation. Cần giới hạn kích thước, độ sâu, alias/anchor expansion, số node và kiểu scalar. Một tài liệu YAML hợp lệ về cú pháp vẫn có thể chứa dữ liệu sai nghiệp vụ hoặc gây tiêu thụ tài nguyên.

### 8.2. XML parser

Nếu API hoặc file dùng XML, cấu hình parser để tắt DTD và external entity resolution khi không cần. External entity có thể khiến parser truy cập file hoặc tài nguyên mạng; đây là rủi ro XXE ở tầng XML parsing, có liên quan đến việc xử lý dữ liệu không tin cậy nhưng không đồng nhất với native object deserialization.

Ngoài cấu hình entity, giới hạn kích thước, độ sâu, số node và thời gian parse. Không dùng XML decoder có thể tự khởi tạo object tùy ý từ type metadata nếu nguồn không tin cậy.

## 9. Giới hạn tài nguyên khi deserialize

Ngay cả định dạng data-only cũng có thể gây từ chối dịch vụ nếu parser phải xử lý dữ liệu quá lớn hoặc cấu trúc bất thường. Đặt giới hạn trước và trong quá trình parse:

| Tài nguyên | Kiểm soát |
| --- | --- |
| Kích thước input | Giới hạn bytes trước khi parse; không chỉ kiểm tra độ dài string sau khi đọc toàn bộ |
| Độ sâu lồng nhau | Giới hạn depth của object/array |
| Số node/field | Giới hạn tổng số phần tử và field |
| Array cardinality | Giới hạn số phần tử mỗi danh sách |
| String length | Giới hạn theo byte và ký tự theo schema |
| Binary payload | Giới hạn kích thước sau giải mã Base64 hoặc giải nén |
| Object references | Tránh graph có tham chiếu/cycle không cần thiết; giới hạn theo parser |
| CPU/time | Timeout hoặc budget xử lý; chạy parser phức tạp trong worker có giới hạn |
| Memory | Giới hạn bộ nhớ tiến trình/container và tránh copy nhiều lần |
| Compression | Giới hạn cả compressed bytes và decompressed bytes để chống compression bomb |

Không chỉ dựa vào giới hạn HTTP request. Message queue, file import, cache entry và dữ liệu lấy từ service nội bộ cũng cần giới hạn riêng.

## 10. Chữ ký và mã hóa không thay thế an toàn deserialization

Một số hệ thống ký hoặc mã hóa payload trước khi lưu/truyền. Các cơ chế này có ích nhưng không tự biến native object deserialization thành an toàn.

- **Encryption** bảo vệ tính bí mật theo mô hình khóa; nó không nhất thiết xác minh nội dung được phép hoặc loại bỏ gadget behavior.
- **Signature/MAC** có thể xác minh tính toàn vẹn và nguồn tạo message nếu khóa được quản lý đúng; nó không chứng minh dữ liệu đúng nghiệp vụ hoặc không bị replay.
- **TLS/mTLS** bảo vệ kênh và danh tính peer; service hợp lệ vẫn có thể gửi dữ liệu lỗi, bị xâm nhập hoặc chuyển tiếp input không tin cậy.
- **Authentication** xác định người gửi; nó không thay schema validation, type allowlist hoặc authorization cho hành động cụ thể.

Nếu payload được ký, vẫn phải parse theo định dạng an toàn, kiểm tra schema, freshness, audience/recipient và quyền. Không deserialize object graph tùy ý chỉ vì chữ ký hợp lệ.

## 11. Ví dụ theo runtime và biện pháp thay thế

### 11.1. Java

Tránh dùng `ObjectInputStream` để đọc dữ liệu do client, queue hoặc service khác kiểm soát. Java native serialization có thể khôi phục object graph và kích hoạt hook trong class. Ưu tiên JSON/Protobuf với DTO và schema rõ ràng.

Nếu phải duy trì một luồng legacy trong giai đoạn chuyển đổi, dùng `ObjectInputFilter` để giới hạn class được phép, độ sâu, số reference, kích thước stream và độ dài array theo allowlist rất hẹp. Filter là lớp phòng vệ bổ sung; không phải lý do để mở endpoint deserialize native object tùy ý. Hãy cô lập luồng legacy, giảm quyền tiến trình và có kế hoạch loại bỏ.

### 11.2. .NET

Không dùng `BinaryFormatter` cho dữ liệu không tin cậy. Đây là cơ chế không an toàn và đã bị đánh dấu obsolete; ở các runtime .NET mới, API có thể bị vô hiệu hóa hoặc ném exception tùy phiên bản/cấu hình. Không tìm cách bật lại để xử lý dữ liệu bên ngoài.

Chọn serializer dữ liệu như `System.Text.Json` với DTO cụ thể. Tắt hoặc tránh polymorphic type resolution không cần thiết; nếu cần subtype, dùng discriminator và danh sách subtype cố định. Validate độ dài, phạm vi, số phần tử và quan hệ nghiệp vụ sau khi parse.

### 11.3. Python

Không gọi `pickle.loads()` hoặc `pickle.load()` trên dữ liệu từ request, file upload, queue hay service không tin cậy. Pickle có thể gọi callable trong quá trình unpickling. Dùng JSON hoặc định dạng data-only khác, parse thành kiểu cơ bản và validate schema trước khi tạo object nội bộ.

Không coi việc dữ liệu được lưu trong cache hoặc database là đủ tin cậy để unpickle. Nếu cache có thể bị ghi bởi nhiều thành phần hoặc bị thao túng, cùng nguyên tắc vẫn áp dụng.

### 11.4. PHP và Ruby

Tránh dùng PHP `unserialize()` hoặc Ruby `Marshal.load` với dữ liệu không tin cậy vì chúng có thể khôi phục object và kích hoạt magic method/hook. Ưu tiên JSON và mapping rõ ràng sang array/DTO hoặc cấu trúc dữ liệu đơn giản.

Trong hệ thống PHP legacy, tùy chọn giới hạn class như `allowed_classes` có thể giảm một phần rủi ro nhưng không thay thế việc loại bỏ native object deserialization ở trust boundary. Không dựa vào nó như một bảo đảm tuyệt đối.

## 12. Tách DTO khỏi domain object và entity

DTO (Data Transfer Object) nên là cấu trúc dữ liệu đơn giản dùng để trao đổi qua API hoặc message. Domain object và ORM entity có thể chứa method, invariant, lazy-loading, callback hoặc liên kết tới service. Không ánh xạ payload không tin cậy trực tiếp thành các object này.

Luồng phù hợp:

```text
Payload không tin cậy
        |
        v
Parser data-only
        |
        v
Schema validation + resource limits
        |
        v
DTO đơn giản, field allowlist
        |
        v
Authorization + business invariants
        |
        v
Tạo/cập nhật domain object bằng constructor/factory nội bộ
        |
        v
Thực thi nghiệp vụ
```

Constructor/factory nội bộ chỉ nhận các giá trị đã được kiểm tra và kiểm soát. Không để payload chỉ định class hoặc gọi phương thức domain tùy ý. Trường nhạy cảm như `role`, `ownerId`, `tenantId`, `approved` hoặc `balance` cần được tạo từ security/business context có thẩm quyền, không lấy nguyên từ DTO bên ngoài.

## 13. Di chuyển khỏi định dạng legacy

Một số hệ thống cần tiếp tục đọc dữ liệu đã lưu bằng native serialization. Việc chuyển đổi cần có kế hoạch vì dữ liệu cũ có thể chứa object graph hoặc version không còn tương thích.

Quy trình tham khảo:

1. Liệt kê tất cả nguồn dữ liệu và code path đang deserialize: HTTP, queue, cache, database, file, session và backup.
2. Xác định producer, consumer, runtime, thư viện, version và quyền chạy của từng luồng.
3. Ngừng nhận dữ liệu native serialization mới từ client hoặc service bên ngoài.
4. Xây dựng định dạng data-only mới cùng schema/version và DTO rõ ràng.
5. Chuyển đổi dữ liệu bằng job cô lập, quyền tối thiểu, giới hạn tài nguyên và nguồn dữ liệu đã xác minh.
6. Validate dữ liệu sau chuyển đổi; từ chối hoặc quarantine record sai schema.
7. Chuyển producer/consumer theo từng bước và theo dõi lỗi tương thích.
8. Xóa code path native deserialization và dependency không còn cần.
9. Thêm regression test để ngăn API hoặc job mới đưa native deserialization trở lại.

Không chạy một công cụ chuyển đổi legacy có quyền cao trên file không rõ nguồn gốc. Nếu buộc phải đọc dữ liệu cũ, xử lý trong môi trường cách ly với network bị hạn chế, filesystem chỉ cấp quyền cần thiết và không chứa secret production.

## 14. Kiểm thử deserialization

Kiểm thử cần xác nhận định dạng, schema, type policy và giới hạn tài nguyên:

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Format | Payload JSON/Protobuf đúng định dạng | Parse thành cấu trúc dữ liệu theo schema |
| Native serialization | Input từ client hoặc queue dùng định dạng object native | Bị từ chối; không gọi native deserializer |
| Type metadata | Payload chứa class/type name không biết | Bị từ chối; không load class theo payload |
| Polymorphism | Discriminator không thuộc enum | Bị từ chối |
| Schema | Thiếu field bắt buộc, sai kiểu hoặc enum lạ | Validation thất bại rõ ràng |
| Range | Số âm, overflow, NaN/infinity hoặc string quá dài | Bị từ chối theo contract |
| Depth | Object/array lồng quá sâu | Parser dừng trong giới hạn |
| Cardinality | Array hoặc số node vượt mức | Bị từ chối trước khi xử lý nghiệp vụ |
| Binary/encoding | Base64 hoặc compressed payload quá lớn | Giới hạn cả dữ liệu gốc và dữ liệu sau giải mã |
| YAML/XML | Unsafe tag, DTD hoặc external entity | Không tạo object tùy ý; external entity bị vô hiệu hóa khi không cần |
| Resource exhaustion | Payload gây CPU/memory cao | Timeout/budget và giới hạn bộ nhớ được áp dụng |
| DTO mapping | Payload thêm `role`, `tenantId` hoặc `approved` | Không tự động ghi vào domain entity |
| Authorization | DTO hợp lệ nhưng caller không có quyền trên resource | Từ chối hành động |
| Migration | Record legacy sai version hoặc không hợp lệ | Quarantine hoặc từ chối; không chạy với quyền production rộng |

Ngoài test unit, tìm kiếm codebase để review mọi API native deserialization, polymorphic typing và object construction từ input. Kiểm thử cả đường đọc cache, queue và file vì các nguồn này thường bị xem nhầm là đáng tin chỉ do nằm trong hạ tầng nội bộ.

## 15. Danh sách rà soát khi triển khai

- Có native object deserialization tại bất kỳ trust boundary nào không?
- Payload có thể chỉ định class, assembly, module, package hoặc subtype không?
- Có thể thay native object graph bằng JSON/Protobuf hoặc định dạng data-only có schema không?
- Parser có tạo kiểu dữ liệu đơn giản trước khi schema validation không?
- DTO có tách biệt với domain object, ORM entity và class có hành vi không?
- Type/discriminator có được ánh xạ bằng allowlist cố định không?
- Kích thước, độ sâu, cardinality, string length, binary size và thời gian parse có giới hạn không?
- YAML loader có dùng safe mode; XML parser có tắt DTD/external entity khi không cần không?
- Dữ liệu đã ký hoặc đến từ service nội bộ có vẫn qua validation và authorization không?
- Runtime, serializer và parser có được cập nhật và cấu hình theo tài liệu chính thức không?
- Quyền filesystem, network và database của tiến trình có được giới hạn không?
- Luồng legacy có kế hoạch migration và xóa native deserialization không?
- Test có bao phủ input sai schema, type metadata, resource exhaustion và nguồn dữ liệu nội bộ không?

Không deserialize object không tin cậy tùy ý là cách giảm trực tiếp bề mặt gadget chain và side effect trong runtime. Dùng định dạng data-only, schema/DTO rõ ràng, type allowlist và giới hạn tài nguyên; sau đó kiểm tra authorization trước khi tạo domain object. Danh tính nguồn, chữ ký hay vị trí nội bộ của dữ liệu không thay thế các bước này.
