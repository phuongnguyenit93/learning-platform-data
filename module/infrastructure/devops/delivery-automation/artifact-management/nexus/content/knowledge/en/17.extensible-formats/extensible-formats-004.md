# Thiết lập Go modules và phạm vi mô-đun riêng

> **Chương:** Định dạng mở rộng  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; đi sâu vào hosted/proxy/group repository, Maven, npm, Docker, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu module path, package path, version và vai trò của `go.mod`/`go.sum`.
2. Thiết kế namespace module riêng theo domain tổ chức và quy tắc major version của Go.
3. Tạo Go proxy, hosted và group repository trong Nexus; phân biệt repository lưu module với nguồn checksum.
4. Cấu hình `GOPROXY`, `GOPRIVATE`, `GONOPROXY`, `GONOSUMDB`, `GOSUMDB` và `GOAUTH` theo topology.
5. Xác thực client bằng `.netrc`, cấp quyền đọc/publish tối thiểu và tránh làm lộ module path riêng qua public proxy/checksum database.
6. Publish module nội bộ, restore dependency và kiểm thử từ module cache sạch trong CI.
7. Chẩn đoán lỗi module path/version, VCS tag, checksum, 401/403/404, TLS và fallback proxy.

## 1. Go modules quản lý dependency như thế nào?

Go module là tập hợp các package được phát hành, version và phân phối cùng nhau. Module được nhận diện bằng một **module path** khai báo trong `go.mod`. Package path được tạo bằng cách ghép module path với thư mục con chứa package.

Ví dụ:

~~~text
Module path:  git.example.corp/platform/identity
Package path: git.example.corp/platform/identity/client
Package path: git.example.corp/platform/identity/token
~~~

Một module tối thiểu:

~~~go
module git.example.corp/platform/identity

go 1.23

require (
    golang.org/x/crypto v0.31.0
)
~~~

- `go.mod` khai báo module path, phiên bản Go và dependency graph ở mức module.
- `go.sum` lưu checksum của nội dung module và `go.mod` mà Go đã xác minh.
- Module có thể chứa nhiều package; package không phải module riêng trừ khi có `go.mod` ở thư mục con và được phát hành như module độc lập.
- Module path là định danh canonical, thường gắn với vị trí repository VCS hoặc module proxy. Đổi module path là thay đổi có thể ảnh hưởng import path của consumer.

Go command tải module qua **module proxy protocol** hoặc trực tiếp từ VCS. Proxy protocol sử dụng các tài nguyên như `.info`, `.mod`, `.zip` và `@v/list`; Nexus Go repository thực hiện giao thức này để tập trung tải và lưu trữ module. Tham khảo [Go Modules Reference](https://go.dev/ref/mod).

## 2. Định nghĩa phạm vi module nội bộ

Trước khi tạo repository, thống nhất namespace của tổ chức. Ví dụ:

| Phạm vi | Module path mẫu | Chủ sở hữu |
| --- | --- | --- |
| Nền tảng dùng chung | `git.example.corp/platform/<module>` | Platform team |
| Dịch vụ thanh toán | `git.example.corp/payments/<module>` | Payments team |
| Công cụ developer | `git.example.corp/devtools/<module>` | Developer productivity |
| Module private theo sản phẩm | `git.example.corp/products/<product>/<module>` | Nhóm sản phẩm |

Ưu tiên domain mà tổ chức sở hữu và kiểm soát DNS/VCS. Tránh dùng module path ngắn như `common`, `utils` hoặc `internal/lib`: các path đó dễ xung đột và không mô tả vị trí canonical của module.

### 2.1. Phạm vi riêng là gì?

Một prefix như `git.example.corp` có thể được xem là namespace private. Các biến Go dùng để phân loại và điều khiển cách lấy module:

- `GOPRIVATE`: khai báo module path prefix được xem là riêng tư.
- `GONOPROXY`: chỉ định module path prefix phải tải trực tiếp từ VCS, bỏ qua module proxy.
- `GONOSUMDB`: chỉ định module path prefix không tra checksum database công cộng.
- `GOPROXY`: danh sách module proxy theo thứ tự.
- `GOSUMDB`: checksum database dùng để xác minh module.
- `GOAUTH`: cơ chế cung cấp xác thực HTTP cho một số request của Go command; cấu hình hỗ trợ phụ thuộc phiên bản Go.

**Điểm cần tránh:** `GOPRIVATE` mặc định làm giá trị cho cả `GONOPROXY` và `GONOSUMDB`. Nếu module private được phân phối qua Nexus, đặt `GOPRIVATE` mà không xem xét `GONOPROXY` có thể khiến Go bypass Nexus và truy cập VCS trực tiếp. Tài liệu Go nêu rõ hành vi này trong phần Privacy: [Private modules](https://go.dev/ref/mod#private-modules).

### 2.2. Quy tắc major version

Theo quy tắc module path của Go:

- Version `v0.x` và `v1.x` thường dùng module path không có suffix major.
- Từ major `v2` trở lên, module path phải thêm suffix `/v2`, `/v3`... ở cuối module path.
- Git tag và version module cần nhất quán, ví dụ `v1.4.2` cho module không có `/v2`, hoặc `v2.0.0` cho module path kết thúc `/v2`.

Ví dụ:

~~~go
// go.mod của v1
module git.example.corp/platform/identity

// go.mod của v2
module git.example.corp/platform/identity/v2
~~~

Không chỉ đổi Git tag thành `v2.0.0` mà quên đổi module path trong `go.mod`. Consumer khi import `/v2` phải nhận được module có cùng module path đó. Tham khảo [Module paths](https://go.dev/ref/mod#module-paths).

## 3. Go repositories trong Nexus

Nexus hỗ trợ ba kiểu Go repository:

| Repository ví dụ | Format/type | Vai trò |
| --- | --- | --- |
| `go-proxy` | Go + proxy | Proxy/cache module từ upstream như `https://proxy.golang.org` |
| `go-hosted` | Go + hosted | Lưu module nội bộ, publish module ZIP |
| `go-group` | Go + group | Hợp nhất hosted/proxy thành một URL cho client |

Go proxy repository lưu nội dung module nhưng **không lưu checksum database data**. Nếu muốn cache dữ liệu checksum, Sonatype hướng dẫn tạo thêm Raw proxy trỏ tới `https://sum.golang.org`; đây là repository riêng với cấu hình phù hợp, bao gồm tắt Strict Content Type Validation theo hướng dẫn hiện hành. Tham khảo [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html).

**Go hosted repository được Sonatype giới thiệu từ Nexus Repository 3.93.0 trong self-hosted deployment.** Nếu instance cũ hơn hoặc edition/deployment có giới hạn khác, hãy xác minh feature availability trước khi thiết kế publish nội bộ. Tham khảo [Go Repositories](https://help.sonatype.com/en/go-repositories.html).

### 3.1. Tạo Go proxy

Trong giao diện Nexus, tạo repository với:

1. **Format:** Go.
2. **Type:** Proxy.
3. **Name:** ví dụ `go-proxy`.
4. **Remote storage URL:** `https://proxy.golang.org`.
5. Chọn blob store và cấu hình proxy/cache theo chuẩn vận hành.
6. Kiểm tra outbound TLS, DNS, firewall và quyền truy cập upstream.

Proxy tập trung tải module công cộng. Client không cần kết nối trực tiếp tới `proxy.golang.org` nếu `GOPROXY` chỉ trỏ tới Nexus.

### 3.2. Tạo Go hosted

Với Nexus hỗ trợ Go hosted:

1. Tạo repository **Go → Hosted**.
2. Đặt tên như `go-hosted`.
3. Chọn blob store.
4. Thiết lập quyền đọc và quyền publish riêng.
5. Chỉ cấp quyền upload cho service account được kiểm soát.
6. Lưu ý endpoint hosted nhận module archive theo API được Nexus công bố.

Go hosted lưu module nội bộ để consumer lấy qua proxy protocol. Cách publish của Nexus là upload module archive qua REST endpoint; không mặc định `go mod publish` tồn tại như một lệnh chuẩn của Go CLI.

### 3.3. Tạo Go group

Tạo **Go → Group**, ví dụ `go-group`, sau đó thêm member theo thứ tự mong muốn:

~~~text
go-group
  ├── go-hosted
  └── go-proxy
~~~

Một URL group giúp client lấy module private và public thống nhất. Thứ tự member và cách giải quyết path trùng cần được kiểm tra bằng package thử nghiệm; không dùng cùng module path cho package private và package công cộng không cùng chủ sở hữu.

### 3.4. Lưu ý checksum database

Go sử dụng hai hệ thống khái niệm riêng:

| Thành phần | Mục đích | Nguồn mặc định |
| --- | --- | --- |
| Module proxy | Cung cấp `.info`, `.mod`, `.zip` | `proxy.golang.org` |
| Checksum database | Công bố bằng chứng checksum công khai | `sum.golang.org` |

Go proxy trong Nexus không tự động cache checksum database. Nếu tổ chức cần kiểm soát đường truy cập checksum, có thể dùng Raw proxy cho `sum.golang.org` theo tài liệu Sonatype. Nếu không cache checksum database, có thể cấu hình `GONOSUMDB` phù hợp cho phạm vi module private; **không tắt xác minh checksum toàn cục chỉ để xử lý một module private**.

## 4. Chọn topology GOPROXY cho module riêng

Có ba mẫu triển khai thường gặp.

### 4.1. Một Nexus group phục vụ cả module public và private

Đây là mẫu tập trung nhất:

~~~text
GOPROXY=https://nexus.example.corp/repository/go-group
GONOSUMDB=git.example.corp
~~~

Go command chỉ hỏi Nexus group cho nội dung module. Nexus có hosted cho module riêng và proxy cho module công cộng. Các module nội bộ vẫn đi qua Nexus, vì vậy **không đặt `GONOPROXY` khớp với namespace private** trong mô hình này. Có thể giữ `GOPRIVATE` nếu tổ chức cần phân loại path private, nhưng phải chủ động đặt `GONOPROXY=none` để tránh bypass proxy; hoặc chỉ đặt `GONOSUMDB` nếu không cần semantics khác của `GOPRIVATE`.

Ví dụ:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-group
go env -w GOPRIVATE=git.example.corp
go env -w GONOPROXY=none
go env -w GONOSUMDB=git.example.corp
~~~

`GONOSUMDB` ngăn truy vấn public checksum database đối với module path private, tránh làm lộ path nội bộ. `go.sum` vẫn ghi checksum cục bộ để kiểm tra tính nhất quán theo quy tắc Go.

### 4.2. Nexus proxy chỉ phục vụ module công cộng, private module lấy trực tiếp từ VCS

Nếu không host private module trong Nexus, có thể dùng:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-proxy
go env -w GOPRIVATE=git.example.corp
~~~

Trong mô hình này, `GOPRIVATE` làm Go bỏ qua public proxy và checksum database cho module path private; Go sẽ lấy module trực tiếp từ VCS theo cơ chế xác định repository của module path. Developer/CI phải có Git credentials và quyền đọc repository. Dùng mô hình này khi có lý do vận hành để Go truy cập VCS trực tiếp.

### 4.3. Private proxy riêng và public proxy fallback

Có thể cấu hình proxy private trước rồi fallback public:

~~~text
GOPROXY=https://nexus.example.corp/repository/go-private,https://nexus.example.corp/repository/go-proxy
GONOSUMDB=git.example.corp
~~~

Với dấu phẩy, Go chỉ fallback sang entry tiếp theo khi proxy trả `404 Not Found` hoặc `410 Gone`. Nếu private proxy trả `401`, `403`, `5xx` hoặc lỗi mạng, request thường dừng. Nếu dùng dấu `|`, Go có thể fallback sau mọi lỗi; điều này có thể che lỗi auth/network và làm lộ module path qua nguồn tiếp theo. Chỉ dùng pipe khi đã đánh giá rõ chính sách privacy/fallback. Tham khảo [GOPROXY environment variable](https://go.dev/ref/mod#environment-variables).

**Khuyến nghị:** nếu cần kiểm soát module path riêng, dùng một trusted Nexus group phục vụ toàn bộ module sẽ đơn giản hơn. Khi fallback public được bật, phải hiểu rằng module path được gửi tới các proxy sau theo thứ tự.

## 5. Cấu hình GOPROXY và các biến riêng tư

Xem cấu hình hiện tại:

~~~bash
go version
go env GOPROXY GOPRIVATE GONOPROXY GONOSUMDB GOSUMDB GOAUTH GOMODCACHE
~~~

Cấu hình mẫu cho Nexus group dùng module private:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-group
go env -w GOPRIVATE=git.example.corp
go env -w GONOPROXY=none
go env -w GONOSUMDB=git.example.corp
~~~

Tên biến và giá trị phải thay theo domain/repository thật. Trên CI, có thể đặt environment variables trong job thay vì ghi vĩnh viễn vào user config bằng `go env -w`.

`GOPRIVATE` dùng pattern glob theo quy tắc của Go, không phải wildcard shell tổng quát. Ví dụ prefix cần được kiểm tra với module path thực tế. Tránh dùng `GOPRIVATE=*` cho môi trường có cả module public nếu không chủ đích thay đổi hành vi privacy cho toàn bộ.

### 5.1. Không nhầm GOPRIVATE với GONOPROXY

| Biến | Tác dụng | Dùng khi |
| --- | --- | --- |
| `GOPROXY` | Danh sách module proxy | Chỉ định Nexus endpoint |
| `GOPRIVATE` | Đánh dấu path private; mặc định ảnh hưởng `GONOPROXY` và `GONOSUMDB` | Phân loại namespace riêng |
| `GONOPROXY` | Bypass proxy cho path khớp và tải trực tiếp từ VCS | Khi private module không được proxy phục vụ |
| `GONOSUMDB` | Bỏ tra cứu public checksum database cho path khớp | Module riêng không có trong sum.golang.org |
| `GOSUMDB` | Chọn checksum database | Khi dùng mặc định hoặc mirror checksum |

Với mô hình **Nexus group phục vụ private module**, điều quan trọng là không để `GONOPROXY` kế thừa giá trị private rồi bypass Nexus. Dùng `GONOPROXY=none` hoặc cấu hình tương đương đã được thử nghiệm.

### 5.2. Dấu phân cách fallback

`GOPROXY` hỗ trợ danh sách phân tách bằng dấu phẩy hoặc dấu pipe:

- `proxyA,proxyB`: fallback sau `404` hoặc `410`.
- `proxyA|proxyB`: fallback sau mọi lỗi, gồm lỗi không phải HTTP như timeout.
- `direct`: tải trực tiếp từ VCS.
- `off`: không tải module từ nguồn nào.

Trong hệ thống có module riêng, fallback rộng có thể gửi module path nội bộ tới public proxy. Không sử dụng `,direct` hoặc `|` theo thói quen nếu chính sách yêu cầu mọi request đi qua Nexus. Tham khảo [Go module proxy behavior](https://go.dev/ref/mod#environment-variables).

## 6. Xác thực Go client với Nexus bằng netrc

Sonatype hướng dẫn lưu thông tin xác thực trong:

- Linux/macOS: `~/.netrc`.
- Windows: `%HOME%\_netrc`.

Ví dụ nội dung:

~~~text
machine nexus.example.corp
login <NEXUS_USERNAME_OR_USER_TOKEN_NAME>
password <NEXUS_PASSWORD_OR_USER_TOKEN_CODE>
~~~

Tên machine là host của Nexus, không bao gồm scheme `https://` hoặc path repository. Trên Linux/macOS, hạn chế quyền file:

~~~bash
chmod 600 ~/.netrc
go env -w GOAUTH=netrc
~~~

`GOAUTH=netrc` yêu cầu Go command dùng thông tin từ netrc trong các phiên bản Go hỗ trợ cơ chế này. Xác minh `go version` và Go documentation của toolchain trước khi chuẩn hóa; không giả định biến này có mặt ở mọi phiên bản Go cũ. Sonatype mô tả cấu hình này trong [Configure Go with Nexus](https://help.sonatype.com/en/configure-go-with-nexus.html).

### 6.1. Dùng token và service account

- Tạo service account riêng cho build/download hoặc publish.
- Credential download chỉ cần quyền đọc Go group.
- Credential upload chỉ cần quyền publish trên Go hosted.
- Không dùng tài khoản admin cho Go command trong CI.
- Lưu token trong secret manager, rotate và revoke theo quy trình.
- Không in `.netrc`, URL có user/password hoặc debug log có credential ra pipeline output.

Nếu Nexus bật anonymous read cho Go group, có thể bỏ bước xác thực read. Không bật anonymous write để tiện publish.

## 7. Cấu hình checksum database và bảo vệ module path

`go.sum` và checksum database có quan hệ nhưng không giống nhau:

- `go.sum` giữ checksum mà project đã ghi nhận để kiểm tra các lần tải sau.
- `sum.golang.org` là checksum database công cộng, giúp xác thực checksum/module history đối với module public.
- `GONOSUMDB` loại một số path khỏi truy vấn public checksum database.
- Raw proxy trong Nexus có thể được dùng để cache nội dung checksum database nếu cấu hình theo tài liệu Sonatype.

Ví dụ khi có Raw proxy riêng cho checksum database:

~~~bash
go env -w GOSUMDB="sum.golang.org https://nexus.example.corp/repository/raw-sumdb"
~~~

URL minh họa cần thay bằng Raw proxy được cấu hình cho `https://sum.golang.org`; xác minh đúng cú pháp và URL được Sonatype hướng dẫn cho phiên bản Go/Nexus của hệ thống. Proxy Go thông thường **không** tự cache checksum database. Tham khảo [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html).

Nếu không muốn cache checksum database, chỉ cấu hình `GONOSUMDB` cho module prefix private phù hợp. Không đặt `GOSUMDB=off` toàn cục như một biện pháp chữa lỗi; hành động đó làm mất một lớp xác minh checksum cho module public.

### 7.1. Vì sao không gửi module private tới public proxy?

Module path có thể chứa hostname, tổ chức, tên repository hoặc cấu trúc sản phẩm nội bộ. Nếu Go thử public proxy/checksum service cho path đó, thông tin tên module có thể bị tiết lộ ngay cả khi nội dung tải sau đó thất bại.

Đặt `GOPROXY` về Nexus đáng tin cậy, cấu hình `GONOSUMDB` cho namespace private và điều chỉnh `GONOPROXY` theo topology. Trong tổ chức yêu cầu kiểm soát chặt, firewall/egress policy nên chặn runner truy cập public proxy trực tiếp để cấu hình sai bị phát hiện sớm.

## 8. Thiết lập module nội bộ

Ví dụ tạo module mới:

~~~bash
mkdir identity
cd identity
go mod init git.example.corp/platform/identity
~~~

Cấu trúc:

~~~text
identity/
  go.mod
  go.sum
  client/
    client.go
  token/
    token.go
~~~

Ví dụ package:

~~~go
package client

func Name() string {
    return "identity-client"
}
~~~

Kiểm tra module:

~~~bash
go mod tidy
go test ./...
go list -m
go list ./...
~~~

Commit `go.mod`, `go.sum`, source và tag version theo quy trình Git. Go VCS discovery thường dựa trên module path/VCS hoặc proxy protocol. Khi dùng Nexus hosted, consumer sẽ lấy ZIP đã publish từ hosted/group; không bắt buộc phải cho consumer quyền đọc Git repository nếu Nexus cung cấp module đầy đủ.

### 8.1. Version và tag

Go dùng version theo quy tắc semantic versioning. Ví dụ:

~~~text
v1.4.0
v1.4.1
v1.5.0
~~~

Tag trên VCS phải khớp module version mong muốn. Với module nằm trong subdirectory của repository, tag có thể cần prefix directory theo quy tắc Go. Với major version từ v2, module path cần suffix `/v2` và tag version `v2.x.y`.

Không dùng tên branch như `main` làm dependency ổn định trong release. CI/consumer nên pin version cụ thể và commit/tag release đã duyệt.

## 9. Publish module nội bộ lên Go hosted

Nexus Go hosted nhận module archive qua REST API theo hướng dẫn Sonatype. Module ZIP phải chứa một thư mục top-level có tên `<MODULE_PATH>@<VERSION>/`, bên trong là nội dung module. ZIP chỉ chứa các file rời ở root có thể không đúng định dạng mà Nexus mong đợi. Tham khảo [Go CLI Usage](https://help.sonatype.com/en/go-cli-usage.html).

Ví dụ module:

~~~text
Module path: git.example.corp/platform/identity
Version:     v1.4.0
Archive root:
git.example.corp/platform/identity@v1.4.0/
~~~

Tạo archive trên Linux/macOS:

~~~bash
MODULE_PATH=git.example.corp/platform/identity
VERSION=v1.4.0
ARCHIVE_ROOT="$MODULE_PATH@$VERSION"

mkdir -p "$ARCHIVE_ROOT"
cp go.mod go.sum "$ARCHIVE_ROOT/"
cp -r client token "$ARCHIVE_ROOT/"

zip -r "identity-$VERSION.zip" "$ARCHIVE_ROOT"
~~~

Đảm bảo ZIP chứa đúng module source và `go.mod`. Không đưa binary, secret, `.git` metadata hoặc file build tạm vào archive nếu không cần thiết.

Upload tới hosted bằng REST API:

~~~bash
curl --fail --show-error \
  -u "<NEXUS_USER>:<NEXUS_PASSWORD_OR_TOKEN>" \
  -X PUT \
  "https://nexus.example.corp/repository/go-hosted/$VERSION.zip" \
  --upload-file "identity-$VERSION.zip"
~~~

URL ví dụ theo mẫu tài liệu Sonatype; thay host/repository/user thực tế. Upload yêu cầu Nexus Go hosted (được hỗ trợ từ Nexus Repository 3.93.0 self-hosted theo tài liệu hiện hành) và quyền publish. Dùng secret injection để cấp credential; tránh ghi password vào shell history, process arguments hoặc log. Với môi trường cần token, xác nhận cách truyền token được Nexus instance hỗ trợ.

Sau upload, kiểm tra module qua group:

~~~bash
GOPROXY=https://nexus.example.corp/repository/go-group \
  go list -m -versions git.example.corp/platform/identity
~~~

Kết quả phải hiển thị version đã publish nếu module path/version và group member chính xác. Có thể tải cụ thể:

~~~bash
go get git.example.corp/platform/identity@v1.4.0
~~~

### 9.1. Publish bằng CI

Pipeline publish nên:

1. Checkout Git tag được bảo vệ.
2. Chạy `go test ./...`, `go vet ./...` và kiểm tra module path/version.
3. Tạo ZIP đúng cấu trúc `module@version/`.
4. Tính SHA-256 archive và lưu build ID/commit SHA.
5. Upload tới Go hosted bằng credential publish riêng.
6. Tải/resolve version qua Go group từ workspace/cache sạch.
7. Ghi release manifest chứa module path, version, commit, checksum và pipeline run.

Go module proxy không có lệnh publish chuẩn thống nhất như một package manager CLI; với Nexus, dùng REST upload theo hướng dẫn hiện hành.

## 10. Restore dependency qua Nexus

Với topology group phục vụ module public và private:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-group
go env -w GOPRIVATE=git.example.corp
go env -w GONOPROXY=none
go env -w GONOSUMDB=git.example.corp

go get git.example.corp/platform/identity@v1.4.0
go mod tidy
go test ./...
~~~

Nếu chỉ dùng public module, có thể cấu hình `GOPROXY` tới Go proxy trong Nexus mà không cần `GOPRIVATE`. Nếu tổ chức host private module, cấu hình namespace và checksum policy như các phần trước.

### 10.1. Xác minh nguồn tải

Chạy:

~~~bash
go env GOPROXY GOPRIVATE GONOPROXY GONOSUMDB GOSUMDB GOAUTH
go list -m -json all
go mod download -json git.example.corp/platform/identity@v1.4.0
~~~

Quan sát log/proxy access log và request tới Nexus. Khi cần trace trong lab, có thể dùng `go mod download -x`; debug output có thể chứa URL/module path private, vì vậy chỉ lưu trong vùng log được kiểm soát và làm sạch trước khi chia sẻ.

Kiểm tra `go.sum` sau khi resolve. Không xóa dòng checksum để né lỗi; nếu checksum thay đổi cho cùng module version, dừng và xác minh artifact/source trước khi cập nhật lock data.

## 11. Kiểm thử từ module cache sạch

Go lưu module trong module cache, thường dưới `GOMODCACHE` (mặc định nằm trong `$GOPATH/pkg/mod`). Máy developer có thể đã cache module cũ nên build thành công dù Nexus hoặc hosted chưa có version mới.

Tạo cache tạm:

~~~bash
TEMP_MODCACHE="$(mktemp -d)"
GOMODCACHE="$TEMP_MODCACHE" \
GOPROXY="https://nexus.example.corp/repository/go-group" \
GONOSUMDB="git.example.corp" \
GONOPROXY=none \
go mod download -json git.example.corp/platform/identity@v1.4.0
~~~

Dùng checkout sạch của consumer, không dựa vào `vendor/` cũ hoặc module cache từ developer. Kiểm tra:

- Lệnh resolve thực sự gọi Nexus group.
- Module path/version đúng với yêu cầu.
- Go lấy `.info`, `.mod`, `.zip` qua module proxy.
- `go.sum` được giữ và checksum validation thành công.
- Private path không bị truy vấn qua public proxy/checksum database.
- CI account có quyền read; không cần quyền publish để build consumer.

### 11.1. Kiểm tra offline sau khi cache warm

Sau khi download thành công, thử build offline trong môi trường lab:

~~~bash
GOPROXY=off go test ./...
~~~

Thành công chỉ chứng minh các module cần thiết đã có trong cache/vendor theo điều kiện thử. Nó không chứng minh Nexus đang sẵn sàng cho lần tải mới. Muốn xác nhận Nexus phục vụ artifact, cần chạy lượt online với module cache mới.

## 12. Bảo mật và quyền truy cập

| Danh tính | Quyền cần thiết | Không nên cấp |
| --- | --- | --- |
| Developer | Read `go-group`; read VCS nếu phát triển | Admin Nexus |
| CI build/test | Read `go-group`; credentials read-only nếu cần | Publish/delete |
| CI publisher | Upload module ZIP vào `go-hosted` | Admin hoặc xóa repository |
| Nexus operator | Quản trị proxy/hosted/group, privilege, blob store, backup | Dùng chung với job build |

Các kiểm soát nên có:

- Dùng HTTPS và certificate CA được tin cậy; không đặt `GOINSECURE` hoặc chuyển sang HTTP để né lỗi TLS.
- Giữ `.netrc` trong vùng bảo mật, quyền file tối thiểu trên Unix, rotate/revoke credential.
- Dùng namespace domain riêng và rà soát module path trùng với public module.
- Giới hạn network egress của runner để bảo đảm dependency đi qua Nexus theo policy.
- Lưu `go.mod`, `go.sum`, Git tag, commit SHA và checksum archive.
- Duy trì retention và backup cho Go hosted; module proxy cache không thay thế bản phát hành private do tổ chức sở hữu.

Go checksum database xác minh checksum công khai theo thiết kế; private module không có trong public sumdb nên phải cấu hình privacy đúng. Không tắt `GOSUMDB` toàn cục nếu chỉ cần bỏ tra cứu cho namespace private.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `404` cho module private qua group | Module chưa publish, path/version sai hoặc group thiếu hosted member | Kiểm tra ZIP hosted, `go.mod`, group members và URL |
| `401 Unauthorized` | `.netrc` sai host/user/password hoặc `GOAUTH` không được client hỗ trợ | Kiểm tra `go version`, netrc host và auth logs |
| `403 Forbidden` | User xác thực được nhưng thiếu read/upload privilege | Tách quyền group read và hosted write |
| Go truy cập Git trực tiếp thay vì Nexus | `GOPRIVATE` kéo theo `GONOPROXY` | Kiểm tra `go env`; đặt `GONOPROXY=none` nếu group phục vụ private |
| Private path xuất hiện ở proxy công cộng | `GOPROXY` fallback hoặc `GONOPROXY`/`GONOSUMDB` sai | Kiểm tra proxy list và privacy patterns; hạn chế egress |
| `invalid version` hoặc module path mismatch | Sai module directive, major suffix hoặc tag | So `go.mod`, module path, VCS tag và version |
| `module declares its path as ...` | Module được tải từ path khác với `module` directive | Đồng bộ import path, module directive và dependency |
| `missing go.sum entry` | Dependency/checksum chưa được ghi nhận hoặc module graph thay đổi | Chạy `go mod tidy` có kiểm soát và review diff |
| Checksum mismatch | Nội dung cùng version không còn nhất quán, archive lỗi hoặc nguồn bị thay | Dừng, xác minh checksum/provenance; không bỏ qua sumdb |
| `x509: certificate signed by unknown authority` | Go runner không trust CA của Nexus | Cài CA vào trust store đúng môi trường |
| Timeout/5xx | Nexus, upstream, reverse proxy hoặc network lỗi | Đối chiếu access log, remote storage health và thời điểm |
| Module ZIP rejected/not found | Archive root không đúng `module@version/` hoặc upload path sai | Kiểm tra cấu trúc ZIP và REST endpoint |
| Máy dev chạy, CI lỗi | Khác Go version, env, netrc, module cache hoặc VCS access | Ghi `go env`, toolchain và chạy cache sạch |
| Version mới không xuất hiện | Chưa upload, group chưa có hosted hoặc cache/client state cũ | Xác minh hosted trước, sau đó group và cache mới |

### 13.1. Quy trình điều tra

1. Ghi `go version` và `go env GOPROXY GOPRIVATE GONOPROXY GONOSUMDB GOSUMDB GOAUTH`.
2. Xác định module path và version cần tải; kiểm tra module directive trong `go.mod`.
3. Xác minh module có trong hosted/group hoặc proxy upstream.
4. Xem request thực tế có đi qua Nexus không; kiểm tra auth và privilege.
5. Kiểm tra privacy patterns và fallback có gửi private path tới public service không.
6. Kiểm tra `go.sum`, checksum database/raw proxy và cấu trúc module ZIP.
7. Lặp lại từ module cache mới, lưu log đã che URL/private path nhạy cảm.

Không sửa checksum bằng cách xóa `go.sum`, không bật `GOINSECURE` toàn cục, không cấp quyền admin và không thêm `direct` làm fallback mặc định khi tổ chức yêu cầu module chỉ đi qua Nexus.

## 14. Bài thực hành: publish và consume một module private

**Bối cảnh:** Công ty có Nexus Go proxy `go-proxy`, hosted `go-hosted`, group `go-group`. Namespace nội bộ là `git.example.corp/platform`.

### Nhiệm vụ A — thiết kế namespace

1. Chọn module path `git.example.corp/platform/identity`.
2. Xác định module có cần major version suffix `/v2` hay chưa.
3. Ghi VCS repository, owner, tag policy và quyền đọc.
4. Phân loại dependency public/private và chọn checksum policy tương ứng.

### Nhiệm vụ B — cấu hình Nexus và Go client

1. Tạo Go proxy trỏ `https://proxy.golang.org`.
2. Nếu Nexus version hỗ trợ Go hosted, tạo `go-hosted`; tạo `go-group` gồm hosted và proxy.
3. Tạo read-only và publisher service account.
4. Cấu hình `.netrc`, `GOAUTH=netrc`, `GOPROXY`, `GONOSUMDB`; nếu private được serve qua group, kiểm soát `GONOPROXY`.
5. Kiểm tra CA/TLS và bảo đảm runner không gọi public proxy trực tiếp nếu policy yêu cầu.

### Nhiệm vụ C — publish và verify

1. Tạo module với `go mod init`.
2. Chạy `go mod tidy`, `go test ./...` và review `go.mod`/`go.sum`.
3. Tag `v1.0.0`; tạo ZIP chứa thư mục top-level `git.example.corp/platform/identity@v1.0.0/`.
4. Upload ZIP tới Go hosted bằng REST API và publisher credential.
5. Dùng `go list -m -versions` qua group để xác minh version.
6. Tạo checkout consumer sạch, module cache mới, tải version từ Nexus và chạy test.
7. Lưu SHA-256 archive, Git commit, tag và CI job ID.

### Mẫu biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Nexus version/edition | Phiên bản thực tế |
| Go toolchain | `go version` và OS/architecture |
| Module namespace | Module path và owner |
| Repository | Go hosted/proxy/group và member order |
| GOPROXY | Endpoint đang dùng |
| Privacy variables | `GOPRIVATE`, `GONOPROXY`, `GONOSUMDB` |
| Authentication | GOAUTH/netrc; không lưu credential |
| Checksum | GOSUMDB, Raw proxy nếu dùng, go.sum |
| Publish | ZIP path, REST response, module version |
| Verification | Cache sạch, `go mod download`, tests |
| Provenance | Git ref, commit SHA, SHA-256 archive, CI run |

### Câu hỏi tự đánh giá

1. Module path khác package path như thế nào?
2. Vì sao module path cần gắn với domain/VCS canonical của tổ chức?
3. Module v2 cần thay đổi gì trong module path so với v1?
4. Nexus Go proxy, hosted và group có trách nhiệm gì?
5. Vì sao Go proxy repository không đồng nghĩa với việc đã cache checksum database?
6. Nếu `GOPRIVATE` làm Go bypass Nexus, biến nào cần kiểm tra?
7. `GONOSUMDB` khác `GONOPROXY` thế nào?
8. Vì sao fallback `GOPROXY` có thể làm lộ module path private?
9. `.netrc` cần khai báo machine theo host nào và bảo vệ file ra sao?
10. Cấu trúc ZIP publish Go hosted phải có thư mục top-level thế nào?
11. Vì sao `go.sum` không nên bị xóa để giải quyết checksum mismatch?
12. Làm thế nào chứng minh một CI runner sạch đã tải module qua Nexus group?

## 15. Ghi nhớ

- **Module path là định danh canonical** của module; đặt theo domain/namespace do tổ chức kiểm soát và tuân thủ suffix `/v2` trở lên khi phát hành major version tương ứng.
- Nexus có **Go proxy** để cache module public, **Go hosted** để lưu module nội bộ (self-hosted từ Nexus Repository 3.93.0 theo tài liệu hiện hành) và **Go group** để gom nhiều repository.
- Khi private module được phục vụ qua Nexus group, đặt `GOPROXY` tới group và kiểm soát `GONOPROXY`; không để `GOPRIVATE` vô tình bypass Nexus.
- Dùng `GONOSUMDB` cho namespace private phù hợp, duy trì `go.sum`, và chỉ thay đổi `GOSUMDB` khi có thiết kế checksum database/Raw proxy rõ ràng.
- Cấu hình `GOAUTH=netrc` và `.netrc` theo Go/Nexus version; giữ credential an toàn, tách quyền read và publish.
- Publish Go hosted bằng module ZIP đúng cấu trúc `module@version/` qua REST API; consumer tải qua group bằng Go CLI tiêu chuẩn.
- Kiểm thử từ module cache sạch, lưu Git tag/commit, checksum archive và CI evidence để bảo đảm truy vết và tái lập.

## Tài liệu tham khảo

- [Sonatype — Go Repositories](https://help.sonatype.com/en/go-repositories.html)
- [Sonatype — Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html)
- [Sonatype — Configure Go with Nexus](https://help.sonatype.com/en/configure-go-with-nexus.html)
- [Sonatype — Go CLI Usage](https://help.sonatype.com/en/go-cli-usage.html)
- [The Go Programming Language — Go Modules Reference](https://go.dev/ref/mod)
