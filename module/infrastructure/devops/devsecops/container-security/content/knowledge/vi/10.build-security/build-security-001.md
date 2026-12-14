# Ranh giới tin cậy của builder và build context

> **Chương:** Bảo mật build  
> **Module:** DEVSECOPS_CONTAINER_SECURITY — Bảo mật container xuyên suốt quá trình build, phân phối và chạy workload, bao gồm image, quét lỗ hổng, SBOM, registry, đặc quyền, secrets, chính sách Kubernetes, giám sát runtime và ứng phó sự cố.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **build context**, **Dockerfile**, **build client**, **builder/BuildKit** và **image đầu ra**; chỉ ra lúc dữ liệu đi qua một ranh giới tin cậy.
2. Giải thích vì sao một Dockerfile hoặc mã nguồn từ pull request có thể thực thi lệnh nguy hiểm trên builder ngay cả khi image cuối cùng trông bình thường.
3. Giới hạn dữ liệu được gửi vào context bằng cách chọn đúng thư mục, thiết kế `.dockerignore` và khai báo `COPY` tường minh.
4. Nhận diện rủi ro của builder dùng chung, builder từ xa, cache, đầu vào mạng và thông tin xác thực trong pipeline CI/CD.
5. Thực hành tái hiện một lỗi rò rỉ dữ liệu giả lập, sửa lỗi, sử dụng BuildKit secret mount và tự kiểm chứng kết quả.

**Phạm vi:** Bài học tập trung vào *đường biên trước và trong lúc build*. Phần image scanning, SBOM, ký/phân phối image, chính sách Pod và runtime security là các lớp bảo vệ liên quan nhưng không thay thế việc kiểm soát builder và context.

## 1. Vì sao build là một ranh giới tin cậy?

Lệnh `docker buildx build -t example/app:dev .` có vẻ chỉ tạo ra một image. Thực tế, nó cho phép một hệ thống thực thi mã (builder) đọc những đầu vào đã chọn, tải thêm phần mềm, chạy các lệnh `RUN`, tạo layer/cache và có thể đẩy kết quả lên registry. Nơi phát lệnh và nơi thực thi có thể là hai máy hoặc hai miền quản trị khác nhau.

**Ranh giới tin cậy (trust boundary)** là điểm dữ liệu, mã, quyền truy cập hoặc quyền sở hữu đi từ miền có mức tin cậy này sang miền khác. Qua mỗi ranh giới phải đặt câu hỏi: *Ai kiểm soát đầu vào? Thành phần nhận được quyền gì? Dữ liệu nào có thể bị đọc hoặc gửi ra ngoài? Bằng chứng nào giúp kiểm tra?*

~~~mermaid
flowchart LR
  A["Lập trình viên / CI<br/>workspace, checkout"] -->|"context đã lọc"| B["Builder / BuildKit<br/>RUN, COPY, cache"]
  D["Dockerfile + script<br/>có thể do PR sửa"] -->|"lệnh được thực thi"| B
  E["Registry, Git, package repo<br/>đầu vào bên ngoài"] -->|"base image / dependency"| B
  S["Secret store / CI identity"] -->|"secret mount có phạm vi"| B
  B -->|"image, metadata"| R["Image store / Registry"]
  B -->|"log, cache export"| C["Log / Cache store"]
  R -->|"deploy"| P["Runtime / Kubernetes"]
~~~

Sơ đồ không hàm ý các thành phần đều đáng tin. Một builder có thể tin cậy Dockerfile nhưng không tin cậy một dependency; một máy CI có thể tin cậy mã trên nhánh phát hành nhưng không tin cậy mã từ fork bên ngoài; một registry có thể chứa image đúng tên nhưng đã bị thay nội dung nếu chỉ tham chiếu tag có thể thay đổi.

### Các thành phần cần phân biệt

| Thành phần | Ai cung cấp/kiểm soát? | Có thể làm gì? | Điều cần xác minh |
| --- | --- | --- | --- |
| **Build client** (Docker CLI/Buildx, runner) | Lập trình viên hoặc hệ thống CI | Chọn context, Dockerfile, builder, secret, quyền push và tham số build | Danh tính CI, quyền token, lệnh thực tế và builder được chọn |
| **Build context** | Thư mục local, Git URL, tarball hoặc nguồn khác | Cung cấp dữ liệu cho `COPY`, `ADD` và một số mount | Đúng thư mục gốc, luật ignore, tập file được phép |
| **Dockerfile và build script** | Repo, dependency, người gửi PR | Điều khiển lệnh `RUN`, lấy dữ liệu qua mạng, tạo layer | Ai sửa, ai review, hành vi script cài đặt |
| **Builder/BuildKit** | Máy local, daemon Docker, pod Kubernetes hoặc dịch vụ build | Thực thi bước build, truy cập nguồn, lưu cache/log và tiếp nhận secret | Driver, endpoint, cấu hình cô lập, quyền host/network |
| **Đầu vào ngoài context** | Registry, package manager, Git server, URL | Cung cấp base image, package, source bổ sung | Digest/commit, nguồn, checksum/chính sách cho dependency |
| **Output và cache** | Builder, image store, registry, cache backend | Lưu layer, metadata, artifact; có thể tái sử dụng | Quyền ghi/đọc, nguồn cache, khả năng truy vết, nội dung rò rỉ |

### Ba câu hỏi hay bị nhầm

- **“File không xuất hiện trong image cuối nghĩa là an toàn?”** Không. File có thể đã được chuyển cho builder, đọc trong `RUN`, ghi vào log, cache, layer trung gian hoặc truyền qua mạng trước khi image cuối được tạo.
- **“Build chạy trong container nên không đụng host?”** Không thể kết luận như vậy. Mức cô lập phụ thuộc loại builder, cấu hình và quyền; runner lộ Docker socket hoặc builder đặc quyền có mức ảnh hưởng rất lớn.
- **“Dùng secret mount thì Dockerfile nào cũng được tin cậy?”** Không. Secret mount hạn chế cách *lưu* secret trong image; mã chạy trong bước có mount vẫn có thể đọc và cố tình gửi secret đi.

## 2. Build context: tập đầu vào được phép đi qua biên

Ở lệnh Docker, đối số cuối cùng xác định **context**, không phải đường dẫn Dockerfile:

~~~bash
# Toàn bộ thư mục hiện tại là context.
docker buildx build -f Dockerfile -t demo:local .

# Chỉ thư mục ./service là context; Dockerfile đặt bên trong service.
docker buildx build -f service/Dockerfile -t demo:service ./service

# Context là mã nguồn lấy từ Git, không phải workspace hiện tại.
docker buildx build -t demo:git https://github.com/example/project.git
~~~

Trong ví dụ thứ hai, `COPY src/ /app/src/` tìm `src/` dưới `./service`. Đổi vị trí Dockerfile bằng `-f` **không tự động đổi thư mục gốc của context**. Với context dạng Git/tarball, builder có thể tải dữ liệu từ nguồn từ xa; dữ liệu không nhất thiết được gửi từ máy đang gõ lệnh.

Một Dockerfile thông thường không thể dùng `COPY ../secret.txt /tmp/` để vượt ra ngoài context. Tuy nhiên điều đó **không** chặn mọi cách lấy thêm dữ liệu: Dockerfile có thể sử dụng nguồn qua mạng (ví dụ `ADD` URL, tải package trong `RUN`), hoặc lệnh build có thể khai báo **named context**:

~~~bash
docker buildx build --build-context docs=./internal-docs -t demo:docs .
~~~

Một Dockerfile có thể tham chiếu named context qua `COPY --from=docs ...` hoặc mount BuildKit. Vì vậy, khi kiểm toán đầu vào, phải kiểm tra cả đối số context mặc định **và** `--build-context`, `--secret`, `--ssh`, Git URL, lệnh tải ngoài và các file cấu hình của CI.

### 2.1. `.dockerignore` — bộ lọc trước khi dữ liệu được cung cấp cho builder

Đặt `.dockerignore` ở **gốc context**. Docker loại các file khớp mẫu khỏi context; điều này giảm rủi ro gửi nhầm dữ liệu và giảm chi phí truyền, đặc biệt khi builder ở xa.

Ví dụ chính sách *chặn theo mặc định, chỉ cho phép đầu vào cần thiết* cho ứng dụng có thư mục `app/`:

~~~dockerignore
# Tất cả bị loại trừ theo mặc định.
*

# Mở đúng cây nguồn cần đóng gói.
!app/
!app/**

# Mở thêm file phụ thuộc nếu Dockerfile thực sự cần.
!requirements.txt
~~~

Điểm cần nhớ:

- Ký tự `!` mở ngoại lệ; **quy tắc khớp cuối cùng** quyết định file được đưa vào hay bị loại. Khi mở thư mục con, phải cho phép cả đường dẫn cha cần thiết.
- Có thể dùng kiểu mẫu như `**/*.pem` để bỏ qua file khóa ở mọi mức thư mục, nhưng mẫu dạng denylist dễ bỏ sót tên mới. Với build cố định, allowlist thường dễ kiểm toán hơn.
- Nếu có nhiều Dockerfile, file `build.Dockerfile.dockerignore` đặt cạnh `build.Dockerfile` có **độ ưu tiên cao hơn** `.dockerignore` gốc. Phải đọc đúng ignore file áp dụng cho build thực tế.
- Dockerfile và file ignore cần thiết vẫn được chuyển để điều khiển build kể cả khi bị loại trừ theo mẫu; khi bị loại như vậy, chúng không thể bị `COPY`/`ADD` vào image.
- `.dockerignore` **không** xóa secret khỏi Git history, log, cache cũ, image cũ hay hệ thống đã từng nhận nó. Cũng không áp dụng thay cho việc bảo vệ secret mount và các nguồn dữ liệu bổ sung.

**Thói quen triển khai tốt:** chọn context nhỏ nhất khả thi, viết `COPY` theo danh sách rõ ràng và duy trì `.dockerignore` như lớp bảo vệ bổ sung. Ví dụ ưu tiên `COPY app/ /opt/app/` và `COPY requirements.txt /opt/app/` thay vì `COPY . .` trong build phát hành.

### 2.2. Biên giữa source checkout và nguồn bên ngoài

Context có thể đã được lọc tốt nhưng build vẫn phụ thuộc vào `FROM`, `apt`, `pip`, `npm`, `curl` hoặc Git. Các thao tác này tạo ra **ranh giới thứ hai**: code trên builder tiêu thụ nội dung từ registry/package repository mà người gửi source không nhất thiết kiểm soát.

Ví dụ:

~~~dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ /app/
CMD ["python", "main.py"]
~~~

`RUN pip install` có thể tải thêm nhiều package và thực thi mã trong quá trình build; không thể xem chúng là dữ liệu vô hại chỉ vì `requirements.txt` nằm trong repo đã review. Khi chuyển sang release, áp dụng lockfile hoặc pin phiên bản và hash khi hệ sinh thái hỗ trợ; với base image ưu tiên digest đã kiểm chứng (`FROM image@sha256:...`) và có quy trình cập nhật có kiểm soát. Pin đầu vào giúp tái lập, **không** tự đảm bảo chúng không chứa mã độc.

## 3. Builder: nơi lệnh build thật sự chạy

Docker Buildx dùng backend BuildKit. Driver quyết định BuildKit chạy ở đâu; tùy môi trường có thể là `docker`, `docker-container`, `kubernetes`, `remote` hoặc dịch vụ build được quản lý. Đừng suy luận rằng lệnh gõ trên laptop thì toàn bộ bước `RUN` cũng chạy trên laptop.

Để xác định đúng builder đang dùng:

~~~bash
docker context show
docker buildx ls
docker buildx inspect --bootstrap
~~~

**Cách đọc kết quả:**

1. Ở `docker buildx ls`, dấu `*` thường chỉ builder được chọn; xem cột `DRIVER/ENDPOINT`.
2. Ở `docker buildx inspect --bootstrap`, xem `Driver`, `Endpoint`, BuildKit version, các node/platform và thiết lập liên quan đến builder. `--bootstrap` có thể khởi chạy builder nếu chưa chạy.
3. Nếu endpoint thuộc máy remote, Kubernetes hoặc dịch vụ dùng chung, xem builder như **một miền nhận dữ liệu và chạy mã riêng**: đánh giá quyền truy cập, nhà vận hành, isolation, logging, policy và lưu trữ cache.

| Môi trường builder | Đặc điểm ranh giới tin cậy | Câu hỏi bảo mật |
| --- | --- | --- |
| Docker daemon local | BuildKit gắn với daemon hoặc container BuildKit trên máy/VM local | Ai được truy cập Docker socket? Process build có quyền nào trên host? |
| CI runner dùng builder tạm thời | Source/secret được nhận trong thời gian job | Runner có bị tái sử dụng cho PR khác? Credential tồn tại bao lâu? |
| Builder Kubernetes dùng chung | Nhiều build có thể chia sẻ cluster, cache hoặc network | Namespace/node tách biệt ra sao? Có dùng pod đặc quyền, hostPath, service account mạnh không? |
| Builder remote/managed | Context, secret có thể đi qua mạng tới miền quản trị khác | Ai vận hành endpoint? Kết nối xác thực ra sao? Có log/cache xuất sang bên thứ ba không? |

Việc chạy builder **rootless** có thể giảm hậu quả nếu process bị chiếm quyền, nhưng không tự chặn một lệnh `RUN` được cấp secret đọc secret đó. Tương tự, dùng container driver không phải bảo đảm rằng daemon Docker/host socket được cô lập an toàn. Quyền truy cập trực tiếp Docker socket có thể tương đương quyền kiểm soát host trong nhiều triển khai: không tùy tiện mount nó vào job nhận mã không tin cậy.

### Vì sao Dockerfile là mã thực thi?

~~~dockerfile
FROM alpine:3.21
COPY scripts/ /scripts/
RUN sh /scripts/install-deps.sh
RUN apk add --no-cache curl
~~~

Đoạn trên cho phép script trong repo thực thi lệnh với quyền, filesystem và network mà builder cấp. Script có thể cài dependency, đọc file trong context, thay artifact, làm hỏng cache hoặc kết nối ra ngoài. Nếu người gửi pull request sửa `scripts/install-deps.sh` hoặc Dockerfile, họ có thể thay đổi hành vi builder mà không cần sửa một dòng ứng dụng.

Nhiều package manager còn chạy *lifecycle script* trong lúc cài dependencies. Vì vậy, phải kiểm soát **cả** Dockerfile và những lệnh/script/dependency mà Dockerfile gọi.

## 4. Mô hình đe dọa theo từng đường vượt biên

| Tình huống | Điểm vượt biên và tác hại | Kiểm soát trước build | Cách kiểm chứng |
| --- | --- | --- | --- |
| Workspace có `.env`, key, file cấu hình chứa token; Dockerfile dùng `COPY . .` | File vào context rồi vào layer image; có thể bị phát tán qua registry/cache | Context tối thiểu, allowlist `.dockerignore`, `COPY` tường minh, quét secret ở repo | Kiểm tra các rule ignore, scan image/layer và thử nghiệm bằng secret giả |
| PR từ fork sửa Dockerfile hoặc script build | `RUN` thực thi mã do tác giả PR kiểm soát; có thể đọc secret, gọi mạng | Job PR không được cấp production secrets/quyền push; builder và cache tách biệt; review trước release | Đối chiếu quyền job, secret mounts, network, diff Dockerfile/script |
| Dùng remote builder không rõ đơn vị vận hành | Context và credential đi tới môi trường khác; có thể lưu log/cache | Builder được phê duyệt, xác thực kết nối, giới hạn quyền và lưu giữ dữ liệu | `docker buildx ls`, `inspect`, cấu hình endpoint và IAM |
| Dùng `ARG TOKEN`, `ENV TOKEN` hoặc `RUN echo "$TOKEN"` | Secret có thể tồn tại trong metadata, history, log hoặc layer | BuildKit `--secret`/`--ssh`, không in hay sao chép secret | Soát Dockerfile, `docker history`, config image, log, cache |
| Dùng cache xuất chung giữa build không tin cậy và release | Artifact hoặc trạng thái build có thể bị nhiễm bẩn, dữ liệu nhạy cảm có thể xuất ra cache | Phân tách cache theo trust domain, giới hạn quyền ghi, chọn nguồn `--cache-from` đáng tin | Kiểm tra cache backend và quyền ghi/đọc của job |
| `FROM` mutable tag, `curl | sh`, dependency không kiểm soát | Builder lấy mã ngoài repo; dependency bị thay hoặc nhiễm độc | Pin digest/commit/checksum, khóa phiên bản, kiểm duyệt nguồn và egress | Ghi nhận digest/commit đầu vào, soát lockfile/provenance |
| Builder có privileged mode hoặc Docker socket host | Build bị chiếm có thể ảnh hưởng runner/host và workload khác | Least privilege, isolation, runner tạm thời, tránh entitlement không cần thiết | Xem cấu hình builder, runner, host mounts, `security.insecure`/`network.host` |

**Ưu tiên xử lý:** (1) không đưa bí mật hay quyền phát hành vào đường build không tin cậy; (2) giảm dữ liệu trong context; (3) giới hạn quyền builder; (4) đảm bảo xuất image/cache có nguồn gốc kiểm chứng. Một lớp bảo vệ hiếm khi đủ.

## 5. Thực hành A — nhìn thấy dữ liệu lọt qua build context

**Mục tiêu:** Tạo secret giả, xây image có lỗi `COPY . .`, chứng minh dữ liệu giả lọt vào image, thêm `.dockerignore` rồi kiểm tra lại. Không sử dụng API key, mật khẩu hoặc khóa thật.

**Điều kiện:** Docker Engine/Desktop và Buildx có thể chạy Linux container; có shell Bash (Linux/macOS/WSL/Git Bash). Các file dưới đây thuộc **thư mục lab riêng**, không thực hiện trên repository hoặc dự án có secret thật. Có thể đổi `alpine:3.21` thành base image Alpine đang được tổ chức cho phép.

### Bước 1. Tạo bối cảnh có rủi ro

~~~bash
mkdir -p build-boundary-lab/app
cd build-boundary-lab
printf 'Xin chao tu ung dung mau\n' > app/message.txt
printf 'TRAINING_FAKE_TOKEN=NOT_A_REAL_SECRET\n' > .env.fake

cat > Dockerfile <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY . .
CMD ["sh", "-c", "cat /opt/demo/app/message.txt"]
EOF

docker buildx build --load --no-cache --progress=plain \
  -t build-boundary:unsafe .
docker run --rm --entrypoint sh build-boundary:unsafe \
  -c 'test -f /opt/demo/.env.fake && echo LEAK_CONFIRMED'
~~~

**Kết quả mong đợi:** In `LEAK_CONFIRMED`. File tên `.env.fake` chỉ chứa chuỗi giả, nhưng đã minh họa cách file ngoài ý muốn bị đưa vào layer. Dù Dockerfile sau đó chạy `RUN rm /opt/demo/.env.fake`, dữ liệu có thể vẫn tồn tại trong layer trước đó: xóa ở layer sau **không** phải cách khử rò rỉ đã xảy ra.

### Bước 2. Giới hạn context và build lại

~~~bash
cat > .dockerignore <<'EOF'
*
!app/
!app/**
EOF

docker buildx build --load --no-cache --progress=plain \
  -t build-boundary:safe .
docker run --rm --entrypoint sh build-boundary:safe \
  -c 'test ! -e /opt/demo/.env.fake && test -f /opt/demo/app/message.txt && echo PASS'
~~~

**Kết quả mong đợi:** In `PASS`; chương trình chính vẫn hiện diện và file giả không nằm trong image vừa tạo. Trong output `--progress=plain`, bước `load build context` giúp quan sát lượng dữ liệu transfer, nhưng **số byte context nhỏ hoặc image không có file chưa tự chứng minh builder không từng thấy secret**. Bằng chứng về ranh giới đến từ việc kiểm tra chính sách ignore, đường dẫn context, Dockerfile và các nguồn đầu vào khác.

### Bước 3. Giải thích và phản biện

1. Không có `.dockerignore`, `COPY . .` lấy cả file được tạo ngoài thư mục `app/` vì context là `.`.
2. Khi bổ sung allowlist, `.env.fake` bị loại khỏi context. Build vẫn thành công vì `app/message.txt` được phép.
3. Bản image `build-boundary:unsafe` vẫn tồn tại riêng; build bản an toàn **không tự xóa** image/layer/cache cũ hoặc dữ liệu đã từng push. Với secret thật phải coi việc lộ thông tin xác thực là một sự cố và thu hồi/luân chuyển secret.
4. Trong thực tế, nên đổi Dockerfile thành `COPY app/ /opt/demo/app/` để thể hiện tập file cần thiết ngay ở lệnh COPY, đồng thời giữ `.dockerignore` làm hàng rào thứ hai.

**Thử thêm:** Thay đối số context từ `.` thành `./app` khi vẫn dùng Dockerfile cũ. Build có thể thất bại vì Dockerfile không còn ở vị trí mặc định; sửa `-f` cho phù hợp và quan sát đường dẫn `COPY`. Bài học là thay đổi context làm thay đổi gốc đường dẫn và tập file mà builder có thể đọc.

## 6. Thực hành B — secret mount giảm rò rỉ vào image

Trong build thực, có bước cần truy cập package registry/Git riêng tư. **Không** viết token vào `ARG`, `ENV`, `RUN curl -H "Authorization: ..."` hoặc chép file secret vào image. Hãy dùng secret mount có phạm vi **một lệnh RUN**.

Trong cùng thư mục lab, tạo Dockerfile riêng (giữ nguyên `.dockerignore` ở phần A):

~~~bash
cat > Dockerfile.secret <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=training_token,required=true \
    sh -eu -c 'test -s /run/secrets/training_token; echo "Secret da duoc nap trong mot RUN"'
CMD ["sh", "-c", "echo image started"]
EOF

# Cho phép file Dockerfile thứ hai trong allowlist để dễ kiểm toán lab.
printf '!Dockerfile.secret\n' >> .dockerignore

export TRAINING_TOKEN='NOT_A_REAL_SECRET'
docker buildx build --load --no-cache --progress=plain \
  --secret id=training_token,env=TRAINING_TOKEN \
  -f Dockerfile.secret -t build-boundary:secret .
unset TRAINING_TOKEN

docker run --rm --entrypoint sh build-boundary:secret \
  -c 'test ! -e /run/secrets/training_token && echo PASS_SECRET_NOT_IN_RUNTIME'
docker image inspect build-boundary:secret --format '{{json .Config.Env}}'
docker history --no-trunc build-boundary:secret
~~~

**Kết quả mong đợi:** Build thành công khi cung cấp biến `TRAINING_TOKEN`; in `PASS_SECRET_NOT_IN_RUNTIME` khi kiểm tra image chạy; thông tin cấu hình và history không chứa giá trị secret giả. Nếu bỏ `--secret ...` hoặc không có biến môi trường, build phải lỗi do `required=true`. Kiểm tra history/config chỉ là **một phần** của đánh giá, vì script có thể cố tình chép secret vào file/layer khác hoặc xuất ra log.

Phân biệt các lựa chọn:

| Cách cung cấp | Hành vi và rủi ro |
| --- | --- |
| `ARG API_TOKEN` / `ENV API_TOKEN` | Không phù hợp cho secret: giá trị có thể lộ ở metadata, history, cache hoặc image. |
| `COPY .npmrc /root/.npmrc` rồi xóa | File từng tồn tại trong layer/context; xóa sau đó không bảo đảm sạch. |
| `--secret id=...,env=...` + `RUN --mount=type=secret` | Mount tạm trong bước có yêu cầu; không được tự động ghi vào layer/image. Mã của bước đó **vẫn đọc được** secret. |
| `--ssh` + `RUN --mount=type=ssh` | Cho phép tác vụ build dùng SSH agent/socket khi cần Git riêng tư; chỉ cấp cho bước và nguồn mã đáng tin. |

**Ranh giới bảo mật còn lại:** Nếu PR sửa Dockerfile thành một `RUN` có lệnh gửi nội dung `/run/secrets/training_token` ra internet, secret mount không thể ngăn hành vi cố ý đó. Cách giải quyết là **không cấp secret cho build không tin cậy**, review mã chạy tại bước dùng secret, giới hạn quyền token và network egress. Với bước không cần mạng có thể cân nhắc `RUN --network=none ...`; bước tải dependency thì cần chính sách đích kết nối phù hợp.

**Ghi chú môi trường:** Trong PowerShell, thay ba lệnh Bash liên quan biến môi trường bằng `$env:TRAINING_TOKEN = 'NOT_A_REAL_SECRET'` trước build và `Remove-Item Env:\TRAINING_TOKEN` sau build. Lệnh `docker buildx build --secret id=training_token,env=TRAINING_TOKEN ...` giữ nguyên.

## 7. Thiết kế CI/CD theo hai miền tin cậy

Xét hệ thống nhận pull request từ fork ngoài và cũng phát hành image lên registry nội bộ. Nên dùng **hai đường build** có quyền khác nhau:

~~~mermaid
flowchart TB
  PR["PR/fork — code chưa tin cậy"] --> U["Kiểm tra / build xác minh<br/>builder tạm, không secret, không push"]
  MAIN["Nhánh được bảo vệ<br/>đã review"] --> T["Release build<br/>builder được quản lý"]
  T --> L["Token ngắn hạn, ít quyền<br/>chỉ trong bước cần thiết"]
  T --> G["Registry, provenance, kiểm tra chất lượng"]
~~~

**Đường PR không tin cậy:**

- Cho phép compile/test/build với danh tính chỉ đọc những tài nguyên thực sự cần thiết; không inject credentials phát hành, SSH agent cá nhân, secret production hoặc quyền push registry.
- Dùng runner/builder có cô lập và ưu tiên vòng đời tạm; tránh Docker socket host/privileged entitlement không cần thiết. Hạn chế network theo nhu cầu.
- Không cho build PR không tin cậy quyền ghi vào cùng namespace cache sẽ được release tin tưởng; cân nhắc cache riêng và policy rõ ràng cho `--cache-from`/`--cache-to`.
- Kiểm tra thay đổi ở Dockerfile, ignore file, build script, dependency lockfile, workflow CI và đường dẫn context; đây đều là thay đổi thuộc vùng bảo mật.

**Đường release đáng tin cậy hơn:**

- Chỉ kích hoạt sau khi mã và cấu hình build đã được review theo chính sách nhánh bảo vệ.
- Gắn builder với identity của pipeline; token ngắn hạn, quyền tối thiểu và chỉ mở secrets ở đúng job/step cần dùng.
- Ghi nhận source commit, Dockerfile, base image digest, dependency lock và builder/config; kiểm tra artifact trước khi push.
- Kiểm soát cache, logs, registry và attestations. Provenance/SBOM hỗ trợ truy vết nguồn và thành phần, nhưng không thể biến một builder đã bị chiếm quyền thành đáng tin.

### Tình huống lựa chọn

Một PR thay `RUN npm ci` thành `RUN npm ci && sh scripts/after-install.sh`. File script mới kết nối tới dịch vụ ngoài. Job PR đang chạy trên builder dùng chung với release và có token push registry.

**Phân tích:** Rủi ro chính xuất hiện *trước khi image được quét*: code do PR điều khiển đã chạy bên trong builder có token. Chỉ kiểm tra image cuối sẽ bỏ qua việc token có thể bị gửi qua mạng. Hành động đúng là khóa quyền token ở PR, cô lập builder/cache, rà soát diff và chỉ cấp lại quyền release sau khi mã được phê duyệt.

## 8. Kiểm toán một build trước khi phê duyệt

Một bản kiểm toán hữu ích phải trả lời được các câu hỏi cụ thể dưới đây; có thể dùng làm checklist cho pull request hoặc pipeline.

| Câu hỏi | Bằng chứng cần thu thập | Khi nào không đạt |
| --- | --- | --- |
| Context chính xác là gì? | Lệnh `docker buildx build`, đối số cuối, `-f`, named contexts, Git URL/tarball | Context trỏ tới root repo quá rộng hoặc nguồn không xác định |
| File nào có thể lọt vào? | `.dockerignore`/Dockerfile-specific ignore, `COPY`/`ADD`, cấu trúc project | Secret/key/log/test fixture nhạy cảm được phép vào context không cần thiết |
| Ai có thể sửa lệnh build? | Diff Dockerfile, shell scripts, dependency manifests, CI workflow | PR không tin cậy sửa lệnh có network/secret trên release builder |
| Builder ở đâu và có quyền gì? | `docker buildx ls`, `inspect`, IAM runner/cluster, entitlement/host mounts | Endpoint lạ, builder đặc quyền, Docker socket lộ trong job không tin cậy |
| Secrets được cấp như thế nào? | Job permissions, secret mounts, scope token và lệnh `RUN` dùng secret | `ARG/ENV` chứa secret, secret cấp cả job PR, log chứa token |
| Có đầu vào ngoài được kiểm soát không? | Base image digest, package locks, nguồn Git/URL, chính sách network | Mutable refs không có cơ chế giám sát, script ngoài repo không rõ nguồn |
| Artifact và cache đi đâu? | Image tag/digest, push target, cache backends, log/attestation policy | PR ghi được cache release; image/cache chứa dữ liệu nhạy cảm |
| Có bằng chứng kiểm thử không? | Demo với dữ liệu giả, image/history/config scan, CI result, review | Chỉ dựa vào “build pass” hoặc “image cuối không thấy file” |

Có thể dùng các lệnh sau để thu thập thông tin **không làm thay đổi cấu hình** (ngoại trừ việc `--bootstrap` có thể khởi động builder chưa chạy):

~~~bash
docker buildx ls
docker buildx inspect
docker image inspect build-boundary:safe
docker history --no-trunc build-boundary:safe
~~~

Lệnh `docker image inspect` và `docker history` kiểm tra image **đã có**, không đọc được mọi dữ liệu mà builder từng tiếp nhận. Nếu có nghi ngờ secret đã lọt vào context, layer, cache hoặc log, trước tiên thu hồi/rotate secret, cô lập builder và điều tra phạm vi truy cập; việc xóa file ở commit tiếp theo chưa xử lý được phần dữ liệu đã phát tán.

## 9. Bài tập tự đánh giá

**Câu 1.** Repo có `.env.production` tại root. Lệnh dùng `docker buildx build -f docker/Release.Dockerfile .`. File `docker/Release.Dockerfile` nằm sâu trong `docker/`. Context gốc là đâu?

**Câu 2.** `.dockerignore` gốc loại trừ `*.pem`, nhưng repo có `docker/Release.Dockerfile.dockerignore` khác. Phải kiểm tra file nào trước khi kết luận một khóa PEM được loại khỏi context?

**Câu 3.** Tại sao `RUN --mount=type=secret` không đủ để bảo vệ token nếu cho một PR chưa review quyền sửa Dockerfile?

**Câu 4.** Một bước build đã `COPY` key giả vào image rồi `RUN rm` ở layer sau. Quét filesystem của container cuối không thấy file. Có thể kết luận key chưa từng nằm trong artifact được xuất không?

**Câu 5.** Khi build dùng Git URL/named context và một dependency tải trong `RUN`, việc rà soát `.dockerignore` của thư mục local đã bao phủ toàn bộ đầu vào chưa?

### Đáp án gợi ý

1. Context là dấu `.` tại nơi chạy lệnh. Tham số `-f` chỉ đổi đường dẫn Dockerfile.
2. File ignore riêng cho `Release.Dockerfile` có ưu tiên cao hơn file gốc. Cần xem pattern/ngoại lệ và vị trí context thực tế.
3. Mã trong lệnh `RUN` có secret mount **được phép đọc secret**; nếu mã không tin cậy, nó có thể cố tình gửi ra ngoài.
4. Không. Dữ liệu có thể ở layer trước, build cache, log hoặc đã được chuyển tới builder. Cần coi đó là nguy cơ rò rỉ.
5. Chưa. Đó là các nguồn đầu vào khác, cần xác minh nguồn Git, named contexts, URLs, package registries và quyền builder.

## 10. Tài liệu đối chiếu và kết luận kỹ thuật

- [Docker Docs — Build context và .dockerignore](https://docs.docker.com/build/concepts/context/): định nghĩa context, ignore-file precedence, Git/named context.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mount, SSH mount và xác thực Git context.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): Docker, container, Kubernetes, remote và managed builder.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile): ngữ nghĩa `COPY`, `ADD`, `RUN --mount` và network.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): cache local, registry và các đường xuất cache.
- [Docker Docs — docker buildx inspect](https://docs.docker.com/reference/cli/docker/buildx/inspect/): xem driver, endpoint và trạng thái builder.

Một build có kiểm soát cần **rõ dữ liệu đi vào**, **rõ mã được chạy**, **rõ builder có quyền gì**, và **rõ artifact/cache đi ra đâu**. Đây là nền tảng để các bước tiếp theo như image scanning, SBOM, provenance, ký image và bảo vệ registry tạo thành chuỗi bảo mật container có thể kiểm chứng.
