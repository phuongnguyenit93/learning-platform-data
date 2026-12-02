# Xóa tệp ở layer sau không làm biến mất dữ liệu ở layer trước

Một Dockerfile có thể tạo một tệp trong lệnh `RUN`, rồi xóa nó bằng `RUN rm` ở lệnh tiếp theo. Khi khởi động container, tệp dường như đã biến mất. Tuy nhiên **dữ liệu của tệp vẫn có thể nằm trong layer được tạo trước đó** và vẫn là một phần của image được lưu, chuyển lên registry và tải về. Đây là đặc điểm nền tảng của mô hình **image nhiều layer, chỉ đọc** của Docker.

Hiểu cơ chế này giúp bạn giải thích vì sao image vẫn lớn sau khi xóa dữ liệu, vì sao một secret đã được copy vào image có thể vẫn bị trích xuất dù đã `rm`, và cách thiết kế Dockerfile, BuildKit, multi-stage build an toàn hơn. Chủ đề thuộc phần **Image và layer** trong hành trình học Docker Engine, container, network, volume, Dockerfile, BuildKit, Compose và vận hành ứng dụng có kiểm soát.

Sau bài này, bạn có thể:

- Phân biệt image layer, container writable layer và filesystem hợp nhất mà tiến trình nhìn thấy.
- Giải thích vì sao xóa file ở layer mới chỉ **ẩn** nội dung ở layer cũ bằng whiteout.
- So sánh hai Dockerfile có cùng filesystem cuối nhưng khác kích thước image.
- Dùng `docker history`, `docker image inspect` và `docker image save` để quan sát ảnh hưởng của layer.
- Đặt việc tạo và xóa tệp tạm trong cùng một bước khi phù hợp, đồng thời sử dụng multi-stage build và BuildKit cache/secret mount đúng mục đích.
- Nhận biết rủi ro đưa credential, khóa riêng, token hoặc dữ liệu nhạy cảm vào layer; chọn quy trình khắc phục khi đã lỡ phát hành.

## 1. Layer của Docker image là gì?

Image là một tập hợp có cấu trúc gồm **metadata** và các **lớp thay đổi filesystem** (filesystem diffs). Khi build, các bước như `RUN`, `COPY` hoặc `ADD` có thể tạo layer chứa file mới, file được sửa và chỉ dấu xóa file. Những layer này được lưu và tái sử dụng theo cơ chế quản lý nội dung của Engine/registry.

Ở mức khái niệm, image có thể được hình dung như sau:

~~~mermaid
flowchart BT
    A["Base layer: filesystem tối thiểu"] --> B["Layer: cài thư viện"]
    B --> C["Layer: COPY ứng dụng"]
    C --> D["Layer: sửa hoặc xóa file"]
    D --> E["Merged filesystem mà container nhìn thấy"]
~~~

Sơ đồ minh họa **thứ tự áp dụng thay đổi**, không có nghĩa Docker ghi đè trực tiếp nội dung vào layer cũ. Mỗi layer đã tạo về cơ bản là **bất biến**. Lớp phía trên có thể che, bổ sung hoặc thay nội dung trong giao diện filesystem cuối cùng; bản thân nội dung đã được lưu ở lớp bên dưới không bị sửa ngược.

| Thuật ngữ | Đặc điểm | Ví dụ |
| --- | --- | --- |
| Base image | Điểm khởi đầu chứa filesystem và metadata nền | `alpine:3.21` |
| Image layer | Phần thay đổi filesystem được lưu, thường chỉ đọc khi sử dụng image | Một lệnh `RUN` tạo tệp `/tmp/data.bin` |
| Image config | Metadata như môi trường, user, command, entrypoint | `ENV`, `CMD`, `USER` |
| Manifest/digest | Thông tin tham chiếu các thành phần image theo nội dung | `registry.example/app@sha256:...` |
| Container writable layer | Lớp ghi riêng được tạo khi chạy container | Một file mới sinh ra ở runtime |
| Merged filesystem | Góc nhìn filesystem sau khi hợp nhất các layer và lớp ghi | Tiến trình chạy lệnh `ls` thấy gì |

Không phải **mọi dòng Dockerfile đều tạo một filesystem layer có dữ liệu**. Các chỉ thị như `CMD`, `ENV` hoặc `WORKDIR` có thể chỉ thay metadata/cấu hình; lịch sử build có thể hiển thị mục `0B`. Ngược lại, một bước `RUN` có thể làm thay đổi filesystem và tạo diff, tùy nội dung và cơ chế build. Trong bài này, tập trung vào các bước tạo, sửa và xóa file giữa những layer đã được lưu.

## 2. Vì sao xóa file ở layer sau không xóa được file gốc?

Giả sử layer A thêm tệp `/opt/data/large.bin`. Một bước sau tạo layer B với yêu cầu xóa tệp đó. Khi dựng filesystem cuối, layer B đánh dấu rằng đường dẫn này không còn xuất hiện. Nhưng **payload của large.bin trong layer A vẫn tồn tại**, vì layer A là một thành phần riêng của image.

~~~mermaid
flowchart TD
    A["Layer A: ADD /opt/data/large.bin (8 MiB)"] --> B["Layer B: RUN rm /opt/data/large.bin"]
    B --> C["Merged view: không thấy large.bin"]
    A --> D["Layer A vẫn chứa bytes của large.bin"]
    B --> E["Layer B chứa chỉ dấu xóa / whiteout"]
    D --> F["Image vẫn tham chiếu layer A"]
    E --> F
~~~

Trong định dạng image OCI/Docker dùng các layer diff dạng tar, việc xóa thường được biểu diễn bằng **whiteout**. Khi giải nén layer để áp dụng thay đổi, trình quản lý layer hiểu tên đặc biệt dạng `.wh.<tên-tệp>` là yêu cầu ẩn/xóa một entry từ layer bên dưới trong filesystem hợp nhất. Với cả thư mục, có cơ chế đánh dấu opaque (ví dụ `.wh..wh..opq`) để che các entry tương ứng ở lớp trước.

Ví dụ minh họa một thư mục:

~~~text
Layer A (lưu sẵn):
  /opt/data/large.bin           8 MiB
  /opt/data/config.txt          vài byte

Layer B (thay đổi):
  /opt/data/.wh.large.bin       dấu hiệu ẩn file ở dưới

Góc nhìn cuối cùng của container:
  /opt/data/config.txt          có thể đọc được
  /opt/data/large.bin           không tồn tại
~~~

Whiteout là **cách biểu diễn thay đổi trong layer**, không phải lúc nào cũng là một tệp bình thường mà bạn nhìn thấy khi chạy `ls` trong container. Cách lưu trữ thực tế trên host phụ thuộc snapshotter/storage driver, ví dụ OverlayFS. Điều quan trọng là nội dung trước đó vẫn thuộc layer A.

### 2.1. Từ image layer đến writable layer của container

Khi chạy `docker run IMAGE`, Docker tạo filesystem cho container dựa trên các layer image chỉ đọc và thêm **writable layer** ở trên. Trong nhiều môi trường Linux, OverlayFS hỗ trợ biểu diễn lower layers (chỉ đọc), upper layer (ghi) và merged view.

- Container tạo file mới: file thuộc writable layer của chính container.
- Container sửa một file có sẵn từ image: hệ thống có thể thực hiện **copy-up** trước khi ghi phiên bản mới vào writable layer.
- Container xóa một file từ image: filesystem hợp nhất không còn hiển thị file, nhưng layer gốc trong image vẫn còn và không bị thay đổi.
- Xóa container: writable layer riêng thường bị xóa; image layer có thể tiếp tục được dùng bởi container khác.

Named volume và bind mount hoạt động theo cơ chế mount riêng và có thể che đường dẫn của image. Chúng **không phải** một image layer. Khi một tệp được ghi lên volume, cách lưu và vòng đời dữ liệu khác với tệp được ghi vào writable layer của container.

## 3. Ví dụ Dockerfile: xóa tệp ở lệnh RUN sau

Hãy tạo một thư mục thực hành riêng với hai Dockerfile. Ví dụ sử dụng image `alpine:3.21`, `dd` và dữ liệu ngẫu nhiên để dễ thấy chênh lệch kích thước. Tệp thử nghiệm không có dữ liệu thật hoặc secret.

Cấu trúc:

~~~text
layer-lab/
├── Dockerfile.bad
└── Dockerfile.good
~~~

### 3.1. Dockerfile.bad: tạo rồi xóa ở hai bước khác nhau

~~~dockerfile
FROM alpine:3.21

# Layer mới chứa khoảng 8 MiB dữ liệu ngẫu nhiên.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8

# Layer kế tiếp xóa đường dẫn trong góc nhìn cuối.
RUN rm /tmp/payload.bin

CMD ["sh"]
~~~

Hai dòng `RUN` là điểm cần chú ý. Sau bước đầu, builder có một snapshot chứa `/tmp/payload.bin`. Bước `RUN rm` tiếp theo chỉ ghi thay đổi xóa vào snapshot/layer sau. Image cuối vẫn cần layer trước đó để tái dựng trạng thái filesystem.

Build:

~~~bash
docker build -f Dockerfile.bad -t layer-demo:bad .
~~~

Kiểm tra tệp bên trong container:

~~~bash
docker run --rm layer-demo:bad sh -c 'if [ -e /tmp/payload.bin ]; then echo visible; else echo absent; fi'
~~~

Kết quả dự kiến:

~~~text
absent
~~~

Kết quả này chỉ nói **tệp đã bị ẩn khỏi filesystem hợp nhất**. Nó không chứng minh bytes của tệp không có trong image.

### 3.2. Dockerfile.good: tạo và xóa trong cùng một bước

~~~dockerfile
FROM alpine:3.21

# Tệp chỉ tồn tại trong lúc thực thi bước RUN này.
RUN dd if=/dev/urandom of=/tmp/payload.bin bs=1M count=8 \
    && rm /tmp/payload.bin

CMD ["sh"]
~~~

Build và chạy:

~~~bash
docker build -f Dockerfile.good -t layer-demo:good .
docker run --rm layer-demo:good sh -c 'if [ -e /tmp/payload.bin ]; then echo visible; else echo absent; fi'
~~~

Kết quả nhìn từ container cũng là `absent`. Tuy nhiên vì tệp được tạo **và xóa trong cùng một bước RUN**, diff được lưu cho bước đó không cần chứa dữ liệu của tệp tạm này. Kích thước image cuối nhờ đó thường gần với image Alpine nền hơn.

> **Giới hạn bảo mật:** gộp thao tác tạo/xóa vào một `RUN` là cách tốt để giảm dữ liệu tạm không cần thiết trong layer đã commit; **không phải** cách được khuyến nghị để sử dụng secret. Dữ liệu nhạy cảm vẫn có thể đi qua build context, log, metadata, môi trường thực thi hoặc cache khác. Với secret, dùng BuildKit secret mount và cơ chế cấp quyền phù hợp.

### 3.3. Kiểm tra image size và lịch sử layer

Chạy trong terminal host:

~~~bash
docker image inspect --format '{{.Size}}' layer-demo:bad
docker image inspect --format '{{.Size}}' layer-demo:good
docker history layer-demo:bad
docker history layer-demo:good
~~~

`docker image inspect --format '{{.Size}}'` trả về kích thước image theo đơn vị byte trong metadata. Với thí nghiệm này, image `bad` thường lớn hơn image `good` khoảng dung lượng của tệp ngẫu nhiên (ngoài overhead). `docker history` cho thấy những bước image được xây dựng từ đó và kích thước ước tính của từng thay đổi.

| Điều quan sát | `layer-demo:bad` | `layer-demo:good` |
| --- | --- | --- |
| `ls` bên trong container | Không thấy `payload.bin` | Không thấy `payload.bin` |
| Bước lưu 8 MiB dữ liệu | Có layer chứa tệp ngẫu nhiên | Tệp bị xóa trước khi snapshot được commit |
| Layer xóa tiếp theo | Có thao tác xóa/whiteout | Không cần layer riêng chỉ để xóa tệp |
| Tổng kích thước image | Có thể vẫn chứa khoảng 8 MiB | Thường gần base image hơn |
| Dữ liệu thử nghiệm trong image đã build | Có thể trích xuất từ layer trước | Không nằm trong diff cuối của bước RUN |

Lưu ý: số byte chính xác thay đổi theo phiên bản Docker, builder, image nền, mức nén và metadata. Dữ liệu ngẫu nhiên ít nén hơn dữ liệu toàn byte 0, nên thích hợp hơn để quan sát cả ảnh hưởng khi đóng gói. Không nên kết luận về dung lượng registry chỉ từ con số `Size` vì Docker có thể dùng layer nén và chia sẻ layer trùng.

Kiểm tra dung lượng dùng chung/riêng ở máy:

~~~bash
docker image ls
docker system df
docker system df -v
~~~

Các layer của nhiều image có thể được **chia sẻ**. Vì vậy cộng trực tiếp cột size của mọi image chưa chắc bằng tổng dung lượng đĩa thật đang dùng. `docker system df -v` hỗ trợ phân biệt dữ liệu dùng chung, phần riêng và build cache trong môi trường hỗ trợ.

## 4. Phân biệt docker history, image inspect và image save

Các lệnh quan sát trả lời câu hỏi khác nhau:

| Lệnh | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| `docker history IMAGE` | Image được tạo qua những bước nào, mỗi bước có kích thước khoảng bao nhiêu? | Lịch sử không tự hiển thị toàn bộ nội dung file của layer |
| `docker image inspect IMAGE` | Image ID, tag, digest, config, size và metadata của image là gì? | Không phải công cụ liệt kê mọi file hoặc trích xuất secret |
| `docker image save --output FILE IMAGE` | Lưu các thành phần image/layer thành archive có thể chuyển sang môi trường khác | Archive có thể chứa nội dung từ layer cũ dù file đã bị xóa ở layer mới |
| `docker export CONTAINER` | Xuất filesystem hợp nhất của một container, không giữ đầy đủ lịch sử image layer | Không tương đương `docker save`; volume không được xuất theo cách kỳ vọng |

Với hai image mẫu an toàn ở trên, có thể quan sát dung lượng các archive:

~~~bash
docker image save --output bad-image.tar layer-demo:bad
docker image save --output good-image.tar layer-demo:good
~~~

Trên Linux/macOS, dùng `ls -lh bad-image.tar good-image.tar`; trên PowerShell, dùng `Get-Item bad-image.tar, good-image.tar | Select-Object Name, Length`. Vì `docker image save` lưu image cùng các thành phần layer, archive `bad` thường lớn hơn đáng kể. Đây là phép kiểm chứng độc lập với việc chạy `ls` bên trong container.

**Không đăng tải archive của image thực tế chứa secret để minh họa.** Phép thử ở đây chỉ tạo dữ liệu ngẫu nhiên, được thiết kế an toàn để người học quan sát cơ chế. Khi làm việc với image thật, chỉ người được cấp quyền mới được truy cập và kiểm tra layer.

### 4.1. Vì sao docker export lại khác?

Nếu tạo container từ image `bad` rồi xuất filesystem hợp nhất, `payload.bin` không xuất hiện vì lớp xóa đã che đường dẫn:

~~~bash
docker create --name layer-export-demo layer-demo:bad
docker export --output merged-filesystem.tar layer-export-demo
docker rm layer-export-demo
~~~

`docker export` lấy góc nhìn filesystem cuối cùng của container (không kèm đầy đủ cấu trúc lịch sử image). Trong khi đó, `docker save` đóng gói image để có thể `docker load` và sử dụng lại các layer. Vì thế **không dùng kết quả `docker export` để khẳng định file nhạy cảm không còn trong image gốc**.

Với container có volume, export không thay thế backup volume. Trong quy trình vận hành, cần quản lý volume, image và writable layer như những loại dữ liệu khác nhau.

## 5. Cập nhật file ở layer sau cũng có thể làm image phình to

Vấn đề không chỉ xảy ra khi `rm`. Nếu layer A chứa một tệp 20 MiB, rồi layer B **thay hoàn toàn nội dung** của tệp bằng một phiên bản khác 20 MiB, filesystem hợp nhất chỉ hiển thị phiên bản mới, nhưng image vẫn có thể giữ cả hai bản trong các layer khác nhau.

Ví dụ mô tả:

~~~dockerfile
FROM alpine:3.21
COPY large-config-v1.bin /opt/app/config.bin
COPY large-config-v2.bin /opt/app/config.bin
~~~

Đây là ví dụ về cơ chế, không phải bộ file cần tạo trong bài thực hành. Với các chỉ thị `COPY` riêng biệt có thay đổi nội dung thực tế, builder có thể lưu bản từ bước trước và bản từ bước sau. Ngoài tăng kích thước, cách xây dựng như vậy còn có thể giữ lại nội dung cũ mà người viết tưởng đã bị thay thế.

Do đó nên:

- Đưa đúng artifact cuối cùng vào image, tránh copy toàn bộ thư mục build rồi dọn dẹp ở layer sau.
- Hạn chế cập nhật đi cập nhật lại các file lớn qua nhiều bước tạo layer.
- Dùng `.dockerignore` để chặn file không phục vụ runtime khỏi build context.
- Với dữ liệu thay đổi khi ứng dụng chạy, cân nhắc dùng volume hoặc hệ thống lưu trữ ngoài image.

**Image** phù hợp cho ứng dụng và dependency bất biến; **volume** phù hợp cho dữ liệu cần tồn tại qua lần thay container. Nếu sử dụng image như một chỗ chứa dữ liệu nghiệp vụ thường xuyên cập nhật, chi phí build/push/pull sẽ tăng và quá trình rollback có thể gặp rủi ro dữ liệu.

## 6. Bài học về cache: vì sao sắp xếp Dockerfile quan trọng?

BuildKit có thể tận dụng cache từ các bước build trước đó. Việc giữ dependency ở những layer ổn định giúp giảm thời gian build, nhưng vẫn cần đảm bảo không đưa file thừa vào image cuối.

Ví dụ một ứng dụng Node.js:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev

COPY src/ ./src/
USER node
CMD ["node", "src/server.js"]
~~~

Ở đây, `COPY package.json package-lock.json` được đặt trước `COPY src/` nhằm giúp thay đổi mã nguồn thông thường không làm mất cache của bước cài dependency, nếu manifest và các input khác không đổi. `--mount=type=cache` của BuildKit cấp cache npm cho bước chạy nhưng **không copy toàn bộ cache npm đó vào layer image cuối**; phần dependency cài vào `node_modules` vẫn nằm trong image nếu ứng dụng cần.

Không nên viết:

~~~dockerfile
# Ví dụ không tối ưu:
FROM node:24-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN rm -rf /root/.npm
~~~

Nếu bước `npm ci` đã tạo cache trong layer trước, `RUN rm -rf /root/.npm` ở layer sau chỉ che nội dung cache, không loại bỏ bytes đó khỏi image. Một số cache còn có thể được ghi vào đường dẫn khác; phải kiểm tra theo package manager sử dụng.

Các nội dung được cache bởi BuildKit và các layer thực tế của image có **vòng đời khác nhau**. Cache builder có thể chiếm dung lượng trên máy build nhưng không nhất thiết trở thành layer của image được push; đồng thời metadata hoặc intermediate build vẫn có thể nhạy cảm. `docker builder prune` ảnh hưởng build cache cục bộ và có thể làm chậm các build tiếp theo; không dùng như phương án “làm sạch secret” thay cho việc khắc phục từ nguồn.

## 7. Tác động bảo mật: xóa secret sau COPY là quá muộn

Đây là hệ quả nghiêm trọng nhất của bài học. Giả sử Dockerfile có hai bước:

~~~dockerfile
# MẪU KHÔNG AN TOÀN — CHỈ MINH HỌA, KHÔNG THỰC HÀNH VỚI SECRET THẬT
FROM alpine:3.21
COPY .env /app/.env
RUN rm /app/.env
~~~

Người kiểm tra có thể chạy container và thấy `.env` không còn. Nhưng file đã được lưu vào một layer từ bước `COPY` trước đó. Nếu image bị push lên registry hoặc chuyển cho bên thứ ba, nội dung bí mật trong layer cũ **có nguy cơ bị trích xuất**.

Tương tự, các mẫu sau cũng nguy hiểm:

- `COPY id_rsa /root/.ssh/id_rsa` rồi `RUN rm /root/.ssh/id_rsa`.
- `RUN echo "TOKEN=..." > /tmp/token` rồi xóa ở một lệnh `RUN` sau.
- Dùng `ARG` hoặc `ENV` chứa mật khẩu/token cho quá trình build; dữ liệu có thể xuất hiện trong metadata, lịch sử, provenance hoặc log tùy cách sử dụng và hệ thống build.
- `COPY . .` vô tình đưa `.env`, private key, `node_modules` hoặc thư mục chứa credentials từ host vào build context.

**Nguyên tắc:** thông tin bí mật không được đi vào bất kỳ layer hay metadata build nào có thể phân phối, kể cả khi tệp không còn hiện ra trong container cuối.

### 7.1. Chặn file nhạy cảm trước khi vào build context

Tạo `.dockerignore` tại thư mục build context:

~~~dockerignore
.git
.env
.env.*
!.env.example
*.pem
*.key
id_rsa
.npmrc
node_modules
coverage
dist
~~~

Đây là danh sách minh họa. Điều chỉnh theo dự án: chẳng hạn `dist` có thể là artifact cần copy nếu quy trình build thực sự dựa vào nó. `.dockerignore` giảm những file được gửi vào **build context**, nhưng không thay thế kiểm soát secret hoặc việc xác minh Dockerfile. Nếu Dockerfile sử dụng một build context khác hoặc được cấp thêm context, cần áp dụng kiểm soát tương ứng.

### 7.2. BuildKit secret mount: cung cấp tạm thời khi build

Khi build cần credential để truy cập private dependency, dùng BuildKit secret mount. Ví dụ cú pháp:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine
WORKDIR /app
COPY package.json package-lock.json ./

# Chỉ cấp .npmrc trong bước RUN; không COPY vào layer.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    --mount=type=cache,target=/root/.npm npm ci --omit=dev
~~~

Với Bash/zsh hoặc PowerShell (một dòng), có thể cấp file secret từ máy build:

~~~bash
docker build --secret id=npmrc,src=.npmrc -t private-demo:local .
~~~

Đây là **mẫu thay thế** cho bước cài dependency của một dự án có private registry, không phải ví dụ chạy độc lập nếu bạn chưa có `package.json`, lockfile và `.npmrc` tương ứng. Secret mount chỉ hiện diện trong quá trình thực thi bước `RUN` được cấp, không được tự động ghi vào layer đã commit. Ứng dụng trong lệnh vẫn không được cố ý copy, echo hoặc ghi nội dung secret vào artifact/log.

Trong trường hợp không cần private registry, chỉ dùng `npm ci` thông thường. Không tạo hoặc dùng secret giả rồi ghi nó vào image để “thử xóa” trong bài học.

### 7.3. Nếu đã lỡ đưa secret vào image thì làm gì?

Nếu nghi ngờ image từng chứa credential:

1. **Thu hồi hoặc xoay vòng secret ngay** tùy khả năng hệ thống; coi credential có thể đã bị lộ, đặc biệt khi image đã push hoặc chia sẻ.
2. **Xác định phạm vi phát tán:** tag/digest nào có layer đó, registry, CI artifact, build cache, bản sao ở máy phát triển và các môi trường đã pull.
3. **Sửa Dockerfile và build context** để ngăn secret đi vào image; build **artifact sạch mới** và kiểm tra trước khi phát hành.
4. **Thay tham chiếu image trong triển khai**, tránh tiếp tục dùng digest cũ; quản lý việc gỡ tag và chính sách garbage collection của registry.
5. **Rà soát log, cache và artifact** theo khả năng truy cập và chính sách tổ chức. Xóa tag cục bộ không bảo đảm đã xóa mọi blob ở registry hoặc mọi bản sao.

Việc chạy `docker rmi`, `docker system prune` hoặc thay tag trên một máy **không bảo đảm** loại bỏ dữ liệu đã phân phối. Image content-addressed có thể được tham chiếu bởi digest khác hoặc được giữ lại do chính sách lưu trữ. Quy trình xử lý sự cố cần ưu tiên **vô hiệu hóa credential** và xác minh bản phát hành sạch, sau đó mới dọn những bản sao theo quyền và chính sách được giao.

## 8. Multi-stage build: chỉ mang artifact cần dùng sang runtime

Một cách thiết kế hiệu quả là tách giai đoạn build khỏi giai đoạn chạy và chỉ `COPY --from` những tệp thực sự cần. Ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder

RUN mkdir -p /out \
    && printf 'application ready\n' > /out/app.txt

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=builder /out/app.txt ./app.txt
CMD ["cat", "/app/app.txt"]
~~~

Build và chạy:

~~~bash
docker build -t multi-stage-demo:1 .
docker run --rm multi-stage-demo:1
~~~

Image `runtime` chỉ nhận tệp `/out/app.txt` từ stage `builder` (cùng base image và metadata runtime), không cần kế thừa toàn bộ những file hoặc công cụ tạm thuộc stage builder. Điều này giúp giảm kích thước và phạm vi thành phần của image cuối so với việc cố xóa nhiều thứ sau khi cài vào cùng một stage.

**Lưu ý quan trọng:** multi-stage build không cấp phép đưa secret vào một stage rồi mặc nhiên cho rằng đã an toàn. Stage build và cache trung gian vẫn có thể tồn tại ở builder hoặc trong cache được xuất ra ngoài. Phải dùng secret mount và tránh ghi secret vào artifact ở mọi stage.

Trong dự án thực tế, kết hợp:

- Stage `build` cài compiler, dependency build và tạo artifact.
- Stage `runtime` bắt đầu từ image nền phù hợp, copy binary hoặc thư mục output cần thiết.
- Đặt `USER` không phải root, hạn chế file/mount cần ghi và cấu hình runtime qua biến môi trường hoặc secret manager.
- Build/test và phát hành theo image digest để staging/production chạy đúng artifact đã kiểm thử.

Nếu dùng BuildKit để xuất cache lên registry, cần đánh giá quyền truy cập và phạm vi cache. Không xuất cache có thể chứa dữ liệu nhạy cảm sang nơi không được phép.

## 9. Xóa file trong container đang chạy có khác không?

Có một điểm tương đồng dễ gây nhầm lẫn. Khi vào một container đang chạy rồi gọi `rm` đối với tệp có sẵn trong image, Docker thường tạo dấu xóa trong **writable layer** của container. Container đó không còn thấy tệp, nhưng:

- Image gốc vẫn không đổi, vì các image layer là bất biến.
- Container **khác** được tạo từ cùng image vẫn có thể thấy tệp nếu image chưa có layer xóa tương ứng.
- Xóa container không làm thay đổi các layer image, chỉ ảnh hưởng writable layer riêng và những tài nguyên được dọn theo lệnh.
- Volume/bind mount có quy tắc lưu trữ riêng; xóa file trên mount có thể **xóa dữ liệu thật trên volume hoặc host**, cần cực kỳ thận trọng.

Ví dụ chỉ đọc để so sánh:

~~~bash
docker run --rm alpine:3.21 sh -c 'ls -l /etc/alpine-release'
docker run --rm alpine:3.21 sh -c 'rm /etc/alpine-release; test ! -e /etc/alpine-release && echo hidden'
docker run --rm alpine:3.21 sh -c 'ls -l /etc/alpine-release'
~~~

Lệnh thứ hai chỉ xóa tệp trong **một container tạm** và kết thúc với `--rm`. Container thứ ba tạo mới từ image Alpine và vẫn thấy tệp vì layer nền của image không đổi. Đây là minh họa filesystem container, **không** nên áp dụng `rm` tùy tiện lên thư mục có mount volume hoặc dữ liệu ứng dụng.

## 10. Quy trình tối ưu image để tránh layer thừa

Trước khi phát hành image, có thể kiểm tra theo chuỗi sau:

~~~mermaid
flowchart TD
    A["Mã nguồn và Dockerfile"] --> B["Chặn file thừa bằng .dockerignore"]
    B --> C["Thiết kế stage build/runtime"]
    C --> D["Build bằng BuildKit; secret mount khi cần"]
    D --> E["Kiểm thử chức năng trong container"]
    E --> F["Kiểm tra history, size, thành phần"]
    F --> G{"Có layer thừa hoặc secret?"}
    G -->|Có| H["Sửa Dockerfile / cache / đầu vào"]
    H --> D
    G -->|Không| I["Quét image và phát hành digest"]
~~~

Một số nguyên tắc áp dụng:

1. **Chọn base image phù hợp:** giảm dependency không cần, nhưng không hy sinh cập nhật bảo mật và khả năng debug khi cần.
2. **Giữ layer có ích:** tổ chức `COPY` và `RUN` để tối ưu cache, không tạo rồi xóa file lớn ở các layer khác nhau.
3. **Làm sạch đúng thời điểm:** đối với dữ liệu tạm không nhạy cảm, tạo và xóa trong cùng một `RUN` khi cần; với secret, dùng secret mount và không đưa vào image.
4. **Tách giai đoạn:** dùng multi-stage để chỉ chuyển artifact runtime, tránh mang compiler/cache/đồ nghề build vào image chạy.
5. **Xác minh thực tế:** so sánh `docker history`, `docker image inspect`, `docker system df` và tiến trình chạy; không chỉ dựa vào `ls` trong container.
6. **Bảo mật chuỗi cung ứng:** kiểm soát base image/digest, dependency, SBOM, quét lỗ hổng, quyền registry và chính sách lưu build cache.

Khi tối ưu layer, cũng cần cân bằng **cache** và **kích thước**. Gộp toàn bộ Dockerfile thành một `RUN` dài có thể làm cache kém hiệu quả và khiến Dockerfile khó bảo trì; nên gộp **những thao tác tạo và dọn cùng một tệp tạm**, đồng thời giữ các bước phụ thuộc ổn định để tận dụng cache.

## 11. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra và xử lý |
| --- | --- | --- |
| Đã `RUN rm` nhưng image vẫn lớn | File được tạo ở layer trước; layer sau chỉ whiteout | `docker history IMAGE`, kiểm tra Dockerfile; tạo/dọn trong cùng bước hoặc multi-stage |
| Image nhỏ khi chạy nhưng archive `docker save` lớn | Filesystem hợp nhất che file; archive vẫn có layer cũ | So sánh `docker image save` và `docker export` theo đúng mục đích |
| Thay file nhiều lần làm image tăng | Phiên bản cũ còn ở những layer đã lưu | Chỉ copy artifact cuối, sắp xếp lại bước build |
| Tệp `rm` không còn thấy nhưng secret vẫn lộ | Secret từng được COPY/RUN vào layer hoặc metadata trước | Thu hồi secret, build sạch, kiểm tra registry/cache |
| Build lặp lại không tải package nhanh hơn | Cache bị invalidated hoặc chưa thiết kế mount cache | Xem thứ tự COPY, lockfile, BuildKit cache |
| Dùng `.dockerignore` nhưng file vẫn xuất hiện trong image | File đi qua nguồn khác, build context khác hoặc lệnh tạo file trong build | Kiểm tra context, `COPY --from`, URL/download và từng bước RUN |
| Image build thành công nhưng runtime thiếu file | Multi-stage chỉ COPY một phần artifact cần thiết | Xem đường dẫn output của stage builder và `COPY --from` |
| Image xóa file nhưng container khác vẫn thấy | Mỗi container có writable layer riêng hoặc image/tag khác | Kiểm tra `docker inspect` và image ID thực được dùng |
| Chạy `docker system prune` mà registry vẫn giữ layer | Lệnh cleanup chỉ tác động dữ liệu cục bộ được phép dọn | Quản lý registry retention/GC và thu hồi secret nếu có |
| Dung lượng đĩa không bằng tổng kích thước image | Layer có thể được chia sẻ; build cache và volume có vòng đời riêng | `docker system df -v` và công cụ giám sát lưu trữ |

Một lộ trình kiểm tra ngắn:

~~~bash
docker image ls
docker history layer-demo:bad
docker history layer-demo:good
docker image inspect --format '{{.Id}} {{.Size}}' layer-demo:bad
docker image inspect --format '{{.Id}} {{.Size}}' layer-demo:good
docker system df -v
~~~

Nếu các image thử nghiệm đã bị xóa hoặc chưa được build thì các lệnh `history`/`inspect` sẽ báo không tìm thấy; hãy thay tên đúng với image cần phân tích. Không dùng kết quả của một máy làm đại diện cho toàn bộ registry hay mọi kiến trúc build.

## 12. Bài thực hành và tiêu chí hoàn thành

### Bài A: Chứng minh file bị ẩn nhưng layer vẫn còn

1. Tạo `Dockerfile.bad` và `Dockerfile.good` như phần 3 bằng dữ liệu `/dev/urandom`, tuyệt đối không sử dụng password hoặc secret thật.
2. Build `layer-demo:bad` và `layer-demo:good`.
3. Chạy cả hai container, xác nhận `/tmp/payload.bin` đều **không xuất hiện** trong merged filesystem.
4. So sánh `docker history` và `docker image inspect --format '{{.Size}}'`. Giải thích vì sao hai image có cùng góc nhìn filesystem nhưng kích thước khác nhau.
5. Xuất `docker image save` cho hai image thử nghiệm và so sánh kích thước archive để kiểm chứng rằng layer cũ vẫn được phân phối.

### Bài B: Chọn cách sửa Dockerfile

Xem Dockerfile giả định:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
COPY . .
RUN rm -rf test/ docs/ .env
CMD ["sh"]
~~~

Phân tích: `COPY . .` đã có thể đưa `test/`, `docs/` và `.env` vào một layer trước khi xóa. Hãy nêu cách sửa:

- Đưa các đường dẫn không cần thiết vào `.dockerignore` theo đúng yêu cầu dự án, đặc biệt là `.env`.
- Thay `COPY . .` bằng `COPY` chọn lọc các thành phần runtime.
- Nếu cần bước build phức tạp, tách stage builder/runtime và chỉ copy artifact cuối.
- Đối với secret thực sự cần tại lúc build, cấp bằng BuildKit secret mount; không ghi secret vào Dockerfile hoặc layer.

### Bài C: Phân biệt image, container và volume

1. Chạy ba lệnh ở phần 9 để xác nhận xóa file ở một container không sửa image.
2. Giải thích vì sao xóa file **trên volume** có hậu quả khác với xóa file từ lớp image chỉ đọc.
3. Dựa vào một Dockerfile của dự án mẫu, chỉ ra những bước nào có nguy cơ tạo layer dư và những bước nào chỉ thay metadata.
4. Nêu ba bằng chứng cần thu thập trước khi kết luận image đã tối ưu: layer history, kích thước thực tế và kiểm tra nội dung/artifact runtime.

### Dọn dữ liệu thực hành

Chỉ khi chắc chắn đây là image/archive được tạo cho bài học, bạn có thể xóa tag cục bộ:

~~~bash
docker image rm layer-demo:bad layer-demo:good
~~~

Các archive `.tar` do `docker image save` tạo nằm trên host; xóa chúng bằng công cụ quản lý file tương ứng sau khi không còn cần. Việc xóa tag không bảo đảm tự giải phóng ngay mọi layer nếu vẫn còn reference khác. Không dọn image, volume hoặc cache của dự án khác.

**Tiêu chí đạt:** bạn giải thích được cơ chế layer bất biến và whiteout, chứng minh rằng xóa file ở một layer mới không thu hồi dữ liệu đã lưu ở layer cũ, so sánh được hai Dockerfile có cùng filesystem cuối nhưng kích thước khác nhau, và biết chọn phương pháp build an toàn. Đây là kiến thức thiết yếu để tối ưu BuildKit, thiết kế multi-stage image, bảo vệ secret và phát hành image có thể kiểm tra nguồn gốc.

### Tài liệu tham khảo

- [Docker: Image layers và khái niệm image](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/)
- [Docker: Optimize cache usage](https://docs.docker.com/build/cache/optimize/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: docker image history](https://docs.docker.com/reference/cli/docker/image/history/)
- [Docker: docker image save](https://docs.docker.com/reference/cli/docker/image/save/)
- [OCI Image Specification: Layer filesystem changes](https://github.com/opencontainers/image-spec/blob/main/layer.md)
