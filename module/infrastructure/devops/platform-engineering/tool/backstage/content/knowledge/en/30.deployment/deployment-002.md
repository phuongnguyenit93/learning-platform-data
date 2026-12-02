# Đóng gói Docker image theo hướng dẫn cho ứng dụng đang sử dụng

## 1. Mục tiêu đóng gói Backstage thành Docker image

Docker image là artifact triển khai của một Backstage app. Image cần chứa backend đã được build, frontend bundle mà backend phục vụ, các production dependencies và những file cấu hình không bí mật cần thiết ở runtime. Khi image được build và kiểm tra, cùng một artifact có thể được đưa qua các môi trường sandbox, staging và production bằng cấu hình runtime tương ứng.

Trong module **DEVOPS_BACKSTAGE**, mục tiêu của bài này là đóng gói đúng ứng dụng Backstage đang sử dụng. Mỗi app có thể có phiên bản Node.js, Yarn, plugin, workspace, Dockerfile và build scripts khác nhau. Vì vậy, Dockerfile được tạo cùng app và cấu hình package hiện tại là điểm xuất phát; ví dụ trong tài liệu Backstage dùng để giải thích quy trình và các phần cần điều chỉnh.

Sau bài học, người học có thể:

- Xác định những file và artifact cần cho Docker build.
- Build frontend/backend bundle theo đúng workspace và phiên bản Node.js.
- Sử dụng Dockerfile tại `packages/backend/Dockerfile` với build context ở root repository.
- Hiểu `skeleton.tar.gz`, `bundle.tar.gz` và cách cài production dependencies.
- Cấu hình `.dockerignore` để tránh gửi dữ liệu thừa hoặc secret vào build context.
- Build, chạy thử, gắn tag và đẩy image lên registry.
- Kiểm tra cấu hình runtime, database, authentication và các lỗi thường gặp.

## 2. Phân biệt source code, Docker image và container

Ba khái niệm cần được phân biệt:

| Khái niệm | Nội dung | Vai trò |
| --- | --- | --- |
| Source repository | TypeScript/React, plugin, config, package manifests và lockfile | Đầu vào cho build |
| Docker image | Backend bundle, frontend assets, production dependencies và runtime files | Artifact bất biến để phát hành |
| Container | Một instance đang chạy từ image với runtime config, network và storage | Đơn vị chạy ứng dụng |

Docker image không phải là bản sao nguyên repository. Image production không cần source code, test fixtures, dev dependencies hoặc toàn bộ cache của quá trình phát triển. Nó cần đúng những gì process backend cần để khởi động và phục vụ frontend/API.

Một image có thể tạo nhiều container. Mỗi container có thể dùng cấu hình môi trường và secret khác nhau mà không cần build image mới, miễn là các biến cấu hình được thiết kế để nhận tại runtime.

## 3. Quy trình tổng thể

Backstage khuyến nghị host build cho phần lớn ứng dụng: cài dependencies và build bundle trên máy build hoặc CI runner, sau đó Docker chỉ đóng gói artifact. Cách này thường nhanh hơn và tận dụng cache dependencies tốt hơn.

~~~mermaid
flowchart TD
    SRC[Backstage monorepo] --> INSTALL[yarn install]
    INSTALL --> TYPES[yarn tsc]
    TYPES --> BUILD[yarn build:backend]
    BUILD --> ART[packages/backend/dist]
    ART --> DOCKER[Docker build with backend Dockerfile]
    DOCKER --> IMAGE[Backstage image]
    IMAGE --> TEST[Run container and smoke test]
    TEST --> TAG[Tag with release version / commit]
    TAG --> REG[Push to container registry]
    REG --> DEPLOY[Deploy same image with runtime config]
~~~

Quy trình chuẩn gồm:

1. Chuẩn bị Node.js, Corepack/Yarn và Docker.
2. Cài dependencies đúng theo lockfile.
3. Tạo type definitions.
4. Build backend package để sinh bundle.
5. Build Docker image với đúng Dockerfile và build context.
6. Chạy container để xác minh startup và HTTP access.
7. Gắn tag có thể truy vết và push image lên registry.

Không nên bỏ qua bước kiểm tra image sau build. Một Docker build thành công chỉ chứng minh các layer được tạo; nó chưa chứng minh app kết nối được database, đăng nhập được hoặc các plugin tích hợp hoạt động.

## 4. Điều kiện tiên quyết của ứng dụng

Trước khi đóng gói cho production, cần có:

- Backstage app đã được tạo và chạy được trong môi trường phát triển.
- Backend có plugin cần thiết và frontend đã được build.
- Một authentication provider phù hợp với tổ chức.
- Database production, thường là PostgreSQL, có thể truy cập từ môi trường chạy container.
- Các file cấu hình production đã được kiểm tra.
- Docker engine/BuildKit và quyền truy cập registry.
- Quy trình cấp secret runtime cho container.

Guest authentication provider mặc định chỉ phù hợp để phát triển. Tài liệu Docker của Backstage khuyến nghị cấu hình authentication provider thật trước khi chạy app trong container. Tương tự, production deployment cần database phù hợp và được quản lý; không nên dùng SQLite local như database dùng chung cho nhiều replicas.

## 5. Xác định các file đóng gói của app hiện tại

App được tạo bằng `@backstage/create-app` thường có cấu trúc gần như:

~~~text
backstage-app/
  app-config.yaml
  app-config.production.yaml
  .dockerignore
  .yarn/
  .yarnrc.yml
  backstage.json
  package.json
  yarn.lock
  packages/
    app/
    backend/
      Dockerfile
      package.json
      src/
~~~

Các file quan trọng:

| File/thư mục | Tác dụng trong build |
| --- | --- |
| `package.json` | Khai báo scripts, workspace và dependencies |
| `yarn.lock` | Khóa phiên bản dependencies |
| `.yarn`, `.yarnrc.yml` | Cấu hình Yarn được workspace sử dụng |
| `backstage.json` | Metadata/manifest của Backstage app |
| `packages/backend/Dockerfile` | Đóng gói backend bundle thành image |
| `packages/backend/dist/` | Artifact được tạo sau backend build |
| `app-config*.yaml` | Cấu hình được Dockerfile đưa vào image theo mẫu mặc định |
| `.dockerignore` | Giới hạn dữ liệu gửi vào Docker build context |

Tên scripts và vị trí file có thể khác nếu app đã được tùy chỉnh hoặc nâng cấp từ cấu trúc cũ. Kiểm tra `scripts` trong root `package.json` và Dockerfile hiện có của app trước khi chọn lệnh build. Không tạo một Dockerfile mới chỉ vì ví dụ trên tài liệu có vài dòng khác với app.

## 6. Đồng bộ Node.js giữa build host và Docker image

Native Node.js modules có thể được biên dịch theo ABI và môi trường của Node.js đang dùng. Nếu build bundle trên Node.js khác major version với Node.js trong image, module native có thể lỗi khi container khởi động.

Dockerfile mẫu hiện hành của Backstage dùng base image Node.js 24 trên Debian Trixie, ví dụ:

~~~dockerfile
FROM node:24-trixie-slim
~~~

Đây là ví dụ theo tài liệu hiện hành, không phải yêu cầu buộc mọi Backstage app phải dùng Node.js 24. Hãy đọc dòng `FROM` trong Dockerfile của chính app, sau đó dùng cùng major version và môi trường tương thích trên host/CI runner.

Kiểm tra môi trường build:

~~~bash
node --version
yarn --version
docker version
~~~

Nếu thay Node.js base image, hãy kiểm tra lại native dependencies, BuildKit cache và toàn bộ image smoke test. Không dùng tag base image khác major version một cách tùy tiện.

## 7. Cài dependencies theo lockfile

Chạy các lệnh từ root repository, nơi có root `package.json` và `yarn.lock`:

~~~bash
yarn install --immutable
~~~

`--immutable` yêu cầu Yarn không tự sửa lockfile khi quá trình cài đặt diễn ra. Nếu lockfile không khớp manifest, lệnh thất bại để báo rằng dependency state cần được cập nhật có chủ đích.

Trong CI, dùng lockfile là điều kiện để các lần build có thể tái lập. Tránh dùng `yarn install` không có kiểm soát phiên bản hoặc sửa lockfile ngầm trong Docker build.

## 8. Tạo TypeScript definitions

Chạy:

~~~bash
yarn tsc
~~~

Backstage dùng type definitions được sinh ra ở root, thường nằm trong `dist-types/`, khi build các package. Vì vậy, bước này phải hoàn tất trước khi build backend bundle theo host-build flow.

Trong CI nghiêm ngặt, có thể dùng:

~~~bash
yarn tsc:full
~~~

Lệnh `tsc:full` thường thực hiện type check đầy đủ, không dựa vào incremental cache. Dùng script thực tế được khai báo trong app và workflow CI của tổ chức.

## 9. Build backend bundle

Sau khi dependencies và type definitions sẵn sàng:

~~~bash
yarn build:backend
~~~

Trong app được tạo theo template Backstage, script này gọi build backend workspace. Artifact được sinh trong `packages/backend/dist/`, gồm các gói cần cho runtime như:

- `skeleton.tar.gz`: cấu trúc package manifests cần để cài dependencies production.
- `bundle.tar.gz`: backend code và các package đã được build/bundle.

Một số app dùng script `yarn build:all` để build toàn bộ packages, bao gồm backend. Đây là lệnh được CI guide của Backstage sử dụng. Nếu dùng `build:all`, xác nhận backend bundle đã được tạo trước khi chạy Docker build.

Kiểm tra thư mục output:

~~~text
packages/backend/dist/
  skeleton.tar.gz
  bundle.tar.gz
~~~

Nếu thiếu một trong hai artifact, Dockerfile mẫu sẽ không có đầu vào cần thiết. Hãy kiểm tra build log và script build của backend package.

## 10. Hiểu skeleton và bundle

Hai archive có mục đích khác nhau:

| Archive | Nội dung | Dùng ở bước nào |
| --- | --- | --- |
| `skeleton.tar.gz` | Cây package và các `package.json` cần cho production install | Cài dependencies, tận dụng Docker layer cache |
| `bundle.tar.gz` | Code đã build và cấu trúc runtime của backend | Copy vào final image để chạy ứng dụng |

Dockerfile giải nén skeleton trước, sau đó chạy Yarn production focus. Khi manifest không thay đổi, layer cài dependencies có thể được cache dù source code thay đổi. Sau đó Dockerfile copy bundle mới vào image.

Thiết kế này giúp giảm thời gian build và không đưa toàn bộ source/dev dependencies vào final image. Nếu app có plugin export binary riêng, cần xem hướng dẫn Docker của Backstage về việc đưa các file binary cần thiết vào production install; skeleton chỉ chứa package manifests.

## 11. Dockerfile mặc định của Backstage làm gì?

Dockerfile tại `packages/backend/Dockerfile` được tạo cùng app. Các phần chính thường gồm:

~~~dockerfile
FROM node:24-trixie-slim

ENV NODE_ENV=production

USER node
WORKDIR /app

COPY --chown=node:node .yarn ./.yarn
COPY --chown=node:node .yarnrc.yml ./
COPY --chown=node:node backstage.json ./

COPY --chown=node:node yarn.lock package.json packages/backend/dist/skeleton.tar.gz ./
RUN tar xzf skeleton.tar.gz && rm skeleton.tar.gz

RUN yarn workspaces focus --all --production

COPY --chown=node:node packages/backend/dist/bundle.tar.gz app-config*.yaml ./
RUN tar xzf bundle.tar.gz && rm bundle.tar.gz

CMD ["node", "packages/backend", "--config", "app-config.yaml", "--config", "app-config.production.yaml"]
~~~

Đây là trích đoạn giải thích cấu trúc, không phải Dockerfile hoàn chỉnh để thay thế file của app. Dockerfile thực tế có thể cài system libraries, dùng BuildKit cache mount, copy thêm examples hoặc runtime files.

Các điểm cần hiểu:

- Base image cung cấp Node.js runtime.
- `NODE_ENV=production` chuyển dependencies và runtime sang chế độ production.
- User `node` giảm quyền của process.
- Skeleton được copy và giải nén trước khi cài dependencies.
- `yarn workspaces focus --all --production` cài các production workspaces cần thiết.
- Bundle và app config được đưa vào image.
- `CMD` khởi động backend và nạp cả config mặc định lẫn production config.

## 12. Quyền file và BuildKit

Dockerfile mặc định dùng `USER node` và `COPY --chown=node:node` để process không cần chạy bằng root. Đây là lựa chọn tốt cho image production.

Nếu gặp lỗi:

~~~text
can't create directory 'packages/': Permission denied
~~~

hãy kiểm tra BuildKit có được bật hay không và các thư mục trong image có owner đúng không. Trên môi trường Docker hỗ trợ BuildKit, có thể build với:

~~~bash
DOCKER_BUILDKIT=1 docker image build . -f packages/backend/Dockerfile --tag backstage:local
~~~

Trên Windows PowerShell, cách đặt biến môi trường khác cú pháp shell Linux; hãy dùng cấu hình BuildKit của Docker Desktop hoặc cú pháp PowerShell phù hợp. Không sửa quyền toàn bộ filesystem thành writable cho root chỉ để che lỗi ownership.

## 13. Chọn đúng Docker build context

Đây là lỗi phổ biến khi mới đóng gói Backstage. Dockerfile nằm trong `packages/backend/` nhưng build context phải là root repository:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local
~~~

Trong lệnh này:

- `.` cuối lệnh là build context, tức root repository.
- `-f packages/backend/Dockerfile` chỉ định Dockerfile cần dùng.
- `--tag backstage:local` đặt tên image đầu ra.

Dockerfile cần truy cập root `package.json`, `yarn.lock`, `.yarn`, `.yarnrc.yml` và có thể cả `.npmrc`. Nếu dùng `packages/backend` làm context, các file root nằm ngoài context và lệnh `COPY` sẽ thất bại.

Không nhầm vị trí Dockerfile với build context. Chúng là hai tham số độc lập.

## 14. Cấu hình .dockerignore cho host build

`.dockerignore` ở root repository loại bỏ các file không cần gửi cho Docker daemon. Template create-app thường có cấu hình tương tự:

~~~text
.git
.yarn/cache
.yarn/install-state.gz
node_modules
packages/*/src
packages/*/node_modules
plugins
*.local.yaml
~~~

Ý nghĩa:

- Không gửi Git history.
- Không gửi Yarn cache và install state.
- Không gửi node_modules trên host.
- Không gửi source/package folders đã được đóng gói trong backend bundle của host build.
- Không gửi file cấu hình local có thể chứa dữ liệu môi trường hoặc secret.

Nếu app có asset hoặc file runtime riêng cần copy bằng Dockerfile, kiểm tra chúng không bị ignore. Đừng thêm một pattern rộng mà không xem tác động tới các file cần cho build. Nếu workspace có file secret local khác, bổ sung pattern tương ứng, ví dụ `.env*`, `*.pem`, `*.key` hoặc thư mục secrets không cần cho build. Các pattern này cần được rà soát cùng các lệnh COPY thực tế.

Host-build ignore và multi-stage-build ignore khác nhau. Multi-stage build cần source code của các package để build bên trong Docker; vì thế không được áp dụng nguyên danh sách ignore của host build.

## 15. Đóng gói Docker image

Sau khi build backend thành công, chạy từ root repository:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local
~~~

Docker đọc build context, thực hiện các lệnh trong Dockerfile, cài production dependencies và tạo image. Tag `backstage:local` phù hợp cho kiểm tra tại máy; trước khi phát hành, dùng tag có version hoặc commit SHA.

Để xem log chi tiết:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local --progress=plain
~~~

Nếu nghi ngờ cache đang giữ layer lỗi:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:local --progress=plain --no-cache
~~~

`--no-cache` buộc Docker build lại các layer thay vì dùng cache. Không cần bật thường xuyên vì có thể làm build chậm đáng kể.

## 16. Chạy thử image local

Sau khi build:

~~~bash
docker run --rm --name backstage-local -p 7007:7007 backstage:local
~~~

Nếu image cần biến môi trường runtime, truyền chúng bằng cơ chế local phù hợp, ví dụ file env chỉ dành cho máy kiểm thử:

~~~bash
docker run --rm --name backstage-local -p 7007:7007 --env-file .env.e2e backstage:local
~~~

File `.env.e2e` phải nằm ngoài source control và không được copy vào image. Với production, cấp secret qua secret manager hoặc cơ chế secret của nền tảng container.

Mở:

~~~text
http://localhost:7007
~~~

Xem log khởi động và kiểm tra trang portal, backend API, authentication và database. Nếu container thoát ngay, xem exit code và log trước khi thay đổi Dockerfile.

## 17. Cấu hình runtime và app-config.production.yaml

Dockerfile mặc định chạy backend với:

~~~bash
node packages/backend --config app-config.yaml --config app-config.production.yaml
~~~

Do đó image cần có các file cấu hình được tham chiếu. Config production nên chứa cấu trúc và biến môi trường reference, còn secret thật được inject lúc container chạy.

Ví dụ cấu hình minh họa:

~~~yaml
app:
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
  listen:
    port: 7007
  cors:
    origin: ${APP_BASE_URL}
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}

auth:
  environment: production
~~~

Đây là ví dụ về cách tham chiếu biến; schema cụ thể của database, TLS, auth provider và plugin cần theo cấu hình của app. Kiểm tra bằng Config Schema của Backstage trước khi deploy.

Một image nên được tái sử dụng giữa các môi trường. Khác biệt môi trường nằm trong config/secret runtime, không nằm trong source code hoặc image tag được build riêng chỉ vì có mật khẩu khác.

## 18. Không đưa secret vào image

Docker image có thể được tải xuống, kiểm tra layer và lưu trong registry. Bất kỳ secret nào được copy vào image đều có thể bị lộ cho người có quyền pull hoặc inspect image.

Không đưa các giá trị sau vào Docker build:

- GitHub/GitLab access token.
- OAuth client secret.
- Database password.
- Kubernetes service account token.
- Signing key hoặc private key.
- Credential của cloud/storage provider.

Không dùng Dockerfile `ARG` hoặc `ENV` để truyền secret build-time. Không commit secret trong `app-config.production.yaml`, file env, build args hoặc script.

Hãy dùng environment variable reference trong config và cấp giá trị qua secret manager, Kubernetes Secret, container platform secret hoặc CI/CD deployment environment. Kiểm tra log và Docker build context để chắc chắn secret không bị gửi vào daemon.

Lưu ý Dockerfile mặc định có thể dùng wildcard `COPY app-config*.yaml`. Kiểm tra tất cả file khớp wildcard trước khi build; chỉ giữ các file cấu hình an toàn để đưa vào image. `.dockerignore` mặc định loại `*.local.yaml`, nhưng không tự động nhận diện mọi loại file secret khác.

## 19. Database và authentication trong production

Docker image chỉ đóng gói ứng dụng; nó không tự tạo database production hoặc identity provider. Trước khi triển khai:

- Provision PostgreSQL hoặc database được Backstage hỗ trợ cho workload.
- Cấp database user với quyền tối thiểu cần thiết.
- Cấu hình network/TLS từ container tới database.
- Cấu hình auth provider production và callback URL đúng domain.
- Cấp OAuth client ID/secret ở runtime.
- Cấu hình app/backend base URL và CORS đúng môi trường.

Không để mỗi replica dùng một SQLite file cục bộ nếu cần dữ liệu dùng chung hoặc scale nhiều replicas. Container filesystem có thể ephemeral và không phải nơi lưu trữ dữ liệu Catalog lâu dài.

## 20. Native dependencies và SQLite

Dockerfile mặc định của Backstage có thể cài `libsqlite3-dev` để hỗ trợ `better-sqlite3`. Nếu ứng dụng không dùng SQLite trong image, có thể bỏ phần cài system library tương ứng và chuyển `better-sqlite3` sang `devDependencies` theo hướng dẫn của Backstage.

Nếu app vẫn dùng SQLite runtime, không bỏ thư viện native chỉ để giảm image size; backend sẽ lỗi khi load module hoặc kết nối database.

Với native dependencies:

- Build và runtime cần Node.js ABI tương thích.
- Build image đúng kiến trúc CPU đích.
- Cài runtime libraries mà binary cần.
- Test khởi động container trong cùng loại architecture với production.
- Không copy node_modules build trên Windows host vào Linux image.

## 21. Tối ưu cache và kích thước image

Dockerfile mẫu copy skeleton trước bundle để layer cài production dependencies có thể được cache. Khi source code đổi nhưng package manifests không đổi, Docker có thể tái sử dụng layer dependencies.

Các cách tối ưu:

- Dùng .dockerignore phù hợp với build strategy.
- Giữ thứ tự COPY: lockfile/manifest trước, source/bundle sau.
- Dùng BuildKit cache mounts cho Yarn và apt khi Dockerfile hỗ trợ.
- Chỉ cài system packages cần cho runtime.
- Không copy test output, source code hoặc dev dependencies vào final image.
- Loại bỏ examples nếu ứng dụng không cần ở runtime và Dockerfile có dòng copy riêng.
- Dùng base image slim đã được tổ chức chấp thuận.

Không xóa một thư viện chỉ vì nó chiếm dung lượng trước khi kiểm tra dependency graph và native runtime requirements. Image nhỏ nhưng không khởi động được không phải là tối ưu.

### TechDocs ảnh hưởng đến runtime image

Nếu app có TechDocs, kiểm tra cả hai cấu hình: builder quyết định nơi tạo tài liệu; generator quyết định công cụ tạo tài liệu chạy ở đâu.

| Cấu hình | Nơi tạo docs | Yêu cầu đối với Backstage container |
| --- | --- | --- |
| `techdocs.builder: local` + `techdocs.generator.runIn: docker` | TechDocs backend yêu cầu Docker image MkDocs | Container cần truy cập Docker daemon; nếu chạy trong Docker có thể phát sinh Docker-in-Docker |
| `techdocs.builder: local` + `techdocs.generator.runIn: local` | TechDocs backend chạy MkDocs ngay trong process environment | Image cần Python và các package MkDocs/TechDocs tương thích |
| `techdocs.builder: external` | CI/CD hoặc pipeline bên ngoài tạo và publish docs | Backend chỉ đọc site đã publish; không cần cài MkDocs generator vào image |

Backstage khuyến nghị tạo TechDocs trong CI/CD cho production. Với `builder: external`, publisher thường là object storage dùng chung như S3 hoặc Google Cloud Storage; credential storage được cấp cho backend lúc runtime. Khi đó image Backstage không cần mount Docker socket hoặc cài toolchain Python chỉ để tạo docs.

Nếu bắt buộc dùng `builder: local` và `generator.runIn: local`, Dockerfile cần cài Python 3.11 trở lên, tạo virtual environment và cài `mkdocs-techdocs-core` cùng các plugin mà tài liệu sử dụng. Ví dụ cấu hình package:

~~~dockerfile
RUN apt-get update && \
    apt-get install -y python3 python3-pip python3-venv && \
    rm -rf /var/lib/apt/lists/*

ENV VIRTUAL_ENV=/opt/venv
RUN python3 -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"
RUN pip3 install mkdocs-techdocs-core
~~~

Đây là phần bổ sung cần đặt trước `USER node` trong Dockerfile và phải pin/kiểm tra phiên bản Python packages theo TechDocs version của app. Cài thêm Graphviz hoặc PlantUML chỉ khi docs thực sự dùng chúng. Trên Debian, cài Python packages trong virtual environment thay vì ghi đè Python hệ thống.

Nếu giữ `builder: local` + `generator.runIn: docker`, xác nhận container runtime có Docker daemon và quyền truy cập phù hợp. Không mount Docker socket vào production container theo mặc định; quyền điều khiển Docker daemon có thể tương đương quyền cao trên host. Đánh giá kỹ ranh giới bảo mật hoặc chuyển sang external builder.

## 22. Multi-stage Docker build

Nếu CI runner không thể build bundle trên host hoặc tổ chức muốn toàn bộ quá trình nằm trong Docker, có thể dùng multi-stage build. Backstage mô tả quy trình ba stage:

| Stage | Trách nhiệm | Artifact |
| --- | --- | --- |
| packages | Copy manifest và tạo install skeleton | Workspace manifests |
| build | Cài full dependencies, type-check và build backend | Skeleton và bundle |
| runtime | Cài production dependencies, copy bundle/config | Final runtime image |

~~~mermaid
flowchart TD
    A[Stage 1: package manifests] --> B[Stage 2: install all dependencies]
    B --> C[TypeScript check and backend build]
    C --> D[skeleton.tar.gz and bundle.tar.gz]
    D --> E[Stage 3: production dependencies]
    E --> F[Copy bundle and runtime config]
    F --> G[Final image]
~~~

Multi-stage build thường chậm hơn host build nhưng hữu ích khi build toolchain phải được đóng gói trong môi trường container hoặc runner không có đủ toolchain.

Nếu dùng multi-stage:

- Tạo Dockerfile ở root theo hướng dẫn Backstage.
- Dùng cùng Node base version giữa build stages và runtime stage.
- Copy `plugins/` nếu app thực sự có internal plugin source; bỏ dòng đó nếu folder không tồn tại.
- Dùng `.dockerignore` riêng: không ignore source package cần build.
- Đảm bảo stage cuối chỉ có production dependencies và bundle.
- Chạy smoke test final image, không chỉ test build stage.

Không copy nguyên `.dockerignore` host-build sang multi-stage build. Làm vậy có thể khiến Docker không nhận được source code cần để build.

## 23. Tách frontend và backend thành hai image

Backstage hỗ trợ lựa chọn phục vụ frontend riêng, ví dụ bằng NGINX hoặc static hosting, trong khi backend chạy trong một image khác. Đây là kiến trúc tùy chọn, không phải bước bắt buộc khi đóng gói.

Khi tách frontend:

- Phải bỏ `@backstage/plugin-app-backend` khỏi backend theo hướng dẫn.
- Build frontend thành static assets và phục vụ bằng web server/CDN.
- Điều chỉnh `.dockerignore` để frontend dist không bị loại khỏi build context.
- Cấu hình frontend đúng với backend URL và các biến public cần thiết.
- Tự xử lý frontend config injection và deployment routing.

Đổi lại, app không còn các tính năng của `@backstage/plugin-app-backend`, đặc biệt là cơ chế backend inject frontend configuration. Kiến trúc tách image cần được thiết kế và kiểm thử riêng. Với app mới hoặc app chưa có yêu cầu scale frontend độc lập, giữ mô hình image đơn thường dễ vận hành hơn.

## 24. Đặt tag image có thể truy vết

Không phát hành mọi image với tag `latest` duy nhất. Dùng version hoặc Git commit SHA để xác định chính xác source đã tạo image.

Ví dụ:

~~~bash
docker image build . -f packages/backend/Dockerfile --tag backstage:1.4.0
docker image tag backstage:1.4.0 registry.example.com/platform/backstage:1.4.0
docker image tag backstage:1.4.0 registry.example.com/platform/backstage:git-a1b2c3d
~~~

Tag nên gắn với:

- Backstage app release/version.
- Git commit SHA.
- Build number hoặc pipeline run ID.
- Node/base image version tương ứng.

Trong production deployment, ưu tiên pin image theo digest nếu nền tảng hỗ trợ. Tag dễ đọc cho con người; digest xác định nội dung image bất biến.

## 25. Đẩy image lên container registry

Đăng nhập registry bằng cơ chế của tổ chức hoặc CI:

~~~bash
docker login registry.example.com
~~~

Push image:

~~~bash
docker push registry.example.com/platform/backstage:1.4.0
docker push registry.example.com/platform/backstage:git-a1b2c3d
~~~

Trong CI, dùng registry login action hoặc credential helper/secret store. Không ghi password vào command history, file pipeline hoặc log. Chỉ cấp quyền push cho pipeline build; runtime workload chỉ cần pull quyền đọc.

Sau khi push, xác nhận registry có manifest/tag đúng và image digest khớp với artifact đã kiểm tra.

## 26. Tích hợp quy trình đóng gói vào CI

CI nên kiểm tra code, config và image build theo thứ tự hợp lý. Backstage CI guide hiện gợi ý:

~~~bash
yarn install --immutable
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli repo test
yarn build:all
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
yarn build-image
~~~

`yarn build-image` là script có thể được template app cung cấp để gọi Docker build với đúng context và Dockerfile. Kiểm tra script trong root package.json; nếu app không có script này, dùng lệnh Docker build tương đương theo Dockerfile hiện tại.

Không nhất thiết chạy Docker build trên mọi pull request nếu chi phí cao. Có thể chạy lint/type/test/config trên mỗi PR, Docker image build khi merge hoặc trên release branch. Quyết định phải dựa trên tốc độ feedback và rủi ro thay đổi Dockerfile/dependencies.

## 27. Ví dụ pipeline CI tổng quát

Pipeline minh họa cho một app có script chuẩn:

~~~yaml
steps:
  - name: Install
    run: yarn install --immutable

  - name: Lint
    run: yarn backstage-cli repo lint

  - name: Type check
    run: yarn tsc:full

  - name: Tests
    run: yarn backstage-cli repo test

  - name: Build
    run: yarn build:all

  - name: Validate configuration
    run: yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml

  - name: Build Docker image
    run: docker image build . -f packages/backend/Dockerfile --tag backstage:${GIT_SHA}
~~~

Đây là pseudoconfiguration; cú pháp environment variable và secret phụ thuộc GitHub Actions, GitLab CI, Jenkins hoặc hệ thống CI của tổ chức. Đảm bảo biến `GIT_SHA` được tạo từ commit đang build và không được dùng để đưa secret vào Dockerfile.

## 28. Kiểm tra cấu hình trước khi phát hành

Dùng Config CLI để kiểm tra schema của nhiều config files:

~~~bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

`--strict` kiểm tra cấu trúc theo config schema; `--lax` cho phép biến môi trường chưa được resolve trong CI, khi runner không có secret production. Lệnh này giúp bắt lỗi key, type và cấu trúc config trước khi image chạy.

Config check không xác nhận rằng secret runtime có giá trị hợp lệ, database reachable hoặc OAuth callback đã cấu hình đúng trên IdP. Các kiểm tra đó cần smoke test ở môi trường có đủ runtime dependencies.

## 29. Bảo mật Docker image

Một số kiểm soát nên có trước khi phát hành:

- Dùng base image Node.js được duy trì và cập nhật bảo mật.
- Ưu tiên base image pin theo digest để tái lập build.
- Chạy backend bằng user không phải root.
- Không nhúng secret hoặc private config vào image layer.
- Giới hạn production dependencies và system packages.
- Scan image để phát hiện OS/package vulnerabilities.
- Tạo SBOM nếu pipeline hỗ trợ.
- Ký image hoặc xác thực provenance theo quy trình supply chain của tổ chức.
- Giới hạn quyền push/pull registry.
- Có lịch cập nhật base image và rebuild khi có security fix.

Dockerfile mặc định của Backstage đã chuyển sang user `node`; không thay bằng root nếu không có lý do được review. Nếu muốn chạy read-only filesystem hoặc drop capabilities, kiểm tra trước xem plugin/runtime có cần ghi vào `/tmp`, cache hoặc thư mục khác không và mount writable path tối thiểu.

Backstage có một số Dockerfile hardened do cộng đồng đóng góp. Chúng không được maintain cùng nhịp với Dockerfile mặc định của app; nếu sử dụng, phải pin version/digest và tự chịu trách nhiệm cập nhật, kiểm thử tương thích.

## 30. Kiểm tra image trước khi deploy

Sau khi build, thực hiện các kiểm tra:

~~~bash
docker image inspect backstage:local
docker history backstage:local
docker run --rm -p 7007:7007 backstage:local
~~~

Kiểm tra:

- Image architecture và base image đúng.
- Process chạy bằng user không phải root.
- `NODE_ENV` là production.
- Backend start thành công.
- Frontend được phục vụ tại backend URL nếu app dùng app-backend.
- Không có config key hoặc secret bị lộ trong image history/layers.
- Database/auth provider có thể truy cập khi chạy trong môi trường tích hợp.
- Container dừng đúng cách khi nhận SIGTERM.

Port mặc định trong ví dụ Backstage là 7007. Nếu app cấu hình port khác, điều chỉnh mapping và health probe theo port thực tế.

## 31. Runtime readiness và vận hành container

Image build thành công chưa chứng minh service đã sẵn sàng phục vụ. Khi chạy trong Docker Compose, Kubernetes hoặc nền tảng container, cấu hình:

- Port container và service mapping đúng.
- Environment variables/secret được inject trước khi process khởi động.
- Database đã sẵn sàng và có kết nối mạng.
- Readiness probe kiểm tra endpoint thực sự phù hợp với app.
- Startup probe đủ thời gian cho plugin/backend khởi động.
- Liveness probe không quá nhạy khiến container restart liên tục.
- Log được gửi ra stdout/stderr để nền tảng thu thập.
- SIGTERM được chuyển tới Node process và thời gian graceful shutdown phù hợp.

Không mặc định endpoint `/health` tồn tại trong mọi Backstage app. Dùng health endpoint đã cấu hình hoặc endpoint được tổ chức triển khai và kiểm thử.

## 32. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Docker không tìm thấy `yarn.lock` | Build context đặt ở `packages/backend` | Chạy Docker build từ root repository |
| Không tìm thấy `skeleton.tar.gz` | Chưa build backend hoặc sai output path | Chạy `yarn tsc` và `yarn build:backend` |
| Không tìm thấy `bundle.tar.gz` | Backend bundle chưa được tạo | Kiểm tra build log và backend package script |
| Yarn install trong image lỗi | Thiếu `.yarn`, `.yarnrc.yml`, manifest hoặc sai Yarn version | So khớp file copy với app workspace |
| Permission denied khi giải nén | BuildKit/ownership sai | Bật BuildKit và kiểm tra `USER`/`COPY --chown` |
| Native module không load | Node version/architecture không khớp | Đồng bộ Node base và build host; build đúng architecture |
| `better-sqlite3` load lỗi | Thiếu system library hoặc native dependency | Cài runtime library hoặc điều chỉnh dependency theo DB sử dụng |
| Image không tìm thấy config | Dockerfile không copy config được tham chiếu | Kiểm tra `COPY app-config*.yaml` và `CMD` |
| Config placeholder chưa resolve | Thiếu env runtime | Cấp biến qua secret/config manager và chạy config check |
| Container khởi động rồi thoát | Backend startup error hoặc DB/auth không sẵn sàng | Xem container logs và dependency connectivity |
| Frontend không được phục vụ | App backend plugin bị gỡ hoặc bundle frontend không được build | Kiểm tra app-backend và build pipeline |
| Image quá lớn | Context/layer chứa cache hoặc dependencies thừa | Kiểm tra `.dockerignore`, `docker history`, production focus |
| Image chứa file secret | Secret bị copy trong context hoặc config | Xóa khỏi source, ignore file và rebuild image sạch |
| Build dùng code cũ | Cache hoặc backend dist không được cập nhật | Build backend lại; thử `--no-cache` để chẩn đoán |
| Registry push bị từ chối | Sai quyền hoặc tag/registry path | Kiểm tra registry credential và repository permission |

Thứ tự điều tra nên là **Node/Yarn version → install → type definitions → backend bundle → Docker context/ignore → image layers → runtime config → database/auth/network → registry**.

## 33. Bài thực hành

Đóng gói một image cho DEVOPS_BACKSTAGE:

1. Xác nhận app đang dùng Node.js và Yarn version nào.
2. Kiểm tra Dockerfile tại `packages/backend/Dockerfile` và `.dockerignore` ở root.
3. Xác định root scripts cho install, type-check, backend build và image build.
4. Chạy `yarn install --immutable`.
5. Chạy `yarn tsc`.
6. Chạy `yarn build:backend` hoặc script build backend tương đương của app.
7. Xác nhận `packages/backend/dist/skeleton.tar.gz` và `bundle.tar.gz` tồn tại.
8. Build image bằng root build context.
9. Kiểm tra image metadata và user runtime.
10. Chạy container local với test runtime config.
11. Kiểm tra TechDocs builder/generator mode và các runtime dependencies tương ứng.
12. Kiểm tra frontend, backend API, authentication và database connection.
13. Gắn tag release và commit SHA.
14. Push image lên registry test.
15. Kéo image từ registry và chạy lại smoke test.
16. Kiểm tra image không chứa secret và có scan result.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Node/Yarn | Host build tương thích Docker base image | ... |
| Dependencies | Install immutable thành công | ... |
| Type check | Type definitions được tạo | ... |
| Backend build | Skeleton và bundle được tạo | ... |
| Docker context | Root repository được dùng | ... |
| Docker image | Build hoàn tất và có tag | ... |
| Runtime | Container start và phục vụ app | ... |
| Config | Production config được validate | ... |
| Database/Auth | Dependency kết nối thành công | ... |
| Registry | Image push/pull thành công | ... |
| Security | Không có secret; image scan được lưu | ... |

## 34. Checklist trước khi merge hoặc release

- [ ] Dockerfile của app hiện tại đã được đọc và hiểu.
- [ ] Node.js host version khớp Node base image.
- [ ] Yarn version và lockfile được giữ đồng bộ.
- [ ] `yarn install --immutable` thành công.
- [ ] Type definitions được build trước backend bundle.
- [ ] Backend bundle có skeleton và bundle archive.
- [ ] Docker build dùng root repository làm context.
- [ ] `.dockerignore` khớp host build hoặc multi-stage build đang dùng.
- [ ] Không gửi secret hoặc file local config vào build context.
- [ ] Dockerfile chỉ cài production dependencies trong final image.
- [ ] Runtime process chạy bằng user không phải root.
- [ ] Native dependencies có runtime libraries tương ứng.
- [ ] Production config được validate bằng Config CLI.
- [ ] Secret được cấp lúc runtime, không nằm trong image.
- [ ] TechDocs builder/generator mode đã được phản ánh đúng trong Dockerfile và runtime config.
- [ ] Nếu TechDocs generator chạy local, Python/MkDocs packages được cài và pin tương thích.
- [ ] Nếu TechDocs builder external, CI publish docs và backend có quyền đọc storage.
- [ ] Nếu TechDocs generator chạy trong Docker, Docker daemon access được thiết kế và bảo vệ rõ ràng.
- [ ] Database production và authentication provider đã sẵn sàng.
- [ ] Container smoke test qua HTTP thành công.
- [ ] Image tag có version/commit SHA và có thể truy vết.
- [ ] Image được push lên registry và digest được ghi nhận.
- [ ] Vulnerability scan/SBOM/signature được thực hiện theo policy.
- [ ] Readiness/liveness và graceful shutdown được kiểm tra.
- [ ] Có quy trình rebuild khi base image hoặc dependency có security fix.

Người học hoàn thành chủ đề **Triển khai — Đóng gói Docker image theo hướng dẫn cho ứng dụng đang sử dụng** khi có thể tạo backend bundle, đóng gói bằng Dockerfile phù hợp với workspace hiện tại, chạy thử container với runtime configuration và phát hành image có thể truy vết. Đây là bước tạo artifact chuẩn để **DEVOPS_BACKSTAGE** được triển khai nhất quán trên các môi trường container.

## Tài liệu tham khảo

- [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/)
- [Backstage — Building a Docker image (Golden Path)](https://backstage.io/docs/golden-path/deployment/docker/)
- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/)
- [Backstage — Build Module](https://backstage.io/docs/tooling/cli/module-build/)
- [Backstage — Configuring Backstage](https://backstage.io/docs/conf/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Database](https://backstage.io/docs/backend-system/core-services/database/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/)
- [Docker — Build context](https://docs.docker.com/build/concepts/context/)
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
