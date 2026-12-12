# Tách storage key nội bộ khỏi tên hiển thị

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, dữ liệu tên tệp do người dùng gửi phải được xem là metadata không tin cậy, không phải định danh lưu trữ. Ứng dụng cần tách ít nhất ba khái niệm: **storage key** dùng nội bộ để định vị object/file; **display name** dùng để hiển thị cho người dùng; và **original filename** là tên mà client khai báo lúc upload, chỉ giữ lại khi có nhu cầu nghiệp vụ hoặc kiểm toán.

Nếu dùng tên tệp do người dùng cung cấp làm đường dẫn hoặc object key, các ký tự phân cách, chuỗi traversal, Unicode bất thường, tên trùng, tên dành riêng của hệ điều hành hoặc ký tự điều khiển có thể gây ghi đè, đọc nhầm tệp, vượt thư mục lưu trữ, sai lệch audit hoặc header injection. Tên hiển thị cũng có thể được đưa vào HTML, JSON, log hoặc HTTP header; mỗi nơi có quy tắc xử lý riêng.

Thiết kế an toàn là sinh storage key ở phía server, lưu quan hệ giữa key và metadata trong database, giới hạn quyền truy cập bằng object ID/authorization, rồi chỉ dùng display name ở những vị trí hiển thị đã được xử lý đúng context. Storage key không phải quyền truy cập; display name không phải đường dẫn; original filename không phải nguồn sự thật về loại hay nội dung tệp.

## 1. Ba giá trị có vai trò khác nhau

Một hệ thống upload/download nên định nghĩa rõ các field:

| Field | Mục đích | Ai kiểm soát | Được dùng làm đường dẫn? |
|---|---|---|---|
| `storage_key` | Định vị object trong filesystem/object storage | Server | Có, trong storage adapter và theo quy tắc nội bộ |
| `display_name` | Tên dễ đọc trong giao diện | Server tạo từ metadata đã kiểm tra; vẫn là dữ liệu cần encode khi render | Không |
| `original_filename` | Tên client khai báo lúc upload, nếu cần lưu để đối chiếu | Client cung cấp | Không |
| `object_id` | Định danh bản ghi/file trong API và domain | Server | Không tự động; dùng để tra bản ghi và authorization |
| `content_type_detected` | Loại nội dung được phát hiện bằng kiểm tra | Server/parser/scanner | Không |
| `tenant_id` / `owner_id` | Ràng buộc quyền sở hữu và phạm vi dữ liệu | Server/domain | Không lấy từ filename |

Ví dụ metadata record:

```json
{
  "object_id": "01JQ8N4M5T3Z6X7K9P2R1A0BCD",
  "tenant_id": "tenant-42",
  "storage_key": "objects/7f/7f4a8e2d-4f7b-4b28-9f0a-1e3b2c4d5a6f",
  "display_name": "Bao cao quy 1.pdf",
  "original_filename": "Báo cáo quý 1.pdf",
  "content_type_detected": "application/pdf",
  "size_bytes": 284120,
  "sha256": "…",
  "scan_status": "CLEAN"
}
```

`storage_key` ở đây là key nội bộ được server tạo. `display_name` là nhãn để người dùng nhận biết object; `original_filename` chỉ lưu khi có lý do cụ thể. `object_id` là ID để API tham chiếu bản ghi, nhưng mọi thao tác vẫn phải kiểm tra người gọi có quyền với object đó. Không coi object ID hoặc storage key khó đoán là cơ chế authorization.

Có thể không cần lưu cả `display_name` và `original_filename` nếu sản phẩm không có nhu cầu phân biệt tên đã chuẩn hóa với tên gốc. Điều quan trọng là không dùng bất kỳ field tên nào làm storage location.

## 2. Vì sao filename không phải storage key

Tên tệp đến từ multipart request, API, đồng bộ đám mây hoặc import batch đều có thể bị kiểm soát bởi client. Ngay cả khi trình duyệt thường gửi tên tệp thông thường, request có thể được tạo bằng script hoặc công cụ tùy ý.

Các rủi ro khi dùng filename làm storage key:

- **Path traversal:** chuỗi có `../`, `..\` hoặc separator hỗn hợp có thể làm đường dẫn thoát khỏi thư mục gốc nếu nối chuỗi không an toàn.
- **Absolute path:** đường dẫn tuyệt đối hoặc dạng ổ đĩa/UNC có thể được diễn giải khác nhau trên Windows, Linux hoặc thư viện storage.
- **Ghi đè do trùng tên:** hai người dùng cùng upload `report.pdf` có thể ghi đè file của nhau nếu key chỉ dựa vào filename.
- **Unicode và normalization:** hai chuỗi nhìn giống nhau có thể có byte representation khác; normalization hoặc case-folding có thể tạo collision.
- **Tên dành riêng và khác biệt hệ điều hành:** Windows, macOS, Linux và object storage có quy tắc khác nhau với dấu chấm cuối, khoảng trắng, reserved names và separator.
- **Control character:** CR/LF, NUL hoặc ký tự điều khiển có thể phá log, header hoặc tooling.
- **Mở rộng giả:** extension không chứng minh file content là loại tương ứng; attacker có thể đặt tên `.pdf` cho nội dung khác.
- **Rò rỉ thông tin:** storage path có thể để lộ username, project, khách hàng, loại tài liệu hoặc cấu trúc nội bộ.

Sinh key độc lập ở server giúp tránh phụ thuộc vào cách client đặt tên, giảm nguy cơ collision và làm cho layout lưu trữ không phản ánh dữ liệu người dùng.

## 3. Sinh storage key ở phía server

Storage key nên là định danh opaque, ổn định, duy nhất trong phạm vi storage namespace và không chứa dữ liệu tên do client gửi. Có thể dùng UUID ngẫu nhiên, ULID hoặc một ID nội bộ được sinh từ CSPRNG/ID generator đã được kiểm chứng.

Ví dụ:

```typescript
import { randomUUID } from "node:crypto";

function createStorageKey(): string {
  return "objects/" + randomUUID();
}
```

Nếu muốn phân tán file theo thư mục con, có thể dùng một phần của ID server-generated làm prefix. Không lấy prefix từ tenant name, username hoặc original filename nếu không có yêu cầu rõ và quy tắc an toàn. Storage adapter nên tự tạo key và chỉ nhận ID/key nội bộ từ domain service.

Các thuộc tính cần có:

- Sinh ở server sau khi request được xác thực và được phép upload.
- Không chứa separator hoặc segment do client quyết định.
- Có uniqueness constraint trong database/storage namespace.
- Không tái sử dụng key của object đã xóa nếu có thể gây nhầm lẫn với URL/cache/audit cũ.
- Không chứa thông tin cá nhân hoặc bí mật.
- Không dùng storage key như bearer token hoặc thay thế authorization.
- Nếu key có tính dự đoán, điều đó vẫn không được làm giảm yêu cầu kiểm tra quyền truy cập.

UUID ngẫu nhiên làm giảm khả năng đoán key nhưng không bảo vệ file nếu endpoint cho phép tải mà không kiểm tra owner/tenant. Mọi download phải xác thực người gọi, kiểm tra quyền với object record, rồi mới lấy storage key từ metadata tin cậy.

## 4. Lưu mapping giữa object ID, storage key và display metadata

Database là nơi giữ mapping giữa định danh public/domain và vị trí lưu trữ. Client gửi `object_id`; server truy vấn bản ghi theo tenant và quyền của người gọi, sau đó lấy `storage_key` từ record đã được kiểm soát.

Luồng download:

1. Client yêu cầu `/files/{object_id}`.
2. Server xác thực session/token.
3. Server tải object metadata theo `object_id` trong phạm vi tenant phù hợp.
4. Server kiểm tra quyền xem/tải file theo owner, ACL, trạng thái và mục đích.
5. Server lấy `storage_key` từ database, không từ query/path do client gửi.
6. Storage adapter đọc object bằng key nội bộ.
7. Response đặt Content-Type và Content-Disposition theo policy.
8. Audit log ghi object ID, actor, action và kết quả; không ghi secret hoặc nội dung file.

Không tạo endpoint như `/download?path=...` hoặc `/download?filename=...` để client quyết định storage location. Cũng không nhận storage key từ body rồi kiểm tra sơ sài bằng regex; storage key nên là chi tiết nội bộ, client chỉ tham chiếu object ID.

Nếu API trả storage key cho client, hãy xem xét lại hợp đồng. Trường hợp đặc biệt cần pre-signed URL cho object storage phải tạo URL ngắn hạn, giới hạn method/object/expiry và coi URL đó là credential; không công khai bucket key hoặc quyền đọc rộng.

## 5. Phân biệt display name với original filename

`original_filename` là dữ liệu client khai báo. Nó có thể hữu ích cho lịch sử upload, hỗ trợ người dùng hoặc kiểm toán, nhưng không nên được dùng trực tiếp ở UI, header hay log.

`display_name` là nhãn mà ứng dụng quyết định cho giao diện. Có thể tạo nó từ tên gốc sau khi áp dụng chính sách:

- Chỉ nhận một filename segment theo contract; từ chối `/`, `\`, NUL và control characters nếu không cần hỗ trợ.
- Giới hạn số ký tự và số byte UTF-8.
- Chuẩn hóa Unicode theo quy ước hiển thị của sản phẩm (thường NFC) để giảm khác biệt nhìn thấy; không dùng normalization thay uniqueness/security checks.
- Xử lý khoảng trắng đầu/cuối và dấu chấm cuối theo chính sách giao diện.
- Không cho tên rỗng; dùng nhãn mặc định do server tạo khi cần.
- Tránh ký tự điều khiển và bidi override/isolate bất thường nếu chúng có thể làm giả phần mở rộng hoặc thứ tự hiển thị.
- Giữ extension như một phần tên hiển thị nếu hữu ích, nhưng không dùng nó để quyết định content type hay quyền thực thi.

Không nên tự động đổi mọi ký tự Unicode thành ASCII nếu sản phẩm cần tên đa ngôn ngữ. Mục tiêu là tên hiển thị dễ đọc, có giới hạn và không gây nhầm lẫn. Dữ liệu vẫn cần HTML encoding khi render, attribute encoding khi đặt trong attribute, JSON serialization trong API và header encoding chuyên dụng khi dùng trong Content-Disposition.

Một lựa chọn là lưu original filename trong metadata hạn chế truy cập, còn display name do người dùng chỉnh sửa qua API riêng. Khi người dùng đổi display name, storage key không thay đổi và không cần di chuyển object.

## 6. Filename không chứng minh loại tệp

Extension chỉ là một gợi ý hiển thị. Không quyết định cách parse, preview hoặc serve file chỉ dựa vào `.pdf`, `.png`, `.docx` hay MIME type do client khai báo.

Kiểm tra upload nên phối hợp:

- Allowlist loại tệp mà nghiệp vụ hỗ trợ.
- Kiểm tra MIME type được gửi nhưng xem là input không tin cậy.
- Phát hiện loại nội dung dựa trên signature/magic bytes hoặc parser phù hợp.
- Parse/scan file bằng thư viện cập nhật và giới hạn tài nguyên.
- Kiểm tra cấu trúc file, kích thước, số trang/entry và độ sâu nén nếu phù hợp.
- Quét malware theo pipeline của sản phẩm; giữ trạng thái `PENDING`, `CLEAN` hoặc `REJECTED`.
- Không phục vụ file cho người dùng khác trước khi scan và policy hoàn tất.
- Nếu file được render trong browser, chọn Content-Type chính xác và cân nhắc phục vụ từ origin riêng.

Không đổi storage key thành tên có extension do client cung cấp chỉ để “đúng loại”. Nếu storage adapter cần suffix để phân loại, suffix phải được suy ra từ loại đã phát hiện và allowlist server-side, không lấy nguyên văn từ filename. Có thể lưu content type và extension đã được chấp nhận riêng trong metadata.

## 7. Path construction chỉ dùng key nội bộ

Với filesystem, đường dẫn phải được tạo từ storage root cố định và key nội bộ đã được server sinh. Không ghép original filename hoặc display name vào path.

Ví dụ Node.js mang tính minh họa:

```typescript
import path from "node:path";

const storageRoot = path.resolve("/srv/app/private-uploads");

function resolveStoragePath(storageKey: string): string {
  // storageKey được tạo trong server-side storage module,
  // không nhận trực tiếp từ request.
  const candidate = path.resolve(storageRoot, storageKey);

  if (
    candidate !== storageRoot &&
    !candidate.startsWith(storageRoot + path.sep)
  ) {
    throw new Error("Storage key escaped the configured root");
  }

  return candidate;
}
```

Đoạn kiểm tra containment là lớp phòng vệ bổ sung, không thay thế việc chỉ nhận key nội bộ đã sinh. Không dùng prefix check thiếu `path.sep`, vì thư mục `/srv/app/private-uploads-evil` có thể bắt đầu bằng chuỗi `/srv/app/private-uploads`. Cũng không dùng `path.normalize` như bằng chứng rằng một input filename đã trở nên đáng tin cậy.

Với storage root có thể bị sửa bởi process khác, cần bảo vệ filesystem permissions, tránh symlink/reparse point không tin cậy và dùng API mở file an toàn theo khả năng của hệ điều hành. Kiểm tra `realpath` rồi mở file có thể tạo TOCTOU nếu đối tượng đường dẫn bị thay đổi giữa hai thao tác. Storage directory nên chỉ được service tin cậy ghi; upload temp file phải nằm trong vùng riêng và được chuyển vào storage qua thao tác atomic/đã kiểm soát.

Nếu storage key là một ID duy nhất không chứa slash, có thể đặt nó dưới một directory cố định. Nếu key có prefix thư mục, mọi segment phải được server tạo và adapter phải enforce quy tắc segment; không chấp nhận key do client tự tạo.

## 8. Object storage cũng cần key nội bộ

Object storage không dùng filesystem path theo nghĩa truyền thống, nhưng object key thường có separator và được dùng trong API, log, policy hoặc URL. Không vì object storage “không có thư mục thật” mà có thể đưa filename tùy ý vào key.

Ví dụ cấu trúc nội bộ:

```text
private-objects/tenant-scope/7f/7f4a8e2d-4f7b-4b28-9f0a-1e3b2c4d5a6f
```

Prefix tenant nên do server lấy từ tenant record đã xác thực, không nhận từ filename hoặc request parameter. Storage key phải được tạo trong storage service; client không có quyền chọn bucket, prefix hoặc key tùy ý.

Kiểm soát cần có:

- Bucket/container không public mặc định.
- IAM/service role chỉ có quyền tối thiểu trên prefix cần thiết.
- Object key không chứa tên, email hoặc dữ liệu nhạy cảm của người dùng.
- Upload/download qua backend hoặc pre-signed URL có thời hạn ngắn và scope hẹp.
- Không log URL có chữ ký hoặc query credential.
- Kiểm tra tenant/object mapping trước khi ký URL tải.
- Không cho client tự chọn metadata/Content-Type được dùng trực tiếp khi serve.
- Xử lý versioning, delete marker và lifecycle theo object ID.

Nếu dùng pre-signed URL, URL chính là credential tạm thời. Không đưa nó vào log, analytics, referer hoặc thông báo công khai. Hết hạn URL không thay thế authorization khi tạo URL.

## 9. Tên hiển thị trong HTML, JSON và giao diện

Display name vẫn là dữ liệu không tin cậy dù server đã tạo hoặc đã lưu trong database. Người dùng có thể sửa tên qua API; import job hoặc admin tool cũng có thể ghi dữ liệu bất thường. Cần encode theo sink:

- HTML body text: dùng template auto-escaping hoặc DOM `textContent`.
- HTML attribute: dùng attribute encoding và đặt giá trị trong dấu nháy; ưu tiên DOM API.
- JSON: dùng JSON serializer; client tiếp tục xử lý field theo context cuối.
- URL: không đặt display name vào path/query bằng nối chuỗi; nếu cần làm tham số, dùng URL API để encode component.
- Log: structured logging, giới hạn độ dài, loại control characters và redact metadata nhạy cảm.
- Accessibility label/tooltip: vẫn là text/attribute context, không dùng raw HTML.

Ví dụ browser-side:

```javascript
const label = document.createElement("span");
label.textContent = file.displayName;

const download = document.createElement("a");
download.textContent = "Tải xuống";
download.href = "/files/" + encodeURIComponent(file.objectId);

row.append(label, download);
```

Trong ví dụ, `displayName` được gán làm text. `objectId` được encode như một URL path component; server vẫn phải xác thực, authorize và tra storage key từ database. Không gán display name vào `innerHTML` hoặc dùng nó làm `href`.

## 10. Content-Disposition và tên tệp khi tải xuống

Download response thường có `Content-Disposition` với filename để browser gợi ý tên lưu file. Đây là HTTP header context; không được nối chuỗi filename trực tiếp vào header.

Các rủi ro:

- CR/LF có thể tạo header injection hoặc làm sai cấu trúc header.
- Dấu nháy và dấu chấm phẩy có thể phá cú pháp quoted parameter.
- Unicode có thể bị diễn giải sai nếu dùng charset/format không đúng.
- Tên file có thể gây nhầm lẫn extension, ví dụ hiển thị một tên an toàn nhưng phần mở rộng thực tế khác.
- Header có thể bị proxy/server library xử lý khác nhau.

Dùng framework/library hỗ trợ RFC 6266 và `filename*` theo RFC 5987/8187, truyền một display filename đã được giới hạn và để thư viện serialize. Không tự ghép `Content-Disposition: attachment; filename="..."`. Cung cấp ASCII fallback khi cần tương thích; tên UTF-8 nên được encode đúng cơ chế `filename*`.

Ngoài ra:

- Loại CR, LF, NUL và control characters trước khi truyền vào API header.
- Giới hạn độ dài tên.
- Không cho phép slash/backslash hoặc path component trong download filename.
- Không tin extension để quyết định Content-Type.
- Dùng `Content-Type` từ loại nội dung đã phát hiện/được policy chấp nhận.
- Cân nhắc `X-Content-Type-Options: nosniff`.
- Với loại file không cần render trực tiếp, cân nhắc `Content-Disposition: attachment`.
- Không đặt response header từ `original_filename` nguyên bản.

Tên được gợi ý khi lưu về máy không thay đổi storage key trên server. Đổi display name chỉ ảnh hưởng nhãn hoặc filename header, không làm đổi object location.

## 11. Authorization dựa trên object record, không dựa trên tên

Tên hiển thị và storage key đều không phải cơ chế phân quyền. Một người dùng không được phép tải file chỉ vì họ biết filename, object ID hoặc đoán được storage key.

Mỗi thao tác cần kiểm tra:

- Actor đã được xác thực.
- Object record tồn tại trong tenant/project/workspace phù hợp.
- Actor có quyền đọc, sửa, xóa hoặc chia sẻ object theo action.
- Object ở trạng thái được phép truy cập (ví dụ scan đã hoàn tất).
- Nếu file là versioned, đúng version được yêu cầu và actor có quyền với version đó.
- Nếu dùng signed URL, người tạo URL có quyền và URL giới hạn đúng object/action/expiry.

Không tìm object bằng display name; hai người có thể có file cùng tên. Không dựa vào `owner_id` do client gửi; lấy ownership từ session/identity và domain policy. Không dùng storage key ngẫu nhiên thay kiểm tra quyền.

Đối với multi-tenant storage, query metadata phải bao gồm tenant scope ngay từ đầu. Tránh pattern lấy object theo ID toàn cục rồi chỉ kiểm tra tenant ở tầng UI. Backend cần enforce authorization trước khi trả metadata, nội dung hoặc pre-signed URL.

## 12. Đổi tên file không phải di chuyển file

Khi người dùng đổi display name, ứng dụng nên cập nhật metadata mà không đổi storage key. Điều này giảm rủi ro path manipulation, tránh copy/move file không cần thiết và giữ ổn định reference trong cache, audit hoặc backup.

Ví dụ:

```text
Trước:
  object_id: file-123
  storage_key: objects/7f/7f4a8e2d-...
  display_name: "Draft.pdf"

Sau:
  object_id: file-123
  storage_key: objects/7f/7f4a8e2d-...
  display_name: "Final report.pdf"
```

Storage location giữ nguyên; chỉ metadata hiển thị thay đổi. Nếu nghiệp vụ cần di chuyển object giữa storage class, bucket hoặc region, đó là thao tác storage migration riêng với kiểm tra quyền, trạng thái và tính toàn vẹn; không gắn nó với việc người dùng đổi tên.

Đổi tên nên được audit với actor, object ID, tên cũ/mới theo policy và thời điểm. Tránh log raw filename nếu nó có thể chứa dữ liệu cá nhân; có thể ghi ID và action, hoặc metadata đã được redact.

## 13. Upload pipeline và xử lý lỗi

Một luồng upload an toàn tách biệt nhận file, kiểm tra nội dung và lưu trữ chính thức:

```mermaid
flowchart TD
    A[Nhận multipart hoặc API upload] --> B[Authenticate và authorize upload]
    B --> C[Giới hạn bytes và quota]
    C --> D[Đọc filename thành metadata không tin cậy]
    D --> E[Validate loại và cấu trúc file]
    E --> F[Quét malware / kiểm tra nội dung]
    F --> G{Được chấp nhận?}
    G -->|Không| H[Reject và dọn temporary object]
    G -->|Có| I[Sinh storage key phía server]
    I --> J[Atomic move/write vào private storage]
    J --> K[Lưu object record và mapping]
    K --> L[Trả object ID và display metadata]
```

Một số hệ thống cần ghi metadata trạng thái `PENDING` trước khi scan; khi đó object chưa được phép tải. Chỉ chuyển sang `CLEAN/AVAILABLE` sau khi scan và persistence hoàn tất. Nếu một bước thất bại, cần cleanup tạm thời và tránh để bản ghi trỏ tới object không tồn tại hoặc object không được phép truy cập.

Không dùng original filename làm tên temporary file trong shared temp directory. Tạo temporary name ngẫu nhiên trong thư mục riêng có permission phù hợp; bảo đảm cleanup khi request bị hủy hoặc scan lỗi. Tránh lưu file chưa kiểm tra vào webroot.

## 14. Xử lý tên Unicode, separator và tên bất thường

Filename có thể chứa nhiều dạng Unicode, separator và ký tự hiển thị khó nhận ra. Các hệ điều hành và thư viện không xử lý chúng giống nhau. Cần quy định contract rõ thay vì dựa vào `basename()` của một platform.

Các quyết định nên được ghi trong API contract:

- Chấp nhận một filename segment hay cho phép client gửi path? Thông thường chỉ nhận một segment và từ chối separator.
- Có chuẩn hóa Unicode về NFC cho display name không?
- Có từ chối ký tự control, NUL, bidi override hoặc ký tự format nguy hiểm không?
- Có giới hạn byte UTF-8 và grapheme/character count không?
- Có xử lý tên rỗng, `.`/`..`, dấu chấm/space cuối và reserved device names không?
- Có phân biệt hoa thường trong uniqueness của display name không?
- Khi tên bị từ chối, trả mã lỗi công khai nào mà không phản chiếu chuỗi gây lỗi?

Không coi normalization là một bước tạo storage key. Hai display name có thể giống nhau sau normalization; điều đó chỉ liên quan đến hiển thị/tìm kiếm/uniqueness theo policy, không nên làm hai object cùng ghi vào một storage path.

Nếu sản phẩm hỗ trợ tên chứa dấu `/` hoặc `\` như nội dung hiển thị, phải lưu như metadata text và tuyệt đối không dùng làm path. Tuy nhiên, với upload filename, từ chối separator thường đơn giản và an toàn hơn vì filename protocol không cần truyền path.

## 15. Migration khi hệ thống cũ dùng filename làm storage key

Nếu hệ thống hiện tại lưu file theo original filename, tách key cần có kế hoạch migration có kiểm soát:

1. Liệt kê metadata và storage path hiện tại bằng công cụ migration có quyền phù hợp; không để client kích hoạt migration.
2. Xác định collision, path traversal, symlink, case-folding và Unicode ambiguity trước khi di chuyển.
3. Sinh storage key mới từ server-side ID generator cho từng object.
4. Copy/move file vào private storage mới bằng thao tác không ghi đè; xác minh hash/size sau khi copy.
5. Ghi mapping object ID → storage key mới trong transaction hoặc quy trình có trạng thái rõ.
6. Chuyển read path sang lookup metadata và key nội bộ.
7. Giữ compatibility layer tạm thời chỉ khi cần, với authorization và path mapping cố định; không tiếp tục nhận path từ request.
8. Xác minh backup/restore, lifecycle, scan status và audit records.
9. Xóa bản cũ sau khi xác minh, theo retention và rollback policy.
10. Xóa code path dùng filename làm storage key sau khi migration hoàn tất.

Không đổi status bản ghi sang migrated trước khi file mới đã được ghi và xác minh. Nếu copy thành công nhưng database transaction thất bại, cần cleanup object orphan hoặc retry idempotently. Nếu database mapping được commit nhưng object write thất bại, record phải ở trạng thái chưa sẵn sàng và không được tải. Thiết kế migration cần có trạng thái để xử lý lỗi giữa chừng.

## 16. Logging và audit

Log nên tham chiếu object bằng ID nội bộ và ghi action/result, không dùng filename làm correlation key. Original filename có thể chứa email, tên khách hàng, mã hồ sơ hoặc thông tin nhạy cảm; chỉ lưu/log khi cần và có chính sách retention.

Ví dụ structured audit event:

```json
{
  "event": "file.uploaded",
  "objectId": "01JQ8N4M5T3Z6X7K9P2R1A0BCD",
  "actorId": "user-82",
  "tenantId": "tenant-42",
  "storageOperation": "create",
  "scanStatus": "CLEAN",
  "result": "success"
}
```

Nếu cần ghi display name để support, giới hạn độ dài và loại control characters; không ghi storage path vật lý, signed URL, credential hoặc file content. Log viewer phải encode tên khi hiển thị trên HTML dashboard. Structured JSON logging không thay output encoding cho dashboard.

Không dùng tên file để xây log message bằng nối chuỗi; newline hoặc control characters có thể giả mạo entry. Ưu tiên field riêng, formatter chuẩn và redaction.

## 17. Kiểm thử và xác minh

Test phải chứng minh storage location độc lập với tên client, mapping đúng, authorization đúng và display name an toàn ở từng sink.

### Storage key và collision

- Upload hai file cùng original filename; cả hai có storage key khác nhau và không ghi đè.
- Upload filename chứa separator, traversal marker, absolute path pattern, NUL/control; request bị từ chối hoặc được xử lý như metadata theo contract, không ảnh hưởng path.
- Upload tên có Unicode normalization khác nhau, case khác nhau, dấu chấm/space cuối và reserved name; storage key vẫn độc lập.
- Đổi display name nhiều lần; storage key và object ID không thay đổi.
- Tạo storage key mới; xác nhận chỉ server-side generator có quyền tạo và key không chứa input.
- Database uniqueness constraint ngăn key collision.

### Path và storage adapter

- Key không hợp lệ bị từ chối tại storage adapter.
- Path resolve luôn nằm trong storage root cố định.
- Symlink/reparse point không thể đưa thao tác ra ngoài storage root.
- Temporary file không dùng filename client và có cleanup khi lỗi.
- Object storage bucket private; IAM/prefix policy giới hạn đúng phạm vi.
- Không endpoint nào nhận storage path/key tùy ý từ client.

### Authorization và download

- Người dùng tenant A không tải được object của tenant B bằng cách thay object ID.
- Biết display name hoặc storage key không cấp quyền đọc.
- Signed URL có expiry, method và object scope phù hợp; không bị log.
- File chưa scan hoặc bị reject không được tải.
- Download response dùng Content-Type được phát hiện và Content-Disposition được serialize an toàn.

### Display name và response

- Tên chứa HTML marker hiển thị như text, không tạo DOM node.
- Tên có quote, CR/LF, Unicode và ký tự điều khiển không thể phá HTML, JSON hoặc header.
- Content-Disposition được tạo bằng thư viện; không có CR/LF trong header.
- Tên hiển thị dài bị giới hạn; fallback cho tên rỗng hoạt động.
- API JSON dùng serializer; UI dùng text API/template auto-escaping.
- Log và dashboard không bị log injection hoặc XSS.

### Migration và lifecycle

- Migration xác minh hash/size và không ghi đè object khác.
- Lỗi giữa copy và DB update có thể retry hoặc cleanup an toàn.
- Restore backup giữ đúng mapping object ID/storage key.
- Delete và retention xóa đúng object, không dựa vào display name.

## 18. Lỗi thiết kế thường gặp

- Dùng original filename làm tên file trên disk hoặc object key.
- Nối filename vào storage root rồi chỉ xóa chuỗi `../`.
- Dùng `basename()` như lớp bảo vệ duy nhất trên mọi hệ điều hành.
- Dùng extension hoặc MIME type client gửi để quyết định cách serve file.
- Cho client truyền storage key hoặc path vào endpoint download.
- Coi UUID khó đoán là authorization.
- Dùng display name làm khóa duy nhất; hai người dùng có thể có tên giống nhau.
- Lưu HTML-encoded filename rồi tái sử dụng trong JSON/header.
- Nối filename vào Content-Disposition mà không dùng thư viện header.
- Ghi original filename hoặc signed URL vào log không giới hạn.
- Đổi display name làm di chuyển/đổi storage location.
- Cho file chưa scan được truy cập công khai.
- Không kiểm tra tenant scope trước khi tra object.
- Chỉ kiểm tra path prefix bằng chuỗi mà không xét path separator, symlink và TOCTOU.
- Migration đổi database mapping trước khi object mới được xác minh.

## 19. Checklist thiết kế

- [ ] `storage_key` được sinh phía server, opaque, unique và không chứa filename do client gửi.
- [ ] `object_id` là định danh domain; mọi read/write/delete đều kiểm tra authorization và tenant scope.
- [ ] `display_name` và `original_filename` chỉ là metadata, không bao giờ dùng làm storage path/key.
- [ ] Original filename chỉ được lưu nếu có nhu cầu, có giới hạn và chính sách retention.
- [ ] Display name được giới hạn, chuẩn hóa theo policy và encode tại HTML/JSON/log/header sink tương ứng.
- [ ] Upload contract xác định cách xử lý separator, Unicode, control characters, reserved names và length.
- [ ] Content type được phát hiện/kiểm tra; extension và MIME do client gửi không được tin mặc định.
- [ ] File được scan/validate và chỉ phục vụ khi trạng thái cho phép.
- [ ] Filesystem path được tạo từ root cố định và key nội bộ; có containment, permission, symlink và TOCTOU controls.
- [ ] Object storage bucket private, IAM/prefix policy tối thiểu; signed URL có scope và expiry.
- [ ] Content-Disposition được tạo bằng thư viện hỗ trợ filename/filename*; không nối header thủ công.
- [ ] Không dùng display name làm identifier, authorization token hoặc cache key duy nhất.
- [ ] Đổi display name không làm đổi storage key.
- [ ] Logs dùng object ID và structured fields; redact dữ liệu nhạy cảm, xử lý control characters.
- [ ] Có test collision, traversal, Unicode, cross-tenant access, header injection, XSS và migration.
- [ ] Migration xác minh hash/size, có trạng thái retry/cleanup và không để record trỏ tới object chưa sẵn sàng.

Tách storage key nội bộ khỏi tên hiển thị giúp ứng dụng kiểm soát vị trí lưu trữ độc lập với dữ liệu do client cung cấp. Server sinh key opaque và giữ mapping trong metadata; client chỉ tham chiếu object ID, còn quyền truy cập được kiểm tra theo actor/tenant. Display name và original filename được xử lý như dữ liệu không tin cậy tại từng sink: HTML, JSON, log hoặc Content-Disposition. Khi đổi tên, chỉ cập nhật metadata; storage location giữ nguyên.
