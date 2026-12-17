# Quản lý image, volume, network và nhật ký container

## Mục tiêu và phạm vi

Trong chương **Ảo hóa và container** của module **OPERATING_SYSTEM_LINUX**, bài này tập trung vào công việc vận hành trên một máy Ubuntu: biết container dùng phần mềm nào, dữ liệu nằm đâu, ai có thể kết nối và tìm bằng chứng lỗi ở đâu.

Sau bài học, bạn có thể:

- Nhận diện image theo tag và digest, kiểm kê trước khi xóa.
- Chọn chỗ lưu dữ liệu phù hợp và giữ dữ liệu khi thay container.
- Sử dụng bridge network riêng, phân giải tên container và giới hạn cổng công bố.
- Đọc nhật ký theo thời gian, cấu hình xoay vòng và phân biệt lỗi ứng dụng với lỗi Docker daemon.
- Dọn đúng tài nguyên thực hành mà không dùng lệnh xóa hàng loạt.

Bài dùng **Docker Engine trên Ubuntu** làm công cụ minh họa. Đây không phải hướng dẫn cài Docker, triển khai Kubernetes hay thay đổi cấu hình mạng Netplan của máy chủ. BusyBox trong phần thực hành là bộ công cụ nhỏ chạy trong container; máy chủ thực hành vẫn là Ubuntu.

## 1. Bốn loại tài nguyên phải quản lý riêng

Một dịch vụ container có ít nhất bốn phần liên quan:

| Thành phần | Vai trò trong vận hành | Câu hỏi cần trả lời |
| --- | --- | --- |
| Image | Đóng gói chương trình và môi trường chạy | Container được tạo từ nội dung nào? |
| Volume hoặc mount | Cung cấp dữ liệu và cấu hình bên ngoài image | Xóa container có làm mất dữ liệu không? |
| Network | Kết nối container, máy chủ và các dịch vụ khác | Dịch vụ nào được phép nói chuyện với nhau? |
| Nhật ký | Ghi nhận đầu ra và lỗi trong quá trình chạy | Điều gì đã xảy ra, vào lúc nào? |

Image có các lớp chỉ đọc được dùng chung. Container có lớp ghi riêng ở phía trên; thay đổi tại đây không làm image gốc thay đổi. Dừng rồi khởi động **cùng container** vẫn giữ lớp ghi đó, nhưng xóa container sẽ loại bỏ nó. Vì vậy, không đặt dữ liệu cần giữ lâu dài chỉ trong lớp ghi. [Docker: image layers](https://docs.docker.com/learn/content/how-image-layers-and-the-build-cache-work/), [Docker: storage drivers](https://docs.docker.com/engine/storage/drivers/).

Sơ đồ cho tình huống thực hành trong bài:

```text
Image BusyBox theo digest
          |
          v
linux-ops-web ---- đọc /site ---- volume linux-ops-data
          |
          +---- network linux-ops-net ---- container kiểm tra
          |
          +---- stdout/stderr ---- logging driver local
          |
          +---- host 127.0.0.1:18080 -> container :8080
```

## 2. Image: quản lý danh tính trước khi quản lý dung lượng

### 2.1. Repository, tag và digest

Tên image thường có dạng `registry/namespace/repository:tag`. Nếu bỏ registry, Docker mặc định dùng Docker Hub; namespace mặc định của Docker Official Images là `library`. Tag là tên tham chiếu, không phải một bản sao độc lập của toàn bộ lớp dữ liệu. Lệnh `docker image tag` tạo thêm tham chiếu tới image đang có. [Docker: image tag](https://docs.docker.com/reference/cli/docker/image/tag/).

Một tag, kể cả tag có số phiên bản, có thể được nhà phát hành trỏ sang nội dung khác. Digest xác định nội dung cụ thể được registry công bố. Cách làm có thể tái hiện tốt hơn là kéo một tag đã chọn, ghi lại digest rồi dùng digest ấy khi tạo container. Digest không bảo đảm image không có lỗ hổng và không thay thế việc cập nhật có kiểm soát. Kéo image mới cũng không tự nâng cấp container đang chạy. [Docker: image pull](https://docs.docker.com/reference/cli/docker/image/pull/).

### 2.2. Kiểm kê và kiểm tra

Các lệnh sẽ dùng trong bài:

| Lệnh | Điều cần đọc |
| --- | --- |
| `docker image ls --digests` | Repository, tag, digest và image ID đang có cục bộ |
| `docker image inspect IMAGE` | Kiến trúc, hệ điều hành, cấu hình và `RepoDigests` |
| `docker system df -v` | Dung lượng dùng chung, dung lượng riêng và tài nguyên tham chiếu |

Không cộng các cột `SIZE` của mọi image để suy ra chính xác dung lượng có thể thu hồi: các image có thể dùng chung lớp. Image ID và repository digest phục vụ các đối tượng nhận diện khác nhau; không yêu cầu hai giá trị phải giống nhau. [Docker: image ls](https://docs.docker.com/reference/cli/docker/image/ls/), [image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/), [system df](https://docs.docker.com/reference/cli/docker/system/df/).

Để cập nhật dịch vụ, cần tạo container mới với image đã chọn và cấu hình mount, network, logging tương ứng. Giữ lại thông tin image cũ giúp quay lui phần mềm; quay lui dữ liệu còn phụ thuộc phiên bản và định dạng dữ liệu của ứng dụng.

## 3. Volume và mount: vòng đời dữ liệu khác vòng đời container

### 3.1. Chọn cách lưu theo nhu cầu

| Cách lưu | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Lớp ghi của container | Gắn với container cụ thể | Dữ liệu có thể tạo lại, không cần giữ khi thay container |
| Named volume | Docker quản lý, có tên để gắn lại | Dữ liệu ứng dụng cần tồn tại độc lập với container |
| Bind mount | Gắn một đường dẫn cụ thể trên máy chạy daemon | Cấu hình hoặc dữ liệu cần quản lý trực tiếp từ máy chủ |
| tmpfs | Mount tạm trong bộ nhớ, không dùng làm dữ liệu bền vững | Tệp tạm ngắn hạn |

Volume không tự biến thành bản sao lưu, lưu trữ dùng chung nhiều máy hay cơ chế dự phòng. Volume với driver `local` thông thường vẫn phụ thuộc dữ liệu trên máy chủ đó. [Docker: storage](https://docs.docker.com/engine/storage/).

Với tmpfs, dữ liệu có thể bị ghi ra swap tùy cấu hình hệ thống. Vì vậy không suy luận rằng “trong RAM” luôn đồng nghĩa “không bao giờ chạm đĩa”. [Docker: tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/).

### 3.2. Hai hành vi mount dễ gây nhầm

- Mount lên một đường dẫn sẽ che nội dung sẵn có tại đường dẫn đó trong container. Nội dung bên dưới không nhất thiết đã bị xóa.
- Nếu gắn **volume rỗng** vào một thư mục có dữ liệu trong image, Docker mặc định có thể chép dữ liệu sẵn có vào volume. Tùy chọn `volume-nocopy` của `--mount` ngăn việc chép khởi tạo này.

Named volume không tự biến mất chỉ vì container sử dụng nó đã bị xóa. Anonymous volume có tên do Docker sinh và cần được quản lý vòng đời cẩn thận, đặc biệt khi dùng `--rm`. [Docker: volumes](https://docs.docker.com/engine/storage/volumes/).

Bind mount mặc định cho phép ghi, nên ứng dụng có thể sửa dữ liệu ở đường dẫn máy chủ được gắn vào. Chỉ cấp `readonly` nếu ứng dụng chỉ cần đọc. Với bind mount, `--mount` thường báo lỗi nếu đường dẫn nguồn chưa tồn tại, còn cú pháp `-v` có thể tạo thư mục nguồn, khiến lỗi gõ đường dẫn khó nhận ra hơn. Đường dẫn nguồn thuộc **máy chạy daemon**, không nhất thiết là máy đang gõ Docker CLI. [Docker: bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

### 3.3. Quyền truy cập và sao lưu

Quyền Linux vẫn áp dụng trong mount. Khi gặp `Permission denied`, kiểm tra UID/GID của tiến trình, chủ sở hữu và quyền thư mục, cùng trạng thái chỉ đọc. Không sửa bằng `chmod 777` hoặc cấp toàn quyền cho container.

Một quy trình sao lưu nên xác định:

1. Dữ liệu nào là nguồn chính, mount nào đang chứa dữ liệu ấy.
2. Ứng dụng có cần dừng ghi hoặc dùng công cụ dump riêng không.
3. Bản sao được giữ ở nơi khác máy chủ ra sao và ai được đọc.
4. Cách phục hồi vào một volume khác để kiểm tra trước khi thay dữ liệu đang dùng.

Đây là trình tự vận hành đề xuất; với cơ sở dữ liệu đang ghi, một bản chép tệp tùy tiện có thể không nhất quán. `docker image save` lưu image; `docker container export` không bao gồm dữ liệu của volume. Không coi hai lệnh đó là bản sao lưu đầy đủ của ứng dụng. [Docker: image save](https://docs.docker.com/reference/cli/docker/image/save/), [container export](https://docs.docker.com/reference/cli/docker/container/export/).

## 4. Network: phân biệt kết nối nội bộ và cổng công bố

Bridge network do người dùng tạo phù hợp cho các container cần trao đổi trên **cùng một Docker host**. Nó cung cấp phân giải tên container hoặc network alias; không cần ghi cứng IP có thể thay đổi khi tạo lại container. Bridge mặc định không cung cấp cùng cơ chế phân giải tên tự động như user-defined bridge. [Docker: bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/).

Phân biệt hai đường đi:

- Container cùng mạng gọi `linux-ops-web:8080`: dùng tên và cổng của container.
- Chương trình trên máy Ubuntu gọi `127.0.0.1:18080`: dùng địa chỉ và cổng đã công bố trên host.

`localhost` bên trong container là chính container ấy, không phải máy Ubuntu hay một container khác.

Trong cú pháp `-p 127.0.0.1:18080:8080`, cổng host là `18080`, cổng container là `8080`, giao thức mặc định là TCP. Nếu bỏ địa chỉ host, cổng thường được công bố trên mọi địa chỉ host. `EXPOSE` trong image không tự công bố cổng. Docker cũng ghi nhận rằng các bản trước **28.0.0** có trường hợp máy cùng mạng lớp 2 truy cập được cổng công bố vào localhost; bài thực hành yêu cầu Engine từ 28 trở lên. [Docker: port publishing](https://docs.docker.com/engine/network/port-publishing/).

Trên Ubuntu, không lấy một quy tắc UFW làm bằng chứng duy nhất rằng cổng Docker đã bị chặn. Docker tạo các quy tắc mạng riêng và lưu lượng công bố cổng có thể đi qua xử lý trước các quy tắc UFW thông thường. Không tắt firewall hoặc tắt cơ chế tạo quy tắc của Docker để chữa lỗi kết nối. [Docker: packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/).

## 5. Nhật ký: đầu ra ứng dụng, driver và thời gian lưu

### 5.1. Đọc đúng luồng

`docker logs` đọc nhật ký mà Docker thu được từ stdout/stderr của container. Nó không tự tìm mọi tệp log do ứng dụng ghi bên trong filesystem.

Các tùy chọn hữu ích:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `--tail 50` | Chỉ lấy phần cuối, tránh in toàn bộ lịch sử |
| `--since 10m` | Lọc khoảng thời gian gần đây |
| `--timestamps` | Thêm dấu thời gian |
| `--follow` | Theo dõi dòng mới; Ctrl+C thoát trình theo dõi |
| `--until` | Giới hạn mốc cuối khi dựng lại sự cố |

Khi dùng mốc thời gian tuyệt đối, ghi rõ múi giờ, chẳng hạn hậu tố `Z` cho UTC. [Docker: container logs](https://docs.docker.com/reference/cli/docker/container/logs/).

Với driver chuyển nhật ký ra hệ thống ngoài, khả năng đọc lại qua `docker logs` phụ thuộc driver và cấu hình bộ đệm dual logging. Không có đầu ra ở CLI chưa chứng minh ứng dụng không phát sinh sự kiện. [Docker: dual logging](https://docs.docker.com/engine/logging/dual-logging/).

### 5.2. Giới hạn nhật ký ngay khi tạo container

Docker duy trì `json-file` làm driver mặc định vì tính tương thích; mặc định driver này không bật xoay vòng. Driver `local` có xoay vòng và định dạng tối ưu hơn cho lưu cục bộ. Thay mặc định ở daemon chỉ áp dụng cho container được tạo sau đó, không tự chuyển cấu hình của container hiện hữu. [Docker: configure logging drivers](https://docs.docker.com/engine/logging/configure/).

Bài thực hành đặt riêng `--log-driver local`, `max-size=5m` và `max-file=2`. Khi xoay vòng vượt số tệp giữ lại, tệp cũ bị loại bỏ; đây không phải kho lưu nhật ký dài hạn. Không mở, cắt hoặc xóa thủ công tệp log nội bộ do Docker quản lý. [Docker: local logging driver](https://docs.docker.com/engine/logging/drivers/local/).

Ứng dụng không nên ghi mật khẩu, token, cookie hoặc toàn bộ dữ liệu người dùng vào log. Trước khi chia sẻ log hay kết quả inspect để nhờ hỗ trợ, chỉ trích phần cần thiết và che thông tin nhạy cảm.

## 6. Một bài thực hành xuyên suốt: trang chào chỉ dùng cục bộ

### 6.1. Điều kiện, giới hạn và kiểm tra trước

Thực hiện trên VM Ubuntu dành riêng cho học tập, có Docker Engine **28+**, Bash và `curl` đã được chuẩn bị. Dùng một terminal Bash xuyên suốt để giữ biến `IMAGE` và hàm `start_web`. Các lệnh bên dưới là hướng dẫn thực hành, không phải kết quả đã chạy sẵn.

Tài khoản phải được quản trị viên cho phép quản lý Docker. Nhóm `docker` trên cấu hình daemon thông thường có quyền tương đương root; không tự thêm tài khoản vào nhóm hoặc nới quyền socket để vượt lỗi quyền truy cập. [Docker: Linux post-installation](https://docs.docker.com/engine/install/linux-postinstall/).

```bash
docker version
docker context show
docker context inspect
docker info --format 'name={{.Name}} logging={{.LoggingDriver}}'
printf 'DOCKER_HOST=%s\n' "${DOCKER_HOST-}"
```

Đối chiếu endpoint và biến môi trường để chắc chắn đang làm với Docker **cục bộ của VM thực hành**, không phải production hay một daemon từ xa. `DOCKER_CONTEXT` và `DOCKER_HOST` có thể ảnh hưởng đích kết nối. Dừng nếu không xác định được đích. [Docker: contexts](https://docs.docker.com/engine/manage-resources/contexts/), [Docker CLI environment variables](https://docs.docker.com/reference/cli/docker/).

Kiểm tra ba tên trước khi tạo:

```bash
docker container inspect linux-ops-web
docker volume inspect linux-ops-data
docker network inspect linux-ops-net
```

**Ở lần chạy mới, cả ba lệnh phải báo không tìm thấy đối tượng tương ứng.** Đây là lỗi dự kiến của bước kiểm tra tên. Nếu có đối tượng tồn tại, dừng để xác minh chủ sở hữu; không xóa hoặc ghi dữ liệu đè lên nó. Nếu báo không kết nối được daemon hoặc lỗi quyền, đó không phải kết quả “tên còn trống”.

Không dùng `--privileged`, host network, mount Docker socket, hoặc gắn thư mục hệ thống của host vào bài này. Các hạn chế quyền trong bài được chọn theo nhu cầu thực tế của tiến trình. [Docker: running containers](https://docs.docker.com/engine/containers/run/).

### 6.2. Kéo image và chốt digest của lần thực hành

```bash
docker pull docker.io/library/busybox:1.37.0-musl

IMAGE="$(docker image inspect docker.io/library/busybox:1.37.0-musl \
  --format '{{index .RepoDigests 0}}')"
printf 'IMAGE=%s\n' "$IMAGE"

docker image ls --digests busybox
docker image inspect "$IMAGE" \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}'
```

Chỉ tiếp tục khi pull thành công và `IMAGE` chứa tham chiếu dạng repository kèm `@sha256:`. Nếu không có digest, không tự bịa hoặc lấy digest từ ví dụ khác. Các bước còn lại dùng chính tham chiếu này.

Tag được chọn thuộc danh mục Docker Official Images của BusyBox; đây là phiên bản dùng cho bài, không phải tuyên bố “mới nhất”. BusyBox cung cấp applet `httpd`; `-f` giữ nó ở foreground, `-p` chọn cổng và `-h` chọn thư mục phục vụ. [Docker Official Images: BusyBox](https://github.com/docker-library/official-images/blob/master/library/busybox), [BusyBox: command reference](https://www.busybox.net/downloads/BusyBox.html).

### 6.3. Tạo network, volume và dữ liệu giả

```bash
docker network create --driver bridge \
  --label learning.lab=linux-ops linux-ops-net

docker volume create \
  --label learning.lab=linux-ops linux-ops-data

docker volume inspect linux-ops-data \
  --format 'name={{.Name}} driver={{.Driver}} labels={{json .Labels}}'
```

Nhãn giúp nhận diện tài nguyên của bài. Kiểm tra driver và nhãn thay vì sửa trực tiếp đường dẫn `Mountpoint` trong khu vực lưu trữ nội bộ Docker. [Docker: volume create](https://docs.docker.com/reference/cli/docker/volume/create/), [volume inspect](https://docs.docker.com/reference/cli/docker/volume/inspect/).

Container khởi tạo sau chỉ ghi một trang giả vào volume vừa tạo:

```bash
docker run --rm --network none \
  --label learning.lab=linux-ops \
  --user 0:0 --read-only --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --memory 32m --pids-limit 32 \
  --mount type=volume,src=linux-ops-data,dst=/site \
  "$IMAGE" sh -c \
  'umask 022; printf "%s\n" "Xin chao tu volume Linux" > /site/index.html'
```

UID 0 chỉ được dùng cho tác vụ khởi tạo ngắn vì volume mới thuộc root. Nó không có network, không có capability bổ sung, root filesystem chỉ đọc và chỉ có mount dữ liệu dành riêng cho bài để ghi. Tệp được tạo với quyền cho phép dịch vụ không đặc quyền đọc. Dịch vụ web bên dưới không chạy với UID 0.

Nếu có lỗi, dừng ở đây. Không tiếp tục bằng cách bỏ các tùy chọn bảo vệ. `--read-only` khóa root filesystem nhưng không tự làm các volume thành chỉ đọc; quyền ghi mount phải được đặt riêng. [Docker: container run](https://docs.docker.com/reference/cli/docker/container/run/).

### 6.4. Chạy dịch vụ với quyền tối thiểu

Định nghĩa hàm để có thể tạo lại **cùng cấu hình** trong bước kiểm tra độ bền dữ liệu:

```bash
start_web() {
  docker run -d --name linux-ops-web \
    --label learning.lab=linux-ops \
    --network linux-ops-net \
    --user 65534:65534 \
    --read-only --cap-drop ALL \
    --security-opt no-new-privileges=true \
    --memory 64m --cpus 0.5 --pids-limit 64 \
    --mount type=volume,src=linux-ops-data,dst=/site,readonly \
    --publish 127.0.0.1:18080:8080 \
    --log-driver local --log-opt max-size=5m --log-opt max-file=2 \
    "$IMAGE" sh -c \
    'printf "%s\n" "lab: starting httpd on 8080"; exec httpd -f -p 8080 -h /site'
}
start_web
```

Cổng 8080 trong container không cần quyền bind cổng thấp. Web chỉ đọc volume; giới hạn CPU, bộ nhớ và số tiến trình đặt phạm vi cho bài nhỏ. Nếu Engine báo không hỗ trợ giới hạn tài nguyên, kiểm tra lại VM/cgroup đã được chuẩn bị thay vì lặng lẽ bỏ giới hạn trên máy dùng chung. [Docker: resource constraints](https://docs.docker.com/engine/containers/resource_constraints/).

Dòng `lab: starting...` chỉ chứng minh shell đã ghi ra stdout, chưa chứng minh HTTP đã sẵn sàng. Lệnh kiểm tra thực tế ở bước sau mới xác minh đường phục vụ.

### 6.5. Kiểm tra hai đường kết nối

Từ máy Ubuntu:

```bash
docker ps -a --filter label=learning.lab=linux-ops
docker port linux-ops-web
curl --fail --silent --show-error http://127.0.0.1:18080/
```

Kết quả mong đợi của `curl`:

```text
Xin chao tu volume Linux
```

`docker port` phải cho thấy cổng `8080/tcp` được ánh xạ tới `127.0.0.1:18080`. Nếu dịch vụ vừa được tạo chưa kịp nhận kết nối, kiểm tra trạng thái/log rồi thử lại; không thay địa chỉ công bố sang mọi interface.

Từ container kiểm tra trên cùng bridge:

```bash
docker run --rm --network linux-ops-net \
  --label learning.lab=linux-ops \
  --user 65534:65534 --read-only --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --memory 32m --pids-limit 32 \
  "$IMAGE" wget -qO- http://linux-ops-web:8080/

docker network inspect linux-ops-net --format '{{json .Containers}}'
```

Nội dung phải giống lần gọi trên host. Lệnh này kiểm tra phân giải tên và đường kết nối nội bộ. Container kiểm tra không dùng `127.0.0.1:18080` vì địa chỉ đó bên trong nó không trỏ tới host. Network này không phải phép cho các máy bên ngoài truy cập dịch vụ.

### 6.6. Đối chiếu mount và cấu hình nhật ký

```bash
docker container inspect linux-ops-web --format '{{json .Mounts}}'
docker container inspect linux-ops-web \
  --format '{{json .HostConfig.LogConfig}}'
docker container inspect linux-ops-web \
  --format '{{json .NetworkSettings.Networks}}'

docker logs --tail 20 --timestamps linux-ops-web
docker logs --since 10m --tail 50 --timestamps linux-ops-web
```

Tự đối chiếu:

- Mount có `Name` là `linux-ops-data`, `Destination` là `/site` và `RW` là `false`.
- Logging có `Type` là `local`, cùng giới hạn đã truyền khi tạo.
- Container thuộc `linux-ops-net`.
- Nhật ký có dòng khởi động đã chủ động ghi ở bước trước.

Các mẫu `--format` chỉ lấy trường cần thiết thay vì in toàn bộ cấu hình có thể chứa biến môi trường nhạy cảm. [Docker: inspect](https://docs.docker.com/reference/cli/docker/inspect/).

Bài không cấu hình access log HTTP đầy đủ, nên không yêu cầu mỗi lần `curl` đều sinh thêm một dòng. Nếu chạy `docker logs --follow`, Ctrl+C chỉ kết thúc việc theo dõi ở terminal; để dừng dịch vụ phải dùng lệnh dừng container.

### 6.7. Xóa container nhưng giữ dữ liệu

Trước khi xóa container, đọc và ghi lại những dòng log cần cho việc học. Sau đó:

```bash
docker stop linux-ops-web
docker rm linux-ops-web
docker volume inspect linux-ops-data

start_web
curl --fail --silent --show-error http://127.0.0.1:18080/
docker logs --tail 20 --timestamps linux-ops-web
```

Trang vẫn phải có nội dung cũ vì dữ liệu nằm trong named volume được gắn lại. Lần gọi `start_web` tạo **container mới**, không phải khởi động lại container cũ. Log nhìn thấy lúc này thuộc container mới; đừng dựa vào tên giống nhau để cho rằng lịch sử log cũ vẫn còn.

Nếu HTTP chưa sẵn sàng ngay, đối chiếu trạng thái và log rồi gọi lại `curl`. Không chạy lại bước khởi tạo dữ liệu để che một lỗi mount.

### 6.8. Thu dọn đúng tài nguyên của bài

Chỉ thực hiện sau khi đã xác nhận đây là tài nguyên bạn vừa tạo. **Lệnh xóa volume bên dưới hủy vĩnh viễn trang dữ liệu giả của bài.** Nếu muốn giữ dữ liệu để học tiếp, dừng trước lệnh đó.

```bash
docker stop linux-ops-web
docker rm linux-ops-web

docker volume inspect linux-ops-data --format '{{json .Labels}}'
docker volume rm linux-ops-data

docker network inspect linux-ops-net --format '{{json .Containers}}'
docker network rm linux-ops-net

docker system df -v
```

Network phải hết container gắn vào trước khi xóa. Không dùng force để vượt thông báo còn tài nguyên sử dụng.

Image được giữ lại mặc định. Nếu chỉ dùng riêng cho bài, có thể xem xét xóa **đúng tag** sau khi kiểm kê; `docker image rm` xóa tham chiếu/image cục bộ, không xóa image trên registry. Bỏ một tag có thể chưa giải phóng lớp còn được image khác tham chiếu. [Docker: image rm](https://docs.docker.com/reference/cli/docker/image/rm/).

## 7. Chẩn đoán theo bằng chứng

Áp dụng thứ tự **trạng thái → cấu hình → đường kết nối → nhật ký**, không bắt đầu bằng khởi động lại hoặc xóa dữ liệu.

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý an toàn |
| --- | --- | --- |
| Pull thất bại | Registry, tên/tag, mạng ra ngoài, thông báo xác thực | Phân biệt “không có tag” với lỗi kết nối/quyền; không chọn image nguồn lạ |
| Container thoát ngay | `docker ps -a`, trạng thái và log khởi động | Sửa lệnh/cấu hình dựa trên lỗi cụ thể |
| Tệp mất sau khi tạo lại | Mount name, destination và nội dung volume | Tìm đúng volume cũ; không khởi tạo đè |
| Không đọc được tệp | `RW`, UID/GID, quyền thư mục và tệp | Cấp đúng quyền cần thiết, không nới toàn bộ hệ thống |
| Nội bộ gọi được, host không gọi được | `docker port`, địa chỉ host và xung đột cổng | Kiểm tra mapping; không mở mọi interface chỉ để thử |
| Host gọi được, container khác không gọi được | Network membership, tên, cổng container | Dùng tên trên cùng user-defined bridge |
| Log trống | Driver, khoảng thời gian, stdout/stderr của ứng dụng | Kiểm tra nơi ứng dụng thực sự ghi log |

Với container của bài, có thể đọc trạng thái cụ thể:

```bash
docker container inspect linux-ops-web \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}'
```

`OOMKilled` giúp đối chiếu khả năng tiến trình bị kết thúc vì thiếu bộ nhớ. Exit code 137 một mình không đủ kết luận OOM vì tiến trình cũng có thể bị SIGKILL vì lý do khác. [Docker Engine API: ContainerState](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/ContainerState/).

Nếu vấn đề ở daemon, trên Ubuntu dùng dịch vụ systemd thông thường, quản trị viên được phép có thể đọc:

```bash
sudo journalctl -u docker.service --since "10 minutes ago" --no-pager
```

Đây là log **daemon**, không thay thế log ứng dụng. Tên unit và vị trí log có thể khác nếu cài đặt/đóng gói khác; không tự coi mọi bản cài APT, Snap, rootless và Docker Desktop có cùng vị trí lưu. [Docker: daemon logs](https://docs.docker.com/engine/daemon/logs/).

## 8. Dọn dung lượng mà không xóa nhầm dữ liệu

Trước hết đo bằng `docker system df -v`, xác định tài nguyên thuộc ứng dụng nào, đang được container nào tham chiếu và có cần giữ để phục hồi không.

Nhóm lệnh `prune` có phạm vi rộng:

- Image prune mặc định tập trung vào image dangling; thêm `-a` mở rộng tới image không được container tham chiếu.
- Container prune có thể xóa container đã dừng nhưng vẫn còn cần để điều tra.
- Volume prune trên Engine hiện hành mặc định nhắm volume anonymous không dùng; `--all` mở rộng cả named volume không dùng.
- “Không dùng” chỉ nói về tham chiếu kỹ thuật, không nói dữ liệu hết giá trị.

Vì vậy, bài này chọn xóa đích danh tài nguyên. Không dùng `docker system prune -a --volumes` như một bước chữa đầy đĩa mặc định. Kiểm tra `--help` đúng phiên bản trước mọi thao tác dọn hàng loạt. [Docker: prune unused objects](https://docs.docker.com/engine/manage-resources/pruning/).

Nếu dung lượng chủ yếu đến từ log hoặc dữ liệu đang hoạt động, xóa image có thể không giải quyết nguyên nhân. Cần điều chỉnh chính sách lưu, mức log hoặc khả năng chứa dữ liệu thay vì xóa tùy tiện trong thư mục nội bộ Docker.

## 9. Câu hỏi tự kiểm tra

1. Vì sao dừng container không tương đương xóa container đối với lớp ghi?
2. Tại sao ghi lại tag chưa đủ để tái hiện đúng nội dung image?
3. Trong bài, tại sao tiến trình web không cần quyền ghi volume?
4. Container kiểm tra nên gọi `linux-ops-web:8080` hay `127.0.0.1:18080`?
5. Vì sao có dòng “starting httpd” chưa chứng minh HTTP hoạt động?
6. Sau khi xóa và tạo lại container cùng tên, những gì trong bài phải còn, và những gì không nên trông đợi còn?
7. Volume không còn được container tham chiếu có đương nhiên được phép xóa không?

### Gợi ý đối chiếu

1. Dừng giữ đối tượng container và lớp ghi; xóa loại bỏ lớp ghi đó.
2. Tag có thể được trỏ lại; digest chốt nội dung cần dùng.
3. Nó chỉ phục vụ tệp đã khởi tạo; mount chỉ đọc giảm tác động nếu dịch vụ lỗi.
4. Dùng tên container và cổng 8080 trên cùng network; localhost thuộc chính container kiểm tra.
5. Dòng ấy được ghi trước khi tiến trình HTTP chạy; cần gửi yêu cầu và kiểm tra phản hồi.
6. Volume và nội dung trang còn nếu chưa bị xóa; container, lớp ghi và lịch sử log cũ không được suy ra từ việc dùng lại tên.
7. Không. Cần đối chiếu chủ sở hữu, nhu cầu giữ dữ liệu và khả năng phục hồi.

## Kết luận

Vận hành container trên Linux cần quản lý riêng **phần mềm, dữ liệu, kết nối và bằng chứng hoạt động**. Chốt image theo nội dung, gắn dữ liệu ngoài lớp ghi, giới hạn đường truy cập, xoay vòng nhật ký và xóa theo tên cụ thể là nền tảng để thay container mà vẫn kiểm soát được hệ thống.
