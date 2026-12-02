# Chạy lệnh bổ sung bằng docker exec và giới hạn khi container đã dừng

Trong chương **Chạy container và quản lý vòng đời tiến trình**, Docker cung cấp lệnh **docker exec** để chạy thêm một tiến trình bên trong container đang hoạt động. Lệnh này hữu ích khi cần kiểm tra cấu hình, đọc log hoặc trạng thái tiến trình, chạy công cụ chẩn đoán và thực hiện một thao tác bảo trì ngắn.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào quan hệ giữa tiến trình chính của container và tiến trình được tạo bởi **docker exec**, đặc biệt là giới hạn khi container đã dừng.

Sau bài học, người học có thể:

- Giải thích **docker exec** tạo tiến trình bổ sung trong một container đang chạy.
- Phân biệt **docker exec**, **docker attach**, **docker logs** và **docker run**.
- Sử dụng các tùy chọn tương tác, TTY, user, working directory và biến môi trường.
- Xác định trạng thái container trước khi chạy lệnh bổ sung.
- Giải thích vì sao không thể dùng **docker exec** khi container đã dừng hoặc đang paused.
- Chọn cách kiểm tra, khởi động lại hoặc tạo môi trường debug phù hợp khi container không còn chạy.

## 1. docker exec dùng để làm gì?

Lệnh **docker exec** yêu cầu Docker tạo một tiến trình mới bên trong một container đã tồn tại và đang chạy. Tiến trình mới sử dụng môi trường container, bao gồm các namespace, filesystem, mount và giới hạn tài nguyên của container đó.

Ví dụ, ứng dụng web đang chạy trong container tên **web-api**. Người vận hành muốn xem phiên bản hệ điều hành của image hoặc kiểm tra một tập tin cấu hình. Có thể chạy:

~~~bash
docker exec web-api cat /etc/os-release
docker exec web-api ls -la /app
~~~

Các lệnh trên tạo tiến trình **cat** và **ls** trong container **web-api**. Chúng không tạo container mới và cũng không khởi động lại tiến trình ứng dụng chính.

Cú pháp tổng quát:

~~~text
docker exec [OPTIONS] CONTAINER COMMAND [ARG...]
~~~

Trong đó:

- **OPTIONS** là các tùy chọn cho tiến trình bổ sung.
- **CONTAINER** là tên hoặc ID container đã tồn tại.
- **COMMAND** là chương trình cần chạy bên trong container.
- **ARG...** là các tham số truyền cho chương trình.

Lệnh cần một container đang ở trạng thái **running**. Nếu container đã dừng, Docker không có môi trường tiến trình đang hoạt động để đưa lệnh mới vào.

## 2. Tiến trình chính và tiến trình được tạo bởi docker exec

Khi tạo container, runtime khởi chạy tiến trình chính, thường được gọi là **PID 1** bên trong PID namespace của container. Vòng đời container gắn với tiến trình chính này: khi tiến trình chính kết thúc, container chuyển sang trạng thái stopped hoặc exited.

**docker exec** tạo một tiến trình bổ sung trong môi trường container đang chạy. Tiến trình đó không thay thế PID 1 và không trở thành tiến trình chính của container.

~~~mermaid
flowchart TB
    D["Docker Engine"] --> C["Container: web-api"]
    C --> P1["PID 1: tiến trình ứng dụng"]
    C --> E1["Tiến trình phụ từ docker exec"]
    C --> E2["Tiến trình phụ khác từ docker exec"]
    P1 --> S["Container running"]
    E1 --> S
    E2 --> S
~~~

Điều này tạo ra một số hệ quả quan trọng:

1. Chạy lệnh **docker exec** không khởi động lại ứng dụng chính.
2. Khi lệnh bổ sung kết thúc, container vẫn chạy nếu PID 1 còn hoạt động.
3. Khi PID 1 kết thúc và container dừng, các tiến trình thuộc container cũng không còn môi trường hoạt động để tiếp tục.
4. Tiến trình được tạo bằng **docker exec** chỉ tồn tại trong vòng đời container hiện tại; nó không được lưu thành một cấu hình khởi động để tự chạy lại khi container được restart.

Ví dụ:

~~~bash
docker run -d --name web-api nginx:alpine
docker exec web-api nginx -v
docker ps
~~~

Lệnh **nginx -v** chạy thêm một tiến trình để in phiên bản Nginx. Sau khi tiến trình này kết thúc, container **web-api** vẫn hoạt động vì tiến trình Nginx chính vẫn chạy.

## 3. Chạy lệnh một lần và mở shell tương tác

### Chạy một lệnh rồi nhận kết quả

Nếu chỉ cần một kết quả ngắn, có thể gọi trực tiếp chương trình:

~~~bash
docker exec web-api cat /etc/hostname
docker exec web-api printenv PATH
docker exec web-api ps
~~~

Lệnh được thực thi bên trong container và đầu ra được chuyển về terminal gọi Docker CLI. Không cần mở shell nếu chương trình cần chạy đã có sẵn trong image.

### Mở shell tương tác

Để thao tác nhiều lệnh liên tiếp, thường mở shell bằng:

~~~bash
docker exec -it web-api sh
~~~

Hai tùy chọn có ý nghĩa:

- **-i** hoặc **--interactive** giữ luồng đầu vào chuẩn mở để người dùng nhập lệnh.
- **-t** hoặc **--tty** cấp một pseudo-terminal để shell hoạt động giống phiên terminal thông thường.

Kết hợp **-it** phù hợp khi cần mở shell, chạy nhiều lệnh rồi thoát bằng **exit** hoặc tổ hợp phím phù hợp.

Không phải image nào cũng có shell. Image tối giản có thể không chứa **bash** hoặc thậm chí không có **sh**. Khi đó, hãy gọi trực tiếp chương trình có trong image hoặc dùng một công cụ debug được chuẩn bị riêng. Ví dụ, Alpine thường có **sh**, còn **bash** có thể không được cài.

Nếu chỉ cấp **-i** mà không có TTY, tiến trình vẫn có thể nhận dữ liệu qua stdin nhưng không có giao diện terminal tương tác đầy đủ. Nếu cấp **-t** mà không cần stdin, terminal vẫn được tạo nhưng không nhất thiết nhận dữ liệu nhập theo cách mong muốn.

### Chạy ở chế độ nền

Tùy chọn **-d** hoặc **--detach** chạy tiến trình bổ sung ở chế độ nền:

~~~bash
docker exec -d web-api sh -c 'sleep 300'
~~~

Docker trả về quyền điều khiển cho terminal sau khi tạo tiến trình. Tiến trình **sleep** vẫn thuộc container và có thể được quan sát bằng công cụ quản lý tiến trình bên trong container.

Chế độ detach không biến tiến trình thành một container độc lập. Nếu container dừng, tiến trình này cũng kết thúc theo vòng đời container.

## 4. User, working directory và environment của tiến trình bổ sung

Tiến trình được tạo bởi **docker exec** mặc định sử dụng user và working directory đã cấu hình cho container. Có thể ghi đè một số giá trị cho riêng lần thực thi đó.

### Chọn user

Tùy chọn **-u** hoặc **--user** chọn user hoặc UID để chạy lệnh:

~~~bash
docker exec --user www-data web-api id
docker exec -u 1001:1001 web-api id
~~~

User được chọn phải tồn tại hoặc được hệ điều hành trong container xử lý phù hợp với UID/GID được chỉ định. Không nên mặc định chạy mọi lệnh debug bằng root; hãy dùng quyền tối thiểu đủ cho thao tác cần làm.

### Chọn working directory

Tùy chọn **-w** hoặc **--workdir** đặt thư mục làm việc cho tiến trình mới:

~~~bash
docker exec --workdir /app web-api pwd
docker exec -it --workdir /app web-api sh
~~~

Nếu không chỉ định **--workdir**, Docker dùng working directory được cấu hình cho container. Đường dẫn được chỉ định phải tồn tại hoặc được runtime hỗ trợ tạo theo phiên bản và cấu hình đang dùng; nên chọn một thư mục chắc chắn có trong image.

### Bổ sung biến môi trường

Tùy chọn **-e** hoặc **--env** truyền biến môi trường cho tiến trình được tạo:

~~~bash
docker exec -e LOG_LEVEL=debug web-api printenv LOG_LEVEL
~~~

Biến **LOG_LEVEL** trong ví dụ chỉ áp dụng cho tiến trình **printenv** được tạo bởi lệnh này. Nó không sửa cấu hình môi trường ban đầu của container và không tự thay đổi biến môi trường của tiến trình PID 1.

Tiến trình bổ sung nhận môi trường theo cấu hình container lúc tạo, cùng những biến được truyền riêng qua **--env**. Mỗi tiến trình có vùng environment riêng; thay đổi biến môi trường trong một tiến trình không tự động cập nhật môi trường của tiến trình khác đang chạy.

## 5. docker exec khác gì các lệnh Docker liên quan?

Các lệnh dưới đây đều tương tác với container nhưng mục đích và điều kiện khác nhau.

| Lệnh | Mục đích | Có tạo tiến trình mới? | Điều kiện chính |
|---|---|---|---|
| **docker exec** | Chạy lệnh bổ sung trong container hiện có | Có | Container phải đang chạy |
| **docker attach** | Kết nối terminal vào luồng I/O của tiến trình chính | Không tạo tiến trình ứng dụng mới | Container có tiến trình đang chạy |
| **docker logs** | Đọc stdout/stderr được Docker thu thập | Không | Container có log khả dụng |
| **docker start** | Khởi động lại container đã tạo và đang dừng | Khởi chạy lại tiến trình chính đã cấu hình | Container đã tồn tại |
| **docker run** | Tạo container mới từ image và khởi chạy | Có, thông qua container mới | Image và cấu hình tạo container |

### docker exec và docker attach

**docker exec** tạo tiến trình mới. **docker attach** kết nối vào luồng stdin, stdout và stderr của tiến trình chính đang chạy trong container. Nếu mục tiêu là mở shell mới, dùng **docker exec -it**; nếu mục tiêu là kết nối vào luồng của tiến trình chính, xem xét **docker attach**.

### docker exec và docker logs

**docker logs** đọc đầu ra mà tiến trình container gửi tới stdout/stderr và Docker thu thập theo logging driver. Nó không mở shell và không chạy lệnh trong container. Đây thường là lựa chọn đầu tiên khi cần tìm lý do tiến trình chính kết thúc.

### docker exec và docker run

**docker run** tạo một container mới từ image, có filesystem writable layer, cấu hình, network và vòng đời riêng. **docker exec** dùng lại container hiện có và filesystem hiện tại của nó. Nếu cần chạy một shell trong image để thử nghiệm mà không phụ thuộc container đang dừng, có thể tạo container tạm bằng **docker run**.

## 6. Kiểm tra trạng thái trước khi dùng docker exec

Trước khi chạy lệnh bổ sung, cần xác định container có đang hoạt động hay không.

Liệt kê container đang chạy:

~~~bash
docker ps
~~~

Liệt kê cả container đã dừng:

~~~bash
docker ps -a
~~~

Xem trạng thái cụ thể:

~~~bash
docker inspect --format '{{.State.Status}}' web-api
~~~

Các trạng thái thường gặp gồm **created**, **running**, **paused**, **restarting**, **exited** và **dead**. Chỉ container đang **running** mới là mục tiêu hợp lệ cho **docker exec**.

Một container có thể ở trạng thái running nhưng ứng dụng bên trong chưa sẵn sàng phục vụ. Trạng thái running chỉ cho biết tiến trình chính còn hoạt động; nó không khẳng định endpoint đã sẵn sàng hoặc dependency đã kết nối thành công. Nếu cần kiểm tra ứng dụng, hãy kết hợp health check, log và trạng thái dịch vụ.

## 7. Giới hạn khi container đã dừng

Khi tiến trình chính kết thúc, container chuyển sang trạng thái **exited** hoặc **stopped**. Container vẫn có thể xuất hiện trong **docker ps -a** và giữ metadata cùng writable layer, nhưng không còn tiến trình đang chạy trong môi trường container.

Lệnh sau sẽ không hoạt động:

~~~bash
docker exec web-api cat /etc/hostname
~~~

Docker sẽ báo lỗi cho biết container không chạy. **docker exec** không thể:

- Khởi động container đã dừng.
- Chạy shell trong writable layer của container đã dừng.
- Khởi chạy lại tiến trình chính bằng một command tùy ý.
- Sửa cấu hình khởi động hoặc image gốc của container.
- Tiếp tục một tiến trình exec cũ sau khi container đã dừng.

Lý do là **docker exec** cần runtime tạo tiến trình mới trong namespaces và môi trường đang hoạt động của container. Khi container đã dừng, không có môi trường tiến trình đó để gắn lệnh vào.

### Phân biệt stopped với paused

Container ở trạng thái **paused** vẫn tồn tại nhưng các tiến trình của nó bị tạm dừng. Không thể coi trạng thái paused giống running để chạy thêm lệnh. Hãy bỏ tạm dừng trước:

~~~bash
docker unpause web-api
docker exec web-api cat /etc/hostname
~~~

Nếu container đã stopped, cần khởi động lại trước khi dùng exec. Nếu container chuyển sang exited ngay sau khi start, khoảng thời gian để gọi exec có thể không tồn tại.

## 8. Cách xử lý khi cần thao tác với container đã dừng

Không thể dùng **docker exec** trực tiếp trên container stopped, nhưng vẫn có một số cách điều tra hoặc khôi phục phù hợp với mục tiêu.

### Xem log và thông tin trạng thái

Bắt đầu bằng các lệnh không yêu cầu container phải chạy:

~~~bash
docker ps -a
docker logs web-api
docker inspect web-api
~~~

**docker logs** giúp xem stdout/stderr được lưu theo logging driver. **docker inspect** cho biết cấu hình, trạng thái, exit code, thời điểm kết thúc, restart count và các thông tin khác. Nếu ứng dụng ghi log vào file bên trong container thay vì stdout/stderr, log có thể không xuất hiện trong **docker logs**.

Có thể đọc nhanh exit code:

~~~bash
docker inspect --format '{{.State.ExitCode}}' web-api
docker inspect --format '{{.State.Error}}' web-api
docker inspect --format '{{.State.FinishedAt}}' web-api
~~~

Exit code giúp xác định kết quả tiến trình chính. Cần kết hợp log và cấu hình để tìm nguyên nhân; mã thoát riêng lẻ không giải thích toàn bộ sự cố.

### Sao chép tệp từ container đã dừng

**docker cp** có thể sao chép tệp giữa host và container đang chạy hoặc đã dừng:

~~~bash
docker cp web-api:/var/log/app.log ./app.log
docker cp web-api:/etc/app/config.yml ./config.yml
~~~

Cách này hữu ích khi cần lấy log hoặc cấu hình nằm trong writable layer của container. Với dữ liệu nằm trên volume, cần xác định đúng mount và bảo đảm cách truy cập phù hợp. Không nên nhầm tệp trong volume với dữ liệu thuộc writable layer.

### Xem các thay đổi trong filesystem

Lệnh **docker diff** liệt kê những thay đổi filesystem trong writable layer so với image ban đầu:

~~~bash
docker diff web-api
~~~

Kết quả thường đánh dấu mục được thêm, thay đổi hoặc xóa. Đây là cách nhanh để biết container đã tạo hoặc sửa những đường dẫn nào. Nó không phải bản sao nội dung file và không thay thế công cụ kiểm tra dữ liệu.

### Khởi động lại container rồi mới exec

Nếu cấu hình và tiến trình chính có thể chạy lại:

~~~bash
docker start web-api
docker ps
docker exec -it web-api sh
~~~

**docker start** khởi chạy lại command và entrypoint ban đầu của container. Sau khi container ở trạng thái running, mới có thể gọi **docker exec**.

Nếu tiến trình chính chạy xong rất nhanh rồi thoát, **docker start** có thể trả container về trạng thái exited trước khi người vận hành kịp gọi exec. Trong trường hợp đó, cần xem xét một phương án debug khác thay vì liên tục thử exec.

### Tạo container debug tạm từ image

Nếu mục tiêu là mở shell để kiểm tra image hoặc thử một command khác, có thể tạo container mới với entrypoint được ghi đè:

~~~bash
docker run --rm -it --entrypoint sh web-api-image:1.0
~~~

Lệnh này tạo container mới từ image **web-api-image:1.0** rồi mở shell. Container mới có writable layer riêng và không tự mang theo những thay đổi chỉ tồn tại trong writable layer của container **web-api** đã dừng.

Nếu cần kiểm tra chính dữ liệu đã thay đổi trong container cũ, hãy dùng **docker cp**, **docker diff** hoặc quy trình sao lưu phù hợp trước. Một container debug mới từ image không thể tự khôi phục dữ liệu ghi tạm của container cũ.

## 9. Tình huống thực hành: kiểm tra ứng dụng đang chạy

Giả sử cần chạy một web server Nginx và kiểm tra cấu hình bên trong container.

### Bước 1: Tạo container

~~~bash
docker run -d --name exec-lab -p 8088:80 nginx:alpine
docker ps
~~~

Xác nhận container **exec-lab** đang chạy.

### Bước 2: Chạy các lệnh bổ sung

~~~bash
docker exec exec-lab nginx -v
docker exec exec-lab cat /etc/os-release
docker exec exec-lab ls -la /usr/share/nginx/html
~~~

Các lệnh chạy trong cùng container và kết thúc độc lập với tiến trình Nginx chính.

### Bước 3: Mở shell và kiểm tra user

~~~bash
docker exec -it exec-lab sh
~~~

Trong shell, thử:

~~~sh
hostname
id
pwd
exit
~~~

Sau khi thoát shell, container Nginx vẫn chạy. Có thể xác nhận bằng:

~~~bash
docker ps
~~~

### Bước 4: Dừng container và thử lại

~~~bash
docker stop exec-lab
docker ps -a
docker exec exec-lab hostname
~~~

Lệnh cuối sẽ thất bại vì container đã dừng. Đây là giới hạn cần ghi nhớ: container còn tồn tại không đồng nghĩa container đang chạy.

### Bước 5: Kiểm tra container stopped

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' exec-lab
docker logs exec-lab
docker diff exec-lab
~~~

Những lệnh này giúp kiểm tra trạng thái, log và thay đổi filesystem mà không cần tạo tiến trình mới trong container.

### Bước 6: Khởi động lại và exec

~~~bash
docker start exec-lab
docker exec exec-lab nginx -v
~~~

Khi tiến trình Nginx chính chạy lại, lệnh exec có thể tạo tiến trình bổ sung. Dọn dẹp sau thực hành:

~~~bash
docker rm -f exec-lab
~~~

## 10. Thực hành: container one-shot và command debug

Một số container được thiết kế để chạy một công việc rồi thoát. Ví dụ:

~~~bash
docker run --name report-job alpine:3.20 sh -c 'echo report-created'
docker ps -a
~~~

Sau khi **echo** hoàn tất, tiến trình chính kết thúc và container chuyển sang trạng thái exited. Không thể chạy:

~~~bash
docker exec report-job sh
~~~

Nếu muốn mở shell trong image để thử lệnh khác, tạo container mới:

~~~bash
docker run --rm -it --entrypoint sh alpine:3.20
~~~

Nếu muốn chạy lại công việc đã cấu hình trong container cũ:

~~~bash
docker start -a report-job
~~~

Tùy chọn **-a** gắn đầu ra của tiến trình chính vào terminal. Lệnh này chạy lại command ban đầu; nó không mở shell tùy ý như **docker exec -it**.

Với công việc one-shot, nên thiết kế command chính rõ ràng và thu thập log/exit code. Nếu cần một phiên debug kéo dài, tạo container debug riêng từ image và mount dữ liệu cần thiết.

## 11. Lưu ý về dữ liệu và bảo mật khi dùng docker exec

Lệnh exec có thể thay đổi filesystem của container. Các thay đổi được ghi vào writable layer hoặc volume được mount:

- Tệp ghi vào writable layer gắn với vòng đời container. Khi xóa container, những thay đổi này thường mất.
- Tệp ghi vào named volume hoặc bind mount có vòng đời riêng và có thể tồn tại sau khi container bị xóa.
- Các thay đổi thực hiện bằng exec không được ghi ngược vào image gốc.

Vì vậy, không nên dùng **docker exec** như cách triển khai thủ công lâu dài cho production. Nếu sửa file cấu hình bên trong container đang chạy, thay đổi đó có thể mất khi container được thay thế. Hãy cập nhật image hoặc cấu hình triển khai theo quy trình có thể lặp lại.

Về bảo mật:

- Hạn chế chạy exec bằng root nếu thao tác không cần quyền đó.
- Không đưa password hoặc token trực tiếp vào command line nếu chúng có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình.
- Chỉ cấp quyền Docker daemon cho người cần thực hiện thao tác quản trị; quyền điều khiển daemon có thể tương đương quyền rất cao trên host.
- Ghi nhận những thao tác bảo trì ảnh hưởng đến dữ liệu hoặc trạng thái ứng dụng.
- Tránh chạy lệnh thay đổi dữ liệu trong lúc ứng dụng đang ghi nếu chưa có kế hoạch bảo vệ tính nhất quán.

Trong hệ thống điều phối hoặc môi trường nhiều replica, cần xác định đúng container/replica trước khi exec. Thực hiện một thao tác trên một replica có thể tạo ra trạng thái khác với những replica còn lại.

## 12. Những nhầm lẫn thường gặp

**“Container còn trong docker ps -a thì có thể exec.”** Container có thể còn tồn tại nhưng đã exited. Exec yêu cầu trạng thái running.

**“docker exec khởi động lại ứng dụng chính.”** Exec chỉ tạo tiến trình bổ sung. Muốn khởi động lại container đã dừng, dùng docker start hoặc cơ chế restart phù hợp.

**“Thoát shell exec sẽ dừng container.”** Shell là tiến trình phụ. Khi shell kết thúc, container vẫn chạy nếu PID 1 còn hoạt động.

**“docker attach giống docker exec -it.”** Attach kết nối vào I/O của tiến trình chính; exec tạo một tiến trình mới trong container.

**“Có thể exec vào container paused.”** Tiến trình trong container đang bị tạm dừng. Hãy unpause trước rồi mới exec.

**“docker run --entrypoint sh mở shell trong container stopped.”** Lệnh này tạo container mới từ image. Nó không mở shell trong container cũ và không tự mang theo writable layer của container đã dừng.

**“Sửa file bằng exec sẽ cập nhật image.”** Thay đổi chỉ nằm trong writable layer hoặc volume. Muốn đưa thay đổi vào artifact phát hành, cần cập nhật mã nguồn/Dockerfile và build image mới.

## 13. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Một container có PID 1 là web server. Khi chạy **docker exec container ps**, tiến trình nào được tạo và vì sao container vẫn chạy sau khi lệnh kết thúc?
2. Container ở trạng thái exited nhưng vẫn xuất hiện trong **docker ps -a**. Vì sao **docker exec** không thể chạy shell trong container đó?
3. Một container bị paused. Cần thao tác gì trước khi chạy lệnh kiểm tra bằng exec?
4. Khi cần đọc file log từ container đã dừng, nên dùng **docker logs** hay **docker cp** trong trường hợp nào?
5. Một container one-shot kết thúc sau vài giây. Vì sao việc gọi exec sau đó không phù hợp, và có thể tạo môi trường debug bằng cách nào?
6. Nếu dùng **docker exec -u 1001 -w /app -e MODE=debug api ./inspect.sh**, user, working directory và environment của tiến trình mới được xác định ra sao?
7. Một file được sửa bằng exec trong writable layer. Điều gì xảy ra với file khi container bị xóa và tạo lại từ cùng image?

## 14. Ghi nhớ

- **docker exec** tạo một tiến trình bổ sung bên trong container đang chạy. Tiến trình này không thay thế PID 1 và không tạo container mới.
- **-i**, **-t**, **-d**, **-u**, **-w** và **-e** lần lượt hỗ trợ stdin, pseudo-TTY, chạy nền, chọn user, working directory và biến môi trường cho tiến trình bổ sung.
- Container phải ở trạng thái **running** để dùng exec. Container **exited** hoặc **paused** không thể nhận tiến trình exec mới.
- Khi container dừng, hãy dùng logs, inspect, diff hoặc cp để điều tra; dùng start rồi exec nếu tiến trình chính có thể chạy lại; tạo container debug mới nếu cần shell trong image.
- Thay đổi filesystem bằng exec nằm trong writable layer hoặc volume, không cập nhật image. Thao tác cần lặp lại phải được đưa vào quy trình build và triển khai.
- Dùng exec có kiểm soát quyền, xác định đúng container và cân nhắc ảnh hưởng đến dữ liệu cùng tiến trình ứng dụng.
