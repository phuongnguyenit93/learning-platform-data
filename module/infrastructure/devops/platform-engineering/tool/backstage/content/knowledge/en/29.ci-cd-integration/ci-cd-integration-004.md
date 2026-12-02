# Kiểm tra schema cấu hình cùng tập plugin trước khi đóng gói

## 1. Mục tiêu bài học

Một Backstage app không chỉ là tập hợp source code. Ứng dụng còn phụ thuộc vào tập package plugin đã cài, plugin thực sự được bật ở frontend/backend, các cấu hình mà từng package công bố và bộ file cấu hình theo môi trường triển khai. Một thay đổi nhỏ như thêm plugin CI/CD, nâng phiên bản plugin Catalog hoặc xóa một integration có thể khiến cấu hình cũ không còn hợp lệ, frontend nhận nhầm secret, backend thiếu endpoint hoặc Docker image không đóng gói đủ package.

Trước khi đóng gói, CI cần kiểm tra **schema cấu hình được hợp nhất từ đúng tập package** và **tập plugin thực tế được cài, đăng ký và build**. Hai việc này liên quan nhưng không thay thế nhau: `config:check` xác thực cấu hình tĩnh theo schema, còn việc plugin có thật sự được cài và nạp vào app hay không phải được kiểm tra qua package graph, registration/discovery, type check, test và build.

Bài học thuộc chương **Tích hợp CI/CD** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; các plugin CI/CD, SCM, deployment và monitoring cần được cấu hình đồng bộ để portal phản ánh đúng quy trình phát triển phần mềm. Sau bài này, bạn có thể:

- Giải thích cách Backstage thu thập và hợp nhất config schema từ plugin/package.
- Khai báo schema bằng TypeScript .d.ts hoặc JSON Schema trong package.json.
- Xác minh schema file được đóng gói cùng package.
- Lập inventory frontend plugin, backend plugin và backend module.
- Phân biệt package đã cài, plugin đã đăng ký và plugin thực sự được discover.
- Kiểm tra cấu hình mặc định cùng các file cấu hình production/staging.
- Dùng config:check với --strict, --lax, --frontend, --package và nhiều --config.
- Dùng config:schema, config:print và config:docs để điều tra lỗi.
- Kiểm tra lockfile và tập dependency trước khi tạo artifact.
- Xây dựng CI gate cho lint, type checking, tests, config validation và build.
- Phát hiện cấu hình thừa, plugin thiếu, schema sai phiên bản và secret bị lộ.
- Thiết lập tiêu chí chặn release khi tập plugin và cấu hình không nhất quán.

## 2. Vì sao phải kiểm tra schema cùng tập plugin?

### 2.1. Plugin đóng góp cấu hình vào schema tổng

Mỗi plugin hoặc package Backstage có thể công bố một phần config schema. Trong lúc validation, Backstage CLI thu thập schema từ các package trong repository và dependency thuộc Backstage ecosystem, sau đó ghép thành schema tổng để kiểm tra cấu hình.

Ví dụ:

- Catalog đóng góp các key trong namespace catalog.
- Scaffolder đóng góp các key trong namespace scaffolder.
- TechDocs đóng góp cấu hình builder, publisher hoặc generator.
- SCM integration đóng góp cấu hình host, URL và credential.
- Plugin CI/CD có thể đóng góp cấu hình endpoint, project, organization hoặc webhook.
- Package nội bộ có thể đóng góp namespace riêng như platformHealth hoặc deploymentInsights.

Khi plugin được thêm hoặc xóa, tập schema có thể thay đổi. Cấu hình hợp lệ với bộ plugin trước đó chưa chắc hợp lệ sau khi dependency graph thay đổi.

### 2.2. Ba tập hợp cần đồng bộ

| Tập hợp | Chứa gì? | Cách kiểm tra |
| --- | --- | --- |
| Package set | Package frontend/backend, plugin, module và dependency | package.json, workspace manifest và lockfile |
| Runtime plugin set | Plugin được app discover/import hoặc backend đăng ký | app.packages, frontend imports, backend.add(...) |
| Configuration set | Các key và giá trị cấu hình theo môi trường | app-config*.yaml và config schema đã hợp nhất |

Một package có thể nằm trong package.json nhưng chưa được đăng ký vào backend. Một frontend plugin có thể được cài nhưng chưa được đặt vào page hoặc entity layout. Một config key có thể còn sót sau khi package đã bị xóa. Vì vậy, cần kiểm tra cả ba tập hợp.

### 2.3. Luồng kiểm tra trước khi đóng gói

```mermaid
flowchart TD
    A[Pull request thay đổi plugin hoặc config] --> B[Đọc workspace manifest và lockfile]
    B --> C[Lập inventory frontend/backend plugins]
    C --> D[Thu thập schema từ package graph]
    D --> E[config:check strict với mọi config môi trường]
    E --> F[Kiểm tra frontend config visibility]
    F --> G[Lint, type check và tests]
    G --> H[Build toàn bộ package]
    H --> I[Đóng gói backend bundle / container image]
    I --> J[Smoke test artifact]
```

Nếu bước validation schema thất bại, CI dừng trước khi đóng gói. Nếu config hợp lệ nhưng plugin registration hoặc build thất bại, CI cũng không phát hành artifact.

## 3. Cách Backstage thu thập config schema

### 3.1. Package nào đóng góp schema?

Backstage CLI thu thập schema từ package và dependency trong repository thuộc Backstage ecosystem, bao gồm root package và dependency bắc cầu. Theo tài liệu hiện hành, package thường được nhận diện nếu có ít nhất một dependency trong namespace @backstage hoặc khai báo trường configSchema ở cấp cao nhất của package.json; quy tắc nhận diện này có thể thay đổi theo phiên bản.

Schema của package được khai báo tại một điểm vào duy nhất là configSchema trong package.json. Giá trị có thể là schema JSON inline hoặc đường dẫn tương đối tới file .json hay .d.ts.

Điều này có hai hệ quả:

1. Thêm plugin package có thể bổ sung schema mới vào lần validation kế tiếp.
2. Nếu package cần schema nhưng schema không được khai báo hoặc file không có trong package artifact, cấu hình plugin có thể không được kiểm tra như mong muốn.

### 3.2. Schema TypeScript trong config.d.ts

Ví dụ package CI/CD có cấu hình riêng cho GitHub Actions provider:

```ts
export interface Config {
  ciIntegration: {
    githubActions: {
      baseUrl: string;
      organization: string;

      /**
       * Token dùng ở backend.
       * @visibility secret
       */
      token: string;

      pollIntervalSeconds?: number;
    };
  };
}
```

TypeScript schema cần export một Config interface. Field bắt buộc và optional phải phản ánh đúng hợp đồng mà plugin sử dụng. Không khai báo một field là optional trong schema nếu plugin luôn gọi getString() và yêu cầu field đó ở runtime.

Các annotation visibility có ý nghĩa với việc phân phối config sang frontend:

- frontend: giá trị có thể được gửi tới frontend.
- backend: chỉ backend; đây là mặc định.
- secret: chỉ backend và được xử lý thận trọng hơn trong một số ngữ cảnh.
- @deepVisibility secret: áp dụng visibility xuống toàn bộ object con.

Không đánh dấu credential là frontend. Visibility không phải secret manager; secret production vẫn cần được inject từ secret store hoặc environment của runtime.

### 3.3. Đăng ký schema trong package.json

Ví dụ metadata package:

```json
{
  "name": "@internal/plugin-ci-integration-backend",
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

Nếu package được publish, phải đưa config.d.ts vào files để file được đưa vào package artifact. Nếu file không được publish, consumer có thể cài plugin nhưng không nhận được schema đóng góp từ package đó.

configSchema có thể trỏ tới file JSON Schema. Ví dụ:

```json
{
  "$schema": "https://backstage.io/schema/config-v1",
  "type": "object",
  "properties": {
    "ciIntegration": {
      "type": "object",
      "properties": {
        "githubActions": {
          "type": "object",
          "properties": {
            "baseUrl": {
              "type": "string"
            },
            "organization": {
              "type": "string"
            },
            "token": {
              "type": "string",
              "visibility": "secret"
            }
          },
          "required": [
            "baseUrl",
            "organization",
            "token"
          ]
        }
      }
    }
  },
  "required": ["ciIntegration"]
}
```

JSON Schema dùng dialect mở rộng của Backstage dựa trên JSON Schema Draft-07 và khai báo meta-schema https://backstage.io/schema/config-v1 để hỗ trợ validation và autocomplete. Không tự tạo một schema độc lập không theo dialect này nếu muốn dùng annotation visibility của Backstage.

### 3.4. Schema được hợp nhất như thế nào?

Mỗi package đóng góp một phần schema; Backstage CLI ghép các phần thành schema tổng. Khi có nhiều package khai báo cùng một key, các định nghĩa phải tương thích. Ví dụ, một package đánh dấu field là frontend trong khi package khác đánh dấu cùng field là secret có thể gây lỗi khi hợp nhất.

Nên phân chia namespace theo trách nhiệm và tránh nhiều plugin cùng sở hữu một key. Nếu một cấu hình dùng chung cho nhiều package, xác định package sở hữu schema và để package khác tiêu thụ theo hợp đồng đó.

### 3.5. Schema không chứng minh plugin đã được nạp

config:check có thể thành công dù một plugin đã cài nhưng chưa được đăng ký vào runtime. Ngược lại, plugin đã đăng ký nhưng thiếu schema có thể khiến cấu hình của nó không được kiểm tra đầy đủ.

Do đó:

- Schema validation xác nhận cấu trúc và kiểu dữ liệu.
- Package graph xác nhận dependency có trong workspace.
- Plugin registration/discovery xác nhận runtime có nạp feature.
- Type check, tests và build xác nhận code có thể compile, hoạt động và đóng gói.

Không dùng một lệnh config:check làm bằng chứng duy nhất rằng plugin set hoàn chỉnh.

## 4. Lập inventory tập plugin trước khi build

### 4.1. Phân biệt frontend và backend package

Backstage app thường tổ chức theo Yarn workspaces:

| Vị trí thường gặp | Nội dung |
| --- | --- |
| packages/app | Frontend app và frontend plugin dependencies |
| packages/backend | Backend app và backend plugin dependencies |
| plugins/* | Plugin nội bộ hoặc module được phát triển trong repository |
| Root package.json | Workspace scripts, tooling và dependency chung |

Frontend UI plugin thường được thêm vào packages/app; backend plugin được thêm vào packages/backend. Không thêm plugin frontend vào backend package chỉ vì tên package có chữ plugin, và ngược lại.

### 4.2. Frontend plugin với feature discovery

New Frontend System có thể tự động discover plugin từ dependency của app package. Cấu hình thường dùng:

```yaml
app:
  packages: all
```

Khi feature discovery được bật, thêm package vào dependency của packages/app là bước chính để app nhận diện plugin. Tuy nhiên, plugin vẫn cần được cấu hình hoặc đặt vào page, route, entity tab hay extension phù hợp nếu plugin không tự xuất hiện độc lập.

Với app sử dụng frontend system cũ hoặc không bật feature discovery, plugin có thể được import thủ công trong packages/app/src/App.tsx và gắn vào route/page. CI cần kiểm tra đúng cơ chế mà repository đang sử dụng.

### 4.3. Backend plugin với New Backend System

Backend plugin cần được cài trong backend workspace và đăng ký vào backend instance. Ví dụ:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

Backend module mở rộng một plugin cũng cần được cài và thêm vào backend instance. Nếu package nằm trong dependency nhưng không được add, extension point của plugin đích có thể không nhận module.

Với legacy backend system, plugin có thể được tích hợp qua router hoặc backend factory cũ. Không trộn ví dụ New Backend System vào repository legacy mà chưa kiểm tra hướng migration.

### 4.4. Bảng inventory cho CI/CD portal

Một inventory đơn giản giúp reviewer đối chiếu package, runtime registration và config namespace:

| Chức năng | Frontend package | Backend package | Config namespace / nguồn |
| --- | --- | --- | --- |
| Software Catalog | @backstage/plugin-catalog | @backstage/plugin-catalog-backend | catalog |
| Software Templates | @backstage/plugin-scaffolder | @backstage/plugin-scaffolder-backend | scaffolder |
| TechDocs | @backstage/plugin-techdocs | @backstage/plugin-techdocs-backend | techdocs |
| CI/CD integration | Plugin CI/CD đang dùng | Backend provider tương ứng | Namespace do plugin công bố |
| SCM integration | Component UI dùng SCM | SCM integration/provider | integrations và plugin-specific config |
| Kubernetes | Plugin Kubernetes UI | Kubernetes backend provider | kubernetes |

Đây là inventory minh họa, không phải danh sách bắt buộc cho mọi Backstage app. Tên package và config namespace cần lấy từ phiên bản plugin thực tế đang cài.

### 4.5. Kiểm tra dependency và lockfile

Plugin set được xác định từ dependency graph, workspace manifests và registration code. Trước khi build:

- Xác nhận package được thêm vào đúng workspace.
- Xác nhận phiên bản plugin tương thích với Backstage version đang dùng.
- Kiểm tra peerDependencies và dependency trùng phiên bản.
- Kiểm tra package nội bộ có đúng backstage.pluginId/role nếu dự án sử dụng metadata này.
- Kiểm tra lockfile đã được cập nhật theo package manifests.
- Dùng chế độ immutable của package manager để CI không tự sửa lockfile.

Ví dụ với Yarn:

```bash
yarn install --immutable
```

Lệnh này làm CI thất bại nếu lockfile không phản ánh manifest hiện tại. Với repository dùng Yarn Classic, dùng chế độ frozen lockfile tương ứng theo cấu hình repo. Không thay package manager hoặc version chỉ trong một pipeline job.

## 5. Kiểm tra cấu hình theo schema

### 5.1. Lệnh config:check cơ bản

Giả sử plugin CI/CD khai báo schema ở namespace `ciIntegration`, cấu hình tương ứng có thể là:

```yaml
ciIntegration:
  githubActions:
    baseUrl: https://api.github.com
    organization: platform-engineering
    token: ${GITHUB_TOKEN}
    pollIntervalSeconds: 30
```

Giá trị token được lấy từ environment của runtime. Không commit token thật vào file YAML.

Từ root của Backstage repository:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml
```

config:check xác nhận static configuration có thể được load và khớp với schema được thu thập từ package trong repository. Với --strict, CLI kiểm tra lỗi cấu hình và từ chối các key không có trong schema.

Điều này giúp phát hiện:

- Gõ sai tên key.
- Key của plugin đã bị gỡ.
- Cấu hình không đúng kiểu dữ liệu.
- Thiếu field bắt buộc.
- Package không còn đóng góp schema cho key đang cấu hình.
- Schema conflict giữa các package.

### 5.2. Kết hợp --lax và --strict trong CI

CI thường không có secret production. Có thể dùng:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Ý nghĩa:

- --lax: không yêu cầu environment variable phải được resolve trong lúc kiểm tra.
- --strict: yêu cầu cấu trúc config khớp schema và không chứa key ngoài schema.
- Nhiều --config: kiểm tra cấu hình sau khi ghép các file theo thứ tự truyền vào CLI.

--lax không làm mất kiểm tra schema. Tuy nhiên, nó cũng có nghĩa CI không chứng minh được secret thật đã tồn tại hoặc có giá trị hợp lệ. Kiểm tra sự hiện diện của secret và quyền truy cập external service cần một bước riêng ở môi trường deploy/smoke test.

### 5.3. Kiểm tra mọi environment overlay

Nếu production runtime load app-config.yaml, app-config.production.yaml và một file riêng cho cluster, CI cần truyền đúng tập file đó:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml \
  --config app-config.cluster.yaml
```

Không chỉ kiểm tra file base. Một overlay có thể ghi đè giá trị đúng bằng kiểu dữ liệu sai, hoặc còn giữ một key đã bị plugin gỡ bỏ.

Thứ tự file phải giống thứ tự mà command khởi động app/backend sử dụng. Đường dẫn --config được phân giải theo working directory của process chạy CLI; vì vậy nên chạy command từ root repository hoặc chỉ rõ đường dẫn tương ứng.

### 5.4. Kiểm tra frontend visibility

Chạy validation riêng cho phần cấu hình frontend:

```bash
yarn backstage-cli config:check --lax --strict --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Lệnh này chỉ kiểm tra frontend configuration. Vẫn cần chạy validation đầy đủ cho cấu hình backend.

Có thể in phần cấu hình frontend để xem giá trị nào được đưa ra client:

```bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Không dùng --with-secrets trong CI log hoặc artifact công khai. Kết quả config:print có thể chứa URL, hostname hoặc thông tin môi trường; hãy kiểm soát quyền truy cập artifact nếu lưu lại.

### 5.5. Kiểm tra package cụ thể

Khi một package đóng góp schema lớn, có thể kiểm tra riêng schema của package bằng --package:

```bash
yarn backstage-cli config:check --lax --strict \
  --package @internal/plugin-ci-integration-backend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Tên package phải trùng tên trong package.json. Kiểm tra package riêng hữu ích để chẩn đoán, nhưng không thay thế lần validation toàn app vì cấu hình production cuối cùng là hợp nhất từ nhiều package.

## 6. Dùng các lệnh CLI để điều tra schema

### 6.1. In schema tổng

Dùng config:schema để xem schema mà CLI đã thu thập:

```bash
yarn backstage-cli config:schema --format yaml
```

Có thể giới hạn một package:

```bash
yarn backstage-cli config:schema \
  --package @internal/plugin-ci-integration-backend \
  --format json
```

Khi dùng output trong pipeline, thêm --silent cho Yarn nếu output của Yarn làm nhiễu JSON/YAML. Schema tổng giúp xác nhận plugin package đã đóng góp config key hay chưa.

### 6.2. In cấu hình đã resolve

config:print hiển thị static configuration sau khi ghép file và dùng schema từ các package local:

```bash
yarn backstage-cli config:print \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Dùng lệnh này để tìm hiểu giá trị nào đang thắng sau merge, đặc biệt khi cùng một key xuất hiện ở nhiều file. Mặc định không yêu cầu in secret; không thêm --with-secrets vào log.

### 6.3. Sinh tài liệu cấu hình

config:docs mở trang tài liệu tham chiếu của schema cấu hình local:

```bash
yarn backstage-cli config:docs
```

Có thể giới hạn theo package:

```bash
yarn backstage-cli config:docs \
  --package @internal/plugin-ci-integration-backend
```

Đây là công cụ hữu ích cho developer/reviewer khi cần biết plugin công bố key nào, mô tả field và visibility. Không phải bước validation chính trong CI vì nó mở tài liệu để người dùng xem.

### 6.4. Tìm cấu hình deprecated

Có thể dùng tùy chọn --deprecated khi kiểm tra cấu hình:

```bash
yarn backstage-cli config:check --deprecated \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Rà soát các key deprecated trước khi nâng cấp plugin hoặc Backstage version. Nếu một key đã bị loại bỏ, cập nhật config và plugin version đồng bộ; không tắt strict validation để bỏ qua cảnh báo.

## 7. Kiểm tra package config schema trước khi publish

### 7.1. Schema file có trong package artifact

Một lỗi thường gặp là package chạy trong monorepo vì file schema có mặt ở source tree, nhưng khi publish lại bị loại khỏi tarball. Kiểm tra files trong package.json:

```json
{
  "files": [
    "dist",
    "config.d.ts",
    "README.md"
  ],
  "configSchema": "config.d.ts"
}
```

Sau khi package build/prepack, xác nhận tarball có file schema. Có thể dùng package manager pack/dry-run hoặc kiểm tra danh sách file trong artifact theo script của repository. Đừng giả định file nằm trong source tree đồng nghĩa nó có trong package được publish.

### 7.2. Schema phải khớp runtime access

Ví dụ schema yêu cầu baseUrl và token:

```ts
export interface Config {
  ciIntegration: {
    provider: {
      baseUrl: string;
      token: string;
    };
  };
}
```

Runtime code phải đọc đúng path:

```ts
const providerConfig = config.getConfig('ciIntegration.provider');
const baseUrl = providerConfig.getString('baseUrl');
const token = providerConfig.getString('token');
```

Nếu schema khai báo ciIntegration.githubActions.token nhưng runtime đọc ciIntegration.provider.token, validation có thể thành công với một cấu hình mà plugin không đọc được. Kiểm tra schema và code path trong cùng pull request.

### 7.3. Optional, default và required

Chỉ khai báo field bắt buộc nếu plugin thực sự cần field đó để khởi động hoặc thực hiện chức năng. Nếu field optional có default trong code, mô tả default trong schema và tài liệu cấu hình để operator biết hành vi.

Không dùng default giả để làm cho CI xanh khi endpoint/credential thực tế là bắt buộc. Với credential, schema chỉ xác nhận field được khai báo; nó không xác minh token còn hiệu lực hoặc có scope đúng.

### 7.4. Visibility phải nhất quán

Nếu một plugin cần hiển thị baseUrl cho frontend nhưng token chỉ dành cho backend:

```ts
export interface Config {
  ciIntegration: {
    provider: {
      /** @visibility frontend */
      baseUrl: string;

      /** @visibility secret */
      token: string;
    };
  };
}
```

Không đặt @deepVisibility frontend ở parent chứa cả token. Kiểm tra bằng config:check --frontend và config:print --frontend để phát hiện config schema conflict hoặc visibility ngoài ý muốn.

## 8. Xây dựng CI pipeline trước khi đóng gói

### 8.1. Các gate nên có

Tài liệu CI của Backstage đề xuất kiểm tra lint, type checking, tests, deprecated API usage, build và config validation. Docker image build có thể là bước bổ sung tùy thời gian CI.

| Gate | Lệnh | Mục đích |
| --- | --- | --- |
| Dependency integrity | yarn install --immutable | Lockfile khớp manifests |
| Lint | yarn backstage-cli repo lint | Chất lượng code toàn monorepo |
| Type check | yarn tsc:full | Kiểm tra TypeScript đầy đủ |
| Tests | yarn backstage-cli repo test | Kiểm thử các package |
| Deprecations | yarn backstage-cli repo list-deprecations | Phát hiện API Backstage deprecated |
| Config | yarn backstage-cli config:check --lax --strict ... | Kiểm tra config theo schema tổng |
| Build | yarn build:all | Build các package và backend bundle |
| Image | yarn build-image | Kiểm tra Docker image nếu repo có script |

Tên script có thể khác giữa các Backstage release hoặc repository đã tùy biến. Dùng script được khai báo trong root package.json và hướng dẫn của version đang cài.

### 8.2. Ví dụ các bước CI

Ví dụ job dạng shell steps cho một pipeline CI:

```yaml
steps:
  - name: Install dependencies
    run: yarn install --immutable

  - name: Validate configuration
    run: |
      yarn backstage-cli config:check --lax --strict \
        --config app-config.yaml \
        --config app-config.production.yaml

  - name: Validate frontend configuration
    run: |
      yarn backstage-cli config:check --lax --strict --frontend \
        --config app-config.yaml \
        --config app-config.production.yaml

  - name: Lint
    run: yarn backstage-cli repo lint

  - name: Type check
    run: yarn tsc:full

  - name: Tests
    run: yarn backstage-cli repo test

  - name: Check deprecated APIs
    run: yarn backstage-cli repo list-deprecations

  - name: Build packages
    run: yarn build:all

  - name: Build image
    run: yarn build-image
```

Đây là phần steps minh họa; pipeline thực tế cần có checkout, Node/Yarn setup, cache và cấu hình artifact theo nền tảng CI đang dùng. Nếu Docker build chậm, có thể chạy ở merge vào nhánh chính hoặc release pipeline.

### 8.3. Không đưa secret vào validation log

--lax cho phép CI kiểm tra schema khi secret environment chưa được inject. Nếu muốn xác minh secret có tồn tại ở deployment, thực hiện preflight trong môi trường có secret manager:

- Kiểm tra biến môi trường có tồn tại mà không in giá trị.
- Kiểm tra secret version và trạng thái rotation.
- Kiểm tra identity của workload có quyền đọc secret.
- Smoke test kết nối external provider bằng credential đã inject.
- Không upload config đã resolve chứa secret thành artifact.

Build artifact có thể được tái sử dụng giữa staging và production nếu secret được inject lúc runtime. Không bake token vào Docker image hoặc static frontend bundle.

### 8.4. Kiểm tra plugin runtime sau build

Sau khi build:all thành công, vẫn cần smoke test artifact:

- Backend khởi động với config của môi trường test.
- Plugin backend mong đợi có route/health endpoint.
- Frontend render page hoặc extension của plugin.
- Catalog API hoạt động và trả dữ liệu.
- Scaffolder load template/action cần thiết.
- TechDocs backend/frontend kết nối publisher phù hợp.
- CI/CD plugin có thể gọi provider trong sandbox.
- Log khởi động không có lỗi plugin registration hoặc config parsing.

Không kiểm tra chỉ bằng HTTP 200 ở root page. Một plugin có thể không được đăng ký mà frontend app vẫn render được.

## 9. Xử lý lỗi validation và plugin mismatch

### 9.1. Key không được nhận diện

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Unknown config key | Key sai chính tả hoặc package schema không được thu thập | Kiểm tra namespace, configSchema, package dependency |
| Key thuộc plugin đã gỡ | Config còn sót sau khi xóa package | Xóa key hoặc cài lại plugin có chủ đích |
| Plugin cài nhưng schema không xuất hiện | Package thiếu configSchema hoặc file schema không được đóng gói | Kiểm tra package.json, files và package tarball |
| Config key không có trong runtime | Package có trong dependency nhưng plugin chưa được đăng ký/discover | Kiểm tra backend.add, app.packages hoặc frontend import |
| Missing required value | Field bắt buộc không có trong merged config | Kiểm tra base config và environment overlays |
| Sai kiểu dữ liệu | YAML string/number/boolean không khớp schema | Sửa type trong YAML |
| Schema merge conflict | Hai package khai báo cùng field với visibility/type không tương thích | Xác định package sở hữu key và thống nhất schema |
| Frontend config thiếu field | Field mặc định backend-only hoặc bị đánh dấu secret | Kiểm tra visibility và --frontend |
| CI pass nhưng runtime lỗi credential | --lax bỏ qua việc resolve env var | Kiểm tra secret ở deploy preflight |
| Plugin build lỗi sau install | Peer dependency hoặc phiên bản Backstage không tương thích | Kiểm tra package graph và lockfile |

### 9.2. Plugin có trong app nhưng không hiện UI

Kiểm tra:

1. Package đã nằm trong dependency của packages/app.
2. New Frontend System có app.packages: all nếu dùng feature discovery.
3. Nếu manual install, plugin được import và gắn vào route/page.
4. Plugin extension được cấu hình trong app.extensions nếu yêu cầu.
5. Browser console và backend log không có lỗi load module.
6. Config cần thiết có trong environment hiện tại.

Không thêm package dependency nhiều lần để chữa lỗi route hoặc extension registration.

### 9.3. Backend plugin không khởi động

Kiểm tra:

- Package có trong packages/backend.
- Backend feature được backend.add(import(...)) trong New Backend System.
- Backend module có đúng pluginId và được add cùng plugin đích.
- Plugin config schema được thu thập.
- Config required fields đã có.
- Service dependency được cung cấp.
- Integration credential có định dạng và quyền đúng.
- Không có duplicate plugin/module ID hoặc package version lệch.

### 9.4. Cấu hình hợp lệ nhưng chức năng CI/CD không chạy

Schema validation không kiểm tra endpoint có reachable hay token có quyền hay không. Kiểm tra tiếp:

- DNS, TLS và network egress.
- Token expiry, scopes và organization restrictions.
- Webhook secret và callback URL.
- Project/repository ID đúng.
- Provider API rate limit.
- Permission ở GitHub/GitLab/Jenkins/cloud.
- Plugin backend có route và scheduled task đã khởi tạo.
- Audit log của provider có ghi request hay không.

## 10. Bài thực hành: thêm plugin CI/CD và kiểm tra trước khi đóng gói

### Bối cảnh

Nhóm Platform Engineering thêm plugin CI/CD vào Developer Portal để hiển thị pipeline và build status. Plugin mới cần endpoint GitHub Actions, organization và token backend. Đồng thời, team thay đổi phiên bản Catalog và loại bỏ một integration cũ. Mục tiêu là ngăn pull request đóng gói app nếu schema, plugin set và cấu hình môi trường không còn khớp.

### Các bước thực hiện

1. Xác định Backstage version và package manager/version đang dùng.
2. Thêm frontend plugin CI/CD vào đúng app workspace.
3. Thêm backend plugin/provider vào đúng backend workspace.
4. Nếu dùng New Frontend System, xác minh feature discovery hoặc đăng ký plugin thủ công theo kiến trúc hiện tại.
5. Nếu dùng New Backend System, add backend plugin và module vào backend instance.
6. Xác nhận lockfile được cập nhật và yarn install --immutable chạy thành công.
7. Xác định package nào đóng góp config schema cho plugin CI/CD.
8. Thêm configSchema vào package metadata và đưa file schema vào files nếu package được publish.
9. Khai báo endpoint, organization và token trong schema; đánh dấu token là secret.
10. Thêm cấu hình plugin vào app-config.yaml và file production overlay.
11. Chạy config:schema để xác minh schema plugin đã được thu thập.
12. Chạy config:check --lax --strict với đầy đủ config file.
13. Chạy config:check --frontend để kiểm tra cấu hình gửi ra browser.
14. Chạy config:print --frontend và xác nhận token không xuất hiện.
15. Chạy config:docs để reviewer xem tài liệu schema.
16. Thử thêm một key sai chính tả và xác minh strict validation thất bại.
17. Thử xóa plugin package nhưng giữ config key và xác minh CI phát hiện key không được schema nhận diện.
18. Thử cài plugin nhưng bỏ bước đăng ký runtime; xác minh smoke test phát hiện plugin không hoạt động.
19. Chạy lint, type check và tests.
20. Chạy build:all và tạo Docker image.
21. Khởi động artifact trong môi trường test và kiểm tra Catalog, Scaffolder, TechDocs và CI/CD page.
22. Kiểm tra log, secret và audit event; không để credential trong frontend bundle hoặc image.
23. Ghi lại plugin inventory, schema owner, config files và release evidence.

### Tiêu chí hoàn thành

- Package plugin được thêm vào đúng frontend/backend workspace.
- Plugin được discover hoặc đăng ký đúng với frontend/backend system của repository.
- Lockfile nhất quán với package manifests.
- Config schema được thu thập từ package graph.
- Schema file được đưa vào package artifact nếu cần publish.
- config:check --strict chạy thành công với tất cả config overlays.
- --lax chỉ được dùng cho validation khi CI chưa có secret runtime.
- Frontend config không chứa credential backend.
- Key không có schema và schema conflict đều bị phát hiện.
- Lint, type check, tests và build đều thành công.
- Smoke test xác nhận plugin có mặt trong artifact.
- Có inventory plugin và evidence cho release.

### Câu hỏi tự kiểm tra

1. Vì sao Backstage hợp nhất schema từ nhiều package?
2. configSchema trong package.json có vai trò gì?
3. Vì sao cần đưa config.d.ts vào trường files khi publish package?
4. config:check --strict phát hiện những loại lỗi nào?
5. --lax thay đổi hành vi validation ra sao?
6. Vì sao phải truyền tất cả file config production vào CLI?
7. config:check --frontend có thay thế validation toàn app không?
8. config:schema giúp xác định plugin đã đóng góp schema như thế nào?
9. Vì sao package đã cài không đồng nghĩa plugin đã được đăng ký runtime?
10. New Frontend System dùng feature discovery ra sao?
11. Backend plugin cần được thêm vào backend instance bằng cách nào?
12. Vì sao lockfile phải được kiểm tra ở CI?
13. Vì sao config validation không chứng minh token external còn hiệu lực?
14. Smoke test sau build cần kiểm tra những chức năng nào?

## 11. Nguyên tắc kiểm tra schema và plugin set trước khi đóng gói

- Giữ package set, runtime plugin set và configuration set đồng bộ.
- Thêm frontend plugin vào đúng app workspace và backend plugin vào đúng backend workspace.
- Xác minh plugin được discover/import hoặc đăng ký vào backend instance.
- Định nghĩa config schema trong package sở hữu cấu hình.
- Đóng gói file schema cùng package khi publish.
- Dùng config:schema, config:docs và config:print để điều tra.
- Chạy config:check --strict với tất cả file cấu hình được deploy.
- Dùng --lax trong CI khi chưa inject environment secrets; kiểm tra secret riêng ở deployment.
- Chạy frontend-only config validation để rà visibility.
- Không ghi secret vào frontend bundle, log hoặc Docker image.
- Dùng immutable install để xác minh lockfile.
- Chạy lint, type check, tests, deprecation scan và build trước packaging.
- Smoke test artifact để xác nhận plugin thực sự hoạt động.
- Chặn release khi schema, package graph, plugin registration hoặc config environment không khớp.

## Tài liệu tham khảo

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): các gate lint, type check, tests, config validation và build.
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): thu thập schema từ package, configSchema, .d.ts, JSON Schema và visibility.
- [Backstage — Config Module](https://backstage.io/docs/tooling/cli/module-config/): config:check, config:schema, config:print, config:docs và các CLI options.
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/): thêm frontend plugin vào workspace và feature discovery.
- [Backstage — Package Metadata](https://backstage.io/docs/tooling/package-metadata/): metadata package trong Backstage ecosystem.
- [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/next/conf/writing/): nhiều file cấu hình và cách chọn config bằng --config.
- [Backstage — Static Configuration](https://backstage.io/docs/conf/): schema validation, config reading và visibility.
- [Backstage — Commands](https://backstage.io/docs/tooling/cli/commands/): danh sách lệnh Backstage CLI.
