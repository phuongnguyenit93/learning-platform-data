# Xóa container và lựa chọn tự xóa sau khi kết thúc bằng tùy chọn rm

Khi một container hoàn thành công việc, nó có thể ở trạng thái **exited** nhưng đối tượng container vẫn còn trong Docker Engine. Đối tượng này giữ metadata, cấu hình lúc tạo và writable layer để người vận hành có thể xem log, kiểm tra exit code hoặc khởi động lại. Khi không còn cần giữ đối tượng đó, có thể xóa bằng **docker rm**. Với tác vụ ngắn, có thể yêu cầu Docker tự xóa container sau khi tiến trình chính kết thúc bằng tùy chọn **--rm** của **docker run**.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này giải thích vòng đời sau khi tiến trình kết thúc, cách xóa container thủ công hoặc tự động, ảnh hưởng đến writable layer và volume, cũng như cách chọn phương án dọn dẹp phù hợp với từng loại workload.

## 1. Phân biệt dừng container và xóa container

**Dừng** và **xóa** là hai thao tác khác nhau:

- **docker stop** yêu cầu tiến trình chính kết thúc. Container chuyển sang trạng thái exited, nhưng đối tượng container và writable layer vẫn còn.
- **docker rm** xóa một container đã dừng khỏi Docker Engine. Đối tượng container và writable layer của nó bị loại bỏ.
- **docker run --rm** tạo và chạy container mới, sau đó tự xóa đối tượng container khi tiến trình chính kết thúc.

| Sau thao tác | Đối tượng container | Writable layer | Có thể start lại? |
|---|---|---|---|
| **docker stop** | Còn, trạng thái exited | Còn | Có |
| **docker rm** | Bị xóa | Bị xóa | Không |
| **docker run --rm** sau khi tiến trình kết thúc | Tự động bị xóa | Bị xóa | Không |
| **docker run** không có **--rm** sau khi tiến trình kết thúc | Còn, trạng thái exited | Còn | Có |

Image nguồn không bị xóa khi xóa container. Nhiều container có thể được tạo từ cùng một image; xóa một container không làm thay đổi image hoặc các container khác.

## 2. Kiểm tra container trước khi xóa

Liệt kê container đang chạy:

~~~bash
docker ps
~~~

Liệt kê cả container đã dừng:

~~~bash
docker ps -a
~~~

Lọc container theo tên:

~~~bash
docker ps -a --filter name=batch-job
~~~

Trước khi xóa, kiểm tra ID, trạng thái, thời điểm kết thúc, exit code và mount:

~~~bash
docker inspect --format \
  'name={{.Name}} id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}}' \
  batch-job

docker inspect --format '{{json .Mounts}}' batch-job
~~~

Nếu cần lưu lại thông tin để điều tra, đọc log trước khi xóa:

~~~bash
docker logs --timestamps --tail 200 batch-job
~~~

Sau khi container bị xóa, không thể tiếp tục dùng **docker logs**, **docker inspect** hoặc **docker start** trên đối tượng đó. Vì vậy, với container phục vụ production hoặc tác vụ cần kiểm toán, hãy thu thập log và metadata cần thiết trước khi xóa.

## 3. Xóa container đã dừng bằng docker rm

Lệnh cơ bản:

~~~bash
docker rm batch-job
~~~

Có thể dùng container ID thay cho tên:

~~~bash
docker rm 7f3a1c2d4e5f
~~~

Lệnh chỉ xóa container đã dừng. Nếu container vẫn đang chạy, Docker từ chối thao tác và yêu cầu dừng container trước. Quy trình thông thường:

~~~bash
docker stop --time 10 batch-job
docker rm batch-job
~~~

**docker stop** gửi tín hiệu dừng mềm, mặc định là SIGTERM, chờ trong khoảng grace period rồi mới gửi SIGKILL nếu tiến trình chưa thoát. Cách này cho ứng dụng cơ hội đóng kết nối, flush dữ liệu và hoàn tất công việc trước khi đối tượng bị xóa.

Sau khi xóa thành công, tên container được giải phóng để có thể dùng lại:

~~~bash
docker run --name batch-job alpine:3.20 echo "new instance"
~~~

Lệnh trên tạo một container mới có tên **batch-job**. Container mới có ID và writable layer mới, dù dùng lại tên của container vừa xóa.

## 4. Xóa cưỡng bức container đang chạy

Nếu cần xóa container đang chạy ngay, Docker cung cấp tùy chọn **-f**:

~~~bash
docker rm -f web-api
~~~

Thao tác này buộc dừng tiến trình đang chạy bằng SIGKILL rồi xóa container. Tiến trình không có cơ hội xử lý tín hiệu kết thúc mềm như khi dùng docker stop. Các bước dọn dẹp ở cấp ứng dụng, chẳng hạn flush dữ liệu trong bộ nhớ hoặc đóng giao dịch, có thể không hoàn tất.

Chỉ dùng force removal khi đã xác định có thể kết thúc cưỡng bức tiến trình, ví dụ container thử nghiệm bị treo hoặc một đối tượng cần giải phóng khẩn cấp. Với dịch vụ đang phục vụ người dùng, ưu tiên **docker stop** rồi **docker rm** sau khi đã xác nhận trạng thái.

Nếu container được quản lý bởi một hệ thống điều phối hoặc công cụ triển khai khác, hãy dùng cơ chế của hệ thống đó để xóa workload. Xóa trực tiếp bằng Docker CLI có thể khiến trạng thái thực tế lệch với trạng thái mà bộ điều khiển mong muốn.

## 5. Tùy chọn -v và vòng đời volume

Container có thể sử dụng các kiểu lưu trữ thường gặp:

- **Writable layer:** lớp ghi thuộc container, bị xóa cùng container.
- **Anonymous volume:** volume không có tên do người dùng chỉ định; có vòng đời độc lập với writable layer.
- **Named volume:** volume có tên rõ ràng, được quản lý riêng trong Docker Engine.
- **Bind mount:** một đường dẫn cụ thể trên host được gắn vào container.

Tùy chọn **-v** của **docker rm** yêu cầu xóa các anonymous volume được gắn với container:

~~~bash
docker rm -v batch-job
~~~

Tùy chọn này không xóa named volume. Named volume có thể được dùng chung giữa nhiều container và cần được quản lý riêng bằng lệnh volume. Bind mount cũng không bị docker rm xóa; dữ liệu vẫn nằm ở đường dẫn nguồn trên host.

Ví dụ:

~~~bash
docker volume create reports-data
docker run --name report-job \
  -v reports-data:/data \
  -v "$PWD/output:/output" \
  alpine:3.20 sh -c 'echo done > /data/status.txt; echo report > /output/report.txt'
~~~

Trong ví dụ, **reports-data** là named volume và thư mục **output** trên host được bind mount vào container. Khi xóa container:

~~~bash
docker rm report-job
~~~

Named volume và dữ liệu trong bind mount vẫn còn. Nếu muốn xóa named volume, cần thực hiện riêng và chỉ sau khi xác nhận không còn container nào cần dữ liệu:

~~~bash
docker volume rm reports-data
~~~

Không nhầm **docker rm -v** với thao tác xóa mọi dữ liệu gắn với container. Nó không xóa named volume hoặc thư mục nguồn của bind mount.

## 6. Tự xóa container khi kết thúc bằng docker run --rm

Với một tác vụ ngắn, có thể thêm **--rm** để Docker tự xóa container sau khi tiến trình chính kết thúc:

~~~bash
docker run --rm alpine:3.20 echo "task completed"
~~~

Khi lệnh echo kết thúc, container chuyển sang trạng thái kết thúc và Docker tự dọn đối tượng container cùng writable layer. Không cần chạy thêm **docker rm**.

Tùy chọn này hữu ích cho:

- Lệnh tiện ích chỉ cần chạy một lần.
- Job batch xử lý đầu vào rồi kết thúc.
- Container dùng để kiểm tra nhanh image hoặc môi trường.
- Công cụ build/test chạy trong CI rồi thoát.
- Shell hoặc môi trường tạm chỉ dùng cho một phiên làm việc.

Ví dụ chạy shell tương tác và tự xóa khi thoát:

~~~bash
docker run --rm -it alpine:3.20 sh
~~~

Khi gõ **exit** hoặc kết thúc shell, container được xóa. Image **alpine:3.20** vẫn còn trong kho cục bộ.

Có thể dùng chế độ detached:

~~~bash
docker run -d --rm --name temporary-worker alpine:3.20 \
  sh -c 'sleep 5; echo finished'
~~~

Container chạy nền và tự bị xóa sau khi lệnh kết thúc. Nếu kiểm tra sau khi tác vụ đã hoàn tất, container có thể không còn xuất hiện trong **docker ps -a** vì đã được dọn tự động.

## 7. --rm ảnh hưởng đến log, trạng thái và khả năng chạy lại

Khi container được tự động xóa:

- Container ID không còn được Docker Engine quản lý như một đối tượng có thể inspect.
- Writable layer bị loại bỏ.
- Có thể mất khả năng đọc log qua **docker logs** sau khi đối tượng đã bị xóa.
- Không thể dùng **docker start** để chạy lại chính container đó.
- Image vẫn tồn tại và có thể dùng để tạo container mới.
- Anonymous volume gắn với container được tự động xóa cùng container; named volume vẫn tồn tại.

Với lệnh chạy foreground, stdout/stderr được gửi về terminal nên người dùng vẫn thấy kết quả trước khi container bị xóa:

~~~bash
docker run --rm alpine:3.20 sh -c 'echo step-1; echo step-2'
~~~

Với container chạy nền, cần chủ động thu thập log trong lúc nó còn tồn tại hoặc gửi log đến hệ thống tập trung:

~~~bash
docker run -d --rm --name short-job alpine:3.20 \
  sh -c 'echo started; sleep 3; echo finished'

docker logs short-job
~~~

Lệnh logs chỉ hoạt động khi container còn tồn tại. Nếu job kết thúc và bị xóa trước khi lệnh logs chạy, cần dựa vào hệ thống log tập trung hoặc thiết kế job để ghi kết quả vào volume hay dịch vụ lưu trữ phù hợp.

Nếu cần xem exit code sau khi tác vụ hoàn tất, có thể chạy foreground và lấy mã thoát của lệnh Docker từ shell gọi nó. Với job nền tự xóa, nên gửi trạng thái kết quả đến một hệ thống quan sát hoặc ghi vào storage bền vững trước khi tiến trình kết thúc.

## 8. --rm và restart policy

Restart policy yêu cầu Docker giữ và quản lý container để có thể khởi động lại khi tiến trình thoát hoặc daemon khởi động lại. Trong khi đó, **--rm** yêu cầu xóa container sau khi tiến trình kết thúc. Hai cơ chế này có mục tiêu trái ngược và Docker không cho kết hợp **--rm** với tùy chọn **--restart** trong cùng lệnh run.

Ví dụ restart policy cho dịch vụ chạy lâu dài:

~~~bash
docker run -d --name api-service \
  --restart unless-stopped \
  my-api:1.0
~~~

Ví dụ job chạy một lần và tự xóa:

~~~bash
docker run --rm my-api:1.0 run-migration
~~~

Hãy chọn theo vòng đời workload:

| Loại workload | Cách chạy phù hợp |
|---|---|
| API hoặc worker chạy liên tục | Giữ container, dùng restart policy và giám sát |
| Job xử lý một lần rồi kết thúc | Dùng **docker run --rm** nếu không cần giữ container để điều tra |
| Job cần giữ trạng thái exited để xem log/exit code | Dùng docker run không có --rm, sau đó xóa thủ công khi đã thu thập thông tin |
| Tác vụ có dữ liệu cần giữ | Dùng volume hoặc storage bền vững, dù container có tự xóa hay không |

## 9. --rm không xóa image hoặc dữ liệu trong named volume

Một nhầm lẫn phổ biến là cho rằng tự xóa container sẽ xóa toàn bộ tài nguyên liên quan. Thực tế, vòng đời của image, container và volume khác nhau:

| Tài nguyên | Khi container bị xóa hoặc tự xóa |
|---|---|
| Container metadata và ID | Bị xóa |
| Writable layer | Bị xóa |
| Image | Vẫn còn |
| Anonymous volume liên kết | Được xóa khi dùng cơ chế auto-remove; với docker rm thủ công cần tùy chọn -v |
| Named volume | Vẫn còn |
| Bind mount source trên host | Vẫn còn |
| Dữ liệu ở database hoặc object storage bên ngoài | Không bị ảnh hưởng bởi việc xóa container |

Nếu một job ghi dữ liệu quan trọng vào writable layer rồi chạy với **--rm**, dữ liệu đó sẽ mất khi job kết thúc. Hãy ghi vào named volume, bind mount hoặc dịch vụ lưu trữ bên ngoài trước khi tiến trình thoát.

Ví dụ dùng named volume với container tự xóa:

~~~bash
docker volume create job-results

docker run --rm -v job-results:/results alpine:3.20 \
  sh -c 'date > /results/completed-at.txt'

docker run --rm -v job-results:/results alpine:3.20 \
  cat /results/completed-at.txt
~~~

Container được xóa sau mỗi lần chạy, nhưng volume **job-results** vẫn giữ tệp. Có thể xóa volume riêng sau khi dữ liệu không còn cần thiết:

~~~bash
docker volume rm job-results
~~~

## 10. Dọn dẹp nhiều container một cách có kiểm soát

Để xóa một nhóm container đã dừng, trước hết liệt kê và kiểm tra danh sách:

~~~bash
docker ps -a --filter status=exited
~~~

Nếu đã xác nhận đúng các container cần xóa, có thể dùng:

~~~bash
docker container prune
~~~

Lệnh này xóa tất cả container đã dừng mà Docker Engine cho là đủ điều kiện, không chỉ container của một ứng dụng cụ thể. Docker thường yêu cầu xác nhận trước khi thực hiện. Có thể dùng filter theo thời gian hoặc label để thu hẹp phạm vi:

~~~bash
docker container prune --filter "until=24h"
docker container prune --filter "label=temporary"
~~~

Hãy kiểm tra cú pháp filter và label theo phiên bản Docker đang sử dụng. Nếu cần xóa chính xác một số container, dùng tên hoặc ID cụ thể với **docker rm** thay vì prune toàn cục.

Lệnh **docker system prune** có phạm vi rộng hơn container prune và có thể dọn thêm tài nguyên khác như network không dùng hoặc build cache; không dùng nếu mục tiêu chỉ là xóa một container. Tránh thêm tùy chọn xóa volume khi chưa kiểm tra dữ liệu cần giữ.

## 11. Ví dụ quy trình chọn xóa thủ công hay tự xóa

### Trường hợp A: Job ngắn, không cần giữ container

~~~bash
docker run --rm alpine:3.20 sh -c 'echo start; do-work; echo complete'
~~~

Khi tiến trình kết thúc, container và writable layer được dọn. Nếu cần kết quả, hãy để chương trình ghi ra stdout hoặc storage bền vững.

### Trường hợp B: Cần điều tra container sau khi thoát

~~~bash
docker run --name diagnostic-job alpine:3.20 sh -c 'do-work'
~~~

Sau khi container kết thúc, kiểm tra:

~~~bash
docker inspect diagnostic-job
docker logs diagnostic-job
~~~

Khi đã thu thập exit code, log và metadata, xóa container:

~~~bash
docker rm diagnostic-job
~~~

### Trường hợp C: Container đang chạy cần được dọn

~~~bash
docker stop --time 15 old-worker
docker rm old-worker
~~~

Dùng stop để tiến trình có thời gian hoàn tất rồi xóa đối tượng. Chỉ dùng **docker rm -f** khi chấp nhận kết thúc cưỡng bức.

## 12. Những lỗi thường gặp

| Thông báo hoặc tình huống | Nguyên nhân | Cách xử lý |
|---|---|---|
| Cannot remove a running container | Container vẫn đang chạy | Dùng docker stop rồi docker rm, hoặc -f nếu chấp nhận SIGKILL |
| No such container | Tên hoặc ID không tồn tại; container có thể đã tự xóa | Kiểm tra docker ps -a và tên/ID chính xác |
| Tên container đã được sử dụng | Container cũ vẫn tồn tại, có thể ở trạng thái exited | Xóa container cũ hoặc chọn tên mới |
| Không còn đọc được log sau job | Container đã được xóa bởi --rm | Thu thập log trước khi kết thúc hoặc gửi log tập trung |
| Dữ liệu biến mất sau auto-remove | Dữ liệu chỉ nằm trong writable layer hoặc anonymous volume | Ghi dữ liệu cần giữ vào named volume, bind mount hoặc storage ngoài |
| Named volume vẫn còn sau docker rm -v | -v không xóa named volume | Kiểm tra và xóa volume riêng khi an toàn |
| Không thể start container đã chạy với --rm | Container đã tự xóa sau khi thoát | Dùng docker run để tạo instance mới |

## 13. Checklist trước khi xóa container

Trước khi chạy **docker rm**, **docker rm -f** hoặc chọn **--rm**, hãy kiểm tra:

- Container có còn chạy hay đã exited?
- Có cần giữ log, exit code, inspect metadata hoặc writable layer để điều tra không?
- Có dữ liệu nào chỉ nằm trong writable layer sẽ mất khi xóa không?
- Anonymous volume, named volume và bind mount đã được phân biệt rõ chưa?
- Job có cần giữ đối tượng để chạy lại bằng docker start không?
- Tự xóa có phù hợp với yêu cầu theo dõi và kiểm toán không?
- Có restart policy đang được yêu cầu cho workload chạy lâu dài không?
- Lệnh dọn dẹp có giới hạn đúng container mục tiêu không?
- Image và volume cần dùng lại có còn được giữ sau khi xóa container không?

## Kết luận

**docker rm** xóa đối tượng container đã dừng; **docker rm -f** buộc kết thúc container đang chạy rồi xóa nó; **docker rm -v** còn xóa anonymous volume liên kết nhưng không xóa named volume hoặc dữ liệu nguồn của bind mount. Với tác vụ ngắn, **docker run --rm** tự dọn container và writable layer khi tiến trình chính kết thúc. Tùy chọn này phù hợp khi không cần start lại hoặc giữ metadata của container, nhưng cần lưu log và dữ liệu cần thiết ra ngoài writable layer trước khi kết thúc. Chọn đúng cách xóa giúp quản lý vòng đời container gọn gàng mà vẫn bảo toàn dữ liệu và khả năng điều tra.
