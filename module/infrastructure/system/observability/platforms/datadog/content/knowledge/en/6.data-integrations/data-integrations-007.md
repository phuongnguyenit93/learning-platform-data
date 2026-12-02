# Tích hợp MySQL, PostgreSQL, Redis, Kafka và NGINX

MySQL, PostgreSQL, Redis, Kafka và NGINX nằm ở những vị trí khác nhau trong hệ thống, nên không thể quan sát tất cả bằng một cấu hình kết nối chung. Cơ sở dữ liệu cung cấp trạng thái qua tài khoản truy vấn giám sát, Redis có cơ chế lệnh và quyền riêng, Kafka broker thường được thu qua JMX, còn NGINX có endpoint trạng thái.

Bài học tập trung vào cách chọn nguồn dữ liệu, chuẩn bị quyền và cấu hình Agent integration cơ bản cho năm công nghệ. Sau đó, bạn kiểm chứng dữ liệu mới và hiểu giới hạn: metrics của dịch vụ phụ thuộc không tự thay thế logs hoặc APM của ứng dụng sử dụng dịch vụ đó.

## 1. Bản đồ kết nối

| Công nghệ | Tên check | Nguồn cần chuẩn bị | Câu hỏi vận hành tiêu biểu |
|---|---|---|---|
| MySQL | mysql | Kết nối và tài khoản giám sát MySQL | Kết nối, tải và trạng thái cơ sở dữ liệu ra sao? |
| PostgreSQL | postgres | Kết nối, tài khoản và quyền thống kê | Kết nối, hoạt động database và chờ đợi có bất thường không? |
| Redis | redisdb | Kết nối cùng quyền Redis phù hợp | Bộ nhớ, clients hoặc eviction có thay đổi không? |
| Kafka broker | kafka | JMX và điều kiện chạy JMXFetch | Broker, throughput và replication có vấn đề gì? |
| NGINX | nginx | Endpoint trạng thái phù hợp bản NGINX | Kết nối và lưu lượng qua proxy ra sao? |

Tên check là thông tin dùng trong cấu hình và chẩn đoán. Tên sản phẩm trên giao diện không phải lúc nào cũng giống chuỗi này, như Redis dùng redisdb và PostgreSQL dùng postgres.

Các ví dụ sau dành cho Agent trên host. Trong container hoặc Kubernetes, cần chuyển cấu hình sang phương thức được hỗ trợ như Autodiscovery và thay địa chỉ theo mạng thực tế.

## 2. Quy trình chung trước khi sửa cấu hình

Với mỗi nguồn, ghi rõ:

1. Endpoint hoặc địa chỉ từ nơi Agent chạy.
2. Tài nguyên là primary, replica, broker hay proxy nào.
3. Tài khoản và quyền dùng để quan sát.
4. Cách lấy bí mật.
5. Phiên bản nguồn và integration được hỗ trợ.
6. Tag môi trường và định danh nguồn.
7. Một metric hoặc service check sẽ dùng để nghiệm thu.

Không coi localhost luôn là máy chủ dữ liệu. Nếu Agent chạy ở container khác, localhost có thể trỏ vào chính container Agent.

Các địa chỉ và mật khẩu trong bài là placeholder. Cần thay bằng giá trị được cấp qua cơ chế quản lý bí mật phù hợp; cấu hình mẫu chưa phải một bản triển khai hoàn chỉnh.

## 3. MySQL: kết nối và quyền giám sát riêng

MySQL integration thu các tín hiệu như throughput, kết nối, lỗi và trạng thái InnoDB. Standard integration khác với Database Monitoring, vốn có phạm vi phân tích truy vấn sâu hơn và yêu cầu thiết lập riêng. [MySQL Integration](https://docs.datadoghq.com/integrations/mysql/)

Chuẩn bị tài khoản giám sát theo phiên bản MySQL và tùy chọn thu đã chọn. Giới hạn nguồn được phép kết nối và cấp những quyền cần cho quan sát; không dùng root của ứng dụng như thông tin xác thực mặc định.

Ví dụ tại mysql.d/conf.yaml:

```yaml
init_config:

instances:
  - host: mysql-staging.example.internal
    port: 3306
    username: datadog
    password: "<MYSQL_MONITOR_PASSWORD>"
    tags:
      - env:staging
      - data_service:learning-mysql
      - team:learning-platform
```

Đối chiếu tên trường với mẫu của bản integration thực tế, đặc biệt khi tiếp nhận cấu hình cũ.

### Cách đọc kết quả

Xác nhận đúng instance, tài khoản kết nối và dữ liệu mới. Có thể bắt đầu bằng mysql.uptime để kiểm chứng nguồn, sau đó chọn metrics phục vụ câu hỏi về kết nối hoặc tải.

Không suy ra mọi metric bổ sung đều được thu mặc định. Những tùy chọn mở rộng có thể cần quyền và cấu hình tương ứng.

## 4. PostgreSQL: phân biệt instance và logical database

Postgres integration cung cấp metrics sức khỏe và hiệu năng. Cần tạo tài khoản giám sát với quyền đọc thống kê phù hợp phiên bản; tài liệu nêu cách chuẩn bị riêng theo phiên bản PostgreSQL. Standard integration và Database Monitoring cần được phân biệt. [Postgres Integration](https://docs.datadoghq.com/integrations/postgres/)

Ví dụ tại postgres.d/conf.yaml:

```yaml
init_config:

instances:
  - host: postgres-staging.example.internal
    port: 5432
    username: datadog
    password: "<POSTGRES_MONITOR_PASSWORD>"
    dbname: postgres
    tags:
      - env:staging
      - data_service:learning-postgres
      - team:learning-platform
```

Database dùng để kết nối phải tồn tại và tài khoản phải được phép kết nối. Thu metrics ở mức bảng hoặc relation có thể cần thiết kế thêm theo logical database.

### Cách đọc kết quả

Một metric ban đầu có thể dùng là postgresql.connections. Khi xem, cần biết số liệu được nhóm theo database hay những chiều khác.

Kết nối được tới một database không tự chứng minh mọi database khác trên cùng instance đã được bao phủ. Ghi rõ phạm vi mong đợi thay vì coi một dòng trạng thái thành công là toàn bộ.

## 5. Redis: quyền lệnh và ý nghĩa bộ nhớ

Redis integration thu những tín hiệu về hiệu năng, bộ nhớ, blocked clients, persistence và expired hoặc evicted keys. Với Redis dùng ACL, cần chọn tài khoản có quyền phù hợp cho những lệnh mà check sử dụng. [Redis Integration](https://docs.datadoghq.com/integrations/redis/)

Ví dụ tại redisdb.d/conf.yaml, cho nguồn hỗ trợ username:

```yaml
init_config:

instances:
  - host: redis-staging.example.internal
    port: 6379
    username: datadog
    password: "<REDIS_MONITOR_PASSWORD>"
    tags:
      - env:staging
      - data_service:learning-redis
      - team:learning-platform
```

Cấu hình xác thực và TLS cần được điều chỉnh theo nguồn thực tế. Không đưa cấu hình của một Redis standalone sang cluster hoặc dịch vụ được quản lý mà chưa kiểm tra điều kiện hỗ trợ.

### Cách đọc kết quả

Có thể xem redis.mem.used và redis.net.clients để kiểm chứng hai góc nhìn ban đầu.

Bộ nhớ Redis không đồng nghĩa toàn bộ bộ nhớ host. Khi điều tra áp lực bộ nhớ, cần hiểu metric đang mô tả dữ liệu, tiến trình hay tài nguyên hệ điều hành.

Một metric eviction tăng là đầu mối để xem chính sách và dung lượng, không tự chứng minh nên tăng bộ nhớ ngay.

## 6. Kafka: broker JMX và consumer lag là hai tuyến khác nhau

Kafka broker integration dùng JMXFetch để thu JMX metrics và cần điều kiện JVM phù hợp ở nơi chạy phần thu JMX. Kiểm tra nguồn Kafka, môi trường quản lý và cách cung cấp JMX trước khi chọn integration. [Kafka Broker Integration](https://docs.datadoghq.com/integrations/kafka/)

Phần cấu hình minh họa tại kafka.d/conf.yaml:

```yaml
init_config:
  is_jmx: true
  collect_default_metrics: true

instances:
  - host: kafka-broker-staging.example.internal
    port: 9999
    tags:
      - env:staging
      - data_service:learning-kafka
      - broker:broker-1
```

9999 là cổng JMX giả định của ví dụ, không phải cổng client Kafka. Cần khai báo đúng cổng, xác thực, TLS và địa chỉ được quảng bá theo thiết kế JMX thực tế.

Các trường is_jmx và collect_default_metrics thuộc mẫu cấu hình Kafka. [Kafka Configuration Example](https://github.com/DataDog/integrations-core/blob/master/kafka/datadog_checks/kafka/data/conf.yaml.example)

### Không dùng kết nối client để chứng minh JMX

Ứng dụng kết nối được broker để gửi message không chứng minh Agent truy cập được JMX. Hai tuyến có thể khác cổng, quyền và chính sách mạng.

Một kết nối TCP tới cổng ban đầu cũng chưa mô tả đầy đủ mọi bước kết nối của cơ chế giám sát. Khi lỗi, đọc thông báo JMX thay vì đổi sang cổng Kafka client.

### Consumer lag

Kafka Consumer integration lấy offsets và tính độ lệch giữa broker offset với consumer offset. Đây là tuyến riêng cần phạm vi consumer group, kết nối và quyền phù hợp. [Kafka Consumer Integration](https://docs.datadoghq.com/integrations/kafka-consumer/)

Không kết luận consumer khỏe chỉ vì broker có throughput. Producer có thể tiếp tục gửi trong khi một nhóm consumer xử lý chậm hoặc dừng.

## 7. NGINX: chuẩn bị endpoint trạng thái

NGINX integration thu kết nối và request metrics. Với NGINX Open Source, cần module stub_status; NGINX Plus có nguồn API và tập dữ liệu khác. [NGINX Integration](https://docs.datadoghq.com/integrations/nginx/)

Ví dụ cho Agent trên cùng host, trong một cấu hình NGINX được quản lý:

```nginx
server {
    listen 127.0.0.1:8081;

    location /nginx_status {
        stub_status;
    }
}
```

Đây là phần cấu hình status dành cho mô hình cục bộ; kiểm tra cấu hình và áp dụng theo quy trình NGINX của môi trường.

Ví dụ nginx.d/conf.yaml:

```yaml
init_config:

instances:
  - nginx_status_url: http://127.0.0.1:8081/nginx_status
    tags:
      - env:staging
      - data_service:learning-nginx
      - team:learning-platform
```

### Cách đọc kết quả

Có thể kiểm chứng nginx.net.connections và nginx.net.request_per_s.

Nếu Agent ở máy hoặc container khác, địa chỉ loopback và khả năng tiếp cận cần được thiết kế lại. Giới hạn endpoint cho đúng nguồn được phép, thay vì mở nó ra mọi mạng chỉ để Agent đọc được.

Một trang trả HTTP 200 nhưng chứa HTML của website chính chưa chắc là status endpoint đúng định dạng.

## 8. Đừng trộn metrics, logs và APM

```mermaid
flowchart TB
    DB[Dịch vụ phụ thuộc] --> INT[Integration metrics]
    DB --> LOG[Log nguồn khi được cấu hình]
    APP[Ứng dụng gọi phụ thuộc] --> TRACE[Instrumentation và traces]
    INT --> DD[Datadog]
    LOG --> DD
    TRACE --> DD
```

Ba tuyến trả lời những câu hỏi khác nhau:

| Tuyến | Ví dụ câu hỏi |
|---|---|
| Metrics integration | MySQL có tăng kết nối? Redis có áp lực bộ nhớ? |
| Logs nguồn | NGINX báo lỗi upstream nào? Cơ sở dữ liệu có thông báo gì? |
| Traces ứng dụng | Một request của người dùng chờ ở cuộc gọi phụ thuộc nào? |

Cấu hình metrics không tự bảo đảm logs đã được đọc. APM cần instrumentation ở ứng dụng gọi các dịch vụ tương ứng.

Với logs cơ sở dữ liệu, cần cân nhắc nội dung truy vấn và dữ liệu nhạy cảm. Không bật ghi toàn bộ nội dung mọi truy vấn chỉ vì một ví dụ cấu hình cho phép làm vậy.

## 9. Áp dụng và kiểm tra tại Agent

Sau khi chuẩn bị một integration trong phạm vi được giao:

1. Áp dụng cấu hình theo nguồn quản lý thực tế.
2. Khởi động lại hoặc cập nhật Agent theo cơ chế phù hợp.
3. Đọc status.
4. Đối chiếu instance qua configcheck.
5. Thử check có mục tiêu khi phù hợp.
6. Xác nhận dữ liệu mới tại Datadog.

Ví dụ Linux, với tài khoản Agent đã xác nhận là dd-agent:

```bash
sudo datadog-agent status
sudo -u dd-agent -- datadog-agent configcheck
sudo -u dd-agent -- datadog-agent check mysql
```

Thay mysql bằng postgres, redisdb hoặc nginx khi kiểm tra check tương ứng. Với Kafka, chú ý trạng thái JMXFetch và cách chẩn đoán của bản Agent; không mặc định mọi JMX integration có cùng cách thực thi với check thông thường.

CLI hỗ trợ các công cụ xem trạng thái, cấu hình và chạy check; chọn lệnh theo nền tảng. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### Kiểm tra theo từng instance

Một integration có thể có nhiều nguồn. Thành công của instance thứ nhất không chứng minh instance thứ hai đã được thu.

Ghi đúng địa chỉ, vai trò và tag của từng nguồn. Không chỉ tìm tên integration rồi bỏ qua những instance báo lỗi.

## 10. Xác minh dữ liệu mới bằng truy vấn tối thiểu

Các ví dụ sau dùng tag data_service trong cấu hình bài học:

```text
avg:mysql.uptime{env:staging,data_service:learning-mysql}

avg:postgresql.connections{env:staging,data_service:learning-postgres}

avg:redis.mem.used{env:staging,data_service:learning-redis}

avg:kafka.messages_in.rate{env:staging,data_service:learning-kafka}

avg:nginx.net.connections{env:staging,data_service:learning-nginx}
```

Dùng metric có trong nguồn và cấu hình thực tế. Metric phụ thuộc tải có thể bằng 0 hợp lệ; không cần tạo tải lớn để có một đường tăng.

Với từng truy vấn:

- Chọn đúng site và organization.
- Chọn thời gian sau mốc triển khai.
- Kiểm tra tag thực tế.
- Xác nhận có điểm dữ liệu mới.
- Xem đơn vị và cách tổng hợp.
- Phân biệt nhiều instance khi cần.

Một metric có tên trong danh mục có thể là dữ liệu lịch sử. Nó chưa chứng minh bản cấu hình vừa triển khai hoạt động.

### Nguồn từ xa và host của metric

Nếu Agent thu một dịch vụ từ xa, host liên quan đến dữ liệu cần được đọc theo cơ chế của integration. Đừng suy ra một biểu đồ host sẽ luôn phản ánh máy nguồn theo cùng cách.

Tag data_service trong bài giúp nhận diện nguồn logic. Nó không thay danh tính tài nguyên, host hoặc vai trò primary/replica khi bạn cần điều tra chi tiết.

## 11. Điều tra các lỗi thường gặp

| Công nghệ | Dấu hiệu | Cần kiểm tra |
|---|---|---|
| MySQL | Kết nối được nhưng thiếu một nhóm metrics | Quyền thống kê và tùy chọn thu nhóm đó |
| PostgreSQL | Có dữ liệu instance nhưng thiếu relation | Logical database, phạm vi relation và quyền |
| Redis | Xác thực được nhưng một lệnh bị từ chối | ACL và lệnh check thực sự sử dụng |
| Kafka | Client gửi message được nhưng JMX lỗi | Cổng và cấu hình JMX, JVM, địa chỉ và quyền |
| NGINX | Endpoint trả nội dung không phân tích được | Đúng status endpoint, module và bản NGINX |
| Tất cả | Check có kết quả nhưng dashboard trống | Đường gửi, tag, thời gian, nguồn widget và quyền |
| Tất cả | Có dữ liệu trùng ngoài dự định | Nhiều collector hoặc nhiều instance cùng thu |

Không dùng tài khoản toàn quyền để che việc chưa xác định quyền còn thiếu. Lỗi xác thực, lỗi quyền, lỗi mạng và metric chưa bật là những vấn đề riêng.

## 12. Một tình huống điều tra xuyên hệ thống

Giả sử người học phản ánh đăng ký khóa học chậm.

Bằng chứng có thể được đối chiếu như sau:

1. APM xác định request chậm ở bước ghi dữ liệu.
2. Metrics PostgreSQL cho biết trạng thái kết nối và hoạt động database trong cùng khoảng.
3. Logs ứng dụng bổ sung thông báo timeout hoặc lỗi pool.
4. Metrics Redis giúp xem một thay đổi cache có liên quan không.
5. Kafka consumer lag cho biết công việc sau đăng ký có bị tồn đọng không.
6. Metrics và logs NGINX giúp đặt ảnh hưởng trong bối cảnh luồng vào.

Không cần mọi công nghệ đều là nguyên nhân. Chỉ theo những giả thuyết được dữ liệu hỗ trợ.

Nếu Kafka lag tăng nhưng bước HTTP đăng ký hoàn tất nhanh, cần phân biệt độ trễ phản hồi API với thời gian xử lý công việc bất đồng bộ. Chúng là hai kết quả vận hành khác nhau.

## 13. Quản lý quyền, phạm vi và lượng dữ liệu

### 13.1. Tài khoản giám sát riêng

Tài khoản quan sát cần được quản lý theo nguồn:

- Có chủ sở hữu.
- Chỉ truy cập từ nơi cần thiết.
- Có quyền đúng với chức năng được bật.
- Bí mật được lưu và thay theo cơ chế của tổ chức.
- Có kế hoạch thu hồi khi ngừng nguồn.

Quyền của Agent trên hệ điều hành không thay quyền phía MySQL, PostgreSQL hoặc Redis.

### 13.2. Phạm vi metrics mở rộng

Các chiều như database, bảng, topic, partition hoặc consumer group có thể tạo nhiều tổ hợp dữ liệu. Chọn theo câu hỏi vận hành và độ bao phủ cần thiết.

Không bật mọi tùy chọn chỉ vì dashboard có một ô dành cho chúng. Một tập metrics nhỏ nhưng có ý nghĩa và chủ sở hữu rõ dễ duy trì hơn một cấu hình rộng chưa ai hiểu.

### 13.3. Dịch vụ được quản lý

Nếu nguồn là dịch vụ do cloud quản lý, có thể không truy cập được đúng giao diện hoặc quyền như một bản tự vận hành. Chọn integration và hướng dẫn của mô hình hosting đó.

Ví dụ cấu hình JMX của Kafka tự vận hành không nên được mặc định áp dụng cho mọi dịch vụ Kafka được quản lý.

## 14. Bài tập thực hành

Không cần tự dựng cả năm công nghệ nếu môi trường chỉ cấp một phần. Thực hành trên các nguồn được giao, đồng thời hoàn thành bảng thiết kế cho những nguồn còn lại.

### Yêu cầu 1: Lập bảng kết nối

Với mỗi công nghệ, ghi vị trí Agent, endpoint, check, danh tính nguồn, quyền và tín hiệu dùng để nghiệm thu.

### Yêu cầu 2: Cấu hình một nguồn

Dùng mẫu phù hợp bản integration và nguồn thực. Không giữ placeholder trong bản cấu hình được triển khai.

### Yêu cầu 3: Xác minh tại collector

Ghi cấu hình được nhận, instance và trạng thái. Nếu có lỗi, phân loại lỗi trước khi sửa.

### Yêu cầu 4: Xác minh tại Datadog

Dùng truy vấn tối thiểu để tìm dữ liệu mới. Ghi khoảng thời gian, metric, tag và giới hạn kết luận.

### Yêu cầu 5: Phân biệt loại tín hiệu

Cho biết logs và APM đã được cấu hình hay chưa. Không đánh dấu chúng hoàn tất chỉ vì metrics có dữ liệu.

### Yêu cầu 6: Bàn giao

Báo cáo cần có:

```text
Công nghệ và phiên bản:
Integration hoặc check:
Nguồn và vai trò:
Vị trí collector:
Cấu hình không chứa bí mật:
Phạm vi quyền:
Bằng chứng Agent:
Tín hiệu mới trong Datadog:
Logs và APM:
Chủ sở hữu, giới hạn và công việc còn lại:
```

## 15. Tự kiểm tra kiến thức

1. Vì sao năm công nghệ cần những nguồn và quyền quan sát khác nhau?
2. Standard integration của MySQL hoặc PostgreSQL khác Database Monitoring ở phạm vi nào?
3. Kết nối một logical database có chứng minh mọi database đã được bao phủ không?
4. Redis ACL có thể làm check chỉ hoạt động một phần như thế nào?
5. Vì sao cổng client Kafka không thay thế cổng JMX?
6. Metrics broker có đủ để kết luận consumer xử lý kịp không?
7. Một trang NGINX trả HTTP 200 có nhất thiết là status endpoint đúng không?
8. Metrics integration, logs nguồn và APM trả lời những câu hỏi khác nhau ra sao?
9. Khi Agent thu nguồn từ xa, cần cẩn trọng điều gì về host và định danh nguồn?
10. Cần bằng chứng nào để nghiệm thu một integration đã nhận dữ liệu mới?

Năm integration có cách truy cập riêng nhưng cùng cần một chuỗi kiểm chứng: nguồn đúng, quyền đủ, cấu hình có hiệu lực và dữ liệu mới tại đích. Hiểu rõ ý nghĩa từng tín hiệu giúp bạn kết nối trạng thái dịch vụ phụ thuộc với hành vi ứng dụng khi điều tra thực tế.