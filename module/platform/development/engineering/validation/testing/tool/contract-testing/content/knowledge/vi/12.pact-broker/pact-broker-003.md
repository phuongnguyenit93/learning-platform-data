# Khởi chạy Broker cục bộ cùng cơ sở dữ liệu bằng Docker

## 1. Mục tiêu và bối cảnh

Pact Broker là dịch vụ lưu trữ các **hợp đồng Pact** và **kết quả provider verification**, giúp các ứng dụng phát triển, kiểm thử và triển khai độc lập biết phiên bản nào tương thích với phiên bản nào. Trong thực hành contract testing bằng Java/Spring, consumer tạo hợp đồng từ test; provider tải các hợp đồng cần xác minh, chạy test với ứng dụng của mình và gửi kết quả về Broker. Khi có đủ dữ liệu, pipeline có thể sử dụng cơ chế như `can-i-deploy` để hỗ trợ quyết định phát hành.

Để thực hành mà không phụ thuộc máy chủ của nhóm, ta chạy hai container bằng Docker Compose:

- **Pact Broker**: ứng dụng web/API phục vụ xuất bản hợp đồng, quản lý participant, phiên bản và kết quả xác minh.
- **PostgreSQL**: cơ sở dữ liệu quan hệ để Broker lưu thông tin bền vững sau khi restart container.

Ví dụ sẽ đặt tên consumer là `checkout-consumer` và provider là `product-provider`. Đây là hai ứng dụng Java/Spring **độc lập**; chúng có thể chạy ngoài Docker trên máy cá nhân, còn Pact Broker và PostgreSQL chạy trong Docker. Bài học tập trung vào hạ tầng thử nghiệm Broker, không yêu cầu tạo source code của hai ứng dụng ngay từ đầu.

Sau bài học, bạn có thể tự mô tả luồng kết nối, tạo cấu hình Compose, khởi động và kiểm tra hai dịch vụ, giải thích cách Docker volume bảo toàn dữ liệu, cấu hình URL dùng trong Pact tests và nhận diện những lỗi thường xảy ra khi publish/verify contract.

## 2. Pact Broker lưu gì và vì sao cần cơ sở dữ liệu?

Quá trình trao đổi hợp đồng có thể hình dung như sau:

```mermaid
flowchart LR
    C["checkout-consumer<br/>Pact consumer test"] -->|"Publish Pact + consumer version"| B["Pact Broker<br/>HTTP API :9292"]
    P["product-provider<br/>Provider verification"] -->|"Fetch Pact / Publish result"| B
    B <-->|"SQL connection :5432"| DB[("PostgreSQL<br/>Named volume")]
    CI["CI/CD release gate"] -->|"can-i-deploy"| B
```

Broker lưu những mối quan hệ như: consumer nào phụ thuộc provider nào, nội dung Pact của một phiên bản consumer, kết quả xác minh của một phiên bản provider đối với hợp đồng đó, cũng như metadata về branch và môi trường triển khai khi được gửi lên.

Ví dụ:

| Thực thể | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Consumer | `checkout-consumer` | Ứng dụng gọi API |
| Consumer version | `commit-c5e8a1` | Phiên bản đã tạo Pact |
| Provider | `product-provider` | Ứng dụng cung cấp API |
| Provider version | `commit-p6d2b4` | Phiên bản đã chạy verification |
| Interaction | `GET /products/sku-42` | Một yêu cầu HTTP cụ thể |
| Verification result | Passed / Failed | Provider đáp ứng hợp đồng của consumer hay không |

Nếu container Broker bị xóa mà PostgreSQL và volume dữ liệu vẫn tồn tại, Broker có thể kết nối lại với cơ sở dữ liệu cũ. Ngược lại, nếu xóa volume PostgreSQL, các hợp đồng và lịch sử verification lưu cục bộ cũng mất theo. **Container cung cấp tiến trình; volume giữ dữ liệu.**

## 3. Chuẩn bị môi trường

Máy thực hành cần:

1. Docker Engine hoặc Docker Desktop đang chạy.
2. Docker Compose V2 (cú pháp `docker compose`, có dấu cách).
3. Cổng **9292/TCP** trên máy chưa bị ứng dụng khác sử dụng.
4. Đủ dung lượng đĩa để tải hai image và lưu volume PostgreSQL.
5. Một terminal như PowerShell, Terminal trên macOS/Linux hoặc terminal trong IDE.

Để kiểm tra công cụ trước khi bắt đầu, có thể dùng:

```bash
docker version
docker compose version
docker info
```

Nếu Docker CLI không kết nối được Docker Engine, cần khởi động Docker Desktop/daemon trước. Những lệnh sau được trình bày để người học **tự thực hành trên máy của mình**; bài học này không giả định rằng các container đã chạy sẵn.

Tạo một thư mục riêng, chẳng hạn `pact-broker-local/`, dùng để lưu hai file cấu hình **của môi trường thực hành**:

```text
pact-broker-local/
├── compose.yaml
└── .env
```

Trong một dự án thật, nên đưa `compose.yaml` vào version control nếu nhóm thống nhất; không commit `.env` có mật khẩu thật. Thay vào đó, nhóm có thể cung cấp `.env.example` với tên biến và giá trị mẫu không nhạy cảm.

## 4. Cấu hình Docker Compose với PostgreSQL và Pact Broker

### 4.1. File `.env` cho môi trường cục bộ

Ví dụ:

```dotenv
# Chỉ dùng giá trị minh họa cho máy thực hành.
DB_PASSWORD=dev_db_password_123
BROKER_USERNAME=local_admin
BROKER_PASSWORD=dev_broker_password_456
```

`DB_PASSWORD` là mật khẩu tài khoản PostgreSQL; `BROKER_USERNAME` và `BROKER_PASSWORD` là thông tin đăng nhập HTTP Basic Auth của Pact Broker. Chúng phục vụ **hai hệ thống xác thực khác nhau** và không bắt buộc có cùng giá trị.

Docker Compose đọc các biến từ `.env` để thay vào `compose.yaml` khi chạy trong thư mục dự án. `.env` không tự động biến các giá trị này thành biến môi trường của shell, và cũng không tự bảo đảm rằng các biến có mặt trong container: chúng phải được tham chiếu rõ trong phần `environment` của service.

Trong ví dụ dưới đây, `DB_PASSWORD` được nhúng vào URL PostgreSQL. Hãy sử dụng giá trị alphanumeric đơn giản khi thực hành; nếu dùng mật khẩu chứa ký tự đặc biệt như `@`, `:`, `/`, `?#` thì cần percent-encode đúng thành phần password của URL. Khi vận hành thực tế, quản lý secret bằng cơ chế của hạ tầng triển khai thay vì commit mật khẩu vào repository.

### 4.2. File `compose.yaml`

```yaml
services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_DB: pact_broker
      POSTGRES_USER: pact
      POSTGRES_PASSWORD: "${DB_PASSWORD:?DB_PASSWORD is required}"
    volumes:
      - broker_pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pact -d pact_broker"]
      interval: 5s
      timeout: 5s
      retries: 20
      start_period: 10s

  broker:
    image: pactfoundation/pact-broker:latest
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:9292:9292"
    environment:
      PACT_BROKER_PORT: "9292"
      PACT_BROKER_DATABASE_URL: "postgres://pact:${DB_PASSWORD:?DB_PASSWORD is required}@db:5432/pact_broker"
      PACT_BROKER_LOG_LEVEL: "INFO"
      PACT_BROKER_BASIC_AUTH_USERNAME: "${BROKER_USERNAME:?BROKER_USERNAME is required}"
      PACT_BROKER_BASIC_AUTH_PASSWORD: "${BROKER_PASSWORD:?BROKER_PASSWORD is required}"

volumes:
  broker_pgdata:
```

Đây là cấu hình minh họa cho **máy phát triển cục bộ**, không phải cấu hình triển khai production. Tag `latest` giúp ví dụ đơn giản nhưng thay đổi theo thời gian; khi áp dụng ổn định trong nhóm hoặc CI, hãy khóa image Pact Broker bằng tag phiên bản cụ thể hay image digest đã được nhóm kiểm tra. Đối với PostgreSQL cũng cần chính sách nâng cấp phiên bản và sao lưu dữ liệu thay vì đổi image tùy ý.

Ý nghĩa của từng phần:

| Cấu hình | Vai trò |
|---|---|
| `db` và `broker` | Tên service, đồng thời là tên DNS có thể dùng trong mạng Compose |
| `postgres:16-alpine` | Image PostgreSQL dành cho ví dụ |
| `POSTGRES_DB` | Tên database được tạo khi PostgreSQL khởi tạo dữ liệu lần đầu |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | Tài khoản và mật khẩu database |
| `broker_pgdata:/var/lib/postgresql/data` | Named volume lưu tệp dữ liệu PostgreSQL bền vững |
| `pg_isready` | Kiểm tra PostgreSQL đã sẵn sàng nhận kết nối |
| `depends_on: condition: service_healthy` | Broker bắt đầu sau khi container database đạt trạng thái healthy |
| `PACT_BROKER_DATABASE_URL` | Chuỗi kết nối Broker sử dụng để truy cập PostgreSQL |
| `127.0.0.1:9292:9292` | Chỉ công bố Broker trên loopback của máy cục bộ |
| `PACT_BROKER_BASIC_AUTH_*` | Thông tin xác thực HTTP khi gọi Broker |
| `restart: unless-stopped` | Cho phép Docker khởi động lại container nếu tiến trình dừng ngoài ý muốn |

**Điểm cần ghi nhớ:** trong URL `postgres://pact:...@db:5432/pact_broker`, hostname `db` là tên service Docker Compose. Nếu viết `localhost` tại đây, Broker sẽ cố kết nối tới chính container Broker, không phải PostgreSQL. Tương tự, máy host truy cập Broker bằng `http://localhost:9292`, còn một container khác nằm trong cùng mạng Compose có thể truy cập nó qua `http://broker:9292`.

Không cần mở cổng PostgreSQL `5432` ra máy host vì Broker và database đã giao tiếp qua mạng nội bộ do Compose tự tạo. Chỉ công bố PostgreSQL nếu có nhu cầu cụ thể như truy vấn bằng công cụ database từ host, và nên giới hạn cổng vào loopback.

### 4.3. Mối quan hệ giữa health check và trạng thái sẵn sàng

`pg_isready` chỉ chứng minh PostgreSQL sẵn sàng nhận kết nối. Nó không chứng minh mật khẩu của Broker đã đúng, schema đã được chuẩn bị hoàn toàn hoặc HTTP API đã phục vụ. Vì vậy, sau `docker compose up -d` vẫn cần xem log của **Broker** và thử gọi HTTP.

Tùy phiên bản image Broker, quá trình khởi động có thể chuẩn bị hoặc cập nhật schema. Nếu log báo lỗi migration/database, hãy kiểm tra khả năng tương thích giữa phiên bản Broker và cơ sở dữ liệu trước khi thử khởi động lại.

## 5. Khởi chạy và kiểm tra dịch vụ

Từ thư mục chứa `compose.yaml` và `.env`, thực hiện:

```bash
docker compose up -d
docker compose ps
```

`up -d` tạo network và volume cần thiết, kéo image nếu chưa có, khởi động PostgreSQL rồi đến Broker. `ps` hiển thị trạng thái hai container và cổng được publish. PostgreSQL thường có health status `healthy`; Broker cần được kiểm tra thêm ở tầng HTTP.

Đọc log để biết tiến trình khởi động:

```bash
docker compose logs --tail=100 db
docker compose logs --tail=100 broker
```

Nếu mới khởi động, log có thể cho thấy quá trình chuẩn bị cơ sở dữ liệu và khởi tạo ứng dụng. Đừng chỉ dựa vào việc Docker liệt kê container là `Up` để kết luận Broker đã sẵn sàng.

Kiểm tra PostgreSQL từ trong container database:

```bash
docker compose exec db pg_isready -U pact -d pact_broker
docker compose exec db psql -U pact -d pact_broker -c "SELECT 1;"
```

Lệnh `pg_isready` xác nhận máy chủ nhận kết nối; truy vấn `SELECT 1` xác nhận có thể thực hiện một câu SQL đơn giản bằng tài khoản và database vừa cấu hình. Đây là phép kiểm tra kết nối, **không phải** xác minh toàn bộ bảng dữ liệu của Broker.

Mở trình duyệt ở địa chỉ:

```text
http://localhost:9292/
```

Nếu đã bật Basic Auth, trình duyệt có thể yêu cầu username/password từ `.env`. Với PowerShell trên Windows có thể dùng `curl.exe` để tránh nhầm với alias `curl`:

```powershell
# curl có thể yêu cầu nhập mật khẩu của local_admin:
curl.exe -i -u local_admin http://localhost:9292/
```

Kỳ vọng là Broker phản hồi bằng giao diện hoặc nội dung API HTTP (thường là 2xx khi xác thực thành công). Nếu nhận `401 Unauthorized`, HTTP server có thể đã hoạt động nhưng credential sai hoặc thiếu. Nếu `connection refused`, ưu tiên kiểm tra port mapping, log, trạng thái container và việc broker đã khởi động xong chưa.

## 6. Kết nối hai ứng dụng Java/Spring với Broker cục bộ

Pact Broker không thay thế provider thật và cũng không tự chạy contract test. Nó lưu trữ hợp đồng và kết quả; các test vẫn được chạy bởi consumer/provider qua Maven, Gradle hoặc CI.

### 6.1. Consumer tạo và publish Pact

Giả sử `checkout-consumer` có Pact test cho tương tác sau:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Keyboard",
  "available": true
}
```

Quy trình đúng là:

1. Consumer test tạo HTTP mock server và gọi **client thật** của ứng dụng.
2. Pact lưu tệp hợp đồng JSON dưới thư mục output đã cấu hình, ví dụ `target/pacts` hoặc `build/pacts`.
3. Công cụ publish gửi tệp Pact lên `http://localhost:9292` cùng **consumer version bất biến** và thông tin branch.
4. Pact Broker lưu hợp đồng trong PostgreSQL; provider có thể tìm và tải phiên bản hợp đồng đó về để xác minh.

Ví dụ lệnh minh họa bằng Pact Broker CLI trong shell kiểu POSIX (khi đã cài CLI và cung cấp credential qua môi trường):

```bash
export PACT_BROKER_BASE_URL=http://localhost:9292
export PACT_BROKER_USERNAME=local_admin
# Cung cấp PACT_BROKER_PASSWORD bằng cách nhập an toàn hoặc secret của môi trường.

pact-broker publish ./target/pacts \
  --consumer-app-version "commit-c5e8a1" \
  --branch main
```

Đường dẫn `./target/pacts` chỉ đúng nếu test consumer thực sự ghi Pact ở đó. Với Gradle, thư mục có thể là `./build/pacts`. Một số phiên bản công cụ CLI/plugin có cú pháp hoặc cách đọc biến môi trường khác nhau; hãy dùng đúng tài liệu của phiên bản đã cài và kiểm tra các tùy chọn publish của công cụ đó. Trên Windows PowerShell, cú pháp `export` và dấu `\` xuống dòng không áp dụng; dùng `$env:...` và cú pháp nhiều dòng của PowerShell hoặc gọi trên một dòng.

Không nhập token/mật khẩu thật trực tiếp vào lệnh được lưu trong shell history hoặc commit vào file cấu hình. Trong CI, cung cấp credential từ secret store và hạn chế in thông tin nhạy cảm ra log.

**Version có ý nghĩa:** `commit-c5e8a1` là ví dụ của một version bất biến. Dùng Git commit SHA thật hoặc build ID bất biến của nhóm thay cho một nhãn luôn đổi như `latest`. Nếu ghi đè hợp đồng cùng version nhưng nội dung khác, rất khó truy vết mối quan hệ compatibility.

### 6.2. Provider tải Pact và publish verification result

Ở `product-provider`, provider verification chạy ứng dụng Spring Boot bằng test profile, chuẩn bị provider state như `product sku-42 exists`, sau đó gửi request của Pact vào HTTP endpoint thực tế và so sánh response.

Ví dụ một cấu trúc test minh họa:

```java
@Provider("product-provider")
@PactBroker(
        host = "localhost",
        port = "9292",
        scheme = "http"
)
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void pactVerification(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void prepareProduct() {
        // Chuẩn bị sản phẩm trong dữ liệu test độc lập.
        // Không sử dụng database production.
    }
}
```

Ví dụ làm rõ mối quan hệ giữa provider, Pact Broker và HTTP target; dependency/import, phương thức cấp credential Broker, cách chọn hợp đồng và cách publish verification result cần cấu hình phù hợp với phiên bản Pact JVM đang dùng. Trong thực tế, cấu hình URL/credential Broker qua test properties hoặc môi trường giúp chạy cùng bộ test trên máy cá nhân và CI.

Chạy provider verification thành công ở máy cá nhân **chưa đủ** để Broker biết kết quả nếu chưa bật chức năng publish result. Khi publish, phải gửi đúng provider version, branch và thông tin cần thiết để Broker liên kết kết quả với phiên bản tương ứng.

### 6.3. Kiểm tra khả năng triển khai

Khi Broker đã có Pact và verification result, CI có thể dùng `can-i-deploy` để đánh giá khả năng tương thích của một phiên bản với các phiên bản liên quan trong môi trường đích.

Trên Broker vừa tạo hoàn toàn mới, chưa có bản ghi deployment/environment hoặc chưa có kết quả xác minh, truy vấn có thể trả lời **chưa đủ bằng chứng**. Đừng hiểu điều này là lỗi Docker hoặc tự mặc định “đã publish Pact nghĩa là deploy được”. Phải có đủ lịch sử các phiên bản và kết quả verify theo chính sách triển khai.

### 6.4. Phân biệt ba địa chỉ thường gặp

| Nơi chạy công cụ | URL dùng để đến Pact Broker |
|---|---|
| Browser, Maven, Gradle hoặc CLI trên máy host | `http://localhost:9292` |
| Container nằm trong **cùng mạng Compose** | `http://broker:9292` |
| Máy khác trong mạng LAN | Không truy cập được với mapping `127.0.0.1:9292:9292` hiện tại |

Nếu một pipeline CI chạy trên runner khác máy, `localhost:9292` chính là runner đó, không phải laptop đang chạy Docker. Khi chia sẻ Broker cho nhiều máy, cần thay đổi cách publish network endpoint, xác thực và TLS theo cấu hình hạ tầng; không nên đơn giản mở cổng database hay bỏ authentication.

## 7. Volume, vòng đời container và sao lưu dữ liệu

Các lệnh vận hành thông dụng:

| Lệnh | Tác dụng | Dữ liệu PostgreSQL |
|---|---|---|
| `docker compose stop` | Dừng container, có thể start lại | Được giữ |
| `docker compose start` | Khởi động container đã tạo | Được giữ |
| `docker compose restart broker` | Khởi động lại riêng Broker | Được giữ |
| `docker compose down` | Xóa container và network của stack | **Named volume vẫn giữ** |
| `docker compose up -d` | Tạo/chạy lại stack theo cấu hình | Dùng lại named volume có sẵn |
| `docker compose down --volumes` | Xóa cả volume được Compose quản lý | **Mất dữ liệu trong volume bị xóa** |

Chỉ dùng `down --volumes` khi **chủ động muốn làm sạch hoàn toàn môi trường thực hành** và chấp nhận mất các Pact/version/verification đang lưu. Với dữ liệu cần giữ, hãy sao lưu trước. Một ví dụ tạo bản SQL dump từ PostgreSQL:

```bash
docker compose exec -T db pg_dump -U pact -d pact_broker > pact_broker_backup.sql
```

Tệp backup được tạo trên máy gọi lệnh. Kiểm tra tính hợp lệ và lưu ở nơi được phép trước khi thay image, đổi schema hay xóa volume. Trong vận hành thật, cần có chính sách backup/restore, mã hóa và kiểm tra khả năng khôi phục định kỳ.

Một lưu ý dễ bỏ qua: các biến `POSTGRES_DB`, `POSTGRES_USER` và `POSTGRES_PASSWORD` của image PostgreSQL chủ yếu được dùng **khi khởi tạo database trên volume trống**. Nếu đã chạy với volume cũ rồi sửa chúng trong `.env`, PostgreSQL sẽ không tự tạo lại user hay đổi mật khẩu cũ. Vì vậy, lỗi authentication sau khi đổi `.env` có thể xuất phát từ dữ liệu cũ, không phải từ Docker Compose.

## 8. Phân tích sự cố thường gặp

### 8.1. Broker không kết nối được PostgreSQL

Triệu chứng: container Broker restart liên tục, log có thông báo không kết nối được database, sai user/password hoặc không tìm thấy host.

Kiểm tra:

- `docker compose ps`: database có ở trạng thái healthy không?
- `docker compose logs --tail=100 db` và `docker compose logs --tail=100 broker`: có lỗi schema, authentication, DNS hoặc connection không?
- Host trong `PACT_BROKER_DATABASE_URL` phải là `db`, không phải `localhost`.
- Username, database name và password phải khớp với dữ liệu đã được PostgreSQL khởi tạo; chú ý khả năng volume cũ đang giữ credential cũ.
- Nếu password chứa ký tự đặc biệt, chuỗi URL phải được encode đúng.

Không xóa volume ngay khi thấy lỗi kết nối; hãy kiểm tra cấu hình và dữ liệu trước vì volume có thể đang chứa hợp đồng quan trọng.

### 8.2. Cổng 9292 đã được sử dụng

Triệu chứng: Docker báo không thể bind port. Một tiến trình khác có thể đang nghe trên cổng 9292 ở máy host.

Có thể đổi mapping host thành:

```yaml
ports:
  - "127.0.0.1:9293:9292"
```

Sau đó truy cập Broker từ host qua `http://localhost:9293`. **Cổng trong container vẫn là 9292**; URL giữa các container cùng mạng không phải đổi theo cổng host.

### 8.3. Trình duyệt trả 401 Unauthorized

Broker đã nhận HTTP request nhưng credential thiếu hoặc không khớp. Kiểm tra cấu hình Basic Auth và thông tin đăng nhập. Các lệnh publish/verify cũng cần gửi credential tương ứng. Việc PostgreSQL có mật khẩu đúng không tự cấp quyền HTTP vào Broker.

### 8.4. Broker truy cập được nhưng không thấy hợp đồng

Trước hết kiểm tra consumer Pact test đã sinh file hợp đồng chưa và bước publish có thật sự thành công không. Đối chiếu đúng tên consumer/provider, đường dẫn file Pact, địa chỉ Broker, phiên bản và branch. Một Broker mới tạo là rỗng cho đến khi các ứng dụng gửi dữ liệu lên.

### 8.5. Pact đã có nhưng chưa có kết quả xác minh

Publish Pact và chạy provider verification là hai công đoạn khác nhau. Provider cần lấy đúng phiên bản hợp đồng, chuẩn bị dữ liệu test và **publish verification result** cùng version của provider. Nếu không, Broker không thể suy ra provider đã đáp ứng hợp đồng chỉ từ việc file Pact tồn tại.

### 8.6. Khởi động lại mất sạch dữ liệu

Kiểm tra có đang dùng named volume `broker_pgdata` đúng như Compose không và trước đó có chạy `down --volumes` hay thay đổi Compose project name khiến tạo một volume khác không. Compose thường thêm tiền tố project vào tên volume; hai thư mục Compose khác nhau có thể sử dụng hai volume khác nhau dù cùng khai báo khóa `broker_pgdata`.

### 8.7. Docker báo service healthy nhưng HTTP vẫn chưa sẵn sàng

Health check ở ví dụ chỉ áp dụng cho PostgreSQL. Broker còn cần kết nối database và hoàn tất khởi tạo ứng dụng. Hãy chờ theo log và thử gọi HTTP thực tế; không coi `depends_on` là một phép kiểm tra toàn diện cho Broker.

## 9. Giới hạn của môi trường cục bộ và bước chuyển sang CI/CD

Stack trên phù hợp để tìm hiểu Pact Broker, thiết lập các interaction Pact từ Java/Spring, cô lập dữ liệu test và quan sát việc quản lý phiên bản hợp đồng. Khi chuyển sang môi trường nhóm hoặc pipeline:

1. **Khóa phiên bản image** Broker và PostgreSQL, ghi nhận kế hoạch nâng cấp và thay đổi schema.
2. **Không đưa mật khẩu vào Git**; sử dụng secret của CI hoặc nền tảng vận hành, giới hạn quyền truy cập.
3. **Cung cấp URL mạng phù hợp** cho runner và ứng dụng khác máy; cấu hình HTTPS, authentication và reverse proxy nếu Broker dùng chung.
4. **Sao lưu và theo dõi database** để giữ lịch sử Pact và verification; đặt giám sát, dung lượng volume và quy trình phục hồi.
5. **Cấp định danh phiên bản bất biến** khi consumer publish Pact và provider publish verification result; chuyển thông tin branch/environment theo chính sách nhóm.
6. **Chặn triển khai khi thiếu bằng chứng tương thích**, dựa trên kết quả truy vấn với môi trường đích thay vì chỉ dựa vào việc HTTP endpoint của Broker đang hoạt động.

Pact Broker không phải là nơi chạy mọi kiểm thử: consumer test và provider verification vẫn cần runner của từng ứng dụng. Dữ liệu provider state dùng cho verification nên nằm trong database test của `product-provider`, tách khỏi PostgreSQL dùng để lưu nội bộ Pact Broker. Cách tách này giúp bài test lặp lại được mà không làm rối dữ liệu quản lý contract.

## 10. Bài thực hành tổng hợp và tiêu chí hoàn thành

Hãy thực hiện theo thứ tự:

1. Chuẩn bị `.env` và `compose.yaml` cho hai service `db` và `broker`.
2. Khởi động bằng `docker compose up -d`; xác nhận PostgreSQL healthy và Broker phản hồi tại `http://localhost:9292` khi xác thực đúng.
3. Chạy Pact consumer test của `checkout-consumer`, tìm file hợp đồng và publish nó với một consumer version bất biến.
4. Xác minh rằng Broker đã ghi nhận consumer, provider và Pact vừa publish.
5. Chạy provider verification của `product-provider` trên môi trường kiểm thử cô lập; publish result cùng provider version rồi kiểm tra lại dữ liệu trong Broker.
6. Restart riêng Broker và xác nhận hợp đồng vẫn tồn tại nhờ PostgreSQL volume.
7. Thử đổi cổng host từ 9292 thành 9293 và giải thích vì sao một container trong cùng mạng vẫn dùng hostname `broker` với cổng 9292.
8. Giải thích kết quả mong đợi của `can-i-deploy` khi Broker chưa có đủ verification result hoặc dữ liệu deployment của môi trường đích.

Bạn hoàn thành bài khi có thể **khởi chạy và truy cập Pact Broker cùng PostgreSQL, giải thích chính xác network/port/volume, phân biệt publish Pact với publish verification, và mô tả cách dùng dữ liệu phiên bản trên Broker cho bước kiểm tra tương thích trong CI/CD**. Đây là nền tảng để học sâu hơn về Pact Broker và tự động hóa contract testing trong hệ thống Java/Spring.
