# Filename injection

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **filename injection** khi chuỗi tên file không đáng tin được diễn giải như **đường dẫn, lệnh, cú pháp header, HTML hoặc quy tắc truy cập**, thay vì dữ liệu.
- Phân biệt tên hiển thị, basename, filesystem path, URL path, object-storage key và định danh tài nguyên do server cấp.
- Phân tích rủi ro `../`, dấu phân cách đa hệ điều hành, absolute path, Windows reserved names, Unicode, ký tự điều khiển, phần mở rộng giả mạo, symlink, hardlink và race condition.
- Thiết kế upload, download, rename và delete dựa trên **server-generated storage key + metadata display name + backend authorization**, không sử dụng raw filename để xác định vị trí file.
- Tách các kiểu lỗi path traversal, arbitrary file overwrite, archive entry injection (Zip Slip), shell option injection, HTTP header injection, HTML/DOM injection và log/CSV injection.
- Sử dụng API Python, Node.js và Java có cấu trúc, kết hợp validation, exclusive creation và quyền hệ thống tối thiểu.
- Lập test matrix với tên file bất thường, hai hệ điều hành, symlink, archive extraction, quyền giữa các tenant và kiểm thử đầu ra.

Bài thuộc chương **File và path** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu các lỗi injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Với filename injection, ranh giới chính là **dữ liệu tên file → ngữ pháp path/filesystem hoặc parser tiếp theo**. SPECIAL_NOTE được cung cấp rỗng, không có giới hạn bổ sung.

## 1. Tên file từ người dùng không phải quyền chọn vị trí lưu trữ

Một form upload chứa:

~~~text
originalFilename: "Bao cao.pdf"
content: binary data
~~~

Cách triển khai không an toàn:

~~~js
// Sai: client có thể ảnh hưởng filesystem target.
const target = uploadRoot + "/" + req.file.originalname;
await fs.promises.writeFile(target, req.file.buffer);
~~~

Nếu tên file chứa dấu phân cách hoặc giá trị đặc biệt, đường dẫn sau khi normalize/resolve có thể khác điều ứng dụng mong đợi; tên trùng còn có thể ghi đè file.

Thiết kế ưu tiên:

~~~text
Client: originalFilename="Bao cao.pdf"
                  ↓
Server: validate metadata, size, type và quyền
                  ↓
Server: tạo storageId ngẫu nhiên + extension theo policy
                  ↓
Filesystem: privateRoot / storageId.ext
Database: id, ownerId, displayName, storageKey, mimeType, size
                  ↓
Download: tra theo id + authorization; chỉ displayName
          được dùng cho tên file tải về
~~~

**Nguyên tắc:** Tên hiển thị là dữ liệu. **Storage path và quyền** do server quyết định.

## 2. Filename injection là nhóm rủi ro, không chỉ một payload

| Nhóm | Dữ liệu bị hiểu thành | Hậu quả |
| --- | --- | --- |
| **Path traversal** | `..` và dấu phân cách thư mục | Truy cập ngoài root dự kiến |
| **File overwrite** | Tên file trùng hoặc path bị điều khiển | Ghi đè tài nguyên |
| **Symlink / hardlink abuse** | Liên kết filesystem | Truy cập mục tiêu không dự kiến |
| **Race / TOCTOU** | File/path bị đổi giữa check và use | Thao tác trên đối tượng khác |
| **Archive filename injection** | Archive entry path | Ghi file ngoài extraction root |
| **Shell/option injection** | Shell metacharacters hoặc CLI flags | Lệnh/option ngoài ý định |
| **HTTP header injection** | Filename trong `Content-Disposition` | Sai header hoặc download name |
| **HTML/DOM injection** | Tên file trong HTML parser | XSS/HTML injection |
| **Log/CSV injection** | Tên file trong log/spreadsheet | Log forging / formula interpretation |
| **Extension confusion** | Tên đuôi file quyết định content type | Active content hoặc sai chính sách |
| **Name collision** | Tên giống nhau sau normalize/case-fold | Nhầm/ghi đè file |

Các vấn đề trên có thể đồng thời xuất hiện nhưng cần phòng vệ **theo từng sink**. Không được đồng nhất mọi filename injection với code execution.

## 3. Sơ đồ trust boundary

~~~mermaid
flowchart TD
  U["HTTP upload / API / DB / archive / partner"] --> V["Validate metadata, schema, size"]
  V --> M["Display name chỉ làm metadata"]
  V --> K["Server-generated storage ID"]
  K --> P["Trusted private root / controlled path"]
  P --> A["Exclusive write / read / delete + authorization"]
  M --> O{"Tên hiển thị đến đâu?"}
  O -->|"HTTP download"| H["Content-Disposition builder"]
  O -->|"Web UI"| D["textContent / autoescape"]
  O -->|"CLI"| C["No shell, fixed argv + option boundary"]
  O -->|"Log/CSV"| L["Structured log / safe spreadsheet cell"]
  U -. "Không ghép raw" .-> X["Filesystem path hoặc command source"]
  X -. "Rủi ro" .-> A
~~~

Cần hỏi: tên file đến từ ai? Có biến đổi Unicode/URL encoding không? Ai chọn thư mục, owner, extension, tên file tải về? Nếu tên được chuyển sang command/header/HTML/CSV, dữ liệu có được serialize đúng context mới không?

## 4. Phân biệt các loại tên và đường dẫn

| Loại | Ví dụ | Có nên do client quyết định? |
| --- | --- | --- |
| Display name | `Báo cáo quý 4.pdf` | Có thể, nhưng phải validate/escape tại sink |
| Basename | `report.pdf` | Không tự là định danh an toàn |
| Filesystem path | `/srv/app/private/f_abc.pdf` | Không, server quản lý |
| Relative path | `docs/2026/report.pdf` | Chỉ khi feature có policy riêng |
| URL path | `/download/f_abc` | Route server kiểm quyền |
| Object storage key | `tenant/8/f_abc.pdf` | Server tạo và ràng buộc tenant |
| Download filename | `Báo cáo quý 4.pdf` | Metadata, xử lý qua header serializer |

Storage ID không nên thay đổi khi người dùng đổi display name. Object-storage key không giống filesystem path nhưng có thể bị công cụ sync hoặc archive export diễn giải về sau; không trao raw key namespace cho client.

## 5. Dot segments, slash và backslash

Các chuỗi cần test:

~~~text
../../private.txt
..\..\private.txt
./report.txt
a/b.txt
a\b.txt
/var/tmp/report.txt
C:\Temp\report.txt
\\server\share\report.txt
~~~

Trên Unix-like, `/` là path separator; trên Windows nhiều API còn hiểu `\` và cú pháp drive/UNC. Một tên trông vô hại trên hệ điều hành hiện tại có thể thành path khi chuyển sang worker/host khác.

Nếu input cần là **một filename**, nên **từ chối slash và backslash** thay vì âm thầm lấy basename và ghi vào filesystem. Với trường hợp cần một relative path, phải thiết kế schema path segments, containment, symlink handling và authorization riêng.

Không thể chỉ chặn `../` bằng substring vì còn backslash, encoding, normalization hoặc những cách kết hợp nhiều segment.

## 6. URL path và filesystem path là hai ngôn ngữ

Ví dụ raw/encoded:

~~~text
../private.txt
%2e%2e%2fprivate.txt
%252e%252e%252fprivate.txt
~~~

Một request có thể đi qua browser, CDN, reverse proxy, web router rồi ứng dụng. Các lớp này có thể decode ở thời điểm khác nhau. Nếu kiểm một representation nhưng dùng representation đã decode lần nữa, điều kiện bảo vệ có thể mất tác dụng.

Cần:

1. Xác định request field là URL component hay filename metadata.
2. Parse URL đúng giao thức; không tùy tiện decode nhiều lần.
3. Validate giá trị sau những transform đã định.
4. Không ghép request pathname thành filesystem path.
5. Chỉ cho file ID tra cứu record server-owned.
6. Test toàn bộ proxy/router/handler với encoded separators.

**URL percent-encoding không phải kiểm tra quyền filesystem.**

## 7. Ký tự điều khiển và NUL

Những ký tự cần xét:

~~~text
NUL = \0
CR  = \r
LF  = \n
TAB = \t
DEL = 0x7F
~~~

Nhiều filesystem APIs hiện đại từ chối NUL, nhưng không được coi mọi native binding, framework và downstream serializer có hành vi đồng nhất. CR/LF có thể gây log forging hoặc header injection nếu tên được nối raw. Control characters còn gây khó đọc UI, CSV và CLI output.

Với display filename ngắn, chính sách thường **từ chối control characters**, giới hạn số ký tự/bytes, và xử lý những ký tự không hiển thị hoặc bidi controls theo yêu cầu nghiệp vụ.

## 8. Unicode, case folding và ký tự gây nhầm lẫn

Một tên có thể:

- Được biểu diễn theo Unicode NFC hoặc NFD.
- Trông giống nhau nhưng có bytes khác nhau.
- Trùng nhau trên filesystem case-insensitive nhưng khác nhau trên case-sensitive.
- Có ký tự zero-width hoặc bidi/RTL controls làm đổi thứ tự hiển thị.
- Có confusable characters khiến người dùng nhầm phần mở rộng.
- Bị chuẩn hóa khi chuyển file giữa Linux, macOS, Windows hoặc ZIP tools.

**Không sử dụng display name làm unique resource key.** Có thể normalize NFC cho UI metadata và áp giới hạn rõ, nhưng identity và quyền phải gắn với **opaque server ID**, không dựa trên so sánh tên hiển thị.

## 9. Windows có nhiều tên và ký tự đặc biệt

Những tên có thể được Windows xử lý đặc biệt:

~~~text
CON
PRN
AUX
NUL
COM1
LPT1
~~~

Còn có dấu chấm/khoảng trắng cuối tên, drive letters, UNC paths, dấu hai chấm liên quan alternate data streams trên NTFS, và một số ký tự hạn chế như `< > : " / \ | ? *`.

Không cần cố tự lập một danh sách toàn bộ quy tắc filesystem nếu **storage filename do server sinh theo tập ký tự ASCII hạn chế**. Display name được validate như metadata và kiểm hiển thị/tải về trên các hệ điều hành khách hàng sử dụng.

## 10. Dùng basename không đủ

Ví dụ:

~~~js
// KHÔNG xem basename như xác thực path/permission.
const name = path.basename(req.file.originalname);
~~~

`basename` là thao tác xử lý path theo một platform/grammar. Nó không bảo đảm:

- Tên đã đúng schema hoặc không chứa ký tự điều khiển.
- Tên không là reserved name trên OS khác.
- Tên không trùng người khác.
- Tên không có extension sai loại.
- Owner có quyền ghi file hoặc ghi đè.
- Mọi loại slash/backslash đã được hiểu đồng nhất.

Với upload thông thường, **không dùng client filename để tạo storage path** là cách giảm bề mặt đáng kể hơn việc sanitize basename rồi ghi file.

## 11. So sánh prefix đường dẫn có thể sai

Ví dụ Python:

~~~python
# KHÔNG ĐỦ: /srv/app/uploads_backup cũng có cùng prefix string.
if candidate.startswith("/srv/app/uploads"):
    allow()
~~~

Thay vì so prefix ký tự, khi thực sự phải kiểm containment cần dùng **filesystem-aware path relation** và đánh giá symlink:

~~~python
from pathlib import Path

root = Path("/srv/app/private-uploads").resolve(strict=True)
candidate = (root / "reports" / "x.txt").resolve(strict=False)

if not candidate.is_relative_to(root):
    raise ValueError("Outside allowed root")
~~~

**Giới hạn quan trọng:** Kiểm tra này chỉ là một snapshot; nó **không giải quyết TOCTOU** nếu directory entries có thể bị thay giữa check và open. `resolve(strict=False)` cũng có giới hạn khi đích chưa tồn tại. Với path do attacker kiểm soát, cần directory handles và no-follow/open-at primitives thích hợp với OS.

## 12. path.join không có chức năng cấp quyền

~~~js
// Không an toàn nếu userFilename chưa được kiểm soát.
const destination = path.join(uploadRoot, userFilename);
~~~

`join` xây path hợp lệ, không chứng minh:

- Nó nằm trong đúng root sau normalization.
- Nó không đi qua symlink.
- Nó không ghi đè tên cũ.
- Người gọi có quyền với record/file đích.
- Filename không bị xử lý khác trên OS khác.

**Phương án tốt:** server tạo ID và extension được phê duyệt, chỉ dùng các giá trị server sở hữu để xây path.

## 13. Bản ghi file và storage key nên khác tên hiển thị

Một metadata record:

~~~json
{
  "id": "f_8e8b9a",
  "ownerId": "u_123",
  "displayName": "Báo cáo quý 4.pdf",
  "storageKey": "f/8e8b9a/blob.pdf",
  "mediaType": "application/pdf",
  "size": 102400,
  "state": "ready"
}
~~~

Trong đó ID và storageKey do server cấp; displayName không được dùng làm filesystem target; ownerId và quyền theo backend; mediaType là kết quả kiểm nội dung chứ không tin hoàn toàn Content-Type từ client. Đổi tên hiển thị không buộc đổi physical storage path.

**Ghi nhớ phần nền tảng:** Tách **untrusted display filename** khỏi **server-controlled storage identity**, rồi kiểm từng parser/sink khi dữ liệu được dùng tiếp.

## 14. Validate display filename mà không dùng nó làm storage path

Một chính sách tên hiển thị có thể quy định giá trị phải là string, không rỗng, có giới hạn ký tự/bytes UTF-8, không có `/`, `\`, NUL, CR/LF, tab và control characters; không phải `.` hoặc `..`. Có thể áp Unicode NFC và loại một số bidi controls dễ gây nhầm lẫn.

Ví dụ Node.js:

~~~js
function validateDisplayName(input) {
  if (typeof input !== "string") {
    throw new Error("Filename must be a string");
  }

  const name = input.normalize("NFC");

  if (name.length < 1 || name.length > 160 ||
      Buffer.byteLength(name, "utf8") > 240 ||
      name.trim() !== name ||
      name === "." || name === ".." ||
      /[\/\\\u0000-\u001F\u007F]/u.test(name) ||
      /[\u202A-\u202E\u2066-\u2069]/u.test(name)) {
    throw new Error("Invalid display filename");
  }

  return name;
}
~~~

**Giới hạn:** Đây là validation *metadata*, chưa bao quát tất cả reserved device names, Unicode format characters và rules của Windows. Quy tắc có thể chặt/rộng theo nghiệp vụ. **Tuyệt đối không lấy kết quả đã validate này làm tên vật lý để chọn vị trí ghi file.**

Vì sao? Tên có thể trùng, có thể được filesystem xử lý khác, và authorization vẫn cần theo file record.

## 15. Extension và Content-Type không chứng minh loại nội dung

Một file được đặt tên `report.pdf` không tự chứng minh bytes bên trong là PDF. Tương tự, MIME trong multipart header hoặc request JSON có thể do client kiểm soát.

Một policy upload cần:

1. Allowlist định dạng theo chức năng thực tế.
2. Giới hạn kích thước, thời gian, số file và quota.
3. Kiểm tra bytes/signature/structure bằng công cụ phù hợp loại file.
4. Với PDF, ảnh, Office, archive hoặc nội dung phức tạp, cân nhắc scanner/CDR và parser hardening theo threat model.
5. Không phục vụ nội dung được upload như executable code trên application origin.
6. Server quyết định approved extension từ kết quả đánh giá MIME/content, không lấy raw suffix.
7. Khi hiển thị, phân biệt file chỉ được download với file có thể render.

**Không được coi phép đổi đuôi sang `.txt` hoặc `.pdf` là đã làm file an toàn.** Active content, malware, polyglot files và lỗi parser nằm ở lớp khác với tên file.

## 16. Double extension và nhầm lẫn tên hiển thị

Ví dụ những tên cần kiểm thử:

~~~text
report.pdf.exe
image.jpg.html
report.PDF
report.pdf.
report .pdf
hidden..pdf
~~~

Những ký tự tương tự dấu chấm, case-folding hoặc Unicode bidi controls cũng có thể làm phần mở rộng hiển thị khác dự kiến.

Kiểm MIME/content thực, chỉ cho extension thuộc policy; không chỉ dùng `filename.endsWith(".pdf")`. Nếu định dạng có thể chứa active content, download dưới `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff` và origin cô lập khi phù hợp; các headers này **không thay kiểm quyền/kiểm nội dung**.

## 17. Pipeline upload an toàn theo các trạng thái

~~~text
Authenticate uploader
    ↓
Authorize tenant + quota + hành động
    ↓
Parse multipart/stream trong giới hạn
    ↓
Validate originalName cho mục đích display
    ↓
Content inspection và approved media type
    ↓
Generate storage ID + private storage target
    ↓
Exclusive create / streaming write
    ↓
Check size, hash, scan và hậu xử lý
    ↓
Commit metadata: owner + storage key + status READY
~~~

Nên có trạng thái tạm như `QUARANTINED`/`SCANNING`/`READY` nếu workflow cần. Khi bước ghi, scan hoặc DB commit thất bại, cleanup file tạm và rollback metadata/idempotency thích hợp.

Nếu dùng object storage và pre-signed upload URLs, server phải ràng buộc **key, owner, content constraints, expiration và quyền** trước khi cấp. Không cho client chọn arbitrary key thuộc namespace của tenant khác.

## 18. Python: storage key ngẫu nhiên và tạo file exclusive

Ví dụ sau giả định `content` đã được parse an toàn và `verified_mime` đến từ bước kiểm nội dung **phía server**, không phải giá trị multipart Content-Type do client tự khai báo:

~~~python
from pathlib import Path
from uuid import uuid4

# PRIVATE_ROOT tồn tại, chỉ service tin cậy được sửa thư mục và cha của nó.
PRIVATE_ROOT = Path("/srv/app/private-uploads")

ALLOWED_SUFFIX = {
    "application/pdf": ".pdf",
    "image/png": ".png",
}

def save_verified_upload(content: bytes, verified_mime: str) -> str:
    if not isinstance(content, bytes):
        raise TypeError("Expected bytes")
    if not 1 <= len(content) <= 5 * 1024 * 1024:
        raise ValueError("Invalid upload size")

    suffix = ALLOWED_SUFFIX.get(verified_mime)
    if suffix is None:
        raise ValueError("Unsupported media type")

    storage_id = uuid4().hex
    destination = PRIVATE_ROOT / (storage_id + suffix)

    # xb: chỉ tạo file mới; từ chối nếu đích đã tồn tại.
    with destination.open("xb") as output:
        output.write(content)

    return storage_id
~~~

**Ý nghĩa:** Không có `original_filename` trong phép tạo path; suffix đến từ policy; `xb` không ghi đè đích hiện có. Điều kiện quan trọng là **PRIVATE_ROOT và mọi thư mục cha không bị attacker kiểm soát**. Trong production cần streaming, giới hạn RAM, cleanup khi write một phần, scan/quarantine và metadata transaction; `xb` không thay những bước đó.

## 19. Node.js: dùng random UUID và `wx`

~~~js
const crypto = require("node:crypto");
const path = require("node:path");
const fs = require("node:fs/promises");

const PRIVATE_ROOT = "/srv/app/private-uploads";
const SUFFIX_BY_VERIFIED_MIME = new Map([
  ["application/pdf", ".pdf"],
  ["image/png", ".png"]
]);

async function saveVerifiedBytes(bytes, verifiedMime) {
  if (!Buffer.isBuffer(bytes) ||
      bytes.length < 1 ||
      bytes.length > 5 * 1024 * 1024) {
    throw new Error("Invalid upload bytes");
  }

  const suffix = SUFFIX_BY_VERIFIED_MIME.get(verifiedMime);
  if (!suffix) throw new Error("Unsupported media type");

  const storageId = crypto.randomUUID();
  const filePath = path.join(PRIVATE_ROOT, storageId + suffix);

  await fs.writeFile(filePath, bytes, {
    flag: "wx",
    mode: 0o600
  });

  return { storageId, filePath };
}
~~~

`wx` yêu cầu tạo file mới, từ chối đích đã tồn tại; tên file do server sinh. Các quyền POSIX áp dụng khi môi trường hỗ trợ. Ví dụ dùng buffer để ngắn gọn, không nên dùng cho file lớn; triển khai thực phải stream dưới quota, xử lý lỗi I/O, xóa file lỗi và giữ thư mục private không cho attacker sửa.

`path.join` chỉ an toàn về mặt lựa chọn storage target ở ví dụ này bởi **cả root, UUID và suffix đều do server quản lý**, không phải vì `join` tự chống traversal.

## 20. Java: tạo file tạm trong root được tin cậy

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class UploadStore {
    private final Path privateRoot;

    public UploadStore(Path trustedRoot) {
        this.privateRoot = trustedRoot;
    }

    public Path saveVerified(
        InputStream input,
        String approvedSuffix
    ) throws Exception {
        // approvedSuffix từ allowlist server, không từ user filename.
        Path temp = Files.createTempFile(
            privateRoot, "upload-", approvedSuffix
        );

        try (OutputStream out = Files.newOutputStream(
                 temp, StandardOpenOption.WRITE)) {
            input.transferTo(out);
        }

        return temp;
    }
}
~~~

Đây là minh họa cho việc **không dùng user filename làm physical target**, không phải upload service trọn vẹn: cần streaming byte limit, MIME validation, cleanup, scanner, metadata mapping, quyền thư mục và chính sách permissions trên OS. `Files.createTempFile` cấp tên mới ở root được quản lý; không để attacker chọn `approvedSuffix` hoặc `privateRoot`.

## 21. Symlink: path nhìn đúng nhưng object đích khác

Giả sử thư mục upload có một liên kết:

~~~text
/private-uploads/shared -> /other-location
~~~

Một kiểm tra chuỗi `candidate.startsWith("/private-uploads")` vẫn có thể cho phép thao tác qua liên kết đến vùng khác.

Phòng vệ:

- Root lưu trữ phải là thư mục riêng, service có quyền vừa đủ và người dùng ngoài **không sửa được entries trong cây path**.
- Không đưa raw path/filename vào thao tác file.
- Khi buộc xử lý **thư mục do attacker có quyền sửa**, cần primitive mở tương đối với directory descriptor và kiểm không theo symlink ở **mọi thành phần liên quan**, theo hỗ trợ hệ điều hành.
- Kiểm ảnh hưởng của hardlink, mount points và những bước rename.
- Đảm bảo principal/tenant mapping ở tầng ứng dụng.

**Không cho rằng chỉ thêm `O_NOFOLLOW` là đủ mọi trường hợp.** Trên một số OS flag này liên quan đến final path component; symlink trong các thư mục trung gian và race vẫn cần giải pháp riêng.

## 22. TOCTOU: kiểm tra xong không bảo đảm path không đổi

Một anti-pattern:

~~~python
# Không đủ khi attacker có thể đổi directory entries.
if not target.is_symlink() and target.parent == trusted_root:
    target.write_bytes(data)
~~~

Giữa `is_symlink()` và `write_bytes()` có thể có thao tác thay file/directory. Đây là **Time-of-Check to Time-of-Use (TOCTOU)**.

Hướng giảm rủi ro:

1. Root riêng không cho attacker tạo/sửa link.
2. Storage key chỉ do server sinh.
3. Exclusive create (`xb`, `wx`, `O_CREAT | O_EXCL`) để tránh ghi đè đích đã tồn tại.
4. Khi cần thao tác với untrusted directory tree, dùng directory handles/file descriptors và OS-level path resolution policy, không chỉ check string rồi mở lại.
5. Với cập nhật file có chủ ý, dùng temp file, write/flush và atomic replacement theo policy, kiểm owner và version.
6. Chạy service với quyền OS tối thiểu.

**Exclusive create bảo vệ một phần điều kiện tên trùng**, không tự làm một cây thư mục do attacker quản lý trở nên an toàn.

## 23. Collision, overwrite và race giữa hai upload

Nếu hai người đều upload `report.pdf`, việc dùng display name làm storage name có thể dẫn tới:

- User A ghi đè bytes của user B.
- Record metadata trỏ tới file của owner khác.
- Không rõ version và lịch sử thay đổi.
- Retry làm tạo/ghi lại dữ liệu ngoài ý định.
- Khó xác minh quyền xóa/rename.

Giải pháp:

- Random/opaque storage IDs có uniqueness thích hợp.
- Exclusive create không overwrite ngầm.
- Unique constraints và mapping theo owner/tenant ở database.
- Idempotency keys cho request retry nếu cần, **không dùng filename làm idempotency key**.
- Nếu có tính năng replace file, xác thực record ID, owner và version trước transaction.
- Cleanup trạng thái lỗi, đảm bảo metadata và physical object nhất quán.

Hash content có thể dùng cho deduplication nhưng **không thay authorization** và phải tránh lộ thông tin qua việc deduplicate giữa các tenant không được phép.

## 24. Download, rename, delete phải dùng file ID có phân quyền

Đề xuất API:

~~~http
GET /api/files/f_8e8b9a/download
POST /api/files/f_8e8b9a/rename
DELETE /api/files/f_8e8b9a
~~~

Luồng:

~~~text
Authenticate
    ↓
Tìm file record bằng ID
    ↓
Authorize principal, tenant, ownership, file state
    ↓
Lấy storage key server-owned
    ↓
Thực hiện download / metadata rename / delete
~~~

Không nhận `?path=/srv/.../file` hay raw filesystem path từ client. Ngay cả một ID ngẫu nhiên cũng **không thay backend permission checks**.

Rename nên chỉ đổi **display metadata** nếu người dùng đang đổi tên hiển thị; không bắt buộc đổi key vật lý. Delete phải xử lý dữ liệu, version, backup và audit theo policy.

## 25. Content-Disposition: filename lại đi vào parser khác

Một response download có thể có:

~~~http
Content-Disposition: attachment; filename="report.pdf"
~~~

Không nối raw user value vào header:

~~~js
// KHÔNG NÊN: user filename đi vào HTTP header grammar.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + userFileName + '"'
);
~~~

Quotes, CR/LF, backslash, Unicode và các header parameters có thể cần serialization riêng. Runtime hiện đại thường từ chối raw CR/LF trong headers, nhưng **đừng coi đó là lý do bỏ qua safe header builder**. Với UTF-8, framework có thể sử dụng `filename*` theo cách phù hợp.

Ví dụ Flask với các bước kiểm quyền minh họa:

~~~python
from flask import abort, send_file

def download_file(file_id: str, principal):
    record = repository.lookup(file_id)

    if not record or not permissions.can_download(principal, record):
        abort(404)

    # storage_path chỉ do server tạo và lưu trong record tin cậy.
    return send_file(
        record.storage_path,
        as_attachment=True,
        download_name=record.display_name
    )
~~~

`repository` và `permissions` là pseudocode nghiệp vụ. Vẫn cần record READY, kiểm nội dung, private cache policy, quyền filesystem, header Content-Type và chuẩn hóa display name. **Dùng framework API để tạo header**, không tự serialize giá trị này.

## 26. HTML/DOM/URL dùng filename như dữ liệu, không như cú pháp

Một filename chứa dấu quote hay ký tự giống markup không được đưa raw vào HTML:

~~~js
// KHÔNG AN TOÀN: display name có thể phá HTML context.
list.innerHTML = "<li>" + displayName + "</li>";
~~~

Dùng DOM text APIs:

~~~js
const item = document.createElement("li");
item.textContent = displayName;
list.appendChild(item);
~~~

Nếu tạo link download, dùng server ID qua URL component encoder:

~~~js
const fileId = "f_8e8b9a"; // ID đã theo schema.
const href = new URL(
  "/api/files/" + encodeURIComponent(fileId) + "/download",
  "https://app.example"
);

link.href = href.toString();
link.textContent = displayName;
~~~

**URL encoding không thay HTML output encoding hoặc authorization**. Đừng dùng tên hiển thị như URL path tùy ý. Với HTML server-rendered, sử dụng template autoescape theo context, tên attribute literal và URL policy riêng.

## 27. Filename ở CLI: shell injection khác option injection

Nếu backend chạy một công cụ xử lý file, tên file đi qua một ranh giới mới:

1. **Shell command injection:** raw filename được nối vào shell command source.
2. **Argument/option injection:** tên bắt đầu bằng `-` được chương trình CLI hiểu như một option ngay cả khi không dùng shell.

Không an toàn:

~~~python
import os

# Sai: client input trở thành shell source.
os.system("tool " + user_filename)
~~~

Hướng phù hợp:

~~~python
import subprocess

# storage_path do server quản lý, không phải user filename.
subprocess.run(
    ["tool", "--", str(storage_path)],
    shell=False,
    check=True,
    timeout=30,
)
~~~

`--` là end-of-options marker **chỉ với executable hỗ trợ nó**; không phải công cụ CLI nào cũng chấp nhận. Giới hạn executable/flags, dùng argument array, không shell, có timeout/quota, và nên dùng **storage path tuyệt đối do server sinh**. Ngay cả khi option injection được chặn, vẫn phải kiểm công cụ xử lý **nội dung file** dưới tài khoản ít quyền.

**Kết luận phần triển khai:** Generated storage identity, exclusive create, root được kiểm soát và authorization theo record giúp loại bỏ nhiều đường filename injection trước khi phải xét từng ký tự.

## 28. Filename đi vào log và CSV cũng có thể thành injection

Một giá trị file upload như:

~~~text
originalName = "report.pdf"
~~~

được ghi vào log, CSV, email thông báo hoặc audit record. Tên này **vẫn là dữ liệu không tin cậy** ở mỗi sink.

Ví dụ không an toàn:

~~~js
// KHÔNG NÊN: raw name có newline có thể làm giả dòng log.
logger.info("upload succeeded: " + originalName);

// KHÔNG NÊN: raw name có delimiter/formula prefix ảnh hưởng CSV.
csvRows.push(fileId + "," + originalName);
~~~

Cách tốt hơn:

~~~js
logger.info({
  event: "file.uploaded",
  fileId,
  ownerId,
  displayName
});
~~~

Nhưng **structured logging không tự bảo vệ CSV spreadsheet export**: khi log được xuất CSV, dùng CSV writer cho field boundaries và chính sách **text-cell formula prevention** nếu nhân viên mở file bằng bảng tính. Các tên bắt đầu bằng `=`, `+`, `-`, `@` cần được xem theo importer.

Với thông báo email/HTML, dùng template và output encoding đúng ngữ cảnh; không lấy filename đặt vào HTML/JS source.

## 29. Archive entry name là một filename khác cần kiểm

Một ZIP/TAR có thể chứa:

~~~text
docs/report.pdf
images/cover.png
../outside.txt
/absolute/path.txt
nested/../../other.txt
~~~

Nếu extractor tự lấy **archive entry name** rồi ghép thẳng vào extraction root, một entry có dot segments hoặc absolute path có thể tạo **archive path traversal**, thường được gọi là **Zip Slip**.

Đừng coi archive là đáng tin chỉ vì đuôi `.zip`, hoặc vì người dùng tải từ đối tác. Nội dung entry names vẫn do người tạo archive kiểm soát.

Nguyên tắc:

- Giới hạn số entries, tổng uncompressed size, compression ratio và depth.
- Validate từng entry name trước khi giải nén; không dùng raw path làm output.
- Nếu nghiệp vụ chỉ cần file đơn, **từ chối entry chứa slash/backslash**.
- Nếu cần directory tree, xác định path segments, containment và symlink policy riêng.
- Từ chối symlink/hardlink/special file entries nếu feature không cần.
- Giải nén trong **staging root riêng, mới, private**; không dùng chung một thư mục có thể bị attacker sửa.
- Sau giải nén, kiểm loại file/content và owner trước khi publish.

Thư viện archive có thể có một số biện pháp hạn chế traversal mặc định, nhưng **không nên xem chúng là hợp đồng security đầy đủ** khi xử lý links, collision và resource exhaustion.

## 30. Python: giải nén ZIP dạng flat với tên vật lý do server sinh

Ví dụ sau cố ý chỉ hỗ trợ **flat ZIP**: mỗi entry phải là một filename đơn, không có thư mục con. Đây là lựa chọn nghiệp vụ giúp đơn giản hóa ranh giới path.

~~~python
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile
import stat

MAX_ENTRY_BYTES = 4 * 1024 * 1024
MAX_TOTAL_BYTES = 20 * 1024 * 1024
MAX_ENTRIES = 20

def extract_flat_zip(archive_bytes: bytes, private_staging: Path):
    # private_staging: root mới, private, do server quản lý.
    # Kiểm kích thước archive bytes ở HTTP layer trước lời gọi này.
    saved = []
    total = 0

    with ZipFile(BytesIO(archive_bytes)) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValueError("Too many entries")

        for info in entries:
            if info.is_dir():
                continue

            original = info.filename
            mode = info.external_attr >> 16

            # Dùng policy thật theo hệ điều hành và nghiệp vụ.
            if (not original or original in (".", "..") or
                "/" in original or "\\" in original or
                any(ord(c) < 32 for c in original) or
                stat.S_ISLNK(mode)):
                raise ValueError("Invalid archive entry")

            if info.file_size > MAX_ENTRY_BYTES:
                raise ValueError("Entry too large")

            storage_id = uuid4().hex
            destination = private_staging / (storage_id + ".bin")
            written = 0

            with archive.open(info) as source:
                with destination.open("xb") as output:
                    while True:
                        chunk = source.read(64 * 1024)
                        if not chunk:
                            break
                        written += len(chunk)
                        total += len(chunk)
                        if (written > MAX_ENTRY_BYTES or
                            total > MAX_TOTAL_BYTES):
                            raise ValueError("Extraction quota exceeded")
                        output.write(chunk)

            saved.append((storage_id, original, written))

    return saved
~~~

**Giới hạn thực tế:** Ví dụ không bao gồm cleanup toàn bộ staging khi lỗi, ZIP parser hardening, compressed-size/ratio policies, scanner, file type validation, duplicate/collision policy của display names hay nested directories. Triển khai production phải thêm các bước này. Điểm chính là **entry name chỉ thành metadata**, trong khi physical output name được server sinh độc lập và ghi trong private staging.

Nếu cần giữ cây thư mục ZIP, phải có một thiết kế phức tạp hơn cho directory descriptors, symlink policy, path traversal và quota.

## 31. Object storage keys cũng cần namespace và quyền

Với object storage, key có thể là:

~~~text
tenant-7/uploads/9af2/blob.pdf
~~~

Dấu `/` trong object key thường chỉ là một phần tên theo cách dịch vụ trình bày prefix, **không nhất thiết là filesystem path**. Tuy nhiên:

- Nếu client được chọn key, họ có thể ghi đè object khác nếu quyền/SDK cho phép.
- Một tool đồng bộ keys xuống đĩa có thể diễn giải dấu phân cách và dot segments.
- Một URL download hoặc archive generator có thể đưa key qua parser khác.
- Các lỗi auth giữa tenant có thể khiến truy cập sai record/object.

Cần giữ quy tắc:

1. Backend tạo key dưới namespace của owner/tenant.
2. Không cho user chọn arbitrary key.
3. Server xác thực upload/download/delete theo record và action.
4. Signed URLs ràng buộc key, method, time và ràng buộc content khi hỗ trợ.
5. Không coi object key đủ ngẫu nhiên là thay thế cho authorization.
6. Công cụ sync/restore phải kiểm path containment độc lập.

## 32. File upload từ remote URL hoặc tên trong HTTP response

Một chức năng “import file từ URL” có thể nhận:

~~~text
sourceUrl = https://partner.example/files/export
suggestedFilename = "report.pdf"
~~~

Tên gợi ý có thể đến từ URL path, `Content-Disposition` của server ngoài hoặc metadata API. **Không tin nó chỉ vì được server khác cung cấp.**

Các lớp bảo vệ khác nhau:

- **Network fetch:** kiểm scheme/host/IP, redirects và SSRF policy.
- **Response:** giới hạn bytes, media type, timeout, download quota.
- **Filename:** chỉ là metadata sau validation.
- **Storage:** key do server sinh, private directory/bucket.
- **Display/download:** serialize theo HTML/header context.
- **Authorization:** user được import và truy cập file nào?

Nếu backend chỉ làm `filename = url.pathname.split("/").pop()`, đây không phải bằng chứng file an toàn, có kiểu đúng hoặc có quyền để lưu/trả cho người dùng.

## 33. File rename và move là thao tác quyền cao

Một API như:

~~~http
PATCH /api/files/f_123
Content-Type: application/json

{"displayName":"Báo cáo mới.pdf"}
~~~

nên thay đổi **display metadata**, không biến đổi physical storage path theo raw input.

Nếu cần đổi physical path vì lý do kỹ thuật:

- Server phải tự chọn destination namespace.
- Kiểm file ID, owner, tenant và version.
- Không cho overwrite mặc định.
- Dùng atomic rename/replace theo đúng semantics OS khi cần và đã đánh giá race.
- Giữ metadata/bytes nhất quán trong trường hợp lỗi.
- Không nhận `newPath` hay `destinationDirectory` tự do từ client.

Với chức năng copy/move giữa thư mục do người dùng quản lý trong sản phẩm, directory nên là **resource ID có ACL**, không phải một filesystem path chuỗi.

## 34. Filename trong công cụ xử lý ảnh, PDF và tài liệu

Khi dùng image transformer, PDF renderer hoặc antivirus/scanner, nhiều chương trình nhận filename như một đối số. Những lỗi có thể xảy ra:

- Tên bắt đầu `-` được hiểu như CLI option.
- Tên có shell metacharacters bị parse nếu code dùng shell.
- Tệp nội dung độc hại khai thác lỗi decoder/parser.
- Công cụ ghi output theo tên do user chọn.
- Race giữa upload, scan và publish.
- Worker chạy với quyền filesystem/network quá rộng.

Thiết kế:

~~~text
File ID → trusted metadata → trusted private storage path
   ↓
Fixed executable + fixed argv + safe option boundary
   ↓
Worker container/sandbox theo threat model
   ↓
Output ID/path cũng do server tạo
   ↓
Validate result + update state
~~~

Một tool gọi bằng argv array và `shell=False` giảm shell injection; vẫn cần **argument/option validation** và content parser isolation. Không trao raw filename cho công cụ dưới tài khoản có quyền cao.

## 35. File name giống script hoặc formula không phải lý do duy nhất để chặn

Một tên như:

~~~text
=1+2.txt
report; draft.pdf
my file (final).pdf
--help.txt
~~~

không tự nguy hiểm ở mọi chỗ:

- Trong DB string, chỉ là dữ liệu.
- Trong UI `textContent`, vẫn là text.
- Trong CSV được mở bằng spreadsheet, tên bắt đầu `=` có thể thành formula.
- Trong CLI positional argv, tên bắt đầu `--` có thể là option nếu tool không có boundary.
- Trong shell command string, một số dấu có thể trở thành cú pháp.
- Trong filesystem path do server tạo, display name có thể **không bao giờ xuất hiện**.

**Đánh giá theo sink**, không dùng một regex “cấm mọi ký tự lạ” để thay thiết kế ranh giới. Khi nghiệp vụ cho phép các tên giàu Unicode hoặc dấu câu, ưu tiên giữ chúng trong metadata và dùng typed/serialized output theo ngữ cảnh.

## 36. Kiểm thử unit: display-name policy

Với Node.js `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("chấp nhận tên hiển thị hợp lệ", () => {
  assert.equal(
    validateDisplayName("Báo cáo quý 4.pdf"),
    "Báo cáo quý 4.pdf"
  );
});

test("từ chối separators, controls và dot segments", () => {
  const invalid = [
    "../private.txt",
    "dir/report.pdf",
    "dir\\report.pdf",
    "a\nb.txt",
    "a\rb.txt",
    "a\tb.txt",
    ".",
    "..",
    "  report.pdf",
    "report.pdf  ",
    "\u202Ereport.pdf"
  ];

  for (const name of invalid) {
    assert.throws(() => validateDisplayName(name));
  }
});

test("từ chối kiểu sai và tên quá dài", () => {
  for (const value of [null, 42, {}, []]) {
    assert.throws(() => validateDisplayName(value));
  }

  assert.throws(() => validateDisplayName("a".repeat(500)));
});
~~~

Unit test này kiểm **policy minh họa**, không chứng minh tất cả tên file an toàn trên mọi OS hoặc rằng storage/write là an toàn. Test về Windows reserved names cần một policy/validator bổ sung nếu sản phẩm bắt buộc tương thích.

## 37. Filesystem integration test: overwrite và owner isolation

Trong một test root private tạm thời do test harness tạo:

1. Upload hai file có cùng display name từ hai người khác nhau.
2. Xác minh storage key khác nhau, bytes không bị ghi đè.
3. Xác minh không có file nào được tạo theo raw original filename.
4. Từ chối input path separators và tên rỗng/control characters.
5. Kiểm request retry không overwrite nếu không có replace workflow.
6. Thử collision của generated IDs bằng stub deterministic; exclusive create phải fail an toàn.
7. Verify file permissions theo OS hỗ trợ.
8. Kiểm metadata owner và storage record, không chỉ bytes tồn tại.
9. Test partial upload, quota, scan failed và cleanup.
10. Nếu OS cho phép, test symlink và directory mutation trong môi trường cô lập.

**Không thử dùng root hệ thống hoặc file quan trọng làm “đích khai thác”.** Dùng sandbox/test fixtures được cấp phép, không mở file ngoài test directory.

## 38. HTTP integration test: upload, download và headers

Các case nên kiểm:

- Upload có tên bình thường, Unicode, quotes, dấu phẩy và ký tự angle brackets.
- Upload có slash/backslash, CR/LF, NUL, tên quá dài.
- File ngoài allowed MIME/extension policy bị từ chối.
- Sau upload, file được lưu theo generated storage ID.
- Download thành công chỉ khi principal có quyền.
- Một tenant khác không được đoán ID rồi tải file.
- `Content-Disposition` được framework serialize đúng, không xuất hiện header do filename tạo.
- URL download dùng ID, không lấy raw display name.
- `Content-Type`, `nosniff`, cache/private policy phù hợp.
- Thử click/open trong browser: display name là text, không tạo DOM markup.
- Nếu rename display metadata, storage key và owner không đổi.
- Delete xử lý đúng ACL và không cho path tùy ý.

Một test trả 200 không đủ; phải kiểm **header bytes/semantics, resource records, filesystem state và authorization**.

## 39. Ma trận kiểm thử Filename injection

| Nhóm | Input/tình huống | Kỳ vọng |
| --- | --- | --- |
| Path traversal | `../private.txt` | Không ảnh hưởng path lưu trữ |
| Windows separators | `..\\private.txt` | Không được hiểu thành thư mục |
| Absolute path | `/tmp/x.txt` hoặc `C:\\Temp\\x` | Không thành output target |
| UNC | `\\\\server\\share\\x` | Không truy cập network path |
| URL encoding | `%2e%2e%2f` | Không bypass sau decode |
| Double decoding | `%252e%252e%252f` | Không đổi resource target |
| Dấu phân cách | `/`, `\\` trong tên | Từ chối theo filename schema |
| Control characters | NUL, CR, LF, TAB | Từ chối/serialize đúng |
| Windows device names | `CON`, `NUL`, `COM1` | Xử lý theo policy platform |
| Unicode | NFC/NFD, zero-width, bidi | Không đổi identity/hiển thị gây nhầm |
| Case collision | `Report.pdf` / `report.pdf` | Không ghi đè |
| Tên trùng | Hai user upload `report.pdf` | Storage IDs khác, owner isolation |
| Double extension | `report.pdf.exe` | Content/extension policy kiểm đúng |
| MIME spoof | `.pdf` nhưng bytes khác | Không tin tên/Content-Type client |
| Symlink | Entry liên kết tới ngoài root | Không theo link ngoài policy |
| TOCTOU | Directory/file đổi giữa check/use | Không thao tác sai object |
| ZIP entry | `../outside.txt` | Không ghi ngoài extraction root |
| ZIP bomb | Entry count/size/ratio bất thường | Giới hạn resource |
| Shell | Filename chứa shell syntax | Không tạo command source |
| CLI option | Tên bắt đầu `--` | Không được coi là option |
| HTTP header | Quote/Unicode/CRLF trong name | Content-Disposition an toàn |
| HTML | Tên giống markup | Chỉ hiển thị text |
| CSV | Tên bắt đầu `=1+2` | Không tự thành spreadsheet formula |
| Tenant A/B | A đọc/xóa file B | Backend từ chối |
| Cleanup | Upload/scan thất bại | Không còn file tạm mồ côi |
| Download | Rename nhưng ID không đổi | Lấy đúng bytes/owner |

## 40. Anti-pattern thường gặp

| Anti-pattern | Vì sao không đủ/an toàn |
| --- | --- |
| `uploadRoot + "/" + originalName` | Client ảnh hưởng vị trí ghi |
| `path.join(root, userFilename)` | Join không kiểm containment/quyền |
| `basename(input)` rồi ghi | Basename không xử lý collision, encoding, quyền |
| `candidate.startsWith(root)` | Dễ nhầm thư mục có cùng prefix |
| Chỉ loại `../` | Bỏ backslash, decoding và symlink |
| Kiểm `is_symlink()` rồi ghi | Có thể race giữa check/use |
| `writeFile` mặc định | Có thể overwrite khi tên trùng |
| Tin extension `.pdf` | Không kiểm bytes/media type |
| Tin Content-Type từ browser | Client có thể khai báo sai |
| Đổi filename rồi đổi storage path | Tạo thêm race/quyền không cần thiết |
| Download theo raw path query | Client chọn filesystem target |
| Header `filename="` + name | Header context không được serialize |
| `innerHTML` + filename | XSS/HTML injection |
| `os.system("tool " + filename)` | Shell injection |
| Argv an toàn nhưng user name bắt đầu `-` | Có thể option injection |
| Giải nén ZIP bằng raw entry paths | Archive traversal/Zip Slip |
| Chỉ test happy path trên Linux | Bỏ Windows/Unicode/proxy/browser |
| Tin storage ID là đủ | Vẫn phải kiểm owner/tenant/action |

## 41. Các tình huống tự phân tích

**A — Upload có đường dẫn cha.** Client gửi `../private.txt` làm original filename.

*Phân tích:* Không dùng nó cho storage path. Dùng server-generated key và từ chối separators/dot segments ở display metadata nếu policy yêu cầu.

**B — Hai file cùng tên.** Hai tài khoản upload `report.pdf`.

*Phân tích:* Đây là collision, có thể ghi đè hoặc nhầm owner. Storage IDs và exclusive creation độc lập với display name.

**C — Chỉ dùng basename.** Ứng dụng gọi `path.basename` rồi cho phép ghi đè.

*Phân tích:* Basename không kiểm quyền, uniqueness, reserved names hay symlink; không đủ.

**D — MIME khai PDF nhưng bytes khác.** Server tin đuôi `.pdf`.

*Phân tích:* Filename không chứng minh loại nội dung. Kiểm bytes/content + allowlist và cách render.

**E — Symlink dưới upload root.** Path nằm trong root về mặt chuỗi.

*Phân tích:* Filesystem có thể theo symlink ra ngoài. Dùng private root và OS-level containment primitives khi cần.

**F — Một archive chứa `../outside.txt`.** Worker giải nén mọi entry path.

*Phân tích:* Zip Slip. Dùng staging private, kiểm entry path hoặc lưu từng entry bằng generated storage name.

**G — Filename bắt đầu `--help`.** Backend gọi CLI dù không dùng shell.

*Phân tích:* Có thể là option injection. Dùng end-of-options nếu hỗ trợ, argv cố định, storage path tuyệt đối và policy của executable.

**H — Tên file chứa HTML.** Giao diện render bằng `innerHTML`.

*Phân tích:* Đây là HTML injection ở sink hiển thị. Dùng `textContent`/autoescape.

**I — Tên file chứa CR/LF.** Backend nối nó vào download header.

*Phân tích:* Header injection risk tùy runtime. Validate metadata và dùng `Content-Disposition` builder.

**J — Rename nhận path đầy đủ.** Client yêu cầu chuyển file sang thư mục tenant khác.

*Phân tích:* Rename cần resource ID và quyền; không nhận arbitrary filesystem path.

**K — Log xuất CSV có tên `=1+2.txt`.** Nhân viên mở bằng spreadsheet.

*Phân tích:* Đây là spreadsheet formula risk ở downstream. CSV quoting và text-cell policy là hai kiểm soát riêng.

**L — File từ object storage được sync xuống Windows.** Key chứa dấu slash, reserved name hoặc dot segments.

*Phân tích:* Object key không tự là path; tool sync cần mapping, generated IDs và policy khi tạo filesystem path.

## 42. Checklist thiết kế và code review

- [ ] Xác định mọi nguồn filename: multipart, JSON, DB, partner, ZIP/TAR, remote response, AI.
- [ ] Filename gốc chỉ là **metadata**, không được chọn physical storage path.
- [ ] Storage ID/key do server sinh với uniqueness đủ dùng.
- [ ] Validate display name theo schema: type, length, UTF-8 bytes, separators, control chars, Unicode policy.
- [ ] Đã xét Windows reserved names, colon/ADS, UNC, trailing dots/spaces nếu cần hỗ trợ đa OS.
- [ ] Đã xét case folding, Unicode normalization, bidi/zero-width và tên gần giống nhau.
- [ ] Không dựa vào `basename`, regex chặn `../` hoặc prefix string để chứng minh an toàn.
- [ ] Không decode/normalize thêm sau validation mà không kiểm lại semantics.
- [ ] MIME/content type thực được đánh giá theo allowlist; không tin extension/Content-Type client.
- [ ] File được ghi trong private non-executable storage/quarantine theo policy.
- [ ] Thư mục và các path components tin cậy không cho attacker thay symlink.
- [ ] Tạo file exclusive; không overwrite ngầm khi tên trùng hoặc retry.
- [ ] Đã phân tích symlink/hardlink/TOCTOU, đường ghi và replace/rename.
- [ ] Khi cần archive extraction, kiểm từng entry path, link, depth, size, count và zip bombs.
- [ ] Object storage keys/presigned URLs có owner/tenant namespace và quyền.
- [ ] Download/rename/delete dựa vào file ID + backend authorization.
- [ ] Tránh raw filename trong shell command; executable/argv/flags được kiểm soát.
- [ ] Nếu CLI hỗ trợ, dùng `--` trước positional filename; hiểu hạn chế.
- [ ] Download filename đi qua framework header serializer; không tự nối `Content-Disposition`.
- [ ] HTML/DOM hiển thị filename như text, không dùng `innerHTML`.
- [ ] Log có cấu trúc và CSV export có field quoting/formula policy theo sink.
- [ ] Content-Disposition, Content-Type, cache/privacy headers và download flow được test.
- [ ] Có giới hạn bytes, quota, timeouts, số file và cleanup/rollback.
- [ ] Có unit test filename schema và integration test filesystem/proxy/browser.
- [ ] Có test quyền giữa tenant, duplicate names, symlink, archive và trạng thái lỗi.
- [ ] Khi thay OS, storage backend, archive/library hoặc download framework, chạy regression tests.

## 43. Ghi nhớ

- **Filename injection** xảy ra khi **tên file không tin cậy bị diễn giải như cú pháp hoặc quyền thao tác**, thay vì chỉ là metadata: path traversal, file overwrite, CLI options, header, HTML, log hay CSV.
- **Tách display name khỏi storage identity** là biện pháp nền tảng. Server tạo storage key/ID; backend cấp quyền theo resource record, principal và tenant.
- **Validation chỉ là một lớp**: separator/Unicode/extension checks không thay filesystem permissions, no-follow policy, exclusive creation hoặc authorization.
- **Symlink và TOCTOU** cho thấy path containment theo chuỗi hoặc check-then-open không đủ khi các directory entries bị attacker điều khiển.
- **Một filename đi qua nhiều parser**: filesystem, archive, shell, HTTP header, HTML, URL, CSV. Mỗi sink cần API và encoding phù hợp.
- **Kiểm MIME/content và giới hạn tài nguyên** độc lập với kiểm tên; file có đuôi lành tính vẫn có thể chứa nội dung nguy hiểm.
- Phòng vệ hiệu quả kết hợp **server-generated names + private storage + safe file APIs + strict ownership + contextual output handling + kiểm thử end-to-end**.
