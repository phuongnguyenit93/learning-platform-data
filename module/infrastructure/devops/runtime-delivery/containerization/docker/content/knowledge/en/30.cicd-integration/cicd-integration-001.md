# Xây dựng image từ phiên bản mã nguồn xác định

## 1. Vì sao CI/CD cần biết chính xác image được build từ commit nào?

Một hệ thống có thể có nhiều nhánh Git, hàng chục pull request và nhiều lượt deploy trong ngày. Nếu pipeline chạy lệnh:

```bash
docker build -t team/orders-api:latest .
```

thì biết được **tên image đã tạo**, nhưng chưa biết chắc:

- Source code thực được đưa vào build thuộc **commit nào**?
- Working tree có thay đổi chưa commit hoặc file nằm ngoài Git không?
- Dockerfile lấy **base image** và dependencies tại phiên bản nào?
- Hai runner có chọn **cùng nền tảng CPU** và cùng build tools không?
- Image cuối đã được push lên registry có **manifest/index digest** nào?
- Artifact được triển khai có đúng image đã test và được phê duyệt không?

Một CI/CD pipeline tốt không chỉ “build thành công”. Nó phải tạo mối liên hệ có thể kiểm chứng:

```text
Source repository + exact commit
         ↓ checkout được kiểm soát
Build context + Dockerfile + dependencies
         ↓ builder/toolchain + build inputs
OCI image / multi-platform image index
         ↓ push + ghi digest thực
Registry image@sha256:<digest>
         ↓ provenance verification + release policy
Deployment chạy đúng artifact đã kiểm thử
```

### 1.1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Phân biệt **branch/tag**, **Git commit SHA**, **Git tree** và **OCI image digest**.
2. Cố định commit được CI checkout và phát hiện source tree không sạch.
3. Kiểm soát Docker build context, Dockerfile, base image và dependencies.
4. Ghi nhận commit trong OCI image labels mà không nhầm label với bằng chứng mật mã.
5. Thực hành build hai image từ hai Git commits và kiểm chứng sự khác biệt.
6. Tổ chức pipeline checkout → build → test → push → chốt digest → verify → deploy.
7. Hiểu khác nhau giữa **traceability** và **bit-for-bit reproducible build**.
8. Xử lý các lỗi phổ biến như tag trôi, cache sai kỳ vọng, artifact không khớp commit và build không đồng nhất giữa runners.

Trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, đây là kỹ năng nối Git/CI với Dockerfile, BuildKit/Buildx, registry, bảo mật chuỗi cung ứng và triển khai qua Compose.

## 2. Bốn định danh dễ bị nhầm lẫn

| Định danh | Ví dụ | Nó định danh điều gì? | Có tự chứng minh điều gì không? |
|---|---|---|---|
| **Git branch** | `main` | Tên ref trỏ tới commit hiện tại | Không cố định; branch có thể tiến tới commit mới |
| **Git tag** | `v1.4.2` | Tên ref trỏ tới commit/object được đặt tag | Có thể bị di chuyển nếu policy cho phép |
| **Git commit SHA** | Một chuỗi hash đầy đủ từ `git rev-parse HEAD` | Một commit object cụ thể với metadata và tree được tham chiếu | Không chứng minh workflow được phê duyệt hoặc mọi input build đã cố định |
| **OCI image digest** | `registry/team/app@sha256:...` | Một image manifest hoặc index được hash theo nội dung | Không tự chứng minh source commit hoặc publisher |

### 2.1. Branch là đầu mối để tìm commit, không phải một snapshot bất biến

`main` hôm nay có thể trỏ tới commit A, ngày mai tới commit B. Nếu hai CI jobs chỉ dùng:

```bash
git checkout main
docker build -t orders-api:stable .
```

thì output có thể khác nhau dù pipeline script không đổi. Muốn biết chính xác đã build từ đâu, phải ghi nhận `git rev-parse HEAD` **sau checkout** và ràng buộc job với commit mà sự kiện CI yêu cầu.

### 2.2. Tag giúp đặt tên release nhưng vẫn cần kiểm soát

Git tag `v1.4.2` thường được sử dụng cho release; annotated/signed tag còn có thể chứa metadata/chữ ký. Tuy nhiên một tổ chức vẫn phải quản lý quyền **tạo, xóa và cập nhật tag**, bảo vệ release workflow và kiểm tra chữ ký/identity khi policy yêu cầu.

**Không mặc định** tên `v1.4.2` luôn trỏ tới cùng commit trên mọi remote. Khi pipeline build, hãy resolve tag thành **full commit SHA** và lưu cả hai giá trị. Không dùng tag làm bằng chứng duy nhất về nguồn mã.

### 2.3. Commit SHA, Git tree và working directory không phải một

`git rev-parse HEAD` xác định commit hiện tại. Nhưng `docker build .` mặc định lấy **nội dung thư mục build context**, có thể có file bị sửa chưa commit hoặc file mới chưa được Git theo dõi.

Ví dụ:

```text
Commit A:
  app.py có message="hello-A"

Working tree sau commit A:
  app.py đã sửa thành message="hello-B" nhưng chưa commit

git rev-parse HEAD -> A
docker build .      -> có thể đóng gói "hello-B"
```

Chỉ gắn label `revision=A` cho image **không chứng minh** bytes trong image đến từ tree của A. Cần một checkout sạch hoặc nguồn build context được tạo trực tiếp từ commit có xác minh.

Git commit liên kết đến một **tree object** mô tả các tệp được theo dõi cùng mode/path và các object blob tương ứng. Build context có thể chứa thêm đầu vào **ngoài Git** nếu không giới hạn. Đây là lý do phải kiểm soát cả source revision và build context.

### 2.4. Digest của image và SHA của Git có nhiệm vụ khác nhau

```mermaid
flowchart LR
    B["Branch/tag: main, v1.4.2"] --> C["Git commit SHA"]
    C --> T["Git tree / tracked files"]
    T --> X["Docker build context"]
    E["Base image + dependencies + builder"] --> Y["Docker build"]
    X --> Y
    Y --> M["OCI manifest / index digest"]
    C -. "OCI revision label / provenance claim" .-> M
    M --> D["Deploy by repository@sha256:digest"]
```

Hai builds từ **cùng commit** vẫn có thể tạo image digests khác nếu base image tag trôi, package manager tải bản mới, timestamp/file metadata khác, builder khác hoặc các đầu vào chưa được pin. Ngược lại, hai commits khác nhau có thể tạo **cùng artifact** khi các thay đổi không ảnh hưởng build context/runtime output. Vì vậy **không suy luận commit SHA và image digest có quan hệ một–một tuyệt đối**.

## 3. Chọn đúng phiên bản nguồn mã trong CI

### 3.1. Lấy full commit SHA thay vì chỉ branch name

Các lệnh chỉ đọc:

```bash
git rev-parse HEAD
git rev-parse --verify HEAD^{commit}
git log -1 --format='%H%n%ct%n%s'
git status --short
```

Giải thích:

- `git rev-parse HEAD` thường trả object ID của commit hiện checkout.
- `HEAD^{commit}` yêu cầu Git peel object về commit khi có thể; cú pháp cần được shell truyền đúng.
- `git log -1` giúp ghi commit ID, commit timestamp và tiêu đề; **thời gian commit không tự là thời gian build**.
- `git status --short` giúp phát hiện thay đổi local; xem thêm cách kiểm tra chính xác ở phần kế tiếp.

Khi chỉ in `--short`, SHA có thể tiện làm tag hiển thị nhưng không nên thay cho **full commit ID** trong release metadata. Độ dài prefix có thể được tính khác giữa repository và thời điểm, và prefix có khả năng xung đột khi repository lớn lên.

### 3.2. Dùng commit của sự kiện CI, không tự fetch branch tip lần nữa

Một pipeline thường nhận được **commit SHA được gắn với trigger** của nó. Ví dụ một pull request merge, tag release hoặc event push đều có semantics nguồn commit riêng tùy CI provider.

Quy trình an toàn:

1. CI ghi nhận **expected commit** từ event/đầu vào được phê duyệt.
2. Checkout chính commit đó và bảo đảm object đã được fetch.
3. Kiểm tra `git rev-parse HEAD` trùng expected commit.
4. Kiểm tra nguồn checkout thuộc repository/ref được policy cho phép.
5. Dùng tree/context đã kiểm soát để build.

Không làm:

```bash
# Anti-pattern: branch có thể tiến lên commit mới trong lúc job chờ.
git fetch origin main
git checkout origin/main
# ... build và gắn label bằng commit của event cũ
```

Nếu CI trigger trên commit A nhưng job lại checkout `origin/main` ở commit B, người đọc logs có thể tưởng B là A khi metadata ghi sai.

### 3.3. Kiểm tra working tree sạch

```bash
# Trong repository đã checkout ở CI.
git status --porcelain --untracked-files=all

# Ví dụ guard trong POSIX shell:
test -z "$(git status --porcelain --untracked-files=all)"
```

Nếu câu lệnh `test` trả mã khác 0, working tree đang có thay đổi được `git status` phát hiện. Đây là tín hiệu nên **dừng build release** và điều tra, không bỏ qua.

Giới hạn: `git status` thường không liệt kê file bị `.gitignore` bỏ qua. Một file ignored vẫn có thể bị đưa vào **Docker build context** nếu `.dockerignore` không loại nó. Vì vậy worktree clean **là điều kiện cần nhưng chưa đủ** để khẳng định mọi input đều đến từ Git.

### 3.4. Với Git submodules, Git LFS và generated files

Một commit có thể tham chiếu submodule ở commit riêng; file LFS có pointer cần tải từ storage; code generation có thể chạy trước `docker build`. Nếu các bước đó được dùng:

- Đảm bảo submodule SHAs được chốt và fetch từ nguồn tin cậy.
- Đảm bảo LFS objects đúng pointer/hashes, không âm thầm dùng file thiếu.
- Ghi versions của generator và dependencies.
- Không để secret hoặc file cục bộ “vô tình” tham gia output.
- Thử checkout/build ở một runner sạch để phát hiện phụ thuộc vào trạng thái máy.

Không dùng `git clone --depth=1` cho mọi trường hợp một cách máy móc: shallow checkout có thể làm thiếu commit/tag/submodule cần cho build metadata hoặc version calculation.

## 4. Docker build context: đầu vào thực tế của `docker build`

Một lệnh:

```bash
docker build -f Dockerfile -t orders-api:build .
```

có ba điểm quan trọng:

1. `-f Dockerfile` chọn **Dockerfile instructions**.
2. Dấu `.` cuối là **build context**, không phải tên image hay repository.
3. Docker/BuildKit chỉ nhìn thấy những file có trong context theo semantics và bộ lọc `.dockerignore`, **không bắt buộc chỉ là file đã commit**.

### 4.1. `.gitignore` không thay `.dockerignore`

`.gitignore` quy định Git không theo dõi một số file khi chưa được add. `.dockerignore` quy định file/dir nào bị loại khỏi Docker build context.

Ví dụ `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
__pycache__
.pytest_cache
node_modules
dist
.cache
```

Đây là gợi ý cho **một loại ứng dụng**, không phải file dùng nguyên cho mọi dự án. Nếu `dist` là output thật cần đưa vào image hoặc `node_modules` được tạo theo quy trình cụ thể, phải thiết kế Dockerfile/context tương ứng. `.dockerignore` **giúp thu hẹp context**, không tự là công cụ kiểm tra secret đầy đủ.

Dockerfile có thể cần `.git` cho bước tính version, nhưng đưa toàn bộ Git history và metadata vào build cũng có rủi ro. Thường nên **truyền commit metadata đã xác minh qua label** hoặc build tooling có cơ chế provenance phù hợp, thay vì copy `.git` vào runtime image.

### 4.2. Phân biệt “commit sạch” với “build input sạch”

| Kiểm tra | Nó phát hiện gì? | Nó không tự chứng minh gì? |
|---|---|---|
| `git rev-parse HEAD` | Commit checkout | Build không có input bên ngoài |
| `git status --porcelain` | Thay đổi tracked/untracked không bị ignore theo rule | Tệp ignored có được đưa vào context không |
| `.dockerignore` | Quy tắc loại file khỏi context | Các file còn lại hoàn toàn an toàn/đúng nguồn |
| `docker build --no-cache` | Bỏ tái sử dụng cache theo phạm vi build | Dependency/base image đã pin hoặc output determinism |
| Build từ source snapshot đã xác minh | Giảm input ngoài snapshot | Dependencies/network/time/toolchain không đổi |
| Provenance + release verification | Ghi nhận/kiểm tra claim của builder | Không tự loại mọi lỗ hổng trong code |

### 4.3. Build từ Git remote có giúp cố định source?

BuildKit hỗ trợ một số hình thức **Git build context** từ repository/revision (cú pháp và khả năng pin theo commit khác theo phiên bản Buildx/BuildKit). Dùng một URL ref mutable như `#main` vẫn có thể lấy tree khác ở các thời điểm khác nhau. Khi dựa vào Git context:

- Pin **full commit checksum** theo cú pháp mà builder đang hỗ trợ.
- Verify repository và commit reachability/authorization theo CI policy.
- Xem builder có tự fetch source từ remote hay không, vì network và credential của builder có thể khác CLI.
- Không giả định một URL có tên tag nhưng không có checksum là nguồn bất biến.

Phần lab trong bài dùng **local build context sau checkout commit cụ thể**, dễ quan sát và không phụ thuộc cú pháp Git context của một phiên bản Buildx nhất định.

## 5. Từ source commit đến image: những đầu vào phải khóa

Không thể bảo đảm reproducibility chỉ bằng lệnh `git checkout <sha>`. Một bản build Docker nhận nhiều đầu vào khác:

| Đầu vào | Rủi ro khi thả nổi | Cách kiểm soát |
|---|---|---|
| Git source | Branch/tag thay đổi | Checkout full commit và policy protected ref |
| Dockerfile/context | File ngoài Git, context sai thư mục | Context tối thiểu, `.dockerignore`, worktree checks |
| Base image | `python:3.13-alpine` có thể trỏ image mới | Pin `FROM ...@sha256:<digest-thật>` |
| Package dependencies | `pip install package` không version hoặc lock thiếu | Lockfile với hash/checksum theo ecosystem; private mirror tin cậy |
| Toolchain/BuildKit | Compiler/build tool đổi version | Builder version, runner image và quy trình nâng cấp có review |
| OS/platform | amd64 vs arm64 tạo output khác | `--platform`, kiểm thử theo kiến trúc và index digest |
| Environment/ARG | Biến môi trường thay behavior | Chỉ định cấu hình build công khai cần thiết và ghi metadata |
| Time, locale, ordering | Timestamp và thứ tự build thay output | Normalization, `SOURCE_DATE_EPOCH` khi được toolchain hỗ trợ |
| Remote downloads | URL trả bytes mới hoặc download bị thay thế | Checksum/signature, immutable artifact store |
| Cache | Dùng kết quả cũ khi không khai báo input chính xác | Build dependency graphs đúng, test trong clean environment |
| Secrets | Build ARG lộ secret, image layers giữ credential | BuildKit secret mounts, secret scanner, không COPY secret |

### 5.1. Pin base image bằng digest

```dockerfile
# TEMPLATE: thay digest bằng giá trị thực đã kiểm chứng qua registry.
FROM python:3.13-alpine@sha256:<DIGEST_THUC_64_HEX>
```

`sha256` ở đây định danh **manifest hoặc image index** theo content hash. Multi-platform index có thể chứa các manifests riêng cho `linux/amd64` và `linux/arm64`; cùng index digest không có nghĩa bytes binary giống hệt trên mọi platform.

Đừng sáng tác một digest 64 ký tự chỉ cho Dockerfile parse được. Lấy đúng digest từ registry, kiểm tra nguồn phát hành, lưu vào review và cập nhật có kiểm soát khi có bản vá. **Pin không có nghĩa bỏ quên** base image.

### 5.2. Lock dependencies và thời điểm build

`RUN apk add curl`, `RUN apt-get update && apt-get install`, `RUN pip install requests` hoặc lệnh tải artifact “mới nhất” có thể cho output khác giữa các lần build dù Git commit giữ nguyên.

Ví dụ:

```dockerfile
# Minh họa rủi ro, KHÔNG dùng cho release cần tái lập:
RUN pip install some-library
```

Cách tốt hơn là dùng lockfile được sinh/review theo package manager tương ứng, kiểm chứng checksum khi được hỗ trợ, và xác định registry/mirror dependency. Việc pin số phiên bản **vẫn có thể chưa đủ** nếu artifact bị tái phát hành hoặc build script tải dữ liệu bên ngoài.

### 5.3. Ba mức cam kết khác nhau

1. **Source traceability:** biết image được *khai báo* build từ commit nào, có bằng chứng CI và build metadata.
2. **Controlled rebuild:** kiểm soát đủ inputs để người khác có thể build lại một image có **hành vi mong đợi tương đương**.
3. **Bit-for-bit reproducibility:** cùng inputs xác định tạo **bytes/artifact digest giống nhau** khi chạy lại trong điều kiện quy định.

Mức 3 khó hơn nhiều vì timestamps, compression, environment, metadata và toolchain. Việc hai images có digests khác nhau **không tự chứng minh code khác**, và việc chúng có cùng digest **không chứng minh publisher an toàn**. Cần diễn giải kết quả theo mục tiêu và policy.

## 6. Lab A — Tạo repository với commit A và image tương ứng

Lab tự chứa này giúp người học chứng minh: **source commit được checkout, image được build từ source đó, và revision được ghi vào image metadata**.

Điều kiện:

- Có Git, Docker Engine chạy Linux containers, quyền tải `python:3.13-alpine` nếu image chưa có local.
- Chạy trên máy/Engine học tập, **không dùng tên image trùng với workload khác**.
- Dùng POSIX shell (Linux/macOS/Git Bash/WSL). PowerShell có cách viết biến và heredoc khác.
- Không cần registry private, cloud account, network public service hoặc database.
- Lab chỉ tạo repository tạm và image local, không push hoặc xóa data của người khác.

### 6.1. Chuẩn bị thư mục và ba file

```text
source-image-lab/
├── .dockerignore
├── Dockerfile
└── app.py
```

File `app.py` ở phiên bản A:

```python
print("hello-from-commit-A")
```

File `Dockerfile`:

```dockerfile
FROM python:3.13-alpine

ARG SOURCE_COMMIT=unknown
LABEL org.opencontainers.image.title="source-image-lab"
LABEL org.opencontainers.image.revision="$SOURCE_COMMIT"

WORKDIR /app
COPY app.py /app/app.py

# Numeric UID không phải root, script chỉ đọc file và in stdout.
USER 10001:10001
CMD ["python", "-u", "/app/app.py"]
```

File `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__
```

Trong `Dockerfile`, `SOURCE_COMMIT` là build argument **dùng để ghi metadata**, không phải bằng chứng Git được checkout đúng. Nó có thể bị truyền sai hoặc cố ý giả mạo. CI cần verify giá trị với Git và có provenance/trust policy nếu yêu cầu bảo đảm nguồn gốc.

Tag `python:3.13-alpine` giúp lab đơn giản, nhưng là **mutable base image reference**. Lab này chứng minh source traceability, **chưa cam kết bit-for-bit reproducibility**. Với production, pin base digest thật và quản lý chu kỳ cập nhật.

### 6.2. Khởi tạo Git và tạo commit A

Trong thư mục `source-image-lab`:

```bash
git init -b main
git add app.py Dockerfile .dockerignore
git -c user.name="Docker Lab" \
    -c user.email="lab@example.invalid" \
    commit -m "lab: source A"

REV_A=$(git rev-parse HEAD)
SHORT_A=$(git rev-parse --short=12 HEAD)
printf 'Revision A: %s\n' "$REV_A"
git status --porcelain --untracked-files=all
```

`git init -b main` cần một phiên bản Git hỗ trợ tùy chọn đặt branch ban đầu. Nếu máy dùng Git cũ hơn, khởi tạo repository theo cơ chế tương ứng rồi đặt branch theo cách được hỗ trợ.

Commit ID là **giá trị Git sinh thực**, khác trên mỗi repository/lượt thực hành. Đừng sao chép một SHA minh họa từ bài viết. `git status` không nên báo file tracked/untracked chưa commit tại đây.

### 6.3. Build image A từ tree sạch

```bash
# POSIX shell; guard phải pass mới tiếp tục.
test -z "$(git status --porcelain --untracked-files=all)"

docker build \
  --build-arg SOURCE_COMMIT="$REV_A" \
  -t "source-image-lab:$SHORT_A" \
  .
```

Vì `Dockerfile` dùng `COPY app.py /app/app.py` và context là `.`, code runtime được lấy từ `app.py` trong thư mục này. Ở lab, file ấy đã được commit và chưa sửa. Trên runner production, phải kết hợp guard với kiểm soát ignored files, dependencies và build environment.

### 6.4. Kiểm tra hành vi và image label

```bash
docker run --rm --network none "source-image-lab:$SHORT_A"

docker image inspect "source-image-lab:$SHORT_A" \
  --format 'ImageID={{.Id}} Revision={{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Kỳ vọng:

```text
hello-from-commit-A
Revision=<full Git commit SHA A>
```

`--network none` cho thấy ứng dụng demo không cần network để thực thi. Đây không phải cấu hình hợp lý cho mọi API/worker thật; sử dụng network theo nhu cầu và threat model.

**Quan trọng:** `docker image inspect .Id` thường là local image config digest, không nhất thiết bằng **registry manifest/index digest** mà CI sẽ ghi sau `--push`. Label revision chỉ là metadata do builder ghi, **không có tác dụng ký hoặc bảo đảm identity**.

## 7. Lab B — Tạo commit B, build image khác và đối chiếu A/B

### 7.1. Chỉ thay đổi source code có chủ đích

Sửa nội dung `app.py` thành:

```python
print("hello-from-commit-B")
```

Sau đó:

```bash
git diff -- app.py
git add app.py
git -c user.name="Docker Lab" \
    -c user.email="lab@example.invalid" \
    commit -m "lab: source B"

REV_B=$(git rev-parse HEAD)
SHORT_B=$(git rev-parse --short=12 HEAD)
printf 'Revision B: %s\n' "$REV_B"
test "$REV_A" != "$REV_B"
```

Lệnh `test` xác nhận commit mới khác commit A; nếu lệnh fail, kiểm tra repository và bước commit, không gắn image tag B với code chưa commit.

### 7.2. Build B và kiểm tra output

```bash
test -z "$(git status --porcelain --untracked-files=all)"

docker build \
  --build-arg SOURCE_COMMIT="$REV_B" \
  -t "source-image-lab:$SHORT_B" \
  .

docker run --rm --network none "source-image-lab:$SHORT_B"

docker image inspect "source-image-lab:$SHORT_B" \
  --format 'ImageID={{.Id}} Revision={{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Kỳ vọng `hello-from-commit-B` và label revision bằng `REV_B`.

### 7.3. Đặt hai image cạnh nhau

```bash
printf 'A: %s\nB: %s\n' "$REV_A" "$REV_B"

docker run --rm --network none "source-image-lab:$SHORT_A"
docker run --rm --network none "source-image-lab:$SHORT_B"

docker image ls --filter reference='source-image-lab:*'
```

| Image local | Source trong lab | Hành vi mong đợi |
|---|---|---|
| `source-image-lab:$SHORT_A` | Commit A | In `hello-from-commit-A` |
| `source-image-lab:$SHORT_B` | Commit B | In `hello-from-commit-B` |

Hai image names gắn với **hai trạng thái source được commit khác nhau**. Nhưng tên tag vẫn là local alias có thể retag. Khi triển khai production, phải chốt image digest sau push và ràng buộc digest với commit trong release record, không dựa vào tên tag một mình.

### 7.4. Quay lại đúng commit A để build lại

Chỉ thực hiện trên repository lab khi working tree sạch:

```bash
git switch --detach "$REV_A"
test "$(git rev-parse HEAD)" = "$REV_A"
test -z "$(git status --porcelain --untracked-files=all)"

docker build \
  --build-arg SOURCE_COMMIT="$REV_A" \
  -t "source-image-lab:rebuild-A" \
  .

docker run --rm --network none source-image-lab:rebuild-A
git switch main
```

Hành vi mong đợi vẫn là `hello-from-commit-A`. **Không khẳng định image ID/digest phải giống 100%** chỉ vì checkout A: tag base image và build metadata có thể đã thay đổi giữa các lần build. Muốn kiểm tra bit-for-bit reproducibility phải kiểm soát thêm toàn bộ đầu vào ở phần 5.

Lệnh `git switch main` đưa working tree về branch chính; biến shell `REV_A`, `REV_B` chỉ tồn tại trong terminal hiện tại. Nếu đóng terminal, có thể tìm lại commits bằng `git log`.

### 7.5. Không cần xóa tài nguyên ngoài phạm vi lab

Nếu muốn dọn riêng các tag image của lab, chỉ làm sau khi xác nhận không container nào khác đang dùng các image đó:

```bash
docker image ls --filter reference='source-image-lab:*'

# Chỉ khi ba tag thuộc lab và không còn cần cho bài kiểm tra:
# docker image rm "source-image-lab:$SHORT_A"
# docker image rm "source-image-lab:$SHORT_B"
# docker image rm source-image-lab:rebuild-A
```

Không chạy `docker system prune -a` hay `docker image prune -a` chỉ để dọn một bài tập: chúng có phạm vi rộng và có thể xóa cache/image của công việc khác.

## 8. Lab C — Vì sao label commit không đủ bảo đảm nguồn gốc

Hãy giả định một người cố ý truyền sai biến:

```bash
# Chỉ minh họa RỦI RO; không dùng image tạo theo cách này để phát hành.
# Working tree hiện ở main/commit B sau Lab B.
docker build \
  --build-arg SOURCE_COMMIT="$REV_A" \
  -t source-image-lab:mislabelled \
  .
```

Trong trường hợp này, Docker build context chứa code B nhưng label lại có thể nói rằng source là commit A. Vì `SOURCE_COMMIT` chỉ là một chuỗi được cung cấp cho Dockerfile, **nó không tự được đối chiếu với Git**.

Để nhìn thấy sự lệch:

```bash
docker run --rm --network none source-image-lab:mislabelled
docker image inspect source-image-lab:mislabelled \
  --format 'Revision={{index .Config.Labels "org.opencontainers.image.revision"}}'
```

Một output kiểu:

```text
hello-from-commit-B
Revision=<SHA-A>
```

chứng minh **label bị giả/sai hoàn toàn có thể tồn tại**. OCI label hữu ích cho truy vết/debug, nhưng để tin cậy cần:

- CI được bảo vệ và checkout **đúng event SHA**.
- Guard working tree/context và source policy.
- Provenance attestation gắn subject với image digest, builder/source commit.
- Xác minh identity/signature/provenance theo trust policy.
- So sánh artifact được deploy với release digest đã được phê duyệt.

Không gửi image mislabelled lên production registry. Nếu dọn, chỉ xóa tag riêng của lab khi an toàn.

## 9. Từ lab local sang CI: pipeline cần cố định những gì?

```mermaid
flowchart TD
    A["CI event: expected commit SHA"] --> B["Checkout đúng commit"]
    B --> C{"HEAD khớp và worktree sạch?"}
    C -->|"Không"| X["Fail pipeline"]
    C -->|"Có"| D["Controlled Docker build context"]
    D --> E["Pin base image / dependency inputs"]
    E --> F["Buildx build + tests"]
    F --> G{"Tests/security gate đạt?"}
    G -->|"Không"| X
    G -->|"Có"| H["Push image một lần lên registry"]
    H --> I["Lấy OCI digest sau push"]
    I --> J["Verify provenance/signature theo policy"]
    J --> K{"Commit, subject digest, builder đúng?"}
    K -->|"Không"| X
    K -->|"Có"| L["Deploy repository@sha256:digest"]
    L --> M["Smoke test và lưu release evidence"]
```

### 9.1. Source SHA phải đến từ một sự kiện đáng tin

CI provider thường có biến cho commit đang build, nhưng ý nghĩa biến có thể khác giữa push, pull request, merge queue và tag release. Ví dụ một PR job có thể checkout **synthetic merge commit** thay vì head commit của contributor. Phải xác định rõ **artifact nào được phê duyệt**.

Nguyên tắc:

- Push/release job: dùng SHA của commit/ref đã được duyệt.
- PR test: chạy với mã không đáng tin trong sandbox, **không cấp quyền push production hoặc signing identity production**.
- Tag release: resolve tag về commit, kiểm tra ref protection/chữ ký khi policy yêu cầu.
- Merge queue: hiểu commit được test là merge result hay branch head, không ghi sai provenance.

Một pipeline không nên sử dụng cùng token push registry cho mọi sự kiện PR không đáng tin.

### 9.2. Build, test và deploy phải cùng tham chiếu artifact

Anti-pattern thường gặp:

```text
CI A: build source commit X → test image:latest
CI B: checkout branch main (lúc này commit Y) → build image:latest
Deploy: pull image:latest (có thể là Z)
```

Điều này khiến “đã test” không chứng minh image đang chạy là image đã test.

Thiết kế tốt:

```text
Source commit X
   ↓
Build/push artifact digest D
   ↓
Pull/test đúng digest D
   ↓
Approve release digest D
   ↓
Deploy đúng digest D
```

Nếu cần test image trước khi push, có thể chạy test trong builder/local store và sau đó publish **chính artifact đó** theo khả năng hệ thống. Nếu một bước khác **rebuild lại từ source**, cần coi output là artifact mới và xác minh digest/test liên quan; không giả định hai lượt build luôn bit-identical.

### 9.3. Version hiển thị và content identity nên tồn tại song song

Bạn có thể đặt tag như `1.4.2` hoặc `git-<short-SHA>` để con người dễ tìm. Nhưng sau publish, deployment manifest nên gắn:

```text
registry.example.com/team/orders-api@sha256:<DIGEST_THUC_DA_VERIFY>
```

Hoặc chứa cả tag mô tả:

```text
registry.example.com/team/orders-api:git-abc123...@sha256:<DIGEST_THUC>
```

**Digest** quyết định nội dung khi registry resolve reference theo digest; tag là phần mô tả. Cấu hình registry có immutable tags có ích, nhưng không thay chữ ký, provenance, authorization hoặc retention policies.

## 10. Mẫu pipeline build và publish từ một commit đã xác định

Đoạn shell dưới đây là **mẫu bước release dành cho một CI runner có quyền được cấp phát**. Nó không phải script cần chạy trên laptop ở phần lab vì còn các biến, registry credentials và chính sách tổ chức phải cung cấp.

### 10.1. Đầu vào được CI thiết lập

| Biến | Ai cung cấp? | Cần kiểm tra |
|---|---|---|
| `EXPECTED_COMMIT` | CI event/release approval | **Full commit SHA** tương ứng nguồn đã được phép phát hành |
| `IMAGE_REPO` | CI config đã review | Registry/repository được phê duyệt, không lấy nguyên từ PR input |
| Registry credentials | Secret manager/OIDC/job identity | Quyền push đúng repository, vòng đời ngắn nhất có thể |
| Buildx builder | Runner setup đáng tin | Platform, network, provenance support, isolation |
| Dockerfile/context | Git checkout đã xác minh | Không chứa input ngoài Git ngoài danh sách cho phép |

Một script mẫu có thể như sau:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Những biến này phải có từ CI job đã được phê duyệt.
test -n "$EXPECTED_COMMIT"
test -n "$IMAGE_REPO"

# Bước checkout phải được thực hiện TRƯỚC script này.
ACTUAL_COMMIT=$(git rev-parse HEAD)
test "$ACTUAL_COMMIT" = "$EXPECTED_COMMIT"
test -z "$(git status --porcelain --untracked-files=all)"

# Không tự chọn branch HEAD mới nhất nếu event SHA khác.
SHORT=$(git rev-parse --short=12 HEAD)
TAG="git-$SHORT"

# Lưu metadata ngoài Docker build context; xóa file tạm khi job kết thúc.
META_FILE=$(mktemp)
trap 'rm -f "$META_FILE"' EXIT

# Nếu Buildx/registry hỗ trợ, tạo provenance và SBOM cùng image.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg SOURCE_COMMIT="$ACTUAL_COMMIT" \
  --label "org.opencontainers.image.revision=$ACTUAL_COMMIT" \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file "$META_FILE" \
  --tag "$IMAGE_REPO:$TAG" \
  --push \
  .

# jq phải có sẵn trong CI runner.
DIGEST=$(jq -er '."containerimage.digest"' "$META_FILE")
case "$DIGEST" in
  sha256:*) ;;
  *) echo "Invalid/missing registry digest" >&2; exit 1 ;;
esac

PINNED_IMAGE="$IMAGE_REPO@$DIGEST"
printf 'Commit: %s\nImage: %s\n' "$ACTUAL_COMMIT" "$PINNED_IMAGE"

# Kiểm tra object vừa publish còn truy xuất được trên registry.
docker buildx imagetools inspect "$PINNED_IMAGE"
```

**Chú ý:**

1. Mẫu này cần Bash, Git, Docker Buildx, `jq`, registry hỗ trợ push và BuildKit có khả năng tạo attestations; **không chạy nguyên văn khi chưa thiết lập identity và repository thật**.
2. `--platform linux/amd64,linux/arm64` cần builder hỗ trợ multi-platform; nếu dự án chỉ hỗ trợ một platform đã test, dùng đúng một platform đó.
3. `--metadata-file` tạo file metadata về build; khóa `containerimage.digest` thường ghi output digest khi exporter trả về thông tin tương ứng, nhưng phải **fail nếu không có**, không tự suy từ tag hoặc local `.Id`.
4. `--provenance` và `--sbom` **yêu cầu tạo metadata**, không tự chứng minh metadata đã được ký bởi signer được production tin cậy.
5. Trong ví dụ, `META_FILE` được tạo ở thư mục tạm ngoài Git build context và tự dọn khi job kết thúc; CI cần **lưu digest cùng release record** trước khi file tạm bị xóa. Nếu tổ chức lưu metadata làm artifact audit, ghi vào kho dành riêng có kiểm soát và không để file build output vô tình trở thành đầu vào bản build tiếp theo.
6. Không truyền secret qua `--build-arg`; build arguments và provenance metadata có thể bị lộ. `SOURCE_COMMIT` là thông tin release công khai, không phải credential.

### 10.2. Vì sao phải lấy digest sau `--push`?

Local image ID (`.Id`/config digest) và remote **manifest/index digest** không phải cùng một giá trị trong mọi trường hợp. Với multi-platform image, registry thường lưu index tham chiếu nhiều platform manifests. Quá trình copy qua mirror hoặc chuyển media type cũng có thể tạo manifest digest khác.

Nguồn quyết định triển khai là **digest trên registry đích**. Vì vậy:

```text
CI builds source commit X
         ↓
push registry.example.com/team/api:git-abc123
         ↓
Registry reports sha256:D
         ↓
Release record = (X, D, platform set, metadata/verifications)
         ↓
Deploy registry.example.com/team/api@sha256:D
```

Không nên dùng `git rev-parse HEAD` làm tên digest image hoặc lấy `docker image inspect .Id` rồi ghép thành `repo@sha256:...` mà chưa kiểm tra manifest/index thực.

### 10.3. Build once, promote by digest

Một mô hình có thể kiểm toán là **build một lần**, test artifact được publish, sau đó promote **cùng digest** từ development → staging → production (hoặc giữ nguyên digest qua các environment cùng registry).

Nếu phải copy image sang registry khác, cần:

- Xác minh rằng registry đích giữ đúng manifest/index bytes hoặc ghi nhận **digest mới** nếu có chuyển đổi.
- Chuyển/định vị đúng chữ ký, attestations và SBOM gắn với artifact liên quan.
- Verify lại subject digest trên registry đích.
- Không coi `tag` có cùng text ở hai registries là proof of equality.

**Build once không có nghĩa runtime config giống nhau.** Các environment vẫn có secrets, network, volume và feature flags khác; phải kiểm thử riêng những khác biệt có ảnh hưởng hành vi.

## 11. Ví dụ tích hợp với một workflow CI có kiểm soát

Một pipeline tiêu chuẩn thường có các pha:

| Pha | Công việc | Đầu ra có thể kiểm tra |
|---|---|---|
| Source | Checkout exact event commit, validate protected ref và clean tree | `source_commit` + repository identity |
| Validate | Lint/test source, kiểm tra Dockerfile, lockfile, secrets | Test exit code và log kết quả |
| Build | BuildKit/Buildx với platform và inputs đã chốt | Image/attestation theo capability |
| Publish | Push artifact bằng identity có quyền đúng repo | Registry digest, image index/manifests |
| Verify | Xác thực signer, provenance, subject, commit/builder | Kết quả policy PASS/FAIL |
| Test artifact | Pull/run **đúng digest được publish** | Test hành vi và runtime security invariants |
| Promote | Ghi manifest deploy dùng `@sha256` | Release approval và immutable reference |
| Observe | Smoke test, health, logs, rollback plan | Evidence sau triển khai |

### 11.1. Một workflow không nên tin dữ liệu PR để quyết định publish target

Nếu job nhận một pull request từ người ngoài, người gửi có thể thay Dockerfile, shell scripts hoặc CI configuration trong branch đó. **Không cấp private signing key, long-lived registry push token hoặc quyền sửa production deployment cho job chạy mã không đáng tin**.

Mô hình tách:

```mermaid
flowchart LR
    P["Pull request / untrusted code"] --> T["Sandbox build + test only"]
    T --> R["Review + merge / protected release ref"]
    R --> B["Trusted release builder"]
    S["Scoped registry identity"] --> B
    B --> I["Signed/attested image + digest"]
    I --> G["Policy gate"]
    G --> D["Deploy after approval"]
```

Giới hạn `permissions` của workflow, phân tách runners, quản lý secrets qua OIDC hoặc secret manager và tránh cơ chế “untrusted PR code chạy trong privileged Docker socket của máy dùng chung”.

### 11.2. Ví dụ workflow logic dạng pseudo-YAML

Đây là **pseudo-YAML mô tả pipeline**, không phải cú pháp chuẩn của một CI provider cụ thể:

```yaml
trigger:
  event: protected-release
  commit: exact-event-commit

jobs:
  verify-source:
    steps:
      - checkout-exact-commit
      - assert-head-equals-event-sha
      - assert-clean-context
  build:
    needs: [verify-source]
    steps:
      - run-source-tests
      - build-with-pinned-inputs
      - push-image-and-record-digest
  verify-artifact:
    needs: [build]
    steps:
      - verify-signature-and-provenance
      - assert-attestation-subject-and-commit
      - pull-and-test-published-digest
  deploy:
    needs: [verify-artifact]
    approval: production-release-policy
    steps:
      - use-digest-not-floating-tag
      - run-smoke-tests-and-save-evidence
```

Một GitHub Actions, GitLab CI, Jenkins, Tekton hoặc hệ thống khác sẽ cần **schema và credentials riêng**. Khi hiện thực hóa, pin versions/commit SHAs của workflow actions/plugins theo policy, kiểm tra identity và quyền phù hợp; không copy pseudo-YAML rồi kỳ vọng CI tự hiểu.

### 11.3. Vì sao phải kiểm tra lại artifact sau publish?

Giả sử test trong job A chạy image local `team/api:latest`. Job B build lại và push tag này. Job deploy chỉ chạy `team/api:latest`. Dù mọi job báo xanh, production có thể nhận bytes chưa được test.

Giải pháp là **truyền digest giữa jobs như một output bất biến** và kiểm thử artifact bằng digest đó:

```bash
# TEMPLATE: đặt PINNED_IMAGE = repository@sha256:<digest-thực>
docker pull "$PINNED_IMAGE"
docker image inspect "$PINNED_IMAGE" \
  --format 'LocalID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

Không lấy việc pull thành công làm thay thế unit/integration/security tests. Trên production, cần test theo đường ingress và cấu hình thực, không chỉ `docker run` in một dòng chữ.

## 12. OCI image labels và provenance: có ích nhưng không giống nhau

OCI có một số nhãn được dùng rộng rãi để mô tả image:

```dockerfile
ARG SOURCE_COMMIT=unknown
ARG SOURCE_URL=unknown
LABEL org.opencontainers.image.revision="$SOURCE_COMMIT"
LABEL org.opencontainers.image.source="$SOURCE_URL"
LABEL org.opencontainers.image.title="orders-api"
```

Ví dụ trên phù hợp khi `SOURCE_COMMIT` và `SOURCE_URL` đã được CI xác minh. Nếu người dùng tự chạy:

```bash
docker build \
  --build-arg SOURCE_COMMIT="fake-source-sha" \
  -t orders-api:fake .
```

thì image hoàn toàn có thể chứa label giả. **Label không phải chữ ký số**.

### 12.1. Chuỗi bằng chứng đáng tin cần gì?

```text
Image registry digest
       ├── OCI labels: human-readable revision/source claims
       ├── Signature: identity/key ký artifact hoặc attestation
       ├── Provenance: builder, source commit, materials, subject
       ├── SBOM: package/component inventory
       └── CI/test policy: release đã được phép deploy
```

Để dùng provenance làm gate, verifier phải:

1. Xác minh signature/certificate identity theo trust root.
2. So sánh **subject digest** của attestation với digest sẽ deploy.
3. So sánh source repository/commit với release được duyệt.
4. So sánh builder/workflow với allowlist của tổ chức.
5. Xác nhận attestation schema/type, dependencies và parameters phù hợp policy.
6. Không cho phép không có metadata hoặc metadata không kiểm chứng tự động trở thành PASS.

Attestation chỉ **tự khai báo claim** nếu thiếu trust chain. Một chữ ký hợp lệ của danh tính không được cho phép cũng phải bị policy từ chối.

### 12.2. Buildx provenance không tự bảo đảm build tái lập

`--provenance=mode=min` và `--provenance=mode=max` yêu cầu builder tạo các mức metadata khác nhau khi hỗ trợ, nhưng:

- Metadata có thể tiết lộ build parameters; tránh secrets trong `ARG`.
- Không phải mọi exporter/image store/registry đều bảo toàn hoặc cho phép truy xuất attestations.
- Mỗi provenance statement phải được liên kết với **đúng subject** và xác minh identity.
- Một build có provenance hợp lệ vẫn có thể không bit-reproducible hoặc chứa CVE.

SBOM và vulnerability scanning trả lời những câu hỏi khác provenance. Chúng bổ sung cho việc kiểm tra nguồn gốc chứ không thay nó.

## 13. Triển khai image đúng digest trong Docker Compose

Sau khi pipeline đã publish/verify artifact, môi trường deploy nên sử dụng immutable reference:

```yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:<DIGEST_DA_DUYET>
    restart: unless-stopped
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    ports:
      - "127.0.0.1:8080:8080"
```

Đây là **template**, không chạy nguyên văn khi chưa có registry, digest và application phù hợp. `read_only`, `cap_drop: ALL` và user/runtime policies phải được kiểm thử với ứng dụng; không phải mọi workload đều có thể áp dụng y hệt.

### 13.1. Không sửa chỉ mỗi tag rồi kỳ vọng image thay đổi an toàn

Đối với một rollout:

1. CI xuất `IMAGE_REPO@sha256:DIGEST`.
2. Release owner kiểm tra digest đó được test và được phép phát hành.
3. Manifest Compose/GitOps dùng đúng digest.
4. `docker compose config` xác nhận image reference sau nội suy.
5. `docker compose pull` lấy artifact theo đúng digest.
6. `docker compose up -d` áp dụng thay đổi service khi cần recreate.
7. Quan sát container thực, smoke tests, health, logs và rollback criteria.

`docker compose restart` khởi động lại container hiện có, **không bảo đảm lấy image digest mới hoặc thay đổi config**. `docker compose up -d` có thể recreate khi phát hiện thay đổi image/config; người vận hành vẫn cần xác minh behavior.

### 13.2. Release record cần ghi đủ cặp nguồn → artifact

| Trường | Vai trò |
|---|---|
| Repository URL / project | Xác định nguồn mã chính thức |
| Full Git commit SHA | Xác định snapshot nguồn |
| Git tree / submodule revisions (nếu dùng) | Khẳng định phạm vi source |
| CI workflow/run ID | Dẫn đến build job và approval |
| Dockerfile/context revision | Giải thích nội dung build |
| Base image/dependency policy | Kiểm soát input ngoài Git |
| Builder/toolchain/platform | Giải thích khác biệt build giữa runners |
| OCI image digest / index digest | Artifact thực trên registry |
| Signature/provenance verification | Xác minh publisher, source, builder, subject |
| Test/scan results | Bằng chứng chất lượng và policy |
| Deployed digest mỗi environment | Xác nhận production chạy artifact được duyệt |
| Rollback digest + data compatibility | Khôi phục theo artifact cụ thể |

Một bảng release chỉ chứa `app:v1.4.2` mà không có commit/digest làm cho việc điều tra incident nhiều tháng sau khó khăn hơn nhiều.

### 13.3. Rollback theo digest, không theo tag có thể trôi

Ví dụ rollout D2 lỗi nhưng D1 vẫn được phép:

```text
Release R1: commit A → digest D1 (đã test)
Release R2: commit B → digest D2 (bị rollback)
Rollback:   redeploy digest D1 theo approval
```

Không mặc định `v1.4.1` còn trỏ tới bytes cũ. Cũng không tự kết luận rollback image đủ khôi phục database schema/volume sau khi có migration dữ liệu. Cần runbook tương thích config và dữ liệu.

## 14. Build reproducibility: kiểm tra có hệ thống thay vì đoán từ digest

### 14.1. So sánh hành vi khác so sánh từng byte

Ví dụ hai builds từ cùng commit A đều in `hello-from-commit-A`. Đây là kiểm tra **behavioral equivalence** nhỏ trong lab. Chưa thể kết luận hai images có cùng digest, vì:

- Base image tag có thể đã được cập nhật.
- BuildKit, compression hoặc metadata timestamp có thể khác.
- File ownership, mode, locale hoặc thứ tự đóng gói layer có thể khác.
- Network dependency được tải lại có thể thay đổi.
- Buildx có thể xuất **manifest/index media types** khác theo exporter/registry.

Muốn đánh giá tái lập, cần chỉ rõ **artifact level**:

1. File binary nằm trong container có checksum giống không?
2. Root filesystem/layers có nội dung tương đương không?
3. Image config digest có giống không?
4. OCI manifest digest có giống không?
5. Multi-platform index digest có giống không?

Một kết quả không giống ở cấp 5 chưa chắc cấp 1 đã khác; ngược lại cùng checksum binary không đảm bảo cả image đã được tạo từ nguồn đáng tin.

### 14.2. Source date epoch và thời gian build

Một số toolchain và BuildKit hỗ trợ cơ chế như `SOURCE_DATE_EPOCH` để chuẩn hóa timestamp hoặc làm đầu vào deterministic. Tuy nhiên **chỉ đặt biến này không thể bảo đảm 100% reproducibility**: compiler flags, filesystem metadata, package archives và các lệnh tải từ mạng vẫn có thể tạo khác biệt.

Thử nghiệm reproduction nên chạy **trên hai runners sạch** theo cùng build input policy, so sánh digests/chỉ số được thiết kế, và ghi lại khác biệt. Khi không bit-identical, điều tra từng lớp input thay vì chỉ tắt cache hoặc thêm một env var.

### 14.3. Cache đúng là tối ưu, cache sai kỳ vọng là vấn đề input

BuildKit cache dùng để tránh làm lại những bước mà input/cache key cho phép tái sử dụng. Cache không mặc định sai chỉ vì một layer cũ xuất hiện trong build output.

Các câu hỏi khi nghi stale image:

- File mới có thực sự ở build context hay bị `.dockerignore` loại?
- Dockerfile `COPY` có tham chiếu đúng path và đúng stage?
- Build context là `.`, remote Git repo hay một thư mục khác?
- Có bước `RUN curl .../latest` hoặc đọc external state **không được mô tả như input**?
- CI đang pull lại một tag cũ thay vì digest vừa build?
- Container đã recreate với artifact mới hay chỉ `restart`?

`--no-cache` hữu ích để **chẩn đoán** một số tình huống, nhưng không giải quyết gốc rễ của build không có inputs cố định.

### 14.4. Xác minh source snapshot khi có input ngoài Git

Nếu có code generator, submodules, LFS, vendored dependencies hoặc file cấu hình được CI tạo:

| Loại đầu vào | Cách ghi nhận và thử lại |
|---|---|
| Source commit | Full SHA, repository identity, protected release ref |
| Submodule | Exact pinned commits và quyền fetch |
| Git LFS | Pointer object + resolved content hash |
| Generated code | Generator version, input hash, deterministic process |
| Secret mounts | Dấu vết loại secret/identity (không ghi value) và policy sử dụng |
| Dependencies | Lockfiles, checksums, mirror/registry identity |
| Base image | Manifest/index digest và platform |
| Build environment | Builder image/version, platform, flags, allowed env |

Đừng ghi secret value vào provenance để “đủ evidence”; chỉ lưu danh tính/loại secret hoặc policy phù hợp, và kiểm chứng nguồn cấp. Các output chứa thông tin nhạy cảm phải được kiểm soát truy cập theo mục đích.

## 15. Security controls cho pipeline build từ commit cố định

### 15.1. Chốt commit phải đi cùng quyền duyệt release

Một SHA đầy đủ giúp nhận diện snapshot, nhưng kẻ tấn công có thể đưa commit độc hại vào repository nếu quyền branch/ref hoặc workflow bị xâm nhập. Vì vậy:

- Bảo vệ branch/tag phát hành và yêu cầu code review phù hợp.
- Hạn chế quyền sửa workflow, Dockerfile, build scripts và dependency lockfiles.
- Không tự động tin forks/untrusted PRs để lấy release credentials.
- Ghi run ID, repository, event commit, source policy và người phê duyệt.
- Có cách thu hồi một digest/release đã bị phát hiện không đáng tin.

### 15.2. Không để commit SHA trở thành kênh injection

Commit SHA từ Git thông thường là chuỗi hash theo định dạng được kiểm chứng, nhưng các giá trị từ workflow inputs, PR title/branch names và repository variables có thể do người ngoài kiểm soát.

Không chèn trực tiếp input không đáng tin vào shell code qua string interpolation tùy tiện. Truyền vào environment/arguments đã được trích dẫn phù hợp, validate pattern của image tag và repository, và tránh sử dụng input của PR làm shell command hoặc Dockerfile path không được kiểm soát.

### 15.3. Bảo vệ image registry và provenance

- Push chỉ từ trusted release jobs tới repository được phê duyệt.
- Deploy identity chỉ có quyền `pull` những repositories cần thiết.
- Tránh dùng password/token dạng plaintext trong `docker login -p`; dùng stdin/credential helper/secret manager.
- Nếu ký image, bảo vệ signing identity/key và kiểm tra subject digest.
- Lưu/publish provenance và SBOM theo toolchain/registry hỗ trợ; verify thực bằng policy.
- Registry retention phải giữ được manifests/blobs và metadata cần rollback/audit.
- Theo dõi tag overwrite, artifact deletion và bất thường access nếu registry cung cấp audit logs.

### 15.4. Xây image từ Git không thay các yêu cầu runtime

Một image có nguồn gốc hợp lệ vẫn có thể chứa lỗ hổng hoặc chạy quá đặc quyền. Sau khi xác minh source/digest, tiếp tục kiểm tra:

- Runtime user non-root nếu workload hỗ trợ.
- Giới hạn capabilities, read-only rootfs và mounts tối thiểu.
- Không gắn Docker socket hoặc host paths nhạy cảm tùy tiện.
- Secret delivery và network policy.
- Resource limits, healthcheck, graceful shutdown và quan sát.

**Supply-chain provenance chứng minh điều kiện nguồn gốc theo policy, không bảo đảm container tự an toàn trong production.**

## 16. Troubleshooting khi image không khớp source commit

| Triệu chứng | Giả thuyết ưu tiên | Cách xác minh / khắc phục |
|---|---|---|
| Label ghi commit A nhưng code chạy như B | Label truyền sai, build context đã sửa hoặc source fetch lại | Đối chiếu event SHA, `git rev-parse HEAD`, worktree, code trong artifact |
| Pipeline chạy hai lần cùng branch cho output khác | Branch tiến, base tag/deps trôi, toolchain khác | Chốt commit, base digest, lockfile, builder/platform |
| `git status` clean nhưng image chứa file không thuộc Git | File ignored vẫn nằm trong Docker context | Rà soát `.dockerignore` và input snapshot |
| Build không thấy source thay đổi | Context sai thư mục, `.dockerignore` chặn, cache/stage sai | Log build context, `COPY`/multi-stage và expected files |
| `git checkout <sha>` báo object không tồn tại | Shallow clone/fetch thiếu commit hoặc không đúng remote | Fetch exact approved commit, kiểm tra reachability |
| Release tag trỏ commit khác giữa runners | Tag bị di chuyển hoặc remote/ref policy khác | Resolve full SHA, protected/signed tag policy |
| PR job build merge commit nhưng label head SHA | Không hiểu CI event semantics | Ghi đúng commit checkout, nguồn PR và merge result |
| Dockerfile dùng `FROM image:latest` và rebuild khác | Base image mutable | Pin digest và cập nhật có review |
| Same source, different image ID | Timestamp, dependencies, builder/platform, labels | So sánh artifact level và inputs; đừng kết luận ngay code sai |
| Metadata digest trống sau push | Exporter/builder/tool version không cung cấp field như kỳ vọng | Kiểm tra build output, registry descriptor; fail release gate |
| Image ID local khác remote digest | Config ID khác manifest/index digest | `buildx imagetools inspect` remote và release metadata |
| Buildx image có `unknown/unknown` platform | Attestation descriptor hoặc metadata OCI | Phân loại descriptor thay vì deploy như ứng dụng |
| `docker pull` theo digest báo manifest unknown | Repo sai, digest bị GC, registry mirror/copy đổi descriptor | Kiểm tra registry đích, retention, digest thực |
| `exec format error` trên node arm64 | Build/push thiếu arm64 manifest hoặc binary sai kiến trúc | Kiểm tra platform index, test trên node target |
| Docker Compose vẫn chạy image cũ | Chỉ `restart` hoặc YAML chưa thay digest/recreate | `docker compose config`, inspect container và `up -d` đúng project |
| App local test pass, production fail | Runtime env/secret/network/volume khác | Test publish artifact + deployment contract, không chỉ build |
| Registry tag có cùng tên nhưng manifest khác | Tag đã overwrite hoặc mirror đổi content | Pin/verify digest sau push, policy immutability |
| SBOM/provenance không có sau `--load`/archive | Image store/export path không giữ metadata đầy đủ | Dùng registry-compatible exporter/discovery được hỗ trợ |
| Không thể xây lại digest giống hệt | Không deterministic, metadata/archives khác | Kiểm soát timestamp, dependencies, toolchain; đo đúng artifact level |
| CI phát hiện token trong build logs | Secret truyền qua ARG, echo hoặc copied context | Revoke/rotate token, sửa secret injection và scanning |
| Publish từ untrusted PR thành công | Quyền CI/registry quá rộng, workflow trigger sai | Thu hồi quyền, audit artifact, tách release job và review |

### 16.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Image không đúng source mong đợi"] --> B{"Đúng CI event SHA?"}
    B -->|"Không"| C["Sửa checkout/ref và event semantics"]
    B -->|"Có"| D{"HEAD trùng, context sạch?"}
    D -->|"Không"| E["Kiểm tra git status, ignored files, .dockerignore"]
    D -->|"Có"| F{"Base/deps/builder được chốt?"}
    F -->|"Không"| G["Pin inputs, toolchain, platform"]
    F -->|"Có"| H{"Image digest sau push được ghi?"}
    H -->|"Không"| I["Xem exporter/metadata và registry"]
    H -->|"Có"| J{"Provenance subject/source/identity đúng?"}
    J -->|"Không"| K["Reject release, điều tra build identity"]
    J -->|"Có"| L{"Deploy chạy đúng digest và tests đạt?"}
    L -->|"Không"| M["So sánh Compose config, runtime, rollback"]
    L -->|"Có"| N["Lưu release evidence và theo dõi"]
```

## 17. Runbook xác minh release trước và sau triển khai

| Pha | Hành động | Bằng chứng tối thiểu |
|---|---|---|
| Preflight | Xác định CI event, repository, protected ref, commit SHA | Repo identity + expected commit |
| Checkout | Verify `HEAD` và worktree sạch, kiểm soát input ngoài Git | Actual commit, context metadata |
| Build | Dùng Dockerfile/base/deps/platform đã review | Build logs, builder/toolchain, test |
| Publish | Push bằng identity scoped, không ghi đè artifact chưa được duyệt | Registry digest thật |
| Verify | Chữ ký/provenance/SBOM/scan theo release policy | Subject digest, signer, source, builder, results |
| Test artifact | Pull/run đúng image digest được publish | Unit/integration/smoke results |
| Deploy | Cập nhật manifest `@sha256`, rollout có kiểm soát | Config, container image identity |
| Observe | Health/readiness, logs/metrics, data/security invariants | Timestamped post-deploy evidence |
| Rollback | Dùng digest trước đó đã được phê duyệt khi cần | Rollback digest, data compatibility |
| Post-release | Lưu release record và action items | Source → digest → environment mapping |

### 17.1. Checklist trước khi phát hành

1. Đã xác định **full Git commit SHA** từ CI event được phê duyệt?
2. Đã checkout và verify `HEAD` đúng commit, không tự cập nhật branch tip?
3. Đã kiểm tra Git working tree và ignored/untracked files trong context?
4. Đã bảo vệ ref, workflow, Dockerfile và dependency lockfiles?
5. Đã ghi submodule/LFS/generated code inputs nếu có?
6. Đã kiểm tra `.dockerignore` không để lộ `.env`, private key hoặc file thừa?
7. Đã pin base image digest/lock dependencies theo policy?
8. Đã ghi builder/platform/toolchain versions và build parameters không nhạy cảm?
9. Đã dùng CI identity chỉ đủ quyền `push` vào đúng repository?
10. Đã tránh cung cấp credentials đặc quyền cho untrusted PR?
11. Đã chạy tests và security scans phù hợp trước approval?
12. Đã lấy **manifest/index digest sau push** từ registry, không nhầm local image ID?
13. Đã kiểm tra platforms được publish và được test?
14. Đã verify attestation subject, signer identity, source commit, builder/workflow theo policy?
15. Đã kiểm thử artifact thực theo digest, không rebuild một image khác rồi coi là đã test?
16. Đã lưu cặp `source commit → image digest` và release/run ID?
17. Đã cập nhật deployment manifest dùng `@sha256`, không dùng floating `latest`?
18. Đã có smoke test, health, resource/data/security checks sau rollout?
19. Đã có rollback digest và đánh giá database/schema compatibility?
20. Đã có retention/registry mirror và cơ chế truy vết khi xuất hiện CVE hoặc incident?

### 17.2. Điều gì được coi là hoàn thành?

Một release có thể xem là **đã xác minh** khi:

- Source revision được biết rõ và đáp ứng release policy.
- Image output đã có registry digest cụ thể.
- Các bằng chứng nguồn gốc/chữ ký/kiểm thử yêu cầu đã qua.
- Deployment thực chạy đúng digest/platform và có hành vi phù hợp.
- Dữ liệu và security invariants không bị phá khi rollout.
- Có đường rollback và record cho incident response.

**Không nên đóng mục CI/CD integration chỉ vì lệnh `docker build` trả exit code 0.** Đó mới là một bước của quá trình.

## 18. Câu hỏi tự kiểm tra

1. Vì sao `docker build -t app:latest .` không đủ để biết chính xác source revision?
2. Branch `main` và full commit SHA khác nhau thế nào khi CI chạy trễ?
3. Git tag `v1.4.2` có được bảo đảm bất biến chỉ vì tên trông giống version không?
4. `git rev-parse HEAD` chứng minh điều gì và chưa chứng minh điều gì?
5. Git commit SHA, Git tree và Docker build context khác nhau ở điểm nào?
6. Tại sao `git status --porcelain` clean vẫn có thể đưa tệp ignored vào image?
7. `.gitignore` và `.dockerignore` khác chức năng gì?
8. Nếu Dockerfile ở `infra/Dockerfile` nhưng context đặt sai thư mục, có thể xảy ra lỗi gì?
9. Vì sao CI event commit phải được kiểm tra lại với actual `HEAD`?
10. Khi build pull request, CI checkout merge commit hay head commit có ảnh hưởng metadata không?
11. Trong lab, vì sao image A in khác image B?
12. Trong lab, tại sao image `mislabelled` có thể in code B nhưng label lại là A?
13. OCI `org.opencontainers.image.revision` có phải chữ ký số không?
14. Vì sao hai builds cùng commit chưa chắc có image digest giống nhau?
15. Pin `FROM image@sha256:...` giải quyết rủi ro gì và không giải quyết gì?
16. `SOURCE_DATE_EPOCH` có tự làm mọi build trở thành bit-for-bit reproducible không?
17. Tại sao lockfile version có thể vẫn chưa đủ nếu dependency artifact bị thay đổi?
18. BuildKit cache là lỗi mặc định hay một cơ chế tối ưu có điều kiện?
19. Cần kiểm tra gì khi code đã sửa nhưng build vẫn chạy binary cũ?
20. Local `docker image inspect .Id` khác OCI registry manifest/index digest ra sao?
21. Với image multi-platform, cùng index digest có nghĩa amd64 và arm64 chạy cùng bytes binary không?
22. Vì sao cần lấy digest **sau push** từ registry đích?
23. Vì sao một bước test image local và một bước rebuild để push không đương nhiên kiểm thử cùng artifact?
24. Chữ ký, provenance, SBOM và vulnerability scan bổ trợ nhau ra sao?
25. `--provenance=mode=min` có tự bảo đảm attestations đã được ký bởi identity production tin cậy không?
26. Vì sao untrusted PR không được mặc định dùng registry push token hoặc signing key production?
27. Vì sao nên pin workflow action/plugin theo reviewed revision trong CI quan trọng?
28. Compose `image: repo@sha256:digest` khác `image: repo:stable` về khả năng kiểm soát rollout thế nào?
29. `docker compose restart` có bảo đảm lấy image digest mới không?
30. Nếu production phải rollback, ngoài image digest còn cần xem yếu tố dữ liệu nào?
31. Khi copy image qua registry khác, vì sao có thể cần verify lại digest/attestations?
32. Những metadata nào nên lưu để tra được source commit từ image chạy production?

### Gợi ý đối chiếu

- **Câu 1–5:** Branch/tag là refs có thể thay đổi; commit SHA định danh một snapshot Git; build context có thể chứa input ngoài Git.
- **Câu 6–10:** Kiểm soát ignored files, `.dockerignore`, context path và actual CI checkout. PR merge results có commit identity khác contributor head.
- **Câu 11–14:** Lab A/B có code khác; một label do caller truyền có thể giả mạo. Cùng commit chưa bảo đảm output digest giống.
- **Câu 15–19:** Pin base digest và lock inputs giảm sự trôi; reproducibility còn phụ thuộc toolchain, time, cache/dependencies; debug phải bắt đúng build context.
- **Câu 20–23:** Image ID local khác manifest/index; multi-platform có bytes riêng; digest sau push và test đúng artifact là nền tảng release traceability.
- **Câu 24–27:** Provenance/identity cần verify, SBOM/scan bổ sung. Release job phải tách khỏi PR không đáng tin và khóa action/tool versions.
- **Câu 28–32:** Deploy theo digest, recreate khi config/image đổi, rollback cân nhắc dữ liệu; registry copy và release record phải được kiểm tra riêng.

## 19. Kết luận

Để **xây dựng Docker image từ phiên bản mã nguồn xác định**, hãy bắt đầu từ một **full Git commit SHA** được CI phê duyệt, checkout chính xác và kiểm tra build context, rồi khóa các đầu vào ngoài Git có ảnh hưởng tới output. Sau khi build/push, lấy **OCI manifest/index digest từ registry**, kiểm chứng nguồn gốc và chất lượng theo policy, và triển khai đúng `repository@sha256:digest` đã được test.

Git SHA trả lời **“nguồn mã nào?”**, image digest trả lời **“artifact nào?”**, còn provenance/chữ ký/CI policy trả lời **“ai tạo, tạo bằng quy trình nào và tại sao được tin cậy?”**. Chúng bổ sung nhau, không thay thế nhau. Một pipeline làm đúng mối liên hệ đó giúp đội phát triển kiểm soát release, tái hiện lỗi, điều tra security incident và rollback có căn cứ mà không phụ thuộc vào một tag `latest` dễ thay đổi.
