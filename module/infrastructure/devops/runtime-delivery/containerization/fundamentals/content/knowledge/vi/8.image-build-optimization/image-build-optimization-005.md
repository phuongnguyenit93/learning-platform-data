# Phân biệt làm mới base image với vô hiệu hóa cache build

## Bối cảnh và mục tiêu

Khi build container image, hai nhu cầu thường xuất hiện cùng lúc: sử dụng phiên bản mới của image nền và bảo đảm các bước build được thực thi lại. Docker cung cấp hai tùy chọn thường được nhắc đến là **--pull** và **--no-cache**. Chúng giải quyết hai vấn đề khác nhau.

- **--pull** yêu cầu builder thử lấy phiên bản mới của các image được tham chiếu, đặc biệt là image trong chỉ thị FROM.
- **--no-cache** yêu cầu build không tái sử dụng cache của các bước build, để những instruction cần thực thi được chạy lại.

Làm mới base image không đồng nghĩa với việc chạy lại mọi lệnh RUN. Ngược lại, vô hiệu hóa cache build không tự động bảo đảm builder tải base image mới từ registry. Nếu cần cả hai điều kiện, có thể kết hợp hai tùy chọn trong cùng một lệnh build.

Bài học thuộc chương **Build image, tối ưu cache và tổ chức multi-stage build** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt việc pull image nền mới với việc vô hiệu hóa cache của các bước build.
- Giải thích vì sao --pull không buộc mọi lệnh RUN thực thi lại.
- Giải thích vì sao --no-cache không tự làm mới tag base image đang dùng.
- Chọn cách dùng --pull, --no-cache hoặc kết hợp cả hai theo mục tiêu.
- Hiểu ảnh hưởng của tag có thể thay đổi và digest bất biến đến tính mới và tính tái lập.
- Nhận biết cache của RUN, COPY, cache mount và cache từ xa trong BuildKit.
- Thiết kế Dockerfile và pipeline CI để cập nhật dependency có kiểm soát.
- Chẩn đoán trường hợp build thành công nhưng vẫn dùng base image hoặc dependency cũ.

## Hai loại trạng thái cần làm mới

Một lần build image có thể phụ thuộc vào nhiều nguồn trạng thái:

1. **Base image:** filesystem và metadata được tham chiếu bởi FROM, ví dụ alpine:3.20 hoặc node:22.
2. **Build cache:** kết quả của các instruction trước đó, có thể được tái sử dụng nếu cache key khớp.
3. **Dependency bên ngoài:** package được tải trong RUN, artifact được lấy từ repository, mã nguồn được truy cập qua network.
4. **Cache mount:** thư mục cache do BuildKit duy trì giữa các lần build, chẳng hạn cache của npm, pip hoặc apt.
5. **Remote build cache:** cache được xuất sang hoặc nhập từ registry hay backend khác.

Có thể mô tả hai tùy chọn chính như sau:

    Registry
       |
       | --pull: thử lấy image tham chiếu mới hơn
       v
    Base image được dùng cho build
       |
       v
    Build instructions
       |
       | --no-cache: không tái sử dụng cache instruction
       v
    Thực thi các bước build và tạo layer
       |
       v
    Image đầu ra

--pull tác động đến quá trình phân giải và lấy image. --no-cache tác động đến việc sử dụng kết quả build đã lưu. Dependency bên ngoài và cache mount vẫn có quy tắc riêng; muốn làm mới chúng cần thiết kế lệnh build và cache tương ứng.

## Làm mới base image với --pull

### Base image được tham chiếu bởi FROM

Ví dụ Dockerfile:

    FROM alpine:3.20
    RUN apk add --no-cache curl
    COPY app.sh /usr/local/bin/app
    ENTRYPOINT ["/usr/local/bin/app"]

Khi build, builder cần có image alpine:3.20 để làm nền cho stage. Nếu máy đã có image này trong local content store, builder có thể dùng image hiện có theo tham chiếu và chính sách mặc định.

Lệnh:

    docker build -t demo-app:local .

yêu cầu builder thực hiện build. Nếu tag alpine:3.20 đã tồn tại cục bộ, không nên mặc định rằng builder luôn kiểm tra registry để lấy bản mới nhất của tag đó trong mọi lần build.

Dùng --pull:

    docker build --pull -t demo-app:local .

Tùy chọn này yêu cầu builder thử pull phiên bản mới của các image được tham chiếu. Nếu tag alpine:3.20 đã được registry cập nhật, builder có thể lấy nội dung mới và dùng nó làm base cho build.

Với Buildx:

    docker buildx build --pull -t demo-app:local .

Tùy chọn --pull hữu ích khi muốn nhận cập nhật từ image nền được phát hành dưới tag có thể thay đổi.

### --pull không có nghĩa là bỏ toàn bộ build cache

Giả sử Dockerfile:

    FROM alpine:3.20
    RUN apk add --no-cache curl
    COPY app.sh /app/app.sh

Lần đầu builder tải base image và thực hiện RUN, COPY. Sau đó, registry cập nhật alpine:3.20. Khi chạy:

    docker build --pull -t demo-app:local .

builder thử lấy base image mới. Nếu digest của base image thay đổi, cache key của các bước phụ thuộc vào base có thể thay đổi và các bước đó cần build lại. Tuy nhiên, --pull không phải lệnh vô hiệu hóa mọi cache một cách độc lập. Các bước không bị ảnh hưởng bởi thay đổi đầu vào vẫn có thể tận dụng cache nếu cache key phù hợp.

Ngược lại, nếu base image không thay đổi và instruction cùng đầu vào vẫn giống trước, builder vẫn có thể tái sử dụng cache. Điều này là bình thường: mục tiêu của --pull là làm mới image được tham chiếu, không phải buộc mọi bước build chạy lại.

### --pull không tự cập nhật mọi dependency

Ví dụ:

    FROM node:22
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    CMD ["node", "server.js"]

--pull có thể làm mới node:22. Nhưng nếu builder vẫn có thể dùng cache của instruction RUN npm ci do các đầu vào không đổi, package install có thể không được thực thi lại.

Ngay cả khi RUN được thực thi lại, kết quả dependency còn phụ thuộc package-lock.json, nguồn registry, version constraint và trạng thái repository. --pull chỉ giải quyết image được tham chiếu; nó không phải lệnh tổng quát để cập nhật mọi thư viện ứng dụng.

## Vô hiệu hóa build cache với --no-cache

### Build cache hoạt động ra sao?

Builder lưu kết quả các instruction để có thể tái sử dụng trong lần build sau. Khi instruction và các đầu vào liên quan khớp với cache key, builder có thể dùng lại kết quả thay vì thực thi lại bước đó.

Ví dụ:

    FROM node:22
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

Nếu package manifest và lockfile không đổi, bước COPY và RUN npm ci có thể được cache. Nếu chỉ file source thay đổi, builder có thể tái sử dụng dependency layer và chỉ chạy lại những bước phía sau bị ảnh hưởng.

Cache giúp giảm thời gian build, giảm tải registry package và cải thiện tốc độ feedback của developer. Nhưng cache có thể không phù hợp khi cần kiểm tra lại một bước phụ thuộc dữ liệu bên ngoài không được thể hiện trong cache key.

### --no-cache buộc thực hiện lại instruction

Lệnh:

    docker build --no-cache -t demo-app:local .

yêu cầu builder không sử dụng cache cho các bước build. Những instruction như RUN, COPY và các bước khác được xử lý lại theo build graph thay vì lấy kết quả từ instruction cache cũ.

Với Buildx:

    docker buildx build --no-cache -t demo-app:local .

Tùy chọn này hữu ích khi:

- Muốn xác minh một bước RUN có thực sự chạy thành công trên trạng thái dependency hiện tại.
- Nghi ngờ cache đang che giấu lỗi build.
- Cần kiểm tra một build sạch trong CI.
- Đang thay đổi quy trình cài dependency và muốn quan sát kết quả từ đầu.
- Điều tra vì sao một layer không được cập nhật như mong muốn.

### --no-cache không tự pull base image mới

Giả sử máy có alpine:3.20 cũ và Dockerfile dùng:

    FROM alpine:3.20
    RUN apk add --no-cache curl

Chạy:

    docker build --no-cache -t demo-app:local .

Builder sẽ không tái sử dụng cache instruction, nhưng tham chiếu FROM vẫn có thể được giải quyết từ image sẵn có theo hành vi pull mặc định. Không nên coi --no-cache là tương đương --pull.

Nếu cần lấy base image mới nhất theo tag và đồng thời thực hiện lại các bước build, hãy dùng:

    docker build --pull --no-cache -t demo-app:local .

Hai tùy chọn phối hợp vì chúng kiểm soát hai lớp trạng thái khác nhau.

## So sánh trực tiếp --pull và --no-cache

| Tiêu chí | --pull | --no-cache |
|---|---|---|
| Mục tiêu chính | Thử lấy image tham chiếu mới từ registry | Không tái sử dụng cache instruction của build |
| Tác động đến FROM | Có: làm mới image được tham chiếu khi có bản mới | Không tự yêu cầu pull bản mới |
| Tác động đến RUN | Không tự buộc mọi RUN chạy lại | Buộc thực hiện lại các bước build thay vì dùng cache instruction |
| Tác động đến COPY | Chỉ thay đổi gián tiếp nếu base hoặc đầu vào liên quan đổi | Không dùng cache cho bước COPY |
| Cập nhật package bên ngoài | Chỉ khi build step thực thi và lệnh package manager thực sự cập nhật | Build step được chạy lại, nhưng kết quả phụ thuộc lệnh và cache riêng |
| Loại bỏ cache mount | Không | Không nên giả định; cache mount có vòng đời và cơ chế riêng |
| Khi dùng riêng | Muốn refresh base image | Muốn build lại các instruction |
| Kết hợp | Dùng cùng --no-cache khi cần cả hai | Dùng cùng --pull khi cần cả hai |

Câu ghi nhớ:

- **--pull:** cập nhật nguồn image nền.
- **--no-cache:** bỏ qua kết quả cache của các bước build.
- **--pull --no-cache:** làm mới image được tham chiếu và chạy lại các bước build.

## Cache key và những gì khiến một bước được chạy lại

Cache không phải một nút bật/tắt đơn giản cho toàn bộ máy. Builder đánh giá cache key theo instruction và đầu vào liên quan.

### RUN

Với RUN, cache thường phụ thuộc nội dung instruction và trạng thái filesystem đầu vào. Builder không tự hiểu rằng package repository trên Internet vừa thay đổi.

Ví dụ:

    RUN apt-get update
    RUN apt-get install -y curl

Nếu instruction đầu tiên đã được cache, build có thể không chạy apt-get update lần nữa dù repository có package mới. Instruction thứ hai cũng có thể được tái sử dụng nếu cache key không thay đổi.

Cách viết thường dùng là kết hợp cập nhật metadata và cài package trong cùng một RUN:

    RUN apt-get update \
        && apt-get install -y --no-install-recommends curl \
        && rm -rf /var/lib/apt/lists/*

Cách này giảm nguy cơ dùng metadata package cũ do một bước update riêng bị cache. Tuy nhiên, nếu toàn bộ RUN vẫn được cache, lệnh vẫn không chạy lại. Khi thật sự cần thực thi lại, dùng chiến lược cache phù hợp như --no-cache hoặc cache bust có chủ đích.

### COPY và ADD

Cache của COPY/ADD xét nội dung và metadata liên quan của nguồn theo quy tắc builder. Nếu file nguồn thay đổi, cache key của bước đó thay đổi và bước COPY cùng các bước phụ thuộc phía sau cần được thực hiện lại.

Thay đổi chỉ ở mtime của file không nhất thiết làm cache COPY bị vô hiệu hóa. Vì vậy, không nên dùng thao tác touch file làm cách đáng tin cậy để buộc COPY chạy lại.

Nếu cần kiểm soát chính xác đầu vào, hãy đưa file hoặc tham số thực sự thay đổi vào build context hay build argument phù hợp.

### Thứ tự instruction

Dockerfile thường được tổ chức để các bước ít thay đổi nằm trước và các bước thường xuyên thay đổi nằm sau:

    FROM node:22
    WORKDIR /app

    COPY package.json package-lock.json ./
    RUN npm ci

    COPY src/ ./src/
    RUN npm run build

Khi source thay đổi nhưng lockfile không đổi, builder có thể giữ cache dependency và chỉ chạy lại bước copy source cùng build. Nếu COPY toàn bộ source lên trước npm ci, mỗi thay đổi source có thể làm dependency layer mất cache không cần thiết.

Tối ưu thứ tự instruction không làm thay đổi ý nghĩa --pull hay --no-cache. Nó giúp cache hoạt động hiệu quả trong các lần build thông thường.

## Cache mount và remote cache

### Cache mount của BuildKit

BuildKit hỗ trợ mount một thư mục cache vào build step:

    # syntax=docker/dockerfile:1
    FROM node:22
    WORKDIR /app

    COPY package.json package-lock.json ./

    RUN --mount=type=cache,target=/root/.npm \
        npm ci

Cache mount cho phép package manager tái sử dụng dữ liệu tải về giữa các lần build mà không phải đưa thư mục cache vào image layer cuối. Các lần build sau có thể nhanh hơn vì package đã có trong cache mount.

Cache mount có cơ chế lưu trữ riêng với instruction cache. Không nên giả định --no-cache sẽ xóa toàn bộ nội dung của mọi cache mount. Nó điều khiển việc tái sử dụng cache của instruction; cache mount có thể vẫn giữ dữ liệu tích lũy và được dùng lại theo cấu hình builder.

Nếu cần kiểm tra trong điều kiện cache mount rỗng, có thể dùng ID cache mới hoặc dọn cache bằng cơ chế quản lý builder phù hợp. Cần cân nhắc tác động vì cache mount có thể được chia sẻ giữa nhiều build và builder.

Ví dụ dùng ID riêng:

    RUN --mount=type=cache,id=npm-cache-v2,target=/root/.npm \
        npm ci

Đổi ID tạo một vùng cache mount khác theo cơ chế BuildKit, nhưng không nên liên tục đổi ID trong build thông thường vì sẽ làm mất lợi ích tái sử dụng cache.

### Remote build cache

BuildKit có thể nhập hoặc xuất cache từ backend bên ngoài, chẳng hạn registry:

    docker buildx build \
      --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
      --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
      -t registry.example.com/team/app:1.0 .

Remote cache hữu ích trong CI khi runner mới không có cache cục bộ. Tuy nhiên, remote cache vẫn là cache instruction; nó không thay thế việc pull base image mới.

Khi chẩn đoán, hãy xác định cả local cache, remote cache và cache mount. Việc chỉ nhìn thấy một image mới được pull không có nghĩa mọi bước build đã chạy lại; việc tắt instruction cache cũng không có nghĩa mọi dữ liệu cache phụ trợ đã bị xóa.

## Tag có thể thay đổi và digest bất biến

### Tag

Một tham chiếu như:

    FROM alpine:3.20

dùng tag để xác định image. Registry có thể cập nhật tag này để trỏ đến digest mới. Vì thế, tag thuận tiện cho việc nhận bản vá mà không phải sửa Dockerfile, nhưng kết quả build có thể khác nhau ở hai thời điểm.

--pull giúp builder thử lấy bản hiện tại của tag từ registry. Nếu tag không đổi nội dung hoặc registry không cung cấp bản mới, kết quả vẫn có thể giống lần trước.

### Digest

Có thể pin image bằng digest:

    FROM alpine:3.20@sha256:<digest>

Digest định danh nội dung cụ thể. Khi dùng digest, builder được yêu cầu dùng đúng image content được định danh đó, thay vì tự động chuyển sang nội dung mới khi tag được cập nhật.

--pull vẫn có thể giúp builder lấy nội dung digest được chỉ định nếu chưa có trong local store, nhưng digest không tự thay đổi sang phiên bản mới. Muốn cập nhật base image đã pin, cần chủ động thay digest sau khi kiểm tra và chấp thuận phiên bản mới.

### Tươi mới và tái lập

Có một trade-off giữa nhận cập nhật mới và bảo đảm cùng đầu vào cho mọi lần build:

- Dùng tag có thể thay đổi cùng --pull để chủ động nhận cập nhật từ registry.
- Dùng digest để khóa chính xác base image cho build có thể tái lập.
- Cập nhật digest định kỳ sau khi kiểm tra bản vá, thay vì thay đổi tùy ý.
- Khóa dependency bằng lockfile và version cụ thể.
- Ghi lại digest đầu vào và đầu ra để truy vết artifact.

Không có một tùy chọn build nào tự bảo đảm toàn bộ chuỗi build có thể tái lập. Kết quả còn phụ thuộc dependency bên ngoài, thời gian, kiến trúc, build arguments, secret, network và công cụ builder.

## Kết hợp các tùy chọn theo mục tiêu

### Chỉ muốn làm mới base image

    docker build --pull -t app:latest .

Dùng khi Dockerfile tham chiếu base image bằng tag có thể được cập nhật và mục tiêu là thử lấy phiên bản mới. Build cache của các bước vẫn có thể được sử dụng nếu đầu vào không đổi.

### Chỉ muốn chạy lại các bước build

    docker build --no-cache -t app:debug .

Dùng khi cần xác minh các instruction được thực thi lại. Base image có thể vẫn là nội dung đã có trong local store nếu không yêu cầu pull.

### Muốn làm mới base và bỏ instruction cache

    docker build --pull --no-cache -t app:refresh .

Đây là lựa chọn phù hợp khi muốn thử lấy base image mới và buộc các bước build chạy lại. Nó vẫn không bảo đảm mọi cache mount hoặc nguồn dependency bên ngoài đều rỗng hay bất biến.

### Chỉ vô hiệu hóa cache của một stage

Buildx hỗ trợ --no-cache-filter để vô hiệu hóa cache cho stage được chỉ định:

    docker buildx build \
      --no-cache-filter build \
      -t app:debug .

Cách này hữu ích khi muốn build lại stage build nhưng giữ cache của stage khác nếu cache key và dependency cho phép. Tên stage là alias được khai báo bằng AS trong FROM. Kiểm tra phiên bản Buildx và builder đang dùng để xác nhận tùy chọn được hỗ trợ.

### Dùng cache bust có chủ đích

Có thể thêm build argument làm cache key thay đổi:

    ARG CACHE_BUST=0
    RUN echo "cache key:" "$CACHE_BUST" \
        && ./scripts/build-dependencies.sh

Build với giá trị mới:

    docker build --build-arg CACHE_BUST=20261201 -t app:debug .

Thay đổi ARG có thể làm các bước phụ thuộc vào giá trị đó mất cache. Đây là cách có chủ đích cho một số workflow, nhưng không nên thêm biến ngẫu nhiên vào mọi build vì sẽ phá hiệu quả cache.

Build argument không phải cơ chế quản lý secret. Không truyền token hoặc mật khẩu qua ARG để tránh lộ trong metadata hoặc lịch sử build; dùng secret mount của BuildKit cho dữ liệu nhạy cảm.

## Quy trình cập nhật base image an toàn

Một quy trình CI có kiểm soát có thể gồm:

1. **Xác định base image:** liệt kê mọi FROM trong Dockerfile, kể cả các stage phụ và image dùng cho COPY --from.
2. **Kiểm tra nguồn:** xác nhận registry, tag hoặc digest, chính sách tin cậy và nguồn phát hành.
3. **Làm mới có chủ đích:** dùng --pull hoặc cập nhật digest được pin.
4. **Build lại phần cần thiết:** quyết định dùng cache thông thường, --no-cache hoặc --no-cache-filter theo mục tiêu kiểm thử.
5. **Kiểm tra dependency:** dùng lockfile, version cố định và repository có chính sách cập nhật rõ ràng.
6. **Chạy kiểm thử:** unit/integration test, smoke test và kiểm tra tương thích runtime.
7. **Quét image:** kiểm tra lỗ hổng và metadata image theo chính sách của tổ chức.
8. **Ghi nhận kết quả:** lưu digest base, digest image đầu ra, builder version và tham số build.
9. **Phát hành:** chỉ đẩy và triển khai artifact đã được kiểm tra.

Việc làm mới base image có thể đưa vào image các bản cập nhật hệ điều hành và thư viện nền, nhưng cũng có thể làm thay đổi hành vi runtime. Cần chạy test sau khi cập nhật, đặc biệt với ứng dụng phụ thuộc thư viện native hoặc phiên bản runtime cụ thể.

## Ví dụ Dockerfile và các tình huống build

### Dockerfile minh họa

    # syntax=docker/dockerfile:1
    FROM node:22-alpine AS deps
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN --mount=type=cache,target=/root/.npm \
        npm ci

    FROM node:22-alpine AS build
    WORKDIR /app
    COPY --from=deps /app/node_modules ./node_modules
    COPY . .
    RUN npm run build

    FROM node:22-alpine AS runtime
    WORKDIR /app
    ENV NODE_ENV=production
    COPY --from=build /app/dist ./dist
    COPY --from=deps /app/node_modules ./node_modules
    CMD ["node", "dist/server.js"]

Dockerfile có ba stage. Mỗi FROM tham chiếu base image. Khi dùng --pull, builder thử làm mới các image được tham chiếu. Khi base image mới làm thay đổi đầu vào của stage, cache phụ thuộc vào stage đó có thể không còn phù hợp.

--no-cache buộc các instruction build thực thi lại, nhưng cache mount /root/.npm vẫn có thể chứa package đã tải trước đó. Nếu package-lock.json khóa dependency, npm ci cài đúng dependency theo lockfile; cache mount chủ yếu giúp tăng tốc tải dữ liệu và không nên quyết định version dependency.

### Build thường ngày

    docker buildx build \
      -t registry.example.com/team/app:dev \
      .

Ưu tiên cache để có vòng lặp phát triển nhanh. Builder chỉ chạy lại những bước có cache key thay đổi.

### Kiểm tra base image mới

    docker buildx build \
      --pull \
      -t registry.example.com/team/app:base-refresh \
      .

Dùng khi muốn kiểm tra bản cập nhật base image mà vẫn giữ khả năng tái sử dụng cache cho những bước không bị ảnh hưởng.

### Build sạch để chẩn đoán

    docker buildx build \
      --no-cache \
      -t registry.example.com/team/app:clean-build \
      .

Dùng khi cần chạy lại instruction và kiểm tra lỗi có liên quan đến cache build. Base image vẫn cần được làm mới riêng nếu mục tiêu bao gồm cập nhật base.

### Cập nhật base và build sạch

    docker buildx build \
      --pull \
      --no-cache \
      -t registry.example.com/team/app:refresh-verify \
      .

Dùng trong một lần kiểm tra có chủ đích. Build sẽ tốn thời gian và tải dữ liệu nhiều hơn; không nhất thiết dùng cho mọi lần build developer.

## Chẩn đoán các trường hợp dễ nhầm

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Đã dùng --pull nhưng RUN cài package không chạy lại | Base digest không đổi hoặc bước RUN vẫn có cache hợp lệ | Kiểm tra digest base và cache log; dùng --no-cache nếu cần chạy lại |
| Đã dùng --no-cache nhưng base image vẫn cũ | Không yêu cầu pull và local base vẫn được dùng | Thêm --pull hoặc pull base image có chủ đích |
| Build lại nhưng dependency vẫn giống cũ | Lockfile khóa version; cache mount còn dữ liệu; repository chưa có bản mới | Kiểm tra lockfile, cache mount và lệnh package manager |
| --pull không thay đổi kết quả | Tag chưa được cập nhật, digest không đổi hoặc Dockerfile pin digest | Kiểm tra registry manifest và digest |
| --no-cache làm build lâu hơn nhiều | Mọi instruction phải thực thi lại và tải/cài dependency lại | Chỉ dùng khi cần; tối ưu Dockerfile và cache mount |
| CI dùng cache từ runner khác | Remote cache được import | Kiểm tra cache-from/cache-to và builder log |
| Đã build base mới nhưng stage cuối không đổi | Stage cuối dùng FROM khác hoặc copy artifact từ stage không phụ thuộc base vừa cập nhật | Kiểm tra tất cả FROM và dependency giữa các stage |

Khi đọc log BuildKit, cần phân biệt bước được báo CACHED với bước thực sự chạy. Tuy nhiên, log cache chỉ phản ánh instruction cache; nó không tự cho biết nội dung bên trong cache mount có mới hay không.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| --pull tương đương --no-cache | --pull làm mới image tham chiếu; --no-cache bỏ qua instruction cache |
| --no-cache luôn tải base image mới | Không; cần --pull nếu muốn thử cập nhật base |
| --pull luôn chạy lại mọi RUN | Không; các bước vẫn có thể dùng cache nếu đầu vào và cache key phù hợp |
| --no-cache xóa mọi cache trên máy | Không; nó không đồng nghĩa với dọn toàn bộ builder cache hoặc cache mount |
| --pull cập nhật package ứng dụng | Chỉ cập nhật image được tham chiếu; dependency cần được xử lý bởi lệnh package manager và lockfile |
| Dùng tag latest là build có thể tái lập | Tag có thể thay đổi; digest mới định danh chính xác nội dung |
| Build không cache luôn an toàn hơn | Có thể tăng thời gian, tải mạng và độ biến động dependency nếu không khóa version |
| Kết hợp --pull và --no-cache bảo đảm mọi dữ liệu đều mới | Cache mount, lockfile, repository, secret và nguồn bên ngoài vẫn có quy tắc riêng |

## Ghi nhớ

--pull và --no-cache điều khiển hai lớp trạng thái khác nhau. --pull yêu cầu builder thử lấy image mới hơn cho các tham chiếu như FROM; nó không tự buộc mọi instruction chạy lại. --no-cache yêu cầu không tái sử dụng instruction cache; nó không tự bảo đảm base image được pull mới.

Khi cần cả base image mới và thực thi lại các bước build, kết hợp:

    docker build --pull --no-cache -t app:refresh .

Sau đó vẫn cần kiểm soát dependency bằng lockfile, version cố định và nguồn package đáng tin cậy. Cache mount của BuildKit có vòng đời riêng; không nên giả định --no-cache xóa nội dung cache mount. Dùng tag khi muốn theo dõi cập nhật, dùng digest khi cần khóa nội dung, và cập nhật digest theo quy trình kiểm tra có kiểm soát để cân bằng tính mới với khả năng tái lập.
