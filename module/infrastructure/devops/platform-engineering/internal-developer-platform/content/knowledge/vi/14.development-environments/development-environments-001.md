# Chuẩn hóa công cụ phát triển và phụ thuộc theo loại dự án

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một phần quan trọng của lộ trình đó là giúp lập trình viên bắt đầu phát triển nhanh trên máy cá nhân hoặc môi trường phát triển từ xa với bộ công cụ và phụ thuộc nhất quán.

Môi trường lập trình thường bao gồm hệ điều hành hoặc image nền, runtime, compiler, package manager, công cụ build, dependency, dịch vụ hỗ trợ, cấu hình, secret reference và tích hợp IDE. Nếu mỗi người tự cài phiên bản khác nhau, dự án có thể chạy trên máy của người này nhưng lỗi trên máy người khác hoặc trong CI. Chuẩn hóa giúp giảm khác biệt, rút ngắn onboarding và tạo cơ sở tái tạo lỗi.

Chuẩn hóa không có nghĩa mọi dự án phải dùng cùng một runtime hay một IDE. IDP cần định nghĩa các profile theo loại dự án, công bố phiên bản được hỗ trợ và cung cấp cách khởi tạo có thể lặp lại. Nhóm phát triển vẫn có thể lựa chọn công nghệ trong phạm vi được hỗ trợ và có quy trình đề xuất profile mới khi nhu cầu thay đổi.

## 1. Mục tiêu của môi trường lập trình chuẩn

Một môi trường lập trình chuẩn cần giúp người phát triển trả lời được các câu hỏi:

- Cần cài công cụ nào và phiên bản nào để làm việc với dự án?
- Làm thế nào để cài dependency một cách nhất quán?
- Làm thế nào để chạy ứng dụng và các dịch vụ phụ thuộc như database, cache hoặc queue?
- Làm thế nào để chạy test, lint, format và build giống với pipeline CI?
- Cấu hình nào có thể chia sẻ, cấu hình nào phải lấy từ secret manager?
- Làm thế nào để nâng cấp runtime hoặc dependency mà không làm hỏng dự án?
- Nếu môi trường bị lỗi hoặc máy mới được cấp, làm sao tái tạo lại trạng thái làm việc?

Những mục tiêu quan trọng gồm:

1. **Tính tái lập:** cùng một revision của dự án có thể tạo ra môi trường tương đương trên máy khác hoặc trong CI.
2. **Onboarding nhanh:** lập trình viên mới có thể clone dự án, khởi tạo công cụ và chạy test bằng một quy trình rõ ràng.
3. **Tương thích:** phiên bản runtime và dependency phù hợp với kiến trúc, CI và môi trường triển khai.
4. **An toàn:** công cụ và package đến từ nguồn tin cậy; secret không bị lưu trong repository hoặc image.
5. **Hiệu quả:** tận dụng cache và profile phù hợp để giảm thời gian cài đặt, build và tiêu thụ tài nguyên.
6. **Có thể duy trì:** phiên bản được hỗ trợ, có owner, lịch nâng cấp và quy trình loại bỏ công cụ lỗi thời.

## 2. Mô hình hóa môi trường lập trình

Môi trường lập trình có thể chạy trực tiếp trên máy cá nhân, trong container hoặc trên máy phát triển từ xa. IDP nên mô tả môi trường bằng một profile có phiên bản thay vì chỉ đưa ra danh sách lệnh cài đặt rời rạc.

Một profile có thể bao gồm:

- Loại dự án và ngôn ngữ chính.
- Hệ điều hành hoặc base image.
- Runtime, compiler và toolchain version.
- Package manager và cấu hình registry.
- Dependency manifest và lockfile.
- Công cụ build, test, lint, format và debug.
- Dịch vụ phụ thuộc cần chạy local hoặc sandbox.
- Biến cấu hình không nhạy cảm và secret reference.
- IDE extensions hoặc cấu hình editor được khuyến nghị.
- Lệnh bootstrap, verify, run, test và cleanup.

### Các hình thức triển khai môi trường

| Hình thức | Đặc điểm | Phù hợp khi |
|---|---|---|
| Native local | Runtime và công cụ được cài trên máy lập trình viên | Dự án nhẹ, toolchain tương thích với hệ điều hành cá nhân |
| Containerized local | Công cụ và dịch vụ chạy trong container | Cần môi trường nhất quán giữa nhiều hệ điều hành |
| Remote development | IDE kết nối tới máy hoặc workspace từ xa | Dự án cần tài nguyên lớn, toolchain đặc thù hoặc dữ liệu không nên tải về máy cá nhân |
| Hybrid | IDE chạy local, runtime hoặc dependency chạy trong container/remote | Muốn giữ trải nghiệm IDE nhưng cô lập runtime và dịch vụ |

Không có một hình thức phù hợp cho mọi dự án. IDP có thể hỗ trợ nhiều lựa chọn nhưng cần chỉ rõ hình thức nào được kiểm thử và hỗ trợ chính thức.

### Phân biệt profile dự án và môi trường triển khai

Profile môi trường lập trình mô tả công cụ cần để phát triển và kiểm thử mã nguồn. Môi trường triển khai như development, staging và production mô tả nơi ứng dụng chạy sau khi build. Hai khái niệm liên quan nhưng không đồng nhất.

Ví dụ, lập trình viên có thể chạy API và PostgreSQL trong container trên máy cá nhân; pipeline sau đó deploy cùng artifact lên namespace development trên Kubernetes. Cấu hình local cần tương thích về giao thức và phiên bản cần thiết, nhưng không cần sao chép toàn bộ hạ tầng production.

## 3. Chuẩn hóa runtime và toolchain

Runtime và compiler ảnh hưởng trực tiếp đến hành vi ứng dụng, kết quả build và khả năng tương thích. Dự án cần khai báo phiên bản rõ ràng, tránh phụ thuộc vào phiên bản “mới nhất” đang có trên máy.

### Chọn và ghim phiên bản

Những thành phần nên được khai báo hoặc ghim phiên bản gồm:

- Runtime như Node.js, Python, Java, .NET hoặc Go.
- Compiler và SDK tương ứng.
- Package manager và phiên bản của nó.
- Build tool như Maven, Gradle, npm, pnpm, Poetry, uv hoặc Cargo.
- Công cụ sinh mã, migration, lint và test khi chúng ảnh hưởng tới kết quả.
- Base image nếu môi trường dùng container.

Có thể dùng các file chuẩn của hệ sinh thái như `package.json` cùng lockfile, `.python-version`, `pyproject.toml`, `go.mod`, `global.json`, `rust-toolchain.toml` hoặc cấu hình toolchain tương ứng. Một file quản lý phiên bản tổng quát như mise/asdf có thể bổ sung để điều phối nhiều công cụ, nhưng cần công bố công cụ đó và phiên bản được hỗ trợ.

Không nên chỉ ghi phiên bản trong README rồi để môi trường thực tế tự chọn. Bootstrap script hoặc container definition cần đọc cùng nguồn khai báo để tránh tài liệu và cấu hình bị lệch.

### Ma trận runtime theo loại dự án

| Loại dự án | Toolchain thường cần | File khai báo nên có |
|---|---|---|
| Node.js API / frontend | Node.js, npm/pnpm/yarn, compiler hoặc bundler | `package.json`, lockfile, `.npmrc` nếu cần |
| Python service | Python, pip/uv/Poetry hoặc công cụ được chọn | `pyproject.toml`, lockfile hoặc file constraints |
| Java service | JDK, Maven hoặc Gradle | `pom.xml` hoặc `build.gradle(.kts)`, wrapper và dependency lock khi dùng |
| Go service | Go toolchain, Go modules | `go.mod`, `go.sum` |
| .NET service | .NET SDK, NuGet | `global.json`, project file và `packages.lock.json` nếu bật lock |
| Rust service | Rust toolchain, Cargo | `rust-toolchain.toml`, `Cargo.toml`, `Cargo.lock` |

Bảng trên là ví dụ phổ biến. Mỗi module hoặc service cần xác định phiên bản thực tế theo compatibility matrix của dự án và runtime triển khai.

### Toolchain cần tương thích với CI

Máy lập trình và CI nên dùng cùng phiên bản runtime, package manager và lệnh kiểm tra chính. Nếu local dùng Node.js 22 nhưng CI dùng Node.js 20, một số API hoặc hành vi build có thể khác nhau. Nếu local cài dependency bằng một package manager nhưng CI dùng công cụ khác, lockfile có thể bị diễn giải khác hoặc bị thay đổi ngoài dự kiến.

IDP nên cung cấp một lệnh hoặc task chuẩn, ví dụ `make verify`, `task verify` hoặc script tương đương, để chạy lint, test và build theo đúng profile. Pipeline CI nên gọi cùng task hoặc cùng tập lệnh nền tảng thay vì duy trì một bản sao logic riêng.

## 4. Quản lý dependency và lockfile

Dependency có thể được chia thành:

- **Runtime dependencies:** package cần thiết khi ứng dụng chạy.
- **Development dependencies:** công cụ test, lint, format, type check hoặc code generation.
- **Build dependencies:** compiler, plugin và công cụ tạo artifact.
- **External service dependencies:** database, cache, queue, object storage hoặc API bên ngoài.
- **System dependencies:** thư viện native, OS package, certificate hoặc binary cần có trong môi trường.

Việc phân loại giúp tránh đưa công cụ chỉ dùng lúc phát triển vào image runtime và giúp kiểm soát những phụ thuộc có thể ảnh hưởng bảo mật hoặc khả năng tái tạo.

### Manifest và lockfile

Manifest mô tả dependency trực tiếp và các ràng buộc phiên bản. Lockfile ghi lại cây dependency đã giải quyết cụ thể, thường gồm phiên bản và thông tin integrity. Khi hệ sinh thái hỗ trợ lockfile, dự án ứng dụng thường nên commit file này để các máy cài cùng một tập dependency.

Ví dụ:

| Hệ sinh thái | Manifest | Lockfile phổ biến |
|---|---|---|
| npm | `package.json` | `package-lock.json` |
| pnpm | `package.json` | `pnpm-lock.yaml` |
| Yarn | `package.json` | `yarn.lock` |
| Python | `pyproject.toml` hoặc requirements | Lockfile của công cụ được chọn hoặc constraints đã ghim |
| Go | `go.mod` | `go.sum` |
| Rust | `Cargo.toml` | `Cargo.lock` |
| .NET | project file | `packages.lock.json` nếu dùng NuGet lock mode |

Không phải mọi loại dự án đều quản lý dependency giống nhau. Ví dụ, thư viện dùng cho nhiều ứng dụng có thể có quy tắc lockfile khác ứng dụng triển khai; cần theo hướng dẫn của package manager và chính sách repository.

### Dependency reproducibility

Để tái tạo dependency đáng tin cậy:

1. Khai báo dependency trực tiếp và giới hạn phiên bản hợp lý.
2. Tạo hoặc cập nhật lockfile bằng package manager đã thống nhất.
3. Kiểm tra lockfile được cập nhật cùng thay đổi manifest.
4. Dùng registry hoặc mirror được tổ chức tin cậy.
5. Xác minh integrity/checksum khi công cụ hỗ trợ.
6. Chạy test sau khi resolve dependency.
7. Quét lỗ hổng và theo dõi dependency lỗi thời.

Không nên dùng wildcard hoặc tag có thể thay đổi như `latest` cho dependency quan trọng trong môi trường cần tái lập. Với container base image, ưu tiên version rõ ràng và cân nhắc digest bất biến cho những workload cần mức kiểm soát cao.

### Cập nhật dependency có kiểm soát

Ghim phiên bản giúp tái lập nhưng không có nghĩa giữ dependency cũ mãi mãi. Nhóm cần lịch cập nhật, công cụ phát hiện bản vá, kiểm thử tương thích và quy trình xử lý breaking change. Bot cập nhật dependency có thể tạo pull request, nhưng merge cần dựa trên test, policy và đánh giá rủi ro phù hợp.

## 5. Container hóa môi trường phát triển

Container có thể đóng gói runtime, compiler và system dependencies để giảm khác biệt giữa máy lập trình viên. Một cấu hình dev container hoặc Docker Compose có thể mô tả môi trường phát triển cùng các dịch vụ phụ thuộc.

Ví dụ cấu trúc project:

```text
orders-api/
  .devcontainer/
    devcontainer.json
    Dockerfile
  compose.yaml
  src/
  tests/
  package.json
  package-lock.json
  README.md
```

Ví dụ `devcontainer.json` rút gọn:

```json
{
  "name": "orders-api-dev",
  "build": {
    "dockerfile": "Dockerfile",
    "context": ".."
  },
  "features": {},
  "customizations": {
    "vscode": {
      "extensions": ["dbaeumer.vscode-eslint"]
    }
  },
  "postCreateCommand": "npm ci",
  "forwardPorts": [3000]
}
```

Ví dụ chỉ minh họa cách mô tả môi trường. Extension, command và port phải phù hợp với dự án và công cụ thực tế. Không nên đưa credential vào file này vì file thường được commit vào repository.

### Docker Compose cho dịch vụ phụ thuộc

Một API có thể cần PostgreSQL và Redis để chạy integration test. Compose giúp lập trình viên khởi động các dịch vụ này theo cấu hình có thể chia sẻ:

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-only
    ports:
      - "127.0.0.1:5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10

  redis:
    image: redis:7
    ports:
      - "127.0.0.1:6379:6379"

  api:
    build: .
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_started
    environment:
      DATABASE_URL: postgres://app:local-only@postgres:5432/orders
      REDIS_URL: redis://redis:6379
    ports:
      - "127.0.0.1:3000:3000"
```

Mật khẩu `local-only` ở đây chỉ là giá trị minh họa cho môi trường local cô lập, không được tái sử dụng ở bất kỳ môi trường chia sẻ hoặc production nào. Không bind port ra toàn bộ network nếu không cần; ví dụ giới hạn vào loopback. Với môi trường thật, dùng secret manager và identity phù hợp.

### Giới hạn của containerized development

Container không loại bỏ mọi khác biệt. Kiến trúc CPU, kernel, filesystem, network và quyền Docker/Podman trên host có thể ảnh hưởng hành vi. Một số công cụ cần truy cập USB, GPU hoặc hệ thống native có thể cần cấu hình riêng. IDP nên kiểm thử các profile trên những hệ điều hành và kiến trúc được hỗ trợ.

## 6. Chuẩn hóa theo loại dự án

Không nên xây một profile khổng lồ cho mọi công nghệ. Có thể định nghĩa project archetype theo loại workload và nhu cầu phổ biến.

### API service

Một profile API service thường cần:

- Runtime và framework version được hỗ trợ.
- Package manager cùng lockfile.
- Lệnh run, test, lint, format và build thống nhất.
- Database/cache/queue local hoặc sandbox nếu cần.
- Health endpoint và telemetry cơ bản.
- Container build và cấu hình CI tương thích.
- Secret reference, identity và cấu hình không nhạy cảm.

### Frontend application

Profile frontend thường cần:

- Node.js và package manager version.
- Lockfile và registry.
- Dev server, build tool và test runner.
- Browser testing hoặc công cụ kiểm thử giao diện.
- Biến cấu hình public được phân biệt với secret server-side.
- Mock API hoặc sandbox backend để phát triển độc lập.

Không đưa secret vào biến môi trường được bundle vào JavaScript phía trình duyệt. Bất kỳ giá trị nào được đóng gói vào frontend artifact đều có thể được người dùng cuối quan sát.

### Data pipeline hoặc batch job

Profile data workload có thể cần:

- Runtime như Python, Java hoặc Scala theo engine sử dụng.
- Công cụ quản lý dependency và môi trường notebook nếu có.
- Local test engine hoặc container tương thích.
- Dataset mẫu hoặc synthetic data.
- Schema validation, data quality test và migration tool.
- Quy tắc xử lý credential tới object storage, warehouse hoặc queue.

Không nên tải dữ liệu production nhạy cảm về local chỉ để chạy thử pipeline. Cần cung cấp dataset đã được phê duyệt hoặc sandbox có kiểm soát.

### Worker, event consumer hoặc microservice

Profile này thường cần:

- Runtime và toolchain tương thích với broker/client library.
- Broker local hoặc sandbox như Kafka/RabbitMQ tùy nền tảng.
- Công cụ tạo và đọc message test.
- Cấu hình retry, dead-letter và idempotency để kiểm thử.
- Health/readiness và telemetry về lag, throughput, error.

### Infrastructure-as-Code project

Profile IaC cần:

- Phiên bản Terraform/OpenTofu hoặc công cụ được tổ chức hỗ trợ.
- Provider plugin version và lockfile.
- Linter, formatter, validator và policy checker.
- Backend/state access qua identity được cấp đúng phạm vi.
- Cơ chế plan review trước apply.
- Workspace/account sandbox để thử nghiệm.

Không nên cấp credential quản trị cloud rộng cho môi trường local. Nên dùng SSO hoặc short-lived credential, tách account sandbox và production, đồng thời kiểm tra policy trước khi apply.

## 7. Dịch vụ phụ thuộc và cấu hình local

Nhiều dự án không thể chạy chỉ với runtime và package. Chúng cần database, cache, message broker, object storage, email sandbox hoặc API phụ trợ. IDP nên mô tả dependency theo profile và cung cấp cách chạy hoặc kết nối được hỗ trợ.

Các lựa chọn thường gặp:

- Container local cho database, cache hoặc broker.
- Service sandbox do nền tảng cấp phát theo team.
- Mock hoặc stub cho API bên ngoài.
- Testcontainers hoặc công cụ tương tự để test tạo dependency theo vòng đời test.
- Remote development workspace kết nối tới dịch vụ dùng chung có phân quyền.

Lựa chọn nào phù hợp phụ thuộc chi phí, tính tương thích và yêu cầu test. Database local có thể đủ cho phát triển schema; test trên managed database sandbox có thể cần thiết nếu ứng dụng phụ thuộc tính năng riêng của provider.

### Cấu hình không nhạy cảm và secret

Cấu hình không nhạy cảm như port, log level hoặc feature flag local có thể lưu trong file mẫu. Secret như token, password hoặc private key cần được lấy từ secret manager hoặc cơ chế cấp credential an toàn.

Một file `.env.example` có thể liệt kê tên biến mà không chứa giá trị bí mật:

```dotenv
APP_PORT=3000
LOG_LEVEL=debug
DATABASE_URL=
REDIS_URL=
PAYMENT_API_TOKEN=
```

File `.env` thực tế nên nằm trong `.gitignore`, được tạo từ secret store hoặc hướng dẫn local an toàn. Không commit file có giá trị thật và không ghi secret vào terminal transcript, log CI hoặc tài liệu.

### Kiểm soát dependency ngoài

Nếu môi trường cần API bên ngoài, nên cung cấp sandbox/test account hoặc mock server. Cần giới hạn network egress, dữ liệu gửi ra và chi phí. Một lệnh test local không nên vô tình gọi endpoint production hoặc gửi email/thanh toán thật.

## 8. Bootstrap và trải nghiệm onboarding

IDP có thể đóng gói quy trình khởi tạo thành lệnh chuẩn. Ví dụ minh họa:

```bash
# Kiểm tra công cụ cần thiết
idpctl dev doctor

# Khởi tạo môi trường theo profile của dự án
idpctl dev setup --profile api-service

# Khởi động dependency local
idpctl dev services up

# Chạy kiểm tra chuẩn
idpctl dev verify

# Dừng và dọn dependency local
idpctl dev services down
```

Các lệnh trên minh họa một CLI nội bộ có thể được xây dựng; tên và hành vi thực tế tùy nền tảng. Dù dùng CLI hay script, quy trình cần có các đặc tính:

- Có thể chạy lại mà không phá môi trường hiện có.
- Kiểm tra prerequisite và thông báo thiếu công cụ rõ ràng.
- Không tự ý nâng cấp runtime hoặc xóa dữ liệu người dùng.
- Có thể xem bước đang chạy và log khi thất bại.
- Hỗ trợ Windows, macOS hoặc Linux theo phạm vi đã công bố.
- Có bước verify độc lập để xác nhận môi trường sẵn sàng.
- Có cleanup và hướng dẫn phục hồi khi setup dừng giữa chừng.

### Một lệnh bootstrap không nên che giấu quá nhiều

Lệnh `setup` thuận tiện nhưng cần cho người dùng biết nó cài gì, tải gì, thay đổi file nào và cần quyền nào. Với thay đổi lớn, có thể cung cấp chế độ plan hoặc xác nhận trước khi chạy. Điều này đặc biệt quan trọng khi bootstrap cài system package hoặc cấu hình credential.

## 9. Giữ local development gần CI

Local và CI không nhất thiết phải giống nhau tuyệt đối, nhưng các bước build và verify cần có tính nhất quán. Nếu local test pass nhưng CI thất bại do khác runtime hoặc dependency, developer mất thời gian tìm nguyên nhân môi trường.

Một cách tiếp cận là chia sẻ script/task:

```makefile
.PHONY: install verify test lint build

install:
	npm ci

test:
	npm test

lint:
	npm run lint

build:
	npm run build

verify: lint test build
```

Đây là ví dụ cho dự án Node.js có Make sẵn; dự án Windows hoặc hệ sinh thái khác có thể dùng npm scripts, Taskfile, just hoặc CLI của IDP. Mục tiêu là local và CI gọi cùng logic, không phải bắt mọi team sử dụng cùng một công cụ điều phối lệnh.

CI nên kiểm tra:

- Phiên bản runtime/toolchain đúng với khai báo.
- Lockfile đồng bộ với manifest.
- Format, lint, type check và unit/integration test.
- Build artifact theo cách tái lập.
- Security scan và policy của dependency.
- Các bước verify trong tài liệu onboarding.

Nếu local cần dịch vụ phụ thuộc, CI nên dùng service container hoặc sandbox tương đương. Cần công bố khác biệt còn lại, ví dụ local dùng PostgreSQL container trong khi CI dùng managed test database.

## 10. Bảo mật chuỗi cung ứng công cụ và dependency

Toolchain và package là một phần của software supply chain. Một môi trường lập trình chuẩn cần giảm nguy cơ cài package giả mạo, dependency có lỗ hổng hoặc script cài đặt thực thi mã không mong muốn.

Các biện pháp có thể gồm:

- Dùng package registry nội bộ hoặc mirror được kiểm soát khi phù hợp.
- Xác minh integrity/checksum và chữ ký khi hệ sinh thái hỗ trợ.
- Quét dependency và license theo policy tổ chức.
- Dùng base image có nguồn gốc và quy trình cập nhật rõ.
- Hạn chế quyền của script bootstrap và build process.
- Không dùng credential cá nhân hoặc token dài hạn trong container dev.
- Theo dõi end-of-life của runtime và công cụ.
- Tạo SBOM cho artifact khi quy trình release yêu cầu.

Không phải mọi dependency đều cần bị chặn chỉ vì có cảnh báo. Policy nên phân loại mức độ nghiêm trọng, khả năng khai thác, phạm vi sử dụng và ngoại lệ được phê duyệt. Người dùng cần nhận thông tin đủ để nâng cấp hoặc xin exception.

### Cache dependency có kiểm soát

Cache giúp giảm thời gian cài package và build. Tuy nhiên, cache cần được phân vùng theo project, runtime, lockfile hoặc kiến trúc khi cần; không nên để dữ liệu từ một nguồn không tin cậy làm ảnh hưởng build của dự án khác. Khi lockfile thay đổi, cache key cần thay đổi phù hợp để tránh sử dụng artifact không tương thích.

## 11. Nâng cấp profile và xử lý lệch phiên bản

Runtime và dependency liên tục có bản vá và phiên bản mới. Nhóm nền tảng cần công bố:

- Phiên bản hiện hành được khuyến nghị.
- Phiên bản còn được hỗ trợ và thời điểm kết thúc hỗ trợ.
- Phiên bản legacy chỉ được dùng trong trường hợp có lý do.
- Quy trình nâng cấp và migration guide.
- Ma trận tương thích giữa runtime, framework, base image và CI.
- Cách xin exception có thời hạn nếu chưa thể nâng cấp.

Không nên tự động thay runtime trên máy developer mà không thông báo. Có thể mở pull request cập nhật file version, lockfile và container definition; pipeline chạy test để nhóm review trước khi merge.

### Kiểm tra drift giữa khai báo và thực tế

Môi trường có thể bị lệch khi developer cài package toàn cục, thay runtime hoặc sửa file cấu hình local. Một lệnh `doctor` có thể so sánh phiên bản thực tế với profile và báo:

- Runtime đang dùng khác version yêu cầu.
- Package manager không đúng version.
- Lockfile thiếu hoặc không đồng bộ.
- Container image không khớp digest đã khai báo.
- Biến cấu hình bắt buộc chưa được thiết lập.
- Dịch vụ phụ thuộc chưa sẵn sàng.

Không nên tự động sửa mọi drift nếu hành động có thể phá môi trường hiện tại. Công cụ nên giải thích khác biệt và đề xuất lệnh sửa, đồng thời có chế độ an toàn để người dùng chủ động xác nhận.

## 12. Ví dụ profile môi trường cho API service

Một profile đơn giản có thể mô tả các công cụ và bước kiểm chứng như sau:

```yaml
profile:
  id: node-api
  version: 2.1.0
  owner: platform-engineering
  projectType: api-service
  supportedPlatforms:
    - linux-amd64
    - linux-arm64
    - macos-arm64
  toolchain:
    node: "22.x"
    packageManager: npm
    packageManagerVersion: "10.x"
  dependencies:
    manifest: package.json
    lockfile: package-lock.json
    installCommand: npm ci
  localServices:
    - id: postgres
      version: "16"
      startup: compose
    - id: redis
      version: "7"
      startup: compose
  commands:
    setup: idpctl dev setup --profile node-api
    verify: npm run verify
    run: npm run dev
    cleanup: idpctl dev services down
  security:
    secrets: secret-reference-only
    packageRegistry: approved-registry
```

Đây là mô hình minh họa. Phiên bản thực tế cần được chọn theo runtime được tổ chức hỗ trợ và ma trận tương thích. `22.x` hoặc `10.x` có thể là range được policy chấp nhận; nếu cần tái lập tuyệt đối, cần ghim patch version hoặc image digest theo cơ chế phù hợp.

## 13. Vai trò của IDP trong quản lý môi trường lập trình

IDP có thể biến profile thành sản phẩm self-service:

1. Catalog hiển thị loại dự án và profile được hỗ trợ.
2. Template tạo các file version, manifest, container config và script bootstrap.
3. Portal hoặc CLI kiểm tra prerequisite và cho người dùng xem những công cụ sẽ được cài.
4. Developer chạy setup hoặc tạo remote workspace theo quyền được cấp.
5. Lệnh verify kiểm tra runtime, dependency, dịch vụ local và test cơ bản.
6. CI sử dụng cùng profile hoặc cùng lệnh verify để giảm khác biệt.
7. Nền tảng đo thời gian onboarding, lỗi setup và nhu cầu hỗ trợ.

Nhóm Platform Engineering chịu trách nhiệm duy trì profile, base image, bootstrap tooling, registry integration và tài liệu chung. Team sở hữu dự án chịu trách nhiệm cập nhật dependency ứng dụng, test và yêu cầu đặc thù của codebase. Ranh giới này cần được công bố để lỗi môi trường không bị chuyển vòng giữa các nhóm.

## 14. Đo lường chất lượng môi trường lập trình

Một profile có thể được sử dụng rộng rãi nhưng vẫn khó cài đặt hoặc thường xuyên lỗi. Nên đo cả tốc độ, độ tái lập, độ an toàn và trải nghiệm:

| Chỉ số | Ý nghĩa |
|---|---|
| Time to first successful test | Thời gian từ lúc có repository đến khi test đầu tiên pass |
| Bootstrap success rate | Tỷ lệ setup hoàn tất không cần can thiệp thủ công |
| Environment drift rate | Tỷ lệ máy/workspace lệch profile đã công bố |
| Dependency resolution failure | Tỷ lệ lỗi cài hoặc resolve dependency |
| Setup duration | Thời gian cài toolchain và dịch vụ phụ thuộc |
| Onboarding support tickets | Số yêu cầu hỗ trợ liên quan đến setup và toolchain |
| Profile adoption | Tỷ lệ dự án dùng profile được hỗ trợ |
| Vulnerable dependency findings | Số lượng hoặc tỷ lệ dependency vi phạm policy |
| Reproducibility rate | Tỷ lệ môi trường tái tạo thành công từ khai báo và lockfile |

Metric cần được phân tích theo loại dự án, hệ điều hành và profile version. Nếu setup lỗi chủ yếu trên một nền tảng, nhóm có thể cải thiện container hoặc bootstrap script. Nếu dependency resolution chậm, cần xem registry, cache và lockfile thay vì chỉ tăng tài nguyên workspace.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Không ghim runtime/toolchain | Máy mỗi người dùng version khác nhau | Khai báo version trong file chuẩn và profile |
| Không commit lockfile cho ứng dụng | Dependency tree thay đổi giữa các lần cài | Dùng lockfile theo quy tắc của package manager |
| Local và CI dùng lệnh khác nhau | Test pass local nhưng fail trên CI | Chia sẻ task/script verify |
| Một profile áp dụng cho mọi dự án | Công cụ thừa hoặc thiếu và khó bảo trì | Tạo archetype theo loại workload |
| Cài dependency toàn cục tùy tiện | Xung đột version giữa các dự án | Dùng project-local dependency hoặc container |
| Dùng secret thật trong `.env.example` | Credential bị commit vào repository | Chỉ ghi tên biến và dùng secret reference |
| Dùng production endpoint để test local | Gây tác động thật hoặc rò dữ liệu | Sandbox, mock và dữ liệu tổng hợp |
| Container dev không được cập nhật | Toolchain và base image có lỗ hổng | Version hóa và có lịch cập nhật |
| Bootstrap không idempotent | Chạy lại làm hỏng hoặc nhân đôi cấu hình | Thiết kế setup có thể chạy lặp và verify |
| Không có cleanup cho dependency local | Container, volume và dữ liệu thử nghiệm tồn đọng | Cung cấp cleanup và hướng dẫn reset an toàn |

## Câu hỏi tự kiểm tra

1. Môi trường lập trình khác môi trường triển khai như thế nào?
2. Những thành phần nào cần được ghim phiên bản để tái tạo toolchain?
3. Manifest và lockfile có vai trò khác nhau ra sao?
4. Khi nào nên dùng native local, containerized local hoặc remote development?
5. Làm thế nào để chuẩn hóa runtime và lệnh verify giữa local và CI?
6. Những loại dependency nào cần được phân biệt trong một project profile?
7. Vì sao không nên lưu secret thật trong `.env`, dev container hoặc template?
8. Cần kiểm soát điều gì khi dùng Docker Compose cho database và cache local?
9. Một profile riêng cho frontend, API, data pipeline và IaC khác nhau ở những công cụ nào?
10. Làm thế nào để cập nhật dependency và runtime mà vẫn giữ khả năng tái lập?
11. Những metric nào cho biết môi trường lập trình đang giúp onboarding nhanh và giảm lỗi?

Chuẩn hóa công cụ và phụ thuộc theo loại dự án giúp lập trình viên có môi trường dễ tái tạo, an toàn và phù hợp với công việc. Khi IDP cung cấp profile có phiên bản, bootstrap có thể chạy lặp, dependency được khóa và lệnh verify nhất quán với CI, nhóm phát triển giảm thời gian xử lý vấn đề môi trường và tập trung hơn vào việc xây dựng sản phẩm.
