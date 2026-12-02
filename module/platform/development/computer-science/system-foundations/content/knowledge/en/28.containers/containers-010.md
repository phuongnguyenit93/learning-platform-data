# Khác biệt giữa container đang chạy, dịch vụ sẵn sàng và ứng dụng khỏe mạnh

Khi triển khai ứng dụng bằng container, trạng thái hiển thị là `running` thường được hiểu nhầm là ứng dụng đã hoạt động bình thường. Trên thực tế, một container có thể đang chạy trong khi tiến trình ứng dụng vẫn khởi tạo, chưa mở cổng phục vụ, chưa kết nối được cơ sở dữ liệu hoặc đang gặp lỗi khiến mọi yêu cầu đều thất bại. Ngược lại, một ứng dụng có thể vẫn xử lý được một số yêu cầu dù một thành phần phụ trợ đang suy giảm.

Cần phân biệt ba khái niệm:

- **Container đang chạy (running):** tiến trình chính của container chưa kết thúc và runtime đang duy trì container ở trạng thái chạy.
- **Dịch vụ sẵn sàng (ready):** ứng dụng đã hoàn tất các bước cần thiết và có thể nhận, xử lý loại lưu lượng mà hệ thống định tuyến đến nó tại thời điểm hiện tại.
- **Ứng dụng khỏe mạnh (healthy):** ứng dụng đang vận hành trong giới hạn chấp nhận được theo các tiêu chí sức khỏe đã xác định, chẳng hạn khả năng xử lý, lỗi, độ trễ và trạng thái các chức năng quan trọng.

Ba khái niệm có liên quan nhưng không thay thế cho nhau. Runtime theo dõi trạng thái container; bộ điều phối hoặc hệ thống cân bằng tải sử dụng tín hiệu readiness để quyết định gửi lưu lượng; ứng dụng và nền tảng giám sát kết hợp nhiều tín hiệu để đánh giá sức khỏe tổng thể. Phân biệt đúng các tín hiệu này giúp tránh đưa ứng dụng chưa sẵn sàng vào phục vụ, khởi động lại nhầm một ứng dụng chỉ đang chờ phụ thuộc và bỏ sót lỗi nghiệp vụ dù container vẫn chạy.

## 1. Trạng thái running chỉ nói gì?

Container là một môi trường thực thi được cô lập bằng các cơ chế của hệ điều hành như namespace và cgroup. Runtime tạo container, thiết lập filesystem, mạng, giới hạn tài nguyên và khởi chạy tiến trình được cấu hình làm tiến trình chính.

Trong Docker, trạng thái vòng đời container thường gồm các trạng thái như `created`, `running`, `paused`, `restarting`, `exited` và `dead`. Khi container ở trạng thái `running`, tiến trình chính của nó vẫn đang tồn tại theo quan sát của runtime. Điều đó không chứng minh rằng ứng dụng đã hoàn tất khởi tạo hoặc đang xử lý yêu cầu đúng.

Ví dụ, tiến trình máy chủ web có thể khởi động trước, sau đó mới:

1. Đọc cấu hình và bí mật từ môi trường.
2. Nạp schema, cache hoặc dữ liệu ban đầu.
3. Thiết lập kết nối đến cơ sở dữ liệu và message broker.
4. Khởi tạo pool kết nối, worker và hàng đợi nội bộ.
5. Đăng ký tuyến HTTP và bắt đầu nhận yêu cầu.

Trong khoảng thời gian giữa bước khởi động tiến trình và lúc ứng dụng sẵn sàng, container vẫn có thể là `running`. Nếu bộ cân bằng tải gửi yêu cầu ngay, người dùng có thể nhận lỗi 5xx, timeout hoặc phản hồi thiếu dữ liệu.

Một trường hợp khác là tiến trình chính còn sống nhưng một worker quan trọng đã chết hoặc bị treo. Nếu chương trình dùng supervisor giữ PID 1 hoạt động, container vẫn có thể ở trạng thái `running` dù chức năng thực tế không còn hoạt động. Do đó, quan sát tiến trình là cần thiết nhưng chưa đủ để đánh giá dịch vụ.

### 1.1. Vòng đời container và trạng thái sức khỏe

Docker tách trạng thái vòng đời container khỏi trạng thái health được tạo bởi lệnh kiểm tra sức khỏe (health check). Khi ảnh container khai báo `HEALTHCHECK`, Docker có thể hiển thị trạng thái health như:

- `starting`: đang trong giai đoạn khởi động hoặc chưa có lần kiểm tra thành công.
- `healthy`: lần kiểm tra gần nhất thành công theo quy tắc health check.
- `unhealthy`: số lần kiểm tra thất bại liên tiếp đã đạt ngưỡng cấu hình.

Một container có thể đồng thời ở trạng thái vòng đời `running` và health `starting`, `healthy` hoặc `unhealthy`. Health check chỉ cho biết lệnh kiểm tra đã trả kết quả như thế nào; nó không tự chứng minh mọi chức năng nghiệp vụ đều đúng.

Ví dụ:

| Trạng thái container | Health status | Diễn giải có thể xảy ra |
|---|---|---|
| `running` | `starting` | Tiến trình đang khởi tạo hoặc chưa có lần kiểm tra thành công |
| `running` | `healthy` | Health check thành công; vẫn cần kiểm tra chất lượng chức năng thực tế |
| `running` | `unhealthy` | Tiến trình còn chạy nhưng health check thất bại liên tiếp |
| `exited` | Không còn trạng thái health đang cập nhật | Tiến trình chính đã kết thúc; cần xem exit code và log |

Trong Docker Engine, trạng thái `unhealthy` tự nó không đồng nghĩa container sẽ được tự động khởi động lại. Restart policy thông thường phản ứng với việc container dừng hoặc thoát, không phải chỉ vì health check báo `unhealthy`. Một hệ thống triển khai bên ngoài có thể quan sát health status và thực hiện hành động bổ sung, nhưng cần cấu hình rõ hành vi đó.

## 2. Dịch vụ sẵn sàng nhận lưu lượng là gì?

**Readiness** trả lời câu hỏi: *Nếu gửi yêu cầu đến instance này ngay bây giờ, nó có thể phục vụ đúng loại yêu cầu đó không?*

Một dịch vụ có thể đã chạy nhưng chưa ready vì:

- Chưa hoàn tất migration hoặc khởi tạo dữ liệu bắt buộc.
- Chưa nạp xong cấu hình hoặc chứng chỉ.
- Chưa thiết lập được kết nối đến phụ thuộc bắt buộc.
- Pool kết nối hoặc worker chưa sẵn sàng.
- Hàng đợi nội bộ đã đầy, không thể nhận thêm công việc.
- Đang tắt có kiểm soát và cần ngừng nhận yêu cầu mới.

Readiness thường là tín hiệu để bộ cân bằng tải hoặc bộ điều phối thêm hay loại instance khỏi tập đích nhận lưu lượng. Nếu một instance không ready, hệ thống nên ngừng định tuyến yêu cầu mới đến instance đó, trong khi vẫn có thể để tiến trình chạy để hoàn tất khởi tạo hoặc phục hồi.

Readiness không nhất thiết có nghĩa mọi phụ thuộc đều hoàn hảo. Một dịch vụ có thể vẫn phục vụ các chức năng chính khi một hệ thống phụ trợ không bắt buộc bị gián đoạn. Quy tắc readiness cần dựa trên khả năng phục vụ thực tế và mức độ quan trọng của từng phụ thuộc.

### 2.1. Readiness khác với liveness

Hai tín hiệu thường bị nhầm lẫn:

- **Liveness** trả lời: tiến trình có còn hoạt động và có khả năng tiếp tục tiến triển không? Nếu liveness thất bại kéo dài, bộ điều phối có thể khởi động lại container.
- **Readiness** trả lời: instance có nên nhận lưu lượng mới vào lúc này không? Nếu readiness thất bại, hệ thống thường loại instance khỏi các endpoint phục vụ, nhưng không cần khởi động lại container.

Ví dụ, ứng dụng đang chờ cơ sở dữ liệu khôi phục. Nó vẫn có thể chạy bình thường và tự kết nối lại khi cơ sở dữ liệu hoạt động. Trong thời gian chờ, readiness có thể báo chưa sẵn sàng để tránh gửi thêm yêu cầu đến instance. Liveness vẫn thành công vì tiến trình không bị treo và có thể phục hồi. Nếu liveness cũng kiểm tra trực tiếp cơ sở dữ liệu, mọi instance có thể bị khởi động lại cùng lúc trong khi nguyên nhân thật nằm ở dịch vụ cơ sở dữ liệu.

### 2.2. Startup probe bảo vệ giai đoạn khởi tạo

Một số ứng dụng cần thời gian khởi động dài để nạp mô hình, đọc dữ liệu lớn hoặc khởi tạo runtime. **Startup probe** cho phép bộ điều phối chờ quá trình khởi tạo hoàn tất trước khi áp dụng các kiểm tra liveness và readiness thông thường.

Startup, readiness và liveness có mục đích khác nhau:

| Tín hiệu | Câu hỏi | Khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn tất khởi tạo chưa? | Có thể tiếp tục thử trong giới hạn; nếu vượt ngưỡng, container bị khởi động lại |
| Readiness | Instance có thể nhận yêu cầu mới không? | Loại instance khỏi tập đích nhận traffic |
| Liveness | Tiến trình có còn hoạt động đúng để tiếp tục không? | Khởi động lại container theo chính sách của bộ điều phối |

Một ứng dụng có thể đang startup nhưng container vẫn running. Sau khi startup thành công, readiness mới xác định instance đã nhận traffic được chưa. Trong lúc phục vụ, liveness tiếp tục phát hiện trường hợp tiến trình bị treo hoặc không còn khả năng phục hồi.

## 3. Ứng dụng khỏe mạnh có nghĩa gì?

**Application health** là đánh giá rộng hơn về việc ứng dụng có đang đáp ứng các tiêu chí vận hành và nghiệp vụ hay không. Một endpoint health trả về HTTP 200 chỉ là một phép đo cụ thể. Nếu endpoint chỉ kiểm tra tiến trình HTTP còn phản hồi, nó có thể báo thành công ngay cả khi thao tác thanh toán, truy vấn dữ liệu hoặc xử lý hàng đợi đang lỗi.

Sức khỏe ứng dụng có thể được nhìn qua nhiều khía cạnh:

- **Khả năng xử lý:** các tuyến quan trọng có phản hồi và hoàn tất công việc không?
- **Độ trễ:** thời gian phản hồi có nằm trong giới hạn mong muốn không?
- **Tỷ lệ lỗi:** số lượng hoặc tỷ lệ yêu cầu thất bại có vượt ngưỡng không?
- **Phụ thuộc:** cơ sở dữ liệu, cache, broker hoặc dịch vụ ngoài có đáp ứng những thao tác bắt buộc không?
- **Tài nguyên:** CPU, bộ nhớ, file descriptor, thread và hàng đợi có bị cạn kiệt không?
- **Tính đúng đắn nghiệp vụ:** dữ liệu và kết quả xử lý có thỏa mãn các bất biến quan trọng không?

Không phải tất cả tiêu chí này đều phù hợp để đặt trong một health check chạy mỗi vài giây. Một kiểm tra quá rộng có thể tạo ra nhiều cảnh báo giả, khiến instance bị loại khỏi traffic dù vẫn phục vụ được phần lớn chức năng. Một kiểm tra quá hẹp lại dễ báo healthy khi một chức năng cốt lõi đã hỏng.

Nên phân biệt:

- **Health check ngắn và ổn định:** kiểm tra trạng thái cần thiết để quyết định có nên gửi traffic hoặc khởi động lại.
- **Giám sát vận hành:** theo dõi latency, error rate, saturation, tài nguyên và các phụ thuộc.
- **Kiểm thử tổng hợp (synthetic check):** thực hiện một luồng nghiệp vụ đại diện từ bên ngoài để kiểm tra trải nghiệm đầu cuối.
- **Kiểm tra tính đúng đắn dữ liệu:** xác minh bất biến, đối soát hoặc tính nhất quán theo chu kỳ thích hợp.

Một ứng dụng có thể ready nhưng đang degraded: nó vẫn phục vụ phần lớn yêu cầu, nhưng độ trễ cao hoặc một chức năng phụ bị lỗi. Tín hiệu degraded nên được ghi nhận và cảnh báo theo mức độ ảnh hưởng, thay vì tự động coi mọi suy giảm là lý do khởi động lại.

## 4. Các tín hiệu này phối hợp với nhau như thế nào?

Mối quan hệ giữa running, readiness và health có thể minh họa bằng các tình huống:

| Tình huống | Container running? | Ready? | Health tổng thể |
|---|---|---|---|
| Tiến trình vừa khởi động, đang nạp dữ liệu | Có | Chưa | Đang khởi tạo |
| Ứng dụng hoạt động bình thường, đủ khả năng phục vụ | Có | Có | Healthy |
| Ứng dụng chạy nhưng phụ thuộc bắt buộc tạm thời không truy cập được | Có | Có thể chưa | Degraded hoặc unhealthy tùy chức năng |
| Tiến trình còn sống nhưng bị deadlock, không xử lý yêu cầu | Có | Không | Unhealthy |
| Instance đang drain để dừng có kiểm soát | Có | Không nhận traffic mới | Có thể vẫn healthy trong lúc hoàn tất yêu cầu cũ |
| Tiến trình chính đã thoát | Không | Không | Không hoạt động |

Bảng này là mô hình khái niệm. Việc một nền tảng hiển thị trạng thái cụ thể còn phụ thuộc vào probe, health check, bộ điều phối và quy tắc định tuyến được cấu hình.

Một luồng triển khai điển hình:

~~~mermaid
flowchart TD
    A["Runtime tạo container"] --> B["Tiến trình chính chạy"]
    B --> C["Ứng dụng khởi tạo"]
    C --> D{"Startup hoàn tất?"}
    D -->|"Chưa"| E["Tiếp tục chờ / kiểm tra startup"]
    E --> D
    D -->|"Rồi"| F{"Readiness đạt?"}
    F -->|"Chưa"| G["Không gửi traffic mới"]
    G --> F
    F -->|"Đạt"| H["Đưa instance vào tập nhận traffic"]
    H --> I["Giám sát readiness và liveness"]
    I --> J{"Liveness thất bại kéo dài?"}
    J -->|"Có"| K["Khởi động lại container"]
    J -->|"Không"| L{"Readiness còn đạt?"}
    L -->|"Không"| G
    L -->|"Có"| H
~~~

Trong quá trình phục vụ, readiness có thể chuyển từ đạt sang không đạt nếu instance quá tải hoặc mất phụ thuộc bắt buộc. Khi khả năng phục vụ trở lại, readiness có thể chuyển về đạt và instance được đưa lại vào tập nhận traffic. Liveness chỉ nên thất bại khi tiến trình không thể tiếp tục tiến triển và việc khởi động lại có cơ hội khắc phục.

## 5. Health check trong Docker

Docker hỗ trợ khai báo `HEALTHCHECK` trong Dockerfile hoặc cấu hình khi tạo container. Lệnh health check được chạy định kỳ trong container; mã thoát thành công biểu thị lần kiểm tra đạt, còn mã thoát khác 0 biểu thị thất bại.

Ví dụ Dockerfile:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD node healthcheck.js

CMD ["node", "server.js"]
~~~

Trong ví dụ, `healthcheck.js` có thể gửi yêu cầu HTTP đến endpoint kiểm tra nội bộ và thoát với mã 0 khi đạt. Các tham số có ý nghĩa:

- `--interval`: khoảng thời gian giữa các lần kiểm tra định kỳ.
- `--timeout`: thời gian tối đa chờ một lần kiểm tra.
- `--start-period`: khoảng khởi động để các lần thất bại ban đầu không bị tính như lỗi thông thường; một lần thành công trong giai đoạn này sẽ kết thúc cách xử lý ưu tiên cho startup.
- `--retries`: số lần thất bại liên tiếp trước khi trạng thái chuyển thành unhealthy.

Lệnh kiểm tra cần có trong image và không nên phụ thuộc vào công cụ không được cài đặt. Với image tối giản, có thể dùng runtime hoặc chương trình nhỏ sẵn có thay vì giả định rằng `curl` luôn tồn tại.

Docker health status giúp người vận hành quan sát tình trạng kiểm tra. Nó không tự loại container khỏi mọi load balancer, không tự ngăn client gửi traffic và cũng không tự restart container chỉ vì health status là unhealthy. Cần tích hợp với hệ thống triển khai hoặc cân bằng tải nếu muốn dùng tín hiệu này để điều phối traffic hay phục hồi.

### 5.1. Health check và thứ tự khởi động trong Docker Compose

Docker Compose có thể dùng trạng thái health của một dịch vụ làm điều kiện khởi động dịch vụ phụ thuộc. Ví dụ:

~~~yaml
services:
  database:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: example
      POSTGRES_DB: appdb
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s

  api:
    build: .
    depends_on:
      database:
        condition: service_healthy
    ports:
      - "8080:8080"
~~~

Compose chờ health check của database thành công trước khi khởi động dịch vụ API theo điều kiện `service_healthy`. Điều này giải quyết một phần vấn đề thứ tự khởi động, nhưng ứng dụng vẫn nên tự xử lý việc kết nối lại khi database mất kết nối sau đó. Điều kiện khởi động ban đầu không phải cơ chế readiness liên tục cho mọi client.

## 6. Readiness, liveness và startup probe trong Kubernetes

Kubernetes cung cấp ba loại probe chính cho container:

- `startupProbe`: xác định ứng dụng đã khởi động xong hay chưa.
- `readinessProbe`: xác định container có sẵn sàng phục vụ hay không.
- `livenessProbe`: xác định container có cần được khởi động lại hay không.

Khi readiness probe thất bại, Pod được đánh dấu không Ready và thông thường không được chọn làm endpoint sẵn sàng của Service. Container vẫn có thể tiếp tục chạy. Khi liveness probe thất bại vượt ngưỡng, kubelet khởi động lại container theo cấu hình. Startup probe giúp ứng dụng khởi động chậm có đủ thời gian trước khi liveness và readiness probe bắt đầu có hiệu lực.

Ví dụ cấu hình:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example/orders-api:1.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 10
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Trong ví dụ, startup probe cho phép tối đa khoảng 300 giây kiểm tra thất bại liên tiếp trước khi coi khởi động không thành công (30 lần, mỗi 10 giây, chưa tính thời gian thực thi probe). Sau khi startup probe thành công, readiness và liveness mới được thực hiện. Readiness được kiểm tra thường xuyên hơn để cập nhật khả năng nhận traffic; liveness có ngưỡng riêng để tránh restart chỉ vì một lỗi thoáng qua.

Các endpoint trong ví dụ cần có ngữ nghĩa riêng:

- `/health/startup` trả thành công khi khởi tạo bắt buộc đã hoàn tất.
- `/health/ready` trả thành công khi instance có thể nhận yêu cầu mới.
- `/health/live` trả thành công khi tiến trình còn có thể tiếp tục hoạt động.

Kubernetes cũng hỗ trợ probe bằng TCP socket, lệnh exec và gRPC tùy phiên bản và cấu hình. Nên chọn kiểu probe phù hợp với cách ứng dụng thể hiện khả năng phục vụ. Không nên dùng một endpoint chung cho cả ba mục đích nếu các tiêu chí thành công khác nhau.

### 6.1. Readiness của Pod và Service

Trong Kubernetes, readiness probe được cấu hình cho từng container, còn trạng thái Ready được tổng hợp ở cấp Pod cùng các điều kiện liên quan. Service chọn các endpoint phù hợp thông qua EndpointSlice; Pod không Ready thông thường không được dùng làm đích nhận traffic thông thường của Service.

Điều này có nghĩa:

- Container có thể ở trạng thái Running nhưng Pod chưa Ready.
- Pod có thể đang Running nhưng chưa xuất hiện như một endpoint sẵn sàng của Service.
- Khi readiness thất bại, Pod có thể vẫn tiếp tục chạy để phục hồi hoặc chờ phụ thuộc.
- Khi readiness trở lại thành công, Pod có thể được đưa lại vào tập endpoint của Service.

Readiness probe không thay thế việc xử lý timeout và retry ở client. Trong lúc một endpoint chuyển trạng thái, vẫn có thể tồn tại yêu cầu đang bay, kết nối đã mở hoặc lưu lượng đi qua một đường mạng khác. Ứng dụng cần hỗ trợ graceful shutdown, drain kết nối và xử lý lỗi ở phía client.

## 7. Thiết kế endpoint health có ý nghĩa

Một endpoint health tốt phải có hợp đồng rõ ràng: kiểm tra điều gì, phụ thuộc vào thành phần nào, thời gian phản hồi tối đa và hành động nào được thực hiện khi kiểm tra thất bại.

Ví dụ, có thể tách ba hàm kiểm tra:

| Endpoint | Tiêu chí | Mục đích sử dụng |
|---|---|---|
| `/health/startup` | Cấu hình, schema, cache và tài nguyên bắt buộc đã khởi tạo | Cho phép chuyển sang các probe tiếp theo |
| `/health/ready` | Instance có thể xử lý yêu cầu quan trọng ngay lúc này | Quyết định nhận hoặc ngừng nhận traffic |
| `/health/live` | Event loop/worker chính còn tiến triển, không mắc kẹt không thể phục hồi | Phát hiện trường hợp cần restart |

Các tiêu chí nên được thiết kế cẩn thận:

1. **Kiểm tra điều kiện có thể hành động.** Một probe thất bại nên dẫn đến hành động có ích như ngừng gửi traffic, chờ khởi tạo hoặc restart có kiểm soát.
2. **Giữ endpoint nhanh và ổn định.** Không nên chạy truy vấn nặng, kiểm tra toàn bộ dữ liệu hoặc gọi chuỗi dịch vụ ngoài dài trong mỗi lần probe.
3. **Phân loại phụ thuộc bắt buộc và tùy chọn.** Nếu một dịch vụ phụ không quan trọng bị lỗi, ứng dụng có thể vẫn ready với chức năng giới hạn.
4. **Tránh vòng lặp phụ thuộc.** Endpoint health không nên cần chính tài nguyên đang bị kiểm tra theo cách khiến probe tự thất bại vì quá tải.
5. **Đặt timeout và ngưỡng hợp lý.** Probe quá nhạy có thể tạo flapping; probe quá chậm có thể phát hiện lỗi muộn.
6. **Bảo vệ endpoint.** Không để endpoint công khai tiết lộ cấu hình, bí mật, địa chỉ nội bộ hoặc chi tiết nhạy cảm về hạ tầng.

### 7.1. Phụ thuộc bị lỗi có nên làm readiness thất bại?

Câu trả lời phụ thuộc vào khả năng phục vụ của ứng dụng. Nếu database chính là nguồn dữ liệu bắt buộc cho mọi yêu cầu, không thể truy cập database có thể khiến instance không ready. Nếu một dịch vụ gửi email bị lỗi nhưng API vẫn tạo đơn hàng và lưu trạng thái thành công, có thể giữ instance ready và đưa email vào hàng đợi để xử lý sau.

Cần cân nhắc tác động của việc đánh dấu không ready trên toàn bộ replica. Nếu mọi replica đều kiểm tra một dịch vụ phụ thuộc chung và cùng chuyển sang not ready khi dịch vụ đó lỗi, toàn bộ ứng dụng có thể bị loại khỏi Service, ngay cả khi một số chức năng vẫn có thể hoạt động. Đôi khi tốt hơn là duy trì readiness cho các chức năng còn phục vụ được, thể hiện trạng thái degraded qua metric và cảnh báo, hoặc tách chức năng thành các dịch vụ độc lập.

Liveness thường không nên phụ thuộc trực tiếp vào database, cache hay API bên ngoài. Nếu một phụ thuộc dùng chung gặp sự cố, restart đồng loạt có thể làm tăng tải khởi động, tạo thêm kết nối và kéo dài thời gian phục hồi. Liveness nên tập trung vào khả năng tiến triển của chính tiến trình.

## 8. Tránh flapping và phục hồi an toàn

**Flapping** xảy ra khi một instance liên tục chuyển giữa ready và not ready, hoặc healthy và unhealthy trong thời gian ngắn. Điều này có thể làm lưu lượng dồn sang các instance còn lại, khiến chúng quá tải và cũng thất bại.

Một số biện pháp giảm flapping:

- Dùng ngưỡng thất bại liên tiếp và khoảng thời gian kiểm tra phù hợp với độ trễ bình thường.
- Đặt timeout đủ dài để bao phủ biến động hợp lý nhưng không che giấu lỗi kéo dài.
- Tránh để một lần timeout ngắn lập tức làm readiness thất bại.
- Dùng hysteresis hoặc thời gian ổn định trước khi chuyển lại sang trạng thái phục vụ, nếu nền tảng hoặc ứng dụng hỗ trợ.
- Theo dõi số endpoint ready và năng lực dự phòng để tránh đưa quá nhiều instance ra khỏi phục vụ cùng lúc.
- Phân biệt lỗi tạm thời với lỗi không thể phục hồi.

Khi cần dừng container, ứng dụng nên hỗ trợ graceful shutdown:

1. Nhận tín hiệu dừng từ runtime hoặc bộ điều phối.
2. Chuyển readiness sang không đạt để ngừng nhận yêu cầu mới.
3. Chờ hoặc từ chối có kiểm soát các yêu cầu mới đang đến trong thời gian drain.
4. Hoàn tất các yêu cầu đang xử lý trong giới hạn thời gian cho phép.
5. Đóng kết nối, flush dữ liệu cần thiết và kết thúc tiến trình.

Readiness và graceful shutdown phối hợp để tránh gửi yêu cầu mới đến instance đang rời hệ thống. Thời gian drain phải phù hợp với thời gian xử lý tối đa, timeout của load balancer và thời gian dừng mà runtime cho phép.

## 9. Quan sát và chẩn đoán từ nhiều tín hiệu

Không nên dựa vào một trạng thái duy nhất để kết luận ứng dụng có khỏe mạnh hay không. Cần kết hợp trạng thái container, probe, log, metric và trace.

| Tín hiệu | Câu hỏi giúp trả lời |
|---|---|
| Container state và exit code | Tiến trình chính còn chạy không? Nếu thoát, mã thoát là gì? |
| Health check/probe result | Lần kiểm tra nào thất bại, endpoint hoặc lệnh nào trả lỗi? |
| Readiness và số endpoint | Có bao nhiêu instance đang nhận traffic? |
| Restart count | Container có bị restart liên tục không? |
| Log ứng dụng | Lỗi khởi tạo, timeout hoặc lỗi nghiệp vụ xuất hiện ở đâu? |
| Metric latency/error/saturation | Ứng dụng có đang chậm, lỗi nhiều hoặc cạn tài nguyên không? |
| Distributed trace | Yêu cầu thất bại ở ứng dụng hay ở một dịch vụ phụ thuộc? |

Ví dụ, nếu container Running, liveness thành công nhưng readiness thất bại, hãy kiểm tra endpoint readiness, khởi tạo và phụ thuộc bắt buộc. Nếu readiness thành công nhưng tỷ lệ lỗi nghiệp vụ tăng, probe có thể đang kiểm tra quá hẹp; cần xem log, metric và trace. Nếu liveness thất bại và restart count tăng, hãy kiểm tra deadlock, cạn tài nguyên, lỗi runtime hoặc probe quá nhạy.

Một dashboard vận hành nên thể hiện đồng thời số replica mong muốn, số replica đang chạy, số replica ready, số lần restart, latency, error rate và tình trạng phụ thuộc. Nhờ vậy, người vận hành phân biệt được vấn đề khởi động, vấn đề định tuyến traffic và suy giảm chất lượng ứng dụng.

## 10. Ví dụ phân tích tình huống

Giả sử một API có ba replica trong Kubernetes. Sau khi triển khai phiên bản mới, cả ba container đều ở trạng thái Running nhưng người dùng nhận nhiều lỗi 503 trong khoảng một phút đầu.

Điều tra cho thấy ứng dụng cần khoảng 40 giây để nạp dữ liệu cấu hình. Trong thời gian đó, tiến trình HTTP đã mở cổng nhưng endpoint readiness trả 503. Nếu không có readiness probe, Service có thể gửi yêu cầu đến các Pod trong khi ứng dụng chưa hoàn tất khởi tạo. Khi cấu hình readiness đúng, các Pod tiếp tục Running nhưng chưa được đưa vào tập endpoint sẵn sàng; sau khi nạp xong dữ liệu, readiness trả thành công và lưu lượng được chuyển đến chúng.

Một tình huống khác: database dùng chung gặp sự cố trong 30 giây. API vẫn chạy, event loop hoạt động nhưng các yêu cầu cần truy vấn dữ liệu không thể hoàn tất. Readiness có thể chuyển sang không đạt nếu database là phụ thuộc bắt buộc cho toàn bộ API. Liveness vẫn nên thành công để tránh restart cả ba replica. Sau khi database phục hồi, ứng dụng kết nối lại và readiness trở lại đạt. Nếu API còn chức năng độc lập với database, thiết kế có thể chọn phục vụ các chức năng đó trong trạng thái degraded thay vì loại toàn bộ replica.

Hai tình huống cho thấy tín hiệu cần gắn với hành động cụ thể. Startup phản ánh hoàn tất khởi tạo; readiness điều khiển nhận traffic; liveness phát hiện tiến trình cần restart; health tổng thể giúp đánh giá chất lượng và tác động của sự cố.

## Kết luận

Container Running chỉ cho biết tiến trình chính chưa kết thúc theo quan sát của runtime. Readiness cho biết instance có nên nhận yêu cầu mới hay không. Health của ứng dụng là đánh giá rộng hơn về khả năng xử lý, độ trễ, lỗi, phụ thuộc, tài nguyên và tính đúng đắn nghiệp vụ.

Docker HEALTHCHECK cung cấp trạng thái kiểm tra sức khỏe của container, còn Kubernetes tách startup, readiness và liveness probe để phục vụ các hành động khác nhau. Một thiết kế tốt cần định nghĩa rõ tiêu chí từng tín hiệu, chọn phụ thuộc phù hợp, đặt timeout và ngưỡng hợp lý, đồng thời kết hợp log, metric và trace để đánh giá tình trạng thực tế.

Khi vận hành hệ thống container, hãy luôn xác định trạng thái nào đang được quan sát, tín hiệu đó kiểm tra điều gì và nền tảng sẽ thực hiện hành động gì khi tín hiệu thay đổi. Phân biệt đúng ba khái niệm running, ready và healthy giúp triển khai an toàn hơn, phục hồi có kiểm soát và duy trì chất lượng dịch vụ.
