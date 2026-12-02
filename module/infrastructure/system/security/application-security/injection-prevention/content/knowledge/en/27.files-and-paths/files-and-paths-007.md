# Command từ filename: ngăn tên tệp trở thành lệnh, tùy chọn hoặc đường dẫn ngoài quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **filename** (tên tệp) là dữ liệu không tin cậy khi lấy từ upload, archive, database, API, webhook hoặc người dùng khác, ngay cả khi có đuôi `.jpg` hay `.pdf`.
2. Phân biệt ba nhóm lỗi dễ bị gộp chung: **shell command injection**, **command argument/option injection** và **path traversal/file access**.
3. Phân tích đường đi từ tên tệp đến `sh -c`, `cmd /c`, `exec`, `subprocess`, `ProcessBuilder` và parser tùy chọn của chương trình ngoài.
4. Biết vì sao `shell: false` và **argv array** giúp loại bỏ một lớp shell interpretation nhưng **không tự bảo vệ** khỏi cờ/tùy chọn CLI, URI/protocol đặc biệt, tệp sai quyền hoặc resource exhaustion.
5. Thiết kế storage bằng **opaque file ID do server cấp**, tách tên hiển thị khỏi đường dẫn thật; kiểm quyền user/tenant trước khi mở tệp.
6. Sử dụng file APIs/library thay vì external commands khi có thể; nếu buộc chạy chương trình ngoài, dùng executable đã duyệt, arguments cố định, `--` khi được hỗ trợ, timeout và quyền OS tối thiểu.
7. Hiểu cách Unicode, separators, Windows/POSIX khác nhau, symlink, race condition (TOCTOU), archive extraction và filename từ dữ liệu đã lưu tác động tới tính an toàn.
8. Viết unit/integration tests chứng minh dữ liệu không đi vào shell syntax hoặc biến thành option, không thoát storage root và không vượt resource authorization.

Bài thuộc chương **File và path** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; nội dung bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm của bài là **Command từ filename**: khi một trường vốn chỉ nên nhận dạng tệp vô tình được dùng để xây lệnh, đối số, tùy chọn hoặc đường dẫn có quyền truy cập vượt quá người gửi.

## 1. Filename là dữ liệu, không phải lệnh

Một chức năng có thể cần chạy công cụ để nhận diện định dạng, chuyển ảnh hoặc xuất bản tài liệu:

~~~text
Người dùng tải tệp lên
   -> API nhận tên file và bytes
   -> backend lưu object
   -> worker nhận task chuyển đổi
   -> worker gọi chương trình ngoài
   -> trả kết quả cho người dùng
~~~

Trong thiết kế đúng, tên như `report-final.pdf` chỉ là **metadata** hoặc một phần cấu trúc lưu trữ được server kiểm soát. Nó không được quyền quyết định **lệnh nào được chạy, có thêm flags nào, đọc tệp nào khác hay ghi kết quả ở đâu**.

Điểm mất ranh giới:

~~~javascript
// SAI: tên file từ request được nội suy vào command string.
exec("file " + uploadedFile.originalname, callback);
~~~

`exec` trong ví dụ này là API Node.js sử dụng shell để thực thi command string. Nếu `originalname` chứa ký tự mang nghĩa đặc biệt đối với shell, dữ liệu có thể trở thành một phần ngữ pháp lệnh. Một tên file hợp lệ ở hệ điều hành cũng có thể chứa dấu cách, quotes hoặc dấu chấm phẩy — vì thế không thể coi chuỗi tên tệp là command fragment.

**Nguyên tắc:** quyền chọn tệp không đồng nghĩa với quyền chọn cú pháp lệnh.

## 2. Sơ đồ các ranh giới tin cậy

~~~mermaid
flowchart TD
    A["Upload/archive/API/database/webhook"] --> B["Tên hiển thị và bytes chưa tin cậy"]
    B --> C["Xác thực người gọi + schema"]
    C --> D["Cấp opaque file ID; lưu ở storage riêng"]
    D --> E["Kiểm quyền trên file ID và tenant"]
    E --> F["Resolve storage object do server sở hữu"]
    F --> G{"Có cần chương trình ngoài?"}
    G -->|Không| H["File/library API"]
    G -->|Có| I["Executable cố định + argv có cấu trúc"]
    I --> J["CLI option parser / nested interpreters"]
    H --> K["Output kiểm quyền + giới hạn dung lượng"]
    J --> K
~~~

Các ranh giới quan trọng:

| Ranh giới | Ai được kiểm soát? | Nếu bị vượt có thể xảy ra |
|---|---|---|
| Upload name → metadata | Client chọn tên ban đầu | Metadata bị hiểu như path/command |
| Metadata → storage path | Server phải chọn object location | Path traversal, overwrite |
| Path → shell string | **Không cho client điều khiển cú pháp** | Shell command injection |
| Path → CLI argv | Tên chương trình và flags do code quyết định | Argument/option injection |
| CLI argv → nested parser | Công cụ có thể hiểu URI, response file, plugin | Vượt phạm vi chỉ đọc một local file |
| Storage lookup → file bytes | Kiểm resource ID/tenant/quyền OS | Đọc tệp của user khác hoặc file nội bộ |
| Tool output → response | Chỉ công bố dữ liệu được phép | Lộ stdout/stderr/path/secret |

Không có một hàm “sanitize filename” chung bảo vệ đồng thời mọi ranh giới trên. Cần áp dụng **policy theo nơi dữ liệu thực sự được sử dụng**.

## 3. Ba nhóm rủi ro: shell, argv và path

| Nhóm | Đường dữ liệu | Dấu hiệu | Phòng vệ trọng tâm |
|---|---|---|---|
| **Shell command injection** | Filename bị nối vào `sh -c`, `exec`, `bash -c`, `cmd /c`, PowerShell expression | Chuỗi được shell diễn giải như grammar | Không tạo command string từ input; dùng API không qua shell |
| **Argument/option injection** | Filename là một `argv` element nhưng CLI hiểu nó như flag/option | Filename bắt đầu bằng `-` hoặc CLI hỗ trợ cú pháp đặc biệt | Cố định flags; `--` nơi hỗ trợ; đường dẫn tuyệt đối; hạn chế semantics của CLI |
| **Path traversal/unauthorized file** | Filename được dùng làm path để mở/copy/xóa | Relative path, `..`, symlink, UNC, root khác | Opaque ID, resolved resource thuộc root và tenant, sandbox |

Ba lỗi có thể xuất hiện cùng nhau. Ví dụ:

~~~text
req.file.originalname
  -> path.join(storageRoot, originalname)    [path boundary]
  -> "convert " + path + " out.png"          [shell boundary]
  -> Image tool phân tích các arguments       [CLI boundary]
~~~

Sửa **chỉ** đường shell mà vẫn cho user chọn path ra ngoài root thì chưa giải quyết unauthorized file access. Ngược lại, kiểm path đúng nhưng vẫn ghép nó vào shell string có thể mở shell injection nếu các ký tự có ý nghĩa cú pháp.

## 4. Shell là bộ thông dịch cú pháp, không phải API mở tệp

Một command string do ứng dụng nối:

~~~javascript
// SAI: minh họa ranh giới nguy hiểm, không dùng ở production.
const command = "file " + rawFilename;
exec(command, callback);
~~~

Khi `rawFilename` chứa dấu cách, quote, `;`, `&`, `|`, substitution syntax hoặc newline, shell có thể diễn giải chuỗi theo quy tắc của nó. Không phải chuỗi chứa ký tự lạ nào cũng thực thi thêm lệnh; hành vi còn phụ thuộc shell, platform và cách escape/quote. Nhưng chính việc **cho dữ liệu tham gia grammar** đã sai thiết kế.

### Minh họa vô hại

~~~text
Tên tệp có thể nhìn thấy:
  "report; echo DEMO.txt"

Ý định ứng dụng:
  đọc một file có tên như vậy

Nguy cơ nếu ghép với shell:
  dấu ";" được xem như dấu phân tách lệnh
~~~

Ví dụ chỉ minh họa cú pháp. Không cần chạy lệnh lên máy thật để chứng minh nguy cơ; unit test có thể xác nhận **không có lời gọi shell**, và integration test chạy với fixture trong sandbox.

### Tại sao thêm quotes không phải giải pháp tổng quát?

~~~javascript
// VẪN KHÔNG NÊN cho filename chưa tin cậy.
exec('file "' + rawFilename + '"', callback);
~~~

Vì tên file có thể chứa ký tự quote, escape, shell expansion hoặc có behavior khác giữa POSIX sh, Bash, CMD và PowerShell. Một hàm escape chỉ đúng cho một shell và một vị trí ngữ pháp cũng không tự bảo vệ **CLI option parser** và quyền đọc path. Nếu không cần shell features, **đừng gọi shell**.

## 5. Shell injection không đồng nghĩa với argument injection

Khi gọi chương trình trực tiếp bằng `argv`, một phần tử dữ liệu **thường không bị chia thành nhiều shell commands**:

~~~javascript
// Cấu trúc argv: arguments là một mảng phần tử riêng.
execFile("/usr/bin/file", ["--brief", "--", filePath], options);
~~~

Tuy nhiên, nếu trực tiếp dùng raw filename làm argument:

~~~javascript
execFile("/usr/bin/example-tool", [rawFilename], options);
~~~

CLI có thể hiểu một string bắt đầu bằng `-` là **option**, không phải filename. Một công cụ khác có thể nhận `@response-file`, `-I`, `--config`, file-list syntax hoặc resource URI theo quy tắc riêng.

**Tách argv giúp tránh shell parsing; nó không tự định nghĩa semantics của CLI.**

### Ví dụ option-like filename

~~~text
--help
-v
--output=/tmp/report
@manifest.txt
~~~

Những chuỗi trên không phải tên file độc hại trong mọi trường hợp; vấn đề là chúng có thể **được công cụ hiểu như cú pháp**, tùy option parser và vị trí argument. Không nên xây quy tắc “mọi filename bắt đầu bằng dấu trừ đều nguy hiểm” rồi kết luận đã giải quyết hết. Tốt hơn là không cho attacker chỉ định đối số tùy ý, dùng đường dẫn thật do server tạo và `--` nếu CLI hỗ trợ.

## 6. Dấu phân cách `--`: có ích nhưng không phải phép màu

Nhiều lệnh POSIX/GNU chấp nhận `--` để báo **kết thúc danh sách tùy chọn**:

~~~text
tool [flags...] -- /absolute/storage/path
~~~

Khi được công cụ hỗ trợ, tên file đứng sau `--` sẽ không còn được parser flags chính diễn giải như option.

Nhưng:

- Không phải **mọi chương trình** đều hỗ trợ `--`.
- Một CLI có thể có **subcommands hoặc nested parsers** tiếp tục diễn giải input.
- Một argument có thể mang **URI/protocol syntax** bất kể có dấu `--`.
- `--` không ngăn **path traversal**, symlinks, resource IDOR hoặc đọc tệp sai quyền.
- `--` không ngăn **tool parser** hiểu nội dung file như script/config.
- Nếu có một wrapper `sh -c`, dấu `--` của child CLI không bảo vệ khỏi shell parsing xảy ra **trước** đó.

Vì thế cần xác minh **tài liệu/version** của chương trình thực tế: option terminator hỗ trợ ở vị trí nào, và file argument có semantics gì.

## 7. Filename đến từ đâu trong hệ thống?

| Nguồn | Tại sao chưa đáng tin? | Rủi ro thứ cấp |
|---|---|---|
| Multipart upload `filename` | Client tự đặt, có thể bị sửa bằng HTTP client | Path, shell, log injection |
| Web form đổi tên | Người dùng nhập trực tiếp | CLI flags, encoding, overwrite |
| Object storage metadata | Giá trị nguồn ban đầu có thể do user cung cấp | Second-order khi worker xử lý |
| File trong ZIP/TAR | Archive entry name có thể gồm path/option-like tokens | Zip Slip, extract rồi command |
| Database document title | User lưu từ trước | Export/download job dùng tên làm command |
| Webhook `attachment.name` | Hệ thống ngoài gửi, không phải server-owned | Worker tự động xử lý |
| Git/repository filenames | Người khác có thể commit/đổi tên | Build/test pipeline shell injection |
| CSV/JSON import | Tên file biểu diễn như một field | Batch jobs ghép vào CLI |
| Log/event record | Dữ liệu từng được ghi từ request | Log parser/tool invocation |
| AI-generated suggested filename | Văn bản sinh ra không được cấp quyền thực thi | Tool-use/agent command boundary |

**Mức tin cậy của filename không tăng chỉ vì nó đã đi qua database hoặc một dịch vụ nội bộ.** Quyền và ngữ nghĩa chỉ rõ khi nơi tiêu thụ kiểm tra nó.

## 8. Tách ba khái niệm: display name, file ID và storage path

Một thiết kế an toàn nên phân biệt:

~~~json
{
  "fileId": "file_3f8a20",
  "displayName": "Báo cáo quý 4; bản cuối.pdf",
  "storageKey": "tenant-42/objects/3f8a20.bin"
}
~~~

Trong đó:

- `fileId`: định danh mờ (*opaque identifier*) được ứng dụng cấp; không chứa đường dẫn và không tự chứng minh quyền.
- `displayName`: giá trị để **hiển thị** cho người dùng, có thể mang dấu cách, dấu, Unicode hoặc ký tự không phù hợp với shell.
- `storageKey`: khóa lưu trữ do backend quản lý; không lấy nguyên `displayName` làm path.

Frontend hiển thị `displayName` bằng `textContent` hoặc template escaping phù hợp, **không** dùng nó để dựng shell command. Service xử lý file sử dụng **authorized storageKey** hoặc một file descriptor được cấp từ storage service.

### Các lợi ích

1. Không cần “làm cho mọi tên hiển thị trở thành shell-safe filename”.
2. Ngăn trùng tên gây overwrite giữa users/tenants.
3. Dễ tách quyền `view`, `download`, `process`, `delete`.
4. Bảo toàn tên gốc để hiển thị mà không nhầm nó với đường dẫn thật.
5. Có thể đổi storage backend mà không thay API public.

## 9. Không lấy nguyên upload filename làm đường dẫn lưu

Một mẫu không nên dùng:

~~~javascript
// SAI: originalname có thể chứa separators/traversal/collision.
const target = path.join(uploadRoot, req.file.originalname);
await fs.promises.writeFile(target, req.file.buffer);
~~~

Ngay cả khi ứng dụng chỉ kiểm `.jpg` hoặc `.pdf`, phần trước extension vẫn có thể ảnh hưởng path. Một số upload middlewares có chính sách xử lý đường dẫn riêng; không nên giả định chúng đã chuẩn hóa hoàn hảo cho mọi client/platform.

Thiết kế nên là:

~~~text
Client: originalname + file bytes
Backend:
  -> kiểm user/session và quota
  -> cấp random file ID
  -> chọn storage path từ server-side ID
  -> ghi file vào directory/volume kiểm soát
  -> kiểm nội dung và chính sách loại file
  -> lưu displayName như metadata
  -> worker xử lý bằng storage path đã cấp quyền
~~~

**Đuôi file không chứng minh nội dung.** File tên `image.png` có thể chứa bytes khác PNG. Nếu công cụ xử lý nội dung nhạy cảm với format/polyglot, cần nhận diện MIME/file signature bằng library và giới hạn decoder riêng.

## 10. Chuỗi “sanitize filename” không giải quyết mọi ngữ cảnh

Một số code chỉ làm:

~~~javascript
// Chưa đủ; không dùng thay cho kiểm path/command.
const safeName = rawName.replace(/[\\/]/g, "_");
~~~

Nó có thể giảm một vài path separators nhưng không chứng minh:

- File thuộc đúng tenant/resource.
- Không có symlink hoặc race condition.
- Không bị collision/overwrite.
- Không có Unicode normalization issues.
- Không có Windows reserved names/device paths.
- Không có shell syntax nếu tiếp tục nối vào command string.
- Không có option-like names hoặc CLI URI schemes.
- Nội dung tệp được xử lý an toàn.

Nếu business cần một **download filename** dễ đọc, dùng policy cho display/download name và serializer của `Content-Disposition`. Nếu business cần **storage object**, dùng ID do server cấp. Nếu business cần **lệnh**, không lấy tên hiển thị làm source lệnh.

## 11. Ưu tiên thư viện/file API thay vì chương trình ngoài

Nếu mục tiêu chỉ là tính SHA-256, đọc kích thước tệp, đổi tên, kiểm định dạng ảnh hoặc lưu object, thường có một API/library trực tiếp phù hợp hơn `sh -c` hoặc CLI.

Ví dụ Node.js tính digest bằng API thay vì chạy `sha256sum` qua shell:

~~~javascript
import { createReadStream } from "node:fs";
import { createHash } from "node:crypto";

async function sha256File(authorizedPath) {
  // authorizedPath phải đến từ storage mapping đã kiểm quyền.
  const hash = createHash("sha256");

  for await (const chunk of createReadStream(authorizedPath)) {
    hash.update(chunk);
  }

  return hash.digest("hex");
}
~~~

Điểm tốt: không có shell, không có CLI parser, không có flags bắt nguồn từ tên tệp. Tuy nhiên **quyền truy cập path, symlink và thời điểm mở file** vẫn quan trọng. Đoạn mã không tự chứng minh `authorizedPath` thuộc storage root hoặc người dùng có quyền.

Nếu chức năng chỉ cần đọc metadata, sử dụng `fs.stat`, `fs.open` hoặc library đáng tin sẽ giảm bề mặt. Đừng chọn CLI chỉ vì nó quen thuộc.

## 12. Node.js: API nào đi qua shell?

Một số APIs có hành vi khác nhau:

| API Node.js | Cách dùng | Tác động bảo mật |
|---|---|---|
| `child_process.exec(command)` | Chạy command string bằng shell | Không nối filename chưa tin cậy |
| `execFile(file, args)` | Chạy executable trực tiếp theo argv theo mặc định | Thích hợp hơn, vẫn phải kiểm CLI arguments |
| `spawn(file, args, {shell:false})` | Tạo process trực tiếp, streams I/O | Kiểm executable, flags, path và resource caps |
| `spawn(file, args, {shell:true})` | Chạy qua shell | Mở lại shell interpretation |
| `execFile(..., {shell:true})` | Chạy qua shell theo option | Không dùng cho untrusted filenames |
| `fork(modulePath)` | Khởi tạo Node child/module | Không dùng modulePath tùy ý từ user |

### Mẫu không an toàn

~~~javascript
import { exec } from "node:child_process";

function inspectUploadUnsafe(rawFilename, callback) {
  exec("file " + rawFilename, callback);
}
~~~

### Tách executable và arguments

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

async function inspectStoredFile(storagePath) {
  // storagePath đã được resolve từ authorized storage object.
  const { stdout } = await execFileAsync(
    "/usr/bin/file",
    ["--brief", "--mime-type", "--", storagePath],
    {
      shell: false,
      timeout: 3000,
      maxBuffer: 64 * 1024,
      windowsHide: true
    }
  );
  return stdout.trim();
}
~~~

Ví dụ giả định hệ thống Linux có công cụ `file` hỗ trợ options tương ứng; phải xác nhận đường dẫn binary và `--` của công cụ/version thực tế. Đối với Windows hoặc image container khác, không sao chép nguyên đường dẫn `/usr/bin/file`. Độ tin cậy của **bytes file được đọc** và loại nội dung vẫn cần kiểm riêng.

`execFile` mặc định không dùng shell, còn `timeout`/`maxBuffer` hạn chế một số tài nguyên. Nhưng **`maxBuffer` không giới hạn bộ nhớ nội bộ của child process**; nếu công cụ xử lý file độc hại gây tiêu thụ CPU/RAM, cần process isolation và OS-level budgets.

## 13. Node.js: tạo server-owned filename ở thời điểm upload

Ví dụ một storage service ghi bytes vào thư mục do server sở hữu:

~~~javascript
import { randomUUID } from "node:crypto";
import { open } from "node:fs/promises";
import path from "node:path";

const STORAGE_ROOT = "/srv/app/uploads-private";
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

async function storeUploadedBytes(fileBytes, originalName) {
  if (!Buffer.isBuffer(fileBytes) ||
      fileBytes.length === 0 ||
      fileBytes.length > MAX_UPLOAD_BYTES) {
    throw new TypeError("Invalid upload bytes");
  }

  if (typeof originalName !== "string" ||
      originalName.length === 0 ||
      originalName.length > 255) {
    throw new TypeError("Invalid display name");
  }

  // ID do server cấp; originalName tuyệt đối không làm storage path.
  const fileId = randomUUID();
  const storagePath = path.join(STORAGE_ROOT, fileId + ".bin");

  // Exclusive create, owner-only permissions theo Unix platform.
  const handle = await open(storagePath, "wx", 0o600);
  try {
    await handle.writeFile(fileBytes);
  } finally {
    await handle.close();
  }

  // Bước tiếp theo phải ghi metadata vào DB kèm owner/tenant
  // và xử lý cleanup nếu transaction không hoàn tất.
  return {
    fileId,
    displayName: originalName,
    storagePath
  };
}
~~~

**Đây là ví dụ hẹp về filename-to-path boundary**, không phải upload service hoàn chỉnh:

- `STORAGE_ROOT` phải tồn tại, nằm ngoài web root, và có quyền filesystem chỉ cho service/worker cần thiết.
- Không giữ toàn bộ file lớn trong RAM như buffer nếu ứng dụng hỗ trợ streaming uploads.
- Cần authentication, per-tenant quota, rate limits, content scanning, file type validation và audit.
- `wx` giảm nguy cơ ghi đè file đã tồn tại; storage directory không được cho attacker tạo symlink/file tùy ý.
- `fileId` chỉ là định danh; trong bản ghi DB phải gắn owner/tenant/visibility, và **tất cả API đọc/xử lý** phải kiểm quyền.
- Không trả `storagePath` nội bộ cho client; return ở ví dụ thể hiện phần dùng bên trong service.

### Vì sao chỉ dùng phần mở rộng từ originalname chưa đủ?

Nếu lấy `extname(originalName)` để quyết định decoder hoặc command, một file có tên hợp lệ nhưng chứa bytes sai định dạng vẫn có thể kích hoạt lỗi trong native decoder. Kiểm **nội dung thực** và giới hạn parser, không dùng extension như chứng chỉ an toàn.

## 14. Node.js: luồng từ file ID tới chương trình ngoài

Ví dụ service lấy đường dẫn file từ một repository đã kiểm quyền:

~~~javascript
async function inspectAuthorizedUpload(principal, rawFileId, repo) {
  if (
    typeof rawFileId !== "string" ||
    !/^[0-9a-f-]{36}$/i.test(rawFileId)
  ) {
    throw new TypeError("Invalid file ID");
  }

  const fileRecord = await repo.getVisibleFile({
    principal,
    fileId: rawFileId
  });
  if (!fileRecord) {
    throw new Error("File not found or not authorized");
  }

  // Repo/server storage layer tạo absolute storagePath.
  // KHÔNG dùng displayName để suy storagePath.
  return inspectStoredFile(fileRecord.storagePath);
}
~~~

`repo.getVisibleFile` là interface **giả định**: phải thực sự ràng buộc tenant, owner và scope ở query/authorization. Pattern UUID trên chỉ là **format validation**, không chứng minh người gọi có quyền. Nếu dùng UUID trong ví dụ, có thể thay bằng parser UUID cụ thể của dự án để chặn các biến thể không muốn nhận.

Một thiết kế còn tốt hơn là để storage service trả **file descriptor/handle** đã được mở với chính sách truy cập phù hợp, nếu công cụ xử lý hỗ trợ nhận fd/stdin, thay vì trả một path có thể bị đổi trước lúc child mở.

## 15. Python: subprocess với argv, không ghép shell

Không an toàn:

~~~python
import subprocess

def inspect_unsafe(raw_filename: str):
    # SAI: raw filename trở thành shell syntax.
    return subprocess.run(
        "file " + raw_filename,
        shell=True,
        capture_output=True,
        text=True,
    )
~~~

Mẫu an toàn hơn khi đường dẫn **đã được cấp quyền**:

~~~python
import subprocess
from pathlib import Path


def inspect_authorized_file(authorized_path: Path) -> str:
    if not isinstance(authorized_path, Path):
        raise TypeError("Expected server-resolved Path")

    completed = subprocess.run(
        [
            "/usr/bin/file",
            "--brief",
            "--mime-type",
            "--",
            str(authorized_path),
        ],
        shell=False,
        capture_output=True,
        text=True,
        timeout=3,
        check=True,
    )
    return completed.stdout.strip()
~~~

Với Python, **list argv + `shell=False`** giúp tránh shell parsing. Cần đảm bảo `authorized_path` đến từ resource mapping đáng tin; chỉ yêu cầu type `Path` không phải bảo mật vì user code vẫn có thể khởi tạo `Path(rawInput)`.

`subprocess.run(timeout=...)` có deadline cho quá trình giao tiếp với child sau khi process được tạo; khởi tạo process và OS-level killing có các đặc tính riêng. `capture_output=True` có thể tích lũy output vào bộ nhớ; nếu output không được kiểm soát, dùng streaming/bounded output hoặc chạy trong sandbox. Tránh tùy tiện ghép `stderr` vào response lỗi.

### Python: dùng API chuẩn nếu chỉ cần tính hash

~~~python
import hashlib


def sha256_authorized_file(authorized_path: Path) -> str:
    digest = hashlib.sha256()

    with authorized_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(64 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()
~~~

Đoạn này không tạo process nào, nhưng **path authorization và symlink controls** vẫn cần thực hiện trước/sát lúc mở file.

## 16. Java: ProcessBuilder và cấu trúc arguments

Java `ProcessBuilder` nhận danh sách command arguments. Ví dụ tối giản:

~~~java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public final class FileInspector {
    public static boolean inspect(Path authorizedStoragePath)
            throws Exception {
        if (authorizedStoragePath == null) {
            throw new IllegalArgumentException("Missing path");
        }

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/file",
            "--brief",
            "--mime-type",
            "--",
            authorizedStoragePath.toString()
        );

        // Ví dụ chỉ quan tâm exit code, không đọc nội dung stdout.
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();
        if (!process.waitFor(3, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Inspection deadline exceeded");
        }
        return process.exitValue() == 0;
    }
}
~~~

Ví dụ này dành cho **Java 17 trên môi trường có `/usr/bin/file`**. `ProcessBuilder` không phải shell theo mặc định, nhưng nếu child executable là `sh`, `bash`, `cmd.exe` hoặc PowerShell thì chính child đó lại là command interpreter.

Quy tắc cần nhớ:

- **Executable path** và flags là hằng số do server quyết định.
- Path phải đến từ authorized storage record.
- `--` chỉ có ý nghĩa nếu child tool hỗ trợ.
- `redirectOutput(DISCARD)` và `redirectError(DISCARD)` được dùng để tránh deadlock vì output pipes trong ví dụ không cần nội dung; khi cần stdout, phải đọc và giới hạn stream.
- Timeout và `destroyForcibly()` giới hạn lifetime của child chính, **không chắc tự giết toàn bộ process tree** nếu tool spawn descendants. Với tác vụ rủi ro cao cần process-group/job/container isolation.
- Không trả child stderr chứa đường dẫn hoặc nội dung nhạy cảm cho người gọi.

## 17. Go: os/exec.CommandContext với filename là một argv element

Trong Go, `exec.CommandContext` chạy executable với arguments được tách sẵn:

~~~go
package fileinspect

import (
    "context"
    "io"
    "os/exec"
    "time"
)

func InspectAuthorizedFile(parent context.Context, storagePath string) error {
    // storagePath phải do storage/authorization layer cung cấp.
    ctx, cancel := context.WithTimeout(parent, 3*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/file",
        "--brief",
        "--mime-type",
        "--",
        storagePath,
    )

    // Ví dụ chỉ kiểm exit status, không gom stdout/stderr.
    cmd.Stdout = io.Discard
    cmd.Stderr = io.Discard
    return cmd.Run()
}
~~~

Ví dụ hướng dẫn về argument boundary. **Trong production**, nếu cần output, dùng sink giới hạn, redact hoặc cơ chế bounded reader; không chuyển raw stderr/filename do user điều khiển vào logs dùng chung. `CommandContext` chủ yếu hủy child chính khi context kết thúc; cần xử lý descendants/process groups riêng trong một số use cases.

Không dùng:

~~~go
// SAI: filename được nối vào shell command string.
exec.Command("sh", "-c", "file "+rawFilename)
~~~

Ở đây `exec.Command` không tự gọi shell, nhưng ta **đã cố ý gọi `sh -c`**; shell vẫn được giao quyền diễn giải dữ liệu.

## 18. Windows: CreateProcess, cmd.exe và PowerShell khác POSIX shell

Trên Windows, cần phân biệt:

1. **Process creation API**: nhiều chương trình dùng command line string theo quy tắc tách arguments riêng; thư viện runtime thực hiện quoting.
2. **`cmd.exe /c`**: một command interpreter có metacharacters như `&`, `|`, `%` và các quy tắc expansion/escaping riêng.
3. **PowerShell `-Command`**: một ngôn ngữ lệnh khác, không thể dùng quy tắc escape của Bash/CMD để bảo vệ.
4. **Batch files `.bat/.cmd`**: có thể bị đưa qua command interpreter hoặc có những trường hợp quoting đặc biệt tùy runtime/tool.
5. **Ứng dụng đích**: có thể tự parse raw command line khác với các quy tắc chuẩn C runtime.

Vì vậy **argv APIs là phương án ưu tiên**, nhưng không được suy luận rằng mọi executable trên Windows đều áp dụng cùng cách nhận arguments an toàn. Với phần mềm chạy đa nền tảng, kiểm thử trên OS và phiên bản child tool thật.

### Lỗi kiểu “dùng list nhưng vẫn mở shell”

~~~python
# VẪN có shell interpretation vì executable là cmd.exe.
subprocess.run(
    ["cmd.exe", "/c", "tool " + raw_filename],
    shell=False
)
~~~

Đừng biến `shell=False` thành một chỉ số kiểm tra máy móc. Phải hỏi **chương trình đầu tiên được chạy có phải một interpreter không**, và dữ liệu được dùng ở vị trí nào của cú pháp interpreter đó.

## 19. CLI có thể tự hiểu file argument như URI/protocol

Không phải argument trông giống file path đều được công cụ coi là **file trên filesystem**. Một số chương trình chấp nhận:

~~~text
https://...
file:...
concat:...
pipe:...
@response-file
-  (stdin trong một số CLI)
~~~

Các cú pháp chỉ mang tính **minh họa**, không phải mọi công cụ đều hỗ trợ chúng. Với multimedia tools, compiler, archive tools hoặc package managers, một argument có thể kích hoạt HTTP fetch, pipeline, file list, plugin hoặc nested interpreter.

**`--` không kiểm soát những semantics này.** Nó chỉ ngăn hoặc hạn chế option parser ở những chương trình hỗ trợ.

### Nguyên tắc

- Nếu công cụ cần **một tệp local đã upload**, backend phải chọn storage object do server quản lý.
- Không cho client nhập raw URI hoặc raw CLI input spec rồi chuyển nguyên cho công cụ.
- Khi bắt buộc xử lý URL, áp dụng chính sách URL/SSRF độc lập, bao gồm scheme, host, DNS/IP, redirects và egress.
- Nếu công cụ hỗ trợ các protocol hoặc “demuxer” đặc biệt, giới hạn theo tool documentation/config, không chỉ theo extension.
- Với text configuration/response file, xem nội dung của nó là **một ngôn ngữ riêng** có parser và trust boundary mới.

## 20. Chọn executable, environment và working directory

Một câu lệnh được tạo bằng argv array vẫn có thể không an toàn nếu:

~~~text
program = userSelectedExecutable
PATH = userControlledDirectory
cwd = directory mà attacker có quyền ghi
HOME/TMPDIR/plugin config = nguồn chưa tin cậy
~~~

Các rủi ro:

- **Executable substitution:** thay tool thật bằng chương trình khác nếu tìm qua `PATH` không đáng tin.
- **Environment influence:** một số tools đọc environment variables, plugin paths, proxy settings hoặc config files.
- **Working directory:** relative path có thể trỏ tới một file khác; một tool tự load config từ `cwd`.
- **Output destination:** tool có thể ghi đè tài nguyên ngoài quyền nếu output path không được server quản lý.
- **Privilege:** child được chạy bằng service account có quyền file/network vượt nhu cầu.

Hướng thiết kế:

1. Chọn executable bằng **đường dẫn rõ ràng** đã được quản trị kiểm soát.
2. Đưa arguments vào **mảng** với flags cố định.
3. Thiết lập environment/cwd tối thiểu và đáng tin nếu tool cần.
4. Không cho user chọn output folder hoặc config file tùy ý.
5. Chạy process bằng identity ít quyền, container/sandbox/egress policy nếu tác vụ nguy hiểm.
6. Giới hạn thời gian, RAM, CPU, dung lượng file và số processes theo hệ thống.

**Không coi việc dùng absolute executable path là thay thế kiểm file input.** Nó chỉ bảo vệ một ranh giới: lệnh nào được chạy.

## 21. Path traversal: tên file có thể thoát vùng lưu trữ

Nếu API nhận relative filename và tự nối với storage root, một giá trị có thể tham chiếu đường dẫn ngoài phạm vi dự định:

~~~text
root: /srv/app/uploads-private
input: ../config/settings.yml
output dự định: chỉ file trong uploads-private
~~~

Đường dẫn thực tế phụ thuộc path normalization, base directory và OS. Windows có thêm drive letters, UNC paths, separators và rules khác; không dùng một regex kiểu POSIX để chứng minh mọi path hợp lệ.

### Phép kiểm lexical path boundary

~~~javascript
import path from "node:path";

function isLexicallyWithin(root, candidate) {
  const relative = path.relative(
    path.resolve(root),
    path.resolve(candidate)
  );
  return relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}
~~~

Hàm chỉ so sánh **đường dẫn sau normalize ở mức path components**, không chứng minh filesystem object thực tế an toàn. Nó **không ngăn symlinks, mount points, race conditions** hoặc đường dẫn được tool diễn giải theo URI scheme khác.

~~~text
/srv/app/uploads-private
/srv/app/uploads-private-old
~~~

Cả hai có chung prefix chuỗi, nhưng không cùng root. Dùng `rawPath.startsWith(root)` là không đủ. Ưu tiên opaque IDs và storage directories chỉ server được quyền ghi.

## 22. Symlink, hardlink và race condition (TOCTOU)

Một path nằm trong root có thể là symbolic link đến nơi khác:

~~~text
uploads-private/
  document.bin -> /some/other/location
~~~

Ngay cả nếu backend kiểm `realpath` rồi gọi tool với tên file, filesystem object có thể bị thay giữa **time-of-check** và **time-of-use**:

~~~text
check realpath(file)
    [thời gian]
execFile(tool, [file])
~~~

Giải pháp theo lớp:

1. Đặt uploads trong directory user/tenant khác **không được sửa filenames/symlinks**.
2. Dùng server-generated IDs và ownership metadata.
3. Nếu xử lý path phức tạp, cân nhắc APIs mở file ràng buộc theo directory handle như `openat`/`openat2` với flags phù hợp trên Linux, hoặc OS-specific equivalents.
4. Hiểu giới hạn của `O_NOFOLLOW`: riêng cờ này không tự kiểm mọi ancestor component.
5. Nếu tool hỗ trợ, truyền **file descriptor/handle hoặc stdin** từ file đã được mở an toàn thay vì path mà child phải resolve lần nữa.
6. Chạy child trong filesystem sandbox/namespace ít quyền, không có quyền đọc file nhạy cảm ngoài root.

`Path.resolve()`, `fs.realpath()` và việc so sánh path sau normalization **không phải bảo đảm tuyệt đối chống TOCTOU** nếu attacker còn khả năng thay filesystem entries.

## 23. Unicode, NUL và khác biệt giữa Windows/POSIX

Tên file có thể chứa dấu tiếng Việt, emoji, dấu cách hoặc nhiều cách biểu diễn Unicode. Chính sách cần phân biệt:

| Loại giá trị | Hợp đồng đề xuất |
|---|---|
| Display name | Unicode text có giới hạn length, render bằng text API |
| Storage key | ASCII opaque ID do server cấp |
| Download filename | Thông qua `Content-Disposition` builder |
| CLI argument | Authorized server-managed path, không dùng display name |
| Output basename | Server-generated ID và extension từ enum |

Những vấn đề cần cân nhắc:

- **NUL (`U+0000`)** thường không hợp lệ ở filesystem/process APIs.
- **CR/LF/control characters** có thể gây log/header injection khi tên được dùng lại.
- **Normalization/case** có thể khác giữa filesystems, tạo collision giữa tên nhìn giống nhau.
- **Windows device names** như `CON`, `NUL`, `PRN`, trailing dots/spaces, drive letters và UNC paths có rules riêng.
- **Dấu gạch chéo xuôi và dấu gạch chéo ngược** không có cùng semantics trên mọi OS.
- **UTF-8 byte length** có thể lớn hơn số ký tự trông thấy.

Các vấn đề này được giảm đáng kể khi storage path chỉ dùng **server-generated ASCII IDs**; không cần ép tên hiển thị thành shell-safe path.

## 24. Archive filenames: từ ZIP/TAR entry tới command

Một archive có thể có các entry:

~~~text
photos/holiday.jpg
documents/report.pdf
../outside/fixture.txt
--unexpected-option
folder/../../escape.txt
~~~

Chúng là input chưa tin cậy dù archive có tên `backup.zip`.

**Hai lỗi khác nhau**:

1. **Zip Slip/path traversal:** extraction ghi entry ra ngoài thư mục đích.
2. **Command từ filename:** worker quét extracted files và nối từng tên vào shell/CLI command.

Sửa lỗi extraction không tự bảo vệ bước command, và bỏ shell không tự ngăn Zip Slip.

~~~text
Upload archive
 -> giới hạn bytes/loại file
 -> archive reader giới hạn entries/decompressed size/depth
 -> từ chối absolute/traversal paths, symlinks ngoài policy
 -> giải nén vào sandbox do server sở hữu
 -> tạo server file IDs cho entries
 -> xử lý bằng file APIs hoặc argv cố định
 -> kiểm output/cleanup trong tenant scope
~~~

Đánh giá thêm zip bombs, hardlinks, permissions, device entries, overwrites và nested archives. Một tên entry hợp lệ không chứng minh nội dung an toàn cho decoder.

## 25. Filename từ Git hoặc CI/CD

Trong repository, contributor có thể tạo filename chứa ký tự đặc biệt. CI shell script như:

~~~sh
# Không an toàn nếu output filenames được chèn vào command string.
tool $(some-command-that-prints-file-names)
~~~

có thể split/glob các tên chứa whitespace, newline hoặc có argument semantics khác dự định.

Các nguyên tắc:

- Dùng APIs trả danh sách file paths như **các phần tử riêng**.
- Khi shell interface bắt buộc, dùng **NUL-delimited paths** với các công cụ hỗ trợ, không parse `ls` output theo dòng.
- Tạo argv từ code; executable/subcommands/flags cố định.
- Đối với CI chạy untrusted pull requests, hạn chế credentials và quyền của runners.

NUL-delimited streams giúp bảo toàn filenames trong những workflows hỗ trợ, nhưng **không phải authorization** và không tự ngăn option injection của child CLI.

## 26. File content có thể điều khiển parser tiếp theo

Ngay cả khi child nhận argv an toàn, **nội dung file** vẫn có thể là một ngôn ngữ được thực thi/diễn giải:

~~~text
fileId đã kiểm quyền
 -> storagePath
 -> execFile("processor", ["--", storagePath])
 -> tool đọc file và xử lý scripts/config/templates
~~~

Ví dụ: compiler, template engine, multimedia parser, archive tool, response file, manifest, plugin loader hoặc script interpreter. Một user upload `script.txt` **không có nghĩa server được quyền thực thi nội dung đó như script**.

Nếu business yêu cầu xử lý file dưới dạng code/config, cần **parser-specific policy, sandbox, giới hạn tài nguyên và capabilities riêng**. Không dừng review tại “đã đặt shell:false”.

## 27. Stdin và file descriptors: bớt phụ thuộc pathname

Khi tool hỗ trợ stdin, có thể:

~~~text
1. Backend kiểm quyền file ID.
2. Storage service mở file trong root/sandbox đúng quyền.
3. Stream bytes từ handle đã mở tới child stdin.
4. Child nhận flags cố định; không nhận user filename.
~~~

Lợi ích: tránh một số option-like filename, giảm nguy cơ child tự resolve một pathname bị thay sau validation, và có thể thực thi stream byte budget.

Nhưng không phải tool nào cũng hỗ trợ stdin/seekless input. Stdin không chặn parser bugs, decompression bombs, custom protocols, child mở thêm file hay network, và phải kiểm backpressure/cancellation. Đây là cách **thu hẹp filename boundary**, không phải sanitizer.

## 28. Output filenames và destinations cũng là trust boundary

Một converter nhận đường dẫn input và output:

~~~text
converter --input INPUT_FILE --output OUTPUT_FILE
~~~

Input có thể đúng quyền nhưng output path do user chọn có thể tạo/ghi đè file ngoài phạm vi.

~~~javascript
// SAI: rawOutput từ client điều khiển nơi tool ghi file.
execFile("/usr/bin/converter", [
  "--input", authorizedInput,
  "--output", rawOutput
]);
~~~

Thiết kế an toàn:

1. Server cấp output ID và workspace riêng của job.
2. Output extension/type được chọn từ enum.
3. Dùng exclusive creation/atomic rename khi phù hợp.
4. Giới hạn filesystem write permissions của child.
5. Kiểm size/count/content của output và symbolic links.
6. Lưu kết quả vào authorized storage record, không tin raw path tool báo ra.

Đây là **unauthorized file write**, có thể xảy ra ngay cả khi không có shell injection.

## 29. Worker, queue và second-order command injection

Một API an toàn lúc upload vẫn có thể có worker không an toàn:

~~~text
POST /upload
 -> lưu {fileId, originalName, bytes}
 -> queue {fileId}
 -> worker đọc metadata từ DB
 -> exec("tool " + fileRecord.originalName)
~~~

Đây là **second-order command injection**: tên file không được thực thi khi nhập liệu, mà chỉ trở thành command grammar khi job chạy về sau.

Phòng vệ:

- Queue chỉ mang opaque file ID/job ID, không mang command string.
- Worker kiểm owner, tenant, allowed operation và trạng thái file **lúc thực thi**.
- Worker resolve storage path từ backend; không dùng originalName trong CLI/path.
- Worker có policy về executable, flags, env, workspace và resource budgets.
- Dữ liệu cũ được revalidate; không fallback sang shell khi job lỗi.

Không chỉ kiểm tên file ở frontend hoặc lúc upload rồi tin mọi consumer phía sau.

## 30. Tool output, error handling và logging

Một CLI có thể trả stderr chứa tên file hoặc đường dẫn:

~~~text
Cannot open: report; echo DEMO.txt
~~~

Nếu output được phản chiếu raw, nó có thể tạo:

- **Log forging** khi chứa CR/LF hoặc control characters.
- Lộ absolute internal paths/arguments.
- **DOM XSS** nếu gắn vào `innerHTML` trên dashboard.
- Một vòng command injection nữa nếu retry script dùng stderr làm command fragment.

Hướng xử lý:

1. Trả error category ổn định: `PROCESS_TIMEOUT`, `UNSUPPORTED_FILE`, `NOT_AUTHORIZED`.
2. Log qua structured fields có encoding, length limits, không chứa secrets.
3. Không trả raw stderr/env/command vào HTTP response.
4. Khi hiển thị filename, dùng text renderer và kiểm quyền.
5. Không đưa tool output sang shell/URL/HTML parser khác khi thiếu policy.

**Ngăn command injection không kết thúc sau lúc tạo process**; mọi dữ liệu output đi vào parser tiếp theo đều cần ranh giới riêng.

## 31. Thiết kế command plan có cấu trúc để dễ kiểm thử

Thay vì xây command string, có thể tách **plan lệnh** khỏi hành động thực thi:

~~~javascript
import path from "node:path";

const SERVER_STORAGE_ROOT = "/srv/app/uploads-private";
const FILE_ID_FORMAT =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function buildInspectionPlan(fileId) {
  if (
    typeof fileId !== "string" ||
    !FILE_ID_FORMAT.test(fileId)
  ) {
    throw new TypeError("Invalid server-issued file ID");
  }

  // Path được tạo hoàn toàn từ root đáng tin và opaque file ID.
  const storagePath = path.join(
    SERVER_STORAGE_ROOT,
    fileId + ".bin"
  );

  return {
    file: "/usr/bin/file",
    args: ["--brief", "--mime-type", "--", storagePath],
    options: {
      shell: false,
      timeout: 3000,
      maxBuffer: 64 * 1024
    }
  };
}
~~~

Hàm này chỉ xác nhận **file ID đúng format** và tạo một argv plan. Nó không chứng minh file tồn tại hay caller được cấp quyền. Một service thực thi phải:

1. Xác thực caller.
2. Kiểm `fileId` gắn với owner/tenant và trạng thái cho phép xử lý.
3. Kiểm workspace/storage root do service sở hữu, không cho attacker thay tên hoặc symlink.
4. Gọi `buildInspectionPlan` với **server-issued file ID**, không lấy display name.
5. Dùng `execFile` với plan đã duyệt; không tự ghép lại thành command string.

### Vì sao tách plan?

Unit test có thể kiểm `file`, `args`, `shell` và path **mà không chạy external process**. Nó giúp phát hiện regression khi một developer đổi từ `execFile` sang `exec("..."+rawName)`.

Nhưng **không lưu raw command plan tùy ý từ client vào queue**. Queue nên giữ `fileId` và operation enum, còn worker tự xây plan theo code và policy hiện hành.

## 32. Quyền và ngân sách tài nguyên khi chạy child process

Command injection và file processing abuse đều có thể dẫn tới chi phí hoặc quyền quá lớn. Một child tool được gọi bằng argv đúng vẫn có thể xử lý file độc hại.

| Nguồn chi phí | Chính sách đề xuất |
|---|---|
| Số upload/job | Quota theo account/tenant |
| Số process đồng thời | Per-worker concurrency limit |
| CPU | OS/container CPU quota, per-job budget |
| Memory | cgroup/job object/container memory limit |
| Thời gian | Deadline cho job và child process |
| Output stdout/stderr | Bounded stream hoặc discard nếu không cần |
| Bytes file input | Upload size và decoded size limits |
| Output files | Max count/size; workspace riêng |
| Network | Không cho egress nếu tool không cần, hoặc allowlist |
| Filesystem | Read/write chỉ trong được cấp quyền |
| Temporary files | Private tmp directory, quotas và cleanup |
| Retry | Bounded retries, không tự mở rộng quyền khi lỗi |

`timeout` của Node/Python hoặc `CommandContext` của Go là một lớp có ích, nhưng có thể **không tự dừng toàn process tree**, không giới hạn RSS/memory và không phân quyền network/file. Với converter/plugin nhận input chưa tin cậy, nên chạy trong môi trường có khả năng cô lập và dừng toàn job.

### Idempotency và retry

Nếu job bị hủy ở giữa, output có thể chưa hoàn chỉnh. Đặt output trong workspace riêng, ghi với tên tạm do server tạo, rồi **publish/atomic move** sau khi xác minh thành công. Không retry bằng cách đổi sang shell hoặc bỏ những validation checks đã thất bại.

## 33. Ma trận kiểm thử: command từ filename

| ID | Trường hợp | Kỳ vọng |
|---|---|---|
| FC-01 | Tên file ASCII thông thường | Lưu làm display name, storage key server tự cấp |
| FC-02 | Filename có dấu cách | Không bị shell split |
| FC-03 | Filename có dấu `;` | Không thành shell command separator |
| FC-04 | Filename có dấu `&` hoặc `|` | Không thành operator của shell |
| FC-05 | Filename có quotes/backticks | Không qua command string; chỉ là text |
| FC-06 | Filename có literal `$(...)` | Không thành shell substitution |
| FC-07 | Filename chứa CR/LF | Không tạo fake logs/headers khi display/export |
| FC-08 | Filename chứa Unicode/emoji | Metadata có thể được giữ, không làm storage path |
| FC-09 | Filename chứa NUL | Từ chối nếu schema/path APIs không cho phép |
| FC-10 | Filename bắt đầu `-` | Không thành option của CLI |
| FC-11 | Filename là `--help` | Không làm đổi hành vi công cụ |
| FC-12 | Filename là `@` response-file syntax | Không được CLI tự hiểu thành file arguments |
| FC-13 | Filename là URL/protocol-looking text | Không làm công cụ truy cập mạng ngoài quyền |
| FC-14 | Filename trông như path `../...` | Không ảnh hưởng storage lookup |
| FC-15 | Absolute path từ request | Không dùng làm storage path |
| FC-16 | Windows drive/UNC path | Không thay storage root |
| FC-17 | File ID sai type/null/array | Từ chối |
| FC-18 | File ID đúng format nhưng không tồn tại | Trả not found |
| FC-19 | File ID đúng format nhưng sai tenant | Từ chối trước I/O |
| FC-20 | File ID thuộc caller nhưng không có quyền process | Từ chối operation |
| FC-21 | Symlink trong storage root ra ngoài | Không được truy cập ngoài sandbox |
| FC-22 | Symlink swap giữa check và exec | Process không vượt root nhờ OS isolation/handle policy |
| FC-23 | Directory attacker-writable | Không được dùng làm trusted storage root |
| FC-24 | Hai upload cùng displayName | Server tạo file IDs khác; không overwrite |
| FC-25 | File có extension giả | Chọn decoder/content policy từ bytes, không chỉ tên |
| FC-26 | File input quá lớn | Reject/quota trước processing |
| FC-27 | Archive entry `../` | Không extract ngoài root |
| FC-28 | Archive symlink/hardlink entry | Xử lý theo archive policy |
| FC-29 | Archive decompression bomb | Dừng theo decoded bytes/count/depth budgets |
| FC-30 | CLI không hỗ trợ `--` | Không giả định separator có hiệu lực |
| FC-31 | CLI có nested parser hoặc URI schemes | Giới hạn semantics/allowlist riêng |
| FC-32 | `shell:false` nhưng chạy `sh -c` | Bị policy/code review từ chối |
| FC-33 | Child output path từ user | Từ chối; output server-generated |
| FC-34 | Child stdout/stderr cực lớn | Có output cap, không OOM |
| FC-35 | Child bị timeout | Job dừng và cleanup đúng |
| FC-36 | Child tạo descendants | Sandbox/process-group limits vẫn hoạt động |
| FC-37 | Worker đọc legacy originalName từ DB | Không xây lệnh từ metadata |
| FC-38 | Service được gọi lại sau quyền bị thu hồi | Recheck quyền tại run time |
| FC-39 | Tool output chứa tên file có HTML syntax | UI render như text |
| FC-40 | Tool output chứa newline | Log không bị giả record |
| FC-41 | Binary khác được chèn qua PATH | Executable path/config do admin kiểm soát |
| FC-42 | Env/cwd bị user thay | Tool không đọc config/plugin ngoài ý định |
| FC-43 | CI filename chứa whitespace/newline | Dùng danh sách paths có cấu trúc, không parse lines |
| FC-44 | File được chọn từ object storage tenant khác | Storage lookup từ chối |
| FC-45 | Retry sau lỗi tool | Không fallback sang shell hoặc bỏ checks |

Các assertions quan trọng phải kiểm **child được yêu cầu chạy executable nào với đúng argv nào**, **có thực sự không qua shell hay không**, **đã kiểm quyền file và output chưa**, và **có I/O vượt sandbox không**. Một test chỉ kiểm HTTP response `400` chưa đủ nếu backend đã chạy process trước khi từ chối.

## 34. Unit tests Node.js: command plan không nhận filename

Ví dụ test `node:test`. Giả định `buildInspectionPlan` đã được export từ module ứng dụng:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";

// import { buildInspectionPlan } from "./file-inspection-policy.js";

const FILE_ID = "7cf410ce-61af-4f6b-b404-c5521b6b93f7";

test("plan uses a fixed executable and separate argv", () => {
  const plan = buildInspectionPlan(FILE_ID);

  assert.equal(plan.file, "/usr/bin/file");
  assert.deepEqual(
    plan.args.slice(0, 3),
    ["--brief", "--mime-type", "--"]
  );
  assert.equal(plan.options.shell, false);
  assert.equal(plan.options.timeout, 3000);
  assert.equal(
    plan.args[3],
    path.join("/srv/app/uploads-private", FILE_ID + ".bin")
  );
});

test("rejects filename-looking strings instead of executing them", () => {
  for (const raw of [
    "../other/file.txt",
    "a.jpg; echo DEMO",
    "--help",
    "https://example.invalid/resource",
    "-I",
    "a b.txt",
    "a\nb",
    "CON",
    "",
    null,
    [],
    {}
  ]) {
    assert.throws(() => buildInspectionPlan(raw));
  }
});

test("path derives from server ID, never from displayName", () => {
  const metadata = {
    fileId: FILE_ID,
    displayName: "invoice; echo DEMO.txt"
  };

  const plan = buildInspectionPlan(metadata.fileId);
  assert.equal(plan.args[3].includes("DEMO"), false);
  assert.equal(plan.args.length, 4);
  assert.equal(plan.options.shell, false);
});
~~~

Test này chứng minh một phần **command plan contract**, không chứng minh permission check hoặc realpath/TOCTOU. Cần test ở tầng repository/worker và OS sandbox riêng.

## 35. Unit tests Python: subprocess không nhận raw filename

Sử dụng mock để kiểm lời gọi `subprocess.run` mà **không thực thi chương trình ngoài**:

~~~python
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

# from app.file_inspect import inspect_authorized_file


class FileInspectTests(unittest.TestCase):
    def test_argv_is_separate_from_shell(self):
        approved = Path("/srv/app/uploads-private/file-1.bin")

        with patch(
            "subprocess.run",
            return_value=SimpleNamespace(stdout="application/pdf\n"),
        ) as runner:
            result = inspect_authorized_file(approved)

        self.assertEqual(result, "application/pdf")
        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                "/usr/bin/file",
                "--brief",
                "--mime-type",
                "--",
                str(approved),
            ],
        )
        self.assertIs(kwargs["shell"], False)
        self.assertEqual(kwargs["timeout"], 3)
        self.assertTrue(kwargs["check"])

    def test_rejects_non_path_type(self):
        with self.assertRaises(TypeError):
            inspect_authorized_file("../outside.txt")


if __name__ == "__main__":
    unittest.main()
~~~

Mock test chỉ xác minh **tính cấu trúc arguments**, không chứng minh một `Path` nào đó thực sự đã qua authorization. Trong production, `inspect_authorized_file` nên nằm sau storage service chỉ cấp path từ file ID đã được kiểm quyền.

## 36. Test authorization và worker khi filename được lưu từ trước

Một test cho service xử lý nên seed các records:

~~~json
{
  "fileId": "7cf410ce-61af-4f6b-b404-c5521b6b93f7",
  "tenantId": "tenant-A",
  "ownerId": "user-A",
  "displayName": "quarterly; echo DEMO.pdf",
  "storageKey": "tenant-A/objects/7cf410ce.bin"
}
~~~

### Các trường hợp cần assert

1. **User A** có quyền process file: repository trả đúng server-owned path; worker chỉ gọi executable với argv cố định.
2. **User B cùng tenant** chỉ có quyền xem, không có quyền process: worker từ chối trước khi tạo process.
3. **User C khác tenant** đoán đúng file ID: worker không đọc record/storage object hoặc tiết lộ đường dẫn.
4. `displayName` chứa shell operators: không có ký tự đó trong command plan.
5. Worker đọc legacy record có `storageKey` sai policy: fail closed, không dùng `displayName` thay thế.
6. Quyền file bị thu hồi trước khi queued job chạy: worker kiểm lại authorization và không chạy child.
7. Output path từ request bị bỏ qua/từ chối; backend tự cấp output ID.
8. Child exit nonzero hoặc timeout: trả lỗi có kiểm soát, không expose stderr/secret.

### Spy thay thế process runner

Trong kiểm thử worker, inject một `runner` giả có `execFile(file, args, options)` để ghi lại lời gọi. Khi test input trái quyền, assert **runner không được gọi**, không chỉ assert API trả lỗi. Điều này chứng minh authorization diễn ra **trước** external command boundary.

## 37. Integration tests: kiểm đường I/O thực bằng fixture an toàn

Unit test không thể chứng minh chương trình đích thực sự hiểu argv như dự định hoặc OS isolation đã chặn symlink/đường dẫn ngoài quyền. Dùng môi trường **staging/lab được phép**, với file fixture vô hại:

~~~text
test-workspace/
  allowed/
    upload-1.bin          -> nội dung "SAFE_FIXTURE"
  forbidden/
    private-fixture.txt   -> nội dung "NOT_FOR_THIS_USER"
  output/
~~~

### Test đường xử lý hợp lệ

1. Tạo file fixture bằng storage layer và lấy server-issued ID.
2. Gọi API process với account có quyền.
3. Quan sát executable path và argv qua process spy/instrumentation.
4. Kiểm child chỉ đọc file đã được map từ ID (hoặc stdin từ handle tương ứng).
5. Kiểm output type, owner và số bytes nằm trong limits.

### Test sai quyền và symlink

1. Một account khác gửi cùng file ID: authorization từ chối **trước khi child start**.
2. Đặt một symlink fixture ở khu vực mà threat model cho phép attacker sửa (nếu phù hợp); sandbox phải chặn child đọc file ngoài vùng.
3. Nếu chính sách chỉ cấm symlinks, kiểm tool không nạp nội dung dù filename đã vượt lexical check.
4. Kiểm process không thể truy cập các path ngoài root bằng OS policy, thay vì chỉ dựa vào response code.
5. Không dùng file bí mật hoặc đường dẫn production; fixture phải do nhóm sở hữu.

### Test môi trường và CLI semantics

- Xác minh công cụ/version hỗ trợ `--` ở vị trí đã dùng.
- Kiểm một file có display name `--help`, `a b`, `a; echo DEMO` nhưng **server storage name vẫn là opaque ID**.
- Kiểm executable không được tìm từ directory mà user có quyền ghi.
- Kiểm env/cwd không làm công cụ tự load plugin/config ngoài policy.
- Kiểm timeout, output cap, process termination và cleanup bằng tác vụ test vô hại.
- Kiểm trên **Windows và Unix** nếu sản phẩm hỗ trợ cả hai, không suy từ kết quả POSIX sang Windows.

### Không kiểm bằng cách chạy command injection trên máy thật

Để chứng minh đường shell đã bị loại bỏ, có thể assert **không có lời gọi `sh -c`/`cmd /c`** và arguments được tách, thay vì chạy filename cố thực thi thêm chương trình. Chỉ chạy integration tests trong môi trường cô lập và được cấp quyền; không cần tạo side effect ngoài vùng fixture.

## 38. Những hiểu lầm và phản mẫu

| Nhận định sai | Vì sao chưa đúng | Hướng sửa |
|---|---|---|
| “Tên file từ multipart là do browser tạo nên đáng tin” | Client có thể tự gửi HTTP request/metadata | Coi filename là untrusted text |
| “Chỉ cần chặn dấu `;`” | Shell có nhiều operators, Windows khác POSIX | Tránh shell, dùng argv |
| “Thêm quotes quanh filename là đủ” | Quoting/expansion phụ thuộc shell và vị trí | Không tạo command string |
| “`shell:false` là đủ” | Child có thể là `sh -c` hoặc CLI có parser riêng | Kiểm executable + grammar từng layer |
| “Dùng argv array thì không có option injection” | CLI vẫn hiểu một argv bắt đầu bằng flag | Fix flags, `--` nếu hỗ trợ, path server-owned |
| “`--` ngăn mọi khai thác” | Không chặn URI syntax, file content, path và quyền | Policy theo CLI/resource parser |
| “File extension .png chứng minh ảnh PNG” | Bytes có thể là format khác | Content sniffing và decoder limits |
| “`basename` làm mọi path an toàn” | Không kiểm quyền/collision/TOCTOU và semantics | Opaque file ID + storage root |
| “Regex filename allowlist là đủ” | Không kiểm symlink/file ownership/authorization | OS sandbox + resource policy |
| “`realpath` một lần giải quyết symlinks” | File tree có thể thay giữa check và open | Secure open/handles/sandbox |
| “File ID đúng UUID là đã được cấp quyền” | ID chỉ nhận diện resource | Kiểm owner/tenant/capability |
| “Đã lưu tên file trong DB là an toàn” | Worker có thể dùng lại làm shell command | Revalidate và không dùng displayName làm path |
| “`execFile` ngăn child đọc URL” | Child có thể hiểu URI/protocol syntax | Cố định input type và CLI semantics |
| “Child chỉ đọc nên không cần giới hạn tài nguyên” | Decoder/parser vẫn có thể tốn CPU/RAM | Time/CPU/memory/quota isolation |
| “Timeout dừng toàn process tree” | Descendants có thể sống tiếp | Process-group/container-level termination |
| “Output path không nguy hiểm vì input path đã kiểm” | Tool có thể ghi/overwrite file ngoài quyền | Output workspace server-owned |
| “Bất kỳ data trong filename đều nên bị strip” | Có thể đổi nghĩa tên, collision; không cần dùng cho path | Tách displayName và storageKey |
| “Dùng NUL-delimited names đã ngăn mọi injection” | Chỉ giúp bảo toàn filename list | Vẫn cần argv/CLI/authorization |
| “Tool stderr được tạo bởi hệ thống nên trusted” | Có thể phản chiếu filename/nội dung attacker | Structured logging, safe UI output |
| “CI filenames không do user nhập” | Contributors/PRs có thể kiểm soát filenames | Treat repo filenames as untrusted |
| “Giới hạn upload bytes là đủ chống archive bombs” | Decoded size và file count có thể tăng lớn | Archive expansion budgets |
| “Một loại sanitizer bảo vệ shell, URL, SQL và HTML” | Mỗi parser dùng grammar riêng | Giữ dữ liệu đúng vai trò ở từng sink |

## 39. Checklist code review: Command từ filename

1. **Nguồn:** filename đến từ upload, archive, repo, database, webhook hay AI output?
2. Tên file đó là **display metadata**, storage key, CLI argument hay command fragment?
3. Có chỗ nào dùng `exec`, `sh -c`, `bash -c`, `cmd /c`, `powershell -Command`, `os.system` hoặc tương đương với filename không?
4. Có `spawn(...,{shell:true})` hoặc `execFile(...,{shell:true})` không?
5. Có child executable nào là interpreter dù API tạo process đặt `shell:false` không?
6. Có thể thay external command bằng file/library API không?
7. Nếu cần CLI, executable path có cố định, do admin kiểm soát không?
8. Arguments có là array/argv với cấu trúc do code quyết định không?
9. Có flags/subcommands từ user hoặc từ filename không?
10. Có dùng `--` đúng vị trí khi công cụ thật hỗ trợ không?
11. CLI có cú pháp response-file, URI/protocol, nested interpreter hoặc default config loading không?
12. Path input có đến từ authorized file ID thay vì originalName không?
13. Có giữ displayName tách biệt storageKey/path không?
14. Upload có dùng server-generated IDs và chống overwrite không?
15. Storage root/workspace có nằm ngoài web root và chỉ service được ghi không?
16. Có kiểm path theo components và xét symlink/TOCTOU trong threat model không?
17. Có thể truyền handle/stdin thay path khi công cụ hỗ trợ không?
18. Windows/Unix differences có được test trên OS thực tế không?
19. Có xử lý Windows device names, NUL, Unicode, separators hoặc collisions theo vị trí sử dụng không?
20. Có kiểm file owner/tenant/operation trước I/O không?
21. Có tránh để raw filename tự chọn output path hoặc overwrite file khác không?
22. Có kiểm archive entries, links, decompressed bytes, entry count và depth nếu xử lý ZIP/TAR không?
23. Có kiểm loại nội dung thực tế thay vì chỉ extension không?
24. Child chạy với quyền filesystem/network thấp nhất phù hợp không?
25. Có giới hạn timeout, CPU, memory, stdout/stderr, số process và concurrency không?
26. Có cơ chế terminate toàn job/process tree và cleanup outputs không?
27. Queue/worker có chỉ nhận IDs/operation enums, không nhận command strings không?
28. Worker có recheck authorization khi scheduled task chạy không?
29. Dữ liệu cũ trong DB/cache/queue có được coi là chưa tin cậy tại sink không?
30. Khi lỗi, có tránh retry bằng shell, bỏ flags hoặc mở rộng resource rights không?
31. Logs có structure/escape filenames và không tiết lộ secret/path không?
32. UI hiển thị tool output bằng text API thay vì raw HTML không?
33. Test có assert executable/argv/shell mode mà không cần chạy command độc hại không?
34. Test có trường hợp `--help`, `-v`, spaces, quotes, CRLF, Unicode, path traversal, URI-looking names không?
35. Có test file ID đúng format nhưng sai tenant hoặc không có quyền process không?
36. Có integration test chứng minh không đọc/ghi ngoài filesystem sandbox không?
37. Có test timeout, child descendants, output size và cleanup không?
38. Có kiểm từng bước *source → filename metadata → file ID → path → argv → CLI parser → output* không?

**Một checklist đạt yêu cầu phải tìm được chính xác parser nào có thể đọc filename như cú pháp và ai có quyền cấp resource.** Việc chỉ grep `exec` hoặc chỉ kiểm extension không đủ.

## 40. Bài tập tình huống: dịch vụ chuyển đổi hồ sơ nhiều tenant

Một SaaS cho phép người dùng tải lên PDF/ảnh, chuyển đổi thumbnail, nhận diện nội dung và tải lại kết quả. Nền tảng có nhiều tenants và background workers.

### Thiết kế cũ có vấn đề

~~~javascript
// SAI: originalName và outputName được tạo từ input chưa đáng tin.
app.post("/api/convert", async (req, res) => {
  const originalName = req.file.originalname;
  const outputName = originalName + ".png";

  const command =
    "convert " + originalName + " " + outputName;

  exec(command, (error, stdout, stderr) => {
    if (error) return res.status(500).send(stderr);
    return res.json({ outputName });
  });
});
~~~

Mẫu này trộn nhiều trust boundaries: tên upload làm pathname, command shell string, output path và phản hồi lỗi raw. Nó cũng chưa cho thấy user authentication, file ownership, quotas, content checks, isolation hoặc cleanup.

### Nghiệp vụ cần bảo vệ

- Tenant A chỉ xem/xử lý files của Tenant A.
- Mỗi upload có display name Unicode do user nhập; tên này được hiển thị trên UI.
- Storage key phải là server-generated ID, không dựa vào originalName.
- Conversion type là enum như `thumbnail` hoặc `pdf-preview`; user không được chọn arbitrary CLI flags.
- Worker được chạy asynchronous, có deadline và workspace riêng.
- Converter chỉ đọc input object đã được cấp quyền và ghi output vào workspace.
- Số lượng ảnh/pages, pixel dimensions, output bytes và CPU time được giới hạn.
- Một job đã queued phải kiểm lại resource permission trước khi chạy.

### API đề xuất

~~~json
{
  "fileId": "7cf410ce-61af-4f6b-b404-c5521b6b93f7",
  "operation": "thumbnail"
}
~~~

Response sau khi xử lý:

~~~json
{
  "jobId": "job-2048",
  "status": "completed",
  "outputFileId": "out-5892"
}
~~~

Không trả raw output path hoặc child command line cho user. `outputFileId` là ID mà API download sẽ kiểm quyền riêng.

### Thiết kế luồng đề xuất

~~~mermaid
flowchart TD
    A["POST upload: name + bytes"] --> B["Auth + size/type/quota"]
    B --> C["Server file ID + private storage"]
    C --> D["DB metadata: tenant/owner/displayName"]
    D --> E["POST convert: fileId + enum operation"]
    E --> F["Authorize file + operation"]
    F --> G["Queue job ID only"]
    G --> H["Worker rechecks authorization"]
    H --> I["Resolve server storage input"]
    I --> J["Fixed tool/library + argv + sandbox"]
    J --> K["Validate output + publish output ID"]
    K --> L["Authorized download + safe filename builder"]
~~~

### Yêu cầu kiểm thử

1. Tên file `report; echo DEMO.pdf`, `--help`, `invoice 2026.pdf`, `../private.pdf` và tên Unicode **không xuất hiện ở executable/argv làm path**.
2. Upload cùng display name từ hai tenants tạo **storage IDs khác nhau**.
3. User A không thể process/download file của Tenant B dù đoán được file ID.
4. Operation `thumbnail; ...` hoặc `--output` không thuộc enum nên bị từ chối.
5. Mỗi job chỉ dùng paths trong workspace của mình; không overwrite file outside.
6. ZIP upload bị ràng buộc entry paths và expanded sizes nếu sản phẩm hỗ trợ archive.
7. Tệp giả định là ảnh nhưng bytes không phải ảnh bị từ chối qua content policy.
8. Child quá hạn bị hủy/cleanup; stderr không đi vào response raw.
9. Một record cũ có originalName nguy hiểm không ảnh hưởng job sau khi worker đọc lại.
10. Chạy tests trên các OS/tool versions hỗ trợ, không suy rằng `--` được hỗ trợ ở mọi nơi.

### Hướng trả lời

Hãy thiết kế `UploadStorageRepository` và `ConversionWorker` để chỉ truyền **file ID, authorized storage key, operation enum và output ID** qua API. Nếu dùng external converter, ghi cụ thể executable path, argv được tạo từ constants, filesystem/network sandbox, resource caps và bộ tests kiểm CLI semantics. Nếu có library đủ đáp ứng, ưu tiên loại bỏ external command.

Điểm quan trọng nhất là **không dùng filename để quyết định lệnh hoặc tài nguyên**, ngay cả khi filename hợp lệ về mặt chữ cái/đuôi file.

## 41. Câu hỏi tự kiểm tra

1. Vì sao filename từ multipart upload phải được coi là chưa tin cậy?
2. Shell command injection và argument injection khác nhau ở bước parsing nào?
3. Path traversal có cần shell injection mới xảy ra không?
4. `exec("tool " + filename)` đặt dữ liệu ở ngữ cảnh nào?
5. Vì sao thêm dấu quote quanh filename vẫn không phải bảo vệ đầy đủ?
6. `execFile` và `spawn(..., {shell:false})` giúp loại bỏ rủi ro nào?
7. Tại sao `shell:false` vẫn có thể nguy hiểm nếu executable là `sh -c`?
8. Dấu `--` dùng để làm gì? Khi nào nó không có tác dụng?
9. Vì sao `--output=...` hoặc `@file` có thể có nghĩa khác một filename?
10. Một CLI có URL/response-file semantics có được bảo vệ chỉ bằng argv array không?
11. Vì sao nên tách displayName, fileId và storageKey?
12. Một file ID đúng format có chứng minh user có quyền process không?
13. Vì sao không nên nối `uploadRoot` với raw originalName để lưu file?
14. `wx` giảm rủi ro nào khi tạo server storage file?
15. Vì sao extensions như `.jpg` không chứng minh nội dung đúng format?
16. Vì sao có thể tính SHA-256 bằng API thay vì gọi CLI?
17. `fs.realpath` hoặc `Path.resolve` có giải quyết hoàn toàn TOCTOU không?
18. Symlink và hardlink có thể ảnh hưởng tới resource authorization thế nào?
19. Vì sao lexical path prefix checking có thể nhận nhầm hai thư mục?
20. Windows có những khác biệt nào về separators, device names và argument quoting?
21. Trong Python, list argv khác `shell=True` thế nào?
22. Trong Go `exec.Command("sh", "-c", ...)` có an toàn chỉ vì không dùng `shell=True` không?
23. Trong Java, tại sao `ProcessBuilder` không tự bảo vệ nếu child tool hiểu URI/scripts?
24. Khi xử lý ZIP/TAR, cần kiểm entry paths và decompressed budgets nào?
25. Vì sao stream qua stdin có thể giảm pathname boundary nhưng không chặn content parser injection?
26. Một output path do user chọn có thể gây lỗi gì dù input đã an toàn?
27. Tại sao worker phải kiểm quyền khi job chạy, không chỉ ở thời điểm enqueue?
28. Một originalName đã lưu trong database có thể tạo second-order command injection không?
29. Vì sao PATH, cwd và environment có liên quan đến quyền thực thi?
30. Vì sao timeout của child chưa chắc giết mọi descendants hoặc giới hạn memory?
31. Làm thế nào kiểm lệnh được xây đúng mà không chạy payload shell injection?
32. Một test chỉ assert API trả `400` có đủ chứng minh chưa đọc file trái quyền không?
33. Nếu tool stderr chứa filename và được hiển thị qua `innerHTML`, có thể phát sinh lỗi gì?
34. Khi sản phẩm chỉ cần đổi định dạng ảnh, các quyền và giới hạn tối thiểu của worker là gì?
35. Cách xử lý an toàn nhất cho tên file có Unicode/quotes là gì khi tên đó chỉ để hiển thị?

## Kết luận

**Command từ filename** là một ví dụ điển hình của injection do **dữ liệu không đáng tin được đưa vào vị trí cú pháp**. Tên tệp vốn chỉ là metadata có thể trở thành shell script khi bị nối vào command string; ngay cả khi dùng `argv`, nó vẫn có thể được chương trình hiểu như một option, URI, response file hoặc một path ngoài quyền. Vì thế biện pháp cốt lõi là **không dùng original filename để tạo lệnh hoặc storage path**: cấp opaque file ID, tách display name khỏi server-owned storage key, kiểm quyền user/tenant ở cả API và worker, ưu tiên file/library APIs, và nếu cần process ngoài thì sử dụng executable/flags cố định, arguments có cấu trúc, `--` chỉ khi được hỗ trợ cùng sandbox và resource limits. Đánh giá thêm traversal, symlink/TOCTOU, nội dung archive, output paths, child parsers và các consumers sử dụng dữ liệu đã lưu. Xác minh bằng **unit tests của command plan, integration tests với filesystem fixture và authorization tests**, không dựa vào việc tên file trông “sạch” hoặc một biểu thức escape. Khi filename không còn khả năng quyết định cấu trúc lệnh hay phạm vi tệp, ta mới thực sự giữ được ranh giới bảo mật của hệ thống xử lý file.
