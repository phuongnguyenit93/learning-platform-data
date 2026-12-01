# Kiểm soát quyền truy cập Docker daemon và thông tin đăng nhập registry

## Mục tiêu học tập

Docker Compose có thể giúp nhóm phát triển dựng một stack nhiều container bằng một tập file cấu hình, nhưng **quyền chạy Compose không tự động an toàn chỉ vì file `compose.yaml` không chứa mật khẩu**. Một người hoặc một CI runner có thể không được phép pull image từ registry riêng tư, nhưng vẫn có quyền điều khiển Docker Engine cục bộ. Ngược lại, một token registry có quyền tải image **không** đồng nghĩa người giữ token có quyền khởi động hoặc xóa container trên daemon. Nếu hai miền quyền này bị trộn lẫn, việc vận hành ứng dụng Compose rất dễ tạo ra lỗ hổng nghiêm trọng.

Bài thuộc chương **Bảo mật ứng dụng Compose** của module `DEVOPS_DOCKER_COMPOSE`. Nội dung gắn với nhu cầu khai báo và vận hành ứng dụng nhiều container — service, network, volume, biến môi trường, healthcheck, secrets — trong môi trường phát triển, kiểm thử tích hợp và CI có thể tái tạo.

Sau bài này, bạn có thể:

1. Phân biệt **danh tính điều khiển Docker daemon**, **danh tính truy cập image registry** và **danh tính ứng dụng bên trong container**.
2. Giải thích vì sao quyền truy cập Docker socket hoặc membership trong nhóm `docker` trên Linux thường mang đặc quyền **tương đương root đối với host Docker daemon chạy root**, không phải quyền quan sát read-only.
3. Kiểm tra Docker context/endpoint đang sử dụng trước khi chạy `docker compose up`, `down`, `pull` hoặc thao tác dữ liệu.
4. Đánh giá phương án local socket, Docker rootless, kết nối SSH và remote daemon với TLS; nhận biết rủi ro mở Docker API TCP không xác thực.
5. Phân biệt registry authentication với authorization theo repository/tag và quyền `pull`/`push`; áp dụng token ngắn hạn, ít quyền và quy trình thu hồi.
6. Sử dụng `docker login --password-stdin`, `DOCKER_CONFIG`, credential store/helper và `docker logout` đúng phạm vi, không làm rò token qua terminal, file Compose hoặc CI logs.
7. Hiểu khi nào Compose dùng registry credentials của **Docker CLI** để pull image và vì sao không cần mount `~/.docker/config.json` vào container ứng dụng.
8. Dựng lab Compose có gateway Nginx, API Python và smoke test; mở rộng bằng file Compose tùy chọn để pull một image riêng tư mà không yêu cầu credential đối với các service cơ bản.
9. Xây dựng workflow CI phân quyền người/runner/registry, kiểm soát logs, tags/digests, secrets runtime và image provenance.
10. Chẩn đoán lỗi `permission denied` với daemon, `unauthorized`/`denied` ở registry, sai Docker context, helper lỗi, image cache và artifact lộ credential.
11. Thiết kế checklist kiểm soát truy cập, vận hành thay đổi quyền và ứng phó khi nghi Docker socket/token registry đã bị lộ.

> Phạm vi: Docker Compose v2 với Docker Engine; ví dụ shell dùng Bash trên Linux/macOS/WSL. Các cơ chế Docker Desktop, rootless mode, credential helpers và registry/CI provider có thể khác nhau theo hệ điều hành, phiên bản và cấu hình tổ chức. Những lệnh kiểm tra trong bài **không có ý định cấp thêm quyền daemon** cho người dùng đang thiếu quyền.

## 1. Ba miền danh tính không được đánh đồng

Một ứng dụng Compose có thể liên quan tới ba danh tính độc lập:

| Danh tính | Nơi được kiểm tra | Quyền có thể phát sinh | Ví dụ |
|---|---|---|---|
| **Người/CI runner điều khiển Docker daemon** | OS permission trên local socket, SSH/TLS identity hoặc chính sách endpoint | Tạo/xóa container, mount dữ liệu, truy cập network, điều khiển image/volume trên daemon | Tài khoản `devops` được phép nói chuyện với Docker Engine của máy build |
| **Người/robot truy cập image registry** | Registry authentication và authorization | `pull`/`push` image, xem metadata package, xóa tag theo scope và chính sách registry | Robot token chỉ có `read:packages` hoặc tương đương |
| **Tiến trình bên trong container** | Linux user/capabilities, application auth, network ACL, runtime secrets | Gọi DB/API, đọc file được mount, thực thi logic ứng dụng | API nhận secret DB, chạy user không đặc quyền |

Các quyền này không tự chuyển đổi cho nhau:

- Đăng nhập thành công vào registry **không** làm tài khoản OS có quyền đọc `/var/run/docker.sock`.
- Có quyền chạy `docker ps` hoặc `docker compose up` trên daemon **không** có nghĩa bạn được phép pull image từ repository riêng tư.
- Cấp secret cho service `api` trong Compose **không** cần cấp registry credential cho process API khi image chỉ được pull trước khi container chạy.
- Một container có `user: "10001:10001"` không làm quyền của người vận hành daemon giảm xuống; daemon và container có mô hình đặc quyền khác nhau.
- `profiles: ["debug"]` chỉ lựa chọn service được khởi động theo lần gọi Compose; profile không xác thực ai được quyền nói chuyện với daemon hoặc registry.

### Luồng điều khiển và luồng kéo image

~~~mermaid
flowchart TD
    User["Developer / CI principal"]
    CLI["Docker CLI + Docker Compose"]
    Context["Docker context / DOCKER_HOST<br/>socket, SSH hoặc TLS"]
    Engine["Docker Engine daemon"]
    Containers["Containers, networks,<br/>volumes và mounts"]
    DockerCfg["DOCKER_CONFIG / credential helper"]
    Registry["Private image registry"]
    AppSecret["Ứng dụng trong container<br/>runtime secrets"]

    User --> CLI
    CLI -->|"điều khiển API daemon"| Context
    Context --> Engine
    Engine --> Containers
    CLI -->|"lấy thông tin xác thực khi pull/push"| DockerCfg
    CLI -->|"yêu cầu registry auth cho tác vụ image"| Registry
    Engine -->|"truyền/tải image qua registry với auth phù hợp"| Registry
    Containers -->|"chỉ mount secret được cấp cho service"| AppSecret
~~~

Sơ đồ ở mức khái niệm. Việc truyền registry authentication trong một thao tác `pull` hoặc `build` phụ thuộc Docker CLI, daemon, builder và registry; **không suy ra rằng file credential phía client được tự động sao chép vào filesystem của container ứng dụng**.

## 2. Quyền Docker daemon mạnh tới mức nào?

Docker Engine điều khiển những tài nguyên có ý nghĩa trên host: container runtime, network, image, volume và bind mounts. Trên một daemon Linux chạy quyền root theo cách thông thường, một principal được truy cập Docker API rộng có thể tạo container với nhiều quyền, mount đường dẫn host hoặc truy cập dữ liệu của các container khác.

Vì vậy, **quyền điều khiển Docker daemon thường được xem là quyền có mức tin cậy tương đương root trên host đó**, đặc biệt với daemon rootful và không có lớp chính sách hạn chế bổ sung.

### 2.1. Docker socket không chỉ là công cụ xem trạng thái

Trên Linux rootful, endpoint phổ biến là:

~~~text
/var/run/docker.sock
~~~

Ví dụ kiểm tra **chỉ đọc thông tin về quyền**, không thay đổi quyền:

~~~bash
id -nG
ls -l /var/run/docker.sock
docker context show
docker info --format 'ServerVersion={{.ServerVersion}}'
~~~

Nếu một câu lệnh cần quyền daemon thất bại:

~~~text
permission denied while trying to connect to the Docker daemon socket
~~~

đó là dấu hiệu cần xác định **ai được phép sử dụng daemon**, không phải lỗi tự thân của `compose.yaml`. Đừng “sửa nhanh” bằng cách mở socket cho tất cả người dùng hoặc thêm mọi thành viên CI vào nhóm `docker`.

**Đừng dùng `chmod 666 /var/run/docker.sock` làm cách khắc phục thông thường.** Nó có thể cho nhiều process/người dùng trên máy quyền truy cập Docker API rộng hơn chính sách mong muốn.

### 2.2. Nhóm `docker` trên Linux cần được coi là nhóm đặc quyền

Với cài đặt Docker Engine rootful thông thường, thành viên nhóm `docker` có thể giao tiếp với Docker socket mà không cần `sudo`. Điều này rất tiện cho `docker compose up` nhưng không có nghĩa đó là quyền tối thiểu.

Khi quyết định ai được vào nhóm, cần xem người đó có được phép:

- Chạy container có mount đường dẫn host hay không?
- Đọc dữ liệu image/volume/container khác trên cùng daemon không?
- Tạo container mới với user/capabilities/mounts khác cấu hình của ứng dụng?
- Dừng/xóa một project đang chạy, hoặc ảnh hưởng network/port của các project khác?
- Tiếp cận credentials hoặc build artifacts đang tồn tại trên host không?

**Không coi quyền `docker ps` là quyền read-only thực sự** khi nó được cấp thông qua cùng socket/API có khả năng thực hiện hành động thay đổi. Một số hệ thống có lớp proxy hoặc authorization plugin để giới hạn API, nhưng Docker Engine standalone thông thường không tự cung cấp RBAC chi tiết theo từng service Compose cho mọi thành viên nhóm `docker`.

### 2.3. `sudo docker` cũng không làm quyền nhỏ đi

Nếu user không có quyền socket, việc sử dụng `sudo docker compose ...` để chạy lệnh là **sử dụng quyền quản trị cao hơn**, không phải một lựa chọn “ít quyền” mặc định. Trong tổ chức, cần chính sách rõ về ai được sudo, ai được quản lý Docker, môi trường nào họ được phép thay đổi.

Không đưa `sudo` vào mọi script CI chỉ để vượt lỗi permission; một CI runner được cấp root-level daemon access nên được vận hành như một thành phần đặc quyền và cần tách biệt khỏi code không đáng tin.

### 2.4. Rootless Docker và user namespace là hai điều khác nhau

**Rootless mode** chạy daemon và container theo cơ chế không cần daemon chạy root hệ thống, giúp giảm một lớp rủi ro khi daemon bị lạm dụng. Nó có yêu cầu/giới hạn riêng về cgroup, network, storage và hệ điều hành; không mặc định phù hợp mọi workload.

**`userns-remap`** chuyển ánh xạ UID/GID cho container nhưng có thể để daemon chạy quyền root. Vì vậy, `userns-remap` **không tương đương** Docker daemon rootless và không biến Docker socket rootful thành giao diện an toàn để cấp rộng rãi.

Rootless cũng không khiến người có toàn quyền với daemon rootless trở thành hoàn toàn vô hại: người đó vẫn có thể điều khiển các tài nguyên mà daemon/user ấy có quyền, truy cập dữ liệu của project cùng daemon và gây gián đoạn workload. Cần phân quyền theo **tài nguyên và mức tin cậy thực tế**, không chỉ theo tên chế độ.

## 3. Nguy cơ mount Docker socket vào container

Một cấu hình dễ gặp trong các tiện ích quản trị hoặc CI “chạy Docker trong container”:

~~~yaml
services:
  toolbox:
    image: example/toolbox:dev
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Đây là **ví dụ cấu hình rủi ro**, không phải thành phần của lab chạy được. Nếu tiến trình `toolbox` có quyền giao tiếp socket, nó có thể có khả năng điều khiển Docker daemon host theo phạm vi quyền của daemon đó. Đặt công cụ trong profile `debug` hoặc chỉ chạy khi cần **không** làm quyền này biến mất khi container đã được khởi động.

Một biến thể thường gây hiểu nhầm:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

Hậu tố `:ro` áp dụng ý nghĩa read-only của mount filesystem, **không biến các request trên Docker API socket thành chỉ được gọi phương thức đọc**. Nói cách khác, quyền viết lên filesystem socket và quyền gửi lệnh API thay đổi tài nguyên là hai điều khác nhau.

### Hướng thay thế cần xem xét

1. Nếu chỉ cần lấy log/trạng thái, thu từ **CI runner host** bằng quyền được quản lý, không mount socket cho app container.
2. Nếu dùng builder, đánh giá builder riêng với ranh giới quyền phù hợp, thay vì cấp toàn bộ host daemon cho mọi job.
3. Nếu tool cần API Docker thật, xem xét daemon cô lập, proxy API hạn chế endpoint, identity riêng và giám sát/audit; không tin vào “socket read-only” như một chính sách.
4. Dùng CI runner **ephemeral** cho workload không tin cậy, giảm khả năng ảnh hưởng chéo giữa các job.
5. Tránh `privileged: true`, mount host filesystem rộng và Docker socket cùng lúc nếu không có mô hình rủi ro/phê duyệt rõ ràng.

## 4. Chọn đúng Docker context trước khi thao tác

Một lệnh `docker compose down` có thể dừng stack trên **daemon khác** nếu shell đang hướng tới remote context. Đây vừa là lỗi vận hành vừa là vấn đề quyền truy cập.

Các lệnh kiểm tra:

~~~bash
docker context ls
docker context show
docker version
docker info --format 'Engine={{.ServerVersion}} Name={{.Name}}'
~~~

**Lưu ý bảo mật:** Tên server/context có thể là thông tin hạ tầng nội bộ. Không đưa nguyên `docker context inspect` hoặc `docker info` vào artifact public nếu không có nhu cầu.

Các yếu tố có thể ảnh hưởng đích:

- Docker context đang được chọn.
- Cờ `docker --context <name> ...` của invocation.
- Biến như `DOCKER_HOST`, `DOCKER_CONTEXT` và cấu hình TLS/SSH tương ứng.
- Shell hoặc runner đang gọi Docker CLI ở máy nào.

Để giảm sai sót, với tác vụ nhạy cảm nên **chỉ rõ context trong chính câu lệnh** và xác minh daemon nhận request:

~~~bash
docker --context team-dev info --format 'Server={{.ServerVersion}}'
docker --context team-dev compose ps
~~~

`team-dev` là tên context minh họa, chỉ chạy khi bạn đã có context này và có quyền truy cập phù hợp.

### 4.1. Kết nối remote qua SSH

Ví dụ cấu hình context cho một máy **được tổ chức cho phép**:

~~~bash
docker context create team-dev \
  --docker "host=ssh://devops@build-host.example.com"
~~~

Kết nối SSH xác thực bằng cơ chế SSH của host. User remote vẫn phải có quyền phù hợp để nói chuyện với Docker Engine trên máy đó. **SSH login được không có nghĩa quyền Docker daemon đã được cấp hợp lệ**; ngược lại, user remote có Docker socket access có thể có quyền đáng kể với host.

Quản lý SSH keys, account, bastion/allowlist và audit theo chính sách tổ chức. Không copy private SSH key hoặc `~/.ssh` toàn bộ vào container chỉ để chạy Compose.

### 4.2. Remote Docker API qua TLS

Docker Engine có thể được cấu hình để nhận kết nối TCP bảo vệ bằng TLS/mutual TLS. Khi triển khai đúng, client cần xác minh server và có chứng chỉ client phù hợp. Tuy nhiên, chứng chỉ client được phép điều khiển daemon có thể là một **credential đặc quyền cao**; không phải chỉ là “mã hóa đường truyền”.

Tránh mở Docker API trên TCP không xác thực, đặc biệt không đưa endpoint quản trị ra Internet chỉ để CI tiện kết nối. Một endpoint plain TCP không có kiểm soát truy cập phù hợp có thể cho bên thứ ba khả năng điều khiển host.

Với TLS, cần bảo vệ private keys, hạn chế đối tượng được cấp, vòng đời/rotation, giám sát và cập nhật chứng chỉ. Với SSH/TLS, **mức đặc quyền ở daemon vẫn là câu hỏi chính**, không chỉ kênh truyền đã mã hóa.

### 4.3. Remote daemon và bind mount

Một điểm dễ gây hiểu nhầm trong Compose: một bind mount trỏ tới filesystem **phía Docker daemon host**, không phải tự động trỏ đến laptop đang chạy CLI khi daemon ở máy khác. Vì vậy một `compose.yaml` sử dụng `./data:/data` có thể gặp khác biệt theo Docker context và cách Compose gửi path.

Đừng giải quyết bằng cách mount rộng thư mục nhạy cảm hoặc thay đổi quyền thư mục tùy tiện. Khi triển khai remote, hãy xác định nguồn dữ liệu/volume thực sự nằm ở đâu và người vận hành có quyền truy cập hợp lệ hay không.

## 5. Quyền registry là miền quyền riêng

**Registry** lưu image và metadata liên quan. Một client Docker có thể cần đăng nhập để pull image private hoặc push image vào repository. Registry xác thực user/robot/token và áp dụng quyền theo namespace/repository, tùy provider.

### 5.1. Không phải token nào cũng có cùng quyền

| Quyền registry | Mục đích | Tác động nếu bị lộ |
|---|---|---|
| Pull/read-only | CI/dev tải image đã được phê duyệt. | Lộ image/private package, nội dung có trong layer; có thể vi phạm sở hữu trí tuệ. |
| Push/write | Build pipeline phát hành image/tag. | Kẻ có token có thể thay image/tag hoặc đưa artifact độc hại nếu phạm vi cho phép. |
| Delete/admin | Quản lý repository và package. | Có thể xóa tag/image hoặc thay chính sách theo provider. |
| Token quản trị account rộng | Nhiều repository, workflow và settings. | Bề mặt ảnh hưởng vượt xa một project Compose. |

**Nguyên tắc:** Job chỉ `docker compose pull` thì không cần token `push`. Job publish image nên có credential riêng, bị giới hạn đúng repository và chỉ cấp cho nhánh/workflow tin cậy.

### 5.2. Registry authentication không phải xác minh image đáng tin

`docker login` thành công chứng minh client có khả năng xác thực với registry; nó **không chứng minh** image không có lỗ hổng hoặc không bị thay tag. Với môi trường kiểm thử/production, cần xem:

- Pin image bằng **digest đã xác minh** nếu yêu cầu artifact bất biến.
- Kiểm tra image provenance/signature theo hệ thống được sử dụng.
- SBOM, vulnerability scanning và policy cập nhật dependency.
- Quyền push, protected tags và kiểm soát release.
- Kiến trúc `linux/amd64`/`linux/arm64` và image thực được chọn.

Tag như `:latest` hoặc `:main` có thể thay đổi qua thời gian. Quyền pull hợp lệ không tự bảo đảm test đang chạy **đúng image đã phê duyệt**.

### 5.3. Ai giữ credential: Docker CLI hay container?

Khi bạn chạy:

~~~bash
docker compose pull
docker compose up -d
~~~

Docker Compose/Docker CLI có thể dùng registry credentials trong cấu hình client để thực hiện những bước cần kéo image. Container app đã chạy **không cần mặc định** mang username/password của registry.

Không mount `~/.docker/config.json` vào API hoặc gateway chỉ vì image của các service là private. Credential registry liên quan tới **giai đoạn phân phối image**, không phải cơ chế ứng dụng truy cập database lúc runtime.

## 6. Cách lưu Docker registry credentials ở client

Cấu hình Docker CLI thường nằm ở:

~~~text
~/.docker/config.json
~~~

và có thể thay bằng đường dẫn khác qua `DOCKER_CONFIG`. Nó có thể mô tả:

- `auths`: thông tin xác thực theo registry.
- `credsStore`: helper mặc định để lưu/lấy credential.
- `credHelpers`: helper chỉ định theo từng registry.

Ví dụ cấu trúc **không chứa credential**:

~~~json
{
  "auths": {},
  "credsStore": "osxkeychain",
  "credHelpers": {
    "registry.example.com": "pass"
  }
}
~~~

Đây là **minh họa**, không phải file có thể copy nguyên sang mọi OS. Helper chỉ hoạt động khi binary/helper tương ứng được cài và cấu hình đúng. Trên hệ điều hành khác có thể dùng các backend khác.

### 6.1. Base64 không phải mã hóa secret

Nếu Docker CLI không có credential store/helper phù hợp, phần `auth` trong `config.json` có thể chứa chuỗi base64 của cặp username/password hoặc token theo cách Docker lưu credential. **Base64 chỉ là mã hóa biểu diễn**, không phải mã hóa bảo mật.

Không:

- Commit `~/.docker/config.json` hoặc copy nó vào repo CI.
- Gắn file đó vào image Docker bằng `COPY`.
- Attach file cấu hình chứa `auths` vào issue/slack để debug lỗi login.
- In nội dung file vào CI artifacts mà không kiểm tra.
- Đồng bộ thư mục Docker config sang máy chia sẻ như một shortcut.

Ưu tiên credential store/helper được hỗ trợ và bảo vệ file/OS user phù hợp. Một thư mục `DOCKER_CONFIG` tạm giúp giảm rủi ro lưu credential lâu dài, nhưng **không thay token scope và quy trình revocation**.

### 6.2. `DOCKER_CONFIG` chỉ đổi nơi Docker CLI tìm credential/config

~~~bash
export DOCKER_CONFIG="/path/to/approved/docker-config"
docker context show
docker compose pull
~~~

Đây là ví dụ **đường dẫn minh họa**. `DOCKER_CONFIG` không phải một credential; nó chỉ chọn nơi Docker CLI lấy thông tin cấu hình. Trỏ tới thư mục khác có thể làm thiếu credential helper/config/context và khiến lệnh thay đổi hành vi.

Trong CI, cần xác định lệnh login/pull/push có dùng **cùng `DOCKER_CONFIG`**, cùng Docker context, cùng registry host hay không. Không tự kết luận “docker login đã chạy ở bước trước” khi bước sau dùng user/home/config khác.

## 7. Đăng nhập registry an toàn

### 7.1. Ưu tiên token và `--password-stdin`

Dạng cú pháp được khuyến nghị:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
~~~

`registry.example.com` là địa chỉ ví dụ; lệnh chỉ thành công nếu bạn có registry thực sự và token hợp lệ. Token nên được lấy từ secret manager hoặc hệ thống cấp quyền; không gõ literal token vào script Git.

**Vì sao không đưa password/token vào đối số lệnh?** Nếu dùng `docker login -p <token>`, credential có thể lộ qua shell history, process argument list, CI command echo hoặc logs. `--password-stdin` tránh đặt password trên command-line argument, nhưng **không bảo đảm** secret không lộ nếu shell bật tracing hoặc pipeline in biến môi trường.

Trước thao tác chứa secret:

- Không bật `set -x`/shell tracing.
- Không dùng `echo "token=$REGISTRY_TOKEN"`.
- Tránh đưa token vào URL query hoặc build args.
- Chọn credential có quyền tối thiểu và thời hạn ngắn.
- Không truyền token cho container app chỉ vì daemon cần pull image.

### 7.2. `docker logout` không phải hành động thu hồi token trên server

~~~bash
docker logout registry.example.com
~~~

Lệnh `logout` thường xóa hoặc gỡ thông tin đăng nhập mà Docker client lưu cho registry đó (có phụ thuộc credential store/helper). Nó **không nhất thiết vô hiệu hóa** token ở phía registry, và không xóa bản token đã bị sao chép vào nơi khác.

Khi nghi credential bị lộ, phải **revoke/rotate ở nhà cung cấp registry** và kiểm tra audit logs. Logout chỉ là một phần vệ sinh máy client.

### 7.3. Tên registry và quyền repository phải khớp

Đăng nhập vào `ghcr.io` không tự cấp quyền với mọi repository trên GitHub Container Registry. Đăng nhập vào registry A cũng không cấp quyền trên registry B. Khi pull image private, cần đồng thời:

1. Registry hostname đúng với image reference.
2. Credential hợp lệ và chưa hết hạn.
3. Principal có scope `pull`/read đối với đúng repository/package.
4. Image reference, tag hoặc digest tồn tại và được cấp phép.
5. Docker CLI/builder đang dùng đúng cấu hình credential và context.

Một lỗi `denied` đôi khi là **authorization** chứ không phải password sai. Đừng “sửa nhanh” bằng cách cấp token admin cho toàn tổ chức trước khi biết thiếu quyền nào.

## 8. Lab Compose cục bộ không cần registry credential thật

Để có phần thực hành tái tạo được, ta dựng một ứng dụng hai tầng:

- `gateway`: Nginx phục vụ trang tĩnh tại `/` và proxy `/api/` tới API.
- `api`: HTTP server Python, không tự publish cổng host; có healthcheck.
- `smoke`: job thuộc profile `tests`, xác minh gateway/API từ Docker network.
- `appnet`: network nội bộ; chỉ gateway publish host loopback.
- **Không có mount Docker socket** cho bất kỳ service nào.

Lab cho thấy một `docker compose up` đòi quyền **daemon**, còn image public không yêu cầu credential private registry. Sau đó ta mở rộng bằng file Compose **tùy chọn** mô tả một private image để thử quyền registry của chính bạn.

### 8.1. Cấu trúc

~~~text
daemon-registry-lab/
├── compose.yaml
├── compose.private.yaml
├── .env
├── site/
│   └── index.html
├── nginx/
│   └── default.conf
├── app/
│   └── server.py
└── scripts/
    └── private-pull.sh
~~~

Trong bài này, file `scripts/private-pull.sh` chỉ được chạy **nếu** bạn có một private registry/repository của tổ chức và được cấp quyền thử nghiệm. Không cần chạy nó để hoàn thành lab cơ bản.

### 8.2. Python API (`app/server.py`)

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

REVISION = os.environ.get("APP_REVISION", "dev")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.respond(200, {"status": "ready"})
        elif path == "/version":
            self.respond(200, {"revision": REVISION})
        else:
            self.respond(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on :8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API cố ý **không** chứa credential registry, không dùng Docker socket và không yêu cầu quyền root bên trong container để bind cổng 8000.

### 8.3. Nginx config (`nginx/default.conf`)

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location /api/ {
        proxy_pass http://api:8000/;
        proxy_set_header Host $host;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

`/api/version` từ browser sẽ tới `http://api:8000/version` trên Docker network `appnet`. Host không cần publish port 8000 của API.

### 8.4. Trang tĩnh (`site/index.html`)

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Daemon & registry security lab</title>
</head>
<body>
  <h1>Docker Compose: daemon và registry là hai miền quyền khác nhau</h1>
  <pre id="result">Loading...</pre>
  <script>
    fetch("/api/version")
      .then(response => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(data => {
        document.getElementById("result").textContent =
          JSON.stringify(data, null, 2);
      })
      .catch(error => {
        document.getElementById("result").textContent =
          "Request failed: " + error.message;
      });
  </script>
</body>
</html>
~~~

Dùng `textContent` để hiển thị JSON, không nhét response vào HTML theo cách dễ tạo XSS.

### 8.5. File `.env`

~~~dotenv
WEB_PORT=8080
APP_REVISION=demo-v1
~~~

Đây là các giá trị **không nhạy cảm**. Không dùng `.env` làm nơi chứa mật khẩu registry, token quản trị Docker daemon hay SSH private key trong một repo dùng chung.

### 8.6. Compose nền (`compose.yaml`)

~~~yaml
name: daemon-registry-lab

services:
  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    environment:
      APP_REVISION: "${APP_REVISION:-demo-v1}"
      PYTHONDONTWRITEBYTECODE: "1"
    volumes:
      - ./app/server.py:/app/server.py:ro
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    networks:
      - appnet
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  gateway:
    image: nginx:1.27-alpine
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site:/usr/share/nginx/html:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - appnet
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    networks:
      - appnet
    depends_on:
      gateway:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import urlopen

        with urlopen("http://gateway/api/version", timeout=5) as r:
            payload = json.load(r)
        assert payload["revision"] == "demo-v1", payload
        print("smoke passed")

networks:
  appnet:
~~~

**Cấu hình này giúp phân biệt hai lớp quyền nhưng chưa bảo đảm an toàn production.**

- `user: "65534:65534"`, `read_only`, `cap_drop` và `no-new-privileges` giảm một số đặc quyền của process API; chúng **không** làm yếu đi quyền điều khiển Docker daemon của người chạy Compose.
- Gateway không có Docker socket mount và không có registry token.
- Chỉ gateway publish host port `127.0.0.1:8080`; API và tester giao tiếp qua network `appnet`.
- `smoke` dùng profile `tests` để không tự chạy khi `up` mặc định, nhưng profile **không phải cơ chế phân quyền**.
- `APP_REVISION` chỉ là nhãn demo, không phải version-signing. Với app thật nên xác định revision từ build artifact và image digest.
- Lab **cố ý stateless**: không cần volume DB để kiểm chứng daemon/registry quyền. Stack thực tế dùng volume và runtime secrets phải tiếp tục áp dụng nguyên tắc phân quyền riêng.
- Nginx image mặc định có thể yêu cầu quyền/mount ghi khác so với API; ví dụ không áp dụng `read_only: true` cho gateway nếu chưa kiểm tra các đường temp/cache của image.

### 8.7. Kiểm tra quyền daemon và dựng stack

Từ thư mục `daemon-registry-lab`:

~~~bash
docker context show
docker info --format 'EngineVersion={{.ServerVersion}}'
docker compose config -q
docker compose up -d
docker compose ps -a
docker compose port gateway 80
~~~

Nếu `docker info` trả lỗi permission với socket, **dừng ở đây** và liên hệ người quản lý môi trường để xác nhận quyền. Việc registry token hợp lệ không giải quyết vấn đề này.

Trên môi trường đã được cấp quyền, kiểm tra từ host:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/version
~~~

Kỳ vọng `/api/version` trả JSON chứa `"revision": "demo-v1"` nếu `.env` như mẫu và không có biến shell ghi đè.

Chạy kiểm thử:

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Kỳ vọng:

~~~text
smoke passed
~~~

Nếu test fail nhưng gateway healthy, xem `docker compose logs --tail=100 gateway api`, endpoint và `APP_REVISION` của mô hình hiệu lực. **Không cấp quyền Docker daemon rộng hơn chỉ để che một assertion fail**.

## 9. Thêm một service image private mà không làm hỏng lab public

Tạo file **`compose.private.yaml`**:

~~~yaml
services:
  private_probe:
    profiles: ["private"]
    image: "${PRIVATE_IMAGE:?Set PRIVATE_IMAGE to an approved private image reference}"
    networks:
      - appnet
~~~

File này chỉ phục vụ **thử bước pull image**, không mặc định rằng một image private bất kỳ có lệnh chạy phù hợp để start container. Vì thế lab không yêu cầu `up private_probe`.

**Vì sao tách file riêng?** Compose nội suy biến trong mô hình được nạp. Nếu đặt `image: "${PRIVATE_IMAGE:?…}"` trong `compose.yaml` nền rồi bỏ qua service bằng profile, lệnh `docker compose config -q` vẫn có thể thất bại khi biến bị thiếu, dù profile không bật. Tách file giúp lab public không cần `PRIVATE_IMAGE` hoặc credentials.

Một ví dụ giá trị image (chỉ là placeholder, **không phải một repository được xác nhận tồn tại**):

~~~text
ghcr.io/your-org/your-private-probe@sha256:<verified-image-digest>
~~~

Thay bằng image trong registry mà bạn thực sự có quyền `pull`; chú ý digest phải được xác minh đúng manifest/platform. Không tự đoán digest hoặc dùng token có quyền push nếu mục tiêu chỉ pull.

### 9.1. Lệnh kiểm tra mô hình bổ sung

Khi đã thiết lập biến `PRIVATE_IMAGE` hợp lệ:

~~~bash
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private config -q
~~~

Lệnh chỉ kiểm tra mô hình, **không chứng minh credential registry hợp lệ** và không pull image.

### 9.2. Lệnh kiểm tra quyền pull

~~~bash
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private pull private_probe
~~~

Tác vụ này dùng Docker CLI/Compose và daemon đang chọn để lấy image, áp dụng registry authentication/authorization theo cấu hình client. Nếu thất bại, xem phần chẩn đoán `unauthorized`/`denied` thay vì thêm Docker socket mount cho `private_probe`.

**Không sử dụng `docker compose up -d` mặc định của lab public để “xác minh private registry”**: nó không cần pull service `private_probe` nằm ở file Compose không được nạp. Ngay cả khi một private image đã được cache, `up` vẫn không phải phép thử có giá trị đầy đủ về việc token hiện tại có quyền pull từ registry.

## 10. Quy trình login và pull bằng `DOCKER_CONFIG` tạm

Trong một máy phát triển được phép truy cập registry, có thể thực hành đường đi **không hard-code token vào file**. Đặt script `scripts/private-pull.sh`:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

# REGISTRY_HOST, REGISTRY_USER, PRIVATE_IMAGE không phải secret.
: "${REGISTRY_HOST:?Set REGISTRY_HOST (e.g. ghcr.io)}"
: "${REGISTRY_USER:?Set REGISTRY_USER}"
: "${PRIVATE_IMAGE:?Set PRIVATE_IMAGE}"

# Chỉ dùng minh họa với default Docker context, không đổi daemon âm thầm.
# DOCKER_CONFIG tạm sẽ không chứa các custom contexts của user hiện tại.
active_context="$(docker context show)"
if [ "$active_context" != "default" ] ||
   [ -n "${DOCKER_HOST:-}" ] ||
   [ -n "${DOCKER_CONTEXT:-}" ]; then
  echo "Demo requires default context and no Docker endpoint override" >&2
  exit 2
fi

# Tạo Docker client config riêng cho đúng lần thử.
umask 077
temp_config="$(mktemp -d)"
chmod 700 "$temp_config"
export DOCKER_CONFIG="$temp_config"

cleanup() {
  local original_rc="$?"
  trap - EXIT

  # Logout giảm credential còn lưu cục bộ; KHÔNG thu hồi token server-side.
  docker logout "$REGISTRY_HOST" >/dev/null 2>&1 || true

  # Chỉ xử lý file/thư mục temp_config do script tạo; không động đến HOME.
  rm -f -- "$temp_config/config.json"
  rmdir -- "$temp_config" 2>/dev/null || true

  exit "$original_rc"
}
trap cleanup EXIT

# Không bật shell tracing set -x trong lúc thao tác token.
read -r -s -p "Registry read-only token: " REGISTRY_TOKEN
printf '\n'

# Bash builtin printf, token qua stdin; không đặt token trong CLI argument.
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
unset REGISTRY_TOKEN

docker compose -f compose.yaml -f compose.private.yaml \
  --profile private config -q

docker compose -f compose.yaml -f compose.private.yaml \
  --profile private pull private_probe

echo "Private image pull passed with the provided registry identity."
~~~

Đây là **script tương tác**, phù hợp terminal cá nhân; CI không được chờ prompt nhập token. Trước khi chạy, cấu hình những biến **không nhạy cảm** tương ứng, ví dụ:

~~~bash
export REGISTRY_HOST="ghcr.io"
export REGISTRY_USER="your-approved-registry-user"
export PRIVATE_IMAGE="ghcr.io/your-org/your-private-probe:approved-tag"

bash scripts/private-pull.sh
~~~

Các tên ở trên là placeholder. Phải sử dụng registry/image và tài khoản đã được tổ chức cấp quyền. Tốt nhất dùng **token chỉ có quyền read đối với repository test**.

### Giới hạn của `DOCKER_CONFIG` tạm

- Thư mục `temp_config` tách session login khỏi `~/.docker/config.json` thường dùng. Nó giảm khả năng tác động credential đang dùng cho các registry khác.
- `DOCKER_CONFIG` tạm cũng có thể che mất **custom Docker contexts**. Vì vậy script chủ động từ chối context không phải `default` và các biến `DOCKER_HOST`/`DOCKER_CONTEXT` đã đặt. Nếu cần Docker Desktop/remote context riêng, phải thiết kế lại phần chọn endpoint và xác nhận daemon với quản trị viên; không được âm thầm chuyển context để chạy cho được.
- Khi không có helper, Docker có thể ghi auth token vào `config.json` trong thư mục tạm dưới dạng base64, **không được xem là đã mã hóa**.
- Script dùng `umask 077`, hạn quyền thư mục và cleanup; đó là vệ sinh cục bộ, **không phải cam kết xóa bí mật khỏi mọi bản sao, RAM, log, credential helper hay snapshot**.
- `docker logout` không revoke token đã được cấp bởi registry. Muốn vô hiệu hóa phải tới hệ thống cấp token.
- Nếu shell có tracing, process wrapper in input hoặc terminal bị compromise, token vẫn có thể lộ. Không lưu prompt/token vào screen recording.
- Nếu `rmdir` không thể xóa thư mục vì còn file/helper metadata, đừng chạy lệnh xóa đệ quy tùy tiện; kiểm tra đường dẫn và nội dung bằng quyền phù hợp trước khi dọn.
- Tài khoản có quyền daemon, **và** token có quyền pull private image, đều cần thiết để toàn bộ thao tác thành công. Một trong hai thiếu là đủ khiến lệnh fail.

## 11. Những điều không nên làm với registry credentials

### 11.1. Không đặt token vào YAML service environment

Ví dụ **sai mục đích**:

~~~yaml
services:
  api:
    image: registry.example.com/app/api:stable
    environment:
      REGISTRY_PASSWORD: "copy-a-real-secret-here"
~~~

Biến environment `REGISTRY_PASSWORD` được truyền vào **container API khi chạy**, không phải cơ chế tiêu chuẩn giúp Docker CLI pull image. Nó còn tạo nguy cơ lộ qua config, inspect, log hay crash dump.

Để pull private image, xử lý Docker CLI credentials trong quá trình `pull`/`up`. Để API truy cập DB/token nghiệp vụ, dùng **runtime secrets**/identity riêng, được cấp đúng service và đúng mục đích.

### 11.2. Không sử dụng build args để chuyển credential registry

Một mẫu sai:

~~~dockerfile
ARG REGISTRY_TOKEN
RUN some-command-using-token "$REGISTRY_TOKEN"
~~~

Build args không phải kho secret đáng tin; chúng có thể lộ qua metadata, history, build logs hoặc cache tùy cách dùng. Với dependency private cần secret **bên trong bước build**, dùng BuildKit secret mount/SSH mount theo cơ chế được hỗ trợ và kiểm chứng phạm vi, khác với credential để pull base image từ registry.

### 11.3. Không sao chép client config vào image

~~~dockerfile
# SAI: không copy Docker credentials vào image.
COPY .docker/config.json /root/.docker/config.json
~~~

Image có thể được đẩy, chia sẻ hoặc cache; token nằm trong image layer là rủi ro nghiêm trọng. `.dockerignore` và code review nên ngăn các file credential vào build context, nhưng không coi ignore là biện pháp duy nhất nếu file đã xuất hiện trong layer trước đây.

### 11.4. Không dùng credential admin cho job read-only

Nếu một test chỉ cần:

~~~bash
docker compose pull
~~~

thì cấp quyền `pull` cho đúng image/repository là đủ về mặt registry. Job này không cần quyền `push`, `delete` hoặc admin account. Quyền Docker daemon của runner vẫn cần được xem xét **riêng**; một token read-only **không làm runner Docker trở thành read-only**.

## 12. Phân quyền trong CI: pull, build, push và deploy là các nhiệm vụ khác nhau

Một pipeline container thường có các giai đoạn riêng:

~~~mermaid
flowchart LR
    Source["Source commit"]
    Test["Test job<br/>Compose + daemon cô lập"]
    Build["Build job<br/>image artifact"]
    Registry["Private registry"]
    Deploy["Deploy job<br/>daemon môi trường đích"]
    Runtime["App containers"]

    Source --> Test
    Test --> Build
    Build -->|"push với token WRITE"| Registry
    Registry -->|"pull với token READ"| Deploy
    Deploy -->|"Docker API đã được cấp quyền"| Runtime
~~~

Hình này thể hiện luồng triển khai điển hình; không phải mọi dự án đều phải build/push/deploy trong cùng một workflow. Ý nghĩa bảo mật: **mỗi job chỉ nhận quyền cần cho công việc của chính nó**.

| Actor/job | Docker daemon | Registry | Secrets cần thiết | Không nên có |
|---|---|---|---|---|
| Developer dev | Daemon local/isolated phù hợp nhóm, ưu tiên hạn chế phạm vi | Pull repo dev được phép | Token dev thời hạn/scope hẹp nếu cần | Quyền deploy prod, token registry admin |
| CI từ mã chưa tin cậy | Runner ephemeral, không chia daemon quan trọng | Không có private registry token nếu không cần | Fixture công khai/giả lập | Production secrets, long-lived robot token, Docker socket host dùng chung |
| CI integration test tin cậy | Daemon runner riêng cho job | Pull read-only đúng repo | Test credential riêng | Push/delete quyền rộng |
| CI publisher | Builder/runner dành cho publish | Push đúng repository, protected tag | Token ngắn hạn, khóa signing theo chính sách | Token admin của mọi repo, đồng thời deploy prod nếu không cần |
| Deploy staging/prod | Context/daemon đích đã được phê duyệt | Pull read-only đúng artifact | Runtime secrets của môi trường đích | Credential push và Docker socket mở cho app |
| Ứng dụng API runtime | **Không cần Docker daemon access** | **Không cần registry token** sau khi image được phân phối | DB/API secrets được grant cho service | `/var/run/docker.sock`, full Docker config, private registry PAT |

### 12.1. Đừng trộn quyền registry và quyền deploy

Một job build/publish image có thể có quyền push vào registry nhưng **không nên mặc định** có khả năng điều khiển production Docker Engine. Một job deploy có thể có quyền pull image đã được phê duyệt và thao tác trên daemon đích nhưng không cần quyền xóa/chỉnh sửa image ở registry.

Nếu cùng một account/token được dùng cho mọi giai đoạn, một sự cố ở job yếu nhất có thể ảnh hưởng cả nguồn image và môi trường chạy. Tách identity/scope là cách giảm blast radius.

### 12.2. Quyền Docker daemon của runner vẫn là vấn đề lớn

Dù registry token chỉ có `pull`, một runner có quyền Docker API rootful rộng trên host chia sẻ vẫn có thể tạo container, mount dữ liệu và tác động project khác. Đây là hai bề mặt tấn công độc lập.

Đối với code/PR không tin cậy, ưu tiên runner/VM được cấp riêng và hủy sau job, không có credentials production hoặc host mounts nhạy cảm. Việc dùng Docker CLI trong script không tự làm môi trường CI được sandbox an toàn.

## 13. Ví dụ GitHub Actions: private pull bằng quyền read-only

Dưới đây là ví dụ workflow **chỉ chạy khi được kích hoạt có chủ đích**. Nó sử dụng GitHub Container Registry (`ghcr.io`) và token do nền tảng cấp cho workflow, nếu token được cấp quyền đọc package tương ứng.

~~~yaml
name: Validate Compose and private image access

on:
  workflow_dispatch:

permissions:
  contents: read
  packages: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    env:
      # Placeholder: thay bằng image private hợp lệ trong tổ chức.
      PRIVATE_IMAGE: ghcr.io/your-org/your-private-probe:approved-tag

    steps:
      - uses: actions/checkout@v4

      - name: Validate base Compose model
        run: docker compose config -q

      - name: Start local test stack
        run: |
          docker compose up -d
          docker compose --profile tests run --rm -T smoke

      - name: Authenticate to GHCR for private pull
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Pull approved private image
        run: |
          docker compose -f compose.yaml -f compose.private.yaml \
            --profile private config -q
          docker compose -f compose.yaml -f compose.private.yaml \
            --profile private pull private_probe

      - name: Collect service diagnostics on failure
        if: ${{ failure() }}
        run: |
          docker compose ps -a || true
          docker compose logs --no-color --timestamps --tail=100 || true

      - name: Clean local stack
        if: ${{ always() }}
        run: docker compose --profile tests down || true
~~~

**Điều kiện để ví dụ hoạt động:**

- Repo workflow cần được cấp quyền truy cập package private tương ứng; `packages: read` **không tự cấp** quyền tới mọi package trong mọi org.
- `PRIVATE_IMAGE` phải trỏ tới image/tag hoặc digest **thực sự tồn tại**. `ghcr.io/your-org/...` là placeholder; không thể copy nguyên rồi mong pull thành công.
- Runner phải có Docker Engine/Compose được hỗ trợ và runner phải được phép sử dụng nó.
- Bản ví dụ chỉ pull `private_probe`, **không chạy image chưa biết hành vi**. Kiểm tra image provenance/digest trước khi đưa vào build hoặc deploy thực.
- `docker/login-action` xử lý đăng nhập ở workflow; vẫn phải xem chính sách cleanup, phiên bản action và quản lý credential trong runner theo yêu cầu tổ chức.
- Khi cần bảo vệ supply chain chặt hơn, pin GitHub Actions theo commit SHA đã được xác minh và có chính sách cập nhật action; các tag `@v4`/`@v3` trong bài dùng để minh họa cú pháp dễ đọc.
- Workflow đặt ở `workflow_dispatch` để tránh tự cấp private package credentials cho mọi sự kiện từ nhánh không tin cậy. Trong dự án thật vẫn phải kiểm tra quyền ai được kích hoạt workflow, repository settings và môi trường bảo vệ.
- Nếu phần test local thất bại, job không tiến tới bước private pull. Bước chẩn đoán `if: failure()` vẫn chụp trạng thái có thể chụp trước cleanup.

### 13.1. Tại sao không in `GITHUB_TOKEN`?

Token của GitHub Actions là secret. Không thêm dòng `echo${${ secrets.GITHUB_TOKEN }}`, không đưa nó vào URL và không cố tạo output debug bằng cách in toàn bộ environment. Cơ chế che secret trong CI có thể giúp giảm rủi ro nhưng **không bảo đảm** mọi biến thể/encoding của token đều được ẩn.

### 13.2. Pull khác push

Nếu workflow chỉ xác minh quyền `pull`, nó không cần `packages: write`. Khi pipeline cần `push` image, phải thiết kế job publisher riêng, quyền chính xác, bảo vệ nhánh/tag, audit và chính sách xác minh artifact. Đừng thêm quyền ghi cho mọi job chỉ vì một job cuối pipeline cần publish.

### 13.3. Không xem dấu `PASS` của image pull là dấu `PASS` ứng dụng

`docker compose ... pull private_probe` thành công chứng minh thao tác image distribution theo identity hiện tại. Nó chưa chạy container, chưa thử HTTP app, chưa xác minh API auth hay DB correctness. Ngược lại, smoke test lab cơ bản chỉ thử Nginx/API, **không** chứng minh token registry private còn hợp lệ.

Cần báo cáo hai kết quả riêng:

~~~text
Integration stack smoke: PASS / FAIL
Private registry pull: PASS / FAIL / NOT-RUN
~~~

Cách ghi này giúp người đọc không suy diễn sai phạm vi một bài test.

## 14. Runtime secrets không phải thông tin đăng nhập registry

Compose hỗ trợ `secrets` cho dữ liệu mà **container runtime** cần, ví dụ password DB hoặc API key nghiệp vụ.

Ví dụ khai báo bổ sung mang tính minh họa:

~~~yaml
services:
  api:
    image: example/organization-api:approved
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Image và file path ở ví dụ này không được tạo trong lab cơ bản. Ý nghĩa ở đây là:

- Registry token dùng để **phân phối/pull image** trước khi app chạy.
- `db_password` được cấp cho `api` vì app cần nói chuyện với database khi runtime.
- `DB_PASSWORD_FILE` chỉ là **đường dẫn tới file secret**, app phải tự đọc file hoặc entrypoint có hỗ trợ biến `_FILE`.
- Không có lý do cấp registry token cho app chỉ vì app dùng một image private.
- Không có lý do cấp DB password cho gateway/tool test chỉ vì chúng cùng project Compose.

Trên Compose local, secret file có thể được mount từ file nguồn trên host; tính năng này không tự là vault mã hóa, rotation hoặc kiểm soát đầy đủ quyền truy cập host. Với app chạy non-root, phải **kiểm tra quyền đọc secret file thực tế** và cách implementation map ownership/mode; không mặc định mọi tùy chọn uid/gid/mode đều được hỗ trợ giống Swarm.

### 14.1. Image build secret là một loại thứ ba

Nếu build cần fetch source/private package ở thời điểm `RUN`, có thể cần BuildKit secrets/SSH mount. Đó là **credential chỉ phục vụ một bước build**, khác với:

- CLI registry auth dùng cho `docker pull`/`docker compose pull`.
- Runtime secret cấp vào container app sau khi chạy.

Cần thiết kế riêng từng loại, tránh dùng một token quyền rộng cho cả ba mục đích. Không dùng Dockerfile `ARG`, `ENV` hoặc `COPY` làm cách lưu token private trong image.

## 15. Kiểm tra bảo mật của daemon trước khi chạy Compose

Một quy trình không phá hoại trên máy của **người đã được cấp quyền**:

~~~bash
# Đúng CLI và daemon nào?
docker version
docker compose version
docker context show

# Daemon server có phản hồi không?
docker info --format 'ServerVersion={{.ServerVersion}}'

# Project định thao tác có hợp lệ không?
docker compose config -q

# Chỉ xem trạng thái project hiện tại.
docker compose ps -a
~~~

### 15.1. Diễn giải lỗi daemon

| Thông báo/triệu chứng | Nhóm nguyên nhân | Hướng kiểm tra an toàn |
|---|---|---|
| `permission denied ... docker.sock` | OS principal không được phép dùng socket/daemon hiện tại. | Xem user, socket permissions/ACL và chính sách cấp quyền; không chmod 666. |
| `Cannot connect to the Docker daemon` | Daemon không chạy, sai context/endpoint, SSH/TLS/network lỗi. | Kiểm tra `docker context show`, endpoint đã được cấp, service Docker/SSH. |
| `context deadline exceeded` | Endpoint remote chậm/mất kết nối hoặc daemon quá tải. | Kiểm tra reachability, timeout, logs của host/daemon đúng quyền. |
| `error during connect: open ...` | Docker CLI đang trỏ tới socket/pipe không tồn tại. | Kiểm tra context, Docker Desktop/Engine và biến shell. |
| `x509: certificate signed by unknown authority` | Trust chain TLS không được thiết lập đúng. | Kiểm tra certificate authority, endpoint và certificate rotation; **không tắt TLS verify** để vượt lỗi. |
| SSH authentication denied | Identity/SSH account không có quyền đăng nhập endpoint. | Kiểm tra SSH principal, allowed keys, host policy; không copy key của người khác. |
| SSH thành công nhưng Docker permission denied remote | User remote không được quyền Docker socket. | Quản trị viên remote phải xét cấp quyền, không cấp bừa nhóm docker. |
| Lệnh Compose thao tác nhầm stack | Sai context, project name, Compose files/working directory. | Ghi rõ `-p`/`-f`/`--context`, xem daemon trước `down`. |

Một lỗi quyền **không nên được “sửa” bằng cách thay đổi policy host mà không có phê duyệt**. Thay vì áp dụng mẹo trong một issue cũ, xác định principal nào cần quyền gì, ở môi trường nào và trong thời gian bao lâu.

### 15.2. Đánh giá các biện pháp giảm rủi ro theo lớp

| Biện pháp | Nó giảm điều gì? | Không thay được gì? |
|---|---|---|
| Daemon rootless | Giảm một số tác động root-level của daemon bị lạm dụng. | Không phân quyền chi tiết mọi project giữa người cùng daemon. |
| Runner/VM cô lập | Giảm ảnh hưởng chéo khi CI chạy code không tin cậy. | Không làm token registry được cấp tự thu hẹp scope. |
| SSH/TLS cho remote Docker | Bảo vệ/xác thực kênh giao tiếp tới endpoint. | Không biến người có Docker API access thành read-only. |
| OS ACL trên Docker socket | Quy định principal nào nói chuyện được với socket. | Không tạo RBAC per-container cho mọi principal đã được cấp socket rộng. |
| Docker authorization layer/proxy chuyên dụng | Có thể hạn chế API khi được thiết kế đúng. | Không thay application auth hoặc registry permission. |
| `user`, `cap_drop`, `read_only` trong service | Giảm đặc quyền của process container. | Không hạn chế người điều khiển daemon có thể sửa Compose/create container khác. |
| Registry token chỉ read | Giảm khả năng sửa/xóa image tại registry. | Không giảm quyền quản trị host Docker của runner. |
| Image pin digest/signature | Giảm rủi ro tag thay đổi và supply-chain khi policy xác minh. | Không xác thực HTTP user hoặc thay token management. |

## 16. Chẩn đoán lỗi registry theo đúng tầng

### 16.1. Bảng lỗi thường gặp

| Triệu chứng | Có thể là gì? | Kiểm tra ưu tiên |
|---|---|---|
| `unauthorized: authentication required` | Chưa login, token hết hạn, sai registry host, không có credential đúng config. | Hostname image, `DOCKER_CONFIG`, login và token expiry. |
| `denied: requested access to resource is denied` | Principal thiếu quyền repo/package, policy registry từ chối. | Scope read, repository path, package grants; không tự cấp admin. |
| `manifest unknown` hoặc `not found` | Tag/digest không tồn tại hoặc registry che tài nguyên không được cấp quyền. | Xác minh reference từ nguồn có thẩm quyền, permissions phù hợp. |
| `no basic auth credentials` | Client/builder không gửi được auth cho registry yêu cầu. | Cấu hình Docker CLI/helper, identity của user/CI, bước login. |
| `error getting/storing credentials` | Credential helper thiếu, hỏng hoặc bị hạn chế quyền. | `credsStore`/`credHelpers` và binary helper trên đúng OS. |
| `x509 certificate error` với registry | TLS trust chain hoặc endpoint sai. | Certificate/CA/registry hostname, proxy; không bỏ kiểm tra TLS. |
| `i/o timeout` hoặc DNS fail | Registry hoặc network/proxy unreachable. | DNS, firewall, registry availability, runner egress. |
| `pull` hoạt động thủ công nhưng fail trong CI | CI dùng identity/config/token/context khác, scope thiếu. | So pipeline permissions, `DOCKER_CONFIG`, job user và repository grant. |
| `docker login` thành công nhưng `pull` bị denied | Credential đúng nhưng không được phép đọc image. | Authorization theo repository/package; phân biệt với auth. |
| `docker compose up` chạy được từ image cache | Image đã có ở daemon, chưa chắc token hiện tại có pull permission. | Thử thao tác pull chủ động trên môi trường cô lập được phép. |
| `sudo docker pull` fail dù user pull được | `sudo` có thể dùng Docker config/credential store của user khác. | Xem identity và config đang dùng; không copy credential bừa sang root. |

### 16.2. Vì sao `docker login` thành công vẫn chưa đủ?

Registry có thể xác thực user nhưng **quyền truy cập package cụ thể** vẫn bị chặn. Ví dụ robot token có thể pull `org/dev-api` nhưng không được đọc `org/private-data-api`. Bởi vậy cần thử đúng **image reference**, không chỉ kiểm tra lệnh login.

Lưu ý: `docker login registry.example.com` không kéo một image nào. `docker compose config -q` cũng không chứng minh quyền pull. Muốn kiểm tra quyền distribution, dùng `docker compose ... pull <service>` hoặc lệnh tương đương trên registry đã được cấp quyền.

### 16.3. Cache không phải authorization

Nếu image đã được lưu trong Docker Engine, một số thao tác Compose có thể chạy image đó mà không cần liên lạc registry ở invocation hiện tại. Điều này hữu ích cho offline development nhưng dễ gây ngộ nhận:

> “Compose chạy bình thường, vậy token registry của tôi chắc chắn còn hiệu lực.”

Kết luận ấy không có cơ sở. Muốn kiểm tra quyền pull, dùng lệnh pull thật trên môi trường được phê duyệt và kiểm tra kết quả/exit code. Không cần `docker system prune` hoặc xóa toàn bộ cache trên máy chia sẻ; những thao tác đó có thể ảnh hưởng image/container của người khác.

## 17. Chuỗi kiểm tra quyền cho một lần triển khai

Trước khi triển khai một Compose stack dùng private images, người vận hành có thể thực hiện **chuỗi kiểm tra có giới hạn tác động**:

~~~mermaid
flowchart TD
    A["Xác định người/CI principal<br/>và môi trường đích"]
    B["Kiểm tra Docker context + quyền daemon"]
    C{"Có quyền hợp lệ?"}
    D["Kiểm tra image refs và digest đã duyệt"]
    E["Kiểm tra registry principal / pull scope"]
    F{"Pull đúng image thành công?"}
    G["Kiểm tra Compose config/secret grants/networks"]
    H["Up/deploy theo change approval"]
    I["Healthcheck + smoke tests + logs"]
    J["Ghi kết quả và quyền/audit"]
    Block["Dừng và xin xử lý quyền<br/>không tự mở socket/token"]
    A --> B --> C
    C -->|Không| Block
    C -->|Có| D --> E --> F
    F -->|Không| Block
    F -->|Có| G --> H --> I --> J
~~~

Một ví dụ lệnh **kiểm tra** trên máy đã có image/token/context đúng:

~~~bash
docker context show
docker info --format 'Server={{.ServerVersion}}'
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private config -q
docker compose -f compose.yaml -f compose.private.yaml \
  --profile private pull private_probe
~~~

Để thao tác trên remote daemon, bổ sung context tường minh theo chính sách. Không chuyển ngay sang `up` hoặc `down` trên production chỉ vì lệnh pull đã trả 0; còn cần quyền/change approval và test nghiệp vụ.

## 18. Quyền registry và Docker daemon trong sự cố rò rỉ

### 18.1. Nghi lộ registry token

Một token registry bị đưa vào Git, log CI hoặc artifact download cần được xử lý **ở phía hệ thống cấp token**, không chỉ bằng `docker logout`.

Quy trình định hướng:

1. **Khoanh phạm vi:** token thuộc principal nào, registry/repository nào, quyền read/push/delete nào, thời hạn bao lâu?
2. **Hạn chế sử dụng:** revoke/rotate token qua provider, cập nhật secret store/CI theo luồng phê duyệt.
3. **Xem audit:** ai đã pull/push/delete, tag/digest nào thay đổi trong khoảng nghi vấn?
4. **Kiểm tra image trust:** nếu token có quyền write, xác minh image/digest/signature đã phát hành và xem xét tái build/redeploy artifact tin cậy.
5. **Giảm khả năng lặp lại:** tránh in token, chuyển sang token ngắn hạn/ít quyền, cập nhật quyền package và review CI.
6. **Thông báo và lưu bằng chứng** theo quy trình incident response của tổ chức.

Một token chỉ đọc vẫn có thể để lộ image/private metadata, vì vậy không coi read-only là “không có tác hại nếu bị lộ”.

### 18.2. Nghi Docker socket hoặc daemon access bị lạm dụng

Mức độ nghiêm trọng có thể cao hơn lộ read-only registry token, vì principal có quyền daemon rộng có thể tác động container, network, mounts, secrets và dữ liệu của nhiều project.

Quy trình nên do người có thẩm quyền thực hiện:

1. Xác định daemon/host/context và principal có liên quan; hạn chế truy cập từ nguồn nghi vấn.
2. Giữ bằng chứng/audit theo chính sách trước các thao tác phá hủy; tránh chạy `down -v`/prune làm mất dữ liệu điều tra.
3. Đánh giá container/image/mount/network bất thường và credentials trên host có thể bị ảnh hưởng.
4. Thu hồi/rotate SSH keys, TLS client certificates, CI runner credentials, registry tokens và application secrets theo phạm vi xác minh.
5. Xem xét tái tạo host/runner từ trạng thái tin cậy nếu độ tin cậy của daemon/host không còn bảo đảm.
6. Khắc phục phân quyền và quan sát; không chỉ xóa một container lạ rồi coi sự cố kết thúc.

Nếu daemon/host bị compromise, output `docker ps` hoặc `docker inspect` từ chính host đó có thể không đủ tin cậy để kết luận không còn tác động. Cần tham chiếu nguồn log/bằng chứng độc lập khi quy trình incident response yêu cầu.

## 19. Review một cấu hình Compose rủi ro

Hãy xem cấu hình **cố ý sai** sau:

~~~yaml
services:
  admin_tool:
    image: example/admin-tool:dev
    profiles: ["debug"]
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /home/developer/.docker:/root/.docker:ro
      - /home/developer/.ssh:/root/.ssh:ro
    environment:
      REGISTRY_TOKEN: "a-real-secret-would-be-here"
    ports:
      - "9000:9000"
~~~

Đây là ví dụ để nhận diện rủi ro, **không phải lệnh/lab cần chạy**.

| Thành phần | Rủi ro | Cách sửa theo nguyên tắc |
|---|---|---|
| `profiles: [debug]` | Chỉ điều khiển việc chọn service, không phải ACL. | Dùng CI/daemon permissions và authentication riêng. |
| `privileged: true` | Mở rộng quyền process/container quá nhu cầu. | Bỏ hoặc cấp capability tối thiểu theo yêu cầu được review. |
| Docker socket mount `:ro` | Vẫn có thể gửi API request thay đổi tài nguyên nếu socket accessible. | Không mount; dùng API/runner/daemon riêng được kiểm soát. |
| Full `~/.docker` mount | Có thể lộ registry credentials và contexts. | Credential ở CLI/runner cho thao tác image; không đưa vào app. |
| Full `~/.ssh` mount | Có thể lộ private keys và known hosts. | Dùng SSH identity ở client theo scope/approval; tránh mount full directory. |
| Token literal trong environment | Dễ lộ qua source, Compose config, inspect, logs. | Dùng secret manager cho giai đoạn phù hợp; không dùng runtime env để pull. |
| `ports: "9000:9000"` | Có thể publish admin UI ra nhiều interface host. | Chỉ publish khi cần, bind loopback/vpn, auth, network policy. |
| Image `:dev` không pin | Tag có thể thay đổi hoặc image chưa được kiểm chứng. | Pin digest và quy trình review/provenance tương ứng. |

**Kết luận:** Một service debug có thể mang quyền daemon và registry credential rất lớn khi nó được khởi động. Tắt profile theo mặc định **không biến cấu hình đó thành an toàn**.

## 20. Bài tập thực hành

### Bài A — Phân biệt ba danh tính

Một developer có quyền `docker compose up` trên host nhưng không pull được image private. Một CI robot có token pull image nhưng không có quyền Docker socket. Một service API có DB password từ runtime secret.

Hãy điền danh tính nào cần được cấp quyền ở đâu, và vì sao không thể dùng một credential để giải quyết cả ba nhu cầu.

**Tiêu chí đạt:** Phân biệt daemon authorization, registry authorization và application runtime auth.

### Bài B — Đánh giá quyền nhóm `docker`

Tổ chức muốn cho toàn bộ thực tập sinh vào nhóm `docker` trên server đang chạy cả staging và jobs khác. Hãy mô tả bề mặt quyền mà quyết định này có thể cấp, các nguy cơ và một phương án khác an toàn hơn (runner/VM/daemon cô lập, least privilege).

**Tiêu chí đạt:** Không gọi membership nhóm docker là quyền chỉ đọc.

### Bài C — Socket mount read-only

Một Compose service gắn `/var/run/docker.sock:/var/run/docker.sock:ro` và nhóm nói “đã ngăn lệnh write”. Giải thích vì sao câu này có thể sai ở tầng Docker API, và đề xuất cách làm khác nếu chỉ cần service/container metrics.

### Bài D — Xác minh context trước deploy

Giả sử terminal có context `prod` được chọn từ lần trước. Viết checklist để tránh chạy `down` nhầm môi trường khi muốn debug trên dev. Nêu vai trò của `docker context show`, cờ `--context`, `-p` và lệnh `ps`.

**Tiêu chí đạt:** Không xem `compose.yaml` một mình quyết định daemon nào sẽ bị tác động.

### Bài E — Chạy lab public

Dựng `daemon-registry-lab` với image public. Kiểm tra `config -q`, `up -d`, `ps -a`, `/api/version` và job `smoke`.

**Tiêu chí đạt:** Không cần private registry token cho lab nền, không mount Docker socket vào app.

### Bài F — Kiểm tra private image pull

Với registry/repository test mà bạn được cấp quyền, thiết lập `REGISTRY_HOST`, `REGISTRY_USER`, `PRIVATE_IMAGE` rồi chạy `private-pull.sh`. Phân biệt lỗi permission daemon và lỗi auth/permission registry.

**Tiêu chí đạt:** Token không được in ra CLI args/log, lệnh `pull private_probe` được kiểm tra riêng với app smoke.

### Bài G — Thử token chỉ có quyền đọc

Trên registry do nhóm kiểm soát, cấp token chỉ `pull` cho một image. Giải thích vì sao nó có thể dùng cho `docker compose pull` nhưng không nên dùng cho job `push`. **Không thử lệnh phá hoại hoặc xóa tag** để chứng minh quyền.

### Bài H — Chẩn đoán credential helper

Máy A login thành công, máy B báo thiếu `docker-credential-...`. Kiểm tra ý nghĩa của `credsStore`/`credHelpers`, OS backend và binary helper. Vì sao copy nguyên `config.json` từ máy A sang B không phải giải pháp chuẩn?

### Bài I — Không nhầm Docker secret với registry token

Một service API chạy với private image, và cũng phải gọi private database. Nêu hai bước credential riêng: kéo image ở CLI/daemon và cấp runtime secret vào container cho SQL. Giải thích vì sao API không cần full `~/.docker/config.json`.

### Bài J — CI từ pull request không tin cậy

Đánh giá việc cấp production Docker socket và registry write token cho job chạy code PR bên ngoài. Thiết kế tách runner, permissions và workflow publish tin cậy. Nêu cách giữ logs không chứa credential.

### Bài K — Phản ứng token bị lộ

Một token registry có quyền push xuất hiện trong artifact CI public. Lập checklist revoke, audit image history/digests, cập nhật runner secrets và đánh giá khả năng image bị thay thế.

### Bài L — Phản ứng nghi Docker daemon compromise

Trong một runner dùng chung, xuất hiện container không thuộc job được phê duyệt và Docker API endpoint đang mở ra mạng. Nêu dữ liệu cần giữ, cách cô lập có kiểm soát và lý do không nên chỉ chạy `docker system prune -a` để “làm sạch”.

### Bài M — Chính sách ít quyền cho bốn vai trò

Thiết kế bảng quyền cho developer, CI test, CI publisher và deployer. Với mỗi vai trò, nêu daemon/host được phép truy cập, registry scope, token TTL, nơi lưu credential và cơ chế audit.

### Bài N — Pin digest và provenance

Vì sao token pull hợp lệ chưa chứng minh image đáng tin? Đề xuất cách pin digest và kiểm tra provenance/signature, lưu phiên bản image trong pipeline để nhận biết tag thay đổi.

## 21. Câu hỏi ôn tập

1. Ba miền danh tính nào thường xuất hiện trong một workflow Docker Compose?
2. Vì sao quyền Docker daemon trên Linux rootful thường được xem là root-equivalent?
3. Membership trong nhóm `docker` có chỉ cho phép `docker ps` hay không?
4. Vì sao `chmod 666` cho Docker socket là cách khắc phục nguy hiểm?
5. Docker rootless mode khác `userns-remap` về daemon privilege ở điểm nào?
6. Vì sao mount Docker socket với `:ro` không đồng nghĩa API chỉ đọc?
7. `docker context show` giúp tránh rủi ro nào trước khi `compose down`?
8. SSH remote Docker đã mã hóa đường truyền có tự giới hạn quyền daemon không?
9. Docker API TCP không xác thực gây rủi ro gì?
10. Registry `pull` token khác `push` token ở phạm vi tác động nào?
11. `docker login` thành công có chứng minh bạn có quyền pull mọi private image không?
12. Registry token có được Compose tự cấp vào environment của service app không?
13. Tại sao không nên đưa Docker registry credential vào `services.api.environment`?
14. `--password-stdin` giải quyết vấn đề nào của việc truyền token qua CLI?
15. Chuỗi base64 ở `auths` có phải mã hóa bí mật không?
16. `credsStore` và `credHelpers` khác nhau ở ý nghĩa gì?
17. `DOCKER_CONFIG` ảnh hưởng tới quy trình login/pull như thế nào?
18. Vì sao `docker logout` không thay cho revoke token tại registry?
19. Vì sao một private image đã cache có thể làm `up` thành công dù token hiện tại không hợp lệ?
20. Trong lab, vì sao `PRIVATE_IMAGE` được đặt ở file Compose riêng thay vì file nền có profile?
21. Vì sao một container chạy user non-root vẫn không làm principal điều khiển daemon thành ít quyền?
22. Runtime secret cấp cho API khác credential dùng pull image như thế nào?
23. Dùng Dockerfile `ARG` cho token có nguy cơ rò qua các nơi nào?
24. Vì sao CI từ untrusted PR không nên nhận registry token có quyền push hoặc Docker socket của host quan trọng?
25. Trong GitHub Actions, `packages: read` đã đủ để pull mọi private package chưa?
26. Khi gặp `denied`, làm sao phân biệt lỗi xác thực với thiếu quyền repository?
27. Exit code nào hoặc kết quả nào đủ chứng minh private image pull thành công?
28. Token pull read-only có thể gây thiệt hại gì nếu bị lộ?
29. Khi nghi token push bị lộ, tại sao cần kiểm tra cả image digest/provenance?
30. Những kiểm soát nào cần nằm ở host/daemon, những kiểm soát nào ở registry, và những kiểm soát nào ở ứng dụng?

## 22. Checklist trước khi chấp thuận Compose workload có private registry

| Câu hỏi review | Trả lời cần được chứng minh |
|---|---|
| Docker context/daemon đích đã xác định đúng? | Context, endpoint và môi trường được ghi rõ. |
| Ai có thể nói chuyện với daemon? | OS/SSH/TLS principal, nhóm/ACL, phạm vi và approval. |
| Daemon có đang chia sẻ với job/code không tin cậy? | Isolation/runner policy, không cấp root-equivalent bừa bãi. |
| Có container mount Docker socket? | Không, trừ exception được thẩm định và kiểm soát. |
| Có `privileged`/host mounts rộng không? | Chỉ khi thật cần và đã review bảo mật. |
| Image đến từ đâu? | Registry/repository/authoritative digest đã xác minh. |
| Pull và push credentials đã tách? | Token read-only cho deploy/test; writer riêng có hạn quyền. |
| Token được lưu ở đâu? | Secret manager/credential helper, không ở Compose/Git/image. |
| Cách login có lộ token ở CLI args/log không? | `--password-stdin` hoặc action/credential provider được kiểm soát. |
| Token có thể rotate/revoke và audit? | Provider procedure, TTL và logs hiện có. |
| Service app có nhận credential registry không cần thiết? | Không mount full Docker config hoặc truyền token vào app. |
| Runtime secrets được grant đúng service? | Danh sách service→secret tối thiểu, không grant rộng. |
| Registry auth có bị nhầm với image trust? | Có kiểm tra digest/provenance/vulnerability policy. |
| CI run có đủ metadata để điều tra? | Commit, image digest, context, exit code, logs đã lọc. |
| Quy trình ứng phó khi lộ socket/token đã rõ? | Chủ sở hữu, thu hồi, audit và phục hồi được chỉ định. |

**Ghi nhớ:** **Quyền Docker daemon và quyền đăng nhập registry là hai miền kiểm soát khác nhau.** Người có quyền Docker API rộng trên daemon rootful có thể tác động sâu tới host và những project khác; token registry chỉ xác định những image/repository principal được pull/push theo scope. Hãy kiểm tra Docker context trước mọi thao tác, không cấp Docker socket như quyền read-only, không đặt registry token trong Compose environment/Dockerfile hoặc container app, dùng credential helper/`--password-stdin` và token ngắn hạn ít quyền. Khi CI và production cần image private, hãy tách identity cho pull, publish và deploy, xác minh image digest/provenance, bảo vệ logs và chuẩn bị quy trình revoke/audit khi có sự cố.



