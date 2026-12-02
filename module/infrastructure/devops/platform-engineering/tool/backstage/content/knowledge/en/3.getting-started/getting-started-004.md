# Cài dependency và khởi chạy môi trường phát triển

> **Module:** `DEVOPS_BACKSTAGE`  
> **Chương:** Khởi tạo  
> **Bài học:** Cài dependency và khởi chạy môi trường phát triển  
> **Phạm vi:** Một ứng dụng Backstage dùng để xây dựng cổng thông tin lập trình viên (Internal Developer Portal), kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs; chuẩn bị cho việc phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

## Mục tiêu và kết quả mong đợi

Sau bài học, người học có thể:

1. Xác định đúng phiên bản Node.js, Yarn, Git và môi trường hệ điều hành cần cho **một repository Backstage cụ thể**.
2. Phân biệt việc **tạo ứng dụng Backstage lần đầu** với việc **cài lại dependency cho repository đã có**.
3. Đọc cấu trúc Yarn workspaces và sử dụng lockfile để cài dependency tái lập được.
4. Cấu hình địa chỉ frontend/backend cho máy phát triển, khởi chạy bằng `yarn start` và kiểm tra log hai tiến trình.
5. Nhận biết những thành phần hoạt động được ngay ở môi trường demo và những tính năng cần tích hợp thêm (Catalog nguồn Git, Software Templates, TechDocs, SSO).
6. Chẩn đoán các lỗi thường gặp: sai phiên bản Node/Yarn, thiếu package, lỗi lockfile, cổng bị chiếm, backend không kết nối được, cấu hình thiếu hoặc credential không hợp lệ.

**Đầu ra thực hành:** Truy cập được giao diện Backstage trên `http://localhost:3000`, xác định được backend chạy tại `http://localhost:7007` trong cấu hình mẫu, nhìn thấy log khởi tạo plugin và có một checklist tái hiện các bước setup. Các địa chỉ/cổng này là **giá trị mặc định trong hướng dẫn**, không phải ràng buộc bất biến của mọi dự án.

## 1. Hiểu những gì sẽ được chạy ở máy phát triển

Một Backstage app được khởi tạo theo mẫu chính thức thường là **monorepo Yarn**, bao gồm frontend React/TypeScript và backend Node.js/TypeScript. Backend cung cấp API, chạy plugin/module, đọc cấu hình và giao tiếp với các hệ thống khác. Trong bản demo standalone, cơ sở dữ liệu thường là **SQLite in-memory** để thuận tiện thử nghiệm; dữ liệu có thể mất khi dừng rồi khởi động lại ứng dụng.

~~~mermaid
flowchart TD
    Repo["Repository Backstage<br/>package.json + yarn.lock"] --> Yarn["Yarn install<br/>phụ thuộc theo workspace"]
    Yarn --> Start["yarn start"]
    Start --> Front["Frontend React/TypeScript<br/>localhost:3000"]
    Start --> Back["Backend Node.js/TypeScript<br/>localhost:7007"]
    Front -->|"HTTP/API request"| Back
    Back --> Db[("SQLite in-memory<br/>cho môi trường mẫu")]
    Back -. "Khi cấu hình tích hợp" .-> Git["GitHub/GitLab<br/>Catalog và Templates"]
    Back -. "Khi cấu hình plugin" .-> DevOps["CI/CD, cloud, Kubernetes,<br/>observability, TechDocs"]
~~~

Có hai trường hợp dễ nhầm:

- **Tạo mới:** `npx @backstage/create-app@latest` sinh ra repository và thường đã chạy một số thao tác cài dependency trong quá trình tạo app.
- **Dùng repository có sẵn:** clone/checkout mã nguồn, kiểm tra ràng buộc phiên bản rồi chạy `yarn install --immutable` để cài đúng các dependency đã được khóa trong `yarn.lock`.

Không cần cài PostgreSQL, SSO doanh nghiệp hay Kubernetes ngay chỉ để xem bản standalone demo. Những thành phần này xuất hiện khi chuyển từ lab sang môi trường gần production hoặc tích hợp thực tế.

## 2. Chuẩn bị môi trường và kiểm tra phiên bản

### 2.1. Công cụ thiết yếu

| Công cụ | Mục đích | Cách kiểm tra |
| --- | --- | --- |
| Git | Lấy mã nguồn, kiểm tra branch và các thay đổi | `git --version` |
| Node.js | Chạy toolchain frontend, backend và CLI Backstage | `node --version` |
| npm/npx | Thực thi CLI tạo app nếu khởi tạo từ đầu | `npm --version`, `npx --version` |
| Corepack | Quản lý Yarn theo phiên bản mà dự án yêu cầu, nếu có trong môi trường Node | `corepack --version` |
| Yarn | Cài dependency, thực thi script và quản lý workspaces | `yarn --version` |
| Trình duyệt | Mở portal để kiểm tra chức năng | Truy cập `http://localhost:3000` |
| Docker | **Tùy chọn** ở bài này; hữu ích cho database và tích hợp ở những bài sau | `docker --version` |

Tài liệu Backstage standalone hiện hành nêu **Node.js 24 hoặc 26** là các phiên bản được khuyến nghị cho luồng tạo app mới và mô tả Yarn 4.4.1 tại thời điểm tài liệu đó được cập nhật. Đây chỉ là **mốc tham khảo cho template mới**. Với repository đã tồn tại, hãy ưu tiên trường `engines`, `packageManager` trong `package.json`, file `.yarnrc.yml` và quy định phiên bản của dự án. Không tự nâng phiên bản runtime hoặc lockfile giữa một tác vụ cài đặt.

Ví dụ kiểm tra trong terminal Bash/zsh (macOS, Linux hoặc WSL):

~~~bash
git --version
node --version
npm --version
corepack --version
yarn --version
~~~

Nếu một lệnh không tìm thấy, hãy cài đúng công cụ đó theo tài liệu hệ điều hành, rồi **mở lại terminal** và kiểm tra. Khi Corepack chưa có, cần cài/khôi phục Corepack theo hướng dẫn chính thức tương ứng với bản Node; đừng mặc định mọi bản Node mới đều đóng gói sẵn công cụ này.

**Lưu ý Windows:** Một số dependency cần công cụ build native và hệ lệnh Unix. Khi phát triển trên Windows, nên chuẩn bị **WSL2 + bản phân phối Linux được hỗ trợ** để giảm chênh lệch môi trường; đặt source trong filesystem Linux của WSL để hoạt động file watching và cài package ổn định hơn. Có thể dùng VS Code Remote WSL hoặc IDE có tích hợp WSL. Với macOS, cần bộ công cụ dòng lệnh để build dependency native; với Linux cần compiler/toolchain phù hợp khi package yêu cầu.

### 2.2. Dung lượng, mạng và cổng

Quá trình tải package và biên dịch TypeScript/Rspack có thể cần đáng kể RAM, dung lượng lưu trữ và kết nối ổn định đến registry. Nếu làm việc sau proxy công ty, phải chuẩn bị cấu hình proxy/CA do tổ chức cung cấp. **Không vô hiệu hóa kiểm tra chứng chỉ TLS** để vượt qua lỗi mạng.

Kiểm tra khả năng kết nối đến registry/package host trước khi kết luận dependency bị hỏng; nếu mạng bị giới hạn, cần làm việc với người quản lý registry hoặc proxy. Cổng `3000` và `7007` trong ví dụ phải chưa bị tiến trình khác chiếm hoặc được thay đổi một cách nhất quán trong cấu hình.

## 3. Xác định đúng thư mục làm việc và Yarn workspaces

Đây là cấu trúc rút gọn thường gặp của một ứng dụng tạo bởi Backstage CLI:

~~~text
my-backstage-app/
├── package.json               # scripts, workspaces, packageManager/engines
├── yarn.lock                  # phiên bản dependency đã giải quyết
├── .yarnrc.yml                # cấu hình Yarn
├── .yarn/                     # thành phần quản lý của Yarn khi dự án dùng
├── app-config.yaml            # cấu hình Backstage dùng chung
├── app-config.local.yaml      # tùy chọn, override cục bộ; thường được ignore
├── catalog-info.yaml          # metadata mô tả app trong Catalog
└── packages/
    ├── app/                   # frontend React + TypeScript
    └── backend/               # backend Node.js + TypeScript
~~~

Tên và cách bố trí có thể khác trong repository tổ chức. Điểm quan trọng là chạy các lệnh cài và khởi động **từ root chứa `package.json` và `yarn.lock`**, trừ khi script của dự án hướng dẫn khác.

Ba file sau có vai trò khác nhau:

- `package.json` khai báo dependency, script và các ràng buộc runtime/package manager.
- `yarn.lock` khóa cây phiên bản đã giải quyết để các máy và CI có đầu vào nhất quán.
- `.yarnrc.yml` điều khiển hành vi Yarn như linker/registry/cache; không tùy tiện thay đổi để chữa lỗi cài đặt chưa rõ nguyên nhân.

**Yarn workspace** là package thành viên của monorepo. Cài plugin frontend vào đúng workspace frontend và dependency backend vào đúng workspace backend theo tài liệu plugin; không đưa toàn bộ plugin vào dependencies ở root chỉ vì đang đứng tại root.

Trong một repository hợp lệ, có thể khám phá:

~~~bash
yarn workspaces list
yarn why @backstage/core-plugin-api
~~~

Lệnh `yarn why` giúp kiểm tra package được phụ thuộc qua những đường nào. Tên workspace/command có thể phụ thuộc phiên bản Yarn, vì vậy nên đối chiếu với cấu hình thực tế.

## 4. Cài dependency đúng quy trình

### 4.1. Nhánh A — tạo ứng dụng Backstage mới

Chỉ thực hiện nhánh này khi **chưa có app** và muốn tạo lab riêng. Đứng trong thư mục cha dự định chứa dự án, rồi chạy:

~~~bash
npx @backstage/create-app@latest
~~~

CLI sẽ hỏi tên app. Chẳng hạn nhập `my-backstage-app`, công cụ tạo thư mục đó và sinh mã nguồn, dependency, config và một số nội dung demo. Theo hướng dẫn chính thức, wizard cũng thực hiện cài dependency và sinh kiểu TypeScript trong quá trình tạo. Khi hoàn tất:

~~~bash
cd my-backstage-app
yarn start
~~~

Nếu dự án được sinh với phiên bản Yarn đã được khóa, **không chạy** `yarn set version` theo một con số khác chỉ vì máy có Yarn mới hơn. Với luồng chuẩn bị môi trường từ đầu, tài liệu chính thức có thể hướng dẫn `corepack enable`; hãy kiểm tra phiên bản Yarn mà template thực sự yêu cầu rồi mới áp dụng.

**Vì sao không chạy `npm install` trong thư mục app vừa tạo?** Ứng dụng mẫu sử dụng Yarn workspaces và lockfile Yarn. Trộn package manager có thể tạo lockfile bổ sung, làm thay đổi cây dependency và gây khác biệt so với CI.

### 4.2. Nhánh B — cài dependency cho repository đã có

Đây là nhánh điển hình khi tham gia phát triển portal nội bộ đã được đội Platform khởi tạo.

~~~bash
# Đứng ở root của Backstage repository đã checkout.
git status
node --version
yarn --version

# Nếu môi trường yêu cầu kích hoạt Corepack, làm theo hướng dẫn dự án:
corepack enable

# Cài đúng dependency đã có trong yarn.lock.
yarn install --immutable
~~~

Ý nghĩa:

1. `git status` xác nhận bạn đang ở đúng repository và biết working tree có thay đổi hay không.
2. Kiểm tra `node --version`/`yarn --version` để đối chiếu với ràng buộc của repository; phiên bản máy cài có thể khác phiên bản dự án.
3. `corepack enable` có thể kích hoạt shim để chọn đúng Yarn theo cấu hình dự án; chỉ dùng khi Corepack có sẵn và cách này phù hợp với môi trường.
4. `yarn install --immutable` không cho phép quá trình install sửa `yarn.lock`. Nếu manifest và lockfile không nhất quán, lệnh dừng để người phát triển xử lý nguyên nhân.

Nếu bạn **chủ động thêm/nâng package**, hãy dùng lệnh `yarn add`/`yarn up` theo tài liệu Yarn và workspace tương ứng, cho phép cập nhật lockfile có chủ đích; sau đó review và commit cả `package.json` liên quan lẫn `yarn.lock`. `--immutable` phù hợp để xác nhận khả năng dựng lại từ lockfile hiện có, nhất là trong CI.

Tùy tình huống, kiểm tra mã nguồn sau cài:

~~~bash
yarn tsc
~~~

Đây là bước sinh/kiểm tra thông tin kiểu thường có trong app Backstage được tạo từ template. Chạy thêm `yarn lint` hoặc `yarn test` **nếu repository khai báo script phù hợp** và task yêu cầu; không suy rằng mọi repository có cùng tập script.

### 4.3. Dependency của plugin và dependency của ứng dụng

| Trường hợp | Nơi xem và cài | Lý do |
| --- | --- | --- |
| Thêm giao diện hiển thị Catalog hoặc plugin frontend | Workspace frontend, thường là `packages/app`, và các package plugin liên quan | React/UI cần dependency phù hợp với frontend |
| Thêm backend module gọi Git/CI/CD | Workspace backend, thường là `packages/backend` | Credential và kết nối bên ngoài được quản lý server-side |
| Tạo plugin riêng | Workspace `plugins/<plugin-name>` hoặc package chuyên biệt của repository | Plugin có vòng đời và dependency độc lập |
| Cài thư viện dùng chung | Shared package đúng mục đích | Tránh lặp logic; giảm phụ thuộc vòng |
| Cập nhật Backstage packages | Theo kế hoạch nâng cấp và công cụ chính thức | Các package Backstage thường cần giữ phiên bản tương thích |

Tài liệu cài một backend module đôi khi dùng dạng `yarn --cwd packages/backend add <tên-package>`; đây là **cú pháp minh họa**, phải thay tên package bằng package thật và xác minh tính tương thích trước khi chạy. Sau khi cài dependency **chưa chắc plugin đã được đăng ký** trong frontend/backend: vẫn cần thực hiện các bước cấu hình/đăng ký theo hướng dẫn của đúng phiên bản Backstage.

## 5. Cấu hình môi trường local

### 5.1. Vai trò của các file cấu hình

Backstage đọc cấu hình YAML. Với setup thông thường:

- `app-config.yaml` chứa cấu hình cơ sở: tiêu đề portal, frontend URL, backend URL, catalog/integrations khi được khai báo.
- `app-config.local.yaml` là override cho máy phát triển; app được tạo từ CLI thường đã thêm file này vào `.gitignore`. Tốt nhất không commit thông tin riêng tư từ file local.
- Các nguồn khác có thể được chỉ định bằng `--config` hoặc qua biến môi trường. Khi dùng cờ `--config`, hãy kiểm tra cách truyền **đầy đủ** file nền và file override theo tài liệu, vì tập file mặc định có thể không còn được tự tải.

Ví dụ cấu hình cốt lõi theo địa chỉ localhost:

~~~yaml
app:
  title: Developer Portal Lab
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen: 0.0.0.0:7007

organization:
  name: Platform Engineering Lab
~~~

Đây là **ví dụ minh họa cấu hình**, không phải hướng dẫn thay toàn bộ `app-config.yaml`: tệp do template tạo còn có cấu hình plugin, auth, Catalog và các cài đặt khác. Việc ghi đè cả file có thể khiến app lỗi vì thiếu những khóa đang được sử dụng.

Ví dụ một override an toàn trong `app-config.local.yaml`:

~~~yaml
app:
  title: Developer Portal - Local Lab
~~~

Do YAML được merge theo cấu trúc, ví dụ này chỉ thay tiêu đề, giữ các cấu hình còn lại của file nền. Bạn có thể đổi tiêu đề để xác nhận app thực sự đang đọc override; thay đổi các thông số khởi tạo thường cần khởi động lại tiến trình.

### 5.2. Biến môi trường và secret

Backstage hỗ trợ tham chiếu biến môi trường qua cú pháp `${VARIABLE_NAME}` hoặc thông qua khóa `$env`. Ví dụ một tích hợp Git provider **chỉ được bổ sung khi cần** và khi đã cung cấp token cho tiến trình backend:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Ở đây `GITHUB_TOKEN` là **tên biến**, không phải giá trị secret. Không lưu token thực trong bài tập, YAML version control, screenshot, log hoặc code React. Nếu biến chưa được cung cấp, giá trị cấu hình có thể vắng mặt và plugin tương ứng sẽ không hoạt động. Dùng cơ chế secrets của môi trường làm việc để truyền biến khi khởi chạy.

Phân biệt:

- **Metadata owner** trong Software Catalog giúp biết đội chịu trách nhiệm dịch vụ; nó **không** tự động cấp quyền.
- **Authentication** xác định người dùng; **authorization** quyết định họ được truy cập/thực hiện thao tác gì.
- Nhà cung cấp xác thực **Guest** có thể thuận tiện cho development nhưng chỉ dành cho môi trường development; cần cấu hình SSO và policy phù hợp trước khi triển khai thực tế.

Đối với cấu hình demo, chưa nhất thiết tích hợp GitHub/GitLab hay SSO. Hãy khởi chạy bản mặc định thành công trước rồi thêm từng tích hợp, để phân biệt lỗi setup cơ bản với lỗi tích hợp.

### 5.3. Địa chỉ frontend và backend phải nhất quán

Trong máy phát triển thông thường:

| Thành phần | Địa chỉ mặc định | Kiểm tra gì? |
| --- | --- | --- |
| Frontend | `http://localhost:3000` | Tải được trang Backstage, không bị lỗi bundle |
| Backend | `http://localhost:7007` | Tiến trình mở cổng, plugin khởi tạo; các API dùng auth hợp lệ |
| Catalog trong app | Giao diện `Catalog` | Hiển thị được demo entities hoặc trạng thái rỗng có giải thích |
| SQLite demo | Trong tiến trình backend | Backend truy cập database được khi khởi tạo |

Nếu chạy trong WSL, container, máy ảo hoặc máy từ xa, `localhost` có ý nghĩa theo **nơi trình duyệt và tiến trình thực sự chạy**. Có thể cần forward port hoặc chỉnh base URL/host binding. Không mở backend ra mạng công cộng khi chưa có xác thực, phân quyền và lớp bảo vệ thích hợp.

## 6. Khởi chạy Backstage trong chế độ phát triển

Đứng tại root của repository có script tương ứng:

~~~bash
yarn start
~~~

Theo template standalone hiện hành, lệnh này chạy **hai tiến trình frontend và backend** trong cùng cửa sổ terminal, log có thể được gắn nhãn `[0]`/`[1]`. Chờ quá trình tải module, biên dịch frontend và khởi tạo backend plugin hoàn thành. Những dòng thông báo thường gặp:

~~~text
[0] ... Rspack compiled successfully
[1] ... backend ... plugin initialization ...
~~~

Đây là **dạng thông điệp minh họa**; log thực tế thay đổi theo phiên bản và plugin đã cài. Ở một số template cũ, frontend có thể dùng webpack và thông báo khác; điều cần xác định là quá trình build thành công và cả frontend lẫn backend còn chạy.

Mở trình duyệt:

~~~text
http://localhost:3000
~~~

Giao diện Backstage sẽ hiện thông tin demo; nếu trình duyệt không tự mở, hãy nhập địa chỉ thủ công. Trong nhiều template:

- **Frontend** phục vụ trang React, có tự cập nhật khi lưu code thông qua dev server/hot reload.
- **Backend** chạy Node.js, khởi tạo plugin và thường tự khởi động lại khi phát hiện thay đổi code backend.
- **SQLite in-memory** hỗ trợ demo nhưng không phải nơi lưu dữ liệu dài hạn; việc dừng rồi chạy lại có thể làm mất dữ liệu thử nghiệm.

Để dừng app, chọn terminal đang chạy `yarn start` và nhấn **Ctrl+C**. Không cần xóa dependency, lockfile hoặc cache chỉ để dừng app.

### 6.1. Các bước xác minh có thể quan sát được

Thực hiện theo thứ tự:

1. **Terminal:** Không có lỗi fatal; frontend build thành công; backend thông báo plugin khởi tạo và listen trên địa chỉ/port đã cấu hình.
2. **Trình duyệt:** Trang `http://localhost:3000` có thể tải; mở Developer Tools → Console để phát hiện lỗi JavaScript, và Network để xem request lỗi.
3. **Luồng app → backend:** Tương tác với một trang có gọi backend, ví dụ Catalog; quan sát request tương ứng ở Network và log backend.
4. **Các tính năng mẫu:** Kiểm tra menu Catalog hoặc chức năng đã có trong template. Software Templates, TechDocs và tích hợp Git provider có thể yêu cầu cấu hình thêm, quyền truy cập và nguồn dữ liệu thực.
5. **Khả năng sửa nhanh:** Thay đổi một giá trị không nhạy cảm trong `app-config.local.yaml` hoặc nội dung UI mẫu nếu bạn có quyền sửa lab, rồi kiểm tra hiệu lực theo yêu cầu reload/restart.

Có thể kiểm tra frontend đã trả phản hồi HTTP từ một terminal khác:

~~~bash
curl -I http://localhost:3000
~~~

Tùy cách phục vụ, có thể nhận `200` hoặc mã chuyển hướng hợp lệ. Đối với backend, **không dùng `curl http://localhost:7007/` rồi kết luận lỗi nếu trả 404**: root path chưa chắc có route. Muốn đánh giá sức khỏe backend, dùng endpoint health/API được **chính dự án** khai báo hoặc xem trạng thái khởi tạo của plugin, với xác thực thích hợp.

### 6.2. Nhận biết tín hiệu reload và cấu hình

Khi đổi một React component, dev server thường xây lại phần frontend. Khi đổi backend code, tiến trình backend có thể restart. Nhưng khi đổi biến môi trường hoặc config được tải tại lúc khởi động, nên **dừng và chạy lại** để chắc chắn cấu hình mới có hiệu lực. Lỗi không biến mất sau hot reload không đồng nghĩa dependency hỏng.

## 7. Quy trình làm việc lặp lại hằng ngày

Một vòng phát triển an toàn và có thể tái hiện:

~~~mermaid
flowchart TD
  A["Checkout đúng branch"] --> B["Kiểm tra Node/Yarn theo repo"]
  B --> C["yarn install --immutable<br/>nếu môi trường chưa cài hoặc lock thay đổi"]
  C --> D["yarn start"]
  D --> E["Kiểm tra frontend, backend và logs"]
  E --> F["Sửa code/config một phạm vi nhỏ"]
  F --> G["Hot reload hoặc restart phù hợp"]
  G --> H["Kiểm tra tính năng và lỗi"]
  H --> I["Review diff / chạy check dự án"]
  I --> J["Commit/PR để review"]
~~~

Không bắt buộc chạy lại `yarn install` sau mỗi lần sửa TypeScript/React nếu dependency không đổi. Ngược lại, sau khi checkout nhánh có thay đổi `package.json` hoặc `yarn.lock`, cần cài lại dependency theo lockfile mới.

Khi một đồng đội gặp lỗi không tái hiện được, thu thập dữ kiện tối thiểu: phiên bản Node/Yarn, branch/commit, thay đổi trong lockfile, script đã chạy, đoạn lỗi đầu tiên trong log và hệ điều hành. Không gửi nguyên file cấu hình chứa secret hoặc toàn bộ log có token lên ticket công khai.

## 8. Lỗi thường gặp và cách xử lý có hệ thống

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và hướng xử lý |
| --- | --- | --- |
| `node`/`yarn` không nhận diện | Chưa cài hoặc PATH chưa cập nhật | Kiểm tra phiên bản, Corepack, mở terminal mới; cài đúng bản dự án cần |
| `Unsupported engine` / `EBADENGINE` | Node không thuộc phiên bản hỗ trợ | Đối chiếu `package.json`, yêu cầu Backstage và toolchain; chọn phiên bản được hỗ trợ |
| `yarn install --immutable` thất bại | `package.json` và `yarn.lock` không khớp, hoặc lockfile bị thay đổi | Xem `git diff` và lỗi resolver; sửa manifest/lockfile theo quy trình review |
| Package không tải được, timeout, TLS error | Registry/proxy/CA/network lỗi | Kiểm tra kết nối và cấu hình registry/CA của tổ chức; không bỏ kiểm tra TLS |
| Native addon không biên dịch | Thiếu compiler/toolchain hoặc Node ABI không tương thích | Kiểm tra Node, hệ điều hành và yêu cầu package; cài build tools cần thiết |
| Frontend báo `EADDRINUSE`/port đã dùng | Một dev server khác đang giữ port `3000` | Xác định tiến trình đang chiếm port; dừng đúng tiến trình hoặc đổi cổng nhất quán |
| Backend báo `EADDRINUSE` | Cổng `7007` đang được dùng | Kiểm tra process/port và cấu hình listen; tránh dừng tiến trình không liên quan |
| Trang web mở nhưng API thất bại | Backend chưa chạy, URL sai, proxy/route thiếu | Kiểm tra log backend, `backend.baseUrl` và Network trong trình duyệt |
| HTTP 401/403 ở Catalog hoặc integration | Chưa đăng nhập, thiếu token hoặc không có quyền | Kiểm tra auth provider, identity mapping, policy và quyền của integration; không bỏ qua auth |
| `ECONNREFUSED`/timeout từ backend | Dịch vụ ngoài, database hoặc DNS không thể kết nối | Kiểm tra host, port, mạng, config; xem log lỗi kết nối ban đầu |
| Backend khởi tạo plugin thất bại | Cấu hình bắt buộc thiếu, package/module không tương thích | Đọc tên plugin ở stack/log; đối chiếu package và config schema |
| UI hiển thị nhưng Catalog trống | Chưa có nguồn entity hoặc location không ingest được | Xem cấu hình Catalog, nguồn metadata, quyền truy cập và trạng thái ingestion |
| TechDocs báo chưa có tài liệu | Chưa cấu hình nguồn docs, generator/publisher hoặc entity annotation | Kiểm tra chuỗi `docs as code` theo hướng dẫn TechDocs của môi trường |
| Software Templates không tạo được repo | Action/provider chưa cấu hình hoặc credential thiếu quyền | Kiểm tra action, provider integration, permission policy và log backend |
| Đổi config nhưng giao diện không đổi | File override chưa được load hoặc config chỉ đọc khi khởi động | Kiểm tra thứ tự config và restart ứng dụng |
| Chạy lại nhưng mất dữ liệu demo | SQLite dạng in-memory không bền vững | Hiểu giới hạn demo; chuyển sang database bền vững khi bài học/triển khai yêu cầu |

### 8.1. Kiểm tra cổng và process

Trên Linux/WSL:

~~~bash
ss -ltn
~~~

Trên macOS có thể dùng:

~~~bash
lsof -nP -iTCP:3000 -sTCP:LISTEN
lsof -nP -iTCP:7007 -sTCP:LISTEN
~~~

Trên Windows PowerShell có thể dùng:

~~~powershell
Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 7007 -ErrorAction SilentlyContinue
~~~

Chỉ dừng process khi đã biết nó thuộc phiên chạy Backstage của mình. Đừng dùng lệnh kill tất cả tiến trình Node trên máy có nhiều dịch vụ đang phát triển.

### 8.2. Kiểm tra trạng thái dependency

Trước khi xóa cache hoặc cài lại toàn bộ, thu hẹp nguyên nhân:

~~~bash
git status
git diff -- package.json yarn.lock
yarn --version
yarn workspaces list
yarn tsc
~~~

`git diff` cho biết có thay đổi ngoài ý muốn ở manifest/lockfile; `yarn workspaces list` cho biết Yarn nhìn thấy package nào; `yarn tsc` có thể chỉ ra lỗi kiểu. Khi một dependency báo sai phiên bản, đọc dòng lỗi cụ thể trước khi quyết định nâng/cài lại. Hạn chế thao tác xóa hàng loạt `node_modules`, `.yarn` hoặc lockfile vì có thể che mất nguyên nhân và phá trạng thái working tree.

### 8.3. Phân loại lỗi theo lớp

Một cách chẩn đoán nhanh:

- **Trước khi `yarn install` hoàn thành:** thường liên quan runtime, registry, lockfile, package manager hoặc native dependency.
- **Sau install nhưng trước khi server sẵn sàng:** thường liên quan TypeScript/bundler, cấu hình, plugin/module, database hoặc port.
- **Trang mở nhưng tính năng lỗi:** thường liên quan API, quyền, token tích hợp, location của Catalog hoặc pipeline Docs/Templates.
- **Chỉ lỗi khi truy cập từ máy khác:** thường liên quan network namespace, base URL, host binding, reverse proxy hoặc TLS.

Hướng kiểm tra cần đi từ **thông báo lỗi đầu tiên** và cấu hình nguồn, không sửa đồng thời nhiều thông số khiến kết quả khó đánh giá.

## 9. Bài thực hành: dựng một Backstage lab kiểm chứng được

**Bối cảnh:** Đội Platform chuẩn bị phát triển portal DEVOPS_BACKSTAGE. Bạn nhận một repository Backstage đã được tạo sẵn hoặc muốn dựng lab mới để khảo sát cách vận hành Catalog, Software Templates và TechDocs.

### 9.1. Kịch bản A: tiếp nhận repository đã có

1. Checkout một branch làm việc phù hợp, xác định root có `package.json`, `yarn.lock` và `packages/`.
2. Đọc ràng buộc Node/Yarn từ file cấu hình và kiểm tra lệnh phiên bản.
3. Chạy `yarn install --immutable`. Ghi nhận log hoàn tất mà không phải sửa `yarn.lock`.
4. Chạy `yarn tsc` nếu script có trong dự án. Khắc phục lỗi phát hiện từ môi trường trước khi sửa code nghiệp vụ.
5. Tạo `app-config.local.yaml` với override tiêu đề không nhạy cảm, giữ nguyên những khóa cần thiết từ cấu hình gốc.
6. Chạy `yarn start`, mở `http://localhost:3000`, xác nhận backend theo cấu hình và kiểm tra tính năng Catalog cơ bản.
7. Dừng bằng Ctrl+C, chạy lại và ghi nhận sự khác biệt giữa dữ liệu in-memory và cấu hình lưu trong file.
8. Viết ngắn một hướng dẫn tái hiện: phiên bản tool, lệnh đã dùng, URL, lỗi nếu có và cách khắc phục.

### 9.2. Kịch bản B: tạo app mới cho học tập

1. Chuẩn bị Node/Yarn theo hướng dẫn tạo Backstage app chính thức.
2. Chạy `npx @backstage/create-app@latest` tại thư mục cha; đặt tên lab và chờ wizard hoàn tất.
3. Chuyển đến thư mục app, đọc cấu trúc workspaces và phân biệt `packages/app` với `packages/backend`.
4. Chạy `yarn start` và kiểm tra trang demo, log backend.
5. Thử thay tiêu đề portal bằng cấu hình local rồi xác nhận kết quả.
6. Liệt kê những tích hợp **chưa có** ở app demo, ví dụ Git organization thực, provider SSO, TechDocs publisher hoặc CI/CD provider; mô tả nguồn secret và quyền cần thiết trước khi kết nối.

### 9.3. Tiêu chí đánh giá

| Tiêu chí | Hoàn thành khi |
| --- | --- |
| Môi trường | Giải thích được lý do chọn bản Node/Yarn và chứng minh các phiên bản đang chạy |
| Dependency | Install thành công theo lockfile, không phát sinh lockfile thứ hai |
| Startup | Có log frontend/backend, truy cập được UI và xác minh ít nhất một tương tác API phù hợp |
| Cấu hình | Có override cục bộ an toàn, không commit secret |
| Vận hành local | Dừng/chạy lại đúng cách, giải thích giới hạn SQLite in-memory |
| Chẩn đoán | Phân biệt được lỗi port, dependency, backend, authentication và integration |
| Liên hệ mục tiêu portal | Nêu được nơi Catalog, Software Templates, TechDocs và plugin sẽ được cấu hình/tích hợp |

**Bài tập mở rộng:** Tự đặt giả thuyết nếu backend không chạy nhưng frontend vẫn biên dịch thành công. Dựa trên sơ đồ ở mục 1, giải thích vì sao UI có thể tải được nhưng dữ liệu Catalog không hiển thị; xác nhận bằng log backend và tab Network. Không cần cấu hình SSO production hoặc cấp token thật để hoàn thành bài này.

## 10. Checklist trước khi chuyển sang các bài phát triển plugin

- [ ] Tôi biết đây là app **đã tồn tại** hay app **tạo mới**, và luôn chạy lệnh ở đúng root.
- [ ] Tôi kiểm tra phiên bản Node/Yarn theo `package.json`, `packageManager`, `engines` và cấu hình Yarn nếu có.
- [ ] Tôi hiểu tác dụng của `yarn.lock` và lý do dùng `yarn install --immutable`.
- [ ] Tôi xác định đúng frontend workspace, backend workspace và biết cách kiểm tra dependency.
- [ ] Tôi khởi chạy được `yarn start`, nhận ra log frontend và backend.
- [ ] Tôi mở được portal local và quan sát được một request UI → backend.
- [ ] Tôi biết `app-config.yaml` và `app-config.local.yaml` được dùng như thế nào.
- [ ] Tôi hiểu tại sao cần giữ token Git, CI/CD, SSO ở phía server hoặc nguồn secret an toàn.
- [ ] Tôi phân biệt bản standalone demo/SQLite in-memory với kiến trúc production/PostgreSQL.
- [ ] Tôi hiểu các bước còn cần thực hiện để bật Catalog doanh nghiệp, Software Templates, TechDocs và plugin tích hợp.
- [ ] Tôi chẩn đoán được lỗi cơ bản bằng log, Network, phiên bản công cụ và trạng thái cổng.
- [ ] Tôi có thể đưa cho đồng đội một bộ bước tái hiện đủ để họ dựng cùng môi trường.

Hoàn thành các mục trên giúp người học bước vào phát triển plugin, tích hợp hệ thống DevOps và quản lý danh tính trên một nền tảng local đã biết rõ cách hoạt động, thay vì mất thời gian nhầm lẫn lỗi công cụ với lỗi nghiệp vụ.

## Tài liệu tham khảo

1. [Backstage — Standalone Installation](https://backstage.io/docs/getting-started/): yêu cầu môi trường, tạo app, cấu trúc và lệnh `yarn start`.
2. [Backstage — Local development](https://backstage.io/docs/golden-path/create-app/local-development/): hai tiến trình, frontend/backend, cổng mặc định, reload và SQLite.
3. [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): `app-config.yaml`, override, cấu hình qua môi trường và secret.
4. [Backstage — Static Configuration](https://backstage.io/docs/conf/): nguyên tắc nạp cấu hình nhiều môi trường.
5. [Backstage — Guest Authentication Provider](https://backstage.io/docs/auth/guest/provider/): giới hạn sử dụng guest auth trong development.
6. [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/): các bước build dependency, type definitions và runtime phù hợp khi đi tiếp tới containerization.
7. [Yarn CLI Reference](https://yarnpkg.com/cli) và [Node.js documentation](https://nodejs.org/en/learn): cách cài dependency và quản lý toolchain.

> **Ghi nhớ khi áp dụng:** Hướng dẫn Backstage và template có thể thay đổi theo phiên bản. Trước khi chạy lệnh có tác động lên dependency hoặc cấu hình dự án của đội, luôn đối chiếu version được khóa, các script thực tế và tài liệu ứng với repository đang sử dụng.
