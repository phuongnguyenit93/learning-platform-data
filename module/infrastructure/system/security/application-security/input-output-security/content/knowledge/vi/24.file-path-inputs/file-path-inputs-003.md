# Không dùng tên file người dùng làm đường dẫn trực tiếp

Tên tệp do người dùng gửi lên là metadata không tin cậy. Nó có thể chứa dấu phân cách thư mục, dot segment, ký tự điều khiển, tên thiết bị đặc biệt hoặc cách biểu diễn Unicode khác nhau. Nếu ứng dụng ghép tên đó vào đường dẫn filesystem rồi đọc, ghi, xóa hoặc giải nén tệp, dữ liệu có thể thoát khỏi thư mục dự kiến, ghi đè tài nguyên khác hoặc truy cập tệp mà người dùng không được phép.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **File và path input** và tập trung vào nguyên tắc không dùng tên tệp do client cung cấp làm đường dẫn lưu trữ. Hãy để server tạo storage key hoặc identifier riêng, lưu tên gốc như metadata hiển thị, giữ mọi thao tác filesystem bên trong một vùng lưu trữ được kiểm soát và xác minh quyền truy cập đối tượng trước khi đọc hoặc tải xuống. Validation tên tệp vẫn cần thiết, nhưng không thay thế thiết kế lưu trữ an toàn.

## 1. Tên tệp hiển thị không phải storage path

Một upload thường có ít nhất ba giá trị khác nhau:

| Giá trị | Nguồn và mục đích | Có được dùng trực tiếp làm path không? |
|---|---|---|
| Original filename | Tên client gửi lên; dùng để hiển thị, audit hoặc gợi ý tên tải xuống. | Không. Đây là dữ liệu không tin cậy. |
| Storage key / object ID | Giá trị opaque do server tạo để định danh đối tượng lưu trữ. | Có thể dùng theo quy tắc nội bộ, sau khi kiểm tra định dạng và quyền. |
| Filesystem path | Đường dẫn thực tế được tạo từ storage root tin cậy và storage key. | Chỉ được tạo từ thành phần do server kiểm soát. |

Ví dụ, người dùng tải lên một tài liệu với tên gốc là Bao-cao-thang-5.pdf. Server có thể lưu nó dưới một identifier ngẫu nhiên như 6f...c2 trong thư mục upload riêng, rồi lưu mapping trong database:

- object ID: identifier ngẫu nhiên do server cấp;
- owner/tenant: chủ sở hữu đã xác thực;
- storage key: tên opaque do server tạo;
- original filename: tên người dùng gửi lên, đã giới hạn và lưu như metadata;
- media type và kích thước: kết quả kiểm tra ở server;
- trạng thái kiểm tra: pending, accepted, quarantined hoặc rejected.

Khi tải xuống, client gửi object ID. Server xác thực người dùng, kiểm tra quyền với bản ghi metadata, lấy storage key từ database rồi đọc tệp trong storage root. Client không bao giờ được chỉ định một filesystem path tùy ý.

## 2. Path traversal và các cách biểu diễn nguy hiểm

Path traversal xảy ra khi input làm đường dẫn cuối cùng trỏ ra ngoài vùng tài nguyên được phép. Lỗi thường xuất hiện khi ứng dụng nối thư mục gốc với tên do người dùng cung cấp mà không kiểm tra đường dẫn sau khi chuẩn hóa.

Các nhóm dữ liệu cần nhận diện:

- Dot segment: dấu chấm đơn hoặc hai dấu chấm có thể thay đổi thư mục hiện tại.
- Dấu phân cách: slash và backslash có thể được diễn giải khác nhau giữa hệ điều hành, framework và thư viện.
- Đường dẫn tuyệt đối: drive letter, root path, UNC path hoặc network share có thể bỏ qua thư mục gốc dự kiến.
- Percent-encoding: dấu chấm hoặc dấu phân cách có thể được mã hóa rồi decode ở một tầng sau.
- Unicode: ký tự tương tự dấu chấm, slash hoặc backslash, dạng composed/decomposed và normalization khác nhau có thể gây nhập nhằng.
- NUL và control character: có thể làm parser, thư viện native hoặc log xử lý không nhất quán.
- Tên đặc biệt của hệ điều hành: tên thiết bị, alternate data stream hoặc tên có dấu chấm/khoảng trắng ở cuối có thể có semantics riêng.

Không chỉ kiểm tra chuỗi có chứa một mẫu ../ hay không. Path có thể được tạo từ nhiều segment, có separator khác, được decode ở tầng sau hoặc bị thay đổi bởi symlink. Quyết định an toàn phải dựa trên đường dẫn mà filesystem thực sự sẽ mở.

### 2.1. Đừng tin extension hoặc basename

Lấy phần tên cuối bằng basename có thể loại bỏ một số dấu phân cách, nhưng không chứng minh file nằm trong vùng an toàn và không xác định nội dung tệp. Extension như .jpg hoặc .pdf cũng không chứng minh file thật sự có định dạng đó. Một file có thể mang extension hợp lệ nhưng chứa nội dung khác.

Nếu sản phẩm cần hiển thị original filename, hãy xử lý nó như văn bản: giới hạn độ dài, từ chối control character và separator theo policy, lưu riêng metadata, rồi render bằng output encoding phù hợp. Không dùng tên hiển thị làm storage key, tên thư mục, câu lệnh shell hoặc tham số truy vấn.

## 3. Thiết kế lưu trữ bằng identifier do server tạo

Đây là lựa chọn ưu tiên cho upload, attachment, export và tài liệu do người dùng tạo:

1. Xác thực actor và quyền upload vào resource hoặc tenant cụ thể.
2. Đọc file stream với giới hạn byte, timeout và quota.
3. Tạo storage key ngẫu nhiên hoặc ID không thể đoán bằng nguồn entropy phù hợp.
4. Lưu file trong thư mục hoặc bucket riêng tư do server cấu hình.
5. Ghi mapping giữa object ID, storage key, owner, original filename, size, media type và scan status.
6. Chỉ công bố object ID qua API; không công bố đường dẫn nội bộ.
7. Khi đọc hoặc xóa, kiểm tra authorization trên object ID rồi mới truy cập storage key.

Không dùng tên tệp do client gửi làm một phần của storage key, kể cả khi đã loại bỏ slash hoặc extension. Tên hiển thị có thể trùng, đổi hoặc chứa ký tự đặc biệt; storage key cần ổn định, duy nhất và không mang ý nghĩa do người dùng kiểm soát.

### 3.1. Ví dụ Node.js: tạo storage key và ghi file mới

Ví dụ dưới đây giả định ứng dụng đã xác thực upload, giới hạn stream ở tầng nhận dữ liệu và dùng một thư mục lưu trữ riêng có quyền truy cập do service quản lý:

~~~js
import path from "node:path";
import { randomUUID } from "node:crypto";
import { open } from "node:fs/promises";

const storageRoot = path.resolve(configuredUploadDirectory);

async function createStorageFile(inputStream) {
  const storageKey = randomUUID();
  const targetPath = path.join(storageRoot, storageKey);

  // 'wx' tạo file mới theo chế độ exclusive và không ghi đè file đã tồn tại.
  const handle = await open(targetPath, "wx", 0o600);

  try {
    for await (const chunk of inputStream) {
      await handle.write(chunk);
    }
  } catch (error) {
    await handle.close();
    // Xóa file tạm bằng storage key do server tạo, theo quy trình cleanup.
    throw error;
  }

  await handle.close();
  return storageKey;
}
~~~

Đây là khung minh họa, chưa phải upload handler hoàn chỉnh: cần giới hạn tổng byte ngay trong lúc stream, xử lý partial write theo API của runtime, cleanup file khi lỗi và ghi metadata transactionally. Thư mục storage root phải được tạo và bảo vệ bởi deployment; người dùng không được quyền tạo thư mục con hoặc symlink bên trong. Cờ exclusive giúp tránh ghi đè tên đã tồn tại, nhưng không thay thế kiểm soát quyền trên thư mục cha hoặc các biện pháp chống race ở cấp hệ điều hành.

Nếu cần ghi file tạm rồi kiểm tra malware hoặc định dạng, tạo tên tạm ngẫu nhiên trong quarantine directory riêng, sau đó promote sang storage key cuối cùng bằng thao tác atomic phù hợp trên cùng filesystem. Không dùng original filename cho tên tạm.

## 4. Nếu bắt buộc phải nhận một relative path

Một số use case nội bộ cần cho phép chọn tệp hoặc thư mục con trong một vùng đã định, ví dụ trình quản lý tài liệu. Khi đó, không thể chỉ ghép root với input. Cần định nghĩa grammar path hẹp và kiểm tra kết quả canonical:

1. Giới hạn byte và từ chối encoding không hợp lệ.
2. Parse/decode đúng một lần theo giao thức đầu vào; không để tầng sau decode lại.
3. Từ chối absolute path, drive prefix, UNC path, separator không được phép, dot segment và NUL.
4. Chuẩn hóa theo quy tắc của hệ điều hành mục tiêu.
5. Resolve path dưới root tin cậy.
6. Xác minh đường dẫn cuối vẫn nằm bên trong root.
7. Kiểm tra symlink/reparse point và race condition theo mô hình filesystem.
8. Mở file bằng API an toàn, không thực hiện check rồi mở bằng một đường dẫn có thể bị thay đổi giữa hai bước.

Ngay cả sau các bước này, thiết kế dùng allowlist tên hoặc object ID vẫn thường đơn giản và ít rủi ro hơn việc chấp nhận path tùy ý.

### 4.1. Ví dụ kiểm tra containment bằng Node.js

~~~js
import path from "node:path";

function resolveInsideRoot(rootDirectory, relativeName) {
  if (typeof relativeName !== "string" || relativeName.length === 0) {
    throw new TypeError("Tên tương đối không hợp lệ");
  }
  if (relativeName.includes("\0")) {
    throw new TypeError("Path chứa NUL");
  }
  if (path.isAbsolute(relativeName)) {
    throw new TypeError("Không chấp nhận absolute path");
  }

  const root = path.resolve(rootDirectory);
  const candidate = path.resolve(root, relativeName);
  const relative = path.relative(root, candidate);

  if (
    relative === "" ||
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative)
  ) {
    throw new Error("Path nằm ngoài vùng lưu trữ");
  }

  return candidate;
}
~~~

Hàm minh họa containment theo đường dẫn lexical của runtime hiện tại. Nó không giải quyết symlink, junction, Windows reparse point, mount point hoặc TOCTOU. Nó cũng không thay thế grammar allowlist cho relativeName. Nếu input đến từ URL, phải xử lý percent-decoding theo đúng thành phần trước khi gọi; không decode lần hai trong hàm filesystem.

Không dùng một path đã kiểm tra để mở file sau một khoảng thời gian mà attacker có thể thay đổi thư mục hoặc symlink. Trong môi trường có đối thủ có thể ghi vào thư mục liên quan, cần API cấp hệ điều hành dựa trên directory handle và cờ không-follow-symlink, hoặc thiết kế storage root không cho actor không tin cậy sửa cấu trúc. Chọn API phù hợp với hệ điều hành và runtime; kiểm tra realpath rồi gọi open riêng rẽ vẫn có thể có race.

## 5. Symlink, junction và TOCTOU

Containment bằng path string không chứng minh đối tượng filesystem cuối cùng nằm trong vùng cho phép. Một đường dẫn có thể đi qua symlink hoặc junction trỏ ra ngoài root. Nếu ứng dụng kiểm tra đường dẫn rồi một tiến trình khác thay symlink trước lúc mở file, kết quả có thể khác với đối tượng đã kiểm tra. Đây là race condition kiểu Time Of Check To Time Of Use (TOCTOU).

Các nguyên tắc giảm rủi ro:

- Giữ storage root và thư mục cha dưới quyền quản trị của service; không cho uploader tạo symlink, junction hoặc thư mục tùy ý.
- Dùng tên storage do server tạo, không cho người dùng chọn segment.
- Mở file theo directory handle và relative name với cờ hạn chế follow symlink khi nền tảng hỗ trợ.
- Dùng thao tác tạo mới exclusive để tránh ghi đè hoặc theo dõi một file đã tồn tại.
- Kiểm tra loại file và metadata trên handle đã mở, tránh kiểm tra một path rồi xử lý một đối tượng khác.
- Tránh chạy process khác có quyền sửa cùng thư mục trong khoảng thời gian xử lý.
- Tách quarantine, accepted storage và public delivery directory theo quyền riêng.

Trên Windows, cần xét reparse point, junction, drive letter, UNC path và Alternate Data Streams. Trên Unix-like, cần xét symlink, hard link, mount point và quyền thư mục. Không giả định quy tắc path của một hệ điều hành có thể áp dụng nguyên xi cho hệ điều hành khác.

## 6. Những trường hợp đặc biệt của tên tệp

### 6.1. Windows device names và alternate data streams

Một số tên như CON, PRN, AUX, NUL, COM1 hoặc LPT1 có semantics đặc biệt trong Windows, có thể gây lỗi hoặc trỏ đến thiết bị thay vì file thông thường. Tên có dấu chấm hoặc khoảng trắng ở cuối cũng có thể được chuẩn hóa khác nhau giữa API. Dấu hai chấm có thể tham gia cú pháp Alternate Data Streams trên NTFS.

Nếu ứng dụng phải hỗ trợ tên hiển thị Windows, áp dụng policy riêng cho filename và không dùng nó làm path. Khi tạo storage key ngẫu nhiên, các tên đặc biệt này không cần tham gia vào đường dẫn lưu trữ.

### 6.2. Unicode normalization và ký tự tương tự

Hai chuỗi có thể hiển thị giống nhau nhưng có byte hoặc code point khác nhau. Dấu phân cách tương tự về hình dạng cũng có thể khiến người vận hành đọc nhầm. Nếu sản phẩm so sánh filename, cần quy định normalization form, case sensitivity và cách xử lý ký tự không hợp lệ cho hệ điều hành đích.

Không dùng Unicode normalization để biến tên người dùng thành storage path. Hãy giữ original filename như metadata, chuẩn hóa riêng nếu cần tìm kiếm/hiển thị, và dùng storage key ASCII ngẫu nhiên do server tạo. Khi hiển thị tên tệp, encode theo HTML context và cân nhắc loại bỏ control/bidi formatting characters có thể gây giả mạo giao diện hoặc log.

### 6.3. NUL và control characters

Một số thư viện hoặc API native có thể xử lý NUL như điểm kết thúc chuỗi; tầng khác có thể giữ phần sau NUL. Nếu validation nhìn toàn bộ chuỗi nhưng filesystem chỉ nhìn phần trước NUL, policy có thể không còn khớp với file được mở. Từ chối NUL và control character theo hợp đồng đầu vào; không cố cắt chuỗi tại NUL.

### 6.4. Tên tệp quá dài hoặc trùng

Giới hạn độ dài filename metadata theo byte và đơn vị ký tự đã công bố. Không dựa vào filesystem để tự truncate tên vì có thể tạo va chạm. Tên storage key được sinh ngẫu nhiên giúp tránh trùng lặp; nếu có xung đột cực hiếm, tạo ID mới thay vì ghi đè file hiện có.

## 7. Upload an toàn không dừng ở path

Sau khi tách filename khỏi storage path, vẫn phải kiểm soát nội dung upload:

- Giới hạn tổng byte, tốc độ nhận, thời gian và số upload đồng thời.
- Không tin Content-Type hoặc extension do client gửi; kiểm tra signature/file format bằng parser phù hợp.
- Chỉ cho phép loại tệp phục vụ use case; cân nhắc content disarm and reconstruction (CDR) hoặc antivirus cho loại tệp phù hợp.
- Parse tài liệu trong môi trường cô lập, giới hạn CPU/memory/depth và tránh mở macro hoặc nội dung active tự động.
- Lưu file ở vùng không được web server thực thi; không đặt upload vào web root.
- Tách quarantine khỏi vùng file đã được chấp nhận; chỉ promote sau khi kiểm tra thành công.
- Áp dụng quota theo actor/tenant và giới hạn số file, tổng dung lượng.
- Ghi metadata và scan status; không để file chưa quét được tải xuống như file tin cậy.

File signature cũng không phải bằng chứng tuyệt đối về an toàn. Một tệp có thể đúng định dạng nhưng chứa macro, exploit parser hoặc nội dung nguy hiểm. Kiểm tra format là một bước nhận diện; cần thêm kiểm soát theo loại nội dung và môi trường sử dụng.

## 8. Archive extraction và Zip Slip

Rủi ro tương tự xuất hiện khi giải nén ZIP, TAR hoặc archive khác. Entry bên trong archive có thể chứa path tương đối với dot segment hoặc absolute path. Nếu ứng dụng ghép entry name vào extraction root mà không kiểm tra canonical destination, archive có thể ghi file ra ngoài thư mục đích. Lỗi này thường được gọi là Zip Slip.

Với từng entry:

1. Giới hạn tổng kích thước archive, số entry, kích thước từng entry và tỷ lệ nén.
2. Từ chối absolute path, drive prefix, UNC path, NUL và dot segment theo policy.
3. Chuẩn hóa separator theo nền tảng đích.
4. Resolve destination dưới extraction root và kiểm tra containment.
5. Từ chối symlink/hardlink hoặc xử lý chúng bằng policy riêng, không cho link trỏ ra ngoài root.
6. Tạo file mới theo chế độ không ghi đè nếu use case không cho phép overwrite.
7. Theo dõi tổng bytes thực tế được giải nén và dừng khi vượt quota.

Không chỉ kiểm tra tên entry trước khi giải nén rồi giao cho thư viện khác thực hiện extraction mà không biết thư viện có normalization riêng hay không. Tốt nhất dùng thư viện được duy trì có tùy chọn bảo vệ path traversal; vẫn kiểm tra behavior và test trên hệ điều hành triển khai.

## 9. Download và Content-Disposition

Khi tải xuống, client nên tham chiếu object ID đã được server cấp. Server kiểm tra authorization, lấy storage key từ metadata và đọc file trong vùng lưu trữ. Không nhận path hoặc tên thư mục từ query rồi mở trực tiếp.

Original filename có thể được dùng làm tên gợi ý trong Content-Disposition sau khi validate và serialize theo chuẩn. Dùng thư viện/framework tạo header hỗ trợ filename và filename* đúng chuẩn; không nối chuỗi header thủ công. Tên tệp hiển thị không được quyết định storage path.

Ngoài ra:

- Xác thực quyền đọc trên từng object, bao gồm tenant/owner và trạng thái file.
- Không dựa vào ID khó đoán như cơ chế authorization duy nhất.
- Đặt Content-Type dựa trên kết quả kiểm tra server hoặc dùng application/octet-stream khi không chắc.
- Dùng Content-Disposition attachment khi file không nên render inline.
- Thêm X-Content-Type-Options: nosniff cho response phù hợp.
- Giới hạn cache và thời hạn URL tải xuống; signed URL phải ngắn hạn và gắn với object cụ thể.
- Không để error message tiết lộ absolute path hoặc storage bucket nội bộ.

## 10. Xóa, di chuyển và thao tác filesystem khác

Không chỉ upload/download mới có rủi ro path traversal. Các thao tác xóa, rename, copy, thumbnail generation, preview, export và cleanup cũng có thể bị lợi dụng nếu nhận path do người dùng gửi.

Thiết kế nên dùng object ID và metadata mapping cho mọi thao tác. Khi xóa, xác thực quyền trên object, lấy storage key nội bộ, rồi xóa đúng đối tượng. Khi di chuyển, destination phải do server xác định trong root được phép. Khi tạo thumbnail hoặc preview, worker nhận object ID hoặc storage key đã xác minh, không nhận original filename như một đường dẫn.

Job nền và cron cleanup cũng cần dùng cùng storage abstraction. Không tạo một code path riêng bỏ qua authorization hoặc containment chỉ vì tác vụ chạy nội bộ. Nếu metadata bị thiếu hoặc path không hợp lệ, ghi nhận lỗi và dừng xử lý; không đoán path thay thế.

## 11. Logging và hiển thị filename

Filename có thể chứa CR/LF, tab, control character, bidi controls hoặc chuỗi khiến terminal/log viewer hiển thị sai. Khi ghi log:

- Dùng structured logging, không nối filename vào log line thô.
- Escape control character theo định dạng log.
- Giới hạn độ dài và ghi object ID để truy vết.
- Redact thông tin cá nhân hoặc tên tệp nhạy cảm khi không cần.
- Không log absolute path, credential hoặc thông tin storage nội bộ.

Khi hiển thị trong HTML, dùng textContent hoặc template auto-escaping. Nếu đưa tên tệp vào header, dùng Content-Disposition builder. Nếu đưa vào shell command, không nối chuỗi; dùng executable cố định và argument array, đồng thời kiểm tra semantics của đối số. Mỗi sink có quy tắc riêng.

## 12. Kiểm thử path input

Kiểm thử cần bao phủ cả validation tên, storage key generation, filesystem behavior và quyền truy cập:

| Nhóm | Dữ liệu kiểm thử | Kết quả mong đợi |
|---|---|---|
| Dot segment | Dấu chấm đơn/hai chấm, encoded dot và nhiều segment | Không thể thoát khỏi storage root. |
| Separators | Slash, backslash, encoded separator và separator lặp | Tên client không ảnh hưởng storage path. |
| Absolute path | Unix root, drive path, UNC/network path | Bị từ chối nếu endpoint chỉ nhận tên/ID; không được mở ngoài root. |
| Encoding | Percent-encoding một lần/hai lần và malformed sequence | Decode theo hợp đồng; không decode lặp; malformed input bị từ chối. |
| Unicode | NFC/NFD, ký tự tương tự, combining mark và bidi controls | Metadata được xử lý nhất quán; storage key vẫn do server tạo. |
| NUL/control | NUL, CR, LF, tab và control characters | Bị từ chối hoặc xử lý theo policy rõ ràng; không cắt chuỗi âm thầm. |
| Windows names | CON, NUL, AUX, COM1, dấu hai chấm, dấu chấm/khoảng trắng cuối | Không tạo path đặc biệt; filename chỉ là metadata. |
| Collision | Hai upload có cùng original filename hoặc ID collision giả lập | Hai object có storage key riêng; không ghi đè. |
| Symlink/race | Symlink/junction trỏ ra ngoài root và thay đổi giữa check/use | Không đọc/ghi ngoài root; thao tác an toàn theo OS API. |
| Archive | Entry có dot segment, absolute path, symlink và zip bomb | Từ chối entry nguy hiểm; giới hạn tổng bytes và số entry. |
| Authorization | Đổi object ID sang file của tenant/user khác | Trả từ chối; ID không thay thế quyền truy cập. |
| Download | Filename có quote/control và URL tải xuống hết hạn | Header hợp lệ; không lộ path; chỉ người có quyền tải được. |
| Storage permissions | Người dùng hoặc process không tin cậy cố tạo file/symlink trong root | Quyền hệ thống ngăn sửa cấu trúc storage. |
| Logging/rendering | Filename chứa newline, bidi control hoặc markup | Log không bị chia dòng; UI hiển thị như văn bản. |

Test containment cần chạy trên đúng hệ điều hành và filesystem triển khai. Hành vi path của Windows và Unix-like khác nhau; test trên một môi trường không chứng minh môi trường còn lại an toàn. Với TOCTOU, cần test bằng API/fixture filesystem phù hợp và review quyền trên thư mục cha, không chỉ unit test hàm path.resolve.

## 13. Checklist thiết kế và review

1. Original filename có được lưu riêng như metadata và không dùng làm storage path không?
2. Storage key có được server tạo ngẫu nhiên hoặc từ ID nội bộ không thể bị client chọn không?
3. Storage root có cố định, riêng tư và chỉ service cần thiết được ghi không?
4. Upload có giới hạn byte, timeout, quota và concurrency ngay trong lúc stream không?
5. Có xác minh format thực tế, scan/quarantine và tách vùng chưa tin cậy khỏi vùng accepted không?
6. Nếu nhận relative path, có parse/decode đúng một lần, từ chối absolute/dot/separator và kiểm tra containment không?
7. Symlink, junction, hardlink, reparse point và TOCTOU có được xử lý theo OS không?
8. Archive extraction có giới hạn entry/bytes và ngăn Zip Slip không?
9. Download/delete/rename có dùng object ID, metadata mapping và authorization trên từng object không?
10. Content-Disposition, HTML, log và shell có dùng xử lý riêng theo sink không?
11. Lỗi có tránh tiết lộ absolute path, bucket name và thông tin nội bộ không?
12. Regression test có chạy trên filesystem và proxy/storage stack giống production không?

Tên tệp do người dùng cung cấp là thông tin hiển thị, không phải chỉ dẫn cho filesystem. Hãy tạo storage key do server kiểm soát, lưu mapping metadata, giữ storage root riêng và kiểm tra quyền trên từng object. Nếu buộc phải xử lý relative path, phải kiểm tra đường dẫn canonical và cả symlink/race theo hệ điều hành; với archive, áp dụng cùng nguyên tắc cho từng entry. Thiết kế này ngăn filename độc hại trở thành đường dẫn truy cập hoặc ghi đè tài nguyên ngoài phạm vi được phép.
