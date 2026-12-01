# Đánh giá tác động của tên tài nguyên cố định tới khả năng cô lập

Docker Compose cho phép chạy cùng một cấu hình ứng dụng nhiều lần, chẳng hạn để hai lập trình viên dùng chung máy thử nghiệm hoặc để các job CI chạy song song. Mức độ độc lập của từng lần chạy phụ thuộc lớn vào **project name** và cách đặt tên container, network, volume. Nếu đặt tên cố định không đúng chỗ, hai project có thể va chạm, không khởi động được, hoặc dùng chung dữ liệu khi người thiết kế tưởng rằng chúng đã được cô lập.

Đây là bài thuộc chương **Project và định danh** của module **DEVOPS_DOCKER_COMPOSE**. Qua ví dụ thực hành, ta sẽ đánh giá tên tự sinh theo project so với tên cố định; nhận diện phạm vi tài nguyên dùng chung; chọn chiến lược đặt tên phù hợp cho stack phát triển và kiểm thử tích hợp có service, network, volume, biến môi trường, healthcheck, secrets và dữ liệu cần giữ.

## 1. Project name tạo ra ranh giới như thế nào?

Compose xem một nhóm service và tài nguyên liên quan là một **project**. Project name giúp phân biệt hai lần triển khai cùng cấu hình trên **cùng Docker daemon**. Khi bạn để Compose tự đặt tên, tên project thường được dùng làm tiền tố hoặc nhãn để định danh container, network và named volume do project quản lý.

Ví dụ một cấu hình khai báo service `api` và volume `data`, không đặt tên cố định:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - data:/data

volumes:
  data:
```

Nếu chạy cùng file bằng hai project name:

```bash
docker compose -p blue -f compose.yaml up -d
docker compose -p green -f compose.yaml up -d
```

Compose V2 thông thường tạo các tên khác nhau:

| Loại tài nguyên | Project `blue` | Project `green` |
| --- | --- | --- |
| Container service `api` | `blue-api-1` | `green-api-1` |
| Network `default` | `blue_default` | `green_default` |
| Named volume `data` | `blue_data` | `green_data` |
| Nhãn Compose quản lý project | `com.docker.compose.project=blue` | `com.docker.compose.project=green` |

Tên container có thể khác khi dùng chế độ tương thích hoặc phiên bản triển khai khác; điều cốt lõi là **Compose phân biệt tài nguyên theo project**. Hầu hết thao tác `docker compose ps`, `down`, `logs` sẽ nhắm đúng project đã chọn, miễn là người thực thi dùng đúng cấu hình, context và project name.

Lưu ý quan trọng:

- Đây là ranh giới **quản lý tài nguyên trong Compose**, không phải một sandbox bảo mật tuyệt đối. Những container có quyền Docker socket, volume mount, network/host đặc biệt hoặc quyền hệ thống rộng vẫn có thể vượt qua sự tách biệt ở mức project.
- Project name chỉ có ý nghĩa trong phạm vi **Docker daemon/context mà CLI đang kết nối**. Hai daemon khác nhau có namespace tài nguyên riêng. Hai terminal trên cùng máy có thể thao tác với daemon khác nhau nếu chọn context khác.
- Cùng project name có thể khiến hai bộ file Compose vô tình xem tài nguyên của nhau là cùng project. Vì vậy project name phải đủ độc lập khi chạy song song.

## 2. Cách xác định tên project và mức ưu tiên

Trong Docker Compose V2, thứ tự ưu tiên thường là:

1. Tùy chọn dòng lệnh `-p` hoặc `--project-name`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Trường `name:` cấp cao nhất trong cấu hình Compose; nếu dùng nhiều file `-f`, giá trị cuối cùng theo thứ tự hợp nhất được áp dụng.
4. Tên thư mục project được xác định từ đường dẫn cấu hình.
5. Tên thư mục làm việc nếu không có đường dẫn cấu hình để suy ra.

Ví dụ:

```yaml
name: billing-dev

services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
```

Lệnh `docker compose -p billing-test up -d` sẽ dùng project `billing-test`, ghi đè `name: billing-dev`. Trong CI, ưu tiên `-p` để chọn một tên riêng cho từng job/run; trong dự án phát triển cố định, `name:` có thể giúp cả nhóm dùng tên dễ dự đoán. Đổi project name giữa hai lần chạy thường tạo ra **tập container, network và named volume mới**, chứ không tự di chuyển dữ liệu từ project cũ.

Project name nên gồm chữ thường, chữ số, dấu gạch ngang hoặc gạch dưới; ký tự đầu cần là chữ thường hoặc chữ số. Tránh sử dụng tên trùng trong các job song song và đừng thay đổi tên tùy tiện khi dữ liệu volume cần được giữ qua nhiều lần `up`/`down`.

## 3. “Tên cố định” có thể vô hiệu hóa tiền tố project ở đâu?

Một số khóa Compose dùng tên chính xác được cung cấp, **không tự thêm project prefix**. Đây là điểm cần kiểm tra khi review YAML:

| Khai báo | Tên tài nguyên được tạo hoặc dùng | Tác động tới cô lập |
| --- | --- | --- |
| Không khai báo `container_name` | Container do Compose tự đặt tên theo project/service/replica | Các project có thể chạy cùng service mà không va chạm tên container. |
| `container_name: shared-api` | Tên container đúng là `shared-api` trong daemon | Hai project tạo container cùng tên sẽ va chạm; service không thể scale vượt một container khi dùng `container_name`. |
| `networks: private: {}` | Tên managed network thường là `<project>_private` | Tạo network riêng cho mỗi project theo mặc định. |
| `networks.private.name: shared-net` | Network có tên chính xác `shared-net` | Không còn tiền tố project; có thể bị trùng tên hoặc va chạm quyền quản lý giữa project. |
| `volumes: data: {}` | Tên managed named volume thường là `<project>_data` | Hai project được tách dữ liệu theo tên volume mặc định. |
| `volumes.data.name: shared-data` | Volume có tên chính xác `shared-data` | Có nguy cơ cùng tham chiếu dữ liệu hoặc phát sinh cảnh báo/xung đột quyền sở hữu. |
| `external: true` trên network/volume | Tham chiếu tài nguyên đã tồn tại bên ngoài vòng đời project | Chia sẻ **có chủ đích**; Compose không tự tạo và không xóa external resource khi `down`. |
| Bind mount `./data:/var/data` | Đường dẫn host được resolve từ cấu hình/môi trường chạy | Project khác có thể cùng mount đúng thư mục đó; tên project không tự chia tách đường dẫn host. |
| `ports: ["8080:80"]` | Cùng cổng `8080` trên cùng IP host | Chỉ một tiến trình/container có thể bind cùng một địa chỉ IP, giao thức và cổng tại một thời điểm; project prefix không giải quyết xung đột cổng. |

Các tên tài nguyên Docker nói trên được phân giải trong phạm vi daemon. Không nên hiểu “global” là duy nhất trên mọi máy hoặc mọi Docker context; nhưng **trong cùng daemon**, tên container và tên network/volume có các quy tắc định danh và xung đột riêng.

### Tên của service, hostname và network alias không giống `container_name`

Service `api` có thể tồn tại trong nhiều project vì Compose dùng project name để tách tài nguyên. Trên network riêng của từng project, các container có thể dùng tên service `api` để liên lạc nội bộ mà không ảnh hưởng đến service `api` của project khác.

Thuộc tính `hostname` đặt hostname nhìn từ bên trong container; nó không thay thế cho project name hay `container_name` của Docker daemon. `networks.<network>.aliases` đặt các bí danh DNS trong phạm vi network tương ứng; nếu hai project cùng kết nối một **external network** và dùng alias giống nhau, phân giải tên có thể không ổn định hoặc trả về một trong nhiều container. Tránh dựa vào một alias chung nếu các project cần được định tuyến độc lập.

## 4. Minh họa va chạm với tên cố định

Xét một file `compose.fixed.yaml`:

```yaml
services:
  api:
    image: alpine:3.20
    container_name: demo-api
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backplane
    volumes:
      - state:/state

networks:
  backplane:
    name: demo-backplane

volumes:
  state:
    name: demo-state
```

Nếu hai đội định chạy cùng cấu hình bằng project `blue` và `green` trên **cùng daemon**, cả hai sẽ yêu cầu:

```text
Project blue                       Project green
   │                                    │
   ├─ container_name: demo-api ◄────────┤  trùng tên container
   ├─ network name: demo-backplane ◄────┤  trùng tên network
   └─ volume name: demo-state ◄─────────┘  trùng tên volume
```

Hậu quả có thể xảy ra:

1. **Container:** Docker không thể có hai container cùng tên `demo-api` trên một daemon. Project chạy sau thường thất bại với thông báo trùng tên. Ngay trong một project, `container_name` cũng ngăn Compose scale service đó lên nhiều replica.
2. **Network:** Tên `demo-backplane` không được project prefix. Với network managed do Compose tạo, CLI có thể cảnh báo hoặc từ chối sử dụng network cùng tên thuộc project khác vì nhãn sở hữu không khớp; không được suy luận rằng hai project sẽ chia sẻ mạng an toàn.
3. **Volume:** Tên `demo-state` cũng không được project prefix. Tùy tình huống, Compose có thể cảnh báo về volume tồn tại không đúng project hoặc tham chiếu vào volume sẵn có. Khi cùng volume được mount, dữ liệu có thể bị đọc/ghi chéo. **Tên project khác nhau không đảm bảo độc lập dữ liệu nếu tên volume thực trùng nhau.**
4. **Dọn dẹp:** Tài nguyên có tên cố định nhưng được khai báo là **managed** có thể chịu tác động của các lệnh dọn theo project đã tạo ra nó. Đặc biệt, `docker compose down --volumes` có khả năng xóa volume managed khai báo trong cấu hình nếu không bị tài nguyên khác giữ; không dựa vào tên để quyết định rằng dữ liệu của project khác được bảo vệ.

Trong bài học này, **không cần chạy đồng thời** hai project với file cố định để gây lỗi thật. Chỉ cần kiểm tra cấu hình bằng:

```bash
docker compose -p blue -f compose.fixed.yaml config --quiet
docker compose -p green -f compose.fixed.yaml config --quiet
```

Hai lệnh xác nhận cú pháp nhưng **không kiểm tra xung đột tài nguyên lúc khởi tạo**. Khi phân tích cấu hình đầy đủ, cần xem trực tiếp các trường `container_name`, `networks.*.name` và `volumes.*.name`, kết hợp trạng thái tài nguyên thật trên daemon. Không coi việc `config --quiet` thành công là bằng chứng hai project có thể chạy song song.

## 5. Thực hành đối chứng: hai project tự sinh tên và độc lập dữ liệu

Hãy dùng một Docker daemon dành cho thực hành và một thư mục mới, nơi không có file Compose khác. Tạo `compose.yaml`:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - state:/state

volumes:
  state:
```

Không cần đặt `container_name`, `name` cho network hay volume. Tạo hai project độc lập:

```bash
docker context show
docker compose -p lab-a -f compose.yaml config --quiet
docker compose -p lab-b -f compose.yaml config --quiet

docker compose -p lab-a -f compose.yaml up -d
docker compose -p lab-b -f compose.yaml up -d

docker compose -p lab-a -f compose.yaml ps
docker compose -p lab-b -f compose.yaml ps
```

Ghi dữ liệu khác nhau từ hai container:

```bash
docker compose -p lab-a -f compose.yaml exec -T app sh -c 'printf "alpha\n" > /state/owner.txt'
docker compose -p lab-b -f compose.yaml exec -T app sh -c 'printf "beta\n" > /state/owner.txt'

docker compose -p lab-a -f compose.yaml exec -T app cat /state/owner.txt
docker compose -p lab-b -f compose.yaml exec -T app cat /state/owner.txt
```

Kỳ vọng project `lab-a` đọc được `alpha`, còn `lab-b` đọc được `beta`. Đây là bằng chứng ở mức thực hành rằng mỗi project đang dùng volume riêng, dù service và đường dẫn mount bên trong container giống hệt nhau.

Xem tài nguyên và nhãn nhận diện:

```bash
docker volume inspect lab-a_state
docker volume inspect lab-b_state

docker network ls --filter label=com.docker.compose.project=lab-a
docker network ls --filter label=com.docker.compose.project=lab-b

docker volume ls --filter label=com.docker.compose.project=lab-a
docker volume ls --filter label=com.docker.compose.project=lab-b
```

Compose V2 thông thường tạo `lab-a_default`, `lab-b_default`, `lab-a_state`, `lab-b_state`. Nhãn `com.docker.compose.project` giúp kiểm kê tài nguyên managed do Compose tạo. Tuy nhiên, nhãn không phải cơ chế phân quyền bảo mật; Docker daemon vẫn có quyền quản lý tất cả tài nguyên trong phạm vi được cấp.

Hạ hai stack mà giữ dữ liệu cho lần thực hành kế tiếp:

```bash
docker compose -p lab-a -f compose.yaml down
docker compose -p lab-b -f compose.yaml down

docker volume inspect lab-a_state
docker volume inspect lab-b_state
```

`down` thông thường dọn container và network, **không xóa named volume**. Nếu dựng lại với đúng `-p` và cùng file, `owner.txt` vẫn có mặt. Muốn dọn cả volume của lab, hãy xác nhận không cần dữ liệu và có backup phù hợp trước khi dùng `down --volumes` hoặc xóa từng volume đã xác định rõ. Không chạy `docker volume prune` hay `docker system prune` toàn cục chỉ vì muốn dọn hai project mẫu.

## 6. Khi nào chia sẻ tên cố định là chủ đích?

Không phải mọi trường hợp dùng tài nguyên chung đều sai. Ví dụ một reverse proxy trung tâm có thể kết nối với nhiều stack qua một external network; hai service có thể chủ động trao đổi tệp qua một external volume. Vấn đề là **sở hữu và phạm vi phải được công khai trong thiết kế**, không bị phát sinh do vô tình trùng tên.

Thay vì giả vờ rằng một tài nguyên có tên cố định thuộc độc quyền từng project, hãy khai báo rõ `external: true` nếu tài nguyên đã được quản lý bên ngoài Compose project hiện tại:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared_state:/share

volumes:
  shared_state:
    external: true
    name: compose-demo-shared-v12
```

Trong file `compose.external.yaml` này, mỗi project vẫn có container và default network riêng, nhưng mount cùng named volume `compose-demo-shared-v12`. Do đã đánh dấu `external: true`, Compose **không tạo** volume nếu chưa tồn tại và **không xóa** volume này khi `down`, kể cả với `down --volumes`.

### Thử chia sẻ volume có kiểm soát

Chỉ thực hiện trên daemon thực hành. **Trước tiên kiểm tra** tên `compose-demo-shared-v12` có tồn tại không:

```bash
docker volume inspect compose-demo-shared-v12
```

Nếu lệnh trên thành công, **không dùng lại tên đó**: chọn tên thực hành khác và cập nhật đồng bộ cả lệnh lẫn Compose file để tránh ghi đè dữ liệu ngoài ý muốn. Nếu lệnh báo không có volume, bạn có thể tạo một volume mới dành cho bài học:

```bash
docker volume create --label practice=project-identifiers-008 compose-demo-shared-v12

docker compose -p share-a -f compose.external.yaml up -d
docker compose -p share-b -f compose.external.yaml up -d

docker compose -p share-a -f compose.external.yaml exec -T worker sh -c 'printf "from-a\n" > /share/note.txt'
docker compose -p share-b -f compose.external.yaml exec -T worker cat /share/note.txt
```

Project `share-b` sẽ thấy `from-a`: đây là **chia sẻ có chủ đích**. Nếu ứng dụng thực tế cùng ghi một file hoặc database, phải có cơ chế khóa, giao thức ứng dụng hoặc thiết kế truy cập an toàn. Named volume không tự xử lý xung đột ghi đồng thời.

Dọn hai project mà vẫn giữ external volume:

```bash
docker compose -p share-a -f compose.external.yaml down
docker compose -p share-b -f compose.external.yaml down
docker volume inspect compose-demo-shared-v12
```

Chỉ khi xác nhận đây là volume **do chính bài thực hành tạo, không còn container sử dụng và dữ liệu được phép xóa**, mới dùng `docker volume rm compose-demo-shared-v12`. Lệnh `down` không thay bạn quản lý vòng đời external volume.

Tương tự, network cố định dành cho nhiều project có thể được quản lý trước bằng `docker network create` và mỗi project tham chiếu:

```yaml
networks:
  edge:
    external: true
    name: organization-edge
```

Đây là quyết định thiết kế **giảm cô lập mạng**, vì các container cùng mạng có thể nhìn thấy địa chỉ hoặc dịch vụ của nhau tùy cấu hình và chính sách bảo mật. Cần quy định rõ tên service/alias, tài khoản được phép kết nối và trách nhiệm tạo/xóa network. Không dùng network chung chỉ để tránh việc hai project bị lỗi trùng tên.

## 7. Rủi ro ngoài tên Docker resource: cổng, đường dẫn và secrets

Ngay cả khi đặt tên tự động cho mọi container, network và volume, hai stack vẫn có thể ảnh hưởng nhau qua các tài nguyên sau:

### Cổng host

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Hai project cùng publish cổng `127.0.0.1:8080` trên cùng host/daemon thường không thể chạy đồng thời vì cổng bị chiếm. Cách xử lý là dùng host port khác nhau, để Docker cấp host port động khi phù hợp, hoặc chỉ dùng kết nối nội bộ network mà không publish cổng host trong bài kiểm thử tích hợp. **Đổi project name không giải quyết xung đột port.**

### Bind mount và đường dẫn host

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./runtime-data:/data
```

Nếu hai project chạy từ cùng thư mục cấu hình, cả hai thường dùng chung `./runtime-data` trên host; đó không phải named volume có project prefix. Muốn tách dữ liệu, hãy cấp thư mục làm việc hoặc đường dẫn mount riêng cho mỗi project; kiểm tra đường dẫn đã được Compose resolve bằng cách xem cấu hình đã nội suy. Với Docker Desktop/daemon từ xa, cần hiểu thêm filesystem nào thực sự được daemon mount.

### Secrets, cấu hình và định danh DNS

- Hai project dùng cùng đường dẫn tệp secrets hoặc cùng nguồn biến môi trường có thể truy cập chung **nguồn bí mật trên host**; project prefix không tự tạo bản copy hoặc quyền riêng. Dùng secret store, phân quyền và bộ giá trị riêng theo môi trường.
- Service cùng tên được resolve riêng trên network riêng. Khi dùng external network chung hoặc alias chung, phải có quy tắc DNS và định tuyến cụ thể để tránh kết nối nhầm môi trường.
- `healthcheck`, `depends_on` và thứ tự khởi động chỉ giúp điều phối vòng đời dịch vụ; **chúng không tạo cô lập dữ liệu hay mạng**.
- Image được chia sẻ qua cache của Docker daemon theo tag/digest; hai project có thể cùng dùng image mà không có nghĩa chúng chia sẻ volume. Dùng image digest đã xác minh khi cần tái tạo build/CI một cách nhất quán.

## 8. Tác động khi mở rộng, cập nhật và dọn dẹp

Tên cố định thường phát sinh “nợ vận hành” theo thời gian:

| Hoạt động | Nếu để Compose tự đặt tên | Nếu lạm dụng tên cố định |
| --- | --- | --- |
| Chạy song song hai nhánh phát triển | Hai project name riêng thường có container/network/volume riêng | Có thể trùng `container_name`, `networks.name` hoặc `volumes.name`. |
| Chạy nhiều job CI cùng daemon | Đặt `-p` duy nhất theo run/job giúp tránh va chạm tài nguyên Compose | Job có thể tranh container chung hoặc đọc/ghi cùng dữ liệu. |
| Scale service `docker compose up --scale api=3` | Service có thể tạo nhiều container với tên tự sinh | Service khai báo `container_name` không thể scale lớn hơn một container. |
| Đổi project name | Có thể tạo bộ tài nguyên mới; cần kế hoạch chuyển dữ liệu giữa volume cũ và mới | Tài nguyên có `name` cố định có thể vẫn cùng một tên, dẫn đến va chạm hoặc ngoài ý muốn dùng chung. |
| `docker compose down` | Dọn container/network của đúng project; mặc định giữ named volume | Phải xác minh tài nguyên managed cố định có bị dùng ở nơi khác không trước khi xóa. |
| `docker compose down --volumes` | Có thể xóa named volume managed thuộc project (trừ external) | Tên cố định không bảo vệ volume có dữ liệu của workload khác; rủi ro xóa nhầm lớn hơn nếu chia sẻ không có chủ đích. |

Khi chạy nhiều job CI, hãy sinh project name duy nhất từ thông tin job/run đã chuẩn hóa, kiểm tra độ dài và ký tự hợp lệ, đồng thời có bước dọn sau job. Nếu mỗi job có database, cache, worker riêng, để Compose tự tạo named volume và network theo project. Nếu cần cache chung, tách rõ tài nguyên cache dùng chung khỏi dữ liệu test và khai báo external có chủ sở hữu.

Một số nhóm dùng `container_name` để viết script `docker exec demo-api ...` cho thuận tiện. Cách này trói script vào tên daemon-global. Với Compose, nên gọi theo service và project:

```bash
docker compose -p lab-a -f compose.yaml exec -T app sh -c 'id'
docker compose -p lab-b -f compose.yaml logs app
```

Nhờ vậy script có thể áp dụng cho nhiều project mà không cần chiếm một tên container cố định. Nếu hệ thống tích hợp bên ngoài thật sự yêu cầu tên không đổi, phải tài liệu hóa phạm vi daemon, chủ sở hữu, giới hạn scale và tác động khi deploy song song.

## 9. Quy trình đánh giá tên tài nguyên trong code review

Khi review một tệp Compose hoặc xử lý lỗi do hai project ảnh hưởng nhau, hãy lần lượt:

1. **Xác nhận context và project:** kiểm tra `docker context show`, `docker compose config`, cách chọn `-p`, `COMPOSE_PROJECT_NAME`, `name:`. Tránh để hai job độc lập dùng chung project name.
2. **Tìm các tên Docker cố định:** rà soát `container_name`, `networks.*.name`, `volumes.*.name` và tài nguyên `external: true`. Với mỗi tên, hỏi đó là tài nguyên riêng hay đã được thống nhất dùng chung.
3. **Tìm các điểm chia sẻ ngoài project:** host ports, bind mounts, secret sources, external network và alias. Đây là các điểm dễ khiến project vốn tách container vẫn giao thoa.
4. **Đánh giá rủi ro và chủ sở hữu:** ai được tạo, sửa, sao lưu và xóa từng tài nguyên? Nếu có external volume chứa database, ai chịu trách nhiệm bảo vệ dữ liệu?
5. **Kiểm chứng trong môi trường thử nghiệm:** thử chạy hai project với tên khác nhau, kiểm tra `docker compose ps`, network/volume label, nội dung mount và kết quả service DNS. Không chạy thử xung đột lên daemon production.
6. **Chốt quy ước:** dùng tên tự sinh cho tài nguyên private; dùng `external` khi thật sự cần dùng chung; giữ tài liệu tên cố định, phạm vi truy cập, backup và thao tác cleanup.

Các lệnh kiểm tra nhanh:

```bash
docker context show
docker compose -p lab-a -f compose.yaml config --quiet
docker compose -p lab-a -f compose.yaml config
docker compose -p lab-a -f compose.yaml ps -a
docker volume ls --filter label=com.docker.compose.project=lab-a
docker network ls --filter label=com.docker.compose.project=lab-a
```

`docker compose config` có thể in toàn bộ giá trị môi trường đã nội suy hoặc cấu hình nhạy cảm; nếu chỉ cần kiểm tra cú pháp hãy dùng `--quiet` và tránh đưa output chi tiết vào log công khai.

## 10. Checklist và câu hỏi tự kiểm tra

- [ ] Mỗi môi trường chạy song song có project name riêng, xác định rõ bằng `-p` hoặc cấu hình tương đương.
- [ ] Các service thông thường không khai báo `container_name` nếu cần chạy song song hoặc scale.
- [ ] Network và named volume riêng để Compose tự đặt tên theo project, không ép `name` cố định vô lý.
- [ ] Tài nguyên chủ động dùng chung được đánh dấu `external: true`, có quy định về quyền truy cập và vòng đời.
- [ ] Host ports và bind mounts cũng được tách theo từng project khi cần, không chỉ tách tên Docker resource.
- [ ] Secrets, biến môi trường và network aliases không vô tình trỏ về cùng tài nguyên của môi trường khác.
- [ ] Không dùng `down --volumes` hoặc prune toàn cục khi chưa xác minh dữ liệu cần giữ và đúng phạm vi.
- [ ] Đã thử cùng một Compose file trên hai project độc lập và kiểm tra container, network, volume, dữ liệu thực tế.

**Câu hỏi 1:** Hai job dùng `-p test-101` và `-p test-102` nhưng cùng khai báo `container_name: my-api`. Chúng có thể chạy đồng thời trên cùng daemon không? **Không.** Tên container là duy nhất trong daemon, nên project sau sẽ vướng xung đột; ngoài ra còn mất khả năng scale service.

**Câu hỏi 2:** Hai project dùng cùng `volumes.data.name: production-db` nhưng khác project name. Có chắc dữ liệu tách biệt không? **Không.** Cần xem volume thực được tạo, nhãn quản lý và kết quả mount; tên volume tĩnh không được project prefix và có thể làm phát sinh xung đột hoặc dùng chung dữ liệu. Nếu mục tiêu là độc lập, bỏ `name` cố định; nếu muốn chia sẻ, quản lý volume tách khỏi project và khai báo `external: true` có kiểm soát.

**Câu hỏi 3:** Hai project không dùng `container_name`, mỗi project có named volume riêng, nhưng đều publish `8080:80`. Vì sao project thứ hai có thể không chạy? Vì cổng host `8080` đã bị chiếm; phạm vi project không cô lập socket mạng trên host.

Khi thiết kế Compose cho phát triển và CI, **tên tự sinh theo project là mặc định an toàn về mặt quản lý tài nguyên**, còn tên cố định là một quyết định có chủ đích cần được đánh giá. Càng nhiều tên tĩnh và điểm dùng chung, phạm vi cô lập thực tế càng thu hẹp; thiết kế đúng phải nêu rõ nơi dữ liệu và lưu lượng được tách, nơi được phép chia sẻ, và ai có quyền dọn chúng.
