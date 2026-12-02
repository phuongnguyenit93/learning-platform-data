# Chọn cơ chế phân bổ instance qua nhiều Availability Zone trên Alibaba Cloud

> **Chương:** Co giãn và lựa chọn compute
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Phạm vi:** Tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Thực hành thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

Một ứng dụng Spring Boot phục vụ khách hàng bằng nhóm ECS ở Alibaba Cloud cần chịu được khi một Availability Zone (AZ) thiếu máy, mất kết nối hoặc tạm ngừng khả dụng. Chỉ chọn hai vSwitch ở hai AZ **chưa đủ**: nếu Auto Scaling ưu tiên một vSwitch trước, tất cả ECS có thể vẫn được tạo trong một AZ cho tới khi AZ đó hết hàng. Ngược lại, buộc chia đều tuyệt đối có thể khiến việc scale-out bị từ chối khi một AZ thiếu tài nguyên, mặc dù AZ khác vẫn có chỗ.

Vì thế, câu hỏi thực tế không phải “nên chọn hai hay ba AZ?”, mà là: **khi cần thêm hoặc bớt instance, Alibaba Cloud Auto Scaling (ESS) sẽ phân bổ chúng theo nguyên tắc nào, và nguyên tắc đó phù hợp ưu tiên sẵn sàng, năng lực cung ứng và chi phí đến đâu?**

Bài này tập trung vào **ECS-type scaling group trong VPC**, giải thích bốn chính sách `MultiAZPolicy` gồm `PRIORITY`, `BALANCE`, `COST_OPTIMIZED` và `COMPOSABLE`; cách kết hợp vSwitch, ALB, instance type, Spot và kiểm thử sự cố. Các giá trị về số lượng, CIDR, CPU và cấu hình lab đều là **ví dụ minh họa**, không phải dự đoán năng lực cấp phát hay giá thực tế của một AZ.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích khác biệt giữa **Region**, **Availability Zone**, **VPC**, **vSwitch**, **ECS instance**, **scaling group** và **ALB server group**.
2. Đọc đúng ý nghĩa của `MinSize`, `MaxSize`, `DesiredCapacity`, instance configuration/launch template và `MultiAZPolicy`.
3. Phân biệt cách phân bổ **Priority**, **Distribution Balancing**, **Cost Optimization** và **Custom Combination**, kể cả điều kiện áp dụng.
4. Giải thích hai chế độ `BalancedBestEffort` và `BalancedOnly`, vai trò của `AutoRebalance` và rủi ro thiếu hàng theo AZ.
5. Chọn chính sách cho ứng dụng ưu tiên **HA**, **khả năng cấp phát đủ máy** hoặc **chi phí**; trình bày được đánh đổi với Spot/preemptible instances.
6. Xây dựng scaling group trên nhiều vSwitch/AZ, kết nối với ALB và dịch vụ dữ liệu private, lập kế hoạch capacity khi một AZ lỗi.
7. Quan sát scale-out/scale-in, phân bố instance theo AZ, hành vi drain và rebalancing mà không nhầm “đủ tổng instance” với “dịch vụ khỏe”.
8. Viết bảng kiểm trước production, ma trận ALLOW/DENY/success-failure và phương án rollback an toàn.

## 2. Tình huống xuất phát: sáu ECS cho một API

Một đội triển khai API Spring Boot như sau:

- Khách hàng Internet truy cập HTTPS qua **Internet-facing Application Load Balancer (ALB)**.
- ALB gửi request tới ECS API trên cổng nội bộ `8080`.
- ECS được Auto Scaling quản lý, mỗi máy chạy cùng image/version ứng dụng và không lưu trạng thái phiên trong ổ cục bộ.
- Trạng thái bền vững nằm ở **RDS**, file ở **OSS**; session hoặc cache có thể chuyển sang sản phẩm lưu trữ dùng chung phù hợp.
- Nhóm dự định giữ **6 ECS** bình thường, có thể mở rộng đến **12 ECS** khi tăng tải.
- VPC có hai private vSwitch: `vsw-app-a` ở Zone A và `vsw-app-b` ở Zone B.

Khi tải bình thường, mục tiêu lý tưởng có thể là:

| Zone | Số ECS ban đầu | Công việc |
|---|---:|---|
| Zone A | 3 | API Spring Boot, health check OK |
| Zone B | 3 | API Spring Boot, health check OK |
| **Tổng** | **6** | Một ALB phân phối traffic sang hai Zone |

Tuy nhiên, kết quả **3 + 3 không tự xảy ra chỉ vì scaling group được gắn hai vSwitch**. Phải chọn chính sách phân bổ thích hợp. Nếu chọn **Priority** với vSwitch A đứng đầu, hệ thống có thể chọn **6 + 0** khi Zone A còn tài nguyên.

Đây là bài toán **bố trí capacity**. Một bài toán khác là **khi nào scale-out/scale-in** (do CPU, QPS, lịch, target tracking). Không được dùng hai khái niệm này thay nhau.

## 3. Nền tảng đa AZ và đường đi của một instance

### 3.1. Region, AZ, VPC và vSwitch

- **Region:** vị trí triển khai logic của các dịch vụ Alibaba Cloud; một Region có thể có nhiều Zone.
- **Availability Zone:** đơn vị hạ tầng độc lập ở mức được nhà cung cấp thiết kế. Phân bố nhiều AZ giảm phụ thuộc một vị trí, nhưng không có nghĩa mọi rủi ro cấp Region hoặc phụ thuộc chung đều biến mất.
- **VPC:** mạng ảo trong Region, có CIDR, route và các chính sách kết nối.
- **vSwitch:** mạng con thuộc **một AZ**; mọi ECS tạo trong vSwitch đó thuộc AZ của vSwitch.
- **Auto Scaling group (ESS):** nhóm logic quản lý số lượng ECS/ECI theo cấu hình và hoạt động scaling. Nhóm ECS trong VPC có thể chọn **nhiều vSwitch** của cùng VPC để tạo máy ở nhiều AZ.
- **Scaling configuration hoặc Launch Template:** định nghĩa loại ECS, image, disk, security group, RAM role và bootstrap cho **instance mới**.
- **Scaling policy (`MultiAZPolicy`):** quyết định cách ESS lựa chọn **AZ/vSwitch/instance type/cost** khi scaling. Không phải quy tắc xác định ngưỡng CPU.

Một scaling group ECS chỉ gắn với **một VPC**; các vSwitch do group chọn phải thuộc cùng VPC. VPC được chọn khi tạo group **không đổi được bằng thao tác sửa scaling group thông thường**, vì vậy cần quyết định đúng CIDR/Region/VPC trước.

### 3.2. Kiến trúc tham chiếu

```mermaid
flowchart TB
    Internet["Khách hàng Internet"] -->|"HTTPS :443"| ALB["ALB đa AZ\nListener + Health Check"]
    ESS["Auto Scaling Group ECS\nMin / Desired / Max\nMultiAZPolicy"] -.->|"Tạo / loại ECS"| A
    ESS -.->|"Tạo / loại ECS"| B
    subgraph VPC["VPC Region X"]
      subgraph AZA["Zone A"]
        A["vsw-app-a\nECS API A1, A2, A3"]
      end
      subgraph AZB["Zone B"]
        B["vsw-app-b\nECS API B1, B2, B3"]
      end
      DB["RDS HA / private endpoint"]
    end
    ALB -->|"Traffic tới backend khỏe"| A
    ALB -->|"Traffic tới backend khỏe"| B
    A --> DB
    B --> DB
    A --> OSS["OSS private + RAM role"]
    B --> OSS
```

Trong thực tế, ESS tạo ECS từ launch template/config, đăng ký hoặc gỡ ECS khỏi **ALB server group** nếu đã liên kết; ALB health check quyết định backend nào có thể nhận traffic. ESS và ALB có nhiệm vụ khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| ESS | Duy trì và thay đổi số lượng/capacity ECS, lựa chọn nguồn cấp phát theo policy |
| vSwitch/AZ | Xác định nơi instance có IP riêng và chạy về mặt hạ tầng |
| ALB | Phân phối request đến backend theo listener, server group và health |
| ECS | Chạy ứng dụng/agent, nhận traffic khi sẵn sàng |
| RDS/OSS | Cung cấp dữ liệu bền vững, không phụ thuộc ổ đĩa ECS bị loại |
| CloudMonitor | Đo CPU/QPS/metric; kích hoạt alarm/rule theo cấu hình |

**Lưu ý:** trải ECS hai AZ là một phần của khả năng chịu lỗi. ALB phải cấu hình nhiều Zone phù hợp, RDS cần HA/khôi phục riêng, ứng dụng phải stateless, và quy trình startup/registration/drain phải đúng. Không được kết luận “production HA” chỉ dựa trên số vSwitch.

## 4. Hai trục quyết định dễ bị nhầm

Có hai nhóm quyết định độc lập:

**Trục A — *Khi nào* thay đổi số instance?**

- `MinSize`: mức tối thiểu cần duy trì.
- `MaxSize`: giới hạn phía trên.
- `DesiredCapacity`: mục tiêu capacity/instance theo cấu hình khi tính năng này được bật.
- Scaling rule: simple, step, target tracking, predictive (tùy loại group).
- Trigger: scheduled task hoặc CloudMonitor event-triggered task.
- Cooldown, instance warmup, threshold và health check: điều tiết tốc độ/cách scale.

**Trục B — *Thêm/bớt instance ở đâu và loại nào?***

- Chọn **vSwitch nào** trong các AZ đã cấu hình.
- Chọn **instance type** nào trong các loại hợp lệ.
- Chọn **Spot/preemptible** hay **pay-as-you-go**.
- Khi scale-in, ưu tiên loại instance/Zone nào để giải phóng.
- Có cần chủ động **rebalance** khi AZ thiếu/dư machine?

`MultiAZPolicy` nằm ở **Trục B**. Một scaling group có thể có auto scaling trigger hoàn hảo nhưng vẫn tập trung ECS vào một AZ vì **Priority policy**. Ngược lại, chọn **BALANCE** không khiến group tự tăng số lượng khi CPU tăng nếu không có scaling rule/trigger hoặc DesiredCapacity phù hợp.

## 5. Bốn cơ chế phân bổ ECS qua nhiều AZ

Alibaba Cloud Auto Scaling cung cấp các chính sách sau với **ECS-type scaling group dùng VPC**:

| Chính sách console | API `MultiAZPolicy` | Cách chọn instance | Tình huống phù hợp |
|---|---|---|---|
| **Priority** | `PRIORITY` | Ưu tiên vSwitch theo thứ tự cấu hình, thiếu capacity mới thử vSwitch kế tiếp | Muốn ưu tiên một AZ vì dữ liệu, độ trễ hoặc quy hoạch có kiểm soát |
| **Distribution Balancing** | `BALANCE` | Tìm cách chia ECS đồng đều qua các AZ đã chọn, có mode fallback hoặc balanced-only | Stateless web/API ưu tiên tính sẵn sàng đa AZ |
| **Cost Optimization** | `COST_OPTIMIZED` | Ưu tiên loại máy có **đơn giá vCPU** thấp và/hoặc Spot theo cấu hình; scale-in thường bỏ máy đắt trước | Batch/stateless có thể chấp nhận biến động placement để giảm phí |
| **Custom Combination** | `COMPOSABLE` | Tùy chọn phối hợp chia AZ, tỷ lệ pay-as-you-go/Spot, thứ tự loại máy hoặc giá | Nhu cầu vừa HA vừa kiểm soát chi phí và mức nền capacity |

**Phạm vi:** cấu hình `MultiAZPolicy` được phép thay đổi cho **ECS + VPC**. Với **ECI-type scaling group**, chính sách mặc định là Priority và không áp dụng trực tiếp bộ tùy chỉnh như ECS. Nếu nhóm chạy ACK, không mặc định ESS policy này thay cho lịch trình Pod và ràng buộc topology của Kubernetes.

### 5.1. Một bảng lựa chọn nhanh

| Mục tiêu ưu tiên | Lựa chọn khởi đầu | Cần chấp nhận/kiểm soát |
|---|---|---|
| Phân bổ tương đối đều qua Zone và vẫn cố đạt tổng instance | `BALANCE` + `BalancedBestEffort` | Có lúc lệch Zone khi một bên không còn capacity |
| Muốn giữ tỷ lệ các Zone, không chấp nhận fallback lệch | `BALANCE` + `BalancedOnly` | Scale-out có thể không đạt Desired/Min khi Zone được chọn thiếu hàng |
| Chủ động phục hồi phân bổ sau lệch Zone | `BALANCE` + `BalancedOnly` + `AutoRebalance` (khi phù hợp) | Tăng hoạt động tạo/loại instance, cần kiểm capacity, disruption |
| Ưu tiên một Zone, Zone khác là dự phòng cấp phát | `PRIORITY` | Bình thường có thể dồn gần hết capacity vào Zone ưu tiên |
| Phần lớn workload rẻ và co giãn nhanh | `COST_OPTIMIZED` | Biến động giá, Spot reclaim, không bảo đảm cân bằng AZ |
| Baseline On-Demand + phần bổ sung Spot nhưng vẫn muốn AZ balance | `COMPOSABLE`, `AzBalance=true` và các tham số mix | Phức tạp hơn, cần thử rule, quota, instance types và cơ chế scale-in |

Đây là **quy tắc chọn thiết kế**, không phải bảo đảm kết quả cấp phát khi tài khoản hết quota, vSwitch hết IP, hoặc AZ thiếu stock.

## 6. Priority: phân bổ theo thứ tự vSwitch

Với `PRIORITY`, các vSwitch có thứ tự ưu tiên. Auto Scaling ưu tiên tạo ECS ở Zone của vSwitch đứng đầu; nếu không thể tạo do năng lực cung ứng/điều kiện khác, thử Zone tiếp theo.

Ví dụ:

```text
VPC: vpc-app
VSwitchIds.1 = vsw-app-a   (Zone A, ưu tiên 1)
VSwitchIds.2 = vsw-app-b   (Zone B, ưu tiên 2)
DesiredCapacity = 6
MultiAZPolicy = PRIORITY
```

Khi Zone A còn hàng và IP đủ, nhóm có thể đạt **6 ECS tại A, 0 ECS tại B**. Nếu Zone A không tạo thêm được, ESS có thể thử Zone B để đạt tổng capacity. Trường hợp “có hai vSwitch” không phải là điều kiện đủ để cân bằng.

### 6.1. Khi nào Priority có lý?

- Ứng dụng có độ trễ rất nhạy với tài nguyên ở một Zone nhất định, trong khi chấp nhận rủi ro dồn máy.
- Muốn chọn Zone ưu tiên trước vì chính sách đặt tài nguyên hoặc quy hoạch dung lượng.
- Workload không đặt yêu cầu **phân bổ đều** để chịu lỗi Zone, nhưng vẫn muốn có **lựa chọn cấp phát thứ hai** nếu Zone đầu thiếu hàng.

### 6.2. Vì sao không dùng Priority mặc định cho mọi API production?

Nếu cả sáu ECS nằm ở Zone A, lỗi Zone A có thể lấy đi **100% backend** cùng lúc. Khi đó ESS phải tạo instance tại B theo điều kiện còn tài nguyên, chạy bootstrap, vượt health check và đưa vào ALB; quá trình không xảy ra tức thì.

Trong hệ thống có yêu cầu chịu lỗi một Zone với RTO thấp, **Priority không phải cách đơn giản để bảo đảm phân tán sẵn**. Đừng hiểu fallback cấp phát của Priority là cơ chế disaster recovery đầy đủ.

## 7. Distribution Balancing: chia máy đều theo AZ

`BALANCE` hướng tới **phân bố ECS đều** qua các AZ gắn với scaling group. Với hai Zone và DesiredCapacity = 6, mục tiêu thông thường là **3 + 3**. Với ba Zone, DesiredCapacity = 8 có thể là **3 + 3 + 2** khi mọi Zone đều cấp phát thành công. Các con số thực tế phụ thuộc tồn kho, loại máy, IP, trạng thái scale, các instance có sẵn và chế độ balance.

### 7.1. BalancedBestEffort — ưu tiên đủ số instance

Chế độ `BalancedBestEffort` (*Best-effort Delivery*, mặc định của `BALANCE`):

- ESS tìm cách chia đều trước.
- Nếu không tạo được instance trong một Zone vì giới hạn tài nguyên, ESS **chuyển sang Zone khác** để cố đạt capacity yêu cầu.
- Kết quả có thể **lệch** so với mục tiêu 50/50; đổi lại có cơ hội tốt hơn để duy trì tổng số ECS.

Ví dụ group cần 6 ECS; Zone A tạm hết loại máy được phép, Zone B còn:

| Thời điểm | Zone A | Zone B | Diễn giải |
|---|---:|---:|---|
| Bình thường | 3 | 3 | Đã cân bằng |
| Cần thêm 2 và A không còn hàng | 3 | 5 | Hệ thống cố đạt tổng 8, chấp nhận lệch |
| A hồi phục | 3 | 5 | **Không mặc định** kết luận mọi máy sẽ tự chuyển về 4 + 4; cần xem policy/rebalance |

Nếu mục tiêu số máy quan trọng hơn tỷ lệ từng AZ, `BalancedBestEffort` thường là lựa chọn khởi đầu thực dụng cho API stateless.

### 7.2. BalancedOnly — ưu tiên ràng buộc cân bằng

Chế độ `BalancedOnly` quy định **không fallback sang Zone khác** khi việc cấp phát vào Zone cần thiết để giữ cân bằng bị thất bại.

Ví dụ nhóm có 3 ECS ở A và 3 ở B, muốn thêm 2; nếu không thể cấp ở A, nhóm có thể **không hoàn thành** scale-out dự kiến dù B còn hàng. Điều này tránh tăng lệch Zone chỉ để đạt số máy.

Đánh đổi:

| Tiêu chí | BalancedBestEffort | BalancedOnly |
|---|---|---|
| Ưu tiên hoàn thành tổng capacity | Cao hơn khi còn Zone khác | Có thể thấp khi một Zone bị thiếu hàng |
| Giữ đúng phân bố cân bằng | Mục tiêu best effort | Ràng buộc chặt hơn |
| Có thể fallback sang Zone khác | Có | Không |
| Thích hợp | Cần availability và đủ backend khi tải tăng | Yêu cầu placement rõ, chấp nhận fail scale-out |
| Rủi ro chính | Lệch Zone làm tăng blast radius | Thiếu instance dù tổng capacity các Zone còn đủ |

**Không gọi BalancedOnly là “bảo đảm HA”.** Nếu nhóm không tạo đủ máy, hiệu năng và khả năng chịu tải cũng có thể giảm. Bảo đảm SLA vẫn phải dựa trên năng lực dự phòng và kế hoạch ứng phó từng tình huống.

### 7.3. AutoRebalance và manual rebalance

Theo cấu hình API hiện hành, `AutoRebalance` có hiệu lực khi:

```text
MultiAZPolicy = BALANCE
BalanceMode = BalancedOnly
AutoRebalance = true
```

Khi Zone bị mất cân bằng, ESS có thể chủ động bố trí lại capacity; với `BalancedBestEffort`, không nên giả định bật một checkbox AutoRebalance sẽ có tác dụng giống như BalancedOnly. Đọc điều kiện hiệu lực tại tài liệu phiên bản hiện hành.

Nếu nhóm đã lệch rõ sau thiếu hàng, Alibaba Cloud có API **`RebalanceInstances`** (và tính năng rebalance trên console theo hỗ trợ) để thay ECS cũ bằng ECS mới ở Zone phù hợp. Quy tắc cần lưu ý:

- Group phải **Enabled**, dùng **VPC**, chọn **`BALANCE`**, có vSwitch ở **ít nhất hai AZ**.
- Rebalance **không phải** lệnh “di chuyển live ECS sang AZ khác” mà là tạo instance thay thế, sau đó giải phóng instance cũ.
- Một đợt rebalance có thể thay tối đa **20 ECS** theo giới hạn tài liệu; các tác vụ lớn phải chia phù hợp.
- Khi gần `MaxSize`, hệ thống có thể vượt `MaxSize` **tạm thời tối đa 10%** để tạo bản thay thế.
- Dù tài liệu mô tả tạo mới trước khi xóa cũ, **ứng dụng vẫn phải có health check, session draining và readiness thực tế**. Không mặc định không có lỗi người dùng nếu bootstrap hoặc data phụ thuộc Zone bị lỗi.

Vì rebalance thay server, hãy đặt **giới hạn biến động, quan sát ALB và cổng dữ liệu**, chạy ngoài giờ cao điểm nếu chưa kiểm chứng production.

## 8. Cost Optimization: ưu tiên giá thay vì vị trí cân bằng

`COST_OPTIMIZED` ưu tiên lựa chọn ECS theo **đơn giá vCPU** của các instance types có thể dùng. Với cấu hình hỗ trợ Spot/preemptible instances, hệ thống có thể tạo Spot trước, sau đó fallback pay-as-you-go nếu chính sách cho phép. Trong scale-in, máy có đơn giá vCPU cao có thể được loại trước.

Chính sách này chỉ có ý nghĩa rõ ràng khi scaling configuration cho phép **nhiều instance types** hoặc dùng **Spot instances**. Nếu chỉ có một loại ECS duy nhất, lợi thế tối ưu chọn loại máy rất hạn chế.

### 8.1. Spot/preemptible có rủi ro nào?

- Spot có thể bị **reclaim** khi giá/tồn kho/điều kiện dịch vụ thay đổi.
- Một Zone có giá rẻ nhưng thiếu hàng không phải nơi đặt workload luôn phải chạy.
- Nếu phần lớn baseline đặt ở Spot, nhiều ECS có thể bị thu hồi đồng thời hoặc không tạo bù kịp.
- Trước khi dùng Spot, ứng dụng phải stateless, có graceful shutdown, retry/idempotency và hệ thống hàng đợi hoặc dữ liệu bên ngoài instance.

Các tham số cần hiểu trong Cost Optimization:

| Cấu hình | Ý nghĩa |
|---|---|
| **Minimum Number of Pay-as-you-go Instances** / `OnDemandBaseCapacity` | Số ECS pay-as-you-go nền tối thiểu |
| **Percentage of Pay-as-you-go Instances** / `OnDemandPercentageAboveBaseCapacity` | Tỷ lệ On-Demand trên phần capacity vượt baseline |
| **Lowest Cost Instance Types** / `SpotInstancePools` | Số instance types giá thấp được cân nhắc/phân phối khi dùng nhiều loại |
| **Supplemental Spot Instances** / `SpotInstanceRemedy` | Thử tạo bổ sung trước thời điểm thu hồi dự kiến theo thông báo |
| **Use Pay-as-you-go to Supplement Spot** / `CompensateWithOnDemand` | Nếu Spot không sẵn, thử cấp On-Demand thay thế |
| **Replace Pay-as-you-go with Spot** | Tùy chọn thay instance On-Demand bổ sung bằng Spot khi điều kiện phù hợp |

**Lưu ý về giá:** “rẻ nhất theo vCPU” không đồng nghĩa “rẻ nhất theo request xử lý”. Máy có 4 vCPU nhưng RAM thiếu, ổ đĩa chậm hoặc network bottleneck có thể khiến chi phí trên mỗi request **cao hơn** máy đắt. Giá Spot thay đổi theo loại, Zone và thời điểm. Cần thử hiệu suất ứng dụng và dự toán từ giá đang áp dụng ở Region thực tế.

### 8.2. Khi nào nên ưu tiên COST_OPTIMIZED?

- Batch xử lý ảnh, tác vụ có queue và có thể retry.
- CI runner, workload ngắn hạn, analytics không có deadline quá chặt.
- API stateless có baseline ổn định trên pay-as-you-go và phần tăng thêm chấp nhận Spot, **nhưng phải hiểu rằng chính sách giá không tự đặt ưu tiên cân bằng AZ**.

Nếu mục tiêu “vừa giữ AZ balance chặt vừa giới hạn chi phí”, xem `COMPOSABLE` ở mục tiếp theo.

## 9. Custom Combination: phối hợp AZ balance và chi phí

`COMPOSABLE` là chế độ cho phép kết hợp:

- `AzBalance`: cân bằng capacity qua các AZ được chọn.
- `OnDemandBaseCapacity`: tối thiểu On-Demand.
- `OnDemandPercentageAboveBaseCapacity`: tỷ lệ On-Demand của phần vượt baseline.
- `AllocationStrategy`: chọn instance type theo **`priority`** hoặc **`lowestPrice`**.
- `SpotAllocationStrategy`: chiến lược riêng cho Spot nếu cấu hình hỗ trợ.
- `SpotInstancePools`: nhóm instance types giá thấp khi dùng chiến lược phù hợp.
- Các tùy chọn Spot bổ sung/thay thế theo API/console hỗ trợ.

Ví dụ yêu cầu cho một API: baseline **4 ECS pay-as-you-go** (2 AZ × 2), phần tăng thêm có thể là **50% On-Demand và 50% Spot**, phân bổ giữa Zone A/B.

```text
MultiAZPolicy = COMPOSABLE
AzBalance = true
OnDemandBaseCapacity = 4
OnDemandPercentageAboveBaseCapacity = 50
AllocationStrategy = priority
SpotAllocationStrategy = lowestPrice
```

**Đây là mô hình hoạch định, không phải cam kết tỷ lệ thực tế ở mọi thời điểm.** Vì Spot thiếu hàng và fallback, số máy On-Demand có thể tăng hơn tỷ lệ mục tiêu; cân bằng AZ còn phụ thuộc nguồn lực theo Zone.

Các tham số API có giá trị mặc định **khác nhau theo policy**, và bảng mô tả console không luôn trình bày cùng một giá trị mặc định như API. Ví dụ cần đối chiếu bản tài liệu API `ModifyScalingGroup` đang sử dụng thay vì sao chép một công thức duy nhất cho tất cả tài khoản.

### 9.1. Ưu và nhược điểm

**Lợi ích:** đặt baseline chắc chắn, dùng Spot ở phần co giãn, vẫn duy trì ý định phân bố qua nhiều AZ và linh hoạt khi một instance type khan hiếm.

**Chi phí vận hành:** nhiều tham số tương tác, khó dự đoán kết quả trong thiếu hàng; cần monitor thực tế theo AZ/Spot/On-Demand và kiểm thử từng kịch bản scale-in. Không bật mọi tùy chọn rồi cho rằng hệ thống tự có HA lẫn chi phí tối ưu.

## 10. Chuẩn bị vSwitch, instance types và mạng đúng cách

### 10.1. Ví dụ quy hoạch địa chỉ

VPC tham khảo `10.52.0.0/16` trong một Region có Zone A/B. Chỉ tạo nếu CIDR không xung đột với VPC, IDC, CEN và các mạng hiện hữu.

| Vai trò | AZ | vSwitch | CIDR | Trạng thái |
|---|---|---|---|---|
| Public ingress | A | `vsw-ingress-a` | `10.52.0.0/24` | ALB phù hợp loại mạng/Zone |
| Public ingress | B | `vsw-ingress-b` | `10.52.1.0/24` | ALB phù hợp loại mạng/Zone |
| Private application | A | `vsw-app-a` | `10.52.10.0/24` | ECS của scaling group |
| Private application | B | `vsw-app-b` | `10.52.11.0/24` | ECS của scaling group |
| Private data | A | `vsw-data-a` | `10.52.20.0/24` | RDS/dữ liệu theo khả năng dịch vụ |
| Private data | B | `vsw-data-b` | `10.52.21.0/24` | Data HA nếu dịch vụ hỗ trợ |

**Không chọn vSwitch ingress công khai làm nơi ECS backend** nếu chỉ cần nhận request từ ALB. Scaling group nên dùng `vsw-app-a` và `vsw-app-b` để các ECS mới có private IP và theo đúng SG của ứng dụng. Nếu vSwitch hết địa chỉ IP khả dụng, ESS cũng có thể thất bại dù Zone còn tồn kho loại máy.

### 10.2. Instance types và capacity pools

Một AZ không phải lúc nào cũng có mọi instance type:

- Cho phép **nhiều instance types tương đương** sau khi benchmark CPU/RAM/network để tăng xác suất scale-out.
- Không chọn máy chỉ theo tên family. Spring Boot có thể phụ thuộc throughput, heap, GC, băng thông, disk IOPS; cần đo latency và throughput thực.
- Instance type phải khả dụng trong **Zone của những vSwitch** và đúng image/disk/security requirements.
- Kiểm quota ECS, giới hạn scaling group, EIP, ENI/IP, RAM role và khả năng load balancer liên kết.
- Nếu dùng instance type có **weighted capacity**, cách đếm capacity có thể khác số lượng máy thật: một ECS loại lớn đóng góp nhiều đơn vị capacity. Phải đối chiếu ý nghĩa `MinSize/DesiredCapacity` theo weighted mode, tránh lấy “6 capacity units” thành “6 máy”.

Alibaba Cloud Auto Scaling có tài liệu API cho danh sách `VSwitchIds.N`: thường giới hạn **tối đa năm vSwitch** trong các API sử dụng tham số này; hãy kiểm phiên bản API và quota thực tế trước khi dùng. Mọi vSwitch vẫn phải thuộc **cùng VPC**.

### 10.3. Dữ liệu và phiên phải tách khỏi ECS

Một scaling group có thể tạo hoặc release ECS bất cứ lúc nào theo policy. Vì vậy:

- Lưu giao dịch trong **RDS/ApsaraDB**, truy cập qua private endpoint và whitelist/SG phù hợp.
- Lưu object ở **OSS** qua RAM instance role và endpoint phù hợp, không để AccessKey lâu dài trong AMI/image.
- Lưu session/cache dùng chung ở hệ thống phù hợp như Tair/Redis theo nhu cầu, không phụ thuộc `localhost`.
- Gửi application logs tới **SLS**; không chỉ lưu ở local disk ECS có thể bị release.
- Dùng startup script/image có version, health endpoint và thao tác deploy idempotent để ECS mới trở thành backend giống ECS cũ.
- Đặt secrets ở hệ thống bí mật được quản lý; không nhúng mật khẩu vào launch template/user-data.

Khi liên kết scaling group với một số loại cơ sở dữ liệu do ESS hỗ trợ, Auto Scaling có thể hỗ trợ **thêm private IP của instance mới vào database whitelist** theo giới hạn dịch vụ. Dù có tích hợp, vẫn phải kiểm whitelist hiệu lực, thời điểm cập nhật và quyền database. Không mở `0.0.0.0/0` cho RDS chỉ vì máy mới chưa kết nối được.

## 11. Thiết kế đủ capacity khi một AZ gặp sự cố

### 11.1. “3 + 3” không phải tự động chịu được mất một Zone

Giả sử ứng dụng cần **6 ECS cùng loại** để đạt SLO ở tải cao. Khi mọi thứ bình thường, `BALANCE` phân bổ 3 ECS ở A và 3 ở B. Nếu A mất hoàn toàn, chỉ còn 3 ECS ở B.

| Trạng thái | Zone A | Zone B | Còn lại | So với yêu cầu 6 ECS |
|---|---:|---:|---:|---|
| Bình thường | 3 | 3 | 6 | Đủ |
| Zone A lỗi, trước khi tạo bù | 0 | 3 | 3 | Thiếu 3 |
| ESS tạo thêm 3 ở B và app sẵn sàng | 0 | 6 | 6 | Đủ nếu B còn stock/IP/quota |
| B không còn loại máy phù hợp | 0 | 3–5 | 3–5 | Có thể vẫn thiếu |

**Hệ quả:** Distribution Balancing làm giảm rủi ro mất toàn bộ backend ở một AZ, nhưng **không bảo đảm đủ công suất ngay khi mất Zone**. Cần xác định RTO, sức chịu tải tạm thời, số máy nền, giới hạn scale-out và khả năng cấp phát dự phòng.

### 11.2. Hai chiến lược năng lực phục hồi

**Chiến lược A — Dư capacity thường trực (hot capacity):** nếu toàn bộ tải bắt buộc phục vụ ngay sau lỗi một AZ, mỗi AZ sống sót phải có capacity đủ gánh toàn bộ tải. Với hai Zone và yêu cầu tương đương 6 máy, ví dụ cần khoảng **6 ECS/Zone** (12 tổng) trước sự cố, chưa kể biên dự phòng/khác biệt instance type. Chi phí cao hơn nhưng phụ thuộc ít vào thời gian tạo máy.

**Chiến lược B — Co giãn sau lỗi (reactive recovery):** giữ 3 + 3 thường trực, khi một AZ lỗi tạo thêm ở Zone còn sống. Chi phí thường trực thấp hơn nhưng cần **thời gian khởi tạo, bootstrap, health check, ALB registration và dự trữ stock**. Nếu SLO cho phép giảm tạm thời hoặc hệ thống queue request, đây có thể là lựa chọn hợp lý.

**Khả năng có stock ở một AZ là bất định**; MaxSize = 12 không đặt trước 12 ECS. Nếu SLO nghiêm ngặt, cân nhắc capacity reservation hoặc chiến lược cấp phát khác theo dịch vụ và kinh phí thay vì tin rằng ESS sẽ luôn mua được máy đúng lúc.

### 11.3. Cân bằng với ba AZ

Nếu Region hỗ trợ ba AZ và workload cần chia nhỏ blast radius, một group có thể chọn vSwitch ở A/B/C. Với 9 ECS, mục tiêu phân bố là 3 + 3 + 3. Nếu mất A, còn 6/9 (~67%) trước scale-out.

Ba AZ có thể giảm tỷ lệ capacity mất khi lỗi một Zone so với 2 AZ, nhưng cũng có chi phí/cấu trúc khác: traffic giữa AZ, latency tới database, số vSwitch/IP pool, tính khả dụng của instance type theo Zone. Không chọn ba AZ nếu một Zone không hỗ trợ đủ loại máy hoặc phụ thuộc data vẫn nằm đơn AZ mà chưa có giải pháp.

### 11.4. Health check không thay capacity planning

ALB có thể ngừng gửi traffic vào backend unhealthy, ESS có thể tạo máy thay thế theo cấu hình, nhưng:

- Nếu **toàn bộ RDS** ở một Zone và không có HA, API ở Zone khác vẫn lỗi.
- Nếu **toàn bộ bootstrap** tải package từ một nơi hoặc DNS phụ thuộc single point of failure, máy mới có thể không khởi động.
- Nếu một Zone còn mạng nhưng không kết nối tới phụ thuộc data, ALB health check quá đơn giản có thể đánh dấu máy healthy dù request thực lỗi.
- Nếu scale-out chạy chậm hơn tốc độ tải tăng, group vẫn có thể thiếu capacity.

Phải thử ứng dụng end-to-end, không chỉ thấy ESS đã tạo instance `Running`.

## 12. Quy tắc scale-in và rebalancing an toàn

Scale-in không đơn giản là “xóa máy bất kỳ”. `MultiAZPolicy` ảnh hưởng Zone được chọn; **instance removing policy** tiếp tục quyết định instance cụ thể nào được loại.

Ví dụ với `BALANCE`, nếu Zone A có 5 ECS và Zone B có 3 ECS, scale-in thường ưu tiên loại từ Zone **nhiều ECS hơn** nhằm đưa phân bố về cân bằng. Với `COST_OPTIMIZED`, ưu tiên giảm chi phí có thể chọn loại máy đắt hơn. Sau khi chọn Zone/loại máy, cấu hình removing policy quyết định tiêu chí tiếp theo.

### 12.1. Chu trình scale-in đúng

1. CloudMonitor/event/rule yêu cầu giảm capacity.
2. ESS chọn instance theo MultiAZPolicy và instance removing policy.
3. Instance được rút khỏi ALB server group hoặc dừng nhận request theo cơ chế tích hợp và health/drain.
4. **Lifecycle hook** nếu có tạm dừng thao tác để ứng dụng xử lý in-flight request/job.
5. Application nhận tín hiệu shutdown, dừng nhận việc mới, hoàn thành công việc đang xử lý hoặc lưu checkpoint.
6. ESS release/recycle instance theo reclaim mode và chính sách thực tế.
7. Kiểm SLO và số backend healthy còn lại ở từng Zone.

Không giả định lifecycle hook hoạt động cho mọi thao tác **xóa/dừng instance trực tiếp bằng tay**; phải tuân theo cơ chế scale-in được thiết kế. Không cài session hoặc queue state độc quyền trên instance sẽ bị release.

### 12.2. Rebalance và graceful termination

Rebalance là hoạt động thay thế máy giữa các Zone. Trước production:

- Đặt độ sẵn sàng tối thiểu của backend, đủ buffer để tạo mới trước khi gỡ cũ.
- Giữ launch template và image có khả năng tạo **instance giống hệt về ứng dụng**.
- Kiểm data whitelist, secrets, DNS và metric agent ở Zone đích.
- Bật health check đường ứng dụng, không chỉ trạng thái ECS.
- Có lifecycle hook để drain kết nối, shutdown Spring Boot và hoàn thành background job.
- Kiểm khả năng ngừng/thu hồi Spot và tăng/giảm capacity bị trigger đồng thời.

**Độ cân bằng hình thức** (số ECS ở mỗi AZ gần bằng nhau) không hữu ích nếu máy vừa tạo ra chưa có readiness hoặc không kết nối được RDS.

## 13. Chọn policy theo kịch bản — cây quyết định

```mermaid
flowchart TD
    S["Chọn policy cho ECS group đa AZ"] --> H{"Phải phân bố đều\nkhi bình thường?"}
    H -->|"Không"| C{"Ưu tiên giá/Spot\nhơn vị trí?"}
    C -->|"Không, ưu tiên Zone cụ thể"| P["PRIORITY"]
    C -->|"Có"| CO["COST_OPTIMIZED"]
    H -->|"Có"| MIX{"Cần kết hợp Spot,\nOn-Demand baseline?"}
    MIX -->|"Có"| COM["COMPOSABLE\nAzBalance + capacity mix"]
    MIX -->|"Không"| B{"Khi 1 Zone hết hàng,\ncho phép fallback AZ khác?"}
    B -->|"Có"| BE["BALANCE\nBalancedBestEffort"]
    B -->|"Không"| BO["BALANCE\nBalancedOnly\ncân nhắc AutoRebalance"]
    P --> V["Kiểm quota, stock, RTO,\nALB/health và test failover"]
    CO --> V
    COM --> V
    BE --> V
    BO --> V
```

Cây quyết định hỗ trợ trao đổi trong nhóm, không thay yêu cầu nghiệp vụ. Ví dụ dịch vụ phải chịu lỗi Zone **ngay lập tức** có thể cần hot capacity dù đã chọn BALANCE. Nếu chi phí là ưu tiên cao nhưng hầu hết yêu cầu cần response ổn định, COMPOSABLE với baseline On-Demand có thể hợp lý hơn COST_OPTIMIZED toàn Spot.

### 13.1. Ma trận đánh đổi

| Tiêu chí | PRIORITY | BALANCE + BestEffort | BALANCE + Only | COST_OPTIMIZED | COMPOSABLE |
|---|---|---|---|---|---|
| Ý định chia đều theo AZ | Thấp | Cao nhưng không tuyệt đối | Cao, ràng buộc hơn | Không mặc định | Có nếu `AzBalance=true` |
| Khi Zone được ưu tiên thiếu stock | Thử Zone kế | Có thể fallback | Không fallback khi cần giữ balance | Chọn theo giá/availability | Theo các thành phần policy |
| Mức phức tạp | Thấp | Thấp–trung bình | Trung bình | Trung bình | Cao |
| Khả năng tối ưu Spot/giá | Không phải ưu tiên | Không phải ưu tiên | Không phải ưu tiên | Cao | Cao, có điều kiện |
| Rủi ro cần quản lý | Dồn Zone | Tạm lệch Zone | Không đạt desired capacity | Spot reclaim, placement lệch | Interaction policy, monitoring |
| Khuyến nghị điển hình | Zone ưu tiên | Web API HA thực dụng | Placement chặt | Batch/CI | API/worker pha trộn |

## 14. Lab 1 — Tạo scaling group ECS hai AZ với BALANCE

**Mục tiêu:** tạo 6 ECS API ở hai AZ, liên kết ALB và kiểm tra phân bố. Thực hành trong account/Region lab đã được duyệt; có chi phí ECS, disk, ALB, traffic, log và có thể RDS/OSS nếu tạo.

### 14.1. Chuẩn bị

- Region có ít nhất hai Zone hỗ trợ loại ECS cần dùng.
- VPC `10.52.0.0/16` hoặc VPC lab hợp lệ đã quy hoạch không trùng CIDR.
- `vsw-app-a` và `vsw-app-b` là hai **private vSwitch ở hai AZ khác nhau**, đủ IP.
- Một **ALB** với server group nội bộ phù hợp đã cấu hình listener/health check.
- RAM role và security group cho ECS API; các máy **không cần EIP** nếu chỉ phục vụ ALB.
- Launch Template/scaling configuration dùng image ECS hợp lệ, loại máy còn tồn kho ở **cả hai Zone**, hệ điều hành có môi trường Spring Boot.
- Quyền ESS/RAM và budget/cleanup plan đã được phê duyệt.

**Không sử dụng production RDS/password và không đổi policy của group đang chạy dịch vụ thật** để làm lab.

### 14.2. Bước 1 — Tạo launch template/scaling configuration

Chọn:

1. Linux image đã cài Java/runtime phù hợp, hoặc image có bootstrap idempotent.
2. Instance type có đủ vCPU/RAM cho Spring Boot; nên cho phép nhiều loại tương thích nếu giao diện hỗ trợ.
3. System disk theo yêu cầu OS/agent; dữ liệu bền vững không lưu độc nhất trên disk của ECS.
4. `sg-app-api` chỉ nhận port `8080` từ ALB/backend source hợp lệ, không mở public SSH.
5. RAM instance role tối thiểu để lấy secrets/OSS object khi cần.
6. User data chỉ chứa bootstrap **không có secrets**, dùng biến môi trường/secret manager trong quá trình khởi động.
7. CloudMonitor/SLS agent và health endpoint.

Ví dụ cấu trúc launch plan (để trao đổi cấu hình, **không phải JSON API đầy đủ**):

```yaml
application: spring-boot-orders-api
network:
  vpc: vpc-app-lab
  vSwitches:
    - vsw-app-a
    - vsw-app-b
  publicIpPerInstance: false
instance:
  candidateTypes:
    - ecs.example.family.small
    - ecs.example.family.medium
  image: <APPROVED_IMAGE_ID>
  securityGroup: <SG_APP_API_ID>
  ramRole: <APP_INSTANCE_ROLE>
runtime:
  port: 8080
  healthPath: /actuator/health/readiness
```

Hai tên instance type trong ví dụ là placeholder **không tồn tại như SKU để mua**; thay bằng loại ECS thực sự hỗ trợ trong Region/AZ, kiểm bằng console/capacity inquiry.

### 14.3. Bước 2 — Tạo scaling group

Mở **Auto Scaling console → Scaling Groups → Create Scaling Group**:

| Mục | Giá trị lab | Giải thích |
|---|---|---|
| Type | **ECS** | Policy nhiều AZ áp dụng cho ECS-type |
| Network Type | **VPC** | VPC cần dùng |
| VPC | `vpc-app-lab` | Không đổi VPC sau khi tạo |
| vSwitch | `vsw-app-a` và `vsw-app-b` | Phải ở hai AZ |
| Scaling Policy | **Distribution Balancing** | `MultiAZPolicy=BALANCE` |
| Balanced Mode | **Best-effort Delivery** | `BalanceMode=BalancedBestEffort` |
| MinSize | **4** | Không giảm dưới bốn ECS |
| DesiredCapacity | **6** nếu bật | Mục tiêu sáu ECS |
| MaxSize | **12** | Chừa không gian mở rộng |
| Health check | ECS và ALB nếu cấu hình hỗ trợ | Xác định backend bị lỗi |
| ALB server group | Group có health check HTTP `/actuator/health/readiness` | ESS đăng ký/rút ECS theo scaling |

Giá trị Min/Desired/Max chỉ phù hợp khi workload/chi phí lab cho phép sáu instance. Nếu ngân sách thấp, có thể dùng **Min=2, Desired=2, Max=4** để chứng minh chia 1 + 1 mà không giữ sáu máy.

### 14.4. Bước 3 — Enable và kiểm chứng nhóm

1. Tạo group và đảm bảo instance configuration/launch template đã hoạt động.
2. **Enable** scaling group: một group vừa tạo không tự scale nếu chưa được bật.
3. Chờ hoạt động tạo instance và ghi lại instance ID, AZ, vSwitch, trạng thái `InService`/`Healthy`.
4. Vào ALB server group xác minh backend được đăng ký và health check PASS.
5. Từ máy client, gọi ALB URL để kiểm request trả response phù hợp; không gọi trực tiếp private IP qua Internet.
6. Nếu một AZ thiếu stock, ghi kết quả thực tế và xem **Activity History/Scaling Activities** để biết ESS có fallback hay không.

**Quan sát cần đạt:** nếu hai Zone có đầy đủ inventory, sáu instance thường phân bố **3 + 3** dưới BALANCE. Nếu thực tế 4 + 2 hoặc 5 + 1, cần điều tra thay vì coi là đã đạt cân bằng chỉ vì tổng sáu ECS.

### 14.5. Bước 4 — Dùng scale-out nhỏ để kiểm chứng

Tạo một **Simple Scaling Rule** tăng capacity theo bước thích hợp (ví dụ +2) rồi thực thi trong lab, hoặc điều chỉnh DesiredCapacity từ 6 lên 8 khi feature cho phép.

Kỳ vọng khi cả hai AZ đủ tài nguyên: số ECS từ 3 + 3 sang khoảng **4 + 4**. Sau đó giảm về 6 và quan sát scale-in chọn instance trong từng Zone, ALB drain và trạng thái của Spring Boot.

**Không áp dụng cách đổi DesiredCapacity này cho production ngoài lịch/phê duyệt**, vì nó có thể tạo phí ECS mới hoặc release máy đang phục vụ traffic.

## 15. Lab 2 — So sánh BALANCE, PRIORITY và tình huống thiếu hàng

Để bài học có bằng chứng rõ, chia lab thành các kịch bản nhỏ trên group thử nghiệm:

| Thí nghiệm | Thao tác | Kết quả dự kiến |
|---|---|---|
| A: BALANCE đủ stock | Group 2 AZ, Desired=6, BestEffort | Ưu tiên 3 + 3 |
| B: PRIORITY | Đổi `MultiAZPolicy=PRIORITY`, vSwitch A ưu tiên | Lần cấp phát tiếp có thể tập trung vào A |
| C: BALANCE BestEffort thiếu A | Mô phỏng hoặc quan sát A không cấp được máy | Có thể fallback sang B để đạt capacity |
| D: BALANCE Only thiếu A | `BalancedOnly` | Không fallback chỉ để đạt tổng nếu làm mất cân bằng |
| E: Đã lệch Zone rồi hết thiếu hàng | Xem trạng thái và cân nhắc rebalance có kiểm soát | Không mặc định các ECS tự “di chuyển” |
| F: COST_OPTIMIZED, nhiều loại máy | Cho phép nhiều instance types hoặc Spot | Kiểm lựa chọn theo giá/tồn kho thực |
| G: COMPOSABLE + AzBalance | Baseline pay-as-you-go + Spot | Quan sát cả số máy theo Zone và mix billing |

Việc **cố tình làm cạn quota, chặn API hoặc gây thiếu hàng trên AZ thật** không phải phép thử an toàn. Với lab nhỏ, dùng **bảng mô phỏng tình huống** hoặc quan sát trường hợp thiếu hàng đã xảy ra tự nhiên; chỉ thử lỗi thật trên môi trường được phê duyệt và có giới hạn chi phí.

### 15.1. Đổi policy bằng console và API minh họa

Tại **Scaling Groups → Edit → Scaling Policy**, có thể chuyển policy khi không xung đột hoạt động scaling và đáp ứng điều kiện ESS. Đổi policy thường ảnh hưởng **những hoạt động scale sau đó**; không xem đó là lệnh bắt buộc di chuyển toàn bộ máy hiện có ngay lập tức.

Ví dụ với Alibaba Cloud CLI (đã cài, cấu hình RAM credentials tạm và Region hợp lệ):

```bash
# CLI minh họa: thay region, scaling group ID và profile thực tế
aliyun ess ModifyScalingGroup \
  --RegionId ap-southeast-1 \
  --ScalingGroupId asg-example-lab \
  --MultiAZPolicy BALANCE \
  --BalanceMode BalancedBestEffort \
  --profile lab-ess
```

Các ID mang tiền tố `asg-example-lab` chỉ là placeholder; không thể gọi nguyên xi. CLI/SDK có thể yêu cầu hình thức tham số/endpoint khác theo phiên bản. Với `AutoRebalance`, chỉ đặt khi dùng mode hỗ trợ và đã hiểu tác động thay thế ECS.

Tương đương **tham số API mức ý tưởng** (không phải một JSON request API chuẩn):

```json
{
  "RegionId": "ap-southeast-1",
  "ScalingGroupId": "asg-REPLACE_WITH_REAL_ID",
  "MultiAZPolicy": "BALANCE",
  "BalanceMode": "BalancedBestEffort"
}
```

Hãy dùng tài liệu `ModifyScalingGroup` phiên bản phù hợp; kiểm HTTP status, RequestId và **DescribeScalingGroups** sau khi sửa. Với yêu cầu chặt chẽ, tạo kế hoạch thay đổi/rollback trước khi thực thi.

### 15.2. Quan sát qua API/console

- **DescribeScalingGroups**: xem `MultiAZPolicy`, `VSwitchIds`, `MinSize`, `MaxSize`, `DesiredCapacity`, `BalanceMode`.
- **DescribeScalingInstances**: liệt kê ECS thuộc group; kết hợp ECS describe để biết AZ, vSwitch, loại máy và lifecycle status.
- **DescribeScalingActivities**: xem tạo/loại máy thành công, thất bại, lý do cấp phát.
- **ALB server group health**: kiểm từng backend ở Zone A/B thực sự xử lý được request.
- **RebalanceInstances**: chỉ sử dụng nếu group phù hợp và đã lên phương án thay thế máy.

Đừng chỉ dựa vào một biểu đồ tổng instance; bảng báo cáo phải hiển thị **số instance theo AZ, theo billing type và theo trạng thái ready**.

## 16. Ma trận kiểm thử trước production

| Test | Điều kiện | Điều cần chứng minh |
|---|---|---|
| T1 | Group dùng hai vSwitch **cùng AZ** | Không thể chứng minh HA đa AZ dù có hai vSwitch |
| T2 | Group dùng hai vSwitch **khác AZ**, `PRIORITY` | Có thể dồn instance vào Zone ưu tiên |
| T3 | `BALANCE/BestEffort`, đủ quota/stock | Phân bố gần đều theo Zone |
| T4 | `BALANCE/BestEffort`, Zone A không cấp thêm | ESS có thể fallback sang B |
| T5 | `BALANCE/BalancedOnly`, Zone A thiếu hàng | Scale-out có thể không hoàn thành dù B còn tài nguyên |
| T6 | Group đã lệch Zone, kích hoạt/manual rebalance hợp lệ | Tạo ECS thay thế, rồi release ECS cũ theo điều kiện |
| T7 | Desired=6, 3 + 3; backend Zone A không healthy | ALB chỉ gửi tới backend healthy ở B, capacity thực giảm |
| T8 | ALB health check sai path/port | ECS có thể Running nhưng không Ready/Healthy cho user traffic |
| T9 | Launch template mới thiếu RAM role/secret | ECS tạo được nhưng API startup lỗi; cần điều tra readiness |
| T10 | Chọn một instance type bị thiếu stock | Thử các instance types khác nếu đã cấu hình tương thích |
| T11 | Spot instance bị reclamation trong lab được phép | Không mất dữ liệu bền vững, task retry/drain |
| T12 | Hạ DesiredCapacity từ 8 xuống 6 | Instance removing policy, Zone và connection drain đúng |
| T13 | ECS mới có IP riêng khác trước | RDS whitelist/SG vẫn cho phép đúng, ứng dụng kết nối được |
| T14 | ECS mới nằm ở private vSwitch | Không có public IP và không mở SSH công khai |
| T15 | Thay policy nhưng không trigger scaling | Không giả định instance hiện có lập tức chuyển Zone |
| T16 | Quota/stock/IP vSwitch không đủ | Activity log nêu lỗi, có cảnh báo và kế hoạch khắc phục |

**Không cần cố ý tắt một AZ hoặc làm quá tải production** để đánh dấu T4–T7. Có thể dùng instance lab, mock/test API có kiểm soát hoặc phân tích activity history từ sự kiện đã có. Chỉ thực hiện thử failover gây gián đoạn khi được phê duyệt, có cửa sổ bảo trì và rollback.

### 16.1. Ghi kết quả có ý nghĩa

```text
Region/VPC: [Region lab]/vpc-app-lab
AZ/vSwitch: A/vsw-app-a, B/vsw-app-b
Scaling group: [ID chỉ dùng trong nội bộ]
MultiAZPolicy: BALANCE
BalanceMode: BalancedBestEffort
Capacity: Min=4, Desired=6, Max=12
Instance types: [các type đã xác minh còn bán]
Distribution: A=3, B=3
Ready backends: A=3, B=3
OnDemand/Spot: [đếm thực tế]
ALB health: 6/6 healthy
Scale-out +2: A=4, B=4 (nếu cấp phát đủ)
Scale-in -2: phân bố sau khi drain
Thất bại: error code / AZ / quota / vSwitch IP / instance type
Rollback: policy và capacity cũ / launch template version cũ
```

Không ghi AccessKey, STS tokens, mật khẩu RDS, secrets hoặc thông tin nhạy cảm của khách hàng vào báo cáo lab.

## 17. Troubleshooting: vì sao đã chọn đa AZ nhưng vẫn lỗi?

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng xử lý |
|---|---|---|
| Tất cả ECS tập trung ở một AZ | Group đang dùng `PRIORITY` hoặc hai vSwitch thuộc cùng Zone | Kiểm `MultiAZPolicy` và AZ từng vSwitch; đổi policy phù hợp |
| `BALANCE` nhưng đếm A/B lệch | Thiếu stock, vSwitch hết IP, instance cũ, BestEffort fallback | Kiểm scaling activities, inventory/quota, cân nhắc rebalance |
| `BalancedOnly` không tăng đến Desired | Zone mục tiêu thiếu instance type/IP/quota, mode không fallback | Bổ sung type, IP/quota hoặc cân nhắc BestEffort theo SLO |
| Đã chuyển policy nhưng máy cũ vẫn ở Zone A | Policy tác động future scaling, không tự chuyển máy | Thiết kế scale/rebalance hợp lệ, tránh xóa tay |
| ESS báo đủ 6 nhưng ALB chỉ healthy 3 | Bootstrap lỗi, SG cổng 8080, readiness fail, RDS không tới được | Xem ALB health, ECS logs, user-data, SG/RDS whitelist |
| Instance mới không nhận traffic | Chưa liên kết ALB server group hoặc health check chưa PASS | Kiểm group association, instance registration, health |
| AZ B không cấp được máy dù quota ECS còn | Thiếu type/stock tại B, ENI/vSwitch IP, disk/image constraints | Kiểm quota theo loại và stock/instance type/Zone |
| COST_OPTIMIZED tạo nhiều On-Demand hơn dự kiến | Spot thiếu hàng, fallback được bật | Kiểm `CompensateWithOnDemand`, billing mix, chi phí |
| Spot bị reclaim khiến throughput giảm | Không có baseline, warmup chậm, thiếu loại máy thay thế | Tăng On-Demand baseline, nhiều type, retry/queue |
| Scale-in làm mất request đang xử lý | Chưa drain/lifecycle hook, shutdown đột ngột | Graceful shutdown và hook, SLO/timeout đúng |
| Spring Boot startup thất bại sau scale-out | Launch template image/secret/role/port sai | Test bootstrap trên ECS độc lập, dùng version đã duyệt |
| Không thay đổi capacity dù alarm CPU vượt ngưỡng | Group chưa enable, rule/trigger chưa gắn, cooldown, metric sai | Xem group lifecycle, rule history và CloudMonitor |
| Scale-out liên tục rồi scale-in ngay | Ngưỡng quá nhạy, cooldown/warmup không phù hợp | Tuning threshold, step size, cooldown và đánh giá QPS |
| Chi phí cao sau bật multi-AZ | Giữ hot capacity nhiều hơn, cross-AZ traffic, Spot fallback, log | Kiểm Cost Center, instance hours, ALB/RDS/network |
| Lỗi RDS chỉ từ Zone B | Network route, whitelist, SG/NACL, private endpoint | Kiểm đường dữ liệu của từng Zone riêng |
| Không thể chạy rebalance | Policy không đúng `BALANCE`, ít AZ, group disabled, phân bố chưa đủ lệch | Đối chiếu prerequisites RebalanceInstances |

**Trình tự chẩn đoán:** (1) chính sách và target capacity → (2) AZ/vSwitch đúng → (3) quota/stock/IP → (4) scaling activity/result → (5) ALB registration/health → (6) ứng dụng/data/RAM → (7) chi phí và báo động. Một lỗi ALB HTTP 503 không thể sửa chỉ bằng cách đổi `PRIORITY` sang `BALANCE`.

## 18. Giám sát, bảo mật và tối ưu chi phí

### 18.1. Dashboard nên hiển thị gì?

| Nhóm metric | Dữ liệu | Ý nghĩa |
|---|---|---|
| **Capacity theo AZ** | Active/InService ECS count và weighted capacity ở A/B/C | Đo sự lệch Zone theo policy |
| **Healthy backend theo AZ** | ALB health status, response rate, p95/p99 latency | Biết capacity **phục vụ được**, không chỉ `Running` |
| **Scaling activity** | Success/failure, reason code, time-to-ready | Phát hiện thiếu stock/quota hoặc bootstrap |
| **Workload** | CPU, memory, requests/second, ALB QPS/backend | Scale theo tải thực |
| **Availability** | 5xx, error budget, timeout, DB connection failures | SLO của ứng dụng |
| **Spot mix** | On-Demand vs Spot, reclaim events, price pool | Biết rủi ro và fallback cost |
| **Network** | Inter-AZ traffic, NAT/ALB bandwidth, egress | Tránh tiết kiệm ECS nhưng tăng phí traffic |
| **Security** | SG changes, RAM grants, launch template version, Cloud Assistant logs | Kiểm soát quyền và nguồn image |

Thiết lập cảnh báo khi **zone distribution quá lệch**, hoạt động scale-out thất bại, instance ready thấp hơn ngưỡng cần thiết, ALB healthy backends quá ít, Spot reclaim bất thường hoặc chi phí dự kiến vượt budget. Khi giới hạn khả năng cấp phát do lỗi kéo dài, group có thể bị ngừng auto scaling theo cơ chế sản phẩm; cần có cảnh báo chủ động thay vì đợi autoscaler mãi mãi.

### 18.2. Bảo mật và tính nhất quán của các instance mới

- **RAM:** pipeline/operator chỉ được thay group, policy, launch template và ALB theo scope được duyệt. Cẩn trọng với quyền tạo/release ECS và gọi lifecycle hook.
- **Image và patches:** dùng image version được kiểm soát. Đổi launch template không tự cập nhật ECS đang chạy; cần rolling replacement có kế hoạch.
- **Security Group:** tất cả ECS mới thừa hưởng policy hẹp, chỉ nhận từ ALB/private source hợp lệ, không có EIP tràn lan.
- **Secrets:** lấy từ hệ quản lý secret; instance RAM role cấp STS tạm thời, không hardcode AccessKey trong launch template/user-data.
- **Dữ liệu:** backup/HA RDS, OSS private và logging tập trung; không lưu duy nhất state trên ECS có thể release.
- **Audit:** dùng ActionTrail, scaling activities và nhật ký thao tác cấu hình; rà soát việc ai đổi `MultiAZPolicy`, `DesiredCapacity` hoặc `MaxSize`.

### 18.3. Kiểm soát chi phí

Auto Scaling giúp điều chỉnh chi phí bằng số máy thực sự chạy, nhưng một kiến trúc đa AZ có thể có thêm:

- **ECS compute/disk/IOPS**, khác nhau theo instance type/Zone/billing.
- **ALB và traffic**: hệ thống cân bằng tải và băng thông, health checks.
- **Dữ liệu giữa AZ và Region**: phí/độ trễ có thể ảnh hưởng tổng chi phí.
- **NAT/EIP** nếu instance private cần outbound.
- **RDS HA**, OSS, backup, CloudMonitor/SLS, snapshots.
- **Spot fallback sang On-Demand**, khiến chi phí tăng khi Spot không còn hàng.
- **Hot standby capacity** để chịu lỗi Zone ngay lập tức: các máy dự phòng vẫn có chi phí.

Để tối ưu, xác định ba con số: **chi phí nền** khi tải bình thường, **chi phí đỉnh** khi scale-out, và **chi phí phục hồi** khi mất một AZ. Không chỉ so sánh đơn giá ECS; cần tính cost per successful request và tác động đến SLO.

## 19. Bài thực hành tổng hợp — chọn chính sách có lập luận

**Tình huống:** một nền tảng học trực tuyến dùng Spring Boot ở ECS, người học truy cập qua ALB, thông tin khóa học nằm tại RDS và video/tài liệu tại OSS. Lưu lượng bình thường tương đương 4 ECS, cao điểm cần 10 ECS. Công ty có hai Zone, muốn chịu lỗi Zone tốt nhưng có ngân sách hữu hạn.

### Nhiệm vụ

1. Phác thảo kiến trúc một Region, một VPC, hai vSwitch application ở hai AZ, ALB và RDS/OSS.
2. Xác định **RTO/RPO/SLO**, nhu cầu capacity bình thường/đỉnh và mức giảm tải chấp nhận được khi một AZ lỗi.
3. Chọn giữa:
   - `BALANCE + BalancedBestEffort` và 4 ECS On-Demand nền.
   - `BALANCE + BalancedOnly` nếu ràng buộc phân bổ phải giữ, chấp nhận khó scale-out.
   - `COMPOSABLE + AzBalance=true` và phần tăng thêm là hỗn hợp Spot/On-Demand.
4. Giải thích vì sao `PRIORITY` có thể không phù hợp nếu mục tiêu không mất cả backend vì lỗi một Zone.
5. Thiết kế ít nhất hai instance types tương thích và các quota/stock checks trước deploy.
6. Cấu hình group Min/Desired/Max, server group ALB, health check, cooldown/warmup và graceful scale-in.
7. Tạo bảng test T1–T16; xác định test nào chỉ mô phỏng thay vì gây thiếu hàng thật.
8. Quan sát phân bổ theo AZ, Spot/On-Demand, time-to-ready và số healthy ALB backend.
9. Mô tả chiến lược khi Zone A lỗi: có đủ hot capacity ở B hay chờ scale-out, cần bao lâu và hậu quả với SLO.
10. Tính khoảng chi phí nền/đỉnh/khôi phục bằng đơn giá thực ở Region, gồm ECS, ALB và network.
11. Lập phương án rollback: policy cũ, DesiredCapacity cũ, launch template version, tạm dừng scaling rules gây xung đột và cảnh báo.
12. Viết kết luận chọn policy rõ ràng dựa trên HA, khả năng tạo máy, Spot risk và chi phí — không chỉ dựa vào sở thích cá nhân.

### Ví dụ bảng đánh giá

| Tiêu chí (trọng số nhóm tự định) | BALANCE BestEffort | BALANCE Only | COST_OPTIMIZED | COMPOSABLE |
|---|---|---|---|---|
| Giữ nhiều AZ trong trạng thái bình thường | Tốt | Tốt | Không mặc định | Tốt nếu AzBalance |
| Khi một AZ hết hàng | Có fallback | Không fallback | Tùy stock/giá | Tùy kết hợp |
| Chặn nguy cơ mất capacity vì Spot | Dễ hơn nếu toàn On-Demand | Dễ hơn nếu toàn On-Demand | Cần baseline | Có thể đặt baseline |
| Quản trị/giải thích | Dễ | Trung bình | Trung bình | Phức tạp |
| Phù hợp API không lưu state | Cao | Tùy SLA | Tùy Spot risk | Cao nếu cấu hình và test tốt |

**Tiêu chí đạt:** trình bày được ảnh hưởng của từng policy đến placement, demo scaling group ít nhất hai AZ, biết kiểm quota/stock, có test scale-in/ALB/DB, có phương án RTO và có dự toán thực tế.

### Câu hỏi tự kiểm tra

1. **Đặt hai vSwitch ở hai AZ có tự khiến ESS tạo 50/50 instance không?** Không. Default `PRIORITY` có thể dồn vào vSwitch đầu.
2. **Policy nào phân bố đều ở trạng thái bình thường?** `BALANCE`, hoặc `COMPOSABLE` với `AzBalance=true`, khi điều kiện cấp phát đủ.
3. **`BalancedBestEffort` khác `BalancedOnly` ở đâu?** BestEffort fallback sang Zone khác khi thiếu hàng; Only không fallback chỉ để đạt tổng capacity.
4. **Có thể bật AutoRebalance tùy ý với mọi BalanceMode?** Không. API nêu `AutoRebalance` có hiệu lực khi `BalanceMode=BalancedOnly`.
5. **`COST_OPTIMIZED` có đồng nghĩa cân bằng AZ không?** Không; nó ưu tiên giá/Spot theo cấu hình.
6. **`COMPOSABLE` được dùng khi nào?** Khi cần phối hợp zone balancing, baseline On-Demand và chi phí/Spot, chấp nhận cấu hình phức tạp.
7. **Mất một AZ trong nhóm 3 + 3 thì còn đủ capacity cho workload cần 6 ECS không?** Không; còn khoảng ba ECS trước khi cấp phát bù.
8. **Group `Running` sáu instance có chứng minh người dùng được phục vụ tốt?** Không; phải xem readiness và ALB healthy backends, kết nối RDS/OSS.
9. **Rebalance có chuyển một instance ECS đang chạy sang Zone khác tại chỗ không?** Không; tạo instance mới rồi thay instance cũ theo quy trình.
10. **Spot instance có phù hợp cho database chính không?** Thường không cho dữ liệu có trạng thái bền vững; dùng dịch vụ data HA và chọn Spot cho compute có khả năng mất máy.
11. **Đổi MultiAZPolicy có lập tức chuyển toàn bộ máy hiện hữu theo policy mới không?** Không được giả định; xem scaling activity và rebalance có kiểm soát.
12. **Mức phí nào dễ bị bỏ sót khi trải ECS nhiều AZ?** Cross-AZ data traffic, ALB/NAT/EIP, logs và capacity dự phòng ngoài compute.

## 20. Tài liệu chính thức Alibaba Cloud

Các liên kết dưới đây là tài liệu sản phẩm chính về **Auto Scaling (ESS) cho ECS-type scaling group trong VPC**. Các giới hạn, giá và tên thao tác console có thể khác theo Region, account và phiên bản API, nên kiểm tra lại trước khi cấu hình production.

1. [Auto Scaling — Scaling policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy): định nghĩa `PRIORITY`, `BALANCE`, `COST_OPTIMIZED`, `COMPOSABLE`; `BalanceMode` và `AutoRebalance`.
2. [Auto Scaling — Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): VPC/vSwitch, Min/Max/Desired, launch template/config và ALB association.
3. [Auto Scaling API — ModifyScalingGroup](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-modifyscalinggroup): giá trị `MultiAZPolicy` và các tham số kết hợp, InstanceWeights, Spot.
4. [Auto Scaling API — CreateScalingGroup](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-createscalinggroup): tạo nhóm, `VSwitchIds.N` và thuộc tính multi-AZ.
5. [Auto Scaling — Rebalance ECS instances](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/rebalance-the-distribution-of-ecs-instances): điều kiện và lưu ý rebalance theo Zone.
6. [Auto Scaling API — RebalanceInstances](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2022-02-22-rebalanceinstances.md): tạo mới trước khi giải phóng, giới hạn một lần và MaxSize tạm thời.
7. [Auto Scaling — Use Auto Scaling to manage ALB backends](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-a-scaling-group-to-scale-an-alb-instance): tích hợp ALB server group và scaling activities.
8. [Auto Scaling — Configure scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules): simple/step/target tracking/predictive, metric CPU và QPS backend.
9. [Auto Scaling — Graceful scale-in guide](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/scale-in-guide): instance removing policy, lifecycle hook và drain.
10. [Auto Scaling — Functional and quantity limits](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/limits): stateless workload, quota, ALB/RDS associations.
11. [Auto Scaling — Select multiple instance types and AZs for cost efficiency](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/reduce-costs-through-scaling-strategies): instance diversity, Spot và tối ưu nguồn lực.
12. [Auto Scaling — Configure event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-event-triggered-tasks): CloudMonitor alarm và tự động scale theo metric.
13. [Auto Scaling — Scale-in instance selection](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/configure-a-combination-policy-for-removing-instances): kết hợp multi-AZ và instance removing policy.

**Ghi nhớ:** **nhiều AZ không tự tạo cân bằng**; `MultiAZPolicy` quyết định *nơi* và *loại* ECS được tạo, còn scaling rule quyết định *khi nào* điều chỉnh capacity. Với web/API stateless, `BALANCE + BalancedBestEffort` thường là điểm khởi đầu có tính thực dụng, nhưng vẫn cần ALB, data HA, health check, graceful scale-in và kế hoạch đủ capacity khi mất một Zone. Khi yêu cầu thay đổi, chọn lại policy bằng **bằng chứng từ thử nghiệm và SLO/chi phí**, không dựa vào tên “balanced” hoặc “optimized” đơn lẻ.
