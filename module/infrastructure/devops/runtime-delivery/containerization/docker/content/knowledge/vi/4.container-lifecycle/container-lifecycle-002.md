# Các trạng thái created, running, paused, exited và restarting

Một **Docker container** là một đối tượng do Docker Engine quản lý, có cấu hình, filesystem, metadata và vòng đời riêng. Container có thể đã được tạo nhưng chưa chạy; có thể đang chạy, bị tạm dừng, đã kết thúc hoặc đang chờ Docker tự khởi động lại. Hiểu các trạng thái này giúp vận hành ứng dụng chính xác hơn, đặc biệt khi triển khai với Docker Compose, giới hạn tài nguyên, theo dõi sự cố hoặc cấu hình restart policy.

Bài học thuộc chương **Vòng đời container** của module Docker. Trọng tâm là năm trạng thái `created`, `running`, `paused`, `exited` và `restarting` trên **Docker Engine**. Các ví dụ dùng Linux container và Docker CLI; trên Docker Desktop, Engine chạy trong môi trường Linux do Desktop quản lý. Trạng thái của container cần được phân biệt với trạng thái của image, tiến trình ứng dụng và healthcheck.

## 1. Trạng thái container là gì?

Docker lưu trạng thái vòng đời trong thông tin do Engine quản lý. Có thể kiểm tra bằng:

```bash
docker ps
docker ps -a
docker inspect --format '{{.State.Status}}' <ten-hoac-id-container>
```

- `docker ps` (hay `docker container ls`) mặc định liệt kê các container **đang hoạt động**, bao gồm các trạng thái thích hợp như running/paused/restarting.
- `docker ps -a` hiển thị **tất cả** container còn tồn tại, kể cả container chưa chạy hoặc đã thoát.
- `docker inspect` cung cấp trạng thái máy đọc được qua `.State.Status` cùng những trường bổ trợ như mã thoát, PID và thời gian bắt đầu/kết thúc.

Docker Engine có thêm một số giá trị trạng thái như `removing` và `dead`. Chúng liên quan đến xóa container hoặc lỗi dọn dẹp, nhưng năm trạng thái trong tiêu đề bài là nền tảng để hiểu việc khởi tạo, chạy và tự khôi phục container.

### Bảng so sánh năm trạng thái chính

| Trạng thái `.State.Status` | Ý nghĩa | Tiến trình chính đang thực thi? | Dấu hiệu trong `docker ps -a` |
| --- | --- | --- | --- |
| `created` | Đã có đối tượng container và cấu hình, nhưng chưa bắt đầu chạy | Chưa | `Created` |
| `running` | Tiến trình chính của container đang tồn tại và chưa bị tạm dừng | Có | `Up ...` |
| `paused` | Các tiến trình của container đang bị đóng băng bởi cơ chế tạm dừng | Có tiến trình nhưng chúng không được lên lịch thực thi bình thường | `Up ... (Paused)` |
| `exited` | Tiến trình chính đã kết thúc, container vẫn còn để kiểm tra hoặc khởi chạy lại | Không | `Exited (mã-thoát) ...` |
| `restarting` | Docker đang xử lý một lần tự khởi động lại theo restart policy | Thường đang giữa hai lần chạy; có thể chuyển trạng thái rất nhanh | `Restarting (mã-thoát) ...` |

**Lưu ý:** Trạng thái `running` chỉ cho biết tiến trình chính đang chạy, **không đảm bảo ứng dụng đã sẵn sàng** để nhận request. Nếu container có healthcheck, kết quả `starting`, `healthy` hoặc `unhealthy` nằm ở `.State.Health.Status`, là một khái niệm khác.

## 2. Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> created: docker create
    [*] --> running: docker run
    created --> running: docker start
    running --> paused: docker pause
    paused --> running: docker unpause
    running --> exited: docker stop / ứng dụng thoát
    exited --> running: docker start
    running --> restarting: Tiến trình thoát + restart policy áp dụng
    restarting --> running: Docker khởi chạy lại
    restarting --> exited: Hết lượt thử / chính sách không tiếp tục
    exited --> [*]: docker rm
    created --> [*]: docker rm
```

Sơ đồ biểu diễn **những đường đi phổ biến**, không phải toàn bộ mô hình trạng thái nội bộ. Ví dụ, `docker restart` yêu cầu dừng rồi khởi chạy lại **cùng container**; không nên suy rằng cứ có lệnh `docker restart` thì chắc chắn sẽ quan sát thấy trạng thái `restarting`. Trạng thái `restarting` chủ yếu biểu thị cơ chế tự khởi động lại do **restart policy**.

### Các lệnh làm thay đổi trạng thái

| Lệnh | Ý nghĩa và chuyển trạng thái thường gặp |
| --- | --- |
| `docker create IMAGE ...` | Tạo container mới ở `created` |
| `docker run IMAGE ...` | Kết hợp tạo và khởi chạy; container chuyển sang `running` nếu tiến trình còn sống, hoặc sớm sang `exited` nếu chương trình kết thúc |
| `docker start CONTAINER` | Khởi chạy container đã `created` hoặc `exited` |
| `docker pause CONTAINER` | `running → paused` |
| `docker unpause CONTAINER` | `paused → running` |
| `docker stop CONTAINER` | Yêu cầu tiến trình dừng có kiểm soát; khi tiến trình kết thúc, `running → exited` |
| `docker kill CONTAINER` | Gửi tín hiệu đến tiến trình chính; mặc định dùng `SIGKILL`, thường kết thúc ở `exited` nếu không có chính sách tự khởi động lại áp dụng |
| `docker restart CONTAINER` | Dừng rồi khởi chạy lại **cùng** container, giữ định danh container; lệnh này khác với restart policy tự động |
| `docker rm CONTAINER` | Xóa đối tượng container đã dừng; sau đó không còn trạng thái để inspect |

`docker stop` mặc định gửi tín hiệu dừng (`SIGTERM` trên Linux nếu không cấu hình `STOPSIGNAL` khác), chờ thời gian quy định rồi gửi `SIGKILL` nếu tiến trình không thoát. Ứng dụng nên có cơ chế xử lý tín hiệu để hoàn tất request, đóng kết nối và ghi dữ liệu cần thiết trước khi dừng.

## 3. Hiểu từng trạng thái và các tình huống thực tế

### 3.1. `created`: container đã được khai báo, chưa chạy

`docker create` chuẩn bị một đối tượng container từ image và cấu hình chạy (lệnh, biến môi trường, mount, giới hạn tài nguyên...). Chưa có tiến trình chính đang thực thi, nhưng container đã có tên/ID và có thể xem được qua `docker inspect`.

```bash
docker create --name lifecycle-demo busybox:1.36 \
  sh -c 'trap "exit 0" TERM; while :; do echo tick; sleep 2; done'

docker inspect --format '{{.State.Status}}' lifecycle-demo
docker ps -a --filter name=lifecycle-demo
```

Kỳ vọng trạng thái `created`. Dòng lệnh đầu tiên có thể phải tải image `busybox:1.36` nếu máy chưa có image phù hợp. Docker có thể thiết lập trước một số tài nguyên khi tạo container, nhưng **chương trình `sh` chưa bắt đầu chạy**.

Tách `docker create` và `docker start` hữu ích khi cần kiểm tra cấu hình trước khi khởi động. Khác biệt quan trọng:

```bash
docker run --name one-shot busybox:1.36 echo "done"
docker ps -a --filter name=one-shot
docker rm one-shot
```

Container `one-shot` thường chuyển rất nhanh từ lúc tạo sang chạy rồi `exited`, vì lệnh `echo` đã kết thúc. `docker run` **không đồng nghĩa container sẽ tồn tại ở trạng thái running lâu dài**.

### 3.2. `running`: tiến trình chính còn sống

Khởi chạy container đã tạo:

```bash
docker start lifecycle-demo
docker inspect --format 'status={{.State.Status}} pid={{.State.Pid}}' lifecycle-demo
docker ps --filter name=lifecycle-demo
docker logs --tail 5 lifecycle-demo
```

Đầu ra trạng thái kỳ vọng là `running` và `pid` thường lớn hơn 0. Ví dụ này in `tick` mỗi hai giây để dễ quan sát. `docker start` mặc định không gắn terminal vào tiến trình, vì vậy dùng `docker logs` để xem stdout/stderr.

Container đang `running` có thể bị lỗi nghiệp vụ: tiến trình HTTP server còn chạy nhưng trả lỗi 500, phụ thuộc database hoặc chưa sẵn sàng nhận lưu lượng. Vì thế trạng thái chạy cần được kết hợp với log, metric, healthcheck và kiểm thử kết nối ứng dụng.

### 3.3. `paused`: đóng băng tạm thời việc thực thi

```bash
docker pause lifecycle-demo
docker inspect --format 'status={{.State.Status}} running={{.State.Running}} paused={{.State.Paused}}' lifecycle-demo
docker ps --filter name=lifecycle-demo
```

Kỳ vọng `status=paused` và `paused=true`. Trên Linux, Docker thực hiện tạm dừng dựa trên cơ chế freezer của cgroups (cách triển khai khác nhau giữa cgroup v1/v2). Các tiến trình tạm thời không được chạy tiếp nhưng vẫn có trạng thái trong bộ nhớ.

**Pause không giống stop:**

- `pause` không yêu cầu ứng dụng thoát, không giải phóng toàn bộ tài nguyên của container và không biến container thành `exited`.
- Khi đang paused, các thao tác cần ứng dụng thực thi (ví dụ nhận request, chạy lệnh mới qua `docker exec`) có thể bị chặn hoặc thất bại; hoạt động trên socket có thể trễ.
- Không dùng pause để thay thế việc shutdown ứng dụng, sao lưu dữ liệu nhất quán, checkpoint/recovery hoặc điều tiết tài nguyên dài hạn. Nó chỉ tạm thời đóng băng thực thi.

Tiếp tục chạy:

```bash
docker unpause lifecycle-demo
docker inspect --format '{{.State.Status}}' lifecycle-demo
docker logs --tail 5 lifecycle-demo
```

Kỳ vọng trạng thái quay về `running` và các dòng `tick` tiếp tục xuất hiện. Trước khi sử dụng `docker stop` cho một container đang paused, nên `docker unpause` để nó có cơ hội xử lý tín hiệu dừng.

### 3.4. `exited`: tiến trình chính đã kết thúc

```bash
docker stop lifecycle-demo
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' lifecycle-demo
docker ps -a --filter name=lifecycle-demo
```

Kỳ vọng `status=exited`. Exit code thường bằng `0` khi chương trình kết thúc thành công; ví dụ có `trap` để xử lý tín hiệu `TERM` và thoát 0. Trong thực tế, việc bị buộc dừng hoặc ứng dụng tự lỗi có thể dẫn tới mã khác 0.

Trạng thái `exited` **không có nghĩa container đã bị xóa**. Metadata và lớp filesystem có thể ghi của container còn tồn tại, và vẫn có thể kiểm tra log, mã thoát hoặc khởi chạy lại cùng container. Khi ứng dụng chạy lại, tiến trình mới được tạo; bộ nhớ tiến trình trước đó không được giữ nguyên như khi pause.

```bash
docker start lifecycle-demo
docker inspect --format 'status={{.State.Status}} id={{.Id}} pid={{.State.Pid}}' lifecycle-demo
docker stop lifecycle-demo
docker rm lifecycle-demo
```

`docker start` giữ **ID container** và cấu hình đã tạo, nhưng khởi chạy **tiến trình mới**. Xóa container với `docker rm` sẽ xóa lớp dữ liệu ghi riêng của nó; dữ liệu trong Docker named volume hoặc bind mount có vòng đời riêng, nên cần thiết kế lưu trữ bền vững cho ứng dụng thực tế.

### 3.5. `restarting`: Docker đang tự khởi chạy lại

Khi tiến trình chính kết thúc và **restart policy** yêu cầu Docker khởi chạy lại, Engine có thể hiển thị container ở trạng thái `restarting` trong thời gian chờ/thử khởi động. Trạng thái này thường rất ngắn; không phải lúc nào cũng kịp quan sát bằng lệnh chạy thủ công.

Một ví dụ chủ động gây lỗi, giới hạn số lần thử:

```bash
docker run -d --name lifecycle-retry \
  --restart on-failure:2 \
  busybox:1.36 sh -c 'sleep 12; exit 2'

docker inspect --format 'status={{.State.Status}} restarts={{.RestartCount}}' lifecycle-retry
docker ps -a --filter name=lifecycle-retry
```

Trong ví dụ, chương trình chờ 12 giây rồi thoát với mã 2. Docker có thể tự khởi chạy lại theo `on-failure:2` và tăng `RestartCount`. Sau khi hết số lần thử, container sẽ ở `exited`. Trước khi kết luận restart policy không hoạt động, cần theo dõi đủ thời gian để tiến trình hoàn thành một lần chạy và chính sách xử lý.

Để dọn container kiểm thử (chỉ chạy với tên container tạo ở ví dụ):

```bash
docker rm -f lifecycle-retry
```

Tùy phiên bản Docker, restart policy có điều kiện bắt đầu giám sát sau khi container **khởi chạy thành công** (tài liệu Docker nêu ngưỡng hoạt động khoảng 10 giây). Dùng một tiến trình thoát tức thì làm ví dụ có thể dẫn tới việc người học không thấy chính xác hành vi restart mong đợi; ví dụ `sleep 12` giúp quan sát dễ hơn.

## 4. Restart policy: yếu tố quyết định trạng thái restarting

Restart policy được cấu hình khi tạo container với `--restart` hoặc cập nhật bằng `docker update --restart`.

| Chính sách | Khi nào Docker thử khởi động lại? | Lưu ý |
| --- | --- | --- |
| `no` | Không tự khởi động lại khi tiến trình thoát | Đây là mặc định nếu không cấu hình restart policy |
| `on-failure[:max-retries]` | Khi tiến trình chính thoát với **mã khác 0** | Có thể giới hạn số lần thử bằng `:N`; không tự restart sau một lần kết thúc thành công |
| `always` | Cố gắng khởi động lại bất kể mã thoát, theo cơ chế của Engine | Sau thao tác dừng thủ công, policy tạm bị bỏ qua; container có thể được khởi chạy lại khi daemon khởi động lại |
| `unless-stopped` | Tương tự `always` khi không bị dừng thủ công | Container đã được người dùng chủ động dừng sẽ không bị tự khởi động sau khi daemon khởi động lại |

Một ví dụ khi muốn service chạy liên tục:

```bash
docker run -d --name background-job \
  --restart unless-stopped \
  busybox:1.36 sh -c 'while :; do sleep 60; done'

docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' background-job
docker inspect --format '{{.RestartCount}}' background-job
docker stop background-job
docker rm background-job
```

**Phân biệt ba việc khác nhau:**

1. `docker restart NAME` là **lệnh do người vận hành gọi** để dừng rồi start lại container hiện có.
2. `--restart on-failure` và các chính sách khác là **điều kiện Docker tự chạy lại** sau khi tiến trình chính kết thúc.
3. Một hệ điều phối như Kubernetes hoặc Docker Swarm có cơ chế quản lý vòng đời riêng; chính sách của Docker container trong bài này không thể dùng thay cho toàn bộ quy tắc của các hệ đó.

Docker cũng có hành vi riêng khi daemon khởi động lại và khi người dùng dừng container thủ công. Nếu cần xác nhận logic production, hãy kiểm tra chính sách đang áp dụng cùng log và event thực tế của Docker Engine thay vì chỉ nhìn một lần `docker ps`.

## 5. Đọc trạng thái bằng docker inspect, docker ps, logs và events

Đối với một container tồn tại, `docker inspect` cung cấp dữ liệu có cấu trúc để phục vụ xử lý sự cố:

```bash
docker inspect --format '{{json .State}}' <ten-hoac-id-container>
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' <ten-hoac-id-container>
docker inspect --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' <ten-hoac-id-container>
docker inspect --format 'restarts={{.RestartCount}} policy={{.HostConfig.RestartPolicy.Name}}' <ten-hoac-id-container>
```

| Trường | Cách dùng |
| --- | --- |
| `.State.Status` | Tên trạng thái vòng đời; nên ưu tiên khi kiểm tra bằng script |
| `.State.Running`, `.State.Paused`, `.State.Restarting` | Những cờ liên quan đến trạng thái; phân biệt paused với running bình thường |
| `.State.ExitCode` | Mã trả về của tiến trình chính ở lần kết thúc gần nhất; chỉ diễn giải khi thích hợp với vòng đời |
| `.State.Error` | Lỗi hệ thống được Docker ghi nhận trong trường hợp có phát sinh |
| `.State.OOMKilled` | Cho biết Engine ghi nhận container bị kill do hết bộ nhớ hay không |
| `.State.Pid` | PID tiến trình chính theo góc nhìn Linux Engine; trên Docker Desktop PID này thuộc môi trường Engine |
| `.State.StartedAt`, `.State.FinishedAt` | Thời điểm chạy và kết thúc do Engine ghi nhận |
| `.RestartCount` | Số lần container được Docker khởi chạy lại, hữu ích để nhận biết restart loop |
| `.HostConfig.RestartPolicy` | Chính sách restart cấu hình cho container |

Ví dụ lọc container theo trạng thái:

```bash
docker ps -a --filter status=created
docker ps -a --filter status=running
docker ps -a --filter status=paused
docker ps -a --filter status=exited
docker ps -a --filter status=restarting
```

Trong một terminal khác, có thể theo dõi sự kiện theo thời gian thực:

```bash
docker events --filter type=container --filter container=lifecycle-demo
```

Sau đó chạy các lệnh `start`, `pause`, `unpause` hoặc `stop` với container còn tồn tại để quan sát sự kiện tương ứng. `docker events` liên tục chờ sự kiện; dùng `Ctrl+C` để kết thúc theo dõi. Nếu bạn đã hoàn tất mục thực hành và xóa `lifecycle-demo`, hãy tạo lại trước khi quan sát.

`docker logs NAME` chủ yếu đọc stdout/stderr của ứng dụng khi logging driver hỗ trợ; log có thể không cho thấy lỗi ở bước **chưa tạo được task hoặc chưa khởi động được tiến trình**. Khi đó cần xem thông báo lỗi từ CLI, trạng thái daemon/containerd và log vận hành của Engine.

### Mã thoát có ý nghĩa gì?

| Giá trị | Diễn giải thường gặp | Kiểm tra bổ sung |
| --- | --- | --- |
| `0` | Tiến trình kết thúc thành công theo quy ước | Chưa chứng minh nghiệp vụ không có lỗi; xem log và mục tiêu ứng dụng |
| Khác `0` | Ứng dụng báo lỗi hoặc bị dừng bởi tín hiệu, tùy trường hợp | Đọc log, thời gian kết thúc, tín hiệu, chính sách restart |
| `137` | Thường gắn với tiến trình bị `SIGKILL` (128 + 9) | Xem `.State.OOMKilled`, giới hạn RAM, sự kiện OOM và có ai gọi `docker kill` hay không |
| `143` | Thường gắn với `SIGTERM` (128 + 15), khi tiến trình hoặc shell trả về giá trị đó | Kiểm tra có phải `docker stop` hoặc cơ chế dừng chủ động không |

Không kết luận container bị OOM chỉ từ mã `137`. Tương tự, không thể suy `exited` là lỗi nếu container được thiết kế chạy tác vụ một lần như job migration hoặc `hello-world`.

## 6. Trạng thái vòng đời khác trạng thái sức khỏe ứng dụng

Docker có thể kiểm tra ứng dụng qua `HEALTHCHECK` trong Dockerfile hoặc tùy chọn healthcheck khi chạy. Khi đã cấu hình healthcheck, tiến trình chính có thể vẫn chạy trong khi phép kiểm tra dịch vụ thất bại.

```mermaid
flowchart LR
    A["State.Status = running"] --> B{"Có HEALTHCHECK?"}
    B -->|Không| C["Không có State.Health"]
    B -->|Có| D["State.Health.Status"]
    D --> E["starting"]
    D --> F["healthy"]
    D --> G["unhealthy"]
```

Ví dụ thao tác đọc cho **container thực sự có healthcheck**:

```bash
docker inspect --format '{{.State.Status}}' <container-co-healthcheck>
docker inspect --format '{{.State.Health.Status}}' <container-co-healthcheck>
```

Nếu container **không** có healthcheck, trường `.State.Health` có thể không tồn tại; không nên giả định câu lệnh thứ hai luôn trả `healthy`. Trong Docker Engine độc lập, trạng thái `unhealthy` **không mặc nhiên làm restart policy tự khởi động lại container**: chính sách restart chủ yếu dựa vào việc tiến trình chính kết thúc.

Điều này quan trọng khi vận hành API: container `running` nhưng `unhealthy` có thể cần kiểm tra readiness, phụ thuộc database, biến môi trường, cổng lắng nghe hoặc thiết kế healthcheck thay vì gọi `docker restart` lặp lại.

## 7. Tình huống xử lý lỗi thường gặp

| Triệu chứng | Giải thích có thể có | Bước xác minh phù hợp |
| --- | --- | --- |
| Vừa `docker run -d` đã thấy `exited` | Tiến trình chính hoàn thành hoặc crash ngay sau khi chạy | `docker ps -a`, `docker logs`, `docker inspect` |
| `created` lâu, `docker start` thất bại | Mount, quyền, cấu hình runtime, image/entrypoint hoặc giới hạn cgroups không hợp lệ | Đọc đầy đủ lỗi từ `docker start`, `.State.Error` và log daemon |
| `paused`, ứng dụng không trả lời | Tiến trình đang bị đóng băng | `docker inspect` kiểm tra `.State.Paused`; dùng `docker unpause` nếu phù hợp |
| `restarting` lặp lại, dịch vụ không lên | Ứng dụng liên tục thoát và chính sách tự restart | `.RestartCount`, `.State.ExitCode`, `docker logs` và restart policy |
| `running` nhưng healthcheck báo `unhealthy` | Tiến trình còn sống nhưng phép kiểm tra không đạt | `.State.Health`, log ứng dụng, cấu hình healthcheck và kết nối phụ thuộc |
| Container có `exit=137` | Có thể bị kill thủ công, vượt giới hạn RAM hoặc do cơ chế khác | `.State.OOMKilled`, host logs, cgroups, nhật ký thao tác |
| `docker start` không tìm thấy container cũ | Container đã được xóa, hoặc CLI đang kết nối Engine khác | `docker ps -a`, `docker context show`, kiểm tra `--rm` |
| Đổi image nhưng `docker restart` vẫn chạy ứng dụng cũ | Restart chỉ khởi chạy lại container đã tồn tại với filesystem/cấu hình cũ | Tạo lại container từ image mới; với Compose thường dùng `docker compose up -d` sau cập nhật |

**Đọc lỗi theo thứ tự:** xác nhận đúng Docker context → kiểm tra tên/ID container còn tồn tại → lấy `State.Status` → xem `State.ExitCode`, `State.Error`, `RestartCount` → đọc log và sự kiện. Cách này tránh việc thay đổi cấu hình hoặc xóa dữ liệu khi chưa xác định lý do container ngừng chạy.

## 8. Liên hệ tới Docker Compose và dữ liệu bền vững

Trong Compose, một service có thể khai báo chính sách chạy lại:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "while :; do sleep 60; done"]
    restart: unless-stopped
```

Ví dụ minh họa cho service tên `worker`. Chạy `docker compose up -d` sẽ tạo/khởi động container phù hợp với cấu hình; `docker compose ps -a` dùng để xem trạng thái. Khi cấu hình hoặc image thay đổi, Compose có thể **tạo lại** container; việc này khác với `docker compose restart`, vốn chủ yếu khởi động lại các container đang tồn tại và không áp dụng mọi thay đổi cấu hình mới.

Người vận hành cần phân biệt:

- **Restart** một container: dùng lại metadata/cấu hình và writable layer hiện có (trong khi container chưa bị xóa).
- **Recreate**: xóa/thay thế container bằng đối tượng mới; cấu hình và image mới có hiệu lực, nhưng dữ liệu chỉ nằm trong writable layer cũ có thể mất.
- **Dữ liệu bền vững**: dùng named volume hoặc bind mount phù hợp; dữ liệu có vòng đời khác container, cần hiểu rõ khi `docker compose down -v` hoặc xóa volume thủ công.

Với service lâu dài, kết hợp restart policy, healthcheck, logging, giới hạn tài nguyên và volume có quản lý để đánh giá được cả **vòng đời tiến trình** lẫn **khả năng cung cấp dịch vụ thực tế**.

## 9. Câu hỏi tự kiểm tra và bài tập

1. Vì sao một container ở trạng thái `created` vẫn xuất hiện trong `docker ps -a` nhưng không có tiến trình ứng dụng đang chạy?
2. Một container đang `running` thì gọi `docker pause`. Điều gì xảy ra với tiến trình, RAM và các request đang chờ? Tại sao phải `unpause` trước khi tiếp tục thao tác?
3. Sau `docker stop`, khi nào có thể khởi chạy lại cùng container? Thao tác nào thực sự xóa đối tượng container?
4. Vì sao `docker restart` và trạng thái `restarting` không phải hai khái niệm đồng nhất?
5. Giả sử container có `State.Status=running` nhưng `State.Health.Status=unhealthy`. Nên kiểm tra điều gì trước khi kết luận triển khai thành công?
6. Một container liên tục `restarting` và `RestartCount` tăng. Những trường và log nào giúp xác định lỗi ứng dụng hay cấu hình?
7. Tại sao `exit=137` chưa đủ để khẳng định ứng dụng bị OOM kill?

**Bài tập thực hành:** Tạo container tên `lifecycle-demo` bằng `docker create`, quan sát `created`; thực hiện `start → pause → unpause → stop → start → stop`, ghi lại kết quả `docker inspect --format '{{.State.Status}}' lifecycle-demo` ở từng bước. Sau đó xóa bằng `docker rm lifecycle-demo`. Cuối cùng chạy container với `--restart on-failure:2` ở mục 3.5, theo dõi `RestartCount` và giải thích thời điểm nó chuyển sang `restarting` và `exited`.

## Tài liệu tham khảo

- [Docker Docs — Container lifecycle](https://docs.docker.com/engine/containers/start-containers-automatically/): chính sách tự khởi động lại và tác động của thao tác dừng thủ công.
- [Docker CLI — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): trạng thái trong danh sách và bộ lọc `status`.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): thông tin `State` và cách dùng `--format`.
- [Docker CLI — docker container pause](https://docs.docker.com/reference/cli/docker/container/pause/) và [unpause](https://docs.docker.com/reference/cli/docker/container/unpause/): cơ chế tạm dừng và khôi phục tiến trình.
- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/) và [restart](https://docs.docker.com/reference/cli/docker/container/restart/): dừng có kiểm soát và khởi chạy lại container.
- [Docker Docs — Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): phân biệt trạng thái tiến trình với kiểm tra sức khỏe.
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/#restart): trường `restart` trong mô tả service.
