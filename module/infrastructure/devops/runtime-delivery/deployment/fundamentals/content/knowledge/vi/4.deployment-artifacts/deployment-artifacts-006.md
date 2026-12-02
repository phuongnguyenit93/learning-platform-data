# Lưu trữ, phân quyền và tải gói từ kho artifact

## 1. Vai trò của kho artifact trong vòng đời triển khai

Kho artifact (artifact repository) là dịch vụ lưu trữ, quản lý phiên bản và phân phối các gói phần mềm được tạo ra trong quá trình build. Artifact có thể là thư viện, gói cài đặt, file thực thi, gói frontend, container image hoặc một bundle triển khai. Kho artifact cung cấp một địa chỉ ổn định để pipeline, nhóm phát triển và hệ thống triển khai trao đổi các gói đã được tạo và kiểm thử.

Trong một vòng đời phát hành, pipeline CI thường build mã nguồn, chạy kiểm thử và đóng gói đầu ra. Artifact được đẩy lên kho với định danh cụ thể. Sau đó, pipeline triển khai hoặc máy chủ đích tải đúng artifact về, xác minh tính toàn vẹn và cài đặt hoặc khởi chạy nó. Cơ chế này tách quá trình tạo gói khỏi quá trình sử dụng gói, giúp cùng một artifact đi qua các môi trường mà không phải build lại ở mỗi nơi.

~~~mermaid
flowchart LR
    A[Mã nguồn và dependency] --> B[CI build và kiểm thử]
    B --> C[Đóng gói artifact]
    C --> D[Push vào artifact repository]
    D --> E[Phê duyệt phiên bản]
    E --> F[Deploy pipeline hoặc máy đích]
    F --> G[Pull artifact theo version hoặc digest]
    G --> H[Xác minh checksum và chữ ký]
    H --> I[Cài đặt hoặc khởi chạy]
~~~

Ví dụ, một nhóm phát triển tạo gói thư viện Java, image container cho API và gói frontend cho website. Các gói được lưu trong kho tương ứng. Khi triển khai staging, hệ thống lấy phiên bản đã được build; sau khi kiểm thử đạt yêu cầu, production tải lại đúng định danh đó. Nhờ vậy, staging và production có thể sử dụng cùng nội dung phần mềm, trong khi cấu hình và tài nguyên môi trường được cung cấp riêng.

Kho artifact thường đảm nhiệm các chức năng:

- Lưu trữ artifact và metadata theo tọa độ hoặc định danh có cấu trúc.
- Quản lý phiên bản, digest, tag, manifest và thông tin nguồn tạo gói.
- Xác thực danh tính người dùng, pipeline và máy triển khai.
- Phân quyền đọc, tải, xuất bản, xóa hoặc quản trị repository.
- Phân phối artifact qua API, giao thức package manager hoặc registry client.
- Áp dụng chính sách lưu giữ, dọn dẹp, sao chép và kiểm toán.
- Hỗ trợ proxy hoặc cache để giảm tải nguồn bên ngoài và tăng độ ổn định.

Kho artifact không thay thế mã nguồn, hệ thống quản lý cấu hình hay hệ thống backup dữ liệu ứng dụng. Nó lưu đầu ra build và metadata phục vụ phân phối phần mềm. Mỗi loại dữ liệu cần vòng đời, quyền truy cập và chính sách khôi phục phù hợp.

## 2. Các loại kho và cấu trúc lưu trữ

Cách tổ chức repository phụ thuộc vào định dạng artifact và công cụ sử dụng. Một số loại phổ biến:

| Loại kho | Đối tượng lưu trữ | Ví dụ định dạng hoặc công cụ |
|---|---|---|
| Maven repository | Thư viện và gói Java | JAR, POM, Maven metadata |
| npm registry | Package JavaScript/TypeScript | npm package, tarball và metadata |
| Python package index | Package Python | wheel, source distribution |
| OCI/container registry | Container image và artifact tương thích OCI | Image manifest, config, layers |
| Generic artifact repository | File build hoặc bundle tùy ý | ZIP, TAR, binary, installer |
| Helm/chart repository | Gói mô tả triển khai Kubernetes | Helm chart và metadata |

Một tổ chức có thể dùng một nền tảng quản lý nhiều định dạng hoặc nhiều dịch vụ chuyên biệt. Dù công nghệ khác nhau, các khái niệm chung vẫn gồm repository, namespace hoặc project, package name, version, tag, digest, metadata và quyền truy cập.

### Repository và namespace

Repository là vùng logic dùng để lưu và phân phối một tập hợp artifact. Namespace, project hoặc group giúp phân tách artifact theo tổ chức, nhóm, sản phẩm hay môi trường. Ví dụ, repository có thể được chia thành các nhóm:

- Repository nội bộ để lưu package do tổ chức phát triển.
- Repository proxy để cache package lấy từ nguồn bên ngoài đã được cho phép.
- Repository phát hành để chứa phiên bản đã qua kiểm thử hoặc phê duyệt.
- Repository thử nghiệm để chứa build tạm thời hoặc snapshot.

Việc phân chia cần phản ánh luồng phát hành và ranh giới quyền. Không nên để mọi pipeline có quyền ghi vào cùng một repository production. Quy tắc đặt tên nhất quán giúp người vận hành xác định nguồn, loại gói, nhóm sở hữu và mức độ ổn định.

### Định danh package và phiên bản

Một artifact cần có định danh đủ rõ để truy xuất chính xác. Tùy hệ sinh thái, định danh có thể gồm:

- Tên package hoặc image.
- Namespace, group hoặc project.
- Phiên bản phát hành.
- Kiểu hoặc định dạng artifact.
- Repository lưu trữ.
- Digest hoặc checksum xác định nội dung.

Ví dụ Maven thường xác định package bằng groupId, artifactId và version. Container image thường được tham chiếu bằng registry, namespace, repository và tag hoặc digest. Package npm có thể có tên có scope và phiên bản semantic.

Tag và version không phải lúc nào cũng có tính bất biến. Một tag như latest hoặc stable có thể được chuyển sang trỏ đến nội dung khác. Nếu pipeline cần tái lập chính xác bản phát hành, nên ghi nhận digest hoặc định danh bất biến do repository hỗ trợ, thay vì chỉ lưu một tag có thể thay đổi.

### Phân biệt kho nội bộ, proxy và kho tổng hợp

- **Hosted repository:** lưu artifact được tổ chức xuất bản và sở hữu.
- **Proxy repository:** đại diện cho nguồn bên ngoài, tải và cache artifact khi client yêu cầu.
- **Virtual hoặc group repository:** cung cấp một endpoint kết hợp nhiều repository để client truy cập thống nhất.

Proxy giúp giảm số lần tải từ Internet, cải thiện tốc độ và hỗ trợ hoạt động khi nguồn upstream tạm thời không sẵn sàng. Tuy nhiên, proxy cũng cần chính sách nguồn được phép, kiểm soát phiên bản và xử lý package bị thu hồi. Việc một package đã được cache không tự động chứng minh package đó an toàn hoặc được phê duyệt.

## 3. Lưu trữ artifact và metadata

Artifact repository cần lưu cả nội dung gói và metadata để tìm kiếm, xác minh, quản lý vòng đời. Nội dung thường được lưu dưới dạng blob hoặc layer; metadata mô tả package, phiên bản, quan hệ phụ thuộc, digest, thời gian xuất bản và thông tin build.

Một bản ghi artifact hữu ích có thể chứa:

| Trường thông tin | Ý nghĩa |
|---|---|
| Tên và phiên bản | Xác định package hoặc bản phát hành |
| Repository/namespace | Xác định vị trí và phạm vi quản lý |
| Digest/checksum | Xác định nội dung chính xác và hỗ trợ kiểm tra tính toàn vẹn |
| Build ID hoặc commit | Liên kết artifact với lần build và mã nguồn |
| Thời điểm tạo | Hỗ trợ truy vết và chính sách lưu giữ |
| Người hoặc service account xuất bản | Xác định chủ thể đã upload |
| SBOM và chữ ký | Hỗ trợ kiểm kê thành phần và xác minh nguồn gốc |
| Trạng thái phê duyệt | Cho biết artifact có được phép triển khai theo quy trình hay không |

Metadata cần được gắn với đúng artifact và bảo vệ khỏi sửa đổi trái phép. Nếu thông tin phiên bản, digest hoặc người xuất bản không chính xác, hệ thống triển khai có thể tải nhầm gói hoặc mất khả năng truy vết khi có sự cố.

### Tính toàn vẹn và tính xác thực

Tính toàn vẹn trả lời câu hỏi: nội dung tải về có giống nội dung đã được công bố không? Checksum như SHA-256 có thể phát hiện dữ liệu bị thay đổi hoặc hỏng trong quá trình lưu trữ và truyền tải. Client tính checksum của file đã tải và so sánh với giá trị tham chiếu được lấy từ nguồn tin cậy.

Chữ ký số bổ sung khả năng xác minh chủ thể ký. Nếu artifact được ký bằng khóa thuộc pipeline phát hành được tin cậy, client có thể xác minh chữ ký để kiểm tra nội dung được ký và danh tính khóa ký. Quy trình xác minh cần có chính sách quản lý khóa, luân chuyển khóa, thu hồi khóa và xác định danh tính ký được chấp nhận.

Checksum tự nó không chứng minh ai đã tạo artifact. Nếu kẻ tấn công có thể thay cả artifact lẫn file checksum trên cùng một nguồn không được bảo vệ, phép so sánh vẫn có thể thành công. Vì vậy, checksum cần được lấy qua kênh tin cậy hoặc được bảo vệ bằng chữ ký hay cơ chế provenance phù hợp.

~~~bash
# Tính checksum SHA-256 của một file đã tải
sha256sum application-package.tar.gz

# Trên một số hệ thống có thể dùng:
shasum -a 256 application-package.tar.gz
~~~

Kết quả cần được so sánh với digest được công bố hoặc metadata đã được xác thực. Không nên chấp nhận checksum do cùng một nguồn không đáng tin cậy cung cấp mà không có bước xác minh nguồn.

### Lưu trữ bền vững và khả năng phục hồi

Repository cần có chính sách bảo vệ dữ liệu phù hợp với mức độ quan trọng của artifact:

- Lưu trữ trên hệ thống có dự phòng và theo dõi tình trạng thiết bị.
- Sao chép dữ liệu giữa vùng hoặc site khi yêu cầu phục hồi thảm họa đòi hỏi.
- Backup metadata, cấu hình repository và nội dung artifact theo chính sách.
- Kiểm tra định kỳ khả năng restore, không chỉ kiểm tra việc job backup đã chạy.
- Giám sát dung lượng, tốc độ đọc/ghi, lỗi lưu trữ và thời gian phản hồi.
- Giới hạn quyền xóa và ghi đè; ghi nhận hoạt động quản trị.

Snapshot hoặc replication không nhất thiết thay thế backup. Replication có thể sao chép cả thao tác xóa hoặc dữ liệu bị hỏng sang bản sao. Backup cần có chính sách lưu giữ, quyền truy cập tách biệt và bài kiểm tra khôi phục thực tế.

## 4. Chính sách lưu giữ và dọn dẹp

Artifact repository có thể tăng dung lượng nhanh do nhiều lần build, phiên bản thử nghiệm, layer container và package phụ thuộc. Chính sách lưu giữ (retention policy) xác định artifact nào cần giữ, trong bao lâu và điều kiện nào cho phép dọn dẹp.

Một chính sách có thể phân loại:

- **Release ổn định:** giữ theo thời hạn hỗ trợ, chính sách phát hành hoặc yêu cầu kiểm toán.
- **Build snapshot:** giữ trong thời gian ngắn hơn, trừ khi được gắn với một bản phát hành cần truy vết.
- **Build tạm và pull request:** tự động dọn sau khi hết thời gian sử dụng hoặc nhánh đã đóng.
- **Phiên bản bị thu hồi:** ngừng cho phép triển khai mới, đánh dấu trạng thái và giữ bằng chứng theo chính sách.
- **Package phụ thuộc bên ngoài:** cache theo nhu cầu, giới hạn nguồn và chính sách của tổ chức.

Không nên xóa artifact chỉ vì nó cũ. Một phiên bản cũ có thể vẫn đang chạy ở production hoặc là đầu vào cần thiết cho rollback. Trước khi xóa, cần xác định liệu phiên bản còn được môi trường nào tham chiếu, có nằm trong thời gian hỗ trợ hay có yêu cầu pháp lý/kiểm toán nào không.

Quy trình dọn dẹp an toàn thường có các bước:

1. Xác định phạm vi repository và loại artifact được áp dụng.
2. Chọn tiêu chí dựa trên tuổi, trạng thái, phiên bản hoặc số lượng bản gần nhất.
3. Loại trừ artifact đang được phát hành hoặc cần giữ cho rollback.
4. Chạy chế độ dry-run hoặc báo cáo để xem danh sách dự kiến bị xóa.
5. Kiểm tra kết quả với chủ sở hữu repository.
6. Thực hiện xóa theo quyền được cấp và lưu audit log.
7. Theo dõi dung lượng sau dọn dẹp và xác minh các bản phát hành còn cần thiết vẫn tải được.

Việc xóa version hoặc tag cần được phân biệt. Xóa một tag có thể chỉ gỡ tham chiếu trong khi blob còn được dùng bởi tag khác; xóa package hoặc blob có thể làm nhiều phiên bản không còn truy cập được. Hành vi cụ thể tùy sản phẩm repository, nên cần hiểu cơ chế garbage collection và chính sách retention trước khi áp dụng.

## 5. Xác thực và phân quyền truy cập

Artifact repository thường được truy cập bởi nhiều chủ thể: developer, pipeline build, pipeline deploy, máy chủ production, công cụ quét bảo mật và quản trị viên. Mỗi chủ thể cần danh tính riêng và chỉ được cấp quyền cần thiết cho nhiệm vụ.

### Xác thực và phân quyền là hai bước khác nhau

- **Xác thực (authentication):** xác định ai hoặc thành phần nào đang truy cập. Ví dụ: người dùng đăng nhập qua SSO, pipeline dùng service account hoặc workload identity.
- **Phân quyền (authorization):** xác định danh tính đó được phép làm gì trên repository cụ thể. Ví dụ: đọc package, upload version mới, xóa artifact hay thay đổi cấu hình quyền.

Đăng nhập thành công không có nghĩa là được phép thực hiện mọi thao tác. Repository phải kiểm tra quyền ở từng hành động và phạm vi tài nguyên.

### Các cơ chế xác thực thường gặp

| Cơ chế | Cách sử dụng | Lưu ý |
|---|---|---|
| SSO/OIDC | Người dùng hoặc workload xác thực qua identity provider | Ưu tiên token có thời hạn ngắn và audience/scope giới hạn |
| Access token | Client gửi token khi gọi API hoặc package registry | Phân quyền, thời hạn và khả năng thu hồi phải rõ ràng |
| Service account | Danh tính dành riêng cho pipeline hoặc máy triển khai | Không dùng chung với tài khoản cá nhân; quản lý vòng đời riêng |
| Client certificate/mTLS | Xác thực hai chiều giữa client và repository | Cần quản lý cấp phát, gia hạn và thu hồi chứng thư |
| Username/password | Cơ chế tương thích với một số hệ thống hoặc công cụ cũ | Tránh dùng mật khẩu dài hạn; không lưu trực tiếp trong script hoặc source control |

Khi nền tảng hỗ trợ, workload identity hoặc OIDC thường giúp tránh lưu một secret dài hạn trong pipeline. Token được cấp cho đúng workload, có thời hạn ngắn và được giới hạn theo repository hoặc hành động cần thiết.

### Mô hình quyền tối thiểu

Một cách phân quyền phổ biến là RBAC (role-based access control). Vai trò được gán cho nhóm hoặc danh tính và chứa tập hợp quyền. Ví dụ:

| Chủ thể | Quyền phù hợp | Không nên mặc định cấp |
|---|---|---|
| Developer | Đọc package nội bộ và package được phép dùng | Xóa release hoặc quản trị toàn repository |
| Build pipeline | Đọc dependency, upload artifact vào repository phát triển | Xóa artifact phát hành hoặc thay đổi quyền |
| Release pipeline | Đọc artifact đã duyệt, có thể promote theo quy trình | Ghi đè mọi package hoặc quản trị người dùng |
| Production deploy identity | Chỉ tải artifact cần triển khai | Upload, xóa hoặc sửa metadata phát hành |
| Security scanner | Đọc artifact và metadata cần quét | Ghi đè hoặc xóa artifact |
| Repository administrator | Quản lý cấu hình, quyền và vòng đời theo nhiệm vụ | Dùng danh tính quản trị cho công việc hằng ngày |

Quyền nên được giới hạn theo repository, namespace, package hoặc project. Một pipeline của dịch vụ A không nên có quyền ghi vào repository của dịch vụ B nếu không có lý do. Tách quyền push và pull giúp giảm hậu quả khi token của máy triển khai bị lộ: danh tính chỉ có quyền pull không thể thay thế artifact trong kho.

### Quản lý token và secret

Token truy cập repository là thông tin nhạy cảm. Cần:

- Lưu trong secret manager hoặc kho bí mật của CI/CD.
- Không commit vào mã nguồn, file cấu hình công khai, image hoặc log.
- Dùng token riêng cho từng pipeline, môi trường hoặc workload.
- Cấp scope và quyền tối thiểu, ưu tiên thời hạn ngắn.
- Luân chuyển và thu hồi token khi hết hạn, thay đổi nhân sự hoặc nghi ngờ bị lộ.
- Che giá trị secret trong log và tránh đưa token vào URL có thể bị ghi lại.
- Kiểm tra quyền thực tế định kỳ, loại bỏ tài khoản và token không còn dùng.

Không nên dùng một tài khoản quản trị chung cho mọi pipeline. Khi nhiều hệ thống chia sẻ cùng một token, rất khó xác định nguồn truy cập và thu hồi riêng một thành phần bị xâm phạm.

## 6. Quy trình xuất bản artifact vào kho

Quy trình upload (push hoặc publish) đưa artifact từ môi trường build vào repository. Pipeline cần bảo đảm artifact đã được tạo và kiểm tra trước khi xuất bản.

Một luồng thường gặp:

1. Checkout revision xác định và cài dependency từ nguồn được cho phép.
2. Build và chạy unit test, integration test hoặc kiểm tra chất lượng theo yêu cầu.
3. Tạo artifact và ghi nhận version, commit, build ID, digest.
4. Tạo SBOM hoặc metadata provenance nếu quy trình yêu cầu.
5. Ký artifact hoặc attestation bằng danh tính phát hành được tin cậy.
6. Xác thực với repository bằng danh tính pipeline.
7. Upload vào repository và namespace được cấp quyền.
8. Đọc lại metadata hoặc tải thử để xác minh artifact đã được lưu đúng.
9. Ghi nhận URL, version và digest vào kết quả build để pipeline triển khai sử dụng.

Ví dụ lệnh minh họa với một client OCI có thể có dạng:

~~~bash
# Đăng nhập bằng token được cấp từ secret store
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.internal --username "$REGISTRY_USER" --password-stdin

# Gắn tag cho image đã build
docker tag orders-api:build-184 registry.example.internal/team/orders-api:2.4.1

# Đẩy image lên registry
docker push registry.example.internal/team/orders-api:2.4.1
~~~

Tên miền, tài khoản và phiên bản trong ví dụ chỉ mang tính minh họa. Pipeline thực tế cần lấy thông tin xác thực từ secret store hoặc workload identity, dùng registry đã được phê duyệt và ghi nhận digest sau khi push. Không in token ra console; lệnh đăng nhập qua stdin giúp tránh đặt mật khẩu trực tiếp trong đối số dòng lệnh.

### Tránh ghi đè phiên bản đã phát hành

Một phiên bản release nên được xem là bất biến sau khi phát hành. Nếu cùng tọa độ package hoặc tag có thể bị upload lại với nội dung khác, môi trường đã triển khai và môi trường triển khai sau này có thể chạy mã khác nhau dù cùng hiển thị một version. Repository nên bật chính sách ngăn redeploy hoặc ghi đè release khi có thể. Nếu cần sửa lỗi, tạo phiên bản mới và lưu quan hệ với phiên bản trước.

Build snapshot hoặc tag tạm có thể có quy tắc cập nhật riêng, nhưng cần tách khỏi release ổn định. Pipeline phải biết rõ repository nào cho phép ghi đè và phạm vi nào bị cấm.

## 7. Tải artifact từ kho về môi trường triển khai

Tải artifact (pull, fetch hoặc download) là bước lấy đúng gói đã được xuất bản để cài đặt hoặc khởi chạy trên môi trường đích. Việc tải thường được thực hiện bởi deployment agent, package manager, container runtime hoặc pipeline triển khai.

Một quy trình tải an toàn gồm:

1. Xác định repository, package, version và định danh bất biến cần tải.
2. Xác thực bằng danh tính chỉ có quyền đọc trong phạm vi cần thiết.
3. Gọi endpoint hoặc client tương ứng để tải artifact.
4. Lưu artifact vào vị trí có quyền truy cập phù hợp và đủ dung lượng.
5. Xác minh digest, checksum, chữ ký hoặc provenance theo chính sách.
6. Kiểm tra định dạng và metadata trước khi cài đặt hoặc chạy.
7. Ghi lại artifact, version, digest, thời điểm tải và danh tính thực hiện.

Client có thể tải qua HTTPS API, package manager hoặc giao thức registry. Ví dụ tải một file generic từ endpoint được bảo vệ:

~~~bash
curl --fail --location --config "$REPOSITORY_CURL_CONFIG" --output application-package.tar.gz "https://artifacts.example.internal/releases/application-package.tar.gz"
~~~

Ví dụ trên minh họa cách tải qua HTTPS; biến REPOSITORY_CURL_CONFIG trỏ đến file cấu hình tạm do secret manager hoặc hệ thống CI cấp, với quyền đọc hạn chế và thời gian tồn tại ngắn. File này cần được thu hồi sau job. Tránh đặt token trực tiếp trong câu lệnh hoặc URL có thể xuất hiện trong process list, shell history, proxy log hay nhật ký CI. Với công cụ có hỗ trợ credential helper hoặc token ngắn hạn, nên ưu tiên các cơ chế đó.

### Tải theo version hay digest

Tải theo version thuận tiện cho con người và quản lý phát hành, nhưng cần hiểu quy tắc bất biến của repository. Tải theo digest xác định chính xác nội dung artifact và giảm rủi ro tag bị di chuyển.

Đối với container image, một tham chiếu theo tag có thể trỏ đến manifest hiện tại của tag đó. Một tham chiếu theo digest xác định manifest cụ thể. Với package manager, version có thể đủ ổn định nếu repository ngăn ghi đè và metadata được quản lý chặt. Pipeline nên lưu cả version dễ đọc và digest dùng để xác minh khi hệ sinh thái hỗ trợ.

### Xác minh trước khi cài đặt

Không nên xem HTTP 200 hoặc thông báo download thành công là bằng chứng artifact hợp lệ. Trước khi cài đặt, client nên xác minh:

- File đã tải đủ kích thước và có định dạng hợp lệ.
- Digest trùng với giá trị tham chiếu được tin cậy.
- Chữ ký hoặc attestation hợp lệ theo chính sách.
- Nguồn phát hành, repository và danh tính ký nằm trong danh sách được chấp nhận.
- Metadata chỉ ra đúng version, commit hoặc build đã được phê duyệt.
- Artifact không bị đánh dấu thu hồi hoặc vi phạm chính sách bảo mật.

Nếu xác minh thất bại, pipeline cần dừng trước bước cài đặt hoặc khởi chạy. Không nên tự động bỏ qua lỗi chữ ký hay checksum chỉ để tiếp tục phát hành.

## 8. Cache, proxy và phân phối artifact

Khi nhiều máy hoặc nhiều pipeline cùng tải một artifact, cache có thể giảm thời gian và lưu lượng đến repository gốc. Cache có thể nằm trong proxy repository, registry mirror, cache của package manager hoặc vùng lưu trữ gần môi trường triển khai.

Lợi ích của cache:

- Giảm tải cho repository trung tâm và nguồn upstream.
- Tăng tốc độ tải trong các lần build hoặc deploy lặp lại.
- Giảm phụ thuộc vào kết nối Internet hoặc site ở xa.
- Hỗ trợ phân phối artifact đến nhiều vùng triển khai.

Cache cần được quản lý cẩn thận. Cache cũ có thể tiếp tục cung cấp metadata hoặc nội dung không còn được phép sử dụng. Chính sách cache cần xét version, digest, thời hạn, trạng thái thu hồi và quy tắc invalidation. Với release bất biến theo digest, cache dễ xác định nội dung hơn so với tag có thể thay đổi.

Ở quy mô lớn, repository có thể sao chép artifact sang registry hoặc site gần môi trường đích. Replication giúp giảm độ trễ và tăng khả năng sẵn sàng, nhưng cần xác minh bản sao hoàn tất trước khi triển khai. Pipeline không nên giả định artifact đã có mặt ở mọi vùng ngay sau khi push vào repository gốc.

## 9. Xử lý lỗi khi truy cập repository

Các lỗi push hoặc pull có thể xuất phát từ mạng, xác thực, phân quyền, định danh artifact, dung lượng hoặc dịch vụ repository. Cần phân biệt nhóm lỗi trước khi retry.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không phân giải được hostname | DNS hoặc cấu hình mạng sai | Kiểm tra DNS, route và hostname repository |
| Kết nối timeout | Firewall, proxy, route hoặc repository quá tải | Kiểm tra kết nối TCP/TLS, proxy và metrics dịch vụ |
| TLS certificate error | Chứng thư hết hạn, CA không tin cậy hoặc hostname không khớp | Kiểm tra chain, thời hạn và cấu hình trust store |
| HTTP 401 Unauthorized | Thiếu credential, token hết hạn hoặc sai audience | Xác thực lại bằng danh tính đúng và kiểm tra thời hạn token |
| HTTP 403 Forbidden | Đã xác thực nhưng không có quyền trên repository/package | Kiểm tra role, scope và quyền đọc/ghi |
| HTTP 404 Not Found | Sai path, namespace, package hoặc version | Đối chiếu tọa độ và metadata phát hành |
| Upload bị từ chối | Repository cấm ghi đè, version trùng hoặc dung lượng/quota hết | Kiểm tra chính sách version, quota và quyền push |
| Download checksum mismatch | File lỗi, cache sai hoặc nội dung tham chiếu bị thay đổi | Tải lại từ nguồn tin cậy, kiểm tra digest và cache |
| Tải chậm bất thường | Mạng, repository, storage hoặc cache có vấn đề | Đo latency, throughput và kiểm tra vị trí cache |

Retry phù hợp với lỗi tạm thời như timeout hoặc lỗi dịch vụ ngắn hạn, nhưng cần có giới hạn, backoff tăng dần và jitter. Không nên retry vô hạn với lỗi xác thực, phân quyền hoặc package không tồn tại; những lỗi đó cần sửa nguyên nhân. Khi upload bị timeout, client cần kiểm tra trạng thái upload hoặc khả năng idempotency trước khi gửi lại để tránh tạo bản ghi không mong muốn.

Log truy cập nên ghi danh tính, repository, package, version/digest, thao tác, kết quả và thời điểm. Không ghi token, mật khẩu hoặc dữ liệu bí mật. Những log này giúp điều tra ai đã tải, xuất bản hoặc xóa artifact khi xảy ra sự cố.

## 10. Tích hợp với CI/CD và quy trình phát hành

Kho artifact là điểm giao tiếp giữa pipeline build và pipeline deploy. Việc tích hợp tốt giúp quy trình phát hành nhất quán và có thể kiểm toán.

Một thiết kế thường có các nguyên tắc:

- Build pipeline có quyền đọc dependency và ghi vào repository dành cho build hoặc release theo chính sách.
- Deploy pipeline chỉ có quyền đọc artifact đã được phê duyệt.
- Artifact được gắn version, digest và thông tin provenance ngay khi xuất bản.
- Bước phê duyệt tham chiếu chính xác artifact cần phát hành.
- Các môi trường nhận cùng artifact theo digest; cấu hình môi trường được cung cấp riêng.
- Quyền, token và audit log được quản lý theo từng pipeline.
- Chính sách retention bảo đảm artifact còn cần cho vận hành và rollback vẫn có thể tải.

Ví dụ, pipeline build tạo image cho commit cụ thể, chạy kiểm thử và đẩy image lên repository thử nghiệm. Sau khi kiểm tra bảo mật và phê duyệt, release pipeline gắn trạng thái phát hành hoặc promote artifact sang repository ổn định theo cơ chế của nền tảng. Deploy pipeline production chỉ có quyền pull từ repository ổn định, ghi lại digest đã tải và xác minh chữ ký trước khi khởi chạy.

Promote nên giữ nguyên nội dung artifact. Nếu quy trình promote tạo lại gói hoặc build lại từ source, nội dung có thể khác với gói đã được kiểm thử. Khi nền tảng hỗ trợ, nên promote cùng digest hoặc sao chép nguyên artifact và xác minh digest không đổi.

## 11. Ví dụ end-to-end: xuất bản và tải image dịch vụ

Giả sử pipeline build tạo image cho dịch vụ orders-api. Một quy trình có thể diễn ra như sau:

1. Pipeline build lấy mã nguồn ở commit đã xác định và chạy test.
2. Image được gắn version phát hành và đẩy lên repository nội bộ bằng service account chỉ có quyền push vào namespace của nhóm.
3. Pipeline ghi lại digest, build ID, commit và kết quả kiểm tra bảo mật.
4. Artifact được ký bằng danh tính phát hành; chữ ký và provenance được lưu để kiểm tra.
5. Sau khi phê duyệt, release pipeline cho phép sử dụng digest đó trong production.
6. Deployment identity của production xác thực với quyền pull-only và tải image từ registry.
7. Runtime xác minh digest và chữ ký theo chính sách trước khi tạo container.
8. Hệ thống ghi nhận version, digest, môi trường và thời điểm triển khai để phục vụ audit hoặc rollback.

~~~text
Build identity
    | push
    v
Repository nội bộ
    | metadata + digest + signature
    v
Kiểm tra và phê duyệt
    | promote cùng nội dung
    v
Repository phát hành
    | pull bằng deploy identity
    v
Môi trường production
    | verify rồi mới chạy
    v
Container từ artifact đã xác minh
~~~

Trong quy trình này, danh tính build có quyền xuất bản nhưng không cần quyền quản trị repository. Danh tính production có quyền tải nhưng không thể thay thế image. Nếu token pull của production bị lộ, phạm vi thiệt hại được giới hạn hơn so với token có cả quyền push và delete.

## 12. Checklist vận hành kho artifact

**Khi cấu hình repository:**

- [ ] Chọn loại repository phù hợp với định dạng artifact.
- [ ] Phân chia namespace và repository theo chủ sở hữu, mục đích và luồng phát hành.
- [ ] Quy định version, tag, digest và chính sách ngăn ghi đè release.
- [ ] Bật TLS và cấu hình trust chain cho client.
- [ ] Cấu hình quyền theo repository/package và nguyên tắc tối thiểu.
- [ ] Bảo vệ metadata, audit log, backup và cấu hình repository.
- [ ] Xác định retention, replication, quota và quy trình dọn dẹp.

**Khi xuất bản artifact:**

- [ ] Artifact được tạo từ revision xác định và đã qua kiểm thử.
- [ ] Version, digest, build ID và nguồn gốc được ghi nhận.
- [ ] SBOM, chữ ký hoặc provenance được tạo nếu chính sách yêu cầu.
- [ ] Pipeline dùng danh tính riêng có quyền push đúng phạm vi.
- [ ] Upload thành công và metadata được đọc lại để xác minh.
- [ ] Release ổn định không bị ghi đè bằng nội dung khác.

**Khi tải và triển khai:**

- [ ] Client chọn đúng repository, namespace, version và digest.
- [ ] Dùng danh tính chỉ có quyền pull trong phạm vi cần thiết.
- [ ] Credential được lấy từ nguồn bảo mật và không xuất hiện trong log.
- [ ] Artifact được xác minh checksum, chữ ký và nguồn gốc trước khi sử dụng.
- [ ] Lỗi truy cập được phân loại; retry có giới hạn và backoff.
- [ ] Version và digest được ghi nhận cùng môi trường triển khai.
- [ ] Artifact cần cho rollback vẫn còn trong thời hạn lưu giữ.

Kho artifact đáng tin cậy giúp tổ chức biết gói nào đã được tạo, ai được phép xuất bản hoặc tải, nội dung có còn nguyên vẹn và phiên bản nào đang được sử dụng. Khi lưu trữ, phân quyền và tải artifact được quản lý nhất quán, pipeline có thể chuyển cùng một gói đã kiểm thử qua các môi trường, giảm nguy cơ tải nhầm hoặc thay thế trái phép và hỗ trợ điều tra sự cố sau phát hành.
