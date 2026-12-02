# Rà soát thành phần phụ thuộc và danh mục thành phần phần mềm

## 1. Vì sao phải rà soát dependency trước khi triển khai?

Một ứng dụng thường được tạo từ nhiều thành phần do các nhóm khác nhau phát triển: thư viện mã nguồn mở, package nội bộ, framework, runtime, hệ điều hành nền, base image, plugin, công cụ build và các binary được đóng gói sẵn. Mỗi thành phần có thể mang theo lỗi bảo mật, giấy phép sử dụng, nguồn gốc và chu kỳ hỗ trợ riêng. Một lỗ hổng trong thư viện gián tiếp hoặc package của base image vẫn có thể ảnh hưởng đến ứng dụng dù nhóm phát triển không trực tiếp thêm thành phần đó.

Rà soát dependency (dependency review) là quá trình nhận diện, đánh giá và kiểm soát các thành phần mà artifact phụ thuộc trước khi đưa vào môi trường đích. Danh mục thành phần phần mềm (Software Bill of Materials - SBOM) là bản ghi có cấu trúc về các thành phần, phiên bản, quan hệ phụ thuộc và metadata liên quan trong một sản phẩm hoặc artifact.

SBOM giúp trả lời câu hỏi “phần mềm này được tạo từ những gì?”. Nó tạo dữ liệu đầu vào cho việc phát hiện lỗ hổng, đánh giá giấy phép, truy vết nguồn gốc và phản ứng khi một package bị công bố sự cố. Tuy nhiên, SBOM tự nó không chứng minh phần mềm an toàn, không thay thế vulnerability scan và cũng không xác nhận một lỗ hổng có thể khai thác trong đường chạy thực tế.

Ví dụ, một dịch vụ orders-api dùng thư viện HTTP trực tiếp, thư viện đó lại phụ thuộc vào một package xử lý URL. Package gián tiếp có thể chứa lỗ hổng được công bố sau khi image đã phát hành. Nếu nhóm chỉ kiểm tra các package khai báo trực tiếp, họ có thể bỏ sót thành phần gây rủi ro. SBOM với dependency graph giúp truy ngược package đó thuộc nhánh nào và artifact nào đang chứa nó.

Rà soát dependency trước triển khai cần xác định:

- Artifact chính xác được tạo từ source revision và dependency nào?
- Những package trực tiếp, gián tiếp, build-time và runtime nào được đóng gói?
- Thành phần có nguồn từ registry hoặc nhà cung cấp đáng tin cậy không?
- Có lỗ hổng đã biết, package độc hại, package bị bỏ hỗ trợ hoặc phiên bản không còn an toàn không?
- Giấy phép của từng thành phần có phù hợp với cách phân phối sản phẩm không?
- Có SBOM gắn với đúng artifact digest và có thể truy xuất sau khi phát hành không?
- Lỗ hổng nào cần chặn release, lỗ hổng nào có thể giảm thiểu và ai chịu trách nhiệm xử lý?
- Khi một CVE mới xuất hiện, nhóm có thể tìm nhanh mọi artifact và môi trường đang chứa thành phần bị ảnh hưởng không?

## 2. Phân loại các thành phần trong chuỗi phần mềm

Một dependency inventory tốt cần bao phủ nhiều hơn danh sách package trong file manifest của ứng dụng.

| Nhóm thành phần | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Direct dependency | Thư viện được khai báo trực tiếp trong project | API, phiên bản, lỗ hổng và giấy phép |
| Transitive dependency | Package được kéo vào bởi dependency khác | Khó nhận biết, có thể nằm sâu trong cây phụ thuộc |
| Runtime dependency | Thư viện được nạp khi ứng dụng chạy | Có thể trực tiếp mở rộng bề mặt tấn công |
| Build dependency | Compiler, plugin, build tool, package dùng khi biên dịch | Có thể làm nhiễm artifact hoặc pipeline |
| Test/development dependency | Framework test, linter, tool phát triển | Ít khi vào runtime image nhưng vẫn có quyền trong CI |
| Base image và OS package | Linux distribution, libc, shell, CA bundle | Lỗ hổng ở tầng nền và vòng đời hỗ trợ |
| Vendored/bundled code | Mã nguồn hoặc binary được chép trực tiếp vào repository | Scanner package có thể không nhận diện được |
| Plugin/extension | Plugin của server, agent hoặc nền tảng | Có thể được tải động và không xuất hiện trong image |
| External service/client | SDK hoặc client gọi dịch vụ bên ngoài | Rủi ro contract, credential, quota và nguồn cung cấp |
| Firmware/native binary | Binary, driver hoặc thư viện native | Khó truy vết phiên bản và nguồn build |

### Direct và transitive dependency

Direct dependency được project khai báo rõ. Transitive dependency được kéo vào bởi một package khác. Khi nâng một direct dependency, nhiều transitive dependency có thể thay đổi theo. Cần lưu dependency graph hoặc ít nhất quan hệ cha-con để biết package nào đưa một thành phần vào artifact.

Không nên chỉ dựa vào tên package. Hai package có thể trùng tên ở registry khác nhau; cùng tên nhưng khác namespace hoặc ecosystem có thể là thành phần khác. Nên ghi hệ sinh thái, namespace, version, supplier và định danh chuẩn hóa như Package URL (purl) khi có thể.

### Build-time và runtime

Một package chỉ dùng trong build có thể không nằm trong runtime artifact, nhưng vẫn có quyền đọc source, truy cập registry hoặc sử dụng secret trong pipeline. Vì vậy, build dependency vẫn cần được kiểm soát theo rủi ro chuỗi cung ứng. Ngược lại, package runtime trong container có thể không xuất hiện trong manifest của ứng dụng nếu nó đến từ base image hoặc được cài ở một bước build khác.

Cần xác định rõ SBOM mô tả source tree, build environment, package đã resolve, image cuối cùng hay phần mềm đang chạy. Những phạm vi này không tương đương nhau.

## 3. SBOM chứa thông tin gì?

SBOM là tài liệu có cấu trúc, có thể được máy đọc và xử lý tự động. Một bản ghi thành phần thường bao gồm:

- Tên package hoặc component.
- Phiên bản hoặc định danh phiên bản.
- Supplier, publisher hoặc nhà cung cấp nếu biết.
- Package URL (purl), CPE hoặc external reference phù hợp.
- Hash của file hoặc component để định danh nội dung.
- Giấy phép khai báo và giấy phép được phát hiện.
- Quan hệ dependency: thành phần nào phụ thuộc vào thành phần nào.
- Metadata tài liệu: người/tổ chức tạo, thời điểm tạo, tool và phiên bản tool.
- Metadata sản phẩm: tên sản phẩm, phiên bản, artifact hoặc release được mô tả.
- Thông tin nguồn gốc hoặc external reference để truy xuất chi tiết.

SBOM cần phản ánh đúng phạm vi. Nếu chỉ liệt kê direct dependency, phải ghi rõ giới hạn đó. Nếu không nhận diện được binary hoặc package trong image, không nên tuyên bố SBOM đầy đủ tuyệt đối.

### Định danh component

Tên và version có thể không đủ để phân biệt package. PURL cung cấp định danh theo hệ sinh thái, namespace, tên và version. CPE thường được dùng trong hệ thống nhận diện sản phẩm và đối chiếu lỗ hổng. Hash giúp xác nhận nội dung file hoặc artifact không bị thay đổi.

Không phải mọi component đều có đủ purl, CPE hoặc hash. Khi thiếu định danh, cần lưu tên gốc, nguồn package, file path, supplier và bằng chứng nhận diện để hỗ trợ đối chiếu thủ công.

### SBOM và dependency graph

Một danh sách phẳng cho biết những component nào tồn tại nhưng không cho biết chúng được đưa vào bởi dependency nào. Dependency graph cho phép lần theo đường dẫn từ ứng dụng đến package bị ảnh hưởng. Điều này hữu ích khi cần quyết định nâng package cha, thay package con hay loại bỏ một nhánh không cần thiết.

## 4. Các định dạng SBOM phổ biến

Hai định dạng được sử dụng rộng rãi là SPDX và CycloneDX.

| Định dạng | Đơn vị phát triển/định hướng | Điểm mạnh thường dùng |
|---|---|---|
| SPDX | Linux Foundation; tiêu chuẩn ISO/IEC 5962 | Thông tin component, license, copyright, package và quan hệ |
| CycloneDX | OWASP | SBOM, dependency graph, metadata và use case phân tích chuỗi cung ứng |
| Định dạng riêng của công cụ | Nhà cung cấp scanner/build platform | Tích hợp thuận tiện trong cùng hệ sinh thái nhưng có thể giảm khả năng trao đổi |

SPDX phù hợp khi cần mô tả package, license, file, snippet và thông tin pháp lý chi tiết. CycloneDX thường được dùng trong quy trình quản lý rủi ro thành phần và có thể biểu diễn component, dependency, service và thông tin liên quan. Cả hai đều có thể được xuất ở dạng JSON, XML hoặc các dạng được đặc tả hỗ trợ.

Không nên chọn định dạng chỉ theo tên công cụ. Cần kiểm tra consumer downstream có đọc được định dạng, phiên bản schema và trường metadata cần thiết hay không. Nếu tổ chức dùng nhiều công cụ, có thể chuẩn hóa một định dạng chính và duy trì khả năng chuyển đổi có kiểm chứng.

### Metadata tài liệu và tính mới

SBOM nên có document ID hoặc serial number, thời điểm tạo, tên tool và phiên bản tool, sản phẩm được mô tả, version và artifact reference. Nếu artifact thay đổi, SBOM cũ không còn mô tả chính xác artifact mới. Cần tạo SBOM mới cho mỗi artifact bất biến hoặc mỗi release candidate theo chính sách.

Không nên tái sử dụng SBOM chỉ vì source version vẫn giữ nguyên. Base image, package registry, build argument hoặc bước đóng gói có thể thay đổi dù source code không đổi.

## 5. Tạo SBOM từ artifact thực tế

Có hai cách tiếp cận thường gặp:

- **Source/build-based SBOM:** phân tích manifest, lockfile, source tree và môi trường build để liệt kê dependency đã khai báo hoặc được resolve.
- **Artifact/image-based SBOM:** phân tích package và file có trong binary, archive hoặc container image cuối cùng.

Source-based SBOM có thể hiểu dependency graph và thông tin package manager tốt. Artifact-based SBOM cho biết những gì thực sự được đóng gói, gồm OS package, binary và file được copy vào image. Mỗi cách có thể bỏ sót thông tin mà cách kia nhìn thấy.

Thực hành tốt là kết hợp các nguồn phù hợp:

1. Thu thập manifest và lockfile đã được review.
2. Xác định dependency graph sau khi resolve.
3. Tạo SBOM từ source/build để giữ quan hệ package và dependency.
4. Tạo SBOM từ artifact cuối để kiểm tra component thực tế được đóng gói.
5. So sánh khác biệt giữa hai kết quả và giải thích component bổ sung hoặc bị thiếu.
6. Gắn SBOM với artifact digest, source revision, build ID và release ID.
7. Lưu tài liệu cùng artifact hoặc trong evidence store có thể truy xuất.

### Container image

Với container, cần kiểm tra cả:

- Base image và image digest.
- OS package được cài qua package manager.
- Runtime và thư viện hệ thống.
- Application package và dependency đã bundle.
- Binary copy từ stage khác.
- File được thêm thủ công trong Dockerfile hoặc build script.
- Plugin hoặc agent được tải khi container khởi động.

Multi-stage build có thể làm build tool không xuất hiện trong runtime image, nhưng chúng vẫn thuộc chuỗi cung ứng build. Nên có inventory riêng cho môi trường build và SBOM cho image cuối.

### Binary và package không có metadata

Một số file được copy trực tiếp hoặc vendor đóng gói mà không có manifest. Có thể dùng file hash, tên file, version string, package database, symbol hoặc thông tin supplier để nhận diện. Những component chưa xác định cần được đánh dấu rõ, có owner và quy trình xử lý; không bỏ qua chỉ vì scanner không phân loại được.

## 6. Giữ dependency graph có thể tái lập

Kết quả build cần có khả năng tái lập và giải thích. Nếu cùng source revision nhưng mỗi lần build resolve một phiên bản dependency khác nhau, SBOM và artifact có thể thay đổi mà không có code review tương ứng.

Các thực hành quan trọng:

- Dùng lockfile của package manager để cố định dependency graph đã resolve.
- Pin phiên bản base image và dependency quan trọng; với image nên dùng digest khi cần tính bất biến.
- Xác minh hash hoặc checksum khi tải package từ nguồn ngoài.
- Dùng registry nội bộ hoặc proxy có kiểm soát nếu tổ chức cần quản lý nguồn package.
- Hạn chế wildcard version và floating tag trong release build.
- Ghi lại toolchain, compiler, build arguments và build environment.
- Tách quyền truy cập registry publish khỏi quyền tải package.
- Review thay đổi lockfile như thay đổi mã nguồn.
- Có quy trình cập nhật dependency định kỳ để không giữ phiên bản cũ vô thời hạn.

Pinning không có nghĩa đóng băng dependency mãi mãi. Cần cập nhật có chủ đích, kiểm thử và ghi nhận thay đổi. Lockfile giúp biết chính xác build đã dùng gì; nó không tự chứng minh package an toàn.

### Registry và nguồn package

Ưu tiên registry chính thức hoặc registry nội bộ đã được quản lý. Kiểm tra namespace, publisher, chữ ký hoặc metadata xác thực nếu hệ sinh thái hỗ trợ. Cảnh giác với dependency confusion, typosquatting, package có tên gần giống và package mới xuất hiện với hành vi bất thường.

Với package nội bộ, cần quy tắc namespace riêng và cấu hình registry rõ ràng để package công khai cùng tên không thể thay thế package nội bộ. Không để package manager tự chọn nguồn theo thứ tự không được kiểm soát.

## 7. Rà soát lỗ hổng trong dependency

Vulnerability scanner đối chiếu component đã nhận diện với cơ sở dữ liệu lỗ hổng và advisory. Kết quả có thể gồm CVE, GHSA hoặc mã định danh từ nhà cung cấp. Cần xem xét cả phiên bản bị ảnh hưởng, phiên bản đã sửa và điều kiện áp dụng.

Một quy trình rà soát thường gồm:

1. Tạo SBOM hoặc inventory cho artifact.
2. Chuẩn hóa component identity và version.
3. Đối chiếu với vulnerability database/advisory.
4. Xác định package có thực sự nằm trong artifact hoặc runtime không.
5. Đánh giá khả năng khai thác và mức độ phơi nhiễm.
6. Xác định biện pháp: nâng cấp, thay package, cấu hình giảm thiểu, loại bỏ hoặc chấp nhận ngoại lệ.
7. Chạy lại scan và lưu kết quả mới.
8. Theo dõi lỗ hổng mới xuất hiện sau khi release.

Scanner có thể tạo false positive do nhận diện sai package, backport patch của nhà cung cấp, version không chuẩn hoặc advisory chưa cập nhật. Cũng có thể có false negative khi binary không có metadata hoặc scanner không nhận diện được component. Kết quả cần được triage thay vì coi mọi phát hiện là kết luận cuối cùng.

### CVE và điểm số severity

CVE là mã định danh lỗ hổng đã được công bố. CVSS mô tả mức độ nghiêm trọng kỹ thuật dựa trên các thuộc tính của lỗ hổng. CVSS cao là tín hiệu quan trọng nhưng không tự cho biết ứng dụng có thể bị khai thác trong môi trường cụ thể hay tác động nghiệp vụ ra sao.

Khi triage, cần xem thêm:

- Package có thực sự được sử dụng trong artifact không?
- Code hoặc chức năng bị ảnh hưởng có được gọi trong runtime không?
- Thành phần có thể truy cập từ mạng hoặc dữ liệu không tin cậy không?
- Có cấu hình, feature hoặc điều kiện triển khai làm giảm hay tăng khả năng khai thác không?
- Có exploit công khai hoặc bằng chứng khai thác thực tế không?
- Tài sản và dữ liệu mà thành phần có thể truy cập có mức độ quan trọng nào?
- Có bản vá hoặc workaround được nhà cung cấp xác nhận không?

### Ưu tiên xử lý theo bối cảnh

Có thể kết hợp severity, exploitability, exposure, asset criticality và availability của bản vá. Một lỗ hổng có CVSS cao trong package không được nạp hoặc không thể tiếp cận vẫn cần được ghi nhận, nhưng ưu tiên có thể khác với lỗ hổng đang bị khai thác trên endpoint công khai.

Ngược lại, lỗ hổng có điểm số thấp hơn nhưng nằm trong thành phần xử lý dữ liệu nhạy cảm hoặc đã có exploit thực tế có thể cần xử lý sớm. Không dùng một ngưỡng CVSS duy nhất thay thế phân tích bối cảnh.

Khi có dữ liệu, có thể kiểm tra thêm danh mục lỗ hổng đã được xác nhận khai thác thực tế và chỉ số ước lượng khả năng bị khai thác như EPSS. Các nguồn này bổ sung tín hiệu ưu tiên cho CVSS; chúng không thay thế việc xác minh phiên bản bị ảnh hưởng, điều kiện khai thác và mức phơi nhiễm của chính artifact.

## 8. VEX và trạng thái ảnh hưởng của sản phẩm

VEX (Vulnerability Exploitability eXchange) là thông tin có cấu trúc giúp nhà cung cấp hoặc nhóm sản phẩm mô tả trạng thái một lỗ hổng đối với một sản phẩm cụ thể. VEX bổ sung bối cảnh cho kết quả scanner, đặc biệt khi component có trong SBOM nhưng điều kiện khai thác không tồn tại trong sản phẩm.

Các trạng thái thường gặp trong VEX gồm:

- **Affected:** sản phẩm bị ảnh hưởng bởi lỗ hổng.
- **Not affected:** sản phẩm không bị ảnh hưởng, cần có lý do hoặc bằng chứng.
- **Fixed:** sản phẩm đã được sửa bằng phiên bản hoặc bản build cụ thể.
- **Under investigation:** chưa đủ thông tin để kết luận.

Không nên đánh dấu Not affected chỉ vì chưa thấy lỗi. Cần có lý do như code path bị ảnh hưởng không được đóng gói, chức năng liên quan không được bật hoặc cấu hình triển khai loại bỏ điều kiện khai thác; các kết luận này phải có bằng chứng và owner.

VEX không xóa CVE khỏi cơ sở dữ liệu, không thay thế SBOM và không phải giấy miễn trừ vĩnh viễn. Khi artifact, cấu hình hoặc cách sử dụng component thay đổi, kết luận VEX có thể cần được xem xét lại.

### Liên kết SBOM và VEX

SBOM trả lời thành phần nào có trong sản phẩm. VEX trả lời sản phẩm cụ thể bị ảnh hưởng thế nào bởi một lỗ hổng. Khi kết hợp, hệ thống có thể lọc kết quả scanner theo product identity và trạng thái ảnh hưởng đã được xác minh.

Cần gắn VEX với đúng sản phẩm, phiên bản hoặc artifact digest; ghi thời điểm, người phát hành, lý do và evidence reference. Không dùng một VEX statement của phiên bản cũ cho artifact mới nếu chưa xác minh.

## 9. Rà soát giấy phép và nghĩa vụ sử dụng

Dependency có thể được phân phối theo nhiều giấy phép khác nhau. Việc đưa package vào sản phẩm, sửa đổi mã, phân phối binary hoặc cung cấp dịch vụ có thể tạo ra nghĩa vụ khác nhau tùy giấy phép và cách sử dụng.

Rà soát license cần xem:

- License identifier và nội dung license đi kèm package.
- Package có nhiều license option hoặc ngoại lệ không.
- Có file NOTICE, copyright hoặc attribution cần giữ không.
- Có yêu cầu cung cấp source code hoặc offer tương ứng không.
- Có yêu cầu công bố thay đổi hoặc giữ lại điều khoản không.
- Có hạn chế về phân phối, trademark, patent hoặc mục đích sử dụng không.
- License của dependency trực tiếp và gián tiếp có xung đột với chính sách sản phẩm không.

### License expression và dữ liệu không chắc chắn

Một package có thể khai báo SPDX license expression, nhiều license lựa chọn hoặc metadata không đầy đủ. License scanner có thể suy luận từ file header nhưng cần kiểm tra với nội dung license thực tế và thông tin nhà cung cấp. Không coi trường license rỗng là “không có nghĩa vụ”.

Có thể phân loại:

- **Approved:** đã được review và phù hợp với policy.
- **Conditional:** chỉ được dùng khi đáp ứng nghĩa vụ cụ thể.
- **Restricted:** cần phê duyệt trước hoặc chỉ dùng trong phạm vi xác định.
- **Prohibited:** không được đưa vào sản phẩm theo policy.
- **Unknown:** chưa đủ thông tin để kết luận.

Với package có license chưa rõ hoặc điều khoản phức tạp, chuyển cho bộ phận pháp lý hoặc người phụ trách open-source compliance. Công cụ tự động hỗ trợ nhận diện; quyết định pháp lý cần dựa trên license text, cách phân phối và chính sách tổ chức.

### Lưu bằng chứng tuân thủ

Lưu license inventory, bản license text, NOTICE, attribution, quyết định review và ngoại lệ cùng release. Khi nâng version, license có thể thay đổi; không mặc định package mới giữ nguyên license của package cũ.

## 10. Đánh giá sức khỏe và độ tin cậy của nhà cung cấp

Không phải rủi ro dependency nào cũng là CVE. Một package có thể chưa có lỗ hổng được công bố nhưng không còn người duy trì, không phát hành bản vá, có quy trình release yếu hoặc bị chiếm quyền tài khoản maintainer.

Cần đánh giá nguồn cung cấp:

- Maintainer hoặc publisher có được xác minh không?
- Package có lịch sử phát hành và chính sách hỗ trợ rõ ràng không?
- Có release bất thường, đổi owner hoặc thay đổi quyền đột ngột không?
- Có quy trình review, signed release hoặc provenance không?
- Repository có dấu hiệu bị bỏ hoang hoặc issue bảo mật không được xử lý không?
- Package có tải binary hoặc script từ nguồn ngoài trong install/build không?
- Có dependency không cần thiết hoặc thay thế an toàn hơn không?
- Nhà cung cấp có advisory và quy trình thông báo sự cố không?

### Rủi ro package độc hại

Một package độc hại có thể thực thi script cài đặt, đánh cắp credential trong CI, sửa artifact, mở kết nối ra ngoài hoặc chèn mã vào dependency. Cần hạn chế quyền và môi trường thực thi của bước cài package; không cung cấp secret production cho build step không cần thiết.

Một số dấu hiệu cần xem xét kỹ:

- Tên package gần giống package phổ biến.
- Package mới phát hành bất thường sau thời gian dài không hoạt động.
- Thay đổi maintainer hoặc repository không giải thích được.
- Install script thực hiện hành động ngoài phạm vi cần thiết.
- Package tải binary từ domain không liên quan.
- Artifact được phát hành không khớp source hoặc provenance đã công bố.
- Package yêu cầu quyền truy cập rộng mà chức năng không cần.

Không kết luận package độc hại chỉ dựa trên một tín hiệu. Thu thập bằng chứng, cô lập build nếu cần, thông báo owner và áp dụng quy trình incident response chuỗi cung ứng.

## 11. Container image và base image review

Container image là một artifact có nhiều lớp. Một image ứng dụng có thể kế thừa package từ base image, cài thêm OS package, copy binary và thêm application dependency. Vulnerability scan chỉ manifest ứng dụng sẽ bỏ sót rủi ro ở tầng nền.

Rà soát image cần xác định:

- Base image đến từ registry nào và digest nào.
- Image có được hỗ trợ và cập nhật bảo mật không.
- OS package có phiên bản bị ảnh hưởng không.
- Image có shell, package manager, compiler hoặc tool không cần thiết không.
- Có file hoặc binary không xác định nguồn không.
- Image có chạy với user không đặc quyền không.
- Có package thừa làm tăng attack surface không.
- Image cuối cùng có SBOM riêng và gắn với digest không.

### Distroless và minimal image

Image tối giản có thể giảm số package và công cụ có thể bị khai thác. Tuy nhiên, minimal image không tự bảo đảm an toàn; ứng dụng, thư viện native và cấu hình vẫn có thể có lỗ hổng. Cần cân bằng khả năng debug, chứng nhận runtime và nhu cầu vận hành.

### Base image update

Khi base image có bản vá, cần build lại image ứng dụng từ digest mới, scan lại toàn bộ image và xác minh behavior. Chỉ cập nhật tag trong Dockerfile mà không xác minh digest có thể làm build không tái lập. Nếu base image đã hết hỗ trợ, cần kế hoạch chuyển nền tảng thay vì chỉ bỏ qua cảnh báo.

## 12. Thiết lập policy dependency trong CI/CD

Rà soát dependency hiệu quả nhất khi được tích hợp vào quy trình build và release, với gate có thể giải thích và kết quả có thể kiểm toán.

Một pipeline tham khảo:

1. **Source review:** kiểm tra manifest, lockfile, nguồn registry và thay đổi dependency.
2. **Resolve:** tạo dependency graph trong môi trường build được kiểm soát.
3. **Build:** tạo artifact với toolchain và quyền tối thiểu.
4. **Generate SBOM:** tạo SBOM cho source/build và artifact cuối theo phạm vi cần thiết.
5. **Vulnerability scan:** đối chiếu package với advisory database.
6. **License scan:** xác định license, NOTICE và nghĩa vụ phân phối.
7. **Provenance/attestation:** ghi lại source, builder, build parameters và artifact output.
8. **Policy evaluation:** phân loại phát hiện và quyết định PASS, CONDITIONAL hoặc BLOCK.
9. **Sign and publish:** ký artifact và bằng chứng theo quy trình.
10. **Deploy verification:** xác minh image digest thực tế đang chạy khớp với artifact đã scan.
11. **Continuous monitoring:** theo dõi CVE mới và cập nhật trạng thái ảnh hưởng.

### Gate theo policy

| Kết quả | Điều kiện ví dụ | Quyết định |
|---|---|---|
| PASS | SBOM hợp lệ, không có phát hiện vượt policy, license được chấp thuận | Cho phép tiếp tục |
| CONDITIONAL | Có rủi ro đã đánh giá, biện pháp giảm thiểu và owner | Chỉ tiếp tục trong phạm vi/thời hạn được duyệt |
| BLOCK | Có lỗ hổng hoặc license vi phạm policy, package không tin cậy hoặc thiếu bằng chứng bắt buộc | Chặn phát hành |
| UNKNOWN | Scanner, registry hoặc metadata không đủ để kết luận | Chờ dữ liệu hoặc áp dụng quy trình ngoại lệ có kiểm soát |

Không nên tự động coi scanner timeout hoặc SBOM generation failure là PASS. Nếu policy yêu cầu SBOM bắt buộc, việc không tạo được SBOM là một gate chưa đạt. Cần phân biệt lỗi công cụ với phát hiện bảo mật để chọn cách xử lý phù hợp.

### Chọn ngưỡng chặn theo rủi ro

Policy có thể xem xét severity, exploitability, public exposure, asset criticality, fix availability và thời gian remediation. Với lỗ hổng đang bị khai thác thực tế trong package có mặt trên đường xử lý công khai, gate có thể chặn ngay. Với phát hiện không áp dụng có bằng chứng VEX, có thể cho phép tiếp tục. Mọi ngoại lệ cần owner, lý do, biện pháp giảm thiểu, thời hạn và điều kiện đóng.

## 13. Ký artifact, provenance và liên kết bằng chứng

SBOM chỉ hữu ích nếu có thể tin rằng nó mô tả đúng artifact. Một SBOM có thể bị thay thế, gắn nhầm release hoặc tạo từ source khác. Cần liên kết tài liệu với artifact digest và bảo vệ tính toàn vẹn.

Các khái niệm liên quan:

- **Artifact digest:** hash nội dung artifact bất biến, ví dụ digest của container image.
- **Signature:** chữ ký giúp xác minh artifact được ký bởi danh tính được tin cậy và nội dung không bị thay đổi.
- **Provenance:** thông tin về source, builder, quy trình và tham số tạo artifact.
- **Attestation:** bằng chứng có cấu trúc được gắn với artifact hoặc subject, ví dụ SBOM, provenance hoặc kết quả kiểm tra.
- **Verification:** kiểm tra chữ ký, issuer, subject digest và policy trước khi deploy.

Một chuỗi bằng chứng có thể liên kết:

~~~text
source revision -> build run -> artifact digest -> SBOM -> scan report -> provenance/signature -> deployment record
~~~

Mỗi bước cần giữ định danh để có thể truy ngược. Không chỉ ký file SBOM mà bỏ qua việc xác minh SBOM đó gắn với artifact nào.

### Không nhầm tag và digest

Container tag orders-api:latest có thể trỏ đến nội dung khác theo thời gian. Release record nên lưu digest bất biến và deployment phải dùng đúng digest đã được scan, ký và phê duyệt. Nếu image được rebuild, dù tag hoặc version hiển thị giống nhau, digest mới cần được đánh giá lại theo policy.

### Provenance không tự bảo đảm code an toàn

Provenance cho biết artifact được tạo như thế nào và từ đâu. Nó không chứng minh source không có lỗ hổng hoặc build process không có lỗi. Cần kết hợp provenance, SBOM, vulnerability scan, review code và kiểm soát builder.

## 14. Quản lý phát hiện, remediation và ngoại lệ

Mỗi finding cần được theo dõi như một công việc có owner và vòng đời. Không nên chỉ lưu kết quả scanner trong log của một lần build.

Một finding nên có:

- Component identity, version và dependency path.
- CVE/advisory hoặc license issue.
- Artifact digest và release đang bị ảnh hưởng.
- Severity, exploitability và exposure assessment.
- Evidence hoặc VEX status.
- Bản vá hoặc phiên bản thay thế được khuyến nghị.
- Owner, thời hạn xử lý và trạng thái.
- Biện pháp giảm thiểu tạm thời.
- Liên kết đến PR, build và kết quả scan sau remediation.

### Các trạng thái remediation

- **NEW:** phát hiện mới, chưa được triage.
- **TRIAGED:** đã xác định phạm vi và mức rủi ro.
- **IN_PROGRESS:** đang nâng cấp, thay thế hoặc giảm thiểu.
- **MITIGATED:** đã áp dụng biện pháp giảm rủi ro nhưng chưa loại bỏ nguyên nhân.
- **FIXED:** artifact mới không còn component/version bị ảnh hưởng hoặc đã được vá.
- **NOT_AFFECTED:** có bằng chứng sản phẩm không chịu tác động; cần liên kết lý do.
- **ACCEPTED_EXCEPTION:** được chấp nhận có thời hạn, owner và biện pháp giảm thiểu.
- **CLOSED:** đã xác minh và hoàn tất.

### SLA và ưu tiên

Thời hạn xử lý nên dựa trên policy tổ chức và mức độ rủi ro. Có thể ưu tiên cao nhất cho lỗ hổng đang bị khai thác, thành phần exposed và tài sản critical; các phát hiện ít phơi nhiễm có thể có thời hạn khác. Không nên đặt một SLA cố định cho mọi CVE mà không xem xét exploitability, exposure và fix availability.

Nếu chưa có bản vá, có thể giảm thiểu bằng cách tắt chức năng bị ảnh hưởng, chặn input, giới hạn network access, thay package hoặc cô lập workload. Biện pháp phải được kiểm chứng và có thời hạn review; không biến workaround tạm thời thành trạng thái vĩnh viễn.

### Ngoại lệ phải có kiểm soát

Một exception cần có owner chịu trách nhiệm, lý do, artifact/phạm vi cụ thể, rủi ro còn lại, biện pháp giảm thiểu, ngày hết hạn và điều kiện thu hồi. Không tạo exception toàn cục cho mọi version của package nếu chỉ một artifact cụ thể đã được đánh giá. Khi artifact hoặc cấu hình thay đổi, cần xem xét exception có còn áp dụng không.

## 15. Theo dõi liên tục sau khi artifact đã phát hành

Cơ sở dữ liệu lỗ hổng và advisory thay đổi theo thời gian. Một artifact sạch tại thời điểm build có thể chứa component bị công bố CVE vài tháng sau. Vì vậy, dependency review không kết thúc khi pipeline PASS.

Cần duy trì inventory để:

- Tìm mọi artifact có component/version mới bị ảnh hưởng.
- Xác định image nào đang được deploy ở môi trường nào.
- Ưu tiên service theo mức độ phơi nhiễm và criticality.
- Tạo ticket/remediation task cho owner.
- Theo dõi thời gian từ công bố đến triage và khắc phục.
- Xác minh image đã được rebuild và deploy, không chỉ source đã sửa.
- Cập nhật VEX hoặc trạng thái affected khi có bằng chứng mới.

### SBOM phải gắn với deployment inventory

SBOM trong registry cho biết artifact có những component nào. Deployment inventory cho biết artifact đó đang chạy ở đâu. Kết hợp hai nguồn giúp truy vấn: “CVE này ảnh hưởng đến image nào, cluster nào, environment nào và owner nào?”.

Cần đồng bộ release ID, artifact digest, service, environment và deployment timestamp. Nếu chỉ lưu SBOM theo tên image tag, việc truy tìm có thể sai khi tag được tái sử dụng.

### Freshness và vòng đời dữ liệu

SBOM cần được cập nhật khi artifact thay đổi. Vulnerability scan cần chạy lại khi advisory database thay đổi hoặc theo lịch policy. Deployment inventory cần được cập nhật khi workload scale, rollout, rollback hoặc xóa. Dữ liệu stale có thể khiến nhóm bỏ sót artifact đang chạy hoặc xử lý nhầm bản không còn được deploy.

## 16. Những giới hạn và sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ scan direct dependencies | Bỏ sót transitive dependency | Tạo dependency graph đầy đủ |
| Chỉ tạo SBOM từ source manifest | Bỏ sót OS package hoặc binary trong image | Scan artifact cuối và đối chiếu |
| Coi SBOM là chứng nhận an toàn | Bỏ qua lỗ hổng và bối cảnh khai thác | Kết hợp SBOM, scan, VEX và review |
| Dùng tag thay digest | Không biết chính xác nội dung đã được scan | Gắn bằng chứng với immutable digest |
| Bỏ qua build dependencies | Pipeline có thể bị xâm nhập qua tool/package | Inventory và kiểm soát build environment |
| Bỏ qua license không xác định | Có thể vi phạm nghĩa vụ phân phối | Chuyển review và lưu bằng chứng |
| Chặn mọi CVE theo CVSS đơn lẻ | False positive, backlog và ngoại lệ tràn lan | Triage theo exploitability và exposure |
| Không theo dõi CVE sau release | Artifact đang chạy có thể trở nên vulnerable | Continuous monitoring và deployment inventory |
| Coi scanner timeout là sạch | Release tiếp tục khi thiếu bằng chứng | Trạng thái UNKNOWN và policy rõ ràng |
| Không kiểm tra nguồn package | Rủi ro typosquatting/dependency confusion | Registry policy, namespace và provenance |
| Exception không có hạn | Rủi ro tạm thời tồn tại vô thời hạn | Owner, expiry và review bắt buộc |
| SBOM không gắn artifact | Không chứng minh được tài liệu mô tả image nào | Lưu digest, release ID và attestation |

### Coverage và độ chính xác

SBOM generator có thể bỏ sót component được bundle, binary tĩnh, package cài động hoặc dependency tải lúc runtime. Scanner có thể không nhận diện được version hoặc áp dụng sai mapping. Cần ghi nhận coverage, tool version, loại artifact và giới hạn phát hiện.

Một kết quả scan “zero findings” chỉ có nghĩa công cụ không tìm thấy phát hiện theo dữ liệu và khả năng nhận diện tại thời điểm đó. Nó không chứng minh artifact không có lỗ hổng.

## 17. Ví dụ: rà soát SBOM cho orders-api trước release

Một nhóm chuẩn bị phát hành orders-api phiên bản 4.7.0 dưới dạng container image. Image sử dụng base image Linux, runtime Java, một số thư viện ứng dụng và package phục vụ TLS. Nhóm cần xác minh artifact trước khi deploy production.

Trình tự:

1. Review manifest và lockfile, kiểm tra thay đổi direct/transitive dependency.
2. Resolve dependency trong build environment được kiểm soát.
3. Build image và lưu digest bất biến.
4. Tạo SBOM source/build để ghi dependency graph.
5. Tạo SBOM image để nhận diện OS package, runtime và binary trong image cuối.
6. Đối chiếu hai SBOM, điều tra package không xác định hoặc khác biệt.
7. Scan vulnerability và license, phân loại finding theo exposure và policy.
8. Với finding chưa áp dụng, tạo VEX statement có lý do và bằng chứng.
9. Tạo provenance và ký artifact/SBOM theo policy.
10. Publish artifact cùng SBOM, scan report và attestation.
11. Trước deploy, xác minh digest và chữ ký đúng với release record.
12. Sau deploy, liên kết digest với environment và service inventory để theo dõi CVE mới.

Ví dụ kết quả review:

| Phát hiện | Đánh giá | Quyết định |
|---|---|---|
| Một package transitive có CVE mức cao, code path bị ảnh hưởng được gọi trong request public | Có exposure và có bản vá | Nâng dependency, build lại và scan lại |
| Một OS package có advisory nhưng nhà cung cấp đã backport patch, version string không đổi | Cần xác minh package metadata và vendor advisory | Ghi evidence; chỉ đánh dấu không ảnh hưởng sau khi xác minh |
| Một thư viện có license chưa xác định | Chưa đủ thông tin tuân thủ | Chuyển owner/legal review trước khi phát hành |
| Một package build-time không xuất hiện trong runtime image | Không nằm trong runtime attack surface nhưng có quyền trong CI | Giữ trong build inventory và áp dụng kiểm soát build |
| Scanner không nhận diện một binary được copy thủ công | Coverage chưa đầy đủ | Xác định supplier/version/hash hoặc thay bằng artifact có nguồn rõ |

Nếu finding đầu tiên chưa được sửa hoặc giảm thiểu theo policy, pipeline chặn release. Nếu package build-time có lỗ hổng nhưng không có đường truy cập từ runtime, nhóm vẫn đánh giá rủi ro của CI runner và quyền secret trước khi quyết định. Kết quả không được gộp thành một nhãn “an toàn” duy nhất; mỗi finding cần trạng thái, bằng chứng và owner.

## 18. Checklist rà soát dependency và SBOM

**Inventory và nguồn cung cấp:**

- [ ] Liệt kê direct, transitive, runtime, build, test và OS dependencies.
- [ ] Xác định base image, binary, plugin, vendored code và package tải động.
- [ ] Ghi package name, ecosystem, version, supplier, purl/hash khi có.
- [ ] Kiểm tra registry, namespace, publisher và nguồn package.
- [ ] Review lockfile và thay đổi dependency trong code review.
- [ ] Đánh giá package abandoned, release bất thường và install script.

**SBOM và artifact:**

- [ ] Chọn SPDX hoặc CycloneDX theo consumer và policy.
- [ ] Tạo SBOM từ source/build và artifact cuối khi phù hợp.
- [ ] Ghi dependency relationship và metadata tool/document.
- [ ] Đối chiếu component trong image với manifest.
- [ ] Gắn SBOM với artifact digest, source revision, build ID và release ID.
- [ ] Lưu tài liệu ở nơi có kiểm soát truy cập và retention.
- [ ] Ghi rõ coverage và component chưa nhận diện.

**Vulnerability và license:**

- [ ] Scan CVE/advisory trên dependency graph và artifact.
- [ ] Triage theo severity, exploitability, exposure và asset criticality.
- [ ] Kiểm tra vendor advisory, backport và false positive.
- [ ] Dùng VEX khi cần, có lý do và evidence.
- [ ] Xác minh license, NOTICE, attribution và nghĩa vụ phân phối.
- [ ] Chuyển license unknown/restricted đến owner phù hợp.
- [ ] Có remediation owner, deadline và exception expiry.

**CI/CD và sau triển khai:**

- [ ] SBOM generation, scan và policy evaluation là gate rõ ràng.
- [ ] Scanner hoặc metadata lỗi tạo trạng thái UNKNOWN theo policy.
- [ ] Artifact được ký và provenance được lưu nếu quy trình yêu cầu.
- [ ] Deployment dùng đúng digest đã scan và phê duyệt.
- [ ] Lưu scan report, SBOM, attestation và release record.
- [ ] Đồng bộ deployment inventory với artifact digest.
- [ ] Theo dõi CVE mới và tạo remediation task cho artifact đang chạy.
- [ ] Xác minh sau remediation bằng build, scan và deployment mới.

## 19. Kết nối dependency review với bảo mật triển khai

Dependency review và SBOM giúp nhóm biết artifact được tạo từ những thành phần nào, chúng đến từ đâu, phụ thuộc lẫn nhau ra sao và có rủi ro đã biết nào. Khi kết hợp inventory với vulnerability scan, license review, VEX, provenance và artifact digest, tổ chức có thể đưa ra quyết định release dựa trên bằng chứng thay vì chỉ dựa vào việc build thành công.

Một quy trình đáng tin cậy bắt đầu từ lockfile và nguồn package được kiểm soát, tạo SBOM cho artifact thực tế, đánh giá lỗ hổng cùng giấy phép, xử lý finding theo mức độ phơi nhiễm, rồi liên kết kết quả với artifact bất biến được triển khai. Sau phát hành, deployment inventory và vulnerability monitoring tiếp tục theo dõi các CVE mới để xác định chính xác hệ thống nào cần cập nhật.

SBOM là nền tảng của khả năng quan sát chuỗi cung ứng phần mềm. Giá trị của nó đến từ tính đầy đủ, độ chính xác, thời điểm tạo, khả năng truy xuất và việc được gắn với đúng artifact. Khi mỗi finding có owner, bằng chứng, thời hạn và trạng thái rõ ràng, CI/CD có thể chặn rủi ro trước release và hỗ trợ phản ứng nhanh khi rủi ro mới xuất hiện sau triển khai.
