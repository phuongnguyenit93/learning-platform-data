# Alias, DNS và cách job kết nối đến service

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Nhiều job cần một dịch vụ phụ trợ để kiểm thử hoặc build, chẳng hạn PostgreSQL, Redis, MongoDB hay một HTTP mock server. GitLab CI/CD cho phép khai báo các service container bên cạnh container chạy job. Để ứng dụng trong job truy cập đúng service, cần hiểu hostname, alias, DNS, port và cách mạng của executor hoạt động.

Bài học này giải thích cách GitLab Runner kết nối job với service, cách đặt alias ổn định và cách kiểm tra kết nối khi DNS hoặc service chưa sẵn sàng. Sau bài học, người học có thể:

- Phân biệt image chạy job với image của service.
- Giải thích alias và DNS name mà job dùng để tìm service.
- Kết nối ứng dụng tới service bằng hostname và port phù hợp.
- Phân biệt cách kết nối trong Docker executor và Kubernetes executor.
- Kiểm tra DNS, cổng mạng và trạng thái sẵn sàng của service.
- Tránh các lỗi thường gặp như dùng `localhost` sai ngữ cảnh hoặc dùng IP container cố định.

## 1. Job image và service image có vai trò khác nhau

Trong một job, `image` chỉ định môi trường thực thi chính, nơi GitLab Runner chạy `before_script` và `script`. `services` khai báo các container phụ trợ được khởi động để job có thể gọi tới, ví dụ cơ sở dữ liệu, cache hoặc dịch vụ giả lập.

Ví dụ:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16
      alias: db
    - name: redis:7-alpine
      alias: cache
  script:
    - npm ci
    - npm run test:integration
```

Trong ví dụ này:

- `node:22-alpine` là image của job; Node.js và npm được dùng để chạy lệnh kiểm thử.
- `postgres:16` là service container cung cấp PostgreSQL.
- `redis:7-alpine` là service container cung cấp Redis.
- `db` và `cache` là các hostname mà ứng dụng trong job có thể dùng để kết nối tới các service tương ứng khi dùng Docker executor.

Service không phải là một job riêng trong pipeline. Nó được khởi chạy cùng job và tồn tại trong thời gian job cần dùng. Khi job kết thúc, runner dọn môi trường service theo vòng đời của job. Vì vậy, service khai báo trong một job không tự tồn tại để job ở pipeline khác hoặc job kế tiếp sử dụng.

## 2. Alias là hostname để tìm service

Với Docker executor, GitLab Runner kết nối container chạy job và các service container vào mạng mà chúng có thể giao tiếp. Docker cung cấp phân giải tên trên mạng container: hostname được gán cho service sẽ phân giải tới địa chỉ IP hiện tại của container đó.

Trường `alias` trong khai báo service đặt hostname mà job dùng để truy cập service. Ví dụ:

```yaml
services:
  - name: postgres:16
    alias: db
```

Ứng dụng kết nối tới `db:5432`, trong đó `db` là alias và `5432` là cổng PostgreSQL. Không cần biết IP nội bộ của container. IP có thể thay đổi giữa các lần chạy, trong khi alias được cấu hình trong YAML giữ nguyên.

Nên khai báo alias tường minh, ngắn gọn và dễ đọc, chẳng hạn `db`, `cache`, `queue` hoặc `mock-api`. Dùng chữ thường, chữ số và dấu gạch nối để tạo hostname dễ tương thích với các thư viện DNS và ứng dụng. Tránh dựa vào tên mặc định suy ra từ image vì tên registry, group, repository hoặc tag có thể làm hostname dài và khó đoán.

Nếu không khai báo alias, GitLab Runner tạo alias mặc định dựa trên tên image. Cách tạo alias mặc định phụ thuộc định dạng tên image và có thể không thuận tiện khi image nằm trong registry có đường dẫn nhiều cấp. Khi hostname là một phần của cấu hình ứng dụng, hãy đặt `alias` rõ ràng để cấu hình dễ đọc và ổn định.

## 3. DNS và mạng giữa job với service

Trong Docker executor, job container và service container giao tiếp qua mạng container do runner chuẩn bị. DNS nội bộ của mạng này phân giải alias tới service tương ứng. Ứng dụng sử dụng hostname và cổng của service như khi kết nối tới một máy chủ mạng thông thường.

```mermaid
flowchart LR
    subgraph JobNetwork[Network của job]
        J[Job container\nNode.js / test runner]
        D[Service container\nPostgreSQL]
        R[Service container\nRedis]
        DNS[DNS nội bộ\ndb / cache]
    end
    J -->|db:5432| DNS
    DNS --> D
    J -->|cache:6379| DNS
    DNS --> R
```

Trong một job, cấu hình ứng dụng có thể dùng:

| Service | Alias | Port mặc định thường dùng | Ví dụ cấu hình client |
| --- | --- | ---: | --- |
| PostgreSQL | `db` | `5432` | `DB_HOST=db`, `DB_PORT=5432` |
| Redis | `cache` | `6379` | `REDIS_HOST=cache`, `REDIS_PORT=6379` |
| MongoDB | `mongo` | `27017` | `MONGO_URL=mongodb://mongo:27017/app_test` |
| HTTP mock server | `mock-api` | `8080` (nếu image cấu hình như vậy) | `API_BASE_URL=http://mock-api:8080` |

Port trong bảng là cổng dịch vụ thường dùng, không phải bảo đảm mọi image đều lắng nghe cổng đó. Hãy kiểm tra tài liệu image và cấu hình ứng dụng. Job container truy cập cổng nội bộ của service trực tiếp trên mạng chung; thường không cần publish port ra host như khi chạy `docker run -p` trên máy cá nhân.

Không dùng IP container cố định vì IP có thể đổi giữa các lần chạy. Không dùng `localhost` để gọi service trong Docker executor: `localhost` bên trong job container trỏ về chính job container, không phải service container. Dùng alias, ví dụ `db:5432`.

## 4. Khai báo service trong .gitlab-ci.yml

Một service có thể được khai báo bằng tên image đơn giản hoặc bằng map để đặt các thuộc tính như `name` và `alias`. Ví dụ đầy đủ hơn:

```yaml
api_test:
  image: node:22-alpine
  services:
    - name: postgres:16
      alias: db
    - name: redis:7-alpine
      alias: cache
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-example
    DB_HOST: db
    DB_PORT: "5432"
    REDIS_HOST: cache
    REDIS_PORT: "6379"
  script:
    - npm ci
    - npm run test:integration
```

Các biến `POSTGRES_DB`, `POSTGRES_USER` và `POSTGRES_PASSWORD` là biến cấu hình mà image PostgreSQL chính thức sử dụng để khởi tạo database. `DB_HOST` và `REDIS_HOST` là ví dụ biến do ứng dụng sử dụng; tên biến thực tế tùy framework hoặc thư viện kết nối.

Trong ví dụ học tập, `ci-only-example` là mật khẩu giả. Với môi trường thật, hãy lưu mật khẩu và token trong CI/CD variables hoặc secret manager, giới hạn scope và quyền truy cập phù hợp. Không commit credentials thật vào `.gitlab-ci.yml`.

Có thể khai báo `services` ở cấp toàn cục để nhiều job cùng dùng, hoặc ở cấp job để chỉ job cần mới khởi động service. Ưu tiên khai báo ở cấp job khi mỗi job cần bộ service khác nhau; cách này giúp tránh khởi động dịch vụ không cần thiết và làm rõ phụ thuộc của job.

## 5. Kết nối tới PostgreSQL bằng alias db

Ví dụ sau dùng image PostgreSQL cho service và image PostgreSQL cho job để có sẵn `pg_isready` và `psql` trong container chạy script:

```yaml
postgres_test:
  image:
    name: postgres:16
    entrypoint: [""]
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: ci_user
    POSTGRES_PASSWORD: ci-only-example
  script:
    - |
      ready=0
      for attempt in $(seq 1 30); do
        if pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; then
          ready=1
          break
        fi
        sleep 2
      done
      test "$ready" -eq 1
    - export PGPASSWORD="$POSTGRES_PASSWORD"
    - psql -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c 'SELECT 1;'
```

Các bước hoạt động:

1. Runner khởi động job container và service PostgreSQL.
2. Alias `db` được dùng làm hostname để job tìm service trên mạng Docker.
3. Script lặp kiểm tra `pg_isready` tối đa 30 lần, mỗi lần cách nhau 2 giây.
4. Khi PostgreSQL sẵn sàng, `psql` kết nối tới host `db`, cổng `5432` và chạy truy vấn kiểm tra.

Vòng lặp readiness giúp tránh lỗi do tiến trình database cần thời gian khởi tạo. Runner có thể chờ một số cổng được image khai báo trước khi chạy script, nhưng việc cổng TCP mở không bảo đảm database đã hoàn tất khởi tạo hoặc đã sẵn sàng xử lý truy vấn. Kiểm tra bằng công cụ chuyên dụng như `pg_isready` đáng tin cậy hơn.

Trong ứng dụng thực tế, cấu hình connection string thường có dạng `postgresql://ci_user:<password>@db:5432/app_test`. Hãy lấy mật khẩu từ biến bảo mật khi chạy và tránh in connection string chứa mật khẩu ra log.

## 6. Kết nối tới nhiều service trong cùng job

Một job tích hợp có thể cần database, cache và message broker. Mỗi service nên có alias riêng:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16
      alias: db
    - name: redis:7-alpine
      alias: cache
    - name: rabbitmq:3-management
      alias: broker
  variables:
    DB_HOST: db
    DB_PORT: "5432"
    REDIS_HOST: cache
    REDIS_PORT: "6379"
    AMQP_HOST: broker
    AMQP_PORT: "5672"
  script:
    - npm ci
    - npm run test:integration
```

Ứng dụng dùng `db`, `cache` và `broker` như hostname. Mỗi client phải sử dụng đúng port, giao thức và thông tin xác thực của service. Với message broker hoặc database có cơ chế bootstrap lâu hơn, cần kiểm tra readiness riêng cho từng service trước khi chạy test.

Không đặt cùng một alias cho nhiều service trong cùng mạng job. Nếu hostname trùng, kết quả phân giải có thể không xác định theo ý muốn và client có thể kết nối nhầm service.

## 7. Khác biệt giữa Docker executor và Kubernetes executor

Không phải mọi executor đều triển khai service theo cùng một cách.

| Nội dung | Docker executor | Kubernetes executor |
| --- | --- | --- |
| Môi trường job | Job chạy trong container trên mạng Docker do runner tạo. | Job chạy trong container của Pod do runner tạo. |
| Service | Mỗi service thường là container riêng được gắn vào mạng của job. | Service được chạy dưới dạng container phụ trong cùng Pod với job. |
| Kết nối thường dùng | Alias/DNS name và port, ví dụ `db:5432`. | Các container trong cùng Pod chia sẻ network namespace; thường kết nối qua `localhost:<port>`. |
| Vòng đời | Container service gắn với job và được runner dọn sau job. | Container service gắn với Pod và kết thúc theo vòng đời Pod. |
| DNS giữa các job | Alias chỉ dùng trong mạng của job đó. | Pod khác nhau cần cơ chế mạng/DNS của Kubernetes nếu muốn giao tiếp. |

Shell executor không tạo container service từ khai báo `services`. Nếu job cần database hoặc cache riêng, hãy dùng executor hỗ trợ service containers hoặc kết nối tới một dịch vụ bên ngoài đã được quản trị.

Với Kubernetes executor, container job và service trong cùng Pod dùng chung network namespace nên có thể gọi service qua `localhost` nếu service lắng nghe trên cổng tương ứng. Alias Docker không nên được mặc định xem là DNS service của Kubernetes. Nếu cần một hostname ổn định để nhiều Pod hoặc job khác nhau cùng truy cập, hãy tạo Kubernetes Service resource trong cluster và dùng DNS name của Service đó.

Do cách triển khai khác nhau, hãy xác định executor thực tế trước khi chọn hostname. Một cấu hình `DB_HOST=db` đúng với Docker executor có thể không hoạt động như mong đợi trên Kubernetes executor nếu không có DNS record `db` trong cluster.

## 8. Service chỉ tồn tại trong phạm vi job

Service khai báo trong `services` được tạo để phục vụ job đang chạy. Alias và DNS record của service gắn với môi trường mạng đó. Job khác trong cùng pipeline không tự động nhìn thấy service này, kể cả khi nó khai báo cùng alias.

Ví dụ, nếu job `unit_test` khai báo PostgreSQL alias `db`, job `integration_test` phải khai báo service PostgreSQL của riêng nó hoặc kết nối tới một database bên ngoài có vòng đời độc lập. Không thể dựa vào service container của `unit_test` còn tồn tại sau khi job kết thúc.

Nếu nhiều job cần dùng chung một môi trường lâu dài, hãy triển khai dịch vụ đó bên ngoài vòng đời job, chẳng hạn một database trong môi trường test dùng chung, một namespace Kubernetes hoặc một dịch vụ test được quản lý riêng. Khi đó cần quản lý dữ liệu, isolation, quyền và dọn dẹp độc lập với từng job.

## 9. DNS và kết nối: cách kiểm tra khi gặp lỗi

Khi job không kết nối được service, hãy tách điều tra thành ba câu hỏi: hostname có phân giải được không, port có truy cập được không, và ứng dụng có sẵn sàng xử lý yêu cầu không.

| Lớp kiểm tra | Câu hỏi | Công cụ ví dụ |
| --- | --- | --- |
| DNS | Alias có phân giải thành địa chỉ IP không? | `getent hosts db`, `nslookup db` nếu image có công cụ tương ứng. |
| TCP | Có thể mở kết nối tới port của service không? | `nc -vz db 5432` nếu có netcat; công cụ client chuyên dụng cũng có thể kiểm tra. |
| Ứng dụng | Database hoặc service đã sẵn sàng chưa? | `pg_isready -h db -p 5432`, `redis-cli -h cache ping`, hoặc health endpoint. |

Không phải image nào cũng cài sẵn `getent`, `nslookup` hoặc `nc`. Nếu cần dùng chúng trong job, hãy chọn image có công cụ hoặc cài đặt chúng theo cách phù hợp. Với database, nên ưu tiên health/readiness tool của chính dịch vụ.

Một số lỗi thường gặp:

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `could not translate host name` | Alias sai, service không được khai báo hoặc job chạy bằng executor không hỗ trợ DNS alias như mong đợi. | Kiểm tra `services`, `alias` và loại executor. |
| `connection refused` | Hostname đã phân giải nhưng service chưa lắng nghe hoặc dùng sai port. | Chờ readiness, kiểm tra port và log service. |
| Timeout khi kết nối | Service chưa sẵn sàng, firewall/network policy hoặc service không bind vào interface phù hợp. | Kiểm tra thời gian khởi động, mạng và địa chỉ bind của service. |
| Kết nối nhầm service | Alias trùng hoặc ứng dụng vẫn dùng hostname cũ. | Dùng alias riêng, kiểm tra connection string và biến môi trường. |
| Chạy được local nhưng thất bại CI | Local dùng port publish/localhost; CI dùng mạng container riêng. | Dùng alias service trong Docker executor và đúng port nội bộ. |
| Job thứ hai không tìm thấy service của job đầu | Service chỉ sống trong vòng đời job đầu. | Khai báo service ở từng job hoặc dùng dịch vụ bên ngoài có vòng đời riêng. |

Nếu cần xem log service container, kiểm tra log job và log GitLab Runner theo cấu hình executor. Tùy chọn debug service có thể làm log của service và job xen kẽ; log này có nguy cơ chứa dữ liệu nhạy cảm. Chỉ bật trong môi trường kiểm soát, tránh chạy khi job có secret thật và tắt sau khi điều tra.

## 10. Cấu hình ứng dụng bằng alias thay vì IP

Ứng dụng nên nhận hostname và port qua biến môi trường để có thể chạy trong nhiều môi trường mà không sửa mã nguồn:

```yaml
variables:
  DB_HOST: db
  DB_PORT: "5432"
  REDIS_HOST: cache
  REDIS_PORT: "6379"
```

Ứng dụng đọc các biến này khi khởi động và tạo connection pool. Trong môi trường phát triển, `DB_HOST` có thể là `localhost`; trong job Docker executor, nó là `db`; trong Kubernetes, nó có thể là `localhost` cho sidecar cùng Pod hoặc DNS name của Kubernetes Service. Mã nguồn không cần hard-code IP container.

Nếu dùng connection URL, hãy tách thành các biến hoặc tạo URL trong runtime. Tránh đặt mật khẩu trực tiếp trong YAML và tránh echo biến có chứa credentials. Với service cần xác thực, cấu hình tài khoản riêng cho job và giới hạn quyền trên database test.

## 11. Nguyên tắc thiết kế service alias dễ vận hành

- Đặt alias tường minh cho service trong Docker executor; chọn tên ngắn, duy nhất và dễ đọc.
- Dùng hostname và port nội bộ của service thay vì IP container hoặc port publish trên host.
- Không dùng `localhost` cho service container riêng trong Docker executor.
- Xác định executor trước khi chọn cách kết nối; Kubernetes executor thường dùng localhost cho container cùng Pod.
- Kiểm tra DNS, TCP và readiness theo từng lớp để khoanh vùng lỗi.
- Không giả định service đã sẵn sàng chỉ vì container đã được tạo hoặc port đã mở.
- Khai báo service trong từng job cần dùng; không dựa vào service của job khác.
- Dùng biến môi trường để cấu hình hostname, port và credentials; giữ secrets ngoài repository.
- Dùng image tin cậy, ghim phiên bản phù hợp và tránh bật debug service khi có secret thật.

Khi hiểu alias, DNS và mạng của executor, người phát triển có thể cấu hình job kết nối đúng database, cache hoặc API phụ trợ. Hostname tường minh cùng kiểm tra readiness giúp pipeline ít phụ thuộc vào IP động, giảm lỗi kết nối và làm cho kiểm thử tích hợp ổn định hơn.
