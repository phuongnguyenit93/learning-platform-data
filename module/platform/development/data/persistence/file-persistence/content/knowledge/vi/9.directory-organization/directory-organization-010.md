# Kiểm tra tính nhất quán giữa manifest và các tệp thực tế

Trong một kho dữ liệu dựa trên tệp, manifest mô tả những tệp thuộc về một tập dữ liệu hoặc một generation đã công bố. Nó có thể ghi lại đường dẫn tương đối, ID đối tượng, loại dữ liệu, kích thước, checksum, phiên bản định dạng và quan hệ giữa các tệp. Theo thời gian, manifest và filesystem có thể lệch nhau: manifest trỏ đến tệp đã mất, tệp bị cắt hoặc thay đổi nội dung, một tệp mới chưa được đăng ký, hay các tệp thuộc nhiều generation bị trộn lẫn.

Kiểm tra tính nhất quán là quá trình đối chiếu **những gì manifest tuyên bố** với **những gì thực sự tồn tại và đọc được trên filesystem**. Kiểm tra phải phân biệt tệp thiếu, tệp thừa, tệp sai kích thước, checksum không khớp, đường dẫn không an toàn, bản ghi sai định dạng và dữ liệu thuộc generation khác. Việc phát hiện sai lệch không đồng nghĩa được phép tự động xóa hoặc sửa tệp; cần có chính sách phục hồi riêng để tránh làm mất dữ liệu hợp lệ.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi, tổ chức thư mục, ghi nguyên tử, kiểm soát toàn vẹn, khôi phục sự cố và backup. Các ví dụ dùng Java 11 trở lên. Parser manifest và validator định dạng nghiệp vụ là các thành phần do ứng dụng cung cấp.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của manifest và xác định manifest có thẩm quyền đến mức nào.
- Đối chiếu danh sách tệp mong đợi với inventory thực tế.
- Phát hiện tệp thiếu, tệp mồ côi, đường dẫn trùng, sai kích thước và checksum.
- Kiểm tra schema version, generation, record count và tham chiếu giữa các tệp.
- Duyệt cây thư mục an toàn bằng Java NIO.2.
- Tránh path traversal và xử lý symbolic link theo chính sách.
- Kiểm tra trên một snapshot nhất quán để tránh báo lỗi giả do writer đang hoạt động.
- Thiết kế báo cáo sai lệch và quy trình reconcile/repair có thể kiểm toán.
- Kiểm thử crash, backup/restore và manifest không khớp dữ liệu.

## 1. Manifest mô tả điều gì?

Manifest là metadata mô tả một tập tệp được quản lý như một đơn vị. Tùy kiến trúc, manifest có thể là inventory, mô tả generation, điểm công bố hoặc hợp đồng giữa writer và reader.

Ví dụ một manifest đơn giản:

```json
{
  "manifestVersion": 1,
  "dataset": "customers",
  "generation": 42,
  "files": [
    {
      "id": "C-1001",
      "path": "records/C-1001.json",
      "formatVersion": 2,
      "size": 184,
      "sha256": "a4f1..."
    },
    {
      "id": "C-1002",
      "path": "records/C-1002.json",
      "formatVersion": 2,
      "size": 201,
      "sha256": "b9c2..."
    }
  ]
}
```

Các trường thường có ý nghĩa:

- `manifestVersion`: phiên bản cấu trúc của chính manifest.
- `dataset`: tên tập dữ liệu mà manifest quản lý.
- `generation`: phiên bản dữ liệu đã được công bố.
- `id`: định danh logic của đối tượng.
- `path`: đường dẫn tương đối bên dưới root dữ liệu.
- `formatVersion`: phiên bản định dạng nội dung của tệp.
- `size`: kích thước mong đợi tính bằng byte.
- `sha256`: digest dùng để phát hiện nội dung bị thay đổi hoặc hỏng.

Manifest thực tế có thể thêm `recordCount`, `createdAt`, `sourceGeneration`, `indexVersion`, `previousGeneration`, `operationId`, `partition`, `mediaType` hoặc danh sách phụ thuộc. Chỉ thêm trường khi có quy tắc rõ ràng về cách tạo, kiểm tra và tiến hóa schema.

### Manifest không tự động là nguồn dữ liệu nghiệp vụ

Manifest thường là metadata có thẩm quyền về **tập tệp được công bố** và **phiên bản của chúng**, nhưng không nhất thiết chứa dữ liệu nghiệp vụ. Nếu manifest nói một khách hàng có ID `C-1001` nhưng tệp record bị mất, manifest không thể khôi phục nội dung khách hàng.

Kiến trúc phải chỉ định rõ:

- Tệp nào là dữ liệu nguồn.
- Manifest là inventory được tạo từ source hay là commit record công bố generation.
- Thành phần nào có thể rebuild.
- Khi manifest và filesystem bất đồng, bên nào được dùng để phục hồi và bằng chứng nào được yêu cầu.

Không chọn một cách mù quáng “manifest luôn đúng” hoặc “filesystem luôn đúng”. Manifest có thể bị ghi dở, cũ hoặc hỏng; filesystem có thể chứa orphan, tệp bị sửa ngoài ứng dụng hoặc thiếu dữ liệu do lỗi lưu trữ.

## 2. Những chiều nhất quán cần kiểm tra

Một phép kiểm tra đầy đủ không chỉ gọi `Files.exists()` cho từng đường dẫn. Có nhiều lớp nhất quán:

| Lớp kiểm tra | Câu hỏi | Ví dụ sai lệch |
|---|---|---|
| Cấu trúc manifest | Manifest parse được và đúng schema không? | Thiếu `generation`, `files` không phải array, version không hỗ trợ. |
| Tính duy nhất | Path và object ID có bị lặp không? | Hai entry cùng trỏ `records/C-1001.json`. |
| Tồn tại | Mọi entry có tệp tương ứng không? | Manifest tham chiếu `C-1002.json` nhưng tệp đã mất. |
| Kiểu đối tượng | Đường dẫn có phải regular file theo chính sách không? | Đường dẫn là thư mục hoặc symbolic link. |
| Kích thước | Byte count có khớp không? | Manifest ghi 184 byte nhưng tệp hiện có 120 byte. |
| Nội dung | Checksum hoặc hash có khớp không? | Tệp bị sửa một byte hoặc ghi dở. |
| Định dạng | Header, schema, version và record count có hợp lệ không? | `formatVersion` không được hỗ trợ hoặc record bị cắt. |
| Generation | Các tệp có thuộc cùng generation không? | Manifest generation 42 nhưng header tệp ghi generation 41. |
| Tham chiếu | Các file liên quan có tồn tại và khớp ID không? | Index trỏ đến record không tồn tại. |
| Inventory ngược | Có tệp được quản lý nhưng không có trong manifest không? | Orphan file còn sót sau crash hoặc thao tác copy thủ công. |

Nên báo cáo từng loại riêng. Ví dụ `MISSING_FILE`, `UNEXPECTED_FILE`, `SIZE_MISMATCH`, `CHECKSUM_MISMATCH`, `UNSUPPORTED_FORMAT` và `GENERATION_MISMATCH` giúp người vận hành biết bước phục hồi phù hợp.

## 3. Xác định phạm vi inventory

Trước khi quét filesystem, phải xác định chính xác root và tập tệp mà manifest quản lý. Không nên duyệt toàn bộ thư mục ứng dụng rồi coi mọi tệp không được khai báo là lỗi.

Ví dụ:

```text
data/
  manifests/
    customers-g42.json
  generations/
    customers-g42/
      records/
      attachments/
      indexes/
  staging/
  quarantine/
  locks/
  logs/
```

Trong cấu trúc này, manifest `customers-g42.json` chỉ quản lý nội dung bên trong `generations/customers-g42/`. Các tệp trong `staging/`, `quarantine/`, `locks/` và `logs/` có vòng đời riêng, không nên bị báo là orphan của generation.

Một số quy tắc cần ghi rõ:

- Root nào được quét và root nào bị loại trừ.
- Phần mở rộng nào thuộc tập dữ liệu.
- Tệp tạm có được bỏ qua hay phải báo cáo riêng.
- Thư mục con nào là partition được quản lý.
- Symbolic link có được phép hay không.
- File manifest và lock file có nằm trong inventory hay không.

Chỉ so sánh inventory trong phạm vi đã định nghĩa. Nếu không, một log vận hành hoặc file backup hợp lệ có thể bị phân loại nhầm thành tệp mồ côi.

## 4. Đối chiếu hai chiều: expected và actual

Có thể mô hình hóa phép kiểm tra bằng hai tập:

- `expected`: các đường dẫn được manifest khai báo.
- `actual`: các tệp thực tế tìm thấy trong vùng dữ liệu được quản lý.

Phép so sánh cơ bản:

| Tập hợp | Ý nghĩa |
|---|---|
| `expected ∩ actual` | Tệp có trong manifest và filesystem; tiếp tục kiểm tra size, hash, format. |
| `expected - actual` | Tệp thiếu (manifest tham chiếu nhưng filesystem không có). |
| `actual - expected` | Tệp không được manifest tham chiếu; có thể là orphan hoặc tệp ngoài phạm vi. |

Ví dụ:

```text
Manifest expected:  A.json, B.json, C.json
Filesystem actual:  A.json, C.json, D.json

Khớp cơ bản:        A.json, C.json
Thiếu:              B.json
Không được khai báo: D.json
```

Không tự động xóa `D.json`. Nó có thể là dữ liệu mới được writer tạo nhưng chưa công bố, một tệp cần nhập vào manifest, hoặc một tệp còn lại từ generation trước. Cần xác định trạng thái và quyền sở hữu trước khi sửa.

## 5. Đọc manifest và xác thực schema

Trước khi truy cập các tệp được liệt kê, phải xác thực chính manifest:

- Tệp manifest có kích thước trong giới hạn không?
- Encoding có đúng quy ước, ví dụ UTF-8 không?
- `manifestVersion` có được hỗ trợ không?
- `generation` có hợp lệ và nằm trong phạm vi không?
- Danh sách `files` có giới hạn số entry không?
- Các trường bắt buộc có đầy đủ và đúng kiểu không?
- Path có duy nhất sau chuẩn hóa không?
- ID có duy nhất theo quy tắc dataset không?
- Kích thước có không âm và không vượt giới hạn không?
- Checksum có đúng độ dài và dạng hex không?

Đặt giới hạn kích thước manifest và số entry để tránh dữ liệu lỗi làm ứng dụng cấp phát quá lớn. Nếu manifest không hợp lệ, không tiếp tục dùng các path một cách mù quáng. Giữ nguyên file để điều tra và tìm generation/backup hợp lệ khác theo recovery policy.

## 6. Đường dẫn trong manifest phải an toàn

Manifest nên lưu đường dẫn tương đối bên dưới một root đã cấu hình, không lưu đường dẫn tuyệt đối phụ thuộc máy. Ví dụ:

```text
records/C-1001.json
attachments/2026/12/file-001.bin
```

Khi resolve path, phải từ chối đường dẫn tuyệt đối, thành phần `..`, path rỗng và mọi đường dẫn sau chuẩn hóa thoát khỏi root.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path resolveManagedPath(Path root, String relativeName) throws IOException {
    if (relativeName == null || relativeName.isBlank()) {
        throw new IOException("Manifest path is empty");
    }

    Path relative = Path.of(relativeName);
    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new IOException("Absolute paths are not allowed in manifest");
    }

    for (Path part : relative) {
        String segment = part.toString();
        if (segment.equals("..") || segment.equals(".")) {
            throw new IOException("Path traversal segment is not allowed");
        }
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path resolved = normalizedRoot.resolve(relative).normalize();
    if (!resolved.startsWith(normalizedRoot)) {
        throw new IOException("Manifest path escapes managed root");
    }

    Path current = normalizedRoot;
    for (Path part : relative) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links are not allowed in managed paths");
        }
    }
    return resolved;
}
```

Đây là kiểm tra cú pháp đường dẫn. Nó chưa giải quyết symbolic link. Một entry con có thể là symlink trỏ ra ngoài root dù `normalize()` vẫn cho kết quả nằm bên dưới root. Nếu symlink không được phép, kiểm tra bằng `Files.isSymbolicLink()` và dùng `NOFOLLOW_LINKS` khi kiểm tra kiểu tệp. Cần hạn chế quyền ghi trên thư mục cha để tác nhân khác không thể thay entry giữa lúc kiểm tra và lúc đọc.

### Vì sao nên lưu path tương đối?

Đường dẫn tuyệt đối như `D:\\app\\data\\records\\A.json` gắn manifest với một máy và một ổ đĩa. Khi restore sang máy khác, root thay đổi. Path tương đối giữ cấu trúc logic và cho phép ứng dụng resolve bên dưới root mới.

Quy ước separator trong manifest nên được chuẩn hóa, ví dụ dùng `/`, rồi chuyển qua `Path` của provider hiện tại. Không tự nối chuỗi đường dẫn bằng dấu phân cách của hệ điều hành.

## 7. Kiểm tra file tồn tại và loại đối tượng

Sau khi resolve path an toàn, kiểm tra tệp theo chính sách:

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

boolean isManagedRegularFile(Path path) {
    return !Files.isSymbolicLink(path)
            && Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS);
}
```

`Files.exists(path)` có thể trả về `false` khi không xác định được sự tồn tại do lỗi truy cập; nó không phân biệt mọi nguyên nhân. Với kiểm tra cần báo cáo chính xác, có thể dùng `readAttributes` và xử lý `NoSuchFileException`, `AccessDeniedException` hoặc lỗi I/O riêng.

Không dùng `Files.isRegularFile(path)` mặc định nếu chính sách yêu cầu không đi theo symbolic link. Dùng `NOFOLLOW_LINKS` để kiểm tra chính entry được chỉ định. Nếu symbolic link được cho phép, cần quy tắc rõ về đích được phép và xác minh đích vẫn nằm trong root an toàn.

Ngoài regular file, manifest có thể mô tả thư mục partition hoặc file đặc biệt theo thiết kế. Khi đó phải kiểm tra đúng loại đối tượng thay vì áp dụng một điều kiện chung cho mọi entry.

## 8. Kiểm tra kích thước và checksum

Kích thước là kiểm tra rẻ giúp phát hiện tệp bị cắt hoặc tăng/giảm bất thường:

```java
long actualSize = Files.size(path);
if (actualSize != entry.expectedSize()) {
    reportSizeMismatch(path, entry.expectedSize(), actualSize);
}
```

Kích thước khớp không chứng minh nội dung đúng. Một byte có thể bị thay đổi mà kích thước không đổi. Checksum như SHA-256 giúp phát hiện sự thay đổi nội dung:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

String sha256(Path path) throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return toHex(digest.digest());
}

String toHex(byte[] bytes) {
    StringBuilder result = new StringBuilder(bytes.length * 2);
    for (byte value : bytes) {
        result.append(String.format("%02x", value & 0xff));
    }
    return result.toString();
}
```

`toHex` là helper chuyển byte thành chuỗi hex chữ thường. Khi so sánh, chuẩn hóa chữ hoa/thường hoặc so sánh byte digest sau khi parse hex. Không tính hash bằng cách đọc toàn bộ tệp vào `byte[]`; ví dụ dùng buffer cố định nên phù hợp hơn với tệp lớn.

### Checksum không chứng minh nguồn gốc

Nếu manifest và payload đều có thể bị kẻ tấn công sửa, người đó có thể thay payload rồi cập nhật checksum trong manifest. SHA-256 phát hiện hỏng ngẫu nhiên hoặc sai lệch so với manifest đáng tin cậy, nhưng không tự xác thực nguồn gốc. Khi cần chống sửa đổi có chủ đích, dùng HMAC/chữ ký số và bảo vệ khóa hoặc manifest gốc ở miền tin cậy riêng.

## 9. Kiểm tra định dạng và generation bên trong tệp

Một tệp có thể tồn tại, đúng kích thước và checksum khớp với manifest nhưng vẫn không dùng được nếu manifest được tạo từ nội dung sai hoặc schema không tương thích. Validator nên kiểm tra:

- Magic number và format version.
- Header length, record count và offset.
- Các length prefix không âm, không vượt giới hạn và không gây overflow.
- Record cuối không bị cắt.
- Checksum ở cấp record nếu format có.
- ID trong nội dung khớp với ID trong manifest.
- Generation trong header khớp với generation manifest.
- Tham chiếu attachment/index tồn tại và có đúng loại.

Ví dụ manifest khai báo generation `42`, nhưng header của một file record ghi generation `41`. Đây là `GENERATION_MISMATCH` dù checksum hoàn toàn hợp lệ. Tệp có thể thuộc một snapshot cũ bị copy nhầm vào generation mới.

Đối với tệp lớn, không cần parse toàn bộ vào heap. Có thể đọc header, quét record theo buffer và tính checksum streaming. Quy tắc validation phải giống parser mà ứng dụng dùng khi đọc dữ liệu bình thường.

## 10. Kiểm tra hai chiều bằng Java

Một checker thường có hai pha:

1. Duyệt manifest, xác minh mọi entry có file tương ứng và nội dung đúng.
2. Duyệt vùng dữ liệu được quản lý, tìm các file thực tế không được manifest tham chiếu.

Ví dụ dưới đây dùng các model và codec do ứng dụng cung cấp. Nó minh họa kiểm tra đường dẫn, file type, kích thước, checksum và orphan. Manifest được lưu bên ngoài `managedRoot` để quá trình quét actual không coi chính manifest là dữ liệu thừa.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.security.NoSuchAlgorithmException;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Stream;

final class ManifestEntry {
    private final String id;
    private final String relativePath;
    private final long size;
    private final String sha256;

    ManifestEntry(String id, String relativePath, long size, String sha256) {
        this.id = id;
        this.relativePath = relativePath;
        this.size = size;
        this.sha256 = sha256;
    }

    String id() { return id; }
    String relativePath() { return relativePath; }
    long size() { return size; }
    String sha256() { return sha256; }
}

final class Manifest {
    private final long generation;
    private final List<ManifestEntry> entries;

    Manifest(long generation, List<ManifestEntry> entries) {
        this.generation = generation;
        this.entries = entries;
    }

    long generation() { return generation; }
    List<ManifestEntry> entries() { return entries; }
}

interface ManifestCodec {
    Manifest read(Path manifestPath) throws IOException;
}

void checkManifest(Path manifestPath, Path managedRoot,
                   ManifestCodec codec) throws IOException,
                   NoSuchAlgorithmException {
    Manifest manifest = codec.read(manifestPath);
    Path root = managedRoot.toRealPath();
    Set<String> expected = new HashSet<>();
    Set<String> ids = new HashSet<>();

    for (ManifestEntry entry : manifest.entries()) {
        if (!ids.add(entry.id())) {
            report("DUPLICATE_ID", entry.id());
        }

        Path file;
        try {
            file = resolveManagedPath(root, entry.relativePath());
        } catch (IOException invalidPath) {
            report("INVALID_PATH", entry.relativePath());
            continue;
        }

        String key = root.relativize(file).toString();
        if (!expected.add(key)) {
            report("DUPLICATE_PATH", key);
            continue;
        }

        BasicFileAttributes attributes;
        try {
            attributes = Files.readAttributes(
                    file, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        } catch (NoSuchFileException missing) {
            report("MISSING_FILE", key);
            continue;
        } catch (IOException inaccessible) {
            report("UNVERIFIABLE", key);
            continue;
        }
        if (attributes.isSymbolicLink()) {
            report("SYMBOLIC_LINK", key);
            continue;
        }
        if (!attributes.isRegularFile()) {
            report("WRONG_FILE_TYPE", key);
            continue;
        }

        long actualSize = attributes.size();
        if (actualSize != entry.size()) {
            report("SIZE_MISMATCH", key);
            continue;
        }

        String actualHash;
        try {
            actualHash = sha256(file);
        } catch (IOException unreadable) {
            report("UNVERIFIABLE", key);
            continue;
        }
        if (!actualHash.equalsIgnoreCase(entry.sha256())) {
            report("CHECKSUM_MISMATCH", key);
        }
    }

    try (Stream<Path> paths = Files.walk(root)) {
        paths.filter(path -> !path.equals(root))
             .forEach(path -> {
                 String key = root.relativize(path).toString();
                 if (Files.isSymbolicLink(path)) {
                     report("UNEXPECTED_SYMLINK", key);
                 } else if (Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)
                         && !expected.contains(key)) {
                     report("UNEXPECTED_FILE", key);
                 }
             });
    }
}
```

`report` là hàm ghi nhận issue vào báo cáo, không phải API Java. `ManifestCodec` chịu trách nhiệm parse và giới hạn kích thước/schema manifest. Các helper `resolveManagedPath` và `sha256` được trình bày ở những phần trước. Ví dụ rút gọn này coi mọi regular file bên trong `managedRoot` đều thuộc inventory; nếu thư mục có staging hoặc file phụ, hãy giới hạn vùng quét hoặc thêm quy tắc loại trừ rõ ràng.

Trong code production, nên xử lý lỗi riêng cho từng entry để một tệp không đọc được không làm dừng toàn bộ báo cáo. Đồng thời kiểm tra `entry.id()`, `relativePath`, `size` và `sha256` không null; giới hạn số entry; xác thực format/generation bên trong file; và không bỏ qua lỗi I/O khi duyệt actual tree.

## 11. Tránh báo sai khi dữ liệu đang được cập nhật

Checker có thể báo `MISSING_FILE` nếu writer vừa xóa tệp cũ nhưng chưa công bố manifest mới. Nó cũng có thể báo `UNEXPECTED_FILE` nếu writer đã tạo tệp mới trong staging của cùng root nhưng chưa commit. Đây không nhất thiết là corruption; có thể chỉ là checker và writer đang nhìn các thời điểm khác nhau.

Các cách tạo snapshot nhất quán:

### Quét generation bất biến

Writer tạo thư mục generation mới, hoàn tất toàn bộ file, kiểm tra rồi công bố manifest/pointer. Sau khi công bố, generation không bị sửa tại chỗ. Checker quét đúng generation được manifest chỉ ra.

### Dùng khóa đọc cấp dataset

Checker lấy shared/read lock trong suốt quá trình đọc manifest và inventory. Writer cần exclusive/write lock khi thay đổi tập tệp hoặc công bố generation. Cách này dễ hiểu nhưng có thể chặn writer trong thời gian quét dài.

### Snapshot hoặc filesystem snapshot

Nếu nền tảng hỗ trợ snapshot nhất quán, checker có thể quét snapshot thay vì cây dữ liệu đang thay đổi. Cần xác minh semantics của snapshot và cách manifest được gắn với snapshot đó.

### Snapshot cộng watermark

Với journal, ghi nhận watermark/sequence rồi kiểm tra snapshot đến watermark đó. Nếu writer tiếp tục append, các thay đổi sau watermark được xử lý ở lượt kế tiếp. Cần đảm bảo manifest, snapshot và journal dùng cùng một quy tắc sequence.

Không chỉ đọc manifest một lần rồi quét thư mục đang thay đổi mà không có giao thức. Kết quả có thể phản ánh nhiều thời điểm khác nhau và không đủ cơ sở để tự động sửa.

## 12. Race condition giữa kiểm tra và sử dụng

Giả sử checker xác minh file có checksum đúng, sau đó một writer khác thay thế file trước khi ứng dụng đọc. Kết quả kiểm tra không còn phản ánh nội dung mà reader sử dụng. Đây là race giữa time-of-check và time-of-use (TOCTOU).

Giải pháp tùy mô hình:

- Dùng generation bất biến để file đã công bố không bị sửa.
- Giữ read lock trong suốt thời gian kiểm tra và sử dụng nếu mọi writer tuân thủ cùng khóa.
- Mở file một lần và đọc qua cùng handle sau khi xác minh, nếu semantics thay thế của nền tảng phù hợp.
- So sánh generation/version/checksum tại thời điểm tiêu thụ dữ liệu.
- Không cho tác nhân không tin cậy quyền ghi vào cây thư mục.

Đọc `size` rồi hash file qua hai lần mở riêng cũng có thể thấy hai phiên bản khác nhau nếu file bị thay giữa chừng. Trong môi trường mutable, cần snapshot/lock hoặc kiểm tra thuộc tính/version trước và sau; cách so sánh timestamp/kích thước chỉ là phát hiện bổ sung, không thay thế một snapshot nhất quán.

## 13. Phân loại sai lệch và mức độ nghiêm trọng

Không phải mọi sai lệch đều cần dừng toàn bộ ứng dụng. Nên phân loại theo tác động nghiệp vụ:

| Issue | Mức độ thường gặp | Hành động gợi ý |
|---|---|---|
| Manifest parse/schema lỗi | Critical | Không dùng manifest; tìm generation/backup hợp lệ. |
| Tệp nguồn được tham chiếu nhưng mất | Critical | Dừng thao tác phụ thuộc, phục hồi từ backup/replica. |
| Checksum nguồn không khớp | Critical | Cách ly, xác minh backup và không ghi đè bằng dữ liệu chưa kiểm chứng. |
| Tệp mồ côi trong staging | Warning/Expected | Kiểm tra operation owner và tuổi; cleanup theo lifecycle. |
| Tệp mồ côi trong active generation | Warning hoặc Critical | Xác định có phải file chưa publish hay file ngoài giao thức. |
| Index thiếu hoặc stale | Có thể Degraded | Rebuild từ source nếu đủ điều kiện. |
| Manifest generation không khớp pointer | Critical | Xác định commit point và chọn generation hợp lệ. |
| Tệp phụ không bắt buộc bị thiếu | Theo policy | Tái tạo nếu có thể hoặc báo degraded. |
| Tệp không đọc được do permission | Operational | Sửa quyền/cấu hình; không phân loại nhầm thành file không tồn tại. |

Checker nên xuất mã issue ổn định, path/ID liên quan, generation, expected/actual value, thời gian kiểm tra và mức độ. Không ghi toàn bộ payload nhạy cảm vào log.

## 14. Reconciliation: phát hiện trước, sửa sau

Kiểm tra (validation) và reconcile (đối soát/sửa chữa) nên là hai bước riêng. Checker chỉ đọc và tạo báo cáo. Reconciler thực hiện hành động có kiểm soát dựa trên chính sách.

Quy trình an toàn:

1. Chọn một generation/snapshot nhất quán.
2. Đọc manifest và xác thực schema/version.
3. Quét actual inventory trong đúng phạm vi.
4. Tạo báo cáo đầy đủ, không sửa dữ liệu trong lúc quét.
5. Phân loại từng issue và xác định nguồn có thẩm quyền.
6. Sao lưu/cách ly trước khi thay đổi dữ liệu có rủi ro.
7. Phục hồi file thiếu từ backup/replica đã xác minh hoặc rebuild nếu đó là dữ liệu dẫn xuất.
8. Chỉ đăng ký file mồ côi nếu xác minh được ID, schema, generation và quyền sở hữu.
9. Tạo manifest mới trong staging, tính checksum và kiểm tra lại toàn bộ.
10. Công bố manifest/generation mới bằng cơ chế atomic đã thiết kế.
11. Giữ manifest/generation trước để rollback theo retention.
12. Ghi audit về issue, hành động, kết quả và người/hệ thống thực hiện.

### Không tự động làm các việc sau

- Không xóa mọi tệp không có trong manifest chỉ vì nó là orphan.
- Không tạo tệp rỗng để thay cho file nguồn bị mất.
- Không cập nhật checksum manifest theo nội dung mới nếu chưa xác minh nội dung mới có đúng nghiệp vụ.
- Không chọn generation lớn nhất theo tên thư mục mà bỏ qua trạng thái commit.
- Không thay manifest active bằng manifest được tạo từ một scan không nhất quán.

## 15. Công bố manifest an toàn

Manifest thường là điểm công bố tập file của một generation. Để tránh reader thấy manifest mới nhưng file thành phần chưa sẵn sàng:

1. Tạo thư mục generation mới hoặc staging riêng.
2. Ghi tất cả payload/index cần thiết.
3. Force và đóng các file theo durability contract.
4. Kiểm tra size, checksum, format và quan hệ giữa các file.
5. Ghi manifest tạm trỏ đến đúng generation.
6. Force và đóng manifest tạm.
7. Công bố generation/manifest bằng atomic move hoặc cập nhật một pointer duy nhất.
8. Reader đọc pointer/manifest một lần rồi dùng cùng generation.

Nếu manifest và payload nằm ở nhiều vị trí, nhiều lần move riêng lẻ không tạo transaction. Một cách phổ biến là đặt toàn bộ thành phần trong thư mục generation bất biến và chỉ thay một pointer nhỏ như `CURRENT`. Pointer là điểm công bố; manifest bên trong generation mô tả chính xác các thành phần.

Atomic move bảo vệ namespace theo khả năng provider; force bảo vệ nội dung tệp theo hợp đồng lưu trữ. Durability của directory entry sau crash vẫn phụ thuộc nền tảng và cần kiểm thử riêng.

## 16. Recovery khi manifest và filesystem không khớp

Khi khởi động hoặc chạy job kiểm tra, ứng dụng cần một state machine thay vì tự chọn file tùy tiện:

```text
Đọc CURRENT / manifest
        |
        v
Manifest parse và version hợp lệ?
   | Có                 | Không
   v                    v
Kiểm tra generation   Tìm generation/backup hợp lệ
   |                    |
   v                    v
Đối chiếu file        Xác minh backup/manifest
   |
   v
Checksum/format/refs hợp lệ?
   | Có                 | Không
   v                    v
Cho phép sử dụng      Cách ly / phục hồi / degraded mode
```

Nếu active manifest hỏng, tìm generation trước hoặc backup theo thứ tự đã định. Nếu manifest hợp lệ nhưng file nguồn bị mất, khôi phục file từ backup/replica có checksum được xác minh. Nếu chỉ index bị thiếu, rebuild từ source. Nếu có file orphan, giữ nguyên cho đến khi xác định nó thuộc operation nào.

Recovery cần ghi lại generation được chọn và lý do. Không chỉ dựa vào thời gian sửa đổi vì timestamp có thể không phản ánh thứ tự commit.

## 17. Backup và restore phải kiểm tra manifest cùng payload

Một backup nhất quán cần giữ được quan hệ giữa manifest, payload, index và metadata generation. Nếu backup manifest mới nhưng thiếu một tệp payload, restore sẽ tạo một kho không nhất quán. Nếu backup payload cũ cùng manifest mới, checksum/generation sẽ không khớp.

Khi backup:

- Chọn generation bất biến hoặc snapshot nhất quán.
- Sao lưu manifest và toàn bộ tệp được manifest tham chiếu.
- Ghi checksum/manifest digest vào backup catalog đáng tin cậy.
- Giữ version schema/format cần thiết để đọc dữ liệu cũ.
- Xác định rõ index nào có thể rebuild và index nào backup để đáp ứng RTO.

Khi restore:

1. Khôi phục vào thư mục riêng, không ghi đè active ngay.
2. Kiểm tra manifest schema và generation.
3. Đối chiếu hai chiều manifest với inventory.
4. Tính lại checksum và kiểm tra định dạng.
5. Xác minh tham chiếu giữa record, attachment và index.
6. Chạy kiểm tra nghiệp vụ mẫu.
7. Chỉ công bố khi toàn bộ điều kiện bắt buộc đạt.

Một backup chỉ được coi là có thể sử dụng sau khi đã restore thử và validator của ứng dụng chấp nhận dữ liệu.

## 18. Hiệu năng của consistency check

Kiểm tra mọi checksum có thể tốn nhiều I/O, đặc biệt với kho có hàng triệu file hoặc nhiều terabyte dữ liệu. Có thể chia mức kiểm tra:

| Mức | Công việc | Khi dùng |
|---|---|---|
| Quick check | Parse manifest, kiểm tra generation, sự tồn tại và kích thước | Startup hoặc health check thường xuyên. |
| Metadata check | Thêm file type, version/header, record count và reference checks | Job định kỳ hoặc trước publication. |
| Full integrity scan | Hash toàn bộ nội dung và kiểm tra format đầy đủ | Theo lịch, sau restore hoặc trước release quan trọng. |
| Targeted check | Hash các file mới/đã thay đổi hoặc file có cảnh báo | Sau mỗi commit hoặc xử lý sự cố. |

Các tối ưu cần cẩn trọng:

- Dùng streaming hash với buffer cố định để không nạp tệp lớn vào heap.
- Chia partition và xử lý song song có giới hạn để không làm nghẽn storage.
- Lưu checksum theo generation và chỉ bỏ qua hash khi có bằng chứng file không thể thay đổi.
- Dùng manifest hash hoặc Merkle tree nếu cần kiểm tra nhanh các partition lớn.
- Đo latency và I/O impact trên workload production-like.

Không chỉ dựa vào size và modification time để bỏ qua hash nếu tác nhân có thể sửa nội dung mà giữ metadata hoặc filesystem không cập nhật timestamp như kỳ vọng. Tối ưu phải dựa trên mô hình tin cậy và tính bất biến của generation.

## 19. Báo cáo consistency và vận hành

Một báo cáo hữu ích nên có:

- Dataset, manifest path, manifest version và generation.
- Thời điểm bắt đầu/kết thúc và snapshot được kiểm tra.
- Tổng số entry trong manifest và tổng file thực tế.
- Số file khớp, thiếu, thừa, sai loại, sai size, sai hash và sai format.
- Số ID/path trùng và tham chiếu bị đứt.
- Danh sách issue có mã, path tương đối, object ID và expected/actual value.
- Hành động reconcile đã thực hiện, kết quả và audit ID.
- Kết luận `CONSISTENT`, `DEGRADED`, `INCONSISTENT` hoặc `UNVERIFIABLE`.

`UNVERIFIABLE` khác với `INCONSISTENT`: có thể checker không đọc được file do permission hoặc storage outage nên chưa thể kết luận nội dung sai. Giữ trạng thái này để tránh tự động phục hồi sai.

Theo dõi xu hướng orphan, checksum mismatch, thời gian full scan và tỷ lệ lookup fallback. Một sai lệch tăng dần có thể chỉ ra bug trong publication protocol hoặc cleanup.

## 20. Những lỗi thường gặp

### Chỉ kiểm tra file được manifest tham chiếu

Bạn sẽ không phát hiện orphan hoặc tệp mới chưa được công bố. Cần đối chiếu cả hai chiều trong phạm vi inventory rõ ràng.

### Xem mọi orphan là rác

Orphan có thể là staging chưa commit, file thuộc operation đang chạy hoặc dữ liệu cần phục hồi. Phân loại trước khi xóa.

### Chỉ kiểm tra `Files.exists()`

File có thể sai loại, sai kích thước, hỏng nội dung hoặc thuộc generation khác. Kiểm tra type, size, checksum và format.

### Tin path trong manifest

Path có thể chứa `..`, là absolute path hoặc trỏ qua symbolic link ra ngoài root. Resolve và xác thực trước khi mở.

### Quét khi writer đang cập nhật

Checker có thể thấy trạng thái giữa chừng. Dùng immutable generation, snapshot hoặc lock phù hợp.

### Hash xong rồi cho rằng file không thể đổi

Writer có thể thay file sau khi hash. Dùng generation bất biến, lock hoặc kiểm tra version khi sử dụng.

### Cập nhật manifest để khớp file mà không xác minh

Điều này có thể hợp thức hóa dữ liệu hỏng hoặc file ngoài giao thức. Xác định nguồn có thẩm quyền và validate nghiệp vụ trước khi reconcile.

### Restore payload mà quên manifest/version

Reader có thể không biết cách diễn giải hoặc generation nào được công bố. Backup/restore cả bộ dữ liệu có liên quan.

## 21. Quy trình triển khai

1. Định nghĩa manifest schema, version, generation và root được quản lý.
2. Quy định path tương đối, ID duy nhất, size, checksum và format version.
3. Xác định manifest là inventory, commit record hay cả hai.
4. Đảm bảo writer công bố generation theo thứ tự: payload hoàn tất, manifest hoàn tất, pointer công bố.
5. Xây dựng checker đọc manifest và quét actual inventory trên snapshot nhất quán.
6. Phát hiện missing, unexpected, duplicate, wrong type, size/hash/format/generation mismatch.
7. Phân loại issue và xuất báo cáo không làm thay đổi dữ liệu.
8. Thiết kế reconciler riêng với backup, quarantine, audit và quyền hạn rõ ràng.
9. Kiểm thử crash, concurrent writer, stale manifest và restore.
10. Chạy quick check thường xuyên và full integrity scan theo lịch phù hợp.

## Bài tập thực hành

Thiết kế manifest cho một generation chứa hồ sơ khách hàng, attachment và index. Mỗi entry cần ID, path tương đối, loại tệp, format version, size và SHA-256. Viết parser/codec manifest, validator schema và checker hai chiều để phát hiện file thiếu, file thừa, duplicate path/ID, sai size và checksum không khớp.

Tiếp theo, tạo các lỗi có chủ đích trong thư mục tạm: xóa một file được tham chiếu, thêm orphan, sửa một byte, thay file bằng symbolic link, sửa generation trong header và làm hỏng manifest. Xác minh checker phân loại đúng từng issue và không tự xóa hoặc sửa dữ liệu.

Cuối cùng, chạy writer đồng thời với checker để quan sát báo lỗi giả, rồi chuyển sang kiểm tra một generation bất biến hoặc dùng khóa đọc cấp dataset. Thực hiện restore vào thư mục riêng, chạy full integrity scan và chỉ công bố generation khi manifest cùng toàn bộ payload vượt qua validation. Viết báo cáo nêu rõ issue, nguồn có thẩm quyền, hành động phục hồi và bằng chứng xác minh.
