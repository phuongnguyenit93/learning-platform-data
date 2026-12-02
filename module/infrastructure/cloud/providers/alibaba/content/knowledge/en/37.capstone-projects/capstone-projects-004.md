# Triển khai microservices trên ACK với Nacos và Sentinel

## 1. Tổng quan dự án và kết quả cần đạt

Đây là dự án thực hành tổng hợp (**capstone**) thuộc chương **Dự án thực hành tổng hợp** của module `CLOUD_PROVIDERS_ALIBABA`. Người học vận dụng kiến thức về Alibaba Cloud RAM, VPC, ECS, OSS, ApsaraDB RDS, container, CI/CD, quan sát và kiểm soát chi phí để triển khai một hệ thống **Java/Spring Boot microservices trên Container Service for Kubernetes (ACK)**. Hệ thống dùng **Nacos** làm nơi đăng ký/khám phá dịch vụ và quản lý cấu hình; **Sentinel** để bảo vệ lưu lượng bằng giới hạn QPS, cô lập và cơ chế ngắt mạch theo luật đã cấu hình.

Kết quả không chỉ là “pod Running”. Đồ án phải chứng minh rằng **service-to-service discovery hoạt động, cấu hình được quản lý an toàn, quá tải được xử lý có kiểm soát, rollback khả thi và ứng dụng quan sát được theo SLO**. Cả network path, quyền, dữ liệu và chi phí cần có bằng chứng.

### 1.1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Thiết kế microservices với ranh giới API, dependency, system of record và failure domain rõ ràng.
2. Chuẩn bị ACK cluster, node pool, VPC/vSwitch, Container Registry (ACR), ALB và MSE Nacos phù hợp.
3. Dùng Spring Cloud Alibaba để đăng ký hai service với Nacos và gọi qua service name, không hardcode IP của pod.
4. Tách configuration trên Nacos khỏi Kubernetes ConfigMap, Secret và cloud credentials; vận hành version/namespace/group/Data ID.
5. Bảo vệ endpoint bằng Sentinel flow rules và fallback/block handler có hành vi HTTP đúng; quản lý rule bền vững khi restart.
6. Triển khai image, Service, Deployment, Ingress, readiness/liveness/startup probes, HPA và resource requests trên ACK.
7. Phân biệt **Sentinel OSS/library** với **MSE Microservices Governance** để không triển khai hai cơ chế can thiệp xung đột.
8. Tích hợp RDS/OSS, IAM, quan sát ARMS/SLS/CloudMonitor, CI/CD hoặc GitOps theo mức độ đồ án.
9. Diễn tập sự cố Nacos không sẵn sàng, inventory chậm, canary lỗi, pod bị thay thế và quá tải; đánh giá tiêu chí nghiệm thu.
10. Lập bảng chi phí, rủi ro, tài liệu vận hành và kế hoạch dọn tài nguyên sau bài lab.

### 1.2. Kịch bản kinh doanh

Hệ thống `commerce-lab` có:

| Service | Nhiệm vụ | Điểm cuối ví dụ | Lưu trạng thái |
| --- | --- | --- | --- |
| `order-api` | Nhận yêu cầu xem báo giá/đặt hàng, gọi inventory | `GET /api/quotes/{sku}`, `POST /api/orders` | RDS MySQL ở pha mở rộng |
| `inventory-service` | Cung cấp số lượng hàng và khả năng bán | `GET /internal/inventory/{sku}` | Dữ liệu giả lập ở pha tối thiểu; RDS ở pha mở rộng |
| `gateway/ALB` | Nhận HTTPS từ client, routing, TLS và bảo vệ cơ bản | `https://api.example.invalid` | Không lưu business data |
| **MSE Nacos** | Service registry và configuration center | Endpoint riêng trong VPC | Managed configuration/service metadata |
| **Sentinel client** | Rate limiting, block handler và protection rules | Chạy trong mỗi JVM | In-memory rule hoặc Nacos dynamic source |

**Pha tối thiểu** dùng hai service Spring Boot và Nacos + Sentinel; dữ liệu inventory giả lập, endpoint báo giá chỉ đọc. **Pha nâng cao** thêm RDS, OSS, đặt hàng có idempotency key, HPA, monitoring, GitOps và test resilience. Không giả vờ một endpoint demo tạo báo giá đã hoàn thiện nghiệp vụ thanh toán hay quản lý tồn kho thực.

### 1.3. Tiêu chí thành công ban đầu

- Hai service có **ít nhất 2 pod Ready** trên ACK ở mức tải cơ bản.
- Nacos hiển thị `order-api` và `inventory-service` trong **đúng namespace/group**, có instance healthy.
- `order-api` gọi `inventory-service` bằng tên service qua Nacos/Spring Cloud LoadBalancer/Feign; thay pod inventory không buộc sửa địa chỉ.
- Cấu hình `order-api.properties` lấy từ Nacos và một giá trị phi nhạy cảm được cập nhật theo cách đã kiểm chứng.
- Rule Sentinel QPS làm request vượt ngưỡng nhận **429 hoặc response block phù hợp**, không phải lỗi 500 ngẫu nhiên; phải ghi nhận số request được giới hạn.
- Khi inventory chậm/lỗi, order áp timeout, giới hạn retry và trả kết quả có thể phân biệt thay vì báo thành công giả.
- Image có version/digest cố định, cấu hình và nguồn secret không lộ vào Git/image.
- Có dashboard hoặc số liệu p95, error rate, QPS và các sự kiện blocked/circuit-break.
- Có runbook rollback, kiểm thử lỗi và chi phí/cleanup được xác nhận.

Các số lượng pod, latency và QPS trong bài là **mục tiêu bài lab**, không phải quota hoặc SLA cố định của Alibaba Cloud.

## 2. Thiết kế kiến trúc trên Alibaba Cloud

```mermaid
flowchart LR
    U[Client / Browser] --> ALB[Public ALB + TLS / optional WAF]
    ALB --> OSVC[Kubernetes Service order-api]
    subgraph VPC[Alibaba Cloud VPC]
      subgraph ACK[ACK cluster / commerce namespace]
        OSVC --> O1[order-api pod A]
        OSVC --> O2[order-api pod B]
        O1 -->|Nacos discovery + Feign| I[Inventory pods]
        O2 -->|Nacos discovery + Feign| I
        O1 --> SENT[Sentinel rules in JVM]
        O2 --> SENT
      end
      NACOS[MSE Nacos - registry + config]
      DB[(RDS MySQL - optional)]
      OSS[(OSS private - optional)]
      O1 -. register / config .-> NACOS
      O2 -. register / config .-> NACOS
      I -. register / config .-> NACOS
      O1 --> DB
      O1 --> OSS
    end
    CI[CI test + image scan] --> ACR[ACR private repository]
    ACR --> ACK
    GIT[GitOps / manifests] --> ACK
    ACK --> OBS[ARMS / SLS / CloudMonitor]
```

**Phân biệt ba loại địa chỉ:**

1. **Client → ALB → Kubernetes Service:** public entrypoint dành cho API ngoài Internet.
2. **order-api → inventory-service:** service discovery qua Nacos, Spring Cloud LoadBalancer chọn một instance inventory. Kubernetes Service/cluster DNS cũng có thể là cách discovery độc lập, nhưng không đồng nghĩa Nacos đã hoạt động.
3. **ACK workloads → MSE Nacos:** kết nối riêng tới MSE instance endpoint từ mạng/VPC được phép để đăng ký, heartbeat và nhận cấu hình; phải tính cả cổng protocol Nacos client sử dụng.

Nacos lưu danh sách service instance, không phải API gateway, và **không vận chuyển request nghiệp vụ** giữa hai pod. Sentinel là thư viện/quy trình bảo vệ traffic trong ứng dụng; nó không thay thế ALB, ACK autoscaling, NetworkPolicy hoặc database connection budgets.

### 2.1. MSE Nacos managed hay tự chạy Nacos trên ACK?

| Lựa chọn | Ưu điểm | Rủi ro / công vận hành | Khuyến nghị |
| --- | --- | --- | --- |
| **MSE Nacos managed** | Alibaba Cloud quản lý vòng đời registry/config center; có tính năng bảo mật/giám sát theo edition | Phí instance, điều kiện region/edition và quyền truy cập | Ưu tiên cho capstone dùng cloud-native managed service |
| **Nacos self-hosted trên ACK** | Kiểm soát cấu hình/phiên bản, dùng khi không có MSE phù hợp | Cần quản lý storage, backup, HA, upgrade, auth, database và capacity | Chỉ chọn khi muốn thực hành sâu vận hành Nacos |
| **Kubernetes Service DNS đơn thuần** | Discovery nội cluster tích hợp sẵn | Không có Nacos Config và service governance model như đề bài | Dùng làm đối chứng, không thay mục tiêu Nacos |

Không đưa Nacos container chạy một pod với database H2 không có persistent volume lên production rồi coi là HA. Nếu tự host, cần thiết kế cluster tối thiểu theo khuyến nghị Nacos, persistent store, snapshot/backup, RBAC/network và upgrade plan.

### 2.2. Sentinel OSS và MSE Microservices Governance

| Hạng mục | Spring Cloud Alibaba + Sentinel OSS | MSE Microservices Governance |
| --- | --- | --- |
| Nơi xử lý | Sentinel library tích hợp trong JVM | Năng lực governance managed, có agent/integration riêng |
| Flow/rule | `@SentinelResource`, FlowRule, dynamic datasource | Console và policy governance theo sản phẩm/edition |
| Lưu rule | In-memory mặc định; có thể dùng Nacos datasource để persist | Quản lý policy theo control plane MSE |
| Ops | Tự kiểm soát client, dashboard/datasource | Tích hợp cloud, pricing/edition cụ thể |
| Tránh nhầm | Không mặc định OSS dashboard = policy store lâu dài | Không mặc định bật agent MSE trên app có Sentinel auto-config là tương thích |

**Quy tắc quan trọng:** tài liệu MSE cập nhật 2026 cảnh báo kết nối MSE governance có thể thất bại nếu ứng dụng dùng Sentinel OSS với `com.alibaba.cloud.sentinel.feign.SentinelFeignAutoConfiguration`. Đồ án chính sử dụng **Sentinel OSS** để học cơ chế flow/breaker; nếu chọn MSE governance ở pha nâng cao, cần review compatibility và **loại bỏ cấu hình can thiệp xung đột** theo tài liệu sản phẩm. Không bật song song hai cơ chế chỉ vì tính năng có tên tương tự.

## 3. Phiên bản và nguyên tắc tương thích

Spring Cloud Alibaba, Spring Cloud và Spring Boot **phải tương thích với nhau**. Ví dụ tài liệu Spring Cloud Alibaba 2025.x công bố:

| Spring Cloud Alibaba | Spring Cloud | Spring Boot | Nacos component | Sentinel component |
| --- | --- | --- | --- | --- |
| **2025.0.0.0** | 2025.0.0 | 3.5.0 | 3.0.3 | 1.8.9 |
| **2025.1.0.0** | 2025.1.0 | 4.0.0 | 3.1.1 | 1.8.9 |

Đây là **ma trận ví dụ công bố trong release notes**, không đảm bảo mọi minor patch hoặc MSE edition đều chấp nhận mọi combo. Bài thực hành chọn nhánh **Spring Boot 3.5.x / Spring Cloud 2025.0.x / Spring Cloud Alibaba 2025.0.x** để thống nhất ví dụ; khi chạy thật, pin bản vá phù hợp theo BOM, test compatibility và kiểm tra lịch hỗ trợ/security fixes.

### 3.1. Nacos Config có thay đổi quan trọng

Trong Spring Cloud Alibaba 2025.x, cấu hình Nacos dùng **`spring.config.import`**. Cách dùng `bootstrap.yml`/`bootstrap.properties` đã không còn được hỗ trợ ở nhánh **2025.1.x**, và nên tránh cả ở nhánh 2025.0.x. Ví dụ mới không dùng `bootstrap.yml`.

Ngoài ra, khi dùng namespace mặc định Public/namespace ID rỗng trong Spring Cloud Alibaba 2025.x, tài liệu yêu cầu chú ý Nacos Server 3.x. Để tránh nhầm scope, capstone nên tạo **namespace rõ ràng theo môi trường** và dùng **namespace ID** đúng, không đưa tên hiển thị vào trường ID.

### 3.2. Cảnh báo về tài liệu cũ

Một số hướng dẫn MSE cũ dùng Spring Boot 2.1.x, Spring Cloud Greenwich, Sentinel dashboard 1.x và Nacos client với properties khác. Chúng hữu ích để hiểu cơ chế nhưng **không dùng làm BOM mặc định cho ứng dụng mới**. Nếu đội dùng branch Spring Boot 4, phải đối chiếu version matrix và thay cả dependencies/configuration tương ứng.

## 4. Sơ đồ repository và phạm vi bàn giao

Một cấu trúc tham khảo, **không bắt buộc phải tạo đúng từng thư mục**:

```text
commerce-capstone/
  README.md
  docs/
    architecture.md
    network-and-iam.md
    data-contracts.md
    test-plan.md
    runbook.md
    cost-estimate.md
  services/
    order-api/
      pom.xml
      src/main/java/...
      src/main/resources/application.yml
      Dockerfile
    inventory-service/
      pom.xml
      src/main/java/...
      src/main/resources/application.yml
      Dockerfile
  infra/
    k8s/
      base/
        namespace.yaml
        order-deployment.yaml
        inventory-deployment.yaml
        services.yaml
      overlays/
        lab/
        prod/
    nacos/
      config-manifest.md
      sentinel-flow-rules.json
  ci/
    build-release.md
  test/
    api-contracts.md
    performance-scenarios.md
    failure-drills.md
```

**Không lưu credential thật** trong `infra/nacos`, Helm values, JSON rule files hoặc ví dụ curl. Nacos Data IDs và rules phi nhạy cảm có thể được version hóa; secret cần ở KMS/Secrets Manager hoặc nguồn quản lý credential được duyệt.

### 4.1. Deliverables bắt buộc

1. Sơ đồ kiến trúc và bảng network/identity.
2. Hai service có source code và các endpoint test.
3. ACR image tags/digests và bằng chứng scan/pull.
4. YAML manifests/Helm/Kustomize cho ACK và ingress đã được kiểm chứng.
5. MSE Nacos instance/namespace/group/Data IDs, ví dụ config không nhạy cảm.
6. Sentinel flow rule, cách persist/dynamic update và block response đã thử.
7. Bộ test chức năng, lỗi, tải, bảo mật và rollback kèm bằng chứng.
8. Dashboard/log/trace hoặc mô tả các queries quan sát được.
9. Bảng chi phí dự kiến và checklist cleanup.
10. Báo cáo nghiệm thu PASS/PARTIAL/FAIL và những rủi ro còn lại.

## 5. Chuẩn bị Alibaba Cloud trước khi deploy

### 5.1. Checklist account, region và mạng

- Dùng account/sub-account lab được cấp phép, **không dùng root AccessKey** cho CI hay ứng dụng.
- Chọn một **region nhất quán** cho ACK và MSE Nacos theo điều kiện sản phẩm; nếu RDS/OSS/ACR cũng cùng region sẽ đơn giản hóa network và phí.
- Tạo VPC, hai hoặc nhiều vSwitch/AZ tùy mục tiêu HA, security groups và node pool có đủ IP/capacity.
- Xác định pod CNI (ví dụ Terway hoặc Flannel), CSI storage, ingress controller và public/private endpoint cho registry.
- Định nghĩa inbound: chỉ public ALB (HTTPS) cho client; internal services không public.
- Định nghĩa outbound: ACK pod cần Nacos, ACR, RDS/OSS và API khác qua đường private khi hỗ trợ; dùng NAT/EIP có kiểm soát nếu cần Internet.
- Bật log/audit tối thiểu: ACK events, application logs, ARMS/SLS/CloudMonitor, ActionTrail cho thay đổi hạ tầng theo hỗ trợ.

### 5.2. Nacos port và khả năng kết nối

Với Nacos 2.x/3.x, khách hàng thường cấu hình endpoint ở port **8848**, nhưng client gRPC có thể dùng **9848** theo quy tắc của Nacos. Theo tài liệu xử lý lỗi MSE, cấu hình client vẫn dùng `host:8848` và client tính gRPC port; khi `Client not connected,current status:STARTING`, kiểm tra **cả 8848 và 9848** cùng VPC/whitelist/SG. **Không đổi bừa client port thành 9848** thay cho 8848.

Sơ đồ kết nối:

```text
ACK Pod (same allowed VPC/network)
  |
  +--> MSE Nacos endpoint:8848   (configured server address)
  +--> MSE Nacos endpoint:9848   (client gRPC as required)
  |
  +--> inventory pod IP/service endpoints
  +--> RDS private endpoint / OSS internal endpoint (extension)
```

Nếu pod dùng NetworkPolicy default-deny, phải có rule egress phù hợp cho DNS, Nacos và các service đích; kiểm tra driver/CNI có thực thi NetworkPolicy như thiết kế. Không mở toàn bộ `0.0.0.0/0` chỉ để tránh troubleshooting.

### 5.3. Tạo MSE Nacos instance

1. Mở MSE console trong đúng region và tạo Nacos instance có **version/edition hỗ trợ client đã chọn**.
2. Chọn VPC/vSwitch và endpoint **private** phù hợp với ACK.
3. Tạo namespace, ví dụ tên hiển thị `commerce-lab`; lưu lại **namespace ID** thực tế.
4. Cân nhắc group `COMMERCE` cho hai service và nhóm config; group không phải lớp security isolation thay cho IAM.
5. Cấu hình authentication/permissions theo edition: RAM-based client authentication, whitelist và role credentials khi được hỗ trợ. Không dựa vào account/password mặc định hoặc endpoint public mở rộng.
6. Ghi lại Nacos endpoint, namespace ID, service names, config Data IDs và owner trong deployment manifest/config inventory **không có secret**.
7. Kiểm tra phiên bản Nacos client, khả năng kết nối qua gRPC và metric/alert cho MSE.

**Chú ý:** tài liệu MSE năm 2026 cho biết khi bật RAM authentication ở MSE Nacos, cơ chế user/password built-in có thể **không cùng hoạt động**; cần cấu hình client dùng credential method được hỗ trợ (có thể cần `nacos-client-mse-extension` và version client phù hợp). Đừng điền `nacos/nacos` hoặc ép cấu hình `username/password` trong production khi đang bật RAM auth.

## 6. Thiết kế Spring Boot và các hợp đồng service

### 6.1. API demo và ranh giới nghiệp vụ

| API | Service | Ý nghĩa | Có thể bị Sentinel chặn? |
| --- | --- | --- | --- |
| `GET /internal/inventory/{sku}` | inventory | Đọc tồn kho giả lập | Có |
| `GET /api/quotes/{sku}` | order | Gọi inventory qua discovery/Feign | Có |
| `POST /api/orders` | order (mở rộng) | Tạo đơn hàng có idempotency key | Có admission control; không “fallback thành công” |
| `GET /actuator/health/readiness` | Mỗi service | Kubernetes readiness probe | Không nên chặn bừa bằng user QPS rule |
| `GET /actuator/health/liveness` | Mỗi service | Kubernetes liveness probe | Không nên phụ thuộc Nacos/RDS bị chập chờn |

**Không có giao dịch phân tán thật** trong pha tối thiểu: inventory trả dữ liệu cố định, endpoint quote là đọc. Nếu triển khai `POST /api/orders`, phải có transaction và idempotency, không mô phỏng “đặt hàng thành công” khi đã thiếu inventory hoặc payment.

### 6.2. Maven BOM tương thích

Ví dụ định hướng cho mỗi microservice dùng Spring Boot 3.5.0, Spring Cloud 2025.0.0 và Spring Cloud Alibaba 2025.0.0.0. Khóa phiên bản ở dependency management, tránh mix nhiều versions:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.commerce</groupId>
  <artifactId>order-api</artifactId>
  <version>1.0.0</version>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>
  <properties>
    <java.version>21</java.version>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-dependencies</artifactId>
        <version>2025.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
      <dependency>
        <groupId>com.alibaba.cloud</groupId>
        <artifactId>spring-cloud-alibaba-dependencies</artifactId>
        <version>2025.0.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-openfeign</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

`inventory-service` không cần OpenFeign nếu không gọi service khác; cần chỉnh artifactId, dependencies và tên ứng dụng. Nếu bật **MSE Nacos client authentication**, có thể phải thêm extension và cấu hình credential provider theo phiên bản MSE; phần này không thể giả định chỉ bằng dependency ở trên. Đây là **khung Maven minh họa**, phải kiểm tra artifact availability/BOM và build trên đúng môi trường được phép trước khi công bố là build PASS.

### 6.3. Inventory service giả lập

```java
package com.example.commerce.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}

record InventoryView(String sku, int available, boolean purchasable) {}

@RestController
@RequestMapping("/internal/inventory")
class InventoryController {
    @GetMapping("/{sku}")
    public InventoryView get(@PathVariable String sku) {
        // Bài lab: không phải tồn kho thực hoặc reservation transaction.
        return new InventoryView(sku, 100, true);
    }
}
```

Service inventory sẽ được Spring Cloud Alibaba đăng ký vào Nacos bằng `spring.application.name: inventory-service` và cấu hình discovery. Không mở endpoint `/internal/*` ra public ALB; chỉ expose `order-api`, bảo vệ internal Service bằng NetworkPolicy/mTLS hoặc mesh khi yêu cầu.

### 6.4. Order service gọi inventory qua Nacos

```java
package com.example.commerce.order;

import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@EnableFeignClients
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}

record InventoryView(String sku, int available, boolean purchasable) {}
record QuoteView(String sku, String outcome, int available) {}

@FeignClient(name = "inventory-service", path = "/internal/inventory")
interface InventoryClient {
    @GetMapping("/{sku}")
    InventoryView getInventory(@PathVariable("sku") String sku);
}

@RestController
@RequestMapping("/api/quotes")
class QuoteController {
    private final InventoryClient inventory;

    QuoteController(InventoryClient inventory) {
        this.inventory = inventory;
    }

    @GetMapping("/{sku}")
    @SentinelResource(value = "quoteSku", blockHandler = "blockedQuote")
    public ResponseEntity<QuoteView> quote(@PathVariable String sku) {
        InventoryView i = inventory.getInventory(sku);
        return ResponseEntity.ok(
            new QuoteView(sku, i.purchasable() ? "AVAILABLE" : "UNAVAILABLE",
                          i.available()));
    }

    // Sentinel blockHandler có cùng tham số + BlockException ở cuối.
    public ResponseEntity<QuoteView> blockedQuote(String sku, BlockException ex) {
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS)
            .body(new QuoteView(sku, "RATE_LIMITED", 0));
    }
}
```

Trong thiết kế thực, `@SentinelResource` cần được xử lý qua interceptor/aspect do starter mang lại, các rule phải được nạp và phải có test khẳng định handler được gọi. Nếu inventory trả lỗi 500 hoặc timeout, **blockHandler không phải generic fallback cho mọi exception**; tách xử lý lỗi upstream thành exception mapping (ví dụ HTTP 503) hoặc dùng `fallback` riêng theo signature được Sentinel hỗ trợ. Không biến lỗi inventory thành `AVAILABLE` để “bảo đảm thành công”.

### 6.5. Feign, timeout và retry budget

Service discovery chọn instance nhưng không tự bảo đảm dependency sẵn sàng:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 1000
            readTimeout: 2000
```

Đơn vị trong ví dụ là millisecond theo cấu hình Feign. Cần kiểm tra version Spring Cloud OpenFeign, retryer và HTTP client thực tế. Không dựa vào retry mặc định như một chính sách phục hồi; định nghĩa deadline tổng và retry budget, nhất là với POST/side effects. Khi inventory chậm, có thể trả `503 Service Unavailable` hoặc response degrade riêng **không giả làm báo giá hợp lệ**.

## 7. Nacos Service Discovery: namespace, group và instance health

### 7.1. Cấu hình cơ bản trên hai service

File `application.yml` của `order-api` (ví dụ dùng MSE endpoint nằm trong VPC):

```yaml
server:
  port: 8080

spring:
  application:
    name: order-api
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: COMMERCE
      config:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: COMMERCE
  config:
    import:
      - "nacos:order-api.properties?group=COMMERCE&refreshEnabled=true"

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
```

Trên `inventory-service`, thay `spring.application.name` thành `inventory-service`, Data ID thành `inventory-service.properties` và giữ group/namespace phù hợp để hai service tìm được nhau. Tạo **hai Data ID trên MSE Nacos trước khi deploy** vì `nacos:...` (không có `optional:`) yêu cầu cấu hình tồn tại/đọc được; đây là lựa chọn **fail-fast** cho môi trường capstone. Nếu dùng `optional:nacos:...`, hãy ghi rõ rủi ro app chạy với default khi config center không thể kết nối.

**MSE Nacos authenticated instance:** ví dụ YAML trên chỉ mô tả endpoint, namespace và Data ID. Cần **bổ sung phương án xác thực client được hỗ trợ** (RAM credential provider/extension, RRSA hoặc cách được MSE hướng dẫn) trước khi kết nối instance đã bật access authentication; không nhúng password/AK vào Git.

### 7.2. Tạo cấu hình Nacos

Trong MSE Nacos console, tạo:

| Nacos namespace | Group | Data ID | Nội dung phi nhạy cảm |
| --- | --- | --- | --- |
| `commerce-lab` (dùng namespace ID) | `COMMERCE` | `order-api.properties` | Feature flags, timeout, quy tắc lab |
| `commerce-lab` | `COMMERCE` | `inventory-service.properties` | Demo stock visibility |

Ví dụ `order-api.properties`:

```properties
app.quote.display-currency=USD
app.quote.feature-enabled=true
app.quote.public-message=Inventory quotation service ready
```

Ví dụ `inventory-service.properties`:

```properties
app.inventory.demo-stock=100
app.inventory.allow-backorders=false
```

Các key này **không tự thay đổi hành vi code** trừ khi ứng dụng đọc chúng qua `@ConfigurationProperties` hoặc bean được cấu hình tương ứng. Để chứng minh refresh, viết một endpoint trả về giá trị **không nhạy cảm** của `app.quote.public-message`; kiểm tra reload theo `refreshEnabled=true` và cấu hình refresh của bean/version. Không để Data ID trở thành nơi lưu DB password, AccessKey hoặc payment token ở dạng plaintext.

### 7.3. Namespace không phải Kubernetes namespace

| Khái niệm | Phạm vi |
| --- | --- |
| Kubernetes namespace `commerce` | Phân nhóm workload, RBAC, quota và policy trong ACK |
| Nacos namespace ID `<uuid>` | Tách registry/config theo môi trường/tenant logic trong Nacos |
| Nacos group `COMMERCE` | Nhóm service/Data ID trong Nacos |
| Nacos Data ID `order-api.properties` | Một tài liệu cấu hình cụ thể |
| Service name `inventory-service` | Tên logic để discovery/Feign gọi |
| Cluster name của Nacos | Metadata/cluster grouping theo khả năng framework, không phải Kubernetes cluster ID |

Nacos namespace/group giúp tránh trộn config production với staging nhưng **không thay RAM auth, Kubernetes RBAC hoặc network policy**. Phải quản lý quyền theo từng lớp.

### 7.4. Kiểm thử registration/discovery đúng nghĩa

1. Triển khai inventory service, chờ các pod Ready.
2. Trong MSE console chọn đúng namespace/group, kiểm tra service `inventory-service` có instances và trạng thái healthy.
3. Deploy order-api, xác nhận `order-api` tự đăng ký.
4. Gọi `GET /api/quotes/sku-001` qua ALB hoặc port-forward lab, nhận `AVAILABLE` và số lượng phù hợp.
5. Scale inventory từ 1 lên 2 replicas, quan sát Nacos đăng ký thêm một instance.
6. Xóa một pod inventory **trong lab**; xác minh order vẫn dùng instance khỏe còn lại và không hardcode IP cũ.
7. Kiểm tra client error/timeouts khi toàn bộ inventory không sẵn sàng; không báo quote thành công giả.

**Cần phân biệt:** Kubernetes pod Ready và Nacos instance healthy là **hai quan sát không hoàn toàn đồng thời**. Khi pod terminate, Nacos heartbeat/instance removal có độ trễ; thiết kế graceful shutdown, deregistration và client timeout để giảm lỗi trong khoảng chuyển tiếp.

### 7.5. HealthIndicator Nacos và liveness

Trong Spring Cloud Alibaba 2025.x, Nacos Config/Discovery HealthIndicator được **tắt mặc định**; có thể bật để quan sát kết nối Nacos khi cần. **Không đưa health tổng thể bao gồm Nacos vào Kubernetes liveness probe** một cách máy móc: khi Nacos lỗi tạm thời, hàng loạt pod vẫn phục vụ được từ cache/registry hiện có có thể bị restart đồng loạt.

Nên dùng:

- `/actuator/health/liveness`: process có cần restart không.
- `/actuator/health/readiness`: service có thực sự sẵn sàng nhận traffic theo hợp đồng.
- Monitoring riêng cho kết nối Nacos, config fetch errors và registry heartbeat.

Việc cho readiness phụ thuộc Nacos ở mức nào tùy use case: nếu registry lỗi nhưng app vẫn có danh sách instances đã cache và phục vụ được, đánh NotReady mọi pod có thể gây outage nặng hơn. Phải thử failure scenario thay vì tự động đưa mọi external dependency vào liveness.

## 8. Sentinel: FlowRule, blockHandler và giới hạn đúng lớp

### 8.1. Sentinel giải quyết vấn đề nào?

Khi `inventory-service` chỉ chịu được 100 QPS/pod nhưng `order-api` nhận 500 QPS, tăng load vô hạn có thể làm cả dependency và database nghẽn. Sentinel cung cấp:

- **Flow control:** giới hạn QPS hoặc concurrent threads theo resource.
- **Circuit breaking/degrade:** giảm gọi downstream khi số lỗi hoặc slow-call ratio vượt ngưỡng, theo rule cụ thể.
- **System/adaptive protection:** bảo vệ khi node hoặc tài nguyên bị quá tải, theo khả năng client.
- **Hot-parameter protection:** bảo vệ các tham số “hot” có lưu lượng bất thường nếu được cấu hình.
- **Authority rules:** điều kiện phân biệt origin theo cơ chế Sentinel, **không thay authentication/authorization của ứng dụng**.

Sentinel không tự sinh quy tắc đúng cho business. Phải đo năng lực và chọn resource/threshold theo load test.

### 8.2. Nạp FlowRule trong bài lab

Ví dụ **không dùng trong production như nguồn rule bền vững**:

```java
package com.example.commerce.order;

import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.List;

@Configuration
class LabSentinelRules {
    @Bean
    ApplicationRunner loadFlowRule() {
        return args -> {
            FlowRule rule = new FlowRule("quoteSku");
            rule.setGrade(RuleConstant.FLOW_GRADE_QPS);
            rule.setCount(5);
            rule.setLimitApp("default");
            FlowRuleManager.loadRules(List.of(rule));
        };
    }
}
```

Rule trên giới hạn **5 QPS theo resource trên từng Sentinel client instance**, không phải “5 QPS toàn bộ ACK cluster”. Với 3 pod và traffic phân phối đồng đều, tổng request thành công có thể gần 15 QPS, nhưng không bảo đảm đúng 15 vì kết nối/instance selection và thời điểm đo. Nếu cần **global tenant quota**, thiết kế gateway/distributed token bucket hoặc cơ chế cluster flow control được hỗ trợ và kiểm thử riêng.

Để test:

1. Chạy một pod order-api có handler `quoteSku`.
2. Gửi hơn 5 request/giây tới endpoint, với tải hợp lệ và inventory healthy.
3. Kiểm tra response `429 RATE_LIMITED`, không phải 500 hoặc status 200 giả.
4. Tăng order-api replicas và đo phân bố request theo pod/response để thấy **per-instance** behavior.
5. Hạ tải và xác minh request thông thường trở lại thành công.

Nếu bài thử không block được request, kiểm tra annotation interception, rule resource name, AOP proxy, loại request và version starter, trước khi tăng số request lên vô hạn.

### 8.3. Giới hạn QPS khác circuit breaking

| Cơ chế | Trigger | Hành vi thường thiết kế | Không nên kỳ vọng |
| --- | --- | --- | --- |
| QPS flow rule | Lưu lượng vượt ngưỡng | Trả 429 hoặc block handler | Tự scale pod hoặc tăng RDS capacity |
| Concurrency isolation | Quá nhiều request đồng thời | Từ chối/hạn chế request mới | Bảo đảm database transaction consistency |
| Circuit breaker | Slow-call/error ratio vượt rule, đủ sample | Tạm từ chối gọi dependency, thử phục hồi sau window | Tự sửa inventory đang hỏng |
| Timeout | Dependency chậm vượt deadline | Trả lỗi/ghi nhận timeout | Thay cho circuit breaker |
| Retry budget | Lỗi tạm nhưng còn khả năng phục hồi | Backoff+jitter với giới hạn | Retry vô hạn khi DB đã quá tải |

**429** thường phù hợp với application rate limiting, có thể kèm `Retry-After` theo policy. Với downstream không sẵn sàng, **503** hoặc response degraded rõ nghĩa thường hợp lý hơn. Không “fallback” thành `order confirmed` khi chưa có commit/side effect thật.

### 8.4. Quy tắc Sentinel trong production phải bền vững

Rules nạp bằng `FlowRuleManager.loadRules(...)` chỉ tồn tại trong process. Sentinel Dashboard OSS theo mặc định cũng quản lý rules in-memory; khi process restart hoặc dashboard không lưu ra ngoài, rule có thể mất.

Sentinel hỗ trợ **dynamic DataSource** với Nacos. Kiến trúc:

```mermaid
flowchart LR
    ADMIN[Review + approved rule change] --> CONF[Nacos Data ID: order-api-flow.json]
    CONF --> DS[Sentinel Nacos DataSource trong từng order pod]
    DS --> RM[FlowRuleManager]
    RM --> API[quoteSku Resource]
    API --> METRIC[Blocked/success metrics]
    METRIC --> OPS[Dashboards / alerts]
```

Ví dụ JSON FlowRule lưu trong Nacos, với resource phải khớp `@SentinelResource`:

```json
[
  {
    "resource": "quoteSku",
    "limitApp": "default",
    "grade": 1,
    "count": 5,
    "strategy": 0,
    "controlBehavior": 0
  }
]
```

Đây là mẫu rule Sentinel **flow** theo mô hình cấu hình phổ biến, cần xác minh với Sentinel version hiện dùng. Cách wiring Nacos data source trong Spring Cloud Alibaba phụ thuộc starter/version/khả năng auth MSE; ví dụ dạng cấu hình:

```yaml
spring:
  cloud:
    sentinel:
      datasource:
        flow:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR}
            namespace: ${NACOS_NAMESPACE_ID}
            group-id: COMMERCE
            data-id: order-api-flow.json
            data-type: json
            rule-type: flow
```

**Lưu ý:** đây là cấu hình tham khảo dành cho cơ chế Sentinel Nacos datasource của Spring Cloud Alibaba. Khi **MSE Nacos bật RAM auth**, datasource cũng phải được cung cấp credential provider/extension được hỗ trợ; không giả định chỉ các key trên đủ để đăng nhập. Không dùng đồng thời init rule bằng Java và dynamic datasource cho cùng resource như **hai nguồn sự thật** trong production. Hãy test thay đổi Data ID được client nhận đúng, và rule tồn tại sau restart pod.

### 8.5. Circuit breaker với downstream inventory

Để kiểm thử ngắt mạch:

1. Đặt timeout cho request tới inventory và ghi metric lỗi/slow-call.
2. Bảo vệ lời gọi inventory bằng Sentinel resource ổn định (ví dụ `inventoryLookup`) hoặc integration Feign phù hợp phiên bản.
3. Tạo DegradeRule dựa trên **slow-call ratio hoặc exception ratio**, window đủ sample, min request count và time window phù hợp.
4. Giả lập inventory delay/failure trên lab, không trên production.
5. Xác nhận breaker mở và giảm request tới inventory; trả response thể hiện **INVENTORY_UNAVAILABLE**, không báo đơn hàng thành công.
6. Chờ hồi phục và quan sát đóng breaker khi dependency khỏe.

Không dùng flow rule QPS như bằng chứng đã kiểm thử circuit breaking. Trong đồ án, phải thể hiện **cả trường hợp QPS vượt ngưỡng và trường hợp lỗi/slow dependency** nếu chấm điểm cao.

## 9. Đóng gói image và đưa lên Alibaba Cloud ACR

### 9.1. Dockerfile mẫu cho từng microservice

```dockerfile
# Dockerfile của order-api; sửa đường dẫn artifact theo module thực tế.
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -B -q -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN groupadd --system app && useradd --system --uid 10001 --gid app app
COPY --from=build /workspace/target/*.jar /app/app.jar
RUN chown -R app:app /app
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70", "-jar", "/app/app.jar"]
```

**Điều kiện:** build pipeline phải chạy test trước; `-DskipTests` ở Dockerfile nhằm không chạy trùng bước đã được kiểm soát trong pipeline, không phải bỏ test. Nếu `target` có nhiều `.jar` hoặc app có yêu cầu filesystem riêng, phải chỉnh `COPY` và quyền. Dùng base image được quét lỗ hổng, pin digest khi cần supply-chain provenance; không chèn access credentials vào image.

### 9.2. Quy trình publish image

```bash
# Placeholder: thay registry bằng ACR endpoint thật.
docker build -t order-api:1.0.0 ./services/order-api
docker tag order-api:1.0.0 \
  registry.example.invalid/commerce/order-api:1.0.0
docker push registry.example.invalid/commerce/order-api:1.0.0

docker build -t inventory-service:1.0.0 ./services/inventory-service
docker tag inventory-service:1.0.0 \
  registry.example.invalid/commerce/inventory-service:1.0.0
docker push registry.example.invalid/commerce/inventory-service:1.0.0
```

Đây là **lệnh minh họa**, không phải đã thực thi. Đăng nhập ACR theo credential helper/CI role được tổ chức phê duyệt; không đưa password vào command history. Ghi image digest được registry trả về và dùng tag bất biến/digest trong manifest. Lệnh `docker build` với Dockerfile multi-stage phải chạy trong folder có `pom.xml` và `src` tương ứng.

## 10. Kubernetes resources trên ACK

### 10.1. Namespace và ServiceAccount

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce
  labels:
    app.kubernetes.io/part-of: commerce-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: commerce
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: inventory-service
  namespace: commerce
```

Nếu registry ACR private yêu cầu `imagePullSecrets`, tạo secret bằng quy trình credential an toàn hoặc dùng password-free helper theo hỗ trợ cluster/ACR edition. ServiceAccount phía trên chưa tự cấp quyền MSE Nacos hoặc OSS; cần cấu hình RAM/RRSA/credential provider đúng mô hình xác thực của từng dịch vụ.

### 10.2. ConfigMap chứa endpoint và namespace không nhạy cảm

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: commerce-discovery
  namespace: commerce
data:
  NACOS_SERVER_ADDR: "mse-nacos.example.invalid:8848"
  NACOS_NAMESPACE_ID: "REPLACE_WITH_REAL_NAMESPACE_ID"
```

Không phải mọi tên namespace trong console là namespace ID. Nếu dùng Nacos instance có client authentication, credential không đặt trong ConfigMap. Từ ứng dụng, endpoint được đọc qua placeholders `${NACOS_SERVER_ADDR}` và `${NACOS_NAMESPACE_ID}` đã khai báo ở `application.yml`.

### 10.3. Deployment inventory-service

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-service
  namespace: commerce
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: inventory-service
  template:
    metadata:
      labels:
        app: inventory-service
        version: v1
    spec:
      serviceAccountName: inventory-service
      terminationGracePeriodSeconds: 45
      containers:
        - name: inventory-service
          image: registry.example.invalid/commerce/inventory-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: commerce-discovery
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-service
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app: inventory-service
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

### 10.4. Deployment order-api

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: commerce
spec:
  replicas: 2
  revisionHistoryLimit: 5
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
        version: v1
    spec:
      serviceAccountName: order-api
      terminationGracePeriodSeconds: 45
      containers:
        - name: order-api
          image: registry.example.invalid/commerce/order-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: commerce-discovery
          resources:
            requests:
              cpu: 400m
              memory: 512Mi
            limits:
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: order-api
  namespace: commerce
spec:
  type: ClusterIP
  selector:
    app: order-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

**Các placeholder `registry.example.invalid` và `mse-nacos.example.invalid` không hoạt động thực tế.** Thay bằng ACR endpoint, MSE Nacos endpoint, image digest, namespace ID và credential/identity policy thật **trước khi deploy**. Cấu hình tài nguyên là baseline lab, không có nghĩa đủ cho production. HPA/cluster autoscaling phải đảm bảo node còn chỗ cho rolling update.

### 10.5. Pods khác Kubernetes Services và Nacos instances

Kubernetes Service `inventory-service` dùng label selector và ClusterIP; Nacos đăng ký danh sách instances (thường là pod IP + port do client công bố). Hai cơ chế **có thể cùng tồn tại** nhưng không tự đồng bộ hoàn toàn như một đối tượng. Nếu mục tiêu kiểm tra Nacos discovery, cần chứng minh Feign lấy instance qua Nacos — không được đổi URL Feign thành `http://inventory-service.commerce.svc.cluster.local` rồi tuyên bố Nacos hoạt động.

Hãy xác minh pod IP/port đăng ký trong Nacos **có thể được order-api pod truy cập**, NetworkPolicy cho phép và instance không stale khi thay pod.

## 11. ALB Ingress, TLS và đường truy cập an toàn

ACK hỗ trợ ALB Ingress khi đã cài/cấu hình **ALB Ingress Controller**, `AlbConfig` và `IngressClass` tương ứng. Manifest tối giản:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: order-api
  namespace: commerce
spec:
  ingressClassName: alb
  rules:
    - host: api.example.invalid
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: order-api
                port:
                  number: 80
```

Ingress này **chưa bật HTTPS** và không đủ để tạo public entrypoint nếu chưa có ALB, listener, certificate, DNS và các add-ons. Production cần TLS đúng hostname, WAF/auth khi phù hợp, chỉ công bố endpoint cần thiết và kiểm tra cấu hình controller theo phiên bản ACK/CNI. Với một số cấu hình Flannel/Terway, cách backend Service/NodePort được ALB Ingress hỗ trợ khác nhau; kiểm tra tài liệu của cluster thật trước khi sử dụng ví dụ `ClusterIP`.

Không expose `inventory-service` hoặc port Nacos/Client debug ra Internet. MSE Nacos nên dùng private connectivity và auth; Sentinel dashboard thử nghiệm không được trở thành Internet-facing admin interface.

## 12. Security boundaries: RAM, Kubernetes RBAC, Nacos và Sentinel

### 12.1. Bảng least privilege

| Danh tính | Quyền cần | Không cấp |
| --- | --- | --- |
| CI builder | Build/scan/push ACR repository đã chọn | Cluster-admin ACK, RAM AdministratorAccess |
| GitOps deployer | Cập nhật Deployment/Service/Ingress ở `commerce` | Xem mọi Secret trong cluster |
| order-api Pod | Read Nacos Config, register/discover; OSS/RDS theo nhu cầu | Thay đổi Nacos namespace/rules toàn hệ thống |
| inventory Pod | Register/read Config và dữ liệu inventory nếu có | Xem orders DB hoặc bucket hóa đơn không cần thiết |
| Ops/Reviewer | Đọc logs/metrics và duyệt thay đổi rule | AccessKey dài hạn hardcode |
| Sentinel rule manager | Publish Data ID cụ thể hoặc rule thông qua MSE governance | Quyền thay policy bảo mật tài khoản |

### 12.2. Bốn ranh giới độc lập

1. **RAM:** quyền gọi OpenAPI quản lý tài nguyên Alibaba Cloud và các dịch vụ tương ứng.
2. **Kubernetes RBAC:** quyền thao tác resources trong ACK cluster/namespace.
3. **MSE Nacos client authentication/authorization:** quyền read/write config và đăng ký/discovery theo instance/namespace/group.
4. **Ứng dụng/Sentinel:** authentication/tenant authorization và giới hạn lưu lượng nghiệp vụ.

Sentinel AuthorityRule hoặc flow rule không thay Spring Security, JWT issuer verification hoặc tenant-scoped queries. Một URL nội bộ không được bảo vệ chỉ bằng việc tên chứa `/internal`.

### 12.3. Secrets và cấu hình động

- ConfigMap chỉ chứa endpoint/namespace ID phi nhạy cảm, không chứa RAM AK/DB password.
- Nacos không mặc định là secret vault; dùng KMS/Secrets Manager/credential providers được hỗ trợ.
- RRSA (RAM Roles for Service Accounts) là một hướng cấp credential pod-level cho cloud APIs, nhưng **không tự động giải quyết MSE Nacos client auth** nếu client extension/SDK không hỗ trợ lấy đúng credentials. Kiểm tra đường provider thực tế.
- Tách lab/staging/prod bằng namespaces, RAM scopes và resource owners, không dựa một mình vào Nacos group.
- Khi đổi Nacos config runtime, có review/audit và rollback; không đổi JVM heap, pool size hay endpoint RDS trong giờ cao điểm không kiểm soát.

## 13. CI/CD, GitOps và quản lý thay đổi

```mermaid
flowchart LR
    C[Code commit] --> TEST[Unit/contract/integration tests]
    TEST --> BUILD[Build + scan OCI image]
    BUILD --> ACR[ACR immutable tag/digest]
    ACR --> PR[PR update K8s image reference]
    PR --> REVIEW[Review + policy gates]
    REVIEW --> GITOPS[Argo CD/Flux or approved CD]
    GITOPS --> ACK[ACK rolling update]
    ACK --> METRICS[ARMS/SLS/CloudMonitor]
    METRICS --> GATE[SLO verify / revert Git]
```

**Đề xuất pipeline:**

1. Merge code sau unit test/contract test/secret scanning.
2. Build một image bất biến với commit SHA hoặc digest; push ACR private.
3. Quét vulnerability/SBOM theo chính sách.
4. Tạo PR thay image digest trong overlay của môi trường đích.
5. Validate YAML/schema/policy, review và promote sang staging rồi production.
6. Quan sát Nacos registration, request health, Sentinel blocks, p95/5xx và RDS/OSS dependencies.
7. Revert manifest/image trong Git nếu rollout lỗi; xác minh GitOps không tự sync lại bản lỗi.

Rules Sentinel trong Nacos và manifests Kubernetes đều là **cấu hình vận hành quan trọng**, nhưng không nên có hai hệ thống liên tục ghi mâu thuẫn lên cùng Data ID hoặc ingress. Chọn một **nguồn sự thật**, ví dụ PR → approved config publisher → Nacos; điều khiển quyền ghi riêng cho lab/prod.

### 13.1. Nacos config change không thay thế release process

Dynamic update có thể giảm nhu cầu build lại image nhưng làm thay hành vi production mà không qua deploy. Vì vậy cần:

- Version history cho Data ID và người phê duyệt.
- Validation syntax/schema của config và rule.
- Kiểm tra thay đổi có hiệu lực theo từng pod; tránh tưởng tất cả nhận cùng lúc.
- Rollback về phiên bản config trước; kiểm tra state thực sau rollback.
- Những cấu hình cần restart phải được thực hiện dưới rolling update thay vì kỳ vọng mọi bean hot-reload được.

## 14. Tích hợp RDS và OSS ở pha nâng cao

### 14.1. RDS: giữ một nguồn ghi và quản lý pool

Ở pha mở rộng, `order-api` tạo record `orders` trong RDS MySQL qua JDBC/JPA. Thiết kế:

- RDS private endpoint cùng region/VPC hoặc đường private đã kiểm tra, security whitelist đúng.
- DB schema có unique/idempotency key để client retry không tạo hai đơn hàng.
- Migration schema kiểu expand → migrate → contract để v1/v2 cùng tồn tại khi rolling.
- HikariCP max pool và số replica nằm trong budget connection của RDS.
- Transaction boundary rõ; không gọi payment thật trong transaction dài mà không có saga/outbox plan.

Ví dụ ngân sách kết nối:

```text
2 order-api pods × 8 DB connections/pod = 16 connections
8 order-api pods × 8 DB connections/pod = 64 connections
```

Đây là **số kết nối tối đa về mặt cấu hình**, không phải cam kết RDS có thể phục vụ toàn bộ truy vấn tương ứng. HPA có thể scale application nhưng làm database nghẽn; phải đo p95 SQL, lock, CPU/IOPS và max connections.

### 14.2. OSS: file hóa đơn private

- Bucket private trong region phù hợp, truy cập từ pod qua internal endpoint khi hỗ trợ.
- RAM role cấp `oss:PutObject`/`oss:GetObject` đúng prefix, không `oss:*` toàn account.
- Backend xác thực user/tenant trước khi cấp presigned download; không chia URL vào logs.
- Không đưa ảnh/hóa đơn vào writable filesystem của pod như dữ liệu bền vững.
- Ghi object key và business ID vào RDS, đối soát khi restore.

### 14.3. “Đặt hàng thành công” phải có hợp đồng nghiệp vụ

Trong đồ án tối thiểu, `GET /api/quotes/{sku}` là endpoint kiểm chứng discovery/Sentinel. Muốn thêm `POST /api/orders`, cần làm rõ stock reservation, payment, eventual consistency, timeout, retry, audit và outbox; không dùng fallback trả `ORDER_CREATED` nếu inventory hoặc database không thực hiện đúng side effect.

## 15. Autoscaling và capacity headroom

### 15.1. HPA mẫu cho order-api

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

HPA CPU target `65%` là tỷ lệ dùng so với `resources.requests.cpu` của pod, **không phải 65% node CPU**. HPA tăng desired replicas nhưng có thể không tạo đủ pod nếu thiếu node/vSwitch IP/quota; cần node auto scaling/instant scaling phù hợp và headroom. Không mặc định tăng pod cải thiện throughput nếu inventory/RDS là nút cổ chai.

### 15.2. Sentinel QPS theo pod và cluster scaling

Rule `quoteSku = 5 QPS` trên mỗi pod:

| order-api Ready pods | Tải thành công danh nghĩa khi đều tải | Điều cần đo |
| ---: | ---: | --- |
| 1 | khoảng 5 QPS | Thực tế có thể dao động theo window |
| 2 | khoảng 10 QPS | ALB phân phối có đều không? |
| 4 | khoảng 20 QPS | Inventory có chịu được không? |
| 8 | khoảng 40 QPS | DB/cache/queue và tổng business QPS |

Các số là **mô hình gần đúng**, không phải quota cluster chính xác. Nếu muốn toàn hệ thống chỉ cho phép 20 QPS, local Sentinel flow rule kết hợp HPA **không tự đạt yêu cầu**. Cần áp rule ở gateway/cluster mode hoặc dùng shared limiter có thiết kế chống lỗi.

### 15.3. Graceful shutdown và health

- Spring Boot có graceful shutdown, Kubernetes `terminationGracePeriodSeconds` đủ.
- Khi pod terminate, controller ngừng chuyển request mới sau khi readiness/endpoints cập nhật; vẫn có độ trễ truyền trạng thái tới ALB/Nacos/clients.
- Nacos de-registration và client cache cần được quan sát, không giả định cắt kết nối tức thời.
- Các đường gọi tới inventory phải có deadline, retry policy và connection drain phù hợp.

## 16. Observability và đo SLO

### 16.1. Dashboard tối thiểu

| Tầng | Metric/log | Công cụ phù hợp |
| --- | --- | --- |
| User/API | RPS, p95/p99, HTTP 5xx, 429, 503 | ALB/ARMS/SLS, Micrometer |
| Nacos | Service instance count/health, config fetch failures, reconnects | MSE console/metrics, application logs |
| Sentinel | Passed QPS, blocked QPS, degrade events, rule version | Sentinel client metrics/logs, ARMS/SLS |
| ACK | Ready/desired replicas, pod Pending/OOM/restarts, HPA status | Kubernetes events, CloudMonitor |
| JVM | Heap, GC pause, threads, CPU throttling, DB connection pool | ARMS/JVM metrics |
| RDS/OSS (extension) | SQL p95, connections/IOPS, OSS 4xx | RDS/OSS/ARMS/SLS |
| Delivery | Image digest, rollout revision, GitOps sync status | ACR, ACK, CI/CD |
| Cost | ACK worker ECS, MSE Nacos, ALB/LCU/EIP, ARMS/SLS, NAT | Expenses and Costs, Cost Analysis |

**Không coi mọi 429 là 5xx**: Sentinel flow control được thiết kế trả 429 có thể giữ backend sống nhưng vẫn là yêu cầu bị từ chối. Đo thêm **tỷ lệ request được phục vụ, tỷ lệ blocked**, SLO nghiệp vụ và trải nghiệm người dùng.

### 16.2. SLO bài tập

```text
Endpoint: GET /api/quotes/{sku}
Test duration: 15 minutes
Success criteria (lab only):
  - HTTP 5xx < 1% khi demand nằm dưới ngưỡng Sentinel
  - p95 latency < 400 ms trong điều kiện inventory khỏe
  - >99% request hợp lệ được phục vụ dưới test baseline
  - khi vượt QPS rule, có HTTP 429 và không tăng 500
  - khi inventory down, không trả AVAILABLE giả
```

Chỉ tiêu 99% trong lab phải tính trên **request hợp lệ trong mức tải cam kết**, không tính brute-force traffic đã cố tình vượt quota theo cách làm mờ kết quả. Với bài thử overload, báo riêng số 429/503 và business success. Sampling traces có thể làm tỷ lệ lỗi trong tập trace khác tỷ lệ lỗi thật từ HTTP counters.

### 16.3. Log correlation

Mỗi request nên có `trace_id`/`request_id`, service name, version, status, latency và lỗi được phân loại. Không log AccessKey, token Nacos auth, raw presigned OSS URL, payment data hoặc dữ liệu riêng của tenant. Tránh đưa `sku`/`userId` biến thiên vô hạn vào metric labels; cân bằng observability và cardinality/chi phí.

## 17. Kế hoạch triển khai theo pha

### Pha 0 — Chuẩn bị và phê duyệt

1. Chốt phạm vi **hai service, Nacos discovery+config, Sentinel QPS** và ít nhất một failure scenario.
2. Ghi region, VPC, ngân sách, quyền, owner và cơ chế thu hồi tài nguyên.
3. Chọn version matrix và xác nhận BOM + MSE Nacos edition/client auth.
4. Vẽ sơ đồ luồng mạng và xác định cách client gọi public API.

### Pha 1 — Landing zone

1. Tạo ACK, node pool, VPC/vSwitch, cấu hình CNI/CSI và log metrics.
2. Tạo MSE Nacos instance, namespace/group/Data IDs, auth và private endpoint.
3. Tạo ACR private repositories và CI build identity.
4. Cấu hình ALB Ingress nếu lab cần truy cập qua HTTPS; giai đoạn đầu có thể dùng port-forward để giảm chi phí và hạn chế public surface.
5. Test từ pod lab kết nối Nacos 8848/9848, DNS và image pulling; không thay bằng public IP chỉ để dễ kết nối.

### Pha 2 — Spring Boot và image

1. Viết inventory-service và order-api; chạy unit tests/contract tests.
2. Dùng Nacos discovery với service name, không hardcode inventory Pod IP.
3. Bật Nacos Config bằng `spring.config.import`, tạo hai Data IDs trước khi deploy.
4. Thêm `@SentinelResource` và một flow rule lab, test block handler 429.
5. Build/scan image và push ACR với tag/digest bất biến.

### Pha 3 — Deploy trên ACK

1. Apply Namespace/ServiceAccount/ConfigMap.
2. Apply Deployment/Service inventory trước, theo dõi Nacos registration.
3. Apply Deployment/Service order, xác nhận Nacos discovery và API quote.
4. Kết nối ALB/Ingress/TLS khi đủ điều kiện.
5. Kiểm tra readiness, graceful shutdown, permissions và logging.

### Pha 4 — Quy tắc traffic và quan sát

1. Đo baseline QPS/p95/5xx.
2. Áp Sentinel rule 5 QPS cho `quoteSku`, tăng tải để thấy 429.
3. Chuyển flow rule sang Nacos dynamic source nếu phần này được hỗ trợ trong edition/version và đã cấu hình auth; kiểm tra rule vẫn có sau restart.
4. Giả lập inventory chậm/lỗi, triển khai timeout/circuit breaker riêng; so sánh với flow control.
5. Kiểm tra MSE/SLS/ARMS/CloudMonitor dashboards, chi phí phát sinh.

### Pha 5 — Release, rollback và ổn định

1. Đẩy `order-api:v2` có một thay đổi nhỏ, rolling update theo `maxSurge/maxUnavailable`.
2. Tạo lỗi có kiểm soát ở v2 trong lab, dùng Git revert/rollout policy để phục hồi v1.
3. Xác minh Nacos registry không giữ instance lỗi quá lâu và request không đổ dồn vào pod cũ không còn Ready.
4. Tổng kết về SLO, availability, blocked traffic, security và chi phí.
5. Dọn mọi tài nguyên lab đúng quy trình sau nghiệm thu.

## 18. Thực hành lệnh quan sát ACK

Các lệnh **chỉ đọc** sau phù hợp khi đã có context và namespace lab:

```bash
kubectl --context ack-lab get nodes -o wide
kubectl --context ack-lab -n commerce get deploy,po,svc
kubectl --context ack-lab -n commerce get pods -o wide
kubectl --context ack-lab -n commerce describe deployment order-api
kubectl --context ack-lab -n commerce describe deployment inventory-service
kubectl --context ack-lab -n commerce get events --sort-by=.lastTimestamp
kubectl --context ack-lab -n commerce rollout status deployment/order-api
kubectl --context ack-lab -n commerce get hpa
```

Lệnh kiểm tra kết nối từ **debug pod có quyền** trên namespace lab:

```bash
# Chỉ là ví dụ; tên pod/debug image và utility thực tế cần chuẩn bị.
# Kiểm tra registry endpoint do người vận hành cung cấp:
nc -vz mse-nacos.example.invalid 8848
nc -vz mse-nacos.example.invalid 9848
```

Không giả định mọi container có `nc`/`telnet` và không cài công cụ debug tùy tiện trong image production. Khi lỗi, dùng debug container/pod được phê duyệt hoặc các công cụ observability tương đương. Không in cấu hình Nacos client chứa AK/secret vào log.

### 18.1. Tình huống lỗi Nacos

| Triệu chứng | Nguyên nhân khả dĩ | Bằng chứng/cách xử lý |
| --- | --- | --- |
| Pod Ready nhưng service không hiện trong Nacos | Discovery disabled, sai namespace/group, auth/endpoint | MSE console đúng namespace, app logs |
| `Client not connected,current status:STARTING` | gRPC 9848 bị chặn, VPC/whitelist, version incompatibility | Network test 8848/9848, MSE edition/client version |
| Ứng dụng lấy config của môi trường khác | Sai Nacos namespace ID/group/Data ID | So config inventory và namespace ID thực tế |
| `spring.config.import` missing | Có starter config nhưng không import Data ID | Thêm `nacos:...` hoặc `optional:nacos:...` có chủ đích |
| Config đã sửa nhưng bean không đổi | Bean không refresh, listener sai, client chưa nhận | Kiểm refresh semantics và actual property source |
| Client auth bị từ chối dù network tốt | MSE RAM auth/credential provider chưa đúng | Check role/session/extension, không bật password mặc định |
| order-api gọi inventory không được | Service chưa registered, pod IP không routable, Feign name sai | Nacos instance list, network policy, Feign exception |
| Pod đổi IP nhưng Nacos chưa cập nhật | Deregistration/heartbeat delay | Graceful shutdown, instance health/cache lag |

## 19. Ma trận kiểm thử chức năng và resilience

| ID | Kịch bản | Thao tác lab | Kỳ vọng |
| --- | --- | --- | --- |
| T01 | Registry success | Start 2 service | Cả hai đăng ký Nacos đúng namespace |
| T02 | Service discovery | order gọi inventory qua Feign | Quote trả dữ liệu từ inventory |
| T03 | Dynamic instance | Scale inventory 1 → 2 | Nacos list và routing cập nhật |
| T04 | Pod replacement | Xóa một inventory pod lab | Service vẫn hoạt động sau thời gian hội tụ |
| T05 | Config import | Thay một property phi nhạy cảm | App nhận theo refresh mode đã thiết kế |
| T06 | Config auth isolation | Identity staging đọc Data ID prod | Bị từ chối theo policy |
| T07 | Sentinel baseline | Tải dưới 5 QPS/instance | Quote thành công trong SLO |
| T08 | Sentinel overload | Tải vượt flow rule | HTTP 429, metric blocked tăng |
| T09 | Dynamic rule persistence | Restart pod sau khi cấu hình rule Nacos | Rule được nạp lại |
| T10 | Inventory timeout | Làm chậm inventory trên lab | Order trả lỗi/degrade rõ nghĩa, không thành công giả |
| T11 | Circuit breaker | Lỗi inventory đủ ngưỡng | Breaker mở theo rule và hồi phục có kiểm soát |
| T12 | Nacos disruption | Chặn đường kết nối Nacos tạm thời trong lab | Hành vi cache/health theo chính sách, không restart storm |
| T13 | Image rollback | Deploy v2 có regression lab | Revert image/config, SLO hồi phục |
| T14 | Tenant auth | User khác tenant gọi order | Backend từ chối khi authorization đã triển khai |
| T15 | ACR/image pull | Tag sai hoặc credential không đủ | Pod lỗi có giải thích, không mở quyền rộng |
| T16 | Cost/cleanup | Hoàn tất lab | Tài nguyên không còn cần đã được release |

Các bài chaos phải được thực hiện trên **staging/lab cô lập** hoặc production được phê duyệt riêng; không gây lỗi cố ý trên workload khách hàng thật.

### 19.1. Spike test và đo QPS

Ví dụ rule 5 QPS/pod với 2 pod, chạy tải 20 request/s trong 60 giây bằng công cụ load-test được phê duyệt. Ghi:

```text
Target load:         20 requests/second
Duration:            60 seconds
Replicas:            2
Sentinel flow rule:  5 QPS per instance (lab)
Metrics:
  - HTTP 200 per second:       ...
  - HTTP 429 per second:       ...
  - HTTP 5xx per second:       ...
  - p95 for successful calls:  ...
  - Inventory request rate:    ...
  - Blocked by resource:       quoteSku
```

Đừng khẳng định chính xác 10 thành công/s và 10 bị chặn/s: traffic split, rule window và concurrency tạo dao động. Kết luận phải dựa trên **số đo**, xác nhận không bị lỗi backend hay 5xx không mong muốn.

### 19.2. Tình huống mất Nacos

Nacos outage không nhất thiết làm mọi request nghiệp vụ hỏng ngay: một số client có local registry/config cache và kết nối sẵn. Nhưng pod mới khởi động có thể cần fetch config/service registry và **fail-fast**, hoặc instance cache stale có thể dẫn tới timeout. Vì vậy:

- Tách kiểm thử **pod đã chạy** và **pod mới khởi động khi Nacos lỗi**.
- Đo TTL/cache và khả năng phục vụ của đường nghiệp vụ.
- Không cho readiness/liveness gây restart cascade khi MSE mất kết nối tạm.
- Ghi incident state và khôi phục dependency trước khi rollout hàng loạt pod.

## 20. Diễn tập incident và rollback

### 20.1. Runbook mẫu khi order-api 5xx tăng

1. Ghi thời điểm UTC, revision/image digest, MSE namespace, Nacos connection state và error type.
2. Phân loại **Sentinel block 429** khác **Feign timeout 503**, **Nacos discovery failure** và **application 500**.
3. Tạm dừng rollout/canary khi error budget bị đe dọa.
4. Xem MSE Nacos service list; xác định inventory instance nào healthy/routable.
5. Kiểm tra ACK readiness/pod events, Feign timeout, Sentinel blocked count, ALB target health.
6. Nếu mới đổi Nacos config/rule, revert **đúng Data ID** đã thay, chờ verify hiệu lực.
7. Nếu image mới lỗi, revert desired state trong Git và theo dõi ACK rolling status; nhớ GitOps có thể ghi đè `kubectl rollout undo` thủ công.
8. Xác minh quote thành công, p95 và 5xx về baseline, inventory không còn bị quá tải.
9. Sau sự cố, chốt timeline/bằng chứng và action items; không xóa log nhạy cảm hoặc bỏ audit.

### 20.2. Những bẫy cần tránh

- Hạ Sentinel QPS quá thấp rồi coi 429 là “lỗi hệ thống” trong khi đó là **policy hoạt động đúng**.
- Tăng HPA lên 20 pod khiến tổng QPS cao hơn khả năng RDS/inventory.
- Đổi liveness thành `/actuator/health` bao gồm Nacos/RDS khiến pod restart hàng loạt.
- Sửa rule in-memory trên một pod và cho rằng mọi replica sẽ giữ rule sau restart.
- Lấy ConfigMap làm nơi lưu MSE RAM credentials, commit lên Git.
- Cho Nacos default Public namespace của lab truy cập production service.
- Mở ALB internal endpoint hoặc Nacos console ra Internet không có auth.
- Bật MSE Governance agent đồng thời Sentinel Feign auto-config xung đột mà không kiểm tra tài liệu.
- Thử kết nối Nacos qua 8848 thành công rồi bỏ qua lỗi gRPC 9848.
- Ghi “Sentinel xử lý circuit breaker” khi chỉ test FlowRule QPS.

## 21. Kiểm soát chi phí capstone

Alibaba Cloud có thể tính phí cho nhiều tài nguyên cùng lúc:

| Tài nguyên | Thành phần phí cần đối chiếu | Tối ưu khi làm lab |
| --- | --- | --- |
| ACK | Cluster fee theo mode/edition, ECS worker nodes hoặc tính phí compute tương ứng | Dùng kích thước nhỏ đủ test, giới hạn thời gian |
| ECS/node pool | vCPU/RAM/disk, public network nếu có | Tắt/dọn compute lab theo policy |
| MSE Nacos | Instance, edition/capacity và các tính năng tùy mode | Chỉ cấp instance phù hợp, release khi không dùng |
| ALB | Instance fee, LCU và public EIP/CDT | Dùng port-forward cho test nội bộ khi chưa cần public |
| ACR | Image storage/instance/traffic theo edition | Retention image, không push vô hạn |
| RDS/OSS (extension) | Instance, backup/storage, requests, network | Dùng dữ liệu nhỏ và dọn tài nguyên sau test |
| CloudMonitor/ARMS/SLS | Metric ingestion, tracing/log storage và retention | Dùng sampling/retention có mục đích |
| NAT/EIP/CDT | Outbound Internet, NAT processed traffic, IP/instance charges | Chọn private endpoints và giới hạn egress |
| KMS/Secrets Manager | API calls, key/secret usage theo sản phẩm | Không để secret test tạo không giới hạn |

**Không coi MSE Nacos và MSE Governance là một khoản phí duy nhất**: registry/config service và governance có thể có mô hình billing, trial/edition khác nhau. Trước khi bật add-on mới, kiểm tra pricing chính thức đúng region/date; ghi ngân sách và cách dọn.

### 21.1. Bài toán chi phí minh họa

Một lab chạy 2 ngày liên tục có:

```text
3 worker nodes × unit_hour_price × 48 hours
+ MSE_Nacos_instance_hour_price × 48 hours
+ ALB_instance_hour_price × 48 hours
+ ALB_LCU_fee (nếu có)
+ image/log/network/storage usage fees
```

Giá không được gán cứng trong bài; lấy số thực từ Billing/Cost Analysis. Khi dọn, xác nhận **cluster, MSE instance, ALB, EIP, disks, images, logs và resource plans** không còn tạo phí ngoài dự tính. Không xóa bucket/RDS chứa dữ liệu cần retention hoặc tài nguyên shared của nhóm khác.

## 22. Phương án nâng cao và giới hạn kỹ thuật

### 22.1. Đặt hàng thật với RDS và transaction

Thêm `POST /api/orders`: RDS schema gồm `orders`, `order_items`, `idempotency_keys`, và một outbox để phát event theo quy trình. Cần:

- Ràng buộc tenant, user và item authorization.
- Transaction có ranh giới xác định; không gửi thanh toán thật hai lần khi retry.
- Kiểm tra race conditions khi nhiều người cùng mua SKU.
- Flow rule bảo vệ endpoint trước burst nhưng không thay transaction lock/consistency.
- Test rollback database và backward-compatible schema.

### 22.2. Dùng MSE Microservices Governance thay client rule OSS

Nếu muốn thử MSE governance managed:

1. Kiểm tra ACK/MSE governance cùng region và version support.
2. Đọc và loại bỏ cấu hình Sentinel OSS Feign auto-config xung đột theo docs.
3. Onboard app qua đúng controller/agent được hỗ trợ, không cố gắn thêm một Java agent bất kỳ.
4. Cấu hình throttling/isolation/circuit-breaking trên MSE policy, kiểm chứng traffic và fee.
5. So sánh ownership, rule persistence, dashboard, audit và rollback với Sentinel OSS datasource.

**Không coi đây là bài “cài thêm” không có thay đổi.** Việc chọn managed governance là một nhánh kiến trúc cần chấp thuận, không làm thay đổi tự động service discovery Nacos và Kubernetes networking.

### 22.3. Không để Nacos thành single point of failure

Với MSE Nacos managed, xem availability/edition, connection limits, health, backup và vùng có hỗ trợ. Với Nacos self-hosted, cần node quorum/database/backup theo hướng dẫn. Thiết kế clients xử lý registry/config unavailability **có giới hạn**, tránh dùng cache stale mãi dẫn tới gọi instance đã chết hoặc nhận config security đã bị revoke.

## 23. Rubric chấm đồ án

| Hạng mục | Điểm tối đa | Bằng chứng |
| --- | ---: | --- |
| **Kiến trúc và network** | 15 | Sơ đồ, VPC/SG, ingress chỉ expose order, internal paths |
| **ACK/ACR deployment** | 15 | Image digests, 2 deployments, probes, Service/Ingress, rollout |
| **Nacos discovery** | 15 | 2 service registered, Feign call thành công, thay pod không cần đổi URL |
| **Nacos Config** | 10 | Namespace/group/Data ID, config import, reload test, version/rollback |
| **Sentinel bảo vệ traffic** | 15 | Flow rule + 429, metric, persistence; circuit-break test để đạt điểm tối đa |
| **Bảo mật/least privilege** | 10 | No plaintext secrets, private endpoints, RAM/RBAC/client auth |
| **Observability và resilience** | 10 | p95/5xx/429, Nacos/Feign logs, lỗi và rollback test |
| **Chi phí, tài liệu, cleanup** | 10 | Cost inventory, runbook, artifacts, resource cleanup |
| **Tổng** | **100** | Có tài liệu và bằng chứng kiểm chứng được |

**Mức đạt gợi ý:** từ 70 điểm và không có lỗi an toàn trọng yếu; nếu có Secret/AccessKey rò rỉ, public bucket nhạy cảm hoặc không chứng minh được Nacos discovery thì không đánh dấu hoàn thành dù tổng điểm số học đủ. Giáo viên/đội triển khai có thể điều chỉnh rubric theo yêu cầu thực tế.

## 24. Mẫu báo cáo nghiệm thu cuối cùng

```text
SERVICE_NAME:                CLOUD_PROVIDERS_ALIBABA
Project:                     ACK + Nacos + Sentinel Microservices
Region/account:              <lab account / region>
ACK cluster/namespace:       <cluster id / commerce>
Node pool/CNI/CSI:           <...>
MSE Nacos edition/version:   <...>
MSE Nacos endpoint type:     private / ... (no secrets)
Nacos namespace ID/group:    <... / COMMERCE>
Service registrations:       order-api, inventory-service
Config Data IDs:             order-api.properties, inventory-service.properties
Sentinel resource/rules:     quoteSku, 5 QPS/pod; optional inventoryLookup
Rule persistence:            local demo / Nacos datasource / managed governance
Image versions/digests:      <order digest>, <inventory digest>
ALB/TLS/Ingress:             <enabled / not in lab scope>
Functional tests:            <T01-T16 PASS/PARTIAL/FAIL>
QPS load and response codes: <p95, 200, 429, 503, 5xx>
Nacos outage test:           <results for running/new pods>
Rollback test:               <procedure and measured result>
Security review:             <RAM, RBAC, secrets, Nacos auth>
RDS/OSS extension:           <done / out of scope>
Observability evidence:      <dashboards/logs, no secrets>
Cost and cleanup:            <estimate and resources released>
Outstanding risks/actions:   <owner, deadline, acceptance criteria>
Overall outcome:             PASS / PARTIAL / FAIL
```

**PASS** chỉ khi hệ thống được đo và kiểm chứng đúng phạm vi. Nếu không triển khai RDS/OSS, ghi “out of scope” thay vì giả vờ đã kiểm thử. Nếu mới có manifests mà chưa có quyền ACK, ghi “design complete / runtime unverified” và không báo deployment PASS.

## 25. Câu hỏi tự đánh giá

1. Tại sao Kubernetes Service DNS đã có mà bài này vẫn yêu cầu Nacos?
2. Nacos namespace, Nacos group và Kubernetes namespace khác nhau thế nào?
3. Tại sao config Nacos 2025.x nên dùng `spring.config.import` thay `bootstrap.yml`?
4. MSE Nacos client dùng server address port 8848 nhưng tại sao vẫn cần kiểm tra 9848?
5. Làm sao chứng minh Feign đang gọi inventory qua Nacos chứ không qua IP hardcode?
6. Vì sao một pod Ready nhưng Nacos instance health chưa cập nhật có thể gây lỗi tạm thời?
7. Sentinel `FlowRule.setCount(5)` trên 4 pod có phải global QPS 5 không?
8. `blockHandler` khác `fallback` và circuit-breaking rule thế nào?
9. Tại sao rules tạo trực tiếp trong Sentinel Dashboard có thể biến mất sau restart?
10. Dynamic rule trong Nacos dùng Data ID/Group/Namespace có những rủi ro auth/ownership nào?
11. Vì sao không nên đưa Nacos/RDS dependency chung vào liveness probe?
12. Khi inventory chết, câu trả lời “đặt hàng thành công” qua fallback nguy hiểm như thế nào?
13. Tăng HPA replicas có thể làm RDS nghẽn kết nối ra sao?
14. Sự khác biệt giữa Sentinel OSS và MSE Microservices Governance khi vận hành là gì?
15. Vì sao không nên mặc định có thể kết hợp SentinelFeignAutoConfiguration với MSE governance agent?
16. Phải đo những chỉ số nào để biết traffic được rate limit đúng chứ không phải app lỗi 500?
17. Quy trình rollback image và rollback Nacos Data ID khác nhau thế nào?
18. Những tài nguyên Alibaba Cloud nào còn có thể tính phí sau khi xóa Deployment trong ACK?

## 26. Tài liệu chính thức

Các nguồn dưới đây hỗ trợ kiểm tra compatibility và hướng dẫn vận hành; cần đối chiếu theo **thời điểm, Spring Cloud Alibaba branch, MSE edition, ACK version và region**:

- [Spring Cloud Alibaba — 2025.x Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/): bảng tương thích Spring Boot, Cloud, Nacos, Sentinel.
- [Spring Cloud Alibaba — Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/): discovery và configuration center.
- [Spring Cloud Alibaba — Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/): `spring.config.import`, namespace/group, health checks và refresh.
- [Spring Cloud Alibaba — Sentinel Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/): starter và `@SentinelResource`.
- [Spring Cloud Alibaba — Sentinel Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/): integration với RestTemplate và rule/fallback.
- [Sentinel — Dynamic Rule Configuration](https://github.com/alibaba/Sentinel/wiki/Dynamic-Rule-Configuration): rule datasource, Nacos và dashboard persistence.
- [MSE — Connect Spring Cloud to Nacos](https://www.alibabacloud.com/help/en/mse/getting-started/create-a-service-registry-on-mse-for-spring-cloud-applications): registry/consumer/provider.
- [MSE — Enable Nacos access authentication](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos): RAM auth, client credentials và extensions.
- [MSE — Troubleshoot Nacos connections](https://www.alibabacloud.com/help/en/mse/support/handle-the-issue-that-an-application-fails-to-connect-to-an-mse-nacos-instance): 8848/9848, VPC/whitelist và client compatibility.
- [MSE — Connect ACK applications to governance](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster): integration và cảnh báo Sentinel Feign conflict.
- [MSE — Traffic protection](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/): throttling, isolation, circuit breaking và hotspot controls.
- [Alibaba Cloud ACK](https://www.alibabacloud.com/help/en/ack/): Deployment, node pools, networking và observability.
- [Alibaba Cloud Container Registry](https://www.alibabacloud.com/help/en/acr/): private registry và image management.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/), [HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) và [Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): các cơ chế Kubernetes nền tảng.

**Điểm cần ghi nhớ:** capstone ACK + Nacos + Sentinel thành công khi **hai microservices chạy trên ACK, discovery và config qua Nacos thực sự hoạt động, Sentinel giới hạn hoặc bảo vệ request theo rules có kiểm chứng**, và mọi thứ được triển khai với image bất biến, networking và danh tính tối thiểu, probes đúng, giám sát SLO, rollback và kiểm soát chi phí. Một demo trả HTTP 200 chưa đủ; phải chứng minh hệ thống xử lý đúng cả **traffic bình thường, quá tải và sự cố phụ thuộc**.
