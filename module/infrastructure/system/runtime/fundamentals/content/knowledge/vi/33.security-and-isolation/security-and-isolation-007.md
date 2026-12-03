# Nguy cơ từ nạp thư viện, plugin và đường dẫn tìm kiếm không đáng tin

Một chương trình có thể nạp thư viện hoặc plugin khi khởi động, khi người dùng bật một tính năng, hoặc ngay trong lúc đang chạy. Cơ chế này giúp mở rộng chức năng và cập nhật thành phần độc lập, nhưng cũng tạo ra một ranh giới bảo mật quan trọng: **nạp mã thực thi đồng nghĩa với việc cho phép mã đó chạy trong một môi trường có quyền cụ thể**.

Nguy cơ không chỉ đến từ một plugin độc hại được chọn trực tiếp. Một thư viện có tên hợp lệ có thể bị thay thế bằng file giả do loader tìm thấy trước; một dependency bắc cầu có thể bị lấy từ thư mục không đáng tin; một biến môi trường hoặc working directory có thể làm thay đổi kết quả tìm kiếm; một symlink có thể khiến đường dẫn đã kiểm tra trỏ sang file khác trước lúc nạp. Khi thư viện chạy cùng process với host, mã của nó thường có thể sử dụng quyền và truy cập bộ nhớ của host.

Bài học thuộc chương **Bảo mật và cô lập** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các nguyên tắc áp dụng cho dynamic library, plugin, module native, extension, executable helper và thành phần runtime được phát hiện qua đường dẫn hoặc registry. Chi tiết loader và cơ chế bảo vệ phụ thuộc hệ điều hành, định dạng binary và môi trường triển khai.

## 1. Vì sao nạp thư viện là một thao tác nhạy cảm?

Một thư viện được nạp không đơn thuần là một tệp dữ liệu. Loader có thể ánh xạ mã vào address space, liên kết symbol, xử lý relocation, nạp dependency và thực hiện các bước khởi tạo. Trên nhiều nền tảng, một phần code có thể chạy trong quá trình load trước khi host gọi entry point mà nó dự định sử dụng.

Khi một process nạp module, các tác động có thể gồm:

- Thực thi mã khởi tạo của module hoặc dependency.
- Đăng ký callback, handler hoặc hook.
- Tạo thread, cấp phát memory và mở file/socket.
- Đọc biến môi trường, cấu hình và dữ liệu mà process truy cập được.
- Gọi API của host hoặc API hệ điều hành.
- Thay đổi trạng thái dùng chung trong process.
- Nạp tiếp các dependency khác.

Vì vậy, kiểm tra plugin sau khi đã load là quá muộn nếu mục tiêu là ngăn mã chưa được tin cậy thực thi. Việc xác minh danh tính, nguồn gốc và policy phải hoàn thành trước bước load có khả năng kích hoạt code.

### 1.1. Nạp thành công không chứng minh module an toàn

Loader thường kiểm tra các điều kiện kỹ thuật như định dạng binary, architecture, symbol và dependency. Những kiểm tra này không chứng minh:

- Publisher có đáng tin hay không.
- File có đúng bản phát hành được phê duyệt hay không.
- Code có hành vi an toàn hay không.
- Module có được phép truy cập dữ liệu hiện tại hay không.
- Dependency được chọn có phải bản mong đợi hay không.

Một file có thể hoàn toàn hợp lệ về binary format nhưng vẫn chứa mã độc hoặc mã không phù hợp với trust policy của ứng dụng.

## 2. Ranh giới tin cậy trong quá trình load

Một quy trình load có nhiều đầu vào có thể ảnh hưởng tới code được thực thi:

1. Tên module hoặc plugin ID.
2. Đường dẫn được cấu hình.
3. Các thư mục trong search path.
4. Biến môi trường và working directory.
5. Metadata của package hoặc manifest.
6. Dependency trực tiếp và bắc cầu.
7. File thực tế mà path trỏ tới tại thời điểm load.
8. Quyền và identity của process đang nạp.

~~~mermaid
flowchart TD
    A["Yêu cầu nạp module"] --> B["Tên / ID / cấu hình"]
    B --> C["Resolver và search path"]
    C --> D["File module được chọn"]
    D --> E["Dependency resolver"]
    E --> F["Các binary phụ thuộc"]
    F --> G["Loader: map / relocate / initialize"]
    G --> H["Mã thực thi trong process"]
    X["Environment / working directory / quyền thư mục"] --> C
    Y["Manifest / signature / allowlist"] --> D
~~~

Nếu một đầu vào không đáng tin có thể tác động tới resolver hoặc file được chọn, kẻ tấn công có thể thay đổi mã sẽ được thực thi mà không cần sửa executable chính.

### 2.1. Trust boundary

Cần xác định ai được quyền kiểm soát:

- Thư mục chứa module.
- Thư mục chứa dependency.
- Tên plugin được yêu cầu.
- Biến môi trường của process.
- Cấu hình đường dẫn.
- Package repository hoặc nguồn cập nhật.
- File manifest và trust store.
- Quyền ghi, đổi tên, xóa hoặc tạo symlink trong các thư mục liên quan.

Một thư mục nằm trong application directory chưa chắc đáng tin nếu người dùng thường hoặc process khác có thể ghi vào đó. Trust phải dựa trên quyền kiểm soát thực tế của file và toàn bộ đường dẫn, không dựa vào tên thư mục.

## 3. Dynamic loading và search path

**Dynamic loading (nạp động)** cho phép chương trình tìm và nạp module khi chạy thay vì gắn toàn bộ code vào executable lúc build.

Ứng dụng có thể yêu cầu:

- Nạp theo đường dẫn cụ thể.
- Nạp theo tên module.
- Tìm module qua danh sách thư mục.
- Tìm dependency theo metadata của binary.
- Nạp plugin từ thư mục cấu hình.
- Nạp extension do package manager cài đặt.

Nếu yêu cầu chỉ nêu tên module, loader hoặc resolver cần tìm file theo quy tắc của nền tảng. Quy tắc đó có thể xét application directory, system directory, configured path, runtime path, environment variable, current working directory hoặc các vị trí khác.

### 3.1. Search order là một phần của security contract

Giả sử chương trình yêu cầu module có tên image_codec. Có hai file cùng tên:

- Bản chính thức trong thư mục ứng dụng được bảo vệ.
- Bản giả trong thư mục mà người dùng hoặc process không đáng tin có thể ghi.

Nếu resolver chọn bản giả trước, chương trình sẽ thực thi code ngoài dự kiến. Vấn đề không nằm ở tên module; nó nằm ở thứ tự và độ tin cậy của những nơi resolver tìm kiếm.

~~~mermaid
flowchart TD
    A["Resolve image_codec"] --> B["Search location 1"]
    B --> C{"Có file cùng tên?"}
    C -- "Có" --> D["Chọn file tại location 1"]
    C -- "Không" --> E["Search location tiếp theo"]
    E --> F{"Có file?"}
    F -- "Có" --> G["Chọn file tại location tiếp theo"]
    F -- "Không" --> H["Tiếp tục / báo không tìm thấy"]
    D --> I["Load selected binary"]
    G --> I
~~~

Nếu location đầu tiên do người không đáng tin kiểm soát, họ có thể đặt một binary giả ở đó để chiếm kết quả tìm kiếm.

### 3.2. Không giả định search order giống nhau trên mọi nền tảng

Windows, Linux, macOS và các runtime khác có quy tắc tìm kiếm, biến môi trường và hạn chế bảo mật khác nhau. Ngay trên cùng hệ điều hành, API load, cờ load, loại binary và cấu hình ứng dụng cũng có thể làm thay đổi thứ tự.

Thiết kế an toàn cần:

- Dùng API và chế độ load có search scope được kiểm soát.
- Đọc tài liệu loader của target cụ thể.
- Không dựa vào một thứ tự tình cờ quan sát được trên máy phát triển.
- Kiểm thử với môi trường sạch và môi trường có path bị chèn.
- Kiểm soát cả dependency của module, không chỉ file chính.

## 4. DLL search order hijacking và binary planting

**DLL search order hijacking** (chiếm quyền qua thứ tự tìm DLL) là tình huống ứng dụng yêu cầu một DLL nhưng loader chọn file giả cùng tên từ vị trí không đáng tin trước file dự kiến.

**Binary planting** là cách đặt binary giả vào một thư mục mà chương trình hoặc loader có thể tìm kiếm. Kẻ tấn công không nhất thiết phải sửa executable chính; họ lợi dụng cách chương trình phân giải tên module.

Một kịch bản khái quát:

1. Ứng dụng khởi động từ một thư mục có quyền ghi không phù hợp.
2. Ứng dụng yêu cầu load một thư viện theo tên ngắn.
3. Resolver tìm qua các vị trí theo search order.
4. Kẻ tấn công đã đặt file cùng tên ở một vị trí được tìm trước.
5. Loader chọn file đó và thực thi code của nó.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant L as Loader
    participant D as Untrusted directory
    participant T as Trusted directory
    A->>L: Load library by name
    L->>D: Search first candidate
    D-->>L: Return planted binary
    L->>L: Map and initialize selected module
    Note over L,T: Trusted copy may never be selected
~~~

Tên tấn công thường được nhắc trong môi trường Windows, nhưng nguyên tắc rộng hơn: mọi resolver dùng tên và search path đều cần bảo vệ các vị trí có thể được ưu tiên.

### 4.1. Rủi ro từ current working directory

Current working directory (thư mục làm việc hiện tại) có thể thay đổi theo cách chương trình được khởi chạy. Nếu loader hoặc ứng dụng tìm module tương đối từ thư mục này, một file đặt trong working directory có thể ảnh hưởng tới module được chọn.

Không nên xem current directory là vị trí đáng tin. Ứng dụng có thể được mở từ:

- Thư mục tải xuống.
- Thư mục tạm.
- Thư mục do người dùng ghi.
- Thư mục được một launcher hoặc script bên ngoài chọn.
- Một thư mục chia sẻ với process khác.

Không dùng current directory làm nguồn tìm binary tin cậy nếu không có kiểm soát quyền và policy rõ ràng.

## 5. Environment variable và đường dẫn tìm kiếm

Một số loader và runtime hỗ trợ biến môi trường để điều chỉnh vị trí tìm thư viện hoặc module. Đây là công cụ hữu ích cho phát triển, testing và deployment, nhưng nguy hiểm nếu process đặc quyền kế thừa môi trường do người không đáng tin kiểm soát.

Ví dụ về các họ cơ chế theo nền tảng:

- Windows có PATH và các quy tắc tìm DLL phụ thuộc vào API load cùng cấu hình.
- Linux/glibc có các cơ chế như LD_LIBRARY_PATH, LD_PRELOAD và metadata runtime path; secure-execution mode áp dụng các hạn chế riêng.
- macOS có các cơ chế DYLD_*, nhưng một số môi trường và process chịu hạn chế như System Integrity Protection.
- Runtime hoặc plugin framework riêng có thể có biến môi trường để thêm module directory hoặc thay resolver.

Đây là ví dụ để nhận diện bề mặt cấu hình, không phải danh sách đầy đủ hoặc bảo đảm rằng mọi biến luôn được loader chấp nhận trong mọi chế độ.

### 5.1. Vì sao environment nguy hiểm?

Nếu một process chạy với quyền cao nhưng kế thừa biến môi trường do caller không đáng tin đặt, caller có thể ảnh hưởng tới:

- Thư viện được nạp.
- Executable hoặc helper được chạy.
- Plugin directory.
- Runtime configuration.
- Module cache.
- Log hoặc temporary directory.

Một cấu hình tìm kiếm vốn chỉ dùng khi phát triển có thể trở thành điểm chèn code khi đưa vào môi trường production.

### 5.2. Sanitization môi trường

Với process đặc quyền hoặc process nạp code nhạy cảm:

- Không kế thừa toàn bộ environment từ caller không đáng tin.
- Tạo environment tối thiểu và allowlist biến cần thiết.
- Xóa biến điều khiển loader không cần dùng.
- Thiết lập PATH tới các thư mục được bảo vệ.
- Dùng đường dẫn tuyệt đối cho executable/helper quan trọng.
- Không cho user input trực tiếp trở thành module search path.
- Không bật debug/preload option trong production nếu không có policy.

Sanitization cần diễn ra trước khi runtime hoặc loader sử dụng các biến liên quan. Xóa biến sau khi process đã nạp module không thể đảo ngược code đã được load.

## 6. RPATH, RUNPATH và dependency search metadata

Một binary có thể mang metadata chỉ dẫn nơi tìm dependency. Trên một số hệ thống, các khái niệm như RPATH và RUNPATH ảnh hưởng tới cách dynamic linker tìm shared library.

Metadata này hữu ích để đóng gói ứng dụng, nhưng nếu trỏ tới thư mục không đáng tin hoặc đường dẫn tương đối không được kiểm soát, nó có thể tạo cơ hội thay thế dependency.

Cần xem xét:

- Đường dẫn là absolute hay relative.
- Có token như vị trí tương đối theo executable/library hay không.
- Thư mục đích có quyền ghi cho user không đáng tin không.
- Dependency có thể bị lấy từ system path ngoài dự kiến không.
- RPATH/RUNPATH của dependency bắc cầu có khác không.
- Cấu hình build có thay đổi metadata giữa debug và release không.

Không nên giả định chỉ cần kiểm tra search path của executable là đủ. Mỗi shared library có thể có dependency riêng và metadata riêng.

## 7. Dependency bắc cầu và module hijacking

Một plugin có thể được xác minh đúng nhưng vẫn nạp dependency sai. Ví dụ:

- Plugin chính thức phụ thuộc vào thư viện crypto_backend.
- Dependency resolver tìm crypto_backend trong một thư mục do user ghi.
- File giả được chọn thay cho bản chính thức.
- Plugin tin cậy vô tình kéo theo code không tin cậy.

Đây là lý do phải kiểm soát **dependency closure** (toàn bộ cây dependency), không chỉ file ở entry point.

~~~mermaid
flowchart TD
    A["Host"] --> P["Plugin đã được duyệt"]
    P --> D1["Dependency A"]
    P --> D2["Dependency B"]
    D1 --> D3["Dependency C"]
    D2 --> D4["Dependency D"]
    D3 --> X["Resolver tìm file"]
    D4 --> X
    X --> Y["Trusted hoặc untrusted path"]
    Y --> Z["Code được nạp"]
~~~

### 7.1. Dependency confusion

**Dependency confusion** thường mô tả việc resolver chọn nhầm package hoặc module từ nguồn không mong muốn, chẳng hạn package công khai có tên trùng với package nội bộ hoặc nguồn ưu tiên bị cấu hình sai.

Vấn đề có thể xảy ra ở package manager, plugin catalog, module resolver hoặc dependency installer. Nó khác với DLL search order hijacking ở cơ chế cụ thể, nhưng cùng khai thác việc tên và nguồn phân giải không được ràng buộc đủ chặt.

Biện pháp:

- Namespace rõ cho package nội bộ.
- Chỉ định repository được phép cho từng dependency.
- Pin version và nguồn.
- Dùng lockfile hoặc manifest có integrity hash.
- Không fallback sang public repository một cách âm thầm.
- Review dependency mới và thay đổi nguồn.
- Quét cả dependency bắc cầu.

### 7.2. Một dependency tin cậy có thể kéo theo dependency không tin cậy

Việc ký hoặc duyệt plugin gốc không tự xác minh mọi dependency. Manifest hoặc build pipeline cần xác định toàn bộ dependency, nguồn và phiên bản được phép. Nếu một dependency thay đổi, cần đánh giá lại cây phụ thuộc theo policy.

## 8. Symlink, reparse point và path traversal

Một đường dẫn nhìn có vẻ nằm trong thư mục tin cậy chưa chắc file cuối cùng nằm ở đó. Symlink, junction, reparse point hoặc cơ chế filesystem tương đương có thể chuyển hướng tới một vị trí khác.

Ví dụ khái niệm:

- Ứng dụng cho phép load file từ thư mục trusted/plugins/example.
- Một thư mục con hoặc file trong đó thực chất là symlink.
- Symlink trỏ sang thư mục do người khác ghi.
- Loader mở file ở vị trí cuối cùng sau khi path được phân giải.

### 8.1. Canonicalize path chưa đủ

Canonicalization/resolution giúp xác định đường dẫn thực tế tại một thời điểm, nhưng nếu attacker có thể thay symlink hoặc thay file sau khi kiểm tra, kết quả có thể thay đổi trước khi loader mở file.

Đây là một dạng **TOCTOU (Time Of Check To Time Of Use)**:

1. Chương trình kiểm tra path.
2. Kết quả cho thấy path trỏ tới file được phép.
3. Một process khác thay file hoặc symlink.
4. Chương trình load path đó.
5. File được load khác với file đã kiểm tra.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant F as Filesystem
    participant X as Attacker-controlled writer
    A->>F: Resolve and validate path
    F-->>A: Path appears trusted
    X->>F: Replace file or symlink
    A->>F: Open/load by path
    F-->>A: Different target may be returned
~~~

### 8.2. Biện pháp giảm TOCTOU

Tùy nền tảng, có thể:

- Đặt module trong thư mục không cho untrusted user ghi.
- Bảo vệ mọi thư mục cha, không chỉ file cuối.
- Tránh load từ thư mục tạm hoặc thư mục dùng chung.
- Dùng API mở file tương đối với directory handle và cờ ngăn symlink/reparse khi có hỗ trợ.
- Kiểm tra file identity/metadata của handle đã mở thay vì chỉ kiểm tra chuỗi path.
- Dùng cơ chế load từ handle/file descriptor nếu nền tảng hỗ trợ và semantics phù hợp.
- Đảm bảo file không thể bị thay thế trong khoảng từ verify tới load.
- Tránh kiểm tra một path rồi nạp lại bằng một path khác.

Không có một API portable duy nhất giải quyết mọi dạng TOCTOU. Cần dùng cơ chế của hệ điều hành mục tiêu và kiểm thử race trong điều kiện triển khai thực tế.

## 9. Thư mục tin cậy và quyền ghi

Một thư mục được xem là trusted chỉ khi policy và quyền filesystem bảo vệ được nội dung của nó.

Cần xem xét:

- Owner của thư mục và file.
- ACL hoặc mode bits.
- Quyền ghi của user thường.
- Quyền tạo/xóa/đổi tên file trong thư mục.
- Quyền thay thế file qua thư mục cha.
- Symlink hoặc mount point có thể chuyển hướng.
- Quyền của installer và updater.
- Quyền của process chạy plugin.

Chỉ đặt file có chữ ký vào thư mục có quyền ghi không kiểm soát vẫn có thể cho phép attacker thay file sau khi verify.

### 9.1. Bảo vệ cả đường dẫn

Nếu thư mục cuối không cho ghi nhưng thư mục cha cho phép xóa và tạo lại thư mục con, attacker vẫn có thể thay toàn bộ nhánh. Policy cần bảo vệ chuỗi directory từ trusted root tới file.

### 9.2. Tách dữ liệu người dùng và mã thực thi

Không nên đặt plugin/binary có thể nạp trong cùng khu vực mà ứng dụng lưu:

- Upload.
- Cache không tin cậy.
- Temporary file.
- Log.
- Tệp giải nén từ archive.
- Nội dung do người dùng tạo.

Dữ liệu người dùng có thể có tên giống module hợp lệ. Nếu resolver quét chung thư mục dữ liệu và thư viện, dữ liệu có thể bị hiểu nhầm thành code.

## 10. Plugin từ bên thứ ba và supply chain

Plugin mở rộng bề mặt supply chain của ứng dụng. Mỗi plugin có thể mang theo:

- Binary riêng.
- Dependency riêng.
- Installer hoặc updater.
- Manifest và metadata.
- Script khởi tạo.
- Dữ liệu cấu hình.
- Quyền truy cập host API.

Rủi ro không chỉ là plugin cố tình độc hại. Một bản cập nhật bị chiếm quyền, dependency bị thay, package được publish nhầm hoặc build pipeline bị xâm phạm cũng có thể đưa code không mong muốn vào hệ thống.

### 10.1. Plugin manifest

Manifest có thể mô tả:

- Plugin ID và publisher.
- Version.
- Hash hoặc integrity metadata.
- ABI/API version yêu cầu.
- Dependency và version constraint.
- Entry point.
- Capability cần được cấp.
- Platform/architecture hỗ trợ.
- Signature hoặc provenance.

Manifest cũng là dữ liệu đầu vào và phải được xác minh. Không nên tin capability declaration chỉ vì plugin tự khai báo; host cần đối chiếu với policy do administrator hoặc người dùng có thẩm quyền đặt.

### 10.2. Plugin registry/catalog

Nếu host tìm plugin qua registry hoặc catalog, cần bảo vệ:

- Nguồn catalog.
- Danh tính publisher.
- Namespace plugin ID.
- Quy tắc version resolution.
- Quyền publish/update/unpublish.
- Cache và mirror.
- Metadata ký số.

Một plugin ID trùng tên không đủ để xác định danh tính. Nên ràng buộc ID với publisher hoặc trust identity cụ thể.

## 11. Xác minh chữ ký và integrity trước khi load

**Code signing** giúp xác minh binary hoặc package được ký bởi một identity được tin cậy và không bị thay đổi kể từ khi ký, theo cơ chế chữ ký được dùng.

**Hash pinning** ràng buộc file với một digest đã được phê duyệt. Nó có thể hữu ích cho binary hoặc artifact bất biến trong deployment.

Quy trình xác minh có thể gồm:

1. Xác định plugin ID và publisher được phép.
2. Kiểm tra nguồn package.
3. Xác minh chữ ký theo trust store.
4. Kiểm tra version và platform.
5. Kiểm tra hash/integrity theo manifest hoặc policy.
6. Kiểm tra dependency closure.
7. Kiểm tra path và quyền file.
8. Chỉ sau đó mới load.

~~~mermaid
flowchart TD
    A["Plugin package"] --> B["Kiểm tra ID / publisher"]
    B --> C["Verify signature / integrity"]
    C --> D["Kiểm tra version / ABI / dependencies"]
    D --> E["Kiểm tra path và permissions"]
    E --> F{"Policy cho phép?"}
    F -- "Có" --> G["Load module"]
    F -- "Không" --> H["Reject và audit"]
~~~

### 11.1. Chữ ký không chứng minh code vô hại

Chữ ký chứng minh một quan hệ tin cậy và tính toàn vẹn theo trust model; nó không chứng minh code không có bug hoặc hành vi độc hại. Một publisher hợp lệ có thể phát hành phiên bản lỗi hoặc bị xâm phạm.

Vì vậy, chữ ký nên kết hợp với:

- Publisher allowlist.
- Version policy.
- Review và testing.
- Provenance/build attestation nếu có.
- Vulnerability scanning.
- Permission/capability policy.
- Runtime isolation cho code có mức tin cậy thấp.

### 11.2. Verify đúng file sẽ được load

Một lỗi thiết kế là hash một path, sau đó gọi loader bằng tên module để loader tự tìm lại. Hai thao tác có thể chọn hai file khác nhau.

Cần bảo đảm file được xác minh chính là file mà loader sử dụng. Điều này đòi hỏi kiểm soát path, quyền, file identity và race condition; trên một số nền tảng có thể cần API load từ handle đã mở.

## 12. Không load bằng tên ngắn khi cần bảo đảm danh tính

Tên module như plugin_core không định danh duy nhất một file. Kết quả còn phụ thuộc search order, môi trường, architecture, version và resolver.

Với module nhạy cảm:

- Ưu tiên đường dẫn được xác định từ trusted installation root.
- Dùng absolute path đã được xác minh khi API hỗ trợ.
- Giới hạn search scope cho dependency.
- Không thêm thư mục hiện tại hoặc thư mục tạm vào search path.
- Không cho user input trực tiếp tạo path.
- Kiểm tra architecture và ABI trước khi load.
- Xác minh dependency theo cùng trust policy.

Absolute path giảm sự mơ hồ của search order nhưng không tự bảo vệ khỏi symlink, file replacement, dependency hijacking hoặc thư mục có quyền ghi. Nó là một lớp kiểm soát, không phải giải pháp hoàn chỉnh.

## 13. Transitive dependency search và side-loading

Một thư viện được nạp bằng absolute path vẫn có thể yêu cầu dependency theo tên. Loader có thể tiếp tục tìm dependency theo metadata hoặc quy tắc search riêng.

Do đó:

- Xác minh file chính chưa đủ.
- Kiểm tra dependency trực tiếp chưa chắc đủ.
- Cần biết toàn bộ dependency closure.
- Kiểm tra path của từng dependency.
- Tránh để thư viện tin cậy side-load file từ thư mục không đáng tin.
- Kiểm soát plugin có thể nạp module bổ sung sau khi khởi tạo.

**Side-loading** là tình huống một chương trình hoặc module tin cậy nạp một thành phần khác từ vị trí không được dự kiến hoặc không được bảo vệ. Kẻ tấn công lợi dụng search behavior hoặc quan hệ phụ thuộc thay vì thay executable chính.

## 14. Load order và initialization side effects

Load order có thể ảnh hưởng symbol resolution, dependency selection và trạng thái khởi tạo. Một số module thực hiện initialization code trước khi host gọi hàm plugin chính.

Cần lưu ý:

- Constructor/static initializer có thể chạy trong quá trình load.
- Dependency initializer có thể chạy trước entry point của plugin.
- Module có thể đăng ký TLS callback hoặc runtime hook tùy nền tảng.
- Initialization có thể tạo thread hoặc mở tài nguyên.
- Load thất bại giữa chừng có thể để lại trạng thái cần cleanup theo semantics của loader.

Vì vậy, không nên load module chưa được tin cậy chỉ để đọc metadata bên trong nó. Metadata cần được lấy từ manifest hoặc định dạng không thực thi, được xác minh trước khi load.

### 14.1. Tránh plugin tự quyết định dependency tùy ý

Nếu plugin có thể yêu cầu load thêm module theo tên do nó cung cấp, host cần áp dụng policy cho cả yêu cầu đó. Nếu không, plugin được duyệt ban đầu có thể trở thành điểm khởi đầu để nạp code ngoài allowlist.

## 15. Rủi ro từ plugin cùng tiến trình

In-process plugin thường chạy với quyền và access token/identity của host process. Nó có thể có khả năng:

- Đọc dữ liệu mà host đọc được.
- Gọi API mà host được phép gọi.
- Truy cập process memory.
- Tạo thread hoặc process con.
- Mở file/socket.
- Thay đổi global state hoặc hook.
- Gây crash hoặc deadlock cho host.
- Nạp thêm module khác.

Đây là hệ quả của process model, không phải lỗi riêng của plugin framework.

### 15.1. API allowlist không phải sandbox hoàn chỉnh

Host có thể chỉ truyền một bảng API giới hạn cho plugin. Điều này giúp quản lý chức năng và tạo contract rõ hơn, nhưng plugin native trong cùng process có thể vẫn gọi API hệ điều hành trực tiếp theo quyền process.

Do đó, API allowlist hữu ích cho thiết kế và kiểm soát hành vi hợp tác; nó không tạo security boundary mạnh đối với mã native độc hại chạy cùng process.

### 15.2. Unload không hoàn tác mọi tác động

Unload module có thể gỡ code mapping theo semantics nền tảng, nhưng không tự:

- Thu hồi dữ liệu đã gửi ra ngoài.
- Đóng mọi handle nếu plugin không cleanup đúng.
- Dừng thread còn chạy trong code module.
- Hủy callback đã được đăng ký ở host.
- Hoàn tác thay đổi global state.
- Xóa persistence hoặc side effect do plugin tạo.

Phải có lifecycle contract và kiểm tra quiescence trước khi unload. Nếu plugin không đáng tin, việc cố gắng cleanup trong cùng process cũng không thay thế được process isolation.

## 16. Process isolation và sandbox

Nếu plugin có mức tin cậy thấp, chạy nó trong process riêng có thể tạo ranh giới bảo vệ mạnh hơn. Host giao tiếp qua IPC/RPC và chỉ gửi dữ liệu hoặc handle cần thiết.

Sandbox có thể kết hợp:

- Identity/user riêng.
- File-system namespace hoặc allowlist path.
- Network policy.
- CPU, memory và process limit.
- Capability hoặc permission set giới hạn.
- System call filtering.
- Container, job object hoặc application sandbox tùy nền tảng.
- IPC endpoint giới hạn.

~~~mermaid
flowchart LR
    H["Host process"] --> I["Restricted IPC"]
    I --> S["Sandbox boundary"]
    S --> W["Plugin worker"]
    W --> F["Allowed files only"]
    W --> N["Allowed network only"]
    W --> R["Bounded CPU / memory"]
~~~

### 16.1. Sandbox cần cấu hình theo threat model

Một process riêng chạy dưới cùng user và có quyền đọc toàn bộ filesystem vẫn có thể gây thiệt hại lớn. Sandbox phải giới hạn đúng những tài nguyên mà plugin không cần.

Cần kiểm tra:

- File nào được đọc/ghi?
- Network destination nào được phép?
- Có được tạo process con không?
- Có được truy cập device hoặc secret không?
- IPC nào được mở?
- Có giới hạn memory, CPU và thời gian không?
- Có thể thoát sandbox qua quyền hoặc interface được cấp không?

### 16.2. Không chuyển rủi ro từ memory sang protocol

Process isolation làm giảm một số rủi ro memory corruption xuyên process, nhưng host vẫn cần validate mọi message. Worker độc hại hoặc bị xâm phạm có thể gửi payload sai, response quá lớn, status giả hoặc request lặp.

IPC là một trust boundary và phải được thiết kế như một API bảo mật.

## 17. Least privilege và capability

**Least privilege (đặc quyền tối thiểu)** yêu cầu mỗi thành phần chỉ nhận quyền cần thiết cho công việc. **Capability** là một quyền hoặc reference có thể trao cho thành phần để thực hiện một hành động cụ thể trên tài nguyên.

Ví dụ:

- Thay vì cấp quyền đọc toàn bộ filesystem, host chỉ gửi handle của một input file.
- Thay vì cho worker truy cập mọi database, host cấp credential hoặc endpoint chỉ cho một tập operation.
- Thay vì cho plugin gọi mọi host API, host chỉ cung cấp interface cần thiết.
- Thay vì cấp quyền network tổng quát, sandbox chỉ cho kết nối tới một nhóm destination.

Capability nên:

- Có phạm vi nhỏ.
- Có lifetime giới hạn.
- Có thể thu hồi nếu nền tảng hỗ trợ.
- Không thể dễ dàng mở rộng thành quyền lớn hơn.
- Được ghi nhận và kiểm toán.

Một handle không tự động là capability an toàn nếu nó cho phép truy cập rộng hoặc không được xác thực ở phía sử dụng. Cần xác định chính xác quyền mà handle đại diện.

## 18. Plugin discovery và cấu hình an toàn

Plugin discovery là quá trình tìm plugin được cài đặt hoặc được phép sử dụng. Discovery không nên đồng nghĩa với việc load mọi file có extension phù hợp trong một thư mục.

Một quy trình an toàn có thể:

1. Đọc registry/manifest từ nguồn tin cậy.
2. Kiểm tra plugin ID và publisher.
3. Xác định version được phép.
4. Resolve path trong trusted root.
5. Xác minh file và dependency.
6. Kiểm tra capability/policy.
7. Load module.
8. Initialize trong policy đã chọn.
9. Ghi audit event.

### 18.1. Không quét thư mục dữ liệu tùy tiện

Tránh tự động nạp mọi file có tên hoặc extension giống plugin trong:

- Downloads.
- Temp.
- User profile.
- Upload directory.
- Cache chưa xác minh.
- Shared folder.
- Current working directory.

Nếu sản phẩm cần cho người dùng cài plugin từ vị trí tùy chọn, cần một bước import/approval có xác minh, copy vào khu vực cài đặt được bảo vệ và áp dụng trust policy trước khi load.

### 18.2. Cấu hình đường dẫn là dữ liệu nhạy cảm

Một config có thể thay đổi:

- Plugin directory.
- Library search path.
- Executable helper path.
- Package repository.
- Update source.

Quyền sửa config cần tương ứng với quyền thay đổi code sẽ được thực thi. Nếu người dùng thường có thể sửa path của process đặc quyền, config đó trở thành đường dẫn leo thang quyền.

## 19. Installer và updater

Ngay cả khi runtime load path an toàn, installer/updater có thể làm suy yếu nó nếu:

- Cài binary vào thư mục user thường có thể ghi.
- Giải nén archive mà không kiểm tra path.
- Theo symlink trong package.
- Cập nhật file không nguyên tử.
- Cho phép hạ cấp về phiên bản có lỗ hổng.
- Không xác minh chữ ký trước khi thay thế.
- Giữ quyền file sai sau update.

### 19.1. Archive extraction

Một package plugin có thể chứa path được tạo để ghi file ra ngoài installation directory (path traversal) hoặc ghi đè file khác. Installer cần chuẩn hóa và kiểm tra đường dẫn đích, từ chối path traversal và kiểm soát symlink/hardlink theo policy.

### 19.2. Atomic update và rollback

Một quy trình update an toàn có thể:

1. Tải package vào staging directory được bảo vệ.
2. Xác minh chữ ký, hash và manifest.
3. Kiểm tra dependency và compatibility.
4. Chuẩn bị bản mới ở vị trí riêng.
5. Chuyển sang phiên bản mới bằng thao tác atomic/transactional phù hợp.
6. Ghi version đang hoạt động.
7. Nếu health check thất bại, rollback theo policy.

Update phải tránh trạng thái nửa cũ nửa mới. Đồng thời cần bảo vệ metadata version để attacker không thể hạ cấp về bản cũ có lỗ hổng.

## 20. Module path và executable path

Nguy cơ search path không chỉ giới hạn ở thư viện. Chương trình có thể chạy helper executable theo tên ngắn:

- converter
- archive_tool
- updater
- shell

Nếu executable resolver tìm trong PATH có thư mục không đáng tin đứng trước, helper giả có thể được chạy.

Các biện pháp:

- Dùng đường dẫn tuyệt đối tới helper đã cài đặt.
- Thiết lập PATH tối thiểu.
- Kiểm tra owner và quyền file.
- Không gọi shell để ghép chuỗi command từ input.
- Truyền argument theo API an toàn.
- Xác minh helper version và integrity.
- Kiểm soát dependency của helper.

Executable search path và library search path là hai cơ chế khác nhau, nhưng cùng cần ràng buộc tên với file được phép.

## 21. Cô lập cache và artifact đã biên dịch

Runtime có thể cache module đã resolve, binary đã biên dịch hoặc plugin đã tải. Cache làm tăng tốc nhưng có thể trở thành nguồn tin cậy sai nếu:

- Cache directory cho phép user khác ghi.
- Cache key không bao gồm version/architecture.
- Cache artifact không được xác minh lại.
- Cache giữ bản cũ sau khi policy thu hồi.
- Nhiều user dùng chung cache không có phân quyền.
- Build artifact được tạo từ dependency không đáng tin.

Cache cần:

- Directory permission phù hợp.
- Key gắn với content/version/platform.
- Integrity verification.
- Invalidation khi publisher hoặc version bị thu hồi.
- Tách cache theo trust domain nếu cần.
- Cleanup an toàn, không theo symlink tùy tiện.

Một cache hit chỉ cho biết có artifact phù hợp với key theo cơ chế cache; nó không tự chứng minh artifact được phép thực thi.

## 22. Telemetry và audit cho module loading

Để điều tra một module bất ngờ được nạp, hệ thống cần ghi đủ thông tin để xác định nguồn gốc.

Các trường hữu ích:

- Process/application identity.
- Plugin ID và publisher.
- Module version.
- Resolved absolute path.
- File identity hoặc content hash khi policy cho phép.
- Signature verification result.
- Dependency list hoặc dependency hash.
- Search source/loader configuration.
- API/ABI compatibility result.
- Thời điểm load/unload.
- Kết quả initialization.
- Policy decision và lý do reject.

### 22.1. Theo dõi thay đổi search path

Ghi nhận khi:

- Environment có biến loader bất thường.
- Search directory thay đổi.
- Cấu hình plugin path được cập nhật.
- Module được nạp từ user-writable location.
- Dependency resolve ra vị trí khác baseline.
- Signature hoặc hash không khớp.

Không nên log secret hoặc toàn bộ environment nếu có thể chứa credential. Chỉ ghi các biến và giá trị đã được phép theo chính sách bảo mật.

### 22.2. Audit event trước và sau load

Có thể ghi hai event:

- **Load decision:** module nào được yêu cầu, file nào được chọn, policy nào được áp dụng và quyết định là allow/reject.
- **Load result:** loader thành công/thất bại, initialization status và dependency issue.

Event trước load giúp điều tra quyết định; event sau load giúp phân biệt policy allow với loader failure hoặc initialization failure.

## 23. Phản ứng khi phát hiện module không đáng tin

Nếu phát hiện binary được nạp từ path không được phép hoặc chữ ký không hợp lệ:

1. Không tiếp tục load module đó nếu chưa load.
2. Ghi lại path, hash, publisher và nguồn yêu cầu.
3. Cách ly file hoặc package theo quy trình điều tra.
4. Xác định process và thành phần nào đã nạp nó.
5. Kiểm tra dependency bắc cầu và module liên quan.
6. Thu thập log/audit phù hợp.
7. Thu hồi phiên bản hoặc publisher nếu cần.
8. Nếu code đã chạy trong process, xem xét process đó có thể đã bị xâm phạm.
9. Restart từ binary và cấu hình đã xác minh sau khi xử lý.
10. Kiểm tra persistence hoặc side effect theo phạm vi quyền mà module có thể sử dụng.

Nếu module độc hại đã chạy in-process, chỉ unload module không đủ để khẳng định host sạch. Mã có thể đã sửa state, tạo thread, mở kết nối hoặc ghi dữ liệu trước khi bị phát hiện.

## 24. Kiểm thử search path và plugin loading

Kiểm thử nên xác minh cả trường hợp hợp lệ và trường hợp path bị thao túng.

Các test có thể gồm:

- Cùng tên module xuất hiện ở trusted và untrusted directory.
- Working directory thay đổi.
- Environment chứa biến search path không mong muốn.
- Dependency bắc cầu có bản giả cùng tên.
- Plugin manifest trỏ tới path tương đối.
- Symlink trỏ ra ngoài trusted root.
- File bị thay giữa verify và load.
- Chữ ký sai hoặc publisher không được phép.
- Version hoặc ABI không tương thích.
- Plugin khởi tạo thất bại.
- Plugin tạo callback/thread rồi yêu cầu unload.
- Update bị gián đoạn giữa chừng.

### 24.1. Kiểm tra quyền thư mục

Xác minh:

- User thường không thể ghi vào binary directory.
- User thường không thể thay directory cha.
- Plugin cache không được dùng chung sai cách.
- Temp và upload directory không nằm trong search path.
- Installer đặt owner/ACL đúng.
- Updater chỉ ghi vào staging/installation path được kiểm soát.

### 24.2. Kiểm tra negative case

Một bài test bảo mật phải xác nhận rằng:

- Resolver không chọn binary từ untrusted path.
- Module không được load nếu signature/integrity fail.
- Dependency không được resolve ngoài allowlist.
- Symlink hoặc path traversal bị từ chối theo policy.
- Environment không thể thay search path của process đặc quyền.
- Unload không xảy ra khi còn callback hoặc execution reference.
- Audit ghi rõ lý do từ chối.

## 25. Checklist thiết kế an toàn

Trước khi triển khai dynamic loading hoặc plugin system, hãy kiểm tra:

- [ ] Chỉ load từ trusted root hoặc nguồn đã được phê duyệt.
- [ ] Không dùng current working directory làm search location tin cậy.
- [ ] Search path có thứ tự và phạm vi được kiểm soát.
- [ ] Environment được sanitize theo threat model.
- [ ] Executable và library path được phân biệt rõ.
- [ ] Dependency closure được xác minh.
- [ ] Plugin ID gắn với publisher/trust identity.
- [ ] Signature/hash được xác minh trước khi load.
- [ ] File được load chính là file đã verify.
- [ ] Directory và file không thể bị untrusted user thay thế.
- [ ] Symlink, reparse point và TOCTOU được xử lý.
- [ ] Plugin có API/ABI version và capability policy.
- [ ] In-process plugin chỉ được dùng khi mức tin cậy phù hợp.
- [ ] Code rủi ro được cân nhắc chạy trong process sandbox.
- [ ] IPC được xác thực và validate.
- [ ] Update và rollback có integrity protection.
- [ ] Cache artifact có ownership và invalidation rõ.
- [ ] Module load/unload được audit.
- [ ] Có test với untrusted path và dependency giả.
- [ ] Có quy trình xử lý khi module đã thực thi bị phát hiện không đáng tin.

Checklist này cần được điều chỉnh theo nền tảng và threat model. Không phải mọi ứng dụng đều cần cùng mức sandbox, nhưng mọi ứng dụng nạp code đều cần biết code đó đến từ đâu và được chạy với quyền nào.

## 26. Những ngộ nhận thường gặp

**“Thư viện nằm cạnh executable thì chắc chắn an toàn.”** Không. Thư mục có thể bị ghi bởi user khác, bị thay qua thư mục cha hoặc bị chuyển hướng bằng symlink.

**“Dùng absolute path là đã chống được mọi search path attack.”** Không. Dependency bắc cầu vẫn có thể được tìm theo quy tắc riêng; file cũng có thể bị thay giữa verify và load.

**“Plugin được ký thì không thể độc hại.”** Không. Chữ ký xác minh publisher và integrity theo trust model, không chứng minh hành vi code an toàn.

**“Chỉ cần xác minh plugin chính.”** Không. Dependency closure, helper executable và module được plugin nạp tiếp cũng cần policy.

**“Kiểm tra path rồi load sau đó luôn an toàn.”** Không. Symlink hoặc file có thể bị thay giữa hai thời điểm, tạo TOCTOU.

**“Nạp module xong rồi mới kiểm tra metadata là đủ.”** Không. Load có thể thực thi initializer hoặc code phụ thuộc trước khi host gọi entry point.

**“API allowlist biến plugin native thành sandbox.”** Không. Mã native cùng process thường vẫn có quyền của process và có thể gọi API hệ điều hành trực tiếp.

**“Process riêng tự động có đặc quyền tối thiểu.”** Không. Cần cấu hình identity, filesystem, network, capability và resource limit.

**“Unloading plugin xóa sạch mọi tác động của nó.”** Không. Side effect, thread, callback, file và dữ liệu đã tạo có thể còn tồn tại.

**“Environment chỉ là cấu hình tiện lợi.”** Không. Một số biến có thể ảnh hưởng trực tiếp tới executable hoặc thư viện được nạp.

**“Dependency của thư viện đã cài sẵn luôn đáng tin.”** Không. Nguồn, phiên bản, path và quyền của dependency có thể thay đổi.

**“Cache artifact đã từng được xác minh thì luôn an toàn.”** Không. Cache có thể bị thay, stale hoặc không còn được policy cho phép.

## 27. Câu hỏi tự kiểm tra

**Tình huống 1.** Ứng dụng yêu cầu một thư viện theo tên ngắn. Current directory có file cùng tên và nằm trước thư mục thư viện chính thức trong search order. Rủi ro là gì?

Loader có thể chọn file trong current directory thay vì thư viện chính thức. Nếu file đó do người không đáng tin kiểm soát, đây là một dạng binary planting/search path hijacking.

**Tình huống 2.** Plugin đã được ký nhưng dependency của nó được tìm thấy trong thư mục user-writable. Có thể coi toàn bộ plugin là an toàn không?

Không. Chữ ký của plugin không xác minh dependency được chọn. Cần kiểm tra dependency closure và bảo đảm resolver chỉ chọn file từ nguồn được phép.

**Tình huống 3.** Ứng dụng canonicalize path, kiểm tra file, rồi vài mili giây sau mới load. Attacker có thể thay symlink trong khoảng đó. Đây là vấn đề gì?

Đây là TOCTOU: đối tượng được kiểm tra có thể khác đối tượng được sử dụng. Cần bảo vệ directory, dùng handle-based operation khi có hỗ trợ và ngăn thay file trong khoảng verify/load.

**Tình huống 4.** Một process đặc quyền kế thừa PATH hoặc biến loader từ caller không đáng tin. Cần làm gì?

Tạo environment tối thiểu theo allowlist, loại bỏ biến điều khiển loader không cần thiết và dùng đường dẫn tới executable/module được bảo vệ. Việc này phải xảy ra trước khi loader sử dụng environment.

**Tình huống 5.** Vì sao không nên load plugin chỉ để gọi hàm đọc version bên trong plugin?

Vì quá trình load có thể chạy initializer hoặc dependency code trước khi hàm version được gọi. Nên đọc manifest không thực thi và xác minh trước.

**Tình huống 6.** Plugin native chạy trong process host chỉ được truyền một bảng Host API giới hạn. Điều đó có ngăn plugin độc hại gọi API hệ điều hành không?

Không. Bảng API giới hạn là contract và công cụ kiểm soát chức năng hợp tác, nhưng không phải sandbox cho native code cùng process.

**Tình huống 7.** Vì sao chạy plugin trong process riêng vẫn cần validate IPC?

Worker có thể bị lỗi hoặc bị xâm phạm và gửi message sai, quá lớn, lặp hoặc chứa trạng thái không hợp lệ. Process boundary không thay thế validation và authorization ở protocol.

**Tình huống 8.** Phát hiện một plugin độc hại đã được load rồi unload thành công. Có thể kết luận host đã an toàn không?

Không. Plugin có thể đã tạo thread, sửa memory, ghi file, gửi dữ liệu hoặc tạo persistence. Cần đánh giá process như một môi trường có thể đã bị xâm phạm và phục hồi từ trạng thái tin cậy.

## Tổng kết

Nạp thư viện và plugin là thao tác thực thi code, nên tên module, search path, environment, working directory, dependency, file identity và quyền thư mục đều thuộc bề mặt bảo mật. Search path hijacking, binary planting, dependency confusion, side-loading và TOCTOU có thể khiến loader chọn một binary khác với binary mà ứng dụng dự định sử dụng. Xác minh phải bao gồm cả dependency closure và phải bảo đảm file được kiểm tra chính là file được load.

Chữ ký, hash, allowlist và manifest giúp xác lập nguồn gốc và integrity, nhưng không chứng minh code vô hại. Thư mục cài đặt cần được bảo vệ; environment cần được kiểm soát; path và symlink cần được xử lý theo semantics nền tảng; plugin có mức tin cậy thấp nên được chạy trong process riêng với sandbox và đặc quyền tối thiểu. **Một hệ thống dynamic loading an toàn phải biết chính xác mã nào sẽ được nạp, mã đó đến từ đâu, được chạy với quyền nào và có thể ảnh hưởng tới những tài nguyên nào.**
