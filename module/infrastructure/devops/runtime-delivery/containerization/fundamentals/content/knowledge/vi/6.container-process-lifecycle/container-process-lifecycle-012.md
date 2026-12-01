# Exit code và cách phân biệt thoát bình thường với lỗi tiến trình

Trong chương **Chạy container và quản lý vòng đời tiến trình**, exit code là tín hiệu cơ bản để xác định tiến trình chính của container kết thúc như thế nào. Docker dùng trạng thái của tiến trình chính để ghi nhận kết quả chạy container. Người vận hành có thể dựa vào mã thoát, trạng thái kết thúc, log và thông tin sự kiện để phân biệt một tác vụ hoàn thành đúng, một ứng dụng chủ động báo lỗi, hoặc một tiến trình bị dừng ngoài dự kiến.

Đây là kiến thức quan trọng của **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Container đóng gói ứng dụng cùng các dependency, nhưng vòng đời container gắn chặt với vòng đời tiến trình chính bên trong nó. Hiểu exit code giúp thiết kế entrypoint, xử lý tín hiệu dừng, cấu hình restart policy, theo dõi lỗi và xây dựng quy trình triển khai đáng tin cậy.

## 1. Exit code là gì?

**Exit code** (mã thoát) là giá trị mà một tiến trình trả về cho hệ điều hành khi kết thúc. Trên Linux, chương trình thường trả về mã qua hàm exit hoặc kết thúc từ hàm main; shell cũng có thể đặt mã thoát bằng lệnh exit. Mã này được tiến trình cha thu nhận thông qua cơ chế wait.

Theo quy ước phổ biến:

- **0:** tiến trình hoàn thành thành công.
- **Khác 0:** tiến trình báo một trạng thái không thành công, lỗi hoặc một kết quả đặc biệt do ứng dụng quy định.

Mã khác 0 không nhất thiết có nghĩa là chương trình bị crash. Ví dụ, một lệnh tìm kiếm có thể trả mã 1 khi không tìm thấy kết quả; một công cụ so sánh có thể trả mã 1 khi hai file khác nhau. Ý nghĩa cụ thể phụ thuộc tài liệu của ứng dụng.

Ngược lại, mã 0 chỉ nói rằng tiến trình báo thành công theo quy ước của nó. Nó không chứng minh dữ liệu đã được lưu đúng, dịch vụ đã sẵn sàng nhận request hoặc toàn bộ hệ thống đáp ứng yêu cầu nghiệp vụ. Cần kết hợp exit code với log, metric, health check và kết quả nghiệp vụ.

### 1.1. Mã thoát thuộc về tiến trình nào?

Một container thường có một tiến trình chính được runtime khởi chạy. Tiến trình này thường có PID 1 trong PID namespace của container. Khi tiến trình chính kết thúc, container chuyển sang trạng thái stopped hoặc exited.

Ví dụ:

~~~bash
docker run --name job-ok alpine:3.20 sh -c 'echo "job completed"; exit 0'
~~~

Lệnh chạy shell làm tiến trình chính. Khi shell kết thúc với mã 0, container cũng kết thúc với exit code 0.

Ví dụ tác vụ thất bại có chủ đích:

~~~bash
docker run --name job-failed alpine:3.20 sh -c 'echo "validation failed"; exit 42'
~~~

Container kết thúc với mã 42. Đây là mã do lệnh trong container chủ động trả về, không phải một mã lỗi chung do Docker định nghĩa.

Nếu container chạy một supervisor hoặc shell wrapper làm PID 1, exit code của container phản ánh kết quả kết thúc của tiến trình chính đó. Một tiến trình con có thể thất bại nhưng nếu wrapper bỏ qua lỗi và trả về 0, container vẫn có thể kết thúc với mã 0. Vì vậy, entrypoint cần truyền đúng trạng thái của tiến trình con.

## 2. Docker ghi nhận exit code như thế nào?

Khi Docker Engine khởi chạy container, runtime tạo tiến trình chính theo cấu hình image và lệnh được cung cấp khi chạy. Engine theo dõi tiến trình này. Khi nó kết thúc, trạng thái container được cập nhật, trong đó có exit code và thời điểm kết thúc.

Có thể xem danh sách container đã dừng:

~~~bash
docker ps -a
~~~

Cột STATUS thường hiển thị thời gian đã thoát và mã thoát, ví dụ:

~~~text
Exited (0)  2 minutes ago
Exited (42) 1 minute ago
~~~

Để xem chính xác hơn, dùng inspect:

~~~bash
docker inspect --format '{{.State.Status}}' job-ok
docker inspect --format '{{.State.ExitCode}}' job-ok
docker inspect --format '{{.State.FinishedAt}}' job-ok
~~~

Một số trường trạng thái hữu ích:

| Trường | Ý nghĩa |
|---|---|
| State.Status | Trạng thái hiện tại, ví dụ created, running, paused, restarting hoặc exited |
| State.ExitCode | Mã thoát được ghi nhận khi tiến trình chính kết thúc |
| State.Error | Thông tin lỗi mà runtime ghi nhận trong một số trường hợp |
| State.OOMKilled | Cho biết container có được đánh dấu kết thúc do OOM hay không |
| State.FinishedAt | Thời điểm container kết thúc |
| State.StartedAt | Thời điểm container bắt đầu chạy |

Có thể đọc nhiều trường trong một lần:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.State.Error}}' job-failed
~~~

Khi dùng Docker API hoặc công cụ điều phối, các trường trạng thái tương ứng cũng có thể được dùng để tự động hóa việc phân loại và xử lý lỗi.

### 2.1. Lệnh docker wait

Lệnh **docker wait** chờ container kết thúc và in ra exit code:

~~~bash
docker wait job-ok
~~~

Lệnh này hữu ích cho script cần đợi một tác vụ chạy xong rồi lấy mã thoát. Nếu container đã kết thúc, Docker trả lại mã hiện có; nếu container còn chạy, lệnh chờ cho tới khi nó kết thúc.

Có thể lưu kết quả trong shell:

~~~bash
exit_code=$(docker wait job-failed)
echo "container exit code: $exit_code"
~~~

Lưu ý rằng mã thoát của lệnh docker wait và mã thoát của shell đang chạy script là hai khái niệm khác nhau. Script cần chủ động quyết định có thoát theo mã container hay không.

### 2.2. Lệnh docker logs

Exit code cho biết kết quả kết thúc, còn log giúp giải thích nguyên nhân:

~~~bash
docker logs job-failed
docker logs --timestamps job-failed
~~~

Log có thể cho biết ứng dụng đã xử lý tới bước nào, nhận đầu vào gì và thông báo lỗi cuối cùng. Tuy nhiên, log không phải lúc nào cũng đầy đủ: tiến trình có thể crash trước khi flush buffer, log có thể được ghi vào file nội bộ thay vì stdout/stderr, hoặc log driver có thể có chính sách lưu trữ riêng.

Ứng dụng container nên ghi log vận hành ra stdout và stderr để Docker và nền tảng có thể thu thập tập trung.

## 3. Phân biệt thoát thành công, lỗi ứng dụng và lỗi khởi chạy

Không phải mọi mã thoát khác 0 đều xuất phát từ cùng một lớp. Cần phân biệt lỗi do Docker không thể thực hiện yêu cầu, lỗi do không thể gọi chương trình, lỗi do chương trình tự trả về và lỗi do tiến trình bị kết thúc bởi tín hiệu.

### 3.1. Thoát bình thường

Một tác vụ batch hoàn thành công việc và trả mã 0. Ví dụ:

~~~bash
docker run --rm alpine:3.20 sh -c 'mkdir -p /tmp/output && echo done'
echo $?
~~~

Trong shell Linux, biến đặc biệt **$?** chứa mã thoát của lệnh vừa chạy. Nếu tác vụ hoàn thành thành công, giá trị là 0.

Container chạy ở foreground sẽ kết thúc và Docker CLI trả lại mã thoát của tiến trình trong container. Tùy chọn **--rm** yêu cầu Docker xóa container sau khi kết thúc, vì vậy cần bỏ tùy chọn này nếu muốn inspect trạng thái sau đó.

### 3.2. Lỗi do ứng dụng chủ động báo

Ứng dụng có thể phát hiện đầu vào không hợp lệ, không kết nối được dịch vụ phụ thuộc hoặc không hoàn thành một bước nghiệp vụ. Nó thường ghi thông báo vào stderr rồi trả mã khác 0.

Ví dụ:

~~~bash
docker run --name validate-job alpine:3.20 sh -c 'echo "invalid input" >&2; exit 2'
~~~

Mã 2 trong ví dụ do script lựa chọn. Một ứng dụng thực tế nên định nghĩa mã thoát nhất quán để người vận hành và hệ thống tự động có thể phân loại lỗi.

Nên phân biệt mã lỗi có thể phục hồi, chẳng hạn đầu vào chưa sẵn sàng hoặc dịch vụ tạm thời không truy cập được, với lỗi cấu hình hoặc lỗi logic cần người xử lý. Exit code có thể hỗ trợ phân loại, nhưng cần kết hợp log và ngữ cảnh.

### 3.3. Lỗi do Docker hoặc môi trường không thể khởi chạy lệnh

Lệnh docker run cũng có thể thất bại trước khi tiến trình ứng dụng chạy. Docker CLI có một số mã đặc biệt thường gặp:

| Mã | Ý nghĩa phổ biến |
|---|---|
| 125 | Lỗi thuộc về Docker daemon, CLI hoặc cách sử dụng lệnh docker run |
| 126 | Lệnh được tìm thấy nhưng không thể thực thi |
| 127 | Không tìm thấy lệnh được yêu cầu |

Ví dụ lệnh không tồn tại trong image:

~~~bash
docker run --rm alpine:3.20 command-does-not-exist
~~~

Shell thường trả mã 127 khi không tìm thấy command. Với lệnh không thể thực thi do quyền hoặc định dạng, mã 126 thường được dùng.

Ví dụ lỗi tham số hoặc không thể tạo container có thể khiến Docker CLI trả 125. Hãy đọc thông báo stderr để biết lỗi xảy ra ở lớp Docker hay trong chương trình.

Các mã 125, 126 và 127 là quy ước đặc biệt của lệnh docker run trong những tình huống tương ứng. Một ứng dụng hoàn toàn có thể tự trả về cùng giá trị đó. Vì vậy, chỉ nhìn một con số mà không xem log và trạng thái container là chưa đủ để xác định nguyên nhân.

## 4. Tiến trình kết thúc bởi signal

Trên Linux, tiến trình có thể kết thúc do nhận tín hiệu từ kernel hoặc tiến trình khác. Đây là tình huống khác với việc ứng dụng gọi exit để trả mã.

Một số tín hiệu thường gặp:

| Signal | Số thường dùng trên Linux | Ý nghĩa |
|---|---:|---|
| SIGTERM | 15 | Yêu cầu tiến trình kết thúc có kiểm soát |
| SIGKILL | 9 | Buộc tiến trình kết thúc, không thể bắt hoặc xử lý |
| SIGINT | 2 | Thường phát sinh khi người dùng nhấn Ctrl+C trong terminal |
| SIGQUIT | 3 | Yêu cầu kết thúc và có thể tạo core dump tùy cấu hình |

Theo quy ước phổ biến của shell, khi tiến trình kết thúc do signal có số N, mã thoát được biểu diễn là **128 + N**. Vì vậy:

- SIGTERM (15) thường xuất hiện dưới mã 143.
- SIGKILL (9) thường xuất hiện dưới mã 137.
- SIGINT (2) thường xuất hiện dưới mã 130.

Đây là quy ước biểu diễn thường thấy ở shell và công cụ container; không nên xem mã số này là bằng chứng duy nhất về nguyên nhân. Một ứng dụng có thể tự gọi exit với mã 137 hoặc 143. Muốn xác định chính xác, hãy xem trạng thái OOMKilled, log, sự kiện runtime và hành động của hệ thống quản lý container.

### 4.1. Docker stop và thời gian grace period

Khi chạy:

~~~bash
docker stop web-demo
~~~

Docker thường gửi SIGTERM tới tiến trình chính của container, chờ một khoảng thời gian grace period, rồi gửi SIGKILL nếu tiến trình chưa kết thúc. Thời gian chờ mặc định có thể được cấu hình và thay đổi bằng tùy chọn timeout.

Có thể chỉ định thời gian chờ:

~~~bash
docker stop --time 20 web-demo
~~~

Một ứng dụng xử lý SIGTERM đúng cách có thể ngừng nhận công việc mới, hoàn tất request đang xử lý, flush dữ liệu và tự thoát. Mã thoát khi đó phụ thuộc cách ứng dụng kết thúc. Nếu nó bị buộc dừng bằng SIGKILL sau timeout, mã thường là 137.

Đối với dịch vụ production, cần đặt thời gian grace period phù hợp với thời gian hoàn tất công việc. Nếu thời gian quá ngắn, quá trình shutdown có thể bị cắt giữa chừng; nếu quá dài, quá trình triển khai hoặc thay thế instance có thể kéo dài.

### 4.2. OOM kill và mã 137

Nếu container vượt giới hạn memory hoặc host thiếu bộ nhớ, kernel có thể kích hoạt OOM killer để dừng tiến trình. Khi tiến trình bị SIGKILL, mã thoát thường thấy là 137.

Tuy nhiên, 137 không chứng minh chắc chắn đã xảy ra OOM. Tiến trình cũng có thể bị người quản trị hoặc một công cụ khác gửi SIGKILL. Hãy kiểm tra trường OOMKilled:

~~~bash
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' web-demo
~~~

Nếu OOMKilled là true, Docker đã ghi nhận container bị kết thúc do OOM. Có thể tiếp tục kiểm tra giới hạn memory đã cấu hình, mức dùng tài nguyên, log kernel và sự kiện trên host.

Một số lệnh hỗ trợ:

~~~bash
docker stats
docker inspect web-demo
docker events --filter container=web-demo
~~~

Trong môi trường có systemd, có thể xem log kernel hoặc log hệ thống theo quyền được cấp. Không phải mọi môi trường Docker Desktop đều cho phép đọc trực tiếp log kernel từ distro WSL của người dùng.

## 5. Vai trò của PID 1 và ENTRYPOINT

Docker thường chạy tiến trình được cấu hình làm lệnh chính của container. Tiến trình này là PID 1 trong PID namespace của container. Khi PID 1 kết thúc, container kết thúc, ngay cả khi một tiến trình khác vẫn còn chạy trong một số cấu trúc tiến trình không được quản lý đúng cách.

Điều này khiến cách viết ENTRYPOINT và CMD ảnh hưởng trực tiếp tới việc nhận tín hiệu và mã thoát.

### 5.1. Dùng exec form

Dockerfile có thể khai báo:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Dạng JSON array này khởi chạy chương trình trực tiếp làm tiến trình chính. Tín hiệu gửi tới container có thể được chuyển tới ứng dụng chính theo cơ chế runtime.

Nếu dùng shell form:

~~~dockerfile
ENTRYPOINT java -jar /app/app.jar
~~~

Docker khởi chạy qua shell. Khi đó shell có thể trở thành PID 1 và ứng dụng là tiến trình con. Nếu shell không chuyển tiếp tín hiệu hoặc không chờ tiến trình con đúng cách, ứng dụng có thể không nhận SIGTERM như mong đợi và shutdown không sạch.

### 5.2. Shell wrapper phải dùng exec

Một entrypoint script có thể cần chuẩn bị cấu hình trước khi chạy ứng dụng:

~~~sh
#!/bin/sh
set -eu

echo "Preparing application"
exec java -jar /app/app.jar
~~~

Lệnh **exec** thay thế shell bằng tiến trình Java. Nhờ đó ứng dụng trở thành tiến trình chính và nhận tín hiệu trực tiếp hơn.

Nếu bỏ exec:

~~~sh
#!/bin/sh
java -jar /app/app.jar
~~~

shell vẫn có thể tồn tại làm tiến trình cha. Việc chuyển tiếp signal và chờ tiến trình con phụ thuộc cách script được viết. Cần chủ động xử lý signal, chờ child process và trả đúng mã thoát nếu wrapper phải tiếp tục làm PID 1.

### 5.3. Dùng init nhỏ khi cần quản lý tiến trình con

Một số container chạy nhiều tiến trình con hoặc chương trình tạo ra nhiều child process. Tiến trình PID 1 cần thu hồi tiến trình con đã kết thúc để tránh zombie process và cần xử lý tín hiệu phù hợp.

Docker có tùy chọn:

~~~bash
docker run --init nginx
~~~

Tùy chọn **--init** chạy một init process nhỏ làm PID 1 để hỗ trợ forward signal và reap zombie process. Nó không thay thế supervisor cho các ứng dụng cần quản lý nhiều dịch vụ, và cũng không tự bảo đảm ứng dụng xử lý shutdown đúng nghiệp vụ.

Với mô hình một dịch vụ chính trong mỗi container, thường nên để ứng dụng chính làm PID 1 thông qua exec form hoặc exec trong wrapper.

## 6. Exit code và restart policy

Restart policy quyết định Docker có thử khởi động lại container sau khi tiến trình kết thúc hay không. Nó không thay đổi ý nghĩa của exit code đã ghi nhận cho một lần chạy.

Các chính sách thường gặp:

| Policy | Hành vi |
|---|---|
| no | Không tự động restart; đây là mặc định |
| on-failure | Restart khi container kết thúc với mã khác 0 |
| on-failure:N | Restart khi thất bại, tối đa số lần được chỉ định |
| always | Luôn restart khi container kết thúc, theo quy tắc của Docker |
| unless-stopped | Restart khi Docker daemon hoặc host khởi động lại, trừ khi container đã được dừng có chủ đích |

Ví dụ:

~~~bash
docker run -d \
  --name worker \
  --restart on-failure:5 \
  example/worker:1.0
~~~

Nếu tiến trình kết thúc với mã khác 0, Docker có thể thử khởi động lại theo policy. Việc retry hữu ích cho lỗi tạm thời, nhưng có thể tạo vòng lặp restart nếu nguyên nhân là cấu hình sai, dependency không tồn tại hoặc lỗi logic.

Kiểm tra trạng thái restart:

~~~bash
docker inspect --format '{{.State.Status}} {{.RestartCount}} {{.State.ExitCode}}' worker
~~~

Khi container đang ở trạng thái restarting, exit code có thể phản ánh lần chạy gần nhất đã kết thúc. Cần xem thêm restart count, log theo từng lần khởi động và thời điểm để hiểu chu kỳ lỗi.

Restart policy không phải health check. Một container có thể đang chạy nhưng ứng dụng bên trong không đáp ứng request; khi đó trạng thái tiến trình vẫn là running. Health check là cơ chế riêng để đánh giá trạng thái ứng dụng.

## 7. Exit code, health check và trạng thái ứng dụng

Exit code chỉ có khi tiến trình kết thúc. Health check đánh giá tình trạng ứng dụng trong lúc container còn chạy.

Ví dụ Dockerfile:

~~~dockerfile
FROM nginx:stable

HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD curl -f http://localhost/ || exit 1
~~~

Docker chạy lệnh health check theo chu kỳ và cập nhật trạng thái như starting, healthy hoặc unhealthy. Một health check thất bại không mặc định làm tiến trình chính kết thúc và cũng không tự động restart container trong Docker Engine thông thường.

Vì vậy, cần phân biệt:

| Quan sát | Ý nghĩa |
|---|---|
| Running, healthy | Tiến trình chính còn chạy và health check thành công |
| Running, unhealthy | Tiến trình chính còn chạy nhưng health check thất bại |
| Exited (0) | Tiến trình chính kết thúc và báo thành công |
| Exited (khác 0) | Tiến trình chính kết thúc với trạng thái không thành công hoặc mã ứng dụng quy định |
| Restarting | Docker đang thực hiện chính sách khởi động lại |
| Created | Container đã tạo nhưng tiến trình chưa chạy thành công |

Một ứng dụng có thể hoàn thành công việc batch rồi thoát mã 0. Đây là hành vi đúng dù container không còn ở trạng thái running. Ngược lại, một API server thường phải tiếp tục chạy; nếu nó thoát mã 0 bất ngờ, vẫn cần điều tra vì dịch vụ đã ngừng phục vụ.

## 8. Thiết kế mã thoát rõ ràng cho ứng dụng

Mã thoát nên có quy ước nhất quán và được ghi trong tài liệu vận hành. Không nên sử dụng quá nhiều giá trị tùy tiện khiến hệ thống giám sát không thể phân loại.

Một quy ước minh họa cho worker:

| Mã | Ý nghĩa ứng dụng |
|---:|---|
| 0 | Hoàn thành công việc |
| 2 | Đầu vào không hợp lệ |
| 10 | Cấu hình bắt buộc bị thiếu |
| 20 | Không kết nối được dependency sau các lần retry |
| 30 | Lỗi xử lý dữ liệu |
| 40 | Lỗi không thể phục hồi |

Đây là quy ước ví dụ do ứng dụng tự định nghĩa, không phải mã chuẩn của Docker hoặc Linux. Cần chọn mã phù hợp với ứng dụng và tránh xung đột với cách gọi chương trình, shell hoặc công cụ điều phối.

Khi thiết kế mã thoát:

- Trả 0 khi công việc đã hoàn thành theo đúng tiêu chí thành công.
- Trả mã khác 0 khi kết quả không đạt yêu cầu.
- Ghi thông tin lỗi có thể hành động vào stderr hoặc log tập trung.
- Không để lỗi của tiến trình con bị wrapper bỏ qua.
- Phân biệt lỗi đầu vào, lỗi cấu hình, lỗi dependency và lỗi nội bộ.
- Chỉ retry lỗi có khả năng phục hồi; lỗi cấu hình cố định thường cần sửa nguyên nhân.
- Tránh ghi secret, token hoặc dữ liệu nhạy cảm vào log lỗi.

Đối với ứng dụng server, cần định nghĩa rõ hành vi khi nhận SIGTERM: ngừng nhận kết nối mới, hoàn tất request đang xử lý, đóng kết nối dependency, flush log và kết thúc trong thời gian cho phép.

## 9. Quy trình điều tra khi container thoát ngoài dự kiến

Khi container kết thúc, đừng chỉ nhìn mã thoát rồi kết luận. Hãy thu thập bằng chứng theo thứ tự để phân biệt lỗi ứng dụng, lỗi môi trường và tín hiệu hệ thống.

### Bước 1: Xác nhận trạng thái và exit code

~~~bash
docker ps -a --filter name=worker
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}} {{.State.Error}}' worker
~~~

Kiểm tra container đã exited hay đang restarting. Ghi nhận exit code, cờ OOMKilled và thông báo lỗi runtime.

### Bước 2: Đọc log

~~~bash
docker logs --timestamps --tail 200 worker
~~~

Tìm lỗi đầu tiên, thay vì chỉ đọc dòng cuối. Lỗi cuối có thể là hệ quả sau khi một dependency hoặc cấu hình đã thất bại từ trước.

### Bước 3: Kiểm tra cấu hình khởi chạy

~~~bash
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' worker
docker inspect --format '{{json .HostConfig.RestartPolicy}}' worker
~~~

Xác nhận executable, tham số, environment, user và restart policy có đúng với mục tiêu không. Nếu image có wrapper script, kiểm tra script có dùng exec và truyền đúng mã thoát không.

### Bước 4: Kiểm tra tài nguyên và sự kiện

~~~bash
docker stats --no-stream
docker events --since 30m --filter container=worker
~~~

Nếu nghi OOM, kiểm tra OOMKilled, memory limit, mức sử dụng và log host. Nếu nghi PID limit, kiểm tra số task và giới hạn PIDs. Nếu nghi CPU throttling, xem quota và số liệu CPU.

### Bước 5: Tái hiện trong môi trường có kiểm soát

Chạy lại cùng image và cấu hình trong môi trường thử nghiệm. Ghi nhận image digest, command, environment cần thiết và dependency. Tránh thử lại trực tiếp với dữ liệu production nếu hành động có thể ghi hoặc thay đổi dữ liệu.

### Bước 6: Sửa nguyên nhân và xác minh

Sau khi sửa, chạy lại test phù hợp. Xác nhận tiến trình kết thúc với mã mong đợi hoặc duy trì trạng thái running theo loại workload. Với server, kiểm tra health check và khả năng nhận request; với batch job, kiểm tra cả mã thoát lẫn kết quả đầu ra.

## 10. Bài thực hành: đọc và phân loại exit code

Bài thực hành sử dụng Alpine để tạo ba container kết thúc với các trạng thái khác nhau. Các lệnh giả định đang chạy trong shell Linux hoặc terminal hỗ trợ cú pháp tương ứng.

### 10.1. Tác vụ thành công

~~~bash
docker run --name exit-success alpine:3.20 sh -c 'echo "completed"; exit 0'
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exit-success
docker logs exit-success
~~~

Kết quả mong đợi là trạng thái exited và exit code 0.

### 10.2. Tác vụ báo lỗi ứng dụng

~~~bash
docker run --name exit-error alpine:3.20 sh -c 'echo "input invalid" >&2; exit 2'
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exit-error
docker logs exit-error
~~~

Kết quả mong đợi là exit code 2 và log có thông báo lỗi do script ghi ra stderr.

### 10.3. Tác vụ bị kết thúc bằng SIGTERM

Chạy một tiến trình chờ tín hiệu:

~~~bash
docker run -d --name signal-demo alpine:3.20 sh -c 'trap "echo received TERM; exit 0" TERM; while :; do sleep 1; done'
~~~

Sau đó yêu cầu dừng container:

~~~bash
docker stop --time 10 signal-demo
docker inspect --format '{{.State.ExitCode}} {{.State.OOMKilled}}' signal-demo
docker logs signal-demo
~~~

Nếu shell nhận và xử lý SIGTERM theo trap, nó có thể thoát với mã 0. Kết quả cụ thể phụ thuộc cách shell và tiến trình con xử lý tín hiệu; bài tập giúp quan sát rằng shutdown có kiểm soát có thể khác với việc bị buộc kết thúc bằng SIGKILL.

### 10.4. Dọn container thử nghiệm

~~~bash
docker rm exit-success exit-error signal-demo
~~~

Các container đã kết thúc nên có thể xóa sau khi đã thu thập trạng thái và log. Nếu muốn giữ kết quả để so sánh, chỉ xóa sau khi hoàn thành phần quan sát.

## 11. Những nhầm lẫn thường gặp

**Mã khác 0 luôn có nghĩa là crash.** Ứng dụng có thể dùng mã khác 0 để biểu thị không tìm thấy kết quả, dữ liệu không hợp lệ hoặc một nhánh nghiệp vụ không thành công. Hãy đọc quy ước của chương trình.

**Mã 137 luôn có nghĩa là OOM.** Mã này thường tương ứng SIGKILL theo quy ước 128 + signal, nhưng tiến trình cũng có thể bị kill thủ công. Kiểm tra OOMKilled và log hệ thống.

**Container running nghĩa là ứng dụng khỏe.** Tiến trình chính có thể còn sống nhưng ứng dụng không nhận request hoặc không truy cập được dependency. Dùng health check và kiểm tra nghiệp vụ.

**Health check unhealthy đồng nghĩa container đã thoát.** Health check là trạng thái riêng. Container có thể vẫn running dù health check thất bại.

**docker stop luôn tạo exit code 143.** 143 thường xuất hiện khi tiến trình kết thúc do SIGTERM mà không chuyển thành mã ứng dụng khác. Nếu ứng dụng bắt SIGTERM và thoát bình thường, mã có thể là 0.

**Docker restart policy sửa được lỗi ứng dụng.** Restart policy chỉ thử chạy lại container theo điều kiện cấu hình. Nếu lỗi lặp lại do cấu hình sai hoặc dependency không tồn tại, container có thể restart liên tục.

**Tiến trình con thất bại thì container chắc chắn có mã lỗi.** Nếu PID 1 hoặc wrapper không truyền mã thoát của child process, container có thể báo thành công dù công việc con thất bại.

## 12. Checklist vận hành

Khi thiết kế hoặc điều tra container, hãy xác nhận:

- [ ] Đã xác định tiến trình nào làm PID 1.
- [ ] ENTRYPOINT và CMD khởi chạy đúng executable, tham số.
- [ ] Shell wrapper dùng exec hoặc xử lý signal và child process đúng cách.
- [ ] Ứng dụng có quy ước exit code rõ ràng.
- [ ] Log được ghi ra stdout/stderr và có đủ ngữ cảnh để điều tra.
- [ ] Exit code được đối chiếu với OOMKilled, Error, FinishedAt và sự kiện runtime.
- [ ] Đã phân biệt lỗi ứng dụng với lỗi khởi chạy của Docker.
- [ ] Shutdown grace period đủ cho ứng dụng hoàn tất công việc.
- [ ] Restart policy phù hợp với loại workload và cách phục hồi.
- [ ] Health check được dùng để đánh giá sức khỏe ứng dụng khi tiến trình còn chạy.
- [ ] Tác vụ batch được đánh giá bằng cả exit code và kết quả đầu ra.
- [ ] Không đưa secret hoặc dữ liệu nhạy cảm vào log khi báo lỗi.

## 13. Kết luận

Exit code là tín hiệu cho biết tiến trình chính của container kết thúc với kết quả nào. Mã 0 thường biểu thị thành công, mã khác 0 biểu thị lỗi hoặc trạng thái do ứng dụng quy định, còn các mã như 137 và 143 thường liên quan đến SIGKILL và SIGTERM theo quy ước shell. Docker cũng có các mã đặc biệt cho lỗi khởi chạy lệnh, vì vậy cần phân biệt kết quả của ứng dụng với lỗi từ Docker CLI hoặc runtime.

Để điều tra chính xác, hãy kết hợp exit code với trạng thái container, log, cấu hình ENTRYPOINT/CMD, OOMKilled, sự kiện và số liệu tài nguyên. Thiết kế PID 1 và shutdown handler đúng cách giúp ứng dụng nhận tín hiệu, kết thúc có kiểm soát và trả về mã thoát đáng tin cậy. Khi kết hợp với restart policy và health check được cấu hình phù hợp, đội vận hành có thể phát hiện lỗi, phân loại nguyên nhân và quản lý vòng đời container nhất quán hơn.
