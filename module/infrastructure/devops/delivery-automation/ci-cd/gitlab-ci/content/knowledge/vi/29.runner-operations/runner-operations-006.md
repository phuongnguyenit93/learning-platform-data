# Chạy trên hạ tầng tự co giãn theo nhu cầu

Bài học thuộc chương **Vận hành runner** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Số lượng job CI thường thay đổi theo thời điểm. Khi có nhiều merge request hoặc đợt release, hàng chục job có thể được đưa vào queue cùng lúc; ngoài giờ cao điểm, phần lớn máy chạy job có thể không được sử dụng. Duy trì một fleet cố định đủ lớn cho giờ cao điểm làm tăng chi phí nhàn rỗi, còn duy trì fleet nhỏ khiến job phải chờ cấp tài nguyên.

Hạ tầng runner tự co giãn giải quyết bài toán này bằng cách tạo thêm máy hoặc worker khi nhu cầu tăng và thu hồi chúng khi nhu cầu giảm. Với GitLab Runner, có thể dùng các executor hỗ trợ autoscaling như **Docker Autoscaler** và **Instance executor**, kết hợp plugin **Fleeting** để quản lý nhóm máy trên nền tảng cloud. Một kiến trúc tốt phải cân bằng thời gian chờ job, mức cô lập, giới hạn concurrency, độ tin cậy của provisioning và chi phí sử dụng.

## 1. Autoscaling runner là gì?

Autoscaling runner là cách mở rộng hoặc thu hẹp năng lực thực thi job theo nhu cầu thay vì luôn giữ một số lượng máy cố định. GitLab Runner Manager nhận job từ GitLab và điều phối việc cấp môi trường thực thi. Khi cần thêm năng lực, autoscaler yêu cầu nền tảng hạ tầng tạo instance; khi máy không còn cần thiết, autoscaler thu hồi instance theo chính sách.

Một kiến trúc thường có các thành phần:

- **GitLab:** lưu pipeline, queue job và cung cấp job cho Runner.
- **Runner Manager:** tiến trình GitLab Runner nhận job, tính toán capacity và điều phối worker.
- **Autoscaler/Fleeting plugin:** lớp kết nối Runner với API của nhà cung cấp cloud để tạo, theo dõi và xóa instance.
- **Autoscaling resource:** nhóm tài nguyên riêng, ví dụ AWS Auto Scaling group, Google Cloud instance group hoặc Azure scale set.
- **Worker instance:** VM được tạo để chạy job; có thể thực thi Docker container hoặc chạy trực tiếp trên máy tùy executor.
- **Image/template:** image hệ điều hành đã chuẩn bị sẵn Git, Docker Engine hoặc các dependency cần thiết.

```mermaid
flowchart TD
    A[Pipeline tạo job] --> B[GitLab job queue]
    B --> C[Runner Manager]
    C --> D{Có capacity sẵn?}
    D -->|Có| E[Chọn worker đang idle]
    D -->|Không| F[Autoscaler và Fleeting plugin]
    F --> G[Cloud API / autoscaling group]
    G --> H[Khởi tạo worker instance]
    H --> I[Kiểm tra worker sẵn sàng]
    I --> E
    E --> J[Chạy job]
    J --> K{Còn nhu cầu?}
    K -->|Có| E
    K -->|Không| L[Giữ idle theo policy hoặc xóa worker]
```

Luồng thực tế có thể khác theo executor và nhà cung cấp cloud. Điểm quan trọng là Runner Manager điều phối năng lực job, còn provider cung cấp máy tính toán theo yêu cầu. Cần xác định rõ hệ thống nào sở hữu quyền thay đổi số lượng instance để tránh hai bộ autoscaler cùng điều khiển một nhóm máy.

## 2. Phân biệt Runner Manager và worker instance

Runner Manager là thành phần điều phối lâu dài. Worker instance là tài nguyên thực thi có thể được tạo và xóa liên tục.

| Thành phần | Trách nhiệm | Vòng đời |
| --- | --- | --- |
| Runner Manager | Poll job, lập lịch, tính capacity, gọi autoscaler và quản lý trạng thái worker | Chạy ổn định, thường đặt trong VM hoặc Kubernetes riêng |
| Fleeting plugin | Giao tiếp với API của cloud provider để quản lý instance group/scale set | Được cài cùng môi trường Runner Manager |
| Worker instance | Chạy một hoặc nhiều job theo `capacity_per_instance` | Được tạo khi cần và thu hồi theo policy |
| Job container | Thực thi script của một job trên worker khi dùng Docker Autoscaler | Thường tồn tại trong vòng đời job |

Với Docker Autoscaler, worker VM cần Docker Engine và được Runner Manager điều khiển để chạy job container. Worker VM không cần tự đăng ký thành một GitLab Runner riêng. Runner Manager vẫn là Runner đã đăng ký với GitLab.

Với Instance executor, job chạy trực tiếp trên worker instance. Image VM cần có Git, GitLab Runner binary và các dependency cần thiết; binary trên worker phục vụ các bước như xử lý artifact/cache và native steps, nhưng worker không tự đăng ký một Runner độc lập.

Không cài hoặc đăng ký Runner Manager trên mọi worker nếu kiến trúc đã dùng autoscaler quản lý worker. Việc để worker tự đăng ký có thể tạo thêm Runner ngoài dự kiến và làm rối cơ chế điều phối.

## 3. Chọn executor phù hợp

GitLab Runner có hai executor autoscaling chính dựa trên Fleeting:

| Executor | Cách chạy job | Khi phù hợp | Điểm cần cân nhắc |
| --- | --- | --- | --- |
| Docker Autoscaler (`docker-autoscaler`) | Tạo VM, sau đó chạy job trong Docker container trên VM | Pipeline cần image riêng cho từng job và môi trường container quen thuộc | VM image cần Docker Engine; cần quản lý Docker daemon và cấu hình container |
| Instance (`instance`) | Chạy job trực tiếp trên VM được cấp | Job cần quyền truy cập host, OS hoặc thiết bị; cần môi trường VM riêng | VM image cần GitLab Runner binary và dependency; phải quản lý dọn dẹp trạng thái host |
| Kubernetes executor | Tạo Pod cho job trong cluster; node autoscaler có thể bổ sung node khi thiếu capacity | Hệ thống đã vận hành Kubernetes và muốn co giãn ở cấp Pod/node | Cần quản lý cluster autoscaler, quota, scheduling, namespace và network policy |

Docker Autoscaler và Instance executor dùng plugin Fleeting để quản lý instance trên cloud. Kubernetes executor có mô hình khác: Runner tạo Pod, còn cluster autoscaler hoặc cơ chế node provisioning của Kubernetes quyết định khi nào bổ sung node.

Docker Machine executor (`docker+machine`) là cơ chế autoscaling cũ dựa trên Docker Machine. Với triển khai mới, nên đánh giá Docker Autoscaler hoặc Instance executor; Docker Machine dựa trên công nghệ đã bị Docker deprecated. Nếu đang vận hành hệ thống cũ, hãy kiểm tra hướng dẫn nâng cấp và tương thích của phiên bản GitLab Runner trước khi chuyển đổi.

## 4. Fleeting plugin và autoscaling resource

Fleeting là lớp trừu tượng giúp GitLab Runner làm việc với các nền tảng cung cấp instance. Plugin tương ứng hỗ trợ provider như AWS, Google Cloud hoặc Azure. Runner gọi plugin để yêu cầu tạo, lấy trạng thái, kết nối và xóa instance.

Trước khi cấu hình, cần chuẩn bị:

1. Runner Manager đã cài GitLab Runner ở phiên bản hỗ trợ executor cần dùng.
2. Fleeting plugin cho provider đã được cài trên máy Runner Manager.
3. Autoscaling resource riêng cho cấu hình Runner, ví dụ một Auto Scaling group, instance group hoặc scale set.
4. VM image/template đã cài các thành phần cần thiết.
5. IAM role/service account hoặc credential có quyền tối thiểu để tạo, xem và xóa instance.
6. Đường mạng từ Runner Manager tới worker để kết nối qua SSH hoặc giao thức được hỗ trợ.
7. Quota đủ cho số instance, vCPU, IP, disk và network dự kiến.

Mỗi cấu hình autoscaler nên có autoscaling resource riêng. Không dùng chung một nhóm instance cho nhiều Runner Manager hoặc nhiều mục `[[runners]]` cùng quản lý, vì các bộ điều phối có thể đưa ra quyết định scale trái ngược nhau và làm mất đồng bộ trạng thái.

Với những nền tảng mà Runner chịu trách nhiệm scale, hãy đặt autoscaling mode của provider ở chế độ thủ công/không tự scale và tránh thêm policy khác tự thay đổi desired capacity. Cần để một bộ điều khiển duy nhất quản lý số lượng máy.

## 5. Các tham số quyết định capacity

Trong cấu hình `[runners.autoscaler]`, các tham số quan trọng gồm:

| Tham số | Ý nghĩa | Tác động |
| --- | --- | --- |
| `capacity_per_instance` | Số job có thể chạy đồng thời trên một instance | Tăng giá trị này giúp gom nhiều job trên một VM nhưng tăng tranh chấp tài nguyên và giảm cô lập giữa job |
| `max_use_count` | Số lần instance được sử dụng trước khi được lên lịch xóa | Giá trị `1` phù hợp worker dùng một lần; `0` biểu thị không giới hạn số lần dùng |
| `max_instances` | Số instance tối đa được phép, tính cả trạng thái pending, running và deleting | Giới hạn quy mô fleet và chi phí compute |
| `plugin` | Tên Fleeting plugin được dùng | Chọn provider adapter, ví dụ `aws` hoặc `googlecloud` |

Ngoài các tham số này, cấu hình Runner còn có:

- `concurrent`: giới hạn tổng số job chạy đồng thời trên toàn bộ Runner Manager, áp dụng cho các runner đã đăng ký trong tiến trình đó.
- `limit` trong từng `[[runners]]`: giới hạn số job mà cấu hình Runner cụ thể xử lý đồng thời.
- `scale_throttle.limit` và `scale_throttle.burst`: giới hạn tốc độ tạo instance và mức burst khi nhu cầu tăng đột ngột.
- `instance_acquire_timeout`: thời gian tối đa chờ lấy được instance.

Số job tối đa theo lý thuyết bị giới hạn bởi các lớp capacity. Có thể ước lượng:

\[
J_{max} = \min(C_{global}, L_{runner}, M_{max} \times K)
\]

Trong đó:

- `C_global` là `concurrent` của Runner Manager.
- `L_runner` là `limit` của cấu hình Runner nếu có giới hạn.
- `M_max` là `max_instances`.
- `K` là `capacity_per_instance`.

Nếu `limit` của cấu hình Runner không được đặt hoặc bằng `0` (không giới hạn), xem `L_runner` là vô hạn trong phép tính và capacity sẽ bị chặn bởi các giới hạn còn lại.

Đây là giới hạn lý thuyết trước khi tính quota cloud, policy, số worker sẵn sàng và tài nguyên thực tế. Nếu `concurrent` nhỏ hơn tích `max_instances × capacity_per_instance`, một phần capacity cloud có thể không được sử dụng.

## 6. Chọn số job trên mỗi instance

`capacity_per_instance` là quyết định quan trọng giữa cô lập và hiệu quả chi phí.

**Một job trên mỗi instance (`capacity_per_instance = 1`)**:

- Mỗi job có worker riêng, giảm ảnh hưởng chéo về CPU, RAM và filesystem.
- Phù hợp job không tin cậy, job build release hoặc workload cần cô lập mạnh.
- Kết hợp `max_use_count = 1` để worker bị xóa sau một lần dùng, hạn chế dữ liệu còn sót.
- Tốn nhiều VM hơn và có thể tăng thời gian khởi động nếu không giữ idle capacity.

**Nhiều job trên mỗi instance (`capacity_per_instance > 1`)**:

- Giảm số VM cần tạo và có thể tăng mức sử dụng CPU/RAM của máy.
- Phù hợp workload cùng mức độ tin cậy và có giới hạn tài nguyên rõ ràng.
- Job có thể ảnh hưởng hiệu năng của job khác thông qua CPU, memory, disk hoặc network.
- Cần kiểm soát cgroups, concurrency, workspace và cleanup.

Không nên gom job từ project hoặc mức độ tin cậy khác nhau lên cùng VM chỉ để tiết kiệm chi phí. Với mã nguồn từ fork hoặc merge request chưa được tin cậy, ưu tiên worker ephemeral và capacity một job mỗi instance.

## 7. Giữ sẵn capacity bằng `idle_count` và `idle_time`

Tạo VM mới theo yêu cầu giúp tiết kiệm khi không có job, nhưng thời gian khởi tạo VM có thể làm job chờ. Autoscaler có thể giữ một lượng capacity nhàn rỗi để job mới bắt đầu nhanh hơn.

Trong `[[runners.autoscaler.policy]]`:

- `idle_count` là lượng capacity nhàn rỗi mục tiêu cần có sẵn cho job. Trong cấu hình autoscaler mới, giá trị này tính theo số job/capacity, không phải số VM như cơ chế autoscaling legacy.
- `idle_time` là thời gian instance được phép ở trạng thái idle trước khi bị thu hồi, nếu không cần giữ lại để đáp ứng `idle_count`.
- `periods` xác định thời gian policy có hiệu lực bằng biểu thức cron.
- `timezone` xác định múi giờ khi đánh giá `periods`.
- `scale_factor` có thể tăng idle capacity theo tỷ lệ capacity đang được sử dụng; `scale_factor_limit` giới hạn mức tăng.
- `preemptive_mode` quyết định Runner Manager chỉ yêu cầu job khi đã có instance sẵn sàng hay có thể nhận job rồi mới provision worker.

Ví dụ với `capacity_per_instance = 1`, `idle_count = 2` thường có nghĩa Runner cố giữ hai worker sẵn sàng. Nếu `capacity_per_instance = 4`, idle capacity được tính theo số slot job; không nên đọc `idle_count = 2` thành hai VM.

**Warm capacity** giúp giảm thời gian chờ nhưng phát sinh chi phí vì instance vẫn tính tiền khi không chạy job. **Scale from zero** giảm chi phí nhàn rỗi nhưng job đầu tiên phải chờ VM khởi động. Chọn điểm cân bằng theo SLA thời gian bắt đầu job và ngân sách.

## 8. Lập lịch capacity theo giờ hoạt động

Nhu cầu CI thường có quy luật theo giờ làm việc. Có thể đặt nhiều policy: giữ một ít capacity trong ngày làm việc và giảm về zero ngoài giờ.

Ví dụ:

```toml
[[runners.autoscaler.policy]]
  idle_count = 0
  idle_time = "0s"
  periods = ["* * * * *"]
  timezone = "Asia/Ho_Chi_Minh"

[[runners.autoscaler.policy]]
  idle_count = 2
  idle_time = "15m"
  periods = ["* 8-17 * * 1-5"]
  timezone = "Asia/Ho_Chi_Minh"
```

Ví dụ này đặt policy mặc định không giữ idle capacity và policy ngày làm việc từ 08:00 đến 17:59 giữ hai job slot idle tối thiểu, với thời gian idle 15 phút. Nếu nhiều policy cùng khớp, policy được khai báo sau cùng trong cấu hình là policy được sử dụng. Cần xác minh lịch cron, múi giờ và hành vi tại ranh giới thời gian trên phiên bản Runner đang triển khai.

Lịch không nên thay thế hoàn toàn dữ liệu quan sát. Nếu đội phát hành thường deploy ngoài giờ, cần có policy phù hợp hoặc cơ chế scale thủ công có kiểm soát. Nếu job đến bất thường, idle pool nhỏ vẫn có thể khiến queue tăng trong khi provider đang provision thêm máy.

## 9. Ví dụ cấu hình Docker Autoscaler

Ví dụ sau minh họa cấu hình GitLab Runner dùng Google Cloud instance group với một job trên mỗi VM. Đây là khung tham khảo; tên instance group, project, zone, plugin và quyền cloud phải thay bằng giá trị thực tế. Plugin provider có schema riêng, cần kiểm tra tài liệu Fleeting tương ứng.

```toml
concurrent = 10

[[runners]]
  name = "docker-autoscaler-builds"
  url = "https://gitlab.example.com"
  token = "<RUNNER_AUTH_TOKEN>"
  executor = "docker-autoscaler"
  shell = "sh"

  [runners.docker]
    image = "alpine:3.20"

  [runners.autoscaler]
    plugin = "googlecloud"
    capacity_per_instance = 1
    max_use_count = 1
    max_instances = 10

    [runners.autoscaler.plugin_config]
      name = "gitlab-ci-workers"
      project = "example-project"
      zone = "asia-southeast1-b"

    [runners.autoscaler.connector_config]
      username = "runner"
      use_external_addr = false

    [[runners.autoscaler.policy]]
      idle_count = 2
      idle_time = "15m"
      periods = ["* * * * *"]
      timezone = "Asia/Ho_Chi_Minh"
```

Các điểm cần hiểu:

- `executor = "docker-autoscaler"` chọn Docker Autoscaler executor.
- `plugin = "googlecloud"` chọn Fleeting plugin cho Google Cloud.
- `capacity_per_instance = 1` cấp một slot job trên mỗi VM.
- `max_use_count = 1` yêu cầu worker chỉ được dùng một lần trước khi thu hồi.
- `max_instances = 10` giới hạn tổng số instance, kể cả đang tạo hoặc xóa.
- `idle_count = 2` giữ hai slot job idle để giảm thời gian chờ.
- `concurrent = 10` đặt giới hạn tổng job của Runner Manager bằng capacity tối đa trong ví dụ.

Đối với Docker Autoscaler, VM image cần có Docker Engine và cấu hình cho phép Runner Manager kết nối tới Docker daemon trên worker. Worker không cần tự đăng ký Runner với GitLab. Cần dùng IAM/service account phù hợp và network route riêng giữa Manager với worker.

Không lưu token Runner, private key hoặc credential cloud trực tiếp trong file cấu hình được commit. Dùng secret store của host/VM Runner Manager, managed identity hoặc cơ chế credential ngắn hạn của provider. Ví dụ chỉ thể hiện cấu trúc TOML, không thay thế cấu hình provider đầy đủ.

## 10. Ví dụ Instance executor

Instance executor phù hợp khi job cần chạy trực tiếp trên VM, ví dụ build cần toolchain hệ điều hành hoặc thiết bị mà Docker container không cung cấp thuận tiện.

```toml
concurrent = 10

[[runners]]
  name = "instance-autoscaler-native"
  url = "https://gitlab.example.com"
  token = "<RUNNER_AUTH_TOKEN>"
  executor = "instance"
  shell = "bash"

  [runners.autoscaler]
    plugin = "googlecloud"
    capacity_per_instance = 1
    max_use_count = 1
    max_instances = 10

    [runners.autoscaler.plugin_config]
      name = "gitlab-native-workers"
      project = "example-project"
      zone = "asia-southeast1-b"

    [runners.autoscaler.connector_config]
      username = "runner"
      use_external_addr = false

    [[runners.autoscaler.policy]]
      idle_count = 1
      idle_time = "10m"

```

VM image cho Instance executor cần Git, GitLab Runner binary và dependency của job. Nếu dùng native steps, GitLab Runner binary trên VM cần tương thích với Runner Manager. Giữ `capacity_per_instance = 1` và `max_use_count = 1` giúp worker được tái tạo sau mỗi job, giảm rủi ro trạng thái hoặc dữ liệu từ job trước còn sót.

Khi bật VM Isolation, có thể dùng `[runners.instance].allowed_images` để giới hạn image mà job được phép yêu cầu. Đây là tùy chọn riêng của VM Isolation, không phải yêu cầu chung của mọi cấu hình Instance executor.

Các ví dụ Docker Autoscaler và Instance executor có nhiều phần cấu hình giống nhau nhưng không thể thay thế lẫn nhau mà không đổi image, kết nối và cách job chạy. Hãy chọn executor theo yêu cầu thực thi trước khi tối ưu policy.

## 11. Tính capacity và dự báo số instance

Giả sử một giờ cao điểm có tối đa 18 job đồng thời. Nếu mỗi VM chạy một job và `max_instances = 20`, hệ thống có thể phục vụ 18 job khi provider cấp đủ máy; hai slot còn lại là phần headroom cho idle hoặc trạng thái provisioning tùy policy. Nếu mỗi VM chạy ba job, về mặt số học cần ít nhất sáu VM để phục vụ 18 job, nhưng phải xác minh mỗi VM có đủ CPU, RAM, disk và network.

Ví dụ tính sơ bộ:

| Kịch bản | Số job đồng thời | Job/VM | VM đang chạy job tối thiểu |
| --- | ---: | ---: | ---: |
| Test nhẹ | 12 | 3 | 4 |
| Build trung bình | 12 | 2 | 6 |
| Build cần cô lập | 12 | 1 | 12 |
| Cao điểm | 24 | 1 | 24 |

Số VM thực tế có thể cao hơn do idle pool, instance đang khởi tạo, worker đang drain hoặc giới hạn provider. Cần tính `max_instances` bao gồm các trạng thái pending/running/deleting; không chỉ tính các VM đã sẵn sàng.

Một cách ước lượng thời gian queue:

\[
T_{start} \approx T_{queue} + T_{provision} + T_{connect} + T_{prepare}
\]

Trong đó:

- `T_queue` là thời gian job chờ được Runner nhận.
- `T_provision` là thời gian cloud tạo và khởi động VM.
- `T_connect` là thời gian Runner Manager kết nối tới worker.
- `T_prepare` là thời gian pull image, checkout source và chuẩn bị môi trường.

Idle capacity giảm phần lớn `T_provision` cho các job đầu tiên, nhưng không loại bỏ thời gian checkout hoặc pull image. Pre-bake image và cache dependency có thể giảm `T_prepare`.

## 12. Quản lý tốc độ scale-up và quota cloud

Khi nhiều job đến cùng lúc, autoscaler có thể yêu cầu tạo nhiều VM trong thời gian ngắn. Cloud provider có thể giới hạn API rate, quota vCPU, quota instance theo vùng hoặc khả năng cấp loại máy cụ thể.

`scale_throttle` cho phép giới hạn tốc độ tạo instance:

```toml
[runners.autoscaler.scale_throttle]
  limit = 2
  burst = 10
```

Ví dụ minh họa đặt tốc độ tạo mới ở mức 2 instance/giây và cho phép burst tối đa 10 theo cơ chế quota token. Cấu hình thực tế cần điều chỉnh theo giới hạn API, quota và khả năng provision của provider. Nếu đặt quá thấp, job queue kéo dài; nếu đặt quá cao, provider có thể trả lỗi throttling hoặc Runner tạo tải đột biến lên API.

Trước khi tăng `max_instances`, kiểm tra:

- Quota vCPU và số VM theo region/zone.
- Quota IP, disk, load balancer, network interface và storage.
- Hạn mức API tạo instance và thao tác autoscaling group.
- Khả năng cấp đúng machine type hoặc accelerator.
- Chi phí tối đa nếu toàn bộ `max_instances` cùng hoạt động.
- Chính sách ngân sách và cảnh báo vượt ngưỡng.

`max_instances` chỉ là giới hạn ở Runner; provider vẫn có thể từ chối tạo máy vì quota hoặc capacity vùng. Vì vậy, hãy thiết kế fallback region/zone hoặc loại máy nếu workload cho phép.

## 13. Scale-down và thu hồi instance an toàn

Scale-down cần tránh xóa worker đang chạy job. Autoscaler theo dõi trạng thái instance và chỉ thu hồi máy idle khi vượt quá policy hoặc đã đạt `max_use_count`.

Các nguyên tắc:

- Để Runner quản lý lifecycle; không dùng script cloud bên ngoài xóa ngẫu nhiên VM trong nhóm.
- Không để autoscaling policy khác của provider tự scale-in các máy đang có job.
- Bảo vệ instance đang được sử dụng khỏi scale-in ngoài ý muốn.
- Dùng `max_use_count = 1` cho worker cần ephemeral isolation; dùng giá trị cao hơn chỉ khi chấp nhận tái sử dụng và có cleanup đáng tin cậy.
- Đặt `idle_time` đủ để hấp thụ các đợt job ngắn liên tiếp nhưng không giữ máy quá lâu khi queue trống.
- Theo dõi instance ở trạng thái deleting hoặc pending quá lâu để xử lý rò rỉ tài nguyên.

Với AWS Auto Scaling group do Runner điều khiển, cấu hình provider phải phù hợp với autoscaler của Runner: desired/minimum capacity cho phép Runner đưa nhóm về 0, maximum capacity không thấp hơn `max_instances`, tránh scaling policy khác thay đổi desired capacity và bật scale-in protection để provider không tự xóa worker đang chạy job. Các yêu cầu cụ thể cần đối chiếu hướng dẫn provider và phiên bản plugin.

Với Azure scale set hoặc Google Cloud instance group, đặt autoscaling mode theo hướng dẫn GitLab để Runner là bộ điều khiển scale. Ví dụ GitLab yêu cầu chế độ manual/do not autoscale cho các cấu hình tương ứng. Không bật autoscaling độc lập trên cùng resource nếu Runner đang quản lý desired capacity.

## 14. Thiết kế VM image và bootstrap nhanh

Thời gian khởi động worker ảnh hưởng trực tiếp đến thời gian bắt đầu job. Một VM image được chuẩn bị tốt giúp giảm công việc cài đặt ở mỗi lần tạo instance.

Image nên có:

- Phiên bản hệ điều hành được hỗ trợ và đã vá bảo mật.
- Docker Engine với cấu hình phù hợp nếu dùng Docker Autoscaler.
- GitLab Runner binary nếu dùng Instance executor hoặc native steps cần binary.
- Chứng chỉ CA và cấu hình proxy cần thiết.
- Dependency phổ biến có thể pre-bake mà không chứa credential.
- Agent giám sát và log theo chuẩn vận hành.
- Script bootstrap tối thiểu, có thể chạy lặp lại và kiểm tra trạng thái.

Không bake token Runner, private key, cloud access key hoặc secret project vào image. Dùng managed identity hoặc credential ngắn hạn được cấp khi worker khởi động. Cập nhật image theo lịch, pin version và kiểm thử image mới trên Runner staging trước khi thay production.

Nếu worker khởi động nhưng chưa sẵn sàng, có thể cấu hình `instance_ready_command` để kiểm tra và chuẩn bị máy. Nếu lệnh kiểm tra thất bại, Runner có thể loại bỏ instance đó thay vì giao job lên một máy chưa hoạt động đúng.

## 15. Bảo mật fleet autoscaling

Autoscaling tạo và xóa máy liên tục, vì vậy bảo mật cần được áp dụng ngay từ image, identity, network đến quá trình cleanup.

- Dùng IAM role/service account có quyền tối thiểu trên đúng autoscaling resource.
- Không dùng chung cloud credential có quyền quản trị toàn account cho mọi job.
- Tách Runner pool cho pipeline không tin cậy và pipeline release/deploy.
- Với job không tin cậy, ưu tiên một job trên mỗi worker và `max_use_count = 1`.
- Chỉ cho Runner Manager kết nối worker qua private network hoặc kênh quản trị được kiểm soát.
- Không mở SSH/RDP của worker ra Internet nếu không cần; giới hạn nguồn truy cập là Runner Manager.
- Không đưa secret vào image, user data/log hoặc metadata có thể đọc từ job.
- Dọn workspace, container, volume và file tạm trước khi tái sử dụng worker.
- Nếu không bảo đảm cleanup, thu hồi VM sau job thay vì tái sử dụng.
- Dùng protected Runner và protected ref cho job có quyền publish/deploy.

Worker ephemeral không tự động đồng nghĩa an toàn. Nếu nhiều job cùng chạy trên một instance, chúng có thể ảnh hưởng lẫn nhau. Nếu VM image chứa credential dài hạn hoặc network có quyền truy cập production, job vẫn có thể làm lộ tài nguyên đó.

## 16. Cache và artifact trong môi trường ephemeral

Worker bị xóa sau mỗi job có thể mất cache local. Nếu muốn giữ lợi ích cache giữa các worker, dùng distributed cache ở object storage như S3, GCS hoặc Azure Blob theo cấu hình Runner.

Phân biệt:

- **Cache:** dữ liệu có thể tái tạo, giúp job sau giảm tải dependency hoặc build lại.
- **Artifact:** đầu ra của job cần được lưu và chuyển cho job khác hoặc người dùng.
- **Local workspace:** file trên worker; có thể biến mất khi worker bị thu hồi.

Không dựa vào local disk để lưu dữ liệu cần tồn tại qua vòng đời worker. Đặt cache key có kiểm soát, tránh chia sẻ cache ghi bởi pipeline không tin cậy với job release tin cậy. Đặt expiration cho cache/artifact và theo dõi chi phí object storage.

Với `max_use_count = 1`, distributed cache càng quan trọng nếu muốn tái sử dụng dependency giữa các VM. Tuy nhiên, cache hit vẫn phụ thuộc network và object storage; cần đo thời gian download/extract so với cài dependency từ đầu.

## 17. Tối ưu chi phí và hiệu năng

Chi phí autoscaling không chỉ là thời gian VM chạy job. Cần tính cả idle pool, thời gian khởi động, disk, snapshot/image, network egress và cache storage.

Một mô hình ước lượng đơn giản:

\[
C_{total} = C_{busy} + C_{idle} + C_{storage} + C_{network} + C_{operations}
\]

Trong đó:

- `C_busy`: chi phí instance trong lúc chạy job.
- `C_idle`: chi phí worker giữ sẵn nhưng chưa chạy job.
- `C_storage`: disk, snapshot, image và object storage cache.
- `C_network`: truyền dữ liệu, NAT, egress hoặc private connectivity.
- `C_operations`: chi phí vận hành Runner Manager, monitoring và bảo trì image.

Các biện pháp tối ưu:

1. Giữ `idle_count` nhỏ lúc đầu, tăng dần theo số liệu queue time.
2. Dùng policy theo giờ để giảm idle capacity ngoài giờ làm việc.
3. Pre-bake image và dependency phổ biến để giảm thời gian bootstrap.
4. Chọn machine type theo workload CPU/RAM thực tế, tránh cấp máy quá lớn.
5. Dùng `capacity_per_instance` lớn hơn 1 chỉ cho job cùng mức độ tin cậy và có đủ tài nguyên.
6. Giảm checkout depth, tối ưu cache và artifact để giảm thời gian job chiếm worker.
7. Đặt `max_instances` để giới hạn chi phí cực đại.
8. Theo dõi instance idle vượt `idle_time` hoặc instance không được xóa.

Không tối ưu chi phí bằng cách giảm idle capacity về 0 nếu SLA yêu cầu job bắt đầu gần như ngay lập tức. Ngược lại, không giữ nhiều worker idle chỉ vì queue đôi lúc tăng đột biến; hãy đo phân phối job theo thời gian và chọn mục tiêu hợp lý.

## 18. Theo dõi fleet và hiệu quả autoscaling

Autoscaling cần được giám sát ở cả GitLab Runner và cloud provider. Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa | Dùng để quyết định |
| --- | --- | --- |
| Job queue wait time | Thời gian job chờ trước khi bắt đầu | Tăng idle pool hoặc capacity nếu queue cao kéo dài |
| Provisioning duration | Thời gian từ yêu cầu tạo đến khi VM sẵn sàng | Tối ưu image, zone, bootstrap hoặc provider |
| Active instances | Số VM đang chạy job | Theo dõi tải thực tế và mức sử dụng |
| Idle capacity | Số slot job sẵn sàng nhưng chưa dùng | Điều chỉnh `idle_count` và `idle_time` |
| Pending/deleting instances | Máy đang tạo hoặc thu hồi | Phát hiện provider API chậm hoặc tài nguyên bị kẹt |
| Job acquisition failures | Lỗi Runner không lấy được worker | Kiểm tra quota, plugin, kết nối và state đồng bộ |
| CPU/RAM/disk utilization | Mức sử dụng worker | Chọn machine type và capacity_per_instance |
| Cost per successful job | Chi phí hạ tầng trên mỗi job thành công | So sánh policy, image và cache |

Theo dõi log Runner Manager, log Fleeting plugin và sự kiện autoscaling group/instance group. Khi job queue tăng nhưng instance count không tăng, kiểm tra `max_instances`, `concurrent`, `limit`, quota provider và scale throttle. Khi VM tăng nhưng job không chạy, kiểm tra health/ready command, kết nối SSH/WinRM, Docker daemon và runner executor.

## 19. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Job chờ lâu dù cloud còn quota | `concurrent`, `limit` hoặc `max_instances` quá thấp | Kiểm tra các giới hạn capacity từ Runner tới provider |
| Runner không tạo thêm VM | Plugin thiếu quyền, cấu hình sai hoặc quota hết | Kiểm tra log plugin, IAM/service account và quota vùng |
| `instance acquire timeout` | VM không provision kịp hoặc không chuyển sang ready | Kiểm tra provider events, image boot, network và `instance_acquire_timeout` |
| Worker tạo xong nhưng Runner không kết nối được | Sai SSH/WinRM, firewall hoặc địa chỉ nội bộ/ngoại bộ | Kiểm tra `connector_config`, route, security group và username/key |
| Worker bị xóa khi job đang chạy | Provider autoscaling policy khác tự scale-in | Để Runner là bộ điều khiển duy nhất; bật cơ chế bảo vệ scale-in phù hợp |
| Số VM vượt dự kiến | Có nhiều controller dùng chung resource hoặc policy sai | Dùng autoscaling resource riêng và kiểm tra state/provider events |
| Job trên cùng VM ảnh hưởng lẫn nhau | `capacity_per_instance` cao so với tài nguyên hoặc mức tin cậy | Giảm capacity, tăng machine type hoặc tách Runner pool |
| Worker idle không bị thu hồi | `idle_time`, `idle_count` hoặc cron policy không phù hợp | Kiểm tra policy khớp, timezone và thứ tự policy |
| Job đầu tiên trong ngày chờ quá lâu | Scale from zero hoặc idle pool bằng 0 | Tăng `idle_count` trong giờ cao điểm hoặc dùng policy theo giờ |
| Chi phí cao ngoài giờ | Idle pool giữ máy quá lâu hoặc scale-down không hoạt động | Giảm idle count, idle time và kiểm tra instance không được xóa |
| Worker có trạng thái cũ từ job trước | VM được tái sử dụng nhưng cleanup chưa đủ | Dùng `max_use_count = 1` hoặc cải thiện cleanup/health check |
| Provider API bị throttling | Tạo quá nhiều instance cùng lúc | Điều chỉnh `scale_throttle.limit`/`burst`, scale theo đợt và kiểm tra quota |

## 20. Quy trình triển khai autoscaling runner

Có thể triển khai theo các bước sau:

1. **Đo nhu cầu:** thu thập số job đồng thời, queue time, thời gian job và lịch cao điểm.
2. **Chọn executor:** Docker Autoscaler, Instance executor hoặc Kubernetes executor theo yêu cầu job.
3. **Chuẩn bị provider:** tạo autoscaling resource riêng, quota, IAM/service account và network.
4. **Chuẩn bị image:** cài runtime/dependency, hardening, logging và bootstrap.
5. **Cài plugin:** cài Fleeting plugin tương ứng trên Runner Manager.
6. **Đặt capacity:** tính `concurrent`, `limit`, `max_instances`, `capacity_per_instance` và `max_use_count`.
7. **Đặt policy:** chọn `idle_count`, `idle_time`, periods, timezone và scale throttle.
8. **Kiểm tra bảo mật:** tách runner untrusted/protected, giới hạn quyền cloud và kết nối worker.
9. **Chạy thử tải:** mô phỏng queue thấp, cao điểm, job dài, job bị hủy và provider lỗi.
10. **Quan sát chi phí:** theo dõi idle time, cost/job, queue time và tỷ lệ provision failure.
11. **Điều chỉnh:** thay đổi policy theo số liệu, sau đó ghi lại cấu hình và quy trình rollback.

Không nên đưa autoscaling trực tiếp vào toàn bộ pipeline production ngay lần đầu. Hãy thử với một Runner pool riêng, workload có thể phục hồi và giới hạn chi phí rõ ràng trước khi mở rộng.

## 21. Tình huống tự kiểm tra

**Tình huống 1:** Một Runner có `max_instances = 10`, `capacity_per_instance = 2`, nhưng `concurrent = 8`. Số job chạy đồng thời tối đa theo cấu hình Runner Manager là bao nhiêu?

**Trả lời:** Tối đa 8 job vì `concurrent` là giới hạn toàn cục và thấp hơn capacity lý thuyết 10 × 2 = 20 job. Provider không thể làm Runner chạy vượt giới hạn `concurrent`.

**Tình huống 2:** Policy mới có `idle_count = 3` và `capacity_per_instance = 1`. Giá trị này biểu thị điều gì?

**Trả lời:** Runner cố giữ ba slot job idle sẵn sàng; với một job trên mỗi instance, điều này thường tương ứng ba VM idle. Trong autoscaler mới, `idle_count` là số job capacity, không phải số VM trong mọi cấu hình.

**Tình huống 3:** Nhóm muốn chạy pipeline từ fork không tin cậy nhưng đang dùng `capacity_per_instance = 4`. Rủi ro chính là gì?

**Trả lời:** Nhiều job có thể cùng chia sẻ một VM và ảnh hưởng lẫn nhau qua tài nguyên hoặc trạng thái host. Nên tách Runner pool và dùng worker ephemeral với một job mỗi instance cho workload không tin cậy.

**Tình huống 4:** Job queue tăng nhưng số VM không tăng. Những giới hạn nào cần kiểm tra?

**Trả lời:** Kiểm tra `concurrent`, `limit`, `max_instances`, `capacity_per_instance`, quota provider, IAM permission, scale throttle và log Fleeting plugin.

**Tình huống 5:** Runner giữ nhiều VM idle vào ban đêm dù không có job. Có thể điều chỉnh thế nào?

**Trả lời:** Dùng policy theo `periods` và `timezone` để giảm `idle_count` ngoài giờ, giảm `idle_time` và xác minh không có controller khác giữ desired capacity hoặc ngăn scale-down.

## Kết luận

Hạ tầng runner tự co giãn giúp GitLab CI/CD cấp thêm worker khi job tăng và thu hồi máy khi nhu cầu giảm. Docker Autoscaler và Instance executor dùng Fleeting plugin để quản lý instance; `capacity_per_instance`, `max_use_count`, `max_instances`, `concurrent`, `idle_count` và `idle_time` quyết định năng lực, mức cô lập và chi phí. Một triển khai đáng tin cậy cần chỉ có một bộ điều khiển scale, image worker được chuẩn bị và bảo vệ, quota phù hợp, policy theo lịch, cache/artifact ngoài worker và giám sát queue/provisioning/cost. Hãy bắt đầu với một Runner pool riêng, đo thời gian chờ và chi phí thực tế rồi điều chỉnh capacity theo nhu cầu.

## Tài liệu tham khảo

- [GitLab Runner: Docker Autoscaler executor](https://docs.gitlab.com/runner/executors/docker_autoscaler/)
- [GitLab Runner: Instance executor](https://docs.gitlab.com/runner/executors/instance/)
- [GitLab Runner: Advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/)
- [GitLab Runner: Docker Machine autoscale configuration](https://docs.gitlab.com/runner/configuration/autoscale/)
