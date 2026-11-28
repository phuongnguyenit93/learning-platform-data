# Dependency inventory

Một ứng dụng hiện đại hiếm khi được tạo ra từ mã nguồn do một nhóm tự viết. Ứng dụng có thể sử dụng thư viện mã nguồn mở, framework, package của nhà cung cấp, image container, hệ điều hành nền, công cụ build, dịch vụ cloud, API đối tác và nhiều dịch vụ nội bộ. Một thay đổi hoặc sự cố ở bất kỳ thành phần nào trong số đó đều có thể ảnh hưởng đến bảo mật của sản phẩm.

**Dependency inventory (kiểm kê các thành phần phụ thuộc)** là danh mục có cấu trúc về những thành phần, dịch vụ và hệ thống mà một ứng dụng hoặc môi trường cần đến để được xây dựng, triển khai, vận hành và cung cấp chức năng. Danh mục này ghi nhận thành phần là gì, phiên bản nào đang được dùng, nằm ở đâu, phụ thuộc vào thành phần nào, ai chịu trách nhiệm và có thể ảnh hưởng đến tài sản hoặc đường tấn công nào.

Trong quản lý attack surface, dependency inventory giúp tổ chức nhận biết những thành phần có thể tạo điểm tiếp xúc, mở rộng quyền truy cập, xử lý dữ liệu hoặc trở thành đường lan truyền khi bị xâm phạm. Nó cũng hỗ trợ xác định phạm vi ảnh hưởng khi một thư viện có lỗ hổng, một package bị chiếm quyền phát hành, một API bên thứ ba ngừng hoạt động hoặc một dịch vụ dùng chung thay đổi cấu hình.

## 1. Dependency là gì?

Dependency là thành phần mà một ứng dụng, dịch vụ hoặc quy trình cần đến để thực hiện một chức năng. Sự phụ thuộc có thể trực tiếp hoặc gián tiếp, được khai báo rõ trong mã nguồn hoặc hình thành khi chạy trong môi trường.

Ví dụ:

- Một ứng dụng Java phụ thuộc vào framework web, thư viện xử lý JSON và driver kết nối cơ sở dữ liệu.
- Một image container phụ thuộc vào image nền, package hệ điều hành, runtime và các thành phần được cài thêm.
- Một pipeline build phụ thuộc vào compiler, build plugin, package registry, runner và action của bên thứ ba.
- Một dịch vụ thanh toán phụ thuộc vào API, SDK, chứng thư, DNS và nền tảng của nhà cung cấp.
- Một ứng dụng cloud phụ thuộc vào identity provider, secret manager, message broker, object storage và dịch vụ giám sát.
- Một luồng nghiệp vụ phụ thuộc vào dịch vụ nội bộ khác để xác minh danh tính, tính giá hoặc gửi thông báo.

Dependency không chỉ là thư viện trong file manifest. Một ứng dụng có thể không khai báo rõ rằng nó cần một dịch vụ DNS, một chứng thư TLS, một tài khoản dịch vụ hoặc một endpoint của đối tác, nhưng nếu thành phần đó ngừng hoạt động hoặc bị kiểm soát, ứng dụng vẫn có thể bị ảnh hưởng.

### 1.1. Dependency trực tiếp và gián tiếp

**Dependency trực tiếp** là thành phần được dự án khai báo hoặc sử dụng trực tiếp. **Dependency gián tiếp (transitive dependency)** là thành phần được kéo vào bởi một dependency khác.

Ví dụ: ứng dụng A khai báo thư viện B; thư viện B lại sử dụng thư viện C và D. A phụ thuộc trực tiếp vào B và gián tiếp vào C, D. Nếu C có lỗ hổng, ứng dụng A vẫn có thể chịu ảnh hưởng dù nhóm phát triển không gọi API của C trực tiếp.

Độ sâu của cây phụ thuộc và số lượng package có thể thay đổi khi cập nhật phiên bản hoặc thay đổi cấu hình build. Vì vậy, cần kiểm kê kết quả phân giải dependency thực tế, không chỉ đọc các khai báo trực tiếp.

### 1.2. Dependency theo giai đoạn sử dụng

Một thành phần có thể chỉ được dùng ở một giai đoạn cụ thể:

| Nhóm | Mục đích | Ví dụ | Rủi ro cần xem xét |
|---|---|---|---|
| Build-time | Biên dịch và đóng gói phần mềm | Compiler, build plugin, package manager | Mã độc hoặc hành vi không an toàn trong quá trình build |
| Development-time | Hỗ trợ phát triển và kiểm thử | Test framework, linter, IDE plugin | Rò rỉ secret hoặc quyền truy cập từ máy phát triển |
| Test-time | Chạy kiểm thử tự động | Test runner, mock server, browser driver | Môi trường test có quyền hoặc dữ liệu quá rộng |
| Runtime | Cần thiết khi ứng dụng đang chạy | Framework, driver, thư viện xử lý dữ liệu | Khai thác lỗ hổng trong luồng xử lý thực tế |
| Deployment-time | Triển khai và cấu hình môi trường | Helm chart, deployment action, IaC module | Thay đổi hạ tầng hoặc cấp quyền sai |
| Operational | Hỗ trợ vận hành và quan sát | Agent, log forwarder, backup tool | Truy cập đặc quyền và ảnh hưởng diện rộng |

Phân loại theo giai đoạn giúp đánh giá khả năng tiếp cận và tác động. Một package chỉ dùng để build vẫn có thể có rủi ro cao nếu nó chạy script với quyền truy cập token phát hành hoặc secret của pipeline.

## 2. Phạm vi của dependency inventory

Phạm vi kiểm kê cần phù hợp với kiến trúc và mục tiêu bảo mật. Một danh mục chỉ có thư viện ứng dụng sẽ bỏ sót các phụ thuộc có thể tác động đến quá trình phát hành, hạ tầng hoặc dữ liệu.

### 2.1. Thành phần phần mềm

Bao gồm:

- Thư viện và package trực tiếp, gián tiếp.
- Framework, runtime, SDK và driver.
- Package hệ điều hành và thành phần hệ thống.
- Image container, image nền và các lớp được đóng gói.
- Plugin, extension, module và binary được phân phối kèm ứng dụng.
- Thành phần độc quyền hoặc package do tổ chức tự phát triển.

### 2.2. Công cụ và chuỗi build

Bao gồm compiler, build tool, package manager, plugin, runner CI/CD, action, script triển khai, công cụ ký mã, registry và nơi lưu artifact. Các thành phần này có thể có quyền đọc source code, secret, token, artifact hoặc quyền triển khai production.

### 2.3. Dịch vụ và tích hợp

Bao gồm API nội bộ, API đối tác, SaaS, cổng thanh toán, dịch vụ email/SMS, identity provider, hệ thống hỗ trợ khách hàng, nền tảng phân tích và dịch vụ xử lý tệp. Với mỗi tích hợp, cần ghi nhận dữ liệu trao đổi, danh tính kết nối, quyền, endpoint và nhà cung cấp.

### 2.4. Hạ tầng và dịch vụ nền tảng

Bao gồm dịch vụ cloud, cơ sở dữ liệu, cache, message broker, DNS, CDN, WAF, load balancer, secret manager, key management service, logging, monitoring, backup và network service. Đây có thể là phụ thuộc dùng chung cho nhiều ứng dụng.

### 2.5. Danh tính và quyền của dependency

Một dependency thường cần credential hoặc danh tính máy để gọi dịch vụ khác. Cần ghi nhận service account, workload identity, role, API key, token, chứng thư máy và phạm vi quyền liên quan. Secret thực tế không nên được sao chép vào inventory; chỉ lưu định danh tham chiếu, nơi quản lý, chủ sở hữu và quy trình luân chuyển.

## 3. Vì sao cần kiểm kê dependency?

Dependency inventory có vai trò trong nhiều hoạt động bảo mật:

1. **Đánh giá lỗ hổng:** xác định ứng dụng, image và môi trường nào đang chứa phiên bản thành phần bị ảnh hưởng.
2. **Quản lý chuỗi cung ứng:** biết package đến từ đâu, ai phát hành, cách xác minh tính toàn vẹn và thành phần nào được đưa vào artifact.
3. **Hiểu đường tấn công:** nhận biết thành phần nào có thể gọi dịch vụ khác, đọc dữ liệu hoặc sử dụng quyền đặc biệt.
4. **Giảm phụ thuộc không cần thiết:** tìm package, tích hợp hoặc dịch vụ đã lỗi thời, không còn dùng hoặc có quyền quá rộng.
5. **Ứng phó sự cố nhanh hơn:** khoanh vùng sản phẩm, phiên bản, môi trường và khách hàng có thể bị ảnh hưởng.
6. **Quản lý thay đổi:** đánh giá tác động khi nâng cấp, thay thế, thêm hoặc gỡ một dependency.
7. **Hỗ trợ kiểm toán và tuân thủ:** cung cấp bằng chứng về thành phần được sử dụng, nguồn gốc và trách nhiệm quản lý.

Không có inventory đáng tin cậy, tổ chức khó trả lời nhanh câu hỏi “chúng ta có sử dụng thành phần này ở đâu?” hoặc “nếu nhà cung cấp này bị xâm phạm thì những hệ thống nào bị ảnh hưởng?”.

## 4. Trường thông tin cần thu thập

Một bản ghi dependency cần đủ chi tiết để định danh, truy vết, đánh giá và giao trách nhiệm. Các trường phù hợp tùy loại dependency, nhưng có thể dùng cấu trúc chung sau:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| Dependency ID | Định danh bản ghi | DEP-PAYMENT-SDK-01 |
| Tên thành phần | Tên package, dịch vụ hoặc công cụ | payment-client |
| Hệ sinh thái / loại | Hệ package hoặc loại dịch vụ | npm, Maven, container, SaaS |
| Phiên bản / định danh | Phiên bản, digest, release hoặc mã dịch vụ | 4.2.1, sha256 digest |
| Nguồn | Registry, repository, vendor hoặc endpoint | Registry chính thức của nhà cung cấp |
| Thành phần sử dụng | Ứng dụng, image hoặc pipeline tiêu thụ dependency | checkout-api |
| Quan hệ | Trực tiếp, gián tiếp hoặc dịch vụ ngoài | Transitive |
| Giai đoạn | Build, test, runtime, deployment, operational | Runtime |
| Chủ sở hữu | Nhóm chịu trách nhiệm cập nhật và chấp nhận rủi ro | Nhóm thanh toán |
| Vị trí triển khai | Repository, artifact, cluster, account hoặc môi trường | Production cluster |
| Mức tiếp cận | Internet-facing, nội bộ, build-only hoặc đặc quyền | Runtime nội bộ |
| Quyền và dữ liệu | Credential, dữ liệu hoặc hành động dependency có thể truy cập | Đọc secret thanh toán qua workload identity |
| Trạng thái | Đang dùng, thử nghiệm, ngừng dùng hoặc chờ gỡ | Active |
| Rủi ro / phát hiện | CVE, cấu hình yếu, license hoặc nguồn không rõ | Có bản cập nhật bảo mật |
| Bằng chứng | Manifest, lockfile, SBOM, scan hoặc cấu hình | SBOM của release |
| Ngày xác minh | Thời điểm inventory được đối chiếu | Ngày build gần nhất |

Không phải mọi dependency đều có phiên bản theo cách giống nhau. Dịch vụ SaaS có thể cần ghi plan, region, endpoint, tenant account và phiên bản API; image container cần ghi digest; API bên ngoài cần ghi phiên bản contract hoặc endpoint. Dùng định danh phù hợp với loại thành phần để tránh ghi nhận một tên chung chung không thể truy vết.

### 4.1. Ghi nhận quan hệ phụ thuộc

Danh mục nên thể hiện dependency nào được thành phần nào sử dụng và nó lại phụ thuộc vào thành phần nào. Quan hệ này tạo thành dependency graph.

Ví dụ:

~~~text
checkout-api
  -> payment-client 4.2.1
       -> http-library 3.8.0
       -> json-library 2.5.0
  -> identity-service
       -> identity-provider
  -> payment-gateway API
  -> secrets-manager
~~~

Khi một package có lỗ hổng, đồ thị giúp truy ngược các ứng dụng và artifact có thể bị ảnh hưởng. Khi một dịch vụ bên ngoài gặp sự cố, đồ thị giúp xác định những chức năng nào phụ thuộc vào dịch vụ đó.

### 4.2. Ví dụ bản ghi dependency

Ví dụ YAML minh họa một dependency phần mềm. Giá trị là giả định và không mô tả hệ thống thực tế:

~~~yaml
dependency_id: DEP-CHECKOUT-HTTP-01
name: http-library
ecosystem: npm
version: 3.8.0
source: approved-package-registry
used_by:
  - checkout-api
relationship: transitive
introduced_by: payment-client
phase:
  - runtime
owner: payments-team
environment:
  - staging
  - production
status: active
evidence:
  - lockfile
  - release-sbom
last_verified: 2026-11-20
~~~

Inventory không nên chứa token, mật khẩu, private key hoặc nội dung dữ liệu khách hàng. Những thông tin này phải được giữ trong hệ thống quản lý bí mật hoặc kho dữ liệu có kiểm soát; inventory chỉ tham chiếu đến nơi lưu và quyền liên quan.

## 5. Nguồn phát hiện và xác minh dependency

Không có một nguồn duy nhất thể hiện toàn bộ dependency. Cần đối chiếu khai báo của nhà phát triển với artifact được build và những gì thực sự đang chạy.

### 5.1. Repository và manifest

Manifest mô tả dependency mà dự án khai báo. Lockfile ghi lại phiên bản đã được phân giải và thường bao gồm dependency gián tiếp. Ví dụ:

- package.json và package-lock.json trong hệ sinh thái npm.
- pom.xml và các kết quả phân giải dependency của Maven.
- build.gradle và Gradle lockfile.
- requirements.txt, pyproject.toml và lockfile của Python.
- go.mod và go.sum.
- Cargo.toml và Cargo.lock.
- Gemfile và Gemfile.lock.

Manifest giúp hiểu ý định khai báo; lockfile giúp xác định phiên bản đã khóa. Tuy nhiên, chúng không nhất thiết phản ánh chính xác mọi package được đóng vào image hoặc mọi thành phần được thêm thủ công khi triển khai.

### 5.2. Artifact và image đã build

Phân tích artifact sau build giúp xác định thành phần thực sự được đóng gói. Có thể quét JAR, WAR, binary, package archive, image container và các lớp image. Nên ghi nhận digest hoặc định danh bất biến để liên kết kết quả kiểm kê với đúng artifact được phát hành.

Một image nền có thể chứa package hệ điều hành mà manifest ứng dụng không đề cập. Tương tự, một binary có thể mang theo thư viện được liên kết tĩnh. Nếu chỉ quét manifest ở repository, các thành phần này có thể bị bỏ sót.

### 5.3. SBOM

**Software Bill of Materials (SBOM)** là bản kê các thành phần phần mềm trong một sản phẩm hoặc artifact. SBOM có thể ghi package, phiên bản, nhà cung cấp, quan hệ giữa các thành phần và thông tin định danh phục vụ truy vết.

Hai định dạng phổ biến là:

- **SPDX:** định dạng và đặc tả dùng để mô tả thành phần phần mềm, license và thông tin liên quan.
- **CycloneDX:** định dạng SBOM hỗ trợ mô tả thành phần, quan hệ và nhiều loại thông tin phục vụ quản lý rủi ro chuỗi cung ứng.

SBOM có thể được tạo từ source, build hoặc artifact. Cần ghi rõ SBOM được tạo ở giai đoạn nào, công cụ và phiên bản nào đã tạo, phạm vi quét, thời điểm tạo và artifact tương ứng. SBOM không tự chứng minh phần mềm an toàn, không bảo đảm phát hiện mọi thành phần và không thay thế việc xác minh nguồn gốc hay đánh giá khả năng khai thác.

### 5.4. Container, cloud và môi trường đang chạy

Đối chiếu với container registry, cluster, workload inventory, package inventory của máy chủ, cấu hình cloud và dịch vụ đang hoạt động. Việc này giúp phát hiện khác biệt giữa thứ được khai báo trong repository và thứ đang triển khai.

Các tình huống cần tìm:

- Image chạy khác digest so với artifact được phê duyệt.
- Package được cài thủ công trên máy chủ mà không có trong manifest.
- Workload sử dụng image nền cũ hoặc đã bị thu hồi.
- Dịch vụ cloud hoặc SaaS được tạo ngoài quy trình quản lý.
- Tích hợp bên ngoài đang hoạt động nhưng không có owner hoặc hồ sơ.

### 5.5. CI/CD và công cụ build

Kiểm kê pipeline cần bao gồm runner, plugin, action, task, script, image build, registry, secret và quyền triển khai. Cần lưu phiên bản hoặc digest của thành phần quan trọng, nguồn tải, người duy trì và quyền mà nó được cấp.

Các action hoặc plugin tham chiếu một nhánh thay đổi được có thể đưa mã mới vào pipeline mà không cần thay đổi rõ ràng trong repository. Với thành phần quan trọng, nên ghim phiên bản hoặc digest, xác minh nguồn và rà soát quyền truy cập.

### 5.6. Dịch vụ và nhà cung cấp bên ngoài

Đối chiếu danh sách tích hợp trong kiến trúc, API gateway, cấu hình ứng dụng, hợp đồng, danh mục SaaS và hồ sơ nhà cung cấp. Ghi nhận endpoint, dữ liệu được gửi/nhận, danh tính kết nối, phạm vi quyền, vùng xử lý, chủ sở hữu và cơ chế thay thế khi dịch vụ không sẵn sàng.

Không nên coi một nhà cung cấp là dependency chỉ vì có hợp đồng. Cần xác minh dịch vụ thực tế nào được gọi, ứng dụng nào đang sử dụng và dữ liệu nào đang được trao đổi.

## 6. Từ inventory đến SBOM và dependency graph

Inventory, SBOM và dependency graph có quan hệ bổ trợ:

| Khái niệm | Trả lời câu hỏi | Phạm vi |
|---|---|---|
| Dependency inventory | Tổ chức đang phụ thuộc vào những thành phần nào và ai quản lý? | Phần mềm, dịch vụ, hạ tầng, công cụ và quan hệ |
| SBOM | Artifact hoặc sản phẩm phần mềm chứa những thành phần nào? | Thành phần phần mềm trong một sản phẩm hoặc bản build |
| Dependency graph | Thành phần nào phụ thuộc vào thành phần nào? | Quan hệ trực tiếp và gián tiếp |
| Vulnerability report | Thành phần nào có điểm yếu đã biết? | Phát hiện bảo mật gắn với package/phiên bản |
| Provenance / attestation | Artifact được tạo ra từ nguồn và quy trình nào? | Nguồn gốc và bằng chứng build/phát hành |

Một quy trình có thể tạo SBOM cho từng release, nhập kết quả vào inventory chung, liên kết package với ứng dụng và nhóm sở hữu, rồi xây dựng dependency graph để hỗ trợ phân tích ảnh hưởng. Khi có cảnh báo mới, tổ chức truy vấn inventory để tìm đúng artifact, môi trường và chủ sở hữu cần hành động.

### 6.1. Nguồn gốc và tính toàn vẹn

Tên package và phiên bản chưa đủ để chứng minh thành phần đến từ nguồn tin cậy. Cần xem registry, publisher, chữ ký hoặc checksum, quy trình build, artifact digest và bằng chứng provenance nếu có.

Một package độc hại có thể dùng tên gần giống package phổ biến, bị chiếm tài khoản maintainer hoặc được phát hành qua registry không được phê duyệt. Vì vậy, kiểm kê nên ghi nhận nguồn thực tế và quy trình xác minh, không chỉ tên package.

### 6.2. Độ đầy đủ và giới hạn của SBOM

SBOM có thể thiếu thành phần do công cụ không nhận diện được binary, thư viện liên kết tĩnh, package được cài động hoặc thành phần do nhà cung cấp đóng gói. SBOM cũ cũng có thể không còn đại diện cho artifact đang chạy. Nên liên kết SBOM với digest của artifact và tái tạo khi build hoặc dependency thay đổi.

## 7. Đánh giá rủi ro của dependency

Không phải mọi dependency có cảnh báo đều tạo rủi ro như nhau. Ưu tiên cần xét cả mức độ nghiêm trọng của điểm yếu lẫn khả năng thành phần được tiếp cận và ảnh hưởng đến hệ thống.

Các yếu tố cần xem:

- **Mức độ nghiêm trọng:** điểm yếu có thể dẫn đến thực thi mã, đọc dữ liệu, vượt quyền, từ chối dịch vụ hoặc tác động khác ở mức nào?
- **Khả năng khai thác:** có mã khai thác công khai, khai thác thực tế hoặc điều kiện khai thác dễ đạt được không?
- **Khả năng tiếp cận:** dependency có nằm trong đường xử lý dữ liệu không tin cậy, endpoint công khai hoặc pipeline có quyền cao không?
- **Reachability:** đoạn mã dễ bị ảnh hưởng có thực sự được nạp hoặc gọi trong sản phẩm không? Việc chưa thấy đường gọi không tự động chứng minh không thể khai thác.
- **Quyền của thành phần:** dependency hoặc công cụ có thể đọc secret, ghi artifact, truy cập dữ liệu hoặc triển khai production không?
- **Tầm ảnh hưởng:** có bao nhiêu ứng dụng, image, môi trường, tenant hoặc khách hàng phụ thuộc?
- **Nguồn gốc và khả năng thay thế:** package có được duy trì, có bản sửa và có phương án thay thế không?
- **License và nghĩa vụ:** điều kiện sử dụng có phù hợp với sản phẩm và chính sách tổ chức không?

Ví dụ, một lỗ hổng trong thư viện xử lý request được dùng trên API công khai có thể cần ưu tiên cao nếu dữ liệu đầu vào đi qua đoạn mã bị ảnh hưởng. Một package chỉ dùng trong test có thể có mức phơi lộ khác, nhưng vẫn cần đánh giá nếu pipeline chạy test có quyền truy cập secret hoặc artifact phát hành.

Không nên xếp hạng chỉ theo số lượng CVE hoặc điểm CVSS. Cần kết hợp phiên bản, trạng thái vá, khả năng khai thác, reachability, quyền, mức phơi lộ và tác động nghiệp vụ. Việc một package chưa có CVE cũng không chứng minh nó an toàn hoặc có nguồn gốc đáng tin cậy.

## 8. Liên kết dependency với attack path

Dependency có thể là điểm đầu, mắt xích trung gian hoặc đường lan truyền trong một attack path.

Ví dụ 1: một thư viện xử lý tệp có lỗ hổng được gọi từ API tải tệp công khai. Kẻ tấn công gửi tệp được tạo đặc biệt, kích hoạt lỗi trong thư viện và tác động đến tiến trình ứng dụng. Từ tiến trình đó, kẻ tấn công có thể tìm cách truy cập dữ liệu hoặc credential mà workload được cấp.

Ví dụ 2: một action CI/CD của bên thứ ba bị chiếm quyền phát hành. Pipeline sử dụng action đó với token có quyền ghi artifact và triển khai. Mã độc có thể làm thay đổi gói phát hành và được đưa lên production.

Sơ đồ khái quát một đường tấn công qua dependency:

~~~mermaid
flowchart LR
  attacker["Tác nhân"] --> entry["API hoặc pipeline"]
  entry --> dep["Dependency bị xâm phạm"]
  dep --> process["Ứng dụng / build process"]
  process --> credential["Credential hoặc quyền workload"]
  credential --> target["Dữ liệu hoặc môi trường quan trọng"]
~~~

Inventory có giá trị khi liên kết được dependency với thành phần tiêu thụ, luồng dữ liệu, quyền và tài sản đích. Nếu chỉ có danh sách package rời rạc, đội ngũ khó xác định đường lan truyền hoặc mức độ ưu tiên thực tế.

## 9. Quản lý và giảm rủi ro dependency

Sau khi phát hiện và đánh giá, có thể chọn biện pháp phù hợp:

### 9.1. Cập nhật hoặc thay thế

- Nâng cấp lên phiên bản đã sửa theo hướng dẫn của nhà cung cấp.
- Thay thế package không còn được duy trì hoặc không có nguồn phát hành đáng tin.
- Gỡ dependency không còn sử dụng.
- Hạn chế tính năng hoặc module không cần thiết nếu có thể cấu hình an toàn.
- Kiểm tra tương thích, regression và ảnh hưởng trước khi triển khai.

### 9.2. Kiểm soát nguồn và quy trình phát hành

- Chỉ sử dụng registry và nguồn package được phê duyệt.
- Khóa phiên bản và xác minh checksum hoặc digest cho thành phần quan trọng.
- Xác minh chữ ký, publisher và provenance khi có hỗ trợ.
- Bảo vệ tài khoản maintainer, quyền publish và quyền sửa repository.
- Tạo SBOM cho artifact và lưu bằng chứng gắn với release.
- Hạn chế script cài đặt hoặc hook chạy tự động với quyền cao.

### 9.3. Giảm quyền và phạm vi ảnh hưởng

- Chạy build và workload với quyền tối thiểu.
- Tách secret build khỏi secret runtime và giới hạn thời hạn token.
- Cô lập runner, môi trường build và môi trường triển khai.
- Giới hạn network egress và endpoint mà dependency được phép gọi.
- Phân đoạn dịch vụ dùng chung và bảo vệ dữ liệu mà dependency có thể truy cập.
- Theo dõi hành vi bất thường của package, plugin và service account.

### 9.4. Xử lý khi chưa thể vá ngay

Nếu chưa thể nâng cấp vì tương thích hoặc phụ thuộc nghiệp vụ, cần ghi nhận lý do, chủ sở hữu chấp nhận rủi ro, thời hạn xem xét và biện pháp giảm thiểu. Có thể tắt chức năng bị ảnh hưởng, giới hạn nguồn truy cập, chặn loại dữ liệu kích hoạt lỗi hoặc cô lập thành phần. Biện pháp bù trừ phải được xác minh và có ngày hết hạn; không để ngoại lệ trở thành trạng thái vĩnh viễn không được rà soát.

## 10. Quy trình xây dựng dependency inventory

Một quy trình thực tế có thể triển khai theo các bước:

### Bước 1: Xác định phạm vi

Liệt kê ứng dụng, repository, artifact, image, pipeline, môi trường và dịch vụ cần kiểm kê. Xác định có bao gồm dependency build, test, runtime, cloud, SaaS và nhà cung cấp bên ngoài hay không. Ghi lại các giả định và phần chưa thể quan sát.

### Bước 2: Thu thập từ nhiều nguồn

Đọc manifest và lockfile, tạo SBOM, quét artifact và image, thu thập cấu hình CI/CD, đối chiếu workload đang chạy và danh sách tích hợp. Ghi nguồn và thời điểm thu thập để có thể đánh giá độ mới.

### Bước 3: Chuẩn hóa định danh

Chuẩn hóa tên, hệ sinh thái, phiên bản, publisher, registry và digest. Xử lý các alias hoặc tên khác nhau của cùng một package. Không gộp hai thành phần chỉ vì tên giống nhau nếu nguồn, namespace hoặc publisher khác nhau.

### Bước 4: Xác định quan hệ và chủ sở hữu

Liên kết dependency với repository, ứng dụng, image, pipeline, dịch vụ tiêu thụ và nhóm sở hữu. Ghi rõ trực tiếp hay gián tiếp, giai đoạn sử dụng và quyền liên quan.

### Bước 5: Xác minh với trạng thái thực tế

So sánh khai báo với artifact và môi trường đang chạy. Điều tra thành phần không rõ nguồn, phiên bản lệch, package cài thủ công, image cũ và dịch vụ không có chủ sở hữu.

### Bước 6: Đánh giá và ưu tiên

Kết hợp lỗ hổng, reachability, exposure, quyền, tác động, nguồn gốc và khả năng thay thế. Chọn hành động, người chịu trách nhiệm và thời hạn.

### Bước 7: Duy trì theo thay đổi

Cập nhật inventory mỗi khi build, release, thay đổi lockfile, nâng image, thêm tích hợp hoặc thay đổi dịch vụ. Định kỳ đối chiếu với trạng thái runtime và xác nhận owner.

## 11. Tích hợp kiểm kê vào CI/CD

Đưa kiểm kê vào quy trình build giúp có dữ liệu mới ở mỗi release và phát hiện dependency không được phê duyệt trước khi phát hành.

Một pipeline minh họa:

~~~mermaid
flowchart TD
  source["Source và lockfile"] --> resolve["Resolve dependency"]
  resolve --> scan["Quét package và license"]
  scan --> build["Build artifact / container"]
  build --> sbom["Tạo SBOM gắn với digest"]
  sbom --> verify["Xác minh nguồn và policy"]
  verify --> decision{"Đạt điều kiện phát hành?"}
  decision -->|Có| publish["Publish artifact"]
  decision -->|Không| review["Tạo finding và yêu cầu xử lý"]
  publish --> inventory["Cập nhật dependency inventory"]
  review --> inventory
~~~

Policy có thể quy định:

- Không cho phát hành dependency có nguồn không được phê duyệt.
- Yêu cầu có lockfile và SBOM cho release thuộc phạm vi.
- Chặn hoặc yêu cầu phê duyệt với lỗ hổng vượt ngưỡng đã thống nhất.
- Yêu cầu digest bất biến cho image và artifact quan trọng.
- Kiểm tra license theo chính sách sử dụng phần mềm.
- Yêu cầu owner và trạng thái xử lý cho ngoại lệ.

Không nên biến pipeline thành một cổng chặn không có ngữ cảnh. Finding cần chỉ rõ package, phiên bản, ứng dụng, đường phụ thuộc, bằng chứng, mức ảnh hưởng và hướng xử lý để nhóm phát triển có thể hành động.

## 12. Duy trì chất lượng inventory

Dependency inventory nhanh chóng lỗi thời nếu chỉ tạo một lần. Package có thể được cập nhật, dịch vụ có thể thay endpoint, image có thể được build lại và nhóm sở hữu có thể thay đổi.

Nên theo dõi các chỉ số:

- Tỷ lệ ứng dụng và artifact quan trọng có inventory hoặc SBOM còn hiệu lực.
- Tỷ lệ dependency có nguồn, phiên bản và owner xác định.
- Số dependency không còn được duy trì hoặc có nguồn không rõ.
- Số dependency có lỗ hổng chưa xử lý theo mức ưu tiên.
- Thời gian từ khi công bố lỗ hổng đến khi xác định được các sản phẩm bị ảnh hưởng.
- Thời gian xử lý dependency rủi ro cao.
- Số ngoại lệ quá hạn hoặc chưa có người chịu trách nhiệm.
- Mức chênh lệch giữa inventory khai báo và thành phần thực tế đang chạy.

Chỉ số cần được diễn giải theo phạm vi và độ đầy đủ của dữ liệu. Một ứng dụng có ít finding không nhất thiết an toàn hơn nếu inventory của nó thiếu hoặc công cụ quét không nhận diện được thành phần.

## 13. Ví dụ thực hành: truy vết một dependency có lỗ hổng

Giả sử một thông báo bảo mật cho biết thư viện xử lý HTTP có lỗ hổng ở một dải phiên bản. Đội ngũ có thể:

1. Tra cứu package và phiên bản bị ảnh hưởng trong inventory.
2. Tìm dependency trực tiếp và gián tiếp có chứa thư viện đó.
3. Xác định repository, artifact, image và môi trường đang sử dụng.
4. Kiểm tra thư viện có nằm trong luồng xử lý có thể tiếp cận từ đầu vào không tin cậy hay không.
5. Xác định quyền của tiến trình và dữ liệu mà nó có thể truy cập.
6. Chỉ định owner cho từng ứng dụng hoặc image bị ảnh hưởng.
7. Nâng cấp hoặc áp dụng biện pháp giảm thiểu đã được phê duyệt.
8. Build lại, quét lại, tạo SBOM mới và xác minh digest được triển khai.
9. Cập nhật trạng thái finding và lưu bằng chứng xử lý.

Nếu inventory thể hiện quan hệ dependency và artifact rõ ràng, tổ chức có thể tìm phạm vi ảnh hưởng mà không phải suy đoán từ tên dự án hoặc yêu cầu từng nhóm tự kiểm tra thủ công.

## 14. Những sai lầm thường gặp

- **Chỉ kiểm kê dependency trực tiếp:** bỏ qua package gián tiếp và thành phần được đóng trong image.
- **Chỉ dựa vào manifest:** không đối chiếu artifact đã build và workload đang chạy.
- **SBOM không gắn với release:** không biết bản kê thuộc artifact hoặc digest nào.
- **Không ghi nguồn package:** bỏ sót rủi ro package giả mạo, registry không tin cậy hoặc publisher bị chiếm quyền.
- **Bỏ qua dependency build:** quên rằng công cụ build và action CI/CD có thể truy cập secret và quyền phát hành.
- **Không liên kết owner:** finding tồn tại nhưng không có nhóm chịu trách nhiệm xử lý.
- **Đánh giá chỉ theo CVE:** bỏ qua reachability, exposure, quyền và tác động thực tế.
- **Không theo dõi dịch vụ bên ngoài:** API, SaaS và nhà cung cấp tiếp tục xử lý dữ liệu dù inventory phần mềm đã đầy đủ.
- **Không cập nhật theo release:** inventory cũ không còn phản ánh những gì thực sự được triển khai.
- **Lưu secret trong inventory:** tạo thêm một kho thông tin nhạy cảm có thể bị lạm dụng.

## 15. Tự kiểm tra

1. Dependency trực tiếp khác dependency gián tiếp như thế nào?
2. Vì sao lockfile và SBOM cung cấp thông tin khác nhau, và cần liên kết chúng với artifact ra sao?
3. Một dependency chỉ chạy trong pipeline build vẫn có thể ảnh hưởng đến production bằng cách nào?
4. Khi một package có lỗ hổng, vì sao cần biết reachability, quyền và artifact đang chạy?
5. Những nguồn nào cần đối chiếu để phát hiện khác biệt giữa dependency khai báo và dependency thực tế?

Dependency inventory là nền tảng để hiểu những thành phần mà ứng dụng và quy trình vận hành đang dựa vào. Khi danh mục có định danh, phiên bản, nguồn gốc, quan hệ, chủ sở hữu và bằng chứng cập nhật, đội ngũ có thể truy vết ảnh hưởng, đánh giá đường tấn công, xử lý lỗ hổng và kiểm soát thay đổi trong toàn bộ chuỗi cung ứng.
