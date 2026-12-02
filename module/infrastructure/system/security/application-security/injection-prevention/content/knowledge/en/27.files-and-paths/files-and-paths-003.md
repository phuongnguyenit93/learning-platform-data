# File path allowlist: chỉ cho phép truy cập tệp thuộc phạm vi được phê duyệt

## 1. File path allowlist là gì?

**File path allowlist** là chính sách chỉ cho phép ứng dụng truy cập **những tệp hoặc vùng lưu trữ đã được xác định trước**, thay vì để dữ liệu không tin cậy tự quyết định đường dẫn mà process sẽ mở, ghi, xóa hoặc liệt kê. Mục tiêu không chỉ là kiểm tra tên file “trông có vẻ hợp lệ”, mà là giữ ranh giới giữa **yêu cầu nghiệp vụ** và **quyền truy cập hệ thống tệp**.

Ví dụ, một API tải tài liệu chỉ có ba lựa chọn: “điều khoản”, “hướng dẫn”, “biểu mẫu”. Client không cần gửi đường dẫn tuyệt đối hay tương đối. Nó chỉ gửi **document key** như `terms`; server tra một bảng ánh xạ cố định đến `terms-v2.pdf` trong thư mục được quản lý, kiểm tra quyền rồi mới mở tệp.

Ngược lại, nếu API nhận `?file=...` và gọi trực tiếp `readFile(file)`, client đang có cơ hội tác động đến đường dẫn mà process có thể đọc. Các chuỗi chứa `../`, dấu phân cách không đồng nhất, đường dẫn tuyệt đối, symlink hoặc biểu diễn đã encode có thể đưa truy cập vượt khỏi thư mục dự định nếu ứng dụng chỉ lọc bằng chuỗi đơn giản.

Bài **“File path allowlist”**, thuộc chương **File và path** của mô-đun **Injection Prevention**, tập trung vào cách thiết kế **danh sách đường dẫn/tệp được phép** và xác thực đúng tài nguyên cuối cùng được mở. Cùng với SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, đây là một trường hợp dữ liệu không tin cậy **được nâng quyền thành chỉ dẫn truy cập tài nguyên**. Nhưng khác với SQL injection, phòng vệ ở đây gắn với **định danh tệp, cơ chế resolve path, quyền filesystem và thời điểm mở file**.

### Mục tiêu học tập

Sau bài này, bạn cần có thể:

1. Phân biệt **file ID allowlist**, **tên file allowlist**, **allowed directory root** và **extension allowlist**.
2. Biết khi nào chỉ cần ánh xạ một ID nghiệp vụ sang tên tệp do server định nghĩa, không cần nhận raw path.
3. Hiểu cách `normalize`, `resolve`, `toRealPath`/`realpath` và so sánh **path components** khác với kiểm tra tiền tố chuỗi.
4. Nhận diện các trường hợp `..`, absolute path, URL-encoded path, Unicode, Windows drive/UNC, symlink và path alias.
5. Hiểu vì sao **TOCTOU** (*time-of-check to time-of-use*) khiến kiểm tra path rồi mở file không luôn đủ.
6. Thiết kế đọc file, tải file, ghi file hoặc giải nén theo chính sách riêng và giới hạn tài nguyên.
7. Kết hợp allowlist với **authorization theo user/tenant**, filesystem permissions, race-resistant APIs và kiểm thử tích hợp.
8. Xây bộ kiểm thử khẳng định yêu cầu không thể đọc/ghi tài nguyên ngoài vùng được phép.

## 2. Những cách hiểu khác nhau về allowlist

“Chỉ cho phép file trong danh sách” có thể mang nhiều mức độ chặt chẽ.

| Cách thiết kế | Ví dụ | Mức kiểm soát | Khi nào phù hợp |
| --- | --- | --- | --- |
| **Document key → file cố định** | `"terms" → "terms-v2.pdf"` | Rất chặt nếu mapping do server quản lý | Tài liệu tĩnh, mẫu báo cáo, avatar preset |
| **ID bản ghi → storage key do server cấp** | `documentId` → metadata đã xác thực → object key | Chặt khi có phân quyền và mapping tin cậy | File riêng của user/tenant, upload |
| **Tên file trong allowlist** | Chỉ `a.pdf`, `b.pdf` | Hạn chế tên, nhưng còn phải kiểm soát root và symlink | Tài nguyên tĩnh với tập tên nhỏ |
| **Thư mục gốc được phép** | Mọi file thuộc `/srv/app/public-docs` | Linh hoạt hơn; cần path containment và race controls | File storage lớn với cây thư mục |
| **Extension allowlist** | Chỉ đuôi `.pdf` | Chỉ kiểm tra loại tên, **không xác minh đường dẫn** | Biện pháp bổ sung, không phải file path allowlist đầy đủ |
| **Prefix string allowlist** | `path.startsWith("/srv/docs")` | **Không đáng tin** nếu chưa có canonical/component checks | Không nên dùng làm ranh giới truy cập |

**Thứ tự ưu tiên:** nếu nghiệp vụ có thể chuyển yêu cầu thành **ID/key**, hãy làm như vậy. Client chọn một **đối tượng nghiệp vụ** được phép, còn server quyết định đường dẫn. Việc nhận một raw filesystem path là phương án kém an toàn hơn, đòi hỏi nhiều điều kiện kiểm soát bổ sung.

### Ví dụ hợp đồng HTTP

```http
GET /api/documents/terms
Authorization: Bearer <credential>
```

Server tự ánh xạ:

```text
"terms"      -> "terms-v2.pdf"
"user-guide" -> "guide-v4.pdf"
"form"       -> "application-form.pdf"
```

Không cần hỗ trợ dạng:

```http
GET /api/download?path=../../somewhere/other-file
```

Dòng trên minh họa **thiết kế API không nên áp dụng**, không phải lời mời thử vào một hệ thống thật.

## 3. Trust boundary: từ request đến filesystem

```mermaid
flowchart TD
    A["HTTP / queue / DB / plugin: key ít tin cậy"] --> B["Kiểm tra kiểu, độ dài, schema"]
    B --> C["Xác định file ID bằng registry/DB đáng tin"]
    C --> D["Authorization theo principal và tenant"]
    D --> E["Storage mapping thuộc quyền server"]
    E --> F["Root/path verification, symlink policy"]
    F --> G["Mở file an toàn và giới hạn bytes"]
    G --> H["Trả response / xử lý dữ liệu"]
    A -.->|Không nhận raw path tùy ý| G
    G --> I["FS permissions và audit"]
```

Các điểm bắt buộc tách biệt:

- **Validation:** giá trị client có đúng kiểu, độ dài và định dạng ID không?
- **Allowlist:** ID tương ứng với tài nguyên nào đã được phê duyệt?
- **Authorization:** caller có quyền đọc/ghi/xóa *đúng tài nguyên đó* không?
- **Path resolution:** file thực có nằm trong vùng/trong danh sách hợp lệ không?
- **Open-time security:** đường dẫn có bị đổi bởi symlink, rename hoặc concurrent writer giữa lúc kiểm tra và mở không?
- **Output security:** tên file/metadata đưa ra HTTP header, HTML, log, CSV hoặc shell có còn cần encoding/validation khác không?

**Một path được cho phép không có nghĩa user được phép mở nó.** Ví dụ `tenant-A/report.pdf` và `tenant-B/report.pdf` đều thuộc storage root hợp lệ, nhưng user tenant A không được xem report B. Allowlist không thay thế authorization.

## 4. Path traversal xảy ra khi nào?

**Path traversal** là khả năng làm đường dẫn được giải quyết vượt khỏi vùng mà ứng dụng dự định, thường bằng các thành phần như `..` hoặc các dạng alias khác. Việc khai thác thực tế phụ thuộc OS, parser URL, framework, cấu trúc thư mục và quyền process.

### 4.1. Anti-pattern: nối root với input raw

```js
// KHÔNG AN TOÀN: client quyết định path suffix.
const fullPath = "/srv/app/public-docs/" + req.query.file;
const bytes = await fs.promises.readFile(fullPath);
```

Nếu suffix có `../`, filesystem sẽ xử lý các thành phần đường dẫn. Chỉ dựa vào “mình đã thêm prefix thư mục” không đảm bảo tệp cuối vẫn nằm trong root.

### 4.2. Anti-pattern: chỉ chặn chuỗi `../`

```python
# KHÔNG AN TOÀN: lọc chuỗi quá đơn giản.
if "../" not in raw_filename:
    open(base_dir + "/" + raw_filename, "rb")
```

Lỗi này bỏ sót nhiều tình huống:

- Backslash trên Windows hoặc ở thành phần biến đổi đường dẫn nào đó.
- Absolute path hoặc drive/UNC path.
- Chuỗi được URL-decode **sau** thời điểm kiểm tra.
- Dấu phân cách lặp, dấu chấm, path alias hoặc symlink.
- Một thư mục hợp lệ có tên gần giống root.
- Đường dẫn được chuẩn hóa hoặc biến đổi bởi lớp khác sau check.

Không nên chữa bằng một danh sách blacklist các chuỗi như `../`, `..\\`, `%2e%2e` hay một vài biến thể Unicode. **Thiết kế file ID trước** sẽ loại bỏ nhu cầu chấp nhận các biểu diễn path tùy ý.

### 4.3. Anti-pattern: kiểm tra phần mở rộng

```js
// KHÔNG ĐỦ: đuôi ".pdf" không xác nhận nơi tệp được mở.
if (rawPath.endsWith(".pdf")) {
  return fs.promises.readFile(rawPath);
}
```

Một tên file có đuôi `.pdf` vẫn có thể nằm ngoài vùng được phép. Thậm chí file thực có thể là symlink dẫn sang một tài nguyên khác; extension của **tên** không chứng minh **nội dung** hay **đích thực**.

## 5. File ID allowlist: cách đơn giản và dễ kiểm chứng nhất

Ví dụ một ứng dụng có ba tài liệu công khai. API chỉ nhận `documentKey`, và bảng mapping do developer/server quản lý.

```ts
const APPROVED_DOCUMENTS = {
  terms: "terms-v2.pdf",
  guide: "guide-v4.pdf",
  form: "application-form.pdf",
} as const;

type DocumentKey = keyof typeof APPROVED_DOCUMENTS;

export function documentFileName(rawKey: unknown): string {
  if (typeof rawKey !== "string" ||
      !Object.hasOwn(APPROVED_DOCUMENTS, rawKey)) {
    throw new Error("DOCUMENT_NOT_ALLOWED");
  }

  return APPROVED_DOCUMENTS[rawKey as DocumentKey];
}
```

Điểm đáng chú ý:

1. File name được code xác định. Input `"../../..."` hoặc raw absolute path không phải key hợp lệ, nên **không đi đến lớp filesystem**.
2. `Object.hasOwn` chỉ cho phép những key thuộc registry, tránh lẫn property từ prototype.
3. API không cung cấp chức năng “liệt kê toàn bộ path” hoặc “tự chọn directory”.
4. Mapping trên chỉ phù hợp cho tài liệu **được phát hành cùng ứng dụng** và lưu ở thư mục quản lý bởi bên đáng tin.
5. Nếu người dùng có thể sửa registry hoặc ghi đè các file được map, **allowlist key vẫn chưa đủ**; cần kiểm soát quyền ghi storage.

Với ứng dụng có file của khách hàng, thay registry trong code bằng một bảng metadata được server quản lý:

```text
document_id | owner_tenant_id | storage_key       | state
------------+-----------------+-------------------+---------
doc_123     | tenant_A        | blobs/a7/9f3...   | ACTIVE
doc_456     | tenant_B        | blobs/b8/7e2...   | ACTIVE
```

Trình tự phù hợp:

1. Nhận `document_id`, validate định dạng.
2. Dùng **parameterized query** lấy record metadata từ database.
3. Xác minh tenant/principal và policy của hành động đọc/ghi.
4. Dùng `storage_key` được **server sinh** để tìm đối tượng trong storage.
5. Không chấp nhận `storage_key` hoặc `path` từ request làm phương án thay thế.
6. Đảm bảo storage path/object key không thể bị user khác sửa thành khóa chỉ tới file riêng hoặc ngoài quyền.

**Không dùng URL file trong database làm bằng chứng quyền** nếu user có thể chỉnh field đó. Nguồn metadata và quyền thay đổi record cũng là ranh giới tin cậy.

## 6. Canonical path và kiểm tra vùng chứa: đúng nhưng chưa đủ

Khi phải hỗ trợ các đường dẫn bên trong một root, cần phân biệt các bước.

### 6.1. Lexical normalization khác canonical filesystem resolution

- **`resolve`/`join`:** kết hợp path components. Chưa chắc đã loại bỏ `..` hoặc biết symlink đích.
- **`normalize`:** xử lý về mặt cú pháp các thành phần như `.` và `..`; thường **không hỏi filesystem**.
- **`toRealPath`/`realpath`:** xác định một đường dẫn tồn tại trên filesystem và xử lý symlink theo chính sách API.
- **`startsWith` trên đối tượng Path/component:** kiểm tra các thành phần path, khác với string prefix.
- **Open/read/write:** thao tác cuối cùng, có thể diễn ra **sau** các kiểm tra nên vẫn chịu race conditions.

Ví dụ:

```text
Allowed root: /srv/app/docs

/srv/app/docs/terms.pdf         => ở trong root
/srv/app/docs/archive/1.pdf     => ở trong root nếu policy cho phép
/srv/app/docs-backup/secret.pdf => KHÔNG ở trong root
/srv/app/docs/../private/a.pdf  => sau normalize có thể ra ngoài root
/srv/app/docs/link/a.pdf        => kết quả phụ thuộc symlink đích
```

Một check dạng `String.startsWith("/srv/app/docs")` có thể nhận nhầm `/srv/app/docs-backup`. **So sánh path components** mới xử lý đúng ranh giới thư mục.

### 6.2. Bước kiểm tra tham khảo

Đối với **tệp đã tồn tại** trong một thư mục chỉ do server/trusted deployment ghi:

1. Resolve và canonicalize root trusted trước.
2. Lấy một **tên/path đã giới hạn** từ server mapping, không từ arbitrary user path.
3. Canonicalize candidate file có thật.
4. Kiểm tra candidate thực nằm dưới root thực bằng Path/relative components.
5. Kiểm tra loại tài nguyên: regular file, không phải directory/device/special file.
6. Mở và đọc theo hạn mức; không để caller thay đổi đường dẫn sau validation.

**Điều kiện quan trọng:** nếu thư mục hoặc thành phần đường dẫn có thể bị attacker thay đổi trong lúc check/open, quy trình này **không bảo đảm chống TOCTOU**. Cần sử dụng descriptor-relative, no-follow, OS sandbox hoặc storage service thiết kế chống race.

### 6.3. Khi file chưa tồn tại

`toRealPath`/`realpath` thường cần target tồn tại. Với **tạo file/upload**, không thể lấy `toRealPath` của tệp đích chưa có rồi coi là check hoàn chỉnh. Cần chính sách riêng cho:

- Thư mục cha đã tồn tại và được kiểm soát.
- Tên file do server sinh, một path component, không có separator.
- Mở với cơ chế **create-new/exclusive** khi cần tránh ghi đè.
- Không follow symlink ở chặng cuối, xử lý rename/atomic publish đúng platform.
- Giới hạn byte, content-type thực, quota, quyền file, retention và cleanup.

Không dùng “cứ tạo file trước để `realpath` rồi xóa nếu sai” vì đó là **tác động đã xảy ra trước xác minh**.

## 7. Java 17: đọc file được phép bằng key và Path API

Ví dụ phục vụ các tài liệu public, dùng Java NIO `Path` thay vì nối một chuỗi raw path. Điều kiện môi trường: thư mục root và file đích chỉ được quản lý bởi application deployment, **không có quyền ghi từ user hoặc process ít tin cậy**.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Map;

public final class PublicDocumentReader {
    private static final int MAX_BYTES = 2 * 1024 * 1024;

    private static final Map<String, String> FILES = Map.of(
        "terms", "terms-v2.pdf",
        "guide", "guide-v4.pdf",
        "form", "application-form.pdf"
    );

    private final Path rootReal;

    public PublicDocumentReader(Path configuredRoot)
            throws IOException {
        if (configuredRoot == null) {
            throw new IllegalArgumentException("Missing root");
        }
        this.rootReal = configuredRoot.toRealPath();

        if (!Files.isDirectory(rootReal)) {
            throw new IllegalArgumentException(
                "Document root is not a directory"
            );
        }
    }

    public byte[] readByKey(String rawKey) throws IOException {
        if (rawKey == null || rawKey.isEmpty() ||
            rawKey.length() > 64) {
            throw new IllegalArgumentException(
                "Invalid document key"
            );
        }

        String fileName = FILES.get(rawKey);
        if (fileName == null) {
            throw new IllegalArgumentException(
                "Document key not permitted"
            );
        }

        // filename đến từ Map do app quản lý, không từ client.
        Path candidate = rootReal.resolve(fileName);
        Path fileReal = candidate.toRealPath();

        if (!fileReal.startsWith(rootReal) ||
            !Files.isRegularFile(
                fileReal, LinkOption.NOFOLLOW_LINKS
            )) {
            throw new IOException("Document is unavailable");
        }

        // Giới hạn số byte thực đọc; không dùng readAllBytes
        // với tài nguyên có thể bị thay đổi/không giới hạn.
        try (InputStream in = Files.newInputStream(
                fileReal, LinkOption.NOFOLLOW_LINKS)) {
            byte[] data = in.readNBytes(MAX_BYTES + 1);
            if (data.length > MAX_BYTES) {
                throw new IOException("Document too large");
            }
            return data;
        }
    }
}
```

### Vì sao ví dụ này tốt hơn nối raw path?

- Không tồn tại API nhận một path tùy ý. User chỉ chọn `terms`, `guide` hoặc `form`.
- `toRealPath()` xác định candidate thực tế, xử lý alias/symlink của filesystem tại thời điểm check.
- `fileReal.startsWith(rootReal)` là **so sánh Path components**, không phải prefix string.
- `isRegularFile` loại directory/special files ở thời điểm kiểm tra.
- `newInputStream` mở file với `NOFOLLOW_LINKS` ở chặng cuối theo khả năng provider; việc trả tối đa `MAX_BYTES + 1` cho phép từ chối file vượt hạn mức.

### Giới hạn và điều kiện an toàn

Đây **không phải** ví dụ chống toàn bộ race trên filesystem có attacker được quyền sửa. Giữa `toRealPath`, `isRegularFile` và `newInputStream`, một thành phần directory hoặc file có thể thay đổi. Vì vậy:

- Root và các thành phần thư mục cha nên thuộc quyền service/deployment đáng tin, không writable bởi user không tin cậy.
- Nếu user có quyền ghi file vào root, dùng thiết kế chống symlink/rename race ở **thời điểm mở** (xem mục 10), không chỉ kiểm tra lexical/canonical path.
- `readNBytes(MAX_BYTES + 1)` giới hạn dữ liệu được giữ trong bộ nhớ bởi lời gọi này, nhưng ứng dụng vẫn cần HTTP timeout, concurrency quotas và giới hạn tài nguyên khác.
- API hiện dành cho **public documents**. Nếu tài liệu riêng theo tenant, bắt buộc kiểm tra authorization **trước khi mở file**, đồng thời đảm bảo mapping tệp không bị thay đổi ngoài quyền.
- `Map.of` không chấp nhận tra cứu bằng khóa `null` và có thể ném `NullPointerException`; vì vậy code **kiểm tra khóa rỗng/null và độ dài trước `FILES.get`**. Ở API boundary còn phải validate kiểu của request trước khi chuyển sang Java `String`.
- Nếu danh sách tài liệu thay đổi theo tenant, chuyển từ mapping tĩnh sang metadata theo ID có transaction/authorization và storage isolation; đừng mở rộng endpoint bằng `?path=...`.

## 8. Python: descriptor-relative open cho tên file một cấp

Khi cần bảo vệ một thư mục chứa nhiều file có thể được cập nhật, trên hệ điều hành POSIX có các API **mở tương đối với file descriptor của thư mục**. Cách này có thể giúp giảm rủi ro thay đổi đường dẫn giữa check và open.

Ví dụ sau dành cho Linux/POSIX hỗ trợ các cờ `O_DIRECTORY`, `O_NOFOLLOW`, `O_CLOEXEC` và đối số `dir_fd`. Nó chỉ mở **một tên file đơn** do server định nghĩa. Không dùng nguyên xi trên Windows.

```python
import os
import stat
from pathlib import Path

ROOT = Path("/srv/app/published-docs")
MAX_BYTES = 2 * 1024 * 1024

APPROVED = {
    "terms": "terms-v2.pdf",
    "guide": "guide-v4.pdf",
    "form": "application-form.pdf",
}

def read_published_document(raw_key: str) -> bytes:
    if not isinstance(raw_key, str):
        raise ValueError("Invalid document key")

    file_name = APPROVED.get(raw_key)
    if file_name is None:
        raise ValueError("Document not allowed")

    # Chỉ hỗ trợ OS có flags/dir_fd phù hợp.
    root_fd = os.open(
        ROOT,
        os.O_RDONLY | os.O_DIRECTORY |
        os.O_NOFOLLOW | os.O_CLOEXEC,
    )

    try:
        # file_name là basename do code quản lý,
        # không chứa '/' và không là path từ client.
        file_fd = os.open(
            file_name,
            os.O_RDONLY | os.O_NOFOLLOW |
            os.O_CLOEXEC,
            dir_fd=root_fd,
        )

        try:
            info = os.fstat(file_fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Not a regular file")

            with os.fdopen(file_fd, "rb") as stream:
                file_fd = -1  # fdopen sẽ đóng descriptor
                data = stream.read(MAX_BYTES + 1)

            if len(data) > MAX_BYTES:
                raise ValueError("Document too large")
            return data
        finally:
            if file_fd >= 0:
                os.close(file_fd)
    finally:
        os.close(root_fd)
```

### Những gì ví dụ bảo vệ

1. Caller không gửi path, mà gửi một key trong allowlist.
2. `ROOT` là cấu hình do app quản lý; `O_DIRECTORY` yêu cầu descriptor chỉ tới directory.
3. `O_NOFOLLOW` ngăn việc follow symlink ở **thành phần cuối** của từng lần `os.open` theo ngữ nghĩa POSIX/provider.
4. `dir_fd=root_fd` giữ thao tác mở file tương đối với directory descriptor đã được mở, không resolve lại một root path string từ client.
5. `os.fstat` kiểm tra **đối tượng đã mở**, tránh phụ thuộc duy nhất vào `stat(path)` trước đó.
6. Giới hạn kích thước được áp trong khi đọc.

### Điều ví dụ không đảm bảo

- **Không dùng với đường dẫn nhiều cấp** rồi nghĩ `O_NOFOLLOW` tự cấm symlink trong mọi thành phần trung gian. Với path nhiều cấp, phải duyệt từng directory bằng descriptor-relative traversal hoặc dùng API OS thích hợp.
- `ROOT` và những thư mục cha vẫn phải được quản lý an toàn. Nếu attacker có thể thay thế chính root directory trước khi `os.open`, cần kiểm soát owner/mount/namespace và xác thực đối tượng được mở.
- `O_NOFOLLOW` không ngăn hard link trỏ đến cùng inode với một tệp được link từ nơi khác; cần filesystem permissions và chính sách ownership.
- Đọc file đã mở không chứng minh nội dung file không bị một actor khác **ghi đè** trong lúc đọc. Đảm bảo tính bất biến/quyền ghi là việc riêng.
- Cần giới hạn concurrency, timeouts và mở/đóng descriptor cẩn thận.
- Thư viện/storage backend trên Windows hoặc cloud object storage cần cơ chế tương đương theo API riêng; **không tự port cờ POSIX**.

**Bài học:** khi cần chống TOCTOU, kết quả `realpath` rồi `open(path)` chưa phải bằng chứng đầy đủ. Nên thiết kế để **mở dựa trên một đối tượng directory đã giữ** và kiểm tra thuộc tính của chính file descriptor khi platform hỗ trợ.

## 9. Node.js: so sánh path components, không so tiền tố chuỗi

Node.js cung cấp `path.resolve`, `path.relative` và `fs.realpath`. Có thể dùng chúng để kiểm tra việc một file **đã tồn tại** nằm dưới root tin cậy.

```js
import path from "node:path";
import { promises as fs } from "node:fs";

const ROOT = "/srv/app/published-docs";

const APPROVED_FILES = Object.freeze({
  terms: "terms-v2.pdf",
  guide: "guide-v4.pdf",
  form: "application-form.pdf",
});

function isStrictChild(rootReal, targetReal) {
  const relative = path.relative(rootReal, targetReal);

  return relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}

export async function resolvedApprovedPath(rawKey) {
  if (typeof rawKey !== "string" ||
      !Object.hasOwn(APPROVED_FILES, rawKey)) {
    throw new Error("DOCUMENT_NOT_ALLOWED");
  }

  const rootReal = await fs.realpath(ROOT);
  const target = path.join(rootReal, APPROVED_FILES[rawKey]);
  const targetReal = await fs.realpath(target);

  if (!isStrictChild(rootReal, targetReal)) {
    throw new Error("PATH_OUTSIDE_ALLOWED_ROOT");
  }

  const info = await fs.stat(targetReal);
  if (!info.isFile()) {
    throw new Error("NOT_A_REGULAR_FILE");
  }

  return targetReal;
}
```

**Tại sao phải dùng `path.relative` thay vì string prefix?**

- Root `/srv/app/docs` không được xem là cha của `/srv/app/docs-backup`.
- Các path components được so theo semantics của platform/path module.
- Trường hợp target ở ngoài root cho `..` hoặc một relative path bắt đầu bằng parent component; path khác drive có thể cho absolute result.
- `relative === ""` biểu thị chính root, không phải một file con.

**Giới hạn:** Hàm này chỉ trả đường dẫn đã kiểm tra ở **một thời điểm**. Một lời gọi `fs.readFile(targetReal)` sau đó vẫn có thể gặp race nếu những phần đường dẫn bị attacker sửa. Nó không phải là bộ mở file chống symlink/rename race. Vì vậy, chỉ dùng kiểu này cho storage do service kiểm soát quyền ghi; với vùng có actor không tin cậy có thể thay đổi, cần cơ chế mở an toàn tương ứng platform hoặc chuyển sang storage service đã giới hạn key/object.

Đặc biệt, `path.relative` xử lý **path**, không xác thực user có quyền đọc file. API riêng tư phải kiểm tra owner/tenant từ metadata đáng tin trước khi trả nội dung.

## 10. Symlink, hard link và TOCTOU: vấn đề của đối tượng file thực

### 10.1. Symlink có thể dẫn ra ngoài root

Giả sử:

```text
Allowed root: /srv/app/published-docs/
Visible entry: /srv/app/published-docs/latest.pdf
Symlink target: /srv/app/private/internal-report.pdf
```

Một kiểm tra lexical chỉ nhìn `/srv/app/published-docs/latest.pdf` có thể kết luận “đường dẫn nằm trong root”. Nhưng nếu ứng dụng follow symlink, file thực được mở lại nằm ở `/srv/app/private`.

**Cách xử lý:**

- Nếu không cần symlink, từ chối chúng ở open-time bằng no-follow APIs phù hợp.
- Nếu cần symlink trong root, xác minh **real target** và quyền, nhưng vẫn xét race khi filesystem cho phép actor ngoài thay đổi link.
- Không chỉ gọi `normalize` rồi coi symlink đã được xử lý.
- Bảo vệ quyền ghi thư mục và chặn việc user thay đổi symlink giữa check/open.

### 10.2. TOCTOU là gì?

**Time-of-check to time-of-use** xảy ra khi ứng dụng kiểm tra một đường dẫn ở thời điểm T1, nhưng mở/xóa/ghi file ở T2. Trong khoảng này, actor có quyền trên filesystem có thể thay entry hoặc thư mục.

```mermaid
sequenceDiagram
    participant App
    participant FS as Filesystem
    participant Other as Concurrent writer
    App->>FS: realpath / stat(candidate)
    FS-->>App: "Có vẻ ở trong root"
    Other->>FS: rename / đổi symlink
    App->>FS: open(candidate)
    FS-->>App: Có thể là đối tượng khác
```

Một check `toRealPath` hoặc `realpath` được thực hiện trước đó **không gắn kết vĩnh viễn** đường dẫn với một inode/file object. Hạn chế quyền ghi root, mở qua directory handle, kiểm tra descriptor đã mở và sử dụng storage object IDs giảm cơ hội race.

### 10.3. Hard link và mount/reparse point

- **Hard link** là nhiều tên trỏ tới cùng một file object; tên nằm dưới root không tự chứng minh nội dung được tạo trong root hoặc được phép chia sẻ. Quyền tạo hard link và filesystem policy là quan trọng.
- **Mount point/bind mount** có thể đưa một cây khác vào dưới path hợp lệ. “Ở dưới root” về mặt path chưa chắc đủ nếu policy cấm vượt filesystem/device.
- **Windows reparse points/junctions** có thể đổi đối tượng/đích mà check chuỗi không thấy.
- **Network shares** có thể mang semantics/consistency khác local filesystem.

Nếu threat model yêu cầu không vượt một filesystem/mount, cần API OS/hạ tầng hỗ trợ các ràng buộc đó, không chỉ `startsWith(root)`.

### 10.4. SecureDirectoryStream trong Java

Java NIO có `SecureDirectoryStream` trên một số filesystem/provider, cho phép thao tác tương đối với directory stream đã mở, giảm một số race conditions. **Không phải môi trường nào cũng hỗ trợ**; code cần kiểm tra instance, fail closed nếu tính chất này là bắt buộc.

```java
import java.io.IOException;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.nio.file.OpenOption;
import java.util.Set;

public final class DescriptorRelativeOpen {
    public static SeekableByteChannel openSingleFile(
        SecureDirectoryStream<Path> root,
        String approvedBasename
    ) throws IOException {
        // Caller chỉ truyền basename lấy từ registry server.
        // Không nhận raw path từ request.
        Path name = Path.of(approvedBasename);
        if (name.isAbsolute() ||
            name.getNameCount() != 1 ||
            name.toString().equals(".") ||
            name.toString().equals("..")) {
            throw new IllegalArgumentException(
                "Invalid approved basename"
            );
        }

        Set<OpenOption> options = Set.of(
            StandardOpenOption.READ,
            LinkOption.NOFOLLOW_LINKS
        );
        return root.newByteChannel(name, options);
    }

    public static void example(Path trustedRoot)
            throws IOException {
        try (DirectoryStream<Path> stream =
                Files.newDirectoryStream(trustedRoot)) {
            if (!(stream instanceof SecureDirectoryStream<?>)) {
                throw new IOException(
                    "Secure directory operations unsupported"
                );
            }

            @SuppressWarnings("unchecked")
            SecureDirectoryStream<Path> secure =
                (SecureDirectoryStream<Path>) stream;

            try (SeekableByteChannel channel =
                    openSingleFile(secure, "terms-v2.pdf")) {
                // Đọc bytes qua channel với quota riêng.
            }
        }
    }
}
```

Đây là ví dụ **cơ chế open tương đối**, không phải một service download hoàn chỉnh. Code production phải thêm mapping key, quyền, giới hạn kích thước, `fstat`-tương đương/attribute checks theo provider, xử lý exception, quota và quản lý lifecycle. Tên file phải đến từ registry đáng tin; `Path.of` một thành phần và `NOFOLLOW_LINKS` không tự kiểm soát quyền sửa nội dung file.

## 11. URL decoding, Unicode và khác biệt Linux/Windows

### 11.1. Đừng kiểm tra một biểu diễn rồi dùng biểu diễn khác

Một request path có thể trải qua:

```text
HTTP client
  -> URL parser / percent decoding
  -> web framework route binding
  -> business validation
  -> storage mapping
  -> filesystem API
```

Nếu validation xảy ra **trước** decode nhưng filesystem nhận path **sau** decode, ký tự có ý nghĩa cấu trúc có thể xuất hiện ở bước sau. Ngược lại, decode lặp lại không kiểm soát có thể làm mất tính nhất quán giữa router, proxy và app.

**Hướng an toàn:** đừng nhận path từ client nếu chỉ cần document key. Nếu API thật sự cần nhận một tên tương đối, phải xác định **một lớp decoding có trách nhiệm**, validate trên biểu diễn mà chương trình thật dùng, và không decode thêm sau khi check mà không kiểm tra lại.

### 11.2. Phân biệt path, URL và object storage key

- **Filesystem path:** semantics do OS/filesystem quyết định, gồm separator, absolute path, symlink và mount.
- **URL path:** có percent encoding, query/fragment và URL parser; không thể coi nó đương nhiên là local filesystem path.
- **Object storage key:** khóa trong dịch vụ object storage, có thể dùng dấu `/` như ký tự phân nhóm chứ không phải thư mục OS thực; phải xét policy/namespace/bucket và quyền object.
- **Archive entry name:** tên nằm bên trong ZIP/TAR, có cú pháp và quy tắc extraction riêng.

Không dùng `encodeURIComponent` để “sanitize” raw filesystem path. URL encoding giúp biểu diễn **URL component**, còn filesystem phải nhận file identity/path qua policy riêng.

### 11.3. Windows-specific cases

Trên Windows có các khái niệm cần xét ngoài POSIX:

| Chủ đề | Điều cần kiểm soát |
| --- | --- |
| Drive-qualified path | `C:\\...` không phải relative basename. |
| UNC/network share | `\\\\server\\share\\...` có thể chuyển đích sang network location. |
| Drive-relative path | Dạng như `C:report.txt` có semantics khác absolute drive path. |
| Separator | Backslash thường là path separator; không chỉ kiểm tra `/`. |
| Reserved names | `CON`, `NUL`, `PRN`, `AUX` và một số tên device khác có semantics riêng. |
| Alternate Data Streams | Dấu `:` có thể mang ý nghĩa stream trên NTFS. |
| Case folding | Tính phân biệt hoa thường tùy filesystem/config; so chuỗi raw có thể sai. |
| Trailing spaces/dots | Một số Windows APIs/filesystems có thể chuẩn hóa tên theo cách không hiển nhiên. |
| Reparse points | Directory junction/link có thể thay đích truy cập. |
| Long-path syntax | Path prefixes và namespace đặc biệt không nên được chấp nhận từ client. |

**Không xây một regex duy nhất** rồi tuyên bố hỗ trợ an toàn trên mọi Windows filesystem. Tập tên file được phép nên do server xác định; đường đi cuối cùng được xác thực theo API/platform thực. Đối với file upload, lưu dưới tên ngẫu nhiên do server tạo, không dùng tên file gốc làm path.

### 11.4. Unicode và normalization

Unicode có thể có nhiều cách biểu diễn một tên nhìn giống nhau; một số filesystem thực hiện normalization hoặc so tên theo semantics riêng. Với **file identity**, không tự động dùng lowercase hoặc Unicode normalization rồi bỏ qua rủi ro trùng tên hay khác biệt giữa database và filesystem.

- Sử dụng opaque ID/storage key do server tạo cho file riêng.
- Nếu cần tên hiển thị của user, lưu nó **tách khỏi storage path**.
- Quyết định normalization/case folding theo hợp đồng và bảo đảm uniqueness ở tầng metadata.
- Không coi “Unicode normalization đã thực hiện” là chứng minh path nằm trong allowlist.

## 12. Phân quyền theo tenant và hành động trên file

Một root hợp lệ có thể chứa tài liệu của nhiều khách hàng. Vì thế, file allowlist phải đi cùng **object-level authorization**.

Ví dụ:

```text
Client gửi: document_id = "doc_456"
Session: tenant_A
Metadata DB:
    doc_456.owner_tenant = tenant_B
    doc_456.storage_key = "objects/7e/..."
Kết quả: 403/404 theo chính sách API, không mở file.
```

Một luồng server:

```mermaid
flowchart LR
    A["Document ID"] --> B["Validate ID syntax"]
    B --> C["DB lookup với parameterized query"]
    C --> D{"Owner/ACL/tenant hợp lệ?"}
    D -->|"Không"| E["Deny, không mở tệp"]
    D -->|"Có"| F["Storage key do server quản lý"]
    F --> G["Open/read với root/object policy"]
    G --> H["Response + audit"]
```

Không lấy tenant ID từ query string rồi coi đó là authority. Identity, role và tenant scope phải đến từ context đã xác thực hoặc được kiểm tra qua ACL phù hợp.

### Khác biệt theo hành động

| Hành động | Nguy cơ đặc trưng | Yêu cầu bổ sung |
| --- | --- | --- |
| Read/download | Lộ nội dung ngoài quyền | ACL, file ID, safe open, response headers |
| Create/upload | Ghi ngoài root, ghi đè file đã có | Server-generated name, exclusive create, quota |
| Replace | Thay nội dung của file khác | Quyền update, versioning, atomic replace |
| Delete | Xóa nhầm file/directory | Quyền delete, identifier cố định, descriptor-based unlink khi cần |
| List/search | Lộ tên/metadata của file khác | Tenant-filtered queries, không expose directory listing thô |
| Move/rename | Đổi ownership/namespace, race | Kiểm tra cả nguồn và đích, quyền, atomic operation |
| Extract/archive | Zip Slip và symlink entries | Sandbox extraction, entry validation và quotas |

Một allowlist áp dụng cho **đọc** không nên mặc định áp dụng cho **ghi/xóa**. Hành động nguy hiểm hơn thường cần quyền và bất biến mạnh hơn.

## 13. Upload: tên hiển thị không phải đường dẫn lưu trữ

Một file upload có thể có tên gốc `quarterly-report.pdf`. Tên này dùng để **hiển thị**, không phải một đường dẫn mà server được phép tự động ghi vào thư mục bất kỳ.

### Thiết kế nên dùng

1. Sinh một **file ID không dự đoán/không trùng** từ server.
2. Dùng storage key dựa trên ID hoặc partition/tenant do server quản lý; không dựa vào tên gốc.
3. Kiểm tra quyền upload, dung lượng, số lượng file, content type và xử lý nội dung phù hợp.
4. Tạo file dưới root được bảo vệ với cơ chế `CREATE_NEW`/exclusive create.
5. Đặt quyền file tối thiểu, không cho người dùng sửa file của người khác qua filesystem.
6. Ghi metadata `file_id`, `owner`, `storage_key`, `original_display_name` và version trong DB.
7. Khi tải lại, truy vấn theo ID và xác minh quyền; không nhận path từ client.

Ví dụ tên tách biệt:

```text
original_display_name:
    quarterly-report.pdf

server_file_id:
    file_01H...

storage_key:
    2026/11/7f/4c/<server-generated-id>

Đường dẫn trên storage được tạo từ dữ liệu server,
không từ original_display_name.
```

**Không chỉ xóa dấu `/` và `\\` của filename rồi dùng nó làm tên lưu trữ.** Có thể còn collision, case folding, reserved names, trailing dots/spaces, Unicode alias và ghi đè ngoài ý định. Một opaque ID do server tạo loại bỏ nhiều lớp rủi ro.

### Content-type và extension

- `.pdf` ở tên không chứng minh nội dung thực là PDF.
- HTTP `Content-Type` của upload có thể do client khai.
- Cần kiểm tra magic bytes/format và xử lý file bằng parser phù hợp; với định dạng nguy hiểm, có thể cần sandbox/AV/quy trình kiểm duyệt.
- Việc file đúng định dạng không đồng nghĩa người gửi có quyền đặt nó tại một path đặc biệt.
- Tránh cho upload trở thành script/config/template được web server thực thi.

**Path allowlist và kiểm tra nội dung file là hai ranh giới khác nhau**, đều cần khi tính năng xử lý file từ người dùng.

## 14. Archive extraction: một allowlist khác cho từng entry

ZIP/TAR có thể chứa nhiều **entry names**. Nếu chương trình lấy tên entry rồi ghép thẳng với destination directory, có thể tạo đường dẫn ra ngoài vùng giải nén (*Zip Slip/path traversal*).

Mẫu sai:

```java
// KHÔNG AN TOÀN nếu entry.getName() không tin cậy.
Path target = extractRoot.resolve(entry.getName());
Files.copy(zipStream, target);
```

Kiểm tra lexical cơ bản:

```java
Path root = extractRoot.toAbsolutePath().normalize();
Path target = root.resolve(entry.getName()).normalize();

if (!target.startsWith(root) || target.equals(root)) {
    throw new IOException("Archive path outside destination");
}
```

**Đây mới chỉ là bước cần, chưa đủ** trong môi trường có thể bị thay đổi thư mục khi giải nén. Một entry có thể trỏ tới symlink đã tồn tại, archive có thể chứa link entries hoặc thao tác tạo thư mục/file có thể bị race. Với untrusted archives, cần:

- Trích xuất trong **workspace cô lập, mới tạo và chỉ worker sở hữu**, không giải nén trực tiếp vào thư mục dữ liệu sống.
- Từ chối absolute paths, parent traversal và các entry không thuộc tập type được phép.
- Kiểm soát symlink/hardlink entries theo format ZIP/TAR và extractor thật; đơn giản nhất là **không cho link** nếu nghiệp vụ không cần.
- Giới hạn tổng số entry, tổng bytes sau giải nén, depth, compression ratio, thời gian và disk quota.
- Dùng exclusive creation, không ghi đè file ngoài ý định.
- Nếu cần công bố file sau giải nén, **publish** bằng quy trình kiểm duyệt/atomic move từ workspace an toàn vào storage đã định danh.

Không tin rằng `normalize` đơn lẻ chặn được symlink hoặc race. Đừng áp các chính sách của local filesystem y hệt cho object storage hoặc archive format.

## 15. Download response: không đưa filename vào cú pháp khác

Sau khi chọn đúng file, ứng dụng thường cần tạo HTTP response:

```http
Content-Type: application/pdf
Content-Disposition: attachment; filename="guide.pdf"
```

Các giá trị header phải được framework xây dựng theo API phù hợp, không ghép raw filename chứa CR/LF hoặc quote. Nếu cần tên hiển thị theo ngôn ngữ, dùng helper `Content-Disposition` hỗ trợ `filename*`/RFC 5987 khi phù hợp với client mục tiêu.

**Những lớp riêng biệt:**

- Path allowlist: quyết định file nào được mở.
- Authorization: ai có quyền xem file.
- MIME/content validation: định dạng file thật và chính sách trình duyệt.
- Content-Disposition/header encoding: trình bày tên file an toàn trong HTTP header.
- HTML output encoding: nếu file name hiển thị trên trang.
- Log neutralization: nếu file name được ghi vào log/audit.

Đừng lấy một tên file đã được URL-encode hoặc HTML-escape rồi dùng nó làm filesystem path. Một chuỗi “an toàn” cho header hoặc HTML không có nghĩa được phép truy cập file tương ứng.

## 16. Ma trận kiểm thử file path allowlist

Nên chạy với **thư mục test và tài liệu giả** trong môi trường cô lập. Không kiểm thử bằng cách đọc file nhạy cảm trên máy thật hay tài nguyên ngoài quyền.

| Ca kiểm thử | Input/thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| File key hợp lệ | `terms` | Đọc đúng tệp do server mapping. |
| File key khác không hợp lệ | `secret` | Từ chối trước truy cập filesystem. |
| Key chứa path traversal | `../terms` | Không khớp registry; không mở file. |
| Key tuyệt đối | `/srv/private/file` | Không khớp registry. |
| Key Windows path | `C:\\private\\file` | Không khớp registry. |
| Key UNC | `\\\\server\\share\\file` | Không được xem là basename hợp lệ. |
| Key protocol-like | `file:///tmp/a` | Không được interpret thành URL/path. |
| Key khác kiểu | `null`, object, array | Bị schema validation từ chối. |
| Key rỗng/quá dài | `""`, chuỗi rất dài | Từ chối theo contract. |
| Tên gần giống root | `/srv/app/docs-backup` | Component containment từ chối. |
| Relative parent | `../private/a.pdf` | Không vượt allowed root. |
| Dot segments | `docs/./../private` | Normalize rồi vẫn không thể thoát. |
| Double separator | `//host/path` | Không trở thành root/remote path. |
| Percent-encoded path | Giá trị chứa `%2e`, `%2f` sau decode | Không được decode rồi dùng như path raw ngoài policy. |
| Double encoding | Biểu diễn qua hai lớp decode | Không có bước decode bất ngờ sau validation. |
| URL query/fragment | `name.pdf?x=1` | Không tự coi query là filename. |
| Case khác | `TERMS` | Theo contract key, không dựa vào filesystem case folding. |
| Unicode alias | Hai tên nhìn giống nhưng khác bytes | Phân biệt ID/normalization theo policy. |
| Symlink tới ngoài root | Link trong root trỏ ra ngoài | Bị từ chối bởi realpath/no-follow/open policy. |
| Symlink tới trong root | Link trỏ file trong root | Cho phép hoặc từ chối theo policy, nhất quán. |
| Symlink swap | Actor đổi link giữa check/open | Không vượt root khi dùng race-resistant open; hoặc environment không cho actor ghi. |
| Directory thay cho file | Key trỏ directory | Từ chối, không truyền vào stream đọc file. |
| Special file | Device/FIFO/socket | Không mở như regular document. |
| Hard link / mount | Entry dưới root nhưng thuộc nguồn khác | Xác định rõ ownership/trust policy; không dựa riêng path. |
| File không tồn tại | Key hợp lệ nhưng file bị thiếu | Lỗi có kiểm soát, không fallback raw path. |
| File quá lớn | Tệp vượt MAX_BYTES | Bị quota chặn; không đọc vô hạn. |
| File rỗng | Tệp có 0 bytes | Cho phép/từ chối theo nghiệp vụ, không nhầm với lỗi path. |
| Tenant khác | ID thuộc tenant B, caller A | Authorization chặn **trước** open. |
| Quyền ghi đè | User chỉ được read, thử update | Từ chối theo action-specific ACL. |
| Filename upload | Tên gốc chứa slash/colon | Tên chỉ dùng hiển thị, file lưu bằng server ID. |
| Đồng thời upload | Hai file cùng original name | Không ghi đè nhau, storage IDs độc lập. |
| ZIP entry traversal | Entry chứa parent segments | Không tạo file ngoài extract sandbox. |
| ZIP symlink entry | Archive có link tới ngoài | Từ chối theo archive policy. |
| URL/header output | Tên hiển thị có quote/CRLF | HTTP header được escape/serialize đúng. |
| Dữ liệu lưu trữ | Path-like field cũ từ DB | Không dùng làm filesystem path nếu không được trusted mapping xác nhận. |
| Runtime khác | Windows/Linux/cloud | Bộ test chạy đúng platform/parser/permissions. |
| Log/audit | User yêu cầu file ngoài allowlist | Có audit event hữu ích nhưng không lộ path nhạy cảm. |

### 16.1. Test key allowlist bằng JUnit 5

Ví dụ kiểm tra class `PublicDocumentReader` ở mục 7. File giả được tạo trong `@TempDir` và **không chứa dữ liệu nhạy cảm**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PublicDocumentReaderTest {
    @TempDir
    Path root;

    @Test
    void readsOnlyRegisteredDocument() throws Exception {
        Files.writeString(
            root.resolve("terms-v2.pdf"),
            "PUBLIC_LAB_DOCUMENT",
            StandardCharsets.UTF_8
        );

        PublicDocumentReader reader =
            new PublicDocumentReader(root);

        String content = new String(
            reader.readByKey("terms"),
            StandardCharsets.UTF_8
        );

        assertEquals("PUBLIC_LAB_DOCUMENT", content);

        assertThrows(
            IllegalArgumentException.class,
            () -> reader.readByKey("../private")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> reader.readByKey("/tmp/private")
        );
    }

    @Test
    void rejectsDirectoryAsDocument() throws Exception {
        Files.createDirectory(root.resolve("terms-v2.pdf"));
        PublicDocumentReader reader =
            new PublicDocumentReader(root);

        assertThrows(
            java.io.IOException.class,
            () -> reader.readByKey("terms")
        );
    }
}
```

Test này xác nhận registry và loại tài nguyên, **không chứng minh chống mọi symlink race**. Để test containment/symlink:

- Tạo file canary **ngoài** root thử nghiệm.
- Tạo symlink **trong** root trỏ đến canary nếu OS/test user có quyền tạo symlink.
- Đảm bảo reader từ chối, không nhận về token canary.
- Nếu nền tảng không cho tạo symlink, ghi rõ **SKIPPED/INCONCLUSIVE**, không biến thành PASS.
- Với lớp sử dụng descriptor-relative open, kiểm tra loại file qua descriptor đã mở và quyền ghi trên root.
- Để xác minh race mạnh, dùng test worker/fixture có kiểm soát concurrent rename/swap và instrumentation, không chạy tấn công vào filesystem hệ thống.

### 16.2. Property-based và integration tests

Ngoài những chuỗi cố định, có thể tạo một tập input nhỏ gồm slash, backslash, dấu chấm, colon, percent sign, Unicode, null/control và tên đặc biệt. Không để fuzzer tự tạo một số lượng path hoặc file không giới hạn.

Integration test nên bao phủ:

1. HTTP endpoint gọi **đúng storage service** thay vì helper giả.
2. Request bị từ chối trước khi process mở file ngoài allowlist.
3. Metadata, principal và tenant được kiểm tra trước file access.
4. File upload tạo tên do server sinh, không ghi đè hoặc xuất hiện ngoài upload directory.
5. Download response có Content-Disposition/MIME phù hợp.
6. Archive extraction ở workspace cô lập không vượt root và có quota.
7. Khi thiếu file hoặc gặp permission error, service không fallback sang đường dẫn do client cung cấp.
8. Khi thay runtime/storage backend, các tính chất symlink/canonicalization được kiểm tra lại trên môi trường đích.

## 17. Vận hành và phòng vệ chiều sâu

Ngay cả khi API sử dụng file allowlist, process có thể gặp rủi ro nếu nó có quyền rộng hoặc storage có thể bị actor khác thay đổi.

### Cơ chế vận hành nên có

- **Least privilege:** process chạy với tài khoản chỉ được đọc những vùng cần thiết, không có quyền tùy tiện tới secret/config ngoài phạm vi.
- **Filesystem ACL/permissions:** directory root, mapping metadata và nội dung file chỉ được ghi bởi actor/phát hành đáng tin.
- **Mount/container isolation:** giảm phạm vi filesystem lộ ra cho process; tách uploads khỏi code/config và file public.
- **OS-specific protections:** no-follow, descriptor-relative open, exclusive create, sandbox/namespace theo nhu cầu.
- **Storage IAM:** với object storage, hạn chế bucket/prefix/key operations bằng credentials dành riêng cho service và tenant/role policy ở application layer.
- **Quotas:** byte count, file count, disk usage, upload size, read size, request rate, concurrent stream.
- **Monitoring:** đếm yêu cầu key không hợp lệ, containment failures, permission errors, symlink attempts và unexpected storage misses.
- **Audit:** ghi key/file ID, action, principal, outcome và request ID; tránh ghi raw path chứa secret hoặc thông tin không cần thiết.
- **Release/testing:** chạy security tests trên platform/filesystem và storage provider thực, đặc biệt sau đổi mount, quyền hoặc runtime.

### Tại sao không thể chỉ dựa vào filesystem permissions?

Nếu service có quyền đọc một thư mục secret, path injection có thể dùng chính **quyền của service** để truy xuất secret dù user không có quyền trực tiếp. Giảm quyền process giúp giảm thiệt hại, nhưng thiết kế API vẫn phải **không cho request chuyển thành path tùy ý**.

Ngược lại, một allowlist key hoàn hảo không thể bảo vệ dữ liệu nếu process hoặc actor khác được phép sửa file mapped và thay nội dung nó. Bảo mật file cần cả **identity/authorization + storage integrity + runtime permissions**.

## 18. Những hiểu lầm thường gặp

- **“Gắn root prefix vào path client là an toàn.”** `..`, alias, symlink hoặc absolute path có thể đổi đích thực.
- **“`startsWith(root)` trên string là containment check.”** Có thể nhận nhầm thư mục cùng tiền tố; cần so Path components.
- **“Chỉ chặn `../` là đủ.”** Biểu diễn path, decoding, Windows separators và symlink phức tạp hơn blacklist.
- **“File có đuôi `.pdf` thì được phép đọc.”** Extension không quyết định path identity hay quyền.
- **“`normalize` tự resolve symlink.”** Normalization chủ yếu là lexical; realpath khác với normalize.
- **“`realpath` rồi `readFile` bảo đảm chống mọi race.”** Đích có thể bị thay đổi giữa check/open nếu actor không tin cậy có quyền ghi.
- **“`O_NOFOLLOW` chặn toàn bộ symlink path.”** Với nhiều cấp, nó thường chỉ bảo vệ thành phần cuối của open tương ứng; cần traversal đúng.
- **“Tệp ở dưới root nên tenant nào cũng xem được.”** Authorization theo object/tenant vẫn bắt buộc.
- **“Tên file user chỉ là một string vô hại.”** Nếu dùng làm path, đó là chỉ dẫn truy cập tài nguyên.
- **“URL encoding giúp chặn path traversal.”** URL component encoding không phải filesystem authorization.
- **“Chỉ cần lowercase/Unicode normalization.”** Có thể làm sai identity/collision; cần contract rõ và mapping.
- **“Đã kiểm tra khi upload nên không cần kiểm tra khi download.”** Quyền, file content và path mapping có thể thay đổi.
- **“Dùng tên upload gốc giúp tránh trùng.”** Tên gốc có thể trùng, chứa path syntax hoặc gây ghi đè.
- **“Giải nén ZIP vào folder riêng là tự động an toàn.”** Entry names và symlink/extraction races vẫn cần xử lý.
- **“Có allowlist là tệp không bao giờ bị thay đổi.”** Storage permissions/integrity là biện pháp riêng.
- **“Có container thì process không thể truy cập nhầm file.”** Container/mount isolation phụ thuộc cấu hình, không thay API policy.
- **“Chỉ test happy path là đủ.”** Cần test path alias, symlink, permission, concurrency và action-specific quyền.
- **“Một hàm helper an toàn chứng minh mọi đường xử lý an toàn.”** Wrapper, background worker hoặc exporter có thể mở path bằng code khác.

## 19. Checklist code review: File path allowlist

1. Tính năng có thể nhận **file ID/key** thay vì raw filesystem path không?
2. Mapping từ ID sang path/storage key có do server tạo và được bảo vệ khỏi user sửa không?
3. User có được phép liệt kê/mở những ID nào; có authorization theo principal/tenant/action không?
4. Có tránh nối raw input vào `open`, `readFile`, `Files.copy`, `delete`, `rename` hoặc archive extraction path không?
5. Với static files, có mapping key → basename cố định và thư mục do deployment quản lý không?
6. Nếu dùng directory-root allowlist, có canonicalize root và target và kiểm tra Path/relative components, không dùng string prefix không?
7. Nếu tệp chưa tồn tại, có dùng thiết kế tạo mới với parent trusted, server-generated basename và exclusive open không?
8. Có mô tả rõ chính sách symlink: từ chối, hoặc theo target chỉ trong root và không có race không?
9. Nếu directory có thể bị actor ngoài sửa, có descriptor-relative/no-follow open hoặc storage service an toàn thay vì check-then-open không?
10. Có xét hard links, mount/bind mounts, Windows reparse points, UNC, drive paths và OS-specific semantics theo môi trường không?
11. Có phân biệt raw URL path, percent decoding, filesystem path và object storage key không?
12. Tên file gốc của upload có được tách khỏi storage path, chỉ dùng cho display và response headers không?
13. Có kiểm tra loại file thực, giới hạn bytes/timeout/concurrency và không mở directory/device như regular file không?
14. Với file xuất ra web, Content-Disposition/MIME/header output có được xây dựng bằng API phù hợp không?
15. Với ZIP/TAR, có tách extraction sandbox, từ chối absolute/parent/link entries và đặt quotas không?
16. Với thao tác update/delete/move, có kiểm tra cả nguồn/đích, quyền hành động, atomicity và race conditions không?
17. Tests có tạo file canary bên ngoài root, symlink trong root, sibling-prefix directory và Windows variants khi phù hợp không?
18. Test có xác nhận **không mở file ngoài root**, chứ không chỉ HTTP trả lỗi hoặc không thấy nội dung nhạy cảm trong response không?
19. Khi filesystem/storage thay đổi, có chạy lại regression test trên đúng OS/mount/provider và quyền process không?
20. Các yêu cầu bị từ chối có được audit bằng file ID/action/outcome mà không rò thông tin filesystem nhạy cảm không?

**Nguyên tắc cốt lõi:** **allowlist phải giới hạn đối tượng file được phép truy cập, không chỉ kiểm tra một chuỗi path trông hợp lệ**. Ưu tiên định danh file bằng key/ID và ánh xạ sang storage do server kiểm soát; kiểm tra quyền user/tenant trước thao tác; dùng path-component containment và realpath khi cần, đồng thời xử lý symlink/TOCTOU ở thời điểm mở file nếu storage có writer không tin cậy. Kết hợp quyền filesystem tối thiểu, giới hạn tài nguyên và kiểm thử trên môi trường triển khai thật để bảo vệ cả tính bí mật lẫn tính toàn vẹn của dữ liệu tệp.
