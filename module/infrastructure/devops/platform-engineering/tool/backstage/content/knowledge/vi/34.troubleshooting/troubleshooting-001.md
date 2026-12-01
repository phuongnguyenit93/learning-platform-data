# Chẩn đoán lỗi cài dependency, phiên bản Node.js hoặc Yarn không phù hợp

## 1. Mục tiêu và phạm vi

Backstage thường được tổ chức dưới dạng monorepo gồm frontend, backend, plugin và package dùng chung. Các workspace chia sẻ một dependency graph và một lockfile ở thư mục gốc. Vì vậy, lỗi cài dependency có thể xuất hiện ở một package nhưng nguyên nhân nằm ở phiên bản Node.js, Yarn, cấu hình workspace hoặc lockfile của toàn repository.

Bài học này thuộc module **DEVOPS_BACKSTAGE**. Module hướng dẫn xây dựng cổng thông tin lập trình viên bằng Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

Sau bài học, bạn có thể:

- Thu thập thông tin Node.js, Yarn, Corepack và cấu hình package manager của repository.
- Xác định phiên bản runtime mà dự án Backstage yêu cầu.
- Phân biệt Yarn Classic và Yarn Berry dựa trên cấu hình thực tế.
- Chẩn đoán lỗi engines, peer dependency, workspace và lockfile.
- Phân biệt lỗi registry/proxy/TLS với lỗi dependency resolution.
- Xử lý lỗi native module và script build.
- Khôi phục cài đặt có kiểm soát mà không làm lệch lockfile.
- Xác minh dependency graph và chạy lại kiểm tra Backstage sau khi sửa.

Mục tiêu là đưa môi trường về trạng thái tái lập được theo cấu hình repository. Không có một phiên bản Node.js hoặc Yarn cố định phù hợp với mọi bản Backstage; phiên bản đúng là phiên bản được dự án và release Backstage đang dùng yêu cầu.

## 2. Bắt đầu bằng evidence, chưa thay đổi dependency

Khi yarn install thất bại, lưu lại:
- Lệnh chính xác đã chạy và thư mục hiện tại.
- Phiên bản Node.js, Yarn và Corepack.
- Toàn bộ lỗi đầu tiên xuất hiện, không chỉ 10 dòng cuối.
- Tên package, workspace và dependency đang được nhắc tới.
- Thời điểm lỗi và việc lỗi có tái hiện trên máy khác hoặc CI hay không.

Chạy các lệnh sau từ thư mục gốc repository Backstage.

### 2.1. Kiểm tra runtime

Trên Windows PowerShell:

~~~powershell
node --version
yarn --version
corepack --version
Get-Command node, yarn, corepack -All
where.exe node
where.exe yarn
~~~

Trên macOS/Linux:

~~~bash
node --version
yarn --version
corepack --version
command -v node
command -v yarn
command -v corepack
~~~

Nếu corepack không có trong PATH, ghi nhận điều đó; không cài một Yarn toàn cục ngẫu nhiên trước khi kiểm tra cấu hình repository.

### 2.2. Kiểm tra cấu hình ở thư mục gốc

Xác định repository có những file nào:
- package.json
- yarn.lock
- packageManager trong package.json
- .yarnrc.yml hoặc .yarnrc
- .yarn/releases/
- .nvmrc, .node-version, .tool-versions hoặc cấu hình Volta nếu có.

Trên PowerShell:

~~~powershell
Get-Content package.json -TotalCount 100
if (Test-Path .yarnrc.yml) { Get-Content .yarnrc.yml }
if (Test-Path .nvmrc) { Get-Content .nvmrc }
if (Test-Path .node-version) { Get-Content .node-version }
~~~

Trên macOS/Linux:

~~~bash
sed -n '1,100p' package.json
test -f .yarnrc.yml && cat .yarnrc.yml
test -f .nvmrc && cat .nvmrc
test -f .node-version && cat .node-version
~~~

Đừng chỉ xem packages/app/package.json. Với Yarn workspace, cấu hình package manager và lockfile thường được quản lý tại root.

### 2.3. Tạo bảng evidence

| Thuộc tính | Nguồn cần xem | Điều cần xác minh |
|---|---|---|
| Node.js | engines.node, .nvmrc, .node-version, Volta | Runtime đang dùng có nằm trong dải hỗ trợ? |
| Yarn | packageManager, .yarnrc.yml, .yarn/releases | Dự án yêu cầu Classic hay Berry, phiên bản nào? |
| Lockfile | yarn.lock tại root | Lockfile có đúng với package manager? |
| Workspace | workspaces trong root package.json | Lệnh có chạy từ đúng root không? |
| Node linker | nodeLinker trong .yarnrc.yml | node_modules hay Plug'n'Play? |
| Backstage packages | @backstage/* trong workspace manifests | Các package có cùng release line tương thích? |

Chụp lại evidence trước khi chỉnh sửa để có thể so sánh sau khi khắc phục.

## 3. Chọn đúng phiên bản Node.js

### 3.1. Đọc engines.node

Mở package.json ở root và tìm:

~~~json
{
  "engines": {
    "node": ">=20.0.0 <23"
  }
}
~~~

Đây chỉ là ví dụ minh họa. Dải phiên bản thực tế phải lấy từ repository và tài liệu của release Backstage đang dùng.

Nếu Node hiện tại nằm ngoài dải này, có thể gặp:
- The engine "node" is incompatible with this module.
- Unsupported engine.
- Native module không có binary tương ứng.
- Build hoặc test lỗi do API runtime khác nhau.

Không tự nới engines.node chỉ để cài dependency thành công. Dải engines thể hiện runtime mà project đã chọn để hỗ trợ; sửa nó không làm code tự tương thích.

### 3.2. Đối chiếu với Backstage release

Backstage thay đổi yêu cầu Node theo thời gian. Hãy kiểm tra:
1. Phiên bản package @backstage/* đang sử dụng.
2. engines.node ở root và các package có ràng buộc riêng.
3. Hướng dẫn nâng cấp của Backstage cho release đó.
4. Phiên bản Node được CI và production sử dụng.

Ưu tiên phiên bản LTS còn được hỗ trợ và thỏa mãn yêu cầu của release. Tránh chọn Node Current mới nhất chỉ vì nó mới hơn.

### 3.3. Kiểm tra nhiều bản Node trong PATH

Máy có thể cài nhiều Node qua nvm, fnm, Volta, asdf hoặc installer. Terminal, IDE và CI có thể gọi các binary khác nhau.

Trên Windows:

~~~powershell
Get-Command node -All | Format-Table Source, Version
where.exe node
node -p "process.execPath"
~~~

Trên macOS/Linux:

~~~bash
type -a node
which -a node
node -p "process.execPath"
~~~

Nếu đường dẫn Node không đúng bản mà bạn vừa chọn, sửa PATH hoặc chọn lại phiên bản bằng version manager của nhóm. Mở terminal mới sau khi thay đổi PATH để tránh dùng process environment cũ.

### 3.4. Chọn phiên bản theo file pin của dự án

Nếu repository có .nvmrc, có thể dùng:

~~~bash
nvm use
~~~

Nếu nhóm dùng Volta, xem phần volta trong package.json và chạy đúng toolchain đã pin. Với fnm/asdf, dùng lệnh tương ứng theo cấu hình repository. Không tạo file pin mới hoặc thay version pin nếu chưa có quyết định nâng cấp runtime.

## 4. Chọn đúng Yarn và Corepack

### 4.1. packageManager là tín hiệu quan trọng

Ví dụ:

~~~json
{
  "packageManager": "yarn@4.5.1"
}
~~~

Dòng này yêu cầu Yarn 4.5.1. Phiên bản chỉ là ví dụ; dùng chính giá trị trong repository.

Nếu packageManager vắng mặt, kiểm tra .yarnrc.yml, .yarn/releases và lockfile để xác định Yarn mà repository đang dùng. Không suy luận chỉ từ việc máy hiện cài Yarn 1 hay Yarn 4.

### 4.2. Nhận diện Yarn Classic và Berry

| Dấu hiệu | Yarn Classic (v1) | Yarn Berry (v2 trở lên) |
|---|---|---|
| Lockfile header | # yarn lockfile v1 | Thường có __metadata |
| Cấu hình | Thường dùng .yarnrc | Thường dùng .yarnrc.yml |
| Cài bất biến | --frozen-lockfile | --immutable |
| Workspace list | Lệnh và output kiểu Classic | yarn workspaces list |
| Cache/linker | Thường tạo node_modules | Có thể dùng node_modules hoặc PnP |

Dấu hiệu trên giúp định hướng; luôn đối chiếu packageManager và cấu hình chính thức của repository.

### 4.3. Corepack

Corepack có thể chọn đúng package manager dựa trên packageManager. Nếu repository yêu cầu Corepack và máy có hỗ trợ, bật shim:

~~~bash
corepack enable
~~~

Sau đó mở terminal mới và kiểm tra:

~~~bash
yarn --version
~~~

Kết quả cần trùng với phiên bản Yarn mà repository khai báo. Nếu máy không có Corepack hoặc shim không được quản lý bởi Node distribution đang dùng, làm theo hướng dẫn cài package manager được nhóm quy định. Không cài một Yarn global khác rồi trộn với Corepack.

### 4.4. Không đổi packageManager để né lỗi

Không chạy lệnh cập nhật Yarn hoặc sửa packageManager chỉ để làm yarn install qua được. Đổi package manager có thể thay lockfile, linker, script và dependency resolution. Đây là thay đổi toolchain cần được review như một thay đổi mã nguồn.

## 5. Chạy install theo đúng lockfile

Chỉ chạy lệnh install sau khi đã xác định đúng root, Node và Yarn.

Với Yarn Classic:

~~~bash
yarn install --frozen-lockfile
~~~

Với Yarn Berry:

~~~bash
yarn install --immutable
~~~

Hai lệnh này yêu cầu dependency graph khớp lockfile đã commit. Nếu install muốn thay đổi lockfile, dừng lại và tìm nguyên nhân thay vì chấp nhận thay đổi tự động.

### 5.1. Chạy từ workspace root

Backstage monorepo thường có một lockfile root. Chạy install từ packages/app hoặc packages/backend có thể dẫn tới hành vi không như mong đợi.

Chuyển về thư mục chứa root package.json và yarn.lock, rồi chạy install. Không tạo lockfile riêng trong từng package nếu repository không thiết kế như vậy.

### 5.2. Không trộn package managers

Tránh dùng luân phiên:
- npm install
- pnpm install
- yarn install

trên cùng một workspace nếu repository đã chọn Yarn. Mỗi package manager có cách giải dependency và lockfile riêng. Việc trộn có thể tạo package-lock.json, pnpm-lock.yaml, thay đổi node_modules và khiến CI không tái lập được.

### 5.3. Không xóa lockfile để chữa cháy

yarn.lock là bản ghi chính xác của dependency graph. Xóa nó có thể kéo về phiên bản transitive mới và tạo một tập lỗi khác. Chỉ cập nhật lockfile khi có thay đổi dependency có chủ đích, được review và kiểm thử.

## 6. Lỗi Node engine hoặc runtime không phù hợp

### Triệu chứng

- The engine "node" is incompatible.
- Unsupported engine.
- Package yêu cầu Node mới hơn hoặc cũ hơn.
- Script build lỗi ở API runtime hoặc syntax không hỗ trợ.

### Chẩn đoán

1. Lấy phiên bản thực từ node --version.
2. Lấy đường dẫn thực từ node -p "process.execPath".
3. Đọc engines.node trong root và package gây lỗi.
4. Đối chiếu file version pin và CI.
5. Xác định terminal/IDE có dùng cùng Node hay không.

### Cách xử lý

- Chuyển sang Node version được repository pin hoặc nằm trong dải hỗ trợ.
- Mở terminal mới, kiểm tra lại node --version và process.execPath.
- Chạy install bất biến theo đúng Yarn.
- Chạy lại build/test của workspace bị ảnh hưởng.

Không dùng --ignore-engines như cách sửa mặc định. Bỏ qua engine check chỉ che cảnh báo; native module hoặc code vẫn có thể không chạy trên runtime đó.

## 7. Lỗi Yarn version hoặc Corepack

### Triệu chứng

- This project is configured to use ...
- Required package manager ...
- The project requires Yarn ...
- yarn --version khác packageManager.
- corepack gọi một Yarn khác với bản mong muốn.

### Chẩn đoán

Kiểm tra:

~~~bash
node --version
corepack --version
yarn --version
~~~

Sau đó xem packageManager và .yarnrc.yml. Nếu có yarnPath, xác minh file trong .yarn/releases tồn tại và đúng với repository.

### Cách xử lý

- Dùng Corepack hoặc cơ chế toolchain mà repository quy định.
- Đảm bảo packageManager trùng phiên bản được nhóm pin.
- Nếu yarnPath được cấu hình, giữ file release tương ứng trong repository.
- Mở terminal mới sau khi thay đổi shim/PATH.
- Chạy lại install bất biến.

Nếu Yarn shim cũ vẫn đứng trước Corepack trong PATH, xác định binary bằng where.exe yarn hoặc which -a yarn và sửa PATH. Đừng thay lockfile để xử lý lỗi PATH.

## 8. Lỗi peer dependency và dependency conflict

### Triệu chứng

- YN0002 hoặc thông báo peer dependency không được cung cấp.
- YN0060 hoặc peer dependency không tương thích.
- ERESOLVE unable to resolve dependency tree khi công cụ npm bị dùng nhầm.
- Build báo hai package yêu cầu các phiên bản React, TypeScript hoặc thư viện chung khác nhau.

### Chẩn đoán

Với Yarn Berry, dùng:

~~~bash
yarn explain peer-requirements
~~~

Tìm package được yêu cầu bởi workspace nào:

~~~bash
yarn why <package-name>
~~~

Với Backstage, kiểm tra các package @backstage/* có đang theo cùng release line hay không. Một plugin mới hơn có thể kéo peer requirement không tương thích với core packages cũ.

### Cách xử lý

1. Xác định package khai báo peer dependency.
2. Xác định workspace đang cung cấp package đó.
3. Kiểm tra phiên bản package và dải peer dependency.
4. Dùng phiên bản tương thích với release Backstage hiện tại.
5. Cập nhật manifest và lockfile có chủ đích.
6. Chạy lại yarn install và build package liên quan.

Không dùng --legacy-peer-deps, --force hoặc resolutions rộng chỉ để làm biến mất cảnh báo. Các cách đó có thể cài được nhưng tạo runtime graph không được hỗ trợ. Nếu phải dùng resolutions, giới hạn đúng package, ghi lý do và có test chứng minh tương thích.

## 9. Lỗi phiên bản các package Backstage không đồng bộ

Backstage có nhiều package @backstage/* được phát hành theo các release line. Việc tự nâng một plugin hoặc package core mà bỏ qua các package liên quan có thể gây lỗi type, peer dependency hoặc runtime API.

### Kiểm tra

Chạy từ root:

~~~bash
yarn backstage-cli versions:check
~~~

Đọc danh sách package bị lệch và xác định chúng thuộc workspace nào. Kiểm tra package.json của root, packages/app, packages/backend và plugin liên quan.

### Khắc phục

- Dùng bộ package tương thích với release Backstage của repository.
- Theo dõi hướng dẫn nâng cấp khi thay đổi release line.
- Không tự ghép phiên bản mới nhất của từng @backstage/*.
- Review thay đổi manifest và lockfile cùng nhau.
- Build frontend/backend và chạy test của plugin sau khi cập nhật.

Nếu CLI không chạy vì install chưa hoàn tất, giải quyết Node/Yarn/lockfile trước, sau đó mới chạy versions check.

## 10. Lỗi workspace hoặc chạy sai thư mục

### Triệu chứng

- Workspace not found.
- Package không được resolve dù đã khai báo dependency.
- Lệnh install tạo lockfile hoặc node_modules ở thư mục con.
- Script không tìm thấy package hoặc Backstage CLI.

### Chẩn đoán

Kiểm tra workspaces trong root package.json. Xác nhận package bị lỗi có name đúng và được pattern workspace bao phủ. Với Yarn Berry, có thể liệt kê workspace:

~~~bash
yarn workspaces list
~~~

Kiểm tra terminal đang đứng tại root:

~~~bash
node -p "require('./package.json').name"
~~~

### Cách xử lý

- Chạy install từ workspace root.
- Sửa workspace glob nếu package mới chưa được đưa vào.
- Khai báo dependency ở đúng workspace cần sử dụng.
- Dùng tên package trong workspace thay vì đường dẫn hoặc phiên bản local không rõ nguồn.
- Chạy lại install bất biến sau khi chỉnh manifest.

Không thêm dependency vào root chỉ vì package con đang báo thiếu. Đặt dependency tại workspace thực sự import nó, trừ khi repository có quy ước khác.

## 11. Lỗi lockfile không đồng bộ

### Triệu chứng

- The lockfile would have been modified by this install.
- YN0028: The lockfile would have been modified.
- Install trên máy cá nhân thành công nhưng CI thất bại.
- yarn.lock thay đổi dù không ai chủ ý nâng dependency.

### Nguyên nhân thường gặp

- Dùng sai phiên bản Yarn.
- Chạy install bằng npm hoặc Yarn khác phiên bản.
- package.json đã thay đổi nhưng lockfile chưa được cập nhật.
- Merge conflict được giải quyết sai trong yarn.lock.
- Khác biệt cấu hình registry hoặc optional dependency theo platform.
- Workspace root không đúng.

### Cách xử lý

1. Xác minh Node và Yarn trùng với CI.
2. Xác minh cùng thư mục root và cùng cấu hình registry.
3. Xem diff package.json, workspace manifests và yarn.lock.
4. Kiểm tra lockfile sau merge có đúng cấu trúc và không còn conflict marker.
5. Chỉ chạy install không immutable trong nhánh làm thay đổi dependency có chủ đích.
6. Review diff lockfile rồi commit cùng manifest.

Khi chỉ muốn xác minh trạng thái, dùng --immutable hoặc --frozen-lockfile; không dùng install thường để âm thầm sửa lockfile.

## 12. Lỗi registry, proxy, DNS hoặc TLS

### Triệu chứng

- ECONNRESET, ETIMEDOUT, ENOTFOUND.
- CERT_HAS_EXPIRED, SELF_SIGNED_CERT_IN_CHAIN.
- 401 Unauthorized, 403 Forbidden, 404 Not Found.
- Không tải được package từ npm registry hoặc private registry.

### Chẩn đoán

Kiểm tra registry đang cấu hình:

~~~bash
yarn config get registry
npm config get registry
~~~

Kiểm tra proxy và certificate configuration theo hướng dẫn của tổ chức. Đảm bảo terminal có thể phân giải DNS và truy cập registry từ mạng hiện tại.

Phân biệt:
- ENOTFOUND: DNS hoặc hostname.
- ETIMEDOUT/ECONNRESET: mạng, proxy hoặc registry không ổn định.
- 401/403: token hoặc quyền truy cập.
- 404: package/version không có ở registry đang truy vấn, hoặc proxy registry chưa đồng bộ.
- Lỗi certificate: trust chain hoặc proxy TLS inspection.

### Cách xử lý

- Dùng registry URL và token do tổ chức cung cấp.
- Kiểm tra .npmrc, .yarnrc.yml và biến môi trường proxy mà không in token ra log.
- Cập nhật CA certificate theo quy trình IT nếu có TLS inspection.
- Thử lại khi registry phục hồi; dùng retry có giới hạn.
- Với private package, xác minh scope registry và quyền của token.

Không tắt TLS verification bằng strict-ssl=false hoặc NODE_TLS_REJECT_UNAUTHORIZED=0 để làm install thành công. Điều đó làm giảm bảo vệ kết nối và có thể khiến package bị thay thế.

## 13. Lỗi native module và build script

Một số dependency có native extension hoặc cần chạy install/build script. Lỗi có thể xuất hiện sau khi package đã được tải thành công.

### Triệu chứng

- node-gyp thất bại.
- Không tìm thấy Python, compiler hoặc linker.
- Không có prebuilt binary cho Node ABI/OS/CPU hiện tại.
- Script postinstall thất bại.
- Lỗi chỉ xảy ra trên Windows, macOS ARM hoặc Linux image tối giản.

### Chẩn đoán

Ghi lại:
- Tên native package và phiên bản.
- Node version và kiến trúc (process.arch).
- OS/version.
- Log đầy đủ của node-gyp hoặc build script.
- Toolchain compiler và Python có sẵn hay không.

Lệnh xem runtime:

~~~bash
node -p "JSON.stringify({version: process.version, platform: process.platform, arch: process.arch})"
~~~

### Cách xử lý

- Chọn Node version có prebuilt binary được package hỗ trợ.
- Cài compiler/build tools và Python theo yêu cầu của package và OS.
- Kiểm tra package có hỗ trợ kiến trúc máy đang dùng không.
- Dùng image CI/development có toolchain đã chuẩn hóa.
- Chạy lại install sau khi toolchain đúng.

Trên Windows, một số package cần Visual Studio C++ Build Tools. Trên macOS, có thể cần Xcode Command Line Tools. Trên Linux, cần compiler, make và thư viện hệ thống tương ứng. Không cài mọi toolchain một cách tùy tiện; đọc lỗi của package cụ thể.

## 14. Lỗi cache, node_modules và Plug'n'Play

### 14.1. Phân biệt cache lỗi với dependency graph lỗi

Cache hỏng có thể gây checksum hoặc extraction error, nhưng peer conflict hay engine mismatch không được giải quyết bằng cách xóa cache. Đọc lỗi đầu tiên để xác định đúng nhóm nguyên nhân.

### 14.2. Xác định linker

Trong .yarnrc.yml, xem:

~~~yaml
nodeLinker: node-modules
~~~

Nếu dùng node-modules, Yarn tạo node_modules. Nếu dùng pnp, Yarn tạo .pnp.cjs và không nhất thiết có node_modules. Không xóa hoặc tạo các file này theo hướng dẫn dành cho linker khác.

### 14.3. Cách khôi phục có kiểm soát

Nếu xác định node_modules bị hỏng và repository dùng node-modules linker, có thể xóa thư mục sinh ra rồi cài lại theo lockfile bất biến.

PowerShell:

~~~powershell
Remove-Item -Recurse -Force node_modules
yarn install --immutable
~~~

Với Yarn Classic, dùng:

~~~powershell
yarn install --frozen-lockfile
~~~

Trên macOS/Linux, chỉ xóa node_modules ở root hoặc workspace bị ảnh hưởng sau khi đã xác nhận đường dẫn và linker; sau đó chạy lệnh install tương ứng. Không xóa yarn.lock, .yarn/releases, .yarnrc.yml hoặc .pnp.cjs như bước dọn dẹp mặc định.

Với Yarn Berry, yarn install --check-cache có thể giúp xác minh cache và checksum. Chỉ dùng khi phù hợp với phiên bản Yarn và chính sách repository. Không xóa cache dùng chung nếu chưa xác định phạm vi ảnh hưởng.

## 15. Cách đọc log để tìm lỗi gốc

Khi log dài, tìm **lỗi đầu tiên làm tiến trình thất bại**, không chỉ dòng cuối như Command failed with exit code 1.

Đọc theo thứ tự:

1. Lệnh và working directory.
2. Node/Yarn version.
3. Package/workspace đang được xử lý.
4. HTTP status hoặc error code đầu tiên.
5. Dependency chain hoặc peer requirement.
6. Native build script và compiler output.
7. Stack trace của script.

Một số dòng warning không nhất thiết là nguyên nhân. Nếu install hoàn tất và chỉ có warning không chặn, không tự nâng hàng loạt dependency để loại bỏ warning. Ghi lại warning và đánh giá riêng.

### 15.1. Phân loại nhanh

| Log hoặc mã lỗi | Nhóm nguyên nhân cần kiểm tra trước |
|---|---|
| YN0002, YN0060 | Peer dependency |
| YN0028 | Lockfile không khớp immutable install |
| YN0001 kèm lỗi HTTP | Registry, network hoặc auth |
| Unsupported engine | Node/Yarn engine mismatch |
| Workspace not found | Root hoặc workspace manifest |
| node-gyp, compiler error | Native build toolchain |
| Cannot find module sau install | Linker, workspace dependency hoặc build output |
| CERT_* | Certificate trust/TLS |

Mã lỗi có thể khác giữa các Yarn release; đọc nội dung lỗi và package gây lỗi cùng với mã.

## 16. Quy trình phục hồi theo thứ tự

Dùng quy trình này để tránh thay đổi nhiều biến cùng lúc:

1. **Dừng thay đổi:** không xóa lockfile hoặc thêm resolutions ngay khi thấy install fail.
2. **Ghi evidence:** lưu lệnh, working directory và log đầy đủ.
3. **Xác minh root:** tìm đúng workspace root và lockfile.
4. **Xác minh Node:** đối chiếu engines.node, version pin và CI.
5. **Xác minh Yarn:** đối chiếu packageManager, Corepack và Yarn config.
6. **Kiểm tra mạng:** xác minh registry, proxy, token và CA khi log cho thấy lỗi tải package.
7. **Kiểm tra graph:** xem peer dependency, package version và workspace ownership.
8. **Kiểm tra native build:** xác minh Node ABI, OS/CPU và compiler nếu package có native code.
9. **Sửa một nguyên nhân:** thay runtime, toolchain, registry hoặc manifest theo evidence.
10. **Cài bất biến:** dùng lệnh tương ứng Yarn version để bảo đảm lockfile không tự đổi.
11. **Kiểm tra Backstage:** chạy versions check, build và test phù hợp.
12. **Ghi kết quả:** lưu thay đổi, log và lý do để CI/đồng đội tái lập được.

Nếu một bước chưa xác định được nguyên nhân, giữ trạng thái lỗi và thu thập thêm evidence. Không chuyển sang nhiều cách sửa cùng lúc vì sẽ làm mất khả năng xác định nguyên nhân gốc.

## 17. Ví dụ: Backstage install chạy ở local nhưng fail trên CI

Một developer cài dependency thành công ở máy cá nhân. CI lại báo Unsupported engine và lockfile muốn thay đổi.

Bằng chứng ban đầu:

| Thuộc tính | Local | CI |
|---|---|---|
| Node | Phiên bản nằm trong dải project | Phiên bản mới hơn dải project |
| Yarn | Khớp packageManager | Yarn global khác phiên bản |
| Install | Không immutable | CI dùng immutable |
| Lockfile | Không đổi | Install yêu cầu đổi lockfile |

Cách xử lý:

1. Đọc engines.node và packageManager ở root.
2. Cấu hình CI dùng đúng Node version đã pin.
3. Dùng Corepack hoặc toolchain chính thức để chạy đúng Yarn.
4. Xác minh CI chạy từ root repository.
5. Chạy lại install immutable.
6. Nếu lockfile vẫn muốn thay đổi, kiểm tra manifest và cấu hình registry giữa local/CI.
7. Sau khi install thành công, chạy yarn backstage-cli versions:check và build các workspace liên quan.

Không sửa engines hoặc regenerate lockfile chỉ để làm CI xanh khi chưa xác định vì sao local và CI khác nhau.

## 18. Ví dụ: lỗi peer dependency sau khi thêm plugin

Một nhóm thêm plugin Backstage mới. yarn install báo peer dependency không tương thích với package core hiện tại.

Quy trình:

1. Dùng yarn why để xác định plugin và dependency chain.
2. Dùng yarn explain peer-requirements nếu đang dùng Yarn Berry.
3. Đọc peer range trong package plugin.
4. Chạy yarn backstage-cli versions:check khi dependency graph đã cài được.
5. Chọn plugin release tương thích với Backstage release hiện tại hoặc lập kế hoạch nâng cấp đồng bộ.
6. Cập nhật manifest và lockfile có chủ đích.
7. Build frontend/backend và chạy test của plugin.

Nếu plugin không hỗ trợ release Backstage hiện tại, hoãn plugin hoặc nâng cấp theo một thay đổi có kiểm soát. Không ép cài bằng --force rồi coi đó là tương thích.

## 19. Xác minh sau khi khắc phục

Một lần yarn install thành công chưa chứng minh môi trường đã đúng. Xác minh:

- node --version đúng với project.
- yarn --version đúng với packageManager hoặc toolchain pin.
- Install bất biến hoàn tất mà không thay lockfile.
- Không có package manager khác tạo lockfile ngoài dự kiến.
- yarn backstage-cli versions:check không còn báo lệch phiên bản không được giải thích.
- Frontend và backend build thành công.
- Plugin/workspace liên quan chạy test.
- CI dùng cùng Node/Yarn và install strategy.
- Thay đổi cấu hình hoặc lockfile được review và commit rõ ràng.

Nếu dự án dùng Plug'n'Play, xác minh IDE, test runner và script đã được cấu hình hỗ trợ PnP. Nếu dùng node-modules linker, xác minh không còn package bị resolve từ một node_modules cũ ngoài repository.

## 20. Checklist phòng ngừa tái diễn

### Chuẩn hóa toolchain

- [ ] Pin Node version bằng cơ chế được nhóm chọn.
- [ ] Khai báo Yarn version trong packageManager khi repository dùng Corepack.
- [ ] Commit file cấu hình Yarn và release binary cần thiết theo chính sách dự án.
- [ ] Dùng cùng Node/Yarn trong local, CI và container build.
- [ ] Ghi rõ lệnh install cho Yarn Classic hoặc Berry.

### Quản lý dependency

- [ ] Dùng một package manager và một lockfile có thẩm quyền.
- [ ] Chạy install bất biến trong CI.
- [ ] Giữ các package Backstage tương thích cùng release line.
- [ ] Review peer dependency trước khi thêm plugin.
- [ ] Chỉ thêm resolutions có phạm vi hẹp và có lý do.

### Vận hành và bảo mật

- [ ] Dùng registry, proxy và CA certificate do tổ chức quản lý.
- [ ] Không tắt TLS verification để chữa lỗi mạng.
- [ ] Không đưa token hoặc secret vào log.
- [ ] Chuẩn hóa toolchain native trong CI image khi cần.
- [ ] Lưu log và evidence của thay đổi dependency.

### Nguyên tắc chẩn đoán

Luôn bắt đầu bằng việc xác định **đúng repository root, đúng Node, đúng Yarn và đúng lockfile**. Sau đó phân loại lỗi theo engine, peer dependency, workspace, registry, native build hoặc cache. Sửa nguyên nhân có bằng chứng, cài lại theo chế độ bất biến và kiểm tra Backstage CLI/build/test trước khi kết luận môi trường đã phục hồi.

Không dùng việc xóa lockfile, bỏ qua engine, ép peer dependency hoặc tắt TLS như thao tác sửa mặc định. Những cách này có thể che triệu chứng trong khi làm dependency graph khó tái lập và tạo lỗi mới ở CI hoặc production.
