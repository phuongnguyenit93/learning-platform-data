# Quản lý plugin và kiểm tra tính năng thực sự được bật

## 1. Tình huống: bật plugin xong nhưng tính năng vẫn không dùng được

Một đội phát triển muốn quan sát RabbitMQ bằng Management UI, lấy metrics qua Prometheus và thử nghiệm RabbitMQ Streams. Họ nhìn thấy tên `rabbitmq_management`, `rabbitmq_prometheus` và `rabbitmq_stream` trong danh sách plugin rồi kết luận tất cả đã hoạt động. Nhưng ứng dụng vẫn không truy cập được API quản trị, Prometheus không scrape được metrics và Stream client gặp lỗi kết nối.

Vấn đề là **plugin tồn tại trên đĩa**, **được đánh dấu enabled**, **đang chạy trong node** và **tính năng sẵn sàng cho client** là những trạng thái **khác nhau**. Một plugin có thể chưa được bật; đã bật trong danh sách cấu hình nhưng node chưa khởi động lại; đang chạy nhưng listener không bind đúng địa chỉ; hoặc listener hoạt động nhưng bị firewall, TLS, quyền truy cập hay cấu hình phía client ngăn sử dụng.

Bài này thuộc chương **Cấu hình và chính sách** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Trong toàn module, bạn xây dựng messaging bất đồng bộ bằng RabbitMQ, hiểu exchange, queue, binding, routing, gửi nhận qua Java hoặc Spring AMQP và thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Quản lý plugin là một phần quan trọng của vận hành: **không dựa vào một dấu hiệu duy nhất để xác nhận tính năng đã sẵn sàng**.

Sau bài học, bạn có thể:

1. Nhận biết plugin RabbitMQ, sự khác nhau giữa **installed**, **enabled**, **running** và **usable**.
2. Dùng `rabbitmq-plugins` và `rabbitmq-diagnostics` để quản lý, kiểm tra plugin trên **đúng node**.
3. Bật, tắt và kiểm chứng một plugin phổ biến như `rabbitmq_management` hoặc `rabbitmq_prometheus` trong môi trường test.
4. Phân biệt plugin với **feature flag**, policy, queue type và cấu hình broker.
5. Xác minh tính năng đầu-cuối: plugin runtime, listener/port, đường mạng, TLS, xác thực và kết quả API/client.
6. Thiết kế rollout, rollback và kiểm soát rủi ro cho Docker, Kubernetes và cụm nhiều node.

## 2. Mô hình bốn lớp kiểm chứng

```mermaid
flowchart TD
    A[Plugin package có sẵn trên node] --> B{Plugin được enable?}
    B -->|Không| X[Chưa thể sử dụng tính năng]
    B -->|Có| C{Plugin application đang chạy?}
    C -->|Không| Y[Kiểm tra startup / version / dependencies]
    C -->|Có| D{Listener hoặc service endpoint sẵn sàng?}
    D -->|Không| Z[Kiểm tra config, port và network]
    D -->|Có| E{Client được phép và dùng đúng protocol?}
    E -->|Không| W[Kiểm tra TLS / credentials / permission]
    E -->|Có| F[Thử thao tác thực tế, quan sát kết quả]
```

| Mức kiểm tra | Bằng chứng thường dùng | Điều **chưa được** chứng minh |
| --- | --- | --- |
| **Installed** | `rabbitmq-plugins list` nhìn thấy plugin. | Plugin được bật hoặc đang chạy. |
| **Enabled** | `rabbitmq-plugins list -e` hoặc danh sách `enabled_plugins`. | Runtime application khởi động thành công và có listener. |
| **Running** | Trạng thái runtime trong output `rabbitmq-plugins list`/`rabbitmq-diagnostics status`. | Client truy cập được từ ngoài node. |
| **Reachable** | `rabbitmq-diagnostics listeners`, TCP/TLS/HTTP probe từ vị trí client. | Caller được xác thực, ủy quyền và thao tác thành công. |
| **Functional** | HTTP API/metrics/native protocol hoặc hành động end-to-end phù hợp. | Toàn bộ cluster đã cùng cấu hình hoặc có SLA production. |

Các bước này có liên quan nhưng không thay thế nhau. Ví dụ, `curl` tới cổng HTTP trả mã `401 Unauthorized` cho thấy một endpoint đang yêu cầu xác thực, **không** chứng minh tài khoản vận hành có quyền gọi API. Ngược lại, HTTP 200 từ một reverse proxy không tự khẳng định request đã tới đúng node RabbitMQ.

## 3. Plugin, tính năng lõi và feature flag không giống nhau

RabbitMQ cung cấp các tính năng lõi qua broker, một số chức năng qua plugin đi kèm bản phân phối và các plugin của bên thứ ba. Ví dụ thường gặp:

| Tên / nhóm | Công dụng | Kiểm tra thực tế |
| --- | --- | --- |
| `rabbitmq_management` | Management HTTP API và giao diện quản trị. | Plugin running, HTTP listener, API xác thực được. |
| `rabbitmq_prometheus` | Xuất metrics cho Prometheus. | Metrics HTTP listener/endpoint và scrape thành công từ Prometheus. |
| `rabbitmq_stream` | Hỗ trợ giao thức Stream native và các thành phần liên quan. | Plugin/runtime, listener giao thức phù hợp, Stream client kết nối được. |
| `rabbitmq_shovel` | Chuyển message giữa các broker/cluster theo định nghĩa Shovel. | Plugin running **và** Shovel worker/definition hoạt động đúng. |
| `rabbitmq_shovel_management` | Bổ sung khả năng quản trị Shovel qua Management UI/API khi được hỗ trợ. | Management API có phần tương ứng, Shovel vẫn cần cấu hình riêng. |
| `rabbitmq_federation` | Tích hợp Federation cho mô hình liên kết broker. | Plugin và upstream/policy/link được cấu hình, link có trạng thái mong đợi. |
| `rabbitmq_federation_management` | Tích hợp phần quản trị Federation vào Management UI/API. | Không thay thế kiểm tra trạng thái liên kết Federation. |
| Plugin auth backend | Tích hợp một cơ chế xác thực/ủy quyền bên ngoài. | Plugin running, backend cấu hình đúng, tài khoản thực có thể đăng nhập theo chính sách. |
| Community/third-party plugin | Bổ sung tính năng chuyên biệt. | Tương thích đúng phiên bản RabbitMQ/Erlang, provenance và thử nghiệm riêng. |

**Không nhầm lẫn:**

- **Feature flag:** cơ chế tương thích/nâng cấp chức năng của RabbitMQ, được quản lý bằng lệnh và quy tắc riêng; **không đồng nghĩa** một plugin đã được bật. Có thể dùng `rabbitmqctl list_feature_flags` (nếu phiên bản hỗ trợ) để quan sát.
- **Queue type:** classic, quorum hoặc stream là lựa chọn topology/capability của RabbitMQ; không nên suy luận rằng “đã bật Management plugin” sẽ đổi loại queue hoặc nâng cấp queue đang tồn tại.
- **Policy:** cấu hình hành vi cho tập tài nguyên, ví dụ DLX/TTL/queue limits. Một policy đã tồn tại **không** tự bật một plugin bị thiếu.
- **Spring AMQP starter:** dependency của ứng dụng Java; thêm `spring-boot-starter-amqp` không tự cài/bật plugin trên RabbitMQ broker.

Một ví dụ cụ thể: muốn dùng Management HTTP API, service cần bật `rabbitmq_management` trên **broker** và mở đúng listener HTTP. Việc ứng dụng Java cấu hình `spring.rabbitmq.host` chỉ điều khiển kết nối AMQP của client, không làm Management plugin được bật.

## 4. Xem danh sách plugin bằng CLI

Trên máy có RabbitMQ CLI được cấu hình cho node mục tiêu, dùng:

```bash
# Tất cả plugin mà môi trường CLI có thể liệt kê.
rabbitmq-plugins list

# Các plugin được enable (kể cả dependency được enable gián tiếp).
rabbitmq-plugins list -e

# Các plugin được đánh dấu enable tường minh.
rabbitmq-plugins list -E

# Cách dùng và tùy chọn hỗ trợ ở phiên bản đang chạy.
rabbitmq-plugins help
```

Trong output đầy đủ của `rabbitmq-plugins list`, các ký hiệu thông thường biểu thị plugin được bật **tường minh**, bật **gián tiếp do dependency**, và **đang chạy**. Ví dụ hiển thị minh họa, không dùng để suy luận trạng thái trên hệ thống của bạn:

```text
[E*] rabbitmq_management           x.y.z
[e*] rabbitmq_management_agent     x.y.z
[e*] rabbitmq_web_dispatch         x.y.z
[  ] rabbitmq_shovel               x.y.z
```

Trong cách trình bày này, `E` thường cho biết enabled explicitly, `e` là enabled implicitly và dấu `*` cho biết running. Vị trí ký hiệu và định dạng có thể thay đổi theo phiên bản CLI, vì vậy nên đọc phần chú giải được CLI in cùng kết quả. **Không kết luận “running” chỉ vì tên xuất hiện trong `list`.**

### Plugin dependencies và phạm vi node

Khi bật `rabbitmq_management`, RabbitMQ có thể tự xử lý các plugin phụ thuộc như `rabbitmq_management_agent` hoặc `rabbitmq_web_dispatch`. Điều này không có nghĩa người vận hành đã bật từng dependency thủ công. Nếu disable plugin cha, một số dependency có thể được ngừng nếu không còn plugin nào cần chúng.

Lệnh CLI phải nhắm vào **đúng node**, đúng đường dẫn cấu hình và có quyền tương ứng. Trong cluster, trạng thái plugin trên node A **không tự chứng minh** node B/C giống hệt. Không chạy lệnh từ một container quản trị rồi mặc định đó là container đang giữ listener mà bạn muốn kiểm tra.

## 5. Bật plugin Management trong môi trường thực hành

### 5.1. Kiểm tra trước khi bật

1. Xác định RabbitMQ version và node đang chạy.
2. Dùng `rabbitmq-plugins list` xem `rabbitmq_management` có trong phân phối hiện tại không.
3. Kiểm tra Management plugin đã được enable/running chưa và cổng HTTP có bị dịch vụ khác chiếm dụng không.
4. Đảm bảo có quyền thay đổi broker và biết cách rollback; sử dụng vhost/node test, không thử tắt Management UI của production khi đang có người dùng phụ thuộc.

```bash
rabbitmq-diagnostics status
rabbitmq-plugins list
rabbitmq-diagnostics listeners
```

### 5.2. Enable và quan sát kết quả

```bash
# Khi node đang hoạt động và cơ chế CLI online khả dụng.
rabbitmq-plugins enable rabbitmq_management

# Xem enable status và runtime state.
rabbitmq-plugins list -e
rabbitmq-plugins list

# Kiểm tra HTTP listener thực tế.
rabbitmq-diagnostics listeners
```

Ở các phiên bản và môi trường thích hợp, `rabbitmq-plugins enable` có thể bật plugin trực tuyến mà không phải restart toàn bộ RabbitMQ node. Tuy vậy, **không suy diễn mọi plugin đều hot-enable an toàn trong mọi phiên bản**: một số thay đổi plugin/dependency/config yêu cầu kế hoạch restart hoặc tác động tới kết nối đang hoạt động. Nếu lệnh trả lỗi, đọc thông báo và startup log thay vì lập tức restart toàn cluster.

Thông thường Management HTTP listener dùng cổng `15672` khi plugin được bật và chưa được cấu hình cổng khác. Listener này **không phải** AMQP listener `5672`; ứng dụng Spring AMQP vẫn kết nối AMQP với broker theo cấu hình tương ứng.

### 5.3. Kiểm tra HTTP thực sự hoạt động

Từ **máy hoặc container đang cần dùng API**, thử endpoint Management API sau khi đã chuẩn bị credentials có quyền:

```bash
# Ví dụ sử dụng .netrc đã được bảo vệ (không ghi password trong lệnh).
# Tài khoản cần có tag/quyền phù hợp với endpoint API.
curl --netrc --fail --silent --show-error \
  http://127.0.0.1:15672/api/overview
```

Ví dụ giả định request được chạy ở chính namespace có thể truy cập `127.0.0.1:15672`. Nếu chạy từ máy khác, phải dùng đúng hostname/network path của broker hoặc proxy được phép. `.netrc` phải được cấp quyền chặt chẽ, chứa thông tin xác thực theo cơ chế của `curl` và không được commit. Một endpoint trả 401/403 nghĩa là phải kiểm tra authentication/authorization, **không nên tự động tắt bảo mật** để test “thành công”.

Trình tự kết luận nên là:

1. `rabbitmq-plugins list` cho thấy plugin enabled **và running**.
2. `rabbitmq-diagnostics listeners` cho thấy Management HTTP listener đúng port/bind address.
3. Từ vị trí client, kết nối HTTP/TLS thực sự đến được endpoint.
4. API phản hồi thành công khi dùng tài khoản được cấp đúng quyền, và xác nhận đang gọi **đúng broker/node**.

Nếu chỉ đi tới bước 1, chưa có đủ bằng chứng rằng UI/API sẵn sàng phục vụ ứng dụng vận hành.

## 6. Enable online, enable offline và file `enabled_plugins`

RabbitMQ lưu danh sách plugin được bật theo cơ chế startup/configuration (thường trong file `enabled_plugins`). Cần phân biệt thay đổi file cấu hình enable với trạng thái **runtime**.

| Thao tác | Ý nghĩa | Sau thao tác cần làm gì? |
| --- | --- | --- |
| `rabbitmq-plugins enable rabbitmq_management` | Cố bật plugin theo chế độ mặc định của CLI/phiên bản, có thể yêu cầu trao đổi với node. | Xem kết quả lệnh, kiểm tra running, listener, API. |
| `rabbitmq-plugins enable --offline rabbitmq_management` | Cập nhật danh sách plugin cho lần node khởi động phù hợp; không cần plugin chạy ngay. | Khởi động/restart node theo kế hoạch, rồi xác minh runtime. |
| `rabbitmq-plugins disable rabbitmq_management` | Tắt plugin và có thể ngừng các endpoint/chức năng liên quan. | Đánh giá người dùng đang phụ thuộc, kiểm tra plugin và listener sau thay đổi. |
| `rabbitmq-plugins list -e` | Liệt kê các plugin được enable theo trạng thái CLI/nguồn cấu hình. | Đối chiếu running và kiểm thử functionality. |

Không sửa file `enabled_plugins` bằng tay trên node production đang hoạt động chỉ để “tắt nhanh”. CLI, image build hoặc operator nên là nguồn thay đổi được kiểm soát; file viết thủ công phải đúng cú pháp Erlang và tương thích với đường startup. Một lệnh `--offline` thành công **không chứng minh** node đang chạy đã áp dụng thay đổi. Nếu node đang hoạt động, online/offline còn có thể đưa tới khác biệt giữa cấu hình trên đĩa và thực tế cho đến khi restart.

### Tại sao cần chú ý đường dẫn?

Vị trí file `enabled_plugins` và thư mục cài plugin phụ thuộc hệ điều hành, package, Docker image và biến môi trường. Ví dụ, CLI chạy ở host hoặc sidecar nhưng chỉnh một file khác với file node thực sự đọc sẽ khiến kết quả sau restart không như dự kiến. Hãy dùng lệnh/diagnostics và cấu hình startup của **chính môi trường triển khai** để xác định đường dẫn; không suy ra từ vị trí trên máy phát triển.

## 7. Ví dụ thứ hai: bật và xác minh `rabbitmq_prometheus`

Prometheus plugin là một ví dụ rõ ràng cho sự khác biệt giữa “plugin running” và “hệ thống monitoring đã có dữ liệu”.

### 7.1. Bật trong broker test

```bash
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-plugins list -e
rabbitmq-plugins list
rabbitmq-diagnostics listeners
```

Plugin Prometheus thường xuất metrics trên HTTP listener mặc định ở cổng `15692` khi chưa đổi cấu hình. Nhưng con số này phải được xác minh bằng `listeners` và cấu hình thực tế; không giả định một plugin đã bật thì ngay lập tức cổng được mở qua firewall/Kubernetes Service.

### 7.2. Thử metrics endpoint từ vị trí scrape

```bash
# Thử trong môi trường test từ mạng có quyền truy cập listener.
curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics
```

Đáp án đúng không chỉ là “curl exit code bằng 0”; bạn cần thấy dữ liệu metrics hợp lệ, chẳng hạn các dòng metric có định dạng Prometheus và nhãn phù hợp với node được giám sát. Có thể dùng pipeline lọc output khi thực hành, nhưng đừng in toàn bộ metrics production vào ticket vì nhãn/tên có thể để lộ thông tin hệ thống.

**Cẩn trọng bảo mật:** metrics endpoint có thể được cung cấp **không yêu cầu authentication ở cấu hình mặc định thông dụng**, tùy phiên bản/cách triển khai. Không expose cổng này công khai. Giới hạn nguồn scrape bằng firewall, Kubernetes NetworkPolicy/Service/Ingress và tầng xác thực bổ sung nếu kiến trúc yêu cầu.

### 7.3. Plugin running chưa đồng nghĩa Prometheus đang scrape

Để khẳng định monitoring hoạt động, cần kiểm tra thêm:

1. Prometheus target trỏ tới đúng node và endpoint `/metrics`.
2. Kết nối mạng từ **Prometheus server** tới broker được phép; port/TLS/path đúng.
3. Trạng thái scrape là thành công, không có lỗi 404/timeout/TLS.
4. Nhãn và metrics mà dashboard/rule mong đợi thực sự xuất hiện.
5. Trong cluster, cần biết collection strategy đang scrape từng node hay đang dựa trên aggregate metrics, tránh bỏ sót node.

Một dashboard trống có thể do query sai, target không được scrape hoặc metric name thay đổi theo phiên bản, dù `rabbitmq_prometheus` vẫn chạy bình thường trên một node.

## 8. Stream, Shovel và Federation: kiểm tra cả cấu hình vận hành

### 8.1. Plugin Stream

Nếu hệ thống sử dụng **RabbitMQ Stream Protocol** qua client hỗ trợ, ví dụ Java Stream client, cần kiểm tra plugin và listener giao thức Stream phù hợp:

```bash
rabbitmq-plugins enable rabbitmq_stream
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners
```

Cổng TCP thường thấy cho Stream Protocol là `5552` ở cấu hình mặc định thông dụng, nhưng nó có thể đổi hoặc dùng TLS/listener khác tùy phiên bản/config. **Không dùng HTTP Management port** hoặc AMQP port `5672` như thể chúng đều nói cùng một giao thức.

Để chứng minh Stream hoạt động, thực hiện một lượt kết nối **bằng Stream client đúng protocol** và kiểm tra thao tác tạo/sử dụng stream trong vhost được cấp quyền. Một phép TCP connect thành công đến `5552` chỉ chứng minh cổng mở; nó chưa kiểm chứng protocol handshake, user permission hay topology phù hợp.

Plugin `rabbitmq_stream` và **kiểu queue stream** là hai khái niệm liên quan nhưng cần đối chiếu năng lực cụ thể của phiên bản RabbitMQ/AMQP client. Đừng dùng một flag “plugin enabled” làm bằng chứng mọi API/queue type đều sẵn sàng cho một thư viện Java cụ thể.

### 8.2. Shovel

`rabbitmq_shovel` hỗ trợ các định nghĩa chuyển message giữa các endpoint. Có thể bật plugin trong môi trường thử nghiệm:

```bash
rabbitmq-plugins enable rabbitmq_shovel
rabbitmq-plugins list -e
```

Sau đó cần tạo định nghĩa Shovel bằng cơ chế được phiên bản hỗ trợ (runtime parameter, definitions hoặc cấu hình phù hợp), chứ không mặc định “enable là message tự đi từ broker A tới broker B”. Kiểm tra trạng thái worker Shovel, quyền truy cập source/destination, topology và một message test có ID riêng ở đích.

Nếu cần quản lý qua Management UI/API, hãy xem xét `rabbitmq_shovel_management` cùng `rabbitmq_management` theo compatibility của phiên bản đang chạy. Bật một plugin quản trị **không thay thế** plugin nghiệp vụ hoặc định nghĩa chuyển message.

### 8.3. Federation

`rabbitmq_federation` cung cấp khả năng liên kết message flows giữa các broker. Để kiểm tra tính năng thực sự hoạt động cần:

- Plugin và dependencies chạy trên đúng node/broker được giao quản lý.
- Upstream definitions và policy/link phù hợp với vhost, exchange/queue và routing mong muốn.
- Credentials, TLS và mạng giữa các broker hợp lệ.
- Link có trạng thái kết nối mong đợi và một message thử đến đúng nơi.

`rabbitmq_federation_management` chỉ giúp quan sát/quản trị qua UI/API trong triển khai hỗ trợ; không tự tạo upstream và không tự giải quyết lỗi DNS, TLS hoặc quyền truy cập.

## 9. Cài plugin có sẵn khác với plugin bên thứ ba

Nhiều plugin RabbitMQ được đóng gói sẵn cùng bản phân phối nên `rabbitmq-plugins enable <tên>` có thể đủ để bắt đầu. Một plugin bên thứ ba thường đòi hỏi nhiều bước hơn:

1. Chọn **bản phát hành plugin** tương thích chính xác với RabbitMQ, Erlang/OTP và plugin dependencies.
2. Xác minh nguồn tải, chữ ký/checksum và chính sách cấp phép; tránh tải file plugin không đáng tin.
3. Đưa gói plugin (thường là file `.ez` theo cơ chế phiên bản) vào thư mục plugin mà node sẽ quét.
4. Bảo đảm RabbitMQ process có quyền đọc gói; tránh quyền ghi rộng rãi cho service user.
5. Bật plugin bằng CLI hoặc cơ chế build/deployment được phê duyệt.
6. Xác nhận plugin running, feature endpoint/behavior phù hợp và khả năng rollback.

Trong hệ thống sản xuất, không tải plugin mới “nóng” vào từng node thủ công mà không kiểm soát version. Việc plugin thiếu trên một node khi startup có thể làm khác biệt trạng thái giữa các node hoặc gây lỗi khởi động, còn plugin bị loại bỏ trong lần upgrade RabbitMQ có thể làm definitions phụ thuộc plugin không hoạt động.

**Ví dụ plugin community:** một số cơ chế delayed messaging từng được cung cấp qua plugin bên thứ ba như delayed message exchange. Khả năng hỗ trợ, phiên bản tương thích và chiến lược retry/delay thay đổi theo thời gian. Trước khi chọn cho hệ thống trọng yếu, cần đối chiếu tài liệu và lifecycle bảo trì của **phiên bản cụ thể**, không giả định plugin community được bảo đảm hoặc cài sẵn trên mọi bản RabbitMQ.

## 10. Docker: bật plugin bằng cấu hình bất biến

Trong container, một cách thuận tiện để tránh thao tác thủ công sau khi startup là đóng gói danh sách plugin vào image được kiểm soát.

Ví dụ `Dockerfile` cho **môi trường thử nghiệm**:

```dockerfile
# Tag chỉ là ví dụ; pin theo version/digest đã được đội vận hành duyệt.
FROM rabbitmq:4.1-management

# Thay đổi danh sách plugin trong image cho lần node khởi động.
RUN rabbitmq-plugins enable --offline rabbitmq_prometheus
```

Tại thời điểm build, `--offline` cập nhật cấu hình plugin cho node khi container chạy sau này, **không có nghĩa** trong lúc build đã có Prometheus listener đang chạy. Sau khi deploy, vẫn phải xác minh theo từng tầng: `rabbitmq-plugins list` → `rabbitmq-diagnostics listeners` → scrape từ vị trí thực của Prometheus.

### Lưu ý khi deploy container

- File `enabled_plugins` có thể được cung cấp qua image, mount hoặc cơ chế operator; kiểm tra có bị volume/config khác ghi đè không.
- Plugin code/package phải hiện diện bên trong image; chỉ copy danh sách enabled không tạo ra binary plugin bị thiếu.
- Expose container port không đồng nghĩa port được publish ra host hoặc có Kubernetes Service route.
- Không thêm `rabbitmq_prometheus` vào image để rồi vô tình mở metrics endpoint ra internet.
- Khi thay image/RabbitMQ version, cần kiểm tra lại plugin compatibility và cách lưu trữ state của node.
- Restart container phải bảo toàn dữ liệu bằng volume/StatefulSet phù hợp; không xóa volume để “sửa plugin không chạy”.

### Kubernetes / RabbitMQ Cluster Operator

Trong Kubernetes, nên khai báo plugin qua **cơ chế cấu hình được operator/Helm chart của hệ thống hỗ trợ**, thay vì `kubectl exec` vào một pod rồi sửa bằng tay. API/schema khai báo plugin có thể khác giữa các phiên bản operator; hãy kiểm tra CRD hoặc cấu hình chart được tổ chức triển khai.

Sau rollout, kiểm tra từng pod/node:

1. Image và file enable/config thực tế đúng với desired state.
2. Plugin chạy trên đúng pod; dependencies không báo lỗi.
3. Pod/Service expose port phù hợp, NetworkPolicy/Ingress cho phép nguồn client hợp lệ.
4. API/metrics/protocol hoạt động từ bên ngoài pod theo đường network thực tế.
5. StatefulSet/Operator rollout không làm mất quorum, dữ liệu hoặc khả năng phục vụ ngoài mức cho phép.

Đừng xem “Pod Ready” là bằng chứng rằng mọi plugin chạy đúng: readiness check có thể chỉ đo một tín hiệu khác, chẳng hạn broker process hoặc AMQP listener.

## 11. Cluster: trạng thái plugin có thể khác nhau giữa các node

RabbitMQ cluster có nhiều Erlang node. Quản lý plugin thường diễn ra trong **phạm vi node**, trong khi một số metadata, topology và feature flags có quy tắc phối hợp cluster khác. Do đó cần phân biệt:

| Đối tượng | Phạm vi cần nghĩ tới | Hệ quả |
| --- | --- | --- |
| Package plugin có mặt trên disk | Theo image/node. | Một node thiếu package có thể không chạy được plugin dù cấu hình enabled. |
| Enabled/running plugin | Theo node và cách triển khai. | Enable ở node A không chứng minh B/C đang chạy cùng plugin. |
| HTTP/metrics/Stream listener | Theo node/network endpoint. | Load balancer có thể route tới node chưa có tính năng. |
| Cluster feature flags | Theo cơ chế cluster/upgrade của RabbitMQ. | Không dùng lệnh enable plugin để thay việc kiểm tra feature flags. |
| Policy/topology | Có thể áp dụng trên metadata/vhost theo cluster. | Không bảo đảm tất cả listener plugin giống nhau. |

### Cách kiểm chứng khi có nhiều node

1. Liệt kê node của cluster từ công cụ quản trị phù hợp, không chỉ nhìn một Management UI.
2. Trên từng node được triển khai plugin, đối chiếu `rabbitmq-plugins list` và trạng thái running.
3. Kiểm tra listener trực tiếp của từng node: management, metrics, Stream hoặc protocol được dùng.
4. Từ vị trí client, kiểm tra từng endpoint và qua load balancer nếu có; bảo đảm traffic không chuyển sang node thiếu plugin.
5. Thử end-to-end một chức năng thuộc plugin và xem metric/log/trạng thái đúng cluster/node.

Nếu plugin phục vụ luồng message quan trọng, đừng nâng cấp/thay đổi toàn bộ cluster đồng thời. Cần kế hoạch rolling rollout, health check theo chức năng, sự tương thích giữa các version và phương án quay lại khi gặp lỗi.

## 12. Java/Spring AMQP kết nối thành công không chứng minh plugin đã hoạt động

Một ứng dụng Spring Boot có thể kết nối thành công với RabbitMQ qua AMQP:

```yaml
# application.yml phía Java, không phải broker config.
spring:
  rabbitmq:
    host: rabbitmq
    port: 5672
    virtual-host: /
```

Thiết lập này chỉ cấu hình **AMQP client**. Nó không bật `rabbitmq_management`, `rabbitmq_prometheus` hoặc `rabbitmq_stream` trên broker. AMQP listener có thể vẫn hoạt động khi HTTP Management listener hoàn toàn không được enable.

| Cần kiểm tra | Phép thử có ý nghĩa | Bằng chứng thu được |
| --- | --- | --- |
| Java Client/Spring AMQP | Thử kết nối AMQP, publish/consume message có ID riêng. | Giao thức AMQP, authentication và routing của ứng dụng hoạt động. |
| Management | Gọi HTTP API `/api/overview` với credential/permission hợp lệ. | Endpoint quản trị có thể phục vụ yêu cầu được ủy quyền. |
| Prometheus | Scrape `/metrics` từ đúng mạng của Prometheus. | Metrics có thể thu thập và target healthy. |
| Stream | Kết nối bằng native Stream client đến đúng listener. | Handshake/giao thức và thao tác stream được phép. |
| Shovel/Federation | Quan sát link/worker và gửi thử một message tới đích. | Chức năng tích hợp đang chạy, không chỉ plugin loaded. |

Một health check AMQP không nên được dùng như “Management plugin health check”. Ngược lại, UI Management hiển thị dashboard không có nghĩa publisher/consumer xử lý đúng exchange, queue, binding, routing key hoặc acknowledgement.

### Quy trình kiểm chứng từ đầu đến cuối

```mermaid
sequenceDiagram
    participant O as Operator / Test
    participant CLI as RabbitMQ CLI
    participant B as Broker node
    participant NET as Network / TLS
    participant CLIENT as Real client
    O->>CLI: list enabled + running
    CLI-->>O: Plugin runtime state
    O->>B: diagnostics listeners
    B-->>O: Bind address / port
    O->>NET: Kết nối từ vị trí client
    NET-->>O: Reachability / TLS outcome
    O->>CLIENT: Thử API / metrics / protocol
    CLIENT-->>O: Kết quả chức năng thực tế
```

Tên health test nên nói rõ **khả năng**: “Management API trả kết quả từ node A” hoặc “Prometheus scrape target B”, thay vì chỉ “plugin có mặt”.

## 13. Disable plugin, rollback và đánh giá phụ thuộc

Tắt plugin có thể làm mất endpoint HTTP, metrics, liên kết broker hoặc giao thức mà client đang dùng. Với plugin phục vụ production, disable là **một thay đổi hạ tầng**, không phải thao tác vô hại.

### Trình tự an toàn

1. Xác định service, monitoring, API client và các plugin phụ thuộc đang dùng nó.
2. Ghi lại trạng thái trước thay đổi: enabled/running, version, listeners, config, metrics, dependency.
3. Thiết kế đường truy cập/giám sát thay thế, ngưỡng cảnh báo và rollback.
4. Thử trong môi trường độc lập, ghi nhận tác động tới endpoint và dữ liệu.
5. Áp dụng production theo rolling plan đã duyệt, theo dõi từng node và client.

Chỉ thực hành lệnh dưới đây trên broker test:

```bash
rabbitmq-plugins disable rabbitmq_management
rabbitmq-plugins list
rabbitmq-diagnostics listeners
```

Một thao tác disable có thể ảnh hưởng đến các dependency theo cơ chế plugin của phiên bản đang chạy. **Không tắt plugin Management nếu đó là đường quản trị/giám sát duy nhất** khi chưa có phương án thay thế.

Khi rollback bằng `enable`, vẫn cần xác minh lại package, config, listener, port, TLS, quyền và traffic thực tế. Nếu plugin có state/definition riêng như Shovel/Federation, chức năng có thể chưa phục hồi chỉ bằng thao tác enable.

## 14. Bảo mật và rủi ro supply chain của plugin

Mỗi plugin có thể bổ sung port/protocol/API, thành phần chạy trong Erlang VM hoặc tích hợp tới một service bên ngoài. Những nguyên tắc quan trọng:

- **Ít plugin nhất cần thiết:** chỉ enable tính năng có mục đích rõ và người sở hữu vận hành.
- **Giới hạn network:** Management API, Prometheus metrics, Stream listeners chỉ mở tới client được phép; không tự expose ra internet.
- **Authentication/authorization:** user/tag và vhost permissions theo vai trò; không cấp quyền administrator cho ứng dụng chỉ publish/consume.
- **TLS:** kiểm tra certificate chain, hostname và version protocol; không tắt xác minh TLS chỉ để kiểm thử qua lỗi.
- **Quản lý secret:** dùng secret manager/RBAC/file permission, không hardcode cookie/password/token trong Git, image hoặc log.
- **Plugin bên thứ ba:** xác minh nguồn, checksum/chữ ký nếu có, tương thích RabbitMQ/Erlang và lịch bảo trì.
- **Giám sát:** theo dõi plugin startup failure, link disconnection, listener availability, HTTP errors, scrape failures và ảnh hưởng tải.

Prometheus endpoint có thể được cung cấp **không yêu cầu authentication trong cấu hình phổ biến**; điều đó không có nghĩa nó an toàn để mở công khai. NetworkPolicy/firewall và kiểm soát đường scrape là yêu cầu thực tế.

## 15. Chẩn đoán tình trạng “đã enable nhưng không dùng được”

| Triệu chứng | Khả năng thường gặp | Cách xử lý |
| --- | --- | --- |
| Plugin có tên trong `list` nhưng không hoạt động | Chỉ installed, chưa enabled. | Xem `list -e`, `list -E`, runtime state. |
| `list -e` có plugin nhưng không thấy running | Offline enable chưa restart; startup lỗi; version incompatibility. | Xem logs, node status và startup plan. |
| CLI không tìm thấy plugin | Package chưa có trong image hoặc sai plugin path/tên. | Kiểm tra bản phân phối, nguồn gói và dependency. |
| Enable báo lỗi liên lạc node | Sai nodename, Erlang cookie, network hoặc node chưa chạy. | Kiểm tra node target, cookie, logs, connectivity. |
| Management UI timeout | HTTP listener chưa chạy, sai bind IP, port mapping, firewall. | `rabbitmq-diagnostics listeners` và probe từ đúng mạng. |
| Management API trả `401` | Không xác thực được user. | Kiểm tra secret và authentication, không tắt bảo mật. |
| Management API trả `403` | User thiếu tag/permission cần thiết. | Điều chỉnh quyền tối thiểu cho endpoint. |
| Prometheus scrape timeout | Sai port/TLS/path, thiếu Service route hoặc network policy chặn. | Kiểm tra target từ Prometheus, listener, logs. |
| Prometheus target lên nhưng dashboard trống | Query/metric/label khác mong đợi; bỏ sót node. | Xem output metrics và trạng thái scrape từng target. |
| Stream client không kết nối | Sai protocol/port, plugin chưa chạy trên node, TLS hoặc vhost quyền. | Dùng Stream client đúng giao thức, xác minh listener. |
| Shovel enabled nhưng message không qua đích | Chưa có definition, link lỗi, thiếu quyền hoặc routing sai. | Kiểm tra worker/link và message có ID thử. |
| Federation plugin chạy nhưng không có link | Thiếu upstream/policy hoặc không thể kết nối tới broker khác. | Kiểm tra definitions, DNS, TLS, permissions. |
| Node A dùng được, node B không | Image/package/config plugin không đồng nhất. | Kiểm tra theo node, không chỉ qua load balancer. |
| Restart xong plugin “biến mất” | Chỉnh thủ công trong container, file bị operator/image thay thế. | Chuyển desired state sang declarative config. |
| Node không khởi động sau cài plugin | Plugin version không tương thích, dependency hoặc config sai. | Đọc startup logs, rollback package/config theo kế hoạch. |

Không dùng một dấu hiệu thay thế cho cả chuỗi: plugin có thể chạy mà client vẫn gặp lỗi quyền/network, hoặc proxy trả HTTP response khi backend plugin bị sự cố.

## 16. Ma trận kiểm thử local/CI

Chỉ disable plugin, thay đổi cổng hoặc mô phỏng network failure trên broker test riêng; không phá kết nối của người khác.

| Ca | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Trạng thái plugin** | So `rabbitmq-plugins list`, `list -e` và `list -E`. | Phân biệt installed, enabled trực tiếp/gián tiếp, running. |
| **T2 — Management** | Bật plugin, xem listeners, gọi API có xác thực. | HTTP API hoạt động từ đúng vị trí client. |
| **T3 — Offline** | Enable `--offline` rồi khởi động node test. | Không coi thay đổi file là running trước restart. |
| **T4 — Chặn đường mạng** | Dùng firewall/network policy test. | Plugin running nhưng client không reach; chẩn đoán đúng tầng. |
| **T5 — Thiếu quyền** | Gọi API bằng tài khoản không phù hợp. | Phân biệt authentication/authorization với plugin disabled. |
| **T6 — Prometheus** | Scrape `/metrics` từ Prometheus test. | Endpoint hợp lệ, target healthy, metric xuất hiện. |
| **T7 — Stream** | Kết nối native Stream client. | Handshake và thao tác được cấp quyền thành công. |
| **T8 — Cluster** | Kiểm tra node A, B, C riêng biệt. | Phát hiện thiếu plugin/listener ở một node. |
| **T9 — Rollback** | Disable/re-enable plugin thử nghiệm. | Endpoint thay đổi đúng kỳ vọng, dependencies được kiểm tra. |
| **T10 — Restart** | Khởi động lại image/config đã khai báo plugin. | State vẫn phù hợp với desired state sau restart. |

### Checklist xác nhận tính năng thực sự được bật

- [ ] Đã biết tên plugin, RabbitMQ version, node và môi trường cần kiểm tra.
- [ ] Package plugin có mặt và tương thích với RabbitMQ/Erlang/OTP đang dùng.
- [ ] Danh sách enabled đúng dự kiến, gồm dependencies cần thiết.
- [ ] Runtime status cho thấy plugin đang chạy trên node mục tiêu.
- [ ] Listener/endpoint hoặc plugin worker được khởi động đúng.
- [ ] Client từ vùng mạng thực có thể truy cập endpoint và TLS handshake hợp lệ.
- [ ] Xác thực/ủy quyền đúng chính sách, không cấp quyền thừa.
- [ ] Có một phép thử **end-to-end** chứng minh tính năng thực sự hoạt động.
- [ ] Các node trong cluster liên quan đều có cấu hình tương thích.
- [ ] Trạng thái plugin được khai báo trong image/operator/config bền vững, không chỉ sửa thủ công.
- [ ] Có rollback, log, health metric và cảnh báo khi tính năng mất sẵn sàng.

## 17. Câu hỏi tự kiểm tra

1. Vì sao thấy `rabbitmq_management` trong `rabbitmq-plugins list` không đủ chứng minh Management UI đang hoạt động?
2. `list -e` và `list -E` phân biệt hai nhóm enabled nào?
3. Nếu `enable --offline` thành công khi node chưa restart, có thể nói plugin đang running không?
4. `rabbitmq-diagnostics listeners` xác minh điều gì mà `rabbitmq-plugins list -e` không chứng minh?
5. HTTP `401 Unauthorized` và `403 Forbidden` có phải bằng chứng rằng plugin bị disable không?
6. Kết nối `RabbitTemplate` qua AMQP thành công có chứng minh Prometheus metrics đã sẵn sàng không?
7. Làm sao biết Prometheus server thật sự scrape được node sau khi bật `rabbitmq_prometheus`?
8. Native Stream Protocol có bắt buộc dùng cổng AMQP `5672` không?
9. Vì sao Shovel plugin enabled chưa đồng nghĩa có message được chuyển giữa hai broker?
10. Tại sao plugin enabled ở node A không chứng minh cả cluster đã đồng nhất?
11. Plugin, feature flag và queue policy có giống nhau không?
12. Khi cập nhật image RabbitMQ, tại sao cần xem compatibility của plugin bên thứ ba?
13. Tắt Management plugin ở production có thể ảnh hưởng những công cụ/đội vận hành nào?
14. Trong Kubernetes, vì sao khai báo plugin bằng operator/image tốt hơn chỉnh thủ công trong pod?

**Bài tập:** trong broker test, bật `rabbitmq_management` và `rabbitmq_prometheus`; lập bảng ba lớp bằng chứng: (1) enabled/running, (2) listeners và network reachability, (3) HTTP API/metrics có kết quả thực. Sau đó cố ý tạo lỗi quyền hoặc giới hạn network **trong môi trường cô lập** để chỉ ra plugin vẫn running dù client không sử dụng được. Ghi node, plugin, version, endpoint, phép thử và nguyên nhân nếu thất bại.

**Tiêu chí hoàn thành:** quản lý được plugin bằng CLI hoặc cấu hình triển khai có kiểm soát, **phân biệt installed–enabled–running–usable**, xác minh được Management, Prometheus, Stream hoặc tính năng tương đương bằng phép thử thực tế, biết phân biệt plugin với feature flags/policies và có phương án bảo mật, rollout, rollback và kiểm tra từng node trong cluster RabbitMQ phục vụ ứng dụng Java/Spring AMQP.
