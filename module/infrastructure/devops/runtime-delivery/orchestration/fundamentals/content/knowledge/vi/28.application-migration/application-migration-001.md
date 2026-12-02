# Khảo sát cấu hình, dữ liệu và phụ thuộc trước khi đưa ứng dụng lên cụm

Đưa một ứng dụng lên cụm container làm thay đổi môi trường thực thi, cách cấp cấu hình, nơi lưu dữ liệu và đường kết nối tới các dịch vụ xung quanh. Nếu chỉ đóng gói mã nguồn thành image rồi triển khai, ứng dụng có thể khởi động nhưng không đăng nhập được vào cơ sở dữ liệu, không tìm thấy tệp đã lưu, không gọi được API bên ngoài hoặc mất dữ liệu khi container được tạo lại.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học tìm hiểu cách điều phối workload trên cụm thông qua trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời workload. Vì vậy, trước khi chọn Deployment, StatefulSet, Service hay PersistentVolumeClaim, cần hiểu ứng dụng hiện tại đang chạy như thế nào và cần những điều kiện gì để tiếp tục hoạt động ổn định trên cụm.

Khảo sát trước triển khai tạo ra một bức tranh có thể kiểm chứng về ba nhóm thông tin: cấu hình quyết định hành vi của ứng dụng, dữ liệu mà ứng dụng đọc và ghi, cùng các phụ thuộc cần thiết để hoàn thành một luồng xử lý. Kết quả khảo sát là đầu vào cho thiết kế workload, mạng, lưu trữ, bảo mật và kế hoạch chuyển đổi.

## 1. Xác định phạm vi và hiện trạng ứng dụng

Trước tiên, xác định chính xác thành phần nào sẽ được chuyển lên cụm. Một hệ thống được gọi chung là một ứng dụng có thể bao gồm giao diện web, API, worker xử lý nền, cơ sở dữ liệu, bộ nhớ đệm, message broker và các tác vụ chạy theo lịch. Một số thành phần có thể được chuyển cùng lúc; một số khác vẫn được cung cấp bởi hệ thống bên ngoài.

Với từng thành phần, ghi lại:

- Tên, chức năng và nhóm chịu trách nhiệm vận hành.
- Phiên bản mã nguồn, runtime, thư viện hệ thống và kiến trúc CPU đang sử dụng.
- Lệnh build, lệnh khởi động, thư mục làm việc, cổng lắng nghe và giao thức phục vụ.
- Số tiến trình hoặc instance đang chạy; thành phần nào chạy liên tục, thành phần nào chạy theo lịch hoặc theo sự kiện.
- Môi trường hiện tại, cách triển khai, cách cập nhật phiên bản và cách khôi phục khi triển khai lỗi.
- Nguồn quan sát hiện có như log, metric, trace, cấu hình giám sát và lịch sử sự cố.

Có thể bắt đầu từ repository, Dockerfile, file cấu hình triển khai, pipeline CI/CD và tài liệu vận hành. Sau đó đối chiếu với môi trường đang chạy. File cấu hình có thể đã lỗi thời; biến môi trường hoặc kết nối thực tế đôi khi chỉ xuất hiện trong cấu hình của máy chủ hay nền tảng triển khai.

Phạm vi khảo sát cần bao gồm cả các thành phần không nằm trong image. Ví dụ, một API có thể phụ thuộc vào PostgreSQL được quản lý bên ngoài, Redis dùng chung, dịch vụ gửi email và cổng thanh toán. Chuyển API lên cụm không tự động chuyển các dịch vụ này theo.

## 2. Khảo sát cấu hình

Cấu hình là các giá trị điều khiển hành vi của ứng dụng mà thông thường có thể thay đổi giữa môi trường phát triển, kiểm thử và sản xuất mà không cần sửa mã nguồn. Cần tìm cả cấu hình trong file, biến môi trường, tham số dòng lệnh, cấu hình máy chủ, cấu hình trong cơ sở dữ liệu và giá trị được cung cấp bởi nền tảng triển khai.

### 2.1. Phân loại cấu hình

| Nhóm | Ví dụ cần tìm | Câu hỏi khảo sát |
|---|---|---|
| Môi trường chạy | `APP_ENV`, chế độ debug, múi giờ, locale | Giá trị nào thay đổi theo môi trường? |
| Kết nối dịch vụ | hostname, port, URL, tên database, topic hoặc queue | Dịch vụ nằm ở đâu và được phân giải tên như thế nào? |
| Xác thực | username, password, token, API key, certificate | Bí mật được cấp, xoay vòng và thu hồi ra sao? |
| Tính năng | feature flag, giới hạn nghiệp vụ, chế độ tích hợp | Có thể bật/tắt tính năng mà không build lại image không? |
| Tài nguyên và hiệu năng | số worker, pool kết nối, cache size, timeout | Giá trị có phù hợp với giới hạn CPU và bộ nhớ trên cụm không? |
| Tệp và đường dẫn | thư mục upload, thư mục tạm, đường dẫn certificate | Đường dẫn nào cần ghi và dữ liệu nào phải tồn tại sau khi container thay thế? |
| Vận hành | log level, endpoint giám sát, cấu hình tracing | Có thể thay đổi mức quan sát an toàn khi ứng dụng đang chạy không? |

Không chỉ ghi tên biến. Với mỗi mục, ghi nguồn cấp giá trị, kiểu dữ liệu, giá trị mặc định, tính bắt buộc, môi trường áp dụng, chủ sở hữu và cách kiểm tra. Cần xác định thứ tự ưu tiên nếu ứng dụng đọc cùng một cấu hình từ nhiều nguồn, chẳng hạn file cấu hình bị ghi đè bởi biến môi trường.

### 2.2. Tách cấu hình thông thường khỏi dữ liệu bí mật

Trong Kubernetes, ConfigMap phù hợp với dữ liệu cấu hình không nhạy cảm như tên môi trường, địa chỉ dịch vụ hoặc mức log. Secret dành cho thông tin nhạy cảm như mật khẩu, token và khóa truy cập. Việc đưa giá trị vào Secret không tự động giải quyết toàn bộ yêu cầu bảo mật: cần kiểm soát quyền đọc bằng RBAC, cấu hình mã hóa dữ liệu lưu trữ của cụm, giới hạn phạm vi truy cập và có quy trình xoay vòng bí mật.

Không đưa mật khẩu, private key hoặc token thật vào Git, Dockerfile, image, log hay ví dụ cấu hình. Với hệ thống sản xuất, có thể dùng secret manager bên ngoài và cơ chế đồng bộ phù hợp để cấp bí mật cho workload. Cần kiểm tra ứng dụng có đọc lại bí mật khi được cập nhật hay cần khởi động lại.

Ví dụ một phần cấu hình không nhạy cảm của API đơn hàng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config
data:
  APP_ENV: "production"
  LOG_LEVEL: "info"
  DB_HOST: "orders-db.example.internal"
  DB_PORT: "5432"
```

Manifest trên chỉ minh họa cách biểu diễn cấu hình thông thường. Giá trị kết nối trong môi trường thật phải được xác nhận với người quản trị dịch vụ. Thông tin xác thực cơ sở dữ liệu được quản lý riêng như bí mật, không thêm vào ConfigMap.

### 2.3. Kiểm tra tính tương thích của cấu hình

Khi chuyển môi trường, hostname `localhost` thường là dấu hiệu cần xem xét: bên trong container, `localhost` trỏ tới chính container đó. Nếu database chạy ở workload hoặc hệ thống khác, ứng dụng phải dùng tên dịch vụ hoặc địa chỉ phù hợp. Tương tự, địa chỉ IP cố định, đường dẫn file trên máy chủ cũ, timezone mặc định, proxy, chứng thư CA và biến môi trường riêng của nền tảng cũ đều có thể gây lỗi.

Với mỗi cấu hình, kiểm tra ít nhất ba điều: ứng dụng có nhận được giá trị hay không; giá trị có đúng với môi trường đích hay không; và thay đổi giá trị có yêu cầu build lại image hoặc khởi động lại workload hay không. Nên kiểm tra cấu hình bắt buộc ngay khi khởi động và trả về lỗi rõ ràng nếu thiếu, thay vì để ứng dụng hoạt động một phần rồi thất bại ở một luồng nghiệp vụ muộn hơn.

## 3. Khảo sát dữ liệu và trạng thái

Container có vòng đời thay đổi: Pod có thể bị thay thế khi cập nhật, tự phục hồi hoặc được schedule sang node khác. Dữ liệu chỉ tồn tại trong filesystem của container có thể mất khi container bị tạo lại. Vì vậy, phải phân biệt dữ liệu tạm thời với dữ liệu cần lưu bền vững trước khi quyết định cách triển khai.

### 3.1. Lập bản đồ dữ liệu

Với mỗi loại dữ liệu, xác định nơi lưu hiện tại, thành phần sở hữu, cách đọc/ghi, mức độ quan trọng và thời gian lưu giữ. Những nơi thường bị bỏ sót gồm thư mục upload, file xuất báo cáo, file phiên làm việc, dữ liệu hàng đợi, file khóa, dữ liệu tìm kiếm và bản sao cục bộ của ứng dụng.

| Loại dữ liệu | Đặc điểm | Hướng khảo sát khi lên cụm |
|---|---|---|
| Dữ liệu nghiệp vụ trong database | Cần tính bền vững và tính nhất quán | Xác định database đích, schema, quyền, backup và kế hoạch chuyển dữ liệu |
| Tệp người dùng hoặc tệp nghiệp vụ | Có thể lớn, cần truy cập lâu dài | Xác định object storage hoặc volume, quyền truy cập và chính sách lưu giữ |
| Cache | Có thể tái tạo nhưng ảnh hưởng hiệu năng khi mất | Xác định TTL, khả năng khởi tạo lại và mức độ phụ thuộc vào cache |
| Queue hoặc stream | Có thể chứa công việc chưa xử lý | Xác định durability, retention, thứ tự, consumer group và cách xử lý message tồn đọng |
| File tạm và dữ liệu trung gian | Thường có thể tạo lại | Xác định dung lượng, thời gian sống và nơi ghi tạm phù hợp |
| Session hoặc trạng thái trong bộ nhớ | Có thể gắn với một instance | Xác định cách chia sẻ hoặc chuyển sang cơ chế lưu trạng thái dùng chung |

Đo dung lượng hiện tại và tốc độ tăng trưởng, đồng thời tìm hiểu tải đọc/ghi, kích thước bản ghi hoặc file, thời điểm tải cao và yêu cầu độ trễ. Với database, cần biết phiên bản, engine, schema, extension, collation, cơ chế replication, tài khoản ứng dụng và các tác vụ bảo trì. Với file, cần biết quyền sở hữu, permission, cấu trúc thư mục và liệu nhiều instance có cần đọc hoặc ghi cùng một nội dung hay không.

### 3.2. Xác định yêu cầu lưu trữ trên cụm

PersistentVolume (PV) đại diện cho tài nguyên lưu trữ trong cụm; PersistentVolumeClaim (PVC) là yêu cầu sử dụng tài nguyên lưu trữ của workload. StorageClass mô tả cách hệ thống cung cấp volume. Khi khảo sát, cần xác định dung lượng, access mode, hiệu năng, khả năng mở rộng, snapshot, backup, vùng sẵn sàng và chính sách giữ lại hoặc xóa volume.

Không phải mọi volume đều có thể được nhiều Pod ghi đồng thời. Cần đối chiếu yêu cầu chia sẻ dữ liệu với access mode và khả năng thực tế của storage backend. Nếu ứng dụng chỉ cần lưu file tạm, có thể dùng vùng lưu trữ tạm của Pod với giới hạn dung lượng phù hợp. Nếu dữ liệu phải tồn tại qua lần thay thế Pod, cần một cơ chế lưu trữ bền vững hoặc dịch vụ lưu trữ bên ngoài.

Không nên mặc định chạy database sản xuất bên trong một container đơn giản chỉ vì ứng dụng đã được container hóa. Nếu chuyển database lên cụm, phải khảo sát riêng yêu cầu về StatefulSet, volume, backup, phục hồi, replication, nâng cấp và vận hành. Nếu database tiếp tục nằm ngoài cụm, phải xác minh đường mạng, DNS, chứng thư, quyền truy cập và năng lực kết nối từ các node hoặc Pod.

### 3.3. Lập kế hoạch chuyển dữ liệu

Kế hoạch chuyển dữ liệu cần trả lời: dữ liệu nào được chuyển, chuyển từ đâu tới đâu, bằng công cụ nào, mất bao lâu, làm sao xác nhận tính đầy đủ và có thể quay lui bằng cách nào. Các cách thường gặp gồm sao lưu rồi phục hồi, xuất/nhập theo lô, đồng bộ thay đổi liên tục hoặc kết hợp nạp dữ liệu ban đầu với cơ chế bắt kịp thay đổi.

Trước khi chuyển, xác định cửa sổ dừng ghi hoặc cơ chế giữ đồng bộ trong thời gian cutover. Kiểm thử số lượng bản ghi, checksum hoặc đối soát theo nghiệp vụ; kiểm tra encoding, timezone, khóa ngoại, sequence và quyền. Phải thử phục hồi bản backup, vì một file backup chưa được kiểm tra chưa chứng minh rằng dữ liệu có thể khôi phục. Ghi rõ RPO (mức mất dữ liệu có thể chấp nhận) và RTO (thời gian khôi phục mục tiêu) nếu hệ thống có yêu cầu về tính liên tục.

## 4. Khảo sát phụ thuộc

Phụ thuộc là thành phần hoặc điều kiện bên ngoài mà ứng dụng cần để khởi động hay xử lý một yêu cầu. Chúng có thể nằm trong cùng cụm, ở mạng nội bộ, trên nền tảng đám mây hoặc do nhà cung cấp bên thứ ba vận hành.

### 4.1. Nhận diện các nhóm phụ thuộc

- **Runtime và hệ điều hành:** phiên bản ngôn ngữ, thư viện native, binary hệ thống, font, timezone database, CA bundle và kiến trúc CPU.
- **Dịch vụ dữ liệu:** database, cache, search engine, object storage, message broker và dịch vụ lưu trữ file.
- **Dịch vụ nghiệp vụ:** xác thực, thanh toán, gửi email/SMS, bản đồ, đối tác và API bên ngoài.
- **Mạng và định danh:** DNS, hostname, port, giao thức, proxy, firewall, NetworkPolicy, TLS, certificate và cơ chế cấp danh tính.
- **Tác vụ nền:** worker, scheduler, cron job, consumer, webhook và tiến trình xử lý định kỳ.
- **Vận hành:** hệ thống log, metric, tracing, cảnh báo, quản lý bí mật và hệ thống triển khai.

Với từng phụ thuộc, ghi rõ bên cung cấp, mục đích sử dụng, vị trí, giao thức, port, cách xác thực, hướng kết nối, mức độ quan trọng và người sở hữu. Xác định phụ thuộc nào cần có trước khi ứng dụng khởi động, phụ thuộc nào chỉ cần khi xử lý một tính năng, và phụ thuộc nào có thể tạm thời không sẵn sàng.

### 4.2. Vẽ luồng kết nối

Một danh sách hostname đơn lẻ chưa thể hiện được toàn bộ luồng. Hãy mô tả thành phần gọi, thành phần nhận, giao thức, cổng, mục đích và điều kiện bảo mật. Ví dụ:

```mermaid
flowchart LR
    U[Người dùng] -->|HTTPS| Ingress[Ingress]
    Ingress -->|HTTP| API[Orders API]
    API -->|TCP 5432| DB[(PostgreSQL)]
    API -->|TCP 6379| Cache[(Redis)]
    API -->|AMQP| MQ[Message broker]
    API -->|HTTPS| Pay[Payment API]
    Worker[Orders worker] -->|AMQP| MQ
    Worker -->|TCP 5432| DB
    API -->|HTTPS| Store[Object storage]
```

Sơ đồ chỉ là ví dụ về một ứng dụng đơn hàng. Khi khảo sát hệ thống thật, phải xác minh từng kết nối bằng cấu hình, log, trace, tài liệu hoặc quan sát lưu lượng được phép. Không suy luận rằng hai thành phần có thể kết nối chỉ vì chúng cùng nằm trong một cụm.

Trên Kubernetes, Service cung cấp điểm truy cập ổn định cho workload trong cụm; DNS nội bộ giúp thành phần tìm Service theo tên. Với dịch vụ bên ngoài, cần xác định hostname và đường egress từ cụm. NetworkPolicy có thể giới hạn luồng vào/ra nếu CNI hỗ trợ chính sách tương ứng. Cũng cần kiểm tra firewall, route, proxy, TLS và allowlist IP ở hệ thống đích. Nếu nhà cung cấp bên ngoài chỉ cho phép một dải IP nguồn, phải xác định cơ chế egress phù hợp của cụm.

### 4.3. Kiểm tra hành vi khi phụ thuộc gặp sự cố

Ghi nhận timeout, retry, backoff, circuit breaker và giới hạn pool kết nối. Retry không giới hạn có thể làm tăng tải lên dịch vụ đang lỗi. Với thao tác không idempotent như thanh toán hoặc tạo đơn, retry cần có cơ chế chống thực hiện trùng. Xác định ứng dụng có thể tiếp tục phục vụ một phần khi cache, dịch vụ email hoặc hệ thống phân tích không sẵn sàng hay không.

Phân biệt lỗi DNS, lỗi kết nối TCP, lỗi TLS, lỗi xác thực và lỗi nghiệp vụ. Mỗi loại cần cách kiểm tra khác nhau. Cần kiểm tra cả chiều gọi đi và chiều gọi vào, bao gồm webhook hoặc callback từ đối tác tới ứng dụng.

## 5. Ghi nhận đặc tính vận hành ảnh hưởng đến workload

Thông tin khảo sát cần đủ để nhóm triển khai chọn loại workload và cấu hình vòng đời phù hợp:

- **Tiến trình:** lệnh khởi động, PID 1, cách nhận tín hiệu dừng, thời gian shutdown và khả năng hoàn tất công việc đang xử lý.
- **Sức khỏe:** endpoint hoặc lệnh kiểm tra startup, readiness và liveness; điều kiện nào cho biết ứng dụng đã sẵn sàng nhận traffic.
- **Tài nguyên:** mức CPU và bộ nhớ khi bình thường, khi tải cao, lúc khởi động và khi xử lý tác vụ nền; nhu cầu tăng đột biến.
- **Mở rộng:** có thể chạy nhiều replica hay không; có trạng thái cục bộ, file lock, tác vụ singleton hoặc giới hạn số consumer không.
- **Hệ thống tệp và quyền:** thư mục cần ghi, UID/GID, quyền truy cập, yêu cầu chạy privileged, hostPath hoặc host networking.
- **Log và giám sát:** log có thể ghi ra stdout/stderr không; metric, trace và thông tin định danh request có được giữ khi request đi qua nhiều replica không.

Các thông tin này liên kết trực tiếp với scheduling, tự phục hồi và autoscaling. Ví dụ, một ứng dụng ghi session trong bộ nhớ của từng Pod có thể gặp lỗi khi request tiếp theo được chuyển sang replica khác. Một worker không xử lý tín hiệu dừng có thể bị kết thúc giữa lúc cập nhật. Một container ghi file lâu dài vào filesystem riêng sẽ gặp mất dữ liệu khi Pod bị thay thế.

## 6. Quy trình khảo sát có thể áp dụng

Thực hiện theo một trình tự có thể lặp lại và lưu bằng chứng cho từng kết luận:

1. **Lập danh sách thành phần.** Liệt kê API, giao diện, worker, scheduler, database và dịch vụ liên quan; xác định phạm vi chuyển đổi.
2. **Thu thập cấu hình.** Đọc file triển khai, biến môi trường, tham số khởi động và cấu hình ở nền tảng hiện tại. Đối chiếu với giá trị thực tế mà ứng dụng đang nhận.
3. **Lập bản đồ dữ liệu.** Tìm database, volume, thư mục ghi, cache, queue và session; phân loại dữ liệu bền vững, tạm thời và có thể tái tạo.
4. **Lập bản đồ phụ thuộc.** Theo dõi luồng nghiệp vụ chính từ đầu đến cuối; ghi lại kết nối nội bộ, bên ngoài, giao thức, xác thực và yêu cầu mạng.
5. **Quan sát khi chạy.** Dùng log, metric, trace và kiểm tra kết nối trong môi trường được phép để phát hiện phụ thuộc ẩn hoặc cấu hình không còn được tài liệu hóa.
6. **Xác nhận với người sở hữu.** Hỏi nhóm phát triển, dữ liệu, mạng, bảo mật và vận hành về yêu cầu, giới hạn, lịch bảo trì và cách khôi phục.
7. **Kiểm chứng trong môi trường thử nghiệm.** Dùng cấu hình gần với môi trường đích; xác nhận ứng dụng khởi động, truy cập dữ liệu, gọi được dịch vụ cần thiết và xử lý được tình huống phụ thuộc tạm thời lỗi.
8. **Chốt hồ sơ khảo sát.** Ghi các giả định chưa được xác minh, rủi ro, quyết định cần đưa ra và người chịu trách nhiệm trước khi thiết kế triển khai.

Không thu thập bí mật bằng cách sao chép chúng vào tài liệu khảo sát. Chỉ ghi tên tham chiếu, nơi quản lý, chủ sở hữu và quy trình cấp quyền. Khi cần chạy lệnh kiểm tra, sử dụng tài khoản có phạm vi tối thiểu và tuân thủ quyền truy cập của môi trường.

## 7. Ví dụ: khảo sát dịch vụ đặt hàng

Giả sử hệ thống có `orders-api` nhận yêu cầu, `orders-worker` xử lý đơn bất đồng bộ, PostgreSQL lưu dữ liệu nghiệp vụ, Redis lưu cache và message broker chuyển công việc. API còn gọi cổng thanh toán và object storage.

| Thành phần | Cấu hình cần xác minh | Dữ liệu hoặc phụ thuộc | Câu hỏi trước khi chuyển |
|---|---|---|---|
| `orders-api` | port, log level, URL database, timeout | PostgreSQL, Redis, broker, payment API, object storage | Có thể chạy nhiều replica không? Readiness dựa trên điều kiện nào? |
| `orders-worker` | số worker, concurrency, shutdown timeout | broker, PostgreSQL | Khi Pod dừng, message đang xử lý được ack hoặc phát lại thế nào? |
| PostgreSQL | hostname, port, database, TLS, pool size | đơn hàng và lịch sử giao dịch | Database ở ngoài hay trong cụm? Backup và cutover do ai phụ trách? |
| Redis | endpoint, TTL, namespace | cache hoặc session | Dữ liệu có tái tạo được không? Mất cache có làm sai nghiệp vụ không? |
| Payment API | URL, API key, certificate, timeout | nhà cung cấp thanh toán | Egress có được phép? Retry có gây thanh toán trùng không? |
| Object storage | endpoint, bucket, region, quyền | hóa đơn và tệp đính kèm | Tệp hiện tại cần chuyển không? Có kiểm tra quyền và tính toàn vẹn không? |

Trong ví dụ này, `APP_ENV`, `LOG_LEVEL` và hostname dịch vụ có thể là cấu hình thông thường; API key thanh toán và thông tin xác thực database là bí mật. Đơn hàng trong PostgreSQL và hóa đơn trên object storage cần được bảo toàn. Cache Redis có thể tái tạo nếu hệ thống xác nhận nó không chứa trạng thái nghiệp vụ duy nhất. Message đang chờ xử lý cần được tính đến trong thời điểm chuyển đổi để tránh mất hoặc xử lý trùng công việc.

Nếu API và worker cùng truy cập PostgreSQL, việc chuyển riêng API lên cụm vẫn cần đường kết nối an toàn từ cụm tới database. Nếu worker chạy nhiều replica, phải kiểm tra cơ chế consumer group hoặc khóa để một công việc không bị xử lý đồng thời ngoài ý muốn. Các quyết định triển khai chỉ nên được chốt sau khi những điều kiện này được kiểm chứng.

## 8. Hồ sơ đầu ra và tiêu chí hoàn tất khảo sát

Một hồ sơ khảo sát có thể dùng lại trong thiết kế và triển khai nên gồm:

- Danh mục thành phần, phiên bản, runtime, lệnh chạy và người sở hữu.
- Bảng cấu hình với nguồn cấp, loại dữ liệu, môi trường, mức nhạy cảm và cách cập nhật.
- Bản đồ dữ liệu với nơi lưu, dung lượng, tốc độ tăng trưởng, yêu cầu bền vững, backup và kế hoạch chuyển.
- Sơ đồ phụ thuộc thể hiện chiều kết nối, giao thức, port, xác thực và yêu cầu mạng.
- Đặc tính vận hành: cổng, health check, shutdown, CPU/bộ nhớ, quyền hệ thống và khả năng chạy nhiều replica.
- Danh sách giả định, rủi ro, điểm chưa xác minh, quyết định cần chủ sở hữu phê duyệt và người chịu trách nhiệm.

Khảo sát được xem là đủ để chuyển sang bước thiết kế khi mọi thành phần trong phạm vi đã có chủ sở hữu; cấu hình bắt buộc và bí mật đã được nhận diện; dữ liệu cần bảo toàn đã có nơi lưu và phương án chuyển; các phụ thuộc quan trọng có luồng kết nối được xác minh; yêu cầu vận hành chính đã được ghi lại; và các điểm chưa rõ đều có người chịu trách nhiệm giải quyết.

Chất lượng khảo sát quyết định độ tin cậy của các bước tiếp theo. Khi hiểu rõ ứng dụng cần cấu hình nào, dữ liệu nào phải tồn tại và phụ thuộc nào phải truy cập được, nhóm triển khai mới có cơ sở chọn workload, Service, volume, chính sách mạng và quy trình chuyển đổi phù hợp trên cụm.
