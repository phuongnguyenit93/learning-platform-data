# Tạo container từ image bằng docker run và docker create

Trong chương **Chạy container và quản lý vòng đời tiến trình**, bài học này hướng dẫn cách tạo một container từ image bằng hai lệnh cơ bản của Docker: **docker run** và **docker create**. Cả hai lệnh đều khai báo image, command và cấu hình runtime như port, environment, volume, network hoặc giới hạn tài nguyên. Khác biệt quan trọng nằm ở thời điểm bắt đầu tiến trình: **docker run** tạo rồi khởi động container ngay, còn **docker create** chỉ tạo container ở trạng thái chưa chạy để người vận hành có thể kiểm tra hoặc chuẩn bị trước khi khởi động.

Đây là kỹ năng thực hành cốt lõi trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**: người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiểu rõ cách tạo container giúp kiểm soát chính xác cấu hình được áp dụng và thời điểm tiến trình bắt đầu chạy.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cú pháp và trình tự hoạt động của docker run và docker create.
- Phân biệt trạng thái container sau khi create, start, stop và remove.
- Chọn chế độ foreground, detached, interactive và TTY phù hợp với mục đích chạy.
- Cấu hình tên, port, environment, volume, network, user và giới hạn tài nguyên khi tạo container.
- Hiểu cách ENTRYPOINT, CMD và phần command sau tên image quyết định tiến trình được chạy.
- Kiểm tra cấu hình và trạng thái container bằng docker ps, docker inspect, docker logs và các lệnh liên quan.
- Chọn docker run cho thao tác tạo-và-chạy thông thường hoặc docker create khi cần tách bước chuẩn bị khỏi bước khởi động.

## 1. Image, container và tiến trình được khởi chạy

Image là mẫu filesystem cùng metadata dùng để tạo container. Image có thể chứa chương trình, thư viện, cấu hình mặc định, ENTRYPOINT, CMD, user mặc định và các metadata khác. Khi tạo container, Docker kết hợp image với cấu hình runtime được truyền qua CLI để tạo một thực thể có định danh riêng.

Container được tạo có các thành phần chính:

- Tham chiếu đến image và cấu hình khởi chạy.
- Writable layer riêng của container cùng các mount được khai báo.
- Cấu hình network, port publishing và hostname.
- Environment, user, working directory, capabilities và security options.
- Giới hạn tài nguyên và chính sách restart.
- Trạng thái vòng đời và thông tin tiến trình khi container được khởi chạy.

Container có thể tồn tại ở trạng thái **created** dù tiến trình ứng dụng chưa chạy. Khi start, Docker yêu cầu runtime chuẩn bị môi trường thực thi và khởi chạy tiến trình chính theo cấu hình. Container tiếp tục ở trạng thái **running** khi tiến trình chính còn hoạt động; khi tiến trình chính kết thúc, container chuyển sang trạng thái **exited**.

## 2. Cú pháp cơ bản của docker run và docker create

Hai lệnh có cú pháp gần nhau:

~~~bash
docker run [OPTIONS] IMAGE [COMMAND] [ARG...]
docker create [OPTIONS] IMAGE [COMMAND] [ARG...]
~~~

Trong đó:

- OPTIONS là các cấu hình cho container như tên, port, volume, environment, network hoặc resource limit.
- IMAGE là image và tag hoặc digest được dùng để tạo container.
- COMMAND và ARG là lệnh và đối số ghi đè hoặc bổ sung theo quy tắc kết hợp ENTRYPOINT/CMD của image.

Các tùy chọn phải đặt trước tên image. Mọi nội dung sau tên image được xem là command và đối số của tiến trình trong container. Đây là lỗi thường gặp khi vô tình đặt -p, -v hoặc --name sau tên image khiến Docker coi chúng là đối số của ứng dụng.

Ví dụ tạo và chạy một container Nginx:

~~~bash
docker run --name web -d -p 8080:80 nginx:alpine
~~~

Docker tạo container tên web, sử dụng image nginx:alpine, công bố cổng 80 trong container ra cổng 8080 trên host và chạy ở chế độ detached. Nếu image chưa có trên máy, Docker thường tự tải image từ registry mặc định theo chính sách pull đang áp dụng.

Tạo container nhưng chưa khởi động:

~~~bash
docker create --name web -p 8080:80 nginx:alpine
~~~

Lệnh trả về container ID. Container đã được tạo và có thể xem bằng docker ps -a, nhưng tiến trình Nginx chưa chạy và port chưa được publish ra trạng thái hoạt động cho đến khi container được start.

## 3. docker run thực hiện những bước nào?

Về mặt khái niệm, docker run kết hợp các thao tác tạo container và khởi động container. Luồng đơn giản:

1. Docker xác định image theo tên, tag hoặc digest; nếu cần, tải image theo chính sách pull.
2. Docker tạo container với writable layer riêng và cấu hình runtime đã khai báo.
3. Docker thiết lập mount, network, port mapping, environment, user, resource limit và security options.
4. Docker khởi chạy tiến trình chính theo ENTRYPOINT, CMD và command override.
5. CLI xử lý kết nối đầu ra theo chế độ foreground hoặc detached.

~~~mermaid
flowchart TD
    A[docker run OPTIONS IMAGE COMMAND] --> B[Resolve image]
    B --> C[Pull image neu can]
    C --> D[Create container va writable layer]
    D --> E[Apply runtime configuration]
    E --> F[Start container process]
    F --> G{Detached?}
    G -->|No| H[Attach terminal streams]
    G -->|Yes| I[Return container ID]
~~~

Sơ đồ mô tả hành vi ở mức sử dụng. Các bước nội bộ có thể được engine và runtime triển khai khác nhau, nhưng kết quả quan trọng là docker run tạo và bắt đầu container trong cùng một thao tác CLI.

Nếu ứng dụng kết thúc nhanh, lệnh docker run ở foreground sẽ kết thúc cùng tiến trình và trả exit status. Container thường vẫn được giữ lại ở trạng thái exited, trừ khi dùng --rm để tự xóa sau khi kết thúc.

## 4. docker create tách bước tạo khỏi bước khởi động

docker create tạo container và lưu cấu hình, nhưng không chạy tiến trình chính. Kết quả là container ở trạng thái created. Người vận hành có thể kiểm tra metadata, mount, network settings và các tùy chọn trước khi bắt đầu.

Ví dụ:

~~~bash
# Tạo container chưa chạy
docker create --name report-job \
  --env REPORT_FORMAT=csv \
  --memory=512m \
  alpine:3.20 \
  sh -c 'echo preparing report'

# Xác nhận container đã được tạo
docker ps -a --filter name=report-job

# Kiểm tra cấu hình
docker inspect report-job

# Khởi động container
docker start report-job

# Xem kết quả sau khi tiến trình kết thúc
docker logs report-job
~~~

Với command ngắn, container có thể chuyển từ created sang running rồi exited rất nhanh. Việc docker start trả về không có nghĩa ứng dụng vẫn đang chạy; hãy kiểm tra trạng thái và exit code.

### Khi nào nên dùng docker create?

- Muốn tạo trước nhiều container rồi khởi động theo một lịch hoặc trình tự riêng.
- Muốn kiểm tra cấu hình container trước khi tiến trình được chạy.
- Muốn tách bước chuẩn bị container khỏi thao tác start trong một quy trình tự động.
- Muốn chuẩn bị container từ image đã tải sẵn trong môi trường cần kiểm soát thời điểm chạy.

Với thao tác thông thường, docker run ngắn gọn hơn. docker create hữu ích khi quy trình cần kiểm soát riêng hai giai đoạn.

## 5. Trạng thái container trong vòng đời cơ bản

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Lệnh thường liên quan |
|---|---|---|
| created | Container đã được tạo nhưng chưa khởi chạy tiến trình chính | docker create |
| running | Tiến trình chính đang chạy | docker start, docker run |
| paused | Các tiến trình trong container bị tạm dừng | docker pause |
| restarting | Docker đang thực hiện restart theo chính sách | Restart policy |
| exited | Tiến trình chính đã kết thúc | docker stop, tiến trình tự thoát |
| dead | Container gặp trạng thái lỗi nghiêm trọng trong quản lý vòng đời | Cần kiểm tra daemon/runtime và metadata |

Các lệnh cơ bản:

~~~bash
docker create --name demo alpine:3.20 sleep 300
docker start demo
docker pause demo
docker unpause demo
docker stop demo
docker start demo
docker rm demo
~~~

docker start khởi chạy lại container đã tạo hoặc đã dừng, giữ nguyên cấu hình và writable layer của container đó. Nếu cần một container mới từ cùng image, hãy dùng docker create hoặc docker run lần nữa.

docker stop gửi signal dừng đến tiến trình chính và chờ trong khoảng grace period. Nếu tiến trình không kết thúc đúng hạn, Docker có thể gửi SIGKILL. Lệnh này không xóa container hay writable layer.

docker rm xóa container đã dừng hoặc chưa chạy và loại bỏ writable layer. Dữ liệu chỉ nằm trong writable layer sẽ mất. Volume có vòng đời riêng và không bị xóa mặc định chỉ vì xóa container.

## 6. Chạy ở foreground, detached và interactive

### Foreground: mặc định của docker run

Nếu không dùng -d, Docker giữ CLI gắn với luồng đầu ra của container. Người dùng nhìn thấy stdout/stderr và có thể tương tác với stdin nếu cấu hình cho phép.

~~~bash
docker run --name hello alpine:3.20 echo "Hello from container"
~~~

Khi echo kết thúc, lệnh trả về. Container thường ở trạng thái exited và vẫn được giữ lại để kiểm tra bằng docker ps -a, docker logs hoặc docker inspect.

### Detached: chạy nền

-d hoặc --detach yêu cầu Docker chạy container ở chế độ nền và trả container ID:

~~~bash
docker run -d --name web -p 8080:80 nginx:alpine
~~~

Sau đó dùng các lệnh riêng để quan sát:

~~~bash
docker ps
docker logs web
docker logs -f web
docker stats web
~~~

Detached không có nghĩa tiến trình được bảo đảm chạy mãi. Nếu tiến trình chính kết thúc hoặc container gặp lỗi, container vẫn có thể chuyển sang exited. Cần theo dõi trạng thái và log.

### Interactive và TTY

Hai tùy chọn thường dùng cùng nhau:

- -i (--interactive) giữ stdin mở để có thể gửi dữ liệu vào tiến trình.
- -t (--tty) cấp pseudo-terminal cho tiến trình.

Ví dụ mở shell tương tác:

~~~bash
docker run --rm -it ubuntu:24.04 bash
~~~

Khi thoát shell, container kết thúc và --rm yêu cầu Docker tự xóa container sau khi dừng. Với image không có Bash, hãy dùng shell có sẵn như sh.

Không phải mọi ứng dụng đều cần TTY. Chương trình chạy trong pipeline hoặc xử lý dữ liệu stdin thường chỉ cần -i; cấp TTY không phù hợp có thể làm thay đổi cách chương trình định dạng output hoặc xử lý tín hiệu terminal.

## 7. ENTRYPOINT, CMD và command override

Image có thể khai báo ENTRYPOINT và CMD trong Dockerfile. Hai chỉ thị phối hợp để xác định tiến trình mặc định.

- ENTRYPOINT xác định executable chính của container.
- CMD cung cấp command mặc định hoặc đối số mặc định cho ENTRYPOINT.
- Phần command đặt sau tên image trong docker run hoặc docker create ghi đè CMD theo quy tắc kết hợp với ENTRYPOINT.
- Tùy chọn --entrypoint có thể ghi đè executable entrypoint của image.

Ví dụ image khai báo:

~~~dockerfile
FROM alpine:3.20
ENTRYPOINT ["/bin/echo"]
CMD ["hello"]
~~~

Kết quả:

~~~bash
# Chạy ENTRYPOINT với CMD mặc định
docker run --rm demo-image
# Kết quả: hello

# Ghi đè CMD bằng đối số sau image
docker run --rm demo-image "hello from CLI"
# Kết quả: hello from CLI

# Ghi đè ENTRYPOINT
docker run --rm --entrypoint /bin/sh demo-image -c 'echo custom command'
~~~

Dạng exec (JSON array) thường được ưu tiên cho ENTRYPOINT và CMD để tiến trình ứng dụng nhận signal trực tiếp. Dạng shell có thể thêm một shell trung gian; nếu shell không chuyển tiếp signal hoặc không dùng exec, việc dừng container có thể không diễn ra như mong muốn.

## 8. Đặt tên, pull policy và định danh image

### Tên container

--name gán tên dễ nhớ cho container:

~~~bash
docker run -d --name api-v1 my-api:1.0
~~~

Tên phải duy nhất trong phạm vi daemon. Nếu tên đã được container khác sử dụng, Docker sẽ báo lỗi. Có thể đổi tên container bằng docker rename sau khi tạo.

### Pull image

Nếu image chưa có cục bộ, Docker thường tự tải image. Tùy chọn --pull cho phép kiểm soát hành vi pull ở các phiên bản hỗ trợ:

~~~bash
docker run --pull=missing alpine:3.20 echo ready
docker run --pull=always nginx:alpine
docker run --pull=never local-test:1.0
~~~

missing chỉ tải khi image chưa có, always yêu cầu kiểm tra/tải image từ registry, còn never không cho phép tự pull. Hành vi cụ thể và các giá trị được hỗ trợ phụ thuộc phiên bản Docker CLI.

Tag như latest hoặc 1.0 là nhãn dễ đọc nhưng có thể được registry cập nhật để trỏ sang nội dung khác. Khi cần tái lập chính xác, có thể chỉ định image bằng digest:

~~~bash
docker run --rm nginx@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Ví dụ digest ở trên chỉ minh họa cú pháp; phải thay bằng digest thực lấy từ registry hoặc metadata image.

## 9. Cấu hình port và network

Tùy chọn -p hoặc --publish ánh xạ cổng host sang cổng container:

~~~bash
docker run -d --name web \
  -p 8080:80 \
  nginx:alpine
~~~

Trong ví dụ, cổng 8080 trên host chuyển tiếp đến cổng 80 trong container. Có thể chỉ định địa chỉ bind cụ thể:

~~~bash
docker run -d --name internal-web \
  -p 127.0.0.1:8080:80 \
  nginx:alpine
~~~

Cách này giới hạn cổng publish chỉ lắng nghe trên loopback của host, phù hợp khi chỉ muốn truy cập từ chính máy host hoặc qua proxy cục bộ. Nếu bỏ địa chỉ IP host, Docker thường bind trên các địa chỉ host phù hợp theo cấu hình.

Có thể chọn network có sẵn:

~~~bash
docker network create app-net
docker run -d --name api --network app-net my-api:1.0
~~~

Network cần tồn tại trước khi tạo container nếu được chỉ định bằng tên. Nếu cần container tham gia nhiều network, có thể kết nối thêm bằng docker network connect sau khi tạo.

## 10. Environment, volume và mount

### Truyền biến môi trường

-e hoặc --env truyền biến môi trường vào container:

~~~bash
docker run --rm \
  -e APP_ENV=staging \
  -e LOG_LEVEL=info \
  my-api:1.0
~~~

Có thể dùng --env-file để đọc nhiều biến từ file:

~~~bash
docker run --env-file ./app.env my-api:1.0
~~~

Không nên đưa mật khẩu hoặc token nhạy cảm vào command line nếu có nguy cơ bị lưu trong shell history, log CI hoặc danh sách tiến trình. Hãy dùng cơ chế secret phù hợp với môi trường và giới hạn quyền đọc.

### Gắn named volume

~~~bash
docker volume create app-data

docker run -d --name app \
  --mount type=volume,source=app-data,target=/var/lib/app \
  my-app:1.0
~~~

Named volume tách dữ liệu khỏi writable layer và có thể được gắn lại cho container mới. Việc xóa container không tự động xóa named volume.

### Bind mount

~~~bash
docker run --rm -it \
  --mount type=bind,source="$PWD",target=/workspace \
  -w /workspace \
  node:22-alpine sh
~~~

Bind mount chia sẻ một đường dẫn trên host với container. Đường dẫn nguồn phải tồn tại hoặc được xử lý theo tùy chọn mount và nền tảng. Khi Docker daemon ở xa, bind mount được thực hiện trên host chạy daemon; đường dẫn trên máy mở terminal không tự động trở thành đường dẫn trên máy chủ từ xa.

## 11. User, filesystem và giới hạn tài nguyên

Khi tạo container, có thể giới hạn quyền và tài nguyên ngay từ đầu:

~~~bash
docker run -d --name worker \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --memory=512m \
  --cpus=1.5 \
  --pids-limit=128 \
  --cap-drop=ALL \
  my-worker:1.0
~~~

Ví dụ này chạy dưới UID/GID không đặc quyền, đặt root filesystem chỉ đọc, cấp /tmp dạng tmpfs, giới hạn memory, CPU và số process, đồng thời bỏ Linux capabilities. Ứng dụng thực tế có thể cần thêm capability, mount ghi hoặc cấu hình bảo mật phù hợp; cần thử nghiệm chức năng sau khi giảm quyền.

Các tùy chọn resource thường gặp:

| Tùy chọn | Mục đích |
|---|---|
| --memory | Giới hạn memory của container |
| --cpus | Giới hạn mức CPU theo số CPU tương đương |
| --cpu-shares | Trọng số CPU tương đối khi cạnh tranh tài nguyên |
| --pids-limit | Giới hạn số task/process |
| --read-only | Gắn root filesystem ở chế độ chỉ đọc |
| --user | Chọn UID/GID của tiến trình |
| --cap-drop / --cap-add | Bỏ hoặc thêm Linux capabilities |
| --security-opt | Cấu hình một số policy như seccomp hoặc no-new-privileges |

Giới hạn resource được thực thi thông qua cgroups và các cơ chế của kernel. Chúng giúp kiểm soát mức sử dụng tài nguyên, nhưng không thay thế giám sát và thiết kế ứng dụng chịu được lỗi do thiếu CPU hoặc memory.

## 12. Restart policy và tự xóa container

Docker hỗ trợ restart policy để daemon quyết định có khởi động lại container sau khi tiến trình kết thúc hoặc daemon khởi động lại hay không:

~~~bash
docker run -d --name api \
  --restart unless-stopped \
  my-api:1.0
~~~

Các policy phổ biến:

| Policy | Hành vi |
|---|---|
| no | Không tự động restart; đây là mặc định |
| on-failure[:N] | Restart khi exit code khác 0, có thể giới hạn số lần |
| always | Luôn cố gắng restart khi container dừng, kể cả sau khi daemon khởi động lại theo quy tắc của Docker |
| unless-stopped | Tương tự always nhưng giữ trạng thái dừng thủ công qua lần daemon khởi động lại |

Restart policy không thay thế health check hoặc cơ chế phục hồi ứng dụng. Nếu tiến trình khởi động rồi lỗi liên tục, container có thể restart lặp lại. Cần kiểm tra log, exit code và nguyên nhân gốc.

Tùy chọn --rm yêu cầu Docker tự xóa container sau khi tiến trình kết thúc:

~~~bash
docker run --rm alpine:3.20 echo one-shot
~~~

--rm phù hợp với tác vụ ngắn hạn, test hoặc shell tạm thời. Container sẽ không còn trong danh sách sau khi tự xóa, nên cần thu thập log hoặc kết quả trước khi kết thúc nếu cần lưu lại. Không kết hợp --rm với restart policy vì container tự xóa khi kết thúc và không còn đối tượng để restart.

## 13. Tạo trước rồi khởi động: ví dụ đầy đủ với docker create

Giả sử cần chuẩn bị một container xử lý báo cáo nhưng chỉ được phép chạy sau khi người vận hành kiểm tra cấu hình:

~~~bash
# Tạo container ở trạng thái created
docker create --name report-worker \
  --env REPORT_DATE=2026-12-01 \
  --env REPORT_FORMAT=csv \
  --mount type=volume,source=report-data,target=/data \
  --memory=1g \
  --cpus=1 \
  --pids-limit=128 \
  report-worker:2.0 \
  /app/generate-report --output /data/report.csv

# Kiểm tra cấu hình đã lưu
docker inspect report-worker

# Khi đã sẵn sàng, bắt đầu tiến trình
docker start report-worker

# Theo dõi trạng thái và log
docker ps -a --filter name=report-worker
docker logs -f report-worker
~~~

Với một container đã được tạo, docker start sử dụng cấu hình đã lưu. Không thể tùy ý thay đổi toàn bộ các tham số tạo ban đầu bằng cách thêm option mới vào docker start; nếu cần cấu hình khác, thường phải xóa container cũ và tạo container mới với cấu hình đúng. Dữ liệu cần giữ nên nằm trong volume hoặc bind mount có vòng đời độc lập.

## 14. Kiểm tra container sau khi tạo

Không nên chỉ dựa vào thông báo container ID để kết luận ứng dụng đã sẵn sàng. Hãy kiểm tra trạng thái và cấu hình:

~~~bash
# Liệt kê container đang chạy
docker ps

# Liệt kê cả container đã dừng hoặc chưa chạy
docker ps -a

# Xem cấu hình và trạng thái chi tiết
docker inspect web

# Chỉ xem trạng thái và exit code
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' web

# Xem log
docker logs --tail 100 web

# Xem tiến trình trong container
docker top web

# Xem mức sử dụng tài nguyên
docker stats web
~~~

docker inspect cho biết cấu hình đã được Docker lưu, bao gồm image, command, environment, mount, network settings và trạng thái. docker logs đọc stdout/stderr do logging driver cung cấp; ứng dụng ghi log chỉ vào file nội bộ có thể không xuất hiện ở đây nếu không cấu hình thu thập phù hợp.

Để vào container đang chạy và tạo một tiến trình shell mới:

~~~bash
docker exec -it web sh
~~~

docker exec tạo tiến trình mới bên trong container. Lệnh này khác docker attach, vốn gắn terminal vào luồng của tiến trình chính đang chạy. Khi cần debug, exec thường phù hợp hơn vì không chiếm luồng tương tác của tiến trình chính.

## 15. Các lỗi thường gặp khi tạo container

### Image không tồn tại hoặc không pull được

Kiểm tra tên image, tag, digest, quyền truy cập registry và kết nối mạng. Nếu dùng private registry, cần đăng nhập bằng docker login hoặc cơ chế xác thực được cấu hình cho pipeline.

### Tên container đã được sử dụng

Docker không cho phép hai container cùng daemon có cùng tên, kể cả container cũ đã dừng. Dùng tên khác, xóa container cũ sau khi xác minh, hoặc đổi tên bằng docker rename.

### Port host đã được sử dụng

Nếu cổng host được chỉ định trong -p đã có tiến trình khác chiếm, Docker không thể bind cổng. Chọn cổng khác hoặc xác định dịch vụ đang sử dụng cổng trước khi thay đổi.

### Command hoặc entrypoint không hợp lệ

Kiểm tra ENTRYPOINT, CMD, command override, kiến trúc image và quyền thực thi của file. Một container có thể được tạo thành công nhưng thoát ngay khi start nếu executable không tồn tại hoặc không chạy được.

### Container chạy rồi thoát ngay

Container sống theo tiến trình chính. Nếu command là tác vụ ngắn hoặc ứng dụng kết thúc, container chuyển sang exited. Xem docker logs, docker inspect và exit code để tìm nguyên nhân. Không thêm -d chỉ để che việc tiến trình đã kết thúc.

### Volume hoặc bind mount không truy cập được

Kiểm tra đường dẫn nguồn, quyền user trong container, mount mode và host đang chạy daemon. Với named volume, xác minh volume được tạo và gắn đúng target.

### Ứng dụng không nhận signal dừng

Kiểm tra ứng dụng có chạy trực tiếp làm tiến trình chính không, shell wrapper có chuyển tiếp signal không và ứng dụng có xử lý SIGTERM hay không. Ưu tiên exec form hoặc dùng init nhỏ khi cần quản lý child process.

## 16. Chọn docker run hay docker create?

| Nhu cầu | Lựa chọn |
|---|---|
| Chạy một lệnh hoặc ứng dụng ngay | docker run |
| Mở shell tương tác tạm thời | docker run -it --rm |
| Chạy service ở nền | docker run -d |
| Chạy tác vụ ngắn và tự dọn container | docker run --rm |
| Chuẩn bị container rồi kiểm tra cấu hình trước khi start | docker create, sau đó docker inspect và docker start |
| Tạo nhiều container trước rồi khởi động theo lịch | docker create cho từng container, sau đó start theo quy trình |
| Chạy lại container đã dừng với cùng cấu hình | docker start |
| Thay đổi cấu hình tạo ban đầu | Xóa và tạo container mới với cấu hình mới; giữ dữ liệu trong volume riêng |

docker run là lựa chọn thuận tiện cho phần lớn thao tác hằng ngày. docker create phù hợp khi muốn có một bước chuẩn bị rõ ràng trước khi tiến trình bắt đầu. Cả hai đều tạo container từ image; lựa chọn phụ thuộc cách tổ chức quy trình vận hành.

## Những nhầm lẫn thường gặp

### docker create đã chạy ứng dụng

docker create chỉ tạo container và lưu cấu hình. Container chưa chạy tiến trình chính cho đến khi gọi docker start.

### docker run -d bảo đảm ứng dụng chạy nền mãi mãi

-d chỉ tách CLI khỏi luồng output và trả quyền điều khiển terminal. Nếu tiến trình chính kết thúc hoặc lỗi, container vẫn dừng. Restart policy là cấu hình riêng và cũng không bảo đảm ứng dụng hoạt động đúng.

### docker stop xóa container và dữ liệu

docker stop dừng container nhưng giữ đối tượng container và writable layer. docker rm mới xóa container; dữ liệu trong writable layer sẽ mất khi xóa, còn named volume có vòng đời riêng.

### Mọi tham số sau tên image là tùy chọn Docker

Các tham số sau tên image là command và argument dành cho tiến trình trong container. Các tùy chọn Docker như -p, -v, --name phải đặt trước image.

### docker exec và docker attach giống nhau

exec tạo tiến trình mới bên trong container; attach kết nối vào luồng của tiến trình chính đang chạy. Chúng phục vụ hai mục đích khác nhau.

### Container có trạng thái running là ứng dụng đã sẵn sàng

running chỉ cho biết tiến trình chính còn hoạt động. Nó không chứng minh ứng dụng đã sẵn sàng nhận request hoặc dependency đã hoạt động. Cần health check, kiểm tra endpoint và giám sát phù hợp.

## Tự kiểm tra

1. Sự khác nhau về trạng thái và thời điểm khởi chạy tiến trình giữa docker run và docker create là gì?
2. Vì sao docker create hữu ích khi cần kiểm tra cấu hình trước khi chạy workload?
3. Giải thích ý nghĩa của -d, -i, -t và --rm.
4. ENTRYPOINT, CMD và command đặt sau tên image kết hợp với nhau như thế nào?
5. Sau khi docker stop, writable layer còn không? Điều gì xảy ra khi docker rm?
6. Vì sao docker run -p 8080:80 nginx cần kiểm tra cổng 8080 trên host?
7. Khi container chuyển sang exited ngay sau khi start, nên kiểm tra những thông tin nào?
8. Khi nào nên dùng named volume thay cho writable layer của container?

Khi có thể tạo container với cấu hình rõ ràng, chọn đúng thời điểm start và kiểm tra được trạng thái sau khởi chạy, người học đã nắm được bước đầu tiên của vòng đời container từ image đến tiến trình ứng dụng.
