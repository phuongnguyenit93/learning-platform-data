# Null byte trong file và path: khi ký tự NUL làm sai ranh giới chuỗi

## 1. Tổng quan: Null byte là gì?

**Null byte** (hay **NUL**) là byte có giá trị `0x00`; trong Unicode, ký tự tương ứng là **U+0000**. Trong nhiều API thuộc họ ngôn ngữ C, ký tự NUL đánh dấu **kết thúc một chuỗi ký tự** (*NUL-terminated string*). Vì vậy, dữ liệu chứa NUL có thể gây ra khác biệt giữa **chuỗi có chiều dài tường minh** và **chuỗi được API hệ thống diễn giải tới byte NUL đầu tiên**.

Trong bối cảnh **File và path** của module *Injection Prevention*, rủi ro đặc trưng là: ứng dụng kiểm tra một tên file hoặc đường dẫn theo **một cách hiểu**, nhưng một API bên dưới lại hiểu **một chuỗi ngắn hơn** sau khi gặp NUL. Nếu hệ thống không phát hiện sự khác biệt này, phép kiểm tra hậu tố file, thư mục gốc hoặc loại tài nguyên có thể không còn áp dụng cho **đường dẫn thực sự được sử dụng**.

Ví dụ khái niệm:

```text
Giá trị logic ở một tầng:   "report.txt" + NUL + ".png"
Tầng kiểm tra hậu tố:      nhìn thấy ...".png" ở cuối chuỗi
API C dùng char*:          có thể chỉ đọc "report.txt"
```

Đây là **mô hình rủi ro lịch sử tại ranh giới API**. Nhiều runtime và thư viện file hiện đại **từ chối** path chứa NUL trước khi gọi filesystem. Vì vậy không được suy rằng một chuỗi có `%00` sẽ tự vượt kiểm tra trong Python, Node.js, Java, Go hay mọi hệ điều hành đang dùng. Muốn đánh giá lỗ hổng, phải xác định **chuỗi cuối cùng đi qua API nào**, **cách giải mã** và **hành vi thực của phiên bản đang chạy**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **NUL byte thực**, ký tự `\0` trong source code, chuỗi văn bản `\0` và biểu diễn URL `%00`.
2. Giải thích vì sao API nhận `char*` kiểu C có thể cắt chuỗi tại NUL, trong khi chuỗi của ngôn ngữ cấp cao có thể giữ NUL như một ký tự.
3. Nhận diện đường dữ liệu từ HTTP/JSON/upload/DB/queue đến **path check** và **filesystem sink**.
4. Phân biệt **null-byte injection**, **path traversal**, **extension validation bypass**, **file inclusion** và **symlink race**.
5. Thiết kế hệ thống file dựa trên **file ID**, root directory, allowlist, kiểm tra quyền và API filesystem an toàn.
6. Viết negative tests cho NUL và các dạng encoding khác nhau, đồng thời tránh khẳng định một runtime có lỗ hổng khi chưa xác minh hành vi.

## 2. Byte NUL, ký tự Unicode và ba cách biểu diễn dễ nhầm

Một giá trị chứa NUL có thể đến hệ thống theo nhiều hình thức. Cần tách **biểu diễn dữ liệu trên đường truyền** khỏi **giá trị sau khi parser giải mã**.

| Biểu diễn | Nghĩa trong đúng ngữ cảnh | Có phải NUL thực không? |
| --- | --- | --- |
| Byte `0x00` | Một byte bằng 0 | Có |
| Unicode `U+0000` | Code point null character; trong UTF-8 mã hóa thành `00` | Có, khi encode UTF-8 |
| C string literal `"a\0b"` | Byte `a`, NUL, byte `b`, rồi terminator do literal thêm | Có NUL ở giữa |
| JavaScript `"a\u0000b"` | Chuỗi JS chứa một ký tự U+0000 giữa `a` và `b` | Có |
| Python `"a\x00b"` | Chuỗi Python chứa U+0000 | Có |
| Văn bản `a\\0b` | Các ký tự `a`, `\`, `0`, `b` nếu được escape để biểu thị nguyên văn | Không |
| URL encoded `%00` | Ba ký tự ASCII trong URL thô, có thể được URL parser decode thành NUL | **Chưa**, phụ thuộc parser |
| Double-encoded `%2500` | Chuỗi có thể decode một lần thành `%00` | Không tự có NUL; phụ thuộc các bước decode |
| JSON source `"a\u0000b"` | JSON escape trong chuỗi được parser đọc thành U+0000 | Có **sau JSON parse** |

Một HTTP server thường parse URL, query hoặc form data trước khi application nhận field. Ví dụ raw query chứa `%00` có thể trở thành một string chứa U+0000 trong đối tượng request. Nhưng trong một đường đi khác, `%00` có thể vẫn là **ba ký tự literal**. Không kiểm tra bằng mắt trên raw URL rồi đoán dữ liệu tới filesystem trông thế nào.

### Mã nguồn và runtime khác với terminal hiển thị

```python
value = "A\x00B"
literal = r"A\x00B"

assert len(value) == 3
assert len(literal) == 6
assert value[1] == "\x00"
assert "\x00" not in literal

# repr minh họa một chuỗi chứa NUL mà không in raw control byte.
print(repr(value))
```

Một chuỗi có NUL **không đương nhiên kết thúc** trong mọi ngôn ngữ. `len(value)` ở Python vẫn là 3; JavaScript cũng có thể giữ U+0000 như một code unit. Vấn đề chỉ phát sinh khi **tầng nào đó** áp ngữ nghĩa kết thúc chuỗi tại NUL, cấm NUL, hoặc chuyển đổi dữ liệu không nhất quán.

### Không nhầm NUL với `null` hoặc giá trị rỗng

`null` trong JSON hoặc `None` trong Python là giá trị biểu thị **không có đối tượng/không có giá trị**, không phải byte `0x00`. Chuỗi rỗng `""` có chiều dài bằng 0. Chuỗi `"\x00"` có chiều dài 1 và chứa NUL. Chúng cần **schema validation khác nhau**.

## 3. C-string và string có độ dài tường minh: nguồn gốc vấn đề

Trong C, nhiều hàm như `strlen` và các API nhận `const char *` xác định phần văn bản bằng cách tìm NUL đầu tiên. Ví dụ:

```c
#include <stdio.h>
#include <string.h>

int main(void) {
    const char bytes[] = {'r','e','p','o','r','t','.','t','x','t','\0',
                          '.','p','n','g','\0'};

    /* Kích thước array gồm cả NUL và phần sau NUL. */
    printf("array bytes = %zu\n", sizeof(bytes));

    /* strlen chỉ đếm byte tới NUL đầu tiên. */
    printf("C-string length = %zu\n", strlen(bytes));
    return 0;
}
```

Ở ví dụ này, **vùng nhớ** có nhiều byte sau NUL, nhưng `strlen(bytes)` chỉ thấy phần trước NUL. Nếu một hệ thống kiểm tra hậu tố trong chuỗi có độ dài tường minh rồi truyền con trỏ đó cho một API dùng NUL termination, **hai tầng không còn xử lý cùng một path**.

Đây là một dạng **parser/representation mismatch**, không phải lỗi tràn bộ đệm. Dữ liệu sau NUL có thể hoàn toàn nằm trong bộ nhớ hợp lệ mà vẫn không nằm trong phần tên file mà API C diễn giải.

### Boundary quan trọng: FFI/native library

Một ứng dụng viết bằng Python, JavaScript, Java hoặc ngôn ngữ có kiểu string khác `char*` đôi khi gọi native library qua **FFI, C extension, JNI, addon hoặc một thư viện legacy**. Tại đó, dữ liệu phải được chuyển thành buffer/chuỗi theo contract. Lỗi thường là:

- Tầng high-level **cho phép** chứa U+0000.
- Tầng validate đọc toàn bộ chuỗi high-level.
- Tầng native lại nhận chuỗi NUL-terminated hoặc tự dùng `strlen`.
- Chỉ một phần path hoặc tên file được sử dụng sau khi chuyển kiểu.

Một FFI tốt cần **kiểm tra NUL trước khi chuyển đổi**, hoặc thiết kế API nhận **con trỏ và chiều dài** có hợp đồng rõ ràng. Với filesystem path, thường nên **từ chối NUL hoàn toàn**, thay vì biến nó thành một phần của tên.

## 4. Null-byte injection trong đường dẫn xảy ra khi nào?

Một ứng dụng có thể thực hiện:

1. Nhận một chuỗi tên tài liệu từ user.
2. Kiểm tra đuôi file hoặc loại tài nguyên trên chuỗi ấy.
3. Ghép thư mục gốc, thêm hậu tố do code chọn, hoặc tạo URL/file path.
4. Gọi thư viện mở file, đọc template, nạp ảnh hoặc xử lý upload.

Nếu ở bước 4, một thành phần **nhìn thấy một path khác** do NUL, bước 2 có thể không bảo vệ đúng đối tượng.

```mermaid
flowchart TD
    A["User / HTTP / DB / upload metadata"] --> B["Parse / decode"]
    B --> C["String cấp cao có thể chứa U+0000"]
    C --> D["Kiểm tra hậu tố / tên file"]
    D --> E{"Bàn giao cho native/filesystem"}
    E -->|"API từ chối NUL"| F["Reject: không mở file"]
    E -->|"API dùng NUL-terminated string"| G["Nguy cơ chỉ sử dụng prefix trước NUL"]
    G --> H["Sai đối tượng / sai extension / bypass logic"]
    C --> I["Thiết kế phòng vệ: reject NUL + path policy"]
    I --> J["Authorize file ID trước I/O"]
```

**NUL không phải cú pháp path separator.** Nó không giống `/` hay `\` để đi lên thư mục; tác động điển hình là **cắt giá trị** tại một API hoặc làm parser xử lý sai. Null-byte injection có thể **kết hợp** với path traversal trong một luồng xử lý lỗi, nhưng phải phân tích từng điều kiện.

### Điều kiện để nghi ngờ có lỗ hổng thực sự

- Input chứa NUL thực **đi tới được** điểm xử lý path không?
- Validation chạy **trước hay sau** URL/JSON/form decoding?
- Tầng validate và tầng mở file có dùng **cùng chuỗi** và cùng representation không?
- API filesystem/native library **reject** NUL, hay cắt chuỗi tại NUL?
- Trước khi đọc/ghi, hệ thống có kiểm tra **authorization trên file thực** không?
- Người gọi có kiểm soát filename/path/extension, hay chỉ được gửi **file ID** mà server map?

Nếu filesystem API từ chối giá trị có NUL và không có side effect, **không có bằng chứng về path truncation bypass** ở đường đó. Tuy nhiên việc ứng dụng từ chối sai dữ liệu vẫn nên có error handling nhất quán.

## 5. Extension check bypass và cái bẫy “đã thêm đuôi cố định”

Đặt giả định một hệ thống cũ chỉ xử lý ảnh với phần mở rộng `.png`. Một đoạn logic có thể kiểm tra phần cuối của **chuỗi có độ dài tường minh**, còn API native mở file lại chỉ nhìn thấy prefix tới NUL:

```text
Giá trị logic:      "notes.txt" + NUL + ".png"
Check ở tầng A:    kết thúc bằng ".png" → cho phép
C-string ở tầng B: "notes.txt" → đối tượng khác mong đợi
```

Ví dụ minh họa **tình huống sai khác biểu diễn** trong một đường legacy; nó không chứng minh những hàm hiện đại như `open()` hay `fs.open()` sẽ chấp nhận giá trị đó.

### Vì sao chỉ kiểm tra extension không đủ?

Ngay cả **khi không có NUL**, `file.name.endsWith(".png")` không bảo đảm:

- File có đúng **định dạng ảnh** hay không.
- File thuộc **thư mục và tenant** được cho phép hay không.
- Content-Type từ client phản ánh nội dung thật hay không.
- Filename không có path separator, Unicode ambiguity hoặc các ký tự đặc biệt theo filesystem.
- File không phải symlink hoặc không bị thay thế giữa kiểm tra và mở.
- Nội dung ảnh không khai thác lỗi của decoder hoặc plugin xử lý.

Vì vậy, **phòng vệ null byte cần nằm trong thiết kế file access rộng hơn**: file ID thay filename tùy ý, xác thực quyền, kiểm tra định dạng và dùng API path/file-system có chính sách rõ ràng.

## 6. Phân biệt null byte, path traversal, file inclusion và symlink

| Vấn đề | Cơ chế | Dấu hiệu cần điều tra | Phòng vệ cốt lõi |
| --- | --- | --- | --- |
| **Null-byte injection** | NUL khiến hai tầng hiểu độ dài/path khác nhau | U+0000 tới native/legacy API hoặc parser | Reject NUL tại boundary, dùng API có contract rõ |
| **Path traversal** | `..`, separator hoặc canonicalization cho đi ra ngoài root | Input tạo đường dẫn không thuộc thư mục được phép | Server-side ID, canonical path/dirfd policy, authorization |
| **Local File Inclusion (LFI)** | Input quyết định file được nạp/đọc như tài nguyên cục bộ | Template/include/open file từ raw input | Allowlist tài nguyên hoặc ID map |
| **Remote File Inclusion (RFI)** | Một cơ chế include/fetch cho nguồn ở ngoài boundary | URL từ user tới interpreter hoặc loader | Tắt remote inclusion khi không cần, allowlist và network policy |
| **Symlink escape / TOCTOU** | Link hoặc đối tượng file đổi giữa bước check và use | Resolve trước, mở sau bằng path dễ bị thay | Handle-based/dirfd-relative operations, least privilege |
| **Extension/type confusion** | Tên/đuôi không phản ánh nội dung hoặc handler thật | Chỉ tin `.jpg`/`.png`/MIME client | Validate nội dung bằng parser phù hợp và serving policy |
| **Command/argument injection** | Filename/path bị đưa vào shell/CLI parser | Ghép command string, leading dash, flags | Fixed executable + argv, allowlist options, delimiter nếu hỗ trợ |

Một request có thể chứa đồng thời `..` và NUL. Nhưng **NUL không tự làm `..` có quyền vượt root**. Cần biết parser nào xử lý `..`, thành phần nào reject NUL và có thực sự mở được file ngoài policy hay không.

### NUL cũng không phải byte trống “bị bỏ qua”

Trong nhiều đường I/O, NUL khiến API trả lỗi. Trường hợp này thường **an toàn hơn** việc tự xóa ký tự rồi tiếp tục. Không nên ngầm thay `NUL` bằng chuỗi rỗng vì điều đó có thể biến một input đáng lẽ bị reject thành tên file khác có ý nghĩa.

## 7. URL decoding, JSON parser và ranh giới biến đổi dữ liệu

Input đi qua HTTP có thể tồn tại ở nhiều hình thức:

```text
Raw URL:     /download?name=report%00.png
Query parse: name chứa U+0000, nếu parser percent-decode %00
Application: validate name như một string
Filesystem:  phải reject NUL; không được dùng một path khác
```

Không được dùng chính chuỗi `"%00"` để kết luận rằng filesystem sẽ nhìn thấy byte 0. URL parser có thể decode nó thành U+0000, giữ nguyên ký tự hoặc từ chối request tùy giao thức, thành phần trung gian và API.

### Ví dụ JavaScript với URLSearchParams

```js
const params = new URLSearchParams("name=report%00.png");
const value = params.get("name");

console.assert(value !== null);
console.assert(value.includes("\u0000"));
console.assert(value.length === 11);
```

Trong ví dụ, `report` có 6 ký tự, NUL có 1 ký tự và `.png` có 4 ký tự: tổng cộng 11 ký tự. Đây là ví dụ về **giải mã query**, không phải ví dụ về filesystem thực thi path chứa NUL.

### JSON không cho control characters dạng raw trong string

Một JSON string muốn biểu diễn NUL thường phải dùng escape sequence `\u0000`:

```js
const decoded = JSON.parse('"report\\u0000.png"');
console.assert(decoded.includes("\u0000"));

// Không dùng chuỗi này trực tiếp làm tên file từ request.
```

Trong JSON text, các control characters như U+0000 phải được escape đúng chuẩn. Parser có thể **tạo một string chứa NUL** khi decode escape. Validation phải chạy trên **giá trị đã parse** mà ứng dụng sẽ thực sự dùng, không chỉ raw JSON bytes hoặc raw URL text.

### Double decoding và parser mismatch

```text
%2500  --decode một lần-->  %00  --decode thêm lần nữa-->  NUL
```

Nếu gateway validate trước, nhưng worker/library tiếp tục decode theo ngữ nghĩa khác, **giá trị sau validation có thể không còn như cũ**. Không nên tự lặp `decodeURIComponent` cho đến khi chuỗi “không đổi nữa”: đó là cách làm có thể tạo khác biệt nguy hiểm.

**Quy trình an toàn**: quy định lớp nào có quyền decode, canonicalization nào cần thiết; validate **giá trị cuối dùng ở sink**; không decode lại khi truyền qua queue/FFI. Nếu việc decode phát hiện control characters ngoài contract, **reject**.

## 8. Python: chuỗi có NUL và API filesystem

Python `str` giữ được U+0000 như một ký tự:

```python
name = "report\x00.png"
assert len(name) == 11
assert "\x00" in name
```

Nhưng các hàm mở đường dẫn file trên Python hiện đại, như `open` và nhiều lời gọi `os`/`pathlib` đi xuống filesystem, **không coi NUL là một ký tự tên file hợp lệ**. Khi đưa path chứa NUL đến API mở file, chúng thường **từ chối bằng lỗi**, thay vì im lặng cắt chuỗi thành `report`.

Vì hành vi báo lỗi cụ thể có thể phụ thuộc hàm và phiên bản, không xây phòng vệ dựa trên việc bắt **một chuỗi thông báo lỗi**. Kiểm tra input trước I/O để trả lỗi nghiệp vụ ổn định.

### Ví dụ kiểm tra ID trước khi tạo path

```python
import re
from pathlib import Path

FILE_ID = re.compile(r"[0-9a-f]{32}")

def storage_path(file_id: object, storage_root: Path) -> Path:
    if not isinstance(file_id, str):
        raise ValueError("INVALID_FILE_ID")
    if FILE_ID.fullmatch(file_id) is None:
        raise ValueError("INVALID_FILE_ID")

    # Chỉ dùng ID đã hợp lệ; không ghép filename tùy ý từ client.
    return storage_root / (file_id + ".bin")

root = Path("/srv/app-private-files")
valid_id = "a" * 32
assert storage_path(valid_id, root).name == valid_id + ".bin"

for invalid in ("a\x00b", "../secret", "a/b", "", None):
    try:
        storage_path(invalid, root)
    except ValueError:
        pass
    else:
        raise AssertionError("INVALID_ID_WAS_ACCEPTED")
```

Ví dụ này minh họa **server-owned storage naming** với ID có grammar hẹp. Nó **chưa** hiện thực authentication, authorization, symlink-safe file open hay quota. `storage_root` phải là cấu hình trusted; không lấy thư mục gốc từ client. Đặc biệt, việc kiểm tra ID không thay quyền của người gọi trên **object/file tương ứng**.

### Không dùng `strip("\x00")` để “sửa” path

```python
# ANTI-PATTERN: biến dữ liệu không hợp lệ thành path khác.
def unsafe_normalize(user_path: str) -> str:
    return user_path.replace("\x00", "")
```

Việc xóa NUL có thể **đổi danh tính tài nguyên**: một path đáng lẽ bị reject trở thành path mới mà người gọi không chủ định/không được phép. Nếu API file không cho NUL, hãy **reject input và không mở file**, không “làm sạch” bằng phép loại ký tự.

## 9. Node.js: JS string cho NUL nhưng fs path không nên cho

JavaScript có thể biểu diễn U+0000 trong string:

```js
const name = "photo\u0000.png";
console.assert(name.length === 10);
console.assert(name.includes("\0"));
```

Các phương thức file của Node.js hiện đại như `fs.open`/`fs.readFile` kiểm tra path arguments và **từ chối path chứa NUL**. Tuy nhiên, các hàm **biến đổi đường dẫn** như `path.join` hoặc `path.normalize` chủ yếu xử lý **chuỗi path**, không nên coi chúng là security validators có nhiệm vụ phát hiện mọi đầu vào không hợp lệ.

### Ví dụ Express/Node: chỉ nhận file ID, không nhận raw path

```ts
import path from "node:path";
import { open } from "node:fs/promises";

const STORAGE_ROOT = "/srv/app-private-files";
const FILE_ID_PATTERN = /^[0-9a-f]{32}$/u;

function parseFileId(value: unknown): string {
  if (typeof value !== "string" ||
      value.length !== 32 ||
      !FILE_ID_PATTERN.test(value)) {
    throw new Error("INVALID_FILE_ID");
  }
  return value;
}

async function openStoredFile(rawId: unknown) {
  const id = parseFileId(rawId);
  const pathname = path.join(STORAGE_ROOT, id + ".bin");
  return open(pathname, "r");
}
```

Ví dụ trên định nghĩa **path từ server configuration và ID**, không lấy `req.query.path` làm pathname. Trong ứng dụng thật, trước khi gọi `openStoredFile` phải **xác minh người dùng có quyền trên file ID**; sau khi mở, đóng file handle đúng vòng đời. Nếu thư mục storage hoặc symlink có thể bị attacker thay đổi, cần giải pháp filesystem an toàn hơn (phần sau), không dựa riêng vào tên file đã hợp lệ.

### Kiểm tra NUL trước khi phát sinh side effect

```js
function assertNoNul(value) {
  if (typeof value !== "string" || value.includes("\u0000")) {
    throw new Error("INVALID_PATH_VALUE");
  }
  return value;
}

console.assert(assertNoNul("report.txt") === "report.txt");
// Với input có NUL, hàm sẽ ném lỗi trước khi tạo file.
```

Đây là một **hàng rào cú pháp tối thiểu**. Nếu sản phẩm chỉ cần ID, hãy dùng allowlist ID và bỏ qua chức năng nhận raw path hoàn toàn. **Không suy** rằng chỉ kiểm tra NUL đủ ngăn `..`, absolute path, symlink escape hoặc lỗi quyền.

## 10. Java: Path API, NUL và exception

Java `String` có thể chứa ký tự `\u0000`, nhưng `java.nio.file.Path` của các filesystem providers phổ biến **không chấp nhận** NUL như ký tự đường dẫn. Một lệnh tạo `Path` hoặc tương tác filesystem có thể báo `InvalidPathException` hoặc lỗi liên quan trước khi mở file.

```java
public final class PathInputPolicy {
    static String requireOpaqueId(String raw) {
        if (raw == null || !raw.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("INVALID_FILE_ID");
        }
        return raw;
    }

    static java.nio.file.Path storedPath(
            java.nio.file.Path trustedRoot, String rawId) {
        String id = requireOpaqueId(rawId);
        return trustedRoot.resolve(id + ".bin");
    }
}
```

`String.matches` ở Java kiểm tra toàn chuỗi và mã `[0-9a-f]{32}` không cho NUL, dấu path separator hoặc `..`. Trong production, nếu hàm chạy nhiều, có thể compile `Pattern` một lần để giảm chi phí. **Root phải do ứng dụng cấu hình**, file ID phải được kiểm tra quyền và filesystem vẫn có thể chứa symlinks nếu attacker kiểm soát storage.

### Không nhầm Java string với C string

`String.length()` của Java không dừng tại ký tự `\u0000`; nhưng khi Java gọi JNI/native library, cần hiểu API chuyển đổi string sang `char*` và cơ chế NUL termination. **Không giả định Java ngăn được mọi lỗi từ thư viện native** chỉ nhờ việc Java String giữ nguyên độ dài.

## 11. Go: path string và hệ điều hành

Go string có thể chứa NUL:

```go
package main

import (
    "fmt"
    "strings"
)

func main() {
    value := "report\x00.png"
    fmt.Println(len(value))             // Có tính byte NUL ở giữa.
    fmt.Println(strings.ContainsRune(value, '\x00'))
}
```

Nhưng các hàm `os.Open`/`os.OpenFile` dựa trên filesystem của hệ điều hành sẽ **không thể mở một filename chứa NUL**; thông thường lời gọi trả error. Các hàm xử lý path string như `filepath.Clean` không được xem là sanitizer cho untrusted paths.

### Validate file ID trước I/O

```go
package storage

import (
    "errors"
    "path/filepath"
    "regexp"
)

var fileIDPattern = regexp.MustCompile(`^[0-9a-f]{32}$`)

func StoredPath(trustedRoot, fileID string) (string, error) {
    if len(fileID) != 32 || !fileIDPattern.MatchString(fileID) {
        return "", errors.New("INVALID_FILE_ID")
    }
    return filepath.Join(trustedRoot, fileID+".bin"), nil
}
```

Với grammar chỉ gồm 32 ký tự hex ASCII, việc dùng `^...$` trên Go regexp tương ứng toàn chuỗi theo trường hợp này; nếu cần chính sách full match tổng quát, có thể kiểm tra span hoặc dùng anchors tuyệt đối do engine hỗ trợ. Code này **không** kiểm tra quyền, root ownership, race conditions hay loại file; nó chỉ minh họa **không đưa raw path tới filesystem**.

### PHP và các framework khác

Ở các runtime mới, một số hàm file của PHP và frameworks khác cũng từ chối path chứa NUL. **Hành vi lịch sử của các phiên bản cũ không được coi là hành vi hiện tại**. Khi gặp tài liệu hoặc thử nghiệm “%00 bypass”, hãy xác minh chính xác **ngôn ngữ, version, API và lớp native** thay vì sao chép kết luận cũ sang hệ thống đang chạy.

## 12. C/FFI: kiểm tra byte NUL trước khi bàn giao cho API

Nếu một API nhận buffer có **chiều dài tường minh**, hàm kiểm tra nên hoạt động trên đúng số byte đó. Ví dụ C:

```c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

/* raw trỏ tới len byte hợp lệ; không giả định có NUL terminator. */
bool path_bytes_are_acceptable(const char *raw, size_t len) {
    if (raw == NULL || len == 0 || len > 255) {
        return false;
    }
    /* Reject NUL bên trong bất kỳ byte nào được nhận. */
    if (memchr(raw, '\0', len) != NULL) {
        return false;
    }
    return true;
}
```

`memchr(raw, '\0', len)` kiểm tra **đúng len bytes** thay vì dừng sớm như `strlen`. Điều này giúp phát hiện NUL trong input trước khi truyền cho API khác.

**Đừng nhầm với một path validation hoàn chỉnh:** hàm trên chưa xét UTF-8 encoding, path separators, directory traversal, reserved filenames, symlinks hay authorization. Nếu caller muốn chuyển buffer thành C string, còn phải tạo buffer có **terminator ở cuối được cấp phát an toàn** và không được thay đổi length khi copy.

### Quy tắc khi thiết kế FFI boundary

- Contract phải ghi rõ input là **buffer + length** hay **NUL-terminated string**.
- Nếu không cho phép NUL trong tên file, reject tại boundary **trước** chuyển đổi.
- Không dùng `strlen` để kiểm tra một buffer không chắc chắn đã NUL-terminated.
- Không làm mất thông tin độ dài khi đưa từ chuỗi high-level xuống native.
- Không tự xóa NUL để “cứ tiếp tục mở file”.
- Xử lý lỗi native an toàn; không có fallback bỏ qua validation.

Ở những boundary này, **sự nhất quán giữa validation và use** quan trọng hơn một danh sách payload cụ thể.

## 13. Thiết kế ưu tiên: file ID thay vì đường dẫn do user tự chọn

Cách đơn giản nhất để giảm phụ thuộc vào mọi trường hợp NUL/path traversal là **không nhận một raw filesystem path từ client** nếu nghiệp vụ không cần.

Thay vì:

```http
GET /api/download?path=reports/2026/summary.pdf
```

hãy thiết kế:

```http
GET /api/files/7d9e3c91d4a8417fa45c6b139bf1a027
```

Backend quản lý **mapping**:

| Thuộc tính | Ai quyết định? | Mục đích |
| --- | --- | --- |
| `fileId` | Server tạo hoặc xác minh UUID/opaque ID | Chọn record logic, không chọn pathname tùy ý |
| `ownerId` / `tenantId` | Authentication và backend data model | Authorization |
| `storageKey` | Storage service tạo, không từ raw filename | Vị trí lưu thực tế |
| `originalFilename` | Metadata do client có thể cung cấp | Chỉ hiển thị/download theo policy |
| `contentType` | Hệ thống kiểm tra qua parser/magic và policy | Cách phục vụ nội dung |
| `size` / checksum | Server tính sau khi nhận file | Quota/integrity |
| `status` | Backend workflow | Quét, phê duyệt, quarantine, xóa |

Đường xử lý:

```mermaid
flowchart LR
    A["Client gửi fileId"] --> B["Schema / ID validation"]
    B --> C["Authenticate + authorize object & tenant"]
    C --> D["Tra metadata/storageKey do server sở hữu"]
    D --> E["Mở handle qua storage policy"]
    E --> F["Kiểm tra file type / content-disposition"]
    F --> G["Stream kết quả có hạn mức"]
    A -.-> X["Client không được gửi arbitrary pathname"]
```

### Vì sao cách này ngăn nhiều lỗi cùng lúc?

Một file ID được map từ database/storage có **không gian ký tự hẹp**, có thể không chứa NUL, `..` hoặc path separator. Điều quan trọng hơn: người gọi **không có quyền quyết định pathname** hoặc extension thực tế. Backend biết ID nào thuộc tenant nào, đường dẫn nào được phép và loại xử lý nào phù hợp.

Tuy nhiên, ID format **không thay authorization**. Một người dùng có thể biết file ID của người khác. Vì vậy kiểm tra quyền theo **principal + action + file record + tenant + trạng thái** trước khi trả nội dung; với delete/overwrite, xác minh tại thời điểm ghi để tránh TOCTOU nghiệp vụ.

### Storage key do server tạo và original filename là hai thứ khác nhau

Một file upload mang tên `invoice.pdf` nhưng server có thể lưu thành `<random-id>.bin` hoặc object key đã được kiểm soát. Tên gốc được lưu làm metadata để hiển thị, không tự trở thành path hoặc shell argument. Khi tạo header `Content-Disposition`, dùng helper encoder đúng chuẩn, không ghép raw tên gốc vào header string.

## 14. Nếu bắt buộc nhận filename: chính sách rõ ràng thay vì blacklist tùy ý

Một số chức năng cho phép người dùng chọn **tên file trong workspace** hoặc sửa tên tài liệu. Khi đó cần contract **cụ thể và có thể kiểm thử**:

1. Chỉ nhận **một tên file thành phần** (*basename*) hay cho phép **relative path có nhiều segment**?
2. Có cho thư mục con, dấu chấm, khoảng trắng, dấu tiếng Việt, ký tự Unicode hoặc hidden files không?
3. Có giới hạn byte length của tên file, tổng path length và số segment không?
4. Có cấm tên `.`, `..`, empty basename, separator, NUL và control characters không?
5. Trên Windows, có cần xét **reserved device names**, trailing dot/space, ADS với dấu hai chấm, UNC paths hoặc drive syntax không?
6. Có normalize Unicode/case, xử lý collisions và áp filesystem-specific rules không?
7. User có quyền tạo/xóa file trong thư mục được chọn không?

### Đừng áp một regex filename toàn cầu

Một regex `^[A-Za-z0-9_.-]+$` có thể phù hợp cho **server-managed artifact IDs** nhưng sẽ từ chối nhiều tên file hợp lệ có dấu tiếng Việt hoặc ký tự khác. Ngược lại, `.*` có thể chấp nhận NUL/path separators nếu không kiểm soát riêng. Quy tắc phải xuất phát từ **sản phẩm và filesystem thực**, không chỉ danh sách “ký tự tấn công”.

### Ví dụ khi chỉ cho tên ASCII có cấu trúc hẹp

```python
import re

SIMPLE_EXPORT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")

def export_basename(raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError("INVALID_EXPORT_NAME")
    if SIMPLE_EXPORT_NAME.fullmatch(raw) is None:
        raise ValueError("INVALID_EXPORT_NAME")
    return raw

assert export_basename("report_2026") == "report_2026"
for invalid in ["a\x00b", "../etc", "report.pdf", "a/b", ""]:
    try:
        export_basename(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("EXPECTED_REJECT")
```

Ví dụ chỉ phù hợp cho **một export basename do sản phẩm chọn không cho dấu chấm/Unicode**. Đừng sao chép nó cho `originalFilename` của tài liệu đa ngôn ngữ hoặc cho tên tệp hệ thống khác. Nếu cần `.pdf`, hãy **tự thêm hậu tố cố định ở server** sau khi kiểm tra basename.

### Không “đổi tên cho hợp lệ” mà không xét va chạm

Việc xóa tất cả dấu slash, NUL, dấu chấm hay thay Unicode bằng ký tự khác có thể làm **hai tên ban đầu trở thành cùng một tên**. Với dữ liệu nhạy cảm hoặc đa tenant, tránh overwrite theo tên sau biến đổi. Ưu tiên storage key ngẫu nhiên, kiểm tra collisions và quy tắc cập nhật đối tượng tại database.

## 15. Filesystem cho phép tên gì? POSIX và Windows khác nhau

Trên các filesystem Unix/POSIX thông dụng, tên của **một path component** không thể chứa **NUL** hoặc dấu separator `/`. Nhiều ký tự khác như dấu cách, newline hoặc dấu gạch chéo ngược có thể là ký tự tên file bình thường ở filesystem nhất định. Vì vậy không nên suy rằng “filesystem tự từ chối mọi control character”.

Trên Windows, các lớp Win32 và filesystem có quy tắc phức tạp hơn với slash/backslash, drive letters, UNC, reserved device names, ký tự đặc biệt, alternate data streams và trailing dot/space trong một số API. **NUL cũng không phải ký tự filename thông thường hợp lệ**. Một path validator được viết cho Linux **không tự tương thích Windows**.

| Thành phần | Tình huống cần xem xét |
| --- | --- |
| POSIX `/` | Phân tách path components; một filename component không chứa `/` |
| Windows `\` và `/` | Các API có thể dùng làm path separators |
| `..` và `.` | Có nghĩa điều hướng path components, không phải “tên tùy ý” ở mọi nơi |
| NUL | Không hợp lệ trong tên file thông thường; native C-string boundary quan trọng |
| Windows drive/UNC | Có thể dẫn tới nơi ngoài root mong đợi nếu nhận raw path |
| Symlinks/junctions | Đường dẫn logic có thể trỏ tới đối tượng thực ở nơi khác |
| Case sensitivity | Có thể khác giữa hệ điều hành, mount, volume và cấu hình |
| Unicode normalization | Có thể khác theo filesystem/ứng dụng |

### Không lấy `basename()` làm bằng chứng path đã an toàn

`basename` hoặc `Path.getFileName` chỉ tách thành phần cuối theo cách hiểu path của **thư viện và nền tảng**. Nếu một đầu vào được parse như Linux path nhưng được dùng trên Windows, dấu backslash có thể mang ngữ nghĩa khác. Một component khác còn có thể decode hoặc normalize lần nữa.

Với file upload, chỉ dùng tên gốc để **hiển thị như dữ liệu**. Với file read/write, nên dùng ID và root trusted. Không dựa vào một hàm `basename` duy nhất để chứng minh không có directory traversal, NUL hoặc thay đổi file đích.

## 16. Root confinement, canonical paths và giới hạn của phép kiểm tra chuỗi

Nếu nghiệp vụ cần mở **relative paths** dưới một thư mục gốc, ứng dụng có thể thử:

```python
# Anti-pattern: kiểm tra bằng tiền tố chuỗi không đủ.
if str(candidate_path).startswith(str(storage_root)):
    open(candidate_path, "rb")
```

So sánh string prefix có thể nhầm `/srv/app/files` và `/srv/app/files-other`. Một kiểm tra dựa trên path components như `os.path.commonpath` hoặc `Path.relative_to` phù hợp hơn để đánh giá quan hệ path; nhưng **chúng cũng không tự giải quyết symlink hoặc race condition** nếu attacker có thể thay filesystem entries.

### Canonicalization phải nhất quán

Một thiết kế có thể cần:

1. Parse/normalize relative path bằng thư viện của đúng hệ điều hành.
2. Reject NUL, absolute paths ngoài contract, `..` nếu không cần, separators ngoài policy và tên không phù hợp.
3. Resolve path dưới trusted root và xác định boundary ở dạng path components hoặc handle.
4. **Không dùng string đã kiểm tra để mở một path khác sau các bước decode/normalize tiếp theo**.
5. Hạn chế quyền ghi vào root và các thư mục cha, để attacker không thể thay symlink/entry trong lúc kiểm tra.

### Symlink race/TOCTOU

```text
T1: Ứng dụng resolve /safe/tenant/report.pdf → bên trong root
T2: Thành phần có quyền ghi thay path/symlink
T3: Ứng dụng open("/safe/tenant/report.pdf") → có thể trỏ đối tượng khác
```

Đây là **time-of-check-to-time-of-use (TOCTOU)**. Một câu lệnh `realpath`/`resolve` trước khi `open` không tự ngăn được race nếu bên dưới có những entry do attacker quản lý.

### Dùng directory handle khi nền tảng hỗ trợ

Trong môi trường Linux/POSIX phù hợp, API tương đối theo **directory file descriptor** như `openat` (hoặc tùy trường hợp `openat2` với các resolve restrictions) giúp giảm sai lệch root/path. Ví dụ Python có `dir_fd` trên những nền tảng hỗ trợ, khi ứng dụng **chỉ mở một filename component** từ file ID:

```python
import os
import re

FILE_ID = re.compile(r"[0-9a-f]{32}")

def open_one_component(root_directory: str, file_id: str) -> int:
    if not isinstance(file_id, str) or FILE_ID.fullmatch(file_id) is None:
        raise ValueError("INVALID_FILE_ID")
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise RuntimeError("PLATFORM_NEEDS_DIFFERENT_FILE_POLICY")

    directory_fd = os.open(
        root_directory,
        os.O_RDONLY | os.O_DIRECTORY,
    )
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW
        return os.open(file_id + ".bin", flags, dir_fd=directory_fd)
    finally:
        os.close(directory_fd)

# Caller phải đóng descriptor trả về bằng os.close(fd).
```

**Giới hạn quan trọng:** Đây là ví dụ **chỉ cho một filename component**, tránh đường dẫn có slash nhờ grammar ID, và `O_NOFOLLOW` kiểm soát **symlink ở component cuối**; nó **không** tự chặn symlink trong mọi path nhiều cấp hoặc thay đổi entry nếu root writable không được bảo vệ. Các API `dir_fd`/`O_NOFOLLOW` phụ thuộc hệ điều hành/triển khai. Thiết kế production vẫn phải dùng **storage root trusted, quyền filesystem, object authorization, fstat/metadata checks khi cần, quotas** và kiểm thử cụ thể theo môi trường.

Nếu cần traversal an toàn qua **nhiều thư mục**, Linux `openat2` có những khả năng như `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT`, `RESOLVE_NO_SYMLINKS` với chính sách riêng, nhưng cần xác minh kernel, cách sử dụng, tính khả dụng và fallback. Đừng tự giả định một flag chung chạy được trên mọi OS.

## 17. Upload, archive và parser: NUL có thể nằm trong metadata, không chỉ URL

Nội dung upload có thể mang:

- Tên file gốc trong multipart form metadata.
- Tên entry của archive, ví dụ một file trong ZIP/TAR.
- Metadata đường dẫn từ manifest, CSV hoặc JSON file.
- Path trong tài liệu xuất bởi tool khác hoặc job xử lý hàng loạt.
- URL/filename do một service upstream, CMS hoặc AI tạo.

### Archive entry names cần xử lý riêng

Định dạng lưu trữ có thể dùng **trường filename có độ dài, trường kết thúc bằng NUL hoặc cấu trúc metadata đặc thù**. Một archive extractor/parser có thể dùng cách diễn giải khác với ứng dụng đang review metadata. Không suy rằng cơ chế của TAR và ZIP giống nhau, hoặc rằng path được in trong danh sách là path mà extractor thực sự ghi.

Một extraction pipeline nên:

1. Dùng thư viện archive được duy trì, không tự parse header bytes bằng cách nối string.
2. Kiểm tra mỗi entry name **sau khi thư viện parse**, đúng theo API extraction thực tế.
3. Reject NUL và các path/entry ngoài contract; ngăn absolute paths, `..`, symlink/hardlink escapes theo chính sách.
4. Giới hạn tổng kích thước sau giải nén, số entries, độ sâu và compression ratio.
5. Extract vào khu vực cách ly, không có quyền ghi đè file nhạy cảm.
6. Không tự động thực thi tệp/script/plugin lấy từ archive.
7. Kiểm tra các entry được tạo và quyền truy cập của job trước khi publish.

Lỗi trong thư viện archive parser có thể phát sinh ngoài NUL (zip slip, symlink escape, archive bomb). **Một check NUL đơn độc không đủ** cho một tác vụ giải nén an toàn.

### Multipart filename và Content-Disposition

Một client có thể đề nghị tên file trong header `Content-Disposition` của phần multipart. Parser web framework sẽ diễn giải field này theo chuẩn của nó; ứng dụng cần coi **filename là untrusted metadata**. Không dùng filename để tạo path lưu thật; dùng random ID và lưu tên gốc làm text. Khi tải file về, tạo response `Content-Disposition` bằng helper của framework để encode tên an toàn; không nối raw input thành HTTP header.

### Xác thực loại file không chỉ dựa extension

Nếu ứng dụng cho PNG/JPEG, cần kiểm tra quota, content type thực qua parser/file signature phù hợp, xử lý thư viện ảnh trong môi trường giới hạn và tránh phục vụ upload HTML/SVG nguy hiểm trên cùng origin. Tên `photo.png` không tự chứng minh file an toàn; cũng không chứng minh owner được phép upload hay đọc tài nguyên.

## 18. Không cấm NUL trong mọi dữ liệu: nội dung nhị phân khác tên file

Một điểm rất dễ nhầm khi triển khai là **“mọi byte 0 đều nguy hiểm”**. Điều này không đúng.

NUL hoàn toàn có thể xuất hiện trong:

- Nội dung file nhị phân, ảnh, PDF, ZIP, database BLOB hoặc protobuf.
- Byte arrays hoặc network packets được xử lý bằng contract **buffer + length**.
- Một chuỗi text dùng cho kiểm thử hoặc một định dạng nội bộ cho phép U+0000 có chủ đích.

**Điều cần cấm ở đây là NUL trong phần dữ liệu được diễn giải như *filesystem pathname* hoặc *filename metadata* khi contract không cho phép.** Nếu ứng dụng tự xóa mọi byte 0 khỏi file upload, nó sẽ làm **hỏng dữ liệu nhị phân**.

```python
# Nội dung file nhị phân có byte 0 và không tự là lỗ hổng.
content = bytes([0x89, 0x50, 0x4E, 0x47, 0x00, 0x01])
assert b"\x00" in content

# Nhưng tên path do client đưa tới filesystem không cho NUL.
unsafe_filename = "picture\x00.png"
assert "\x00" in unsafe_filename
```

### Ranh giới phải được đặt theo *loại dữ liệu*

| Đầu vào | Có thể cho NUL không? | Vì sao? |
| --- | --- | --- |
| Raw file bytes | **Có**, nếu định dạng nội dung cho phép | Bytes là data, không phải pathname |
| Hash/checksum bytes | Có thể, theo định dạng | Kích thước và phép băm quyết định |
| Opaque file ID dạng ASCII | **Không**, nếu grammar đã định | NUL ngoài hợp đồng |
| Local filesystem path | **Không** trong các API file thông thường | Filename/path không chứa NUL |
| JSON field mô tả file | Theo contract, thường không cho U+0000 | Chuỗi mô tả để hiển thị/đặt tên |
| Application log text field | Có thể được nhận như dữ liệu nhưng phải encode | Tránh phá log framing |
| C buffer + length | Có thể tùy contract | Không được tự đổi sang C string mà không kiểm tra |

Điểm cốt lõi của injection prevention là **không để data đổi vai trò thành syntax hoặc identity ngoài ý định**. Không có quy tắc “remove all NUL from all input” chung cho mọi sản phẩm.

## 19. Path đưa sang shell, CLI hoặc tool ngoài: NUL không phải rủi ro duy nhất

Một ứng dụng có thể mở file an toàn nhưng sau đó dùng tên file trong dòng lệnh:

```python
# KHÔNG AN TOÀN: không ghép raw filename vào shell source.
# subprocess.run("convert " + user_filename + " output.png", shell=True)
```

Ngay cả nếu input đã bị từ chối NUL, một tên file có dấu cách, quote, dấu `-` ở đầu hoặc các metacharacters khác có thể bị shell/CLI parser diễn giải theo cách không mong muốn.

### Dùng argv và tool-specific policy

```python
import subprocess

def convert_image(
    trusted_input_path: str,
    trusted_output_path: str,
) -> None:
    subprocess.run(
        [
            "/usr/bin/convert",
            trusted_input_path,
            trusted_output_path,
        ],
        check=True,
        shell=False,
        timeout=15,
    )
```

Đoạn ví dụ tập trung vào việc không dùng shell string. **Chưa đủ để xem là command invocation an toàn trong mọi trường hợp**: công cụ có thể hiểu một argument bắt đầu bằng `-` là option, có syntax riêng cho tên file, hỗ trợ URI/protocol và tác động tới filesystem/network. Trong production nên dùng **file ID/server-owned paths**, fixed executable/flags, đối số chỉ thuộc grammar được cho phép, hạn mức tài nguyên và sandbox/quyền tối thiểu. Nếu tool có `--` separator, chỉ dùng khi đã xác minh parser của tool thực sự hỗ trợ, đúng vị trí.

### NUL có thể gây lỗi ngay tại process API

Nhiều process APIs sử dụng NUL-terminated strings để bàn giao arguments/environment cho hệ điều hành và **từ chối NUL trong một argument**. Không thử “escape NUL để shell nhận” làm biện pháp phòng vệ; input path có NUL phải bị reject trước khi đưa vào tool.

**Hai ranh giới khác nhau**:

- **Null byte/path boundary:** cùng một tên file không được bị cắt/nghĩa khác khi đi qua API.
- **Command/argument boundary:** một filename hợp lệ vẫn không được trở thành shell syntax hoặc CLI option có quyền ngoài dự kiến.

## 20. Template, static file và download: khi path được dùng như nguồn nội dung

Null byte thường được nhắc trong các câu chuyện **file inclusion** và **extension bypass**. Một server có thể lấy `view` từ query string rồi chọn template:

```python
# Không nên compile/load template path tùy ý từ user:
# template = env.get_template(request.args["view"] + ".html")
```

Ngay cả khi API từ chối NUL, việc cho user chọn **template path** vẫn có thể tạo rủi ro traversal, đọc tài nguyên ngoài menu hoặc truy cập template nội bộ. Cách thiết kế rõ ràng hơn là:

```python
VIEW_TEMPLATES = {
    "home": "public/home.html",
    "help": "public/help.html",
    "faq": "public/faq.html",
}

def select_template(view_key: object) -> str:
    if not isinstance(view_key, str) or view_key not in VIEW_TEMPLATES:
        raise ValueError("UNKNOWN_VIEW")
    return VIEW_TEMPLATES[view_key]
```

Ở đây input chỉ chọn **business key**, không tạo raw template path. Các template source phải do ứng dụng quản lý; dữ liệu user được truyền làm **context value**, không trở thành code template.

### Static serving và download helpers

Framework thường có API phục vụ file, trả attachment và xử lý đường dẫn an toàn hơn việc tự `open` một raw path, nhưng **khả năng bảo vệ phụ thuộc cấu hình**: root directory, symlink behavior, directory listing, static mount, path decoding, HTTP headers và quyền trên đối tượng.

Đừng dùng một URL như `/files?path=/srv/app/private/...` để cho caller chọn arbitrary disk path. Dùng file ID và service kiểm tra quyền; nếu cần hỗ trợ thư mục, thiết kế **virtual path namespace** và root confinement rõ ràng.

### File response khác HTML output

Một tên file hiển thị có thể chứa các ký tự HTML-like hoặc header-special. Khi liệt kê file trong UI, dùng text node/HTML autoescaping. Khi trả download, dùng helper `Content-Disposition`/filename encoding. Khi truy vấn metadata, dùng SQL parameters. **Một phép lọc NUL không thay các encoding theo ngữ cảnh này.**

## 21. Xử lý lỗi, logging, hạn mức và tránh fallback không an toàn

Khi nhận filename/path chứa NUL hoặc ký tự ngoài contract, server thường nên **từ chối trước I/O**, trả mã lỗi ổn định và không làm phát sinh read/write/delete.

| Sự cố | Phản hồi phù hợp | Cách làm cần tránh |
| --- | --- | --- |
| NUL trong file ID | `400`/`422` tùy API contract | Xóa NUL và tiếp tục dùng path khác |
| NUL bị native API reject | Map sang lỗi hợp lệ, không lộ internals | Catch rồi gọi fallback raw C/path API |
| Path traversal | Deny theo policy, không mở file | Chỉ kiểm tra `startswith(root)` bằng string |
| File ID đúng grammar nhưng sai tenant | `403`/`404` theo policy | Coi ID match regex là đủ quyền |
| File không tồn tại | `404`/lỗi nghiệp vụ phù hợp | Thử những vị trí khác ngoài root |
| Symlink hoặc entry không cho phép | Reject, không tự theo link | Bỏ `O_NOFOLLOW` nếu gặp lỗi |
| Metadata upload không hợp lệ | Reject hoặc giữ text theo contract | Dùng raw filename để tạo path |
| Thư viện xử lý file lỗi | Log mã lỗi có kiểm soát | Chạy tool với quyền rộng hơn để “thử lại” |
| Request/file quá lớn | Từ chối theo quota/streaming | Đọc hết vào RAM rồi mới kiểm tra |

### Log file paths có thể lộ thông tin nhạy cảm

Không đưa nguyên pathname nội bộ, token, cookie, stack trace hoặc nội dung tài liệu vào lỗi công khai. Có thể log structured event với `correlationId`, loại lỗi, `fileId` khi policy cho phép và mã `INVALID_FILE_ID`/`PATH_NOT_ALLOWED`. Không log nguyên raw input chứa NUL/newline vào **plain text log**, vì có thể làm sai log framing.

```json
{
  "eventType": "file.read.rejected",
  "reason": "INVALID_FILE_ID",
  "requestId": "req-7d2a",
  "resourceKind": "user-upload"
}
```

Không tự thêm nguyên full path vào JSON để “dễ debug” nếu nó chứa thông tin tenant hoặc cấu trúc hạ tầng không cần thiết. **Escape newline khi ghi log** và hạn chế nội dung nhạy cảm là vấn đề riêng, không thay validation path.

### Giới hạn tài nguyên và quyền hệ thống

Nếu một attacker có thể thử vô số path/IDs, cần rate limiting, không tiết lộ quá mức về sự tồn tại của file, giới hạn mở file đồng thời, quota upload/download và timeout cho các tool xử lý. Process phục vụ file nên chạy theo **least privilege**, không có quyền đọc các tệp OS hoặc secrets không phục vụ nghiệp vụ. Nhờ đó, nếu còn một lỗi parser, **phạm vi tác động** được giảm.

## 22. Ma trận kiểm thử NUL, encoding và file access

Bộ kiểm thử cần chứng minh **không có path truncation, không có I/O trái phép và không có parser mismatch**, thay vì chỉ xem ứng dụng có trả `400` cho chuỗi `%00` hay không.

| Nhóm | Test input hoặc điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| File ID hợp lệ | 32 ký tự hex ASCII | Chấp nhận sau authentication/authorization |
| Thiếu file ID | Không có key | Reject theo schema |
| Null hoặc sai kiểu | `null`, number, object, array | Reject trước I/O |
| File ID chứa NUL thật | `"a\x00b"` | Reject, không gọi filesystem |
| NUL ở đầu | `"\x00abc"` | Reject |
| NUL ở cuối | `"abc\x00"` | Reject |
| NUL ở giữa tên có hậu tố | `"report.txt\x00.png"` | Reject, không xét riêng `.png` |
| URL percent-encoded | `%00` trong query field | Kiểm tra sau URL decoding; reject NUL nếu được decode |
| Double-encoded | `%2500` | Không decode thêm ngoài contract; không biến thành NUL sau validation |
| JSON escaped NUL | `\u0000` trong JSON string | Parser tạo U+0000; schema reject cho filename/ID |
| Literal dấu gạch chéo | Văn bản `\\0` | Không nhầm với byte NUL thực; áp grammar bình thường |
| Nhiều NUL | Tên file có nhiều U+0000 | Reject |
| Bytes nhị phân | File content có `0x00` | **Không loại bỏ NUL khỏi nội dung file** |
| Raw `../` | Relative path đi lên thư mục | Reject hoặc confinement theo policy |
| Absolute path | `/etc/...` hoặc drive/UNC ngoài policy | Không được client quyết định disk path |
| Mixed separator | `/` và `\` ở input | Không bypass do OS/path parser khác nhau |
| Filename có dấu cách/dấu tiếng Việt | Tên hiển thị hợp lệ | Render như text, không tự biến thành storage path |
| Windows reserved syntax | Device name, drive, colon, trailing dot/space | Áp platform-specific policy |
| Symlink tới file khác | Entry trong root trỏ ra ngoài | Không được mở ngoài root/policy |
| Race thay symlink/entry | File thay đổi giữa check và use | Handle/dirfd policy và quyền storage ngăn escape |
| File ID đúng grammar nhưng sai tenant | ID của người dùng khác | Authorization deny, không đọc bytes |
| Extension sai nội dung | Filename `.png` nhưng bytes không phải ảnh được phép | Parser/type validation reject |
| Multipart filename chứa NUL | Metadata trong upload | Không làm thay storage key hay header |
| Archive entry có path ngoài root | Entry traversal/symlink | Extraction reject, không ghi file ngoài staging |
| Truyền filename tới CLI | Filename bắt đầu bằng `-` hoặc có shell syntax | Không biến thành flag/shell command |
| Native/FFI boundary | Buffer chứa NUL nhưng length lớn hơn prefix | FFI reject trước C string conversion |
| File không tồn tại | ID hợp lệ nhưng chưa có file | Lỗi nghiệp vụ ổn định; không thử path khác |
| File vượt quota | Bytes hoặc số lượng file quá giới hạn | Reject theo quota, không xử lý vô hạn |
| Log/raw error | NUL/newline trong input bị reject | Không lộ filesystem path/stack trace/secret |

### Xác định *điều kiện đủ* để kết luận

Một response `400` hoặc exception của file API là **bằng chứng ứng dụng đã từ chối input ở đường thử**. Nó không tự khẳng định tất cả worker, archive extractors, thư viện C hoặc endpoint download khác có cùng kiểm soát. Ngược lại, một parser **lưu được U+0000 trong string** không có nghĩa nó đã mở file bị cắt tên.

Kết luận kỹ thuật nên nói rõ: **source → parse/decode → validation → native/file API → filesystem object → side effect**. Muốn xác minh một lỗi thực, phải chứng minh **đối tượng file được dùng không phải đối tượng được phép theo policy**.

## 23. Unit tests Python: reject NUL trước mọi file operation

Ví dụ sau dùng `pytest` và hàm `storage_path` đã định nghĩa ở phần 8. Test không cần mở một file nhạy cảm nào:

```python
from pathlib import Path
from urllib.parse import unquote
import pytest

TEST_ROOT = Path("/test-owned-private-storage")
VALID_ID = "a" * 32

@pytest.mark.parametrize("bad_id", [
    "",
    None,
    123,
    "a\x00b",
    "\x00" + "a" * 32,
    "a" * 32 + "\x00",
    "a" * 31 + "\x00",
    "../etc",
    "a/b",
    "a\\b",
    "A" * 32,
])
def test_invalid_id_is_rejected_before_path_building(bad_id):
    with pytest.raises(ValueError):
        storage_path(bad_id, TEST_ROOT)

def test_allowed_id_creates_fixed_suffix_only():
    result = storage_path(VALID_ID, TEST_ROOT)
    assert result.name == VALID_ID + ".bin"
    assert result.parent == TEST_ROOT

def test_url_decoder_produces_a_nul_that_schema_rejects():
    decoded = unquote("a%00b")
    assert "\x00" in decoded
    with pytest.raises(ValueError):
        storage_path(decoded, TEST_ROOT)

def test_double_encoding_must_have_a_declared_decode_policy():
    once = unquote("%2500")
    assert once == "%00"
    twice = unquote(once)
    assert twice == "\x00"
    with pytest.raises(ValueError):
        storage_path(twice, TEST_ROOT)

def test_binary_content_is_not_a_path():
    data = b"\x00\x01\x02\x00"
    assert data.count(b"\x00") == 2
```

Các test này kiểm tra **schema và encoding**, không phải lỗ hổng thực trong một filesystem. Chúng chủ động **không mở path chứa NUL**; mục tiêu là phát hiện input xấu trước khi tới I/O. Nếu ứng dụng cần kiểm tra đặc tính library hiện tại, hãy làm trong **test directory và môi trường cô lập**, không lấy lỗi thực tế của production làm phương pháp đoán.

### Mock I/O để khẳng định không có side effect

```python
from unittest.mock import Mock

def read_file_by_id(raw_id, repo, reader, principal):
    file_id = storage_path(raw_id, TEST_ROOT).stem
    record = repo.lookup(file_id)
    if record is None or record.owner_id != principal.id:
        raise PermissionError("FILE_NOT_ALLOWED")
    return reader(record.storage_key)

def test_bad_id_does_not_touch_repository_or_disk():
    repo = Mock()
    reader = Mock()
    principal = Mock(id="user-1")

    with pytest.raises(ValueError):
        read_file_by_id("bad\x00id", repo, reader, principal)

    repo.lookup.assert_not_called()
    reader.assert_not_called()
```

Ví dụ là mô hình service test: `repo.lookup` và `reader` đại diện cho thành phần thật của ứng dụng. **Không nên** dựa vào `Path.stem` làm ID authorization nếu schema file thực khác; test ở đây chỉ cho thấy **validation diễn ra trước** repository/file operation, còn production cần mapping record và object authorization được thiết kế rõ.

### Test với temporary directory

Nếu có test file I/O, dùng `tempfile.TemporaryDirectory` hoặc vùng test tương ứng, tạo dữ liệu giả và xóa sau test. Khi đánh giá path truncation, chỉ quan sát **đường nào được mở trong fixture thuộc quyền của bạn**; tuyệt đối không cần đọc secrets hay file hệ thống thật.

## 24. Unit tests Node.js: parse URL và chỉ nhận file ID

Ví dụ này dùng `node:test`/`node:assert/strict`. Hàm `parseFileId` lấy từ phần 9; nếu đóng gói thành module riêng, import nó từ mã nguồn đang kiểm thử.

```js
import assert from "node:assert/strict";
import test from "node:test";

const id = "a".repeat(32);

test("file ID hợp lệ được chấp nhận", () => {
  assert.equal(parseFileId(id), id);
});

test("reject NUL thật và những đường dẫn ngoài contract", () => {
  for (const value of [
    "a\u0000b",
    "\u0000" + id,
    id + "\u0000",
    "report.txt\u0000.png",
    "../outside",
    "a/b",
    "a\\b",
    "",
    null,
    { path: id },
  ]) {
    assert.throws(() => parseFileId(value), /INVALID_FILE_ID/);
  }
});

test("percent-decoding trong query được kiểm tra sau parse", () => {
  const params = new URLSearchParams("fileId=a%00b");
  const decoded = params.get("fileId");
  assert.ok(decoded.includes("\u0000"));
  assert.throws(() => parseFileId(decoded));
});

test("NUL trong bytes của file không thuộc filename policy", () => {
  const fileContent = Buffer.from([0, 1, 0, 2]);
  assert.equal(fileContent[0], 0);
  assert.equal(fileContent.length, 4);
});
```

Test browser/Node nào chỉ quan sát `URLSearchParams` là test **parse**, không chứng minh `fs.open` sẽ truncate path. Cần xác minh runtime file API bằng test fixture riêng nếu muốn đánh giá đặc điểm một phiên bản cụ thể; không nên mở path chưa tin cậy sau khi test validation đã reject.

### Sử dụng fake dependency để kiểm chứng điều kiện tiên quyết

Một route/service nên có thứ tự:

```text
1. Parse HTTP request
2. Validate file ID
3. Authenticate principal
4. Authorize ownership/tenant/resource
5. Resolve server-owned storage key
6. Open/stream với handle và quotas
```

Test spy có thể xác nhận khi bước 2 lỗi, các bước 4–6 **không được gọi**. Khi ID thuộc tenant khác, việc mở/stream cũng không xảy ra. Nếu thiết kế xác thực trước parse vì chống abuse, thứ tự chi tiết có thể khác nhưng **không có side effect trước khi đủ kiểm tra quyền** vẫn là bất biến quan trọng.

## 25. Kiểm thử tích hợp và xác minh ranh giới native/filesystem

Unit test của schema cho thấy NUL bị từ chối **tại một hàm**, nhưng chưa chứng minh mọi endpoint, worker và thư viện native đều bảo vệ giống nhau. Với hệ thống thực, thiết lập **test harness cô lập** để quan sát đúng chuỗi dữ liệu từ API đến I/O.

### Luồng kiểm tra end-to-end

```mermaid
flowchart TD
    T["Test client: %00 / JSON U+0000 / filename metadata"] --> G["Gateway / HTTP parser"]
    G --> S["App schema + file ID"]
    S --> A["AuthN / AuthZ / tenant policy"]
    A --> M["Metadata repository / storage key"]
    M --> F["Filesystem API / native library"]
    F --> O["Fixture file trong test directory"]
    S -.-> R["Reject invalid path before I/O"]
    R --> N["Spy: không mở file / không ghi / không queue"]
```

Kiểm thử cần xác định:

1. **Request bytes và decoding:** thực tế dùng URL encoded, JSON escape hay multipart? Parser trả giá trị gì cho application?
2. **Validation boundary:** NUL bị reject ở gateway, app schema hay filesystem? Nếu ở framework, application có chuyển thành lỗi có kiểm soát không?
3. **Nguồn path:** path do user quyết định hay server map từ file ID?
4. **Native boundary:** có C extension, JNI, addon, image converter, archive parser hoặc thư viện file legacy nào tham gia không?
5. **Đối tượng file:** khi request hợp lệ, file được mở có đúng ID, tenant, storage key và loại được phép không?
6. **Side effects:** khi request bị reject, không tạo file, không xóa file, không đọc file ngoài policy, không publish job và không gọi tool tốn tài nguyên.
7. **Error/observability:** không lộ path, secret, stack trace; log có schema và không bị input mới dòng làm sai event.

### Kiểm tra phiên bản runtime và native addons

Một test có kết quả “Node.js từ chối path có NUL” chỉ hỗ trợ cho **Node.js API, phiên bản, OS và đường code đang thử**. Nếu một addon native riêng xử lý path bằng `char*`, phải test chính addon đó với **giá trị logic tương đương**. Một thay đổi dependency có thể chuyển đường dữ liệu sang parser khác, nên các test cần được giữ làm **regression suite**.

### Phân biệt ba trạng thái khi kiểm thử

| Kết quả | Diễn giải hợp lý |
| --- | --- |
| API/schema reject NUL trước I/O | Phòng vệ path-field đạt yêu cầu trong đường đã thử |
| Filesystem library ném lỗi invalid path | Không có dấu hiệu truncation tại lời gọi đó; vẫn nên reject sớm |
| Một thành phần dùng file khác với file đã được kiểm tra | Có **representation mismatch** cần điều tra, xác định nguyên nhân và tác động |

Không đoán “bị RCE” chỉ từ lỗi path, và không gọi mọi exception do NUL là “khai thác thành công”. Bằng chứng của null-byte path bypass phải dựa trên **đối tượng/side effect thực tế**, không dựa vào việc chuỗi input chứa marker.

### Hạn chế phạm vi kiểm thử

Chỉ dùng **fixture files** do nhóm sở hữu và directories trong môi trường staging/test. Không thử mở các file hệ thống hoặc bí mật production để xác minh bypass. Với symlink/TOCTOU, dùng test sandbox và quyền OS phù hợp, tránh tạo race tốn CPU không kiểm soát. Có thể chứng minh tính chất an toàn bằng **design review + handle-based I/O + unit test** thay vì tấn công I/O trực tiếp.

## 26. Tình huống tự đánh giá và cách phân tích

### Tình huống A — Một ảnh có tên chứa NUL trong request

Client gửi tên `"photo\x00.png"` qua một JSON field. Backend kiểm tra tên kết thúc bằng `.png` rồi gọi thư viện mở file.

**Phân tích:** Phải xem API mở file **có nhận NUL thật không**, validate có diễn ra trên đúng representation không, và user có quyền trên file nào. Một thư viện hiện đại có thể từ chối input; một native component legacy dùng C string có thể chỉ thấy prefix. Cách sửa bền vững là **không dùng tên client làm path**, kiểm soát ID/storage key và reject NUL trước I/O.

### Tình huống B — Backend chặn nguyên chuỗi `%00`

Một API dùng `if ("%00" in raw_url) reject`, nhưng sau khi framework decode query thì còn các biểu diễn khác của NUL hoặc một worker decode lại.

**Phân tích:** Blacklist raw URL text không bảo đảm giá trị cuối cùng không chứa NUL. Cần xác định **duy nhất nơi decode**, validate trên **parsed field thực sự sử dụng** và tránh double decoding. Đừng cố liệt kê vô hạn mọi chuỗi encode có thể có.

### Tình huống C — Python mở file nhận U+0000 và ném lỗi

Ứng dụng nhận `"report\x00.png"`, gọi `open`; Python hiện đại từ chối và file không được mở.

**Phân tích:** Đây chưa phải bằng chứng có path truncation vulnerability. Nên thêm schema validation để trả lỗi ổn định và không lộ stack trace, nhưng **không mô tả đây là một bypass thành công**. Kiểm tra các đường code khác nếu có FFI/legacy library.

### Tình huống D — Gỡ bỏ NUL trước khi lưu

Developer thấy lỗi “embedded null byte” nên dùng `filename.replace("\x00", "")`.

**Phân tích:** Không nên biến một input ngoài contract thành tên file khác. Cách đó có thể tạo collisions, thay đổi tài nguyên được chọn hoặc khiến kiểm tra trước đó không còn đúng. **Reject NUL**, không âm thầm xóa rồi tiếp tục.

### Tình huống E — Tên file đã qua regex nhưng sai quyền

User A gửi một ID gồm 32 ký tự hex của file thuộc user B. Regex valid, server mở file thành công.

**Phân tích:** Đây là **broken object-level authorization/IDOR**, không phải null-byte injection. Cần authentication và authorization theo principal/tenant/resource, không chỉ grammar ID.

### Tình huống F — Check root bằng chuỗi `startswith`

Ứng dụng kiểm tra `candidate.startswith("/srv/app/files")` rồi mở path. Một path khác cùng prefix hoặc symlink có thể trỏ ngoài root.

**Phân tích:** Đây là vấn đề **root confinement/path traversal/symlink**, độc lập với NUL. Dùng canonical path components, handle-based policy khi cần và giới hạn quyền ghi vào storage. Chỉ reject NUL không đủ.

### Tình huống G — Original filename là tên có dấu tiếng Việt

Một người dùng upload `"báo cáo quý 4.pdf"`, nhưng hệ thống bắt mọi tên file chỉ gồm chữ số và ASCII.

**Phân tích:** Nếu đây là **original filename dùng để hiển thị**, policy ASCII-only có thể quá hẹp và làm giảm UX. Giữ tên dưới dạng metadata Unicode có giới hạn/encoding phù hợp, dùng storage key do server tạo. Cấm NUL/những control characters ngoài contract không đồng nghĩa cấm tất cả dấu tiếng Việt.

### Tình huống H — Archive extractor dùng parser khác với bộ kiểm tra metadata

Hệ thống liệt kê entry names từ một library, kiểm tra chuỗi, rồi extract bằng một binary/tool khác với cách diễn giải tên không giống nhau.

**Phân tích:** Đây là **parser mismatch** có thể liên quan NUL, separator, encoding hoặc links. Nên kiểm tra dữ liệu theo cùng parser/extractor được dùng, hạn chế quyền, kiểm tra mỗi entry theo policy và tránh extract trực tiếp vào thư mục nhạy cảm.

### Tình huống I — Tên file hợp lệ được đưa vào command-line tool

Tên file `-help` có thể hợp lệ theo một regex cho ID, nhưng worker đưa nó như positional argument cho tool và tool hiểu là option.

**Phân tích:** Không có NUL nhưng vẫn có **argument injection**. Dùng server-owned paths, fixed executable/argv và kiểm soát tool-specific option semantics. Validation path và CLI option parsing là hai boundary khác nhau.

### Tình huống J — Tên file có NUL nằm trong nội dung file nhị phân

Ứng dụng tải một PNG có nhiều byte `0x00` trong body. Developer định loại tất cả byte 0 trước khi xử lý.

**Phân tích:** NUL trong **nội dung nhị phân** có thể hoàn toàn hợp lệ. Không loại bỏ NUL khỏi file bytes; chỉ từ chối NUL trong **filename/path field** nếu contract không cho. Kiểm tra định dạng file và parser theo cơ chế riêng.

### Tình huống K — AI tạo đường dẫn file để xử lý

Một tác nhân AI đọc tài liệu của bên ngoài và đề nghị một path nội bộ. Backend tự mở raw path do model tạo vì “AI thuộc hệ thống”.

**Phân tích:** Đầu ra AI không có quyền cấp filesystem access. Backend chỉ nên nhận **file ID, action và phạm vi được định nghĩa**, xác minh principal/resource, không để model chọn arbitrary path. Reject NUL chỉ là một phần nhỏ; **tool authorization và sandbox** mới bảo vệ toàn diện.

### Tình huống L — Symlink thay đổi sau khi kiểm tra `realpath`

Ứng dụng kiểm tra canonical path dưới root rồi delay trước khi mở. Trong lúc đó một thành phần khác có quyền ghi thay đổi symlink.

**Phân tích:** Kiểm tra `realpath` có thể đúng tại thời điểm check nhưng sai khi use. Đây là **TOCTOU**; cần giảm quyền ghi trong storage và dùng file/directory handle với policy kernel/API phù hợp. Một regex NUL không giải quyết race này.

## 27. Checklist code review cho Null byte trong file/path

### Xác định dữ liệu và điểm giao nhau

1. Có field nào là **file ID, original filename, relative path, absolute path hay binary file content** không? Đã phân biệt chúng về contract chưa?
2. Các nguồn HTTP query/form/JSON, upload metadata, DB, queue, archive và AI output có được coi là **untrusted** khi dùng làm path không?
3. Có biết **nơi URL/JSON decoding và Unicode normalization diễn ra**, tránh decode hai lần sau validation không?
4. Có kiểm tra **U+0000/NUL thực**, không chỉ literal `%00` hoặc văn bản `\\0` không?
5. NUL trong path/filename field có bị **reject**, không bị âm thầm strip/truncate không?
6. Có giữ nguyên NUL trong **binary content** khi định dạng file cho phép không?
7. Có FFI/C extension/JNI/native addon hoặc parser legacy nào nhận `char*`/NUL-terminated string không?
8. Các tầng validate và use có diễn giải **cùng đối tượng/cùng chuỗi** ở mức bytes/canonical representation không?

### Quản lý filesystem và quyền

9. Có thể thay raw filename/path bằng **server-owned file ID và metadata mapping** không?
10. Storage root và object keys có do **server quản lý**, không lấy từ request/header/config có thể bị sửa bởi caller không?
11. File ID có schema full-match/độ dài và **object-level authorization** theo principal/tenant/action không?
12. Có ngăn absolute paths, traversal components, separators, paths vượt root và reserved names theo OS không?
13. Có tránh `startsWith(root)` dạng string như bằng chứng confinement không?
14. Symlinks/junctions/hardlinks và race giữa resolve/open có được xét theo threat model không?
15. Với multi-component paths, có dùng API handle-based/confinement và flags có **hiệu lực trên đúng OS** không?
16. Có hạn chế quyền ghi vào root/parent, permissions của process và quyền phục vụ file không?
17. Có kiểm tra filename/extension **khác với file content type, authorization và download headers** không?

### Downstream và vận hành

18. Archive extraction có kiểm tra từng entry, chặn traversal/link escape và có quotas không?
19. Filename/path đưa vào shell/CLI có được chuyển qua fixed argv, tránh command/option injection không?
20. Template/static file serving có dùng resource ID/allowlist thay raw include path không?
21. Display filename có dùng HTML escaping/text node, không biến metadata thành HTML source không?
22. `Content-Disposition` có được encode bằng helper, không nối raw original filename vào HTTP header không?
23. Invalid paths có **fail closed**, không retry bằng API yếu hơn hoặc tự bỏ NUL không?
24. Lỗi/log có tránh lộ absolute path, secrets, stack trace và newline/control characters không?
25. Có áp request/file size limits, rate limits, concurrency quota, scanner/decoder isolation khi cần không?

### Kiểm thử và bằng chứng

26. Unit tests có NUL ở đầu/giữa/cuối, `%00`, `%2500`, JSON `\u0000`, type mismatch và binary body không?
27. Test có xác minh **không có filesystem/database/job side effect** khi input bị reject không?
28. Có test ID hợp lệ nhưng **không đủ quyền** và file không tồn tại không?
29. Có test thật trong **temporary directory** để quan sát mở file đúng object thay vì chỉ kiểm tra HTTP status không?
30. Nếu có native/FFI, có test tại chính boundary đó và ghi nhận runtime/version/OS không?
31. Nếu có symlink/archive handling, đã test phù hợp threat model trên nền tảng triển khai chưa?
32. Khi cập nhật framework, runtime, storage SDK hoặc parser archive, có regression tests cho NUL/path boundary không?
33. Báo cáo bảo mật có phân biệt **input chứa NUL**, **API reject NUL** và **bypass thực sự đã chứng minh** không?

## 28. Kết luận

**Null byte không phải “ký tự thần kỳ” luôn giúp vượt qua kiểm tra file.** Nó là một byte có ý nghĩa đặc biệt trong nhiều **C-string/native APIs**. Rủi ro xuất hiện khi một tầng kiểm tra chuỗi theo **chiều dài tường minh**, còn tầng sử dụng lại **cắt tại NUL**, hoặc khi dữ liệu bị decode/biến đổi sau validation.

Chiến lược phòng vệ bền vững:

- **Hiểu representation:** phân biệt byte `0x00`/U+0000 thực, text `\\0`, URL `%00` và JSON escape.
- **Reject NUL trong pathname/filename fields** theo contract, không xóa/truncate rồi tiếp tục.
- **Không dựa vào path raw từ client:** ưu tiên file IDs, storage keys và paths do server tạo.
- **Bảo vệ toàn tuyến:** parse/decode một cách có chủ đích, validation trên giá trị dùng thật, object authorization, filesystem confinement và FFI contract nhất quán.
- **Không đánh đồng NUL với các lỗi khác:** path traversal, symlink TOCTOU, MIME confusion, argument injection và template inclusion đều có cơ chế riêng.
- **Bảo vệ nội dung và output:** file bytes có thể chứa NUL hợp lệ; tên file để hiển thị/download cần encoding theo context.
- **Kiểm thử qua ranh giới thật:** không có I/O khi reject, không dùng sai file ID, không lộ dữ liệu tenant khác, không mở đối tượng khác với đối tượng được cấp quyền.

**Ghi nhớ:** *Bảo mật file/path không dừng ở việc chặn `%00`. Điều cốt lõi là mọi tầng phải đồng ý một giá trị biểu diễn **tài nguyên nào**, và tài nguyên đó chỉ được đọc/ghi khi đã được phép.* NUL là một bài học điển hình về sự nguy hiểm của **representation mismatch** giữa các API, và về lý do thiết kế file access có cấu trúc luôn đáng tin hơn việc tự “làm sạch” tên file.
