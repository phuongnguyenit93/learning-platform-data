# Cài Datadog Agent bằng Docker

Datadog Agent có thể chạy trong một container để thu thập dữ liệu của host Docker và các container trên host đó. Image chạy được mới là bước đầu: Agent còn cần nhìn đúng Docker daemon, đọc thông tin hệ điều hành, nhận diện host và gửi dữ liệu tới đúng Datadog site.

Bài này thực hành trên một máy Linux chạy Docker Engine theo cấu hình thông thường, với quyền sử dụng Docker đã được cấp. Ta cài một Agent cho host, xác minh dữ liệu hạ tầng rồi mới xem cách mở rộng sang logs, APM và custom metrics. Những ví dụ lệnh Bash không được áp dụng nguyên xi cho Windows containers, rootless Docker hoặc mọi cấu hình Docker Desktop.

## 1. Mô hình triển khai cần hiểu trước

Một mô hình cơ bản:

```mermaid
flowchart LR
    H[Linux host: proc và cgroup] --> A[Datadog Agent container]
    D[Docker daemon và metadata container] --> A
    C[Container ứng dụng] --> D
    A -->|Kết nối outbound| S[Datadog site của tổ chức]
```

Agent không cần nằm trong image của từng ứng dụng để đọc dữ liệu container của host. Cách thông thường là một Agent trên mỗi Docker host, có quyền truy cập các nguồn cần thiết. Một máy chạy mười container không có nghĩa phải khởi động mười Agent giống nhau.

Nếu đã có Agent cài trực tiếp trên host, kiểm tra cấu hình hiện hữu trước khi bổ sung container Agent. Hai bộ thu cùng thực hiện một vai trò có thể tạo dữ liệu trùng hoặc làm việc nhận diện host khó giải thích. Chọn một phương án triển khai rõ và xác minh độ phủ sau thay đổi.

Phạm vi của bài:

| Thành phần | Kỳ vọng ban đầu |
| --- | --- |
| Host metrics | Có dữ liệu hệ thống phù hợp với môi trường và check đang chạy |
| Container visibility | Agent tiếp cận đúng Docker daemon trên host |
| Logs ứng dụng | Chưa bật trong cấu hình cơ sở |
| Application traces | Chưa bật trong cấu hình cơ sở |
| DogStatsD từ container khác | Chưa cấu hình đường gửi trong cấu hình cơ sở |
| Integrations như Redis, NGINX | Cần cấu hình/discovery phù hợp riêng |

Không gọi cài đặt hoàn thành cho một nhu cầu APM chỉ vì CPU host đã xuất hiện. Tiêu chí hoàn thành phải tương ứng tín hiệu bạn muốn dùng.

## 2. Xác định đúng môi trường và Docker context

Lệnh `docker` là client; daemon có thể ở máy khác hoặc trong một VM. Kiểm tra trước:

```bash
docker context show
docker version
docker info --format 'Name={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

Đọc kết quả để xác nhận:

- Đang tác động đúng host lab.
- Docker daemon hoạt động và client có quyền kết nối.
- OS/architecture phù hợp image cùng tùy chọn dự định dùng.
- Chưa có Agent thực hiện cùng vai trò hoặc container trùng tên `dd-agent`.

Docker context và các biến như `DOCKER_HOST`/`DOCKER_CONTEXT` có thể thay đổi daemon đích. Kiểm tra context hiện hành trước những lệnh tạo, dừng hoặc xóa container. [Tài liệu Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/).

Bind mount lấy nguồn trên máy chạy daemon, không phải tùy ý trên máy đang gõ lệnh. Nếu client nối một Linux server từ laptop, `/proc` và Docker socket trong lệnh mount thuộc server đó. Với Docker Desktop, cần hiểu daemon Linux thường chạy trong VM; dữ liệu nhìn thấy không mặc nhiên là tài nguyên hệ điều hành vật lý của laptop. [Tài liệu Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

Nếu cần một lab có kết quả dễ đối chiếu, dùng VM Linux riêng với Docker Engine và ghi lại tên máy. Sau khi hoàn thành luồng này mới điều chỉnh cho môi trường khác.

## 3. Chuẩn bị API key, site và tag

Agent cần API key của tổ chức Datadog và site đúng. API key dùng cho đường gửi dữ liệu; không đặt application key vào biến này chỉ vì nó cũng là một loại key trong tài khoản.

Tạo tệp `datadog-agent.env` trong thư mục lab được kiểm soát, bằng editor hoặc cơ chế cấp secret của môi trường. Nội dung minh họa:

```dotenv
DD_API_KEY=REPLACE_WITH_DATADOG_API_KEY
DD_SITE=datadoghq.com
DD_ENV=lab
DD_TAGS=team:platform purpose:docker-agent-lab
DD_APM_ENABLED=false
DD_LOGS_ENABLED=false
DD_PROCESS_CONFIG_PROCESS_COLLECTION_ENABLED=false
```

Thay placeholder và site bằng giá trị thật của tổ chức. `datadoghq.com` chỉ là ví dụ; không suy ra site từ vị trí địa lý của máy. `DD_TAGS` dùng các tag phân tách bằng khoảng trắng trong giá trị của biến, không phải một danh sách YAML.

Trên Linux, giới hạn quyền tệp theo tài khoản vận hành, ví dụ:

```bash
chmod 600 datadog-agent.env
```

Tệp này vẫn chứa secret dạng văn bản. Giữ ngoài Git, bản chụp màn hình, tài liệu chia sẻ và output chẩn đoán công khai. `--env-file` giúp không phải gõ key trực tiếp trong câu lệnh; nó không biến biến môi trường container thành một secret mà người có quyền Docker không thể đọc.

Docker hỗ trợ truyền biến qua env file; Compose có cơ chế `env_file` tương ứng. Một tệp `.env` dùng cho nội suy Compose không tự có nghĩa mọi biến đã được truyền vào container. [Tài liệu Docker về environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).

Trong bài, ta chủ động tắt các tính năng chưa cần ở luồng cơ sở để kết quả dễ giải thích. Bật chúng sau theo mục tiêu cùng bước xác minh riêng.

## 4. Chọn image và quản lý phiên bản

Image trong ví dụ là:

```text
registry.datadoghq.com/agent:7
```

Đây là tham chiếu major version dùng cho luồng học. Tag có thể trỏ tới bản image mới theo thời gian. Với một triển khai cần tái lập, chọn tag phiên bản cụ thể hoặc digest đã được nhóm kiểm tra và lưu trong cấu hình quản lý.

Docker cho phép tham chiếu image bằng tag hoặc digest. Một container đang chạy không tự đổi image chỉ vì registry có bản mới mang cùng tag. [Tài liệu Docker về chạy container và image reference](https://docs.docker.com/engine/containers/run/).

Tải image cho lab:

```bash
docker pull registry.datadoghq.com/agent:7
```

Nếu pull lỗi, xử lý đường tới registry, authentication nếu có, proxy của Docker daemon và tương thích architecture. Đây là một đường mạng khác với Agent gửi telemetry tới Datadog sau khi container đã chạy.

Sau pull, có thể ghi lại digest của image local:

```bash
docker image inspect registry.datadoghq.com/agent:7 \
  --format '{{json .RepoDigests}}'
```

Không ghi “đã chạy bản mới” nếu chưa kiểm tra image/version thực sự của container đang vận hành. Tag trong một file cấu hình và binary đang chạy là hai thứ cần đối chiếu khi điều tra nâng cấp.

## 5. Chạy Agent container trên Linux

Với Docker Engine Linux trong phạm vi đã nêu, dùng lệnh sau từ thư mục chứa env file:

```bash
docker run -d \
  --name dd-agent \
  --restart unless-stopped \
  --cgroupns host \
  --pid host \
  --env-file ./datadog-agent.env \
  --mount type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock,readonly \
  --mount type=bind,src=/proc,dst=/host/proc,readonly \
  --mount type=bind,src=/sys/fs/cgroup,dst=/host/sys/fs/cgroup,readonly \
  registry.datadoghq.com/agent:7
```

Các nguồn mount và host namespaces ở đây bám theo luồng Linux Docker Agent hiện hành của Datadog. Hướng dẫn cài đặt trong ứng dụng cũng có thể tạo lệnh theo site và tính năng bạn chọn. [Tài liệu Docker Agent](https://docs.datadoghq.com/containers/docker/).

Lệnh trả container ID chỉ chứng minh Docker đã tạo và khởi động container theo yêu cầu ban đầu. Tiếp tục đọc logs, Agent status và dữ liệu ở backend trước khi đánh dấu cài đặt đạt yêu cầu.

Mẫu dùng `--mount` để một đường dẫn nguồn không tồn tại báo lỗi rõ thay vì vô tình tạo một thư mục không đúng loại. Nếu Docker socket nằm ở vị trí khác, phải xác minh daemon và cơ chế được hỗ trợ rồi sửa nguồn mount phù hợp; không tạo một thư mục mang tên `docker.sock` để cho lệnh hết lỗi.

Không thêm `--privileged`, mount toàn bộ filesystem hoặc mở port chỉ để thử sửa một lỗi chưa được chẩn đoán. Cấu hình cần xuất phát từ tính năng và môi trường cụ thể.

## 6. Từng tùy chọn đang làm gì?

| Tùy chọn | Vai trò | Điểm cần kiểm tra |
| --- | --- | --- |
| `--name dd-agent` | Tạo tên ổn định cho thao tác quản lý trong lab | Tên chưa được dùng bởi container khác |
| `--restart unless-stopped` | Cho phép Docker khởi động lại theo restart policy | Đây là policy của container, không phải kiểm tra dữ liệu đã gửi thành công |
| `--cgroupns host` | Dùng cgroup namespace của host trong mô hình Linux này | Engine và môi trường hỗ trợ tùy chọn |
| `--pid host` | Chia sẻ PID namespace của host | Hiểu phạm vi quan sát tiến trình được cấp |
| Docker socket | Agent truy cập runtime API để nhận diện container | Đúng socket, đủ quyền, đúng daemon |
| `/proc` → `/host/proc` | Cung cấp dữ liệu proc của host | Đúng nguồn host, đúng đường đích Agent dùng |
| cgroup → `/host/sys/fs/cgroup` | Cung cấp thông tin tài nguyên/cgroup của host | Layout và quyền phù hợp môi trường |
| Env file | Truyền cấu hình cùng API key | Giá trị đã thay, site đúng, không có nội suy sai |

Docker mô tả `unless-stopped` là policy có giữ ý định dừng thủ công qua lần khởi động lại daemon. Nó khác `always`; chọn policy theo cách quản lý host. [Tài liệu Docker restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/).

Cờ `readonly` của bind mount hạn chế ghi qua filesystem mount. Với Docker socket, điều đó không phải bộ lọc chỉ cho phép các HTTP API đọc. Socket là lối tới daemon có quyền đáng kể, vì vậy chỉ cấp cho image và người vận hành đáng tin cậy. [Tài liệu Docker Engine security](https://docs.docker.com/engine/security/).

Trong một môi trường có rootless, user namespace remapping, SELinux/AppArmor hoặc quy định hardening riêng, cần đối chiếu hỗ trợ trước khi áp mẫu. Đừng biến việc “container khởi động được” thành lý do bỏ qua các sai khác về dữ liệu host mà nó thực sự đọc được.

## 7. Xác minh lớp Docker trước

Kiểm tra container:

```bash
docker ps -a --filter name=dd-agent \
  --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'

docker logs --tail 100 dd-agent
```

Đọc trạng thái để phân biệt:

| Quan sát | Hướng kiểm tra |
| --- | --- |
| Không có container | Lệnh tạo chưa thành công hoặc đang xem sai daemon/context |
| `Exited` | Đọc startup logs và exit code |
| Restart liên tục | Tìm lỗi cấu hình, hostname, quyền hoặc tài nguyên |
| `Up` | Chuyển sang Agent status và dữ liệu backend |

Xem một số trường cấu hình đã chọn mà không dump toàn bộ env chứa API key:

```bash
docker inspect dd-agent \
  --format 'Image={{.Config.Image}} PID={{.HostConfig.PidMode}} Cgroupns={{.HostConfig.CgroupnsMode}}'

docker inspect dd-agent --format '{{json .Mounts}}'
```

Mục tiêu là xác nhận mount đúng source/destination và readonly như dự định. Không chia sẻ nguyên output `docker inspect` không chọn trường, vì cấu hình container có thể chứa secret cùng thông tin nội bộ.

Logs cũng là dữ liệu chẩn đoán cần xem trong ngữ cảnh. Chỉ trích dòng liên quan sau khi đã loại thông tin nhạy cảm. Một dòng warning của tính năng không dùng chưa chắc làm toàn bộ cài đặt thất bại; ngược lại, `Up` chưa xóa được lỗi authentication hoặc check không đọc được dữ liệu.

## 8. Xác minh Agent bên trong container

Chạy:

```bash
docker exec dd-agent agent version
docker exec dd-agent agent status
```

`agent status` là nơi xem thông tin Agent và các integrations/check đang hoạt động. Với một integration được cấu hình đúng, cần đọc phần check tương ứng và các lỗi/warnings liên quan, không chỉ đọc dòng version. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Trong bài cơ sở, kiểm tra:

```text
Version thực sự đang chạy
Hostname Agent nhận diện
Các check hệ thống/runtime mong đợi
Lỗi truy cập Docker socket hoặc nguồn hệ thống
Thông tin forwarding/submission nếu được trình bày
Tình trạng các chức năng đã chủ động bật/tắt
```

Tên mục chi tiết có thể thay đổi theo Agent version. Đọc thông tin thực tế của bản đang dùng thay vì tìm một ảnh output phải giống từng dòng.

Nếu cần xem các lệnh khả dụng:

```bash
docker exec dd-agent agent --help
```

`configcheck` và các diagnostics có thể giúp kiểm tra cấu hình khi triển khai integration, nhưng cần xem kỹ dữ liệu đầu ra trước khi chia sẻ. Không đưa API key vào ticket để chứng minh cấu hình; mô tả lỗi cùng phiên bản/site và log đã được che là phù hợp hơn.

Sau một lần thay cấu hình, kiểm tra lại chính tín hiệu chịu ảnh hưởng. Ví dụ sửa nguồn mount runtime cần xác nhận check đọc được container; sửa API key cần xác nhận đường gửi được chấp nhận.

## 9. Xác minh dữ liệu ở Datadog

Mở đúng organization/site, rồi tìm host trong Infrastructure Hosts/Host List. Dùng `env:lab` cùng các tag đã đặt để thu hẹp phạm vi, nhưng bỏ filter nếu chưa chắc tag đã được nhận đúng.

Một chuỗi bằng chứng đạt yêu cầu:

1. Agent status có hostname hợp lý và check mong đợi.
2. Host tương ứng xuất hiện trong phạm vi thời gian phù hợp.
3. Có metric hệ thống mới từ host, với timestamp gần thời gian lab.
4. Có dữ liệu container phù hợp với Docker daemon đang kiểm tra.
5. Tags khớp môi trường và nhóm vận hành.

Đừng dùng riêng việc host xuất hiện để kết luận Agent vừa cài thành công. Host có thể đã tồn tại nhờ cloud integration hoặc nguồn khác. Mở metadata và đối chiếu dữ liệu Agent, version hoặc tín hiệu cụ thể của đường triển khai này.

Ví dụ query minh họa trong Metrics Explorer:

```text
avg:system.cpu.user{env:lab} by {host}
```

Chọn hostname đúng từ kết quả, xem đơn vị và thời gian. Metric này nói về CPU user, không tự chứng minh memory, disk, container logs và traces đã đầy đủ.

Cho phép dữ liệu đi qua các chu kỳ thu/gửi cần thiết, rồi kiểm tra freshness. Nếu chỉ thấy dữ liệu từ trước lần triển khai hiện tại, chưa thể dùng nó làm bằng chứng mới. Không tạo tải lớn hoặc thay đổi workload production chỉ để làm biểu đồ nhúc nhích; lab có thể dùng workload thử nhỏ có thời gian rõ ràng.

## 10. Nhận diện host và xử lý hostname

Agent container cần nhận diện máy bên dưới. Tên container `dd-agent` là tên để Docker quản lý container; nó không phải yêu cầu mọi host trong Datadog đều mang hostname đó.

Khi hostname không được phát hiện đúng, kiểm tra:

| Câu hỏi | Bằng chứng |
| --- | --- |
| Agent có tiếp cận Docker runtime API? | Socket mount và diagnostics tương ứng |
| Máy cloud có metadata cần thiết? | Quyền/đường tới metadata theo môi trường |
| Hostname trong status là gì? | Output của Agent |
| Cloud instance ID và aliases có ghép đúng? | Metadata host ở Datadog |
| Có override hostname từ cấu hình khác? | Cấu hình triển khai do nhóm quản lý |

Datadog mô tả lỗi hostname trong Docker VM thường liên quan truy cập runtime API hoặc metadata cloud. Các môi trường CI/sidecar thiếu ngữ cảnh host có hướng cấu hình riêng; không áp chúng như cách mặc định cho mọi host. [Tài liệu Hostname Detection in Containers](https://docs.datadoghq.com/agent/troubleshooting/hostname_containers/).

Chỉ đặt `DD_HOSTNAME` khi đã có kế hoạch identity rõ. Không đặt cùng một giá trị cho Agent trên nhiều máy để giảm số dòng trong inventory. Cũng không lấy tên container ngắn hạn làm host identity bền vững chỉ vì nó dễ tìm.

Nếu thấy hai host có vẻ cùng máy, đối chiếu aliases và nguồn trước khi xóa/đổi cấu hình. Mục tiêu là liên kết đúng Agent metrics với dữ liệu cloud, không che một lỗi nhận diện bằng cách sửa tên tùy ý.

## 11. Dùng Docker Compose làm phương án thay thế

Compose hữu ích khi muốn khai báo cấu hình triển khai trong một file và lặp lại nó. Đây là lựa chọn thay thế cho `docker run` ở trên, không phải bước chạy thêm một Agent thứ hai trên cùng host.

Ví dụ `compose.yaml`, dùng cùng env file:

```yaml
services:
  datadog-agent:
    image: registry.datadoghq.com/agent:7
    container_name: dd-agent
    restart: unless-stopped
    pid: host
    cgroup: host
    env_file:
      - ./datadog-agent.env
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /var/run/docker.sock
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: /proc
        target: /host/proc
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: /sys/fs/cgroup
        target: /host/sys/fs/cgroup
        read_only: true
        bind:
          create_host_path: false
```

Dùng Compose plugin hiện hành có hỗ trợ các thuộc tính này; nếu CLI báo không hỗ trợ, kiểm tra version và specification thay vì xóa các trường cho tới khi file được chấp nhận. [Tham chiếu Docker Compose services](https://docs.docker.com/reference/compose-file/services/).

Trong thư mục/project lab đã xác định:

```bash
docker compose config --quiet
docker compose up -d datadog-agent
docker compose ps
docker compose exec datadog-agent agent status
```

`config --quiet` dùng để kiểm tra mà không in toàn bộ cấu hình đã resolve ra màn hình. Thành công ở bước parse chỉ chứng minh Compose đọc được file; vẫn cần kiểm tra mounts, Agent và dữ liệu sau `up`.

Nếu đã chạy container cùng tên bằng `docker run`, hãy quyết định phương án sẽ quản lý Agent, dừng và loại bỏ đúng container lab cũ trước khi chuyển. Không dùng lỗi “name already in use” làm lý do tạo thêm Agent với tên khác mà chưa xem hệ thống đang có gì.

## 12. Mạng outbound khác cổng nhận dữ liệu từ ứng dụng

Luồng cơ sở không cần publish một cổng inbound ra host để Agent gửi metrics đi. Cần đường mạng outbound tới các endpoint Datadog phù hợp site và tính năng, bao gồm DNS, TLS và proxy nếu môi trường yêu cầu.

Phân biệt ba đường:

| Đường | Ví dụ lỗi | Nơi kiểm tra |
| --- | --- | --- |
| Docker daemon → registry | Pull image timeout | Proxy/egress của Docker daemon, registry |
| Agent → Datadog | Authentication, TLS, DNS, submission errors | Site/key, Agent network/proxy và endpoint |
| Ứng dụng → Agent | Traces/custom metrics không tới | Listener, network, protocol và địa chỉ receiver |

Proxy đã cấu hình cho Docker pull chưa chắc được truyền vào Agent. Tương tự, mở port 8126 không sửa được API key sai của Agent.

Nếu mạng yêu cầu proxy, dùng cấu hình Agent phù hợp và kiểm tra chứng thư theo hướng dẫn tổ chức. Không bỏ kiểm tra TLS như một cấu hình cố định để che lỗi certificate; hãy xác định CA/trust chain hoặc proxy interception đang áp dụng.

Đừng mở tất cả receiver trên public interface. Chọn đường ứng dụng cần dùng, giới hạn phạm vi network và xác nhận kết nối từ đúng nơi phát dữ liệu.

## 13. Mở rộng APM có ba phần riêng

Để có traces từ một ứng dụng container, cần:

1. Ứng dụng được instrument bằng SDK/auto-instrumentation phù hợp.
2. Agent có receiver nhận được dữ liệu theo protocol/address đã chọn.
3. SDK gửi tới đúng Agent và có service/env/version thích hợp.

Cấu hình cơ sở đã đặt `DD_APM_ENABLED=false`. Khi chuyển sang bài thử APM qua TCP giữa hai container, cần bật APM và cho phép non-local traffic theo cấu hình Docker APM đang áp dụng. Ở phía ứng dụng, `localhost` thường là chính container ứng dụng, không phải Agent container.

Nếu cùng một user-defined network, có thể dùng tên service/alias DNS của Agent mà ứng dụng thực sự phân giải được. Trong một Compose project, tên service ở ví dụ là `datadog-agent`; `DD_AGENT_HOST=datadog-agent` đặt ở ứng dụng phải tương ứng network đó.

Nếu ứng dụng chạy trên host và muốn dùng TCP qua host loopback, tài liệu Datadog minh họa publish port `127.0.0.1:8126:8126/tcp`. Chỉ thêm mapping phù hợp với đường gửi đã chọn. [Tài liệu Tracing Docker Applications](https://docs.datadoghq.com/containers/docker/apm/).

Sau thay đổi, tạo một request thử đã biết, tìm trace đúng service và thời gian, kiểm tra lỗi kết nối ở SDK/Trace Agent. Không lấy việc port đã mở làm bằng chứng trace đã được instrument đúng.

Đây là phần mở rộng có mục tiêu riêng; không cần bật để hoàn thành cài Agent thu hạ tầng cơ sở.

## 14. Logs và DogStatsD cần cấu hình thêm

### Logs container

Bật `DD_LOGS_ENABLED=true` chỉ là một phần. Cần chọn container/source sẽ thu, đường đọc logs, mounts và trạng thái lưu offset phù hợp với cách triển khai. Thu tất cả logs bằng `DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL=true` có phạm vi lớn hơn chọn một container qua Autodiscovery labels.

Tài liệu Docker log collection mô tả mounts bổ sung cho log files và runtime state, cùng các cách chọn nguồn. Không mặc định chỉ đổi hai biến là mọi log driver và log file trong mọi ứng dụng sẽ được đọc. [Tài liệu Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

Một bài thử logs tốt dùng đúng một container lab phát marker đã biết, chẳng hạn `agent-lab-check-001`, rồi tìm marker theo service/source và thời gian. Kiểm tra duplicate, parsing và độ mới trước khi mở rộng. Tránh bật thu toàn bộ logs production chỉ để xác nhận Agent vừa chạy.

### DogStatsD

DogStatsD thường nhận custom metrics qua UDP hoặc Unix socket tùy cấu hình. Với UDP từ container khác, cần listener cho non-local traffic, network/địa chỉ receiver và protocol đúng. `8125/udp` khác `8126/tcp` của APM.

Nếu dùng cùng network Docker, cần thiết kế đường gửi trong network đó; nếu gửi từ host, mapping port có thể là phần cần bổ sung. Đặt `DD_DOGSTATSD_NON_LOCAL_TRAFFIC=true` không tự instrument ứng dụng hoặc làm packet vượt mọi giới hạn network.

Giữ tag của custom metrics có giá trị phân tích thực sự. Một metric thử có user ID hoặc request ID thay đổi liên tục có thể tạo nhiều series không cần thiết. Xác minh metric thử nhận được rồi mới đưa client vào luồng ứng dụng rộng hơn.

## 15. Integration và Autodiscovery không đồng nghĩa đã đọc mọi service

Agent thấy một container đang chạy không có nghĩa đã thu metrics nội bộ của phần mềm trong container đó. Ví dụ Redis hoặc một web server có thể cần check cấu hình đúng endpoint, cổng, credential và điều kiện kết nối.

Autodiscovery giúp ghép cấu hình với container động theo cơ chế được hỗ trợ. Cấu hình integration vẫn phải hợp lệ và có đường tới service. Chạy check hoặc đọc Agent status để biết nó có thành công, không chỉ tìm thấy container name trong UI.

Khi thêm integration:

```text
Chọn service/container cụ thể
Xác định dữ liệu cần thu
Chọn cấu hình/label/template phù hợp
Cấp credential và network tối thiểu cần thiết
Đọc trạng thái check
Tìm metric mới của đúng service trong Datadog
Ghi giới hạn và nhịp thu
```

Đừng ghi credential database trực tiếp vào image rồi đẩy lên registry để tiện cài Agent. Tách cấu hình và secret theo cơ chế triển khai. Bản image Agent chung không nên mang bí mật của từng host hoặc từng database.

## 16. Thay cấu hình, nâng cấp và khởi động lại

Có hai thao tác dễ nhầm:

| Thao tác | Tác dụng |
| --- | --- |
| Restart container đang có | Chạy lại container với cấu hình đã gắn khi tạo |
| Recreate container | Tạo container theo cấu hình/image mới |

Sửa env file trên máy không tự sửa environment của container đang chạy. `docker restart dd-agent` không phải cách nạp các giá trị env mới từ file đã dùng cho `docker run` lần trước. Cần recreate bằng cấu hình quản lý.

Với Compose, sau khi sửa env file hoặc image trong project đúng, dùng lệnh thích hợp để cập nhật/recreate service rồi xác minh. Khi cần buộc recreate trong lab:

```bash
docker compose up -d --force-recreate datadog-agent
```

Nếu nâng image theo tag có thể thay đổi, pull đúng service/image theo quy trình trước khi recreate. Ghi lại version/digest cũ, cấu hình cũ và cách quay lại nếu dữ liệu thu bị ảnh hưởng.

Sau nâng cấp, kiểm tra ít nhất hostname, check quan trọng, dữ liệu hệ thống mới, container visibility và những chức năng đã bật thêm. Không triển khai Agent thứ hai cạnh Agent cũ để “test nhanh” trên cùng host mà chưa xác định dữ liệu nào sẽ bị thu trùng.

Với file/config được mount, hành vi nạp lại còn phụ thuộc từng thành phần Agent; không suy từ env handling sang mọi loại config. Dùng hướng dẫn của cấu hình cụ thể và xác minh hiệu lực thực tế.

## 17. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Tránh làm ngay |
| --- | --- | --- |
| Permission denied khi chạy Docker | Quyền client với daemon, đúng context | Đổi quyền socket rộng cho mọi người |
| Không pull được image | Registry, DNS, proxy của daemon, architecture | Chỉnh API key Datadog không liên quan pull |
| Container thoát ngay | Startup logs, placeholder env, hostname | Thêm `--privileged` không có bằng chứng |
| Docker socket path không tồn tại | Đúng host/daemon và rootless/runtime layout | Tạo thư mục giả thay socket |
| Agent chạy nhưng không có metrics mới | API key/site, submission, check, thời gian ở UI | Chỉ restart liên tục |
| Host xuất hiện nhưng container data thiếu | Runtime API, mounts và check tương ứng | Cài Agent vào từng app container |
| Hai host có vẻ cùng máy | Hostname, aliases, cloud metadata | Đặt hostname giống nhau trên cả fleet |
| Không có application traces | Instrumentation, APM receiver và SDK endpoint | Chỉ mở thêm port ra public |
| Không có container logs | Source selection, log driver, mounts và Logs Agent | Thu toàn bộ logs không giới hạn để thử |
| Sửa env file mà hành vi không đổi | Container đã được recreate chưa? | Cho rằng restart luôn đọc lại env file |
| Lệnh chạy trên laptop nhưng dữ liệu lạ | Docker context và VM của daemon | Quy dữ liệu đó cho host vật lý ngay |
| Check lỗi sau nâng cấp | Version, release/config compatibility, quyền | Xóa mọi cấu hình cũ mà không giữ bản quay lại |

Nếu cần hỗ trợ, cung cấp thông tin đã loại secret: OS/runtime, version Agent, image digest nếu có, tính năng mong đợi, symptom, timestamp/timezone và lỗi liên quan. Chỉ chia sẻ diagnostics qua kênh đúng phạm vi; không gửi toàn bộ env file làm mô tả cài đặt.

## 18. Dừng lab và tiêu chí hoàn thành

Nếu dùng `docker run`, sau khi xác minh đúng context cùng container lab:

```bash
docker stop dd-agent
docker rm dd-agent
```

Nếu dùng Compose, thao tác trên đúng service trong project lab:

```bash
docker compose stop datadog-agent
docker compose rm -f datadog-agent
```

Không dùng `docker system prune`, xóa mọi container hoặc `compose down` trên một project ứng dụng chung chỉ để dọn Agent lab. Các lệnh dừng/xóa ví dụ cần trỏ đúng container đã tạo cho bài học.

Xử lý env file/API key thử theo chính sách môi trường, giữ phần cấu hình không chứa secret nếu cần làm tài liệu. Dừng Agent nghĩa telemetry từ Agent đó sẽ ngừng; lịch sử dữ liệu hoặc dữ liệu từ cloud integration có thể vẫn xuất hiện ở Datadog.

Hoàn thành bài khi bạn có thể chứng minh:

- Agent chạy trên đúng Docker host với image/version đã biết.
- Mounts và host identity đúng mục tiêu.
- Các check cần thiết hoạt động và dữ liệu mới tới đúng Datadog organization/site.
- Một host metric cùng dữ liệu container được đối chiếu với thời gian lab.
- Tags đủ để tìm lại host.
- Bạn phân biệt được tính năng cơ sở với logs, APM, DogStatsD và integrations phải cấu hình thêm.
- Bạn biết cập nhật cấu hình bằng recreate và dừng/xóa đúng tài nguyên lab.

Một Agent container có ý nghĩa khi dữ liệu nó gửi giúp trả lời câu hỏi vận hành cụ thể. Thực hành cuối: cài bằng một trong hai phương án, ghi lại hostname/version cùng một metric mới, giải thích từng mount và chỉ rõ tín hiệu nào chưa được bật trong cấu hình của bạn.