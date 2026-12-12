# Path normalization và separator khác hệ điều hành

Trong module `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, canonicalization đường dẫn là bước đưa một đường dẫn về cách biểu diễn được xác định trước, để việc kiểm tra và sử dụng cùng nói về một tài nguyên. Đây là yêu cầu quan trọng khi ứng dụng nhận tên tệp, đường dẫn tương đối, URL path hoặc entry trong archive từ nguồn không tin cậy. Một chuỗi nhìn có vẻ nằm trong thư mục được phép vẫn có thể được hệ điều hành diễn giải thành đường dẫn khác do dấu phân cách, thành phần `.`/`..`, drive prefix, UNC path, encoding hoặc symbolic link.

Khác biệt giữa hệ điều hành làm vấn đề phức tạp hơn. POSIX thường dùng `/` làm separator và cho phép `\\` là ký tự tên tệp; Windows thường chấp nhận cả `/` lẫn `\\` trong nhiều API đường dẫn, có drive letter, UNC path, device namespace và quy tắc riêng về tên thiết bị. Nếu một tầng kiểm tra theo quy tắc của hệ điều hành này nhưng tầng sau mở file theo quy tắc của hệ điều hành khác, kiểm tra có thể bị vượt qua.

Mục tiêu của bài học là xây dựng quy trình nhận đường dẫn an toàn: xác định ngữ nghĩa đầu vào, parse theo đúng nền tảng/hợp đồng, chuẩn hóa nhất quán, kiểm tra đường dẫn nằm trong root được phép và mở tài nguyên theo cách giảm rủi ro symbolic link hoặc TOCTOU. Không nên xem path normalization là thao tác thay thế authorization, kiểm soát quyền file hoặc giới hạn loại nội dung.

## 1. Đường dẫn là cấu trúc, không chỉ là chuỗi

Một đường dẫn thường gồm các thành phần có ý nghĩa riêng:

- **Root:** điểm bắt đầu của không gian đường dẫn, ví dụ `/`, `C:\\` hoặc một share UNC.
- **Volume/drive:** thiết bị hoặc volume mà đường dẫn thuộc về, ví dụ `C:` trên Windows.
- **Separator:** ký tự phân tách các thành phần, thường là `/` trên POSIX và `\\` trên Windows.
- **Path components:** tên thư mục/tệp, có thể chứa thành phần đặc biệt `.` và `..`.
- **Metadata của filesystem:** symbolic link, junction, reparse point, case sensitivity, Unicode handling và quyền truy cập.

Vì vậy, không nên bảo vệ đường dẫn bằng cách chỉ tìm chuỗi con `../`, thay dấu `\\` bằng `/` trong mọi trường hợp hoặc so sánh chuỗi thô. Cần dùng parser và API đường dẫn của nền tảng để thao tác với từng thành phần.

## 2. Separator và semantics khác nhau giữa POSIX và Windows

| Đặc điểm | POSIX (ví dụ Linux) | Windows |
|---|---|---|
| Separator thông dụng | `/` | `\\`; nhiều API cũng nhận `/` |
| Backslash trong tên tệp | Thường là ký tự hợp lệ trong tên | Được dùng làm separator trong đường dẫn thông thường |
| Absolute path | Bắt đầu bằng `/` | Có thể là `C:\\folder\\file`, UNC hoặc namespace đặc biệt |
| Drive/volume | Không có drive letter theo kiểu Windows | Có drive letter như `C:`; `C:folder` là đường dẫn tương đối theo drive hiện hành |
| UNC/network path | Không có cú pháp UNC phổ quát ở lớp filesystem | Có dạng `\\\\server\\share\\...` |
| Case sensitivity | Thường phân biệt chữ hoa/thường, nhưng phụ thuộc filesystem/mount | Thường không phân biệt trên volume thông dụng, nhưng có thể cấu hình case-sensitive theo thư mục |
| Tên đặc biệt | Chủ yếu là `/` và NUL bị cấm trong component | Có reserved device names, dấu `:` có ý nghĩa đặc biệt, quy tắc trailing dot/space và namespace riêng |

Ví dụ về các biểu diễn cần nhận diện khi ứng dụng xử lý đường dẫn Windows:

```text
C:\\data\\reports\\annual.pdf       absolute path trên drive C:
C:reports\\annual.pdf              relative path theo current directory của drive C:
\\reports\\annual.pdf               rooted path trên drive hiện hành
\\\\fileserver\\share\\report.pdf   UNC network path
\\\\?\\C:\\data\\report.pdf           extended-length/device namespace
```

Các dạng này không tương đương nhau. Đặc biệt, `C:folder\\file` không giống `C:\\folder\\file`: dạng đầu phụ thuộc thư mục hiện hành của drive C. Một ứng dụng nhận đầu vào là đường dẫn tương đối nên từ chối drive-relative, absolute, UNC và device path nếu chức năng không có lý do rõ ràng để hỗ trợ chúng.

Trên POSIX, `\\` thường không phải separator của filesystem. Một kiểm tra chỉ loại `../` có thể không nhận ra chuỗi chứa backslash khi dữ liệu sau đó được chuyển sang Windows. Nếu ứng dụng cần định dạng đường dẫn có thể di chuyển giữa hệ điều hành, hãy định nghĩa một cú pháp logic riêng, ví dụ chỉ dùng `/`, rồi parse theo hợp đồng đó. Có thể từ chối `\\` ngay tại boundary để tránh một tầng hiểu nó là ký tự tên tệp còn tầng khác hiểu nó là separator.

## 3. Những dạng biểu diễn cần xem xét

### Thành phần `.` và `..`

`.` đại diện thư mục hiện tại; `..` đại diện thư mục cha trong nhiều hệ thống đường dẫn. Nếu nối trực tiếp input vào thư mục gốc, thành phần `..` có thể làm đường dẫn thoát khỏi vùng được phép. Kiểm tra substring không đủ vì các thành phần có thể được mã hóa, lặp separator hoặc chuẩn hóa ở một tầng khác.

Phải parse thành path components, chuẩn hóa các thành phần theo API của nền tảng, rồi xác minh kết quả vẫn nằm trong thư mục gốc được phép. Đừng dùng kiểm tra chuỗi kiểu `candidate.startsWith(rootString)` vì `/srv/app-data-evil/file` cũng có thể bắt đầu bằng `/srv/app-data` dù nó là thư mục ngang hàng, không phải con của root.

### Slash, backslash và separator lặp

Một số API Windows chấp nhận cả `/` và `\\`; một số thành phần ứng dụng hoặc thư viện chỉ chuẩn hóa một loại separator. Separator lặp, separator ở đầu chuỗi và separator cuối có thể làm thay đổi ý nghĩa. Ứng dụng cần một chính sách rõ: chỉ nhận relative path theo định dạng nào, có cho phép separator lặp hay không, và có chuẩn hóa chúng trước khi kiểm tra hay từ chối.

Nếu một request được parse ở Linux nhưng file được xử lý trên Windows worker, cần thống nhất cú pháp path ở giao thức. Cách an toàn thường là gửi một object ID hoặc key logic do server tạo, thay vì gửi đường dẫn native của một hệ điều hành.

### Absolute path, drive prefix và UNC

Khi chức năng chỉ cần chọn tệp bên trong một thư mục gốc, đầu vào nên là đường dẫn tương đối. Từ chối absolute path, drive prefix, drive-relative path, UNC path và device namespace. Không tự ghép root vào trước một absolute path rồi giả định kết quả nằm trong root; một số API sẽ bỏ qua phần root đã ghép khi thành phần sau là absolute.

### Tên thiết bị, alternate data stream và tên đặc biệt trên Windows

Windows có tên thiết bị được dành riêng như `CON`, `PRN`, `AUX`, `NUL`, `COM1` và `LPT1` (cùng một số biến thể). Dấu `:` có thể biểu diễn alternate data stream; tên kết thúc bằng dấu chấm hoặc khoảng trắng có thể được chuẩn hóa khác nhau tùy API. Nếu ứng dụng cần tên portable hoặc lưu tệp do người dùng cung cấp, hãy dùng tên do server sinh thay vì cố gắng chấp nhận toàn bộ namespace tên tệp của Windows.

Một allowlist phần mở rộng không giải quyết các semantics này. Tên tệp cần được xử lý như metadata không tin cậy; định dạng thực tế phải được xác minh bằng parser/chữ ký phù hợp và file phải được lưu ở vùng không thực thi.

### Case sensitivity và Unicode

Không giả định rằng `Report.txt` và `report.txt` luôn là cùng một file hoặc luôn là hai file khác nhau. POSIX thường phân biệt case, Windows thường không phân biệt ở volume phổ biến, nhưng cấu hình có thể thay đổi. Unicode cũng có thể biểu diễn một ký tự bằng dạng dựng sẵn hoặc dạng ký tự nền kết hợp; filesystem và thư viện có thể xử lý khác nhau.

Không tự lowercase hoặc Unicode-normalize mọi path một cách tùy tiện. Việc này có thể làm hai tên hợp lệ trở thành trùng nhau hoặc khiến kiểm tra và truy cập không thống nhất. Nếu ứng dụng cần tên portable, hãy định nghĩa chính sách rõ cho case và Unicode ở lớp tên logic, từ chối xung đột sau canonicalization và dùng key do server quản lý cho tài nguyên lưu trữ.

## 4. URL encoding và path separator

Đường dẫn URL và đường dẫn filesystem là hai ngữ cảnh khác nhau. URL có percent-encoding; filesystem có separator và quy tắc tên riêng. Một tầng có thể giải mã `%2F` hoặc `%5C`, trong khi tầng khác coi chuỗi đó là dữ liệu nguyên văn. Nếu ứng dụng kiểm tra trước khi decode nhưng sử dụng sau khi decode, dữ liệu có thể đổi cấu trúc sau bước kiểm tra.

Quy tắc thực hành:

1. Parse URL bằng thư viện URL/framework, không tự tách chuỗi bằng `split('/')` trước khi xử lý encoding.
2. Xác định chính xác tầng nào decode percent-encoding và chỉ decode theo đúng giao thức một lần.
3. Nếu encoded separator có thể làm router, proxy và ứng dụng hiểu khác nhau, từ chối chúng hoặc cấu hình các tầng xử lý nhất quán.
4. Sau khi lấy giá trị path theo hợp đồng, parse nó thành path components; không nối raw URL path vào filesystem path.
5. Dùng ID/key nội bộ để ánh xạ tài nguyên thay vì biến URL path do người dùng kiểm soát thành đường dẫn vật lý.

Ví dụ, endpoint `/download/{fileId}` nên nhận một `fileId` có định dạng xác định rồi tra metadata do server quản lý để lấy object key. Thiết kế này tránh việc người dùng điều khiển trực tiếp thư mục và tên file trên máy chủ.

## 5. Quy trình chuẩn hóa và xác minh đường dẫn

Với chức năng thật sự cần nhận relative path, có thể áp dụng quy trình sau:

1. **Xác định hợp đồng:** chỉ nhận relative path theo cú pháp được công bố; xác định separator, encoding, Unicode và quy tắc case.
2. **Parse theo đúng ngữ cảnh:** dùng path parser của nền tảng hoặc parser của định dạng logic đã chọn; không tự đoán semantics.
3. **Từ chối root và namespace không hỗ trợ:** absolute path, drive-relative, UNC, device namespace, prefix đặc biệt và component rỗng bất thường.
4. **Canonicalize:** xử lý `.`/`..`, separator và các thành phần theo API path; decode đúng một lần ở tầng giao thức trước khi kiểm tra.
5. **Resolve dưới root tin cậy:** kết hợp với root cố định do server cấu hình, chuẩn hóa thành đường dẫn tuyệt đối và kiểm tra quan hệ theo component.
6. **Xử lý symbolic link/reparse point:** xác minh đích thực tế của file và các thư mục cha vẫn nằm trong vùng cho phép; cân nhắc thao tác qua directory handle an toàn để tránh thay đổi giữa kiểm tra và mở.
7. **Kiểm tra quyền và loại nội dung:** xác minh caller có quyền với tài nguyên, giới hạn loại file/kích thước và dùng parser an toàn nếu cần xử lý nội dung.
8. **Mở và sử dụng:** dùng API file system an toàn với quyền tối thiểu; không quay lại mở bằng raw input sau khi đã kiểm tra một path khác.

Quy tắc quan trọng là kiểm tra đúng đối tượng mà ứng dụng sẽ mở. Nếu chỉ kiểm tra một chuỗi đã chuẩn hóa nhưng sau đó dùng một đường dẫn khác, toàn bộ kiểm soát mất hiệu lực.

## 6. Không dùng string prefix để xác minh containment

Giả sử thư mục gốc là `/srv/app/data`. Kiểm tra chuỗi `candidate.startsWith("/srv/app/data")` có thể chấp nhận `/srv/app/data-backup/secret.txt`. Tương tự trên Windows, việc so sánh chuỗi có thể bỏ qua drive, case semantics hoặc ranh giới component.

Hãy dùng path API có phép so sánh theo component. Ví dụ Java minh họa kiểm tra lexical containment cho một path tương đối:

```java
Path root = configuredRoot.toRealPath();
Path supplied = Paths.get(userRelativePath);

if (supplied.isAbsolute() || supplied.getRoot() != null) {
    throw new InvalidPathException(userRelativePath, "Absolute path is not allowed");
}

Path candidate = root.resolve(supplied).normalize();
if (candidate.equals(root) || !candidate.startsWith(root)) {
    throw new SecurityException("Path escapes the allowed directory");
}
```

`Path.startsWith(Path)` so sánh các thành phần path thay vì prefix ký tự. Ví dụ trên chỉ minh họa containment sau normalize; nó chưa giải quyết symbolic link, junction/reparse point, file chưa tồn tại hoặc race condition. Không dùng đoạn code này như bảo đảm đầy đủ khi mở file trong thư mục có thể bị người khác sửa đổi.

Nếu file đã tồn tại, có thể lấy đường dẫn thực tế bằng `toRealPath()` rồi xác minh nó vẫn nằm dưới real root. Tuy nhiên, giữa lúc kiểm tra và lúc mở file, một thành phần đường dẫn có thể bị thay đổi. Với thư mục có quyền ghi từ tác nhân không tin cậy, cần cơ chế mở tương đối từ directory handle an toàn, không theo symbolic link/reparse point ngoài ý muốn, hoặc cách ly vùng lưu trữ để không có tác nhân khác thay đổi cấu trúc trong khoảng thời gian đó. Cơ chế cụ thể phụ thuộc hệ điều hành và runtime.

## 7. Symbolic link, junction và TOCTOU

Normalize xử lý cấu trúc lexical như `.` và `..`; nó không tự đi theo filesystem để giải quyết symbolic link. Một path có vẻ nằm dưới root có thể trỏ qua symbolic link sang một thư mục bên ngoài. Trên Windows, junction và các reparse point cũng có thể chuyển hướng đường dẫn.

Ví dụ về rủi ro:

1. Ứng dụng xác minh `root/uploads/report.pdf` nằm trong root.
2. Một tác nhân có quyền sửa thư mục thay symbolic link hoặc reparse point trong đường dẫn.
3. Ứng dụng mở cùng tên path sau đó và hệ điều hành đi tới một đích khác.

Đây là TOCTOU (time-of-check to time-of-use): đối tượng được kiểm tra không còn là đối tượng được sử dụng. Các biện pháp giảm thiểu gồm:

- Không cho người dùng hoặc tiến trình không tin cậy tạo/sửa thư mục cha trong vùng lưu trữ nhạy cảm.
- Dùng thư mục riêng, quyền tối thiểu và ownership do server quản lý.
- Kiểm tra real path và loại symbolic link/reparse point theo chính sách.
- Ưu tiên API mở file tương đối từ directory handle đã mở an toàn, với tùy chọn không theo symlink khi nền tảng hỗ trợ.
- Giữ handle tới đối tượng đã mở và thao tác qua handle thay vì kiểm tra tên rồi mở lại bằng chuỗi.
- Khi tạo file mới, dùng chế độ tạo độc quyền/không ghi đè và tên ngẫu nhiên do server sinh.

Không dựa vào một lần `exists()` hoặc `isSymbolicLink()` trước thao tác mở để bảo đảm an toàn trong môi trường có thể thay đổi đồng thời. Cần xem xét cả quyền sửa thư mục, reparse point và khả năng race trên filesystem thực tế.

## 8. Archive extraction và Zip Slip

Archive entry thường chứa tên đường dẫn do bên tạo archive kiểm soát. Nếu extractor nối tên entry vào thư mục đích mà không xác minh, entry có thể thoát khỏi thư mục giải nén. Nhóm lỗi này thường được gọi là Zip Slip; cùng nguyên tắc áp dụng cho các định dạng archive khác.

Quy trình giải nén an toàn:

- Parse archive bằng thư viện được duy trì và giới hạn số entry, kích thước từng entry, tổng bytes sau giải nén, tỷ lệ nén và độ sâu archive.
- Xác định rõ archive format và separator được thư viện sử dụng; từ chối absolute path, drive prefix, UNC/device prefix và component `..`.
- Chuẩn hóa entry thành path dưới một extraction root cố định; kiểm tra containment theo component sau khi chuẩn hóa.
- Không cho entry tạo symbolic link, hard link hoặc reparse point nếu chức năng không cần; nếu có hỗ trợ, phải xác minh đích link nằm trong root và kiểm soát thứ tự tạo.
- Tạo thư mục và file với quyền tối thiểu, không ghi đè file hiện có ngoài chính sách.
- Ghi ra vùng cách ly; chỉ công bố kết quả sau khi toàn bộ archive được xử lý thành công và kiểm tra xong.
- Xóa dữ liệu tạm khi thất bại và ghi log mã lỗi, không ghi toàn bộ nội dung file.

Mẫu kiểm tra logic (pseudocode):

```text
for each entry in archive:
    reject if entry name is absolute, drive-qualified, UNC or device path
    reject if entry contains unsupported separator or invalid component

    relative = parse_and_normalize_archive_path(entry.name)
    reject if relative contains a parent traversal component

    target = extraction_root.resolve(relative).normalize()
    reject unless target is a descendant of extraction_root

    create parent directories under controlled extraction root
    create output file without following unexpected links or overwriting
    stream entry bytes while enforcing per-entry and total extraction limits
```

Pseudocode cần được hiện thực bằng API archive và filesystem có khả năng chống race phù hợp với runtime. Kiểm tra `..` bằng substring hoặc chỉ kiểm tra tên sau khi ghép chuỗi không đủ. Cần tính đến separator khác nhau và link entry trong archive.

## 9. Thiết kế tên file và key lưu trữ

Nếu sản phẩm chỉ cần lưu và tải lại tệp, cách an toàn và đơn giản hơn là không dùng tên file người dùng làm đường dẫn vật lý. Sinh một object ID hoặc storage key ngẫu nhiên do server quản lý; lưu tên gốc như metadata đã giới hạn và encode khi hiển thị.

Ví dụ mô hình:

```text
User upload
    |
    v
Validate metadata and inspect file content
    |
    v
Generate server-owned object ID
    |
    v
Store bytes under private storage root / object ID
    |
    v
Database maps object ID -> owner, tenant, original display name, media type
    |
    v
Download endpoint authorizes object ID and streams stored object
```

Tên gốc có thể chứa separator, ký tự điều khiển, tên thiết bị hoặc nội dung gây hiểu nhầm trong log/UI. Khi cần hiển thị, xem nó là văn bản không tin cậy: giới hạn độ dài, loại bỏ ký tự điều khiển theo chính sách, encode theo ngữ cảnh và không dùng nó làm path. Tên file lưu trữ nên do server sinh.

## 10. Các lỗi triển khai thường gặp

- Dùng `replace("../", "")` hoặc regex đơn giản để lọc path traversal.
- Chỉ nhận diện `/` nhưng bỏ qua `\\` trong môi trường Windows hoặc trong luồng được chuyển sang Windows worker.
- Kiểm tra path trên một hệ điều hành rồi mở trên hệ điều hành khác mà không có hợp đồng separator chung.
- Ghép root và raw input bằng chuỗi; không parse absolute path, drive-relative path, UNC hoặc device namespace.
- Dùng `startsWith` trên chuỗi thay vì path-aware component comparison.
- Kiểm tra lexical normalize nhưng bỏ qua symbolic link, junction, reparse point và TOCTOU.
- Decode URL nhiều lần hoặc kiểm tra trước decode nhưng sử dụng sau decode.
- Tin tên entry archive, phần mở rộng hoặc MIME header do người gửi cung cấp.
- Lưu file upload bằng tên gốc trong web root hoặc thư mục có quyền thực thi.
- Kiểm tra một path nhưng sau đó mở lại bằng raw input, tạo ra khác biệt giữa đối tượng được kiểm tra và đối tượng được dùng.

## 11. Kiểm thử path normalization xuyên nền tảng

Kiểm thử nên chạy trên đúng các hệ điều hành và filesystem mà ứng dụng hỗ trợ. Một test chỉ chạy trên Linux không chứng minh đường dẫn sẽ được diễn giải giống nhau trên Windows.

Các nhóm test cần có:

1. **Separator:** `/`, `\\`, separator lặp, separator cuối, separator ở đầu và tên chứa separator không hỗ trợ theo hợp đồng.
2. **Traversal:** component `.`/`..`, nhiều cấp cha, component đã percent-decode và biến thể encoding theo giao thức.
3. **Root/volume:** POSIX absolute path, Windows drive absolute, drive-relative, rooted path, UNC và device namespace.
4. **Windows names:** reserved device names, colon/alternate data stream, trailing dot/space và biến thể case.
5. **Unicode:** NFC/NFD, ký tự tương tự về hình dạng, ký tự điều khiển và encoding không hợp lệ.
6. **Containment:** thư mục có prefix giống root nhưng không phải descendant; path bằng root; path là descendant hợp lệ.
7. **Filesystem links:** symbolic link, junction, reparse point, hard link nếu nền tảng hỗ trợ và thay đổi thư mục đồng thời.
8. **Archive:** entry absolute, traversal, separator khác hệ điều hành, link entry, entry trùng tên và vượt giới hạn giải nén.
9. **Race và quyền:** thay đổi path giữa kiểm tra/mở, file đã tồn tại, tạo độc quyền, quyền thư mục và cleanup sau lỗi.
10. **Portability:** chạy cùng bộ test trên từng hệ điều hành được hỗ trợ và so sánh kết quả với hợp đồng path logic đã định nghĩa.

Test cần xác nhận cả kết quả chấp nhận và từ chối, cũng như đường dẫn thực tế được mở. Với lỗi bảo mật, chỉ kiểm tra hàm normalize trả về chuỗi mong muốn là chưa đủ; cần test filesystem integration trong sandbox để xác minh containment và hành vi link.

## 12. Checklist thiết kế

- [ ] Đã xác định đường dẫn đầu vào là URL path, logical path, native path hay archive entry.
- [ ] Hợp đồng quy định rõ separator, encoding, Unicode, case sensitivity và cách xử lý khoảng trắng.
- [ ] Chỉ nhận relative path nếu chức năng không cần absolute path; từ chối drive-relative, UNC và device namespace.
- [ ] Parse bằng path API phù hợp; không lọc `../` bằng substring hoặc regex.
- [ ] Decode đúng một lần ở tầng giao thức; kiểm tra trên cùng biểu diễn sẽ được sử dụng.
- [ ] Normalize và xác minh containment theo component dưới root cố định do server quản lý.
- [ ] Không dùng string prefix để kiểm tra descendant.
- [ ] Có chính sách với symbolic link, junction, reparse point, hard link và TOCTOU.
- [ ] File upload dùng storage key do server sinh; tên gốc chỉ là metadata hiển thị.
- [ ] Archive extraction có giới hạn tài nguyên, containment check và chính sách link/overwrite rõ ràng.
- [ ] Quyền truy cập tài nguyên được kiểm tra độc lập với path validation.
- [ ] Có test trên mọi OS/filesystem hỗ trợ, gồm separator, volume, Unicode, links, archive và race.

Path normalization an toàn đòi hỏi ứng dụng hiểu đúng ngữ nghĩa của hệ điều hành nơi tài nguyên được mở. Hãy xác định một hợp đồng đường dẫn rõ ràng, parse thành component bằng API phù hợp, chuẩn hóa trước khi kiểm tra, xác minh descendant theo cấu trúc path và xử lý symbolic link/TOCTOU theo khả năng của filesystem. Với file upload và download, object ID cùng storage key do server quản lý thường giảm đáng kể rủi ro so với việc để người dùng điều khiển đường dẫn vật lý.
