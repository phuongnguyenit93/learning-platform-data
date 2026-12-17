# Sử dụng Docker hoặc Podman để chạy ứng dụng trong container

Container giúp chạy ứng dụng cùng môi trường phụ thuộc mà không cài trực tiếp toàn bộ phần mềm lên Ubuntu. Tuy nhiên, “chạy được container” mới là bước đầu: người quản trị cần biết ứng dụng lấy từ đâu, được mở cổng nào, được đọc dữ liệu nào và dừng ra sao.

Bài này thuộc chương **Ảo hóa và container** trong module **OPERATING_SYSTEM_LINUX**. Môi trường thực hành là một máy Ubuntu LTS được phép quản trị. Ta dùng **Podman rootless** cho một ví dụ duy nhất: phục vụ trang HTML thử nghiệm qua địa chỉ loopback. Phần đối chiếu Docker giúp chuyển các thao tác cơ bản sang công cụ đang được tổ chức sử dụng.

## 1. Hiểu đúng đối tượng đang vận hành

| Khái niệm | Ý nghĩa khi làm việc |
| --- | --- |
| Image | Gói bất biến chứa chương trình, thư viện và cấu hình mặc định để tạo container. |
| Container | Một thực thể được tạo từ image, có cấu hình chạy, trạng thái và vòng đời riêng. |
| Registry | Dịch vụ phân phối image, chẳng hạn Docker Hub. |
| Repository | Tên nhóm image trong registry, ví dụ `library/python`. |
| Tag | Nhãn chọn phiên bản/biến thể. Tag có thể được nhà phát hành trỏ sang nội dung mới. |
| Digest | Định danh theo nội dung, dùng khi cần chỉ rõ image đã kiểm định. |

Tên `docker.io/library/python:3.12-alpine` gồm registry `docker.io`, repository `library/python` và tag `3.12-alpine`. Một image có thể tạo nhiều container độc lập. Xem cách phân biệt image, container và máy ảo trong [tài liệu khái niệm của Docker](https://docs.docker.com/learn/content/what-is-a-container/).

Trên Linux, container dùng chung kernel với máy chạy container, không khởi động một kernel khách riêng như máy ảo thông thường. Namespaces tách các góc nhìn như tiến trình, mạng và filesystem; cgroups phục vụ thống kê và giới hạn tài nguyên. Chúng là các lớp bảo vệ, không phải cam kết an toàn tuyệt đối. Vì thế, cập nhật kernel/runtime và chọn cấu hình hạn chế quyền vẫn là công việc quản trị Ubuntu. [Docker Engine security](https://docs.docker.com/engine/security/)

## 2. Chọn Docker hay Podman

| Tiêu chí | Docker Engine | Podman trên Linux |
| --- | --- | --- |
| Mô hình sử dụng | CLI giao tiếp với Docker daemon. | Các lệnh local cơ bản không đòi hỏi daemon quản lý chạy thường trực. |
| Chạy không có quyền root trên host | Có chế độ Docker rootless, cần thiết lập đúng. | Hỗ trợ rootless với tài khoản thường. |
| Thao tác quen thuộc | `pull`, `run`, `ps`, `logs`, `stop`, `rm`. | Nhiều lệnh và tùy chọn có cú pháp tương tự Docker. |
| Lựa chọn thực tế | Phù hợp khi dự án và quy trình đã dùng Docker. | Thuận tiện cho bài thực hành local theo hướng rootless. |

Podman có thể dùng image từ Docker Hub; chữ `docker.io` trong tên image không có nghĩa phải cài Docker Engine. Sự tương đồng CLI không bảo đảm mọi API, mạng, Compose hay tùy chọn đều giống nhau. Không đặt alias để che giấu công cụ đang dùng khi chẩn đoán. [Podman manual](https://docs.podman.io/en/latest/markdown/podman.1.html), [Docker rootless mode](https://docs.docker.com/engine/security/rootless/)

**Không nhầm ba việc khác nhau:**

- Gõ lệnh Docker không có `sudo` nhờ nhóm `docker` không đồng nghĩa daemon là rootless. Nhóm này cấp quyền tương đương root.
- Rootless nói về quyền của engine/container đối với host.
- `--user` chọn UID/GID của tiến trình trong container. Bài này dùng cả rootless lẫn UID khác 0.

Không tự thêm tài khoản vào nhóm `docker` chỉ để bỏ một thông báo lỗi quyền. Nếu chọn Docker, dùng hướng dẫn [cài Docker Engine trên Ubuntu](https://docs.docker.com/engine/install/ubuntu/) và xem cảnh báo [quyền của nhóm docker](https://docs.docker.com/engine/install/linux-postinstall/). Không trộn các nguồn cài đặt APT, Snap và kho của nhà cung cấp trong cùng một quy trình.

## 3. Chuẩn bị Ubuntu và kiểm tra rootless

### Điều kiện của bài thực hành

- Ubuntu 24.04 LTS hoặc một bản LTS mới hơn đang được hỗ trợ, đã cập nhật.
- Một phiên đăng nhập người dùng thông thường; có quyền `sudo` để cài gói.
- Có kết nối tới kho APT và Docker Hub, đủ dung lượng cho image.
- Cgroups v2 và các controller CPU, memory, pids được cấp phù hợp cho phiên người dùng.
- Chỉ dùng dữ liệu thử nghiệm; không thực hiện trên máy chủ sản xuất.

Cài Podman từ kho Ubuntu:

```bash
sudo apt update
sudo apt install podman uidmap curl
```

Gói Podman có trong kho chính thức của các bản Ubuntu phù hợp. Phiên bản theo bản phân phối có thể khác tài liệu upstream; dùng `man podman-run` để kiểm tra tùy chọn của bản đã cài. [Podman installation](https://podman.io/docs/installation)

**Từ đây, chạy các lệnh `podman` bằng tài khoản thường, không thêm `sudo`:**

```bash
id -u
podman --version
podman info
grep "^$(id -un):" /etc/subuid /etc/subgid
```

Trong `podman info`, đối chiếu `host.security.rootless: true`, `host.cgroupVersion: v2` và thông tin controller. UID từ `id -u` phải khác 0. Đầu ra có thêm nhiều trường tùy phiên bản. [podman-info](https://docs.podman.io/en/latest/markdown/podman-info.1.html)

Với tài khoản local của bài lab, hai lệnh `grep` cần tìm được phân bổ subordinate UID/GID cho tài khoản. Đây là dải ID để ánh xạ người dùng trong container. Nếu thiếu, dải không đủ cho UID 10001 hoặc bị trùng với tài khoản khác, dừng và nhờ quản trị viên cấu hình theo chính sách máy. Không sao chép một dải số cố định từ Internet. Hệ thống dùng danh tính tập trung có thể quản lý subordinate IDs theo cơ chế khác. [Rootless Podman tutorial](https://github.com/podman-container-tools/podman/blob/main/docs/tutorials/rootless_tutorial.md)

Nếu chính sách AppArmor/user namespaces hoặc môi trường container lồng nhau chặn rootless, hãy dùng một máy Ubuntu thực hành được hỗ trợ. Không tắt cơ chế bảo vệ của host để vượt qua bài lab. Cũng không chuyển sang `sudo podman` để “sửa nhanh”: ngữ cảnh root và người dùng có kho image/container riêng, làm việc chẩn đoán dễ sai lệch.

## 4. Thực hành duy nhất: chạy trang HTML bằng Podman rootless

### 4.1. Tạo dữ liệu thử nghiệm trong thư mục riêng

Thực hiện các bước trong cùng một terminal để giữ các biến shell:

```bash
LAB_DIR="$(mktemp -d "$HOME/podman-web-lab.XXXXXX")"
install -d -m 0755 "$LAB_DIR/site"
printf '%s\n' '<!doctype html><html lang="vi"><meta charset="utf-8"><title>Linux lab</title><h1>Container da san sang</h1></html>' > "$LAB_DIR/site/index.html"
chmod 0644 "$LAB_DIR/site/index.html"
printf 'Thu muc lab: %s\n' "$LAB_DIR"
```

Thư mục được tạo mới để tránh ghi đè dữ liệu cũ. Bên trong chỉ có một trang thử nghiệm. Quyền 0755/0644 cho phép tiến trình UID khác chủ sở hữu đọc nội dung được mount; không cần `chmod 777`.

Bind mount đưa đúng thư mục host vào một đường dẫn trong container. Nó không sao chép dữ liệu vào image. Dữ liệu được mount có thể thay đổi độc lập với image, nên chỉ mount phạm vi tối thiểu. [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)

### 4.2. Tải image có tên đầy đủ và ghi nhận định danh

```bash
IMAGE="docker.io/library/python:3.12-alpine"
podman pull "$IMAGE"
podman image inspect --format '{{.Id}}' "$IMAGE"
podman image inspect --format '{{json .RepoDigests}}' "$IMAGE"
```

Tên đầy đủ tránh việc chọn nhầm registry khi Podman xử lý tên rút gọn. Nếu pull thất bại vì DNS, proxy, chứng chỉ hoặc giới hạn registry, xử lý đúng nguyên nhân; không bỏ kiểm tra TLS. [podman-pull](https://docs.podman.io/en/latest/markdown/podman-pull.1.html)

Image Python này thuộc nhóm Docker Official Images; đây là nguồn được chọn cho lab, không phải bảo đảm image không có lỗ hổng. Tag `3.12-alpine` vẫn có thể được cập nhật. [Python Official Image](https://hub.docker.com/_/python)

Ghi lại `RepoDigests` khi cần tái lập. Không đồng nhất image ID local với repository digest, và không tự bịa chuỗi `sha256`. Khi triển khai thật, lưu tham chiếu `registry/repository@sha256:...` đã kiểm định cùng kiến trúc đích và kế hoạch cập nhật. [podman-image-inspect](https://docs.podman.io/en/latest/markdown/podman-image-inspect.1.html)

### 4.3. Tạo và chạy container

Trước hết, xem `podman ps -a` để bảo đảm tên `web-demo` chưa thuộc container cần giữ. Nếu đã có, chọn tên khác và đổi nhất quán các lệnh sau; không tự xóa container lạ.

```bash
podman run -d \
  --name web-demo \
  --user 10001:10001 \
  --read-only \
  --cap-drop=all \
  --security-opt=no-new-privileges \
  --pids-limit=64 \
  --memory=128m \
  --cpus=0.5 \
  --publish 127.0.0.1:8080:8080 \
  --volume "$LAB_DIR/site:/srv:ro" \
  "$IMAGE" \
  python -m http.server 8080 --bind 0.0.0.0 --directory /srv
```

| Nhóm cấu hình | Tác dụng trong ví dụ |
| --- | --- |
| `-d`, `--name` | Chạy nền, đặt tên để quản lý. |
| `--user 10001:10001` | Không chạy ứng dụng bằng UID 0 trong container. |
| `--read-only` | Root filesystem chỉ đọc; không làm mọi mount trở thành chỉ đọc. |
| `--cap-drop=all` | Bỏ toàn bộ Linux capabilities của tiến trình. |
| `--security-opt=no-new-privileges` | Ngăn nhận thêm đặc quyền qua cơ chế như setuid khi thực thi chương trình. |
| `:ro` ở mount | Thư mục `/srv` chỉ được đọc từ container. |

Podman có thể tạo các tmpfs ghi được cho thư mục runtime khi dùng `--read-only`. Vì vậy không suy ra “container không ghi được ở bất cứ đâu”. Mọi tùy chọn engine nằm trước tên image; các từ phía sau là lệnh ứng dụng. [podman-run](https://docs.podman.io/en/latest/markdown/podman-run.1.html)

Các giới hạn đặt ra là 128 MiB bộ nhớ, mức CPU tương đương tối đa khoảng nửa một CPU theo quota và tối đa 64 tác vụ trong cgroup pids. Đây không phải phần RAM/CPU được đặt trước, cũng không phải giới hạn dung lượng đĩa. Tiến trình đa luồng có thể chạm giới hạn pids dù số chương trình ít. Nếu hệ thống báo không được phép đặt giới hạn, dừng lab để kiểm tra controller/delegation, không âm thầm bỏ giới hạn. [Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)

`python -m http.server` chỉ dùng làm máy chủ thử nghiệm. Không dùng mẫu này làm dịch vụ web sản xuất hoặc phục vụ tài liệu bí mật. [Python http.server](https://docs.python.org/3.12/library/http.server.html)

### 4.4. Kiểm chứng từ host và trong container

```bash
podman ps
podman port web-demo
curl --fail --show-error http://127.0.0.1:8080/
```

Kết quả cần đối chiếu:

- `podman ps` có `web-demo` đang chạy, không chỉ một ID được in khi tạo.
- Ánh xạ TCP trỏ từ `127.0.0.1:8080` của host đến cổng 8080 của container.
- `curl` nhận HTML chứa `Container da san sang`.

`podman ps` mặc định chỉ hiện container đang chạy; dùng `podman ps -a` khi ứng dụng thoát ngay. [podman-ps](https://docs.podman.io/en/latest/markdown/podman-ps.1.html)

`0.0.0.0` trong lệnh Python là địa chỉ lắng nghe **bên trong container**. `127.0.0.1` trong `--publish` là địa chỉ bind **trên host**. Nếu chỉ bind ứng dụng vào loopback của container, đường chuyển tiếp cổng có thể không tới được ứng dụng.

Nếu Ubuntu chạy trong VM, thực hiện `curl` ngay trong VM. Loopback của laptop và loopback của VM là hai nơi khác nhau. Không đổi sang mở mọi interface chỉ để thuận tiện truy cập từ máy khác.

Với Docker, bỏ địa chỉ host trong `-p` có thể công bố cổng ra ngoài máy. Đặc biệt, Docker Engine trước 28.0.0 có cảnh báo liên quan truy cập từ cùng mạng L2 ngay cả với cổng publish vào localhost; cập nhật engine thay vì coi loopback là ranh giới tuyệt đối trên phiên bản cũ. [Docker port publishing](https://docs.docker.com/engine/network/port-publishing/)

Kiểm tra danh tính tiến trình bằng một lệnh trong container đang chạy:

```bash
podman exec web-demo id
```

UID/GID cần là 10001. Lệnh `exec` không tạo một container mới; nó chạy thêm tiến trình trong container hiện tại. UID này không có nghĩa là cùng một tài khoản UID 10001 trên host khi rootless đang ánh xạ IDs. [podman-exec](https://docs.podman.io/en/latest/markdown/podman-exec.1.html)

### 4.5. Quan sát log, cấu hình và tài nguyên

```bash
podman logs --tail 20 web-demo
podman inspect --format '{{.State.Status}}' web-demo
podman inspect --format '{{.Config.User}}' web-demo
podman stats --no-stream web-demo
```

Log cần có dấu vết yêu cầu HTTP vừa gửi. Log container chủ yếu thu từ stdout/stderr theo logging driver; file log riêng của ứng dụng không tự xuất hiện ở đây. Có thể dùng `podman logs -f web-demo` để theo dõi; Ctrl+C chỉ dừng việc theo dõi log, không dừng container. [podman-logs](https://docs.podman.io/en/latest/markdown/podman-logs.1.html)

`inspect` giúp tách trạng thái runtime khỏi cấu hình. Hai lệnh mẫu cần cho `running` và `10001:10001`. Xem bản JSON đầy đủ khi cần kiểm tra mounts, cổng hoặc trạng thái thoát, nhưng tránh chia sẻ dữ liệu cấu hình có thể chứa bí mật. [podman-container-inspect](https://docs.podman.io/en/latest/markdown/podman-container-inspect.1.html)

`stats --no-stream` lấy một mẫu thay vì hiển thị liên tục. Số đo thay đổi theo tải, không có giá trị CPU cố định phải đạt. Rootless có hạn chế về thống kê mạng; thiếu số liệu mạng không chứng minh ứng dụng không truyền dữ liệu. [podman-stats](https://docs.podman.io/en/latest/markdown/podman-stats.1.html)

### 4.6. Dừng và dọn đúng tài nguyên của bài

```bash
podman stop web-demo
podman ps -a
podman rm web-demo
```

`stop` gửi tín hiệu dừng cho tiến trình chính và có thể cưỡng bức kết thúc sau thời gian chờ. Không giả định mọi ứng dụng đều lưu xong dữ liệu khi bị dừng; dịch vụ thật cần xử lý tín hiệu và shutdown phù hợp. [podman-stop](https://docs.podman.io/en/latest/markdown/podman-stop.1.html)

`rm` xóa container đã dừng, không xóa image và không xóa thư mục bind mount trên host. Giữ image trong cache không có nghĩa container vẫn chạy. Không dùng lệnh xóa toàn bộ hoặc `system prune` trên máy có công việc khác. [podman-rm](https://docs.podman.io/en/latest/markdown/podman-rm.1.html)

Thư mục lab vẫn còn để xem lại. Nếu muốn xóa, kiểm tra đường dẫn được in ở bước đầu và nội dung thư mục trước; chỉ xóa đúng dữ liệu thử nghiệm đó. Không xóa theo một biến shell đang rỗng hoặc không còn nhớ nguồn gốc.

## 5. Dữ liệu nào tồn tại sau khi xóa container?

| Nơi lưu | Vòng đời | Khi nên dùng |
| --- | --- | --- |
| Writable layer của container | Còn khi chỉ stop/start; mất khi xóa container. | Thay đổi tạm thời, không coi là bản lưu bền vững. |
| Bind mount | Dữ liệu nằm tại đường dẫn host, độc lập với container. | Mã nguồn hoặc cấu hình cần chỉnh trực tiếp từ host. |
| Named volume | Engine quản lý; thường có vòng đời độc lập với container. | Dữ liệu ứng dụng cần tồn tại qua lần tạo lại container. |
| tmpfs | Dữ liệu tạm trong bộ nhớ, không dùng để lưu lâu dài. | Tệp runtime hoặc dữ liệu tạm phù hợp. |

Named volume không phải bản sao lưu. Việc container bị xóa và việc volume bị xóa là hai quyết định khác nhau; phải đọc rõ các tùy chọn xóa dữ liệu trước khi chạy. Với cơ sở dữ liệu còn cần backup nhất quán và thử phục hồi. Bài lab dùng bind mount chỉ đọc, không tạo volume dữ liệu. [Docker volumes](https://docs.docker.com/engine/storage/volumes/)

Trong ví dụ, chỉnh `index.html` ở host rồi tải lại trang sẽ thay đổi nội dung phục vụ mà không sửa image. Cờ `:ro` chỉ ngăn ghi qua mount từ container, không ngăn chủ sở hữu trên host chỉnh file. Không mount toàn bộ thư mục home chỉ để đưa một trang HTML vào ứng dụng.

## 6. Đối chiếu thao tác với Docker

Bảng sau là bản đồ lệnh, không phải một bài lab thứ hai. Docker phải được cài và cấu hình theo hướng dẫn chính thức trước khi dùng; không giả định máy đã có daemon rootless.

| Việc cần làm | Podman | Docker |
| --- | --- | --- |
| Tải image | `podman pull IMAGE` | `docker pull IMAGE` |
| Tạo và chạy | `podman run [OPTIONS] IMAGE [COMMAND]` | `docker run [OPTIONS] IMAGE [COMMAND]` |
| Xem cả container đã dừng | `podman ps -a` | `docker ps -a` |
| Xem log | `podman logs NAME` | `docker logs NAME` |
| Xem cấu hình | `podman inspect NAME` | `docker inspect NAME` |
| Chạy lệnh trong container | `podman exec NAME COMMAND` | `docker exec NAME COMMAND` |
| Dừng rồi xóa | `podman stop NAME`, `podman rm NAME` | `docker stop NAME`, `docker rm NAME` |

Không coi việc đổi tên lệnh là đã kiểm tra mọi khác biệt. Xác minh lại quyền daemon, lưu trữ, mạng và các cờ bảo vệ trên engine đích. Không sửa container đang chạy bằng cách cài thêm gói rồi coi đó là quy trình triển khai: thay đổi cần được mô tả trong Dockerfile/Containerfile, build thành image mới và tạo lại container. [Docker: running containers](https://docs.docker.com/engine/containers/run/)

## 7. Chẩn đoán theo triệu chứng, không tăng quyền tùy tiện

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý an toàn |
| --- | --- | --- |
| Pull không thành công | Tên registry/tag, DNS, proxy, chứng chỉ, thông báo giới hạn tải. | Sửa cấu hình kết nối hoặc dùng thông tin đăng nhập được cấp; không bỏ TLS. |
| Tên container đã được dùng | `podman ps -a`. | Xác định chủ sở hữu/mục đích; dùng tên khác nếu chưa rõ. |
| Tạo xong rồi thoát | `podman ps -a`, `podman logs web-demo`. | Sửa lệnh, đường dẫn hoặc cấu hình ứng dụng theo log. |
| `curl` bị từ chối kết nối | Trạng thái container và `podman port web-demo`. | Kiểm tra đúng host/VM, cổng publish và địa chỉ listen trong container. |
| HTTP 403 hoặc lỗi đọc file | Quyền 0755/0644, đường dẫn source, mounts trong `inspect`. | Chỉ cấp quyền cần cho thư mục lab; không đổi quyền toàn bộ home. |
| Rootless lỗi ánh xạ hoặc `operation not permitted` | Subordinate IDs, phiên đăng nhập, thông báo AppArmor/kernel. | Nhờ quản trị viên kiểm tra cấu hình được hỗ trợ, không vô hiệu hóa bảo vệ host. |
| Không áp dụng được giới hạn | Cgroup version, controller và delegation trong `podman info`. | Sửa môi trường thực hành trước khi tiếp tục. |
| Ứng dụng bị kết thúc khi tải tăng | Log, trạng thái thoát, memory limit và thống kê. | Kiểm tra bằng chứng OOM; không kết luận chỉ từ exit code 137. |

Thứ tự hữu ích là **image → trạng thái container → log → cấu hình → mạng → quyền dữ liệu → tài nguyên**. Đây là cách suy luận cho bài thực hành: mỗi kết quả loại bỏ một nhóm nguyên nhân, thay vì chạy lại liên tục với quyền lớn hơn.

Không dùng chế độ privileged, chia sẻ namespace host hoặc gắn socket điều khiển engine để xử lý các lỗi của ví dụ này. Rootless vẫn có thể đọc dữ liệu mà tài khoản host được phép truy cập nếu bạn mount dữ liệu đó vào. Chọn đúng phạm vi mount quan trọng không kém việc chọn engine.

## 8. Tự đối chiếu sau bài thực hành

Trước khi kết thúc, hãy tự trả lời:

1. Trong `127.0.0.1:8080:8080`, phần nào thuộc host, phần nào thuộc container?
2. Vì sao `podman ps` không thấy container chưa đủ để kết luận container đã bị xóa?
3. Vì sao xóa `web-demo` không xóa trang HTML ở host?
4. Rootless và UID khác 0 trong container có thay thế cho nhau không?

**Đáp án ngắn:**

1. `127.0.0.1` và cổng 8080 đầu là địa chỉ/cổng host; 8080 cuối là cổng container.
2. `ps` mặc định chỉ liệt kê container đang chạy; cần xem thêm `ps -a`.
3. Trang nằm trong bind mount, không nằm trong writable layer bị xóa.
4. Không. Một cơ chế giảm quyền đối với host; cơ chế kia chọn danh tính của ứng dụng bên trong container.

Bạn hoàn thành bài khi đã xác minh được HTML qua loopback, UID ứng dụng, trạng thái/log, cấu hình giới hạn và dọn đúng container đã tạo. ID container được in ra hoặc trạng thái `running` riêng lẻ chưa chứng minh ứng dụng hoạt động đúng.

Để chuyển từ lab sang vận hành máy chủ, còn cần quản lý khởi động bằng service phù hợp, health check, cập nhật image, bảo vệ bí mật và backup. Không mặc định lệnh chạy nền `-d` sẽ làm ứng dụng tự hoạt động lại sau khi Ubuntu khởi động.

