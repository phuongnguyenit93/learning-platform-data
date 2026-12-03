# Giảm parser và format phức tạp để thu hẹp Attack Surface

Khi một hệ thống tiếp nhận dữ liệu từ bên ngoài, chương trình cần **parser (bộ phân tích cú pháp/bộ giải mã)** để chuyển dữ liệu thô thành cấu trúc có thể sử dụng. Mỗi định dạng được hỗ trợ, mỗi lớp giải mã và mỗi chế độ tương thích đều có thể tạo thêm đường xử lý đầu vào không tin cậy. Một yêu cầu tưởng như đơn giản — “cho phép tải lên mọi loại tài liệu” — có thể buộc ứng dụng xử lý nhiều loại tệp, nội dung nén, metadata, nhúng tài nguyên, macro hoặc định dạng chứa nhiều lớp.

Trong chương **Giảm attack surface** của module **Secure Design Principles**, nguyên tắc thiết kế là: **chỉ chấp nhận những định dạng thật sự cần cho nghiệp vụ và giảm độ phức tạp phải xử lý tại ranh giới tin cậy**. Bài học này kết hợp tư duy giảm bề mặt tấn công với mặc định an toàn, đặc quyền tối thiểu, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống trước khi triển khai.

**Mục tiêu học tập:** nhận diện nơi parser tiếp xúc với dữ liệu không tin cậy; cân nhắc bỏ bớt định dạng hoặc tính năng; giới hạn kích thước, độ sâu và chi phí giải mã; tránh khác biệt diễn giải giữa các thành phần; và thiết kế kiểm thử chứng minh dữ liệu bất thường không làm lộ thông tin, vượt quyền hoặc tiêu tốn tài nguyên vượt kiểm soát.

## 1. Parser và format ảnh hưởng tới bề mặt tấn công như thế nào?

**Attack surface (bề mặt tấn công)** là tập hợp các điểm mà tác nhân không tin cậy có thể tương tác với hệ thống và tác động tới tài sản cần bảo vệ. Với dữ liệu đầu vào, đó không chỉ là cổng mạng hoặc URL API mà còn là **mọi bộ giải mã và nhánh xử lý được gọi khi dữ liệu đi vào**.

Ví dụ chuỗi xử lý một tệp được tải lên:

```mermaid
flowchart LR
    U["Người gửi không tin cậy"] --> H["HTTP / multipart parser"]
    H --> C["Giải nén / nhận diện tệp"]
    C --> F["Parser theo định dạng"]
    F --> M["Xử lý metadata / nội dung"]
    M --> S[("Lưu trữ và ứng dụng")]
```

Mỗi mắt xích có thể gặp lỗi: dữ liệu sai cấu trúc, kích thước khai báo khác kích thước thật, đối tượng lồng nhau quá sâu, trùng khóa, bộ giải nén phình dữ liệu hoặc thư viện diễn giải khác với bước kiểm tra trước đó. Nếu một parser bị khai thác, hậu quả còn tùy **quyền của tiến trình, mức cách ly, quyền truy cập tệp và dữ liệu**.

### Ba yếu tố quyết định rủi ro

| Yếu tố | Câu hỏi cần đặt ra | Ví dụ |
| --- | --- | --- |
| **Khả năng tiếp cận** | Ai có thể gửi dữ liệu tới parser? | Endpoint công khai khác với tệp cấu hình chỉ được đưa vào qua pipeline kiểm soát |
| **Độ phức tạp** | Format có bao nhiêu tính năng, lớp, biến thể, điểm mở rộng? | Tệp văn bản UTF-8 với schema cố định khác với tài liệu chứa nhúng đối tượng và script |
| **Quyền và hậu quả** | Nếu parser lỗi hoặc bị kiểm soát, có thể ảnh hưởng điều gì? | Dịch vụ giải mã chạy với quyền đọc tất cả tài liệu có hậu quả khác worker không có quyền mạng và truy cập dữ liệu nhạy cảm |

Giảm định dạng hỗ trợ giúp giảm **đường thực thi và số giả định cần xác minh**, nhưng không có nghĩa một parser “đơn giản” sẽ an toàn tuyệt đối. Một định dạng nhỏ vẫn có thể bị xử lý sai nếu bỏ qua giới hạn tài nguyên, schema hoặc phân quyền.

## 2. Những lớp parser thường bị bỏ sót

Chỉ liệt kê thư viện `JSON.parse` hay thư viện đọc PDF là chưa đủ. Parser còn có ở:

- **Biên mạng:** HTTP request, header, URL/query, multipart form, WebSocket, gRPC, proxy và API gateway.
- **Mã hóa và đóng gói:** UTF-8/UTF-16, URL encoding, Base64, nén Gzip, ZIP, tar và các định dạng lồng nhau.
- **Nội dung nghiệp vụ:** JSON, XML, YAML, CSV, Excel, HTML, Markdown, PDF, hình ảnh, âm thanh/video.
- **Công cụ bên thứ ba:** trình tạo thumbnail, engine chuyển đổi, thư viện quét tệp, đọc metadata, trích nội dung tìm kiếm.
- **Đường dữ liệu nền:** job queue, webhook, import batch, attachment email, log được đọc lại để hiển thị, dữ liệu khôi phục từ backup.
- **Bước xuất/hiển thị:** trình duyệt render HTML/SVG, ứng dụng bảng tính diễn giải CSV, trình đọc tài liệu mở tệp đã xuất.

Một số đầu vào có vẻ “nội bộ” vẫn **không tin cậy** nếu bắt nguồn từ người dùng, đối tác, hệ thống khác hoặc dữ liệu đã lưu mà không được kiểm chứng tại điểm sử dụng. Ví dụ, một worker xử lý lại tệp từ kho lưu trữ không được giả định tệp đó an toàn chỉ vì đã qua bước upload trước đó.

### Các dạng rủi ro theo loại định dạng

| Định dạng/lớp xử lý | Điểm phức tạp thường gặp | Rủi ro thiết kế cần đánh giá |
| --- | --- | --- |
| JSON | Lồng sâu, số lớn, khóa trùng, kiểu dữ liệu không khớp schema | Khác biệt quyết định giữa parser/validator; sử dụng dữ liệu không được phép |
| XML | DTD, thực thể, namespace, tham chiếu tài nguyên ngoài | Truy cập tài nguyên ngoài không mong muốn; tiêu tốn bộ nhớ/CPU |
| YAML | Alias, anchor, tag tùy biến, kiểu suy diễn và object construction | Tạo kiểu ngoài dự kiến, lồng tham chiếu hoặc deserialization nguy hiểm |
| CSV | Quy tắc quote/dấu phân cách khác nhau, encoding, ô được ứng dụng bảng tính diễn giải | Import sai cột; công thức được thực thi khi xuất/mở bằng bảng tính |
| ZIP/tar | Nén mạnh, lồng lưu trữ, tên entry, liên kết, dung lượng khai báo | Tốn tài nguyên; ghi tệp ra ngoài thư mục đích |
| PDF/tài liệu văn phòng | Đối tượng nhúng, font, ảnh, nội dung động, metadata và nhiều phiên bản format | Tăng parser phụ trợ, chuyển đổi tốn tài nguyên, phần mềm xử lý có lỗi |
| Ảnh/video | Bộ giải mã, metadata, nhiều frame, kích thước pixel | Hỏng decoder, bùng bộ nhớ, quá tải khi tạo thumbnail |
| URL và chuỗi đường dẫn | Percent-encoding, Unicode, đường dẫn tương đối, cách chuẩn hóa | Chênh lệch diễn giải giữa gateway và backend; kiểm tra sai đối tượng |

**Không thể thay thế threat modeling bằng việc đếm format.** Cần phân tích **format nào đi qua ranh giới tin cậy nào, parser nào xử lý và hậu quả khi sai**.

## 3. Bắt đầu bằng kiểm kê và sơ đồ luồng dữ liệu

Một danh sách inventory hữu ích nên có các cột:

| Nguồn dữ liệu | Format đang hỗ trợ | Thành phần xử lý | Tài sản phía sau | Cần cho nghiệp vụ? |
| --- | --- | --- | --- | --- |
| API tạo cấu hình báo cáo | JSON, XML, YAML | Gateway và service báo cáo | Quyền cấu hình báo cáo | JSON đủ cho client hiện tại; hai format còn lại cần xét bỏ |
| Upload ảnh đại diện | JPEG, PNG, SVG, GIF, HEIC | API, decoder, thumbnailer | Kho tệp và phiên xử lý ảnh | Có thể chỉ cần JPEG/PNG |
| Import danh sách nhân viên | CSV, XLSX | Worker import, thư viện bảng tính | CSDL nhân sự | Phải đánh giá nhu cầu thực tế từng format |
| Webhook đối tác | JSON đã ký | API nhận sự kiện | Trạng thái thanh toán | Cần format và phiên bản schema do đối tác hỗ trợ |
| Đường xử lý tài liệu cũ | ZIP chứa nhiều loại tệp | Extractor và converter | Máy xử lý và lưu trữ | Có thể ngừng hoặc tách xử lý trong môi trường cô lập |

Với mỗi đường, hãy hỏi:

1. **Ai có thể kiểm soát bytes?** Người chưa đăng nhập, người dùng có quyền hạn chế, đối tác hay chỉ pipeline phát hành?
2. **Có bao nhiêu lần decode/parse?** Proxy, middleware, thư viện app và worker có thể xử lý lại cùng dữ liệu.
3. **Format hoặc tính năng nào thật sự được dùng?** Có cần SVG động, XML entity, YAML tag hay archive lồng nhau không?
4. **Bộ xử lý chạy với quyền gì?** Có quyền mạng, secret, database, vùng ghi ngoài thư mục tạm hoặc thao tác đặc quyền?
5. **Khi parse lỗi thì sao?** Có chặn trước khi ghi dữ liệu và trả thông báo an toàn, hay chuyển sang parser khác “dễ tính” hơn?
6. **Ai sở hữu format đó?** Có version, tài liệu về schema, chính sách cập nhật và kiểm thử không?

Nếu một format không còn người dùng hoặc không có lý do kinh doanh rõ ràng, **loại bỏ support** thường có lợi hơn việc bổ sung thêm bộ lọc cho nó.

## 4. Chiến lược giảm parser và format từ kiến trúc

### 4.1. Chấp nhận ít định dạng nhất có thể

Nếu API chỉ cần nhận dữ liệu có cấu trúc đơn giản, ưu tiên **một định dạng chuẩn hóa và schema rõ ràng** thay vì cho phép đồng thời JSON, XML, YAML và form-urlencoded. Việc thống nhất format còn giúp áp dụng cùng quy tắc kiểm chứng, theo dõi và kiểm thử.

Ví dụ: endpoint `POST /reports` chỉ chấp nhận `application/json` và trả `415 Unsupported Media Type` với những content type không được hỗ trợ. Không được tự động “thử từng parser cho đến khi một parser hiểu được dữ liệu”.

### 4.2. Thu hẹp tính năng trong format đã chọn

Không phải chấp nhận `application/json` là phải chấp nhận mọi cấu trúc JSON hợp lệ. Nếu nghiệp vụ chỉ cần ba trường `name`, `startDate`, `endDate`, hãy quy định:

- Chỉ chấp nhận **một JSON object** ở tầng trên; không chấp nhận array hoặc primitive thay thế.
- Chỉ cho phép trường được định nghĩa; quy định rõ cách xử lý trường lạ hoặc trùng khóa.
- Giới hạn độ dài chuỗi, số phần tử, giá trị số, định dạng ngày và quan hệ giữa các trường.
- Không biến đối tượng parse thành class/domain object bằng cách gán hàng loạt thuộc tính chưa kiểm chứng.
- Bất kỳ cấu trúc lồng nhau nào phải có schema và giới hạn chiều sâu phù hợp.

**Với định dạng nhạy cảm về quyền hoặc chữ ký:** cần thống nhất cách xử lý khóa trùng, kiểu số và canonicalization trước khi dữ liệu được ký, xác thực hoặc ra quyết định.

### 4.3. Tránh chế độ tương thích rộng và fallback nguy hiểm

Một số hệ thống thử nhiều encoding, tự sửa JSON không hợp lệ, chấp nhận “JSON có comment”, coi XML không parse được như văn bản thường, hoặc nhận tệp theo đuôi dù bytes không đúng định dạng. Điều này làm hệ thống có nhiều cách hiểu cùng một input.

Hãy định nghĩa **một hợp đồng chính thức** cho từng endpoint. Nếu cần hỗ trợ phiên bản cũ, nên có đường chuyển đổi được quản lý rõ, thời hạn ngừng support và kiểm thử riêng, thay vì tích lũy parser vĩnh viễn.

### 4.4. Chuyển đổi về dạng nội bộ đơn giản

Nếu bắt buộc nhận nhiều format từ đối tác, cô lập bước chuyển đổi tại một **ingestion boundary** rồi chuyển ngay sang một mô hình nội bộ nhỏ, có schema được kiểm chứng. Các service downstream không nên phải hiểu toàn bộ XML/YAML/PDF gốc hoặc liên tục parse lại bytes từ nguồn không tin cậy.

Việc chuẩn hóa **không tự loại bỏ rủi ro** của parser ở biên. Cần giới hạn và cô lập chính bước chuyển đổi, kiểm chứng dữ liệu đầu ra, quản lý tệp nguồn và tránh để tệp gốc có thể được truy cập như nội dung thực thi.

### 4.5. Loại bỏ cả những bộ xử lý “ẩn”

Một thư viện xử lý tài liệu có thể gọi bộ giải nén, font renderer, converter bên ngoài hoặc truy cập URL tham chiếu. Cần nhìn cả **cây phụ thuộc và các công cụ con**, đặc biệt là trình xử lý tệp phức tạp. Vô hiệu hóa những tính năng không cần: thực thể ngoài, macro/script, tải tài nguyên từ mạng, plugin, format không được sử dụng hoặc xử lý recursive không giới hạn.

Mục tiêu là một **lộ trình dữ liệu nhỏ, dự đoán được, có ranh giới quyền rõ**, không chỉ đổi tên công cụ parse.

## 5. Thiết kế pipeline tiếp nhận dữ liệu không tin cậy

Một pipeline an toàn có nhiều lớp kiểm tra nhưng **không được dùng các lớp đó để biện minh cho việc chấp nhận format không cần thiết**. Thứ tự điển hình:

```mermaid
flowchart TD
    U["Input từ nguồn không tin cậy"] --> A["Kiểm tra giao thức, media type,<br/>dung lượng thô và quota"]
    A --> B["Decode bằng parser được chọn<br/>có hạn mức tài nguyên"]
    B --> C["Validate schema và ngữ nghĩa"]
    C --> D["Đưa về mô hình nội bộ đã kiểm chứng"]
    D --> E["Authorization cho hành động/tài nguyên"]
    E --> F["Thực thi và lưu dữ liệu được phép"]
    A -->|"Không hợp lệ"| X["Từ chối an toàn"]
    B -->|"Parse lỗi/quá hạn mức"| X
    C -->|"Sai schema"| X
    E -->|"Không xác minh được quyền"| X
```

### 5.1. Kiểm tra giao thức và nhận diện format

Chỉ hỗ trợ media type mà endpoint đã công bố; không coi tên file hay `Content-Type` từ client là bằng chứng tệp hợp lệ. Ở bước upload, đối chiếu header, dấu hiệu format (*file signature*) và việc **giải mã thực sự** bằng parser được phép. Các dấu hiệu này bổ sung cho nhau nhưng không tự xác nhận tệp là an toàn.

Khi có nhiều proxy hoặc framework, quy định rõ cách xử lý header trùng lặp, độ dài body, các loại content encoding và charset. Một thành phần không nên diễn giải bản tin theo cách khác với thành phần phía sau.

### 5.2. Đặt hạn mức trước và trong khi parse

Không chỉ dựa vào trường `Content-Length`: dữ liệu có thể đến theo streaming/chunked, header có thể bị bỏ hoặc không đáng tin. Đếm **số bytes thực sự đọc**, kiểm soát kích thước sau giải nén và lượng dữ liệu được đưa tới parser.

Hạn mức nên xét:

| Tài nguyên | Ví dụ giới hạn cần thiết | Nếu không giới hạn |
| --- | --- | --- |
| Kích thước yêu cầu thô | Số byte tối đa cho từng endpoint | Tiêu tốn băng thông và bộ nhớ |
| Kích thước sau giải nén | Số byte đầu ra được phép | Tệp nén nhỏ có thể phình dữ liệu rất lớn |
| Độ sâu và số phần tử | JSON object/array lồng nhau, alias, nút XML | Stack/heap cạn hoặc thời gian xử lý kéo dài |
| Kích thước đơn vị | Chuỗi, tên field, số cột CSV, số file trong archive | Cấp phát không kiểm soát |
| Thời gian xử lý | Timeout theo request/job và giới hạn CPU | Treo worker, giảm khả năng phục vụ |
| Tài nguyên tác vụ | Memory/CPU quota, số job đồng thời, dung lượng thư mục tạm | Một đầu vào có thể làm suy giảm cả cụm |
| I/O và truy cập ngoài | Hạn chế gọi URL, đọc file ngoài phạm vi, ghi đĩa | Rủi ro lộ dữ liệu hoặc tác động hệ thống khác |

Những giá trị ngưỡng phải xuất phát từ nhu cầu nghiệp vụ và khả năng hạ tầng; không có một con số chung phù hợp mọi hệ thống. **Giới hạn ở gateway không thay thế giới hạn tại worker**, đặc biệt khi message queue có thể đưa dữ liệu đến từ các nguồn khác.

### 5.3. Tách ba tầng kiểm tra khác nhau

1. **Cú pháp (syntax):** parser có đọc được JSON/XML/CSV theo format đã chọn không?
2. **Cấu trúc (schema):** các trường, kiểu, enum, độ sâu, kích thước và phiên bản có đúng hợp đồng không?
3. **Ngữ nghĩa và quyền (semantics/authorization):** dữ liệu có hợp lý trong nghiệp vụ và người gọi có được phép thao tác trên tài nguyên tương ứng không?

Ví dụ, JSON `{"role":"admin"}` có thể hoàn toàn hợp lệ về cú pháp nhưng không có nghĩa người gọi được phép tự đặt vai trò. Ngược lại, một file PNG giải mã đúng không có nghĩa nên được xuất trực tiếp ra trình duyệt với header hoặc đường truy cập tùy ý.

**Fail secure:** nếu parse, kiểm tra schema hoặc điều kiện quyền không đáng tin cậy, dừng trước khi thực hiện hành động nhạy cảm. Không viết dữ liệu một phần rồi sau đó báo lỗi, trừ khi nghiệp vụ đã có cơ chế giao dịch và phục hồi an toàn được thiết kế rõ.

## 6. Ví dụ TypeScript: API chỉ tiếp nhận JSON hẹp

Giả sử endpoint cho phép người dùng tạo một mẫu báo cáo với ba trường `name`, `startDate`, `endDate`. Thiết kế muốn loại bỏ XML/YAML và các kiểu input không cần.

Mã giả dưới đây minh họa **giới hạn byte thực tế, charset UTF-8, media type và schema**. Framework thực tế có thể đã đọc/decompress body trước khi handler chạy; trong trường hợp đó phải đặt hạn mức tại **đúng tầng đọc dữ liệu** thay vì gọi lại một stream đã bị tiêu thụ.

```ts
type ReportInput = {
  name: string;
  startDate: string;
  endDate: string;
};

const MAX_BODY_BYTES = 16 * 1024; // Ngưỡng minh họa, tùy nghiệp vụ.

async function readBounded(
  chunks: AsyncIterable<Uint8Array>,
  maxBytes: number
): Promise<Uint8Array> {
  const parts: Uint8Array[] = [];
  let total = 0;
  for await (const part of chunks) {
    total += part.byteLength;
    if (total > maxBytes) {
      throw new Error("BODY_TOO_LARGE");
    }
    parts.push(part);
  }
  const output = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) {
    output.set(part, offset);
    offset += part.byteLength;
  }
  return output;
}

function validateReportInput(value: unknown): ReportInput {
  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error("INVALID_SCHEMA");
  }
  const data = value as Record<string, unknown>;
  const allowed = new Set(["name", "startDate", "endDate"]);
  const keys = Object.keys(data);
  if (keys.length !== 3 || keys.some((key) => !allowed.has(key))) {
    throw new Error("INVALID_SCHEMA");
  }

  if (typeof data.name !== "string" ||
      data.name.length < 1 || data.name.length > 80 ||
      typeof data.startDate !== "string" ||
      typeof data.endDate !== "string") {
    throw new Error("INVALID_SCHEMA");
  }
  const datePattern = /^\d{4}-\d{2}-\d{2}$/;
  if (!datePattern.test(data.startDate) ||
      !datePattern.test(data.endDate)) {
    throw new Error("INVALID_SCHEMA");
  }
  // Cần kiểm chứng thêm ngày thực tồn tại và startDate <= endDate
  // bằng thư viện ngày đáng tin và chính sách thời gian của nghiệp vụ.
  return {
    name: data.name,
    startDate: data.startDate,
    endDate: data.endDate
  };
}

async function createReport(request: RequestWithByteStream) {
  // Parser của lớp HTTP phải áp dụng hợp đồng thống nhất cho header.
  if (!isJsonUtf8ContentType(request.headers)) {
    return response(415, { code: "UNSUPPORTED_MEDIA_TYPE" });
  }
  if (!isIdentityContentEncoding(request.headers)) {
    return response(415, { code: "UNSUPPORTED_CONTENT_ENCODING" });
  }

  let input: ReportInput;
  try {
    const raw = await readBounded(request.byteStream, MAX_BODY_BYTES);
    const source = new TextDecoder("utf-8", { fatal: true }).decode(raw);
    const parsed: unknown = JSON.parse(source);
    input = validateReportInput(parsed);
  } catch {
    return response(400, { code: "INVALID_REPORT_INPUT" });
  }

  const principal = await requireVerifiedPrincipal(request);
  if (!(await mayCreateReport(principal, input))) {
    return response(403, { code: "FORBIDDEN" });
  }
  // Không truyền thẳng parsed object vào model và không lấy role từ body.
  const report = await reportService.createForPrincipal(principal, input);
  return response(201, { id: report.id });
}
```

**Phạm vi và giới hạn của ví dụ:**

- Đây là mã minh họa; `RequestWithByteStream`, `isJsonUtf8ContentType` và các hàm phụ trợ cần hiện thực dựa trên framework thực tế. Phần tính tổng bytes cần chống tràn số/giới hạn trước khi cấp phát; môi trường production nên dùng các API streaming/bounded buffer đáng tin.
- Chức năng được minh họa **không hỗ trợ nén request**. Nếu một proxy giải nén trước handler, phải áp dụng giới hạn đối với cả bytes nén và bytes sau giải nén tại các điểm phù hợp.
- `JSON.parse` thông thường **không phát hiện khóa JSON trùng nhau**: khóa sau có thể ghi đè khóa trước. Nếu hợp đồng cần cấm khóa trùng (đặc biệt với cấu hình bảo mật hoặc nội dung ký số), cần parser hoặc bộ xác minh thích hợp **trước khi** mất thông tin trùng khóa.
- Regex ngày chỉ kiểm tra hình thức; `2026-02-31` có thể khớp regex nhưng không phải ngày thực. Dữ liệu cần được kiểm chứng ngữ nghĩa riêng.
- Một body vừa vượt giới hạn có thể bị chặn bởi HTTP layer với `413 Payload Too Large`; mã `400` tổng quát trong ví dụ chỉ để giữ mã giả ngắn, không phải quy tắc bắt buộc.
- Chuỗi đầu vào còn cần xử lý theo ngữ cảnh sử dụng khi hiển thị, xuất CSV, làm đường dẫn hoặc dùng làm tham số truy vấn. Kiểm chứng schema **không thay thế output encoding hay authorization**.

Điểm có ý nghĩa nhất là: **một endpoint, một định dạng được hỗ trợ, schema chặt, giới hạn tài nguyên và từ chối các nhánh không xác định**.

## 7. Khi dữ liệu có nhiều cách diễn giải: parser differential

**Parser differential** xảy ra khi hai thành phần hiểu **cùng dữ liệu thô theo hai cách khác nhau**. Điều này đặc biệt nguy hiểm nếu thành phần đầu kiểm tra tính hợp lệ hoặc phân quyền nhưng thành phần sau lại xử lý nội dung khác.

Ví dụ tình huống:

- Gateway chuẩn hóa đường dẫn một lần, service chuẩn hóa lại theo cách khác: bộ kiểm tra bảo vệ route A nhưng backend thực thi route B.
- Validator chọn khóa JSON xuất hiện đầu tiên, còn parser ứng dụng chọn khóa cuối cùng: bước xác thực và bước thực thi có thể nhìn thấy các giá trị khác nhau.
- Một thành phần tin MIME từ header, thành phần khác tự nhận dạng format theo nội dung và kích hoạt parser ngoài dự kiến.
- Bộ giải nén hoặc thư viện đọc archive diễn giải tên entry/đường dẫn khác với bước kiểm tra an toàn trước khi giải nén.
- Dịch vụ xác minh chữ ký trên chuỗi dữ liệu đã chuẩn hóa theo quy tắc A, nhưng dịch vụ xử lý lại dùng quy tắc B.

### Cách giảm khác biệt diễn giải

1. **Một hợp đồng dữ liệu đầu vào:** thống nhất encoding, media type, phiên bản schema, chính sách khóa trùng, path và cách xử lý dữ liệu không hợp lệ.
2. **Không parse lại để ra quyết định khác:** parse một lần tại ranh giới tin cậy thích hợp, tạo cấu trúc đã kiểm chứng và truyền mô hình nội bộ có kiểu, không phải raw string không kèm ngữ cảnh.
3. **Canonicalization có thứ tự rõ ràng:** nếu cần chuẩn hóa path hoặc Unicode, xác định chuẩn nào, ở điểm nào, trước bước kiểm tra nào; không cho nhiều tầng chuẩn hóa lặp theo ý riêng.
4. **Không tự động đoán format dựa trên dữ liệu mơ hồ:** yêu cầu nguồn gửi tuyên bố format được phép, rồi xác minh bằng parser và schema tương ứng; nếu không khớp thì từ chối.
5. **Kiểm tra chữ ký và dữ liệu sử dụng:** định nghĩa chính xác bytes hoặc mô hình canonical được ký, bảo đảm thành phần xử lý dùng cùng nội dung đã xác minh.
6. **Test xuyên thành phần:** không chỉ unit test từng parser; phải kiểm thử gateway → service → worker → lưu trữ để tìm sai khác.

Đặc biệt, **“decode thêm lần nữa cho chắc” không phải mặc định an toàn**. Nếu một đoạn dữ liệu đã được kiểm tra sau khi decode một lần nhưng downstream lại decode lần hai, các chuỗi vốn được xem như dữ liệu có thể chuyển nghĩa thành ký tự điều khiển hoặc đường dẫn.

## 8. Bài toán upload tệp: nhận ít format và xử lý theo vùng cách ly

Giả sử một ứng dụng cho người dùng tải lên **ảnh đại diện**. Nhu cầu thực tế chỉ là hiển thị ảnh tĩnh, nhưng một thiết kế ban đầu chấp nhận SVG, GIF, PNG, JPEG, PDF, ảnh nhiều frame và tài liệu văn phòng rồi tự chọn converter phù hợp. Khi đó chức năng đơn giản phải mang theo rất nhiều parser, bộ chuyển đổi và nhánh hiển thị.

Một phương án thu hẹp:

1. **Hợp đồng rõ:** chỉ nhận PNG và JPEG cho ảnh đại diện; giới hạn bytes, kích thước chiều rộng/cao và tổng số pixel; không hỗ trợ SVG động, tài liệu hoặc archive trên endpoint này.
2. **Kiểm chứng format thực:** coi phần mở rộng và `Content-Type` là đầu vào không tin cậy; parser ảnh được phép phải giải mã thành công theo hạn mức.
3. **Xử lý bằng worker quyền thấp:** không có quyền truy cập bí mật production, không cần quyền ghi ngoài vùng làm việc, giới hạn CPU/bộ nhớ và quyền mạng; tránh chạy bộ xử lý bằng tài khoản quản trị.
4. **Tạo đầu ra chuẩn:** giải mã và mã hóa lại ảnh ở format được phép, loại bỏ metadata không cần thiết, giới hạn kích thước đầu ra; không phát trực tiếp file gốc cho người dùng khác như một trang có khả năng chạy nội dung động.
5. **Lưu giữ có kiểm soát:** tệp mới upload ở vùng cách ly, chỉ chuyển sang vùng phục vụ sau khi kiểm tra thành công; đặt quyền truy cập theo người dùng/tài nguyên, không dựa vào tên tệp do client chọn.
6. **Lỗi an toàn:** decoder crash, quá thời gian, sai format hoặc lỗi quét/kiểm tra cần để tệp ở trạng thái không được phát hành; xóa/quản lý tệp tạm theo quy trình.

```mermaid
flowchart TD
    C["Client: PNG/JPEG theo hợp đồng"] --> G["API upload<br/>quota, byte limit, nhận dạng sơ bộ"]
    G --> Q["Quarantine storage<br/>không phục vụ trực tiếp"]
    Q --> W["Worker cô lập<br/>giải mã có giới hạn, encode lại"]
    W -->|"Hợp lệ"| S["Kho ảnh chuẩn hóa<br/>quyền truy cập hẹp"]
    W -->|"Lỗi / quá hạn mức"| R["Từ chối, dọn tệp tạm<br/>và ghi sự kiện"]
    S --> A["API/CDN phục vụ tệp<br/>theo chính sách"]
```

**Lưu ý về phòng vệ chiều sâu:** kiểm tra file signature, decode lại, quét mã độc và cô lập worker là các lớp với mục đích khác nhau. Không lớp nào bảo đảm tuyệt đối. Một ảnh có định dạng hợp lệ vẫn có thể khai thác lỗi decoder; vì vậy, giới hạn quyền worker và bản vá thư viện giải mã vẫn quan trọng. Bên cạnh đó, **chỉ nhận PNG/JPEG không tự bảo đảm an toàn** nếu decoder xử lý không đúng hoặc quota không được thực thi.

### Nếu bắt buộc phải nhận tài liệu phức tạp?

Đối với hệ thống cần PDF hoặc XLSX, không thể chỉ “cấm mọi format phức tạp”. Khi đó có thể:

- Tách một **dịch vụ chuyển đổi chuyên dụng** với phiên bản thư viện được quản lý, giới hạn quyền filesystem, quyền mạng và tài nguyên.
- Vô hiệu hóa các khả năng động, macro, truy cập tài nguyên ngoài và plugin không cần thiết trong phạm vi nền tảng cho phép.
- Xác định **đầu ra duy nhất** để downstream sử dụng; chẳng hạn trích xuất văn bản thuần hoặc ảnh preview, thay vì phát hành raw content để ứng dụng khác parse lại tùy ý.
- Áp dụng giới hạn toàn chuỗi: kích thước nguồn, số trang, số object, thời gian xử lý, số file phát sinh, kích thước đầu ra và độ sâu archive.
- Lưu tệp gốc trong kho được bảo vệ và có chính sách vòng đời; không gắn tệp gốc vào đường thực thi của giao diện quản trị.
- Theo dõi việc vá, thay thế hoặc ngừng hỗ trợ parser khi các thư viện liên quan trở nên không được duy trì.

**Không biến sandbox thành một nhãn hiệu:** chỉ hữu ích khi quyền được giới hạn thật, có ranh giới cô lập, kiểm soát tài nguyên và đường giao tiếp được kiểm thử. Một container có mount host nhạy cảm, socket quản trị hoặc quyền truy cập dữ liệu toàn cục chưa chắc làm giảm hậu quả khi parser bị khai thác.

## 9. Một số quyết định riêng cho format phổ biến

### 9.1. XML: bỏ các tính năng không cần

Nếu nghiệp vụ cần XML, chỉ dùng parser và chế độ hoạt động phù hợp với dữ liệu nhận được. Với tài liệu từ nguồn không tin cậy, tránh xử lý **DTD và external entities** khi không cần; không cho thư viện tự tải resource ngoài hay truy cập file cục bộ chỉ vì nội dung XML tham chiếu đến chúng.

Không dựa vào một tên cờ “disable XXE” áp dụng chung cho mọi thư viện: cần xác minh **cấu hình thực tế của parser, phiên bản và các đường parse phụ**. Giới hạn độ sâu cây, kích thước văn bản và thời gian xử lý; sử dụng schema phù hợp khi cần.

### 9.2. YAML: hạn chế kiểu động và alias

YAML thuận tiện cho cấu hình do người vận hành kiểm soát nhưng chứa nhiều khả năng như tag, alias, biểu diễn đối tượng và kiểu dữ liệu suy diễn. Nếu cho người dùng gửi YAML, cần tránh chế độ deserialize đối tượng tùy ý, giới hạn alias/độ sâu và kiểm chứng cấu trúc sau parse. Đối với API công khai chỉ cần đối tượng đơn giản, cân nhắc **không nhận YAML** ngay từ đầu.

Một nguyên tắc dễ áp dụng: **cấu hình có nguồn phát hành tin cậy** và **dữ liệu từ người dùng chưa kiểm chứng** không nên đi qua cùng parser/quyền xử lý nếu không thật cần thiết.

### 9.3. CSV: format đơn giản vẫn có ngữ nghĩa ở công cụ mở tệp

Một file CSV là văn bản phân tách dòng/cột nhưng parser có thể khác nhau về ký tự quote, dấu phân cách, xuống dòng, encoding và hàng không đủ cột. Hãy quy định nhất quán: số cột, header, độ dài mỗi ô, số dòng, encoding và quy tắc khi một dòng sai.

Khi xuất dữ liệu do người dùng nhập để mở bằng bảng tính, các ứng dụng bảng tính có thể **diễn giải ô như công thức**. Điều này không phải lỗi của bộ đọc CSV ở backend mà là rủi ro tại **đường xuất và công cụ tiêu thụ**. Nếu hệ thống chỉ cần giá trị văn bản, cần áp dụng chiến lược xuất phù hợp cho phần mềm đích, kiểm thử các giá trị bắt đầu bằng ký tự có ý nghĩa công thức và tránh dùng raw CSV làm kênh truyền dữ liệu có quyền cao.

Không áp dụng một tiền tố escape tùy ý rồi mặc định mọi phần mềm bảng tính đều xử lý giống nhau. Kiểm chứng với trình đọc được hỗ trợ và khả năng người nhận có thể thay đổi format hoặc loại bỏ ký tự bảo vệ.

### 9.4. Archive: giới hạn trước khi giải nén và trong khi ghi tệp

Khi phải hỗ trợ ZIP hoặc tar, các nguy cơ thiết kế gồm kích thước nở sau giải nén, số lượng entry rất lớn, đường dẫn `../`, đường dẫn tuyệt đối, liên kết, tên trùng, archive lồng nhau và metadata quyền tệp.

Cần bảo đảm mọi entry sau khi chuẩn hóa **vẫn nằm trong thư mục tạm được phép**, không tạo hoặc đi theo liên kết đến ngoài phạm vi, không ghi đè tài nguyên quan trọng; đồng thời có quota **trên tổng dung lượng, tổng entry, độ sâu và thời gian**. Chặn input trước khi thực hiện các tác dụng phụ không thể đảo ngược. Nếu nghiệp vụ không cần archive, loại bỏ hẳn khả năng upload archive là phương án ít phức tạp hơn.

### 9.5. Regex và “parser tự viết”

Một đoạn code dùng regex để “parse” format phức tạp thường thiếu các trường hợp escape, encoding, cấu trúc lồng nhau hoặc thứ tự biến thể. Một số biểu thức chính quy còn có thể tiêu tốn CPU rất lớn với đầu vào được xây dựng phù hợp (**Regular Expression Denial of Service — ReDoS**).

Ưu tiên thư viện parser được duy trì và cơ chế validate theo schema thay vì ghép nhiều regex không được kiểm chứng. Với regex vẫn cần thiết, giới hạn độ dài input, chọn biểu thức không có nhánh backtracking nguy hiểm hoặc engine có thời gian xử lý có thể dự đoán, và kiểm thử đầu vào biên.

## 10. Cách ly parser và giới hạn hậu quả nếu parser có lỗi

Việc thu hẹp format nhằm giảm khả năng tiếp xúc nhưng **không đủ nếu parser còn lại bị khai thác**. Defense in Depth nên giới hạn hậu quả:

| Biện pháp | Hậu quả được giảm | Giới hạn cần nhớ |
| --- | --- | --- |
| Chạy parser trong tiến trình/worker riêng | Giảm ảnh hưởng của crash, lỗi bộ nhớ tới web server | Chưa đủ nếu worker có cùng quyền dữ liệu hoặc tài nguyên với service chính |
| Danh tính và quyền hệ thống tối thiểu | Giảm phạm vi file, mạng và API có thể bị lạm dụng | Quyền read-all vẫn nguy hiểm với dữ liệu nhạy cảm |
| Vùng tệp tạm cô lập | Tránh ghi đè tệp quan trọng hoặc ảnh hưởng dữ liệu khác | Cần quota và xử lý symlink/path đúng |
| Hạn chế hoặc cắt quyền mạng | Giảm khả năng gọi tài nguyên nội bộ và tài nguyên ngoài | Có thể vẫn còn đường ảnh hưởng qua queue, log, output |
| CPU, memory, thời gian và số tiến trình có quota | Giới hạn khả năng làm cạn tài nguyên diện rộng | Giới hạn không được đặt quá cao so với sức chịu tải hệ thống |
| Quarantine và chỉ xuất dữ liệu chuẩn hóa | Tránh phục vụ trực tiếp nội dung chưa kiểm chứng | Bước chuyển đổi cũng cần bảo vệ; đầu ra phải có quyền truy cập |
| Ghi sự kiện, cảnh báo, kill/restart | Phát hiện và phục hồi khi decoder lỗi nhiều lần | Giám sát không thay thế việc ngăn rò rỉ đã xảy ra |

Đường xử lý nên có **idempotency và cleanup**: một tệp lỗi không được gây vòng lặp retry vô hạn, sinh vô số bản sao hoặc để nhiều tệp tạm tồn tại sau khi tác vụ thất bại. Với job bất đồng bộ, retry cần tuân thủ giới hạn số lần, thời gian và tài nguyên, có đường đưa tác vụ vào trạng thái thất bại để điều tra.

### Nguyên tắc fail secure tại điểm xuất dữ liệu

Nếu parser không thể xác minh nội dung, **không tự chuyển sang xem tệp như HTML, không tự bỏ bước scan, không phát raw bytes dưới quyền truy cập công khai**. Dữ liệu có thể được giữ ở trạng thái `REJECTED` hoặc `PENDING_REVIEW` theo quy trình; người dùng nhận mã lỗi rõ ràng, còn log nội bộ giữ chi tiết kỹ thuật đã được làm sạch.

Khi một parser crash, việc tự động khởi động lại worker có thể hỗ trợ vận hành, nhưng không được ngầm đánh dấu tệp đã thành công hoặc tiếp tục các tác vụ phụ thuộc vào một kết quả chưa được xác minh.

## 11. Ví dụ kiến trúc: đơn giản hóa chức năng import nhân sự

### Bối cảnh

Một ứng dụng quản trị nhân sự hỗ trợ import nhân viên từ CSV, XLSX, XML và ZIP chứa nhiều tệp. Import chạy với tài khoản dịch vụ có quyền tạo nhân viên trong nhiều phòng ban. Khi người dùng tải lên file, API lưu tệp rồi worker tự đoán format, chuyển thành bản ghi nhân sự và ghi trực tiếp vào database.

Những rủi ro cần đánh giá:

- **Số lượng parser lớn:** mỗi format mang theo thư viện và các quy tắc riêng; ZIP và XLSX có lớp archive nén.
- **Tự đoán format:** một file tên `employees.csv` có thể chứa nội dung khác, làm worker chọn parser không dự kiến.
- **Không có hạn mức tổng:** có thể tiêu tốn nhiều bộ nhớ/CPU khi giải nén hoặc parse dữ liệu lồng nhau.
- **Quyền worker rộng:** lỗi parse hoặc logic có thể ảnh hưởng nhân viên của phòng ban không liên quan.
- **Ghi dữ liệu trước khi validate xong:** 100 dòng đầu được nhập rồi đến dòng lỗi, tạo trạng thái không nhất quán.
- **Nhiều cách hiểu schema:** parser CSV và XLSX có thể chuyển số ID, ngày tháng hoặc ô trống theo những cách khác nhau.

### Phương án giảm bề mặt tấn công

Trong ví dụ này, nhóm nghiệp vụ xác nhận **chỉ cần import CSV UTF-8 theo mẫu cố định**. API mới:

1. Công bố duy nhất `text/csv` với encoding và quy tắc quote/line ending được xác định; ngừng XML, XLSX, ZIP sau lộ trình chuyển đổi cho người dùng cũ.
2. Có giới hạn bytes, số dòng, số cột, độ dài từng trường và thời gian xử lý. Dùng **một parser CSV được lựa chọn và cấu hình nhất quán**, không thử nhiều parser khi lỗi.
3. Yêu cầu header đúng schema, ví dụ `employeeId,fullName,departmentCode`; kiểm tra mỗi dòng theo cấu trúc, tập giá trị cho phép và ngữ nghĩa nghiệp vụ. Không tự suy ID thành số hoặc bỏ số 0 ở đầu.
4. Đưa dữ liệu vào **khu vực staging**, kiểm tra toàn bộ lô, các bản ghi trùng và quyền của người nhập trước khi commit.
5. Sử dụng worker với danh tính riêng và quyền tạo nhân viên **chỉ trong phạm vi tổ chức/phòng ban được xác minh**; không dùng DB superuser.
6. Trả cho người dùng báo cáo những dòng bị từ chối với thông tin đủ để sửa lỗi, không trả stack trace hoặc dữ liệu của người khác. Không tự động “bỏ qua dòng xấu” nếu chính sách yêu cầu toàn lô nhất quán.
7. Chỉ commit sau khi các kiểm tra cần thiết thành công và trong cơ chế giao dịch/khôi phục phù hợp; ghi sự kiện về chủ thể nhập, số bản ghi và kết quả.

```mermaid
flowchart LR
    U["Người nhập dữ liệu"] --> A["API: CSV UTF-8, giới hạn bytes"]
    A --> Q["Kho cách ly"]
    Q --> P["Parser CSV duy nhất + schema + quota"]
    P --> V["Staging và kiểm tra toàn lô"]
    V --> Z{"Đủ quyền và hợp lệ?"}
    Z -->|"Có"| C["Commit trong phạm vi tenant"]
    Z -->|"Không"| R["Trả lỗi, không ghi dữ liệu"]
```

### Ma trận quyết định trước và sau

| Khía cạnh | Trước | Sau | Rủi ro còn lại |
| --- | --- | --- | --- |
| Format | CSV, XLSX, XML, ZIP; tự nhận dạng | CSV UTF-8 theo hợp đồng được công bố | Parser CSV vẫn có thể lỗi, cần cập nhật và test |
| Parser | Nhiều thư viện và converter | Một đường parse với schema chung | CSV có trường quote/line ending biên cần kiểm thử |
| Hạn mức | Chỉ kiểm tra file size khai báo | Giới hạn bytes đọc, dòng, cột, độ dài và thời gian | Quá nhiều tác vụ đồng thời vẫn cần quota/rate limit |
| Ghi dữ liệu | Parse đến đâu ghi đến đó | Staging, validate, commit có kiểm soát | Lỗi trong transaction/khôi phục cần được thiết kế |
| Quyền worker | Có thể ghi toàn tổ chức | Quyền theo tenant/phòng ban đã xác minh | Nếu nguồn tenant bị giả mạo, nhiều lớp có thể cùng sai |
| Xử lý lỗi | Thử parser khác hoặc bỏ qua dòng | Từ chối theo chính sách và báo lỗi rõ ràng | Cần đường hỗ trợ nhập dữ liệu hợp lệ |

**Đánh đổi sử dụng:** bỏ XLSX khiến một số người dùng phải xuất CSV trước. Đây là chi phí vận hành có thật; nhóm nên đo số người bị ảnh hưởng, cung cấp mẫu CSV, báo lỗi có số dòng và hướng dẫn chuyển đổi. Nếu XLSX thật sự là yêu cầu quan trọng, giữ **một dịch vụ chuyển đổi riêng có kiểm soát** có thể hợp lý hơn là cho tất cả backend service tự đọc workbook.

## 12. Security requirements và tiêu chí chấp nhận

Quyết định “giảm parser” cần chuyển thành những điều kiện có thể thử:

| Mã | Yêu cầu bảo mật | Bằng chứng chấp nhận |
| --- | --- | --- |
| ASR-01 | Endpoint chỉ nhận các media type đã công bố; không thử parser thay thế khi input lỗi | File/format ngoài danh sách bị từ chối; không có bản ghi hoặc tệp được phát hành |
| ASR-02 | Mỗi đầu vào có giới hạn bytes, độ sâu, số phần tử và thời gian tương xứng nghiệp vụ | Fault test vượt từng hạn mức dừng đúng lúc, không làm quá tải worker |
| ASR-03 | Sau parse, dữ liệu phải vượt schema và kiểm tra ngữ nghĩa trước khi dùng cho thao tác nhạy cảm | Trường lạ, kiểu sai, ngày không tồn tại, dữ liệu trùng bị xử lý theo hợp đồng |
| ASR-04 | Các thành phần dùng cùng quy tắc diễn giải input ảnh hưởng quyết định quyền | Test gateway/service/worker nhất quán với khóa trùng, encoding và path |
| ASR-05 | Parser từ nguồn không tin cậy chạy với quyền tối thiểu và môi trường giới hạn | Thử truy cập mạng/tệp/secret ngoài phạm vi bị từ chối |
| ASR-06 | Khi parser/decoder lỗi, không phát hành tệp hoặc ghi một phần dữ liệu nhạy cảm trái chính sách | Kiểm tra DB, queue, storage và trạng thái job sau lỗi |
| ASR-07 | File upload được kiểm chứng theo format cho phép và đầu ra chuẩn hóa khi cần | File trá hình hoặc lỗi decode bị từ chối; tệp gốc không truy cập công khai |
| ASR-08 | Việc thêm format mới phải qua review rủi ro, quyền, tài nguyên và test | Có ADR, owner, giới hạn parser, kiểm thử và phương án ngừng hỗ trợ |

Một yêu cầu rõ nên chỉ ra **đầu vào thuộc phạm vi nào, kết quả nào phải bị từ chối và điều gì không được xảy ra**. Viết “hệ thống phải kiểm tra file cẩn thận” không đủ để thiết kế hoặc chứng minh.

## 13. Ma trận kiểm thử dữ liệu bất thường và đường lỗi

Kiểm thử format cần bao gồm input hợp lệ, sai cú pháp, sai schema, tác động tới tài nguyên và **đường đi qua nhiều thành phần**. Nên thực hiện trong môi trường kiểm soát với dữ liệu thử nghiệm; không dùng tệp gây cạn tài nguyên trên hệ thống sản xuất.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| P01 | Gửi JSON hợp lệ, đúng schema và đúng quyền | Thao tác được thực hiện trong phạm vi cấp phép |
| P02 | Gửi XML/YAML lên endpoint chỉ hỗ trợ JSON | Bị từ chối, không có fallback parser |
| P03 | JSON bị cắt giữa chừng hoặc sai UTF-8 | Bị từ chối, không ghi dữ liệu |
| P04 | JSON có trường lạ, kiểu sai hoặc đối tượng lồng sâu ngoài giới hạn | Bị từ chối theo schema/quota |
| P05 | JSON có khóa trùng ở trường ảnh hưởng bảo mật | Theo chính sách thống nhất, ưu tiên **từ chối** nếu hợp đồng cấm; không để validator/backend hiểu khác |
| P06 | Header content type và bytes tệp không khớp | Không chọn parser ngoài danh sách; không phát hành tệp |
| P07 | Request không khai `Content-Length` nhưng stream vượt kích thước thật | Bộ giới hạn bytes thực đọc chặn request |
| P08 | Dữ liệu nén có kích thước sau giải nén vượt quota | Giải nén dừng an toàn; không cạn bộ nhớ/đĩa |
| P09 | Archive có đường dẫn tuyệt đối, liên kết hoặc đường dẫn đi lên thư mục cha | Không ghi ra ngoài thư mục tạm; không ghi đè tệp khác |
| P10 | Tệp ảnh khai báo kích thước nhỏ nhưng số pixel giải mã vượt ngưỡng | Worker dừng, không tạo thumbnail |
| P11 | Parser tài liệu cố gọi tài nguyên mạng ngoài | Bị chính sách cách ly chặn; không làm lộ credential |
| P12 | Decoder crash hoặc job timeout | Không phát hành nội dung; dọn/quản lý tệp tạm và ghi sự kiện |
| P13 | Một lô CSV có dòng dữ liệu sai ở cuối | Không commit một phần trái hợp đồng; trả lỗi có vị trí dòng |
| P14 | Dữ liệu CSV được mở bằng bảng tính có ô dễ bị hiểu thành công thức | Đường xuất được kiểm thử với trình tiêu thụ hỗ trợ; không tạo hiệu ứng không mong muốn |
| P15 | Gateway và app gặp đường dẫn/encoding khác cách hiểu | Cả hai thống nhất hoặc từ chối; không kiểm tra route này rồi gọi route khác |
| P16 | Input hợp lệ cú pháp nhưng người dùng không có quyền | Không thực thi; không lộ dữ liệu hoặc tác dụng phụ |
| P17 | Một user gửi nhiều job parse cùng lúc | Quota/điều tiết hàng đợi bảo vệ CPU, RAM và dịch vụ khác |
| P18 | Tệp lỗi được retry nhiều lần | Có giới hạn retry, backoff và trạng thái thất bại; không tạo vòng lặp |
| P19 | Phiên bản parser mới thay đổi cách diễn giải input cũ | Kiểm thử tương thích và sai khác trước phát hành |
| P20 | Parser quét xong nhưng bước lưu trữ/authorization lỗi | Không phát hành tệp hoặc dữ liệu trong trạng thái chưa được phép |

### Test ở mức nghiệp vụ

```ts
// Mã giả kiểm thử: biểu diễn hành vi cần chứng minh.
test("không fallback sang parser khác khi input JSON sai", async () => {
  const request = fixtures.request({
    contentType: "application/json",
    body: "<report><name>A</name></report>"
  });
  const result = await api.createReport(request);

  expect(result.status).not.toBe(201);
  expect(await reports.countNew()).toBe(0);
  expect(parsers.xml.callCount()).toBe(0);
});

test("không phát hành ảnh khi decoder bị lỗi", async () => {
  imageDecoder.stubFailure("DECODE_FAILED");
  const upload = await fixtures.uploadCandidate("avatar.png");

  const result = await worker.process(upload.id);

  expect(result.kind).toBe("rejected");
  expect(await publishedImages.exists(upload.id)).toBe(false);
});

test("lô import sai không tạo bản ghi một phần", async () => {
  const input = fixtures.csvWithInvalidLastRow();
  const before = await employees.countForTenant("A");

  const result = await importer.process({
    tenantId: "A",
    csv: input
  });

  expect(result.kind).toBe("validation_error");
  expect(await employees.countForTenant("A")).toBe(before);
});
```

Đối với các phép kiểm tra resource exhaustion, cần đo **bytes đọc, bộ nhớ đỉnh, CPU, số file tạm, thời gian và số job bị giữ**. Một bài test trả về `400` nhưng worker trước đó đã dùng hết memory vẫn chưa chứng minh việc giới hạn tài nguyên là có hiệu quả.

### Fuzzing, property-based và regression test

**Fuzzing** đưa nhiều biến thể đầu vào vào parser trong môi trường được kiểm soát để tìm crash, hang và sai khác diễn giải. **Property-based tests** xác minh các bất biến như “mọi input ngoài schema đều không được tạo bản ghi” hoặc “parse lỗi không có side effect”. Với ranh giới nhiều parser, sử dụng **differential tests** so sánh cách gateway, validator và service xử lý cùng một tập input, đặc biệt ở dữ liệu bị từ chối.

Kết quả lỗi cần trở thành **regression test** cho phiên bản parser hoặc cấu hình mới; khi parser được cập nhật, chạy lại corpus test và kiểm thử các giới hạn đã cam kết. Fuzzing không thay thế việc loại bỏ format không cần hoặc việc kiểm soát quyền của tiến trình.

## 14. Quản lý vòng đời format và thư viện parser

Giảm bề mặt tấn công là một quyết định cần được duy trì khi hệ thống thay đổi:

- **Có danh sách format được phép:** endpoint nào nhận format nào, phiên bản bao nhiêu, ai chịu trách nhiệm và khi nào sẽ hết hỗ trợ.
- **Giới hạn phụ thuộc:** ưu tiên thư viện được bảo trì, phiên bản xác định và không kéo thêm bộ chuyển đổi không dùng tới. Theo dõi thư viện parse trực tiếp **và phụ thuộc gián tiếp**.
- **Đánh giá thay đổi format như thay đổi bảo mật:** thêm YAML, SVG, ZIP hoặc chế độ chuyển đổi mới có thể mở thêm quyền đọc tệp, quyền mạng và đường thực thi; không coi đó chỉ là một thay đổi giao diện.
- **Tắt khả năng không sử dụng:** mô-đun giải mã, plugin, parser dự phòng và API import cũ cần được gỡ hoặc vô hiệu hóa thực sự sau khi hết hỗ trợ.
- **Sở hữu rõ đường lỗi:** biết ai nhận cảnh báo khi parser crash, quota vượt, kích thước đầu ra tăng bất thường hoặc tệp bị giữ ở quarantine quá lâu.
- **Phát hành có kiểm chứng:** regression, fuzzing theo phạm vi, test parser differential, kiểm soát memory/CPU và thử khôi phục trạng thái job.

### Các tín hiệu đo hiệu quả

| Tín hiệu | Diễn giải |
| --- | --- |
| Số định dạng nhận từ nguồn không tin cậy trên mỗi endpoint | Có thêm nhánh parse hay đã thu hẹp hợp đồng? |
| Số parser/converter trong đường thực thi thực tế | Đã loại bỏ phụ thuộc không còn cần thiết chưa? |
| Tỷ lệ yêu cầu bị từ chối vì format ngoài danh sách | Có client cũ hoặc hành vi bất thường cần điều tra không? |
| Thời gian và bộ nhớ cực đại của một tác vụ parse | Hạn mức có giữ được trên input biên không? |
| Số crash/timeout của worker xử lý dữ liệu | Có parser hoặc format đầu vào gây lỗi lặp không? |
| Số tệp bị giữ ở quarantine và thời gian chờ | Đường xử lý lỗi có tạo tồn đọng nguy hiểm không? |
| Số format đã ngừng hỗ trợ và đường cũ đã xóa | Có giảm được bề mặt tấn công thật, hay chỉ ẩn trong UI? |

**Không diễn giải các chỉ số đơn lẻ thành mức độ an toàn tuyệt đối.** Ít thư viện hơn là một tín hiệu tốt về giảm độ phức tạp, nhưng một decoder còn lại vẫn có thể bị khai thác nếu không giới hạn quyền và tài nguyên.

## 15. Ghi quyết định bằng Architecture Decision Record (ADR)

Một ADR minh họa cho chức năng ảnh đại diện:

> **Bối cảnh:** Upload avatar hiện nhận JPEG, PNG, SVG, GIF và PDF; downstream dùng nhiều parser và converter, trong khi sản phẩm chỉ hiển thị ảnh tĩnh.
>
> **Quyết định:** Chỉ nhận PNG/JPEG. API giới hạn dung lượng đầu vào; worker riêng giải mã trong hạn mức và tạo ảnh đầu ra chuẩn hóa. File gốc không phát hành trực tiếp.
>
> **Yêu cầu bảo mật:** Từ chối định dạng không hỗ trợ, sai schema hoặc quá giới hạn; decoder lỗi không xuất ảnh; parser không có quyền truy cập dữ liệu khách hàng ngoài tác vụ.
>
> **Đánh đổi:** Người dùng có SVG/GIF cần chuyển đổi trước; cung cấp hướng dẫn và thời hạn ngừng định dạng cũ.
>
> **Phương án khác:** Giữ mọi format và tăng bộ lọc; hoặc tách một dịch vụ chuyển đổi chấp nhận nhiều format. Phương án đầu có bề mặt tấn công lớn hơn; phương án sau phù hợp hơn nếu nhu cầu nhiều format là bắt buộc.
>
> **Kiểm chứng:** Test đúng format, format trá hình, decoder crash, ảnh quá số pixel, đầu ra không còn nội dung động, đường truy cập kho và hành vi retry.
>
> **Rủi ro còn lại:** Lỗi trong decoder PNG/JPEG hoặc lớp tạo ảnh vẫn có thể xảy ra; tiếp tục cập nhật thư viện, hạn chế quyền worker và giám sát.
>
> **Đánh giá lại:** Khi nhu cầu sản phẩm thực sự cần một format khác hoặc bộ decoder/kiến trúc xử lý thay đổi.

ADR ghi rõ **vì sao bỏ một format** thay vì chỉ thay file cấu hình để chặn đuôi tệp. Điều này giúp những lần phát triển sau không tự mở lại đường cũ mà bỏ qua lý do bảo mật.

## 16. Bài tập thực hành

**Bối cảnh:** Một cổng quản trị cho phép nhân viên import dữ liệu đối tác. Hệ thống nhận JSON, YAML, XML, XLSX và file ZIP chứa các định dạng trên. API tự đoán format từ nội dung; nếu parse lỗi, thử parser khác. Worker có quyền đọc nhiều tenant để “xử lý nhanh”; khi file có lỗi ở dòng thứ 500, 499 dòng đầu đã được ghi vào database.

**Yêu cầu:**

1. Xác định ít nhất **bốn ranh giới tin cậy** và **năm điểm parser/decoder** trong luồng từ client đến database.
2. Chọn những format thật sự cần giữ cho nghiệp vụ; giải thích cách giảm số parser và hạn chế các tính năng còn lại.
3. Đề xuất **giới hạn tài nguyên** phù hợp cho request, file nén (nếu giữ), số bản ghi, cấu trúc lồng nhau, thời gian và số job đồng thời.
4. Viết **ba security requirements có thể kiểm thử** về format được hỗ trợ, bảo vệ phạm vi tenant và trạng thái dữ liệu khi parse lỗi.
5. Thiết kế luồng mới từ nhận file → kiểm chứng format → parse → validate toàn bộ lô → kiểm tra quyền → commit; chỉ rõ bước nào được thực hiện bởi worker quyền thấp.
6. Nêu ít nhất **sáu ca kiểm thử**, trong đó phải có một file sai format nhưng đúng phần mở rộng, một trường hợp parser differential, một ca vượt quota, một ca thiếu quyền và một ca lỗi ở cuối lô.
7. Đề xuất cách chuyển đổi người dùng đang dùng XLSX/YAML sang format mới mà không đột ngột làm gián đoạn công việc hợp lệ.
8. Chỉ ra một **rủi ro còn lại** sau khi đã giảm format và cơ chế phòng vệ chiều sâu cho rủi ro đó.

**Gợi ý đánh giá:** Nếu khách hàng chỉ cần dữ liệu bảng, có thể công bố CSV UTF-8 hoặc JSON với schema cố định; không phải hỗ trợ cả năm format chỉ để nhập cùng ba trường. Chặn format ngoài hợp đồng, không tự fallback, giới hạn bytes thực/độ sâu/số dòng, kiểm tra toàn lô trước khi commit, tách quyền worker theo tenant. Đối với XLSX cần thiết, cân nhắc dịch vụ chuyển đổi riêng thay vì mở quyền/format của mọi service. Kiểm tra rằng khi lỗi xảy ra, **không có bản ghi sai được nhập và không có tệp chưa kiểm chứng được phát hành**.

## 17. Checklist khi review thiết kế parser và format

1. **Format này có thật sự cần không?** Có thể bỏ hoặc thay bằng format đơn giản hơn mà vẫn đáp ứng nghiệp vụ?
2. **Ai kiểm soát dữ liệu nguồn?** Một đầu vào đã lưu có còn được xem là không tin cậy khi worker đọc lại?
3. **Những parser/decoder nào chạy trên đường thực tế?** Có parser gián tiếp qua thư viện, converter hoặc plugin không?
4. **Có chế độ tự nhận dạng hoặc fallback nào không?** Dữ liệu không hợp lệ có bị từ chối thay vì thử một format khác?
5. **Hợp đồng encoding, charset, duplicate key, canonicalization và phiên bản schema** đã được xác định rõ và nhất quán giữa các tầng chưa?
6. **Hạn mức raw và decoded** có bao phủ số byte, độ sâu, số entry, số pixel, thời gian, bộ nhớ, CPU và concurrency không?
7. **Parser có quyền gì?** Có thể đọc secret, gọi dịch vụ mạng, ghi tệp ngoài vùng tạm, sửa dữ liệu hoặc thực hiện hành động quản trị không?
8. **Sau parse có schema và kiểm chứng ngữ nghĩa?** Client có thể đưa trường quyền/tenant tự khai để thay kết quả authorization không?
9. **Khi parse lỗi hoặc timeout, điều gì xảy ra?** Có side effect trong database, hàng đợi, object storage hoặc endpoint xuất dữ liệu không?
10. **Dữ liệu đầu ra được tiêu thụ như thế nào?** Có rủi ro được diễn giải lại thành HTML, CSV formula, path, script hoặc tệp có thể thực thi không?
11. **Có thử nghiệm xuyên thành phần?** Gateway, API, worker và công cụ xuất có thống nhất diễn giải dữ liệu nhạy cảm không?
12. **Format sẽ được duy trì thế nào?** Có owner, chính sách cập nhật thư viện, regression test, kế hoạch loại bỏ format cũ và ADR không?

## Ghi nhớ

**Giảm parser và format phức tạp** là phương pháp trực tiếp để **thu hẹp bề mặt tấn công trước khi hệ thống đi vào vận hành**. Hãy chọn **ít format nhất đáp ứng nghiệp vụ**, chỉ dùng những tính năng cần thiết, xác định hợp đồng parse thống nhất, đặt giới hạn tài nguyên trước và trong khi giải mã, kiểm chứng schema và ngữ nghĩa, chạy parser với **đặc quyền tối thiểu** và **không tiếp tục thao tác nhạy cảm khi kiểm tra thất bại**. Chứng minh bằng kiểm thử rằng khi định dạng sai, parser lỗi hoặc dữ liệu bị diễn giải khác nhau, hệ thống vẫn **không vượt quyền, không làm lộ dữ liệu, không tạo tác dụng phụ ngoài ý muốn và không làm cạn tài nguyên vượt giới hạn đã thiết kế**.
