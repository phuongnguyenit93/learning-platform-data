# Chính sách khởi động lại: no, on-failure, always và unless-stopped

## 1. Vì sao container cần chính sách khởi động lại?

Trong Docker, container có thể dừng vì tiến trình chính kết thúc, ứng dụng gặp lỗi, bị hết bộ nhớ, người vận hành chủ động dừng hoặc Docker daemon được khởi động lại. Nếu mỗi lần tiến trình dừng đều phải có người chạy `docker start`, một dịch vụ web hoặc worker xử lý hàng đợi có thể bị gián đoạn lâu hơn cần thiết. **Restart policy** là cấu hình để Docker Engine quyết định *có nên tự khởi động lại container hay không* trong những tình huống nhất định.

Trong chương **Cấu hình chạy** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chính sách restart kết nối trực tiếp với kiến thức về Docker Engine và vòng đời container. Khi đóng gói ứng dụng bằng Dockerfile/BuildKit, triển khai bằng Compose, kiểm soát tài nguyên hay xử lý sự cố vận hành, cần biết hành vi khởi động lại do Docker daemon quyết định và những trường hợp ứng dụng vẫn cần cơ chế phục hồi riêng.

Bài học tập trung vào **bốn chính sách của Docker Engine dành cho container độc lập**:

- `no`: không tự khởi động lại.
- `on-failure`: tự khởi động lại khi tiến trình kết thúc với mã lỗi khác 0; có thể giới hạn số lần thử.
- `always`: cố gắng duy trì container được chạy lại khi dừng, gồm trường hợp daemon khởi động lại theo quy tắc của Docker.
- `unless-stopped`: gần giống `always` nhưng tôn trọng trạng thái dừng có chủ đích qua lần khởi động lại daemon.

> **Lưu ý về thuật ngữ:** `docker restart ten-container` là một **lệnh do người vận hành chủ động gọi** để dừng rồi khởi chạy lại container. Nó khác với `--restart=...` là **chính sách tự động** được gắn vào cấu hình container.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt đúng bốn chính sách khi tiến trình thoát thành công, gặp lỗi hoặc bị dừng thủ công.
2. Chọn chính sách phù hợp cho dịch vụ chạy lâu dài, batch job, container thử nghiệm và môi trường cần bảo trì.
3. Cấu hình lúc `docker run`/`docker create`, thay đổi bằng `docker update` và khai báo trong Docker Compose.
4. Kiểm tra trạng thái, số lần restart, exit code, log và phát hiện tình trạng container liên tục crash.
5. Nắm giới hạn của restart policy đối với ứng dụng `unhealthy`, dữ liệu, tài nguyên và sự cố hạ tầng.

## 2. Restart policy nằm ở đâu trong vòng đời container?

Docker Engine nhận các yêu cầu tạo/khởi động container từ Docker CLI hoặc SDK qua Docker API. **Restart policy thuộc cấu hình container mà daemon quản lý**, không phải vòng lặp trong shell của ứng dụng.

Khi một container đang chạy, tiến trình chính (PID 1 trong Linux container) có thể kết thúc. Daemon quan sát kết quả thực thi và chính sách đã lưu để quyết định có lên lịch khởi động lại container hay giữ trạng thái `exited`.

```mermaid
flowchart TD
  A["Container đã được start và được Docker theo dõi"] --> B{"Tiến trình chính kết thúc?"}
  B -->|Không| C["Container tiếp tục running"]
  B -->|Có| D["Docker xét exit code, nguyên nhân dừng và restart policy"]
  D -->|Không cần restart| E["Container ở trạng thái exited"]
  D -->|Cần restart| F["Docker thử khởi động lại"]
  F --> G{"Start thành công?"}
  G -->|Có| A
  G -->|Không hoặc đã hết số lần thử| H["Kiểm tra trạng thái, sự kiện và log"]
```

Để tránh hiểu sai cơ chế, có ba điều kiện quan trọng:

- **Container phải được khởi động và được daemon giám sát thành công.** Tài liệu Docker Engine mô tả mốc khoảng **10 giây chạy thành công** trước khi restart policy có hiệu lực đầy đủ. Vì vậy, một container lỗi ở giai đoạn rất sớm không nhất thiết được thử lại đúng như bạn hình dung; cần xác nhận hành vi trên phiên bản Engine thực tế.
- **Tác động của dừng thủ công khác với việc tiến trình tự thoát.** Lệnh `docker stop` là tín hiệu có chủ đích của người vận hành. Docker tránh lập tức tự chạy lại container chỉ vì đã đặt `always`; chính sách này có quy tắc riêng khi daemon khởi động lại.
- **Restart là khởi chạy lại *chính container đó*.** Nó không build lại Dockerfile, không tự pull image mới, không đổi cổng/mount/env đã tạo và không chuyển dịch vụ sang một máy chủ khác.

Một container có thể chạy ở trạng thái `running` nhưng ứng dụng bên trong không còn phục vụ đúng. Restart policy quan sát tiến trình, **không thay thế healthcheck, readiness probe hoặc giám sát ứng dụng**.

## 3. So sánh bốn chính sách

### 3.1. Bảng quyết định nhanh

| Chính sách | Khi PID 1 thoát mã `0` | Khi PID 1 thoát mã khác `0` | Khi daemon khởi động lại | Mục đích thường gặp |
| --- | --- | --- | --- | --- |
| `no` | Không tự chạy lại | Không tự chạy lại | Không tự khởi chạy lại vì policy | Job một lần, lab hoặc bảo trì cần kiểm soát thủ công |
| `on-failure` | Không tự chạy lại | Thử chạy lại, tùy giới hạn retry | Không dùng cơ chế phục hồi sau daemon restart của `always` | Batch job muốn thử lại khi thất bại |
| `always` | Có, khi đủ điều kiện giám sát | Có, khi đủ điều kiện giám sát | Khởi động lại container theo policy, kể cả container từng được `docker stop` thủ công | Dịch vụ luôn cần chạy |
| `unless-stopped` | Có, khi đủ điều kiện giám sát | Có, khi đủ điều kiện giám sát | Khởi động các container vẫn thuộc diện chạy; container đã dừng thủ công tiếp tục dừng | Dịch vụ dài hạn nhưng cần tôn trọng thao tác dừng bảo trì |

Bảng mô tả hành vi điển hình của **container độc lập** khi Docker daemon hoạt động bình thường. Các bước trong lifecycle, sự cố runtime, giới hạn restart của `on-failure`, trạng thái dừng thủ công và hành vi Docker Engine tại thời điểm khởi động có thể tác động đến kết quả thực tế.

### 3.2. `no` — không tự khởi động lại

`no` là chính sách mặc định nếu bạn không chỉ định `--restart`. Sau khi tiến trình chính kết thúc, container được giữ ở trạng thái `exited` (trừ trường hợp có cấu hình tự xóa); người dùng có thể kiểm tra log, exit code và chủ động chạy lại.

```bash
docker run -d \
  --name restart-no-demo \
  --restart=no \
  nginx:alpine

docker inspect --format \
  '{{.HostConfig.RestartPolicy.Name}}' \
  restart-no-demo
```

Kết quả policy dự kiến là `no`. Nếu chủ động dừng:

```bash
docker stop restart-no-demo
docker ps -a --filter name=restart-no-demo
docker start restart-no-demo
```

`docker start` là thao tác thủ công, nên vẫn hoạt động khi policy là `no`. Policy `no` chỉ nói Docker **không tự quyết định restart** dựa vào chính sách này.

**Nên dùng khi:** học vòng đời container, chạy lệnh một lần, thao tác bảo trì hoặc các tình huống mà một hệ thống bên ngoài chịu trách nhiệm quyết định lần chạy tiếp theo. Không nên dùng mặc định cho dịch vụ yêu cầu tự phục hồi khỏi lỗi tiến trình nếu không có cơ chế thay thế.

### 3.3. `on-failure` — thử lại khi tiến trình báo lỗi

`on-failure` yêu cầu Docker thử khởi động lại nếu **tiến trình chính kết thúc với exit code khác 0**. Nếu tiến trình kết thúc với code 0, Docker coi đây là hoàn thành thành công và không restart vì policy này.

Cú pháp:

```bash
docker run --restart=on-failure IMAGE
docker run --restart=on-failure:3 IMAGE
```

Trong `on-failure:3`, `3` là **số lần restart tối đa** mà Docker được phép thử theo chính sách, ngoài lần chạy ban đầu. Không nên nhầm với ba lần tổng cộng. Giới hạn giúp tránh retry vô hạn với một job luôn thất bại; tuy nhiên, đây chưa phải cơ chế điều phối retry phức tạp có phân loại lỗi nghiệp vụ.

**Nên dùng khi:** tác vụ xử lý có thể thất bại tạm thời, import dữ liệu, job có thể thử lại an toàn và đã thiết kế tính *idempotent* (chạy lại không tạo tác dụng phụ không mong muốn). Không sử dụng policy này để sửa lỗi dữ liệu đầu vào sai vĩnh viễn hoặc ứng dụng crash do bug mà không có người giám sát.

Điểm cần nhớ: Docker `on-failure` **không phải** cơ chế tự chạy lại container do daemon khởi động lại. Nếu yêu cầu “dịch vụ phải quay lại sau khi máy/daemon khởi động lại”, nên đánh giá `always` hoặc `unless-stopped`.

### 3.4. `always` — luôn cố khởi động lại

`always` phù hợp khi container là dịch vụ dài hạn và Docker cần cố khởi động lại khi tiến trình kết thúc, bất kể exit code bằng 0 hay khác 0. Khi daemon được khởi động lại, chính sách này cũng cho phép Docker khởi động lại container theo quy tắc của policy.

```bash
docker run -d \
  --name restart-always-demo \
  --restart=always \
  nginx:alpine
```

Nếu bạn thực hiện `docker stop restart-always-demo`, container **không bật lại ngay tức thì** trong lúc daemon hiện tại vẫn chạy: Docker nhận biết đó là dừng thủ công. Nhưng nếu daemon khởi động lại sau đó, policy `always` có thể làm container khởi chạy lại dù trước đó bạn đã dừng bằng tay. Đây là đặc điểm cần đặc biệt quan tâm trong thời gian bảo trì.

**Nên dùng khi:** một dịch vụ cần quay lại sau khi Docker daemon khởi động lại và tổ chức không có yêu cầu giữ trạng thái dừng thủ công qua sự kiện này. Cần kèm cơ chế theo dõi crash loop, giới hạn tài nguyên và xử lý lỗi ứng dụng.

### 3.5. `unless-stopped` — luôn chạy, trừ khi đã dừng có chủ đích

`unless-stopped` hoạt động tương tự `always` trong trường hợp container đang hoạt động bình thường rồi tiến trình kết thúc. Điểm khác quan trọng là **nếu bạn đã dừng container thủ công, Docker tôn trọng quyết định đó sau khi daemon khởi động lại**.

```bash
docker run -d \
  --name restart-unless-demo \
  --restart=unless-stopped \
  nginx:alpine
```

Ví dụ, bạn dừng `restart-unless-demo` để bảo trì:

```bash
docker stop restart-unless-demo
docker ps -a --filter name=restart-unless-demo
```

Nếu Docker daemon khởi động lại trong quá trình bảo trì, container đã dừng thủ công vẫn không tự chạy trở lại chỉ nhờ policy này. Muốn đưa dịch vụ trở lại, bạn chủ động chạy `docker start restart-unless-demo` hoặc dùng công cụ triển khai phù hợp.

**Nên dùng khi:** dịch vụ dài hạn như API, worker hay database cần hoạt động trở lại sau lỗi tiến trình nhưng phải tôn trọng quyết định dừng của người vận hành, kể cả khi Docker daemon được khởi động lại.

Sau khi thử ba ví dụ về policy ở trên, dọn các container minh họa nếu chúng đã được tạo. Thao tác này chỉ áp dụng cho container lab mang tên nêu trong bài:

```bash
docker stop restart-no-demo restart-always-demo restart-unless-demo
docker rm restart-no-demo restart-always-demo restart-unless-demo
```

Nếu chưa chạy một ví dụ nào, lệnh đối với container không tồn tại sẽ thông báo không tìm thấy; chỉ dọn những container thực sự đã tạo. Không dùng lệnh xóa hàng loạt theo tên chung cho các container đang phục vụ ứng dụng khác.

## 4. So sánh kỹ trường hợp dừng thủ công và daemon restart

Với cùng một container đã từng chạy thành công, hãy phân biệt ba sự kiện:

1. **Tiến trình tự kết thúc**: ứng dụng tự thoát, crash hoặc bị dừng do điều kiện thực thi; Docker áp dụng policy theo exit code và trạng thái.
2. **Người vận hành dùng `docker stop`**: đây là dừng có chủ đích; Docker không cố đảo ngược lệnh dừng ngay lập tức.
3. **Docker daemon khởi động lại sau khi container đã dừng thủ công**: sự khác biệt giữa `always` và `unless-stopped` trở nên rõ ràng.

| Tình huống | `no` | `on-failure` | `always` | `unless-stopped` |
| --- | --- | --- | --- | --- |
| Ứng dụng kết thúc mã 0 khi đang chạy | Giữ dừng | Giữ dừng | Cố khởi chạy lại | Cố khởi chạy lại |
| Ứng dụng kết thúc mã 1 khi đang chạy | Giữ dừng | Thử khởi chạy lại, theo giới hạn | Cố khởi chạy lại | Cố khởi chạy lại |
| Người dùng gọi `docker stop` | Dừng | Dừng | Dừng, không lập tức restart | Dừng, không lập tức restart |
| Sau đó daemon được khởi động lại, container từng dừng thủ công | Vẫn dừng | Không tự chạy lại theo chính sách này | Có thể được Docker khởi động lại | Vẫn dừng |
| Người dùng gọi `docker start` sau khi đã dừng | Chạy lại theo yêu cầu | Chạy lại theo yêu cầu | Chạy lại theo yêu cầu | Chạy lại theo yêu cầu |

> **Một điểm dễ nhầm:** `unless-stopped` không có nghĩa “bất cứ container nào đang `exited` sẽ vĩnh viễn không chạy lại”. Nó phân biệt việc container **được người vận hành chủ động dừng** với việc daemon cần phục hồi một container theo chính sách. Kiểm tra nguyên nhân dừng và daemon restart thực tế để giải thích kết quả.

### 4.1. Restart policy không phải cơ chế tự bật Docker daemon

Khi hệ điều hành khởi động lại, cần có một cơ chế **khởi chạy Docker daemon** trước khi daemon có thể phục hồi container theo policy.

Ví dụ trên một máy Linux sử dụng systemd, việc daemon có tự chạy theo boot còn phụ thuộc trạng thái dịch vụ `docker.service` và cấu hình hệ thống. Trên Docker Desktop, việc ứng dụng Desktop/VM được khởi động cùng phiên đăng nhập hoặc sau reboot tùy cấu hình Desktop và chính sách thiết bị.

Do đó, không thể kết luận “đặt `--restart=always` là container chắc chắn chạy sau reboot” nếu daemon không được khởi động, image/dữ liệu không truy cập được hoặc môi trường host không đủ tài nguyên.

### 4.2. Dừng vì hệ thống thiếu tài nguyên

Một container có thể bị dừng do OOM (out-of-memory). Khi tiến trình chết với exit code khác 0, chính sách tương ứng có thể kích hoạt restart. Nhưng **restart không làm tăng RAM/CPU**; container có thể bị OOM lặp lại.

Kiểm tra:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  TEN_CONTAINER

docker stats --no-stream TEN_CONTAINER
```

Thay `TEN_CONTAINER` bằng tên/ID thực tế. `OOMKilled=true` là dấu hiệu quan trọng, nhưng cần kết hợp log daemon và tài nguyên host; không suy luận mọi exit code `137` đều chắc chắn do OOM.

## 5. Cấu hình policy tại lúc tạo container

Có thể truyền `--restart` khi gọi `docker run` hoặc `docker create`. Chính sách được lưu vào cấu hình container và daemon dùng khi container đã được start.

### 5.1. Với `docker run`

Ví dụ chạy Nginx với `unless-stopped`, chỉ publish cổng trên loopback để phục vụ lab cục bộ:

```bash
docker run -d \
  --name policy-web \
  --restart=unless-stopped \
  --memory=256m \
  --cpus=1 \
  -p 127.0.0.1:8086:80 \
  nginx:alpine

docker ps --filter name=policy-web
curl -I http://127.0.0.1:8086/
```

Các phần của lệnh:

- `-d`: daemon chạy container ở chế độ detached.
- `--name policy-web`: đặt tên dễ tìm.
- `--restart=unless-stopped`: lưu chính sách tự khởi động lại.
- `--memory=256m` và `--cpus=1`: giới hạn tài nguyên thử nghiệm; nếu quá chặt so với workload, có thể gây lỗi.
- `-p 127.0.0.1:8086:80`: publish cổng web qua loopback host.

Chính sách restart không tác động đến khả năng lắng nghe cổng, kết nối registry hoặc readiness của Nginx. Những yêu cầu này cần kiểm tra riêng.

### 5.2. Với `docker create` rồi `docker start`

```bash
docker create \
  --name policy-created \
  --restart=on-failure:2 \
  alpine:3.21 \
  sh -c 'echo "start job"; sleep 12; exit 1'

docker inspect --format \
  'status={{.State.Status}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-created

docker start policy-created
```

Khi mới tạo, container có trạng thái `created`. Sau `docker start`, tiến trình chạy; script chờ khoảng 12 giây rồi kết thúc bằng exit code 1, để quan sát hành vi `on-failure` trong môi trường lab. Câu lệnh chứa lỗi **có chủ đích** nhằm minh họa số lần retry tối đa bằng policy `on-failure:2`. Không sử dụng script này làm dịch vụ thực tế.

Kiểm tra sau khi thao tác:

```bash
docker inspect --format \
  'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}}' \
  policy-created

docker logs --timestamps policy-created
docker ps -a --filter name=policy-created
```

Số lần restart và trạng thái khi quan sát phụ thuộc thời điểm bạn kiểm tra, cùng việc Engine đã giám sát/áp dụng policy. Nếu muốn kết thúc thực hành trước khi job chạy hết:

```bash
docker stop policy-created
docker rm policy-created
```

### 5.3. Những cấu hình không nên kết hợp

Docker không cho phép kết hợp `--restart` với `--rm` theo cách thông thường: `--rm` yêu cầu container tự xóa khi dừng, còn restart policy muốn giữ container để khởi chạy lại.

Ví dụ **không hợp lệ**:

```bash
# Minh họa cấu hình mâu thuẫn; KHÔNG chạy như bài thực hành:
docker run --rm --restart=always alpine:3.21 echo hello
```

Đối với job chạy một lần rồi xóa, thường dùng `--rm` và bỏ restart policy. Đối với service phải chạy lại, dùng `--restart=...` và để Docker giữ container để quản lý. Nếu job cần cơ chế retry nghiệp vụ/phân tán, nên thiết kế ở tầng job scheduler hoặc ứng dụng thay vì kết hợp hai cờ mâu thuẫn.

## 6. Đổi restart policy của container đã tồn tại

Không cần xóa và tạo lại container chỉ để sửa restart policy. Docker cung cấp `docker update` để thay đổi chính sách này trên container hiện có.

Ví dụ, khi `policy-web` đang tồn tại:

```bash
docker update --restart=always policy-web

docker inspect --format \
  'name={{.Name}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-web

docker update --restart=unless-stopped policy-web
```

Có thể bỏ tự restart:

```bash
docker update --restart=no policy-web
```

Lưu ý:

- `docker update` sửa **cấu hình restart policy**, không phải một lệnh buộc ứng dụng khởi động ngay.
- Nếu container đang dừng và bạn muốn nó chạy, dùng `docker start` sau khi kiểm tra nguyên nhân dừng.
- Nếu container do **Docker Compose** quản lý, sửa trực tiếp bằng `docker update` có thể tạo chênh lệch giữa thực tế và cấu hình trong `compose.yaml`. Hãy cập nhật nguồn cấu hình Compose rồi dùng thao tác triển khai phù hợp để áp dụng lâu dài.
- Nếu policy bị thay đổi do thao tác khẩn cấp, cần ghi nhận trong thay đổi vận hành để tránh bị ghi đè ở lần triển khai tiếp theo.

### 6.1. Lệnh đọc cấu hình và trạng thái

```bash
# Đọc nguyên cấu hình policy dạng JSON.
docker inspect --format '{{json .HostConfig.RestartPolicy}}' policy-web

# Hiển thị policy, max retry, restart count và trạng thái.
docker inspect --format \
  'policy={{.HostConfig.RestartPolicy.Name}} retries={{.HostConfig.RestartPolicy.MaximumRetryCount}} restartCount={{.RestartCount}} state={{.State.Status}}' \
  policy-web

# Xem log gần nhất và theo dõi log mới.
docker logs --tail 50 policy-web
docker logs --follow --tail 20 policy-web
```

Trường `MaximumRetryCount` có ý nghĩa trực tiếp với `on-failure:N`. Với các policy còn lại, không nên diễn giải giá trị này như một bảo đảm về số lần Docker sẽ restart container.

## 7. Khai báo restart policy trong Docker Compose

Khi ứng dụng gồm nhiều dịch vụ, thay vì truyền `--restart` nhiều lần bằng CLI, có thể khai báo policy trong `compose.yaml` để thành viên nhóm và pipeline dùng cùng cấu hình.

Ví dụ cho một dịch vụ web và một job xử lý thử nghiệm:

```yaml
services:
  web:
    image: nginx:alpine
    restart: unless-stopped
    ports:
      - "127.0.0.1:8086:80"

  one_off:
    image: alpine:3.21
    command: ["sh", "-c", "echo done"]
    restart: "no"
```

Nhận xét:

- `web` cần phục vụ dài hạn nên dùng `unless-stopped`.
- `one_off` kết thúc bình thường nên dùng `restart: "no"` để tránh tự khởi chạy lại một job đã hoàn thành.
- **Luôn đặt `"no"` trong dấu nháy** khi viết YAML nếu muốn tránh những parser cũ theo YAML 1.1 diễn giải `no` thành boolean `false`. Đây là cách biểu đạt rõ ràng một giá trị chuỗi.
- Policy trong Compose tác động đến các **container do Compose tạo và quản lý** khi triển khai thông thường với Docker Engine.

Trong thư mục có `compose.yaml`, có thể kiểm tra rồi khởi chạy:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Nếu sửa `restart: unless-stopped` thành `restart: always`, chỉ chạy `docker compose restart` **không đủ** để đảm bảo container áp dụng cấu hình mới: lệnh này restart các container hiện có, không phải thao tác đồng bộ cấu hình Compose mới. Dùng `docker compose up -d` để Compose đối chiếu cấu hình và tạo lại container khi cần; nếu muốn chủ động buộc tạo lại trong lab, có thể dùng:

```bash
docker compose up -d --force-recreate
```

Lệnh trên có thể gây gián đoạn ngắn và tác động đến container/khả năng phục vụ. Trong production, cần quy trình triển khai kiểm soát downtime, healthcheck và dữ liệu. Sau khi áp dụng, xác minh policy trên container thực tế:

```bash
docker compose ps

# Với Compose v2 và một service chỉ có một container:
docker inspect --format '{{json .HostConfig.RestartPolicy}}' \
  "$(docker compose ps -q web)"
```

Dòng cuối dùng command substitution theo **Bash/POSIX shell**. Nếu chạy PowerShell, cách trích dẫn và truyền kết quả lệnh có thể khác; có thể lấy ID bằng `docker compose ps -q web` rồi truyền vào `docker inspect` một cách phù hợp.

Để dọn môi trường Compose lab:

```bash
docker compose down
```

`docker compose down` dừng và xóa các container/network Compose tạo theo mặc định. **Không tự thêm `--volumes`/`-v`** nếu các volume chứa dữ liệu cần giữ. Với ứng dụng nhiều dịch vụ, một policy tốt không thay thế quản lý thứ tự, retry kết nối hoặc kiểm tra sẵn sàng giữa các dependency.

### 7.1. Compose và Swarm không dùng cùng một loại policy ở mọi chế độ

Trường `restart:` của Compose mô tả chính sách restart của container được tạo bằng workflow Compose thông thường. Khi triển khai dịch vụ theo **Docker Swarm**, nền tảng sử dụng cơ chế quản lý task/service và có cấu hình `deploy.restart_policy` với ngữ nghĩa riêng. Không suy rằng Docker Engine `on-failure:3` và retry của Swarm Service hoàn toàn giống nhau.

Bài này chỉ yêu cầu nắm bốn restart policy ở cấp **container/Engine** và trường `restart` tương ứng trong Compose.

## 8. Khi nào nên chọn chính sách nào?

Không có một giá trị phù hợp cho mọi loại workload. Trước khi cấu hình, đặt bốn câu hỏi:

1. Container là **dịch vụ cần chạy liên tục** hay **job kết thúc sau khi làm xong**?
2. Kết thúc với exit code `0` có nghĩa **thành công cần dừng** hay **dịch vụ đã tắt ngoài ý muốn**?
3. Sau khi người vận hành dừng để bảo trì, container có nên tự bật trở lại khi daemon restart không?
4. Nếu ứng dụng thất bại lặp lại, có cơ chế giám sát, giới hạn retry và cảnh báo hay chưa?

| Loại workload | Chính sách thường cân nhắc | Lý do và điều kiện đi kèm |
| --- | --- | --- |
| Lab, container tạm để kiểm tra lệnh | `no` | Dễ đọc log/exit code, kiểm soát mỗi lần khởi chạy |
| Job import dữ liệu một lần | `no` hoặc `on-failure:N` | Chỉ retry nếu việc chạy lại an toàn và có giới hạn |
| API/web server trên một Docker host | `unless-stopped` | Phục hồi khi tiến trình chết, vẫn tôn trọng dừng thủ công qua daemon restart |
| Worker xử lý queue liên tục | `unless-stopped` hoặc `always` | Worker cần chạy liên tục; phải thiết kế xử lý message an toàn khi restart |
| Dịch vụ phải tự trở lại sau daemon restart kể cả từng stop thủ công | `always` | Phù hợp nếu tổ chức chủ động chọn quy tắc này và hiểu tác động tới bảo trì |
| Database trên host đơn | `unless-stopped`, kết hợp volume/backup | Restart chỉ phục hồi tiến trình; không thay thế bảo đảm dữ liệu, kiểm tra recovery và giám sát |
| Tác vụ do scheduler bên ngoài gọi | `no` trong container job | Scheduler quản lý thời gian, retry và idempotency |
| Hệ thống cần tự chuyển dịch vụ sang host khác khi lỗi host | Cần orchestrator/HA | Docker restart policy chỉ quản lý container tại Engine/host hiện tại |

**Ví dụ 1: API Java chạy liên tục.** Nếu JVM bị crash với mã lỗi, `unless-stopped` có thể giúp Docker thử chạy lại process. Nhưng nếu JVM liên tục gặp lỗi cấu hình hoặc không kết nối database, bạn cần log/metrics/alerts và sửa nguyên nhân; policy chỉ lặp lại trạng thái lỗi.

**Ví dụ 2: Job gửi email hàng loạt.** Nếu gửi xong 60% rồi lỗi và bị restart, job có thể gửi lại cùng email nếu không có idempotency key/checkpoint. Dùng `on-failure:3` chỉ hợp lý khi quy trình ứng dụng chịu được chạy lặp lại.

**Ví dụ 3: Dừng database để kiểm tra ổ đĩa.** Với `always`, database có thể khởi chạy lại khi daemon được restart. Nếu muốn giữ database dừng trong bảo trì, `unless-stopped` thường thể hiện ý định này rõ hơn.

## 9. Quan sát và xử lý sự cố restart

Đặt policy là bước cấu hình; vận hành cần quan sát **container có thực sự ổn định hay không**. Một dịch vụ khởi động lại hàng trăm lần có thể thoáng xuất hiện trạng thái `Up` nhưng không phục vụ được traffic.

### 9.1. Những lệnh cần nhớ

```bash
# Danh sách gồm container đang chạy và đã dừng.
docker ps -a

# Chính sách, số lần restart, trạng thái, exit code và OOM.
docker inspect --format \
  'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  TEN_CONTAINER

# Xem log theo thời gian.
docker logs --timestamps --tail 100 TEN_CONTAINER

# Theo dõi sự kiện liên quan container theo thời gian thực.
docker events --filter container=TEN_CONTAINER

# Kiểm tra tài nguyên của container đang chạy.
docker stats --no-stream TEN_CONTAINER
```

Thay `TEN_CONTAINER` bằng tên hoặc ID container. `docker events` có thể duy trì kết nối và hiển thị sự kiện liên tục; dùng thao tác ngắt terminal khi đã quan sát đủ. Trong hệ thống nhiều container, log và sự kiện nên được gửi về hệ thống tập trung để không phụ thuộc vào việc xem trực tiếp từng host.

Các trường quan trọng của `docker inspect`:

| Trường | Ý nghĩa |
| --- | --- |
| `.HostConfig.RestartPolicy.Name` | Giá trị `no`, `on-failure`, `always` hoặc `unless-stopped` |
| `.HostConfig.RestartPolicy.MaximumRetryCount` | Giới hạn retry nếu đã cấu hình với `on-failure:N` |
| `.RestartCount` | Số lần restart daemon đã ghi nhận cho container |
| `.State.Status` | `created`, `running`, `restarting`, `exited`... |
| `.State.ExitCode` | Mã kết thúc tiến trình chính của lần chạy liên quan |
| `.State.OOMKilled` | Dấu hiệu container bị dừng do OOM kill theo ghi nhận của Engine |
| `.State.Error` | Thông tin lỗi của trạng thái container khi có |

**Lưu ý:** `RestartCount` tăng không chứng minh ứng dụng đang lành mạnh. Một số công cụ hiển thị “Up” ngay sau một lần restart, trong khi dịch vụ cần thêm thời gian để sẵn sàng.

### 9.2. Bảng triệu chứng và hướng phân tích

| Triệu chứng | Nguyên nhân cần kiểm tra | Hành động đầu tiên |
| --- | --- | --- |
| Container dừng và không tự bật lại | Policy `no`, exit code `0` với `on-failure`, hết retry, stop thủ công | `docker inspect` restart policy, state, exit code |
| Container ở trạng thái `restarting` liên tục | Ứng dụng crash, cấu hình sai, thiếu thư viện, permission, OOM | `docker logs`, `docker inspect`, tài nguyên |
| Container bị dừng thủ công nhưng bật lại sau daemon restart | Policy `always` | Kiểm tra policy; cân nhắc `unless-stopped` khi bảo trì |
| Container dùng `unless-stopped` không bật sau daemon restart | Trước đó đã `docker stop` thủ công hoặc không thể start | Kiểm tra lịch sử thao tác, daemon log; start lại sau khi xác minh |
| `on-failure` không retry như dự kiến | Tiến trình thoát mã `0`, giới hạn retry, chưa đủ điều kiện giám sát | Đọc `ExitCode`, `RestartCount`, thời gian chạy và log |
| Container chạy nhưng HTTP/DB lỗi | Ứng dụng không sẵn sàng hoặc `unhealthy` | Kiểm tra healthcheck, endpoint, log và dependency |
| Crash lặp khi cấp 128 MiB RAM | OOM hoặc ứng dụng cần nhiều RAM | `OOMKilled`, `docker stats`, giới hạn RAM và host |
| Dịch vụ không lên sau reboot | Daemon/Desktop chưa chạy, disk/network chưa sẵn sàng hoặc policy không phù hợp | Kiểm tra trạng thái Docker daemon và log host |

### 9.3. Restart policy không tự xử lý `unhealthy`

Docker hỗ trợ khai báo **healthcheck** để phát hiện tình huống tiến trình còn sống nhưng ứng dụng không phản hồi. Tuy vậy, trạng thái healthcheck chuyển thành `unhealthy` **không tự làm Docker Engine restart container chỉ vì có `--restart=always`**.

Ví dụ minh họa container có HTTP healthcheck:

```bash
docker run -d \
  --name health-web-demo \
  --restart=unless-stopped \
  --health-cmd='wget -q -O /dev/null http://127.0.0.1/ || exit 1' \
  --health-interval=10s \
  --health-retries=3 \
  nginx:alpine

docker inspect --format '{{json .State.Health}}' health-web-demo
```

Ở đây lệnh healthcheck chạy **bên trong container** và đòi hỏi chương trình `wget` sẵn có trong image cụ thể. Nếu image không có công cụ này hoặc HTTP endpoint khác, healthcheck có thể báo lỗi dù tiến trình chính vẫn chạy. Cần xác nhận nội dung image và lệnh kiểm tra phù hợp.

Nếu healthcheck thất bại, thông tin `unhealthy` cho phép hệ thống giám sát/điều phối ra quyết định; restart policy của Docker Engine chỉ dựa trên health status là **không đủ** để tự chữa sự cố. Khi cần tự thay thế workload không khỏe, cân nhắc orchestration hoặc công cụ giám sát có hành động phục hồi được thiết kế, kiểm soát.

Dọn lab:

```bash
docker stop health-web-demo
docker rm health-web-demo
```

## 10. Ranh giới của Docker restart policy

Restart policy là một cơ chế hữu ích nhưng có giới hạn rõ ràng.

### 10.1. Không sửa được lỗi của ứng dụng

Nếu JVM báo thiếu biến môi trường, không tìm thấy config, kết nối database luôn thất bại hoặc process không có quyền đọc file, tự chạy lại container có thể chỉ lặp lại lỗi. Cần sửa Dockerfile, cấu hình runtime, image, network, volume hoặc tài nguyên gốc.

### 10.2. Không thay thế backoff/retry nghiệp vụ

Ứng dụng nên có retry phù hợp cho network I/O tạm thời, exponential backoff ở tầng client hoặc queue, và idempotency cho nhiệm vụ có tác dụng phụ. Docker có cơ chế chờ giữa các lần restart nhưng không phân biệt “HTTP 503”, “DB chưa sẵn sàng” hay “dữ liệu sai” nếu các tình huống này không làm PID 1 kết thúc với mã tương ứng.

### 10.3. Không đảm bảo tính sẵn sàng ở cấp host/cluster

Nếu cả host mất điện, ổ đĩa hỏng, daemon không chạy hoặc node bị mất kết nối, policy không thể tự đưa container sang máy khác. Availability ở nhiều máy cần scheduler/orchestrator, chiến lược triển khai, volume/network, health/readiness và monitoring tương ứng.

### 10.4. Không thay thế backup và phục hồi dữ liệu

Một container dùng volume có thể restart với dữ liệu cũ; việc restart không xác nhận dữ liệu nhất quán hoặc khả năng khôi phục. Với database, cần quy trình volume/backup, kiểm tra migration, recovery và quyền truy cập trước khi áp dụng chính sách tự phục hồi.

### 10.5. Không thay thế Dockerfile/BuildKit và cập nhật image

Restart container không rebuild image, không cập nhật dependency bị lỗ hổng và không lấy bản image mới cùng tag. Để cập nhật phần mềm, cần pipeline build/scan/push và quy trình **thay container** bằng image đã được kiểm tra; policy restart chỉ giúp vận hành **phiên bản container đang tồn tại**.

## 11. Bài thực hành tổng hợp có kiểm soát

Các bài dưới đây chỉ thực hiện trong môi trường lab. Trước khi chạy, xác nhận Docker CLI đang trỏ tới đúng host:

```bash
docker version
docker context ls
```

### Bài A — Đọc policy và quan sát dừng thủ công

Tạo một web container:

```bash
docker run -d \
  --name policy-web \
  --restart=unless-stopped \
  -p 127.0.0.1:8086:80 \
  nginx:alpine

docker inspect --format '{{json .HostConfig.RestartPolicy}}' policy-web
docker stop policy-web
docker ps -a --filter name=policy-web
```

Giải thích: tại sao `docker stop` không gây restart ngay dù container có `unless-stopped`? Nếu người vận hành quyết định chạy lại:

```bash
docker start policy-web
docker ps --filter name=policy-web
```

Nếu đã làm ví dụ ở mục 5 và `policy-web` còn tồn tại, **không tạo lại cùng tên**; hãy dùng container hiện có để kiểm tra hoặc dọn riêng trước khi bắt đầu bài A.

### Bài B — Đổi policy không thay container ID

Sử dụng container `policy-web` còn tồn tại:

```bash
docker inspect --format \
  'id={{.Id}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-web

docker update --restart=always policy-web

docker inspect --format \
  'id={{.Id}} policy={{.HostConfig.RestartPolicy.Name}}' \
  policy-web

docker update --restart=unless-stopped policy-web
```

So sánh container ID trước/sau khi `docker update` và giải thích vì sao policy thay đổi nhưng image/cấu hình port/volume không bị tái tạo.

### Bài C — Thử retry có giới hạn

Tạo job dùng exit code 1; để quan sát kết quả, chờ tiến trình chạy và retry theo chính sách `on-failure:2` trong môi trường lab:

```bash
docker create \
  --name policy-job \
  --restart=on-failure:2 \
  alpine:3.21 \
  sh -c 'echo "run job"; sleep 12; exit 1'

docker start policy-job

docker inspect --format \
  'state={{.State.Status}} restarts={{.RestartCount}} exit={{.State.ExitCode}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}}' \
  policy-job

docker logs --timestamps policy-job
```

Thử quan sát sau các lần chạy theo thời điểm thực tế, không lấy một kết quả tức thời làm kết luận. Giải thích vì sao job kết thúc mã 0 sẽ không bị restart khi dùng `on-failure`. Nếu bài lab vẫn đang chạy, dừng trước khi xóa:

```bash
docker stop policy-job
docker rm policy-job
```

Dọn web container lab:

```bash
docker stop policy-web
docker rm policy-web
```

### Bài D — Đánh giá một cấu hình Compose

Xét cấu hình sau:

```yaml
services:
  api:
    image: example/my-api:1.0
    restart: unless-stopped

  migrate:
    image: example/my-api:1.0
    command: ["java", "-jar", "migrate.jar"]
    restart: "no"
```

Đây chỉ là mô hình minh họa; `example/my-api:1.0` là tên image giả định, không phải image được bảo đảm tồn tại trên registry. Giải thích:

1. Vì sao API dài hạn phù hợp với `unless-stopped`?
2. Nếu job `migrate` thành công rồi thoát code 0, policy nào phù hợp để không chạy lại liên tục?
3. Nếu job thất bại tạm thời, vì sao không đơn giản đổi sang `always`?
4. Điều gì xảy ra khi người vận hành chủ động stop API rồi daemon khởi động lại?

## 12. Câu hỏi tự kiểm tra

1. Phân biệt `docker restart TEN_CONTAINER` với `docker update --restart=always TEN_CONTAINER`.
2. Với `on-failure:3`, số lần retry tối đa khác gì số lần chạy ban đầu?
3. `on-failure` có restart khi ứng dụng kết thúc exit code 0 không? Vì sao?
4. Nếu một container dùng `always` bị `docker stop`, nó có khởi động ngay lập tức trong cùng daemon session không? Điều gì cần lưu ý nếu daemon restart sau đó?
5. `unless-stopped` khác `always` ra sao trong giai đoạn bảo trì chủ động?
6. Vì sao container `Up` không khẳng định dịch vụ đã healthy hoặc ready?
7. Vì sao `--restart=always` không thể thay thế một hệ thống orchestration đa host?
8. Với Java worker có thể xử lý lại cùng message sau crash, vì sao restart policy phải được kết hợp với idempotency?
9. Khi một container có `RestartCount` cao và `OOMKilled=true`, bước điều tra nào cần ưu tiên?
10. Vì sao việc kéo image tag `latest` mới không có tác dụng cập nhật container chỉ bằng restart?
11. Trong Compose, vì sao sửa `restart:` rồi chỉ chạy `docker compose restart` có thể không áp dụng cấu hình mới?
12. Khi nào bạn sẽ chọn `no` thay cho `unless-stopped`?

**Ghi nhớ:** `no` giữ quyền quyết định chạy lại ở người hoặc hệ thống bên ngoài; `on-failure` thử lại khi tiến trình báo lỗi khác 0; `always` cố giữ container hoạt động, kể cả sau daemon restart; `unless-stopped` bổ sung việc tôn trọng dừng thủ công qua daemon restart. Cấu hình policy phải đi cùng theo dõi log, exit code, healthcheck, tài nguyên, dữ liệu và quy trình triển khai an toàn.
