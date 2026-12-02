# Khởi tạo ứng dụng Backstage bằng công cụ `create-app` chính thức

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích `@backstage/create-app` tạo ra những gì và vai trò của ứng dụng khởi tạo trong hệ sinh thái **DEVOPS_BACKSTAGE**.
- Chuẩn bị môi trường Node.js, trình quản lý gói, Git và terminal phù hợp trước khi chạy trình tạo dự án.
- Tạo một Backstage developer portal mới bằng lệnh chính thức `npx @backstage/create-app@latest`, cài phụ thuộc và chạy ứng dụng tại máy phát triển.
- Nhận diện cấu trúc frontend, backend, tệp cấu hình và các điểm mở rộng để tiếp tục học **Software Catalog**, metadata sở hữu, **Software Templates**, **TechDocs** và plugin tích hợp DevOps.
- Kiểm tra kết quả, xử lý các lỗi thường gặp và phân biệt ứng dụng chạy ở máy cá nhân với một cổng thông tin sẵn sàng cho môi trường production.

## 1. `create-app` là gì?

**Backstage** là nền tảng mã nguồn mở để xây dựng *internal developer portal* (cổng thông tin dành cho lập trình viên). Trong bài này, chúng ta khởi tạo ứng dụng nền tảng cho module **DEVOPS_BACKSTAGE**: một portal sau đó có thể kết hợp Software Catalog, thông tin ownership, Software Templates, TechDocs, plugin, hệ thống DevOps và cơ chế danh tính thành trải nghiệm tự phục vụ.

Gói **`@backstage/create-app`** là công cụ khởi tạo ứng dụng được dự án Backstage cung cấp. Công cụ này tạo một repository khởi điểm chứa các phần cần thiết để lập trình viên phát triển một bản triển khai Backstage riêng cho tổ chức. Thay vì tự ghép từng thư viện, cấu hình frontend, backend và môi trường build ngay từ đầu, bạn sử dụng bộ khung tương thích do công cụ sinh ra rồi tùy biến dần.

| Việc `create-app` giúp thực hiện | Việc bạn vẫn phải thực hiện sau khi khởi tạo |
| --- | --- |
| Sinh bộ khung ứng dụng Backstage với cấu trúc dự án, cấu hình và tập phụ thuộc cơ bản. | Xác định dịch vụ cần quản lý, nhóm sở hữu, quy ước đặt tên và nguồn dữ liệu Catalog thực tế. |
| Chuẩn bị mã nguồn frontend/backend và các script phát triển tùy phiên bản. | Cấu hình xác thực, phân quyền và tích hợp Git, CI/CD, cloud, monitoring theo môi trường tổ chức. |
| Cung cấp điểm bắt đầu cho plugin, templates và TechDocs. | Xây dựng template nghiệp vụ, viết tài liệu, cài đặt plugin cần thiết và quản lý secret. |
| Cho phép chạy và khám phá Backstage ở máy cá nhân. | Thiết kế hạ tầng production, database, giám sát, backup, bảo mật và quy trình phát hành. |

**Phân biệt:** `@backstage/create-app` tạo **ứng dụng Backstage portal**; nó không phải công cụ tạo một microservice nghiệp vụ thông qua Software Templates. Khi đã có portal, người dùng có thể chọn một Software Template trên chính portal đó để tạo repository hoặc dịch vụ mới theo quy trình do tổ chức định nghĩa.

```mermaid
flowchart TD
    A[Máy phát triển có Node.js và Git] --> B[npx @backstage/create-app@latest]
    B --> C[Repository ứng dụng Backstage]
    C --> D[Frontend / packages/app]
    C --> E[Backend / packages/backend]
    C --> F[Cấu hình / app-config.yaml]
    D --> G[Chạy portal tại máy phát triển]
    E --> G
    F --> G
    G --> H[Phát triển Catalog, Templates, TechDocs, plugin]
    H --> I[Triển khai theo tiêu chuẩn tổ chức]
```

## 2. Chuẩn bị môi trường

### 2.1. Hệ điều hành và terminal

Tài liệu thực hành sử dụng câu lệnh shell theo môi trường **Linux/macOS**. Nếu làm việc trên **Windows**, nên sử dụng **WSL 2** với một bản phân phối Linux được hỗ trợ; chạy các câu lệnh bên trong terminal WSL và lưu dự án trên filesystem Linux, chẳng hạn `~/projects`, để hạn chế vấn đề quyền file và hiệu năng I/O. Một số phiên bản/công cụ build cũng có thể chạy trực tiếp trên Windows, nhưng các hướng dẫn và phụ thuộc native của Backstage thường được kiểm nghiệm thuận lợi hơn trong môi trường Unix-like.

Trước khi bắt đầu, cần có:

| Thành phần | Mục đích | Cách kiểm tra |
| --- | --- | --- |
| **Node.js** ở phiên bản LTS được bản Backstage bạn chọn hỗ trợ | Chạy công cụ tạo dự án, frontend và backend. | `node --version` |
| **npm/npx** đi cùng Node.js | Tải và chạy `@backstage/create-app` từ npm registry. | `npm --version` và `npx --version` |
| **Git** | Quản lý mã nguồn, version lockfile và lịch sử thay đổi. | `git --version` |
| **Yarn** phù hợp với dự án được tạo | Quản lý workspace và chạy scripts; tùy bản template. | `yarn --version` sau khi thiết lập theo `packageManager` |
| **Terminal**, kết nối npm registry và dung lượng đĩa phù hợp | Tải dependency và chạy ứng dụng local. | Kiểm tra mạng, proxy và quyền ghi thư mục làm việc. |

Không nên đoán một số phiên bản Node.js/Yarn cố định cho mọi thời điểm. Backstage và hệ sinh thái Node thay đổi theo phiên bản. Trước khi tạo dự án, **đối chiếu yêu cầu phiên bản trong hướng dẫn Getting Started chính thức của Backstage** và dùng bản LTS tương thích. Trình quản lý phiên bản Node như `nvm` giúp chuyển phiên bản khi cần.

Chạy các lệnh kiểm tra trong terminal:

```bash
node --version
npm --version
npx --version
git --version
```

Nếu sử dụng **Corepack** để kích hoạt phiên bản Yarn mà dự án khai báo, có thể kiểm tra:

```bash
corepack --version
```

Corepack không được đóng gói giống nhau ở mọi bản phân phối Node.js; nếu không có lệnh này, cần cài/thiết lập Corepack theo hướng dẫn tương ứng với phiên bản Node và chính sách môi trường. Không tùy tiện cài một bản Yarn toàn cục không khớp với trường `packageManager` của dự án.

Trên một số hệ thống, phụ thuộc Node.js có thành phần **native** cần toolchain biên dịch (ví dụ Python, compiler, `make` và thư viện hệ thống). Chỉ cài chúng khi hướng dẫn nền tảng hoặc thông báo lỗi thực tế chỉ ra yêu cầu; danh sách cụ thể phụ thuộc hệ điều hành, kiến trúc CPU và phiên bản package.

### 2.2. Chuẩn bị thư mục làm việc

Chọn một thư mục có quyền ghi và đủ dung lượng. Ví dụ:

```bash
mkdir -p ~/projects/backstage-lab
cd ~/projects/backstage-lab
```

Trong hướng dẫn này, ta sẽ đặt tên ứng dụng mẫu là **`dev-portal`**. Đây là tên minh họa của repository Backstage, không phải tên cố định của nền tảng hoặc tên bắt buộc của doanh nghiệp. Nếu đang làm trong repository có sẵn, không chạy công cụ tạo app lên nơi chứa mã nguồn quan trọng khi chưa xác định rõ thư mục đích.

## 3. Tạo ứng dụng bằng lệnh chính thức

Từ thư mục cha mà bạn muốn đặt project, chạy:

```bash
npx @backstage/create-app@latest
```

`npx` tải/chạy công cụ khởi tạo từ npm registry; `@backstage/create-app` là tên package; `@latest` yêu cầu bản phát hành mới nhất được gắn nhãn `latest` tại thời điểm chạy. Khi npm hỏi có cho phép cài package để thực thi không, hãy xác nhận sau khi kiểm tra đúng tên package và nguồn registry.

Trình tạo ứng dụng chạy tương tác. Tùy phiên bản, nó yêu cầu tên ứng dụng, có thể hỏi thêm tùy chọn, tạo thư mục và cài dependency. Khi được hỏi tên, nhập:

```text
dev-portal
```

Tên dự án cần hợp lệ theo quy ước package và filesystem của tool; dùng chữ thường và dấu gạch nối là lựa chọn dễ quản lý. Chờ quá trình sinh tệp và cài đặt kết thúc, đọc thông báo cuối của công cụ để biết hướng dẫn chạy ứng dụng tương ứng với chính phiên bản được tạo.

**Lưu ý về tính tái lập:** `@latest` thuận tiện khi học và bắt đầu dự án mới, nhưng có thể thay đổi qua thời gian. Trong tài liệu tự động hóa hoặc quy trình tổ chức, nên ghi lại phiên bản `@backstage/create-app` đã sử dụng, đồng thời commit lockfile của ứng dụng. Nếu một nhóm cần tạo cùng một bộ khung tại các thời điểm khác nhau, họ có thể chủ động chọn cùng một phiên bản package thay vì luôn chạy `@latest`.

### 3.1. Kiểm tra công cụ sinh đúng dự án

Sau khi lệnh hoàn tất:

```bash
cd dev-portal
ls
```

Thông thường bạn sẽ thấy `package.json`, tệp khóa phụ thuộc, `app-config.yaml`, thư mục `packages/` và những thư mục/tệp khác tùy phiên bản. Không coi sự hiện diện của mọi tên tệp ví dụ trong tài liệu là điều kiện bắt buộc; **cấu trúc chính xác phụ thuộc phiên bản template**.

Kiểm tra cấu hình gói đã sinh:

```bash
node -p 'require("./package.json").name'
node -p 'require("./package.json").packageManager'
node -p 'JSON.stringify(require("./package.json").scripts, null, 2)'
```

Ba lệnh giúp xác định tên package, trình quản lý gói và các script có sẵn. Lệnh thứ hai có thể in `undefined` nếu template không khai báo trường `packageManager`; khi đó cần làm theo tài liệu/hướng dẫn hiển thị của đúng bản vừa tạo.

### 3.2. Vì sao không cần viết thủ công tất cả dependency?

Backstage gồm nhiều package frontend/backend có quan hệ phiên bản với nhau. Công cụ tạo dự án chuẩn bị bộ cấu hình cơ sở để các package này vận hành cùng nhau. Việc tự ý thay đồng loạt phiên bản thư viện, xóa lockfile hoặc trộn trình quản lý gói ngay sau khi khởi tạo dễ gây lỗi liên quan tới dependency và workspace. Hãy khởi động thành công bộ khung ban đầu trước khi bắt đầu tích hợp mới.

## 4. Đọc cấu trúc ứng dụng được sinh ra

Một bố cục Backstage điển hình có các thành phần sau (tên tệp con có thể khác theo thế hệ frontend/backend):

```text
dev-portal/
├── package.json                 # Metadata, scripts, workspaces
├── yarn.lock                    # Lockfile nếu project dùng Yarn
├── app-config.yaml              # Cấu hình chung
├── app-config.production.yaml   # Cấu hình production, nếu template tạo sẵn
├── packages/
│   ├── app/                     # Ứng dụng web / giao diện
│   │   └── src/
│   └── backend/                 # API và tích hợp server
│       └── src/
├── plugins/                     # Plugin nội bộ, nếu có
└── ...                          # Các thư mục/tệp khác theo phiên bản
```

| Thành phần | Vai trò | Bạn sẽ mở rộng gì trong DEVOPS_BACKSTAGE? |
| --- | --- | --- |
| `packages/app` | Frontend, router, trang và thành phần giao diện cho người dùng. | Hiển thị trang Catalog, Template, TechDocs, plugin và điều hướng portal. |
| `packages/backend` | Backend plugin, API, kết nối hệ thống, tác vụ xử lý phía server. | Cấu hình plugin backend, tích hợp Git/CI/CD, xử lý catalog và các tác vụ cần credential. |
| `app-config.yaml` và các tệp cấu hình theo môi trường | Khai báo URL, thông số plugin, Catalog, auth, backend và dịch vụ tích hợp. | Trỏ tới hệ thống nội bộ, điều chỉnh URL dev/production, cấu hình provider và nguồn dữ liệu. |
| `package.json` | Xác định script, dependency, workspace và trình quản lý gói. | Chạy ứng dụng, build, kiểm thử và quản lý nâng cấp. |
| `yarn.lock` hoặc lockfile tương ứng | Chốt phiên bản dependency đã được giải quyết. | Giữ các môi trường cài đặt nhất quán khi làm việc nhóm/CI. |
| `plugins/` (nếu có) | Nơi đặt plugin do tổ chức phát triển trong monorepo. | Xây dựng giao diện hoặc backend logic riêng theo nhu cầu nhóm nền tảng. |

Ở các bản Backstage hiện đại, phần backend thường được tổ chức theo **backend system và plugin modules**; tài liệu cũ có thể minh họa cách khai báo plugin khác với bộ khung mới. Khi sửa mã, hãy dựa vào cấu trúc thực tế của project đã sinh và tài liệu cho phiên bản đó, tránh sao chép máy móc ví dụ từ một thế hệ API khác.

Sơ đồ đường đi yêu cầu khi portal hoạt động:

```mermaid
flowchart LR
    U[Trình duyệt / lập trình viên] --> W[Frontend Backstage]
    W --> B[Backend Backstage]
    B --> C[Catalog / Templates / Auth / TechDocs]
    C --> X[Git, CI/CD, hệ thống DevOps]
    B --> DB[(Database/cấu hình tùy môi trường)]
```

Frontend là nơi người dùng thao tác; backend thực thi API và tích hợp. Các plugin có thể cần cả hai phần. Một trang Catalog hiển thị được không có nghĩa là kết nối tới mọi hệ thống DevOps đã được cấu hình.

## 5. Cài dependency và chạy Backstage tại máy phát triển

### 5.1. Chọn đúng trình quản lý gói

Tại thư mục `dev-portal`, đọc trường `packageManager` hoặc hướng dẫn của công cụ tạo app. Nhiều bộ khung Backstage sử dụng **Yarn**. Nếu project khai báo một phiên bản Yarn qua `packageManager` và máy có Corepack, bạn có thể kích hoạt shim:

```bash
corepack enable
yarn --version
```

Nếu hệ thống không cho phép `corepack enable` hoặc Node.js không cung cấp Corepack, thiết lập Yarn tương ứng với dự án theo hướng dẫn chính thức của trình quản lý gói. Tránh dùng `npm install` để thay thế cho việc cài dependency bằng Yarn trong một repository đang sử dụng `yarn.lock`, vì hành động đó có thể tạo lockfile thứ hai và làm sai lệch độ tái lập.

Thông thường `create-app` đã có bước cài đặt dependencies. Nếu bước đó được bỏ qua hoặc thất bại sau khi tạo tệp, có thể chạy lại từ thư mục dự án:

```bash
yarn install
```

Không xóa lockfile để vượt lỗi cài đặt; trước tiên kiểm tra phiên bản Node, Yarn, npm registry, proxy và nguyên nhân thực tế xuất hiện trong log.

### 5.2. Khởi động chế độ phát triển

Đối với bộ khung có script `dev`, khởi động bằng:

```bash
yarn dev
```

Tùy phiên bản template, lệnh `dev` có thể chạy đồng thời frontend và backend. Nếu `package.json` của bản bạn vừa tạo không có script `dev`, hãy dùng **các script mà project thực sự khai báo**. Một số bộ khung cung cấp hai tiến trình riêng:

```bash
# Terminal 1, tại thư mục dev-portal
yarn start
```

```bash
# Terminal 2, cũng tại thư mục dev-portal
yarn start-backend
```

Ví dụ hai terminal chỉ áp dụng nếu `start` và `start-backend` có mặt trong scripts của dự án. Không chạy cả `yarn dev` và hai lệnh tương đương cùng lúc vì có thể gây tranh chấp cổng mạng. Giữ terminal đang chạy để quan sát log; dùng `Ctrl+C` khi muốn dừng môi trường phát triển.

### 5.3. Mở giao diện và kiểm tra backend

Ở cấu hình local thường gặp, frontend phục vụ tại:

```text
http://localhost:3000
```

Backend thường có địa chỉ cơ sở:

```text
http://localhost:7007
```

Đây là giá trị phổ biến trong bộ khung Backstage, **không phải cổng bắt buộc**. Kiểm tra `app.baseUrl`, `backend.baseUrl`, cấu hình lắng nghe cổng và thông báo trong log để biết URL thực tế. Nếu chạy trong container, WSL hoặc môi trường từ xa, cần lưu ý cách ánh xạ cổng và chính sách truy cập.

Hãy xác nhận tối thiểu:

1. Terminal khởi động không có lỗi khiến frontend/backend dừng; các tiến trình ở trạng thái sẵn sàng phục vụ.
2. Trình duyệt mở được trang Backstage tại địa chỉ frontend được cấu hình.
3. Giao diện hiển thị điều hướng, và ít nhất một tính năng mẫu như Catalog hoặc trang nội dung có thể tải dữ liệu theo cấu hình của bản template.
4. Nếu app yêu cầu đăng nhập hoặc có bước chọn phương thức xác thực, làm theo cấu hình phát triển được sinh ra. **Không giả định có sẵn tài khoản quản trị hay quyền production.**
5. Kiểm tra console trình duyệt và log backend khi có lỗi, đối chiếu URL frontend–backend nếu xuất hiện lỗi CORS hoặc không gọi được API.

Với các phiên bản sử dụng mặc định cơ chế auth cho API, việc gọi thẳng một endpoint backend bằng `curl` có thể trả `401/403` vì thiếu thông tin xác thực. Đó không nhất thiết là dấu hiệu ứng dụng chưa chạy. Hãy đánh giá trạng thái kết nối qua log và luồng truy cập thực tế của frontend, rồi dùng công cụ API có credential thích hợp khi cần.

## 6. Cấu hình đầu tiên sau khi tạo ứng dụng

Mục tiêu ở bước này là xác nhận bạn biết nơi điều chỉnh tên portal và URL, chưa cần tích hợp hệ thống nội bộ hoặc thiết lập phân quyền phức tạp.

### 6.1. Đổi tiêu đề hiển thị

Mở tệp `app-config.yaml` của dự án vừa sinh, tìm phần `app:` và giá trị `title`. Một cấu hình minh họa là:

```yaml
app:
  title: DevOps Backstage Portal
  baseUrl: http://localhost:3000
```

**Chỉ sửa các khóa tương ứng trong cấu hình hiện tại**; không thay toàn bộ `app-config.yaml` bằng ví dụ hai dòng, vì các mục backend, database, catalog, auth và plugin do tool sinh ra có thể đang cần thiết. Nếu template đã đặt `app.baseUrl` khác, giữ địa chỉ khớp với môi trường của bạn.

Sau khi lưu, làm mới trang hoặc khởi động lại tiến trình nếu cấu hình chưa cập nhật. Xác minh tiêu đề xuất hiện trong giao diện ở vị trí mà bản Backstage đang sử dụng cấu hình này.

### 6.2. Phân biệt cấu hình chung, local và production

Backstage hỗ trợ nạp cấu hình từ nhiều nguồn; các tệp thông dụng gồm:

| Nguồn cấu hình | Mục đích thường gặp | Điểm cần lưu ý |
| --- | --- | --- |
| `app-config.yaml` | Giá trị mặc định, dùng chung giữa môi trường. | Nên review và version-control các giá trị không nhạy cảm. |
| `app-config.local.yaml` | Giá trị dành riêng cho máy phát triển nếu được loader/CLI nạp. | Kiểm tra `.gitignore` và cách nạp cấu hình; không mặc định mọi giá trị ở đây đều an toàn. |
| `app-config.production.yaml` | Ghi đè giá trị cho môi trường production nếu được triển khai cấu hình nạp. | Không đưa secret thực tế vào bản commit; cần kết hợp với hệ thống quản lý secret. |
| Biến môi trường và secret store | Truyền cấu hình phụ thuộc môi trường hoặc dữ liệu nhạy cảm. | Các tên biến/biểu thức `$env` và cách đưa vào tiến trình cần theo cơ chế cấu hình của bản Backstage đang dùng. |

Ví dụ một thay đổi local nhỏ, nếu quy trình hiện tại có nạp `app-config.local.yaml`:

```yaml
# app-config.local.yaml
app:
  title: DevOps Backstage Portal (Local)
```

Đây là nội dung minh họa để hiểu ghi đè cấu hình. Hãy kiểm tra tệp này đã được loại trừ khỏi Git hoặc không chứa dữ liệu cần bảo vệ trước khi làm việc với repository dùng chung. Mật khẩu, token GitHub/GitLab, khóa cloud và connection string có thông tin xác thực **không được ghi vào tài liệu hoặc tệp cấu hình được commit**.

### 6.3. Kiểm tra địa chỉ frontend/backend

Backstage có hai phía cần đồng bộ cấu hình. Ví dụ, trên máy cá nhân khi chạy các cổng thường gặp:

```yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
```

Các khóa trên chỉ minh họa URL nền; backend còn có cấu hình riêng cho cổng lắng nghe, database, CORS và auth. `backend.baseUrl` là URL công bố cho dịch vụ, không thay thế mọi cấu hình mạng. Nếu có reverse proxy, Kubernetes ingress hay domain riêng, nhóm nền tảng cần thiết kế lại URL, TLS, CORS và đường đi của API một cách nhất quán.

## 7. Sau khi portal khởi động: kiểm tra điểm mở rộng

Khởi tạo thành công mới là nền tảng của trải nghiệm tự phục vụ. Hãy khám phá giao diện và mã nguồn để xác định vị trí sẽ triển khai các chức năng tiếp theo:

| Năng lực | Mục tiêu trong module DEVOPS_BACKSTAGE | Bước quan sát ban đầu |
| --- | --- | --- |
| **Software Catalog** | Tra cứu hệ thống, thành phần, API và thông tin sở hữu. | Mở mục Catalog nếu template cung cấp; xem entity mẫu hoặc kiểm tra cấu hình nguồn Catalog. |
| **Metadata và ownership** | Xác định nhóm nào duy trì dịch vụ, lifecycle và quan hệ phụ thuộc. | Tìm các thuộc tính như `metadata.name`, `spec.owner` trong entity mẫu, nếu có. |
| **Software Templates** | Tạo repository hoặc dự án theo quy trình chuẩn. | Tìm trang Create hoặc danh sách template được cấu hình; không giả định đã có template dùng được. |
| **TechDocs** | Tạo, xuất bản và đọc tài liệu phát triển/vận hành. | Kiểm tra điểm tích hợp TechDocs; muốn hiển thị tài liệu thật còn cần nguồn và quy trình build/publish. |
| **Plugin DevOps** | Đưa CI/CD, giám sát, issue tracker vào trải nghiệm thống nhất. | Xác định phần frontend/backend và quy trình tích hợp plugin trước khi thêm package. |
| **Danh tính và quyền** | Kiểm soát người đăng nhập, dữ liệu và hành động được phép. | Quan sát cách đăng nhập tại local; xem lại cấu hình và chính sách trước khi nối nhà cung cấp danh tính thật. |

Không phải mọi plugin hoặc trang đều có sẵn trong ứng dụng mặc định, và có mặt trên giao diện không có nghĩa là backend hoặc hệ thống ngoài đã được kết nối hoàn chỉnh. Trình tạo ứng dụng cung cấp điểm bắt đầu; triển khai các năng lực cụ thể thuộc những bài học tiếp theo.

### 7.1. Phân công công việc trong một nhóm phát triển

Khi một tổ chức triển khai portal thực tế, nhóm nền tảng thường sở hữu repository Backstage và quy trình nâng cấp. Nhóm ứng dụng chịu trách nhiệm khai báo metadata, tài liệu và tiếp nhận dịch vụ do template tạo ra. Người quản trị hoặc bộ phận được giao IAM/Security quyết định nguồn danh tính và chính sách cấp quyền, còn nhóm nền tảng hiện thực các chính sách đó trong ứng dụng. Việc tạo được app trên laptop chưa thay thế những thỏa thuận trách nhiệm này.

## 8. Những lỗi thường gặp khi dùng `create-app`

Hãy đọc **thông báo lỗi đầu tiên có ý nghĩa** và kiểm tra môi trường trước khi thử cài lại. Bảng sau nêu một số dấu hiệu thường gặp và hướng khắc phục:

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `node: command not found` hoặc `npx: command not found` | Chưa cài Node.js, cài sai môi trường hoặc `PATH` chưa nhận. | Cài Node LTS được Backstage hỗ trợ; mở lại terminal; xác nhận `node`, `npm`, `npx` chạy được trong cùng shell. |
| `Unsupported engine`, `EBADENGINE` hoặc lỗi cú pháp/runtime Node | Node quá cũ/mới so với yêu cầu của dependency. | Đối chiếu yêu cầu phiên bản Backstage hiện tại; chuyển sang Node tương thích bằng trình quản lý phiên bản. |
| `yarn: command not found` hoặc sai phiên bản Yarn | Chưa thiết lập Yarn theo `packageManager`. | Kiểm tra `package.json`; dùng Corepack hoặc cơ chế do môi trường cung cấp để khớp phiên bản, rồi chạy lại. |
| npm timeout, lỗi chứng chỉ hoặc không truy cập registry | Kết nối mạng, proxy nội bộ hoặc CA certificate. | Kiểm tra registry/proxy/certificate theo chính sách tổ chức, không tắt xác thực TLS như giải pháp mặc định. |
| Không tạo được thư mục hoặc `EACCES` / `EPERM` | Thiếu quyền, thư mục đích đã tồn tại hoặc cơ chế filesystem không phù hợp. | Kiểm tra đường dẫn, ownership và quyền ghi; sử dụng thư mục dự án của người dùng, không lạm dụng `sudo` cho lệnh npm. |
| Lỗi build package native, SQLite hoặc `node-gyp` | Thiếu compiler, Python hoặc thư viện hệ thống cần cho dependency. | Đọc tên package và yêu cầu trong log, cài toolchain tương ứng với OS/Node; trên Windows cân nhắc WSL 2. |
| `Command not found: dev` hoặc `Unknown script dev` | Script không tồn tại ở phiên bản scaffold đang sử dụng. | Đọc `scripts` trong `package.json`; chọn lệnh chạy mà tool vừa hướng dẫn, chẳng hạn `start`/`start-backend` nếu có. |
| `EADDRINUSE` trên cổng frontend/backend | Một tiến trình khác đang chiếm cổng. | Dừng tiến trình cũ hoặc cấu hình cổng/URL đồng bộ; tránh khởi chạy trùng hai bộ server. |
| Trang web mở được nhưng API không tải dữ liệu | Backend chưa khởi động, cấu hình base URL/CORS sai, hoặc auth/permission chặn yêu cầu. | Xem log backend, Network tab trình duyệt, URL và trạng thái HTTP; phân biệt lỗi kết nối, `401` và `403`. |
| Catalog trống hoặc TechDocs chưa có nội dung | Chưa có nguồn entity/tài liệu hoặc chưa cấu hình plugin/process publish. | Kiểm tra cấu hình Catalog, nguồn dữ liệu và tích hợp TechDocs; không coi đây là lỗi của `create-app` nếu phần khởi tạo đã chạy. |

### 8.1. Quy trình chẩn đoán đơn giản

Khi tạo app thất bại, hãy giải quyết theo thứ tự:

1. Kiểm tra **đang đứng đúng thư mục** và các lệnh `node`, `npm`, `npx`, `git` hoạt động.
2. So sánh **phiên bản Node/Yarn** với tài liệu của phiên bản Backstage và trường `packageManager` đã sinh.
3. Xác định lỗi xảy ra khi **tải package**, **biên dịch dependency**, **chạy script**, hay **truy cập UI/API**; mỗi giai đoạn có nguyên nhân khác nhau.
4. Ghi lại lệnh gây lỗi và vài dòng log liên quan; sửa nguyên nhân rồi chạy lại bước tương ứng. Nếu chỉ cài dependencies chưa hoàn tất nhưng project đã được sinh, thử `yarn install` trong thư mục project trước khi chạy lại toàn bộ công cụ tạo app.
5. Khi portal chạy nhưng không hiển thị đúng chức năng, kiểm tra cấu hình plugin, backend log và quyền truy cập thay vì tiếp tục tạo repository mới.

Không chạy lệnh xóa sạch thư mục dự án, reset Git hoặc xóa lockfile như bước khắc phục mặc định. Các thay đổi đó có thể làm mất những điều chỉnh đã thực hiện và che giấu nguyên nhân lỗi.

## 9. Từ bộ khung local tới portal dùng chung

`create-app` đáp ứng mục tiêu khởi đầu; một cổng thông tin nội bộ phục vụ nhiều nhóm cần nhiều quyết định kỹ thuật và tổ chức hơn. Trước khi dùng cho dữ liệu thật, nhóm nền tảng và người quản trị cần đánh giá ít nhất:

- **Hạ tầng chạy ứng dụng:** build, artifact/image, pipeline, triển khai, reverse proxy, TLS, health check, logging và giám sát.
- **Lưu trữ:** database phù hợp với production (thường sử dụng PostgreSQL trong triển khai Backstage), migration, backup và khôi phục; không dựa vào cấu hình demo hoặc database local tạm thời.
- **Danh tính và phân quyền:** nhà cung cấp danh tính của tổ chức, mapping user/group, policy permission và quyền thực sự ở từng dịch vụ DevOps tích hợp.
- **Secret và quyền truy cập:** credential cho Git/CI/CD/cloud được cấp phạm vi tối thiểu, lưu ngoài repository và được luân chuyển đúng quy trình.
- **Nguồn dữ liệu Catalog:** đăng ký entity, xác định owner có thật, kiểm tra quan hệ, kiểm soát quyền đăng ký và quy tắc cập nhật metadata.
- **Templates và plugin:** review hành động có thể tạo/sửa tài nguyên, kiểm soát đầu vào, cập nhật dependency và cơ chế khắc phục lỗi.
- **TechDocs:** chọn cơ chế tạo tài liệu, lưu trữ file đã build, cấp quyền đọc và làm mới nội dung.
- **Nâng cấp:** theo dõi release notes, kế hoạch cập nhật package Backstage cùng plugin tương thích, kiểm thử và quy trình rollback.

Đặc biệt, **đăng nhập được trên localhost không chứng minh rằng hệ thống đã có chính sách truy cập an toàn cho production**. Cơ chế demo hoặc guest auth, nếu được sử dụng trong môi trường phát triển, cần được đánh giá và thay thế/cấu hình theo yêu cầu tổ chức trước khi mở portal cho người dùng thực tế.

## 10. Bài thực hành: khởi tạo `dev-portal` và xác minh kết quả

### Đề bài

Bạn là thành viên nhóm nền tảng đang xây dựng cổng thông tin lập trình viên. Hãy tạo Backstage app mới bằng CLI chính thức, chạy được ở máy phát triển và đổi tên hiển thị cho phù hợp với portal nội bộ giả định. Không cần kết nối GitHub/GitLab, CI/CD hoặc nhà cung cấp danh tính thật trong bài này.

### Thao tác gợi ý

**Bước 1.** Kiểm tra prerequisites, chọn Node.js LTS tương thích và chuẩn bị một thư mục làm việc:

```bash
node --version
npm --version
git --version
mkdir -p ~/projects/backstage-lab
cd ~/projects/backstage-lab
```

**Bước 2.** Khởi tạo ứng dụng và nhập tên `dev-portal` khi công cụ hỏi:

```bash
npx @backstage/create-app@latest
```

**Bước 3.** Chuyển vào repository mới, xác định trình quản lý gói và script được sinh:

```bash
cd dev-portal
node -p 'require("./package.json").packageManager'
node -p 'JSON.stringify(require("./package.json").scripts, null, 2)'
```

**Bước 4.** Hoàn tất cài đặt dependency nếu cần, rồi dùng script phát triển phù hợp:

```bash
# Chỉ chạy nếu phụ thuộc chưa được cài đầy đủ và project dùng Yarn
yarn install

# Sử dụng khi package.json có script dev
yarn dev
```

Nếu không có script `dev`, hãy dùng script được tạo ra và kiểm tra hướng dẫn của công cụ, ví dụ `yarn start` và `yarn start-backend` trong hai terminal **khi cả hai script đó tồn tại**.

**Bước 5.** Mở URL frontend theo log (thường là `http://localhost:3000`) và xác minh trang khởi động. Sửa **chỉ giá trị** `app.title` trong cấu hình thành `DevOps Backstage Portal`, sau đó làm mới trang.

**Bước 6.** Xác định vị trí `packages/app`, `packages/backend` và `app-config.yaml`; ghi nhận backend URL trong cấu hình, điểm mở rộng cho Catalog/Templates/TechDocs và trạng thái các trang mẫu nếu có.

### Tiêu chí hoàn thành

- [ ] `npx @backstage/create-app@latest` đã tạo thư mục ứng dụng `dev-portal` và các tệp dự án cần thiết.
- [ ] Bạn biết phiên bản Node.js và trình quản lý gói thực tế mà project sử dụng.
- [ ] Dependencies được cài đặt thành công, frontend/backend chạy bằng những scripts hợp lệ của project.
- [ ] Trình duyệt truy cập được portal; tiêu đề tùy chỉnh đã được áp dụng.
- [ ] Bạn chỉ ra được nơi chứa mã frontend, backend, cấu hình và lockfile.
- [ ] Bạn giải thích được vì sao chưa nên coi ứng dụng vừa tạo là môi trường production đã sẵn sàng.

### Câu hỏi tự kiểm tra

**1. Vì sao dùng `npx @backstage/create-app@latest` thay vì tạo một ứng dụng React trống?**

Vì Backstage cần cấu trúc và tập dependency frontend/backend được tổ chức phù hợp, cùng các thành phần và cấu hình nền tảng. `create-app` cung cấp điểm khởi đầu theo hệ sinh thái Backstage; React trống chưa có backend plugin, cấu hình và các khả năng của developer portal.

**2. Vì sao phải đọc `package.json` trước khi quyết định chạy `yarn dev` hay `yarn start`?**

Vì scripts có thể thay đổi giữa các phiên bản bộ khung. Script hợp lệ được xác định bằng metadata của chính project được sinh ra, không phải bằng giả định từ một bài hướng dẫn cũ.

**3. Nếu `http://localhost:3000` hiển thị trang nhưng Catalog trống, có phải lệnh tạo app đã thất bại?**

Chưa chắc. Việc khởi tạo portal và việc khai báo/đồng bộ các entity Catalog là hai bước khác nhau. Kiểm tra cấu hình nguồn Catalog, plugin backend và log trước khi kết luận lỗi.

**4. Có thể dùng ngay cấu hình local và credential mẫu để triển khai công khai không?**

Không nên. Cần thiết lập danh tính, quyền, secret, TLS, database production và các kiểm soát khác theo phạm vi triển khai thực tế.

## Tài liệu tham khảo và bước tiếp theo

- [Backstage — Getting Started](https://backstage.io/docs/getting-started/): điểm bắt đầu để đối chiếu prerequisites và các lệnh phù hợp với bản Backstage hiện hành.
- [Backstage — Documentation](https://backstage.io/docs/): hướng dẫn về cấu hình, frontend/backend, Catalog, Software Templates, TechDocs, auth và plugin.
- [Gói npm `@backstage/create-app`](https://www.npmjs.com/package/@backstage/create-app): thông tin package được dùng để sinh ứng dụng.

Sau khi thực hành này hoàn tất, bạn đã có **ứng dụng Backstage nền tảng** để phát triển portal DEVOPS_BACKSTAGE: bắt đầu từ việc đăng ký các entity trong Software Catalog, chuẩn hóa metadata ownership, thêm Software Templates và TechDocs, rồi mở rộng plugin DevOps cùng danh tính/phân quyền. Luôn kiểm tra mã nguồn và thông báo của **chính phiên bản app đã tạo**, bởi API, script và cấu trúc bộ khung có thể thay đổi giữa các bản phát hành.
