# Tái tạo môi trường lập trình từ cấu hình có phiên bản

Trong một nhóm phát triển, mỗi lập trình viên cần một môi trường làm việc có đủ runtime, compiler, package manager, công cụ dòng lệnh, IDE, extension, dịch vụ phụ trợ và cấu hình để chạy, kiểm thử ứng dụng. Nếu mỗi người tự cài đặt theo trí nhớ hoặc làm theo một tài liệu đã cũ, các máy có thể khác nhau về phiên bản công cụ, dependency và cách cấu hình. Một lỗi chỉ xuất hiện trên máy của một thành viên sẽ khó tái hiện; người mới có thể mất nhiều giờ để chuẩn bị; nhóm nền tảng phải lặp lại việc hỗ trợ cài đặt.

Internal Developer Platform (IDP) có thể giải quyết vấn đề này bằng cách cung cấp cấu hình môi trường lập trình được quản lý và có phiên bản. Lập trình viên chọn hoặc nhận cấu hình chuẩn, chạy một quy trình bootstrap, rồi có môi trường đủ điều kiện để bắt đầu làm việc. Cấu hình có thể mô tả dev container, toolchain, dependency, editor, dịch vụ local, biến cấu hình và bước kiểm tra. Mục tiêu là mọi người có thể tái tạo một môi trường tương đương từ cùng đầu vào, hiểu được những gì được cài đặt và cập nhật theo quy trình có kiểm soát.

## 1. Xác định phạm vi của môi trường lập trình

Môi trường lập trình (development environment) là tập hợp công cụ và dịch vụ mà lập trình viên dùng để phát triển, chạy và kiểm thử phần mềm. Phạm vi có thể bao gồm máy cá nhân, container phát triển, máy ảo hoặc workspace từ xa. Trước khi chuẩn hóa, cần xác định thành phần nào thuộc cấu hình được quản lý và thành phần nào do máy chủ hoặc tổ chức cung cấp.

Một môi trường thường có các lớp:

| Lớp | Thành phần | Ví dụ |
|---|---|---|
| Host | Hệ điều hành, kiến trúc CPU, runtime container, quyền hệ thống | Windows, macOS, Linux, x86_64, ARM64, Docker Engine |
| Development workspace | Container, VM hoặc workspace từ xa | Dev Container, Codespace tương đương, VM phát triển |
| Toolchain | Runtime, compiler, SDK, CLI, package manager | Node.js, JDK, Go, .NET SDK, Terraform CLI |
| Dependency | Thư viện trực tiếp và bắc cầu | npm packages, Maven artifacts, Go modules |
| Editor | IDE, extension, formatter, linter và debug adapter | VS Code, IntelliJ IDEA, language server |
| Local services | Database, queue, cache, mock API và dịch vụ giả lập | PostgreSQL, Redis, LocalStack hoặc mock server |
| Project configuration | Biến môi trường, feature flags, profile và script | `.env.example`, Compose profile, task scripts |
| Data và credentials | Seed data, fixture, secret reference, chứng thư thử nghiệm | Dataset giả lập, secret trong vault dành cho development |

Không phải mọi dự án đều cần container hoặc toàn bộ dịch vụ local. Một thư viện thuần có thể chỉ cần runtime, compiler và test tool. Một hệ thống phân tán có thể cần nhiều dịch vụ giả lập. Hãy chọn mức chuẩn hóa theo công việc thực tế, tránh biến cấu hình phát triển thành một bộ công cụ quá nặng mà người dùng không cần.

## 2. Đặt mục tiêu tái tạo và tiêu chí hoàn tất

“Cùng cấu hình” không nhất thiết có nghĩa hai máy phải giống hệt phần cứng hoặc hệ điều hành. Máy của lập trình viên có thể khác kiến trúc CPU hoặc host OS, trong khi workspace container vẫn cung cấp cùng runtime và dependency. Vì vậy, cần xác định mức tương đương mong muốn.

| Mức | Ý nghĩa | Tiêu chí kiểm chứng |
|---|---|---|
| Tái tạo toolchain | Công cụ và phiên bản chính giống nhau | Lệnh kiểm tra phiên bản trả về giá trị đã khai báo |
| Tái tạo workspace | Container hoặc VM được dựng từ cùng cấu hình | Cùng image, features, mount, user và lifecycle commands |
| Tái tạo chức năng | Ứng dụng có thể chạy và kiểm thử theo cùng hợp đồng | Smoke test và test suite đạt trên workspace mới |
| Tái tạo chính xác | Artifact hoặc đầu ra build giống nhau | Build có dependency và toolchain khóa, checksum được xác minh |

Với môi trường lập trình, tiêu chí thực tế thường là tái tạo toolchain, workspace và chức năng. Các thành phần phụ thuộc host như GPU, filesystem hoặc thiết bị phần cứng có thể cần hướng dẫn riêng. Hãy ghi rõ những khác biệt được chấp nhận và cách xác minh chúng.

Tiêu chí hoàn tất có thể gồm: workspace được tạo thành công, công cụ có đúng phiên bản, dependency được cài từ lock file, dịch vụ local sẵn sàng, lệnh kiểm tra dự án chạy được và lập trình viên có thể bắt đầu tác vụ mà không cần bước cài đặt bí mật hoặc thủ công chưa được ghi nhận.

## 3. Đưa cấu hình môi trường vào repository

Cấu hình môi trường nên được lưu gần mã nguồn để thay đổi được review cùng dự án và có lịch sử. Cấu trúc đơn giản có thể như sau:

```text
orders-api/
  .devcontainer/
    devcontainer.json
    Dockerfile
  .vscode/
    extensions.json
    settings.json
  compose.yaml
  .tool-versions
  package.json
  package-lock.json
  .env.example
  scripts/
    bootstrap.sh
    verify-dev-env.sh
  README.md
```

Không phải dự án nào cũng cần đủ các file này. Điểm quan trọng là những đầu vào ảnh hưởng đến môi trường phải có chủ sở hữu, được version control và có quy trình thay đổi. File cấu hình không nên chứa password, token, private key hoặc dữ liệu nhạy cảm. File ví dụ chỉ mô tả tên biến và giá trị giả an toàn.

Đặt cấu hình trong repository giúp một commit xác định được môi trường mà nhóm đã dùng. Khi người dùng checkout một nhánh khác, họ có thể biết cấu hình môi trường có thay đổi hay không và có cần rebuild workspace.

## 4. Dùng Dev Container để đóng gói workspace

Dev Container mô tả một môi trường phát triển chạy trong container, thường gồm image hoặc Dockerfile, tính năng bổ sung, thư mục workspace, user, port, mount và các bước khởi tạo. Công cụ hỗ trợ Dev Containers có thể dùng cấu hình này để tạo workspace trên nhiều host khác nhau.

Ví dụ `devcontainer.json` rút gọn:

```json
{
  "name": "orders-api-dev",
  "build": {
    "dockerfile": "Dockerfile",
    "context": ".."
  },
  "features": {
    "ghcr.io/devcontainers/features/node:1": {
      "version": "22.11.0"
    }
  },
  "customizations": {
    "vscode": {
      "extensions": [
        "dbaeumer.vscode-eslint",
        "esbenp.prettier-vscode"
      ],
      "settings": {
        "editor.formatOnSave": true
      }
    }
  },
  "forwardPorts": [3000, 5432],
  "postCreateCommand": "npm ci",
  "remoteUser": "vscode"
}
```

Đây là ví dụ minh họa; feature, image và extension cần được kiểm tra theo nguồn phát hành thực tế của tổ chức. Trong ví dụ, `:1` là major channel của feature, chưa phải một tham chiếu bất biến. Nếu yêu cầu tái tạo chặt chẽ, hãy thay bằng phiên bản feature cụ thể đã kiểm thử hoặc digest được registry hỗ trợ, pin image bằng digest và quản lý extension theo danh sách được hỗ trợ. Một tag image hoặc extension ID không phải lúc nào cũng bảo đảm nội dung bất biến.

Dev Container giúp giảm khác biệt về runtime và công cụ trong workspace, nhưng không loại bỏ mọi phụ thuộc host. Runtime container, quyền mount, line ending, filesystem và kiến trúc CPU vẫn có thể ảnh hưởng. Hãy kiểm thử trên các host được tổ chức hỗ trợ và công bố yêu cầu tối thiểu.

## 5. Khóa phiên bản toolchain và package manager

Toolchain nên được xác định bằng phiên bản cụ thể hoặc quy tắc tương thích rõ ràng. Không nên để bootstrap tự tải bản mới nhất mỗi lần chạy, vì kết quả sẽ thay đổi theo thời gian.

Một số cách quản lý:

- `.tool-versions` hoặc cấu hình tương đương cho runtime và CLI.
- `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `poetry.lock`, `uv.lock`, `Cargo.lock` hoặc lock file theo hệ sinh thái.
- Maven/Gradle wrapper và cấu hình plugin có phiên bản.
- `.terraform.lock.hcl` cho provider Terraform khi dự án có IaC.
- Pin compiler, SDK, formatter, linter và test runner.
- Lưu checksum hoặc xác minh chữ ký khi tải artifact từ registry.

Ví dụ `.tool-versions`:

```text
nodejs 22.11.0
pnpm 9.14.2
terraform 1.9.8
```

Ví dụ trên cần khớp với công cụ thực tế của dự án. Nếu package manager được cài qua Corepack hoặc công cụ quản lý runtime, cũng cần pin phiên bản package manager và cấu hình nguồn tải. Lock file phải được commit và cập nhật có chủ đích; không xóa lock file để giải quyết xung đột mà chưa hiểu ảnh hưởng đến dependency bắc cầu.

## 6. Chuẩn hóa dependency và quy trình cài đặt

Dependency của dự án gồm thư viện trực tiếp, thư viện bắc cầu, plugin build và công cụ phát triển. Một file khai báo dependency chỉ ghi phiên bản mong muốn chưa chắc khóa được toàn bộ đồ thị dependency. Lock file và checksum giúp package manager cài cùng các phiên bản đã được giải quyết.

Với Node.js, `npm ci` cài theo `package-lock.json` và phù hợp cho bootstrap có tính lặp lại. Với hệ sinh thái khác, chọn lệnh tương ứng có chế độ frozen hoặc locked. Tránh lệnh cài đặt tự cập nhật manifest hoặc lock file trong lúc khởi tạo môi trường.

Nếu tổ chức dùng private registry, cấu hình registry URL có thể được quản lý trong file không chứa credential. Token truy cập cần lấy từ credential helper hoặc secret manager; không commit vào `.npmrc`, `pip.conf` hay file cấu hình tương tự. Đối với dependency nội bộ, cần mô tả cách xác thực và quyền truy cập để người mới có thể hoàn thành bootstrap.

## 7. Đồng bộ IDE, extension và quy tắc định dạng

Môi trường lập trình không chỉ là container và compiler. IDE, extension, formatter, linter, language server và debugger ảnh hưởng trực tiếp đến cách mã được viết và kiểm tra.

Nhóm nên công bố:

- IDE hoặc editor được hỗ trợ và phiên bản tối thiểu.
- Danh sách extension khuyến nghị hoặc bắt buộc.
- Quy tắc format, lint và import order.
- Cấu hình debug và task thường dùng.
- Thiết lập encoding, line ending và file exclusion.
- Cách cập nhật extension hoặc xử lý xung đột giữa phiên bản.

Các file `.editorconfig`, cấu hình formatter và linter nên nằm trong repository để nhiều IDE có thể dùng chung. Danh sách extension trong `.vscode/extensions.json` có thể gợi ý extension, nhưng không phải cơ chế pin mọi binary extension. Nếu cần mức tái tạo cao, tổ chức có thể dùng registry nội bộ, allowlist và phiên bản extension đã kiểm thử.

Không nên buộc người dùng một IDE duy nhất nếu công việc có thể hoàn thành bằng công cụ khác. Hãy phân biệt yêu cầu kỹ thuật bắt buộc với cấu hình trải nghiệm được khuyến nghị.

## 8. Khởi chạy dịch vụ phụ trợ bằng cấu hình local

Nhiều dự án cần database, cache, message broker, object storage hoặc mock service để chạy và kiểm thử. Docker Compose có thể mô tả các dịch vụ này trong một file có phiên bản, giúp người dùng khởi chạy cùng cấu hình cơ bản.

Ví dụ `compose.yaml`:

```yaml
services:
  postgres:
    image: postgres:16.4
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_dev
      POSTGRES_PASSWORD: local_only_example
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_dev -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10
    volumes:
      - postgres-data:/var/lib/postgresql/data

  redis:
    image: redis:7.4.1
    ports:
      - "6379:6379"

volumes:
  postgres-data:
```

Mật khẩu trong ví dụ chỉ dành cho môi trường local cô lập, không dùng lại ở bất kỳ môi trường chia sẻ hoặc production nào. Trong thực tế, nên dùng giá trị giả dành riêng cho local hoặc secret được cấp qua cơ chế an toàn. Image tag cần được pin theo digest khi cần bảo đảm nội dung bất biến.

Compose profile có thể giúp người dùng chỉ khởi chạy thành phần cần thiết. Health check và readiness condition giúp ứng dụng chờ dịch vụ sẵn sàng thay vì chỉ chờ container được tạo. Cần cung cấp lệnh dừng, xóa volume và reset dữ liệu để tránh trạng thái cũ gây sai lệch giữa các lần kiểm thử.

## 9. Quản lý biến cấu hình và secret an toàn

Ứng dụng thường cần endpoint, port, feature flag và thông tin kết nối. Các giá trị không nhạy cảm có thể được mô tả trong `.env.example` hoặc cấu hình mẫu. Secret thực tế không được đưa vào Git hoặc manifest môi trường.

Ví dụ `.env.example`:

```dotenv
APP_ENV=development
HTTP_PORT=3000
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=orders
DATABASE_USER=orders_dev
DATABASE_PASSWORD=
```

File này chỉ mô tả tên biến và không chứa mật khẩu thật. Giá trị `DATABASE_HOST` phụ thuộc nơi ứng dụng chạy: nếu ứng dụng chạy trong cùng mạng Compose với database, thường dùng tên service như `postgres`; nếu ứng dụng chạy trực tiếp trên host và port được publish, có thể dùng `localhost`. Bootstrap có thể tạo file `.env` cục bộ từ mẫu nếu file chưa tồn tại, nhưng không ghi đè cấu hình cá nhân mà người dùng đã tạo. File `.env` cần nằm trong `.gitignore` và quyền truy cập filesystem phải phù hợp.

Với dịch vụ dùng chung, nên dùng secret manager và danh tính người dùng hoặc workspace để lấy credential có phạm vi giới hạn. Không nên đưa secret production vào máy lập trình viên hoặc container local. Nếu cần truy cập dữ liệu nhạy cảm để điều tra, dùng bản sao đã làm sạch và quy trình phê duyệt riêng.

## 10. Viết script bootstrap có thể chạy lặp lại

Script bootstrap chuẩn bị workspace sau khi clone repository hoặc tạo dev container. Script cần có thể chạy lại mà không làm hỏng môi trường hoặc lặp các thay đổi không mong muốn.

Nguyên tắc thiết kế:

- Kiểm tra hệ điều hành, kiến trúc và công cụ nền trước khi thực hiện.
- Dùng phiên bản được khai báo, không tự chọn bản mới nhất.
- Cài dependency bằng chế độ lock hoặc frozen.
- Không ghi đè file cấu hình cá nhân.
- Không yêu cầu secret qua tham số lệnh hoặc in secret ra output.
- Thực hiện thao tác an toàn khi chạy lại (idempotent) hoặc phát hiện rõ trạng thái đã hoàn tất.
- Dừng với thông báo cụ thể khi thiếu quyền, registry hoặc dependency.
- Có bước verify sau cài đặt và trả mã thoát khác 0 khi thất bại.

Ví dụ script đơn giản:

```bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js chưa được cài theo cấu hình dự án." >&2
  exit 1
fi

expected_node="22.11.0"
actual_node="$(node --version | sed 's/^v//')"
if [[ "$actual_node" != "$expected_node" ]]; then
  echo "Cần Node.js ${expected_node}; hiện tại là ${actual_node}." >&2
  exit 1
fi

npm ci
```

Đây là ví dụ kiểm tra phiên bản và cài dependency. Trong dự án thực tế, phiên bản mong đợi nên được đọc từ một nguồn cấu hình duy nhất hoặc được sinh ra từ manifest để tránh khai báo lặp. Script không nên âm thầm cài một runtime khác với phiên bản đã khóa.

## 11. Phân biệt bước tạo workspace và bước cập nhật mã nguồn

Một số công cụ dev container có các lifecycle command như `initializeCommand`, `onCreateCommand`, `updateContentCommand`, `postCreateCommand` hoặc `postStartCommand`. Mỗi bước có thời điểm và tần suất chạy khác nhau. Cần đặt công việc đúng nơi để tránh cài lại dependency không cần thiết hoặc thực thi thao tác có tác động mỗi lần mở workspace.

| Loại công việc | Thời điểm phù hợp |
|---|---|
| Kiểm tra host hoặc chuẩn bị thư mục mount | Trước khi container được tạo, nếu công cụ yêu cầu |
| Cài toolchain và hệ thống package | Khi build image hoặc tạo workspace mới |
| Cài dependency theo lock file | Khi nội dung source/dependency thay đổi hoặc khi tạo workspace |
| Khởi động dịch vụ local | Khi workspace bắt đầu hoặc theo lệnh người dùng |
| Kiểm tra môi trường | Sau bootstrap hoặc theo lệnh verify |
| Migration dữ liệu local | Theo lệnh riêng, có kiểm soát và có thể reset |

Không nên đặt lệnh xóa dữ liệu, migration phá hủy hoặc tạo credential mới trong hook chạy tự động mỗi lần container khởi động. Các thao tác có tác động cần được tách thành lệnh rõ ràng, có xác nhận và hướng dẫn khôi phục.

## 12. Hỗ trợ khác biệt giữa hệ điều hành và kiến trúc máy

Một cấu hình phát triển có thể chạy trên Windows, macOS và Linux nhưng cần xử lý các khác biệt về filesystem, quyền thực thi, line ending, path separator, shell và kiến trúc CPU. Container giảm một phần khác biệt, nhưng bind mount và công cụ host vẫn có thể ảnh hưởng.

Nên ưu tiên:

- Dùng script đa nền tảng hoặc cung cấp wrapper tương ứng cho PowerShell và shell POSIX.
- Chuẩn hóa line ending bằng `.gitattributes` và `.editorconfig`.
- Tránh hardcode đường dẫn tuyệt đối và giả định thư mục home cụ thể.
- Kiểm tra quyền file executable và hành vi symlink trên host được hỗ trợ.
- Xác định image hỗ trợ `amd64` và `arm64` hay cần image riêng.
- Kiểm tra các dependency cần native module hoặc binary theo kiến trúc.
- Công bố phiên bản runtime container và tài nguyên tối thiểu.

Nếu một công cụ chỉ hỗ trợ một số host, hãy nêu rõ phạm vi hỗ trợ và cách thay thế. Không nên tuyên bố cấu hình đa nền tảng khi chưa chạy thử trên các nền tảng đó.

## 13. Cung cấp dữ liệu thử nghiệm và dịch vụ giả lập

Một môi trường lập trình có thể khởi động được nhưng vẫn chưa hữu ích nếu thiếu dữ liệu và dịch vụ mà ứng dụng phụ thuộc. Nhóm nên cung cấp migration, seed data, fixture và mock service có phiên bản.

Các nguyên tắc:

- Dùng dữ liệu tổng hợp hoặc dữ liệu đã được làm sạch; tránh sao chép dữ liệu production nguyên trạng.
- Gắn phiên bản cho schema migration và seed dataset.
- Cung cấp lệnh reset hoặc khởi tạo lại dữ liệu local.
- Dùng mock server hoặc sandbox cho dịch vụ bên ngoài khi phù hợp.
- Mô tả những khác biệt giữa mock và dịch vụ thật để tránh kết luận sai từ kiểm thử local.
- Không để test phụ thuộc vào endpoint production hoặc tài khoản dùng chung không được kiểm soát.

Với hệ thống phân tán, có thể cung cấp một Compose profile để khởi chạy các dịch vụ phụ trợ phổ biến và một profile tối thiểu để chỉ chạy những thành phần cần cho tác vụ hiện tại. Cấu hình cần cân bằng giữa tính đầy đủ và thời gian khởi động.

## 14. Tích hợp cấu hình môi trường vào IDP

IDP có thể công bố môi trường lập trình như một khả năng self-service trong service catalog hoặc template catalog. Lập trình viên chọn loại workspace phù hợp, nền tảng tạo cấu hình hoặc workspace từ xa và hiển thị trạng thái sẵn sàng.

Một luồng tham khảo:

```mermaid
flowchart TD
    A[Developer chọn template hoặc workspace profile] --> B[IDP lấy manifest có phiên bản]
    B --> C[Kiểm tra quyền và host requirements]
    C --> D[Resolve image, toolchain và dependency đã pin]
    D --> E[Tạo dev container hoặc workspace]
    E --> F[Bootstrap dependency và local services]
    F --> G[Chạy verify script và smoke test]
    G --> H[Hiển thị workspace sẵn sàng cùng hướng dẫn]
```

Nền tảng có thể cung cấp profile theo ngôn ngữ hoặc loại dịch vụ, ví dụ `node-web`, `java-service` hoặc `go-api`. Profile cần có owner, version, tài nguyên tối thiểu, trạng thái hỗ trợ và hướng dẫn cập nhật. Với workspace từ xa, cần thêm quy tắc thời hạn, lưu trữ dữ liệu, quyền truy cập và dọn dẹp tài nguyên không còn sử dụng.

## 15. Quản lý thay đổi và cập nhật cấu hình

Cấu hình môi trường có vòng đời giống mã nguồn. Khi runtime có lỗ hổng hoặc extension không còn được hỗ trợ, nhóm cần cập nhật phiên bản, kiểm thử và thông báo cho người dùng. Không nên tự động thay đổi môi trường của mọi lập trình viên mà không có lịch sử và khả năng quay lại.

Một quy trình cập nhật phù hợp gồm:

1. Đề xuất thay đổi phiên bản hoặc cấu hình trong pull request.
2. Chạy kiểm tra schema, build image và bootstrap trên môi trường thử nghiệm.
3. Chạy test dự án và kiểm tra tương thích trên các host được hỗ trợ.
4. Công bố phiên bản mới cùng thay đổi, tác động và hướng dẫn nâng cấp.
5. Cho phép nhóm dự án nâng cấp theo lịch hoặc theo chính sách bắt buộc.
6. Ngừng hỗ trợ phiên bản cũ theo thời hạn đã công bố.

Nếu cần cập nhật khẩn cấp vì lỗ hổng bảo mật, có thể rút ngắn thời gian chuyển đổi nhưng vẫn cần ghi lại phiên bản, lý do và kết quả kiểm tra. Cấu hình cũ nên được đánh dấu không còn được hỗ trợ để người dùng không vô tình tạo workspace mới từ đầu vào lỗi thời.

## 16. Phát hiện drift và kiểm tra môi trường đang chạy

Môi trường sau khi tạo có thể lệch khỏi cấu hình đã khai báo do người dùng cài thêm công cụ, thay đổi extension, sửa file cấu hình hoặc cập nhật dependency ngoài quy trình. Đây là drift ở môi trường lập trình.

Một lệnh verify có thể kiểm tra:

- Phiên bản runtime và package manager.
- Phiên bản compiler, SDK và CLI quan trọng.
- Lock file có còn khớp manifest hay không.
- Image hoặc dev container version đang sử dụng.
- Dịch vụ local có sẵn sàng và đúng cấu hình không.
- Các file cấu hình bắt buộc có tồn tại và không chứa secret bị commit.
- Lệnh lint, test hoặc smoke test tối thiểu có chạy thành công không.

Không phải mọi thay đổi cục bộ đều cần bị tự động hoàn tác. Một extension cá nhân hoặc alias shell có thể không ảnh hưởng dự án. Cần phân biệt cấu hình bắt buộc của dự án với tùy chỉnh cá nhân, phát hiện sai lệch có ảnh hưởng đến kết quả và cung cấp cách khôi phục workspace chuẩn.

## 17. Ví dụ: onboarding một lập trình viên mới vào dự án

Một thành viên mới tham gia `orders-api`. Trước đây, họ phải tự cài Node.js, package manager, PostgreSQL, Redis, extension và cấu hình biến môi trường theo tài liệu. Phiên bản công cụ thường khác với máy của nhóm, dẫn đến lỗi khi chạy test.

Với cấu hình có phiên bản, thành viên thực hiện:

1. Clone repository và mở dự án bằng công cụ hỗ trợ Dev Containers.
2. Công cụ đọc `.devcontainer/devcontainer.json`, build image theo Dockerfile và cài toolchain đã pin.
3. Workspace chạy `npm ci` theo lock file và cài extension được khuyến nghị.
4. Thành viên chạy cấu hình Docker Compose để khởi động PostgreSQL và Redis.
5. Script verify kiểm tra phiên bản Node.js, trạng thái dịch vụ, biến cấu hình và lệnh test.
6. Nếu mọi kiểm tra đạt, portal hoặc README hiển thị trạng thái sẵn sàng và các lệnh phát triển thường dùng.

Nếu bootstrap thất bại vì registry không truy cập được, thông báo cần chỉ ra dependency và nguồn bị lỗi. Nếu runtime sai phiên bản, script báo phiên bản mong đợi và hướng dẫn rebuild workspace. Thành viên mới có thể gửi request ID hoặc log đã được lọc secret để nhóm nền tảng hỗ trợ.

## 18. Đo chất lượng của môi trường lập trình

Một môi trường chuẩn chỉ có giá trị nếu lập trình viên tạo và sử dụng được. Có thể theo dõi các chỉ số sau:

- Thời gian từ lúc clone hoặc yêu cầu workspace đến lúc đạt trạng thái sẵn sàng.
- Tỷ lệ bootstrap và verify thành công ở lần đầu.
- Tỷ lệ lỗi theo host OS, kiến trúc, runtime hoặc profile.
- Số lần cần can thiệp thủ công để hoàn tất onboarding.
- Thời gian trung bình để cập nhật từ cấu hình cũ sang phiên bản được hỗ trợ.
- Tỷ lệ môi trường dùng đúng toolchain và lock file đã công bố.
- Số lỗi do drift hoặc dependency không còn truy cập được.
- Mức hài lòng của lập trình viên về khả năng bắt đầu và duy trì công việc.

Không nên chỉ tối ưu thời gian build image. Một image khởi động nhanh nhưng thiếu dependency hoặc cần nhiều bước sửa thủ công không tạo trải nghiệm tốt. Nên kết hợp telemetry của bootstrap với phản hồi của người dùng và phân tích lỗi theo từng dự án.

## 19. Mẫu rà soát cấu hình môi trường có phiên bản

Trước khi công bố một cấu hình phát triển chuẩn, nhóm dự án và nhóm nền tảng có thể rà soát:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Phạm vi | Cấu hình áp dụng cho host, dev container hay workspace từ xa? |
| Host requirements | Hệ điều hành, kiến trúc và runtime container được hỗ trợ là gì? |
| Toolchain | Runtime, compiler, SDK và CLI đã pin phiên bản chưa? |
| Dependency | Có lock file, checksum và registry rõ ràng không? |
| Workspace | Image, Dockerfile, features, user và mount được quản lý ở đâu? |
| IDE | Extension, formatter, linter và debug settings được công bố thế nào? |
| Local services | Database, cache, mock và profile khởi chạy có phiên bản không? |
| Configuration | Có `.env.example` và nguồn cấu hình rõ ràng không? |
| Secret | Secret có được lấy qua reference hoặc credential helper an toàn không? |
| Bootstrap | Script có thể chạy lại, có kiểm tra lỗi và không ghi đè dữ liệu cá nhân không? |
| Verify | Có lệnh xác minh phiên bản, dịch vụ và test tối thiểu không? |
| Update | Ai sở hữu cấu hình, quy trình phát hành và thời hạn hỗ trợ là gì? |
| Drift | Sai lệch nào cần cảnh báo hoặc khôi phục? |

Quản lý môi trường lập trình bằng cấu hình có phiên bản giúp giảm khác biệt giữa các máy, rút ngắn onboarding và làm lỗi dễ tái hiện hơn. Khi toolchain, dependency, workspace, editor và dịch vụ local được mô tả rõ, kiểm tra tự động và cập nhật theo quy trình, IDP có thể cung cấp một điểm bắt đầu đáng tin cậy cho nhiều nhóm phát triển mà vẫn cho phép tùy chỉnh cá nhân trong phạm vi an toàn.
