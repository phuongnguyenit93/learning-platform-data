# Nhận diện orphan container khi cấu hình service thay đổi

Trong chương **Project và định danh** của module **DEVOPS_DOCKER_COMPOSE**, ta đã dùng Docker Compose để khai báo và vận hành ứng dụng nhiều container. Khi chỉnh sửa một stack đang chạy, bạn có thể thấy thông báo **`Found orphan containers (...) for this project`**. Đây là dấu hiệu quan trọng: một hoặc nhiều container vẫn thuộc **project Compose hiện tại**, nhưng service đã tạo ra chúng không còn xuất hiện trong tập service đang được Compose sử dụng.

Bài này hướng dẫn nhận diện orphan container, xác định nguyên nhân từ **định danh project và service**, kiểm tra tác động trước khi dọn dẹp và xử lý an toàn. Kỹ năng này đặc biệt hữu ích trong stack phát triển, kiểm thử tích hợp, khi sửa tên service, tách file Compose, bật/tắt profile hoặc thay đổi pipeline CI.

## 1. Orphan container là gì?

Trong ngữ cảnh Docker Compose, một **orphan container** là container do Compose tạo và gắn với **cùng một project** nhưng được gắn nhãn service **không thuộc cấu hình service đang được Compose xét ở lần chạy hiện tại**.

Hãy hình dung trạng thái sau:

```mermaid
flowchart LR
    P["Project: orphan-lab"] --> W["web (còn trong compose.yaml)"]
    P --> J["jobs (còn trong compose.yaml)"]
    P -.-> O["worker (container cũ)"]
    O -.->|"service worker không còn được khai báo"| X["ORPHAN"]
```

Ví dụ, trước đây cấu hình có hai service `web` và `worker`. Sau khi bạn đổi tên `worker` thành `jobs`, Compose sẽ xem `jobs` là **service mới**. Container của `worker` có thể vẫn còn: đó chính là orphan. Nó có thể **đang chạy**, đang dừng, tiêu thụ tài nguyên hoặc giữ cổng, nên không nên bỏ qua chỉ vì stack mới vẫn hoạt động.

### Phân biệt các trường hợp dễ nhầm

| Hiện tượng | Có phải orphan của project hiện tại? | Vì sao? |
|---|---|---|
| Container service `worker` còn tồn tại sau khi đổi `worker` thành `jobs`, project giữ nguyên | **Có thể là orphan** | Nhãn project vẫn khớp, nhưng nhãn service `worker` không còn trong cấu hình hiện tại. |
| Container `web` đã dừng nhưng service `web` vẫn khai báo | **Không** | Trạng thái stopped/exited khác với việc service không còn được khai báo. |
| Container được tạo bằng `docker run`, không thuộc project Compose | **Không** | Không có quan hệ project Compose tương ứng. |
| Container của project `site-a` trong khi đang chạy Compose cho `site-b` | **Không** | Hai project có phạm vi quản lý khác nhau. |
| Image hoặc volume không còn được sử dụng | **Không phải khái niệm orphan container** | Image/volume có cơ chế xác định và dọn dẹp riêng. |
| Nhiều replica của service vẫn có trong cấu hình | **Không chỉ vì có nhiều replica** | Số lượng container không quyết định trạng thái orphan. |

**Lưu ý:** “Orphan” mô tả **quan hệ giữa container, project và tập service đang khai báo**, không phải mức độ khỏe mạnh. Healthcheck của một orphan có thể vẫn báo `healthy` và tiến trình vẫn phục vụ traffic.

## 2. Project và service được nhận diện bằng cách nào?

Compose dùng **project name** để tách các stack với nhau. Thứ tự ưu tiên phổ biến để xác định tên project là:

1. Tùy chọn `-p`/`--project-name` trên lệnh `docker compose`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Trường `name:` ở cấp cao nhất trong cấu hình Compose.
4. Tên thư mục project hoặc thư mục hiện tại theo cách Compose xác định khi không có các mục trên.

Compose gắn metadata, trong đó các nhãn đặc biệt hữu ích là:

- `com.docker.compose.project`: container thuộc project nào.
- `com.docker.compose.service`: container được tạo cho service nào.

Ví dụ với cấu hình `name: orphan-lab`, container của service `worker` thường mang nhãn:

```text
com.docker.compose.project=orphan-lab
com.docker.compose.service=worker
```

Tên container mặc định của Compose V2 thường có dạng `<project>-<service>-<index>`, chẳng hạn `orphan-lab-worker-1`. Tuy nhiên, **nên dựa vào nhãn** để nhận diện chính xác, vì tên hiển thị có thể khác khi dùng cấu hình đặt tên riêng hoặc phiên bản công cụ khác.

Lệnh `docker compose config --services` liệt kê tên service **được xác định từ các file Compose, biến môi trường và profile của lần chạy đó**. Đặt kết quả này cạnh nhãn `com.docker.compose.service` của container giúp xác định orphan có căn cứ.

## 3. Thực hành: tạo một orphan bằng cách đổi tên service

Ta sẽ dùng ví dụ nhỏ gồm Nginx và một worker BusyBox. Các service đều không cần tài khoản hoặc secret để thực hành.

### Bước 1. Tạo cấu hình ban đầu

Tạo thư mục `orphan-lab` và file `compose.yaml`:

```yaml
name: orphan-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8099:80"

  worker:
    image: busybox:1.36
    command:
      - sh
      - -c
      - "while true; do echo worker-running; sleep 30; done"
```

Từ chính thư mục chứa file trên, chạy:

```bash
docker compose config --services
docker compose up -d
docker compose ps --all
```

Danh sách service ban đầu sẽ có `web` và `worker`. Mở `http://localhost:8099` để kiểm tra Nginx. Tùy cấu hình Docker trên máy, container thường có tên gần với `orphan-lab-web-1` và `orphan-lab-worker-1`.

Kiểm tra toàn bộ container thuộc project bằng **nhãn**:

```bash
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
```

Lệnh này cố ý dùng `docker ps -a` thay vì chỉ `docker ps` để không bỏ sót container đã dừng.

### Bước 2. Đổi tên service, giữ nguyên project

Trong `compose.yaml`, chỉ thay khóa `worker:` thành `jobs:`, giữ nguyên phần còn lại của service:

```yaml
name: orphan-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8099:80"

  jobs:
    image: busybox:1.36
    command:
      - sh
      - -c
      - "while true; do echo worker-running; sleep 30; done"
```

Sau đó:

```bash
docker compose config --services
docker compose up -d
```

`docker compose config --services` lúc này hiển thị `web` và `jobs`. Khi chạy `up -d`, Compose có thể xuất hiện cảnh báo tương tự:

```text
Found orphan containers ([orphan-lab-worker-1]) for this project.
If you removed or renamed this service in your compose file,
you can run this command with the --remove-orphans flag to clean it up.
```

Tên container và cách định dạng cảnh báo có thể khác tùy phiên bản Compose. Ý nghĩa không đổi: container của service `worker` cũ còn gắn với project `orphan-lab`, nhưng `worker` không còn thuộc tập service của cấu hình hiện tại.

**Đổi tên khóa service không phải đổi tên container tại chỗ.** Compose có thể tạo container cho `jobs` và để lại container `worker`. Vì thế, “chỉ sửa một dòng YAML” vẫn có khả năng khiến thêm tiến trình tiếp tục chạy.

### Bước 3. Xác nhận bằng project label và service label

Xem các container của project:

```bash
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
```

Lọc riêng container gắn với service cũ:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=orphan-lab" \
  --filter "label=com.docker.compose.service=worker"
```

> Với **PowerShell trên Windows**, có thể viết lệnh lọc trên **một dòng**:
>
> `docker ps -a --filter "label=com.docker.compose.project=orphan-lab" --filter "label=com.docker.compose.service=worker"`

Bạn cũng có thể đọc tất cả nhãn của container cụ thể (thay tên sau đây bằng tên xuất hiện trong kết quả `docker ps -a`):

```bash
docker inspect orphan-lab-worker-1 --format '{{json .Config.Labels}}'
```

Hãy so sánh:

- Trong cấu hình Compose **hiện tại**: service `web` và `jobs`.
- Trên container cũ: `com.docker.compose.project=orphan-lab` và `com.docker.compose.service=worker`.
- Kết luận: container `worker` là **orphan của project `orphan-lab`** trong lần chạy này.

Một số phiên bản Compose cũng có thể hiển thị orphan qua `docker compose ps --all`. Tuy vậy, lọc `docker ps -a` theo nhãn là phương pháp rõ ràng khi bạn cần phân biệt container cũ với các service vẫn có trong file.

## 4. Xử lý orphan an toàn

### 4.1. Kiểm tra trước khi xóa

Trước khi dùng tùy chọn dọn dẹp, hãy xác nhận:

1. **Project có đúng không?** Kiểm tra `name:`, `-p` và `COMPOSE_PROJECT_NAME`; tránh chạy nhầm vào stack khác.
2. **Tập service có đầy đủ không?** Xem lại các file `-f`, cấu hình override và profile đang bật; có thể bạn chỉ đang sử dụng **một phần** cấu hình dự án.
3. **Orphan còn đang phục vụ việc gì?** Xem `docker ps -a`, cổng host, log, dependency và kiểm tra service cũ có còn được ứng dụng/CI sử dụng không.
4. **Có dữ liệu cần giữ không?** Phân biệt writable layer của container, bind mount và named volume; xem kế hoạch backup/migration trước khi xóa workload có trạng thái.

### 4.2. Dọn orphan khi chắc chắn không cần service cũ

Trong ví dụ này, sau khi xác định `worker` đã được thay thế bởi `jobs`, chạy:

```bash
docker compose up -d --remove-orphans
```

`--remove-orphans` yêu cầu Compose xóa các container thuộc project hiện tại mà service không còn được định nghĩa trong cấu hình đang xét. `web` và `jobs` vẫn là service đang khai báo; container `worker` cũ là đối tượng cần dọn.

Xác nhận:

```bash
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
docker ps -a --filter "label=com.docker.compose.service=worker"
```

Dòng thứ hai có thể hiển thị container `worker` của **project khác**, nếu máy có các project khác cùng tên service. Vì vậy, **để xác minh chính xác**, lọc đồng thời cả nhãn project và service như ở bước 3.

### 4.3. Khi muốn dừng và xóa toàn bộ stack

Để xóa container/network của các service hiện tại **và** orphan thuộc project, có thể chạy:

```bash
docker compose down --remove-orphans
```

Lệnh này gây gián đoạn **toàn bộ** stack, nên không phù hợp nếu bạn chỉ muốn dọn một orphan mà vẫn giữ dịch vụ đang hoạt động.

So sánh các lệnh:

| Lệnh | Ảnh hưởng chính |
|---|---|
| `docker compose up -d` | Khởi tạo/cập nhật service hiện tại; có thể **cảnh báo** về orphan còn tồn tại. |
| `docker compose up -d --remove-orphans` | Khởi tạo/cập nhật service hiện tại và xóa container orphan thuộc project. |
| `docker compose down` | Dừng/xóa container, network của các service hiện tại; không mặc nhiên xử lý mọi orphan. |
| `docker compose down --remove-orphans` | Dừng/xóa stack hiện tại **và** orphan tương ứng. |
| `docker compose down --remove-orphans --volumes` | Thêm việc xóa volume được Compose quản lý theo phạm vi lệnh; **có thể mất dữ liệu**. |

**Không thêm `--volumes` chỉ để giải quyết cảnh báo orphan.** Named volume là cơ chế giữ dữ liệu giữa các lần tái tạo container; xóa volume có thể làm mất database hoặc dữ liệu tích hợp quan trọng. Ngược lại, không có `--volumes` cũng không bảo đảm mọi dữ liệu an toàn: dữ liệu chỉ nằm trong writable layer của một container bị xóa vẫn mất theo container đó. Với ứng dụng có trạng thái, hãy kiểm tra đường dẫn mount và lưu trữ trước khi dọn dẹp.

## 5. Vì sao orphan xuất hiện khi thay đổi project hoặc cấu hình?

### 5.1. Xóa hoặc đổi tên một service

Đây là nguyên nhân phổ biến nhất. Ví dụ:

```yaml
# Trước
services:
  api:
    image: my-api:1.0
  worker:
    image: my-worker:1.0
```

```yaml
# Sau: worker bị bỏ hoặc thay bằng service tên jobs
services:
  api:
    image: my-api:1.0
  jobs:
    image: my-worker:1.0
```

Nếu container `worker` cũ còn tồn tại trong cùng project, Compose có thể phát hiện nó là orphan. Nhãn `com.docker.compose.service` giữ tên cũ ngay cả khi image của `jobs` giống image trước kia.

### 5.2. Chạy thiếu file Compose hoặc override

Giả sử ban đầu bạn chạy:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

Nếu `compose.dev.yaml` khai báo thêm `debug-ui`, nhưng lần sau bạn chỉ chạy:

```bash
docker compose -f compose.yaml up -d
```

thì tập service Compose xét đã thay đổi. Container `debug-ui` còn tồn tại có thể bị nhận diện là orphan **dù file của nó chưa bị xóa khỏi repository**. Trong trường hợp này, phải xác định tập file dự định dùng trước khi áp dụng `--remove-orphans`.

### 5.3. Thay đổi profile đang bật

Profile giúp bật/tắt service tùy ngữ cảnh. Khi chạy với bộ profile khác với lần tạo container, tập service đang hoạt động có thể khác. Do đó hãy kiểm tra lệnh `--profile`, biến `COMPOSE_PROFILES` và output `docker compose config --services` trước khi quy kết orphan là service đã bị loại bỏ thật sự.

**Không nên dọn tất cả orphan chỉ vì profile hiện tại không dùng đến chúng** nếu chúng vẫn cần thiết cho kịch bản kiểm thử khác hoặc pipeline đang dùng chung project.

### 5.4. Đổi tên project: không phải cùng một kiểu orphan

Xem hai lệnh:

```bash
docker compose -p dev-a up -d
docker compose -p dev-b up -d
```

Hai lệnh tạo hai **project khác nhau** dù cùng sử dụng một `compose.yaml`. Container của `dev-a` còn tồn tại không tự trở thành orphan **của `dev-b`**, vì nhãn project khác nhau. Chạy `--remove-orphans` dưới `dev-b` không phải cách dọn project `dev-a`.

Tương tự, sửa trường `name:` hoặc thay `COMPOSE_PROJECT_NAME` có thể khiến stack cũ vẫn chạy dưới project name cũ, còn stack mới được tạo dưới project name mới. Khi nhận thấy dịch vụ bị nhân đôi nhưng không có orphan warning, hãy kiểm tra **project name của cả hai nhóm container**.

## 6. Orphan có thể gây sự cố gì trong stack nhiều container?

| Tác động | Kịch bản thực tế | Cách kiểm tra |
|---|---|---|
| **Chiếm tài nguyên** | Worker cũ vẫn chạy background và tiêu thụ CPU/RAM. | `docker ps -a`, `docker stats`, log service cũ. |
| **Xung đột cổng** | Service mới muốn publish cùng cổng mà container cũ đang giữ. | Xem cột PORTS của `docker ps` và cổng trong cấu hình. |
| **Thực thi công việc hai lần** | Worker cũ và mới cùng nhận job từ queue. | Xem số consumer, log và tên service thực sự đang chạy. |
| **Nhầm điểm kết nối** | Container cũ còn nối vào network của project, các endpoint/service DNS cũ vẫn có thể ảnh hưởng việc kiểm thử. | Kiểm tra network của container và cấu hình host/service name của ứng dụng. |
| **Dữ liệu khó kiểm soát** | Container cũ tiếp tục ghi vào cùng database, bind mount hoặc volume. | Kiểm tra mount, log thao tác ghi và kế hoạch chuyển đổi workload. |
| **CI thiếu tính tái tạo** | Những lần chạy cùng project name để lại container từ cấu hình trước. | Dùng project name riêng cho job khi thích hợp, xác minh và dọn tài nguyên đúng phạm vi. |

Orphan container có thể làm kết quả kiểm thử tích hợp thiếu tin cậy, nhất là khi nhiều service sử dụng chung network, biến môi trường hoặc dữ liệu bền vững. Một bản khai báo Compose “đúng” không đủ bảo đảm môi trường sạch nếu container từ service đã bỏ vẫn đang hoạt động.

## 7. Quy trình chẩn đoán một cảnh báo orphan

Khi gặp thông báo `Found orphan containers`, làm theo quy trình sau:

```mermaid
flowchart TD
    A["Compose báo orphan"] --> B["Xác định project đang dùng"]
    B --> C["Kiểm tra service hiện tại: config --services"]
    C --> D["Liệt kê container theo nhãn project"]
    D --> E{"Service label của container<br/>có trong cấu hình hiện tại?"}
    E -->|Có| F["Không phải orphan do service bị loại khỏi tập khai báo"]
    E -->|Không| G["Xác định vì sao service vắng mặt"]
    G --> H{"Do đổi file/profile<br/>hoặc đang còn được dùng?"}
    H -->|Có| I["Khôi phục đúng file/profile;<br/>không xóa vội"]
    H -->|Không| J["Kiểm tra log, cổng,<br/>mount và dữ liệu"]
    J --> K["up -d --remove-orphans"]
    K --> L["Liệt kê container theo nhãn để xác minh"]
```

Lệnh kiểm tra nhanh với project `orphan-lab`:

```bash
docker compose config --services
docker compose ps --all
docker ps -a --filter "label=com.docker.compose.project=orphan-lab"
```

Nếu tên project không phải `orphan-lab`, thay bằng tên project thực tế. Có thể kiểm tra cấu hình project hiện tại qua `docker compose config`, song cần tránh chia sẻ output nếu có biến môi trường chứa bí mật.

### Có nên dùng COMPOSE_IGNORE_ORPHANS?

Compose có biến môi trường `COMPOSE_IGNORE_ORPHANS` để bỏ qua việc phát hiện/cảnh báo orphan trong các trường hợp phù hợp. Tuy nhiên, **ẩn cảnh báo không dừng hoặc xóa container cũ**. Với môi trường phát triển và CI cần tái tạo, cách hữu ích hơn thường là tìm nguyên nhân thay đổi service/file/profile rồi chủ động quản lý vòng đời container. Chỉ dùng thiết lập bỏ qua khi bạn hiểu rõ giới hạn và có quy trình quản lý các container liên quan.

## 8. Bài thực hành củng cố

**Bài 1 – Nhận diện theo nhãn:** Khởi động cấu hình `web + worker`, đổi `worker` thành `jobs` và chạy lại `docker compose up -d`. Liệt kê các container thuộc `orphan-lab`, chỉ ra container nào có nhãn service không còn trong output `docker compose config --services`.

**Bài 2 – Dọn có kiểm soát:** Khi chắc chắn không cần worker cũ, chạy `docker compose up -d --remove-orphans`. Kiểm tra lại bằng bộ lọc nhãn **project + service** và xác nhận Nginx vẫn hoạt động tại `http://localhost:8099`.

**Bài 3 – Đổi tên project:** Thử tạo hai project với `-p lab-a` và `-p lab-b` trên một stack *không* publish chung cổng host (hoặc dùng cổng khác nhau). Giải thích vì sao container của `lab-a` không được xem là orphan khi thao tác với `lab-b`. Dọn từng project bằng đúng `-p` tương ứng.

**Bài 4 – Quyết định trong tình huống thật:** Stack tích hợp có `api`, `db` và `worker`, trong đó `db` dùng named volume. Một lần chạy không có file override xuất hiện cảnh báo orphan `worker`. Bạn cần kiểm tra gì trước khi chạy `--remove-orphans`? **Đáp án định hướng:** xem tập file/profile, project label, service label, trạng thái worker và công việc đang xử lý; kiểm tra mount/dữ liệu và bảo đảm không có pipeline khác đang dùng chung project. Không dùng `down --volumes` để giải quyết cảnh báo này.

Sau khi thực hành ví dụ, dọn stack đang sử dụng:

```bash
docker compose down --remove-orphans
```

Nếu đã chạy thêm các project với `-p`, hãy chạy `down` riêng cho từng project đúng phạm vi; đừng giả định lệnh trên sẽ dọn toàn bộ project trên host.

## 9. Ghi nhớ

- **Orphan** là container thuộc project Compose hiện tại nhưng service tạo ra nó không thuộc **tập service đang xét**. Nó không nhất thiết đã dừng hoặc lỗi.
- **Nhãn `com.docker.compose.project` và `com.docker.compose.service`** giúp xác minh nguyên nhân đáng tin cậy hơn việc chỉ nhìn tên container.
- Đổi tên/xóa service, chạy thiếu `-f` hoặc thay profile có thể làm xuất hiện cảnh báo; **đổi project name tạo namespace khác**, nên không cùng cơ chế orphan.
- Dùng **`docker compose up -d --remove-orphans`** sau khi kiểm tra đầy đủ để dọn container cũ. **`docker compose down --remove-orphans`** dọn cả stack, có thể gây gián đoạn.
- Bảo vệ dữ liệu bền vững: **không tự ý thêm `--volumes`**, kiểm tra volume, bind mount, secrets và các service còn dùng chung tài nguyên trước khi xóa.
