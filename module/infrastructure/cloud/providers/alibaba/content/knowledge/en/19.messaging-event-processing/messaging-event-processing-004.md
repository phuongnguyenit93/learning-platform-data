# Endpoint riêng, xác thực và phân quyền broker trên Alibaba Cloud

## 1. Bối cảnh: broker riêng không đồng nghĩa broker an toàn

Một nền tảng học tập dùng **Spring Boot trên ECS, ACK hoặc SAE** phát sự kiện `AssignmentSubmitted` khi học viên nộp bài. Consumer xử lý chấm điểm, thông báo và analytics bất đồng bộ. Nhóm triển khai sử dụng **ApsaraMQ for RocketMQ 5.x** hoặc **ApsaraMQ for Kafka**, với event routing có thể kết nối **EventBridge** và một số hàng đợi qua **Simple Message Queue (SMQ, tên cũ MNS)**.

Giả sử broker có VPC endpoint nhưng mọi ứng dụng trong VPC đều có thể publish vào topic `grade-events`, hoặc một credential chung có quyền đọc tất cả topics. Khi một service bị xâm nhập, kẻ tấn công có thể phát sự kiện chấm điểm giả, đọc dữ liệu riêng tư, dồn thông điệp làm nghẽn consumer hay gây tăng chi phí. **Private network** giảm khả năng phơi lộ nhưng không thay **identity authentication, authorization, transport encryption, message validation và audit**.

Bài thuộc chương **Nhắn tin và xử lý sự kiện** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn thiết kế và vận hành ứng dụng Alibaba Cloud từ tài khoản/RAM, VPC/ECS/OSS/RDS đến container/serverless/event-driven workloads, với mục tiêu bảo mật, mở rộng, giám sát và quản lý chi phí.

### 1.1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **VPC/private endpoint**, public endpoint, PrivateLink, vSwitch, Security Group, IP whitelist và TLS.
2. Giải thích riêng **authentication (AuthN)**, **authorization (AuthZ)** và **encryption in transit**.
3. Phân biệt **RAM control plane** với **broker data plane ACL** ở RocketMQ 5.x/Kafka; tránh áp dụng nhầm quyền giữa các phiên bản.
4. Tạo mô hình **least privilege** cho producer/consumer theo topic, consumer group, action và nguồn mạng.
5. Chọn đúng endpoint/protocol/port: RocketMQ gRPC 5.x và Kafka PLAINTEXT/SASL_PLAINTEXT/SASL_SSL.
6. Tổ chức credential lifecycle bằng secret store, rotation, revocation và audit; không hard-code tài khoản root.
7. Kiểm chứng **denied-by-default** trong môi trường lab, bao gồm negative tests.
8. Hiểu đặc điểm RAM/signature của SMQ/MNS và các luồng EventBridge, không coi đây là broker ACL của Kafka.
9. Phân biệt lỗi network/DNS/TLS/AuthN/AuthZ/message business và có runbook điều tra.
10. Đánh giá tác động đến reliability, retries, consumer lag, chi phí PrivateLink và dữ liệu nhạy cảm.

### 1.2. Phạm vi và cách đọc các ví dụ

Trọng tâm là **ApsaraMQ for RocketMQ 5.x** và **ApsaraMQ for Kafka**. RocketMQ 4.x/ONS SDK, các phiên bản Kafka instance khác, SMQ/MNS và EventBridge được so sánh để tránh nhầm lẫn. Console, edition, region, SDK và entitlement có thể thay đổi: luôn lấy endpoint, port, ACL options và policy constraints từ **instance bạn thực sự sử dụng**. Tất cả tên topic, địa chỉ và username trong ví dụ đều là **placeholder hoặc dữ liệu giả**.

## 2. Ba lớp bảo vệ độc lập: network, identity và quyền trên resource

~~~mermaid
flowchart LR
    APP["Spring Boot Producer / Consumer<br/>ECS · ACK · SAE"] --> NET{"VPC + Routes + SG<br/>IP whitelist"}
    NET --> TLS{"TLS / certificate<br/>transport protection"}
    TLS --> AUTH{"AuthN<br/>SASL / broker user"}
    AUTH --> ACL{"AuthZ<br/>Topic · Group · Action"}
    ACL --> BROKER[("ApsaraMQ Broker")]
    RAM["RAM Role / User"] --> CONTROL["Console / OpenAPI<br/>Create topic, ACL, manage instance"]
    CONTROL --> BROKER
    SM["Secrets Manager / secure injection"] -. "Credentials, rotation" .-> APP
    MON["CloudMonitor / application logs"] -. "Metrics, audit" .-> BROKER
~~~

Các điều kiện phải được kiểm tra riêng:

| Lớp | Câu hỏi | Ví dụ chính sách | Không thay thế được |
| --- | --- | --- | --- |
| Network reachability | Client có thể mở TCP/gRPC tới broker? | VPC-only, SG, IP whitelist | User/password, ACL |
| Encryption | Payload/credentials có được bảo vệ trên đường truyền? | TLS, CA, hostname verification | AuthZ |
| Authentication (AuthN) | Client là ai? | RocketMQ ACL user, Kafka SASL user | Quyền publish/subscribe |
| Authorization (AuthZ) | Được làm gì trên resource nào? | Producer topic WRITE, consumer topic+group READ | Network segmentation |
| Cloud management | Ai được tạo/xóa topic/instance và sửa ACL? | RAM custom policy | Quyền SDK data plane (với 5.x) |
| Message trust | Nội dung do caller hợp lệ có đáng tin? | Schema validation, signature, idempotency, business AuthZ | TLS và broker ACL |
| Detection/recovery | Ai đã truy cập và xử lý lỗi ra sao? | Metrics, logs, tracing, incident runbook | Các preventive controls khác |

**Mô hình Zero Trust thực dụng:** không vì client chạy trong VPC mà tự xem như có quyền nhận mọi dữ liệu. Không cấp `*` topic/group cho service chỉ sử dụng một resource.

## 3. Chọn endpoint riêng, public endpoint và đường đi mạng

### 3.1. Endpoint của dịch vụ không phải endpoint API quản trị

**Broker endpoint / data-plane endpoint:** producer/consumer kết nối để publish, subscribe, commit offset, heartbeat, metadata, v.v.

**OpenAPI/control-plane endpoint:** SDK quản trị hoặc console gọi để tạo instance/topic/group, đổi policy và đọc config. **Hai loại endpoint này có thể có hostname, cơ chế AuthN và RAM permissions khác nhau**. Đừng lấy địa chỉ `rocketmq-vpc.<region>.aliyuncs.com` của một API quản trị rồi gắn vào RocketMQ gRPC SDK; đó không nhất thiết là endpoint data-plane của broker.

### 3.2. Các trường hợp chọn đường kết nối

| Producer/consumer ở đâu | Kết nối ưu tiên | Điều cần xác minh |
| --- | --- | --- |
| ECS cùng VPC/region | Instance **VPC endpoint** | vSwitch/SG/route/DNS/ACL |
| ACK worker cùng VPC | VPC endpoint | Pod egress, node/pod source IP, network policy |
| SAE Application cùng VPC | VPC endpoint | SAE vSwitch, SG, routing, credentials |
| On-premises có VPN/Express Connect/CEN | Private connection tới VPC endpoint | Bidirectional route, DNS resolver, CIDR overlaps |
| Workloads ở VPC khác | VPC peering/CEN/PrivateLink khi sản phẩm hỗ trợ | Cross-VPC routing/DNS/fees, source IP nhìn từ broker |
| Developer laptop ngoài cloud | Hạn chế public endpoint; ưu tiên VPN/jump service | Không mở toàn Internet, ephemeral access, audit |
| Workload buộc phải dùng Internet | Public endpoint có TLS/AuthN/ACL/IP allowlist | Internet egress fees, certificate, least privilege |

**VPC endpoint không tự đảm bảo mọi cross-VPC request thông suốt.** Một client từ VPC khác có thể không resolve hostname đúng hoặc thiếu reverse route; PrivateLink cũng cần endpoint service/endpoint zone được dịch vụ hỗ trợ. Kiểm chứng theo region/edition và tài liệu network cụ thể.

### 3.3. RocketMQ 5.x VPC và Internet endpoints

Theo **Create RocketMQ resources** và **Manage instances** năm 2026:

- **VPC endpoint** có sẵn cho instance 5.x, dùng từ mạng riêng.
- **Public endpoint** chỉ xuất hiện khi đã bật public access theo khả năng instance.
- Nhiều instance 5.x gRPC dùng endpoint dạng `<instance>-vpc.<region>.rmq.aliyuncs.com:8080`; **không tự đoán hostname/port**, luôn lấy ở **Instance Details → TCP Endpoint**.
- **VPC ID/vSwitch** có thể là thuộc tính không thể đổi trực tiếp sau tạo instance, đặc biệt serverless; sai VPC có thể phải tạo/migrate instance.
- Mô hình private access của một số instance RocketMQ 5.x sử dụng **Alibaba Cloud PrivateLink**, có khả năng phát sinh **phí riêng** ngoài tiền broker.

Một endpoint VPC không phải giấy chứng nhận đã bật TLS hoặc ACL. Kiểm tra protocol/SDK version, authentication mode và source allowlist.

### 3.4. ApsaraMQ for Kafka có nhiều endpoint mang semantics khác nhau

Theo trang **Kafka Endpoints and Protocols** cập nhật **11/03/2026**:

| Đường | Endpoint | Port thường dùng | Kafka `security.protocol` | AuthN | TLS |
| --- | --- | ---: | --- | --- | --- |
| VPC mặc định | Default | 9092 | `PLAINTEXT` | Không | Không |
| VPC có SASL | SASL | 9094 | `SASL_PLAINTEXT` | SASL | Không |
| VPC có cả SASL/TLS | SSL | 9095 | `SASL_SSL` | SASL | Có |
| Internet | SSL | 9093 | `SASL_SSL` | SASL | Có |

**Các cổng trên là mapping của tài liệu 2026, không phải mở toàn bộ bốn cổng cho mọi instance.** SASL endpoint chỉ hoạt động khi bật ACL; VPC TLS endpoint phụ thuộc cấu hình/edition. Đọc Endpoint Information và sử dụng **đúng hostname/port/protocol tương ứng**. Mặc định VPC `PLAINTEXT` không có client authentication, dù nằm trong mạng riêng.

**Không kết luận “Kafka VPC endpoint an toàn vì không ai ngoài VPC đọc được”.** Workloads trong cùng VPC bị xâm nhập có thể gửi thông điệp nếu không có data-plane ACL. Chọn VPC `SASL_SSL` khi cần **SASL authentication và TLS encryption**. `SASL_SSL` không mặc nhiên là mutual TLS (mTLS) client certificate authentication.

### 3.5. DNS và advertised brokers của Kafka

Kafka client mở **bootstrap connection**, lấy metadata rồi có thể kết nối tới **nhiều broker endpoints**. Chỉ kiểm tra một bootstrap hostname/port TCP chưa đủ:

- DNS phải resolve được tên broker được trả về trong metadata.
- Routes/SG/whitelist phải cho phép kết nối tới các endpoints mà client thực dùng.
- VPC/Internet hostname phải tương ứng client location.
- Không hard-code IP broker hay thay DNS bằng private hosts tùy tiện.
- Với client qua VPN/on-prem, phải xác nhận DNS forwarding và network paths tới **tất cả** advertised endpoints.
- Tránh để client từ Internet nhận VPC-only broker addresses không thể reach.

### 3.6. IP whitelist và Security Group có hai chiều

**Security Group** điều khiển ingress/egress của ECS/ACK/SAE tùy topology; **broker IP whitelist** quyết định source IP/CIDR được phép. Tài liệu RocketMQ 5.x ghi whitelist áp dụng cả VPC và Internet; mặc định có thể là `0.0.0.0/0`. Nó **không có nghĩa instance công khai ra Internet** nếu không có public endpoint/route, nhưng là cấu hình rộng cần harden.

Với NAT/SNAT, Pod IP và node IP khác nhau, broker có thể nhìn thấy **source IP sau NAT**, không phải Pod CIDR mà bạn tưởng. Phải quan sát network path thực rồi cấu hình allowlist chặt nhất có thể, tránh vô tình khóa ứng dụng đang chạy.

### 3.7. Cổng RocketMQ 5.x và Security Group

Tài liệu **Manage RocketMQ instances** minh họa SG cần cho TCP **8080 và 8081** ở một số deployment. Nhưng đây là yêu cầu theo hướng dẫn sản phẩm/instance type, **không phải giấy phép mở 8080/8081 cho toàn VPC hoặc Internet**. Chỉ mở port đúng endpoint/transport của instance đang dùng, từ approved egress CIDRs, theo yêu cầu console.

## 4. RAM control plane khác broker data plane

### 4.1. Hai danh tính trong một hệ thống

Một Spring Boot application có thể cần:

1. **RAM role** để gọi Alibaba Cloud OpenAPI (ví dụ quản trị tài nguyên được ủy quyền, đọc secret hoặc đẩy logs) theo Resource/Action policy.
2. **Broker credential** để gửi/nhận thông điệp bằng gRPC/SASL, với resource-level ACL.

Hai danh tính có lifecycle khác nhau. **RAM được dùng để giới hạn ai tạo/xóa topic/group hoặc quản lý instance; không thể thay thế ACL ứng dụng trên RocketMQ 5.x hay Kafka.**

### 4.2. Matrix control plane/data plane

| Thao tác | Đối tượng | Kiểm soát chính |
| --- | --- | --- |
| Create/Delete RocketMQ instance/topic/group bằng console/OpenAPI | Cloud resource | RAM policy |
| Update RocketMQ ACL user/whitelist bằng console | Instance config | RAM management permission + approval |
| RocketMQ 5.x producer gửi message tới topic | Broker data plane | Broker user authentication/ACL |
| RocketMQ 5.x consumer subscribe topic/group | Broker data plane | Broker ACL topic/group |
| Create Kafka topic, ACL user bằng console/API | Cloud resource | RAM + operator control |
| Kafka producer/consumer qua SASL endpoint | Broker data plane | SASL user + Kafka ACL |
| Manage SMQ/MNS queue và send/receive | Service API | RAM/service auth/signature theo API |
| Publish EventBridge event hoặc quản lý rule | Event bus/OpenAPI | RAM/service identity + rule/target grants |

**Không dùng cùng một policy JSON cho mọi dịch vụ**: RAM action names, resource ARNs và điều kiện khác nhau. Khi viết policy production, lấy action/resource schema từ **Alibaba Cloud RAM authorization reference của chính service/edition**, test bằng identity thấp quyền rồi mới áp dụng.

### 4.3. RAM least privilege

Các nguyên tắc:

- CI/CD deployer chỉ được create/update resources trong instance/region được duyệt.
- Platform operator có quyền đọc metrics/logs; DELETE cần approval và role riêng.
- App data-plane chỉ có ACL Publish/Subscribe tối thiểu; không cấp quyền console cho runtime nếu không cần.
- Secrets manager identity chỉ được đọc đúng secret của app và không tự thay secret của service khác.
- Không cấp `AliyunRocketMQFullAccess` hay `AliyunKafkaFullAccess` cho tất cả các apps để chữa lỗi `AuthorizationException`.
- Dùng role-based temporary credentials khi gọi **Cloud APIs** được hỗ trợ, thay vì AccessKey dài hạn.

### 4.4. RocketMQ 4.x không giống 5.x

Một số tài liệu RocketMQ **4.x/ONS** sử dụng RAM/AccessKey pair cho message send/receive. Đối với **5.x broker user auth**, tài liệu 2026 mô tả **instance username/password** hoặc **ACL username/password**, và **RAM dành cho console/OpenAPI**. Không copy code ONS TCP 1.x/4.x dùng AccessKey rồi cho rằng nó đúng cho 5.x gRPC.

## 5. RocketMQ 5.x: xác thực thông minh và ACL granular

### 5.1. Intelligent authentication (instance credentials)

Theo **User authentication** cập nhật **20/10/2026**:

- Khi dùng **Intelligent Authentication**, instance có **username/password** để client xác thực.
- Credential này có **toàn quyền publish/subscribe trên tất cả topics và groups** của instance.
- Mặc định **Authentication-free in VPCs** bị tắt; nếu bật thì kết nối qua VPC endpoint có thể không cần credentials.
- Internet clients luôn cần credentials theo chế độ này.
- Có thể dùng Intelligent và ACL-based song song, tùy client credentials.

**Đây là mặc định tiện cho khởi động, không lý tưởng cho nhiều microservices cùng chia instance.** Nếu credential bị rò rỉ, blast radius là toàn bộ topics/groups.

### 5.2. ACL-based authentication

Với mô hình nhiều team/service:

1. Chuyển hoặc bật chế độ **ACL-based Authentication** nếu instance/console hỗ trợ.
2. **Create ACL User** cho từng ứng dụng/nhóm.
3. User mới có **zero grants** mặc định.
4. Cấp quyền trên **TOPIC** hoặc **GROUP** với action **Publish/Subscribe**.
5. Có thể dùng match chính xác hay pattern/prefix theo console; **ưu tiên exact resource name**.
6. Có thể gắn source IP/CIDR restriction, hoặc policy Deny/Allow.
7. **Deny precedence**: khi cùng resource có Allow và Deny thì Deny được ưu tiên.
8. Client sử dụng username/password của **ACL user**, không phải instance-wide credential.
9. Test cả hành động được cho phép và hành động phải bị từ chối.

Theo tài liệu, feature user authentication có thể **không bật trên mọi instance theo mặc định**; khi console chưa có Access Control, cần kiểm tra entitlement/tạo support ticket, không đoán rằng broker đang tự bảo vệ bằng ACL.

### 5.3. Ma trận phân quyền tối thiểu cho nền tảng học

| Principal | TOPIC `assignment-submitted` | TOPIC `grade-computed` | GROUP `grading-worker` | GROUP `notification-worker` |
| --- | --- | --- | --- | --- |
| `submission-api` | **Publish** | Không | Không | Không |
| `grading-worker` | **Subscribe** | **Publish** | **Subscribe** | Không |
| `notification-worker` | Không | **Subscribe** | Không | **Subscribe** |
| `ops-readonly` | Không | Không | Không | Không |

**GROUP Subscribe** thường cần bên cạnh **TOPIC Subscribe** cho consumer, theo model và cấu hình ACL thực tế. Quyền ops đọc metrics/control plane nên qua RAM riêng; không cấp broker Subscribe chỉ để xem dashboards.

Một service không cần publish nhiều chủ đề thì không nên có wildcard `TOPIC=*`. Tránh dùng chung ACL user giữa `submission-api` và `grading-worker`.

### 5.4. Cách cấu hình ở console RocketMQ 5.x

Tài liệu **User authentication** mô tả đường:

1. Mở **ApsaraMQ for RocketMQ Console**, chọn region và instance đúng.
2. Mở **Access Control**.
3. Tab **ACL User → Create ACL User**; tạo user `submission-api-pub` với secret ngẫu nhiên, độ mạnh theo policy.
4. Tab **ACL Permissions → Add Permissions**.
5. Chọn `TOPIC`, resource exact `assignment-submitted`, action `Publish`, decision `Allow`; thêm Source IP restriction nếu cần.
6. Tạo `grading-worker-sub`, grant `TOPIC Subscribe` cho topic cần nhận.
7. Grant `GROUP Subscribe` cho group `grading-worker`.
8. Ghi ACL/owner vào change ticket và lưu credentials trong secret store.
9. Verify negative tests trước khi đưa traffic vào thật.
10. Giữ một break-glass management path riêng và audit.

Các label/menu có thể đổi theo console/edition. **Không import bulk ACL policy từ môi trường khác khi chưa review** vì bulk overwrite có thể thay permission đang hoạt động.

### 5.5. Wildcards và Deny

Một rule `topic_*` có thể match nhiều topics hơn nhóm muốn cho phép. Những rủi ro:

- Developer thêm topic `topic_sensitive` sau này và vô tình nằm trong prefix allow.
- Rule `*` trên TOPIC hoặc GROUP mở rộng blast radius.
- Deny rule ưu tiên khiến app mất quyền dù có Allow khác.
- Source IP whitelist của ACL để trống có thể cho phép từ mọi IP ở tầng ACL; vẫn cần network-layer restriction.

Giữ tên tài nguyên theo **environment/service boundary** và ưu tiên exact match trong workloads nhạy cảm.

### 5.6. Không sử dụng Authentication-free in VPCs như tiện ích mặc định

Nếu bật tính năng miễn xác thực VPC, các workload có thể gửi/nhận mà không đưa broker credential ở luồng được xác định. Điều này có thể hợp với hạ tầng được cô lập rất chặt, nhưng **không thể phân biệt ứng dụng bị lộ quyền theo credential**. Với nhiều ứng dụng/tenant chia broker, ưu tiên ACL user-specific, không dùng miễn xác thực để chữa lỗi cấu hình SDK.

### 5.7. Luồng xác thực

~~~mermaid
sequenceDiagram
    participant APP as Spring Boot Producer
    participant NET as VPC route / whitelist
    participant BROKER as RocketMQ 5.x broker
    participant ACL as Broker ACL
    APP->>NET: TCP/gRPC to private endpoint
    NET->>BROKER: Forward if network allowed
    APP->>BROKER: Present ACL username/password
    BROKER->>ACL: Validate identity + Publish(topic)
    alt AuthN and AuthZ granted
        ACL-->>BROKER: Allow
        BROKER-->>APP: Send receipt / message ID
    else Invalid identity or missing grant
        ACL-->>BROKER: Deny
        BROKER-->>APP: Authentication/authorization error
    end
~~~

**Kết luận:** mở được socket không có nghĩa gửi được thông điệp. Send receipt chỉ chứng minh broker chấp nhận theo protocol, không tự chứng minh consumer đã xử lý nghiệp vụ chính xác.

## 6. RocketMQ 5.x Java SDK: endpoint, credentials và TLS

### 6.1. Chọn SDK theo đúng phiên bản

Tài liệu Alibaba Cloud **Version guide** cập nhật **27/08/2026** khuyến nghị:

| SDK | Artifact | Giao thức | Phù hợp |
| --- | --- | --- | --- |
| RocketMQ 5.x gRPC | `rocketmq-client-java` | gRPC v2 | **Ưu tiên cho dự án mới** |
| RocketMQ 5.x Remoting | `rocketmq-client` | Remoting | Tương thích ứng dụng cũ |
| RocketMQ Spring Boot 5.x | `rocketmq-v5-client-spring-boot-starter` | gRPC | Spring Boot integration |
| RocketMQ ONS TCP/HTTP 4.x | SDK riêng | Older protocols | Chỉ với legacy phù hợp |

Không trộn Spring Boot 5.x gRPC config với snippet ONS 4.x dùng RAM AccessKey. Kiểm tra Java version, SDK BOM/dependencies và feature support trước khi copy code.

### 6.2. Tạo client với quyền riêng cho từng ứng dụng

Đoạn sau dùng **Apache RocketMQ 5.x gRPC SDK** (artifact `rocketmq-client-java`) và cách cấu hình `StaticSessionCredentialsProvider` theo ví dụ chính thức. Đây là **Java main** dùng cho lab, không phải mẫu hard-code credentials production.

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.apis.*;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

public class PrivateRocketMqProducer {
    public static void main(String[] args) throws Exception {
        String endpoint = requireEnv("ROCKETMQ_ENDPOINT");
        String topic = requireEnv("ROCKETMQ_TOPIC");

        ClientConfigurationBuilder builder =
            ClientConfiguration.newBuilder().setEndpoints(endpoint);

        // ACL username/password cần có với ứng dụng dùng ACL-based auth.
        String username = System.getenv("ROCKETMQ_USERNAME");
        String password = System.getenv("ROCKETMQ_PASSWORD");
        if (username != null && password != null &&
            !username.isBlank() && !password.isBlank()) {
            builder.setCredentialProvider(
                new StaticSessionCredentialsProvider(username, password));
        }

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration config = builder.build();

        try (Producer producer = provider.newProducerBuilder()
                .setClientConfiguration(config)
                .setTopics(topic)
                .build()) {
            Message message = provider.newMessageBuilder()
                .setTopic(topic)
                .setKeys("lab-submission-101")
                .setBody("{\"eventId\":\"lab-101\"}"
                    .getBytes(StandardCharsets.UTF_8))
                .build();
            SendReceipt receipt = producer.send(message);
            System.out.println("Accepted messageId=" + receipt.getMessageId());
        }
    }

    private static String requireEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }
}
~~~

Với broker 5.x dùng **ACL-based Authentication**, ứng dụng phải có credential tương ứng và grant `Publish` cho topic. Khi dùng chế độ **Authentication-free in VPCs** được bật có chủ ý, mới bỏ credential; đừng xem “endpoint VPC” tự đồng nghĩa miễn xác thực. Đối với serverless/public endpoint, kiểm tra thêm **namespace, SDK minimum version và credential requirements** trên đúng instance. Không đưa event thật có PII vào message body lab.

Ứng dụng Spring Boot nên quản lý một `Producer` bean có lifecycle đóng khi shutdown và injected secrets; không tạo producer mới cho mỗi HTTP request.

### 6.3. TLS

Tài liệu **Message storage encryption / Client setup** năm 2026 nêu với **gRPC v2 Java**, TLS **được bật mặc định**; SDK mới có thể cho phép `enableSsl(false)` theo version. **Không tắt TLS chỉ vì lỗi certificate** trong production. Thay vào đó:

- Xác minh bạn đã chọn đúng VPC/gRPC endpoint và SDK.
- Kiểm tra TLS hostname/SNI, CA trust, JDK truststore, version/cipher suites.
- Không thay broker endpoint bằng raw IP nếu certificate được cấp cho hostname.
- Đảm bảo clock system đúng và TCP path không bị proxy can thiệp.
- Chỉ thay TLS config nếu product docs và policy bảo mật cho phép.

### 6.4. Không để username/password trong git hoặc logs

Các nguồn có thể dùng:

- KMS Secrets Manager với IAM/RAM scoped role và runtime secret injection phù hợp.
- ACK secret mount/environment qua cơ chế bảo vệ và rotation của tổ chức.
- SAE application secret/environment encrypted setting nếu phiên bản hỗ trợ.
- ECS process environment được quản lý bởi secret agent, không lưu trong startup script public.

Environment variables có thể bị lộ qua logs, crash dumps hoặc quyền đọc process/container. Chỉ dùng env như **phương tiện truyền credential trong lab**; production cần secrets lifecycle/ACL trên runtime và thường xuyên rotate.

## 7. Kafka: SASL AuthN, ACL AuthZ và TLS ở các endpoint

### 7.1. Không trộn SASL, ACL và TLS

- **SASL** xác thực client. Cơ chế có thể là `PLAIN` hoặc `SCRAM-SHA-256` theo endpoint/edition.
- **ACL** quyết định identity đó được thực hiện operation trên resource nào.
- **TLS/SSL** mã hóa kênh và kiểm chứng máy chủ; không tự cấp quyền trên topic.
- **VPC/SG/IP whitelist** giới hạn network reachability; không đọc tên SASL user.
- **RAM** dành cho quyền Alibaba Cloud console/OpenAPI quản trị Kafka.

Khi client dùng `SASL_PLAINTEXT`, **đã xác thực** nhưng traffic **không được TLS mã hóa**. Muốn encryption trong VPC, chọn `SASL_SSL` endpoint được hỗ trợ, thường port **9095** theo tài liệu 2026.

### 7.2. ApsaraMQ for Kafka ACL availability

Theo **Enable an access control list** cập nhật **21/09/2026**:

- **Professional Edition và Serverless Edition** hỗ trợ ACL.
- **Standard Edition không hỗ trợ ACL** theo phạm vi tính năng được mô tả; không giả định có topic-level SASL ACL chỉ vì đã có VPC.
- Bật ACL có thể thay đổi đường kết nối ứng dụng: broker **yêu cầu SASL endpoint** cho data-plane access được ACL bảo vệ.
- User SASL mặc định có quyền rộng khi ACL chưa bật; sau khi bật ACL, **quyền mặc định của user này hết hiệu lực** theo tài liệu.
- Bật ACL vào instance đang phục vụ traffic là **security change cần migration plan**, không bấm trực tiếp mà không đổi Kafka clients trước.

Theo trang **Enable an access control list** cập nhật 21/09/2026, bật ACL trên Kafka instance hiện hữu có thể làm instance chuyển sang trạng thái **Upgrading**; thời lượng tham khảo khoảng **30 phút hoặc lâu hơn với cluster lớn**. Đây không phải cam kết, cần đợi trạng thái Running và kiểm tra SASL clients sau thay đổi.

Nếu edition không hỗ trợ fine-grained ACL, cân nhắc **nâng edition/isolate instances** theo business security boundary; **RAM FullAccess không thay ACL**.

### 7.3. Tạo SASL user và grants

1. Chọn Kafka **Professional/Serverless** instance hỗ trợ ACL.
2. Vào **Manage SASL Users**; tạo user cho `submission-api`, `grading-worker`, `notification-worker`.
3. Chọn SASL mechanism được client/endpoint hỗ trợ.
4. Trong **Manage SASL User Permissions → Grant Permission**, chọn resource type/topic/group, exact match và operation.
5. Kiểm tra **source IP restrictions**, Allow/Deny rules và wildcard grants.
6. Đối với consumer, grant **READ topic** và **READ consumer group**.
7. Đối với producer, grant **WRITE topic** và các metadata/cluster permissions cần theo SDK; với idempotent producer cần kiểm tra **IDEMPOTENT_WRITE trên Cluster**.
8. Chuyển application sang SASL endpoint và kiểm tra successful + denied operations.
9. Cấp rollback/rotation window trước khi thu hồi default credential/user.
10. Ghi audit approval, owner và access policy version.

Theo tài liệu Kafka ACL, grant WRITE/READ/DELETE/ALTER **có thể mặc nhiên kèm DESCRIBE** theo semantics của dịch vụ; không tự giả định client có quyền list toàn cluster chỉ vì READ một topic.

### 7.4. Kafka ACL chi tiết hơn “Read” và “Write”

| Resource type | Các operation đáng chú ý | Ví dụ |
| --- | --- | --- |
| Topic | READ, WRITE, DESCRIBE, CREATE, DELETE | Consumer chỉ READ `grade-computed` |
| Group | READ | Consumer chỉ dùng `grading-worker` |
| Cluster | IDEMPOTENT_WRITE theo SDK/version | Producer idempotence |
| Transactional ID | Quyền theo transactional producer feature | Exactly-once pipeline có transactional IDs |
| Prefix/wildcard resource | Match nhiều resources | Chỉ dùng khi có scope/owner rõ |
| Source IP condition | Giới hạn nguồn sử dụng ACL | ECS/SAE egress CIDR thật |

**Consumer phải có quyền Group READ**; nếu thiếu có thể thấy `GroupAuthorizationException` dù đã có quyền Topic READ. Mặt khác, nếu thiếu Topic READ thì có thể thấy `TopicAuthorizationException`.

**Producer idempotence:** Tài liệu Kafka ACL năm 2026 ghi với Kafka client 3.0+ và `enable.idempotence=true`, cần grant **IDEMPOTENT_WRITE** theo cluster resource. Nhưng **idempotent producer không bảo đảm exactly-once business processing** khi consumer side effects ở RDS/OSS xảy ra nhiều lần.

### 7.5. Kafka ACL rule theo môi trường

~~~yaml
# Mô tả permission matrix, KHÔNG phải Kafka ACL CLI/API payload.
broker: "learning-kafka-staging"
principals:
  submission-api:
    authentication: "SASL SCRAM-SHA-256"
    topics:
      assignment-submitted: ["WRITE"]
    groups: []
    clusterPermissions: ["IDEMPOTENT_WRITE"]
  grading-worker:
    authentication: "SASL SCRAM-SHA-256"
    topics:
      assignment-submitted: ["READ"]
      grade-computed: ["WRITE"]
    groups:
      grading-worker: ["READ"]
    clusterPermissions: ["IDEMPOTENT_WRITE"]
  notification-worker:
    authentication: "SASL SCRAM-SHA-256"
    topics:
      grade-computed: ["READ"]
    groups:
      notification-worker: ["READ"]
    clusterPermissions: []
network:
  privateVPC: true
  tlsExpected: true
  internetEndpointEnabled: false
~~~

Ma trận là **policy design worksheet**, không phải payload được Kafka console import trực tiếp. Với producer version/flow khác nhau, kiểm tra yêu cầu DESCRIBE/cluster/transactional ID và grants cụ thể.

### 7.6. Kafka consumer group không phải tên tùy chọn vô hại

Một service có quyền Topic READ nhưng được sử dụng Group `admin-audit` có thể ảnh hưởng offset/consumption của nhóm khác nếu thiếu Group ACL. Đặt một group riêng theo workload, môi trường và mục đích:

~~~text
learning.staging.grading-worker
learning.staging.notification-worker

Không dùng:
  "*"
  "production-admin-group" cho mọi consumer
~~~

Tên group là một phần của **authorization boundary** và consumer semantics; chia sẻ group giữa các ứng dụng không tương thích có thể gây phân chia partitions sai mong đợi.

## 8. Java/Spring Boot Kafka client với SASL_SSL

### 8.1. Cấu hình Spring Kafka theo đúng endpoint

Với ApsaraMQ for Kafka instance đã bật ACL và private SSL endpoint được hỗ trợ, ví dụ:

~~~yaml
spring:
  kafka:
    bootstrap-servers: "${KAFKA_BOOTSTRAP}"
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-256
      # Không ghi sasl.jaas.config chứa password thẳng trong Git.
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      group-id: "learning.staging.grading-worker"
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
~~~

**Lưu ý YAML này chưa cấp user/password và truststore nên chưa phải cấu hình chạy hoàn chỉnh.** Trong production, SASL JAAS string thường được dựng ở runtime từ secret injection hoặc qua Kafka client config, và truststore/CA phải được cấu hình theo chứng chỉ broker/JVM. Tránh đưa `sasl.jaas.config` chứa mật khẩu vào version control hoặc log exception.

### 8.2. Cách tạo Kafka client bằng Java Properties

Ví dụ dùng **Apache Kafka Java client**, cách đặt SASL/SSL parameters theo docs. Chỉ dùng trong **môi trường lab** và import đúng dependency:

~~~java
package com.example.learning.kafka;

import java.util.Properties;

public final class KafkaSecuritySettings {
    private KafkaSecuritySettings() {}

    public static Properties privateSaslSsl() {
        Properties p = new Properties();
        p.put("bootstrap.servers", required("KAFKA_BOOTSTRAP"));
        p.put("security.protocol", "SASL_SSL");
        p.put("sasl.mechanism", "SCRAM-SHA-256");

        String user = required("KAFKA_USERNAME");
        String password = required("KAFKA_PASSWORD");

        // Với lab: dựng JAAS tại runtime, tuyệt đối không log Properties.
        // Trong production nên dùng secret provider/JAAS integration.
        p.put("sasl.jaas.config",
            "org.apache.kafka.common.security.scram.ScramLoginModule " +
            "required username=\"" + escapeJaas(user) +
            "\" password=\"" + escapeJaas(password) + "\";");

        // Chỉ sử dụng truststore nếu broker CA không được JVM trust tự động.
        // p.put("ssl.truststore.location", required("KAFKA_TRUSTSTORE"));
        // p.put("ssl.truststore.password", required("KAFKA_TRUSTSTORE_PASSWORD"));

        return p;
    }

    private static String required(String name) {
        String val = System.getenv(name);
        if (val == null || val.isBlank()) {
            throw new IllegalArgumentException("Missing env " + name);
        }
        return val;
    }

    private static String escapeJaas(String v) {
        return v.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
~~~

Mã mang tính minh họa client-config, không tự tạo producer/consumer. Trước khi dùng **SASL PLAIN**, phải đổi login module thành `PlainLoginModule` và dùng đúng user type/endpoint; không thể giữ `ScramLoginModule` rồi chỉ sửa mechanism string.

Với chương trình thật, **secret rotation** cần tái tạo client/connection để dùng credentials mới theo khả năng SDK; thay environment biến trong process đang chạy thường **không tự cập nhật** Kafka clients hiện có.

### 8.3. Java producer đơn giản (dùng Properties trên)

~~~java
package com.example.learning.kafka;

import java.util.Properties;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

public final class SecureProducerLab {
    public static void main(String[] args) throws Exception {
        Properties p = KafkaSecuritySettings.privateSaslSsl();
        p.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
              StringSerializer.class.getName());
        p.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
              StringSerializer.class.getName());
        p.put(ProducerConfig.ACKS_CONFIG, "all");
        p.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");

        String topic = System.getenv().getOrDefault(
            "KAFKA_TOPIC", "assignment-submitted-lab");

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(p)) {
            ProducerRecord<String, String> record =
                new ProducerRecord<>(topic, "lab-event-101",
                    "{\"eventId\":\"lab-event-101\",\"kind\":\"SUBMITTED\"}");
            producer.send(record).get();
            producer.flush();
            System.out.println("Broker accepted lab message");
        }
    }
}
~~~

**Cần** có Spring/Kafka dependency phù hợp và quyền WRITE topic + IDEMPOTENT_WRITE (khi áp dụng); đoạn này chưa xử lý business event dedup hoặc retry policy. Với message thực có dữ liệu học viên, thêm schema validation, tenant authorization và tránh log toàn bộ payload.

### 8.4. Consumer với quyền Topic READ + Group READ

~~~java
package com.example.learning.kafka;

import java.time.Duration;
import java.util.List;
import java.util.Properties;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public final class SecureConsumerLab {
    public static void main(String[] args) {
        Properties p = KafkaSecuritySettings.privateSaslSsl();
        p.put(ConsumerConfig.GROUP_ID_CONFIG,
              "learning.staging.grading-worker");
        p.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
              StringDeserializer.class.getName());
        p.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
              StringDeserializer.class.getName());
        p.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");

        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(p)) {
            consumer.subscribe(List.of("assignment-submitted-lab"));

            long deadline = System.nanoTime() +
                Duration.ofSeconds(30).toNanos(); // lab only
            while (System.nanoTime() < deadline) {
                for (ConsumerRecord<String, String> record :
                     consumer.poll(Duration.ofSeconds(1))) {
                    // DRY-RUN: không xử lý nghiệp vụ hoặc ghi RDS.
                    System.out.println("offset=" + record.offset());
                }
                // Commit trong lab sau khi dry-run đọc thành công.
                consumer.commitSync();
            }
        }
    }
}
~~~

**Không copy logic commitSync vào production mà chưa kiểm tra business transaction.** Chỉ commit offset sau khi side effect an toàn/idempotent; nếu commit trước khi DB transaction thành công, có thể mất cơ hội xử lý event. Nếu crash sau khi ghi RDS nhưng trước commit, event có thể được đọc lại; dùng idempotency keys/unique constraints.

### 8.5. Cấu hình truststore và TLS verification

Các bước:

1. Lấy CA/truststore từ tài liệu Kafka SSL endpoint hoặc CA chain có thẩm quyền.
2. Đặt truststore file với permissions chỉ app user đọc, không commit bí mật.
3. Chọn `ssl.truststore.location`/`ssl.truststore.password` khi cần.
4. Giữ certificate hostname validation; không mặc định tắt `ssl.endpoint.identification.algorithm`.
5. Kiểm tra TLS handshake từ runtime Java dùng đúng JDK/truststore.
6. Thử certificate invalid/hostname mismatch phải bị từ chối.
7. Rotate truststore/certificates theo lịch và kiểm tra pods lâu chạy.

`SASL_SSL` là **SASL user auth trên TLS channel**, không tự bảo đảm client mTLS cert, end-to-end payload encryption at rest hoặc business message signature.

## 9. Network isolation không đồng nghĩa quyền broker bị khóa

### 9.1. VPC cùng region nhưng ứng dụng vẫn có thể bị lộ

Một workload có SSRF/RCE hoặc container bị lộ credentials, attacker có thể dùng network path sẵn tới broker. Nên áp dụng:

- Service-specific broker credentials (không chia toàn team).
- Topic/group ACL exact-match và default-deny.
- SG egress least privilege, egress proxy/network policy nơi hỗ trợ.
- IP whitelist trên broker theo actual source addresses.
- TLS và broker cert validation.
- Secrets rotation/revoke, không in payload nhạy cảm.
- Separate production/nonproduction brokers hoặc namespaces thực sự cô lập.
- Quota/concurrency/rate limit theo client khi có để hạn chế flood.

### 9.2. Đặt ingress/egress rule theo vùng trách nhiệm

Ví dụ:

~~~text
ECS API (10.12.1.0/24)  -- TCP 9095 --> Kafka VPC SSL endpoint
ACK worker source SNAT  -- TCP 9095 --> Kafka VPC SSL endpoint

Không làm:
  Inbound 0.0.0.0/0 trên mọi port
  Egress ANY tới Internet khi không cần
  Cấp 9092 PLAINTEXT để “debug nhanh”
~~~

Các CIDR trong ví dụ là minh họa. **IP bị broker quan sát có thể là SNAT IP**, vì vậy whitelist phải dựa trên network path đã kiểm tra. Nếu client chạy trong ACK, Kubernetes NetworkPolicy còn phụ thuộc CNI và controller có enforce hay không; cấu hình YAML mà plugin không hỗ trợ sẽ không mang lại bảo vệ thật.

### 9.3. Cross-VPC và private endpoint

Với producer ở VPC A và broker ở VPC B:

~~~mermaid
flowchart LR
    APP["ECS / ACK in VPC A"] --> RTE["Route + DNS + SG"]
    RTE --> LINK["VPC peering / CEN<br/>or product-supported PrivateLink"]
    LINK --> EP["Private broker endpoint<br/>VPC B / service endpoint"]
    EP --> AUTH["TLS / SASL / Broker ACL"]
    AUTH --> BR[("ApsaraMQ broker")]
~~~

Kiểm chứng:

- Đường **hai chiều**, kể cả response TCP và broker metadata endpoints.
- DNS resolve names có thể trả private addresses chỉ hợp lệ ở VPC nguồn.
- CIDR không overlap; peering/CEN/endpoint zones được hỗ trợ.
- Allowed source IP sau NAT/cross-VPC.
- VPC traffic/PrivateLink/egress charges.
- AuthN và ACL vẫn hoạt động khi routing giữa VPC thông suốt.

Không dùng `curl https://broker-endpoint` để “test RocketMQ” nếu broker chạy gRPC/TCP riêng; cú pháp HTTP không tương thích application protocol. TCP connect test chỉ xác nhận **network**, không test AuthN/AuthZ.

## 10. So sánh SMQ/MNS và EventBridge: không gán Kafka ACL cho dịch vụ API

### 10.1. Simple Message Queue (SMQ, trước đây MNS)

SMQ/MNS có **queue/topic APIs và endpoints**; xác thực thường dùng cơ chế service API/RAM identity/signature tùy SDK và access method. Nó **không phải Kafka broker SASL endpoint**.

- VPC endpoints thích hợp cho workloads nội bộ.
- Public endpoint có thể bị **disable hoặc giới hạn IP allowlist** theo tính năng/region hiện hành.
- RAM policies kiểm soát actions trên queues/topics, khác broker ACL của Kafka.
- HTTP/HTTPS request signing/STS credentials và SDK retry phải đúng phương thức MNS.
- Khi consumer chạy trên ECS/ACK/SAE, dùng identity/credential rotation có kiểm soát.
- Queue visibility timeout, delivery retry/DLQ ảnh hưởng kết quả, không liên quan đến việc Kafka Group READ.

Tài liệu SMQ **Access control** cập nhật **21/09/2026** mô tả cho phép **tắt public endpoint** để chỉ cho VPC, hoặc cho phép một số public CIDRs. Cần kiểm tra region/feature trên account vì trang tài liệu cũ có thể liệt kê vùng hỗ trợ hạn chế hơn.

### 10.2. EventBridge không phải một RocketMQ/Kafka broker

EventBridge cung cấp **event bus, event source, event rules, event targets** để route events. Ứng dụng có thể dùng SDK/OpenAPI hoặc custom event source:

- **RAM permission** cho publish event/manage bus/rules theo Alibaba Cloud API.
- **Service-linked role / service permissions** để EventBridge đọc nguồn hoặc gọi đích theo workflow.
- **HTTP webhook URL** nếu dùng custom HTTP event source: đây là một điểm vào cần xác thực, source validation, rate limit và không lộ URL như public secret.
- **EventBridge → MNS/RocketMQ/Function Compute/SAE** có luồng identity/cross-service authorization riêng.
- Không dùng Kafka `SASL_PLAINTEXT`/`GroupAuthorizationException` để giải thích lỗi EventBridge PutEvents nếu transport là OpenAPI.

### 10.3. Một hệ thống có nhiều loại trust boundary

~~~mermaid
flowchart LR
    API["Spring Boot Submission API"] --> RMQ[("RocketMQ<br/>Topic: submitted")]
    RMQ --> W["Grading Worker"]
    W --> RDS[("RDS score table")]
    W --> EB["EventBridge custom bus"]
    EB --> MNS[("SMQ queue notification")]
    MNS --> N["Notification service"]
    API -. "Broker ACL Publish" .-> RMQ
    W -. "Broker ACL Subscribe/Publish" .-> RMQ
    W -. "EventBridge RAM/OpenAPI" .-> EB
    EB -. "Service role/target permission" .-> MNS
    N -. "MNS queue RAM/action" .-> MNS
~~~

**Mỗi mũi tên có cơ chế AuthN/AuthZ khác nhau**. Không đưa cùng AccessKey/root broker password cho toàn bộ chain. Khi EventBridge fan-out, một event đến nhiều targets cũng cần schema, tenant ACL và data minimization.

### 10.4. Bảng chọn cơ chế

| Dịch vụ | Private access | Client identity | Fine-grained resource permission |
| --- | --- | --- | --- |
| RocketMQ 5.x | VPC endpoint, IP whitelist, có thể PrivateLink | Intelligent user hoặc ACL user | Broker TOPIC/GROUP Publish/Subscribe ACL |
| Kafka Professional/Serverless | VPC bootstrap/SASL_SSL | SASL PLAIN hoặc SCRAM | Topic/Group/Cluster/Transactional ID ACL |
| Kafka Standard | VPC default và các endpoint theo cấu hình | Tùy endpoint; không có ACL feature theo docs | Cần cô lập instance/network/edition; RAM không thay data-plane ACL |
| SMQ/MNS | VPC endpoint, hạn chế public endpoint | RAM/service API signature/credentials | RAM/service resource policies |
| EventBridge | Event API/events buses/endpoints theo feature | RAM identity, linked roles, webhook security | Event bus/rule/target permissions, không phải broker topic/group ACL |

## 11. Lifecycle secrets: tạo, phát hành, xoay và thu hồi quyền

### 11.1. Đặt một danh tính cho một trust boundary

Mỗi principal broker cần có:

~~~yaml
# Credential inventory worksheet, KHÔNG phải Alibaba Cloud SDK payload.
identity:
  name: "submission-api-rmq-publisher"
  owner: "learning-platform-team"
  environment: "production"
  broker: "rocketmq-prod"
  allowedNetwork: ["app-vpc-approved-cidrs"]
  resources:
    topics:
      assignment-submitted: ["Publish"]
    groups: {}
  secretReference: "secret://learning/production/rmq/submission-api"
  reviewCadence: "quarterly"
  rotationMethod: "dual-user rollout"
  revokeOnOwnerChange: true
~~~

Giá trị `secret://...` chỉ là **ký hiệu đường dẫn tham khảo**, không phải API thực tế. Không ghi credential raw vào inventory.

### 11.2. Rotation cần tránh downtime

**Ưu tiên dual identity pattern** khi broker hỗ trợ nhiều users:

1. Tạo **ACL user mới** với grants tương đương user cũ, không mở rộng wildcard.
2. Phát hành secret mới qua secret manager.
3. Deploy staging clients với user mới, test positive/negative.
4. Rolling restart/reload clients production theo change window; theo dõi connection/auth failures.
5. Xác minh mọi producers/consumers đã chuyển user, bao gồm batch/cron/job workers.
6. Disable/revoke user cũ.
7. Theo dõi stale connections, auth failures, retries/lag.
8. Xóa credential cũ chỉ sau khi có evidence, rollback window và approval.

**Đổi password tại chỗ** có thể làm consumer/producer đang chạy mất kết nối. Đừng rotate broker credentials theo một thao tác mà không có phương án update ứng dụng.

### 11.3. Emergency revoke

Khi lộ secret:

- Khoanh vùng user/topic/group/cidr bị ảnh hưởng.
- Tạo credential thay thế và phân phối tới workloads không bị xâm nhập.
- **Disable user hoặc revoke grants** theo mức khẩn cấp và SLO.
- Cắt public endpoint/whitelist với sự đồng ý incident owner nếu cần.
- Xem message ingress, topics bị đọc, consumer offsets, lag và logs.
- Theo dõi event poisoning, replay, possible data leakage.
- Rotate những secrets/roles liên đới, kiểm tra persistence của attacker.
- Chỉ bật lại sau khi containment và acceptance tests đạt.

Theo RocketMQ 5.x docs, **disable/delete ACL user có thể làm client dùng credential đó mất kết nối ngay**; đây là kết quả chủ đích khi xử lý compromise nhưng có ảnh hưởng availability. Không âm thầm “restore user” khi chưa đánh giá nguyên nhân rò rỉ.

### 11.4. Rotate RAM AccessKey không phải broker password rotation

Một ứng dụng Kafka dùng SASL user sẽ không tự nhận password mới khi bạn rotate **RAM role** của EC2/ECS. Ngược lại, xoay Kafka SASL user không cấp thêm quyền cho CI/CD gọi OpenAPI.

Vì vậy inventory phải ghi rõ:

- Broker username/password.
- RAM user/role/scope, temporary tokens/STS.
- KMS Secrets Manager permission.
- TLS certificates/CA chain.
- MNS/EventBridge API identity.
- Any webhook signing key/token.
- Owner và revoke procedure của từng loại.

### 11.5. Không để secrets lộ qua monitoring

- Không log `sasl.jaas.config`/Kafka Properties đầy đủ.
- Không in RocketMQ instance credential hoặc ACL user password.
- Không lưu raw message payload có PII trong traces công khai.
- Che Authorization headers, tokens và URLs chứa query secrets.
- Có retention và least privilege cho SLS, CloudMonitor, APM, message tracing.
- Khi xử lý incident, chỉ lưu **redacted hashes/IDs** cần thiết để truy vết.

## 12. Broker ACL không thay thế quyền nghiệp vụ và tính đúng của sự kiện

### 12.1. Một producer hợp lệ vẫn có thể gửi dữ liệu sai

Sau khi `submission-api` có quyền Publish trên `assignment-submitted`, broker kiểm tra danh tính và tên topic nhưng **không biết** học viên nào được phép nộp bài nào. Ví dụ sự kiện:

~~~json
{
  "eventId": "a4b85e64-f8f0-4d04-b741-8a1f70a02e8c",
  "eventType": "AssignmentSubmitted",
  "eventVersion": 1,
  "tenantId": "school-42",
  "studentId": "student-1001",
  "assignmentId": "assignment-101",
  "createdAt": "2026-11-29T05:00:00Z"
}
~~~

Broker ACL không kiểm tra:

- Quyền người dùng HTTP đối với `assignmentId`/`tenantId`.
- Sự kiện có schema/version hợp lệ hoặc payload quá kích thước không.
- Event có trùng với một lần xử lý thành công trước đó hay không.
- Trạng thái nghiệp vụ có cho phép transition không.
- Thông tin cá nhân có được tối thiểu hóa, mã hóa hoặc kiểm soát truy cập không.

Vì vậy Spring Security/business authz ở producer, validation ở consumer, idempotency và schema registry/versioning vẫn cần thiết.

### 12.2. At-least-once và idempotency

~~~mermaid
sequenceDiagram
    participant A as Submission API
    participant B as RocketMQ / Kafka
    participant W as Grading worker
    participant DB as RDS
    A->>B: Publish eventId E1
    B->>W: Deliver E1
    W->>DB: Commit grade, mark E1 processed
    DB-->>W: Success
    Note over W,B: Worker crashes before ACK/offset commit
    B->>W: Redeliver E1
    W->>DB: Try process E1 again
    DB-->>W: Already processed; no duplicate grade
    W-->>B: ACK / commit offset
~~~

Đối với một hệ thống xử lý sự kiện tối thiểu:

~~~sql
-- MySQL/RDS lab schema, chỉ chạy trên DB test.
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE student_grade (
    grade_id BIGINT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    submission_id BIGINT NOT NULL,
    score DECIMAL(6,2) NOT NULL,
    CONSTRAINT uk_submission_grade UNIQUE (submission_id)
);
~~~

Cần claim `(consumer_name,event_id)` và ghi grade **trong cùng database transaction**; khi retry gặp duplicate key, truy vấn trạng thái để quyết định ack an toàn. Nếu side effects nằm ngoài RDS (email/OSS/EventBridge), SQL transaction **không tự bao trùm** chúng; cần transactional outbox/reconciliation.

Kafka producer idempotence giúp chống ghi trùng do producer retry **trên Kafka log trong phạm vi tính năng**, không tự bảo đảm exactly-once cho business transaction trên RDS.

### 12.3. Poison messages và dead-letter queues

- Đặt retry count/backoff; phân biệt transient faults và permanent schema errors.
- Có DLQ/quarantine topic khi broker/edition hỗ trợ; phân quyền riêng cho operator/repair worker.
- Không cho mọi consumer tự đọc/xóa toàn bộ DLQ.
- Có owner, retention, TTL, replay audit và PII redaction.
- Không replay hàng triệu events vào RDS khi chưa có concurrency/backpressure budget.
- Alert khi DLQ backlog tăng, business state chưa đạt.

### 12.4. Topic/group naming là một phần security boundary

~~~text
Topics:
  prod.learning.submission.submitted.v1
  prod.learning.grading.computed.v1

Groups:
  prod.learning.grading-worker
  prod.learning.notification-worker

Không dùng chung toàn bộ ứng dụng trong một topic/group tên "*".
~~~

Nếu Kafka ACL dùng **Prefix Match**, tạo topic mới trong prefix được allow có thể vô tình mở rộng quyền user cũ. Review naming policy và permission grants khi thêm resource.

## 13. Giám sát broker AuthN/AuthZ và dấu hiệu xâm nhập

### 13.1. Dashboard đa tầng

| Tầng | Chỉ số cần quan sát | Mục đích |
| --- | --- | --- |
| Network | DNS failures, TCP timeouts, connection resets | Route/VPC/SG/whitelist |
| TLS | Handshake errors, certificate expiry | Trust/hostname |
| AuthN | SASL/credential failures, disabled users | Secret/identity |
| AuthZ | Topic/Group authorization exceptions | ACL/Deny/resource |
| Broker | Publish/consume OPS, throttling, storage | Công suất và abuse |
| Consumer | Lag, rebalance count, retries, DLQ | Hệ thống xử lý đến đâu |
| Governance | ACL/RAM user/whitelist changes | Audit và drift |
| Security | Unexpected IP source, unauthorized attempts | Credential leak |
| Business | Duplicate event rejects, processing errors | Đúng nghiệp vụ |
| Cost | VPC/PrivateLink/Internet egress, log storage | FinOps |

Ví dụ signal quan trọng: consumer bị `GroupAuthorizationException` nên **lag tăng**, dù broker CPU vẫn thấp và topic READ đã được cấp. Hãy điều tra **group grant** trước khi tăng broker capacity.

### 13.2. Logs được làm sạch

~~~json
{
  "timestamp": "2026-11-29T05:00:00Z",
  "service": "grading-worker",
  "environment": "staging",
  "brokerType": "Kafka",
  "topic": "assignment-submitted-lab",
  "group": "grading-worker-lab",
  "action": "SUBSCRIBE",
  "result": "DENIED",
  "errorCategory": "GROUP_AUTHORIZATION",
  "correlationId": "lab-trace-001"
}
~~~

Không log broker password, `sasl.jaas.config`, STS token, full message payload có PII hay private certificate key. Một auth failure log có ích để xử lý sự cố, nhưng tuyệt đối tránh “fix” bằng cách in toàn bộ Properties/headers.

### 13.3. Audit không chỉ bật CloudMonitor

Các thay đổi cần audit:

- Public access on/off, VPC endpoint/PrivateLink changes, whitelist/SG.
- RAM roles/policies và access to secret store.
- Kafka SASL users, RocketMQ ACL users, permissions và wildcard rules.
- Topic/group creation/deletion/retention configuration.
- Certificate rotation, password/user disable/revoke.
- EventBridge custom bus/rule/target authorizations.
- MNS queue policies/public endpoint access.

ActionTrail theo dõi một số **OpenAPI/control-plane operations**; không suy luận nó lưu trọn vẹn từng message publish/consume. Thu thập broker metrics, application traces và audit policy thay đổi theo đúng tính năng được product/edition hỗ trợ.

### 13.4. SLO mẫu

~~~text
Publish success rate          >= 99,9% / 15 phút
Publish p99                   < 200 ms (giả định)
Unexpected AUTHORIZATION deny = 0 trong trạng thái ổn định
Grading processing lag age    < 60 giây
DLQ backlog                    0 hoặc có alert threshold
Secret rotation failures       0
Public exposure on private-only broker = 0
~~~

Các mốc trên là **SLO giả định để học**, không phải SLA của Alibaba Cloud. Broker send receipt là bằng chứng accepted, **không chứng minh chấm điểm hoàn tất**.

## 14. Runbook phân biệt network, TLS, AuthN, AuthZ và lỗi nghiệp vụ

### 14.1. Diagnostic flow

~~~mermaid
flowchart TD
    START["Producer/Consumer failed"] --> DNS{"DNS resolves private endpoint?"}
    DNS -->|"No"| N1["Fix endpoint/DNS/VPC"]
    DNS -->|"Yes"| TCP{"TCP reachable?"}
    TCP -->|"No"| N2["SG, route, broker IP whitelist, correct port"]
    TCP -->|"Yes"| TLS{"TLS handshake valid?"}
    TLS -->|"No"| N3["Protocol, certificate CA, hostname/SNI"]
    TLS -->|"Yes"| AUTH{"AuthN success?"}
    AUTH -->|"No"| N4["SASL/ACL credential, mechanism, rotated secret"]
    AUTH -->|"Yes"| ACL{"Topic/Group ACL grants?"}
    ACL -->|"No"| N5["Exact resource/action, Deny priority, group"]
    ACL -->|"Yes"| APP{"Consumed and processed?"}
    APP -->|"No"| N6["Subscription, lag, retry/DLQ, SDK"]
    APP -->|"Yes"| DONE["Verify business idempotency and data"]
~~~

### 14.2. Kiểm tra từ đúng runtime

~~~bash
# Chỉ chạy trên ECS/ACK/SAE lab node được phép.
BROKER_HOST="<kafka-private-host-from-console>"
BROKER_PORT="9095"  # VPC SASL_SSL trong ví dụ

nslookup "$BROKER_HOST"
nc -vz "$BROKER_HOST" "$BROKER_PORT"

# Kiểm tra TLS, không áp cho PLAINTEXT endpoint.
openssl s_client -connect "$BROKER_HOST:$BROKER_PORT" \
  -servername "$BROKER_HOST" -verify_return_error
~~~

TCP test và TLS certificate test **không chứng minh** SASL authentication hay Topic/Group ACL. Với Kafka, phải kiểm tra cả broker hostnames trả về trong metadata, không chỉ một bootstrap endpoint.

### 14.3. Bảng lỗi

| Lỗi / triệu chứng | Nguyên nhân thường thấy | Xử lý |
| --- | --- | --- |
| DNS NXDOMAIN | Sai private endpoint hoặc DNS forwarding | Lấy hostname trực tiếp từ console |
| Connection refused/timeout | Port/VPC/SG/whitelist sai | Sửa network, không đổi password |
| Kafka SSLHandshakeException | Truststore/CA/hostname/protocol sai | TLS config, cert validation |
| Kafka SaslAuthenticationException | Username/password/mechanism sai | Kiểm tra SASL user, secret version |
| Kafka TopicAuthorizationException | Thiếu topic READ/WRITE | Exact Topic ACL |
| Kafka GroupAuthorizationException | Thiếu Group READ | Grant Group READ đúng user |
| Kafka producer idempotence denied | Thiếu IDEMPOTENT_WRITE | Cluster ACL theo version |
| Bootstrap OK, gửi message vẫn timeout | Advertised broker endpoints không route được | DNS + SG tới mọi brokers |
| RocketMQ unauthorized publish | Thiếu TOPIC Publish hoặc có Deny | ACL user và resource |
| RocketMQ unauthorized subscribe | Thiếu TOPIC/GROUP Subscribe | ACL user/group |
| Một số ACK Pods được, một số bị chặn | Source SNAT/IP không đồng nhất | Kiểm tra actual egress |
| Lỗi ngay sau rotation | Client chưa reload credential | Rolling update, revoke old sau verification |
| Message sent but not consumed | Group/subscription/offset/lag sai | Consumer metrics/trace |
| Message processed twice | Retry/ack/commit không idempotent | RDS unique key/outbox |
| Chi phí bất ngờ | Public egress/PrivateLink/retries/logs | Billing itemization |

### 14.4. Những phản ứng cần tránh

- Đổi `SASL_SSL` thành `PLAINTEXT` vì thấy handshake lỗi.
- Tắt certificate validation thay vì sửa CA/hostname.
- Mở `0.0.0.0/0` hoặc mọi cổng để “test nhanh”.
- Cấp RAM FullAccess để chữa Kafka TopicAuthorizationException.
- Cấp wildcard TOPIC/GROUP cho mọi microservices.
- Share broker instance user toàn quyền giữa production và staging.
- Ghi SASL JAAS string cùng password vào Git, SLS hoặc ticket.
- Test DELETE production topic như một negative test.
- Revoke tất cả credentials trước khi triển khai clients mới (trừ emergency containment).
- Retry publish vô hạn gây tăng OPS/duplicate event.

## 15. Tính chi phí và ảnh hưởng độ sẵn sàng của private networking

### 15.1. Các khoản phí cần dự báo

| Hạng mục | Nguồn chi phí |
| --- | --- |
| RocketMQ instance | Edition, throughput/request units, message storage, retention theo billing plan |
| Kafka instance | Edition, partitions/topics, storage, instance traffic theo gói |
| PrivateLink | Private endpoint/processing traffic khi sản phẩm sử dụng |
| Public connectivity | Internet data transfer/endpoint capacity và security exposure |
| VPN/CEN/Express Connect | Cross-VPC/on-premises private network paths |
| TLS | Client/server CPU và certificate lifecycle |
| Observability | CloudMonitor/SLS/ARMS ingestion và retention |
| Secret rotation | Secret storage/operations, rolling deployment |
| DLQ/retries/backlog | Additional operations, retention/storage, compute |
| Multi-env/DR | Staging, prod, disaster recovery instances và standby egress |

**Private không đồng nghĩa miễn phí.** Với một số RocketMQ 5.x private networking qua Alibaba Cloud PrivateLink, tính phí độc lập với broker. Tra đúng **region, instance family, throughput model và billing console** trước khi chọn phương án network.

### 15.2. Bài toán tải qua nhiều consumer groups

Giả sử dữ liệu giả:

~~~text
Input rate                 = 8.000 messages/second
Average payload            = 2 KiB
Raw ingress                = 16.000 KiB/s ≈ 15,625 MiB/s

Three independent groups each receive all messages:
Raw total consume payload  ≈ 3 × 15,625 = 46,875 MiB/s
Aggregate raw transfer     ≈ 62,5 MiB/s
~~~

Chưa tính headers, RPC overhead, broker replication, retries, compression, message count quantization, batch processing và traffic/cost theo nhiều AZ. **Không dùng trực tiếp số MiB/s để suy giá tháng** khi chưa có công thức billing của dịch vụ.

### 15.3. Private endpoint cũng có rủi ro availability

- DNS/routing sai có thể chặn mọi producers dù broker vẫn Running.
- IP whitelist quá hẹp hoặc thiếu một ACK node có thể chặn một phần traffic.
- SASL user bị revoke đột ngột có thể ngắt mọi consumers cùng identity.
- CA/truststore hết hạn có thể khiến TLS handshake fail đồng thời.
- Wildcard ACL Deny có thể vô tình chặn tất cả topics.
- Cross-VPC Peering/CEN/PrivateLink có thể là dependency của SLO.

**Không dùng public PLAINTEXT fallback** làm giải pháp HA cho broker nội bộ. Cần phương án có bảo mật tương đương và được kiến trúc/incident owner phê duyệt.

### 15.4. Tối ưu kết nối

- Producer/consumer clients dùng connection pooling/multiplexing theo SDK; không mở broker connection mới cho mỗi REST call.
- Tận dụng batching/compression khi hợp lý nhưng kiểm tra throughput và message ordering.
- Giới hạn retries và exponential backoff để tránh credential rotation thành retry storm.
- Cập nhật SDK/JDK/TLS ciphers trước khi certificate upgrade.
- Đừng đặt timeout thấp hơn thời gian network/handshake thực dẫn đến reconnect liên tục.
- Kiểm tra data residency và cross-region egress trước khi chuyển broker sang vùng khác.

## 16. Bài thực hành A: RocketMQ 5.x VPC + ACL

### 16.1. Mục tiêu

Trên **RocketMQ 5.x instance test** có VPC endpoint và user authentication/ACL được hỗ trợ, tạo producer chỉ có Publish, consumer chỉ có Subscribe, kiểm tra những truy cập khác **phải bị từ chối**.

| Tài nguyên | Ví dụ |
| --- | --- |
| Region/VPC | Region có RocketMQ 5.x, VPC lab riêng |
| Public access | Disabled |
| Instance | RocketMQ 5.x hỗ trợ ACL |
| Topic | `assignment-submitted-lab`, Normal message |
| Group | `grading-worker-lab` |
| ACL user producer | `lab-submission-pub` |
| ACL user consumer | `lab-grading-sub` |
| Quyền producer | TOPIC exact Publish |
| Quyền consumer | TOPIC exact Subscribe + GROUP exact Subscribe |
| Test data | Fake eventId, không chứa dữ liệu học viên |
| Monitoring | App logs, send receipt, consumer group lag |
| Guardrail | Time/budget cap, approval, cleanup ticket |

### 16.2. Bước A1 — Chọn đúng endpoint và test mạng

1. Tạo hoặc sử dụng instance test được phê duyệt; chọn VPC/vSwitch/SG và tắt public access.
2. Trong **Instance Details → TCP Endpoint**, ghi hostname/port VPC của data plane.
3. Kiểm tra DNS và TCP từ **ECS/ACK/SAE node cùng VPC**, không dùng endpoint OpenAPI quản trị.
4. Xác minh network whitelist/SG theo actual source IP.
5. Kiểm tra TLS mode/SDK version và không tắt certificate validation.
6. Ghi chi phí PrivateLink nếu instance dùng networking model này.

### 16.3. Bước A2 — Tạo ACL users

1. Mở **Access Control** sau khi xác minh feature đã được bật.
2. Tạo user `lab-submission-pub` và `lab-grading-sub`, mật khẩu khác nhau.
3. Grant producer **TOPIC=assignment-submitted-lab / Publish**.
4. Grant consumer **TOPIC=assignment-submitted-lab / Subscribe** và **GROUP=grading-worker-lab / Subscribe**.
5. Không grant wildcard `*`, không dùng instance-wide Intelligent Authentication trong bài test quyền tối thiểu.
6. Đặt secrets bằng môi trường lab được bảo vệ; không paste vào report.
7. Chụp danh sách grants đã redacted cho reviewer.

### 16.4. Bước A3 — Positive tests

- Chạy producer gRPC SDK Java 5.x ở mục 6.2 với user publisher.
- Kiểm tra broker send receipt và message ID.
- Chạy consumer đúng group/topic bằng user consumer có quyền.
- Kiểm tra consumer nhận được event và ACK sau khi xử lý thành công.
- Không in raw credentials/payload nhạy cảm.
- Ghi timestamp, message ID và SDK version.

### 16.5. Bước A4 — Negative tests

| Test | Principal | Operation | Kỳ vọng |
| --- | --- | --- | --- |
| R1 | Publisher | Publish allowed topic | ALLOW |
| R2 | Publisher | Publish other topic | DENY |
| R3 | Publisher | Subscribe allowed topic/group | DENY |
| R4 | Consumer | Subscribe allowed topic/group | ALLOW |
| R5 | Consumer | Publish allowed topic | DENY |
| R6 | Consumer | Subscribe unauthorized group | DENY |
| R7 | Wrong password | Publish | AuthN failure |
| R8 | Correct user from wrong allowlist IP | Connect | Network/ACL deny |
| R9 | Outside VPC without public endpoint | Connect | Network failure |
| R10 | Disabled user | Renew connection/send | AuthN failure |

Một network timeout ở R9 **không chứng minh** topic ACL đúng; test R2/R3/R5/R6 phải chạy từ network path **được phép** để phân biệt AuthZ.

### 16.6. Bước A5 — Lưu evidence

~~~yaml
# Lab report worksheet, không phải RocketMQ config.
labA:
  networkEndpoint: "<redacted-vpc-endpoint>"
  sdk: "rocketmq-client-java"
  positive:
    publisherAllowed: "<measured>"
    consumerAllowed: "<measured>"
  negative:
    unauthorizedTopicDenied: "<measured>"
    unauthorizedGroupDenied: "<measured>"
    wrongPasswordDenied: "<measured>"
    externalNoPublicEndpointDenied: "<measured>"
  audit:
    credentialsLogged: false
    permissionsReviewed: "<reviewer>"
  cleanupApproved: false
~~~

Chỉ đánh dấu pass khi test thực và logs/screenshot phù hợp. Không để `credentialsLogged=false` là giả định nếu chưa review logs.

## 17. Bài thực hành B: Kafka VPC SASL_SSL + ACL

### 17.1. Điều kiện

Dùng **Kafka Professional/Serverless instance test** hỗ trợ ACL, endpoint VPC `SASL_SSL` khi được bật. Ví dụ cơ chế `SCRAM-SHA-256`; có thể chọn `PLAIN` nếu policy/endpoint cho phép và TLS đúng.

| Tài nguyên | Ví dụ |
| --- | --- |
| Kafka endpoint | `<private-host>:9095` từ Endpoint Information |
| security.protocol | `SASL_SSL` |
| sasl.mechanism | `SCRAM-SHA-256` |
| Topic producer | `assignment-submitted-lab` |
| Topic consumer | `assignment-submitted-lab` |
| Consumer group | `learning.staging.grading-worker` |
| Producer ACL | WRITE Topic + IDEMPOTENT_WRITE Cluster khi cần |
| Consumer ACL | READ Topic + READ Group |
| Certificate | CA/truststore validated |
| Network | Private VPC + allowlisted source IP |
| Guardrail | No production topic, budget cap |

### 17.2. Bước B1 — Kiểm tra endpoint

1. Bật ACL theo procedure Kafka phù hợp edition và thử nghiệm trong maintenance window nếu instance đã chạy.
2. Chọn **SASL_SSL VPC endpoint** thực sự hiển thị, không dùng default `PLAINTEXT`.
3. Đọc port/hostname và client protocol; với mapping tài liệu 2026 thường là **9095**.
4. Kiểm tra DNS, TCP và TLS certificate chain từ ECS/ACK/SAE lab.
5. Kiểm tra các advertised brokers có thể resolve/reach từ VPC.
6. Cấu hình CA/truststore theo hướng dẫn, không tắt hostname verification.

### 17.3. Bước B2 — User và grants

1. Tạo SASL user `lab-submission-pub` và `lab-grading-sub`.
2. Grant producer WRITE topic, và nếu `enable.idempotence=true` cần Cluster IDEMPOTENT_WRITE.
3. Grant consumer READ topic và READ group.
4. Không dùng default superuser toàn topic hoặc wildcard permissions.
5. Kiểm tra các existing users/clients sau thay đổi ACL mode.
6. Lưu secret đúng scope và khai báo group ID trong app.

### 17.4. Bước B3 — Run Java clients

- Chạy `SecureProducerLab` ở mục 8.3 trong VPC.
- Chạy `SecureConsumerLab` ở mục 8.4 với group đã được cấp quyền.
- Xem producer ACK, consumer offsets, lag và logs.
- Với consumer manual commit, chỉ commit sau xử lý/verify.
- Kiểm tra không in Kafka properties có password.

### 17.5. Bước B4 — Negative tests

| Test | Mô phỏng | Kỳ vọng |
| --- | --- | --- |
| K1 | Kafka `security.protocol=PLAINTEXT` tới port 9095 | Protocol/TLS error |
| K2 | Wrong SASL password | SaslAuthenticationException |
| K3 | SASL user chưa có Topic WRITE | TopicAuthorizationException |
| K4 | Consumer có Topic READ nhưng thiếu Group READ | GroupAuthorizationException |
| K5 | Producer bật idempotence mà thiếu Cluster grant | Authorization error theo SDK |
| K6 | SASL user cố đọc topic khác | TopicAuthorizationException |
| K7 | SSL truststore/CA sai | TLSHandshake/PKIX error |
| K8 | Source IP không nằm trong allowlist | Network/ACL deny |
| K9 | Bootstrap reach được nhưng one broker unreachable | Metadata/connect timeout |
| K10 | Kafka ACL disabled trong lab VPC default endpoint | Chứng minh nguy cơ thiếu broker AuthN, không dùng production |

Không nên thực hiện K10 bằng cách tắt ACL trên instance đang phục vụ dịch vụ khác; thiết lập môi trường **riêng biệt** chỉ để đối chiếu security posture.

### 17.6. Bước B5 — Kết quả đánh giá

~~~yaml
labB:
  edition: "<Kafka Professional or Serverless>"
  endpointType: "VPC SSL"
  securityProtocol: "SASL_SSL"
  mechanism: "SCRAM-SHA-256"
  authorization:
    topicWritePositive: "<pass/fail>"
    topicReadPositive: "<pass/fail>"
    groupReadNegative: "<pass/fail>"
    otherTopicNegative: "<pass/fail>"
  transport:
    tlsCertificateVerified: "<pass/fail>"
    privateDnsVerified: "<pass/fail>"
  operations:
    lagMeasured: "<value>"
    clientErrorsCaptured: true
  cleanupApproved: false
~~~

Chỉ báo kết quả khi đã kiểm thử, đừng điền `pass` giả định. Nếu Standard Edition không hỗ trợ ACL, không cố diễn dịch `AliyunKafkaFullAccess` thành SASL topic-level permission.

## 18. Bài thực hành C: Broker → EventBridge → SMQ/MNS

### 18.1. Kịch bản

Một event `GradeComputed` từ grading worker được chuyển đến EventBridge để định tuyến vào một SMQ/MNS queue phục vụ notification. Có **ít nhất ba trust boundaries**:

1. Grading worker → RocketMQ/Kafka topic: broker ACL.
2. EventBridge custom event bus/source: IAM/RAM, source identity, rule/target permissions.
3. EventBridge → SMQ/MNS queue: service role/cross-service authorization và queue API policy theo khả năng đích.

### 18.2. Sơ đồ

~~~mermaid
sequenceDiagram
    participant W as Grading worker
    participant B as Message Broker
    participant EB as EventBridge
    participant Q as SMQ Queue
    participant N as Notification worker
    W->>B: Publish grade-computed event via ACL
    B-->>W: Broker ACK
    EB->>B: Read event as authorized event source
    B-->>EB: Event
    EB->>EB: Match filter and authorized routing rule
    EB->>Q: Send queue message using service authorization
    Q->>N: Receive / pull by authorized consumer
    N->>N: Validate eventId, tenant, schema, deduplicate
    N->>Q: ACK/delete after processing
~~~

**Đường tích hợp phụ thuộc đúng provider/target trong EventBridge**. Không coi sơ đồ là một API recipe tự động áp dụng cho mọi region hoặc instance.

### 18.3. Các bước lab an toàn

1. Tạo broker test, topic/group test và worker principal theo ACL.
2. Tạo EventBridge custom event bus/source và rule trong region hỗ trợ.
3. Tạo SMQ queue test với RAM/service permissions theo tài liệu.
4. Dùng **service-linked role**/authorized identity phù hợp để EventBridge truy cập nguồn/đích, không đưa credential root vào event payload.
5. Đặt event pattern chỉ nhận `GradeComputed` với schema/version được hỗ trợ.
6. Publish một event giả từ worker đã được cấp quyền.
7. Kiểm tra EventBridge matched rule, SMQ nhận event, worker xử lý idempotently.
8. Chạy negative test: producer không thuộc ACL bị DENY; event không match rule không tới queue; target permission bị thu hồi trong lab phải tạo lỗi routing có alert.
9. Ghi logs theo correlationId và eventId; không chứa điểm học viên thật.
10. Khôi phục policy test, ngừng/remove resources sau approval và kiểm tra chi phí.

### 18.4. Ngăn "Confused Deputy"

Một service có quyền gọi EventBridge/queue rộng hơn cần cẩn thận không bị thao túng để gửi sự kiện đến target của tenant khác:

- Restrict source event bus và target ARNs/resource scopes.
- Validate schema và tenant ID trước gửi.
- Không lấy arbitrary destination topic/queue từ client payload.
- Restrict who can create/edit EventBridge rules.
- Audit changes và keep event target allowlist.
- Consumer check tenant-level authorization/data protection độc lập.

### 18.5. Kết quả cần kiểm chứng

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Correct broker ACL user sends event | Message accepted |
| Wrong broker ACL user | Send denied |
| EventBridge source permission missing | Source delivery failure, event not silently treated success |
| Rule matches event | Message routed to target queue |
| Rule does not match event | No target delivery |
| Wrong target service permission | Target delivery failure with alert/retry handling |
| SMQ consumer insufficient permissions | Receive/delete denied |
| Duplicate delivered event | Idempotency rejects repeated business effect |

Phải kiểm tra retries, DLQ/dead-letter target và duplicate-handling theo **chính sách từng dịch vụ**, không giả định toàn bộ chain exactly-once.

## 19. Threat modeling, security review và thay đổi production

### 19.1. Các đường tấn công điển hình

| Threat | Đường tấn công | Control phù hợp |
| --- | --- | --- |
| Broker exposed public | Endpoint public + whitelist rộng | VPC-only, approved IP whitelist, TLS |
| Credential leaked | Secret commit/log hoặc shared password | Secret store, rotation, per-app ACL user |
| Lateral movement | Một ECS/Pod trong VPC truy cập broker của team khác | Topic ACL, SG egress, network policy |
| Producer spoofing | Service có broker Publish gửi event giả | Business authz, schema, producer ownership |
| Consumer exfiltration | ACL user được Subscribe quá nhiều topics | Topic/Group READ least privilege |
| Event poisoning | Authorized but compromised producer gửi payload độc hại | Schema validation, size limits, DLQ |
| Offset sabotage | Unauthorized group access làm ảnh hưởng consumption | Group ACL và group naming |
| Resource destruction | RAM role rộng có thể xóa topic/group | Scoped RAM, approval, backups |
| Replay/duplicate | Retried events gây double grade/email | Idempotency, outbox, dedup key |
| Cost abuse | Flood messages từ compromised producer | Rate quota, alerts, per-service budgets |
| Data exposure via logs | Payload/certs/password lưu trong SLS | Redaction, retention, log ACL |
| Cross-service confused deputy | EventBridge rule target không bị giới hạn | Target resource allowlist/RAM scope |

### 19.2. Phê duyệt một thay đổi endpoint hoặc ACL

Trước production change:

1. Xác nhận instance/region/edition và exact broker protocol.
2. Chụp endpoint/port/VPC/SG/allowlist configuration.
3. Lấy permission matrix hiện tại và principals đang dùng.
4. Đánh giá impact tới publishers, consumers, group offsets và secret lifecycle.
5. Tạo grant mới theo **least privilege**, test từ staging.
6. Thực hiện rolling deploy clients/secret update.
7. Chỉ sau khi có successful metrics mới revoke old grants.
8. Theo dõi auth failures, consumer lag, 5xx và DLQ.
9. Chuẩn bị rollback không hạ cấp TLS hoặc mở public endpoint.
10. Ghi change ticket, approval, audit evidence và chi phí.

Đối với incident thật, **revoke ngay** khi cần containment và chấp nhận ảnh hưởng availability theo phê duyệt incident owner; dual-rollout là lựa chọn cho planned rotation, không phải quy tắc cản trở ứng cứu.

### 19.3. Runbook rollback

| Loại thay đổi | Phương án rollback | Hạn chế |
| --- | --- | --- |
| Sai SG/whitelist | Khôi phục CIDR/route đã phê duyệt | Đừng mở mọi IP |
| Sai Kafka SASL endpoint | Đổi về endpoint đúng sau khi đối chiếu TLS/ACL | Không fallback PLAINTEXT production |
| Sai Topic/Group ACL | Reapply previous scoped rules | Có thể vẫn cần rolling client reconnect |
| Rotate password lỗi | Rollback secret **nếu user cũ còn an toàn** | Nếu compromise, tuyệt đối không bật credential bị lộ |
| Enable ACL trên Kafka | Sửa clients/permissions theo rollout plan | Tắt ACL có thể giảm security, cần approval |
| DNS/PrivateLink issue | Khôi phục network config/private route | Có thể thêm phí/route propagation |
| EventBridge target permission | Restore scoped role/grant | Audit và replay event failures |
| Unauthorized event injection | Disable principal/quarantine/reconcile | Không tự xóa business events chưa điều tra |

## 20. Các hiểu nhầm thường gặp

**“Broker ở VPC là đủ an toàn.”** Sai. Cần identity, ACL, TLS và payload validation theo rủi ro.

**“VPC endpoint và private API endpoint giống nhau.”** Không. Broker data plane và OpenAPI quản trị có thể khác hostname/protocol/identity.

**“RAM FullAccess sẽ sửa Kafka GroupAuthorizationException.”** Không. Đây là broker data-plane ACL trên consumer group.

**“RocketMQ 4.x và 5.x dùng một kiểu credential.”** Không. 4.x/ONS và 5.x gRPC có đường xác thực khác, không copy AccessKey từ mẫu cũ.

**“RocketMQ instance username chỉ có quyền trên một topic.”** Với Intelligent Authentication, credential mặc định có thể **toàn quyền topics/groups** của instance.

**“Đã bật ACL user thì không phải grant gì thêm.”** User mới tạo có thể không có bất kỳ grant nào; cần quyền TOPIC/GROUP.

**“Deny bị Allow khác ghi đè.”** Trong RocketMQ ACL, Deny trên cùng resource ưu tiên theo tài liệu.

**“Authentication-free in VPCs là bắt buộc.”** Không; thường tắt mặc định. Chỉ cân nhắc theo security architecture.

**“Mở socket/port thành công chứng minh broker authorization pass.”** Không. TCP/TLS/AuthN/AuthZ là các bước khác nhau.

**“Kafka VPC port 9092 được SASL bảo vệ.”** Không theo endpoint comparison: default VPC 9092 là PLAINTEXT không AuthN.

**“SASL_PLAINTEXT nghĩa là traffic được mã hóa.”** Không; SASL AuthN không đồng nghĩa TLS.

**“SASL_SSL đồng nghĩa mTLS client certificate.”** Không; đây là SASL trên TLS, không mặc nhiên mutual TLS.

**“Kafka Standard hỗ trợ cùng ACL như Professional.”** Tài liệu 2026 ghi Standard không hỗ trợ ACL feature.

**“Bật Kafka ACL không ảnh hưởng user mặc định.”** Theo docs, sau khi bật ACL, quyền default SASL user trở nên không còn hợp lệ.

**“Kafka consumer chỉ cần Topic READ.”** Còn cần **Group READ** khi ACL bật.

**“Producer dùng idempotence không cần cluster grants.”** Kafka ACL version phù hợp có thể yêu cầu IDEMPOTENT_WRITE.

**“Một Kafka bootstrap endpoint reach được thì toàn broker hoạt động.”** Client có thể còn kết nối advertised brokers khác; DNS/SG phải đầy đủ.

**“TLS handshake fail thì disable hostname verification.”** Không; phải sửa CA, hostname, JDK TLS config.

**“Password ở biến môi trường chắc chắn không thể lộ.”** Không. Runtime/log/process/debug quyền cao có thể đọc được; cần secret lifecycle.

**“Thay RAM role sẽ rotate Kafka SASL password.”** Không, hai identity stores khác nhau.

**“Gửi message ACK nghĩa là consumer đã chấm điểm.”** Không; ACK chỉ chứng minh broker nhận theo protocol.

**“At-least-once không bao giờ tạo duplicates.”** Sai; handler cần idempotency.

**“EventBridge dùng Kafka Topic ACL.”** Không; EventBridge có bus/rule/target và IAM/service permission riêng.

**“SMQ/MNS nhận queue message theo SASL user Kafka.”** Không, đây là service API/RAM/signature model.

**“PrivateLink luôn miễn phí và endpoint IP luôn cố định.”** Không. Chi phí/endpoint lifecycle phụ thuộc dịch vụ.

**“Có ACL thì không cần kiểm tra nội dung event.”** Không. Broker cấp quyền gửi message, không thực thi business authorization.

## 21. Checklist triển khai production

### 21.1. Endpoint, mạng và TLS

- [ ] Xác định exact product/instance edition/version/region và SDK protocol.
- [ ] Dùng **broker data-plane endpoint** từ instance details, không nhầm OpenAPI endpoint.
- [ ] Bật **VPC-only** cho workloads nội bộ, public access disabled nếu không cần.
- [ ] Network path tới toàn bộ broker endpoints/advertised addresses hoạt động.
- [ ] VPC/vSwitch/route, peering/CEN/PrivateLink và DNS resolution được xác minh.
- [ ] Security Group/allowlist hạn chế source IP/CIDR thật sau NAT.
- [ ] Không có wildcard public ingress không được duyệt.
- [ ] Kafka chọn đúng endpoint 9092/9094/9095/9093 theo cấu hình thật.
- [ ] Kafka VPC cần cả AuthN/TLS thì chọn `SASL_SSL` khi được hỗ trợ.
- [ ] RocketMQ Java 5.x gRPC đúng version, TLS được kiểm chứng.
- [ ] TLS CA/truststore và hostname validation không bị tắt tùy tiện.
- [ ] Có cảnh báo certificate expiry, DNS/connect failures và PrivateLink dependency.

### 21.2. Identity, ACL và secrets

- [ ] RAM control plane và broker data-plane rights phân tách.
- [ ] Producer/consumer mỗi service có riêng credentials và owner.
- [ ] RocketMQ ACL topic Publish/Subscribe và group Subscribe đúng scope.
- [ ] Kafka SASL Topic WRITE/READ, Group READ và Cluster IDEMPOTENT_WRITE nếu cần.
- [ ] Không sử dụng default instance credential/wildcard rights làm phương án thường trực.
- [ ] Deny/Allow precedence, prefix matching và source IP ACL được review.
- [ ] User mới được tạo đã cấp đủ grants, không vô tình cấp cả instance.
- [ ] Secrets được lưu ở store phù hợp, không hard-code Git/logs.
- [ ] Có rotation/revoke runbook, client reload/restart plan và access review định kỳ.
- [ ] Emergency revoke có thông báo và đánh giá consumer lag/data risk.
- [ ] MNS/EventBridge IAM/service authorizations được cấu hình riêng cho từng hop.
- [ ] Audit trails ghi change approvals, resource owner và timestamps.

### 21.3. Reliability, monitoring và chi phí

- [ ] Message schemas/versions, tenant authorization và payload size được validate.
- [ ] Producer publish retries có giới hạn, không tạo storm.
- [ ] Consumer ACK/commit sau business processing an toàn.
- [ ] Idempotency key và transactional outbox/reconciliation có khi cần.
- [ ] DLQ/quarantine có quyền hạn, retention và replay audit.
- [ ] Monitoring có AuthN failure, AuthZ failure, producer error, consumer lag, DLQ.
- [ ] Logs redacted, không lộ password, SASL config hay PII.
- [ ] Positive/negative tests từ đúng VPC và đúng principal đã chạy.
- [ ] Có capacity dự toán cho retries, groups fan-out và network throughput.
- [ ] PrivateLink/Internet/VPN/monitoring fees đã được kiểm tra.
- [ ] DR/rollback không dựa vào bypass TLS/ACL.
- [ ] Cleanup tài nguyên lab được duyệt, không làm ảnh hưởng production.

## 22. Câu hỏi tự đánh giá

1. Tại sao VPC endpoint chưa đủ để bảo vệ broker?
2. Phân biệt AuthN, AuthZ và TLS.
3. Vì sao broker endpoint khác OpenAPI endpoint?
4. RAM policy khác RocketMQ 5.x ACL ở đâu?
5. RocketMQ 4.x AccessKey và 5.x username/password khác gì?
6. Intelligent Authentication có nhược điểm nào khi nhiều services dùng chung instance?
7. Vì sao ACL user mới có thể chưa publish/subscribe được?
8. Với RocketMQ, producer cần action gì và consumer cần những resource types nào?
9. Deny và Allow trùng resource được ưu tiên thế nào?
10. Authentication-free in VPCs đem lại tiện ích và rủi ro gì?
11. Kafka 9092, 9094, 9095 và 9093 khác nhau ở bảo mật thế nào?
12. SASL_PLAINTEXT có mã hóa traffic không?
13. SASL_SSL có tự biến client identity thành mTLS certificate identity không?
14. Vì sao Kafka Standard Edition không nên được đánh giá bằng same ACL requirements như Professional/Serverless?
15. Kafka consumer có Topic READ nhưng vẫn `GroupAuthorizationException` vì sao?
16. Kafka idempotent producer có thể cần permission gì?
17. Vì sao Kafka client bootstrap thành công nhưng publish vẫn timeout?
18. Lỗi TLS certificate cần xử lý ở đâu, không nên xử lý bằng cách gì?
19. Nên tổ chức secret rotation như thế nào để hạn chế downtime?
20. Revoke user có thể ảnh hưởng consumer lag thế nào?
21. Vì sao message broker ACL không bảo đảm event hợp lệ nghiệp vụ?
22. At-least-once delivery tạo rủi ro nào cho chấm điểm?
23. SMQ/MNS và EventBridge dùng cơ chế identity nào thay vì Kafka SASL?
24. Vì sao PrivateLink có thể làm chi phí private messaging tăng?
25. Negative test network bị từ chối có chứng minh topic ACL đúng không?
26. Những metric nào thể hiện một security change làm ngắt service?
27. Khi nào cần phân quyền khác nhau giữa topic và consumer group?
28. Wildcard/prefix ACL có rủi ro gì khi thêm topic mới?
29. Trong incident credential leak, nên ưu tiên điều gì thay planned rotation thông thường?
30. Bằng chứng gì phải có trước khi kết luận endpoint riêng và broker ACL đã an toàn?

**Gợi ý:** (1) Còn lateral movement/compromised workloads. (2) Ai, được làm gì, kênh mã hóa. (3) Protocol/identity và mục đích khác. (4) Quản trị cloud vs data plane send/receive. (5) Version và credential model khác. (6) Credential toàn quyền rộng. (7) Chưa grant. (8) Publish TOPIC; Subscribe TOPIC/GROUP. (9) Deny ưu tiên. (10) Dễ kết nối nhưng khó phân biệt client. (11) VPC no-auth/no-TLS, VPC SASL no-TLS, VPC SASL_SSL, Internet SASL_SSL. (12) Không. (13) Không. (14) Standard thiếu ACL feature. (15) Thiếu Group READ. (16) IDEMPOTENT_WRITE. (17) Advertised broker unreachable. (18) CA/hostname/truststore; không tắt verification. (19) Dual user, deploy, verify, revoke old. (20) Disconnections và backlog. (21) Không biết tenant/business semantics. (22) Duplicate side effects. (23) RAM/service authorization/signature. (24) Endpoint/processing fee. (25) Không. (26) AuthN/AuthZ errors, lag, p99, 5xx, DLQ. (27) Đảm bảo consumer chỉ dùng group của mình. (28) Grant mở rộng âm thầm. (29) Containment, revoke, review impact. (30) Tests positive/negative mỗi tầng, monitoring, audit, secret management và security review.

## 23. Tài liệu chính thức và nguồn tham khảo

Tài liệu được đối chiếu theo phiên bản public năm **2026**. Trước khi áp dụng, kiểm tra lại **region, instance edition, product generation, SDK version và console feature availability**; nhiều tính năng bảo mật có thể thay đổi theo rollout.

### 23.1. ApsaraMQ for RocketMQ 5.x

- [RocketMQ: Access control overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/access-control-overview) — RAM control plane, whitelist và broker ACL.
- [RocketMQ: User authentication](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/user-identification) — Intelligent/ACL user, TOPIC/GROUP grants, Deny precedence; cập nhật 20/10/2026.
- [RocketMQ: Configure IP address whitelist](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/ip-whitelist) — VPC/Internet client allowlist; cập nhật 09/07/2026.
- [RocketMQ: Manage instances](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-instances) — VPC/vSwitch, public endpoint, PrivateLink và SG port examples.
- [RocketMQ: Create resources](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/getting-started/step-2-create-resources) — instance endpoint và credentials.
- [RocketMQ: Custom RAM policies](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/policies-and-examples) — RAM actions, resources và khác biệt ACL; cập nhật 09/07/2026.
- [RocketMQ: SDK version guide](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) — Java 5.x gRPC and Spring Boot starter; cập nhật 27/08/2026.
- [RocketMQ: Normal messages Java examples](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — gRPC Producer/Consumer, client configuration.
- [RocketMQ: Message storage encryption](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/message-storage-encryption) — TLS client behavior by SDK version.
- [RocketMQ: Troubleshooting](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/troubleshooting) — broker credential, message errors, protocol/version differences.

### 23.2. ApsaraMQ for Kafka

- [Kafka: Endpoints and protocols](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-among-endpoints) — 9092/9093/9094/9095, SASL, TLS; cập nhật 11/03/2026.
- [Kafka: View endpoints](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/view-endpoints) — endpoint domain names và legacy broker IP migration.
- [Kafka: Enable ACL](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/enable-the-acl-feature) — edition availability, source IP, Topic/Group/Cluster permissions; cập nhật 21/09/2026.
- [Kafka: Use ACL for access control](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/security-and-compliance/untitled-document-1689562840615) — grant Topic/Group/Transactional ID/IDEMPOTENT_WRITE và user lifecycle.
- [Kafka: Connect clients by endpoint](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/developer-reference/use-the-sdk-for-java-to-connect-to-the-default-endpoint-to-send-and-receive-messages) — Java security config, SASL/SSL users.
- [Kafka: SDK overview](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/developer-reference/sdk-overview) — supported clients and endpoint selection.

### 23.3. SMQ/MNS và EventBridge

- [SMQ/MNS: Public endpoint access control](https://www.alibabacloud.com/help/en/mns/user-guide/access-control) — disable public endpoint hoặc IP allowlist; cập nhật 21/09/2026.
- [EventBridge: Activate and grant RAM permissions](https://www.alibabacloud.com/help/en/eventbridge/getting-started/activate-eventbridge-and-grant-permissions-to-a-ram-user) — RAM/service permissions; cập nhật 28/08/2026.
- [EventBridge: Event source overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-source-overview) — cloud service/custom source, HTTP webhook và event routing.
- [EventBridge: Connect custom event source](https://www.alibabacloud.com/help/en/eventbridge/getting-started/connect-a-custom-event-source-to-eventbridge) — bus/rule/target integration.
- [EventBridge: Publish an event](https://www.alibabacloud.com/help/en/eventbridge/user-guide/publish-an-event) — console custom bus publish workflow.

### 23.4. Java và Spring

- [Apache Kafka: Security documentation](https://kafka.apache.org/documentation/#security) — SSL/SASL/ACL semantics.
- [Apache Kafka Java client configuration](https://kafka.apache.org/documentation/#producerconfigs) — producer idempotence/retries/transport settings.
- [Spring Kafka Reference](https://docs.spring.io/spring-kafka/reference/) — producer/consumer configuration, acknowledgments and error handling.

**Kết luận:** Một **endpoint riêng** chỉ bảo vệ đường đi mạng đến broker; để hệ thống nhắn tin Alibaba Cloud an toàn còn cần **TLS**, **broker AuthN**, **topic/group AuthZ**, **RAM control-plane least privilege**, secret rotation, event/schema validation và kiểm thử denial ở đúng tầng. Với RocketMQ 5.x hãy phân biệt Intelligent Authentication và ACL user, với Kafka hãy chọn SASL_SSL endpoint cùng Topic/Group ACL phù hợp edition. SMQ/MNS và EventBridge lại có cơ chế RAM/service authorization riêng. Vận hành an toàn dựa trên việc đo lường kết nối, ACL failures, consumer lag, retries, tính đúng đắn nghiệp vụ và tổng chi phí trong suốt vòng đời kiến trúc event-driven trên Alibaba Cloud.
