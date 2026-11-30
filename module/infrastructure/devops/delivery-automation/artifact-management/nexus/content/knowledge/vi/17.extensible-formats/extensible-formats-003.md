# Quản lý gói hệ điều hành APT và Yum theo loại kho được hỗ trợ

## 1. Mục tiêu và phạm vi

**Sonatype Nexus Repository** quản lý package hệ điều hành thuộc hai họ Linux phổ biến:

- **APT** cho Debian, Ubuntu, Linux Mint và các bản phân phối dùng Debian package format.
- **Yum/DNF** cho các bản phân phối RPM như RHEL, CentOS, Rocky Linux, AlmaLinux và Fedora trong phạm vi giao thức tương thích.

Bài học thuộc chương **Định dạng mở rộng**, tập trung quản lý gói hệ điều hành APT và Yum theo loại repository được hỗ trợ. Nội dung gồm kiến trúc, tạo repository, ký metadata, upload package, cấu hình client, cache, phân quyền, CI/CD và xử lý sự cố.

Sau bài học, bạn có thể:

1. Phân biệt APT Hosted/Proxy và Yum Hosted/Proxy/Group theo feature matrix.
2. Hiểu vì sao **APT không hỗ trợ Group repository** trong ma trận hiện hành và chọn phương án thay thế.
3. Tạo APT Proxy cho Ubuntu/Debian mirror, cấu hình distribution, flat layout, enforce distribution và signing.
4. Tạo APT Hosted, upload DEB, tạo metadata đã ký và phân phối public key cho client.
5. Tạo Yum Proxy/Hosted/Group, thiết kế Remote Storage URL, Repodata Depth, RPM path và metadata merge.
6. Dùng APT và Yum/DNF client để kiểm tra install/update, GPG verification và quyền read.
7. Phân biệt chữ ký metadata với chữ ký package, tránh nhầm gpgcheck và repo_gpgcheck.
8. Xây workflow CI/CD, retention/backup, xử lý lỗi và kế hoạch nâng cấp.

> **Mốc đối chiếu:** 30/11/2026. Feature matrix chính thức hiện liệt kê **APT: Proxy và Hosted, không có Group**; **Yum: Proxy, Hosted và Group**. Hỗ trợ còn phụ thuộc edition/deployment, phiên bản Nexus, giao thức upstream và yêu cầu client.

## 2. Ma trận loại repository được hỗ trợ

| Format | Hosted | Proxy | Group | Cách dùng |
|---|:---:|:---:|:---:|---|
| **APT** | ✓ | ✓ | **Không hỗ trợ** | Hosted cho DEB nội bộ; Proxy cache Debian/Ubuntu upstream |
| **Yum** | ✓ | ✓ | ✓ | Hosted RPM nội bộ; Proxy upstream; Group làm baseURL chung |

Nguồn xác nhận: [Sonatype Formats](https://help.sonatype.com/en/formats.html) — APT có Hosted/Proxy và không có Group; [Yum Repositories](https://help.sonatype.com/en/yum-repositories.html) mô tả cả ba type.

### 2.1. Ý nghĩa đối với thiết kế APT

Không thể tạo APT Group chỉ bằng cách gom hai APT repository. Nếu cần client nhìn thấy cả package nội bộ và upstream:

- Khai báo **nhiều dòng deb** trong APT sources, mỗi dòng trỏ tới APT Hosted hoặc Proxy tương ứng.
- Dùng một upstream mirror/repository server bên ngoài Nexus để tổng hợp nội dung theo cách được hỗ trợ, rồi cấu hình Nexus Proxy tới endpoint đó.
- Dùng công cụ mirror/package promotion có kiểm soát để đưa package cần thiết vào một APT Hosted repository.

Không gọi một APT Proxy chứa cache của nhiều upstream là APT Group. Proxy chỉ truy cập một remote storage location theo cấu hình. Nếu doanh nghiệp bắt buộc một URL chung, phải chọn giải pháp tổng hợp được hỗ trợ và kiểm thử signature/distribution/client semantics.

### 2.2. Ý nghĩa đối với thiết kế Yum

Yum có thể dùng:

~~~text
yum-all
  ├── yum-proxy
  ├── yum-internal-hosted
  └── yum-thirdparty-hosted
~~~

Một baseURL Group giúp client truy cập nhiều member bằng một URL. Tuy vậy, **Yum Group chỉ merge metadata của những member có cùng endpoint layout**. Hosted path phải tương thích cấu trúc upstream như releasever/basearch/os; nếu layout khác, package có thể truy cập ở member riêng nhưng không xuất hiện đúng trong metadata hợp nhất của Group.

## 3. Kiến thức nền: repository metadata và trust chain

### 3.1. APT: Distribution, component và architecture

APT repository chuẩn thường có cấu trúc:

~~~text
ubuntu/
  dists/
    jammy/
      InRelease
      Release
      Release.gpg
      main/
        binary-amd64/
          Packages
          Packages.gz
        binary-arm64/
          Packages.gz
      universe/
        binary-amd64/
          Packages.gz
  pool/
    main/
      a/
        acme-agent/
          acme-agent_1.2.0_amd64.deb
~~~

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Distribution / suite** | Release codename như jammy, focal, bookworm |
| **Component** | Nhóm package như main, universe, restricted, multiverse, contrib, non-free |
| **Architecture** | amd64, arm64, armhf |
| **Packages / Packages.gz** | Index metadata liệt kê package và checksum/path |
| **Release / InRelease** | Metadata cấp distribution; InRelease có chữ ký inline |
| **Release.gpg** | Detached signature cho Release |
| **pool** | Nơi chứa file .deb |

APT client đọc metadata trước, xác minh chữ ký Release, rồi xác minh hash package theo metadata. Do đó, **ký metadata repository** và **ký từng file .deb** là hai việc khác nhau. Khi cấu hình Nexus, xác định public key nào dùng để xác thực metadata mà client tải.

### 3.2. Yum/DNF: RPM và repodata

Yum repository thường có cấu trúc:

~~~text
repo/
  9/
    x86_64/
      os/
        repodata/
          repomd.xml
          primary.xml.gz
          filelists.xml.gz
          other.xml.gz
        Packages/
          a/
            acme-agent-1.2.0-1.el9.x86_64.rpm
~~~

| Thuật ngữ | Ý nghĩa |
|---|---|
| **RPM** | Package binary của hệ RPM |
| **repodata** | Thư mục metadata mà client dùng để tìm RPM và dependency |
| **repomd.xml** | Index metadata trỏ tới các file metadata và checksum |
| **primary metadata** | Tên package, version, arch, dependency và location |
| **filelists / other metadata** | File trong package và dữ liệu bổ sung |
| **$releasever** | Version hệ điều hành/release của client |
| **$basearch** | Kiến trúc cơ sở của client |
| **comps.xml** | Metadata package group |

Yum Group cần layout của các member tương thích để hợp nhất metadata. Cấu trúc thư mục là một phần của giao kèo repository; chỉ copy RPM vào thư mục bất kỳ rồi trông đợi client tự phát hiện không phải cách quản lý chuẩn.

### 3.3. Phân biệt ba lớp chữ ký

| Lớp | APT | Yum/RPM |
|---|---|---|
| Chữ ký metadata repository | InRelease hoặc Release.gpg | repomd.xml có thể được ký và kiểm tra theo cấu hình |
| Chữ ký package | Có thể có chữ ký riêng ở cấp package | RPM có chữ ký GPG riêng, được client kiểm tra qua gpgcheck |
| Transport | HTTPS/TLS | HTTPS/TLS |

HTTPS không thay thế chữ ký package hoặc metadata. Ngược lại, chữ ký hợp lệ không bảo đảm package an toàn; vẫn cần scan, provenance, patch policy và review nguồn phát hành.

## 4. Tạo APT Proxy repository

APT Proxy giúp client truy cập Debian/Ubuntu repository ở upstream qua Nexus. Nexus cache package, đồng thời có thể phục vụ metadata upstream hoặc tạo metadata được ký lại tùy signing configuration.

### 4.1. Chuẩn bị upstream

Trước khi tạo:

1. Chọn upstream đúng hệ điều hành, release và mục tiêu hỗ trợ. Ví dụ Ubuntu archive: `https://archive.ubuntu.com/ubuntu/`.
2. Xác nhận upstream có cấu trúc Debian chuẩn hay **flat repository**.
3. Chọn distribution như **jammy**, **noble**, **bookworm**, hoặc để trống nếu cần multi-distribution.
4. Xác minh network egress, DNS, TLS/CA và authentication tới upstream.
5. Chọn blob store, TTL và policy cache phù hợp.

Không dùng một mirror Ubuntu cho Debian package hoặc ngược lại khi metadata không tương thích. Mỗi distribution có codename/component/architecture riêng.

### 4.2. Tạo qua Nexus One UI

1. Mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Chọn format **APT**.
4. Chọn type **Proxy**.
5. Đặt tên, ví dụ `apt-ubuntu-proxy`.
6. Nhập **Remote storage URL**, ví dụ `https://archive.ubuntu.com/ubuntu/`.
7. Chọn **Distribution**, ví dụ `jammy`, nếu chỉ proxy một distribution.
8. Bật **Flat** nếu upstream dùng flat layout, không có cây `dists/`.
9. Cấu hình **Enforce Distribution** có chủ đích.
10. Chọn **Blob Store** và hoàn tất repository.

Trong Classic UI, chọn recipe **apt (proxy)**. Các trường UI có thể khác theo release.

### 4.3. Distribution và Enforce Distribution

| Cấu hình | Hành vi |
|---|---|
| Distribution = jammy, Enforce Distribution tắt | Repository có distribution mặc định; client có thể truy cập distribution khác tùy cấu hình |
| Distribution để trống, Enforce Distribution tắt | Multi-distribution mode; Nexus theo dõi distribution khi client truy cập |
| Distribution = jammy, Enforce Distribution bật | Chỉ cho phép distribution cấu hình; distribution khác trả HTTP 404 |
| Distribution để trống, Enforce Distribution bật | **Misconfiguration**; tài liệu Sonatype ghi request vẫn được cho phép (fail-open) |

Nếu dùng Enforce Distribution, kiểm tra đồng thời cả hai trường. Không xem bật Enforce khi Distribution trống là deny-all.

### 4.4. Flat repository

APT Proxy có tùy chọn **Flat** khi remote repository không dùng `dists/<distribution>` hierarchy. Trong cấu trúc flat, index metadata nằm trực tiếp ở archive root hoặc thư mục con; dòng client có dạng:

~~~text
deb https://nexus.example.internal/repository/apt-flat-proxy ./
~~~

Đường dẫn sau URL phải khớp vị trí metadata thực tế. Flat repository hỗ trợ Packages và Sources indices; không giả định có đủ Translations và Contents indices như Debian archive tiêu chuẩn.

### 4.5. APT Proxy: passthrough hay re-signing

Nexus hỗ trợ hai hướng chính:

| Chế độ | Signing Configuration | Distribution | Hành vi |
|---|---|---|---|
| **Passthrough** | Không cấu hình | Theo remote | Nexus phục vụ metadata upstream, không tạo metadata mới; package được cache |
| **Re-signing, single distribution** | Cấu hình key/passphrase | Một codename | Nexus tạo và ký metadata cho distribution đó; metadata có thể kết hợp upstream + cached packages |
| **Re-signing, multi-distribution** | Cấu hình key/passphrase | Để trống | Theo dõi distribution được truy cập và tạo metadata riêng theo distribution |

Ở passthrough, client xác minh metadata bằng key upstream; Nexus không thay chữ ký. Ở re-signing, client phải tin public key của Nexus vì metadata được Nexus tạo/ký lại. Không dùng key sai hoặc bỏ kiểm tra chữ ký để làm cho apt update chạy được.

**Runtime nuance:** request đầu sau khi bật signing có thể vẫn được phục vụ từ upstream; trong lúc metadata rebuild, client có thể nhận HTTP 503. Metadata được rebuild tự động khi package hoặc signing configuration thay đổi. Với Proxy đã tồn tại, tài liệu Sonatype hướng dẫn chạy `apt update` để kích hoạt tạo metadata sau khi bật signing.

## 5. Tạo APT Hosted repository

APT Hosted lưu file DEB nội bộ hoặc package third-party được phép phân phối. Nexus tạo **metadata repository** và ký metadata bằng GPG/PGP key đã cấu hình. **Nexus không ký từng file .deb**; nếu quy định yêu cầu package-level signature, phải ký từ pipeline build/package riêng.

### 5.1. Tạo GPG signing key

Tạo khóa phát hành trong môi trường quản lý khóa được bảo vệ:

~~~bash
gpg --full-generate-key
gpg --list-secret-keys --keyid-format LONG
gpg --armor --export <KEY_ID> > apt-repo-public.asc
gpg --armor --export-secret-keys <KEY_ID> > apt-repo-private.asc
~~~

Các lệnh là ví dụ; chọn loại key, kích thước, expiration, owner và backup theo chính sách mật mã. File private key cần được bảo vệ, không commit vào Git, không upload vào artifact repository hoặc đưa vào ticket.

### 5.2. Tạo Hosted qua UI

1. Mở **Settings → Repositories → Create Repository**.
2. Chọn format **APT**, type **Hosted**.
3. Đặt tên, ví dụ `apt-internal`.
4. Đặt **Distribution** đúng codename dự kiến phục vụ.
5. Điền **Signing Key** bằng private GPG/PGP key theo định dạng UI yêu cầu.
6. Nhập **Passphrase** của private key.
7. Chọn blob store rồi tạo repository.

Public key tương ứng phải được phân phối cho client. Private key và passphrase là release signing secrets, không dùng key admin cá nhân.

### 5.3. Upload DEB vào Hosted

Có thể upload package bằng UI hoặc HTTP POST. Ví dụ qua curl:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_APT_PUBLISH_USER" \
  -H "Content-Type: multipart/form-data" \
  --data-binary "@./acme-agent_1.2.0_amd64.deb" \
  "https://nexus.example.internal/repository/apt-internal/"
~~~

Trên terminal tương tác, curl có thể hỏi password với dạng `--user USER`; trên CI hãy lấy secret từ secret manager và bảo đảm không echo. Không nhúng `admin:password` vào script hoặc command history. Endpoint upload là Hosted repository URL, không phải một đường `/dists/...` tự tạo.

Sau upload:

1. Mở Browse/Components để xác nhận package đã ingest.
2. Chờ metadata generation hoặc kích hoạt task phù hợp nếu cần.
3. Lấy public key của repository.
4. Cấu hình client bằng `signed-by` và chạy `apt update`.
5. Cài đúng package version, xác minh dependency và checksum/package metadata.

### 5.4. Cập nhật GPG key và rebuild metadata

GPG key có thể hết hạn hoặc cần rotate. Khi thay key:

1. Tạo/import key mới theo quy trình key management.
2. Cập nhật Signing Key/Passphrase trên Hosted.
3. Chạy task **Apt - Rebuild Apt metadata** để metadata được ký bằng key mới.
4. Phân phối public key mới qua kênh tin cậy.
5. Cập nhật client keyring/signed-by theo kế hoạch chuyển đổi.
6. Xác minh apt update trước khi thu hồi key cũ.

Thay key trong repository không đảm bảo client đã tin key mới; rollout gồm cả Nexus và Linux clients.

## 6. Cấu hình Debian/Ubuntu client cho APT

### 6.1. Dùng keyring và signed-by

Tài liệu Nexus có ví dụ lịch sử sử dụng `apt-key`, nhưng apt-key đã deprecated trên Debian/Ubuntu hiện đại. Với client mới, ưu tiên keyring riêng và signed-by.

Lấy public key qua kênh quản trị tin cậy hoặc endpoint key của Nexus, rồi kiểm tra fingerprint trước khi cài:

~~~bash
install -d -m 0755 /etc/apt/keyrings
curl --fail --show-error \
  https://nexus.example.internal/repository/apt-internal/gpg.key \
  -o /tmp/apt-nexus.asc
gpg --show-keys --with-fingerprint /tmp/apt-nexus.asc
~~~

Sau khi xác minh fingerprint độc lập, lưu vào keyring:

~~~bash
gpg --dearmor \
  --output /etc/apt/keyrings/nexus-apt.gpg \
  /tmp/apt-nexus.asc
chmod 0644 /etc/apt/keyrings/nexus-apt.gpg
~~~

Tạo file `/etc/apt/sources.list.d/nexus-internal.sources` theo deb822:

~~~text
Types: deb
URIs: https://nexus.example.internal/repository/apt-internal/
Suites: jammy
Components: main
Signed-By: /etc/apt/keyrings/nexus-apt.gpg
~~~

Hoặc dùng one-line format trong `/etc/apt/sources.list.d/nexus.list`:

~~~text
deb [signed-by=/etc/apt/keyrings/nexus-apt.gpg] https://nexus.example.internal/repository/apt-internal/ jammy main
~~~

Với Proxy passthrough, dùng key upstream tương ứng; với Proxy re-signing, dùng public key của Nexus. Không nhầm hai key.

### 6.2. Nhiều source khi APT không có Group

Có thể khai báo Hosted và Proxy riêng:

~~~text
deb [signed-by=/etc/apt/keyrings/nexus-apt.gpg] https://nexus.example.internal/repository/apt-internal/ jammy main
deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://nexus.example.internal/repository/apt-ubuntu-proxy jammy main
~~~

Mỗi dòng xác định nguồn và trust key tương ứng. Distribution, component và key phải khớp repository config. APT sẽ kết hợp các nguồn theo chính sách pin/priority của client; nếu cùng package/version có ở nhiều nguồn, đặt pinning và trust policy rõ ràng.

### 6.3. Refresh và kiểm thử

~~~bash
apt-get update
apt-cache policy acme-agent
apt-get install acme-agent=1.2.0
~~~

Nếu đã tải metadata trước khi đổi key hoặc repository, cân nhắc làm sạch file lists client theo hướng dẫn APT rồi chạy update. Không xóa toàn bộ /var/lib/apt tùy tiện.

Kiểm tra apt update hoàn tất và không báo chữ ký Release sai; apt-cache policy cho thấy đúng repository/distribution/priority; package version và architecture phù hợp; file DEB tải được và hash khớp metadata; client không đi vòng ra internet nếu policy yêu cầu tập trung nguồn.

### 6.4. APT snapshots

Nexus có chức năng snapshot metadata cho **APT Hosted và Proxy**. Snapshot là bản sao metadata tĩnh, **không chứa binary packages**. Nếu package thay đổi hoặc bị xóa ở nguồn, snapshot có thể tham chiếu tới package không còn sẵn; bảo đảm binary đã được cache/preserve trước khi dùng snapshot như release pin.

Quản lý snapshot ID, distribution, architecture và component như release manifest. Snapshot metadata không thay thế backup blob store.

## 7. Tạo Yum Proxy repository

Yum Proxy cache RPM và repodata từ một upstream RPM repository. Nexus không tự tạo Yum Proxy mặc định vì operator phải chọn đúng mirror, release path và kiến trúc phù hợp.

### 7.1. Chọn Remote Storage URL

Ví dụ mirror CentOS:

~~~text
https://mirror.example.net/centos/
~~~

URL thực tế phải trỏ tới đúng repository root. Với RHEL, nhiều nguồn yêu cầu entitlement hoặc client certificate; xem hướng dẫn [Proxying RHEL Yum Repositories](https://help.sonatype.com/en/proxying-rhel-yum-repositories.html). Không mặc định mọi URL public cho CentOS/Rocky áp dụng được cho Red Hat subscription repositories.

Trước khi tạo Proxy, xác minh URL có repodata hợp lệ, đường dẫn chứa release/architecture phù hợp, Nexus truy cập được upstream bằng TLS/remote credentials, và chính sách GPG phù hợp.

### 7.2. Tạo qua UI

1. Mở **Settings → Repositories → Create Repository**.
2. Chọn format **Yum**, type **Proxy**.
3. Đặt tên, ví dụ yum-centos-proxy.
4. Nhập Remote Storage URL.
5. Chọn blob store.
6. Cấu hình remote auth/CA nếu upstream yêu cầu.
7. Cấu hình Signing Key/Passphrase nếu cần Nexus ký metadata của Proxy.
8. Tạo repository, kiểm tra Online và thử tải metadata.

### 7.3. Proxy RHEL

RHEL repositories có thể yêu cầu TLS client authentication, entitlement certificate và key/truststore phía Nexus. Theo tài liệu Sonatype, cần:

- Cung cấp certificate/key đúng cho endpoint upstream.
- Cấu hình truststore/keystore cho Nexus JVM theo hướng dẫn tương ứng.
- Kiểm tra certificate chain, expiry và hostname.
- Restart Nexus nếu thay đổi Java system properties hoặc keystore file theo yêu cầu tài liệu.

Không ghi private key, entitlement certificate hoặc keystore password vào ticket/log. Quyền truy cập nội dung RHEL cần tổ chức tuân thủ riêng.

## 8. Tạo Yum Hosted repository

Yum Hosted lưu RPM nội bộ hoặc third-party package đã duyệt. Khi tạo, cần chọn **Repodata Depth**, blob store và layout policy.

### 8.1. Repodata Depth

Repodata Depth xác định độ sâu thư mục mà Nexus tạo thư mục repodata và độ sâu tối thiểu của đường dẫn RPM được phép upload. RPM có path nông hơn depth cấu hình sẽ bị từ chối.

| RPM path trong Hosted | Số thư mục trước file | Repodata Depth minh họa |
|---|---:|---:|
| poker.rpm | 0 | 0 hoặc mức root theo UI hỗ trợ |
| games/poker.rpm | 1 | 1 |
| games/lol/ashe.rpm | 2 | 2 |
| 9/os/x86_64/example.rpm | 3 | 3 |

Nếu Hosted chứa cả games/poker.rpm và games/lol/ashe.rpm, chọn Depth 1 để cả hai path đáp ứng cấu trúc. Depth 2 sẽ reject file ở games/poker.rpm.

**Không nên sửa Repodata Depth sau khi repository đã có dữ liệu.** Nếu thay thành giá trị sâu hơn đường dẫn hiện tại, metadata có thể sai; cần chỉnh về giá trị phù hợp và chạy task **Repair - Rebuild Yum repository metadata (repodata)**. Hãy thiết kế path/depth trước khi upload production.

### 8.2. Layout Policy

| Policy | Cho phép |
|---|---|
| **Strict** (mặc định) | Chỉ Yum-specific assets như RPM và comps.xml |
| **Permissive** | Có thể upload file loại khác |

Layout Policy Permissive là điều kiện tài liệu nêu khi dùng Maven deploy plugin với Yum Hosted; nếu chỉ upload RPM qua HTTP PUT, giữ Strict thường phù hợp hơn.

### 8.3. Tạo qua Nexus UI

1. Mở **Settings → Repositories → Create Repository**.
2. Chọn format **Yum**, type **Hosted**.
3. Đặt tên, ví dụ yum-internal.
4. Chọn **Repodata Depth** phù hợp với cấu trúc path đã thiết kế.
5. Giữ Layout Policy Strict nếu chỉ lưu RPM/comps metadata.
6. Chọn blob store và tạo repository.

Yum Hosted không có trường Signing Key/Passphrase theo bảng cấu hình format hiện hành; trường signing key/passphrase của Yum áp dụng cho **Proxy và Group**. RPM package signature phải được tạo ở package build pipeline trước upload.

### 8.4. Upload RPM qua HTTP PUT

Yum client không có lệnh upload RPM chuẩn tới Nexus. Dùng công cụ HTTP như curl để PUT file vào Hosted:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RPM_PUBLISH_USER" \
  --upload-file ./acme-agent-1.2.0-1.el9.x86_64.rpm \
  "https://nexus.example.internal/repository/yum-internal/9/x86_64/os/Packages/a/acme-agent-1.2.0-1.el9.x86_64.rpm"
~~~

Đường dẫn ví dụ giả định Repodata Depth và baseURL tương ứng. Upload cần quyền write/add trên Hosted. Không dùng tài khoản admin; secret lấy từ CI secret store và không echo vào log.

Theo tài liệu Sonatype, Yum metadata thường được tạo **sau khoảng 60 giây** kể từ lúc upload RPM. Vì vậy dnf makecache ngay lập tức có thể chưa thấy package. Hãy chờ metadata generation, sau đó kiểm tra repodata/repomd.xml và metadata. Nếu generation thất bại, dùng task Repair - Rebuild Yum repository metadata (repodata) theo quyền vận hành được duyệt.

### 8.5. Comps.xml và package groups

Yum hỗ trợ package groups bằng file có đúng tên **comps.xml** hoặc **comps.xml.gz** trong thư mục repodata/. Nexus nhận diện tên file này và đưa vào repomd.xml. File hash-prefix hoặc tên khác có thể không được coi là comps metadata.

Ví dụ:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RPM_PUBLISH_USER" \
  --upload-file ./comps.xml \
  "https://nexus.example.internal/repository/yum-internal/repodata/comps.xml"
~~~

Chỉ dùng comps.xml đúng schema và nội dung repository. Không đặt file metadata tự sinh vào vị trí tùy tiện.

## 9. Tạo Yum Group repository

Yum Group tổng hợp nội dung từ nhiều Yum Hosted/Proxy để client dùng một URL. Đây là lựa chọn được Sonatype khuyến nghị để đơn giản hóa client configuration.

### 9.1. Tạo qua UI

1. Mở **Settings → Repositories → Create Repository**.
2. Chọn format **Yum**, type **Group**.
3. Đặt tên, ví dụ yum-all.
4. Chọn blob store.
5. Thêm Yum repositories vào Members theo thứ tự mong muốn.
6. Nếu cần ký metadata Group, cấu hình GPG Signing Key/Passphrase cho Group.
7. Tạo Group, kiểm tra endpoint và metadata.

Ví dụ member order:

~~~text
yum-all
  1. yum-internal
  2. yum-centos-proxy
  3. yum-thirdparty
~~~

Thứ tự member có thể ảnh hưởng kết quả metadata/package trùng nhau. Đặt kho Hosted tin cậy và có tần suất match cao hơn lên đầu nếu phù hợp policy.

### 9.2. Điều kiện cùng endpoint layout

Đây là điều kiện quan trọng nhất của Yum Group: **Nexus chỉ merge content của các member dùng cùng endpoint convention**.

Ví dụ upstream Proxy dùng:

~~~text
https://mirror.example.net/centos/$releasever/os/$basearch/
~~~

Hosted member muốn được merge vào Group tương ứng phải có cấu trúc path khớp quy ước, ví dụ:

~~~text
yum-internal/
  9/
    os/
      x86_64/
        example.rpm
~~~

Với cấu trúc đó, Repodata Depth phải phù hợp (ví dụ 3 thư mục trước RPM nếu path là 9/os/x86_64/example.rpm). Nếu Hosted upload theo layout khác như extras/x86_64/example.rpm, package có thể tồn tại ở Hosted nhưng metadata **không được merge** với endpoint Proxy.

Không chỉ kiểm tra Group có member; phải kiểm tra metadata Group và package query theo releasever/basearch.

### 9.3. Metadata Group được tạo khi có request

Metadata của Yum Group **không được tạo cho tới khi có request hoặc search** đối với Group. Sau khi tạo hoặc thay member:

1. Gửi request metadata qua Group (ví dụ dnf makecache).
2. Kiểm tra repodata của Group.
3. Xác minh RPM từ từng member xuất hiện đúng.
4. Kiểm tra metadata Group sau thay đổi.

RPM thêm vào Hosted/Proxy có thể xuất hiện cho user Group; điều đó không có nghĩa metadata Group đã được prebuilt trước lần request đầu.

## 10. GPG signing cho Yum Proxy và Group

Nexus có thể ký **Yum repository metadata** do Proxy/Group tạo. **Nexus không ký RPM package**. RPM signing thường diễn ra trong build pipeline; metadata signing thực hiện lúc Nexus tạo repodata.

### 10.1. Tạo và xuất GPG key

~~~bash
gpg --full-generate-key
gpg --list-keys --keyid-format LONG
gpg --armor --output RPM-GPG-KEY-nexus --export <KEY_ID>
gpg --armor --output RPM-GPG-KEY-nexus.secret --export-secret-key <KEY_ID>
~~~

Private key và passphrase chỉ cung cấp cho Nexus qua trường Signing Key/Passphrase của Yum Proxy/Group được quản trị. Không phân phối private key cho client hoặc commit vào repository. Public key có thể publish qua Raw Hosted hoặc endpoint key được duyệt.

### 10.2. Cấu hình Proxy/Group

1. Mở repository configuration.
2. Điền **Signing Key** bằng nội dung private key đầy đủ.
3. Nhập Passphrase tương ứng nếu key được bảo vệ.
4. Save và kích hoạt request/build metadata phù hợp.
5. Phân phối public key cho client.

Nếu Group tạo metadata hợp nhất, signing key của Group có thể được cấu hình riêng để ký metadata cuối cùng. Đặt key ở member Proxy không tự động chứng minh Group output đã được ký bằng cùng key; kiểm tra cấu hình và repodata cuối.

## 11. Cấu hình Yum/DNF client và hai lớp GPG check

### 11.1. File repo client

Ví dụ /etc/yum.repos.d/nexus.repo:

~~~ini
[nexus]
name=Nexus Repository
baseurl=https://nexus.example.internal/repository/yum-all/$releasever/os/$basearch/
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-nexus
priority=1
~~~

URL phải đúng layout Yum Group thực tế; không sao chép đường dẫn releasever/basearch/os nếu upstream/group dùng endpoint khác.

### 11.2. Phân biệt gpgcheck và repo_gpgcheck

| Cấu hình | Kiểm tra gì? | Key cần có |
|---|---|---|
| gpgcheck=1 | Chữ ký GPG của **RPM package** | Public key của bên ký RPM |
| repo_gpgcheck=1 | Chữ ký GPG của **repository metadata** | Public key ký repodata, ví dụ Nexus metadata key |

Hai key có thể khác nhau. Yum repo file cho phép khai báo nhiều public key trong gpgkey property. Không giả định bật gpgcheck sẽ kiểm tra luôn repomd.xml; điều đó thuộc repo_gpgcheck.

Sonatype ghi ví dụ Yum .repo đặt repo_gpgcheck=0 có chủ ý, đồng thời gpgcheck=1 để kiểm tra RPM. Tổ chức có thể bật xác minh metadata nếu đã cấu hình chữ ký và key tương ứng. Xây trust policy nhất quán; không đổi gpgcheck=0 chỉ để cài được package.

### 11.3. Refresh cache và cài đặt

~~~bash
dnf clean all
dnf makecache
dnf repolist -v
dnf info acme-agent
dnf install acme-agent-1.2.0-1.el9.x86_64
~~~

Với hệ cũ dùng yum:

~~~bash
yum clean all
yum makecache
yum repolist
yum install acme-agent
~~~

DNF có tương thích ngược với một phần Yum behavior và thường hoạt động với Nexus Repository 3 theo tài liệu, nhưng Sonatype lưu ý **không hỗ trợ các tính năng mới của Yum v4**; kiểm tra client capability cụ thể.

## 12. Phạm vi hỗ trợ, migration và giới hạn phiên bản

### 12.1. Yum v4

Tài liệu Sonatype hiện ghi Nexus Repository **không hỗ trợ các tính năng mới của Yum v4**. DNF có thể hoạt động nhờ tương thích ngược với repository metadata và hành vi cũ, nhưng không suy rằng mọi feature mới của DNF/Yum v4 đều được hỗ trợ.

Kiểm thử trên đúng OS release/client version: dnf makecache, repoquery, install/update, GPG package verification, metadata verification và releasever/basearch resolution.

### 12.2. Không hỗ trợ nâng cấp Yum repository Nexus 2 lên Nexus 3

Sonatype ghi rõ không hỗ trợ **upgrade Yum repositories từ Nexus Repository 2 lên Nexus Repository 3**. Không dùng quy trình nâng cấp repository database chung để giả định Yum data tự chuyển đúng. Nếu cần migration:

1. Dựng Yum Hosted/Proxy mới trên Nexus 3.
2. Lưu RPM source và manifest/hash từ hệ thống cũ.
3. Upload lại RPM vào layout mới với Repodata Depth đúng.
4. Tạo/rebuild metadata.
5. Tạo lại Group members và kiểm tra common endpoint layout.
6. Kiểm tra signatures, comps.xml, client package resolution và checksum.
7. Chỉ cutover sau consumer smoke test.

Không xóa Nexus 2 hoặc dữ liệu nguồn trước khi có bản migration đã xác minh và rollback.

## 13. Quy trình CI/CD cho package hệ điều hành

APT và Yum không có cùng thao tác upload, nhưng đều cần phân tách **build**, **sign**, **publish**, **metadata generation** và **consumer verification**.

### 13.1. Pipeline APT

~~~mermaid
flowchart TD
    A["Source + release version"] --> B["Build DEB"]
    B --> C["Lint / test / dependency check"]
    C --> D["Tạo checksum và package manifest"]
    D --> E["Publish DEB vào APT Hosted"]
    E --> F["Nexus tạo + ký repository metadata"]
    F --> G["Client apt update bằng public key"]
    G --> H{"Install và verify PASS?"}
    H -->|Có| I["Release / promote"]
    H -->|Không| J["Dừng và xử lý"]
~~~

Gate nên kiểm tra:

- Package name/version/architecture đúng release manifest.
- DEB được build trên toolchain đã pin, dependency khai báo đúng.
- Package signature (nếu yêu cầu) được tạo ở pipeline package; không nhầm với Nexus metadata signature.
- Publisher upload đúng APT Hosted; client đọc đúng distribution/component.
- Public key đã được phân phối và fingerprint được xác minh.
- apt update và install test đạt bằng account read-only.
- SHA-256 package và provenance được lưu.

### 13.2. Pipeline Yum

~~~mermaid
flowchart TD
    A["Source + release version"] --> B["Build RPM"]
    B --> C["rpmlint / tests / dependency check"]
    C --> D["Sign RPM bằng key package"]
    D --> E["HTTP PUT vào Yum Hosted"]
    E --> F["Nexus sinh repodata"]
    F --> G["Client refresh metadata và verify GPG"]
    G --> H{"Install test PASS?"}
    H -->|Có| I["Expose qua Yum Group"]
    H -->|Không| J["Dừng và rebuild metadata/điều tra"]
~~~

Gate nên kiểm tra:

- RPM NEVRA (Name, Epoch, Version, Release, Architecture) khớp release manifest.
- RPM được ký bằng package-signing key theo trust policy.
- Đường dẫn upload đáp ứng Repodata Depth và common endpoint convention.
- Repodata generation hoàn tất; không chỉ HTTP PUT trả thành công.
- Nếu dùng Group, metadata đã merge và package query qua Group trả đúng RPM.
- gpgcheck và repo_gpgcheck được kiểm thử độc lập theo policy.
- CI lưu SHA-256, build ID, signing key ID/fingerprint và repository URL.

### 13.3. Không dùng cùng secret cho mọi job

| Danh tính | Quyền cần có | Không nên có |
|---|---|---|
| CI build | Build/test; không cần Nexus admin | Quyền xóa repository |
| APT publisher | Upload vào APT Hosted được giao | Quản trị realm/blob store |
| Yum publisher | PUT RPM/comps vào Yum Hosted được giao | Quyền ghi mọi repository |
| Linux consumer | Read từ APT Hosted/Proxy hoặc Yum Group | Upload package |
| Repository operator | Tạo cấu hình, rotate metadata key, chạy rebuild task | Dùng token admin trong build thông thường |

Signing private key nên được quản lý trong secret manager/HSM hoặc cơ chế được tổ chức phê duyệt. Chỉ job ký cần quyền truy cập; không tạo bản sao private key trong source tree, container image hoặc log.

## 14. Kiểm tra API, package và metadata

### 14.1. Liệt kê repository

Nexus Repository 3 cung cấp REST API để liệt kê repositories:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER" \
  "https://nexus.example.internal/service/rest/v1/repositories" |
  jq -r '.[] | [.name, .format, .type, (.online | tostring), .url] | @tsv'
~~~

Xác nhận format APT/Yum, type Hosted/Proxy/Group có mặt đúng như thiết kế. API liệt kê không chứng minh client protocol, metadata generation, GPG verification hoặc merge semantics; vẫn cần test client thật.

### 14.2. Kiểm tra APT

Với APT Hosted/Proxy:

1. Browse distribution và component trong Nexus.
2. Tải InRelease hoặc Release/Release.gpg qua repository URL.
3. Xác minh chữ ký bằng public key được tin cậy.
4. Đọc Packages index và xác nhận package name/version/architecture.
5. Tải DEB và so checksum với package manifest.
6. Chạy apt update/apt-cache policy trên máy test sạch.

Với Proxy re-signing, dùng public key Nexus; với passthrough, dùng key upstream. Nếu metadata rebuild đang chạy, HTTP 503 có thể tạm thời xảy ra theo tài liệu. Đợi rebuild xong và kiểm tra upstream, không tắt signature verification để vượt lỗi.

### 14.3. Kiểm tra Yum

Với Yum Hosted/Proxy/Group:

1. GET repodata/repomd.xml từ endpoint dự kiến.
2. Kiểm tra metadata primary chứa đúng RPM/NEVRA.
3. Nếu Group, xác nhận package từ các member cùng endpoint layout được merge.
4. Tải RPM và kiểm tra GPG package signature bằng key được tin.
5. Nếu bật repo_gpgcheck, xác minh chữ ký repodata bằng metadata signing key.
6. Chạy dnf/yum makecache, repoquery/info và install trên máy test.

Một lệnh PUT trả HTTP 2xx chưa đủ chứng minh package đã sẵn sàng: metadata có thể được tạo sau khoảng 60 giây. Kiểm tra repomd.xml sau generation.

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không thấy APT Group trong Create Repository | APT Group không nằm trong format support matrix | Dùng nhiều APT sources hoặc upstream mirror tổng hợp; không tìm cách tạo recipe không hỗ trợ |
| apt update trả 404 | Sai distribution/component, URL thiếu root/path, Enforce Distribution chặn | So codename, endpoint, remote URL và client source entry |
| Enforce Distribution bật nhưng vẫn truy cập mọi suite | Distribution để trống, cấu hình fail-open theo docs | Đặt distribution cụ thể rồi kiểm thử suite khác phải bị từ chối |
| APT báo NO_PUBKEY hoặc signature invalid | Client thiếu public key, dùng nhầm upstream/Nexus key hoặc metadata chưa rebuild | Xác minh fingerprint, signing mode, rebuild metadata và signed-by |
| APT nhận 503 sau khi đổi signing | Metadata đang rebuild | Đợi task/rebuild hoàn tất, xem log/task và thử lại |
| Package DEB tải được nhưng apt không tìm thấy | Metadata chưa chứa package hoặc sai component/architecture | Kiểm tra Packages index và repository metadata |
| Snapshot APT cài package 404 | Snapshot chỉ chứa metadata; binary chưa cache hoặc đã mất | Bảo đảm binary tồn tại trước snapshot, không xem snapshot là backup |
| Yum Hosted reject RPM | Repodata Depth không khớp path | Chọn depth phù hợp; sửa path hoặc rebuild metadata sau chỉnh cấu hình |
| RPM upload thành công nhưng dnf không thấy ngay | Metadata generation chưa xong (thường khoảng 60 giây) | Chờ, kiểm tra repomd.xml; chạy Rebuild Yum Metadata nếu cần |
| Yum Group thiếu RPM từ Hosted | Member layout không cùng endpoint convention | Căn chỉnh releasever/basearch/os path và Repodata Depth |
| Yum Group không merge metadata | Endpoint paths khác nhau hoặc metadata Group chưa generate | So member endpoints, tạo request/search Group, kiểm tra repodata |
| gpgcheck pass nhưng repodata signature fail | Chỉ package signature đã được kiểm tra | Cấu hình metadata signing key và repo_gpgcheck theo policy |
| repo_gpgcheck fail | Thiếu/sai public metadata key hoặc repodata chưa ký | Kiểm tra Signing Key của Proxy/Group, public key và config client |
| RPM signature fail | RPM unsigned hoặc package key khác key client tin | Ký RPM ở build pipeline, phân phối đúng public package key |
| RHEL Yum Proxy 401/403 hoặc TLS fail | Thiếu entitlement/client cert, truststore hoặc subscription access | Kiểm tra client certificate, JVM truststore/keystore, remote auth |
| Yum v4 feature không hoạt động | Nexus không hỗ trợ các tính năng mới của Yum v4 | Dùng workflow tương thích hoặc đánh giá repository manager khác |
| Nâng Nexus 2 lên 3 làm Yum repository hỏng | Upgrade Yum repository trực tiếp không được hỗ trợ | Tạo repository mới và migrate RPM/metadata theo quy trình |
| Client dùng sai repository | BaseURL/sources.list trỏ trực tiếp upstream hoặc sai Group | Kiểm tra repo config, priority, cache và DNS/TLS |

### 15.1. Phân loại lỗi theo lớp

- **Client config:** sources.list/deb822 hoặc .repo, distribution, component, releasever, basearch.
- **Repository config:** format/type, remote URL, blob store, Repodata Depth, members, layout.
- **Trust/auth:** public key, private signing key, passphrase, TLS/CA, role/privilege.
- **Metadata:** APT Release/Packages hoặc Yum repodata/repomd.xml, thời điểm rebuild.
- **Package:** DEB/RPM sai architecture, dependency, checksum, signature hoặc version.

Thu thập Nexus version, repository name/type, URL đã loại secrets, distro/releasever, package version, architecture, HTTP status, checksum và thời điểm. Không ghi password, private key, passphrase, entitlement certificate hoặc header Authorization.

## 16. Bài thực hành: triển khai APT và Yum nội bộ

**Bối cảnh:** tổ chức chạy hai nhóm máy: Ubuntu 24.04 và Rocky Linux 9. Team Platform cần cache package public và phân phối package nội bộ acme-agent. Nexus instance hỗ trợ APT và Yum.

### Nhiệm vụ A — thiết kế APT

1. Tạo APT Proxy trỏ tới Ubuntu archive, chọn distribution noble.
2. Quyết định passthrough hay re-signing; ghi rõ key client phải tin.
3. Tạo APT Hosted có distribution noble, GPG metadata key riêng.
4. Upload DEB cho architecture cần hỗ trợ.
5. Vì APT không có Group, khai báo hai sources riêng hoặc thiết kế upstream aggregation được phê duyệt.
6. Kiểm tra apt update, apt-cache policy, apt install và package hash.
7. Thay test key trên staging và chạy Apt - Rebuild Apt metadata; xác minh client trust rollover.

### Nhiệm vụ B — thiết kế Yum

1. Tạo Yum Proxy trỏ tới upstream phù hợp Rocky/RPM.
2. Tạo Yum Hosted với path 9/os/x86_64/ và Repodata Depth 3.
3. Build và ký RPM bằng package-signing key.
4. HTTP PUT RPM vào Hosted.
5. Chờ repodata generation, kiểm tra repomd.xml/primary metadata.
6. Tạo Yum Group gồm Hosted và Proxy có common endpoint layout.
7. Cấu hình client file với baseurl dùng releasever/basearch.
8. Test gpgcheck và repo_gpgcheck độc lập nếu policy yêu cầu.

### Nhiệm vụ C — kiểm thử quyền âm tính

- APT reader có thể apt update/install nhưng không upload DEB.
- APT publisher chỉ upload được vào Hosted được giao.
- Yum reader có thể dnf makecache/install từ Group nhưng không PUT RPM.
- Yum publisher không được thay signing configuration hoặc xóa repository.
- Public key client khớp fingerprint; private key không xuất hiện trên client.

### Nhiệm vụ D — phân tích kết quả

| Test | Kết quả mẫu | Kết luận |
|---|---|---|
| APT Proxy + Hosted tạo thành công | PASS | Đúng hai type được hỗ trợ |
| Tạo APT Group | Không có recipe | Đúng giới hạn support matrix; chọn nhiều sources |
| apt update với key Nexus khi Proxy passthrough | Signature fail | Client đang tin nhầm key; dùng upstream key hoặc bật re-signing |
| Yum PUT trả 201 nhưng dnf makecache ngay lập tức chưa thấy RPM | Metadata chưa được tạo | Chờ generation và kiểm tra repodata |
| Yum Hosted có RPM nhưng Group không thấy | Endpoint layout lệch | Căn chỉnh path/depth và tạo lại metadata |
| gpgcheck pass nhưng repo_gpgcheck fail | Package key đúng, metadata key sai/thiếu | Sửa metadata trust path độc lập |

**Tiêu chí đạt:** người học chọn đúng type theo format matrix; cấu hình signing/key đúng; upload package vào Hosted; client install qua endpoint dự kiến; giải thích được giới hạn APT Group, Repodata Depth và Yum Group merge; lưu checksum và bằng chứng không lộ secrets.

## 17. Checklist vận hành production

- [ ] Đã xác minh format matrix: APT Hosted/Proxy; Yum Hosted/Proxy/Group.
- [ ] Không thiết kế hoặc tài liệu hóa APT Group như feature có sẵn.
- [ ] Distribution, component, architecture và Flat setting khớp APT upstream.
- [ ] APT signing mode (passthrough/re-signing) rõ ràng; client dùng đúng public key.
- [ ] Hosted APT ký metadata; package-level signature do pipeline xử lý nếu cần.
- [ ] GPG key có owner, expiry, rotation, backup và rebuild metadata procedure.
- [ ] Yum Remote Storage URL/entitlement/TLS đúng upstream.
- [ ] Repodata Depth và RPM folder layout được thiết kế trước upload.
- [ ] Yum Layout Policy được chọn có chủ đích; Strict khi chỉ nhận RPM/comps.
- [ ] Yum Group member endpoint layout tương thích và metadata merge đã kiểm tra.
- [ ] Đã phân biệt gpgcheck với repo_gpgcheck.
- [ ] RPM signature và metadata signature được verify bằng đúng keys.
- [ ] Đã kiểm tra thời gian generation repodata và task rebuild.
- [ ] Đã kiểm tra Yum v4 limitations và không nâng cấp trực tiếp Yum repo từ Nexus 2 sang 3.
- [ ] Client source/baseurl, release/distribution và architecture đúng.
- [ ] Permissions read/write tách biệt; secrets không nằm trong Git/log.
- [ ] Backup, retention, cleanup, monitoring và rollback được ghi rõ.

## 18. Nguồn tham khảo chính thức

### Sonatype Nexus Repository

1. [Sonatype — Formats](https://help.sonatype.com/en/formats.html): bảng hỗ trợ format/type, xác nhận APT không có Group.
2. [Sonatype — APT Repositories](https://help.sonatype.com/en/apt-repositories.html): APT Proxy/Hosted, distribution, flat, passthrough/re-signing, GPG, snapshots và client.
3. [Sonatype — Yum Repositories](https://help.sonatype.com/en/yum-repositories.html): Yum Proxy/Hosted/Group, Repodata Depth, layout, upload, repodata generation và client.
4. [Sonatype — GPG Signatures for Yum Proxy/Group](https://help.sonatype.com/en/gpg-signatures-for-yum-proxy-group.html): metadata signing, key distribution, repo_gpgcheck và package signature separation.
5. [Sonatype — Proxying RHEL Yum Repositories](https://help.sonatype.com/en/proxying-rhel-yum-repositories.html): remote RHEL authentication và TLS client certificate.
6. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): APT distribution/flat/signing và Yum Repodata Depth/Layout Policy.
7. [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): Hosted/Proxy/Group và repository administration.
8. [Sonatype — Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html): edition và format support.

### Linux packaging standards và clients

9. [Debian — apt-secure](https://manpages.debian.org/apt-secure): chữ ký archive và trust model của APT.
10. [Debian — sources.list](https://manpages.debian.org/sources.list): suite, component, architecture và source entry.
11. [DNF Documentation](https://dnf.readthedocs.io/): client configuration, repository metadata và package operations.
12. [RPM Documentation](https://rpm.org/documentation.html): RPM package, metadata và GPG signature concepts.

**Ghi nhớ:** APT và Yum đều có Hosted/Proxy, nhưng chỉ **Yum có Group** trong ma trận hỗ trợ hiện hành. APT cần nhiều source entries hoặc upstream aggregation khi muốn hợp nhất nguồn. Với APT, phân biệt passthrough và re-signing, metadata signature và DEB signature. Với Yum, chọn Repodata Depth/layout đúng, bảo đảm Group members cùng endpoint convention, chờ repodata generation và tách gpgcheck khỏi repo_gpgcheck. Luôn kiểm thử bằng apt/dnf/yum client thật trước khi đưa repository vào production.
