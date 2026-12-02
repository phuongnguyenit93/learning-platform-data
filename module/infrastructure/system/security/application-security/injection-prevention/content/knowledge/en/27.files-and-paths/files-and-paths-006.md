# Archive entry path: kiểm soát đường dẫn bên trong ZIP, TAR và các gói nén

Một file nén không chỉ chứa dữ liệu. ZIP, TAR và nhiều định dạng đóng gói còn chứa **tên entry**, **loại đối tượng**, **đường dẫn tương đối**, **metadata quyền**, **symbolic link**, và đôi khi liên kết tới những entry khác. Khi ứng dụng giải nén, các tên này thường được chuyển thành đường dẫn trên hệ thống file. Nếu dữ liệu từ archive được diễn giải trực tiếp như một đường dẫn có quyền ghi, một entry có thể vượt khỏi thư mục đích hoặc gây ghi đè file ngoài dự kiến.

**Archive entry path** là chủ đề kiểm soát việc biến tên entry trong archive thành một file hoặc thư mục thật, đúng ranh giới tin cậy, đúng chính sách quyền và đúng giới hạn tài nguyên. Lỗ hổng nổi tiếng **Zip Slip** là một ví dụ của **path traversal khi giải nén**: một entry mang các thành phần đi lên thư mục cha có thể khiến ứng dụng ghi file ra bên ngoài thư mục đã định. Nhưng path traversal chỉ là một phần: symlink, hardlink, tên tuyệt đối, quy tắc path Windows, filename collision, kiểu file đặc biệt, metadata nguy hiểm và archive bomb cũng có thể phá vỡ kỳ vọng của một importer.

Trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, chương **File và path**, bài học này tiếp cận archive entry như một nguồn **dữ liệu không tin cậy** có thể bị biến thành **cú pháp điều hướng hệ thống file**. Nguyên lý giống SQL parameterization, OS argument separation, template escaping và các kỹ thuật phòng injection khác: **không cho một chuỗi do bên ngoài cung cấp tự mở rộng quyền điều khiển của chương trình**.

> **Nguyên tắc chính:** Archive entry name không phải đường dẫn hệ thống file được tin cậy. Phải xác định chính sách tên, từ chối entry nguy hiểm, giải nén vào vùng cô lập, giữ mọi thao tác tạo file dưới một root đã được kiểm soát, không theo symlink không đáng tin và áp giới hạn dữ liệu/tài nguyên. Kiểm tra chuỗi đường dẫn là cần thiết nhưng **không đủ** nếu filesystem có thể thay đổi giữa lúc kiểm tra và ghi.

Các ví dụ tên entry có chứa ký hiệu điều hướng chỉ phục vụ phân tích và unit test trên thư mục tạm do người học sở hữu; không thử giải nén archive lạ vào môi trường sản xuất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích archive entry, extraction root, path component, lexical normalization và containment.
- Mô tả cơ chế **Zip Slip** và phân biệt nó với upload filename traversal hoặc filesystem path traversal thông thường.
- Nhận diện các tên entry đáng nghi: **../**, đường dẫn tuyệt đối, ký tự phân tách Windows, drive letter, UNC, tên rỗng, NUL, repeated separators và tên platform-specific.
- Hiểu tại sao **normalize rồi kiểm tra** có thể che giấu traversal ban đầu nếu kiểm tra không đúng thứ tự.
- Phân biệt **kiểm tra đường dẫn theo chuỗi** với **kiểm tra đối tượng thật trên filesystem** và rủi ro TOCTOU.
- Phòng chuỗi tấn công dựa trên **symlink, hardlink, junction/reparse point, special files** và các entry được sắp xếp có chủ đích.
- Thiết kế chính sách **chỉ giải nén regular files/directories** hoặc một tập kiểu entry hữu hạn.
- Giới hạn **entry count, entry sizes, tổng expanded bytes, compression ratio, depth, filename length, CPU/time và concurrency**.
- Viết một bộ trích xuất ZIP mẫu trên Python/POSIX với kiểm tra tên, loại entry và thao tác theo **directory file descriptor**.
- Hiểu giới hạn của các API giải nén tiện dụng ở Python, Java, Node.js và các định dạng TAR.
- Lập ma trận test và kiểm thử rollback/cleanup, collisions, quyền file, cache và hành vi dưới nhiều hệ điều hành.
- Liên hệ archive extraction với downstream injection, malware scanning, sandboxing và authorization.

## 2. Archive entry là gì?

Một ZIP có thể chứa:

~~~text
report.zip
├── manifest.json
├── assets/
│   ├── cover.png
│   └── icon.svg
└── data/
    └── records.csv
~~~

Bên trong archive, những tên như **assets/cover.png** là **chuỗi tên entry**. Chúng không mặc nhiên là đường dẫn an toàn trên hệ thống nơi ứng dụng giải nén.

Giả sử extraction root là:

~~~text
/srv/app/imports/job-123/
~~~

Một entry hợp lệ:

~~~text
data/records.csv
~~~

được ánh xạ thành:

~~~text
/srv/app/imports/job-123/data/records.csv
~~~

Đường dẫn này nằm bên trong extraction root theo dự kiến.

Nhưng nếu code làm phép nối đơn giản:

~~~python
# SAI về mặt thiết kế nếu entry.name chưa được xác thực.
destination = root / entry.name
write_file(destination, entry.data)
~~~

nó đã cho người tạo archive quyền ảnh hưởng cấu trúc đường dẫn. Một chuỗi tên có thành phần đi lên thư mục cha có thể vượt root, hoặc symlink đã tồn tại có thể dẫn tới chỗ khác khi mở file.

### 2.1. File nén chứa dữ liệu lẫn metadata có ý nghĩa thực thi

Một archive entry có thể mô tả:

| Trường | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| **Name/path** | Nơi dự kiến tạo file trong archive tree | Traversal, absolute path |
| **Type** | Regular file, directory, symlink, hardlink, special | Ghi ngoài root hoặc tác động hệ thống |
| **Uncompressed size** | Kích thước sau giải nén | Disk/memory exhaustion |
| **Compressed size** | Kích thước trong archive | Compression-ratio abuse |
| **Mode/permissions** | Bit quyền trên POSIX | Executable/setuid, quyền quá rộng |
| **Owner/group** | UID/GID hoặc tên | Privilege/ownership confusion |
| **Modification time** | Timestamp | Bất thường forensic/cache |
| **Link target** | Đích liên kết ở TAR hoặc ZIP symlink metadata | Escape extraction root |
| **Extended metadata** | PAX, xattr, ACL, alternate streams | Semantics khác theo platform |

Không phải định dạng nào cũng có đầy đủ trường này. Việc có metadata không đồng nghĩa ứng dụng phải áp nó lên filesystem. **Chỉ khôi phục những thuộc tính mà nghiệp vụ cần và đã cho phép**.

### 2.2. Đường dẫn trong archive là một ngôn ngữ có ngữ pháp

Một entry path gồm các **segments** phân cách bằng dấu / (thường gặp trong ZIP và TAR). Các segment đặc biệt có thể có:

- **.**: current directory;
- **..**: parent directory;
- Segment rỗng do nhiều dấu / liên tiếp;
- Dấu phân cách khác nhau giữa POSIX và Windows;
- Prefix tuyệt đối hoặc drive/UNC;
- Unicode/case variations gây collision;
- Platform-reserved names.

Các chuỗi này không cần chứa SQL hay JavaScript để gây injection: **filesystem path parser chính là nơi chuỗi dữ liệu trở thành chỉ dẫn điều hướng**.

## 3. Cơ chế Zip Slip: đường dẫn vượt root

Giả sử một archive do bên ngoài cung cấp có các entry:

~~~text
photos/avatar.png
notes/readme.txt
../../outside.txt
~~~

Entry thứ ba có **hai parent components**. Nếu extraction root là:

~~~text
/home/service/work/jobs/job-123/
~~~

việc resolve trực tiếp có thể đưa đến một đường dẫn nằm ngoài job directory. Tác động phụ thuộc root, quyền process và file hiện có:

- Ghi đè một file ứng dụng có quyền ghi;
- Thay file cấu hình hoặc static asset;
- Gây hỏng kết quả job khác;
- Phá isolation giữa tenants;
- Trong những điều kiện có quyền và downstream execution, dẫn đến nguy cơ nghiêm trọng hơn;
- Gây denial of service do ghi đè hoặc xóa file.

**Không phải mọi path traversal tự động dẫn tới RCE.** Kết quả phụ thuộc nơi ghi, quyền process, loại nội dung và các bước tiếp theo. Mục tiêu phòng thủ là không để entry name từ archive vượt khỏi extraction root dù chưa biết có file đích nào.

### 3.1. Luồng sai

~~~mermaid
flowchart TD
    A["Archive do client/partner cung cấp"] --> B["Đọc entry name từ ZIP/TAR"]
    B --> C["Ghép root + entry name"]
    C --> D["OS path resolution"]
    D --> E{"Đường dẫn nằm trong root thật?"}
    E -->|"Có"| F["File nằm trong job directory"]
    E -->|"Không"| G["Có thể ghi ngoài vùng cho phép"]
    X["Thiếu validation / symlink safety"] -.-> C
~~~

### 3.2. Kiểu kiểm tra sai bằng prefix

Không dùng:

~~~python
# SAI: commonprefix so sánh từng ký tự, không so path components.
import os

if os.path.commonprefix([root, target]) == root:
    write_file(target, data)
~~~

Ví dụ hai đường dẫn:

~~~text
/srv/import/job
/srv/import/job-evil/file.txt
~~~

có cùng tiền tố ký tự **/srv/import/job** nhưng không có quan hệ thư mục cha–con.

Với path ở dạng đã chuẩn hóa và cùng hệ điều hành, **os.path.commonpath** hoặc các API path component-aware phù hợp hơn **commonprefix**. Tuy nhiên, kiểm tra lexical containment vẫn **chưa đủ** nếu có symlink/race.

### 3.3. Kiểm tra normalize không tự bảo đảm an toàn

Một lập trình viên có thể normalize entry name:

~~~text
reports/../../outside.txt
    -> ../outside.txt
~~~

Nếu chỉ nối root sau normalize rồi tin vào kết quả mà không kiểm tra containment, vẫn có thể escape.

Một thiết kế chặt thường có **hai lớp**:

1. **Đánh giá chính sách entry name nguyên gốc:** từ chối absolute paths, parent segments, separators/encoding ngoài contract và tên không hợp lệ;
2. **Tính đường dẫn đích trong root** bằng API path-aware và thao tác filesystem an toàn, không theo symlink do bên ngoài kiểm soát.

Nếu nghiệp vụ không cần **.** hoặc **..**, tốt nhất từ chối chúng thay vì âm thầm viết lại.

### 3.4. Không sửa path nguy hiểm thành tên vô hại rồi tiếp tục

Ví dụ không nên đơn giản chuyển:

~~~text
../../config/app.yml
    -> app.yml
~~~

bằng cách lấy basename. Điều này có thể khiến nhiều entry khác nhau cùng ghi vào một file, che khuất dấu hiệu archive bị lỗi và làm nội dung không khớp manifest hoặc chữ ký.

**Reject có lý do rõ** thường tốt hơn tự động cắt bỏ prefix nguy hiểm. Nếu một format migration cần làm sạch tên, phải định nghĩa collision handling, provenance và không cho ghi đè không mong muốn.

## 4. Ranh giới tin cậy của một pipeline giải nén

~~~mermaid
flowchart TD
    A["Upload / email / partner / queue<br/>archive chưa tin cậy"] --> B["Auth, media check,<br/>max input bytes"]
    B --> C["Archive parser đọc manifest entries<br/>metadata, types, sizes"]
    C --> D["Path/name policy<br/>type + depth + collision"]
    D --> E["Resource budgets<br/>files, bytes, ratio, time"]
    E --> F["Private staging directory<br/>pinned root / safe handles"]
    F --> G["Tạo directories/files<br/>no-follow, no overwrite"]
    G --> H["Scan / validate nội dung<br/>không thực thi file"]
    H --> I["Publish kết quả có kiểm soát<br/>authorization và atomic workflow"]
    J["Reject + cleanup<br/>khi vi phạm policy"] -.-> D
    J -.-> E
    J -.-> G
~~~

**Root an toàn là một capability**, không chỉ là một chuỗi **/tmp/job**. Hệ thống phải biết ai có thể sửa root, liệu parent directories có bị thay thế bằng symlink không và cách open file có tuân theo root hay không.

### 4.1. Đường dữ liệu thường gặp

~~~text
HTTP upload body
  -> temporary archive file
  -> ZIP/TAR library
  -> entry name + entry metadata
  -> extractor callback
  -> OS filesystem APIs
  -> uploaded content processing
~~~

Ở mọi đoạn:

- Input archive chỉ là bytes chưa tin cậy;
- Archive library có thể **parse đúng định dạng** nhưng không áp business security policy;
- Filename/path từ entry phải qua kiểm tra;
- Việc mở file thật có tác động và phụ thuộc OS;
- Files sau khi giải nén vẫn có thể chứa HTML, XML, script, macro hoặc tài liệu gây lỗi downstream.

### 4.2. Trách nhiệm các lớp

| Lớp | Trách nhiệm |
| --- | --- |
| **Ingress/API** | Authentication, upload size, rate limit |
| **Archive reader** | Giải mã định dạng, trả metadata, đọc data stream |
| **Entry policy** | Tên, path segments, type, depth, count, collision |
| **Filesystem writer** | Tạo file trong root, không theo link/race, no-clobber |
| **Resource controller** | Total bytes, ratio, CPU, memory, disk, time |
| **Content validator** | Kiểm tra định dạng từng file và nội dung hợp lệ |
| **Publisher** | Quyết định file nào được dùng và người nào được xem |
| **Audit** | Reason code, job ID, số entry/bytes; không log full contents |
| **Cleanup** | Xóa staging đúng quyền, xử lý lỗi/retry/idempotency |

Chỉ dùng **ZipFile.extractall** hay API tương tự không thay thế toàn bộ pipeline này. Mức bảo vệ mặc định của library khác nhau theo định dạng, phiên bản và API, và có thể không đáp ứng link/collision/quota/publish policy của sản phẩm.

## 5. Quy tắc tên entry: POSIX, Windows và tính di động

Archive thường được tạo trên hệ điều hành khác hệ thống giải nén. Do đó, chỉ kiểm tra theo quy tắc của OS hiện tại có thể bỏ sót tên nguy hiểm khi chuyển file sang môi trường khác.

### 5.1. POSIX path

Trên POSIX:

- **/** là path separator;
- Một path bắt đầu bằng **/** là absolute;
- **..** đi lên parent directory theo lexical resolution;
- **.** chỉ current directory;
- **\\** thường chỉ là ký tự tên thông thường, không phải separator OS.

Nhưng nếu cùng archive được giải nén trên Windows hoặc một library tự chuyển **\\** thành separator, ý nghĩa có thể khác.

### 5.2. Windows path

Trên Windows, cần xem xét:

| Dạng | Vấn đề |
| --- | --- |
| **C:\folder\file** | Absolute path trên ổ đĩa |
| **C:/folder/file** | Windows path với slash |
| **C:relative.txt** | Drive-relative; phụ thuộc current directory trên drive |
| **\Windows\file** | Root-relative path trên drive hiện tại |
| **\\server\share\file** | UNC network path |
| **\\?\...** | Extended-length/device-like path prefix |
| **folder\..\outside** | Traversal qua backslash |
| **file.txt:stream** | Alternate Data Stream semantics trên NTFS |
| **CON, NUL, PRN, AUX** | Tên thiết bị đặc biệt hoặc reserved, tùy ngữ cảnh |
| **name.**, **name ** | Trailing dots/spaces có thể bị chuẩn hóa |
| **Folder/File** và **folder/file** | Collision trên filesystem case-insensitive |

Các quy tắc này phụ thuộc Windows API, filesystem và cấu hình. Nếu sản phẩm nhận archive đa nền tảng, có thể chọn **subset portable chặt** thay vì cố tái hiện mọi ngữ nghĩa platform.

### 5.3. Chính sách portable ZIP/TAR entry name

Một chính sách đơn giản cho ứng dụng chỉ nhập files và folders:

- Chỉ nhận dấu **/** làm separator trong entry name.
- Từ chối backslash **\\** hoàn toàn nếu không có lý do tương thích.
- Từ chối path rỗng, absolute hoặc có parent segment **..**.
- Từ chối segment **.** và segment rỗng, trừ dấu / kết thúc directory entry.
- Từ chối **NUL**, control chars và colon nếu không cần.
- Từ chối Windows drive/UNC/device syntax.
- Từ chối reserved basenames nếu cần hỗ trợ Windows.
- Giới hạn code points/UTF-8 bytes của path và mỗi segment.
- Giới hạn độ sâu thư mục.
- Áp một chính sách Unicode normalization và collision rõ ràng.
- Không cho entry type ngoài **regular file** và **directory**.
- Không cho overwrite đường dẫn đã có, đặc biệt khi tên chỉ khác chữ hoa/thường.

Không có một regex duy nhất được bảo đảm an toàn trên mọi filesystem. **Business contract nên quyết định subset tên được phép**, sau đó filesystem writer phải enforce containment bằng cơ chế riêng.

### 5.4. Percent encoding chỉ có nghĩa khi thực sự được decode

Chuỗi **%2e%2e%2f** trông giống URL-encoded parent segment nhưng trong ZIP entry name thông thường, nó chỉ là một chuỗi ký tự nếu pipeline không URL-decode.

Nếu ứng dụng tự gọi URL decode trước khi ghi file, representation cuối có thể chứa **../**. Do đó:

~~~text
Raw archive entry name
  -> character encoding decode (theo archive format)
  -> optional app transform (nếu có)
  -> name policy
  -> filesystem API
~~~

Không tự decode URL nhiều vòng chỉ để “sửa” tên file. Nếu business không cần percent decoding, **đừng thêm bước đó**.

### 5.5. Unicode, casefold và collision

Hai tên nhìn giống nhau có thể khác bytes vì Unicode normalization. Trên một số filesystem hoặc ứng dụng, các tên khác nhau có thể được xem là cùng một tên sau khi lưu, tra cứu hoặc hiển thị.

Ví dụ cần cân nhắc:

- Dấu tiếng Việt tạo bởi ký tự tổ hợp hoặc mã tiền hợp;
- **Readme.txt** và **README.TXT**;
- Tên kết thúc bằng dấu chấm/khoảng trắng trên Windows;
- Hai entry có tên giống hệt nhau trong cùng ZIP;
- Một entry là file **assets**, entry khác cần tạo thư mục **assets/**;
- Những path khác nhau trở nên trùng nhau sau normalization.

**Tránh overwrite mặc định.** Một importer có thể chọn từ chối các entry trùng hoặc xung đột theo policy, thay vì phụ thuộc thứ tự giải nén. Khi hỗ trợ đa nền tảng, collision policy có thể dùng normalized/casefolded logical keys để dự báo xung đột, đồng thời dùng safe filesystem creation để ngăn race.

## 6. Lexical containment không phải filesystem containment

### 6.1. Lexical containment

Giả sử root là:

~~~text
/var/app/staging/job-123
~~~

và relative entry là:

~~~text
docs/report.pdf
~~~

Một phép path normalization và kiểm tra component-aware có thể xác nhận destination nằm dưới root **trong mô hình string/path**.

Các API như:

- Python **os.path.commonpath** với paths đã chuẩn hóa;
- Java **Path.normalize / Path.startsWith**;
- Node.js **path.resolve / path.relative**;

đều giúp tránh lỗi so sánh prefix ký tự. Tuy nhiên, chúng thường không chứng minh filesystem đã thực sự đi đúng nơi khi có symlink hoặc thay đổi đồng thời.

### 6.2. Symlink thay đổi đường đi thực

Giả sử root chứa:

~~~text
staging/job-123/
└── assets -> /outside/dir
~~~

Một entry có tên:

~~~text
assets/cover.png
~~~

nhìn theo string là nằm trong root. Nhưng nếu filesystem resolver đi qua symlink **assets**, file mới có thể được tạo tại **/outside/dir/cover.png**.

**Không đủ để chỉ reject dấu ..**. Phải kiểm soát traversal qua filesystem links.

### 6.3. TOCTOU: check và use không nguyên tử

Một code path:

~~~text
Kiểm tra: destination nằm dưới root
     ↓
Một actor có quyền ghi thay directory bằng symlink
     ↓
Mở/ghi destination bằng path string
~~~

là rủi ro **time-of-check to time-of-use (TOCTOU)**.

Ngay cả khi dùng **Path.resolve** rồi kiểm tra path thực tại thời điểm T1, filesystem có thể bị thay đổi trước khi **open** tại T2. Thao tác ghi phải dùng cơ chế **no-follow, pinned directory handle, ownership isolation hoặc OS sandbox** phù hợp, không chỉ kiểm tra string trước.

### 6.4. Containment có hai điều kiện độc lập

1. **Tên entry được phép:** không phải absolute/traversal, đúng grammar, không collision.
2. **File thực sự được tạo trong vùng được phép:** không đi theo symlink/hardlink/reparse path, không race, không overwrite ngoài policy.

Một hệ thống an toàn cần cả hai.

## 7. Archive links: symbolic link và hard link

### 7.1. Symlink

TAR hỗ trợ entry loại symbolic link. Một số ZIP có thể mã hóa thông tin symlink qua Unix mode bits/metadata.

Một archive giả lập có:

~~~text
entry 1: cache (symlink tới một vùng ngoài root)
entry 2: cache/output.txt (regular file)
~~~

Nếu extractor tạo symlink ở entry 1 rồi theo link khi ghi entry 2, dữ liệu có thể thoát khỏi extraction root **mà entry name không hề chứa ..**.

Một policy đơn giản, dễ kiểm chứng cho import không cần link là:

**Từ chối mọi symlink entry và không theo symlink trong các parent directories khi tạo file.**

### 7.2. Hardlink

TAR cũng có thể mô tả hardlink. Hardlink là một directory entry trỏ đến cùng inode với file khác trên những filesystem hỗ trợ. Nếu extractor tạo hardlink đến file ngoài vùng hoặc ghi qua link, nguy cơ ghi đè ngoài ý muốn có thể xuất hiện.

Khi không cần hardlink:

- Từ chối hardlink entries;
- Không tự suy diễn link target thành path cho phép;
- Không copy/restore link metadata một cách mù quáng;
- Không nhận tùy chọn archive để ghi đè existing files.

### 7.3. Junction và reparse point

Trên Windows, **junction/reparse point** có thể chuyển hướng filesystem traversal theo cách khác symbolic link POSIX. Một ví dụ dùng **O_NOFOLLOW** trên Linux **không** được coi là phương pháp portable cho Windows.

Windows cần API/flags và chính sách filesystem phù hợp, thường thông qua thư viện trích xuất đã harden hoặc isolated worker với quyền hạn chế. Kiểm tra đường dẫn theo chuỗi không giải quyết mọi reparse-point race.

### 7.4. Special files và TAR metadata

TAR có thể chứa kiểu entry như:

- Character/block device;
- FIFO/pipe;
- Symbolic/hard link;
- Directory;
- Regular file;
- Metadata liên quan PAX/extended attributes.

Một generic extractor không nên tạo device nodes hoặc FIFO từ untrusted archive, đặc biệt khi process có quyền cao.

Nếu use case chỉ cần nội dung tài liệu, hãy định nghĩa:

~~~text
Allowed:
  regular file
  directory

Rejected:
  symlink
  hardlink
  device
  fifo
  unknown/special type
~~~

Đồng thời bỏ qua hoặc normalize permissions/owner/group/timestamp theo policy; không áp tùy tiện mode/owner từ archive.

## 8. Thiết kế một extractor theo nguyên tắc fail closed

### Bước 1: xác thực mục đích và nguồn

Xác định archive được dùng để làm gì:

- Upload tài liệu để preview;
- Import dữ liệu CSV/XML;
- Giải nén package assets;
- Cập nhật theme/template;
- Khôi phục backup được ủy quyền;
- Nhận bundle từ partner.

Đối với một ứng dụng chỉ lấy **data/records.csv**, có thể **đọc đúng entry đó trong memory/stream và validate data**, không cần tạo toàn bộ archive tree trên disk.

### Bước 2: chuẩn bị staging root riêng

Tạo một thư mục tạm:

- Nằm dưới vùng do service sở hữu;
- Không chia sẻ quyền ghi với các actor không tin cậy;
- Không trùng với target production hoặc source code;
- Có tên/ID server-generated;
- Có quota disk/memory/time;
- Không có symlink bất ngờ;
- Không dùng path do client chỉ định.

Nếu làm việc trong container, không cấp quyền truy cập volume/secret không cần thiết cho extractor.

### Bước 3: preflight metadata

Duyệt entry metadata để kiểm tra:

- Số entry;
- Entry name grammar/depth/length;
- Duplicate/collisions;
- Entry type;
- Declared uncompressed/compressed size;
- Tổng expected expanded bytes;
- Compression ratio;
- File/directory conflicts;
- Encrypted/unsupported features.

**Metadata có thể sai hoặc không đầy đủ.** Không chỉ tin entry header; khi stream data, tiếp tục đếm bytes thật và dừng khi vượt quota.

### Bước 4: từ chối path nguy hiểm và links

Từ chối:

- Absolute, drive-relative, UNC/device paths;
- Parent segments **..**;
- Backslashes nếu policy portable;
- Symlink/hardlink/special entry;
- Paths có tên rỗng hoặc cấu trúc không hợp lệ;
- Duplicate hoặc conflicting entries.

Không âm thầm strip prefix, không flatten directory theo basename nếu không có contract.

### Bước 5: dùng safe filesystem operations

Ưu tiên mô hình **directory handle**:

- Mở root directory được tin cậy;
- Tạo từng directory component bên dưới handle hiện tại;
- Khi mở directory tiếp theo, không theo symlink;
- Khi tạo file, dùng **exclusive creation** và **no-follow** khi OS hỗ trợ;
- Không dùng target path string làm authority độc lập;
- Không overwrite existing file;
- Đóng handles đầy đủ;
- Xử lý lỗi fail closed.

### Bước 6: áp quota trong lúc giải nén

Kiểm tra **actual decompressed bytes**, không chỉ declared sizes. Giới hạn file count, total bytes, individual file bytes, time và concurrency.

Nếu cần transaction-like behavior, giải nén vào staging, validate toàn bộ, rồi publish qua thao tác có kiểm soát. Tránh publish từng file ngay khi chưa biết toàn archive có hợp lệ không.

### Bước 7: validation và publish

Khi extraction xong:

- Kiểm tra nội dung theo file type/schema;
- Quét malware khi threat model yêu cầu;
- Không thực thi script/macro/import hook không tin cậy;
- Xác minh manifest/checksum/chữ ký khi use case cần;
- Map output tới logical identifiers, không dùng raw path;
- Chỉ publish resource được authorization cho phép.

### Bước 8: cleanup và audit

Khi lỗi:

- Dừng task;
- Đóng file descriptors;
- Không để partial file xuất hiện ở vùng production;
- Dọn staging do service sở hữu theo cơ chế an toàn;
- Ghi reason code, job ID, count/size, không log raw archive payload hoặc full filename tùy ý.

## 9. Ví dụ Python: kiểm tra entry name với policy portable

Ví dụ sau được viết để **từ chối**, không cố sửa, những tên không thuộc subset được phép.

~~~python
import re
import unicodedata

MAX_PATH_CHARS = 240
MAX_SEGMENT_CHARS = 100
MAX_DEPTH = 12

WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

def validate_archive_name(raw_name: str, is_dir: bool) -> tuple[str, ...]:
    if not isinstance(raw_name, str):
        raise ValueError("entry name must be text")

    if not raw_name or len(raw_name) > MAX_PATH_CHARS:
        raise ValueError("invalid entry path length")

    if unicodedata.normalize("NFC", raw_name) != raw_name:
        raise ValueError("non-canonical Unicode path")

    if "\\" in raw_name or ":" in raw_name:
        raise ValueError("unsupported path syntax")

    if raw_name.startswith("/") or raw_name.startswith("//"):
        raise ValueError("absolute archive path")

    if raw_name.endswith("/") != is_dir:
        raise ValueError("entry type and path suffix disagree")

    path_without_directory_slash = (
        raw_name[:-1] if is_dir else raw_name
    )
    parts = tuple(path_without_directory_slash.split("/"))

    if not parts or len(parts) > MAX_DEPTH:
        raise ValueError("invalid path depth")

    for part in parts:
        if part in ("", ".", ".."):
            raise ValueError("invalid path component")

        if len(part) > MAX_SEGMENT_CHARS:
            raise ValueError("path component too long")

        if part.endswith((" ", ".")):
            raise ValueError("unsafe trailing space or dot")

        if any(ord(ch) < 0x20 or 0x7F <= ord(ch) <= 0x9F
               for ch in part):
            raise ValueError("path contains control characters")

        # Windows reserved device names còn có thể nguy hiểm
        # khi thêm extension, ví dụ CON.txt.
        stem = part.split(".", 1)[0].upper()
        if stem in WINDOWS_RESERVED:
            raise ValueError("reserved filename")

    return parts
~~~

### 9.1. Điều mà hàm này làm được

- Không chấp nhận **../** hoặc **./** segments;
- Không cho drive/colon/backslash syntax;
- Từ chối absolute POSIX names;
- Từ chối control chars, unsafe Windows trailing dots/spaces và reserved device basenames;
- Áp path/segment/depth bounds;
- Dùng một chính sách Unicode NFC nhất quán;
- Trả các path segments để writer xử lý riêng.

### 9.2. Điều mà hàm này chưa bảo đảm

- Không tạo file và không chứng minh filesystem containment;
- Chưa kiểm tra duplicate/casefold collisions giữa các entries;
- Không giải quyết symlink, hardlink hoặc races;
- Không giới hạn decompressed bytes;
- Không kiểm tra file type/extension/content;
- Không hỗ trợ mọi tên hợp lệ trên mọi hệ điều hành;
- Chính sách chỉ là **một subset portable có chủ đích**;
- Không bảo đảm security nếu code downstream lại tự decode/rename path sau validation.

Với một ứng dụng chỉ hỗ trợ file tên ASCII từ regex chặt, có thể dùng một subset nhỏ hơn nữa. Ví dụ tên như **a-z, A-Z, 0-9, _, -, .**, nhưng vẫn phải chặn dấu chấm đơn/đôi, tên reserved và collision. **Regex allowlist không thay filesystem-safe creation.**

## 10. Chuỗi tấn công không có dấu .. và lý do policy phải rộng hơn

### 10.1. Symlink-first

~~~text
Archive:
  entry 1: docs -> (symlink ra ngoài root)
  entry 2: docs/report.txt
~~~

Nếu extractor theo symlink, entry 2 thoát root dù tên không có parent segment.

### 10.2. Absolute path

~~~text
Archive entry:
  /srv/app/config/settings.json
~~~

Một archive reader/writer có thể phân giải absolute path khác nhau; chính sách portable phải từ chối thay vì tin vào việc API tự cắt dấu /.

### 10.3. Drive-relative hoặc UNC path

~~~text
C:notes.txt
\\server\share\report.csv
folder\..\outside.txt
~~~

Đây là những tên có nghĩa đặc biệt trong ngữ cảnh Windows. Ngay cả khi POSIX coi backslash là ký tự bình thường, một hệ thống sau đó chuyển file qua Windows có thể diễn giải khác.

### 10.4. Duplicate-name overwrite

~~~text
data/config.json
data/config.json
~~~

Hai entries cùng tên có thể khiến behavior phụ thuộc thứ tự và mode overwrite. Một policy tốt nên reject duplicate, hoặc có quy tắc quyết định được duyệt với audit rõ ràng.

### 10.5. File/directory collision

~~~text
assets
assets/logo.png
~~~

Nếu **assets** là file rồi lại là parent folder, extractor có thể lỗi, overwrite hoặc xử lý không nhất quán. Preflight kiểm tra consistency toàn archive trước khi tạo file.

### 10.6. Unicode/case collision

~~~text
Reports/summary.csv
reports/summary.csv
~~~

Trên filesystem case-insensitive, chúng có thể trỏ tới một object. Chính sách cross-platform nên từ chối collision bằng normalized logical key, đồng thời tránh overwrite ở filesystem.

### 10.7. Đường dẫn sau biến đổi khác với path đã kiểm tra

Một ứng dụng có thể đổi tên, URL-decode, Unicode-normalize hoặc flatten directories **sau** khi đã kiểm tra entry name. Nếu path được sử dụng cuối cùng khác path đã validate, validation không còn hiệu lực.

**Thứ tự đúng:** xác định contract/representation cuối cùng, validate trên representation đó, rồi ghi bằng safe filesystem API mà không đưa qua một interpreter khác làm đổi ngữ nghĩa.

## 11. Ví dụ Python/POSIX: giải nén ZIP vào staging bằng directory handles

Đoạn minh họa dưới đây đi xa hơn việc kiểm tra path string. Nó dùng **directory file descriptors** và các cờ POSIX **O_DIRECTORY**, **O_NOFOLLOW** và **O_EXCL** để tránh đi theo symlink trong các component được tạo hoặc mở, đồng thời từ chối file overwrite.

**Phạm vi ví dụ:**

- Chỉ chạy trên một hệ POSIX hỗ trợ các cờ và các API **dir_fd** được dùng.
- Chỉ chấp nhận ZIP entries là **regular files** hoặc **directories**.
- Chỉ dùng cho **staging directory mới tạo trong private parent** mà untrusted actors không có quyền sửa.
- Không khôi phục owner/group/mode từ archive.
- Có quotas minh họa; production cần thiết kế limits theo workload.
- Không xử lý TAR, hardlink hoặc ZIP encryption.
- Chỉ là **mẫu defensive extractor** cần tích hợp vào kiểm thử và sandbox thực tế, không tự chứng minh tương thích mọi platform.

### 11.1. Bước preflight và resource budget

~~~python
import io
import os
import stat
import zipfile

MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_ENTRIES = 512
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024
MAX_RATIO = 100
READ_CHUNK = 64 * 1024

def inspect_zip_entries(archive: zipfile.ZipFile):
    infos = archive.infolist()

    if len(infos) > MAX_ENTRIES:
        raise ValueError("too many ZIP entries")

    validated = []
    logical_keys = set()
    regular_file_keys = set()
    total_declared = 0

    for info in infos:
        if info.flag_bits & 0x01:
            raise ValueError("encrypted entries unsupported")

        is_dir = info.is_dir()
        parts = validate_archive_name(info.filename, is_dir)

        # Kiểm tra loại đối tượng được mã hóa bởi metadata Unix.
        # ZIP không phải lúc nào cũng chứa Unix file-type bits.
        if info.create_system == 3:
            mode = (info.external_attr >> 16) & 0xFFFF
            file_type = stat.S_IFMT(mode)
            allowed_type = stat.S_IFDIR if is_dir else stat.S_IFREG

            if file_type not in (0, allowed_type):
                raise ValueError("ZIP link or special entry forbidden")

        # So sánh casefold giúp tránh một số collisions trên hệ
        # thống case-insensitive. Không thay O_EXCL/no-follow.
        key = "/".join(part.casefold() for part in parts)
        if key in logical_keys:
            raise ValueError("duplicate ZIP entry path")
        logical_keys.add(key)

        if not is_dir:
            regular_file_keys.add(key)

            if info.file_size > MAX_FILE_BYTES:
                raise ValueError("single file exceeds budget")

            total_declared += info.file_size
            if total_declared > MAX_TOTAL_BYTES:
                raise ValueError("archive exceeds output budget")

            compressed = max(info.compress_size, 1)
            if info.file_size > MAX_RATIO * compressed:
                raise ValueError("compression ratio exceeds budget")

        validated.append((info, parts, is_dir))

    # Một regular file không thể là thư mục cha của entry khác.
    for _, parts, _ in validated:
        for length in range(1, len(parts)):
            parent_key = "/".join(
                part.casefold() for part in parts[:length]
            )
            if parent_key in regular_file_keys:
                raise ValueError("file/directory path conflict")

    return validated
~~~

### 11.2. Vì sao phải kiểm tra cả metadata và bytes thực tế?

- **info.file_size** và **info.compress_size** có thể giúp từ chối sớm, nhưng không nên là nguồn giới hạn duy nhất.
- **total_declared** chặn tổng output được khai báo.
- **compression ratio** chặn những archive quá nén so với chính sách; có file hợp lệ compress rất tốt nên ngưỡng phải theo workload.
- **logical_keys** chặn duplicate/casefold collision ở mức chính sách.
- **regular_file_keys** chặn file/directory conflict.
- **Unix mode bits** giúp phát hiện ZIP symlink/special entry được mã hóa theo quy ước đó.
- Vì một ZIP có thể có metadata thiếu hoặc không nhất quán, hàm ghi file ở bước sau vẫn phải kiểm tra **actual bytes** và type qua các thao tác an toàn.

**Lưu ý về metadata:** Với ZIP từ platform khác, external file-type bits có thể không hiện diện. Đoạn code không cố tự dựng symlink từ entry; nó chỉ tạo file thường/thư mục bằng các syscall tương ứng, nên một loại metadata không nhận diện được không tự trở thành một link. Nếu định dạng/archive producer dùng extension đặc thù tạo special files, cần policy/reader riêng trước khi triển khai.

### 11.3. Helper mở từng component không theo symlink

~~~python
def require_posix_open_features():
    for flag_name in ("O_DIRECTORY", "O_NOFOLLOW", "O_EXCL"):
        if not hasattr(os, flag_name):
            raise RuntimeError("required POSIX feature unavailable")

    # dir_fd hỗ trợ khác nhau giữa platform/runtime.
    if os.mkdir not in os.supports_dir_fd:
        raise RuntimeError("mkdir(dir_fd=...) unavailable")
    if os.open not in os.supports_dir_fd:
        raise RuntimeError("open(dir_fd=...) unavailable")

def open_directory_below(parent_fd: int, component: str) -> int:
    try:
        os.mkdir(component, mode=0o700, dir_fd=parent_fd)
    except FileExistsError:
        # Chỉ chấp nhận nếu opening as directory bên dưới thành công.
        # Nếu object là symlink/file, O_DIRECTORY+O_NOFOLLOW thất bại.
        pass

    return os.open(
        component,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
        dir_fd=parent_fd
    )

def open_or_make_directory_path(root_fd: int, parts):
    current = os.dup(root_fd)

    try:
        for component in parts:
            child = open_directory_below(current, component)
            os.close(current)
            current = child
        return current
    except BaseException:
        os.close(current)
        raise
~~~

**Ý nghĩa:**

- **dir_fd** làm các thao tác gắn với directory đã mở, thay vì liên tục resolve full path string từ current working directory.
- **O_DIRECTORY** yêu cầu object được mở phải là directory.
- **O_NOFOLLOW** ngăn việc theo symlink ở final component của mỗi lần open; vì code đi từng component và kiểm tra mỗi lần, nó không dựa vào một lệnh open toàn bộ path có nhiều symlink ở giữa.
- Nếu cùng lúc có actor khác thay đổi directory, việc giữ open file descriptor giúp path operations diễn ra tương đối với directory object đã mở, không tương đối với một tên path mutable. **Private staging ownership** vẫn là điều kiện quan trọng để ngăn các dạng race/cross-user interference khác.
- **FileExistsError** ở đây không tự chứng minh thư mục hợp lệ: việc mở tiếp bằng no-follow mới xác nhận nó là một directory tại thời điểm thao tác.

### 11.4. Ghi từng file qua directory handle, không overwrite

~~~python
def safe_extract_zip_bytes(archive_bytes: bytes, staging_root: str):
    require_posix_open_features()

    if not isinstance(archive_bytes, bytes):
        raise TypeError("ZIP source must be bytes")
    if not archive_bytes or len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError("invalid archive size")

    with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as archive:
        entries = inspect_zip_entries(archive)

        # staging_root phải là private empty directory do caller
        # tạo mới trong trusted parent. Không nhận root từ client.
        root_fd = os.open(
            staging_root,
            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )

        total_written = 0

        try:
            for info, parts, is_dir in entries:
                if is_dir:
                    dir_fd = open_or_make_directory_path(
                        root_fd, parts
                    )
                    os.close(dir_fd)
                    continue

                parent_fd = open_or_make_directory_path(
                    root_fd, parts[:-1]
                )

                try:
                    file_fd = os.open(
                        parts[-1],
                        os.O_WRONLY | os.O_CREAT |
                        os.O_EXCL | os.O_NOFOLLOW,
                        0o600,
                        dir_fd=parent_fd
                    )

                    # os.fdopen sở hữu file_fd sau khi thành công.
                    with os.fdopen(file_fd, "wb") as output:
                        with archive.open(info, "r") as source:
                            file_written = 0

                            while True:
                                chunk = source.read(READ_CHUNK)
                                if not chunk:
                                    break

                                file_written += len(chunk)
                                total_written += len(chunk)

                                if file_written > MAX_FILE_BYTES:
                                    raise ValueError(
                                        "file budget exceeded"
                                    )
                                if total_written > MAX_TOTAL_BYTES:
                                    raise ValueError(
                                        "total budget exceeded"
                                    )
                                if file_written > info.file_size:
                                    raise ValueError(
                                        "declared size mismatch"
                                    )

                                output.write(chunk)

                            if file_written != info.file_size:
                                raise ValueError(
                                    "declared size mismatch"
                                )
                finally:
                    os.close(parent_fd)
        finally:
            os.close(root_fd)
~~~

**Không dùng đoạn code này như một tiện ích production độc lập.** Nó chỉ minh họa những nguyên tắc then chốt cho ZIP và POSIX: validate trước, chỉ tạo regular files/directories, mỗi parent directory được mở qua file descriptor, không theo symlink và không clobber existing file.

### 11.5. Caller phải tạo staging riêng và publish sau validation

~~~python
import tempfile

def process_uploaded_zip(blob: bytes, trusted_stage_parent: str):
    # trusted_stage_parent là directory do service sở hữu,
    # không có untrusted writer và đã được chuẩn bị trước.
    with tempfile.TemporaryDirectory(
        prefix="extract-",
        dir=trusted_stage_parent
    ) as staging:
        safe_extract_zip_bytes(blob, staging)

        # TODO: validate toàn bộ nội dung theo business contract:
        # MIME/schema/manifest, checksum, malware policy, quotas.
        # TODO: publish theo quyền và atomic workflow riêng.
        #
        # Khi rời block, TemporaryDirectory cleanup staging.
        # Trong production, rollback/cleanup và publish cần
        # được kiểm thử khi process crash hoặc task bị terminate.
~~~

Một thư mục staging riêng là **điều kiện thiết kế**, không phải chi tiết thay thế được bằng một thư mục shared có người khác ghi. Nếu thư mục root hoặc parent bị actor không tin cậy đổi thành symlink trước khi mở, một API path string có thể không đủ. Root nên được tạo dưới trusted parent, có owner/permissions rõ, được mở qua handle và giữ handle trong suốt thao tác.

### 11.6. Những giới hạn của ví dụ

- **Cross-platform:** Không chạy nguyên trạng trên Windows; cần API safe extraction phù hợp với reparse points và share permissions.
- **Archive size:** Source đang là byte array, phù hợp ví dụ nhỏ; với upload lớn cần bounded stream và storage policy.
- **CPU/time:** Chưa có deadline, process isolation, cancellation supervisor hoặc rate/concurrency limit.
- **Atomic publish:** Chưa có transaction hoặc cơ chế rename/promote có kiểm chứng; staging chỉ là bước đầu.
- **Filesystem quota:** Chưa áp per-process disk quota, inode quota hoặc cgroup/volume quota.
- **Metadata:** Không khôi phục permissions, owner, group, ACL, xattrs hoặc timestamps.
- **Encrypted ZIP:** Bị từ chối ở preflight; không cố parse mật khẩu tùy ý.
- **Extra fields:** Chưa có business-specific validation của archive extensions.
- **Mixed OS:** Casefold/NFC chỉ hỗ trợ giảm collision; chưa bao quát mọi filesystem normalizations.
- **OS syscall details:** Cờ và semantics phụ thuộc kernel/filesystem; cần test trên runtime mục tiêu.
- **Exception hygiene:** Partial staging files phải được cleanup có kiểm soát, không publish khi lỗi.
- **Archive integrity:** ZIP CRC có thể phát hiện lỗi dữ liệu nhưng không phải cơ chế xác thực nguồn hoặc chữ ký bảo mật.

**Nếu ứng dụng không cần file tree**, tránh hoàn toàn bước ghi ra disk bằng cách đọc đúng các entry có allowlist từ archive vào một parser dữ liệu đã có giới hạn. Đây thường là bề mặt bảo mật nhỏ hơn.

## 12. Java: kiểm tra path theo component, nhưng không dừng ở lexical check

Java NIO có APIs **Path.resolve**, **normalize** và **startsWith**. Một đoạn minh họa cho phần kiểm tra lexical:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

public final class ArchivePathPolicy {
    public static Path lexicalDestination(
        Path trustedRoot, String entryName
    ) {
        if (entryName == null || entryName.isEmpty()) {
            throw new IllegalArgumentException("empty entry");
        }

        // Subset portable: cấm backslash, colon, absolute names
        // và mọi dot/dot-dot components.
        if (entryName.startsWith("/") ||
            entryName.indexOf('\\') >= 0 ||
            entryName.indexOf(':') >= 0) {
            throw new IllegalArgumentException("unsafe path syntax");
        }

        String withoutTrailingSlash = entryName.endsWith("/")
            ? entryName.substring(0, entryName.length() - 1)
            : entryName;

        for (String segment : withoutTrailingSlash.split("/", -1)) {
            if (segment.isEmpty() ||
                segment.equals(".") ||
                segment.equals("..")) {
                throw new IllegalArgumentException("unsafe segment");
            }
        }

        Path root = trustedRoot.toAbsolutePath().normalize();
        Path relative = Paths.get(withoutTrailingSlash);
        if (relative.isAbsolute()) {
            throw new IllegalArgumentException("absolute entry");
        }

        Path destination = root.resolve(relative).normalize();
        if (!destination.startsWith(root)) {
            throw new IllegalArgumentException("entry escapes root");
        }
        return destination;
    }
}
~~~

### 12.1. startsWith là component-aware, nhưng không ngăn symlink

**Path.startsWith(root)** trên Path đã normalize được thiết kế theo path components, tốt hơn string prefix. Nhưng nếu trong root đã có symlink, junction hoặc một actor có thể thay directory lúc ghi, destination lexical vẫn có thể trỏ ra ngoài khi filesystem resolve thật.

Do đó code trên chỉ được gọi là **lexical validator**, không phải safe extractor hoàn chỉnh.

Khi phải ghi files từ untrusted archive trên Java:

- Ưu tiên **private empty staging directory**;
- Từ chối symlink/hardlink entries và special metadata;
- Dùng cơ chế mở file không theo link, no-clobber;
- Trên platform/provider hỗ trợ, cân nhắc **SecureDirectoryStream** hoặc các API tương đương để thao tác tương đối với directory object;
- Kiểm tra hành vi provider và filesystem thực;
- Không copy toàn bộ archive permissions;
- Có quota, cleanup và atomic publish.

### 12.2. ZIP APIs

Java **ZipInputStream**, **ZipFile** hoặc thư viện nén bên ngoài có thể trả tên entry. Lập trình viên không nên lấy tên đó rồi gọi **new File(root, entryName)** hoặc **Files.copy** mà bỏ qua chính sách.

Một số extractor và thư viện hiện đại có thể bổ sung kiểm soát traversal, nhưng mức bảo vệ thay đổi theo API/version và không nhất thiết bao gồm links, duplicates, quotas hoặc cross-platform semantics. **Kiểm tra behavior của đúng library đang dùng** thay vì mặc định nó “safe vì là API chuẩn”.

## 13. Node.js và TypeScript: kiểm tra path không thay safe writer

Một ZIP library trong Node.js thường trả tên entry rồi cho ứng dụng quyền quyết định file destination. Nếu business contract chỉ cần một subset tên POSIX-style, có thể validate dạng:

~~~javascript
import path from "node:path";

const MAX_ENTRY_CHARS = 240;
const MAX_DEPTH = 12;

function validateEntryName(name, isDirectory) {
  if (typeof name !== "string" ||
      !name || name.length > MAX_ENTRY_CHARS) {
    throw new Error("invalid entry name");
  }

  if (name.startsWith("/") ||
      name.includes("\\") ||
      name.includes(":") ||
      name.includes("\0")) {
    throw new Error("unsupported path syntax");
  }

  if (name.endsWith("/") !== isDirectory) {
    throw new Error("directory suffix mismatch");
  }

  const normalizedName = isDirectory
    ? name.slice(0, -1)
    : name;

  const components = normalizedName.split("/");
  if (components.length > MAX_DEPTH) {
    throw new Error("entry depth exceeded");
  }

  for (const component of components) {
    if (!component || component === "." ||
        component === "..") {
      throw new Error("dot/empty segment forbidden");
    }
  }

  return components;
}

function lexicalDestination(root, components) {
  const base = path.resolve(root);
  const target = path.resolve(base, ...components);
  const rel = path.relative(base, target);

  if (rel === ".." ||
      rel.startsWith(".." + path.sep) ||
      path.isAbsolute(rel)) {
    throw new Error("entry escapes extraction root");
  }

  return target;
}
~~~

**Đây cũng là kiểm tra lexical**, không phải chứng minh filesystem-safe extraction. Đặc biệt:

- Node.js **path.resolve** không tự bảo đảm không theo symlink khi sau đó dùng fs.writeFile.
- Cần safe file creation strategy và private staging.
- Không tự động đổi backslash sang slash rồi tiếp tục nếu policy chưa định nghĩa.
- JS string length đo UTF-16 code units, không tương đương byte length.
- Cần kiểm soát collisions, links, file-type metadata và resource limits.
- Thư viện có thể tự ghi file thay vì cho ứng dụng thực hiện write; khi đó phải hiểu và test chính sách của library.

### 13.1. Vì sao không dùng path.basename để “làm sạch”?

~~~javascript
// KHÔNG NÊN: ngầm flatten mọi archive entry thành basename.
const sanitized = path.basename(untrustedEntryName);
~~~

Một archive chứa **a/config.json** và **b/config.json** sẽ trùng basename. Nếu ghi đè cho phép, kết quả phụ thuộc thứ tự entry. Tên tuyệt đối/traversal có thể bị che giấu thay vì từ chối. Nếu chức năng thật sự là import một file duy nhất, nên **chọn đúng entry theo hợp đồng**, không trích xuất mọi basename bất kỳ.

## 14. TAR extraction: links, metadata và filters

TAR có bề mặt rộng hơn ZIP thông thường vì mô tả explicit file types, link targets, ownership, mode, timestamp và extended headers.

Một TAR có thể chứa:

- Regular file;
- Directory;
- Symbolic link;
- Hard link;
- FIFO hoặc device node;
- PAX/extended metadata;
- Tên dài/extended path representations.

Nếu chỉ cần một vài document files, không nên dùng extractor với chế độ khôi phục đầy đủ metadata archive do bên ngoài cung cấp.

### 14.1. Python tarfile và extraction filters

Một số phiên bản Python **tarfile** có cơ chế **extraction filters**, ví dụ bộ lọc **data** để hạn chế các thành phần archive nguy hiểm khi extract. Semantics, mức hỗ trợ và default có thể thay đổi theo phiên bản và cách gọi.

Ví dụ hướng cấu hình cho môi trường đã xác minh API hỗ trợ:

~~~python
import tarfile

def extract_tar_with_supported_filter(tar_path, destination):
    # Cần kiểm tra đúng Python runtime/library trước khi dùng.
    with tarfile.open(tar_path, "r:*") as archive:
        archive.extractall(
            path=destination,
            filter="data"
        )
~~~

**Cảnh báo:** Đoạn code này chỉ minh họa **một lớp path/link filter**, **không phải một safe extractor hoàn chỉnh**. Không nên áp nguyên trạng cho untrusted archives nếu chưa có input limit, entry count, expanded bytes, type policy, symlink/hardlink policy, staging isolation, resource limits và runtime validation.

Nếu use case **không cần links**, nên từ chối links rõ ràng thay vì chỉ hy vọng filter xử lý đúng từng dạng. Nếu runtime không hỗ trợ extraction filter hoặc không bảo đảm policy yêu cầu, **fail closed** hoặc dùng một thư viện/worker có cơ chế kiểm chứng được.

### 14.2. Link target cũng là dữ liệu chưa tin cậy

Kiểm tra **entry name** nhưng bỏ qua **linkname/target** là thiếu. Một TAR symlink/hardlink target có thể là relative traversal hoặc absolute path.

Chính sách dễ chứng minh cho import dữ liệu:

~~~text
Entry type:
  regular: allowed, subject to quotas and path validation
  directory: allowed, subject to path validation
  symlink: rejected
  hardlink: rejected
  device/fifo/unknown: rejected
~~~

Nếu restore backup đáng tin cần link semantics, phải thiết kế riêng cách resolve link targets dưới root, kiểm soát quyền và race, và có test thực trên filesystem mục tiêu.

### 14.3. Metadata không phải mệnh lệnh khôi phục quyền

Không áp tùy tiện:

- UID/GID do archive khai báo;
- setuid/setgid/sticky bits;
- executable bits;
- file ACL/xattrs;
- file timestamps dùng làm auth/retention decision;
- ownership hay path prefixes.

Có thể chọn mode an toàn như file **0600** và directory **0700** khi staging, rồi đặt quyền đầu ra theo chính sách sau khi nội dung được duyệt.

## 15. Archive bomb và các hạn mức tài nguyên

Một archive dù không có path traversal vẫn có thể tạo lượng output rất lớn.

### 15.1. Các giới hạn cần phối hợp

| Hạn mức | Bảo vệ |
| --- | --- |
| **Input archive bytes** | Request/file đầu vào quá lớn |
| **Entry count** | Rất nhiều files/directories |
| **Max path length** | Tên file quá dài |
| **Max path depth** | Cây thư mục quá sâu |
| **Max single file bytes** | Một entry quá lớn |
| **Total declared expanded bytes** | Metadata đã công bố tổng quá lớn |
| **Total actual expanded bytes** | Dữ liệu stream thực vượt quota |
| **Compression ratio** | Entry nén quá mạnh theo policy |
| **Max nested archives** | Archive chứa archive đệ quy |
| **Disk/inode quota** | Hết dung lượng hoặc quá nhiều files |
| **CPU/memory/time** | Giải nén/phân tích quá lâu |
| **Concurrency/queue limit** | Nhiều uploads cùng gây tải |
| **Output/publish limit** | Quá nhiều artifacts được tạo |
| **Content parser budgets** | XML/PDF/image/file format downstream có bomb riêng |

### 15.2. Không chỉ tin header size

Một ZIP entry có thể khai báo kích thước nhưng actual stream handling và format errors cần được xác minh bởi archive library và ứng dụng. **Phải đếm bytes thực khi ghi**, dừng ngay khi chạm quota.

Một kiểm tra:

~~~text
sum(entry.uncompressed_size) <= allowed_total
~~~

hữu ích để từ chối sớm, nhưng không thay:

~~~text
total_actual_bytes_written <= allowed_total
~~~

Khi stream vượt ngưỡng, không tiếp tục đọc đến hết chỉ để có error message đẹp. Dừng job và cleanup staging.

### 15.3. Compression ratio không phải thước đo duy nhất

Một file văn bản hợp lệ có thể có tỷ lệ nén rất cao. Ngưỡng ratio là **policy trade-off**, không phải chỉ dấu chắc chắn có tấn công.

Để tránh false positives, sản phẩm cần:

- Định nghĩa loại file và size dự kiến;
- Đặt ratio threshold phù hợp;
- Có absolute expanded-size limit;
- Có CPU/memory/time budget;
- Có safe rejection response;
- Không tự nới limits cho một client mà chưa đánh giá quyền.

### 15.4. Nested archives và multi-stage import

Một file chứa ZIP khác, hoặc một DOCX/EPUB chứa nhiều XML parts, có thể tạo nhiều tầng công việc.

~~~text
Uploaded archive
  -> extract entries
  -> detect nested archive
  -> extract again
  -> parse XML/image/PDF
  -> render/convert
~~~

**Mỗi tầng cần quota** và toàn pipeline cần tổng ngân sách. Nếu nghiệp vụ không cần nested archives, không tự động giải nén đệ quy.

### 15.5. Cleanup staging cũng phải an toàn

Việc xóa các file do archive tạo cần đảm bảo không đi theo symlink, không dùng raw entry name như đường dẫn tùy ý và không đụng file thuộc job khác. Nếu một task bị crash giữa chừng, service cần cleanup worker có quyền giới hạn và cơ chế nhận dạng staging directory do server sinh.

Không thực hiện cleanup kiểu **rm -rf** trên một path do client cung cấp.

## 16. Những kịch bản thực tế và các quyết định kiến trúc

### 16.1. Import một CSV từ ZIP

Một dịch vụ nhận ZIP chỉ nhằm lấy file **data/records.csv**. Cách đơn giản nhất có thể là:

1. Giới hạn ZIP input bytes;
2. Đọc danh sách entries, yêu cầu chỉ các tên/loại được phép;
3. Tìm đúng **data/records.csv**;
4. Đọc entry bằng bounded stream, không giải nén toàn bộ archive ra disk;
5. Parse CSV bằng parser an toàn, giới hạn row/column/bytes;
6. Validate schema và authorization;
7. Không dùng archive filename làm đường dẫn DB/file output.

**Tránh tạo file system tree nếu không cần**. Việc giảm số thao tác filesystem là một cách giảm attack surface.

### 16.2. Upload theme gồm HTML/CSS/assets

Một ZIP theme có thể chứa:

~~~text
theme.json
styles.css
assets/logo.png
templates/index.html
~~~

Ngay cả khi entry paths không traversal, **templates/index.html**, CSS và SVG có thể chứa những cú pháp khác gây XSS hoặc tải tài nguyên ngoài.

Cần tách:

- Path confinement của extraction;
- File extension/MIME thực;
- HTML/template sanitization hoặc sandbox;
- CSS/URL policy;
- Asset size và malware scanning;
- Quyền publish theme;
- Content Security Policy khi được render.

**Không coi một archive không có Zip Slip là một theme được phép thực thi.**

### 16.3. Deploy từ package ZIP

Nếu một pipeline tự giải nén ZIP vào thư mục chạy ứng dụng, rủi ro cao hơn import dữ liệu vì file trong thư mục đó có thể được load hoặc thực thi.

Nguyên tắc:

- Không nhận untrusted arbitrary packages để deploy;
- Kiểm tra signature/provenance và manifest;
- Không extract trực tiếp vào live code tree;
- Dùng isolated build/stage và quyền tối thiểu;
- Có release integrity checks và atomic promotion;
- Ngăn symlink, overwrite và file mode ngoài policy.

Archive entry policy chỉ là một phần của software supply-chain security.

### 16.4. Tài liệu văn phòng và PDF preview

Một importer có thể giải nén container OOXML rồi parse XML, ảnh, media và relationships.

Bảo vệ theo tầng:

~~~text
Upload size quota
  -> Archive entry path/type/quota policy
  -> XML parser cấm DTD/entity không cần
  -> Image/PDF/media parser budgets
  -> Rendering sandbox
  -> Authorized output
~~~

**Zip Slip, XXE, XML bomb, image decoder bug và macro execution là các rủi ro khác nhau.** Không giải quyết một nguy cơ rồi mặc định mọi thứ an toàn.

### 16.5. Backup restore có links và permissions

Một backup có thể cần giữ symlink/hardlink/permissions. Nhưng đó là **use case đặc biệt**, không phải lý do mở những tính năng này cho mọi uploader.

Nên:

- Chỉ cho principal có quyền restore;
- Phân vùng restore riêng;
- Ký/xác minh backup manifest nếu cần;
- Quy định allowed link targets theo root;
- Kiểm tra permissions và owner dưới policy, không tin raw metadata;
- Có dry-run/preflight;
- Snapshot/rollback và audit;
- Review platform-specific link semantics.

Đừng dùng generic “extract untrusted archive” để restore production tree.

### 16.6. Multi-tenant extraction

Tenant A không được làm thay đổi staging, cache hoặc output của tenant B.

- Server-generated job IDs, không dùng tên archive làm tên folder;
- Tenant isolation trong storage paths;
- Mỗi job có private staging directory;
- Không dùng shared writable temp path mà tenants có thể đặt symlink;
- Không cho arbitrary destination từ request;
- Kiểm tra quyền khi xem/publish extracted artifacts;
- Giới hạn quota per-tenant;
- Cache keys phải mang scope tenant và validation version.

**Path confinement và authorization là hai kiểm soát độc lập**. Một file nằm trong extraction root vẫn có thể chứa dữ liệu của tenant khác nếu business mapping sai.

## 17. Thiết kế kiểm thử có kiểm soát

### 17.1. Test oracle ở ba tầng

**Tầng 1 — entry name policy:**

~~~text
Input: entry name từ fixture
Expected: accept/reject theo grammar,
          không tự sửa ../ thành một tên khác
~~~

**Tầng 2 — filesystem behavior:**

~~~text
Input: ZIP nhỏ với entries hợp lệ và bất hợp lệ
Expected:
  chỉ files được phép xuất hiện dưới private staging root
  không có file mới ở outside sentinel directory
  không overwrite existing files
  không follow symlink
~~~

**Tầng 3 — application workflow:**

~~~text
Input: archive upload fixture
Expected:
  HTTP/job outcome phù hợp
  reject -> không publish partial artifacts
  accept -> validate content, authorization đúng
  quota/retry/cleanup hoạt động
~~~

Không cần một archive phá hệ thống để chứng minh policy. Một ZIP có **vài entry nhỏ** đã đủ test traversal, collisions, type và link rejection.

### 17.2. Test traversal cơ bản

Một fixture dùng entry names:

~~~text
docs/readme.txt
../outside.txt
sub/../../outside.txt
/absolute.txt
folder\..\outside.txt
~~~

Kỳ vọng policy portable:

- **docs/readme.txt**: accept nếu type, quotas và format phù hợp;
- Những tên còn lại: reject;
- Không có file tại sentinel path bên ngoài root;
- Không có partial publish.

Tại fixture, dùng tên **outside.txt** và một thư mục test riêng, không nhắm tới file thật trong hệ thống.

### 17.3. Test symlink-first

Tạo một archive TAR/ZIP fixture nhỏ có symlink entry và một regular file được khai báo dưới symlink ấy.

Kỳ vọng với policy **no links**:

- Symlink entry bị từ chối;
- Regular file phía sau không được ghi qua symlink;
- Không có file ở sentinel directory ngoài extraction root;
- Staging được cleanup hoặc đánh dấu rejected;
- Không phải đợi tới lúc symlink được sử dụng mới phát hiện.

Nếu library không expose link type rõ, cần test metadata của ZIP/TAR trên đúng phiên bản thư viện.

### 17.4. Test existing symlink trong staging

Khi threat model có actor đồng quyền ghi hoặc bug để lại staging cũ, một symlink có thể tồn tại trước khi extractor chạy.

Kỳ vọng:

- Writer dùng no-follow/handle-based operations;
- Không mở đường dẫn symlink như parent directory;
- Không overwrite file ngoài root;
- Nếu staging không được tạo mới, policy từ chối hoặc recreate an toàn.

Đừng test bằng cách thay đổi production directory. Dùng private temp directory, một outside sentinel và xác minh file sentinel không bị thay đổi.

### 17.5. Test collisions và cross-platform names

Ví dụ:

~~~text
a/./file.txt
a/../file.txt
A/report.csv
a/report.csv
data/
data
data/file.csv
CON.txt
name.
name 
folder//file.txt
~~~

Tùy business contract, có thể reject cả những tên mà POSIX vẫn cho phép. Điều quan trọng là policy **deterministic** và được kiểm thử trên filesystem mục tiêu.

### 17.6. Test archive quota với ngưỡng thấp

Trong test environment, có thể đặt:

~~~text
MAX_ENTRIES = 3
MAX_TOTAL_BYTES = 1 KiB
MAX_FILE_BYTES = 512 bytes
MAX_DEPTH = 2
~~~

Rồi tạo fixture chỉ vượt ngưỡng một ít. Không cố tăng payload tới khi hết disk hoặc OOM.

Test gồm:

- Entry count vượt quota;
- Tổng declared sizes vượt;
- Actual stream bytes vượt;
- Compression ratio vượt ngưỡng test;
- File count trong nested archive;
- Zero-byte file và directory;
- Quá nhiều path segments;
- Archive malformed/corrupted;
- Timeout/cancellation giả lập.

### 17.7. Test rollback và publish

Một ZIP có **entry hợp lệ trước, entry bất hợp lệ sau** giúp kiểm tra extractor không publish quá sớm.

Kỳ vọng:

- Job bị reject;
- Những file hợp lệ đã tạm ghi không xuất hiện trong production output;
- Staging được dọn hoặc giữ trong quarantine theo policy;
- Retry không ghi đè artifact cũ;
- Audit phản ánh trạng thái thực.

### 17.8. Test định danh nội dung và parser downstream

Một ZIP có **data/records.csv** hợp lệ theo path nhưng dữ liệu CSV lỗi phải bị từ chối theo schema CSV. Một file XML có thể chứa DTD nguy hiểm dù path hợp lệ.

Điều này chứng minh **path validation không thay content validation**.

## 18. Ma trận kiểm thử Archive entry path

| ID | Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| AP-01 | Baseline | ZIP một file hợp lệ | Tạo đúng file dưới root |
| AP-02 | Baseline | Nested directory hợp lệ | Tạo đúng cấu trúc |
| AP-03 | Traversal | Entry bắt đầu ../ | Reject |
| AP-04 | Traversal | Entry a/../../outside | Reject |
| AP-05 | Traversal | Segment .. giữa path | Reject theo strict policy |
| AP-06 | Traversal | Segment . giữa path | Reject |
| AP-07 | Absolute | POSIX absolute path | Reject |
| AP-08 | Windows | Drive absolute path | Reject |
| AP-09 | Windows | Drive-relative path | Reject |
| AP-10 | Windows | UNC path | Reject |
| AP-11 | Windows | Extended/device prefix | Reject |
| AP-12 | Separator | Backslash traversal | Reject theo portable policy |
| AP-13 | Separator | Double slash trong path | Reject |
| AP-14 | Separator | Empty path segment | Reject |
| AP-15 | Encoding | Percent-encoded dots không decode | Xử lý literal đúng contract |
| AP-16 | Encoding | Có bước decode thực tạo ../ | Reject sau canonicalization |
| AP-17 | Unicode | Non-NFC name | Reject theo policy |
| AP-18 | Unicode | Equivalent normalized names | Không collision ngoài dự kiến |
| AP-19 | Case | Readme và README | Reject collision theo portable policy |
| AP-20 | Windows | CON.txt, NUL, PRN | Reject |
| AP-21 | Windows | Trailing dot/space | Reject |
| AP-22 | Windows | Colon/alternate stream syntax | Reject |
| AP-23 | Control | NUL, CR, LF, ESC trong entry name | Reject |
| AP-24 | Limits | Path quá dài | Reject |
| AP-25 | Limits | Segment quá dài | Reject |
| AP-26 | Limits | Path depth vượt quota | Reject |
| AP-27 | Duplicate | Hai entries cùng tên | Reject |
| AP-28 | Collision | File và directory cùng path | Reject |
| AP-29 | Collision | File được dùng làm parent folder | Reject |
| AP-30 | Symlink | ZIP Unix symlink entry | Reject khi no-links policy |
| AP-31 | Symlink | TAR symlink entry | Reject |
| AP-32 | Hardlink | TAR hardlink entry | Reject |
| AP-33 | Special | TAR FIFO/device entry | Reject |
| AP-34 | Special | Unknown entry type | Reject |
| AP-35 | Link order | Symlink trước, file dưới link sau | Không ghi ngoài root |
| AP-36 | Existing link | Parent folder là symlink | No-follow hoặc reject |
| AP-37 | TOCTOU | Directory bị thay lúc check/use | Không escape root |
| AP-38 | Overwrite | Existing file cùng tên | No-clobber policy |
| AP-39 | Permissions | Archive đòi executable/setuid | Không restore quyền nguy hiểm |
| AP-40 | Ownership | Archive metadata UID/GID | Không thay owner ngoài policy |
| AP-41 | Metadata | Timestamp/xattr/ACL bất thường | Không áp mù quáng |
| AP-42 | Size | Input archive vượt quota | Reject trước parse |
| AP-43 | Entry count | Nhiều entry hơn quota | Reject |
| AP-44 | File size | Một file vượt quota | Reject |
| AP-45 | Total size | Tổng declared bytes vượt | Reject |
| AP-46 | Actual size | Output stream vượt quota | Dừng và cleanup |
| AP-47 | Ratio | Compression ratio vượt policy | Reject |
| AP-48 | Integrity | ZIP CRC/data corrupt | Reject, không publish |
| AP-49 | Encryption | Encrypted ZIP không được hỗ trợ | Reject |
| AP-50 | Nested | Archive chứa archive lồng | Không tự recurse ngoài policy |
| AP-51 | Disk | Disk/inode quota chạm ngưỡng | Fail closed và cleanup |
| AP-52 | Time | Parser/extractor timeout | Worker được dọn đúng |
| AP-53 | Concurrency | Nhiều uploads cùng lúc | Bounded queue/worker |
| AP-54 | Rollback | Một entry lỗi sau entry hợp lệ | Không partial publish |
| AP-55 | Retry | Cùng archive được retry | Idempotency không overwrite |
| AP-56 | Tenant | Tenant A thử đụng output B | Không cross-tenant write/read |
| AP-57 | Stage | Staging root có untrusted writer | Không giải nén trong vùng đó |
| AP-58 | Stage | Staging được tạo riêng | Ownership/permissions đúng |
| AP-59 | Java | Lexical check + safe writer | Không symlink escape |
| AP-60 | Python | dir_fd/O_NOFOLLOW/O_EXCL | Không follow/clobber |
| AP-61 | Windows | Reparse point/junction | Platform-specific policy đúng |
| AP-62 | TAR filter | Runtime không hỗ trợ filter cần | Fail closed |
| AP-63 | TAR link | Link target trỏ ra ngoài | Reject |
| AP-64 | Content | CSV trong ZIP sai schema | Content validation reject |
| AP-65 | Content | XML trong ZIP có DTD forbidden | XML parser reject |
| AP-66 | Content | HTML/SVG active content | Không tự publish thực thi |
| AP-67 | Manifest | Archive path không nằm trong manifest | Reject nếu contract yêu cầu |
| AP-68 | Signature | Package signature không hợp lệ | Reject nếu trust model yêu cầu |
| AP-69 | Observability | Rejected entry có tên control chars | Audit reason code, không log raw |
| AP-70 | Upgrade | Archive library/OS thay phiên bản | Regression PASS |
| AP-71 | Cross-platform | ZIP từ Windows giải nén POSIX | Policy portable áp đúng |
| AP-72 | Quota | Nhiều zero-byte entries | File count/inode limit |
| AP-73 | Path | Full root path prefix trùng tên root-other | Component-aware containment |
| AP-74 | Cleanup | Job crash giữa extract | Staging được xử lý an toàn |
| AP-75 | Publish | Job hoàn tất nhưng chưa content validate | Không publish sớm |
| AP-76 | Downstream | File name được dùng trong shell argument | Không shell interpolation |
| AP-77 | Downstream | XML/HTML trong entry | Parser/output policy riêng |
| AP-78 | Audit | Entry path không phù hợp | Ghi reason/entry category, không raw path dài |
| AP-79 | Permission | Extractor chạy quyền admin/root | Được hạn chế theo least privilege |
| AP-80 | Storage | Object key derived từ raw entry | Map tới logical ID đã validate |

### 18.1. Ưu tiên security invariants

Với một use case chỉ cho phép regular files/directories, các bất biến trọng tâm:

~~~text
For every accepted archive entry:
  - entry path belongs to the documented safe grammar
  - no absolute/parent path components
  - no link or special entry types
  - no duplicate/collision in logical path set
  - actual output bytes remain under budget
  - filesystem writes stay within private staging root
  - no overwrite of unrelated or existing files
  - nothing is published before full validation
~~~

**Chỉ kiểm tra không có dấu .. trong tên không đủ** để chứng minh các bất biến này.

### 18.2. Test ở cả parser, writer và workflow

| Tầng | Test |
| --- | --- |
| **Path validator** | Tên từng entry, unicode/case/OS grammar |
| **Archive reader** | Entry metadata, links, size, corruption |
| **Filesystem writer** | No-follow, no-clobber, containment, cleanup |
| **Worker/resource controller** | Bytes, CPU, time, concurrency |
| **Application importer** | Schema, authorization, publish |
| **Storage/cache** | Tenant isolation, keys, version |
| **CI regression** | OS/library upgrades và platform differences |

Một unit test hàm **validate_archive_name** không chứng minh API **extractall** hoặc **fs.writeFile** thực tế dùng cùng policy. Cần integration test chạy đúng code path production trong môi trường cô lập.

## 19. Audit, lỗi và giám sát

### 19.1. Rejection codes

Thay vì ghi nguyên filename không tin cậy vào log, có thể dùng:

| Reason code | Ý nghĩa |
| --- | --- |
| **archive_path_absolute** | Entry dùng absolute path |
| **archive_path_traversal** | Có parent segment |
| **archive_path_invalid_name** | Tên sai grammar |
| **archive_path_collision** | Duplicate hoặc file/directory conflict |
| **archive_link_forbidden** | Symlink/hardlink bị cấm |
| **archive_special_entry_forbidden** | Special type bị cấm |
| **archive_entry_count_exceeded** | Quá số entries |
| **archive_file_size_exceeded** | File vượt quota |
| **archive_total_size_exceeded** | Tổng output vượt quota |
| **archive_ratio_exceeded** | Compression ratio vượt policy |
| **archive_corrupt** | Archive/data không hợp lệ |
| **archive_unsupported_feature** | Encrypted/extension không hỗ trợ |
| **archive_validation_failed** | Business content không hợp lệ |
| **archive_publish_failed** | Không promote artifact được |

Những code này là **ví dụ schema nội bộ**, không phải chuẩn bắt buộc.

### 19.2. Event audit tối thiểu

~~~json
{
  "eventType": "archive.extraction.rejected",
  "jobRef": "server-generated-job-id",
  "tenantRef": "authorized-tenant-ref",
  "reasonCode": "archive_path_traversal",
  "declaredEntryCount": 12,
  "inputBytes": 8192,
  "policyVersion": "archive-entry-v2",
  "outcome": "deny",
  "published": false
}
~~~

Không ghi raw entry path có CRLF, HTML hoặc PII vào security event root; nếu thật sự cần chẩn đoán tên, dùng bounded escaped field và privacy policy. Đừng dùng raw filename làm tên log file hoặc metric label.

### 19.3. Metrics

| Metric | Mục đích |
| --- | --- |
| **archive_rejected_total** | Tần suất rejection theo reason |
| **archive_input_bytes** | Kích thước archive |
| **archive_entries_declared** | Số entries |
| **archive_output_bytes** | Tổng bytes sau giải nén |
| **archive_extraction_duration_ms** | Thời gian |
| **archive_worker_peak_memory_bytes** | Peak memory |
| **archive_worker_cpu_ms** | CPU |
| **archive_worker_timeout_total** | Timeout |
| **archive_staging_cleanup_error_total** | Cleanup errors |
| **archive_publish_error_total** | Publish failures |
| **archive_quota_exceeded_total** | Quota violations |
| **archive_queue_depth** | Backpressure |
| **archive_symlink_rejected_total** | Link entries bị từ chối |

Metric labels nên dùng **reason code, route, tenant tier** nếu phù hợp, không dùng raw archive entry names tạo high cardinality hoặc log secrets.

## 20. Những sai lầm phổ biến

### “Chỉ cần ghép root với entry name”

Không. Entry name là dữ liệu chưa tin cậy; parent segments, absolute names và links có thể làm file thoát root.

### “Chặn ../ là đủ”

Không. Còn backslash trên Windows, absolute/drive-relative paths, symlink/hardlink, collisions, NUL, reparse points và filesystem races.

### “Dùng string startsWith(root) sẽ bảo đảm containment”

Không. Một đường dẫn **root-other** cũng có cùng prefix ký tự. Dùng path component-aware APIs, đồng thời xử lý symlink/race.

### “Path.normalize đã làm sạch nguy hiểm”

Normalize chỉ biến đổi cú pháp; nó có thể làm một traversal string trở nên nhìn đơn giản hơn nhưng không đưa ra chính sách reject, không kiểm tra root và không ngăn symlink.

### “Path.resolve và startsWith đủ với mọi filesystem”

Không. Chúng xác nhận lexical containment, không tự chứng minh physical containment khi có symlink hoặc TOCTOU. Safe writer cần thao tác theo directory handle/no-follow hoặc sandbox tương đương.

### “Tôi giải nén vào /tmp nên sẽ không ảnh hưởng ứng dụng”

Không chắc. Shared temp directory có thể bị untrusted actors can thiệp; symlink, permissions và naming collisions vẫn là vấn đề. Tạo private staging dưới trusted parent.

### “ZIP chỉ chứa regular files, không cần kiểm tra symlink”

Sai. Một số ZIP encode Unix symlink qua metadata. TAR còn có explicit link types và special files.

### “Cứ giải nén link rồi kiểm tra đích sau”

Có thể đã quá muộn. Entry sau có thể đi qua link và ghi ngoài root trước khi post-check. Nên reject link types nếu không cần.

### “Cắt basename để loại path traversal”

Có thể gây collisions hoặc ghi đè, và che khuất archive lỗi. Reject unsafe entry thay vì âm thầm flatten.

### “ZIP library mặc định bảo vệ mọi nguy cơ”

Không có bảo đảm chung. Tính năng và mặc định khác nhau theo API/version; library path sanitization không tự giải quyết links, quotas, metadata hoặc publish.

### “Input archive nhỏ nên output cũng nhỏ”

Không. Compression ratio hoặc nested archives có thể mở rộng dữ liệu rất lớn. Cần actual output byte budget và worker quotas.

### “Chỉ cần dựa vào ZipInfo.file_size”

Không. Declared size là preflight hint, còn writer phải đếm bytes thực khi stream và dừng khi vượt quota.

### “Dùng stream nên không bị DoS”

Không. Streaming giảm peak RAM ở một số workload, nhưng CPU/disk/inode/time vẫn có thể cạn.

### “Restore tất cả quyền và owner từ TAR là tiện”

Nguy hiểm. Permissions, owner, special types và xattrs do archive cung cấp không phải authority được tin cậy.

### “Khi extraction hoàn tất thì được publish ngay”

Không. File contents có thể chứa CSV/SQL/HTML/XML/template injection hoặc malware; cần business validation và authorization.

### “Nếu có signature của archive thì không cần path safety”

Không. Chữ ký chứng minh provenance/integrity theo trust model, không bảo đảm package không chứa path traversal hoặc entry không phù hợp với quyền extract.

### “Sửa file hoặc cleanup khi lỗi là chuyện nhỏ”

Không. Partial output, race, stale staging và retry có thể dẫn tới data corruption hoặc cross-tenant leakage. Cần transaction/rollback/idempotency.

### “Cùng một archive xử lý an toàn trên Linux thì Windows cũng vậy”

Không chắc. Drive/UNC, casefold, device names, trailing dots, reparse points và path APIs có semantics khác nhau. Test trên platform thực hoặc dùng strict portable subset.

## 21. Checklist review pull request

- [ ] Đã xác định archive dùng để import data hay restore/deploy.
- [ ] Không dùng archive entry name làm destination path chưa kiểm soát.
- [ ] Tốt nhất chỉ đọc những entries cần thiết, không extract toàn bộ nếu không cần.
- [ ] Staging root được tạo mới trong trusted parent, không có untrusted writers.
- [ ] Không lấy extraction root, job directory hoặc file destination trực tiếp từ client.
- [ ] Entry name policy có grammar rõ và rejects thay vì tự sửa nguy hiểm.
- [ ] Chặn absolute, drive-relative, UNC, device, parent/empty/dot components.
- [ ] Có chính sách backslash, colon/ADS, Windows reserved basenames.
- [ ] Có Unicode normalization, casefold/collision policy nếu cross-platform.
- [ ] Có giới hạn path chars/bytes, per-segment length và depth.
- [ ] Có duplicate entry detection và file/directory conflict checks.
- [ ] Từ chối symlink/hardlink/special entries nếu use case không cần.
- [ ] Nếu hỗ trợ links, có link target policy và safe resolution riêng.
- [ ] Không dùng string prefix containment hoặc commonprefix.
- [ ] Lexical containment được kiểm tra bằng path component-aware API.
- [ ] Filesystem writer không theo symlink và tránh TOCTOU theo OS/runtime.
- [ ] Files được tạo bằng no-clobber/exclusive creation khi phù hợp.
- [ ] Không restore UID/GID, setuid/setgid, executable bits, ACL/xattr từ untrusted metadata.
- [ ] Có max input bytes và entry count trước/during parse.
- [ ] Có per-file và total actual expanded bytes limits.
- [ ] Có ratio/depth/disk/inode/CPU/memory/time/concurrency quotas.
- [ ] Nested archives không được xử lý đệ quy ngoài policy.
- [ ] Encrypted/unsupported archive features được từ chối có kiểm soát.
- [ ] Có content type/schema/malware policies cho extracted files.
- [ ] Không chạy script, macro, post-install hook từ archive chưa trusted.
- [ ] Không publish partial output khi archive có entry lỗi.
- [ ] Publish theo authorization, dùng logical IDs thay raw paths.
- [ ] Cleanup staging có ownership, retry/idempotency và crash recovery.
- [ ] Logs có reason codes, không ghi raw paths/contents chứa secret hoặc controls.
- [ ] Unit tests cho paths POSIX/Windows, Unicode, collisions và quotas.
- [ ] Integration tests cho symlink-first, existing symlinks, no-clobber và publish.
- [ ] Test cross-tenant isolation và filesystem permissions.
- [ ] Sau upgrade archive library/OS, regression vẫn PASS.
- [ ] QA học thuật Step 6 được thực hiện ở giai đoạn quy trình phù hợp, không tự nhận là đã QA trong Step 4.

## 22. Câu hỏi tự đánh giá

**Câu 1.** Archive entry name khác gì với đường dẫn tuyệt đối mà service được phép ghi?

**Trả lời:** Entry name là metadata do archive producer kiểm soát; nó chỉ trở thành một path filesystem sau khi ứng dụng áp policy. Không được mặc nhiên xem nó có quyền chọn nơi ghi.

**Câu 2.** Zip Slip là gì?

**Trả lời:** Một dạng path traversal khi giải nén, nơi tên entry điều hướng ra ngoài thư mục đích, có thể làm ghi file vào vị trí ngoài dự kiến nếu extractor không kiểm soát.

**Câu 3.** Vì sao so sánh string prefix với root dễ sai?

**Trả lời:** Hai đường dẫn khác thư mục có thể trùng prefix ký tự, chẳng hạn root và root-other. Cần so sánh theo path components.

**Câu 4.** Tại sao ngay cả Path.resolve/normalize/startsWith vẫn chưa đủ?

**Trả lời:** Chúng thường kiểm tra mô hình lexical. Symlink/reparse point hoặc TOCTOU có thể khiến đường đi thật khác; writer cần no-follow/handle-based hoặc isolation tương đương.

**Câu 5.** Tên entry hợp lệ không chứa dấu .. có thể thoát root không?

**Trả lời:** Có, nếu nó nằm dưới một symlink hoặc link khác dẫn ra ngoài root. Vì vậy cần chặn links và không theo symlink trong filesystem traversal.

**Câu 6.** Vì sao TAR phải kiểm tra link target và file type?

**Trả lời:** TAR có thể chứa symlink, hardlink, device, FIFO và metadata khác ngoài regular file/dir. Chỉ kiểm tra entry name không xử lý những bề mặt này.

**Câu 7.** Tại sao không tự cắt basename của entry nguy hiểm?

**Trả lời:** Việc flatten có thể gây trùng tên, ghi đè và che dấu archive có cấu trúc sai. Reject rõ thường phù hợp hơn.

**Câu 8.** Sự khác nhau giữa input archive bytes và actual expanded bytes?

**Trả lời:** Archive được nén có thể nhỏ hơn rất nhiều dữ liệu sau giải nén. Phải giới hạn cả input size và bytes thật được giải nén.

**Câu 9.** Vì sao chỉ tin declared uncompressed size chưa đủ?

**Trả lời:** Metadata có thể sai, không nhất quán hoặc bị parser xử lý theo cách khác. Writer vẫn cần đếm bytes thực và dừng ở quota.

**Câu 10.** Directory handle và O_NOFOLLOW giúp gì?

**Trả lời:** Chúng hỗ trợ thao tác tương đối với directory đã mở và ngăn theo symlink ở từng component theo semantics POSIX, giảm khả năng escape/race so với mở full path string.

**Câu 11.** O_EXCL có vai trò gì khi tạo file?

**Trả lời:** Nó giúp exclusive creation, tránh vô tình ghi đè một object đã tồn tại; cần dùng cùng các cờ và điều kiện filesystem phù hợp.

**Câu 12.** Khi nào nên tránh extract ra disk hoàn toàn?

**Trả lời:** Khi ứng dụng chỉ cần đọc một vài entries đã biết để parse dữ liệu. Bounded stream đọc trực tiếp các entries ấy thường giảm attack surface filesystem.

**Câu 13.** Windows có những nguy cơ path nào cần xử lý riêng?

**Trả lời:** Drive absolute/relative, UNC, backslash traversal, device names, trailing dots/spaces, alternate data streams, case-insensitive collisions và reparse points.

**Câu 14.** Một ZIP đã được ký hợp lệ có cần path safety không?

**Trả lời:** Có. Chữ ký xác nhận nguồn/tính toàn vẹn theo trust model, không tự xác nhận entry names/types/permissions phù hợp extraction policy.

**Câu 15.** Vì sao phải kiểm tra duplicate và file/directory collision?

**Trả lời:** Nhiều entries có thể cùng target hoặc khiến file bị dùng như parent dir, gây overwrite hoặc behavior phụ thuộc thứ tự.

**Câu 16.** Làm sao test traversal mà không gây gián đoạn?

**Trả lời:** Dùng ZIP/TAR fixture vài entries nhỏ, private staging và outside sentinel; assert unsafe paths bị reject, không có file ngoài root, không partial publish.

**Câu 17.** Vì sao extraction thành công chưa đồng nghĩa file được phép publish?

**Trả lời:** Nội dung file có thể chứa XML/HTML/template/script hoặc payload độc hại và phải qua content validation, malware policy và authorization riêng.

**Câu 18.** Rủi ro gì khi cleanup bằng một path do client cung cấp?

**Trả lời:** Cleanup có thể xóa hoặc tác động file ngoài vùng service sở hữu. Chỉ cleanup staging root do server tạo và có identity/ownership rõ.

**Câu 19.** Vì sao cross-platform portability là vấn đề bảo mật?

**Trả lời:** Cùng entry name có thể có ngữ nghĩa khác trên POSIX và Windows, hoặc collision sau Unicode/case normalization. Cần một grammar portable và test OS mục tiêu.

**Câu 20.** Một chính sách extract an toàn tối thiểu gồm gì?

**Trả lời:** Private staging, entry name grammar/containment, link/type rejection, no-follow/no-clobber writer, byte/count/time quotas, content validation, authorization/publish control, cleanup và regression tests.

## Kết luận

**Archive entry path là một ranh giới injection giữa metadata trong ZIP/TAR và quyền điều hướng hệ thống file.** Một tên entry có thể chứa parent segments, absolute path hoặc Windows-specific syntax; thậm chí tên trông hợp lệ vẫn có thể trỏ ra ngoài root qua symlink, hardlink hoặc filesystem race.

Phòng vệ không dừng ở việc tìm dấu **..**. Hãy **định nghĩa subset tên/entry type được phép, kiểm tra collisions, từ chối links và special files khi không cần, giải nén vào private staging bằng safe filesystem operations, áp quota actual expanded bytes và chỉ publish sau content validation/authorization**. Khi có thể, đọc trực tiếp những entries cần thiết mà không tạo cả file tree. Một bộ kiểm thử tốt cần chứng minh rằng **không entry nào có thể làm service ghi ra ngoài vùng được cấp quyền, ghi đè file không liên quan hoặc làm cạn tài nguyên**, kể cả dưới các khác biệt POSIX/Windows và khi archive bị cố tình xây dựng sai cấu trúc.




