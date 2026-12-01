# Tái tạo môi trường lập trình từ cấu hình có phiên bản

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **tái tạo môi trường lập trình (reproducible development environment)** là gì, khác với việc chỉ lưu một README hướng dẫn cài đặt và khác với mục tiêu **hermetic build** hoặc bản build giống nhau từng byte.
2. Xác định những thành phần phải **khai báo, khóa phiên bản và lưu trong hệ thống quản lý mã nguồn**: runtime, build tool, package dependencies, container image, dịch vụ phụ trợ và script chuẩn.
3. Xây một ví dụ môi trường dựa trên **Dev Containers, Docker Compose, manifest và lockfile**, có thể dùng làm điểm khởi đầu cho local hoặc remote workspace.
4. Thiết kế quy trình **bootstrap, doctor, reset, rebuild, nâng cấp** và phân biệt cấu hình có thể tái tạo với state/credential không nên đưa vào Git.
5. Đồng bộ hành vi **local development, remote workspace và CI** qua hợp đồng công cụ, dữ liệu mẫu và bài kiểm tra chấp nhận.
6. Triển khai guardrail chống environment drift và rủi ro supply chain; đo **time to ready, bootstrap success, parity failures** và trải nghiệm developer trong Internal Developer Platform (IDP).

## 1. Vì sao “setup theo README” thường không tái tạo được?

Một lập trình viên mới bắt đầu làm việc với `checkout-api`. README yêu cầu “cài Node.js, PostgreSQL rồi chạy install”. Người A dùng Node.js 20 và pnpm, người B dùng Node.js 22 và npm, CI chạy image khác, còn database trên mỗi máy có extension và dữ liệu mẫu khác nhau. Cùng source code nhưng kết quả build/test không nhất quán:

- Một dependency mới được phát hành làm thay đổi cây package dù repository không đổi.
- Một hệ điều hành dùng native binary khác; đoạn code hoạt động trên Linux nhưng lỗi trên macOS ARM64.
- Lệnh cài package làm lockfile thay đổi ngoài dự kiến.
- Database cục bộ chưa chạy migration hoặc còn schema từ lần thử nghiệm trước.
- Công cụ format hoặc lint trên máy khác version so với CI.
- Developer cài được runtime nhưng không có credential tới registry nội bộ.

**Môi trường có thể tái tạo** là một hợp đồng cho phép người dùng bắt đầu từ **cùng revision của source và bộ đầu vào có kiểm soát**, thực hiện các bước được tài liệu hóa và đạt một **trạng thái dùng được đã định nghĩa**. Điều này không đòi hỏi mọi máy chạy cùng hệ điều hành hoặc mọi kết quả build luôn trùng bit; nó đòi hỏi nêu rõ **phạm vi hỗ trợ, những gì được khóa, những gì phải cung cấp từ bên ngoài và cách kiểm chứng thành công**.

Chủ đề thuộc chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun thiết kế Internal Developer Platform như **sản phẩm nội bộ**, nơi developer có thể tạo dịch vụ, cấp tài nguyên, triển khai theo golden path, kết hợp service catalog, template, self-service API, guardrail, vận hành và đo Developer Experience. Một môi trường tái tạo được giúp lời hứa “chọn template → mở repo → chạy được → sửa và test → đưa qua CI” trở thành quy trình có thể kiểm chứng, thay vì phụ thuộc vào máy và trí nhớ của một đồng nghiệp.

## 2. Tái tạo ở mức nào? Phân biệt các mục tiêu

| Khái niệm | Điều cam kết | Điều chưa tự bảo đảm |
|---|---|---|
| **Repeatable setup** | Chạy lại setup đã định nghĩa, không tạo lỗi hoặc side effect ngoài phạm vi | Phụ thuộc có cùng version không nếu tải mới |
| **Reproducible environment** | Với versioned inputs và phạm vi host công bố, toolchain/dependencies và checks đạt như mong đợi | Build output giống từng byte trên mọi hệ điều hành |
| **Deterministic build** | Với cùng điều kiện được kiểm soát, kết quả build ổn định | Không có network call, thời gian hệ thống hoặc dữ liệu ngoài |
| **Hermetic build** | Các input build được khai báo và cô lập, hạn chế phụ thuộc môi trường bên ngoài | Bảo mật tuyệt đối hoặc khả năng tái tạo toàn bộ dịch vụ runtime |
| **Bit-for-bit reproducible artifact** | Cùng input tạo artifact có cùng byte/hash | Có thể đạt với mọi compiler, archive metadata hoặc toolchain |
| **Portable development workflow** | Cùng lệnh/cách làm trên local và remote trong phạm vi hỗ trợ | Cùng hiệu năng, network và tài nguyên trên mọi thiết bị |

Ví dụ: khi hai developer dùng cùng **Node major/minor, pnpm và lockfile**, họ có thể cài cùng package graph. Tuy nhiên, native addons, kiến trúc CPU, môi trường mạng và dữ liệu test vẫn có thể khiến kết quả khác nhau. Để nâng mức tái tạo, phải nêu cụ thể **đầu vào, platform và phép kiểm chứng**, không chỉ nói “đã dùng Docker”.

### 2.1. Tính tái tạo phải được đo bằng tác vụ

Một bộ tiêu chí chấp nhận thực tế cho `checkout-api`:

1. Mở source ở một commit đã biết trên host được hỗ trợ.
2. Cài toolchain và dependencies **không thay đổi lockfile**.
3. Khởi động PostgreSQL development với schema từ migration và fixture tổng hợp.
4. Chạy linter, unit tests và integration smoke test thành công.
5. Khởi động API và nhận phản hồi từ endpoint kiểm tra cục bộ.
6. Tạo pull request để CI chạy cùng hợp đồng test/build.

Chính **những kết quả quan sát được** mới chứng minh môi trường sẵn sàng cho nhiệm vụ, không phải việc container đã chạy hay terminal đã mở.

## 3. Những lớp đầu vào phải được phiên bản hóa

Một dự án thường cần nhiều lớp cấu hình. Nếu chỉ pin runtime nhưng để mặc package manager hoặc base image, môi trường vẫn có thể trôi.

| Lớp | Ví dụ input | Nơi duy trì | Kiểm soát cần có |
|---|---|---|---|
| **Source** | Git commit, branch, monorepo subpath | SCM | SHA/ref có thẩm quyền, quyền truy cập |
| **Runtime** | JDK, Node.js, Python, Go | Toolchain manifest / image | Version policy rõ, kiểm tra drift |
| **Build tool** | Gradle Wrapper, Maven Wrapper, pnpm, uv | Repository + platform profile | Wrapper hoặc version pin được xác minh |
| **Direct dependencies** | Library/framework trong manifest | Package manifest | Constraints được review |
| **Transitive dependencies** | Toàn cây dependency | Lockfile, integrity/checksum | Cài từ lock trong CI và local |
| **OS packages / binaries** | Compiler, libc, shell, C library | Dev image/Dockerfile/Nix manifest | Image digest/derivation, trusted sources |
| **Container base image** | Dev image, service image | Dockerfile/profile | Chọn version/digest, quy trình cập nhật |
| **Development services** | PostgreSQL, Redis, message broker | Compose, scripts, ephemeral sandbox | Image version, schema migration, data fixture |
| **Editor defaults** | EditorConfig, extensions, formatter | Repository hoặc profile | Dùng cùng formatter/test contract |
| **Commands** | setup, doctor, test, build, reset | Scripts/Makefile/task runner | Có entrypoint ổn định và exit code rõ |
| **CI agreement** | Runner image, tool versions, test sequence | CI workflow/runner config | Kiểm tra cùng source of truth |
| **Access policy** | Registry/SCM authorization, sandbox quota | IAM, policy service | Quyền cấp theo identity, không lưu secret trong Git |

**Không phải mọi thứ đều phải nằm trong một file.** Một Dockerfile quản lý OS/toolchain image; package manager giải thư viện; Compose mô tả service; script migration xử lý schema. Tính tái tạo đến từ **mối quan hệ có thể kiểm tra giữa các file** và một hợp đồng rõ ràng, không phải tạo file YAML khổng lồ chứa mọi cấu hình.

### 3.1. Khai báo, khóa và quan sát là ba việc khác nhau

- **Declare:** manifest nêu “cần package X trong một constraint”.
- **Lock:** lockfile hoặc digest cố định lựa chọn đã resolve.
- **Verify:** cài, build, test và kiểm tra nguồn/độ đúng thực tế.

Ví dụ `package.json` với range `^5.0.0` không khóa dependency gián tiếp. `pnpm-lock.yaml` được commit và cài bằng chế độ frozen giúp kiểm soát cách resolve, nhưng vẫn cần registry tin cậy, hỗ trợ kiến trúc và kiểm tra bảo mật.

### 3.2. Dữ liệu nào không nên phiên bản hóa như mã nguồn?

- Token, password, certificate private key, cloud credentials và secret theo người dùng.
- Dữ liệu production, thông tin cá nhân hoặc dataset bị ràng buộc quyền truy cập.
- Cache, node_modules, virtualenv local, thư mục build và log biến đổi liên tục.
- Trạng thái đang chạy của container/VM, IP động hoặc địa chỉ private chỉ có tại một môi trường.
- Bản sao database thử nghiệm chứa dữ liệu bất kỳ của một người.

Thay vào đó, hãy lưu **schema và tên biến**, dữ liệu fixture an toàn, cơ chế cấp secret, tool để tạo state và quy tắc retention/cleanup.

## 4. Định nghĩa một “development environment contract” cho IDP

Trước khi chọn Dev Containers hay Nix, đội nền tảng cần đặt hợp đồng cho từng **project type**.

| Thành phần hợp đồng | Câu hỏi |
|---|---|
| Project/profile ID | Đây là TypeScript API, Java worker, Python service hay IaC project nào? |
| Source inputs | Repository, subpath, commit/ref nào là đầu vào? |
| Supported platforms | Linux x86_64, macOS ARM64, Windows/WSL2, remote Linux có được hỗ trợ? |
| Toolchain | Runtime và package/build manager nào, được pin ra sao? |
| Dependencies | Lockfile, package registry, OS libs, security policy là gì? |
| Services | DB/queue/emulator nào, version, port, dataset/schema và readiness? |
| Bootstrap | Lệnh chuẩn bị môi trường lần đầu, có idempotent không? |
| Daily commands | run, test, test-int, lint, build, doctor và reset làm gì? |
| Secrets | Ai cấp, thời hạn và phạm vi, inject ở đâu, revoke thế nào? |
| Resource needs | CPU, RAM, disk, kiến trúc, GPU và network cần gì? |
| State policy | Cái gì persistent, cái gì ephemeral, backup/restore và reset scope? |
| Success criteria | Khi nào developer có thể bắt đầu sửa code và chạy test? |
| Support & lifecycle | Ai duy trì, cập nhật profile, sửa drift và xử lý ngoại lệ? |

Trong IDP, template tạo project có thể kèm **profile reference**. Service catalog lưu đường dẫn tới repo, owner, docs và môi trường được hỗ trợ; self-service API cấp remote workspace hoặc sandbox resource nếu cần. Nhưng profile chỉ mô tả **môi trường phát triển**, không tự cấp quyền production.

### 4.1. Ví dụ profile cấp nền tảng

Đây là **YAML do tổ chức tự thiết kế**, không phải schema có sẵn của Backstage, Dev Containers hay Kubernetes:

~~~yaml
apiVersion: platform.example/v1
kind: DevelopmentEnvironmentProfile
metadata:
  name: node-api
  version: "2026.12"
spec:
  projectType: backend-api
  owner: group:default/platform-developer-experience
  toolchain:
    runtime: nodejs
    policyChannel: organization-approved-node-lts
    packageManager: pnpm
    lockfileRequired: true
  workspace:
    localContainerSupported: true
    remoteSupported: true
    supportedArchitectures:
      - linux-amd64
      - linux-arm64
  commands:
    setup: pnpm install --frozen-lockfile
    test: pnpm test
    build: pnpm build
  services:
    - postgres
  security:
    approvedRegistriesOnly: true
    productionSecretsForbidden: true
  docs: https://example.org/platform/node-api-profile
~~~

Tên profile và các giá trị chỉ là ví dụ. Các công cụ thực tế phải được tích hợp riêng để đọc YAML này và áp chính sách; ghi nó vào repository **không tự khiến Node, pnpm hay Docker được cài**.

## 5. Một repository mẫu có thể tái tạo

Xét một TypeScript API giả định có PostgreSQL local. Cấu trúc tối thiểu:

~~~text
checkout-api/
  .devcontainer/
    devcontainer.json
    Dockerfile
  compose.dev.yaml
  package.json
  pnpm-lock.yaml          # sinh bởi pnpm, commit nguyên vẹn
  .env.example            # chỉ chứa giá trị development không bí mật
  .gitignore
  .editorconfig
  src/
  tests/
  db/
    migrations/
    fixtures/
  scripts/
    doctor.sh
    bootstrap.sh
  README.md
~~~

Điểm quan trọng: **Dockerfile/Dev Container, Compose, package manifest, lockfile, migration, fixture và scripts nằm cùng một revision Git**. Một người checkout commit đó có thể xem chính xác hợp đồng môi trường tại thời điểm code được phát triển. Các file phải được duy trì có người sở hữu, không được giả định rằng template tạo lần đầu sẽ tự bảo đảm mọi bản cập nhật sau này.

### 5.1. Dockerfile cho toolchain development

~~~dockerfile
# .devcontainer/Dockerfile
# Tag chỉ để minh họa. Khi dùng thật hãy xác minh base image,
# nguồn phát hành, architecture và cân nhắc pin digest.
FROM mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm

# Không ghi password, access token hoặc dữ liệu production vào image.
# Toolchain bổ sung phải lấy từ nguồn tin cậy, kiểm tra checksum
# và quản lý phiên bản nếu ảnh hưởng tính tái tạo.
~~~

Đây là **development image**, không nhất thiết giống production runtime image. Có thể chứa debugger, test runner, CLI và shell hỗ trợ developer, trong khi production image nên tối thiểu và áp quyền phù hợp.

**Lưu ý:** một tag image không phải khóa bất biến; registry có thể thay nội dung sau tag. Pin digest theo platform phù hợp giúp xác định image content, nhưng cần một cơ chế nâng cấp định kỳ để không giữ image nền lỗi thời có lỗ hổng.

### 5.2. Compose để cấp dịch vụ phụ trợ

~~~yaml
# compose.dev.yaml - local/dev only
services:
  app:
    build:
      context: .
      dockerfile: .devcontainer/Dockerfile
    command: sleep infinity
    volumes:
      - .:/workspace:cached
    working_dir: /workspace
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql://app_local:local_only@postgres:5432/app_local

  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: app_local
      POSTGRES_USER: app_local
      POSTGRES_PASSWORD: local_only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_local -d app_local"]
      interval: 5s
      timeout: 3s
      retries: 12
    volumes:
      - pg_dev:/var/lib/postgresql/data

volumes:
  pg_dev:
~~~

Ví dụ này dùng **mật khẩu cố định chỉ cho database phát triển cục bộ**, không được tái sử dụng trong staging/production hoặc hệ thống dùng chung. Postgres không expose cổng ra host trong mẫu này; ứng dụng trong Compose truy cập qua tên service `postgres`. Nếu host cần kết nối, có thể cấu hình port riêng chỉ bind localhost theo policy.

Những version trong ví dụ phục vụ học cấu trúc, **không xác nhận phiên bản hiện tại có hỗ trợ hoặc an toàn**. Team phải kiểm tra registry, khả năng đa kiến trúc và chu kỳ vá lỗi trước khi dùng.

### 5.3. Dev Container trỏ vào cùng cấu hình Compose

~~~json
{
  "name": "checkout-api-dev",
  "dockerComposeFile": ["../compose.dev.yaml"],
  "service": "app",
  "workspaceFolder": "/workspace",
  "shutdownAction": "stopCompose",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
  "customizations": {
    "vscode": {
      "extensions": ["dbaeumer.vscode-eslint"]
    }
  }
}
~~~

File `.devcontainer/devcontainer.json` mô tả **cách công cụ hỗ trợ Dev Containers mở service app**, chứ bản thân nó không chứng minh toàn bộ setup đã sẵn sàng. Lệnh `postCreateCommand` nên idempotent và không ghi secret. Cần xác minh runtime/base image có Corepack hoặc đường cài package manager được duyệt; phiên bản package manager phải khớp manifest.

Nếu Dev Container chạy trên remote workspace, `dockerComposeFile` và quyền dùng container engine phụ thuộc môi trường host remote. Không giả định remote cluster cho phép mount host Docker socket, chạy container privileged hoặc dùng Docker-in-Docker.

### 5.4. Manifest thư viện và lệnh chạy

Một `package.json` rút gọn có thể viết:

~~~json
{
  "name": "checkout-api",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "packageManager": "pnpm@9.15.4",
  "engines": {
    "node": ">=22 <23"
  },
  "scripts": {
    "dev": "tsx watch src/main.ts",
    "test": "vitest run",
    "build": "tsc -p tsconfig.json",
    "lint": "eslint ."
  },
  "dependencies": {
    "fastify": "5.2.0"
  },
  "devDependencies": {
    "typescript": "5.7.2",
    "tsx": "4.19.2",
    "vitest": "2.1.8",
    "eslint": "9.17.0"
  }
}
~~~

Số phiên bản **chỉ là dữ liệu minh họa**, không phải khuyến nghị cập nhật hoặc bảo đảm các package tương thích lẫn nhau. Ví dụ đầy đủ khi triển khai thật còn cần source code, TypeScript/ESLint configuration, test suite và lockfile sinh từ dependency resolution đã được kiểm tra.

**Không tự viết tay `pnpm-lock.yaml` trong tài liệu.** Lockfile phải được package manager tạo/cập nhật, đưa vào PR và commit cùng manifest. Với repo dùng `packageManager`, nên kiểm tra package manager active đúng version; `engines` mô tả range hỗ trợ, không tự buộc host chọn một bản Node patch cố định.

### 5.5. Chạy lại từ nguồn có phiên bản

Giả sử source đã được checkout và các yêu cầu container engine/Dev Container extension hợp lệ:

~~~bash
# Tại repository root: kiểm tra commit và tình trạng file
git status --short
git rev-parse HEAD

# Nếu không dùng IDE Dev Container, có thể chạy Compose trực tiếp
docker compose -f compose.dev.yaml build
docker compose -f compose.dev.yaml up -d

# Trong container app, tại /workspace, khi pnpm đã sẵn sàng
pnpm install --frozen-lockfile
pnpm test
pnpm build
~~~

Việc cài dependency trong container cần được thực thi **bên trong app service**; có thể dùng `docker compose -f compose.dev.yaml exec app ...` nếu không mở bằng Dev Container. Lệnh `git status` giúp thấy file thay đổi nhưng không thay cho việc ghi lại **commit SHA, image digest, toolchain version và lockfile hash** trong báo cáo lỗi.

Để khởi tạo database đúng, dự án còn cần **migrations và fixtures**:

~~~text
Bootstrap order (ví dụ):
  1. Resolve toolchain và lockfile
  2. Create/start local DB
  3. Wait for DB readiness
  4. Apply versioned migrations
  5. Load synthetic fixtures vào DB local
  6. Run doctor + smoke tests
  7. Start API và thử endpoint cục bộ
~~~

Các bước 4–7 phải được hiện thực bằng scripts và ứng dụng thực tế; Docker Compose hoặc JSON ở trên **không tự chạy migration, seed, kiểm thử hay API**. Hợp đồng này giúp người đọc nhận ra giới hạn của cấu hình và phần dự án phải bổ sung.

## 6. Lockfile theo hệ sinh thái: cùng mục đích, khác kỹ thuật

Không có một định dạng lockfile chung cho mọi stack. Golden path nên có quy tắc theo **project type**.

| Stack | File và cơ chế thường gặp | Điều cần kiểm tra trong CI |
|---|---|---|
| Node.js + pnpm | `package.json`, `pnpm-lock.yaml`, `packageManager` | Install frozen, manifest/lock đồng bộ, runtime supported |
| Node.js + npm | `package-lock.json` và `npm ci` | Không trộn lockfiles của nhiều package manager |
| Python + uv | `pyproject.toml`, `uv.lock`, `uv sync --frozen` | Interpreter/platform, package index và lock consistency |
| Python + pip-tools | `requirements.in` → requirements có hash/version | Cài đúng hashed dependencies theo workflow |
| Java + Gradle | Gradle Wrapper, Java toolchain, dependency locking nếu bật | Wrapper an toàn, lock state đã commit, build/test |
| Java + Maven | Maven Wrapper, BOM/dependency management, plugin versions | Effective POM và resolution theo policy |
| Go | `go.mod`, `go.sum`, toolchain policy | Module graph và checksum, toolchain được duyệt |
| Rust | `Cargo.toml`, `Cargo.lock`, rust-toolchain tùy project | Toolchain, locked build, features/target đúng |
| Terraform/OpenTofu | CLI version, required_providers, lockfile provider | Init/validate với lock readonly, target/provider checksums |
| Containers | Dockerfile, base image digest, registry policy | Build inputs, image provenance, architecture và scanning |

**Lưu ý tính chính xác:** `go.sum` chủ yếu chứa checksum phục vụ xác thực module, không phải một snapshot đầy đủ giống lockfile Node. `Cargo.lock` thường được commit với ứng dụng và có quy tắc khác cho thư viện. Gradle Wrapper khóa Gradle version, **không tự khóa dependency resolution**. IaC plan có thể phụ thuộc trạng thái cloud bên ngoài ngay khi phiên bản provider đã khóa.

### 6.1. Java: wrapper, toolchain và dependency lock là ba lớp

~~~kotlin
// build.gradle.kts - minh họa, không phải project build đầy đủ
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

dependencyLocking {
    lockAllConfigurations()
}

tasks.test {
    useJUnitPlatform()
}
~~~

- **Gradle Wrapper:** repository kiểm soát bản Gradle sử dụng thay vì dựa vào Gradle global.
- **Java toolchain:** kiểm soát JDK dùng compile/test theo cấu hình; JVM chạy Gradle vẫn phải tương thích với bản Gradle.
- **Dependency locking:** khóa kết quả resolve khi được cấu hình và lock state được sinh/commit; không tự có chỉ vì đã bật một dòng.

Local và CI nên dùng cùng wrapper và kiểm tra JDK/toolchain. Bản JDK mới có thể cần nâng Gradle hoặc plugin tương thích, nên quy trình nâng cấp phải chạy test của service.

### 6.2. Python: interpreter, package và native wheels

~~~toml
# pyproject.toml - minh họa
[project]
name = "reporting-api"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "fastapi==0.115.6",
  "uvicorn==0.34.0"
]

[dependency-groups]
dev = ["pytest==8.3.4"]
~~~

Một tool như uv có thể tạo lockfile để đóng băng dependency đã resolve, nhưng interpreter/ABI, platform wheels, native library và index vẫn cần kiểm soát. Không dùng file `requirements.txt` chỉ pin top-level rồi khẳng định toàn bộ dependency tree được khóa.

### 6.3. IaC: provider lock không khóa trạng thái cloud

~~~hcl
terraform {
  required_version = "~> 1.9.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Commit `.terraform.lock.hcl` theo chính sách, kiểm tra lệnh `init -lockfile=readonly` trong pipeline khi phù hợp, và giới hạn quyền plan/apply. Các constraint phiên bản trong ví dụ chỉ để học cú pháp. Dù CLI/provider cố định, **plan còn phụ thuộc state backend, provider API, quyền IAM và tài nguyên hiện có**; không được gọi đó là build hermetic.

## 7. Chọn công cụ khai báo môi trường: trade-off cần công bố

| Phương án | Lợi ích | Hạn chế | Phù hợp khi |
|---|---|---|---|
| **Version manager + scripts** | Nhẹ, chạy native, tận dụng IDE/OS | Khác biệt host và thư viện native | Frontend, ứng dụng nhẹ, offline |
| **Dev Containers + Dockerfile** | Toolchain và OS libs được đóng gói | Cần container engine, storage, network; khác biệt bind mounts | Nhiều backend, onboarding đa OS |
| **Compose + Dev Container** | Đồng bộ app container và DB/queue local | Nhiều resource, cần quản lý volume và network | API cần tích hợp |
| **Nix/declarative toolchain** | Khai báo công cụ và dependency theo derivation/lock | Đường học tập và tích hợp hệ sinh thái phức tạp | Đội cần kiểm soát toolchain cao |
| **Bazel/Pants-like build orchestration** | Khai báo build graph/cache, có khả năng hermetic khi cấu hình đúng | Chi phí chuẩn hóa rules/toolchain | Monorepo lớn và build phức tạp |
| **Remote workspace image/profile** | Cấu hình host tập trung, tài nguyên lớn, kiểm soát dữ liệu | Gateway, storage, quota, chi phí, quyền và mạng | Thiết bị yếu, dữ liệu hạn chế, mono repo |

**Công cụ không phải mục tiêu cuối cùng.** Một Dev Container thiếu lockfile và script validation có thể kém tái tạo hơn một môi trường native được khóa đầy đủ. Một Nix flake không đảm bảo toàn bộ ứng dụng và dữ liệu runtime đã được cô lập nếu vẫn truy cập API ngoài.

### 7.1. Không tạo hai sự thật giữa CI và local

Ví dụ một repo có:

- File version manager nói Node 22.
- Dev Container dùng base image Node 20.
- CI chạy Node 24.
- `packageManager` yêu cầu pnpm 9 nhưng runner gọi pnpm 10.

Về mặt hình thức mọi file đều “có version”, nhưng hệ thống **không nhất quán**. Cần chọn **nguồn ưu tiên** và kiểm tra CI không có drift: local runtime nằm trong support matrix, image/profile khớp yêu cầu, CI cài từ cùng lockfile.

Không nhất thiết mọi môi trường phải chứa cùng OS package: local, CI và production có trách nhiệm khác nhau. Mục tiêu là **giống ở những input ảnh hưởng test/build contract** và ghi rõ những khác biệt cố ý.

## 8. Một quy trình tái tạo từ đầu đến cuối

Nền tảng có thể coi việc dựng môi trường là một **workflow có kiểm soát** với đầu vào, checkpoint, kết quả và khả năng retry.

~~~mermaid
flowchart TD
    A["Repository + Commit SHA"] --> B["Đọc profile/manifest và policy"]
    B --> C{"Platform/permission phù hợp?"}
    C -->|Không| D["Giải thích giới hạn hoặc gợi ý profile khác"]
    C -->|Có| E["Lấy toolchain/image từ nguồn được phép"]
    E --> F["Cài dependencies từ lockfile"]
    F --> G["Cấp dev services + fixture/migration"]
    G --> H["Doctor: runtime, registry, network, state"]
    H --> I{"Smoke/unit tests đạt?"}
    I -->|Không| J["Báo nguyên nhân và bước có thể retry"]
    J --> H
    I -->|Có| K["Environment READY cho tác vụ đã định nghĩa"]
    K --> L["Code / Debug / PR / CI"]
~~~

Hợp đồng phải phân biệt **đã cấp công cụ** và **đã sẵn sàng**. Container Running, image pulled hoặc environment variables tồn tại chưa đủ để bảo đảm tests chạy. Trạng thái READY chỉ nên dựa trên các phép kiểm tra phù hợp profile.

### 8.1. Bốn bước setup và lý do phải tách

**Resolve:** kiểm tra phiên bản runtime, kiến trúc, file lock và nguồn artifact. Ở bước này có thể phát hiện yêu cầu không thể đáp ứng do version không được hỗ trợ.

**Provision:** tạo/cấp toolchain, network, workspace volume hoặc database sandbox. Mọi tài nguyên mới có owner, ID, quota và vòng đời; không tạo trùng khi retry.

**Initialize:** tải phụ thuộc, áp migration, nạp fixture và chạy lệnh cấu hình an toàn. Các lệnh có side effect phải có checkpoint hoặc điều kiện chạy lại.

**Validate:** doctor, linter, unit/integration smoke test và endpoint check. Nếu thất bại, hiển thị nguyên nhân, source revision, log đã lọc secret và cách sửa.

### 8.2. Idempotency không phải “chạy lặp vô hạn”

Một `setup` tốt cố gắng không tạo side effect ngoài dự kiến khi chạy lần hai. Tuy nhiên:

- `pnpm install --frozen-lockfile` có thể tải lại cache nhưng không tự tạo version dependency mới.
- Migration database nên dùng công cụ quản lý migration có lịch sử và transaction/lock thích hợp.
- Fixture cần thiết kế khóa ổn định, namespace dev hoặc reset có kiểm soát để tránh nạp bản ghi trùng.
- Cấp database qua self-service API cần **idempotency key** và cơ chế phát hiện tài nguyên đang tồn tại.
- Việc nâng version có thể thay đổi schema, nên không được tự coi là “setup lặp lại không rủi ro”.

Với tác vụ xóa data, `reset` phải xác định rõ phạm vi và yêu cầu xác nhận. Không để `reset` mặc định xóa mọi Docker volume trên máy hoặc tài nguyên đang chạy của team.

## 9. Quản lý database, queue và các phụ thuộc có trạng thái

Đây là phần thường bị bỏ sót khi nói về “tái tạo từ container”. Một image version cố định không tạo ra **database schema và dataset giống nhau** nếu volume đang chứa dữ liệu cũ.

### 9.1. Tái tạo cấu trúc và dữ liệu mẫu

Một chiến lược an toàn:

1. Định nghĩa database service và version trong cấu hình có phiên bản.
2. Chạy migration được lưu trong repository, theo thứ tự và có lịch sử áp dụng.
3. Nạp fixture có tính xác định: ID và giá trị mẫu ổn định, không dùng thời gian hiện tại nếu ảnh hưởng test.
4. Chỉ dùng synthetic/anonymized data được policy chấp thuận.
5. Có lệnh khởi tạo từ empty database và lệnh kiểm tra schema version.
6. Dọn tài nguyên dev/ephemeral theo ID rõ, không chạm shared/prod data.

Một kịch bản test minh họa:

~~~text
Given: database rỗng ở dev sandbox
When:
  - áp migrations tại commit được checkout
  - chạy fixture loader versioned
  - chạy integration tests theo toolchain/lockfile
Then:
  - schema version đúng
  - dữ liệu mẫu đủ, không trùng khi chạy lại đúng policy
  - test đạt và cleanup môi trường test độc lập
~~~

### 9.2. Khi nào dùng container, emulator hoặc remote sandbox?

| Phương án | Phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| Container DB/queue local | Test tích hợp chức năng thường gặp, cách ly từng developer | CPU/RAM, volume còn state, version/arch |
| Emulator/mock | Test nhanh, offline, không cần phụ thuộc cloud thật | Hành vi có thể khác dịch vụ quản lý thực |
| Testcontainers/ephemeral service | Unit/integration test cần tạo và dọn dependency theo test suite | Quyền chạy container, image availability, CI resource |
| Remote dev sandbox | Managed database hoặc queue đặc thù, dữ liệu giới hạn vùng | Quota, TTL, IAM, network và chi phí |
| Shared integration environment | Kiểm tra phối hợp nhiều dịch vụ khi cần | Tranh chấp schema/data, noisy neighbor, khó tái tạo |

**Không đánh đồng chạy cùng bản PostgreSQL với chạy cùng database state.** Một persistent volume có thể giữ dữ liệu qua `docker compose down`, và việc nâng version image không nhất thiết tương thích dữ liệu cũ. Cần quy trình migration/backup cho database quan trọng và định nghĩa rõ điều gì được phép xóa.

### 9.3. Dữ liệu thử nghiệm và đồng hồ hệ thống

Các test dựa vào time zone, UUID ngẫu nhiên, network, API của bên thứ ba hoặc thứ tự xử lý song song có thể không ổn định dù toolchain đã khóa. Nên:

- Dùng clock injection/fake time khi kiểm thử logic thời gian.
- Dùng random seed cố định ở bài test thích hợp, log seed khi failure.
- Không giả định thứ tự trả về của query không có ordering.
- Có mock/contract test cho API ngoài; kiểm chứng tương thích riêng ở integration.
- Không sử dụng production credentials hoặc dữ liệu có PII trên laptop/CI.
- Tách test suite **deterministic** khỏi test đánh giá hiệu năng và các bài test cần mạng thật.

## 10. Secrets, identity và cấu hình runtime

Môi trường có thể tái tạo không có nghĩa **mọi người nhận cùng một credential**. Credential là dữ liệu theo identity, ngữ cảnh và thời điểm, nên nó không thuộc source lockfile.

### 10.1. Cấu hình và secret là hai loại khác nhau

| Loại | Nên lưu ở đâu | Ví dụ |
|---|---|---|
| Public development setting | Git, `.env.example` hoặc profile | APP_PORT, LOG_LEVEL, tên service local |
| Version/policy | Profile registry, code và CI | Runtime version, registry allowlist |
| Secret cá nhân | SSO/secret broker, credential manager | SCM token, private package registry token |
| Secret của sandbox | Provisioning system, scope và TTL | Database username/password sandbox |
| Production secret | Secret manager/runtime IAM của production | Production database connection và service identity |
| Dynamic endpoint | Discovery/service binding | Host/port sandbox, workspace-specific URL |

Định dạng ví dụ cho `.env.example`:

~~~dotenv
APP_PORT=3000
DATABASE_HOST=postgres
DATABASE_PORT=5432
DATABASE_NAME=app_local
DATABASE_USER=app_local
DATABASE_PASSWORD=SET_USING_DEV_ONLY_MECHANISM
LOG_LEVEL=debug
~~~

**Không commit `.env` chứa secret thật.** Các giá trị development-only trong Compose chỉ được dùng ở máy/sandbox đã cô lập; khi có remote workspace hoặc database chung, cần cấp thông qua công cụ được quản trị, quyền tối thiểu và có thể thu hồi.

### 10.2. Các bất biến bảo mật cho setup

- SSO và authorization được xác minh ở hệ thống nguồn, không chỉ vì user đã mở được catalog.
- Remote workspace hoặc local tool chỉ lấy secret **scope dev**, không tự lấy credential production.
- Token phải có hạn, có cơ chế rotate/revoke; không ghi vào image, build log, shell history hoặc Git.
- Image và toolchain tải từ registry đã duyệt; checksum hoặc signature được kiểm tra khi policy yêu cầu.
- Script bootstrap từ repo chưa được review không chạy với quyền platform/control-plane administrator.
- Nếu cần proxy, certificate hoặc VPN, dùng đường cài đáng tin và được hỗ trợ.
- Không để `doctor` xuất secret vào log khi kiểm tra quyền; có thể kiểm tra credential bằng một thao tác an toàn.

### 10.3. Phiên bản hóa “cách xin quyền”, không phiên bản hóa token

Repository có thể lưu `docs/dev-access.md` hoặc script yêu cầu sandbox, nêu **scope cần thiết**, danh sách endpoint, nơi đăng nhập và cách xác minh quyền. Việc cấp secret thực tế diễn ra ngoài Git và có audit.

Nếu người dùng thiếu quyền registry, báo lỗi rõ `REGISTRY_ACCESS_DENIED` cùng hướng yêu cầu quyền, thay vì gợi ý mượn token của đồng nghiệp.

## 11. Tái tạo local và remote workspace từ cùng cấu hình

**Local reproducibility** và **remote reproducibility** có điểm chung về versioned inputs nhưng khác điều kiện host, storage và quyền.

| Thành phần | Local native/container | Remote workspace |
|---|---|---|
| Source | Checkout repo/commit trên laptop | Checkout repo/commit ở workspace |
| Toolchain | Version manager hoặc devcontainer image | Workspace image/profile có version |
| Dependencies | Lockfile và registry được phép | Lockfile + registry/mirror trong region |
| Credentials | Identity developer, local credential store | Workspace identity và broker cấp theo phiên |
| Test services | Container local hoặc dev sandbox | Sidecar/namespace/managed sandbox riêng |
| Storage | Disk laptop/volume local | Persistent volume hoặc ephemeral workspace có policy |
| IDE | Local editor | Browser/IDE remote/SSH qua gateway |
| Tính nhất quán | Doctor + CI test contract | Provisioner + doctor + CI test contract |
| Reset/rebuild | Trên máy theo scope | Qua workspace API có checkpoint, retention và audit |

### 11.1. Versioned profile không đồng nghĩa lưu toàn bộ workspace image vào Git

Remote workspace có thể được provision từ một **profile version** dẫn tới image digest trong registry. Git giữ cấu hình hoặc profile reference và pipeline build image; image layer được lưu ở registry. Workspace instance có runtime state và volume riêng, không phải nội dung phù hợp để commit.

Một metadata record giả định của IDP:

~~~json
{
  "workspaceId": "workspace-104",
  "catalogRef": "component:default/checkout-api",
  "repositoryId": "repo-415",
  "sourceRevision": "commit-abc123",
  "profileRef": "node-api@2026.12",
  "imageDigest": "sha256:example-digest-from-verified-registry",
  "target": "approved-dev-region",
  "state": "READY",
  "lastValidatedAt": "2026-12-01T09:00:00Z"
}
~~~

**JSON chỉ minh họa hợp đồng riêng**, digest placeholder không phải digest hợp lệ để kéo image. Trong triển khai thật, chỉ trả những field người dùng được quyền xem và dùng identity có quyền riêng cho workspace.

### 11.2. Không tự động ghi đè workspace đang có thay đổi chưa push

Giả sử profile chuyển từ `node-api@2026.12` sang bản mới, người dùng có file sửa chưa commit. Rebuild image và tạo container mới có thể an toàn nếu source nằm trên volume persistent **đúng workspace**; nhưng nếu source được lưu trong filesystem ephemeral, rebuild có thể xóa mất.

Quy trình:

1. Kiểm tra Git status, local commits và phạm vi persistent state.
2. Hiển thị chính xác dữ liệu nào được giữ, xóa hoặc backup theo policy.
3. Ghi profile/image revision trước nâng cấp; cung cấp đường rollback được duyệt.
4. Khởi tạo toolchain mới và chạy doctor/smoke tests.
5. Nếu thất bại, không báo READY; đưa ra lựa chọn sửa hoặc quay lại profile đã hỗ trợ.

**Không coi persistent volume là backup.** Backup, snapshot, RPO/RTO và chính sách giữ dữ liệu cần được thiết kế riêng.

### 11.3. Multi-architecture và platform constraints

Một image digest có thể tham chiếu manifest list đa kiến trúc hoặc một manifest cho kiến trúc cụ thể, tùy công cụ và cách phân phối. Với Apple Silicon ARM64, Windows/WSL2 và CI Linux amd64, cần kiểm thử:

- Image có hỗ trợ architecture mục tiêu không?
- Package native có binary tương ứng và được lock đúng không?
- File permissions, symlink, case sensitivity và line endings có làm thay đổi build không?
- Bind mount/filesystem watcher có chậm hoặc thiếu khả năng trên host cụ thể không?
- Scripts có mặc định Bash/Linux dù đã công bố Windows native support không?

Nếu một platform chưa được hỗ trợ, **nói rõ trạng thái unsupported/best effort** và cung cấp lựa chọn remote hoặc local container phù hợp, không che lỗi bằng thông điệp “hãy cài lại”.

## 12. CI là người kiểm chứng hợp đồng, không phải một bản cấu hình độc lập

CI thường chạy trên môi trường ít biến động hơn laptop, nên phù hợp để **kiểm tra drift**. Nhưng nếu CI dùng toolchain khác mà không biết, test xanh trên CI cũng không chứng minh developer có thể tái tạo local.

### 12.1. Những điều CI cần xác minh

1. Hợp đồng runtime/profile được hỗ trợ; phiên bản dùng thực sự khớp.
2. Lockfile đã commit, cài frozen/immutable và không bị thay đổi.
3. Build/test scripts hoạt động ở đúng environment.
4. Database, queue hoặc service test đã được khởi tạo từ versioned configuration.
5. Migration và fixture tạo được schema/test state mong đợi.
6. Không có nguồn dependency hoặc base image trái policy; kiểm tra SCA/SBOM/provenance theo tiêu chuẩn.
7. Versioned config được review khi thay đổi, không cho dependency tự nâng major không kiểm soát.
8. Kiểm tra nhiều architecture/OS nếu đó là phạm vi hỗ trợ thực tế.

### 12.2. CI shell flow minh họa dùng Compose

Đây là một **kịch bản khái niệm** cho runner được phép sử dụng Docker Compose và có source tại đúng commit; cần bổ sung migration/test scripts thật của repo:

~~~bash
# Runner có Docker Compose, registry permissions và resource phù hợp
docker compose -f compose.dev.yaml build
docker compose -f compose.dev.yaml up -d

# Cùng app service/toolchain/lockfile như môi trường dev
docker compose -f compose.dev.yaml exec -T app sh -lc \
  'corepack enable && pnpm install --frozen-lockfile && pnpm test && pnpm build'

# Sau đó chạy migration/integration smoke test theo hợp đồng project.
# Trong CI production-ready cần trap/finally để cleanup cả khi test lỗi.
docker compose -f compose.dev.yaml down
~~~

Nếu CI cần tránh bind mount hoặc có build context khác, có thể xây **CI image/profile** riêng nhưng phải có kiểm tra bảo đảm runtime, dependencies và lệnh giống hợp đồng. Không cần mount source writable hay cấp quyền host rộng khi có phương án an toàn hơn.

### 12.3. Ba loại parity cần tách

- **Toolchain parity:** runtime/build tool và package versions thuộc phạm vi cam kết.
- **Test behavior parity:** lệnh, fixture, schema và cấu hình feature flags tương đương.
- **Production parity:** những thuộc tính cần kiểm thử tương thích với production, chẳng hạn API contract hoặc database version; **không có nghĩa dev phải chứa dữ liệu/secret và quyền production**.

Một project có thể có parity tốt ở unit test nhưng vẫn cần staging hoặc kiểm thử tương thích với managed services để phát hiện khác biệt môi trường thật.

## 13. Phát hiện environment drift và sửa tại đúng nguồn

**Environment drift** là sự khác biệt giữa trạng thái thực tế của môi trường và cấu hình/giới hạn đã được công bố.

### 13.1. Ma trận drift

| Dấu hiệu | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Local Node 20, manifest yêu cầu 22 | Version manager chưa áp hoặc host setup cũ | Doctor báo mismatch, hướng chuyển runtime |
| CI install làm lockfile đổi | Dùng install không khóa hoặc manifest/lock lệch | Frozen install, cập nhật lock qua PR |
| Devcontainer image version khác CI | Copy version ở nhiều file | Chọn source và kiểm tra CI consistency |
| Cùng Docker tag nhưng image khác | Tag mutable/cache | Pin digest khi cần, log image ID và nâng cấp có kiểm soát |
| DB migration thiếu | Volume chứa schema cũ, setup bỏ qua migration | Migration version check, reset dev-only có xác nhận |
| Test lỗi riêng trên ARM64 | Native dependency/OS ABI | Support matrix và build/test đa kiến trúc |
| Setup chỉ lỗi khi mất VPN | Registry/CA/DNS phụ thuộc nội bộ | Doctor network và fallback phù hợp policy |
| Developer dùng shared DB cũ | Sandbox không được cấp đúng/reused state | ID/TTL riêng và fixture initialization |
| Remote workspace rebuild mất state | Source nằm trong ephemeral filesystem | Persistence contract, backup hoặc cảnh báo rõ |
| Secrets bị đưa vào image | Bootstrap lạm dụng ARG/ENV/token | Secret scan, rebuild image, revoke token |

### 13.2. Doctor command nên kiểm tra, không âm thầm sửa

Một lệnh `dev doctor` do nền tảng thiết kế có thể xuất:

~~~text
Project: checkout-api
Profile: node-api@2026.12
Source revision: commit-abc123

Runtime version & architecture       PASS
Package manager version              PASS
Lockfile matches manifest            PASS
Approved registry connectivity       PASS
Dev database reachable               PASS
Database schema migration level      NEEDS_ACTION
Development credential scope         PASS
Toolchain/profile consistency        PASS

Action:
  Apply project migrations to the local development database.
  Do not run migration against production from this workflow.
~~~

Đây là output minh họa, không phải CLI được cài sẵn. Doctor phải **không in secret**, có khả năng chạy nhiều lần và chỉ dùng exit code có ý nghĩa. Việc cài toolchain, cấp quyền, chạy migration hoặc xóa cache nên thuộc `setup`/`repair` có side effect được công bố, không giấu trong một lệnh “chẩn đoán” tưởng là read-only.

### 13.3. Báo cáo tái hiện lỗi có gì?

Khi developer gặp lỗi “local xanh, CI đỏ”, hãy thu các thông tin được phép:

~~~text
Bug reproduction record
  Catalog component ref: component:default/checkout-api
  Git commit SHA: ...
  Development profile version: ...
  Image digest (nếu có): ...
  Runtime/build tool versions: ...
  Lockfile checksum: ...
  Host OS / architecture: ...
  Workspace type: native / container local / remote
  Services: DB version, schema migration ID, fixture version
  Command and exit code: ...
  Sanitized error output: ...
  Expected/observed behavior: ...
~~~

Không đính kèm access token, `.env`, private key, dữ liệu cá nhân hoặc toàn bộ logs có secret. Nếu yêu cầu báo cáo môi trường tự động, cần cơ chế lọc/redact phù hợp và chỉ gửi tới hệ thống support được phân quyền.

## 14. Supply-chain security và giá trị của cấu hình phiên bản

Một file Dockerfile/Dev Container có version vẫn có thể là điểm vào rủi ro:

- Base image từ registry không được kiểm soát.
- Package post-install scripts chạy mã với quyền developer.
- Container build nhận secret qua biến môi trường lưu vào image layer.
- IDE extension được cài từ nguồn không đáng tin.
- Wrapper JAR hoặc tool installer bị thay thế.
- Remote workspace image được xây từ dependency chứa CVE và không có lịch cập nhật.

### 14.1. Guardrail quan trọng

| Nguy cơ | Hướng bảo vệ |
|---|---|
| Image tag hoặc binary thay đổi ngoài ý muốn | Pin digest/checksum khi cần, registry policy, kiểm tra provenance |
| Dependency bị chiếm quyền hoặc có lỗ hổng | Lockfile, dependency review, SCA, cập nhật có kiểm thử |
| Build script tải và chạy mã từ URL lạ | Chỉ nguồn được duyệt, checksum/signature, review PR |
| Secret lọt vào repo/image/cache | Secret scanning, short-lived broker credentials, redaction |
| Developer container privileged | Non-root khi khả thi, không mount host socket không cần thiết |
| Dev image không được cập nhật | Base-image lifecycle, owner và lịch patch |
| Mã PR chưa đáng tin chạy trong privileged runner | Isolated runner/workspace, giới hạn token và network |
| Data fixture chứa dữ liệu thật | Synthetic data, classification, permission, retention |

**Pin digest là một phần của tính xác định, không thay thế vá lỗi.** Một image pin rất chặt nhưng không được cập nhật có thể tiếp tục chứa lỗ hổng nghiêm trọng. Vì vậy platform team cần **cơ chế update proposal → kiểm thử → review → rollout/rollback**, không chỉ đóng băng mãi mãi.

### 14.2. Chọn mức độ bảo vệ theo rủi ro

Một frontend demo không xử lý dữ liệu nhạy cảm có thể dùng đường setup nhẹ. Một dự án truy cập mạng nội bộ, tiền thật hoặc dữ liệu nhạy cảm cần guardrail chặt hơn. Nhưng mọi profile vẫn nên tránh credential production mặc định, commit secret và tải dependency không kiểm soát.

Không đánh đổi khả năng kiểm thử: policy quá cứng khiến developer không thể build hoặc sửa lỗi sẽ tạo đường vòng không an toàn. Một exception nên có **owner, lý do, biện pháp giảm thiểu, phạm vi và hạn xử lý**.

## 15. Nâng cấp cấu hình có phiên bản mà không phá môi trường

Khi Node/JDK/Python, base image hoặc provider thay version, môi trường phải được nâng có kiểm soát. **Tái tạo tốt không có nghĩa cố định mãi phiên bản cũ.**

### 15.1. Hai lớp phiên bản khác nhau

- **Profile version:** bộ lựa chọn do platform team hỗ trợ, ví dụ `node-api@2026.12`. Có owner, changelog, support window và chính sách migration.
- **Project revision:** commit thay đổi manifest/lockfile, Dockerfile, scripts hoặc code ứng dụng.

Project có thể giữ profile cũ trong thời gian hỗ trợ để tránh break workflow, nhưng không nên giả định profile cũ có quyền được giữ vô thời hạn khi có rủi ro bảo mật. Cần biết **project nào dùng profile nào** và cách phát hành PR nâng cấp.

### 15.2. Trạng thái vòng đời profile

~~~text
PROPOSED -> PILOT -> SUPPORTED -> MAINTENANCE -> DEPRECATED -> RETIRED
                         |                  |
                         +-- SECURITY FIX --+
~~~

Đây là **state machine quản trị đề xuất**, không phải enum mặc định của Backstage hay Dev Containers. Mỗi lần chuyển trạng thái cần thông báo:

1. Profile/source version mới và lý do.
2. Tác động tới OS/architecture, image và dependency.
3. Test compatibility và kết quả bảo mật.
4. Cách migration (PR bot, script có review, manual guide).
5. Hạn nâng cấp hoặc exception được duyệt.
6. Đường rollback khi hợp lệ và an toàn.

### 15.3. Rolling upgrade bằng PR, không âm thầm ghi đè

Ví dụ platform team cập nhật base image để vá CVE:

- Tạo image mới từ nguồn được duyệt, ghi digest và SBOM/provenance khi policy yêu cầu.
- Chạy smoke tests theo từng project type và host/architecture.
- Mở pull request cập nhật Dockerfile/profile/lockfile nếu liên quan; hiển thị diff rõ.
- CI kiểm tra trên project, có thể rollout từng đợt tới service owners.
- Với remote workspace, cảnh báo và yêu cầu kiểm tra state chưa push trước rebuild.
- Theo dõi bootstrap failure, build regressions, dependency update lead time.

Không phát hành breaking change trong image tag mutable rồi hy vọng mọi workspace hiện có tự thích nghi. Nếu phải thay theo khẩn cấp, áp chính sách bảo mật nhưng vẫn cần thông tin và cơ chế xử lý lỗi rõ cho developer.

## 16. Vận hành profile và phân chia trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Platform Developer Experience** | Golden path, baseline image, profile registry, setup/doctor và đường hỗ trợ |
| **Service owner** | Dependencies, scripts, tests, fixtures, migration của dự án |
| **Security / supply-chain team** | Approved registries, vulnerability policy, provenance và exceptions |
| **Identity/IAM** | Group, token scope, secret broker và quyền vào sandbox |
| **Workspace/infrastructure team** | Remote provisioner, volumes, capacity, architecture, CI runner nếu thuộc phạm vi |
| **Developer** | Dùng toolchain được hỗ trợ, cập nhật project theo hướng dẫn và báo lỗi có bằng chứng phù hợp |

**Platform team sở hữu con đường phát triển được hỗ trợ**, không thể bảo đảm mọi repository legacy đạt chuẩn ngay. Ngược lại, service owner không nên phải tự viết lại cùng một script dựng JDK hoặc database ở hàng chục repo khi nền tảng có thể cung cấp profile chung.

### 16.1. Chất lượng tài liệu là một phần của cấu hình

README nên có:

- Các lựa chọn local native, local container, remote được hỗ trợ.
- Yêu cầu host và tài nguyên.
- Lệnh setup/doctor/test/build, đầu ra mong đợi.
- Cách lấy quyền và cấu hình không lộ secret.
- Cách xử lý lỗi phổ biến, reset scope và backup local state.
- Đường nâng profile và khi nào cần rebuild.
- Owner và kênh hỗ trợ.

**Tài liệu có version** phải được review khi lệnh hoặc profile thay đổi. Lệnh không còn chạy được trong README là một loại drift ảnh hưởng trực tiếp tới Developer Experience.

## 17. Đo hiệu quả: tái tạo được đến mức nào?

| Chỉ số | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Time to first successful build** | Từ bắt đầu bootstrap đến build đầu tiên thành công, theo profile/host | Thời gian onboarding |
| **Time to first productive task** | Từ mở repo/workspace tới khi chạy test và chỉnh code thành công | Giá trị thật cho developer |
| **Fresh bootstrap success** | Môi trường mới đạt smoke test / tổng lần setup hợp lệ | Tính tái tạo trên máy mới |
| **Rebuild success** | Rebuild cùng revision và profile đạt checks / tổng lần rebuild hợp lệ | Mức ổn định theo thời gian |
| **Lockfile compliance** | Repo có lock hợp lệ, CI frozen install / repo yêu cầu lock | Dependency có kiểm soát |
| **Environment drift rate** | Project/phiên dev sai chuẩn trong phạm vi / tổng project/phiên được kiểm tra | Mức lệch giữa actual và declared |
| **Local–CI parity incidents** | Số lỗi do khác runtime/toolchain/dependency trong kỳ | Chênh lệch môi trường |
| **Supported host coverage** | Tỷ lệ tổ hợp OS/arch/profile đã được test và đạt / tổ hợp cam kết hỗ trợ | Cam kết support có bằng chứng |
| **Dependency update lead time** | Từ khi có cập nhật được duyệt đến merge/rollout | Khả năng vá lỗi |
| **Bootstrap support tickets** | Ticket setup / developer hoặc service mới | Mức phải nhờ hỗ trợ |
| **Developer task success** | Tác vụ setup–test–debug–PR hoàn thành đúng / số tác vụ thử | Kết quả học và làm việc |
| **Setup-related security exceptions** | Số ngoại lệ quá hạn, theo mức rủi ro | Chuẩn có đang tạo nợ bảo mật? |

### 17.1. Ví dụ định lượng

Trong pilot giả định, 60 lần setup mới thuộc hai profile đã được kiểm tra, **51 lần chạy smoke test thành công mà không cần platform engineer can thiệp**:

~~~text
Fresh bootstrap success = 51 / 60 × 100% = 85%
Bootstrap failures       =  9 / 60 × 100% = 15%
~~~

Phải phân biệt **lỗi do platform** và **lỗi do cấu hình repository**, phân nhóm Linux/macOS ARM/Windows-WSL, local/remote, version profile và loại dự án. Nếu cả 9 lỗi đều ở macOS ARM thì tỷ lệ trung bình 85% có thể che giấu một vấn đề cần xử lý ngay.

### 17.2. Những chỉ số có thể đánh lừa

- **Nhiều repo có Dockerfile** không chứng minh mọi developer đều tái tạo thành công.
- **Tỷ lệ CI xanh** không chứng minh máy local/remote mở repo và chạy test được.
- **Ít lỗi drift** có thể do không có kiểm tra hoặc chỉ thử một OS.
- **Tỷ lệ pin version cao** không chứng minh dependency an toàn nếu thiếu update cadence.
- **Bootstrap nhanh** nhưng cần tải secret thủ công hoặc đợi cấp quyền vài ngày chưa phải self-service.

Đo **hành trình hoàn chỉnh** từ lúc developer mở repository tới lúc hoàn thành một nhiệm vụ kỹ thuật nhỏ trong môi trường được hỗ trợ, không chỉ đo lệnh setup.

## 18. Lộ trình triển khai trong một Internal Developer Platform

Một đội platform có thể triển khai theo các giai đoạn:

1. **Phỏng vấn và đo baseline:** tìm project type phổ biến, lỗi onboarding, runtime đang dùng, host OS/architecture, mức cần remote.
2. **Chọn một hoặc hai project type pilot:** ưu tiên nơi có nhiều lần tạo dự án và setup khó; không cố bao phủ mọi stack ngay.
3. **Định nghĩa hợp đồng profile:** toolchain, dependency lock, scripts, local services, data/security policy, support matrix và smoke tests.
4. **Tạo template phiên bản hóa:** Dev Container hoặc native scripts, Compose/fixtures, docs, CI và service catalog metadata.
5. **Kiểm tra từ môi trường sạch:** máy mới/container không cache, runtime/image đúng version, fresh DB và mạng thuộc phạm vi công bố.
6. **Kết nối remote nếu cần:** workspace API tiêu thụ profile, gắn source revision/image digest và bảo vệ persistence/credential.
7. **Thiết lập guardrail:** CI drift checks, dependency/install locked, approved registries, secrets scanning và exceptions có hạn.
8. **Duy trì support và migration:** profile owner, changelog, update bot/PR, breaking-change testing, security patches.
9. **Thu feedback và KPI:** fresh bootstrap success, time-to-first-test, parity failures, support tickets và task completion.
10. **Mở rộng có kiểm soát:** Python, Java, frontend, data, IaC và nhiều architecture/region khi đã có bằng chứng về nhu cầu.

Một MVP có giá trị có thể chỉ gồm **một profile đủ tốt**, với lệnh cài–test dùng được, docs rõ, kiểm tra drift trong CI và người hỗ trợ. Điều này hữu ích hơn một catalog rất nhiều profile nhưng không có ai chịu trách nhiệm và không được thử trên thiết bị thật.

## 19. Bài tập thực hành: dựng lại checkout-api ở hai môi trường

**Bối cảnh:** tổ chức dùng TypeScript API và PostgreSQL. Developer làm việc trên Linux x86_64, macOS ARM64 và Windows/WSL2. Một số người dùng Dev Container local; nhóm remote dùng workspace Linux trong region đã được chấp thuận. CI dùng Linux runner. Repo hiện chỉ có `package.json` và README “cài Node mới nhất”. Thỉnh thoảng dependency install thay đổi; người dùng không biết dùng DB local nào. Khi có lỗi test, họ khó so sánh với CI.

### Yêu cầu

1. **Phân tích nguồn drift:** nêu ít nhất tám yếu tố khiến hai người ở cùng commit có kết quả khác nhau.
2. **Chọn các file cần thêm:** toolchain version source, lockfile, Dockerfile, Dev Container, Compose, migration/fixture, scripts và CI consistency checks; giải thích chức năng từng file.
3. **Thiết kế hợp đồng chuẩn:** các điều kiện bắt buộc để báo READY sau khi clone repo mới trên máy được hỗ trợ.
4. **Version control:** phân biệt những file được commit với secret, cache, database state và ephemeral volumes không được commit.
5. **CI parity:** xây ba kiểm tra tối thiểu bảo đảm cài theo lock, runtime/profile hợp lệ và smoke test trên DB schema mới.
6. **Remote workspace:** nêu cách version profile/image và xử lý khi rebuild trong lúc developer còn code chưa push.
7. **Supply-chain:** chọn hai guardrail cho base image và ba guardrail cho package/secret.
8. **Failure diagnosis:** giả sử CI xanh, macOS ARM64 lỗi native package; mô tả dữ liệu cần ghi vào bug report và các bước chẩn đoán.
9. **Nâng cấp:** có CVE trên base image; thiết kế chuỗi PR, test, rollout và rollback an toàn cho 20 repository dùng profile cũ.
10. **Đo kết quả:** chọn ít nhất hai KPI liên quan DX và ba KPI kỹ thuật; xác định mẫu số và phân nhóm kết quả.

### Gợi ý lời giải

Những nguồn drift thường gặp gồm runtime, package manager, lockfile, image tag mutable, native package, OS/arch, registry mirror, network/proxy, DB schema/fixture, timezone và credentials. Repository nên commit cấu hình và scripts đã review; không commit token, dữ liệu production, `node_modules`, volume DB hay state cá nhân.

Tạo Dev Container hoặc native bootstrap theo profile, dùng một lockfile và frozen install. Compose chỉ dựng database; migrations và fixture loader phải được bổ sung để setup có trạng thái chấp nhận được. CI dùng cùng test/build contract và phải chặn drift, có support matrix minh bạch cho ARM/WSL. Remote workspace tham chiếu profile version và image digest, chỉ rebuild khi dữ liệu chưa push được xử lý theo policy. Khi có CVE, không giữ digest cũ vô thời hạn; dùng update PR, thử theo project/arch, rollout theo đợt và hỗ trợ rollback trong giới hạn an toàn.

### Một bộ tiêu chí đánh giá bài làm

| Tiêu chí | Đạt khi |
|---|---|
| Tính rõ ràng | Xác định được source và version cho runtime, build tool, dependency, services |
| Tính thực tế | Biết phân biệt image/toolchain với dữ liệu runtime và secrets |
| Tính an toàn | Không cấp production privilege hoặc xóa dữ liệu vô điều kiện |
| Khả năng kiểm chứng | Có lệnh và smoke test, báo lỗi khi thiếu source hoặc drift |
| Tính vận hành | Có owner profile, cập nhật/rollback, hỗ trợ đa OS và telemetry |
| Trải nghiệm | Developer mới biết bắt đầu và sửa lỗi mà không phải hỏi nhiều người |

## 20. Câu hỏi tự kiểm tra

1. Tái tạo môi trường khác việc một developer đã từng chạy setup thành công ở điểm nào?
2. Vì sao cùng commit Git nhưng không có lockfile vẫn có thể dẫn tới dependency graph khác nhau?
3. Docker image tag và image digest khác nhau về tính bất biến như thế nào? Digest có thay thế quy trình vá lỗi không?
4. Có phải dùng container là tự động đạt hermetic build? Vì sao?
5. Với một Node API, tại sao version Node, pnpm và lockfile là ba loại input cần kiểm soát?
6. Điều gì xảy ra nếu `compose.dev.yaml` cùng image PostgreSQL nhưng volume giữ schema và dữ liệu cũ?
7. Sự khác nhau giữa bootstrap, doctor, repair và reset là gì?
8. Vì sao secret và token cá nhân không được đưa vào Git/image dù chúng cần thiết để setup?
9. Nếu local container và CI dùng hai image khác nhau, những thuộc tính nào ít nhất phải kiểm tra nhất quán?
10. Tại sao `go.sum` không nên được mô tả như lockfile Node.js có cùng ngữ nghĩa?
11. Với Java Gradle, wrapper, Java toolchain và dependency lock giải quyết ba vấn đề nào?
12. Vì sao một Terraform plan dùng provider lock không phải build hermetic?
13. Một repo nói hỗ trợ macOS ARM64, bằng chứng kiểm thử nào là cần thiết?
14. Khi workspace remote được rebuild, vì sao phải kiểm tra file chưa push và chính sách persistent volume?
15. Nếu developer không thể kết nối registry vì thiếu quyền, có phải lỗi dependency resolution không?
16. Khi có CVE trong pinned base image, vì sao cần cập nhật có kiểm thử thay vì tiếp tục giữ một image cũ?
17. Cần những trường nào trong bug reproduction record để so sánh máy local và CI?
18. Tại sao tỷ lệ repository có Dev Container không đủ để đo thành công của golden path?
19. Profile version và project Git revision đóng vai trò gì trong quản trị nâng cấp?
20. Có thể dùng một định nghĩa môi trường cho local và remote mà vẫn giữ hai loại secret và storage policy khác nhau không? Giải thích.

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa trong bài |
|---|---|
| **Toolchain** | Runtime, compiler, build tool và công cụ liên quan dùng phát triển |
| **Lockfile** | Bản ghi lựa chọn dependency đã resolve theo package manager cụ thể |
| **Image digest** | Định danh theo nội dung của image/manifest trong registry |
| **Drift** | Sai khác giữa trạng thái thực tế và contract/profile đã công bố |
| **Bootstrap** | Quy trình khởi tạo ban đầu để môi trường có thể sử dụng |
| **Doctor** | Kiểm tra read-only/diagnostic, đưa hướng sửa khi điều kiện chưa đạt |
| **Fixture** | Dữ liệu thử nghiệm có kiểm soát dùng để tạo test state |
| **Hermetic build** | Build kiểm soát/cô lập các input trong phạm vi đã khai báo |
| **Profile** | Bộ hợp đồng có phiên bản cho loại dự án và công cụ được hỗ trợ |
| **Golden path** | Lộ trình chuẩn được nền tảng hỗ trợ, không nhất thiết là lựa chọn duy nhất |

## Kết luận

**Tái tạo môi trường lập trình từ cấu hình có phiên bản** là khả năng đưa một developer từ **cùng revision mã nguồn và đầu vào được kiểm soát** tới **một môi trường dùng được, có thể kiểm chứng**. Để làm được, cần nhiều hơn một Dockerfile: phải quản lý runtime/toolchain, dependencies và lockfiles, base images, database services, migrations/fixtures, scripts, host support và phép kiểm tra chấp nhận. Những phần động như secrets, dữ liệu production và state chưa push phải được quản lý theo cơ chế riêng.

Trong **Internal Developer Platform**, cấu hình phiên bản hóa trở thành hợp đồng giữa **template, môi trường local/remote, CI, service catalog, self-service API và guardrail**. Một nền tảng tốt vừa giúp developer làm việc nhanh ở ngày đầu, vừa hỗ trợ nâng cấp công cụ an toàn, giải thích sai khác khi có lỗi và đo được mức độ giảm ma sát của toàn hành trình phát triển.
