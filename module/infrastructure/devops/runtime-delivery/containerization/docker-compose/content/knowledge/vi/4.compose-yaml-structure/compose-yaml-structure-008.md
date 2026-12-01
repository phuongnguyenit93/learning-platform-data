# Phân biệt trường `version` trong tệp cũ với khả năng thực thi của Compose CLI

Trong nhiều dự án Docker Compose đã tồn tại từ lâu, đầu tệp cấu hình thường có dòng `version: "3.8"` hoặc `version: "2.4"`. Người mới học dễ hiểu nhầm rằng đổi số này lên cao hơn sẽ tự mở khóa tính năng, hoặc rằng `version: "3.8"` đồng nghĩa với việc phải cài Docker Engine phiên bản 3.8. Cả hai suy luận đều không đúng đối với cách Docker Compose hiện đại hoạt động.

Bài thuộc chương **Cấu trúc Compose YAML** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là đọc và chuyển đổi cấu hình Compose cũ một cách có kiểm chứng, biết đâu là nguồn quyết định tính năng thực thi, và xử lý lỗi khi dùng Compose để dựng ứng dụng nhiều container có service, network, volume, biến môi trường, healthcheck, secrets và phụ thuộc.

## 1. Nhìn một dòng `version` trong ngữ cảnh

Ví dụ cấu hình Compose cũ:

```yaml
version: "3.8"

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Dòng `version: "3.8"` từng giúp những bản **`docker-compose` cũ** chọn họ định dạng tệp Compose phù hợp với khả năng bộ phân tích cú pháp của chúng. Tuy nhiên, các bản **`docker compose` V2 hiện đại** đọc tệp dựa trên **Compose Specification** đang được triển khai trong chính phiên bản CLI. Thuộc tính `version` ở cấp cao nhất nay được coi là **lỗi thời (obsolete), chỉ mang tính thông tin và bị bỏ qua** khi chọn schema; CLI có thể in cảnh báo yêu cầu bỏ thuộc tính này.

Việc xóa riêng dòng `version` không xóa service, không đổi image, network hay volume. Nếu cấu hình còn lại hợp lệ với Compose CLI đang dùng, ý nghĩa cấu hình vẫn như cũ. Nhưng xóa `version` **không bảo đảm** một CLI cũ, Docker Engine cũ hoặc một môi trường triển khai khác sẽ hỗ trợ mọi tùy chọn trong tệp.

Đối với ví dụ trên, dạng Compose hiện đại có thể viết:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
```

Điểm khác biệt duy nhất giữa hai ví dụ là dòng `version`. Các khóa `services` và `volumes` vẫn giữ nguyên; chúng mô tả mô hình ứng dụng chứ không phải con số phiên bản trình thực thi.

## 2. Lịch sử ngắn: định dạng tệp V1, V2, V3 và Compose Specification

| Khái niệm | Thời kỳ/cách dùng | Ý nghĩa khi đọc dự án hiện nay |
| --- | --- | --- |
| **Compose file format V1** | Định dạng ban đầu, khai báo service trực tiếp tại gốc và không dùng `services:` như mẫu mới | Là cấu trúc rất cũ; có thể cần chuyển đổi khi đưa vào CLI hiện đại. Đừng hiểu “không có `version`” luôn đồng nghĩa với V1. |
| **Compose file format 2.x** | Ví dụ `version: "2.4"`, được những phiên bản `docker-compose` cũ xử lý theo bộ quy tắc 2.x | Phản ánh lịch sử định dạng và tập tính năng của bộ phân tích cú pháp cũ. |
| **Compose file format 3.x** | Ví dụ `version: "3.7"`, `"3.8"`; xuất hiện trong bối cảnh hỗ trợ mô tả ứng dụng cho những mục tiêu triển khai khác nhau, gồm Swarm | Không có nghĩa mọi khóa viết trong tệp 3.x đều hoạt động giống nhau trên `docker compose up` và `docker stack deploy`. |
| **Compose Specification** | Mô hình thống nhất cho các khái niệm Compose hiện đại | CLI hiện đại hỗ trợ các khả năng phù hợp với **phiên bản triển khai của CLI**, không dùng giá trị `version` trong YAML để chọn schema cũ. |

Lịch sử định dạng tệp và lịch sử phần mềm CLI có liên quan nhưng là **hai trục khác nhau**. Compose V1 là tên thế hệ công cụ `docker-compose` viết bằng Python; Compose V2 là thế hệ plugin `docker compose` viết bằng Go. “File format 2.x” không đồng nghĩa “Compose CLI V2”, còn “file format 3.x” cũng không có nghĩa “Compose CLI V3”.

Ngày nay nên ưu tiên dạng Compose Specification, thường đặt trong `compose.yaml`, với các khóa cấp cao nhất như `services`, `networks`, `volumes`, `configs`, `secrets`, và khi cần có `name` hoặc những thuộc tính được CLI hiện tại hỗ trợ. Thuộc tính `version` không còn cần để khai báo phiên bản schema.

Một số môi trường cũ vẫn sử dụng **binary `docker-compose` V1** hoặc công cụ bên thứ ba có parser riêng. Trong trường hợp đó, việc xóa hoặc thay đổi `version` có thể làm cấu hình không còn tương thích với môi trường cũ. Muốn di trú an toàn, phải **kiểm tra CLI thực tế của local, CI và môi trường triển khai** trước khi sửa tệp, rồi chạy thử trên mục tiêu cần hỗ trợ.

## 3. Phân biệt các loại “version” thường gặp

Xem ví dụ:

```yaml
version: "3.8"
services:
  db:
    image: postgres:16-alpine
```

Ở đây “3.8” trong `version` là nhãn định dạng Compose cũ; “16-alpine” trong `image` là tag của image PostgreSQL. Còn lệnh `docker compose version` trả về phiên bản **phần mềm Compose CLI**. Chúng không thay thế cho nhau.

| Thông tin | Cách kiểm tra hoặc nơi xuất hiện | Nó trả lời câu hỏi gì? |
| --- | --- | --- |
| Thuộc tính `version` trong YAML | `version: "3.8"` | Tệp có dấu vết định dạng legacy nào? Với CLI hiện đại, trường này không chọn schema. |
| Docker Compose CLI | `docker compose version` | Phiên bản plugin đang phân tích và thực thi lệnh Compose là gì? |
| Docker CLI và Docker Engine | `docker version` | Phiên bản Client/Server là gì, client có giao tiếp được với daemon không? |
| Docker context | `docker context show` | Lệnh đang nhắm vào daemon nào (có thể ở xa)? |
| Image tag/digest | `image: postgres:16-alpine` hoặc tham chiếu digest | Phiên bản/bản build image nào được sử dụng? |
| `name` của project | `name: demo` hoặc `docker compose -p demo` | Các container, network và volume sẽ thuộc nhóm tài nguyên nào? |
| Phiên bản API Docker Engine | Xem thông tin API của Client/Server trong `docker version` | Client và daemon có tương thích để thực hiện thao tác cụ thể không? |

Ngay cả khi cùng một file YAML, hai máy có thể cho kết quả khác nhau do **plugin Compose khác phiên bản, daemon/OS khác nhau, architecture khác, biến môi trường khác hoặc registry không truy cập được**. Vì vậy, đọc `version` trong file không đủ để phán đoán khả năng chạy của stack.

## 4. Khả năng thực thi được quyết định ở đâu?

Một tính năng chỉ hoạt động đúng khi các lớp liên quan đều đáp ứng yêu cầu:

```text
compose.yaml (các khóa và giá trị cấu hình)
          │
          ▼
Docker Compose CLI/plugin
  - Đọc YAML, nội suy biến môi trường
  - Hiểu khóa, kiểm tra mô hình Compose
  - Tạo yêu cầu tới Docker Engine
          │
          ▼
Docker context / Docker Engine
  - Hỗ trợ API, mạng, volume, container...
  - Có đủ quyền và tài nguyên để tạo stack
          │
          ▼
Image và môi trường chạy thực tế
  - Image tồn tại, đúng kiến trúc
  - Port, mount, secrets, healthcheck hoạt động
  - Service sẵn sàng, không chỉ vừa khởi động
```

| Lớp | Ví dụ nguyên nhân không chạy được | Cách kiểm tra |
| --- | --- | --- |
| **Compose CLI** | Khóa `develop`, cú pháp `include` hoặc một tùy chọn mới chưa được bản plugin đang dùng hỗ trợ | `docker compose version`, `docker compose config --quiet`, tài liệu của đúng bản plugin. |
| **Daemon/đích triển khai** | Engine không chạy, socket không có quyền truy cập, container không thể tạo network hoặc mount | `docker context show`, `docker version`, `docker info`, `docker compose ps` và thông báo lỗi. |
| **Ứng dụng và môi trường** | Port host đã bị chiếm, thiếu biến môi trường, image không pull được, volume không ghi được, healthcheck báo unhealthy | `docker compose up -d`, `docker compose ps`, `docker compose logs` và kiểm tra cấu hình service. |
| **Công cụ orchestration khác** | `docker stack deploy` xử lý một tập tính năng khác với `docker compose up` | Xác định rõ lệnh đích và kiểm tra tài liệu riêng của công cụ đó. |

**Compose Specification mô tả mô hình cấu hình; nó không tự cài đặt tính năng cho máy đang chạy.** Ví dụ, một trường YAML được Compose CLI chấp nhận chưa bảo đảm service có thể start, healthcheck sẽ pass, secrets được cấp đúng hoặc data trong volume có quyền phù hợp. Ngược lại, thêm `version: "3.9"` vào file không biến plugin cũ thành plugin mới.

### Ví dụ: `depends_on` và healthcheck

Giả sử muốn service `api` chỉ được khởi tạo sau khi `db` báo healthy:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: local-lab-only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: alpine:3.20
    command: ["sh", "-c", "echo API started; sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
```

Đây là ví dụ độc lập để minh họa cách Compose dùng `depends_on` dạng dài và healthcheck; không phải ứng dụng API hoàn chỉnh. Với Compose CLI hiện đại có hỗ trợ cú pháp này, `condition: service_healthy` khiến Compose đợi healthcheck của `db` báo healthy trước khi tạo/bắt đầu service phụ thuộc. Kiểm tra vẫn phải dựa vào tình trạng thực tế của container. Nếu đổi sang `depends_on: [db]`, Compose chỉ đảm bảo thứ tự tạo/chạy theo phụ thuộc, không đợi database sẵn sàng nhận truy vấn.

Các parser `docker-compose` cũ thuộc họ file format 3.x có thể từng không chấp nhận cấu hình `condition` như trên, trong khi plugin hiện đại hỗ trợ theo Compose Specification. **Thêm hoặc đổi `version: "3.8"` không phải cách sửa lỗi tương thích**. Hãy xác định công cụ và phiên bản thực tế trên hệ thống cần chạy.

*Bảo mật thực hành:* `POSTGRES_PASSWORD: local-lab-only` chỉ là giá trị mẫu công khai cho môi trường học biệt lập. Trong dự án thật, không hard-code mật khẩu vào Compose file. Dùng cơ chế cấp secrets và quản lý thông tin xác thực phù hợp môi trường. Bản thân việc chọn số `version` không làm tăng mức an toàn của secrets.

## 5. Thực hành kiểm chứng: tệp cũ và tệp hiện đại

Bạn sẽ tạo **hai tệp cấu hình tương đương** trong thư mục thực hành riêng, sau đó để chính Compose CLI đang dùng xác nhận chúng. Không cần đoán tính năng dựa vào một số phiên bản.

### Bước 1 — Xác định môi trường trước

Chạy trong terminal có Docker:

```bash
docker --version
docker compose version
docker version
docker context show
```

Đối với môi trường còn binary cũ, có thể kiểm tra thêm:

```bash
docker-compose --version
```

Nếu lệnh `docker-compose` không tồn tại thì điều đó bình thường đối với hệ thống chỉ cài plugin V2. Nếu tồn tại, đọc kỹ output: có thể đó là binary V1 cũ, wrapper hoặc một phần cài đặt tương thích. **Không mặc định `docker-compose` và `docker compose` là cùng một chương trình**. Phép thử trong bài này dùng cú pháp `docker compose`.

### Bước 2 — Tạo tệp legacy

Lưu nội dung thành `compose.legacy.yaml`:

```yaml
version: "3.8"
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data
volumes:
  cache_data:
```

### Bước 3 — Tạo tệp không có `version`

Lưu nội dung thành `compose.yaml`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      - cache
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data
volumes:
  cache_data:
```

Việc dùng cùng tùy chọn `-p compose-version-lab` trong các lệnh tiếp theo giúp hai tệp dùng cùng tên project và tránh lẫn với project khác đang có trên máy.

### Bước 4 — Kiểm tra parser mà chưa tạo container

```bash
docker compose -p compose-version-lab -f compose.legacy.yaml config --quiet
docker compose -p compose-version-lab -f compose.yaml config --quiet

docker compose -p compose-version-lab -f compose.legacy.yaml config --services
docker compose -p compose-version-lab -f compose.yaml config --services
```

Kỳ vọng với plugin Compose V2 hiện đại:

1. Cả hai lệnh `config --quiet` đều thành công (exit code `0`), trừ khi bản cài hoặc cú pháp của môi trường có vấn đề.
2. CLI có thể phát cảnh báo kiểu `the attribute 'version' is obsolete` đối với `compose.legacy.yaml`, nhưng đây không phải lỗi dịch vụ đã chạy hay lỗi về Docker Engine.
3. Cả hai lệnh `config --services` đều liệt kê `web` và `cache`, thứ tự hiển thị không phải mục tiêu của phép thử.

`docker compose config` kiểm tra và chuẩn hóa mô hình Compose theo khả năng parser hiện tại. Nó **không** xác minh registry có image, port `8088` còn trống, Redis đã sẵn sàng, quyền volume hợp lệ hoặc container có thể thực thi. Khi cần xem cấu hình đầy đủ bằng `docker compose config`, lưu ý output có thể hiển thị các biến môi trường và giá trị nội suy nhạy cảm; `--quiet` phù hợp với bước kiểm tra tự động.

### Bước 5 — Thử chạy tệp hiện đại

Trước khi chạy, kiểm tra port `127.0.0.1:8088` chưa được ứng dụng khác sử dụng, và Docker context trỏ đúng daemon dành cho thực hành:

```bash
docker compose -p compose-version-lab -f compose.yaml up -d
docker compose -p compose-version-lab -f compose.yaml ps
docker compose -p compose-version-lab -f compose.yaml logs --tail=30
```

Nếu thành công, service `web` cung cấp trang Nginx tại `http://127.0.0.1:8088`; `cache` chạy Redis bên trong network mặc định của project. Ví dụ này dùng `depends_on` dạng ngắn để minh họa thứ tự start; Nginx mẫu **không sử dụng** Redis, vì vậy không cần ngụ ý rằng đây là một hệ thống web và cache tích hợp hoàn chỉnh.

Khi hoàn tất:

```bash
docker compose -p compose-version-lab -f compose.yaml down
```

Lệnh `down` thông thường dừng/xóa container và network thuộc project, nhưng **giữ named volume** đã khai báo. Không thêm `--volumes` trừ khi chắc chắn dữ liệu trong volume được phép xóa. Nếu muốn dọn image hoặc volume sau buổi học, kiểm kê chúng riêng và chỉ xóa tài nguyên đã xác minh.

*Lưu ý về khả năng tái tạo:* tag `stable-alpine` và `7-alpine` có thể trỏ tới bản image mới theo thời gian. Trong CI hoặc kiểm thử tích hợp cần kết quả nhất quán, cân nhắc pin tag bản phát hành cụ thể hoặc digest đã kiểm chứng; một lần nữa, điều này không được giải quyết bằng `version: "3.8"`.

## 6. Khi chuyển đổi file Compose cũ, nên làm gì?

Một quy trình chuyển đổi phù hợp với cả laptop và CI:

1. **Kiểm kê công cụ thực thi:** ghi lại output `docker compose version`, `docker version` và Docker context trong local/CI; xác nhận có còn môi trường sử dụng `docker-compose` V1 hoặc parser bên thứ ba hay không.
2. **Nhận diện mục tiêu:** dự án chạy bằng `docker compose up`, triển khai Swarm bằng `docker stack deploy`, hay qua một công cụ khác? Không dùng tiêu chí hỗ trợ của công cụ này để kết luận cho công cụ khác.
3. **Đọc tệp hiện tại:** kiểm tra các phần `services`, `networks`, `volumes`, `configs`, `secrets`, `depends_on`, `deploy`, `profiles`, `healthcheck` và biến môi trường. Nếu đang dùng file format V1 rất cũ (không có `services:`), cần chuyển cấu trúc, không chỉ xóa một dòng.
4. **Tháo bỏ `version` khi toàn bộ môi trường mục tiêu hỗ trợ Compose Specification:** xóa riêng field lỗi thời, giữ những khóa còn lại; tránh kết hợp thay đổi image, volume, project name và cổng trong cùng một lần để dễ khoanh vùng lỗi.
5. **Kiểm tra cú pháp và cấu hình:** chạy `docker compose -f <ten-tep> config --quiet` trên từng môi trường cần hỗ trợ. Nếu dùng nhiều tệp `-f` hoặc profiles, phải kiểm tra đúng tổ hợp thực tế.
6. **Thử vận hành trong môi trường an toàn:** chạy `up -d`, kiểm tra `ps`, logs, healthcheck, network, volume và việc nội suy biến môi trường. Với database hoặc dữ liệu cần giữ, có bản sao lưu trước khi thay đổi tài nguyên.
7. **Cập nhật tài liệu và pipeline:** dùng cú pháp CLI thống nhất; ghim phiên bản plugin/Engine mục tiêu khi tính năng hoặc khả năng tái tạo đòi hỏi; đưa bước `config --quiet` vào CI để bắt lỗi YAML sớm.

Ví dụ CI đơn giản, chạy trong thư mục có `compose.yaml`:

```bash
docker compose version
docker compose -f compose.yaml config --quiet
```

Hai lệnh này giúp ghi nhận công cụ và phát hiện lỗi phân tích cấu hình. Chúng chưa thay cho kiểm thử tích hợp cần daemon, image, network, secrets và dữ liệu thật.

## 7. Lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Giải thích có khả năng đúng | Hướng xử lý |
| --- | --- | --- |
| Cảnh báo `the attribute 'version' is obsolete` | Plugin Compose V2 hiện đại đang bỏ qua field legacy | Nếu không còn cần parser cũ, xóa `version` rồi chạy lại `config --quiet`. |
| Thêm `version: "3.9"` nhưng tính năng vẫn không hoạt động | Số field trong YAML không cập nhật phần mềm Compose hay daemon | Xem `docker compose version`, tài liệu của đúng bản plugin và đầu ra `config`/`up`. |
| `unsupported config option` hoặc `Additional property ... is not allowed` | Cú pháp YAML sai, đặt khóa sai cấp hoặc parser đang dùng không hiểu trường | Kiểm tra indentation, vị trí khóa, khả năng tương thích của CLI và lệnh chính xác được chạy. |
| `docker-compose` cũ đọc được tệp, `docker compose` mới báo khác (hoặc ngược lại) | Hai chương trình có parser và hành vi khác nhau | Đối chiếu phiên bản từng công cụ; chọn target rõ ràng và kiểm thử migration theo từng môi trường. |
| `config --quiet` thành công nhưng `up -d` thất bại | Parser hiểu cấu hình nhưng daemon/registry/port/mount không đáp ứng | Kiểm tra `docker version`, `docker context show`, logs, thông báo lỗi của `up` và quyền tài nguyên. |
| `depends_on` có nhưng ứng dụng vẫn kết nối DB quá sớm | Dùng dạng ngắn chỉ xác nhận thứ tự start, không xác nhận DB đã sẵn sàng | Thêm healthcheck thực tế và `condition: service_healthy` khi bản CLI hỗ trợ; ứng dụng cũng nên có retry. |
| Khai báo `deploy` nhưng kết quả chạy local khác kỳ vọng | Một số tính năng của `deploy` phụ thuộc cách triển khai và mức hỗ trợ của công cụ | Xem phạm vi hỗ trợ của `docker compose up` so với Swarm; xác nhận trên runtime thật. |
| File chạy local nhưng CI lỗi | CI dùng Compose/Engine/context, biến môi trường, profile hoặc Compose files khác | In phiên bản công cụ và context an toàn trong log; tái hiện đúng tổ hợp `-f`, `-p`, `--profile`. |

Không nên đổi số `version` bằng cách thử lần lượt `"2"`, `"3"`, `"3.8"` và `"3.9"` như một phương pháp debug. Trước tiên hãy xác định **lệnh và phiên bản CLI nào thực sự được gọi**, sau đó đọc thông báo lỗi tại lớp parser, daemon hoặc ứng dụng.

## 8. Checklist nắm vững chủ đề

- [ ] Giải thích được `version: "3.8"` là dấu vết của hệ định dạng tệp cũ, không phải số phiên bản Docker Engine.
- [ ] Phân biệt Compose file format V2/V3 với Compose CLI V1/V2.
- [ ] Biết Compose CLI V2 hiện đại dựa trên Compose Specification và thường cảnh báo `version` là obsolete.
- [ ] Không dựa vào `version` để kết luận `profiles`, `depends_on` dạng dài, `develop`, `secrets` hay `deploy` chạy được.
- [ ] Kiểm tra phiên bản plugin bằng `docker compose version` và khả năng liên lạc daemon bằng `docker version`.
- [ ] Biết dùng `docker compose config --quiet` để kiểm tra cấu hình mà chưa khởi tạo container.
- [ ] Kiểm tra thực tế bằng `up`, `ps`, logs, healthcheck và quyền truy cập dữ liệu khi ứng dụng nhiều container vận hành.
- [ ] Trước khi bỏ field legacy trong dự án, xác nhận các môi trường CI/production không còn phụ thuộc parser cũ.
- [ ] Phân biệt rõ lệnh `docker compose up` với `docker stack deploy` và không kỳ vọng chúng có cùng mọi hành vi.

**Câu hỏi tự kiểm tra:** Một file chứa `version: "3.8"`, `depends_on` dạng dài và `healthcheck`. Trên máy A plugin Compose mới chạy được, còn máy B binary `docker-compose` cũ báo không hỗ trợ `condition`. Có nên đổi thành `version: "3.9"` không? **Không.** Cần kiểm tra và thống nhất công cụ đọc file (hoặc điều chỉnh cấu hình cho đích cũ), xác nhận lại bằng `config` rồi kiểm thử thực tế.

**Kết luận:** `version` là một trường cấu hình legacy; còn tính năng Compose khả dụng là kết quả kết hợp giữa **Compose CLI/plugin, Docker Engine, target triển khai và điều kiện vận hành của từng service**. Khi hiểu ranh giới này, bạn có thể đọc file cũ, chuyển sang Compose Specification và kiểm chứng stack một cách có hệ thống, thay vì dựa vào con số ở đầu YAML.
