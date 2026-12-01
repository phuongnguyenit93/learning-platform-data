# Liệt kê container và đọc các trạng thái created, running, exited

> **Chương:** Chạy container và quản lý vòng đời tiến trình

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi vận hành, việc biết container nào đang chạy, container nào mới được tạo và container nào đã kết thúc là thao tác cơ bản để kiểm tra triển khai, điều tra lỗi và dọn dẹp tài nguyên.

Docker cung cấp lệnh `docker ps` (cũng có dạng đầy đủ `docker container ls`) để liệt kê container. Kết hợp tùy chọn hiển thị tất cả, bộ lọc, định dạng đầu ra và `docker inspect`, người vận hành có thể đọc trạng thái một cách nhất quán. Ba trạng thái trọng tâm trong bài là **created**, **running** và **exited**.

## 1. Container là đối tượng có vòng đời riêng

Image là mẫu chỉ đọc dùng để tạo container. Khi tạo container, Docker tạo một đối tượng có cấu hình riêng, filesystem có lớp ghi, thông tin mạng, mount, giới hạn tài nguyên và trạng thái vòng đời. Khi container chạy, runtime khởi động tiến trình chính được khai báo trong image hoặc được truyền khi tạo container.

Vòng đời cơ bản có thể hình dung như sau:

```mermaid
flowchart TD
    I["Image"] --> C["docker create"]
    C --> CR["created"]
    CR --> S["docker start"]
    S --> R["running"]
    R --> X["exited"]
    X --> S
    CR --> D["docker rm"]
    X --> D
    R --> T["docker stop"]
    T --> X
```

Container có thể được khởi động lại sau khi đã exited. Khi tiến trình chính kết thúc, container không tự động biến mất; đối tượng container và metadata thường vẫn còn để người vận hành xem log, mã thoát, cấu hình hoặc khởi động lại. Container chỉ bị xóa khi có thao tác remove, chính sách tự xóa hoặc một công cụ quản lý thực hiện dọn dẹp.

Trạng thái của container mô tả vòng đời tiến trình chính ở tầng container engine. Nó không thay thế việc kiểm tra ứng dụng có phục vụ tốt hay không. Ví dụ, một tiến trình web có thể vẫn ở trạng thái running nhưng không phản hồi request; trạng thái ứng dụng cần được quan sát thêm bằng health check, log và phép kiểm tra chức năng.

## 2. Ba trạng thái created, running và exited

### 2.1. created — đã tạo, chưa khởi chạy

Container ở trạng thái `created` sau khi Docker đã tạo đối tượng container nhưng chưa khởi chạy tiến trình chính. Cấu hình và thông tin cần thiết cho lần chạy đã được lưu, nhưng ứng dụng chưa thực thi.

Có thể tạo container mà chưa chạy bằng `docker create`:

```bash
docker create --name lifecycle-demo alpine:3.20 sh -c 'while true; do sleep 3600; done'
```

Kiểm tra:

```bash
docker ps -a --filter "name=lifecycle-demo"
docker inspect --format 'status={{.State.Status}} pid={{.State.Pid}}' lifecycle-demo
```

Kết quả mong đợi có trạng thái `Created` trong cột STATUS và `State.Status` là `created`. PID của tiến trình chính thường là `0`, vì container chưa được start.

Trạng thái này hữu ích khi muốn chuẩn bị container trước, sau đó kiểm tra cấu hình hoặc quyết định thời điểm khởi chạy. Một container created có thể được start bằng `docker start` hoặc xóa bằng `docker rm`.

### 2.2. running — tiến trình chính đang chạy

Container chuyển sang `running` khi tiến trình chính đã được khởi chạy và chưa kết thúc. Với container đang chạy, Docker hiển thị trạng thái trong danh sách mặc định:

```bash
docker start lifecycle-demo
docker ps
```

Kiểm tra chi tiết:

```bash
docker inspect --format 'status={{.State.Status}} running={{.State.Running}} pid={{.State.Pid}} started={{.State.StartedAt}}' lifecycle-demo
```

Một container running có PID host của tiến trình chính. PID này hữu ích khi kiểm tra process table, namespace và cgroup từ máy chủ Linux.

Cần phân biệt running với healthy. Running chỉ cho biết tiến trình chính chưa kết thúc theo góc nhìn container engine. Nếu image khai báo health check, Docker còn theo dõi trạng thái sức khỏe riêng như `starting`, `healthy` hoặc `unhealthy`. Một container có thể đang running nhưng unhealthy vì ứng dụng không đáp ứng phép kiểm tra.

### 2.3. exited — tiến trình chính đã kết thúc

Container chuyển sang `exited` khi tiến trình chính kết thúc. Nguyên nhân có thể là ứng dụng hoàn thành công việc, tự thoát do lỗi, nhận tín hiệu dừng hoặc bị kernel kết thúc.

Ví dụ tạo một container chạy lệnh ngắn rồi thoát:

```bash
docker run --name job-once alpine:3.20 sh -c 'echo "job completed"; exit 7'
```

Sau khi lệnh kết thúc, xem container:

```bash
docker ps -a --filter "name=job-once"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}} finished={{.State.FinishedAt}}' job-once
```

Ở ví dụ trên, tiến trình trả mã thoát `7`, vì vậy trạng thái container là exited và `State.ExitCode` phản ánh mã đó. Mã `0` thường biểu thị tiến trình kết thúc thành công theo quy ước chương trình; mã khác `0` thường cho biết có lỗi hoặc một kết quả đặc biệt. Ý nghĩa cụ thể phụ thuộc ứng dụng.

Container exited vẫn có thể xem log và cấu hình:

```bash
docker logs job-once
docker inspect job-once
```

Có thể khởi chạy lại container đã exited bằng `docker start job-once`. Docker chạy lại cấu hình command/entrypoint đã lưu cho container; nếu lệnh luôn kết thúc ngay, container sẽ nhanh chóng quay lại exited.

## 3. Vì sao docker ps không hiển thị mọi container?

Mặc định, `docker ps` chỉ liệt kê container đang chạy. Đây là lựa chọn tiện lợi để kiểm tra workload hiện hoạt, nhưng có thể khiến người mới nghĩ rằng container đã dừng hoặc mới tạo bị mất.

Dùng `-a` hoặc `--all` để hiển thị mọi container, bao gồm created, running, exited và những trạng thái khác:

```bash
# Chỉ hiển thị container đang chạy
docker ps

# Hiển thị tất cả container, kể cả đã dừng
docker ps -a

# Cú pháp đầy đủ tương đương
docker container ls --all
```

Có thể chỉ lấy ID:

```bash
docker ps -aq
```

Lệnh này hữu ích khi kết hợp với script, nhưng không nên truyền danh sách ID vào lệnh xóa nếu chưa lọc và xác nhận đúng đối tượng.

Cột STATUS trong danh sách là chuỗi dễ đọc dành cho con người, ví dụ:

```text
CONTAINER ID   IMAGE       COMMAND                  CREATED          STATUS                     PORTS     NAMES
a1b2c3d4e5f6   alpine      "sh -c 'while true…'"   2 minutes ago    Up 2 minutes                         lifecycle-demo
b2c3d4e5f6a1   alpine      "sh -c 'exit 7'"        1 minute ago     Exited (7) 1 minute ago              job-once
c3d4e5f6a1b2   nginx       "/docker-entrypoint…"   30 seconds ago   Created                              web-pending
```

Đây là dữ liệu minh họa. Thời gian và cách rút gọn COMMAND thay đổi theo container thực tế. Để đọc trạng thái bằng script, nên dùng bộ lọc hoặc trường có cấu trúc từ `docker inspect`, thay vì phân tích chuỗi STATUS hiển thị.

## 4. Lọc container theo trạng thái

`docker ps` hỗ trợ bộ lọc `status` để chọn trạng thái vòng đời. Có thể dùng cùng `-a` để tìm cả container đã dừng.

Liệt kê container đang chạy:

```bash
docker ps --filter "status=running"
```

Liệt kê container mới tạo nhưng chưa chạy:

```bash
docker ps -a --filter "status=created"
```

Liệt kê container đã kết thúc:

```bash
docker ps -a --filter "status=exited"
```

Liệt kê container exited có mã thoát bằng `0`:

```bash
docker ps -a --filter "status=exited" --filter "exited=0"
```

Tìm container exited có mã thoát `7`:

```bash
docker ps -a --filter "status=exited" --filter "exited=7"
```

Bộ lọc `status` chọn trạng thái container; bộ lọc `exited` chọn mã thoát. Có thể kết hợp với các bộ lọc khác như tên hoặc label:

```bash
docker ps -a --filter "status=running" --filter "name=api"
docker ps -a --filter "status=exited" --filter "label=org.example.project=catalog"
```

Các bộ lọc khác nhau được kết hợp để thu hẹp kết quả. Khi dùng nhiều giá trị cho cùng một khóa filter, cách kết hợp có thể theo logic OR tùy bộ lọc; hãy đọc trợ giúp của lệnh hoặc kiểm tra kết quả thực tế nếu script phụ thuộc vào quy tắc đó.

Có thể xem danh sách các tùy chọn được hỗ trợ trên phiên bản Docker đang cài:

```bash
docker ps --help
```

Không nên nhầm bộ lọc `status` của container với `health`. `health=healthy` hoặc `health=unhealthy` là trạng thái health check, nếu image hoặc cấu hình container có khai báo health check.

## 5. Đọc đầu ra docker ps

`docker ps -a` thường hiển thị các cột:

| Cột | Ý nghĩa |
|---|---|
| CONTAINER ID | ID rút gọn của container |
| IMAGE | Image được dùng để tạo container |
| COMMAND | Lệnh chính, có thể được rút gọn |
| CREATED | Thời điểm đối tượng container được tạo |
| STATUS | Trạng thái vòng đời và thời gian liên quan |
| PORTS | Các cổng được publish hoặc ánh xạ |
| NAMES | Tên container |

Cột STATUS cần được đọc cẩn thận:

- `Created`: container đã được tạo, chưa chạy.
- `Up 5 minutes`: container đang running trong khoảng thời gian hiển thị.
- `Exited (0) 2 minutes ago`: tiến trình chính đã kết thúc với mã thoát 0.
- `Exited (1) 2 minutes ago`: tiến trình chính đã kết thúc với mã thoát 1.
- `Restarting (1) 10 seconds ago`: runtime đang thực hiện chính sách khởi động lại sau khi tiến trình kết thúc.
- `Paused`: container đang tạm dừng.
- `Dead`: container ở trạng thái lỗi nghiêm trọng trong quản lý vòng đời.

Docker có các trạng thái khác ngoài ba trạng thái trọng tâm như `restarting`, `paused`, `removing` và `dead`. Khi điều tra, không nên ép mọi giá trị STATUS vào ba nhóm created/running/exited.

### 5.1. Hiển thị cột theo nhu cầu

Dùng `--format` để chọn thông tin và tạo bảng dễ đọc:

```bash
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}'
```

Có thể hiển thị thêm label:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Labels}}'
```

Một số placeholder thường dùng gồm `.ID`, `.Image`, `.Command`, `.CreatedAt`, `.RunningFor`, `.Ports`, `.Status`, `.Size`, `.Names`, `.Labels`, `.Mounts` và `.Networks`. Tập placeholder cụ thể phụ thuộc phiên bản Docker; xem `docker ps --help` để kiểm tra.

### 5.2. Hiển thị ID đầy đủ

Mặc định Docker rút gọn container ID để dễ đọc. Dùng `--no-trunc` để xem ID và command đầy đủ:

```bash
docker ps -a --no-trunc
```

ID đầy đủ hữu ích khi đối chiếu log, sự kiện, API hoặc thông tin hệ thống. Trong thao tác hàng ngày, tên container thường dễ nhớ hơn.

## 6. Đọc trạng thái chi tiết bằng docker inspect

`docker ps` phù hợp để xem nhanh nhiều container. Khi cần kiểm tra một container cụ thể, `docker inspect` trả về cấu hình và trạng thái có cấu trúc.

Xem trạng thái cơ bản:

```bash
docker inspect --format '{{.State.Status}}' lifecycle-demo
```

Xem nhiều trường của State:

```bash
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} Restarting={{.State.Restarting}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}' lifecycle-demo
```

Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `.State.Status` | Trạng thái vòng đời dạng chuỗi |
| `.State.Running` | Boolean cho biết tiến trình container đang chạy |
| `.State.Paused` | Boolean cho biết container đang tạm dừng |
| `.State.Restarting` | Boolean cho biết container đang trong quá trình restart |
| `.State.ExitCode` | Mã thoát của lần chạy gần nhất |
| `.State.Error` | Thông tin lỗi khởi chạy nếu có |
| `.State.OOMKilled` | Cho biết container có bị kết thúc do OOM hay không |
| `.State.Pid` | PID host của tiến trình chính khi đang chạy |
| `.State.StartedAt` | Thời điểm lần chạy bắt đầu |
| `.State.FinishedAt` | Thời điểm lần chạy kết thúc |

`ExitCode` có ý nghĩa nhất sau khi tiến trình đã kết thúc. Với container chưa từng chạy, không nên diễn giải giá trị mặc định như kết quả của một lần thực thi. Các trường thời gian cũng có thể mang giá trị zero nếu container chưa start hoặc chưa có lần chạy tương ứng.

Có thể xem JSON đầy đủ:

```bash
docker inspect lifecycle-demo
```

Hoặc chỉ lấy đối tượng State:

```bash
docker inspect --format '{{json .State}}' lifecycle-demo
```

Dùng `inspect` để lấy dữ liệu máy đọc được sẽ ổn định hơn việc viết script phân tích cột STATUS, vốn được thiết kế để hiển thị cho con người.

## 7. Trạng thái running không đồng nghĩa ứng dụng khỏe mạnh

Container engine biết tiến trình chính còn chạy hay đã thoát. Nó không mặc nhiên biết ứng dụng có xử lý đúng yêu cầu hay không.

Nếu image có khai báo `HEALTHCHECK`, Docker thực hiện phép kiểm tra theo chu kỳ và ghi nhận health status. Các trạng thái health thường gồm:

- `starting`: chưa đủ lần kiểm tra để xác định kết quả ổn định.
- `healthy`: phép kiểm tra thành công.
- `unhealthy`: phép kiểm tra thất bại theo ngưỡng đã cấu hình.

Ví dụ Dockerfile:

```dockerfile
FROM nginx:stable
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD curl -f http://localhost/ || exit 1
```

Image thực tế cần có công cụ `curl`; nếu image nền không có, hãy dùng công cụ kiểm tra phù hợp được cài đặt trong image. Có thể xem health state bằng:

```bash
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' web-demo
```

Một container có thể có `State.Status=running` nhưng `State.Health.Status=unhealthy`. Điều đó cho biết tiến trình chính vẫn chạy nhưng phép kiểm tra ứng dụng không đạt. Khi ấy, kiểm tra log ứng dụng, health check log, network, dependency và tài nguyên.

Lệnh `docker ps` có thể thêm thông tin `(healthy)` hoặc `(unhealthy)` vào cột STATUS khi health check được cấu hình. Hãy xem `.State.Health` trong inspect nếu cần biết kết quả từng lần kiểm tra.

## 8. Theo dõi exit code và nguyên nhân container kết thúc

Exit code là kết quả mà tiến trình chính trả về cho hệ điều hành. Khi container exited, Docker lưu mã này trong `.State.ExitCode`.

Một số ví dụ:

| Exit code | Cách diễn giải thường gặp |
|---|---|
| `0` | Tiến trình kết thúc theo quy ước thành công |
| `1` | Lỗi chung theo quy ước của ứng dụng |
| `2` | Có thể biểu thị cách dùng sai hoặc lỗi tham số tùy chương trình |
| `137` | Thường tương ứng với việc tiến trình nhận SIGKILL; có thể do OOM hoặc bị kết thúc cưỡng bức |
| `143` | Thường tương ứng với SIGTERM |

Không thể kết luận nguyên nhân chỉ từ exit code. Ví dụ `137` không tự chứng minh container bị OOM. Hãy kết hợp `.State.OOMKilled`, log, sự kiện Docker, thông tin cgroup và log kernel để xác định.

Xem mã thoát, OOM flag và thời gian kết thúc:

```bash
docker inspect --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} FinishedAt={{.State.FinishedAt}} Error={{.State.Error}}' job-once
```

Xem log:

```bash
docker logs --timestamps job-once
```

Có thể dùng `docker wait` để đợi container kết thúc và in mã thoát:

```bash
docker wait job-once
```

`docker wait` sẽ chờ nếu container vẫn đang chạy. Dùng nó trong script khi cần đồng bộ với tiến trình kết thúc, nhưng không chạy nó như một lệnh kiểm tra nhanh đối với container có thể chạy lâu.

Nếu nghi ngờ OOM, đối chiếu `OOMKilled`, giới hạn memory trong cấu hình Docker, cgroup memory events và log kernel. Ứng dụng cũng có thể tự thoát do cấu hình sai, dependency không sẵn sàng, lỗi khởi tạo hoặc lệnh command hoàn tất bình thường.

## 9. Các thao tác chuyển trạng thái thường dùng

| Lệnh | Tác dụng | Trạng thái thường thấy sau thao tác |
|---|---|---|
| `docker create` | Tạo container chưa chạy | created |
| `docker start` | Khởi chạy container đã tạo hoặc đã dừng | running, hoặc exited nếu command kết thúc ngay |
| `docker stop` | Gửi tín hiệu dừng và chờ grace period | exited |
| `docker restart` | Dừng rồi khởi động lại container | running hoặc exited tùy ứng dụng |
| `docker pause` | Tạm dừng các tiến trình container | paused |
| `docker unpause` | Tiếp tục tiến trình đã pause | running |
| `docker rm` | Xóa container đã dừng | Không còn trong danh sách |
| `docker rm -f` | Buộc dừng và xóa container | Không còn trong danh sách |

Ví dụ dừng rồi khởi chạy lại:

```bash
docker stop lifecycle-demo
docker ps -a --filter "name=lifecycle-demo"
docker start lifecycle-demo
docker ps --filter "name=lifecycle-demo"
```

`docker stop` thường gửi `SIGTERM` đến tiến trình chính, chờ thời gian grace period, sau đó gửi `SIGKILL` nếu tiến trình chưa dừng. Có thể chỉ định thời gian chờ bằng `--time`. Ứng dụng nên xử lý tín hiệu dừng để đóng kết nối và giải phóng tài nguyên.

Một container exited có thể được start lại với cấu hình đã lưu. Nếu cần thay đổi image, command, port hoặc phần lớn cấu hình tạo container, thông thường cần tạo container mới từ cấu hình mong muốn. `docker start` không phải lệnh cập nhật cấu hình container.

Không nên xóa container trước khi đã thu thập log, exit code hoặc dữ liệu cần điều tra. Khi xóa container, dữ liệu ở lớp ghi của container mất đi; dữ liệu trong volume có vòng đời riêng và cần được quản lý theo chính sách lưu trữ.

## 10. Restart policy và trạng thái restarting

Docker hỗ trợ restart policy để tự khởi động lại container sau khi tiến trình kết thúc. Các lựa chọn thường dùng:

- `no`: không tự động restart.
- `on-failure`: restart khi tiến trình kết thúc với mã khác `0`; có thể giới hạn số lần thử.
- `always`: luôn restart theo chính sách Docker, kể cả khi tiến trình kết thúc.
- `unless-stopped`: restart khi Docker daemon hoặc host khởi động lại, trừ khi container đã được dừng có chủ đích theo cách chính sách ghi nhận.

Ví dụ:

```bash
docker run -d --name worker-retry --restart on-failure:5 alpine:3.20 sh -c 'exit 1'
```

Nếu tiến trình liên tục thoát và chính sách restart còn thử lại, container có thể xuất hiện trạng thái `restarting`. Khi xem `docker ps`, cần phân biệt restarting với running hoặc exited. Trạng thái này cho biết runtime đang xử lý việc khởi động lại; nó không khẳng định ứng dụng đã sẵn sàng.

Kiểm tra restart policy:

```bash
docker inspect --format 'RestartPolicy={{.HostConfig.RestartPolicy.Name}} MaxRetry={{.HostConfig.RestartPolicy.MaximumRetryCount}} RestartCount={{.RestartCount}} Status={{.State.Status}}' worker-retry
```

Nếu container restart liên tục, kiểm tra log, exit code, cấu hình command, biến môi trường, mount, dependency và health check. Restart policy không sửa được lỗi gốc; nó chỉ quyết định runtime sẽ phản ứng thế nào sau khi tiến trình kết thúc.

## 11. Tự xóa container và ảnh hưởng đến việc quan sát

Tùy chọn `--rm` yêu cầu Docker tự xóa container sau khi tiến trình kết thúc:

```bash
docker run --rm alpine:3.20 echo "one-time task"
```

Cách này hữu ích cho lệnh ngắn hoặc tác vụ tạm thời. Tuy nhiên, sau khi container bị xóa, nó không còn xuất hiện trong `docker ps -a`; người vận hành không thể dùng `docker inspect` để xem trạng thái hoặc mã thoát của chính đối tượng đã bị xóa.

Khi học cách đọc vòng đời, hãy tạo container không có `--rm`, quan sát trạng thái exited và thu thập log trước. Chỉ bật tự xóa khi đã quyết định không cần lưu metadata container sau khi kết thúc.

Đối với dữ liệu cần tồn tại qua nhiều lần chạy, dùng volume hoặc hệ thống lưu trữ phù hợp. `--rm` xóa đối tượng container; không nên coi lớp ghi của container là nơi lưu dữ liệu lâu dài.

## 12. Quy trình thực hành: tạo và quan sát ba trạng thái

Thực hiện bài lab sau trên Docker Engine Linux hoặc Docker Desktop đã khởi động. Các tên trong ví dụ là tên dành riêng cho bài thực hành; nếu dùng engine chung, hãy thêm mã người học để tránh trùng.

### Bước 1: Tạo container ở trạng thái created

```bash
docker create --name lifecycle-created-lab alpine:3.20 sh -c 'while true; do sleep 3600; done'
docker ps -a --filter "name=lifecycle-created-lab"
docker inspect --format '{{.State.Status}}' lifecycle-created-lab
```

Ghi lại trạng thái. Kết quả mong đợi là `created`.

### Bước 2: Khởi chạy và xác nhận running

```bash
docker start lifecycle-created-lab
docker ps --filter "name=lifecycle-created-lab"
docker inspect --format 'Status={{.State.Status}} PID={{.State.Pid}} StartedAt={{.State.StartedAt}}' lifecycle-created-lab
```

Kết quả mong đợi là `running` và PID khác `0`.

### Bước 3: Dừng và xác nhận exited

```bash
docker stop --time 10 lifecycle-created-lab
docker ps -a --filter "name=lifecycle-created-lab"
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} FinishedAt={{.State.FinishedAt}}' lifecycle-created-lab
```

Kết quả mong đợi là `exited`. Mã thoát thực tế phụ thuộc cách tiến trình xử lý tín hiệu dừng.

### Bước 4: Tạo tác vụ kết thúc với mã thoát khác 0

```bash
docker run --name lifecycle-failed-lab alpine:3.20 sh -c 'echo "simulate failure"; exit 7'
docker ps -a --filter "name=lifecycle-failed-lab"
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' lifecycle-failed-lab
docker logs lifecycle-failed-lab
```

Kết quả mong đợi là container exited, exit code `7` và log có dòng thông báo. Quan sát cách Docker giữ metadata sau khi tiến trình chính đã kết thúc.

### Bước 5: Lọc theo trạng thái và đối chiếu kết quả

```bash
docker ps -a --filter "status=created"
docker ps -a --filter "status=running"
docker ps -a --filter "status=exited"
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Image}}'
```

Đối chiếu từng container với kết quả `docker inspect`. Ghi lại trạng thái, PID, exit code và thời điểm kết thúc nếu có.

### Bước 6: Thu dọn tài nguyên thực hành

Sau khi đã thu thập kết quả:

```bash
docker rm lifecycle-created-lab lifecycle-failed-lab
```

Container đầu tiên đang exited sau bước 3 nên có thể xóa trực tiếp. Nếu container vẫn đang chạy, hãy stop trước khi remove. Không dùng `-f` nếu chưa hiểu tác động của việc buộc dừng container.

## 13. Các lỗi thường gặp khi đọc trạng thái

**Không thấy container vừa tạo trong `docker ps`.** Lệnh mặc định chỉ liệt kê container running. Dùng `docker ps -a` hoặc `docker container ls -a`.

**Container vừa start đã chuyển sang exited.** Kiểm tra command/entrypoint. Container kết thúc khi tiến trình chính kết thúc; một lệnh in thông báo rồi thoát không tạo ra dịch vụ chạy nền.

**Container running nhưng ứng dụng không truy cập được.** Kiểm tra health check, log, cổng publish, network, dependency và mức sử dụng tài nguyên. Running chỉ phản ánh tiến trình chính chưa kết thúc.

**Container exited nhưng không biết nguyên nhân.** Xem `.State.ExitCode`, `.State.Error`, `.State.OOMKilled`, log và sự kiện liên quan. Exit code không đủ để xác định nguyên nhân một cách độc lập.

**Container biến mất sau khi kết thúc.** Kiểm tra có dùng `--rm` hay công cụ quản lý có chính sách tự xóa không. Nếu container đã bị remove, metadata của đối tượng không còn để inspect.

**Container ở trạng thái restarting.** Kiểm tra restart policy, log và mã thoát. Ứng dụng có thể đang kết thúc lặp lại ngay sau mỗi lần khởi động.

**Lệnh `docker start` không thay đổi cấu hình command.** Start chạy lại cấu hình đã lưu của container. Muốn đổi command, image hoặc cấu hình tạo container, hãy tạo đối tượng mới.

**Đọc STATUS bằng script cho kết quả không ổn định.** STATUS là chuỗi trình bày cho con người. Dùng `docker inspect --format` để đọc `.State.Status`, `.State.ExitCode` và các trường boolean.

## 14. Kết luận

`docker ps` hiển thị container đang chạy; `docker ps -a` bổ sung các container đã tạo hoặc đã kết thúc. Trạng thái `created` cho biết đối tượng đã được chuẩn bị nhưng tiến trình chính chưa chạy, `running` cho biết tiến trình chính đang hoạt động và `exited` cho biết tiến trình đó đã kết thúc. Những trạng thái khác như restarting, paused và dead cũng cần được nhận diện khi điều tra.

Khi vận hành, hãy lọc danh sách theo trạng thái, dùng `docker inspect` để đọc State và exit code, kiểm tra log trước khi xóa container, đồng thời phân biệt running với health status của ứng dụng. Quy trình này giúp người học hiểu vòng đời container và đưa ra quyết định start, stop, restart hoặc remove dựa trên dữ liệu quan sát được.

