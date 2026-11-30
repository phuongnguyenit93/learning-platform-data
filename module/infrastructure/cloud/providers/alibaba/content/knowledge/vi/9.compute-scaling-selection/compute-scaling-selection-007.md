# Spot Instance và xử lý gián đoạn compute trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud: tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, tích hợp sự kiện, giám sát và quản lý chi phí. Bài thuộc chương **Co giãn và lựa chọn compute** này bàn về lựa chọn tính toán có chi phí thấp nhưng phải chấp nhận một thực tế quan trọng: **máy ảo Spot có thể bị thu hồi ngay trong lúc đang xử lý công việc**.

**ECS Spot Instance** sử dụng phần năng lực tính toán ECS còn dư. Giá tính toán của Spot biến động theo cung cầu và có thể thấp đáng kể so với Pay-as-you-go. Đổi lại, Spot chỉ phù hợp khi hệ thống có khả năng **khôi phục, thay thế, chạy lại và tránh mất trạng thái**. Alibaba Cloud thông báo việc thu hồi qua sự kiện, thường trước khoảng **5 phút**; sau đó máy bị **release** hoặc **stop in economical mode**, tùy chế độ đã chọn khi tạo.

Bài sử dụng một tình huống xuyên suốt: nền tảng học tập phải chuyển đổi video bài giảng, tạo thumbnail và xử lý dữ liệu học viên. Một hàng đợi giữ công việc; các worker Spot ECS nhận từng job, đọc input từ OSS, lưu checkpoint, ghi kết quả vào OSS và cập nhật database. Khi một worker bị thu hồi giữa chừng, hệ thống phải chuyển công việc sang worker khác mà **không mất video, không tính tiền hoặc gửi thông báo hai lần**.

> **Nguyên tắc:** Spot là **compute có thể biến mất**, không phải nơi giữ bản sao duy nhất của dữ liệu quan trọng. Trạng thái lâu dài cần nằm trên OSS, cơ sở dữ liệu hoặc hệ thống hàng đợi có tính bền vững; ứng dụng phải có khả năng tiếp tục từ checkpoint.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- So sánh **Subscription**, **Pay-as-you-go** và **Spot Instance**, kể cả giá, khả năng thu hồi, quyền kiểm soát thời gian chạy và workload phù hợp.
- Giải thích **market price**, **bid price**, **Automatic Bid**, **Set Maximum Price**, thời gian bảo vệ **1 Hour** và phương án **None**.
- Phân biệt **Release** và **Stop in Economical Mode**; chỉ ra tác động đến instance, system/data disk, static public IP, EIP, snapshot và hóa đơn.
- Phát hiện thông báo sắp bị thu hồi bằng **Instance Metadata Service (IMDS)**, **DescribeInstances / OperationLocks** và **CloudMonitor system events**.
- Thiết kế **graceful shutdown**, checkpoint, retry, queue lease, idempotency và xử lý artifact trong khoảng thời gian cảnh báo ngắn.
- Xây dựng **Auto Scaling** với baseline On-Demand, nhiều Spot pool/Zone/instance type và cơ chế fallback.
- Lập dự toán **cost per completed job**, tính cả phần tính toán bị làm lại, lưu trữ, mạng, monitoring và Pay-as-you-go bổ sung.
- Thực hành mô phỏng một lần gián đoạn theo cách có kiểm soát và xác minh job tiếp tục chạy trên instance mới.

## 2. Spot so với các phương án mua ECS khác

| Tiêu chí | Subscription | Pay-as-you-go | Spot Instance |
| --- | --- | --- | --- |
| Thanh toán | Trả trước theo kỳ | Trả sau theo mức sử dụng | Trả sau theo giá Spot biến động |
| Đơn giá compute | Thích hợp tải dài hạn | Giá chuẩn linh hoạt | Có thể tiết kiệm **tới 90%** so với Pay-as-you-go tương ứng |
| Rủi ro thu hồi do cơ chế Spot | Không | Không | Có, sau giai đoạn bảo vệ nếu giá/inventory không còn đáp ứng |
| Trần giá thầu | Không áp dụng | Không áp dụng | **Automatic Bid** hoặc **Set Maximum Price** |
| Tính liên tục | Theo vòng đời và độ sẵn sàng thiết kế | Theo vòng đời và độ sẵn sàng thiết kế | Không bảo đảm có năng lực tính toán trong suốt job |
| Workload thường phù hợp | API 24/7, hạ tầng nền, tải ổn định | Core service, tải biến động, cần linh hoạt | Batch, CI, rendering, transcode, stateless workers |
| Cách giảm rủi ro | HA, backup, giám sát | HA, backup, giám sát | **Checkpoint, idempotency, automation thay máy và fallback** |

Spot khi đang hoạt động vẫn mang năng lực của **instance type đã chọn**; mức giảm giá không có nghĩa CPU/memory cùng cấu hình cố tình chạy chậm hơn. Vấn đề chính không nằm ở tốc độ máy, mà ở **rủi ro nó bị lấy lại**.

### 2.1. Market price và bid price

- **Market price** là giá Spot do cung cầu quyết định tại instance type và Zone tương ứng, thay đổi theo thời điểm.
- **Bid price / Maximum Price** là mức cao nhất người mua chấp nhận trả, **không phải** mức giá được tính cố định.
- Nếu đặt trần **0,10 USD/giờ** và market price giả định đang là **0,07 USD/giờ**, phần tính toán được tính theo **0,07**, không tự động thành 0,10.
- Nếu market price tăng vượt giá trần sau thời gian bảo vệ, instance có thể bị thu hồi; **inventory không đủ** cũng có thể gây thu hồi dù giá không vượt trần.
- **Automatic Bid** chấp nhận mức giá Spot của thị trường; giúp tránh thu hồi **do trần giá thấp hơn thị trường**, nhưng **không ngăn được thu hồi do thiếu năng lực ECS**.

Ví dụ các mức giá là **giả định để học cơ chế billing**, không phải báo giá thật theo Region/Zone. Tra cứu **Spot Advisor** và trang mua ECS để xem giá, lịch sử, release rate và nguồn cung hiện hành.

### 2.2. Thời gian bảo vệ 1 Hour so với None

Theo lựa chọn tạo ECS Spot hiện hành:

| Instance Usage Duration | Hành vi | Lưu ý |
| --- | --- | --- |
| **1 Hour** | Có khoảng bảo vệ **1 giờ ngay khi tạo**, không bị Spot reclaim trong thời gian này | Sau 1 giờ, instance **vẫn có thể chạy tiếp**, không tự giải phóng đúng phút 60 |
| **None** | Không có thời gian bảo vệ; có thể bị reclaim khi điều kiện giá/inventory thay đổi | Thường rẻ hơn lựa chọn 1 giờ, nhưng không bảo đảm |
 
Thời gian bảo vệ **không phải SLA chạy suốt toàn bộ job**. Với job 8 giờ, ngay cả khi đã chọn 1 Hour vẫn phải có checkpoint. Với job chỉ mất 3–5 phút, lựa chọn None có thể hợp lý nếu công việc chạy lại được và thời gian chờ được phép.

### 2.3. Cách tính phí Spot

Phần compute Spot được tính theo **giây**, giá thị trường của từng khoảng thời gian và lập hóa đơn theo chu kỳ. Phí Spot instance type không bao gồm mặc định các khoản khác như disk, snapshot, image/license hoặc public bandwidth.

\[
C_{\text{compute}}
= \sum_{i=1}^{n} \text{marketPrice}_i \times \frac{\text{seconds}_i}{3600}
\]

Đó là **công thức mô hình hóa** khi giá được biểu diễn trên một giờ. Tổng chi phí hệ thống còn gồm OSS storage/requests, NAT/EIP, snapshots, logs, database, queue, retry và các worker On-Demand bổ sung. Tiết kiệm compute không có nghĩa tự động tiết kiệm tổng hóa đơn.

## 3. Vòng đời Spot và hành vi thu hồi

~~~mermaid
stateDiagram-v2
  [*] --> Requested: Đặt mua Spot
  Requested --> Running: Có giá và inventory phù hợp
  Requested --> Failed: Không đủ điều kiện tạo
  Failed --> [*]
  Running --> Protected: Chọn 1 Hour
  Running --> Eligible: Chọn None
  Protected --> Eligible: Hết giai đoạn bảo vệ
  Eligible --> Eligible: Giá/inventory vẫn phù hợp
  Eligible --> PendingReclaim: Giá vượt bid hoặc thiếu inventory
  PendingReclaim --> Released: Mode Release
  PendingReclaim --> EconomicalStopped: Mode Stop in Economical Mode
  EconomicalStopped --> Running: Start thành công nếu còn giá/capacity
  EconomicalStopped --> Migrate: Không thể Start, phục hồi nơi khác
  Released --> [*]
~~~

### 3.1. Cảnh báo trước khoảng 5 phút

Alibaba Cloud công bố **system event** `Instance:PreemptibleInstanceInterruption` khi Spot chuẩn bị bị thu hồi, khoảng **5 phút** trước hành động reclaim. Một Spot đang pending release có thể được nhận diện qua:

- `OperationLocks.LockReason = Recycling` của API `DescribeInstances`.
- Metadata `instance/spot/termination-time` khi đọc từ bên trong ECS.
- Sự kiện CloudMonitor `Instance:PreemptibleInstanceInterruption`.

**Không coi 5 phút là 300 giây chắc chắn còn lại sau khi ứng dụng nhìn thấy cảnh báo.** Kênh sự kiện có độ trễ, polling có thể lỗi, và checkpoint có thể chậm. Thiết kế phải hoạt động an toàn khi **không nhận được cảnh báo nào** mà instance đột nhiên biến mất.

### 3.2. Release và Stop in Economical Mode

| Thành phần | **Release** | **Stop in Economical Mode** |
| --- | --- | --- |
| Compute vCPU/RAM/GPU | Bị thu hồi | Bị thu hồi |
| Instance | Bị xóa theo vòng đời reclaim | Chuyển thành Stopped (Economical Mode) |
| System disk/data disk | Có thể bị giải phóng cùng instance; có thể giữ nếu cấu hình không **Release With Instance** theo hỗ trợ | Được giữ, tiếp tục có thể phát sinh phí |
| Static public IP/bandwidth gắn ECS | Bị thu hồi | Bị thu hồi; IP có thể thay đổi sau khi restart |
| EIP, snapshot độc lập | Có vòng đời và phí riêng, cần kiểm tra liên kết | Có thể giữ và tiếp tục tính phí |
| Khả năng restart máy cũ | Không, phải tạo ECS mới | Có thể thử Start nhưng **không bảo đảm** vì giá/inventory |
| Phù hợp | Stateless worker, state nằm ngoài ECS | Cần giữ disk/khả năng restart, chấp nhận chi phí |
 
**Chế độ gián đoạn được chọn lúc tạo và không thay đổi sau đó** theo tài liệu ECS hiện hành. Không thể đợi tới lúc có notice mới tùy ý đổi `Release` sang `Stop`.

### 3.3. Giữ lại dữ liệu qua disk, snapshot và custom image

Tài liệu ECS hướng dẫn ba cách bảo vệ:

1. **Không lưu trạng thái quan trọng duy nhất trên Spot.** Dùng OSS, cơ sở dữ liệu và hàng đợi bền vững cho công việc cần phục hồi.
2. **Giữ disk:** chỉnh tùy chọn **Release With Instance** hoặc `DeleteWithInstance=false` ở disk phù hợp. Sau reclaim, disk được giữ nhưng vẫn có phí; retained system disk chỉ có thể attach như **data disk** trên ECS khác theo quy trình hỗ trợ.
3. **Snapshot/custom image:** tạo snapshot và custom image trước khi cần restore. Image có phạm vi Region; sao chép Region khi được hỗ trợ. Snapshot không tự chứng minh dữ liệu database đã nhất quán ở cấp transaction.

Trong chế độ Stop, disk vẫn có nhưng ECS có thể không restart vì thiếu inventory. **Kế hoạch dự phòng cần cho phép chạy việc trên instance khác**, không chỉ có nút Start.

## 4. Chọn công việc phù hợp với Spot

| Workload | Đề xuất | Giải thích và điều kiện |
| --- | --- | --- |
| Resize ảnh, transcode video, render | **Rất phù hợp** | Job tách nhỏ, input/output OSS, xử lý lặp an toàn |
| ETL, analytics, crawler được phép | **Phù hợp** | Checkpoint theo partition/batch; retry có giới hạn |
| CI/CD builds, kiểm thử | **Phù hợp** | Build tự tái tạo được, artifact được phát hành ra storage bền vững |
| ML fine-tuning/training | **Có điều kiện** | Lưu optimizer/model/checkpoint, resume đúng step, dự toán retry |
| Web/API stateless | **Có điều kiện** | Baseline On-Demand, ALB, nhiều Zone, session store dùng chung |
| WebSocket dài hạn | **Rủi ro** | Reconnect, resume và graceful draining |
| RDS tự quản lý hoặc database primary | **Không khuyến nghị** | Rủi ro mất compute/disk, cần HA/backup mạnh hơn |
| Queue, metadata coordinator duy nhất | **Không khuyến nghị** | Nếu mất sẽ ảnh hưởng mọi worker |
| Data/security key chỉ lưu ở local disk | **Không phù hợp** | Có thể mất vĩnh viễn khi instance bị release |
| Job có hạn chót cố định, không chấp nhận gián đoạn | **Chỉ khi có fallback** | Phải bảo đảm năng lực khác hoàn thành trong hạn |

### 4.1. Checklist “Spot-ready”

Một ứng dụng nên đáp ứng:

- **Restartable:** có thể khởi động lại từ input/checkpoint mà không phụ thuộc RAM của máy đã mất.
- **Idempotent:** xử lý lại cùng job không tạo duplicate payment, email, webhook hoặc output sai.
- **Small units:** chia job thành phần vừa phải; có thể commit từng đoạn.
- **External state:** OSS/RDS/SMQ hoặc dịch vụ bền vững là nguồn sự thật, không phải `/tmp`.
- **Horizontal scale:** có thể thêm/bớt worker không cần chuyển trạng thái thủ công.
- **Graceful termination:** khi có notice, ngừng nhận việc mới và kết thúc/checkpoint việc đang chạy.
- **Observability:** đo backlog, retry, release count, checkpoint age, cost per completed job.
- **Fallback:** nếu Spot thiếu inventory, có On-Demand hoặc chính sách chờ theo SLO.

### 4.2. Những gì có thể và không thể để trên local disk

| Dữ liệu | Local disk Spot có phù hợp? | Cách bảo đảm khôi phục |
| --- | --- | --- |
| Cache/rebuildable temp files | Có | Có thể bị mất |
| Một đoạn video đang transcode | Có trong lúc chạy | Commit segment lên OSS khi hoàn thành |
| Original file khách hàng | Không | Lưu vào OSS trước khi tạo job |
| Job state, lease, progress | Không làm nguồn sự thật duy nhất | Lưu DB/queue |
| Output đã hoàn tất | Không chỉ local | OSS + manifest/version + commit |
| Secrets, AccessKey | Không lưu cố định | RAM role/STS/secret manager |
| Model weights/optimizer state | Chỉ bản tạm | Checkpoint định kỳ lên storage bền vững |

## 5. Kiến trúc tham chiếu: Spot worker thay thế được

~~~mermaid
flowchart TB
  CLIENT["Người dùng"] --> API["API/ALB — On-Demand baseline"]
  API --> JOBDB["RDS: Job state, lease, attempt"]
  API --> QUEUE["SMQ: Pending jobs"]
  QUEUE --> SG["Spot worker group — ECS/ACK"]
  SG --> OSS["OSS: input + checkpoint + artifacts"]
  SG --> JOBDB
  ESS["Auto Scaling: nhiều types + Zones"] --> SG
  ESS --> OD["On-Demand fallback worker"]
  QUEUE --> OD
  OD --> OSS
  OD --> JOBDB
  NOTICE["IMDS + CloudMonitor Spot notice"] --> DRAIN["Graceful handler"]
  DRAIN --> SG
  MON["CloudMonitor / SLS / alarms"] -.-> QUEUE
  MON -.-> ESS
  MON -.-> NOTICE
~~~

Các thành phần hoạt động độc lập:

- **API** nhận yêu cầu và trả `jobId`; không chờ một worker Spot nhất định hoàn thành.
- **Hàng đợi** giữ công việc bền vững, có cơ chế lease/visibility timeout để job chưa ACK được giao lại.
- **Spot worker** đọc input từ OSS, xử lý theo bước, lưu checkpoint định kỳ và ghi trạng thái metadata.
- **Auto Scaling (ESS)** duy trì số lượng/khả năng compute mong muốn từ nhiều instance type/Zone và fallback theo policy.
- **On-Demand baseline** xử lý phần công việc quan trọng khi Spot thiếu inventory.
- **CloudMonitor/IMDS** thông báo sắp mất ECS; không thay thế cơ chế phát hiện job bị timeout khi worker chết đột ngột.

### 5.1. Trạng thái vòng đời job

~~~mermaid
stateDiagram-v2
  [*] --> Pending: Job tạo
  Pending --> Leased: Worker nhận lease
  Leased --> Running: Bắt đầu xử lý
  Running --> Checkpointed: Lưu checkpoint durable
  Checkpointed --> Running: Tiếp tục
  Running --> Committing: Upload artifact hoàn chỉnh
  Committing --> Completed: Commit trạng thái idempotent
  Completed --> [*]
  Running --> Retryable: Worker mất hoặc interrupted
  Checkpointed --> Retryable: Worker mất
  Retryable --> Pending: Lease timeout / requeue
  Running --> Failed: Vượt số retry
  Failed --> DLQ: Cần điều tra
~~~

Không suy diễn rằng “upload OSS + commit DB + ACK queue” là **một transaction nguyên tử**. Nếu instance chết giữa ba bước, job có thể được phát lại. Hệ thống nên dùng **at-least-once processing + idempotency key/conditional commit**, chứ không mặc định tuyên bố exactly-once.

## 6. Phát hiện thông báo sắp thu hồi

### 6.1. Ba nguồn dữ liệu chính

| Nguồn | Dữ liệu cần kiểm tra | Phạm vi | Hạn chế |
| --- | --- | --- | --- |
| **Instance Metadata (IMDS)** | `instance/spot/termination-time` | Trong chính Spot ECS | 404 thường nghĩa chưa có lịch; timeout/401/403 là lỗi riêng |
| **ECS DescribeInstances** | `OperationLocks.LockReason = Recycling` | Controller/SDK bên ngoài | Cần RAM permission và tránh polling vượt API quota |
| **CloudMonitor System Event** | `Instance:PreemptibleInstanceInterruption` | Giám sát tập trung/alert/consumer | Phải cấu hình rule, kênh nhận và dedupe |
| **SMQ (MNS cũ)** | Thông báo ngắt từ nguồn sự kiện phù hợp | Hàng đợi thông báo cho handler | Message có thể được giao lại; handler phải idempotent |

### 6.2. Ví dụ kiểm tra termination-time qua IMDSv2 trên Linux

Alibaba Cloud Instance Metadata Service có địa chỉ nội bộ `100.100.100.200`. Với cơ chế token IMDSv2, script dưới đây yêu cầu token ngắn hạn và kiểm tra thời điểm thu hồi. **Chỉ chạy trên ECS được ủy quyền**, không chạy từ máy cá nhân ngoài VPC.

~~~bash
#!/usr/bin/env bash
# spot-notice-check.sh — chỉ kiểm tra, KHÔNG stop/release ECS.
set -euo pipefail
META="http://100.100.100.200"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

# Token chỉ có thời hạn ví dụ 60 giây.
if ! TOKEN="$(curl -fsS --connect-timeout 1 --max-time 3 \
  -X PUT "$META/latest/api/token" \
  -H 'X-aliyun-ecs-metadata-token-ttl-seconds: 60')"; then
  echo "ERROR: Khong lay duoc IMDS token." >&2
  exit 2
fi

# Không dùng curl -f vì HTTP 404 là trạng thái cần phân biệt.
if ! CODE="$(curl -sS --connect-timeout 1 --max-time 3 \
  -o "$TMP" -w '%{http_code}' \
  -H "X-aliyun-ecs-metadata-token: $TOKEN" \
  "$META/latest/meta-data/instance/spot/termination-time")"; then
  echo "ERROR: IMDS query timeout/network failure." >&2
  exit 2
fi

case "$CODE" in
  200)
    echo "INTERRUPTION_PENDING: $(cat "$TMP")"
    exit 10
    ;;
  404)
    echo "NO_INTERRUPTION_NOTICE"
    exit 0
    ;;
  *)
    echo "ERROR: unexpected IMDS HTTP $CODE" >&2
    exit 2
    ;;
esac
~~~

Cách đọc kết quả:

- **HTTP 200:** có **timestamp UTC** như `2015-01-05T18:02:00Z`, biểu thị thời điểm dự kiến thu hồi. Bắt đầu graceful handler **ngay**, không ngủ đợi timestamp.
- **HTTP 404:** tại thời điểm kiểm tra chưa có thông tin chờ reclaim; **không bảo đảm** sẽ an toàn trong nhiều giờ tới.
- **Timeout, 401, 403, 5xx:** có lỗi truy vấn token/IMDS/network, không được coi như “không có notice”. Đưa vào giám sát và retry có backoff.
- **Exit code 10:** chỉ là **quy ước của script minh họa** để caller nhận diện pending; nếu gọi từ automation có `set -e` phải xử lý code này rõ ràng.

Một watcher thực tế có thể polling 5–10 giây/lần nếu cần độ nhạy cao, nhưng phải kiểm soát overhead và lỗi. Nên có thêm alert **CloudMonitor** từ bên ngoài để tránh phụ thuộc vào một tiến trình watcher vốn có thể chết cùng instance.

### 6.3. Event ở control plane

Trong **CloudMonitor**, tạo event-triggered alert cho sự kiện `Instance:PreemptibleInstanceInterruption`, rồi:

1. Giới hạn Region/resource group hoặc thẻ môi trường để không trộn lab và production.
2. Gửi tới kênh người vận hành hoặc consumer như **SMQ** theo khả năng cấu hình dịch vụ.
3. Ghi `InstanceId`, `RegionId`, thời điểm nguồn, thời điểm đến và deadline, sau đó gọi handler **một lần về mặt logic**.
4. Controller có thể xác nhận qua `DescribeInstances` xem `OperationLocks` có `LockReason=Recycling` hay không.
5. Nếu event không tới, job vẫn phải được **retry khi lease hết hạn**; không dùng notice làm điều kiện duy nhất để cứu dữ liệu.

Không gọi API `ReleaseInstance` như một cách “xử lý notice”. Mục tiêu của hệ thống là **lưu trạng thái và chuyển công việc**, không tự hủy ECS khi chưa hoàn thành checkpoint.

## 7. Runbook graceful termination khi có khoảng 5 phút

### 7.1. Thứ tự hành động

1. **Đánh dấu Draining** trong bộ điều phối; ngừng nhận job mới, readiness fail nếu là backend web.
2. Ghi nhận `jobId`, `instanceId`, `terminationTime` vào log tập trung (không ghi secret).
3. Nếu job gần xong và deadline thực tế cho phép, hoàn tất; nếu dài, tạo checkpoint/commit những segment đã hoàn thành.
4. Upload checkpoint/outputs vào OSS hoặc backend bền vững, **xác minh upload thành công**.
5. Chỉ **ACK queue khi job đã hoàn thành và commit durable**. Job dở được đưa lại vào hàng đợi khi lease hết hạn hoặc trả lại đúng cách.
6. Flush metrics, đóng file và kết nối, thoát sạch theo deadline còn lại.
7. Bộ điều phối/ESS khởi tạo worker mới; worker mới resume từ checkpoint hợp lệ.

Không dựa vào việc sẽ nhận đủ 300 giây: notice đến trễ, mạng nghẽn hoặc IO bị treo có thể làm mất phần lớn thời gian hữu ích.

| Mốc tham khảo sau khi nhận notice | Công việc ưu tiên | Điều cần xác minh |
| --- | --- | --- |
| 0–15 giây | Ngừng nhận việc, đánh dấu Draining | Không có job mới được nhận |
| 15–150 giây | Hoàn thành đoạn ngắn hoặc checkpoint | Checkpoint hợp lệ theo schema và version |
| 150–240 giây | Upload + commit tiến độ + giải quyết lease | Worker khác có thể resume |
| 240–300 giây | Cleanup, telemetry và buffer | Không phụ thuộc vào vài giây cuối |

Đây là **ngân sách kỹ thuật do nhóm tự đặt**, không phải cam kết của Alibaba Cloud rằng ứng dụng luôn còn đúng 300 giây.

### 7.2. Mã giả worker có xử lý notice và retry

~~~python
# PSEUDOCODE: mô tả luồng, không phải chương trình chạy độc lập.
class SpotWorker:
    draining = False

    def on_interruption_notice(self, termination_time):
        if self.draining:
            return  # thông báo lặp, không chạy handler hai lần
        self.draining = True
        self.stop_claiming_jobs()
        self.mark_not_ready()

        job = self.current_job()
        if job:
            checkpoint = self.snapshot_progress(job)
            uri = self.upload_checkpoint_to_oss(checkpoint)
            self.record_checkpoint(job.id, uri)
            self.release_or_expire_lease(job.id)  # không ACK job chưa hoàn thành

        self.flush_logs()
        self.close_resources()
        self.exit_cleanly()

    def handle_job(self, job):
        if self.is_completed(job.id):
            self.ack(job)
            return
        result = self.process_from_checkpoint(job)
        uri = self.upload_result_to_oss(result)
        self.commit_result_once(job.id, uri)
        self.ack(job)  # chỉ ACK sau khi commit dữ liệu bền vững
~~~

Trong code production phải xử lý riêng **upload lỗi, commit DB thất bại, lease hết hạn, tín hiệu SIGTERM, timeout và duplicate events**. Nếu upload thành công nhưng database chưa commit, worker sau cần đối soát artifact theo job/version. Một hàm có tên `commit_result_once` chỉ thực sự an toàn nếu backend cung cấp **atomic conditional update** hoặc phương án chống trùng tương đương.

### 7.3. Lưu ý với HTTP, WebSocket, ACK và GPU

- **HTTP stateless:** rút backend khỏi ALB/NLB hoặc thay readiness, chờ request đang chạy theo draining timeout và giới hạn thời gian stop ứng dụng.
- **WebSocket/streaming:** client cần reconnect/resume từ offset vì Spot có thể mất trước khi phiên kết thúc; draining không làm WebSocket sống mãi.
- **ACK/Kubernetes:** kết hợp node draining, `preStop`, `terminationGracePeriodSeconds`, readiness probe và controller. **PodDisruptionBudget không ngăn một Spot node mất bắt buộc**, nên ứng dụng vẫn phải chịu lỗi.
- **GPU training:** checkpoint model weights, optimizer state, scheduler và vị trí dữ liệu, để resume trên instance khác khi tương thích.

## 8. Thiết kế checkpoint và queue bền vững

### 8.1. Một checkpoint cần chứa gì?

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| Job ID | `job-2026-0042` | Định danh công việc và khóa idempotency |
| Attempt/generation | `7` | Ngăn worker cũ ghi đè worker mới |
| Input version | OSS key + version/hash | Bảo đảm không resume trên input đã thay |
| Progress | Segment `128/300` | Tiếp tục sau phần hoàn tất |
| Checkpoint URI | `checkpoints/job-.../step-128.json` | Đọc dữ liệu bền vững |
| Worker/lease | ID, lease expiration | Hạn chế double-processing |
| Schema version | `2` | Kiểm tra tương thích khi nâng code |
| Artifact manifest | Danh sách segment và checksum | Không phải chạy lại phần đã commit |

~~~json
{
  "jobId": "job-2026-0042",
  "attempt": 7,
  "input": {
    "bucket": "training-input-example",
    "key": "videos/course-17/original.mp4",
    "version": "immutable-v1"
  },
  "progress": { "segment": 128, "total": 300 },
  "checkpoint": {
    "bucket": "training-output-example",
    "key": "checkpoints/job-2026-0042/attempt-7/step-128.json",
    "schemaVersion": 2
  },
  "status": "CHECKPOINTED"
}
~~~

Các bucket/key ở đây là **dữ liệu ví dụ**, không phải tài nguyên đã tồn tại. Checkpoint không nên chứa AccessKey/password. Nếu checkpoint mô tả dữ liệu nhạy cảm, áp dụng RAM/KMS/encryption và retention phù hợp.

### 8.2. Tần suất checkpoint

Checkpoint quá thưa làm mất nhiều công sức khi instance bị thu hồi; checkpoint quá dày lại tốn IO, lưu trữ và băng thông.

Giả sử mỗi checkpoint mất `t_c = 10 giây`, chu kỳ `T = 5 phút`. Nếu thời điểm gián đoạn phân bố tương đối đều trong chu kỳ, lượng công việc phải làm lại trung bình xấp xỉ **T/2 = 2,5 phút**. Đây là một **ước lượng lý thuyết**, không phải cam kết, vì lúc checkpoint đang ghi vẫn có thể bị gián đoạn.

Với video, có thể commit **theo segment**. Với ML, checkpoint theo step/epoch và đánh giá khôi phục optimizer. Xác định tần suất bằng **RPO** và **RTO** của từng pipeline chứ không chỉ nhìn vào cửa sổ notice.

### 8.3. Queue, idempotency và race conditions

Một tình huống dễ nhầm: worker đã tải toàn bộ output lên OSS nhưng bị thu hồi **ngay trước khi ACK queue**. Queue sẽ giao lại job; nếu worker mới upload một bản nữa hoặc gửi cùng một webhook, hệ thống phát sinh trùng lặp.

Cần:

1. **Idempotency key** ổn định trên job, lưu trạng thái với compare-and-set/version.
2. **Object key theo job và attempt** hoặc content hash; manifest “completed” chỉ được phát hành sau kiểm tra toàn bộ artifact.
3. ACK queue **sau** bước commit durable; nếu chưa ACK, chấp nhận queue phát lại và xử lý idempotent.
4. Lease/visibility timeout có thể gia hạn cho job dài; theo dõi expired lease để phục hồi khi worker mất mà không có notice.
5. **Fencing token/attempt generation** để worker cũ không ghi đè kết quả sau khi job đã được giao cho worker mới.
6. **Dead-letter queue (DLQ)** khi vượt retry budget, tránh vòng lặp vô tận.
7. **Outbox/dedupe** nếu phát webhook/email hoặc tác động bên ngoài; không giả định queue bảo đảm exactly-once.

### 8.4. Nguồn lưu state nào phù hợp?

| Dữ liệu | Nơi lưu gợi ý | Điều cần tránh |
| --- | --- | --- |
| Original media, output và checkpoints | OSS với object keys và lifecycle rõ | Chỉ đặt ở local disk Spot |
| Metadata job, lease, status | RDS/PolarDB/Tair theo nhu cầu durability | JSON chỉ nằm trên một ECS |
| Hàng đợi và DLQ | SMQ hoặc MQ phù hợp | Hàng đợi tự chế trong RAM của Spot |
| Shared files cần POSIX | NAS nếu phù hợp | Gắn ext4 read-write một cloud disk lên nhiều máy không có cluster filesystem |
| Secret/credentials | RAM role/STS/KMS | AccessKey root trong image hoặc shell history |
| Logs & audit | SLS, CloudMonitor, ActionTrail | Chỉ giữ log trên máy có thể bị release |

## 9. Auto Scaling hỗn hợp: Spot và Pay-as-you-go

### 9.1. Baseline ổn định và capacity linh hoạt

Alibaba Cloud **Auto Scaling (ESS)** có thể tạo, thay thế và thu hẹp các ECS trong một **scaling group** theo cấu hình và chính sách. Một chiến lược được áp dụng nhiều là **mixed capacity**:

- **Pay-as-you-go baseline:** số lượng máy tối thiểu để hệ thống không hoàn toàn ngừng xử lý khi Spot thiếu.
- **Spot surplus:** thêm các ECS Spot để tăng throughput và giảm chi phí trung bình.
- **Multiple pools:** nhiều instance type có cấu hình đủ điều kiện và nhiều vSwitch/Zone để không phụ thuộc một nguồn cung duy nhất.
- **Fallback:** có thể bổ sung máy Pay-as-you-go khi không mua được Spot hoặc Spot đang bị reclaim.
- **Replacement:** khi capacity Spot phục hồi, hệ thống có thể thay phần On-Demand tạm thời bằng Spot theo policy và cách xử lý job đã thiết kế.

~~~mermaid
flowchart TD
  W["Queue backlog tăng"] --> ESS["Auto Scaling scale-out"]
  ESS --> BASE{"Đủ On-Demand baseline?"}
  BASE -->|"Chưa"| ON["Khởi tạo Pay-as-you-go"]
  BASE -->|"Rồi"| SPOT{"Spot pool đủ inventory?"}
  SPOT -->|"Có"| SC["Khởi tạo Spot: nhiều types/Zone"]
  SPOT -->|"Không, fallback được bật"| OD["Bổ sung Pay-as-you-go"]
  SPOT -->|"Không, fallback tắt"| WAIT["Thiếu capacity: backlog chờ"]
  SC --> HEALTH["Bootstrap + readiness + nhận jobs"]
  OD --> HEALTH
  ON --> HEALTH
  HEALTH --> NOTE{"Spot notice?"}
  NOTE -->|"Có"| DRAIN["Draining + checkpoint"]
  DRAIN --> ESS
~~~

**ESS duy trì capacity theo khả năng và cấu hình, không bảo đảm job đang chạy không bị mất tiến độ.** Máy thay thế vẫn cần pull image, khởi tạo dịch vụ, nhận quyền RAM, kết nối mạng và kiểm tra readiness.

### 9.2. Các scaling policy cần hiểu

| Policy trong ESS | Vai trò | Lưu ý |
| --- | --- | --- |
| **Priority** | Ưu tiên vSwitch theo thứ tự khai báo, fallback Zone khi điều kiện hỗ trợ | Không tối ưu trực tiếp theo giá hay release rate |
| **Distribution Balancing** | Dàn đều instance giữa các Zone | Giảm tập trung rủi ro một Zone nhưng không xóa nguy cơ bị thu hồi |
| **Cost Optimization** | Ưu tiên instance type có giá vCPU thấp, có thể ưu tiên Spot | Phải kiểm tra tính cân bằng, thời gian khởi tạo và khả năng fallback |
| **Custom Combination Policy** | Điều khiển baseline On-Demand, tỷ lệ Spot, instance type và Zone | Phù hợp ứng dụng có yêu cầu SLA và giới hạn chi phí rõ |

Các tùy chọn cấu hình đáng chú ý theo tài liệu ESS:

| Tùy chọn | Chức năng | Nguy cơ nếu hiểu sai |
| --- | --- | --- |
| `OnDemandBaseCapacity` | Số ECS Pay-as-you-go tối thiểu | Đặt 0 khiến toàn bộ capacity có thể biến mất |
| `OnDemandPercentageAboveBaseCapacity` | Tỷ lệ On-Demand trong phần capacity trên baseline | Không phải tỷ lệ On-Demand của **toàn** group |
| `SpotInstancePools` | Số instance types Spot giá thấp trong nhóm ứng viên | Dùng chỉ một type làm rủi ro thiếu inventory tăng |
| `SpotInstanceRemedy` | Cho phép bổ sung/thay Spot sắp bị reclaim | Tạo mới vẫn phụ thuộc inventory và thời gian bootstrap |
| `CompensateWithOnDemand` | Bù bằng Pay-as-you-go khi Spot thiếu | Chi phí có thể tăng, cần budget alert |
| `CapacityOptions.SpotAutoReplaceOnDemand` | Xem xét thay On-Demand bù tạm bằng Spot khi phục hồi | Phải drain job trước khi thay worker |

Các tên trên là **tên trường cấu hình/API tham khảo**. Không sao chép nguyên bảng vào một API request vì định dạng và sự hỗ trợ khác nhau tùy phiên bản, loại scaling group và policy. Trong console, các nhãn tương ứng có thể là **Enable Supplemental Spot Instances**, **Use Pay-as-you-go Instances to Supplement Spot Capacity** và **Replace Pay-as-you-go Instance with Spot Instance**.

### 9.3. Spot Advisor và đa dạng hóa nguồn capacity

**Spot Advisor** cho phép xem **real-time price, historical price, historical discount/release rate và đề xuất kết hợp instance types**. Quy trình chọn pool:

1. Xác định yêu cầu tối thiểu: vCPU, RAM, CPU architecture, GPU, mạng, image và khả năng chạy ứng dụng.
2. Lọc **nhiều ECS instance types** đáp ứng thực tế, không chỉ lựa chọn rẻ nhất.
3. So sánh release rate, giá theo Zone; tránh một loại máy có tỷ lệ thu hồi cao và một Zone duy nhất.
4. Chọn nhiều vSwitch, đồng thời tính network connectivity, latency đến OSS/RDS và yêu cầu data residency.
5. Đặt fallback Pay-as-you-go và max instance count; đo tỷ lệ tạo máy thành công, không mặc định nhà cung cấp luôn có hàng.
6. Rà soát lại khi cấu hình ứng dụng, quota hoặc sự biến động thị trường thay đổi.

**Đa dạng hóa là giảm rủi ro chứ không triệt tiêu rủi ro.** Việc nhiều Spot cùng bị thu hồi vẫn có thể xảy ra nếu nguồn cung thiếu diện rộng. Với dịch vụ không được gián đoạn, phải có baseline và cơ chế phục hồi ngoài Spot.

## 10. Thực hành: tạo Spot và thử xử lý gián đoạn

### 10.1. Phạm vi lab an toàn

Chuẩn bị trong tài khoản/Region được phép:

- Một VPC/vSwitch, security group chỉ mở cổng cần thiết, không public SSH/RDP không cần thiết.
- Một **OSS bucket lab** lưu input, checkpoint và output; không sử dụng dữ liệu thật của khách hàng.
- Một hàng đợi thử (SMQ/MNS hoặc queue giả lập có persistence trong môi trường riêng) và metadata job.
- Một **Spot ECS** với IAM/RAM role tối thiểu, image có công cụ xử lý file, ứng dụng worker có checkpoint.
- Một cơ chế **thay thế**: Pay-as-you-go worker khác hoặc scaling group có fallback.
- CloudMonitor event alert cho `Instance:PreemptibleInstanceInterruption` và một kênh nhận đã xác minh.
- Budget, tagging `owner`/`environment`, kế hoạch thu dọn và kiểm tra phí.

**Không giả định có thể cưỡng bức Alibaba Cloud phát sự kiện thu hồi Spot thật theo lịch do mình chọn.** Phân biệt kiểm thử **notice thật khi xuất hiện** với **fake interruption event được đưa trực tiếp vào handler trong lab**, và kiểm thử **instance crash** do chủ động stop/release lab. Ba phép thử không chứng minh cùng một điều.

### 10.2. Bước 1 — Tạo ECS Spot

Trong **ECS Console → Instances → Create Instance → Custom Launch**:

1. Chọn Region, VPC/vSwitch và instance type còn inventory, tham khảo Spot Advisor.
2. Tại **Billing Method**, chọn **Spot Instance**.
3. Chọn **Instance Usage Duration** là **1 Hour** hoặc **None** theo mục tiêu. Không hiểu 1 Hour là TTL cứng.
4. Chọn **Maximum Price: Use Automatic Bid** hoặc **Set Maximum Price**.
5. Chọn **Instance Interruption Mode = Release** cho worker không giữ dữ liệu local quan trọng; hoặc **Stop in Economical Mode** khi muốn giữ disk và chấp nhận rủi ro không restart.
6. Kiểm tra **Release Disks with Instance**, size/type disk, image, security group, quyền RAM và các khoản phí bổ sung.
7. Tạo ECS, xác nhận instance đang `Running`, ghi `InstanceId`, `RegionId`, `ZoneId`, giá thầu và mode để đối chiếu sau này.

Nếu chọn Release và disk tự release, mọi thứ chỉ ở disk có thể mất. Hãy kiểm tra đường upload OSS và restore **trước khi** chạy một job dài.

### 10.3. Bước 2 — Chạy job chia đoạn

Giả lập job xử lý video 300 segment; một segment hoàn thành phải upload/checksum và ghi checkpoint. Mã giả:

~~~text
jobId := "lab-video-001"
totalSegments := 300
start := lastDurableCheckpoint(jobId) + 1

for segment in start..totalSegments:
    if draining: break
    artifact := transcodeSegment(segment)
    uploadAndVerifyToOSS(jobId, segment, artifact)
    commitCheckpoint(jobId, segment, inputVersion, attemptGeneration)

if allSegmentsDurable(jobId):
    commitManifestOnce(jobId)
    markCompletedOnce(jobId)
    acknowledgeQueueMessage(jobId)
else:
    leaveJobRetryableOrReturnLease(jobId)
~~~

**Không phải script thực thi trực tiếp**. Cần bổ sung vòng lặp kiểm tra lease/heartbeat, xử lý lỗi OSS, transaction DB và shutdown timeout trước khi dùng production.

### 10.4. Bước 3 — Bật sự kiện và xác minh metadata

Trong **CloudMonitor → System Events → Event-triggered Alert Rules**, tạo rule cho sự kiện Spot interruption; xác định nguồn Region, người nhận, kênh thông báo và quyền của consumer.

Trên Spot ECS, chạy script `spot-notice-check.sh` ở Mục 6. Khi **không** có cảnh báo, `404` là kết quả **hợp lệ**. Hãy ghi lại timestamp kiểm tra, mã HTTP và tình trạng nhận thông báo. Không tạo ra cảnh báo giả rồi kết luận Alibaba Cloud đã thực sự thu hồi Spot.

### 10.5. Bước 4 — Tiêm event giả lập vào handler

Trong môi trường lab, **gọi trực tiếp hàm xử lý notice** với flag `interruption_pending=true`:

1. Cho worker đang xử lý segment 80.
2. Bật cờ `draining`; xác minh worker ngừng nhận job mới.
3. Đợi upload/checkpoint hoàn tất; kiểm tra OSS chứa checkpoint/segment theo input version và attempt.
4. Dừng worker thử sau khi có trạng thái durable; khởi tạo worker mới.
5. Worker mới nhận job và **resume từ checkpoint cuối hợp lệ**, không xử lý lại toàn bộ 80 segment nếu đã commit.
6. Tiêm cùng notice hai lần và xác minh không có double cleanup/ACK hoặc output trùng.
7. Mô phỏng upload checkpoint thất bại, xác minh job **chưa Completed**, được retry từ checkpoint cũ và có alert.
8. Ghi elapsed time, số segment phải làm lại, tỷ lệ retry và trạng thái cuối.

Nếu **chủ động stop hoặc release ECS lab**, đó là phép thử **crash/restart**, không phải một sự kiện Spot reclaim thực và không chứng minh đã nhận được thông báo năm phút. Với release, phải chắc chắn disk/artifact lab không cần giữ hoặc đã backup.

### 10.6. Bước 5 — Thử ESS fallback

Tạo scaling group riêng cho lab với:

- Pay-as-you-go baseline, ví dụ `2` instance.
- Một số instance type Spot và ít nhất hai Zone nếu có thể.
- Minimum/desired/max capacity phù hợp ngân sách.
- `CompensateWithOnDemand` theo SLO, lựa chọn supplemental Spot theo nhu cầu.
- Bootstrap tự động kiểm tra image/config, RAM role, queue endpoint và OSS permissions.

Tăng backlog trong giới hạn lab rồi theo dõi tạo máy. Khi thiếu Spot, quan sát **có fallback On-Demand hay không** và số job đang chờ. Không cần tìm cách tạo thiếu inventory bằng hành vi phá hoại hoặc tiêu thụ capacity không cần thiết.

### 10.7. Bước 6 — Dọn tài nguyên

Xác nhận mọi job đã hoàn tất hoặc được lưu để chạy lại; kiểm tra OSS, queue, database trước khi xóa. Thu hẹp/đóng scaling group, xóa Spot lab, kiểm tra các disk retained, snapshot, EIP, log retention, OSS objects và SMQ có tiếp tục phát sinh phí. **Không xóa tài nguyên dùng chung** với môi trường khác.

## 11. Ước tính chi phí thực tế và điểm hòa vốn

### 11.1. Mô hình giả định 3 On-Demand + 9 Spot

Giả sử hệ thống cần **12 worker**, hoạt động **10 giờ/ngày × 30 ngày**; giá compute **giả định** cùng instance type:

- Pay-as-you-go: **0,20 USD/giờ**.
- Spot trung bình: **0,07 USD/giờ**.
- Baseline **3 Pay-as-you-go**, thêm **9 Spot**.

Nếu dùng toàn bộ Pay-as-you-go:

\[
C_{\text{all OD}} = 12 \times 10 \times 30 \times 0.20 = 720\ \text{USD}.
\]

Nếu luôn duy trì mix:

\[
C_{\text{mixed}} =
(3 \times 0.20 + 9 \times 0.07) \times 10 \times 30
= 369\ \text{USD}.
\]

**Tiết kiệm compute giả định = 351 USD, tương đương 48,75%.** Đây không phải giá chính thức hay dự báo chắc chắn. Giá Spot thay đổi và khi không mua được Spot, group có thể thay bằng Pay-as-you-go.

Nếu 20% tổng số giờ của 9 slot Spot phải dùng Pay-as-you-go, chi phí compute bổ sung trong mô hình là:

\[
9 \times 10 \times 30 \times 20\% \times (0.20-0.07)
= 70.20\ \text{USD}.
\]

Tức tổng compute thành **439,20 USD** trước khi cộng các khoản khác. Một job bị làm lại nhiều lần có thể còn tăng chi phí đáng kể.

### 11.2. Tính chi phí theo job hoàn thành

\[
C_{\text{effective}} =
C_{\text{compute}}
+ C_{\text{checkpoint}}
+ C_{\text{retry}}
+ C_{\text{fallback}}
+ C_{\text{storage/network}}
+ C_{\text{observability}}.
\]

Các chỉ số nên quan sát:

- `Cost per completed job` hoặc `USD per processed video-hour`.
- `Release count per 1,000 instance-hours` theo Zone/instance type.
- `Checkpoint overhead`, số giây/MB mỗi lần lưu.
- `Work redone after interruption`, tỷ lệ job retry và DLQ.
- `Time to resume` sau khi máy cũ mất.
- `Spot fulfillment rate` và số giờ dùng On-Demand fallback.
- `Backlog age` và số lần trễ SLO.

Đừng chỉ so Spot USD/giờ. Nếu một cấu hình rất rẻ thường xuyên làm mất 60 phút tiến độ, tổng giá hoàn thành một job có thể cao hơn loại Spot ổn định hoặc Pay-as-you-go.

### 11.3. Kiểm soát ngân sách

- Đặt **max capacity** và budget alerts, không để Auto Scaling tăng vô hạn.
- Đánh giá giá Spot/độ ổn định qua Spot Advisor, thay vì chỉ chọn type rẻ nhất.
- Giám sát **cloud disk, snapshot và EIP còn tồn tại** sau Stop in Economical Mode hoặc Release.
- Giới hạn OSS checkpoint retention, SLS log retention, retry count và số bản artifact.
- Theo dõi chi phí theo **tags**: team, project, environment, pipeline và owner.
- Đặt kế hoạch thu dọn máy/đĩa lab sau thực hành.

## 12. Giám sát, vận hành và bảo mật

### 12.1. Dashboard đề xuất

| Nhóm | Metric/event | Câu hỏi vận hành |
| --- | --- | --- |
| Spot interruption | `Instance:PreemptibleInstanceInterruption`, `Recycling` | Bao nhiêu máy sắp mất, ở Zone nào? |
| Capacity | Desired/Running/Healthy ECS, spot/on-demand split | Còn đủ compute để đáp ứng SLO không? |
| Queue | Pending jobs, oldest age, retries, DLQ | Job có bị kẹt hoặc vòng lặp retry không? |
| Checkpoint | Checkpoint age, upload failures, resume time | Có phục hồi được sau khi máy mất không? |
| Application | CPU/GPU, RAM, throughput, error rate | Nghẽn ở ứng dụng hay thiếu worker? |
| Storage | OSS 4xx/5xx, latency, object checksums | Đường lưu bền vững có lỗi không? |
| Cost | Spot market price, On-Demand fallback hours, disk/EIP | Tiết kiệm thật hay phát sinh chi phí ẩn? |
| Security | RAM/API changes, access anomaly, leaked credentials | Có truy cập vượt quyền hay lộ secret không? |

Các alert nên kiểm tra **end-to-end**: event → rule → subscriber → handler → checkpoint → worker replacement. Có CloudMonitor rule nhưng consumer không chạy thì hệ thống vẫn không được bảo vệ.

### 12.2. Least privilege và quản trị secrets

- Gắn **instance RAM role** cho worker, chỉ đọc input OSS prefix cần thiết và ghi checkpoint/output prefix được phép.
- Không nhúng AccessKey của root hoặc RAM user dài hạn vào image, user data, config file hoặc checkpoint.
- Controller dùng quyền **đọc ECS/CloudMonitor/ESS** vừa đủ; quyền chỉnh scaling group, tạo/xóa instance phải tách theo vai trò và audit.
- Bảo vệ queue và DB bằng security group/endpoint/private network, mã hóa TLS, credential rotation và cơ chế phân quyền ứng dụng.
- Dùng KMS/encryption at rest theo yêu cầu dữ liệu, chú ý checkpoint có thể chứa dữ liệu nhạy cảm.
- Ghi ActionTrail cho thay đổi cloud API, SLS/app logs cho job và CloudMonitor cho events.

### 12.3. Bảng chẩn đoán sự cố

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Tạo Spot không thành công | Không có inventory, bid thấp, sai Zone/instance type, quota | Thêm type/Zone, tăng bid hợp lý, fallback On-Demand |
| Spot bị thu hồi dù Automatic Bid | Hết inventory | Automatic Bid chỉ loại rủi ro do trần bid thấp, không giữ capacity |
| Chọn 1 Hour vẫn mất máy sau đó | Giai đoạn bảo vệ đã hết | Kiểm tra thời điểm tạo và thông báo reclaim |
| Metadata trả HTTP 404 | Chưa có lịch thu hồi tại thời điểm truy vấn | Poll lại; không xem là cam kết uptime |
| Metadata trả 401/403/timeout | Token, IMDS policy, proxy hoặc network lỗi | Kiểm tra token/endpoint, giám sát query failure |
| `OperationLocks=Recycling` | Đã pending reclaim | Chạy graceful handler, ghi deadline và job state |
| Không nhận event CloudMonitor | Chưa tạo rule, sai Region/filter, subscriber lỗi | Thử alert pipeline, kiểm tra event và IAM |
| Stop in Economical Mode không restart | Thiếu inventory hoặc market price cao | Restore trên ECS khác bằng disk/snapshot/image |
| Static public IP thay đổi sau Stop | IP cũ đã bị thu hồi | Không phụ thuộc địa chỉ đó; dùng LB/DNS/EIP theo thiết kế |
| Job chạy lại hai lần | Lease timeout/queue redelivery/ACK chưa hoàn tất | Idempotency key, fencing, conditional commit |
| Output ở OSS nhưng job còn Pending | Worker mất giữa upload và DB commit | Reconcile theo object version/manifest, commit idempotent |
| Retry job mất nhiều giờ | Không có durable checkpoint | Checkpoint định kỳ ra OSS, test resume |
| ESS không bổ sung kịp máy | Hết Spot, image/bootstrap chậm, quota | Nhiều pool, giảm bootstrap, fallback và baseline |
| Sau Stop vẫn bị tính phí | Disk/EIP/snapshot/OSS còn tồn tại | Xem Billing và lifecycle từng resource |
| Multi-Zone vẫn mất nhiều Spot cùng lúc | Thu hồi tương quan theo nguồn cung | Đa dạng instance type, giữ baseline On-Demand |
| Tác vụ chậm dù có nhiều worker | DB/OSS/queue throttling hoặc lock contention | Đo bottleneck ngoài compute, scale đúng tầng |

**Thứ tự điều tra:** xác định `jobId`/`instanceId` → xem notice và thời gian → xác minh checkpoint/OSS/lease → kiểm tra trạng thái ESS và inventory → xem retries, error rates và backlog → đối chiếu chi phí/retention.

## 13. Bài tập tình huống và tiêu chí kiểm chứng

### Bối cảnh

Một nền tảng học trực tuyến xử lý **20.000 video/ngày**. Các job có thời gian từ 2 phút đến 90 phút. Mục tiêu: 95% job hoàn thành trong 4 giờ, không mất original upload và không gửi hai lần webhook “đã hoàn tất”. Hiện có 10 Spot ECS. Mỗi worker chỉ lưu tiến độ trong `/tmp`; khi nhiều Spot bị thu hồi đồng loạt, các job không còn dấu vết.

### Nhiệm vụ

1. Phân loại thành phần **API, database, queue, original video, intermediate segment, output artifact, checkpoint** vào dịch vụ On-Demand/managed hoặc Spot.
2. Thiết kế luồng **SMQ → Spot worker → OSS → DB → ACK**, có idempotency và DLQ.
3. Chọn **1 Hour** hay **None**, giải thích vì sao cả hai vẫn cần checkpoint cho job 90 phút.
4. Phân biệt **Release** với **Stop in Economical Mode** về dữ liệu, khả năng restart và chi phí.
5. Trình bày ba cách nhận notice: IMDS `termination-time`, `DescribeInstances`/`Recycling` và CloudMonitor event.
6. Thiết kế graceful shutdown với giới hạn 5 phút; đề xuất chu kỳ checkpoint cho job dài.
7. Cấu hình logic ESS với **3 On-Demand baseline + tối đa 9 Spot**, nhiều instance types/Zone và fallback.
8. Mô phỏng worker mất ngay sau upload OSS nhưng trước ACK. Chứng minh retry không tạo webhook trùng.
9. Tính chi phí compute giả định khi toàn Pay-as-you-go so với mix 3/9; cộng retry/OSS/queue.
10. Xây dựng dashboard gồm backlog age, checkpoint age, release rate, resume time và cost per completed job.
11. Lập chính sách RAM worker chỉ đọc input và ghi output/checkpoint, không cấp admin tùy tiện.
12. Ghi bằng chứng test: checkpoint cuối, thời điểm event giả lập, worker cũ dừng, worker mới resume và job Completed.

### Tiêu chí đạt

| Nhóm | Bằng chứng PASS |
| --- | --- |
| Compute | Baseline ổn định không phụ thuộc Spot đơn lẻ |
| Vòng đời | Phân biệt bid, market price, 1 Hour, notice, Release/Stop |
| Event | IMDS 200/404/error được xử lý đúng; CloudMonitor event có consumer |
| State | OSS/DB/queue là durable source of truth, không chỉ local disk |
| Khôi phục | Retry/resume hoạt động từ checkpoint, commit idempotent |
| Scale | Có nhiều Spot pools/Zone và On-Demand fallback khi cần |
| Tài chính | Tính chi phí theo completed job, gồm phí phụ/retry |
| Bảo mật | RAM least privilege, không lưu AccessKey lâu dài |
| Kiểm thử | Phân biệt simulated notice, crash test và Spot reclaim thật |

### Câu hỏi tự kiểm tra

1. Spot có CPU/RAM chậm hơn Pay-as-you-go cùng instance type không?
2. Automatic Bid có bảo đảm không bao giờ bị thu hồi không?
3. `1 Hour` là thời gian chạy tối đa hay giai đoạn bảo vệ?
4. Spot interruption thường có cảnh báo trước khoảng bao lâu?
5. Có thể sửa Instance Interruption Mode sau khi tạo Spot không?
6. IMDS trả 404 ở termination-time nghĩa là gì?
7. Vì sao job 8 giờ không nên chỉ tạo checkpoint khi notice xuất hiện?
8. Tại sao ACK queue trước khi commit output có thể làm mất kết quả?
9. Vì sao ACK sau commit vẫn cần idempotency?
10. Auto Scaling có bảo đảm giữ nguyên state RAM của worker cũ không?
11. Vì sao nên đo cost per completed job thay vì chỉ giá Spot USD/hour?
12. Chế độ Stop in Economical Mode có thể tiếp tục tính phí cho những gì?

**Định hướng đáp án:** (1) Không, năng lực instance type cơ bản tương đương; (2) không, inventory vẫn có thể thiếu; (3) bảo vệ ban đầu, không phải hết hạn; (4) khoảng 5 phút; (5) không; (6) chưa có lịch thu hồi khi kiểm tra; (7) có nguy cơ mất nhiều giờ công nếu notice không tới hoặc checkpoint quá chậm; (8) job bị xem xong nhưng output chưa bền vững; (9) chết giữa commit và ACK gây redelivery; (10) không; (11) có phí retry/fallback/storage; (12) disk, EIP, snapshot và các dịch vụ còn lưu.

## 14. Tổng kết và tài liệu chính thức

**Spot Instance giúp giảm chi phí compute bằng cách sử dụng năng lực ECS dư, nhưng đánh đổi bằng nguy cơ bị thu hồi.** Thiết kế tốt xem Spot worker như một thành phần **có thể thay thế**: nhận diện notice, dừng lấy job mới, checkpoint ra OSS, ACK sau commit, retry idempotent, đa dạng hóa Spot instance types/Zone bằng Auto Scaling và duy trì một baseline On-Demand khi SLO đòi hỏi. Hãy đánh giá bằng **thời gian khôi phục, backlog và chi phí trên mỗi job hoàn thành**, không chỉ mức giảm giá theo giờ.

### Tài liệu Alibaba Cloud để tra cứu theo phiên bản hiện hành

- [ECS — What is a Spot Instance?](https://www.alibabacloud.com/help/en/ecs/user-guide/what-is-a-spot-instance)
- [ECS — Create a Spot Instance](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-spot-instance)
- [ECS — Spot Instance billing](https://www.alibabacloud.com/help/en/ecs/spot-instance)
- [ECS — Detect and handle Spot interruption](https://www.alibabacloud.com/help/en/ecs/user-guide/query-the-interruption-events-of-preemptible-instances)
- [ECS — Retain and restore Spot data](https://www.alibabacloud.com/help/en/ecs/user-guide/preemptible-instance-data-retention-and-data-recovery-after-interrupt-reclamation)
- [ECS — System events](https://www.alibabacloud.com/help/en/ecs/user-guide/summary)
- [ECS — Spot Advisor](https://www.alibabacloud.com/help/en/ecs/user-guide/spot-instance-advisor)
- [ECS — Process interruption notifications with SMQ](https://www.alibabacloud.com/help/en/ecs/user-guide/receive-and-process-spot-instance-interrupt-notifications)
- [Auto Scaling — Scaling policies, Spot and Pay-as-you-go](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy)
- [Auto Scaling — Spot training with checkpoint recovery](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/use-spot-instances-to-save-on-large-model-tuning-costs)
- [ECS — Instance types and billing](https://www.alibabacloud.com/help/en/ecs/instance-types)
