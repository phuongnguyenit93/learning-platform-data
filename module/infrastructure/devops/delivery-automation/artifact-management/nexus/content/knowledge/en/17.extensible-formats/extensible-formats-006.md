# Đánh giá Conan, Conda, Composer và RubyGems theo hệ sinh thái

> **Chương:** Định dạng mở rộng
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Đánh giá mô hình package, metadata, client, khả năng tương thích Nexus, bảo mật và CI/CD cho Conan, Conda, Composer và RubyGems.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Mô tả package model và luồng phân phối của bốn hệ sinh thái.
2. Phân biệt package identity, metadata, dependency resolution và platform variants.
3. Đánh giá native format support của Nexus theo đúng version, edition và repository type.
4. Chọn hosted/proxy/group hoặc service chuyên dụng phù hợp với từng client.
5. Thiết kế publish, consume, cache, xác thực, integrity và backup.
6. Lập PoC và ma trận quyết định dựa trên kiểm thử end-to-end.

## 2. Bốn hệ sinh thái giải quyết bốn bài toán khác nhau

Conan, Conda, Composer và RubyGems đều quản lý dependency nhưng không dùng chung giao thức hay đơn vị artifact.

| Hệ sinh thái | Đối tượng chính | Định danh package | Metadata/resolve | Client |
| --- | --- | --- | --- | --- |
| **Conan** | C/C++ recipe và binary package | Recipe reference, revision, package ID/revision | Recipe, settings, options, compiler/architecture | conan CLI |
| **Conda** | Python, native library, môi trường khoa học dữ liệu | Name, version, build string, platform/subdir | Channel, repodata và package metadata | conda, mamba, micromamba |
| **Composer** | PHP library/application | vendor/package và version constraint | composer.json, repository metadata, dist/source, lockfile | composer CLI |
| **RubyGems** | Ruby library/gem | Gem name, version, platform | Gem specification, index/compact index, gem archive | gem, bundle |

### 2.1. Đặc tính cần lưu ý

- **Conan:** Cùng recipe/version có thể sinh nhiều binary cho GCC/Clang/MSVC, Linux/Windows, x86_64/ARM64, Debug/Release và options khác nhau. Chỉ lưu recipe chưa đáp ứng consumer cần binary.
- **Conda:** Channel có subdir theo platform và metadata để solver tìm package. Lưu file package mà không cập nhật repodata có thể khiến client không tìm thấy.
- **Composer:** Client đọc metadata repository rồi tải dist archive hoặc source VCS. composer.lock khóa version/reference đã resolve.
- **RubyGems:** Client cần gem payload cùng specifications/index và API tương thích. HTTP endpoint phục vụ file tĩnh không đương nhiên là gem server.

**Hệ quả:** Không suy luận Nexus hỗ trợ đủ hosted/proxy/group cho một format chỉ vì hỗ trợ Maven/npm/Docker. Xác minh native format và từng repository type trong phiên bản/edition đang triển khai.

## 3. Native format và generic file storage

| Mức hỗ trợ | Ý nghĩa | Bằng chứng cần có |
| --- | --- | --- |
| **Native hosted** | Nexus hiểu format, publish/consume theo protocol | Repository format/type, client publish và download thành công |
| **Native proxy** | Nexus hiểu request, cache metadata/nội dung từ remote | Remote URL, cache behavior và upstream test |
| **Native group** | Nexus hợp nhất repository cùng format | Member config, resolution test, metadata behavior |
| **Generic/raw hosted** | Lưu file theo đường dẫn, không hiểu package semantics | Upload/download file; metadata do hệ thống khác quản lý |
| **Dịch vụ package bên ngoài** | Service chuyên dụng cung cấp protocol | API contract, auth, consistency, cache và owner |

Generic/raw hosted không tự tạo package index, dependency solver, revision API, upload protocol hoặc metadata refresh. Nếu dùng generic storage, phải xác định ai sinh metadata, ai cập nhật index và client nào tiêu thụ package.

### 3.1. Khung xác minh Nexus

Với từng ecosystem, kiểm tra:
1. Native format có được bản Nexus hiện tại hỗ trợ không?
2. Hosted, proxy và group có sẵn không? Có giới hạn edition/license?
3. Client version nào tương thích? Endpoint/authentication scheme là gì?
4. Metadata/index/repodata được tạo và cache như thế nào?
5. Publish có tạo revision/version metadata tự động không?
6. Có RBAC, routing, immutability và cleanup phù hợp không?
7. Backup/restore gồm cả payload và metadata không?
8. Sonatype support có bao gồm format/plugin/API đang định dùng không?

Không gọi generic repository là Conan hosted hoặc RubyGems proxy nếu nó không implement protocol tương ứng.

## 4. Conan: recipe, revision và binary compatibility

Conan quản lý dependency C/C++ bằng recipe và binary package. Reference khái quát:

```text
name/version@user/channel
zlib/1.3.1
company-compression/2.4.0@acme/stable
```

- **Recipe:** mô tả cách lấy source, build, package và dependency.
- **Recipe revision (RREV):** định danh revision của recipe.
- **Package ID:** biến thể binary theo settings/options/dependency configuration.
- **Package revision (PREV):** định danh revision của binary package.

Một project có thể yêu cầu đúng recipe nhưng binary không có cho compiler/profile hiện tại. Conan có thể cần build từ source hoặc tải binary tương thích.

### 4.1. Profile ảnh hưởng kết quả

Profile mô tả build/host environment:

```ini
[settings]
os=Linux
arch=x86_64
compiler=gcc
compiler.version=13
compiler.libcxx=libstdc++11
build_type=Release
```

Ví dụ minh họa; giá trị hợp lệ phụ thuộc Conan version/toolchain. Runner Linux/GCC và Windows/MSVC có thể cần binary khác nhau dù cùng package name/version.

### 4.2. Remote và workflow client

Lệnh khái quát cho Conan 2:

```bash
conan --version
conan remote list
conan remote add company-conan https://conan.example.internal
conan remote login company-conan "$CONAN_USER" -p "$CONAN_TOKEN"
conan install . -pr:h=profiles/linux-gcc13 -pr:b=default
conan upload "company-compression/2.4.0@acme/stable" --remote=company-conan --all
```

Cú pháp và tùy chọn upload/auth thay đổi theo Conan 2.x; kiểm tra CLI version thực tế. Không đặt token trong history hoặc log. Remote cần hỗ trợ recipe/revision và binary package semantics để resolve/upload hoạt động.

### 4.3. Nexus và Conan

Nếu Nexus version/edition không có native Conan format, raw hosted có thể lưu export/archive nhưng không tự cung cấp:
- Conan remote API và authentication flow;
- Recipe revisions, package IDs và package revisions;
- Tìm kiếm binary theo profile/settings/options;
- Publish semantics tương thích lệnh upload của Conan;
- Metadata để client resolve dependency graph.

Khi đó, đánh giá Conan server/repository service tương thích Conan 2 hoặc nền tảng có native support. Nexus generic có thể giữ release bundle/export bổ trợ, còn consumer cần remote Conan thực sự.

### 4.4. Tiêu chí PoC Conan

| Tiêu chí | Test |
| --- | --- |
| Recipe/RREV | Publish hai recipe revisions và resolve đúng revision |
| Package ID/PREV | Publish binary Linux/Windows, pull theo profile |
| Remote auth | Read identity không upload được |
| Search/list | Tìm reference, version và revision |
| Binary cache | So sánh warm cache/cold cache |
| Immutability | Kiểm tra upload lại reference release |
| Backup/restore | Restore rồi install bằng client sạch |

**Đánh giá:** Conan phù hợp với C/C++ cần quản lý binary theo compiler/platform. Chỉ chọn Nexus làm remote chính khi native format/protocol được xác nhận đầy đủ.

## 5. Conda: channel, subdir và repodata

Conda package thường là archive có tên, version, build string, dependencies và platform. Channel có cấu trúc:

```text
acme-channel/
├── linux-64/
├── linux-aarch64/
├── osx-64/
├── osx-arm64/
├── win-64/
└── noarch/
```

Metadata channel, ví dụ repodata.json hoặc định dạng tương ứng phiên bản Conda, mô tả package cho solver. Package có thể là .conda hoặc archive cũ .tar.bz2.

**Channel không chỉ là thư mục chứa file.** Upload package mà không cập nhật index có thể khiến solver không tìm thấy hoặc chọn sai package.

### 5.1. Channel priority và platform

Conda solver xét package name/version/build, dependencies, platform/subdir, channel priority và constraints từ environment. Ví dụ:

```yaml
channels:
  - https://conda.example.internal/conda-forge/
  - https://conda.example.internal/acme/
channel_priority: strict
dependencies:
  - python=3.12
  - numpy
  - zlib
```

Strict channel priority có semantics riêng của Conda, không tương đương member order của Nexus group. Client có thể chọn package khác khi channel order hoặc subdir thay đổi.

### 5.2. Build và publish

Ví dụ conda-build:

```bash
conda --version
conda info
conda config --show channels
conda build recipe/
conda build recipe/ --output
```

Publish package cần channel server hỗ trợ upload và metadata refresh. Công cụ upload phụ thuộc server. Công cụ upload dành cho Anaconda Cloud không phải lệnh generic cho mọi endpoint Nexus. Với channel tự host, dùng API/client mà channel server công bố.

### 5.3. Nexus và Conda

Nếu Nexus không có native Conda repository, generic hosted lưu .conda hoặc repodata.json không tự bảo đảm:
- Upload cập nhật metadata và subdir index;
- Repodata patching/package removal hoạt động;
- Proxy cache giữ metadata/package đồng bộ;
- Client auth và upload API tương thích Conda tooling;
- Channel priority và solver behavior được bảo toàn.

Có thể dùng channel server chuyên dụng hoặc dịch vụ quản lý Conda channel. Nexus generic/raw có thể lưu environment snapshot hoặc release bundle, nhưng không thay thế channel server nếu thiếu lớp metadata/API riêng.

### 5.4. Tiêu chí PoC Conda

| Tiêu chí | Test |
| --- | --- |
| Channel/subdir | Resolve trên Linux-64, Win-64 và noarch |
| Repodata generation | Upload rồi query index |
| Metadata refresh | Thêm version mới, kiểm tra client sạch |
| Channel priority | Cùng package ở hai channel |
| Integrity | Hash package khớp metadata |
| Publish | CI upload bằng service identity |
| Retention | Cleanup không làm hỏng index |
| Offline | Resolve từ channel nội bộ khi upstream mất |

**Đánh giá:** Conda cần channel server hiểu platform layout và metadata. Raw file storage chỉ phù hợp bundle/backup nếu client workflow được quản lý riêng.

## 6. Composer: PHP package, repository metadata và lockfile

Composer quản lý PHP package theo tên dạng:

```text
vendor/package
acme/http-client
symfony/console
```

composer.json mô tả package, version/source, yêu cầu PHP/extensions và dependencies. composer.lock ghi version/reference đã resolve để cài đặt có thể tái lập.

Nguồn package có thể là Packagist, repository Composer, VCS, artifact archive hoặc path repository.

### 6.1. Metadata, dist và source

Composer repository thường cung cấp metadata, ví dụ packages/provider files hoặc metadata theo schema Composer. Metadata trỏ đến dist archive hoặc source VCS cùng dependencies/version constraints.

Ví dụ:

```json
{
  "repositories": [
    {
      "type": "composer",
      "url": "https://composer.example.internal/"
    }
  ],
  "require": {
    "acme/http-client": "^3.2"
  }
}
```

Composer có quy tắc repository priority và canonical repository. Một repository canonical có thể ngăn package cùng tên tiếp tục được tìm ở repository thấp hơn khi package không có trong nguồn canonical, tùy version/configuration. Cần test để chống dependency confusion.

### 6.2. Client workflow

```bash
composer --version
composer validate
composer update --no-interaction
composer install --no-interaction --prefer-dist
```

- composer update resolve lại constraints và thường thay đổi lockfile.
- composer install sử dụng lockfile để cài version đã khóa.
- composer validate kiểm tra cấu trúc metadata.
- --prefer-dist ưu tiên archive khi repository cung cấp; không bảo đảm package nào cũng có dist.

Trong CI release/production, commit lockfile và dùng install thay vì resolve lại constraints chưa khóa.

### 6.3. Nexus và Composer

Nếu Nexus không có native Composer format, generic hosted có thể lưu ZIP/tarball nhưng không tự sinh metadata Composer; không tự biến Git repository thành Composer repository; client vẫn cần metadata endpoint và dist URLs tương thích. Auth và cache metadata/archive phải nhất quán.

Có thể dùng private Composer repository service hoặc công cụ tạo metadata như Satis, hoặc dịch vụ chuyên dụng. Nexus generic/raw có thể lưu archive nhưng phải xác định ai sinh metadata, ai vận hành endpoint và ai cập nhật package index.

### 6.4. Tiêu chí PoC Composer

| Tiêu chí | Test |
| --- | --- |
| Metadata | Composer đọc packages/provider metadata |
| Canonical/priority | Package nội bộ không fallback public trái policy |
| Dist archive | URL archive tải được bằng read identity |
| VCS source | Clone source hoạt động nếu policy cho phép |
| Lockfile | Install dùng đúng version/reference |
| Auth | Token không lộ trong logs |
| Cache | Metadata mới không stale |
| Publish | Release package và update metadata |
| Backup | Restore metadata và dist cùng tham chiếu |

**Đánh giá:** Composer phù hợp PHP projects cần private package repository và lockfile reproducibility. Lưu archive trên Nexus không tự tạo Composer registry đầy đủ.

## 7. RubyGems: gem, specifications và index

RubyGems phân phối library/application dạng .gem. Metadata chứa tên, version, platform, dependencies và yêu cầu Ruby/RubyGems.

```text
acme-logging-2.4.1.gem
rails-7.x.gem
nokogiri-<version>-<platform>.gem
```

Bundler dùng Gemfile và Gemfile.lock để resolve dependency graph. Project có thể trỏ RubyGems.org hoặc private gem server.

### 7.1. Gem server protocol

RubyGems client cần endpoint/index theo protocol, không chỉ file .gem. Gem server có thể cung cấp gem payload, specifications/compact index, API upload/push, dependency metadata và authentication.

Ví dụ Gemfile:

```ruby
source "https://gems.example.internal" do
  gem "acme-logging", "~> 2.4"
end
```

Với nhiều source, Bundler có source scoping và cảnh báo về dependency lấy từ nhiều nguồn. Khai báo source rõ ràng để gem nội bộ không fallback tới RubyGems.org ngoài policy.

### 7.2. Build, publish và install

```bash
ruby --version
gem --version
bundle --version
gem build acme-logging.gemspec
gem install acme-logging --source https://gems.example.internal
gem push acme-logging-2.4.1.gem --host https://gems.example.internal
```

gem push chỉ hoạt động nếu server hỗ trợ API upload RubyGems và credential theo cơ chế server. Raw hosted URL của Nexus không tự trở thành RubyGems push endpoint. Bundler production thường dùng bundle install theo Gemfile.lock.

### 7.3. Nexus và RubyGems

Nếu Nexus không có native RubyGems repository, generic hosted có thể lưu file .gem nhưng không cung cấp gem index/specifications hoặc push API. Cân nhắc private gem server tương thích RubyGems; Nexus generic/raw chỉ lưu archive khi kiến trúc cần.

Nếu dùng adapter, chỉ rõ path/package naming/release manifest, ai sinh và refresh index, ai xử lý upload/auth API, lockfile/integrity, cache, cleanup và backup.

### 7.4. Tiêu chí PoC RubyGems

| Tiêu chí | Test |
| --- | --- |
| Gem download | gem install tải đúng package |
| Specification/index | Remote list và Bundler resolve được version |
| Upload API | gem push publish vào private source |
| Auth | Read/push token riêng |
| Platform variants | Resolve đúng gem cho platform |
| Lockfile | bundle install tái lập |
| Source isolation | Gem nội bộ không fallback public |
| Integrity | Hash .gem khớp release record |
| Metadata refresh | Version mới xuất hiện |
| Restore | Restore index cùng payload |

**Đánh giá:** RubyGems cần private gem server có index và upload API tương thích. File hosting đơn thuần không đáp ứng toàn bộ protocol.

## 8. So sánh tổng hợp

| Tiêu chí | Conan | Conda | Composer | RubyGems |
| --- | --- | --- | --- | --- |
| Đơn vị cần giữ | Recipe + binary revisions | Archive + channel metadata/subdir | Metadata + dist/source | Gem + specs/index/API |
| Platform sensitivity | Rất cao | Cao | Phụ thuộc PHP/extensions | Có platform gems |
| Metadata trọng yếu | RREV, package ID, PREV | Repodata/channel index | packages/provider metadata | Specs/compact index |
| Reproducibility | Profile, recipe/revisions | Environment lock/spec và build string | composer.lock | Gemfile.lock |
| Publish | Conan remote API | Channel server/upload tooling | Composer repository publisher | RubyGems push API |
| Raw fallback | Bundle/export | Channel snapshot/archive | ZIP/dist archive | Gem archive |

### 8.1. Ma trận quyết định với Nexus

Đây là khung xác minh, không phải cam kết tính năng cho mọi Nexus version/edition:

| Ecosystem | Native capability cần chứng minh | Nếu thiếu | Điều kiện quyết định |
| --- | --- | --- | --- |
| Conan | Remote API, recipe/binary revisions, auth | Conan-compatible service; Nexus giữ bundle phụ trợ | Client cài binary đúng profile |
| Conda | Channel, subdir, repodata, upload/index refresh | Conda channel server; Nexus giữ snapshot/archive | Solver hoạt động nội bộ, metadata nhất quán |
| Composer | Metadata, dist/source, auth, publish | Private Composer repository service; Nexus lưu archive | Install/publish end-to-end |
| RubyGems | Index/specs, push API, auth | RubyGems-compatible server; Nexus lưu gem archive | Bundler/gem client hoạt động end-to-end |

Đừng chọn generic/raw chỉ để có URL nội bộ. Nếu developer vẫn resolve dependency từ Internet hoặc phải dùng registry ngoài để tìm metadata, mục tiêu kiểm soát nguồn chưa đạt.

## 9. Quy trình lựa chọn repository

### Bước 1 — Thu thập nhu cầu

Ghi rõ ngôn ngữ/runtime, package public/nội bộ/đối tác, platform variants, yêu cầu offline, nhu cầu publish, retention, rollback, owner và quyền.

### Bước 2 — Xác nhận client workflow

Dùng consumer sạch đại diện: Conan version/profile/remote; Conda/mamba version/environment; Composer version/lockfile; Ruby/Bundler/RubyGems version/Gemfile.lock. Kiểm tra resolve, install và publish bằng credential thật trong lab.

### Bước 3 — Xác minh native support

1. Tìm format/repository type được hỗ trợ trên đúng bản cài.
2. Kiểm tra hosted/proxy/group và edition/license.
3. Xác minh API, auth và metadata behavior.
4. Đọc giới hạn cache, routing, size và concurrency.
5. Xác nhận phạm vi Sonatype support cho cấu hình đề xuất.

Nếu native support thiếu, tiến hành PoC với service chuyên dụng/adapter trước khi dùng raw storage.

### Bước 4 — Thiết kế nguồn và quyền

Tách hosted/private service để publish, proxy để cache upstream nếu native format hỗ trợ, group để đọc hợp nhất nếu có, generic bundle để lưu export/archive. Tách read, publish và admin identities.

### Bước 5 — Test collision và fallback

Kiểm tra package chỉ có nội bộ, chỉ có public, trùng name/version nhưng digest khác, metadata mới sau cache và package bị thu hồi nhưng local cache còn. Chứng minh package nội bộ không fallback public ngoài policy.

### Bước 6 — Backup và restore

Backup payload, metadata/index/repodata/specifications, repository config, permissions và release record. Sau restore, dùng client sạch để resolve/install thực tế. Chỉ kiểm tra blob tồn tại là chưa đủ; metadata phải trỏ đúng payload.

## 10. Bảo mật xuyên hệ sinh thái

### 10.1. Namespace và nguồn tin cậy

- Dành namespace nội bộ rõ ràng, owner được xác định.
- Ngăn package nội bộ fallback public ngoài policy.
- Cấu hình source priority/canonical policy theo client; member order chỉ có ý nghĩa trong native group tương ứng.
- Review package name, version, upstream source, maintainer và provenance.
- Tách endpoint/team cho package nhạy cảm hoặc yêu cầu license khác nhau.

### 10.2. Credential và quyền

| Vai trò | Quyền phù hợp |
| --- | --- |
| Developer/CI consumer | Read repository/group cần thiết |
| Build publisher | Upload vào hosted/private service của team |
| Scanner | Read package và ghi scan evidence ở hệ thống scan |
| Repository administrator | Quản lý remote, members, role, retention |
| Production deploy | Read artifact/version đã phê duyệt |

Không chia sẻ admin token cho build job. Dùng credential ngắn hạn, secret manager và audit log.

### 10.3. Integrity, signature và provenance

- Tính SHA-256/SHA-512 trên artifact cuối và lưu baseline độc lập.
- Xác minh checksum từ nguồn đáng tin; checksum tải cùng endpoint không tự xác thực publisher.
- Ký artifact/manifest theo ecosystem và trust policy khi cần.
- Lưu SBOM/provenance gắn với digest/revision cụ thể.
- Không coi lockfile, package signature hoặc repository cache là bằng chứng duy nhất về an toàn.

Conan revisions, Conda package metadata, Composer lockfile và RubyGems specifications giải quyết các phần khác nhau; không một digest nào thay thế toàn bộ trust chain.

### 10.4. License và vulnerability

Scan cần tính transitive dependencies, platform variants và package đã build: Conan có dependency graph/binary theo profile; Conda có package build/subdir/native library; Composer có PHP packages/platform requirements/extensions; RubyGems có gem dependency/Ruby version/platform. Xác định severity/license policy, exception owner/expiry và chu kỳ re-scan khi CVE database thay đổi.

## 11. CI/CD end-to-end

```mermaid
flowchart TD
    SRC["Source + lock/recipe/environment"] --> RES["Resolve qua endpoint nội bộ"]
    RES --> BUILD["Build/package"]
    BUILD --> TEST["Unit/integration/platform tests"]
    TEST --> META["Validate metadata + dependency graph"]
    META --> SEC["SBOM/SCA/license/secret checks"]
    SEC --> HASH["Hash/sign/provenance"]
    HASH --> GATE{"Release policy PASS?"}
    GATE -->|"No"| STOP["Stop + retain evidence"]
    GATE -->|"Yes"| PUB["Publish vào hosted/private service"]
    PUB --> READ["Download lại bằng read identity"]
    READ --> VERIFY["Verify bytes, metadata, source"]
    VERIFY --> DEPLOY["Deploy approved version"]
```

### 11.1. Build once

Nếu build và publish chạy ở job khác nhau, truyền cùng immutable candidate hoặc áp dụng reproducible build và xác minh digest. Không build lại ngẫu nhiên sau scan/ký rồi publish output khác.

### 11.2. Tách endpoint và credential

- Resolve dependencies dùng read endpoint.
- Publish dùng hosted/private service với write identity.
- Consumer production dùng read-only identity.
- Metadata/channel/index do repository service owner quản lý.
- Không đưa write token vào archive, image hoặc logs.

### 11.3. Kiểm tra sau publish

Dùng client sạch và read-only identity: Conan kiểm tra recipe/revision và binary profile; Conda kiểm tra channel index/subdir/platform; Composer kiểm tra metadata/dist/source; RubyGems kiểm tra gem payload/specifications/index. So version/reference/digest và chạy install/resolve thực tế. HTTP upload thành công không chứng minh consumer cài được package.

## 12. Lỗi thường gặp

| Triệu chứng | Hệ sinh thái | Điều tra |
| --- | --- | --- |
| Recipe có nhưng thiếu binary phù hợp | Conan | Profile/settings/options, package ID, RREV/PREV |
| Tải nhầm compiler/architecture | Conan | Host/build profile, toolchain |
| Package upload nhưng solver không tìm thấy | Conda | Repodata/subdir, channel layout, refresh |
| Linux resolve được nhưng Windows không | Conda | win-64, noarch và platform constraints |
| Composer không tìm thấy package | Composer | Repository metadata/provider, canonical priority, auth |
| Lockfile trỏ URL cũ | Composer | composer.lock, dist/source reference, cache |
| Gem archive tồn tại nhưng install không tìm thấy | RubyGems | Specifications/index, endpoint protocol |
| gem push trả 404/405 | RubyGems | Server có hỗ trợ RubyGems upload API không |
| Public package được chọn thay nội bộ | Tất cả | Namespace, source priority, canonical/routing policy |
| Upload thành công nhưng resolve thất bại | Tất cả | Metadata/index có tham chiếu đúng payload không |
| Local chạy nhưng CI sạch thất bại | Tất cả | Local cache, credential, config, endpoint |
| Restore blob xong nhưng package không cài | Tất cả | Metadata/index/repodata/specs có restore đồng bộ không |

### 12.1. Quy trình điều tra

1. Ghi ecosystem, client version, package reference/version/platform và build ID.
2. Xác nhận endpoint client thực sự gọi.
3. Kiểm tra metadata/index và package có được liệt kê không.
4. Kiểm tra payload tồn tại và digest khớp metadata.
5. Kiểm tra credential, role, routing, source priority và upstream.
6. Dùng cache sạch để tách lỗi server khỏi local cache.
7. Nếu native support không có, xác định protocol service chịu trách nhiệm; không chỉnh raw path tùy ý.
8. Lưu bằng chứng trước khi invalidate cache hoặc rebuild index.

## 13. Bài thực hành: ma trận đánh giá

### Điều kiện

- Có quyền đọc Nexus lab và version/edition đang triển khai.
- Có sample project cho từng ecosystem.
- Có client đúng version và runner/cache sạch.
- Không dùng package/credential production để tạo collision.
- Có thể tạo repository/service lab hoặc nhờ administrator hỗ trợ PoC.

### Bước A — Khảo sát native support

| Format | Native support? | Hosted | Proxy | Group | Version/edition/giới hạn | Bằng chứng |
| --- | --- | --- | --- | --- | --- | --- |
| Conan | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Điền | Tài liệu/Sonatype support |
| Conda | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Điền | Tài liệu/Sonatype support |
| Composer | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Điền | Tài liệu/Sonatype support |
| RubyGems | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Chưa xác nhận | Điền | Tài liệu/Sonatype support |

Không chuyển “Chưa xác nhận” thành “Có” chỉ vì upload file thành công vào generic repository.

### Bước B — Kiểm thử client

Với mỗi ecosystem, cấu hình endpoint nội bộ; resolve package public được phép; resolve package nội bộ; publish package lab bằng write identity; download/install lại bằng read identity sạch; so metadata/version/digest; thử credential sai và package không tồn tại.

### Bước C — Collision và cache

Tạo cùng package name/version ở hai nguồn lab với bytes khác nhau. Chứng minh nguồn nội bộ được ưu tiên hoặc nguồn public bị block theo policy. Thay metadata upstream, quan sát cache, lockfile/repodata/index và thử client cache sạch.

### Bước D — Backup/restore

Backup metadata và payload; restore vào lab; query bằng đúng client; resolve dependency và download archive/binary; so digest với release record.

### Phiếu quyết định

| Tiêu chí | Trọng số gợi ý | Conan | Conda | Composer | RubyGems |
| --- | ---: | --- | --- | --- | --- |
| Native protocol/client support | 25% | Điền | Điền | Điền | Điền |
| Metadata/revision correctness | 20% | Điền | Điền | Điền | Điền |
| Security/source isolation | 20% | Điền | Điền | Điền | Điền |
| Publish/CI integration | 15% | Điền | Điền | Điền | Điền |
| Cache/performance | 10% | Điền | Điền | Điền | Điền |
| Backup/restore/supportability | 10% | Điền | Điền | Điền | Điền |

Trọng số chỉ là gợi ý workshop; điều chỉnh theo platform coverage, release cadence, compliance và chi phí vận hành.

## 14. Khuyến nghị lựa chọn

### 14.1. Chọn native repository khi

Client dùng endpoint trực tiếp mà không cần adapter không hỗ trợ; metadata/index tự cập nhật đúng; publish/auth/cache hoạt động end-to-end; hỗ trợ version/edition rõ ràng; backup/restore đã kiểm tra.

### 14.2. Dùng service chuyên dụng khi

- Conan cần recipe revisions và binary IDs;
- Conda cần channel/subdir/repodata generation;
- Composer cần metadata provider và dist/source management;
- RubyGems cần specs/index và push API.

Nexus vẫn có thể quản lý ecosystem mà nó hỗ trợ native, trong khi service chuyên dụng quản lý format khác. Multi-registry có owner rõ ràng thường dễ vận hành hơn việc ép mọi định dạng vào generic repository rồi tự duy trì protocol.

### 14.3. Generic/raw phù hợp khi

- Lưu release bundle/export snapshot;
- Lưu archive backup;
- Phân phối toolchain offline theo manifest riêng;
- Lưu build report, checksum, SBOM, provenance;
- Consumer tải qua HTTP file URL hoặc quy trình riêng được tài liệu hóa.

Generic/raw không thay thế native package registry nếu thiếu metadata/index/API cần thiết.

## 15. Checklist vận hành

- [ ] Đã ghi ecosystem, client version và package reference thực tế.
- [ ] Đã xác minh native format trên đúng Nexus version/edition.
- [ ] Đã phân biệt native hosted/proxy/group với generic/raw storage.
- [ ] Endpoint/auth được client ecosystem hỗ trợ.
- [ ] Metadata/index/repodata/specifications được cập nhật và cache đúng.
- [ ] Package nội bộ không fallback public ngoài policy.
- [ ] Version/revision/platform/subdir đúng theo ecosystem.
- [ ] Publish và consume dùng identity riêng, quyền tối thiểu.
- [ ] Lockfile/environment/recipe/profile lưu cùng release evidence.
- [ ] Checksum/signature/provenance gắn với artifact cuối.
- [ ] SCA/license/secret scan và exception policy được áp dụng.
- [ ] CI build once, publish đúng candidate và readback bằng consumer identity.
- [ ] Backup payload cùng metadata/index/config.
- [ ] Restore được kiểm tra bằng client sạch và resolve/install thực tế.
- [ ] Có owner/support responsibility cho adapter/service khi native support thiếu.
- [ ] Không tuyên bố generic repository là native format nếu chưa chứng minh protocol.

## 16. Tài liệu tham khảo

Đối chiếu tài liệu của đúng phiên bản công cụ và Nexus đang triển khai:

1. [Conan 2 — Revisions](https://docs.conan.io/2/tutorial/versioning/revisions.html): recipe revision, package ID và package revision.
2. [Conan 2 — Remotes](https://docs.conan.io/2/reference/commands/remote.html): remote, authentication và quản lý nguồn.
3. [Conan 2 — Upload](https://docs.conan.io/2/reference/commands/upload.html): publish recipe và binary.
4. [Conda — Custom channels](https://docs.conda.io/projects/conda/en/latest/user-guide/tasks/create-custom-channels.html): channel layout và metadata.
5. [Conda — Channels](https://docs.conda.io/projects/conda/en/latest/user-guide/concepts/channels.html): channel priority và nguồn package.
6. [Composer — Repositories](https://getcomposer.org/doc/05-repositories.md): Composer metadata và source.
7. [Composer — Private packages](https://getcomposer.org/doc/articles/handling-private-packages.md): auth/private package sources.
8. [Composer — Basic usage](https://getcomposer.org/doc/01-basic-usage.md): composer.json, composer.lock, install/update.
9. [RubyGems Guides](https://guides.rubygems.org/): gem build, server, install và push.
10. [Bundler — Gemfile](https://bundler.io/man/gemfile.5.html): source, dependencies và Gemfile.lock.
11. [Sonatype Nexus Repository Help](https://help.sonatype.com/en/): format, repository types, version/edition và giới hạn của bản cài.

## 17. Tổng kết

Conan, Conda, Composer và RubyGems đều quản lý dependency nhưng **metadata, package identity và giao thức phân phối khác nhau**. Conan cần recipe cùng binary theo profile; Conda cần channel metadata và subdir; Composer cần repository metadata cùng dist/source; RubyGems cần gem payload cùng specifications/index và API tương thích. Quyết định repository phải dựa trên client workflow end-to-end, không dựa vào việc Nexus lưu được file có phần mở rộng tương ứng.

Khi đánh giá Nexus, xác minh native format, hosted/proxy/group, auth, metadata, cache, publish và restore theo đúng version/edition. Nếu native support thiếu, chọn service chuyên dụng hoặc adapter có owner rõ ràng; Nexus generic/raw chỉ nên giữ bundle/archive khi có quy trình metadata và consumer riêng. PoC đạt yêu cầu phải chứng minh developer/CI resolve, publish, download lại và tái lập dependency graph từ nguồn nội bộ được kiểm soát.
