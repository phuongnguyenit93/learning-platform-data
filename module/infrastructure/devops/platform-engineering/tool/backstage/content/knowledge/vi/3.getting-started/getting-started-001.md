# Kiểm tra yêu cầu phiên bản Node.js, Yarn và hệ điều hành trước khi khởi tạo Backstage

## 1. Mục tiêu và phạm vi

Trước khi tạo cổng thông tin lập trình viên bằng **Backstage**, cần xác nhận máy phát triển sử dụng đúng **hệ điều hành**, **Node.js** và **Yarn**. Ba thành phần này quyết định liệu lệnh khởi tạo ứng dụng, cài dependencies, build frontend/backend và chạy plugin có hoạt động ổn định hay không.

Bài học thuộc chương **Khởi tạo** của module `DEVOPS_BACKSTAGE`. Khi hoàn thành, bạn có thể:

1. Xác định mức phiên bản Node.js và Yarn tương thích với bản Backstage định dùng.
2. Kiểm tra Linux, macOS và Windows qua Windows Subsystem for Linux (WSL) bằng các lệnh thực tế.
3. Phân biệt phiên bản Node/Yarn trên máy với yêu cầu của **repository Backstage cụ thể**.
4. Chuẩn bị môi trường phù hợp để sau đó xây dựng Software Catalog, quản lý owner, Software Templates, TechDocs, phát triển plugin và tích hợp DevOps.
5. Chẩn đoán những lỗi thường gặp trước khi chạy `npx @backstage/create-app@latest` hoặc `yarn install`.

**Nguyên tắc:** luôn xác nhận yêu cầu từ bản Backstage đang dùng và từ `package.json` trong repository. Những số phiên bản trong bài phản ánh tài liệu chính thức tại thời điểm biên soạn (30/11/2026); khi nâng cấp Backstage, cần kiểm tra lại [chính sách hỗ trợ phiên bản](https://backstage.io/docs/overview/versioning-policy/).

## 2. Yêu cầu phiên bản cần biết

### 2.1. Ma trận cho bản Backstage hiện hành

Tại Backstage **v1.57.0**, hai dòng Node.js được hỗ trợ là **24** và **26**. Release notes công bố dải phiên bản trong `engines.node` của ứng dụng mới:

```json
{
  "engines": {
    "node": "^24.15.0 || ^26.13.0"
  }
}
```

| Hạng mục | Yêu cầu hoặc khuyến nghị cho ví dụ bài học | Kiểm tra nhanh |
| --- | --- | --- |
| Node.js | **24.15.0 trở lên trong dòng 24**, hoặc **26.13.0 trở lên trong dòng 26** | `node --version` |
| npm | Được cài cùng Node.js; dùng để chạy `npx` hoặc cài Corepack khi cần | `npm --version` |
| Yarn | Hướng dẫn cài Backstage hiện sử dụng **Yarn 4.4.1**; dự án cụ thể có thể khóa bản khác | `yarn --version` |
| Hệ điều hành | Môi trường kiểu Unix: **Linux**, **macOS**, hoặc **Linux trong WSL trên Windows** | `uname -s` |
| Công cụ biên dịch | GNU-like toolchain, có `make`, trình biên dịch C/C++ và các gói cần thiết | `make --version`, `cc --version` |
| Tài nguyên tối thiểu cho bản demo standalone | Khoảng **6 GB RAM** và **20 GB dung lượng trống**; nhiều plugin cần thêm | Kiểm tra theo OS |
| Công cụ khác | Git; `curl` hoặc `wget`; Docker khi sử dụng workflow có container | `git --version`, `docker --version` |

Nguồn: [Standalone Installation](https://backstage.io/docs/getting-started/), [Backstage v1.57.0 release notes](https://backstage.io/docs/releases/v1.57.0/) và [Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/).

**Đọc đúng cú pháp phiên bản:**

- `^24.15.0` nhận các bản tương thích trong dòng `24.x` từ `24.15.0` trở lên, nhưng không nhận `25.x`.
- `^26.13.0` nhận các bản từ `26.13.0` trở lên trong dòng `26.x`, nhưng không nhận `27.x`.
- Dấu `||` nghĩa là **một trong hai** dải hợp lệ. Ví dụ `v24.15.0` và `v26.13.0` hợp lệ; `v22.x`, `v24.14.0` hoặc `v25.x` không đạt yêu cầu của bản ứng dụng nói trên.
- Các bản Backstage cũ có thể có `engines.node` khác. Đừng tự nâng hoặc hạ Node trên một repository đang hoạt động trước khi đọc ràng buộc của chính repository đó.

Node.js cung cấp runtime cho backend, các lệnh CLI và công cụ build frontend. Yarn là trình quản lý dependencies và workspaces. Việc Node.js được hỗ trợ **không** đồng nghĩa mọi package/plugin ngoài hệ sinh thái Backstage đã tương thích với nó; cần kiểm tra thêm dependency khi phát triển hoặc nâng cấp plugin.

### 2.2. Vì sao không chỉ cài “bản mới nhất”?

Backstage có chính sách hỗ trợ các dòng Node.js LTS gần nhất và công bố mức **minor/patch tối thiểu** khi các dependencies yêu cầu. Dòng có số lớn hơn chưa chắc được hỗ trợ ngay, còn dòng đã ngừng hỗ trợ có thể vẫn chạy một số lệnh nhưng lỗi ở bước cài hoặc build.

Yarn cũng có các thế hệ khác nhau:

- **Yarn Classic (1.x)** không phải phiên bản Yarn 4 mà hướng dẫn tạo Backstage mới sử dụng.
- **Yarn 4.x** thường được khóa theo dự án qua trường `packageManager` trong `package.json` và được kích hoạt bởi Corepack.
- `yarn --version` chạy ở **ngoài** repository có thể cho kết quả khác với khi chạy **bên trong** repository có `packageManager`.

Vì vậy, cần kiểm tra **môi trường chạy thực tế**, không chỉ đọc một dòng version từ tài liệu.

## 3. Kiểm tra hệ điều hành trước khi cài Node/Yarn

### 3.1. Linux

Mở terminal trong Linux (Ubuntu, Debian hoặc distro phù hợp) và chạy:

```bash
uname -s
uname -m
cat /etc/os-release
uname -r
```

Kết quả `uname -s` thường là `Linux`. `uname -m` cho biết kiến trúc CPU (chẳng hạn `x86_64` hoặc `aarch64`); thông tin này hữu ích khi chọn bản Node.js và binary của các dependencies.

Để kiểm tra công cụ build và tiện ích mạng:

```bash
command -v git
command -v curl || command -v wget
command -v make
command -v cc
git --version
make --version
```

Nếu thiếu `make`, trình biên dịch hoặc headers trong Ubuntu/Debian, có thể cài theo chính sách của máy:

```bash
sudo apt update
sudo apt install -y build-essential git curl
```

Lệnh cài gói thay đổi hệ thống và chỉ cần chạy khi có quyền, mạng và đúng họ distro. Với Fedora, RHEL, Alpine hoặc distro khác, sử dụng trình quản lý gói và bộ công cụ biên dịch tương ứng; không sao chép lệnh `apt` sang hệ thống không có `apt`.

### 3.2. macOS

Trong Terminal, dùng:

```bash
uname -s
uname -m
sw_vers -productVersion
xcode-select -p
git --version
```

`uname -s` cho kết quả `Darwin` trên macOS. `uname -m` phân biệt kiến trúc `arm64` (Apple Silicon) và `x86_64` (Intel). `xcode-select -p` giúp kiểm tra Command Line Tools đã có hay chưa.

Nếu máy chưa có công cụ biên dịch:

```bash
xcode-select --install
```

Sau khi cài, mở một terminal mới và kiểm tra lại `xcode-select -p`, `make --version` và `cc --version`. Không cần cài toàn bộ Xcode IDE cho mọi tình huống; Command Line Tools thường cung cấp các công cụ build cần thiết.

### 3.3. Windows: kiểm tra WSL trước

Hướng dẫn Backstage chính thức yêu cầu môi trường dạng Unix; trên Windows, lựa chọn phù hợp là **Windows Subsystem for Linux**. Đừng coi kết quả `node --version` ở **PowerShell của Windows** là bằng chứng rằng Node trong **WSL** cũng đã sẵn sàng: đây là hai môi trường có cài đặt và đường dẫn riêng.

Trong **PowerShell của Windows**, kiểm tra:

```powershell
wsl --status
wsl --list --verbose
```

Lệnh thứ hai hiển thị distro được cài và cột `VERSION`. Nên sử dụng **WSL 2** cho môi trường phát triển hiện đại. Nếu chưa cài WSL, thực hiện theo [hướng dẫn cài WSL của Microsoft](https://learn.microsoft.com/windows/wsl/install) trong PowerShell có quyền phù hợp, rồi khởi chạy distro Linux.

Trong **terminal Linux của WSL** (ví dụ Ubuntu), kiểm tra tiếp:

```bash
uname -s
uname -r
cat /etc/os-release
command -v node
node --version
```

Ví dụ, `uname -s` trả `Linux` và `uname -r` có thể chứa `microsoft-standard-WSL2`. Bạn sẽ thực hiện các lệnh cài đặt Node.js, Yarn và Backstage **trong terminal WSL**. Nên lưu workspace tại filesystem Linux, như `~/projects/backstage-portal`, để giảm vấn đề về hiệu năng và đường dẫn khi chạy công cụ Node trong WSL.

### 3.4. Bộ nhớ và dung lượng

Bản demo standalone trong hướng dẫn chính thức cần ít nhất khoảng 6 GB RAM và 20 GB dung lượng trống. Để kiểm tra:

| Hệ điều hành | Lệnh ví dụ | Cách diễn giải |
| --- | --- | --- |
| Linux/WSL | `free -h` và `df -h .` | Xem RAM khả dụng và dung lượng filesystem chứa project |
| macOS | `sysctl -n hw.memsize` và `df -h .` | RAM trả về theo byte; `df` cho biết dung lượng đĩa |
| Windows host | Xem Task Manager và File Explorer; trong WSL vẫn chạy `free -h`, `df -h .` | Giới hạn tài nguyên WSL có thể khác tài nguyên host |

Con số này là **ngưỡng tham khảo để học và chạy demo**, không phải cấu hình sizing production. Khi xây portal có nhiều plugin, Catalog backend, database, TechDocs và integrations, cần dự trù tài nguyên lớn hơn.

## 4. Kiểm tra Node.js và npm

### 4.1. Xác định bản Node đang được terminal sử dụng

Trong Linux, macOS hoặc WSL:

```bash
node --version
npm --version
command -v node
command -v npm
node -p 'process.platform + "/" + process.arch'
```

Ví dụ kết quả:

```text
$ node --version
v24.15.0
$ npm --version
11.x.x
$ command -v node
/home/dev/.nvm/versions/node/v24.15.0/bin/node
$ node -p 'process.platform + "/" + process.arch'
linux/x64
```

Đây là **kết quả minh họa**, không phải kết quả đo trên máy người học. Phiên bản npm không nhất thiết có cùng số major với Node. Điều cần đối chiếu là `node --version` với `engines.node`.

Nếu `node: command not found` hoặc `node is not recognized`, Node chưa được cài hoặc terminal không tìm thấy executable trong PATH. Nếu `command -v node` trỏ đến bản cũ, có thể trình quản lý phiên bản chưa được kích hoạt hoặc PATH đang ưu tiên một bản Node khác.

### 4.2. Dùng trình quản lý phiên bản Node

Backstage khuyến nghị **nvm** trên môi trường Unix. Sau khi cài nvm theo [dự án nvm chính thức](https://github.com/nvm-sh/nvm), có thể cài và chuyển sang dòng Node 24:

```bash
nvm install 24
nvm use 24
node --version
```

Hoặc, nếu cần dòng Node 26:

```bash
nvm install 26
nvm use 26
node --version
```

Lệnh `nvm install 24` thường lấy bản mới nhất của dòng 24 ở thời điểm thực thi; vẫn phải kiểm tra phiên bản thực tế có đạt **24.15.0** hay không. Tương tự với dòng 26 và mức tối thiểu **26.13.0**. Đối với repository đã có `.nvmrc`, ưu tiên kiểm tra và sử dụng cấu hình của repository nếu tương thích với `engines.node`.

**Lưu ý với Windows:** các lệnh nvm phía trên dành cho Linux/macOS/WSL; `nvm-windows` là công cụ khác, không đồng nhất với `nvm-sh/nvm`.

### 4.3. Kiểm tra yêu cầu của repository hiện có

Trong **thư mục gốc** repository Backstage, xem trường `engines` (ví dụ):

```bash
node -p 'JSON.stringify(require("./package.json").engines ?? {}, null, 2)'
```

Nếu trả về:

```json
{
  "node": "^24.15.0 || ^26.13.0"
}
```

thì terminal phải chạy một trong các dải phù hợp. Nếu app cũ quy định dải khác, giữ ràng buộc theo repository và xem kế hoạch nâng cấp trước khi đổi. Không tự sửa `engines.node` chỉ để vượt kiểm tra tương thích: thay đổi text không khiến dependencies tương thích hơn.

## 5. Kiểm tra Yarn và Corepack

### 5.1. Vai trò của Corepack

**Corepack** giúp dự án chỉ định phiên bản package manager để các thành viên và CI dùng cùng Yarn. Node.js 24 có thể cung cấp Corepack tùy cách phân phối; từ **Node.js 25**, bản phát hành Node.js chính thức **không còn đóng gói Corepack**, vì vậy với Node 26 thường cần cài Corepack riêng.

Kiểm tra trước:

```bash
corepack --version
yarn --version
command -v corepack
command -v yarn
```

Nếu `corepack: command not found`, làm theo [tài liệu cài đặt của Yarn](https://yarnpkg.com/getting-started/install):

```bash
npm install -g corepack
corepack enable
```

Nếu Corepack có sẵn nhưng lệnh `yarn` chưa hoạt động, thường chỉ cần:

```bash
corepack enable
```

Việc cài Corepack có thể cần quyền ghi thư mục package toàn cục hoặc cấu hình npm phù hợp. Trong môi trường công ty, dùng cách cài đã được quản trị viên phê duyệt.

### 5.2. Kiểm tra phiên bản Yarn được khóa trong project

Với một repository Backstage có sẵn, trước hết kiểm tra `packageManager`:

```bash
node -p 'require("./package.json").packageManager ?? "(không khai báo)"'
yarn --version
```

Một cấu hình thường gặp:

```json
{
  "packageManager": "yarn@4.4.1"
}
```

`packageManager` cho Corepack biết phiên bản Yarn cần dùng **trong repository**. Không nên tự chạy `yarn set version stable` hoặc cài Yarn 1 global để “sửa” một dự án đã khóa Yarn 4, vì thao tác đó có thể đổi phiên bản và làm sai sự nhất quán với lockfile.

**Nếu đang khởi tạo một dự án Backstage mới** và muốn chọn phiên bản như hướng dẫn hiện hành, sau khi `corepack enable` và đứng ở **thư mục gốc dự án**, có thể chạy:

```bash
yarn set version 4.4.1
yarn --version
```

Lệnh `yarn set version` **có thay đổi cấu hình dự án**, thường là `packageManager` và đôi khi các tệp Yarn liên quan; chỉ dùng khi được phép thiết lập hoặc nâng cấp package manager. Với project hiện có, ưu tiên phiên bản đã khóa.

### 5.3. Hiểu khác biệt giữa Yarn trong và ngoài project

Xét một máy có lệnh `yarn` ở PATH, nhưng:

- Chạy `yarn --version` trong `~/` cho `1.22.x`.
- Chạy trong repository có `"packageManager": "yarn@4.4.1"` cho `4.4.1` khi Corepack được cấu hình đúng.

Điều này có thể xảy ra do Corepack chọn Yarn theo project hoặc do các executable khác nhau trong PATH. Vì thế, kết quả cần lưu vào biên bản kiểm tra là **`yarn --version` chạy tại đúng project root**, kèm `packageManager`.

## 6. Quy trình kiểm tra tổng hợp trước khi tạo Backstage

Thực hiện tuần tự trong terminal Linux/macOS/WSL. Các lệnh phía dưới chủ yếu dùng để quan sát, **chưa tạo Backstage app**:

```bash
# (1) Hệ điều hành, kiến trúc
uname -s
uname -m

# (2) Node.js và npm đang hoạt động
node --version
npm --version
command -v node

# (3) Package manager
corepack --version
yarn --version
command -v yarn

# (4) Công cụ phục vụ build và lấy mã nguồn
git --version
make --version
cc --version
command -v curl || command -v wget

# (5) Dung lượng còn trống tại thư mục định tạo app
df -h .
```

Nếu đang kiểm tra **repository đã tồn tại**, chạy thêm ở project root:

```bash
node -p 'JSON.stringify(require("./package.json").engines ?? {}, null, 2)'
node -p 'require("./package.json").packageManager ?? "(không khai báo)"'
yarn --version
```

Một số lệnh có thể báo lỗi khi công cụ chưa được cài: đây là tín hiệu cần xử lý, không phải lý do bỏ qua kiểm tra. Ở một số cấu hình, Corepack có thể tải Yarn lần đầu khi gọi `yarn --version`, vì vậy cần có kết nối mạng và quyền ghi cache phù hợp.

### Bảng ghi nhận kết quả mẫu

| Tiêu chí | Ví dụ ghi nhận | Đánh giá |
| --- | --- | --- |
| OS | Ubuntu trong WSL 2, `uname -s=Linux` | Đạt nền tảng hỗ trợ |
| Node.js | `v24.15.0`, dùng nvm trong WSL | Đạt theo Backstage v1.57.0 |
| npm | `npm --version` chạy bình thường | Sẵn sàng chạy công cụ CLI |
| Yarn tại project root | `4.4.1` và `packageManager=yarn@4.4.1` | Khớp phiên bản dự án |
| Build tools | `git`, `make`, `cc` có thể chạy | Sẵn sàng cho các dependency native |
| Tài nguyên | Có ≥6 GB RAM và ≥20 GB trống cho demo | Đạt ngưỡng học tập |

Đây chỉ là **biên bản ví dụ**, không chứng nhận máy người học đã đạt. Khi xây portal nội bộ thật, cần ghi nhận thêm chính sách truy cập Git, mạng/proxy, credential, Docker, hệ quản trị database và phân quyền cho tích hợp plugin.

## 7. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| `node: command not found` | Chưa cài Node hoặc PATH không có binary | Kiểm tra `command -v node`; kích hoạt nvm, mở lại terminal |
| Node `22.x` hoặc `24.14.x` bị từ chối khi tạo app v1.57.0 | Không nằm trong `^24.15.0 || ^26.13.0` | Cài bản Node thuộc dải hỗ trợ; chạy lại `node --version` |
| PowerShell có Node nhưng Ubuntu/WSL báo thiếu | Node được cài ở Windows host | Cài và kiểm tra Node riêng trong distro WSL |
| `corepack: command not found` trên Node 26 | Node 26 không đóng gói Corepack theo mặc định | `npm install -g corepack` rồi `corepack enable` |
| `yarn --version` cho `1.22.x` ở project đòi Yarn 4 | Yarn Classic đang được ưu tiên hoặc Corepack chưa kích hoạt | Xem `command -v yarn`, `packageManager`; khôi phục Corepack và kiểm tra trong project |
| `yarn install` lỗi bất thường sau đổi Yarn | Phiên bản Yarn khác lockfile và cấu hình đã khóa | Dùng đúng `packageManager`; không đổi version tùy tiện |
| Cài dependency native lỗi `make` hoặc compiler | Thiếu bộ công cụ build | Cài `build-essential` trên Debian/Ubuntu hoặc Xcode Command Line Tools trên macOS |
| Build chậm hoặc lỗi I/O trên WSL | Source đặt trên filesystem Windows (`/mnt/c/...`) | Cân nhắc chuyển workspace sang thư mục `~/...` của Linux |
| Chạy tạo app rồi lỗi thiếu RAM/dung lượng | Tài nguyên thực tế thấp hơn nhu cầu demo | Dùng `free -h`, `df -h .`; giải phóng hoặc tăng tài nguyên |

Không phải mọi lỗi `yarn install` đều do phiên bản: lỗi proxy, chứng chỉ TLS, registry, DNS hoặc quyền truy cập package cũng rất phổ biến trong môi trường doanh nghiệp. Sau khi xác nhận Node/Yarn/OS hợp lệ, mới chuyển sang kiểm tra kết nối và cấu hình dependency.

## 8. Ví dụ áp dụng cho DEVOPS_BACKSTAGE

Nhóm platform muốn khởi tạo `developer-portal` để tập hợp Software Catalog, owner metadata, Software Templates, TechDocs và các plugin DevOps. Trước khi tạo repository:

1. Một thành viên dùng Windows mở Ubuntu trong WSL 2; thành viên dùng macOS mở Terminal. Hai người cùng ghi `uname -s`, kiến trúc máy và phiên bản toolchain.
2. Cả hai chọn Node `24.x` với bản tối thiểu `24.15.0` theo yêu cầu ứng dụng Backstage v1.57.0 và kiểm tra `node --version`.
3. Nhóm xác nhận Yarn `4.4.1` trên project mới, khóa `packageManager` để CI và các developer không vô tình dùng Yarn 1 hoặc một bản Yarn khác.
4. Đội tạo portal bằng CLI rồi thêm metadata Catalog, Templates, TechDocs và tích hợp plugin theo các phần tiếp theo. CI và Docker image được cấu hình cùng dải Node hợp lệ.
5. Khi nâng cấp Backstage trong tương lai, nhóm xem release notes, `engines.node` và `packageManager` của repository, rồi cập nhật máy phát triển/CI/runtime theo cùng kế hoạch.

Nhờ kiểm tra ban đầu, các lỗi phiên bản được phát hiện trước khi nhóm phải gỡ lỗi plugin, API backend, pipeline TechDocs hay tích hợp Kubernetes. Đây là bước **chuẩn bị môi trường**, chưa phải bước cấu hình danh tính, phân quyền hay triển khai portal an toàn.

## 9. Bài tập tự kiểm tra

**Tình huống A:** máy Linux có Node `v24.14.0`, Yarn `4.4.1`, Git và công cụ build đầy đủ. Mục tiêu là tạo app Backstage v1.57.0.

- Phiên bản nào cần thay đổi trước?
- Bạn chạy lệnh gì để xác nhận sau khi chuyển phiên bản?

**Tình huống B:** trong PowerShell, `node -v` là `v26.13.0`, nhưng trong Ubuntu/WSL, `node: command not found`.

- Có thể tiếp tục tạo Backstage trong terminal Ubuntu ngay không?
- Node phải được cài và xác minh tại môi trường nào?

**Tình huống C:** `package.json` của repository ghi `"packageManager": "yarn@4.4.1"`, nhưng `yarn --version` tại root trả `1.22.22`.

- Cấu hình nào cần được kiểm tra?
- Tại sao không nên chạy `yarn set version stable` ngay để khắc phục?

**Đáp án gợi ý:** A cần nâng Node lên ≥24.15.0 trong dòng 24 hoặc ≥26.13.0 trong dòng 26 và xác nhận bằng `node --version`. B phải cài Node trong WSL vì Node trên host Windows không đủ. C cần xem PATH/Corepack và `packageManager`, sau đó dùng Yarn mà repository khóa; lệnh `stable` có thể làm thay đổi phiên bản và cấu hình dự án.

## Tài liệu chính thức

- [Backstage – Standalone Installation / Prerequisites](https://backstage.io/docs/getting-started/)
- [Backstage – Release and Versioning Policy](https://backstage.io/docs/overview/versioning-policy/)
- [Backstage v1.57.0 – Supported Node.js versions](https://backstage.io/docs/releases/v1.57.0/)
- [Yarn – Installation và Corepack](https://yarnpkg.com/getting-started/install)
- [Yarn – Corepack](https://yarnpkg.com/corepack)
- [Node.js v25.0.0 – Thay đổi đóng gói Corepack](https://nodejs.org/en/blog/release/v25.0.0)
- [Microsoft – Install WSL](https://learn.microsoft.com/windows/wsl/install)
- [nvm-sh – Node Version Manager](https://github.com/nvm-sh/nvm)
