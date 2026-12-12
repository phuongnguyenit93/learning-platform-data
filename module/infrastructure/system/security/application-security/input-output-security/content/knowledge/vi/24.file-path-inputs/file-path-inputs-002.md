# Path traversal và path canonicalization

Ứng dụng thường nhận một tên file, đường dẫn tương đối hoặc mã tài nguyên từ request để đọc, ghi, tải xuống, giải nén hay xóa file. Nếu ghép trực tiếp dữ liệu đó vào thư mục gốc, người dùng có thể tìm cách điều hướng ra ngoài vùng được phép bằng các thành phần như dấu chấm kép, dấu phân cách được mã hóa, đường dẫn tuyệt đối hoặc liên kết tượng trưng. Đây là nhóm lỗi path traversal.

Path canonicalization đưa đường dẫn về cách biểu diễn mà hệ điều hành hoặc thư viện filesystem thực sự sử dụng. Việc kiểm tra phải diễn ra trên đúng biểu diễn sẽ được mở, đồng thời phải tính đến khác biệt giữa URL decoding, Unicode, dấu phân cách, filesystem và symbolic link. Một phép kiểm tra chuỗi đơn giản thường không đủ.

Bài học này thuộc phạm vi kiểm soát dữ liệu đường dẫn và tên file không tin cậy. Mục tiêu là giới hạn mọi thao tác file trong vùng được phép, xử lý canonicalization nhất quán và ngăn việc kiểm tra một đường dẫn nhưng cuối cùng lại mở một tài nguyên khác.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích path traversal và các cách đường dẫn có thể thoát khỏi thư mục gốc.
- Phân biệt đường dẫn logic, đường dẫn tuyệt đối, đường dẫn đã resolve và đường dẫn canonical.
- Xác định thứ tự decode, normalize, validate và resolve phù hợp.
- Dùng API path của nền tảng thay vì nối chuỗi đường dẫn thủ công.
- Kiểm tra containment bằng quan hệ đường dẫn, không dựa vào prefix string.
- Nhận diện rủi ro từ symlink, reparse point, hard link và TOCTOU.
- Bảo vệ các luồng upload, download, preview, archive extraction và static file serving.
- Thiết kế test cho nhiều hệ điều hành, encoding và filesystem.
- Ưu tiên storage identifier do server tạo thay cho đường dẫn do client điều khiển.

## 1. Path traversal là gì?

Path traversal xảy ra khi dữ liệu đầu vào làm ứng dụng truy cập một đường dẫn nằm ngoài vùng tài nguyên mà thao tác được phép sử dụng. Kẻ tấn công thường thay đổi một tham số file hoặc path để thoát khỏi thư mục gốc dự kiến.

Ví dụ ứng dụng chỉ định đọc file trong thư mục báo cáo:

~~~ts
const filePath = path.join(reportDirectory, request.query.file);
const data = await fs.readFile(filePath);
~~~

Nếu file parameter chứa thành phần điều hướng lên thư mục cha, kết quả có thể trỏ ra ngoài reportDirectory. Ứng dụng có thể vô tình đọc file cấu hình, secret, dữ liệu người dùng khác hoặc file hệ thống mà process có quyền truy cập.

### 1.1 Các dạng đường dẫn thường gặp

| Dạng đầu vào | Ý nghĩa | Rủi ro |
|---|---|---|
| ../secret.txt | Đi lên thư mục cha | Thoát khỏi thư mục gốc |
| ..\\secret.txt | Dấu phân cách kiểu Windows | Bypass kiểm tra chỉ tìm slash |
| %2e%2e%2fsecret.txt | Dot và slash được URL-encode | Bypass nếu decode ở tầng sau |
| %252e%252e%252fsecret.txt | Dạng encode nhiều lớp | Bypass khi decode lặp |
| /etc/passwd | Đường dẫn tuyệt đối kiểu POSIX | Bỏ qua root khi resolve |
| C:\\Windows\\... | Đường dẫn tuyệt đối kiểu Windows | Truy cập volume khác |
| \\\\server\\share\\file | UNC path | Truy cập share mạng |
| C:relative.txt | Drive-relative path | Có thể phụ thuộc working directory của drive |
| folder\\..\\secret.txt | Thành phần điều hướng trộn dấu phân cách | Khác biệt giữa nền tảng |
| link/file.txt | Đi qua symbolic link | Thoát root dù chuỗi trông nằm trong root |

Các ví dụ này mô tả lớp đầu vào cần xem xét; hành vi cụ thể phụ thuộc runtime, thư viện và hệ điều hành. Không nên dựa vào một payload duy nhất để đánh giá khả năng chống traversal.

### 1.2 Path traversal có thể xảy ra ở thao tác nào?

- Đọc file theo tên hoặc path từ request.
- Tải file đính kèm hoặc báo cáo.
- Ghi file upload vào storage.
- Xóa hoặc đổi tên file.
- Tạo preview hoặc thumbnail.
- Giải nén ZIP/TAR.
- Nạp template, cấu hình hoặc plugin.
- Phục vụ static file.
- Xử lý đường dẫn từ message queue hoặc hệ thống tích hợp.
- Gọi công cụ chuyển đổi tài liệu có nhận path.

Bất kỳ thao tác nào kết hợp dữ liệu không tin cậy với filesystem đều cần kiểm tra ranh giới.

## 2. Đường dẫn logic và đường dẫn filesystem

Không phải mọi chuỗi giống đường dẫn đều là đường dẫn filesystem. Một API có thể nhận một định danh logic như report/2026/summary, trong khi storage backend dùng object key hoặc ID nội bộ.

Cần phân biệt:

- **Logical path:** định dạng do API công bố, có thể chỉ gồm các segment hợp lệ.
- **Relative path:** đường dẫn tương đối với một thư mục gốc.
- **Absolute path:** đường dẫn bắt đầu từ root hoặc volume cụ thể.
- **Resolved path:** kết quả sau khi ghép và xử lý thành phần đường dẫn.
- **Canonical/real path:** đường dẫn được filesystem hoặc API realpath trả về sau khi xử lý symlink và alias theo nền tảng.
- **Storage key:** định danh nội bộ không nhất thiết là path mà client có thể chọn.

Nếu sản phẩm chỉ cần người dùng chọn một file đã upload, hãy nhận file ID và tra cứu metadata trong database. Không cần cho client gửi đường dẫn vật lý.

Ví dụ:

~~~ts
const file = await fileRepository.findById(request.params.fileId);

if (!file || file.ownerId !== authenticatedUser.id) {
  throw new NotFoundError();
}

return storage.read(file.storageKey);
~~~

Ở đây client chọn một tài nguyên qua ID; server quyết định storage key sau khi xác thực và kiểm tra quyền. ID vẫn phải được kiểm tra quyền truy cập, nhưng không trực tiếp điều khiển cấu trúc filesystem.

## 3. Canonicalization là gì?

Canonicalization là đưa một giá trị có nhiều cách biểu diễn về dạng chuẩn theo một quy tắc xác định. Với đường dẫn, quá trình này có thể xử lý dấu phân cách, thành phần dấu chấm, đường dẫn tương đối, ký tự mã hóa và symbolic link.

Ví dụ hai đường dẫn có thể trỏ tới cùng vị trí sau khi resolve:

~~~text
/reports/2026/../2026/summary.pdf
/reports/2026/summary.pdf
~~~

Tuy nhiên, canonicalization không đồng nghĩa với việc mọi chuỗi nhìn giống nhau đều giống nhau trên mọi filesystem. Case sensitivity, Unicode normalization, symlink, mount point, junction và reparse point có thể làm thay đổi kết quả.

Mục tiêu không phải là xóa vài chuỗi đáng ngờ. Mục tiêu là xác định chính xác tài nguyên sẽ được truy cập, sau đó chứng minh tài nguyên đó nằm trong vùng được phép.

### 3.1 Các bước cần phân biệt

| Bước | Nhiệm vụ | Ví dụ |
|---|---|---|
| Decode | Chuyển biểu diễn truyền tải thành giá trị ứng dụng | URL percent-encoding |
| Unicode normalization | Chuẩn hóa code point theo policy | NFC khi phù hợp |
| Separator policy | Xác định dấu phân cách được phép | Chỉ chấp nhận slash trong logical path |
| Segment validation | Kiểm tra từng thành phần | Từ chối segment rỗng, dot hoặc dot-dot |
| Path resolution | Ghép với root và xử lý dot segment | path.resolve |
| Filesystem canonicalization | Xác định đích sau symlink/alias | realpath hoặc handle-based resolution |
| Containment check | Xác nhận đích nằm trong root được phép | path.relative hoặc API tương đương |
| Secure open | Mở đúng đối tượng đã kiểm tra | dirfd/openat, no-follow hoặc API nền tảng |

Không phải mọi ứng dụng đều cần tự thực hiện từng bước. Nhưng phải biết framework đã decode hoặc resolve ở đâu và không lặp lại cùng một bước theo cách khác nhau.

## 4. Thứ tự decode và kiểm tra

Một lỗi thường gặp là validator kiểm tra chuỗi trước khi một tầng khác decode nó. Ví dụ, middleware kiểm tra không có ../, nhưng router hoặc storage adapter lại decode percent-encoding sau đó.

Quy tắc:

1. Xác định giao thức và tầng chịu trách nhiệm decode.
2. Decode đúng một lần theo hợp đồng của giao thức.
3. Từ chối encoding sai hoặc biểu diễn mơ hồ.
4. Chuẩn hóa Unicode và separator theo policy của trường.
5. Kiểm tra từng segment và loại đường dẫn.
6. Resolve bằng API path của nền tảng.
7. Kiểm tra containment trên kết quả resolve/canonical.
8. Mở tài nguyên bằng cơ chế giảm race condition.

### 4.1 Tránh decode nhiều lần

Ví dụ một chuỗi có thể chứa dấu phần trăm được encode:

~~~text
%252e%252e%252fprivate.txt
~~~

Sau một lần decode, nó có thể trở thành:

~~~text
%2e%2e%2fprivate.txt
~~~

Nếu tầng tiếp theo decode lần nữa, nó trở thành một dạng chứa dot segment và slash. Nếu validator chỉ kiểm tra sau lần decode đầu, tầng sau có thể tạo ra đường dẫn khác.

Không gọi decodeURIComponent lặp lại cho tới khi chuỗi không còn dấu phần trăm. Xác định một ranh giới decode duy nhất. Nếu dữ liệu đã được framework decode trước khi handler nhận, không decode thêm trừ khi hợp đồng đầu vào nói rõ một lớp encoding khác.

Nếu percent-encoding sai định dạng, từ chối request thay vì cố sửa chuỗi theo cách khác nhau giữa các tầng.

### 4.2 Separator encoded và backslash

Một số tầng xử lý slash và backslash khác nhau. Reverse proxy có thể giữ encoded slash, router có thể decode, còn ứng dụng có thể dùng path API của Windows hoặc POSIX.

Cần quy định rõ:

- Logical path có cho phép slash hay không?
- Backslash có bị từ chối trên mọi nền tảng hay được coi là separator?
- Encoded slash/backslash có bị từ chối tại edge không?
- Có cho phép separator bên trong một segment không?
- Có tầng nào normalize separator trước validator không?

Nếu API chỉ cần tên file đơn lẻ, không nhận path separator. Nếu API cần đường dẫn tương đối, parse thành segment rồi xác thực từng segment.

## 5. Dùng path API thay vì nối chuỗi

Không tạo path bằng nối chuỗi:

~~~ts
const target = root + "/" + userInput;
~~~

Cách này có thể sai khi root đã có separator, input là absolute path hoặc có dấu phân cách khác. Dùng path API của runtime để resolve theo nền tảng.

Ví dụ:

~~~ts
import path from "node:path";

const candidate = path.resolve(rootDirectory, relativePath);
~~~

path.resolve xử lý thành phần đường dẫn và trả về absolute path. Tuy nhiên, nó không tự bảo đảm candidate nằm trong rootDirectory. Nếu relativePath là absolute path, kết quả có thể bỏ qua root. Vì vậy phải kiểm tra containment sau resolve.

### 5.1 Không dùng startsWith(root) để kiểm tra containment

Kiểm tra sau là không đủ:

~~~ts
if (!candidate.startsWith(rootDirectory)) {
  throw new Error("Outside root");
}
~~~

Giả sử root là /srv/app/files và candidate là /srv/app/files-backup/secret.txt. Chuỗi candidate vẫn bắt đầu bằng root, nhưng thực tế nó nằm ở sibling directory.

Dùng path.relative để xác định quan hệ đường dẫn:

~~~ts
function isStrictlyInside(root: string, target: string): boolean {
  const relative = path.relative(root, target);

  return (
    relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative)
  );
}
~~~

Hàm này kiểm tra quan hệ lexical giữa hai đường dẫn đã được resolve theo cùng nền tảng. Nó không xử lý symlink và không thay thế filesystem canonicalization.

Nếu cho phép chính thư mục root làm đích, cần một policy riêng. Với thao tác đọc file, thường phải yêu cầu target là file nằm bên trong root chứ không phải chính root.

### 5.2 Ví dụ kiểm tra lexical containment

~~~ts
import path from "node:path";

function resolveUnderRoot(rootInput: string, userPath: string): string {
  if (
    typeof userPath !== "string" ||
    userPath.length === 0 ||
    userPath.includes("\0")
  ) {
    throw new Error("Invalid path");
  }

  const root = path.resolve(rootInput);
  const candidate = path.resolve(root, userPath);
  const relative = path.relative(root, candidate);

  const inside =
    relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);

  if (!inside) {
    throw new Error("Path is outside the permitted directory");
  }

  return candidate;
}
~~~

Đây chỉ là ví dụ kiểm tra lexical containment cho một đường dẫn đã được nhận theo đúng contract. Nó chưa kiểm tra symlink, reparse point, race condition, quyền truy cập hay khác biệt Unicode/case của filesystem. Không dùng riêng hàm này làm bảo đảm cuối cùng cho môi trường có đối thủ có thể thay đổi filesystem.

## 6. Kiểm tra segment trước khi resolve

Nếu API nhận logical path theo dạng danh sách segment, có thể giới hạn từng segment trước khi ghép:

~~~ts
function validatePathSegments(segments: unknown): string[] {
  if (
    !Array.isArray(segments) ||
    segments.length === 0 ||
    segments.length > 20
  ) {
    throw new Error("Invalid path segments");
  }

  return segments.map((segment) => {
    if (
      typeof segment !== "string" ||
      segment.length === 0 ||
      segment === "." ||
      segment === ".." ||
      segment.includes("/") ||
      segment.includes("\\") ||
      segment.includes("\0") ||
      segment.includes(":")
    ) {
      throw new Error("Invalid path segment");
    }

    if (/[\u0000-\u001F\u007F]/u.test(segment)) {
      throw new Error("Control characters are not allowed");
    }

    return segment.normalize("NFC");
  });
}
~~~

Ví dụ này thể hiện một policy cho segment logic: không cho segment tự chứa separator, dot segment, NUL, control character hoặc colon. Policy thực tế phải cân nhắc tên hợp lệ theo sản phẩm và filesystem mục tiêu. Không phải mọi trường hợp đều cần cấm colon trên POSIX, nhưng cấm nó có thể giúp một logical path dùng chung an toàn hơn khi chạy trên Windows, nơi colon có thể liên quan tới drive hoặc alternate data stream.

Sau khi validate segment, vẫn phải resolve với root và kiểm tra containment. Segment validation là một lớp bảo vệ bổ sung, không thay thế kiểm tra đường dẫn cuối.

## 7. Khác biệt giữa POSIX và Windows

Một ứng dụng có thể phát triển trên một hệ điều hành nhưng triển khai trên hệ điều hành khác. Quy tắc path không hoàn toàn giống nhau.

| Đặc điểm | POSIX thường gặp | Windows thường gặp |
|---|---|---|
| Separator | Slash / | Backslash phổ biến; slash cũng được một số API chấp nhận |
| Absolute path | Bắt đầu từ / | Có drive như C:\\ hoặc UNC path |
| Case sensitivity | Thường phân biệt hoa/thường | Thường không phân biệt trên filesystem mặc định, nhưng có ngoại lệ |
| Drive-relative | Không có khái niệm drive letter | C:folder có thể tương đối với current directory của drive |
| UNC | Không phải dạng path POSIX thông thường | \\\\server\\share\\... |
| Alternate data stream | Không có cơ chế tương đương phổ biến | Dấu colon có thể chỉ stream phụ |
| Reserved name | Quy tắc khác theo filesystem | Có các tên thiết bị dành riêng như CON, NUL, AUX |
| Trailing dot/space | Có thể hợp lệ tùy filesystem | Win32 path handling có thể loại bỏ hoặc diễn giải đặc biệt |

Không tự parse đường dẫn Windows bằng thư viện POSIX hoặc ngược lại. Dùng path implementation đúng với hệ điều hành đích, đồng thời từ chối các dạng path không thuộc hợp đồng API.

### 7.1 Đường dẫn tuyệt đối và drive-relative

Các dạng sau cần được xem xét riêng:

~~~text
/etc/secret
C:\private\secret.txt
C:private\secret.txt
\\server\share\secret.txt
\rooted-on-current-drive\file.txt
~~~

Một kiểm tra chỉ dùng path.isAbsolute trên Linux có thể không nhận ra mọi dạng Windows path. Nếu hệ thống nhận dữ liệu từ client và chạy trên nhiều nền tảng, hãy định nghĩa logical path độc lập với path vật lý, hoặc từ chối mọi dạng absolute/drive/UNC không được phép trước khi chuyển đổi.

Không dựa vào current working directory để xác định vùng dữ liệu. Root phải là một thư mục cấu hình cố định, được kiểm soát và không chịu ảnh hưởng từ request.

## 8. Symlink, junction và reparse point

Kiểm tra lexical containment không đủ nếu bên trong root có symbolic link trỏ ra ngoài.

Ví dụ cấu trúc:

~~~text
/var/app/uploads/
  public/
  shared -> /etc/
~~~

Đường dẫn /var/app/uploads/shared/passwd nằm bên dưới uploads theo chuỗi, nhưng sau khi đi qua symlink, filesystem có thể mở /etc/passwd.

Các cơ chế tương tự có thể tồn tại trên Windows qua junction hoặc reparse point. Không giả định mọi filesystem chỉ có file và thư mục thông thường.

### 8.1 Dùng realpath và kiểm tra lại

Với file đã tồn tại, có thể resolve root và target bằng realpath rồi kiểm tra containment trên kết quả:

~~~ts
import path from "node:path";
import { realpath, stat } from "node:fs/promises";

function isInside(root: string, target: string): boolean {
  const relative = path.relative(root, target);

  return (
    relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative)
  );
}

async function resolveExistingFile(
  rootInput: string,
  userPath: string
): Promise<string> {
  const root = await realpath(rootInput);
  const candidate = path.resolve(root, userPath);

  if (!isInside(root, candidate)) {
    throw new Error("Path is outside root");
  }

  const actual = await realpath(candidate);

  if (!isInside(root, actual)) {
    throw new Error("Resolved file is outside root");
  }

  const info = await stat(actual);

  if (!info.isFile()) {
    throw new Error("Expected a regular file");
  }

  return actual;
}
~~~

Ví dụ này minh họa hai lần kiểm tra: trước realpath để chặn traversal lexical và sau realpath để kiểm tra symlink resolution. Nó vẫn có giới hạn TOCTOU: filesystem có thể thay đổi sau khi realpath/stat hoàn tất nhưng trước khi ứng dụng mở file. Không coi đoạn code này là giải pháp hoàn chỉnh cho môi trường mà attacker có thể thay đổi thư mục đồng thời.

### 8.2 Không tin symlink chỉ vì nó nằm trong root

Một symlink có thể được tạo bởi người dùng upload, tiến trình khác hoặc tác vụ giải nén. Nếu storage cho phép symlink, kiểm tra đường dẫn phải tính đến đích thực tế.

Chính sách thường an toàn hơn cho vùng upload:

- Không cho phép client tạo symlink.
- Không theo symlink khi xử lý file upload nếu use case không cần.
- Tách vùng upload khỏi thư mục chứa mã, cấu hình và secret.
- Dùng quyền filesystem để process chỉ có thể đọc/ghi vùng cần thiết.
- Kiểm tra file type và loại đối tượng trước khi sử dụng.
- Không phục vụ symlink trỏ ra ngoài vùng public.

Với hệ thống Windows, kiểm tra reparse point và junction theo API phù hợp; không chỉ dựa vào chuỗi đường dẫn.

## 9. TOCTOU: kiểm tra một lần, mở ở thời điểm khác

TOCTOU là viết tắt của time-of-check to time-of-use. Lỗi xảy ra khi ứng dụng kiểm tra một đối tượng rồi sau đó sử dụng đường dẫn, nhưng trạng thái filesystem thay đổi giữa hai thời điểm.

Ví dụ:

1. Ứng dụng gọi realpath và xác nhận file nằm trong root.
2. Một tiến trình khác thay symlink hoặc directory entry.
3. Ứng dụng gọi open bằng chuỗi path cũ.
4. Hệ điều hành mở một đối tượng khác với đối tượng đã kiểm tra.

Do đó, realpath rồi open vẫn có thể có race nếu attacker có thể sửa cấu trúc thư mục.

### 9.1 Giảm race bằng handle-based access

Với hệ điều hành hỗ trợ, thiết kế mạnh hơn là mở thư mục gốc thành directory handle/file descriptor rồi mở từng thành phần tương đối với handle đó, đồng thời từ chối theo symlink/reparse point theo policy.

Trên POSIX, các API như openat và cờ O_NOFOLLOW có thể giúp giới hạn việc resolve tương đối với directory descriptor. Với các yêu cầu mạnh hơn, có thể dùng openat2 với resolve flags trên Linux để cấm thoát root, symlink hoặc mount traversal theo chính sách.

Lưu ý:

- O_NOFOLLOW trên một lần open thường chỉ kiểm soát symlink ở thành phần cuối; không tự bảo vệ mọi parent component.
- Cần xử lý từng segment hoặc dùng API kernel có chính sách resolve phù hợp.
- Kiểm tra loại file qua file descriptor đã mở, không mở lại bằng path string sau kiểm tra.
- Dùng quyền thư mục để ngăn tiến trình không tin cậy thay đổi parent directory.
- Trên Windows, dùng handle và các cờ/API kiểm soát reparse point phù hợp.

Nếu runtime cấp cao không cung cấp primitive đủ mạnh, hãy cô lập storage, giảm quyền process và dùng một service chuyên trách quản lý file thay vì tự tạo cơ chế path an toàn bằng chuỗi.

## 10. Đường dẫn khi tạo file mới

Đối với file chưa tồn tại, realpath của target không thể được gọi trước khi tạo. Cần kiểm tra parent directory và tạo file theo cách tránh ghi đè hoặc theo symlink.

Quy tắc:

1. Root là thư mục cấu hình cố định.
2. Validate từng segment của tên mới.
3. Resolve parent path và kiểm tra containment.
4. Resolve/canonicalize parent đã tồn tại.
5. Mở file với chế độ tạo mới độc quyền khi phù hợp.
6. Không theo symlink ở thành phần cuối nếu policy cấm.
7. Kiểm tra file descriptor/handle sau khi mở.
8. Không cho client quyết định overwrite file bất kỳ.

Ví dụ Node.js cho thao tác tạo file có thể dùng flag wx để không ghi đè file đã tồn tại:

~~~ts
import { open } from "node:fs/promises";

const handle = await open(targetPath, "wx", 0o600);

try {
  await handle.writeFile(content);
} finally {
  await handle.close();
}
~~~

wx giúp tránh ghi đè một file đã tồn tại theo ngữ nghĩa của API, nhưng không tự giải quyết mọi race ở parent path hoặc symlink. Với attacker có khả năng thay đổi thư mục đồng thời, cần handle-relative secure open hoặc storage isolation.

Không dùng tên gốc từ upload làm tên lưu trữ trực tiếp. Tạo storage key ngẫu nhiên hoặc ID server-side rồi lưu display filename như metadata riêng.

## 11. Archive extraction và Zip Slip

Path traversal thường xuất hiện khi giải nén archive. Một entry trong ZIP/TAR có thể chứa tên đường dẫn với dot segment hoặc absolute path. Nếu extractor ghép entry name vào thư mục đích mà không kiểm tra, file có thể được ghi ra ngoài extraction root. Lỗi này thường được gọi là Zip Slip.

Ví dụ không an toàn:

~~~ts
for (const entry of archive.entries) {
  const target = path.join(extractionRoot, entry.name);
  await writeEntry(target, entry.data);
}
~~~

Không giả định entry name là an toàn chỉ vì nó đến từ một archive hợp lệ về định dạng.

### 11.1 Quy trình giải nén an toàn

- Xác định root extraction cố định và tạo thư mục với quyền hạn tối thiểu.
- Parse entry path theo đúng format archive.
- Từ chối absolute path, drive prefix, UNC path và dot segment.
- Chuẩn hóa separator theo policy.
- Resolve target và kiểm tra containment.
- Từ chối symlink/hardlink hoặc xử lý theo policy rất chặt.
- Không theo link từ entry trước đó để ghi entry sau.
- Giới hạn số entry, kích thước từng file, tổng dung lượng giải nén và tỷ lệ nén.
- Giới hạn độ sâu thư mục và độ dài tên.
- Xử lý tên trùng theo policy rõ ràng.
- Dùng thư viện archive đã được duy trì và cập nhật.

### 11.2 Kiểm tra từng entry trước khi ghi

Một archive có thể chứa nhiều entry, vì vậy kiểm tra một lần ở cấp archive là không đủ. Mỗi entry phải được kiểm tra độc lập. Cũng cần xem xét thứ tự entry: một entry có thể tạo symlink trước, entry sau ghi qua symlink đó.

Cách an toàn đơn giản là không hỗ trợ symlink/hardlink trong archive nếu sản phẩm không cần. Nếu bắt buộc hỗ trợ, phải dùng extractor có cơ chế bảo vệ link và kiểm soát đích theo handle, không chỉ dựa trên path string.

## 12. File upload, download và static serving

### 12.1 Upload

- Không dùng raw filename làm storage path.
- Sinh storage key ngẫu nhiên hoặc ID nội bộ.
- Lưu tên gốc như metadata đã giới hạn.
- Kiểm tra kích thước, loại nội dung và quyền.
- Lưu file ngoài web root hoặc trong object storage private.
- Không cho upload tạo symlink hoặc path tùy ý.
- Không dùng tên file để quyết định quyền sở hữu.

### 12.2 Download

- Client gửi file ID, server tra metadata và kiểm tra owner/tenant/permission.
- Storage key lấy từ record đã xác thực.
- Đường dẫn vật lý được resolve trong vùng storage cố định.
- Kiểm tra file tồn tại và loại đối tượng.
- Không trả đường dẫn vật lý hoặc storage key nội bộ.
- Mỗi request tải lại và Range request đều phải kiểm tra quyền.

### 12.3 Static file serving

Nếu web server phục vụ một thư mục public, hãy giới hạn document root vào thư mục đã định. Không cho phép URL path thoát root hoặc đi qua symlink ra ngoài. Kiểm tra cấu hình alias, rewrite, encoded slash và symlink following của web server/reverse proxy.

Không phục vụ trực tiếp thư mục upload riêng tư như static root chỉ vì muốn tải file nhanh. Nếu cần CDN, tạo URL có quyền và thời hạn phù hợp hoặc dùng storage gateway có authorization.

## 13. Unicode và filesystem canonicalization

Tên file có thể có nhiều biểu diễn Unicode. Một số filesystem hoặc hệ thống đồng bộ có thể chuẩn hóa hoặc so sánh tên khác nhau. Một tên nhìn giống nhau trên UI không chắc có cùng byte hoặc code point.

Cần xác định:

- Tên file được chuẩn hóa NFC hay giữ nguyên?
- Filesystem có phân biệt hoa/thường không?
- Có ký tự vô hình hoặc bidi control bị cấm không?
- Tên có trailing dot/space bị xử lý ra sao trên Windows?
- Có tên thiết bị dành riêng cần từ chối không?
- Có thể có hai tên khác nhau trong ứng dụng nhưng cùng một tên trên filesystem không?

Không dùng NFKC hoặc chuyển ASCII đại trà nếu làm mất tên hợp lệ. Với storage key, ưu tiên ID an toàn do server tạo; tên Unicode chỉ là metadata hiển thị. Nếu cần path segment do người dùng chọn, áp dụng policy nhất quán và kiểm tra collision sau khi canonicalize theo filesystem đích.

## 14. Quyền truy cập và path traversal là hai lớp khác nhau

Containment check chỉ xác nhận file nằm trong một vùng vật lý được phép. Nó không xác nhận người dùng có quyền đọc file cụ thể.

Ví dụ, hai người dùng có thể có file trong cùng một thư mục storage. Đường dẫn đều nằm dưới root nhưng user A không được đọc file của user B.

Luồng đúng:

1. Xác thực caller.
2. Tra cứu resource theo ID.
3. Kiểm tra tenant, owner và permission.
4. Lấy storage key từ metadata đáng tin cậy.
5. Resolve và kiểm tra containment.
6. Mở file an toàn.
7. Trả nội dung với response policy phù hợp.

Không dùng path containment thay authorization. Không dùng authorization thay path containment. Cả hai kiểm soát hai loại ranh giới khác nhau.

## 15. Log và thông báo lỗi

Đường dẫn thường chứa thông tin nhạy cảm như username hệ điều hành, thư mục triển khai, tên dự án hoặc storage layout.

Không trả cho client:

- Absolute path của server.
- Stack trace có đường dẫn nội bộ.
- Tên volume hoặc network share.
- Thông tin mount point.
- Chi tiết filesystem exception chưa được xử lý.

Log nội bộ có thể ghi request ID, resource ID, operation, kết quả policy và mã lỗi. Nếu cần ghi path để điều tra, hãy giới hạn, escape control characters, redact segment nhạy cảm và kiểm soát quyền/retention.

Không log raw path chứa CR/LF hoặc ký tự điều khiển theo cách cho phép log forging. Structured logging giúp tách field dữ liệu khỏi định dạng log.

## 16. Ví dụ pipeline kiểm tra đường dẫn

Một pipeline tổng quát cho logical path có thể là:

~~~mermaid
flowchart TD
    A["Request path / file ID"] --> B["Giới hạn kích thước và kiểu"]
    B --> C["Decode đúng một lần tại boundary"]
    C --> D["Validate segment và Unicode policy"]
    D --> E["Resolve dưới root cố định"]
    E --> F["Kiểm tra lexical containment"]
    F --> G["Canonicalize filesystem / kiểm tra link"]
    G --> H["Kiểm tra containment lần nữa"]
    H --> I["Authorization cho resource"]
    I --> J["Secure open bằng handle phù hợp"]
    J --> K["Kiểm tra loại file và trả response"]
~~~

Thứ tự authorization có thể được đặt trước hoặc sau một số bước tra cứu tùy kiến trúc, nhưng không được để việc kiểm tra path thay thế quyền truy cập. Với resource ID, thường nên xác thực và kiểm tra quyền trên metadata trước khi lấy storage key.

Với hệ thống có đối thủ có thể thay đổi filesystem đồng thời, bước secure open cần gắn với handle-based resolution để tránh TOCTOU. realpath và containment check đơn thuần chưa đủ.

## 17. Các lỗi triển khai thường gặp

- **Nối chuỗi path:** bỏ sót separator, absolute path và quy tắc nền tảng.
- **Chỉ tìm chuỗi ../:** bỏ sót backslash, encoding, dot segment và alias.
- **Decode nhiều lần:** tạo traversal sau khi validator đã chạy.
- **Kiểm tra trước decode:** tầng sau có thể biến chuỗi thành đường dẫn khác.
- **Dùng startsWith(root):** nhầm thư mục sibling có prefix giống root.
- **Chỉ dùng path.resolve:** resolve không chứng minh kết quả nằm trong root.
- **Chỉ kiểm tra lexical path:** bỏ sót symlink/junction trỏ ra ngoài.
- **realpath rồi open bằng path string:** vẫn có thể gặp TOCTOU.
- **Dùng path module sai nền tảng:** parse Windows path như POSIX hoặc ngược lại.
- **Tin tên file upload:** tên gốc có thể chứa path component hoặc control character.
- **Giải nén archive không kiểm tra entry:** tạo Zip Slip.
- **Cho phép symlink trong archive:** entry sau có thể ghi ra ngoài extraction root.
- **Dùng path containment thay authorization:** file vẫn có thể thuộc user khác.
- **Trả absolute path trong lỗi:** lộ cấu trúc hệ thống.
- **Phục vụ upload từ web root:** biến file không tin cậy thành nội dung cùng origin.
- **Không giới hạn số entry/kích thước archive:** có thể gây cạn tài nguyên.

## 18. Kiểm thử path traversal và canonicalization

Bộ test nên chạy trên từng hệ điều hành và filesystem được hỗ trợ, vì hành vi có thể khác nhau.

| Nhóm | Đầu vào hoặc tình huống | Kết quả mong đợi |
|---|---|---|
| Dot segment | ../secret | Từ chối hoặc không thể thoát root |
| Backslash | ..\\secret | Không bypass policy |
| URL encoding | %2e%2e%2f | Decode đúng một lần rồi từ chối |
| Double encoding | %252e%252e%252f | Không có decode lặp ở tầng sau |
| Absolute POSIX | /etc/secret | Từ chối |
| Absolute Windows | C:\\private\\file | Từ chối trên mọi nền tảng nhận input chung |
| UNC | \\\\server\\share\\file | Từ chối nếu không có use case |
| Drive-relative | C:private\\file | Từ chối |
| Null byte | Tên có NUL | Từ chối |
| Separator lẫn lộn | folder/..\\secret | Không thoát root |
| Prefix sibling | /data/files-evil | Không được coi là nằm trong /data/files |
| Symlink escape | Link trong root trỏ ra ngoài | Từ chối |
| Reparse/junction | Junction trỏ ra ngoài root | Từ chối |
| TOCTOU | Thay link giữa check và open | Secure open không truy cập ngoài root |
| Archive traversal | Entry có dot segment | Không ghi ngoài extraction root |
| Archive link | Entry symlink rồi ghi entry sau | Từ chối hoặc xử lý an toàn |
| Unicode | NFC/NFD và ký tự vô hình | Theo policy, không collision ngoài ý muốn |
| Case sensitivity | Hai tên khác hoa/thường | Hành vi nhất quán theo filesystem |
| Reserved name | CON, NUL hoặc trailing dot/space | Từ chối hoặc đổi tên theo policy |
| Authorization | User A yêu cầu file của user B | Từ chối dù path nằm trong root |

Ngoài unit test cho validator, cần integration test với filesystem thật, archive extractor, web server và storage backend. Xác nhận không có file ngoài root bị đọc, ghi, xóa hoặc trả về. Kiểm tra cả log và response error để không lộ path nội bộ.

## 19. Checklist trước khi phát hành

- [ ] API dùng resource ID hoặc logical path có hợp đồng rõ ràng.
- [ ] Root directory là cấu hình cố định, không lấy từ request.
- [ ] Raw filename tách biệt storage key và display name.
- [ ] Decode diễn ra đúng một lần tại boundary đã xác định.
- [ ] Không có decode lặp ở middleware, service hoặc storage adapter.
- [ ] Separator và path segment được kiểm tra theo policy.
- [ ] Absolute path, drive path, UNC và drive-relative path bị từ chối nếu không cần.
- [ ] Dùng path API đúng nền tảng; không nối chuỗi path thủ công.
- [ ] Containment dùng path.relative hoặc API tương đương, không dùng startsWith.
- [ ] Kiểm tra realpath/canonical target khi file đã tồn tại.
- [ ] Symlink, junction và reparse point được xử lý theo policy.
- [ ] TOCTOU được giảm bằng handle-based secure open hoặc storage isolation phù hợp.
- [ ] File mới được tạo độc quyền khi cần, không ghi đè tài nguyên tùy ý.
- [ ] Archive entry được kiểm tra riêng; symlink/hardlink và Zip Slip được xử lý.
- [ ] Upload nằm ngoài web root hoặc trong private object storage.
- [ ] Authorization được kiểm tra độc lập với path containment.
- [ ] Range request và download request đều kiểm tra quyền.
- [ ] File type và kích thước được xác minh trước khi xử lý.
- [ ] Error response không tiết lộ absolute path hoặc stack trace.
- [ ] Log dùng structured fields và xử lý control characters.
- [ ] Có test trên các OS/filesystem được hỗ trợ, gồm symlink và race condition.

## Kết luận

Path traversal xảy ra khi dữ liệu đường dẫn làm ứng dụng truy cập ra ngoài vùng tài nguyên được phép. Hãy xác định rõ boundary decode, kiểm tra segment, resolve bằng path API của nền tảng và xác nhận containment bằng quan hệ đường dẫn. Với file đã tồn tại, cần tính đến realpath, symlink và khác biệt filesystem; với môi trường có thể bị thay đổi đồng thời, cần handle-based secure open để giảm TOCTOU. Ưu tiên file ID và storage key do server quản lý, kiểm tra authorization độc lập, và bảo vệ riêng luồng archive extraction. Canonicalization chỉ hữu ích khi giá trị được kiểm tra chính là đối tượng cuối cùng được mở.
