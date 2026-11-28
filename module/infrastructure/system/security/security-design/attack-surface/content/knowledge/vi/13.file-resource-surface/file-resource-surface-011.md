# File parser dependency

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao thư viện phân tích tệp và dependency của chúng tạo thành một phần quan trọng của attack surface.
- Kiểm kê parser trực tiếp, parser bắc cầu và các công cụ chuyển đổi được gọi trong luồng xử lý tệp.
- Nhận diện rủi ro từ memory corruption, parser confusion, archive traversal, decompression bomb, XXE, SSRF và denial of service.
- Thiết kế pipeline nhận tệp với allowlist định dạng, xác minh nội dung, sandbox và giới hạn tài nguyên.
- Quản lý phiên bản, lockfile, SBOM, provenance và advisory của dependency.
- Ưu tiên cập nhật thư viện theo khả năng tiếp xúc, mức độ khai thác và quyền runtime.
- Kiểm thử parser bằng dữ liệu biên, corpus, fuzzing và regression test trong phạm vi an toàn.
- Theo dõi dấu hiệu bất thường và ứng phó khi parser hoặc dependency bị khai thác.

## 1. File parser dependency là gì?

Ứng dụng thường phải đọc, kiểm tra, trích xuất, hiển thị hoặc chuyển đổi tệp. Để thực hiện công việc đó, ứng dụng sử dụng parser và thư viện hỗ trợ: image decoder, PDF reader, archive extractor, Office document parser, media codec, XML/JSON/YAML parser, font renderer, OCR engine hoặc công cụ chuyển đổi định dạng.

**File parser dependency** là các thư viện, package, runtime component và chương trình bên ngoài mà ứng dụng dựa vào để phân tích hoặc xử lý nội dung tệp. Chúng có thể được gọi trực tiếp trong code hoặc được kéo vào thông qua framework và dependency khác.

Một file upload có thể đi qua nhiều parser nối tiếp. Ví dụ, ứng dụng nhận một file ZIP, giải nén bằng thư viện archive, đọc CSV bằng parser bảng tính, rồi chuyển dữ liệu thành PDF bằng renderer. Mỗi bước có thể có lỗ hổng, cấu hình riêng, quyền truy cập và giới hạn tài nguyên khác nhau.

Parser thường xử lý dữ liệu có cấu trúc phức tạp do người gửi kiểm soát. Một lỗi trong parser có thể dẫn tới crash, đọc/ghi ngoài vùng nhớ, thực thi mã trong process, truy cập tệp ngoài phạm vi hoặc cạn tài nguyên. Dependency bắc cầu cũng có thể mang lỗ hổng dù ứng dụng không gọi trực tiếp API của thư viện đó.

### 1.1. Vì sao parser là attack surface?

Parser có thể phải xử lý:

- Header, metadata, bảng chỉ mục và cấu trúc lồng nhau.
- Kích thước, offset, length và con trỏ trong định dạng nhị phân.
- Compression, decompression và archive entry.
- Font, ảnh nhúng, script, macro hoặc object liên kết.
- XML entity, external reference và URL.
- Container, codec, profile màu và cấu trúc media.
- Các phiên bản định dạng cũ hoặc phần mở rộng không chuẩn.

Tệp độc hại có thể được tạo có chủ đích để kích hoạt nhánh xử lý ít được kiểm thử. Tệp hợp lệ cũng có thể gây quá tải nếu kích thước hoặc độ phức tạp vượt giới hạn vận hành.

### 1.2. Parser dependency không chỉ là package trong source code

Inventory cần bao gồm:

- Thư viện được khai báo trực tiếp trong manifest.
- Dependency bắc cầu do framework hoặc package khác kéo vào.
- Native library được gọi qua binding hoặc FFI.
- Executable ngoài như converter, OCR, antivirus hoặc media tool.
- Parser tích hợp trong browser engine, office suite hoặc runtime.
- Container base image, OS package và shared library.
- Plugin, codec, extension và module được nạp động.
- Dịch vụ xử lý tệp bên ngoài được gọi qua API.

Một dependency có thể không xuất hiện trong manifest ứng dụng nhưng vẫn tồn tại trong container hoặc máy chủ thông qua package hệ điều hành.

## 2. Luồng xử lý tệp và trust boundary

Một luồng phổ biến:

~~~text
Client / Partner
      |
      v
Upload API / Gateway
      |
      v
Quarantine storage
      |
      v
File identification
      |
      v
Parser / Extractor / Converter
      |
      v
Validation + Malware scan
      |
      v
Accepted storage
      |
      v
Preview / Download / Business workflow
~~~

Ở mỗi bước, xác định dữ liệu đến từ đâu, parser nào xử lý, dependency nào được sử dụng, process chạy với quyền gì và dữ liệu đi tiếp tới đâu.

### 2.1. Các ranh giới quan trọng

1. Từ browser hoặc đối tác vào upload endpoint.
2. Từ request vào vùng lưu trữ tạm.
3. Từ file identification sang parser cụ thể.
4. Từ parser chính sang parser phụ hoặc converter.
5. Từ worker sang filesystem, network, database hoặc object storage.
6. Từ quarantine sang vùng tệp đã được chấp nhận.
7. Từ vùng lưu trữ sang preview, download hoặc hệ thống khác.

Không coi file đã qua upload authentication là file đáng tin. Không coi scanner trả về clean là bằng chứng parser không có lỗ hổng. Malware scanning và parser hardening giải quyết các vấn đề khác nhau.

### 2.2. Actor và nguồn tệp

| Nguồn | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Người dùng | Ảnh đại diện, PDF, tài liệu | Nội dung chủ động, cấu trúc lỗi, file quá lớn |
| Đối tác | Báo cáo, dữ liệu trao đổi | Định dạng khác phiên bản, nguồn bị xâm nhập |
| Nhân viên | Tài liệu nội bộ, import | Tài khoản bị chiếm, thao tác nhầm |
| Hệ thống tự động | Email attachment, job import | Nguồn không đồng nhất, retry và xử lý hàng loạt |
| Kho lưu trữ | Backup, object storage, shared folder | File cũ, dependency cũ, quyền ghi rộng |
| Dịch vụ bên ngoài | OCR, conversion API | Trust, data residency và xử lý lỗi của nhà cung cấp |

### 2.3. Tài sản cần bảo vệ

- Dữ liệu gốc và dữ liệu đã trích xuất.
- Host, container, worker và filesystem.
- Credential, token, private key và service account.
- Object storage, database, queue và cache.
- Tính sẵn sàng của parser service và các hệ thống phụ thuộc.
- Tính toàn vẹn của file, metadata và kết quả phân tích.
- Dependency manifest, lockfile, artifact và build pipeline.
- Log, SBOM, advisory và bằng chứng phục vụ điều tra.

## 3. Kiểm kê parser dependency

Không thể quản lý rủi ro nếu không biết parser nào thực sự chạy trong production.

### 3.1. Inventory theo chức năng

Lập danh sách theo từng loại công việc:

| Chức năng | Ví dụ dependency | Thông tin cần ghi |
|---|---|---|
| Image decoding | Image library, native codec | Format hỗ trợ, version, native dependency |
| PDF parsing/rendering | PDF parser hoặc renderer | JavaScript/action handling, embedded files, font parser |
| Archive extraction | ZIP/TAR/GZIP library | Path handling, symlink, entry count, decompressed size |
| Office documents | OOXML/ODF parser | Macro, embedded object, external relationship |
| XML parsing | XML parser và schema engine | DTD/entity, external resource, limits |
| Media processing | FFmpeg hoặc codec | Codec, demuxer, protocol, build options |
| OCR | OCR engine và language data | Image decoder, model/data version, resource use |
| Font rendering | Font parser/rasterizer | Font format, memory safety, sandbox |
| Conversion | CLI converter hoặc service | Executable, arguments, plugins, filesystem/network access |

Bảng chỉ là ví dụ. Inventory thực tế cần ghi package và phiên bản chính xác, không chỉ tên chức năng.

### 3.2. Dependency trực tiếp và bắc cầu

- **Direct dependency:** được ứng dụng khai báo hoặc gọi trực tiếp.
- **Transitive dependency:** được một dependency khác kéo vào.
- **Native/system dependency:** package hệ điều hành hoặc shared library được runtime nạp.
- **Optional dependency:** chỉ được dùng khi bật một tính năng hoặc format.
- **Dynamic dependency:** plugin, codec hoặc module được nạp lúc chạy.

Một lỗ hổng trong dependency bắc cầu vẫn có thể ảnh hưởng ứng dụng nếu code path dễ bị kích hoạt. Ngược lại, một package có trong image nhưng không được nạp hoặc không nằm trên đường xử lý cần được đánh giá theo khả năng tiếp xúc thực tế.

### 3.3. Inventory tối thiểu

Với mỗi parser dependency, ghi:

- Tên package và ecosystem.
- Phiên bản đang chạy.
- Direct/transitive/native/dynamic.
- Loại file và endpoint có thể kích hoạt.
- Service, container hoặc worker sử dụng.
- Owner kỹ thuật và repository.
- Nguồn package và artifact provenance.
- Advisory/CVE liên quan.
- Cấu hình parser và giới hạn.
- Quyền filesystem, network và secret.
- Phiên bản đã sửa hoặc phương án giảm thiểu.

### 3.4. Xác định code path có thể tiếp cận

Không chỉ dựa vào việc package xuất hiện trong SBOM. Xác định:

- Parser có được import hoặc nạp trong production không?
- Endpoint nào gọi parser?
- Người dùng nào có thể gửi file tới endpoint?
- Có feature flag hoặc tenant setting quyết định parser không?
- Có parser phụ được gọi trong quá trình conversion không?
- Dependency có thể được kích hoạt bởi file type khác tên hoặc nested object không?

Thông tin reachability giúp ưu tiên xử lý, nhưng không nên dùng như lý do bỏ qua một dependency nghiêm trọng nếu đường gọi chưa được chứng minh đầy đủ.

## 4. Nhóm lỗ hổng thường gặp ở parser

| Nhóm | Nguyên nhân | Tác động có thể có |
|---|---|---|
| Memory corruption | Sai length, offset, bounds hoặc lifetime | Crash, memory disclosure, code execution |
| Integer overflow | Kích thước hoặc phép tính offset vượt giới hạn | Cấp phát sai, đọc/ghi ngoài phạm vi |
| Use-after-free | Object bị giải phóng nhưng vẫn được truy cập | Crash hoặc thực thi mã tùy điều kiện |
| Buffer overflow | Ghi dữ liệu vượt vùng nhớ | Crash hoặc code execution |
| Parser confusion | Cấu trúc mơ hồ hoặc xử lý không nhất quán | Bypass kiểm tra, diễn giải sai |
| Path traversal | Archive entry chứa đường dẫn ngoài thư mục đích | Ghi đè hoặc tạo file ngoài phạm vi |
| Decompression bomb | Tỷ lệ nén hoặc số entry bất thường | Cạn CPU, memory và disk |
| XXE / external reference | Parser truy cập entity hoặc tài nguyên ngoài | Đọc file hoặc SSRF |
| SSRF qua converter | Parser/renderer tải URL trong tài liệu | Truy cập dịch vụ nội bộ |
| Logic flaw | Trạng thái, quyền hoặc metadata được diễn giải sai | Bypass policy hoặc lộ dữ liệu |
| Denial of service | Đệ quy sâu, nhiều object hoặc xử lý tốn kém | Dịch vụ mất khả dụng |

Không phải mọi lỗi parser đều dẫn tới RCE. Tác động phụ thuộc loại lỗi, process privilege, sandbox, build flags, runtime và đường khai thác. Cần đánh giá bằng advisory và điều kiện triển khai cụ thể.

## 5. Parser chain và định dạng phức hợp

Một tệp có thể kích hoạt nhiều parser. Ví dụ, một file Office có ảnh nhúng, font, XML, ZIP container và external relationship. Một PDF có thể chứa font, ảnh, embedded file và action. Một video có container, codec, subtitle và metadata.

### 5.1. Nested parser

Lập sơ đồ parser chain:

~~~text
Uploaded document
       |
       v
Container / archive parser
       |
       +----> XML parser
       |
       +----> Image decoder
       |
       +----> Font parser
       |
       +----> Embedded media parser
       |
       v
Document renderer
       |
       v
PDF / preview output
~~~

Mỗi parser phụ cần inventory, version, owner và resource limit. Một dependency được gọi gián tiếp vẫn nằm trong attack surface.

### 5.2. Parser khác nhau có thể hiểu file khác nhau

File extension, MIME type và file signature không luôn thống nhất. Một file có thể chứa nhiều định dạng hoặc có cấu trúc bất thường khiến các parser diễn giải khác nhau.

- Không chọn parser chỉ dựa vào extension do client gửi.
- Xác định format bằng thư viện nhận diện đáng tin và kiểm tra cấu trúc.
- Từ chối hoặc đưa vào review khi tín hiệu format mâu thuẫn.
- Không để gateway và backend chọn parser khác nhau.
- Giới hạn parser fallback; không thử hàng loạt parser cho tới khi một parser chấp nhận.

### 5.3. File polyglot

Polyglot file có thể được diễn giải như nhiều định dạng tùy parser hoặc ngữ cảnh. Việc một parser nhận dạng được định dạng không chứng minh file vô hại.

Nếu nghiệp vụ không cần file đa định dạng, từ chối các trường hợp không rõ ràng. Nếu cần, xác định parser chính, cách xử lý dữ liệu dư và quy tắc phục vụ file.

## 6. Archive extraction và path handling

Archive parser thường có quyền ghi nhiều file ra filesystem. Sai sót trong xử lý đường dẫn có thể làm file được ghi ra ngoài thư mục đích.

### 6.1. Path traversal trong archive

Archive entry có thể chứa path tuyệt đối, thành phần `..`, separator khác nền tảng hoặc symlink. Không nối trực tiếp tên entry vào destination path.

Kiểm soát:

- Giải nén vào thư mục tạm riêng, không nằm trong web root.
- Chuẩn hóa đường dẫn theo nền tảng đích.
- Kiểm tra canonical destination vẫn nằm dưới extraction root.
- Từ chối absolute path, traversal segment và đường dẫn không hợp lệ.
- Xử lý symlink/hardlink theo policy; thường từ chối nếu không cần.
- Không ghi đè file hệ thống hoặc file đã tồn tại ngoài policy.
- Chỉ publish kết quả sau khi hoàn tất xác minh.

### 6.2. Giới hạn archive

Giới hạn:

- Tổng số entry.
- Kích thước từng entry.
- Tổng kích thước sau giải nén.
- Tỷ lệ nén.
- Độ sâu archive lồng nhau.
- Độ dài tên và path.
- Số lượng symlink và loại entry.
- Thời gian giải nén và dung lượng disk.

Không chỉ kiểm tra compressed size. Một archive nhỏ có thể mở rộng thành dữ liệu rất lớn.

### 6.3. Xử lý lỗi giữa chừng

Nếu extraction thất bại, dọn dẹp thư mục tạm theo cách an toàn và giữ log cần thiết. Không để file một phần xuất hiện trong vùng accepted hoặc bị phục vụ như kết quả hợp lệ.

## 7. XML, PDF, Office và media parser

### 7.1. XML parser

Nếu không cần DTD hoặc external entity, tắt chúng. Hạn chế parser truy cập filesystem và network; giới hạn kích thước, số node, độ sâu và entity expansion. Schema validation không thay thế xác minh nguồn và authorization.

### 7.2. PDF parser và renderer

PDF có thể chứa JavaScript, action, embedded file, link, form, font và ảnh. Tùy chức năng, xác định có cần hỗ trợ các tính năng này không.

- Chỉ bật tính năng cần thiết.
- Cập nhật parser và renderer.
- Render trong sandbox với filesystem và network hạn chế.
- Giới hạn page count, object count, font, image dimensions và thời gian.
- Không mở PDF không tin cậy trực tiếp trên máy phân tích có quyền cao.
- Kiểm tra link và embedded file trước khi cung cấp preview hoặc download.

### 7.3. Office document parser

Định dạng Office hiện đại thường là container ZIP chứa XML và các tài nguyên liên quan. Kiểm soát cả archive parser lẫn XML parser và thành phần xử lý embedded object.

- Xác định chính sách macro và active content.
- Hạn chế external relationship và remote template.
- Kiểm tra embedded object theo nhu cầu.
- Giới hạn số sheet, slide, object và kích thước.
- Dùng converter cập nhật trong môi trường cách ly.

### 7.4. Image và font parser

Image decoder và font rasterizer thường xử lý cấu trúc nhị phân phức tạp. Giới hạn width, height, pixel count, frame count, metadata và memory. Với font không tin cậy, render trong process cách ly và tránh nạp font trực tiếp vào tiến trình có quyền cao.

### 7.5. Media parser và codec

Media tool có thể hỗ trợ nhiều demuxer, codec và protocol. Chỉ bật format cần thiết, cập nhật build, tắt protocol không cần, giới hạn duration, resolution, frame rate, stream count và output size. Không cho media metadata quyết định URL hoặc file path mà process truy cập.

## 8. Cách ly parser và quyền runtime

Parser nên được xem như một thành phần có thể bị khai thác khi xử lý dữ liệu không tin cậy.

### 8.1. Least privilege

Process parser chỉ nên có:

- Quyền đọc file đầu vào trong vùng quarantine.
- Quyền ghi vào thư mục output tạm riêng.
- Quyền truy cập storage hoặc queue cần thiết.
- Không có quyền quản trị host.
- Không đọc secret, credential hoặc file cấu hình không cần.
- Không truy cập socket hoặc metadata endpoint không cần thiết.

Dùng service account riêng cho parser worker và tách quyền giữa upload service, scanner, converter và publisher.

### 8.2. Sandbox/container

Cân nhắc process/container/VM riêng tùy mức rủi ro. Cấu hình:

- Filesystem read-only ngoài workspace tạm.
- Không chạy privileged container.
- Drop capabilities không cần.
- Seccomp/AppArmor/SELinux hoặc cơ chế tương đương khi nền tảng hỗ trợ.
- Network egress mặc định bị chặn.
- CPU, memory, process count và disk quota.
- Timeout và cơ chế kill worker.
- Không mount Docker socket, host path hoặc secret không cần.

Container giúp giảm blast radius nhưng không phải ranh giới tuyệt đối. Kernel, runtime và cấu hình host vẫn cần được bảo vệ.

### 8.3. Egress restriction

Parser và converter thường không cần truy cập Internet. Chặn network mặc định; nếu cần tải resource, chỉ cho phép proxy/host cụ thể. Điều này giúp giảm SSRF và ngăn parser bị khai thác gọi ra ngoài.

### 8.4. Không thực thi tệp để phân tích

Tránh mở tệp không tin cậy bằng ứng dụng desktop hoặc chạy macro/script để “xem nội dung”. Dùng parser headless, sandbox hoặc dịch vụ phân tích đã được phê duyệt. Analyst cần xem preview đã render trong môi trường cô lập.

## 9. Dependency supply chain và provenance

Rủi ro không chỉ nằm trong parser code. Package có thể bị thay thế, artifact bị giả mạo hoặc dependency bị kéo từ nguồn không đáng tin.

### 9.1. Nguồn package

- Dùng registry/repository được tổ chức phê duyệt.
- Hạn chế package source không xác định.
- Kiểm soát namespace và tên package để giảm dependency confusion.
- Không tải binary parser tùy tiện trong lúc build hoặc runtime.
- Xác minh chữ ký hoặc checksum khi hệ sinh thái cung cấp.
- Ghi nhận nguồn, version và thời điểm lấy artifact.

### 9.2. Lockfile và version pinning

Lockfile giúp tái lập dependency tree và giảm thay đổi ngoài dự kiến. Pinning không có nghĩa giữ phiên bản lỗi thời vô thời hạn.

- Commit lockfile theo quy ước dự án.
- Review diff khi dependency tree thay đổi.
- Kiểm tra cả transitive dependency.
- Dùng version range có chủ đích.
- Có quy trình update và rollback.
- Tránh dùng tag mutable hoặc artifact không xác định trong production.

### 9.3. SBOM

Software Bill of Materials (SBOM) liệt kê thành phần phần mềm và dependency trong artifact hoặc hệ thống. SBOM giúp xác định parser nào bị ảnh hưởng khi có advisory mới.

SBOM nên được tạo cho build/deployment cần quản lý và gắn với artifact version. Kiểm tra độ bao phủ của native library, OS package và binary ngoài; SBOM thiếu thành phần không thể chứng minh hệ thống không bị ảnh hưởng.

### 9.4. Provenance và build integrity

Ghi nhận artifact được build từ source, pipeline và dependency nào. Bảo vệ CI/CD, runner, signing key và artifact repository. Với parser binary hoặc native library, xác minh nguồn build và chữ ký theo quy trình của tổ chức.

Không dùng checksum tải từ cùng một nguồn chưa được xác minh như bằng chứng độc lập về tính toàn vẹn.

## 10. Vulnerability management cho parser dependency

Khi xuất hiện CVE hoặc advisory, cần xác định phiên bản, điều kiện khai thác và mức độ tiếp xúc của hệ thống.

### 10.1. Nguồn thông tin

Theo dõi:

- Security advisory của nhà cung cấp.
- CVE và cơ sở dữ liệu lỗ hổng phù hợp.
- Package ecosystem advisory.
- OS/vendor bulletin.
- Container image scan và dependency scanner.
- Thông báo end-of-life và unsupported version.
- Release note của parser và converter.

Không chỉ dựa vào điểm CVSS. Cần xem exploitability, file format được nhận, endpoint exposure, parser reachability và quyền runtime.

### 10.2. Ưu tiên xử lý

Đánh giá theo:

1. Có phiên bản bị ảnh hưởng trong production không?
2. Parser có được nạp và có đường gọi thực tế không?
3. Người dùng hoặc đối tác có thể cung cấp file kích hoạt không?
4. Lỗ hổng có public exploit hoặc dấu hiệu khai thác thực tế không?
5. Tác động có thể xảy ra với quyền của process là gì?
6. Có sandbox, egress restriction và resource limits không?
7. Có bản vá hoặc mitigation được nhà cung cấp xác nhận không?

Một parser công khai nhận file trực tiếp và có RCE cần ưu tiên cao hơn thư viện không được nạp trong môi trường production, nhưng vẫn cần xác minh đầy đủ.

### 10.3. Reachability không phải miễn trừ tự động

Dependency scanner có thể báo lỗ hổng nhưng không biết code path có được gọi hay không. Reachability analysis hỗ trợ ưu tiên, nhưng kết luận “không reachable” cần bằng chứng về build, runtime, plugin và tính năng bật. Dynamic loading hoặc parser phụ có thể làm phân tích tĩnh thiếu sót.

### 10.4. Mitigation khi chưa thể vá ngay

- Tắt format hoặc feature bị ảnh hưởng.
- Từ chối loại file có thể kích hoạt lỗi.
- Chuyển xử lý sang sandbox cô lập hơn.
- Giảm quyền filesystem và network.
- Thêm giới hạn resource.
- Chặn endpoint hoặc nguồn file rủi ro.
- Theo dõi advisory và lên lịch cập nhật khẩn.

Mitigation phải có owner, thời hạn và tiêu chí gỡ bỏ. Không coi workaround tạm thời là thay thế lâu dài cho bản vá.

## 11. Patch, upgrade và tương thích

### 11.1. Quy trình cập nhật

1. Xác định parser, version và dependency tree bị ảnh hưởng.
2. Đọc advisory/release note và phiên bản đã sửa.
3. Kiểm tra breaking change, native ABI và runtime compatibility.
4. Cập nhật dependency và lockfile trong branch được review.
5. Chạy unit, integration, parser regression và security tests.
6. Build artifact mới và tạo SBOM.
7. Deploy theo rollout có kiểm soát.
8. Theo dõi crash, parse failure, latency và output correctness.
9. Xác minh phiên bản cũ đã được loại khỏi production hoặc có exception được phê duyệt.

### 11.2. Không chỉ cập nhật package trực tiếp

Một parser có thể phụ thuộc vào native library hoặc OS package. Nâng cấp wrapper package nhưng giữ binary cũ có thể không loại bỏ lỗ hổng.

Kiểm tra dependency tree, container image, shared library, system package và executable được gọi ở runtime.

### 11.3. End-of-life

Parser không còn được hỗ trợ sẽ không nhận bản vá bảo mật. Lập kế hoạch thay thế hoặc cô lập; ghi rõ owner, ngày kết thúc hỗ trợ và biện pháp giảm thiểu. Không tiếp tục dùng phiên bản EOL chỉ vì hiện tại không thấy advisory.

## 12. Kiểm thử parser và dependency

### 12.1. Unit và regression tests

Tạo bộ kiểm thử cho:

- File hợp lệ theo từng format được hỗ trợ.
- File lỗi header hoặc cấu trúc.
- Metadata thiếu, trùng hoặc mâu thuẫn.
- Kích thước và độ sâu ở biên.
- Archive có path bất thường.
- Parser timeout hoặc out-of-memory handling.
- File polyglot hoặc format mismatch.
- Error path và cleanup.
- Phiên bản dependency mới so với output mong đợi.

Regression corpus cần được lưu an toàn, có nguồn gốc rõ và không chứa dữ liệu khách hàng không được phép.

### 12.2. Fuzz testing

Fuzzing có thể tìm lỗi parser bằng cách tạo biến thể input và quan sát crash, hang hoặc hành vi bất thường.

- Fuzz trong môi trường cô lập.
- Dùng corpus phù hợp với định dạng.
- Đặt CPU, memory và thời gian giới hạn.
- Thu thập crash artifact và stack trace trong môi trường kiểm soát.
- Loại bỏ dữ liệu nhạy cảm khỏi corpus.
- Chuyển crash tái hiện được thành regression test.
- Không fuzz dịch vụ bên thứ ba hoặc production ngoài phạm vi phê duyệt.

### 12.3. Differential testing

Nếu nhiều parser xử lý cùng format, so sánh kết quả để phát hiện parser differential. Khác biệt có thể là hành vi hợp lệ theo chuẩn, nhưng cũng có thể tạo bypass nếu một lớp kiểm tra file và lớp khác sử dụng nó.

### 12.4. Dependency testing

Kiểm tra:

- Phiên bản thực tế được nạp.
- Native library được liên kết.
- Cấu hình compile/build flags.
- Plugin và codec bật.
- Sandbox và quyền runtime.
- Advisory đã được khắc phục.
- SBOM tương ứng với artifact đang deploy.

## 13. Logging, monitoring và incident response

### 13.1. Sự kiện cần ghi

- File ID và hash/checksum.
- Format nhận diện và parser được chọn.
- Parser/dependency version và worker image.
- Thời điểm bắt đầu/kết thúc và kết quả xử lý.
- Kích thước, số page/entry/frame ở mức cần thiết.
- Resource usage, timeout và parser error code.
- Nguồn upload, principal, tenant và correlation ID.
- Scanner verdict và trạng thái quarantine/accepted.
- Dependency advisory, patch và rollout status.

Không ghi toàn bộ nội dung file hoặc dữ liệu nhạy cảm vào log. Hash file có thể hỗ trợ tương quan nhưng cần cân nhắc khả năng suy đoán nội dung với tệp phổ biến.

### 13.2. Dấu hiệu cần cảnh báo

- Parser crash hoặc restart tăng đột biến.
- CPU, memory hoặc disk tăng bất thường khi xử lý một format.
- File cùng hash được gửi nhiều lần với biến thể khác.
- Nhiều file bị từ chối bởi parser hoặc scanner.
- Parser cố mở file path hoặc kết nối mạng ngoài policy.
- Dependency version trong production khác SBOM đã phê duyệt.
- Package hoặc binary mới xuất hiện ngoài quy trình.
- Advisory nghiêm trọng ảnh hưởng parser đang exposed.
- Queue backlog hoặc dead-letter tăng mạnh sau một loại file.

### 13.3. Ứng phó sự cố parser

1. Xác định parser, version, endpoint, format và worker bị ảnh hưởng.
2. Cách ly file hoặc job nghi vấn; giữ hash, log và metadata.
3. Dừng hoặc giới hạn parser/feature bị ảnh hưởng nếu cần.
4. Kiểm tra process, filesystem, network, credential và secret có thể bị truy cập.
5. Xác định file nào đã được xử lý bởi phiên bản dễ bị tổn thương.
6. Thu hồi credential nếu có dấu hiệu truy cập trái phép.
7. Vá dependency hoặc áp dụng mitigation do nhà cung cấp xác nhận.
8. Rebuild image, tạo SBOM mới và deploy bản đã xác minh.
9. Kiểm tra dữ liệu output, file được ghi và khả năng lây lan sang service khác.
10. Xác minh parser cũ không còn được sử dụng và cập nhật inventory.

Nếu có dấu hiệu memory corruption dẫn tới code execution, xử lý worker như workload có thể đã bị xâm nhập, không chỉ là lỗi file.

## 14. Ví dụ: xử lý PDF và ảnh tải lên

Một nền tảng nhận PDF và ảnh từ người dùng để tạo preview. Pipeline dùng file identification, antivirus, PDF renderer và image decoder.

### 14.1. Inventory

| Thành phần | Vai trò | Kiểm soát |
|---|---|---|
| Upload API | Nhận file | Authentication, quota và giới hạn body |
| File identifier | Nhận diện format | Không tin extension/MIME từ client |
| Antivirus | Quét nội dung | Signature update và trạng thái lỗi riêng |
| PDF parser/renderer | Tạo preview | Version, sandbox, page/time limit |
| Image decoder | Resize/convert ảnh | Pixel/frame limit, memory và timeout |
| Object storage | Lưu file gốc và preview | Private bucket, quyền tách biệt |
| Preview service | Trả nội dung đã xử lý | Authorization và safe content headers |

### 14.2. Luồng xử lý

1. API xác thực user và kiểm tra quyền upload.
2. File được lưu vào quarantine với ID do server tạo.
3. File identifier xác định format và từ chối file mâu thuẫn.
4. Scanner xử lý theo policy; error/timeout không được coi là clean.
5. PDF hoặc image worker chạy trong container riêng, không có egress và không có secret.
6. Worker áp dụng giới hạn page, pixel, memory, CPU, thời gian và output.
7. Output được kiểm tra, gắn với file gốc và chuyển sang accepted storage.
8. Preview API kiểm tra quyền trước khi trả nội dung.
9. Log ghi parser version, file hash, verdict và kết quả.

### 14.3. Khi có advisory nghiêm trọng

Nếu PDF renderer có lỗ hổng ảnh hưởng phiên bản đang chạy:

- Xác định worker image và file nào đã đi qua renderer.
- Tạm tắt PDF preview hoặc chỉ nhận format khác nếu cần.
- Áp dụng sandbox/egress mitigation đã được xác nhận.
- Cập nhật renderer cùng native dependencies.
- Rebuild container và tạo SBOM mới.
- Chạy regression corpus và triển khai có kiểm soát.
- Xác minh worker cũ đã bị loại khỏi production.

### 14.4. Kết quả mong đợi

Tệp chưa được xác minh không thể truy cập từ vùng accepted. Parser không có quyền quản trị hoặc secret không cần thiết. Lỗ hổng dependency có thể được truy ngược tới endpoint, file format, worker image và phiên bản cụ thể.

## 15. Sai lầm thường gặp

- **Chỉ kiểm tra dependency trực tiếp:** bỏ sót native và transitive dependency.
- **Tin extension hoặc MIME type:** chọn sai parser hoặc bỏ qua file format thực tế.
- **Coi antivirus thay thế parser hardening:** scanner không loại bỏ lỗi memory safety hoặc parser logic.
- **Chỉ cập nhật wrapper package:** native library hoặc OS package dễ tổn thương vẫn tồn tại.
- **Dùng lockfile nhưng không cập nhật:** tái lập một dependency tree đã lỗi thời.
- **Không có SBOM:** khó xác định hệ thống nào bị ảnh hưởng khi có advisory.
- **Chỉ nhìn CVSS:** bỏ qua parser có exposed path hoặc exploit đang được sử dụng.
- **Tin file nội bộ:** dữ liệu trong queue, cache hoặc storage vẫn có thể bắt nguồn từ user.
- **Chạy parser với quyền cao:** lỗi parser có thể truy cập secret và tài nguyên rộng.
- **Cho parser truy cập Internet:** tăng nguy cơ SSRF và data exfiltration.
- **Không giới hạn decompression:** archive nhỏ có thể gây cạn disk hoặc memory.
- **Không inventory parser phụ:** PDF/Office/media có thể kích hoạt nhiều dependency.
- **Không kiểm thử sau nâng cấp:** thay đổi parser có thể làm sai output hoặc tạo regression.
- **Retry vô hạn file lỗi:** một file có thể gây queue backlog và chi phí tăng.
- **Không theo dõi phiên bản runtime:** manifest không phản ánh binary thực sự được nạp.

## 16. Checklist rà soát File parser dependency

- [ ] Tất cả parser, converter, codec và native library được kiểm kê.
- [ ] Direct, transitive, OS, dynamic và optional dependency được ghi nhận.
- [ ] Mỗi dependency có owner, version, source và service sử dụng.
- [ ] Endpoint và file format có thể kích hoạt parser được xác định.
- [ ] Parser chain và dependency phụ được lập sơ đồ.
- [ ] File type được xác minh bằng nội dung; không chỉ tin extension/MIME.
- [ ] Format không cần thiết bị từ chối.
- [ ] Archive path, symlink, entry count và decompressed size được giới hạn.
- [ ] XML external entity và remote resource được tắt hoặc kiểm soát.
- [ ] PDF, Office, image, font và media feature được giới hạn theo nhu cầu.
- [ ] Parser chạy với identity riêng và least privilege.
- [ ] Sandbox/container có filesystem, network và resource restriction phù hợp.
- [ ] Secret và credential không được mount vào parser nếu không cần.
- [ ] Lockfile và package source được quản lý; artifact có provenance.
- [ ] SBOM bao gồm parser và native/system dependency quan trọng.
- [ ] Advisory được theo dõi và ưu tiên theo exposure, reachability và impact.
- [ ] Có quy trình patch, upgrade, rollback và xử lý EOL.
- [ ] Regression test và fuzzing chạy trong môi trường cô lập.
- [ ] Log ghi parser version, file hash, verdict và kết quả mà không lưu nội dung nhạy cảm.
- [ ] Có alert cho crash, resource spike, egress bất thường và dependency drift.
- [ ] Có quy trình cách ly file, worker và ứng phó khi parser bị khai thác.

## Kết luận

File parser dependency tạo thành một phần của attack surface vì ứng dụng giao dữ liệu có cấu trúc phức tạp cho thư viện và công cụ xử lý. Rủi ro có thể đến từ parser trực tiếp, dependency bắc cầu, native library, converter hoặc parser phụ trong chuỗi xử lý. Quản lý an toàn cần inventory theo runtime, kiểm soát định dạng và parser chain, giới hạn tài nguyên, sandbox với quyền tối thiểu, SBOM/provenance và quy trình cập nhật theo advisory. Khi mỗi parser được gắn với endpoint, file format, owner và phiên bản đang chạy, tổ chức có thể đánh giá exposure chính xác hơn và giảm tác động khi dependency có lỗ hổng.

