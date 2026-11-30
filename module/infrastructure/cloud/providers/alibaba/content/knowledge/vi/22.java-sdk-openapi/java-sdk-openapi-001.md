# Chọn SDK Java theo sản phẩm và phiên bản API trên Alibaba Cloud

## 1. Bối cảnh: một ứng dụng Java phải gọi nhiều loại dịch vụ cloud

Một nhóm phát triển nền tảng học trực tuyến triển khai ứng dụng **Spring Boot** trên **Elastic Compute Service (ECS)** hoặc **Container Service for Kubernetes (ACK)**. Ứng dụng cần tự động hóa nhiều thao tác:

- Liệt kê ECS instances để hiển thị trạng thái môi trường học.
- Tạo hoặc cập nhật cấu hình **VPC, vSwitch, Security Group** theo quy trình được phê duyệt.
- Đọc/ghi tài liệu học viên vào **Object Storage Service (OSS)**.
- Dùng **ApsaraDB RDS/PolarDB** lưu dữ liệu giao dịch.
- Gửi sự kiện qua **ApsaraMQ for RocketMQ/Kafka/RabbitMQ**.
- Gọi **Function Compute** để quản lý functions và các API điều phối.
- Thu metric, traces/logs phục vụ **CloudMonitor/Simple Log Service**.
- Quản quyền RAM, credential rotation, endpoint, quota và chi phí theo từng vùng.

Một lỗi chọn thư viện tưởng chừng đơn giản có thể khiến toàn bộ hệ thống không chạy: developer thêm **SDK V1.0** của ECS, sao chép code **SDK V2.0**; dùng gói **OSS V1** với class **OSS V2**; lấy **API version 2014-05-26** làm **Maven version**; hoặc dùng **management OpenAPI client** để thay cho **data-plane messaging client**.

**Bài học “Chọn SDK Java theo sản phẩm và phiên bản API”** nằm trong chương **SDK và OpenAPI cho Java** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung kết hợp việc lập trình Java với kiến trúc Alibaba Cloud an toàn, mở rộng được, quan sát được và kiểm soát chi phí; phù hợp cho người học triển khai các dịch vụ trên ECS/ACK, OSS, RDS, container và serverless.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Alibaba Cloud OpenAPI, API version, SDK generation, Maven artifact version, endpoint và SDK protocol**.
2. Xác định đúng **SDK family** theo thao tác: control plane, object storage data plane, messaging client, database JDBC, event-driven, service integration.
3. Tìm chính xác **Product → API Version → API Operation → Java SDK V2.0 → Maven coordinates** bằng **OpenAPI Explorer/SDK Center**.
4. Đọc tên package như **com.aliyun.ecs20140526** hoặc **com.aliyun.fc20230330** mà không hiểu sai dãy số là version thư viện.
5. Phân biệt **Classic Java SDK V1.0**, **Darabonba/OpenAPI SDK V2.0** và các SDK sản phẩm độc lập như **OSS Java SDK V2** hoặc **RocketMQ gRPC**.
6. Khởi tạo client V2.0 với **Credentials provider**, lựa chọn RAM/STS/instance role/OIDC phù hợp; tránh lưu AccessKey tĩnh trong mã.
7. Thiết lập đúng **RegionId, Endpoint, network, TLS, timeout, retry, request options**.
8. Xử lý **API exceptions, request IDs, pagination, idempotency, rate limits, eventual consistency** khi lập trình cloud automation.
9. Tổ chức dependency Maven/Gradle tránh xung đột **Tea runtime** hoặc trộn nhầm API models giữa các bản.
10. Thực hành mã Java đọc ECS, OSS và đánh giá SDK RocketMQ, kiểm chứng quyền tối thiểu và chi phí.
11. Có quy trình cập nhật SDK/API version và bảo vệ production khỏi migration không được kiểm thử.

### 1.2. Phạm vi và giả định

- Các ví dụ chọn SDK được đối chiếu với tài liệu Alibaba Cloud có hiệu lực tới **29/11/2026**. Phiên bản gói và khả năng hỗ trợ có thể thay đổi: luôn xem **SDK Center**, release notes và Maven Central trước khi triển khai.
- Bài tập **ưu tiên read-only APIs** để tránh vô tình tạo ECS/RDS/VPC tính phí. Việc tạo/xóa tài nguyên chỉ là phần thiết kế hoặc thực hành khi có sandbox/budget và quyền phê duyệt.
- **Java SDK V2.0** trong tài liệu SDK chung nghĩa là **thế hệ SDK OpenAPI**; **OSS Java SDK V2** là **SDK riêng của OSS**; **RocketMQ 5.x SDK** là thế hệ client **message protocol**. Không được đồng nhất ba chữ “V2/5.x” này.
- Mẫu code Java được đánh dấu rõ **compile-oriented** hay **pseudocode**. Code có placeholder phải được thay bằng giá trị thực và thử trên sandbox có quyền.
- Không thực hiện Content QA chuyên môn STEP 6 trong giai đoạn biên soạn; nội dung là tài liệu kiến thức cho bước QA sau đó.

## 2. Tám trục lựa chọn SDK thường bị nhầm lẫn

Khi nhìn một tài liệu Java gọi ECS, có thể xuất hiện đồng thời:

| Trục | Ví dụ | Nó trả lời câu hỏi gì? |
|---|---|---|
| **Product** | ECS | Gọi dịch vụ nào? |
| **OpenAPI API Version** | **2014-05-26** | Hợp đồng operation/models của product là đời nào? |
| **API Operation** | DescribeInstances | Thực hiện hành động gì? |
| **SDK generation** | **V2.0 (Darabonba)** | Dùng thư viện nền tảng nào để gọi OpenAPI? |
| **Maven artifact version** | **5.3.0** của ecs20140526 (ví dụ tài liệu 04/2026) | Bản release của thư viện được cài? |
| **Java runtime version** | JDK 17/21 hoặc Java 8+ theo support matrix | Ứng dụng chạy trên JDK nào? |
| **SDK transport/protocol** | HTTPS RPC/ROA, gRPC, Kafka protocol, AMQP | Giao thức giao tiếp của client là gì? |
| **Region + Endpoint** | cn-hangzhou + ecs.cn-hangzhou.aliyuncs.com | Request được gửi tới đâu? |

Tài liệu chính thức **SDK Version Support Matrix (09/2026)** khuyến nghị **SDK V2.0** cho dự án mới; Java V2.0 ở giai đoạn **GA**, tối thiểu Java 8. Alibaba Cloud vẫn có SDK V1.0 cho các hệ thống cũ, nhưng khuyến nghị không khởi tạo dự án mới bằng V1.0.

### 2.1. Trường hợp ECS cụ thể

~~~text
Product             ECS
API version         2014-05-26
API operation       DescribeInstances
SDK generation      Alibaba Cloud SDK V2.0
Maven coordinates   com.aliyun:ecs20140526:5.3.0
Java package        com.aliyun.ecs20140526
Client              com.aliyun.ecs20140526.Client
Request             DescribeInstancesRequest
Response            DescribeInstancesResponse
Example region      cn-hangzhou
Example endpoint    ecs.cn-hangzhou.aliyuncs.com
~~~

**Số 20140526 là mã hóa API version**, không phải thư viện SDK phát hành ngày đó hay Maven version. **5.3.0 là phiên bản thư viện**, không phải ngày API. Việc Maven artifact được phát hành mới không có nghĩa **DescribeInstances** đã đổi API version. Và ngược lại, một dịch vụ có API version mới không buộc tất cả applications đổi ngay nếu version cũ còn được hỗ trợ.

### 2.2. Đọc các tầng phụ thuộc

~~~mermaid
flowchart TD
    APP["Spring Boot app"] --> SDK["ECS Java OpenAPI SDK V2.0\ncom.aliyun:ecs20140526"]
    SDK --> TEA["Darabonba / Tea runtime\ntea-openapi + tea-util"]
    TEA --> CRED["Credentials provider\nRAM role / STS / OIDC"]
    SDK --> HTTPS["HTTPS request\nSignature + Endpoint + Region"]
    HTTPS --> API["ECS OpenAPI\n2014-05-26 DescribeInstances"]
    API --> ECS["ECS control plane\nresources"]
~~~

Code Java không tự gửi HTTP request ký bằng cách tự build chuỗi canonical nếu SDK đã sinh mã hỗ trợ. **SDK quản request/response, signature, serialization và cơ chế runtime** theo implementation hiện hành; ứng dụng vẫn chịu trách nhiệm **chọn đúng operation, quyền, input, retry và kiểm soát tác động**.

## 3. Chọn đúng loại SDK trước khi chọn phiên bản

Không có một Java SDK duy nhất điều khiển mọi chức năng Alibaba Cloud theo cùng package.

### 3.1. Control plane, data plane và integration layer

| Nhu cầu | Nơi thực thi | SDK phù hợp |
|---|---|---|
| Liệt kê/tạo ECS, VPC, Security Group | **Control plane** | **Alibaba Cloud SDK V2.0** theo product/API version |
| Tạo/cập nhật config RDS instance | **Control plane** | RDS OpenAPI SDK tương ứng |
| SELECT/INSERT dữ liệu SQL trong RDS | **Database data plane** | **JDBC/MySQL driver, Spring Data/JPA** |
| Tải object lên/xuống OSS | **Object storage data plane** | **OSS Java SDK V2** hoặc SDK OSS được tài liệu version hỗ trợ |
| Tạo hoặc quản lý OSS bucket qua OSS data APIs | **OSS product SDK** | OSS Java SDK V2; kiểm tra API/endpoint/quyền |
| Gửi/nhận RocketMQ message | **Messaging data plane** | **Apache RocketMQ 5.x gRPC Java client** nếu instance hỗ trợ |
| Tạo RocketMQ topic/group qua Console/OpenAPI | **Control plane** | **ApsaraMQ OpenAPI SDK V2.0** của đúng product version |
| Kafka producer/consumer | **Kafka protocol data plane** | **org.apache.kafka:kafka-clients** + auth cho instance |
| RabbitMQ producer/consumer | **AMQP data plane** | **RabbitMQ Java client** |
| Triển khai Function Compute function | **Control plane** | **com.aliyun:fc20230330** (theo tài liệu 2026) |
| Chạy Function Compute function | **Invocation plane** | SDK/API/protocol cụ thể hoặc event trigger |
| Điều phối CloudFlow executions | **Workflow control plane** | OpenAPI SDK đúng CloudFlow version hoặc tích hợp theo tài liệu |
| Truy vấn/đọc logs | **Observability data plane** | SLS product SDK phù hợp và OpenAPI cho quản trị |
| Gọi API Gateway bảo vệ business endpoints | **Application API** | HTTP client/WebClient/OpenFeign theo contract API |
| Quản quyền RAM/STS | **Identity control plane** | RAM/STS OpenAPI hoặc credentials tool cho assume-role |

**Phân biệt thao tác:** “Muốn đọc dữ liệu RDS” không có nghĩa “thêm com.aliyun:rds... để query bảng”. OpenAPI của RDS quản lý instance, backup, security groups, account/parameter, **không thay JDBC**. Tương tự, OpenAPI của RocketMQ dùng để quản topic/group/instance **không thay producer/consumer gRPC**.

### 3.2. Luồng quyết định

~~~mermaid
flowchart TD
    REQ["Java code cần làm gì?"] --> Q{"Có tác động quản trị tài nguyên cloud?"}
    Q -->|Có| API["Mở OpenAPI Explorer\nchọn Product + API Version + Operation"]
    API --> V2["Ưu tiên Java SDK V2.0\nkiểm tra artifact và SDK compatibility"]
    Q -->|Không| TYPE{"Tác vụ data plane gì?"}
    TYPE -->|OSS objects| OSS["OSS Java SDK V2"]
    TYPE -->|RDS SQL| JDBC["JDBC/ORM driver"]
    TYPE -->|RocketMQ| MQ["RocketMQ 5.x gRPC or compatible client"]
    TYPE -->|Kafka/RabbitMQ| PROTO["Kafka client / AMQP client"]
    TYPE -->|HTTP business API| HTTP["HTTP client theo service contract"]
    V2 --> VERIFY["Credentials, Endpoint, RAM, version pinning, tests"]
    OSS --> VERIFY
    JDBC --> VERIFY
    MQ --> VERIFY
    PROTO --> VERIFY
    HTTP --> VERIFY
~~~

### 3.3. Các câu hỏi phải trả lời trước khi thêm dependency

1. Tác vụ là **quản lý tài nguyên** hay **đọc/ghi dữ liệu**?
2. Sản phẩm cụ thể là gì: **ECS/VPC/OSS/FC/RocketMQ/Kafka/RabbitMQ/SLS/RDS**?
3. Sản phẩm có **API versions** nào và operation mong muốn thuộc version nào?
4. **SDK V2.0 Java** có hỗ trợ version đó không? Có sản phẩm cần SDK chuyên dụng không?
5. **Maven coordinates** do SDK Center hiển thị là gì? Version nào nằm trong support/compatibility matrix?
6. SDK đó có đồng bộ hay **async**, transport gRPC hay HTTP/AMQP?
7. Endpoint ở đúng region/VPC, chức năng hỗ trợ tính năng/quota tương ứng?
8. Credential model nào: ECS RAM role, ACK RRSA/OIDC, STS, dev profile?
9. Hành động có tác dụng phụ, tính phí hay không? Tạo/xóa resource phải được phê duyệt?
10. Có kiểm thử chạy được mà không truy dữ liệu production hoặc cấp RAM Admin không?

## 4. Quy tắc đặt tên SDK Java OpenAPI V2.0

Các gói V2.0 được sinh từ **product code + API version**, thường ở dạng:

~~~text
Maven groupId:       com.aliyun
Maven artifactId:    <product-code><YYYYMMDD>
Java package:        com.aliyun.<product-code><YYYYMMDD>
Client:              com.aliyun.<product-code><YYYYMMDD>.Client
Models:              com.aliyun.<product-code><YYYYMMDD>.models.*
Core config:         com.aliyun.teaopenapi.models.Config
Runtime overrides:   com.aliyun.teautil.models.RuntimeOptions
~~~

Ví dụ được tài liệu xác nhận:

| Sản phẩm | API version | Maven artifact | Ghi chú |
|---|---|---|---|
| ECS | **2014-05-26** | **com.aliyun:ecs20140526** | DescribeInstances, DescribeRegions |
| VPC | **2016-04-28** | **com.aliyun:vpc20160428** | VPC/vSwitch/EIP management |
| Function Compute 3.x | **2023-03-30** | **com.aliyun:fc20230330** | FC OpenAPI management |
| OSS Java SDK V2 | **Không dùng naming product + API date tương tự** | **com.aliyun:alibabacloud-oss-v2** | SDK riêng với OSSClient |
| RocketMQ gRPC | **Không dùng ECS-style API date trong client** | **org.apache.rocketmq:rocketmq-client-java** | Messaging protocol Java SDK |

**Đừng suy đoán artifact của RAM/RDS/CloudFlow chỉ từ tên sản phẩm.** Hãy mở OpenAPI Explorer/SDK Center để lấy chính xác API version và dependency đang được hỗ trợ; cùng một product có thể có nhiều API versions hoặc API surfaces khác nhau.

### 4.1. V1.0 đặt tên khác

V1.0 ECS từng có:

~~~xml
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>aliyun-java-sdk-core</artifactId>
  <version><!-- a supported pinned V1 release --></version>
</dependency>
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>aliyun-java-sdk-ecs</artifactId>
  <version><!-- supported V1 ECS release --></version>
</dependency>
~~~

Trong Classic SDK, imports thường thuộc **com.aliyuncs...**, client/request classes khác, SDK core xử lý transport/credential theo cơ chế V1. Không sao chép code của **com.aliyun.ecs20140526.Client** rồi thay đơn giản tên artifact thành **aliyun-java-sdk-ecs**.

### 4.2. API version date không chứng minh API “lỗi thời”

Một product có thể duy trì API **2014-05-26** nhiều năm và phát hành SDK V2.0 mới năm 2026. Quyết định version theo **API availability/deprecation, operations và fields**, không chỉ dựa vào ngày trong package. Ngược lại, nếu API **2023-03-30** cần tính năng mới, chỉ cập nhật Maven version của artifact cũ không thể tự tạo operation của API version khác.
## 5. Quy trình tìm SDK chính xác trong OpenAPI Explorer và SDK Center

**OpenAPI Explorer** là nguồn thực tế để xác định **product, API version, operation, request/response model, endpoint, IAM action và mã mẫu**. Với dự án Java mới, thao tác như sau.

### 5.1. Mười bước từ yêu cầu tới dependency

1. Truy cập **[OpenAPI Explorer](https://api.alibabacloud.com/)** hoặc cổng SDK Center của Alibaba Cloud.
2. Tìm **product** chính xác, ví dụ **Elastic Compute Service (ECS)**; phân biệt cùng tên marketing với product code trong API portal.
3. Chọn **API version** mà operation yêu cầu, ví dụ **2014-05-26**.
4. Tìm **API operation** theo mục đích: **DescribeRegions/DescribeInstances** trước khi chọn **RunInstances**.
5. Đọc tài liệu từng trường: **Required/Optional, pagination, RegionId, ResourceId, filter, API permissions, quota, idempotency token**.
6. Kiểm tra **regions và endpoints** mà operation/instance hiện tại hỗ trợ; không phỏng đoán URL theo thói quen.
7. Trong **SDK Sample Code**, chọn **SDK Version V2.0 → Java** (hoặc Java async nếu có yêu cầu thực).
8. Đọc Maven **groupId/artifactId/version** và copy **cả dependency lẫn sample**; kiểm tra release notes/SDK support policy.
9. Nếu cần, tải **complete sample project** từ OpenAPI Explorer rồi thử bằng identity sandbox, ưu tiên API read-only.
10. Ghi **decision record** gồm product/API version/SDK generation/artifact version/endpoint/security role/tests để nhóm khác có thể tái tạo.

Tài liệu **OpenAPI Explorer: SDK code generation (21/06/2026)** hướng dẫn đúng chuỗi trên với ECS **DescribeRegions** và nêu khả năng **Initiate Call** ngay trên portal. **Initiate Call là lời gọi API thật**: một số operations có thể phát sinh phí hoặc thay đổi tài nguyên. Chỉ thử API có tác động sau khi có sandbox và phê duyệt.

### 5.2. Kiểm tra ba biểu hiện “có API nhưng không có SDK”

- **Operation có trên OpenAPI portal nhưng SDK đang dùng chưa có method:** có thể cần **bump Maven version** của cùng API package hoặc chọn API version khác.
- **API version mới đã có nhưng package hiện tại là đời cũ:** cần cài **artifact theo API version mới**, không chỉ đổi call name.
- **Tính năng là data-plane protocol, không có trong OpenAPI SDK:** chọn **OSS-specific/RocketMQ gRPC/Kafka/AMQP/JDBC** thay vì cố tìm method **ProduceMessage/SQLSelect** trong client quản trị.

Nếu API operation chỉ có OpenAPI HTTP/raw signature mà chưa có V2 Java SDK tương ứng, phải kiểm tra **generic OpenAPI SDK/SDK generation support** chính thức hoặc tích hợp theo hướng dẫn ký yêu cầu. Không tự triển khai ký request bằng cách copy một sample RPC cho ROA nếu chưa hiểu khác biệt signature version và endpoint.

### 5.3. Mẫu decision record

~~~yaml
# Đây là tài liệu kiến trúc NỘI BỘ minh họa, không phải Cloud API config.
application: learning-platform-admin
runtime: Java-17
operation:
  product: ECS
  api_version: "2014-05-26"
  name: DescribeInstances
  purpose: read-only inventory query
sdk:
  family: Alibaba Cloud OpenAPI SDK V2.0
  dependency: "com.aliyun:ecs20140526:5.3.0"
  package: com.aliyun.ecs20140526
  sdk_release_checked_at: "2026-11-29"
network:
  region: cn-hangzhou
  endpoint: ecs.cn-hangzhou.aliyuncs.com
  protocol: HTTPS
security:
  credential: workload RAM role or temporary credentials
  permission: ecs:DescribeInstances
testing:
  sandbox_read_only: required
  pagination_and_throttling: required
owner: platform-team
~~~

Nội dung trên là **ví dụ một lựa chọn có thể kiểm chứng**, không phải chính sách phải dùng cn-hangzhou cho mọi ứng dụng. Nếu tài nguyên đặt tại Singapore, Jakarta hoặc Hà Nội/TP.HCM theo khả năng từng product, phải chọn region cụ thể **đang được product hỗ trợ**, đúng data residency và network access.

## 6. Phiên bản thư viện Maven: minh họa từ tài liệu sản phẩm 2026

### 6.1. Cùng Maven group, nhiều product và API version

Các phiên bản được nêu dưới đây là **ví dụ đã xuất hiện trên trang tài liệu chính thức năm 2026**. Không có nghĩa chúng vẫn là bản Maven mới nhất ở thời điểm vận hành khác.

| Product | API version | Dependency Maven đã được tài liệu minh họa | Bối cảnh |
|---|---|---|---|
| ECS | 2014-05-26 | **com.aliyun:ecs20140526:5.3.0** | ECS Java V2 guide 10/04/2026 |
| VPC | 2016-04-28 | **com.aliyun:vpc20160428:7.12.0** | ECS+VPC automation example 10/04/2026 |
| Function Compute | 2023-03-30 | **com.aliyun:fc20230330:4.3.5** | FC SDK reference cập nhật 28/08/2026 |
| OSS Java SDK V2 | SDK dành riêng OSS | **com.aliyun:alibabacloud-oss-v2:0.5.1** | OSS quick start 12/10/2026 |
| RocketMQ 5.x gRPC | gRPC protocol v2 | **org.apache.rocketmq:rocketmq-client-java:5.2.2** | Version guide 27/08/2026 |
| RocketMQ Spring gRPC | gRPC protocol v2 | **org.apache.rocketmq:rocketmq-v5-client-spring-boot-starter:2.3.6** | Version guide 27/08/2026 |

**Maven artifact version 0.5.1 của OSS V2 không có nghĩa OSS chỉ hỗ trợ API version 0.5.1**. Ngược lại version 5.2.2 của RocketMQ client không phải API version của một OpenAPI control-plane service.

### 6.2. Maven POM cho ứng dụng quản lý ECS, VPC và FC

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.learning</groupId>
  <artifactId>alibaba-openapi-lab</artifactId>
  <version>1.0.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <!-- ECS OpenAPI 2014-05-26; version minh họa từ docs 04/2026 -->
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>ecs20140526</artifactId>
      <version>5.3.0</version>
    </dependency>
    <!-- VPC OpenAPI 2016-04-28 -->
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>vpc20160428</artifactId>
      <version>7.12.0</version>
    </dependency>
    <!-- Function Compute OpenAPI 2023-03-30 -->
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>fc20230330</artifactId>
      <version>4.3.5</version>
    </dependency>
  </dependencies>
</project>
~~~

**Lưu ý:** đây là Maven POM học tập để nhận diện dependencies và tái tạo cấu hình. Chưa có plugin chạy main class, test framework hay application code; **không tự chạy API có side effects**. Trong dự án thật, kiểm tra các bản này trên **Maven Central/SDK Center**, cập nhật lên phiên bản **đã kiểm thử** và pin chúng trong dependency management. Tài liệu đang sử dụng JDK 17 làm runtime ứng dụng; các SDK V2.0 nói chung hỗ trợ Java 8+, nhưng cần kiểm tra **compatibility của từng product SDK và transitive dependency**.

### 6.3. Runtime dependencies Tea

SDK V2.0 thường kéo theo các thư viện:

- **com.aliyun:tea** — runtime/error types của Darabonba.
- **com.aliyun:tea-openapi** — common OpenAPI Config và client transport.
- **com.aliyun:tea-util** — RuntimeOptions và utilities.
- **com.aliyun:credentials-java / credentials-api** — quản credentials.
- **com.aliyun:openapiutil** — một số xử lý OpenAPI.
- **com.aliyun:tea-xml / alibabacloud-gateway-spi** — tùy product.

Không tự thêm tất cả bằng **latest** vào POM. Thông thường product SDK đã kéo theo các dependencies; chỉ thêm trực tiếp khi cần dùng API class cụ thể hoặc xử lý xung đột phiên bản có bằng chứng. Khi nhiều product SDK kéo Tea runtime phiên bản khác nhau, xem Maven **dependency tree** và quản một bộ **tested compatible versions**, không ép nâng một transitive jar chỉ để vượt security scanner mà không chạy regression tests.

### 6.4. Maven version, API version và lifecycle

Một release mới của **com.aliyun:ecs20140526** có thể:

- Bổ sung classes cho operation mới nhưng **API version không đổi**.
- Sửa bug ký yêu cầu, endpoint resolution, serialization, response mapping.
- Nâng Tea/credentials dependency hoặc security patch.
- Bổ sung retry/circuit behavior tương thích.
- Gây thay đổi serialization hoặc field getter cần regression test.
- Duy trì method deprecated trong khi portal gợi ý migration.

Vì thế **chỉ sửa version số trong pom.xml rồi deploy** không đủ. Cần đọc release notes, build/test và kiểm tra request behaviors bằng sandbox.

## 7. Java SDK V2.0: client, Config, Request/Response và RuntimeOptions

### 7.1. Các lớp quan trọng

| Thành phần | Vai trò |
|---|---|
| **com.aliyun.ecs20140526.Client** | Generated ECS client, gọi ECS OpenAPI |
| **com.aliyun.teaopenapi.models.Config** | Credentials, endpoint, region, proxy, timeout, HTTPS |
| **com.aliyun.credentials.Client** | Default credential chain và auto refresh (tùy loại) |
| **DescribeInstancesRequest** | Typed parameters của operation |
| **DescribeInstancesResponse** | Typed response gồm status/body |
| **com.aliyun.teautil.models.RuntimeOptions** | Override timeout, retry, proxy per request |
| **TeaException** | Service/business error; đọc error code và request ID khi có |
| **TeaUnretryableException** | Network/client failure sau retry budget/không thể retry |
| **withOptions** methods | Gọi operation với runtime overrides |
| **SDK generated request IDs** | Dùng đối chiếu với Alibaba Cloud support/logs |

### 7.2. Ví dụ Java read-only ECS sử dụng default credential chain

~~~java
// Demo Java 17, SDK artifact com.aliyun:ecs20140526.
// Chỉ truy vấn metadata ECS, không tạo hoặc xóa tài nguyên.
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public final class EcsReadOnlyDemo {
    public static void main(String[] args) throws Exception {
        String region = System.getenv("ALIBABA_CLOUD_REGION_ID");
        String endpoint = System.getenv("ALIBABA_CLOUD_ECS_ENDPOINT");
        if (region == null || region.isBlank()) {
            throw new IllegalArgumentException("Missing region");
        }
        if (endpoint == null || endpoint.isBlank()) {
            throw new IllegalArgumentException("Missing ECS endpoint");
        }

        // Credentials tool: default credential provider chain.
        // In ECS/ACK prefer workload role/OIDC rather than static AK.
        com.aliyun.credentials.Client credentials =
            new com.aliyun.credentials.Client();
        Config config = new Config()
            .setCredential(credentials)
            .setRegionId(region)
            .setEndpoint(endpoint)
            .setProtocol("HTTPS");

        Client ecs = new Client(config);
        DescribeInstancesRequest request = new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageSize(10);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.connectTimeout = 5000; // milliseconds
        runtime.readTimeout = 10000;
        runtime.autoretry = false;      // explicit for this read-only lab

        try {
            DescribeInstancesResponse response =
                ecs.describeInstancesWithOptions(request, runtime);
            // In production log only necessary metadata, never all instance
            // details such as IPs/user data without business justification.
            System.out.println("DescribeInstances call succeeded.");
            if (response.body == null) {
                throw new IllegalStateException("Unexpected empty body");
            }
        } catch (TeaUnretryableException network) {
            System.err.println("Network/transport failure: " +
                network.getClass().getSimpleName());
            throw network;
        } catch (TeaException service) {
            System.err.println("ECS API error code: " + service.getCode());
            // Keep requestId separately from a sanitized error context.
            throw service;
        }
    }
}
~~~

**Đoạn này minh họa cấu trúc SDK V2.0** theo tài liệu ECS: Config, Client, typed request/response và RuntimeOptions. **String.isBlank() yêu cầu Java 11+**; POM ở mục 6 dùng **Java 17**. Nếu người học buộc phải dùng Java 8, thay bằng kiểm tra **trim().isEmpty()**. Khi build thực, xác minh version product SDK, credential chain và generated model getters theo release đã pin.

**Không chạy bằng root AccessKey**. Cấu hình mặc định chỉ hoạt động khi đã có một nguồn credential hợp lệ (RAM role trên ECS, role/OIDC trên ACK, STS, environment/profile). Nếu không, SDK sẽ báo không tìm được credentials — đó là bảo vệ tốt, không phải lý do điền secret vào source.

### 7.3. Vai trò của Client lifecycle

Khởi tạo **Client** mỗi khi có một HTTP request của ứng dụng là lãng phí connections/credential fetching và có thể tạo pressure. Hãy tái sử dụng client ở scope ứng dụng hoặc service bean, quản credential provider caching và shutdown theo contract của SDK. V2.0 được Alibaba Cloud mô tả có client thread-safe phục vụ ứng dụng nhiều dịch vụ; song các **request objects mutable, runtime settings, listeners và product SDK riêng** không nhất thiết thread-safe. Không share một object Request rồi mutate RegionId từ nhiều threads.

### 7.4. Sai sót phổ biến

~~~java
// SAI: nhầm Maven SDK version 5.3.0 với API version 2014-05-26.
// Client không nhận tham số "apiVersion=5.3.0" theo kiểu này.

// SAI: đặt static AccessKey literal trong source.
// config.setAccessKeySecret("a-real-secret");

// SAI: copy toàn response ra logs có thể lộ private network metadata.
// System.out.println(response.body.toMap());

// ĐÚNG: pin dependency, dùng workload credential provider,
// endpoint theo region, read-only API test, request-ID tracing.
~~~

### 7.5. Client có cần tạo một lần cho toàn bộ products?

Không có một **Client** trung lập chứa mọi operation ECS/VPC/FC. Mỗi product SDK có **generated Client class** theo API version, mỗi class cấu hình **endpoint/region** tương ứng. Có thể dùng **một credentials provider được chia sẻ** an toàn nhưng nhiều product clients:

~~~text
                         shared CredentialsProvider
                               /     |     \
                              /      |      \
ECS Client (ecs20140526) ----       |       ---- VPC Client (vpc20160428)
                                    |
                           FC Client (fc20230330)

Each client:
  - own service endpoint and RegionId
  - own generated request/response models
  - own per-product error and quota behavior
~~~

## 8. SDK Java V1.0 và V2.0: khi nào giữ, khi nào chuyển?

### 8.1. Khác biệt không chỉ là tên dependency

| Tiêu chí | Classic SDK V1.0 | Darabonba/OpenAPI SDK V2.0 |
|---|---|---|
| Định hướng | Hệ thống legacy | **Ưu tiên dự án mới** |
| Ví dụ artifact ECS | **aliyun-java-sdk-ecs** + core | **ecs20140526** |
| Java packages | Thường **com.aliyuncs...** | **com.aliyun.ecs20140526...** |
| Client | DefaultAcsClient/IClientProfile kiểu cũ | Generated **Client(Config)** theo API |
| Request/response | SDK classic models | Darabonba generated models |
| Core dependencies | aliyun-java-sdk-core | tea/tea-openapi/tea-util/credentials |
| Credentials | V1 profile/credential mechanisms | V2 Credentials provider/temporary role support |
| Runtime options | V1-specific API methods | **RuntimeOptions** qua withOptions |
| Support direction 2026 | Bảo trì, hạn chế dự án mới | Java V2.0 GA, khuyến nghị |
| Code migration | Không thay class tự động | Cần đổi imports, client, auth, exception handling |

**V2.0 không tương thích nhị phân/ngữ nghĩa trực tiếp với V1.0**, nhưng có thể **coexist trong cùng project** do namespace khác nhau. Alibaba Cloud hướng dẫn nâng cấp dần từng product/module để hạn chế big-bang migration. Khi một app V1.0 chạy ổn và chưa có yêu cầu nâng mới, không nên nâng lên vội chỉ vì thấy chữ V2; hãy lập kế hoạch có regression tests và lifecycle/security risk assessment.

### 8.2. Mẫu V1.0 để nhận diện legacy

~~~java
// Chỉ minh họa phong cách Classic V1.0, không chạy production.
import com.aliyuncs.DefaultAcsClient;
import com.aliyuncs.IAcsClient;
import com.aliyuncs.profile.DefaultProfile;
import com.aliyuncs.ecs.model.v20140526.DescribeInstancesRequest;

DefaultProfile profile = DefaultProfile.getProfile(
    "cn-hangzhou", "RAM_USER_KEY_ID", "RAM_USER_KEY_SECRET");
IAcsClient legacyClient = new DefaultAcsClient(profile);

DescribeInstancesRequest req = new DescribeInstancesRequest();
req.setRegionId("cn-hangzhou");
// Legacy method: client.getAcsResponse(req).
~~~

**Ví dụ minh họa V1 không nên copy nguyên dạng**: nó cho thấy signature với static AK cần thay bằng provider an toàn trong môi trường thực và cách packages khác V2. Không chuyển bằng search/replace những chuỗi **com.aliyuncs** thành **com.aliyun** vì request/response models và client methods không tương ứng một-một.

### 8.3. Lộ trình nâng cấp theo module

1. Lập **inventory SDK V1** hiện có: ECS, VPC, RAM, RDS, các product khác, versions và import usages.
2. Tìm **API operations** thực đang gọi: DescribeInstances, CreateInstance, Modify...; ghi các request parameters and expected outputs.
3. Trên SDK Center, chọn đúng **API version + Java SDK V2.0**; kiểm tra operation support.
4. Thêm V2 dependency cạnh V1 **chỉ tạm thời** trong migration branch.
5. Xây một adapter interface để bên gọi không phụ thuộc trực tiếp vào SDK classes.
6. Chuyển **credential provider**, region/endpoint, timeouts, errors, pagination và request IDs.
7. Test mock/service contract, sandbox read-only và các write operations có idempotency.
8. Kiểm tra dependency tree, quét CVEs và source-level compatibility; nâng dần modules.
9. Triển khai canary với low-risk endpoints, so outputs V1/V2 (không log PII) và rollback plan.
10. Gỡ V1 product/core artifacts khi không còn dùng; khóa dependency versions và cập nhật runbook.

### 8.4. Tránh trộn model hai API versions

~~~text
V1  import com.aliyuncs.ecs.model.v20140526.DescribeInstancesRequest;
V2  import com.aliyun.ecs20140526.models.DescribeInstancesRequest;

Hai class có tên giống nhau nhưng là HAI types khác nhau.
Không truyền request V1 vào client V2.
~~~

Trong Spring Boot đa module, cố gắng để generated models nằm sau một **service adapter boundary** và chuyển sang DTO nghiệp vụ của ứng dụng. Không để controller trả toàn bộ ECS DescribeInstancesResponse từ SDK, vì upgrade model sẽ làm public API contract thay đổi ngoài ý muốn.

## 9. OSS là SDK riêng: chọn Java SDK V2 thay vì suy tên OpenAPI

### 9.1. Hai gia đình OSS Java SDK

| Thuộc tính | OSS Java SDK V1 | OSS Java SDK V2 |
|---|---|---|
| Maven artifact | **com.aliyun.oss:aliyun-sdk-oss** | **com.aliyun:alibabacloud-oss-v2** |
| Java packages điển hình | **com.aliyun.oss...** | **com.aliyun.sdk.service.oss2...** |
| Client | OSSClient/OSSClientBuilder | **OSSClient.newBuilder()** |
| Credential provider | V1 OSS credentials classes | V2 OSS credentials classes |
| Hành động | PutObject/GetObject, bucket APIs | PutObject/GetObject, paginator, async support |
| Resource lifecycle | shutdown theo V1 | **AutoCloseable/close()** với V2 |
| Versioning | Mẫu chính thức V1 còn tồn tại | V2 là SDK riêng, không phải Tea OpenAPI generated SDK |

Theo **OSS SDK Quick Start (12/10/2026)**, Java V2 có ví dụ dependency **0.5.1**. Theo **OSS SDK for Java 2.0 (05/2026)**, SDK V2 hỗ trợ Java 8+ và trang được đánh dấu **preview**; vì vậy cần kiểm tra **current support status/feature parity** ở thời điểm sản xuất, đặc biệt nếu workload đòi OSS-specific upload/download/streaming, signed URLs, resumable upload hoặc chuyển đổi từ V1.

### 9.2. Một ví dụ OSS V2 upload object vào bucket sandbox

~~~xml
<!-- OSS V2 Java: đây KHÔNG phải artifact com.aliyun:oss20190517 -->
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>alibabacloud-oss-v2</artifactId>
  <version>0.5.1</version>
</dependency>
~~~

~~~java
// OSS Java SDK V2, minh họa trên private bucket thử nghiệm.
// EnvironmentVariableCredentialsProvider đọc OSS_ACCESS_KEY_ID/SECRET.
// Chỉ dùng object key chuyên biệt; không chạy với bucket production.
import com.aliyun.sdk.service.oss2.OSSClient;
import com.aliyun.sdk.service.oss2.credentials.EnvironmentVariableCredentialsProvider;
import com.aliyun.sdk.service.oss2.models.PutObjectRequest;
import com.aliyun.sdk.service.oss2.transport.BinaryData;

public class OssV2Lab {
    public static void main(String[] args) throws Exception {
        String region = System.getenv("OSS_REGION");
        String bucket = System.getenv("OSS_LAB_BUCKET");
        if (region == null || bucket == null) {
            throw new IllegalArgumentException("Missing OSS lab settings");
        }

        try (OSSClient oss = OSSClient.newBuilder()
            .region(region)
            .credentialsProvider(new EnvironmentVariableCredentialsProvider())
            .build()) {

            PutObjectRequest put = PutObjectRequest.newBuilder()
                .bucket(bucket)
                .key("sdk-lab-001/hello.txt")
                .body(BinaryData.fromString("Hello Alibaba Cloud OSS"))
                .build();
            oss.putObject(put);
            System.out.println("Uploaded demo object to lab bucket.");
        }
    }
}
~~~

**Quyền tối thiểu**: **oss:PutObject** trên object prefix của bucket riêng; không cấp quyền quản tất cả buckets. Code **ghi đối tượng**, có thể tính phí storage/requests và **ghi đè object cùng key** nếu policy cho phép. Dùng key duy nhất theo lab run, xem Versioning/Object Lock và dọn đối tượng **chỉ sau khi xác minh ownership**. Trong production, **EnvironmentVariableCredentialsProvider** chỉ phù hợp khi đã cấp bí mật hợp lệ qua secret injection; ưu tiên RAM role/STS provider hoặc V2 credential chain hỗ trợ ứng dụng và test rotation, tránh static AK tồn tại lâu trong pod.

### 9.3. Những khác biệt phải kiểm tra khi chuyển OSS V1 → V2

- **OSSClientBuilder** và class names không giống nhau, không dùng V1 code với V2 artifact.
- V2 **OSSClient** có try-with-resources; không tạo rồi bỏ client mỗi request, cần lifecycle rõ.
- **Bucket region/endpoint** là vùng dữ liệu, không thể tùy tiện chọn endpoint ECS để truy OSS.
- **Signature V4** và endpoint policy cần theo yêu cầu hiện hành; một số tài khoản/vùng có yêu cầu domain riêng.
- Từ **20/03/2025**, tài liệu OSS nhắc tới policy hạn chế một số **default public endpoints cho người dùng OSS mới ở Chinese mainland**; cần **CNAME/custom domain/HTTPS certificate** cho data APIs tương ứng nếu thuộc phạm vi áp dụng. Không giả định điều kiện này giống nhau ở mọi quốc gia/region.
- **Multipart/resumable upload**, retry policy và payload streaming có idempotency/ETag/checksum khác; phải thử riêng khi workload lớn.
- Chuyển các logic **signed URL, ACL, bucket encryption, server-side KMS** sang SDK mới theo API chuyên biệt, không chỉ đổi artifact.
- V2 Java SDK có **OSSAsyncClient** riêng; không được hiểu đây là cùng artifact async của OpenAPI ECS.

### 9.4. Sự thật quan trọng về OSS API Version

OSS data-plane API có những quy tắc HTTP signature và endpoints riêng; **OSS Java SDK V2 không theo cách chọn com.aliyun:ossYYYYMMDD của ECS**. Nếu đang làm việc quản lý OSS qua một Alibaba Cloud OpenAPI có ngày/version riêng, hãy tìm trong SDK Center theo đúng operation đó. Tuy nhiên upload/download object thường nên dùng **OSS-specific SDK** mà tài liệu OSS hiện hành hỗ trợ.

## 10. ApsaraMQ: phiên bản instance, protocol và SDK phải khớp nhau

### 10.1. RocketMQ Java mới: ưu tiên gRPC khi phù hợp

Theo **ApsaraMQ for RocketMQ Java SDK Version Guide (27/08/2026)**:

| Lựa chọn | Artifact | Protocol | Định hướng |
|---|---|---|---|
| **RocketMQ 5.x gRPC** | **org.apache.rocketmq:rocketmq-client-java** | gRPC v2 | **Đề xuất cho dự án mới trên instance 5.x** |
| RocketMQ 5.x Remoting | **org.apache.rocketmq:rocketmq-client** | Remoting | Legacy/protocol compatibility |
| RocketMQ Spring gRPC | **org.apache.rocketmq:rocketmq-v5-client-spring-boot-starter** | gRPC v2 | Spring Boot integration |
| RocketMQ Spring Remoting | **org.apache.rocketmq:rocketmq-spring-boot-starter** | Remoting | Hệ thống dùng protocol cũ |
| RocketMQ ONS TCP | **com.aliyun.openservices:ons-client** | ONS/TCP | Migration/legacy compatibility |
| RocketMQ **management OpenAPI** | Product/version-specific generated SDK | HTTP RPC/ROA | **Tạo/quản topic/group/instance**, không phải data-plane client |

Tài liệu tháng 08/2026 minh họa:

~~~xml
<!-- RocketMQ gRPC 5.x: messaging SDK, không phải Alibaba Cloud OpenAPI V2 -->
<dependency>
  <groupId>org.apache.rocketmq</groupId>
  <artifactId>rocketmq-client-java</artifactId>
  <version>5.2.2</version>
</dependency>
~~~

**Không cài com.aliyun:ecs20140526 để gửi RocketMQ messages**. Cũng không cài **rocketmq-client 5.3.1 Remoting** rồi copy sample code **rocketmq-client-java 5.2.2 gRPC**: class builder, client endpoints, auth và consumer semantics khác nhau.

### 10.2. Checklist compatibility RocketMQ

1. Instance đang chạy **5.x hay 4.x**, subscription/edition nào?
2. Broker endpoint nhận **gRPC hay Remoting**; VPC/public endpoint và TLS có phù hợp?
3. SDK version được tài liệu instance hỗ trợ, có hạn chế endpoint public đối với Serverless không?
4. Producer type và message types: normal, ordered, delayed, transactional?
5. Consumer type **PushConsumer/SimpleConsumer**, ACK/visibility/retry policy?
6. Có cần **broadcasting** hoặc stream mode legacy không? Tính năng không đồng nhất gRPC/Remoting.
7. Credentials gồm **instance-level ACL user/AccessKey**, khác OpenAPI RAM quản trị ra sao?
8. Spring Boot starter version có tương thích Spring Boot/JDK hiện tại không?
9. Retry/DLQ retention/consumer group settings đã được cấu hình đúng protocol?
10. Trước migration, có kế hoạch **offset, group identity và duplicate message handling** không?

**Migrate SDK protocol là thay đổi behavior**, không chỉ là nâng thư viện. Consumer group/retry/transaction semantics có thể khác. Phải kiểm thử bằng topic/group sandbox và đảm bảo at-least-once/idempotency ở business layer.

### 10.3. Kafka và RabbitMQ

| Tác vụ | SDK client | Điều phải xác minh |
|---|---|---|
| Gửi/nhận Kafka message | **Apache Kafka Java client** (org.apache.kafka:kafka-clients) | Broker version, SASL/TLS, bootstrap servers, consumer group/offset |
| Gửi/nhận RabbitMQ message | **AMQP Java client** (com.rabbitmq:amqp-client) | vhost, exchange/queue, TLS, ACK/NACK, retry/DLX |
| Quản lý ApsaraMQ for Kafka instance | OpenAPI SDK theo Kafka product/API version | IAM/RAM, endpoint, instance region |
| Quản lý ApsaraMQ for RabbitMQ instance | OpenAPI SDK theo RabbitMQ product/API version | Tạo resources vs AMQP data plane |

**Kafka bootstrap.servers không phải OpenAPI endpoint** và **RabbitMQ AMQP URL không phải Alibaba Cloud RPC API URL**. Chọn sai client có thể gây lỗi protocol/SSL handshake dù hostname và credentials đúng.

## 11. ApsaraDB RDS, PolarDB và Java SQL clients

### 11.1. Hai đường truy cập hoàn toàn khác

Một Java service dùng RDS MySQL có thể cần cả:

1. **RDS OpenAPI SDK**: tạo instance, xem backup, sửa whitelist/parameter/monitoring hoặc account configuration. Chọn product/API version trên OpenAPI Explorer.
2. **JDBC**: SELECT/INSERT/UPDATE dữ liệu giao dịch bên trong MySQL. Dùng **MySQL Connector/J**, Spring Data JDBC/JPA, MyBatis hoặc ORM thích hợp.

~~~mermaid
flowchart TD
    APP["Java service"] --> ADMIN["RDS OpenAPI SDK\nmanagement control plane"]
    APP --> JDBC["JDBC/Connection pool\nbusiness data plane"]
    ADMIN --> ALI["Alibaba Cloud control plane\nDescribeDBInstances/Modify..."]
    JDBC --> MYSQL["RDS MySQL private endpoint\nSQL transactions"]
    MYSQL --> DATA["orders, users, outbox tables"]
~~~

Không quản credentials giống nhau: **OpenAPI SDK** dùng RAM/STS, còn **JDBC** dùng **database user/password/credential rotation**. Cấp RAM permission quản RDS không có nghĩa có SQL SELECT vào database; cấp MySQL user không tự cho người đó tạo/resize RDS instance.

### 11.2. Khi nào API RDS cần khác region?

Nếu bạn thấy **DB instance** nằm ở **region A** nhưng OpenAPI request gửi tới endpoint region B, có thể nhận **InvalidRegionId/instance not found** hoặc routing mismatch. Đọc API version và endpoint trong RDS portal, không tự dùng URL ECS hay OSS. Với JDBC, nên dùng **private connection string** thuộc VPC/RDS region của app và đúng allowlist, security group, TLS và credential policy.

### 11.3. Ví dụ chống nhầm

~~~text
Yêu cầu: đọc bảng orders trong RDS MySQL
Sai: tìm một RDS OpenAPI DescribeOrders rồi sinh Maven artifact.
Đúng: Spring JDBC/JPA -> SELECT ... FROM orders WHERE order_id = ?

Yêu cầu: liệt kê các RDS instances trong account
Sai: dùng JDBC connection để truy account cloud metadata.
Đúng: chọn RDS Product + DescribeDBInstances trong OpenAPI Explorer.

Yêu cầu: chụp snapshot DB hoặc thay đổi instance class
Đúng: RDS OpenAPI SDK + RAM permission + approval + cost review.
~~~

## 12. Credential strategy: chọn identity trước khi chạy SDK

Alibaba Cloud SDK V2.0 dùng **Credentials tool** để lấy AccessKey/STS token và làm mới session credentials. Tài liệu **Manage Credentials (21/06/2026)** mô tả các loại **access_key, sts, ram_role_arn, ecs_ram_role, oidc_role_arn, credentials_uri và bearer**, cùng default provider chain.

### 12.1. Nên dùng loại credential nào?

| Môi trường Java app | Đề xuất | Lý do |
|---|---|---|
| **Local laptop/CI sandbox** | RAM user access qua approved profile/STS; tránh root | Dễ thu hồi, ít privilege |
| **ECS instance** | **Instance RAM Role** qua metadata service | Không lưu long-term AK trên máy |
| **ACK Pod** | **RRSA/OIDC RAM Role**, ServiceAccount riêng | Role theo workload, STS tự đổi |
| **Function Compute** | Function execution/service role phù hợp | Runtime quản identity theo product support |
| **Cross-account automation** | **AssumeRole (RAMRoleARN)**, external ID khi cần | Giới hạn phạm vi/TTL và audit |
| **Trusted credential broker** | **Credentials URI** đúng security policy | Dynamic token delivery |
| **Build/release pipeline** | Federated workload identity/STS nếu hỗ trợ | Không ghi AK vào CI logs dài hạn |
| **OSS Java SDK V2** | Product-specific CredentialsProvider | Không dùng Tea provider như drop-in nếu adapter không hỗ trợ |
| **RocketMQ gRPC** | Client ACL/user/TLS theo instance | Khác RAM dùng cho management API |

**Không dùng root AccessKey ở production**, kể cả chỉ đọc ECS. Root AK thường có phạm vi rất rộng, và lộ một secret có thể ảnh hưởng toàn account.

### 12.2. Dùng default credential provider chain

~~~java
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

// Java OpenAPI V2; không truyền secret vào source.
Client credentialClient = new Client();
Config ecsConfig = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");
~~~

Điều kiện: runtime phải có nguồn credential hợp lệ. Provider chain có thể thử **JVM system properties, environment variables, OIDC RAM role, shared profile/config, ECS RAM role/metadata và credentials URI** theo tài liệu **Credentials tool V2**. **Thứ tự và format profile cụ thể** phụ thuộc phiên bản; không lấy tài liệu V1 rồi suy provider chain V2 giống hoàn toàn.

### 12.3. ECS: instance RAM role và IMDS

Một ECS worker không nên chứa AK tĩnh. Phương án:

1. Platform admin tạo **RAM role** với trust policy cho ECS.
2. Cấp custom permission như **ecs:DescribeInstances** hoặc **vpc:DescribeVSwitches** trong scope hợp lệ.
3. Gán role cho ECS instance đúng môi trường.
4. SDK Credentials tool dùng **ecs_ram_role/default chain** để lấy STS token qua **Instance Metadata Service**.
5. Bảo vệ IMDS bằng chế độ tăng cường (IMDSv2), chặn metadata SSRF và container access không cần thiết.
6. Credential provider tự refresh theo cache/expiry policy.
7. Test âm tính: role không tạo/xóa tài nguyên ngoài quyền.

Tài liệu 2026 nêu Credentials tool có thể refresh **ecs_ram_role** trước hạn khoảng **15 phút**, tùy phiên bản. Với production cần kiểm tra **credentials-java**, IMDSv2 và hành vi khi token hết hạn.

### 12.4. ACK: RRSA và OIDC role

ACK có thể gắn **RAM Roles for Service Accounts (RRSA)** vào Kubernetes ServiceAccount để pod nhận OIDC token được mount. **Credentials tool oidc_role_arn** trao đổi token qua STS lấy quyền tạm:

~~~mermaid
flowchart LR
    POD["ACK Pod\nServiceAccount"] --> OIDC["OIDC token file"]
    OIDC --> TOOL["Credentials tool\noidc_role_arn"]
    TOOL --> STS["AssumeRoleWithOIDC"]
    STS --> TEMP["Temporary credentials"]
    TEMP --> SDK["ECS/VPC OpenAPI Client"]
~~~

Những biến môi trường thường được tài liệu nhắc:

~~~text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
~~~

**Không copy OIDC token vào image Docker**; không dùng chung một role quyền rộng cho mọi namespace. Quyền Kubernetes ServiceAccount, quyền RAM và quyền SQL database là **ba lớp khác nhau**.

### 12.5. Tái sử dụng credential provider và tránh chain sai

Không gọi getCredential() thủ công mỗi HTTP request rồi in AccessKey vì tăng network calls tới STS/IMDS, có thể bị throttling và lộ secret. Tái sử dụng credentials client/provider và cloud product clients có lifecycle rõ.

**Bẫy:** khi workload dự kiến dùng role nhưng container có **ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET** cũ trong environment, provider chain có thể chọn credential khác theo precedence. Hãy phát hiện **nguồn credential** mà không in secret, dùng provider explicit nếu cần, xóa static AK khỏi production, kiểm tra ActionTrail và thử negative permissions bằng chính runtime identity.

## 13. Region, endpoint và network: ba thông số khác nhau

### 13.1. RegionId không phải hostname

| Thành phần | Ví dụ | Mục đích |
|---|---|---|
| **RegionId** | cn-hangzhou | Vùng nơi resource tồn tại |
| **Endpoint** | ecs.cn-hangzhou.aliyuncs.com | Hostname thực để gửi HTTPS request |
| **Network** | public/VPC | Đường mạng đến dịch vụ |
| **Product code** | ECS/VPC/FC | Bảng API/endpoint của từng product |
| **Resource ID** | i-xxxxxxxx | Định danh object trong account/region |
| **Identity** | RAM principal | Ai được phép thao tác |

Khi **Describe/Modify/Delete**, chọn **region của resource**. Khi **Create**, chọn vùng phù hợp với latency, data residency, cost và availability. Một endpoint trả lời HTTPS không chứng minh operation hoặc feature hỗ trợ resource region đó.

### 13.2. Hai cách cấu hình SDK V2.0

Theo tài liệu **Configure Endpoints (29/08/2026)**:

~~~java
// Cách 1: endpoint tường minh, đã xác minh ở API portal.
Config explicit = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// Cách 2: để SDK resolver theo RegionId khi product hỗ trợ.
Config resolved = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou");
~~~

Nếu cần VPC endpoint và product/region hỗ trợ:

~~~java
Config privateConfig = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setNetwork("vpc");
~~~

**Network vpc** không phải phép biến đổi URL áp dụng cho mọi product. Đặc biệt Simple Log Service có endpoint options riêng, ví dụ **intranet/accelerate** theo hướng dẫn; không tự gắn hậu tố **-vpc** cho mọi host. Khi có endpoint tường minh, kiểm tra precedence với region/network resolver.

### 13.3. Chọn đường truy cập an toàn

~~~mermaid
flowchart TD
    APP["Java workload"] --> LOC{"Inside Alibaba Cloud VPC?"}
    LOC -->|Yes| P["Check product's VPC endpoint support"]
    LOC -->|No| PUB["Public HTTPS endpoint\nTLS + egress control"]
    P -->|Available| PRIV["Private endpoint/DNS\nVPC route + RAM"]
    P -->|Unavailable| PUB
    PRIV --> CALL["OpenAPI request"]
    PUB --> CALL
    CALL --> CHECK["Validate RegionId and resource permissions"]
~~~

Với ECS/ACK, kiểm tra VPC/vSwitch/Security Group/Network ACL, DNS, NAT/proxy và TLS truststore. **Không tắt SSL validation** hoặc mở RDS ingress toàn Internet để chữa timeout. Public endpoints có thể chịu hạn chế tài khoản/vùng, đặc biệt một số OSS data operations.

### 13.4. Endpoint error classification

| Lỗi | Điều tra trước |
|---|---|
| **UnknownHostException** | Host typo, DNS/VPC resolver |
| **ConnectTimeoutException** | Route/NAT/security group/network ACL |
| **SSLHandshakeException** | TLS, CA truststore, SNI, proxy |
| **InvalidRegionId / endpoint can't operate this region** | Host/region mismatch hoặc unsupported region |
| **403 UnauthorizedOperation** | Credential/RAM policy/resource scope |
| **404 API not found** | Sai endpoint/path/method/API version |
| **Throttling/RequestLimitExceeded** | API quota/rate limits |
| **SDK.ServerUnreachable** | Network/server, kiểm tra sanitized logs |

## 14. Timeout, retry và idempotency của Java SDK V2.0

### 14.1. Mặc định theo tài liệu Java

| Cấu hình | Mặc định tham chiếu | Ghi chú |
|---|---:|---|
| Connect timeout | **5.000 ms** | Kết nối tới endpoint |
| Read timeout | **10.000 ms** | Chờ response |
| Automatic retry | **Tắt mặc định** | Nếu bật, tối đa 3 attempts theo tài liệu khi không đặt số |
| Retry | Network exceptions, không phải business errors | Hành vi tùy product/runtime |
| RuntimeOptions vs Config | **RuntimeOptions ưu tiên** | Per-request override global |

Các mặc định tham chiếu tài liệu 2025–2026; không coi là bất biến cho mọi SDK/product. **Timeout không chứng minh server chưa tạo resource**.

### 14.2. RuntimeOptions theo lời gọi

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

// Chỉ áp dụng cho DescribeInstances READ-ONLY.
RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3000;
runtime.readTimeout = 10000;
runtime.autoretry = true;
runtime.maxAttempts = 3;

DescribeInstancesResponse response =
    ecsClient.describeInstancesWithOptions(describeRequest, runtime);
~~~

**Không tự sao chép retry này sang CreateDisk/RunInstances/DeleteObject**. Các lệnh có side effects cần **ClientToken hoặc idempotency contract**, và checkpoint trạng thái nếu response bị mất.

### 14.3. ClientToken của ECS

Tài liệu ECS **How to Ensure Idempotence (10/04/2026)** mô tả nhiều operations hỗ trợ **ClientToken** (RunInstances, CreateInstance, CreateDisk, CreateSnapshot, ModifyInstanceSpec...). Retry cùng token + cùng parameters giữ kết quả logic; token giống nhưng parameters khác có thể trả **IdempotentParameterMismatch**.

~~~text
Business operation: provision-training-vm-20261129-001
ClientToken: 523f4b68-7b11-466e-8d7f-1b1ec8b57acc

Attempt 1: RunInstances(SAME token, parameters)
Attempt 2: RunInstances(SAME token, SAME parameters)
After confirmed: Save InstanceId into operation ledger

New unrelated resource: NEW token after approval
~~~

Với operations không hỗ trợ ClientToken, cần tra resource state/tags, operation ledger, reconciliation và retry chỉ khi an toàn. Không lấy một UUID mới cho mỗi attempt, vì điều đó có thể tạo nhiều máy và nhiều hóa đơn.

### 14.4. Backoff, throttling và nested retries

Một backoff minh họa:

\[
t_n = \min(t_{\max},t_0 \cdot 2^{n-1}) + jitter
\]

Nếu SDK retry 3 lần, Spring Retry 3 lần và message consumer retry 3 lần, một logical action có thể tạo **27 attempts**. Cần bounded retries, deadline, token bucket, circuit breaker, metrics và policy thống nhất.

Khi API trả **Throttling/429/RequestLimitExceeded**: kiểm tra quota theo product/region/account, giới hạn concurrency, backoff+jitter, tuân thủ Retry-After nếu có, không thêm threads vô hạn. Với API quản lý tài nguyên có phí, điều tra hiệu ứng thực trước khi retry.

## 15. Pagination và sự đầy đủ của dữ liệu

Các products sử dụng pagination khác nhau: **PageNumber/PageSize**, **NextToken/MaxResults**, **Marker/NextMarker**, hoặc paginator riêng của OSS Java V2.

### 15.1. Trang đầu không phải toàn bộ tài nguyên

~~~text
DescribeInstances(region=cn-hangzhou, pageSize=10)
  => có thể chỉ trả tối đa 10 records/trang.

Nếu account có 213 ECS instances,
ứng dụng chỉ đọc trang đầu rồi báo “có 10 instances” là BUG.
~~~

### 15.2. Pseudocode có giới hạn

~~~java
// Pseudocode: field names/response structures phụ thuộc API cụ thể.
int page = 1;
int size = 50;
while (page <= MAX_PAGES) {
    Request req = new Request().setPageNumber(page).setPageSize(size);
    Response response = client.describeResources(req);
    for (Resource resource : response.items()) {
        collectSafely(resource);
    }
    if (response.items().isEmpty() ||
        page * size >= response.totalCount()) break;
    page++;
}
~~~

**Không dùng mã giả này nguyên xi**: cần đọc pagination contract thực từ OpenAPI Explorer. Với **NextToken**, dùng chính token được server trả và dừng khi token hết. Khi account inventory thay đổi giữa các pages, dữ liệu có thể trùng/thiếu; dedupe theo ResourceId hoặc chọn API có snapshot semantics nếu cần.

### 15.3. Best practices khi inventory lớn

- Giới hạn page size theo API docs, không tự đặt 10.000.
- Không query full cloud inventory mỗi lần user mở dashboard.
- Retry có backoff khi throttled, giữ checkpoint khi job dài.
- Dedupe resource IDs và bảo vệ metadata private (IP, tags, DNS).
- Với data lớn, dùng streaming/processor thay vì giữ toàn bộ vào heap.
- Với SDK có built-in paginator, ưu tiên implementation đã được hỗ trợ.

## 16. Xử lý exceptions và request ID đúng cách

### 16.1. Hai nhóm exceptions phổ biến trong Tea SDK

Theo trang **ECS Java SDK V2.0 Call Examples (10/04/2026)**:

- **TeaException:** thường thể hiện lỗi nghiệp vụ/service/API, có **getCode(), getMessage(), getData()**. Cần phân loại từng mã thay vì catch rồi retry tất cả.
- **TeaUnretryableException:** thường liên quan network/transport hoặc đã vượt retry budget. Có thể xem last request để debug, nhưng tuyệt đối không dump raw HTTP request nếu headers/token có thông tin nhạy cảm.
- **RuntimeException/IllegalArgumentException:** lỗi ứng dụng/validation, không quy về provider outage.
- **CredentialException:** không tìm được credentials hoặc STS fetch fail, khác quyền 403 từ service.
- **Product SDK exceptions khác:** OSS Java V2 có **ServiceException** riêng; RocketMQ gRPC, Kafka, JDBC có exception models riêng.

### 16.2. Mã lỗi quyết định hành động, không phải catch(Exception)

| Mẫu lỗi | Nhóm | Hành động |
|---|---|---|
| UnauthorizedOperation, Forbidden | Permission | Kiểm tra RAM/resource scope, **không retry** |
| MissingAccessKeyId, credential chain empty | Client configuration | Bổ sung role/profile hợp lệ, không log secret |
| InvalidRegionId/invalid endpoint | Configuration | Sửa resource region/host |
| InvalidParameter, MissingParameter | Bad request | Sửa typed fields, validation |
| ResourceNotFound | Nghiệp vụ hoặc eventual consistency | Kiểm tra resource ID/vùng/trạng thái |
| QuotaExceeded | Capacity/Quota | Quản quota, phê duyệt tăng, không spam |
| Throttling | Transient/capacity | Backoff+jitter, rate limit |
| InternalError/ServiceUnavailable | Transient có thể | Retry bounded nếu idempotent, ghi request ID |
| Connection timeout | Network/unknown outcome | Điều tra kết nối, không kết luận write chưa xảy ra |
| Read timeout sau CreateInstance | **Ambiguous side effect** | Tra ClientToken/resource state trước khi retry |
| SSL handshake fail | Security/network | Kiểm CA/proxy/TLS; không disable verification |

### 16.3. Ví dụ xử lý API lỗi có kiểm soát

~~~java
try {
    DescribeInstancesResponse resp =
        ecs.describeInstancesWithOptions(request, runtime);
    System.out.println("Read-only ECS query completed");
} catch (TeaUnretryableException e) {
    // Không log e.getLastRequest() nguyên vẹn hoặc credential headers.
    System.err.println("Transport failure, check endpoint/timeout");
    throw e;
} catch (TeaException e) {
    String apiCode = e.getCode();
    System.err.println("API error class: " + apiCode);
    // Business/service-level mapping sẽ thực hiện ở adapter.
    throw e;
}
~~~

**Không trả trực tiếp TeaException.getMessage()/getData() ra HTTP response public**. Những trường này có thể chứa request metadata/resource identifiers; chỉ đưa error code đã chuẩn hóa và correlation ID cho caller, còn logs giữ request ID đã kiểm soát.

### 16.4. Request ID không phải idempotency key

- **RequestId** được server gắn để đối chiếu một API request.
- **ClientToken** là input client dùng để đảm bảo idempotency cho một logical create/modify operation khi API hỗ trợ.
- **TraceId** là liên kết observability xuyên nhiều services.
- **Business operationId** do ứng dụng tạo để liên hệ ECS/resource provisioning saga.

Không dùng RequestId của attempt thứ nhất làm ClientToken cho retry vì RequestId có thể chỉ được biết **sau response** và không có cùng semantics.

## 17. Tích hợp trong Spring Boot: một SDK adapter cho từng sản phẩm

### 17.1. Vì sao không gọi SDK trực tiếp từ REST Controller?

Nếu controller phụ thuộc trực tiếp vào ECS generated model, mỗi lần SDK đổi field, endpoint hay error class có thể làm response API của ứng dụng thay đổi. Ngoài ra controller khó quản retry, caching, rate limit, RBAC và audit.

Một cấu trúc đề xuất:

~~~mermaid
flowchart TD
    HTTP["REST Controller\nbusiness DTO"] --> USE["Application Use Case\npermission and approval"]
    USE --> PORT["CloudInventoryPort\nbusiness interface"]
    PORT --> ECS["AlibabaEcsAdapter\nECS V2 Client"]
    USE --> OSSPORT["LearningObjectPort"]
    OSSPORT --> OSS["OssV2Adapter\nOSSClient"]
    USE --> MQPORT["EventsPublisherPort"]
    MQPORT --> MQ["RocketMqGrpcPublisher\nmessage client"]
    ECS --> AUD["SLS/ARMS + requestId metrics"]
    OSS --> AUD
    MQ --> AUD
~~~

### 17.2. Spring configuration minh họa

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaCloudClientConfig {

    @Bean
    public com.aliyun.credentials.Client credentialClient() throws Exception {
        // Workload role/STS/OIDC/profile, not hardcoded secrets.
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public com.aliyun.ecs20140526.Client ecsClient(
            com.aliyun.credentials.Client credentials) throws Exception {
        String region = requireEnvironment("ALIBABA_CLOUD_REGION_ID");
        String endpoint = requireEnvironment("ALIBABA_CLOUD_ECS_ENDPOINT");
        com.aliyun.teaopenapi.models.Config config =
            new com.aliyun.teaopenapi.models.Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint);
        return new com.aliyun.ecs20140526.Client(config);
    }

    private static String requireEnvironment(String key) {
        String value = System.getenv(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Missing setting: " + key);
        }
        return value;
    }
}
~~~

Đây là **cấu hình bean minh họa**; cần product-specific VPC/FC/OSS beans theo library/version thật. Không dùng một bean **com.aliyun.ecs20140526.Client** để gọi FC. Việc các service adapters chia sẻ Credentials tool chỉ nên thực hiện khi cùng identity scope được phê duyệt; nếu một adapter cần cross-account role, dùng credential provider/role riêng và audit rõ.

### 17.3. Adapter không nên lộ generated DTO

~~~java
// Business port independent from cloud SDK models.
public interface CloudInventoryPort {
    int countInstances(String region);
}

// Pseudocode: implementation uses ECS DescribeInstances and
// complete pagination; do not expose DescribeInstancesResponse outside.
~~~

Business API của bạn nên trả **VM count, capacity tier, environment status**, không trả trực tiếp toàn bộ ECS Request/Response JSON. Điều này giảm rò private metadata và giúp nâng SDK mà không phá hợp đồng API.

### 17.4. Dependency injection và client reuse

- Tạo một client theo **product + endpoint/region + identity** hoặc theo yêu cầu cụ thể, không tạo theo từng HTTP request.
- Đặt timeout phù hợp cho operations; không dùng một value toàn project cho API read và write.
- Với multi-region inventory, có thể **cache clients theo region** có giới hạn và lifecycle/eviction.
- Nếu credentials provider cần refresh session, không giữ một bản token static ngoài provider.
- Đóng **OSSClient/OSSAsyncClient** đúng lifecycle; với product SDK khác, làm theo contract cụ thể.
- Không share mutable Request/RuntimeOptions giữa requests đa luồng nếu còn chỉnh fields.
- Ghi metrics theo **product, operation, region, outcome**; tránh labels cực lớn như instanceId.

## 18. Java synchronous và asynchronous SDK: chọn theo tải và semantics

### 18.1. Ba loại “async” dễ bị nhầm

| Tình huống | Ý nghĩa | Ví dụ |
|---|---|---|
| **Java async OpenAPI SDK** | SDK method trả future/non-blocking theo package async riêng | Java (async) SDK trong SDK Center |
| **OSSAsyncClient** | OSS V2 client riêng cho object operations | Multipart, bucket/list, object I/O |
| **Async cloud operation** | Server nhận yêu cầu nhưng resource vẫn CREATING | ECS RunInstances, FC task, CloudFlow execution |
| **Function Compute async invocation** | Function chạy sau khi server tiếp nhận | Event-trigger/async FC |
| **ApsaraMQ asynchronous delivery** | Producer gửi/broker ACK và consumer xử lý sau | RocketMQ event stream |

**Java async SDK không biến một API control-plane bất đồng bộ thành thao tác hoàn tất ngay.** Ví dụ CreateECS trả InstanceId nhưng instance còn STARTING; cả sync và async client đều phải **poll DescribeInstanceStatus** và xử lý timeout/rollback theo lifecycle.

### 18.2. Khi nào chọn SDK async?

Chọn Java async khi:

- Gọi nhiều **read-only Describe** độc lập với throughput cao.
- Không muốn giữ thread request trong lúc network I/O.
- Ứng dụng đã có **CompletableFuture/reactive pipelines** với concurrency và cancellation policy rõ.
- SDK async của đúng product/API version đã được phát hành và test tương thích.

Không mặc định chọn async khi:

- Một job provisioning chỉ chạy vài lần/ngày; sync dễ debug hơn.
- Cần transaction DB trong cùng thread/context mà không kiểm soát async boundaries.
- SDK async version đang không hỗ trợ operation hoặc JDK hiện tại.
- Một mutation chưa có idempotency, retry budget và reconciliation.

### 18.3. Maven artifact async không phải sync artifact đổi class

Trang **Architectural models of Alibaba Cloud Java SDK** cho ví dụ **Java (async)** ECS có naming **com.aliyun:alibabacloud-ecs20140526** (khác **com.aliyun:ecs20140526** đồng bộ) và version riêng. Hãy lấy dependency async **nguyên văn từ SDK Center tại thời điểm sử dụng**, vì naming, version và generated APIs có thể khác giữa products.

**Không tự đưa một synchronous client vào CompletableFuture.supplyAsync rồi gọi là đã nâng SDK async**: phương án đó chỉ chuyển blocking I/O sang thread pool riêng, vẫn chiếm thread và có behavior về timeout/cancellation khác. Nếu có lý do, phải có bounded executor, metrics, deadline và shutdown.

### 18.4. Async cần backpressure và error handling

- Có **max outstanding requests** thay vì tạo future vô hạn.
- Phân loại network vs service errors trong future exceptionally/completion.
- Không chain CreateResource mutations không idempotent song song khi phụ thuộc tài nguyên.
- Khi cancel future, API request/server side effect **có thể đã được gửi**.
- Tạo operation ledger và **ClientToken** cho các mutation hỗ trợ.
- Với Netty/HTTP async clients, kiểm soát event loop/connection pool và resource shutdown.
- Đo P95/P99 latency, throttling và CPU/RAM, không chỉ “thread count thấp”.

## 19. API version migration và kiểm soát compatibility

### 19.1. Ba loại upgrade khác nhau

| Thay đổi | Ví dụ | Kiểm tra |
|---|---|---|
| **SDK patch/minor release** | ecs20140526 5.x.y → bản mới | Maven conflicts, behavior/exception/serialization |
| **API version mới** | Một sản phẩm đổi YYYY-MM-DD | Operations/models, endpoint, authorization |
| **Protocol/client generation** | RocketMQ Remoting → gRPC, OSS V1 → V2 | Compatibility, auth, replay, resource lifecycle |
| **JDK runtime upgrade** | Java 8 → Java 17/21 | TLS, Java modules, transitive dependencies |
| **Cloud service edition upgrade** | RocketMQ 4.x → 5.x, FC older → FC 3.0 | Supported features, SDK/client contracts |

### 19.2. Version selection ưu tiên tính tương thích

1. Xác định **API operation cần thiết**, không nâng chỉ vì có Maven newest.
2. Xác minh product API version đó hỗ trợ region/edition/instance đã mua.
3. Chọn SDK generation V2 nếu được hỗ trợ và thích hợp.
4. Chọn Maven artifact và **pin một release đã test**, lưu SHA/build lock khi quy trình yêu cầu.
5. Xác minh dependency graph, vulnerability patches và runtime compatibility.
6. Viết **contract tests** cho request parameters, response fields và error codes quan trọng.
7. Thử cả **resource not found, permission denied, throttling, timeout, pagination**.
8. Với mutations, test idempotency và eventual consistency; không gây phí production.
9. Canary/rollback từng service adapter nếu deploy quan trọng.
10. Ghi API version, artifact version, endpoint/region, owner và deprecation lifecycle trong decision record.

### 19.3. Khi API operation biến mất trong generated client

Đừng kết luận ngay Alibaba Cloud đã bỏ tính năng. Kiểm tra lần lượt:

- **Product** đã chọn đúng chưa? Không nhầm ECS với ECI/ESS/ACS.
- **API version** trong package có đúng không?
- Maven artifact version có đủ mới để chứa operation?
- Operation đã được public hay chỉ một release/region/edition hỗ trợ?
- Tên method/Request model mới khác, có casing hoặc pluralization khác?
- SDK Center code generated cho **Java V2.0** hay một SDK generation khác?
- Dependency/classpath đang tải **hai artifacts** gây nhầm imports?
- Maven IDE cache chưa reload hay repository proxy cũ?
- Có **API authorization** cho operation mới không?
- Nếu API bị deprecated, migration guide và thay thế hiện tại là gì?

### 19.4. Một product có nhiều API surfaces

Ví dụ **Function Compute** có các API quản tài nguyên **FC/2023-03-30** và các hình thức runtime invocation/trigger. **RDS** có management API và SQL endpoint. **RocketMQ** có management API và gRPC message transport. Cần đọc **documentation surface** trước khi chọn package.

Một số product gọi API bằng **RPC-style** hoặc **ROA-style**, cả hai có thể được V2 generated SDK che đi phần ký request. Nhưng nếu tự ký HTTP, không áp signature/canonical request rules từ một product cho mọi product. **Ưu tiên SDK đã sinh mã** thay vì tự viết signature provider khi không thật sự cần.
## 20. Bảo mật từ Maven dependency đến RAM và data plane

### 20.1. Phân lớp quyền thực thi

~~~mermaid
flowchart TD
    USER["Java application / workload identity"] --> CRED["STS / RAM role / OIDC provider"]
    CRED --> SDK["Product-specific Java SDK"]
    SDK --> MGMT["Management OpenAPI\nECS/VPC/RDS/FC"]
    SDK --> DATA["Data plane client\nOSS/RocketMQ/JDBC"]
    MGMT --> RAM["RAM action/resource policy"]
    DATA --> ACL["OSS bucket policy\nRocketMQ ACL/DB user"]
    MGMT --> AUDIT["ActionTrail / CloudMonitor"]
    DATA --> LOGS["SLS/ARMS + business audit"]
~~~

| Thành phần | Quyền nên cấp | Điều KHÔNG cấp mặc định |
|---|---|---|
| ECS inventory reader | ecs:DescribeInstances, relevant Describe APIs | ecs:RunInstances, DeleteInstance |
| VPC inventory reader | vpc:DescribeVpcs/VSwitches và mô hình scope | vpc:DeleteVpc, Attach network resources |
| FC deployer | Quyền cập nhật function cụ thể theo pipeline | AliyunFCFullAccess toàn account |
| OSS upload worker | oss:PutObject trong bucket/prefix lab | oss:DeleteBucket, public-read ACL |
| RocketMQ app consumer | Subscribe đúng topic/group theo instance ACL | Manage resource/OpenAPI privileges |
| RDS query service | SQL SELECT/UPDATE đúng bảng và database user | RDS cloud instance admin |
| Automation provisioner | Create + describe + tags, limits, idempotency | Permissions hủy tài nguyên ngoài scope |
| Audit/support operator | Read log/metrics, sanitized request IDs | Quyền đọc secrets/payload PII |

**Sự khác biệt lớn:** RAM policy cho OpenAPI ECS/VPC **không tự cho phép** Java app đọc RDS business rows hoặc gửi message vào RocketMQ. Data-plane client cần quyền/credential riêng theo product.

### 20.2. Secrets và ephemeral tokens

- Không lưu AccessKey trong **Git, Dockerfile, Spring application.yml, logs, CloudFlow input/output hoặc request headers**.
- Không gắn root AK vào CI runner; dùng RAM role/STS/OIDC có thời hạn khi có thể.
- Không in **getCredential().getAccessKeySecret()** để debug.
- Dùng **Secrets Manager/KMS** khi cần credential cho external product; quản rotation/expiry.
- Gắn **least privilege** tới resource ARN/bucket prefix/topic cụ thể khi service hỗ trợ.
- Tách **dev/staging/prod accounts và roles**; không dùng profile admin từ laptop trong pod production.
- Đặt service-to-service authentication/HTTPS, không chấp nhận **ignoreSSL=true** ở production.
- Kiểm tra các bản copied logs/dumps, đặc biệt exception.getData(), last request, DLQ message body.

### 20.3. SCA và supply-chain governance

Một dependency được ký/nằm ở Maven Central không tự chứng minh an toàn. Cần:

1. Lấy **groupId/artifactId/version từ SDK Center/tài liệu chính thức**.
2. Pin version trong POM hoặc version catalog; không dùng **LATEST/RELEASE/dynamic range**.
3. Scan Maven dependencies và transitive Tea/HTTP/Jackson/Netty/JDBC libraries theo công cụ tổ chức.
4. Có **SBOM** và đánh dấu thư viện **unsupported/EOL**, đặc biệt Classic SDK V1 hoặc SDK preview.
5. Chỉ bump dependency sau security/release review và sandbox regressions.
6. Quản nguồn Maven repo/mirrors; không cho phép artifact shadowing hoặc dependency confusion.
7. Kiểm tra **License/Support** của OSS/RocketMQ open-source client và các plugin Spring Boot.
8. Với runtime container, pin image và JDK patch version.
9. Bảo vệ môi trường build, signing và deploy approval.
10. Có rollback một adapter khi SDK update làm lỗi toàn ứng dụng.

### 20.4. Lộ trình cấp quyền cho bài thực hành

Không yêu cầu user gửi AccessKey trong chat. Nếu thiếu quyền:

- Nhờ account admin cấp một **RAM user/role read-only** có ECS Describe trong sandbox.
- Kiểm tra session credentials được inject vào đúng environment.
- Chỉ thử **DescribeInstances** hoặc **DescribeRegions**, không RunInstances.
- Với OSS, dùng **private test bucket riêng**, object prefix lab, chi phí nhỏ.
- Với RocketMQ, chỉ thử trên **test topic/group**, không trên event production.
- Thu hồi role/tokens và cleanup sau lab, lưu audit mà không lưu raw secrets.

## 21. Observability: biến SDK call thành số liệu vận hành được

### 21.1. Các thuộc tính nên thu thập

| Thuộc tính | Vì sao cần | Lưu ý |
|---|---|---|
| product | ECS/VPC/OSS/RocketMQ/RDS | Tag cardinality thấp |
| sdk_generation | V1.0/V2.0/OSS-V2/gRPC | Chẩn đoán API mismatch |
| api_version | ECS 2014-05-26 | Không nhầm với Maven release |
| sdk_artifact_version | ecs20140526:5.3.0 | Reproduce bugs |
| operation | DescribeInstances/PutObject | Phân loại read vs mutate |
| endpoint_type | public/VPC | Không log URL kèm secret |
| region | cn-hangzhou | Residency/network |
| duration_ms | P50/P95/P99 | SLO và timeout tuning |
| response_code | 2xx/4xx/5xx/transport | Error budget |
| error_code | UnauthorizedOperation/Throttling | Phân loại remediation |
| retry_attempts | 0/1/2 | Retry storm |
| request_id | Server request identifier | Support correlation, log có kiểm soát |
| principal_type | ECS role/RRSA/STS | Không bao gồm access token |
| idempotency_key_hash | Hash/logical action ref | Tránh log raw client token nếu sensitive |

**Không dùng instance IDs/secret values làm metric labels có cardinality cao**. Thay vì đó đưa những IDs cần thiết vào structured logs/traces với retention/access kiểm soát.

### 21.2. Luồng tracing

~~~mermaid
sequenceDiagram
    participant API as Spring Boot REST
    participant AD as ECS V2 Adapter
    participant CLOUD as Alibaba Cloud OpenAPI
    participant LOG as SLS / ARMS
    API->>AD: List instances (traceId)
    AD->>CLOUD: DescribeInstances(region, page)
    CLOUD-->>AD: Response(RequestId)
    AD->>LOG: operation, requestId, duration, status
    AD-->>API: business DTO with safe fields
~~~

Distributed trace không tự gắn request ID của Alibaba Cloud với trace ID của Spring Boot nếu không có instrumentation/adapter. Tại error boundary, ghi **product + operation + requestId + correlationId + sanitized error code**, đủ cho đội vận hành tra lại.

### 21.3. Alert theo symptom và hậu quả

- **Throttling tăng:** giảm concurrency hoặc xin quota, không retry storm.
- **CredentialException:** role/profile hết hạn hoặc endpoint STS/IMDS không tới được.
- **403 tăng sau deploy:** RAM policy/role assume/auth change.
- **Timeout chỉ trên VPC endpoint:** DNS/VPC route/SG khác public.
- **Read API success nhưng item count thiếu:** pagination bug.
- **Create API success nhưng resource chưa READY:** eventual consistency/lifecycle; cần state polling.
- **SDK dependency update rồi NoSuchMethodError:** transitive runtime conflict, rollback artifact.
- **Latency tăng:** endpoint region khác, proxy, pool, SDK runtime/JDK.
- **Object Put success nhưng customer không đọc được:** OSS bucket policy/CNAME/CORS/access path.
- **RocketMQ producer connected nhưng không ACK:** gRPC/Remoting mismatch, instance ACL, network.

**Cùng một HTTP 200 không chứng minh business workflow đã hoàn tất.** Ví dụ ECS CreateInstance trả InstanceId nhưng còn CREATING; OSS PutObject ACK chỉ xác nhận write theo service semantics, không chứng minh downstream đã scan file.

### 21.4. Trình tự debug có thể tái tạo

1. Lấy **product, API version, Maven artifact version và JDK version**.
2. Xác định region/endpoint/network, operation, request parameters đã che data nhạy cảm.
3. Xác nhận RAM/STS identity, permission và resource ARN.
4. Đọc error code/HTTP status/request ID, phân loại network/permission/invalid parameters/throttling.
5. So một **OpenAPI Explorer read-only call** với SDK call cùng operation/region/identity tương đương.
6. Kiểm tra SDK Center sample, endpoint resolver và Maven dependency tree.
7. Nếu lỗi chỉ trên ACK/ECS, kiểm tra DNS/VPC/NAT/metadata/OIDC.
8. Thử trên sandbox với minimal payload và bounded retry.
9. Ghi quyết định sửa trong incident/change record.
10. Không deploy fix chỉ dựa vào việc **tăng RAM role lên Admin**.

## 22. Chi phí: chọn sai SDK có thể làm tăng bill

### 22.1. SDK library thường không phải phần bill lớn nhất

| Loại chi phí | Ví dụ | Cách kiểm soát |
|---|---|---|
| OpenAPI request usage/quota | APIs có rate limit, một số thao tác phí | Chọn operations đúng, cache/limits |
| ECS/VPC resources | RunInstances/CreateDisk/EIP/NAT | Test read-only, approval, lifecycle |
| OSS object API | PutObject/GetObject/List + storage/egress | Batch, lifecycle, private VPC |
| RDS/PolarDB | Instances, backup, SQL workload | Connection pooling, tránh query spam |
| RocketMQ/Kafka | Broker instances, message traffic, retention | Right-size, retry bounded |
| Function Compute | Invocation/memory/time | Không retry vô hạn |
| NAT/public egress | Data transfer giữa vùng/dịch vụ | Dùng private endpoint khi khả thi |
| CloudMonitor/SLS/ARMS | Logs/metrics/trace ingestion/retention | Sampling/redaction |
| CI/rebuild costs | Dependency updates, integration tests | Pin artifact, deterministic builds |
| Incident remediation | Duplicate resources, security exposure | ClientToken/idempotency, governance |

**OpenAPI Explorer “Initiate Call” có thể thực hiện hành động thật**, nên không dùng các lệnh **RunInstances/CreateDisk/CreateBucket** trên account production chỉ để chứng minh SDK hoạt động.

### 22.2. Ví dụ phí tăng từ retry không idempotent

Giả sử một batch cần tạo **20 ECS instances**, nhưng app gửi **RunInstances 2 lần** cho mỗi operation vì response timeout và không dùng ClientToken. Nếu lệnh trùng thật sự tạo máy, có thể thành **40 instances** bị tính phí, dù doanh nghiệp chỉ cần 20. Thực tế số lượng còn tùy quota, API semantics và parameters; đây là **tình huống giả định** để minh họa.

Với ClientToken giữ ổn định, ECS có cơ chế idempotency cho operations hỗ trợ, giảm rủi ro duplicate provisioning. Tuy nhiên nếu API action không hỗ trợ token hoặc token đã vượt retention, vẫn cần **resource reconciliation**.

### 22.3. Chi phí của pagination và polling

Giả sử một application gọi **DescribeInstances** mỗi 5 giây cho **30 accounts × 10 regions**, tương đương:

\[
30 \times 10 \times 12 = 3600\ \mathrm{calls/minute}
\]

Chưa kể nhiều pages, retries và users. Không cần mỗi người dùng trigger một full inventory scan khi xem dashboard; nên dùng **inventory cache, event-driven refresh, change detection** và API quotas. Nếu cần state polling sau Create, dùng **bounded exponential interval** thay vì while(true) không ngủ.

### 22.4. Chi phí còn nằm ở thời gian phản hồi

Một SDK sync với read timeout dài có thể chiếm nhiều servlet threads, khiến API Gateway/ALB timeout và tạo retries của client. Async SDK có thể giảm blocking nhưng phải có concurrency cap; nếu không, nó tạo số requests lớn hơn quota. Chọn dựa trên **SLO và throughput thực tế**, không xem async luôn rẻ hơn.

## 23. Troubleshooting matrix: đúng artifact vẫn có thể sai cách dùng

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
|---|---|---|
| Package **com.aliyun.ecs20140526** không tồn tại | Cài V1 aliyun-java-sdk-ecs hoặc artifact sai | SDK Center + Maven dependency tree |
| **NoSuchMethodError** Tea | Transitive jar conflict | Maven tree, pin tested version |
| **ClassNotFoundException** credentials | Thiếu credentials-java hoặc version không tương thích | Product SDK transitive libs |
| **Cannot invoke getCredential() because null** | SDK client Config không có credential/AK | Provider chain setup |
| **CredentialException unable to get credentials** | Không có nguồn auth, STS/IMDS bị chặn | Workload role/profile/network |
| **Forbidden** sau migrate | Identity hoặc permission scope thay đổi | RAM role, ActionTrail |
| **Endpoint can't operate this region** | Region/host không khớp | API portal endpoints |
| **SSLHandshakeException** | Proxy/TLS truststore | CA/hostname, không disable SSL |
| **DescribeInstances trả 10 rows** | Chỉ đọc page 1 | Pagination contract |
| **RunInstances tạo trùng** | Retry thiếu ClientToken | Operation ledger/ClientToken |
| **OSS V2 class không tồn tại** | Đã cài OSS V1 hoặc SDK chưa hỗ trợ | Artifact/product SDK docs |
| **OSS 403 AccessDenied** | Bucket policy/RAM/region mismatch | OSS role/bucket prefix |
| **OSS public endpoint bị chặn** | Region/account/CNAME policy | OSS documentation 2025+ |
| **RocketMQ gRPC handshake fail** | Cài Remoting client với gRPC endpoint | SDK protocol matrix |
| **Kafka producer auth fail** | SASL_SSL/mechanism/bootstrap sai | Kafka instance connection info |
| **JDBC SELECT fail, RDS OpenAPI works** | DB credentials khác RAM | SQL GRANT/VPC |
| **SDK calls bị throttled** | Per-API quota hoặc retry storm | CloudMonitor/API metrics |
| **Request model method không có** | API version/Maven release không đúng | SDK Sample Code |
| **JDK UnsupportedClassVersionError** | SDK/transitive build yêu cầu Java mới hơn | Java version and release notes |
| **UnknownHostException chỉ trên ACK** | Pod DNS/VPC/NetworkPolicy/egress | Resolve endpoint inside pod |
| **Response 200 nhưng resource thiếu** | Eventual consistency/state chưa READY | Poll lifecycle + region |
| **IDE compile okay, runtime fails** | Shaded JAR/dependency conflicts | Runtime dependency tree |
| **Credentials làm mới lỗi sau 1 giờ** | STS refresh/reachability/clock skew | Token expiry/IMDS/OIDC |
| **Nhiều SDK clients cùng class Client** | Java imports naming conflict | Fully qualified package names |
| **SDK generated model thay đổi breaking** | SDK artifact update chưa test | Pin/release notes/contract tests |

### 23.1. Điều tra theo thứ tự giảm rủi ro

1. **Không thay đổi production RAM policies** chỉ để thử.
2. Xác minh Maven coordinates/api version/client class.
3. Xác minh credential identity (không in AK).
4. Xác minh product endpoints/region/VPC/DNS.
5. Kiểm tra operation docs + permissions.
6. Thử read-only call với timeout/retry hợp lý.
7. Thêm requestId/traceId logging redacted.
8. Nếu phải thử side-effect API, dùng sandbox riêng/ClientToken/approval.
9. Sửa nguyên nhân, không chỉ tăng timeout/threads.
10. Test regression cùng SDK/JDK/version lock trước deploy.

## 24. Lab end-to-end: lựa chọn và dùng Java SDK cho ECS/OSS

**Mục tiêu:** áp dụng quy trình **Product → API Version → SDK Generation → Maven Artifact → Endpoint → RAM Identity → Request/Response**; chứng minh ứng dụng Java có thể gọi read-only ECS API và phân biệt với OSS V2 data plane. Lab được thiết kế để **không cần tạo ECS**, không thao tác production. Nếu chưa có account/credential, vẫn có phần thiết kế trên giấy.

### 24.1. Điều kiện và phạm vi

| Hạng mục | Yêu cầu |
|---|---|
| Môi trường | Alibaba Cloud sandbox có owner và budget |
| Runtime | **JDK 17** cho demo; SDK Java V2 nói chung hỗ trợ Java 8+ |
| Build | Maven/IDE với truy cập dependencies chính thức |
| ECS | Một region được product hỗ trợ; có thể **không có instance nào** |
| Credential | RAM read-only role/STS, tuyệt đối không root AK |
| Permissions | **ecs:DescribeInstances** trong scope phù hợp |
| Endpoint | Tra **ECS API Portal** cho region tương ứng |
| Network | HTTPS, VPC/private nếu workload nằm trong VPC và product hỗ trợ |
| OSS mở rộng | Private lab bucket + object prefix riêng, **oss:PutObject** |
| Chi phí | OpenAPI calls/OSS requests có thể có bill nhỏ, không tạo VM |
| Vệ sinh | Không ghi secrets vào Git, console output hoặc screenshots |
| Cleanup | Xóa chỉ object lab tạo và thu hồi credentials tạm đã cấp |

### 24.2. Phần A — Viết bảng quyết định SDK trước khi code

Điền các ô cho từng yêu cầu:

| Yêu cầu | Loại thao tác | Chọn SDK | Vì sao? |
|---|---|---|---|
| Liệt kê ECS ở region | Control plane read | **ecs20140526 V2.0** | DescribeInstances OpenAPI |
| Xem danh sách vSwitches | Control plane read | **vpc20160428 V2.0** | VPC Describe |
| Đọc orders trong RDS | SQL data plane | **JDBC/MySQL driver** | Không dùng RDS OpenAPI |
| Upload tài liệu OSS | Object data plane | **alibabacloud-oss-v2** | OSS-specific client |
| Gửi sự kiện OrderCreated | Messaging data plane | **rocketmq-client-java** cho 5.x gRPC | Không dùng management OpenAPI |
| Tạo RocketMQ topic qua API | Control plane | SDK từ RocketMQ OpenAPI version được portal cung cấp | Không dùng producer gRPC |
| Deploy Function Compute function | Control plane | **fc20230330 V2.0** | FC API version 2023-03-30 |
| Gọi Spring REST service nội bộ | Application HTTP API | HTTP/WebClient/Feign | Contract app, không phải Alibaba SDK |

**Chỉ khi chọn đúng loại thao tác** mới có ý nghĩa kiểm tra phiên bản. Nhầm data plane và control plane là lỗi kiến trúc, không phải lỗi Maven đơn thuần.

### 24.3. Phần B — Tìm API từ portal

1. Mở **OpenAPI Explorer** và tìm ECS.
2. Chọn **API Version 2014-05-26**.
3. Chọn **DescribeInstances**.
4. Đọc **RegionId, PageNumber/PageSize, InstanceIds/Tags**, quyền cần thiết và limits.
5. Mở **SDK Sample Code → V2.0 → Java**, ghi dependency artifact và version portal hiển thị.
6. Đối chiếu dependency **com.aliyun:ecs20140526:5.3.0** như một phiên bản **được tài liệu 04/2026 minh họa**, nhưng nếu portal đã có bản mới thì lập decision record cho bản đang chọn.
7. Xác minh endpoint của region sandbox, không sao chép **cn-hangzhou** nếu thực tế chọn region khác.
8. Không bấm **Initiate Call** khi operation không rõ có làm thay đổi resource hay phát sinh phí không.

**Kết quả mong đợi:** ghi một dòng gồm **Product=ECS, API version=2014-05-26, Operation=DescribeInstances, SDK V2.0, Java package=com.aliyun.ecs20140526** và Maven coordinates được xác minh.

### 24.4. Phần C — Chuẩn bị dự án Java

Dùng POM ở mục 6, có thể **chỉ giữ dependency ECS** cho bài chính. Cấu hình **ALIBABA_CLOUD_REGION_ID** và **ALIBABA_CLOUD_ECS_ENDPOINT** đúng region/endpoint. Provider chain sẽ tìm credentials theo môi trường.

Ví dụ cấu hình **không chứa secret**:

~~~text
ALIBABA_CLOUD_REGION_ID=cn-hangzhou
ALIBABA_CLOUD_ECS_ENDPOINT=ecs.cn-hangzhou.aliyuncs.com

Credential source:
- ECS instance RAM role; or
- ACK RRSA/OIDC role; or
- approved temporary RAM/STS credentials in local sandbox
~~~

**Không xuất AccessKey ra terminal để chụp màn hình**, không đặt secrets trong application.properties được commit. Chạy **EcsReadOnlyDemo** ở mục 7 sau khi cấu hình đúng; người học nên có thể build/run từ Maven/IDE, nhưng không cần cấp create permission.

### 24.5. Phần D — Đọc ECS và kiểm tra lỗi permission

Các test:

1. **Valid sandbox role:** DescribeInstances trả thành công kể cả khi danh sách rỗng.
2. **Region/endpoint mismatch:** trong một test client riêng, dùng endpoint sai để quan sát lỗi có kiểm soát, không đổi global env prod.
3. **Missing credential:** chạy local test process không có nguồn credential; SDK phải báo cấu hình thiếu, không fallback root.
4. **Permission denied:** dùng **role test riêng** không có ecs:DescribeInstances, xác minh lỗi 403/UnauthorizedOperation; không revoke role production.
5. **Pagination:** nếu sandbox có hơn pageSize instances, lặp pages đúng contract và so tổng; nếu không, chạy unit test với mocked pages.
6. **Retry read-only:** mô phỏng network timeout bằng test transport/mock để kiểm tra RuntimeOptions; không tạo flood tới ECS API.
7. **Structured logs:** ghi product/operation/region/latency/errorCode/requestId, không in instance IPs/private tags.
8. **Clock/security:** xác minh HTTPS certificate validation vẫn bật.

Khi không có tài khoản cloud thật, thực hiện **request/response unit tests** với fixture hợp lệ và viết bảng lý do. Không coi việc compile thành công là bằng chứng API permission trong cloud cũng hoạt động.

### 24.6. Phần E — Nhận diện sai loại SDK qua imports

Cho đoạn code:

~~~java
import com.aliyun.oss.OSSClient;
import com.aliyun.ecs20140526.Client;
import com.aliyun.sdk.service.oss2.OSSClientBuilder;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
~~~

Trả lời:

- **com.aliyun.oss.OSSClient** thuộc gia đình **OSS Java V1**, không dùng trực tiếp như V2 class.
- **com.aliyun.ecs20140526.Client** thuộc **ECS OpenAPI V2**.
- **com.aliyun.sdk.service.oss2.OSSClientBuilder** thuộc **OSS Java V2**.
- **org.apache.rocketmq.client.apis.ClientServiceProvider** thuộc **RocketMQ 5.x gRPC client**.

Đặt các client phía sau **đúng adapter interfaces**; tránh import hai class tên **Client** gây nhầm nếu một file làm việc với ECS và credentials đồng thời. Dùng **fully qualified names** khi cần.

### 24.7. Phần F — OSS V2 lab tùy chọn

Chỉ làm nếu có **private test bucket riêng**:

1. Tìm tài liệu **OSS Java SDK V2**, xác minh current artifact/status và bucket region.
2. Cài **com.aliyun:alibabacloud-oss-v2** phiên bản đã phê duyệt.
3. Cấu hình **OSS_ACCESS_KEY_ID/SECRET** thông qua provider lab hoặc chuyển sang workload role/provider được OSS V2 hỗ trợ; không ghi secrets vào code.
4. Dùng ví dụ **OssV2Lab** ở mục 9 với object key **sdk-lab-001/hello.txt** hoặc key có runId duy nhất.
5. Kiểm tra object tồn tại qua OSS Console/SDK khi có quyền **GetObject/HeadObject**; không cần public URL.
6. Dọn **đúng object key thuộc sở hữu lab** sau khi bảo đảm không được chia sẻ/cần audit; nếu bucket có Versioning, kiểm tra version-aware deletion.
7. Đóng OSSClient và xác nhận không còn storage/requests phát sinh bất thường.

**Test âm tính:** client OSS V2 không thể được thay bằng **ECS Client** để thực hiện PutObject, và việc có RAM ECS read-only permission không tự cấp quyền đọc OSS.

### 24.8. Phần G — RocketMQ SDK selection lab trên giấy

Một team có **RocketMQ 5.x instance** và app Spring Boot cần publish event. Điền:

~~~yaml
# Decision record minh họa, không phải cấu hình SDK.
product: ApsaraMQ for RocketMQ
instance_major: "5.x"
operation: PublishMessage
plane: message-data
preferred_protocol: gRPC-v2
artifact: "org.apache.rocketmq:rocketmq-client-java"
sdk_version_reference_2026: "5.2.2"
management_sdk_required: false
auth: instance ACL + TLS/network
fallback: Remoting only after compatibility assessment
~~~

Một team thứ hai cần **create topic** qua automation: operation thuộc **control plane**. Phải sang **RocketMQ OpenAPI Explorer** và chọn version/Java SDK phù hợp, **không dùng gRPC producer**.

**Kết quả:** người học giải thích vì sao cả hai đội cùng dùng RocketMQ nhưng Maven dependencies, auth và endpoints khác nhau.

### 24.9. Phiếu kiểm chứng

| Hạng mục | Kỳ vọng | Bằng chứng |
|---|---|---|
| Phân loại SDK | 8 yêu cầu được map đúng | Decision table |
| ECS API version | 2014-05-26 | OpenAPI Explorer |
| Maven artifact | ecs20140526 | pom.xml |
| SDK generation | V2.0 | SDK Center sample |
| ECS read-only | Thành công hoặc empty list hợp lệ | Sanitized result/requestId |
| Missing credential | Fail rõ, không in secret | Negative test |
| Permission deny | Role thiếu quyền bị từ chối | Sandbox evidence |
| Pagination | Không bỏ trang | Test/mocked pages |
| OSS V2 | Đúng artifact/namespace; object trong private bucket | Result/cleanup |
| RocketMQ | gRPC messaging khác management OpenAPI | Decision record |
| Security | Least privilege và không hardcode AK | Code inspection |
| Cost | Không tạo ECS/RDS resources | Billing/resource inventory |
| Cleanup | Lab objects/roles dọn theo approval | Checklist |

## 25. Tình huống thực tế: chọn SDK sai tạo lỗi gì?

### 25.1. Internal admin portal quản ECS + VPC

**Yêu cầu:** app cần liệt kê instances trong nhiều regions và vSwitches được cấp cho các workspaces.

**Chọn:** ECS **ecs20140526** và VPC **vpc20160428** theo API docs, mỗi product client có endpoint riêng, chung credentials provider có quyền read-only. Với nhiều regions, cache clients và batch results, dùng pagination, rate-limit và SLS request IDs.

**Không chọn:** SDK OSS, RDS JDBC, V1 SDK mới để tránh migration.

### 25.2. File service dùng OSS upload và ký URL

**Yêu cầu:** app upload tài liệu học viên, cung cấp signed URL ngắn hạn.

**Chọn:** OSS product SDK V2 khi version/feature supported, hoặc SDK OSS được team đã kiểm thử. Bucket private, least-privilege Put/Get, STS/role rotation, expiration của signed URL và CORS/CNAME policy.

**Không chọn:** ECS OpenAPI SDK hay một HTTP client tự ký request V1 khi OSS V2 đã hỗ trợ. Mọi signed URL có thể bị leak, nên giới hạn TTL và method.

### 25.3. Spring Boot Order Service gửi message RocketMQ 5.x

**Yêu cầu:** publish OrderCreated và nhận OrderPaid.

**Chọn:** **org.apache.rocketmq:rocketmq-client-java** gRPC v2 (nếu instance support) hoặc Spring starter đúng protocol, triển khai eventId/idempotency, retries, consumer group và DLQ.

**Không chọn:** OpenAPI management SDK để gửi message, hoặc RabbitMQ AMQP client vào RocketMQ endpoint.

### 25.4. DevOps CI/CD tự deploy Function Compute

**Yêu cầu:** tạo hoặc cập nhật functions và triggers.

**Chọn:** FC/2023-03-30 product API, Java V2 **fc20230330** theo docs và SDK Center, dùng RAM role chính xác, không dùng root. Kiểm tra side-effect operations, egress, quota, rollback và deploy version/alias.

**Không chọn:** Java Function Compute runtime handler library rồi nghĩ nó có đủ management API client methods.

### 25.5. RDS báo Unauthorized trong SQL nhưng OpenAPI chạy được

**Yêu cầu:** đọc business orders.

**Chọn:** JDBC/ORM với DB user permissions; cần RDS VPC connectivity. OpenAPI credentials không trao SQL privileges.

**Sai lầm:** tăng AliyunRDSFullAccess để xử lý SQL SELECT denied; điều này mở rộng cloud management access mà không giải quyết DB GRANT.

### 25.6. Nâng RocketMQ 4.x lên 5.x

**Yêu cầu:** chuyển từ Remoting/ONS TCP sang gRPC.

**Chọn:** đánh giá instance/protocol compatibility matrix và gRPC SDK supported version, migration theo nhóm/consumer ID/ordering/retry/transaction type; data-plane change cần regression trước cutover.

**Không chọn:** chỉ đổi số version Maven trên artifact Remoting rồi kỳ vọng gRPC behavior.

### 25.7. Workload ACK gặp lỗi permission sau khi dùng RRSA

**Yêu cầu:** ECS DescribeInstances từ pod.

**Chọn:** OIDC role credential provider, RAM role có Describe permission và đúng endpoint. Kiểm tra default chain không bị static AK env ghi đè; token file và STS reachability.

**Không chọn:** mount long-term root AK vào Secret cho mọi pod hoặc mở tất cả IAM permissions.

### 25.8. Nhiều service SDK Java trong cùng Spring Boot fat JAR

**Yêu cầu:** app dùng ECS, VPC, FC, OSS V2.

**Chọn:** pin dependencies, kiểm Maven tree, scan Tea/HTTP transitive versions, isolate product-specific adapters; thử packaged runtime JAR (không chỉ IDE). Product OSS V2 có runtime riêng.

**Không chọn:** import mọi generated models vào public controllers, dùng dynamic Maven version hoặc ignore NoSuchMethodError.
## 26. Checklist chọn SDK và điều kiện nghiệm thu production

### 26.1. Tài liệu tối thiểu trước khi viết code

Một change proposal sử dụng Alibaba Cloud Java SDK nên trả lời được:

1. **Mục đích:** request thực hiện điều gì, có side effect hoặc phí không?
2. **Product:** ECS, VPC, FC, OSS, RDS, RocketMQ hay sản phẩm nào?
3. **Plane:** management OpenAPI, storage data plane, messaging protocol, JDBC SQL hay REST application API?
4. **API version:** YYYY-MM-DD nào được portal hỗ trợ cho operation?
5. **SDK generation/protocol:** V2.0 Darabonba, OSS V2, RocketMQ 5.x gRPC, Kafka/AMQP?
6. **Artifact:** Maven groupId/artifactId/version nào, được SDK Center chứng thực?
7. **Java runtime:** SDK/JDK/Boot/runtime libraries có tương thích?
8. **IAM:** runtime identity và RAM/ACL/SQL permissions tối thiểu?
9. **Network:** region/endpoint/VPC/TLS/proxy và data residency đã xác minh?
10. **Call semantics:** timeout, pagination, retries và idempotency?
11. **Failure model:** 403, 429, timeout, eventual consistency, quota và schema/model mismatch?
12. **Observability:** request IDs, logs redacted, latency và alert?
13. **Cost:** side-effect resources, calls/egress/retries và budget owner?
14. **Test:** sandbox, negative permissions, faults, canary/rollback?
15. **Lifecycle:** ai theo dõi deprecation, CVEs, release notes và SDK upgrade?

### 26.2. Ma trận ra quyết định ngắn cho team Java

| Nếu yêu cầu là... | Chọn... | Tránh... |
|---|---|---|
| Describe/Run ECS | ECS OpenAPI Java V2 theo API version | OSS SDK hoặc V1 code dùng cùng import |
| Describe/Create VPC | VPC OpenAPI Java V2 theo API version | ECS Client thay cho VPC |
| Deploy FC | FC/2023-03-30 Java V2 theo docs | Function runtime handler SDK |
| Put/Get OSS object | OSS Java SDK V2 hoặc version chuyên dụng được support | ECS-style naming tự đoán |
| Query RDS MySQL | JDBC/MySQL driver | RDS OpenAPI manager |
| Manage RDS instance | RDS OpenAPI SDK đúng product API version | JDBC để resize cloud instance |
| Produce/Consume RocketMQ 5.x | RocketMQ gRPC SDK nếu tương thích | RocketMQ management OpenAPI client |
| Produce/Consume Kafka | Kafka Java client | RocketMQ/RabbitMQ client |
| Produce/Consume RabbitMQ | AMQP client | Kafka bootstrap API |
| Get resource metric/log | SDK SLS/CloudMonitor đúng operation | Tự scrape endpoint sai quyền |
| Call internal REST API | HTTP client phù hợp contract | Alibaba SDK nếu API không phải cloud management |
| Build async high throughput | Supported Java async SDK | Unbounded threads + retry storm |

### 26.3. Conditions of done cho một integration

- Mọi dependencies **pin exact versions**, Maven runtime không có classpath conflict.
- SDK family/API version/endpoint/region đã được ghi trong ADR.
- Workload dùng **least-privilege temporary identity**; không có root/long-term AK trong repository.
- Read-only queries có **pagination** và bounded calls; mutation có ClientToken/idempotency khi hỗ trợ.
- Timeout và retry budget được cấu hình theo API semantics.
- Error codes/request ID được map thành business-safe errors/structured logs.
- TLS, VPC/private DNS, proxy/egress đã được kiểm thử.
- SDK client lifecycle được quản đúng, không tạo mới cho mỗi HTTP request.
- Nâng version có release notes, dependency/SCA scan và regression tests.
- Có bằng chứng thử **permission denied, invalid endpoint, throttling, unexpected empty page**.
- Gọi create/delete chỉ trên môi trường được phê duyệt, có rollback và chi phí được chấp thuận.
- Dữ liệu/metadata nhạy cảm không bị log hoặc trả qua public REST API.
- On-call có runbook và ai chịu trách nhiệm theo dõi support lifecycle.

## 27. Câu hỏi tự đánh giá

1. OpenAPI khác SDK Java ở điểm nào?
2. Product code, API version và Maven release version có phải một thứ?
3. Trong **com.aliyun:ecs20140526:5.3.0**, dãy 20140526 và 5.3.0 lần lượt là gì?
4. Vì sao ECS API version 2014-05-26 vẫn có thể được dùng với SDK release 2026?
5. SDK generation V2.0 khác OSS Java SDK V2 ra sao?
6. RocketMQ 5.x SDK version có phải OpenAPI API version không?
7. Khi nào dùng Alibaba Cloud OpenAPI SDK thay cho JDBC?
8. Vì sao RDS management permission không tự cấp SQL SELECT?
9. Đọc/ghi OSS object nên chọn SDK nào?
10. Với RocketMQ 5.x gRPC, artifact Java là gì?
11. Với RocketMQ Remoting, artifact có giống gRPC không?
12. Khi nào dùng kafka-clients hoặc AMQP Java client?
13. Trên OpenAPI Explorer, vì sao phải chọn API version **trước** khi copy SDK sample?
14. Có nên dùng Initiate Call cho RunInstances trong account production để thử code không?
15. SDK Sample Code cung cấp những thông tin nào ngoài code snippet?
16. V2.0 SDK và V1.0 khác Java package namespace ra sao?
17. Tại sao không search/replace imports V1 thành V2 rồi deploy ngay?
18. Có thể coexist V1 và V2 trong một Java project không?
19. Khi nào nên giữ V1 tạm thời thay vì big-bang migration?
20. Darabonba/Tea runtime có những dependency thường gặp nào?
21. Vì sao nên pin Maven dependencies thay vì dùng latest/dynamic range?
22. Vì sao dependency tree quan trọng khi thêm ECS, VPC và FC cùng lúc?
23. Generated Request/Response models có nên dùng trực tiếp làm public REST DTO không?
24. ECS Java SDK V2 client có tên package nào?
25. Config của SDK V2 chứa những loại thông tin gì?
26. RuntimeOptions dùng để điều chỉnh gì?
27. RuntimeOptions và Config, cái nào ưu tiên khi cùng set timeout?
28. SDK V2 Java mặc định auto-retry có bật không theo tài liệu 2025/2026?
29. Vì sao không bật automatic retries bừa bãi cho RunInstances?
30. ClientToken có vai trò gì khi ECS API timeout?
31. Nếu cùng ClientToken nhưng payload khác thì API có thể trả gì?
32. Default Credentials provider chain hoạt động thế nào?
33. Khi chạy trên ECS, nên chọn loại credential nào?
34. Khi chạy trên ACK, RRSA/OIDC có lợi gì so với static AK?
35. Những biến nào giúp Credentials tool nhận OIDC role?
36. Vì sao không nên dump credentials/lastRequest để debug?
37. RAM và RocketMQ instance ACL có phải cùng một quyền?
38. RegionId khác endpoint như thế nào?
39. Khi nào cần dùng network VPC endpoint?
40. Tại sao config network=vpc không tự áp cho mọi product?
41. Nếu endpoint trả 404 API not found, nên kiểm gì?
42. Nếu app chỉ thấy 10 ECS instances, điều gì có thể sai?
43. PageNumber pagination khác NextToken pagination thế nào?
44. TeaException và TeaUnretryableException khác nhau trong xử lý lỗi ra sao?
45. RequestId khác ClientToken và traceId thế nào?
46. Khi nào chọn SDK Java async thay cho sync?
47. Java async SDK có bảo đảm ECS mới tạo đã Running ngay không?
48. Vì sao không tạo Product Client mới cho mỗi HTTP request?
49. Những metric nào nên quan sát khi gọi OpenAPI?
50. Trong lab, bằng chứng nào đủ để xác nhận đã chọn SDK đúng và không tạo tài nguyên ngoài ý muốn?

### 27.1. Đáp án và hướng thảo luận

| Câu | Ý chính |
|---|---|
| 1–6 | SDK là client library; API version là hợp đồng operation; Maven release là thư viện; OSS V2 và RocketMQ 5.x là family riêng |
| 7–12 | Management vs data plane: JDBC cho SQL, OSS SDK cho objects, gRPC/Kafka/AMQP cho messages |
| 13–15 | SDK Center/Explorer xác nhận product/version/operation, IAM/endpoints và sample; Initiate Call thực hiện API thật |
| 16–19 | V1 com.aliyuncs khác V2 com.aliyun; có thể coexist khi migration theo modules |
| 20–24 | Tea runtime/dependency graph, pin versions, adapter boundary; ECS com.aliyun.ecs20140526 |
| 25–31 | Config/RuntimeOptions, retries disabled mặc định, ClientToken bảo vệ một logical operation |
| 32–36 | Default chain, ECS RAM role, ACK OIDC, STS auto refresh và không log credentials |
| 37–41 | RAM vs product ACL, đúng RegionId/Endpoint, VPC/TLS và API operation |
| 42–45 | Pagination, error taxonomy, requestId khác ClientToken/traceId |
| 46–50 | Async cần concurrency controls, cloud resource vẫn eventual; reuse clients, quan sát metrics và sandbox evidence |

## 28. Tài liệu chính thức Alibaba Cloud

Các tài liệu sau được đối chiếu tới **29/11/2026**. Đường dẫn đưa về hướng dẫn chính thức/portal để người học tra **SDK version thực tế, API version và yêu cầu region**. Các số Maven được ghi trong bài là **minh họa tại thời điểm tài liệu**, không cam kết newest stable release cho mọi account.

### 28.1. OpenAPI Explorer, SDK V1/V2 và Java

- [OpenAPI Explorer](https://api.alibabacloud.com/) — tìm product, API version, operations, endpoint, IAM action và SDK code.
- [SDK code generation (21/06/2026)](https://www.alibabacloud.com/help/en/openapi/user-guide/sdk-code-is-automatically-generated) — chọn ECS/2014-05-26/DescribeRegions và Java SDK V2.
- [SDK Version Support Matrix (24/09/2026)](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix) — SDK V2 GA, Java 8+, V1 support.
- [Differences between V1 and V2 SDKs](https://www.alibabacloud.com/help/en/sdk/product-overview/differences-between-v1-and-v2-sdks) — naming, migration, Java examples.
- [Upgrade V1 SDK to V2 SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/upgrade-v1-sdk-guide) — phased migration, compatibility.
- [Integrate Java SDK V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — SDK Center, authentication và API calls.
- [Java SDK V2 common dependencies and Config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Tea runtime, credentials, endpoint/network/timeout.
- [Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — credential errors, endpoints, request failures và code.
- [Manage Java V2 credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — access_key/STS/RAMRoleARN/ECS role/OIDC/default provider chain.
- [Configure SDK endpoints](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-configuration) — region, network VPC, explicit endpoints.
- [Configure timeouts](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — RuntimeOptions vs Config, default connect/read timeout.
- [Java V2 automatic retries](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — automatic retry disabled default, network errors.
- [Java SDK architecture and sync/async](https://help.aliyun.com/en/sdk/developer-reference/read-write-mode) — Java async artifact/naming và architecture.

### 28.2. ECS, VPC và Function Compute

- [ECS Java SDK V2.0 call examples](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — ecs20140526, DescribeInstances, exceptions và Request/Response.
- [Create ECS using Java SDK V2](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-an-sdk-to-create-ecs-instances) — ECS/VPC Maven versions và automation (có tính phí nếu thực chạy).
- [Ensure ECS API idempotence with ClientToken](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — RunInstances, CreateDisk và ClientToken rules.
- [Function Compute SDK reference 2023-03-30](https://www.alibabacloud.com/help/en/functioncompute/sdk-reference-20230330) — fc20230330 Java artifact và product SDK.

### 28.3. OSS Java V1/V2 và data-plane SDK

- [OSS Java SDK V2 (documentation, preview 05/2026)](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — OSSClient, OSSAsyncClient, region, credentials.
- [OSS SDK quick start (12/10/2026)](https://www.alibabacloud.com/help/en/oss/user-guide/oss-sdk-quick-start) — OSS V2 Maven, Put/Get/Delete và CNAME policy note.
- [OSS Java SDK V1](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/) — com.aliyun.oss:aliyun-sdk-oss, V1 examples.
- [OSS V2 SDK source and release information](https://github.com/aliyun/alibabacloud-oss-java-sdk-v2) — official project, changelog/feature status.

### 28.4. RocketMQ Java protocol và OpenAPI distinctions

- [ApsaraMQ RocketMQ SDK version guide (27/08/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/release-notes-10) — gRPC vs Remoting, Maven coordinates và Spring starter.
- [ApsaraMQ RocketMQ SDK overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/overview-8) — protocol/instance compatibility.
- [ApsaraMQ RocketMQ Java sample code](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sample-code) — gRPC/Remoting producers and consumers.
- [RocketMQ 5.x vs 4.x compatibility](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/differences-between-apsaramq-for-rocketmq-4-x-instances-and-apsaramq-for-rocketmq-5-x-instances) — migration considerations.

**Kết luận:** để chọn SDK Java chính xác trên Alibaba Cloud, đừng bắt đầu bằng việc tìm một dependency có tên gần giống sản phẩm. Bắt đầu từ **thao tác thật và lớp chức năng (control plane hay data plane)**, sau đó tìm **Product → API Version → Operation → SDK generation/protocol → Maven artifact release → Region/Endpoint → Credentials/IAM**. Với SDK V2.0, OSS V2 và RocketMQ 5.x, hãy nhớ rằng chữ **“version” chỉ các thứ khác nhau**. Khi lựa chọn đi kèm **runtime compatibility, idempotency, pagination, quan sát, bảo mật và kiểm soát chi phí**, Java service có thể tích hợp và vận hành nhiều sản phẩm Alibaba Cloud mà không tạo rủi ro từ chính thư viện kết nối.
