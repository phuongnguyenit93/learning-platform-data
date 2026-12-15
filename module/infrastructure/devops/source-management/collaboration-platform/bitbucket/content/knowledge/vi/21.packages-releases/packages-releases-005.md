# Xuất bản và sử dụng container image với Bitbucket registry

Một nhóm phát triển ứng dụng `checkout-api` trên Bitbucket muốn thực hiện chuỗi công việc: review pull request (PR), chạy kiểm thử bằng **Bitbucket Pipelines**, đóng gói chương trình thành **container image**, lưu bản build tại một nơi được phân quyền rồi dùng **chính image ấy** để chạy thử và triển khai. Lưu image dưới dạng tệp lớn trong Git repository là sai mục đích; chỉ giữ image tạm trong một Pipelines step cũng không đáp ứng nhu cầu sử dụng lâu dài. **Bitbucket Packages Container Registry** là nơi phù hợp để phát hành, quản lý tag/digest, phân quyền và tải image sau này.

Bài thuộc chương **Gói và bản phát hành** của mô-đun **COLLABORATION_BITBUCKET**: tổ chức cộng tác qua workspace, Git repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật trong quy trình phát hành theo nhóm. Phần kỹ thuật áp dụng cho **Bitbucket Cloud** và **Bitbucket Packages Container Registry** tại `crg.apkg.io`, không phải một registry tự triển khai hay Bitbucket Data Center. Tên workspace/repository, mã, hostname và giá trị trong ví dụ đều là giả định; không chạy thử trên Production.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt Dockerfile, local Docker image, container đang chạy, image registry, Pipelines artifact và Git repository.
2. Giải thích cấu trúc tên image `crg.apkg.io/<workspace-slug>/<package-name>:<tag>` và tham chiếu bằng digest.
3. Xác định điều kiện sử dụng Bitbucket Packages trên gói **Standard/Premium**, yêu cầu quyền tạo package và phạm vi repository được liên kết.
4. Tạo một container package có quyền **Private** hoặc **Internal** đúng nhu cầu.
5. Tạo Atlassian API token có scope `read:package:bitbucket` / `write:package:bitbucket` và đăng nhập Docker an toàn.
6. Dùng Docker CLI để build, push, pull và chạy image thử nghiệm; kiểm tra tag/digest trong Bitbucket UI.
7. Xuất bản image tự động từ Bitbucket Pipelines bằng **credential gốc của Pipelines** hoặc pipe `bbc-packages-push-container-image`.
8. Dùng image đã xuất bản trong môi trường khác mà không trao quyền Write quá mức.
9. Hiểu tag mặc định có thể bị ghi đè, cách bật **immutable tags**, bảo vệ release bằng digest và quy trình rollback.
10. Xử lý lỗi xác thực, quyền, Docker daemon, upload limits, tính phí storage/network và các giới hạn OCI API của registry.

## 2. Image nằm ở đâu trong luồng Git → CI → Release?

```mermaid
flowchart TD
    A["Bitbucket Git repository<br/>Dockerfile + source code"]
    B["PR review + merge checks"]
    C["Bitbucket Pipelines<br/>test + docker build"]
    D["Bitbucket Packages<br/>crg.apkg.io/workspace/package:tag"]
    E["Package UI<br/>repository link + access policy"]
    F["Docker pull bằng Read credential"]
    G["Sandbox / Staging / Production<br/>chạy đúng digest đã duyệt"]
    H["Lịch sử commit + pipeline<br/>và bằng chứng release"]
    A --> B --> C --> D
    D --> E
    D --> F --> G --> H
    C --> H
```

| Thành phần | Vai trò | Ví dụ | Có thay thế image registry không? |
| --- | --- | --- | --- |
| **Git repository** | Lưu mã nguồn, Dockerfile, pipeline YAML và lịch sử commit. | `checkout-api`. | **Không**: không nên commit image binary vào Git. |
| **Dockerfile** | Công thức tạo image. | `FROM python:3.12-alpine`, `COPY ...`. | Không: cần build mới có image. |
| **Docker image** | Artifact gồm manifest, layers, metadata và cấu hình chạy. | `checkout-demo:lab-01`. | Image local không tự sẵn cho máy khác. |
| **Docker container** | Instance đang chạy từ một image. | Container phục vụ cổng 8080. | Không: container không phải kho phát hành. |
| **Bitbucket Packages Container Registry** | Lưu image/tag/digest trong namespace workspace, gắn quyền repository. | `crg.apkg.io/acme-eng/checkout-demo:git-...`. | **Có**, để publish/pull container images. |
| **Pipelines artifact** | Chuyển file giữa step, tải file/report kết quả CI. | `dist/**`, test report. | Không là kho image lâu dài; có thời hạn lưu riêng. |
| **Deployment environment** | Context, quyền, biến và lịch sử triển khai. | Test/Staging/Production. | Không lưu thay container registry. |

**Nhớ ba động từ:** `docker build` tạo image ở Docker daemon; `docker push` đưa image lên registry; `docker pull` tải image về một Docker daemon khác. Build xong không đồng nghĩa đã publish; publish xong không đồng nghĩa Production đang chạy phiên bản đó.

## 3. Điều kiện sử dụng và phạm vi sản phẩm

**Bitbucket Packages** được Atlassian đưa vào GA cho container registry ngày **03/12/2025**. Tài liệu Cloud hiện hành yêu cầu workspace có **Standard hoặc Premium**, không phải Free. Các registry khác của Bitbucket Packages hiện còn có npm, Maven, PyPI, NuGet nhưng **container images dùng hostname `crg.apkg.io` riêng**.

Trước khi thực hành, xác minh:

1. Workspace Bitbucket Cloud đang có gói **Standard/Premium** và Packages khả dụng theo gói/thanh toán thực tế.
2. Workspace đã được liên kết với **Atlassian organization** nếu quá trình thiết lập yêu cầu; người quản trị xem mục Packages trong workspace.
3. Repository `checkout-api` đã tồn tại, có chính sách Read/Write/Admin rõ.
4. Một **repository Admin** có thể tạo container package và liên kết nó với repository trước khi push.
5. Máy local có Docker CLI và Docker Engine hoạt động; Pipelines dùng Docker-enabled runtime hoặc Linux Docker runner phù hợp.
6. Người publish có đúng **API token scope** và quyền Write trên repository liên kết.
7. Người pull có đúng scope Read và đủ quyền trên package theo trạng thái **Private/Internal**.
8. Tổ chức biết cách xem phí **Packages Storage** và **Packages Network**, không giả định storage/egress vô hạn.

**Phân biệt gói:** Standard/Premium trong phần này là **điều kiện dùng Packages**; các tính năng Bitbucket khác như deployment permissions hoặc Dynamic Pipelines có điều kiện gói riêng. Không nâng quyền Admin hay nâng gói chỉ để xử lý một lỗi Docker trước khi biết rõ nguyên nhân.

## 4. Cấu trúc địa chỉ image trong registry

Một image reference gồm:

```text
crg.apkg.io/acme-eng/checkout-demo:lab-001
└─host─┘ └workspace┘ └package name┘ └tag┘

Ví dụ theo digest:
crg.apkg.io/acme-eng/checkout-demo@sha256:<64-hex-digest>
```

| Thành phần | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `crg.apkg.io` | Hostname **container registry** Bitbucket Packages. | Không dùng `bitbucket.org` hay host của npm/Maven registry để `docker push`. |
| `acme-eng` | **Workspace slug**, không phải repository slug. | Dùng slug đang có thật; tên hiển thị workspace không nhất thiết trùng slug. |
| `checkout-demo` | **Package/image name** đã được tạo và gắn với repository. | Phải khớp package trong Bitbucket UI. |
| `lab-001` | Tag thuận tiện cho con người hoặc automation. | Mặc định **mutable** nếu chưa bảo vệ. |
| `sha256:...` | Digest nội dung manifest/image được registry ghi nhận. | Dùng cho quy trình promote/release cần tính chính xác; không bịa digest. |

**Điểm dễ nhầm:** Package được **liên kết với một repository** để kế thừa quyền, nhưng đường dẫn image vẫn là **`crg.apkg.io/<workspace>/<package>`** — không tự chèn thêm `<project>/<repository>` vào URL.

### 4.1. Tag không phải digest

```text
Tag:     crg.apkg.io/acme-eng/checkout-demo:v1.8.0
Digest:  crg.apkg.io/acme-eng/checkout-demo@sha256:<digest-thật>
```

`v1.8.0` là một **con trỏ đặt tên** có thể trỏ sang image khác khi tag được ghi đè, trừ khi workspace bật immutable tag policy cho tên đó. Digest lại xác định một nội dung manifest cụ thể; triển khai bằng digest giúp các môi trường dùng **đúng image đã duyệt**.

Đừng nhầm **Git tag** (đánh dấu commit trong Git) với **Docker image tag** (tham chiếu image trên registry). Một release có thể có cả hai; phải ghi rõ mapping commit SHA → pipeline run → image digest.

## 5. Tạo package trước khi push và chọn quyền truy cập

Theo hướng dẫn chính thức **Working with the container registry**, bạn **phải tạo package đại diện cho image trước khi push**:

1. Vào Bitbucket Cloud workspace có Packages.
2. Trên thanh điều hướng, chọn **Create → Package**.
3. Nhập **Package name** — ví dụ `checkout-demo`.
4. Chọn repository sẽ liên kết, ví dụ `acme-eng/checkout-api`.
5. Chọn quyền truy cập **Private** hoặc **Internal**.
6. Chọn **Create** và kiểm tra package xuất hiện trong **Packages** của repository/workspace.

Sau này có thể mở **Repository → Packages → chọn package → Edit access** để đổi Private/Internal theo quyền được cấp.

### 5.1. Private hay Internal?

| Chế độ | Ai có thể pull? | Khi nên chọn | Rủi ro cần chú ý |
| --- | --- | --- | --- |
| **Private** (mặc định) | Principal có quyền Read với **repository liên kết**, cùng auth phù hợp. | Ứng dụng nội bộ, bản build nhạy cảm, release chưa công bố. | CI ở repo khác không tự đọc được chỉ vì cùng workspace. |
| **Internal** | **Thành viên workspace** có thể đọc/pull image kể cả không được cấp quyền vào repository chứa source. | Base image hoặc công cụ dùng chung giữa nhiều nhóm trong **cùng workspace**. | Nới phạm vi tiết lộ nội dung image đến thành viên workspace; không phải public Internet. |

**Internal không có nghĩa public hay anonymous.** Một thành viên được phép pull package Internal vẫn cần đăng nhập package registry đúng cơ chế. Internal cũng **không cấp quyền xem source repository**, bình luận PR hay thay đổi tag.

### 5.2. Permission của package kế thừa repository

| Repository role | Tác vụ trên container package | Ghi chú |
| --- | --- | --- |
| **Admin** | Tạo package gắn repo, xóa toàn bộ image/package và quản lý tương ứng. | Xóa là thao tác phá hủy, cần review. |
| **Write** | Push image/tag và xóa **tag** theo chính sách. | Không mặc nhiên được xóa cả image/package. |
| **Read** | Pull image/tag hiện có. | Không được push. |
| **Internal read** | Thành viên workspace không có repo Read vẫn có thể **pull package Internal**. | Không nâng quyền thành Write và không cấp quyền source. |

Token có package scope đúng **vẫn phải xét quyền principal/visibility**. Một API token `write:package:bitbucket` không biến người dùng có repo Read thành người có repo Write. Tương tự, Bitbucket Pipelines token chỉ được cấp phạm vi repository đang chạy, không mặc định đọc package của mọi repository cùng workspace.

## 6. Đăng nhập Docker bằng Atlassian API token

### 6.1. Tạo token có scope ít nhất

Với máy local hoặc công cụ bên ngoài Bitbucket Pipelines:

1. Mở `https://id.atlassian.com/manage-profile/security/api-tokens`.
2. Chọn **Create API token with scopes**, đặt tên và hạn dùng cụ thể.
3. Chọn scope `read:package:bitbucket` để **pull**.
4. Chỉ thêm `write:package:bitbucket` nếu phải **publish/push**.
5. Lưu giá trị token vào password manager/secret manager; không commit hay gửi trong chat/log.
6. Bảo đảm tài khoản tạo token cũng có **Read/Write** trên repository liên kết hoặc Internal access tương ứng.

| Tác vụ | Scopes của API token | Quyền package/repo vẫn cần |
| --- | --- | --- |
| Pull package Private | `read:package:bitbucket` | Repo Read trên repository liên kết. |
| Pull package Internal | `read:package:bitbucket` | Là thành viên workspace, đáp ứng quy tắc Internal. |
| Push tag mới vào package đã tạo | `read:package:bitbucket` và `write:package:bitbucket` theo hướng dẫn tạo token Packages. | Repo Write hoặc quyền phù hợp. |
| Tạo package mới | Không chỉ dựa vào token scope. | Người thực hiện cần **Repo Admin** và thao tác tạo package được hỗ trợ. |
| Xóa toàn bộ package | Không phải thao tác thông thường của bot build. | Repo Admin, tuân thủ UI/chính sách. |

**Không dùng app password đã deprecated**, mật khẩu đăng nhập Atlassian hay Git SSH key thay cho Packages API token. Phân biệt `read:package:bitbucket` với `read:repository:bitbucket`: quyền đọc mã nguồn **không tự** cấp quyền package registry.

### 6.2. Docker login tương tác trên máy local

```bash
# Máy có Docker CLI, network tới crg.apkg.io và quyền package phù hợp.
# Dùng EMAIL của tài khoản Atlassian tạo API token; không dùng token làm username.
docker login --username "developer@example.com" crg.apkg.io

# Docker yêu cầu Password: dán API token vào prompt.
# Kiểm tra login thành công; không in token ra màn hình hoặc lịch sử shell.
```

Địa chỉ email trên chỉ là placeholder, **không phải tài khoản thật**. Sử dụng email của **Atlassian account**, không tự đoán Git username. Docker có thể lưu thông tin đăng nhập vào `~/.docker/config.json`; hãy bật **credential helper** theo hệ điều hành, bảo vệ quyền đọc file và chạy `docker logout crg.apkg.io` khi kết thúc trên thiết bị dùng chung.

### 6.3. Login không tương tác cho automation bên ngoài

Nếu một runner hoặc công cụ cần login trong script, dùng **stdin** thay vì `-p SECRET`:

```bash
# ATLASSIAN_EMAIL và BB_PACKAGE_TOKEN được cấp qua secret manager.
test -n "$ATLASSIAN_EMAIL" || exit 1
test -n "$BB_PACKAGE_TOKEN" || exit 1

printf '%s' "$BB_PACKAGE_TOKEN" |
  docker login crg.apkg.io \
    --username "$ATLASSIAN_EMAIL" \
    --password-stdin
```

Đừng dùng `set -x` khi xử lý secret. Việc đưa token qua stdin giảm lộ trong command-line arguments, **không bảo vệ** trước một script ác ý có thể đọc environment variables hoặc truy cập Docker config. Thiết kế runner và credential scope vẫn phải an toàn.

## 7. Tạo image đơn giản để thực hành Docker CLI

Ví dụ một image **chỉ để học**, phục vụ trang HTML trên cổng 8080 bằng Python HTTP server. Nó chạy dưới UID không phải root, không cần app key và **không phù hợp để làm web server Production**.

### 7.1. Dockerfile

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY index.html /app/index.html
USER 10001
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

### 7.2. Nội dung index.html

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="UTF-8"><title>Bitbucket Packages Lab</title></head>
  <body><h1>Container image laboratory</h1></body>
</html>
```

### 7.3. File .dockerignore

```gitignore
.git
.env
*.pem
*.key
node_modules
dist
tmp
```

Không đưa secret vào Docker build context hoặc `ARG`/`ENV` khi chúng có thể nằm trong layer/history. Dùng base image được duyệt, cập nhật security patch và scan dependency. Với môi trường Production, chọn runtime image phù hợp công nghệ, pin base digest/phiên bản và triển khai web server đã được harden.

### 7.4. Build, chạy và kiểm thử local

Giả sử terminal đứng cùng thư mục với `Dockerfile` và `index.html`:

```bash
docker version
docker build --tag checkout-demo:lab-local .
docker image inspect checkout-demo:lab-local

# Chạy ở cổng local 18080, dừng bằng Ctrl+C sau khi kiểm tra.
docker run --rm --publish 127.0.0.1:18080:8080 checkout-demo:lab-local
```

Ở **terminal thứ hai**:

```bash
curl --fail --show-error http://127.0.0.1:18080/
```

Khi response chứa `Container image laboratory`, ta xác minh **container chạy được trên máy này**. Vẫn chưa publish lên Bitbucket. Đừng coi demo server này đã đủ bảo mật để mở Internet hoặc dùng ngoài lab.

## 8. Build, tag, push và pull qua crg.apkg.io

Điều kiện: package **`checkout-demo`** đã được tạo và liên kết với repo `checkout-api` trong workspace `acme-eng`; tài khoản local đăng nhập đã có **repo Write** và Packages token có scope ghi.

### 8.1. Đặt tên đủ hostname và workspace

```bash
# Ví dụ tên; thay bằng workspace slug/package được tạo thật.
WORKSPACE="acme-eng"
PACKAGE="checkout-demo"
TAG="lab-001"
REF="crg.apkg.io/$WORKSPACE/$PACKAGE:$TAG"

# Gắn tag cho image đã build local.
docker tag checkout-demo:lab-local "$REF"
docker image ls
```

Đừng chỉ ghi `docker push checkout-demo:lab-local`: Docker có thể hiểu đây là namespace của registry mặc định khác, không phải Bitbucket Packages. Registry Bitbucket **phải có `crg.apkg.io` và workspace slug** trong reference.

### 8.2. Push

```bash
docker push "$REF"
```

Khi thành công, Docker sẽ push manifest/layers lên registry. Nếu thiếu package đã tạo, sai workspace/package, thiếu scope hoặc repo Write, push sẽ bị từ chối. **Không nâng tất cả quyền lên Admin để né 403**; xác định lớp nào thiếu trước.

### 8.3. Xem trong Bitbucket UI

1. Vào **Packages** ở cấp workspace, project hoặc repository.
2. Chọn package `checkout-demo`.
3. Xem các **tags**, chọn `lab-001`.
4. Ghi nhận image digest, thông tin size và dữ liệu provenance nếu có.
5. Với image publish bằng **native Bitbucket Pipelines authentication**, trang chi tiết tag có thể hiển thị **liên kết tới pipeline run** đã xuất bản.

Sau khi push, UI có thể mất một khoảng thời gian trước khi hiện image; không kết luận push fail chỉ vì giao diện chưa cập nhật ngay.

### 8.4. Pull và chạy từ một máy/daemon khác

Trên máy khác, đăng nhập `crg.apkg.io` bằng credential chỉ có **Read** và package access phù hợp:

```bash
docker pull crg.apkg.io/acme-eng/checkout-demo:lab-001
docker image inspect crg.apkg.io/acme-eng/checkout-demo:lab-001
docker run --rm --publish 127.0.0.1:18080:8080 \
  crg.apkg.io/acme-eng/checkout-demo:lab-001
```

Để xác minh download thực sự từ registry, làm trên **máy/daemon sạch** hoặc xác nhận digest đã tải; nếu máy đã có image local thì `docker run` không chứng minh đã pull thành công từ Bitbucket. Sau bài lab, dừng container, `docker logout crg.apkg.io` trên thiết bị dùng chung.

### 8.5. Lấy digest và pin phiên bản

Thay vì triển khai chỉ bằng tag có thể bị đổi, đọc **digest thực tế** từ Packages UI hoặc công cụ registry đã đăng nhập. Một cách kiểm tra local sau `docker pull`:

```bash
docker image inspect \
  crg.apkg.io/acme-eng/checkout-demo:lab-001 \
  --format '{{json .RepoDigests}}'
```

Nếu daemon không trả danh sách digest mong đợi, xem thông tin manifest/digest ở Packages UI hoặc công cụ Docker hỗ trợ; **không tự suy ra digest từ Docker image ID**. Release manifest nên lưu một reference đầy đủ:

```text
crg.apkg.io/acme-eng/checkout-demo@sha256:<digest-thật-từ-registry>
```

`sha256:<digest-thật-từ-registry>` chỉ là ký hiệu giải thích, **không chạy như một image reference thực**.

## 9. Tự động publish bằng Bitbucket Pipelines native credentials

Bitbucket Pipelines cung cấp sẵn cho mỗi step:

- `BITBUCKET_PACKAGES_USERNAME`: tên đăng nhập **dành cho Pipelines**.
- `BITBUCKET_PACKAGES_TOKEN`: token đăng nhập Packages **của pipeline step**.
- `BITBUCKET_WORKSPACE`: workspace hiện tại.
- `BITBUCKET_COMMIT`: commit SHA.
- `BITBUCKET_BUILD_NUMBER`: build number.

Điểm nổi bật: hai biến Packages username/token **không cần tạo API token cá nhân và nhập vào Repository variables**. Atlassian giới hạn chúng ở phạm vi **repository đang chạy pipeline**, nên chỉ dùng được với packages **liên kết chính repository đó**. Credential này không đồng nghĩa token workspace-wide.

### 9.1. bitbucket-pipelines.yml minh họa

Giả định repository có `Dockerfile` và `index.html` ở root, đã tạo package `checkout-demo` và bật Pipelines. Với một bài thực hành thực tế, chạy trước ở sandbox hoặc nhánh release được kiểm soát; đừng bật push tự động cho mọi PR chưa review.

```yaml
image: atlassian/default-image:5

pipelines:
  branches:
    main:
      - step:
          name: Validate Docker image inputs
          script:
            - test -f Dockerfile
            - test -f index.html

      - step:
          name: Build and publish image to Bitbucket Packages
          services:
            - docker
          script:
            - test -n "$BITBUCKET_PACKAGES_USERNAME"
            - test -n "$BITBUCKET_PACKAGES_TOKEN"
            - 'export IMAGE="crg.apkg.io/$BITBUCKET_WORKSPACE/checkout-demo"'
            - 'export SHORT_SHA="$(printf "%s" "$BITBUCKET_COMMIT" | cut -c1-12)"'
            - 'export TAG="git-$SHORT_SHA-b$BITBUCKET_BUILD_NUMBER"'
            - 'printf "%s" "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin'
            - 'docker build --tag "$IMAGE:$TAG" .'
            - 'docker push "$IMAGE:$TAG"'
            - 'echo "Published $IMAGE:$TAG"'
```

**Vì sao YAML này có hai step?** Step đầu kiểm tra input; step sau dùng Docker daemon để build/push. Image Docker đã build **chỉ tồn tại trong step sau** nếu được build ở đó; không được tạo ở step đầu rồi kỳ vọng daemon/containers được giữ qua các step.

**Vì sao dùng tag `git-<sha>-b<build-number>`?** Tag gắn SHA và build run, ít khả năng bị trùng khi chạy lại, dễ truy vết hơn `latest`; nếu workspace bảo vệ tags immutable thì push với một tag đã tồn tại sẽ thất bại. Tag vẫn chưa phải bảo đảm release: cần record digest sau khi push.

**Vì sao `services: - docker`?** Image dùng làm build environment chỉ chứa Docker CLI và toolchain; Docker build cần daemon/service có thể kết nối. Không dùng Docker service cho mọi step không cần Docker.

**Vì sao `--password-stdin`?** Atlassian minh họa `docker login ... -p ...`, nhưng cách đó có nguy cơ làm lộ secret qua command line/log. Đưa token qua stdin là lựa chọn tốt hơn cho automation.

### 9.2. Nơi nên kích hoạt publish

| Event | Khuyến nghị | Lý do |
| --- | --- | --- |
| Push từ feature branch chưa review | Chạy tests; tránh publish bằng quyền Write chung nếu không cần. | Ngăn mã chưa tin cậy tạo tag chính thức. |
| PR mở/cập nhật | Chạy tests, Docker build kiểm tra **không nhất thiết push**. | Kết quả CI cho review và merge checks. |
| Merge vào `main` đã bảo vệ | Có thể publish tag `git-...` sau khi test pass. | Gắn với commit đã được review. |
| Git release tag `vX.Y.Z` | Có thể publish versioned image theo policy immutable. | Tính reproducible và quản lý release. |
| Triển khai Staging/Production | **Pull/promote digest đã publish**, không rebuild. | Tránh chạy image khác với bản đã duyệt. |

Luồng được đề xuất: PR tests → review/merge checks → merge protected main → build/publish → scan/sign/record digest → approve deploy → pull **đúng digest** vào các environment.

## 10. Thay Docker CLI bằng Bitbucket Packages pipe

Atlassian cung cấp pipe **`atlassian/bbc-packages-push-container-image`** để chuyển image lên Bitbucket Packages. Theo tài liệu hiện hành, ví dụ được công bố với phiên bản `1.0.7`:

```yaml
image: atlassian/default-image:5

pipelines:
  custom:
    publish-package-demo:
      - step:
          name: Publish with Bitbucket Packages pipe
          services:
            - docker
          script:
            - docker build --tag checkout-demo:latest .
            - pipe: atlassian/bbc-packages-push-container-image:1.0.7
              variables:
                IMAGE_NAME: "checkout-demo"
```

**Trước khi chạy:** tạo package `checkout-demo` liên kết với repository đang có pipeline; đăng nhập Bitbucket user có quyền để khởi chạy; pipeline có Dockerfile hợp lệ. Pipe tự xử lý **native Pipelines authentication** và việc publish theo contract của phiên bản pipe. Xem tài liệu pipe ở thời điểm triển khai để kiểm tra những tham số tag, image name và registry target được hỗ trợ.

**Không kết hợp hai cách publish trong cùng lượt một cách vô tình.** Chọn **Docker CLI** khi cần kiểm soát chính xác tag/digest, thêm scan/sign hoặc thao tác nhiều hình thức; chọn **pipe** khi contract hiện tại đáp ứng nhu cầu và muốn cấu hình ngắn gọn. Đừng nghĩ pipe tự tạo package hoặc vượt qua quyền repository.

## 11. Sử dụng image đã xuất bản trong CI, Docker và deployment

### 11.1. Pull bên trong một Bitbucket Pipelines step

Nếu **cùng repository đã publish** muốn chạy hoặc kiểm tra image, một step có thể dùng native credential để `docker pull`:

```yaml
image: atlassian/default-image:5

pipelines:
  custom:
    inspect-published-image:
      - step:
          name: Pull an approved image
          services:
            - docker
          script:
            - 'test -n "$BITBUCKET_PACKAGES_TOKEN"'
            - 'printf "%s" "$BITBUCKET_PACKAGES_TOKEN" | docker login crg.apkg.io --username "$BITBUCKET_PACKAGES_USERNAME" --password-stdin'
            - 'docker pull crg.apkg.io/acme-eng/checkout-demo:lab-001'
            - 'docker image inspect crg.apkg.io/acme-eng/checkout-demo:lab-001'
```

**Điều kiện:** package `checkout-demo` phải được gắn với **repository chứa pipeline**, tag đã publish và runtime có Docker daemon. Đây là pipeline **chỉ đọc** registry và image metadata, không tạo deployment. Trong thực tế thay tên ví dụ bằng tên workspace/package/tag của bạn.

### 11.2. Dùng image private làm build image của một step

Bitbucket Pipelines hỗ trợ `image.name`, `image.username`, `image.password` cho private registry. Đó là cơ chế khác với việc `docker login` **trong `script`**:

```yaml
image:
  name: crg.apkg.io/acme-eng/ci-toolbox:v1.2.0
  username: $BITBUCKET_PACKAGES_USERNAME
  password: $BITBUCKET_PACKAGES_TOKEN

pipelines:
  default:
    - step:
        name: Run with approved CI toolbox
        script:
          - echo "Using a custom build image"
```

**Giả định:** package `ci-toolbox` đã tồn tại, linked repository đúng và credential được Pipelines runtime hỗ trợ cho image pull trong cấu hình này. Nếu image liên kết **repository khác**, native Packages credential của pipeline hiện tại **không có quyền chéo repo**, dù cùng workspace; hãy thiết kế principal Read và scoped secret phù hợp nếu cần. Không đưa token dạng literal trong YAML.

**Tại sao không chỉ `docker login` trong script?** Pipelines phải **pull build image trước khi container và script bắt đầu**. Nếu build image bị 401/403, script không có cơ hội chạy lệnh login; quyền truy cập phải được cấu hình ở **`image`** hoặc cơ chế registry credentials của runtime.

### 11.3. Sử dụng image ở ngoài Bitbucket

Một VM, máy developer, Kubernetes cluster hoặc hệ thống deploy ngoài Bitbucket cũng có thể dùng image private **nếu**:

- Có kết nối đến `crg.apkg.io` qua mạng/TLS.
- Có credential Read hợp lệ và principal đủ quyền package.
- Chương trình chạy thực sự hỗ trợ registry authentication và Docker/OCI image format được Bitbucket hỗ trợ.
- Image/architecture tương thích máy đích (`linux/amd64`, `linux/arm64`, v.v.).
- Môi trường có chính sách lưu và rotate credential, không chia sẻ token Write vào runtime chỉ cần Read.

**Không đưa `BITBUCKET_PACKAGES_TOKEN` của Pipelines làm secret dài hạn trên máy Production**: token đó gắn với pipeline step, không phải credential chung để máy khác dùng mãi. Dùng API token riêng có `read:package:bitbucket` hoặc cơ chế bí mật được tổ chức duyệt cho runtime đích.

Với Kubernetes, có thể tạo một **imagePullSecret** theo cơ chế Kubernetes, nhưng không commit file Secret chứa Base64/token vào Git. Bí mật nên được quản lý bởi secret manager/External Secrets hoặc hệ thống tạo secret được kiểm soát. Không mặc định Bitbucket có sẵn tích hợp cấp credential Kubernetes cho mọi cluster.

### 11.4. Đưa một image qua Test, Staging và Production

```mermaid
flowchart LR
    A["Merge main<br/>commit C"]
    B["Pipelines build + scan"]
    C["Push crg.apkg.io/...:git-C-bN"]
    D["Ghi digest D vào release record"]
    E["Test: pull @sha256:D"]
    F["Staging: pull @sha256:D"]
    G["Production: pull @sha256:D"]
    A --> B --> C --> D --> E --> F --> G
```

**Không rebuild một image ở từng môi trường** rồi gọi các bản đó là cùng release. Base image, dependency hoặc timestamp có thể thay đổi. Xác định manifest digest sau publish, lưu mapping **Git SHA → Pipelines build → image digest**, dùng digest để pull/deploy và giữ health check cùng audit từng environment.

## 12. Immutable tags: bảo vệ tham chiếu release khỏi bị ghi đè

### 12.1. Mặc định tag có thể thay đổi

Nếu chưa bật chính sách, một người có Write có thể push một image mới với **tag cũ**, chẳng hạn `v1.8.0`. Hai lần `docker pull ...:v1.8.0` ở hai thời điểm có thể trả hai image khác nhau. Với release đã được phê duyệt, điều này gây nguy cơ vận hành và truy vết.

Từ năm 2026, Bitbucket Packages Container Registry có **immutable tags**: workspace admin có thể bảo vệ **toàn bộ tags** hoặc **một số tags khớp quy tắc**. Khi một tag được bảo vệ:

- **Lần push đầu tiên** thành công.
- Những lần push sau nhằm **ghi đè** tag bị từ chối.
- Người không phải workspace admin **không được xóa** tag immutable; quyền admin ở cấp workspace có đường xử lý theo tài liệu.
- Policy áp dụng **toàn workspace** chứ không chỉ một repository.

### 12.2. Bật rule trong Workspace Settings

1. Người có **workspace admin** mở Settings → **Workspace settings**.
2. Vào **Packages → Container**.
3. Trong **Immutable tags**, chọn:
   - **No tags are protected**: mặc định, tag có thể ghi đè.
   - **All tags are protected**: mọi tag trở thành bất biến sau lần push đầu.
   - **Some tags are protected**: chỉ tag khớp custom rules.
4. Nếu chọn **Some**, thêm **Rule name** và **RE2 regular expression**.
5. Dùng **Pattern tester** với cả tag nên/không nên được bảo vệ trước khi Save.
6. Kiểm tra ảnh hưởng tới những repository khác trong cùng workspace.

Ví dụ một pattern chỉ khớp SemVer release tag dạng `v1.2.3`:

```text
^v[0-9]+\.[0-9]+\.[0-9]+$

Được bảo vệ:     v1.2.3, v10.20.30
Không khớp:      latest, lab-001, v1.2.3-rc1
```

Theo tài liệu hiện hành, chế độ **Some tags** có tối đa **7 custom rules mỗi workspace**, mỗi pattern dài tối đa **100 ký tự**, dùng cú pháp **RE2**. Không giả định PCRE nâng cao được hỗ trợ trong pattern. Một quy tắc thêm về sau **cũng có thể bảo vệ tag đã có sẵn**; cần xem pipeline publish hiện tại có dựa vào ghi đè hay không.

### 12.3. Tag immutable và digest bổ trợ cho nhau

| Cơ chế | Bảo vệ điều gì? | Giới hạn |
| --- | --- | --- |
| Unique tag `git-<sha>-b<build>` | Giảm va chạm và giúp truy vết build. | Nếu không khóa, người có Write vẫn có thể ghi đè tag. |
| Immutable tag rule | Ngăn ghi đè tag đã publish được bảo vệ. | Rule có thể thay đổi bởi workspace admin; chỉ áp dụng registry Bitbucket Packages. |
| Digest `@sha256:...` | Xác định nội dung manifest được pull/deploy. | Phải lấy digest thực; cần duy trì retention/khả dụng image. |
| Scan/sign/SBOM + review | Kiểm tra rủi ro supply chain và nguồn gốc build. | Không tự có chỉ nhờ tag immutable; cần công cụ/policy riêng. |

**Chú ý mô hình `latest`/`prod`:** Nếu tổ chức dự định **dịch chuyển** tag `prod` sang release mới mỗi lần, bật immutability cho `prod` sẽ làm quy trình đó không còn hoạt động. Thay vì bỏ bảo vệ, xem lại thiết kế: dùng **tag version bất biến và deploy bằng digest**, còn chỉ báo “môi trường đang dùng bản nào” nằm trong deployment metadata.

## 13. Bảo mật và chất lượng trước khi xuất bản image

Registry là nơi lưu artifact, **không phải trình kiểm thử tự động**. Một image được push thành công chưa có nghĩa nó không chứa lỗ hổng.

### 13.1. Kiểm soát đầu vào build

- Review Dockerfile và dependency trong PR; yêu cầu CI deterministic theo chính sách merge.
- Chọn base image từ publisher tin cậy, ghim version/digest khi cần build tái lập; cập nhật và quét định kỳ.
- Dùng `.dockerignore` loại bỏ `.env`, Git secrets, node_modules không cần thiết và dữ liệu riêng tư khỏi build context.
- Không dùng `ARG PASSWORD` hoặc `RUN echo SECRET` để đưa bí mật vào image layers/history.
- Nếu build cần token tải package, dùng Docker BuildKit secret mounts hoặc giải pháp secret provider tương ứng, không lưu token trong layer.
- Giảm quyền khi chạy: non-root user, capabilities tối thiểu, filesystem read-only khi thích hợp.
- Chạy unit/integration tests và image smoke test trước khi publish chính thức.

### 13.2. Kiểm soát output

- Quét vulnerabilities và license/dependency risk bằng công cụ tổ chức đã chọn.
- Tạo **SBOM** nếu chính sách yêu cầu; lưu liên kết tới artifact/build/digest.
- Ký image hoặc attestation bằng công cụ supply-chain được hỗ trợ trong môi trường của tổ chức nếu cần; **không mặc định** Bitbucket Packages tự ký/verify mọi image.
- Lưu provenance: commit SHA, PR, reviewer, Pipelines run, Dockerfile version, base image digest, release tag và image digest.
- Không để PR pipeline từ mã không tin cậy có quyền publish vào tag release chính thức.
- Phân tách package **read-only** cho runtime và **write** cho publisher; rotate secrets và kiểm tra log.

### 13.3. Quy trình tốt cho nhóm PAYMENTS

```text
PR branch
  -> lint / unit tests / Docker build smoke test (chưa publish release)
  -> review + merge checks
  -> merge main
  -> Pipelines publish tag duy nhất
  -> image scan + record registry digest
  -> versioned immutable tag / release approval
  -> Test -> Staging -> Production dùng một digest
  -> monitor + rollback dùng artifact có nguồn gốc rõ
```

Không cấp quyền xóa package cho bot chỉ cần push; không cho PR từ fork hoặc contributor không tin cậy đọc package secrets hay Docker daemon với quyền quá rộng.

## 14. Giới hạn kỹ thuật, chi phí và quản lý vòng đời image

### 14.1. Những giới hạn của Bitbucket Container Registry

Theo trang **Working with the container registry** hiện hành:

| Giới hạn | Giá trị/cơ chế | Tác động khi thiết kế |
| --- | --- | --- |
| Kích thước một image layer | **Tối đa 32 GB/layer**. | Giảm layer lớn, tối ưu build context. |
| Thời gian upload | **Giới hạn timeout 7 phút**. | Image/layer quá nặng hoặc uplink chậm có thể fail; tối ưu Dockerfile/network. |
| OCI Distribution API | **Chưa tương thích 100%**: không hỗ trợ direct `DELETE` API và tags APIs. | Không xây cleanup bằng lệnh REST/OCI API chưa được hỗ trợ. |
| Quyền xóa tag | **Repository Write** theo giới hạn visibility/policy. | Không cấp quyền xóa cả image chỉ để xóa một tag. |
| Quyền xóa image/package | **Repository Admin**. | Có thể ảnh hưởng toàn bộ tags/consumers, cần kiểm tra. |
| Storage reclamation | Xóa tag **không hoàn lại dung lượng ngay**; garbage collection bất đồng bộ. | Không giả định usage meter giảm tức thì sau `Delete tag`. |

**Không dùng `curl -X DELETE` vào registry manifest/tag endpoint** để dọn vì tài liệu Bitbucket nêu các OCI direct DELETE/tags APIs chưa được hỗ trợ. Sử dụng **Packages UI** và tính năng xóa do Atlassian công bố.

### 14.2. Xóa tag khác xóa package

1. **Xóa tag:** Mở Packages → image → tag → **More actions → Delete tag**, xác nhận; người có repo Write có thể thực hiện nếu tag không bị immutable policy chặn.
2. **Xóa image/package:** Trên danh sách image/package → **More actions → Delete image** và xác nhận; người có repo Admin. Thao tác làm **mọi tag** của image không thể pull, rủi ro phá deployment/rollback.
3. Khi tag bị xóa, reference đến manifest có thể mất nhưng blobs còn được tag khác dùng hoặc đang chờ garbage collection.
4. Garbage collection chạy nền khi có các sự kiện như push lại tag, xóa image hoặc xóa tag, và chỉ xóa blobs thật sự không được tham chiếu.

Không xóa tag release đã deploy chỉ để giảm storage mà chưa kiểm tra workload hiện tại và yêu cầu rollback. Đối với immutable tags, chỉ workspace admin có thể xử lý xóa khi chính sách cho phép; cần quy trình phê duyệt.

### 14.3. Packages Storage và Packages Network

Bitbucket tính mức sử dụng theo **hai meter riêng**:

- **Packages Storage:** dung lượng layers/blobs và các gói được lưu trong registry.
- **Packages Network:** dữ liệu package **được tải ra (egress)** khi người dùng hoặc CI/CD pull/install; nhiều lần pull có thể tăng network usage.

Gói Standard/Premium có mức dung lượng/traffic bao gồm theo chính sách; vượt hạn mức có thể phát sinh phí. Tài liệu billing Atlassian hiện nêu mức overage **$0,35/GB/tháng storage** và **$0,70/GB network**. **Đây là số tham khảo từ tài liệu được đối chiếu tháng 12/2026**, không phải giá bảo đảm cho mọi hợp đồng; cần xem màn hình billing và chính sách trả phí/annual packs hiện hành.

Ví dụ định lượng lý thuyết:

```text
10 image versions × 500 MB/version ≈ 5 GB lưu trữ
10 lần pull một image 500 MB ≈ 5 GB tải ra

Không có nghĩa hóa đơn đúng 5 GB + 5 GB:
shared layers, compression, cache, retained blobs và
allowance theo gói ảnh hưởng mức meter thực tế.
```

Theo thông tin billing năm 2026, workspace/org có thể xem usage trong **Atlassian Administration → Usage → Meters** hoặc **Workspace settings → Plans and billing** tùy lộ trình chuyển hệ thống billing. Giám sát build minutes của pipeline cũng như storage/egress của package.

### 14.4. Xóa repository và workspace ảnh hưởng packages thế nào?

Theo tài liệu Packages:

- Xóa **repository** khiến packages liên kết không thể truy cập, dữ liệu có thể còn trong hệ thống **tới 30 ngày** và vẫn bị tính storage trong khoảng đó; tên image có thể không tái sử dụng được trong giai đoạn đó. Muốn tránh phí, cần xem xét xóa packages theo quy trình trước khi xóa repository.
- Xóa **workspace** khiến packages không còn truy cập được; chúng có thể còn trong hệ thống tới 30 ngày nhưng tài liệu nêu **không tính phí storage** trong giai đoạn giữ này.

Đừng dùng xóa repository như thao tác dọn registry thông thường. Nếu một package còn phục vụ workload thật, hãy di chuyển phụ thuộc hoặc lập kế hoạch thay đổi nơi lưu image **trước** khi xóa nguồn.

## 15. Troubleshooting: vì sao Docker push/pull thất bại?

| Hiện tượng | Nguyên nhân có thể | Kiểm tra và khắc phục |
| --- | --- | --- |
| `docker login` trả 401/unauthorized. | Token sai/hết hạn, dùng Git username thay email, hoặc scope không hợp lệ. | Dùng **Atlassian email + API token** và đúng package scopes, rotate nếu cần. |
| Login thành công nhưng `docker push` trả 403. | Thiếu `write:package:bitbucket` hoặc principal không có repo Write. | Xem token scopes và quyền repository liên kết, không cấp workspace Admin bừa bãi. |
| Không thể push image name mới. | **Chưa Create Package** trước khi push hoặc tên package không khớp. | Repo Admin tạo package trong UI, gắn đúng repo, xác minh tên. |
| Registry báo `denied` khi dùng Pipelines credential. | Package không liên kết **repository đang chạy Pipelines**. | Native Packages credentials là repo-scoped; dùng principal Read/Write khác khi có lý do cross-repo. |
| `docker pull` trả 401 dù image Internal. | Chưa auth, token không có Read hoặc principal không phải workspace member. | Đăng nhập; kiểm tra `read:package:bitbucket` và Internal policy. |
| Người có Repo Read không push được. | Read chỉ cho pull, không cho publish. | Cấp đúng repo Write nếu nhiệm vụ được duyệt; không dùng repo Admin cho bot build. |
| `docker push` tới Docker Hub thay vì Bitbucket. | Image reference thiếu `crg.apkg.io/<workspace>`. | Tag đầy đủ hostname/workspace/package trước khi push. |
| `manifest unknown` hoặc `not found` khi pull. | Sai tag/name, tag bị xóa hoặc chưa publish. | Xem Packages UI, tags và digest. |
| UI chưa hiện tag ngay sau push. | Độ trễ đồng bộ UI. | Xác nhận Docker push exit code và kiểm tra lại UI sau đó. |
| Bị từ chối ghi đè tag release. | Workspace đã bảo vệ tag bằng **immutable rule**. | Tạo **tag mới** cho phiên bản mới, đừng tắt bảo vệ tùy tiện. |
| Tag `latest` thay đổi bất ngờ. | Tag mutable bị push lại. | Dùng immutable versioned tag/digest; audit quyền Write. |
| `Cannot connect to the Docker daemon` trong CI. | Thiếu `services: - docker` hoặc runtime không có daemon. | Kiểm tra Docker service/runner và Docker CLI trong image. |
| Build image rất chậm hoặc upload timeout. | Layers lớn, network chậm; registry có **7-minute upload limit**. | Tối ưu Dockerfile, chia nhỏ layers, cache đúng và xem network. |
| Một layer bị từ chối do quá lớn. | Vượt **32 GB/layer**. | Giảm build context, dùng multi-stage build và artifact riêng. |
| Công cụ OCI generic không xóa được manifest. | Registry không hỗ trợ direct `DELETE`/tags APIs đầy đủ. | Dùng Packages UI/xóa theo hỗ trợ chính thức. |
| Xóa tag nhưng usage storage chưa giảm. | Blobs còn tham chiếu hoặc garbage collection chưa chạy xong. | Kiểm tra tags còn lại và chờ cleanup; không coi là xóa thất bại ngay. |
| Pipelines dùng private image làm base bị 401 trước script. | Build image được pull **trước khi script chạy**, auth không được cấu hình ở `image`. | Dùng `image.username/password` hoặc auth mechanism được hỗ trợ. |
| Image pull được nhưng container không khởi chạy. | Sai architecture, startup command, port hoặc runtime requirements. | Kiểm tra platform/manifest, logs và local smoke test. |
| Pull trên Kubernetes bị 401 dù pipeline push OK. | Pipeline token không tự chuyển thành runtime imagePullSecret. | Cấp credential Read riêng cho cluster và quản lý secret an toàn. |
| Số liệu chi phí tăng nhanh. | Nhiều tags/versions/layers và pull thường xuyên. | Xem Storage/Network meters, retention, caching, cleanup có kiểm soát. |

### 15.1. Trình tự chẩn đoán năm lớp

1. **Reference:** hostname `crg.apkg.io`, workspace slug, package name, tag/digest có đúng không?
2. **Package:** đã được tạo trước khi push, liên kết repository nào, Private hay Internal?
3. **Identity:** local API token hay native Pipelines? Có scopes Read/Write và repo quyền thực tế không?
4. **Runtime:** Docker Engine/service, network, TLS, kiến trúc image, build/push logs?
5. **Policy/usage:** immutable tag, limits OCI/upload/layer, storage/billing, lifecycle package?

Đừng quay lại chế độ public/Internal hoặc cấp Admin chỉ để che lỗi 401/403. Xác minh lớp thiếu rồi cấp quyền tối thiểu.

## 16. Bài thực hành tổng hợp trên repository sandbox

### 16.1. Bối cảnh và đầu vào

Nhóm giả định `PAYMENTS` có workspace `acme-eng`, repository `checkout-api` và muốn thử package `checkout-demo`. Thực hành dùng **môi trường giả lập**, không publish mã thật hoặc dùng token Production.

**Chuẩn bị:**

1. Workspace có Bitbucket Cloud Standard/Premium và Packages hoạt động.
2. Người hướng dẫn có repo Admin để tạo **Private package `checkout-demo`** liên kết đúng repo.
3. Người học có Docker CLI + Engine, package API token có scope/permission thích hợp **chỉ trên sandbox**.
4. Có `Dockerfile`, `index.html`, `.dockerignore` ở mục 7 và được commit vào branch thử.
5. Nhóm thống nhất tag mới duy nhất như `lab-20261215-001`, không đụng `latest`/`prod` trong môi trường thật.

### 16.2. Trình tự thực hiện

**Bước 1 — Xác minh package.** Vào Packages → `checkout-demo`, ghi workspace, repo link, chế độ Private. Người chưa có repo Read không được tự pull package này chỉ vì biết tên.

**Bước 2 — Build local.** Chạy `docker build --tag checkout-demo:lab-local .` và `docker run` theo mục 7. Ghi nội dung HTML hiển thị tại `http://127.0.0.1:18080`.

**Bước 3 — Auth và push.** Tạo token sandbox đúng scopes, đăng nhập qua `docker login`; tag đủ đường dẫn `crg.apkg.io/acme-eng/checkout-demo:lab-20261215-001` và push. Ghi HTTP/CLI status, không ghi secret.

**Bước 4 — Xác minh UI.** Chọn tag vừa tạo trong Packages, ghi image digest và các metadata được hiển thị. Nếu chưa có link pipeline vì image được push từ máy local, đó là tình huống bình thường.

**Bước 5 — Pull bằng Read token.** Trên Docker daemon khác hoặc máy đã logout/login lại bằng token **Read-only**, pull và chạy image. Xác minh cùng kết quả HTML và digest tương ứng.

**Bước 6 — Chạy Pipelines publisher trong sandbox.** Chỉ sau khi có review và package được tạo, chạy một pipeline thích hợp với native Packages variables như mục 9 trên nhánh/môi trường được duyệt. So sánh tag theo commit/build và **link pipeline** trong UI.

**Bước 7 — Kiểm tra Negative Test.** Trong sandbox, thử dùng token **Read-only** để push một tag test mới; dự kiến bị từ chối. Không dùng token Production và không xóa package thật.

**Bước 8 — Đánh giá immutable tags.** Nhờ workspace admin mô tả hoặc demo trên workspace lab có phê duyệt, thử pattern bảo vệ `v1.2.3`, so sánh với tag lab không được bảo vệ. Không sửa rules workspace thật chỉ để làm bài.

**Bước 9 — Dọn dẹp có kiểm soát.** Sau khi mọi người hoàn tất, quyết định giữ/xóa tags theo owner và retention. Repo Write có thể xóa tag theo policy; không xóa cả package hoặc làm mất image đang phục vụ team khác.

### 16.3. Ma trận bằng chứng

| Case | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| P01 | Package tạo trước, gắn đúng repo. | Package hiển thị trong UI với Private access. |
| P02 | Docker build + local run. | Image tạo thành công, HTML demo được phục vụ. |
| P03 | Atlassian token đủ scope + repo Write push. | `docker push` thành công; tag xuất hiện. |
| P04 | Read-only principal pull. | `docker pull` thành công, không cần Write. |
| P05 | Read-only token thử push tag mới. | Registry từ chối; không có tag mới được tạo. |
| P06 | Pipeline native credentials publish vào repo-linked package. | Push thành công; tag có khả năng liên kết run. |
| P07 | Native token từ repo khác dùng với package Private. | Bị từ chối do phạm vi repository. |
| P08 | Tag khớp immutable rule bị push ghi đè. | Push thứ hai bị từ chối; first-push vẫn còn. |
| P09 | Pull bằng digest đã ghi nhận. | Nhận đúng manifest/image đã duyệt. |
| P10 | Theo dõi Packages Storage/Network. | Biết nơi xem usage; không dựa vào giả định miễn phí vô hạn. |

**Tiêu chí đạt:** Người học giải thích được chênh lệch giữa source repo và package registry, quyền tạo/push/pull, sự khác nhau giữa image tag và digest, native Pipelines token và API token, cũng như nguyên nhân push/read bị từ chối.

## 17. Checklist trước khi publish image dùng cho release thật

**Registry và quyền:**

- [ ] Workspace Standard/Premium, Packages khả dụng và gói/billing được xác minh.
- [ ] Container package đã được **Admin tạo trước**, gắn đúng repository và tên image.
- [ ] Chế độ **Private/Internal** được chọn theo nhu cầu thật, không mở Internal vô tình.
- [ ] Người publish có repo Write và đúng package Write scope nếu dùng API token.
- [ ] Người chạy ở Staging/Production chỉ có package Read, không có Write/Admin không cần thiết.
- [ ] Native Pipelines variables chỉ dùng cho package **linked cùng repository**; cross-repo có phương án Read hợp lệ riêng.

**Image và tính toàn vẹn:**

- [ ] Dockerfile/build context được review; không có secrets trong layers/history.
- [ ] Build/test, scan dependencies/vulnerabilities và kiểm tra license theo chính sách.
- [ ] Có tag truy vết commit + build number; không phụ thuộc `latest` cho release.
- [ ] Workspace immutable tag rules bảo vệ những tên release cần thiết.
- [ ] Image digest thực được ghi nhận và dùng cho deployment.
- [ ] Base image/architecture phù hợp và runtime được harden.
- [ ] Cùng image digest được promote qua Test, Staging, Production.

**Pipelines và vận hành:**

- [ ] `services: - docker` hoặc runtime build phù hợp được khai báo trong publisher.
- [ ] Token được truyền an toàn qua `--password-stdin`, không in credentials.
- [ ] Publisher chỉ chạy trên branch/tag đã được kiểm soát, sau review/merge checks.
- [ ] Deploy script và image pull có health check, rollback plan và audit.
- [ ] Không dùng OCI direct DELETE/tags API không được hỗ trợ; xóa bằng UI/quy trình chính thức.
- [ ] Đã rà size/layer, upload timeout và Storage/Network usage meters.
- [ ] Đã thử push/pull/negative tests trong sandbox trước khi cấp quyền Production.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Địa chỉ registry container native của Bitbucket Packages là gì?  
**Đáp án:** `crg.apkg.io`, dùng cùng workspace slug và package name.

**Câu 2.** Bitbucket Packages Container Registry hiện cần gói Cloud nào?  
**Đáp án:** **Standard hoặc Premium**, theo tài liệu hiện hành; Free không được liệt kê.

**Câu 3.** Có thể `docker push` một image mới mà chưa tạo package trên Bitbucket UI không?  
**Đáp án:** Không theo quy trình được Atlassian hỗ trợ: tạo package trước và liên kết với repository.

**Câu 4.** Quyền repository nào cần để tạo package?  
**Đáp án:** **Admin** trên repository được liên kết.

**Câu 5.** Repo Write có thể làm gì với image/package?  
**Đáp án:** Push image/tag và xóa tag theo policy; không mặc nhiên xóa toàn package.

**Câu 6.** Repo Read có thể push image không?  
**Đáp án:** Không. Read chỉ cho pull package được phép.

**Câu 7.** Private khác Internal thế nào?  
**Đáp án:** Private chỉ cho người có quyền với repo liên kết; Internal cho thành viên workspace đọc/pull package mà không cần quyền xem source repo, vẫn phải auth.

**Câu 8.** Atlassian API token để pull cần scope nào?  
**Đáp án:** `read:package:bitbucket` cùng quyền/trạng thái visibility phù hợp.

**Câu 9.** Khi cần push bằng Atlassian API token, scope nào bổ sung?  
**Đáp án:** `write:package:bitbucket` và quyền Write trên repo liên kết.

**Câu 10.** Với Docker CLI local, username khi login nên dùng gì?  
**Đáp án:** Email tài khoản **Atlassian** tạo API token; password là API token.

**Câu 11.** Native Packages variables nào sẵn trong Bitbucket Pipelines?  
**Đáp án:** `BITBUCKET_PACKAGES_USERNAME` và `BITBUCKET_PACKAGES_TOKEN`.

**Câu 12.** Native Pipelines token của repo A có tự đọc package Private liên kết repo B không?  
**Đáp án:** Không; credential gắn **repo đang chạy pipeline**, không tự có quyền chéo repo.

**Câu 13.** Tại sao nên dùng `--password-stdin` thay vì `docker login -p TOKEN`?  
**Đáp án:** Tránh để token thành argument dễ lộ qua log/process information; vẫn cần bảo vệ runner và environment.

**Câu 14.** Docker image tag có mặc định bất biến không?  
**Đáp án:** Không; mặc định mutable, có thể được push lại nếu chưa bật immutable policy.

**Câu 15.** Ai cấu hình immutable tags và ở đâu?  
**Đáp án:** Workspace admin tại **Workspace settings → Packages → Container**, chọn No/All/Some protected tags.

**Câu 16.** Vì sao deploy bằng digest đáng tin hơn `latest`?  
**Đáp án:** Digest tham chiếu nội dung manifest cụ thể, trong khi tag mutable có thể trỏ sang bản khác.

**Câu 17.** Giới hạn mỗi layer và upload của Bitbucket registry?  
**Đáp án:** **32 GB/layer**, **7 phút/upload** theo tài liệu hiện hành.

**Câu 18.** Có thể dùng mọi OCI Distribution API để xóa image/tag không?  
**Đáp án:** Không; registry chưa hỗ trợ direct `DELETE` và tags APIs đầy đủ, phải dùng phương thức được hỗ trợ.

**Câu 19.** Xóa một image tag xong, dung lượng có giảm ngay không?  
**Đáp án:** Không bảo đảm; blobs có thể còn được tham chiếu và garbage collection chạy bất đồng bộ.

**Câu 20.** Registry publish thành công có chứng minh ứng dụng đã deploy Production an toàn không?  
**Đáp án:** Không. Cần scan/test, signed provenance nếu chính sách yêu cầu, release approval, deployment bằng digest, health check và giám sát hệ thống đích.

## 19. Ghi nhớ

**Bitbucket Packages Container Registry** lưu container images tại **`crg.apkg.io/<workspace>/<package>`** và liên kết mỗi package với một repository để kế thừa quyền. **Admin tạo package trước**, **Write push**, **Read pull**; Private là mặc định, Internal nới quyền đọc cho thành viên workspace nhưng không mở source hoặc cho phép ghi. Khi thao tác local, dùng Atlassian API token với scopes `read:package:bitbucket` và `write:package:bitbucket` đúng nhu cầu; trong Pipelines, ưu tiên native `BITBUCKET_PACKAGES_USERNAME/TOKEN` cho package **cùng repo**. Để phát hành đáng tin, **build/test trước, push tag truy vết, ghi digest thật, bảo vệ immutable release tags, deploy cùng digest qua các môi trường và kiểm tra health**. Theo dõi Storage/Network meters, tuân thủ các giới hạn OCI và không coi push thành công là release Production thành công.

### Tài liệu tham khảo chính thức

- [Atlassian — Set up and use packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): Standard/Premium, Private/Internal, package API token scopes, native Pipelines credentials và quyền theo repository.
- [Atlassian — Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/): tạo package trước push, host `crg.apkg.io`, Docker CLI, Pipelines pipe, giới hạn OCI/layer/upload và garbage collection.
- [Atlassian — Set up and use immutable tags in the container registry](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-immutable-tags-in-the-container-registry/): workspace admin, No/All/Some protection, RE2 pattern, rule limits và ảnh hưởng tới tags.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_PACKAGES_USERNAME`/`BITBUCKET_PACKAGES_TOKEN` và secured variables.
- [Atlassian — Docker image options](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/): private build images, image username/password và phạm vi môi trường chạy.
- [Atlassian — Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): Docker daemon/service và build containers trong CI.
- [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): Packages Storage/Network meters, cách xem mức sử dụng và overages.
- [Atlassian — Simplify container management with Bitbucket Packages (GA, 03/12/2025)](https://www.atlassian.com/blog/bitbucket/bitbucket-packages-container-registry): bối cảnh GA và tích hợp source/CI/artifact.
- [Atlassian — Authenticate Bitbucket Packages with native Pipelines authentication](https://www.atlassian.com/blog/bitbucket/authenticate-bitbucket-packages-with-native-pipelines-authentication): credential repo-scoped tự động và ví dụ push.
- [Atlassian — Prevent container image overwrites with immutable tags (04/06/2026)](https://www.atlassian.com/blog/bitbucket/prevent-container-image-overwrites-with-immutable-tags-in-bitbucket-packages): giải thích cơ chế bảo vệ tag phiên bản/phát hành.
