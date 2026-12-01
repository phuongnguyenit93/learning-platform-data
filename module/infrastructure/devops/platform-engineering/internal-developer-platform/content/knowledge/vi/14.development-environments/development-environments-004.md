# Kết nối môi trường phát triển với dịch vụ phụ trợ cần thiết

## Ứng dụng chỉ chạy được khi các phụ thuộc cần thiết sẵn sàng

Một môi trường phát triển không chỉ gồm mã nguồn và runtime của ứng dụng. Trong quá trình chạy, một service thường cần database, cache, message broker, object storage, dịch vụ xác thực, API nội bộ hoặc hệ thống giả lập của bên thứ ba. Nếu mỗi lập trình viên phải tự tìm endpoint, xin quyền, tạo dữ liệu và cấu hình kết nối theo cách riêng, việc khởi động dự án sẽ mất nhiều thời gian và dễ phát sinh sai khác giữa máy cá nhân, môi trường dùng chung và CI.

Internal Developer Platform (IDP) có thể chuẩn hóa việc kết nối này như một phần của trải nghiệm phát triển. Nền tảng giúp người dùng khám phá dependency được hỗ trợ, chọn cách sử dụng phù hợp, cấp hoặc liên kết dịch vụ phụ trợ, cung cấp cấu hình kết nối an toàn và hướng dẫn kiểm tra. Mục tiêu là để lập trình viên có thể chạy và kiểm thử ứng dụng với những phụ thuộc cần thiết mà không phải tự ghép các hệ thống hạ tầng.

Một kết nối phát triển tốt cần trả lời được các câu hỏi:

- Ứng dụng cần dịch vụ phụ trợ nào và phiên bản hoặc giao thức nào?
- Nên chạy dependency ngay trên máy, trong container, trong cluster dùng chung hay cấp riêng cho từng người dùng?
- Endpoint và thông tin xác thực được phát hiện, phân phối và xoay vòng như thế nào?
- Môi trường có quyền truy cập đúng phạm vi và dữ liệu phù hợp không?
- Khi dependency chưa sẵn sàng hoặc bị lỗi, người phát triển có thể chẩn đoán ra sao?
- Ai chịu trách nhiệm tạo, cập nhật, hỗ trợ và thu hồi dịch vụ phụ trợ?

Kết nối được thiết kế như một hợp đồng giúp cùng một ứng dụng có thể chạy trong nhiều kiểu môi trường mà không phải thay đổi mã nguồn theo từng máy.

## Xác định dependency của ứng dụng

### Phân biệt service chính và dịch vụ phụ trợ

Service chính là ứng dụng mà nhóm đang phát triển, ví dụ `orders-api`. Dịch vụ phụ trợ (*backing service*) là thành phần mà ứng dụng sử dụng để lưu dữ liệu, trao đổi thông điệp, xác thực hoặc thực hiện một chức năng bên ngoài.

Các loại dependency thường gặp:

| Loại | Công việc hỗ trợ | Ví dụ |
|---|---|---|
| Database quan hệ | Lưu dữ liệu giao dịch và truy vấn có cấu trúc | PostgreSQL, MySQL |
| Database NoSQL | Lưu tài liệu, key-value hoặc dữ liệu phân tán | MongoDB, Redis |
| Cache | Giảm độ trễ và tải cho hệ thống phía sau | Redis, Memcached |
| Message broker | Gửi và nhận sự kiện bất đồng bộ | RabbitMQ, Kafka |
| Object storage | Lưu tệp, ảnh và artifact | S3-compatible storage |
| Identity provider | Xác thực người dùng hoặc workload | OAuth 2.0/OIDC provider |
| Email/SMS sandbox | Kiểm thử gửi thông báo mà không tác động người dùng thật | Mail sandbox, SMS test gateway |
| API nội bộ | Cung cấp dữ liệu hoặc chức năng dùng chung | Catalog API, pricing API |
| Search engine | Tìm kiếm và lập chỉ mục | OpenSearch, Elasticsearch |
| Observability backend | Nhận log, metric và trace | OpenTelemetry collector, metrics backend |

Không phải mọi ứng dụng đều cần tất cả các loại này. Hãy xác định dependency từ kiến trúc và luồng nghiệp vụ thực tế, sau đó mô tả chúng trong tài liệu hoặc metadata của service catalog. Tránh thêm một database hoặc broker chỉ vì template có sẵn tùy chọn đó.

### Mô tả dependency theo hợp đồng

Với mỗi dependency, nhóm phát triển cần biết ít nhất:

- Tên và loại dịch vụ.
- Giao thức hoặc API được hỗ trợ.
- Phiên bản hoặc mức tương thích cần thiết.
- Cách khám phá endpoint và cổng kết nối.
- Cơ chế xác thực và quyền truy cập.
- Cấu hình dữ liệu, schema hoặc topic cần có.
- Cách khởi tạo dữ liệu thử nghiệm và reset trạng thái.
- Cách kiểm tra sức khỏe và xử lý khi không khả dụng.
- Owner và kênh hỗ trợ.

Ví dụ, `orders-api` có thể cần PostgreSQL để lưu đơn hàng, Redis để cache thông tin phiên và một message broker để phát sự kiện. Mỗi dependency có thể có cách chạy local khác nhau, nhưng ứng dụng nên dùng một cấu trúc cấu hình thống nhất và không gắn cứng tên host hoặc credential vào mã nguồn.

### Khám phá dependency từ service catalog

Service catalog có thể cung cấp metadata về dịch vụ phụ trợ được tổ chức hỗ trợ: loại dịch vụ, môi trường khả dụng, phiên bản, region, owner, cách yêu cầu, mức hỗ trợ và tài liệu kết nối. Quan hệ dependency trong catalog cũng giúp người phát triển hiểu ứng dụng đang dùng dịch vụ nào và ai cần được liên hệ khi có sự cố.

Catalog không nên công khai secret hoặc endpoint nội bộ nhạy cảm cho mọi người. Nó có thể công bố tên logical service và hợp đồng kết nối; endpoint cụ thể và credential được cấp sau khi hệ thống xác thực quyền của người dùng hoặc workload.

## Chọn nơi chạy dịch vụ phụ trợ

Không có một cách chạy dependency phù hợp với mọi trường hợp. Cần cân bằng tốc độ khởi động, độ giống môi trường thật, khả năng cô lập, chi phí và mức độ dễ vận hành.

### Chạy local trên máy phát triển

Database, cache hoặc broker có thể được cài trực tiếp trên máy. Cách này có thể hữu ích khi cần khởi động nhanh hoặc làm việc ngoại tuyến, nhưng người dùng phải tự quản lý phiên bản, cấu hình, dữ liệu và cập nhật. Khác biệt giữa máy của từng thành viên cũng dễ xuất hiện.

Nếu chọn cách này, nên cung cấp script cài đặt hoặc công cụ quản lý phiên bản, cấu hình mặc định và lệnh kiểm tra. Tránh hướng dẫn mỗi người cài một phiên bản bất kỳ rồi tự sửa cấu hình.

### Chạy trong container cùng môi trường ứng dụng

Docker Compose hoặc công cụ tương đương có thể khởi chạy ứng dụng cùng database, cache và broker trong một stack dùng chung file cấu hình. Cách này dễ tái tạo và phù hợp với dự án có dependency phổ biến.

Ví dụ `compose.yaml`:

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_dev
      POSTGRES_PASSWORD: local-only-password
    ports:
      - "5432:5432"
    volumes:
      - orders-db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_dev -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10

  redis:
    image: redis:7
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  orders-db-data:
```

Đây là ví dụ local, không phải cấu hình production. Mật khẩu chỉ dùng cho môi trường trên máy cá nhân và không được tái sử dụng ở môi trường dùng chung. Trong mạng Compose, ứng dụng chạy trong container có thể kết nối tới host `db` và `redis`; ứng dụng chạy trực tiếp trên máy host thường dùng `localhost` cùng cổng được publish.

Không nên mặc định publish mọi cổng ra toàn bộ network. Chỉ mở cổng cần thiết và giới hạn phạm vi bind nếu công cụ hỗ trợ. Dữ liệu volume local cần có cách reset để người phát triển có thể tạo lại trạng thái sạch.

### Dùng dịch vụ phát triển dùng chung

Tổ chức có thể cung cấp database, broker hoặc API dùng chung trong một development cluster. Người phát triển kết nối qua endpoint nội bộ, VPN, proxy hoặc service mesh. Cách này giảm thời gian tạo tài nguyên và giúp nhiều nhóm dùng cùng phiên bản dịch vụ.

Tuy nhiên, dịch vụ dùng chung cần có ranh giới dữ liệu và quyền rõ ràng. Không nên cho nhiều người ghi vào cùng schema hoặc topic mà không có cơ chế phân vùng. Cần quota, namespace, database/schema riêng hoặc tenant ID phù hợp. Khi một người reset dữ liệu, thao tác đó không được ảnh hưởng người khác.

Dịch vụ dùng chung phù hợp với dependency có thể chia sẻ an toàn, chẳng hạn một số API reference read-only hoặc môi trường sandbox. Database có ghi, queue chứa dữ liệu riêng hoặc dependency cần cấu hình đặc thù có thể cần cấp riêng.

### Cấp dependency riêng theo người dùng hoặc workspace

Platform có thể tạo database, namespace, queue hoặc bucket riêng cho từng developer, branch hay workspace. Cách này tăng tính cô lập và cho phép reset độc lập, nhưng làm tăng chi phí provision, capacity và cleanup.

Một mô hình phổ biến là tạo dependency ephemeral khi người dùng khởi động workspace, gắn chúng với owner và TTL, rồi tự động thu hồi khi workspace bị xóa hoặc hết hạn. Với dependency tốn kém, có thể dùng profile nhỏ hoặc tái sử dụng pool đã được làm sạch theo quy trình an toàn.

### So sánh các mô hình

| Mô hình | Ưu điểm | Hạn chế | Phù hợp khi |
|---|---|---|---|
| Local native | Có thể chạy nhanh, không cần cluster | Khác biệt phiên bản và cấu hình giữa máy | Dependency nhẹ hoặc cần làm việc ngoại tuyến |
| Local container | Tái tạo dễ, có thể pin phiên bản | Cần tài nguyên máy và quản lý volume | Database/cache/broker phổ biến |
| Shared development service | Ít thời gian provision, dễ vận hành tập trung | Cần cô lập tenant và tránh ảnh hưởng chéo | API hoặc dependency chia sẻ an toàn |
| Per-developer/workspace | Dữ liệu và cấu hình độc lập | Chi phí và số lượng tài nguyên tăng | Cần reset riêng hoặc kiểm thử tích hợp |
| Ephemeral per branch | Gắn với thay đổi cụ thể, dễ teardown theo vòng đời | Cần workflow và cleanup đáng tin cậy | Preview hoặc thử nghiệm song song |
| Mock/stub | Nhanh, kiểm soát kết quả và không phụ thuộc hạ tầng thật | Không phản ánh đầy đủ hành vi hệ thống thật | Unit/component test hoặc kiểm tra hợp đồng |

Có thể kết hợp nhiều mô hình trong cùng một môi trường. Ví dụ, database chạy local, identity provider dùng sandbox chung, còn API thanh toán được thay bằng stub. Cần công bố rõ dependency nào là thật, dependency nào được mô phỏng và giới hạn của kết quả kiểm thử.

## Chuẩn hóa cấu hình kết nối

### Tách cấu hình khỏi mã nguồn

Ứng dụng nên đọc cấu hình từ environment variables, file cấu hình được mount hoặc cơ chế service binding do nền tảng cung cấp. Mã nguồn không nên chứa endpoint, username, password hoặc token cố định cho từng môi trường.

Ví dụ ứng dụng đọc cấu hình database:

```text
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=orders
DATABASE_USER=orders_dev
DATABASE_PASSWORD=<injected-secret>
```

Trong mã nguồn, có thể đọc các biến này và tạo connection pool. Tên biến, giá trị mặc định và quy tắc bắt buộc cần được tài liệu hóa. Không nên ghi password vào `.env` đã commit hoặc in toàn bộ environment variables ra log khi ứng dụng khởi động.

File `.env.example` chỉ nên chứa tên biến và giá trị minh họa không nhạy cảm:

```dotenv
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=orders
DATABASE_USER=orders_dev
DATABASE_PASSWORD=
REDIS_URL=redis://localhost:6379
```

File `.env` thật nên nằm trong `.gitignore`, có quyền file phù hợp và không được đưa vào artifact. Với môi trường dùng chung hoặc remote, secret cần được inject qua secret manager hoặc identity-based binding thay vì yêu cầu người dùng sao chép mật khẩu thủ công.

### Dùng service binding để giảm cấu hình thủ công

Service binding là cơ chế liên kết một ứng dụng hoặc workspace với dependency và cung cấp thông tin kết nối theo hợp đồng. Binding có thể chứa endpoint, port, database name, username hoặc tham chiếu secret. Cách triển khai phụ thuộc nền tảng, nhưng cần bảo đảm thông tin nhạy cảm được phân phối qua kênh an toàn và có thể thu hồi.

Ví dụ cấu trúc binding minh họa:

```json
{
  "name": "orders-db",
  "type": "postgresql",
  "endpoint": "db.dev.internal",
  "port": 5432,
  "database": "orders_dev",
  "credentialsRef": "secret://developer/orders-api/db"
}
```

Ứng dụng hoặc công cụ khởi chạy nhận endpoint và secret reference, sau đó lấy credential theo quyền được cấp. Không nên lưu password trực tiếp trong metadata catalog hoặc file binding có thể đọc công khai.

Binding nên có định danh và vòng đời. Khi dependency được thay thế, endpoint hoặc secret reference thay đổi, Platform cần cập nhật binding và cho biết ứng dụng cần restart hay có thể reload cấu hình. Khi workspace bị xóa, binding và quyền truy cập liên quan cần được thu hồi.

### Tránh hard-code host và môi trường

Không nên viết điều kiện trong mã như `if local then localhost else db-prod.internal`. Cách đó làm ứng dụng biết quá nhiều về môi trường và dễ dẫn tới cấu hình nhầm production.

Thay vào đó, dùng một contract cấu hình chung và cung cấp giá trị khác nhau theo môi trường. Ứng dụng đọc `DATABASE_URL` hoặc cấu trúc config tương đương. Công cụ phát triển, Compose, dev container, Kubernetes hoặc Platform API chịu trách nhiệm cung cấp giá trị đúng.

Nếu có nhiều profile, hãy đặt tên rõ như `local`, `shared-dev`, `workspace` và `preview`. Không nên dùng một biến `ENV=dev` để suy ra mọi endpoint và quyền nếu các môi trường có topology khác nhau.

## Kết nối mạng và khám phá endpoint

### Kết nối từ máy host tới container

Khi dependency chạy trong container và publish cổng, ứng dụng chạy trực tiếp trên host thường kết nối qua `localhost:<published-port>`. Nếu ứng dụng cũng chạy trong cùng mạng container, nó thường dùng DNS service name như `db:5432`.

Nhầm lẫn giữa hai ngữ cảnh là nguyên nhân phổ biến khiến kết nối thất bại. `localhost` bên trong container chỉ chính container đó, không phải máy host hoặc container database khác. Cần công bố rõ ứng dụng được chạy ở đâu và endpoint tương ứng.

### Kết nối tới dịch vụ trong cluster

Với dependency trong Kubernetes, lập trình viên có thể dùng port-forward để truy cập tạm thời từ máy cá nhân, hoặc chạy ứng dụng trong cùng cluster. Ví dụ:

```bash
kubectl -n developer-alice port-forward svc/orders-db 15432:5432
```

Sau đó ứng dụng trên máy host có thể kết nối tới `localhost:15432`. Port-forward hữu ích cho phát triển và chẩn đoán, nhưng không nên được xem là cơ chế kết nối lâu dài cho workload. Ứng dụng chạy trong cluster cần dùng service discovery và network policy phù hợp.

Quyền chạy `kubectl port-forward` cần được kiểm soát theo namespace và resource. Không nên cấp quyền rộng trên cluster chỉ để người dùng truy cập một database phát triển.

### VPN, proxy và service mesh

Dịch vụ dùng chung có thể nằm trong mạng nội bộ. Truy cập từ máy cá nhân cần qua VPN, zero-trust access proxy hoặc cơ chế kết nối được tổ chức hỗ trợ. Cần xác định DNS, route, certificate và danh tính được dùng ở từng chặng.

Service mesh có thể cung cấp mTLS, service identity, telemetry và policy giữa các workload trong cluster. Tuy nhiên, ứng dụng chạy local không tự động tham gia mesh. Nếu cần kết nối local tới service mesh, phải có gateway hoặc tunnel được thiết kế và cấp quyền rõ ràng.

Không nên mở database hoặc broker trực tiếp ra Internet để thuận tiện cho phát triển. Ưu tiên endpoint private, xác thực mạnh, network allowlist và tunnel có thời hạn khi cần truy cập từ máy cá nhân.

### Kiểm tra DNS, TLS và firewall

Khi kết nối không thành công, cần phân biệt lỗi phân giải tên, lỗi route, lỗi TLS, lỗi xác thực và lỗi ứng dụng. Endpoint có thể resolve được nhưng cổng bị chặn; TCP có thể kết nối nhưng chứng thư không hợp lệ; TLS có thể thành công nhưng user không có quyền database.

Với dịch vụ dùng TLS, môi trường phát triển nên dùng CA hoặc certificate chain được tin cậy. Không khuyến khích tắt certificate verification để “chạy cho được”, vì cấu hình đó có thể bị sao chép sang môi trường khác và tạo lỗ hổng.

## Danh tính, quyền và bí mật kết nối

### Cấp quyền theo người dùng và workload

Người phát triển có thể cần quyền truy cập database dev, nhưng ứng dụng chạy trong workspace nên có một danh tính riêng. Không nên dùng tài khoản quản trị database chung cho mọi thành viên.

Có thể áp dụng:

- Database user riêng cho workspace hoặc nhóm.
- Role chỉ cho phép đọc/ghi schema phát triển cần thiết.
- Service account riêng cho ứng dụng hoặc worker.
- Quyền read-only cho dependency tham chiếu dùng chung.
- Token ngắn hạn hoặc credential có thể xoay vòng.
- Phân quyền theo namespace, tenant, service và environment.

Nếu nhiều người cùng dùng một database phát triển, cần xác định quyền schema và dữ liệu để tránh một thành viên xóa hoặc sửa dữ liệu của người khác. Với dữ liệu riêng, database hoặc schema riêng thường dễ reset và truy vết hơn.

### Quản lý secret an toàn

Credential có thể được cấp qua secret manager, workload identity hoặc token exchange. Quy trình nên có:

1. Xác thực người dùng hoặc workload.
2. Kiểm tra quyền trên dependency và môi trường.
3. Cấp secret hoặc token có scope tối thiểu và thời hạn phù hợp.
4. Phân phối qua kênh an toàn, không ghi vào log.
5. Xoay vòng hoặc thu hồi khi hết hạn, đổi owner hoặc xóa workspace.

Không lưu secret trong Git, template, image container, command history hoặc tài liệu. Không gửi secret qua chat hay ticket để chia sẻ thủ công. Nếu cần cung cấp file cấu hình local, hãy tạo file từ secret manager và bảo đảm file không được commit.

### Tránh tái sử dụng credential production

Môi trường phát triển nên dùng danh tính và secret riêng. Không nên cấp credential production cho ứng dụng local chỉ để gọi một API thật. Thay vào đó, dùng sandbox, mock hoặc một môi trường dev được giới hạn dữ liệu và quyền.

Nếu có trường hợp cần truy cập dữ liệu production đã được phê duyệt, hãy dùng cơ chế read-only, masking, audit và phạm vi tối thiểu theo chính sách tổ chức. Đây là ngoại lệ có kiểm soát, không phải cấu hình mặc định của môi trường phát triển.

## Chuẩn bị dữ liệu và trạng thái cho dịch vụ phụ trợ

Kết nối thành công chưa có nghĩa ứng dụng có thể chạy đúng. Database có thể chưa có schema, queue chưa có topic hoặc object storage chưa có bucket. Môi trường phát triển cần cách khởi tạo trạng thái ban đầu.

### Migration và schema

Schema database nên được quản lý bằng migration có phiên bản. Khi workspace khởi động, công cụ có thể kiểm tra schema hiện tại và áp dụng migration trong phạm vi quyền được cấp. Không nên yêu cầu lập trình viên tự sửa database bằng thao tác thủ công không được lưu lại.

Migration cần có quy tắc rõ về thứ tự, tính lặp an toàn, rollback hoặc forward fix. Với môi trường dùng chung, không để mỗi workspace tự chạy migration có thể phá vỡ schema của người khác. Nên có owner và quy trình nâng cấp riêng cho shared service.

### Seed dữ liệu thử nghiệm

Seed data tạo trạng thái đủ để phát triển và kiểm thử. Dữ liệu nên:

- Có thể tái tạo từ script hoặc fixture có phiên bản.
- Không chứa dữ liệu cá nhân hoặc bí mật thật.
- Đủ đại diện cho các trường hợp nghiệp vụ quan trọng.
- Có thể reset mà không ảnh hưởng người dùng khác.
- Được phân biệt với dữ liệu do lập trình viên tạo trong lúc làm việc.

Với database riêng cho workspace, có thể reset toàn bộ và chạy lại seed. Với shared database, cần schema hoặc tenant riêng, tránh lệnh reset toàn cục.

### Khởi tạo queue, topic và bucket

Một workflow bootstrap có thể tạo queue/topic, subscription, bucket và policy truy cập. Tên tài nguyên cần gắn với service hoặc workspace để tránh xung đột. Script bootstrap nên idempotent: chạy nhiều lần không tạo bản ghi hoặc tài nguyên trùng và có thể báo trạng thái hiện tại.

Nếu dùng broker chung, cần quota cho số topic/queue, retention và kích thước message. Nếu dùng bucket riêng, cần lifecycle rule để xóa dữ liệu sau khi workspace hết hạn.

## Đồng bộ cấu hình giữa local, remote và CI

Một mục tiêu quan trọng là giảm khác biệt giữa các môi trường. Không nhất thiết endpoint phải giống nhau, nhưng contract, cách cung cấp cấu hình và hành vi ứng dụng cần nhất quán.

Ví dụ cùng một service có thể chạy theo ba cách:

| Ngữ cảnh | Database endpoint | Credential | Nguồn cấu hình |
|---|---|---|---|
| Local Compose | `localhost:5432` từ host | Local-only user | Compose và `.env` không commit |
| Remote workspace | Service DNS trong namespace | Secret binding hoặc workload identity | Workspace controller |
| CI integration test | Container service hoặc ephemeral DB | Credential tạm của job | CI service binding |

Ứng dụng vẫn đọc cùng contract như `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME` và credential được inject. Điều này giúp test và mã nguồn không phải biết mình đang ở môi trường nào.

### Dev container và workspace bootstrap

Dev container hoặc remote workspace có thể mô tả runtime, toolchain, extension và các bước khởi động dependency. Khi người dùng mở workspace, bootstrap có thể:

1. Kiểm tra công cụ và phiên bản runtime.
2. Cài dependency của ứng dụng.
3. Khởi động local services hoặc yêu cầu binding từ Platform.
4. Lấy secret reference và tạo cấu hình runtime.
5. Chạy migration và seed dữ liệu thử nghiệm.
6. Kiểm tra health của dependency.
7. Khởi động ứng dụng và mở cổng truy cập phù hợp.

Bootstrap cần có timeout, log dễ đọc và khả năng chạy lại. Nếu dependency đã sẵn sàng, script không nên tạo thêm instance. Nếu một bước thất bại, thông báo cần nêu dependency và cách khắc phục.

### Không để cấu hình local làm sai môi trường CI

Một ứng dụng có thể hoạt động trên máy vì dùng database local đã có dữ liệu, nhưng CI chạy trong môi trường sạch sẽ thất bại. Vì vậy, các dependency cần được khai báo rõ và pipeline phải tạo hoặc kết nối tới chúng theo contract. Không nên dựa vào dịch vụ đang chạy ngầm trên runner.

CI cần dùng credential tạm, database hoặc broker ephemeral và cleanup sau job. Các test có thể chạy song song cần có database/schema riêng hoặc tên tài nguyên duy nhất để tránh đụng dữ liệu.

## Kiểm tra readiness và chẩn đoán kết nối

### Phân biệt liveness và readiness

Ứng dụng có thể khởi động được nhưng chưa kết nối được database. Liveness thường cho biết process còn sống và có thể tiếp tục chạy; readiness cho biết ứng dụng đã sẵn sàng nhận công việc dựa trên những dependency bắt buộc.

Không nên để một dependency tùy chọn làm readiness thất bại nếu ứng dụng vẫn có thể phục vụ chức năng chính. Ngược lại, nếu database là dependency bắt buộc, ứng dụng không nên báo sẵn sàng khi chưa thể truy cập. Cần xác định rõ dependency bắt buộc, tùy chọn và hành vi suy giảm.

### Health check cho dependency

Health check nên kiểm tra kết nối ở mức vừa đủ, có timeout và giới hạn tần suất. Ví dụ:

- Database: mở kết nối và chạy truy vấn nhẹ.
- Redis: kiểm tra `PING` hoặc thao tác tương đương.
- Broker: xác minh quyền truy cập và khả năng publish/consume trên test channel phù hợp.
- API nội bộ: gọi endpoint health hoặc contract check.
- Object storage: kiểm tra quyền trên bucket test, tránh ghi/xóa dữ liệu thật.

Không nên chạy truy vấn nặng hoặc tạo message liên tục trong health check. Health endpoint cũng không nên tiết lộ credential, hostname nhạy cảm hoặc toàn bộ cấu hình.

### Quy trình chẩn đoán theo lớp

Khi ứng dụng không kết nối được dependency, kiểm tra theo thứ tự:

1. **Cấu hình**: hostname, port, database name, profile và biến môi trường có đúng không?
2. **DNS**: tên host có phân giải được trong ngữ cảnh chạy ứng dụng không?
3. **Network**: route, VPN, port mapping, firewall hoặc network policy có cho phép không?
4. **TLS**: chứng thư, hostname và CA có hợp lệ không?
5. **Authentication**: credential hoặc workload identity có còn hiệu lực không?
6. **Authorization**: danh tính có quyền đọc/ghi đúng schema, topic hoặc bucket không?
7. **Readiness**: dependency đã khởi động và hoàn tất bootstrap chưa?
8. **Compatibility**: driver, protocol, version hoặc schema có tương thích không?
9. **Capacity**: connection pool, quota hoặc giới hạn kết nối có bị vượt không?

Thứ tự này giúp phân biệt lỗi kết nối mạng với lỗi quyền hoặc lỗi ứng dụng. Không nên giải quyết lỗi xác thực bằng cách tắt authentication hoặc mở network rộng hơn mức cần thiết.

## Quản lý vòng đời và thu hồi dependency

Dependency local hoặc remote cần có owner và vòng đời. Nếu Platform cấp database riêng cho workspace, cần biết ai sở hữu, workspace nào sử dụng, được tạo lúc nào và khi nào hết hạn.

Một quy trình vòng đời có thể gồm:

- **Requested**: người dùng hoặc bootstrap yêu cầu dependency.
- **Provisioning**: Platform tạo tài nguyên và binding.
- **Ready**: endpoint và quyền đã được xác minh.
- **In use**: workspace hoặc ứng dụng đang sử dụng.
- **Updating**: thay đổi phiên bản, schema hoặc credential.
- **Expired**: TTL hết hạn hoặc owner không còn hợp lệ.
- **Deleting**: thu hồi binding, credential và tài nguyên.
- **Deleted**: đã xác minh thu hồi hoặc chuyển sang lưu trữ theo policy.

Khi workspace bị xóa, cần thu hồi service binding, token, secret và tài nguyên riêng. Với shared service, chỉ thu hồi quyền hoặc namespace của workspace; không xóa dịch vụ dùng chung. Teardown cần idempotent và có thể retry khi một bước thất bại.

Nên có TTL cho tài nguyên tạm, cảnh báo trước khi hết hạn và cơ chế gia hạn có kiểm soát. Với dữ liệu cần lưu giữ, quy trình xóa phải tuân theo policy; không nên xóa database chỉ vì workspace không còn hoạt động nếu dữ liệu có yêu cầu lưu trữ riêng.

## Bảo mật và vận hành dịch vụ phụ trợ

Kết nối phát triển cần được bảo vệ theo nguyên tắc least privilege và không làm giảm an toàn của hệ thống dùng chung.

Các nguyên tắc nên áp dụng:

- Dùng danh tính riêng cho developer, workspace và workload.
- Cấp quyền theo dependency, schema, topic, bucket và môi trường.
- Tách credential local, shared-dev, preview và production.
- Dùng secret manager hoặc workload identity; không commit secret.
- Mã hóa kết nối khi đi qua network không tin cậy.
- Hạn chế network ingress/egress theo nhu cầu.
- Dùng dữ liệu synthetic hoặc đã làm sạch.
- Áp dụng quota và giới hạn connection để bảo vệ shared service.
- Ghi audit cho việc cấp quyền, tạo binding, xoay secret và thu hồi.
- Theo dõi version, patch và vòng đời của dependency được cung cấp.

Đội Platform cần có owner cho từng dịch vụ phụ trợ, dashboard sức khỏe, cảnh báo capacity, quy trình backup/restore nếu có dữ liệu cần giữ và hướng dẫn xử lý sự cố. Người phát triển cần biết dịch vụ đang ở trạng thái nào và kênh hỗ trợ khi dependency không khả dụng.

## Ví dụ xuyên suốt: kết nối `orders-api` với database, cache và broker

Giả sử lập trình viên mở workspace cho `orders-api`. Ứng dụng cần PostgreSQL để lưu đơn hàng, Redis để cache và broker để phát sự kiện.

**1. Khám phá:** Service catalog mô tả ba dependency, phiên bản được hỗ trợ, owner và cách kết nối. Template của `orders-api` đã khai báo các binding cần thiết.

**2. Chọn profile:** Người dùng chọn local development. PostgreSQL và Redis chạy bằng Compose; broker dùng sandbox phát triển chung vì nhóm cần kiểm tra consumer cùng một số service khác. Nếu cần test độc lập, họ có thể yêu cầu broker ephemeral.

**3. Bootstrap:** Compose khởi động database và cache, health check chờ chúng sẵn sàng. Platform cấp quyền truy cập sandbox broker và trả endpoint cùng secret reference. Bootstrap tạo file cấu hình local từ các giá trị được cấp, không commit file đó.

**4. Khởi tạo dữ liệu:** Migration tạo schema `orders`; fixture nạp một số sản phẩm và khách hàng giả lập. Topic `orders-events-dev` được tạo hoặc xác nhận tồn tại theo quy trình idempotent.

**5. Khởi chạy:** Ứng dụng đọc cấu hình chung, mở connection pool PostgreSQL, kết nối Redis và broker. Health check báo database và cache là dependency bắt buộc; broker có thể là dependency bắt buộc đối với luồng phát sự kiện nhưng không nhất thiết chặn mọi endpoint đọc.

**6. Kiểm tra:** Lập trình viên chạy test tạo đơn hàng, xác nhận bản ghi trong database và message trong broker. Log hiển thị dependency name và trạng thái, không in credential.

**7. Kết thúc:** Khi workspace bị xóa, Platform thu hồi quyền broker, secret binding và tài nguyên ephemeral nếu có. Compose volume local được giữ hoặc xóa theo lựa chọn của người dùng. Shared broker vẫn hoạt động cho các workspace khác.

Sơ đồ dưới đây minh họa các kiểu kết nối trong cùng một môi trường:

```mermaid
flowchart TD
    Dev[Developer workspace] --> App[orders-api]
    App -->|local connection| DB[(PostgreSQL local container)]
    App -->|local connection| Cache[(Redis local container)]
    App -->|secured remote binding| Broker[(Shared dev broker)]
    Catalog[Service catalog] --> Binding[Dependency metadata and contract]
    Binding --> Bootstrap[Workspace bootstrap]
    Bootstrap --> DB
    Bootstrap --> Cache
    Bootstrap --> Broker
    Secrets[Secret manager / workload identity] --> Binding
    Policy[Access policy and quota] --> Binding
```

Mô hình này giúp nhóm chọn cách chạy phù hợp cho từng dependency mà vẫn giữ cấu hình ứng dụng nhất quán và quyền truy cập có kiểm soát.

## Những sai lầm thường gặp

- **Hard-code endpoint trong mã nguồn**: ứng dụng phụ thuộc vào máy hoặc môi trường cụ thể. Hãy dùng cấu hình và binding.
- **Dùng cùng credential ở mọi môi trường**: secret local có thể mở đường tới production. Hãy tách danh tính và quyền theo môi trường.
- **Chia sẻ database có ghi mà không cô lập**: dữ liệu và migration của người này ảnh hưởng người khác. Hãy dùng database/schema/tenant riêng hoặc dependency ephemeral.
- **Coi localhost giống nhau ở host và container**: ứng dụng kết nối sai địa chỉ. Hãy mô tả endpoint theo network context.
- **Mở cổng dependency ra Internet**: tăng bề mặt tấn công. Hãy dùng network private, VPN hoặc proxy được bảo vệ.
- **Dùng dữ liệu production không làm sạch**: rủi ro lộ thông tin. Hãy dùng fixture synthetic hoặc dữ liệu đã được xử lý theo policy.
- **Chỉ kiểm tra process khởi động**: ứng dụng có thể chạy nhưng dependency chưa sẵn sàng. Hãy phân biệt liveness và readiness.
- **Không có bootstrap và reset**: mỗi developer tạo trạng thái khác nhau. Hãy version hóa migration, seed và script khởi tạo.
- **Không quản lý vòng đời**: tài nguyên tạm và quyền truy cập tồn tại sau khi workspace bị xóa. Hãy có TTL, teardown và reconciliation.
- **Dùng mock cho mọi kiểm tra**: một số lỗi tích hợp thật không được phát hiện. Hãy kết hợp mock, container và sandbox theo mục tiêu test.
- **Đưa secret vào log hoặc `.env` đã commit**: credential bị lộ qua repository và artifact. Hãy inject secret từ nguồn an toàn và lọc log.

## Checklist kết nối môi trường phát triển

- [ ] Dependency được xác định và mô tả trong service catalog hoặc tài liệu service.
- [ ] Mỗi dependency có loại, giao thức, phiên bản, owner và cách hỗ trợ rõ ràng.
- [ ] Mô hình local, container, shared, per-workspace hoặc mock được chọn theo mục tiêu.
- [ ] Endpoint được cung cấp theo network context và không hard-code trong mã nguồn.
- [ ] Cấu hình có schema, giá trị mặc định và file mẫu không chứa secret.
- [ ] Service binding và secret reference có quyền cùng vòng đời rõ ràng.
- [ ] Danh tính developer và workload được tách biệt, quyền theo least privilege.
- [ ] TLS, DNS, VPN, proxy và network policy được cấu hình phù hợp.
- [ ] Database schema, queue/topic, bucket và seed data có quy trình bootstrap/reset.
- [ ] Dữ liệu phát triển là synthetic hoặc đã được làm sạch theo policy.
- [ ] Health check phân biệt liveness, readiness và dependency bắt buộc/tùy chọn.
- [ ] CI có thể tạo dependency sạch và chạy test mà không dựa vào máy cá nhân.
- [ ] Có TTL, cleanup, thu hồi secret và quyền khi workspace kết thúc.
- [ ] Có log, metric, hướng dẫn chẩn đoán và owner hỗ trợ.

Kết nối môi trường phát triển với dịch vụ phụ trợ là một phần quan trọng của trải nghiệm lập trình. Khi dependency được khám phá qua catalog, cấp theo mô hình phù hợp, cấu hình qua binding an toàn và khởi tạo bằng quy trình có thể tái tạo, lập trình viên có thể tập trung vào mã nguồn và nghiệp vụ. Platform đồng thời giữ được quyền truy cập, dữ liệu, chi phí và vòng đời của các dịch vụ dùng chung trong phạm vi kiểm soát.
