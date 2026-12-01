# Giữ trải nghiệm phát triển tương thích với quy trình build và kiểm thử

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **build/test parity** là gì, vì sao môi trường local, Dev Container, remote workspace và CI cần dùng chung hợp đồng build/test.
2. Thiết kế **developer inner loop** nhanh và **CI outer loop** đáng tin, với lệnh, cấu hình, toolchain và dependency được chuẩn hóa.
3. Áp dụng **reproducible build, hermetic build, dependency pinning, build cache và artifact provenance** phù hợp với mức độ của dự án.
4. Chọn test pyramid và chiến lược chạy unit, component, integration, contract, end-to-end trên local và CI mà vẫn có phản hồi nhanh.
5. Chuẩn hóa **fixtures, test data, ephemeral dependencies, migrations, parallel test isolation và cleanup** để giảm lỗi do môi trường.
6. Tích hợp build/test với **IDE, task runner, Dev Container, service catalog, template, self-service API và golden path**.
7. Chẩn đoán khác biệt giữa local và CI, test flaky, cache sai, lỗi toolchain, network và dữ liệu; đo chất lượng trải nghiệm bằng thời gian phản hồi và tỷ lệ task thành công.

## 1. Bối cảnh: “chạy được trên máy tôi” không phải là một quy trình phát triển đáng tin

Một developer sửa checkout-api trên laptop. Unit tests đều xanh, ứng dụng chạy với PostgreSQL local và họ tạo pull request. CI lại thất bại vì một migration chưa được chạy, Node version khác, test phụ thuộc timezone của máy, hoặc package được resolve từ registry mới hơn lockfile. Developer thử lại nhiều lần, thêm một biến môi trường riêng trong CI, rồi build lại thành công. Vài tuần sau, một đồng nghiệp không thể tái tạo lỗi vì môi trường của họ khác.

Những biểu hiện thường gặp:

- Lệnh build trong README khác với lệnh CI thực thi.
- Local dùng runtime hoặc package manager version khác runner.
- Test chỉ xanh khi chạy theo thứ tự, nhưng fail khi chạy song song.
- Unit test vô tình gọi API bên ngoài hoặc database dùng chung.
- Migration/fixture chỉ chạy trong CI, không có cách tái tạo trên laptop.
- CI cache chứa dependency hoặc artifact cũ khiến kết quả không tương ứng source revision.
- Developer phải nhớ nhiều biến môi trường, port và bước setup thủ công.
- Một test suite chạy 30 phút trên CI nhưng không có cách chạy subset nhanh trước khi commit.
- Build thành công local nhưng image CI được build từ base image, compiler hoặc architecture khác.
- Test thất bại chỉ hiện “exit code 1”, không có thông tin về command, environment, log và cách chạy lại.

Vấn đề cốt lõi là **quy trình build và kiểm thử chưa được cung cấp như một năng lực sản phẩm**. Developer phải tự đoán cách chạy đúng, còn CI phải tự duy trì một logic riêng. Một Internal Developer Platform tốt biến các bước này thành **đường phát triển có thể lặp lại**: mở dự án, chạy đúng lệnh, nhận feedback nhanh, tái tạo lỗi CI và tạo artifact có thể truy vết.

Chủ đề thuộc chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun định hướng xây Internal Developer Platform như sản phẩm nội bộ giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua golden path; kết hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm developer. Giữ trải nghiệm phát triển tương thích với build/test là một phần của sản phẩm đó: **developer dùng một hợp đồng lệnh và cấu hình rõ ràng xuyên suốt local, remote workspace và CI**.

> **Nguyên tắc:** không yêu cầu mọi môi trường giống hệt nhau; yêu cầu chúng thực hiện cùng một hợp đồng build/test, với khác biệt được khai báo, kiểm soát và có thể chẩn đoán.

## 2. Build/test parity là gì?

**Build/test parity** là mức độ tương thích giữa các môi trường chạy cùng một quy trình build và kiểm thử. Các môi trường có thể khác phần cứng, hệ điều hành hoặc cách cấp dependency, nhưng cần giữ những yếu tố ảnh hưởng đến kết quả ở trạng thái được kiểm soát.

| Thành phần | Cần tương thích ở điểm nào? | Khác biệt có thể chấp nhận |
|---|---|---|
| Source revision | Commit, submodules, generated files | Workspace có uncommitted changes nếu được hiển thị |
| Runtime/toolchain | Version, compiler behavior, package manager | OS package khác nếu không ảnh hưởng build contract |
| Dependency graph | Lockfile, checksums, registry policy | Cache location khác |
| Build/test commands | Script và flags được công bố | CI thêm wrapper để upload report |
| Configuration | Required variables, defaults, feature flags | Credential/endpoint theo môi trường |
| Data/schema | Migration revision, fixtures, contract version | Dataset riêng theo test run |
| External dependencies | Capability và version contract | Local emulator thay managed sandbox nếu parity đã được kiểm chứng |
| Architecture/OS | Supported target và compiler flags | Khác platform nếu matrix test bao phủ |
| Test semantics | Assertions, seed, timezone, locale | Subset local và full suite CI |
| Artifact | Build output và provenance | Path/cache backend khác |
| Security identity | Scope và quyền theo môi trường | CI workload identity khác developer SSO |

### 2.1. Parity không có nghĩa mọi nơi chạy cùng một lệnh với cùng một secret

Local có thể dùng PostgreSQL trong Compose, remote workspace dùng database sandbox được cấp qua self-service API, còn CI dùng ephemeral database theo job. Các endpoint và credentials khác nhau, nhưng **schema version, migrations, fixture contract, application role và test assertions** cần nhất quán.

Tương tự, CI có thể chạy thêm static analysis, coverage threshold, signing và artifact publication. Đây là các bước riêng của outer loop, không nhất thiết phải chạy sau mỗi lần lưu file trên laptop. Điều quan trọng là developer có cách chạy đúng subset và biết tiêu chí CI sẽ áp dụng.

### 2.2. Ba mức tương thích

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| **Command parity** | Cùng entrypoint/lệnh được hỗ trợ | `make test-unit` hoặc `pnpm test:unit` |
| **Environment parity** | Toolchain, dependency, schema và config được kiểm soát | Cùng Node, lockfile, PostgreSQL major và migration revision |
| **Result parity** | Kết quả có thể tái tạo với cùng source/input | Cùng test không phụ thuộc timezone, thứ tự hoặc dữ liệu dùng chung |

Một dự án có command parity nhưng không có result parity vẫn có thể flaky. Một dự án có environment parity nhưng CI dùng source revision khác local cũng không thể so sánh kết quả.

## 3. Inner loop và outer loop

### 3.1. Developer inner loop

Inner loop là vòng phản hồi ngắn khi developer viết code:

1. Mở project và hiểu trạng thái môi trường.
2. Chạy formatter/linter hoặc type check phù hợp.
3. Chạy test nhỏ liên quan đến thay đổi.
4. Chạy ứng dụng và dependency cần thiết.
5. Quan sát lỗi trong IDE/terminal.
6. Sửa code và lặp lại.

Mục tiêu là **feedback nhanh, lỗi dễ định vị và không phải setup lại toàn bộ môi trường**. Không nên chạy full E2E hoặc image signing sau mỗi lần save file nếu tác vụ đó mất nhiều phút và không cần thiết cho feedback tức thời.

### 3.2. CI outer loop

Outer loop xác minh thay đổi ở mức rộng hơn:

1. Checkout source revision đã xác định.
2. Cài toolchain và dependency theo lockfile.
3. Kiểm tra format, lint, type, unit tests.
4. Chạy integration/contract tests trong môi trường cô lập.
5. Build artifact/image.
6. Scan, provenance/attestation và policy checks theo yêu cầu.
7. Publish artifact hoặc đưa vào bước release có điều kiện.
8. Lưu test reports, logs và metadata để truy vết.

### 3.3. Quan hệ giữa hai vòng

~~~mermaid
flowchart LR
    Edit["Edit code"] --> Fast["Fast local checks"]
    Fast --> Unit["Focused unit/component tests"]
    Unit --> Run["Run app with dev dependencies"]
    Run --> Edit
    Unit --> Commit["Commit / Pull request"]
    Commit --> CI["CI: pinned toolchain + locked dependencies"]
    CI --> Full["Full test matrix / integration / contract"]
    Full --> Build["Build artifact + provenance"]
    Build --> Review["Review / policy / release gate"]
    Review --> Feedback["Status + reports + diagnostics"]
    Feedback --> Edit
~~~

Sơ đồ mô tả hai vòng phản hồi liên kết. CI là nơi xác minh cuối cho các điều kiện bắt buộc, còn local giúp phát hiện lỗi sớm. **Không nên biến local thành bản sao đầy đủ của toàn bộ hạ tầng CI** nếu chi phí và thời gian không hợp lý.

## 4. Xây dựng một build/test contract làm nguồn chuẩn

Một dự án nên có **hợp đồng build/test** được lưu cùng source hoặc được tham chiếu rõ từ template. Hợp đồng cần trả lời:

- Toolchain nào được hỗ trợ?
- Lệnh chuẩn nào để bootstrap, lint, typecheck, test và build?
- Dependency được khóa và xác minh ra sao?
- Biến môi trường nào bắt buộc, biến nào có default?
- Cần database/cache/queue/API nào cho từng test level?
- Migration/fixture được chạy bằng lệnh nào?
- Test nào chạy nhanh local, test nào chạy trong CI?
- Artifact được tạo ở đâu và làm sao truy vết source?
- Những khác biệt OS/architecture nào được hỗ trợ?
- Cách tái tạo lỗi CI trên local hoặc remote workspace?

### 4.1. Hợp đồng ví dụ

~~~yaml
# dev-workflow.yaml — schema minh họa của tổ chức, không phải chuẩn công cụ.
apiVersion: platform.example/v1
kind: DevelopmentWorkflow
metadata:
  name: checkout-api
  version: "2026.12"
spec:
  toolchain:
    node: "22.12.0"
    packageManager: "pnpm@9.15.0"
    containerEngine: "compose-v2"
  commands:
    bootstrap: "make bootstrap"
    lint: "make lint"
    typecheck: "make typecheck"
    unit: "make test-unit"
    integration: "make test-integration"
    build: "make build"
  dependencies:
    localProfile: "compose-dev"
    integrationProfile: "ephemeral-sandbox"
  tests:
    fastFeedbackMaxSeconds: 90
    requiredInPullRequest:
      - lint
      - typecheck
      - unit
      - integration
  artifact:
    path: "dist/"
    provenanceRequired: true
~~~

Đây là một ví dụ contract tự thiết kế. IDP cần định nghĩa schema, validation, versioning và cách ánh xạ sang CI runner/IDE tasks; không giả định công cụ tự hiểu file này.

### 4.2. Single source of truth cho lệnh

Không nên có ba cách cài dependencies và bốn cách chạy test trong README, Makefile, package scripts và CI. Có thể dùng package scripts/Makefile/task runner làm entrypoint duy nhất; CI gọi lại entrypoint đó. CI có thể thêm wrapper cho report, timeout hoặc artifact upload, nhưng **logic build/test cốt lõi nên nằm trong repository hoặc một workflow versioned được tham chiếu**.

### 4.3. Phân biệt command contract và orchestration

- **Project command**: `make test-unit`, `pnpm build`, `./gradlew test`.
- **Environment orchestration**: tạo DB, cấp secret, mở network, chạy Compose.
- **CI orchestration**: checkout, cache, matrix, artifact, report, approval.
- **Platform provisioning**: cấp workspace, quota, dependency bindings.

Tách các lớp giúp developer có thể chạy project command trong môi trường đã sẵn sàng, còn platform chịu trách nhiệm cấp môi trường và CI chịu trách nhiệm điều phối pipeline.

## 5. Toolchain và dependency phải được kiểm soát

### 5.1. Pin runtime và package manager

Version runtime ảnh hưởng compiler, API, native modules, TLS behavior và package resolution. Nên khai báo version rõ ở một nguồn được công cụ hỗ trợ, ví dụ:

- `.nvmrc`, `.node-version` hoặc `engines` cho Node.js.
- `pyproject.toml` và lockfile cho Python.
- Gradle Wrapper và toolchain declaration cho Java.
- `global.json` cho .NET SDK.
- `rust-toolchain.toml` cho Rust.
- `.tool-versions` nếu tổ chức dùng asdf/mise.

Không nên chỉ ghi “Node 22” nếu local cài patch khác CI và native modules có hành vi khác. Cũng không nên pin version rồi bỏ cập nhật bảo mật; cần quy trình nâng version có kiểm thử và thời hạn hỗ trợ.

### 5.2. Lockfile và integrity

Lockfile mô tả dependency graph đã resolve. Quy tắc thường gặp:

- Commit lockfile vào repository.
- CI dùng chế độ frozen/locked để không tự cập nhật graph.
- Không chỉnh lockfile thủ công khi chưa hiểu resolver.
- Dùng registry được phê duyệt và integrity checks.
- Review thay đổi dependency transitive và script cài đặt.
- Cập nhật định kỳ qua pull request có test.

Ví dụ Node/pnpm:

~~~json
{
  "packageManager": "pnpm@9.15.0",
  "engines": {
    "node": "22.12.x"
  },
  "scripts": {
    "lint": "eslint .",
    "typecheck": "tsc --noEmit",
    "test:unit": "vitest run",
    "test:integration": "vitest run --config vitest.integration.config.ts",
    "build": "tsc -p tsconfig.build.json"
  }
}
~~~

Đây là đoạn minh họa; version và scripts phải khớp project thực tế. CI cần kiểm tra Node/package manager trước khi chạy scripts.

### 5.3. Base image và OS packages

Nếu Dev Container cài compiler, browser hoặc native library, nên pin base image và quản lý version package. Tag mutable như `latest` khiến hai lần build cùng source có thể nhận image khác. Với pipeline cần reproducibility cao, dùng digest đã xác minh và có quy trình cập nhật.

Không pin mọi thứ mãi mãi: base image và OS packages cần cập nhật bảo mật. Reproducibility có nghĩa biết chính xác input của một build, không phải từ chối cập nhật.

### 5.4. Dependency source và offline behavior

Một build có thể phụ thuộc package registry, Git submodule, container registry, download binary/toolchain, OS package repository, external API hoặc code generation service.

Nên khai báo nguồn và kiểm soát network. Nếu developer làm việc offline, cache hoặc mirror có thể giúp nhưng cần xác minh integrity, freshness và provenance. Không giả định cache có nghĩa dependency luôn có sẵn.

## 6. Reproducible build và hermetic build

### 6.1. Reproducible build

Một build có thể tái tạo khi cùng source revision và input đã xác định tạo ra kết quả tương đương theo tiêu chí của dự án. Một số binary có thể khác byte vì timestamp, archive ordering hoặc build metadata; khi đó cần phân biệt **bit-for-bit reproducibility** với **functional equivalence**.

Các yếu tố cần kiểm soát:
- Source commit/submodule.
- Compiler/runtime/build tool version.
- Dependency lockfile và checksums.
- Build flags và environment variables.
- Locale/timezone nếu ảnh hưởng output.
- OS/architecture và native toolchain.
- Generated code và schema inputs.
- External downloads và build-time network.
- Timestamp/build metadata nếu cần byte-identical artifact.

### 6.2. Hermetic build

Hermetic build giới hạn các input bên ngoài: build chỉ đọc những dependency/input đã khai báo và không phụ thuộc ngẫu nhiên vào network hoặc trạng thái máy. Điều này giúp kết quả dễ tái tạo và cache an toàn hơn.

Không phải dự án nào cũng cần hermetic hoàn toàn. Có thể tiến dần:
1. Pin toolchain và lock dependency.
2. Tách code generation khỏi network calls không kiểm soát.
3. Mirror dependencies.
4. Khai báo inputs/outputs rõ.
5. Tắt network trong bước build khi đã có đủ dependency.
6. Ghi provenance và checksum cho artifact.

### 6.3. Tránh build phụ thuộc thời gian và máy

Một số nguồn gây khác biệt:
- Test so sánh timestamp theo timezone local.
- Snapshot chứa absolute path của laptop.
- Build nhúng username hoặc hostname vào binary.
- Script phụ thuộc thứ tự file do filesystem trả về.
- Test dùng random seed không được lưu.
- Download `latest` từ một URL không version.
- Native module compile khác theo CPU architecture.
- Build dùng environment variable không khai báo.

Dùng UTC hoặc timezone test cố định khi phù hợp, seed xác định, sort inputs, normalize paths và khai báo biến môi trường.

### 6.4. Tái tạo build từ metadata

Một build record hữu ích có repository/commit SHA, toolchain/image digest, lockfile hash, build command/flags, OS/architecture, build environment/profile version, artifact digest, test suite revision và provenance/attestation reference nếu có.

Không cần lưu secret để tái tạo; credentials được cấp lại theo identity và policy.

## 7. Chuẩn hóa command surface cho developer

Một project nên có tập lệnh dễ nhớ, ổn định và mô tả rõ tác động.

| Lệnh chuẩn | Mục đích | Phạm vi |
|---|---|---|
| `make doctor` | Kiểm tra toolchain, env, dependency reachability | Read-only nếu có thể |
| `make bootstrap` | Cài dependency và chuẩn bị local | Có thể thay đổi workspace |
| `make dev` | Chạy ứng dụng và dependency dev | Long-running |
| `make lint` | Static/style checks | Nhanh |
| `make typecheck` | Kiểm tra kiểu | Nhanh-vừa |
| `make test-unit` | Unit tests | Nhanh |
| `make test-component` | Component tests | Nhanh-vừa |
| `make test-integration` | Tests với dependency thật/ephemeral | Vừa |
| `make test-e2e` | End-to-end workflow | Chậm, thường CI |
| `make build` | Tạo artifact | Có thể tốn tài nguyên |
| `make clean` | Xóa output/cache được chỉ định | Phải công bố phạm vi |

Tên lệnh có thể khác theo ngôn ngữ, nhưng phải nhất quán giữa tài liệu, IDE và CI. `doctor` không nên tự xóa hoặc cấp quyền; `clean` không nên xóa source/volume ngoài phạm vi công bố.

### 7.1. Makefile minh họa

~~~makefile
.PHONY: doctor bootstrap lint typecheck test-unit test-integration build dev clean

doctor:
	./scripts/dev-doctor.sh

bootstrap:
	corepack pnpm install --frozen-lockfile

lint:
	corepack pnpm lint

typecheck:
	corepack pnpm typecheck

test-unit:
	corepack pnpm test:unit

test-integration:
	./scripts/with-test-dependencies.sh corepack pnpm test:integration

build:
	corepack pnpm build

dev:
	docker compose -f compose.dev.yaml up --wait
	corepack pnpm dev

clean:
	rm -rf dist .turbo
~~~

Ví dụ giả định môi trường có GNU Make, Corepack/pnpm và Docker Compose. Trên Windows native có thể dùng PowerShell script hoặc task runner tương đương; trong WSL/Dev Container cần công bố nơi lệnh được chạy. `clean` ở đây chỉ xóa `dist` và `.turbo`; không xóa database volume.

### 7.2. Script cần có contract lỗi

Một script bootstrap/doctor nên:
- Kiểm tra prerequisite trước khi thay đổi.
- In version và trạng thái, không in secret.
- Dùng exit code ổn định.
- Có timeout cho network checks.
- Phân biệt lỗi user config với platform outage.
- Có remediation rõ.
- Có thể chạy lại an toàn (idempotent) khi phù hợp.

Ví dụ output:

~~~text
Development Doctor — checkout-api
Node.js version                 PASS  22.12.0
pnpm version                    PASS  9.15.0
Lockfile                        PASS  pnpm-lock.yaml found
PostgreSQL sandbox DNS           PASS  postgres.dev.local
PostgreSQL TLS                   PASS  trusted certificate
Application DB role              UNKNOWN  migrations not checked
Required environment variables   PASS  names present, values redacted

Next:
  Run make db-migrate
  Then run make test-integration
~~~

Output chỉ minh họa. Không echo connection string hoặc token; `UNKNOWN` là trạng thái trung thực khi chưa kiểm tra.

## 8. Dev Container và Compose như một phần của build contract

### 8.1. Dev Container nên phản ánh toolchain được hỗ trợ

Dev Container có thể đóng gói runtime, compiler, IDE extensions và các công cụ hỗ trợ. Nó nên tham chiếu version đã pin và chạy cùng command scripts của project. Không nên đưa business logic build/test vào riêng `postCreateCommand` nếu CI không dùng cùng logic.

Ví dụ:

~~~json
{
  "name": "checkout-api",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "remoteUser": "node",
  "postCreateCommand": "corepack enable && make bootstrap",
  "forwardPorts": [3000],
  "customizations": {
    "vscode": {
      "extensions": [
        "dbaeumer.vscode-eslint"
      ]
    }
  }
}
~~~

Image và extension chỉ là ví dụ. Cần xác minh UID, package manager, architecture, version pinning và policy của tổ chức. Dev Container giúp chuẩn hóa toolchain nhưng không tự bảo đảm database, network, secret hoặc CI parity.

### 8.2. Compose cho dependency local

~~~yaml
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: checkout_test
      POSTGRES_USER: checkout_test
      POSTGRES_PASSWORD: local-only-example
    ports:
      - "127.0.0.1:55432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U checkout_test -d checkout_test"]
      interval: 5s
      timeout: 3s
      retries: 12
    volumes:
      - checkout_test_data:/var/lib/postgresql/data

volumes:
  checkout_test_data:
~~~

Đây là database local dùng dữ liệu tổng hợp, không dùng password này ở remote/shared/production. Port bind loopback giới hạn truy cập host; app trong cùng Compose network dùng `postgres:5432`, app chạy trên host dùng `127.0.0.1:55432`.

`pg_isready` chỉ kiểm tra server sẵn sàng nhận kết nối, không xác nhận migration, fixture hay quyền application role. Test harness cần chạy migration và kiểm tra capability riêng.

### 8.3. Local và CI có thể dùng dependency provisioning khác nhau

Local dùng Compose để khởi động nhanh; CI có thể dùng service containers hoặc ephemeral managed sandbox. Cần cùng database major/version hoặc compatibility contract đã xác định; migration command và schema revision; fixture version và seed; application role permissions; timezone/locale nếu ảnh hưởng test; readiness criteria và cleanup behavior.

Nếu local dùng PostgreSQL 16 còn CI dùng 15, khác biệt phải được chủ động chấp nhận và test matrix bao phủ, không phải tình cờ.

## 9. Chiến lược kiểm thử: test pyramid và feedback phù hợp

### 9.1. Các tầng kiểm thử

| Tầng | Mục tiêu | Dependency | Nơi chạy thường gặp |
|---|---|---|---|
| **Static/format/lint** | Quy tắc, syntax, style | Không hoặc toolchain | IDE, local, CI |
| **Unit** | Logic nhỏ, nhanh, cô lập | Fake/mock | Local, CI |
| **Component** | Một component với boundary chính | In-memory hoặc container nhỏ | Local, CI |
| **Integration** | Tương tác DB/queue/storage thật | Ephemeral dependency | Local, CI |
| **Contract** | Tương thích API/event/schema giữa service | Consumer/provider contract | Local subset, CI |
| **End-to-end** | Luồng nghiệp vụ xuyên hệ thống | Môi trường tích hợp | CI/preview |
| **Performance/load** | Latency, throughput, saturation | Môi trường có capacity được kiểm soát | Pipeline chuyên biệt |
| **Security** | SAST, dependency/image scan, policy | Scanner/rule set | IDE/CI/release gates |

Các tầng không phải một công thức tỷ lệ cứng. Một service API có thể có nhiều unit/component tests và một số integration tests; hệ thống event-driven có thể cần contract và replay tests nhiều hơn. Chọn test theo rủi ro và giá trị phát hiện lỗi.

### 9.2. Test pyramid và feedback time

~~~text
             E2E / workflow
          Contract / integration
       Component / service tests
   Unit / static checks / type checks

   Nhanh, nhiều, cô lập  ->  Chậm, ít hơn, môi trường rộng
~~~

Pyramid gợi ý test nhanh/cô lập nên chiếm phần lớn feedback thường xuyên. Nhưng đừng ép mọi test thành unit test chỉ để tăng tốc; cần integration tests để phát hiện vấn đề ở boundary thật.

### 9.3. Chọn subset theo thay đổi

Một monorepo có thể:
- Chạy lint/typecheck trên package bị ảnh hưởng.
- Chạy unit tests của module đã thay đổi.
- Chạy integration tests nếu thay đổi DB/schema/message contract.
- Chạy contract tests khi API/event schema thay đổi.
- Chạy full regression ở CI theo policy hoặc theo lịch.

Selective testing phải an toàn: dependency graph và ownership metadata cần chính xác. Nếu tool không biết impact của thay đổi, chạy test rộng hơn thay vì bỏ sót test bắt buộc.

## 10. Test data, fixtures và migrations

### 10.1. Test data phải tái tạo được

Một test không nên phụ thuộc dữ liệu còn sót lại từ lần chạy trước. Nên có fixture có version và owner; factory tạo dữ liệu theo seed xác định; dataset synthetic với ID/business key ổn định; migration command rõ; reset strategy riêng cho test database; cleanup sau test hoặc TTL cho sandbox; schema compatibility checks.

Không dùng production dump nếu data policy không cho phép. Nếu cần data đại diện, dùng synthetic data hoặc quy trình biến đổi/duyệt được tổ chức cho phép.

### 10.2. Migration là một phần của test setup

Một integration test đáng tin thường thực hiện:
1. Provision database hoặc tạo schema cô lập.
2. Kiểm tra DB readiness.
3. Chạy migration từ trạng thái xác định.
4. Nạp fixture/seed.
5. Xác nhận schema revision và application role.
6. Chạy test.
7. Thu log/report.
8. Cleanup database/schema theo resource ID.

Migration trong local và CI nên gọi cùng script. Tránh một migration thủ công chỉ có trong tài liệu.

### 10.3. Không reset shared database tùy tiện

Lệnh `db reset` có thể xóa dữ liệu người khác nếu endpoint trỏ nhầm shared/staging. Cần xác minh environment classification, database/resource ID, owner/tenant, quyền destructive operation, confirmation hoặc dry-run khi rủi ro cao. Không bao giờ mặc định reset production.

### 10.4. Seed determinism

Random test data cần seed rõ và log seed khi fail. Timestamp nên được đóng băng khi test logic thời gian. Test phải tự tạo record cần thiết, không giả định thứ tự chạy hoặc state từ test trước.

## 11. Ephemeral dependencies và test environment

### 11.1. Vì sao integration test cần dependency thật?

Mock/fake hữu ích cho unit test, nhưng không xác minh SQL syntax, transaction và isolation thực tế; Redis command/version semantics; broker topology, retry, ordering hoặc dead-letter behavior; TLS, authentication và authorization của service; serialization/schema compatibility; migration behavior.

Do đó cần integration test với dependency thật hoặc emulator có contract đủ sát.

### 11.2. Ephemeral environment theo test run

Một test run có thể được cấp database/schema riêng, Redis namespace/instance riêng, queue/vhost/topic riêng, object storage bucket/prefix riêng, API mock hoặc test issuer, network policy và credential riêng. Gắn tất cả với `test_run_id` và TTL. Nếu shared service được dùng, phải có tenant isolation và test không va chạm.

### 11.3. Testcontainers hoặc Compose

Testcontainers có thể giúp test tự cấp dependency container theo test suite, nếu runtime cho phép và có cơ chế cleanup. Compose phù hợp khi developer cần một tập dependency ổn định cho phiên làm việc. CI có thể chạy cả hai nhưng phải pin image và cấu hình.

Không giả định mọi remote workspace cho phép Docker socket hoặc privileged container. Nếu không, dùng managed ephemeral dependency service hoặc CI runner/VM được quản trị.

### 11.4. Readiness nhiều tầng

| Check | Chứng minh | Không chứng minh |
|---|---|---|
| DNS resolves | Tên có thể resolve | Endpoint đang khỏe |
| TCP connect | Có thể mở socket | TLS/auth/schema đúng |
| TLS handshake | Kết nối mã hóa và certificate được chấp nhận | User có quyền |
| Auth succeeds | Principal được xác thực | Có quyền hành động |
| Capability query | Hành động cần thiết được phép | Dữ liệu fixture đúng |
| Migration check | Schema đạt revision yêu cầu | Business flow E2E hoạt động |
| Smoke test | Một luồng cơ bản hoạt động | Toàn bộ test suite đúng |

Portal/doctor nên báo rõ check đã chạy và thời điểm, tránh một badge “Healthy” bao trùm mọi điều kiện.

## 12. Cô lập test song song và tránh flaky tests

### 12.1. Nguồn gây flaky

- Chia sẻ DB/schema hoặc queue giữa test runs.
- Test phụ thuộc thứ tự hoặc state global.
- Race condition và timeout quá ngắn.
- Random data không seed.
- Timezone, locale hoặc đồng hồ hệ thống khác.
- External API rate limit hoặc outage.
- Test chạy song song ghi cùng file/port.
- Async consumer chưa xử lý xong khi assertion chạy.
- Test không cleanup, ảnh hưởng lần sau.
- Resource provisioning chậm nhưng timeout test không tính thời gian cấp phát.

### 12.2. Cô lập theo test run

Mỗi test run nên có namespace/resource ID, schema hoặc tenant riêng. Khi không thể tạo instance riêng, dùng schema/queue prefix và quyền giới hạn; test isolation của cơ chế đó. Không dựa vào tên prefix đơn thuần nếu DB role vẫn có quyền toàn database.

### 12.3. Retry không phải cách sửa flaky test

Retry có thể giúp phân loại lỗi transient, nhưng nếu retry che lỗi deterministic hoặc race condition thì chất lượng bị đánh giá sai. Cần ghi lần chạy đầu và các lần retry; phân loại flaky, infrastructure failure và product bug; có owner và deadline sửa test flaky; không cho test flaky vô thời hạn nằm trong required gate mà không có kế hoạch; dùng quarantine có thời hạn và policy rõ khi cần giữ pipeline hoạt động.

### 12.4. Timeout có ý nghĩa

Timeout nên phân biệt provisioning timeout, dependency readiness timeout, test case timeout, whole suite timeout và cleanup timeout. Nếu một test fail vì sandbox cấp chậm, báo lỗi infrastructure/setup riêng. Không tăng timeout vô hạn cho mọi test chỉ để giảm số lần đỏ.

## 13. Build cache và artifact correctness

### 13.1. Cache phải phản ánh mọi input ảnh hưởng output

Một cache key có thể cần source revision/content hash; toolchain/compiler version; lockfile/dependency hash; build flags/configuration; OS/architecture; generated input/schema; test profile hoặc relevant environment.

Nếu cache key thiếu một input quan trọng, build có thể reuse output sai. Cache quá rộng còn có nguy cơ cross-tenant leakage hoặc cache poisoning.

### 13.2. Phân biệt cache có thể tái tạo và artifact cần lưu

| Loại | Mục đích | Retention |
|---|---|---|
| Dependency download cache | Tránh tải lại package | TTL/eviction |
| Build cache | Tái sử dụng output theo input | Integrity + key correctness |
| Test result cache | Tránh chạy lại test nếu inputs tương đương | Cẩn trọng với external state |
| Build artifact | Kết quả cần review/deploy | Theo release/retention policy |
| Test report | Bằng chứng và debugging | Theo policy CI |
| Provenance/attestation | Truy vết nguồn và quy trình build | Theo policy supply chain |

### 13.3. Artifact cần gắn với source revision

Artifact record nên lưu repository và commit SHA; build run ID; toolchain/image digest; dependency lock hash; build command/profile; artifact digest; test results; provenance/attestation nếu quy trình yêu cầu.

Không publish artifact từ workspace có uncommitted changes như thể đó là artifact chính thức của commit. Nếu có build preview từ working tree, phải đánh dấu rõ trạng thái và không dùng nhầm trong release.

### 13.4. CI cache security

Tách cache giữa untrusted PR và protected release contexts. Không để PR job ghi cache mà release job tin dùng không kiểm chứng. Dùng immutable cache key, integrity validation, permission tối thiểu và cache namespace theo trust tier khi cần.

## 14. CI pipeline tham chiếu

Ví dụ sau minh họa workflow tổng quát cho Node.js; cần điều chỉnh action/version, secrets và runner theo tổ chức. Không chứa token triển khai thực tế.

~~~yaml
name: checkout-api-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  fast-checks:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22.12.0"
          cache: "pnpm"
      - run: corepack enable
      - run: pnpm install --frozen-lockfile
      - run: make lint
      - run: make typecheck
      - run: make test-unit

  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "22.12.0"
      - run: corepack enable
      - run: pnpm install --frozen-lockfile
      - run: make test-integration
~~~

Đây là khung học thuật. Trong production CI, cần pin action theo commit SHA khi policy yêu cầu, cấu hình cache an toàn, service containers hoặc sandbox, timeout, reports, concurrency, permissions và phân biệt fork PR. Ví dụ chưa build/publish/deploy artifact.

### 14.1. CI nên tái sử dụng command contract

CI gọi `make lint`, `make typecheck`, `make test-unit` và `make test-integration` giống developer. Nếu cần wrapper, wrapper nên chỉ xử lý orchestration/report và không sao chép logic test riêng.

### 14.2. Chia job theo dependency và trust

Fast checks có thể chạy song song nếu không phụ thuộc state; integration job cấp dependency riêng; build job tạo artifact từ source revision xác định; release job chỉ nhận artifact/provenance đã qua policy; untrusted PR không nhận secrets hoặc cache có đặc quyền.

### 14.3. Test matrix có chủ đích

Dùng matrix cho OS/architecture/runtime versions được hỗ trợ. Không cần test mọi tổ hợp nếu không có yêu cầu. Nêu rõ supported matrix và lý do các tổ hợp còn lại không được hỗ trợ.

## 15. Khác biệt OS, architecture và local/remote/CI

| Khác biệt | Ví dụ lỗi | Cách giảm |
|---|---|---|
| OS | Path separator, permissions, shell differences | Script portable hoặc profile riêng |
| CPU architecture | Native dependency chỉ có binary amd64 | Pin image/build target, test ARM64 nếu hỗ trợ |
| Filesystem | Case-sensitive vs case-insensitive | Naming rules, CI matrix |
| Timezone/locale | Snapshot/date assertions khác | Set deterministic test locale/timezone |
| Shell | Bash syntax không chạy PowerShell | Wrapper cross-platform hoặc documented shell |
| Container runtime | Testcontainers không có Docker socket | Managed test dependencies/profile |
| Network | Local public internet, CI private registry | Egress/registry contract |
| Credentials | User SSO vs CI workload identity | Cấp identity theo environment, giữ scope |
| Resource limits | Laptop RAM lớn, CI runner nhỏ | Profile tương đương và đo memory/CPU |
| Service version | Local PostgreSQL 16, CI 15 | Pin version hoặc test compatibility matrix |

Không cần ép mọi developer dùng cùng OS. Cần xác định supported platforms và test các khác biệt có ảnh hưởng đến build/test.

## 16. IDE và portal: đưa workflow vào nơi developer làm việc

### 16.1. IDE tasks và launch configurations

IDE có thể cung cấp task lint, typecheck, test-unit, test-integration; debug configuration với environment names đã mô tả; test explorer map đúng command; formatter/linter version được pin; problem matcher hiển thị lỗi theo file/line; link tới CI run và test report.

Không nên hardcode secret trong launch configuration. IDE task cần gọi credential helper/broker hoặc dùng env references được quản lý.

### 16.2. Portal hiển thị capability của project

Service catalog/portal có thể cho developer biết project profile và supported toolchain; lệnh bootstrap/test/build chuẩn; dependency bindings và readiness; test tiers và estimated runtime; local/remote/CI support matrix; link tới runbooks, owner và pipeline; trạng thái build/test gần nhất theo commit.

Catalog mô tả capability và ownership; **không thay thế CI source of truth** và không nên chứa raw secret.

### 16.3. Doctor command và remediation

Doctor nên kiểm tra toolchain, lockfile, env variable names, DNS/TLS/auth, schema revision và dependency readiness. Chỉ kiểm tra những gì cần; không tự động thực hiện destructive reset hoặc cấp quyền mới. Khi fail, đưa mã lỗi ổn định; check nào fail và thời điểm; log đã redacted; hướng sửa; owner hỗ trợ và correlation ID.

## 17. Debug CI failure từ local hoặc remote workspace

### 17.1. Thu thập đủ context

Khi CI fail, cần biết commit SHA và branch/ref; job/step/test name; toolchain version và image digest; lockfile hash; OS/architecture; environment profile và dependency version; test seed, timezone, locale; logs/reports và correlation ID; cache hit/miss và cache key; resource usage/timeout nếu liên quan.

### 17.2. Quy trình tái tạo

1. Checkout đúng commit, không dùng working tree khác.
2. Chọn profile tương ứng OS/runtime khi có thể.
3. Cài dependency theo frozen lockfile.
4. Chạy đúng command/flags của CI.
5. Dùng fixture/seed và dependency versions tương đương.
6. Nếu cần, tái tạo trong remote workspace/CI runner image.
7. So sánh biến môi trường **tên và trạng thái**, không copy secrets production.
8. Xác định khác biệt thực sự trước khi sửa code.

### 17.3. Phân loại lỗi

| Loại | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Product bug | Assertion/logic fail lặp lại với input giống nhau | Debug code |
| Toolchain mismatch | Version/architecture/compiler khác | Đồng bộ pin/profile |
| Dependency outage | DNS/TLS/registry/DB không sẵn sàng | Platform/provider runbook |
| Test data drift | Schema/fixture không đúng | Reset sandbox an toàn, version fixtures |
| Flaky/race | Chạy lại có kết quả khác | Cô lập state, seed, synchronization |
| Resource shortage | OOM/throttling/timeout | Right-size hoặc optimize |
| Cache inconsistency | Cache key thiếu input/stale output | Invalidate có kiểm soát, sửa key |
| Policy denial | Quyền/network bị từ chối | Xác minh scope và policy, không bypass |

### 17.4. “Works locally” cần một phản hồi cụ thể

Thay vì chỉ nói “CI fail”, developer cần thấy ví dụ:
- `TOOLCHAIN_MISMATCH`: expected Node 22.12.0, detected 20.x.
- `MIGRATION_REQUIRED`: schema revision 013, expected 014.
- `DEPENDENCY_NOT_READY`: PostgreSQL DNS OK, TCP timeout.
- `TEST_FLAKY`: failure không lặp lại ở retry, gắn test owner.
- `CACHE_INPUT_MISMATCH`: build cache không tương ứng lockfile hash.

Các mã trên là ví dụ; tổ chức nên chuẩn hóa error taxonomy và remediation.

## 18. Test reports, feedback và chất lượng trải nghiệm

Một pipeline tốt không chỉ xanh/đỏ. Developer cần biết **thay đổi nào gây lỗi, ở đâu, cách tái tạo và ai sở hữu dependency**.

### 18.1. Kết quả cần xuất

- JUnit hoặc test report format được CI/IDE hỗ trợ.
- Coverage theo module/package.
- Lint/typecheck diagnostics.
- Build logs và artifact metadata.
- Flaky test history.
- Dependency/test environment versions.
- Provisioning/cleanup status cho integration test.
- Link tới commit, workflow run và owner.

Không upload secret, production data hoặc raw environment dump vào artifact.

### 18.2. Feedback latency

| Loại feedback | Mục tiêu thiết kế tham khảo | Nơi chạy |
|---|---|---|
| Format/lint file | Gần tức thời | IDE/pre-commit |
| Typecheck/module | Vài giây đến vài phút tùy repo | IDE/local |
| Focused unit tests | Thường dưới vài phút | Local/CI |
| Component/integration | Vài phút, dependency cô lập | Local/CI |
| Full regression/E2E | Có thể lâu hơn, có queue | CI/preview |
| Security/provenance gates | Theo rủi ro và release policy | CI/release |

Các mốc là **mục tiêu thiết kế**, không phải cam kết phổ quát. Monorepo lớn có thể cần test sharding, selective execution và remote cache. Điều quan trọng là phản hồi nhanh cho tác vụ phổ biến và có thể dự đoán cho pipeline đầy đủ.

### 18.3. Phân loại test flaky công bằng

Không nên đổ lỗi developer khi pipeline fail do shared test service outage. CI cần phân biệt product test failure, test infrastructure/provisioning failure, runner/capacity failure, policy/permission failure và flaky test.

Nếu một test bị quarantine, cần owner, issue, thời hạn và lý do; tránh biến quarantine thành nơi chứa test bắt buộc đã hỏng vô thời hạn.

## 19. Security và supply chain trong build/test workflow

Build/test parity phải tương thích với security controls:
- Dependency từ registry được duyệt, lockfile/integrity được kiểm tra.
- CI token theo job/repository/environment, TTL và scope tối thiểu.
- Untrusted PR không truy cập release secrets.
- Cache tách trust tier và xác minh integrity.
- Build artifact gắn commit/toolchain/dependency metadata.
- Image/base image được scan và cập nhật theo policy.
- Test data synthetic hoặc sandbox đúng classification.
- Logs/reports redacted.
- Publish/sign/deploy là bước đặc quyền tách khỏi workspace code tùy ý.

**Reproducible build không đồng nghĩa secure build**: một dependency độc hại được pin vẫn có thể được tái tạo chính xác. Cần kết hợp integrity/provenance, review, vulnerability policy và quyền thực thi.

## 20. Vận hành workflow như một sản phẩm nền tảng

### 20.1. Trách nhiệm

| Nhóm | Trách nhiệm |
|---|---|
| Platform Developer Experience | Template, Dev Container, command contract, docs, doctor, IDE integration |
| Build/CI Platform | Runner images, pipeline orchestration, cache, artifact storage, queue |
| Service owner | Build scripts, test strategy, fixtures, schema/contracts |
| Security/Supply chain | Dependency policy, secrets, provenance, artifact gates |
| SRE/Infrastructure | Dependency sandbox, network, capacity, observability |
| Developer | Chạy lệnh chuẩn, cập nhật tests, báo lỗi kèm run ID |

### 20.2. Versioning và migration

- Version development profile, base image và workflow contract.
- Ghi changelog và compatibility matrix.
- Cho project thời gian migration có thời hạn.
- Hỗ trợ rollback khi toolchain update gây lỗi.
- Cập nhật local/remote/CI cùng một đợt hoặc ghi rõ compatibility window.
- Không âm thầm thay image/tag latest rồi để developer tự điều tra.

### 20.3. Template lifecycle

Template mới nên có bootstrap command và smoke test; unit/integration test mẫu; dependency provisioning; CI pipeline dùng cùng commands; versioned toolchain/lockfile; README/task docs; owner/support route; metrics cho onboarding time và failure.

Mỗi lần cập nhật template nên được kiểm thử trên project mẫu mới tạo, không chỉ chạy test trên template repository.

## 21. KPI đo parity và Developer Experience

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Time to first successful build** | Từ mở project tới build đầu tiên thành công | Onboarding |
| **Time to first successful test** | Từ mở project tới test đầu tiên thành công | Khả năng kiểm thử |
| **Local/CI parity failure rate** | CI fail do môi trường/toolchain/config khác local / tổng CI failures đã phân loại | Mức khác biệt môi trường |
| **Bootstrap success rate** | Bootstrap hoàn tất / tổng lần bootstrap hợp lệ | Chất lượng setup |
| **Build reproducibility rate** | Build lặp lại cùng inputs đạt tiêu chí tương đương / số lần thử | Khả năng tái tạo |
| **Test flakiness rate** | Test không ổn định / tổng test executions hoặc test cases theo định nghĩa | Độ tin cậy |
| **Feedback latency P50/P95** | Thời gian từ command/test start tới kết quả | Tốc độ inner loop |
| **CI queue time** | Từ job accepted tới job start | Capacity và scheduling |
| **Integration environment readiness** | Test dependency sẵn sàng đúng hạn / tổng request | Chất lượng sandbox |
| **Cache hit ratio** | Cache hits / cache lookups hợp lệ | Hiệu quả cache |
| **Artifact traceability** | Artifact có source/toolchain/provenance metadata / tổng artifact thuộc diện đo | Supply chain |
| **Developer task completion** | Tác vụ build/test/debug hoàn tất / tổng tác vụ thử | Giá trị thật |

### 21.1. Ví dụ parity failure rate

Trong một tháng có 200 CI failures đã được phân loại:
- 30 lỗi do toolchain hoặc môi trường local/CI khác nhau.
- 20 lỗi do product/test assertions.
- 15 lỗi do dependency provisioning.
- 10 lỗi do capacity.
- 125 lỗi khác.

~~~text
Local/CI parity failure rate = 30 / 200 × 100% = 15%
Dependency provisioning failures = 15 / 200 × 100% = 7.5%
Capacity failures = 10 / 200 × 100% = 5%
~~~

Số liệu chỉ minh họa. Mẫu số là **CI failures đã phân loại**, không phải tổng số CI runs. Cần taxonomy nhất quán và không gán lỗi product thành parity failure để làm đẹp KPI.

### 21.2. Cắt lát để tìm nguyên nhân

Phân nhóm theo project type, runtime version, OS/architecture, local/remote/CI, profile revision, test tier, dependency type và cache hit/miss. P50 feedback tốt có thể che P95 rất cao ở monorepo hoặc remote region; cần xem cả phân vị và task success.

## 22. Lộ trình triển khai trong Internal Developer Platform

1. **Khảo sát hành trình hiện tại:** các lệnh local, CI, setup ticket, test flakiness, lỗi môi trường và thời gian feedback.
2. **Chuẩn build/test contract:** toolchain, scripts, dependencies, env, migrations, fixtures, artifacts và supported matrix.
3. **Chuẩn một golden path:** Dev Container hoặc local profile, Compose/ephemeral dependencies, doctor và command entrypoints.
4. **Đồng bộ CI:** gọi cùng scripts, pin runner/toolchain, lock dependencies và tách untrusted/trusted jobs.
5. **Thiết kế test layers:** unit/component/integration/contract/E2E theo rủi ro, có fixtures và cleanup.
6. **Tối ưu feedback:** selective tests, IDE tasks, test reports, local cache và remote cache an toàn.
7. **Chuẩn artifact:** commit, toolchain, lock hash, test results, digest và provenance.
8. **Thêm observability:** phân loại lỗi product, environment, provisioning, capacity, policy và flaky.
9. **Đưa vào catalog/template:** owner, lệnh, dependency profile, support matrix và runbooks.
10. **Đo và cải thiện:** first build/test, parity failure, feedback P95, flakiness, task completion và support tickets.

### 22.1. MVP có ích

Một MVP có thể gồm một project type phổ biến (ví dụ Node API); một toolchain version được pin và lockfile; một `make doctor`, `make bootstrap`, `make test-unit`, `make test-integration`, `make build`; local Compose hoặc managed ephemeral PostgreSQL có migration/fixtures; Dev Container/remote profile được hỗ trợ; CI gọi lại cùng command scripts; test report và mã lỗi dễ hiểu; dashboard time-to-first-test và CI parity failures.

Không cần ngay lập tức chuyển mọi dự án sang hermetic build hoặc remote execution. Bắt đầu với **một đường build/test end-to-end ổn định**, rồi mở rộng dựa trên bằng chứng.

## 23. Bài tập tình huống: đồng bộ trải nghiệm build/test cho checkout-api

**Bối cảnh:** công ty có 100 developer làm TypeScript checkout-api, một worker Java và một Python data service. Developer dùng Windows/WSL2, macOS ARM64 và Linux. CI dùng Linux amd64 runner. checkout-api cần PostgreSQL, Redis và message broker cho integration tests.

Hiện trạng:
- Local Node 20 hoặc 22 tùy máy; CI dùng Node 22.
- Package manager có người dùng npm, người dùng pnpm.
- CI cài dependency không frozen lockfile.
- Unit tests chạy local trong 45 giây nhưng CI mất 8 phút.
- Integration test dùng shared database, đôi lúc fail vì dữ liệu của team khác.
- Test chạy lại lần hai thường xanh.
- Build cache chia sẻ giữa PR và protected branch.
- README nói `npm test`, Makefile gọi `pnpm test`, CI gọi command riêng.
- Developer không biết test nào cần DB thật và test nào có thể mock.

### Yêu cầu

1. **Build/test contract:** định nghĩa toolchain, package manager, commands và required dependencies.
2. **Inner/outer loop:** chọn checks chạy khi save, trước commit, khi PR và khi release.
3. **Dependency pinning:** đề xuất cách quản lý Node, pnpm, lockfile, base image và OS packages.
4. **Reproducibility:** nêu inputs cần cố định để build/test có thể tái tạo.
5. **Test strategy:** phân loại unit, component, integration, contract và E2E; giải thích test nào cần DB/Redis/broker thật.
6. **Data isolation:** thiết kế per-test schema hoặc ephemeral database, migration và fixtures.
7. **Parallelization:** xử lý race, unique resource IDs, queue names, ports và cleanup.
8. **CI parity:** sửa workflow để CI gọi cùng scripts và báo lỗi có thể tái tạo local.
9. **Cache safety:** tách untrusted PR và trusted release cache; chọn cache key inputs.
10. **Cross-platform:** xử lý macOS ARM64 và Windows/WSL2 so với Linux amd64.
11. **Debugging:** xây quy trình khi CI fail nhưng local pass.
12. **Metrics:** chọn ba KPI feedback/DX và ba KPI reliability/parity; định nghĩa mẫu số.
13. **Rollout:** lập kế hoạch pilot một service rồi mở rộng sang Java/Python.

### Gợi ý hướng giải

Chọn một Node version và pnpm version được hỗ trợ, commit lockfile, CI dùng frozen install. Tạo scripts chuẩn cho lint/typecheck/unit/integration/build và Makefile chỉ làm wrapper. Unit tests dùng fake dependencies; integration tests cấp PostgreSQL/Redis/broker cô lập theo run ID, chạy migration và fixtures. CI gọi cùng command scripts, nhưng orchestrate ephemeral services và upload reports.

Tách cache PR khỏi protected release, key theo lockfile/toolchain/OS/architecture/build inputs. Với native modules, test matrix amd64/arm64 nếu tổ chức hỗ trợ. Khi CI fail, checkout đúng commit, kiểm tra toolchain và dependency, chạy đúng command/seed/profile rồi phân loại lỗi product, environment, dependency, cache hoặc flaky.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| **Single source of truth** | README, local và CI dùng cùng command contract |
| **Toolchain parity** | Runtime, package manager, lockfile và image được kiểm soát |
| **Test isolation** | Không dùng shared mutable data giữa test runs |
| **Feedback design** | Inner loop nhanh, outer loop đủ coverage |
| **Reproducibility** | Có source/toolchain/dependency/test metadata |
| **Cache correctness** | Cache key đủ inputs và phân tách trust |
| **Cross-platform** | Supported matrix rõ và khác biệt được test |
| **Debuggability** | CI reports, logs, run IDs và remediation cụ thể |

## 24. Câu hỏi tự kiểm tra

1. Build/test parity khác với việc chạy mọi thứ trên cùng một máy như thế nào?
2. Vì sao local và CI có thể dùng dependency provisioning khác nhau nhưng vẫn giữ parity?
3. Inner loop và outer loop có mục tiêu khác nhau ra sao?
4. Vì sao CI nên gọi lại command scripts của repository?
5. Lockfile bảo đảm điều gì và không bảo đảm điều gì?
6. Reproducible build khác hermetic build như thế nào?
7. Những input nào cần được ghi để tái tạo artifact?
8. Vì sao pin image version mà không cập nhật bảo mật cũng là rủi ro?
9. Unit test, component test và integration test khác nhau thế nào?
10. Khi nào cần DB thật thay vì mock?
11. Vì sao `pg_isready` không chứng minh migration/fixtures đã sẵn sàng?
12. Làm thế nào cô lập test song song khi dùng database hoặc queue?
13. Retry test có thể che giấu vấn đề nào?
14. Vì sao timeout provisioning cần tách khỏi timeout test case?
15. Cache key thiếu toolchain version có thể gây lỗi gì?
16. Vì sao không nên cho untrusted PR ghi cache mà release job tin dùng?
17. Artifact cần metadata nào để truy vết source và build inputs?
18. Làm sao tái tạo CI failure local mà không sao chép production secret?
19. Những khác biệt nào giữa ARM64 và amd64 có thể ảnh hưởng native dependencies?
20. Khi nào selective testing có nguy cơ bỏ sót test?
21. IDE tasks và service catalog có vai trò gì trong trải nghiệm build/test?
22. Vì sao test report cần phân biệt product failure và infrastructure failure?
23. KPI nào phản ánh parity failure rate và cần mẫu số nào?
24. Làm sao tối ưu feedback latency mà không bỏ qua integration risk?
25. Một pipeline xanh có chứng minh artifact an toàn không? Vì sao?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Build/test parity** | Mức tương thích của build/test giữa các môi trường |
| **Inner loop** | Vòng phản hồi ngắn khi developer viết và kiểm tra code |
| **Outer loop** | Pipeline kiểm chứng rộng hơn như CI/release |
| **Reproducible build** | Build có thể tái tạo với inputs được xác định |
| **Hermetic build** | Build giới hạn inputs và phụ thuộc ngoài không khai báo |
| **Lockfile** | Ghi dependency graph đã resolve và version cụ thể |
| **Fixture** | Dữ liệu có cấu trúc dùng cho test |
| **Ephemeral dependency** | Dependency được tạo riêng và dọn sau test/job |
| **Test flakiness** | Test có kết quả không ổn định với cùng điều kiện dự kiến |
| **Build cache** | Lưu output/input để tránh thực hiện lại công việc |
| **Artifact provenance** | Metadata truy vết nguồn và quy trình tạo artifact |
| **Selective testing** | Chỉ chạy test liên quan theo impact/dependency graph |
| **Feedback latency** | Thời gian từ thao tác tới kết quả có ích |
| **Test isolation** | Ngăn test runs tác động trạng thái của nhau |
| **Golden path** | Quy trình được nền tảng hỗ trợ và chuẩn hóa |

## Kết luận

**Giữ trải nghiệm phát triển tương thích với quy trình build và kiểm thử** đòi hỏi một hợp đồng chung về **toolchain, dependency, command, configuration, data, test layers và artifact** xuyên suốt local, Dev Container, remote workspace và CI. Reproducibility, lockfile, fixtures, ephemeral dependencies, cache correctness và test isolation giúp giảm khác biệt môi trường; inner loop cung cấp phản hồi nhanh, còn outer loop xác minh đầy đủ hơn trước khi release.

Trong **Internal Developer Platform**, năng lực này cần được đưa vào template, development profile, service catalog, IDE tasks, self-service dependency provisioning và CI integration. Developer phải biết cách bootstrap, chạy test phù hợp, tái tạo CI failure và xem kết quả có ngữ cảnh. Platform team cần đo **time-to-first-build/test, feedback latency, parity failures, flakiness và task completion**. Mục tiêu là giảm thời gian đoán mò và sửa lỗi môi trường để developer tập trung vào thay đổi sản phẩm với build/test đáng tin cậy.

