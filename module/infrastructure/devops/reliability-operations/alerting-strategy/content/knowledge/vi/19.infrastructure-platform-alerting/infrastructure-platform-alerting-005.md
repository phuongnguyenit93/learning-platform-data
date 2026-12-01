# Phân biệt khởi động lại dự kiến với lỗi lặp lại của tiến trình

Một tiến trình khởi động lại không tự động có nghĩa là dịch vụ đang gặp sự cố. Khi triển khai phiên bản mới, thay cấu hình, bảo trì node hoặc mở rộng cụm, nền tảng có thể chủ động thay thế hay khởi động lại workload. Ngược lại, một tiến trình liên tục thoát rồi được supervisor hoặc bộ điều phối khởi động lại có thể là dấu hiệu ứng dụng crash, hết bộ nhớ, lỗi phụ thuộc hoặc health check thất bại.

Nếu chỉ cảnh báo theo số lần restart, đội trực sẽ nhận nhiều thông báo không cần thiết trong các đợt triển khai bình thường. Nếu bỏ qua mọi restart trong thời gian bảo trì, một lỗi thật có thể bị che khuất. Cần kết hợp tín hiệu tiến trình với sự kiện triển khai, trạng thái điều phối, mức độ ảnh hưởng người dùng và thời gian phục hồi để xác định đúng ngữ cảnh.

Bài học thuộc chương **Hạ tầng và nền tảng** của module **DEVOPS_ALERTING_STRATEGY**. Module hướng dẫn thiết kế cảnh báo vận hành có thể hành động từ sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng; đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền cảnh báo. Việc phân biệt restart dự kiến với lỗi lặp lại giúp cảnh báo phản ánh hành vi thật của nền tảng và dẫn người trực tới hành động phù hợp.

## 1. Phân biệt các loại restart

Trước khi đặt ngưỡng cảnh báo, cần phân biệt ba sự kiện thường bị gọi chung là “restart”:

| Sự kiện | Điều gì xảy ra | Dấu hiệu thường gặp |
|---|---|---|
| Restart tiến trình | Một process kết thúc và được supervisor khởi chạy lại trong cùng môi trường thực thi | PID thay đổi, bộ đếm restart tăng, thời gian chạy ngắn |
| Thay thế instance hoặc container | Bộ điều phối tạo instance mới và kết thúc instance cũ | Pod/container ID hoặc tên instance thay đổi; workload được rollout |
| Khởi động lại máy hoặc node | Hệ điều hành hoặc máy ảo khởi động lại, kéo theo nhiều workload | Boot ID thay đổi, node NotReady rồi Ready, nhiều dịch vụ cùng gián đoạn |

Các loại này có quan hệ nhưng không tương đương. Ví dụ, một rolling deployment thường tạo Pod mới rồi kết thúc Pod cũ; đó là thay thế instance có kế hoạch, không nhất thiết là container bên trong Pod cũ bị crash. Một container bị liveness probe thất bại có thể được khởi động lại trong cùng Pod. Một node reboot có thể làm nhiều Pod bị di chuyển hoặc tạo lại.

Vì vậy, cần xác định chính xác chỉ số đang đếm điều gì: số lần process khởi chạy, số lần container restart, số lần Pod được tạo mới hay số lần node reboot. Không cộng các bộ đếm khác nghĩa vào một ngưỡng duy nhất.

## 2. Nhận diện khởi động lại dự kiến

Restart dự kiến là hành động nằm trong một thay đổi hoặc quy trình vận hành đã được lên kế hoạch, có phạm vi, thời gian và người chịu trách nhiệm. Một số tình huống phổ biến:

- **Rolling deployment:** thay phiên bản ứng dụng theo từng nhóm instance để duy trì năng lực phục vụ.
- **Thay đổi cấu hình hoặc secret:** workload cần được tạo lại để nạp cấu hình mới.
- **Bảo trì nền tảng:** nâng cấp kernel, runtime, Kubernetes node, hypervisor hoặc hệ điều hành.
- **Drain và di chuyển node:** workload được scheduler chuyển sang node khác trước khi node bảo trì.
- **Scale in hoặc autoscaling:** instance bị loại bỏ theo chính sách khi nhu cầu giảm, với điều kiện ứng dụng hỗ trợ shutdown an toàn.
- **Restart theo lịch:** tác vụ vận hành được phê duyệt yêu cầu khởi động lại một dịch vụ vào cửa sổ xác định.
- **Thay thế instance lỗi theo cơ chế tự phục hồi:** nền tảng chủ động tạo instance khác sau khi phát hiện host hoặc instance không còn khỏe. Đây là hành động tự động, nhưng nguyên nhân ban đầu vẫn cần được phân loại; không nên mặc định mọi trường hợp tự phục hồi đều là bảo trì bình thường.

Một restart có thể được xem là dự kiến khi có đủ ngữ cảnh kiểm chứng:

1. Có change, deployment, maintenance window hoặc sự kiện điều phối tương ứng.
2. Dịch vụ, môi trường, workload và phạm vi instance khớp với kế hoạch.
3. Thời điểm restart nằm trong cửa sổ đã thông báo.
4. Số lượng instance bị thay thế và tốc độ rollout nằm trong giới hạn cho phép.
5. Instance mới trở nên Ready/healthy trong thời gian dự kiến.
6. Năng lực phục vụ và SLI của người dùng vẫn nằm trong ngưỡng chấp nhận được.
7. Đợt thay đổi hoàn tất, không có vòng lặp restart ngoài kế hoạch.

Chỉ có dòng thông báo “deployment started” không đủ để phân loại mọi restart tiếp theo là bình thường. Một rollout có thể kích hoạt lỗi cấu hình làm toàn bộ container mới crash. Cần theo dõi cả tiến độ rollout, trạng thái instance mới và sức khỏe dịch vụ trong suốt thay đổi.

## 3. Nhận diện lỗi lặp lại của tiến trình

Lỗi lặp lại xảy ra khi process thoát bất thường hoặc không thể duy trì trạng thái hoạt động, sau đó bị supervisor, container runtime hay bộ điều phối khởi chạy lại. Các dấu hiệu đáng chú ý gồm:

- Bộ đếm restart tăng liên tục trong một cửa sổ ngắn.
- Thời gian sống của mỗi instance rất ngắn; process vừa Ready đã thoát.
- Trạng thái CrashLoopBackOff, Error, OOMKilled hoặc tương đương xuất hiện lặp lại.
- Exit code hoặc termination reason bất thường, đặc biệt khi lặp cùng một mẫu.
- Liveness probe liên tục thất bại và dẫn tới restart.
- Ứng dụng khởi động được nhưng không kết nối được database, broker, secret store hoặc dịch vụ phụ thuộc.
- Tài nguyên tăng nhanh tới giới hạn, ví dụ memory vượt limit hoặc file descriptor cạn.
- Một nhóm instance cùng lỗi sau một thay đổi, hoặc một instance tiếp tục restart dù rollout đã kết thúc.
- Người dùng thấy tăng 5xx, timeout, latency hoặc giao dịch thất bại cùng thời điểm.

Các nguyên nhân thường gặp:

| Nhóm nguyên nhân | Ví dụ | Bằng chứng cần tìm |
|---|---|---|
| Lỗi ứng dụng | Panic, exception không được xử lý, lỗi khởi tạo | Stack trace, log cuối trước khi thoát, exit status |
| Tài nguyên | OOM, CPU starvation, file descriptor hoặc disk đầy | Memory working set, limit, kernel/runtime event, tài nguyên node |
| Phụ thuộc | Database từ chối kết nối, DNS lỗi, broker không sẵn sàng | Timeout, connection error, dependency metrics |
| Health check | Liveness probe quá nhạy, endpoint kiểm tra sai, timeout quá ngắn | Probe event, latency endpoint, cấu hình probe |
| Cấu hình hoặc secret | Biến môi trường sai, secret hết hạn, quyền truy cập thiếu | Config revision, secret version, log khởi tạo |
| Nền tảng | Runtime lỗi, node pressure, storage hoặc network bất ổn | Node condition, runtime log, event của nền tảng |

Không kết luận nguyên nhân chỉ từ exit code. Ví dụ, mã 137 thường gắn với SIGKILL và có thể liên quan OOM, nhưng cũng có thể do một tác nhân chủ động gửi kill. Mã 143 thường biểu thị SIGTERM và hay gặp trong shutdown có kiểm soát, nhưng vẫn cần kiểm tra ai gửi tín hiệu và vì sao. Exit code 0 có thể là kết thúc bình thường của một job, hoặc là lỗi thiết kế nếu một service dài hạn thoát sạch rồi bị restart policy khởi chạy lại liên tục.

### 3.1. Phân biệt readiness, liveness và startup probe

Trong Kubernetes, ba loại probe có mục đích khác nhau:

- **Readiness probe** cho biết container có thể nhận traffic hay chưa. Readiness thất bại thường loại Pod khỏi endpoint phục vụ; bản thân nó không khởi động lại container.
- **Liveness probe** xác định process có còn sống và có khả năng tiếp tục hoạt động hay không. Liveness thất bại đủ số lần có thể khiến kubelet restart container.
- **Startup probe** dành thời gian cho ứng dụng khởi động chậm. Khi startup probe được cấu hình, liveness và readiness chưa chạy cho tới khi startup probe thành công.

Nếu readiness liên tục thất bại, người dùng có thể bị ảnh hưởng dù restart count không tăng. Nếu liveness probe kiểm tra một dependency chập chờn, ứng dụng có thể bị restart hàng loạt dù process vẫn hoạt động. Vì vậy, cần xem sự kiện probe, log ứng dụng và mục tiêu của từng probe trước khi tăng ngưỡng hoặc tắt kiểm tra.

## 4. Thu thập ngữ cảnh trước khi phân loại

Một bộ tín hiệu đủ dùng nên trả lời được: process nào đã restart, restart vì lý do gì, sự kiện nào xảy ra cùng thời điểm, và người dùng có bị ảnh hưởng không?

### 4.1. Tín hiệu cấp process và container

Thu thập tối thiểu:

- Restart counter và thời điểm restart gần nhất.
- Thời gian sống của process/container trước mỗi lần thoát.
- Exit code, termination reason và signal nếu có.
- PID, container ID, Pod UID hoặc instance ID để phân biệt process restart với instance replacement.
- Trạng thái hiện tại: Running, Ready, NotReady, Waiting, Terminated hoặc trạng thái tương đương.
- Số lần khởi động thất bại và thời gian backoff.
- CPU, memory, throttling, memory limit, disk và file descriptor.
- Log hiện tại và log của lần chạy trước.

Với workload ngắn hạn như batch job, process kết thúc sau khi hoàn thành có thể là hành vi đúng. Phải biết workload là daemon/service, worker chạy liên tục hay job có thời điểm bắt đầu và kết thúc.

### 4.2. Sự kiện nền tảng và thay đổi

Đối chiếu thời điểm restart với:

- Deployment, rollout, rollback và phiên bản image.
- Thay đổi config, secret, feature flag hoặc biến môi trường.
- Lịch bảo trì, node drain, node reboot và autoscaling.
- Sự kiện scheduler, container runtime, kubelet hoặc systemd.
- Thay đổi giới hạn tài nguyên, probe, restart policy hoặc affinity.
- Thay đổi trên dependency, network, DNS, storage và quyền truy cập.

Dùng một mốc thời gian thống nhất. Sai lệch đồng hồ giữa node, log collector và hệ thống cảnh báo có thể làm sự kiện trông như xảy ra trước hoặc sau nguyên nhân thật.

### 4.3. Tín hiệu sức khỏe và ảnh hưởng người dùng

Đặt restart cạnh các SLI liên quan:

- Availability và tỷ lệ giao dịch thành công.
- Error rate, timeout và latency theo percentile.
- Số instance Ready so với desired replicas.
- Traffic và năng lực xử lý còn lại trong lúc rollout.
- Queue lag, consumer lag và tuổi công việc tồn đọng.
- Dependency error rate và saturation.

Một process restart đơn lẻ có thể không ảnh hưởng người dùng nếu còn đủ replica và traffic được chuyển hướng an toàn. Ngược lại, một restart duy nhất ở thành phần đơn lẻ quan trọng có thể gây gián đoạn toàn dịch vụ. Mức độ nghiêm trọng phải dựa trên tác động và dự phòng thực tế, không chỉ số lần restart.

## 5. Quy trình phân loại và xử lý

Thực hiện theo thứ tự sau để tránh kết luận vội:

1. **Xác định đối tượng:** process, container, Pod, instance hay node đã restart? Xác định service, môi trường, namespace và workload.
2. **Kiểm tra kế hoạch:** tìm deployment/change ID, maintenance window, autoscaling event hoặc node operation có thời điểm và phạm vi tương ứng.
3. **Kiểm tra nguyên nhân kết thúc:** xem termination reason, exit code, signal, log cuối, probe event và tài nguyên trước restart.
4. **Đối chiếu chuỗi thời gian:** so sánh restart với deploy, config change, dependency failure, node event và SLI.
5. **Đánh giá mức ảnh hưởng:** kiểm tra replica Ready, traffic, availability, error rate, latency và backlog.
6. **Phân loại:** restart dự kiến đã được kiểm chứng; restart bất thường; hoặc chưa đủ bằng chứng.
7. **Hành động:** với restart dự kiến, theo dõi tiến độ và tác động; với lỗi lặp lại, mở điều tra theo runbook, giảm tác động và thông báo đúng đội.
8. **Xác minh sau xử lý:** xác nhận restart rate trở về nền, instance ổn định, rollout hoàn tất và SLI phục hồi.

Nếu chưa đủ dữ liệu để phân loại, giữ trạng thái **chưa xác định**. Cảnh báo nên nêu rõ thiếu ngữ cảnh nào, ví dụ không tìm thấy change ID hoặc chưa thu được termination reason. Đừng tự động hạ mức nghiêm trọng chỉ vì restart xảy ra gần thời điểm triển khai.

## 6. Thiết kế cảnh báo có ngữ cảnh

### 6.1. Không dùng một ngưỡng restart cho mọi workload

Một worker có thể restart một lần mỗi lần cập nhật cấu hình; một API có thể yêu cầu gần như không restart ngoài rollout; một batch job có thể khởi chạy mỗi giờ. Ngưỡng phải được đặt theo loại workload, tần suất thay đổi, mức dự phòng và SLO.

Nên kết hợp nhiều điều kiện:

- Số restart tăng trong cửa sổ ngắn.
- Trạng thái hiện tại đang chờ, crash hoặc chưa Ready.
- Uptime ngắn lặp lại hoặc backoff tăng.
- Tỷ lệ replica Ready thấp hơn mục tiêu.
- SLI hoặc error budget burn rate xấu đi.
- Không có change event hợp lệ khớp với service, workload và thời điểm.

Một cảnh báo chỉ dựa trên bộ đếm restart có thể hữu ích ở mức thông tin, nhưng để page đội trực nên có thêm bằng chứng về lỗi kéo dài hoặc tác động dịch vụ.

### 6.2. Ví dụ truy vấn Prometheus cho Kubernetes

Các metric dưới đây thường có từ kube-state-metrics. Tên metric, label và cách scrape phụ thuộc phiên bản/cấu hình, vì vậy cần kiểm tra dữ liệu thực tế trước khi đưa vào rule.

Phát hiện container restart tăng trong 10 phút:

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[10m])
) > 2
~~~

Phát hiện container đang ở trạng thái CrashLoopBackOff:

~~~promql
kube_pod_container_status_waiting_reason{
  reason="CrashLoopBackOff"
} == 1
~~~

Phát hiện termination reason là OOMKilled:

~~~promql
kube_pod_container_status_last_terminated_reason{
  reason="OOMKilled"
} == 1
~~~

Đây là ví dụ điều kiện tín hiệu, chưa phải rule hoàn chỉnh cho mọi cụm. Trong triển khai thật, cần giới hạn theo namespace/workload phù hợp, lọc job có vòng đời ngắn, đặt for theo độ trễ chấp nhận được, thêm nhãn owner/service và kết hợp replica availability hoặc SLI. Không dùng increase(...) > 2 như ngưỡng mặc định cho mọi dịch vụ.

### 6.3. Phân tầng mức độ cảnh báo

Có thể tổ chức cảnh báo thành ba cấp:

| Mức | Điều kiện điển hình | Hành động |
|---|---|---|
| Thông tin | Restart khớp rollout/bảo trì đã đăng ký, dịch vụ vẫn khỏe | Ghi nhận sự kiện, theo dõi rollout |
| Cảnh báo | Restart tăng bất thường hoặc instance chưa Ready nhưng chưa có ảnh hưởng rõ ràng | Gửi tới đội sở hữu workload, kiểm tra log và sự kiện |
| Page | Crash loop kéo dài, thiếu replica, hoặc SLI người dùng vi phạm/nguy cơ vi phạm SLO | Đánh thức đội trực, giảm tác động và chạy runbook |

Ví dụ: một container restart hai lần trong lúc rolling update có thể chỉ cần ghi nhận nếu replica vẫn đủ và SLI bình thường. Cùng hai lần restart ở service chỉ có một replica, kèm 5xx tăng, có thể cần page ngay. Mức cảnh báo phải phản ánh rủi ro của dịch vụ.

### 6.4. Gắn nhãn và nội dung alert

Nhãn hữu ích có thể gồm:

- service, environment, namespace, workload.
- owner hoặc đội trực chịu trách nhiệm.
- severity và loại tín hiệu như restart, crashloop, oom.
- change_id hoặc maintenance_id nếu sự kiện đã được đăng ký.

Phần mô tả nên chứa:

- Tên workload và instance bị ảnh hưởng.
- Số lần restart và khoảng thời gian đo.
- Restart gần nhất, termination reason và exit code nếu có.
- Trạng thái replica Ready/desired.
- Change event khớp hoặc thông tin cho biết chưa tìm thấy change.
- Liên kết dashboard, log, event và runbook.
- Hành động đầu tiên cần thực hiện.

Ví dụ nội dung alert:

~~~text
Tiêu đề: Restart bất thường của payment-worker
Service: payment
Workload: payment-worker
Environment: production
Số restart: 4 trong 10 phút
Termination reason gần nhất: OOMKilled
Change ID khớp: không tìm thấy
Tác động: consumer lag tăng, giao dịch chờ xác nhận tăng
Hành động: kiểm tra memory limit, log lần chạy trước và queue lag
Runbook: liên kết runbook của payment-worker
~~~

## 7. Giảm nhiễu mà không che lỗi thật

Grouping, inhibition và silence giúp đội trực nhận cảnh báo có ngữ cảnh, nhưng phải giới hạn theo đúng sự kiện.

**Grouping:** gộp các cảnh báo restart của cùng workload hoặc cùng đợt rollout để tránh gửi một notification cho từng Pod. Giữ lại thông tin instance và termination reason trong nội dung nhóm để người trực biết phạm vi.

**Inhibition:** có thể hạ hoặc chặn alert cấp instance khi một alert cấp service đã giải thích cùng một sự cố và người nhận đã có đủ thông tin. Không inhibition một alert OOM độc lập chỉ vì đang có deployment alert; hai sự kiện có thể có nguyên nhân khác nhau.

**Silence:** chỉ áp dụng cho service/workload/environment cụ thể, có change ID, người sở hữu và thời điểm hết hạn. Không silence toàn namespace hoặc toàn cụm chỉ vì đang bảo trì một nhóm node.

Trong cửa sổ restart dự kiến, vẫn giữ các cảnh báo bảo vệ tác động người dùng, SLO, thiếu replica và rollout không tiến triển. Nếu restart vượt số lượng, vượt thời gian, không có instance mới Ready hoặc SLI xấu đi, cảnh báo bất thường phải được kích hoạt dù maintenance window vẫn đang mở.

Sau khi thay đổi kết thúc, xác nhận silence đã hết hạn hoặc gỡ đúng cách. Cảnh báo tạm thời cần có chủ sở hữu và thời điểm rà soát; không để một ngoại lệ vận hành trở thành cấu hình che giấu vĩnh viễn.

## 8. Ví dụ thực tế

### 8.1. Rolling deployment có kế hoạch

Một API có sáu replica. Đội triển khai phiên bản mới theo rolling update, mỗi lượt thay một Pod. Trong quá trình rollout:

- Pod cũ nhận tín hiệu shutdown, kết thúc có kiểm soát.
- Pod mới được tạo từ image mới và phải vượt qua startup/readiness check.
- Số replica Ready giảm tạm thời nhưng vẫn đủ năng lực phục vụ.
- Restart counter của container cũ không tăng; Pod UID thay đổi.
- Deployment event và change ID khớp thời gian, namespace và workload.
- Error rate, latency và tỷ lệ giao dịch thành công vẫn trong SLO.

Phân loại đây là thay thế instance theo kế hoạch. Ghi nhận sự kiện và theo dõi rollout tới khi đủ replica Ready. Nếu Pod mới rơi vào CrashLoopBackOff hoặc số replica Ready giảm dưới ngưỡng, tạo cảnh báo bất thường và dừng/rollback theo quy trình triển khai.

### 8.2. Tiến trình worker crash lặp lại

Một worker xử lý thanh toán có ba replica. Sau khi cập nhật cấu hình, hai container bắt đầu restart liên tục. Restart count tăng bốn lần trong mười phút, termination reason là OOMKilled, memory chạm giới hạn, queue lag tăng và tuổi thông điệp cũ nhất tiếp tục tăng.

Dù restart bắt đầu ngay sau một change event, không nên coi đó là restart dự kiến. Change chỉ giải thích thời điểm, không chứng minh hành vi là bình thường. Đội trực cần:

1. Kiểm tra diff cấu hình và mức memory limit.
2. Đọc log lần chạy trước và xác nhận mức sử dụng bộ nhớ trước khi bị kill.
3. Đánh giá năng lực còn lại của replica thứ ba và tốc độ tăng queue lag.
4. Giảm tải hoặc rollback cấu hình theo runbook nếu phù hợp.
5. Theo dõi restart rate, queue lag và giao dịch chờ xác nhận sau khắc phục.

Sự cố chỉ được coi là phục hồi khi worker duy trì ổn định, backlog giảm theo kế hoạch và các SLI nghiệp vụ trở lại ngưỡng chấp nhận được.

## 9. Runbook điều tra restart lặp lại

Runbook nên giúp người trực thu thập bằng chứng và giảm tác động theo thứ tự. Với Kubernetes, các lệnh kiểm tra thường dùng:

~~~bash
# Xem trạng thái và số lần restart của Pod
kubectl get pods -n <namespace> -o wide

# Xem event, probe failure và trạng thái container
kubectl describe pod <pod-name> -n <namespace>

# Xem log của lần container chạy trước
kubectl logs <pod-name> -n <namespace> -c <container-name> --previous

# Xem event mới nhất trong namespace
kubectl get events -n <namespace> --sort-by=.lastTimestamp

# Kiểm tra tiến độ rollout
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
~~~

Với service chạy dưới systemd trên Linux, có thể kiểm tra trạng thái và log:

~~~bash
systemctl status <service-name>
systemctl show <service-name> -p NRestarts -p Result -p ExecMainCode -p ExecMainStatus
journalctl -u <service-name> --since "30 minutes ago"
~~~

Thay placeholder bằng tên thật và dùng quyền truy cập phù hợp. Lệnh và thuộc tính có thể khác theo phiên bản hệ điều hành, runtime và cấu hình. Runbook cần liên kết tới dashboard, log tập trung, hướng dẫn rollback và đầu mối escalation của dịch vụ.

Checklist điều tra:

- [ ] Xác định process/container/Pod/instance/node đã restart.
- [ ] Xác định workload là service dài hạn, worker hay job hữu hạn.
- [ ] Đối chiếu change ID, rollout, maintenance window và node event.
- [ ] Thu thập termination reason, exit code, signal và log lần chạy trước.
- [ ] Kiểm tra probe, restart policy, tài nguyên và dependency.
- [ ] Đánh giá replica Ready, traffic, SLI, queue lag và tác động người dùng.
- [ ] Phân loại restart dự kiến, bất thường hoặc chưa đủ bằng chứng.
- [ ] Xác nhận cảnh báo được route đúng owner và runbook truy cập được.
- [ ] Sau xử lý, kiểm tra restart rate trở về nền và silence tạm thời đã được gỡ/hết hạn.

## 10. Những sai lầm thường gặp

**Coi mọi restart là lỗi.** Rolling update và node maintenance có thể thay thế instance có kiểm soát. Đối chiếu sự kiện thay đổi và trạng thái rollout trước khi page.

**Coi mọi restart gần thời điểm deploy là dự kiến.** Một bản phát hành có thể tạo crash loop. Phải kiểm tra trạng thái instance mới, termination reason và SLI trong suốt rollout.

**Chỉ nhìn restart counter.** Bộ đếm không cho biết process thoát vì lý do gì, và Pod mới có thể được tạo thay vì container cũ restart. Kết hợp ID, event, exit reason và thời gian sống.

**Đồng nhất readiness failure với process restart.** Readiness failure thường làm ngừng route traffic tới Pod; liveness failure mới có thể khiến container restart. Xác định đúng loại probe.

**Dùng exit code để kết luận nguyên nhân.** Mã thoát là manh mối, cần đối chiếu signal, runtime event, kernel log và log ứng dụng.

**Silence tất cả cảnh báo trong maintenance window.** Vẫn cần phát hiện SLO burn, thiếu replica, rollout treo, OOM hoặc crash loop vượt giới hạn.

**Chỉ kiểm tra process đã chạy lại.** Process có thể chạy nhưng không xử lý được traffic, không tiêu thụ queue hoặc không kết nối được dependency. Xác nhận hành trình người dùng và SLI.

## 11. Nguyên tắc cần nhớ

Phân loại restart dựa trên ngữ cảnh và bằng chứng. Restart dự kiến phải khớp một thay đổi hoặc sự kiện nền tảng có phạm vi, thời gian và chủ sở hữu rõ ràng; sau đó workload phải phục hồi theo tiến độ và SLI đã định. Lỗi lặp lại thường thể hiện qua restart tăng, uptime ngắn, termination reason bất thường, probe failure, tài nguyên cạn hoặc tác động tới dịch vụ.

Cảnh báo tốt kết hợp restart rate với trạng thái hiện tại, sự kiện thay đổi, replica availability và SLI. Grouping giúp gom sự kiện cùng đợt; inhibition và silence chỉ áp dụng có giới hạn, có thời hạn và không che cảnh báo tác động người dùng. Khi thiếu bằng chứng, giữ trạng thái chưa xác định và tiếp tục điều tra.
