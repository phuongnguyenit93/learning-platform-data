# Auto Scaling và thiết kế scaling group

Khi một ứng dụng trên **Alibaba Cloud ECS** nhận ít truy cập vào ban đêm nhưng tăng gấp nhiều lần trong giờ cao điểm, giữ nguyên số máy chủ có thể dẫn đến hai kết quả không mong muốn: **thiếu tài nguyên** lúc tải tăng hoặc **lãng phí chi phí** lúc tải thấp. **Auto Scaling (ESS)** tự động điều chỉnh số lượng tài nguyên compute trong các giới hạn và điều kiện đã cấu hình. Tuy nhiên, chỉ bật một quy tắc “CPU cao thì thêm máy” chưa đủ để vận hành tin cậy: phải thiết kế **scaling group**, cấu hình instance nhất quán, đo đúng tín hiệu tải, phối hợp load balancer, phân bố nhiều Availability Zone, xử lý vòng đời máy và bảo vệ dữ liệu khi scale-in.

Bài học này thuộc chương **Co giãn và lựa chọn compute** của module **CLOUD_PROVIDERS_ALIBABA**. Trong toàn module, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ account/RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện, đồng thời quan tâm đến bảo mật, khả năng mở rộng, giám sát và chi phí. Trọng tâm bài là thiết kế một **ECS scaling group phía sau Application Load Balancer (ALB)** cho API thương mại điện tử, có đủ khả năng mở rộng, thu hẹp và tự phục hồi khi instance gặp sự cố.

**Phạm vi:** bài tập trung vào Auto Scaling dành cho **ECS-type scaling group**. Auto Scaling còn hỗ trợ **ECI-type scaling group**; việc scale Pod trong ACK bằng Horizontal Pod Autoscaler (HPA), scale node bằng thành phần autoscaler của Kubernetes và scaling serverless là các cơ chế liên quan nhưng không đồng nhất với ECS scaling group.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **scaling group**, **scaling configuration/launch template**, **scaling rule**, **scaling activity**, **scheduled task**, **event-triggered task**, **desired capacity** và **lifecycle hook**.
2. Lựa chọn số instance tối thiểu, tối đa và mục tiêu dựa trên số liệu tải, RPS, độ trễ, vùng triển khai, ngân sách và yêu cầu khả dụng.
3. Thiết kế một nhóm ECS chạy nhiều **zone/vSwitch** trong VPC, kết nối server group của ALB hoặc sản phẩm load balancing được hỗ trợ.
4. Phân biệt **simple/step scaling**, **target tracking**, **predictive scaling** và **scheduled scaling**; chọn chỉ số CloudMonitor phù hợp.
5. Hiểu tác động của **cooldown**, thời gian khởi tạo instance, **health check** và **scale-in protection** tới tính ổn định.
6. Quản lý cấu hình image, bootstrap, RAM role, OSS, cơ sở dữ liệu, secrets, persistent data và xử lý kết nối trước khi scale-in.
7. Xác minh quá trình mở rộng/thu hẹp bằng activity history, metric và thử tải có kiểm soát.
8. Lập dự toán chi phí ECS, lưu trữ, ALB, mạng, CloudMonitor/SLS và sử dụng Spot instances theo mức độ chấp nhận gián đoạn.

## 2. Auto Scaling hoạt động như thế nào?

**Auto Scaling** theo dõi số instance trong một nhóm và thực hiện các **scaling activities** khi có sự kiện hoặc quy tắc. Một activity có thể tạo mới ECS, đăng ký backend với load balancer, tháo instance khỏi nhóm, và dừng/giải phóng tài nguyên theo chính sách vòng đời.

~~~mermaid
flowchart LR
    M["CloudMonitor metrics / lịch / API"] --> T["Task hoặc Scaling Rule"]
    T --> G["ECS Scaling Group"]
    C["Launch template / scaling configuration"] --> G
    G --> A["Scale-out: tạo ECS theo cấu hình"]
    G --> B["Scale-in: loại bỏ ECS theo chính sách"]
    A --> L["ALB server group / dịch vụ"]
    B --> L
    L --> O["Health checks, logs, metrics"]
    O --> M
~~~

**Auto Scaling không tự suy đoán toàn bộ nhu cầu của ứng dụng.** Nó chỉ thực thi điều kiện do nhóm vận hành cấu hình và các quy tắc của dịch vụ. Nếu chọn sai metric, thiếu quota hoặc image khởi tạo lỗi, hệ thống có thể không scale kịp dù scaling group đang ở trạng thái **Enabled**.

### 2.1. Các thành phần bắt buộc phải hiểu

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Scaling group** | Ranh giới logic chứa tài nguyên và quy tắc co giãn | `sg-orders-prod` thuộc VPC Singapore |
| **Instance configuration source** | Mẫu tạo ECS mới: launch template, scaling configuration hoặc nguồn được hỗ trợ | Image `orders-v2.3`, RAM role, disk, security group |
| **Minimum number** | Số instance tối thiểu Auto Scaling cố duy trì | `2`, để không có một điểm lỗi duy nhất |
| **Maximum number** | Giới hạn số instance nhóm có thể duy trì | `12`, giới hạn chi phí/tải downstream |
| **Expected / desired capacity** | Số lượng mà nhóm cố duy trì khi bật tính năng mục tiêu | `4` tại thời điểm hiện tại |
| **Scaling rule** | Hành động tăng/giảm/đặt số lượng instance | Thêm `2` ECS hoặc giữ CPU mục tiêu |
| **Event-triggered task** | Dùng CloudMonitor metric/cảnh báo để kích hoạt rule | CPU > 65% trong nhiều khoảng đo |
| **Scheduled task** | Chạy rule vào thời điểm định trước | Tăng trước giờ mở bán |
| **Scaling activity** | Lần thực thi cụ thể có ID, trạng thái và lý do | Tạo 2 ECS, 1 ECS lỗi thiếu inventory |
| **Lifecycle hook** | Giữ máy ở trạng thái chờ khi scale-out/in để chạy tác vụ bổ sung | Khởi tạo ứng dụng hoặc drain kết nối |
| **Health check** | Phát hiện instance không khỏe theo cơ chế của nhóm | ECS chuyển khỏi trạng thái Running |
| **Cooldown period** | Giới hạn các yêu cầu scale liên tiếp từ event-triggered tasks | Chờ 300 giây sau một activity |

**Thuật ngữ API:** nhiều tài liệu Alibaba Cloud và CLI dùng tên tiền tố `ess` cho Auto Scaling; các API như `CreateScalingGroup`, `DescribeScalingGroups`, `DescribeScalingInstances` và `DescribeScalingActivities` phục vụ tự động hóa/kiểm chứng.

### 2.2. Scaling group không phải load balancer

Scaling group điều chỉnh **số lượng và vòng đời ECS**. **ALB/CLB** nhận request, kiểm tra backend và phân phối lưu lượng. Khi nhóm được liên kết đúng loại backend server group/load balancer, các ECS có thể được thêm hoặc rút khỏi tập backend theo cơ chế tích hợp. Tuy nhiên:

- Một ECS mới tồn tại **không đồng nghĩa API đã sẵn sàng phục vụ**.
- Backend có thể `Healthy` theo health check ALB nhưng không đáp ứng nghiệp vụ phức tạp; endpoint kiểm tra cần được thiết kế đúng.
- Scaling group có thể thấy ECS `Running` trong khi ALB đánh dấu backend `Unhealthy`. **Đây là hai phép kiểm tra khác nhau**.
- Nếu tích hợp load balancer sai VPC, server group, port hoặc security group, traffic sẽ không tới ECS mới.

Cần giám sát cả **sức khỏe compute**, **sức khỏe backend** và **kết quả request** thay vì chỉ nhìn tổng instance.

## 3. Sizing: min, max và desired capacity

### 3.1. Minimum, maximum và expected instance count

Giả sử một API chạy trên ECS, đặt:

~~~yaml
# Mô hình thiết kế minh họa, KHÔNG phải YAML mà Auto Scaling Console có thể import trực tiếp.
scalingGroup:
  name: sg-orders-prod
  type: ECS
  region: ap-southeast-1
  minInstances: 2
  maxInstances: 12
  desiredInstances: 4
  cooldownSeconds: 300
  vpc: vpc-orders-example
  vSwitches:
    - vsw-orders-zone-a
    - vsw-orders-zone-b
~~~

Diễn giải:

- `min=2`: nhóm phải cố gắng giữ ít nhất hai instance (tùy trạng thái, quota, inventory và billing).
- `max=12`: không thể mở rộng không giới hạn chỉ vì CPU tiếp tục tăng.
- `desired=4`: khi tính năng expected capacity được bật, nhóm cố đưa số lượng về 4, trừ khi policy/task thay đổi desired và/hoặc ràng buộc min/max.
- **Desired không phải số lượng thực tức thì.** Có thể có instance đang `Pending`, `InService`, `Removing`, hoặc lỗi provisioning.

Các thao tác sửa min/max có thể gây scaling để đáp ứng giới hạn. Do đó cần kiểm tra thay đổi từ Console/API, không xem điều chỉnh capacity là tác vụ “chỉ sửa số trong metadata”.

### 3.2. Sizing theo khả năng xử lý thực tế

Không nên lấy số vCPU rồi đoán mỗi ECS xử lý bao nhiêu RPS. Hãy tạo môi trường thử tải tương đương production để đo một ECS với image, runtime, connection pool và downstream giống thật.

Ví dụ kết quả benchmark:

| Thông số | Kết quả minh họa |
|---|---:|
| ECS instance | 2 vCPU, 4 GiB RAM |
| Throughput khi hệ thống gần giới hạn | 250 request/giây |
| Mức tải mục tiêu để giữ headroom | 60% |
| Throughput mục tiêu/instance | 150 request/giây |
| Peak dự kiến | 1.000 request/giây |
| Số instance tính toán | `ceil(1000/150) = 7` |
| Dự phòng khi một instance đang thay thế | `+1 = 8` instance |

Công thức minh họa:

\[
N_{\mathrm{steady}} = \left\lceil
\frac{R_{\mathrm{peak}}}{R_{\mathrm{safe\ per\ instance}}}
\right\rceil,\qquad
N_{\mathrm{plan}} = N_{\mathrm{steady}} + N_{\mathrm{buffer}}
\]

Số 8 trong ví dụ là **điểm xuất phát để kiểm thử**, không phải giá trị bảo đảm. Nếu database chỉ đáp ứng được 700 RPS, việc thêm ECS lên 8 máy **không** làm API phục vụ được 1.000 RPS; thậm chí có thể làm cạn connection pool.

### 3.3. Đặt max theo khả năng hệ thống và chi phí

**Maximum** cần phản ánh ít nhất ba ràng buộc:

1. **Ngân sách:** số máy tối đa được phép tạo, loại instance, phí storage và egress.
2. **Downstream capacity:** connection pool database, RDS max connections/QPS, message queue, API rate limits.
3. **Quotas/inventory:** giới hạn ECS, số vCPU/instance, quota EIP/ENI/vSwitch IP và khả năng còn hàng của từng zone.

Nếu `max=12` nhưng chỉ có quota 8 ECS, scaling có thể thất bại ở lần tạo máy thứ 9. Nếu database giới hạn 400 kết nối và mỗi ECS có pool 80, 12 ECS có thể mở tới 960 kết nối. Trước khi tăng max, phải điều chỉnh pool hoặc phân phối connection hợp lý.

### 3.4. Đặt min theo khả năng chịu lỗi

Min=1 có thể rẻ cho lab nhưng không đáp ứng yêu cầu phục hồi khi instance lỗi. Min=2 tại **cùng một zone** giảm rủi ro lỗi máy nhưng chưa chịu được lỗi toàn zone. Muốn phục hồi tốt hơn cần chọn vSwitch ở **nhiều zone**, thiết kế phân phối instance tương ứng và kiểm thử khi mất một zone.

**Min=2 không tự bảo đảm mỗi zone có một máy.** Phải kiểm tra chiến lược phân phối theo zone, số lượng instance thật và chính sách phân bổ khi inventory thay đổi.

## 4. Thiết kế VPC, vSwitch, zone và security group

Với ECS scaling group, **VPC được xác định lúc tạo và không đổi được sau đó** theo tài liệu Auto Scaling. Các vSwitch thuộc VPC xác định nơi ECS mới được tạo. Chọn vSwitch tại nhiều zone giúp mở rộng khi một zone thiếu inventory.

~~~mermaid
flowchart TB
    I["Client / DNS"] --> ALB["ALB công khai hoặc nội bộ"]
    subgraph VPC["VPC 10.60.0.0/16"]
      subgraph ZA["Zone A"]
        VSA["vSwitch A"]
        EA["ECS A1 / A2"]
        VSA --> EA
      end
      subgraph ZB["Zone B"]
        VSB["vSwitch B"]
        EB["ECS B1 / B2"]
        VSB --> EB
      end
    end
    ALB --> EA
    ALB --> EB
    EA --> DB["ApsaraDB RDS / OSS / Redis"]
    EB --> DB
    ESS["Scaling group + launch template"] -. "Tạo/rút ECS" .-> EA
    ESS -. "Tạo/rút ECS" .-> EB
~~~

*Ví dụ logic:* ALB và các tài nguyên downstream cần được triển khai theo topology/VPC phù hợp. Các mũi tên không thay cho route table, security group và health check.

### Bảng kiểm tra mạng trước khi enable nhóm

| Hạng mục | Câu hỏi phải trả lời |
|---|---|
| **VPC/VSwitch** | Tất cả vSwitch thuộc VPC của nhóm? Có nhiều zone phù hợp? |
| **CIDR/IP capacity** | Subnet còn đủ IP cho `maxInstances` và các tài nguyên khác? |
| **Security group** | ALB có được gọi cổng ứng dụng ECS? Instance có được ra OSS/RDS/STS? |
| **NAT/EIP** | ECS cần Internet outbound để tải package hay đã có OSS/private endpoint? |
| **RAM role** | ECS dùng instance RAM role/STS đúng quyền, không gắn AccessKey lâu dài trong image? |
| **DNS/service discovery** | Backend tìm RDS/Redis/OSS bằng endpoint ổn định và không hardcode IP của ECS khác? |
| **Multi-zone** | Nếu zone A thiếu inventory, nhóm còn tạo ở zone B được không? |
| **Network ACL** | Inbound/outbound và response traffic có được phép theo semantics của ACL? |

**Một instance có image tốt nhưng không thể tải dependency lúc khởi tạo vì thiếu NAT/route sẽ không trở thành backend sẵn sàng.** Nên đóng gói càng nhiều thành phần vào image/container artifact càng tốt, hạn chế startup phụ thuộc mạng ngoài, và dùng endpoint dịch vụ nội bộ theo hỗ trợ Alibaba Cloud.

## 5. Instance configuration và launch template: tính nhất quán của ECS

Auto Scaling chỉ có thể thêm máy đáng tin cậy nếu **cấu hình của mỗi ECS mới nhất quán**. Các nguồn cấu hình gồm **launch template**, **scaling configuration** và cơ chế tạo từ ECS hiện có theo tính năng Console.

| Thuộc tính | Ý nghĩa thiết kế |
|---|---|
| **Instance type / instance attributes** | vCPU, RAM, architecture, giá và độ sẵn có theo zone |
| **Image** | OS, bản ứng dụng và các agent giám sát |
| **System/data disks** | Loại đĩa, dung lượng, encryption, snapshot và chính sách dữ liệu |
| **Security group** | Các rule ingress/egress phù hợp load balancer và downstream |
| **RAM instance role** | Quyền đọc cấu hình/secrets/OSS bằng credentials tạm thời |
| **User data/bootstrap** | Chạy tác vụ khởi tạo idempotent, đăng ký service, kiểm tra sẵn sàng |
| **Instance name/tags** | Phân biệt production/staging, owner, cost center, application version |
| **Billing method / purchase strategy** | Pay-as-you-go, Spot (nếu phù hợp), quy tắc ưu tiên chi phí/inventory |

### 5.1. Image bất biến và startup nhanh

Một nhóm có thể tạo ECS mới trong vài phút, nhưng nếu bootstrap phải cài hàng trăm package, tải mã nguồn, chạy migration database và warm cache từ đầu, thời gian phục vụ thực tế có thể dài hơn nhiều.

**Khuyến nghị:**

- Tạo **custom image** hoặc artifact ứng dụng được kiểm thử trước khi dùng scaling.
- Đưa image ID/version vào quy trình CI/CD; cập nhật template có review và rollback.
- Cấu hình ứng dụng qua environment/config service an toàn; không ghi khóa bí mật vào image.
- Giữ bootstrap **idempotent**: chạy lại không phá trạng thái hệ thống.
- Không thực hiện **schema migration dữ liệu nhạy cảm từ mỗi ECS mới**; migration nên có quy trình điều phối riêng.
- Dùng readiness endpoint thực sự xác nhận app có thể nhận traffic, không chỉ xác nhận process đang chạy.

### 5.2. Ví dụ bootstrap tối giản

Giả sử image đã có binary/service `orders-api`. Pseudocode `cloud-init` chỉ mô tả ý tưởng; cần điều chỉnh theo OS, package và cơ chế quản lý secrets của tổ chức:

~~~yaml
#cloud-config
# Minh họa, không chứa bất kỳ token/AccessKey nào.
write_files:
  - path: /etc/orders-api/config.properties
    permissions: "0640"
    content: |
      app.environment=production
      app.port=8080
runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, orders-api]
  - [systemctl, restart, orders-api]
~~~

Cấu hình thực tế còn cần mount disks, agent log, quyền file, endpoint dữ liệu, policy RAM, health check và kiểm tra startup. Nếu cần lấy bí mật từ dịch vụ quản lý secrets, dùng RAM role và SDK phù hợp; không đưa secret vào user data.

### 5.3. Đổi template chưa chắc cập nhật ECS đang chạy

Khi gắn một launch template/scaling configuration mới, **ECS đã được tạo từ phiên bản cũ không nhất thiết được cập nhật ngay**. Phải xây dựng quy trình **rolling replacement/instance refresh** được sản phẩm hỗ trợ hoặc chủ động thay dần máy trong các đợt có health check.

Không trộn image version mới/cũ vô thời hạn nếu ứng dụng có thay đổi contract API/schema. Cần theo dõi instance ID ↔ image version và tỷ lệ backend mỗi phiên bản trong thời gian triển khai.

## 6. Các chiến lược và loại scaling rule

Không có một chính sách tốt nhất cho mọi ứng dụng. Cần kết hợp khả năng dự báo tải, tốc độ khởi động và độ ổn định của tín hiệu.

### 6.1. Simple scaling: thao tác cộng/trừ có kiểm soát

**Simple scaling rule** thực hiện hành động đơn giản như **Add N instances**, **Remove N instances** hoặc **Adjust to N instances**. Có thể chạy thủ công, từ **event-triggered task** hoặc **scheduled task** theo khả năng của sản phẩm.

Ví dụ:

- Khi CPU trung bình > 65% trong một khoảng đủ dài: thực thi rule **Add 2 ECS**.
- Khi CPU trung bình < 25% kéo dài: rule **Remove 1 ECS**.

**Rủi ro:** CPU thay đổi do batch job, GC, log indexing hoặc instance startup, không nhất thiết tương ứng số request. Nếu dùng hai ngưỡng gần nhau (thêm ở 55%, bớt ở 50%), hệ thống dễ liên tục thêm/bớt máy (*flapping*).

### 6.2. Step scaling: phản ứng theo mức vượt ngưỡng

**Step scaling** thay đổi số instance theo khoảng độ lớn của metric khi được kích hoạt. Ví dụ thiết kế:

| CPU trung bình quan sát | Hành động giả định |
|---|---|
| 60–70% | Thêm 1 ECS |
| 70–85% | Thêm 2 ECS |
| Trên 85% | Thêm 4 ECS |

Các ngưỡng chỉ là ví dụ; cách gắn step scaling với rule/event task phải theo giao diện và giới hạn của dịch vụ. Step scaling phản ứng nhanh hơn trước spike lớn nhưng có nguy cơ tạo nhiều tài nguyên nếu metric nhảy do nguyên nhân không được giải quyết bằng scale-out.

### 6.3. Target tracking: duy trì metric mục tiêu

**Target tracking scaling rule** điều chỉnh capacity để giữ metric quanh một mục tiêu (ví dụ CPU trung bình 50–60% hoặc một metric được sản phẩm hỗ trợ). Dễ áp dụng khi tải phân phối tương đối đều và scale-out thực sự làm giảm tải trên từng instance.

Tuy nhiên, target tracking không bảo đảm giữ metric đúng một giá trị ở mọi giây; metric delay, thời gian tạo máy, giới hạn min/max và downscaling safety ảnh hưởng kết quả.

### 6.4. Predictive scaling: đón đầu mô hình tải lặp lại

**Predictive scaling** phân tích dữ liệu lịch sử để dự đoán nhu cầu tương lai theo khả năng tính năng. Có ích khi traffic lặp lại theo giờ/ngày; không thể dự đoán chính xác mọi viral spike hoặc chiến dịch marketing mới.

Phải xem mô hình dự báo, lịch sử thực tế, lịch sản phẩm hỗ trợ và kiểm thử trước khi dựa vào predictive scaling cho mục tiêu SLA. Khi chưa có đủ dữ liệu lịch sử, scheduled task với lịch tăng giảm theo chiến dịch có thể minh bạch hơn.

### 6.5. Scheduled scaling: phù hợp tải có lịch

Một website thường nhận nhiều truy cập từ 19:00–23:00 có thể:

1. **19:00:** đặt `desired=8` hoặc thực thi rule tăng lên 8 trước giờ cao điểm.
2. **23:30:** giảm về `desired=3` nếu metric và business process cho phép.
3. Giữ monitoring event-triggered rule cho spike bất ngờ ngoài lịch.

**Scheduled task và event-triggered task không loại trừ nhau**, nhưng có thể xung đột mục tiêu capacity. Khi thiết kế phải quy định chính sách ưu tiên, min/max, cooldown và thời gian giữ tải sau chiến dịch.

### 6.6. Bảng chọn chiến lược

| Loại tải | Quy tắc ưu tiên | Kiểm soát bổ sung |
|---|---|---|
| Web/API với traffic biến động ngắn | Target tracking / event-triggered simple | Min/max, cooldown, ALB health check |
| Flash sale lên lịch | Scheduled + event-triggered | Tăng trước giờ sự kiện, giảm sau khi hết queue |
| Workload có lịch sử lặp lại | Predictive (nếu phù hợp) + guardrail | So dự báo với metric thật |
| Batch job dựa trên hàng đợi | Custom metric queue depth / backlog per worker | Xử lý idempotent, phân phối và acknowledgment |
| API CPU thấp nhưng chờ I/O | Requests/latency/queue hoặc metric nghiệp vụ phù hợp | Không dùng CPU đơn độc |
| Môi trường test/dev | Scheduled hoặc manual | Min=0 chỉ khi thiết kế cho phép shutdown, kiểm soát phí |

## 7. CloudMonitor: chọn metric và điều kiện kích hoạt

**Event-triggered task** của Auto Scaling dùng **CloudMonitor** để quan sát metric. Tài liệu năm 2026 mô tả hai hướng: dùng **system metrics** được cung cấp sẵn hoặc **custom metrics** do hệ thống của bạn xuất theo khả năng tích hợp.

### 7.1. CPU không phải tín hiệu đúng cho mọi ứng dụng

| Metric | Khi nên dùng | Hạn chế |
|---|---|---|
| **CPU utilization** | Web service xử lý CPU tương đối tuyến tính | Cache miss, network/disk/DB bound có thể gây latency mà CPU thấp |
| **Memory utilization** | Workload bị giới hạn RAM, GC/OOM | Phải có metric đáng tin cậy; RAM dùng cao không luôn là nhu cầu thêm máy |
| **Network bandwidth** | Proxy/file transfer mà network là nút thắt | Dễ tăng do egress nội bộ hoặc retry |
| **ALB request rate / backend utilization** | Web/API có phân phối request tương đối đều | Cần xác minh metric và điều kiện hỗ trợ trong dịch vụ |
| **Queue depth / backlog per worker** | Job workers xử lý asynchronous | Cần xuất custom metric, tính tốc độ tiêu thụ và đỉnh |
| **p95 latency / error rate** | Chỉ số SLO của người dùng | Thường là **guardrail** hoặc cảnh báo hơn là điều kiện scale một mình, do nhiều nguyên nhân |

**Thiết kế metric:** chọn chỉ số có quan hệ nguyên nhân hợp lý với capacity, đo trên nhiều interval liên tiếp, và thêm điều kiện đánh giá khác để tránh scale do nhiễu.

### 7.2. Ví dụ policy cho API đơn giản

Giả lập nhóm `sg-orders-prod` có:

- `min=2`, `max=12`, desired ban đầu `4`.
- Scale-out: CPU group average vượt 65% trong 3 khoảng đo liên tiếp, thực thi **Add 2**.
- Scale-in: CPU group average dưới 30% trong 6 khoảng đo liên tiếp, **Remove 1**.
- Cooldown mặc định: **300 giây**.
- Mức tối thiểu phải đáp ứng dự phòng: vẫn giữ 2 ECS ở những zone khả dụng.

Các ngưỡng trên là **thiết kế đề xuất**, không phải cấu hình mặc định hay cam kết của sản phẩm. Granularity CloudMonitor, số lần đo liên tiếp và hỗ trợ condition cụ thể phải kiểm tra trong Console/API. Mức CPU 65% không phù hợp cho backend bị giới hạn bởi DB connection pool.

### 7.3. Cooldown thực sự chặn những gì?

Theo tài liệu Auto Scaling, **cooldown** chủ yếu áp dụng cho các yêu cầu scale mới đến từ **CloudMonitor event-triggered tasks** sau khi hoạt động scale trước hoàn tất. Các hành động **manual**, **scheduled**, thay đổi min/max và một số API có thể vẫn diễn ra trong cooldown.

Vì vậy, câu “cooldown 300 giây sẽ chặn mọi lần scale của nhóm” là **sai**. Đây không phải một khóa tuyệt đối để bảo vệ ứng dụng khỏi nhiều tác nhân cùng thay đổi capacity.

Các cách tránh oscillation có thể dùng đồng thời:

- Đặt khoảng cách rõ giữa ngưỡng scale-out và scale-in.
- Scale-out nhanh, scale-in thận trọng hơn (nhiều interval và ít máy mỗi lần).
- Chọn cooldown phù hợp với **thời gian khởi động + warmup**.
- Theo dõi scaling activities đồng thời và các loại task đang bật.
- Không scale-in khi vẫn còn request dài, job chưa hoàn tất hoặc queue backlog lớn.

## 8. Vòng đời instance: từ khởi tạo đến phục vụ rồi tháo bỏ

Một **scaling activity** tạo ECS mới không có nghĩa ECS được đưa ngay vào ALB để nhận traffic; có những bước khởi tạo và kiểm tra.

~~~mermaid
sequenceDiagram
    participant Task as Policy / event
    participant ESS as Auto Scaling
    participant ECS as ECS instance
    participant Hook as Lifecycle hook / bootstrap
    participant ALB as ALB health check
    Task->>ESS: Trigger scale-out
    ESS->>ECS: Create instance
    ECS-->>ESS: Instance Starting / Running
    ESS->>Hook: Pending Add (nếu có hook)
    Hook->>ECS: Configure, warm up, readiness test
    Hook-->>ESS: Hoàn tất hook / timeout
    ESS->>ALB: Register backend
    ALB->>ECS: Health check
    ALB-->>Task: Backend Healthy sau khi sẵn sàng
~~~

**Thứ tự cụ thể** phụ thuộc loại nhóm và tích hợp load balancer, nhưng tinh thần chung là ECS cần trải qua bootstrap/readiness trước khi phục vụ. Nếu không có lifecycle hook hoặc readiness phù hợp, backend mới có thể nhận traffic quá sớm.

### 8.1. Lifecycle hooks

**Lifecycle hook** có thể tạm dừng scale-out hoặc scale-in:

- **Scale-out:** giữ ECS ở trạng thái chờ để hoàn tất cài đặt, đăng ký, kiểm thử readiness hoặc warm cache trước khi được đưa vào phục vụ.
- **Scale-in:** cho thời gian drain request, hủy đăng ký worker, xử lý job, phát thông báo hoặc cập nhật hệ thống theo dõi.

Theo tài liệu năm 2026, thời gian timeout lifecycle hook có thể cấu hình trong khoảng **30 đến 21.600 giây (6 giờ)**, và một scaling group hỗ trợ tối đa **10 lifecycle hooks**. Khi hook hết timeout, dịch vụ tiếp tục theo **default result/cấu hình của hook**; không nên giả định script sẽ chạy mãi cho đến khi hoàn thành.

Có thể tích hợp **Simple Message Queue (SMQ, trước đây là MNS)** để nhận thông báo và dùng một thành phần automation hoàn tất hook; cần cấp quyền và thiết kế retry/idempotency phù hợp.

### 8.2. Scale-in protection và instance selection

Trong scale-in, Auto Scaling chọn instance theo **instance removal policy** và các điều kiện liên quan. Có thể sử dụng **instance protection** để tránh scale-in một máy trong giai đoạn cần giữ, nhưng không nên dùng protection vô hạn cho phần lớn máy vì sẽ làm nhóm khó giảm tải.

Ví dụ máy chủ đang:

- Thực thi batch settlement chưa thể ngắt.
- Giữ connection WebSocket lâu dài.
- Chạy một job không checkpoint được.
- Đang xử lý dữ liệu local chưa đẩy lên OSS/DB.

Giải pháp bền vững hơn là **đưa state ra khỏi instance**, dùng queue/lease, graceful shutdown, idempotency và drain thông minh; protection chỉ là kiểm soát bổ trợ.

### 8.3. Manually attached instances và ownership

Auto Scaling có thể chứa **ECS do nhóm tự tạo** hoặc **ECS được thêm thủ công**. Hành vi scale-in khác nhau:

- ECS do Auto Scaling tạo thường được nhóm quản lý và có thể bị **release** khi loại khỏi nhóm.
- ECS thêm thủ công mà **ủy quyền quản lý vòng đời** cho nhóm có thể bị release khi scale-in.
- ECS thêm thủ công nhưng **không ủy quyền quản lý vòng đời** có thể chỉ bị remove khỏi nhóm, còn máy vẫn tồn tại và tiếp tục phát sinh phí.

Phải kiểm tra thuộc tính quản lý vòng đời trước khi tạo policy scale-in. Không đưa một máy lưu dữ liệu quan trọng vào nhóm mà chưa hiểu hành vi release.

## 9. Health check và khả năng tự phục hồi

Tài liệu Auto Scaling mô tả **health check của scaling group** chủ yếu quan tâm đến trạng thái ECS, chẳng hạn máy không còn `Running` sẽ bị coi là không khỏe. Nếu bật, hệ thống có thể loại và thay instance không khỏe theo cơ chế của nhóm.

**ALB health check** đo trạng thái backend của ứng dụng; một ECS `Running` vẫn có thể trả HTTP 503 hoặc không mở cổng. Do đó phải cấu hình:

1. **ECS health:** Auto Scaling phát hiện máy ngừng hoạt động.
2. **ALB backend health:** endpoint readiness trả đúng mã và trong thời gian chấp nhận.
3. **Application health/SLO:** error rate, p95 latency, throughput, queue lag và log lỗi.
4. **Replacement policy:** khi backend lỗi kéo dài, cần xác định cơ chế sửa/chuyển tiếp traffic và thay instance được hỗ trợ, không dựa vào giả định Auto Scaling sẽ tự thay mọi backend unhealthy.

### Thiết kế `/health` và `/ready`

Một ứng dụng Spring Boot có thể có:

- `/actuator/health/liveness`: process đang hoạt động, không báo lỗi do dependency thoáng qua.
- `/actuator/health/readiness`: ứng dụng có thể nhận request mới sau khi đã init và kiểm tra các phụ thuộc cần thiết.
- Metrics `http.server.requests`, CPU/memory, pool/queue để đánh giá tải.

Nếu liveness check phụ thuộc trực tiếp DB mà DB tạm thời lỗi, tất cả instance có thể bị restart đồng loạt. Nếu readiness check chỉ trả 200 trong khi chưa warm cache hoặc chưa mở port nghiệp vụ, ALB có thể gửi traffic quá sớm.

**Chọn health check method/path/timeout/threshold có kiểm soát**, phù hợp đặc điểm load balancer. Không tự đưa toàn bộ kiểm tra downstream nặng vào mỗi request health check.

## 10. Scale-in an toàn: dữ liệu, session và job đang chạy

Scale-out thường dễ hơn scale-in, vì scale-in có thể **loại bỏ một ECS đang phục vụ**. Một hệ thống được thiết kế theo tư duy “pets” (máy duy nhất giữ state) không thích hợp để co giãn tùy ý.

### 10.1. Phân tách state

| State đang nằm ở ECS | Rủi ro khi scale-in | Hướng thiết kế |
|---|---|---|
| File upload tạm | Mất tệp khi máy bị release | Đẩy lên OSS; dùng presigned URL hoặc pipeline kiểm soát |
| HTTP session memory | Người dùng đăng xuất/ngắt luồng | Dùng session store Redis/DB hoặc token phù hợp |
| Job chưa hoàn tất | Xử lý dở/duplicate khi retry | Dùng queue, lease, checkpoint, idempotency |
| Log local | Mất chứng cứ sự cố | Chuyển log SLS tập trung |
| Config/secret local | Không nhất quán giữa instances | Dùng config management, RAM role và secret manager |
| DB migration đang chạy | Xung đột schema/downtime | Chạy migration có điều phối độc lập |
| Long-lived TCP/WebSocket | Reset kết nối khi instance bị rút | Connection draining và client reconnect/backoff |

### 10.2. Quy trình scale-in gợi ý

1. Scaling policy quyết định giảm số lượng.
2. Chọn instance theo policy/protection.
3. Dừng nhận request mới qua load balancer, chờ **connection draining** theo khả năng sản phẩm.
4. Đánh dấu worker không nhận job mới; hoàn tất hoặc trả lại job chưa hoàn tất.
5. Đẩy log/metrics/temporary data cần giữ lên dịch vụ bền vững.
6. Kết thúc lifecycle hook thành công hoặc tuân thủ timeout/fallback đã thiết kế.
7. Loại khỏi nhóm; nếu instance do nhóm quản lý, ECS có thể bị release.
8. Kiểm tra SLO và resource count sau scale-in.

**Không bảo đảm các bước xảy ra theo đúng thứ tự trên nếu chưa cấu hình.** Đây là **runbook đề xuất**, cần ánh xạ vào lifecycle hooks, ALB deregistration delay, mã xử lý SIGTERM và integration được sản phẩm hỗ trợ.

## 11. Multi-zone, purchase strategy và Spot instances

### 11.1. Vì sao nhiều vSwitch giúp tăng khả dụng?

Một scaling group chọn vSwitch tại hai hoặc nhiều Availability Zone có thể tạo máy ở zone còn inventory khi zone kia thiếu hàng, hoặc phân phối theo chính sách cân bằng zone. Tuy nhiên:

- Instance types có thể hết hàng ở một zone.
- vSwitch có thể cạn địa chỉ IP.
- Một zone có thể có số ECS lớn hơn zone khác nếu chưa cấu hình policy.
- ALB backend và network path phải hỗ trợ topology thực tế.

Nên cho phép một số **instance types tương đương** theo CPU/RAM/architecture và ứng dụng đã được kiểm thử; tránh gắn duy nhất một type/zone gây thất bại scale-out.

### 11.2. On-demand và Spot

| Loại capacity | Điểm mạnh | Rủi ro |
|---|---|---|
| **Pay-as-you-go ECS** | Không cần cam kết dài hạn, phù hợp scale biến động | Đơn giá cao hơn các mô hình cam kết nếu luôn chạy |
| **Subscription/Reserved capacity** | Có thể kinh tế hơn cho baseline ổn định theo điều kiện hợp đồng | Kém linh hoạt nếu cần thu hẹp thường xuyên |
| **Spot instance** | Giá có thể thấp, phù hợp workload chịu gián đoạn | Có nguy cơ bị thu hồi/gián đoạn theo cơ chế Spot |
| **Mixed purchase policy** | Kết hợp baseline ổn định và capacity rẻ | Cần kiểm thử thay thế/khả năng inventory và phân bổ |

Với API đặt hàng, giữ **baseline on-demand** để đáp ứng SLO, dùng Spot cho phần tải bổ sung nếu tính năng và ứng dụng chấp nhận ngắt. Không đặt toàn bộ nhóm production phụ thuộc vào Spot chỉ vì chi phí rẻ mà không kiểm thử lúc capacity bị thu hồi.

### 11.3. Mục tiêu khi thiếu inventory

Khi scale-out thất bại vì zone/type không còn hàng:

1. Kiểm tra **Scaling Activity History** và mã lỗi thật.
2. Xem nhiều vSwitch/zone đã chọn hay chưa.
3. Kiểm tra allowlist instance types/instance attributes, quota và billing.
4. Xem chính sách ưu tiên instance/zone và fallback được cấu hình.
5. Đo thời gian hệ thống phục hồi nhờ capacity hiện có; tăng baseline nếu RTO không đạt.

Không nên coi “Auto Scaling có rule” là bảo đảm cloud luôn tạo được instance mới ngay lập tức.

## 12. Giám sát scaling activities, audit và cảnh báo

Một hệ thống scaling khỏe cần hiển thị ít nhất:

| Dashboard | Chỉ số hoặc dữ liệu | Mục đích |
|---|---|---|
| **Capacity** | Desired, InService, Pending, Removing, min/max | Phát hiện không đạt capacity mục tiêu |
| **Activity** | Succeeded, Failed, Rejected, thời gian tạo máy | Biết rule có thực sự tạo/rút được máy |
| **Compute** | CPU, memory, network, disk, error/timeout | Đánh giá nguyên nhân scale |
| **ALB** | Healthy backend count, request rate, 4xx/5xx, latency | Kiểm tra dịch vụ sau scale |
| **Database** | Connection count, QPS, latency, throttling | Phát hiện nút thắt bị dồn sang downstream |
| **Cloud costs** | ECS instance-hours, Spot usage, disks, ALB, egress | Tránh hóa đơn ngoài dự kiến |
| **Audit** | Thay đổi scaling group, template, rule và RAM role | Truy vết thao tác quản trị |

### 12.1. Scaling Activity History là bằng chứng chính

Khi lỗi, vào **Auto Scaling Console → Scaling Groups → nhóm → Scaling Activities** (tên menu có thể đổi). Đọc:

- Thời gian activity và **Activity ID**.
- Task/rule kích hoạt, số instance yêu cầu tạo hoặc loại.
- Trạng thái **Succeeded**, **Failed**, **Rejected** hoặc trạng thái trung gian.
- Lý do lỗi: quota, không đủ inventory, thiếu permission, image, vSwitch IP, instance type hoặc billing.
- Danh sách ECS đã tạo/rút, zone và thời gian.

**Sự kiện CloudMonitor vượt ngưỡng không đủ chứng minh nhóm đã scale thành công.** Phải đối chiếu với activity record và số instance thực tế.

### 12.2. Audit qua ActionTrail

**ActionTrail** có thể hỗ trợ truy vết những thao tác quản trị như tạo/sửa scaling group, sửa rule, attach/detach ECS, thay security group hoặc launch template. Khi có sự cố sau một đợt deploy, ghép **mốc UTC + account/region + ScalingGroupId + ActivityId + RequestId** với log ứng dụng và change ticket.

Nhật ký audit quản trị không thay thế **Log Service (SLS)** cho request/application logs hoặc **CloudMonitor** cho metric tải.

### 12.3. Cảnh báo gợi ý

- **Scaling activity Failed/Rejected** nhiều lần trong một khoảng thời gian.
- **Desired cao hơn InService** kéo dài hơn startup SLO.
- **ALB healthy backend count** giảm dưới ngưỡng an toàn.
- **CPU/latency/queue cao** dù nhóm chạm `maxInstances`.
- **Pending instance quá lâu** vì bootstrap hoặc image lỗi.
- **Tăng số instance bất thường** hoặc vượt ngân sách dự báo.
- **Spot capacity bị thu hồi** nhiều hoặc mất khả năng thay thế.

Ngưỡng cảnh báo phải dựa trên baseline, không sử dụng một ngưỡng chung cho mọi môi trường.

## 13. Chi phí: Auto Scaling miễn phí nhưng tài nguyên không miễn phí

Theo tài liệu Alibaba Cloud Auto Scaling năm 2026, **dịch vụ Auto Scaling tự nó không thu phí**. Các tài nguyên do nhóm sử dụng mới là nguồn chi phí.

| Thành phần | Cơ sở tính phí thường gặp | Tác động khi scale |
|---|---|---|
| **ECS instance** | Instance type, thời gian sử dụng, phương thức thanh toán | Tăng/giảm theo số instance, trừ các cam kết riêng |
| **System/data disk** | Dung lượng, loại storage, snapshot, backup | Có thể còn phí ngay cả khi ECS dừng tùy cấu hình |
| **Public network/EIP/NAT** | Public bandwidth, lưu lượng, số EIP hoặc gateway | Có thể tăng theo instance/egress |
| **ALB/CLB** | Instance/capacity, kết nối/traffic theo sản phẩm | Không nhất thiết giảm khi giảm ECS |
| **RDS/Redis/OSS** | Instance, storage, request, traffic | Có thể tăng khi app scale-out tạo thêm tải |
| **CloudMonitor/SLS** | Metric/log thu thập, lưu trữ/truy vấn tùy loại | Nhiều ECS có thể tạo nhiều log hơn |
| **SMQ/notification/automation** | Yêu cầu, thông điệp, dịch vụ phụ trợ nếu dùng | Liên quan lifecycle hooks/alerting |

### 13.1. Mô hình instance-hours

Với nhóm ECS pay-as-you-go đồng nhất, ước lượng phần compute:

\[
C_{\mathrm{compute}} \approx
\sum_{h=1}^{H} N_h \times P_{\mathrm{instance/hour}}
\]

Trong đó `N_h` là **số ECS tương đương dùng trong giờ h** và `P` là đơn giá thực tế theo region, instance type, billing method và điều kiện giá. Khi có nhiều instance type/Spot, cộng riêng từng nhóm.

Ví dụ minh họa **không dùng giá thực của Alibaba Cloud**:

- 8 giờ/ngày: 8 ECS.
- 16 giờ/ngày: 2 ECS.
- Tổng `8×8 + 16×2 = 96 instance-hours/ngày`.
- Nếu giữ 8 ECS cả ngày: `8×24 = 192 instance-hours/ngày`.
- Tiết kiệm về **lượng compute instance-hours** xấp xỉ **50%**, chưa trừ phí các tài nguyên liên quan.

Phần trăm này **không phải giảm 50% tổng hóa đơn**: ALB, storage, network, RDS và một số nguồn phí vẫn tồn tại.

### 13.2. Scale không đồng nghĩa xóa sạch phí

Nếu Auto Scaling loại ECS nhưng giữ lại data disk, snapshot, paid image hoặc EIP theo chính sách, chi phí có thể tiếp tục. ECS được thêm **thủ công không giao quyền quản lý vòng đời** có thể bị remove khỏi nhóm mà **không release**, tiếp tục bị tính phí.

Cần kiểm tra **ECS billing**, disk lifecycle, public IP/EIP, quota và nguồn tài nguyên trước khi đưa mục tiêu “chỉ chạy 2 ECS ban đêm” vào dự toán.

### 13.3. Cost guardrails

- Đặt **max capacity** theo ngân sách và khả năng downstream.
- Định kỳ đối soát instance count và activity history với Billing.
- Dùng **tags** cho cost center, environment và workload.
- Tách baseline ổn định khỏi capacity biến động, đánh giá Spot dựa trên khả năng chịu gián đoạn.
- Tạo budget alert trước khi vượt ngưỡng; theo dõi thay đổi quota/rule do operator thực hiện.
- Kiểm thử khi scaling chạm max: cần degradation strategy, queue/backpressure/rate limiting thay vì cố thêm máy vô hạn.

## 14. Thiết kế tham khảo: API thương mại điện tử đa AZ

**Yêu cầu nghiệp vụ:**

- API giao dịch phục vụ bình thường khoảng 200 RPS, cao điểm 1.000 RPS.
- p95 latency mục tiêu dưới 300 ms ở mức tải đã kiểm thử.
- Không mất dữ liệu khi một ECS bị release.
- Cần xử lý một instance hỏng mà dịch vụ vẫn còn hoạt động.
- Có kế hoạch flash sale từ 19:00–23:00.
- Dữ liệu nằm ở RDS/Redis/OSS, không lưu trên disk ECS để tồn tại lâu dài.

### 14.1. Kiến trúc đề xuất

~~~mermaid
flowchart LR
    USER["Web / Mobile clients"] --> DNS["DNS / WAF nếu dùng"]
    DNS --> ALB["ALB HTTPS"]
    ALB --> A["ECS Zone A"]
    ALB --> B["ECS Zone B"]
    A --> RDS["RDS / Redis / OSS"]
    B --> RDS
    CM["CloudMonitor"] --> ESS["ESS Scaling Group"]
    SCH["Scheduled Task"] --> ESS
    ESS -. "Scale + register/deregister" .-> A
    ESS -. "Scale + register/deregister" .-> B
    A -. "App logs" .-> SLS["SLS"]
    B -. "App logs" .-> SLS
~~~

### 14.2. Bảng cấu hình khởi điểm

| Thành phần | Giá trị đề xuất | Lý do |
|---|---|---|
| Region | Singapore (ví dụ) | Phù hợp VPC/backend lab |
| Group type | ECS | Ứng dụng chạy trên ECS |
| VPC | `vpc-orders-example` | Không thay sau khi tạo |
| vSwitch | Hai vSwitch tại hai zone | Giảm rủi ro zone và thiếu inventory |
| Instance spec | 2 vCPU/4 GiB theo benchmark | Cần thử tải lại trước production |
| Launch source | Versioned image/launch template | Đồng nhất app và bootstrap |
| Security group | Chỉ nhận traffic cần thiết từ ALB | Hạn chế direct exposure |
| RAM instance role | Chỉ quyền OSS/config/log theo workload | Không đưa AccessKey tĩnh vào image |
| Min/Max/Desired | 2 / 12 / 4 | Dự phòng, cap chi phí và baseline |
| Scale-out | CPU > 65% trong nhiều interval → Add 2 | Phản ứng với tải tăng |
| Scale-in | CPU < 30% đủ lâu → Remove 1 | Giảm flapping |
| Scheduled | Tăng capacity trước 19:00, giảm sau 23:00 | Đón đầu flash sale |
| Cooldown | 300 giây ban đầu | Cần đo lại theo warmup thật |
| ALB health | GET `/ready` hoặc endpoint phù hợp | Chỉ cấp traffic khi app sẵn sàng |
| Scale-out hook | Bootstrap/readiness/warmup | Tránh backend nhận traffic sớm |
| Scale-in hook | Drain và hoàn tất công việc | Tránh mất request/job |
| Logs/alerts | SLS + CloudMonitor + activity notifications | Quan sát và điều tra |

**Không dùng bảng này làm chuẩn production mặc định.** Nếu 1 ECS chạy tối đa 150 RPS tại mức headroom, giờ cao điểm 1.000 RPS cần khoảng 7 ECS chưa tính dự phòng. Scheduled target 8 hoặc cap 12 cần kiểm chứng bằng thử tải và năng lực database.

## 15. Thực hành: tạo scaling group và kiểm tra scale-out/in

**Bối cảnh lab:** một API demo trên ECS, có ALB và VPC đã được phê duyệt sử dụng. Nhóm muốn kiểm tra Auto Scaling có thể tạo ECS đồng nhất, đưa ECS khỏe vào phục vụ và loại ECS theo rule.

**Điều kiện:** người học có quyền xem/tạo scaling group, ECS/launch template, vSwitch/security group, CloudMonitor và load balancer. **Tạo ECS phát sinh chi phí**; nếu chưa được cấp ngân sách hoặc quyền, chỉ làm phần thiết kế và phân tích data giả lập, không kích hoạt nhóm thực tế.

### Phần A — Kiểm kê đầu vào

| Thông số | Giá trị từ lab |
|---|---|
| Account / RAM role | … |
| Region / VPC ID | … |
| Hai vSwitch ID và zone | … |
| Security group / RAM role của ECS | … |
| ECS image / launch template version | … |
| ALB instance + server group | … |
| Ứng dụng và health check path | … |
| Quota ECS / số IP vSwitch còn trống | … |
| Ngân sách và giới hạn tài nguyên | … |

### Phần B — Tạo nhóm qua Console

1. Vào **Auto Scaling Console → Scaling Groups → Create Scaling Group**.
2. Chọn region/VPC và group type **ECS**.
3. Chọn nguồn cấu hình máy: **Scaling Configuration** hoặc **Launch Template**, bảo đảm image/instance spec/security group/RAM role/bootstrapping phù hợp.
4. Chọn vSwitch tại **nhiều zone**, xem trước các điều kiện tạo ECS.
5. Đặt min/max/desired theo ngân sách lab (ví dụ min 1, max 3, desired 1); không sao chép số production nếu lab chỉ có quota nhỏ.
6. Liên kết server group ALB/CLB theo loại được hỗ trợ, kiểm tra listener/backend port/health check.
7. Enable scaling group; đợi instance đạt trạng thái và xem activity history.
8. Nếu chỉ cần mô phỏng, dừng trước bước enable, ghi cấu hình đề xuất và rủi ro.

**Mẹo:** nếu Console yêu cầu cấu hình instance source sau khi tạo nhóm, hoàn tất bước tạo scaling configuration/launch template **trước khi mong đợi** nhóm tự tạo ECS.

### Phần C — Thêm rule và event-triggered task

Tạo hai **simple scaling rules** cho lab:

- `scale-out-plus-1`: thêm 1 ECS.
- `scale-in-minus-1`: bớt 1 ECS, không giảm dưới min.

Nếu có nguồn CloudMonitor metric từ workload lab, có thể tạo event-triggered task theo ngưỡng CPU có căn cứ; không cần tạo tải lớn lên môi trường chia sẻ. Dùng thao tác **manual execute rule** khi được phép để kiểm thử việc scale trước; sau đó mới bật automation.

### Phần D — Đọc hoạt động qua CLI (tùy chọn)

Nếu đã cấu hình Alibaba Cloud CLI bằng RAM role có quyền **chỉ đọc Auto Scaling** tương ứng, có thể kiểm tra:

~~~bash
# Ví dụ chạy với account lab; không dùng AccessKey hardcode.
aliyun ess DescribeScalingGroups --RegionId ap-southeast-1

# Dùng ScalingGroupId thực có trong kết quả trên.
aliyun ess DescribeScalingInstances \
  --RegionId ap-southeast-1 \
  --ScalingGroupId asg-example

aliyun ess DescribeScalingActivities \
  --RegionId ap-southeast-1 \
  --ScalingGroupId asg-example
~~~

`asg-example` là placeholder, **không** phải ID tồn tại. Tên/format tham số cần khớp phiên bản CLI và API hiện hành. Nếu không được cấp quyền CLI, xem **Scaling Activities** trong Console để hoàn thành kiểm chứng.

### Phần E — Kịch bản thử

| Test | Thực hiện | Kết quả mong đợi |
|---|---|---|
| **Baseline** | Enable group với desired=1 | Nhóm tạo ECS phù hợp và activity success |
| **Scale-out** | Execute `scale-out-plus-1` | Có 2 ECS nếu quota/inventory đáp ứng |
| **ALB health** | Kiểm tra nhóm backend | ECS mới chuyển Healthy khi app sẵn sàng |
| **Scale-in** | Execute `scale-in-minus-1` | Quay về 1 ECS, backend cũ được tháo an toàn |
| **Min guardrail** | Thử đánh giá rule giảm khi đang min | Không được giảm dưới min |
| **Max guardrail** | Đánh giá yêu cầu tăng vượt max | Không vượt max; có thể bị từ chối/giới hạn |
| **Bootstrap lỗi giả định** | Phân tích activity và log mẫu | Nhận biết timeout/readiness failure, không coi ECS Running là app Ready |
| **Budget** | Xem số instance-hours và tài nguyên còn tồn tại | Phát hiện phí disk/EIP/ALB nếu có |

Không thực hiện thử tải phá hoại, cưỡng bức dừng production instance hoặc thay đổi policy thật khi chưa được phê duyệt. **Sau lab**, dừng automation, hủy instance/tài nguyên tính phí đã tạo theo chính sách và xác nhận không còn disk/EIP/thông báo/Logstore gây chi phí không mong muốn.

### Phần F — Báo cáo kỹ thuật

Mẫu báo cáo cần có:

~~~text
Scaling Group: sg-orders-lab / ScalingGroupId=<thực tế>
Account / Region / VPC / Zones:
Image / Launch Template version:
Min / Max / Desired before test:
Rule + CloudMonitor metric:
Scale-out activity ID, status, elapsed time:
New ECS instance IDs + image version:
ALB backend health after scale-out:
Scale-in activity ID, instance selection, drain result:
Min/max guardrail result:
ECS instance-hours and remaining billable resources:
Observed issues + evidence:
Rollback/Cleanup:
~~~

**Tiêu chí đạt:** người học chứng minh được **nhóm có cấu hình nhất quán**, hoạt động tăng/giảm có **Activity ID** kiểm chứng, ALB chỉ nhận backend sẵn sàng, min/max được tôn trọng, scale-in không làm mất dữ liệu nghiệp vụ và chi phí lab được kiểm soát.

## 16. Sai lầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Bật Auto Scaling là tự biết khi nào ứng dụng cần thêm máy.” | Phải chọn metric, rule, min/max, template và kiểm thử. |
| “Desired=8 nghĩa là hiện đã có 8 ECS phục vụ.” | Desired là mục tiêu; cần xem trạng thái tạo máy và ALB health. |
| “CPU thấp nghĩa là ứng dụng không quá tải.” | Có thể nghẽn DB, network, thread pool hoặc queue dù CPU thấp. |
| “Cooldown chặn mọi loại scale.” | Chủ yếu chặn event-triggered scaling; manual/scheduled và thao tác khác có thể vẫn chạy. |
| “ECS Running nghĩa là backend Healthy.” | Startup/process và health check ứng dụng là hai lớp khác nhau. |
| “Scale-in chỉ tắt máy tạm nên dữ liệu local vẫn còn.” | Instance do nhóm quản lý có thể bị release cùng dữ liệu ephemeral. |
| “Hai ECS trong một zone đủ chịu lỗi zone.” | Cần nhiều zone và chính sách phân bổ phù hợp. |
| “Tăng max sẽ luôn tạo máy thành công.” | Quota, inventory, vSwitch IP, image, RAM role và billing có thể chặn. |
| “Thêm ECS luôn giúp latency giảm.” | Downstream DB/API, locks, queue và cache có thể là nút thắt. |
| “Auto Scaling miễn phí nên hệ thống co giãn miễn phí.” | ECS, disks, ALB, network, logging và các tài nguyên khác vẫn bị tính phí. |
| “Tắt nhóm là không còn hóa đơn.” | Tài nguyên còn chạy/giữ lại có thể vẫn bị tính phí; phải kiểm kê. |
| “ACK HPA giống ECS Auto Scaling.” | HPA điều chỉnh replica Pod; ECS scaling group điều chỉnh tài nguyên ECS. |

## 17. Câu hỏi tự đánh giá và bài tập phân tích

1. Một nhóm có min=2, max=10, desired=4; hai ECS vừa khởi động nhưng chưa vượt readiness. Bạn báo capacity hiện tại cho SRE theo chỉ số nào?
2. CPU trung bình chỉ 20% nhưng p95 latency tăng gấp ba; điều gì cần đo trước khi thêm ECS?
3. Hai vSwitch thuộc cùng một zone có mang lại dự phòng khi zone mất hoàn toàn không?
4. Vì sao không nên chạy database migration trực tiếp từ user data của mọi ECS mới?
5. Điểm khác nhau giữa scaling configuration, launch template và instance đang chạy là gì?
6. Một event-triggered rule scale-out vừa chạy xong, cooldown 300 giây. Scheduled task được phép chạy trong thời gian này không? Tại sao?
7. ECS `Running` nhưng ALB đánh dấu `Unhealthy`. Bạn ưu tiên kiểm tra những tầng nào?
8. Tại sao scale-in một worker xử lý queue có thể làm trùng job? Giải pháp là gì?
9. Nếu Spot capacity bị thu hồi trong flash sale, làm sao giữ SLA và tránh failover quá chậm?
10. Auto Scaling có thể giảm 50% instance-hours nhưng chỉ giảm 20% tổng hóa đơn. Tại sao?
11. Một scaling activity liên tục thất bại với lỗi insufficient stock ở zone A. Bạn điều chỉnh gì ngoài việc tăng max?
12. Nếu ứng dụng có kết nối WebSocket kéo dài, hãy thiết kế lifecycle hook và draining khi scale-in.

### Bài tập sizing

Giả sử benchmark cho thấy một ECS xử lý **180 RPS** ở p95 latency chấp nhận được và hệ thống muốn giữ **20% headroom**. Peak dự kiến là **900 RPS**, database chịu tối đa 1.200 RPS.

\[
R_{\mathrm{safe}} = 180\times 0.8 = 144\ \text{RPS}
\]

\[
N=\left\lceil 900/144\right\rceil=7
\]

Nếu thêm một instance dự phòng, số lượng lên **8 ECS**. Hãy đề xuất **min, max, desired**, kế hoạch multi-zone, lịch scale trước peak và giới hạn dự toán. Trình bày rõ vì sao max phải xét database capacity/connection limits và ngân sách, chứ không chỉ dựa trên 7 ECS tính toán.

## 18. Tài liệu Alibaba Cloud chính thức

Tham khảo khi triển khai thực tế; tên menu, API, hỗ trợ region/edition, quota, giá và đặc tính policy có thể thay đổi.

1. [What is Auto Scaling](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling): các khái niệm và khả năng dịch vụ.
2. [How Auto Scaling works](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/how-auto-scaling-works): quy trình quản lý capacity, health và trigger.
3. [Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): nguồn cấu hình instance, min/max, VPC/vSwitch và cooldown.
4. [Create and manage scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules): simple/step/target tracking/predictive rules và giới hạn.
5. [Event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-11): CloudMonitor system/custom metrics.
6. [Scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-8): hoạt động theo thời gian.
7. [Cooldown period](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/cooldown-period): phạm vi áp dụng cooldown và ngoại lệ.
8. [Lifecycle hooks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-10): scale-out/in pending, timeout và custom tasks.
9. [Manage lifecycle hooks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-lifecycle-hooks): tạo/sửa hook và kết nối SMQ/MNS.
10. [Scaling activities](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview): thực thi activity và trạng thái.
11. [Instance lifecycle in a scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-lifecycles): ECS tự tạo/thêm thủ công và tình huống release.
12. [Auto Scaling billing rules](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/billing-rules): dịch vụ miễn phí, tài nguyên liên quan tính phí.
13. [Auto Scaling quick reference](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/quick-reference): đối chiếu Console/API `DescribeScalingGroups`, `DescribeScalingActivities` và các thao tác liên quan.

**Tổng kết:** một **scaling group tốt** không chỉ tăng được số ECS. Nó phải có **mẫu máy nhất quán**, **giới hạn phù hợp**, **tín hiệu tải đáng tin**, **nhiều zone khi cần**, **health/readiness chính xác**, **scale-in an toàn**, **dashboard và audit rõ ràng**, cùng **ngân sách không vượt kiểm soát**. Nhóm vận hành cần đo lại khả năng xử lý và kiểm thử hoạt động scale thật trước khi dựa vào Auto Scaling để bảo vệ SLA.
