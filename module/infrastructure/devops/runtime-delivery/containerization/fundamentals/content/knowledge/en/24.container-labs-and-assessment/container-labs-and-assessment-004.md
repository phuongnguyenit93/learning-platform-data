# Bài thực hành tổng hợp và đánh giá năng lực nền tảng

## Lab đo cache hit hoặc miss và giảm kích thước runtime image

Một lần build container có thể mất nhiều thời gian vì phải tải dependency, biên dịch mã nguồn và tạo filesystem cho image. BuildKit giảm thời gian lặp lại bằng cách lưu kết quả của từng build step và dùng lại khi đầu vào của step không thay đổi. Đồng thời, Docker multi-stage build cho phép tách toolchain và dependency phát triển khỏi image chạy ứng dụng. Lab này đo cache hit/miss bằng output của BuildKit, chủ động thay đổi đầu vào để quan sát cache invalidation, rồi so sánh image một stage với runtime image đã tối giản.

Mục tiêu không chỉ là làm image nhỏ hơn. Người học cần giải thích được vì sao một step được cache, vì sao thay đổi source không nhất thiết làm cài lại dependency, dữ liệu nào được giữ trong runtime image và số đo kích thước đang phản ánh dung lượng local hay dung lượng truyền qua registry. Kết quả cần được ghi lại từ chính lần chạy lab; không suy đoán phần trăm tiết kiệm hoặc thời gian build khi chưa đo.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Lab này kết nối ba khía cạnh: build cache để tăng tốc tạo image, multi-stage build để phân tách môi trường build khỏi runtime, và đo lường để xác nhận thay đổi có thực sự cải thiện quy trình.

### 1. Kết quả cần đạt

Sau lab, người học có thể:

- Giải thích cache hit và cache miss ở cấp build step.
- Đọc output BuildKit với chế độ progress plain để nhận biết step được dùng lại.
- Thiết kế thứ tự COPY và RUN để thay đổi source không làm mất cache dependency không liên quan.
- Phân biệt layer cache với BuildKit cache mount.
- Chủ động tạo cache miss bằng thay đổi nội dung đầu vào và bằng tùy chọn no-cache.
- Dùng multi-stage build để loại compiler, dev dependency và source không cần thiết khỏi runtime image.
- Đo kích thước image bằng Docker CLI và hiểu giới hạn của từng phép đo.
- Xác minh runtime image chạy được, chạy bằng user không phải root và chỉ chứa artifact cần thiết.

### 2. Chuẩn bị môi trường

Yêu cầu:

- Docker Engine có BuildKit và Docker Buildx.
- Một builder có thể build image Linux.
- Terminal có Docker CLI; ví dụ lệnh trong lab dùng shell kiểu POSIX.
- Node.js chỉ cần nếu muốn tạo package-lock.json trên máy host; build trong Docker dùng Node image.
- Kết nối tới registry để tải base image và npm package ở lần build đầu tiên.
- Đủ dung lượng đĩa để giữ hai image so sánh và build cache.

Kiểm tra phiên bản và builder:

~~~bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

BuildKit thường được dùng mặc định với Buildx. Nếu builder chưa được chọn hoặc không hỗ trợ driver mong muốn, có thể tạo builder riêng:

~~~bash
docker buildx create --name cache-lab-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

Lệnh tạo builder chỉ cần chạy một lần cho môi trường lab. Builder dùng driver docker-container chạy BuildKit trong container riêng và có thể hỗ trợ các cache exporter như registry. Không tạo builder mới mỗi lần build nếu muốn đo cache được giữ lại giữa các lần chạy.

### 3. Cấu trúc project mẫu

Tạo một project Node.js TypeScript nhỏ:

~~~text
cache-lab/
├── .dockerignore
├── Dockerfile
├── Dockerfile.baseline
├── package.json
├── package-lock.json
├── tsconfig.json
└── src/
    └── server.ts
~~~

File package.json:

~~~json
{
  "name": "container-cache-lab",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "build": "tsc -p tsconfig.json",
    "start": "node dist/server.js"
  },
  "dependencies": {
    "express": "^4.21.2"
  },
  "devDependencies": {
    "@types/express": "^4.17.21",
    "@types/node": "^22.10.0",
    "typescript": "^5.7.2"
  }
}
~~~

Tạo lockfile và commit lockfile vào project:

~~~bash
npm install
~~~

Trong build lặp lại, dùng npm ci để cài đúng dependency đã khóa trong package-lock.json. Không xóa hoặc bỏ lockfile khi đo cache vì khi đó kết quả có thể thay đổi theo thời điểm resolve dependency.

File tsconfig.json:

~~~json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "CommonJS",
    "moduleResolution": "Node",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "rootDir": "src",
    "outDir": "dist"
  },
  "include": ["src/**/*.ts"]
}
~~~

File src/server.ts:

~~~typescript
import express from "express";

const app = express();
const port = Number(process.env.PORT || 3000);

app.get("/", (_request, response) => {
  response.send("Container cache lab");
});

app.get("/health", (_request, response) => {
  response.status(200).json({ status: "ok" });
});

app.listen(port, "0.0.0.0", () => {
  console.log("Listening on port " + port);
});
~~~

File .dockerignore:

~~~text
node_modules
dist
.git
coverage
.buildx-cache
npm-debug.log
~~~

Không đưa node_modules của máy host vào build context. Dependency native có thể được cài cho OS/CPU của host và không tương thích với image Linux hoặc kiến trúc đích. Docker nên cài dependency trong môi trường build phù hợp với image.

### 4. Tạo Dockerfile baseline một stage

Baseline cố ý đưa cả dependency phát triển và source vào image cuối:

~~~dockerfile
FROM node:22-bookworm-slim

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY tsconfig.json ./
COPY src ./src
RUN npm run build

ENV NODE_ENV=production
EXPOSE 3000
CMD ["npm", "start"]
~~~

Image baseline có thể chạy ứng dụng nhưng vẫn chứa TypeScript compiler, type definitions, dependency phát triển, source TypeScript và các file build cần thiết. Nó được dùng làm mốc so sánh, không phải cấu hình đề xuất cho production.

### 5. Thiết kế Dockerfile multi-stage cho runtime

Dockerfile tối ưu tách dependency build, bước compile, dependency production và runtime:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-bookworm-slim AS build-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm npm ci

FROM build-deps AS build
COPY tsconfig.json ./
COPY src ./src
RUN npm run build

FROM node:22-bookworm-slim AS prod-deps
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN --mount=type=cache,id=npm-cache,target=/root/.npm npm ci --omit=dev

FROM node:22-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=prod-deps --chown=node:node /app/node_modules ./node_modules
COPY --from=build --chown=node:node /app/dist ./dist
COPY --chown=node:node package.json ./
USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
~~~

Các stage có trách nhiệm riêng:

| Stage | Nội dung | Có vào runtime image không? |
|---|---|---|
| build-deps | Node, npm và toàn bộ dependency gồm devDependencies | Không |
| build | Source TypeScript, tsconfig và output dist | Chỉ lấy thư mục dist |
| prod-deps | Chỉ dependency production | Chỉ lấy node_modules |
| runtime | Node runtime, production node_modules, dist và package.json | Có |

Runtime image không nhận TypeScript compiler, type definitions, source và npm cache của các stage build. Lệnh COPY --from chỉ đưa artifact được chọn sang stage cuối. Cấu hình USER node chạy process bằng user không phải root.

Hai stage dependency dùng cùng cache mount npm-cache để tái sử dụng các gói đã tải. Cache mount là dữ liệu cache của builder, không được copy vào filesystem image cuối. Khi npm ci phải chạy lại do lockfile thay đổi, cache mount vẫn có thể giúp giảm thời gian tải package.

Ví dụ dùng cùng base image node:22-bookworm-slim ở baseline và runtime để phép so sánh tập trung vào phần dependency/source bị loại khỏi image. Có thể thử base image nhỏ hơn hoặc distroless sau khi đã có baseline ổn định; khi đó cần kiểm tra libc, certificate, timezone, native module và khả năng debug.

### 6. Cache của BuildKit hoạt động ở cấp build step

BuildKit biểu diễn quá trình build thành các vertex/step. Kết quả của step có thể được lưu và tái sử dụng khi đầu vào liên quan không thay đổi. Những đầu vào thường ảnh hưởng cache:

- Nội dung Dockerfile instruction và các tham số của instruction.
- Image nền và digest của stage trước.
- File hoặc thư mục được COPY/ADD.
- Build argument được sử dụng trong step.
- Kết quả của các step phụ thuộc trước đó.
- Các mount hoặc secret có semantics cache riêng.

Nếu BuildKit tìm được kết quả tương ứng, output progress thường hiển thị CACHED. Nếu đầu vào thay đổi, step đó và các step phụ thuộc phía sau có thể phải chạy lại.

Cache không đơn giản là “Docker đã từng build project này”. Nó gắn với nội dung và chuỗi phụ thuộc của từng step. Một thay đổi ở đầu chuỗi có thể làm mất cache của nhiều step sau; một thay đổi ở cuối chuỗi thường chỉ ảnh hưởng một phần nhỏ.

### 7. Vì sao thứ tự COPY ảnh hưởng cache?

Một Dockerfile kém tối ưu thường copy toàn bộ source trước khi cài dependency:

~~~dockerfile
FROM node:22-bookworm-slim
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
~~~

Khi source thay đổi, checksum đầu vào của COPY . . thay đổi. Step COPY miss, nên npm ci phía sau có thể phải chạy lại dù package.json và package-lock.json không đổi.

Dockerfile tối ưu tách manifest dependency khỏi source:

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json ./
COPY src ./src
RUN npm run build
~~~

Khi chỉ sửa file trong src, các step copy package manifest và npm ci có thể được cache. Chỉ step copy source và build bị chạy lại. Khi package-lock.json thay đổi, step cài dependency bị invalidated và các step phụ thuộc phía sau cần chạy lại.

Với COPY/ADD, Docker tính checksum nội dung file để quyết định cache. Thay đổi chỉ ở mtime của file không nhất thiết làm cache miss. Để kiểm tra invalidation, hãy thay đổi nội dung file có liên quan, không chỉ dùng touch.

### 8. Phân biệt layer cache và cache mount

Hai cơ chế đều giúp build nhanh hơn nhưng lưu loại dữ liệu khác nhau:

| Cơ chế | Lưu gì? | Khi nào được dùng lại? | Có nằm trong runtime image? |
|---|---|---|---|
| Instruction/layer cache | Kết quả filesystem và metadata của build step | Khi instruction và đầu vào tương ứng còn khớp | Chỉ khi layer thuộc stage được đưa vào image cuối |
| BuildKit cache mount | Dữ liệu tạm để công cụ build tái sử dụng, ví dụ npm download cache | Khi builder giữ cache mount và instruction mount được thực thi lại | Không tự động |
| External build cache | Metadata và kết quả cache được xuất ra local/registry/remote backend | Khi build sau import cache tương ứng | Không |
| Image layer | Filesystem delta của image | Khi image được pull hoặc tạo container | Có nếu thuộc image cuối |

Ví dụ:

~~~dockerfile
RUN --mount=type=cache,id=npm-cache,target=/root/.npm npm ci
~~~

Nếu step RUN được cache hoàn toàn, npm ci không chạy lại. Nếu step bị cache miss, npm ci chạy lại nhưng có thể đọc các package đã tải trong cache mount. Cache mount giúp tăng tốc lần chạy lại; nó không biến step đó thành cache hit.

Không copy thư mục cache npm vào runtime image. Nếu một cache mount được mount vào đường dẫn trong stage build, nội dung cache mount không được commit vào layer như file thông thường.

### 9. Lab A — Build lần đầu và quan sát cache miss

Chạy build optimized lần đầu:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:optimized \
  .
~~~

Ở lần đầu, builder thường chưa có kết quả cache cho project. Các step tải base image, cài dependency, compile và tạo runtime image sẽ thực thi. Output có thể cho thấy các step tải image hoặc chạy RUN; không có CACHED cho những step chưa có kết quả tương ứng.

Ghi lại:

- Tổng thời gian build.
- Các step có thời gian chạy đáng kể.
- Step nào tải dependency.
- Step nào compile source.
- Dung lượng image được tạo.
- Builder và platform đã dùng.

Không so sánh thời gian lần đầu với lần sau nếu lần đầu còn tải base image hoặc dependency từ Internet mà lần sau đã có dữ liệu trong local cache. Hãy ghi chú rõ trạng thái mạng và cache ban đầu.

### 10. Lab B — Build lại không thay đổi đầu vào

Chạy lại đúng lệnh và cùng builder:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:optimized \
  .
~~~

Quan sát output. Các step có cùng đầu vào có thể hiện CACHED. Nếu một số step vẫn chạy, kiểm tra:

- Có dùng builder khác lần đầu hay không.
- Dockerfile hoặc file trong build context có thay đổi không.
- Base image hoặc build argument có khác không.
- Có dùng --no-cache ở lần build trước/sau không.
- External cache đã được import chưa.
- Cache có bị dọn hoặc builder/container BuildKit bị thay mới không.

Đánh dấu từng step:

| Step | Kết quả lần đầu | Kết quả lần hai | Ghi chú |
|---|---|---|---|
| Pull base image | Điền theo output | Điền theo output | Có thể không tải lại nếu đã có local |
| COPY package manifests | Điền theo output | Điền theo output | Đầu vào ổn định thì có thể CACHED |
| npm ci | Điền theo output | Điền theo output | Phụ thuộc manifest và stage trước |
| COPY source | Điền theo output | Điền theo output | Phụ thuộc nội dung source |
| npm run build | Điền theo output | Điền theo output | Phụ thuộc source và dependency |
| Tạo runtime stage | Điền theo output | Điền theo output | Phụ thuộc artifact được copy |

Không mặc định mọi dòng pull base image đều phải hiện CACHED. BuildKit có thể kiểm tra metadata của image nền nhưng vẫn sử dụng nội dung đã có tại local.

### 11. Lab C — Thay source để tạo cache miss có giới hạn

Sửa nội dung response ở route gốc trong src/server.ts, ví dụ đổi chuỗi thành Container cache lab version 2. Lưu file rồi build lại:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:source-change \
  .
~~~

Kết quả mong đợi:

- Step copy package.json và package-lock.json vẫn có thể là CACHED.
- Step cài dependency build có thể là CACHED.
- Step copy source bị cache miss.
- Step npm run build phải chạy lại.
- Stage runtime copy dist mới và tạo image tag mới.
- Stage cài production dependency có thể vẫn được cache nếu manifest và base image không đổi.

Đây là lý do tách COPY dependency manifest khỏi COPY source giúp build hiệu quả. Nếu Dockerfile chỉ dùng COPY . . trước npm ci, thay đổi source có thể làm npm ci chạy lại không cần thiết.

Lưu ý: chỉ thay mtime bằng touch không phải cách đáng tin cậy để tạo cache miss cho COPY. Hãy thay đổi byte nội dung của file được copy.

### 12. Lab D — Thay lockfile để quan sát dependency cache miss

Thay đổi một dependency có chủ đích trong package.json, sau đó cập nhật package-lock.json bằng npm install trên host hoặc quy trình quản lý dependency của project. Build lại:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:dependency-change \
  .
~~~

Do package-lock.json thay đổi, step COPY manifest và step npm ci trong build-deps/prod-deps có thể bị invalidated. Các step compile và runtime phụ thuộc các stage đó cũng có thể chạy lại.

Nếu chỉ sửa package.json mà không cập nhật lockfile, npm ci có thể báo lockfile không đồng bộ. Trong dự án thật, package.json và package-lock.json cần được cập nhật cùng nhau và review như một thay đổi dependency.

### 13. Lab E — Ép build không dùng instruction cache

Để tạo một lần build đối chứng, dùng --no-cache:

~~~bash
docker buildx build \
  --no-cache \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:no-cache \
  .
~~~

--no-cache yêu cầu không sử dụng build cache cho các instruction của lần build này. Nó hữu ích để đo chi phí build lạnh hoặc xác minh build có thể tái tạo từ đầu. Nó không đồng nghĩa với việc xóa mọi dữ liệu cache của builder, và không nhất thiết buộc base image được tải lại.

Nếu muốn kiểm tra base image mới hơn, dùng --pull:

~~~bash
docker buildx build --pull --progress=plain --load -f Dockerfile -t cache-lab:pull-base .
~~~

--pull và --no-cache giải quyết hai mục đích khác nhau. --pull yêu cầu kiểm tra/cập nhật image nền; --no-cache bỏ qua cache instruction. Kết hợp hai tùy chọn chỉ khi thực sự muốn đo build với base image được cập nhật và không dùng instruction cache.

### 14. Đọc output progress plain

Dùng --progress=plain để có log dễ lưu và so sánh. Một output rút gọn có thể giống:

~~~text
[build-deps 1/4] FROM node:22-bookworm-slim
[build-deps 2/4] WORKDIR /app
[build-deps 3/4] COPY package.json package-lock.json ./
[build-deps 4/4] RUN npm ci

[build 1/3] COPY tsconfig.json ./
[build 2/3] COPY src ./src
[build 3/3] RUN npm run build
~~~

Ở lần chạy sau, một số dòng có thể kèm trạng thái CACHED. Đây là ví dụ hình thức, không phải output cam kết của mọi phiên bản BuildKit. Số thứ tự step và cách hiển thị có thể khác theo Dockerfile frontend.

Để so sánh công bằng:

1. Dùng cùng builder.
2. Dùng cùng platform.
3. Dùng cùng commit và build arguments.
4. Giữ cùng trạng thái base image.
5. Chỉ thay một loại đầu vào trong mỗi thí nghiệm.
6. Lưu output đầy đủ của mỗi lần build.
7. Ghi nhận cả step CACHED và step được thực thi.

Không chỉ đếm số dòng CACHED. Một step tải dependency lớn có thể đáng kể hơn nhiều step COPY nhỏ. Ghi nhận thời gian và vai trò của từng step để xác định lợi ích thực tế.

### 15. Đo thời gian build

Trên Linux/macOS có thể dùng time:

~~~bash
time docker buildx build --progress=plain --load -f Dockerfile -t cache-lab:optimized .
~~~

Trên PowerShell:

~~~powershell
Measure-Command {
  docker buildx build --progress=plain --load -f Dockerfile -t cache-lab:optimized .
}
~~~

Đo nhiều lần và ghi rõ:

- Cold build: builder chưa có cache phù hợp.
- Warm build: build lại không đổi đầu vào.
- Source change: chỉ source thay đổi.
- Dependency change: lockfile thay đổi.
- No-cache build: instruction cache bị bỏ qua.

Thời gian có thể biến động do registry, DNS, network, CPU, disk, tải của runner, cache filesystem và tiến trình khác trên host. Không kết luận hiệu quả chỉ từ một lần đo.

### 16. Lab F — So sánh kích thước baseline và runtime image

Build baseline:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile.baseline \
  -t cache-lab:baseline \
  .
~~~

Build optimized:

~~~bash
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile \
  -t cache-lab:optimized \
  .
~~~

Hai Dockerfile dùng cùng base image node:22-bookworm-slim để giảm yếu tố gây nhiễu. Khác biệt chính là runtime image optimized chỉ lấy production dependencies và build output, trong khi baseline giữ cả dev dependencies và source.

Đọc kích thước:

~~~bash
docker image ls cache-lab
docker image inspect cache-lab:baseline --format '{{.Size}}'
docker image inspect cache-lab:optimized --format '{{.Size}}'
~~~

Trường Size trong image inspect trả số byte theo cách Docker Engine báo kích thước image. Ghi lại số liệu thực tế, đổi sang MiB bằng cách chia cho 1.048.576 nếu cần. Không tự điền số minh họa thay cho kết quả trên máy.

Ghi nhận layer:

~~~bash
docker history --no-trunc cache-lab:baseline
docker history --no-trunc cache-lab:optimized
~~~

Docker history giúp xem layer/instruction đóng góp vào image. Một số layer có thể hiển thị kích thước 0B do metadata hoặc layer rỗng. Kích thước hiển thị trong history không phải lúc nào cũng cộng đơn giản thành dung lượng đĩa có thể thu hồi vì layer có thể dùng chung.

### 17. Phân biệt kích thước local với kích thước truyền qua registry

Các phép đo kích thước không nhất thiết cho cùng một con số:

| Chỉ số | Ý nghĩa |
|---|---|
| docker image ls / inspect Size | Kích thước image theo Docker Engine ở local, thường phản ánh dữ liệu layer đã giải nén |
| docker history | Phân rã kích thước theo layer/instruction trong image |
| Manifest descriptor size | Kích thước blob/layer được tham chiếu trong registry manifest, thường là kích thước blob đã nén |
| Dung lượng đĩa thực tế | Phụ thuộc layer sharing, snapshotter, image khác, container writable layer và cache |
| Thời gian pull | Phụ thuộc bytes truyền, network, registry, cache layer và giải nén |

Vì vậy, image local nhỏ hơn là tín hiệu tốt nhưng không tự chứng minh thời gian pull giảm theo cùng tỷ lệ. Khi tối ưu cho phân phối, cần đo manifest/layer size hoặc quan sát dung lượng tải từ registry và thời gian pull trên môi trường tương đương.

Xem tổng quan dung lượng Docker:

~~~bash
docker system df
docker system df -v
~~~

Các layer dùng chung có thể khiến dung lượng reclaimable khác tổng Size của image. Không cộng kích thước baseline và optimized rồi suy ra toàn bộ là hai bản lưu độc lập trên host.

### 18. Xác minh runtime image chỉ chứa thành phần cần thiết

Kiểm tra lịch sử image:

~~~bash
docker history --no-trunc cache-lab:optimized
~~~

Kiểm tra cấu hình:

~~~bash
docker image inspect cache-lab:optimized --format \
  'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

Nếu image có shell, có thể kiểm tra thư mục:

~~~bash
docker run --rm --entrypoint sh cache-lab:optimized -c 'find /app -maxdepth 2 -type d -print'
~~~

Lệnh trên phụ thuộc image có shell và find. Với image tối giản không có shell hoặc công cụ kiểm tra, dùng docker create và docker cp để lấy artifact cần kiểm tra, hoặc tạo debug stage riêng. Không thêm công cụ debug vào runtime image chỉ để tiện kiểm tra nếu production không cần chúng.

Kỳ vọng ở runtime stage của lab:

- Có /app/dist chứa JavaScript đã biên dịch.
- Có /app/node_modules chỉ với production dependency.
- Có package.json nếu ứng dụng cần metadata.
- Không có src TypeScript, tsconfig và TypeScript compiler.
- Không có thư mục npm cache của build stage.
- Process chạy bằng user node.

### 19. Kiểm tra ứng dụng sau khi tối giản

Chạy container:

~~~bash
docker run -d --name cache-lab-app -p 3000:3000 cache-lab:optimized
~~~

Gọi health endpoint:

~~~bash
curl --fail http://localhost:3000/health
~~~

Kết quả mong đợi là JSON có status ok. Kiểm tra process user:

~~~bash
docker exec cache-lab-app id
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' cache-lab-app
~~~

Sau khi hoàn thành:

~~~bash
docker rm -f cache-lab-app
~~~

Nếu ứng dụng không khởi động, kiểm tra log và dependency:

~~~bash
docker logs cache-lab-app
docker inspect cache-lab-app
~~~

Một runtime image nhỏ nhưng thiếu certificate, timezone data, shared library hoặc file runtime vẫn là image lỗi. Kích thước là một tiêu chí; tính đúng đắn và khả năng vận hành là điều kiện bắt buộc.

### 20. Những kỹ thuật giảm kích thước runtime image

| Kỹ thuật | Tác dụng | Lưu ý |
|---|---|---|
| Multi-stage build | Loại compiler và tool build khỏi stage cuối | Chỉ copy artifact runtime cần |
| Chỉ cài production dependency | Loại test framework, compiler và type package | Phải phân loại dependency đúng |
| Chọn base image phù hợp | Giảm filesystem nền | Kiểm tra libc, certificate và tương thích |
| .dockerignore | Giảm build context và tránh copy file không cần | Không tự giảm image nếu file bị loại vốn không được copy |
| COPY chọn lọc | Tránh đưa source, cache, log và file local vào image | Sắp xếp instruction để giữ cache |
| Dọn package manager cache | Tránh giữ cache trong layer runtime | Thực hiện trong cùng RUN nếu cache được tạo ở layer đó |
| Chạy non-root | Giảm quyền process trong container | Đảm bảo owner và permission phù hợp |
| Distroless hoặc minimal runtime | Loại shell và công cụ không cần | Khó debug trực tiếp, cần quy trình debug riêng |
| Binary static khi phù hợp | Giảm phụ thuộc shared library | Xem xét kích thước binary và yêu cầu bảo mật/cập nhật |

Với package hệ điều hành, gộp update/install và xóa package cache trong cùng RUN để dữ liệu cache không còn nằm trong layer đã commit. Ví dụ Debian:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Chỉ cài package runtime thực sự cần. Không xóa thư viện hoặc certificate mà ứng dụng cần để đạt con số nhỏ hơn.

### 21. Base image nhỏ hơn và distroless

Sau khi đã có phép đo với cùng base image, có thể thử thay runtime base bằng một image nhỏ hơn. Mỗi thay đổi cần kiểm tra:

- Runtime có đúng phiên bản và ABI mà ứng dụng yêu cầu không.
- Binary native hoặc native module có tương thích libc không.
- CA certificates có sẵn để gọi HTTPS không.
- Timezone data có cần cho ứng dụng không.
- User/group và thư mục writable đã tồn tại chưa.
- Có shell, package manager hoặc công cụ chẩn đoán không.
- Quy trình vá bảo mật và cập nhật base image có đáp ứng yêu cầu không.

Distroless image chỉ chứa runtime và dependency thiết yếu. Nó có thể giảm attack surface và kích thước nhưng không có shell/package manager thông thường. Hãy dùng image distroless phù hợp ngôn ngữ/runtime, kiểm tra entrypoint và cấu hình non-root theo tài liệu image đang chọn. Không copy một node_modules có native binary được build cho libc hoặc kiến trúc khác vào runtime distroless.

### 22. External cache cho CI runner dùng một lần

Cache local của builder có thể biến mất khi CI runner bị hủy. Với pipeline chạy trên runner ephemeral, có thể export/import cache qua registry:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/cache-lab:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/cache-lab:buildcache,mode=max \
  --progress=plain \
  --push \
  -t registry.example.com/team/cache-lab:release \
  .
~~~

Lần build sau dùng cùng --cache-from để import cache. Registry cache reference là artifact cache riêng; tag release là image được phát hành. mode=max có thể lưu cache của các stage trung gian để tăng khả năng reuse trong multi-stage build.

Ví dụ cần builder/driver hỗ trợ registry cache exporter và credential phù hợp. Không cấp quyền push rộng hơn mức cần thiết cho cache repository. Nếu nhiều branch cùng ghi một cache ref, cần quy ước tag/cache scope để tránh ghi đè hoặc giảm cache hit ngoài dự kiến.

External cache có thể tăng dung lượng registry và thời gian export/import. Đo lợi ích so với thời gian build tiết kiệm được, áp dụng retention cho cache và không nhầm cache artifact với release image.

### 23. Phân tích nguyên nhân cache miss

Khi một step bất ngờ không được cache, kiểm tra theo thứ tự:

1. Có dùng đúng builder/driver như lần trước không?
2. Dockerfile instruction hoặc build argument có thay đổi không?
3. File trong COPY/ADD có thay đổi nội dung không?
4. Có thay đổi package.json hoặc package-lock.json không?
5. Có thay đổi base image digest hoặc dùng --pull không?
6. Một step trước đó bị miss làm các step phụ thuộc phía sau phải chạy lại không?
7. Có dùng --no-cache hoặc cấu hình cache import/export khác không?
8. Cache local hoặc remote có bị xóa, hết hạn hoặc không truy cập được không?

Một số lệnh RUN phụ thuộc dữ liệu bên ngoài có thể trả kết quả khác theo thời gian dù command text không đổi. Build cache không tự hiểu mọi thay đổi ở repository/package server bên ngoài. Nếu cần cập nhật dependency, hãy cập nhật lockfile hoặc chủ động invalidation theo quy trình có thể tái lập; không dựa vào việc cache tự phát hiện dữ liệu remote đã đổi.

### 24. Bảng ghi kết quả lab

Điền số liệu đo được:

| Thí nghiệm | Cache hit/miss quan sát được | Thời gian | Image size | Ghi chú |
|---|---|---|---|---|
| Build optimized lần đầu | Điền theo output | Đo thực tế | Đo thực tế | Builder/cache ban đầu |
| Build optimized không đổi | Điền theo output | Đo thực tế | Đo thực tế | Warm build |
| Chỉ thay source | Điền theo output | Đo thực tế | Đo thực tế | Dependency stage có giữ cache không? |
| Thay lockfile | Điền theo output | Đo thực tế | Đo thực tế | Dependency stage bị invalidated |
| Build với --no-cache | Không dùng instruction cache | Đo thực tế | Đo thực tế | Build đối chứng |
| Baseline một stage | Theo output baseline | Đo thực tế | Đo thực tế | Có dev dependencies/source |
| Optimized runtime | Theo output optimized | Đo thực tế | Đo thực tế | Chỉ runtime artifact |

Tính phần trăm giảm kích thước local image:

~~~text
reduction_percent =
  (baseline_size - optimized_size) / baseline_size * 100
~~~

Đơn vị của baseline_size và optimized_size phải giống nhau. Nếu baseline bằng 0 hoặc phép đo không cùng loại, không tính tỷ lệ. Ghi rõ số liệu là byte, MiB, local uncompressed image size hay compressed registry layer size.

### 25. Câu hỏi phân tích sau lab

1. Build lần thứ hai có bao nhiêu step được hiển thị CACHED? Step nào vẫn chạy và vì sao?
2. Khi chỉ sửa src/server.ts, tại sao npm ci có thể tiếp tục được cache?
3. Khi package-lock.json thay đổi, những stage nào bị ảnh hưởng?
4. Vì sao chỉ dùng touch không phải cách chắc chắn để tạo cache miss cho COPY?
5. Cache mount npm-cache khác gì layer cache của RUN npm ci?
6. Runtime image loại bỏ được những thư mục và package nào so với baseline?
7. Vì sao hai image dùng cùng base image giúp phép so sánh dễ diễn giải hơn?
8. docker image inspect Size có phản ánh chính xác bytes truyền qua registry không?
9. Khi nào cần external cache trong CI runner ephemeral?
10. Nếu chuyển sang distroless, những thành phần runtime nào cần kiểm tra lại?

### 26. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Lần build thứ hai vẫn chạy npm ci | Lockfile/context thay đổi, builder khác hoặc cache đã mất | So sánh builder, checksum đầu vào và output progress |
| Sửa source làm dependency cài lại | COPY . . đứng trước npm ci | Copy package manifests và cài dependency trước khi copy source |
| Build báo npm ci không đồng bộ lockfile | package.json và package-lock.json lệch nhau | Cập nhật lockfile bằng npm install rồi commit cả hai |
| Runtime thiếu module | Runtime stage copy nhầm node_modules hoặc chỉ copy dev/prod sai | Dùng prod-deps stage và kiểm tra dependency production |
| Image nhỏ nhưng app không chạy | Thiếu thư viện, certificate, file hoặc ABI | Kiểm tra log, dynamic dependency và runtime filesystem |
| Image local không giảm tương ứng với layer history | Layer sharing hoặc cách tính kích thước khác nhau | Dùng docker system df -v và đo đúng chỉ số |
| CI không có cache hit | Runner ephemeral không import/export cache | Dùng external cache hoặc builder bền vững |
| Cache hit nhưng dependency cần cập nhật | Cache không tự phát hiện thay đổi dữ liệu remote | Cập nhật lockfile hoặc invalidation có chủ đích |

### 27. Tiêu chí hoàn thành

- [ ] Buildx builder được xác nhận và dùng nhất quán.
- [ ] Project có package-lock.json được quản lý trong source.
- [ ] Dockerfile baseline và Dockerfile multi-stage cùng dùng base image tương đương.
- [ ] Lần build đầu và lần build lặp lại có output progress được lưu.
- [ ] Đã thay source để quan sát cache miss có giới hạn.
- [ ] Đã thay lockfile để quan sát dependency cache invalidation.
- [ ] Đã chạy một build với --no-cache để làm đối chứng.
- [ ] Đã so sánh image baseline và optimized bằng inspect/history.
- [ ] Đã ghi số liệu thực tế, đơn vị và điều kiện đo.
- [ ] Runtime image chạy được endpoint health.
- [ ] Process chạy bằng user không phải root.
- [ ] Đã xác nhận runtime image không chứa source và dev dependency không cần thiết.
- [ ] Đã phân biệt image size local với dung lượng layer truyền qua registry.
- [ ] Đã giải thích cache mount, instruction cache và external cache.

Lab này cho thấy BuildKit cache hoạt động theo build step và chuỗi phụ thuộc của step. Tách package manifest khỏi source giữ cache dependency khi chỉ thay mã nguồn; thay lockfile làm dependency step bị invalidated; --no-cache tạo phép đo đối chứng. Multi-stage build đưa compiler, dev dependency và source ra khỏi runtime image bằng cách chỉ copy production dependency cùng artifact đã biên dịch. Kết quả cần được xác minh bằng output progress, docker inspect, docker history, docker system df và kiểm thử ứng dụng, đồng thời ghi rõ phép đo local image size khác với dung lượng layer truyền qua registry.
