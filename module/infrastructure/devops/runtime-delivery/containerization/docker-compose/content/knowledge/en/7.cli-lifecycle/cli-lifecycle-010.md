# Đánh giá ảnh hưởng của `remove-orphans` trước khi dọn container

## Mục tiêu và bối cảnh

Trong chương **Vòng đời và lệnh CLI** của module **DEVOPS_DOCKER_COMPOSE**, bạn dùng Docker Compose để khai báo và vận hành stack nhiều container: service, network, volume, biến môi trường, healthcheck và phụ thuộc. Khi chỉnh sửa cấu trúc stack trong quá trình phát triển hoặc kiểm thử tích hợp, bạn có thể gặp thông báo về **orphan containers** và gợi ý thêm `--remove-orphans`.

Tùy chọn đó có khả năng **xóa container đang chạy**. Vì vậy, trước khi dùng để dọn môi trường, cần xác định rõ container nào bị xem là orphan, tại sao nó không còn thuộc mô hình Compose hiện tại và dữ liệu, log hoặc tác vụ nào có thể bị ảnh hưởng.

Sau bài này, bạn có thể:

- Giải thích chính xác khái niệm **orphan** trong ngữ cảnh Docker Compose.
- Nhận biết những thay đổi khiến service đang tồn tại bị xem là không còn thuộc cấu hình hiện tại.
- Phân biệt `docker compose up --remove-orphans` với `docker compose down --remove-orphans`, và tác động của `-v`.
- Kiểm tra **project name, Compose file, profiles, nhãn container, dữ liệu và volume** trước khi xóa.
- Thực hành một chu kỳ tạo orphan, quan sát ảnh hưởng, loại bỏ orphan có chủ đích và kiểm chứng Redis vẫn giữ dữ liệu.
- Quyết định khi nào nên giữ, khi nào nên loại bỏ orphan để tránh xóa nhầm tài nguyên còn cần sử dụng.

**Nguyên tắc:** Thấy thông báo orphan là lúc cần **đánh giá**, chưa phải bằng chứng container đó có thể xóa an toàn.

## 1. Orphan container trong Compose là gì?

**Orphan container** là container được Compose nhận diện là thuộc **cùng project**, nhưng service đã tạo ra container đó **không còn nằm trong tập service của mô hình Compose hiện đang được sử dụng**.

Ví dụ cấu hình ban đầu có ba service:

~~~yaml
services:
  web:
    image: nginx:alpine

  worker:
    image: alpine:3.21
    command: ["sh", "-c", "while true; do sleep 15; done"]

  cache:
    image: redis:7-alpine
~~~

Compose tạo ba container của cùng project `demo`: `demo-web-1`, `demo-worker-1`, `demo-cache-1`. Sau đó nhóm phát triển bỏ `worker:` khỏi `compose.yaml`, chỉ còn `web` và `cache`.

Khi dùng **cùng project name** `demo` với cấu hình mới, Compose có thể phát hiện `demo-worker-1` là orphan. Container này không tự biến mất khi ta xóa một đoạn YAML. Nó có thể vẫn chạy, phát log, xử lý công việc hoặc giữ trạng thái cục bộ.

~~~mermaid
flowchart TD
    A["Project demo trước khi sửa<br/>web + worker + cache"] --> B["Tạo container<br/>demo-web-1, demo-worker-1, demo-cache-1"]
    B --> C["Sửa Compose file<br/>chỉ còn web + cache"]
    C --> D["Đối chiếu project demo<br/>với tập service hiện tại"]
    D --> E["web, cache<br/>vẫn được khai báo"]
    D --> F["worker<br/>không còn trong mô hình hiện tại"]
    F --> G{"Có dùng --remove-orphans?"}
    G -->|"Không"| H["Container worker có thể vẫn tồn tại"]
    G -->|"Có"| I["Compose loại bỏ container worker"]
~~~

**Orphan không có nghĩa là “container đang dừng”**. Một orphan có thể đang chạy bình thường. Nó cũng **không đồng nghĩa** với container tạo bằng `docker run` hoặc container của project khác: Compose dựa vào thông tin project/service đã quản lý để xác định phạm vi xử lý.

### Nhãn nhận diện quan trọng

Container được Compose quản lý thường có các nhãn:

| Nhãn | Ý nghĩa |
| --- | --- |
| `com.docker.compose.project` | Project Compose mà container thuộc về |
| `com.docker.compose.service` | Tên service đã tạo container |
| `com.docker.compose.container-number` | Số thứ tự bản sao container của service |

Các nhãn cho phép kiểm tra tài nguyên thuộc project nào, kể cả khi không muốn phụ thuộc vào tên container tự sinh. Project name phải được chọn nhất quán; nếu đổi `-p`, bạn đã đổi phạm vi quan sát và quản lý.

## 2. Những nguyên nhân thường tạo orphan

| Tình huống | Điều gì thay đổi? | Câu hỏi cần trả lời trước khi xóa |
| --- | --- | --- |
| **Xóa service khỏi YAML** | Trước có `worker`, sau chỉ còn `web`, `cache` | Worker có đang xử lý job, ghi file hay giữ dữ liệu cục bộ không? |
| **Đổi tên service** | `api_old` thành `api` | Container cũ có thực sự cần bị thay thế, hay tên đổi ngoài ý muốn? |
| **Chạy với tổ hợp `-f` khác** | Trước dùng cả file base và file override, sau chỉ dùng base | Service trong file bị bỏ có còn cần chạy không? |
| **Thay đổi cách bật profiles** | Tập service được đưa vào mô hình vận hành thay đổi | Có vô tình bỏ profile dùng cho job, debug hay công cụ phụ trợ không? |
| **Tái sử dụng cùng project name** | Hai bộ cấu hình khác nhau dùng cùng `-p` | Có phải hai môi trường độc lập đang bị gom vào một project? |
| **Thay đổi quy trình triển khai** | Script CI/dev sử dụng file, profile hoặc project name khác trước | Container cũ có phục vụ lượt kiểm thử hay người dùng khác không? |

Việc thay đổi profiles hay danh sách `-f` có thể làm tập service nhìn thấy khác nhau; cách một service có profile được đối chiếu còn phụ thuộc mô hình và phiên bản Compose. **Không được suy từ việc thiếu tên trong một lệnh `config` rằng mọi container cùng tên đều chắc chắn là orphan và nên xóa.** Hãy kết hợp kiểm tra project, tập file/profile đang chọn và danh sách container thực tế.

### Orphan khác với tài nguyên “không sử dụng”

Một container orphan có thể là tài nguyên còn đang phục vụ công việc. Ngược lại, một container đã dừng của service **vẫn còn khai báo trong YAML** không phải orphan chỉ vì nó dừng.

- **Compose orphan:** vấn đề **không khớp giữa service của container và mô hình hiện tại** trong project.
- **Stopped container:** vấn đề **trạng thái thực thi**, có thể vẫn thuộc service hợp lệ.
- **Dangling/unused image hoặc volume:** vấn đề riêng về tài nguyên, không phải định nghĩa orphan container.
- **Container của project khác:** ngoài phạm vi project đang chỉ định; không tự trở thành orphan chỉ vì file Compose hiện tại không nhắc tới nó.

Do đó, `--remove-orphans` không phải lệnh dọn rác toàn bộ Docker Engine.

## 3. Lệnh nào có `--remove-orphans` và chúng khác nhau thế nào?

### 3.1. `docker compose up --remove-orphans`

~~~bash
docker compose -p demo up -d --remove-orphans
~~~

Compose vẫn làm nhiệm vụ `up`: tạo, khởi động hoặc cập nhật các service **còn trong mô hình Compose hiện tại**. Khi thêm `--remove-orphans`, Compose còn xóa container thuộc project nhưng ứng với service **không còn được định nghĩa trong mô hình hiện tại**.

Ví dụ đã loại bỏ `worker` khỏi file: `web`, `cache` tiếp tục được quản lý bởi `up`; container `worker` cũ bị gỡ nếu được nhận diện là orphan. Lệnh này thích hợp khi bạn **muốn giữ stack hiện tại hoạt động**, đồng thời dọn các service đã bị loại bỏ có chủ đích.

### 3.2. `docker compose down --remove-orphans`

~~~bash
docker compose -p demo down --remove-orphans
~~~

`down` dừng và gỡ container của các service **được khai báo trong mô hình hiện tại**, đồng thời gỡ network do project tạo mà không phải external theo hành vi mặc định. Thêm `--remove-orphans` để gỡ **cả container của các service không còn khai báo** trong project.

Lệnh này thích hợp khi bạn **muốn hạ toàn bộ môi trường** và dọn cả container đã bị bỏ khỏi mô hình. Các named volume của project không bị xóa chỉ vì có `--remove-orphans`; cần hiểu riêng tác dụng của `-v`.

### 3.3. So sánh với `stop`, `down` và `-v`

Giả sử project `demo` đã tạo `web`, `worker`, `cache`, nhưng YAML hiện tại chỉ còn `web`, `cache`.

| Lệnh | `web`, `cache` được khai báo | Container `worker` orphan | Named volume do Compose quản lý |
| --- | --- | --- | --- |
| `docker compose stop` | Dừng container của service được chọn | Không nhằm dọn orphan | Giữ |
| `docker compose up -d` | Chạy/cập nhật theo cấu hình hiện tại | Thường được giữ; có thể có cảnh báo | Giữ |
| `docker compose up -d --remove-orphans` | Chạy/cập nhật theo cấu hình hiện tại | **Gỡ container orphan** | Mặc định giữ |
| `docker compose down` | Dừng và gỡ các container thuộc mô hình hiện tại | Không chủ động dọn orphan | Mặc định giữ |
| `docker compose down --remove-orphans` | Dừng và gỡ container thuộc mô hình hiện tại | **Gỡ cả orphan** | Mặc định giữ |
| `docker compose down --remove-orphans -v` | Gỡ container và network liên quan | **Gỡ cả orphan** | **Xóa các volume thuộc phạm vi `-v`; có nguy cơ mất dữ liệu** |

`docker compose rm` là lệnh khác: chủ yếu dùng để **xóa container của service đã dừng**, không đồng nghĩa với hành động loại bỏ orphan đang chạy. `docker container prune` lại tác động tới các container **đã dừng trên toàn Docker Engine**, không dựa trên service model của một Compose project. Tránh dùng các lệnh này thay thế nhau khi chưa hiểu phạm vi.

## 4. Ảnh hưởng thực tế khi xóa orphan

### 4.1. Tiến trình và tác vụ đang chạy bị dừng

Một orphan có thể vẫn là worker xử lý hàng đợi, cron-like job, sidecar ghi log hoặc API phiên bản cũ. Xóa container sẽ chấm dứt tiến trình, có thể ngắt tác vụ đang thực hiện. Trước khi xóa, cần xem log, tình trạng job, khả năng retry và liệu có service khác phụ thuộc vào nó.

### 4.2. Log gắn với container và lớp ghi của container bị mất

Khi container bị xóa, log chỉ nằm trong container/log driver cục bộ có thể không còn truy xuất được bằng `docker logs` hoặc `docker compose logs`. File được ứng dụng ghi vào **lớp ghi của container** cũng mất cùng container.

Nếu cần điều tra sự cố hoặc giữ file, hãy thu thập trước khi xóa:

~~~bash
docker logs <ten-container> --tail 100
docker cp <ten-container>:/duong-dan-trong-container ./ban-sao-kiem-tra
~~~

Các dòng trên là **mẫu lệnh**: thay `<ten-container>` và đường dẫn bằng giá trị đã kiểm tra. Không phải file nào trong container cũng cần hay có thể sao chép, và log của hệ thống thu thập tập trung có vòng đời riêng.

### 4.3. Named volume, anonymous volume và bind mount

Có ba trường hợp cần tách riêng:

| Loại lưu trữ | Khi container orphan bị xóa với `--remove-orphans` | Khi thêm `down -v` |
| --- | --- | --- |
| **Named volume** | Không mặc nhiên xóa nội dung chỉ vì container bị gỡ | Compose xóa named volume được khai báo trong phần `volumes:` **của mô hình hiện tại** và thuộc phạm vi quản lý; không giả định mọi volume cũ đều được dọn |
| **Anonymous volume** | Có thể còn tồn tại nhưng không tự được gắn lại khi tạo container mới | `-v` yêu cầu xóa anonymous volume gắn với các container bị gỡ, trong phạm vi thao tác |
| **Bind mount** | Thư mục/file trên host không tự bị xóa | `-v` không xóa dữ liệu trên đường dẫn bind mount của host |

Với volume từng thuộc một service nay bị loại bỏ khỏi YAML, tên volume có thể không còn xuất hiện trong mô hình hiện tại. **Không được mặc định kết luận `down --remove-orphans -v` sẽ dọn sạch mọi volume cũ đó**. Kiểm tra danh sách và nhãn volume riêng trước khi quyết định thao tác dữ liệu.

Với external volume, Compose không sở hữu vòng đời volume và không xóa nó bằng `down -v`. Nếu container đã sử dụng volume hoặc bind mount chung, **xóa container** không đồng nghĩa đã hoàn tất quy trình giải phóng dữ liệu dùng chung.

### 4.4. Network và kết nối giữa service

Một orphan có thể đang nối vào default network của project hoặc network external. Xóa container khiến các kết nối đang dùng container đó bị ngắt. `down` còn thao tác với network do project quản lý; `up` thường giữ hoặc tạo mạng để các service còn khai báo tiếp tục hoạt động.

Nếu một container orphan đang giữ kết nối network, lệnh `down` **không kèm** `--remove-orphans` có thể gặp khó khăn khi gỡ network vì vẫn còn endpoint đang kết nối. Khi điều đó xảy ra, cần kiểm tra container nào thực sự dùng network trước khi quyết định xóa.

### 4.5. Không nhất thiết chỉ tác động lên “container cuối cùng”

Orphan có thể là **một hoặc nhiều** container tương ứng với service đã bị xóa/đổi tên, kể cả nhiều bản sao của một service. Không suy đoán số lượng từ tên service; phải xem danh sách container/nhãn project thực tế.

## 5. Quy trình đánh giá trước khi chạy `--remove-orphans`

Trước mọi thao tác xóa, thực hiện lần lượt các bước sau.

### Bước 1: Cố định Docker context và project

~~~bash
docker context show
docker compose version
docker compose ls --all
~~~

Xác nhận bạn đang kết nối đúng Docker Engine, đúng môi trường dev/test và đúng project name. Nếu project được tạo bằng `-p demo`, phải tiếp tục dùng `-p demo` ở các lệnh liên quan. Đổi project name có thể làm bạn bỏ sót container cũ hoặc thao tác vào project khác.

### Bước 2: Xác nhận bộ file và profile đang dùng

~~~bash
docker compose -p demo config --services
docker compose -p demo config --profiles
docker compose -p demo config
~~~

Nếu trước đó stack chạy bằng nhiều file hoặc một profile cụ thể, hãy **lặp lại chính xác** các tùy chọn đã dùng trước đây khi so sánh, chẳng hạn:

~~~bash
docker compose -p demo -f compose.yaml -f compose.dev.yaml --profile tools config --services
~~~

Đây là ví dụ cú pháp, không phải yêu cầu tự tạo `compose.dev.yaml`. Tập service được nạp phụ thuộc file, profile, môi trường nội suy và cách chọn model. Đừng kết luận service bị xóa có chủ đích khi thực tế bạn chỉ quên một file `-f` hoặc profile.

Lệnh `config` còn giúp kiểm tra xem thay đổi ở `environment`, `depends_on`, `networks` hoặc `volumes` có khiến việc xóa orphan ảnh hưởng đến các service còn lại không.

### Bước 3: Liệt kê container thật của project, kể cả container đang dừng

~~~bash
docker ps -a --filter "label=com.docker.compose.project=demo"
docker ps -a --filter "label=com.docker.compose.project=demo" --filter "label=com.docker.compose.service=worker"
~~~

So sánh nhãn `com.docker.compose.service` của container thực tế với tập service của mô hình Compose hiện tại. Dùng `docker ps -a` vì `docker ps` mặc định **không hiển thị container đã dừng**.

Các tên như `demo-worker-1` chỉ là ví dụ; Compose V1 và V2 có thể dùng cách ghép tên khác nhau. **Nhãn project và service** thích hợp hơn việc đoán tên container từ chuỗi.

### Bước 4: Xác định tác động trước khi xóa

Với từng container nghi là orphan, kiểm tra:

- Có đang chạy job quan trọng, nhận request hoặc xử lý thông điệp chưa hoàn tất không?
- Log có cần giữ phục vụ điều tra sự cố hoặc đối chiếu kiểm thử không?
- Dữ liệu đang nằm trong named volume, anonymous volume, bind mount hay lớp ghi container?
- Có service khác dùng container này qua network, volume hoặc tên DNS không?
- Container thuộc môi trường bạn thực sự có quyền dọn không, hay project name bị dùng chung giữa hai nhóm/job?
- Có thể tạo lại an toàn từ image, cấu hình và dữ liệu đã lưu không?

Nếu chưa xác minh được, **chưa chạy** `--remove-orphans`. Thay vào đó, kiểm tra lại cách chọn project, file/profile và nguồn tạo container.

### Bước 5: Chọn hành động phù hợp

~~~mermaid
flowchart TD
    A["Đã thấy hoặc nghi có orphan"] --> B{"Đúng Docker context,<br/>project, file, profile?"}
    B -->|"Chưa"| C["Xác minh lại cấu hình và nhãn"]
    B -->|"Đúng"| D{"Service cũ còn cần chạy<br/>hoặc có dữ liệu cần giữ?"}
    D -->|"Có / Chưa rõ"| E["Giữ container, thu thập log/dữ liệu,<br/>sửa mô hình nếu bị thiếu service"]
    D -->|"Không"| F{"Muốn giữ stack hiện tại chạy?"}
    F -->|"Có"| G["up -d --remove-orphans"]
    F -->|"Không"| H["down --remove-orphans"]
    G --> I["Kiểm tra project, service, volume sau lệnh"]
    H --> I
~~~

**`--remove-orphans` không phải một lệnh “dry run”.** Việc liệt kê, đối chiếu và lưu dữ liệu cần làm trước khi thêm tùy chọn này. Không có lý do để dùng `-v` chỉ vì muốn xóa orphan container.

## 6. Thực hành: tạo orphan có chủ đích và đánh giá hậu quả

Thí nghiệm mô phỏng một lần thay đổi kiến trúc: ban đầu có `web`, `worker` và `cache`. Sau đó `worker` bị bỏ khỏi file Compose, nhưng container cũ vẫn còn. Ta xem log, xác minh dữ liệu Redis và chỉ cuối cùng mới xóa orphan.

**Điều kiện:** Docker Engine/Desktop đang hoạt động, `docker compose version` chạy được, có quyền tải image và cổng TCP `18088` trên host đang trống. Dùng **thư mục lab riêng**, tránh trùng project name với môi trường có sẵn. Các lệnh sau dành cho project `orphan-lab-demo` và **không cần chạy trên production**.

### Bước 1: Tạo `compose.yaml` phiên bản ban đầu

~~~yaml
name: orphan-lab-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18088:80"

  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        echo "state-within-container" > /tmp/worker-state.txt
        while true; do
          echo "worker-tick"
          sleep 15
        done

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

Trong ví dụ:

- `web` phục vụ trang Nginx ở `http://localhost:18088`.
- `worker` ghi `/tmp/worker-state.txt` **trong lớp ghi container**, sau đó in log lặp lại. File này không được gắn volume.
- `cache` là Redis bật AOF, sử dụng named volume `redis_data` để giữ dữ liệu.
- Compose tạo network mặc định cho project và có thể đặt tên volume là `orphan-lab-demo_redis_data`.

### Bước 2: Khởi động và ghi dữ liệu cần quan sát

~~~bash
docker compose -p orphan-lab-demo config --quiet
docker compose -p orphan-lab-demo up -d
docker compose -p orphan-lab-demo ps -a
docker compose -p orphan-lab-demo logs --tail=10 worker
docker compose -p orphan-lab-demo exec worker cat /tmp/worker-state.txt
docker compose -p orphan-lab-demo exec cache redis-cli SET lesson_state "redis-data-is-kept"
docker compose -p orphan-lab-demo exec cache redis-cli GET lesson_state
~~~

Kết quả kỳ vọng:

- `worker` in `worker-tick`, file `/tmp/worker-state.txt` chứa `state-within-container`.
- Redis trả `OK` cho `SET` và `"redis-data-is-kept"` cho `GET`.
- `docker compose ps -a` hiển thị ba service và container tương ứng.

Lúc này **chưa có orphan** vì cả ba service vẫn được khai báo.

### Bước 3: Xóa **chỉ đoạn `worker:`** trong `compose.yaml`

Sau khi chỉnh sửa, file còn hai service `web`, `cache`. Giữ nguyên phần `volumes:` và các khai báo khác:

~~~yaml
name: orphan-lab-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18088:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

**Không xóa container bằng tay ở bước này.** Kiểm tra mô hình mới:

~~~bash
docker compose -p orphan-lab-demo config --services
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo" --filter "label=com.docker.compose.service=worker"
~~~

`config --services` liệt kê `web` và `cache`. Nhưng bộ lọc nhãn trong `docker ps -a` vẫn cho thấy container `worker` đang tồn tại: nó được tạo bằng mô hình trước và nay không còn có service tương ứng trong mô hình hiện tại.

### Bước 4: Quan sát cảnh báo mà **chưa xóa orphan**

~~~bash
docker compose -p orphan-lab-demo up -d
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
~~~

Compose thường đưa ra cảnh báo có orphan và gợi ý dùng `--remove-orphans`. Nội dung cảnh báo cụ thể tùy phiên bản. Vì **chưa** thêm tùy chọn đó, container `worker` không bị chủ động gỡ chỉ vì thay đổi service model.

Thử xem log cũ của worker nếu container vẫn tồn tại:

~~~bash
docker logs orphan-lab-demo-worker-1 --tail 10
~~~

Tên container trên minh họa quy tắc đặt tên tự sinh của Compose hiện đại. Nếu máy có tên khác, hãy dùng tên thực tế từ `docker ps -a`.

### Bước 5: Đánh giá dữ liệu trước khi loại bỏ

Tại thời điểm này, hãy xác định file nào sẽ bị mất nếu container `worker` bị gỡ:

- `/tmp/worker-state.txt` nằm **trong lớp ghi của worker**, nên sẽ mất khi xóa worker container.
- Redis ghi vào named volume `redis_data` của `cache`; không phải file của worker, và không bị xóa chỉ do `up --remove-orphans`.
- Log chỉ lưu cục bộ của `worker` có thể không truy xuất được sau khi container bị xóa.

Nếu thực sự cần giữ file worker, sao chép **trước** khi xóa:

~~~bash
docker cp orphan-lab-demo-worker-1:/tmp/worker-state.txt ./worker-state-copy.txt
~~~

Đây là bước minh họa có chủ đích: tạo `worker-state-copy.txt` trên host. Nếu container tên khác, dùng tên/ID tìm từ `docker ps -a`. Khi xử lý hệ thống thật, phải đánh giá thêm queue, transaction, checkpoint, secrets và dữ liệu nằm trong volume.

### Bước 6A: Giữ `web`/`cache` chạy và xóa orphan

**Chọn nhánh này nếu muốn tiếp tục vận hành stack hiện tại**:

~~~bash
docker compose -p orphan-lab-demo up -d --remove-orphans
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
docker compose -p orphan-lab-demo exec cache redis-cli GET lesson_state
~~~

Kết quả kỳ vọng:

- Container `worker` biến mất khỏi danh sách project.
- `web` và `cache` tiếp tục tồn tại theo mô hình mới.
- `GET lesson_state` vẫn trả `"redis-data-is-kept"`; named volume Redis được giữ lại.
- Không còn lệnh `docker logs` trực tiếp tới **container worker đã bị xóa**.

Nếu cần kiểm tra volume:

~~~bash
docker volume ls --filter "label=com.docker.compose.project=orphan-lab-demo"
~~~

Giá trị trong Redis chứng minh dữ liệu còn ở **named volume**. Nó không chứng minh file trong lớp ghi worker đã được bảo toàn; hai nguồn dữ liệu có vòng đời khác nhau.

### Bước 6B: Lựa chọn thay thế — hạ toàn bộ stack cùng orphan

**Nếu mục tiêu là dừng và gỡ cả stack**, hãy chọn lệnh sau **thay cho bước 6A**, khi worker vẫn còn:

~~~bash
docker compose -p orphan-lab-demo down --remove-orphans
docker ps -a --filter "label=com.docker.compose.project=orphan-lab-demo"
docker volume ls --filter "label=com.docker.compose.project=orphan-lab-demo"
~~~

Kết quả kỳ vọng: container `web`, `cache` và `worker` orphan đều bị gỡ. Named volume Redis vẫn còn do không có `-v`. Nếu muốn dựng lại các service **đang khai báo** (`web`, `cache`), dùng:

~~~bash
docker compose -p orphan-lab-demo up -d
docker compose -p orphan-lab-demo exec cache redis-cli GET lesson_state
~~~

Kết quả `GET` vẫn là `"redis-data-is-kept"`, miễn là volume Redis và cùng project name được giữ nguyên.

### Bước 7: Dọn thí nghiệm một cách có chủ đích

Dù bạn đã chọn nhánh 6A hay 6B, sau khi đã hoàn tất bài thực hành, hãy bảo đảm file Compose hiện tại vẫn mô tả `web`, `cache`, rồi dọn các container/network:

~~~bash
docker compose -p orphan-lab-demo down
~~~

Lệnh này giữ named volume; có thể chạy lại lab mà còn dữ liệu Redis. **Chỉ nếu đây thực sự là dữ liệu thử nghiệm có thể xóa**, và bạn muốn xóa cả volume đang khai báo:

~~~bash
docker compose -p orphan-lab-demo down -v
~~~

Trước khi làm trên dự án thật, không nên giả định `-v` chỉ xóa dữ liệu của orphan: nó có thể xóa **named volume của các service đang được khai báo**, như volume Redis ở lab này.

## 7. Ba kịch bản dễ xóa nhầm orphan

### Kịch bản A: Service `worker` “biến mất” do quên file override

Trước đây ứng dụng được chạy bằng:

~~~bash
docker compose -p shop -f compose.yaml -f compose.worker.yaml up -d
~~~

Sau đó một người chỉ dùng:

~~~bash
docker compose -p shop -f compose.yaml up -d --remove-orphans
~~~

Nếu `worker` chỉ được khai báo trong `compose.worker.yaml`, một cách chọn mô hình không đầy đủ có thể khiến container `worker` bị xem là orphan và bị xóa, dù nhóm vẫn cần nó. Giải pháp là **khôi phục đúng tổ hợp `-f`** khi quản lý project, rồi mới quyết định có service dư thừa thật sự hay không.

### Kịch bản B: Service hỗ trợ nằm trong profile riêng

Một service debug hoặc test có thể được đặt trong profile:

~~~yaml
services:
  web:
    image: nginx:alpine

  inspector:
    image: alpine:3.21
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 60; done"]
~~~

Khi thay đổi `--profile debug` hoặc `COMPOSE_PROFILES` giữa các phiên, tập service được chọn có thể thay đổi. Hãy kiểm tra profiles, tên project và mô hình cấu hình trước khi dọn. **Không giả định profile không kích hoạt đồng nghĩa với container được phép xóa**; người khác có thể đang dùng service đó để chẩn đoán.

### Kịch bản C: Hai job CI dùng trùng project name

Pipeline A và B cùng dùng:

~~~bash
docker compose -p ci-test up -d
~~~

nhưng hai job có tệp Compose khác nhau. Nếu một job chạy `--remove-orphans`, nó có thể ảnh hưởng tới container do job kia tạo trong **cùng project**. Nên đặt project name **duy nhất cho từng job/phiên kiểm thử**, ví dụ `ci_1042`, `ci_1043`, và dọn theo đúng project sau khi job kết thúc.

Project name là ranh giới quản lý, không phải cơ chế cô lập tuyệt đối dữ liệu host. Nếu hai job vẫn dùng chung bind mount, external volume/network hoặc cổng host, chúng có thể ảnh hưởng nhau dù project name khác nhau.

## 8. Câu hỏi cần trả lời khi quyết định dọn trong môi trường thật

Để đánh giá một orphan là **an toàn để xóa**, nên có bằng chứng cho cả bốn nhóm:

| Nhóm đánh giá | Bằng chứng cần có | Hành động khi chưa rõ |
| --- | --- | --- |
| **Danh tính và phạm vi** | Đúng Docker context, project name, file/profile và nhãn container | Dừng kế hoạch xóa, xác minh lại mô hình Compose |
| **Vòng đời ứng dụng** | Service cũ đã được thay thế, không còn request/job phụ thuộc | Kiểm tra owner, log, healthcheck, queue hoặc trạng thái job |
| **Dữ liệu và khôi phục** | Biết dữ liệu nào nằm ở writable layer, named/anonymous volume, bind mount; có backup cần thiết | Xuất log/file quan trọng, xác minh mount, backup trước |
| **Hệ quả sau dọn** | Đã xác định có cần tiếp tục chạy service khác hay hạ cả stack; có bước xác nhận sau lệnh | Chọn rõ `up --remove-orphans` hoặc `down --remove-orphans`, tránh thêm `-v` theo thói quen |

Trước khi chạy lệnh ảnh hưởng đến container, có thể dùng bộ lệnh chỉ đọc:

~~~bash
docker context show
docker compose -p demo config --services
docker compose -p demo ps -a
docker ps -a --filter "label=com.docker.compose.project=demo"
docker volume ls --filter "label=com.docker.compose.project=demo"
docker network ls --filter "label=com.docker.compose.project=demo"
~~~

Bộ lệnh trên cho biết phạm vi và tài nguyên đang thấy; với stack có nhiều file/profile, cần truyền **đúng các tùy chọn `-f` và `--profile`** khi kiểm tra.

## 9. Khắc phục sự cố thường gặp

| Triệu chứng | Diễn giải có thể đúng | Cách xử lý |
| --- | --- | --- |
| Compose cảnh báo orphan khi chạy `up` | Có container cùng project của service không thuộc mô hình hiện tại | Kiểm tra `-p`, `-f`, profiles và nhãn trước khi dùng flag |
| Dùng `--remove-orphans` làm một worker đang chạy biến mất | Worker không còn thuộc service model hiện tại; flag cho phép xóa nó | Khôi phục cấu hình đúng, xem log/backup; dựng lại worker nếu còn cần |
| `down` báo network còn endpoint hoặc không gỡ được | Có container khác vẫn kết nối network, có thể gồm orphan | Liệt kê container/network, xác định chủ sở hữu trước khi gỡ |
| `down --remove-orphans` xong volume vẫn còn | `--remove-orphans` xử lý container, không tự xóa named volume | Đánh giá nhu cầu giữ dữ liệu; chỉ dùng `-v` khi được phép xóa |
| Dùng `down -v` xong Redis mất dữ liệu | Named volume của mô hình hiện tại đã bị xóa | Khôi phục từ backup nếu có; tránh `-v` cho dữ liệu cần giữ |
| Một container ngoài project không bị xóa | Nó có project label khác hoặc không phải container do Compose của project này quản lý | Kiểm tra labels; không mở rộng lệnh dọn ra toàn Docker Engine một cách tùy tiện |
| Sau thay tên service vẫn còn container tên cũ | Container thuộc service cũ chưa bị dọn | Kiểm tra log/data và cân nhắc `--remove-orphans` khi đã xác nhận |
| Không thấy cảnh báo orphan nhưng nghi vẫn còn container cũ | Có thể chọn project sai, dùng cách kiểm tra không hiển thị container đã dừng hoặc đã cấu hình bỏ qua phát hiện orphan | Dùng `docker ps -a` lọc nhãn và kiểm tra project/file/profile |

### Biến `COMPOSE_IGNORE_ORPHANS` có phải là cách dọn an toàn?

Compose hỗ trợ biến môi trường `COMPOSE_IGNORE_ORPHANS` để **tắt phát hiện orphan** trong các trường hợp tương thích nhất định. Biến này **không xóa container**, không biến orphan thành tài nguyên an toàn và không giải quyết việc dùng sai project/file/profile. Nếu thấy môi trường đã bật biến này, phải chủ động kiểm tra nhãn/container thay vì dựa vào việc không xuất hiện cảnh báo.

## 10. Tự kiểm tra kiến thức

**Câu 1.** Một service `worker` vẫn chạy nhưng đã bị bỏ khỏi file Compose hiện tại. Nó có thể là orphan không?  
**Đáp án:** Có. Orphan phụ thuộc quan hệ giữa container của project và mô hình service hiện tại, không phụ thuộc việc container chạy hay dừng.

**Câu 2.** `docker compose up -d --remove-orphans` khác `docker compose down --remove-orphans` ở đâu?  
**Đáp án:** `up` tiếp tục tạo/chạy các service còn khai báo và gỡ orphan; `down` gỡ cả các container service đang khai báo cùng orphan và network do project quản lý.

**Câu 3.** Vì sao quên `-f compose.worker.yaml` có thể nguy hiểm khi dùng `--remove-orphans`?  
**Đáp án:** Compose nhận mô hình khác, không còn service `worker` trong tập cấu hình được chọn; container worker cũ có thể bị xem là orphan và bị xóa.

**Câu 4.** `--remove-orphans` có tự xóa named volume Redis không?  
**Đáp án:** Không. Nó là tùy chọn loại bỏ **container orphan**. Việc xóa volume liên quan tới `-v` hoặc hành động quản lý volume riêng, cần đánh giá dữ liệu.

**Câu 5.** Container orphan chứa file ở `/tmp/session.txt` không mount volume. Điều gì xảy ra khi xóa container?  
**Đáp án:** File trong lớp ghi container bị mất; muốn giữ phải xuất hoặc lưu vào vị trí bền vững trước khi xóa.

**Câu 6.** Muốn giữ `web`/`cache` đang chạy nhưng dọn worker không còn khai báo, chọn gì sau khi xác minh an toàn?  
**Đáp án:** `docker compose -p TEN_PROJECT up -d --remove-orphans`.

**Câu 7.** Tại sao `docker container prune` không phải cách thay thế tương đương?  
**Đáp án:** Nó làm việc với container đã dừng trên Docker Engine, không dựa trên mô hình service của một Compose project; orphan lại có thể đang chạy.

## Tài liệu tham khảo

- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): `--remove-orphans` trong quá trình tạo/khởi động service.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): `--remove-orphans`, `--volumes`, network và các tài nguyên bị xóa.
- Docker Docs — [`docker compose ps`](https://docs.docker.com/reference/cli/docker/compose/ps/): xem container, trạng thái và tùy chọn hiển thị orphan.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): xem mô hình đã phân tích, danh sách service/profile.
- Docker Docs — [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): `-p`, `COMPOSE_PROJECT_NAME`, `name:` và phạm vi project.
- Docker Docs — [Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/): thay đổi tập service theo profile.
- Docker Docs — [Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_IGNORE_ORPHANS` và các biến điều khiển Compose.
