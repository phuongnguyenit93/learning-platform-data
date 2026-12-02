# Thực hành phát hiện secret trong layer và xử lý bằng thu hồi hoặc thay khóa

Secret như password, API token, private key, registry credential hoặc cloud access key có thể lọt vào image trong quá trình build. Một lỗi phổ biến là sao chép file cấu hình vào image để cài dependency, dùng secret qua lệnh RUN, hoặc xóa file ở một layer sau rồi cho rằng dữ liệu đã biến mất. Image container được tạo từ các layer bất biến; thao tác xóa ở layer mới thường chỉ che file trong filesystem hợp nhất, còn nội dung ở layer cũ vẫn nằm trong image và có thể được khôi phục.

Khi phát hiện secret trong bất kỳ layer nào, hãy xem credential đó đã bị lộ. Xóa file khỏi layer cuối hoặc xóa tag không làm secret mất hiệu lực. Cần thu hồi hoặc thay credential trước, đánh giá nơi image và build artifact đã được phân phối, sau đó build lại image sạch từ nguồn tin cậy, triển khai bản mới và xử lý các bản sao cũ theo chính sách registry/cache. Thứ tự này ngăn một bản image cũ tiếp tục sử dụng credential còn hiệu lực.

Trong chương **An toàn image và nền tảng chuỗi cung ứng phần mềm**, người học tìm hiểu cách bảo vệ image, build pipeline và artifact trong suốt vòng đời phát hành. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói, phân phối và chạy container, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Secret có thể xuất hiện ở đâu trong image?

Một image thường gồm nhiều layer. Mỗi lệnh Dockerfile có thể tạo một layer filesystem mới hoặc góp phần tạo metadata của image. Các layer được ghép lại thành filesystem hợp nhất khi container chạy.

Secret có thể xuất hiện ở nhiều vị trí:

- File được đưa vào build context rồi COPY hoặc ADD vào image.
- File tạm được tạo trong lệnh RUN để cài package hoặc truy cập private registry.
- Giá trị truyền qua ARG rồi được dùng trong lệnh build.
- Giá trị được khai báo bằng ENV trong Dockerfile.
- Shell history, log hoặc file debug được tạo trong lúc build.
- File cấu hình, credential helper hoặc token nằm trong thư mục home của user build.
- Artifact trung gian hoặc cache của BuildKit.
- Metadata hoặc lịch sử lệnh build chứa tham số nhạy cảm.
- Image layer của stage trung gian được lưu trong cache hoặc registry.

Ví dụ Dockerfile có rủi ro:

~~~dockerfile
FROM alpine:3.21
COPY .npmrc /root/.npmrc
RUN npm install
RUN rm -f /root/.npmrc
~~~

Lệnh COPY đưa file .npmrc vào một layer. Lệnh RUN sau tạo layer mới đánh dấu file đã bị xóa trong filesystem hợp nhất. Nội dung file vẫn có thể tồn tại trong layer trước. Người có image archive hoặc quyền truy cập registry có thể lấy lại layer cũ và đọc secret.

### 1.1. Vì sao xóa file ở layer sau không xóa dữ liệu layer trước?

Layer là một thay đổi filesystem bất biến. Khi một file bị xóa ở layer sau, image lưu một dấu hiệu xóa (whiteout) để filesystem hợp nhất không hiển thị file đó nữa. Whiteout không sửa lại tar layer cũ và không ghi đè nội dung cũ bằng dữ liệu rỗng.

~~~text
Layer 1: COPY .npmrc /root/.npmrc
          └── file chứa token được lưu trong layer

Layer 2: RUN rm -f /root/.npmrc
          └── ghi nhận thao tác xóa/whiteout

Filesystem hợp nhất khi chạy:
          └── /root/.npmrc không còn xuất hiện

Các layer trong image:
          └── dữ liệu .npmrc ở Layer 1 vẫn có thể được trích xuất
~~~

Do đó, kiểm tra riêng filesystem cuối cùng có thể bỏ sót secret đã bị xóa trong một layer sau. Việc quét cần xét lịch sử layer hoặc image archive, không chỉ nhìn nội dung thư mục cuối.

### 1.2. Multi-stage build có loại bỏ được secret không?

Multi-stage build giúp chỉ sao chép artifact cần thiết từ stage build sang stage runtime. Nếu secret chỉ xuất hiện trong một stage không được đưa vào image cuối, nó có thể không nằm trong các layer của image runtime. Tuy vậy, stage trung gian, cache, build log và artifact builder vẫn có thể giữ dữ liệu.

Multi-stage build không thay thế cách truyền secret an toàn. Dùng BuildKit secret mount để secret chỉ được cung cấp trong thời gian một lệnh RUN cần nó, đồng thời kiểm tra Dockerfile không sao chép secret vào output hoặc ghi nó ra log.

## 2. Dấu hiệu nhận biết secret trong layer

Một số dấu hiệu thường gặp:

- File như .env, .npmrc, .pypirc, settings.xml, credentials.json, id_rsa hoặc *.pem xuất hiện trong image.
- Dockerfile có COPY . hoặc ADD . trong khi build context chứa file bí mật.
- Dockerfile dùng ARG TOKEN, ARG PASSWORD hoặc ENV API_KEY.
- Lệnh RUN có URL chứa user/password, header Authorization hoặc token.
- Build log in toàn bộ biến môi trường hoặc nội dung file cấu hình.
- File bị xóa trong lệnh RUN sau khi đã được COPY vào layer.
- Image history có lệnh chứa tham số xác thực.
- Image được build từ workspace CI có credential helper hoặc thư mục home đã được mount.

Không phải mọi file có tên nhạy cảm đều chứa secret; ngược lại, token có thể nằm trong file tên bình thường hoặc trong metadata. Kết hợp quét theo pattern, entropy, loại file, lịch sử layer và kiểm tra thủ công trong môi trường được bảo vệ.

## 3. Chuẩn bị kiểm tra an toàn

Trước khi quét:

1. Xác định image repository, tag và digest bị nghi ngờ.
2. Ghi nhận thời điểm build, pipeline, commit và builder đã tạo image.
3. Lưu bằng chứng cần thiết trong thư mục giới hạn quyền truy cập.
4. Không đăng kết quả quét có giá trị secret nguyên văn lên ticket, chat hoặc log công khai.
5. Dùng scanner có chế độ redact hoặc chỉ xuất tên file, loại secret và vị trí.
6. Không gửi image chứa credential tới dịch vụ quét bên ngoài nếu chưa được phép.
7. Hạn chế người có quyền đọc image archive, build cache và báo cáo điều tra.

Nếu secret có thể đã được push tới registry hoặc phân phối cho người khác, bắt đầu quy trình thu hồi ngay khi xác định được loại credential. Không trì hoãn thu hồi chỉ để hoàn thành việc trích xuất image.

## 4. Kiểm tra metadata và lịch sử image

### 4.1. Xem lịch sử layer

Lệnh:

~~~bash
docker image history --no-trunc example/orders-api:1.0
~~~

History có thể cho thấy lệnh build đầy đủ, bao gồm các chuỗi đã được thay vào RUN. Nếu Dockerfile dùng ARG để chèn token vào câu lệnh, giá trị có thể xuất hiện trong lịch sử hoặc metadata liên quan. Không phải mọi secret đều hiển thị ở history; đây chỉ là một nguồn kiểm tra.

Không chụp hoặc gửi output nguyên vẹn nếu có khả năng chứa credential. Dùng terminal và artifact điều tra có kiểm soát quyền truy cập; khi báo cáo, chỉ ghi loại secret, đường dẫn, layer và mức độ ảnh hưởng.

### 4.2. Kiểm tra image configuration

Image config có thể chứa các biến ENV, command, entrypoint và lịch sử build:

~~~bash
docker image inspect example/orders-api:1.0
~~~

Đặc biệt chú ý Config.Env, Config.Cmd, Config.Entrypoint và metadata history. Nếu Dockerfile khai báo ENV DATABASE_PASSWORD=..., giá trị có thể được lưu trong cấu hình image và được kế thừa bởi container tạo từ image.

Tránh in toàn bộ config vào log CI. Nếu chỉ cần kiểm tra biến môi trường đã khai báo, dùng một truy vấn có kiểm soát và bảo vệ output:

~~~bash
docker image inspect --format '{{json .Config.Env}}' example/orders-api:1.0
~~~

Lệnh trên có thể in trực tiếp secret nếu image chứa nó. Chỉ chạy trong môi trường điều tra tin cậy, không copy output vào báo cáo công khai.

## 5. Quét image bằng secret scanner

Secret scanner tìm dấu hiệu như token theo pattern đã biết, private key, password hoặc chuỗi có entropy cao. Kết quả có thể có false positive và false negative; cần xác minh loại credential, vị trí và khả năng sử dụng.

### 5.1. Quét image với Trivy

Ví dụ dùng Trivy để chỉ chạy secret scanner:

~~~bash
trivy image --scanners secret example/orders-api:1.0
~~~

Có thể quét cùng các loại phát hiện khác nếu pipeline đã cấu hình:

~~~bash
trivy image --scanners vuln,misconfig,secret example/orders-api:1.0
~~~

Kiểm tra phiên bản Trivy và cấu hình scanner của tổ chức. Cần xác nhận chế độ quét image bao phủ layer và file nào; không suy luận rằng mọi scanner chỉ quét filesystem hợp nhất đều phát hiện được file đã bị xóa ở layer sau.

Nếu scanner hỗ trợ redaction, bật chế độ đó. Nếu không, bảo vệ output như dữ liệu bí mật, không lưu vào artifact chia sẻ rộng và làm sạch bản sao sau khi điều tra theo chính sách lưu trữ.

### 5.2. Quét source và build context

Quét repository trước khi build giúp phát hiện secret chưa được đưa vào image:

~~~bash
gitleaks dir --redact .
~~~

Lệnh mẫu dùng Gitleaks phiên bản có subcommand dir. Có thể dùng công cụ secret scanning khác của tổ chức. Bảo đảm scanner kiểm tra file bị bỏ khỏi Git nhưng vẫn nằm trong build context, vì Docker COPY có thể đưa file untracked vào image.

Quét Git history cũng cần thiết nếu secret từng được commit rồi xóa ở commit sau. Xóa file khỏi working tree hoặc commit mới không xóa dữ liệu trong lịch sử Git, fork, mirror hoặc clone của người khác.

### 5.3. Quét từng layer

Nếu scanner image không chứng minh được đã kiểm tra toàn bộ layer, xuất image archive và kiểm tra từng layer:

~~~bash
docker save -o orders-api-image.tar example/orders-api:1.0
mkdir -p image-archive
tar -xf orders-api-image.tar -C image-archive
find image-archive -name layer.tar -print
~~~

Docker archive thường chứa manifest và các file layer dạng tar. Duyệt từng layer archive riêng, không chỉ giải nén chồng tất cả layer thành một filesystem cuối cùng. Một file secret có thể xuất hiện ở layer cũ rồi bị whiteout ở layer mới.

Ví dụ tạo thư mục tạm cho một layer:

~~~bash
mkdir -p layer-check
tar -xf path/to/layer.tar -C layer-check
gitleaks dir --redact layer-check
~~~

Lặp lại cho từng layer cần kiểm tra. Trong thực tế, nên tự động hóa quy trình bằng scanner có khả năng đọc image layer trực tiếp hoặc script kiểm soát được đầu ra. Không in nội dung file secret; chỉ ghi nhận đường dẫn, layer index, loại phát hiện và fingerprint đã được che.

Image archive có thể chứa toàn bộ nội dung nhạy cảm của image. Lưu nó ở nơi giới hạn quyền truy cập và xóa theo quy trình xử lý bằng chứng sau khi hoàn tất.

### 5.4. Kiểm tra cả layer của build stage và cache

Image cuối không nhất thiết chứa mọi stage đã dùng trong quá trình build. Tuy nhiên, builder cache có thể lưu layer trung gian, snapshot và dữ liệu được tạo trong stage. Nếu secret từng được COPY vào một stage, hãy đánh giá builder cache, cache export, remote cache và artifact CI liên quan.

Không chỉ quét tag production. Xác định image trung gian, image dangling, cache registry, build artifact và bản sao được tạo trong các pipeline liên quan.

## 6. Thực hành xử lý một secret phát hiện trong layer

Giả sử image example/orders-api:1.0 có file /root/.config/registry chứa token registry. Dockerfile đã COPY file vào image rồi xóa nó trong một lệnh RUN sau đó.

Quy trình:

1. Ghi nhận image digest, tag, commit, pipeline và layer chứa file.
2. Xác định token thuộc registry nào, chủ sở hữu nào và quyền của token.
3. Thu hồi token hoặc vô hiệu hóa credential cũ.
4. Tạo credential mới với quyền tối thiểu nếu ứng dụng/build còn cần.
5. Kiểm tra log truy cập registry và các hoạt động bất thường kể từ thời điểm secret có thể bị lộ.
6. Sửa Dockerfile và build pipeline để không đưa secret vào layer.
7. Build image mới từ base image và source đã được kiểm tra.
8. Quét lại image mới, metadata, layer và build artifact.
9. Push image mới, triển khai theo digest đã xác minh.
10. Xử lý tag, manifest, cache và các bản sao image cũ theo chính sách.

### 6.1. Thu hồi trước khi dọn image

Nếu token còn hiệu lực, người có bản image cũ vẫn có thể dùng token. Xóa tag hoặc xóa file trong image mới không vô hiệu hóa credential đã lộ.

Thu hồi có thể gồm:

- Disable hoặc revoke token cũ tại hệ thống phát hành token.
- Thu hồi API key hoặc access key ở cloud provider.
- Đổi password tài khoản hoặc service account.
- Thu hồi certificate và private key theo quy trình PKI.
- Xóa hoặc vô hiệu hóa deploy key, SSH key hay signing key bị lộ.
- Thu hồi refresh token và session nếu credential có thể tạo session kéo dài.

Nếu token có quyền truy cập nhiều repository hoặc môi trường, đánh giá toàn bộ phạm vi quyền. Không chỉ thay một biến trong pipeline trong khi token cũ vẫn còn hiệu lực.

### 6.2. Thay khóa và cập nhật consumer

Sau khi thu hồi credential cũ, phát hành credential mới với quyền tối thiểu và phạm vi thời gian phù hợp. Cập nhật secret store, CI variable, runtime secret, deployment và những consumer hợp lệ.

Với private key hoặc certificate:

- Tạo cặp khóa mới ở nơi tin cậy.
- Cập nhật certificate chain hoặc public key tương ứng.
- Triển khai key mới tới consumer cần dùng.
- Thu hồi certificate cũ hoặc loại bỏ trust liên quan theo quy trình PKI.
- Kiểm tra các bản sao private key trong backup, artifact và workspace.

Không tái sử dụng chính secret đã lộ bằng cách đổi tên file hoặc chuyển sang một layer khác.

## 7. Sửa Dockerfile để secret không lọt vào layer

### 7.1. Tránh ARG và ENV cho secret

Không truyền secret bằng ARG hoặc ENV:

~~~dockerfile
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm install
~~~

ARG và ENV không phải cơ chế secret. Giá trị có thể bị lưu trong image metadata, history, build output hoặc được kế thừa vào container. Không dùng chúng cho password, token hay private key.

### 7.2. Dùng BuildKit secret mount

BuildKit cho phép mount secret tạm thời vào một lệnh RUN:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required \
    npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/dist ./dist
CMD ["node", "dist/server.js"]
~~~

Build:

~~~bash
docker buildx build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t example/orders-api:1.1 \
  .
~~~

Secret được mount trong thời gian RUN và không được thêm vào layer như một file thông thường. Tuy nhiên, lệnh build vẫn có thể chủ động copy secret sang một vị trí khác, in nó ra log hoặc ghi vào artifact. Dockerfile và script cài đặt phải được review; secret mount không thể ngăn một lệnh độc hại sử dụng secret.

### 7.3. Dùng SSH mount khi cần truy cập repository riêng

BuildKit hỗ trợ SSH mount để lệnh build dùng SSH agent hoặc key được cung cấp mà không COPY private key vào image:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh \
    git clone git@example.com:team/private-dependency.git /src
~~~

Build:

~~~bash
docker buildx build --ssh default -t example/private-build:1.0 .
~~~

Giới hạn SSH agent/key ở đúng build job và repository cần thiết. Kiểm tra script không xuất key hoặc ghi dữ liệu nhạy cảm vào layer.

### 7.4. Giới hạn build context bằng .dockerignore

Không đưa file env, credential và thư mục quản trị vào build context nếu Dockerfile không cần:

~~~text
.git
.env
.env.*
*.pem
*.key
.npmrc
.pypirc
settings.xml
credentials.json
secrets/
id_rsa
id_ed25519
~~~

Các pattern cần phù hợp cấu trúc dự án. Nếu build cần một file cấu hình mẫu không chứa secret, tạo file mẫu riêng và đưa vào context một cách có chủ đích. .dockerignore ngăn file được gửi vào build context; nó không xóa file đã nằm trong image cũ hoặc builder cache.

### 7.5. Dùng multi-stage và chỉ copy artifact cần thiết

Multi-stage giúp tách môi trường build khỏi runtime:

~~~dockerfile
FROM golang:1.24 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/orders ./cmd/orders

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/orders /orders
USER 65532:65532
ENTRYPOINT ["/orders"]
~~~

Chỉ artifact cần thiết được copy sang stage cuối. Điều này giảm toolchain và file build không cần thiết trong runtime image. Nếu stage build sử dụng secret, vẫn phải dùng secret mount và đánh giá cache; multi-stage không tự bảo vệ secret được ghi vào layer hoặc log của builder.

## 8. Rebuild image sạch

Sau khi sửa nguồn:

1. Xóa tham chiếu secret khỏi Dockerfile, script và build context.
2. Kiểm tra .dockerignore và pipeline để bảo đảm secret không được gửi vào builder.
3. Dùng BuildKit secret hoặc SSH mount nếu build cần xác thực.
4. Build lại từ base image tin cậy và source commit đã xác định.
5. Dùng tag mới, duy nhất cho bản build đã sửa.
6. Quét secret trên toàn bộ layer và metadata.
7. Ghi nhận digest mới và provenance của build.
8. Chỉ triển khai digest đã vượt qua kiểm tra.

Ví dụ:

~~~bash
docker buildx build \
  --no-cache \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t registry.example.com/team/orders-api:1.1.1 \
  --push \
  .
~~~

--no-cache buộc build không tái sử dụng cache cho các bước build thông thường, nhưng không phải lệnh xóa toàn bộ builder cache hoặc remote cache cũ. Secret mount vẫn là cách truyền credential phù hợp. Không dùng --no-cache như biện pháp thu hồi secret.

### 8.1. Xác minh image mới

Kiểm tra:

~~~bash
docker image history --no-trunc registry.example.com/team/orders-api:1.1.1
docker image inspect registry.example.com/team/orders-api:1.1.1
trivy image --scanners secret registry.example.com/team/orders-api:1.1.1
~~~

Quét layer-aware nếu scanner hỗ trợ; nếu không, trích xuất và quét từng layer theo quy trình điều tra. Xác nhận không còn file, biến môi trường, lệnh build hoặc metadata chứa secret cũ.

Ghi lại digest image mới:

~~~bash
docker image inspect --format '{{index .RepoDigests 0}}' registry.example.com/team/orders-api:1.1.1
~~~

Nếu image được push qua registry, kiểm tra digest trên registry và triển khai bằng digest để tránh tag bị thay đổi ngoài dự kiến.

## 9. Xử lý image cũ và bản sao đã phân phối

Khi image cũ đã chứa secret, cần xác định mọi nơi có thể giữ bản sao:

- Registry chính và các registry mirror.
- Cache của builder hoặc remote build cache.
- Node/container host đã pull image.
- CI artifact, log và workspace.
- Developer workstation, máy test và môi trường staging.
- Backup registry hoặc snapshot storage.
- Hệ thống proxy/cache ở giữa.
- Image archive được lưu trong ticket hoặc kho artifact.

### 9.1. Tag, manifest và blob là các đối tượng khác nhau

Xóa tag thường chỉ bỏ một tham chiếu tới manifest. Manifest có thể vẫn tồn tại nếu tag khác còn tham chiếu. Blob layer chỉ có thể được thu gom khi không còn manifest nào tham chiếu và registry thực hiện garbage collection theo chính sách.

Ngay cả khi registry đã xóa manifest và blob, bản sao đã pull về node, cache, backup hoặc máy developer vẫn có thể còn. Xóa image khỏi registry không phải cách thu hồi secret.

### 9.2. Thay tag không đảm bảo mọi consumer dùng image mới

Nếu triển khai theo tag mutable như latest hoặc 1.0, một số node có thể vẫn giữ image cũ trong cache. Cần cập nhật deployment theo digest mới, rollout container và xác minh từng workload đang chạy image digest đã phê duyệt.

Không chỉ push tag mới rồi giả định các container đang chạy tự thay image. Container hiện tại không tự cập nhật layer khi tag registry thay đổi.

### 9.3. Dọn cache và artifact

Sau khi rebuild và rollout:

- Dọn builder cache cũ theo chính sách và xác định phạm vi ảnh hưởng.
- Xóa remote cache có thể chứa layer trung gian nhạy cảm.
- Xử lý CI artifacts, logs và workspace theo retention.
- Xóa hoặc hạn chế image cũ trên registry theo quy trình quản trị.
- Thực hiện garbage collection theo hướng dẫn của registry sau khi manifest không còn tham chiếu.
- Lập kế hoạch cho mirror, backup và node offline.

Không chạy lệnh prune diện rộng trên host production chỉ để xử lý một image nếu chưa đánh giá tác động tới workload khác. Ưu tiên công cụ quản trị registry và builder với phạm vi chọn lọc, có kiểm tra trước/sau.

## 10. Điều tra mức độ lộ secret

Sau khi thu hồi hoặc thay credential, đánh giá việc sử dụng bất thường trong khoảng thời gian secret có thể đã bị lộ:

- Xác định thời điểm secret lần đầu xuất hiện trong layer hoặc log.
- Xác định lần push đầu tiên và các lần tag/pull tiếp theo nếu registry có audit.
- Kiểm tra danh tính, IP, thời gian và repository truy cập.
- Xem credential có quyền đọc hay ghi, quyền quản trị hoặc quyền truy cập nhiều dự án không.
- Kiểm tra hoạt động API, tạo token mới, thay đổi cấu hình hoặc truy cập dữ liệu.
- Đánh giá image đã được chia sẻ cho đối tác, runner hoặc môi trường ngoài tổ chức chưa.
- Kiểm tra Git history, cache, backup và artifact CI.

Không kết luận rằng secret chưa bị sử dụng chỉ vì không thấy log. Hệ thống có thể không lưu đủ audit hoặc log đã hết retention. Ghi rõ khoảng trống quan sát trong báo cáo sự cố.

### 10.1. Phân loại theo loại secret

| Loại secret | Hành động thu hồi/thay thế |
|---|---|
| Password người dùng/service | Đổi password, vô hiệu session và kiểm tra đăng nhập |
| API token | Revoke token cũ, tạo token mới với scope tối thiểu |
| Cloud access key | Disable/delete key, phát hành credential mới qua IAM |
| Registry token | Revoke token, thay credential CI và kiểm tra pull/push audit |
| SSH private key | Loại public key tương ứng khỏi authorized keys hoặc hệ thống tin cậy; tạo cặp mới |
| TLS private key/certificate | Thay key/certificate, revoke certificate cũ nếu phù hợp |
| Signing key | Thu hồi key theo quy trình tin cậy, đánh giá chữ ký và phát hành trust metadata mới |
| Database credential | Rotate password/user secret, kiểm tra connection và quyền của account |

Với signing key hoặc CA private key, ảnh hưởng có thể lan tới tính xác thực của nhiều artifact hoặc certificate. Cần kích hoạt quy trình incident response và PKI/key management chuyên trách, xác định artifact đã ký trong khoảng thời gian rủi ro và xử lý trust theo chính sách.

## 11. Ví dụ quy trình ứng phó sự cố

Giả sử scanner phát hiện token của private package registry trong layer 4 của image orders-api:1.0. File .npmrc đã bị xóa trong layer 6 nhưng vẫn tồn tại trong layer 4.

~~~text
Phát hiện
  |
  v
Ghi nhận image digest, layer, build commit và pipeline
  |
  v
Revoke token cũ tại package registry
  |
  v
Kiểm tra audit log và phạm vi repository/token
  |
  v
Tạo token mới, scope chỉ đọc package cần thiết
  |
  v
Sửa Dockerfile dùng BuildKit secret mount
  |
  v
Build image mới, quét mọi layer và metadata
  |
  v
Push digest mới và rollout workload
  |
  v
Xác minh runtime dùng digest mới
  |
  v
Xử lý tag, manifest, cache, artifact và bản sao cũ
  |
  v
Ghi nhận bằng chứng, nguyên nhân và biện pháp phòng ngừa
~~~

Thứ tự ưu tiên là vô hiệu hóa credential có thể bị lộ, sau đó thay đổi cách build và triển khai image sạch. Dọn image cũ là bước xử lý dữ liệu tồn lưu, không phải biện pháp thay thế thu hồi token.

## 12. Ngăn secret xuất hiện trong build pipeline

Một pipeline an toàn cần kiểm soát cả source, context, builder, log, cache và registry:

- Quét secret trước khi build và chặn commit chứa credential.
- Review Dockerfile để phát hiện ARG/ENV hoặc lệnh RUN có secret.
- Dùng BuildKit secret/SSH mount thay cho COPY credential.
- Dùng .dockerignore loại file bí mật khỏi build context.
- Không chạy build với home directory hoặc workspace chứa credential ngoài nhu cầu.
- Giới hạn quyền của token build và thời hạn sống.
- Tách credential đọc dependency khỏi credential push image.
- Không in biến môi trường, file cấu hình hoặc command line nhạy cảm ra log.
- Bảo vệ remote cache và artifact giống như registry.
- Quét image theo digest trước khi phát hành.
- Lưu SBOM, provenance và kết quả scan gắn với digest cụ thể.
- Không cho phép tag mutable vượt qua chính sách phát hành mà không có xác minh.

### 12.1. Secret theo từng bước build

Một bước build chỉ nên nhận đúng secret cần cho công việc đó. Ví dụ bước tải private dependency cần token read-only cho một registry, không cần cloud administrator key hoặc credential production database.

Nếu build gồm nhiều stage, chỉ mount secret vào lệnh thực sự cần. Không đặt secret ở ENV toàn stage hoặc truyền nó qua build arg rồi để các lệnh khác kế thừa.

### 12.2. Bảo vệ log và provenance

Build log có thể ghi lại lệnh đã mở rộng biến hoặc output của package manager. Bật masking trong CI nhưng không coi masking là bảo vệ tuyệt đối; chuỗi được encode, chia nhỏ hoặc in theo định dạng khác có thể vượt bộ lọc.

Provenance và metadata build giúp truy vết source, builder và tham số. Không đưa giá trị secret vào build argument hoặc metadata. Kiểm tra artifact provenance để bảo đảm nó không chứa dữ liệu nhạy cảm.

## 13. Các hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| Xóa secret ở layer cuối là đủ | Layer trước vẫn có thể chứa dữ liệu gốc |
| Secret không thấy trong container đang chạy nghĩa là an toàn | Image archive vẫn có thể chứa layer cũ |
| Đổi tag là đã xóa image cũ | Tag chỉ là tham chiếu; manifest/blob và bản sao khác có thể còn |
| Xóa image trên registry là thu hồi token | Credential vẫn hiệu lực cho tới khi được revoke/rotate |
| Dùng ARG an toàn hơn ENV | ARG cũng có thể lộ qua history, lệnh build, metadata hoặc cache |
| Multi-stage tự động xóa mọi dấu vết | Stage trung gian, cache và log có thể giữ dữ liệu |
| .dockerignore sửa được image đã build | Nó chỉ tác động build context của lần build mới |
| Image scanner nào cũng quét layer đã bị xóa | Phải xác minh scanner có kiểm tra toàn bộ layer hay chỉ filesystem hợp nhất |
| Secret trong private registry không cần xử lý | Người có quyền registry, mirror, cache hoặc artifact vẫn có thể lấy được |

## 14. Checklist khi phát hiện secret trong image

- Đã xác định repository, tag, digest, layer index và đường dẫn file/metadata.
- Đã xác định loại credential, chủ sở hữu, scope và thời điểm có thể bị lộ.
- Đã revoke hoặc disable credential cũ.
- Đã phát hành credential mới với quyền tối thiểu nếu còn nhu cầu.
- Đã kiểm tra audit log và hoạt động bất thường trong phạm vi quan sát.
- Đã xác định registry, mirror, node, cache, backup và artifact có bản sao.
- Đã sửa Dockerfile, build script và build context.
- Đã dùng secret mount hoặc SSH mount khi build cần xác thực.
- Đã loại file bí mật khỏi context bằng .dockerignore.
- Đã build image mới từ source/base image tin cậy.
- Đã quét image mới trên toàn bộ layer và metadata.
- Đã triển khai theo digest mới và xác minh workload thực tế.
- Đã xử lý tag, manifest, blob, remote cache và artifact cũ theo chính sách.
- Đã ghi nhận bằng chứng, nguyên nhân gốc và hành động phòng ngừa.

## 15. Checklist phòng ngừa trong CI/CD

- Secret scanner chạy trước khi build và có chính sách chặn phát hành.
- Dockerfile không dùng ARG/ENV để lưu credential.
- BuildKit secret/SSH mount được dùng cho dependency riêng tư.
- Build context được giới hạn và .dockerignore có kiểm tra.
- Token build có scope tối thiểu, thời hạn ngắn và có thể revoke.
- Build log không chứa secret hoặc output nhạy cảm.
- Builder cache và remote cache có quyền truy cập/retention phù hợp.
- Image được quét theo digest trước khi push hoặc promote.
- Kết quả scan và provenance gắn với đúng digest.
- Registry audit và quy trình thu hồi credential đã được kiểm tra.
- Quy trình xử lý tag/manifest/blob và cache có người chịu trách nhiệm.

## 16. Nguyên tắc kết luận

Secret từng được ghi vào image layer phải được xem là đã lộ, kể cả khi file bị xóa ở layer sau và không xuất hiện trong filesystem cuối. Kiểm tra Docker history, image config, scanner layer-aware và archive của từng layer; bảo vệ kết quả quét vì chính nó có thể chứa dữ liệu nhạy cảm.

Khi phát hiện, thu hồi hoặc vô hiệu hóa credential trước, kiểm tra dấu hiệu sử dụng trái phép, rồi phát hành khóa/token mới với quyền tối thiểu. Sửa build pipeline bằng BuildKit secret hoặc SSH mount, giới hạn build context, build lại image sạch và triển khai theo digest đã xác minh. Cuối cùng xử lý bản sao cũ trong registry, cache, artifact, node và backup theo chính sách. Rebuild và xóa image giúp loại bỏ dữ liệu tồn lưu; chỉ thu hồi hoặc thay khóa mới làm secret cũ mất hiệu lực.
