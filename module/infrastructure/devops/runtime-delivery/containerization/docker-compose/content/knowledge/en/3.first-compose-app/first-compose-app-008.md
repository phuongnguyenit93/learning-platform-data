# Dọn môi trường thực hành mà vẫn bảo toàn dữ liệu cần giữ

Sau khi chạy ứng dụng nhiều container bằng Docker Compose, người học thường muốn trả lại máy về trạng thái gọn gàng để bắt đầu bài tiếp theo. Tuy nhiên, **dọn container, network và dọn dữ liệu là các việc khác nhau**. Một lệnh xóa quá rộng có thể xóa cả cơ sở dữ liệu, tệp upload hoặc artifact kiểm thử mà bạn vẫn cần.

Bài học thuộc chương **Ứng dụng Compose đầu tiên** trong module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ thực hành một vòng đời ứng dụng có thể tái tạo: dựng stack, ghi dữ liệu vào volume, hạ stack, dựng lại và xác minh dữ liệu vẫn còn; sau đó kiểm kê, sao lưu và chỉ xóa tài nguyên khi đã xác định rõ chúng có thể bỏ. Những nguyên tắc này cũng áp dụng khi Compose quản lý service, network, volume, biến môi trường, secrets, healthcheck và các phụ thuộc trong môi trường phát triển hoặc kiểm thử tích hợp.

## 1. Xác định thứ cần dọn và thứ cần giữ

Compose quản lý tài nguyên theo **project**. Project thường lấy tên thư mục, nhưng có thể được xác định bằng `name:` trong Compose file, biến `COMPOSE_PROJECT_NAME` hoặc tùy chọn `-p`; các lựa chọn này có mức ưu tiên khác nhau. Bởi vậy, trước mỗi lệnh có tác dụng xóa, bạn cần biết đang thao tác với **Docker context nào, project nào, Compose file nào**.

| Tài nguyên | Vai trò | Điều xảy ra khi `docker compose down` thông thường | Lưu ý về dữ liệu |
| --- | --- | --- | --- |
| Container của service | Chạy tiến trình ứng dụng, API, database, worker... | Bị dừng và xóa | Tệp chỉ nằm trong lớp ghi của container sẽ mất theo container. |
| Network do Compose tạo | Kết nối các service trong project | Bị xóa nếu thuộc project | Network khai báo `external: true` không do `down` xóa. |
| Named volume do Compose quản lý | Giữ database, cache cần lưu hoặc tệp ứng dụng | **Được giữ lại** theo mặc định | Có thể bị xóa nếu dùng `down --volumes`. |
| Anonymous volume | Vùng lưu trữ không có tên ổn định do người dùng đặt | Không bị xóa bởi `down` mặc định | Khi `up` lại, volume cũ thường **không tự được gắn lại**, vì không có tên ổn định trong cấu hình. |
| Bind mount (`./data:/data`) | Gắn thư mục/tệp từ host vào container | Dữ liệu trên host vẫn còn | `down --volumes` không tự xóa thư mục host này; người dùng tự quản lý vòng đời của nó. |
| Image | Mẫu để tạo container | Được giữ lại | Chỉ bị xóa qua tùy chọn xóa image hoặc lệnh dọn image phù hợp. |
| Tệp Compose, `.env`, tệp secrets trên host | Cấu hình stack và thông tin nhạy cảm | Không bị xóa | Không đưa secrets vào bản sao lưu/log công khai. |

Phân biệt thêm hai nguồn dữ liệu thường bị nhầm:

- **Lớp ghi của container** là dữ liệu nằm trong filesystem của một container, ngoài các mount. Khi container bị xóa, dữ liệu này cũng mất. Đừng lưu dữ liệu cần bền vững chỉ tại đây.
- **Volume/bind mount** tách vòng đời dữ liệu khỏi container. Named volume phù hợp khi Docker quản lý nơi lưu; bind mount phù hợp khi cần thấy trực tiếp tệp trên host. Cả hai vẫn cần chính sách sao lưu riêng nếu dữ liệu có giá trị.

`docker compose down` thường là lựa chọn thích hợp để **dọn môi trường chạy nhưng giữ named volume**. Tuy vậy, chỉ việc giữ volume chưa bảo đảm tính an toàn của dữ liệu: cần biết có volume nào được dùng, dữ liệu nằm ở đâu và có bản sao khi cần phục hồi.

## 2. Chọn đúng mức dọn dẹp

Các lệnh sau có phạm vi khác nhau:

| Lệnh | Tác động chính | Khi nào dùng |
| --- | --- | --- |
| `docker compose stop` | Dừng các container, **không xóa** chúng | Nghỉ thực hành và muốn `start` lại nhanh. |
| `docker compose start` | Khởi động các container đã tồn tại | Tiếp tục stack đã `stop`. |
| `docker compose down` | Dừng/xóa container và network do project tạo; giữ named volume và image | Kết thúc buổi thực hành, muốn có thể `up` lại với dữ liệu cũ. |
| `docker compose down --remove-orphans` | Như `down` và xóa các container cùng project nhưng không còn được định nghĩa trong Compose file hiện tại | Đã kiểm tra các service cũ không còn cần dùng. |
| `docker compose down --volumes` hoặc `down -v` | Như `down`, đồng thời xóa named volume khai báo ở `volumes:` và anonymous volume gắn vào container | **Chỉ dùng khi đã xác nhận dữ liệu trong các volume này được phép xóa.** |
| `docker compose down --rmi local` / `--rmi all` | Yêu cầu xóa image thuộc phạm vi tùy chọn (có thể bị từ chối nếu đang được sử dụng) | Khi cần dọn thêm dung lượng image và đã đánh giá ảnh hưởng tới stack khác. |
| `docker compose rm` | Xóa các container service đã dừng | Khi muốn xóa container riêng lẻ hoặc một số service, thay vì hạ cả project. |

`docker compose down` không tự xóa volume được khai báo `external: true`. Tương tự, Compose không xóa thư mục bind mount của host ngay cả khi dùng `down -v`. Đổi lại, nếu dùng `down` rồi `up`, anonymous volume cũ có thể vẫn chiếm dung lượng nhưng không được nối lại; dữ liệu cần dùng lâu dài nên đặt trong named volume hoặc bind mount rõ ràng.

**Tránh dùng lệnh toàn cục như `docker system prune --volumes` hay `docker volume prune` chỉ để dọn một bài Compose.** Chúng tác động ngoài phạm vi project; các volume không được container tham chiếu có thể chứa dữ liệu cần giữ. Các lựa chọn xóa dữ liệu cần phải có kiểm kê và mục đích cụ thể.

## 3. Thực hành: hạ stack rồi dựng lại mà không mất dữ liệu

Ví dụ sau dùng một service Alpine ghi mốc thời gian mỗi lần khởi động vào named volume. Vì có `name: cleanup-lab`, tên volume do Compose tạo thông thường là `cleanup-lab_lab_data`, trừ khi người chạy ghi đè project name hoặc đổi `name` của volume.

Tạo **thư mục thực hành mới, riêng biệt** và lưu cấu hình sau thành `compose.yaml`:

```yaml
name: cleanup-lab

services:
  memo:
    image: alpine:3.20
    command:
      - sh
      - -c
      - "date -u +%FT%TZ >> /data/visits.log; sleep 3600"
    volumes:
      - lab_data:/data

volumes:
  lab_data:
```

### Bước 1 — Nhận diện đúng project và dựng stack

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --volumes
docker compose up -d
docker compose ps
docker compose exec -T memo cat /data/visits.log
```

`config --quiet` kiểm tra cấu hình mà không in toàn bộ giá trị biến đã nội suy. `exec -T` vô hiệu hóa cấp phát TTY để lệnh chạy được từ terminal hoặc script. Lần đầu chạy, tệp `visits.log` thường có một dòng timestamp theo UTC. Image Alpine có thể cần pull qua mạng nếu máy chưa có.

Xác nhận named volume tồn tại:

```bash
docker volume ls --filter label=com.docker.compose.project=cleanup-lab
docker volume inspect cleanup-lab_lab_data
```

Volume có label Compose project giúp nhận diện chủ sở hữu, nhưng trong stack thực tế phải đọc cấu hình `volumes:` và thông tin mount của container trước khi kết luận volume nào chứa dữ liệu quan trọng. Không suy ra mọi volume đều có tên theo quy tắc mặc định; `name:` tường minh hoặc `external: true` có thể thay đổi tên thực.

### Bước 2 — Dọn container/network, giữ volume

```bash
docker compose down
docker compose ps -a
docker volume inspect cleanup-lab_lab_data
```

Kỳ vọng: container `memo` không còn; network do project tạo đã được dọn; lệnh `docker volume inspect` vẫn tìm thấy `cleanup-lab_lab_data`. Nếu chỉ muốn tạm dừng mà giữ nguyên container, ở bước này có thể dùng `docker compose stop` và sau đó `docker compose start` thay vì `down`.

### Bước 3 — Dựng lại và kiểm tra dữ liệu cũ

```bash
docker compose up -d
docker compose exec -T memo cat /data/visits.log
```

Kỳ vọng: `visits.log` có **ít nhất hai dòng**, gồm dòng của lần chạy trước và dòng vừa ghi khi tạo container mới. Đó là bằng chứng named volume đã tồn tại qua lần `down` và được gắn lại bằng cùng tên project và cấu hình.

Nếu chỉ thấy một dòng, kiểm tra project name, tên volume và mount thực tế. Ví dụ, chạy `docker compose -p project-khac up -d` tạo vùng tài nguyên khác với `name: cleanup-lab`, nên ứng dụng có thể đang ghi vào một volume mới. Cũng cần chắc chắn rằng service không được cấu hình xóa/ghi đè file mỗi lần khởi động.

Hạ stack sau khi xác minh để chuẩn bị sao lưu:

```bash
docker compose down
docker volume inspect cleanup-lab_lab_data
```

Đến đây môi trường thực hành đã được dọn gọn và **dữ liệu mẫu vẫn còn trong named volume**. Bạn có thể dừng tại đây nếu mục tiêu chỉ là giữ dữ liệu cho lần học tiếp theo.

## 4. Quy trình dọn môi trường có dữ liệu thực

Trước khi thao tác trên một stack có database, message broker, tệp upload, logs hoặc secrets, nên đi theo trình tự:

1. **Chốt phạm vi**: ghi nhận Docker context, project name, thư mục Compose và các tùy chọn `-f`, `-p` đã sử dụng lúc tạo stack. Hãy thực hiện lệnh quản trị với đúng tập Compose file và project name đó.
2. **Liệt kê tài nguyên**: xem container, network, volume và bind mount đang dùng; đối chiếu với các service trong cấu hình. Phân loại thành dữ liệu có thể tái tạo, dữ liệu cần giữ và dữ liệu không chắc chắn.
3. **Ngừng ghi hoặc tạo bản sao nhất quán**: dừng các service ghi dữ liệu trước khi sao lưu mức file, hoặc dùng backup logic/snapshot nhất quán được ứng dụng hỗ trợ.
4. **Sao lưu và thử phục hồi**: lưu bản sao ở nơi khác với volume nguồn; xác nhận nội dung và thử giải nén/khôi phục trong môi trường độc lập.
5. **Dọn đúng phạm vi**: ưu tiên `docker compose down`. Chỉ xóa volume, bind mount hoặc image khi từng tài nguyên đã được xác minh không còn cần thiết.
6. **Kiểm tra sau dọn**: bảo đảm container/network mong muốn đã biến mất, còn các volume hoặc thư mục cần giữ vẫn truy cập được.

Các lệnh kiểm kê hữu ích, chạy từ đúng thư mục dự án:

```bash
docker context show
docker compose ps -a
docker compose config --services
docker compose config --volumes
docker volume ls
docker system df
```

Lưu ý: `docker compose config` nếu in toàn bộ có thể đưa giá trị môi trường đã nội suy vào màn hình/log; khi chỉ xác nhận cú pháp, dùng `--quiet`. Dữ liệu thực tế nằm trên mount nào còn phụ thuộc cấu hình của từng service. Muốn xem mount của container đang chạy, có thể dùng `docker inspect` với đúng container ID sau khi đã xác định container thuộc project; tránh chia sẻ cả kết quả inspect vì có thể chứa cấu hình và biến môi trường nhạy cảm.

### Những loại dữ liệu cần xử lý riêng

- **Named volume của database:** thường cần giữ qua `down`; với PostgreSQL/MySQL và hệ quản trị tương tự, sao lưu logic bằng công cụ phù hợp hoặc snapshot nhất quán thường an toàn hơn việc nén thư mục dữ liệu khi database còn ghi. Bản backup phải được thử restore.
- **Bind mount:** dữ liệu là tệp/thư mục trên host, ví dụ `./uploads:/app/uploads`. Compose không tự xóa chúng. Kiểm tra đường dẫn thực, quyền sở hữu, dung lượng và chính sách lưu trữ trước khi tự xóa.
- **Anonymous volume:** có nguy cơ bị bỏ lại và khó nối lại khi recreate container. Nếu dữ liệu quan trọng, chuyển sang named volume hoặc sao lưu/di chuyển có kế hoạch.
- **Secrets, `.env` và cấu hình chứa thông tin xác thực:** thường vẫn còn trên host sau khi hạ stack. Chỉ giữ theo chính sách cần thiết; bảo vệ bản sao lưu, tránh log lộ biến môi trường hoặc commit secrets vào Git.
- **Image/cache/nhật ký:** thường có thể tạo lại hoặc thu dọn theo chính sách, nhưng image cần giữ cho chạy offline và logs cần lưu để điều tra sự cố phải được xác định trước.

## 5. Sao lưu named volume của bài thực hành

Phần này dùng **Bash trên Linux, macOS hoặc WSL2**; câu lệnh `"$PWD/backups"` là đường dẫn theo shell này. Trên PowerShell thuần Windows cần dùng đường dẫn bind mount phù hợp môi trường Docker Desktop; các lệnh `docker compose` ở phần trước không phụ thuộc shell.

Trong lab, container đã được hạ bằng `docker compose down` nên không còn tiến trình ghi vào volume. Tạo thư mục backup trên host:

```bash
mkdir -p backups
docker volume inspect cleanup-lab_lab_data
```

**Chỉ tiếp tục nếu volume inspect báo tồn tại đúng volume cần sao lưu.** Khi dùng `docker run -v`/`--mount type=volume`, Docker có thể tự tạo named volume nếu tên đưa vào chưa có, khiến người dùng tưởng đã sao lưu đúng nguồn nhưng thực tế tạo một volume rỗng.

Đóng gói toàn bộ nội dung volume vào `backups/lab-data.tgz`:

```bash
docker run --rm \
  --mount type=volume,src=cleanup-lab_lab_data,dst=/source,readonly \
  --mount "type=bind,src=$PWD/backups,dst=/backup" \
  alpine:3.20 \
  sh -c 'cd /source && tar -czf /backup/lab-data.tgz .'

tar -tzf backups/lab-data.tgz
```

Kỳ vọng danh sách bên trong archive có `./visits.log`. Tệp backup nằm trong `backups/` của host, **không nằm trong volume** đang sao lưu. Nếu dữ liệu là database hoạt động, phải đảm bảo backup nhất quán bằng cách dừng ghi hoặc dùng công cụ chuyên dụng; nén tệp khi service đang ghi có thể tạo bản sao không phục hồi được.

### Thử phục hồi vào một volume khác

Để bảo vệ dữ liệu nguồn, không giải nén đè lên volume `cleanup-lab_lab_data`. Thử restore vào volume mới:

```bash
docker volume create cleanup-lab_restore_test

docker run --rm \
  --mount type=volume,src=cleanup-lab_restore_test,dst=/restore \
  --mount "type=bind,src=$PWD/backups,dst=/backup,readonly" \
  alpine:3.20 \
  sh -c 'cd /restore && tar -xzf /backup/lab-data.tgz && cat /restore/visits.log'
```

Kỳ vọng đọc lại được những dòng thời gian đã lưu. Cần kiểm tra sâu hơn với dữ liệu thực, ví dụ chạy ứng dụng hoặc kiểm tra bản ghi trong database sau khi restore. Bản sao lưu có thể chứa secrets hoặc dữ liệu cá nhân; đặt tại kho lưu trữ có phân quyền và chính sách giữ/xóa phù hợp.

Khi không còn cần volume **thử phục hồi** và chắc chắn không container nào dùng, bạn có thể xóa riêng volume này:

```bash
docker volume rm cleanup-lab_restore_test
```

Chỉ áp dụng lệnh đó cho volume thử nghiệm `cleanup-lab_restore_test`; giữ lại `cleanup-lab_lab_data` nếu còn muốn học tiếp với dữ liệu cũ.

## 6. Khi nào mới được xóa volume của project?

Giả sử sau một thời gian bạn muốn trả lab về trạng thái hoàn toàn sạch, gồm cả dữ liệu. Quyết định xóa phải dựa trên **ba xác nhận**: đang ở đúng project; dữ liệu trong các volume thuộc project được phép bỏ; bản backup cần thiết đã được tạo và kiểm tra.

Lệnh sau **mang tính phá hủy dữ liệu**, chỉ thực hiện với lab mẫu mà bạn đã kiểm chứng và thực sự muốn xóa:

```bash
# CHỈ VỚI LAB ĐƯỢC PHÉP XÓA DỮ LIỆU
docker compose down --volumes
```

Với cấu hình ví dụ, lệnh này xóa named volume `cleanup-lab_lab_data`. Không dùng nó trên dự án thực chỉ vì bạn muốn dọn container. Sau khi xóa, xác minh bằng:

```bash
docker volume inspect cleanup-lab_lab_data
```

Lúc này lệnh `inspect` phải báo không tìm thấy volume, **nếu** không có thành phần nào tạo lại volume sau lệnh xóa. Để bắt đầu lab từ đầu, `docker compose up -d` sẽ tạo volume trống mới và file log chỉ có dữ liệu lần chạy mới. Nếu cần phục hồi dữ liệu cũ, hãy làm theo quy trình restore có kiểm soát từ bản backup đã xác minh, thay vì giả định `up` có thể khôi phục tệp đã xóa.

Không nhầm `down --volumes` với `docker volume prune`:

- `down --volumes` hoạt động theo project đang chọn, xóa các named volume khai báo trong Compose file và anonymous volume gắn với container của project; external volume không bị xóa bởi Compose.
- `docker volume prune` xóa các volume không được container sử dụng theo phạm vi/tùy chọn của lệnh; đây là thao tác ở mức daemon, không giới hạn trong project thực hành. Tùy phiên bản/tùy chọn, phạm vi named volume có thể khác, nên phải kiểm tra tài liệu của phiên bản đang dùng trước khi chạy.

## 7. Các tình huống dễ mất dữ liệu hoặc dọn thiếu

| Tình huống | Vì sao xảy ra | Cách xử lý |
| --- | --- | --- |
| `down` rồi `up` nhưng dữ liệu biến mất | Dữ liệu từng nằm trong lớp ghi container, anonymous volume mới, hoặc project/volume name đã đổi | Kiểm tra mount và project; dùng named volume/bind mount ổn định. |
| Vẫn còn volume sau `down` | Hành vi mặc định là giữ named/anonymous volume | Giữ nếu cần dữ liệu; chỉ xóa sau khi phân loại và sao lưu. |
| Dùng `down -v` rồi database mất toàn bộ | Named volume của database đã bị xóa | Khôi phục từ bản backup độc lập; nếu không có backup, không có bảo đảm phục hồi. |
| Ứng dụng còn file trong `./data` sau `down -v` | Đây là bind mount từ host | Dọn thủ công theo đúng đường dẫn đã kiểm tra nếu dữ liệu được phép xóa. |
| `down` không dọn hết container | Có thể là container thuộc project khác, service orphan hoặc được tạo ngoài Compose | Đối chiếu project label và nguồn gốc; chỉ dùng `--remove-orphans` khi đã xác minh phạm vi. |
| Xóa volume báo `volume is in use` | Một container vẫn đang tham chiếu volume | Dùng `docker ps -a --filter volume=<ten-volume>` để tìm container, xác nhận rồi xử lý từng container; không cưỡng ép xóa mù quáng. |
| Đã sao lưu nhưng giải nén không có file mong đợi | Chọn sai volume, sai vị trí archive hoặc backup đang ghi dở | Kiểm tra `docker volume inspect` trước backup, danh sách archive và thử restore trên volume mới. |
| Dọn nhầm môi trường khác | Context, `-p`, `-f` hoặc `COMPOSE_PROJECT_NAME` khác với dự kiến | Dừng lệnh xóa, xác nhận lại daemon và project trước khi thao tác. |

## 8. Checklist trước và sau buổi thực hành

**Trước khi dọn:**

- [ ] `docker context show` đang trỏ đúng Docker daemon.
- [ ] Đã xác nhận project name, Compose file và các service đang chạy.
- [ ] Đã phân biệt dữ liệu trong named volume, anonymous volume, bind mount và lớp ghi container.
- [ ] Đã xác định dữ liệu phải giữ: database, uploads, bài làm, báo cáo kiểm thử, logs hoặc secrets liên quan.
- [ ] Với dữ liệu quan trọng, đã có backup nhất quán **và kiểm tra được khả năng restore**.

**Sau khi dọn:**

- [ ] `docker compose ps -a` cho thấy container của project đã dọn theo dự kiến.
- [ ] Container/network không cần thiết đã được gỡ bằng lệnh đúng phạm vi project.
- [ ] Named volume và thư mục bind mount phải giữ vẫn còn, có thể truy cập.
- [ ] Không chạy lệnh prune toàn cục hoặc `down -v` khi chưa cho phép xóa dữ liệu.
- [ ] Có thể `docker compose up -d` lại và kiểm tra dữ liệu cũ từ volume được giữ.

**Tự kiểm tra:** Nếu bạn chỉ muốn ngừng các container đến ngày mai, chọn `stop` hay `down -v`? Nếu muốn hạ stack, giải phóng container/network nhưng giữ database trong named volume, chọn lệnh nào? Nếu một tệp nằm trong `./uploads` được bind mount, `down --volumes` có xóa tệp đó không? Câu trả lời lần lượt là **`docker compose stop`**, **`docker compose down`**, và **không**.

Thao tác dọn môi trường Compose an toàn luôn bắt đầu từ việc phân loại dữ liệu và xác định phạm vi project. Khi có thể giải thích chính xác thứ gì sẽ biến mất và thứ gì sẽ được giữ, bạn mới có thể tái tạo stack nhiều container cho buổi thực hành tiếp theo mà vẫn bảo toàn các dữ liệu có giá trị.
