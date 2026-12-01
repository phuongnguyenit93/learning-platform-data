# Xem log, thực thi lệnh và cập nhật một service trong stack

Khi một ứng dụng chạy bằng Docker Compose, mỗi service có thể tạo một hoặc nhiều container. Người vận hành cần biết service nào đang lỗi, đọc log đúng phạm vi, chạy lệnh kiểm tra bên trong container và cập nhật một thành phần mà không làm gián đoạn không cần thiết các thành phần còn lại.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học thực hành quản lý vòng đời container, cấu hình runtime, network và storage. Bài học này tập trung vào ba thao tác vận hành thường xuyên với Compose: quan sát log, thực thi lệnh trong container và triển khai thay đổi cho một service trong stack.

## 1. Phân biệt project, service và container khi vận hành

Compose dùng ba khái niệm có liên quan nhưng không đồng nhất:

| Khái niệm | Ý nghĩa khi vận hành | Ví dụ |
|---|---|---|
| Project | Nhóm tài nguyên của một lần triển khai Compose | `payments-prod` |
| Service | Khai báo một thành phần trong Compose file | `api`, `worker`, `db` |
| Container | Instance cụ thể được Docker Engine tạo từ service | `payments-prod-api-1` |

Một service có thể có nhiều container instance khi được scale. Vì vậy, khi nói “xem log service API”, Compose có thể tổng hợp log từ tất cả container thuộc service đó. Khi cần điều tra một replica cụ thể, phải xác định container tương ứng.

Các lệnh trong bài được chạy tại thư mục chứa file Compose. Nếu file có tên hoặc vị trí khác, dùng `-f` để chỉ định file và `-p` để chọn đúng project:

~~~bash
docker compose -f deploy/compose.yaml -p payments-prod ps
~~~

Tên project phải nhất quán giữa các lệnh. Nếu quên `-p` hoặc chạy từ thư mục khác làm Compose chọn project name khác, lệnh có thể nhắm đến một nhóm tài nguyên khác.

## 2. Xem trạng thái stack trước khi đọc log

Bắt đầu bằng trạng thái tổng thể:

~~~bash
docker compose ps
~~~

Lệnh này liệt kê container trong project, service, trạng thái, cổng được publish và health status nếu có. Có thể xem cả container đã dừng:

~~~bash
docker compose ps --all
~~~

Một số trạng thái thường gặp:

- `Up` hoặc `running`: tiến trình container đang chạy.
- `Exited`: tiến trình chính đã kết thúc; xem exit code và log.
- `Restarting`: container đang lặp lại chu kỳ restart.
- `healthy`: health check báo thành công.
- `unhealthy`: health check thất bại theo ngưỡng đã khai báo.
- `starting`: health check đang trong giai đoạn khởi động.

Container ở trạng thái running chưa chắc ứng dụng đã sẵn sàng. Hãy xem health check, log và kiểm tra kết nối tới dependency. Ngược lại, một health check lỗi cũng không nhất thiết làm Docker tự restart container.

Để xem các service đã được Compose nhận diện:

~~~bash
docker compose config --services
~~~

Lệnh này hữu ích khi cần xác nhận tên service chính xác trước khi chạy các lệnh như `logs`, `exec` hoặc `up`.

## 3. Xem log của toàn bộ project hoặc một service

Xem log của tất cả service:

~~~bash
docker compose logs
~~~

Chỉ xem log của API:

~~~bash
docker compose logs api
~~~

Theo dõi log mới theo thời gian thực:

~~~bash
docker compose logs --follow api
~~~

Có thể dùng dạng rút gọn `-f` cho `--follow`. Dừng theo dõi bằng Ctrl+C; thao tác này kết thúc lệnh theo dõi ở terminal, không dừng container.

Khi stack có nhiều service, nên giới hạn log theo service để giảm nhiễu:

~~~bash
docker compose logs -f api worker
~~~

Lệnh trên theo dõi log của hai service được chỉ định. Nếu cần xem log database trong một khoảng thời gian cụ thể, chọn service và giới hạn số dòng:

~~~bash
docker compose logs --tail=100 db
~~~

## 4. Lọc log theo thời gian và định dạng

Compose hỗ trợ một số tùy chọn hữu ích khi điều tra:

| Tùy chọn | Tác dụng |
|---|---|
| `--tail=100` | Chỉ lấy 100 dòng cuối của mỗi container |
| `--since=10m` | Chỉ lấy log kể từ 10 phút trước |
| `--since=2026-12-01T08:00:00` | Lấy log kể từ thời điểm chỉ định |
| `--until=2026-12-01T08:30:00` | Giới hạn log đến thời điểm chỉ định |
| `--timestamps` | Thêm timestamp vào từng dòng |
| `--no-color` | Bỏ màu ANSI, tiện lưu hoặc xử lý output |
| `--follow` | Tiếp tục theo dõi dòng log mới |

Ví dụ chỉ lấy log API trong 15 phút gần nhất:

~~~bash
docker compose logs --since=15m --tail=200 --timestamps api
~~~

Theo dõi log không màu của API và worker:

~~~bash
docker compose logs --follow --no-color --timestamps api worker
~~~

Nếu log được thu thập bởi hệ thống bên ngoài, timestamp có thể đến từ ứng dụng, Docker logging driver hoặc collector. Cần thống nhất múi giờ và đồng bộ thời gian giữa các host để đối chiếu sự kiện.

## 5. Theo dõi log của một replica cụ thể

Khi service được scale, log theo service có thể gộp output từ nhiều container. Trước tiên liệt kê container:

~~~bash
docker compose ps api
~~~

Để lấy tên container của service:

~~~bash
docker compose ps --all --format json api
~~~

Định dạng JSON có thể dùng trong script, nhưng cấu trúc output phụ thuộc phiên bản Compose. Có thể dùng tên container hiển thị trong `docker compose ps` rồi gọi Docker trực tiếp:

~~~bash
docker logs --since=10m --tail=100 payments-prod-api-2
docker logs --follow payments-prod-api-2
~~~

Tên `payments-prod-api-2` chỉ là ví dụ; hãy dùng tên container thực tế. Lệnh `docker logs` nhắm vào một container cụ thể, trong khi `docker compose logs api` nhắm vào service.

Với phiên bản Compose hỗ trợ tùy chọn `--index`, có thể chọn instance theo thứ tự:

~~~bash
docker compose logs --index 2 api
~~~

Index chỉ có ý nghĩa trong tập container của service tại thời điểm truy vấn. Khi container được tạo lại hoặc scale thay đổi, không nên xem index là định danh bền vững. Để lưu bằng chứng điều tra, ghi lại container ID hoặc tên container cùng thời điểm.

## 6. Hiểu log đến từ đâu và vì sao có thể thiếu log

Lệnh `docker compose logs` đọc log do Docker Engine lưu cho container thông qua logging driver. Nó chủ yếu hiển thị dữ liệu ứng dụng ghi ra stdout và stderr.

Nếu ứng dụng ghi log vào file nội bộ như `/var/log/app.log`, các dòng đó có thể không xuất hiện trong `docker compose logs`. Khi đó cần:

- Cấu hình ứng dụng ghi log ra stdout/stderr theo mô hình container.
- Dùng log agent/collector đọc file nếu có lý do giữ log dạng file.
- Kiểm tra logging driver và giới hạn lưu trữ log của Docker.

Một số logging driver không hỗ trợ truy xuất bằng `docker logs` theo cùng cách. Hành vi phụ thuộc driver và cấu hình daemon. Nếu log không xuất hiện, xác minh ứng dụng thực sự ghi stdout/stderr, logging driver đang dùng và hệ thống thu thập log.

Không nên giả định Docker giữ log vô hạn. Logging driver có thể xoay vòng hoặc gửi log sang backend bên ngoài. Cần cấu hình rotation/retention để tránh đầy disk và bảo đảm có đủ dữ liệu phục vụ điều tra.

## 7. Thực thi lệnh trong container đang chạy bằng exec

`docker compose exec` chạy một tiến trình mới bên trong container đang hoạt động của service:

~~~bash
docker compose exec api sh
~~~

Nếu image có Bash:

~~~bash
docker compose exec api bash
~~~

Lệnh này mở shell trong container API. Thoát shell bằng `exit`; tiến trình chính của container vẫn tiếp tục chạy.

Có thể chạy trực tiếp một lệnh mà không mở shell tương tác:

~~~bash
docker compose exec api printenv APP_ENV
docker compose exec api id
docker compose exec api pwd
~~~

Ví dụ kiểm tra kết nối DNS nội bộ nếu image có công cụ phù hợp:

~~~bash
docker compose exec api getent hosts db
~~~

Tên service `db` cần tồn tại trên network chung. Nếu image không có `getent`, `curl`, `psql` hoặc shell mong muốn, hãy dùng container chẩn đoán riêng cùng network thay vì cài công cụ tùy tiện vào image production.

## 8. Tùy chọn hữu ích của compose exec

| Tùy chọn | Ý nghĩa |
|---|---|
| `-i`, `--interactive` | Giữ stdin mở; mặc định thường bật |
| `-t`, `--tty` | Cấp pseudo-TTY; mặc định bật |
| `-T`, `--no-TTY` | Tắt pseudo-TTY, phù hợp script/CI |
| `-u`, `--user` | Chạy lệnh với UID/GID hoặc user chỉ định |
| `-w`, `--workdir` | Chọn working directory |
| `-e`, `--env` | Bổ sung environment variable cho tiến trình được exec |
| `--index` | Chọn container instance cụ thể khi service có nhiều replica |

Ví dụ chạy lệnh không cấp TTY:

~~~bash
docker compose exec -T api ./bin/check-config
~~~

Điều này phù hợp khi output được pipe hoặc chạy trong CI. Nếu để TTY mặc định trong pipeline, output có thể chứa ký tự điều khiển hoặc lệnh có thể xử lý stdin khác dự kiến.

Chạy lệnh dưới user ứng dụng:

~~~bash
docker compose exec --user 10001:10001 api id
~~~

Chọn thư mục làm việc:

~~~bash
docker compose exec --workdir /app api ls -la
~~~

Chạy lệnh với biến tạm chỉ áp dụng cho tiến trình được exec:

~~~bash
docker compose exec -e LOG_LEVEL=debug api ./bin/diagnose
~~~

Biến được truyền cho lệnh mới, không thay đổi environment của tiến trình chính và không cập nhật cấu hình container lâu dài.

## 9. exec khác run như thế nào?

`exec` và `run` đều thực thi lệnh liên quan đến service nhưng có vòng đời khác nhau:

| Tiêu chí | `docker compose exec` | `docker compose run` |
|---|---|---|
| Đối tượng | Container đang chạy của service | Tạo container one-off mới từ cấu hình service |
| Container mới | Không | Có |
| Dùng cho | Debug, kiểm tra, lệnh quản trị trong instance hiện tại | Migration, import/export, task một lần |
| Kết thúc lệnh | Container service tiếp tục chạy | Container one-off kết thúc; có thể tự xóa với `--rm` |
| Port | Dùng network/port của container hiện tại | Không publish port của service theo mặc định; có thể dùng `--service-ports` |

Ví dụ chạy migration trong container API hiện có:

~~~bash
docker compose exec api ./bin/migrate
~~~

Chạy migration bằng container one-off:

~~~bash
docker compose run --rm --no-deps api ./bin/migrate
~~~

`run` tạo container mới với cấu hình service nhưng thay command bằng lệnh được chỉ định. Tùy chọn `--no-deps` ngăn Compose tự khởi động các dependency của service. Nếu migration cần database, phải bảo đảm database đã sẵn sàng trước đó.

Với `docker compose run`, các port khai báo cho service không được publish ra host theo mặc định. Dùng `--service-ports` nếu thật sự cần publish các port đó:

~~~bash
docker compose run --rm --service-ports api ./bin/dev-server
~~~

Không dùng `run` để thay đổi cấu hình lâu dài của service. Lệnh one-off thích hợp cho tác vụ hữu hạn; triển khai thay đổi service cần dùng quy trình cập nhật service.

## 10. Chọn đúng lệnh cho từng mục đích

| Mục đích | Lệnh phù hợp |
|---|---|
| Theo dõi log API | `docker compose logs -f api` |
| Xem log gần đây của database | `docker compose logs --since=10m --tail=200 db` |
| Mở shell trong API đang chạy | `docker compose exec api sh` |
| Kiểm tra environment của tiến trình mới | `docker compose exec api printenv APP_ENV` |
| Chạy migration một lần | `docker compose run --rm --no-deps api ./bin/migrate` |
| Build lại image của API | `docker compose build api` |
| Pull image mới của API | `docker compose pull api` |
| Cập nhật riêng API | `docker compose up -d --no-deps api` |
| Cập nhật API và build image mới | `docker compose up -d --no-deps --build api` |
| Restart tiến trình API hiện tại | `docker compose restart api` |

Lựa chọn đúng lệnh giúp tránh vô tình tạo container mới khi chỉ muốn xem trạng thái hoặc chạy một lệnh chẩn đoán.

## 11. Cập nhật một service trong stack

Giả sử project có các service:

~~~yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "8080:80"
    depends_on:
      - api

  api:
    image: registry.example.com/team/payments-api:1.4.0
    environment:
      APP_ENV: production
    depends_on:
      - db

  worker:
    image: registry.example.com/team/payments-worker:1.4.0
    depends_on:
      - db

  db:
    image: postgres:16
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
~~~

Nếu chỉ cần cập nhật API, không nhất thiết phải recreate proxy, worker và database. Compose hỗ trợ giới hạn service mục tiêu trong lệnh `up`.

### 11.1. Build lại image của service

Khi source code hoặc Dockerfile của API thay đổi:

~~~bash
docker compose build api
docker compose up -d --no-deps api
~~~

Lệnh đầu build image cho service API. Lệnh sau áp dụng image mới bằng cách tạo lại container API nếu cần. `--no-deps` ngăn Compose khởi động hoặc cập nhật các dependency được khai báo của API trong thao tác này.

Có thể gộp thành:

~~~bash
docker compose up -d --no-deps --build api
~~~

Đây là cách tiện trong môi trường phát triển hoặc khi pipeline cần build tại host triển khai. Với production, nhiều nhóm build và kiểm tra image trong CI, push lên registry rồi triển khai theo digest để artifact được xác định rõ ràng.

### 11.2. Pull image mới từ registry

Nếu image đã được build và push ở CI:

~~~bash
docker compose pull api
docker compose up -d --no-deps api
~~~

Lệnh pull tải image được khai báo cho API. Lệnh up tạo lại container để dùng image mới. Nếu dùng tag mutable như `latest`, hãy ghi nhận digest thực tế để truy vết. Với release có kiểm soát, ưu tiên tham chiếu image bất biến bằng digest.

Ví dụ khai báo image theo digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/payments-api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Thay chuỗi minh họa bằng digest do registry cung cấp. Không tự tạo digest hoặc chỉ dựa vào tag để chứng minh artifact không thay đổi.

### 11.3. Cập nhật cấu hình runtime của một service

Nếu thay environment, mount, healthcheck hoặc cấu hình service trong Compose file, chạy:

~~~bash
docker compose up -d --no-deps api
~~~

Compose so sánh cấu hình hiện tại với container đã tạo và recreate API khi cần để áp dụng thay đổi. Lệnh `docker compose restart api` chỉ restart container hiện có, không áp dụng environment hoặc mount definition mới từ file Compose.

Nếu thay đổi chỉ là nội dung file được mount và ứng dụng có thể reload, có thể không cần recreate. Tuy nhiên, phải kiểm tra semantics của mount và cơ chế reload của ứng dụng.

## 12. Vai trò và giới hạn của --no-deps

Tùy chọn `--no-deps` yêu cầu Compose không tự khởi động các service phụ thuộc khi chạy thao tác với service mục tiêu. Nó hữu ích khi:

- Database và dependency đang chạy ổn định.
- Chỉ muốn triển khai API.
- Muốn tránh Compose thay đổi các service khác trong stack.
- Quy trình vận hành đã có bước xác nhận dependency sẵn sàng.

Ví dụ:

~~~bash
docker compose up -d --no-deps api
~~~

Tùy chọn này không bảo đảm dependency thực sự khỏe. Nó cũng không ngăn ứng dụng API cần kết nối tới dependency trong lúc khởi động. Trước khi dùng, kiểm tra:

- Dependency đã tồn tại và đang chạy.
- Health check hoặc phép thử kết nối báo sẵn sàng.
- Thay đổi API tương thích với phiên bản database/schema hiện tại.
- Không cần cập nhật đồng thời network, secret hoặc volume của dependency.

Nếu thay đổi yêu cầu migration database, hãy lập kế hoạch migration riêng. Không giả định `--no-deps` sẽ tự chạy migration hoặc bảo đảm tương thích schema.

## 13. Cập nhật service có nhiều replica

Nếu service đã scale:

~~~bash
docker compose up -d --scale api=3
~~~

Khi cập nhật image hoặc cấu hình, Compose có thể recreate các container thuộc service theo trạng thái mong muốn. Tuy nhiên, Compose trên một Engine không cung cấp control plane cluster hoặc cam kết rolling update/high availability như một orchestrator đa node.

Trước khi cập nhật service nhiều replica:

- Xác nhận ứng dụng stateless hoặc trạng thái được lưu ở backend dùng chung.
- Có reverse proxy/load balancer phù hợp để phân phối request.
- Health check phản ánh khả năng phục vụ thật.
- Có đủ tài nguyên host để tạo container thay thế.
- Kiểm tra connection draining, session và thời gian shutdown.
- Xác định hành vi khi một hoặc nhiều replica cùng bị recreate.

Không đặt cùng một host port cố định trên nhiều replica. Thường chỉ proxy publish port ra host; API nội bộ giao tiếp qua network Compose.

## 14. Kiểm chứng sau khi cập nhật

Không kết luận triển khai thành công chỉ vì lệnh `up` trả về exit code 0. Kiểm tra trạng thái và log:

~~~bash
docker compose ps api
docker compose logs --since=5m --tail=200 api
~~~

Kiểm tra image và thời điểm tạo container:

~~~bash
docker compose ps --format json api
docker inspect --format '{{.Image}} {{.Created}} {{.State.Status}}' payments-prod-api-1
~~~

Thay tên container bằng giá trị thực tế. Xác nhận container đang dùng image mong muốn và trạng thái phù hợp.

Kiểm tra health:

~~~bash
docker inspect --format '{{json .State.Health}}' payments-prod-api-1
~~~

Nếu image không khai báo healthcheck, trường health có thể không tồn tại. Khi đó cần dùng endpoint hoặc smoke test riêng.

Kiểm tra ứng dụng qua endpoint mà proxy công bố:

~~~bash
curl --fail --show-error http://localhost:8080/health
~~~

Đường dẫn và cổng là ví dụ; thay bằng endpoint thật. Ngoài health endpoint, nên chạy một smoke test đại diện cho luồng nghiệp vụ quan trọng và xác nhận API giao tiếp được với database, cache hoặc broker.

Các điểm cần xác nhận:

1. Container mới dùng đúng image/version/digest.
2. Environment, mount và secret reference đã được áp dụng.
3. Health check báo healthy hoặc ứng dụng sẵn sàng theo tiêu chí đã định.
4. Log không có lỗi khởi động, migration hoặc xác thực.
5. Request mới đi qua được proxy tới API.
6. Dependency và service không mục tiêu vẫn hoạt động.
7. Không có restart loop hoặc lỗi tăng bất thường.

## 15. Rollback một service

Nếu image mới gây lỗi, có thể quay lại image version/digest trước đó trong Compose file rồi chạy lại `up` cho service mục tiêu:

~~~bash
docker compose up -d --no-deps api
~~~

Quy trình rollback nên có:

1. Lưu lại image digest và cấu hình của bản đang lỗi.
2. Xác định image version/digest trước đó đã được kiểm chứng.
3. Cập nhật tham chiếu image trong cấu hình triển khai.
4. Recreate riêng service API.
5. Kiểm tra health, log và smoke test.
6. Xác nhận dependency và schema vẫn tương thích với bản cũ.

Nếu phiên bản mới đã chạy migration làm thay đổi schema không tương thích ngược, chỉ rollback image có thể không đủ. Cần có kế hoạch phục hồi dữ liệu hoặc migration tương thích ngược. Không xóa volume database để xử lý lỗi ứng dụng.

## 16. Thực thi lệnh quản trị và migration an toàn

Lệnh trong container có thể thay đổi dữ liệu hoặc trạng thái hệ thống. Trước khi chạy:

- Xác nhận đúng project và service.
- Xác nhận đang ở môi trường development, staging hay production.
- Xem lệnh có tác động lên database, queue, file hoặc secret không.
- Ưu tiên lệnh read-only khi chỉ điều tra.
- Dùng one-off container cho tác vụ hữu hạn khi phù hợp.
- Ghi nhận kết quả và exit code.

Ví dụ chạy migration một lần:

~~~bash
docker compose run --rm --no-deps api ./bin/migrate
~~~

Nếu migration cần database, kiểm tra database đã sẵn sàng trước khi chạy. Nếu migration phải chạy đúng một lần trong mỗi release, tích hợp nó vào pipeline có kiểm soát và tránh để nhiều replica API cùng tự chạy migration đồng thời nếu công cụ migration không hỗ trợ coordination.

Ví dụ chạy truy vấn kiểm tra read-only:

~~~bash
docker compose exec -T db psql -U app -d payments -c 'SELECT now();'
~~~

Lệnh trên giả định image database có `psql` và credential được cấp qua cơ chế phù hợp. Không đưa password trực tiếp vào command line nếu có thể tránh.

## 17. Troubleshooting khi log hoặc exec không hoạt động như mong đợi

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `docker compose logs api` không có output | Ứng dụng ghi log vào file hoặc container đã dùng logging driver khác | Kiểm tra stdout/stderr và logging driver |
| Không tìm thấy service | Sai service name hoặc sai Compose project/file | `docker compose config --services`, kiểm tra `-f` và `-p` |
| `exec` báo container không chạy | Container đã exited hoặc service chưa tạo | `docker compose ps --all`, xem log và exit code |
| Không mở được Bash | Image tối giản không cài Bash | Dùng `sh` nếu có hoặc chạy container chẩn đoán |
| Script CI bị treo hoặc lỗi TTY | Pseudo-TTY được bật trong môi trường không tương tác | Dùng `docker compose exec -T` |
| Lệnh exec chạy nhưng ứng dụng chính không nhận biến mới | `-e` chỉ áp dụng cho tiến trình exec | Cập nhật cấu hình service và recreate |
| `up` cập nhật cả dependency ngoài dự kiến | Không dùng `--no-deps` hoặc cấu hình dependency thay đổi | Kiểm tra kế hoạch và chỉ định service mục tiêu |
| API mới chạy nhưng request lỗi | Dependency chưa sẵn sàng, schema không tương thích hoặc config sai | Kiểm tra health, log, smoke test và dependency |
| Không thấy container replica mong muốn | Scale hoặc project name không đúng | `docker compose ps`, `docker compose up --scale` |
| Rollback image nhưng vẫn lỗi | Schema hoặc dữ liệu đã thay đổi | Kiểm tra migration và tương thích ngược |

Khi cần so sánh log nhiều service, thêm timestamp và dùng cùng một khoảng thời gian:

~~~bash
docker compose logs --since=20m --timestamps api db worker
~~~

Điều này giúp đối chiếu thứ tự sự kiện giữa API, database và worker. Cần bảo vệ output vì log có thể chứa token, email, dữ liệu cá nhân hoặc thông tin nhạy cảm khác.

## 18. Quy trình vận hành một service trong stack

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. Xác nhận đúng project, file Compose và tên service.
2. Xem trạng thái stack bằng `docker compose ps`.
3. Đọc log gần đây của service và dependency liên quan.
4. Dùng `exec` để kiểm tra môi trường hoặc trạng thái tiến trình nếu container đang chạy.
5. Dùng `run --rm` cho tác vụ một lần cần container riêng.
6. Xác định loại thay đổi: source/image, environment, mount, secret hay command.
7. Build hoặc pull image mới nếu cần.
8. Cập nhật riêng service bằng `up -d --no-deps <service>` khi dependency không cần thay đổi.
9. Kiểm tra container, image, health, log và smoke test.
10. Rollback service nếu kết quả không đạt, đồng thời kiểm tra tương thích dữ liệu.

Ví dụ chuỗi lệnh cập nhật API từ image registry:

~~~bash
docker compose ps
docker compose logs --since=10m --tail=100 api
docker compose pull api
docker compose up -d --no-deps api
docker compose ps api
docker compose logs --since=5m --tail=200 api
~~~

Đây là chuỗi lệnh minh họa. Trong production, cần thực hiện theo release process, xác minh image digest, backup/migration khi cần và theo dõi sau triển khai.

## 19. Ghi nhớ

- `docker compose logs` đọc log theo project hoặc service; thêm `--since`, `--tail`, `--timestamps` và `--follow` để điều tra.
- Log Compose chủ yếu đến từ stdout/stderr và phụ thuộc logging driver.
- Service có thể có nhiều container; xác định replica cụ thể khi cần điều tra sâu.
- `docker compose exec` chạy lệnh trong container service đang chạy.
- `docker compose run --rm` tạo container one-off cho migration hoặc tác vụ hữu hạn.
- Dùng `-T` khi chạy exec trong script/CI không có TTY.
- `docker compose restart` không áp dụng environment hoặc mount definition mới.
- Dùng `build` hoặc `pull`, sau đó `up -d --no-deps <service>` để cập nhật riêng service khi dependency không cần thay đổi.
- `--no-deps` không kiểm tra dependency có khỏe hay không; phải xác minh trước khi cập nhật.
- Kiểm chứng bằng trạng thái, image, health, log và smoke test; không chỉ dựa vào exit code của lệnh triển khai.
- Compose trên một Engine không bảo đảm rolling update hoặc failover đa node.
- Rollback cần xét cả image, cấu hình và khả năng tương thích schema/dữ liệu.

Khi kết hợp log, exec và cập nhật service theo đúng phạm vi, người vận hành có thể điều tra lỗi nhanh hơn, chạy tác vụ quản trị có kiểm soát và triển khai thay đổi tập trung vào một thành phần của stack. Compose hỗ trợ thao tác đó trên Engine hiện tại; khả năng rollout và phục hồi đa node vẫn phụ thuộc nền tảng điều phối rộng hơn.
