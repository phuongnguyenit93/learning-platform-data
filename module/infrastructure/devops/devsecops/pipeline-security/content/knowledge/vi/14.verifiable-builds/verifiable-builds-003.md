# Ghim công cụ, image nền và đầu vào có thể thay đổi

Một commit nguồn cố định chưa đủ để tạo ra bản dựng có thể tái lập. Trong lúc build, pipeline còn sử dụng action, compiler, package manager, dependency, container image, script tải ngoài, repository hệ điều hành và nhiều dữ liệu khác. Nếu các đầu vào này được tham chiếu bằng tên có thể thay đổi như `latest`, `main`, `v4` hoặc một dải phiên bản, hai lần build cùng source commit vẫn có thể chạy mã khác nhau và tạo artifact khác nhau.

Trong phần **Bản dựng có kiểm chứng** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **ghim công cụ, image nền và đầu vào có thể thay đổi**. Phạm vi module là bảo vệ toàn bộ pipeline CI/CD từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Mục tiêu là xác định mọi đầu vào ảnh hưởng đến build, cố định chúng bằng định danh phù hợp, xác minh tính toàn vẹn và duy trì quy trình cập nhật có kiểm soát. Ghim phiên bản giúp biết chính xác pipeline đã dùng gì; provenance và digest giúp chứng minh đầu vào, builder và artifact có liên hệ với nhau.

## 1. Vì sao đầu vào có thể thay đổi gây rủi ro?

Một tham chiếu có thể thay đổi (mutable reference) là tên hoặc URL mà nội dung đích có thể đổi theo thời gian. Ví dụ:

- Action được gọi bằng tag như `@v4`, trong khi tag có thể được chuyển sang commit khác.
- Container image dùng tag `latest` hoặc `stable` thay vì digest.
- Script cài đặt được tải từ URL trỏ tới nhánh `main` hoặc bản phát hành mới nhất.
- Dependency khai báo dải phiên bản như `^2.4` và được resolve lại trong mỗi lần build.
- Build tool được cài theo phiên bản mới nhất hoặc một dải phiên bản rộng.
- Gói hệ điều hành được cài từ repository đang cập nhật mà không khóa snapshot hoặc phiên bản.
- Git submodule hoặc repository phụ được checkout theo branch thay vì commit.
- Runner dùng image `latest` hoặc một image hosted được cập nhật theo lịch mà không ghi nhận phiên bản thực tế.

Các rủi ro chính:

1. **Build không tái lập:** cùng source commit nhưng công cụ hoặc dependency thay đổi, làm đầu ra khác nhau.
2. **Thay đổi ngoài review:** maintainer của thành phần bên ngoài cập nhật tag hoặc package mà repository của tổ chức không có pull request tương ứng.
3. **Tấn công chuỗi cung ứng:** tài khoản publisher hoặc registry bị chiếm và phát hành nội dung độc hại dưới một tên phiên bản quen thuộc.
4. **Sai lệch bằng chứng:** kết quả test hoặc scan được tạo với một phiên bản tool/dependency nhưng artifact phát hành lại dùng phiên bản khác.
5. **Khó điều tra:** không thể xác định chính xác binary, image hoặc package nào đã tham gia tạo artifact.

Ghim đầu vào là một phần của ranh giới tin cậy. Bất kỳ thành phần nào có thể thực thi mã, thay đổi filesystem hoặc ảnh hưởng kết quả build đều cần được xem là đầu vào bảo mật.

## 2. Phân biệt phiên bản, tag, commit SHA và digest

Không phải mọi kiểu ghim đều có mức bất biến như nhau.

| Kiểu tham chiếu | Ví dụ | Đặc tính | Cách dùng phù hợp |
|---|---|---|---|
| Tên mutable | `latest`, `stable`, `main` | Nội dung có thể đổi mà workflow không đổi | Tránh dùng làm định danh đầu vào build |
| Dải phiên bản | `^2.4`, `>=1.8` | Resolver có thể chọn phiên bản khác ở lần chạy sau | Chỉ dùng khi lockfile khóa kết quả và kiểm tra integrity |
| Phiên bản/tag | `v4`, `2.4.1` | Dễ đọc nhưng có thể bị di chuyển hoặc phát hành lại tùy registry | Kết hợp lockfile, chính sách registry và kiểm tra nguồn |
| Commit SHA | SHA Git đầy đủ | Trỏ đến một commit cụ thể trong lịch sử Git | Ghim GitHub Action, reusable workflow và source Git |
| Content digest | `sha256:...` | Định danh nội dung theo hash | Ghim container image, binary hoặc artifact |
| Checksum đã xác minh | SHA-256 của file tải về | Phát hiện file khác với giá trị mong đợi | Xác minh binary/tool tải từ nguồn chính thức |

Với GitHub Actions, ghim action vào commit SHA đầy đủ giúp cố định mã được gọi. Comment phiên bản có thể giúp con người đọc, nhưng comment không kiểm soát nội dung thực thi. Với OCI image, dùng digest `@sha256:...` để chọn chính xác một nội dung. Với package, dùng lockfile và integrity hash do package manager hỗ trợ.

Ghim không đồng nghĩa với tin cậy. Một SHA hoặc digest có thể cố định một phiên bản độc hại. Trước khi pin, vẫn cần xác minh chủ sở hữu, nguồn phát hành, chữ ký/provenance và quyền mà thành phần sẽ nhận.

## 3. Lập danh mục mọi đầu vào ảnh hưởng đến build

Bắt đầu bằng cách lập inventory từ workflow đến artifact cuối. Đừng chỉ nhìn các dòng `uses:` hoặc `FROM`; hãy lần theo những gì được tải, cài đặt hoặc thực thi ở mỗi bước.

| Nhóm đầu vào | Ví dụ cần ghi nhận | Cách cố định |
|---|---|---|
| CI action và reusable workflow | Repository nguồn, commit SHA, workflow revision | SHA đầy đủ đã review |
| Runner/host image | Hệ điều hành, image version, kiến trúc, runner version | Image ID/version được quản lý; ghi nhận runtime thực tế |
| Container image | Registry, repository, platform, digest | OCI digest; kiểm tra chữ ký/provenance |
| Compiler và SDK | Phiên bản, bản build, checksum | Phiên bản chính xác và nguồn tải xác minh |
| Package manager | npm, pip, Maven, Gradle, NuGet, Go | Pin tool version; bật chế độ lock/frozen |
| Dependency | Package trực tiếp và bắc cầu, registry, integrity | Lockfile, hash/chữ ký và registry được phép |
| Hệ điều hành package | Repository, snapshot, package version | Snapshot repository và phiên bản cụ thể |
| Script/binary ngoài | URL, release version, checksum, signer | URL phiên bản cố định, checksum/chữ ký |
| Repository phụ | URL, ref, commit, submodule SHA | Commit SHA và owner/source được xác minh |
| Build configuration | Flags, environment, locale, timezone, build args | Lưu cấu hình và loại bỏ giá trị không xác định |
| Cache | Namespace, key, nguồn tạo, digest nếu có | Phân vùng theo trust domain và xác minh nội dung |

Inventory nên gắn với một build cụ thể, không chỉ là tài liệu tĩnh. Khi đầu vào thay đổi, có thể so sánh bản build trước/sau và xác định chính xác yếu tố nào tạo ra khác biệt.

## 4. Ghim CI action, reusable workflow và công cụ

### GitHub Actions và reusable workflow

Action là mã thực thi trong job và có thể sử dụng quyền, secret, filesystem và network mà job được cấp. Dùng commit SHA đầy đủ thay vì chỉ dùng tag.

Ví dụ:

```yaml
steps:
  - uses: actions/checkout@<40_HEX_COMMIT_SHA>
  - uses: actions/setup-node@<40_HEX_COMMIT_SHA>
    with:
      node-version-file: .nvmrc
```

`<40_HEX_COMMIT_SHA>` là placeholder, cần thay bằng SHA đã xác minh từ repository chính thức. Comment phiên bản có thể giúp review, nhưng khi nâng cấp phải review SHA mới, changelog, dependency và quyền action yêu cầu. Reusable workflow cũng cần ghim vào SHA; ghi nhận revision của cả caller và workflow được gọi.

Có thể dùng policy ở cấp organization/enterprise để giới hạn action được phép, ví dụ chỉ cho action nội bộ hoặc action được pin theo SHA. Allowlist cần được duy trì và review định kỳ; một action nằm trong allowlist vẫn cần được cập nhật khi có advisory hoặc thay đổi publisher.

### Compiler, SDK và build tool

Không cài compiler theo `latest` trong job phát hành. Dùng phiên bản cụ thể trong manifest hoặc file version, xác minh nguồn tải và checksum. Nếu công cụ được tải từ GitHub Releases hoặc trang nhà phát hành, xác minh chữ ký/checksum theo hướng dẫn chính thức. Ghi phiên bản và digest của binary vào build metadata.

Nếu một installer tự tải phiên bản mới nhất hoặc tự cập nhật tool khi chạy, hãy kiểm tra khả năng khóa phiên bản. Nếu không thể khóa, nên đóng gói tool trong image build đã pin digest hoặc dùng mirror nội bộ có quy trình phê duyệt.

## 5. Ghim container image và image nền

Container image là tập hợp nhiều lớp filesystem và metadata. Tag như `node:22`, `python:3.12-slim` hoặc `latest` có thể trỏ đến image mới khi publisher cập nhật. Dùng digest để bảo đảm cùng một nội dung được lấy ở các lần build.

Trong Dockerfile:

```dockerfile
# Placeholder digest: replace with the verified digest for the intended platform/manifest.
FROM node:22.11.0-bookworm-slim@sha256:<64_HEX_DIGEST>

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
```

Một số điểm cần kiểm tra:

- Xác minh registry và repository image đúng chủ sở hữu.
- Ghim digest thay cho tag mutable. Với multi-architecture image, xác định digest của manifest list hoặc image manifest phù hợp với nền tảng mà builder sẽ dùng.
- Kiểm tra chữ ký và provenance nếu nhà phát hành cung cấp; xác minh danh tính signer theo chính sách tin cậy.
- Ghi lại digest image nền, platform, image cuối và builder.
- Nếu Dockerfile có nhiều lệnh `FROM`, ghim từng image nền.
- Kiểm tra image được dùng trong `jobs.<job>.container`, service container, scanner image và build tool image; không chỉ kiểm tra Dockerfile của ứng dụng.

`--pull` có thể lấy nội dung mới nhất của một tag mutable; với tham chiếu digest, nội dung vẫn được xác định bởi digest. Dù vậy, cần xác minh digest trước khi build. Không dựa vào cache cục bộ để chứng minh image đúng nguồn.

## 6. Khóa dependency và package manager

Lockfile biến kết quả resolve dependency thành đầu vào có thể kiểm tra. Nhưng lockfile chỉ hữu ích nếu pipeline thật sự sử dụng chế độ cài đặt tôn trọng lockfile và xác minh nội dung.

Ví dụ theo hệ sinh thái:

| Hệ sinh thái | Tệp/biện pháp | Cách cài đặt có kiểm soát |
|---|---|---|
| npm | `package-lock.json` | `npm ci`; không resolve lại bằng `npm install` trong job build phát hành |
| pnpm | `pnpm-lock.yaml` | `pnpm install --frozen-lockfile` |
| Yarn | `yarn.lock` | Dùng chế độ immutable/frozen phù hợp phiên bản Yarn |
| Python | Lockfile có version và hash | `pip install --require-hashes -r requirements.lock` |
| Go | `go.mod`, `go.sum` | Giữ checksum và dùng chế độ module có xác minh |
| Maven/Gradle | Dependency lock/verification metadata | Bật dependency locking và checksum/signature verification phù hợp |
| NuGet | `packages.lock.json` | Bật locked mode khi restore |

Ngoài lockfile, kiểm soát nguồn package:

- Chỉ dùng registry đã được tổ chức phê duyệt hoặc mirror nội bộ.
- Tách namespace package nội bộ khỏi public registry để giảm dependency confusion.
- Xác minh integrity hash và chữ ký nếu hệ sinh thái hỗ trợ.
- Không để build script sửa lockfile rồi tiếp tục như thể đầu vào đã được review.
- Theo dõi dependency bắc cầu và script cài đặt có thể thực thi mã.
- Ghi lại registry, phiên bản và checksum package trong SBOM hoặc metadata build.

Lockfile có thể chứa URL tải package; review các URL này để tránh một dependency được resolve từ nguồn ngoài dự kiến. Khi chuyển registry hoặc mirror, kiểm tra rằng package và checksum vẫn khớp với nguồn đã phê duyệt.

## 7. Ghim package hệ điều hành và repository

Lệnh cài đặt như `apt-get install curl`, `apk add git` hoặc `yum install openssl` có thể lấy phiên bản khác nhau theo thời điểm vì repository được cập nhật. Chỉ ghim tên package hoặc version trong lệnh có thể chưa đủ nếu repository đã thay đổi hoặc phiên bản bị loại bỏ.

Để giảm biến động:

- Dùng repository snapshot hoặc mirror nội bộ có lịch sử bất biến.
- Ghim phiên bản package chính xác và ghi nhận kiến trúc, distribution release.
- Xác minh metadata repository và chữ ký package theo cơ chế của hệ điều hành.
- Quản lý danh sách package trong manifest/image build thay vì cài tùy tiện trong job.
- Cập nhật snapshot theo quy trình có review, scan và kiểm thử.
- Ghi nhận digest của image hệ điều hành cuối cùng.

Ví dụ, image build có thể pin digest của base image nhưng vẫn chạy `apt-get update` từ repository mutable. Khi đó, image cuối có thể khác dù `FROM` không đổi. Với build yêu cầu tái lập cao, dùng snapshot repository hoặc image toolchain đã chứa sẵn các package cần thiết và được phát hành theo quy trình có kiểm chứng.

## 8. Kiểm soát script tải ngoài, Git ref và dữ liệu mạng

Một số bước build tải script hoặc binary ngay khi chạy. URL ổn định không có nghĩa nội dung ổn định.

Tránh các mẫu như:

- `curl https://example/install.sh | bash` khi URL trỏ tới nội dung có thể thay đổi.
- `git clone` theo branch mặc định hoặc `git checkout main`.
- Tải `tool-latest-linux-amd64` mà không xác minh digest/chữ ký.
- Dùng manifest từ URL không pin để quyết định dependency.
- Gọi API ngoài để lấy phiên bản mới nhất trong lúc build mà không ghi nhận kết quả.

Thay vào đó:

1. Dùng URL phát hành có version cụ thể hoặc commit/tag đã resolve.
2. Tải file trước, kiểm tra checksum/chữ ký, rồi mới thực thi.
3. Ghim repository phụ vào commit SHA và xác minh owner/source.
4. Dùng mirror nội bộ hoặc artifact store có kiểm soát nếu nguồn ngoài không ổn định.
5. Ghi nhận URL, version, digest và thời điểm lấy dữ liệu.
6. Hạn chế network egress để build chỉ truy cập các endpoint đã được phê duyệt.

Ví dụ xác minh binary bằng SHA-256 trên Linux:

```bash
set -euo pipefail

curl --fail --location --output tool.tar.gz \
  "https://downloads.example.invalid/tool/1.8.2/tool-linux-amd64.tar.gz"

printf '%s  %s\n' "$EXPECTED_SHA256" tool.tar.gz | sha256sum --check
tar -xzf tool.tar.gz
```

Tên miền `.invalid` và biến `EXPECTED_SHA256` chỉ là chỗ giữ chỗ minh họa. Trong thực tế, URL phải đến từ nguồn chính thức và giá trị checksum phải được lấy/xác minh qua kênh tin cậy độc lập. Nếu checksum được tải cùng một lúc từ cùng một nguồn đã bị chiếm, phép so khớp không đủ để xác minh publisher.

## 9. Giảm các nguồn không xác định và không tái lập

Ngay cả khi mọi phiên bản đã được pin, build vẫn có thể thay đổi do đầu vào ngầm định:

- Timestamp hiện tại được ghi vào binary hoặc archive.
- Thứ tự file, locale, timezone hoặc encoding khác nhau.
- Random seed, đường dẫn tuyệt đối của workspace hoặc hostname runner.
- Build script gọi dịch vụ mạng để lấy dữ liệu tại thời điểm chạy.
- Compiler/plugin tự cập nhật hoặc tải thành phần khi build.
- Cache chứa kết quả từ lần chạy khác hoặc trust domain khác.
- Biến môi trường và build flags không được ghi nhận.
- Runner image hoặc kernel thay đổi ngoài kiểm soát.

Để tăng khả năng tái lập:

- Chuẩn hóa locale, timezone và biến môi trường có ảnh hưởng đến output.
- Dùng `SOURCE_DATE_EPOCH` hoặc cơ chế tương đương nếu công cụ hỗ trợ.
- Cố định random seed khi quy trình build cho phép.
- Tách bước resolve dependency khỏi bước build và lưu lại manifest đầu vào.
- Hạn chế truy cập mạng trong bước build sau khi đã tải đủ dependency.
- Chỉ dùng cache được phân vùng theo trust domain và key chứa đầy đủ đầu vào.
- Ghi nhận runner image/version, toolchain, build flags và cấu hình.
- So sánh digest của các lần build độc lập khi yêu cầu reproducible build ở mức cao.

Không phải mọi dự án đều có thể tạo bit-for-bit reproducible build ngay lập tức. Khi chưa đạt được, vẫn cần ghi nhận đầy đủ đầu vào, xác minh nguồn, pin phiên bản và provenance để có thể giải thích sự khác biệt.

## 10. Ví dụ workflow kết hợp pin action, toolchain và base image

Ví dụ dưới đây minh họa workflow kiểm tra và build image. Action checkout/build được ghim bằng placeholder SHA đầy đủ; base image được pin digest trong Dockerfile. Thay các placeholder bằng giá trị đã xác minh trước khi áp dụng.

```yaml
name: verified-build

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - name: Checkout event commit
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - name: Set up pinned Node.js
        uses: actions/setup-node@<40_HEX_COMMIT_SHA>
        with:
          node-version-file: .nvmrc
          cache: npm

      - name: Install locked dependencies
        run: npm ci

      - name: Test
        run: npm test

      - name: Build container image
        run: docker build --pull --tag local/app:${{ github.sha }} .

      - name: Record build inputs
        run: |
          node --version
          npm --version
          docker version
          git rev-parse HEAD
```

Các điểm cần hiểu:

1. `actions/checkout` và `actions/setup-node` cần được ghim vào SHA đã review. Placeholder SHA không phải giá trị dùng trực tiếp.
2. `.nvmrc` phải chứa phiên bản Node chính xác, không phải `node`, `lts/*` hoặc dải phiên bản. Cần pin hoặc ghi nhận phiên bản package manager nếu phiên bản đó ảnh hưởng kết quả.
3. `npm ci` cài theo `package-lock.json`; pipeline nên review lockfile và kiểm tra integrity.
4. `runs-on: ubuntu-24.04` cố định major/minor image label ở mức hệ điều hành, nhưng hosted runner image vẫn được cập nhật. Ghi nhận image version thực tế trong log; nếu yêu cầu tái lập nghiêm ngặt, dùng runner image do tổ chức quản lý với digest/version bất biến và quy trình cập nhật riêng.
5. Dockerfile cần pin tất cả `FROM` bằng digest. `docker build --pull` không làm digest thành mutable; digest vẫn định danh nội dung cụ thể.
6. `docker version`, toolchain version và source SHA được ghi lại để hỗ trợ đối chiếu. Trong hệ thống thực tế, lưu chúng cùng artifact metadata/provenance và digest image cuối.
7. Ví dụ chưa tự tạo chữ ký hoặc attestation. Bước phát hành cần bổ sung việc tạo và xác minh provenance theo chính sách của tổ chức.

## 11. Quy trình cập nhật pin an toàn

Pinning không có nghĩa giữ một phiên bản mãi mãi. Phiên bản cũ có thể chứa CVE, bị ngừng hỗ trợ hoặc bị thu hồi. Cần quy trình cập nhật định kỳ và khẩn cấp:

1. Theo dõi advisory của action, compiler, image, package, OS repository và nhà phát hành.
2. Xác định nơi dùng phiên bản/digest bị ảnh hưởng bằng inventory và SBOM.
3. Kiểm tra release mới: owner, nguồn phát hành, changelog, chữ ký, provenance và dependency.
4. Cập nhật pin/lockfile trong pull request riêng; review mọi thay đổi quyền hoặc script.
5. Chạy test, SAST/SCA, kiểm tra license, image scan và build verification.
6. So sánh digest/provenance với chính sách; phê duyệt rồi mới đưa pin mới vào branch bảo vệ.
7. Thu hồi hoặc block phiên bản cũ khi có bằng chứng bị xâm nhập; đánh giá lại artifact đã tạo bằng phiên bản đó.
8. Ghi lại người phê duyệt, thời điểm, lý do và bằng chứng xác minh.

Với thành phần có quyền cao như action deploy, plugin CI hoặc signing tool, nên yêu cầu review sâu hơn và có allowlist riêng. Có thể dùng Dependabot hoặc công cụ tương tự để tạo đề xuất cập nhật, nhưng không nên tự động chấp nhận pin mới mà không xác minh nguồn và quyền.

## 12. Liên kết pin với provenance, SBOM và security gate

Một bản build có thể kiểm toán cần ghi được không chỉ source commit mà cả đầu vào công cụ và môi trường. Metadata/provenance nên có:

- Source repository, ref và commit SHA.
- Workflow file/revision, run ID và builder identity.
- Action/reusable workflow commit SHA.
- Runner OS/image version, architecture và runner group.
- Container base image digest và platform.
- Compiler, SDK, package manager và tool version.
- Lockfile hash, registry và dependency/SBOM.
- Package OS snapshot hoặc image digest.
- Script/binary ngoài cùng checksum/chữ ký.
- Build flags, environment và các đầu vào không mặc định.
- Artifact digest, chữ ký/attestation và kết quả security gate.

Security gate có thể từ chối build nếu action không pin SHA, image không có digest, lockfile không ở chế độ frozen, binary ngoài thiếu checksum/chữ ký, registry không nằm trong allowlist hoặc provenance không ghi nhận các đầu vào bắt buộc. Gate cũng cần kiểm tra artifact cuối đúng là artifact đã được scan và test.

SBOM mô tả thành phần có trong sản phẩm, còn provenance mô tả cách sản phẩm được tạo. Hai loại bằng chứng bổ sung cho nhau: SBOM giúp tìm package bị ảnh hưởng; provenance giúp xác định builder, workflow và đầu vào tạo ra artifact đó.

## 13. Checklist review đầu vào build

- **Actions:** Action/reusable workflow đã pin SHA đầy đủ và nguồn owner đã xác minh?
- **Tools:** Compiler, SDK, package manager và plugin có version chính xác, nguồn tải và checksum/chữ ký?
- **Images:** Mọi image nền, service container và scanner image đã pin digest?
- **Dependencies:** Lockfile có đầy đủ, chế độ cài đặt frozen/locked và integrity verification?
- **OS packages:** Repository/snapshot và phiên bản package có thể tái lập?
- **External scripts:** URL version cố định, checksum/chữ ký được xác minh trước khi thực thi?
- **Git sources:** Repository phụ/submodule dùng commit SHA và owner đã phê duyệt?
- **Runner:** Image version/architecture thực tế được ghi nhận; runner có thể được tái tạo và cập nhật có kiểm soát?
- **Mutable inputs:** Có `latest`, branch, tag mutable, version range hoặc API runtime nào chưa được kiểm soát?
- **Cache:** Namespace và key có gắn với đầy đủ đầu vào và trust domain?
- **Reproducibility:** Timestamp, locale, timezone, random seed và network input có được kiểm soát?
- **Provenance:** Tool, image, dependency, source và artifact digest có được liên kết trong bằng chứng build?
- **Updates:** Có người chịu trách nhiệm theo dõi advisory và cập nhật pin đúng hạn?

Một đầu vào không xác định được nguồn hoặc không thể xác minh tính toàn vẹn cần bị chặn khỏi build phát hành. Ngoại lệ phải có owner, lý do, phạm vi, biện pháp bù trừ và thời hạn đánh giá lại.

## Kết luận

Ghim công cụ, image nền và đầu vào giúp mỗi lần build sử dụng cùng một tập thành phần đã được review. Hãy dùng commit SHA cho action và Git source, digest cho image, lockfile cho dependency, checksum/chữ ký cho binary và snapshot cho repository hệ điều hành. Kết hợp inventory, provenance, SBOM, security gate và quy trình cập nhật có kiểm soát để vừa giữ được tính tái lập vừa xử lý kịp thời lỗ hổng mới. Một bản build chỉ có thể được kiểm chứng khi tổ chức biết rõ cả source lẫn toàn bộ đầu vào đã tham gia tạo ra artifact.
