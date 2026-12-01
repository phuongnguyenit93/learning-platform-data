# Image hoặc service không khởi động, sai DNS hoặc chưa sẵn sàng

Trong GitLab CI/CD, job thường chạy bên trong một container được khai báo bằng **image**. Job có thể cần thêm một hoặc nhiều container phụ, chẳng hạn PostgreSQL, Redis hoặc dịch vụ giả lập API. Các container phụ này được khai báo bằng **services**. Khi pipeline gặp lỗi tải image, service dừng ngay sau khi khởi động, không phân giải được tên máy chủ hoặc kết nối quá sớm, cần xác định chính xác lỗi nằm ở giai đoạn nào.

Các thông báo thường gặp gồm:

- **pull access denied**, **manifest unknown** hoặc **unauthorized**: Runner không tải được image.
- **exec format error** hoặc lỗi không tìm thấy shell: image không tương thích với kiến trúc hoặc cách Runner khởi chạy job.
- **Service ... probably didn't start properly**: Runner không xác nhận được service đã mở cổng cần thiết.
- **could not resolve host**, **Name or service not known**: tên service không phân giải được trong mạng của job.
- **connection refused**, **connection timed out** hoặc lỗi xác thực: service có thể chưa sẵn sàng, không lắng nghe đúng cổng hoặc từ chối thông tin đăng nhập.

## 1. Phân biệt image của job và service

**image** là môi trường thực thi chính. Runner phải tải và khởi chạy image này trước khi chạy **before_script** hoặc **script**. Vì vậy, lệnh đăng nhập registry đặt trong **before_script** không thể sửa lỗi xác thực khi Runner đang tải chính image của job.

**services** khai báo các container phụ chạy cùng job. Với Docker executor, job và các service được kết nối qua mạng do Runner thiết lập. Job truy cập service bằng hostname hoặc alias của service, cùng cổng mà ứng dụng trong service đang lắng nghe. Service là một container riêng; tiến trình trong service không tự động trở thành tiến trình trong container job.

| Thành phần | Vai trò | Cách kiểm tra chính |
| --- | --- | --- |
| **image** | Cung cấp shell, công cụ và môi trường chạy script | Registry, tag, quyền tải, kiến trúc CPU, shell và entrypoint |
| **services** | Cung cấp cơ sở dữ liệu hoặc dịch vụ phụ trợ | Log khởi động, lệnh chạy, biến môi trường, cổng lắng nghe và tài nguyên |
| Alias/DNS | Cho phép job tìm đúng container service | Alias khai báo, DNS trong mạng job và executor |
| Readiness | Xác nhận ứng dụng trong service đã nhận yêu cầu | Health check ở tầng ứng dụng và thử kết nối có giới hạn thời gian |

Nên khai báo alias rõ ràng để cấu hình ứng dụng không phụ thuộc vào cách Runner tạo hostname mặc định:

~~~yaml
image: postgres:16

services:
  - name: postgres:16
    alias: db

variables:
  DB_HOST: db
  DB_PORT: "5432"
~~~

Trong ví dụ này, job dùng **db** làm hostname. Không dùng **localhost** để truy cập PostgreSQL khi chạy với Docker executor: **localhost** trỏ đến container job, còn PostgreSQL chạy trong container service riêng. Với executor khác, cần kiểm tra mô hình mạng mà Runner cấu hình và dùng hostname/alias được hỗ trợ trong môi trường đó.

## 2. Khoanh vùng lỗi tải và khởi chạy image

Khi lỗi xuất hiện trước dòng **Running before_script** hoặc **Running script**, hãy kiểm tra image của job trước:

1. **Kiểm tra tên và tag.** Xác nhận image, registry, namespace và tag tồn tại. Lỗi **manifest unknown** thường chỉ ra tag hoặc manifest không có trong registry.
2. **Kiểm tra quyền truy cập.** Với image riêng tư, cấu hình thông tin xác thực bằng **DOCKER_AUTH_CONFIG** trong CI/CD variables hoặc cấu hình Runner phù hợp. Định dạng JSON phải khớp hostname registry. Dùng biến được bảo vệ và che giá trị bí mật; không commit token hoặc mật khẩu vào **.gitlab-ci.yml**.
3. **Kiểm tra vị trí tải image.** Image được Runner tải trước khi script bắt đầu. Vì thế, cài Docker CLI hoặc chạy **docker login** trong **before_script** không cấp quyền cho thao tác tải image ban đầu. Cần cấu hình quyền ở phía Runner hoặc dùng cơ chế xác thực image được GitLab Runner hỗ trợ.
4. **Kiểm tra kết nối từ Runner đến registry.** Xác minh DNS, proxy, firewall, chứng chỉ TLS và khả năng truy cập registry từ máy chạy Runner. Máy phát triển tải được image không chứng minh Runner cũng có cùng quyền truy cập mạng.
5. **Kiểm tra kiến trúc và hệ điều hành.** **exec format error** có thể xảy ra khi image chỉ chứa binary cho kiến trúc CPU khác. Chọn image hỗ trợ nền tảng của Runner hoặc cung cấp manifest đa kiến trúc.
6. **Kiểm tra shell và entrypoint.** Job image cần có shell mà Runner có thể gọi. Image tối giản hoặc distroless có thể không có **sh**/**bash**; entrypoint tùy chỉnh cũng có thể ngăn Runner thực thi script. Dùng image build có shell và công cụ cần thiết cho job.

Với service image riêng tư, áp dụng cùng cách kiểm tra quyền tải và khả năng truy cập registry. Đừng chỉ kiểm tra **image** của job rồi kết luận service đã được tải thành công.

## 3. Kiểm tra service có khởi động đúng hay không

Một service container có thể được tạo thành công nhưng tiến trình ứng dụng bên trong thoát ngay, lắng nghe sai địa chỉ hoặc không mở cổng dự kiến. Hãy đối chiếu log của Runner với cấu hình service:

- Xác nhận đúng image và tag; đọc thông báo pull, create và start trong job trace.
- Kiểm tra **entrypoint** và **command** nếu đã ghi đè. Tiến trình chính của service cần tiếp tục chạy ở foreground. Một lệnh khởi tạo kết thúc ngay có thể làm container dừng.
- Kiểm tra các biến môi trường bắt buộc. Ví dụ, image cơ sở dữ liệu có thể yêu cầu mật khẩu, tên database hoặc cấu hình khởi tạo hợp lệ.
- Kiểm tra log lỗi ứng dụng: cấu hình sai, quyền truy cập thư mục, dữ liệu khởi tạo lỗi, cổng đã được dùng hoặc thiếu tài nguyên.
- Kiểm tra CPU, RAM, dung lượng đĩa và giới hạn của Runner. Service có thể bị hệ điều hành dừng hoặc khởi động quá chậm khi Runner quá tải.
- Xác nhận ứng dụng lắng nghe trên giao diện mạng và cổng mà job có thể truy cập. Một tiến trình chỉ bind vào loopback bên trong service sẽ không nhận kết nối từ container job qua mạng Docker.

Thông báo service chưa khởi động đúng của Runner là tín hiệu để điều tra, không phải kết luận rằng ứng dụng chắc chắn đã chết. Runner có thể không nhận diện được cổng cần kiểm tra hoặc chỉ kiểm tra khả năng mở kết nối TCP. Cổng TCP mở cũng chưa chứng minh ứng dụng đã hoàn tất khởi tạo hoặc chấp nhận truy vấn hợp lệ.

Nếu Runner không nhận diện đúng cổng service, kiểm tra cổng được image công bố và cấu hình health check theo tài liệu của phiên bản GitLab Runner đang dùng. Một số cấu hình Runner hỗ trợ biến **HEALTHCHECK_TCP_PORT** để chỉ định cổng TCP cần chờ; chỉ thêm biến này khi phiên bản Runner và executor của dự án hỗ trợ. Health check TCP không thay thế kiểm tra readiness ở tầng ứng dụng.

## 4. Chẩn đoán DNS và kết nối mạng

Khi script báo không phân giải được hostname, kiểm tra DNS trước khi thay đổi cổng hoặc mật khẩu:

1. Xác nhận service có **alias** và job dùng đúng chính tả của alias đó. Ví dụ, service khai báo **alias: db** thì cấu hình ứng dụng phải dùng host **db**.
2. Chạy lệnh phân giải tên ngay trong container job. **getent hosts db** hữu ích trên nhiều image Linux; nếu image có **nslookup**, có thể dùng **nslookup db**.
3. Nếu tên phân giải được, kiểm tra cổng TCP bằng **nc -vz db 5432** khi image có **netcat**. Nếu công cụ này không có, dùng client của chính dịch vụ hoặc thêm công cụ chẩn đoán phù hợp vào image.
4. Kiểm tra cấu hình executor và mạng do Runner tạo. Xác minh job và service thực sự cùng mạng, không bị cấu hình mạng tùy chỉnh hoặc chính sách mạng chặn kết nối.
5. Chỉ kiểm tra DNS bên ngoài như một nhánh riêng khi ứng dụng cần gọi hostname ngoài pipeline. DNS của registry, DNS của service nội bộ và DNS của một API bên ngoài có thể đi qua các đường mạng khác nhau.

Các dấu hiệu giúp phân biệt lỗi:

| Dấu hiệu | Diễn giải thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| **could not resolve host** | DNS không trả về địa chỉ cho hostname | Alias, DNS của executor và hostname thực tế |
| **connection refused** | Đã tới được địa chỉ nhưng không có tiến trình nhận ở cổng đó, hoặc kết nối bị từ chối | Service process, bind address, cổng và thời điểm kết nối |
| **connection timed out** | Không nhận được phản hồi trong thời gian chờ | Mạng, firewall, tài nguyên, service treo hoặc sai địa chỉ |
| **authentication failed** | Đã tới được ứng dụng nhưng thông tin xác thực không hợp lệ | User, password, database và cách truyền biến |
| **no route to host** | Không có đường mạng phù hợp hoặc bị chặn ở tầng mạng | Network của Runner, route và chính sách firewall |

Không dùng **ping** làm phép thử duy nhất. ICMP có thể bị chặn dù kết nối TCP của ứng dụng vẫn hoạt động. Một lần **getent hosts** thành công cũng chỉ xác nhận DNS trả về địa chỉ; nó không xác nhận cổng service đang mở.

## 5. Chờ service sẵn sàng ở tầng ứng dụng

Service container chạy không đồng nghĩa ứng dụng bên trong đã sẵn sàng. Cơ sở dữ liệu có thể cần thời gian khôi phục dữ liệu, chạy migration hoặc tạo database; Redis có thể đang nạp dữ liệu; API có thể cần hoàn tất bước khởi tạo.

Nên dùng phép kiểm tra đặc thù của ứng dụng và thời gian chờ có giới hạn:

- PostgreSQL: **pg_isready** kiểm tra trạng thái nhận kết nối; sau đó chạy một truy vấn nhỏ để xác nhận thông tin đăng nhập và database.
- Redis: dùng **redis-cli -h db ping** khi service có alias **db**, rồi xác nhận phản hồi mong đợi.
- HTTP service: gọi endpoint health/readiness bằng **curl** và kiểm tra mã phản hồi cùng nội dung cần thiết.
- Dịch vụ TCP tùy chỉnh: thử kết nối cổng, sau đó gửi một yêu cầu hợp lệ theo giao thức ứng dụng.

Ví dụ job kiểm tra PostgreSQL. Mật khẩu tĩnh dưới đây chỉ dành cho pipeline minh họa dùng cơ sở dữ liệu dùng một lần; dự án thực tế nên lấy giá trị từ CI/CD variable phù hợp:

~~~yaml
test:database:
  image: postgres:16
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: app
    POSTGRES_PASSWORD: "test-password"
    PGPASSWORD: "test-password"
    DB_HOST: db
    DB_PORT: "5432"
  script:
    - |
      attempt=1
      max_attempts=30
      until pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB"; do
        if [ "$attempt" -ge "$max_attempts" ]; then
          echo "PostgreSQL chưa sẵn sàng sau $max_attempts lần thử" >&2
          exit 1
        fi
        attempt=$((attempt + 1))
        sleep 2
      done
    - psql -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -c "SELECT 1"
~~~

Job image **postgres:16** có sẵn **pg_isready** và **psql**. Vòng lặp cho service tối đa khoảng một phút để sẵn sàng; nếu hết thời gian, job kết thúc với lỗi rõ ràng thay vì treo vô hạn. Truy vấn cuối kiểm tra đường kết nối và xác thực thực tế. Nếu dùng image job khác, cần bảo đảm client tương ứng đã có trong image.

Chọn thời gian chờ theo đặc tính khởi động của dịch vụ và giới hạn thời gian job. Không đặt vòng lặp vô hạn hoặc chỉ tăng timeout để che giấu lỗi cấu hình. Nếu service thường xuyên cần gần hết thời gian chờ, hãy xem log, tải Runner và thời gian khởi tạo để tìm nguyên nhân.

## 6. Bảng xử lý nhanh theo thông báo lỗi

| Thông báo hoặc hiện tượng | Nguyên nhân có khả năng | Cách xử lý |
| --- | --- | --- |
| **pull access denied** hoặc **unauthorized** | Registry riêng tư, sai quyền hoặc sai hostname trong auth config | Kiểm tra **DOCKER_AUTH_CONFIG**, quyền của Runner và đường dẫn image |
| **manifest unknown** | Sai tên image hoặc tag không tồn tại | Xác nhận tag trong registry và cập nhật cấu hình |
| **exec format error** | Image không tương thích kiến trúc hoặc binary bên trong sai nền tảng | Dùng image đúng nền tảng hoặc manifest đa kiến trúc |
| Không tìm thấy **sh** hoặc **bash** | Job image không có shell mà Runner cần | Chọn image có shell hoặc image build phù hợp |
| **Service ... probably didn't start properly** | Service thoát, mở sai cổng, khởi động chậm hoặc Runner không nhận diện cổng | Kiểm tra log service, command, biến môi trường, cổng và health check |
| **could not resolve host db** | Alias sai hoặc DNS/mạng của executor có vấn đề | Khai báo alias tường minh và kiểm tra DNS trong job |
| **connection refused** | Ứng dụng chưa listen, sai cổng hoặc chỉ bind loopback | Kiểm tra process, bind address, cổng và readiness |
| **connection timed out** | Mạng bị chặn, service quá tải hoặc không phản hồi | Kiểm tra network, firewall, tài nguyên và log |
| **authentication failed** | Sai user/password hoặc biến chưa được truyền đúng | Kiểm tra biến CI/CD và cấu hình khởi tạo service |

## 7. Bật log chẩn đoán có kiểm soát

Khi log mặc định chưa đủ, có thể bật **CI_DEBUG_SERVICES** để đưa log của service vào job trace nếu phiên bản GitLab Runner hỗ trợ. Chỉ bật trong một lần chạy chẩn đoán có kiểm soát, giới hạn người xem log và tắt ngay sau khi điều tra.

Log service có thể chứa biến môi trường, chuỗi kết nối, dữ liệu kiểm thử hoặc thông tin nhạy cảm mà ứng dụng ghi ra stdout/stderr. Cơ chế che biến của GitLab không bảo đảm mọi cách biểu diễn hoặc mọi dòng log đều được che. Không bật debug services trên pipeline công khai hoặc job xử lý dữ liệu nhạy cảm nếu chưa đánh giá nguy cơ lộ thông tin.

Khi thu thập log, ghi lại:

- Job ID, Runner/executor và thời điểm lỗi.
- Image cùng tag hoặc digest của job và từng service.
- Alias, cổng, lệnh khởi động và các biến cấu hình không nhạy cảm.
- Dòng lỗi đầu tiên của service và thời điểm service bắt đầu lắng nghe.
- Kết quả kiểm tra DNS, TCP và readiness từ bên trong job.

Không đưa token, mật khẩu hoặc nội dung bí mật vào báo cáo lỗi. Nếu cần chia sẻ log, loại bỏ dữ liệu nhạy cảm trước khi gửi.

## 8. Quy trình khắc phục và phòng ngừa

Khi xử lý một pipeline lỗi, thực hiện theo thứ tự sau để thu hẹp nguyên nhân:

1. Xác định lỗi xảy ra ở bước tải image, khởi chạy container, phân giải DNS, mở kết nối TCP hay kiểm tra ứng dụng.
2. Đối chiếu image và quyền truy cập registry từ chính Runner thực thi job.
3. Kiểm tra log service, tiến trình chính, biến môi trường, cổng lắng nghe và tài nguyên.
4. Xác nhận alias mà job sử dụng khớp với cấu hình **services**; kiểm tra DNS và TCP từ bên trong job.
5. Thêm readiness check đặc thù, có số lần thử và thời gian chờ tối đa.
6. Chạy lại pipeline trên cùng loại Runner để xác nhận nguyên nhân đã được xử lý.

Để giảm lỗi lặp lại, nên pin image vào tag phiên bản ổn định hoặc digest đã kiểm chứng; khai báo alias rõ ràng; lưu thông tin xác thực trong CI/CD variables hoặc cấu hình Runner; dùng image job có shell và công cụ cần thiết; và duy trì readiness check gần với cách ứng dụng thật sử dụng service. Khi thay đổi Runner, executor, image hoặc phiên bản dịch vụ, hãy kiểm tra lại mô hình mạng và thời gian khởi động.

Một lần kiểm tra cổng thành công chỉ chứng minh có thể thiết lập kết nối TCP. Một lần phân giải DNS thành công chỉ chứng minh hostname được phân giải. Chỉ phép kiểm tra ở tầng ứng dụng, chẳng hạn truy vấn database hoặc gọi endpoint readiness, mới xác nhận dịch vụ đã sẵn sàng cho bước tiếp theo của pipeline.
