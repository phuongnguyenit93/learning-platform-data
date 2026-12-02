# Cài dependency tái lập từ lockfile và cache có kiểm soát

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vai trò của lockfile trong Backstage monorepo dùng Yarn workspaces.
- Đồng bộ Node.js và Yarn giữa máy phát triển, CI và môi trường build image.
- Phân biệt cài dependency có thể cập nhật lockfile với cài dependency bất biến trong CI.
- Dùng Yarn --immutable để phát hiện manifest và lockfile không đồng bộ.
- Cấu hình cache package manager dựa trên hệ điều hành, toolchain và lockfile.
- Phân biệt package cache, node_modules, Zero-Installs và build artifact.
- Bảo vệ cache trước cache poisoning và rò rỉ secret từ pull request không tin cậy.
- Thiết kế pipeline CI cho DEVOPS_BACKSTAGE có install tái lập, lint, type-check, test và build.
- Xử lý lỗi lockfile, checksum, registry, native dependency và cache stale.

## 1. Vì sao dependency installation cần tái lập?

DEVOPS_BACKSTAGE là một portal Backstage gồm frontend app, backend app và các plugin/library nội bộ. Các package có thể chia sẻ dependency qua Yarn workspaces. Khi thêm plugin, nâng cấp Backstage hoặc thay đổi package, cây dependency có thể thay đổi theo.

Nếu mỗi lần build CI giải quyết dependency từ các version range mà không khóa kết quả, cùng một commit có thể cài các phiên bản khác nhau ở những thời điểm khác nhau. Hệ quả có thể là:

- Build chạy ở máy lập trình viên nhưng thất bại trên CI.
- Một dependency bắc cầu thay đổi làm phát sinh lỗi TypeScript hoặc runtime.
- Plugin dùng hai phiên bản không tương thích của cùng thư viện.
- Docker image được build với dependency khác với bộ dependency đã qua kiểm thử.
- Lỗi chỉ xuất hiện sau khi package registry cập nhật metadata hoặc một version mới được publish.

Quy trình tái lập phải khóa được ít nhất ba yếu tố:

1. **Dependency graph:** package manifest và lockfile xác định phiên bản package được chọn.
2. **Toolchain:** Node.js, Yarn, OS và kiến trúc runner nhất quán.
3. **Install behavior:** CI cài theo lockfile, kiểm tra checksum và không tự sửa dependency graph.

Cache chỉ giúp giảm thời gian tải package. Cache không phải nguồn sự thật về dependency graph; lockfile và cấu hình package manager mới là cơ sở để tái tạo môi trường.

## 2. Cấu trúc dependency trong Backstage monorepo

### 2.1. Root package và workspace packages

Backstage app được tổ chức theo Yarn workspaces. Một cấu trúc đơn giản:

```text
backstage/
├── package.json
├── yarn.lock
├── .yarnrc.yml
├── .nvmrc
├── backstage.json
├── packages/
│   ├── app/
│   │   └── package.json
│   └── backend/
│       └── package.json
└── plugins/
    ├── runbooks/
    │   └── package.json
    └── runbooks-backend/
        └── package.json
```

Mỗi workspace có package.json riêng để khai báo dependency trực tiếp của package đó. Root package.json quản lý workspace và các công cụ dùng chung ở cấp repository. Backstage docs khuyến nghị cài dependency vào đúng workspace sử dụng nó; không đưa mọi thư viện vào root package chỉ vì Yarn có thể hoist dependency.

Ví dụ root package:

```json
{
  "private": true,
  "packageManager": "yarn@4.4.1",
  "workspaces": {
    "packages": [
      "packages/*",
      "plugins/*"
    ]
  }
}
```

Ví dụ package frontend:

```json
{
  "name": "@internal/plugin-runbooks",
  "version": "0.1.0",
  "backstage": {
    "role": "frontend-plugin"
  },
  "dependencies": {
    "@backstage/core-plugin-api": "backstage:^",
    "react": "^19.0.0"
  }
}
```

Đây là ví dụ minh họa cấu trúc. Giữ đúng phiên bản và range theo release Backstage đang sử dụng. Nếu repository chưa cài Backstage Yarn plugin, package có thể dùng version range thông thường thay cho backstage:^.

### 2.2. Vai trò của yarn.lock

Root yarn.lock ghi lại resolution đã được Yarn chọn cho toàn bộ dependency graph của workspace. File có thể chứa:

- Phiên bản package đã resolve.
- Registry hoặc source dùng để tải package.
- Integrity/checksum metadata do package manager ghi nhận.
- Quan hệ giữa dependency descriptor và package locator.
- Thông tin resolution của dependency bắc cầu.

Trong monorepo Backstage, thông thường chỉ có một lockfile tại root. Không tạo lockfile riêng cho từng plugin/workspace nếu toàn repository đang dùng một Yarn workspace.

Commit yarn.lock cùng thay đổi package.json. Khi manifest thay đổi nhưng lockfile không được cập nhật, CI phải phát hiện sai lệch và dừng build.

### 2.3. Lockfile không thay thế package manifest

Package manifest khai báo dependency trực tiếp mà code cần. Lockfile ghi kết quả resolve cụ thể của cả cây dependency.

Ví dụ, nếu Runbooks plugin import package zod nhưng chỉ package khác đang khai báo zod, plugin có thể tình cờ build được nhờ hoisting. Điều đó tạo dependency ngầm và có thể hỏng khi cây dependency thay đổi.

Quy tắc:

- Khai báo dependency trực tiếp trong workspace thực sự import package đó.
- Dùng workspace: cho dependency nội bộ khi phù hợp.
- Không dựa vào package bắc cầu hoặc hoisting như một API công khai.
- Sau khi thay đổi manifest, chạy Yarn để cập nhật lockfile rồi review cả hai file.

### 2.4. Một repository chỉ nên có một package manager chính

Backstage hiện dùng Yarn workspaces. Tránh trộn các lockfile yarn.lock, package-lock.json và pnpm-lock.yaml cho cùng một project. Nhiều lockfile có thể khiến máy phát triển và CI chọn package manager khác nhau.

Nếu tổ chức chủ động chuyển package manager, cần thực hiện migration có kiểm soát, kiểm tra hỗ trợ của Backstage CLI và các tooling plugin, sau đó chỉ giữ lockfile chính thức được chọn. Không để từng pipeline tự chọn package manager theo runner.

## 3. Đồng bộ Node.js và Yarn giữa các môi trường

### 3.1. Pin Node.js

Backstage cần một phiên bản Node.js nằm trong phạm vi hỗ trợ của release đang sử dụng. Hướng dẫn cài đặt Backstage hiện đề xuất các dòng Node 24 hoặc 26; kiểm tra lại yêu cầu của release và plugin trước khi chọn.

Nên lưu phiên bản Node trong file như .nvmrc hoặc .node-version để máy lập trình viên và CI đọc cùng một giá trị:

```text
24.12.0
```

Ví dụ này minh họa cách pin một patch version. Thay bằng patch version mà dự án đã kiểm thử. Có thể đồng thời khai báo engines.node trong root package.json để công cụ cảnh báo môi trường không tương thích:

```json
{
  "engines": {
    "node": ">=24.0.0 <25.0.0"
  }
}
```

Range trong engines cần khớp chính sách hỗ trợ của repository. File version pin quyết định phiên bản thực tế trong CI; engines là ràng buộc tương thích cho công cụ và người dùng.

### 3.2. Pin Yarn bằng packageManager và Corepack

Root package.json nên có trường packageManager với phiên bản Yarn chính xác:

```json
{
  "private": true,
  "packageManager": "yarn@4.4.1"
}
```

Corepack đọc trường packageManager để chọn đúng Yarn version. Trên máy phát triển và CI:

```bash
corepack enable
yarn --version
```

Lệnh yarn --version phải trả đúng phiên bản đã pin trong package.json. Nếu khác, kiểm tra Corepack shim, PATH và packageManager field trước khi cài dependency.

Không dùng lệnh cài Yarn global với version không cố định trên từng runner. Một thay đổi ngầm của Yarn có thể làm thay đổi behavior resolution, lockfile format hoặc cache format.

### 3.3. Đồng bộ toolchain trong Docker build

Dockerfile nên dùng cùng Node major/minor hoặc patch version mà CI đã kiểm tra. Nếu CI build bằng Node 24 nhưng Docker image lại dùng Node 22, native dependency hoặc engine constraint có thể tạo kết quả khác.

Ví dụ:

```dockerfile
FROM node:24.12.0-bookworm-slim

WORKDIR /app

COPY package.json yarn.lock .yarnrc.yml backstage.json ./
COPY packages/app/package.json packages/app/package.json
COPY packages/backend/package.json packages/backend/package.json
COPY plugins/runbooks/package.json plugins/runbooks/package.json
COPY plugins/runbooks-backend/package.json plugins/runbooks-backend/package.json
COPY .yarn ./.yarn

RUN corepack enable \
    && yarn --version \
    && yarn install --immutable

COPY . .
RUN yarn build:all
```

Dockerfile thực tế của Backstage có thể cần build context và thứ tự copy workspace manifests khác nhau để tận dụng layer cache. Ví dụ trên chỉ minh họa việc pin Node và cài theo lockfile; hãy giữ cấu trúc Dockerfile đã được scaffold của repository.
Liệt kê tất cả workspace manifest cần thiết trước bước install; thêm các package khác khi monorepo mở rộng. .dockerignore nên loại node_modules, .git và output build khỏi context để tránh copy dependency tree từ máy developer vào image.

### 3.4. Không nâng cấp toolchain ngẫu nhiên trong pipeline

Một pipeline tái lập không nên dùng:

- node-version: latest.
- yarn set version stable trong mỗi lần chạy CI.
- Lệnh yarn upgrade hoặc yarn up tự động trong bước install.
- Script tải package manager từ URL không pin version/checksum.

Nâng cấp Node, Yarn hoặc Backstage release là một thay đổi có chủ đích: cập nhật pin, tạo lockfile mới, chạy CI và review kết quả.

## 4. Cài dependency theo lockfile

### 4.1. Developer install và CI install khác nhau

Trong lúc phát triển, khi thay đổi dependency, chạy yarn install để Yarn resolve package và cập nhật lockfile nếu cần. Review diff của package.json và yarn.lock trước khi commit.

Trong CI, không cho phép install tự sửa lockfile. Với Yarn Berry (Yarn 2 trở lên), dùng:

```bash
yarn install --immutable
```

--immutable khiến Yarn thoát với lỗi nếu thao tác install cần thay đổi lockfile hoặc file được khai báo trong immutablePatterns. Đây là chế độ phù hợp để xác nhận commit đã chứa dependency resolution đầy đủ.

Yarn bật immutable mặc định khi phát hiện CI trong các phiên bản hiện hành, nhưng vẫn nên ghi tường minh trong pipeline để reviewer hiểu hợp đồng cài dependency.

### 4.2. Yarn Classic và Yarn Berry

| Phiên bản | Lệnh CI | Ý nghĩa |
| --- | --- | --- |
| Yarn 1 (Classic) | yarn install --frozen-lockfile | Không cập nhật yarn.lock; lỗi nếu lockfile không đáp ứng manifest. |
| Yarn 2+ (Berry) | yarn install --immutable | Không cho thay đổi lockfile hoặc immutable patterns. |

Backstage hiện dùng Yarn 4 trong hướng dẫn cài đặt. Dùng --immutable cho Yarn Berry. --frozen-lockfile vẫn là alias tương thích ngược trong Yarn hiện đại nhưng được đánh dấu deprecated; không dùng alias này cho dự án mới nếu đang ở Yarn Berry.

### 4.3. Cập nhật lockfile có chủ đích

Khi thêm dependency:

```bash
yarn workspace @internal/plugin-runbooks add zod
```

Khi xóa dependency:

```bash
yarn workspace @internal/plugin-runbooks remove zod
```

Sau đó:

```bash
git diff -- package.json plugins/runbooks/package.json yarn.lock
yarn install --immutable
```

Lệnh add/remove sẽ thay đổi manifest và lockfile trong workspace phù hợp. Lệnh immutable cuối cùng xác nhận repository có thể cài lại từ trạng thái đã ghi nhận.

### 4.4. Không sửa lockfile bằng tay

Không chỉnh phiên bản hoặc checksum trực tiếp trong yarn.lock để “làm CI xanh”. Hãy sửa manifest hoặc resolution theo ý định, chạy Yarn bằng đúng version đã pin và review diff được tạo ra.

Nếu cần kiểm soát phiên bản dependency bắc cầu, dùng cơ chế resolution của Yarn hoặc quy trình nâng cấp Backstage phù hợp. Với Backstage Yarn plugin, các dependency @backstage có thể dùng backstage:^ dựa trên backstage.json; giữ backstage.json trong CI và Docker build context.

### 4.5. Kiểm tra Backstage patches và resolution

Nếu repository dùng Yarn patch protocol hoặc Backstage Yarn plugin, cần kiểm tra patch declaration, file patch và lockfile cùng nhau. Backstage CLI có lệnh:

```bash
yarn backstage-cli pm verify-patches
```

Lệnh này kiểm tra patch reference, local patch file và alignment của patched Backstage package với release được chọn trong backstage.json. Chạy cùng yarn install --immutable để kiểm tra cả lockfile lẫn patch metadata.
Lệnh chỉ có sẵn khi repository đã cài Backstage Yarn package-manager module tương ứng; nếu chưa có module, bỏ bước này hoặc thêm module theo quy trình tooling của repository.

## 5. Cache dependency có kiểm soát

### 5.1. Cache dùng để làm gì?

Yarn tải package archive và lưu vào cache folder. Những lần cài tiếp theo có thể tái sử dụng archive đã tải thay vì gọi registry lại.

Cache giúp:

- Giảm thời gian tải dependency.
- Giảm số request tới public/private registry.
- Giảm tải mạng và chi phí CI.
- Giúp pipeline ổn định hơn khi registry chậm nhưng cache còn đầy đủ.

Cache không đảm bảo build tái lập. Nếu lockfile, Node, Yarn hoặc OS thay đổi mà cache key không phản ánh thay đổi đó, pipeline có thể khôi phục dữ liệu không phù hợp. Cài đặt vẫn phải chạy bằng lockfile và xác minh integrity.

### 5.2. Phân biệt các loại dữ liệu

| Dữ liệu | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Package manager cache | Yarn global cache, thư mục chứa package archive. | Có thể cache giữa các lần chạy CI. |
| Installed dependency tree | node_modules hoặc PnP state. | Thường tạo lại bằng immutable install; chỉ cache nếu đã thiết kế key và kiểm tra tương thích chặt. |
| Zero-Installs cache | .yarn/cache và PnP metadata được commit. | Version control và kiểm tra immutable-cache/check-cache. |
| Build output | Bundle frontend/backend, Docker image. | Dùng artifact hoặc image registry, không coi là package cache. |
| Secret/config runtime | npm token, private key, .env. | Không cache; cung cấp qua secret manager/runtime. |

Không dùng cache để chuyển build output giữa job nếu cần artifact có provenance và retention rõ ràng. Dùng artifact cho sản phẩm của job; cache cho dữ liệu có thể tạo lại.

### 5.3. Cache Yarn global cache bằng setup-node

GitHub Actions setup-node hỗ trợ cache package manager data cho Yarn. Ví dụ:

```yaml
- uses: actions/setup-node@v7
  with:
    node-version-file: .nvmrc
    cache: yarn
    cache-dependency-path: |
      yarn.lock
      package.json
      .yarnrc.yml
      backstage.json
```

Với Backstage workspace dùng một lockfile root, cache-dependency-path nên trỏ tới lockfile đó. Có thể thêm file cấu hình Yarn, root manifest, Backstage release metadata và patch file nếu những file này ảnh hưởng cache/install behavior.

setup-node cache global package manager data, không cache node_modules. Khi cache miss, Yarn vẫn cài dependency bình thường từ registry; lần chạy chỉ chậm hơn.

Backstage create-app CI workflow được mô tả trong tài liệu hiện hành có thể thêm một cache step riêng cho node_modules bên cạnh global Yarn cache. Đây là lựa chọn của workflow template, không phải hành vi của setup-node built-in cache. Nếu giữ cache node_modules, cần key riêng theo OS, architecture, Node ABI/version, Yarn version và lockfile; vẫn chạy immutable install và kiểm tra cache miss/corruption. Với DEVOPS_BACKSTAGE, chỉ bật cache này sau khi đo được lợi ích thực tế.

### 5.4. Cache key cần phản ánh toolchain và dependency graph

Nếu tự cấu hình cache bằng actions/cache, key nên chứa ít nhất:

- Hệ điều hành và kiến trúc runner.
- Node.js version hoặc ABI nếu cache dữ liệu phụ thuộc Node.
- Yarn version.
- Hash của yarn.lock.
- Các file cấu hình ảnh hưởng resolution/cache như .yarnrc.yml và patch file.

Ví dụ key minh họa:

```yaml
key: yarn-${{ runner.os }}-${{ runner.arch }}-node-${{ matrix.node }}-yarn-${{ env.YARN_VERSION }}-${{ hashFiles('yarn.lock', '.yarnrc.yml', '.yarn/patches/**') }}
```

Trong GitHub Actions, các placeholder tương ứng với runner context, Node/Yarn version và hashFiles của lockfile/config. Key chính xác sẽ tạo cache mới khi dependency graph hoặc toolchain thay đổi. Nếu có restore key dạng prefix, chỉ dùng nó để khôi phục package archive có thể xác minh lại; không dùng prefix rộng để khôi phục installed tree hoặc native binary giữa môi trường khác nhau.

### 5.5. Có nên cache node_modules?

Cache node_modules có thể giảm thời gian link/build, nhưng đi kèm rủi ro:

- Native addon có thể phụ thuộc OS, architecture, libc và Node ABI.
- Symlink/workspace path có thể khác giữa runner.
- Postinstall/build script có thể tạo file theo môi trường.
- Một cache cũ có thể giữ dependency tree không khớp manifest.
- Cache chứa file thực thi và có thể trở thành đường dẫn cache poisoning.

Với pipeline Backstage, ưu tiên cache Yarn package archive và chạy yarn install --immutable để dựng dependency tree. Nếu chọn cache node_modules vì đã đo thấy lợi ích, key phải phân biệt runner/toolchain và phải có bước xác minh install; không dùng cache đó như nguồn sự thật.

### 5.6. Cache hit và cache miss

Cache hit nghĩa là cache key khớp chính xác và dữ liệu được khôi phục. Cache miss nghĩa là không có cache phù hợp; job tải package từ registry rồi có thể lưu cache mới khi job thành công và trigger được phép ghi cache.

Một pipeline đúng phải thành công cả khi cache bị xóa. Không để bước build phụ thuộc vào một cache entry tồn tại lâu dài hoặc một cache được tạo từ branch khác.

### 5.7. Kiểm tra checksum và cache integrity

Yarn Berry ghi checksum cho package cache. Khi cache entry không khớp checksum trong lockfile, cấu hình mặc định checksumBehavior là throw và Yarn báo lỗi. Giữ hành vi này trong CI; không đặt checksumBehavior thành update hoặc ignore để che lỗi integrity.

Các tùy chọn cài đặt:

| Tùy chọn | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| --immutable | Không cho phép thay đổi lockfile hoặc immutable patterns. | CI thông thường. |
| --immutable-cache | Không cho phép thêm hoặc xóa file trong cache folder. | Zero-Installs có cache được commit. |
| --check-cache | Tải lại package và đối chiếu checksum với lockfile và cache hiện có. | Zero-Installs nhận pull request từ bên thứ ba hoặc nguồn không tin cậy. |

Không thêm --immutable-cache một cách máy móc vào pipeline dùng global cache rỗng trên runner mới, vì lần install cần tải package và ghi cache. Với cache ngoài repository, dùng --immutable; để Yarn quản lý package archive theo checksum.

### 5.8. Zero-Installs

Zero-Installs là mô hình commit package cache cùng các file cài đặt cần thiết vào repository để checkout có thể sử dụng dependency mà không cần tải lại ngay. Với Yarn Berry, cấu hình có thể đặt cache trong .yarn/cache và commit các file cache theo chính sách dự án.

Nếu repository chọn Zero-Installs:

- Commit yarn.lock và cache files.
- Giữ cấu hình Yarn nhất quán trong .yarnrc.yml.
- Chạy yarn install --immutable --immutable-cache để kiểm tra lockfile và cache không thay đổi.
- Khi nhận PR từ bên thứ ba, chạy thêm --check-cache để tải lại package và so sánh checksum.
- Review thay đổi trong .yarn/cache như một phần của dependency update.

Zero-Installs thường được dùng cùng Yarn Plug'n'Play và loader metadata như .pnp.cjs. Nếu Backstage repository đang dùng nodeLinker: node-modules, không sao chép cấu hình PnP một cách máy móc hoặc đổi linker chỉ để bật Zero-Installs; kiểm tra compatibility của Backstage CLI, native dependencies và build scripts trước. Zero-Installs không có nghĩa có thể bỏ qua kiểm tra integrity. Package archive được commit vào Git vẫn cần được xác minh.

## 6. Bảo vệ cache và registry credentials

### 6.1. Không bao giờ lưu secret trong cache

Cache của CI có thể được nhiều workflow hoặc branch đọc. Không đưa các nội dung sau vào cache path:

- Access token, npm token, GitHub token hoặc registry password.
- File .env và app-config chứa secret thật.
- Private key, certificate hoặc credential cloud.
- File cấu hình chứa thông tin xác thực đã được resolve.
- Log hoặc artifact có thể vô tình in ra secret.

GitHub cảnh báo mọi workflow có quyền đọc cache có thể trích xuất nội dung cache. Vì vậy, cache chỉ nên chứa package archive hoặc dữ liệu có thể công khai trong phạm vi repository.

### 6.2. Cache poisoning và pull request từ fork

Cache poisoning xảy ra khi một workflow có độ tin cậy thấp ghi dữ liệu độc hại vào cache mà workflow có quyền cao hơn khôi phục và thực thi.

Ví dụ:

1. Một pull request từ fork thay đổi package, script hoặc file nằm trong cache path.
2. Workflow không tin cậy được phép ghi cache dùng chung.
3. Một workflow trên nhánh chính khôi phục cache đó.
4. Build script hoặc công cụ cài đặt thực thi file đã bị sửa trong cache.

Các nguyên tắc:

- Không cấp quyền ghi cache cho workflow xử lý mã từ fork.
- Không override cache-mode thành write hoặc write-only cho trigger không tin cậy.
- Duy trì cache default branch bằng workflow push đáng tin cậy.
- Workflow pull request chỉ restore cache nếu chính sách nền tảng cho phép; không cần thiết thì bỏ cache.
- Không dùng pull_request_target để checkout và chạy mã không tin cậy với secret hoặc quyền ghi.
- Dùng permissions tối thiểu, ví dụ contents: read cho job kiểm tra pull request.

GitHub có cơ chế cache access mặc định: trigger có độ tin cậy thấp chỉ được đọc cache thuộc phạm vi default branch. Việc đặt cache-mode có quyền ghi sẽ bỏ qua bảo vệ đó và làm tăng nguy cơ poisoning.

### 6.3. Private package registry

Nếu Backstage dùng package nội bộ từ GitHub Packages hoặc registry riêng, credential chỉ nên được cấp trong job thực sự cần đọc package. Ví dụ, Yarn config có thể tham chiếu token qua environment variable:

```yaml
npmScopes:
  acme:
    npmRegistryServer: "https://npm.pkg.github.com"
    npmAlwaysAuth: true
    npmAuthToken: ${NODE_AUTH_TOKEN}
```

Trong workflow đáng tin cậy, cung cấp NODE_AUTH_TOKEN từ secret store:

```yaml
env:
  NODE_AUTH_TOKEN: ${{ secrets.PACKAGES_READ_TOKEN }}
```

Không commit giá trị token vào .yarnrc.yml. Không cache file đã được ghi credential sau khi environment variable được expand. Nếu PR đến từ fork không có secret, job không được cố lấy secret bằng trigger đặc quyền; hãy thiết kế pipeline để kiểm tra phần không cần private package hoặc chạy phần phụ thuộc registry trong môi trường tin cậy được phê duyệt.

### 6.4. Kiểm soát dependency lifecycle scripts

Yarn install có thể chạy lifecycle/build script của dependency. Những script này có thể thực thi code trong runner và đọc các environment variable mà job được cấp.

Vì vậy:

- Không đưa deployment token hoặc production secret vào job chỉ cài dependency và chạy test.
- Dùng token registry read-only với phạm vi package cần thiết.
- Không chạy code từ PR không tin cậy trong job có credential ghi hoặc deploy.
- Review dependency mới, nguồn package, postinstall script và thay đổi lockfile.
- Với dependency không cần build script, cân nhắc chính sách script approval phù hợp với Yarn version và Backstage tooling; kiểm tra trước ảnh hưởng đến native package.

### 6.5. Cache không phải artifact

| Nhu cầu | Dùng |
| --- | --- |
| Tái sử dụng package archive để giảm thời gian cài | Package manager cache. |
| Chuyển bundle frontend/backend giữa job | Workflow artifact. |
| Lưu Docker image đã build | Container registry. |
| Lưu báo cáo test, coverage hoặc log | Artifact có retention policy. |
| Lưu secret và credential | Secret manager hoặc CI secrets. |

Cache có thể bị eviction và luôn phải tái tạo được. Artifact là đầu ra có chủ đích cần được giữ lại, tải xuống hoặc chuyển sang job khác.

## 7. Xây dựng pipeline GitHub Actions cho Backstage

### 7.1. Trình tự pipeline

Một CI job cho DEVOPS_BACKSTAGE có thể đi theo trình tự:

1. Checkout đúng commit.
2. Cài Node.js theo file pin của repository.
3. Kích hoạt Corepack và xác minh Yarn version.
4. Khôi phục Yarn package cache theo lockfile.
5. Cài dependency bằng --immutable.
6. Chạy lint, type-check, test và kiểm tra deprecated API.
7. Build toàn bộ package.
8. Kiểm tra cấu hình Backstage.
9. Build Docker image ở job hoặc stage phù hợp.

### 7.2. Ví dụ workflow

Ví dụ dưới đây dùng GitHub Actions. Thay Node/Yarn version, action pin và script theo cấu trúc thực tế của repository:

```yaml
name: Backstage CI

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    env:
      CI: "true"
      NODE_OPTIONS: "--max-old-space-size=8192"

    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up Node and Yarn cache
        uses: actions/setup-node@v7
        with:
          node-version-file: .nvmrc
          cache: yarn
          cache-dependency-path: |
            yarn.lock
            package.json
            .yarnrc.yml
            backstage.json

      - name: Enable Corepack
        run: corepack enable

      - name: Verify Yarn version
        run: yarn --version

      - name: Install dependencies
        run: yarn install --immutable

      - name: Lint
        run: yarn backstage-cli repo lint

      - name: Type check
        run: yarn tsc:full

      - name: Check deprecated APIs
        run: yarn backstage-cli repo list-deprecations

      - name: Test
        run: yarn backstage-cli repo test

      - name: Build
        run: yarn build:all

      - name: Validate configuration
        run: >-
          yarn backstage-cli config:check --lax --strict
          --config app-config.yaml
          --config app-config.production.yaml
```

Đây là pipeline kiểm tra, chưa bao gồm deploy. Build Docker image có thể được thêm sau yarn build:all hoặc tách thành job chỉ chạy khi merge vào branch chính. Backstage CI guide cũng khuyến nghị lint, full type check, test, build, config check và tùy chọn Docker build.

### 7.3. Vì sao pipeline dùng --immutable?

Giả sử một developer thêm dependency vào plugins/runbooks/package.json nhưng quên commit yarn.lock. CI chạy:

```bash
yarn install --immutable
```

Yarn phát hiện lockfile phải thay đổi và kết thúc với lỗi. PR không thể tiếp tục tới build/release với dependency graph chưa được review.

Nếu pipeline dùng yarn install thông thường, Yarn có thể tự cập nhật lockfile trong runner. CI có thể build thành công với dependency graph không có trong commit; kết quả đó khó tái lập ở máy khác và không được reviewer kiểm tra.

### 7.4. Tận dụng cache mà không phụ thuộc cache

Trong ví dụ trên, setup-node khôi phục global Yarn cache dựa trên lockfile. Nếu cache miss:

- Yarn tải package archive từ registry.
- Yarn kiểm tra package theo lockfile/checksum.
- Install tiếp tục bình thường.
- Workflow có thể lưu cache mới nếu trigger có quyền ghi.

Không thêm điều kiện kiểu “cache hit mới được build”. Cache chỉ là tối ưu thời gian.

### 7.5. Phân tách job

Nếu pipeline có nhiều job:

- Mỗi job độc lập cần chạy install immutable trên runner của nó.
- Các job dùng cùng cache key theo cùng lockfile/toolchain.
- Dùng artifact để chuyển build output nếu job sau cần bundle đã tạo.
- Không upload node_modules như artifact chỉ để né install, trừ khi có thiết kế và kiểm tra tương thích cụ thể.
- Docker build phải dùng cùng lockfile và toolchain với CI đã xác minh.

Với monorepo lớn, có thể dùng matrix theo Node version được Backstage release hỗ trợ hoặc chỉ chạy một số test bổ sung theo thay đổi. Không để matrix thay đổi Yarn version hoặc lockfile giữa các job.

## 8. Áp dụng cho GitLab CI và Jenkins

### 8.1. GitLab CI

GitLab cache có thể dùng key từ lockfile. Nếu chọn local Yarn cache, cấu hình .yarnrc.yml theo cache folder mà runner có thể lưu:

```yaml
enableGlobalCache: false
cacheFolder: .yarn/cache
checksumBehavior: throw
```

Ví dụ pipeline:

```yaml
stages:
  - verify

default:
  image: node:24.12.0-bookworm
  cache:
    key:
      files:
        - yarn.lock
        - .yarnrc.yml
    paths:
      - .yarn/cache/

variables:
  CI: "true"
  NODE_OPTIONS: "--max-old-space-size=8192"

verify:
  stage: verify
  script:
    - corepack enable
    - yarn --version
    - yarn install --immutable
    - yarn backstage-cli repo lint
    - yarn tsc:full
    - yarn backstage-cli repo test
    - yarn build:all
```

Đảm bảo image Node khớp file version pin của repository. Nếu GitLab runner chạy trên OS/architecture khác nhau, thêm yếu tố môi trường vào cache key hoặc tách runner cache. Không chia sẻ native install tree giữa Linux và Windows/macOS.

### 8.2. Jenkins

Với Jenkins, có thể lưu Yarn global cache ở workspace hoặc persistent volume được quản lý riêng. Dù cache path khác nhau, lệnh install vẫn giữ immutable:

```groovy
pipeline {
  agent {
    docker {
      image 'node:24.12.0-bookworm'
    }
  }
  environment {
    CI = 'true'
    NODE_OPTIONS = '--max-old-space-size=8192'
  }
  stages {
    stage('Install') {
      steps {
        sh 'corepack enable'
        sh 'yarn --version'
        sh 'yarn install --immutable'
      }
    }
    stage('Verify') {
      steps {
        sh 'yarn backstage-cli repo lint'
        sh 'yarn tsc:full'
        sh 'yarn backstage-cli repo test'
        sh 'yarn build:all'
      }
    }
  }
}
```

Nếu Jenkins dùng persistent workspace, phải tránh nhiều build đồng thời ghi vào cùng một cache hoặc node_modules path. Có thể dùng package cache dùng chung nhưng mỗi build nên có workspace install state riêng.

## 9. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| yarn install --immutable thất bại vì lockfile thay đổi | Manifest đã thay đổi nhưng yarn.lock chưa được cập nhật. | Chạy yarn install trong môi trường phát triển đúng Yarn version, review và commit lockfile. |
| Máy local và CI có Yarn version khác | packageManager thiếu hoặc Corepack/PATH dùng shim khác. | Pin packageManager, chạy corepack enable và so sánh yarn --version. |
| CI báo Node engine không tương thích | Node version trong runner khác release requirement. | Đồng bộ .nvmrc, engines.node, setup-node và Docker base image. |
| Cache miss ở mọi lần chạy | Cache key thay đổi liên tục hoặc cache path sai. | Kiểm tra hash lockfile, setup-node cache mode và Yarn cacheFolder. |
| Cache hit nhưng install vẫn tải nhiều package | Cache thiếu archive, registry/checksum khác hoặc cache migration. | Kiểm tra Yarn version, cacheFolder và log fetch; để Yarn tải lại package còn thiếu. |
| Checksum mismatch | Cache archive không khớp checksum trong lockfile hoặc registry trả nội dung khác. | Không bỏ qua lỗi; xóa cache bị lỗi, kiểm tra registry/proxy và xác minh package nguồn. |
| Registry trả 401 | Token thiếu, sai hoặc không có quyền đọc package. | Kiểm tra secret reference, scope và token read-only. |
| Registry trả 403 | Token xác thực được nhưng không có quyền package/repository. | Cấp quyền tối thiểu và kiểm tra package visibility. |
| Dependency chỉ lỗi trên Linux runner | Native dependency hoặc lifecycle script phụ thuộc OS/libc. | Kiểm tra Node ABI, OS image và build tool; không restore cache native từ môi trường khác. |
| Plugin import được package nhưng CI báo module not found | Dependency được hoist từ workspace khác, chưa khai báo trực tiếp. | Thêm dependency vào package.json của workspace đang import. |
| Lockfile conflict sau merge | Hai nhánh cùng thay dependency graph. | Giải quyết package manifest trước, chạy Yarn đúng version để tạo lại lockfile rồi review diff. |
| Patch Backstage không còn hợp lệ | Patch reference hoặc package version lệch release Backstage. | Chạy yarn backstage-cli pm verify-patches và sửa patch theo release. |
| CI cài được nhưng Docker build lỗi | Docker context thiếu workspace manifest, patch, config hoặc lockfile. | Kiểm tra COPY paths, build context và dùng cùng Node/Yarn. |
| Pull request từ fork không đọc được private package | Secrets không được cấp cho fork PR. | Không mở quyền secret cho mã không tin cậy; tách kiểm tra không cần private package hoặc dùng pipeline tin cậy được phê duyệt. |
| Cache được khôi phục nhưng build có hành vi lạ | Cache poisoning hoặc cache chứa file cũ không đáng tin. | Xóa cache liên quan, dùng lockfile/checksum, giới hạn cache writes và điều tra workflow tạo cache. |

## 10. Bài thực hành: kiểm tra dependency installation cho DEVOPS_BACKSTAGE

### Đề bài

Portal DEVOPS_BACKSTAGE có frontend app, backend app và Runbooks plugin. Hãy thiết lập quy trình cài dependency tái lập cho pull request và nhánh main, đồng thời cấu hình cache Yarn an toàn.

### Bước 1. Kiểm kê toolchain

- Xác định Node version mà release Backstage hiện tại hỗ trợ.
- Ghi Node version vào .nvmrc.
- Xác định Yarn version của repository.
- Ghi packageManager vào root package.json.
- Xác minh máy local và CI trả cùng kết quả từ node --version và yarn --version.

### Bước 2. Kiểm tra workspace manifests

- Xác minh root package.json liệt kê đúng workspace.
- Xác minh Runbooks plugin khai báo dependency trực tiếp mà code import.
- Không dựa vào dependency được hoist từ package khác.
- Xác minh root repository có một yarn.lock chính thức.

### Bước 3. Kiểm tra immutable install

- Chạy yarn install trong môi trường phát triển.
- Commit package manifest và yarn.lock.
- Chạy yarn install --immutable.
- Thử thay đổi một dependency trong manifest nhưng không cập nhật lockfile.
- Xác minh immutable install thất bại.
- Khôi phục trạng thái và tạo lockfile đúng cách.

### Bước 4. Cấu hình cache

- Bật setup-node cache yarn.
- Đặt cache-dependency-path trỏ tới yarn.lock và file cấu hình có ảnh hưởng.
- Xác minh cache miss vẫn cài được dependency.
- Chạy lại workflow để kiểm tra cache hit.
- Kiểm tra cache không chứa token, file .env hoặc config đã resolve secret.

### Bước 5. Kiểm tra bảo mật pull request

- Dùng pull request từ fork hoặc workflow mô phỏng trigger không tin cậy.
- Xác minh workflow không nhận deployment secret.
- Không cấp cache write cho trigger không tin cậy.
- Kiểm tra private registry token không bị in ra log.
- Nếu dùng Zero-Installs, thử --immutable-cache và --check-cache.

### Bước 6. Hoàn tất CI

- Chạy lint.
- Chạy full TypeScript check.
- Chạy test của các workspace.
- Chạy build:all.
- Chạy config:check.
- Xác minh Docker build dùng cùng Node/Yarn và lockfile.

### Tiêu chí hoàn thành

- [ ] Node.js version được pin và dùng nhất quán.
- [ ] Yarn version được pin qua packageManager/Corepack.
- [ ] Root workspace có lockfile chính thức được commit.
- [ ] Mỗi package khai báo dependency trực tiếp của nó.
- [ ] CI cài bằng yarn install --immutable.
- [ ] CI thất bại khi manifest và lockfile không đồng bộ.
- [ ] Cache key phản ánh lockfile và toolchain.
- [ ] Cache miss không làm pipeline thất bại.
- [ ] Cache không chứa secret hoặc credential.
- [ ] Pull request không tin cậy không thể ghi cache dùng chung.
- [ ] Lint, type-check, test, build và config validation đều chạy sau install.

### Câu hỏi tự kiểm tra

**1. Vì sao phải commit yarn.lock?**

Lockfile ghi kết quả resolve dependency để mọi máy và CI cài cùng dependency graph cho cùng một commit.

**2. Vì sao CI dùng --immutable?**

Nó làm install thất bại nếu lockfile phải thay đổi, nhờ vậy PR không thể âm thầm cài một dependency graph chưa được commit/review.

**3. packageManager khác engines.node thế nào?**

packageManager pin package manager và version cụ thể; engines.node khai báo phạm vi Node tương thích. File .nvmrc hoặc node-version-file giúp chọn Node version thực tế.

**4. Cache có bảo đảm dependency tái lập không?**

Không. Lockfile và toolchain xác định dependency graph; cache chỉ giúp tải package nhanh hơn và phải có thể xóa/tạo lại.

**5. Vì sao cache package archive thường phù hợp hơn cache node_modules?**

Package archive ít phụ thuộc đường dẫn, OS và Node ABI hơn. node_modules chứa symlink, native addon và kết quả lifecycle script gắn với môi trường.

**6. Khi nào dùng --immutable-cache?**

Khi repository dùng Zero-Installs và cache folder đã được commit; tùy chọn này kiểm tra cache không bị thêm/xóa trong install.

**7. Khi nào dùng --check-cache?**

Khi cần tải lại package và xác minh checksum với lockfile/cache, đặc biệt hữu ích cho Zero-Installs nhận pull request từ bên thứ ba.

**8. Vì sao không lưu token trong cache?**

Workflow hoặc fork có thể đọc cache trong phạm vi được phép. Cache không phải kho secret và nội dung không được bảo vệ như secret manager.

**9. Cache poisoning có thể xảy ra thế nào?**

Workflow không tin cậy ghi file độc hại vào cache, sau đó workflow có quyền cao khôi phục và thực thi file đó. Cần giới hạn quyền ghi cache và tách trigger.

**10. Vì sao không dùng một lockfile riêng cho mỗi plugin trong Backstage workspace?**

Yarn workspace dùng một dependency graph chung và lockfile root. Lockfile riêng làm phân tán resolution, tăng nguy cơ package manager và phiên bản khác nhau.

## Tài liệu tham khảo

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): pipeline CI chính thức, Node/Yarn setup, immutable install và các lệnh lint/test/build/config check.
- [Backstage — Standalone Installation](https://backstage.io/docs/getting-started/): Node.js được hỗ trợ, Yarn và cấu trúc Yarn workspaces.
- [Backstage — Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/): Backstage Yarn plugin, version alignment và dependency mismatch.
- [Backstage — Yarn Package Manager Module](https://backstage.io/docs/tooling/cli/module-package-manager-yarn/): kiểm tra Yarn patches, lockfile và Backstage release.
- [Yarn — yarn install](https://yarnpkg.com/cli/install): --immutable, --immutable-cache, --check-cache và install lifecycle.
- [Yarn — Settings (.yarnrc.yml)](https://yarnpkg.com/configuration/yarnrc): cacheFolder, checksumBehavior và Yarn configuration.
- [GitHub Actions — Dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching): cache purpose, artifact distinction và cache security.
- [GitHub Actions — Dependency caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching): cache key, restore key, access restrictions và cache poisoning.
- [actions/setup-node](https://github.com/actions/setup-node): cache package manager data và cache-dependency-path cho Yarn workspaces.

## Kết luận

Cài dependency tái lập cho DEVOPS_BACKSTAGE bắt đầu từ một Yarn workspace có manifest rõ ràng, lockfile root được commit và Node/Yarn được pin. CI phải dùng immutable install để phát hiện dependency graph chưa được cập nhật. Cache package archive có thể giảm thời gian build, nhưng cache miss vẫn phải cài được và cache không chứa secret. Với pull request từ nguồn không tin cậy, cần giới hạn quyền ghi cache để ngăn cache poisoning. Khi kết hợp lockfile, checksum, toolchain pin và cache key phù hợp, cùng một commit có thể được cài và kiểm thử nhất quán trên máy phát triển, CI và Docker build.
