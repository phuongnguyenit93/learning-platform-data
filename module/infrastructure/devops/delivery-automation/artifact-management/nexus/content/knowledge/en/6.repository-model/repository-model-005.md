# Đọc ma trận hỗ trợ loại kho của từng định dạng trong Nexus Repository

## 1. Bối cảnh và mục tiêu

**Sonatype Nexus Repository** quản lý artifact trong chuỗi build, kiểm thử và phát hành: thư viện Maven, package npm, Docker/OCI image, Python wheel, chart Helm và nhiều định dạng khác. Để triển khai đúng mô hình **hosted / proxy / group**, người vận hành phải trả lời hai câu hỏi theo thứ tự:

1. Nexus có hỗ trợ **định dạng artifact** mà package manager hoặc công cụ CI/CD sẽ sử dụng không?
2. Với định dạng đó, những **loại repository** nào được hỗ trợ: **Proxy**, **Hosted**, **Group**?

Câu trả lời nằm ở **ma trận hỗ trợ định dạng và loại kho**. Mỗi ô của ma trận thể hiện một khả năng sản phẩm, không nhất thiết khẳng định repository đã tồn tại, đã bật, đã cấp quyền hoặc đã thử hoạt động trên máy chủ của bạn.

Bài học thuộc chương **Mô hình repository**. Sau khi học, bạn có thể đọc chính xác các hàng/cột trong bảng, nhận biết tổ hợp không hỗ trợ, đối chiếu với phiên bản và edition đang chạy, thiết kế đường đọc/ghi Maven, npm, Docker, và giải thích vì sao ma trận là đầu vào quan trọng cho phân quyền, cache, retention, tích hợp CI/CD, sao lưu và xử lý lỗi.

> **Nguồn ma trận:** [Sonatype Nexus Repository — Formats](https://help.sonatype.com/en/formats.html). Bảng chính thức được ghi nhận cập nhật ngày **05/08/2026** tại thời điểm biên soạn bài (**30/11/2026**). Khi triển khai, kiểm tra lại tài liệu mới nhất, release notes và danh sách recipe **trên phiên bản Nexus thực tế**.

## 2. Năm khái niệm phải phân biệt

| Khái niệm | Câu hỏi trả lời | Ví dụ | Không được nhầm với |
|---|---|---|---|
| **Format** (định dạng) | Artifact dùng giao thức, metadata, quy ước tên và cấu trúc nào? | `maven2`, `npm`, `docker`, `pypi`, `raw` | Tên repository hoặc tên blob store |
| **Repository type** (loại kho) | Nexus xử lý nguồn artifact bằng cách nào? | Hosted, Proxy, Group | Format hoặc edition |
| **Repository instance** (kho đã tạo) | Kho cụ thể nào tồn tại trên máy chủ? | `maven-releases`, `npm-proxy`, `docker-all` | Khả năng có thể tạo của sản phẩm |
| **Version / edition / feature** | Tổ hợp nào đã được hỗ trợ trong bản đang chạy và giấy phép hiện hữu? | Nexus 3.x, edition, plugin được cài | Một bảng ma trận bất biến cho mọi release |
| **Quyền và trạng thái vận hành** | Người dùng/CI có được truy cập không; kho có online không? | Role `read`, `add`; kết nối upstream; TLS | Dấu tích “Supported” trong bảng tài liệu |

Tên `maven2` trong Nexus Repository 3 là **định danh format**; không có nghĩa ứng dụng đang chạy Nexus Repository 2. Một kho có format `docker` không phải vì thế mà có cùng đường URL và cách xác thực với kho format `npm`.

### Ba loại repository

| Type | Tác dụng | Đặc trưng quan trọng | Trường hợp điển hình |
|---|---|---|---|
| **Hosted** | Nexus là nơi lưu artifact do người dùng/CI **publish** | Có blob store, chính sách deploy/ghi đè, quyền ghi và retention | Phát hành JAR nội bộ, npm private package, Docker image của đội ứng dụng |
| **Proxy** | Đọc và **cache** artifact từ upstream registry | Có remote URL, xác thực upstream, metadata/component cache, trạng thái upstream | Cache Maven Central, npm registry, Docker Hub |
| **Group** | Gom nhiều kho cùng format thành **một endpoint đọc** | Có danh sách member theo thứ tự; có thể chứa hosted, proxy và group tương thích | `maven-public`, `npm-all`, `docker-all` |

Group giúp đơn giản hóa cấu hình client; thông thường **CI publish vào Hosted**, còn các pipeline và developer **consume qua Group**. Không dùng Group làm đích publish chỉ vì nó chứa Hosted member. Trước khi dùng bất kỳ cơ chế ghi khác, cần xác nhận rõ tài liệu và API phù hợp phiên bản.

## 3. Cách đọc ma trận: hàng, cột và ký hiệu

Trong bảng **Formats** của Sonatype, mỗi **hàng** ứng với một format; mỗi **cột** đánh dấu khả năng tạo loại kho:

| Format | Proxy | Hosted | Group |
|---|:---:|:---:|:---:|
| Maven | ✓ | ✓ | ✓ |
| npm | ✓ | ✓ | ✓ |
| APT | ✓ | ✓ | ✗ |
| Git LFS | ✗ | ✓ | ✗ |
| CocoaPods | ✓ | ✗ | ✗ |

**Chú giải:**

- **✓ (Supported):** tài liệu sản phẩm công bố có loại kho tương ứng cho format đó. Vẫn phải xem mốc phiên bản, triển khai và tùy chọn cấu hình.
- **✗ (Not supported):** không có loại kho tương ứng trong bảng ở thời điểm kiểm tra. Không cố tạo “recipe” giả qua API; cần phương án kiến trúc khác.
- **? (Not verified):** ký hiệu dùng **trong bảng kiểm nội bộ của chúng ta**, không phải một trạng thái hỗ trợ chính thức. Dùng khi chưa thể xác nhận vì phiên bản/edition, plugin, quyền hoặc dữ liệu kiểm tra còn thiếu.

Ví dụ đọc theo từng hàng:

1. **Maven:** ba dấu ✓ cho biết có thể xây đường publish nội bộ (Hosted), cache upstream (Proxy), và đường đọc hợp nhất (Group).
2. **APT:** có ✓ ở Proxy và Hosted nhưng ✗ ở Group; có thể proxy/host package Debian/Ubuntu, song không chọn một endpoint APT Group như trong mô hình Maven. Cấu hình client phải dùng một hoặc nhiều source riêng được hỗ trợ.
3. **Git LFS:** chỉ Hosted có ✓; không thể giả định sẽ dùng Git LFS Proxy hoặc Group như Docker.
4. **CocoaPods:** chỉ Proxy có ✓; không thể suy ra có thể xuất bản package nội bộ bằng một CocoaPods Hosted repository trong Nexus.

**Lỗi đọc thường gặp:** gặp ô ✗ ở Group rồi kết luận format “không được Nexus hỗ trợ”. Đúng hơn là **format có thể được hỗ trợ ở một hoặc hai loại kho còn lại**. Hãy đọc **cả hàng**, sau đó ánh xạ tới nhu cầu thực tế.

## 4. Ma trận tham khảo cho các định dạng thường gặp

Bảng dưới là phần chọn lọc từ [Formats](https://help.sonatype.com/en/formats.html) của Sonatype để luyện cách đọc; nó **không thay thế ma trận chính thức** và không bảo đảm mọi release cũ đều có tất cả ô ✓. Trong bảng, thứ tự cột được giữ giống tài liệu: **Proxy → Hosted → Group**.

| Định dạng | Proxy | Hosted | Group | Điều cần để ý khi áp dụng |
|---|:---:|:---:|:---:|---|
| **Maven** (`maven2`) | ✓ | ✓ | ✓ | Release/snapshot policy; Gradle/Maven mirror; member order |
| **npm** | ✓ | ✓ | ✓ | Scoped package, `.npmrc`, token và registry cho `npm publish` |
| **Docker** | ✓ | ✓ | ✓ | Registry V2, hostname/port, TLS và Docker auth realm |
| **OCI** | ✓ | ✓ | ✓ | Xác minh công cụ OCI và loại artifact tương ứng, không tự đồng nhất với đường Docker đang có |
| **PyPI** | ✓ | ✓ | ✓ | `pip`/`twine`, index/simple API, credential |
| **NuGet** | ✓ | ✓ | ✓ | V2/V3 feed, NuGet client và phiên bản Nexus |
| **Raw** | ✓ | ✓ | ✓ | Lưu file bất kỳ theo đường dẫn; **không tự sinh** metadata Maven/npm/Docker |
| **Helm** | ✓ | ✓ | ✓ | Phân biệt Helm chart repository với Helm OCI flow |
| **Yum** | ✓ | ✓ | ✓ | RPM metadata, repo definition, GPG/signature |
| **Go** | ✓ | ✓* | ✓ | Hosted cho bản self-hosted được bổ sung từ **3.93** |
| **Conda** | ✓ | ✓ | ✓* | Group được bổ sung từ **3.92** |
| **Terraform** | ✓ | ✓ | ✓* | Group được bổ sung từ **3.90** |
| **APT** | ✓ | ✓ | ✗ | Không có Group theo ma trận; cần cấu hình source riêng |
| **CocoaPods** | ✓ | ✗ | ✗ | Chỉ Proxy |
| **p2 (Eclipse)** | ✓ | ✗ | ✗ | Chỉ Proxy |
| **Hugging Face** | ✓ | ✗ | ✗ | Chỉ Proxy trong ma trận tham khảo |
| **Git LFS** | ✗ | ✓ | ✗ | Chỉ Hosted |

Dấu **✓*** có **điều kiện phiên bản**. Ví dụ: một dòng Nexus trước 3.90 có thể chưa có Terraform Group dù tài liệu tổng quan hiện nay cho thấy ✓. Không được “suy diễn ngược” từ ma trận mới nhất rằng các phiên bản lịch sử đã có cùng khả năng.

Một số format khác cũng xuất hiện trong tài liệu mới, như **Alpine**, **Ansible**, **Composer**, **Conan**, **Pub/Flutter**, **R**, **RubyGems**, **Rust/Cargo** và **Swift**. Không bắt buộc nhớ từng ô: điều người vận hành cần làm là **tra đúng hàng trong trang Formats và đối chiếu với server đang chạy**. Với R và những format có chú thích riêng, còn phải đọc các **giới hạn về loại file/giao thức**, vì dấu ✓ không có nghĩa mọi loại package trong hệ sinh thái đều được xử lý như nhau.

### Ghi chú về định dạng legacy

Trang Formats có nhắc **Bower** ở trạng thái legacy và không tương thích với cơ sở dữ liệu H2/PostgreSQL hiện hành. Đừng nhìn tên format trong tài liệu cũ để quyết định mở repository mới; cần xét khả năng của **phiên bản, database và tài liệu sunset/legacy**. Nếu một plugin từng tạo thêm format tùy biến, hãy kiểm tra tính tương thích của plugin với đúng bản Nexus và kế hoạch hỗ trợ trước khi nâng cấp.

## 5. Ma trận sản phẩm khác ma trận của máy chủ thực tế

Để tránh thiết kế sai, phân tách ba lớp bằng chứng:

| Lớp | Nguồn | Nó chứng minh điều gì? | Nó **không** chứng minh điều gì? |
|---|---|---|---|
| **A. Tài liệu sản phẩm** | Sonatype Formats, Create a Repository, release notes | Tổ hợp format/type được công bố, mốc phiên bản và các giới hạn | Máy chủ đang dùng đã cập nhật hay có đủ quyền/plugin |
| **B. Cấu hình khả dụng** | Nexus UI **Create Repository**, API reference/Swagger của instance | Format và type nào instance hiện cho phép **tạo** | Kho đã được tạo hoặc client đã sử dụng được |
| **C. Repository đã cấu hình** | UI Repositories, REST `GET /service/rest/v1/repositories` | Tên kho, format, type, trạng thái và URL **đang tồn tại** | Toàn bộ tổ hợp có thể tạo hoặc quyền truy cập thực tế của CI |
| **D. Vận hành đầu cuối** | Maven/npm/Docker/apt/pip client, logs và quyền thử nghiệm | Luồng đọc/ghi có hoạt động từ môi trường sử dụng thực không | Các format/type khác không được kiểm thử |

**Ví dụ:** API liệt kê `maven-releases` (Hosted) và `maven-public` (Group), nhưng không có `npm-group`. Kết quả ấy chỉ cho biết **npm-group chưa được cấu hình**. Nó không đủ để kết luận phiên bản Nexus không hỗ trợ npm Group. Phải đối chiếu UI **Create Repository** và ma trận chính thức.

Ngược lại, tài liệu có dấu ✓ cho Docker Group không bảo đảm pipeline có thể pull: Registry V2 endpoint có thể đang cấu hình sai cổng, TLS, proxy hoặc quyền. Lớp kiểm thử client mới xác nhận được đường dùng thực tế.

### Quy trình kiểm tra phiên bản trước khi đọc bảng

1. Ghi **Nexus Repository version/build** thực tế từ trang About/System Information hoặc nguồn tương đương.
2. Ghi **edition/license**, plugin/extension và mô hình triển khai (native, container, Kubernetes).
3. Tìm hàng format tại [Formats](https://help.sonatype.com/en/formats.html); đọc cả dấu ✓/✗ và chú thích.
4. Với dấu ✓ có thể phụ thuộc version, tra **release notes** và tài liệu tạo kho đúng dòng build. Mốc 3.90, 3.92, 3.93 chỉ là các ví dụ; các định dạng khác cũng có thể thay đổi qua các release.
5. Trong UI của **chính instance**, vào **Settings → Repositories → Create Repository** (Nexus One UI) rồi chọn format và xem các type xuất hiện; Classic UI có cách hiển thị “recipe” khác.
6. Nếu một type không xuất hiện, phân biệt **unsupported**, **chưa được cài/enable**, **thiếu license**, **thiếu quyền** và **chưa kiểm tra** thay vì đánh đồng.

Để xem danh sách các kho **đã tạo**, dùng REST API theo phiên bản instance:

```bash
# Chỉ đọc cấu hình; curl yêu cầu mật khẩu tương tác cho tài khoản đã nhập.
export NEXUS_BASE_URL="https://nexus.example.internal"
export NEXUS_USER="repo-auditor"

curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories"
```

Lọc danh sách với `jq`:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER" \
  "$NEXUS_BASE_URL/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
```

Đầu ra **minh họa**:

```text
maven-releases  maven2  hosted  true  https://nexus.example.internal/repository/maven-releases/
maven-central   maven2  proxy   true  https://nexus.example.internal/repository/maven-central/
maven-public    maven2  group   true  https://nexus.example.internal/repository/maven-public/
npm-private     npm     hosted  true  https://nexus.example.internal/repository/npm-private/
```

**Cẩn thận:** endpoint `/service/rest/v1/repositories` thường trả về **repo đang tồn tại**, không phải **bảng format/type khả dụng**. Tùy version và quyền, một số trường hoặc API có thể khác; mở tài liệu API được cung cấp bởi **instance** trước khi tự động hóa. Mật khẩu/token phải nằm trong secret store; không nhúng vào câu lệnh hoặc log.

## 6. Chuyển một hàng ma trận thành quyết định thiết kế

Một dấu ✓ chỉ có ích khi ánh xạ với **hành động cần làm**:

| Yêu cầu nghiệp vụ | Kiểm tra cột | Nếu ✓ | Nếu ✗ |
|---|---|---|---|
| CI đẩy package nội bộ vào Nexus | **Hosted** | Tạo hosted, cấp quyền publish, cấu hình policy và storage | Chọn loại repository/giải pháp xuất bản khác được hỗ trợ |
| Developer/CI tải thư viện từ registry bên ngoài | **Proxy** | Cấu hình upstream, mạng, xác thực, cache và TLS | Trỏ client tới upstream được duyệt hoặc cơ chế phân phối khác |
| Một URL cho package nội bộ và external | **Group** | Tạo group, thêm members và kiểm tra thứ tự | Dùng nhiều endpoint trong client hoặc đổi thiết kế |
| Chỉ muốn lưu file bất kỳ | **Raw Hosted** | Có thể lưu binary, script hoặc archive theo path | Không dùng Raw để giả lập package manager chuyên dụng |
| Phát hành image cho Kubernetes | **Docker/OCI Hosted** theo client | Kiểm thử push/pull, manifest, digest, auth, endpoint | Thay loại format/registry theo khả năng thực tế |

### Quy tắc chọn URL

Ví dụ về ba URL của **cùng format Maven**:

```text
Read dependencies:
  https://nexus.example.internal/repository/maven-public/

Publish releases:
  https://nexus.example.internal/repository/maven-releases/

Publish snapshots:
  https://nexus.example.internal/repository/maven-snapshots/
```

Nexus không bắt buộc tất cả các kho phải đặt tên như vậy; đây là **quy ước thiết kế**. Maven dùng `settings.xml` để chỉ định mirror/group, `distributionManagement` để khai báo đích deploy. CI publish cần quyền ghi lên **đúng Hosted**; developer giải dependency cần quyền đọc trên group.

### Sơ đồ ý tưởng: hosted + proxy + group

```mermaid
flowchart LR
    CI["CI publish"] -->|push/upload| H["Hosted: artifact nội bộ"]
    DEV["Developer / CI resolve"] -->|download| G["Group: endpoint đọc"]
    G --> H
    G --> P["Proxy: cache upstream"]
    P -->|cache miss / refresh| U["Registry upstream"]
```

Sơ đồ đúng cho **format có cả ba cột ✓** và được tạo repository tương thích. Không áp dụng nguyên sơ đồ cho APT, Git LFS hay CocoaPods khi ma trận có dấu ✗ ở một số cột.

## 7. Ví dụ Maven: đọc đủ ba dấu ✓

Yêu cầu: doanh nghiệp dùng Maven Central để tải thư viện công khai và publish nội bộ cả release/snapshot.

**Đọc ma trận:** Maven có **Proxy ✓, Hosted ✓, Group ✓**.

**Thiết kế đề xuất:**

- `maven-central`: **Proxy** tới Maven Central, lưu cache theo policy.
- `maven-releases`: **Hosted** cho bản release đã kiểm duyệt; nên tránh ghi đè các release đã công bố.
- `maven-snapshots`: **Hosted** cho snapshot của CI; retention riêng với releases.
- `maven-public`: **Group** đọc từ các kho thành viên theo thứ tự đã chọn.

**Không đồng nhất khả năng với cấu hình:** thành viên `maven-public` chỉ có tác dụng nếu thực sự được thêm vào group; thứ tự member có thể ảnh hưởng resolve khi cùng tọa độ artifact có mặt ở nhiều kho.

Ví dụ cấu hình Maven client đọc qua group:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf` bằng `*` là **ví dụ**; với dự án có nhiều registry đặc thù, cần thiết kế ngoại lệ theo chính sách mirror để không làm sai dependency resolution. Khi chạy smoke test, kiểm tra log Maven thật sự tải từ Nexus, không chỉ nhìn build thành công.

**Kết luận từ ma trận:** đủ ba loại kho cho mô hình “CI ghi Hosted → người dùng đọc Group → Proxy cache bên ngoài”; bước kế tiếp mới kiểm tra quyền, upstream, deployment policy và retention.

## 8. Ví dụ npm: ba dấu ✓ nhưng cần hai luồng registry

Yêu cầu: web team cài package công khai và nội bộ, đồng thời CI publish package namespace của công ty.

**Đọc ma trận:** npm có **Proxy ✓, Hosted ✓, Group ✓**.

**Thiết kế:**

| Kho | Type | Vai trò | Ai được phép |
|---|---|---|---|
| `npm-upstream` | Proxy | Cache package từ registry công khai | Quyền read của developer/CI |
| `npm-private` | Hosted | Chứa package nội bộ | CI publish; developer thường chỉ đọc |
| `npm-all` | Group | Một endpoint download hợp nhất | Developer/CI dependency-read |

Ví dụ `.npmrc` cho **install**, với URL minh họa:

```ini
registry=https://nexus.example.internal/repository/npm-all/
always-auth=true
```

Khi **publish**, đích phải là hosted phù hợp, ví dụ lệnh:

```bash
npm publish --registry=https://nexus.example.internal/repository/npm-private/
```

Để chạy, job cần credential hợp lệ trong môi trường CI; ví dụ trên **không chứa token**. Với scoped package, kiểm tra `@scope:registry` và `publishConfig.registry` của project để tránh vô tình publish package nội bộ ra registry công khai.

**Điểm kiểm tra tiếp theo:** thử `npm view <package> version` và `npm install` qua group, thử publish vào hosted thử nghiệm; tách lỗi `401/403` (quyền) khỏi lỗi cache/upstream. Sự tồn tại của cả ba dấu ✓ không quyết định group members, scope hoặc token.

## 9. Ví dụ Docker/OCI: ma trận ✓✓✓ nhưng endpoint khác Maven/npm

Yêu cầu: CI build và push Docker image riêng, các cluster kéo image qua Nexus, một số image nền lấy từ registry upstream.

**Đọc ma trận:** Docker có **Proxy ✓, Hosted ✓, Group ✓**; OCI cũng xuất hiện trong bảng format của Sonatype, nhưng cần kiểm tra endpoint/giao thức theo công cụ thực tế.

Thiết kế Docker điển hình:

- Docker **Hosted** để CI `docker push` image của tổ chức.
- Docker **Proxy** để cache image từ registry được phép (cấu hình remote và các ràng buộc đăng nhập/tải image).
- Docker **Group** làm endpoint `pull` tổng hợp, nếu được hỗ trợ và cấu hình đúng.

Docker client nói chuyện với **Docker Registry HTTP API V2**; việc Nexus có URL nội bộ `/repository/docker-hosted/` không có nghĩa có thể dùng chuỗi URL đó làm nguyên văn đối số `docker login` hoặc `docker push`. Tùy thiết kế, cần **host/port connector hoặc reverse proxy riêng**, cấu hình TLS/realm và hostname nhất quán. Ví dụ:

```bash
# Hostname và đường image chỉ là ví dụ trong staging.
docker login registry-push.example.internal
docker push registry-push.example.internal/team/app:1.2.3
docker manifest inspect registry-pull.example.internal/team/app:1.2.3
```

Các lệnh cần một image/tag mẫu đã tồn tại và credential được cấp phù hợp. `docker push` là thao tác ghi, chỉ dùng ở môi trường staging đã được cho phép. Nên xác minh digest/manifest, không dựa đơn thuần vào tag khi cần tái lập deploy.

**Câu hỏi phản biện:** Docker có Group ✓ thì có thể luôn push qua group không? **Không**. Group thường phục vụ pull hợp nhất; CI publish trực tiếp vào Hosted. Dấu ✓ ở cột Group chỉ nói Group type được cung cấp, không trao chức năng ghi cho mọi group endpoint.

## 10. Ví dụ ngoại lệ: APT không hỗ trợ Group

Yêu cầu: mirror package Ubuntu/Debian từ upstream và xuất bản package nội bộ cho đội vận hành Linux.

**Đọc ma trận:** APT có **Proxy ✓**, **Hosted ✓**, **Group ✗**.

**Thiết kế:**

- Tạo APT Proxy cho upstream tương thích và APT Hosted để lưu gói do tổ chức phân phối (nếu release/server hiện hỗ trợ).
- Cấu hình **nhiều nguồn APT** ở máy client theo repository tương ứng, thay vì cố tạo `apt-all` Group.
- Xác minh phân phối (`distribution`), component, kiến trúc, signing key và metadata vì chúng ảnh hưởng tới `apt update`/`apt install`.

Ví dụ cấu trúc tệp nguồn APT **minh họa**, phải thay suite/component/key bằng dữ liệu thật do đội vận hành duyệt:

```text
deb [signed-by=/usr/share/keyrings/company-archive.gpg] https://nexus.example.internal/repository/apt-internal/ stable main
deb [signed-by=/usr/share/keyrings/approved-upstream.gpg] https://nexus.example.internal/repository/apt-upstream/ stable main
```

Không dùng cấu hình trên nguyên xi cho Ubuntu/Debian thực tế nếu repository không có suite `stable` hoặc không có khóa ký đúng; sử dụng hướng dẫn APT repository và signing key của môi trường tương ứng.

**Bài học:** dấu ✗ ở Group có ảnh hưởng trực tiếp đến **thiết kế client**. Đừng cố áp dụng sơ đồ Group của Maven cho tất cả format.

## 11. Ví dụ ngoại lệ: Git LFS, CocoaPods, p2 và Hugging Face

| Tình huống | Cách đọc đúng ma trận | Hướng xử lý |
|---|---|---|
| Muốn lưu Git LFS binary trong Nexus | Git LFS **Hosted ✓**, Proxy ✗, Group ✗ | Thiết kế endpoint Hosted, kiểm tra quyền upload/download và công cụ Git LFS |
| Muốn cache thư viện CocoaPods | CocoaPods **Proxy ✓**, Hosted ✗, Group ✗ | Dùng proxy theo hướng dẫn format; không giả định kho CocoaPods Hosted |
| Eclipse IDE cần cài plugin từ p2 site | p2 **Proxy ✓**, Hosted ✗, Group ✗ | Chọn p2 Proxy; không tự suy luận khả năng publish qua p2 Hosted |
| Muốn cache mô hình từ Hugging Face | Hugging Face **Proxy ✓**, Hosted ✗, Group ✗ | Kiểm tra remote, credential, file lớn, retention, băng thông và quota |

Nếu nhu cầu là publish nội bộ nhưng format có Hosted ✗, phải điều chỉnh **phương pháp phân phối** hoặc chọn giải pháp có hỗ trợ thực, có thể dùng Raw để **lưu file chung**. Lưu một file trong Raw không làm Raw cung cấp API và metadata của Git LFS/CocoaPods/p2/Hugging Face; chỉ đổi kho chứa file khi client có thể tải theo URL thích hợp.

## 12. Các mốc phiên bản làm thay đổi ý nghĩa dấu ✓

Một bảng được cập nhật hôm nay thường mô tả **khả năng của dòng sản phẩm hiện hành**. Những release cũ có thể không có đầy đủ tổ hợp:

| Trường hợp | Mốc công bố | Cách đọc trên server cũ |
|---|---|---|
| **Terraform Group** | Bổ sung từ **Nexus Repository 3.90.0** | Server 3.89.x không thể suy ra có Group từ bảng hiện tại |
| **Conda Group** | Bổ sung từ **3.92.0** | Máy 3.91.x cần thiết kế khác hoặc nâng cấp có kiểm thử |
| **Go Hosted** (self-hosted) | Bổ sung từ **3.93.0** | Dù Go Proxy/Group có sẵn, Go Hosted không tự nhiên có trên 3.92.x |

Các mốc được mô tả tại tài liệu tạo repository tương ứng của Sonatype:

- [Create a Terraform Repository](https://help.sonatype.com/en/create-a-terraform-repository.html).
- [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html).
- [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html).

**Cách ghi khi gặp phiên bản không rõ:** thay vì tự động chấm ✗, dùng trạng thái `UNVERIFIED` trong hồ sơ khảo sát; kiểm tra release notes, UI Create Repository và quyền quản trị. Chỉ kết luận `UNSUPPORTED` khi có bằng chứng từ bản sản phẩm tương ứng.

### Khả năng có mặt và khả năng dùng được là hai trạng thái

Một trường hợp như `maven2-group` có thể là:

- **Supported** theo tài liệu, nhưng **chưa được tạo** trên instance.
- **Configured** và online, nhưng group chưa có member đúng.
- **Configured** đúng nhưng tài khoản CI thiếu `read`.
- **Configured** đúng và có quyền, nhưng upstream Proxy đang lỗi mạng/TLS.
- **Tested** end-to-end bằng Maven từ runner thật và hoạt động.

Do đó nên ghi ít nhất hai cột trong biên bản: **hỗ trợ loại kho** và **kết quả kiểm thử vận hành**.

## 13. Khi nhóm phát triển yêu cầu “một URL duy nhất”

Yêu cầu này thường khiến nhóm vận hành chọn Group, nhưng việc chọn phụ thuộc ba điều kiện:

1. **Format có Group ✓** trong phiên bản hiện tại.
2. Có thể thêm các member cần dùng **cùng format** và đúng thứ tự. Không thêm Maven repository vào một npm group; các package manager cần endpoint đúng định dạng.
3. Chính sách đọc/ghi, xác thực, hiệu năng và cache phù hợp. Group được ưu tiên cho việc đọc tổng hợp, còn luồng publish thường đi riêng vào Hosted.

### Thứ tự thành viên Group

Giả sử có hai kho cùng chứa tọa độ Maven `com.example:lib:1.0.0` nhưng nội dung khác nhau. Khi Group duyệt member theo thứ tự, ứng dụng có thể nhận bản từ repository đứng trước. Vì thế:

- Ưu tiên hosted/proxy theo chính sách đã được duyệt.
- Tránh tạo bản sao có cùng package identity/version nhưng checksum khác nhau.
- Tổ chức scope/namespace và quyền publish để giảm nguy cơ **dependency confusion**.
- Kiểm chứng cache/metadata và hành vi giải quyết dependency trong chính client.

### Quyền Group và quyền truy cập trực tiếp

Sonatype mô tả rằng privilege được cấp trên Group có thể cho phép truy cập nội dung các member **khi request đi qua Group**, bao gồm member lồng nhau. Điều đó **không tự động** trao quyền truy cập trực tiếp vào URL riêng của mỗi member. Khi kiểm thử RBAC:

- Thử **URL Group** bằng tài khoản dependency-read.
- Thử **URL Hosted** hoặc Proxy riêng với cùng tài khoản; kết quả có thể khác theo privilege.
- Thử **publish** vào Hosted bằng service account có quyền `add/edit` phù hợp, không dùng thông tin đăng nhập của `admin`.

Đây là lý do cần gắn kết ma trận loại kho với thiết kế quyền truy cập, thay vì chỉ kiểm tra dấu ✓.

## 14. Những tính năng vận hành không nằm trong ô ✓/✗

Ma trận format/type trả lời **có thể tạo loại kho nào**. Những lựa chọn dưới đây vẫn cần kiểm tra **riêng** theo version, edition, cấu hình và tải thực tế:

| Chủ đề | Hosted | Proxy | Group | Cần xác minh |
|---|---|---|---|---|
| **Retention / cleanup** | Giữ release, xóa snapshot cũ theo policy | Dọn cache/hạn metadata theo cách hỗ trợ | Group thường chỉ tổng hợp; dữ liệu nằm ở member | Policy có áp dụng cho format/loại kho không, tác vụ xóa có giải phóng blob store ra sao |
| **Storage / blob store** | Lưu bản artifact do CI push | Lưu các artifact/metadata được cache | Không tự coi Group là bản sao vật lý của tất cả member | Blob store, disk, backup, latency, quota |
| **RBAC** | Publish theo quyền repository cụ thể | Download theo quyền được duyệt | Read qua Group; cân nhắc quyền member trực tiếp | `browse/read/add/edit/delete`, anonymous, content selector nếu dùng |
| **Mạng/TLS** | CI phải kết nối và xác thực an toàn | Nexus phải truy cập upstream | Client cần endpoint Group hợp lệ | DNS, reverse proxy, Docker V2 connector, truststore |
| **Sao lưu/khôi phục** | Bảo vệ artifact và metadata | Đánh giá dữ liệu cache có tái tạo được không | Bảo vệ cấu hình member và group order | Cơ sở dữ liệu, blob store và cấu hình nằm trong cùng bản snapshot nhất quán |
| **CI/CD** | Endpoint publish, credentials từ secret store | Cache dependency cho build | Endpoint tiêu thụ duy nhất nếu hỗ trợ | Smoke test `mvn`, `npm`, `docker`, `pip` |

**Ví dụ lỗi suy luận:** “Docker Group ✓” không có nghĩa có thể đặt retention policy lên Group để tự xóa image của Hosted member. Cần kiểm tra quy tắc cleanup và blob store của kho **thực sự lưu component**, cộng với dữ liệu có được giữ để đáp ứng mục tiêu khôi phục hay không.

## 15. Khi UI, tài liệu và API không khớp

| Triệu chứng | Cách hiểu sai thường gặp | Hướng kiểm tra đúng |
|---|---|---|
| Tài liệu có ✓, UI không hiện type | “Ma trận sai” | Xem build, license, plugin, quyền `nx-repository-admin`, UI/recipe của bản đang chạy |
| API không liệt kê `npm-group` | “Nexus không hỗ trợ npm Group” | API liệt kê **kho đã tạo**; kiểm tra **Create Repository** |
| Tạo APT Group thất bại | “Sai tên kho” | APT Group ✗ trong ma trận: đổi thiết kế client |
| Docker Group tạo xong nhưng pull lỗi | “Format Docker không hỗ trợ Group” | Kiểm tra hostname/port, TLS, Docker auth realm, member order, upstream |
| Maven không tìm thấy artifact nội bộ qua Group | “Maven format lỗi” | Xem group members, version policy, quyền, thứ tự, metadata/cache và URL mirror |
| Cài Bower trên H2/PostgreSQL không thấy recipe | “Nexus cài hỏng” | Kiểm tra ghi chú legacy và hỗ trợ database thực tế |
| Conda/Go/Terraform thiếu một type ở bản cũ | “Admin cấu hình thiếu” | Đối chiếu mốc version đưa format/type mới vào sản phẩm |
| CI có quyền đọc Group nhưng GET trực tiếp Hosted trả 403 | “Role bị mất” | Kiểm tra privilege trực tiếp của Hosted; quyền qua Group không đồng nghĩa quyền direct member |
| File có trong Raw nhưng `npm install` thất bại | “Raw proxy chưa cache” | Raw không cung cấp npm registry metadata/protocol |

Khi xử lý sự cố, lưu **version Nexus, format, type, tên repository, URL, HTTP status, client version, thời điểm, quyền tài khoản** và log có che bí mật. Đừng sửa quyền rộng lên `nx-admin` hoặc tắt TLS chỉ để “thử cho chạy”; cách đó khiến lỗi thực khó xác định.

## 16. Bài thực hành: tự đọc ma trận và lập thiết kế

**Tình huống:** Một nhóm DevOps cần triển khai Nexus Repository cho:

- Java backend tải dependency từ Maven Central và publish JAR nội bộ.
- Node.js frontend tải package công khai và publish npm package private.
- Kubernetes lấy Docker image của tổ chức và một số base image upstream.
- Máy Ubuntu tải package Debian/Ubuntu đã được cho phép và package nội bộ.
- Công cụ Git LFS cần nơi lưu binary dung lượng lớn.

**Nhiệm vụ A — điền ma trận:**

| Format | Proxy | Hosted | Group | Hướng thiết kế |
|---|:---:|:---:|:---:|---|
| Maven | ? | ? | ? | Publish nội bộ + cache Central + một URL read |
| npm | ? | ? | ? | Publish private + install tập trung |
| Docker | ? | ? | ? | Push nội bộ + pull hợp nhất |
| APT | ? | ? | ? | Mirror upstream + phát hành riêng |
| Git LFS | ? | ? | ? | Lưu binary của dự án |

**Nhiệm vụ B — đánh giá tương thích theo phiên bản:**

1. Giả sử server chạy Nexus Repository **3.89.x**. Terraform Group đã được công bố cho release này chưa?
2. Giả sử server chạy **3.91.x**. Conda Group có chắc xuất hiện không?
3. Giả sử server chạy **3.92.x**. Có thể coi Go Hosted là khả dụng mà không cần nâng cấp hay không?

**Nhiệm vụ C — kiểm tra instance thực:**

1. Ghi số Nexus version/build, edition/license và nơi đang chạy.
2. Tra [Formats](https://help.sonatype.com/en/formats.html) và release notes.
3. Mở UI **Create Repository** và chụp danh sách **format/type khả dụng** (không đưa dữ liệu nhạy cảm vào ảnh).
4. Gọi `GET /service/rest/v1/repositories` bằng tài khoản chỉ đọc; so sánh **kho đã tạo** với **khả năng có thể tạo**.
5. Chọn một luồng Maven, npm hoặc Docker; dùng client thật kiểm tra **read** qua Group (nếu có), sau đó thử **publish** có kiểm soát vào Hosted staging.
6. Ghi kết quả theo biểu mẫu mục 17, phân biệt `SUPPORTED`, `NOT_SUPPORTED`, `NOT_CONFIGURED`, `NOT_PERMITTED`, `NOT_TESTED`.

### Gợi ý đáp án

- **Maven, npm, Docker:** ma trận tham khảo đều ✓ / ✓ / ✓. Dùng Hosted cho publish, Proxy cho upstream, Group cho đọc tổng hợp.
- **APT:** ✓ / ✓ / ✗. Dùng Proxy + Hosted, cấu hình các source thích hợp trên client; không lập APT Group.
- **Git LFS:** ✗ / ✓ / ✗. Dùng Hosted theo khả năng hỗ trợ.
- **Terraform Group:** mốc 3.90.0 nên **3.89.x chưa hỗ trợ** theo tài liệu.
- **Conda Group:** mốc 3.92.0 nên **3.91.x chưa hỗ trợ** theo tài liệu.
- **Go Hosted (self-hosted):** mốc 3.93.0 nên **3.92.x chưa hỗ trợ** theo tài liệu.

**Tiêu chí đạt:** người học giải thích được **vì sao** chọn một type, chỉ ra type không thể dùng, nhận diện ảnh hưởng của version và phân biệt rõ “có thể tạo”, “đã tạo”, “có quyền truy cập” và “đã kiểm thử thành công”.

## 17. Mẫu biên bản đọc ma trận hỗ trợ

Biên bản nên lưu dưới dạng bảng để cập nhật sau mỗi lần nâng Nexus:

| Trường | Ví dụ minh họa |
|---|---|
| Môi trường | `staging` |
| Product/version | Nexus Repository 3.x — **điền số build thực tế** |
| Edition/license | **Điền trạng thái kiểm tra được** |
| Format cần dùng | `maven2` |
| Khả năng tài liệu: Proxy/Hosted/Group | ✓ / ✓ / ✓; link tài liệu và ngày tra |
| Khả năng trên Create Repository UI | ✓ / ✓ / ✓, ảnh hoặc biên bản đã che thông tin nhạy cảm |
| Các kho đã tạo | `maven-central` (Proxy), `maven-releases` (Hosted), `maven-public` (Group) |
| Quyền đọc/ghi | Developer/CI đọc Group; CI publish Hosted |
| Bài thử client | Maven resolve dependency qua Group; CI publish JAR thử vào Hosted |
| Chính sách liên quan | Release policy, snapshot cleanup, upstream cache, blob store, backup |
| Trạng thái cuối | `SUPPORTED_AND_TESTED` / `SUPPORTED_NOT_CONFIGURED` / `NOT_SUPPORTED` / `BLOCKED` |
| Người kiểm tra và ngày | Điền người phụ trách, thời gian và ticket triển khai |

### Checklist nhanh

- [ ] Biết chính xác **format** cần dùng, không nhầm với repository name.
- [ ] Đọc đúng ba cột **Proxy / Hosted / Group** và hiểu dấu ✓/✗.
- [ ] Đã xem chú thích của format, nhất là các giới hạn và mốc version.
- [ ] Đã đối chiếu version/edition/license với UI **Create Repository** trên instance.
- [ ] Đã phân biệt danh sách repo hiện có với tập hợp format/type có thể tạo.
- [ ] Đã chọn **Hosted** cho mục tiêu publish, **Proxy** cho upstream, **Group** cho đọc hợp nhất nếu được hỗ trợ.
- [ ] Đã kiểm tra thứ tự Group members và không dùng Group như đích upload mặc định.
- [ ] Đã lập quyền read/publish theo repository và không dùng tài khoản `admin` trong CI.
- [ ] Đã kiểm tra endpoint bằng đúng package manager và phân tích lỗi độc lập với ma trận.
- [ ] Đã ghi bằng chứng để đối chiếu khi nâng cấp, thay plugin hoặc đổi chính sách retention/backup.

## 18. Tài liệu tham khảo chính thức

1. [Formats — Sonatype Nexus Repository](https://help.sonatype.com/en/formats.html): ma trận định dạng/loại kho, các chú thích kỹ thuật, tình trạng các format.
2. [Repository Types](https://help.sonatype.com/en/repository-types.html): cơ chế Hosted/Proxy/Group, cache và thứ tự member.
3. [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html): danh sách format và type trong Create Repository UI, điều kiện tạo kho.
4. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): ý nghĩa format/type/name/URL và các trường cấu hình.
5. [Repositories API](https://help.sonatype.com/en/repositories-api.html): endpoint quản lý và xem repository, ý nghĩa các trường `format` và `type`.
6. [Create a Terraform Repository](https://help.sonatype.com/en/create-a-terraform-repository.html), [Create a Conda Repository](https://help.sonatype.com/en/create-a-conda-repository.html), [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html): ví dụ khả năng thay đổi theo version.
7. [Nexus Repository Release Notes](https://help.sonatype.com/en/release-notes.html): đối chiếu khả năng format/type trên phiên bản dùng thực.

**Ghi nhớ:** Ma trận **format × repository type** trả lời *“Nexus có cung cấp Proxy, Hosted hoặc Group cho định dạng này không?”*. Một dấu ✓ cần được kiểm tra thêm về **version**, **edition**, **cấu hình instance**, **quyền** và **client thực tế**. Đọc đúng ma trận giúp tổ chức xuất bản artifact qua Hosted, cache qua Proxy, tải hợp nhất qua Group khi phù hợp, và tránh thiết kế một loại kho mà format không hỗ trợ.
