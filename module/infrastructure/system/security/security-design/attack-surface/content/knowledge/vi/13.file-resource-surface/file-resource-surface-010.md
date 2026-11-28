# Path-based resource lookup: tra cứu tài nguyên bằng đường dẫn

**Path-based resource lookup** là cách ứng dụng xác định và mở một tài nguyên dựa trên đường dẫn hoặc khóa có cấu trúc phân cấp. Tài nguyên có thể là tệp trên máy chủ, tài liệu trong kho lưu trữ, đối tượng trong object storage, nội dung trong package hoặc một mục được định tuyến qua URL. Ứng dụng nhận một định danh từ request hay dữ liệu nội bộ, chuyển nó thành vị trí lưu trữ, kiểm tra quyền rồi đọc, ghi, tải xuống hoặc xử lý tài nguyên.

Đường dẫn thường trông giống dữ liệu định vị đơn giản, nhưng nó có thể ảnh hưởng trực tiếp đến tài nguyên mà tiến trình truy cập. Nếu ứng dụng ghép đường dẫn từ dữ liệu không tin cậy, chuẩn hóa không nhất quán hoặc kiểm tra quyền trước khi xác định tài nguyên thực tế, caller có thể truy cập ngoài phạm vi dự kiến. Những lỗi thường gặp gồm path traversal, symlink escape, truy cập chéo tenant, path confusion giữa proxy và backend, race condition khi kiểm tra rồi mở tệp và archive extraction traversal.

Trong quản lý bề mặt tấn công, cần kiểm kê cả **điểm nhận đường dẫn**, **thành phần phân giải đường dẫn**, **kho tài nguyên**, **quyết định phân quyền** và **API thực sự mở tài nguyên**. Mục tiêu là bảo đảm mỗi yêu cầu chỉ truy cập đúng tài nguyên mà principal được phép sử dụng, nằm trong vùng lưu trữ dự kiến và được xử lý nhất quán trên mọi lớp của hệ thống.

## Path-based lookup hoạt động như thế nào?

Một luồng tra cứu điển hình gồm các bước:

1. Client gửi resource ID, tên tệp, path segment hoặc khóa đối tượng.
2. Ứng dụng xác thực request và xác định principal, tenant cùng mục đích truy cập.
3. Ứng dụng ánh xạ định danh sang tài nguyên hoặc xây dựng đường dẫn.
4. Hệ thống chuẩn hóa và phân giải đường dẫn theo quy tắc của nền tảng.
5. Ứng dụng kiểm tra tài nguyên thực tế, trạng thái và quyền truy cập.
6. Thành phần lưu trữ mở tài nguyên bằng API phù hợp.
7. Ứng dụng trả nội dung hoặc thực hiện thao tác được phép, đồng thời ghi audit phù hợp.

~~~mermaid
flowchart LR
    CLIENT[Client / API request] --> IDENTIFIER[Resource ID hoặc path]
    IDENTIFIER --> ROUTE[Controller / service]
    ROUTE --> RESOLVE[Lookup và canonicalization]
    RESOLVE --> RESOURCE[Resolved resource]
    PRINCIPAL[Principal / tenant] --> AUTHZ[Authorization]
    RESOURCE --> AUTHZ
    AUTHZ -->|Allowed| OPEN[Open qua storage API]
    AUTHZ -->|Denied| REJECT[Reject]
    OPEN --> DATA[(File system / object store)]
    OPEN --> RESPONSE[Response / operation]
    AUDIT[Audit và monitoring] -. theo dõi .-> AUTHZ
~~~

Điểm quan trọng là quyền phải gắn với tài nguyên đã được xác định, không chỉ gắn với chuỗi path mà client gửi. Một đường dẫn có thể trỏ đến tài nguyên khác sau khi xử lý dấu chấm, separator, symlink, mount point hoặc quy tắc của filesystem. Tương tự, một object key trong cloud storage có thể trông giống đường dẫn nhưng không nhất thiết tuân theo quy tắc của filesystem.

## Những loại đường dẫn cần phân biệt

Không phải mọi giá trị có dấu gạch chéo đều là cùng một loại định danh. Cần xác định chính xác ngữ nghĩa trước khi kiểm tra hoặc chuẩn hóa.

| Loại | Ví dụ | Quy tắc cần hiểu |
|---|---|---|
| Filesystem path | Đường dẫn đến file hoặc thư mục trên máy chủ | Separator, root, drive, symlink, mount và quyền filesystem |
| URL path | Đường dẫn trong request HTTP | Percent-encoding, routing, decoding và chuẩn hóa của proxy/framework |
| Object storage key | Khóa phân cấp trong bucket | Quy tắc key của nhà cung cấp; dấu slash có thể chỉ là ký tự trong key |
| Archive entry path | Tên mục bên trong ZIP/TAR | Đường dẫn đích sau giải nén, separator và liên kết symbolic/hard link |
| Package/resource path | Tài nguyên bên trong package hoặc classpath | Namespace, package boundary và API loader |
| Database-backed locator | Mã tài nguyên được ánh xạ tới storage path | Tenant, owner, trạng thái và mapping do server quản lý |

Không áp dụng máy móc quy tắc filesystem cho object storage key hoặc URL path. Ví dụ, chuẩn hóa một object key như thể nó là đường dẫn Linux có thể làm thay đổi định danh hợp lệ; ngược lại, coi URL path là chuỗi bình thường có thể bỏ sót percent-encoding hoặc việc proxy đã giải mã trước backend.

Thiết kế nên ưu tiên resource ID ổn định do server cấp, sau đó tra cứu mapping trong hệ thống có kiểm soát. Nếu nghiệp vụ bắt buộc nhận path, cần xác định loại path, nền tảng, root được phép và quy tắc phân giải cụ thể.

## Path traversal và các biến thể

**Path traversal** xảy ra khi dữ liệu đầu vào làm cho ứng dụng truy cập một vị trí nằm ngoài thư mục hoặc phạm vi tài nguyên dự kiến. Nguyên nhân phổ biến là ứng dụng nối chuỗi đường dẫn và tin rằng tên tệp do client cung cấp luôn nằm trong thư mục gốc.

Các dạng cần xem xét:

- **Parent-directory traversal:** thành phần đường dẫn điều hướng lên thư mục cha thay vì ở trong root được phép.
- **Absolute path injection:** dữ liệu được diễn giải như đường dẫn tuyệt đối và bỏ qua thư mục gốc mà ứng dụng dự định dùng.
- **Separator confusion:** slash, backslash hoặc separator đặc thù nền tảng được xử lý khác nhau giữa các lớp.
- **Encoded traversal:** separator hoặc thành phần đường dẫn được mã hóa URL rồi giải mã ở một hay nhiều lớp.
- **Double decoding:** proxy, framework và ứng dụng giải mã lặp khiến giá trị thay đổi sau bước validation.
- **Prefix confusion:** kiểm tra chuỗi bằng prefix khiến một thư mục có tên gần giống root bị coi nhầm là con của root.
- **Alternate path syntax:** drive prefix, UNC path, device path hoặc cú pháp đặc thù hệ điều hành.
- **Archive traversal:** tên entry trong archive thoát khỏi thư mục đích khi giải nén.

Không nên dựa vào danh sách ký tự cấm hoặc chỉ tìm một chuỗi cụ thể như hai dấu chấm. Cách đó có thể bỏ sót encoding, separator khác, Unicode, đường dẫn tuyệt đối hoặc cách filesystem diễn giải. Kiểm soát phải dựa trên phân giải đường dẫn theo đúng nền tảng và xác minh vị trí cuối cùng nằm trong vùng được phép.

## Canonicalization: chuẩn hóa và phân giải đường dẫn

Canonicalization là quá trình đưa các biểu diễn đường dẫn khác nhau về dạng được nền tảng hiểu một cách nhất quán. Mục tiêu là xác định tài nguyên thực tế mà hệ thống sẽ truy cập. Các thao tác thường liên quan:

- Giải mã URL theo đúng một lần ở ranh giới được xác định.
- Chuẩn hóa separator theo nền tảng hoặc theo định dạng path được ứng dụng quy định.
- Loại bỏ thành phần đường dẫn dư thừa theo quy tắc chuẩn của filesystem.
- Phân giải đường dẫn tương đối dựa trên root hoặc working directory cố định.
- Xử lý symlink và xác định đường dẫn đích thực tế.
- Xác minh đường dẫn sau phân giải vẫn nằm trong root được phép.
- Mở tài nguyên theo cách giảm rủi ro thay đổi đường dẫn giữa lúc kiểm tra và lúc sử dụng.

### So sánh đường dẫn đúng cách

Không nên kiểm tra containment bằng so sánh chuỗi đơn giản. Ví dụ, nếu root là thư mục /srv/app/data, phép kiểm tra chuỗi bắt đầu bằng /srv/app/data có thể nhầm một thư mục anh em có tên /srv/app/data-old là thư mục con hợp lệ. Cần dùng API path-aware để so sánh quan hệ thành phần đường dẫn sau khi chuẩn hóa hoặc phân giải.

### Thứ tự xử lý

Quy trình phải nhất quán giữa proxy, router, middleware và filesystem:

1. Xác định lớp nào chịu trách nhiệm giải mã request path.
2. Chỉ giải mã theo hợp đồng một lần; tránh giải mã lại ở lớp sau.
3. Chuyển sang kiểu path của thư viện hoặc nền tảng thay vì thao tác chuỗi thủ công.
4. Phân giải dựa trên root cố định do server cấu hình.
5. Kiểm tra containment trên đường dẫn đã phân giải.
6. Kiểm tra loại tài nguyên và quyền truy cập.
7. Mở tài nguyên bằng API phù hợp, hạn chế khả năng bị thay đổi giữa check và use.

Canonicalization không thay thế authorization. Một path hoàn toàn nằm trong root vẫn có thể trỏ đến tài liệu thuộc tenant khác hoặc tài nguyên mà caller không có quyền.

## Symlink, hard link và mount point

Đường dẫn nhìn bề ngoài có thể nằm trong thư mục cho phép nhưng dẫn đến vị trí khác thông qua liên kết filesystem.

- **Symbolic link (symlink):** một entry trỏ đến đường dẫn khác. Symlink nằm trong thư mục upload có thể dẫn ra ngoài root nếu ứng dụng theo liên kết mà không kiểm soát.
- **Hard link:** nhiều directory entry có thể tham chiếu đến cùng một inode trên filesystem hỗ trợ hard link. Kiểm tra tên path không nhất thiết phản ánh toàn bộ quan hệ dữ liệu.
- **Mount point:** thư mục con có thể là điểm gắn một filesystem hoặc volume khác. Nếu yêu cầu phải giới hạn trong một volume, chỉ kiểm tra chuỗi path là chưa đủ.
- **Reparse point trên Windows:** một số cơ chế filesystem có thể chuyển hướng truy cập tương tự liên kết hoặc mount; cần dùng API phù hợp với nền tảng.

Khi tài nguyên hoặc thư mục có thể bị người dùng khác sửa đồng thời, kiểm tra resolve rồi mở theo path có thể bị race: kẻ khác thay symlink hoặc directory entry sau bước kiểm tra nhưng trước bước open. Đây là dạng **time-of-check to time-of-use (TOCTOU)**.

Biện pháp:

- Không cho người dùng không tin cậy tạo symlink hoặc thay đổi thư mục chứa tài nguyên nhạy cảm.
- Dùng thư mục lưu trữ riêng, quyền sở hữu và permission chặt chẽ.
- Với hệ điều hành hỗ trợ, dùng API mở tương đối từ directory handle đã tin cậy, không theo symlink hoặc cơ chế tương đương.
- Trên Linux, cân nhắc API như openat2 với các cờ giới hạn phân giải dưới thư mục gốc khi nền tảng và runtime hỗ trợ.
- Trên nền tảng khác, dùng API secure directory handle hoặc cơ chế tương đương; kiểm tra khả năng hỗ trợ thay vì giả định hành vi giống nhau.
- Giữ thư mục root và các thành phần cha không thể bị caller không tin cậy thay đổi.

Chỉ gọi resolve hoặc realpath rồi mở lại bằng tên đường dẫn không luôn loại bỏ TOCTOU nếu một tiến trình khác có thể sửa filesystem trong khoảng giữa hai thao tác.

## Khác biệt đường dẫn giữa hệ điều hành

Ứng dụng chạy trên nhiều hệ điều hành cần hiểu quy tắc đường dẫn của từng nền tảng. Một chuỗi được xem là tên file hợp lệ ở môi trường này có thể được diễn giải thành đường dẫn tuyệt đối, đường dẫn mạng hoặc cú pháp đặc biệt ở môi trường khác.

| Khía cạnh | Linux / Unix | Windows |
|---|---|---|
| Separator phổ biến | Slash | Backslash; nhiều API cũng nhận slash |
| Root | / | Drive root hoặc UNC share |
| Phân biệt hoa thường | Thường phân biệt, tùy filesystem | Thường không phân biệt, nhưng phụ thuộc filesystem và cấu hình |
| Liên kết | Symlink, hard link, mount | Reparse point, junction, symbolic link, hard link |
| Tên đặc biệt | Tên file và byte theo quy tắc filesystem | Reserved device names, trailing dot/space, alternate data streams và device path |
| Quyền | UID/GID, mode bits, ACL, mount options | ACL, token, integrity level và quyền share |

Không tự chuyển slash/backslash hoặc lowercase toàn bộ path để “chuẩn hóa” nếu chưa hiểu semantics. Thay đổi chữ hoa/thường có thể làm hai tài nguyên khác nhau trở thành cùng một tên trên filesystem phân biệt hoa thường; ngược lại, so sánh phân biệt hoa thường trên Windows có thể tạo ra kết quả không tương ứng với cách hệ điều hành mở file.

Với Windows, cần xem xét drive-relative path, UNC path, device namespace, reserved names, dấu hai chấm trong alternate data stream và hành vi chuẩn hóa của API. Với Unix-like, cần chú ý symlink, mount, quyền thực thi và thư mục có thể bị ghi. Nên dùng thư viện path của runtime và kiểm thử trên đúng hệ điều hành triển khai.

## URL decoding và sự khác biệt giữa các lớp

Đối với route như /files/{path}, request có thể đi qua CDN, WAF, reverse proxy, web server, framework router rồi mới đến ứng dụng. Mỗi lớp có thể xử lý percent-encoding, slash, backslash, dấu chấm hoặc repeated separator theo cách khác nhau.

Nếu WAF kiểm tra một biểu diễn nhưng backend phân giải biểu diễn khác, một request có thể vượt qua policy ở lớp trước và được hiểu thành path khác ở lớp sau. Vì vậy:

- Xác định chính xác lớp nào giải mã URL path.
- Không giải mã lần hai một giá trị đã được framework giải mã.
- Không tự decode một phần rồi chuyển cho thư viện tiếp tục decode.
- Đối chiếu cách WAF, proxy và backend xử lý encoded slash, backslash, dot segment và duplicate separator.
- Dùng một representation chuẩn xuyên suốt và từ chối path mơ hồ.
- Không đưa path thô vào log hoặc dashboard theo cách làm mất thông tin encoding cần cho điều tra; ghi riêng giá trị an toàn đã chuẩn hóa và metadata cần thiết.

Đối với URL, cần phân biệt path của request với filesystem path. Không nối trực tiếp URL path vào thư mục lưu trữ mà không có bước mapping và validation riêng.

## Phân quyền trên tài nguyên đã resolve

Một lỗi path lookup có thể là lỗi định vị hoặc lỗi phân quyền. Hai vấn đề cần được xử lý riêng:

- **Path containment:** tài nguyên có nằm trong vùng lưu trữ mà chức năng được phép truy cập không?
- **Authorization:** principal hiện tại có quyền thực hiện hành động trên tài nguyên cụ thể không?

Ví dụ, một API tải tài liệu dùng URL /documents/{documentId}. Server có thể resolve đúng file nằm trong thư mục tài liệu, nhưng nếu không kiểm tra tenant và owner, người dùng có thể đổi documentId để đọc tài liệu của người khác. Đây là lỗi phân quyền đối tượng (IDOR/BOLA), dù không có path traversal.

Quy trình đúng:

1. Xác thực principal và lấy tenant/role từ ngữ cảnh tin cậy.
2. Tra cứu resource ID trong repository có giới hạn tenant hoặc phạm vi phù hợp.
3. Kiểm tra quyền trên resource record và hành động cụ thể.
4. Lấy storage locator do server quản lý, không tin path tùy ý từ client.
5. Phân giải locator theo root hoặc bucket đã cấu hình.
6. Kiểm tra containment, trạng thái và loại tài nguyên.
7. Mở tài nguyên và thực hiện thao tác.
8. Ghi audit với resource ID, principal, action và kết quả.

Không dùng tên tệp, đường dẫn hoặc ID có thể đoán làm bằng chứng quyền. Không chỉ kiểm tra quyền trên thư mục cha nếu từng tài nguyên có owner, tenant hoặc phân loại dữ liệu riêng.

## Mẫu triển khai an toàn: ưu tiên resource ID

Thiết kế thường an toàn và dễ quản trị hơn khi client gửi một ID do server cấp thay vì gửi đường dẫn filesystem.

~~~python
from pathlib import Path

STORAGE_ROOT = Path("/srv/app/private-documents").resolve(strict=True)

def download_document(principal, document_id):
    # Repository giới hạn theo tenant; client không cung cấp filesystem path.
    record = repository.get_document(
        document_id=document_id,
        tenant_id=principal.tenant_id
    )
    if record is None:
        raise NotFound()

    authorization.require(principal, "document.read", record)

    # storage_name do server tạo và lưu trong record.
    candidate = (STORAGE_ROOT / record.storage_name).resolve(strict=True)
    try:
        candidate.relative_to(STORAGE_ROOT)
    except ValueError:
        raise SecurityError("Stored resource is outside the storage root")

    if not candidate.is_file():
        raise NotFound()

    return open(candidate, "rb")
~~~

Ví dụ minh họa mapping ID và containment check; ứng dụng thực tế phải xử lý thêm TOCTOU nếu thư mục có thể bị tiến trình khác thay đổi đồng thời. Tốt nhất là storage directory không cho caller sửa trực tiếp và thao tác open được thực hiện bằng cơ chế handle tương đối an toàn của nền tảng. Không lưu tên file gốc do người dùng gửi làm storage_name; dùng tên ngẫu nhiên hoặc ID do server tạo.

## Mẫu xử lý path đầu vào khi không thể tránh

Một số sản phẩm có chức năng chọn file tương đối trong một workspace, ví dụ công cụ quản lý tài liệu hoặc hệ thống build. Nếu phải nhận path, cần giới hạn nó thành path tương đối theo một root đã được cấu hình và từ chối mọi trường hợp mơ hồ.

Ví dụ Python cho bước containment cơ bản:

~~~python
from pathlib import Path

ROOT = Path("/srv/app/workspaces/team-a").resolve(strict=True)

def resolve_workspace_file(relative_name: str) -> Path:
    if not relative_name or "\x00" in relative_name:
        raise ValueError("Invalid path")

    requested = Path(relative_name)
    if requested.is_absolute():
        raise ValueError("Absolute paths are not allowed")

    resolved = (ROOT / requested).resolve(strict=True)
    try:
        resolved.relative_to(ROOT)
    except ValueError:
        raise ValueError("Path is outside the workspace")

    return resolved
~~~

Đoạn code này minh họa kiểm tra đường dẫn sau khi resolve; nó không tự giải quyết mọi khác biệt nền tảng hoặc TOCTOU. Cần kiểm soát các thư mục có thể bị sửa đồng thời, symlink, mount và quyền truy cập. Nếu không cần hỗ trợ subdirectory, allowlist tên tài nguyên hoặc ID thường đơn giản hơn nhận path tùy ý.

Với Java, có thể dùng Path API để chuẩn hóa và so sánh theo thành phần đường dẫn:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

Path root = Paths.get("/srv/app/workspaces/team-a").toRealPath();
Path requested = Paths.get(relativeName);
if (requested.isAbsolute()) {
    throw new SecurityException("Absolute path is not allowed");
}

Path candidate = root.resolve(requested).normalize();
if (!candidate.startsWith(root)) {
    throw new SecurityException("Path is outside the workspace");
}

Path realCandidate = candidate.toRealPath();
if (!realCandidate.startsWith(root)) {
    throw new SecurityException("Resolved path is outside the workspace");
}
~~~

Đây cũng là ví dụ containment cơ bản. Nếu filesystem có thể bị thay đổi đồng thời, bước kiểm tra và bước mở vẫn có thể bị race. Cân nhắc SecureDirectoryStream hoặc cơ chế secure open tương đương của nền tảng, đồng thời bảo vệ root và thư mục cha khỏi ghi trái phép.

## Object storage và resource key

Object storage thường dùng bucket/container cùng object key. Key có thể chứa dấu slash để tạo cấu trúc hiển thị, nhưng nhiều dịch vụ xem nó là chuỗi định danh chứ không phải filesystem path. Vì vậy, không tự động dùng path normalization của hệ điều hành cho object key.

Các kiểm soát cần có:

- Dùng bucket/container cố định theo ứng dụng hoặc tenant, với policy phù hợp.
- Tạo key phía server từ resource ID hoặc namespace được kiểm soát.
- Không cho client tự chọn bucket hoặc prefix tùy ý.
- Kiểm tra quyền trên object record và tenant trước khi cấp quyền đọc/ghi.
- Dùng presigned URL có thời hạn ngắn, method và object cụ thể; không tạo URL cho key do caller tự cung cấp mà chưa xác minh quyền.
- Không coi prefix như một ranh giới bảo mật nếu policy của nhà cung cấp không thực thi quyền theo prefix đó.
- Kiểm tra encoding, Unicode và phân biệt key với URL được dùng để truy cập object.
- Ghi audit cho việc cấp URL, đọc, ghi, xóa và thay đổi policy.

Nếu object key được chuyển thành filesystem path trong quá trình đồng bộ hoặc export, cần có bước mapping và kiểm tra riêng. Một key hợp lệ trong object storage không mặc nhiên là đường dẫn an toàn trên máy chủ.

## Archive extraction và path-based resource lookup

Khi giải nén ZIP, TAR hoặc định dạng archive khác, ứng dụng lấy tên entry bên trong archive để tạo đường dẫn đích. Tên entry có thể được tạo bởi nguồn bên ngoài, vì vậy cần xử lý như dữ liệu không tin cậy.

Rủi ro gồm:

- Entry có đường dẫn tương đối thoát khỏi thư mục giải nén.
- Entry dùng đường dẫn tuyệt đối hoặc cú pháp đặc thù hệ điều hành.
- Entry tạo symlink rồi entry sau ghi qua liên kết đó.
- Archive chứa nhiều entry trùng tên hoặc tên khác nhau nhưng va chạm sau chuẩn hóa.
- Unicode hoặc case folding khiến hai tên được xem là khác trong archive nhưng trùng trên filesystem đích.
- Archive bomb hoặc số lượng entry lớn gây tiêu thụ tài nguyên.

Biện pháp:

1. Chọn thư mục giải nén mới, riêng cho từng job và không cho người dùng khác ghi vào.
2. Phân tích entry bằng thư viện archive được duy trì; không tự parse format nếu không cần.
3. Từ chối absolute path, path escape, entry không hỗ trợ và loại entry đặc biệt không cần thiết.
4. Resolve đích dưới thư mục giải nén và xác minh containment trước khi tạo file.
5. Không theo symlink do archive tạo ra; cân nhắc từ chối symlink/hard link nếu chức năng không cần.
6. Xử lý va chạm tên, Unicode và case sensitivity theo filesystem đích.
7. Giới hạn tổng kích thước sau giải nén, kích thước từng entry, số entry, độ sâu và thời gian xử lý.
8. Không giải nén trực tiếp vào thư mục ứng dụng, thư mục cấu hình hoặc nơi có executable.

Containment check ở bước trước khi ghi cần đi cùng thao tác tạo file an toàn. Nếu thư mục đích có thể bị sửa giữa check và write, vẫn có nguy cơ TOCTOU.

## Các lỗi thường gặp trong path-based lookup

| Lỗi | Nguyên nhân | Kiểm soát |
|---|---|---|
| Path traversal | Ghép path từ dữ liệu không tin cậy | Resource ID, resolve theo root và containment check |
| Absolute path injection | Chấp nhận path tuyệt đối từ client | Chỉ nhận ID hoặc path tương đối đã giới hạn |
| Prefix check sai | Dùng string startsWith để kiểm tra root | So sánh theo thành phần Path sau resolve |
| Symlink escape | Theo liên kết dẫn ra ngoài root | Bảo vệ thư mục, kiểm soát symlink và secure open |
| TOCTOU | Filesystem thay đổi sau check trước open | Directory handle, no-follow/secure open và thư mục không cho caller sửa |
| Double decoding | Nhiều lớp giải mã request path | Một điểm decode có thẩm quyền và representation thống nhất |
| Separator confusion | Proxy/backend xử lý slash và backslash khác nhau | Chuẩn hóa tại ranh giới và kiểm thử end-to-end |
| Cross-tenant lookup | Resource ID hoặc path không được giới hạn theo tenant | Authorization trên resource record và tenant |
| Argument/path confusion | Tên file bị chương trình đích diễn giải thành option | API argument riêng, allowlist và delimiter nếu hỗ trợ |
| Archive traversal | Entry thoát khỏi thư mục giải nén | Resolve từng entry, containment và không theo link |
| Object key confusion | Áp dụng semantics filesystem lên object key | Dùng API/key semantics của nhà cung cấp |
| Case/Unicode collision | Tên khác biểu diễn nhưng va chạm trên filesystem | Chuẩn hóa theo chính sách đích và từ chối collision |
| Resource exhaustion | Path sâu, nhiều entry hoặc file quá lớn | Giới hạn độ dài, độ sâu, số lượng và kích thước |

## Thiết kế bản ghi Path lookup inventory

Mỗi điểm nhận và phân giải path nên có bản ghi để truy vết nguồn, root, storage và quyết định quyền.

| Trường | Nội dung cần ghi |
|---|---|
| Lookup ID | Định danh ổn định của điểm tra cứu |
| Application / service | Ứng dụng hoặc service thực hiện lookup |
| Entry point | Route, API, job, upload, admin tool hoặc integration |
| Input type | Resource ID, URL path, filesystem path, archive entry hoặc object key |
| Input source | Người dùng, partner, database, queue, config hoặc pipeline |
| Storage backend | Filesystem, volume, object storage, package hoặc database |
| Root / namespace | Root directory, bucket/prefix hoặc namespace được cấu hình |
| Resolution logic | Decode, normalize, resolve, symlink và path comparison |
| Authorization | Principal, tenant, owner, action và policy |
| Open mechanism | File API, directory handle, object API hoặc presigned URL |
| Link handling | Symlink, hard link, mount và reparse point |
| Platform | OS, filesystem, runtime và khác biệt cấu hình |
| Limits | Độ dài path, độ sâu, kích thước, số entry và timeout |
| Logging / audit | Resource ID, principal, action, result và redaction |
| Owner / evidence | Nhóm chịu trách nhiệm, test, cấu hình và ngày xác minh |

Không lưu nội dung file, secret hoặc đường dẫn chứa thông tin nhạy cảm vào inventory nếu không cần. Có thể ghi root logic hoặc tham chiếu tới cấu hình được bảo vệ; giới hạn người có quyền đọc chi tiết cấu trúc lưu trữ.

## Quy trình khám phá và đánh giá path-based lookup

### 1. Xác định phạm vi

Liệt kê ứng dụng, API, worker, admin tool, repository, storage backend, môi trường và owner. Xác định route nào nhận path, resource ID, object key hoặc archive. Ghi rõ tenant, dữ liệu thử nghiệm và quyền được phê duyệt.

### 2. Tìm điểm nhận và sink mở tài nguyên

Rà soát route parameter, query parameter, request body, header, upload, queue và cấu hình. Tìm các API mở file, resolve path, đọc archive, tạo presigned URL hoặc truy cập object. Xác định wrapper và thư viện lưu trữ đang được dùng.

### 3. Lần theo mapping và dataflow

Ghi dữ liệu từ client đi qua router, controller, service, database, queue và worker như thế nào. Xác định nơi tạo path hoặc object key, nơi giải mã, nơi chuẩn hóa và nơi thực hiện open. Không bỏ qua dữ liệu được lưu từ request trước đó.

### 4. Xác định root và semantics

Ghi root directory, volume, bucket, prefix hoặc namespace. Xác định hệ điều hành, filesystem, case sensitivity, separator, URL decoding, symlink và mount behavior. Kiểm tra các lớp proxy và backend có cùng cách hiểu path không.

### 5. Đánh giá containment và link handling

Xác minh đường dẫn cuối cùng nằm trong root được phép. Kiểm tra symlink, hard link, mount, reparse point, archive entry và race condition. Đánh giá quyền ghi trên thư mục và thành phần cha.

### 6. Đánh giá authorization

Xác minh quyền trên resource record sau lookup, gồm principal, tenant, owner và action. Kiểm tra truy cập chéo tenant, IDOR/BOLA và quyền giữa đọc, ghi, xóa, liệt kê hoặc chia sẻ.

### 7. Kiểm thử an toàn

Dùng file giả lập và tài khoản thử nghiệm. Kiểm tra path tương đối, absolute path, separator, encoding, tên trùng, symlink trong môi trường cô lập, quyền bị từ chối, resource không tồn tại và archive entry. Không đọc file hệ thống hoặc dữ liệu thật ngoài phạm vi; không sửa thư mục production để tạo race.

### 8. Ghi nhận và theo dõi khắc phục

Ghi lookup ID, source, sink, root, mapping, authorization, platform, owner, bằng chứng và mức ưu tiên. Sau khắc phục, kiểm tra lại cùng luồng và xác minh cấu hình thực tế ở mọi môi trường. Cập nhật inventory khi thêm storage, đổi path semantics hoặc thay thư viện.

## Ví dụ: API tải tài liệu nhiều tenant

Một nền tảng SaaS lưu tài liệu của nhiều tenant trong filesystem. API nhận document ID và trả nội dung tài liệu. Mỗi bản ghi database có tenant ID, owner, storage key do server tạo và trạng thái.

Luồng đúng:

1. API xác thực người gọi.
2. Repository truy vấn document ID trong phạm vi tenant được phép.
3. Policy kiểm tra principal có quyền đọc document record.
4. Server lấy storage key đã được tạo và quản lý nội bộ.
5. Storage layer resolve key dưới root của tenant hoặc namespace được cấu hình.
6. Hệ thống kiểm tra containment, trạng thái file và cơ chế mở an toàn.
7. API stream nội dung, ghi audit và không để lộ đường dẫn filesystem.

| Tình huống | Kết quả mong đợi |
|---|---|
| ID thuộc tenant hiện tại và caller có quyền đọc | Trả đúng tài liệu |
| ID tồn tại nhưng thuộc tenant khác | Không tiết lộ tài liệu; từ chối theo chính sách |
| ID không tồn tại | Trả lỗi không tìm thấy phù hợp, không lộ storage path |
| Storage key bị thay đổi thành path ngoài root | Từ chối và ghi sự kiện bảo mật |
| File bị thay bằng symlink trong thư mục có thể ghi | Secure open hoặc quyền thư mục ngăn truy cập ngoài phạm vi |
| Tài liệu đã bị thu hồi hoặc xóa | Không cấp quyền chỉ vì file vật lý vẫn tồn tại |
| Client gửi filesystem path thay cho document ID | Từ chối đầu vào không đúng hợp đồng API |

Ví dụ này phân biệt ba quyết định: tìm đúng bản ghi, xác minh quyền trên bản ghi và mở đúng file vật lý. Chỉ làm một trong ba bước không đủ để bảo vệ tài liệu.

## Ưu tiên rủi ro path lookup

Khi có nhiều lookup point, ưu tiên theo các yếu tố:

- Path hoặc key do Internet user hay đối tác kiểm soát.
- Tài nguyên chứa dữ liệu nhạy cảm, secret, cấu hình hoặc executable.
- Tiến trình có quyền đọc/ghi rộng hoặc chạy bằng tài khoản đặc quyền.
- Root directory có thư mục con cho phép caller ghi hoặc tạo liên kết.
- Lookup nằm sau nhiều lớp proxy có decoding khác nhau.
- Tài nguyên được chia sẻ giữa nhiều tenant hoặc nhiều nhóm.
- Hệ thống giải nén archive hoặc xử lý package từ nguồn bên ngoài.
- Không có audit, containment check hoặc owner rõ ràng.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Caller bên ngoài có thể truy cập ngoài root hoặc dữ liệu tenant khác; tiến trình có quyền cao | Giới hạn endpoint/credential theo quy trình ứng phó và khắc phục containment/authorization ngay |
| Cao | Path động, symlink hoặc decoding không nhất quán; tài nguyên nhạy cảm có thể bị tác động | Ưu tiên chuyển sang resource ID, secure resolution và kiểm tra quyền trên resource |
| Trung bình | Kiểm soát containment có nhưng thiếu kiểm tra platform, link, collision hoặc audit | Bổ sung hardening và kiểm thử theo thời hạn |
| Thấp | ID mapping do server quản lý, root cố định, authorization đầy đủ và storage được cô lập | Duy trì giám sát và rà soát theo chu kỳ |

Đây là khung tham khảo; cần điều chỉnh theo dữ liệu, quyền tiến trình, mức phơi lộ và bằng chứng thực tế.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử nên chứng minh rằng lookup chỉ mở đúng tài nguyên được phép:

- Resource ID hợp lệ trả đúng tài nguyên trong phạm vi principal.
- ID thuộc tenant khác không thể được truy cập bằng cách thay ID.
- Path tuyệt đối, path tương đối thoát root và path sai định dạng bị từ chối.
- Percent-encoding và separator được xử lý nhất quán qua proxy, framework và backend.
- Symlink, reparse point hoặc mount không dẫn lookup ra ngoài vùng cho phép.
- Quyền ghi trên root và thư mục cha không cho caller thay đổi mapping hoặc tạo link trái phép.
- File bị xóa, thu hồi hoặc thay đổi quyền không được trả chỉ vì đường dẫn còn tồn tại.
- Archive entry không thể ghi ra ngoài thư mục đích và bị giới hạn kích thước/số lượng.
- Object key được xử lý theo semantics của object storage, không bị nhầm với filesystem path.
- Kiểm tra quyền và mở tài nguyên không tạo cửa sổ TOCTOU có thể khai thác trong threat model.
- Log ghi resource ID, principal và kết quả nhưng không làm lộ nội dung hoặc đường dẫn nhạy cảm.

Dùng fixture, temporary directory, bucket thử nghiệm và tài khoản kiểm thử. Không thử truy cập file hệ thống, secret production hoặc tài nguyên của người dùng khác. Với TOCTOU, đánh giá cấu trúc quyền và API mở an toàn; không tạo race phá hoại trên môi trường đang phục vụ người dùng.

## Duy trì inventory theo thay đổi

Path-based surface thay đổi khi ứng dụng thêm route, chuyển storage, thay filesystem, thêm worker hoặc tích hợp archive. Cần cập nhật inventory khi:

- Thêm endpoint nhận path, tên file, object key hoặc archive.
- Thay root directory, volume, bucket, prefix hoặc namespace.
- Thay OS, filesystem, container mount hoặc quyền service account.
- Thay proxy, WAF, router, URL decoder hoặc thư viện path.
- Thay cách lưu tên file, resource ID hoặc storage mapping.
- Thêm chức năng upload, download, preview, export, import hoặc giải nén.
- Thay cơ chế symlink, shared folder, mount hoặc secure open.
- Phát hiện path traversal, cross-tenant lookup, collision hoặc TOCTOU.

Nên đưa kiểm tra path lookup vào code review, test suite và quy trình thay đổi storage. Theo dõi số lookup point có inventory, tỷ lệ dùng resource ID, số endpoint nhận path tự do, số root có quyền ghi rộng, số phát hiện cross-tenant và thời gian xử lý lookup không rõ owner.

## Những nhầm lẫn thường gặp

- **Chỉ cần chặn chuỗi ../.** Cách này bỏ sót absolute path, separator khác, encoding, symlink và semantics hệ điều hành.
- **Path bắt đầu bằng root là nằm trong root.** So sánh prefix chuỗi có thể nhầm thư mục anh em; cần so sánh Path theo thành phần sau resolve.
- **Resolve xong là an toàn để open.** Filesystem có thể thay đổi giữa check và use; cần secure open và quyền thư mục phù hợp.
- **Path hợp lệ đồng nghĩa caller có quyền.** Containment và authorization là hai kiểm tra khác nhau.
- **Tên file do server lưu là đáng tin.** Dữ liệu gốc có thể đến từ người dùng; chỉ tên hoặc key do server tạo và được kiểm soát mới phù hợp làm storage locator.
- **Object key là filesystem path.** Object storage có semantics riêng; không áp dụng chuẩn hóa hệ điều hành một cách máy móc.
- **Thư mục upload riêng đã loại bỏ traversal.** Symlink, quyền ghi, archive entry và race vẫn cần được kiểm soát.
- **Không có path parameter trên API thì không có path lookup.** Dữ liệu từ database, queue, cấu hình hoặc archive vẫn có thể đi đến sink.
- **Ẩn đường dẫn trong response là đủ.** Việc không tiết lộ path giúp giảm thông tin nhưng không thay thế containment và authorization.
- **Chỉ kiểm tra quyền thư mục cha là đủ.** Quyền trên từng tài nguyên, tenant và hành động vẫn cần được xác minh.

## Tự kiểm tra

1. Path-based resource lookup khác việc nhận một resource ID như thế nào?
2. Path traversal và argument injection khác nhau ở điểm nào?
3. Vì sao cần canonicalization trước khi kiểm tra containment?
4. Symlink và TOCTOU có thể làm sai kết quả kiểm tra đường dẫn ra sao?
5. Vì sao so sánh chuỗi prefix không đủ để xác minh path nằm trong root?
6. Phân biệt path containment với authorization trên tài nguyên.
7. Vì sao object storage key và archive entry cần quy tắc xử lý riêng?
8. Những thay đổi nào cần kích hoạt cập nhật path lookup inventory?

## Kết luận

Path-based resource lookup là điểm nối giữa định danh do request hoặc hệ thống cung cấp với tài nguyên thực tế mà ứng dụng mở. Quản lý an toàn cần xác định đúng loại path, lần theo dataflow, chuẩn hóa và phân giải nhất quán, kiểm tra containment, xử lý symlink/TOCTOU và phân quyền trên tài nguyên đã resolve. Ưu tiên resource ID do server quản lý, root lưu trữ cố định, API mở an toàn và quyền tối thiểu giúp giảm nguy cơ path traversal và truy cập chéo tenant. Khi lookup point, storage mapping và kiểm soát được kiểm kê, kiểm thử và cập nhật cùng thay đổi hạ tầng, tổ chức có thể giới hạn rõ ràng đường truy cập đến file và resource.
