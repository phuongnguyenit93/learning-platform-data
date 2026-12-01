# Quan sát trạng thái, log và dấu vết vận hành

## Đọc cấu hình và trạng thái container bằng `docker inspect`

`docker inspect` là lệnh dùng để đọc metadata và trạng thái mà Docker Engine lưu cho một đối tượng như container, image, network hoặc volume. Với container, lệnh này cho biết image được dùng, command, user, environment, cấu hình host, mount, network attachment, trạng thái tiến trình, health check và một số thông tin runtime khác. Đây là điểm bắt đầu hữu ích khi container chạy không đúng như mong đợi hoặc khi cần xác nhận cấu hình trước/sau triển khai.

Kết quả inspect là snapshot của object tại thời điểm truy vấn. Nó giúp trả lời container được tạo với cấu hình nào và Docker đang ghi nhận trạng thái gì; nó không thay thế log ứng dụng, số liệu tài nguyên theo thời gian thực, kernel log hay việc kiểm tra trực tiếp process. Một container có thể có cấu hình đúng nhưng ứng dụng vẫn lỗi, hoặc file Compose đã được sửa nhưng container hiện tại chưa được recreate nên inspect vẫn hiển thị cấu hình cũ.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Đọc inspect đúng cách giúp xác định container nào đang chạy, nó được cấu hình ra sao, mount và network nào đang gắn, vì sao tiến trình đã thoát và bước quan sát tiếp theo cần dùng công cụ nào.

### 1. Cú pháp cơ bản

Lệnh tổng quát:

```bash
docker inspect [OPTIONS] NAME|ID [NAME|ID...]
```

Ví dụ đọc thông tin một container:

```bash
docker inspect orders-api
```

Có thể dùng container ID thay tên. Để tránh nhầm object khi môi trường có nhiều loại tài nguyên cùng tên, chỉ định loại:

```bash
docker inspect --type container orders-api
docker inspect --type image example/orders-api:1.0
docker inspect --type network app-net
docker inspect --type volume orders-data
```

Không chỉ định `--type`, Docker cố gắng tìm object phù hợp với tên/ID. Khi viết script audit, nên chỉ định loại object để lệnh rõ ràng và tránh kết quả ngoài dự kiến.

`docker inspect` thường trả về JSON dạng mảng, kể cả khi chỉ truy vấn một object. Có thể dùng JSON đầy đủ để điều tra tương tác, hoặc `--format` để lấy riêng các trường cần thiết.

### 2. Chọn container cần inspect

Với Docker Compose, trước hết liệt kê service và container:

```bash
docker compose ps --all
```

Lấy ID container của một service:

```bash
docker compose ps -q api
```

Nếu service có nhiều replica/container, lệnh có thể trả về nhiều ID. Có thể inspect từng ID:

```bash
docker inspect $(docker compose ps -q api)
```

Trong script production, cần xử lý trường hợp service chưa có container và tránh giả định chỉ có một ID. Trên PowerShell, có thể lấy danh sách ID thành mảng rồi truyền từng phần tử cho `docker inspect` thay vì dùng cú pháp command substitution của Bash.

Đối với container đã thoát, vẫn có thể inspect miễn object chưa bị xóa. Đây là điểm quan trọng khi điều tra crash: `docker ps` mặc định chỉ liệt kê container đang chạy, còn `docker ps -a` hoặc `docker compose ps --all` hiển thị cả container đã dừng.

### 3. Đọc JSON đầy đủ và cấu trúc object

Ví dụ:

```bash
docker inspect --type container orders-api
```

Object container có nhiều nhóm trường. Các nhóm thường được đọc gồm:

| Nhóm | Trường tiêu biểu | Dùng để trả lời |
|---|---|---|
| Identity | `Id`, `Name`, `Created` | Container nào, tên gì, được tạo khi nào? |
| Image và process config | `Config.Image`, `Config.User`, `Config.Entrypoint`, `Config.Cmd`, `Config.WorkingDir` | Container dùng image và lệnh nào? |
| Environment và metadata | `Config.Env`, `Config.Labels` | Container nhận cấu hình và nhãn nào? |
| Host configuration | `HostConfig.RestartPolicy`, `HostConfig.Memory`, `HostConfig.NanoCpus`, `HostConfig.Privileged` | Runtime được yêu cầu áp dụng chính sách gì? |
| Runtime state | `State.Status`, `State.ExitCode`, `State.OOMKilled`, `State.Health` | Container đang ở trạng thái nào, lần chạy trước kết thúc ra sao? |
| Mounts | `Mounts` | Filesystem nào được gắn vào container? |
| Network | `NetworkSettings.Networks`, `NetworkSettings.Ports` | Container có IP, network và port mapping nào? |
| Storage | `GraphDriver`, `SizeRw`, `SizeRootFs` | Driver lưu trữ nào đang dùng, writable layer chiếm bao nhiêu? |

Không cần ghi nhớ toàn bộ schema. Hãy bắt đầu từ câu hỏi vận hành rồi chọn nhóm trường liên quan, vì output đầy đủ rất dài và có thể chứa thông tin nhạy cảm.

### 4. Dùng `--format` để lấy đúng trường

`--format` nhận Go template. Ví dụ:

```bash
# Tên và ID
docker inspect --format 'Name={{.Name}} ID={{.Id}}' orders-api

# Image và user
docker inspect --format 'Image={{.Config.Image}} User={{.Config.User}}' orders-api

# Trạng thái
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' orders-api

# Restart count
docker inspect --format 'RestartCount={{.RestartCount}}' orders-api
```

Các field trong template phân biệt chữ hoa/chữ thường và phải đúng cấu trúc object. Nếu template truy cập field không tồn tại hoặc sai kiểu, Docker có thể báo lỗi khi render. Khi xây script, thử template trên một container mẫu cùng phiên bản Engine trước khi áp dụng diện rộng.

Có thể dùng hàm `json` để serialize một field hoặc object con:

```bash
docker inspect --format '{{json .State}}' orders-api
docker inspect --format '{{json .NetworkSettings.Networks}}' orders-api
```

`json` giúp giữ cấu trúc để công cụ khác phân tích. Tuy vậy, chỉ serialize nhóm trường cần thiết; không chuyển toàn bộ object hoặc environment vào log không kiểm soát.

### 5. Kiểm tra identity và thời điểm tạo

Các trường nhận diện cơ bản:

```bash
docker inspect --format \
  'Name={{.Name}} ID={{.Id}} Created={{.Created}}' \
  orders-api
```

- `Id` là ID đầy đủ của container.
- `Name` thường có dấu `/` ở đầu trong output inspect.
- `Created` là thời điểm container object được tạo, không phải thời điểm process bắt đầu chạy.
- `State.StartedAt` và `State.FinishedAt` ghi thời điểm start/finish gần nhất theo trạng thái runtime.

Container được recreate sẽ có ID và thời điểm tạo mới, ngay cả khi tên service không đổi. Khi so sánh trước/sau deploy, nên ghi lại ID, image ID/digest và timestamp để tránh so nhầm container cũ với container mới.

### 6. Đọc image, command và user

Nhóm `.Config` mô tả cấu hình process và metadata được container kế thừa hoặc override khi tạo:

```bash
docker inspect --format \
  'Image={{.Config.Image}} User={{.Config.User}} Workdir={{.Config.WorkingDir}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  orders-api
```

Các trường quan trọng:

- `Config.Image`: image reference được dùng khi tạo container.
- `Config.User`: user/group mặc định của process trong container, có thể rỗng nếu kế thừa default từ image hoặc runtime.
- `Config.WorkingDir`: thư mục làm việc.
- `Config.Entrypoint`: executable và tham số entrypoint.
- `Config.Cmd`: command/argument mặc định hoặc tham số truyền khi tạo container.
- `Config.Tty` và `Config.OpenStdin`: cấu hình terminal và stdin.
- `Config.StopSignal`: signal Docker gửi khi dừng container nếu được cấu hình.

Nếu `.Config.User` rỗng, kiểm tra default user trong image:

```bash
IMAGE_ID=$(docker inspect --format '{{.Image}}' orders-api)
docker image inspect --format 'ImageId={{.Id}} DefaultUser={{.Config.User}}' "$IMAGE_ID"
```

Nếu cả container config và image config không chỉ định user, process thường chạy bằng UID 0 trong container. Cần xem thêm user namespace mapping để hiểu UID đó ánh xạ ra host như thế nào.

Không đưa `Entrypoint`, `Cmd` hoặc toàn bộ `Config` vào log nếu deployment có thể truyền credential qua command-line argument. Tham số tiến trình cũng có thể bị người có quyền host đọc qua process inspection.

### 7. Environment và labels: hữu ích nhưng có thể nhạy cảm

`Config.Env` liệt kê environment được cấu hình cho container. Về mặt kỹ thuật có thể truy xuất:

```bash
docker inspect --format '{{json .Config.Env}}' orders-api
```

Nhưng không nên chạy lệnh này trong CI log, terminal chia sẻ hoặc báo cáo audit nếu environment có password, API token, private endpoint hoặc connection string. Người có quyền Docker daemon thường có thể inspect metadata container; environment không phải kho secret an toàn.

Để xác minh một biến không nhạy cảm, lọc đúng key trong môi trường được kiểm soát hoặc dùng ứng dụng báo trạng thái cấu hình đã có/thiếu. Không in giá trị secret để chứng minh nó tồn tại. Có thể lưu `configured=true`, tên secret reference hoặc version ID theo chính sách.

Labels thường chứa metadata như owner, component, version, commit hoặc môi trường:

```bash
docker inspect --format '{{json .Config.Labels}}' orders-api
```

Labels hữu ích cho inventory và tự động hóa, nhưng không phải nơi lưu password, token hay dữ liệu bí mật. Labels cũng có thể chứa path hoặc thông tin nội bộ; chỉ xuất những label cần thiết.

### 8. Đọc trạng thái container trong `.State`

Trường `.State` là nơi quan trọng khi điều tra vòng đời container:

```bash
docker inspect --format \
  'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} Restarting={{.State.Restarting}} Dead={{.State.Dead}} ExitCode={{.State.ExitCode}} Error={{.State.Error}}' \
  orders-api
```

Các trạng thái thường gặp:

| `State.Status` | Ý nghĩa khái quát |
|---|---|
| `created` | Container object đã được tạo nhưng process chưa chạy |
| `running` | Process chính đang chạy |
| `paused` | Các process trong container bị freeze bởi cơ chế pause |
| `restarting` | Runtime đang thực hiện restart theo chính sách |
| `exited` | Process đã kết thúc |
| `dead` | Container ở trạng thái lỗi nghiêm trọng trong quá trình quản lý |

Các boolean như `Running`, `Paused`, `Restarting` giúp script kiểm tra trạng thái cụ thể. Không chỉ dựa vào tên trạng thái nếu cần phân biệt container đã thoát bình thường, bị kill hay đang restart.

### 9. Exit code, Error và thời điểm kết thúc

Lấy thông tin lần chạy gần nhất:

```bash
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}}' \
  orders-api
```

`ExitCode` là mã thoát của process chính lần gần nhất. Một số quy ước thường gặp:

- `0`: process kết thúc thành công theo quy ước của ứng dụng.
- Giá trị khác `0`: process báo lỗi hoặc kết thúc theo một điều kiện bất thường.
- `137`: thường tương ứng process nhận `SIGKILL` (128 + 9), nhưng không tự chứng minh nguyên nhân là OOM.
- `143`: thường tương ứng process nhận `SIGTERM` (128 + 15), thường gặp khi dừng có yêu cầu.

Trường `Error` có thể chứa thông tin lỗi runtime khi tạo hoặc khởi chạy container. `StartedAt` và `FinishedAt` hỗ trợ đối chiếu với log ứng dụng, daemon và kernel. Timestamp zero hoặc giá trị chưa có cần được diễn giải theo trạng thái container; container chưa từng start sẽ không có mốc chạy hợp lệ.

### 10. Kiểm tra OOM và restart count

Để kiểm tra dấu hiệu OOM:

```bash
docker inspect --format \
  'OOMKilled={{.State.OOMKilled}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}' \
  orders-api
```

`OOMKilled=true` là dấu hiệu runtime ghi nhận OOM kill, nhưng không đủ để phân biệt memory cgroup OOM với global host OOM. Cần đối chiếu memory cgroup counters, kernel log và memory pressure trên host.

`RestartCount` là số lần Docker ghi nhận container đã restart. Nếu giá trị tăng liên tục, kiểm tra log và trạng thái process:

```bash
docker logs --tail=200 orders-api
docker events --since 30m --filter container=orders-api
```

Restart count tăng có thể do process thoát và restart policy hoạt động; nó không tự nói nguyên nhân là lỗi ứng dụng, OOM, dependency hay thao tác vận hành. Kết hợp `ExitCode`, `OOMKilled`, `Error`, log và event để dựng timeline.

### 11. Kiểm tra health check

Nếu image/container có health check, `.State.Health` chứa status và lịch sử probe gần nhất:

```bash
docker inspect --format \
  '{{if .State.Health}}Health={{.State.Health.Status}} FailingStreak={{.State.Health.FailingStreak}}{{else}}Health=not-configured{{end}}' \
  orders-api
```

Health status thường có các giá trị `starting`, `healthy` hoặc `unhealthy`. Có thể đọc một số lần probe gần nhất:

```bash
docker inspect --format \
  '{{if .State.Health}}{{range .State.Health.Log}}{{println .Start .End .ExitCode .Output}}{{end}}{{end}}' \
  orders-api
```

Output của health check có thể chứa URL, header, response body hoặc thông tin nhạy cảm nếu script được viết không cẩn thận. Hãy thiết kế healthcheck chỉ trả thông tin tối thiểu và tránh ghi secret.

`unhealthy` không đồng nghĩa container đã dừng. Docker Engine ghi nhận trạng thái health, nhưng restart policy không mặc định restart container chỉ vì healthcheck thất bại trong khi process chính vẫn sống. Cần phân biệt health status với process status và cơ chế phục hồi của orchestrator.

### 12. Kiểm tra restart policy

Restart policy được lưu trong `.HostConfig.RestartPolicy`:

```bash
docker inspect --format \
  'Policy={{.HostConfig.RestartPolicy.Name}} MaxRetry={{.HostConfig.RestartPolicy.MaximumRetryCount}} RestartCount={{.RestartCount}}' \
  orders-api
```

Các policy thường gặp là `no`, `always`, `unless-stopped` và `on-failure`; `MaximumRetryCount` có ý nghĩa với `on-failure` khi được giới hạn số lần. Cần phân biệt policy Docker container với `deploy.restart_policy` trong mô hình Swarm/Deploy Specification.

Inspect cho biết policy của container object đã tạo, không phải nội dung file Compose mới nhất. Nếu vừa sửa YAML mà chưa recreate container, giá trị inspect có thể vẫn là policy cũ.

### 13. Kiểm tra giới hạn tài nguyên trong HostConfig

`HostConfig` chứa nhiều cấu hình runtime được áp dụng khi tạo container, trong đó có memory, CPU, PID và restart policy:

```bash
docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' \
  orders-api
```

Các số thường được biểu diễn theo đơn vị thấp:

- `Memory` và `MemoryReservation` thường tính bằng byte.
- `NanoCpus` biểu diễn CPU theo đơn vị nano-CPU; `1000000000` tương ứng một CPU.
- `CpuQuota` và `CpuPeriod` dùng để tính giới hạn CPU theo quota/period khi được cấu hình.
- `PidsLimit` là giới hạn số task/process nếu được đặt.

Giá trị `0` thường biểu thị không đặt giới hạn qua trường tương ứng, nhưng cần xem thêm các field liên quan và cgroup thực tế. Cấu hình CPU có thể được biểu diễn qua nhiều cơ chế; không chỉ nhìn một field rồi kết luận toàn bộ quota.

Inspect là cấu hình, còn `docker stats` là số liệu usage tại thời điểm quan sát. Hai loại thông tin trả lời câu hỏi khác nhau.

### 14. Kiểm tra security settings

Một số trường hữu ích khi kiểm tra cấu hình bảo mật:

```bash
docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  orders-api
```

Có thể kiểm tra namespace mode:

```bash
docker inspect --format \
  'Userns={{.HostConfig.UsernsMode}} Pid={{.HostConfig.PidMode}} Ipc={{.HostConfig.IpcMode}} Network={{.HostConfig.NetworkMode}} Cgroupns={{.HostConfig.CgroupnsMode}}' \
  orders-api
```

Với workload ứng dụng thông thường, rà soát `Privileged=false`, user non-root, capability tối thiểu, `ReadonlyRootfs=true` nếu hỗ trợ, `no-new-privileges` và security profile phù hợp. Tránh host PID/IPC/network namespace nếu không có lý do được phê duyệt.

Một số giá trị rỗng không có nghĩa là lớp bảo vệ bị tắt. Ví dụ, Docker trên Linux có thể áp dụng default seccomp profile mà không ghi một tùy chọn explicit trong `SecurityOpt`. User namespace remapping cũng có thể được cấu hình mặc định ở daemon dù `UsernsMode` của container rỗng. Đối chiếu `docker info`, daemon configuration và process state khi cần kết luận.

### 15. Kiểm tra mount và storage

`Mounts` liệt kê các filesystem được gắn vào container:

```bash
docker inspect --format \
  '{{range .Mounts}}{{printf "Type=%s Source=%s Destination=%s RW=%v\\n" .Type .Source .Destination .RW}}{{end}}' \
  orders-api
```

Các trường thường cần đọc:

- `Type`: thường là `bind`, `volume` hoặc `tmpfs`.
- `Source`: đường dẫn host hoặc tên/đường dẫn volume nguồn.
- `Destination`: đường dẫn trong container.
- `RW`: mount có quyền ghi hay không.
- `Propagation`: chế độ lan truyền mount đối với bind mount khi áp dụng.
- `Name` và `Driver`: thông tin volume khi mount type là volume.

Rà soát source/destination để phát hiện mount nhầm, mount quá rộng hoặc mount host path nhạy cảm. Mount một thư mục vào đường dẫn đã có nội dung trong image sẽ che khuất nội dung image tại mount point; điều này có thể khiến ứng dụng báo thiếu file sau khi triển khai.

Để xem storage driver và layer metadata:

```bash
docker inspect --format '{{json .GraphDriver}}' orders-api
```

`GraphDriver` phụ thuộc storage driver và phiên bản Docker. Không nên xây script phụ thuộc một đường dẫn nội bộ cụ thể của overlay filesystem nếu không có yêu cầu rõ ràng; dùng Docker volume/bind mount interface để quản lý dữ liệu.

### 16. Kiểm tra kích thước writable layer

Tùy chọn `--size` yêu cầu Docker tính thông tin kích thước cho container:

```bash
docker inspect --size --format \
  'Name={{.Name}} SizeRw={{.SizeRw}} SizeRootFs={{.SizeRootFs}}' \
  orders-api
```

- `SizeRw`: lượng dữ liệu được ghi vào writable layer của container.
- `SizeRootFs`: tổng kích thước filesystem root được báo cáo theo cách Docker tính, thường bao gồm nội dung image và writable layer.

Các số này không phải tổng dung lượng volume/bind mount. Dữ liệu ghi vào volume hoặc bind mount nằm ngoài writable layer của container. Tính kích thước có thể tốn thời gian hơn inspect thông thường tùy storage driver và số file; chỉ dùng khi cần.

### 17. Kiểm tra network và port mapping

`NetworkSettings` cung cấp thông tin network hiện tại:

```bash
docker inspect --format \
  'Ports={{json .NetworkSettings.Ports}} Networks={{json .NetworkSettings.Networks}}' \
  orders-api
```

Trong `.NetworkSettings.Networks`, có thể thấy network name, IP address, gateway, endpoint ID và một số thông tin liên quan. `.NetworkSettings.Ports` cho biết port binding giữa container và host khi được publish.

Ví dụ lấy địa chỉ IPv4 trên các network:

```bash
docker inspect --format \
  '{{range $name, $network := .NetworkSettings.Networks}}{{printf "%s IP=%s Gateway=%s\\n" $name $network.IPAddress $network.Gateway}}{{end}}' \
  orders-api
```

Không nên giả định container luôn có một IP cố định. IP có thể thay đổi khi container recreate hoặc network được tạo lại. Với user-defined network, các service thường nên giao tiếp bằng DNS/service name thay vì hard-code IP.

Để xem port mapping dễ đọc hơn, dùng:

```bash
docker port orders-api
```

`docker inspect` cho biết cấu hình mapping đã tạo; nó không chứng minh firewall, router hoặc security group bên ngoài cho phép client kết nối thành công.

### 18. Kiểm tra network mode và DNS

Network mode nằm trong `.HostConfig.NetworkMode`; network attachment thực tế nằm trong `.NetworkSettings.Networks`:

```bash
docker inspect --format \
  'NetworkMode={{.HostConfig.NetworkMode}} Networks={{json .NetworkSettings.Networks}}' \
  orders-api
```

Các trường hợp thường gặp:

- `bridge` hoặc tên user-defined bridge: container có network namespace riêng và gắn vào bridge network.
- `host`: container chia sẻ network namespace host trên nền tảng hỗ trợ.
- `none`: không gắn network thông thường.
- `container:<id>`: chia sẻ network namespace với container khác.
- Network do Compose tạo thường có tên project/network; không nhất thiết chuỗi mode là `bridge`.

Inspect cho biết network attachment và DNS configuration được lưu, nhưng không kiểm tra truy vấn DNS có thành công tại thời điểm đó. Nếu cần xác minh phân giải tên, dùng công cụ trong container hoặc một container chẩn đoán trên cùng network.

### 19. Kiểm tra port expose và published port

Phân biệt metadata `ExposedPorts` và host port mapping:

```bash
docker inspect --format \
  'Exposed={{json .Config.ExposedPorts}} Bindings={{json .HostConfig.PortBindings}} RuntimePorts={{json .NetworkSettings.Ports}}' \
  orders-api
```

- `Config.ExposedPorts` phản ánh metadata port khai báo trong image/container config; nó không tự mở host port.
- `HostConfig.PortBindings` ghi cấu hình host binding được yêu cầu khi tạo container.
- `NetworkSettings.Ports` phản ánh port mapping trong network settings hiện tại.

Nếu container không có host published port, service vẫn có thể truy cập từ container khác trên cùng network bằng container port. Không cần publish mọi port ra host.

### 20. Kiểm tra process bằng `docker top`

`docker inspect` không liệt kê đầy đủ process tree đang chạy. Dùng `docker top` để xem process trong container:

```bash
docker top orders-api
```

Có thể truyền format tùy hệ điều hành:

```bash
docker top orders-api -eo pid,ppid,user,args
```

`docker top` thường hiển thị PID host và thông tin process từ host, trong khi `docker exec ... ps` (nếu image có `ps`) nhìn từ môi trường container. Container tối giản có thể không cài `ps`; khi đó dùng `docker top` hoặc công cụ quan sát host.

Không xem `docker top` là thay thế inspect: một lệnh mô tả process hiện tại, lệnh kia mô tả object config/state của container.

### 21. Kết hợp inspect với logs, events và stats

Mỗi công cụ trả lời một câu hỏi khác nhau:

| Công cụ | Câu hỏi chính |
|---|---|
| `docker inspect` | Container được tạo với cấu hình nào và Docker ghi nhận state gì? |
| `docker logs` | Process đã ghi thông báo gì ra stdout/stderr? |
| `docker events` | Docker daemon đã ghi nhận sự kiện nào theo thời gian? |
| `docker stats` | Container đang dùng CPU, memory, network và block I/O bao nhiêu? |
| `docker top` | Process nào đang chạy trong container? |
| `docker compose ps` | Service/container thuộc Compose project đang ở trạng thái nào? |

Ví dụ một vòng điều tra:

```bash
# 1. Tìm container kể cả khi đã dừng
docker ps -a --filter name=orders-api

# 2. Đọc trạng thái và cấu hình liên quan
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}} Image={{.Config.Image}}' \
  orders-api

# 3. Đọc log process
docker logs --timestamps --tail=200 orders-api

# 4. Xem event gần thời điểm sự cố
docker events --since 30m --filter container=orders-api

# 5. Nếu container đang chạy, xem usage và process
docker stats --no-stream orders-api
docker top orders-api
```

Kết hợp timestamp trong inspect với log/event giúp dựng timeline. Nếu container đã bị xóa, inspect không còn truy cập được object; cần dựa vào log/event đã lưu, orchestrator metadata hoặc hệ thống observability tập trung.

### 22. Sử dụng `--filter` và `--type` đúng mục đích

`docker inspect` có `--type` để giới hạn loại object; việc lọc danh sách container thường thực hiện ở `docker ps` trước, rồi đưa ID vào inspect:

```bash
docker ps -aq --filter status=exited
docker inspect --type container $(docker ps -aq --filter status=exited)
```

Lệnh trên minh họa cách lấy container đã thoát và inspect chúng. Trong script, xử lý trường hợp danh sách rỗng trước khi gọi inspect để tránh lệnh thiếu đối số.

Không nhầm `docker inspect --type` với bộ lọc theo label/name của `docker ps`. `inspect` đọc object đã chọn; `ps --filter` chọn container theo điều kiện.

### 23. Đọc inspect trong script và automation

Đối với automation, ưu tiên format output ổn định và chỉ lấy trường cần thiết:

```bash
docker inspect --format \
  '{{.Id}}|{{.Name}}|{{.State.Status}}|{{.State.ExitCode}}|{{.RestartCount}}|{{.Config.Image}}' \
  orders-api
```

Nếu cần JSON cho pipeline:

```bash
docker inspect --format \
  '{{json .State}}' \
  orders-api
```

Các lưu ý:

- Kiểm tra exit code của Docker CLI; object không tồn tại hoặc daemon không truy cập được phải được xem là lỗi.
- Không giả định field optional luôn có mặt; dùng `if` trong Go template hoặc kiểm tra JSON ở bước xử lý.
- Khi inspect nhiều container, giữ ID/name gắn với từng kết quả để không ghép nhầm state.
- Không dùng output đã format cho người đọc làm API schema dài hạn nếu có thể dùng JSON và parser.
- Không ghi environment, secret, command-line credential hoặc toàn bộ object vào CI log.
- Đặt timeout và quyền truy cập Docker daemon phù hợp với pipeline.

Ví dụ template có điều kiện cho health:

```bash
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  orders-api
```

### 24. Bảo vệ dữ liệu nhạy cảm khi inspect

Người có quyền truy cập Docker daemon có thể đọc nhiều metadata container. `docker inspect` có thể làm lộ:

- Password, API token hoặc connection string trong `Config.Env`.
- Credential truyền nhầm trong `Entrypoint` hoặc `Cmd`.
- Internal hostname, IP, mount path và tên volume.
- Labels hoặc metadata chứa customer/project identifier.
- Đường dẫn host và cấu trúc thư mục nhạy cảm.

Nguyên tắc vận hành:

1. Cấp quyền Docker socket/daemon theo least privilege; quyền điều khiển daemon rootful thường tương đương quyền quản trị host rất lớn.
2. Dùng `--format` để chỉ xuất trường cần thiết.
3. Không dump toàn bộ inspect vào log CI, ticket hoặc chat công khai.
4. Không truyền secret qua command line hoặc environment nếu có cơ chế secret file/provider phù hợp.
5. Redact dữ liệu nhạy cảm trước khi lưu audit artifact.
6. Hạn chế quyền đọc artifact và thời gian lưu giữ.

Để xác minh secret đã được cấp, lưu trạng thái như `configured=true`, secret reference hoặc version ID; không in giá trị secret.

### 25. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `docker inspect` cho biết mọi thứ đang diễn ra theo thời gian thực | Nó là snapshot object; process metrics cần `stats`, `top` hoặc công cụ khác |
| File Compose đã sửa thì inspect tự thay đổi | Container hiện tại giữ cấu hình lúc được tạo; cần recreate để áp dụng thay đổi |
| `Config.ExposedPorts` nghĩa là host port đã mở | Expose là metadata; host publishing nằm trong port bindings/network settings |
| `OOMKilled=true` chứng minh container vượt memory limit | Cần đối chiếu cgroup counters và kernel log để phân biệt memcg/global OOM |
| `ExitCode=137` luôn là OOM | Đây là dấu hiệu `SIGKILL`, có thể do nhiều nguyên nhân |
| `SecurityOpt=[]` nghĩa seccomp bị tắt | Runtime có thể áp dụng default seccomp profile |
| `SizeRw` bao gồm volume | SizeRw là writable layer, không phải dữ liệu volume/bind mount |
| Container không có IP nên không có network | Network mode host/none hoặc trạng thái chưa attach có cách thể hiện khác nhau; xem cả HostConfig và NetworkSettings |
| Inspect output có thể chia sẻ thoải mái | Environment, command, mount path và labels có thể chứa thông tin nhạy cảm |

### 26. Quy trình thực hành: kiểm tra một container lỗi

Giả sử service `orders-api` không nhận request sau lần triển khai gần nhất. Có thể điều tra theo trình tự:

**Bước 1 — Xác định container và trạng thái.**

```bash
docker ps -a --filter name=orders-api
docker inspect --format \
  'ID={{.Id}} Created={{.Created}} Status={{.State.Status}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}} Exit={{.State.ExitCode}}' \
  orders-api
```

**Bước 2 — Xác nhận image và command.**

```bash
docker inspect --format \
  'Image={{.Config.Image}} User={{.Config.User}} Workdir={{.Config.WorkingDir}}' \
  orders-api
```

**Bước 3 — Kiểm tra network và port mapping.**

```bash
docker inspect --format \
  'NetworkMode={{.HostConfig.NetworkMode}} Ports={{json .NetworkSettings.Ports}} Networks={{json .NetworkSettings.Networks}}' \
  orders-api
```

**Bước 4 — Kiểm tra mount.**

```bash
docker inspect --format \
  '{{range .Mounts}}{{printf "%s %s -> %s rw=%v\\n" .Type .Source .Destination .RW}}{{end}}' \
  orders-api
```

**Bước 5 — Kiểm tra resource và restart.**

```bash
docker inspect --format \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}} Restart={{.HostConfig.RestartPolicy.Name}} Count={{.RestartCount}} OOM={{.State.OOMKilled}}' \
  orders-api
```

**Bước 6 — Đọc log và event theo thời điểm.**

```bash
docker logs --timestamps --tail=200 orders-api
docker events --since 30m --filter container=orders-api
```

Sau khi thu thập, so sánh cấu hình với phiên bản Compose/image đã triển khai. Nếu container đang dùng cấu hình cũ, xác định thay đổi cần áp dụng rồi recreate theo quy trình release. Nếu cấu hình đúng, tiếp tục kiểm tra process, dependency, network, resource metrics và log ứng dụng.

### 27. Checklist khi đọc `docker inspect`

- [ ] Chọn đúng container bằng name hoặc ID; kiểm tra cả container đã dừng.
- [ ] Ghi lại `Id`, `Created`, image ID/digest và thời điểm chạy.
- [ ] Kiểm tra `.Config.Image`, `.Config.User`, `Entrypoint`, `Cmd` và `WorkingDir`.
- [ ] Không dump `.Config.Env` hoặc command có thể chứa secret.
- [ ] Kiểm tra `.State.Status`, `ExitCode`, `Error`, `OOMKilled`, `StartedAt`, `FinishedAt`.
- [ ] Kiểm tra `RestartCount` và `RestartPolicy`.
- [ ] Kiểm tra health status nếu healthcheck được cấu hình.
- [ ] Đối chiếu memory/CPU/PID settings trong `.HostConfig`.
- [ ] Rà `Privileged`, capabilities, security options và namespace modes.
- [ ] Kiểm tra từng mount source/destination/RW và device request.
- [ ] Kiểm tra network mode, IP attachment và port bindings.
- [ ] Dùng `docker stats`, `logs`, `events` và `top` cho các câu hỏi runtime tương ứng.
- [ ] Dùng `--format` hoặc JSON đã lọc để lưu audit, không chia sẻ toàn bộ inspect output.
- [ ] Sau khi sửa Compose, xác nhận container đã được recreate bằng ID/Created mới và inspect lại.

`docker inspect` là công cụ đọc cấu hình và trạng thái mà Docker Engine lưu cho một container. Bắt đầu bằng ID/name và nhóm trường phù hợp: `.Config` cho image/process metadata, `.HostConfig` cho chính sách runtime, `.State` cho vòng đời, `.Mounts` cho filesystem và `.NetworkSettings` cho network. Dùng `--format` để truy xuất có chọn lọc, rồi kết hợp `logs`, `events`, `stats` và `top` để hiểu diễn biến thực tế. Khi kiểm tra đúng object, đúng thời điểm và bảo vệ các trường nhạy cảm, inspect giúp chẩn đoán cấu hình sai, container restart, lỗi mount hoặc network một cách có hệ thống.
