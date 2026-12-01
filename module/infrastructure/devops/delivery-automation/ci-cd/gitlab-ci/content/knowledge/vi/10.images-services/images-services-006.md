# Chờ dịch vụ sẵn sàng thay vì chỉ chờ container khởi động

Bài học thuộc chương **Image và services** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong GitLab CI/CD, job có thể sử dụng service container để cung cấp PostgreSQL, MySQL, Redis hoặc một dịch vụ phụ trợ khác. Việc container đã được tạo và đang chạy chưa có nghĩa dịch vụ bên trong đã sẵn sàng nhận yêu cầu. Database có thể còn khởi tạo dữ liệu, ứng dụng có thể đang nạp cấu hình hoặc dịch vụ có thể chưa mở cổng. Nếu job chạy test ngay khi service vừa khởi động, pipeline dễ thất bại ngẫu nhiên.

Bài học này giải thích các mức độ sẵn sàng, cơ chế GitLab Runner chờ service, cách kiểm tra ở cấp giao thức và cách thiết kế retry có giới hạn để job chỉ tiếp tục khi dịch vụ thực sự đáp ứng yêu cầu.

## 1. Phân biệt container đã chạy và dịch vụ đã sẵn sàng

Một service thường đi qua nhiều trạng thái trước khi có thể phục vụ job:

1. Docker tạo container và khởi chạy tiến trình entrypoint.
2. Tiến trình khởi tạo cấu hình, thư mục dữ liệu, schema hoặc các thành phần nội bộ.
3. Dịch vụ mở cổng mạng và bắt đầu nhận kết nối TCP.
4. Dịch vụ chấp nhận giao thức và xử lý yêu cầu hợp lệ.
5. Các chức năng mà ứng dụng cần đã sẵn sàng, chẳng hạn database hoàn tất khởi tạo hoặc API có thể truy vấn dữ liệu.

Các trạng thái này không đồng nghĩa với nhau. Container có thể ở trạng thái `running` trong khi database vẫn đang tạo dữ liệu ban đầu. Cổng TCP có thể đã mở nhưng ứng dụng còn từ chối truy vấn vì chưa hoàn tất migration. Một HTTP endpoint có thể trả về lỗi `503` trong lúc ứng dụng đang khởi tạo dependency.

| Mức kiểm tra | Điều được xác nhận | Điều chưa được bảo đảm |
| --- | --- | --- |
| Container đang chạy | Tiến trình container đã được khởi chạy | Service đã mở cổng hoặc nhận yêu cầu |
| Cổng TCP mở | Có tiến trình nhận kết nối tại cổng được kiểm tra | Giao thức hoạt động đúng, xác thực thành công hoặc dữ liệu đã sẵn sàng |
| Health/readiness probe ở cấp giao thức | Service trả lời một phép kiểm tra cụ thể | Toàn bộ luồng nghiệp vụ của ứng dụng hoạt động đúng |
| Kiểm tra nghiệp vụ | Thao tác mà job cần thực hiện đã thành công | Các chức năng khác ngoài phạm vi phép thử cũng sẵn sàng |

Vì vậy, cần chọn phép kiểm tra phù hợp với điều kiện mà job sắp sử dụng. Nếu job chuẩn bị chạy SQL, hãy thử kết nối PostgreSQL và thực thi một truy vấn đơn giản. Nếu job gọi HTTP API, hãy kiểm tra endpoint readiness hoặc thực hiện một yêu cầu mà pipeline thực sự cần.

## 2. GitLab Runner chờ service như thế nào?

Khi job khai báo `services`, GitLab Runner tạo các service container cùng môi trường thực thi của job. Runner thực hiện kiểm tra khả năng kết nối tới các cổng mà service image khai báo. Có thể chỉ định cổng TCP cần kiểm tra bằng biến `HEALTHCHECK_TCP_PORT` trong cấu hình service.

Ví dụ:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        HEALTHCHECK_TCP_PORT: "5432"
  script:
    - npm test
```

`HEALTHCHECK_TCP_PORT` giúp Runner biết cổng nào cần thử kết nối khi kiểm tra service PostgreSQL. Đây là phép kiểm tra TCP; nó không chứng minh database đã hoàn tất khởi tạo, thông tin đăng nhập hợp lệ hoặc schema mà test cần đã tồn tại.

Runner có thời gian chờ service mặc định. Với Docker executor, quản trị viên có thể điều chỉnh thời gian này trong `config.toml`:

```toml
[runners.docker]
  wait_for_services_timeout = 60
```

Giá trị trên đặt thời gian chờ service là 60 giây cho Docker executor của Runner. Đây là cấu hình phía Runner, không phải một thuộc tính job trong `.gitlab-ci.yml`. Tăng timeout chỉ cho service thêm thời gian vượt qua bước kiểm tra của Runner; nó không thay thế readiness check ở cấp ứng dụng.

Nếu Runner không xác định được cổng cần kiểm tra hoặc không kết nối được tới service trong thời gian cho phép, log job có thể xuất hiện cảnh báo service chưa khởi động đúng cách. Tùy trường hợp, Runner vẫn tiếp tục thực thi job; lệnh trong `script` sau đó có thể thất bại khi kết nối service. Vì vậy, hãy đọc log khởi động service và bổ sung phép kiểm tra rõ ràng trong job thay vì chỉ dựa vào việc container đã được tạo.

## 3. Dùng `HEALTHCHECK_TCP_PORT` đúng mục đích

`HEALTHCHECK_TCP_PORT` là biến mà GitLab Runner dùng để kiểm tra cổng TCP của service. Nó hữu ích khi image không khai báo cổng theo cách Runner có thể tự nhận diện hoặc khi muốn chỉ rõ cổng cần kiểm tra.

```yaml
services:
  - name: redis:7-alpine
    alias: cache
    variables:
      HEALTHCHECK_TCP_PORT: "6379"
```

Với cấu hình trên, Runner kiểm tra khả năng kết nối TCP tới cổng `6379` của service Redis. Job vẫn nên xác minh Redis trả lời đúng giao thức, chẳng hạn gửi lệnh `PING` và nhận `PONG`.

Không nên hiểu `HEALTHCHECK_TCP_PORT` là lệnh `HEALTHCHECK` của Dockerfile hoặc một phép kiểm tra nghiệp vụ. Nó chỉ chỉ ra cổng TCP để Runner thử kết nối. Nếu cổng mở sớm hơn thời điểm service sẵn sàng xử lý yêu cầu, phép thử ở cấp TCP vẫn có thể thành công quá sớm.

## 4. Kiểm tra readiness ở cấp ứng dụng trong `script`

Sau khi Runner đã tạo service và thực hiện bước chờ ban đầu, job nên có một readiness check phù hợp trước khi chạy test hoặc build phụ thuộc vào service. Phép kiểm tra nên:

- Dùng hostname hoặc alias được khai báo trong `services`.
- Kiểm tra đúng cổng và giao thức mà job sẽ sử dụng.
- Có giới hạn thời gian hoặc số lần thử để job không chờ vô hạn.
- Ghi log dễ hiểu khi hết thời gian chờ.
- Dùng thông tin xác thực của môi trường kiểm thử và không in secrets ra log.

### Ví dụ: chờ PostgreSQL chấp nhận truy vấn

Ví dụ sau dùng image Node cho job và PostgreSQL làm service. Job cài PostgreSQL client, chờ `pg_isready` thành công rồi thực hiện truy vấn thử trước khi chạy test:

```yaml
integration_test:
  image: node:22-alpine
  services:
    - name: postgres:16-alpine
      alias: db
      variables:
        HEALTHCHECK_TCP_PORT: "5432"
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: "test-only-password"
  script:
    - apk add --no-cache postgresql-client
    - |
      attempt=0
      until pg_isready -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 30 ]; then
          echo "PostgreSQL chưa sẵn sàng sau 60 giây"
          exit 1
        fi
        sleep 2
      done
    - PGPASSWORD="$POSTGRES_PASSWORD" psql -h db -p 5432 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c 'SELECT 1'
    - npm ci
    - npm test
```

Diễn biến của job:

1. Runner khởi chạy service PostgreSQL với alias `db` và thử cổng TCP `5432` theo cấu hình `HEALTHCHECK_TCP_PORT`.
2. Job cài `postgresql-client` để có các lệnh `pg_isready` và `psql`.
3. Vòng lặp gọi `pg_isready` tối đa 30 lần, mỗi lần cách nhau 2 giây. Khi PostgreSQL nhận kết nối, vòng lặp kết thúc và job tiếp tục.
4. `psql` thực thi `SELECT 1` để xác nhận job có thể kết nối và chạy truy vấn bằng thông tin đăng nhập đã cấu hình.
5. Chỉ sau khi readiness check thành công, job mới cài dependency và chạy test.

Mật khẩu `test-only-password` chỉ là giá trị minh họa cho môi trường kiểm thử. Trong dự án thực tế, dùng CI/CD variable phù hợp, giới hạn quyền database và tránh ghi giá trị mật khẩu ra log. Nếu ứng dụng cần schema hoặc dữ liệu mẫu, hãy thêm bước migration/seed có thể lặp lại sau khi database đã chấp nhận truy vấn.

## 5. Các cách kiểm tra readiness theo loại service

Mỗi service có giao thức và cách xác định sẵn sàng khác nhau. Chọn lệnh kiểm tra phù hợp với image của job hoặc cài client cần thiết trước khi thực hiện.

| Service | Phép kiểm tra gợi ý | Kết quả cần xác nhận |
| --- | --- | --- |
| PostgreSQL | `pg_isready -h db -p 5432` rồi chạy `psql ... -c 'SELECT 1'` | Server nhận kết nối và truy vấn thực hiện được |
| MySQL | `mysqladmin ping -h db -P 3306` rồi thực hiện truy vấn `SELECT 1` | Server phản hồi và tài khoản test đăng nhập được |
| Redis | `redis-cli -h cache -p 6379 PING` | Nhận phản hồi `PONG` |
| HTTP API | `curl --fail --silent http://api:8080/readyz` | Endpoint readiness trả mã HTTP thành công |
| Elasticsearch | Gọi endpoint health/cluster health qua HTTP | Cluster đạt trạng thái mà job yêu cầu |

Một phép thử TCP phù hợp cho bước khởi động ban đầu, nhưng phép thử giao thức cho biết service đã xử lý được yêu cầu. Nếu job cần một điều kiện cao hơn, chẳng hạn cluster Elasticsearch phải đạt trạng thái `green`, hãy kiểm tra đúng điều kiện đó thay vì chỉ kiểm tra HTTP trả `200`.

### Ví dụ: chờ Redis trả lời `PONG`

```yaml
redis_test:
  image: redis:7-alpine
  services:
    - name: redis:7-alpine
      alias: cache
      variables:
        HEALTHCHECK_TCP_PORT: "6379"
  script:
    - |
      attempt=0
      until [ "$(redis-cli -h cache -p 6379 ping 2>/dev/null || true)" = "PONG" ]; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 20 ]; then
          echo "Redis không trả lời PONG sau 40 giây"
          exit 1
        fi
        sleep 2
      done
    - redis-cli -h cache -p 6379 SET ci:ready yes
    - test "$(redis-cli -h cache -p 6379 GET ci:ready)" = "yes"
```

Ví dụ này xác minh Redis xử lý được lệnh `PING`, sau đó thực hiện một thao tác ghi/đọc nhỏ để xác nhận chức năng mà job cần. Với Redis có bật xác thực hoặc TLS, hãy bổ sung cấu hình client và secret phù hợp; không đưa mật khẩu vào dòng lệnh có thể bị ghi lại trong log.

## 6. Retry có giới hạn và backoff

Một vòng lặp chờ nên có giới hạn. Nếu chỉ dùng:

```sh
until curl http://api:8080/health; do
  sleep 1
done
```

job có thể chờ vô hạn nếu service không bao giờ sẵn sàng. Điều đó chiếm Runner, kéo dài pipeline và làm nguyên nhân lỗi khó nhận biết.

Một chiến lược tốt là:

1. Đặt tổng thời gian chờ tối đa theo thời gian khởi động bình thường của service.
2. Thử lại theo chu kỳ hoặc backoff tăng dần để giảm số request khi service đang quá tải.
3. Dừng ngay khi phép kiểm tra thành công.
4. Khi hết thời gian, in thông báo có tên service, host, port và phép kiểm tra đã thất bại rồi trả mã thoát khác `0`.
5. Giữ log service và log job đủ để phân biệt lỗi khởi động, lỗi mạng, lỗi xác thực và lỗi ứng dụng.

Ví dụ hàm chờ HTTP với thời gian thử tối đa:

```yaml
api_integration_test:
  image: alpine:3.20
  services:
    - name: registry.example.com/team/api-test:1.4
      alias: api
  script:
    - apk add --no-cache curl
    - |
      attempt=0
      max_attempts=30
      until curl --fail --silent --show-error http://api:8080/readyz >/dev/null; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge "$max_attempts" ]; then
          echo "API không sẵn sàng sau ${max_attempts} lần thử"
          exit 1
        fi
        sleep 2
      done
    - curl --fail --show-error http://api:8080/health
```

Image, endpoint và cổng trong ví dụ cần khớp với dịch vụ kiểm thử thực tế. Endpoint `/readyz` nên trả thành công chỉ khi ứng dụng đã sẵn sàng phục vụ công việc cần thiết. Nếu `/health` chỉ báo tiến trình còn sống (*liveness*) nhưng không kiểm tra dependency, không dùng nó thay cho readiness.

## 7. Phân biệt liveness, readiness và startup probe

Các khái niệm probe thường gặp trong hệ thống triển khai cũng giúp thiết kế readiness cho CI:

- **Liveness:** tiến trình còn sống và không bị treo đến mức cần khởi động lại. Liveness thành công không nhất thiết có nghĩa ứng dụng nhận được yêu cầu nghiệp vụ.
- **Readiness:** ứng dụng có thể nhận lưu lượng hoặc thực hiện công việc mà hệ thống yêu cầu. Đây là tín hiệu phù hợp để quyết định job có thể bắt đầu test phụ thuộc vào service hay chưa.
- **Startup:** ứng dụng đã vượt qua giai đoạn khởi động ban đầu. Probe này hữu ích cho service khởi tạo lâu, tránh đánh giá nhầm tiến trình đang khởi tạo là không hoạt động.

`HEALTHCHECK_TCP_PORT` của GitLab Runner không thay thế ba loại kiểm tra ở cấp ứng dụng này. Nó chỉ giúp Runner thử kết nối TCP tới cổng được chỉ định. Nếu service có endpoint readiness riêng, hãy gọi endpoint đó trong `script` trước khi thực hiện bước phụ thuộc.

## 8. Chẩn đoán khi service không sẵn sàng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Container service chạy nhưng TCP không kết nối được | Service chưa mở cổng, sai port, tiến trình khởi động lỗi | Kiểm tra log service, `EXPOSE`, `HEALTHCHECK_TCP_PORT` và port thực tế |
| TCP kết nối được nhưng lệnh client thất bại | Service chưa sẵn sàng ở cấp giao thức, sai credential hoặc database chưa khởi tạo xong | Thử lệnh client cụ thể, kiểm tra biến môi trường và log khởi tạo |
| `pg_isready` thành công nhưng test báo thiếu bảng | Database đã nhận kết nối nhưng migration chưa chạy | Chạy migration/seed sau readiness check và xác minh schema |
| Service không được phân giải hostname | Alias sai hoặc job và service không cùng network | Kiểm tra `services:alias`, cấu hình Docker executor và network |
| Job chờ hết timeout | Service khởi động quá lâu hoặc không bao giờ sẵn sàng | Xem log service, tài nguyên Runner, giới hạn retry và nguyên nhân khởi tạo |
| Runner cảnh báo service chưa khởi động đúng cách nhưng job vẫn bắt đầu | Cổng kiểm tra không phản hồi trong timeout hoặc Runner không xác định được cổng | Khai báo `HEALTHCHECK_TCP_PORT`, kiểm tra `wait_for_services_timeout` và thêm probe trong script |

Khi điều tra, hãy phân biệt lỗi ở bước tạo container, lỗi kết nối TCP, lỗi giao thức, lỗi xác thực và lỗi dữ liệu. Mỗi loại cần cách xử lý khác nhau; chỉ tăng thời gian chờ sẽ không sửa được sai hostname, sai credential hoặc migration bị lỗi.

## 9. Nguyên tắc thiết kế readiness check đáng tin cậy

- **Kiểm tra điều kiện thực sự cần:** nếu job cần truy vấn database, hãy chạy truy vấn; nếu cần API phục vụ, hãy gọi readiness endpoint.
- **Có giới hạn thời gian:** đặt số lần thử và khoảng chờ hợp lý; tránh vòng lặp vô hạn.
- **Dùng hostname ổn định:** kết nối qua alias trong `services`, không hard-code IP container.
- **Không nhầm TCP với readiness:** cổng mở chỉ chứng minh có thể kết nối TCP.
- **Không che giấu lỗi:** chỉ retry lỗi tạm thời; lỗi cấu hình, xác thực hoặc cú pháp cần được báo rõ.
- **Tách readiness khỏi migration:** chờ database sẵn sàng trước, sau đó chạy migration/seed và xác minh schema.
- **Quản lý secrets đúng cách:** dùng biến CI/CD phù hợp, không echo mật khẩu hoặc ghi secret vào artifact.
- **Giữ timeout đồng bộ:** thời gian chờ service của Runner, thời gian retry trong script và timeout tổng của job cần được cân đối.

## 10. Tình huống tự kiểm tra

**Tình huống 1:** GitLab Runner báo service container đã khởi động và cổng `5432` mở. Job chạy test ngay nhưng thất bại vì PostgreSQL chưa hoàn tất khởi tạo. Vì sao?

**Trả lời:** Runner mới xác nhận cổng TCP có thể kết nối. Điều đó không chứng minh database đã sẵn sàng xử lý truy vấn. Job cần thêm readiness check bằng `pg_isready` và một truy vấn thử trước khi chạy test.

**Tình huống 2:** Job dùng Redis service với alias `cache`. `HEALTHCHECK_TCP_PORT` nên đặt là bao nhiêu và phép kiểm tra nào xác nhận Redis xử lý được giao thức?

**Trả lời:** Đặt `HEALTHCHECK_TCP_PORT: "6379"` cho cổng Redis mặc định. Sau đó chạy `redis-cli -h cache -p 6379 ping` và chờ kết quả `PONG`.

**Tình huống 3:** Một vòng lặp `until` chờ service nhưng không có điều kiện dừng. Điều gì có thể xảy ra?

**Trả lời:** Job có thể chờ vô hạn, chiếm runner và kéo dài pipeline. Hãy giới hạn số lần thử hoặc thời gian tối đa, ghi thông báo rõ ràng và trả lỗi khi hết thời gian.

**Tình huống 4:** `pg_isready` trả thành công nhưng ứng dụng báo bảng `orders` chưa tồn tại. Cần bổ sung bước nào?

**Trả lời:** Database đã nhận kết nối nhưng schema chưa sẵn sàng. Sau readiness check, chạy migration hoặc seed dữ liệu cần thiết, rồi kiểm tra bảng trước khi thực thi test.

**Tình huống 5:** Nhóm tăng `wait_for_services_timeout` từ 30 lên 90 giây nhưng service vẫn không thể xử lý truy vấn. Việc tăng timeout có đủ không?

**Trả lời:** Không. Timeout dài hơn chỉ cho service thêm thời gian ở bước chờ TCP của Runner. Cần kiểm tra log khởi động, cấu hình, credential và readiness ở cấp giao thức; đồng thời giữ retry trong job có giới hạn.

## Kết luận

Container `running` chỉ cho biết tiến trình đã được khởi chạy; cổng TCP mở chỉ cho biết có thể thiết lập kết nối. Job cần chờ tới khi service đáp ứng đúng giao thức và điều kiện nghiệp vụ mà công việc sắp thực hiện. Hãy kết hợp cơ chế chờ cổng của GitLab Runner, `HEALTHCHECK_TCP_PORT`, timeout phù hợp và readiness check có giới hạn trong `script`. Cách này giảm lỗi do timing, giúp log dễ chẩn đoán và làm pipeline ổn định hơn.
