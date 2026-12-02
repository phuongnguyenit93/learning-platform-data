# Bắt đầu lại container đã dừng và phân biệt với tạo container mới

Một container đã dừng vẫn có thể được khởi động lại nếu đối tượng container còn tồn tại. Lệnh **docker start** chạy lại tiến trình được cấu hình trong container hiện có, giữ nguyên container ID và writable layer của nó. Ngược lại, **docker run** tạo một container mới từ image rồi khởi chạy container đó; container mới có ID, trạng thái ghi và cấu hình lúc tạo riêng. Phân biệt hai thao tác giúp tránh tạo nhiều container ngoài ý muốn, hiểu dữ liệu nào còn sau khi dừng và biết khi nào cần khởi động lại hay tạo lại container.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào vòng đời tiến trình: cách nhận diện container đã dừng, dùng start để chạy lại, dùng run để tạo instance mới, đọc trạng thái và quản lý dữ liệu khi container được dừng hoặc xóa.

## 1. Container là một đối tượng có vòng đời riêng

Image là khuôn bất biến dùng để tạo container. Container là một đối tượng runtime được tạo từ image, gồm cấu hình lúc tạo, filesystem writable layer, các mount và trạng thái tiến trình. Khi container chạy, tiến trình chính được khởi động trong môi trường cô lập. Khi tiến trình chính kết thúc hoặc container bị dừng, container chuyển sang trạng thái không chạy nhưng đối tượng container vẫn có thể còn trong Docker Engine.

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa |
|---|---|
| **created** | Đối tượng container đã được tạo nhưng tiến trình chưa chạy |
| **running** | Tiến trình chính của container đang chạy |
| **paused** | Các tiến trình trong container tạm thời bị đóng băng |
| **restarting** | Engine đang thực hiện chu trình khởi động lại |
| **exited** | Tiến trình chính đã kết thúc hoặc container đã được dừng |
| **dead** | Container gặp trạng thái lỗi nghiêm trọng và không thể được quản lý như bình thường |

Lệnh **docker ps** chỉ hiển thị container đang chạy. Để thấy cả container đã dừng, dùng:

~~~bash
docker ps -a
~~~

Container ở trạng thái **exited** vẫn có thể được start lại nếu chưa bị xóa. Container ở trạng thái **paused** cần được unpause bằng **docker unpause**, vì tiến trình vẫn tồn tại nhưng đang bị đóng băng. Container đã bị xóa không còn đối tượng để start.

## 2. Phân biệt create, start và run

Ba lệnh có vai trò khác nhau:

- **docker create** tạo đối tượng container từ image và cấu hình được cung cấp, nhưng không khởi chạy tiến trình.
- **docker start** khởi động một container đã tồn tại ở trạng thái phù hợp như created hoặc exited.
- **docker run** tạo một container mới rồi khởi chạy nó. Có thể hiểu đây là thao tác kết hợp create và start trong một lệnh.

| Lệnh | Có tạo container mới? | Có khởi chạy tiến trình? | Khi nào dùng |
|---|---:|---:|---|
| **docker create** | Có | Không | Chuẩn bị container trước, sau đó mới start |
| **docker start** | Không | Có | Chạy lại container đã tạo và còn tồn tại |
| **docker run** | Có | Có | Tạo một instance mới từ image và chạy ngay |
| **docker restart** | Không | Có, sau khi dừng rồi khởi động | Khởi động lại container hiện có, kể cả khi nó đang chạy |

Ví dụ tạo container nhưng chưa chạy:

~~~bash
docker create --name batch-job alpine:3.20 sh -c 'echo "job started"; date'
docker ps -a --filter name=batch-job
~~~

Container **batch-job** được tạo ở trạng thái created. Khởi chạy đối tượng đó:

~~~bash
docker start -a batch-job
~~~

Lệnh start dùng cấu hình command đã lưu khi create. Nó không tạo một container mới và không yêu cầu image reference như docker run.

Nếu chạy:

~~~bash
docker run --name batch-job alpine:3.20 sh -c 'echo "another job"'
~~~

Docker sẽ cố tạo container mới có tên **batch-job**. Vì tên đó đã được dùng bởi container hiện có, lệnh sẽ báo xung đột tên. Muốn tạo instance mới, hãy dùng tên khác hoặc xóa container cũ sau khi đã xác định không còn cần nó.

## 3. Bắt đầu lại container đã dừng bằng docker start

Sau khi container dừng, xem danh sách:

~~~bash
docker ps -a
~~~

Khởi động lại bằng tên hoặc ID:

~~~bash
docker start batch-job
~~~

Nếu cần xem stdout và stderr trong terminal hiện tại, dùng tùy chọn attach:

~~~bash
docker start -a batch-job
~~~

Với container cần giữ stdin mở, có thể kết hợp interactive:

~~~bash
docker start -ai interactive-shell
~~~

Tùy chọn **-a** attach đầu ra của container vào terminal. **-i** giữ stdin mở. Nếu không attach, tiến trình vẫn chạy theo cấu hình đã lưu; có thể đọc đầu ra bằng **docker logs** nếu ứng dụng ghi log vào stdout/stderr.

Kiểm tra trạng thái sau khi start:

~~~bash
docker ps --filter name=batch-job
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}}' batch-job
~~~

Nếu tiến trình chính chạy xong nhanh, container có thể trở lại trạng thái exited trước khi bạn kịp xem bằng **docker ps**. Điều này bình thường với batch job hoặc lệnh ngắn. Dùng **docker ps -a**, **docker inspect** và **docker logs** để xem kết quả.

## 4. Bắt đầu lại có giữ nguyên container và dữ liệu không?

Khi start một container đã dừng, Docker sử dụng lại đối tượng container hiện có. Các đặc điểm quan trọng:

- **Container ID giữ nguyên:** đây vẫn là cùng một container object.
- **Writable layer được giữ:** các thay đổi filesystem đã ghi vào lớp ghi của container vẫn tồn tại sau khi stop và start.
- **Mount được gắn lại:** volume hoặc bind mount được cấu hình cho container được sử dụng khi container chạy lại.
- **Cấu hình lúc tạo được giữ:** environment, command, user, port mapping, network mode và các lựa chọn cấu hình khác vẫn là cấu hình của container đó.
- **Tiến trình được tạo lại:** tiến trình chính chạy lại từ đầu theo cấu hình Entrypoint/Cmd; tiến trình cũ không được tiếp tục từ đúng dòng lệnh hoặc trạng thái bộ nhớ trước khi dừng.

Start không khôi phục trạng thái RAM của tiến trình đã kết thúc. Nếu ứng dụng cần tiếp tục công việc đang dang dở, bản thân ứng dụng phải lưu checkpoint hoặc trạng thái bền vững ở nơi phù hợp.

Ví dụ ghi tệp vào writable layer rồi stop/start:

~~~bash
docker create --name counter-demo alpine:3.20 sh -c 'echo "started" >> /tmp/start-count; cat /tmp/start-count'

docker start -a counter-demo
docker start -a counter-demo
~~~

Lần chạy đầu tiên in một dòng **started**. Lần chạy thứ hai in hai dòng vì tệp **/tmp/start-count** vẫn nằm trong writable layer của cùng container. Container ID không đổi.

Kiểm tra ID và trạng thái:

~~~bash
docker inspect --format 'id={{.Id}} status={{.State.Status}}' counter-demo
~~~

## 5. Tạo container mới bằng docker run khác gì?

Mỗi lần gọi **docker run** thành công sẽ tạo một đối tượng container mới từ image reference và cấu hình truyền vào. Container mới có:

- Container ID mới.
- Writable layer mới, ban đầu được tạo dựa trên filesystem image.
- Trạng thái tiến trình mới.
- Cấu hình lúc tạo có thể khác container cũ.
- Các mount và network attachment mới theo tùy chọn đã cung cấp.

Ví dụ:

~~~bash
docker run --name counter-new alpine:3.20 sh -c 'echo "started" >> /tmp/start-count; cat /tmp/start-count'
~~~

Lệnh trên tạo container **counter-new**. Tệp **/tmp/start-count** bắt đầu từ filesystem của image nên lần chạy này chỉ in một dòng. Nó không nhìn thấy writable layer của **counter-demo**.

So sánh hai trường hợp:

| Hành động | ID | Writable layer | Cấu hình lúc tạo |
|---|---|---|---|
| Stop rồi start cùng container | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| Restart cùng container | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| Xóa rồi run lại từ image | Mới | Mới | Lấy từ tùy chọn của lần tạo mới |
| Run thêm container khác từ cùng image | Mới | Mới | Có thể khai báo khác |

Image nền có thể giống nhau nhưng container là các instance độc lập. Thay đổi ghi trong writable layer của một container không tự được đưa vào image và không xuất hiện trong container mới.

## 6. Dừng, restart và kill container

Các lệnh dừng có hành vi khác nhau:

| Lệnh | Hành vi |
|---|---|
| **docker stop** | Gửi tín hiệu dừng mềm (mặc định SIGTERM), chờ grace period rồi gửi SIGKILL nếu tiến trình chưa thoát |
| **docker kill** | Gửi tín hiệu đến tiến trình; mặc định là SIGKILL, có thể chọn tín hiệu khác |
| **docker restart** | Dừng container rồi khởi động lại cùng đối tượng container |
| **docker pause** | Đóng băng tiến trình mà không kết thúc chúng |
| **docker unpause** | Tiếp tục các tiến trình đang bị pause |

Dừng một container đang chạy:

~~~bash
docker stop --time 10 web-api
~~~

Docker gửi SIGTERM và chờ tối đa 10 giây. Ứng dụng có thể xử lý tín hiệu để đóng kết nối, flush dữ liệu và thoát có trật tự. Nếu hết thời gian mà tiến trình chưa thoát, engine gửi SIGKILL.

Khởi động lại container đang chạy hoặc đã dừng:

~~~bash
docker restart --time 10 web-api
~~~

Restart thực hiện chu trình dừng và khởi động lại cùng container. Nó không tạo ID mới và không làm mới writable layer. Nếu container đã dừng, restart sẽ khởi động lại nó.

Không dùng **docker kill** như lựa chọn mặc định cho quy trình dừng ứng dụng bình thường vì SIGKILL không cho tiến trình cơ hội xử lý dọn dẹp. Lệnh này hữu ích khi cần kết thúc tiến trình không phản hồi hoặc gửi một tín hiệu cụ thể.

## 7. Vì sao container đã start lại rồi vẫn thoát?

Start chỉ khởi chạy command đã cấu hình. Nếu tiến trình chính hoàn tất hoặc lỗi, container sẽ lại chuyển sang exited. Các nguyên nhân thường gặp:

- Lệnh chạy trong container là tác vụ một lần và đã hoàn tất.
- Entrypoint hoặc Cmd sai đường dẫn hay tham số.
- Ứng dụng thiếu biến môi trường hoặc cấu hình bắt buộc.
- Dependency bên ngoài chưa sẵn sàng, ví dụ database hoặc message broker.
- Ứng dụng không thể đọc/ghi đường dẫn do quyền hoặc mount.
- Tiến trình bị OOM killer kết thúc vì vượt giới hạn bộ nhớ hoặc host thiếu RAM.
- Ứng dụng nhận tín hiệu kết thúc hoặc tự thoát khi gặp lỗi.

Xem trạng thái và exit code:

~~~bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' \
  web-api
~~~

Đọc log:

~~~bash
docker logs --tail 100 --timestamps web-api
~~~

Xem các thời điểm bắt đầu và kết thúc:

~~~bash
docker inspect --format \
  'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
  web-api
~~~

Exit code 0 thường biểu thị tiến trình kết thúc thành công, nhưng với một dịch vụ cần chạy liên tục, thoát mã 0 ngay sau start vẫn có thể là hành vi không đúng mục tiêu. Exit code khác 0 thường báo lỗi, nhưng cần đọc log và hiểu hợp đồng của ứng dụng để xác định nguyên nhân.

## 8. Thay đổi cấu hình: khi nào start, khi nào phải tạo lại?

Container lưu cấu hình lúc tạo. Lệnh **docker start** không nhận lại toàn bộ tùy chọn tạo container như environment, port mapping, volume mount hoặc network mode. Nếu cần thay đổi các cấu hình đó, thường phải tạo container mới từ image với tùy chọn mới.

Ví dụ, container được tạo với:

~~~bash
docker run -d --name web-api \
  -e APP_MODE=production \
  -p 8080:8080 \
  my-web-image:1.0
~~~

Nếu cần đổi **APP_MODE** hoặc ánh xạ cổng, dừng và xóa container cũ sau khi xử lý dữ liệu cần giữ, rồi tạo container mới:

~~~bash
docker stop web-api
docker rm web-api
docker run -d --name web-api \
  -e APP_MODE=staging \
  -p 8081:8080 \
  my-web-image:1.0
~~~

Trước khi xóa container, xác nhận dữ liệu cần giữ đã nằm trên volume hoặc bind mount. Một số giới hạn tài nguyên và restart policy có thể được cập nhật bằng **docker update**, nhưng các cấu hình tạo nền tảng như image, command, port binding và mount không thể được thay đổi tùy ý bằng start.

Khi image reference có tag được cập nhật trên registry, container hiện tại vẫn dựa trên image ID mà nó được tạo từ đó. Start container cũ không tự tải image mới hoặc đổi container sang image mới. Để triển khai image mới, pull image mong muốn rồi tạo container mới từ reference/digest đã chọn.

## 9. Restart policy không giống lệnh docker restart

Docker hỗ trợ restart policy để engine tự động quyết định có khởi động lại container sau khi tiến trình kết thúc hoặc daemon khởi động lại hay không. Policy được cấu hình lúc tạo container hoặc cập nhật bằng **docker update**.

Các giá trị phổ biến:

| Policy | Hành vi |
|---|---|
| **no** | Không tự động khởi động lại; đây là mặc định |
| **on-failure[:max-retries]** | Khởi động lại khi tiến trình thoát với mã lỗi khác 0; có thể giới hạn số lần thử |
| **always** | Luôn cố gắng khởi động lại khi container dừng; cũng áp dụng khi daemon khởi động lại |
| **unless-stopped** | Tự khởi động lại trừ khi container đã được người vận hành chủ động dừng |

Ví dụ tạo dịch vụ với policy:

~~~bash
docker run -d --name api-service \
  --restart unless-stopped \
  my-api:1.0
~~~

Kiểm tra policy đã cấu hình:

~~~bash
docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' api-service
~~~

Có thể thay policy của container hiện có:

~~~bash
docker update --restart on-failure:5 api-service
~~~

Restart policy là cơ chế tự động của engine, còn **docker restart** là lệnh thủ công yêu cầu thực hiện chu trình dừng và khởi động lại ngay. Policy không thay thế health check, giám sát hoặc xử lý lỗi ở cấp ứng dụng. Nếu ứng dụng lỗi lặp lại, policy có thể khiến container khởi động liên tục; cần đọc log và khắc phục nguyên nhân.

## 10. Container có --rm thì sao?

Tùy chọn **--rm** yêu cầu Docker tự xóa container sau khi tiến trình kết thúc. Đây là lựa chọn phù hợp cho tác vụ ngắn, container kiểm thử hoặc lệnh tiện ích:

~~~bash
docker run --rm alpine:3.20 echo "one-time task"
~~~

Khi lệnh kết thúc, container object và writable layer được dọn dẹp. Vì đối tượng đã bị xóa, không thể dùng **docker start** để chạy lại container đó. Muốn thực hiện tác vụ lần nữa, chạy lại **docker run** để tạo container mới.

Với dữ liệu cần giữ lâu dài, gắn volume:

~~~bash
docker volume create job-data
docker run --rm -v job-data:/data alpine:3.20 \
  sh -c 'date >> /data/runs.log; cat /data/runs.log'
~~~

Container có thể bị xóa sau khi chạy nhưng volume vẫn tồn tại theo vòng đời riêng. Cần quản lý và sao lưu volume theo yêu cầu ứng dụng; **--rm** không có nghĩa dữ liệu trong named volume cũng tự bị xóa.

## 11. Quy trình thực hành so sánh start và run

Thực hành sau cho thấy start giữ lại writable layer còn run tạo layer mới. Chạy trong môi trường lab có Docker Engine:

### Bước 1: Tạo container nhưng chưa chạy

~~~bash
docker create --name lifecycle-demo alpine:3.20 \
  sh -c 'echo started >> /tmp/count.txt; cat /tmp/count.txt'
~~~

Kiểm tra trạng thái:

~~~bash
docker inspect --format '{{.State.Status}}' lifecycle-demo
~~~

Kết quả mong đợi là **created**.

### Bước 2: Start hai lần

~~~bash
docker start -a lifecycle-demo
docker start -a lifecycle-demo
~~~

Lần đầu in một dòng **started**, lần thứ hai in hai dòng. Điều này cho thấy cùng container object và writable layer được sử dụng lại qua hai lần chạy.

### Bước 3: Tạo container mới từ cùng image

~~~bash
docker run --name lifecycle-demo-new alpine:3.20 \
  sh -c 'echo started >> /tmp/count.txt; cat /tmp/count.txt'
~~~

Container mới chỉ in một dòng vì writable layer của nó mới được tạo từ image. Nó không kế thừa tệp **/tmp/count.txt** của container cũ.

### Bước 4: So sánh ID và dọn dẹp

~~~bash
docker inspect --format '{{.Name}} {{.Id}}' lifecycle-demo lifecycle-demo-new
docker rm lifecycle-demo lifecycle-demo-new
~~~

Hai container có ID khác nhau. Lặp lại start trên **lifecycle-demo** không làm thay đổi ID; run tạo **lifecycle-demo-new** là tạo instance mới. Sau khi đã quan sát xong, xóa các container lab để giải phóng đối tượng và writable layer.

## 12. Checklist chọn thao tác phù hợp

Trước khi chạy lệnh, hãy xác định mục tiêu:

- Container đã dừng và cần chạy lại đúng cấu hình cũ: dùng **docker start**.
- Container đang chạy nhưng cần dừng rồi chạy lại cùng cấu hình: dùng **docker restart**.
- Cần một instance mới từ image: dùng **docker run**.
- Cần tạo trước nhưng chưa chạy: dùng **docker create**, sau đó **docker start**.
- Container đang paused: dùng **docker unpause**.
- Cần đổi environment, port mapping, mount hoặc command: tạo lại container với cấu hình mới.
- Container dùng **--rm** và đã kết thúc: tạo container mới bằng **docker run**.
- Cần giữ dữ liệu qua lần xóa/tạo lại: lưu trên volume hoặc storage bền vững.
- Container start rồi thoát: kiểm tra State, ExitCode, OOMKilled và logs trước khi thử lại.
- Cần tự phục hồi sau khi tiến trình thoát: chọn restart policy phù hợp và theo dõi vòng lặp lỗi.

## Kết luận

**docker start** khởi chạy lại container object đã tồn tại, giữ nguyên ID, cấu hình lúc tạo và writable layer; tiến trình chính được chạy lại từ đầu. **docker run** tạo một container mới từ image rồi khởi chạy, vì vậy có ID và writable layer mới. **docker restart** dừng rồi khởi động lại cùng container, còn restart policy điều khiển hành vi tự động của engine. Khi cần thay đổi cấu hình nền tảng hoặc chuyển sang image mới, hãy tạo container mới và bảo đảm dữ liệu cần giữ được đặt trên volume hoặc storage có vòng đời độc lập.
