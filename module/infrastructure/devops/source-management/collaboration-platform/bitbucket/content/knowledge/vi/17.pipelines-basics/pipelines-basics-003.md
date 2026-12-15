# Hiểu image, step, script và vòng đời môi trường chạy

Một lập trình viên vừa push commit lên nhánh `feature/PAY-184-checkout-validation` trong Bitbucket. Nhóm muốn hệ thống tự tải mã, cài dependency, chạy unit test và tạo bản build trước khi reviewer quyết định merge pull request (PR). **Bitbucket Pipelines** cho phép mô tả chuỗi công việc ấy bằng tệp `bitbucket-pipelines.yml` đặt trong repository. Nhưng ba từ thường gây nhầm nhất là **`image`**, **`step`** và **`script`**: image tạo môi trường gì; step tồn tại bao lâu; những lệnh nào chạy chung với nhau; và tại sao file vừa tạo ở step trước lại biến mất ở step kế tiếp?

Bài thuộc chương **Pipelines cơ bản** của mô-đun **COLLABORATION_BITBUCKET** — học tổ chức cộng tác qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật thay đổi/phát hành. Bài giải thích **Bitbucket Cloud Pipelines** trên hạ tầng Docker do Atlassian quản lý hoặc **Linux Docker runner**. Các runner **Linux Shell, Windows và macOS** có vòng đời môi trường khác, được phân biệt ở phần sau. Các repository và lệnh theo ứng dụng dùng trong ví dụ là giả định; không thực hiện triển khai thật.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của tệp `bitbucket-pipelines.yml`, trigger, `image`, `step` và `script`.
2. Phân biệt **Docker image**, **container đang chạy** và **application artifact** được build từ mã nguồn.
3. Xác định image ở **mức toàn file** và image **ghi đè cho từng step**.
4. Đọc và viết `script` theo thứ tự; hiểu mã thoát lệnh, trạng thái step và `after-script`.
5. Mô tả vòng đời: **trigger → cấp môi trường → clone → tải cache/artifact → chạy script → lưu kết quả → hủy môi trường**.
6. Giải thích vì sao **file tạm, package cài trong container, process và biến `export`** không tự tồn tại qua các step Docker.
7. Dùng **artifacts** truyền file giữa step, **caches** tăng tốc cài dependencies và **variables** cấu hình môi trường.
8. Phân biệt chạy pipeline trên commit branch và trên PR; biết cách xem log và xử lý lỗi phổ biến.
9. Xây dựng pipeline hai step đơn giản và kiểm chứng đúng kết quả trên Bitbucket Cloud.

## 2. Bức tranh tổng thể: pipeline, step và script

**Pipeline** là một lượt chạy tự động hóa CI/CD trên một nguồn kích hoạt đã cấu hình (chẳng hạn push commit, tạo/cập nhật PR, tạo tag, chạy thủ công). **Step** là một đơn vị thực thi trong pipeline. Với mô hình Docker tiêu chuẩn, mỗi step có một container riêng. **Script** là danh sách câu lệnh cần thực hiện **bên trong step đó**.

```mermaid
flowchart TD
    A["Push commit / cập nhật PR"]
    B["Đọc bitbucket-pipelines.yml"]
    C["Pipeline run"]
    D["Step 1: image node<br/>script: npm ci, npm test"]
    E["Step 2: image node<br/>script: npm run build"]
    F["Step 3: image alpine<br/>script: kiểm tra artifact"]
    G["Kết quả build và logs<br/>hiển thị trong Bitbucket"]
    A --> B --> C --> D --> E --> F --> G
```

| Khái niệm | Cấp cấu hình | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- | --- |
| `pipelines` | Gốc YAML | **Khi nào** và **luồng nào** sẽ chạy? | `default`, `branches`, `pull-requests`, `tags`, `custom`. |
| `image` | Gốc YAML, step hoặc service | **Môi trường container nào** có sẵn công cụ, thư viện và hệ điều hành nền? | `node:22-bookworm`, `alpine:3.20`. |
| `step` | Dưới một pipeline | **Đơn vị thực thi độc lập** có script, logs, cache, artifact, giới hạn tài nguyên nào? | `Build and test`. |
| `script` | Trong step | **Chạy những lệnh gì, theo thứ tự nào?** | `npm ci` rồi `npm test`. |
| `artifacts` | Trong step | **File đầu ra nào cần giữ lại để chuyển tiếp?** | `dist/**` hoặc `output/**`. |
| `caches` | Trong step/definitions | **Dữ liệu tái sử dụng nào giúp chạy nhanh hơn** ở các lần build? | Cache gói npm. |
| `services` | Trong step/definitions | **Container hỗ trợ nào** chạy bên cạnh script? | PostgreSQL, Docker daemon. |

Một step có thể chạy **nhiều câu lệnh**; ngược lại, một pipeline có thể gồm **nhiều step**. Không cần tách mỗi lệnh thành một step: làm vậy khiến mỗi lệnh lại phải chuẩn bị một môi trường riêng và không chia sẻ filesystem đang chạy theo cách mặc định.

## 3. Tệp bitbucket-pipelines.yml được đọc thế nào?

`bitbucket-pipelines.yml` được đặt tại **thư mục gốc của Git repository**. Bitbucket Cloud phải được bật **Pipelines** cho repository. Khi một trigger khớp cấu hình, dịch vụ đọc định nghĩa pipeline liên quan tới commit/branch được chạy và thực thi các step.

### 3.1. Ví dụ nhỏ nhất để học

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Hello from Bitbucket Pipelines
        script:
          - echo "Hello from a fresh container"
          - pwd
          - test -f bitbucket-pipelines.yml
```

Ý nghĩa theo từng lớp:

1. `image: alpine:3.20` chọn môi trường Alpine Linux cho step Docker.
2. `pipelines:` khai báo các luồng tự động hóa.
3. `default:` là pipeline chạy cho các push branch không có định nghĩa branch riêng phù hợp.
4. `- step:` bắt đầu một đơn vị thực thi, có vùng logs/trạng thái riêng.
5. `name:` là tên thuận tiện hiển thị trong Bitbucket UI.
6. `script:` chứa danh sách lệnh theo thứ tự: in thông báo, hiển thị đường dẫn làm việc, rồi kiểm tra file YAML đã được clone.

Lệnh `test -f bitbucket-pipelines.yml` trả mã thoát `0` nếu file tồn tại; nếu không tồn tại, nó trả non-zero khiến step báo lỗi. Mô hình này cho người học thấy **status phản ánh kết quả lệnh**, không phải chỉ việc image tải về được.

### 3.2. Cấu trúc YAML cần đọc đúng

- Dùng **dấu cách**, không dùng tab để thụt lề YAML.
- `pipelines` là đối tượng, `default` là danh sách, `- step` là một phần tử danh sách, còn `script` lại là danh sách lệnh.
- Chữ `image` có thể nằm ở đầu file hoặc bên trong từng `step`. Nếu step có image riêng, image đó **ghi đè** image ở đầu file cho step đó.
- Các câu lệnh chứa ký tự `: ` (dấu hai chấm theo sau khoảng trắng) hoặc các ký tự YAML đặc biệt cần được **quote toàn bộ** để YAML coi là chuỗi.
- Phần `# ...` là comment YAML, không phải lệnh shell.
- Không có nghĩa một file tên `bitbucket-pipelines.yml` sẽ tự chạy nếu repository chưa bật Pipelines hoặc trigger không khớp.

Ví dụ cách quote một lệnh có dấu hai chấm:

```yaml
script:
  - 'echo "Commit: $BITBUCKET_COMMIT"'
```

Nếu không quote toàn bộ, parser YAML có thể hiểu ký tự `: ` trong lệnh thành một cặp key-value và từ chối cấu hình.

## 4. image: chọn bộ công cụ cho môi trường chạy

### 4.1. Docker image khác Docker container

**Docker image** là một mẫu bất biến về nội dung ở một phiên bản cụ thể, mô tả filesystem và các chương trình đã được đóng gói. **Container** là một phiên bản **đang thực thi** được tạo từ image. Với pipeline tiêu chuẩn, Bitbucket tải/chuẩn bị image rồi khởi động container để chạy script.

| Vật thể | Chứa gì? | Ví dụ | Vòng đời |
| --- | --- | --- | --- |
| **Base/build image** | Hệ điều hành nền, runtime, công cụ và thư viện đã cài sẵn. | `node:22-bookworm` chứa Node.js/npm. | Được chọn khi khởi tạo step; bản image có thể được tải/cached. |
| **Build container** | Tiến trình shell, filesystem có thể ghi, working directory, biến môi trường. | Container chạy `npm ci` và `npm test`. | Thường chỉ tồn tại trong một step Docker. |
| **Source repository** | Các tệp Git checkout vào thư mục clone. | `package.json`, `src/...`, `bitbucket-pipelines.yml`. | Thường clone lại vào mỗi step, trừ khi thay đổi cấu hình clone. |
| **Application artifact** | Sản phẩm do script build sinh ra. | `dist/app.js`, JAR, report kiểm thử. | Muốn giữ cho step sau cần khai báo `artifacts` hoặc lưu ngoài. |

**`image` trong YAML không có nghĩa Bitbucket tự build Dockerfile của ứng dụng.** Nếu muốn build một image từ `Dockerfile` trong repository, phải có lệnh `docker build` và môi trường Docker daemon/service phù hợp. Đây là một tác vụ khác với chọn image dùng **để chạy step**.

### 4.2. Image toàn cục và image riêng từng step

```yaml
image: node:22-bookworm

pipelines:
  default:
    - step:
        name: Node environment
        script:
          - node --version
          - npm --version
    - step:
        name: Alpine environment
        image: alpine:3.20
        script:
          - cat /etc/os-release
```

Step đầu sử dụng `node:22-bookworm` từ cấp toàn file. Step thứ hai dùng `alpine:3.20` vì đã khai báo `image` riêng. Trong Alpine tối giản **không nên giả định có Node.js hoặc npm**; nếu cần npm, chọn image Node hoặc cài công cụ phù hợp trong step.

Nếu không khai báo image cho Docker step, Bitbucket Cloud dùng image mặc định do Atlassian cung cấp (tài liệu `image` hiện ghi `atlassian/default-image:latest`). Dùng image ngôn ngữ cụ thể giúp người học biết trước các công cụ có sẵn và giảm thao tác cài đặt.

### 4.3. Vì sao chọn tag hoặc digest cụ thể?

Một tag quá rộng như `node:latest` có thể trỏ sang phiên bản runtime mới, làm build hôm nay khác hôm trước. Trong CI/CD, nên:

- Chọn runtime phù hợp ứng dụng và khóa phiên bản đủ cụ thể (ví dụ `node:22-bookworm`).
- Với hệ thống cần tái lập nghiêm ngặt, cân nhắc **pin theo image digest** và quy trình nâng cấp được kiểm soát.
- Cập nhật image định kỳ để xử lý lỗ hổng, không để một tag cũ không được duy trì mãi.
- Chỉ dùng image từ registry/publisher tin cậy; quét image và dependency.
- Đối với private registry, dùng `image` dạng block và biến bí mật cho `username`/`password`; không nhúng mật khẩu trực tiếp trong YAML.

### 4.4. Không phải mọi runner đều dùng image

Ở hạ tầng Bitbucket Cloud tiêu chuẩn và **Linux Docker self-hosted runner**, `image` xác định Docker container cho step. Nhưng với **Linux Shell, macOS hoặc Windows runner**, lệnh có thể chạy trực tiếp trên máy runner thay vì tạo Docker container như ví dụ. Khi đó môi trường phụ thuộc phần mềm đã cài trên máy, shell/OS, quyền hệ điều hành và cơ chế dọn dẹp runner. Vì vậy, các kết luận “mỗi step có container mới” trong bài **chỉ áp dụng chắc chắn cho mô hình Docker step**; phải đối chiếu loại runner nếu dùng `runs-on`.

## 5. step: ranh giới của một đơn vị thực thi

Một `step` không chỉ là tiêu đề hiển thị trên màn hình. Nó là **ranh giới về môi trường, logs, trạng thái, giới hạn thời gian và tài nguyên**.

### 5.1. Các thuộc tính step thường gặp

| Thuộc tính | Tác dụng | Ví dụ hoặc ghi chú |
| --- | --- | --- |
| `name` | Tên step trong UI/log. | `Run unit tests`. |
| `image` | Ghi đè image toàn cục. | `python:3.12-slim`. |
| `script` | Danh sách lệnh chính. | `npm ci`, `npm test`. |
| `after-script` | Lệnh chạy sau script dù script thành công/thất bại. | In status, dọn tài nguyên an toàn. |
| `artifacts` | Tệp cần giữ để đưa sang step sau hoặc tải về. | `dist/**`. |
| `caches` | Cache được khôi phục/lưu để tăng tốc. | `node`, `pip` hoặc custom. |
| `services` | Container phụ trợ cho step. | `docker` hoặc database service. |
| `clone` | Cấu hình Git clone cho step. | `depth: full`, `enabled: false`. |
| `size` / `max-time` | Tài nguyên và giới hạn thời gian. | Phụ thuộc gói và loại runner. |
| `trigger` | Có thể yêu cầu xác nhận thủ công cho step sau step đầu. | `manual`. |
| `runs-on` | Chọn self-hosted runner có nhãn phù hợp. | Linux Docker/Shell, Windows, macOS. |
| `deployment` | Gắn step vào môi trường triển khai và biến liên quan. | `staging`, `production`. |

Một pipeline thường chạy các step **theo thứ tự khai báo**. Nếu một step chính thất bại, step tuần tự tiếp theo mặc định không tiếp tục như thể mọi thứ đã pass. Có cơ chế `parallel` để chạy nhiều step đồng thời, cùng các tùy chọn điều khiển luồng nâng cao, nhưng cần hiểu ranh giới môi trường trước khi dùng.

### 5.2. Hai step không dùng chung một container

Ví dụ:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Step A
        script:
          - export MY_FLAG=ready
          - echo "$MY_FLAG"
          - mkdir -p output
          - echo "created in A" > output/message.txt
    - step:
        name: Step B
        script:
          - echo "$MY_FLAG"
          - test -f output/message.txt
```

Trong mô hình Docker tiêu chuẩn, `MY_FLAG` được `export` trong **Step A** không tự trở thành biến môi trường của **Step B**. Tệp `output/message.txt` được tạo trong container A cũng **không được chuyển tự động** sang container B. Vì thế `test -f` ở Step B sẽ **thất bại** trừ khi tệp đã có trong source repository hoặc được chuyển qua cơ chế khác.

Đây là **ví dụ cố tình sai** để giải thích vòng đời; không dùng nó làm pipeline production. Phần 9 sẽ sửa bằng `artifacts`.

## 6. script: các lệnh chạy bên trong step

`script` là một danh sách YAML chứa các lệnh shell hoặc cấu trúc được Pipelines hỗ trợ như Bitbucket Pipe. Trong ví dụ Linux Docker thông thường, lệnh chạy trong shell của container đã được chuẩn bị.

### 6.1. Một step, nhiều lệnh, cùng môi trường

```yaml
image: node:22-bookworm

pipelines:
  default:
    - step:
        name: Test and build
        script:
          - node --version
          - npm ci
          - npm test
          - npm run build
```

Bitbucket chạy các mục trong `script` **theo thứ tự**; không tự tạo container mới hoặc dọn workspace giữa từng lệnh. `npm ci` cài dependencies trong container của step, vì thế `npm test` có thể sử dụng chúng ngay sau đó. Nếu chuyển `npm test` sang step khác, môi trường mới không tự có thư mục `node_modules` vừa cài ở step trước.

Ví dụ giả định repository Node.js có `package.json`, `package-lock.json`, script `test` và `build` hợp lệ. Nếu không có lockfile, `npm ci` có thể báo lỗi; đây là vấn đề đầu vào dự án chứ không phải lỗi Bitbucket.

### 6.2. Thành công và thất bại được xác định thế nào?

Trong shell, lệnh thường trả **exit code 0** khi thành công và **non-zero** khi có lỗi. Bitbucket dựa vào quá trình chạy script để xác định trạng thái step:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Intentional failure example
        script:
          - echo "First command runs"
          - exit 1
          - echo "This should not run"
```

Lệnh `exit 1` **cố ý làm step thất bại**, các lệnh còn lại không được chạy như một flow thành công. Chỉ thử trên branch sandbox nếu muốn quan sát FAILED status.

**Cần tránh các cách che lỗi**, ví dụ `npm test || true`, vì chúng biến lỗi kiểm thử thành exit code 0. Với CI đóng vai trò merge check, một “build xanh giả” là nguy hiểm hơn việc build đỏ rõ nguyên nhân.

### 6.3. Lệnh quá dài nên đưa vào script file

Khi có nhiều logic điều kiện, thay vì nhồi vào YAML, tạo một shell script có review/test rõ ràng trong repository ứng dụng:

```yaml
pipelines:
  default:
    - step:
        name: Application checks
        image: alpine:3.20
        script:
          - sh ./ci/check.sh
```

Lệnh chỉ chạy được nếu `ci/check.sh` tồn tại ở commit được clone và dùng shell phù hợp; ví dụ `sh` tránh yêu cầu tệp có bit executable, nhưng script vẫn phải tương thích POSIX sh. Không gọi script bằng `bash` nếu image chưa có Bash.

### 6.4. after-script và trạng thái lỗi

`after-script` chạy **sau `script` dù script thành công hay thất bại**. Trong phần này, biến `BITBUCKET_EXIT_CODE` cho biết trạng thái step chính, thường `0` nếu thành công hoặc `1` nếu thất bại.

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Run checks
        script:
          - echo "Running checks"
          - test -f bitbucket-pipelines.yml
        after-script:
          - 'echo "Step result code: $BITBUCKET_EXIT_CODE"'
```

Theo tài liệu Atlassian, nếu lệnh trong `after-script` thất bại, các lệnh `after-script` còn lại có thể bị dừng, nhưng **không đổi trạng thái cuối của step** do `script` quyết định. Do đó, không đưa kiểm thử quyết định chất lượng vào `after-script` rồi mong lỗi ở đó làm pipeline đỏ.

## 7. Vòng đời môi trường Docker step từ đầu đến cuối

Đây là phần quan trọng nhất để tránh nhầm “step trước đã cài rồi, sao step sau lại thiếu?”.

```mermaid
sequenceDiagram
    participant BB as Bitbucket Cloud
    participant C1 as Container Step 1
    participant Store as Artifact/cache storage
    participant C2 as Container Step 2
    BB->>C1: Chuẩn bị image và container
    BB->>C1: Clone commit, inject variables
    Store-->>C1: Khôi phục caches/artifacts phù hợp
    C1->>C1: Chạy script theo thứ tự
    C1->>C1: Chạy after-script nếu có
    C1->>Store: Upload artifacts và caches
    BB->>C1: Kết thúc/dọn container
    BB->>C2: Tạo container mới với image Step 2
    BB->>C2: Clone source cho Step 2
    Store-->>C2: Tải artifact/cache đã khai báo
    C2->>C2: Chạy script Step 2
    BB->>C2: Ghi status/logs, kết thúc
```

**Mô hình chính (Bitbucket Cloud Docker/Linux Docker runner):**

1. **Trigger:** Push hoặc sự kiện phù hợp kích hoạt pipeline dựa trên cấu hình YAML.
2. **Khởi tạo step:** Bitbucket chuẩn bị image, container và cấu hình tài nguyên/biến môi trường của step.
3. **Clone:** Mặc định Git clone được thực hiện ở **đầu mỗi step**; mặc định chỉ lấy **50 commit gần nhất** theo cấu hình `clone.depth`, trừ một số trường hợp/luồng đặc thù. `BITBUCKET_CLONE_DIR` cho biết thư mục mã.
4. **Khôi phục dữ liệu:** Bitbucket tải những artifacts từ step trước và caches áp dụng. Thứ tự chi tiết các hoạt động setup có thể thay đổi theo runtime; điều chắc chắn là dữ liệu cần thiết có sẵn trước khi `script` dùng tới nếu tải thành công.
5. **Script:** Các lệnh chạy tuần tự; code, runtime và tệp được tạo nằm trong container hiện tại.
6. **After-script:** Chạy khi `script` hoàn tất hoặc lỗi theo quy tắc được hỗ trợ.
7. **Lưu đầu ra:** Bitbucket thu thập những tệp đã khai báo là `artifacts` và cập nhật cache khi thích hợp; lưu logs/trạng thái.
8. **Kết thúc môi trường:** Container của step được dọn; process, filesystem thay đổi cục bộ và biến tạm không tự còn ở step sau.
9. **Step tiếp:** Nếu luồng cho phép tiếp tục, container mới được dựng và quy trình lặp lại.

### 7.1. Những gì tồn tại và không tồn tại

| Dữ liệu | Còn trong **cùng step**? | Có sẵn **tự động trong step sau**? | Cách chuyển hợp lệ |
| --- | --- | --- | --- |
| File được commit trong Git | Có, sau clone. | Có, vì step sau clone cùng nguồn phù hợp. | Git repository/commit. |
| File `output/report.txt` vừa tạo | Có. | **Không**, nếu không được commit hoặc chuyển. | Khai báo `artifacts`, storage ngoài. |
| `npm install` cài thêm package trong container | Có. | **Không mặc định**. | Cài lại trong step, custom image hoặc cache phù hợp. |
| Biến `export MODE=staging` trong script | Có trong shell/step tương ứng. | **Không** qua boundary mặc định. | Pipeline/repository variables, `output-variables` hoặc artifact tùy mục đích. |
| Process background do script chạy | Có nếu process còn sống trong step. | **Không** trên môi trường container mới. | Khởi động lại service hoặc dùng external service. |
| Build logs/status | Có trong step. | UI/API có thể xem sau đó. | Bitbucket lưu lịch sử pipeline theo cơ chế sản phẩm. |
| Artifacts đã khai báo | Có sau khi tạo. | Có ở step sau khi được tải theo cấu hình. | `artifacts`. |
| Cache dependencies | Có trong step dùng cache. | **Có thể** được khôi phục theo key/chính sách, không bảo đảm là nguồn dữ liệu chuẩn. | `caches`. |

**Không nên dựa vào trạng thái “may mắn còn lại” của self-hosted shell runner** để chia sẻ data giữa build: đó có thể là nguồn lỗi tái lập và rò rỉ thông tin. Dù loại runner nào, muốn quy trình tin cậy cần cơ chế lưu/đồng bộ có chủ đích.

### 7.2. Git clone có thể được tùy chỉnh

Ví dụ dự án cần toàn bộ Git history để tính version:

```yaml
clone:
  depth: full

pipelines:
  default:
    - step:
        name: Inspect git history
        image: alpine/git:2.47.2
        script:
          - git log --oneline -n 5
```

`depth: full` khiến clone có lịch sử đầy đủ, tốn thời gian/băng thông hơn; chỉ bật khi thực sự cần. `clone.enabled: false` có thể bỏ clone cho step không cần source. Với ứng dụng cần source, tắt clone sẽ khiến script như `npm test` thiếu mã.

Đoạn ví dụ này minh họa **tùy chỉnh clone**, không yêu cầu mọi repository phải dùng một phiên bản `alpine/git` cụ thể. Khi sử dụng image bên thứ ba, kiểm tra nguồn image và tag có tồn tại tại thời điểm chạy.

## 8. Thực hành thứ nhất: chạy pipeline tối giản

### 8.1. Chuẩn bị

Dùng **repository sandbox** trong workspace bạn có quyền, giả sử `acme-eng/pipeline-lab`. Tạo nhánh `feature/pipeline-first-run`; không sửa pipeline đang deploy production chỉ để thực hành.

1. Đăng nhập Bitbucket Cloud, chọn đúng repository.
2. Vào **Pipelines**; bật Pipelines nếu repository chưa được bật, theo giao diện được cấp quyền.
3. Tạo file `bitbucket-pipelines.yml` ở **gốc repository** hoặc commit từ Git local.
4. Dùng cấu hình `alpine:3.20` ở phần 3.1.
5. Commit và push trên nhánh thử; mở trang **Pipelines** để xem lượt chạy.
6. Chọn pipeline run, mở step **Hello from Bitbucket Pipelines** và xem các nhóm log setup/clone/script.

Kết quả mong đợi: step hiển thị **Successful/Passed**, log chứa dòng `Hello from a fresh container`, đường dẫn làm việc và `test -f` thành công.

Nếu pipeline không chạy, hãy kiểm tra `Pipelines enabled`, tên file ở gốc repository, trigger `default`, commit chứa YAML và quyền repository.

### 8.2. Đọc log đúng thứ tự

Trên giao diện Pipelines, phân biệt:

- **Build setup:** thông tin chuẩn bị môi trường, clone, cache/artifact hoặc image; lỗi ở đây có thể xảy ra **trước `script`**.
- **Build script:** những câu lệnh trong `script` và stdout/stderr của chúng.
- **After-script:** các lệnh sau khi script chính hoàn thành.
- **Artifact/cache handling:** tệp được tải/lưu theo cấu hình.
- **Step result:** mã thành công/thất bại và trạng thái cuối.

Không kết luận “lỗi Node.js” khi script chưa từng chạy vì image pull hoặc clone thất bại. Hãy xác định **lớp** đang lỗi trước khi sửa YAML.

## 9. Thực hành thứ hai: chuyển file qua hai step bằng artifacts

Pipeline này chạy được trên repository sandbox có file `bitbucket-pipelines.yml`, không đòi ứng dụng Node.js hay database. Nó tạo file trong step A rồi dùng file ấy ở step B:

```yaml
image: alpine:3.20

pipelines:
  default:
    - step:
        name: Generate build metadata
        script:
          - mkdir -p output
          - printf 'commit=%s\n' "$BITBUCKET_COMMIT" > output/build-info.txt
          - test -s output/build-info.txt
          - cat output/build-info.txt
        artifacts:
          - output/**

    - step:
        name: Verify artifact in a new container
        script:
          - test -f output/build-info.txt
          - cat output/build-info.txt
```

### 9.1. Từng bước diễn ra

1. Step A tạo một container từ `alpine:3.20`, clone repository.
2. `mkdir` tạo thư mục `output`; `printf` ghi SHA do biến `BITBUCKET_COMMIT` cung cấp vào `output/build-info.txt`.
3. `test -s` bảo đảm file có nội dung; `cat` in file để kiểm tra.
4. Khi step A kết thúc, Bitbucket lưu `output/**` thành **shared artifact**.
5. Step B tạo **container mới**, clone repository và tải artifact đã lưu.
6. `test -f output/build-info.txt` thành công **không phải do filesystem container A được giữ nguyên**, mà vì Bitbucket đã tải artifact vào workspace step B.

Nếu bỏ ba dòng cấu hình:

```yaml
artifacts:
  - output/**
```

thì Step B không còn được đảm bảo có tệp `output/build-info.txt`. Đây là cách quan sát rõ nhất sự khác nhau giữa **môi trường step** và **dữ liệu được xuất ra có chủ đích**.

### 9.2. Artifacts có thời hạn và phạm vi

Theo tài liệu Bitbucket Cloud, artifacts cần nằm trong thư mục clone và khai báo **đường dẫn tương đối**. Artifacts được cung cấp cho các step tiếp theo của pipeline khi phù hợp; loại **shared** dùng để truyền giữa các step, còn **scoped** hoặc **test-reports** có hành vi riêng. Artifacts hiện thường được giữ **14 ngày**, với giới hạn kích thước được Atlassian công bố; không coi là kho lưu dài hạn hay thay thế artifact registry cho bản phát hành.

Nếu file thiếu ở Step B:

- Kiểm tra file thật sự được tạo trong `BITBUCKET_CLONE_DIR`.
- Kiểm tra glob `output/**` có khớp file không.
- Kiểm tra step A kết thúc và artifact upload thành công.
- Kiểm tra step B có tắt tải artifacts bằng `artifacts: download: false` không.
- Với `parallel`, đừng giả định artifacts của một step đã sẵn sàng ngay trong step cùng nhóm song song.

## 10. Ví dụ thực tế: CI cho một pull request Node.js

Nhóm `PAYMENTS` có repository `checkout-api` với `package.json`, `package-lock.json`, các script `test` và `build`. Nhóm muốn test trước, build sau, rồi kiểm tra artifact được chuyển sang step Alpine.

```yaml
image: node:22-bookworm

pipelines:
  pull-requests:
    "**":
      - step:
          name: Unit tests
          script:
            - node --version
            - npm ci
            - npm test

      - step:
          name: Build application
          script:
            - npm ci
            - npm run build
          artifacts:
            - dist/**

      - step:
          name: Inspect build artifact
          image: alpine:3.20
          script:
            - test -d dist
            - find dist -type f
```

**Giải thích vòng đời:**

- Hai step đầu đều dùng Node image toàn cục, nhưng **không phải cùng một container**. Vì vậy ví dụ có `npm ci` ở cả hai step.
- Step Build tạo thư mục `dist`. Điều này chỉ đúng nếu script `npm run build` của dự án thật xuất file vào `dist`; nếu dự án xuất ra `build` hoặc `target` thì cần sửa glob.
- Step cuối chọn Alpine image riêng, không cần Node để chỉ đọc danh sách file; nó dùng artifact đã tải từ step Build.
- `pull-requests: "**"` chạy khi PR phù hợp được tạo/cập nhật, không phải tên của target branch. Bitbucket có hành vi clone/merge thử theo luồng PR để kiểm tra thay đổi trong ngữ cảnh nhánh đích.

**Lưu ý trigger:** Nếu cùng repository có `default` hoặc `branches` và thêm `pull-requests`, một push có thể kích hoạt **cả branch/default pipeline lẫn PR pipeline**. Tính riêng chi phí build và chính sách merge checks; không hiểu hai lần chạy là Bitbucket vô cớ nhân đôi step.

## 11. Trigger không quyết định image hoặc filesystem

`pipelines` có nhiều điều kiện bắt đầu. Chúng quyết định **khi nào pipeline khởi chạy**, còn `image`/`step`/`script` quyết định **môi trường và hành động trong pipeline**.

| Trigger | Khi nào dùng | Điểm cần nhớ |
| --- | --- | --- |
| `default` | Push branch không khớp định nghĩa branch riêng. | Không mặc định đồng nghĩa “chỉ chạy trên main”. |
| `branches` | Quy trình riêng cho `main`, `release/*`, `feature/*`. | Match theo **tên branch**; pattern cần quote khi có ký tự đặc biệt. |
| `pull-requests` | Review PR trước khi merge. | Chạy theo **source branch/PR event**, có thể song song với branch pipeline. |
| `tags` | Build/release theo tag Git. | Không mặc định chạy mọi khi push branch. |
| `custom` | Pipeline được gọi thủ công (hoặc lịch chạy/API khi được cấu hình). | Không tự khởi động chỉ vì push commit. |

Ví dụ một pipeline chạy riêng khi push vào `main`:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Main branch smoke check
          script:
            - 'echo "Main commit: $BITBUCKET_COMMIT"'
```

Cấu hình này **chỉ là smoke check**, không phải quy trình deploy. Nếu thêm step phát hành, phải có branch restrictions, quyền deploy và phê duyệt phù hợp; không dùng pipeline test đơn giản để tự đưa mã vào production.

## 12. Cache, artifact, biến môi trường và service khác nhau

### 12.1. Artifacts dùng để chuyển sản phẩm của một step

Artifacts có mục đích chính: **giữ đầu ra có ý nghĩa** như file build, báo cáo test, file kiểm tra, ảnh screenshot hoặc gói phát hành để step sau lấy lại. Tệp được đưa vào artifact phải được **khai báo**; toàn bộ filesystem container không được sao chép.

### 12.2. Caches dùng để tiết kiệm thời gian

Cache giúp khôi phục dữ liệu đã được tải/cài ở các lần chạy trước: npm packages, Gradle/Maven cache, pip wheel cache, Docker layers, v.v.

```yaml
image: node:22-bookworm

pipelines:
  default:
    - step:
        name: Install and test with npm cache
        caches:
          - node
        script:
          - npm install
          - npm test
```

Đây là ví dụ dùng cache `node` có sẵn, thường liên quan tới `node_modules`. Với ứng dụng yêu cầu cài đặt tái lập bằng `npm ci`, cần lưu ý `npm ci` có thể xóa/thiết lập lại `node_modules`, làm cache kiểu này ít hiệu quả; nhóm có thể cấu hình custom cache cho thư mục npm download cache và dùng `npm ci --prefer-offline`.

**Không xem cache là nơi chứa dữ liệu bắt buộc.** Cache có thể hết hạn, bị xóa hoặc không khớp key; pipeline phải chạy **đúng** ngay cả khi cache trống. Nếu code chỉ build thành công khi còn cache từ một lần chạy cũ, đó là dấu hiệu cần sửa dependency management.

### 12.3. Variables dùng để cấu hình, không phải copy file

Bitbucket Pipelines cung cấp biến mặc định, ví dụ:

| Biến | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | SHA commit gắn với lượt chạy. | Các pipelines có biến mặc định. |
| `BITBUCKET_CLONE_DIR` | Thư mục checkout source trong môi trường chạy. | Các pipelines có biến mặc định. |
| `BITBUCKET_BUILD_NUMBER` | Số thứ tự build của repository. | Các pipelines có biến mặc định. |
| `BITBUCKET_REPO_SLUG` | Slug repository. | Các pipelines có biến mặc định. |
| `BITBUCKET_BRANCH` | Tên source branch trong ngữ cảnh branch. | Chỉ khi có ngữ cảnh branch phù hợp; không dựa vào nó cho mọi tag/PR. |
| `BITBUCKET_PR_ID` | ID pull request. | Chỉ PR pipeline. |
| `BITBUCKET_TAG` | Tên tag. | Chỉ tag pipeline. |
| `BITBUCKET_EXIT_CODE` | Trạng thái step chính. | Trong `after-script`. |

Bạn có thể khai báo **Workspace variables**, **Repository variables**, **Deployment variables** và biến riêng khi kích hoạt pipeline. Thứ tự ưu tiên và phạm vi áp dụng theo tài liệu Bitbucket. Secret cần được tạo dưới dạng **secured variable** hoặc quản lý bằng secret manager; **không hard-code API token, SSH private key hoặc mật khẩu registry** trong YAML.

Lệnh `export VERSION=1.2.3` trong Step A không tự đưa `VERSION` sang Step B. Bitbucket hỗ trợ cơ chế **shared pipeline variables** qua `output-variables` và đường dẫn `BITBUCKET_PIPELINES_VARIABLES_PATH` với giới hạn riêng. Đó là cơ chế có chủ đích; tránh ghi secret vào shared variables hoặc artifacts.

### 12.4. Service container không phải build image

Nếu unit/integration test cần PostgreSQL, có thể khai báo **service container** dùng image database. Khi step chạy, service hỗ trợ ứng dụng/test; nó **khác** image chứa shell/Node/Python dùng để chạy `script`.

```yaml
image: node:22-bookworm

definitions:
  services:
    postgres:
      image: postgres:16-alpine
      variables:
        POSTGRES_DB: checkout_test
        POSTGRES_USER: checkout_ci
        POSTGRES_PASSWORD: $TEST_DB_PASSWORD

pipelines:
  default:
    - step:
        name: Integration tests
        services:
          - postgres
        script:
          - npm ci
          - npm run test:integration
```

Đây là cấu hình **minh họa**, chỉ chạy được nếu ứng dụng có `test:integration`, password test được cấp như secured variable và test biết kết nối service đúng hostname/cổng. Không dùng credential database production; service chỉ phục vụ step liên quan, không được coi là database lâu dài.

Nếu muốn chạy lệnh `docker build`, cần Docker daemon/service và quyền runtime thích hợp; có image Docker CLI trong step **chưa bảo đảm** bạn có daemon. Trong Bitbucket Cloud, có thể khai báo `services: - docker` theo tài liệu Docker Pipelines.

## 13. Lưu ý về runner, mạng, thời gian và bảo mật

### 13.1. Self-hosted runner làm thay đổi giả định môi trường

| Môi trường | `image`/container | Điều cần thận trọng |
| --- | --- | --- |
| Bitbucket Cloud managed Docker runtime | Mỗi step có Docker container riêng. | Không coi dữ liệu container là bền vững. |
| Linux Docker self-hosted runner | Step chạy bằng Docker container do runner quản lý. | Tài nguyên, Docker daemon, networking và secret do tổ chức vận hành. |
| Linux Shell runner | Lệnh thực thi trực tiếp trong shell của host. | Phần mềm/cấu hình có thể còn lại trên máy; cần cleanup và isolation chủ động. |
| Windows runner | Shell Windows trên host theo runtime hỗ trợ. | Cú pháp shell, đường dẫn và biến dùng `$env:VAR` khác Linux. |
| macOS runner | Lệnh chạy trong môi trường macOS của host. | Công cụ/đường dẫn phụ thuộc máy và chính sách runner. |

Nếu chuyển cùng YAML từ Cloud Docker sang Linux Shell runner mà không đổi script, không thể mặc định image Node sẽ cài sẵn trên host. Kiểm tra `runs-on`, nhãn runner, loại OS và toolchain trước khi kết luận cấu hình đúng.

### 13.2. Thời gian và tài nguyên

Mỗi step có giới hạn thời gian, bộ nhớ/tài nguyên theo runtime và gói. Có thể dùng `size` hoặc `max-time` khi phù hợp. Trước khi tăng tài nguyên:

- Xem lệnh nào chậm nhất và log về OOM/timeout.
- Kiểm tra cache, image size, độ sâu clone và tệp tải ngoài.
- Hạn chế cài đi cài lại công cụ không cần thiết; cân nhắc image chuyên dụng tin cậy.
- Đưa test nặng vào step riêng khi hữu ích và nhận diện rõ artifact/dependency.

### 13.3. Ngăn pipeline trở thành đường vượt quyền

Pipeline chạy code từ repository; một PR chưa tin cậy có thể sửa script YAML hoặc tệp shell được gọi. Nếu runner/step có token có quyền merge, push `main` hoặc deploy production, thay đổi script có thể trở thành rủi ro bảo mật.

Biện pháp cơ bản:

1. Review thay đổi `bitbucket-pipelines.yml` và script CI như code quan trọng.
2. Dùng secured variables và nguyên tắc **ít đặc quyền**, tránh đưa token production vào step chạy code PR chưa review.
3. Bảo vệ nhánh `main` bằng branch restrictions và quy tắc PR/merge checks phù hợp.
4. Phân tách build/test với deploy; triển khai cần quyền môi trường và chính sách approval riêng.
5. Với runner tự quản, hạn chế mạng, quyền host và tài khoản cloud; cập nhật runner thường xuyên.
6. Không in secret bằng `echo` hoặc `set -x`; lưu log/artifacts theo chính sách bảo mật.

Build xanh nghĩa là **những lệnh đã cấu hình và thực sự chạy đã trả kết quả đạt**; nó không chứng minh mọi yêu cầu bảo mật và nghiệp vụ đều đúng. Để dùng CI làm merge gate, phải kiểm tra build status gắn đúng commit và chế độ cưỡng chế merge checks của gói Bitbucket Cloud.

## 14. Các lỗi thường gặp khi học image, step và script

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| `npm: not found` | Chọn image Alpine tối giản thay vì Node image, hoặc dùng Shell runner thiếu Node. | Kiểm tra image/runner và chọn môi trường có Node/npm. |
| `python: not found` | Image không có Python hoặc PATH không đúng. | Dùng image Python phù hợp, xem `python --version`. |
| Lệnh chạy ở Step A nhưng Step B báo thiếu `node_modules` | Mỗi Docker step là môi trường riêng. | Cài lại dependencies, dùng cache đúng mục đích; không coi container A còn sống. |
| Step B báo không thấy file `dist/app.js` | Không khai báo artifact, glob sai hoặc build không tạo file. | Khai báo `artifacts` ở step tạo file, kiểm tra vị trí đầu ra. |
| `export FLAG=1` không còn ở step sau | Export chỉ thay đổi môi trường của step hiện tại. | Dùng repository/pipeline variables hoặc `output-variables`. |
| Pipeline không khởi chạy sau push | Pipelines chưa bật, YAML chưa có ở commit, hoặc trigger/pattern không khớp. | Kiểm tra Settings/Pipelines, file gốc và quy tắc `default`/`branches`. |
| YAML báo lỗi ở dòng `echo "key: value"` | Dấu `: ` không được quote toàn lệnh. | Đặt toàn bộ lệnh trong dấu nháy YAML. |
| YAML báo cấu trúc `step` hoặc `script` sai | Thụt lề sai, dùng tab hoặc thiếu dấu `-`. | Đối chiếu ví dụ, dùng YAML validator và spaces. |
| Lệnh `./ci/check.sh` không chạy | Thiếu file, thiếu execute bit, sai shebang/shell hoặc CRLF. | Kiểm tra file ở commit, chọn `sh ./ci/check.sh` nếu phù hợp, sửa line endings. |
| `npm ci` thất bại trên dự án mới | Không có `package-lock.json` hoặc lockfile mâu thuẫn. | Cập nhật lockfile bằng quy trình quản lý dependency, không tắt kiểm thử tùy tiện. |
| Test fail nhưng step xanh | Script che lỗi bằng `|| true` hoặc không trả non-zero. | Bảo toàn exit code và đảm bảo pipeline fail khi test fail. |
| `after-script` bị lỗi nhưng step xanh | Lỗi after-script không đổi trạng thái script chính. | Đưa kiểm tra quyết định vào `script`, dùng after-script cho cleanup/logging. |
| `docker build` không kết nối daemon | Chưa bật Docker service/daemon. | Cấu hình `services: - docker` cho runtime hỗ trợ, kiểm tra quyền Docker. |
| Cùng push nhưng thấy hai pipeline | `default`/`branches` và `pull-requests` cùng khớp. | Kiểm tra start conditions, lựa chọn cấu hình phù hợp và chi phí. |
| Pipeline chạy tại commit khác mong đợi | Nhầm branch/tag/PR context hoặc YAML của commit khác. | Xem `BITBUCKET_COMMIT`, source/destination, commit trong UI. |
| Build bị timeout hoặc OOM | Script quá lâu, image/tool quá nặng hoặc runner thiếu tài nguyên. | Đo step, tối ưu cache, xem `size`/`max-time` và runner capacity. |
| Private image không pull được | Registry credential sai, image/tag không tồn tại, registry bị chặn mạng. | Kiểm tra `image.name`, quyền registry và secured variables. |
| Thấy file còn trên Shell runner dù không có artifact | Host có trạng thái tồn đọng từ lần chạy trước. | Không dựa vào dữ liệu tồn đọng; cleanup host, chuẩn hóa môi trường. |

### 14.1. Chẩn đoán theo thứ tự

1. **Trigger:** pipeline có được chọn và khởi chạy không?
2. **Parse YAML:** Bitbucket có đọc được file và đúng điều kiện không?
3. **Image/runner:** Có tải image và dựng môi trường được không?
4. **Clone:** Source đúng commit, file và dependency đầu vào có mặt chưa?
5. **Script:** Lệnh nào đầu tiên trả lỗi non-zero? Có che exit code không?
6. **Artifact/cache:** Dữ liệu từ step trước có được tải đúng chưa?
7. **Permission/secret/network:** Có bị thiếu quyền hoặc registry/dependency service không?
8. **Status/PR:** Build có gắn với đúng commit PR, có cần re-run hay sửa code?

Không tăng quyền Admin hoặc bỏ branch restrictions chỉ để “pipeline chạy xanh”; phải xác định lớp lỗi trước.

## 15. Bài tập: vẽ lại vòng đời step theo log thực tế

### 15.1. Bối cảnh

Nhóm giả định `PAYMENTS` có repository `checkout-api` trong workspace `acme-eng`. Developer **An** làm ở nhánh `feature/PAY-184-validation`, reviewer **Bình** đọc PR, maintainer **Chi** chỉ merge khi kiểm thử phù hợp.

Yêu cầu của bài thực hành:

- Hiểu image được dùng ở mỗi step.
- Quan sát lệnh trong `script` theo thứ tự.
- Chứng minh tệp đầu ra đi qua `artifacts` chứ không do container cũ còn tồn tại.
- Đọc trạng thái pipeline mà không cần triển khai hệ thống thật.

### 15.2. Các bước

1. Trên **repository sandbox**, tạo `bitbucket-pipelines.yml` dùng ví dụ **hai step** ở phần 9.
2. Push lên feature branch; mở **Pipelines** và chọn build vừa chạy.
3. Ghi lại **Build number**, `BITBUCKET_COMMIT` và hai tên step.
4. Mở log Step A: chỉ ra nơi tạo file `output/build-info.txt`.
5. Mở log Step B: kiểm tra file được tải về và nội dung SHA trùng với Step A.
6. Trên nhánh test khác hoặc commit thử nghiệm, bỏ `artifacts` rồi quan sát Step B thất bại vì file không có; **không sửa pipeline production**.
7. Khôi phục artifact, xác nhận cả hai step pass.
8. Nếu có dự án Node.js phù hợp, thử cấu hình PR ở phần 10 và quan sát image override của step Alpine.
9. Trao đổi với reviewer vì sao **test source** và **test kết quả tích hợp PR** có thể khác, cũng như tại sao cần review YAML CI trước merge.

### 15.3. Bảng bằng chứng

| Mục kiểm chứng | Kỳ vọng | Ghi nhận |
| --- | --- | --- |
| Trigger | Push trên branch thử bắt đầu `default` pipeline. | Branch, SHA, build number. |
| Image Step A | `alpine:3.20`. | Build setup/log liên quan. |
| Script Step A | Các lệnh `mkdir`, `printf`, `test`, `cat` chạy tuần tự. | Log và file đầu ra. |
| Artifact | `output/build-info.txt` được lưu và tải sang Step B. | Artifact path và log Step B. |
| Image Step B | Một container mới cùng image đã khai báo. | Build setup Step B. |
| Bỏ artifact | Step B không còn file được tạo ở Step A. | Mã thất bại và lý do. |
| Có artifact trở lại | Hai step pass. | Pipeline status và SHA. |
| Secrets | Không có token/mật khẩu trong code/log. | Kết quả rà soát. |

**Tiêu chí đạt:** Người học giải thích bằng lời vì sao `image` không phải build output, `script` không phải mỗi lệnh một container, và `step` là ranh giới khiến data tạm cần được truyền rõ ràng.

## 16. Checklist trước khi áp dụng vào repository thật

- [ ] File `bitbucket-pipelines.yml` đặt tại gốc repository và Pipelines đã bật.
- [ ] Trigger `default`/`branches`/`pull-requests` khớp sự kiện mong muốn, tránh chạy trùng không cần thiết.
- [ ] Image có toolchain đúng; tag/digest được chọn theo chính sách cập nhật bảo mật.
- [ ] Tôi biết mỗi step Docker có container và workspace riêng.
- [ ] `script` là danh sách lệnh tuần tự; lệnh fail không bị che exit code.
- [ ] Bài test quyết định pass/fail nằm trong `script`, không chỉ trong `after-script`.
- [ ] Những tệp cần cho step sau được khai báo `artifacts` và nằm trong thư mục clone.
- [ ] Cache được dùng cho hiệu năng, không phải nguồn dữ liệu bắt buộc.
- [ ] Các biến môi trường và secret được khai báo đúng scope; không trông chờ `export` từ step trước tự xuất hiện.
- [ ] Tôi phân biệt `image` của build step với service database/Docker.
- [ ] `runs-on` và loại runner được xác nhận trước khi áp dụng kết luận về Docker isolation.
- [ ] Không cấp quyền deploy/push main cho pipeline chạy mã PR không tin cậy.
- [ ] Đã kiểm tra build logs, artifact upload/download và exit status trên sandbox.
- [ ] Build/CI dùng cho PR merge check tương ứng commit đang được xem.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Trong Bitbucket Cloud, `image` thường xác định điều gì?  
**Đáp án:** Docker image dùng để tạo môi trường/container cho step, chứa toolchain và hệ điều hành nền; không phải artifact mà ứng dụng tạo ra.

**Câu 2.** `image` được khai báo ở đầu file và trong một step. Step ấy dùng image nào?  
**Đáp án:** Image khai báo **trong step** ghi đè image toàn cục cho step đó.

**Câu 3.** Ba dòng lệnh trong cùng `script` có tạo ba container độc lập không?  
**Đáp án:** Không. Chúng được chạy tuần tự trong cùng môi trường step; Bitbucket không tự reset filesystem giữa từng mục lệnh.

**Câu 4.** Vì sao Step B không nhìn thấy file Step A vừa tạo?  
**Đáp án:** Với Docker steps, mỗi step có container riêng; file chưa được commit hoặc chuyển qua `artifacts`/external storage sẽ không tự tồn tại.

**Câu 5.** Để truyền thư mục `dist` từ Step A tới Step B, dùng thuộc tính nào?  
**Đáp án:** Khai báo `artifacts` ở step tạo file, ví dụ `dist/**`; step sau nhận shared artifacts nếu cấu hình tải cho phép.

**Câu 6.** Cache có thể thay hoàn toàn `artifacts` cho kết quả build không?  
**Đáp án:** Không. Cache là cơ chế tăng tốc dependency và có thể bị miss/xóa; artifact dùng để giữ đầu ra cần chuyển giữa các step.

**Câu 7.** Lệnh `export MODE=test` ở Step A có tự xuất hiện ở Step B không?  
**Đáp án:** Không theo mặc định. Dùng pipeline variables, shared `output-variables` hoặc artifact tùy loại dữ liệu.

**Câu 8.** Nếu `npm test` trả exit code khác 0, step mặc định có pass không?  
**Đáp án:** Không. Step fail; tránh viết `npm test || true` khiến pipeline xanh giả.

**Câu 9.** `after-script` chạy khi script chính fail không?  
**Đáp án:** Có. Nó phục vụ cleanup/thông báo; lỗi trong `after-script` không đổi kết quả script chính theo hành vi được hỗ trợ.

**Câu 10.** Nếu trong Alpine step chạy `npm ci` và nhận `npm: not found`, cần kiểm tra gì?  
**Đáp án:** Image/runner có Node và npm chưa; thay bằng Node image hoặc cài toolchain đúng cách.

**Câu 11.** `default` pipeline có phải luôn chạy chỉ trên `main` không?  
**Đáp án:** Không. Nó chạy trên branch không có định nghĩa `branches` tương ứng, không phải tên viết tắt của nhánh mặc định.

**Câu 12.** Một push vào branch có PR Open có thể gây hai pipeline không?  
**Đáp án:** Có nếu vừa khớp `default`/`branches` vừa khớp `pull-requests`; cần xem start conditions.

**Câu 13.** Clone trong step Docker có lấy toàn bộ Git history mặc định không?  
**Đáp án:** Không. Tài liệu Bitbucket Cloud nêu clone mặc định sâu 50 commit; muốn lịch sử đầy đủ thì cân nhắc `clone.depth: full`.

**Câu 14.** Step có image `node:22-bookworm` có tự được chạy `docker build` không?  
**Đáp án:** Không chắc. Cần Docker CLI và daemon/service phù hợp; image Node không mặc định cung cấp Docker daemon.

**Câu 15.** Khác biệt chính giữa Cloud Docker step và Linux Shell runner là gì?  
**Đáp án:** Docker step chạy trong container mới, còn Linux Shell runner thực thi trên host; toolchain/isolation/cleanup có thể khác nhau.

**Câu 16.** Build xanh sau khi pipeline chạy đã chứng minh mã deploy production an toàn chưa?  
**Đáp án:** Không. Nó chỉ chứng minh các lệnh và kiểm tra đã chạy đạt theo cấu hình; deployment cần kiểm soát, quyền, kiểm thử và ghi nhận riêng.

**Câu 17.** Khi PR pipeline báo thiếu `BITBUCKET_PR_ID` trong branch pipeline thông thường, nguyên nhân là gì?  
**Đáp án:** `BITBUCKET_PR_ID` chỉ có trong ngữ cảnh PR pipeline; không dựa vào nó cho mọi kiểu trigger.

**Câu 18.** Build setup thất bại trước khi chạy `script`. Nên sửa câu lệnh test ngay không?  
**Đáp án:** Chưa. Cần xem lỗi image pull, runner, clone, network hoặc khôi phục cache/artifact trước khi sửa script.

## 18. Ghi nhớ

Trong Bitbucket Cloud Pipelines, **`image` chọn môi trường Docker**, **`step` là đơn vị thực thi với container, logs, tài nguyên và trạng thái riêng**, còn **`script` là chuỗi lệnh chạy tuần tự trong step**. Mỗi Docker step thường clone source riêng, chạy script, lưu những artifact/cache được khai báo rồi kết thúc container. **File/biến/process tạm không tự xuyên qua step**; dùng artifacts, shared variables hoặc storage ngoài khi cần. Hiểu vòng đời này giúp nhóm phân tách unit test, build, quét bảo mật và deploy rõ ràng, giảm lỗi “máy tôi chạy được”, kiểm soát secret tốt hơn và gắn kết quả CI đáng tin với PR trước khi merge.

### Tài liệu tham khảo chính thức

- [Atlassian — Configure your first pipeline](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/): bật Pipelines, tạo `bitbucket-pipelines.yml`, chạy build đầu tiên.
- [Atlassian — Docker image options](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/): `image` toàn cục/step/service, image mặc định, registry công khai và riêng tư.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `step`, `script`, `after-script`, thứ tự thực thi và các thuộc tính step.
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): `default`, `branches`, `pull-requests`, `tags`, `custom` và trigger chồng lấn.
- [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): clone ở đầu mỗi step, depth mặc định, `enabled` và LFS.
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): shared/scoped artifacts, download, đường dẫn và thời hạn giữ.
- [Atlassian — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/): pre-defined caches, custom caches và hiệu quả tải dependency.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): biến môi trường mặc định, secured variables, shared pipeline variables.
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/): `runs-on`, nhãn runner và Docker services.
- [Atlassian — Run Docker commands in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/run-docker-commands-in-bitbucket-pipelines/): sự khác nhau giữa build image và Docker daemon/service.
