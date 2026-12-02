# Thiết kế pipeline kiểm tra, build và đóng gói Backstage

## 1. Mục tiêu và bối cảnh

Backstage là một ứng dụng TypeScript chạy theo mô hình monorepo Yarn workspaces. Một thay đổi trong portal có thể ảnh hưởng frontend app, backend package, plugin, module, Catalog processor, Software Template, TechDocs hoặc cấu hình triển khai. Vì vậy, pipeline CI/CD cần kiểm tra toàn bộ những phần liên quan trước khi tạo artifact có thể triển khai.

Pipeline tốt phải trả lời được bốn câu hỏi:

1. Mã nguồn có cài dependency tái lập được, lint sạch, type-check và test thành công không?
2. Cấu hình và nội dung portal có hợp lệ với các plugin đã cài không?
3. Frontend/backend có build được và Docker image có đóng gói được không?
4. Artifact nào đã được kiểm tra, được tạo từ commit nào và có thể triển khai lại đúng phiên bản đó không?

Trong developer portal DEVOPS_BACKSTAGE, Software Catalog và ownership metadata kết hợp với Software Templates, TechDocs và các tích hợp DevOps để tạo trải nghiệm tự phục vụ. CI/CD cần bảo vệ cả code lẫn nội dung cấu hình điều khiển các luồng này, bởi một YAML sai, một dependency không tương thích hoặc một plugin backend thiếu build output đều có thể làm portal lỗi khi khởi động.

Bài học thuộc chương **Tích hợp CI/CD** của module DEVOPS_BACKSTAGE. Sau bài học, bạn có thể:

1. Thiết kế pipeline cho pull request, protected branch và release.
2. Cài dependency theo lockfile và phiên bản Node/Yarn đã pin.
3. Chạy lint, TypeScript check, deprecation scan, unit test và build.
4. Kiểm tra cấu hình Backstage cùng các nội dung Catalog/Template/TechDocs.
5. Build backend bundle và Docker image đúng build context.
6. Quản lý artifact, image tag/digest, secrets, cache và quyền pipeline.
7. Thiết kế kiểm thử sau build, promotion và rollback.

## 2. Hiểu cấu trúc build và artifact của Backstage

### 2.1. Monorepo Yarn workspaces

Một Backstage app thường có cấu trúc rút gọn:

```text
backstage/
  app-config.yaml
  app-config.production.yaml
  catalog-info.yaml
  package.json
  yarn.lock
  .yarnrc.yml
  .yarn/
  packages/
    app/
    backend/
  plugins/
    plugin-example/
    plugin-example-backend/
  .github/
    workflows/
```

`packages/app` chứa frontend app, `packages/backend` chứa backend entry point và các plugin/module được đăng ký. `plugins/` có thể chứa plugin nội bộ. Tất cả package được quản lý bằng Yarn workspaces và có thể phụ thuộc lẫn nhau.

Điều này ảnh hưởng trực tiếp đến CI:

- Cài dependency từ root để Yarn giải quyết workspace graph.
- Commit `yarn.lock` và dùng immutable install để CI không tự sửa lockfile.
- Chạy các lệnh repo-wide từ root khi cần kiểm tra toàn monorepo.
- Khi build backend, phải bảo đảm local workspace dependencies đã được build/bundle.
- Docker build context thường là root repository, dù Dockerfile nằm trong `packages/backend`.

Không chạy `npm install` riêng bên trong từng package của Backstage monorepo. Cách đó có thể tạo nhiều dependency trees và làm sai workspace resolution.

### 2.2. Ba lớp artifact

```mermaid
flowchart TD
    S["Source: TypeScript, YAML, config, templates"]
    D["Dependency graph: Yarn workspaces + yarn.lock"]
    V["Validation: lint, typecheck, tests, config checks"]
    B["Build: frontend + backend packages"]
    K["Container packaging: Docker image"]
    R["Registry: immutable image digest"]
    P["Protected deployment environment"]
    S --> D --> V --> B --> K --> R --> P
```

Có thể phân biệt:

| Artifact | Nội dung | Mục đích |
| --- | --- | --- |
| Workspace build output | `dist`, type declarations, frontend assets và backend bundle | Kiểm tra package build |
| Backend bundle | Backend code cùng production dependency metadata cần thiết | Đóng gói runtime |
| Container image | Frontend/backend và production dependencies | Đơn vị triển khai |

Với cấu hình mặc định, `@backstage/plugin-app-backend` phục vụ frontend build từ backend. Docker image thường chứa cả frontend và backend trong cùng một image. Một số kiến trúc có thể tách frontend và backend thành các image riêng, nhưng cần thiết kế deployment tương ứng.

### 2.3. Phân biệt CI và CD

- **Continuous Integration (CI):** xác minh thay đổi có thể tích hợp an toàn vào nhánh chính.
- **Continuous Delivery/Deployment (CD):** đóng gói, phát hành, promotion và triển khai artifact qua môi trường.

CI không cần quyền production. Pull request từ fork hoặc nhánh chưa tin cậy chỉ chạy validation không có secret publish/deploy. CD chạy sau khi code đã được merge vào protected branch hoặc được phê duyệt trong release workflow.

## 3. Thiết kế các stage của pipeline

### 3.1. Pipeline cho pull request

Một pull request nên chạy các bước:

1. Checkout đúng commit và thiết lập Node/Yarn theo repository.
2. Cài dependency bằng `yarn install --immutable`.
3. Lint toàn bộ package hoặc phạm vi package bị ảnh hưởng.
4. Type-check toàn dự án.
5. Kiểm tra deprecated API khi cần.
6. Chạy unit/integration tests.
7. Validate cấu hình Backstage.
8. Build package và backend bundle.
9. Build Docker image để xác nhận khả năng đóng gói, nếu thời gian CI cho phép.

Các bước lint/type-check/test thường chạy trước full build để phản hồi nhanh. Docker build chạy sau build vì Dockerfile host-build cần backend bundle đã được tạo.

### 3.2. Pipeline sau khi merge

Sau khi merge vào protected branch:

1. Chạy lại các kiểm tra bắt buộc hoặc dùng kết quả đã được bảo vệ bằng commit SHA.
2. Build Docker image với tag bất biến theo commit hoặc release version.
3. Quét image và dependencies.
4. Tạo SBOM và provenance nếu hệ thống hỗ trợ.
5. Push image lên container registry.
6. Lưu digest của image.
7. Triển khai vào staging và chạy smoke test.
8. Promotion cùng image digest sang production qua approval/protected environment.

Không build lại image khác cho production sau khi staging đã xác minh. Promotion cùng digest giúp bảo đảm artifact chạy production đúng artifact đã được kiểm tra.

### 3.3. Sơ đồ tổng thể

```mermaid
flowchart TD
    PR["Pull request"]
    I["Immutable install"]
    Q["Lint + typecheck + tests"]
    C["Config / Catalog / Template checks"]
    B["Build all packages"]
    DB["Docker build validation"]
    M["Merge protected branch"]
    IMG["Build and scan release image"]
    REG["Push image + record digest"]
    ST["Deploy staging + smoke test"]
    AP["Approval / protected environment"]
    PROD["Promote same digest to production"]
    PR --> I --> Q --> C --> B --> DB
    DB --> M --> IMG --> REG --> ST --> AP --> PROD
```

Nếu một bước bắt buộc thất bại, pipeline phải dừng và không phát hành artifact. Không cho phép deploy chỉ vì một job kiểm tra bị skip hoặc được đánh dấu `continue-on-error`.

## 4. Chuẩn hóa môi trường build

### 4.1. Pin Node.js và Yarn

Backstage hỗ trợ các phiên bản Node.js theo compatibility matrix của release đang dùng. Tài liệu hiện hành hướng dẫn Node.js 24 hoặc 26 cho app mới; cần chọn phiên bản được release Backstage và native dependencies hỗ trợ, sau đó dùng cùng phiên bản trong developer machine, CI và Docker build.

Yarn version nên được pin trong `package.json` qua trường `packageManager` hoặc cơ chế Corepack của repository. Không dùng `yarn@latest` trong CI vì cùng một commit có thể cài dependency khác nhau ở những lần chạy khác nhau.

Ví dụ thiết lập:

```json
{
  "packageManager": "yarn@4.4.1"
}
```

Version trên chỉ là ví dụ; dùng giá trị thực tế mà repository đã pin.

### 4.2. Immutable install

```bash
corepack enable
yarn install --immutable
```

`--immutable` làm pipeline thất bại nếu cài dependency cần thay đổi lockfile. Điều này giúp phát hiện package manifest và `yarn.lock` không đồng bộ.

Các nguyên tắc:

- Commit `yarn.lock`, `.yarnrc.yml` và các file Yarn release/cache mà repository sử dụng.
- Cache Yarn download cache theo lockfile và OS/Node version khi cần.
- Không cache build output hoặc `node_modules` giữa các commit một cách thiếu kiểm soát.
- Không dùng cache để thay thế install; cache chỉ tăng tốc tải dependency.
- Nếu dùng Yarn Zero-Installs, tuân thủ đúng cấu hình repository và xác minh cache trong CI.

### 4.3. Reproducible build

Để build có thể tái lập:

- Build từ commit SHA cố định.
- Pin Node.js, Yarn, package versions và Docker base image.
- Dùng immutable install.
- Không tải dependency không pin trong bước build.
- Không đưa timestamp hoặc secret động vào artifact nếu không cần.
- Ghi nhận commit SHA, build run ID và image digest.

Docker host-build yêu cầu Node version trên CI runner tương thích với Node version trong base image. Native module như SQLite hoặc các dependency dùng `node-gyp` có thể lỗi nếu hai môi trường lệch nhau.

## 5. Các bước kiểm tra mã nguồn

### 5.1. Lint

Backstage CLI cung cấp repo lint:

```bash
yarn backstage-cli repo lint
```

Lệnh này chạy ESLint trên các package trong monorepo. Nếu repository có script `lint` riêng, hãy xác minh script đó có bao phủ package/plugin mới hay chỉ chạy trên phạm vi thay đổi.

Không bỏ qua lint cho package mới chỉ vì package chưa được import vào frontend/backend. Plugin có thể được build và publish độc lập.

### 5.2. TypeScript check

Có thể dùng:

```bash
yarn tsc:full
```

`tsc:full` chạy type check đầy đủ với cấu hình chặt hơn incremental compile. Nếu repository chưa có script này, xem `package.json` hiện tại và dùng lệnh TypeScript/Backstage CLI đã được cấu hình.

Type checking không thay thế package build. Build còn phát hiện lỗi bundling, import, package role và dependency mà một lượt type-check có thể chưa bộc lộ.

### 5.3. Deprecated API scan

```bash
yarn backstage-cli repo list-deprecations
```

Lệnh này giúp phát hiện API Backstage đã deprecated. Có thể dùng trong mọi pull request hoặc bật chặt hơn khi chuẩn bị nâng cấp Backstage. Nếu repository đang có deprecation cũ, đặt baseline và ngăn phát sinh deprecation mới thay vì bỏ hẳn bước kiểm tra.

### 5.4. Unit và integration tests

```bash
yarn backstage-cli repo test
```

Backstage CLI tự chọn test runner theo cấu hình từng package và chạy test suite trong monorepo.

Nên kiểm thử:

- Frontend component và page plugin.
- Backend plugin/module, router và service factory.
- Catalog processors, entity providers và permission policies.
- Scaffolder actions và template workflows.
- Database migration, repository và transaction.
- Integration clients và error handling.
- Các contract giữa plugin nội bộ và core services.

Test có dependency ngoài như PostgreSQL, Redis, Git provider hoặc Kubernetes nên dùng service container/mock phù hợp. Không để test gọi production integration hoặc dùng credential thật.

### 5.5. End-to-end tests

Khi cần kiểm tra luồng người dùng, thêm Playwright/E2E suite:

```bash
yarn test:e2e
```

Ví dụ luồng có thể kiểm tra:

- Người dùng đăng nhập và mở Software Catalog.
- Entity detail hiển thị owner, lifecycle và links.
- Software Template có thể load form và validate input.
- Backend API trả response đúng.
- TechDocs page mở được khi nội dung đã được build/publish.

E2E tests tốn thời gian và cần môi trường chạy app. Có thể chạy smoke subset trên pull request và chạy full suite trên merge/nightly.

## 6. Kiểm tra cấu hình và nội dung portal

### 6.1. Validate app-config

Backstage CLI có lệnh:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

- `--strict` kiểm tra cấu trúc config theo schema.
- `--lax` cho phép các environment variable chưa resolve trong CI, nơi không có production secrets.
- Nhiều `--config` cho phép kiểm tra cả config mặc định và config production.

Lệnh này kiểm tra cấu trúc và schema, không chứng minh endpoint bên ngoài đang hoạt động hoặc credential có quyền đúng. Những kiểm tra runtime cần integration/smoke tests riêng.

Không đưa secret thật vào file config chỉ để vượt qua config check. Dùng placeholder environment variable và cấu hình secret ở runtime.

### 6.2. Kiểm tra Catalog descriptor

Catalog descriptor là YAML có thể điều khiển entity, ownership, relations, location và placeholder reads. Pipeline nên:

- Parse YAML để phát hiện syntax error.
- Kiểm tra `apiVersion`, `kind`, `metadata.name`, `spec.owner` và field bắt buộc theo kind.
- Kiểm tra entity reference và naming convention.
- Kiểm tra URL/location có host nằm trong allowlist.
- Kiểm tra thay đổi owner/lifecycle/system/domain có phù hợp policy.
- Chạy test cho custom processor/provider nếu descriptor phụ thuộc logic riêng.

Backstage Catalog có validation khi ingest entity. CI có thể bổ sung script/schema validation hoặc test package riêng để fail sớm trước khi merge. Không giả định một YAML parser đơn thuần kiểm tra được toàn bộ Catalog semantic rules.

### 6.3. Kiểm tra Software Templates

Với mỗi template:

- Parse `template.yaml` và kiểm tra `apiVersion`, `kind: Template`, metadata và spec.
- Kiểm tra `parameters` và `steps` có cấu trúc hợp lệ.
- Xác nhận action ID được đăng ký trong backend.
- Kiểm tra input/output mapping giữa các step.
- Test custom action với input hợp lệ, thiếu field và dữ liệu không tin cậy.
- Kiểm tra repository target và publish permission.

Không để CI tự động publish repository thật khi test template. Dùng mock action, test SCM provider hoặc sandbox organization.

### 6.4. Kiểm tra TechDocs

Nếu thay đổi `mkdocs.yml`, docs source hoặc TechDocs plugin:

- Kiểm tra YAML và cấu trúc MkDocs.
- Build documentation trong CI bằng TechDocs generator phù hợp với cấu hình tổ chức.
- Xác minh plugin dependencies và link nội bộ.
- Kiểm tra entity annotation `backstage.io/techdocs-ref` trỏ tới nguồn hợp lệ.
- Không để build docs phụ thuộc secret production không cần thiết.

TechDocs build có thể chạy local hoặc trong container theo `techdocs.generator.runIn`. Chọn môi trường build nhất quán với production và chỉ chạy trên package/entity có tài liệu thay đổi nếu pipeline hỗ trợ incremental checks.

## 7. Build package và backend bundle

### 7.1. Build toàn bộ package

```bash
yarn build:all
```

Trong app được tạo theo Backstage template, script này thường gọi `backstage-cli repo build --all`. Nó build package trong monorepo và tạo backend bundle mà Docker packaging cần.

Lợi ích:

- Phát hiện lỗi build không xuất hiện trong type-check.
- Xác nhận local workspace dependency có thể được bundle.
- Xác nhận frontend/backend package roles tương thích.
- Tạo output để bước Docker image dùng.

Với monorepo lớn, có thể dùng phạm vi package bị ảnh hưởng để phản hồi nhanh trong PR, nhưng vẫn nên có full repo build trên protected branch hoặc nightly.

### 7.2. Build backend riêng

Trong host-build flow của Docker, các bước thường dùng:

```bash
yarn install --immutable
yarn tsc
yarn build:backend
```

`yarn build:backend` thường gọi script build của workspace backend để tạo `packages/backend/dist/`. Một số repository dùng tên workspace khác hoặc script khác; phải dùng đúng script đã được sinh trong app.

Không nhầm `yarn build:all` và `yarn build:backend`:

- `build:all` phục vụ build các package trong monorepo.
- `build:backend` tạo backend bundle cho app cụ thể.

Có thể chạy cả hai khi pipeline cần full package validation và image của backend.

### 7.3. Build frontend độc lập khi cần

Nếu frontend được triển khai riêng, cần build app package bằng package build command tương ứng, ví dụ `backstage-cli package build` với role frontend theo package metadata. Không giả định output frontend độc lập luôn được tạo bởi backend build.

Với mô hình mặc định có `plugin-app-backend`, frontend build được đóng gói và phục vụ cùng backend. Chỉ tách frontend/backend khi hạ tầng và routing đã hỗ trợ rõ ràng.

## 8. Đóng gói Docker image

### 8.1. Host build và Docker build

Backstage khuyến nghị host build: cài dependency, type-check và build backend bundle trên CI runner; Docker chỉ đóng gói output. Cách này thường nhanh hơn và tận dụng cache tốt hơn full multi-stage build.

Ví dụ:

```bash
yarn install --immutable
yarn tsc
yarn build:backend
docker image build . \
  -f packages/backend/Dockerfile \
  --tag backstage:local
```

Build context là repository root vì Dockerfile cần `yarn.lock`, root `package.json`, Yarn configuration và backend bundle. Không chạy lệnh docker build với context `packages/backend` nếu Dockerfile cần file ở root.

### 8.2. Dùng script build-image

Một số Backstage app có script:

```bash
yarn build-image
```

Script này gọi Docker build với context và Dockerfile phù hợp với app template. Bước này cần backend bundle đã build trước. Dùng script hiện có giúp tránh lệch đường dẫn Dockerfile/context; nếu repository tùy chỉnh Dockerfile, kiểm tra lại script.

### 8.3. Dockerfile và runtime image

Dockerfile mặc định thường nằm ở `packages/backend/Dockerfile`. Image có thể chứa:

- Backend bundle.
- Frontend assets được phục vụ bởi App backend plugin.
- Production dependencies.
- Các config file cần cho runtime.
- Tài nguyên runtime bổ sung mà plugin yêu cầu.

Các thực hành quan trọng:

- Dùng Node base image cùng version với host build.
- Chạy process bằng user không phải root, thường là `node`.
- Đặt `NODE_ENV=production`.
- Chỉ cài production dependencies trong final image.
- Giữ `.dockerignore` loại bỏ `.git`, cache, node_modules và local config.
- Không copy secret, `.env` hoặc `app-config.*.local.yaml` vào image.
- Pin base image bằng version/digest theo quy trình cập nhật bảo mật.

Image mặc định của Backstage không biến cấu hình development thành production-ready. Cần thiết lập authentication provider phù hợp và database persistent; Guest auth provider mặc định không dành cho môi trường containerized production.

### 8.4. Kiểm tra image

CI nên xác minh:

- Image build thành công.
- Runtime command và config paths đúng.
- Container khởi động được trong môi trường test.
- Health/readiness endpoint hoạt động theo cấu hình app.
- App kết nối được database và integration giả lập.
- Container chạy non-root và không cần mount source code.
- Không có secret trong layer, environment hoặc image metadata.

Có thể chạy:

```bash
docker image build . \
  -f packages/backend/Dockerfile \
  --tag backstage:ci \
  --progress=plain

docker run --rm -p 7007:7007 backstage:ci
```

Trong CI, dùng smoke-test container với test database/config riêng, đợi readiness và gửi request kiểm tra. Không mở port hoặc gọi production database từ job pull request.

## 9. Ví dụ GitHub Actions workflow

### 9.1. Pull request validation

Ví dụ workflow dưới đây minh họa các lệnh CI phổ biến. Tên script và phiên bản Node/Yarn phải khớp repository; action bên thứ ba nên được pin bằng full commit SHA trong môi trường production.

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
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 45

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: 24
          cache: yarn

      - name: Enable Corepack
        run: corepack enable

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

      - name: Build packages
        run: yarn build:all

      - name: Validate configuration
        run: |
          yarn backstage-cli config:check --lax --strict \
            --config app-config.yaml \
            --config app-config.production.yaml

      - name: Build Docker image
        if: github.event_name == 'push' && github.ref == 'refs/heads/main'
        run: yarn build-image
```

Workflow này không cấp quyền ghi package registry hoặc deploy. Docker build chỉ chạy sau merge vào `main`, giảm thời gian cho PR và không cấp secret cho code chưa tin cậy.

### 9.2. Tách job build/publish image

Với production pipeline, nên tách các quyền:

- Job validation: `contents: read`, không có registry credential.
- Job publish: chỉ chạy trên protected branch/tag; có quyền ghi registry.
- Job deploy: dùng protected environment, approval và quyền triển khai riêng.

Nếu dùng GitHub Container Registry, job publish cần `packages: write`. Có thể dùng GitHub OIDC cho cloud registry nếu provider hỗ trợ; tránh lưu access key dài hạn trong repository secrets.

Ví dụ các lệnh đóng gói sau khi host build đã tạo bundle:

```bash
docker buildx build \
  --file packages/backend/Dockerfile \
  --tag ghcr.io/acme/devops-backstage:$GITHUB_SHA \
  --push \
  .
```

`GITHUB_SHA` là commit SHA do GitHub Actions cung cấp. Với CI khác, dùng biến commit SHA tương ứng; cú pháp shell cần điều chỉnh theo runner. Không dùng giá trị từ pull request title hoặc branch name làm shell command.

Sau khi push, lưu image digest do registry trả về. Deploy bằng digest thay vì chỉ dùng tag có thể bị ghi đè.

### 9.3. Trigger và quyền an toàn

- Chỉ build/push image từ protected branch hoặc release tag.
- Không dùng `pull_request_target` để checkout và thực thi code PR với secret.
- Không cấp `contents: write`, `packages: write` hoặc cloud deploy role cho job test.
- Dùng environment protection/required reviewers cho production.
- Không chạy script từ repository chưa tin cậy trong job có cloud credentials.
- Pin action theo full commit SHA và bật dependency update automation.

## 10. Artifact, versioning và supply chain

### 10.1. Image tag

Một quy ước tag dễ truy vết:

| Tag | Ý nghĩa | Có thể ghi đè? |
| --- | --- | --- |
| `sha-<commit>` | Artifact từ một commit cụ thể | Không nên |
| `vX.Y.Z` | Release version | Không |
| `main` | Image mới nhất từ nhánh main | Có thể |
| `latest` | Alias do registry quy định | Có thể |

Production nên deploy image digest hoặc tag bất biến. Tag `main`/`latest` hữu ích cho thử nghiệm nhưng không đủ để tái lập một deployment cũ.

### 10.2. SBOM và image scanning

Sau khi build:

- Quét OS packages và application dependencies.
- Tạo Software Bill of Materials (SBOM).
- Phân loại CVE theo mức độ, khả năng khai thác và runtime exposure.
- Có policy chặn release khi có vulnerability nghiêm trọng chưa được chấp nhận.
- Lưu scan report gắn với image digest.

Không chỉ scan source dependencies. Native libraries và OS packages trong Docker base image cũng cần được cập nhật.

### 10.3. Provenance và chữ ký

Nếu registry/deployment platform hỗ trợ, tạo build provenance và ký image. Provenance nên gắn:

- Repository và commit SHA.
- Workflow/run identity.
- Builder identity.
- Base image digest.
- Build parameters quan trọng.
- Artifact digest.

Ở bước deploy, xác minh chữ ký/provenance theo policy trước khi cho image chạy. Không coi tag hoặc tên image là bằng chứng nguồn gốc.

### 10.4. Lưu artifact và retention

- Lưu test report, coverage, config validation log và SBOM.
- Lưu image digest và commit SHA trong release record.
- Retain image đủ lâu để rollback theo policy.
- Không lưu secret, production config đã resolved hoặc raw task data nhạy cảm trong artifact.
- Có thể dọn cache/build output cũ nhưng không xóa release image còn nằm trong rollback window.

## 11. CD: promotion, smoke test và rollback

### 11.1. Promotion qua môi trường

Một quy trình thường dùng:

1. Publish image từ commit đã merge.
2. Deploy image digest vào staging.
3. Chạy smoke test và integration checks.
4. Kiểm tra log, readiness, database migration và plugin initialization.
5. Yêu cầu approval nếu release production cần người xác nhận.
6. Deploy cùng image digest vào production.

Không build lại giữa staging và production. Thay đổi môi trường được truyền qua runtime config/secrets, không nhúng vào image.

### 11.2. Runtime configuration

Image nên chứa application code và production dependencies. Các giá trị theo môi trường như database connection, auth secret, Git token, base URL và feature flag được cung cấp qua secret/config management lúc runtime.

Kiểm tra:

- Config schema hợp lệ.
- Secret tồn tại và có scope đúng.
- Auth provider production được cấu hình.
- Database persistent và migration policy rõ ràng.
- Catalog locations/integrations cần thiết có thể truy cập.
- TechDocs storage/generator phù hợp.

### 11.3. Smoke test sau deploy

Smoke test không cần chạy toàn bộ test suite. Nó nên kiểm tra nhanh:

- Backend health/readiness endpoint.
- Frontend route trả HTTP success.
- Catalog API trả dữ liệu entity mẫu.
- Auth flow hoạt động theo provider đã cấu hình.
- Database query/migration đã sẵn sàng.
- Một integration quan trọng trả response hợp lệ.

Không để smoke test tạo repository, trigger deployment hoặc thay đổi production data trừ khi đó là test transaction có cleanup và được phê duyệt.

### 11.4. Rollback

Nếu deployment lỗi:

1. Dừng promotion tiếp theo.
2. Thu thập image digest, commit SHA, config version và log.
3. Rollback về image digest đã chạy ổn định trước đó.
4. Xác minh migration có tương thích ngược không.
5. Kiểm tra database/schema changes có cần forward-fix hay không.
6. Ghi lại nguyên nhân và thêm regression test.

Rollback image không tự rollback database migration. Thiết kế migration theo expand/contract và duy trì backward compatibility để ứng dụng cũ có thể chạy trong giai đoạn rollback.

## 12. Troubleshooting và bài tập thực hành

### 12.1. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `yarn install --immutable` thất bại | Manifest thay đổi nhưng lockfile chưa cập nhật | Chạy install ở local, review và commit `yarn.lock` |
| CI dùng package version khác local | Node/Yarn không được pin | Đồng bộ Node, Corepack và `packageManager` |
| Lint không tìm thấy plugin mới | Workspace/package chưa được cấu hình đúng | Kiểm tra workspace globs và package manifest |
| Type-check pass nhưng build fail | Import/bundle/package role lỗi | Chạy `yarn build:all` và xem package build output |
| `config:check` báo missing env | CI không có production secret | Dùng unresolved env placeholder với `--lax`; không commit secret |
| Docker không tìm thấy backend bundle | Chưa chạy build hoặc sai build context | Build trước và chạy Docker từ repository root |
| Native module lỗi khi container chạy | Node version host và image khác nhau | Dùng cùng Node version và build platform phù hợp |
| Image chạy local nhưng deploy fail | Thiếu config/secret/runtime dependency | Chạy smoke test với cấu hình môi trường tương tự |
| PR fork truy cập được secret | Workflow cấp quyền quá rộng | Tách validation khỏi publish/deploy jobs |
| Deploy image không tái lập được | Dùng tag mutable | Lưu và deploy theo digest |
| Rollback app gây lỗi schema | Migration phá backward compatibility | Dùng expand/contract và kiểm thử rollback |

### 12.2. Checklist trước khi bật pipeline bắt buộc

- [ ] Node.js và Yarn version được pin.
- [ ] `yarn.lock` được commit và immutable install thành công.
- [ ] Lint, type-check, deprecation scan và tests chạy từ root.
- [ ] Config check bao gồm config production nhưng không cần secret thật.
- [ ] Catalog descriptor, Software Template và TechDocs được kiểm tra khi thay đổi.
- [ ] Full package/backend build thành công.
- [ ] Docker build dùng đúng root context và backend Dockerfile.
- [ ] Image chạy non-root và không chứa secrets.
- [ ] CI PR không có registry/deploy credentials.
- [ ] Release image được scan, gắn commit SHA và lưu digest.
- [ ] Staging smoke test chạy trước production promotion.
- [ ] Có rollback image và migration compatibility plan.

### 12.3. Bài tập thực hành

Một nhóm Platform Engineering quản lý Backstage portal có Catalog, TechDocs, Scaffolder, plugin CI status và plugin nội bộ Release Insights. Hãy thiết kế pipeline GitHub Actions đáp ứng:

1. Dùng Node.js/Yarn version đã pin và `yarn install --immutable`.
2. Chạy lint, `tsc:full`, deprecation scan và unit tests.
3. Validate `app-config.yaml` cùng `app-config.production.yaml`.
4. Kiểm tra Catalog descriptor và Software Template thay đổi trong pull request.
5. Build TechDocs khi tài liệu thay đổi.
6. Chạy `yarn build:all` và Docker build.
7. Chỉ push image khi merge vào protected branch.
8. Gắn tag commit SHA, scan image và lưu SBOM.
9. Deploy staging, chạy smoke tests và ghi nhận image digest.
10. Yêu cầu approval trước khi promotion cùng digest sang production.
11. Thiết kế rollback khi application release cần quay lại nhưng database migration đã chạy.

**Tiêu chí hoàn thành:** pipeline cài dependency tái lập; PR thất bại khi code/config/test/build lỗi; Docker image được tạo từ đúng commit; PR không có quyền publish/deploy; release image có digest truy vết; staging và production chạy cùng artifact; rollback có xét tới database compatibility.

## Tài liệu tham khảo chính thức

- [Backstage – Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage – Building a Docker image](https://backstage.io/docs/deployment/docker/)
- [Backstage – Build System](https://backstage.io/docs/tooling/cli/build-system/)
- [Backstage – Configuration](https://backstage.io/docs/conf/)
- [Backstage – Standalone Installation and project structure](https://backstage.io/docs/getting-started/)
- [Backstage – Deploying Backstage](https://backstage.io/docs/deployment/overview/)
- [Backstage – Scaling Backstage](https://backstage.io/docs/deployment/scaling/)
- [GitHub Actions – Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions)
- [Docker – Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/)
