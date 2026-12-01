# Đưa mã ứng dụng Backstage và lockfile vào Git để quản lý

## 1. Mục tiêu và bối cảnh

Trong module **DEVOPS_BACKSTAGE**, chúng ta xây dựng cổng thông tin lập trình viên bằng **Backstage** để kết hợp **Software Catalog**, metadata sở hữu, **Software Templates**, **TechDocs**, plugin, tích hợp công cụ DevOps và cơ chế danh tính. Sau khi tạo ứng dụng Backstage chạy được trên máy cá nhân, bước tiếp theo là đưa mã nguồn cùng các tệp mô tả phụ thuộc vào **Git**. Đây là nền tảng để cộng tác, kiểm tra pull request, quản lý thay đổi và triển khai portal có kiểm soát.

Bài học thuộc chương **Khởi tạo**, tập trung vào một câu hỏi cụ thể: **Cần đưa những file nào của Backstage vào Git, đặc biệt là lockfile, và kiểm chứng chúng như thế nào?**

Sau bài này, người học có thể:

1. Nhận diện các thành phần mã nguồn, cấu hình và dependency metadata cần theo dõi trong repository Backstage.
2. Giải thích sự khác nhau giữa **package.json**, **yarn.lock** và thư mục **node_modules**.
3. Khởi tạo hoặc dùng lại Git repository, kiểm tra **.gitignore**, tạo commit đầu tiên và đẩy lên remote.
4. Thiết lập quy tắc cập nhật lockfile qua pull request và kiểm tra cài đặt nhất quán trong CI.
5. Giữ token, mật khẩu, khóa truy cập Git/CI và thông tin cấu hình nhạy cảm khỏi lịch sử Git.

## 2. Vì sao Backstage cần được quản lý trong Git?

Ứng dụng Backstage thường là **monorepo** chứa frontend app, backend và các plugin nội bộ. Một yêu cầu như thêm Catalog processor, xây Software Template hoặc tích hợp Kubernetes có thể làm thay đổi nhiều package cùng lúc. Git giúp nhóm quản lý chúng như **một thay đổi có phiên bản**, có thể review và gắn với phiên bản portal đã triển khai.

Ví dụ, nhóm Platform triển khai các bước:

1. Tạo Backstage app và xác nhận chạy được ở môi trường phát triển.
2. Commit toàn bộ **mã nguồn cần thiết**, cùng dependency manifest và lockfile.
3. Tạo nhánh cho thay đổi plugin hoặc cấu hình Catalog.
4. CI cài đúng dependency graph theo lockfile và chạy kiểm tra.
5. Sau khi review, merge và triển khai một phiên bản portal có thể truy vết tới commit.

Nếu chỉ đẩy **packages/** mà quên **yarn.lock**, bản cài hôm nay và bản cài trên CI vài tuần sau có thể chọn các phiên bản dependency khác nhau trong giới hạn cho phép của manifest. Khi có lỗi, khó xác định đó là lỗi mã hay thay đổi phụ thuộc.

## 3. Nhận diện các file trong dự án

Một ứng dụng Backstage được tạo bằng công cụ khởi tạo thường có dạng gần như sau. Cấu trúc thực tế tùy phiên bản Backstage, tùy cách chọn package manager và các plugin đã bổ sung:

~~~text
backstage-portal/
├── .gitignore
├── .yarnrc.yml                 # nếu dự án dùng cấu hình Yarn hiện đại
├── package.json                # manifest ở gốc, workspaces, scripts, packageManager...
├── yarn.lock                   # khóa phiên bản dependency được resolve
├── backstage.json              # metadata về phiên bản Backstage, nếu được tạo
├── app-config.yaml             # cấu hình có thể chia sẻ, không chứa secret
├── app-config.production.yaml  # nếu dùng: chỉ commit khi không chứa secret
├── catalog-info.yaml           # ví dụ entity của portal, nếu có
├── packages/
│   ├── app/                    # frontend Backstage
│   └── backend/                # backend Backstage
├── plugins/                    # plugin/module nội bộ, nếu có
├── templates/                  # Software Templates, nếu dự án tự quản lý
├── docs/                       # nội dung TechDocs, nếu dự án lưu tại đây
└── README.md
~~~

**Danh sách cần theo dõi** phụ thuộc vào cấu trúc thực tế. Không bắt buộc dự án phải có đủ mọi file/thư mục trong sơ đồ. Nguyên tắc là:

| Nhóm | Ví dụ | Có nên đưa vào Git? | Lý do |
| --- | --- | --- | --- |
| Mã nguồn | `packages/app/src`, `packages/backend/src`, `plugins/` | Có | Tái tạo ứng dụng và review thay đổi |
| Dependency manifest | `package.json` ở root và từng workspace | Có | Khai báo package, scripts, workspaces |
| Lockfile | `yarn.lock` ở root | **Có** | Giữ lại kết quả giải phụ thuộc đã được chọn |
| Công cụ/thiết lập Yarn | `.yarnrc.yml`, tệp Yarn release/plugin/patch được tham chiếu | Có, khi dự án sử dụng | Các máy cần cùng cách chạy package manager |
| Config chia sẻ | `app-config.yaml`, config production dùng biến môi trường | Có, sau khi kiểm tra secret | Cấu hình phi nhạy cảm là một phần định nghĩa ứng dụng |
| Metadata và nội dung | `catalog-info.yaml`, template YAML, `mkdocs.yml`, tài liệu | Có, nếu là nội dung của repository | Catalog, Templates, TechDocs được version hóa |
| Phụ thuộc đã cài | `node_modules/` | Thông thường không | Tạo lại từ manifest và lockfile |
| Output sinh ra | `dist/`, `coverage/`, bộ nhớ đệm, log | Thông thường không | Build/test có thể tạo lại |
| Bí mật | `.env` riêng, token, khóa riêng, mật khẩu | **Không** | Không lưu credential trong lịch sử Git |

**Lưu ý:** Tên **.yarnrc.yml** có thể xuất hiện ở dự án dùng Yarn hiện đại; dự án dùng Yarn Classic có cơ chế và cờ lệnh khác. Hãy đọc **packageManager** trong **package.json** và tài liệu của repository trước khi chọn lệnh cài đặt.

## 4. Hiểu đúng package.json và yarn.lock

### 4.1. package.json khai báo ý định

Trong monorepo Backstage, **package.json** ở root khai báo scripts, workspaces và có thể chỉ rõ phiên bản package manager. Từng workspace có manifest của mình để khai báo dependency.

~~~json
{
  "private": true,
  "workspaces": {
    "packages": [
      "packages/*",
      "plugins/*"
    ]
  },
  "packageManager": "yarn@4.5.0"
}
~~~

Đây là **ví dụ cấu trúc minh họa**, không phải bản sao manifest do mọi phiên bản Backstage sinh ra. Nếu repository đã có **package.json**, giữ nguyên cấu hình dự án; không tự thay version hoặc scripts theo ví dụ.

Một dependency có thể được khai báo theo khoảng phiên bản, chẳng hạn `"some-library": "^2.3.0"`. Manifest thể hiện quy tắc lựa chọn bản tương thích, nhưng chưa mô tả đầy đủ phiên bản của mọi dependency gián tiếp.

### 4.2. yarn.lock ghi lại kết quả phân giải dependency

**yarn.lock** do Yarn sinh ra khi cài hoặc cập nhật dependencies. Lockfile ghi thông tin giúp Yarn tái sử dụng kết quả phân giải các gói trực tiếp và gián tiếp. Trong Backstage monorepo dùng Yarn, thường có **một yarn.lock ở gốc repository**, được dùng chung cho nhiều workspaces.

~~~mermaid
flowchart TD
  Manifest["Root và workspace package.json<br/>khai báo dependency và khoảng phiên bản"]
  Yarn["Yarn giải dependency"]
  Lock["yarn.lock<br/>lưu dependency resolution"]
  Install["Cài đặt dependencies"]
  Dev["Máy developer"]
  CI["CI build"]
  Manifest --> Yarn
  Yarn --> Lock
  Lock --> Install
  Install --> Dev
  Install --> CI
~~~

Ví dụ: nếu manifest cho phép một khoảng phiên bản, Yarn có thể chọn bản mới hơn khi không có lockfile được sử dụng. Khi commit lockfile và cài đặt ở chế độ **immutable/frozen**, CI yêu cầu dependency resolution nhất quán với repository; nếu cần sửa lockfile, CI sẽ báo lỗi thay vì âm thầm ghi bản khác.

**Giới hạn:** Lockfile cải thiện tính tái lập của dependency graph nhưng không bảo đảm bản build giống hệt trên mọi hệ điều hành, CPU, Node.js, registry hoặc native dependency. Muốn tái lập tốt, còn cần thống nhất phiên bản Node.js, Yarn, cấu hình registry và môi trường build.

### 4.3. node_modules khác lockfile

**node_modules/** là sản phẩm cài đặt trên máy đang chạy. Nó có thể rất lớn, phụ thuộc môi trường và phải được tái tạo khi clone. **yarn.lock** nhỏ hơn đáng kể, chứa metadata về cách chọn dependency, nên cần được version hóa.

Quy tắc thông dụng cho portal Backstage dùng Yarn:

> **Commit package.json + yarn.lock + cấu hình Yarn cần thiết; cài lại dependency ở từng môi trường.**

Không xóa lockfile để “sửa nhanh” xung đột dependency. Không chỉnh tay nội dung lockfile khi một lệnh Yarn phù hợp có thể cập nhật nó.

## 5. Kiểm tra repository trước khi tạo commit

### 5.1. Tạo ứng dụng, hoặc đi vào ứng dụng sẵn có

Nếu chưa có ứng dụng Backstage, công cụ khởi tạo thường dùng là:

~~~bash
npx @backstage/create-app@latest
~~~

Làm theo các câu hỏi của chương trình và chuyển tới thư mục ứng dụng vừa tạo. Nếu đã có ứng dụng, **bỏ qua bước khởi tạo** và làm việc ngay trong root của repository đó.

Từ **root của Backstage app**:

~~~bash
git --version
git status
git rev-parse --is-inside-work-tree
~~~

- Nếu lệnh cuối in **true**, thư mục hiện tại đã nằm trong Git worktree: tiếp tục dùng repository hiện hữu, kiểm tra nhánh và các thay đổi đang có.
- Nếu chưa phải repository Git, chạy **git init** tại đúng thư mục gốc của ứng dụng.
- Nếu project đã có remote, không tự chạy **git init** lại ở thư mục con; tránh tạo repository lồng nhau.

~~~bash
# Chỉ chạy khi ứng dụng chưa nằm trong Git repository
git init
~~~

Trước khi staging, hãy kiểm tra **git status** để nhận diện file mới, file đã sửa và những thay đổi đang thuộc về thành viên khác. Không dùng các lệnh dọn/reset toàn bộ để làm sạch repository.

### 5.2. Thiết lập .gitignore

**.gitignore** giúp Git bỏ qua output có thể tái tạo và file bí mật chưa được theo dõi. Nội dung minh họa:

~~~gitignore
# Dependencies, build và test artifacts
node_modules/
dist/
coverage/
.cache/
*.log

# Cấu hình riêng, credential
.env
.env.*
!.env.example
!.env.template
app-config.local.yaml
app-config.*.local.yaml

# Yarn: các artifact có thể tái tạo
.yarn/unplugged/
.yarn/install-state.gz

# Chỉ bỏ qua nếu nhóm KHÔNG dùng Yarn Zero-Installs
.yarn/cache/
~~~

Đây là mẫu định hướng: **ưu tiên kiểm tra và giữ lại .gitignore do Backstage tạo**. Cần điều chỉnh theo toolchain thực tế:

- **.yarnrc.yml**, các bản Yarn release, plugin hoặc patch được project tham chiếu có thể cần commit. Không bỏ qua toàn bộ thư mục **.yarn/**.
- Một số nhóm dùng **Yarn Zero-Installs** và cố ý commit **.yarn/cache/** để lưu package cache trong Git. Nếu chọn cơ chế đó, bỏ dòng ignore cache tương ứng, thực hiện theo quy ước của nhóm và chú ý dung lượng repository.
- Tránh pattern rộng như ***.yaml**, ***.md** hoặc ***.json**, vì sẽ bỏ qua Software Templates, TechDocs, Catalog metadata và cấu hình cần quản lý.
- **.gitignore không tự làm file đã tracked biến mất khỏi Git**. Nếu một secret đã được commit, cần xử lý như sự cố lộ credential chứ không chỉ thêm dòng ignore.

Để biết Git có đang bỏ qua một file hay không, dùng:

~~~bash
git check-ignore -v .env
git status --ignored --short
~~~

Lệnh **git check-ignore** có thể trả exit code khác 0 khi file không bị ignore; trong ngữ cảnh này đó là tín hiệu cần kiểm tra, không phải lỗi Git.

### 5.3. Rà soát secrets trước khi staging

Backstage thường cần credential cho GitHub/GitLab, database, authentication provider, Kubernetes, CI/CD hoặc TechDocs publisher. **Không commit** các giá trị như:

- Personal access token, OAuth client secret, private key, mật khẩu database và tài khoản cloud.
- File **.env** dùng riêng trên máy hoặc file config local chứa credential.
- File kubeconfig, token dịch vụ, chứng thư/khóa riêng hoặc secret được sinh ra khi chạy portal.

File **app-config.yaml** có thể được commit nếu chỉ chứa thông tin chia sẻ được; secret thực tế nên cấp qua biến môi trường hoặc hệ quản lý bí mật trong runtime. Ví dụ một cấu hình mang ý nghĩa **tham chiếu biến môi trường**, không nhúng giá trị thật:

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
~~~

Cú pháp và cách resolve cấu hình cần tương thích với phiên bản Backstage đang dùng. Chỉ tham chiếu biến môi trường trong file không thay thế việc cấu hình secret an toàn ở CI/CD và môi trường chạy.

**Lưu ý về lịch sử:** Nếu lỡ commit token rồi, việc xóa giá trị khỏi commit mới **không xóa token khỏi lịch sử Git**. Cần thu hồi/rotate secret và phối hợp xử lý lịch sử theo quy trình nhóm.

## 6. Tạo commit đầu tiên có thể review

### 6.1. Kiểm tra phiên bản Node.js và Yarn

Tại root repository:

~~~bash
node --version
yarn --version
~~~

Kiểm tra **packageManager** trong **package.json**, cũng như cách dự án quản lý Node version (ví dụ **.nvmrc**, **.node-version** hoặc tài liệu của nhóm). Nếu dự án yêu cầu Corepack, hãy dùng bản Node.js/Corepack tương thích để kích hoạt đúng phiên bản Yarn đã khóa. Không đổi package manager trong lúc commit ban đầu.

Nếu dependency vừa được cài trong quá trình khởi tạo ứng dụng, xác nhận **yarn.lock** tồn tại ở root và có nội dung. Nếu lockfile vắng mặt, tìm nguyên nhân từ bước khởi tạo hoặc lệnh cài của dự án; **không tạo một lockfile rỗng bằng tay**.

### 6.2. Staging và kiểm tra từng thay đổi

Sau khi đã rà soát **.gitignore**, secrets và thay đổi hiện có:

~~~bash
git status --short
git add -A
git diff --cached --name-status
git diff --cached --check
~~~

**git add -A** staging cả file mới, sửa đổi và xóa trong phạm vi repository hiện tại. Dùng cách này khi chủ động làm commit khởi tạo và đã kiểm tra toàn bộ. Với repository có nhiều công việc song song, nên **git add** theo đường dẫn cụ thể hoặc tương tác để chỉ staging phần thuộc thay đổi của mình.

Trước khi commit, xác nhận:

- Có **package.json**, **yarn.lock** ở root và các manifest workspace cần thiết.
- Các file trong **packages/**, **plugins/**, cấu hình Catalog/Templates/TechDocs mà portal phụ thuộc đã được staging.
- Không có **node_modules/**, output build lớn, file **.env** bí mật hoặc token nằm trong nội dung staged.
- **git diff --cached --check** không báo lỗi whitespace; **git diff --cached** cho thấy đúng nội dung mong muốn.

Có thể kiểm tra nhanh danh sách file đã được Git theo dõi:

~~~bash
git ls-files package.json yarn.lock
git diff --cached --stat
~~~

Sau khi đã kiểm tra diff và chắc chắn chỉ có thay đổi cần thiết:

~~~bash
git commit -m "chore: initialize Backstage portal"
git log -1 --oneline
git status --short
~~~

Nếu **git status --short** vẫn hiển thị thay đổi khác, hãy xác định chúng thuộc công việc nào; không coi việc xóa các thay đổi đó là một phần của commit khởi tạo.

### 6.3. Kết nối remote và đẩy mã lên Git server

Nếu nhóm đã cung cấp repository trên GitHub/GitLab, kiểm tra remote trước:

~~~bash
git remote -v
git branch --show-current
~~~

Nếu chưa có remote, có thể thêm sau khi được cấp đúng URL và quyền truy cập. Ví dụ:

~~~bash
git remote add origin git@github.com:example-org/backstage-portal.git
git push -u origin main
~~~

Đây là URL ví dụ. Lệnh **git push -u origin main** chỉ đúng khi nhánh hiện tại là **main**, remote phù hợp và bạn được phép đẩy lên đó. Nếu nhánh có tên khác hoặc tổ chức yêu cầu pull request, tuân theo chính sách branch và review của repository; không tự thay đổi branch protection.

## 7. Quản lý lockfile khi thêm plugin và thay dependency

Backstage là monorepo: một thay đổi tại workspace **packages/app**, **packages/backend** hoặc plugin nội bộ có thể khiến **yarn.lock ở root** thay đổi. Bởi vậy, quy tắc review rất quan trọng:

1. Tạo nhánh làm việc cho plugin, module hoặc nâng cấp Backstage.
2. Thay manifest bằng package manager được dự án lựa chọn.
3. Chạy lệnh cài/update phù hợp để Yarn cập nhật **yarn.lock**.
4. Review đồng thời diff của **package.json** và **yarn.lock**.
5. Commit cả mã nguồn, manifest và lockfile liên quan trong cùng pull request.
6. Để CI xác minh rằng bản lockfile đã commit đủ dùng để cài đặt.

Ví dụ khi thay đổi dependency trong workspace (lệnh mang tính mô tả, thay tên workspace/package theo repository):

~~~bash
# Minh họa tại đúng workspace cần chỉnh
cd packages/app
yarn add some-package
cd ../..

# Review các file bị tác động
git diff -- packages/app/package.json yarn.lock
~~~

**some-package** là tên placeholder, cần thay bằng dependency thực tế; việc **yarn add** được thực hiện từ workspace đúng mục đích. Với một số cấu hình Yarn, nhóm có thể dùng cú pháp **yarn workspace ... add ...** thay thế. Không thêm package dùng riêng cho frontend vào root chỉ vì đang đứng tại thư mục gốc.

### 7.1. Khi yarn.lock thay đổi nhiều dòng

Nguyên nhân thường gặp gồm nâng phiên bản package manager, nâng Backstage, thêm dependency chung hoặc tái phân giải gói. Cần kiểm tra:

- Manifest có thay đổi tương ứng không?
- Phiên bản Yarn có nhất quán với **packageManager** không?
- Có package mới ngoài dự kiến hoặc nguồn registry bất thường không?
- Thay đổi này có thuộc cùng pull request hay do một lần install không liên quan?

Không tự động kết luận lockfile sai khi diff lớn, nhưng cũng không bỏ qua diff chỉ vì nó được công cụ sinh ra.

### 7.2. Khi hai nhánh xung đột yarn.lock

Xung đột xảy ra khi nhiều nhánh cùng cập nhật dependency. Cách giải quyết an toàn là:

1. Hợp nhất **package.json** của root và những workspace liên quan cho đúng dependency mong muốn.
2. Dùng đúng phiên bản Yarn của dự án để cài đặt/tái tạo lockfile trên trạng thái manifest đã hợp nhất.
3. Kiểm tra conflict marker đã được xóa, diff lockfile hợp lý và lệnh cài immutable/frozen chạy được.
4. Chạy build/test cần thiết, rồi commit kết quả giải quyết xung đột.

Không xóa hẳn **yarn.lock** hoặc chọn toàn bộ bản “ours/theirs” mà không hiểu các manifest đi kèm: cách đó có thể mất cập nhật dependency từ một nhánh.

## 8. Xác minh dependency nhất quán trên CI

Một repository có lockfile vẫn có thể bị cài lệch nếu pipeline cho phép ghi lockfile tự do. CI nên cài dependency ở chế độ không được thay đổi lockfile.

| Package manager | Lệnh kiểm tra lockfile phổ biến | Khi nào dùng |
| --- | --- | --- |
| Yarn hiện đại (Berry/4.x) | `yarn install --immutable` | Không cho phép quá trình cài sửa lockfile |
| Yarn Classic (1.x) | `yarn install --frozen-lockfile` | Từ chối cài nếu lockfile không đủ hoặc cần cập nhật |

Chọn **một lệnh phù hợp với phiên bản Yarn của repository**. Không áp dụng nguyên xi cờ của Yarn 4 cho Yarn 1 hoặc ngược lại.

Ví dụ workflow GitHub Actions cho dự án đang dùng **Yarn hiện đại**:

~~~yaml
name: Verify Backstage dependencies

on:
  push:
  pull_request:

jobs:
  install:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '22' # Thay bằng major Node.js được bản Backstage hỗ trợ
      - name: Enable package manager
        run: corepack enable
      - name: Install dependencies from committed lockfile
        run: yarn install --immutable
~~~

Đây là cấu hình mẫu để giải thích mục đích kiểm tra lockfile, chưa thay thế CI đầy đủ. Dự án thực tế còn cần lint/typecheck, test, build, quét dependency và kiểm soát quyền triển khai; có thể cần cache Yarn theo thiết kế hiện tại. Đảm bảo Node.js, Corepack, Yarn và cấu hình cài đặt phù hợp với phiên bản Backstage đang chạy. Nếu runner không có Corepack, cài hoặc kích hoạt nó theo quy định của môi trường CI.

### 8.1. Kiểm tra từ một bản clone sạch

Một thành viên mới có thể xác nhận repository chứa đủ dữ liệu để khởi tạo bằng cách clone rồi cài đặt:

~~~bash
git clone git@github.com:example-org/backstage-portal.git
cd backstage-portal

# Chọn phiên bản Node/Yarn phù hợp với dự án
yarn install --immutable
yarn dev
~~~

Các lệnh là ví dụ cho **Yarn hiện đại**. Nếu dùng Yarn 1, thay bằng **yarn install --frozen-lockfile**. Lệnh **yarn dev** giả định scripts của dự án có khai báo cách chạy môi trường phát triển Backstage và những dịch vụ bên ngoài cần thiết (database, secrets, API) đã được cấu hình. Không dùng việc chạy thành công trên một máy để thay thế kiểm tra CI.

## 9. Đưa Git vào vòng đời Software Catalog, Templates và TechDocs

Trong **DEVOPS_BACKSTAGE**, Git quản lý nhiều thành phần của portal chứ không chỉ source code ứng dụng:

| Thành phần portal | Nội dung nên version hóa | Cách kiểm chứng qua pull request |
| --- | --- | --- |
| **Software Catalog** | `catalog-info.yaml`, cấu hình location, rule/processor nội bộ | Kiểm tra schema, owner/group hợp lệ và nguồn entity |
| **Software Templates** | Template YAML, skeleton, custom action source code | Xem quyền tạo repository, input/template action và output |
| **TechDocs** | `mkdocs.yml` và tài liệu Markdown/asset trong repository phù hợp | Build tài liệu, kiểm tra link và quyền publish |
| **Frontend plugin** | Component, extension, routes, manifest dependency | Lint/typecheck, test UI và kiểm tra route |
| **Backend plugin/module** | API, integration, config schema, manifest | Test API, auth, quyền, migration và kết nối |
| **Triển khai portal** | Dockerfile, manifest Kubernetes, workflow CI/CD không chứa secret | Review cấu hình, tag image, nguồn secret và quyền deploy |

Các thành phần có thể sống trong **nhiều repository**. Ví dụ, một Software Catalog entity của ứng dụng nghiệp vụ thường nằm cùng repository ứng dụng nghiệp vụ, còn mã Backstage portal nằm ở repository nền tảng. Không cần gom toàn bộ tài liệu và dịch vụ của công ty vào một Git repository chỉ vì chúng được hiển thị trong Backstage.

### Quy trình pull request gợi ý

~~~mermaid
flowchart LR
  Branch["Nhánh tính năng"] --> Change["Sửa mã + manifest"]
  Change --> Yarn["Yarn cập nhật lockfile"]
  Yarn --> PR["Pull request"]
  PR --> Review["Review mã, lockfile, config"]
  Review --> CI["CI: install immutable + kiểm tra"]
  CI --> Merge["Merge theo policy"]
  Merge --> Deploy["Build/triển khai portal"]
~~~

Phần mã, dependency và cấu hình cùng đi qua review, giúp liên kết rõ phiên bản portal với commit được triển khai.

## 10. Các lỗi hay gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| Git không hiển thị **yarn.lock** | File chưa được sinh ra, hoặc bị ignore nhầm | Kiểm tra root, **.gitignore**, chạy install đúng Yarn, rồi staging |
| CI báo lockfile cần cập nhật | Manifest thay đổi nhưng lockfile chưa được regenerate/commit; Yarn version không khớp | Dùng đúng Yarn, chạy install, review và commit lockfile |
| Clone xong thiếu plugin nội bộ | Source package, workspace manifest hoặc đường dẫn cấu hình bị bỏ sót | Kiểm tra **git ls-files**, workspace definitions và import trong app/backend |
| Pull request chứa hàng nghìn file **node_modules** | Ignore thiếu hoặc dependency đã tracked | Sửa ignore và bỏ theo dõi file sinh ra bằng thao tác Git có kiểm soát; không xóa source |
| CI chạy khác máy developer | Node/Yarn/registry hoặc biến môi trường không thống nhất | Pin toolchain, dùng immutable install và công khai cấu hình phi bí mật |
| Lộ token trong **app-config.yaml** | Secret bị hard-code vào file tracked | Thu hồi/rotate token, chuyển sang secret store và xử lý lịch sử theo quy trình |
| **yarn.lock** bị thay đổi bất ngờ khi chạy install | Yarn version khác hoặc cấu hình resolution khác | Đối chiếu **packageManager**, **.yarnrc.yml** và phiên bản Node/Yarn |
| Xung đột lockfile khi merge | Hai nhánh cùng sửa dependency graph | Hợp nhất manifest trước, tái phân giải bằng Yarn rồi chạy kiểm tra |

## 11. Bài thực hành

**Tình huống:** Nhóm Platform vừa tạo ứng dụng Backstage tên **backstage-portal**, đã có frontend app, backend, cấu hình Software Catalog và tệp **yarn.lock**. Nhóm muốn đưa dự án lên Git để từ đó bổ sung TechDocs, Software Templates và plugin DevOps.

**Yêu cầu:**

1. Xác định file nào nên commit trong root và các workspaces; giải thích vì sao **node_modules/** không cần commit.
2. Tạo hoặc kiểm tra **.gitignore**, bao gồm **.env** và **app-config.local.yaml**.
3. Kiểm tra staging để bảo đảm **yarn.lock** có mặt và không chứa secret.
4. Tạo commit khởi tạo có thông điệp dễ hiểu.
5. Thiết kế CI kiểm tra lockfile bằng cờ phù hợp với Yarn đang dùng.
6. Tạo một thay đổi dependency nhỏ ở workspace và quan sát diff **package.json** cùng **yarn.lock**.

**Tiêu chí hoàn thành:** Một người khác có thể clone repository, dùng đúng Node.js và Yarn theo thông tin của project, cài dependency với lệnh immutable/frozen mà không cần sửa lockfile; repo chứa mã và cấu hình phi bí mật cần thiết để phát triển portal. Dữ liệu nhạy cảm được cấp riêng cho runtime.

### Câu hỏi tự kiểm tra

**Câu 1:** Manifest workspace thêm một dependency mới nhưng pull request không có thay đổi **yarn.lock**. Có thể merge ngay không?

**Định hướng:** Trước tiên kiểm tra dependency resolution và quy tắc Yarn; với một thay đổi thực sự cần cập nhật lockfile, chạy install bằng đúng toolchain và commit lockfile. CI ở chế độ immutable/frozen sẽ giúp phát hiện bản lock không phù hợp.

**Câu 2:** Một lập trình viên cho rằng commit **node_modules/** sẽ làm CI nhanh hơn. Có nên làm theo?

**Định hướng:** Trong workflow chuẩn, không; thư mục này là output cài đặt, lớn và phụ thuộc môi trường. Dùng cache của CI hoặc chiến lược cache/Zero-Installs được thiết kế chủ động khi cần tăng tốc, còn lockfile vẫn là nguồn xác định dependency resolution.

**Câu 3:** Muốn cấu hình GitHub OAuth cho portal nhưng client secret khác nhau giữa development và production. Cần commit gì?

**Định hướng:** Commit cấu hình mẫu hoặc tham chiếu đến biến môi trường/secret manager; cung cấp secret thực tế bằng kênh riêng, theo môi trường và quyền phù hợp. Không đưa client secret vào Git.

## 12. Checklist trước khi hoàn tất

- [ ] Repository đang ở đúng root Backstage app, không tạo repository lồng nhau.
- [ ] Source của frontend, backend, plugin/module nội bộ và các workspace manifests cần thiết đã được theo dõi.
- [ ] **package.json**, **yarn.lock** và cấu hình package manager liên quan đã được commit.
- [ ] **.gitignore** loại file cài đặt, build, cache/log và file cấu hình riêng có secret.
- [ ] Nội dung staged đã được review; không có credential, private key hoặc file build thừa.
- [ ] Git commit có message rõ ràng, remote và branch đúng quy ước tổ chức.
- [ ] CI dùng phiên bản Node/Yarn phù hợp và kiểm tra cài đặt **immutable/frozen**.
- [ ] Những thay đổi dependency sau này được review cùng lockfile trong pull request.

## 13. Kết luận

Đối với một cổng Backstage cần phát triển lâu dài, **Git lưu lịch sử mã nguồn và cấu hình**, **package.json khai báo dependencies**, còn **yarn.lock ghi lại dependency resolution** để các thành viên và CI sử dụng nhất quán. Kết hợp chúng với quy tắc giữ bí mật ngoài Git, review pull request và kiểm tra cài đặt khóa lockfile sẽ tạo nền tảng tin cậy trước khi mở rộng Software Catalog, Software Templates, TechDocs, plugin DevOps và hệ thống danh tính.

## Tài liệu tham khảo

- [Backstage — Getting Started](https://backstage.io/docs/getting-started/)
- [Backstage — Create a Backstage App](https://backstage.io/docs/getting-started/create-an-app/)
- [Backstage — Configuration](https://backstage.io/docs/conf/)
- [Yarn — yarn install](https://yarnpkg.com/cli/install)
- [Yarn — Zero-Installs](https://yarnpkg.com/features/zero-installs)
- [Git — gitignore](https://git-scm.com/docs/gitignore)
- [Git — git add](https://git-scm.com/docs/git-add)
- [Git — git commit](https://git-scm.com/docs/git-commit)
