# Tách tài nguyên thực hành bằng quy ước đặt tên và label

> **Chương:** Chuẩn bị môi trường và thao tác với container engine

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai container. Khi nhiều bài thực hành, nhóm hoặc dự án cùng sử dụng một container engine, các container, network, volume và image có thể xuất hiện xen kẽ trong cùng một kho tài nguyên. Quy ước đặt tên và label giúp nhận diện chủ sở hữu, môi trường, mục đích sử dụng và vòng đời của từng tài nguyên.

Hai cơ chế này bổ sung cho nhau: **tên giúp con người nhận ra tài nguyên nhanh chóng; label cung cấp metadata có cấu trúc để lọc, kiểm kê và tự động hóa thao tác**. Kết hợp chúng đúng cách giúp giảm nhầm lẫn khi chạy nhiều bài lab, thu dọn tài nguyên tạm và giữ lại dữ liệu cần thiết.

## 1. Vì sao cần tách tài nguyên thực hành?

Một Docker Engine có thể quản lý nhiều container, image, network và volume cùng lúc. Nếu mỗi người đặt tên tùy ý như `test`, `app`, `db` hoặc `my-volume`, sau một thời gian khó xác định tài nguyên nào thuộc bài lab nào. Tình huống này dễ gây ra các vấn đề:

- Một container mới trùng tên với container đang tồn tại.
- Người học xóa nhầm network hoặc volume được bài thực hành khác sử dụng.
- Không biết container nào thuộc môi trường `dev`, `test` hay một dự án cụ thể.
- Tài nguyên tạm còn sót lại sau khi kết thúc bài lab, làm tăng mức sử dụng đĩa và gây nhiễu kết quả kiểm tra.
- Script dọn dẹp dựa vào một phần tên có thể chọn nhầm tài nguyên có tên gần giống.
- Nhóm vận hành khó tìm người phụ trách khi gặp container tiêu thụ CPU hoặc bộ nhớ bất thường.

Tách tài nguyên bằng tên và label tạo ra một quy ước nhất quán để trả lời các câu hỏi: tài nguyên này thuộc dự án nào, môi trường nào, ai quản lý, dùng cho mục đích gì và có thể xóa khi nào?

Trong bài này, “tách” có nghĩa là tổ chức và lựa chọn đúng nhóm tài nguyên khi làm việc trên cùng engine. Tên dự án và label không tạo ranh giới bảo mật của kernel, không thay thế quyền truy cập Docker daemon và không biến các container thành những máy chủ độc lập.

## 2. Phân biệt tên tài nguyên và label

### 2.1. Tên là định danh dễ đọc

Tên được dùng để tham chiếu đến một tài nguyên trong lệnh CLI hoặc trong cấu hình. Ví dụ:

- Container: `catalog-dev-api-1`
- Network: `catalog-dev-app-net`
- Volume: `catalog-dev-db-data`
- Image: `registry.example.org/catalog-api:1.2.0`

Tên container, network và volume phải tránh xung đột trong phạm vi Docker Engine đang quản lý. Image thường được tham chiếu bằng repository và tag hoặc digest; nhiều tag có thể trỏ đến cùng image content.

Tên tốt nên ngắn, dễ đọc, có cấu trúc và thể hiện các thông tin ổn định. Một mẫu đơn giản cho tài nguyên thực hành là:

```text
<project>-<environment>-<component>-<instance>
```

Ví dụ:

```text
catalog-dev-api-1
catalog-dev-worker-1
catalog-dev-app-net
catalog-dev-db-data
```

Không phải loại tài nguyên nào cũng cần đủ bốn phần. Network và volume thường không cần số instance; tên image nên tuân theo cấu trúc repository/tag riêng.

Nên thống nhất một số quy tắc:

- Dùng chữ thường và chữ số; dùng dấu gạch ngang để phân tách thành phần.
- Dùng cùng một tên dự án ở container, network và volume liên quan.
- Ghi môi trường vào tên dự án, chẳng hạn `catalog-dev` và `catalog-test`.
- Dùng tên thành phần có ý nghĩa như `api`, `worker`, `db`, `cache`.
- Giữ tên ngắn để thuận tiện khi gõ lệnh và đọc log.
- Tránh tên chung chung như `test1`, `new-container`, `temp` nếu không có thông tin bổ sung.

Tên cần duy nhất trong phạm vi engine tương ứng. Hai Docker context khác nhau có thể có cùng tên tài nguyên vì chúng trỏ đến các daemon khác nhau. Trước khi thao tác, cần xác định đúng context và host.

### 2.2. Label là metadata dạng key-value

Docker label là cặp khóa-giá trị gắn với một đối tượng như container, image, network hoặc volume. Label mô tả tài nguyên theo những thuộc tính mà nhóm vận hành quan tâm.

Một bộ label tham khảo:

| Label | Ví dụ giá trị | Mục đích |
|---|---|---|
| `org.example.project` | `catalog` | Nhóm dự án |
| `org.example.environment` | `dev` | Môi trường triển khai |
| `org.example.owner` | `platform-team` | Nhóm chịu trách nhiệm |
| `org.example.component` | `api` | Thành phần ứng dụng |
| `org.example.lifecycle` | `ephemeral` | Vòng đời tạm thời hoặc lâu dài |
| `org.example.purpose` | `training-lab` | Mục đích sử dụng |
| `org.example.expires-at` | `2026-12-15` | Ngày dự kiến hết hạn |

Các khóa trong ví dụ dùng miền `org.example` dành cho minh họa. Khi áp dụng trong tổ chức, hãy thay bằng namespace do tổ chức quản lý, thường theo dạng reverse DNS để tránh va chạm với khóa của công cụ khác.

Label nên có tên khóa nhất quán và giá trị dễ lọc. Dùng một bộ từ vựng chung, ví dụ `dev`, `test`, `prod` cho môi trường và `ephemeral`, `persistent` cho vòng đời. Tránh để cùng một ý nghĩa có nhiều cách viết như `development`, `dev-env`, `DEV`.

Label là metadata. Chúng không tự áp dụng giới hạn CPU, quyền truy cập mạng, quyền đọc volume hoặc chính sách bảo mật. Một label `owner=team-a` không ngăn team khác điều khiển container nếu họ có quyền truy cập Docker daemon.

### 2.3. Khi nào dùng tên, khi nào dùng label?

| Nhu cầu | Dùng tên | Dùng label |
|---|---|---|
| Gõ lệnh thao tác một container cụ thể | Rất phù hợp | Có thể tìm đối tượng trước |
| Nhận diện nhanh dự án trong danh sách | Phù hợp | Phù hợp |
| Lọc tất cả tài nguyên theo môi trường | Có thể làm nhưng dễ phụ thuộc quy ước chuỗi | Phù hợp hơn |
| Xác định chủ sở hữu | Tên thường dài và khó chuẩn hóa | Phù hợp |
| Tự động chọn tài nguyên tạm để dọn dẹp | Không nên chỉ dựa vào tên | Phù hợp hơn |
| Đặt ranh giới bảo mật giữa người dùng | Không | Không |

Nên dùng tên để định danh và label để phân loại. Nếu chỉ có tên mà không có metadata, script phải phân tích chuỗi tên và dễ bị ảnh hưởng khi quy ước thay đổi. Nếu chỉ có label nhưng tên khó hiểu, người vận hành khó nhận ra tài nguyên trong log hoặc terminal.

## 3. Quy ước đặt tên cho nhóm tài nguyên thực hành

Một nhóm bài lab có thể dùng mã dự án ngắn, môi trường và thành phần để đặt tên. Ví dụ, dự án `catalog` có môi trường `dev`:

| Loại tài nguyên | Tên đề xuất | Nhãn nhận diện |
|---|---|---|
| Container API | `catalog-dev-api-1` | project=`catalog`, environment=`dev`, component=`api` |
| Container worker | `catalog-dev-worker-1` | project=`catalog`, environment=`dev`, component=`worker` |
| Network | `catalog-dev-app-net` | project=`catalog`, environment=`dev` |
| Volume database | `catalog-dev-db-data` | project=`catalog`, environment=`dev`, lifecycle=`persistent` |
| Image | `catalog-api:1.2.0` | project=`catalog`, component=`api`, version=`1.2.0` |

Mỗi môi trường nên có project name riêng. Ví dụ, `catalog-dev` và `catalog-test` giúp Compose tạo các tài nguyên có tiền tố khác nhau. Nếu hai học viên dùng chung một daemon, mỗi người cũng có thể có project name riêng như `catalog-dev-learner01` và `catalog-dev-learner02`.

Không nên đưa thông tin bí mật, token, mật khẩu hoặc dữ liệu cá nhân vào tên hay label. Các giá trị này có thể xuất hiện trong kết quả inspect, API, log, dashboard và hệ thống kiểm kê. Label chỉ nên chứa metadata không nhạy cảm.

## 4. Tách nhóm tài nguyên bằng Docker Compose project

Docker Compose cung cấp khái niệm project để nhóm các tài nguyên được khai báo trong một file Compose. Project name được dùng làm tiền tố mặc định cho tên container, network và volume do Compose tạo. Nhờ vậy, nhiều bản triển khai của cùng một file có thể cùng tồn tại trên một Docker Engine.

Có thể chỉ định project name bằng tùy chọn `-p`:

```bash
docker compose -p catalog-dev up -d
```

Hoặc đặt tên project trong file Compose bằng thuộc tính top-level `name`. Khi cần lặp lại chính xác tên project trong script hoặc CI, dùng `-p` tường minh là cách dễ nhận biết.

Ví dụ, file `compose.yaml`:

```yaml
services:
  web:
    image: nginx:stable
    ports:
      - "8080:80"
    networks:
      - app-net
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.component: "web"
      org.example.lifecycle: "ephemeral"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache-data:/data
    networks:
      - app-net
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.component: "cache"
      org.example.lifecycle: "ephemeral"

networks:
  app-net:
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.lifecycle: "ephemeral"

volumes:
  cache-data:
    labels:
      org.example.project: "catalog"
      org.example.environment: "dev"
      org.example.owner: "platform-team"
      org.example.lifecycle: "persistent"
```

Chạy project:

```bash
# Xem cấu hình Compose sau khi nội suy biến
docker compose -p catalog-dev config

# Tạo network, volume và container cho project
docker compose -p catalog-dev up -d

# Liệt kê container thuộc project
docker compose -p catalog-dev ps
```

Compose thường tạo tên container theo dạng có project, service và số thứ tự, ví dụ `catalog-dev-web-1`. Network và volume cũng được gắn tiền tố project, ví dụ `catalog-dev_app-net` và `catalog-dev_cache-data`. Cách ghép tên chính xác có thể thay đổi theo phiên bản hoặc khi khai báo tên tùy chỉnh.

Compose tự gắn các label quản lý như `com.docker.compose.project` và `com.docker.compose.service` lên những tài nguyên phù hợp. Người dùng có thể bổ sung label riêng bằng thuộc tính `labels` như ví dụ. Không tự đặt hoặc ghi đè các khóa dành riêng có tiền tố `com.docker.compose.*`, vì Compose dùng chúng để quản lý và nhận diện tài nguyên.

Tên project là một phạm vi nhóm tài nguyên ở tầng Compose. Nó hỗ trợ tránh va chạm tên và giới hạn các thao tác quản lý theo project; nó không tạo namespace kernel hoặc miền bảo mật độc lập. Các project vẫn dùng cùng daemon, kernel, pool lưu trữ và tài nguyên phần cứng trên host.

## 5. Gắn label khi tạo tài nguyên bằng Docker CLI

Khi không dùng Compose, có thể gắn label trực tiếp qua các tùy chọn CLI.

### 5.1. Container

```bash
docker run -d   --name catalog-dev-worker-1   --label org.example.project=catalog   --label org.example.environment=dev   --label org.example.owner=platform-team   --label org.example.component=worker   --label org.example.lifecycle=ephemeral   alpine:3.20   sh -c "while true; do sleep 3600; done"
```

Các tùy chọn `--label` có thể xuất hiện nhiều lần. Mỗi tùy chọn gắn một cặp key-value lên container mới. Tên container giúp thao tác trực tiếp; label giúp lọc tất cả container cùng dự án hoặc môi trường.

### 5.2. Network

```bash
docker network create   --label org.example.project=catalog   --label org.example.environment=dev   --label org.example.owner=platform-team   --label org.example.lifecycle=ephemeral   catalog-dev-app-net
```

### 5.3. Volume

```bash
docker volume create   --label org.example.project=catalog   --label org.example.environment=dev   --label org.example.owner=platform-team   --label org.example.lifecycle=persistent   catalog-dev-db-data
```

### 5.4. Image

Có thể gắn label khi build image bằng Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
LABEL org.example.project="catalog"
LABEL org.example.component="api"
LABEL org.example.image-purpose="application"
WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Hoặc truyền label lúc build:

```bash
docker build   --label org.example.project=catalog   --label org.example.environment=dev   -t catalog-api:1.2.0 .
```

Label của image giúp nhận diện nguồn gốc và mục đích image trong registry hoặc local image store. Không nên gắn thông tin môi trường triển khai thay đổi liên tục vào image nếu cùng một image sẽ được promote qua nhiều môi trường. Metadata như phiên bản ứng dụng, commit hoặc nhóm xây dựng thường phù hợp hơn; môi trường triển khai nên được gắn vào container hoặc tài nguyên runtime.

## 6. Lọc và kiểm kê tài nguyên bằng label

Docker CLI hỗ trợ lọc theo label cho nhiều lệnh liệt kê. Nhờ đó, người vận hành có thể truy vấn đúng nhóm tài nguyên mà không cần đọc từng tên.

Ví dụ, liệt kê container của dự án `catalog` trong môi trường `dev`:

```bash
docker ps -a   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"
```

Liệt kê network và volume của dự án:

```bash
docker network ls   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"

docker volume ls   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"
```

Có thể lọc theo label Compose được tạo tự động:

```bash
docker ps -a   --filter "label=com.docker.compose.project=catalog-dev"
```

Kiểm tra label của một container:

```bash
docker inspect catalog-dev-web-1   --format '{{json .Config.Labels}}'
```

Kiểm tra label của volume:

```bash
docker volume inspect catalog-dev_cache-data   --format '{{json .Labels}}'
```

Tên cụ thể ở các lệnh inspect phải khớp với tài nguyên thực tế. Nếu Compose được cấu hình tên tùy chỉnh, tên sinh ra có thể khác ví dụ. Có thể dùng `docker compose -p catalog-dev ps`, `docker network ls` và `docker volume ls` để xác định tên hiện tại trước khi inspect.

Label filter thường dùng dạng `label=key` để tìm đối tượng có khóa hoặc `label=key=value` để tìm đúng cặp khóa-giá trị. Có thể dùng dạng phủ định `label!=key` hoặc `label!=key=value` trong các lệnh hỗ trợ. Kiểm tra tài liệu của lệnh cụ thể vì tập filter không hoàn toàn giống nhau giữa mọi nhóm lệnh.

## 7. Dọn dẹp tài nguyên theo project và vòng đời

Dọn dẹp là lúc quy ước tên và label phát huy tác dụng rõ nhất. Nên phân loại tài nguyên ngay khi tạo:

- **Ephemeral:** container hoặc network tạm cho một lần thử nghiệm; có thể xóa khi kết thúc bài lab.
- **Persistent:** volume hoặc dữ liệu cần giữ để tiếp tục thực hành.
- **Shared:** image nền hoặc network dùng chung theo chủ đích; chỉ người quản lý phù hợp mới nên dọn.

Với tài nguyên do Compose quản lý, dùng đúng project name để thu dọn:

```bash
# Dừng và xóa container cùng network thuộc project
docker compose -p catalog-dev down
```

Lệnh này không xóa named volume theo mặc định. Vì vậy, volume dữ liệu như `catalog-dev_cache-data` vẫn có thể tồn tại để dùng lại trong lần khởi chạy sau.

Nếu chủ đích xóa cả named volume của project, có thể dùng:

```bash
docker compose -p catalog-dev down --volumes
```

Tùy chọn `--volumes` xóa các volume được Compose quản lý trong project, bao gồm named volume khai báo trong file. Chỉ dùng khi dữ liệu có thể tạo lại hoặc đã được sao lưu. Volume có thể chứa dữ liệu database và trạng thái quan trọng.

Với tài nguyên được tạo thủ công, có thể xem trước nhóm container đã dừng theo label:

```bash
docker container ls -a   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

Sau khi xác nhận danh sách chỉ chứa tài nguyên tạm thuộc đúng dự án, có thể dùng lệnh prune có cùng bộ lọc để xóa container đã dừng:

```bash
docker container prune   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

Các lệnh prune chỉ xóa đối tượng thỏa điều kiện của lệnh đó, nhưng vẫn cần kiểm tra danh sách trước khi chạy. `docker container prune` chỉ xóa container đã dừng; nó không dừng container đang chạy.

Network không còn được sử dụng có thể được dọn theo label:

```bash
docker network prune   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

Với volume, cần cẩn trọng hơn vì volume không còn được gắn vào container vẫn có thể chứa dữ liệu cần giữ. Có thể liệt kê volume theo label trước:

```bash
docker volume ls   --filter "label=org.example.project=catalog"   --filter "label=org.example.environment=dev"   --filter "label=org.example.lifecycle=ephemeral"
```

Chỉ khi đã xác nhận các volume đó thực sự tạm thời và không cần dữ liệu, mới cân nhắc `docker volume prune --all` với cùng bộ lọc label. `--all` cho phép prune cả named volume không còn được sử dụng; đây là thao tác có thể xóa dữ liệu. Label `persistent` cần được duy trì cho volume dữ liệu cần giữ.

Không nên dùng `docker system prune` như cách dọn dẹp mặc định trên một engine dùng chung cho nhiều bài lab. Lệnh này có phạm vi rộng và có thể ảnh hưởng đến tài nguyên ngoài project đang làm. Chọn đúng loại tài nguyên, project, environment và lifecycle trước khi xóa.

## 8. Thiết kế quy ước label có thể mở rộng

Một quy ước tốt cần được thống nhất trước khi nhiều người hoặc script cùng sử dụng. Có thể chia label thành các nhóm:

| Nhóm metadata | Khóa gợi ý | Ví dụ |
|---|---|---|
| Nhận diện | `org.example.project`, `org.example.component` | `catalog`, `api` |
| Môi trường | `org.example.environment` | `dev`, `test`, `prod` |
| Sở hữu | `org.example.owner`, `org.example.team` | `platform-team` |
| Vòng đời | `org.example.lifecycle`, `org.example.expires-at` | `ephemeral`, `2026-12-15` |
| Mục đích | `org.example.purpose`, `org.example.lab-id` | `training-lab`, `lab-04` |
| Truy xuất nguồn gốc | `org.example.version`, `org.example.revision` | `1.2.0`, `a1b2c3d` |

Khi thiết kế:

1. Chọn namespace khóa thuộc quyền quản lý của tổ chức hoặc nhóm.
2. Ghi lại danh sách khóa, kiểu giá trị và ý nghĩa của từng giá trị.
3. Chuẩn hóa chữ thường, dấu phân tách và cách viết giá trị.
4. Chọn một vài label bắt buộc cho mọi tài nguyên do nhóm tạo, chẳng hạn project, environment và owner.
5. Bổ sung lifecycle cho tài nguyên có thể tự động dọn dẹp.
6. Đưa label vào Dockerfile, Compose file hoặc script tạo tài nguyên để giảm thao tác thủ công.
7. Kiểm tra label thực tế bằng inspect sau khi tạo.
8. Không dùng label để lưu secret, token, mật khẩu hoặc dữ liệu cá nhân.

Không nên tạo quá nhiều khóa không có người sử dụng. Mỗi label cần hỗ trợ một hoạt động cụ thể như tìm kiếm, kiểm kê, phân quyền ở lớp công cụ bên ngoài, báo cáo hoặc dọn dẹp.

Label của Docker thường được gắn khi tạo đối tượng. Với container đã tồn tại, không có lệnh `docker container update` tổng quát để sửa bộ label như sửa cấu hình CPU hoặc memory. Nếu cần thay đổi label của container, thường phải tạo lại container với cấu hình mới. Với tài nguyên Compose, hãy cập nhật file Compose và triển khai lại để các đối tượng được tạo với metadata mong muốn.

## 9. Tách tài nguyên trong môi trường nhiều người dùng

Khi nhiều học viên dùng chung một Docker Engine, quy ước project name cần bao gồm mã người dùng hoặc nhóm để tránh trùng lặp. Ví dụ:

```text
catalog-dev-learner01
catalog-dev-learner02
catalog-test-team-a
```

Mỗi project vẫn có thể dùng chung bộ label chuẩn, đồng thời thêm `org.example.learner` hoặc `org.example.team` nếu cần phân loại. Khi lọc, kết hợp project, environment và owner để thu hẹp tập kết quả.

Trước khi chạy lệnh có thể thay đổi hoặc xóa tài nguyên, xác định Docker context đang hoạt động:

```bash
docker context show
docker info
```

Docker CLI thao tác trên daemon mà context hiện tại trỏ tới. Nếu context trỏ đến host từ xa, các lệnh tạo, inspect hoặc prune tác động lên host đó. Đừng giả định terminal đang kết nối với Docker Engine cục bộ.

Cũng cần phân biệt tổ chức tài nguyên với kiểm soát truy cập. Người có quyền điều khiển Docker daemon thường có quyền rất rộng đối với host. Label `owner=learner01` không giới hạn người khác xóa container hoặc mount volume nếu họ cũng có quyền điều khiển daemon. Khi cần tách biệt người dùng thực sự, hãy dùng daemon hoặc VM riêng, quyền truy cập hệ điều hành, môi trường thực thi biệt lập hay nền tảng quản trị nhiều tenant có cơ chế authorization rõ ràng.

## 10. Bài thực hành: tạo, lọc và dọn một project riêng

Thực hiện bài lab sau để kiểm tra quy ước tên và label từ lúc tạo tài nguyên đến khi thu dọn.

**Bước 1: Xác định engine và project name.**

```bash
docker context show
docker compose -p inventory-dev version
```

Dùng một project name riêng cho bài thực hành. Nếu làm việc trên engine chung, thêm mã học viên vào project name để tránh trùng với người khác.

**Bước 2: Tạo file Compose.**

Tạo file `compose.yaml` với hai service, một network và một volume. Mỗi service, network và volume cần có label project, environment và owner. Gắn `lifecycle=ephemeral` cho container/network và `lifecycle=persistent` cho volume cần giữ.

**Bước 3: Kiểm tra cấu hình và khởi chạy.**

```bash
docker compose -p inventory-dev config
docker compose -p inventory-dev up -d
docker compose -p inventory-dev ps
```

**Bước 4: Lọc theo metadata.**

```bash
docker ps -a --filter "label=org.example.project=inventory" --filter "label=org.example.environment=dev"
docker network ls --filter "label=org.example.project=inventory"
docker volume ls --filter "label=org.example.project=inventory"
```

Ghi lại những tài nguyên được tìm thấy. Đối chiếu tên sinh ra với project name và label đã khai báo.

**Bước 5: Kiểm tra metadata.**

Dùng `docker inspect` với một container và một volume để xác nhận các label đã được gắn. Nếu label thiếu, kiểm tra vị trí khai báo trong file Compose và tạo lại tài nguyên cần thiết.

**Bước 6: Dừng project và kiểm tra dữ liệu.**

```bash
docker compose -p inventory-dev down
docker volume ls --filter "label=org.example.project=inventory"
```

Xác nhận volume persistent vẫn còn. Nếu cần tiếp tục bài lab, chạy lại `docker compose -p inventory-dev up -d` và kiểm tra dữ liệu trong volume. Chỉ xóa volume khi bài thực hành đã kết thúc và dữ liệu không còn cần thiết.

Kết quả mong đợi là người học có thể nhận diện toàn bộ tài nguyên của một project, lọc chúng theo metadata và dọn đúng phạm vi mà vẫn giữ được dữ liệu persistent.

## 11. Những lỗi thường gặp

**Tên tài nguyên bị trùng.** Kiểm tra `docker ps -a`, `docker network ls` hoặc `docker volume ls` trên đúng context. Đặt project name khác hoặc xóa tài nguyên cũ sau khi xác nhận không còn được sử dụng.

**Label không xuất hiện trong kết quả lọc.** Kiểm tra chính tả khóa và giá trị, loại tài nguyên đã được gắn label hay chưa, và lệnh đang truy vấn đúng Docker context. Label filter so khớp giá trị; `dev` và `development` là hai giá trị khác nhau.

**Compose tạo tên khác dự kiến.** Kiểm tra project name thực tế, tùy chọn `-p`, biến `COMPOSE_PROJECT_NAME`, thuộc tính `name` và cấu hình tên tùy chỉnh trong file Compose. Dùng `docker compose ls` để xem project đang được quản lý.

**Dọn dẹp làm mất dữ liệu.** Kiểm tra label lifecycle và loại tài nguyên trước khi prune. Container và network thường có thể tạo lại; volume có thể chứa dữ liệu lâu dài. Không gắn nhãn `ephemeral` cho volume cần giữ.

**Tưởng label là cơ chế phân quyền.** Label giúp lọc và phân loại. Cần dùng quyền hệ điều hành, giới hạn truy cập daemon hoặc nền tảng quản lý có authorization để kiểm soát ai được phép thao tác.

**Tài nguyên ở nhầm máy chủ.** Xác nhận `docker context show` trước khi chạy lệnh. Tên project giống nhau trên hai context khác nhau không có nghĩa chúng thuộc cùng một engine.

## 12. Kết luận

Quy ước tên và label là nền tảng để tổ chức tài nguyên container khi nhiều bài lab hoặc dự án cùng sử dụng một engine. Tên giúp người vận hành tham chiếu nhanh đến container, network, volume và image; label cung cấp metadata nhất quán để tìm kiếm, kiểm kê, tự động hóa và dọn dẹp theo dự án, môi trường, chủ sở hữu và vòng đời.

Hãy chọn project name riêng cho mỗi môi trường hoặc người học, gắn label ngay khi tạo tài nguyên, kiểm tra bằng các lệnh lọc và xác định đúng Docker context trước khi thao tác. Phân loại rõ tài nguyên tạm và dữ liệu cần giữ sẽ giúp quá trình thực hành có trật tự, giảm xung đột và tránh xóa nhầm dữ liệu.

