# Khai báo HEALTHCHECK và giới hạn ý nghĩa của trạng thái health

Trong chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng**, chỉ thị **HEALTHCHECK** khai báo cách Docker kiểm tra định kỳ tình trạng của một container. Kết quả kiểm tra được Docker lưu thành trạng thái health để người vận hành và hệ thống điều phối có thể quan sát.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào cách khai báo health check phù hợp, cách đọc trạng thái health và giới hạn của tín hiệu này khi đánh giá khả năng phục vụ của ứng dụng.

Sau bài học, người học có thể:

- Giải thích mục đích và cú pháp của **HEALTHCHECK** trong Dockerfile.
- Phân biệt trạng thái container **running** với trạng thái health **healthy** hoặc **unhealthy**.
- Cấu hình chu kỳ kiểm tra, timeout, start period và số lần thử thất bại.
- Viết lệnh health check phù hợp với runtime và endpoint của ứng dụng.
- Kiểm tra health status cùng lịch sử kết quả bằng Docker CLI và Docker inspect.
- Phân biệt health check của Docker với readiness, liveness và startup probe của nền tảng điều phối.
- Tránh dùng health check như một cam kết rằng ứng dụng luôn sẵn sàng, an toàn hoặc không có lỗi.

## 1. HEALTHCHECK giải quyết vấn đề gì?

Một container ở trạng thái **running** cho biết tiến trình chính của container vẫn đang hoạt động theo góc nhìn của Docker. Trạng thái đó chưa đủ để kết luận ứng dụng bên trong có thể phục vụ yêu cầu.

Ví dụ:

- Web server vẫn chạy nhưng không còn phản hồi HTTP.
- Ứng dụng khởi động xong nhưng chưa kết nối được database.
- Tiến trình chính còn tồn tại nhưng worker thread bị treo.
- Ứng dụng trả lỗi cho mọi request dù PID 1 chưa kết thúc.
- Một dịch vụ phụ thuộc vào cấu hình hoặc tài nguyên đã bị lỗi.

Chỉ thị **HEALTHCHECK** cho phép image mô tả một phép kiểm tra định kỳ. Docker chạy lệnh kiểm tra bên trong container và diễn giải mã thoát để cập nhật health status.

Health check thường kiểm tra một điều kiện có ý nghĩa với ứng dụng, chẳng hạn:

- Endpoint HTTP nội bộ trả về mã thành công.
- Tiến trình có thể thực hiện một truy vấn nhẹ đến thành phần cốt lõi.
- Một socket hoặc dịch vụ cục bộ có phản hồi.
- Một worker có thể hoàn tất phép kiểm tra nhỏ.

Health check cần ngắn, có giới hạn thời gian và ít gây tải. Nó là một tín hiệu vận hành được thu thập theo chu kỳ, không phải bằng chứng tuyệt đối về mọi chức năng của ứng dụng.

## 2. Cú pháp HEALTHCHECK trong Dockerfile

Cú pháp tổng quát:

~~~dockerfile
HEALTHCHECK [OPTIONS] CMD command
~~~

Hoặc tắt health check được kế thừa từ image nền:

~~~dockerfile
HEALTHCHECK NONE
~~~

Các thành phần:

- **HEALTHCHECK** khai báo phép kiểm tra sức khỏe cho image.
- **OPTIONS** cấu hình thời gian và số lần thử.
- **CMD** chỉ định chương trình và tham số được thực thi trong container.
- **NONE** vô hiệu hóa health check được kế thừa từ image nền.

Một Dockerfile chỉ có một chỉ thị HEALTHCHECK có hiệu lực. Nếu có nhiều chỉ thị HEALTHCHECK, chỉ thị xuất hiện sau cùng sẽ thay thế cấu hình trước đó.

Ví dụ đơn giản:

~~~dockerfile
FROM nginx:alpine
HEALTHCHECK CMD wget -q -O /dev/null http://127.0.0.1/
~~~

Lệnh **wget** gửi request đến web server bên trong cùng container. Nếu request thành công và lệnh trả mã thoát 0, lần kiểm tra được xem là thành công. Nếu lệnh trả mã khác 0, lần kiểm tra thất bại.

Lệnh kiểm tra chạy bên trong container, vì vậy executable và thư viện cần thiết phải có trong image. Không thể giả định mọi image đều có **curl**, **wget**, shell hoặc công cụ quản trị.

## 3. Các trạng thái health

Docker quản lý health status riêng với trạng thái vòng đời container. Các trạng thái health chính gồm:

| Health status | Ý nghĩa |
|---|---|
| **starting** | Container đang trong giai đoạn chờ kết quả kiểm tra thành công đầu tiên hoặc đang ở thời gian khởi động được cấu hình |
| **healthy** | Lần kiểm tra gần nhất thành công |
| **unhealthy** | Số lần kiểm tra thất bại liên tiếp đã đạt ngưỡng retries |

Khi container bắt đầu chạy và có HEALTHCHECK, health status ban đầu là **starting**. Khi một lần kiểm tra thành công, trạng thái chuyển sang **healthy**. Nếu những lần kiểm tra sau thất bại liên tiếp đủ số lần cấu hình, trạng thái chuyển thành **unhealthy**.

Một lần kiểm tra thất bại chưa lập tức làm container thành unhealthy nếu số lần thất bại chưa đạt ngưỡng. Một lần kiểm tra thành công sẽ đưa trạng thái về healthy và đặt lại chuỗi thất bại.

~~~mermaid
stateDiagram-v2
    [*] --> starting
    starting --> healthy: Lần kiểm tra thành công
    starting --> unhealthy: Đủ retries thất bại
    healthy --> unhealthy: Đủ retries thất bại liên tiếp
    unhealthy --> healthy: Một lần kiểm tra thành công
~~~

Sơ đồ mô tả các chuyển đổi cơ bản. Container có thể dừng hoặc khởi động lại vì những nguyên nhân vòng đời riêng; health status không thay thế trạng thái running, exited hoặc restarting.

### Mã thoát của lệnh kiểm tra

Docker diễn giải mã thoát của health check như sau:

- **0**: kiểm tra thành công.
- **1**: kiểm tra thất bại.
- **2**: mã được dành riêng, không sử dụng cho health check.

Lệnh kiểm tra cần trả mã thoát phù hợp. Nếu một script luôn kết thúc bằng mã 0 dù request thất bại, Docker sẽ đánh dấu lần kiểm tra là thành công và health status không phản ánh lỗi dự kiến.

## 4. Các tùy chọn thời gian và số lần thử

HEALTHCHECK hỗ trợ những tùy chọn quan trọng sau:

| Tùy chọn | Ý nghĩa | Giá trị mặc định |
|---|---|---|
| **--interval** | Khoảng thời gian giữa các lần kiểm tra | 30 giây |
| **--timeout** | Thời gian tối đa cho một lần kiểm tra | 30 giây |
| **--start-period** | Khoảng thời gian đầu cho phép ứng dụng khởi động mà chưa tính các lần thất bại vào chuỗi retries | 0 giây |
| **--start-interval** | Khoảng cách giữa các lần kiểm tra trong start period | 5 giây trên các Engine hỗ trợ |
| **--retries** | Số lần thất bại liên tiếp để chuyển sang unhealthy | 3 |

Ví dụ:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/health
~~~

Ý nghĩa:

- Docker kiểm tra theo chu kỳ 30 giây.
- Mỗi lần kiểm tra có tối đa 5 giây.
- Trong 20 giây đầu, các lần thất bại được xử lý theo quy tắc start period.
- Sau giai đoạn khởi động, ba lần thất bại liên tiếp sẽ khiến container chuyển sang unhealthy.

Các giá trị thời gian cần đủ dài để phù hợp với đặc điểm khởi động và tải thực tế. Timeout quá ngắn có thể tạo false positive khi hệ thống bận; interval quá ngắn làm tăng số request kiểm tra và tải phụ.

### Start period không phải thời gian chờ cố định

**--start-period** dành cho ứng dụng cần thời gian khởi động. Trong giai đoạn này, các lần kiểm tra thất bại không làm tăng chuỗi retries. Tuy nhiên, nếu có một lần kiểm tra thành công trong start period, container được xem là đã khởi động; các lần thất bại tiếp theo sẽ được tính bình thường, kể cả khi thời gian start period chưa kết thúc.

Start period không có nghĩa Docker bỏ qua toàn bộ health check trong khoảng thời gian đó. Docker vẫn thực hiện kiểm tra, nhưng áp dụng quy tắc đếm thất bại đặc biệt.

**--start-interval** cho phép đặt chu kỳ kiểm tra riêng trong giai đoạn start period trên những phiên bản Docker Engine hỗ trợ tùy chọn này. Cần xác nhận phiên bản engine trước khi dựa vào nó trong Dockerfile dùng chung cho nhiều môi trường.

## 5. CMD và CMD-SHELL trong health check

Trong Dockerfile, **CMD** của HEALTHCHECK có thể dùng shell form hoặc exec form:

- **Shell form**: lệnh được thực thi thông qua shell mặc định của image, cho phép dùng pipe, biến shell, toán tử điều kiện và các biểu thức shell.
- **Exec form**: chương trình được gọi trực tiếp cùng các tham số, không tự động chạy qua shell.

Ví dụ exec form:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]
~~~

Python gọi endpoint nội bộ. Nếu kết nối lỗi hoặc server trả HTTP error, chương trình ném exception và trả mã thoát khác 0.

Ví dụ shell form:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s CMD wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1
~~~

Shell xử lý toán tử **||**. Khi wget thất bại, lệnh exit 1 bảo đảm health check trả mã thất bại.

**CMD-SHELL** là cách ghi thường gặp trong cấu hình health check của Docker Compose, chẳng hạn trường **test**. Trong Dockerfile, dùng **CMD** với shell form khi cần shell expression.

Nếu viết:

~~~dockerfile
HEALTHCHECK CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1/health"]
~~~

Docker gọi wget trực tiếp. Cách này tránh phụ thuộc shell nhưng executable phải tồn tại và đường dẫn cần đúng.

Với image distroless hoặc scratch, không nên giả định có shell hay công cụ HTTP. Có thể dùng một executable health check nhỏ được đưa vào image, hoặc chọn cách giám sát từ bên ngoài phù hợp với kiến trúc ứng dụng.

## 6. Thiết kế endpoint health có ý nghĩa

Một health check tốt cần phản ánh điều kiện mà người vận hành muốn biết. Nếu ứng dụng cung cấp endpoint HTTP, nên thiết kế endpoint rõ ràng, nhẹ và không gây thay đổi dữ liệu.

Ví dụ endpoint:

~~~text
GET /health
200 OK
~~~

Endpoint có thể xác nhận:

- Tiến trình HTTP đang nhận request.
- Event loop hoặc thread xử lý request vẫn hoạt động.
- Thành phần cốt lõi trong ứng dụng có thể thực hiện một thao tác kiểm tra nhẹ.

Tuy nhiên, endpoint không nên chạy một quy trình kiểm tra quá nặng mỗi lần được gọi. Nếu mỗi health check tạo truy vấn lớn, quét toàn bộ dữ liệu hoặc gọi nhiều dịch vụ phụ thuộc, chính phép kiểm tra có thể làm tăng tải và làm tình trạng lỗi trầm trọng hơn.

### Kiểm tra cục bộ hay kiểm tra dependency?

Có hai cách thiết kế thường gặp:

1. **Kiểm tra tiến trình và chức năng cục bộ:** xác nhận ứng dụng còn phản hồi và thành phần chính hoạt động.
2. **Kiểm tra phụ thuộc:** xác nhận database, broker hoặc dịch vụ bên ngoài có thể truy cập.

Kiểm tra dependency có thể hữu ích, nhưng cần cân nhắc tác động. Nếu một database dùng chung tạm thời mất kết nối, mọi replica của ứng dụng có thể đồng loạt chuyển sang unhealthy dù tiến trình ứng dụng vẫn hoạt động. Điều này có thể tạo ra hành động điều phối không cần thiết hoặc làm hệ thống phục hồi khó hơn.

Nên xác định rõ health endpoint phục vụ mục đích nào. Có thể tách endpoint liveness và readiness ở tầng ứng dụng hoặc nền tảng điều phối, thay vì gộp mọi điều kiện vào một tín hiệu duy nhất.

## 7. Ví dụ Dockerfile có HEALTHCHECK

Giả sử một ứng dụng Python cung cấp endpoint **/health** trên cổng 8080. Image nền có Python và ứng dụng đã được sao chép vào **/app**.

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]

CMD ["python", "app.py"]
~~~

Trong ví dụ:

- **FROM** chọn môi trường Python.
- **WORKDIR** đặt thư mục làm việc.
- **COPY** và **RUN** chuẩn bị ứng dụng.
- **EXPOSE** ghi nhận cổng ứng dụng dự kiến sử dụng.
- **HEALTHCHECK** gọi endpoint nội bộ theo chu kỳ.
- **CMD** khởi chạy tiến trình ứng dụng chính.

Health check không thay thế CMD. CMD khởi chạy ứng dụng; HEALTHCHECK là một tiến trình kiểm tra riêng do Docker quản lý.

Địa chỉ **127.0.0.1** ở đây là loopback bên trong network namespace của container. Nó kiểm tra dịch vụ trong chính container, không kiểm tra khả năng truy cập từ máy host hoặc từ Internet.

Nếu ứng dụng chỉ lắng nghe trên một địa chỉ hoặc cổng khác, cần điều chỉnh URL. Nếu ứng dụng chỉ bind vào **127.0.0.1** nhưng thiết kế triển khai cần nhận kết nối qua network interface của container, cần cấu hình ứng dụng lắng nghe đúng địa chỉ trước khi đánh giá health.

## 8. Chạy container và đọc health status

Build image:

~~~bash
docker build -t health-demo:1.0 .
~~~

Khởi chạy container:

~~~bash
docker run -d --name health-demo -p 8080:8080 health-demo:1.0
~~~

Xem trạng thái container:

~~~bash
docker ps
~~~

Trong cột STATUS, Docker có thể hiển thị **Up ... (health: starting)**, **Up ... (healthy)** hoặc **Up ... (unhealthy)**. Đây là cách quan sát nhanh trạng thái vòng đời và health cùng lúc.

Xem riêng health status:

~~~bash
docker inspect --format '{{.State.Health.Status}}' health-demo
~~~

Xem toàn bộ thông tin health:

~~~bash
docker inspect --format '{{json .State.Health}}' health-demo
~~~

Thông tin health có thể bao gồm:

- **Status**: trạng thái starting, healthy hoặc unhealthy.
- **FailingStreak**: số lần thất bại liên tiếp hiện tại.
- **Log**: lịch sử một số lần kiểm tra gần nhất, gồm thời điểm bắt đầu, kết thúc, exit code và output.

Docker lưu output của health check để hỗ trợ chẩn đoán. Output nên ngắn và không chứa token, password, thông tin cá nhân hoặc dữ liệu nhạy cảm. Docker chỉ giữ một lượng output giới hạn cho mỗi lần kiểm tra; không dùng trường này làm nơi lưu log ứng dụng.

Xem sự kiện liên quan:

~~~bash
docker events --filter container=health-demo
~~~

Khi kiểm tra xong:

~~~bash
docker logs health-demo
docker inspect health-demo
~~~

Health output và application logs phục vụ hai mục tiêu khác nhau. Health output cho biết phép kiểm tra đã chạy ra sao; application logs cung cấp ngữ cảnh hoạt động của ứng dụng.

## 9. HEALTHCHECK có giới hạn gì?

Health status là một tín hiệu được tạo bởi một phép kiểm tra cụ thể. Nó không mô tả đầy đủ chất lượng hoặc khả năng phục vụ của hệ thống.

### Healthy không có nghĩa mọi chức năng đều hoạt động

Một endpoint **/health** có thể trả 200 trong khi một chức năng nghiệp vụ khác đang lỗi. Ví dụ, API vẫn phản hồi nhưng thao tác thanh toán hoặc xử lý báo cáo bị lỗi. Health check chỉ xác nhận điều kiện mà endpoint đã kiểm tra.

### Unhealthy không tự động dừng hoặc restart container

Docker ghi nhận trạng thái unhealthy, nhưng chỉ thị HEALTHCHECK tự nó không dừng container, không restart tiến trình chính và không sửa lỗi ứng dụng.

Restart policy của Docker chủ yếu phản ứng với việc tiến trình container kết thúc. Một container có thể tiếp tục ở trạng thái running nhưng unhealthy trong thời gian dài nếu không có cơ chế bên ngoài xử lý trạng thái đó.

Nếu muốn tự động thay thế hoặc khởi động lại workload dựa trên health, cần cấu hình hành vi tương ứng trong hệ thống điều phối hoặc công cụ vận hành. Không nên giả định chỉ cần khai báo HEALTHCHECK là Docker sẽ tự khởi động lại container khi unhealthy.

### Healthy không có nghĩa có thể truy cập từ bên ngoài

Health check gọi **127.0.0.1** bên trong container. Nó có thể thành công ngay cả khi:

- Cổng chưa được publish ra host.
- Firewall chặn kết nối bên ngoài.
- DNS hoặc load balancer đang cấu hình sai.
- Network giữa các dịch vụ bị lỗi.
- Ứng dụng chỉ phục vụ một endpoint nội bộ.

Do đó, cần kiểm tra riêng network, port mapping, DNS, TLS và đường đi từ client đến dịch vụ.

### Một phép kiểm tra không thay thế giám sát

HEALTHCHECK không đo đầy đủ latency, throughput, tỷ lệ lỗi, hàng đợi, tài nguyên CPU/bộ nhớ hoặc chất lượng nghiệp vụ. Các chỉ số đó cần hệ thống metrics, logs, traces và cảnh báo riêng.

Health check cũng có thể có false positive hoặc false negative do timeout, tải đột biến, DNS tạm thời hoặc dependency bên ngoài. Cần chọn interval, timeout và retries phù hợp để tránh dao động trạng thái.

## 10. Phân biệt health với readiness, liveness và startup probe

Ba khái niệm readiness, liveness và startup thường được dùng trong hệ thống điều phối container. Chúng có mục đích khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Hành động thường gắn với tín hiệu |
|---|---|---|
| Liveness | Tiến trình còn hoạt động đúng hay đã bị treo cần khởi động lại? | Restart container hoặc process theo chính sách nền tảng |
| Readiness | Instance hiện có thể nhận traffic hay chưa? | Thêm hoặc loại instance khỏi endpoint nhận traffic |
| Startup | Ứng dụng đã hoàn tất khởi động lần đầu chưa? | Tạm hoãn đánh giá liveness/readiness trong giai đoạn startup |
| Docker HEALTHCHECK | Lệnh kiểm tra được khai báo trong image trả kết quả gì? | Docker cập nhật health status; hành động tiếp theo phụ thuộc công cụ bên ngoài |

Docker HEALTHCHECK cung cấp một health status tổng quát. Nó không tự định nghĩa ba loại probe độc lập như Kubernetes.

Trong Kubernetes, readiness, liveness và startup probes được cấu hình riêng trong Pod spec. Kubernetes không tự động lấy chỉ thị Docker HEALTHCHECK trong image làm các probe đó. Khi triển khai lên Kubernetes, cần khai báo probe phù hợp trong manifest hoặc cơ chế cấu hình của nền tảng.

Với Docker Compose, health status có thể được dùng trong điều kiện phụ thuộc như **depends_on: condition: service_healthy** để chờ dịch vụ được đánh dấu healthy trước khi khởi động dịch vụ phụ thuộc, tùy phiên bản Compose và cấu hình. Điều này vẫn không biến HEALTHCHECK thành cơ chế giám sát đầy đủ hoặc bảo đảm dịch vụ luôn healthy sau khi khởi động.

## 11. Tùy chỉnh health check khi chạy container

Docker CLI cho phép cấu hình health check khi tạo container, ví dụ:

~~~bash
docker run -d \
  --name web \
  --health-cmd='wget -q -O /dev/null http://127.0.0.1/health' \
  --health-interval=20s \
  --health-timeout=4s \
  --health-start-period=15s \
  --health-retries=4 \
  nginx:alpine
~~~

Các tùy chọn dòng lệnh cho phép ghi đè cấu hình health check của image cho container cụ thể. Điều này hữu ích khi cùng một image chạy ở môi trường có thời gian khởi động hoặc yêu cầu kiểm tra khác nhau.

Để vô hiệu hóa health check khi chạy:

~~~bash
docker run --no-healthcheck nginx:alpine
~~~

Không nên dùng override để che giấu một health check sai hoặc một lỗi ứng dụng kéo dài. Nếu image cung cấp health check không phù hợp với ứng dụng, hãy sửa định nghĩa image hoặc cấu hình triển khai có chủ đích và ghi nhận lý do.

## 12. Thiết kế health check đáng tin cậy

Một health check hữu ích cần thỏa mãn các nguyên tắc:

- **Kiểm tra đúng mục tiêu:** endpoint hoặc command phản ánh điều kiện mà đội vận hành muốn quan sát.
- **Có timeout:** không để một lần kiểm tra treo vô thời hạn.
- **Ít tác động:** không tạo tải lớn, không ghi dữ liệu nghiệp vụ và không gọi chuỗi dependency quá dài.
- **Có start period phù hợp:** cho ứng dụng đủ thời gian khởi động mà không che giấu lỗi kéo dài.
- **Có retries hợp lý:** giảm tác động của một lỗi mạng hoặc tải nhất thời.
- **Không phụ thuộc công cụ không có trong image:** kiểm tra executable và thư viện ngay trong image cuối.
- **Output an toàn:** không in secret, token hoặc dữ liệu nhạy cảm.
- **Có thể chẩn đoán:** log và exit code giúp phân biệt timeout, lỗi kết nối, lỗi HTTP và lỗi ứng dụng.

Nếu endpoint health kiểm tra database, nên dùng một thao tác nhẹ và timeout riêng. Nếu database lỗi, cần xác định chính sách mong muốn: instance có nên ngừng nhận traffic, tiếp tục phục vụ chức năng không phụ thuộc database hay được thay thế? Không có một đáp án phù hợp cho mọi kiến trúc.

Tránh tạo health check chỉ gọi chính cổng public qua load balancer. Điều đó có thể kiểm tra nhầm một instance khác hoặc tạo vòng phụ thuộc. Kiểm tra cục bộ thường nên gọi loopback hoặc một giao diện nội bộ được thiết kế riêng.

## 13. Thực hành: tạo và quan sát health status

Ví dụ sau sử dụng một HTTP endpoint cục bộ. Giả sử image đã có Python và ứng dụng cung cấp **/health** trên cổng 8080.

### Bước 1: Thêm HEALTHCHECK vào Dockerfile

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=2 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]
CMD ["python", "app.py"]
~~~

### Bước 2: Build và chạy

~~~bash
docker build -t health-lab:1.0 .
docker run -d --name health-lab -p 8080:8080 health-lab:1.0
~~~

### Bước 3: Quan sát trạng thái

~~~bash
docker ps
docker inspect --format '{{.State.Health.Status}}' health-lab
docker inspect --format '{{json .State.Health.Log}}' health-lab
~~~

Trong giai đoạn đầu, trạng thái có thể là **starting**. Khi endpoint trả kết quả thành công, trạng thái chuyển thành **healthy**.

### Bước 4: Tạo tình huống kiểm tra thất bại

Nếu ứng dụng có endpoint thử nghiệm cho phép mô phỏng lỗi, hãy bật chế độ lỗi rồi quan sát health status sau đủ số lần kiểm tra. Không nên cố ý dừng tiến trình chính nếu mục tiêu là quan sát sự khác nhau giữa running và unhealthy.

Kiểm tra:

~~~bash
docker inspect --format '{{.State.Status}}' health-lab
docker inspect --format '{{.State.Health.Status}}' health-lab
docker ps
~~~

Container có thể vẫn ở trạng thái **running** trong khi health status là **unhealthy**. Đây là điểm cốt lõi của bài học.

### Bước 5: Khôi phục và dọn dẹp

Khôi phục endpoint về trạng thái thành công và quan sát health status trở lại **healthy**. Sau thực hành:

~~~bash
docker rm -f health-lab
~~~

## 14. Những nhầm lẫn thường gặp

**“Container running nghĩa là ứng dụng healthy.”** Running chỉ cho biết tiến trình chính còn hoạt động. Health check có thể báo unhealthy khi ứng dụng không phản hồi đúng.

**“Container unhealthy sẽ tự restart.”** HEALTHCHECK chỉ cập nhật health status. Restart policy thông thường không tự restart container chỉ vì health status chuyển thành unhealthy.

**“Healthy bảo đảm ứng dụng truy cập được từ Internet.”** Health check thường chạy bên trong container. Nó không xác nhận port publishing, firewall, DNS, TLS hoặc load balancer.

**“Một endpoint trả 200 chứng minh toàn bộ hệ thống tốt.”** Endpoint chỉ kiểm tra những điều kiện được lập trình. Các chức năng nghiệp vụ khác vẫn có thể lỗi.

**“Start period là thời gian Docker không chạy health check.”** Docker vẫn có thể chạy kiểm tra trong giai đoạn này; start period thay đổi cách tính các lần thất bại.

**“Có thể dùng curl trong mọi image.”** Image tối giản có thể không có curl, wget hoặc shell. Lệnh health check phải dùng công cụ thực sự có trong image.

**“Docker HEALTHCHECK tương đương Kubernetes probes.”** HEALTHCHECK cung cấp một health status tổng quát. Readiness, liveness và startup probes của Kubernetes cần được khai báo riêng.

**“Health check càng thường xuyên càng tốt.”** Interval quá ngắn làm tăng tải và dễ tạo trạng thái dao động. Cần chọn chu kỳ theo thời gian phản hồi và mục tiêu phát hiện lỗi.

## 15. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Container có trạng thái **running** nhưng health status **unhealthy**. Hai trạng thái này có mâu thuẫn không? Vì sao?
2. Một ứng dụng cần 45 giây để khởi động. Nên xem xét cấu hình **--start-period**, **--interval** và **--retries** như thế nào?
3. Health check trả mã 1 một lần rồi lần tiếp theo trả mã 0. Health status sẽ thay đổi ra sao?
4. Vì sao endpoint health kiểm tra một database dùng chung có thể làm nhiều replica cùng unhealthy khi database tạm thời mất kết nối?
5. HEALTHCHECK chuyển container sang unhealthy nhưng container vẫn chạy. Vì sao Docker không tự restart container chỉ dựa trên trạng thái này?
6. Một image distroless không có shell hoặc curl. Hãy đề xuất cách triển khai phép kiểm tra mà không giả định các công cụ đó có sẵn.
7. Vì sao health check nội bộ thành công vẫn chưa chứng minh client bên ngoài có thể kết nối qua DNS và load balancer?
8. Khi chuyển ứng dụng từ Docker Compose sang Kubernetes, cần làm gì với readiness, liveness và startup probes?

## 16. Ghi nhớ

- **HEALTHCHECK** khai báo một phép kiểm tra định kỳ chạy bên trong container và cập nhật health status.
- Health status gồm **starting**, **healthy** và **unhealthy**; nó độc lập với trạng thái vòng đời **running** hoặc **exited**.
- **--interval**, **--timeout**, **--start-period**, **--start-interval** và **--retries** điều chỉnh nhịp kiểm tra và cách tính thất bại.
- Lệnh kiểm tra phải có trong image, trả mã 0 khi thành công và mã 1 khi thất bại; mã 2 được dành riêng.
- HEALTHCHECK không tự dừng hoặc restart container, không tự publish port và không bảo đảm mọi chức năng nghiệp vụ đều hoạt động.
- Readiness, liveness và startup là những tín hiệu có mục đích riêng ở tầng điều phối; cần cấu hình theo nền tảng triển khai.
- Một health check tốt phải nhẹ, có timeout, phản ánh đúng mục tiêu, tránh lộ dữ liệu nhạy cảm và có thể chẩn đoán khi thất bại.
