# Thay đổi cấu hình rồi chạy `up` để đối chiếu hành vi cập nhật

## 1. Mục tiêu bài thực hành

Ở bài đầu tiên về Docker Compose, việc chạy `docker compose up` một lần mới cho thấy cách **tạo** ứng dụng nhiều container. Bước tiếp theo quan trọng hơn: **điều gì xảy ra khi chỉnh sửa `compose.yaml` rồi chạy lại `up`?**

Sau bài học thuộc chương **Ứng dụng Compose đầu tiên** của module **DEVOPS_DOCKER_COMPOSE**, bạn có thể:

1. Tạo một stack Compose nhỏ để quan sát service, network, volume, biến môi trường và healthcheck.
2. Ghi nhận trạng thái ban đầu: nội dung HTTP, cổng host, ID container và dữ liệu Redis.
3. Thay đổi cấu hình một service, chạy lại `docker compose up -d`, xác định service nào được **tạo lại** và service nào được **giữ nguyên**.
4. Phân biệt `up`, `restart`, `stop/start`, `down`, `--no-recreate` và `--force-recreate`.
5. Hiểu ảnh hưởng của cập nhật đến dữ liệu bền vững, phụ thuộc, secrets và cách chẩn đoán khi kết quả khác dự kiến.

Bài thực hành sử dụng hai container: **`web`** chạy Nginx và **`store`** chạy Redis. `web` hiển thị phiên bản được cấu hình qua biến môi trường; `store` giữ một giá trị trong named volume. Hai service cùng nằm trên network riêng của Compose. Đây là **mô hình thử nghiệm vòng đời**, không phải ứng dụng nghiệp vụ hoàn chỉnh: Nginx trong ví dụ không truy vấn Redis, nên không khai báo phụ thuộc giả giữa hai service.

> **Phạm vi:** Bạn thao tác trong một thư mục lab riêng bằng Docker Compose V2 (cú pháp `docker compose`). Chọn tên project riêng cho lab, tránh tác động vào stack phát triển, kiểm thử tích hợp hoặc triển khai thật đang chạy. Các ví dụ chạy trên một Docker Engine; Compose không tự cung cấp điều phối chịu lỗi giữa nhiều máy chủ.

## 2. Hiểu đúng `up` khi cấu hình đã thay đổi

`docker compose up` đối chiếu mô tả mong muốn trong các file Compose với trạng thái container thuộc cùng project, sau đó tạo hoặc khởi động các service cần thiết. Với cấu hình hoặc image của một service đã khác so với container đang tồn tại, Compose thông thường **dừng và tạo lại container của service đó** để áp dụng thay đổi; network và named volume được tái sử dụng theo cấu hình thích hợp. Nếu không có gì thay đổi, chạy lại `up` thường không phải tạo lại container.

Đừng nhầm ba đối tượng:

| Đối tượng | Ví dụ | Điều gì thay đổi khi chạy lại `up`? |
| --- | --- | --- |
| **Cấu hình service** | `environment`, `command`, `ports`, `healthcheck` | Khi cấu hình hiệu lực khác trước, container tương ứng thường được tạo lại |
| **Image** | `image: nginx:stable-alpine`, kết quả `build` | Khi image được dùng đã thay đổi, container có thể được tạo lại; muốn build mã mới, dùng quy trình build rõ ràng |
| **Dữ liệu** | Named volume `store_data` | Thường được gắn lại cho container mới, **không tự mất chỉ vì container được tạo lại** |

Một vài quy tắc vận hành:

- `up` không đồng nghĩa «cập nhật toàn bộ»: Compose chỉ cần thay những service có thay đổi hoặc bị ảnh hưởng bởi thao tác bạn yêu cầu.
- `up -d` chạy ở chế độ nền; `up` không có `-d` gắn phiên terminal với log các container.
- `docker compose restart` chỉ khởi động lại **container hiện có**; nó không tạo lại container để nhận cấu hình `environment`, `ports` hoặc `command` vừa sửa trong YAML.
- `docker compose down` gỡ container và network của project; named volume được giữ theo mặc định. `down --volumes` còn gỡ volume được khai báo trong project và các anonymous volume liên quan, nên chỉ dùng khi chắc chắn dữ liệu được phép xóa.

Sơ đồ luồng cập nhật:

```mermaid
flowchart TD
    Edit["Chỉnh compose.yaml"] --> Validate["docker compose config"]
    Validate --> Up["docker compose up -d"]
    Up --> Compare{"Cấu hình / image service khác trước?"}
    Compare -->|Không| Keep["Giữ container hiện có (nếu đang chạy)"]
    Compare -->|Có| Recreate["Tạo lại container cần cập nhật"]
    Keep --> Observe["So sánh ps, ID, HTTP, dữ liệu"]
    Recreate --> Volume["Gắn lại volume phù hợp"]
    Volume --> Observe
```

Đây là hành vi thông thường khi không truyền các cờ ép hoặc ngăn tạo lại. Trường hợp đặc biệt như đổi tên service, sửa project name, thay mount, đổi image/tag hoặc dùng `--no-recreate` cần được xem xét riêng ở các phần sau.

## 3. Chuẩn bị lab: một file Compose chạy được

Yêu cầu:

- Docker Engine hoạt động và plugin Docker Compose V2 đã cài.
- Có thể tải hai image Nginx và Redis từ registry.
- Cổng host `127.0.0.1:8080` và `127.0.0.1:8081` còn trống; nếu máy đã dùng một trong hai cổng, chọn hai cổng khác và thay **nhất quán** trong ví dụ.
- Tạo thư mục riêng, ví dụ `compose-update-lab/`, và lưu nội dung bên dưới thành `compose.yaml`. Chạy toàn bộ lệnh tại thư mục này.

Kiểm tra phiên bản:

```bash
docker version
docker compose version
```

Nội dung `compose.yaml` ban đầu:

```yaml
services:
  web:
    image: nginx:stable-alpine
    command:
      - /bin/sh
      - -c
      - |
        printf 'Revision: %s\n' "$$DEMO_REVISION" > /usr/share/nginx/html/index.html
        exec nginx -g 'daemon off;'
    environment:
      DEMO_REVISION: v1
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  store:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - store_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  app_net:

volumes:
  store_data:
```

**Ý nghĩa từng thành phần:**

| Thành phần | Vai trò trong lab |
| --- | --- |
| `web` | Chạy Nginx; lệnh shell tạo trang `index.html` theo `DEMO_REVISION` mỗi lần container khởi động |
| `environment.DEMO_REVISION` | Giá trị mà tiến trình bên trong container đọc để tạo nội dung trang |
| `ports` | Ánh xạ **cổng host** `8080` đến **cổng container** `80`; bind loopback để không phát tán lab ra mạng ngoài |
| `store` | Chạy Redis; `redis-cli ping` phản ánh trạng thái sẵn sàng của Redis |
| `command` của `store` | Bật append-only persistence để Redis ghi dữ liệu vào thư mục `/data` |
| `store_data:/data` | Named volume giữ dữ liệu Redis sau khi container được tạo lại |
| `app_net` | Network nội bộ; service trong cùng network có thể dùng tên DNS `web` hoặc `store` |
| `healthcheck` | Cung cấp tín hiệu trạng thái `healthy/unhealthy`; không tự bảo đảm toàn bộ chức năng nghiệp vụ |

Ở dòng `"$$DEMO_REVISION"` có **hai ký tự `$`** vì Compose dùng `$$` để giữ lại ký tự `$` cho shell bên trong container. Nếu viết `${DEMO_REVISION}` hoặc `$DEMO_REVISION` không escape, Compose có thể cố nội suy biến từ môi trường máy chạy `docker compose` thay vì để script trong container đọc `DEMO_REVISION`.

`command` ở `web` gọi tường minh `/bin/sh -c`; Docker Compose **không tự chèn shell** khi bạn khai báo `command` dạng mảng. Script ghi trang rồi `exec` Nginx ở foreground, để tiến trình Nginx nhận tín hiệu dừng đúng cách.

> Image sử dụng tag minh họa cho lab. Với CI hoặc production cần khả năng tái tạo chặt chẽ, nên cố định tag phiên bản phù hợp hoặc digest, quản lý quy trình kéo image và kiểm thử phiên bản trước khi áp dụng. Không dùng lab này làm mẫu triển khai production nguyên trạng.

## 4. Chạy lần đầu và lưu bằng chứng trước khi chỉnh sửa

Trong tất cả lệnh, `-p compose-update-lab` cố định tên **Compose project**. Nhờ vậy, bạn luôn quan sát đúng các container, network và volume của lab, kể cả nếu đổi tên thư mục. Không chạy lệnh `down --volumes` trên project khác.

### 4.1. Kiểm tra và khởi tạo

```bash
# Kiểm tra cấu hình hợp lệ trước khi áp dụng
docker compose -p compose-update-lab config --quiet

# Tạo và chạy service ở chế độ nền, chờ running/healthy
docker compose -p compose-update-lab up -d --wait

# Trạng thái và các cổng host đã publish
docker compose -p compose-update-lab ps
```

Ở bước này, Docker Compose cần tạo một container `web`, một container `store`, network `app_net` và named volume `store_data` (tên tài nguyên thực tế thường có tiền tố project). Healthcheck thành công thì các container có thể hiển thị `healthy`. Nếu phiên bản Compose không hỗ trợ `--wait`, chạy `up -d` rồi kiểm tra `ps` và `logs` cho đến khi service sẵn sàng.

### 4.2. Ghi nhận ba loại bằng chứng

```bash
# HTTP: trang đang ở revision v1
curl -sS http://127.0.0.1:8080/

# ID của container: ghi ra bảng hoặc lưu lại để so sánh
docker compose -p compose-update-lab ps -q web
docker compose -p compose-update-lab ps -q store

# Đặt một giá trị trong Redis, rồi đọc lại
docker compose -p compose-update-lab exec -T store redis-cli SET lesson:key persisted
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
```

Trên Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; nếu kết quả khác lệnh curl thông thường, hãy dùng `curl.exe`. Với các lệnh `docker compose` còn lại, cú pháp trên dùng được trong terminal Docker tương ứng.

Giá trị mong đợi:

- HTTP trả về `Revision: v1`.
- Hai lệnh `ps -q` trả về hai ID container; gọi tạm là **W1** cho `web` và **S1** cho `store`. ID thực tế trên mỗi máy khác nhau.
- Redis trả về `OK` khi `SET` và `persisted` khi `GET`.

Ghi bảng quan sát ban đầu:

| Chỉ báo | Trước khi sửa |
| --- | --- |
| `web` container ID | W1 (chép ID thực tế) |
| `store` container ID | S1 (chép ID thực tế) |
| URL truy cập | `http://127.0.0.1:8080/` |
| Nội dung HTTP | `Revision: v1` |
| Giá trị `lesson:key` | `persisted` |

**Vì sao phải lưu ID?** Tên container và service có thể giữ nguyên sau khi cập nhật, trong khi **container ID đổi** mới là bằng chứng rõ ràng rằng container cũ đã được thay thế.

## 5. Thí nghiệm chính: sửa cấu hình rồi chạy lại `up`

Mở **chính file `compose.yaml` vừa dùng**, sửa **hai dòng của `web`**, giữ nguyên service `store`:

```diff
 services:
   web:
     environment:
-      DEMO_REVISION: v1
+      DEMO_REVISION: v2
     ports:
-      - "127.0.0.1:8080:80"
+      - "127.0.0.1:8081:80"
```

Đây là đoạn diff minh họa các dòng cần sửa, không phải toàn bộ cấu hình YAML. File sau khi sửa vẫn phải giữ đầy đủ phần `image`, `command`, `healthcheck`, `store`, `networks` và `volumes`.

### 5.1. Dự đoán trước khi chạy

Hãy thử trả lời:

1. Container `web` sẽ giữ ID W1 hay có ID mới?
2. Redis `store` có cần tạo lại khi chỉ `web` đổi `environment` và `ports` không?
3. URL `:8080` hay `:8081` sẽ phục vụ nội dung mới?
4. Khóa Redis `lesson:key` có còn giá trị `persisted` không?

### 5.2. Kiểm tra cấu hình mới và áp dụng

```bash
docker compose -p compose-update-lab config --quiet
docker compose -p compose-update-lab up -d --wait

docker compose -p compose-update-lab ps
docker compose -p compose-update-lab ps -q web
docker compose -p compose-update-lab ps -q store
```

Compose nhận thấy cấu hình hiệu lực của `web` đã đổi, nên **thông thường tạo lại `web`**. `store` không đổi, nên vẫn giữ container cũ đang chạy. Cụ thể, bạn sẽ thấy:

- ID `web` **W2 khác W1**.
- ID `store` thường **vẫn là S1**.
- Cổng publish của `web` đổi từ `127.0.0.1:8080` sang `127.0.0.1:8081`.
- Volume Redis giữ nguyên và dữ liệu trong đó không bị xóa.

Không yêu cầu output của Compose phải giống hệt một chuỗi log cố định, vì thông báo tiến trình và cách hiển thị khác nhau giữa phiên bản. **Quan sát trạng thái thật** bằng `ps`, ID, HTTP và Redis đáng tin cậy hơn việc chép một mẫu log.

### 5.3. Đối chiếu hành vi sau cập nhật

```bash
# Cổng mới trả về phiên bản v2
curl -sS http://127.0.0.1:8081/

# Cổng cũ không còn thuộc service web của lab
curl -sS http://127.0.0.1:8080/

# Redis vẫn giữ giá trị đã ghi ở lần up đầu
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key

# Xem log nếu hành vi không khớp
docker compose -p compose-update-lab logs --tail=50 web
```

Kết quả mong đợi: cổng `8081` trả về `Revision: v2`; cổng `8080` không còn được **`web` của lab** lắng nghe. Nếu cổng `8080` có một tiến trình khác trên host đang sử dụng, nó vẫn có thể trả lời HTTP, nên không dùng riêng việc «cổng cũ còn trả lời» để kết luận Compose đã lỗi.

Khóa `lesson:key` tiếp tục có giá trị `persisted`. Trong lượt này Redis không bị tạo lại, nhưng việc dùng named volume còn giúp giữ dữ liệu **ngay cả khi container Redis cần tạo lại** (xem thí nghiệm bổ sung ở phần 8).

| Chỉ báo | Trước `up` lần 2 | Sau `up` lần 2 | Kết luận |
| --- | --- | --- | --- |
| `web` container ID | W1 | W2 | `web` được tạo lại |
| `store` container ID | S1 | S1 | Service không đổi được giữ |
| Host port của `web` | 8080 | 8081 | `ports` mới đã có hiệu lực |
| Nội dung HTTP | `Revision: v1` | `Revision: v2` | `environment` mới đã vào container và được script sử dụng |
| Redis `lesson:key` | `persisted` | `persisted` | Dữ liệu không bị ảnh hưởng |

**Điểm cốt lõi:** Compose không sửa trực tiếp `environment` hoặc mapping cổng bên trong một container đang chạy. Nó tạo container mới với cấu hình tương ứng, sau đó đưa service về trạng thái mong muốn.

## 6. Thí nghiệm đối chứng: `restart` có đọc cấu hình mới không?

Giữ nguyên cổng `8081`, sửa tiếp trong `compose.yaml`:

```diff
     environment:
-      DEMO_REVISION: v2
+      DEMO_REVISION: v3
```

**Chưa chạy `up`.** Thử khởi động lại container `web` hiện có:

```bash
docker compose -p compose-update-lab restart web
curl -sS http://127.0.0.1:8081/
docker compose -p compose-update-lab exec -T web sh -c 'printf "%s\n" "$DEMO_REVISION"'
docker compose -p compose-update-lab ps -q web
```

Kết quả mong đợi **vẫn là `Revision: v2`** và biến bên trong container vẫn là `v2`. Lý do: `restart` chỉ dừng rồi chạy lại **container được tạo với cấu hình v2**, nên script tạo lại HTML từ biến môi trường cũ. Container ID vẫn là W2.

Áp dụng cấu hình v3 bằng `up`:

```bash
docker compose -p compose-update-lab up -d --wait
curl -sS http://127.0.0.1:8081/
docker compose -p compose-update-lab exec -T web sh -c 'printf "%s\n" "$DEMO_REVISION"'
docker compose -p compose-update-lab ps -q web
```

Lần này kết quả HTTP và biến môi trường đều thành `v3`; ID `web` đổi sang **W3**. Nhờ vậy có thể phân biệt rõ:

- **`restart`:** tác động đến vòng đời tiến trình của container đã tồn tại.
- **`up`:** đối chiếu cấu hình mô tả và cập nhật container khi cần.

Thay đổi `ports`, `environment`, `command` hoặc mount trong YAML rồi chỉ chạy `restart` là nguyên nhân phổ biến của tình huống «tôi đã sửa file nhưng ứng dụng vẫn chạy cấu hình cũ».

## 7. Chạy `up` lần nữa khi không thay đổi gì

Giữ nguyên file v3, ghi lại ID W3 rồi chạy:

```bash
docker compose -p compose-update-lab ps -q web
docker compose -p compose-update-lab up -d --wait
docker compose -p compose-update-lab ps -q web
```

Với cùng cấu hình, cùng image và container đang ở trạng thái mong muốn, ID `web` **thường không đổi**. Compose có tính chất gần với **idempotent** trong tình huống này: lặp lại thao tác không nhất thiết làm tăng số container hay reset dữ liệu.

Lưu ý không diễn giải điều này thành cam kết rằng mọi lệnh `up` ở mọi hoàn cảnh đều giữ ID: nếu image được cập nhật, container bị mất, project/config đổi, service cần khôi phục hoặc bạn truyền cờ `--force-recreate` thì kết quả có thể khác.

## 8. Thí nghiệm bổ sung: tạo lại container có volume

Để **kiểm tra trực tiếp** dữ liệu bền vững sau khi container `store` bị tạo lại, chỉ thực hiện trên project lab:

```bash
# Đọc dữ liệu và ID trước
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
docker compose -p compose-update-lab ps -q store

# Buộc tạo lại đúng service store (trên project thử nghiệm)
docker compose -p compose-update-lab up -d --wait --force-recreate store

# Đối chiếu ID và đọc lại dữ liệu
docker compose -p compose-update-lab ps -q store
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
```

ID `store` sau thao tác phải khác S1 nếu lệnh thành công, nhưng Redis vẫn đọc ra `persisted` vì AOF nằm trong `store_data` được gắn lại tại `/data`. Thí nghiệm này chỉ xác nhận hành vi lưu trữ trong trường hợp đang xét; volume còn có thể mất dữ liệu do thao tác xóa, hỏng ổ đĩa hoặc sự cố host, nên **không thay thế backup**.

Đối chiếu các cách xử lý dữ liệu:

| Thao tác với lab | Container | Named volume `store_data` |
| --- | --- | --- |
| `up` khi chỉ `web` đổi | `web` tạo lại, `store` thường giữ nguyên | Giữ nguyên |
| `up --force-recreate store` | `store` được tạo lại | Được gắn lại, dữ liệu còn |
| `restart store` | Khởi động lại cùng container | Không bị xóa |
| `down` | Gỡ container và network project | **Giữ** named volume theo mặc định |
| `down --volumes` | Gỡ container/network | **Xóa** named volume khai báo trong project và anonymous volumes liên quan, trừ volume external |

Với môi trường phát triển, có thể muốn giữ dữ liệu mẫu qua nhiều phiên. Với kiểm thử tích hợp, thường muốn xóa volume **của từng job riêng biệt** sau khi lưu kết quả test để đảm bảo sạch trạng thái. Với triển khai trên một máy chủ, dữ liệu thật cần backup, restore và kế hoạch cập nhật độc lập với việc Compose tạo lại container.

## 9. Những thay đổi nào cần cách cập nhật khác?

### 9.1. Sửa `image` hoặc build mã mới

Khi thay tag trong `image:`, ví dụ từ một phiên bản đã được kiểm thử sang phiên bản khác, `up` sẽ áp dụng cấu hình image mới và tạo lại service khi cần. Nếu tag không tồn tại trong cache, Compose có thể kéo image theo chính sách pull. Nếu đang dùng `build:` cho mã nguồn tự phát triển, sửa code **không có nghĩa** rằng image cũ tự đổi. Hãy build lại một cách có chủ đích:

```bash
# Cho service có thuộc tính build:, thực hiện build rồi up
docker compose -p compose-update-lab up -d --build
```

**Lưu ý với lab này:** file Compose đang dùng `image:` cho `web` và `store`, không khai báo `build:`, nên `--build` không giúp biên dịch mã ứng dụng nào. Với image đã phát hành từ registry, quy trình phổ biến là cập nhật phiên bản/digest, `pull` khi phù hợp, rồi `up -d`. Không giả định rằng sửa mã trên host hoặc đẩy lại cùng một tag sẽ tự làm container đang chạy đổi mã.

### 9.2. Đổi biến môi trường có nội suy

Ngoài giá trị trực tiếp như `DEMO_REVISION: v3`, Compose hỗ trợ nội suy biến từ shell và file môi trường. Ví dụ nếu chuyển cấu hình cổng thành:

```yaml
ports:
  - "127.0.0.1:${HOST_PORT:-8081}:80"
```

Khi thay `HOST_PORT` trong nguồn nội suy rồi chạy lại `up`, Compose xét **cấu hình đã được nội suy**. Bạn cần chạy `docker compose config` với **cùng bộ `-f`, `--env-file`, project và biến shell** như khi `up` để nhìn đúng cấu hình hiệu lực.

Phân biệt:

- `.env` hoặc `--env-file` có thể cấp giá trị để **Compose nội suy**.
- `environment` hoặc `env_file` ở cấp service quyết định biến nào được đưa vào **môi trường container**.
- `secrets` cho phép ứng dụng nhận bí mật dạng file nếu image hỗ trợ, nhưng bảo vệ nguồn file và quyền đọc vẫn là việc phải thiết kế; thay đổi nguồn secret không mặc nhiên làm tiến trình đang chạy nạp lại giá trị.

Không in nội dung secret thật trong ví dụ, không commit file chứa credentials và không đăng output `config` đã nội suy lên nơi công khai.

### 9.3. Thêm service phụ thuộc

Trong lab, `web` không cần Redis để render trang nên không có `depends_on`. Nếu đây là một API thực sự phải kết nối Redis, có thể khai báo:

```yaml
services:
  api:
    image: example-api:1.0   # image minh họa, không có sẵn trong lab
    depends_on:
      store:
        condition: service_healthy
    networks:
      - app_net
```

Với `store` có `healthcheck`, điều kiện `service_healthy` giúp Compose chờ Redis sẵn sàng trước khi khởi tạo service phụ thuộc khi dựng stack. Tuy nhiên, nó không thay thế retry khi kết nối mất trong lúc chạy, không tự chạy migration và không chứng minh mọi chức năng của Redis hay API đều hoạt động.

## 10. Bảng đối chiếu những lệnh thường bị nhầm

| Lệnh | Tác động chính | Khi nào sử dụng? |
| --- | --- | --- |
| `docker compose up -d` | Tạo/chạy stack; áp dụng cấu hình và image thay đổi bằng cách tạo lại khi cần | Sau khi sửa `compose.yaml` hoặc muốn khôi phục các service |
| `docker compose up -d --wait` | Giống `up -d`, thêm chờ trạng thái chạy/healthy được hỗ trợ | Khi bước tiếp theo cần service sẵn sàng |
| `docker compose restart web` | Restart container `web` hiện có; **không** áp dụng environment/ports mới | Khi chỉ cần khởi động lại tiến trình với cấu hình container hiện hành |
| `docker compose stop` / `start` | Dừng/chạy container hiện có | Tạm ngừng stack mà không gỡ container |
| `docker compose up -d --no-recreate` | Không tạo lại container đang có dù cấu hình cần cập nhật | Chỉ khi chủ động muốn bỏ qua cập nhật container hiện có |
| `docker compose up -d --force-recreate` | Buộc tạo lại container mục tiêu, kể cả khi cấu hình không đổi | Kiểm thử vòng đời, xử lý tình trạng cần tạo lại có kiểm soát |
| `docker compose pull` | Kéo image theo khai báo | Chuẩn bị image mới trước khi `up`; chỉ `pull` chưa thay container |
| `docker compose up -d --build` | Build các service có `build:` rồi áp dụng stack | Khi mã/Dockerfile dùng để build image đã đổi |
| `docker compose down` | Gỡ container và network của project | Dừng và gỡ stack; named volume vẫn giữ mặc định |
| `docker compose down --volumes` | Gỡ cả các volume thuộc phạm vi lệnh | Dọn **project thử nghiệm** khi thật sự chấp nhận xóa dữ liệu |

Trong bảng, các lệnh được viết ngắn gọn; khi thực hành với lab này, **thêm `-p compose-update-lab`** vào sau `docker compose` để luôn thao tác cùng project.

## 11. Chẩn đoán khi chạy `up` nhưng hành vi không như mong đợi

Trước tiên kiểm tra **bạn có đang làm việc với đúng project, file và Docker context hay không**. Cùng một service name `web` có thể tồn tại ở nhiều project khác nhau; nếu quên `-p`, bạn có thể tạo stack mới thay vì cập nhật stack vừa chạy.

Sử dụng các lệnh quan sát dưới đây:

```bash
# Cấu hình thực tế sau khi Compose xử lý YAML và biến môi trường
docker compose -p compose-update-lab config

# Container, trạng thái và cổng
docker compose -p compose-update-lab ps

# Log mới nhất của service
docker compose -p compose-update-lab logs --tail=100 web
docker compose -p compose-update-lab logs --tail=100 store

# Biến environment mà container web thật sự có
docker compose -p compose-update-lab exec -T web sh -c 'printf "%s\n" "$DEMO_REVISION"'

# Kiểm tra giá trị dữ liệu trong Redis
docker compose -p compose-update-lab exec -T store redis-cli GET lesson:key
```

Nếu dùng `config` với dữ liệu thực tế, cần thận trọng vì giá trị nhạy cảm có thể xuất hiện trong output.

| Hiện tượng | Nguyên nhân có thể | Bước kiểm tra và xử lý |
| --- | --- | --- |
| `up` xong nhưng HTTP vẫn là v2 | Chỉ chạy `restart`; chạy nhầm project; sửa file không phải file dùng khi `up` | So sánh `config`, `ps -q`, biến thực trong container; dùng đúng project và `up -d` |
| Không truy cập được `:8081` | Web chưa healthy, port bị chiếm, publish/bind sai, lệnh Nginx lỗi | `ps`, `logs web`, `config`, thử request đến đúng `127.0.0.1` |
| ID `web` không thay đổi dù tưởng đã sửa YAML | Giá trị hiệu lực thực tế không đổi, hoặc dùng `--no-recreate` | Xem `config` và cờ lệnh; xác nhận file đã lưu |
| ID `store` đổi dù không sửa `store` | Dùng `--force-recreate`, thay image, project/context khác, container cũ bị mất | Xem lệnh đã dùng, `ps`, cấu hình và trạng thái image |
| Dữ liệu Redis trống sau cập nhật | Đã xóa volume, đổi volume/mount, dùng project khác hoặc ghi sai database/key | Xem tên project, mount, `volumes`, lịch sử cleanup và backup |
| `up` báo `port is already allocated` | Host port đang bị tiến trình/container khác sử dụng | Đổi host port trong Compose hoặc giải phóng đúng tiến trình đang giữ cổng |
| Service báo `unhealthy` | Lệnh healthcheck lỗi hoặc ứng dụng chưa sẵn sàng | Xem `logs`, thử healthcheck trong container, chỉnh timing và cách kiểm tra |
| Hai job CI ảnh hưởng nhau | Trùng project name, host port hoặc volume external | Dùng project riêng cho mỗi job, ưu tiên network nội bộ, dọn đúng project sau test |

**Một bài học quan trọng về healthcheck:** «running» chỉ cho biết tiến trình container đang chạy; «healthy» phụ thuộc vào lệnh check đã khai báo. `up --wait` không thay thế kiểm thử API end-to-end. Với ứng dụng nhiều container, thêm kiểm thử luồng nghiệp vụ sau khi các service báo healthy.

## 12. Dọn lab an toàn

Khi kết thúc, nếu muốn giữ dữ liệu Redis để dùng lại lần sau:

```bash
docker compose -p compose-update-lab down
```

Nếu cần xóa sạch **dữ liệu thử nghiệm** của riêng lab để bắt đầu lại từ trạng thái trắng:

```bash
# CHỈ dùng nếu project này đúng là lab và dữ liệu được phép xóa
docker compose -p compose-update-lab down --volumes
```

Trước khi dùng lệnh thứ hai, xác nhận project name và dữ liệu trong volume. Không áp dụng thói quen `down --volumes` vào ứng dụng production: xóa volume có thể xóa dữ liệu cần giữ và không thể khôi phục nếu không có backup.

## 13. Bài tập tự kiểm tra

### Bài 1. Giải thích kết quả

Một bạn chạy stack v1, sửa `DEMO_REVISION` từ `v1` sang `v2` rồi dùng `docker compose restart web`. Nội dung HTTP vẫn hiện `v1`. Kết quả này có phải lỗi Docker không? Hãy nêu lệnh cần chạy và bằng chứng để kiểm tra.

**Đáp án gợi ý:** Không phải lỗi Compose. Container được tạo từ cấu hình v1 vẫn giữ environment v1 khi restart. Dùng `docker compose up -d` đúng project để tạo lại container cần thiết; kiểm tra `ps -q web`, biến environment bên trong và kết quả HTTP.

### Bài 2. Bằng chứng recreate

Bạn thấy tên container `compose-update-lab-web-1` vẫn như cũ trước và sau khi `up` nhưng ID thay đổi từ W1 sang W2. Điều đó chứng minh gì? Volume Redis có bị xóa không?

**Đáp án gợi ý:** Container `web` đã được thay mới nhưng tên ổn định theo project/service. Việc thay `web` không xóa volume Redis. Khi volume được gắn lại theo cấu hình và không bị thao tác phá hủy, dữ liệu của nó vẫn còn.

### Bài 3. Chọn cách cập nhật

Hãy chọn thao tác phù hợp với từng mục tiêu:

1. Thay `environment` và `ports` của service chạy.
2. Chỉ muốn restart tiến trình, giữ nguyên cấu hình container hiện tại.
3. Đã sửa Dockerfile và mã nguồn cho service khai báo `build:`.
4. Muốn kiểm tra named volume có bền vững sau khi container bị tạo lại.
5. Muốn dọn toàn bộ dữ liệu database tạm của một job CI đã kết thúc.

**Đáp án gợi ý:** (1) `up -d`; (2) `restart`; (3) `up -d --build`; (4) `up -d --force-recreate <service>` rồi đọc lại dữ liệu; (5) `down --volumes` **chỉ với project CI riêng** sau khi lưu artifact/test result.

### Bài 4. Nâng độ khó

Đổi cổng host của `web` sang `8082`, chạy `config`, dự đoán ID, thực hiện `up` và so sánh. Sau đó trả lời: nếu đổi một service phụ thuộc từ «healthy» sang «unhealthy», `depends_on: condition: service_healthy` giúp điều gì ở lần dựng stack, và ứng dụng vẫn phải tự xử lý điều gì khi service phụ thuộc mất kết nối về sau?

**Đáp án gợi ý:** `web` có thể được tạo lại do mapping cổng đổi; nội dung ở `:8082` phản ánh giá trị môi trường đang có. `depends_on` phối hợp điều kiện sẵn sàng tại thời điểm khởi tạo; ứng dụng vẫn cần timeout, retry có giới hạn và xử lý lỗi kết nối trong lúc chạy.

## 14. Checklist kết quả đạt yêu cầu

- [ ] Tôi đã tạo được stack `web + store` bằng `docker compose up`.
- [ ] Tôi biết cách kiểm tra cấu hình đã ghép bằng `docker compose config` trước khi cập nhật.
- [ ] Tôi đã lưu ID, URL, nội dung HTTP và dữ liệu Redis trước khi chỉnh YAML.
- [ ] Tôi đổi `DEMO_REVISION` và `ports`, chạy lại `up` rồi đối chiếu bằng chứng sau cập nhật.
- [ ] Tôi giải thích được vì sao `restart` không áp dụng environment mới từ YAML.
- [ ] Tôi xác minh được container thay đổi có thể được tạo lại mà named volume vẫn giữ dữ liệu.
- [ ] Tôi phân biệt được thay cấu hình, thay image, build lại mã và thay dữ liệu.
- [ ] Tôi biết giới hạn của healthcheck/`depends_on` và biết dùng `ps`, `logs` khi lỗi.
- [ ] Tôi dọn đúng project lab và hiểu khi nào `down --volumes` gây mất dữ liệu.

**Ghi nhớ:** Khi chạy lại `docker compose up` sau khi sửa file, hãy đối chiếu **cấu hình hiệu lực → ID container → cổng và hành vi ứng dụng → dữ liệu volume**. Đó là cách chứng minh Compose đã áp dụng thay đổi, tránh suy đoán chỉ từ một dòng log hoặc tên container. Kỹ năng này áp dụng trực tiếp cho stack phát triển, kiểm thử tích hợp có thể tái tạo và triển khai một máy chủ; ở mỗi phạm vi, việc quản lý secrets, dữ liệu bền vững và rủi ro downtime cần chính sách riêng.
