# Kiểm tra TypeScript, lint và hợp đồng cấu hình

## Mục tiêu học tập

Sau bài học thuộc chương **Kiểm thử**, bạn có thể:

1. Phân biệt vai trò của TypeScript type checking, linting, formatting, build và test.
2. Chọn lệnh kiểm tra phù hợp cho một package hoặc toàn bộ Backstage monorepo.
3. Giải thích sự khác nhau giữa `yarn tsc` và `yarn tsc:full`.
4. Dùng Backstage CLI để lint package, lint workspace và xem các API đã deprecated.
5. Định nghĩa configuration schema cho plugin bằng TypeScript hoặc JSON Schema.
6. Dùng `config:check`, `config:print`, `config:schema` và `config:docs` để kiểm tra hợp đồng cấu hình.
7. Kiểm tra cấu hình theo từng môi trường mà không làm lộ secret trong CI log.
8. Xây dựng pipeline CI có thể phát hiện lỗi type, lint, cấu hình sai và package build hỏng trước khi deploy.

Trong mô-đun **DEVOPS_BACKSTAGE**, portal kết hợp Software Catalog, Software Templates, TechDocs, plugin frontend/backend và các tích hợp DevOps. Khi thêm một plugin hoặc thay đổi `app-config.yaml`, lỗi có thể xuất hiện ở nhiều nơi: TypeScript không còn khớp contract, import sai package, lint phát hiện dependency không phù hợp, hoặc cấu hình runtime chứa key không được schema hỗ trợ. Bài học này trình bày cách kiểm tra các hợp đồng đó bằng công cụ của Backstage trước khi thay đổi được đưa vào môi trường dùng chung.

## 1. Các lớp kiểm tra có trách nhiệm khác nhau

Backstage build system tách formatting, linting, type checking, testing, building và bundling thành các bước độc lập. Một bước thành công không chứng minh các bước còn lại đều đúng. Tài liệu [Backstage Build System](https://backstage.io/docs/tooling/cli/build-system/) mô tả các bước này và cách CLI hỗ trợ từng phần.

| Lớp kiểm tra | Phát hiện loại vấn đề | Công cụ thường dùng | Không chứng minh được |
| --- | --- | --- | --- |
| Formatting | Khoảng trắng, xuống dòng và định dạng không nhất quán | Prettier hoặc formatter của repository | Code đúng logic hoặc đúng kiểu |
| Lint | Quy tắc code, import sai, biến không dùng, pattern nguy hiểm | ESLint, `backstage-cli package lint`, `repo lint` | Hợp đồng TypeScript và runtime config đều hợp lệ |
| Type checking | TypeScript type mismatch, thiếu property, sai signature, import/type incompatibility | `tsc`, `yarn tsc:full` | API bên ngoài hoạt động hoặc cấu hình production có đủ secret |
| Config schema validation | Key sai, kiểu dữ liệu sai, field bắt buộc thiếu, cấu hình không thuộc schema | `backstage-cli config:check` | Database/API bên ngoài có thể kết nối hoặc user có quyền |
| Unit/integration tests | Hành vi nghiệp vụ, component, service và API theo test case | `backstage-cli repo test`, Jest | Mọi tổ hợp config hoặc mọi deployment environment đều đúng |
| Build/bundle | Package compile, dependency resolution, assets và output production | `yarn build:all`, `package build` | Runtime có thể khởi động và tích hợp bên ngoài thành công |

Vì các bước kiểm tra độc lập, một pipeline đáng tin cậy cần chạy nhiều bước phù hợp. Không dùng lint thay type check, không dùng build thay config validation và không dùng config validation thay integration test.

## 2. Kiểm tra TypeScript trong Backstage monorepo

Backstage dùng TypeScript trên nhiều package trong cùng workspace. Build system mặc định tổ chức project thành một compilation unit lớn để tối ưu việc quản lý dependency và type checking. TypeScript có thể chạy incremental trong quá trình phát triển để tái sử dụng cache. Xem [Build System: Type Checking](https://backstage.io/docs/tooling/cli/build-system/).

### Chạy type check khi phát triển

Từ root của Backstage workspace:

```bash
yarn tsc
```

`yarn tsc` dùng cấu hình TypeScript của repository. Incremental compilation giúp các lần chạy sau nhanh hơn khi chỉ có một phần source thay đổi. Đây là lệnh phù hợp để kiểm tra thường xuyên trong lúc phát triển.

### Chạy full type check trong CI

```bash
yarn tsc:full
```

Trong Backstage app tiêu chuẩn, `tsc:full` chạy type checking toàn workspace với `--skipLibCheck false` và `--incremental false`. Điều này kiểm tra cả declaration types từ dependencies và không dựa vào incremental cache cũ. Backstage khuyến nghị dùng lệnh này trong CI. Xem [Setting up CI](https://backstage.io/docs/getting-started/ci/).

| Lệnh | Mục đích | Khi nào dùng |
| --- | --- | --- |
| `yarn tsc` | Type check theo cấu hình phát triển, có thể dùng incremental cache | Lặp nhanh trong local development |
| `yarn tsc:full` | Full check, không incremental và không skip library type checks | CI, trước merge hoặc release |

Không thêm các option tùy ý vào `tsc:full` nếu repository đã định nghĩa script chuẩn. Nếu một workspace tùy chỉnh script, hãy đọc script trong `package.json` của chính workspace đó và thống nhất lại CI.

### Đọc và phân loại lỗi TypeScript

Các lỗi thường gặp:

| Diagnostic | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `TS2339 Property ... does not exist` | Dùng field không có trong interface hoặc sai API version | Kiểm tra type thực tế, schema và phiên bản package |
| `TS2322 Type ... is not assignable` | Giá trị truyền vào không tương thích kiểu đích | Sửa contract hoặc chuyển đổi dữ liệu có kiểm soát |
| `TS2345 Argument ... is not assignable` | Sai kiểu tham số khi gọi function/API | Kiểm tra signature và generic type |
| `TS2307 Cannot find module` | Dependency thiếu, sai export path hoặc package chưa cài | Kiểm tra dependency, workspace link và `exports` |
| `TS2741 Property ... is missing` | Object thiếu field bắt buộc | Bổ sung field hoặc điều chỉnh interface nếu field thực sự optional |
| `TS18048 possibly undefined` | Giá trị có thể undefined/null | Kiểm tra guard, optional chaining hoặc fallback |

Khi nhận lỗi từ package khác, lần theo nơi khai báo type trước khi dùng type assertion. Ép kiểu bằng `as unknown as ...` có thể làm compiler im lặng nhưng che giấu contract sai giữa plugin.

### Kiểm tra package vừa thêm

Nếu một thay đổi thêm frontend plugin, backend plugin hoặc node library, type check phải chạy ở root workspace để compiler nhìn thấy quan hệ giữa package. Ví dụ:

```bash
yarn tsc:full
yarn backstage-cli repo build --since origin/main
```

`repo build --since` là bước build các package thay đổi theo Git ref. Build bổ sung giúp phát hiện lỗi import, dependency hoặc output mà type check có thể không phát hiện. Chọn ref phù hợp với CI, chẳng hạn branch base của pull request; nếu shallow clone không có ref đó, fetch ref trước.

## 3. Kiểm tra lint

Backstage CLI cung cấp lint command dựa trên ESLint và cấu hình lint mặc định cho frontend/backend package. Lint có thể chạy trên một package hoặc toàn workspace. Xem [Backstage Lint Module](https://backstage.io/docs/tooling/cli/module-lint/).

### Lint một package

Chạy từ thư mục package hoặc dùng script lint của workspace:

```bash
yarn backstage-cli package lint
```

`package lint` lint toàn thư mục package nếu không truyền danh sách file cụ thể. Lệnh này bao gồm TypeScript files. Nếu chỉ muốn kiểm tra một package trong monorepo, đây là lựa chọn phù hợp.

### Lint toàn workspace

```bash
yarn backstage-cli repo lint
```

Lệnh này chạy lint trên các package trong repository. Trong CI có thể chỉ lint các package thay đổi:

```bash
yarn backstage-cli repo lint --since origin/main
```

`--since` nhận Git ref để giới hạn package cần lint. Khi kiểm tra trước release hoặc thay đổi cấu hình lint dùng chung, chạy toàn workspace để không bỏ sót package phụ thuộc.

### Không tự động sửa trong bước kiểm tra CI

`--fix` cho phép ESLint tự sửa một số lỗi. Dùng khi chủ động thực hiện cleanup ở local:

```bash
yarn backstage-cli package lint --fix
```

Trong CI, thường chỉ chạy lint ở chế độ kiểm tra để pipeline báo lỗi mà không sửa file trong working directory. Nếu cần fail khi có warning, đặt `--max-warnings 0` theo chính sách repository:

```bash
yarn backstage-cli package lint --max-warnings 0
```

### Formatting là bước riêng

Backstage CLI không sở hữu formatter chung cho mọi ứng dụng; app được tạo bằng `@backstage/create-app` thường dùng Prettier và có thể cấu hình formatter khác. Vì vậy, hãy dùng script formatter đã khai báo ở root/package, ví dụ:

```bash
yarn prettier --check packages/plugins/release-backend/src
```

Đây là ví dụ nếu workspace có script `prettier`. Kiểm tra script thực tế của repository trước khi dùng; không giả định mọi Backstage app đều có cùng alias. Lint pass không có nghĩa formatting pass và ngược lại.

## 4. Định nghĩa configuration schema cho plugin

Backstage ghép configuration schema từ các package và dependency trong workspace. Schema là superset của JSON Schema Draft-07, có thêm keyword `visibility` và `deepVisibility` để xác định cấu hình được phép xuất hiện ở frontend hay chỉ ở backend. Mỗi package công bố schema qua field `configSchema` trong `package.json`. Xem [Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/).

### Dùng TypeScript declaration làm schema

Ví dụ plugin Release cần base URL, timeout và token:

File `plugins/release-backend/config.d.ts`:

```ts
export interface Config {
  release: {
    baseUrl: string;
    timeoutSeconds?: number;
    /**
     * Token chỉ được đọc ở backend.
     * @visibility secret
     */
    token: string;
  };
}
```

Field `baseUrl` và `token` là bắt buộc; `timeoutSeconds` là optional. `@visibility secret` giữ token ở backend và cho phép framework xử lý giá trị này cẩn trọng hơn trong một số ngữ cảnh.

Khai báo schema trong `package.json`:

```json
{
  "name": "@internal/plugin-release-backend",
  "backstage": {
    "role": "backend-plugin"
  },
  "configSchema": "config.d.ts",
  "files": [
    "dist",
    "config.d.ts"
  ]
}
```

Khi package được publish, schema file phải được đưa vào `files` để ứng dụng cài plugin vẫn thu thập được schema. Nếu package chỉ hoạt động trong monorepo nhưng quên publish `config.d.ts`, app tiêu thụ package có thể không nhìn thấy hợp đồng cấu hình.

### Dùng JSON Schema

Nếu muốn viết schema dưới dạng JSON, file có thể khai báo meta schema của Backstage:

```json
{
  "$schema": "https://backstage.io/schema/config-v1",
  "type": "object",
  "properties": {
    "release": {
      "type": "object",
      "properties": {
        "baseUrl": {
          "type": "string",
          "description": "Release service URL"
        },
        "timeoutSeconds": {
          "type": "number",
          "minimum": 1
        },
        "token": {
          "type": "string",
          "visibility": "secret"
        }
      },
      "required": ["baseUrl", "token"],
      "additionalProperties": false
    }
  },
  "required": ["release"]
}
```

Trong `package.json`, trỏ `configSchema` tới file JSON này và bảo đảm file được đóng gói. JSON Schema cho phép dùng `required`, `type`, `enum`, `minimum`, `pattern`, `additionalProperties` và các ràng buộc khác để xác định cấu trúc hợp lệ.

### Quy tắc thiết kế schema

- Dùng camelCase cho key cấu hình, ví dụ `baseUrl`, `timeoutSeconds`.
- Ưu tiên object thay vì array nếu người vận hành cần override từng phần tử.
- Chỉ tạo top-level key mới khi cần; nếu phù hợp, đặt config dưới namespace sản phẩm/plugin hiện có.
- Đánh dấu rõ `frontend`, `backend` hoặc `secret`.
- Không đánh dấu token, password, private key là `frontend`.
- Chỉ khai báo field bắt buộc khi plugin thực sự không thể hoạt động thiếu field đó.
- Viết mô tả và giới hạn cho field có ảnh hưởng đến bảo mật, chi phí hoặc hiệu năng.
- Giữ schema đồng bộ với cách plugin đọc config; schema không thay thế runtime validation cho dữ liệu động.

## 5. Kiểm tra hợp đồng cấu hình bằng Backstage CLI

Backstage CLI có các lệnh `config:check`, `config:print`, `config:schema` và `config:docs` để kiểm tra và khám phá schema/config đã được thu thập từ các package. Xem [Backstage Config Module](https://backstage.io/docs/tooling/cli/module-config/).

### config:check

Lệnh này đọc cấu hình và xác thực cấu trúc theo schema của các package trong repository:

```bash
yarn backstage-cli config:check
```

Trong CI, có thể bật chế độ strict và truyền tất cả file config cần kiểm tra:

```bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
```

Ý nghĩa:

| Option | Tác dụng |
| --- | --- |
| `--config <path>` | Chọn file cấu hình; truyền nhiều lần để kiểm tra nhiều file cùng nhau |
| `--strict` | Bảo đảm cấu hình không có lỗi và không chứa key không thuộc schema |
| `--lax` | Không bắt buộc các environment variable phải được resolve tại thời điểm kiểm tra |
| `--frontend` | Chỉ kiểm tra phần cấu hình được phép dùng ở frontend |
| `--deprecated` | In ra các cấu hình đã deprecated |
| `--package <name>` | Chỉ dùng schema áp dụng cho package được chỉ định |

`--lax` hữu ích trong CI không có production secret. Tuy nhiên, nó có thể cho phép biến môi trường chưa được resolve đi qua bước kiểm tra. Vì vậy, phải có một bước validation/runtime ở môi trường triển khai với secret và environment variable thật; không coi `--lax` là bằng chứng mọi biến đã được cấp.

`--strict` đặc biệt hữu ích để bắt lỗi đánh máy như `backstage.baseUrll` hoặc key plugin không còn tồn tại. Khi schema cho phép `additionalProperties`, key lạ có thể được chấp nhận theo thiết kế; hãy cân nhắc ràng buộc schema chặt ở những object cần contract rõ ràng.

### config:print

Lệnh này in cấu hình đã load và merge theo schema:

```bash
yarn backstage-cli config:print --config app-config.yaml --config app-config.production.yaml
```

Để kiểm tra phần frontend được phép nhìn thấy:

```bash
yarn backstage-cli config:print --frontend --package app
```

Thay `app` bằng package name thực tế của frontend app trong workspace.

Không bật `--with-secrets` trong CI log hoặc khi chia sẻ output. Cấu hình đã resolve có thể chứa URL nội bộ, token hoặc thông tin nhạy cảm. Hãy giới hạn output, redact trước khi lưu artifact và chỉ in phần cần điều tra.

### config:schema và config:docs

In schema mà workspace đã thu thập:

```bash
yarn backstage-cli config:schema --package @internal/plugin-release-backend
```

Mở tài liệu tham chiếu cấu hình được tạo từ schema:

```bash
yarn backstage-cli config:docs --package @internal/plugin-release-backend
```

Hai lệnh này giúp xác minh package schema có được CLI nhận diện hay không. Nếu schema thiếu, kiểm tra `configSchema` trong `package.json`, file path, `files` khi publish và dependency graph của app.

## 6. Kiểm tra cấu hình nhiều môi trường

Một Backstage deployment thường có base config và các file override theo môi trường. Ví dụ:

```yaml
# app-config.yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007

release:
  baseUrl: http://localhost:9000
  timeoutSeconds: 10
  token: ${RELEASE_TOKEN}
```

```yaml
# app-config.production.yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com

release:
  baseUrl: https://release-api.example.com
```

Kiểm tra cả hai file trong một lần:

```bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
```

Truyền tất cả file liên quan là cần thiết để CLI kiểm tra cấu hình đã được ghép theo đúng deployment. Nếu chỉ truyền file production override, những key kế thừa từ base config có thể không được xét trong cùng context.

### Kiểm tra frontend visibility

Backstage mặc định giữ config ở backend. Field muốn dùng ở frontend phải được đánh dấu `@visibility frontend` hoặc `visibility: frontend`. Secret phải giữ `secret` và không được đưa vào frontend bundle.

Ví dụ:

```ts
export interface Config {
  app: {
    /**
     * Public base URL, frontend có thể đọc.
     * @visibility frontend
     */
    baseUrl: string;
  };
  release: {
    /**
     * Token chỉ backend được phép đọc.
     * @visibility secret
     */
    token: string;
  };
}
```

Dùng `config:check --frontend` và `config:print --frontend` để xác minh frontend chỉ nhận các trường được schema cho phép. Không dùng visibility để thay thế authorization; visibility chỉ điều khiển phạm vi config được expose.

## 7. Ví dụ quy trình kiểm tra plugin Release

Giả sử nhóm Platform thêm `@internal/plugin-release-backend` với config schema:

- `release.baseUrl`: bắt buộc, string.
- `release.token`: bắt buộc, secret.
- `release.timeoutSeconds`: optional, number lớn hơn 0.

### Trường hợp hợp lệ

```yaml
release:
  baseUrl: https://release-api.example.com
  token: ${RELEASE_TOKEN}
  timeoutSeconds: 15
```

Kết quả mong đợi: config schema chấp nhận cấu trúc, `token` không xuất hiện trong frontend config, plugin có thể đọc được config sau khi environment variable được cấp.

### Trường hợp sai kiểu

```yaml
release:
  baseUrl: 123
  token: ${RELEASE_TOKEN}
  timeoutSeconds: "fifteen"
```

Kết quả mong đợi: `config:check` báo `baseUrl` không phải string và `timeoutSeconds` không phải number.

### Trường hợp thiếu field bắt buộc

```yaml
release:
  baseUrl: https://release-api.example.com
```

Kết quả mong đợi: schema báo thiếu `token` nếu field được khai báo required.

### Trường hợp key bị đánh máy

```yaml
release:
  baseUrl: https://release-api.example.com
  token: ${RELEASE_TOKEN}
  timeOutSeconds: 15
```

Kết quả mong đợi: `config:check --strict` báo key `timeOutSeconds` không có trong schema nếu object không cho phép additional properties.

### Trường hợp environment variable chưa có trong CI

```bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml
```

Lệnh có thể xác thực cấu trúc dù `RELEASE_TOKEN` chưa được cấp. Khi deploy, cần kiểm tra lại với secret thật và xác nhận backend khởi động được. Không in token vào log để chứng minh nó tồn tại; chỉ kiểm tra trạng thái resolve và kết quả khởi động bằng cơ chế an toàn.

## 8. Chạy các bước kiểm tra trong CI

Backstage CI guide khuyến nghị kiểm tra lint, full TypeScript, tests, deprecated API, config schema và build. Ví dụ lệnh chuẩn từ tài liệu: `repo lint`, `tsc:full`, `repo test`, `repo list-deprecations`, `build:all` và `config:check --lax --strict`. Xem [Setting up CI](https://backstage.io/docs/getting-started/ci/).

Một pipeline tổng quát:

```mermaid
flowchart TD
  A["Pull request"]
  B["Install dependencies"]
  C["Lint changed/all packages"]
  D["Full TypeScript check"]
  E["Config schema check"]
  F["Unit/integration tests"]
  G["Build packages and backend"]
  H["Review results"]
  A --> B --> C --> D --> E --> F --> G --> H
```

Ví dụ các command có thể đặt trong CI job:

```bash
yarn install --immutable
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
yarn backstage-cli repo test
yarn build:all
```

Có thể chạy lint và type check song song nếu CI runner đủ tài nguyên. Trong monorepo lớn, dùng `--since` và success cache để giảm thời gian cho pull request; trước release hoặc khi thay đổi config/schema dùng chung, chạy full checks.

### Những kiểm tra bổ sung trước release

```bash
yarn backstage-cli repo list-deprecations
yarn backstage-cli config:check --strict --config app-config.yaml --config app-config.production.yaml
```

`repo list-deprecations` giúp phát hiện usage của API Backstage đã deprecated. Config check không dùng `--lax` trong môi trường có đầy đủ environment variable/secret nếu mục tiêu là kiểm tra cả quá trình resolve.

## 9. Đọc kết quả CI và xử lý lỗi

Khi một job thất bại, phân loại lỗi trước khi sửa:

| Job thất bại | Bằng chứng cần xem | Hướng xử lý |
| --- | --- | --- |
| Install | Lockfile, registry, patch và workspace dependency | Kiểm tra `yarn.lock`, package registry và patch health |
| Lint | File, line, rule và package | Sửa code hoặc điều chỉnh rule có chủ đích; không tắt rule toàn cục để né lỗi |
| TypeScript | Diagnostic code, import path và type declaration | Sửa type contract, version mismatch hoặc package exports |
| Config check | Config path, key, expected type, required field | Sửa YAML hoặc schema; kiểm tra file override và environment variable |
| Tests | Assertion, fixture, mock và test setup | Sửa hành vi hoặc test expectation dựa trên contract |
| Build | Missing dependency, output path, assets và bundler diagnostics | Sửa dependency/build configuration; không coi type check pass là đủ |
| Deprecated API | API symbol và package version | Dùng API thay thế hoặc ghi nhận migration plan |

Giữ nguyên log có ích nhưng redact secret, internal token và credential. Một pipeline có thể upload report dạng artifact; giới hạn quyền đọc artifact và retention.

## 10. Những lỗi kiểm tra không thể phát hiện

TypeScript, lint và config schema là các kiểm tra tĩnh. Chúng không thay thế kiểm tra khi hệ thống chạy:

- Schema có thể chấp nhận URL đúng kiểu string nhưng host không tồn tại.
- `token` có thể là string nhưng hết hạn hoặc thiếu scope.
- Plugin có thể compile nhưng API bên ngoài trả 401/403.
- Cấu hình có thể hợp lệ nhưng database không reachable.
- Frontend visibility có thể đúng nhưng backend authorization vẫn cấu hình sai.
- Build thành công nhưng Docker image thiếu runtime dependency hoặc file cấu hình.
- `config:check --lax` có thể pass dù secret chưa được cấp trong CI.

Vì vậy, sau các bước tĩnh cần có startup smoke test, integration test với dependency giả lập hoặc staging, health check và kiểm tra quyền theo user. Không đưa secret production vào pull request pipeline chỉ để chứng minh cấu hình có thể resolve.

## 11. Checklist nghiệm thu

- [ ] `yarn tsc` pass trong local development.
- [ ] `yarn tsc:full` pass trong CI.
- [ ] Lint package thay đổi pass.
- [ ] `repo lint` pass theo phạm vi pipeline.
- [ ] Formatting check pass theo formatter của repository.
- [ ] Plugin config schema được khai báo trong `package.json`.
- [ ] Schema file được đưa vào package publish files.
- [ ] Field bắt buộc/optional, type và giới hạn được định nghĩa rõ.
- [ ] Secret có visibility `secret`; không có secret ở frontend config.
- [ ] `config:check --strict` pass với tất cả config files liên quan.
- [ ] CI xử lý environment variable theo cách không làm lộ secret.
- [ ] `config:print --frontend` không chứa giá trị backend-only/secret.
- [ ] Positive và negative config fixtures đã được kiểm tra.
- [ ] Unit/integration tests pass.
- [ ] Package/backend build pass.
- [ ] Deprecated API scan được xem xét trước release.
- [ ] Có smoke test cho startup, database và external API trong staging.

## 12. Bài thực hành

**Bối cảnh:** nhóm Platform thêm Release backend plugin vào Backstage. Plugin nhận `release.baseUrl`, `release.token` và `release.timeoutSeconds`. Cấu hình production được tách thành `app-config.production.yaml`; CI không được truy cập secret production.

**Yêu cầu:**

1. Tạo `config.d.ts` định nghĩa schema `release` với baseUrl, token và timeoutSeconds.
2. Khai báo `configSchema` trong `package.json` và thêm schema file vào `files`.
3. Đánh dấu token bằng `@visibility secret`.
4. Tạo config hợp lệ và ba config sai: sai kiểu, thiếu required field, key đánh máy.
5. Chạy `config:check --strict` cho base config và production override.
6. Chạy `config:check --lax --strict` trong CI không có production secrets.
7. Dùng `config:print --frontend` để xác nhận token không được expose.
8. Chạy `yarn tsc:full`, `repo lint`, `repo test` và `build:all`.
9. Cố ý tạo lỗi type và lint trong branch thực hành, ghi lại diagnostic và sửa.
10. Ghi kết quả vào CI report, phân biệt kiểm tra tĩnh với startup/integration test cần chạy ở staging.

**Tiêu chí hoàn thành:** type check và lint pass; config schema được CLI thu thập; config hợp lệ được chấp nhận; config sai bị từ chối; secret không xuất hiện ở frontend config/log; CI pass mà không cần secret production; build và tests pass.

## 13. Câu hỏi tự kiểm tra

1. Vì sao lint pass không chứng minh TypeScript contract đúng?
2. `yarn tsc` khác `yarn tsc:full` ở điểm nào?
3. Khi nào dùng `package lint` và khi nào dùng `repo lint`?
4. Vì sao formatter là bước riêng với lint?
5. Backstage thu thập plugin config schema từ đâu?
6. `configSchema` trong `package.json` có vai trò gì?
7. Vì sao schema file phải nằm trong `package.json.files` khi publish?
8. `config:check --strict` và `--lax` giải quyết hai vấn đề nào?
9. Khi nào cần truyền nhiều `--config`?
10. Vì sao `config:check` pass vẫn cần startup/integration test?

**Gợi ý:** lint kiểm tra pattern code, TypeScript kiểm tra type contract; `tsc:full` tắt incremental và không skip library types; package lint giới hạn một package, repo lint chạy nhiều package; formatter xử lý trình bày; schema được thu thập từ packages/dependencies; `configSchema` công bố schema; schema phải được đóng gói; strict từ chối key không có trong schema, lax cho phép environment variable chưa resolve; truyền tất cả file overlay; schema không kiểm tra kết nối và quyền của dịch vụ bên ngoài.

## Tài liệu tham khảo

- [Backstage – Setting up CI](https://backstage.io/docs/getting-started/ci/) — lệnh lint, full type check, tests, config validation và build.
- [Backstage – Build System](https://backstage.io/docs/tooling/cli/build-system/) — phân biệt formatting, linting, type checking, testing và building.
- [Backstage – Lint Module](https://backstage.io/docs/tooling/cli/module-lint/) — `package lint`, `repo lint`, `--since` và `--fix`.
- [Backstage – Config Module](https://backstage.io/docs/tooling/cli/module-config/) — `config:check`, `config:print`, `config:schema` và `config:docs`.
- [Backstage – Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/) — schema TypeScript/JSON, `configSchema`, visibility và validation.
- [Backstage – Static Configuration](https://backstage.io/docs/conf/) — cách tổ chức và đọc cấu hình trong Backstage.
- [Backstage – Test Module](https://backstage.io/docs/tooling/cli/module-test/) — chạy test theo package và toàn monorepo.

Lệnh và tùy chọn CLI có thể thay đổi theo phiên bản Backstage. Hãy dùng `yarn backstage-cli --help` và help của từng command trong workspace đang triển khai để xác nhận option hiện có trước khi cập nhật CI.
