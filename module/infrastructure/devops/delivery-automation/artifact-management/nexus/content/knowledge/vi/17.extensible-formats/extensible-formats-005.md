# Thiết lập Rust Cargo và nguồn crate nội bộ

## Mục tiêu bài học

Rust dùng **Cargo** làm công cụ quản lý package, build và kiểm thử. Khi dự án khai báo dependency trong `Cargo.toml`, Cargo phải tìm metadata của crate, tải archive, xác minh checksum và giải quyết dependency graph. Trong doanh nghiệp, cho phép mọi máy developer và CI kết nối trực tiếp crates.io khiến nguồn package khó kiểm soát, cache phân tán và khó tái lập khi upstream gặp sự cố.

Sonatype Nexus Repository hỗ trợ định dạng **Rust / Cargo** với repository hosted, proxy và group. Bài học hướng dẫn thiết lập nguồn crate nội bộ qua Nexus: proxy crates.io, hosted cho crate do tổ chức publish, group làm endpoint đọc, cấu hình sparse registry, xác thực Cargo, publish và xác minh từ consumer.

Sau bài học, bạn có thể:

- Hiểu cách Cargo dùng registry index, `config.json` và crate archive.
- Phân biệt Cargo hosted, proxy và group trong Nexus.
- Cấu hình Cargo dùng **sparse protocol** với URL `sparse+https://.../`.
- Thay thế nguồn crates.io bằng Nexus trong build, hoặc khai báo alternate registry cho crate nội bộ.
- Cấu hình token qua credential provider/`credentials.toml` hoặc CI environment.
- Publish crate vào hosted bằng `cargo publish --registry`.
- Xác minh crate đã xuất hiện qua group và cài được từ consumer độc lập.
- Chẩn đoán lỗi 401/403/404, `auth-required`, TLS, source replacement, lockfile và cache.
- Thiết kế CI có read-only/publish identity riêng, pin toolchain và lưu release evidence.

> **Phiên bản và giới hạn:** Hỗ trợ Cargo tích hợp của Nexus Repository bắt đầu từ **3.73.0**; Cargo client được Sonatype nêu là **1.68+**. Nexus chỉ hỗ trợ **sparse protocol**, không hỗ trợ Git index protocol. Native Cargo search chưa được hỗ trợ. Upload component được thực hiện bằng `cargo publish`, không phải Browse UI hay REST upload. Tùy chọn `Restrict repository content to authenticated users` cho Cargo proxy/group có từ Nexus **3.75.0**. Hãy kiểm tra version/edition trước khi áp dụng. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

## 1. Cargo lấy crate từ registry như thế nào?

### 1.1. Thành phần trong luồng dependency

Một Cargo registry không chỉ là thư mục chứa file `.crate`. Cargo cần:

1. **Index**: version, checksum, dependency, feature và trạng thái yank của crate.
2. **`config.json`**: endpoint download archive (`dl`), API và tín hiệu xác thực khi có.
3. **Crate archive**: file `.crate` được tải về, kiểm tra checksum rồi giải nén.
4. **Credentials**: token/Authorization header nếu registry yêu cầu đăng nhập.

Với sparse registry, Cargo lấy `config.json` và từng entry index qua HTTP(S), thay vì clone toàn bộ Git index. Nexus hỗ trợ sparse; URL registry phải có prefix `sparse+` và dấu slash cuối. (Sonatype: https://help.sonatype.com/en/rust-cargo.html; Cargo Book: https://doc.rust-lang.org/cargo/reference/registry-index.html)

~~~mermaid
sequenceDiagram
    participant App as Cargo project
    participant Nexus as Nexus Cargo group
    participant Proxy as Cargo proxy
    participant Upstream as crates.io
    App->>Nexus: GET sparse index /config.json
    Nexus-->>App: config.json (dl/api/auth signal)
    App->>Nexus: GET index entry
    Nexus->>Proxy: Resolve metadata
    Proxy->>Upstream: Fetch nếu cache miss/stale
    Upstream-->>Proxy: Index metadata
    Proxy-->>Nexus: Metadata
    Nexus-->>App: Crate metadata + checksum
    App->>Nexus: GET crate archive
    Nexus-->>App: .crate archive
    App->>App: Verify checksum, resolve và build
~~~

Sơ đồ mô tả luồng logic; request thực tế có thể được phục vụ từ Nexus hosted/proxy cache và số request thay đổi theo Cargo cache.

### 1.2. Index, config và archive khác nhau

| Thành phần | Nội dung | Khi lỗi thường thấy |
|---|---|---|
| Sparse index | Version, dependency, checksum, yanked status | Không tìm version hoặc metadata stale |
| `config.json` | Download endpoint, API và auth signal | Credential provider hoặc URL download sai |
| `.crate` archive | Source package đã đóng gói | HTTP 404/403, checksum mismatch |
| `Cargo.lock` | Version, source registry, checksum | Build không tái lập |
| Cargo cache | Index entries và crate archive ở máy client | Máy cũ chạy, runner mới fail |

Không kết luận “Nexus không có crate” chỉ từ một lỗi resolve. Hãy xác định request lấy index, config hay archive bị thất bại.

## 2. Mô hình repository Cargo trong Nexus

Nexus hỗ trợ ba loại Cargo repository:

| Loại | Mục đích | Hành vi |
|---|---|---|
| **Cargo hosted** | Lưu crate do tổ chức publish | Nhận upload; là đích release |
| **Cargo proxy** | Cache crate từ upstream crates.io | Phục vụ nội dung cache hoặc lấy từ upstream |
| **Cargo group** | Tổng hợp hosted/proxy thành endpoint đọc | Cung cấp URL chung cho consumer |

~~~mermaid
flowchart LR
    Publisher["Protected CI: cargo publish"] -->|"Publish URL/API"| Hosted["cargo-internal (hosted)"]
    Hosted --> Group["cargo-public (group)"]
    Proxy["cargo-crates-io-proxy (proxy)"] -->|"Remote: sparse index"| Crates["index.crates.io"]
    Proxy --> Group
    Dev["Developer / CI consumer"] -->|"Sparse index + archive"| Group
~~~

### 2.1. Tạo Cargo hosted

Trên Nexus UI:

1. Mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Chọn format **Cargo**, type **Hosted**.
4. Đặt tên, ví dụ `cargo-internal`.
5. Chọn Blob Store và policy repository.
6. Lưu repository, sau đó cấu hình role/privilege publisher và consumer.

Nexus không hỗ trợ upload Cargo component qua Browse UI hoặc REST API theo tài liệu format. **Dùng `cargo publish`** để publish crate. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

### 2.2. Tạo Cargo proxy

Tạo format Cargo, type Proxy. Remote URL của crates.io sparse index:

~~~text
https://index.crates.io/
~~~

**Giữ dấu slash cuối** trong Remote URL theo hướng dẫn Sonatype. Proxy URL nội bộ có thể là:

~~~text
https://nexus.example.org/repository/cargo-crates-io-proxy/
~~~

Không đặt remote URL thành Git index `https://github.com/rust-lang/crates.io-index`; Nexus Cargo chỉ hỗ trợ sparse. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

### 2.3. Tạo Cargo group

Tạo repository format Cargo, type Group, ví dụ `cargo-public`. Thêm member theo phạm vi đã duyệt:

- `cargo-internal` nếu consumer của group được phép đọc crate nội bộ.
- `cargo-crates-io-proxy` để đọc crate public qua crates.io.

Thứ tự member ảnh hưởng cách group tìm nội dung trùng tên. Thiết kế namespace crate nội bộ rõ ràng và chỉ đưa hosted riêng tư vào group của consumer được phép. Không dùng group public chứa private crate rồi cấp read rộng.

### 2.4. Endpoint đọc và publish

Giả sử hostname `nexus.example.org`:

| Công việc | URL registry minh họa | Dùng bởi |
|---|---|---|
| Đọc từ group | `sparse+https://nexus.example.org/repository/cargo-public/` | Cargo dependency resolution |
| Đọc proxy trực tiếp | `sparse+https://nexus.example.org/repository/cargo-crates-io-proxy/` | Kiểm thử proxy |
| Publish hosted | `sparse+https://nexus.example.org/repository/cargo-internal/` | `cargo publish --registry` |
| Upstream proxy remote | `https://index.crates.io/` | Nexus proxy |

URL đọc là sparse index endpoint, có slash cuối. Không tự thêm `/index` hoặc `.git`. Cargo lấy API endpoint từ `config.json` mà registry trả về.

## 3. Điều kiện phiên bản và giới hạn

| Tính năng | Sonatype công bố | Hệ quả |
|---|---|---|
| Cargo format tích hợp | Có từ Nexus 3.73.0 | Nexus cũ hơn cần phương án khác; không giả định community plugin tương thích |
| Cargo client | 1.68+ | Pin và kiểm thử toolchain |
| Sparse protocol | Hỗ trợ | Dùng `sparse+https://` |
| Git index protocol | Không hỗ trợ | Không cấu hình Git registry |
| Hosted/proxy/group | Hỗ trợ | Tách upload và đọc tổng hợp |
| Upload component | `cargo publish` | Không upload .crate bằng UI/REST |
| Native Cargo search | Không hỗ trợ | Không dùng `cargo search` làm smoke test |
| Yank/unyank | Endpoint được hỗ trợ | Thận trọng vì có thể phá build consumer chưa lock |

Nexus Cargo tích hợp **không tương thích và không thể migrate data trực tiếp** từ community Cargo plugin theo tài liệu Sonatype. Nếu đang dùng plugin community, đánh giá kế hoạch chuyển đổi độc lập; không giả định chỉ đổi URL là xong.

Nguồn: [Sonatype — Rust / Cargo Repositories](https://help.sonatype.com/en/rust-cargo.html).

## 4. Cấu hình Cargo dùng Nexus group

Cargo đọc `config.toml` trong workspace, thư mục cha hoặc Cargo home. Cấu hình máy người dùng thường ở:

- Linux/macOS: `~/.cargo/config.toml`
- Windows: `%USERPROFILE%\\.cargo\\config.toml`

Không commit token vào project config. Có thể commit URL registry nội bộ không nhạy cảm nếu đó là policy của dự án; credentials phải được cấp riêng.

### 4.1. Khai báo alternate registry và thay crates.io

~~~toml
[registries]
nexus = { index = "sparse+https://nexus.example.org/repository/cargo-public/" }

[source.crates-io]
replace-with = "nexus"
~~~

`[registries.nexus]` đặt tên registry và sparse index URL. `[source.crates-io]` thay nguồn mặc định crates.io bằng registry được quản lý để dependency vốn khai báo từ crates.io đi qua Nexus.

Cách này phù hợp khi tổ chức muốn **mirror crates.io** qua Nexus. Git dependencies, path dependencies hoặc registry khác không tự động đi qua Nexus; cần kiểm kê riêng.

### 4.2. Chỉ một số crate dùng registry nội bộ

Nếu chỉ crate nội bộ thuộc registry riêng:

~~~toml
[registries]
nexus-internal = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }
~~~

Trong `Cargo.toml`:

~~~toml
[dependencies]
serde = "1"
acme-telemetry = { version = "0.8", registry = "nexus-internal" }
~~~

`serde` vẫn dùng nguồn crates.io (hoặc nguồn được thay thế), còn `acme-telemetry` dùng alternate registry Nexus.

### 4.3. Hai mô hình không nên trộn lẫn

| Mục tiêu | Cấu hình |
|---|---|
| Tất cả crate crates.io qua Nexus proxy/group | `[source.crates-io] replace-with = "nexus"` |
| Chỉ crate nội bộ dùng registry riêng | `registry = "nexus-internal"` trong dependency |
| Publish crate nội bộ vào hosted | `cargo publish --registry nexus-internal` |
| Đọc group, publish hosted riêng | Hai registry name: nexus-read và nexus-publish |

Source replacement Cargo được thiết kế cho mirror có nội dung tương ứng với source gốc. Nó không phải cơ chế thay đổi nội dung hoặc chọn version khác.

### 4.4. Tách registry đọc và ghi

~~~toml
[registries]
nexus-read = { index = "sparse+https://nexus.example.org/repository/cargo-public/" }
nexus-publish = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }

[source.crates-io]
replace-with = "nexus-read"

[registry]
global-credential-providers = ["cargo:token"]
~~~

- Dependency từ crates.io được đọc qua `nexus-read` (group).
- Publish crate nội bộ bằng `--registry nexus-publish`.
- Hai alias có thể dùng credential/role khác nhau.
- Nếu group cho anonymous read, không cần token đọc; nếu yêu cầu auth thì cấp token read-only.

## 5. Xác thực Cargo và Nexus

### 5.1. Cargo credential provider

Cargo hiện đại dùng **credential provider** để lấy token khi registry yêu cầu auth. Cargo Book khuyến nghị cấu hình provider trong `$CARGO_HOME/config.toml`. Provider `cargo:token` đọc token từ credentials file hoặc environment variable, nhưng file credentials lưu token dạng plain text. Các provider hệ điều hành gồm `cargo:wincred`, `cargo:macos-keychain` hoặc `cargo:libsecret`. (Cargo Book: https://doc.rust-lang.org/cargo/reference/registry-authentication.html)

~~~toml
[registry]
global-credential-providers = ["cargo:token"]
~~~

Trên developer workstation, cân nhắc provider của hệ điều hành và `cargo:token` làm fallback. Trên CI ephemeral, dùng secret store và inject token chỉ trong job cần thiết.

### 5.2. Nexus service account token: Basic hoặc Bearer

Sonatype mô tả Cargo hỗ trợ **Basic** hoặc **Bearer** với service account token. Cargo gửi nguyên giá trị token đã lưu trong header `Authorization`, vì vậy token cần chứa scheme.

Ví dụ Bearer:

~~~toml
[registries.nexus-publish]
token = "Bearer sat.<SERVICE_ACCOUNT_TOKEN>"
~~~

Ví dụ Basic, phần sau Basic là Base64 của chuỗi `account:sat.<value>`:

~~~toml
[registries.nexus-publish]
token = "Basic <BASE64_OF_ACCOUNT_COLON_SERVICE_TOKEN>"
~~~

Đây là placeholder. Chọn scheme mà Nexus instance hỗ trợ; không gửi token trần nếu server yêu cầu scheme. (Sonatype: https://help.sonatype.com/en/service-account-tokens.html)

### 5.3. credentials.toml

Cargo có thể đọc token từ file credentials theo tên registry:

~~~toml
[registries.nexus-publish]
token = "Bearer sat.<SERVICE_ACCOUNT_TOKEN>"
~~~

File thường ở `$CARGO_HOME/credentials.toml`, ví dụ `~/.cargo/credentials.toml` hoặc `%USERPROFILE%\\.cargo\\credentials.toml`. Bảo vệ quyền file và không commit vào repository.

Có thể dùng lệnh tương tác:

~~~bash
cargo login --registry nexus-publish
~~~

Khi được hỏi, nhập giá trị đúng định dạng mà Nexus yêu cầu, ví dụ `Bearer sat.<value>` hoặc `Basic <base64>`. Không đưa token vào đối số dòng lệnh vì shell history/process list có thể lưu.

### 5.4. Environment variable cho CI

Với registry alias `nexus-publish`, Cargo hỗ trợ biến:

~~~text
CARGO_REGISTRIES_NEXUS_PUBLISH_TOKEN
~~~

Ví dụ shell, giá trị lấy từ secret store:

~~~bash
export CARGO_REGISTRIES_NEXUS_PUBLISH_TOKEN="$NEXUS_CARGO_PUBLISH_TOKEN"
cargo publish --registry nexus-publish
~~~

Cargo phải có credential provider như `cargo:token`; nếu không, biến `*_TOKEN` có thể không được sử dụng. Không echo biến và không bật shell tracing sau khi inject secret.

### 5.5. Phân quyền tối thiểu

| Identity | Quyền Nexus | Dùng ở bước |
|---|---|---|
| Developer read | Read group/proxy cần thiết | Build/test |
| PR CI read | Read dependency | CI branch/PR |
| Release publisher | Add/publish vào hosted cụ thể | Protected release job |
| Consumer smoke | Read group/hosted | Xác minh crate sau publish |
| Nexus admin | Quản trị repository/security | Tạo repo, role, auth policy |

Không cấp quyền publish cho PR từ fork hoặc code chưa tin cậy. Không dùng admin token làm token Cargo mặc định.

## 6. Lưu ý auth-required và anonymous access

Cargo đọc trường `auth-required` trong `config.json` để quyết định registry có yêu cầu credential provider hay không. Registry có anonymous access ở Nexus nhưng Cargo repository riêng bị giới hạn auth có thể khiến Cargo xử lý khác với kỳ vọng.

Nexus có tùy chọn **Restrict repository content to authenticated users** cho Cargo proxy/group. Tính năng được Sonatype nêu là mới từ **3.75.0**; khi bật, Nexus đặt `auth-required` trong response `/config.json` và bỏ qua anonymous access configuration cho tín hiệu này. (Sonatype: https://help.sonatype.com/en/configurable-repository-fields.html)

Trước khi đổi anonymous/auth policy:

1. Xác định endpoint Cargo thực dùng: hosted, proxy hay group.
2. Kiểm tra `config.json` trả về cho endpoint.
3. Xác nhận client có/không có credential theo thiết kế.
4. Nếu bật/tắt option, thử bằng `CARGO_HOME` mới để tránh cache config cũ.
5. Không mở anonymous read trên group có private hosted chỉ để sửa lỗi credential provider.

### 6.1. Cargo cache config.json

Cargo cache registry index trong `$CARGO_HOME/registry/index/`. Sonatype ghi nhận trường hợp `config.json` cũ còn `auth-required: true` sau khi quản trị bỏ hạn chế authenticated. Cargo có thể tiếp tục đòi credential provider dù Nexus đã đổi.

Nếu xác minh đúng tình huống, dùng Cargo home mới để thử. Trong môi trường kiểm soát, có thể xóa/chỉnh đúng cache `config.json` của registry hoặc dùng `CARGO_HOME` mới cho runner test. Không xóa toàn bộ Cargo home của developer/runner dùng chung khi chưa đánh giá tác động. (Sonatype Support: https://support.sonatype.com/hc/en-us/articles/40361731066387-Troubleshooting-authenticated-registries-require-a-credential-provider-error-for-Cargo-Repositories)

## 7. Tạo crate nội bộ và khai báo metadata

Giả sử team Platform tạo crate `acme-telemetry` version `0.8.0`:

~~~text
acme-telemetry/
├── Cargo.toml
├── README.md
├── LICENSE
└── src/
    └── lib.rs
~~~

`Cargo.toml`:

~~~toml
[package]
name = "acme-telemetry"
version = "0.8.0"
edition = "2021"
description = "Internal telemetry helpers for Acme services"
license = "MIT"
readme = "README.md"
repository = "https://git.example.org/platform/acme-telemetry"

[dependencies]
serde = { version = "1", features = ["derive"] }
~~~

`src/lib.rs`:

~~~rust
use serde::Serialize;

#[derive(Debug, Serialize)]
pub struct Metric {
    pub name: String,
    pub value: u64,
}

pub fn metric(name: impl Into<String>, value: u64) -> Metric {
    Metric {
        name: name.into(),
        value,
    }
}
~~~

Các trường cần review:

- `name`: định danh crate; tên package registry không nhất thiết bằng tên module import.
- `version`: theo semantic versioning; không tái sử dụng version với nội dung khác.
- `edition`: edition Rust; cần xác định MSRV và kiểm tra toolchain tương ứng.
- `description`, `license`, `readme`, `repository`: metadata cho consumer và governance.
- `dependencies`: dependency runtime/build cần thiết.

Tên crate trên registry là tên phẳng. Prefix tổ chức như `acme-` giúp giảm xung đột với package public. Kiểm tra owner, license và tên trước release.

## 8. Publish crate vào Nexus hosted

### 8.1. Chọn registry name

~~~toml
[registries]
nexus-publish = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }

[registry]
global-credential-providers = ["cargo:token"]
~~~

Cargo credentials cần entry `[registries.nexus-publish]` tương ứng. `cargo publish` lấy API endpoint từ `config.json` và cần credential có quyền publish hosted.

### 8.2. Kiểm tra trước publish

~~~bash
cargo fmt --check
cargo test --all-targets
cargo package --list
cargo package
~~~

- `cargo fmt --check`: kiểm tra formatting.
- `cargo test --all-targets`: chạy test cho target đã cấu hình.
- `cargo package --list`: liệt kê file đóng gói.
- `cargo package`: tạo và xác minh package archive cục bộ.

Kiểm tra file list để không đưa secret, file local, build output hoặc dữ liệu không mong muốn vào crate. Với workspace/path dependencies, xem warning và bảo đảm crate có thể tiêu thụ độc lập.

### 8.3. Publish với registry cụ thể

Trong protected release job:

~~~bash
cargo publish --registry nexus-publish
~~~

Dùng `--registry` tường minh để tránh publish nhầm crates.io hoặc registry mặc định. Nếu khai báo `package.publish` trong Cargo.toml, bảo đảm registry name được cho phép theo policy. Publish thành công cần được xác nhận bằng read-back, không chỉ dựa vào exit code.

Nexus hỗ trợ upload Cargo bằng `cargo publish`; không upload `.crate` bằng Browse UI hay tự gọi API lưu archive. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

### 8.4. Không ghi đè release

Coi `name + version` là release identity. Nếu version `0.8.0` đã publish nhưng package sai:

1. Kiểm tra hosted có crate và hash nào.
2. Chặn promotion nếu đang trong release gate.
3. Sửa source, tăng version (ví dụ 0.8.1), test và package lại.
4. Publish version mới.
5. Cập nhật consumer dependency và lockfile.
6. Ghi liên kết giữa bản lỗi và bản thay thế.

Không sửa blob store/database trực tiếp và không tái sử dụng version với nội dung khác. Nếu cần yank release có lỗi nghiêm trọng, đánh giá tác động đến consumer chưa lock dependency.

## 9. Consumer đọc crate qua Nexus group

### 9.1. Project consumer

Một ứng dụng Rust độc lập có thể khai báo:

~~~toml
[package]
name = "billing-service"
version = "0.1.0"
edition = "2021"

[dependencies]
acme-telemetry = { version = "0.8", registry = "nexus-internal" }
~~~

`nexus-internal` là registry alias đọc crate nội bộ trong `.cargo/config.toml`. Nếu thay thế crates.io bằng Nexus group, dependency crates.io có thể giữ cách khai báo thông thường.

### 9.2. Đọc group, publish hosted

~~~toml
[registries]
nexus-internal = { index = "sparse+https://nexus.example.org/repository/cargo-public/" }
nexus-publish = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }

[registry]
global-credential-providers = ["cargo:token"]
~~~

Consumer resolve từ `cargo-public` group. Publisher upload vào `cargo-internal` hosted. Read identity và publish identity có token/role riêng.

Nếu crate nội bộ khai báo dưới alias `nexus-internal`, Cargo.lock giữ source tương ứng. Khi đổi registry URL hoặc alias, review thay đổi Cargo.lock; tránh cập nhật source ngầm định trong release.

### 9.3. Chạy từ Cargo home riêng

Để kiểm chứng trên runner mới, đặt `CARGO_HOME` riêng:

~~~bash
export CARGO_HOME="$(mktemp -d)"
cargo --version
rustc --version
cargo fetch --locked
cargo test --locked
~~~

Cargo home mới không dùng index/archive cache từ developer/job trước. Tuy nhiên config và credentials mặc định cũng nằm trong Cargo home; pipeline phải tạo config không chứa secret và inject read-only token sau đó. Nếu không, lỗi registry not configured chỉ phản ánh thiếu config ở môi trường mới.

Để xác minh crate cài được:

1. Checkout consumer commit mới.
2. Dùng Cargo home sạch.
3. Cấu hình đúng Nexus sparse group.
4. Cấp token read-only nếu group yêu cầu.
5. Chạy `cargo fetch --locked` và `cargo test --locked`.
6. Kiểm tra log/network xác nhận index/archive qua Nexus.

### 9.4. Cargo.lock và tính tái lập

`Cargo.lock` ghi version, source registry và checksum của registry package. Với ứng dụng binary, commit lockfile để CI dùng cùng dependency graph. Với library crate, quyết định commit lockfile theo policy dự án.

~~~bash
cargo metadata --locked --format-version 1
cargo tree --locked
cargo fetch --locked
~~~

- `--locked` dùng lockfile hiện có và lỗi nếu cần thay đổi.
- `cargo metadata` xuất dependency graph.
- `cargo tree` hiển thị cây package.
- `cargo fetch` tải dependency nhưng không thay `cargo test`/build.

Không xóa Cargo.lock để “sửa” lỗi registry trong CI; việc đó có thể chọn version/source khác và làm mất tính tái lập.

## 10. Source replacement và dependency confusion

### 10.1. Mirror crates.io phải phản ánh cùng nguồn

Khi dùng:

~~~toml
[source.crates-io]
replace-with = "nexus-read"
~~~

Cargo xem Nexus như mirror của crates.io. Source replacement được thiết kế cho mirror chứa các gói tương ứng với source gốc; không phải cơ chế để thay crate cùng tên bằng code tùy biến.

Nếu crate nội bộ trùng tên với package public, không đặt hosted và public proxy trong cùng group rồi dựa vào member order. Dùng prefix tên nội bộ hoặc alternate registry tách biệt; private crate ở hosted riêng và cấp quyền theo group riêng.

### 10.2. Chọn mô hình theo nhu cầu

| Nhu cầu | Thiết kế |
|---|---|
| Mirror/cache toàn bộ crates.io | Proxy + group; source replacement |
| Crate nội bộ cho một số team | Hosted riêng + alternate registry |
| Dùng crates.io và crate nội bộ | Nhiều registry alias; từng dependency chọn registry |
| Cấm truy cập crates.io trực tiếp | Source replacement + network egress controls |
| Publish nội bộ, đọc qua group | Hai alias và identity read/write riêng |

Source replacement không kiểm soát mọi traffic của build. Git dependencies, path dependencies, build scripts và công cụ ngoài Cargo có thể truy cập mạng riêng. Policy bắt buộc mọi dependency qua Nexus cần kiểm kê các nguồn này và enforce egress tại CI.

## 11. Yank/unyank và quản lý release

Nexus Cargo hỗ trợ endpoint **yank** và **unyank** theo tài liệu Sonatype. Dùng yank thận trọng vì nó có thể làm build của consumer chưa pin/khóa dependency không resolve được version đó. Không dùng yank như phương thức xóa artifact hay rollback thông thường.

Khi cần yank:

- Có lý do rõ: lỗi nghiêm trọng, lộ secret, license/security incident hoặc release sai.
- Thông báo owner/consumer và xác định phạm vi.
- Ghi version, source commit, checksum và ticket.
- Xây bản thay thế với version mới.
- Chạy consumer verification sau khi cập nhật dependency.
- Chỉ unyank khi owner phê duyệt.

Cargo search native không được Nexus hỗ trợ. Dùng metadata/index, repository UI hoặc package catalog khác; không lấy `cargo search` làm tiêu chí kiểm tra Cargo repository Nexus.

## 12. CI/CD và bằng chứng phát hành

### 12.1. Pipeline producer

~~~mermaid
flowchart TD
    Tag["Protected tag / approved commit"] --> Toolchain["Pin Rust toolchain"]
    Toolchain --> Fmt["cargo fmt --check"]
    Fmt --> Test["cargo test --all-targets"]
    Test --> Package["cargo package + inspect"]
    Package --> Scan["Policy/security/license checks"]
    Scan --> Gate{"Release gate?"}
    Gate -->|No| Stop["Stop publish"]
    Gate -->|Yes| Publish["cargo publish --registry nexus-publish"]
    Publish --> Verify["Read back via Nexus group"]
    Verify --> Consumer["Independent cargo fetch/test"]
    Consumer --> Record["Save release evidence"]
~~~

### 12.2. Tách credential theo job

- PR build: chỉ có token đọc nếu dependency private yêu cầu; fork PR không nhận publish token.
- Main branch: test/package/scan; không publish nếu chưa qua release gate.
- Protected tag: cấp publisher token cho hosted Cargo được chỉ định.
- Consumer smoke: read-only token trên group, Cargo home riêng.
- Platform admin: tạo hosted/proxy/group, user/role và auth policy; không dùng cho build thông thường.

Cargo build scripts và procedural macros có thể thực thi code trong build. Không đưa secret publish vào bước compile/test của source chưa tin cậy; cấp token ở bước publish cuối protected pipeline.

### 12.3. Ví dụ release job

~~~bash
set -euo pipefail

cargo --version
rustc --version
cargo fmt --check
cargo test --all-targets
cargo package --list
cargo package

# Token từ secret store, chỉ cấp cho protected release job.
test -n "$CARGO_REGISTRIES_NEXUS_PUBLISH_TOKEN"

cargo publish --registry nexus-publish
~~~

Script minh họa Bash. CI Windows cần cú pháp PowerShell tương ứng. Không bật set -x sau khi inject secret. `cargo package` kiểm tra archive cục bộ; chỉ `cargo publish` gửi crate tới hosted.

### 12.4. Lưu release evidence

Lưu crate name/version, registry/hosted URL, Git commit/tag, CI job ID, người phê duyệt, rustc/cargo version, target triples, build flags, test/package/scan result, checksum archive, thời gian upload, identity ID (không lưu token), read-back URL, Cargo.lock hash và consumer test result.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Registry Git protocol không hỗ trợ | URL không dùng sparse hoặc Nexus không tương thích | Dùng sparse+https và xác minh Nexus >= 3.73 |
| HTTP 401 | Token thiếu/sai, thiếu Basic/Bearer scheme hoặc secret không được inject | Kiểm tra provider, alias, credentials và auth header |
| HTTP 403 khi publish | Identity không có quyền ghi hosted | Kiểm tra target hosted và write privilege |
| HTTP 403 khi fetch | Read privilege group/proxy/hosted chưa đủ | Thử đúng endpoint bằng read-only identity |
| authenticated registries require a credential-provider | Registry phát auth-required nhưng Cargo không cấu hình provider hoặc cache config cũ | Cấu hình cargo:token; kiểm tra config.json/Cargo home |
| HTTP 404 index entry | Sai URL, crate/version chưa publish, group thiếu member | Kiểm tra tên crate, sparse index path, hosted/group |
| HTTP 404 .crate archive | dl URL sai, asset thiếu hoặc proxy response sai | Đọc config.json, kiểm tra download URL và logs |
| Checksum mismatch | Index/archive không đồng bộ, cache/storage/upstream issue | Dừng build, so checksum và xác minh artifact |
| Máy cũ chạy, CI sạch fail | Cargo cache/config/credentials che lỗi | Dùng CARGO_HOME riêng và read credential |
| cargo publish gửi sai registry | Thiếu --registry, registry.default hoặc alias sai | Chỉ rõ nexus-publish; xác minh target |
| Crate nội bộ không thấy qua group | Hosted chưa là member, group URL/quyền sai | Kiểm tra hosted, member list và role |
| cargo search không hoạt động | Nexus không hỗ trợ native Cargo search | Dùng index metadata/consumer fetch |
| Proxy không lấy crate public | Remote URL thiếu slash cuối, DNS/TLS/rate limit | Đặt https://index.crates.io/ và xem outbound log |
| Yank gây build fail | Consumer không lock version hoặc chọn version vừa yank | Khôi phục dependency/unyank theo phê duyệt hoặc nâng version |

### 13.1. 401 và 403

- **401** thường liên quan authentication: token thiếu/sai, registry alias không khớp credentials, thiếu scheme Basic/Bearer hoặc credential provider chưa bật.
- **403** thường cho biết identity được nhận diện nhưng không có quyền: read group, publish hosted, yank hoặc unyank.

Không dùng token admin để chữa cả hai. Kiểm tra endpoint và privilege bằng đúng identity của job.

### 13.2. Sparse index 404

Cargo sparse protocol yêu cầu index entry theo quy tắc path của registry. Không ghép URL theo cảm tính. Dùng Cargo log/HTTP access log, so endpoint `config.json`, index entry và `.crate` URL. Nếu crate private chưa publish, 404 là hợp lệ; nếu hosted có package nhưng group không có, xem membership và read privilege.

### 13.3. Credential provider và auth-required

Khi Nexus phát `auth-required: true`, Cargo cần credential provider. Nếu repository option đổi nhưng Cargo cache `config.json` cũ, một runner có thể tiếp tục lỗi. Dùng `CARGO_HOME` mới để xác nhận thay đổi server trước khi xóa cache người dùng.

### 13.4. TLS và CA nội bộ

Dùng HTTPS và CA chain hợp lệ. Nếu Nexus sử dụng CA nội bộ, cài CA vào trust store runner/OS theo policy. Không tắt TLS verification hoặc chuyển HTTP để bỏ qua lỗi certificate. Cargo phải bảo vệ token khi gửi qua HTTPS.

## 14. Bài tập thực hành

### Bài 1 — Thiết lập registry đọc qua group

Tổ chức có:

- cargo-crates-io-proxy: proxy tới https://index.crates.io/
- cargo-internal: hosted crate nội bộ.
- cargo-public: group gồm hai repository.

Yêu cầu:

1. Tạo .cargo/config.toml với registry alias sparse và source replacement crates.io.
2. Dùng Cargo home sạch trên runner.
3. Fetch crate public, ghi request qua Nexus.
4. Fetch crate nội bộ nếu có trong group.
5. Chạy cargo test --locked.

**Đáp án định hướng:** Dùng sparse+https và slash cuối; replace-with áp dụng cho nguồn crates.io; cấu hình read identity; không dùng Git protocol.

### Bài 2 — Publish crate nội bộ

Tạo crate acme-telemetry version 0.8.0:

1. Kiểm tra Cargo.toml, license, README và dependencies.
2. Chạy fmt/test/package.
3. Cấu hình nexus-publish alias trỏ hosted.
4. Cấp publisher token trong protected CI.
5. Chạy cargo publish --registry nexus-publish.
6. Xác minh crate qua hosted và group.

**Kết quả mong đợi:** Publish chỉ qua hosted, read-back qua group, version không ghi đè, lưu commit/hash/job ID.

### Bài 3 — Sửa lỗi credential provider

Nexus trả auth-required và Cargo báo authenticated registries require a credential-provider. Xác định cấu hình global-credential-providers, credentials registry name, token scheme và cách dùng CARGO_HOME mới loại trừ config.json cache cũ.

### Bài 4 — Phân tích source replacement

Một dự án dùng replace-with = nexus-read nhưng crate nội bộ acme-telemetry không tìm thấy. Giải thích vì sao source replacement crates.io không tự biến hosted nội bộ thành alternate registry. Đề xuất khai báo nexus-internal và dependency có registry = nexus-internal hoặc group phù hợp.

### Bài 5 — Kế hoạch CI bảo mật

Thiết kế ba job: PR test (read-only), release publish (hosted write), consumer smoke (group read). Nêu cách pin Rust toolchain, tránh cấp token cho fork PR, lưu Cargo.lock/hash và xử lý publish timeout/version đã tồn tại.

## 15. Checklist nghiệm thu

- [ ] Nexus hỗ trợ Cargo (>= 3.73.0 theo tài liệu) và Cargo client tương thích.
- [ ] Đã xác nhận sparse-only; không cấu hình Git index.
- [ ] Hosted/proxy/group đúng format; proxy remote URL là https://index.crates.io/ có slash cuối.
- [ ] Group member order và private crate visibility phù hợp policy.
- [ ] Cargo config dùng sparse+https và endpoint đúng.
- [ ] Đã chọn rõ source replacement crates.io hoặc alternate registry.
- [ ] Cargo credentials dùng Basic/Bearer scheme đúng; credential provider được bật khi registry yêu cầu.
- [ ] Token nằm trong credential store/secret store, không commit hoặc in log.
- [ ] auth-required trong config.json phù hợp anonymous/auth policy; đã test bằng Cargo home sạch.
- [ ] Publisher chỉ write hosted; consumer chỉ read group.
- [ ] Crate được fmt/test/package trước cargo publish.
- [ ] Upload chỉ dùng cargo publish --registry, không dùng UI/REST upload component.
- [ ] Read-back qua group thành công; consumer chạy cargo fetch --locked và test.
- [ ] Cargo.lock, crate version, toolchain và checksum lưu làm release evidence.
- [ ] Không dùng native cargo search làm tiêu chí hỗ trợ Nexus.
- [ ] Yank/unyank có phê duyệt và đánh giá ảnh hưởng consumer.
- [ ] TLS/CA hợp lệ; có runbook 401/403/404, checksum mismatch và auth-required.

## Tài liệu tham khảo chính thức

1. [Sonatype — Rust / Cargo Repositories](https://help.sonatype.com/en/rust-cargo.html): Cargo hosted/proxy/group, sparse-only, upload, auth và giới hạn.
2. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): Basic/Bearer token format dành cho Cargo.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Restrict repository content to authenticated users và auth-required.
4. [Sonatype Support — Cargo credential-provider error](https://support.sonatype.com/hc/en-us/articles/40361731066387-Troubleshooting-authenticated-registries-require-a-credential-provider-error-for-Cargo-Repositories): cache config.json và lỗi credential-provider.
5. [The Cargo Book — Configuration](https://doc.rust-lang.org/cargo/reference/config.html): registry aliases, source replacement và credential configuration.
6. [The Cargo Book — Registry Authentication](https://doc.rust-lang.org/cargo/reference/registry-authentication.html): credential providers và token handling.
7. [The Cargo Book — Registries](https://doc.rust-lang.org/cargo/reference/registries.html): alternate registries và source replacement.
8. [The Cargo Book — Registry Index](https://doc.rust-lang.org/cargo/reference/registry-index.html): registry index, sparse protocol và index format.
9. [The Cargo Book — Publishing](https://doc.rust-lang.org/cargo/reference/publishing.html): package validation và cargo publish workflow.
