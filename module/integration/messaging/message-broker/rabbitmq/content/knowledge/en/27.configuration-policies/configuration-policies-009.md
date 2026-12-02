# Cấu hình alarm bộ nhớ, dung lượng đĩa theo môi trường trong RabbitMQ

## Mục tiêu bài học

Khi xây dựng hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, publisher có thể tạo message nhanh hơn consumer xử lý. Queue tích lũy dữ liệu, quorum queue/stream ghi nhiều xuống đĩa, connection và channel sử dụng thêm RAM. Nếu node cạn bộ nhớ hoặc không còn chỗ ghi dữ liệu, broker có nguy cơ ngừng hoạt động. **Memory alarm** và **disk alarm** là cơ chế chủ động giảm tốc publisher khi node tiến gần đến ngưỡng tài nguyên nguy hiểm.

Bài này thuộc chương **Cấu hình và chính sách** của module RabbitMQ, tập trung vào cách thiết lập và vận hành hai alarm phù hợp với **development**, **staging**, **production trên VM/bare metal** và **production trong Docker/Kubernetes**. Kết thúc bài, bạn cần có thể:

1. Giải thích điều kiện kích hoạt, phạm vi ảnh hưởng và cách RabbitMQ tự gỡ resource alarm.
2. Phân biệt memory watermark **relative/absolute** với disk free limit **absolute/relative**.
3. Tính ngưỡng minh họa từ giới hạn RAM, dung lượng phân vùng và tốc độ ghi thực tế; chọn giá trị phù hợp từng môi trường.
4. Cấu hình qua `rabbitmq.conf`, thay đổi tạm thời qua `rabbitmqctl` và xác minh bằng `rabbitmq-diagnostics`.
5. Thiết kế giám sát, xử lý blocked publisher và quy trình ứng phó khi alarm xuất hiện trên cluster.

> **Phạm vi:** Bài học sử dụng cấu hình RabbitMQ 4.x hiện hành. Một số giá trị mặc định khác giữa các phiên bản cũ; luôn kiểm tra bản RabbitMQ đang triển khai. Các con số sizing dưới đây là **ví dụ có giả định**, không phải cấu hình bắt buộc cho mọi hệ thống.

## 1. Alarm vận hành như thế nào?

### 1.1. Điều kiện kích hoạt

| Cơ chế | Khi nào kích hoạt? | Ý nghĩa ngưỡng | Rủi ro cần phòng tránh |
| --- | --- | --- | --- |
| **Memory alarm** | Bộ nhớ mà RabbitMQ node sử dụng **vượt** `vm_memory_high_watermark` | Mức RAM kích hoạt điều tiết publisher | OOM killer, lỗi cấp phát bộ nhớ, broker bị dừng |
| **Disk alarm** | Dung lượng **còn trống** trên filesystem chứa database RabbitMQ **thấp hơn** `disk_free_limit` | Mức dung lượng trống tối thiểu cần giữ | Hết chỗ ghi log/dữ liệu, lỗi ghi đĩa, mất khả dụng và có thể mất dữ liệu |

Hai loại alarm làm việc theo **chiều so sánh ngược nhau**:

```text
RAM sử dụng tăng:
  [bình thường] ----> [vượt memory watermark] ----> MEMORY ALARM

Dung lượng đĩa trống giảm:
  [bình thường] ----> [dưới disk free limit] ----> DISK ALARM
```

Khi resource alarm hoạt động, RabbitMQ tạm **ngừng đọc dữ liệu từ những connection đang publish**, tạo TCP back-pressure. Client tương thích có thể nhận thông báo `connection.blocked`; khi tình trạng được xử lý, nhận `connection.unblocked`. Connection chỉ dùng để consume vẫn có thể nhận và xử lý message, giúp backlog giảm. Điều này không đồng nghĩa broker sẽ từ chối mọi kết nối mới hoặc toàn bộ consumer ngừng hoạt động.

Nếu cùng một connection vừa publish vừa consume, việc kết nối bị chặn có thể ảnh hưởng đến cả hai vai trò. Vì vậy, khi thiết kế ứng dụng Java/Spring AMQP, nên tách connection cho producer và consumer khi có thể.

### 1.2. Ảnh hưởng ở cấp cluster

Resource alarm được phát hiện trên từng **node**, nhưng **tác động chặn publisher là ở cấp cluster**. Chỉ cần một node gặp alarm RAM hoặc đĩa thì các node còn lại cũng có thể chặn publisher, ngay cả khi node chúng đang kết nối vẫn còn nhiều tài nguyên.

```mermaid
flowchart TD
    A["Node A: RAM vượt ngưỡng"] --> B["Resource alarm trong cluster"]
    C["Node B: đĩa trống dưới ngưỡng"] --> B
    B --> D["Publisher trên các node chịu back-pressure"]
    D --> E["Application cần chờ, theo dõi confirm và xử lý timeout"]
    B --> F["Consumer-only connection tiếp tục tiêu thụ message"]
    F --> G["Backlog giảm; node phục hồi tài nguyên"]
    G --> H["Alarm được gỡ; publisher tiếp tục"]
```

**Alarm không phải giới hạn cứng:** đặt memory watermark bằng 2 GiB không có nghĩa tiến trình RabbitMQ không thể dùng hơn 2 GiB. Tác động điều tiết có độ trễ; hệ điều hành và container runtime vẫn có thể OOM kill node nếu RAM thực tế vượt mức được cấp. Tương tự, disk alarm không bảo đảm tránh được 100% tình huống đầy ổ do tốc độ ghi quá cao giữa các lần kiểm tra.

**Phân biệt với transient flow control:** publisher có thể bị điều tiết ngắn hạn vì tốc độ gửi vượt khả năng xử lý của broker mà không có memory/disk alarm. Cần kiểm tra chỉ báo alarm thực tế trước khi kết luận một publisher chậm do cạn tài nguyên.

## 2. Cấu hình memory alarm

### 2.1. Relative watermark: tỉ lệ của RAM mà node nhận diện

`rabbitmq.conf`:

```ini
# Ví dụ: kích hoạt alarm khi RabbitMQ dùng khoảng 50%
# tổng RAM mà node nhận diện là khả dụng
vm_memory_high_watermark.relative = 0.5
```

Công thức gần đúng:

```text
memory_watermark_bytes = detected_available_RAM_bytes × relative_fraction
```

Ví dụ VM chuyên dụng có 8 GiB RAM; RabbitMQ nhận diện đúng 8 GiB, cấu hình `0.5` cho ngưỡng **4 GiB**. Khi sử dụng RAM vượt ngưỡng đó, broker phát memory alarm.

Ở tài liệu RabbitMQ 4.x hiện hành, giá trị mặc định là `vm_memory_high_watermark.relative = 0.6` (**60%**). Một số phiên bản RabbitMQ cũ, chẳng hạn nhánh 3.13, mặc định **0.4**. Không nên chọn công thức từ bài hướng dẫn cũ mà bỏ qua phiên bản đang chạy.

Với VM/bare metal chuyên dụng, relative watermark thường dễ duy trì khi tăng RAM. Tài liệu triển khai production gợi ý khoảng `0.4`–`0.7`, tùy tải và giám sát; để vượt `0.7` cần đánh giá kỹ phần RAM dành cho OS, filesystem cache và quá trình khác.

### 2.2. Absolute watermark: ngưỡng RAM cụ thể

`rabbitmq.conf`:

```ini
# Broker bắt đầu điều tiết publisher khi sử dụng khoảng 2 GiB RAM
vm_memory_high_watermark.absolute = 2Gi
```

Có thể ghi bằng byte hoặc đơn vị dung lượng, chẳng hạn `1024MiB`, `2Gi`, `4GB`; lưu ý phân biệt **GB = 10^9 byte** và **GiB = 2^30 byte** khi tính toán.

Absolute watermark được ưu tiên trong **Docker/Kubernetes** vì RabbitMQ không phải lúc nào cũng nhận diện đúng giới hạn memory của cgroup. Ví dụ host có 64 GiB RAM nhưng container chỉ được cấp 4 GiB. Nếu RabbitMQ dùng sai RAM host để tính `relative = 0.6`, ngưỡng có thể lớn hơn cả giới hạn container; container sẽ bị OOM kill trước khi alarm bảo vệ publisher.

Ví dụ pod RabbitMQ có memory limit 4 GiB, chọn watermark 2 GiB:

```yaml
# Trích đoạn spec của container; chỉ minh họa resource limit
resources:
  requests:
    memory: "4Gi"
  limits:
    memory: "4Gi"
```

```ini
# rabbitmq.conf của container đó
vm_memory_high_watermark.absolute = 2Gi
```

Ngưỡng 2 GiB chỉ là điểm điều tiết publisher, còn giới hạn 4 GiB do Kubernetes/container runtime thực thi. Phần chênh giúp node có khoảng trống cho những biến động RAM, nhưng cần điều chỉnh dựa trên workload và telemetry thực tế. **RabbitMQ Cluster Operator** có thể tự thiết lập memory limit/watermark; nếu dùng Operator, hãy kiểm tra cấu hình nó sinh ra trước khi đặt giá trị thủ công.

### 2.3. Những điều memory watermark không làm được

- Không giới hạn dung lượng RAM của từng queue, từng vhost hay từng Java consumer.
- Không thay thế cấu hình memory limit của container hoặc quota OS.
- Không đảm bảo tránh OOM nếu tốc độ cấp phát tăng đột biến, GC làm tăng mức dùng RAM, hoặc node dùng memory ngoài phần được tính như mong đợi.
- Không thay thế kiểm soát tốc độ publisher, giới hạn backlog queue, prefetch, acknowledgement và giám sát ứng dụng.

Trong RabbitMQ 4.x, việc phân tích RAM nên dựa vào các chỉ số node, cùng `rabbitmq-diagnostics memory_breakdown`; cách các loại queue (classic, quorum, stream) sử dụng RAM có thể khác nhau.

## 3. Cấu hình disk alarm

### 3.1. Absolute disk free limit: dung lượng trống tối thiểu

`rabbitmq.conf`:

```ini
# Trigger khi không còn đủ 5 GB trống trên phân vùng dữ liệu RabbitMQ
disk_free_limit.absolute = 5GB
```

Đây là **giới hạn dung lượng trống**, không phải tổng dung lượng tối đa queue được phép chiếm. Với phân vùng 100 GB, nếu còn 4 GB trống và ngưỡng là 5 GB, disk alarm được kích hoạt. Nếu còn 20 GB trống, alarm chưa kích hoạt, dù đã dùng 80 GB. Giá trị mặc định trong tài liệu RabbitMQ 4.x chỉ **50 MB**: đủ thuận tiện cho thử nghiệm nhỏ nhưng quá thấp cho đa số hệ thống production.

RabbitMQ theo dõi filesystem chứa **database directory của node**. Vì thế, cần xác định đúng mount/PVC thực sự chứa dữ liệu RabbitMQ, không chỉ nhìn mức trống của root filesystem trên host. Với quorum queue và stream, lưu lượng ghi cùng dung lượng dữ liệu duy trì trên disk có thể rất đáng kể.

Khi disk gần mức giới hạn, tần suất kiểm tra có thể tăng, nhưng việc kiểm tra vẫn diễn ra theo chu kỳ. Một spike ghi đĩa có thể làm filesystem đầy trước lần kiểm tra kế tiếp. Vì vậy, cần **dự phòng dung lượng thực**, không dựa hoàn toàn vào alarm.

### 3.2. Relative disk free limit: tỉ lệ của RAM, không phải ổ đĩa

RabbitMQ còn hỗ trợ cách biểu diễn ngưỡng đĩa tương đối với **tổng RAM khả dụng/được nhận diện**, ví dụ:

```ini
# Disk alarm khi đĩa trống nhỏ hơn khoảng 1 lần tổng RAM đã nhận diện
disk_free_limit.relative = 1.0
```

Nếu RabbitMQ nhận diện RAM 8 GiB, giá trị `1.0` tương ứng **khoảng 8 GiB dung lượng đĩa trống tối thiểu**. Nó **không** có nghĩa là được dùng tối đa 100% ổ đĩa; cũng không có nghĩa ngưỡng 1% hoặc 100% tổng dung lượng ổ.

Trong thực hành, `disk_free_limit.absolute` thường dễ giải thích, đánh giá và đặt cảnh báo hơn. Nếu đồng thời cấu hình cả `disk_free_limit.absolute` và `disk_free_limit.relative`, **absolute được ưu tiên**; tốt hơn nên chỉ khai báo một kiểu để tránh nhầm lẫn.

### 3.3. Chọn ngưỡng đĩa trong production

Hướng dẫn triển khai RabbitMQ khuyến nghị chọn disk free limit trong production **ít nhất xấp xỉ memory high watermark**, sau đó bổ sung dự phòng theo đặc tính message và tốc độ ghi. Ví dụ, nếu memory watermark là 4 GiB thì cấu hình disk free limit 5 GB (lớn hơn 4 GiB tính bằng byte) là một điểm xuất phát minh họa. Ở hệ thống có stream/quorum queue tải lớn, số liệu tăng trưởng đĩa thực tế và thời gian xử lý sự cố có thể đòi hỏi nhiều hơn rất nhiều.

Khi sizing, ước lượng tối thiểu:

```text
Dung lượng cần cho broker
  ≈ dữ liệu message còn lưu
   + replica/segment/index/log theo loại queue
   + overhead quản trị/compaction
   + dự phòng đột biến, phục hồi và vận hành

Dung lượng trống mục tiêu khi hoạt động bình thường
  > disk_free_limit + khoảng trống để xử lý spike
```

**Không** tính `disk_free_limit` như một quota cho consumer, queue hay vhost. Nếu cần giới hạn backlog của ứng dụng, hãy kết hợp queue length/bytes limits, TTL, dead-letter, giới hạn tốc độ và kế hoạch lưu trữ.

## 4. Lựa chọn cấu hình theo môi trường

Các giá trị bên dưới dùng để minh họa **cách tính**, dựa trên giả định RabbitMQ là dịch vụ chính của VM hoặc container. Cần xác nhận dung lượng RAM node nhận diện, dung lượng đĩa thật sự gắn với database, peak publish rate, số connection, queue loại quorum/stream, thời gian lưu trữ và kế hoạch khôi phục.

| Môi trường | Giả định nguồn lực mỗi node | Memory watermark mẫu | Disk free limit mẫu | Định hướng |
| --- | --- | --- | --- | --- |
| **Local development** | Máy/VM thử nghiệm 2 GiB RAM, thư mục dữ liệu riêng | `relative = 0.5` → khoảng **1 GiB** | `absolute = 1GB` | Dễ thử nghiệm; đảm bảo vẫn đủ chỗ cho broker khởi động |
| **Staging** | VM 8 GiB RAM, ổ dữ liệu 100 GB | `relative = 0.5` → **4 GiB** | `absolute = 5GB` | Giữ cấu hình tương tự production, kiểm thử back-pressure |
| **Production VM/bare metal** | Node 16 GiB RAM, ổ dữ liệu 200 GB | `relative = 0.5` → **8 GiB** | `absolute = 10GB` | Dự phòng đĩa lớn hơn memory watermark; giám sát chặt |
| **Production container/Kubernetes** | Pod có memory limit 4 GiB, PVC dữ liệu 30 GiB | `absolute = 2Gi` | `absolute = 3GB` | Tránh nhận diện sai cgroup; kiểm tra PVC và Operator |

**Quan trọng:** các giá trị trong bảng không phải mục tiêu hiệu năng được kiểm chứng. Local development có thể dùng dung lượng thấp hơn production để thử logic; môi trường staging nên mô phỏng cấu hình và đặc trưng tải thật để phát hiện sớm tình huống publisher bị chặn.

### 4.1. Ví dụ `rabbitmq.conf` cho local development

```ini
# RAM phát hiện được trên VM: 2 GiB
vm_memory_high_watermark.relative = 0.5

# Giữ tối thiểu 1 GB trống trên phân vùng dữ liệu
disk_free_limit.absolute = 1GB
```

### 4.2. Ví dụ `rabbitmq.conf` cho staging trên VM

```ini
# RAM phát hiện được trên VM: 8 GiB → ngưỡng khoảng 4 GiB
vm_memory_high_watermark.relative = 0.5

# Hơn 4 GiB dung lượng trống tối thiểu
disk_free_limit.absolute = 5GB
```

### 4.3. Ví dụ `rabbitmq.conf` cho production trên VM/bare metal

```ini
# RAM phát hiện được trên VM: 16 GiB → ngưỡng khoảng 8 GiB
vm_memory_high_watermark.relative = 0.5

# Dự trữ hơn 8 GiB, sau đó tinh chỉnh theo lượng dữ liệu thực tế
disk_free_limit.absolute = 10GB
```

### 4.4. Ví dụ `rabbitmq.conf` cho production trong container

```ini
# Container được cấu hình memory limit 4 GiB
vm_memory_high_watermark.absolute = 2Gi

# PVC cho thư mục database RabbitMQ có dung lượng 30 GiB
disk_free_limit.absolute = 3GB
```

Giá trị RAM/PVC được khai báo trong cấu hình Docker/Kubernetes riêng. Phải so sánh chúng với watermark của broker; `rabbitmq.conf` không tự cấp RAM hoặc tăng dung lượng PVC. Nếu RabbitMQ chạy dưới Cluster Operator, xác nhận Operator đã thiết lập các ngưỡng nào để tránh xung đột nguồn cấu hình.

## 5. Thay đổi cấu hình, kiểm tra hiệu lực và rollback

### 5.1. Cấu hình bền vững

Giữ cấu hình của mỗi môi trường trong hệ thống quản lý triển khai (manifest, ConfigMap/secret tương ứng, file cấu hình VM hoặc cơ chế operator). Ví dụ, đặt hai khóa:

```ini
vm_memory_high_watermark.absolute = 2Gi
disk_free_limit.absolute = 3GB
```

Sau khi cập nhật, áp dụng bằng quy trình reload/restart phù hợp với RabbitMQ và công cụ triển khai đang sử dụng. Nếu thay đổi cần restart node trong cluster, thực hiện lần lượt với sự quan sát trạng thái queue/replica và client để tránh gián đoạn không cần thiết.

### 5.2. Thay đổi tạm khi node đang chạy

Các lệnh bên dưới chạy trên máy có quyền quản trị RabbitMQ; `-n` chỉ rõ node đích:

```bash
# Tạm đặt memory watermark = 50% RAM được nhận diện
rabbitmqctl -n rabbit@node-a set_vm_memory_high_watermark 0.5

# Hoặc đặt ngưỡng memory tuyệt đối theo đơn vị CLI
rabbitmqctl -n rabbit@node-a set_vm_memory_high_watermark absolute 2G

# Tạm yêu cầu ít nhất 3 GiB đĩa trống (CLI dùng 3G)
rabbitmqctl -n rabbit@node-a set_disk_free_limit 3G

# Tùy chọn khác: disk free limit bằng 1 lần RAM nhận diện
rabbitmqctl -n rabbit@node-a set_disk_free_limit mem_relative 1.0
```

Đây là các lệnh **độc lập để minh họa**, không phải chuỗi cần chạy liên tiếp. Với từng loại giới hạn, chọn *một* chế độ. Giá trị đặt qua `rabbitmqctl` có hiệu lực **đến khi node dừng/restart**, vì vậy nếu cần duy trì, phải đồng bộ lại cấu hình bền vững. Cần làm tương tự trên các node theo cấu hình môi trường; một node bị alarm vẫn có thể khiến publisher toàn cluster bị chặn.

### 5.3. Quan sát trạng thái hiện tại

```bash
# Hiển thị resource alarms trong cluster
rabbitmq-diagnostics alarms

# Trả mã lỗi nếu có resource alarm trên bất kỳ node nào
rabbitmq-diagnostics check_alarms

# Chỉ kiểm tra alarm của node được chỉ định
rabbitmq-diagnostics -n rabbit@node-a check_local_alarms

# Xem thông tin node: RAM, giới hạn và free disk
rabbitmq-diagnostics -n rabbit@node-a status

# Xác nhận cấu hình broker có hiệu lực
rabbitmq-diagnostics -n rabbit@node-a environment

# Phân tích những nhóm tiêu thụ RAM
rabbitmq-diagnostics -n rabbit@node-a memory_breakdown

# Kiểm tra kết nối bị điều tiết do alarm
rabbitmqctl -n rabbit@node-a list_connections name state

# Xem node nào có trong cluster
rabbitmq-diagnostics -n rabbit@node-a cluster_status
```

**Phân biệt `check_alarms` và `check_local_alarms`:** lệnh đầu kiểm tra alarm thuộc bất cứ node nào trong cluster; lệnh thứ hai chỉ kiểm tra node đích. Khi publisher bị chặn trên node B, cần xem alarm của cả cluster, không chỉ B.

Trong Management UI (nếu bật plugin), kiểm tra mục node và trạng thái alarm; xác nhận giới hạn bộ nhớ, RAM đang sử dụng, dung lượng đĩa trống, số connection ở trạng thái `blocking`/`blocked`. Đối chiếu với số liệu host/container và log RabbitMQ.

### 5.4. Tự kiểm nghiệm trong môi trường cô lập

Trên **node local độc lập không có workload thật**, có thể cố ý kích hoạt memory alarm để quan sát ứng dụng phản ứng:

```bash
# LAB ONLY: ngưỡng 0 gây memory alarm để chặn publishing
rabbitmqctl set_vm_memory_high_watermark 0

# Quan sát trạng thái khi thử gửi message từ publisher
rabbitmq-diagnostics alarms

# Khôi phục ngưỡng 50% RAM sau thử nghiệm
rabbitmqctl set_vm_memory_high_watermark 0.5

# Kiểm tra alarm được gỡ khi không còn nguyên nhân nào khác
rabbitmq-diagnostics alarms
```

Chỉ chạy trên node **không tham gia cluster dùng chung**; lệnh đặt ngưỡng 0 sẽ khiến publisher bị chặn. Không cố làm đầy filesystem để thử disk alarm trên môi trường có dữ liệu thật. Với disk alarm, dùng kiểm thử đã được cô lập và có phương án khôi phục storage.

## 6. Theo dõi và xử lý alarm trong ứng dụng Java/Spring AMQP

### 6.1. Ý nghĩa đối với publisher confirm

Khi broker thực hiện back-pressure, lời gọi publish có thể bị trì hoãn, timeout hoặc gặp lỗi kết nối. Một message chưa nhận được **publisher confirm** chưa chắc đã bị mất; nó có thể đang chờ được broker xử lý hoặc confirm bị gián đoạn. Publisher cần thiết kế quản lý trạng thái message rõ ràng:

1. Ghi nhận message/id trước khi gửi nếu yêu cầu độ tin cậy cao.
2. Dùng publisher confirms và timeout có giới hạn; đánh dấu **đã được broker chấp nhận** chỉ khi có confirm phù hợp.
3. Ghi nhận và quan sát `connection.blocked` / `connection.unblocked`; hạn chế gửi khi broker đang chặn thay vì retry liên tục.
4. Xử lý trường hợp kết quả không rõ ràng bằng retry có backoff và consumer idempotent/khử trùng lặp.
5. Tách connection của producer khỏi connection chỉ dùng cho consumer khi kiến trúc cho phép.

Java client hỗ trợ `BlockedListener` để phát hiện sự kiện connection bị chặn:

```java
import com.rabbitmq.client.BlockedListener;
import com.rabbitmq.client.Connection;
import java.io.IOException;

// connection đã được tạo từ ConnectionFactory.
connection.addBlockedListener(new BlockedListener() {
    @Override
    public void handleBlocked(String reason) throws IOException {
        // Ghi log/metric và báo cơ chế điều tiết publisher tạm dừng gửi.
        System.err.println("RabbitMQ publisher blocked: " + reason);
    }

    @Override
    public void handleUnblocked() throws IOException {
        // Bỏ cờ điều tiết, tiếp tục gửi theo tốc độ đã kiểm soát.
        System.out.println("RabbitMQ publisher unblocked");
    }
});
```

Đoạn mã chỉ minh họa hook sự kiện; production nên chuyển trạng thái này tới thành phần điều tiết publish và monitoring, không coi việc in log là cơ chế chống mất message. Với Spring AMQP, có thể theo dõi những sự kiện blocked/unblocked của connection và cấu hình publisher confirms qua `CachingConnectionFactory` hoặc cơ chế tương ứng của phiên bản Spring đang dùng.

### 6.2. Chỉ báo cần giám sát

| Nhóm | Số liệu/quan sát | Khi nào cần báo động sớm? |
| --- | --- | --- |
| Bộ nhớ node | RAM dùng thực tế, memory watermark, memory breakdown | Khi dùng RAM tiến gần watermark liên tục, trước khi memory alarm xuất hiện |
| Đĩa node | Free bytes của filesystem dữ liệu, disk free limit, tốc độ tăng dữ liệu | Khi free bytes giảm nhanh hoặc khoảng cách đến disk limit quá nhỏ |
| Broker/cluster | Resource alarm active, connection state `blocked`/`blocking` | Ngay khi xuất hiện alarm; xác định node gây ra |
| Hàng đợi | Ready/unacked messages, publish/deliver/ack rates, queue bytes | Backlog tăng nhiều phút, consumer không theo kịp |
| Hạ tầng | OOM kill, memory cgroup, PVC/filesystem quota, I/O latency | Trước khi container restart, volume đầy hay độ trễ ghi tăng |
| Ứng dụng | Confirm latency, publish timeout, retry rate, consumer lag | Khi confirm chậm và tỷ lệ timeout tăng, kể cả chưa có alarm |

Có thể thiết lập cảnh báo **sớm hơn ngưỡng broker**. Ví dụ tại mức 80% memory watermark hoặc khi dung lượng đĩa còn trống dưới 1,5 lần disk free limit thì phát cảnh báo vận hành. Đây là các ngưỡng ví dụ để nhóm vận hành điều chỉnh bằng số liệu thực, không phải mặc định RabbitMQ.

## 7. Xử lý sự cố theo tình huống

### Tình huống A — Memory alarm sau khi publisher tăng tải

**Triệu chứng:** `rabbitmq-diagnostics alarms` có memory alarm; publisher confirm chậm, connection bị blocked; consumer vẫn cố xử lý message.

**Cách xử lý:**

1. Xác định node phát alarm, RAM node sử dụng và memory watermark hiện tại; so sánh giới hạn OS/container.
2. Dùng `memory_breakdown` và metrics queue/connection để tìm nguyên nhân: backlog, số lượng connection/channel, consumer prefetch quá lớn, plugin, memory allocator.
3. Giảm tốc publisher đầu vào và hỗ trợ consumer xử lý an toàn; kiểm tra tốc độ ack và queue đang tăng nhanh.
4. Nếu nhu cầu tải dài hạn vượt thiết kế, điều chỉnh số node, capacity, topology và giới hạn ứng dụng. Không mặc định tăng watermark để che đi rủi ro OOM.
5. Sau xử lý, xác minh alarm đã được gỡ và publish confirm trở về mức bình thường.

### Tình huống B — Disk alarm trên PVC chứa quorum queue

**Triệu chứng:** filesystem dữ liệu RabbitMQ còn 2 GB trong khi `disk_free_limit.absolute = 3GB`; queue vẫn tồn tại nhưng publisher toàn cluster bị chặn.

**Cách xử lý:**

1. Kiểm tra filesystem/PVC chứa database RabbitMQ và free bytes thực sự; phân biệt với dung lượng trống của root filesystem.
2. Xác định queue/stream và replica chiếm dung lượng, lưu lượng publish, retention, dead-letter, tốc độ consumer.
3. Cân nhắc **mở rộng volume** hoặc giảm backlog bằng luồng tiêu thụ/retention đúng thiết kế; việc xóa message hay giảm retention phải theo chính sách dữ liệu của ứng dụng.
4. Không xóa thủ công các file trong thư mục data/quorum Raft log khi RabbitMQ đang chạy; có thể làm hỏng trạng thái queue và cluster.
5. Khi dung lượng trống ổn định trên limit, xác nhận alarm cleared; giám sát sau phục hồi vì quá trình giải phóng disk có thể không diễn ra tức thì.

### Tình huống C — Không có local alarm nhưng publisher vẫn bị chặn

Node nhận kết nối không nhất thiết là node phát alarm. Chạy `rabbitmq-diagnostics alarms` để xem toàn cluster, tìm node đang có cảnh báo, rồi xử lý nguyên nhân ở node đó. Nếu cluster không có alarm, xem xét **transient flow control**, tình trạng mạng, publisher confirm, connection và consumer.

### Tình huống D — Container bị OOM kill dù RabbitMQ chưa báo alarm

Kiểm tra memory limit của pod, RAM mà RabbitMQ nhận diện, và cấu hình relative/absolute thực tế. Nếu relative dựa vào RAM host hoặc memory bị tiêu thụ nhanh trước khi back-pressure có hiệu quả, chuyển sang absolute watermark hợp lý, đồng thời dành đủ khoảng trống dưới giới hạn cgroup và kiểm soát peak workload.

## 8. Sai lầm thường gặp

| Nhận định sai | Điều cần hiểu đúng |
| --- | --- |
| “Memory watermark là hard limit của process.” | Đây là **ngưỡng điều tiết publisher**, tiến trình có thể dùng nhiều RAM hơn. |
| “Disk free limit là dung lượng tối đa được dùng.” | Đây là **số byte phải còn trống** trên filesystem dữ liệu RabbitMQ. |
| “`disk_free_limit.relative = 0.5` nghĩa là 50% dung lượng ổ.” | Relative disk limit so với **RAM**, không phải tổng dung lượng ổ. |
| “Chỉ node có alarm mới chặn publisher.” | Resource alarm có tác động **toàn cluster**. |
| “Tăng watermark luôn là cách xử lý nhanh nhất.” | Làm vậy có thể đưa node gần OOM/hết đĩa; phải xử lý nguyên nhân và capacity. |
| “Đổi qua `rabbitmqctl` là đủ cho lần restart sau.” | Cấu hình động chỉ có hiệu lực đến lần node dừng/restart; cần chỉnh cấu hình bền vững. |
| “Cấu hình relative trong container luôn lấy memory limit đúng.” | Khả năng nhận diện cgroup phụ thuộc runtime/OS; nên cân nhắc absolute hoặc Operator. |
| “Alarm biến mất nghĩa là dữ liệu đã an toàn.” | Vẫn phải kiểm tra publisher confirm, message idempotency, backlog và sức khỏe filesystem/replica. |

## 9. Bài tập thực hành

**Bài tập 1 — Chọn giá trị.** Một RabbitMQ node trên VM có 16 GiB RAM, chạy workload ổn định; muốn memory watermark ở mức 50% RAM và disk alarm trước khi filesystem dữ liệu còn dưới khoảng 10 GB. Viết:

```ini
vm_memory_high_watermark.relative = 0.5
disk_free_limit.absolute = 10GB
```

Giải thích: memory threshold là **8 GiB**. Disk alarm dựa vào **10 GB còn trống**; hai giá trị không đo cùng loại tài nguyên.

**Bài tập 2 — Container.** Host có 64 GiB RAM; pod RabbitMQ chỉ có memory limit **4 GiB**. Vì sao dùng `relative = 0.6` có thể không an toàn? Hãy đề xuất một cấu hình minh họa:

```ini
vm_memory_high_watermark.absolute = 2Gi
disk_free_limit.absolute = 3GB
```

Giải thích: broker có thể nhận diện sai RAM mà container được phép dùng; absolute memory watermark tạo điểm điều tiết cố định dưới memory limit của pod. Ngưỡng disk 3 GB cần được kiểm tra dựa trên filesystem/PVC thực tế và tải ghi.

**Bài tập 3 — Chẩn đoán.** Client gửi message qua node B báo `connection.blocked`; `check_local_alarms` trên B thành công nhưng `check_alarms` thất bại. Giả thuyết hợp lý nhất là gì? **Một node khác trong cluster đang có resource alarm**; cần kiểm tra toàn cluster để xác định node và nguyên nhân.

**Bài tập 4 — Khả năng khôi phục.** Producer timeout sau một đợt disk alarm. Có thể khẳng định tất cả message vừa gửi đều thất bại không? **Không.** Message có thể đã được broker nhận nhưng publisher chưa nhìn thấy confirm. Cần dùng confirm state, retry có backoff và idempotency.

## Tài liệu tham khảo

- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): điều kiện kích hoạt, blocked connections và tác động lên cluster.
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory): relative/absolute watermark, container và cấu hình runtime.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk free limit, filesystem dữ liệu và rủi ro khi đĩa gần đầy.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): gợi ý watermark RAM và mức dự phòng dung lượng đĩa.
- [RabbitMQ — CLI: rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): các lệnh cập nhật ngưỡng runtime.
- [RabbitMQ — CLI: rabbitmq-diagnostics](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): `alarms`, `check_alarms`, `check_local_alarms`, `memory_breakdown`.

**Ghi nhớ:** chọn watermark dựa trên **tài nguyên thật mỗi node đang được cấp**, dự phòng cho đột biến và tải đĩa; coi alarm là lớp phòng vệ cuối cùng để giảm tốc publisher. Hãy phát hiện vấn đề bằng monitoring trước khi alarm kích hoạt, giữ publisher confirm và consumer acknowledgement đúng cách để hệ thống RabbitMQ phục hồi an toàn.
