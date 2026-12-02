# Khởi tạo OpenAPI client và cấu hình endpoint theo region trên Alibaba Cloud bằng Java

## 1. Tình huống thực tế: ứng dụng Java gọi API đúng dịch vụ nhưng sai region

Một nền tảng học tập vận hành **Spring Boot** trên **Elastic Compute Service (ECS)**, **Container Service for Kubernetes (ACK)** hoặc **Serverless App Engine (SAE)**. Ứng dụng cần tra cứu danh sách ECS instances phục vụ lớp học, kiểm tra cấu hình tài nguyên và thực hiện một số tác vụ vận hành qua **Alibaba Cloud OpenAPI**. Nhóm phát triển gặp các lỗi:

- Mã `DescribeInstances` chạy được ở máy lập trình, nhưng sang production trả về danh sách rỗng vì **region ID** bị cấu hình sai.
- Client được tạo bằng endpoint Singapore nhưng request lại truyền `RegionId=cn-hangzhou`; developer nhầm endpoint server với vị trí dữ liệu cần quản lý.
- Ứng dụng chạy trong VPC nhưng chọn **public endpoint** theo mặc định; một lần đổi route/NAT làm OpenAPI timeout.
- Developer tự ghép chuỗi `ecs.<region>.aliyuncs.com` cho mọi sản phẩm, trong khi có dịch vụ dùng **central endpoint**, endpoint map hoặc **VPC endpoint** với tên đặc thù.
- Credential nằm trong code Git hoặc dùng AccessKey của root account; rò rỉ khóa có thể dẫn tới quyền không mong muốn.
- Mỗi HTTP request khởi tạo lại Credentials Client và Alibaba Cloud Client, gây lãng phí connection pool và khó kiểm soát tần suất làm mới STS token.
- Khi OpenAPI trả `403`, nhóm sửa firewall thay vì kiểm tra **RAM action**, hoặc ngược lại khi bị DNS timeout lại cấp `AdministratorAccess`.

Bài này nằm trong chương **SDK và OpenAPI cho Java** của module **CLOUD_PROVIDERS_ALIBABA**, thuộc lộ trình tích hợp dịch vụ Alibaba Cloud vào ứng dụng Spring Boot: RAM, VPC, ECS, OSS, RDS, container/serverless, sự kiện, bảo mật, giám sát và kiểm soát chi phí.

**Mục tiêu trọng tâm:** xây dựng một OpenAPI client **đúng SDK generation, đúng identity, đúng service endpoint và đúng region tài nguyên**, có thể tái sử dụng trong Java/Spring Boot và đủ khả năng chẩn đoán lỗi kết nối.

### 1.1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Alibaba Cloud SDK V2.0 (Darabonba/Tea)**, **Classic SDK V1.0** và **Java Async SDK**.
2. Hiểu quan hệ giữa **region ID, service endpoint, request RegionId, public/VPC endpoints** và resource scope.
3. Tìm endpoint đáng tin cậy trên **OpenAPI Developer Portal** và tài liệu endpoint của sản phẩm.
4. Khởi tạo client `com.aliyun.ecs20140526.Client` qua `com.aliyun.teaopenapi.models.Config` và **Credentials tool**.
5. Dùng **default credential provider chain**, ECS instance RAM role, OIDC role cho ACK khi phù hợp, STS và nguyên tắc least privilege.
6. Viết `DescribeInstances` read-only với endpoint Singapore, tạo request và xử lý response/exception.
7. Cấu hình theo môi trường, dùng một client trên mỗi **service/region/network/credential boundary**.
8. Phân biệt xử lý **401/403, InvalidRegionId, endpoint resolving, DNS/SG, TLS, proxy, throttling**.
9. Thiết kế Spring Boot configuration/factory, timeout, retry và logging an toàn.
10. Thực hành positive/negative tests cho nhiều region, endpoint public/VPC và credential rotations.

### 1.2. Điều kiện và quy ước

- Bài sử dụng **Java 17 và Spring Boot 3.x** để minh họa, dù Alibaba Cloud SDK V2.0 có thể hỗ trợ Java 8+ theo maintenance matrix.
- **Không dùng root AccessKey.** Mọi ví dụ đọc thông tin hoặc cấu hình máy thử nghiệm; các thay đổi tài nguyên thật phải có phê duyệt.
- Mã ví dụ dùng **ECS OpenAPI 2014-05-26**, gói Maven `com.aliyun:ecs20140526`. Mã nguồn/endpoint của **OSS object API**, broker SDK RocketMQ/Kafka và Alibaba Cloud **OpenAPI** không có cùng client/protocol.
- `ap-southeast-1` biểu thị **Singapore** trong ví dụ; region và endpoint khác phải được tìm từ tài liệu **đúng sản phẩm**, không tự đoán.
- Không chạy các lệnh `RunInstances`, `DeleteInstance` hoặc sửa security group trong bài học này.
- Mọi `<>` placeholders, hostnames và IDs dùng trong lab phải được thay bằng thông số từ tài khoản được phép.

## 2. Mô hình OpenAPI và cách một Java client gửi yêu cầu

### 2.1. Các thành phần

~~~mermaid
flowchart LR
    APP["Spring Boot App<br/>ECS / ACK / SAE"] --> SDK["Alibaba Cloud Service SDK V2.0<br/>ECS Client"]
    CREDS["Credentials Client<br/>RAM Role / STS / OIDC"] --> SDK
    CFG["Tea OpenAPI Config<br/>endpoint · regionId · HTTPS"] --> SDK
    SDK --> DNS["DNS + TCP + TLS<br/>Public or VPC path"]
    DNS --> API["Alibaba Cloud ECS OpenAPI endpoint"]
    API --> RAM["Authenticate signature + RAM permissions"]
    RAM --> RESOURCE["Regional ECS resources"]
    API --> RESP["Response / RequestId / ErrorCode"]
    RESP --> SDK
~~~

| Thành phần | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Service SDK** | `com.aliyun.ecs20140526.Client` | Định nghĩa `DescribeInstancesRequest`, serializing/signing, response models |
| **OpenAPI Config** | `com.aliyun.teaopenapi.models.Config` | Chọn endpoint, region, HTTP transport settings và credential provider |
| **Credentials Client** | `com.aliyun.credentials.Client` | Lấy/làm mới AccessKey/STS/OIDC/instance-role credentials |
| **Endpoint** | `ecs.ap-southeast-1.aliyuncs.com` | Hostname của **ECS OpenAPI**, không phải IP ECS instance |
| **RegionId trong request** | `ap-southeast-1` | Chọn tài nguyên thuộc region để liệt kê/thao tác |
| **RuntimeOptions** | `com.aliyun.teautil.models.RuntimeOptions` | Timeout/proxy/retry cho lời gọi cụ thể |
| **RAM policy** | `ecs:DescribeInstances` | Cho phép/deny action trong cloud control plane |
| **RequestId** | Giá trị từ API response/error | Phục vụ support và trace |
| **Environment configuration** | `ALIYUN_ECS_REGION`, `ALIYUN_ECS_ENDPOINT` | Tách dev/staging/prod và vùng triển khai |

### 2.2. OpenAPI management endpoint khác data-plane endpoint

**ECS OpenAPI endpoint** giúp thao tác quản lý instance qua API (liệt kê, tạo, sửa). Nó không phải địa chỉ mà người học dùng để SSH hoặc gọi ứng dụng Spring Boot chạy trên ECS.

Tương tự:

- **RDS OpenAPI** quản lý DB instance; để chạy SQL phải dùng **RDS database connection endpoint**, JDBC và database credentials.
- **Object Storage Service (OSS)** có object request/signature/data API và SDK Java riêng; không thay OSS `getObject` bằng ECS OpenAPI client.
- **ApsaraMQ for RocketMQ** có broker data-plane endpoint; không dùng broker gRPC address làm OpenAPI endpoint.
- **EventBridge** có event bus APIs và connections/targets; mỗi loại request có endpoint/identity riêng.

**Dùng đúng service client cho đúng API operation.** Không có một `Client` ECS duy nhất gọi được tất cả RPC/ROA của mọi sản phẩm mà vẫn giữ type-safe requests.

### 2.3. Alibaba Cloud SDK V2.0 hỗ trợ RPC và ROA

Alibaba Cloud cung cấp nhiều kiểu OpenAPI, phổ biến:

- **RPC style**: action-oriented operations như `DescribeInstances`.
- **ROA style**: resource-oriented paths/verbs trong một số sản phẩm.

SDK V2.0 được sinh từ **Darabonba**, nhằm thống nhất việc dựng request, signing và error handling trên nhiều kiểu API. Developer nên dùng **generated SDK** cho sản phẩm, không tự ghép `Action=DescribeInstances` hoặc ký request bằng HMAC từ đầu trừ khi có lý do được kiểm chứng.

### 2.4. Phân biệt V1.0, V2.0 và Async SDK

| Tiêu chí | Classic Java SDK V1.0 | Java SDK V2.0 | Java Async SDK |
| --- | --- | --- | --- |
| Gói điển hình | `aliyun-java-sdk-core` + `aliyun-java-sdk-ecs` | `ecs20140526` | `alibabacloud-ecs20140526` |
| Client | `DefaultAcsClient` / `IAcsClient` | `com.aliyun.ecs20140526.Client` | `AsyncClient` builder |
| Cấu hình endpoint | `DefaultProfile` / request endpoint | `teaopenapi.models.Config` | Builder/OverrideConfiguration |
| Credential | Provider riêng/DefaultProfile | `com.aliyun.credentials.Client` | Async credential provider |
| API calls | `client.getAcsResponse(...)` | `client.describeInstancesWithOptions(...)` | Async methods/futures theo API |
| Khuyến nghị cho project mới | Chỉ khi còn legacy requirement | **Ưu tiên** | Khi use case thực sự cần async nonblocking |

Cách đặt tên artifact của SDK Async **khác** SDK V2.0 synchronous. Đừng import `com.aliyun.auth.credentials.provider.DefaultCredentialProvider` của Async SDK vào đoạn code chỉ dùng `com.aliyun.credentials.Client` rồi giả định chúng là cùng class.

### 2.5. Resource scope

Alibaba Cloud có cả **regional resources** và **global/centralized products**. Với ECS:

~~~text
Region resource:          ap-southeast-1 (Singapore)
API service:              ECS
Public endpoint:          ecs.ap-southeast-1.aliyuncs.com
VPC endpoint:             ecs-vpc.ap-southeast-1.aliyuncs.com
Request RegionId:         ap-southeast-1
~~~

Đối với IAM/RAM, STS và nhiều centralized services, hostname có thể **không chứa region** theo cùng mẫu. Do đó **endpoint hostname không tự xác định phạm vi resource được quản lý** trong mọi service. Đọc mô tả operation/parameters để biết region nào cần truyền.

## 3. Region ID, endpoint và Availability Zone không phải một

### 3.1. Region ID

Region là một vị trí triển khai tài nguyên cloud. ECS, VPC, vSwitch, RDS instances thường được tổ chức theo region; region ID như:

| Region | Region ID |
| --- | --- |
| Singapore | `ap-southeast-1` |
| Indonesia (Jakarta) | `ap-southeast-5` |
| China (Hong Kong) | `cn-hongkong` |
| China East 1 (Hangzhou) | `cn-hangzhou` |
| Japan (Tokyo) | `ap-northeast-1` |
| Germany (Frankfurt) | `eu-central-1` |

Bảng chỉ mang tính tham khảo. **Không giả định mọi sản phẩm có mặt ở mọi region**; khi tạo/chọn tài nguyên, xem availability của service trong region.

### 3.2. Availability Zone (AZ) là phạm vi hẹp hơn

Một `ZoneId` như `ap-southeast-1a` thuộc region `ap-southeast-1`. Đặt `ZoneId` vào `Config.setRegionId(...)` là sai: region không chấp nhận string Zone ID làm region.

Trên ECS, **request RegionId** xác định vùng; một số operations cần thêm `ZoneId` để lọc/triển khai. Chúng là **hai tham số độc lập**.

### 3.3. Endpoint

Endpoint là **domain/host dùng để gửi OpenAPI request**. V2.0 có hai cách:

1. **Explicit endpoint:** `Config.setEndpoint("<endpoint>")` — theo tài liệu đây là cách **được khuyến nghị**, nhất là cho VPC endpoint.
2. **Region-based resolution:** `Config.setRegionId("<region>")` khi **không có explicit endpoint**; SDK dùng endpointMap hoặc quy tắc dựng hostname.

**Priority:** explicit endpoint **cao hơn** endpoint được suy ra từ region. `setRegionId` không tự ghi đè `setEndpoint` đã cấu hình; khi yêu cầu đến sai host, sửa cả **Config** chứ không chỉ `DescribeInstancesRequest.RegionId`.

### 3.4. Request RegionId không nhất thiết bằng Config RegionId nếu dev nhập nhầm

Ví dụ lỗi:

~~~java
Config config = new Config()
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// Sai: request lại nhắm Singapore.
DescribeInstancesRequest request = new DescribeInstancesRequest()
    .setRegionId("ap-southeast-1");
~~~

SDK **gửi request đến endpoint Hangzhou đã chỉ định rõ**; API có thể trả lỗi hoặc kết quả khác tùy endpoint/operation. **Không kết luận SDK tự điều hướng lại đến Singapore.**

Quy tắc cho ứng dụng cần quản lý đúng region:

- Region được chọn từ **approved configuration**, không từ request HTTP input chưa kiểm chứng.
- Với ECS, dùng cùng region trong **Config** và **DescribeInstancesRequest**.
- Explicit endpoint phải thuộc **đúng product, đúng region, đúng network type** được docs xác nhận.
- Nếu cần multi-region, tạo **một client cho mỗi region/endpoint**; không sửa client shared runtime đồng thời.

### 3.5. Public và VPC endpoint cho ECS Singapore

Bảng endpoint chính thức **ECS OpenAPI 2014-05-26** được cập nhật **28/10/2026**:

| Truy cập | Hostname chính thức | Dùng khi |
| --- | --- | --- |
| Public | `ecs.ap-southeast-1.aliyuncs.com` | Runtime được phép gọi public OpenAPI |
| VPC | `ecs-vpc.ap-southeast-1.aliyuncs.com` | Workload trong mạng riêng có route đến VPC API endpoint |
| Region | `ap-southeast-1` | Phạm vi ECS instances trong Singapore |

**Chọn VPC endpoint không đồng nghĩa có thể gọi từ laptop bên ngoài VPC.** DNS/private routing, Security Group/egress, NAT/PrivateLink infrastructure và chính sách network phải tương thích.

### 3.6. Không tự suy luận endpoint cho mọi sản phẩm

Quy tắc fallback mà Java V2.0 có thể dùng với regionalized products là:

~~~text
<PRODUCT_CODE><SUFFIX><NET_WORK>.<REGION_ID>.aliyuncs.com
~~~

Với centralized service, hostname có thể không chứa `REGION_ID`. SDK cũng có **endpointMap** cho những trường hợp không theo công thức. VPC naming còn khác nhau giữa sản phẩm; vì vậy tài liệu Java V2.0 nói rõ:

> Đối với VPC endpoint, nên **chỉ định hostname chính xác** thay vì tự dựng từ region ID.

Chỉ một sản phẩm như ECS đã có endpoint chính thức; nó **không chứng minh** RDS, SLS, STS, CDN hay OSS cũng có cùng prefix/hậu tố `-vpc`.

## 4. Tìm endpoint đáng tin cậy trên OpenAPI Developer Portal

### 4.1. Quy trình tìm

1. Mở **Alibaba Cloud OpenAPI Developer Portal** tại `https://api.alibabacloud.com/`.
2. Chọn **Products** → chọn sản phẩm, ví dụ **ECS**.
3. Mở trang **Endpoints / Regions** của sản phẩm.
4. Chọn **region ID** nơi tài nguyên thực sự tồn tại.
5. Chọn đúng **public endpoint** hoặc **VPC endpoint** theo runtime network.
6. Nếu sản phẩm có nhiều API versions, kiểm tra version của SDK artifact.
7. Ở trang API Debugging, mở **Regions** để xác định endpoint hỗ trợ.
8. Xem generated Java V2.0 code để đối chiếu `Config.setEndpoint(...)` và request parameters.
9. Lưu endpoint/region vào **configuration được review** của ứng dụng.

Nếu bảng endpoint chưa có region bạn cần, **không tự tạo hostname rồi đưa vào production**: kiểm tra product availability/API docs hoặc liên hệ hỗ trợ.

### 4.2. Endpoint matrix

~~~yaml
# Worksheet, KHÔNG phải config được SDK tự nạp.
cloud:
  product: ECS
  apiVersion: "2014-05-26"
  regions:
    singapore:
      regionId: ap-southeast-1
      publicEndpoint: ecs.ap-southeast-1.aliyuncs.com
      vpcEndpoint: ecs-vpc.ap-southeast-1.aliyuncs.com
    tokyo:
      regionId: ap-northeast-1
      publicEndpoint: ecs.ap-northeast-1.aliyuncs.com
      vpcEndpoint: ecs-vpc.ap-northeast-1.aliyuncs.com
  policy:
    productionNetwork: vpc
    doNotConstructVpcEndpointByString: true
~~~

Đây là **dữ liệu cấu hình do platform team quản lý**, không phải Java SDK tự đọc file trên. Cần thống nhất endpoint map với region whitelist và data residency policy.

### 4.3. Xác minh DNS không đủ

`nslookup ecs-vpc.ap-southeast-1.aliyuncs.com` thành công chỉ cho biết DNS resolution. Các bước cần tách:

1. DNS resolution.
2. TCP port 443 reachability theo route/SG.
3. TLS handshake và certificate hostname validation.
4. OpenAPI request signing/credentials.
5. RAM action permission.
6. Resource RegionId và service API support.

**Một TLS handshake thành công không chứng minh RAM policy đúng**, và `InvalidAccessKeyId` không thể sửa bằng thay hostnames nếu network đã hoạt động.

## 5. SDK V2.0, Maven và các dependency cần thiết

### 5.1. JDK và project setup

Đối với lab:

- JDK **17**, Maven **3.x**.
- Một Alibaba Cloud account có RAM role/user được **cấp quyền đọc ECS** trong region lab; không dùng root.
- ECS instances có thể bằng 0; khi đó `DescribeInstances` trả kết quả trống nhưng **API request vẫn có thể thành công**.
- Mạng Internet hoặc private VPC route đến đúng endpoint.
- Một IDE như IntelliJ IDEA, nhưng không bắt buộc.

**Không cần tạo ECS instance mới để kiểm tra `DescribeInstances`.** Bài lab read-only.

### 5.2. Artifact coordinates

Alibaba Cloud chính thức minh họa `com.aliyun:ecs20140526` ở Maven; Credentials tool dùng `com.aliyun:credentials-java`. Ví dụ `pom.xml` tối thiểu cho Java 17:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.learning</groupId>
  <artifactId>alibaba-ecs-openapi-lab</artifactId>
  <version>1.0.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <!-- Pin đã công bố; kiểm tra CVEs, API và cập nhật khi cần. -->
    <alibaba.ecs.version>8.11.5</alibaba.ecs.version>
    <alibaba.credentials.version>1.0.8</alibaba.credentials.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>ecs20140526</artifactId>
      <version>${alibaba.ecs.version}</version>
    </dependency>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>credentials-java</artifactId>
      <version>${alibaba.credentials.version}</version>
    </dependency>
  </dependencies>
</project>
~~~

**Version note:** `ecs20140526:8.11.5` và `credentials-java:1.0.8` có bản phát hành trên Maven Central theo thông tin tháng 9/2026. Đây là **phiên bản ghim cho học tập**, không khẳng định “latest version” vào mọi thời điểm và không thay kiểm thử dependency compatibility/security. Hướng dẫn ECS cũ có `ecs20140526:5.3.0` — nên lấy từ **SDK Center** phiên bản được dự án xác nhận. SDK ECS thường mang theo các Tea dependencies; khi giải quyết conflicts, kiểm tra dependency tree và align versions.

### 5.3. Các package cần import

~~~java
// SDK V2.0 synchronous ECS:
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;

// Alibaba Cloud OpenAPI Config + Credentials tool:
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.credentials.Client; // Không cùng tên với ECS Client!
// RuntimeOptions:
import com.aliyun.teautil.models.RuntimeOptions;
~~~

**Lưu ý đoạn import trên mang tính phân loại:** Java không thể import hai classes cùng tên `Client` vào cùng file rồi dùng tên ngắn. Trong code thực tế, dùng **fully qualified name** cho một trong hai loại:

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

com.aliyun.credentials.Client credentials =
    new com.aliyun.credentials.Client();
Config config = new Config().setCredential(credentials);
Client ecs = new Client(config);
~~~

Đây là cách tránh nhầm lẫn rất thường gặp khi đưa sample credentials và SDK vào một source Java.

### 5.4. Không trộn V1.0, V2.0 và Async SDK

Nếu code dùng `DefaultProfile.addEndpoint(...)` hoặc `DefaultAcsClient`, đó là **Classic SDK V1.0**. Nếu dùng `com.aliyun.auth.credentials.provider.DefaultCredentialProvider` và `AsyncClient.builder()`, đó là **Java Async SDK**. Nếu dùng `com.aliyun.teaopenapi.models.Config` với `com.aliyun.ecs20140526.Client`, đó là **V2.0 synchronous**.

Các SDK có thể cùng tồn tại trên classpath khi legacy migration, nhưng:

- Không copy request/response model giữa generations.
- Không giả định cùng cách retry/proxy/endpoint override.
- Không thay dependencies mà không chạy integration tests.
- Không thêm `aliyun-java-sdk-core` chỉ vì thấy "client" trong hướng dẫn V1.0.

## 6. Credentials Client và chuỗi lấy danh tính an toàn

### 6.1. Config không đồng nghĩa credential

Để gọi OpenAPI thành công cần **cả đường mạng và danh tính**:

- `Config.setEndpoint(...)` chỉ chọn nơi gửi request.
- `Config.setCredential(...)` cung cấp trình quản lý credentials dùng để ký request.
- RAM policies quyết định **Action/resource/conditions** có được phép hay không.
- `DescribeInstancesRequest.RegionId` chỉ định phạm vi ECS resources.
- VPC route/SG/TLS quyết định client có tới host hay không.

Một chương trình có thể có endpoint đúng nhưng `403 UnauthorizedOperation` vì RAM; ngược lại credentials hoàn toàn hợp lệ nhưng `UnknownHostException` khi DNS sai.

### 6.2. Default credential provider chain

Theo Alibaba Cloud Credentials tool cập nhật **21/06/2026**, `new com.aliyun.credentials.Client()` khi không truyền cấu hình cụ thể sẽ tìm credentials theo một chuỗi ưu tiên. Các nguồn phổ biến:

1. JVM **system properties** (`alibabacloud.accessKeyId`, `alibabacloud.accessKeySecret`, tùy chọn session token).
2. **Environment variables** (`ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, `ALIBABA_CLOUD_SECURITY_TOKEN`).
3. **OIDC RAM role** qua role/provider/token-file environment configuration.
4. Các cấu hình/profile/role khác theo phiên bản tool.
5. **ECS instance RAM role** qua instance metadata (có khả năng tự làm mới token).
6. **Credentials URI** nếu được cấu hình và trust network/URI được bảo đảm.

**Chuỗi đầy đủ và thứ tự các provider phải đọc từ đúng bản `credentials-java` đang dùng**, không tự giả định một profile file được ưu tiên trước RAM role hoặc tất cả runtime đều có OIDC.

Một nguy cơ vận hành: môi trường production gắn ECS RAM role quyền hẹp nhưng vẫn còn `ALIBABA_CLOUD_ACCESS_KEY_ID` từ debug, khiến provider chain **chọn environment AK trước instance role**. Nên **loại bỏ credentials có ưu tiên cao không chủ ý**; không cố sửa lỗi bằng mở rộng RAM policy.

### 6.3. Khởi tạo Credentials Client

~~~java
import com.aliyun.teaopenapi.models.Config;

// Không import đồng thời hai class tên Client; dùng fully-qualified name.
com.aliyun.credentials.Client credentials =
    new com.aliyun.credentials.Client(); // Default credential chain.

Config config = new Config()
    .setCredential(credentials)
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");

com.aliyun.ecs20140526.Client ecsClient =
    new com.aliyun.ecs20140526.Client(config);
~~~

**Điểm quan trọng:** truyền **Credentials Client** vào `Config.setCredential(...)` giúp tool quản lý/cập nhật temporary credentials theo cơ chế của nó. **Không nên gọi `getCredential()` một lần rồi copy AccessKey+STS Token vào Config static dùng mãi**, vì token có thể hết hạn.

### 6.4. ECS instance RAM role

Với ứng dụng Java chạy trên ECS:

1. Tạo **RAM role tin cậy ECS**, gắn permission phù hợp như quyền **DescribeInstances** trong scope được phép.
2. Gắn role vào ECS instance (instance profile/role theo sản phẩm).
3. Đảm bảo outbound đến **instance metadata service** trong điều kiện an toàn.
4. Không đặt `ALIBABA_CLOUD_ACCESS_KEY_ID`/secret nếu không cần, để provider chain dùng role.
5. Khởi tạo `new com.aliyun.credentials.Client()` và truyền vào Tea Config.
6. Kiểm tra STS refresh khi instance chạy lâu (role credentials thường ngắn hạn).
7. Ghi lược đồ quyền và owner, không log token.

Credentials tool mặc định cố dùng **IMDSv2/hardened mode** theo tài liệu 2026, có khả năng fallback sang v1 tùy cài đặt. Khi policy yêu cầu chặn IMDSv1, kiểm tra `ALIBABA_CLOUD_IMDSV1_DISABLED=true` và tối thiểu credentials-java version hỗ trợ, không bật insecure fallback mà không review.

### 6.5. ACK và OIDC RAM role

Trong ACK, việc Pod có thể lấy RAM role **không tự động** chỉ vì worker node có role. Các hình thức gán identity tùy ACK/cluster configuration; một thiết kế phù hợp là **OIDC/RR-policy** cho workload identity được hỗ trợ:

~~~text
Pod / ServiceAccount
   → OIDC projected token / identity provider
   → STS AssumeRoleWithOIDC
   → Temporary credentials
   → credentials-java client
   → Tea OpenAPI signed requests
~~~

Credentials tool có các environment variables liên quan:

~~~text
ALIBABA_CLOUD_ROLE_ARN
ALIBABA_CLOUD_OIDC_PROVIDER_ARN
ALIBABA_CLOUD_OIDC_TOKEN_FILE
~~~

Đảm bảo role trust policy chỉ cho đúng ServiceAccount/cluster/audience, hạn chế token file permissions và refresh. **Không copy Kubernetes service-account token hoặc STS credentials vào logs**. Việc triển khai chính xác cần đọc ACK **RRSA/Workload Identity documentation** theo phiên bản cluster; đừng dùng hướng dẫn AWS IRSA một cách máy móc.

### 6.6. SAE và các runtime khác

- Nếu SAE hỗ trợ **instance/service RAM role** phù hợp, ưu tiên temporary credentials thông qua integration chính thức.
- Nếu runtime không có role provider, cân nhắc **OIDC/STS/credentials URI** theo capabilities và security model.
- AccessKey tĩnh chỉ là lựa chọn cuối khi không có provider an toàn; gắn **RAM user quyền tối thiểu**, giữ trong secret manager, rotate và theo dõi.
- Không truyền AccessKey qua URL query hoặc application logs.
- Không lấy credentials từ người dùng HTTP rồi đưa trực tiếp vào `Config` cho privileged API calls.

### 6.7. So sánh các credential modes

| Phương pháp | Nguồn | Rotation/expiry | Khuyến nghị |
| --- | --- | --- | --- |
| ECS RAM role | Instance metadata / STS | Tự làm mới khi provider hỗ trợ | Ưu tiên ECS |
| OIDC RAM role | K8s/SAE supported workload OIDC | STS ngắn hạn, tự refresh | Ưu tiên workload identity nếu hỗ trợ |
| STS temporary token | AssumeRole provider | Hết hạn, cần refresh | Cross-account/delegation |
| Default chain + env AK | Runtime environment variables | Thường dài hạn | Chỉ lab/legacy có governance |
| Hard-coded AccessKey | Java source/Git | Không an toàn | **Không dùng** |
| Root AccessKey | Alibaba Cloud owner account | Toàn quyền, blast radius lớn | **Không dùng** |

### 6.8. RAM least privilege cho bài đọc ECS

Quyền cần thiết thường là `ecs:DescribeInstances`. Ví dụ policy hình thức:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ecs:DescribeInstances"],
      "Resource": ["*"]
    }
  ]
}
~~~

Đây là **policy minh họa permission read-only**. `Resource: "*"` có thể cần do operation/resource-level authorization support của API, **không mặc nhiên giới hạn region**. Nếu cần region guardrail, bổ sung **conditions hỗ trợ thực tế theo RAM Authorization Reference**, policy scope account/role và application-side approved region allowlist; xác minh qua một principal hẹp quyền ở môi trường test.

**Không cấp `AliyunECSFullAccess` hoặc `AdministratorAccess` cho một code chỉ `DescribeInstances`.**

## 7. Java end-to-end: tạo ECS OpenAPI client theo region Singapore

### 7.1. ClientFactory với default Credentials

Mã dưới đây tạo **một ECS client cho một region**, nhận endpoint từ biến môi trường tùy chọn hoặc từ bảng endpoint đã được quản lý. Nó chủ ý fail-fast với region không được allow:

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

public final class EcsClientFactory {
    private static final String SINGAPORE = "ap-southeast-1";
    private static final String SINGAPORE_PUBLIC =
            "ecs.ap-southeast-1.aliyuncs.com";
    private static final String SINGAPORE_VPC =
            "ecs-vpc.ap-southeast-1.aliyuncs.com";

    private final com.aliyun.credentials.Client credentials;

    public EcsClientFactory(com.aliyun.credentials.Client credentials) {
        this.credentials = credentials;
    }

    public Client create(String region, boolean privateEndpoint)
            throws Exception {
        if (!SINGAPORE.equals(region)) {
            throw new IllegalArgumentException("Region not approved: " + region);
        }

        String endpoint = privateEndpoint
                ? SINGAPORE_VPC : SINGAPORE_PUBLIC;

        Config config = new Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint)
                .setProtocol("HTTPS")
                .setConnectTimeout(5_000)
                .setReadTimeout(10_000)
                .setMaxIdleConns(10);

        return new Client(config);
    }
}
~~~

**Vì sao dùng allowlist?** Tránh việc client lấy region/endpoints từ HTTP user input rồi gửi request sang vùng không được phép hoặc tới hostname do attacker cung cấp. Phần multi-region sau sẽ dùng **explicit endpoint map** thay vì hardcode một region.

**Vì sao không new Credentials Client mỗi lần?** SDK documentation khuyến nghị **singleton**, dùng credential caching để tránh rate limiting và overhead. Trong ứng dụng web, client thường được tạo **một lần khi startup**, không tạo trong mỗi HTTP request.

### 7.2. Main class gọi DescribeInstances read-only

~~~java
package com.example.learning.alibaba;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teautil.models.RuntimeOptions;

public final class DescribeEcsInstancesLab {
    public static void main(String[] args) throws Exception {
        String region = "ap-southeast-1";

        // Tự lấy STS/OIDC/instance-role/env credentials theo provider chain.
        com.aliyun.credentials.Client credentialClient =
                new com.aliyun.credentials.Client();

        EcsClientFactory factory = new EcsClientFactory(credentialClient);
        Client ecs = factory.create(region, false); // public endpoint

        DescribeInstancesRequest request =
                new DescribeInstancesRequest()
                        .setRegionId(region)
                        .setPageNumber(1)
                        .setPageSize(10);

        RuntimeOptions options = new RuntimeOptions();
        options.connectTimeout = 5_000;   // milliseconds
        options.readTimeout = 10_000;
        options.autoretry = true;          // read-only operation
        options.maxAttempts = 3;

        try {
            DescribeInstancesResponse response =
                    ecs.describeInstancesWithOptions(request, options);

            // Demo: chỉ log tổng số, không dump toàn bộ JSON chứa metadata.
            System.out.println("DescribeInstances succeeded");
            System.out.println(
                    "TotalCount=" + response.body.getTotalCount());
        } catch (TeaUnretryableException networkError) {
            // Log sanitized category/request ID nếu có, không ghi secrets.
            System.err.println(
                    "NETWORK_OR_RETRY_EXHAUSTED: " + networkError.getMessage());
            throw networkError;
        } catch (TeaException apiError) {
            System.err.println(
                    "OPENAPI_ERROR code=" + apiError.getCode());
            throw apiError;
        }
    }
}
~~~

Theo mẫu Alibaba Cloud ECS V2.0, operation tương ứng là `DescribeInstancesRequest` / `DescribeInstancesResponse` và `client.describeInstancesWithOptions(request, RuntimeOptions)`.

**Không có quyền đọc ECS tại Singapore** → có thể nhận AuthZ error. **Không có ECS instance nào** → `TotalCount=0` nhưng là request thành công. Điều đó khác với endpoint sai.

**Khi kiểm tra compilation thực tế**, luôn lấy đúng import/SDK model API từ bản artifact được ghim; `response.body` theo Java SDK V2.0 public field model mà official sample dùng. Không dùng code này như một benchmark network khi chưa chạy.

### 7.3. Bật VPC endpoint ở cùng region

Trong môi trường ECS/ACK/SAE có routing tới private ECS OpenAPI endpoint:

~~~java
Client ecsVpc = factory.create("ap-southeast-1", true);
~~~

Chỉ thay **host gửi API**, không thay RAM credential, request `RegionId` hoặc business logic. Nhưng:

- Máy local laptop không có VPC route sẽ timeout/resolution fail.
- VPC DNS/SG/egress phải cho phép traffic tương ứng.
- Endpoint VPC không bỏ yêu cầu **HTTPS** và request signature.
- VPC endpoint chỉ đúng khi sản phẩm/region/edition hỗ trợ theo tài liệu.

### 7.4. Chỉ dùng region ID, để SDK tự resolve endpoint

Trong một trường hợp muốn dựa vào `endpointMap` của ECS SDK:

~~~java
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client();

Config config = new Config()
        .setCredential(credentials)
        .setRegionId("ap-southeast-1");

Client client = new Client(config);
~~~

Điều kiện: phiên bản ECS SDK có addressing information cho region và API phù hợp. **Đối với VPC, vẫn ưu tiên `setEndpoint("<verified-vpc-endpoint>")`**. Khi SDK không có endpoint map hoặc construction hỗ trợ, bạn có thể gặp `config.endpoint can not be empty`, `InvalidRegionId` hoặc lỗi resolving — khi đó **không thử đoán hostname tùy ý**.

### 7.5. HTTPS, timeout và retry có scope riêng

`Config` là cấu hình chung cho ECS client:

~~~java
Config config = new Config()
        .setCredential(credentials)
        .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
        .setRegionId("ap-southeast-1")
        .setProtocol("HTTPS")
        .setConnectTimeout(5_000)
        .setReadTimeout(10_000)
        .setMaxIdleConns(10);
~~~

`RuntimeOptions` áp dụng cho lời gọi cụ thể và có ưu tiên cao hơn `Config` về timeout:

~~~java
RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3_000;
runtime.readTimeout = 8_000;
runtime.autoretry = true;
runtime.maxAttempts = 3;
~~~

**Defaults theo Java V2.0 docs:** connect timeout 5.000 ms, read timeout 10.000 ms; auto-retry disabled trừ khi bật. `maxAttempts=3` là cấu hình được tài liệu mô tả; kiểm tra cách đếm *attempts vs retries* của bản SDK chính xác. Không retry các thao tác **non-idempotent tạo tài nguyên** mà không có request idempotency token/client token hoặc reconciliation logic.

### 7.6. Output logging an toàn

Không làm:

~~~java
// Không nên trong production:
// System.out.println(response.body.toMap());
// System.out.println(System.getenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET"));
~~~

Lý do: `DescribeInstancesResponse` có thể chứa private IP, public IP, security groups, VPC IDs và các metadata nội bộ không nên đưa vào log công khai. Chỉ ghi **requestId, product, region, endpoint type, action, latency, result/error category** và các trường đã redacted.

**Lưu ý:** Mã `DescribeInstancesLab` là ví dụ đọc thông tin ECS. Nó không chạy lệnh nào lên máy và không thay đổi instance state.

## 8. Endpoint precedence, auto-resolution và trường hợp sai đích

### 8.1. Explicit endpoint có ưu tiên cao nhất

Tài liệu Java V2.0 mô tả:

~~~text
Config.endpoint explicitly supplied?
  YES → use that endpoint (even if Config.regionId is also set)
  NO  → SDK looks for product endpointMap for Config.regionId
          → matching region endpoint if known
          → otherwise product-specific construction rule
          → fail if addressing is impossible
~~~

**Không tin rằng `setRegionId` tự kiểm tra endpoint thuộc cùng region**. Developer phải thống nhất chúng qua config validation.

### 8.2. Vùng được request khác vùng dùng khi resolve

Mẫu cặp sai:

| Config.regionId | Config.endpoint | Request.RegionId | Kết quả cần đánh giá |
| --- | --- | --- | --- |
| ap-southeast-1 | ecs.ap-southeast-1.aliyuncs.com | ap-southeast-1 | Nhất quán, được phép |
| cn-hangzhou | ecs.cn-hangzhou.aliyuncs.com | cn-hangzhou | Nhất quán nhưng tài nguyên ở vùng khác |
| ap-southeast-1 | ecs.cn-hangzhou.aliyuncs.com | ap-southeast-1 | **Mismatch**, đừng mong SDK tự redirect |
| ap-southeast-1 | ecs-vpc.ap-southeast-1.aliyuncs.com | ap-southeast-1 | Private route bắt buộc |
| ap-southeast-1 | <hostname-của-dịch-vụ-khác> | ap-southeast-1 | Wrong product API/host |

**Không khẳng định request region khác endpoint luôn trả một error code cố định**; tùy operation và service API gateway. Khi kết quả không như mong đợi, kiểm tra cả ba giá trị.

### 8.3. Endpoint của centralized services

Không phải mọi OpenAPI endpoint có region trong host. Có services **centralized**, có endpoint chung và request vẫn có region/resource parameters hoặc không cần region tùy API. Nếu bạn thấy endpoint dạng `sts.aliyuncs.com`:

- Không tự gắn `.<region>` vào hostname.
- Không dùng region ID của ECS để suy ra endpoint STS.
- Khi AssumeRole cần endpoint public/VPC, dùng thông tin **STS service endpoints** chính thức.
- Không copy `setNetwork("vpc")` cho mọi product mà không biết endpoint support.

### 8.4. Custom endpoint không được lấy từ input người dùng

Ví dụ nguy hiểm:

~~~java
String endpoint = request.getParameter("endpoint");
Config config = new Config().setCredential(credentials)
        .setEndpoint(endpoint);
~~~

Trong code có quyền OpenAPI cao, điều này mở nguy cơ **SSRF/credential misuse/request signing to untrusted host**. Dù SDK có bảo vệ transport/signature, không cho phép caller điều khiển hostname mà server sẽ gửi API.

Nên dùng **allowlist keys**:

~~~java
String region = approvedRegions.get(userRequestedRegionKey);
String endpoint = verifiedServiceEndpoints.get(region);
// Không nối URL hoặc nhận raw host từ HTTP request.
~~~

Nếu một user có quyền yêu cầu thông tin ở nhiều region, vẫn cần business-level authorization trước khi chọn region/client.

### 8.5. Endpoint caching và DNS changes

SDK client có HTTP connection pool, DNS resolution và STS token refresh lifecycle. Khi platform đổi endpoint:

- Đừng mutate `Config.endpoint` của client shared đang xử lý requests.
- Tạo client mới từ config version mới, dùng rolling deployment/bean refresh theo policy.
- Cho các requests cũ kết thúc, đóng resources nếu SDK/framework hỗ trợ.
- Theo dõi errors/latency và rollback nếu endpoint sai.
- Không hard-code static IP từ kết quả DNS, vì endpoint có thể đổi backend/cert.

## 9. OpenAPI endpoint trong VPC: route, DNS, TLS và an toàn mạng

### 9.1. Network path từ ECS/ACK/SAE

~~~mermaid
flowchart LR
    APP["Spring Boot runtime<br/>ECS/ACK/SAE"] --> VSW["VPC / vSwitch / Pod egress"]
    VSW --> DNS["Private DNS resolution"]
    DNS --> ROUTE["Routing + SG / NACL"]
    ROUTE --> EP["ECS VPC OpenAPI endpoint"]
    EP --> TLS["HTTPS + Signature"]
    TLS --> RAM["RAM AuthZ"]
    RAM --> ECS["Regional ECS resource metadata"]
~~~

**Private endpoint không phải bypass authentication**. Nó thay đổi **đường mạng đi tới OpenAPI**, không tự cấp `ecs:DescribeInstances`.

### 9.2. Khi nào ưu tiên VPC endpoint?

- Workload chạy trên ECS/ACK/SAE trong cùng region/VPC compatible.
- Tổ chức yêu cầu hạn chế public Internet egress.
- Cần phân tách mạng nội bộ, giảm dependency NAT/outbound internet.
- Product có VPC endpoint chính thức và route khả dụng.

Nhưng vẫn phải xác minh **DNS, private routing, region, availability và chi phí**. Một số services có PrivateLink/endpoint service/billing riêng; không kết luận mọi VPC endpoint miễn phí hoặc đều là `*.vpc.aliyuncs.com`.

### 9.3. Kiểm tra từ đúng nơi chạy ứng dụng

~~~bash
# Chỉ chạy trên ECS/ACK/SAE LAB node được phép, không chứa secrets.
ECS_API_HOST="ecs-vpc.ap-southeast-1.aliyuncs.com"

# DNS resolution không xác nhận RAM permissions:
nslookup "$ECS_API_HOST"

# TCP 443 reachable nếu netcat có sẵn:
nc -vz "$ECS_API_HOST" 443

# Kiểm tra TLS handshake/cert chain và hostname:
openssl s_client -connect "$ECS_API_HOST:443" \
  -servername "$ECS_API_HOST" -verify_return_error
~~~

`openssl s_client` có thể cho biết TLS/cert behavior, **không thực hiện Alibaba Cloud request signing**. Muốn chứng minh thành công phải gọi read-only OpenAPI bằng client với RAM identity được cấp quyền.

### 9.4. Hướng xử lý theo tầng

| Lỗi | Tầng nghi ngờ | Bước kiểm tra |
| --- | --- | --- |
| `UnknownHostException` / NXDOMAIN | DNS, sai endpoint | Product endpoint list, DNS resolver/route |
| TCP connect timeout | VPC route/SG/NACL/public egress | Routing, allowlist, VPC endpoint reachability |
| SSLHandshakeException / PKIX | Truststore/CA/SNI/hostname | TLS path/JDK truststore, không disable SSL check |
| HTTP 403 / `UnauthorizedOperation` | RAM actions/resource/conditions | Identity chain, assumed role, policy |
| HTTP 404 / API not found | Wrong product API/region/version | OpenAPI Portal, endpointMap, artifact |
| `InvalidRegionId` | Resource/request region mismatch | Region ID, SDK addressing, service availability |
| `SignatureDoesNotMatch` | Credential/signature/time/host | Valid STS session, system clock, endpoint |
| `Throttling` | OpenAPI quota | Backoff, rate limiting, request batching |
| `InvalidAccessKeyId` | Credentials chain/expired/disabled keys | RAM/STS, provider precedence, no secrets logs |

### 9.5. Không tắt TLS certificate validation để chữa lỗi

Tea V2.0 dùng HTTPS mặc định. `RuntimeOptions.ignoreSSL=true` có thể bỏ qua certificate verification, nhưng **không được sử dụng ở production** vì mở nguy cơ MITM. Khi lỗi:

1. Xác nhận endpoint từ docs, không phải IP tự ghép.
2. Kiểm tra corporate proxy/interception.
3. Kiểm tra JDK CA truststore, certificate lifetime, hostname/SNI.
4. Kiểm tra system time/timezone, NTP.
5. Kiểm tra có đi qua VPC/private DNS đúng không.
6. Chỉ thay truststore/CA qua quy trình bảo mật, không blanket disable TLS.

### 9.6. Proxy cũng có thể làm sai VPC traffic

SDK hỗ trợ `Config.httpProxy/httpsProxy/noProxy` và `RuntimeOptions` tương ứng. Khi chạy trong công ty có HTTP proxy:

- Public OpenAPI endpoint có thể cần đi qua proxy.
- **VPC endpoint** thường cần bypass corporate public proxy nếu proxy không có route tới VPC.
- `noProxy` phải bao gồm hostname/các domain được duyệt, tránh bypass tùy tiện.
- Không ghi `user:password` proxy vào log/URL in ra.
- Test traffic thực từ Pod/ECS, không chỉ từ laptop.

## 10. Tổ chức client theo Spring Boot: singleton, cấu hình và vòng đời

### 10.1. Tại sao không tạo client mỗi request?

Một anti-pattern phổ biến:

~~~java
@RestController
class EcsController {
    @GetMapping("/instances")
    Object list() throws Exception {
        // KHÔNG NÊN: mỗi HTTP request lại tạo credential + service client.
        com.aliyun.credentials.Client creds =
                new com.aliyun.credentials.Client();
        Config config = new Config().setCredential(creds)
                .setEndpoint("ecs.ap-southeast-1.aliyuncs.com");
        com.aliyun.ecs20140526.Client client =
                new com.aliyun.ecs20140526.Client(config);
        // ...
        return null;
    }
}
~~~

Hậu quả:

- Tạo nhiều HTTP connection pools/transport resources.
- Cấp/refresh STS credentials không cần thiết.
- Tăng latency và memory/connection usage.
- Khó áp dụng retry budgets, timeouts và metrics đồng nhất.
- Có thể làm vượt quota Credential provider hoặc OpenAPI khi lưu lượng tăng.

Tài liệu tích hợp Java SDK V2.0 nêu **service Client instances thread-safe và nên tái sử dụng**. Credentials tool cũng khuyến nghị dùng singleton để tận dụng credential caching.

### 10.2. `application.yml` cho Spring Boot

~~~yaml
app:
  alibaba:
    ecs:
      region: ap-southeast-1
      endpoint: ecs.ap-southeast-1.aliyuncs.com
      network: public # lab only; production thường private nếu route hỗ trợ
      connect-timeout-ms: 5000
      read-timeout-ms: 10000
~~~

**Không để** `accessKeyId`, `accessKeySecret`, STS token hay proxy password trong file cấu hình commit Git. Những values như `region` và `endpoint` không phải secrets, nhưng vẫn nên được review vì endpoint sai có thể dẫn traffic không đúng vùng.

Để thay trên môi trường:

~~~bash
# Ví dụ môi trường Linux container / ECS LAB, không có credentials.
export APP_ALIBABA_ECS_REGION="ap-southeast-1"
export APP_ALIBABA_ECS_ENDPOINT="ecs-vpc.ap-southeast-1.aliyuncs.com"
export APP_ALIBABA_ECS_NETWORK="vpc"
~~~

**Spring Boot relaxed binding** thường ánh xạ environment names sang property names, nhưng verify phiên bản/framework naming khi chạy. Tránh khởi động ứng dụng bằng một host lạ chưa được platform allowlist.

### 10.3. Bean cấu hình OpenAPI

~~~java
package com.example.learning.cloud;

import com.aliyun.teaopenapi.models.Config;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AlibabaEcsClientConfiguration {

    @Bean
    public com.aliyun.credentials.Client alibabaCredentials()
            throws Exception {
        // Default chain: OIDC, ECS RAM role, env AK/STS, etc.
        // Provider chain resolves based on runtime/configured priority.
        return new com.aliyun.credentials.Client();
    }

    @Bean
    public com.aliyun.ecs20140526.Client ecsOpenApiClient(
            com.aliyun.credentials.Client credentials,
            @Value("${app.alibaba.ecs.region}") String region,
            @Value("${app.alibaba.ecs.endpoint}") String endpoint,
            @Value("${app.alibaba.ecs.connect-timeout-ms:5000}")
                    int connectTimeoutMs,
            @Value("${app.alibaba.ecs.read-timeout-ms:10000}")
                    int readTimeoutMs
    ) throws Exception {
        validate(region, endpoint);

        Config config = new Config()
                .setCredential(credentials)
                .setRegionId(region)
                .setEndpoint(endpoint)
                .setProtocol("HTTPS")
                .setConnectTimeout(connectTimeoutMs)
                .setReadTimeout(readTimeoutMs)
                .setMaxIdleConns(10);

        return new com.aliyun.ecs20140526.Client(config);
    }

    private void validate(String region, String endpoint) {
        if (!"ap-southeast-1".equals(region)) {
            throw new IllegalStateException("Unsupported ECS region");
        }
        if (!"ecs.ap-southeast-1.aliyuncs.com".equals(endpoint) &&
            !"ecs-vpc.ap-southeast-1.aliyuncs.com".equals(endpoint)) {
            throw new IllegalStateException("Unexpected ECS endpoint");
        }
    }
}
~~~

**Giải thích:**

- Spring chỉ tạo `alibabaCredentials` và `ecsOpenApiClient` **một lần** theo singleton bean scope mặc định.
- `Config` không dùng keys hard-coded.
- Cấu hình fail-fast với endpoint không nằm trong allowlist.
- Có thể đổi sang VPC endpoint ở production sau khi xác minh route; client identity không đổi.
- Mỗi instance của ứng dụng/Pod vẫn có **bean riêng**, không phải một singleton chia giữa các máy.
- Khi cần nhiều dịch vụ/regions, tách provider/factory; không dùng một bean chung và mutate `config.endpoint` trong mỗi request.

**Trong môi trường đã có một Credentials Client bean ở module khác**, có thể cần qualifier hoặc thống nhất bean owner để tránh duplicate beans. Code là ví dụ standalone; cần xác minh Spring Boot app packaging và dependency versions của dự án.

### 10.4. Service chỉ dùng SDK, không tự dựng endpoint

~~~java
package com.example.learning.cloud;

import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

@Service
public class EcsInventoryService {
    private final Client client;
    private final String region;

    public EcsInventoryService(
            Client client,
            @Value("${app.alibaba.ecs.region}") String region) {
        this.client = client;
        this.region = region;
    }

    public String listFirstPageSummary() throws Exception {
        DescribeInstancesRequest req =
                new DescribeInstancesRequest()
                        .setRegionId(region)
                        .setPageNumber(1)
                        .setPageSize(10);

        RuntimeOptions opts = new RuntimeOptions();
        opts.connectTimeout = 3_000;
        opts.readTimeout = 8_000;
        opts.autoretry = true;
        opts.maxAttempts = 3;

        DescribeInstancesResponse resp =
                client.describeInstancesWithOptions(req, opts);
        return "Region=" + region
                + ", totalInstances=" + resp.body.getTotalCount();
    }
}
~~~

Không mở service này qua endpoint công khai cho mọi người; **quyền đọc ECS metadata là quyền quản trị hạ tầng**, cần AuthN/AuthZ và rate limiting tại ứng dụng. Nếu cần dashboard cho học viên, **không cho client HTTP truyền raw `RegionId` hoặc account context**.

### 10.5. Health check không nên spam OpenAPI

Một `/actuator/health` gọi `DescribeInstances` mỗi 5 giây từ 100 Pods tạo hàng nghìn OpenAPI calls và dễ chạm throttling/chi phí observability. Tốt hơn:

- Liveness: app JVM/thread/process đang hoạt động.
- Readiness: app có cấu hình và dependency nội bộ cần thiết, không nhất thiết kiểm tra OpenAPI mỗi lần.
- Synthetic integration probe: thử **một read-only OpenAPI call** theo cadence chậm, có deadline và alert.
- Cache snapshot inventory nếu business chịu được stale vài giây/phút.
- Đặt rate/concurrency budgets ở service, không đánh đồng health với quyền quản trị cloud.

## 11. Multi-region: một client cho mỗi scope thay vì mutate endpoint

### 11.1. Vì sao cần client pool theo region?

Một admin dashboard có thể cần hiển thị ECS instances ở Singapore, Tokyo và Jakarta. Nếu nhiều threads dùng **một client** rồi thay `Config.endpoint` liên tục, có race:

~~~text
Thread A wants Singapore:
  set endpoint Singapore

Thread B wants Tokyo:
  set endpoint Tokyo

Thread A sends DescribeInstances RegionId Singapore
  but endpoint might now target Tokyo.
~~~

**Không cập nhật mutable Config của một client đang hoạt động**. Dùng immutable configuration tại lúc tạo client.

### 11.2. Region catalog đã xác minh

~~~java
package com.example.learning.cloud;

import java.util.Map;

public final class EcsEndpointCatalog {
    private EcsEndpointCatalog() {}

    public record EndpointSet(String publicEndpoint,
                              String vpcEndpoint) {}

    public static final Map<String, EndpointSet> REGIONS = Map.of(
        "ap-southeast-1",
        new EndpointSet(
            "ecs.ap-southeast-1.aliyuncs.com",
            "ecs-vpc.ap-southeast-1.aliyuncs.com"),
        "ap-southeast-5",
        new EndpointSet(
            "ecs.ap-southeast-5.aliyuncs.com",
            "ecs-vpc.ap-southeast-5.aliyuncs.com"),
        "ap-northeast-1",
        new EndpointSet(
            "ecs.ap-northeast-1.aliyuncs.com",
            "ecs-vpc.ap-northeast-1.aliyuncs.com")
    );
}
~~~

Ba cặp hostname được lấy theo bảng **ECS Endpoints 28/10/2026**. Nếu thêm region, không tự dùng string concatenation; xác minh trên trang sản phẩm và review catalog.

### 11.3. Thread-safe factory/cache

~~~java
package com.example.learning.cloud;

import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class RegionalEcsClients {
    private final com.aliyun.credentials.Client credentials;
    private final boolean privateNetwork;
    private final ConcurrentMap<String, Client> clients =
            new ConcurrentHashMap<>();

    public RegionalEcsClients(
            com.aliyun.credentials.Client credentials,
            boolean privateNetwork) {
        this.credentials = credentials;
        this.privateNetwork = privateNetwork;
    }

    public Client forRegion(String region) {
        EcsEndpointCatalog.EndpointSet ep =
                EcsEndpointCatalog.REGIONS.get(region);
        if (ep == null) {
            throw new IllegalArgumentException("Region not approved");
        }

        return clients.computeIfAbsent(region, r -> {
            String endpoint = privateNetwork
                    ? ep.vpcEndpoint() : ep.publicEndpoint();
            try {
                Config config = new Config()
                        .setCredential(credentials)
                        .setRegionId(r)
                        .setEndpoint(endpoint)
                        .setProtocol("HTTPS");
                return new Client(config);
            } catch (Exception e) {
                throw new IllegalStateException(
                    "Failed to create ECS client for " + r, e);
            }
        });
    }
}
~~~

**Tính chất:** nếu factory có `privateNetwork=true`, tất cả cached clients dùng VPC endpoints theo catalog. Nếu cần chọn network khác nhau theo region, **đưa network type vào cache key** hoặc tạo factories riêng; không tái sử dụng cùng key region cho cả public và VPC.

### 11.4. Service gọi đa vùng

~~~java
for (String region : EcsEndpointCatalog.REGIONS.keySet()) {
    Client client = regionalEcsClients.forRegion(region);

    DescribeInstancesRequest request =
        new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageNumber(1)
            .setPageSize(10);

    DescribeInstancesResponse response =
        client.describeInstancesWithOptions(
            request, new RuntimeOptions());

    // Xử lý từng region; không log toàn bộ metadata nếu không cần.
    System.out.println(region + " has "
        + response.body.getTotalCount() + " ECS instances");
}
~~~

Đoạn trên cần imports/biến `regionalEcsClients` tương ứng và policy quyền với cả 3 regions; là **method snippet**, không phải một class có thể chạy độc lập. Ứng dụng production cần **rate limit, pagination, partial-region failure handling**. Không dừng toàn dashboard khi Tokyo bị timeout nếu Singapore vẫn trả dữ liệu, trừ khi business contract yêu cầu all-or-nothing.

### 11.5. Multi-account không chỉ đổi region

Nếu dữ liệu từ **nhiều Alibaba Cloud accounts**, key của client pool cần:

~~~text
(clientIdentity/account/assumedRole, product, regionId, networkType, endpoint)
~~~

Một credentials client với RAM role trong **account A** không tự có quyền quản lý account B. Cross-account truy cập cần **AssumeRole/trust policy/ExternalId (nếu phù hợp)** và roles quyền tối thiểu. Đừng “đổi endpoint” để mong đi vào account khác.

### 11.6. Request từ user input phải qua authorization

Ví dụ người dùng chọn "Tokyo" trong dashboard:

1. Spring Security xác minh caller thuộc ops team/tenant được xem Tokyo.
2. Map "Tokyo" → `ap-northeast-1` qua allowlisted catalog.
3. Chọn scoped role/client theo account/region.
4. Gọi **read-only** DescribeInstances với pagination.
5. Redact metadata và ghi audit.
6. Không cho HTTP caller gửi endpoint hostname/AccessKey đến server.

## 12. Cách lấy endpoint khác bằng region resolution

### 12.1. Cấu hình ngắn chỉ có region

~~~java
com.aliyun.credentials.Client creds =
    new com.aliyun.credentials.Client();

Config config = new Config()
    .setCredential(creds)
    .setRegionId("cn-hangzhou");

Client ecs = new Client(config);
~~~

Nếu SDK product đã có `endpointMap` hoặc rule phù hợp, client có thể tự resolve endpoint. Nếu không có, sẽ có lỗi endpoint missing hoặc invalid region. Trong production **ưu tiên explicit verified endpoint** để dự báo được network path.

### 12.2. `setNetwork("vpc")` không thay explicit endpoint trong mọi trường hợp

Java V2.0 có `Config.setNetwork("vpc")` và `Config.setSuffix(...)` để hỗ trợ logic dựng endpoint khi dùng region resolution. Ví dụ mô tả:

~~~java
Config config = new Config()
    .setCredential(creds)
    .setRegionId("ap-southeast-1")
    .setNetwork("vpc");
~~~

Tuy nhiên:

- **Nên dùng `setEndpoint("ecs-vpc.ap-southeast-1.aliyuncs.com")`** cho ECS VPC theo trang tài liệu endpoint cụ thể.
- `setNetwork("vpc")` không có nghĩa private routing đã sẵn sàng.
- Một số products dùng `intranet` hoặc `accelerate` riêng; **SLS** có trường hợp đặc biệt.
- Nếu `endpointMap` xác định host public và resolver không xử lý network type như bạn dự đoán, phải thử network bằng actual call, không suy luận từ property.
- Không kết hợp `setEndpoint("public-host")` với `setNetwork("vpc")` rồi mong SDK tự override endpoint đã explicit.

### 12.3. Service examples khác ECS

| Sản phẩm | API/client | Endpoint cần tra |
| --- | --- | --- |
| ECS | `ecs20140526.Client` | Regional ECS public/VPC table |
| VPC | `vpc20160428.Client` | VPC OpenAPI regional endpoints |
| RDS management | RDS service V2.0 SDK | Region + RDS OpenAPI endpoint, **không phải JDBC** |
| RAM/STS | IAM/STS SDK | Centralized/service endpoints theo scope |
| EventBridge | EventBridge product SDK | Event bus OpenAPI endpoint theo region |
| OSS | OSS Java SDK V2 | **OSS regional object endpoint** và signing/region config riêng |
| FC | Function Compute SDK/OpenAPI | FC service endpoint + endpoint version khác |
| SLS | SLS SDK/OpenAPI | Có `intranet`/`accelerate` network types đặc thù |

**Không lấy một endpoint của ECS rồi áp sang OSS**. Một object URL `https://bucket.oss-ap-southeast-1.aliyuncs.com/file.pdf` không thể dùng làm ECS `DescribeInstances` endpoint.

## 13. HTTP timeouts, retries, TLS, proxy và connection pool

### 13.1. Default và ưu tiên cấu hình

Theo Java V2.0 docs:

| Tính năng | Mặc định | Ưu tiên |
| --- | --- | --- |
| Protocol | HTTPS | Config |
| Connect timeout | 5.000 ms | RuntimeOptions → Config → default |
| Read timeout | 10.000 ms | RuntimeOptions → Config → default |
| Automatic network retry | Tắt | RuntimeOptions → default |
| Attempts khi retry bật | 3 (theo docs) | RuntimeOptions |
| TLS certificate validation | Bật | RuntimeOptions.ignoreSSL=false |
| Idle connections | 5 default | Config/RuntimeOptions tùy API |
| Idle connection lifetime | 10 giây (theo connection pool docs) | SDK implementation |
| Proxy | Không dùng nếu chưa chỉ định | Config/RuntimeOptions |

Không copy `ignoreSSL=true` từ một snippet debug vào production. Khi dùng client HTTPS sau corporate proxy, kiểm tra CA chain/hostname đúng thay vì tắt verification.

### 13.2. Timeout budget theo use case

Read-only inventory:

~~~text
HTTP service deadline (total)    = 3 seconds (example)
ECS connect timeout              = 0.5 seconds
ECS read timeout                 = 1.0 seconds
Client retries                   = 0-1 bounded retries in 3s budget
Application fallback             = recent cached inventory with stale label
~~~

Các số chỉ là **thiết kế giả định**; nếu `RuntimeOptions` cho phép 3 attempts mỗi lần readTimeout 1s cộng connection overhead thì **deadline 3s có thể bị vượt**, cần thêm cancellation/time-budget design ở application.

Các operations tạo tài nguyên lớn thường có **long-running eventual completion**, nhưng bản thân OpenAPI request không nên bị chờ không giới hạn. Dùng operation ID + polling bounded theo API docs thay vì giữ một HTTP request suốt vài phút.

### 13.3. Retry chọn theo lỗi

| Lỗi | Có nên retry tự động? | Ghi chú |
| --- | --- | --- |
| TCP reset/temporary network | Có, bounded | Retry SDK network exception |
| Connect timeout | Có nếu idempotent | Recheck VPC path |
| HTTP 429/Throttling | Backoff theo API guidance | Rate limiting, jitter |
| HTTP 500/503 | Tùy operation/idempotency | Kiểm tra side effect ambiguous |
| `UnauthorizedOperation` / 403 | Không mù | Sửa RAM policy/role |
| `InvalidRegionId` / invalid parameter | Không | Sửa request/region |
| Wrong endpoint hostname | Không | Sửa Config DNS/endpoint |
| TLS cert invalid | Không | Sửa truststore/cert |
| `DescribeInstances` read-only | Bounded retry thường an toàn | OpenAPI quota vẫn có |
| `RunInstances`/`DeleteInstance` | Không retry vô điều kiện | ClientToken/API idempotency và reconcile |

### 13.4. Tối ưu connection pool

Mã Java V2.0 tài liệu `Configure HTTP connection pool`:

~~~java
Config config = new Config()
    .setCredential(credentials)
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
    .setMaxIdleConns(10);
~~~

- Không tạo 1000 clients ở startup khi app chỉ gọi 2 regions.
- Giám sát sockets, latency, thread usage và throttling.
- Không nhầm `maxIdleConns` với max in-flight requests, request queue size hoặc API quota.
- Đo năng lực thực khi dùng multiple Spring Boot pods, vì mỗi Pod sở hữu pool độc lập.
- Đừng tạo một client per user/tenant khi có thể dùng assumed-role scopes ít hơn và policy an toàn.

### 13.5. Proxy/noProxy

Nếu môi trường cần proxy:

~~~java
Config config = new Config()
    .setCredential(credentials)
    .setRegionId("ap-southeast-1")
    .setEndpoint("ecs.ap-southeast-1.aliyuncs.com")
    .setHttpsProxy("https://proxy.example.internal:8443")
    .setNoProxy("ecs-vpc.ap-southeast-1.aliyuncs.com");
~~~

**Đây là minh họa API fields**, `proxy.example.internal` không phải proxy có thật. Tránh chứa password trực tiếp trong proxy URI; lấy từ secret manager với phương thức client hỗ trợ. Khi chạy qua VPC, kiểm tra `noProxy` để private endpoint không bị gửi ra proxy public trái ý muốn.

### 13.6. Retry budget và chi phí gián tiếp

Ví dụ 50 pods x 20 calls/s = **1000 OpenAPI calls/s**. Nếu mỗi request gặp network error và retry thêm 2 lần, có thể thành **3000 attempted calls/s**, gây throttling/quota, latency và log noise. Giới hạn:

- Cache inventory snapshot theo SLA freshness.
- Rate limit/circuit breaker theo region và operation.
- Batching/pagination đúng API.
- Không triển khai synthetic health checks quá dày.
- Dùng jitter cho recurring audits.
- Alerts cho API throttling, unexpected retry spikes và auth failures.

## 14. Troubleshooting: tìm lỗi ở Java, credential hay endpoint

### 14.1. Sơ đồ phân tầng

~~~mermaid
flowchart TD
    START["Java OpenAPI call failed or returned empty"] --> SDK{"Dependencies / JDK compatible?"}
    SDK -->|"No"| BUILD["SDK version, Maven tree, Java compiler"]
    SDK -->|"Yes"| CREDS{"Credentials chain resolved?"}
    CREDS -->|"No"| ID["System props, env, OIDC, ECS RAM role, STS"]
    CREDS -->|"Yes"| DNS{"Endpoint hostname resolves?"}
    DNS -->|"No"| HOST["Verified product/region endpoint and DNS"]
    DNS -->|"Yes"| TCP{"TCP HTTPS 443 and TLS works?"}
    TCP -->|"No"| NET["VPC route, SG, proxy, CA, truststore"]
    TCP -->|"Yes"| RAM{"Authorized for action/resource?"}
    RAM -->|"No"| POLICY["RAM identity, action, resource, conditions"]
    RAM -->|"Yes"| REGION{"Config region, endpoint, request RegionId aligned?"}
    REGION -->|"No"| FIX["Fix endpoint/region/version mismatch"]
    REGION -->|"Yes"| RESP["Response filters, pagination, account scope"]
    RESP --> DONE["Record sanitized RequestId and result"]
~~~

Nếu `TotalCount=0` nhưng OpenAPI trả thành công, cần xác minh account/region và filters trước khi nghi quyền. Nếu `UnknownHostException` xảy ra, tăng RAM rights là sai tầng.

### 14.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| `Cannot find symbol Config` | Import/missing Tea SDK | `com.aliyun.teaopenapi.models.Config` |
| `DefaultAcsClient` class not found | Trộn Classic V1/V2 | Kiểm tra Maven artifact và import |
| `NoSuchMethodError` / `NoSuchFieldError` | Transitive dependency conflict | Maven dependency tree, runtime classpath |
| `release version 17 not supported` | Maven chạy JDK cũ | `mvn -version`/Java toolchain |
| `Could not find artifact` | Sai artifact/version | SDK Center/Maven Central |
| `unable to get credentials from any provider` | Thiếu AK/STS/OIDC/RAM role | Provider chain và runtime env |
| `Failed to get RAM session credentials` | ECS metadata role/IMDS config | Role attachment, IMDS mode |
| `InvalidAccessKeyId` | Key sai, bị vô hiệu hoặc expired | Credential source/rotation |
| `SignatureDoesNotMatch` | Secret/token/signature/time/hostname | STS session, clock, exact endpoint |
| `UnauthorizedOperation` / 403 | RAM action/resource/conditions không cho | Role, policy, account |
| `AccessKey network restriction denied` | Source IP ngoài allowlist | AK network policy |
| `UnknownHostException` / NXDOMAIN | Endpoint/DNS sai | Endpoint table, DNS resolver |
| TCP connect timeout | SG/NACL/VPC route/NAT/proxy | Network path tới host:443 |
| Read timeout | Response quá chậm hoặc timeout thấp | Deadline, downstream p99 |
| `SSLHandshakeException` / PKIX | CA/hostname/truststore/proxy TLS | Cert chain, **không tắt** TLS validation |
| `Unexpected response code for CONNECT` | HTTP proxy tunnel sai | Proxy type và authentication |
| `Specified api is not found` / 404 | Wrong product API/endpoint/version | OpenAPI Developer Portal |
| `SDK.InvalidRegionId` | Region sai hoặc SDK thiếu mapping | Region ID, SDK release, explicit endpoint |
| `config.endpoint can not be empty` | Không resolve endpoint | Verified hostname explicit |
| `ThrottlingException` | API flow control/quota | Rate limit/cache/backoff |
| `TotalCount=0` | Account/region không có ECS, filters sai | Console vùng, request pagination |
| Public works, VPC fails | Private route/DNS/SG không ổn | VPC endpoint reachability |
| Staging chạy, production lỗi | Credential precedence/config drift | So sanitized config và principal |

### 14.3. Kiểm tra dependency conflicts

Alibaba Cloud Java SDK FAQ cập nhật **22/10/2026** hướng dẫn dùng dependency tree khi gặp version conflicts:

~~~bash
# Lệnh dành cho người học trong project test; worker không chạy build.
mvn -version
mvn dependency:tree
mvn dependency:tree -Dincludes=com.aliyun
~~~

Spring Boot BOM có thể ảnh hưởng phiên bản thư viện HTTP/JSON/transitive Tea. Nếu artifact tải thành công nhưng runtime báo `NoSuchMethodError`, phải xem **runtime classpath thực**, không chỉ `pom.xml`.

### 14.4. RequestId, region và identity trong log

**RequestId OpenAPI** phục vụ tra cứu request server-side. **Spring traceId** liên kết business call chain. **ECS instanceId** định danh resource. Ba ID khác nhau.

Ví dụ structured log đã được làm sạch:

~~~json
{
  "time": "2026-11-29T05:00:00Z",
  "application": "learning-platform-ops",
  "operation": "Ecs.DescribeInstances",
  "region": "ap-southeast-1",
  "endpointType": "vpc",
  "endpointHost": "ecs-vpc.ap-southeast-1.aliyuncs.com",
  "result": "ERROR",
  "errorCategory": "OPENAPI_UNAUTHORIZED",
  "requestId": "<sample-id>",
  "traceId": "trace-lab-101",
  "latencyMs": 108
}
~~~

Không log AccessKey secret, STS token, signed authorization header, full ECS metadata/IPs hoặc private proxy credentials. Nếu error message chứa request internals, redaction phải xử lý trước khi đẩy SLS.

### 14.5. So sánh với OpenAPI Explorer

Nếu cùng API thành công trong **OpenAPI Explorer** nhưng Java thất bại, đối chiếu:

1. Product và API version.
2. Region ID/endpoint/network type.
3. Identity/account của Explorer so với ECS RAM role/STS thực sự của app.
4. Exact request parameters, filters và pagination.
5. DNS/VPC path khác nhau giữa portal và runtime.
6. Token expiry, signed timestamp, credentials chain precedence.
7. SDK artifact và transitive versions.

**OpenAPI Explorer success không chứng minh ACK Pod có route/permission tương đương.** Đừng copy credentials người dùng từ console sang Git để "đồng bộ" hai môi trường.

## 15. Bảo mật, IAM governance và vận hành production

### 15.1. Ba rào chắn độc lập

~~~mermaid
flowchart LR
    CONFIG["Approved region+endpoint catalog"] --> CLIENT["ECS Java SDK Client"]
    ROLE["ECS RAM role / OIDC"] --> STS["Temporary credentials"]
    STS --> CLIENT
    CLIENT --> HTTPS["TLS + VPC/public route"]
    HTTPS --> OPENAPI["ECS OpenAPI"]
    OPENAPI --> IAM["RAM action/resource/conditions"]
    IAM --> RESOURCE["Regional ECS resources"]
    AUDIT["ActionTrail, SLS, app metrics"] -. "Record control-plane calls" .-> OPENAPI
~~~

- **Network:** endpoint public/VPC, DNS, SG, proxy, TLS.
- **Authentication:** RAM role/OIDC/STS and provider chain.
- **Authorization:** RAM action/resource/conditions, approved regions and account trust.

Mở VPC route không cấp `ecs:DescribeInstances`. Có IAM quyền nhưng DNS lỗi thì vẫn không gọi API. Và có quyền liệt kê instance không có nghĩa được công khai metadata cho học viên.

### 15.2. Policy hạn chế phạm vi

Policy `ecs:DescribeInstances` với `Resource:"*"` ở mục 6 minh họa khả năng read-only rộng. Theo **DescribeInstances API authorization reference** cập nhật **10/09/2026**, API hỗ trợ **resource-level ARNs cho ECS instances** và có condition `ResourceOwner`.

Vì vậy production cần review:

- Có thể giới hạn region/account/instance ARNs đúng syntax không?
- Action chính xác là `ecs:DescribeInstances`; có dependent actions không?
- Condition keys hỗ trợ với API này là gì?
- Role trust policy cho ECS/ACK đúng principal không?
- Có organization deny boundary ngăn cross-region/cross-account không?
- Ứng dụng có approved region allowlist để giảm nhầm lẫn không?

**Không dùng `AdministratorAccess` để sửa lỗi 403** khi chưa rõ principal và action.

### 15.3. Provider chain precedence là security control

~~~text
Production ECS:
  Role attached      = learning-inventory-readonly
  Environment AK     = leftover staging AK
  Default provider   = environment credentials earlier than ECS role
  Actual API caller  = staging AK, not ECS role
~~~

Cần loại bỏ environment/system properties chứa credentials không chủ ý; dùng explicit role/OIDC khi cần có tính quyết định và kiểm tra principal/account qua API identity được tổ chức duyệt. Không ghi raw credentials trong logs.

### 15.4. ActionTrail và OpenAPI logs

**ActionTrail** hỗ trợ ghi lại activities qua console/OpenAPI/developer tools. Tài liệu **ActionTrail** cập nhật 15/06/2026 nêu management events được lưu mặc định trong cửa sổ khoảng **90 ngày**; **data events** không tự thu thập/lưu nếu chưa bật trail tương ứng.

Tài liệu **OpenAPI log query** cập nhật 20/06/2026 giới thiệu usage statistics và truy vấn logs qua ActionTrail. **Không suy luận mọi read-only API call chắc chắn có audit entry**; event support, account configuration và ingestion delay là các điều kiện phải kiểm tra.

Để điều tra:

- Từ application logs lấy product/region/action/RequestId.
- Trong OpenAPI Explorer xem API call usage thống kê.
- Trong ActionTrail console truy vấn events được thu thập.
- Với retention dài hơn, cấu hình delivery về SLS/OSS theo policy.
- Không đưa AccessKey secret, PII, metadata nhạy cảm vào ticket.

### 15.5. Rotation và thay đổi endpoint

**Rotation credentials:**

1. Cập nhật role/secret ở nguồn được hỗ trợ.
2. Provider có STS refresh khi token sắp hết hạn.
3. Nếu dùng long-lived AK, deploy/reload lại client khi cần; static copy không tự thay giá trị.
4. Thử read-only `DescribeInstances` và theo dõi 401/403.
5. Thu hồi AK cũ sau kiểm chứng, trừ trường hợp compromise phải revoke ngay.

**Endpoint cutover:**

1. Review product/region/data residency và hostname table.
2. Update catalog/config version.
3. Tạo client mới, không mutate shared client.
4. Canary read-only call; theo dõi errors/latency.
5. Rollout dần trên ECS/ACK/SAE và có rollback.
6. Không tự failover sang region khác để sửa lỗi timeout khi resource thực sự ở region ban đầu.

### 15.6. Dependency, costs và quan sát

- Pin `ecs20140526`, `credentials-java` versions; audit CVEs/transitive dependencies.
- Không dùng literal `latest-version` làm version Maven.
- Giữ JDK security updates, TLS hostname/CA validation.
- Theo dõi OpenAPI throttling/rate, retry amplification và connection pool usage.
- Xem chi phí NAT/cross-region networking, PrivateLink (nếu dùng), proxy/SLS/CloudMonitor.
- Hạn chế synthetic healthcheck OpenAPI call frequency.
- Bảo vệ endpoint catalog như config infrastructure, dù hostname không phải secret.
- Duy trì endpoint/role/region change ticket có người review.

### 15.7. Production anti-patterns

Không làm:

- Hard-code root AccessKey vào `Config`/Dockerfile/Git.
- Tạo một `new Credentials Client()` trong mỗi request.
- Chọn endpoint bằng user-supplied arbitrary hostname.
- Tự ghép `-vpc` cho mọi product.
- Set `ignoreSSL=true` khi cert không hợp lệ.
- Cho SDK retry vô hạn thao tác tạo/xóa resource.
- Dùng một client mutable dùng chung, đổi endpoint theo user request.
- Cho human-facing dashboard trả raw `DescribeInstancesResponse.body.toMap()`.
- Fallback sang region khác mà không biết data location.
- Cấp `AliyunECSFullAccess` cho app chỉ đọc inventory.

## 16. Bài thực hành A: ECS OpenAPI public endpoint, đọc an toàn

### 16.1. Mục tiêu

Dùng một **Java 17 Maven project** gọi `DescribeInstances` cho Singapore bằng **ECS public OpenAPI endpoint** với identity được cấp quyền. Bài lab **không tạo/sửa/xóa ECS instances**.

| Mục | Giá trị |
| --- | --- |
| API | `Ecs 2014-05-26 / DescribeInstances` |
| Region | `ap-southeast-1` |
| Public endpoint | `ecs.ap-southeast-1.aliyuncs.com` |
| SDK | `com.aliyun:ecs20140526` V2.0 |
| Credential | RAM user/test role với quyền đọc ECS |
| Java/Maven | JDK 17, Maven 3.x |
| Kết quả | API success, TotalCount ≥ 0 |
| Safety | No root AK, no metadata leaks, no resource modifications |

### 16.2. Bước A1 — Chuẩn bị identity

1. Đăng nhập account test được phê duyệt, chọn region Singapore.
2. Dùng RAM role/user chỉ có `ecs:DescribeInstances` theo policy có scope phù hợp.
3. Nếu chạy trên laptop, dùng **temporary STS credentials** khi tổ chức có cơ chế cấp; không tạo root AK.
4. Nếu buộc dùng AccessKey trong lab, đặt trong secure environment/secret injection theo policy, không echo giá trị vào logs.
5. Không gửi credentials vào chat, issue, README, screenshot hoặc Git.

### 16.3. Bước A2 — Tạo project

Sử dụng `pom.xml` trong mục 5.2. Tạo các classes trong package:

~~~text
src/main/java/com/example/learning/alibaba/
  EcsClientFactory.java
  DescribeEcsInstancesLab.java
~~~

Các lệnh **dành cho người học**:

~~~bash
# Trong thư mục project LAB có pom.xml
java -version
mvn -version
mvn dependency:tree
mvn package -DskipTests
~~~

Trong môi trường CI/production, không bỏ qua tests khi có test suite; `-DskipTests` ở đây chỉ dùng để minh họa xác minh biên dịch lần đầu trong lab.

### 16.4. Bước A3 — Kiểm tra cấu hình

~~~text
Credentials  = DefaultCredentialsProvider chain (approved)
Config.regionId  = ap-southeast-1
Config.endpoint  = ecs.ap-southeast-1.aliyuncs.com
Request.RegionId = ap-southeast-1
Protocol = HTTPS
Action   = DescribeInstances
~~~

Lưu ý **chọn region trên console không tự thay `Request.RegionId` trong Java code**. Phải truyền đúng giá trị trong ứng dụng.

### 16.5. Bước A4 — Gọi API

Chạy `DescribeEcsInstancesLab.main` hoặc `EcsInventoryService.listFirstPageSummary()` trong Spring Boot:

- Request thành công nhưng `TotalCount=0` là **kết quả hợp lệ** nếu account chưa có ECS.
- Request thành công và `TotalCount>0` là bằng chứng dữ liệu được truy vấn đúng scope, nhưng không xác nhận có quyền cập nhật/xóa.
- Lấy RequestId khi cần xử lý sự cố, không dump toàn bộ metadata.
- Ghi runtime SDK version, endpoint type, region, latency và error code nếu lỗi.

### 16.6. Bước A5 — Negative tests

| Test | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| A1 | Đúng region/endpoint/role | Success |
| A2 | Region ngoài allowlist `unknown-region` | Factory fail-fast |
| A3 | Principal test thiếu `ecs:DescribeInstances` | AuthZ deny |
| A4 | Wrong hostname không resolve | DNS error |
| A5 | Đúng endpoint nhưng không có ECS | Success TotalCount=0 |
| A6 | Public endpoint không có network egress | Connect timeout |
| A7 | Xóa nguồn credentials được phép trong lab | Provider-chain error |
| A8 | Wrong product endpoint | API/HTTP protocol error |
| A9 | Request RegionId khác Config region | Mismatch; không tự routing |
| A10 | SDK artifact version không tồn tại | Maven resolution failure |

Negative test A3 phải dùng **principal lab riêng**, không thu hồi RAM rights của service production.

### 16.7. Kết quả cần lưu

~~~yaml
# Lab worksheet, KHÔNG phải Alibaba Cloud OpenAPI payload.
labA:
  service: ECS
  sdkGeneration: V2
  endpoint: ecs.ap-southeast-1.aliyuncs.com
  regionId: ap-southeast-1
  credentialMode: "<RAM role / OIDC / STS / scoped AK>"
  observed:
    sdkDependencyResolved: "<pass/fail>"
    describeInstancesSucceeded: "<pass/fail>"
    emptyResultHandled: "<pass/fail>"
    denyWithoutPermission: "<pass/fail>"
    invalidRegionRejected: "<pass/fail>"
    wrongHostnameRejected: "<pass/fail>"
  security:
    secretsInLogs: "<measured>"
    reviewer: "<owner>"
~~~

## 17. Bài thực hành B: ECS RAM role + VPC endpoint

### 17.1. Mục tiêu

Cùng API `DescribeInstances` nhưng Java app chạy trên **ECS hoặc ACK test node** nằm trong **VPC có đường đi tới ECS VPC API endpoint**. Không dùng public endpoint hay long-lived credentials khi provider có role phù hợp.

~~~mermaid
flowchart LR
    APP["ECS / ACK lab workload"] --> IMDS["RAM Role / OIDC STS"]
    IMDS --> SDK["Credentials tool + ECS V2 Client"]
    SDK --> NET["VPC DNS + routing + HTTPS 443"]
    NET --> EP["ecs-vpc.ap-southeast-1.aliyuncs.com"]
    EP --> IAM["RAM authorize ecs:DescribeInstances"]
    IAM --> ECS["Singapore ECS resources"]
~~~

### 17.2. Preflight network/security

| Điều kiện | Kiểm tra |
| --- | --- |
| Region | Workload và endpoint phù hợp `ap-southeast-1` |
| Endpoint | `ecs-vpc.ap-southeast-1.aliyuncs.com` |
| Network | VPC routes, vSwitch/SG egress, DNS |
| Protocol | HTTPS 443, TLS certificate validated |
| Credential | ECS RAM role hoặc workload OIDC/STS |
| Permissions | `ecs:DescribeInstances` scope được duyệt |
| Proxy | Không làm VPC request đi ra proxy public trái ý muốn |
| Security | No public endpoint fallback làm bypass policy |
| Test | Authorized read và negative IAM deny |

### 17.3. Bước B1 — Gắn RAM role

1. Tạo role test tin cậy ECS (hoặc ACK OIDC role theo feature của cluster).
2. Grant quyền `DescribeInstances` cần thiết trong tài khoản/region.
3. Gắn role vào instance hoặc ServiceAccount theo cách được sản phẩm hỗ trợ.
4. Xóa env/system props AccessKey không cần thiết để default chain không ưu tiên nhầm.
5. Kiểm tra role/metadata credential provider có thể phát STS và refresh.
6. Không lấy STS token ra stdout, file hoặc screenshots.

### 17.4. Bước B2 — Kiểm tra route

Từ runtime **ECS/ACK lab**:

~~~bash
ECS_VPC_HOST="ecs-vpc.ap-southeast-1.aliyuncs.com"
nslookup "$ECS_VPC_HOST"
nc -vz "$ECS_VPC_HOST" 443
openssl s_client -connect "$ECS_VPC_HOST:443" \
  -servername "$ECS_VPC_HOST" -verify_return_error
~~~

**Lưu ý:** Đây là chẩn đoán DNS/TCP/TLS; không dùng để xác nhận RAM permission. Nếu app dùng corporate proxy, xác minh noProxy/private routing tương ứng.

### 17.5. Bước B3 — Chọn VPC endpoint trong Config

~~~java
com.aliyun.credentials.Client creds =
        new com.aliyun.credentials.Client();

Config config = new Config()
        .setCredential(creds)
        .setRegionId("ap-southeast-1")
        .setEndpoint("ecs-vpc.ap-southeast-1.aliyuncs.com")
        .setProtocol("HTTPS");

com.aliyun.ecs20140526.Client ecs =
        new com.aliyun.ecs20140526.Client(config);
~~~

Thực hiện `DescribeInstancesRequest.setRegionId("ap-southeast-1")` và đọc `TotalCount`.

### 17.6. Bước B4 — Negative tests

- Từ **máy không có VPC route**, VPC endpoint có thể không resolve hoặc connect; không mong SDK tự chuyển sang public.
- Dùng principal có network access nhưng thiếu `DescribeInstances`: OpenAPI phải deny.
- Đổi sang hostname public với outbound Internet bị chặn: không được tự mở NAT/SG để “fix” nếu architecture yêu cầu private.
- Thử credentials tool khi ECS role chưa gắn: lỗi provider chain/IMDS, không phải lỗi endpoint.
- Thử một certificate hostname không trùng (trong lab TLS test được phép): phải reject, không dùng `ignoreSSL`.
- Xoay role credentials/đợi refresh trong môi trường test: app chạy lâu phải tiếp tục đọc được theo policy.

### 17.7. Bước B5 — So sánh

| Tiêu chí | Public | VPC |
| --- | --- | --- |
| Endpoint | ecs.ap-southeast-1.aliyuncs.com | ecs-vpc.ap-southeast-1.aliyuncs.com |
| Transport | HTTPS | HTTPS |
| RAM permission | Có | Có |
| Default credential chain | Giống cơ chế nếu identity giống | Giống cơ chế nếu identity giống |
| Client RegionId | ap-southeast-1 | ap-southeast-1 |
| Nhu cầu route | Public Internet path được phép | Private VPC path được phép |
| Lỗi thường gặp | Proxy/NAT/egress | DNS/SG/VPC route |
| Automatic public fallback | Không mặc định | Không mặc định |
| Security | IAM/TLS/egress policies | IAM/TLS/private routing |

**VPC endpoint không cho ứng dụng thêm quyền đọc ECS**. Nếu public success và VPC fail, trước tiên kiểm tra **network**, không tự cấp RAM FullAccess.

## 18. Bài thực hành C: multi-region endpoint catalog và test mismatch

### 18.1. Mục tiêu

Dùng `EcsEndpointCatalog` và `RegionalEcsClients` ở mục 11 để đọc một trang ECS instances từ **Singapore**, **Tokyo** và **Jakarta**, xác nhận không có client/region race và kiểm chứng khi có region ngoài allowlist.

### 18.2. Chuẩn bị catalog

| Region | Public hostname | VPC hostname |
| --- | --- | --- |
| Singapore `ap-southeast-1` | `ecs.ap-southeast-1.aliyuncs.com` | `ecs-vpc.ap-southeast-1.aliyuncs.com` |
| Tokyo `ap-northeast-1` | `ecs.ap-northeast-1.aliyuncs.com` | `ecs-vpc.ap-northeast-1.aliyuncs.com` |
| Jakarta `ap-southeast-5` | `ecs.ap-southeast-5.aliyuncs.com` | `ecs-vpc.ap-southeast-5.aliyuncs.com` |

Endpoint tables từ tài liệu ECS ngày **28/10/2026**. Tài nguyên ở các regions khác nhau có thể thuộc cùng account nhưng cần đúng permissions.

### 18.3. Bước C1 — Tạo factory theo network type

- Dùng một credentials provider đã xác minh.
- Tạo một `RegionalEcsClients` cho public hoặc VPC, không mix network modes dưới cùng cache key.
- Khởi tạo client cho mỗi region theo catalog bằng `computeIfAbsent`.
- Không nhận raw endpoint hostname từ REST query.
- Đặt rate cap khi gọi nhiều regions; thử từng vùng trước khi chạy song song.

### 18.4. Bước C2 — Chạy read-only theo vùng

~~~java
// Snippet trong service class có regionalClients đã được inject.
for (String region : EcsEndpointCatalog.REGIONS.keySet()) {
    var client = regionalClients.forRegion(region);
    var req = new DescribeInstancesRequest()
            .setRegionId(region)
            .setPageNumber(1)
            .setPageSize(10);
    var resp = client.describeInstancesWithOptions(
            req, new RuntimeOptions());

    System.out.println(region
            + ": count=" + resp.body.getTotalCount());
}
~~~

Đoạn này cần import `DescribeInstancesRequest` và `RuntimeOptions` và đúng biến `regionalClients`; không phải một Java file hoàn chỉnh. Nếu một region bị 403, các regions khác **có thể vẫn trả kết quả** nếu app xử lý partial failures thay vì throw cả vòng.

### 18.5. Bước C3 — Negative tests về region/endpoint

| Test | Cấu hình | Kỳ vọng |
| --- | --- | --- |
| C1 | Singapore region + Singapore endpoint | Success |
| C2 | Tokyo region + Tokyo endpoint | Success nếu policy cho |
| C3 | Singapore region + Tokyo endpoint | Detect mismatch/fail validation |
| C4 | `invalid-xx-1` | Reject allowlist |
| C5 | VPC endpoint từ public-only runner | DNS/route failure |
| C6 | One region lacks RAM permission | Region-specific authorization failure |
| C7 | Two threads cùng xin Singapore client | Reuse one cached client instance |
| C8 | Two threads xin different regions | Independent clients, no endpoint mutation |
| C9 | Wrong product endpoint | API error, no credential leakage |
| C10 | Source `ALIBABA_CLOUD_ACCESS_KEY_ID` không chủ ý | Detect unexpected principal/account |

### 18.6. Bước C4 — Pure unit test cho catalog

Không cần gọi cloud để kiểm chứng mapping/fail-fast. Ví dụ Java JUnit 5 (bổ sung JUnit dependency trong **project test**, không phải ghi file mới trong module bài học):

~~~java
package com.example.learning.cloud;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EcsEndpointCatalogTest {
    @Test
    void singaporeVpcEndpointIsExplicit() {
        var endpoints = EcsEndpointCatalog.REGIONS.get(
            "ap-southeast-1");
        assertNotNull(endpoints);
        assertEquals(
            "ecs-vpc.ap-southeast-1.aliyuncs.com",
            endpoints.vpcEndpoint());
    }

    @Test
    void unapprovedRegionIsAbsent() {
        assertFalse(EcsEndpointCatalog.REGIONS
            .containsKey("invalid-xx-1"));
    }
}
~~~

**Unit tests trên catalog không chứng minh DNS/STS/RAM**; integration tests trên ECS/ACK lab mới kiểm chứng end-to-end.

### 18.7. Bước C5 — Ghi kết quả

~~~yaml
# Lab C report worksheet; không phải SDK config.
labC:
  selectedAccount: "<approved-account-scope>"
  credentialMode: "<ECS role / OIDC / STS>"
  regions:
    ap-southeast-1: "<observed-success-failure>"
    ap-northeast-1: "<observed-success-failure>"
    ap-southeast-5: "<observed-success-failure>"
  tests:
    regionEndpointAligned: "<pass/fail>"
    unauthorizedRegionRejected: "<pass/fail>"
    concurrentClientsNoMutation: "<pass/fail>"
    publicVsVpcNetworkDistinct: "<pass/fail>"
    principleOfLeastPrivilege: "<reviewed>"
  monitoring:
    requestIdsCollected: "<count>"
    secretsLogged: false
  cleanupApproved: false
~~~

Không điền "success" cho một region chưa thực sự chạy. Cần ghi giới hạn test, policy scope và owner vào report.

## 19. Những hiểu nhầm thường gặp

**“Region ID và Availability Zone ID là một.”** Không. `ap-southeast-1` là region, `ap-southeast-1a` là zone; không dùng ZoneId thay `setRegionId`.

**“Config.regionId tự động chuyển mọi request đến đúng host dù đã setEndpoint khác.”** Không. **Explicit endpoint** có ưu tiên cao hơn region-based addressing.

**“Request.RegionId luôn chỉ định hostname nơi SDK kết nối.”** Không. Hostname do `Config.endpoint` hoặc SDK resolution quyết định; API request field xác định resource scope theo operation.

**“Tôi đã chọn Singapore trong console thì Java cũng tự dùng Singapore.”** Không. Java configuration/request values độc lập với UI region selection.

**“Endpoint nào có tên ecs đều quản lý được tài nguyên mọi region.”** Không thể giả định. Dùng endpoint đúng region/service theo docs; một số services có central endpoints với semantics riêng.

**“Mọi VPC endpoint có dạng product-vpc.region.aliyuncs.com.”** Không. Service/edition naming có thể khác, không tự dựng.

**“Dùng VPC endpoint tự động được quyền đọc ECS.”** Không. Cần Credentials/RAM permissions.

**“RAM role đúng thì khỏi cần DNS/HTTPS.”** Không. Network và identity là các tầng độc lập.

**“Public endpoint luôn nhanh hơn VPC endpoint.”** Không. Latency phụ thuộc runtime region, routing, internet/NAT và product implementation; cần đo.

**“VPC endpoint luôn miễn phí hoặc không cần thiết lập mạng.”** Không được mặc định. Kiểm tra network topology và billing model đúng dịch vụ.

**“Một `DefaultAcsClient` có thể dùng như `com.aliyun.ecs20140526.Client`.”** Không. V1.0 và V2.0 khác packages, request/response types và config.

**“Java Async SDK và SDK V2.0 đồng bộ có cùng credential/endpoint builder.”** Không. Artifact/classes khác; phải theo docs tương ứng.

**“Chỉ cần thêm `aliyun-java-sdk-core` là compile được ECS V2.”** Không. Cần product-specific artifact `ecs20140526` và Tea dependencies của generation V2.

**“Có Client trong tên class nên import hai `Client` không có vấn đề.”** Java không import hai simple names trùng trong cùng file; dùng fully qualified name cho Credentials Client.

**“Muốn dùng VPC thì chỉ việc `setNetwork("vpc")`, khỏi cần biết endpoint.”** Không nên suy luận; Java SDK docs khuyến nghị explicit verified VPC host.

**“VPC endpoint ECS ở Singapore chính là URL SSH vào ECS instance.”** Không. Đó là **ECS management OpenAPI host**.

**“RDS JDBC endpoint và RDS OpenAPI endpoint giống nhau.”** Không. Một bên data plane SQL, bên kia cloud control plane.

**“OSS object URL có thể dùng làm ECS OpenAPI endpoint.”** Không. Product client/signature/protocol khác.

**“Khi `DescribeInstances` trả 0 thì credentials sai.”** Không, tài khoản/region có thể chưa có instances hoặc filter quá hẹp.

**“Một `403` nghĩa là phải mở thêm port 443.”** Không nếu API đã trả HTTP 403; xem RAM action/resource conditions/identity.

**“`UnknownHostException` có thể sửa bằng cấp AdministratorAccess.”** Không; trước tiên kiểm tra endpoint hostname/DNS.

**“`SignatureDoesNotMatch` chỉ có thể do sai AccessKey.”** Có thể do token, timestamp, host/canonical request hoặc signing issues.

**“`config.endpoint can not be empty` luôn do thiếu `setRegionId`.”** Không, có thể SDK product thiếu endpointMap/không thể resolve, cần explicit endpoint.

**“Mỗi HTTP request nên new một SDK Client để an toàn luồng.”** Không. Alibaba SDK V2.0 Client thread-safe và nên reuse.

**“Một Credentials Client lấy STS token một lần rồi đưa vào Config static là auto-refresh.”** Không. Truyền provider client bằng `setCredential` để nó quản lý credential lifecycle; bản token copy static có thể hết hạn.

**“ECS RAM role luôn có ưu tiên hơn env AccessKey.”** Không theo default chain; environment credentials có thể được kiểm tra trước ECS role.

**“ACK Pod tự kế thừa RAM role của node theo đúng least privilege.”** Không nên giả định. Dùng supported workload identity/OIDC và trust boundaries.

**“Đổi endpoint là đủ để đổi account.”** Không. Account phụ thuộc credentials/assumed role và permissions.

**“Đổi endpoint khi client shared đang chạy là một cách multi-region ổn định.”** Không. Có thể race; dùng client per region/credential scope.

**“SDK mặc định retry mọi lỗi.”** Không. Java SDK V2.0 docs ghi auto network retry disabled mặc định.

**“Bật 3 retries luôn an toàn khi tạo/xóa tài nguyên.”** Không. Với side effects ambiguous cần client token/idempotency và reconciliation.

**“Tắt SSL hostname verification là cách sửa PKIX.”** Không trong production. Phải sửa CA/truststore/hostname/proxy.

**“`maxIdleConns` là limit API QPS.”** Không. Đó là giới hạn idle HTTP connections; quota và concurrency là vấn đề khác.

**“OpenAPI Explorer thành công nghĩa là ECS Pod của tôi cũng sẽ thành công.”** Không. Principal, VPC, endpoint, SDK version và request có thể khác.

**“RAM policy `Resource:"*"` chỉ đọc Singapore do Config.regionId=Singapore.”** Không. Config không phải IAM guardrail; policies/scopes phải review riêng.

**“`DescribeInstancesResponse.body.toMap()` luôn an toàn để in ra logs.”** Không. Có thể chứa metadata tài nguyên và network cần bảo mật.

**“Không cần tracking vì OpenAPI có RequestId.”** RequestId giúp trace một call, nhưng không thay application trace, security audit hay SLO monitoring.

## 20. Checklist triển khai an toàn

### 20.1. Chuẩn bị SDK và region

- [ ] Chọn **Alibaba Cloud Java SDK V2.0** đúng product và API version.
- [ ] Có JDK/Maven tương thích, dependencies pinned và kiểm tra CVEs.
- [ ] Không trộn imports/methods V1.0 hoặc Async SDK trong code V2 synchronous.
- [ ] Ghi service, resource region, API version và network type trong config.
- [ ] Tìm endpoint từ **OpenAPI Portal** hoặc service endpoint table, không đoán.
- [ ] `Config.regionId` và `Request.RegionId` nhất quán theo operation.
- [ ] `Config.endpoint` thuộc đúng product/region/network type.
- [ ] Nếu không set endpoint, đã test region resolution của product SDK.
- [ ] VPC endpoint đã được kiểm tra DNS/routing/SG/HTTPS từ runtime thật.
- [ ] Public endpoint chỉ dùng khi policy cho phép network egress.
- [ ] Các region/endpoint được đưa vào **allowlisted catalog** có review.
- [ ] Không truyền raw endpoint URL từ HTTP user input.
- [ ] Với multi-region, một client per credential/product/region/network scope.
- [ ] Không mutate Config của shared client trong nhiều threads.

### 20.2. Credentials, RAM và kết nối

- [ ] Không dùng root AccessKey hoặc hard-code secrets trong code/Git/CI logs.
- [ ] Dùng `com.aliyun.credentials.Client` cho default chain/STS auto-refresh phù hợp.
- [ ] Rà sự tồn tại của env/system props AK có thể override ECS/ACK role.
- [ ] Trên ECS có RAM role đúng trust policy và đủ quyền.
- [ ] Trên ACK/SAE dùng workload identity/OIDC/role theo supported integration.
- [ ] IAM action `ecs:DescribeInstances` được giới hạn resource/region/account khi hỗ trợ.
- [ ] Có policy review và audit/rotation/revocation procedures.
- [ ] HTTPS/TLS certificate validation đang bật, không có `ignoreSSL=true` production.
- [ ] Proxy/noProxy phù hợp public/VPC path, không lộ proxy password.
- [ ] Timeouts và retries có giới hạn theo SLO; không retry blind write APIs.
- [ ] SDK Client và Credentials Client được reuse thay vì new per request.
- [ ] Connection pool metrics được theo dõi; không đồng nhất maxIdleConns với QPS.

### 20.3. Verification và operations

- [ ] Test `DescribeInstances` read-only ở đúng region, kể cả trường hợp 0 instances.
- [ ] Test endpoint public vs VPC khi các đường được phép.
- [ ] Test region mismatch, unknown region và unauthorized principal trong lab.
- [ ] Test credential STS refresh/rotation theo thời gian an toàn.
- [ ] Có read-only smoke tests trước production rollout.
- [ ] Có structured logs product/action/region/endpointType/RequestId/latency.
- [ ] Logs/trace không chứa AccessKey, STS token hoặc raw private metadata.
- [ ] Có API quota/throttling và retry-storm alerts.
- [ ] Có network timeout, DNS, TLS, RAM error dashboards và runbook.
- [ ] Có security audit qua ActionTrail/SLS khi event recording hỗ trợ.
- [ ] Có endpoint/region config change process, canary và rollback.
- [ ] Có FinOps review cho egress/NAT/proxy/monitoring và synthetic API calls.
- [ ] Mọi test có owner/evidence; không báo production ready chỉ vì compile thành công.

### 20.4. Phiếu Go/No-Go

~~~yaml
# Production readiness worksheet; KHÔNG phải SDK hoặc Cloud API payload.
goNoGo:
  serviceName: CLOUD_PROVIDERS_ALIBABA
  lesson: "Khởi tạo OpenAPI client và cấu hình endpoint theo region"
  sdk:
    generation: "Java V2.0"
    product: ECS
    apiVersion: "2014-05-26"
    dependencyVersionsPinned: "<evidence>"
    dependencyAuditPassed: "<evidence>"
  endpoint:
    regionId: "ap-southeast-1"
    hostname: "ecs-vpc.ap-southeast-1.aliyuncs.com"
    explicitEndpointVerified: "<evidence>"
    vpcDnsTcpTlsPassed: "<evidence>"
    correctRequestRegionPassed: "<evidence>"
  credentials:
    provider: "<RAM role / OIDC / STS>"
    precedenceReviewed: "<evidence>"
    leastPrivilegeReviewed: "<evidence>"
    rotationTested: "<evidence>"
  operations:
    authorizedReadSucceeded: "<evidence>"
    unauthorizedReadDenied: "<evidence>"
    networkFailureClassified: "<evidence>"
    regionMismatchRejected: "<evidence>"
    noSensitiveLogging: "<evidence>"
    ownerApproval: "<required>"
~~~

Đây là **bảng kế hoạch**, không phải bằng chứng đã thực hiện thử nghiệm trên tài khoản thật.

## 21. Câu hỏi tự đánh giá

1. Vì sao `RegionId` không giống `ZoneId`?
2. Endpoint có mục đích gì, khác ECS instance public IP thế nào?
3. Khi Config có cả `regionId` và `endpoint`, cái nào quyết định hostname?
4. Tại sao `DescribeInstancesRequest.RegionId` vẫn cần truyền dù đã có endpoint?
5. Vì sao endpoint Singapore không nên dùng để quản lý ECS resources ở Tokyo?
6. Khi nào nên dùng explicit endpoint thay vì region-based resolver?
7. Java V2.0 resolver dùng `endpointMap` và fallback hostname rule ra sao?
8. Vì sao VPC endpoint không nên được tạo bằng string concatenation chung cho mọi product?
9. Public endpoint ECS Singapore và VPC endpoint tương ứng là gì?
10. VPC endpoint có tự bỏ qua RAM permissions không?
11. Tại sao RDS JDBC hostname không phải RDS OpenAPI hostname?
12. Alibaba Cloud Java SDK V1.0 và V2.0 khác nhau ở package/client nào?
13. Java Async SDK có dùng cùng `Client` API như Java V2.0 synchronous không?
14. Product Maven artifact `ecs20140526` có ý nghĩa gì?
15. `com.aliyun.teaopenapi.models.Config` dùng cho những settings nào?
16. `com.aliyun.credentials.Client` làm gì?
17. Vì sao `Config.setCredential(credentials)` tốt hơn static STS token?
18. Default credential provider chain có những nguồn phổ biến nào?
19. Tại sao một env AK có thể vô tình ghi đè ECS instance role?
20. Làm sao cấp quyền read-only đúng cho `DescribeInstances`?
21. `Resource:"*"` có tự giới hạn ở Config.regionId không?
22. Có thể dùng `AliyunECSFullAccess` để chữa 403 nhanh không?
23. Vì sao SDK Client nên được reuse trong Spring Boot?
24. Multi-region factory cần dùng key nào khi có nhiều accounts và network modes?
25. Tại sao không nên mutate shared Config.endpoint khi đa luồng?
26. Mặc định Java V2.0 có tự retry không?
27. RuntimeOptions và Config khác nhau về timeout precedence thế nào?
28. Khi nào retry `DescribeInstances` an toàn, khi nào retry `RunInstances` cần thận trọng?
29. `maxIdleConns` khác rate limit thế nào?
30. DNS success, TCP success, TLS success và OpenAPI success khác nhau ra sao?
31. Nếu `SSLHandshakeException`, vì sao không tắt `ignoreSSL`?
32. Nếu `TotalCount=0`, ba nguyên nhân hợp lệ cần kiểm tra?
33. Nếu client ở ACK không có credentials, role/node/Pod trust nên kiểm tra gì?
34. Khi OpenAPI Explorer chạy nhưng Java production lỗi, phải so sánh những gì?
35. Cần log RequestId/region/action ra sao mà không rò rỉ tài nguyên?
36. Bằng chứng nào đủ cho Go/No-Go deployment?

**Gợi ý đáp án:** (1) Zone thuộc region; (2) API hostname vs resource IP. (3) Explicit endpoint. (4) Xác định resource scope theo operation. (5) Region mismatch/routing risk. (6) VPC endpoint/known service host. (7) Map → construction rule → error khi không thể resolve. (8) VPC names vary. (9) `ecs.ap-southeast-1.aliyuncs.com` và `ecs-vpc.ap-southeast-1.aliyuncs.com`. (10) Không. (11) Data plane SQL vs control plane. (12) DefaultAcsClient vs ECS V2 Client/Tea Config. (13) Không, builder/credential provider khác. (14) Product + API version. (15) Credential/endpoint/transport/timeouts. (16) Resolve/refresh credentials. (17) Token rotation. (18) System props/env/OIDC/instance role/URI theo chain. (19) Env provider có ưu tiên trước. (20) RAM action/resource/conditions. (21) Không. (22) Không nên. (23) Thread safety/cache/pool. (24) Identity/product/region/network/endpoint. (25) Data race. (26) Không. (27) RuntimeOptions cao hơn Config. (28) Read-only vs potential side-effect duplication. (29) Pool idle connections ≠ OpenAPI QPS quota. (30) Mỗi bước kiểm tra một tầng. (31) MITM/security. (32) Không có ECS, sai region/account, filter/pagination. (33) OIDC/service account/IMDS role/permissions. (34) Principal, region, endpoint, network, SDK, request. (35) Sanitize. (36) Positive+negative tests, security review, metrics, rollback, owner approval.

## 22. Tài liệu chính thức và nguồn tham khảo

Các tài liệu dưới đây được đối chiếu theo nội dung công bố **2026**, trừ những tài liệu kỹ thuật cũ còn áp dụng. Endpoint/SDK/permission có thể được cập nhật sau thời điểm này; trước production cần xác minh **version/region/edition** và chính sách mới nhất.

### 22.1. Java SDK V2.0 và cấu hình OpenAPI

- [Alibaba Cloud SDK: Configure endpoints for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-configuration) — explicit endpoint ưu tiên, `endpointMap`, region resolution, VPC; cập nhật 21/09/2026.
- [Alibaba Cloud SDK: Manage credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default chain, ECS role, OIDC, STS, refresh, `Config.setCredential`; cập nhật 21/06/2026.
- [Alibaba Cloud SDK: V2.0 Java SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — `Config` fields, `RuntimeOptions`, network, timeouts; cập nhật 23/06/2026.
- [Alibaba Cloud SDK: Integrate a Java SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — JDK 8+, generated request/response, thread-safe client; cập nhật 11/09/2026.
- [Alibaba Cloud SDK: V1.0 and V2.0](https://www.alibabacloud.com/help/en/sdk/product-overview/differences-between-v1-and-v2-sdks) — generation và naming differences; cập nhật 21/06/2026.
- [Alibaba Cloud SDK: SDK version support matrix](https://www.alibabacloud.com/help/en/sdk/product-overview/alibaba-cloud-sdk-version-matrix) — lifecycle và minimum Java; cập nhật 24/09/2026.
- [Alibaba Cloud SDK: Upgrade V1.0 to V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/upgrade-v1-sdk-guide) — migration strategy và client compatibility.
- [Alibaba Cloud SDK: Java SDK FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — errors `InvalidRegionId`, endpoint, TLS, 403, dependency conflicts; cập nhật 22/10/2026.
- [Alibaba Cloud SDK: Retry mechanism for Java V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — default disabled, RuntimeOptions, network retries.
- [Alibaba Cloud SDK: Timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — timeout precedence, defaults.
- [Alibaba Cloud SDK: HTTP connection pool](https://www.alibabacloud.com/help/en/sdk/developer-reference/connection-pool-of-an-http-client) — `maxIdleConns` và reuse.
- [Alibaba Cloud SDK: Async Java endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-asynchronous-sdk-endpoint-configuration) — phân biệt AsyncClient với Tea sync SDK.
- [Alibaba Cloud SDK: Classic Java endpoint configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-1) — `DefaultProfile` và V1 behavior.

### 22.2. ECS product endpoints và API

- [ECS: Endpoints (API 2014-05-26)](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-endpoint) — Singapore/Tokyo/Jakarta public và VPC hosts; cập nhật 28/10/2026.
- [ECS: Java SDK V2.0 call examples](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — Maven, `DescribeInstancesRequest`/Response, RuntimeOptions, exceptions; cập nhật 10/04/2026.
- [ECS: DescribeInstances API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describeinstances) — RegionId, paging, request parameters, RAM authorization; cập nhật 10/09/2026.
- [Common region IDs](https://www.alibabacloud.com/help/en/user-center/developer-reference/common-region-id-reference) — region IDs theo sản phẩm, không đồng nhất toàn service portfolio.
- [Alibaba Cloud OpenAPI Developer Portal](https://api.alibabacloud.com/) — sản phẩm, API debugging, SDK examples và endpoints.

### 22.3. Audit và mã nguồn hỗ trợ

- [OpenAPI: Query logs](https://www.alibabacloud.com/help/en/openapi/query-logs) — OpenAPI usage statistics và ActionTrail; cập nhật 20/06/2026.
- [ActionTrail: What is ActionTrail?](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail) — control-plane event audit, 90-day management event window; cập nhật 15/06/2026.
- [Alibaba Cloud Credentials Java GitHub](https://github.com/aliyun/credentials-java) — source, credential types và Maven integration.
- [Maven Central: ECS SDK](https://central.sonatype.com/artifact/com.aliyun/ecs20140526) — version artifact lookup.
- [Maven Central: Credentials Java](https://central.sonatype.com/artifact/com.aliyun/credentials-java) — version artifact lookup.

### 22.4. Ghi nhớ khi mở rộng sang các dịch vụ khác

Khi học tiếp OSS/RDS/VPC/EventBridge trong module này, giữ nguyên **phương pháp** (identity provider → Config → verified endpoint → request RegionId/parameters → safe API call → error handling), nhưng **không tái sử dụng máy móc** hostname, model classes, HTTP data protocol hoặc permission actions của ECS.

**Kết luận:** Khởi tạo OpenAPI client Java trên Alibaba Cloud không dừng ở `new Client(...)`. Một triển khai đáng tin cậy phải dùng **SDK V2.0 đúng sản phẩm và phiên bản**, **Credentials Client có lifecycle an toàn**, **RAM quyền tối thiểu**, **endpoint được xác minh theo đúng region/network type**, và **request RegionId thống nhất với scope tài nguyên**. Trong Spring Boot, giữ clients dùng chung theo **service/region/identity/network**, không khởi tạo lại mỗi request, không mutate endpoint của shared client. Kết hợp HTTPS/TLS, timeout/retry bounded, DNS/VPC tests, RequestId/audit và negative tests để tránh lỗi sai vùng, lộ credentials hoặc xử lý OpenAPI sai thẩm quyền.
