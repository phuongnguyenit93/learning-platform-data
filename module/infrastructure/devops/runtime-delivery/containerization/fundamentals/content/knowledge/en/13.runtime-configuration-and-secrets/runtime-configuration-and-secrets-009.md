# Thay hoặc xoay vòng secret và xác định khi nào cần tạo lại container

Secret như database password, API token, private key và chứng chỉ có thể hết hạn, bị lộ hoặc cần thay theo chính sách bảo mật. Khi thay secret, việc cập nhật file nguồn chưa chắc làm ứng dụng trong container sử dụng giá trị mới. Kết quả phụ thuộc cách secret được đưa vào container, ứng dụng đọc secret lúc nào và nền tảng có hỗ trợ cập nhật trực tiếp hay không.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu image, runtime, cấu hình và vòng đời container. Bài học này giải thích cách thay secret an toàn, phân biệt restart với recreate, xác định khi nào ứng dụng có thể reload mà không cần tạo container mới và cách kiểm chứng quá trình rotation.

## 1. Phân biệt secret, cấu hình và image

Image chứa ứng dụng cùng runtime và dependency. Khi tạo container, Docker gắn cấu hình runtime như environment variables, mount, network và user vào cấu hình của container. Secret là dữ liệu nhạy cảm được cung cấp cho ứng dụng theo một trong các cơ chế:

- Environment variable.
- File được bind mount hoặc volume mount.
- Docker secret trong Swarm.
- Secret manager hoặc nền tảng bên ngoài cấp file/credential động.

Secret không nên được đóng gói trong image hoặc ghi vào Dockerfile. Một image có thể được dùng ở nhiều môi trường; mỗi môi trường cấp secret riêng lúc triển khai.

| Cách cấp secret | Ứng dụng đọc ở đâu | Khi đổi giá trị cần làm gì? |
|---|---|---|
| Environment variable lúc tạo container | Environment của tiến trình | Tạo container mới để nhận giá trị mới; restart container cũ vẫn giữ environment cũ |
| File qua bind mount | Đường dẫn file trong container | Tùy cách mount và ứng dụng đọc lại; có thể cần reload, restart hoặc recreate |
| File qua Docker Compose secret (file source) | Thường dưới `/run/secrets/<name>` | Cập nhật file nguồn rồi recreate container để chắc chắn container mới nhận mount/nội dung mới |
| Docker Swarm secret | File trong `/run/secrets/` | Tạo secret object mới và cập nhật service; Swarm thay task/container |
| Secret agent/volume driver | Đường dẫn do agent/driver cung cấp | Theo cơ chế refresh và reload của nền tảng; xác minh file mới đã tới container |

Điểm quan trọng là **thay nguồn secret**, **đưa secret mới vào container** và **làm ứng dụng sử dụng secret mới** là ba bước riêng. Cần xác nhận cả ba bước.

## 2. Restart và recreate khác nhau thế nào?

Restart dừng rồi khởi động lại cùng một container. Recreate xóa hoặc thay container cũ và tạo container mới từ image cùng cấu hình hiện tại.

~~~mermaid
flowchart TD
    A[Thay secret ở nguồn] --> B{Cơ chế cấp secret}
    B -->|Environment variable| C[Container config vẫn giữ giá trị cũ]
    C --> D[Recreate container]
    B -->|File mount có cập nhật| E[Kiểm tra file trong container]
    E --> F{Ứng dụng tự reload được?}
    F -->|Có| G[Trigger reload và xác minh]
    F -->|Không| H[Restart hoặc recreate theo mount/config]
    B -->|Swarm secret| I[Tạo secret object mới]
    I --> J[Update service]
    J --> K[Swarm thay task/container]
~~~

### 2.1. Restart

~~~bash
docker restart payments-api
~~~

Lệnh này khởi động lại container đã tồn tại. Nó giữ nguyên cấu hình đã được ghi nhận khi container được tạo, bao gồm environment variables, command, image reference và mount definition. Nếu container được tạo với `DB_PASSWORD=old-value`, sửa file `env_file` trên host rồi chạy `docker restart` không làm Docker đọc lại file đó.

Restart có thể hữu ích khi:

- Ứng dụng đọc secret từ file đã được cập nhật qua một mount có thể nhìn thấy nội dung mới.
- Ứng dụng chỉ đọc cấu hình khi khởi động và cần khởi động lại để nạp file mới.
- Cần khởi động lại tiến trình sau khi thay đổi trạng thái phụ thuộc.

Tuy nhiên, restart không thay đổi cấu hình environment hoặc mount đã lưu trong container.

### 2.2. Recreate

Tạo container mới khiến Docker áp dụng cấu hình runtime mới. Với Docker CLI, có thể dừng và xóa container cũ rồi tạo lại từ lệnh hoặc script triển khai đã cập nhật:

~~~bash
docker stop payments-api
docker rm payments-api
docker run -d --name payments-api \
  --env-file ./config/production.env \
  --mount type=bind,src=/opt/payments/secrets,dst=/run/secrets,readonly \
  registry.example.com/team/payments-api:2.4.0
~~~

Ví dụ này minh họa cách tạo lại container; cần giữ nguyên các tùy chọn network, port, volume, resource limit, restart policy và user mà workload thực tế yêu cầu. Nếu container cũ đang mount named volume, xóa container không tự xóa named volume. Không dùng `docker rm -v` khi chưa xác nhận dữ liệu volume có thể bị xóa.

Với Compose, lệnh thường dùng là:

~~~bash
docker compose up -d --force-recreate payments-api
~~~

Compose tạo lại container của service theo cấu hình hiện tại. Nếu chỉ chạy `docker compose restart payments-api`, container được restart nhưng các environment variables được resolve từ lần tạo trước không tự cập nhật.

## 3. Environment variable không tự thay đổi trong container đang chạy

Environment variable được truyền cho tiến trình khi container được tạo. Ví dụ:

~~~bash
docker run -d --name api \
  -e DB_USER=payments \
  -e DB_PASSWORD=old-value \
  example/api:1.0
~~~

Nếu thay `DB_PASSWORD` trong file cấu hình hoặc terminal bên ngoài, tiến trình đang chạy không tự nhận giá trị mới. Lệnh `docker exec api sh` mở một tiến trình con; export biến trong shell đó cũng không thay đổi environment của PID 1 hoặc tiến trình ứng dụng đang chạy.

Docker không cung cấp lệnh `docker update` để thay environment variables của container hiện có. Cần tạo container mới với giá trị mới:

~~~bash
docker stop api
docker rm api
docker run -d --name api \
  --env-file ./config/api.env \
  example/api:1.0
~~~

Nếu dùng Compose:

~~~bash
docker compose --env-file ./config/production.env up -d --force-recreate api
~~~

Lưu ý: `--env-file` của lệnh Compose cung cấp biến cho quá trình interpolation trong file Compose; `env_file:` ở cấp service hoặc `environment:` quyết định environment được đưa vào container. Dù dùng cách nào, khi cần áp dụng giá trị environment mới cho container đã tồn tại, phải recreate container.

Environment variables có thể xuất hiện trong `docker inspect` và các công cụ quản trị có quyền đọc cấu hình container. Vì vậy, với secret nhạy cảm, file mount hoặc secret manager thường phù hợp hơn. Không đưa secret thật vào lệnh shell có thể lưu trong history hoặc log CI.

## 4. Thay secret được mount dưới dạng file

Ứng dụng có thể đọc password từ file thay vì environment variable. Ví dụ ứng dụng dùng biến không nhạy cảm để chỉ đường dẫn:

~~~text
DB_PASSWORD_FILE=/run/secrets/db_password
~~~

Tiến trình mở file `/run/secrets/db_password` để đọc credential. Cách này giúp secret không xuất hiện trực tiếp trong environment của ứng dụng, dù vẫn phải bảo vệ quyền truy cập file, Docker host và công cụ quản trị.

### 4.1. Bind mount một thư mục secret

Có thể mount thư mục trên host vào container ở chế độ read-only:

~~~bash
docker run -d --name api \
  --mount type=bind,src=/opt/payments/secrets,dst=/run/secrets,readonly \
  -e DB_PASSWORD_FILE=/run/secrets/db_password \
  example/api:1.0
~~~

Host có file:

~~~text
/opt/payments/secrets/
└── db_password
~~~

Khi ứng dụng mở `/run/secrets/db_password`, nó đọc nội dung được mount từ host. Read-only ở đây ngăn container ghi qua mount; nó không ngăn quản trị viên hoặc hệ thống quản lý secret cập nhật file nguồn trên host.

### 4.2. Cập nhật file và yêu cầu ứng dụng đọc lại

Nếu ứng dụng chỉ đọc password lúc khởi động, thay file trên host chưa đủ. Cần trigger cơ chế reload mà ứng dụng hỗ trợ hoặc restart/recreate container để ứng dụng mở file lại.

Nếu ứng dụng giữ file descriptor đang mở, descriptor đó có thể tiếp tục tham chiếu nội dung cũ sau khi file trên host được thay thế. Nếu ứng dụng cache credential trong bộ nhớ, file mới cũng không tự cập nhật cache đó. Hãy xác minh hành vi reload của ứng dụng thay vì chỉ kiểm tra file đã đổi.

### 4.3. Cẩn trọng khi mount một file đơn lẻ

Bind mount trực tiếp một file trên host vào một file trong container có thể tiếp tục tham chiếu inode cũ nếu công cụ rotation thay file bằng thao tác atomic rename. Khi đó, đường dẫn trên host trỏ đến file mới nhưng mount đang tồn tại có thể vẫn thấy file cũ.

Một cách triển khai dễ kiểm soát hơn là mount cả thư mục secret và thay file bên trong thư mục đó. Ứng dụng cần mở lại đường dẫn sau khi file được thay. Nếu ứng dụng hỗ trợ reload, gửi tín hiệu hoặc gọi endpoint reload sau khi xác nhận file mới đã xuất hiện.

Ví dụ thay file bằng file tạm rồi rename trên cùng filesystem của host:

~~~bash
install -m 0400 /secure/input/db_password.new /opt/payments/secrets/.db_password.next
mv -f /opt/payments/secrets/.db_password.next /opt/payments/secrets/db_password
~~~

Lệnh trên chỉ minh họa cập nhật file nguồn trong thư mục đã mount; cần kiểm tra owner, group, ACL, filesystem và chính sách secret của môi trường. Không ghi secret ra terminal hoặc hiển thị nội dung file. Nếu ứng dụng không thể reload hoặc không đọc được file mới, recreate container là phương án rõ ràng hơn.

## 5. Docker Compose secrets và recreate container

Compose có thể khai báo secret từ file nguồn:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong container, ứng dụng đọc secret tại `/run/secrets/db_password`. Với Compose chạy không dùng Swarm, file-backed secret được triển khai dựa trên cơ chế mount của nền tảng; các tùy chọn owner/mode có thể có giới hạn tùy cách triển khai và hệ điều hành.

Khi thay file nguồn, để bảo đảm container được tạo lại theo trạng thái hiện tại:

~~~bash
docker compose up -d --force-recreate api
~~~

Sau khi recreate, xác nhận:

- Container mới đã được tạo và đang chạy.
- Secret file tồn tại tại đúng đường dẫn.
- Quyền file cho phép user ứng dụng đọc.
- Ứng dụng đã nạp credential mới và kết nối được tới dependency.
- Log không chứa nội dung secret.

Không dùng `docker compose restart` như một cách cập nhật environment hoặc mount definition. Restart chỉ khởi động lại container hiện tại.

Compose file-backed secret không giống hoàn toàn Docker Swarm secret. Không giả định rằng file nguồn của Compose có các thuộc tính bất biến, phân phối và quản lý vòng đời giống secret object của Swarm.

## 6. Xoay vòng Docker Swarm secret

Docker Swarm secret là đối tượng bất biến sau khi tạo. Không sửa nội dung một secret đã tồn tại; khi cần đổi giá trị, tạo secret mới với tên/version mới rồi cập nhật service sử dụng secret đó.

Tạo secret phiên bản mới:

~~~bash
docker secret create db_password_v2 ./secure/db_password_v2.txt
~~~

Kiểm tra metadata secret:

~~~bash
docker secret ls
docker secret inspect db_password_v2
~~~

Các lệnh inspect hiển thị metadata, không phải nội dung secret. Bảo vệ quyền truy cập Docker manager và file đầu vào; không in secret ra log.

Cập nhật service để dùng secret mới nhưng giữ đường dẫn mà ứng dụng đang đọc:

~~~bash
docker service update \
  --secret-rm db_password_v1 \
  --secret-add source=db_password_v2,target=db_password \
  --update-parallelism 1 \
  --update-delay 10s \
  payments_api
~~~

Ứng dụng tiếp tục đọc tại `/run/secrets/db_password`, nhưng task mới nhận nội dung từ secret object `db_password_v2`. Service update thay các task theo chính sách cập nhật; container mới được tạo để áp dụng secret reference mới.

Kiểm tra trạng thái rollout:

~~~bash
docker service ps payments_api
docker service inspect payments_api
~~~

Chỉ xóa secret cũ sau khi không còn service nào tham chiếu và đã xác nhận không cần rollback:

~~~bash
docker secret rm db_password_v1
~~~

Nếu service vẫn tham chiếu secret cũ, Swarm sẽ từ chối xóa. Giữ secret cũ trong thời gian chuyển đổi có thể hỗ trợ rollback, nhưng credential cũ ở hệ thống đích cũng phải còn hiệu lực trong khoảng thời gian đó.

## 7. Rotation an toàn với thời gian gián đoạn thấp

Không nên thu hồi credential cũ trước khi tất cả consumer đã chuyển sang credential mới. Nếu database chỉ cho phép một password tại một thời điểm, việc đổi password có thể làm những container chưa recreate mất kết nối.

Quy trình an toàn thường có giai đoạn overlap:

~~~mermaid
flowchart TD
    A[Kiểm kê consumer đang dùng secret cũ] --> B[Tạo credential mới trong hệ thống đích]
    B --> C[Phát hành secret version mới]
    C --> D[Deploy/recreate từng consumer]
    D --> E[Kiểm tra kết nối bằng credential mới]
    E --> F{Tất cả consumer đã chuyển?}
    F -->|Chưa| D
    F -->|Rồi| G[Thu hồi credential cũ]
    G --> H[Loại bỏ secret object/file cũ]
    H --> I[Ghi nhận và đóng rotation]
~~~

Các bước thực hiện:

1. Kiểm kê tất cả workload sử dụng credential: API, worker, cron job, migration job, công cụ vận hành và tác vụ backup.
2. Tạo credential mới ở database hoặc dịch vụ đích. Nếu hệ thống hỗ trợ hai credential cùng tồn tại, giữ credential cũ còn hiệu lực trong thời gian chuyển đổi.
3. Lưu credential mới vào secret manager hoặc file nguồn được bảo vệ.
4. Tạo secret object/version mới nếu nền tảng yêu cầu.
5. Cập nhật workload theo từng nhóm hoặc rolling update để giới hạn số instance bị thay cùng lúc.
6. Xác minh ứng dụng mới kết nối thành công và không còn dùng credential cũ.
7. Theo dõi lỗi xác thực, connection pool, retry và health check.
8. Thu hồi credential cũ sau khi mọi consumer đã chuyển.
9. Xóa secret cũ khỏi nền tảng sau khi hết nhu cầu rollback và hoàn tất lưu vết.

Nếu hệ thống đích không hỗ trợ hai credential đồng thời, cần một kế hoạch phối hợp chặt hơn: dừng hoặc drain workload, đổi credential, cập nhật secret và recreate/restart đúng thứ tự. Có thể cần maintenance window để tránh các consumer dùng giá trị cũ trong lúc dịch vụ đã đổi password.

## 8. Khi nào cần reload, restart hoặc recreate?

Quyết định phụ thuộc nguồn cấu hình và khả năng reload của ứng dụng:

| Thay đổi | Restart/reload có đủ không? | Recreate có cần không? |
|---|---|---|
| Environment variable truyền lúc tạo container | Restart không đọc lại giá trị mới | Có, cần container mới |
| File `env_file` trên host thay đổi | Restart không đọc lại file để cập nhật environment | Có, cần container mới |
| Image hoặc command/entrypoint thay đổi | Restart vẫn dùng image và command của container cũ | Có, cần container mới |
| Mount definition hoặc secret reference thay đổi | Restart không thay cấu hình mount | Có, cần container mới |
| Nội dung file trong mounted directory thay đổi, app hỗ trợ reload | Có thể chỉ cần reload | Không nhất thiết |
| Nội dung file đổi nhưng app chỉ đọc lúc startup | Restart tiến trình/container để đọc lại có thể đủ nếu mount đã thấy file mới | Recreate nếu cần thay mount/config hoặc muốn chắc chắn dùng container config mới |
| Swarm secret object mới được gắn vào service | Service update thay task để áp dụng secret mới | Task/container mới được tạo bởi Swarm |
| Credential được agent refresh và app tự reload | Có thể không cần restart nếu cơ chế được hỗ trợ và kiểm chứng | Không nhất thiết |

Một nguyên tắc thực tế:

- **Reload** khi ứng dụng có cơ chế chính thức để đọc lại cấu hình/credential từ nguồn mới và xác nhận được trạng thái sau reload.
- **Restart** khi cấu hình file đã có thể đọc từ container hiện tại nhưng tiến trình chỉ nạp lúc khởi động.
- **Recreate** khi cần thay environment variables, image, command, mount definition, secret reference hoặc các thuộc tính cấu hình chỉ được chốt lúc tạo container.

Nếu không chắc file mount có được cập nhật đúng hay không, hãy xác minh file trong container và thử trên môi trường staging. Recreate giúp áp dụng lại mount và cấu hình container, nhưng vẫn cần kiểm tra ứng dụng đã dùng credential mới.

## 9. Rolling recreate để hạn chế downtime

Một container đơn lẻ nếu bị recreate có thể tạo khoảng gián đoạn giữa lúc container cũ dừng và container mới sẵn sàng. Với service có nhiều replica, có thể thay từng nhóm:

- Đặt health check/readiness phù hợp để chỉ nhận traffic khi ứng dụng đã kết nối dependency.
- Khởi tạo container mới với secret mới trước khi loại bỏ instance cũ nếu kiến trúc cho phép.
- Dùng rolling update của Swarm hoặc nền tảng điều phối.
- Giới hạn update parallelism và theo dõi lỗi trong thời gian monitor.
- Chỉ thu hồi credential cũ sau khi toàn bộ instance đã chuyển.

Ví dụ cấu hình update của Swarm có thể đặt trong service:

~~~bash
docker service update \
  --update-parallelism 1 \
  --update-delay 15s \
  --update-failure-action rollback \
  payments_api
~~~

Đây là ví dụ tùy chọn rollout; service phải có đủ replica, health check và tài nguyên để duy trì khả năng phục vụ trong khi cập nhật. Nếu chỉ có một replica, update vẫn có thể gây gián đoạn tùy cấu hình và trạng thái ứng dụng.

Với Docker Compose trên một host, `--force-recreate` thay container service theo cấu hình Compose nhưng không tự cung cấp rolling update như một orchestrator. Có thể cần scale nhiều replica, reverse proxy/load balancer và quy trình triển khai riêng; không giả định recreate đơn lẻ là zero-downtime.

## 10. Kiểm chứng ứng dụng đã sử dụng secret mới

Không in secret để so sánh. Hãy kiểm tra bằng dấu hiệu vận hành:

- Ứng dụng xác thực thành công với database/API.
- Kết nối mới được tạo sau thời điểm rotation.
- Không còn lỗi authentication như HTTP 401/403 hoặc lỗi xác thực database.
- Health/readiness và smoke test thành công.
- Secret version hoặc reference được ghi nhận trong release metadata, không ghi giá trị secret.
- Các worker nền, cron job và tiến trình phụ cũng đã chuyển.
- Hệ thống đích ghi nhận credential mới được sử dụng nếu có audit log phù hợp.

Kiểm tra container mới:

~~~bash
docker inspect --format '{{.Id}} {{.Created}} {{.Image}}' payments-api
docker inspect --format '{{json .Mounts}}' payments-api
docker logs --since 10m payments-api
~~~

Các lệnh trên cho biết container identity, thời điểm tạo và mount. Log cần được kiểm tra theo chính sách che dữ liệu nhạy cảm. Không xuất toàn bộ `docker inspect` nếu cấu hình có environment chứa secret.

Với Swarm, kiểm tra task:

~~~bash
docker service ps payments_api
docker service logs --since 10m payments_api
~~~

Nếu ứng dụng hỗ trợ endpoint kiểm tra trạng thái cấu hình, chỉ trả về tên/version secret hoặc trạng thái đã nạp, tuyệt đối không trả về nội dung credential.

## 11. Rollback khi secret mới không hoạt động

Rollback phải xét cả secret ở container và credential ở hệ thống đích:

1. Dừng rollout nếu có lỗi xác thực hoặc health check.
2. Giữ credential cũ còn hiệu lực trong giai đoạn kiểm chứng nếu chính sách cho phép.
3. Chuyển workload về secret version cũ hoặc credential dự phòng.
4. Recreate/redeploy workload để mọi instance dùng cùng version đã chọn.
5. Xác minh kết nối và theo dõi lỗi.
6. Phân tích nguyên nhân: sai nội dung, sai quyền file, sai đường dẫn, cache, thứ tự rotation hay credential bị thu hồi sớm.

Với Swarm, có thể cập nhật service quay lại secret cũ nếu secret object cũ vẫn tồn tại:

~~~bash
docker service update \
  --secret-rm db_password_v2 \
  --secret-add source=db_password_v1,target=db_password \
  payments_api
~~~

Nếu credential cũ đã bị thu hồi ở database, việc mount lại secret cũ không khôi phục kết nối. Vì vậy, chỉ thu hồi credential cũ sau khi đã hoàn tất rollout và xác minh tất cả consumer.

Rollback không có nghĩa giữ secret đã bị lộ hoạt động vô thời hạn. Nếu rotation được thực hiện do nghi ngờ compromise, cần ưu tiên thu hồi credential bị lộ và có kế hoạch khôi phục bằng credential mới đã được kiểm tra.

## 12. Bảo vệ secret trong suốt quá trình rotation

- Không commit secret thật vào Git hoặc file cấu hình chung.
- Không truyền secret qua command-line argument nếu có thể tránh, vì có thể lộ trong shell history, process listing hoặc log CI.
- Không in secret bằng `cat`, `echo`, debug log hoặc output của pipeline.
- Giới hạn quyền đọc file và quyền quản trị Docker/Swarm.
- Dùng đường dẫn mount read-only cho ứng dụng chỉ cần đọc.
- Cấp mỗi workload đúng secret nó cần, tránh chia sẻ một credential rộng cho nhiều service.
- Ghi nhận version, thời điểm tạo, consumer và trạng thái rotation thay vì ghi nội dung.
- Xóa file tạm và bản sao secret theo quy trình an toàn sau khi hoàn tất.
- Đảm bảo backup, snapshot và log không vô tình giữ credential cũ lâu hơn chính sách.

Environment variables thuận tiện nhưng có thể được đọc qua metadata container bởi người có quyền Docker. File mount cũng không tự an toàn nếu host path, backup hoặc quyền filesystem bị lộ. Bảo mật secret cần kiểm soát cả nguồn, đường truyền, quyền truy cập, tiến trình sử dụng và vòng đời thu hồi.

## 13. Thực hành: thay secret file và recreate bằng Compose

Giả sử service Compose khai báo secret từ file:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Quy trình thử nghiệm:

1. Dùng credential thử nghiệm để tạo file `./secrets/db_password.txt` với quyền truy cập hạn chế.
2. Chạy `docker compose up -d api`.
3. Xác nhận ứng dụng khởi động và kết nối thành công.
4. Cấp credential thử nghiệm phiên bản mới ở database hoặc dịch vụ giả lập.
5. Cập nhật file nguồn bằng kênh bảo mật, không in nội dung.
6. Chạy `docker compose up -d --force-recreate api`.
7. Xác nhận container có thời điểm tạo mới, secret file đọc được và ứng dụng kết nối bằng credential mới.
8. Chỉ sau khi test thành công mới thu hồi credential cũ.

Có thể xem thời điểm tạo container:

~~~bash
docker inspect --format '{{.Created}}' "$(docker compose ps -q api)"
~~~

Nếu ứng dụng có thể reload file an toàn, thử quy trình reload riêng ở môi trường thử nghiệm và so sánh với recreate. Ghi rõ ứng dụng mở lại file như thế nào, cần tín hiệu nào và cách xác minh credential mới được sử dụng.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Đã sửa env file nhưng ứng dụng vẫn dùng password cũ | Container giữ environment từ lần tạo trước | Recreate container bằng cấu hình mới |
| Chạy `docker restart` nhưng secret env không đổi | Restart chỉ khởi động lại cùng container | Dùng recreate hoặc Compose `up --force-recreate` |
| File trên host mới nhưng ứng dụng vẫn xác thực bằng credential cũ | Ứng dụng cache secret hoặc giữ file descriptor cũ | Kiểm tra mount, mở lại file và trigger reload/restart |
| Đổi file nguồn nhưng file trong container không đổi | Mount file đơn lẻ vẫn gắn inode cũ hoặc backend không refresh | Mount thư mục, kiểm tra nội dung qua ứng dụng hoặc recreate |
| Compose secret mới có trên host nhưng container chưa nhận | Container chưa được tạo lại hoặc secret source chưa đúng | Kiểm tra Compose config và recreate service |
| Swarm báo không thể sửa secret | Swarm secret bất biến | Tạo secret object version mới và update service |
| Một số replica kết nối được, số khác lỗi | Rotation chưa hoàn tất trên mọi consumer hoặc rollout không đồng đều | Kiểm tra từng task/container và secret version |
| Rollback mount secret cũ nhưng kết nối vẫn lỗi | Credential cũ đã bị thu hồi ở hệ thống đích | Khôi phục credential hợp lệ theo quy trình của hệ thống đích |
| Container mới không đọc được secret | UID/GID hoặc file mode không phù hợp | Kiểm tra owner, group, quyền và user trong container |

## 15. Checklist hoàn tất một lần rotation

- [ ] Xác định mọi service, worker và job đang dùng secret cũ.
- [ ] Biết secret được cấp qua environment, file mount, Compose hay Swarm.
- [ ] Xác định ứng dụng đọc secret lúc startup hay hỗ trợ reload.
- [ ] Tạo credential mới và giữ overlap nếu hệ thống cho phép.
- [ ] Cập nhật secret source/object và cấp cho đúng consumer.
- [ ] Recreate/redeploy khi environment, mount hoặc secret reference cần thay.
- [ ] Xác minh tất cả instance đã dùng secret mới mà không in giá trị secret.
- [ ] Kiểm tra health, kết nối mới, log và audit record.
- [ ] Thu hồi credential cũ sau khi không còn consumer sử dụng.
- [ ] Xóa secret object/file cũ khi không còn nhu cầu rollback.
- [ ] Lưu version, thời điểm, người/phương tiện thực hiện và kết quả rotation.

## 16. Ghi nhớ

- Environment variables được chốt khi tạo container; sửa file nguồn rồi restart không cập nhật environment cũ.
- Recreate tạo container mới với image, environment, mount và secret reference hiện tại.
- File mount có thể cập nhật mà không recreate, nhưng ứng dụng phải đọc lại; file descriptor hoặc cache có thể vẫn giữ giá trị cũ.
- Mount cả thư mục secret giúp tránh một số vấn đề inode khi thay file bằng atomic rename; cần xác minh trên nền tảng thật.
- Compose file-backed secret và Docker Swarm secret có cơ chế triển khai khác nhau.
- Swarm secret bất biến: tạo version mới, cập nhật service và để Swarm thay task.
- Rotation an toàn nên tạo credential mới, chuyển tất cả consumer, xác minh rồi mới thu hồi credential cũ.
- Dùng reload khi ứng dụng hỗ trợ và đã kiểm chứng; restart khi cần nạp lại file; recreate khi thay environment, image, command, mount hoặc secret reference.
- Rolling update có thể giảm downtime khi có nhiều replica và health check phù hợp; recreate một container đơn lẻ không tự bảo đảm zero-downtime.
- Không in, commit hoặc đưa secret vào image; kiểm chứng rotation bằng version, health và kết nối thay vì hiển thị giá trị.

Xoay vòng secret là một thay đổi cấu hình có vòng đời. Khi hiểu cách secret được cấp, cách ứng dụng nạp lại và cấu hình container được chốt ở thời điểm nào, người vận hành có thể quyết định chính xác giữa reload, restart và recreate, đồng thời giảm nguy cơ downtime hoặc để credential cũ tiếp tục được sử dụng.
