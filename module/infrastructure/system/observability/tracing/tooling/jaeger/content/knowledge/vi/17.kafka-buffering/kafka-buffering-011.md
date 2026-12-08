# Bảo vệ quyền produce, consume và truy cập consumer group

Khi dùng Kafka làm tầng đệm giữa OpenTelemetry Collector và Jaeger storage, broker trở thành nơi lưu các record trace trong thời gian chờ consumer xử lý. Vì payload có thể chứa service name, URL, SQL attributes, exception và dữ liệu nghiệp vụ, quyền truy cập Kafka cần được giới hạn theo đúng vai trò. Producer chỉ cần ghi vào topic trace được chỉ định; consumer chỉ cần đọc topic đó và tham gia consumer group của mình. Quyền quản trị topic, broker và cluster phải thuộc một danh tính vận hành riêng.

Kafka ACL (Access Control List) kiểm soát principal nào được thực hiện operation nào trên resource nào. Resource quan trọng trong luồng này là **Topic** và **Group**. Cấu hình đúng giúp giới hạn Collector ingest, Jaeger storage-writer và nhóm quản trị theo nguyên tắc least privilege, đồng thời tránh cấp quyền `All` hoặc quyền cluster rộng cho tiến trình telemetry.

## 1. Xác định các principal và vai trò

Một triển khai tối thiểu nên dùng danh tính Kafka riêng cho producer, consumer và quản trị. Không dùng chung một username/password cho mọi Collector và công cụ vận hành.

| Principal | Thành phần sử dụng | Nhiệm vụ | Quyền Kafka cần thiết |
|---|---|---|---|
| `User:otel-ingest` | Collector ingest / Kafka exporter | Ghi OTLP trace vào topic `otel-traces` | `WRITE` và `DESCRIBE` trên topic |
| `User:jaeger-writer` | Collector storage-writer / Kafka receiver | Đọc topic và tham gia group `jaeger-storage-writers` | `READ`, `DESCRIBE` trên topic và `READ` trên group |
| `User:kafka-admin` | Nhóm vận hành Kafka | Tạo topic, cấu hình broker, quản lý ACL và xử lý sự cố | Quyền quản trị được cấp riêng theo quy trình vận hành |

`User:...` là dạng principal thường gặp với SASL/SCRAM. Nếu dùng mTLS, principal có thể được tạo từ subject của certificate, chẳng hạn `User:CN=otel-ingest`; chuỗi chính xác phụ thuộc principal builder và cấu hình mapping của broker. Hãy xác minh principal thực tế từ broker logs hoặc công cụ quản trị trước khi tạo ACL.

Tách principal theo môi trường như development, staging và production. Nếu nhiều hệ thống cùng dùng một Kafka cluster, mỗi producer/consumer nên có identity riêng và chỉ được truy cập topic/group của môi trường tương ứng.

## 2. Phân biệt Topic ACL và Group ACL

Producer và consumer cần quyền trên hai loại resource khác nhau:

- **Topic ACL:** kiểm soát thao tác với dữ liệu trong topic. Producer cần `WRITE` để gửi record và thường cần `DESCRIBE` để lấy metadata của topic/partition. Consumer cần `READ` để lấy record và `DESCRIBE` để đọc metadata.
- **Group ACL:** kiểm soát việc tham gia và quản lý offset trong consumer group. Consumer cần `READ` trên group ID mà cấu hình `group_id` sử dụng.

Ví dụ, consumer có `READ` trên topic nhưng không có `READ` trên group có thể xác thực và thấy topic nhưng thất bại khi join group hoặc commit offset. Ngược lại, quyền `READ` trên group không cấp quyền đọc record nếu thiếu quyền `READ` trên topic.

| Resource | Principal | Operation | Mục đích |
|---|---|---|---|
| Topic `otel-traces` | `otel-ingest` | `WRITE`, `DESCRIBE` | Gửi trace và đọc metadata topic |
| Topic `otel-traces` | `jaeger-writer` | `READ`, `DESCRIBE` | Đọc record và metadata topic |
| Group `jaeger-storage-writers` | `jaeger-writer` | `READ` | Join group và quản lý offset theo cơ chế consumer |

Kafka ACL cho topic không thay thế quyền truy cập Jaeger storage. Consumer ghi vào Elasticsearch/OpenSearch hoặc backend khác còn cần credential riêng cho storage; Jaeger Query cũng có quyền đọc storage riêng.

## 3. Bật authorizer và xác thực principal

Kafka phải được cấu hình authentication và authorization. Authentication xác định client là ai; authorization dùng ACL để quyết định client được làm gì.

Với Kafka chạy KRaft và dùng StandardAuthorizer, cấu hình broker có thể gồm:

```properties
authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer
allow.everyone.if.no.acl.found=false
super.users=User:kafka-admin
```

Đây là ví dụ cho KRaft. Kafka dùng ZooKeeper ở các phiên bản/cấu hình cũ có thể sử dụng authorizer khác; hãy theo tài liệu đúng phiên bản broker. Giữ một danh tính quản trị trong `super.users` hoặc cơ chế bootstrap admin tương đương để tránh tự khóa quyền quản trị khi bật ACL. Không đưa `otel-ingest` hoặc `jaeger-writer` vào danh sách superuser.

`allow.everyone.if.no.acl.found=false` thể hiện chính sách từ chối khi resource chưa có ACL cho phép. Cần kiểm tra giá trị hiệu lực và hành vi mặc định của phiên bản Kafka đang chạy. Khi bật authorizer trên cluster hiện hữu, chuẩn bị ACL quản trị và ACL ứng dụng trước hoặc thực hiện theo quy trình rollout có kiểm soát; nếu cấu hình sai, producer/consumer có thể bị từ chối ngay lập tức.

### Authentication bằng SASL/SCRAM

SCRAM xác thực username/password đã đăng ký trong Kafka. Trong production, kết hợp SASL với TLS (`SASL_SSL`) để mã hóa cả thông tin xác thực lẫn dữ liệu trên đường truyền. Không gửi password qua listener plaintext.

Một file client properties dùng riêng cho công cụ quản trị có thể có dạng:

```properties
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="kafka-admin" password="<admin-secret>";
ssl.truststore.location=/etc/kafka/client.truststore.jks
ssl.truststore.password=<truststore-secret>
```

File này chỉ là ví dụ cho Kafka CLI. Thay secret bằng nguồn được quản lý an toàn; không commit file có credential vào repository hoặc image. Collector có cấu hình auth riêng theo phiên bản Kafka exporter/receiver đang dùng.

### Authentication bằng mTLS

Với mTLS, broker xác minh client certificate và có thể ánh xạ subject DN thành Kafka principal. Cần:

- CA tin cậy được cấu hình ở broker và client.
- Certificate có thời hạn, SAN/subject và mục đích sử dụng phù hợp.
- Principal mapping ổn định, tránh tạo ACL phụ thuộc một chuỗi DN dễ thay đổi ngoài dự kiến.
- Quy trình cấp mới, rotate và thu hồi certificate.

mTLS không tự cấp quyền topic/group. Sau khi client được xác thực, Kafka vẫn áp dụng ACL theo principal mà broker đã tạo.

## 4. Tạo topic trước và không cấp quyền Create cho ứng dụng

Topic trace nên được tạo bởi quy trình provisioning của Kafka admin. Ví dụ:

```bash
kafka-topics.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --create \
  --topic otel-traces \
  --partitions 12 \
  --replication-factor 3 \
  --config min.insync.replicas=2
```

Số partition, replication factor và `min.insync.replicas` cần dựa trên throughput, số broker, độ bền và thời gian buffer mong muốn. Đây chỉ là ví dụ minh họa, không phải thông số mặc định cho mọi cluster.

Tạo topic trước giúp producer không cần quyền `CREATE` trên cluster hoặc topic. Có thể tắt auto topic creation theo chính sách broker để tránh typo trong tên topic tạo ra resource ngoài dự kiến. Ứng dụng chỉ nên được cấp `WRITE` trên topic đã được phê duyệt.

## 5. Cấp ACL cho OTLP producer

Collector ingest dùng Kafka exporter để ghi record vào `otel-traces`. Cấp `WRITE` và `DESCRIBE` trên đúng topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:otel-ingest' \
  --operation Write \
  --operation Describe \
  --topic otel-traces \
  --resource-pattern-type literal
```

Quyền này cho phép producer ghi vào topic và đọc metadata cần thiết. Nó không cho phép consumer đọc record, xóa topic, tạo topic khác hoặc quản trị broker.

Nếu producer sử dụng idempotence và broker yêu cầu ACL `IDEMPOTENT_WRITE` trên resource Cluster, chỉ cấp quyền đó khi đã xác minh client/broker thực sự cần. Ví dụ:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:otel-ingest' \
  --operation IdempotentWrite \
  --cluster
```

Không cấp `CREATE`, `ALTER`, `DELETE`, `CLUSTER_ACTION` hoặc `ALL` cho producer chỉ để xử lý lỗi gửi record. Nếu có lỗi authorization, đọc operation/resource cụ thể trong broker log rồi bổ sung quyền tối thiểu cần thiết.

## 6. Cấp ACL cho Jaeger storage-writer consumer

Storage-writer đọc topic `otel-traces` bằng consumer group cố định `jaeger-storage-writers`. Cấp quyền đọc và mô tả topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:jaeger-writer' \
  --operation Read \
  --operation Describe \
  --topic otel-traces \
  --resource-pattern-type literal
```

Sau đó cấp `READ` trên đúng consumer group:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --add \
  --allow-principal 'User:jaeger-writer' \
  --operation Read \
  --group jaeger-storage-writers \
  --resource-pattern-type literal
```

Group ID trong ACL phải khớp với `group_id` trong Kafka receiver. Nếu thay đổi group ID trong cấu hình, cần review và cấp ACL mới trước khi rollout. Không dùng wildcard group nếu consumer chỉ cần một group.

Consumer không cần `WRITE` trên topic trace nếu chỉ đọc; cũng không cần quyền admin để commit offset. Kafka quản lý offset theo consumer group. Quyền `READ` trên group là quyền liên quan đến việc tham gia group và thao tác offset theo giao thức consumer.

## 7. Bảng quyền tối thiểu cho luồng Jaeger

Ma trận tham khảo cho một topic và một consumer group:

| Principal | Topic `otel-traces` | Group `jaeger-storage-writers` | Cluster |
|---|---|---|---|
| `otel-ingest` | `WRITE`, `DESCRIBE` | Không cấp | Chỉ thêm `IDEMPOTENT_WRITE` nếu client/broker yêu cầu |
| `jaeger-writer` | `READ`, `DESCRIBE` | `READ` | Không cấp quyền quản trị |
| `kafka-admin` | Theo nhiệm vụ quản trị | Theo nhiệm vụ quản trị | Quyền quản trị theo quy trình riêng |

Không cấp `READ` cho producer chỉ để “cho chắc”; không cấp `WRITE` cho consumer nếu nó không phát message. Không cấp quyền trên toàn bộ topic bằng prefix/wildcard khi chỉ có một topic được dùng. Nếu triển khai nhiều môi trường, tách topic/group và principal theo môi trường để giảm phạm vi ảnh hưởng.

## 8. Cấu hình Collector exporter/receiver với secret

Kafka exporter và receiver của OpenTelemetry Collector Contrib hỗ trợ cấu hình broker, topic, encoding và auth. Cấu trúc chính xác có thể khác theo phiên bản component; cần dùng schema của phiên bản đã pin. Ví dụ minh họa với SASL/SCRAM và TLS:

```yaml
exporters:
  kafka:
    brokers: [kafka-0:9093, kafka-1:9093, kafka-2:9093]
    topic: otel-traces
    encoding: otlp_proto
    auth:
      sasl:
        mechanism: SCRAM-SHA-512
        username: ${env:KAFKA_USERNAME}
        password: ${env:KAFKA_PASSWORD}
      tls:
        ca_file: /etc/otel/kafka/ca.crt

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [kafka]
```

Với storage-writer, cấu hình Kafka receiver dùng cùng broker, topic và encoding, nhưng username/password là identity `jaeger-writer`:

```yaml
receivers:
  kafka:
    brokers: [kafka-0:9093, kafka-1:9093, kafka-2:9093]
    topic: otel-traces
    group_id: jaeger-storage-writers
    encoding: otlp_proto
    auth:
      sasl:
        mechanism: SCRAM-SHA-512
        username: ${env:KAFKA_USERNAME}
        password: ${env:KAFKA_PASSWORD}
      tls:
        ca_file: /etc/otel/kafka/ca.crt
```

Collector ingest và storage-writer nên nhận secret khác nhau từ môi trường. Không dùng chung một biến chứa credential admin. Với Kubernetes, dùng Secret hoặc external secret manager để inject credential và mount CA certificate read-only. Tránh ghi password trực tiếp trong ConfigMap, YAML committed hoặc command line có thể xuất hiện trong process list.

Nếu phiên bản exporter/receiver dùng tên field auth hoặc cách khai báo TLS khác, hãy tuân theo schema component đó. Một file YAML có cấu trúc hợp lệ về cú pháp chưa chắc đúng schema của binary đang chạy.

## 9. Tách quyền Kafka với quyền Jaeger storage

Sau khi consumer đọc message từ Kafka, nó cần ghi span vào Jaeger storage. Đây là một ranh giới bảo mật độc lập:

- Kafka credential của `jaeger-writer` chỉ cho phép đọc topic và tham gia consumer group.
- Credential Elasticsearch/OpenSearch/Cassandra hoặc backend tương ứng chỉ cấp quyền ghi cần thiết cho storage exporter.
- Jaeger Query dùng danh tính đọc storage, không nên dùng credential admin.
- UI và API Jaeger cần được bảo vệ bằng cơ chế xác thực/ủy quyền phù hợp với môi trường.

Không tái sử dụng Kafka password làm storage password. Nếu storage-writer bị xâm nhập, việc tách credential giúp giới hạn khả năng di chuyển ngang sang broker, storage hoặc cluster admin.

## 10. Kiểm tra ACL sau khi cấp quyền

Dùng principal quản trị để liệt kê ACL trên topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --list \
  --topic otel-traces
```

Kiểm tra group:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --list \
  --group jaeger-storage-writers
```

Xác nhận ACL hiển thị đúng principal, operation và resource pattern. Với resource literal, `otel-traces` chỉ áp dụng cho topic có tên đó; tránh cấp prefix `otel-` nếu không có nhu cầu truy cập nhiều topic.

Sau đó thử kết nối bằng chính credential ứng dụng:

1. Producer thử gửi record vào topic được cấp quyền.
2. Producer thử đọc topic hoặc ghi sang topic khác để xác nhận bị từ chối.
3. Consumer thử đọc topic và join group đã cấp quyền.
4. Consumer thử đọc topic khác hoặc join group khác để xác nhận bị từ chối.
5. Kiểm tra broker log và consumer/producer logs để xác nhận không còn `TopicAuthorizationException` hoặc `GroupAuthorizationException` ngoài dự kiến.

Không chạy phép thử ghi topic khác trên production nếu topic đó có thể nhận dữ liệu thật; dùng topic thử nghiệm do admin tạo trước.

## 11. Thu hồi hoặc thay đổi quyền

Khi một Collector bị retire hoặc credential bị lộ, thu hồi ACL của principal tương ứng. Ví dụ xóa quyền producer trên topic:

```bash
kafka-acls.sh \
  --bootstrap-server kafka-0:9093 \
  --command-config admin.properties \
  --remove \
  --allow-principal 'User:otel-ingest' \
  --operation Write \
  --operation Describe \
  --topic otel-traces \
  --resource-pattern-type literal
```

Thao tác thu hồi phải khớp resource pattern và operation đã cấp. Nếu cần loại bỏ toàn bộ ACL của principal, kiểm tra danh sách trước và review ảnh hưởng đến các workload khác. Không xóa ACL rộng bằng wildcard trong khi chưa xác định các principal đang phụ thuộc.

Quy trình rotate credential:

1. Tạo credential/certificate mới cho principal ứng dụng.
2. Cập nhật secret ở môi trường triển khai và xác minh kết nối bằng client mới.
3. Rollout Collector ingest hoặc storage-writer theo từng nhóm.
4. Theo dõi produce/consume, consumer lag và lỗi authorization.
5. Thu hồi credential cũ sau khi không còn client sử dụng.
6. Kiểm tra lại ACL và audit log.

Với SCRAM, việc đổi password có thể ảnh hưởng ngay đến client cũ; nên có kế hoạch overlap bằng principal mới nếu cần rollout không gián đoạn. Với mTLS, phát hành certificate mới, chuyển client và thu hồi certificate cũ theo quy trình CA.

## 12. Các lỗi authorization thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Producer báo `TopicAuthorizationException` | Thiếu `WRITE` hoặc ghi sai topic | Kiểm tra principal thực tế, ACL topic và tên topic trong exporter |
| Producer đọc metadata bị từ chối | Thiếu `DESCRIBE` trên topic | Cấp `DESCRIBE` đúng topic nếu client cần |
| Consumer báo `TopicAuthorizationException` | Thiếu `READ` hoặc `DESCRIBE` trên topic | Kiểm tra ACL topic và consumer config |
| Consumer báo `GroupAuthorizationException` | Thiếu `READ` trên group hoặc `group_id` khác ACL | So khớp `group_id` và group resource pattern |
| Client xác thực thành công nhưng vẫn bị từ chối | Authentication hợp lệ nhưng ACL không cho phép operation | Đọc operation/resource trong broker log; phân biệt authn và authz |
| ACL có vẻ đúng nhưng vẫn bị từ chối | Principal mapping khác với chuỗi ACL, có deny ACL hoặc listener dùng cơ chế auth khác | Kiểm tra principal broker ghi nhận, deny rules và listener config |
| Một môi trường chạy, môi trường khác lỗi | Secret, principal, topic hoặc group ID khác nhau | So sánh cấu hình và ACL theo môi trường, không sao chép quyền wildcard |
| Consumer đọc được nhưng không ghi được trace | Kafka ACL đúng nhưng storage credential/exporter lỗi | Kiểm tra Jaeger storage exporter và quyền backend riêng |

Khi debug, kiểm tra đúng danh tính Kafka mà broker nhận được. Username trong file cấu hình không nhất thiết là chuỗi principal được authorizer so khớp, nhất là khi dùng mTLS hoặc principal builder tùy chỉnh.

## 13. Bài thực hành: cấp quyền tối thiểu cho producer và consumer

Thực hiện trong Kafka lab hoặc staging riêng:

1. Tạo topic `otel-traces` bằng principal quản trị.
2. Tạo SCRAM identities `otel-ingest` và `jaeger-writer`, hoặc cấp certificate riêng nếu dùng mTLS.
3. Bật authorizer và xác nhận principal mapping.
4. Cấp `WRITE`/`DESCRIBE` trên topic cho `otel-ingest`.
5. Cấp `READ`/`DESCRIBE` trên topic và `READ` trên group `jaeger-storage-writers` cho `jaeger-writer`.
6. Dùng Kafka CLI hoặc Collector exporter để gửi record bằng credential producer.
7. Dùng Kafka CLI/receiver với credential consumer để đọc topic bằng đúng group ID.
8. Thử producer ghi sang topic khác và consumer join group khác; xác nhận broker từ chối.
9. Chạy pipeline OTLP → Kafka → Jaeger storage và tìm trace trong Jaeger UI.
10. Liệt kê lại ACL, kiểm tra broker logs và thu hồi quyền thử nghiệm sau khi hoàn tất.

Kết quả đạt yêu cầu khi producer chỉ ghi được topic được chỉ định, consumer chỉ đọc topic và group được cấp, cả hai dùng TLS/authentication hợp lệ, và trace đi hết pipeline đến Jaeger storage. Bài thực hành cần ghi lại principal thực tế, ACL resource pattern và các phép thử bị từ chối.

## 14. Checklist bảo vệ Kafka cho Jaeger

- [ ] Kafka bật authentication và authorizer; không để listener production cho client ẩn danh.
- [ ] Producer, consumer và admin dùng principal riêng.
- [ ] Producer chỉ có `WRITE`/`DESCRIBE` trên topic trace cần thiết.
- [ ] Consumer chỉ có `READ`/`DESCRIBE` trên topic và `READ` trên consumer group cụ thể.
- [ ] Topic được tạo trước bởi quy trình admin; ứng dụng không cần `CREATE`.
- [ ] Không cấp `ALL`, wildcard principal hoặc quyền cluster rộng cho Collector.
- [ ] Idempotent producer permission chỉ được cấp khi client/broker thực sự yêu cầu.
- [ ] Principal mapping được xác minh với broker, nhất là khi dùng mTLS.
- [ ] TLS/SASL hoặc mTLS được cấu hình; credential và CA được quản lý an toàn.
- [ ] Kafka ACL được tách biệt với quyền Jaeger storage và quyền Kubernetes RBAC.
- [ ] Có quy trình kiểm tra, thu hồi ACL và rotate credential/certificate.
- [ ] Broker logs và audit trail đủ để điều tra authorization failures.
- [ ] Đã kiểm tra cả thao tác được phép và thao tác phải bị từ chối.

Bảo vệ produce, consume và consumer group bằng Kafka ACL giúp giới hạn chính xác đường đi của trace giữa Collector và Jaeger storage. Producer chỉ cần ghi topic, consumer chỉ cần đọc topic và group ID cụ thể, còn quyền tạo topic và quản trị cluster thuộc nhóm vận hành. Kết hợp principal riêng, TLS/SASL, secret rotation và kiểm thử quyền bị từ chối sẽ giảm nguy cơ một Collector bị xâm nhập có thể đọc, ghi hoặc quản trị toàn bộ Kafka cluster.

## Tài liệu tham khảo

- [Apache Kafka - Authorization and ACLs](https://kafka.apache.org/documentation/#security_authz)
- [Apache Kafka - SASL/SCRAM authentication](https://kafka.apache.org/documentation/#security_sasl_scram)
- [Apache Kafka - SSL encryption and authentication](https://kafka.apache.org/documentation/#security_ssl)
- [OpenTelemetry Collector Contrib - Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Collector Contrib - Kafka Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/kafkareceiver)
