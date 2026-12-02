# Những việc nền tảng điều phối làm được và trách nhiệm còn thuộc ứng dụng

Một nền tảng điều phối container quản lý cách workload được triển khai và vận hành trên cluster. Nền tảng có thể chọn node để chạy Pod, duy trì số bản sao mong muốn, thay thế Pod lỗi, đưa phiên bản mới vào sử dụng, cung cấp tên dịch vụ ổn định, gắn volume và điều chỉnh số bản sao theo tải. Những khả năng này giúp đội ngũ vận hành quản lý ứng dụng nhất quán trên nhiều máy.

Tuy vậy, nền tảng điều phối không hiểu ý nghĩa nghiệp vụ của ứng dụng. Nó không thể tự sửa thuật toán sai, bảo đảm dữ liệu không bị ghi trùng, quyết định một giao dịch có hợp lệ hay làm cho lời gọi đến hệ thống bên ngoài luôn thành công. Ứng dụng vẫn phải tự chịu trách nhiệm về logic, dữ liệu, giao tiếp và hành vi của tiến trình.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, ranh giới này là nền tảng để học các khái niệm trạng thái mong muốn, scheduling, service discovery, storage, rollout, self-healing, autoscaling và troubleshooting theo cách thường gặp ở Kubernetes.

## 1. Hai phần phối hợp: điều phối workload và thực thi nghiệp vụ

Có thể hình dung hệ thống gồm hai phần phối hợp với nhau:

- **Nền tảng điều phối** quản lý tài nguyên và vòng đời workload trên cluster. Người vận hành khai báo trạng thái mong muốn; các thành phần điều khiển liên tục quan sát trạng thái thực tế và tìm cách đưa nó về gần trạng thái mong muốn.
- **Ứng dụng** chạy bên trong container. Ứng dụng nhận yêu cầu, thực hiện logic nghiệp vụ, đọc ghi dữ liệu và giao tiếp với các dịch vụ phụ thuộc.

Với Kubernetes, người dùng thường khai báo Deployment, Service, PersistentVolumeClaim, HorizontalPodAutoscaler và các tài nguyên liên quan thông qua API. Controller quan sát các tài nguyên này và tạo hoặc điều chỉnh đối tượng cần thiết. Scheduler chọn node cho Pod chưa được gán node. Trên node, kubelet phối hợp với container runtime để khởi chạy và theo dõi container. Trạng thái và tín hiệu sức khỏe được phản hồi về hệ thống điều khiển.

~~~mermaid
flowchart LR
    A["Đội ứng dụng khai báo trạng thái mong muốn"] --> B["Kubernetes API"]
    B --> C["Controllers duy trì số lượng và vòng đời workload"]
    C --> D["Scheduler chọn node phù hợp"]
    D --> E["Kubelet và container runtime"]
    E --> F["Pod chạy ứng dụng"]
    F --> G["Trạng thái, probes và metrics"]
    G --> C
~~~

Vòng lặp điều khiển giúp cluster liên tục điều chỉnh khi có thay đổi: node ngừng hoạt động, Pod bị xóa, số bản sao lệch khỏi cấu hình hoặc phiên bản triển khai được cập nhật. Vòng lặp này quản lý trạng thái của workload. Nó không thay thế vòng lặp xử lý yêu cầu bên trong ứng dụng.

Một điểm quan trọng là khai báo trạng thái mong muốn không đồng nghĩa với việc nền tảng bảo đảm trạng thái đó luôn đạt được. Ví dụ, Deployment yêu cầu ba Pod nhưng cluster thiếu CPU hoặc bộ nhớ thì một hay nhiều Pod có thể ở trạng thái Pending. Controller vẫn tiếp tục thử đưa hệ thống về trạng thái mong muốn, còn việc bổ sung năng lực cluster hoặc điều chỉnh yêu cầu tài nguyên cần có quyết định vận hành phù hợp.

## 2. Những việc nền tảng điều phối có thể đảm nhiệm

### 2.1. Duy trì trạng thái mong muốn

Thay vì yêu cầu người vận hành tự khởi chạy từng container, nền tảng nhận một bản khai báo mô tả kết quả cần có, chẳng hạn:

- Có ba bản sao của một API.
- Các Pod phải dùng một phiên bản image cụ thể.
- Pod chỉ được lập lịch lên nhóm node đáp ứng điều kiện đã khai báo.
- Ứng dụng cần một cổng mạng, cấu hình, thông tin xác thực hoặc volume.
- Một dịch vụ cần được truy cập bằng tên ổn định trong cluster.

Controller đối chiếu trạng thái thực tế với khai báo và thực hiện các thay đổi cần thiết. Nếu một Pod thuộc Deployment bị xóa, controller có thể tạo Pod thay thế để duy trì số bản sao. Nếu cấu hình image thay đổi, controller triển khai quá trình cập nhật theo chiến lược được cấu hình.

Cơ chế này được gọi là **reconciliation**. Người vận hành mô tả trạng thái đích; controller liên tục xử lý độ lệch giữa trạng thái thực tế và trạng thái đích.

Nền tảng chỉ có thể điều chỉnh những thuộc tính mà nó quản lý và quan sát được. Nó không thể suy ra rằng một đơn hàng đã được xử lý đúng hay một báo cáo tài chính có số liệu hợp lệ chỉ từ việc Pod đang chạy.

### 2.2. Chọn nơi chạy workload (scheduling)

Scheduler quyết định Pod được gán vào node nào dựa trên tài nguyên và các ràng buộc đã khai báo. Những yếu tố thường gặp gồm:

- CPU và bộ nhớ mà container yêu cầu qua **resources.requests**.
- Giới hạn và tình trạng tài nguyên của node.
- **nodeSelector**, node affinity và pod affinity/anti-affinity.
- Taints và tolerations.
- Quy tắc phân tán Pod giữa các node hoặc vùng để giảm tập trung rủi ro.

Ứng dụng hoặc đội vận hành phải cung cấp yêu cầu tài nguyên và ràng buộc phù hợp. Scheduler không tự biết một tiến trình cần CPU nhiều hay cần ở gần một dịch vụ dữ liệu cụ thể nếu thông tin đó chưa được mô tả.

Việc Pod được lập lịch thành công cũng không có nghĩa ứng dụng sẽ đáp ứng nhanh. Scheduler chọn nơi có thể chạy workload theo các tiêu chí của cluster; hiệu năng sau khi chạy còn phụ thuộc vào code, dữ liệu, mạng và các dịch vụ mà ứng dụng gọi đến.

### 2.3. Quản lý vòng đời và tự phục hồi ở cấp workload

Nền tảng có thể phát hiện và xử lý một số tình huống vận hành:

- Container kết thúc ngoài dự kiến và chính sách khởi động lại yêu cầu thử chạy lại.
- Pod bị xóa hoặc node gặp sự cố; controller của workload tạo Pod thay thế khi có thể.
- Số Pod đang tồn tại thấp hơn số bản sao mong muốn; controller tạo thêm Pod.
- Pod chưa sẵn sàng nhận traffic; cơ chế Service không đưa Pod đó vào nhóm endpoint phục vụ lưu lượng thông thường.

Kubernetes cung cấp ba loại probe có vai trò khác nhau:

| Probe | Câu hỏi cần trả lời | Hành động hoặc tác động |
|---|---|---|
| **startupProbe** | Ứng dụng đã khởi động xong chưa? | Cho phép ứng dụng có thời gian khởi động; các probe khác chưa được thực hiện cho đến khi startup probe thành công. |
| **readinessProbe** | Pod đã sẵn sàng nhận yêu cầu chưa? | Pod không sẵn sàng sẽ bị loại khỏi các endpoint phục vụ traffic của Service tương ứng. Container không bị khởi động lại chỉ vì readiness probe thất bại. |
| **livenessProbe** | Tiến trình còn ở trạng thái có thể tiếp tục hoạt động không? | Nếu thất bại liên tiếp theo ngưỡng cấu hình, kubelet khởi động lại container. |

Probe chỉ có ích khi ứng dụng cung cấp tín hiệu đúng. Nếu endpoint readiness luôn trả về thành công dù ứng dụng không thể xử lý yêu cầu, nền tảng sẽ tiếp tục gửi traffic đến một Pod không thực sự sẵn sàng. Nếu liveness probe kiểm tra một dịch vụ bên ngoài dễ chập chờn, sự cố bên ngoài có thể khiến nhiều container bị khởi động lại không cần thiết.

**Self-healing có giới hạn.** Nền tảng có thể thay thế một tiến trình bị dừng, nhưng không thể tự sửa lỗi logic khiến tiến trình tiếp tục trả về kết quả sai. Nó cũng không thể tự khôi phục một bản ghi đã bị ghi đè, sửa dữ liệu hỏng hoặc khắc phục một phiên bản ứng dụng có lỗi nghiệp vụ.

### 2.4. Triển khai phiên bản mới và quản lý rollout

Với Deployment, Kubernetes có thể điều phối cập nhật Pod theo chiến lược rolling update. Một phần Pod chạy phiên bản mới được tạo ra trong khi các Pod phiên bản cũ vẫn phục vụ. Readiness probe giúp nền tảng xác định Pod mới đã sẵn sàng tham gia phục vụ hay chưa.

Các cấu hình như **maxSurge** và **maxUnavailable** kiểm soát số Pod có thể được tạo thêm hoặc tạm thời không khả dụng trong quá trình cập nhật. Người vận hành cũng có thể theo dõi rollout, tạm dừng hoặc tiếp tục cập nhật và quay lại revision trước của Deployment khi cần.

Tuy nhiên, rollout thành công ở cấp Kubernetes chỉ cho biết các điều kiện triển khai mà Kubernetes theo dõi đã đạt được. Điều đó không chứng minh phiên bản mới không có lỗi nghiệp vụ. Nền tảng cũng không tự bảo đảm thay đổi schema cơ sở dữ liệu tương thích với cả phiên bản cũ và mới đang cùng chạy trong thời gian chuyển tiếp.

Ứng dụng cần hỗ trợ triển khai theo từng phần: API và schema phải tương thích trong giai đoạn chuyển đổi, migration cần có kế hoạch, và quy trình phát hành cần kiểm tra kết quả ở cấp nghiệp vụ.

### 2.5. Cung cấp mạng nội bộ và service discovery

Pod có vòng đời ngắn; địa chỉ IP của Pod có thể thay đổi khi Pod được tạo lại. Service cung cấp một điểm truy cập ổn định cho một nhóm Pod được chọn bằng label selector. Trong cluster, ứng dụng có thể dùng tên DNS của Service để tìm dịch vụ đích thay vì ghi cứng IP của từng Pod.

Khi tập Pod phía sau Service thay đổi, Kubernetes cập nhật các endpoint tương ứng. Điều này giúp client tiếp tục gọi một tên dịch vụ ổn định trong khi các Pod được thay thế hoặc mở rộng.

Service discovery giải quyết việc tìm địa chỉ và định tuyến đến endpoint phù hợp. Ứng dụng vẫn phải xử lý các tình huống ở tầng giao tiếp như:

- Timeout khi dịch vụ đích phản hồi chậm hoặc không phản hồi.
- Lỗi tạm thời và chính sách retry có giới hạn.
- Tránh retry một thao tác không an toàn hoặc có thể tạo giao dịch trùng.
- Kiểm tra xác thực, phân quyền và tính hợp lệ của dữ liệu trao đổi.
- Tương thích phiên bản API giữa các dịch vụ.

Một tên DNS phân giải được không đồng nghĩa lời gọi sẽ thành công hoặc kết quả trả về là đúng.

### 2.6. Kết nối lưu trữ

Nền tảng điều phối có thể cấp phát hoặc gắn storage vào Pod thông qua các tài nguyên như PersistentVolumeClaim và PersistentVolume. StorageClass có thể mô tả cách cấp phát volume theo loại lưu trữ mà cluster hỗ trợ. Khi Pod được thay thế, volume có thể tiếp tục được gắn theo cấu hình và khả năng của hệ thống lưu trữ.

Điều này giúp workload sử dụng dữ liệu bền vững qua vòng đời Pod. Tuy nhiên, **volume không tự động đồng nghĩa với backup hoặc disaster recovery**. Việc bảo vệ dữ liệu còn cần chính sách snapshot/backup, kiểm tra khả năng restore, phân quyền truy cập và kế hoạch khôi phục khi storage hoặc vùng triển khai gặp sự cố.

Ứng dụng chịu trách nhiệm về cách đọc ghi dữ liệu, transaction, khóa đồng thời, định dạng dữ liệu, migration và xử lý lỗi I/O. Nếu hai replica cùng ghi một file mà không có cơ chế phối hợp phù hợp, việc nền tảng gắn volume thành công không tự giải quyết được xung đột ghi.

### 2.7. Điều chỉnh số bản sao và áp dụng giới hạn tài nguyên

HorizontalPodAutoscaler (HPA) có thể thay đổi số replica dựa trên metrics, ví dụ CPU utilization hoặc custom metrics. Resource requests và limits giúp scheduler cùng cơ chế quản lý tài nguyên của node đưa ra quyết định phù hợp hơn. Namespace ResourceQuota và LimitRange có thể hỗ trợ kiểm soát mức sử dụng tài nguyên.

Các cơ chế này cần cấu hình và dữ liệu metrics phù hợp. HPA không tự biết metric nào phản ánh đúng khả năng phục vụ của ứng dụng. Nếu hệ thống bị nghẽn do truy vấn cơ sở dữ liệu, tăng số Pod có thể làm tải lên cơ sở dữ liệu tăng thêm. Nếu ứng dụng lưu session trong bộ nhớ cục bộ của từng Pod, tăng replica cũng cần tính đến cách duy trì phiên người dùng.

Đội ngũ ứng dụng phải hiểu đặc tính tải, xác định requests/limits hợp lý, cung cấp metric có ý nghĩa và thiết kế ứng dụng để có thể mở rộng theo chiều ngang khi cần.

### 2.8. Cung cấp cơ chế phân quyền và chính sách ở cấp cluster

Kubernetes cung cấp các cơ chế như RBAC, ServiceAccount, NetworkPolicy và các chính sách bảo mật Pod để kiểm soát quyền truy cập API, danh tính workload, luồng mạng và một số đặc quyền khi chạy container.

Các cơ chế này tạo nền tảng thực thi chính sách, nhưng hiệu quả phụ thuộc vào cách cấu hình. Ví dụ, cấp quyền quá rộng cho ServiceAccount vẫn khiến workload có phạm vi thao tác lớn hơn cần thiết.

RBAC của Kubernetes kiểm soát ai hoặc ServiceAccount nào được thao tác tài nguyên Kubernetes. Nó không thay thế việc ứng dụng xác thực người dùng cuối, kiểm tra quyền truy cập từng bản ghi hoặc xác định người dùng có được phép thực hiện một nghiệp vụ cụ thể hay không.

## 3. Trách nhiệm vẫn thuộc về ứng dụng

### 3.1. Logic nghiệp vụ và tính đúng đắn của dữ liệu

Ứng dụng phải quyết định một yêu cầu có hợp lệ, một giao dịch có được chấp nhận và dữ liệu nào cần được tạo hoặc cập nhật. Nền tảng không hiểu quy tắc tính phí, trạng thái đơn hàng, giới hạn tín dụng hay ý nghĩa của một trường dữ liệu.

Ứng dụng cần bảo đảm các thuộc tính phù hợp với nghiệp vụ, chẳng hạn:

- Kiểm tra đầu vào và xử lý lỗi có thể dự đoán.
- Duy trì transaction và tính nhất quán theo yêu cầu.
- Chống xử lý trùng khi client hoặc hệ thống trung gian gửi lại yêu cầu.
- Quản lý migration và tương thích dữ liệu giữa các phiên bản.
- Có phương án phục hồi ở cấp dữ liệu, phối hợp với chính sách backup của nền tảng lưu trữ.

Một Pod mới chạy tốt vẫn có thể tiếp tục ghi dữ liệu sai nếu lỗi nằm trong code hoặc quy tắc nghiệp vụ.

### 3.2. Hành vi của tiến trình khi khởi động và dừng

Nền tảng có thể gửi tín hiệu dừng container và chờ trong khoảng thời gian **terminationGracePeriodSeconds**. Ứng dụng cần xử lý tín hiệu như **SIGTERM** một cách có kiểm soát:

1. Ngừng nhận công việc mới hoặc chuyển trạng thái readiness sang không sẵn sàng.
2. Hoàn tất hoặc hủy có kiểm soát các yêu cầu đang xử lý.
3. Đóng kết nối, giải phóng tài nguyên và flush dữ liệu cần thiết.
4. Kết thúc trước khi hết thời gian chờ cho phép.

Nếu tiến trình bỏ qua tín hiệu dừng hoặc ghi dữ liệu chưa hoàn tất, việc nền tảng gửi tín hiệu đúng vẫn không bảo đảm ứng dụng dừng an toàn. Với worker xử lý hàng đợi, ứng dụng còn cần cơ chế ack/nack, visibility timeout hoặc idempotency phù hợp để tránh mất hoặc xử lý lặp công việc.

### 3.3. Cung cấp tín hiệu sức khỏe có ý nghĩa

Ứng dụng cần định nghĩa rõ endpoint hoặc cơ chế probe phản ánh điều gì. Một cách phân chia thường dùng:

- Startup báo quá trình khởi tạo chính đã hoàn tất.
- Readiness báo tiến trình có thể nhận thêm yêu cầu tại thời điểm hiện tại.
- Liveness báo tiến trình còn có thể tiếp tục hoạt động và không bị kẹt ở trạng thái cần khởi động lại.

Không nên gom mọi phụ thuộc bên ngoài vào liveness một cách máy móc. Nếu cơ sở dữ liệu tạm thời mất kết nối, việc làm cho liveness thất bại có thể khiến toàn bộ replica lần lượt khởi động lại, trong khi sự cố nằm ở cơ sở dữ liệu. Readiness có thể phản ánh việc ứng dụng tạm thời không thể phục vụ, còn liveness nên tập trung vào khả năng tiếp tục hoạt động của chính tiến trình.

Định nghĩa probe cần phù hợp với cách ứng dụng phục vụ yêu cầu và cách cluster xử lý lỗi.

### 3.4. Chịu lỗi khi giao tiếp với dịch vụ phụ thuộc

Nền tảng có thể giữ địa chỉ Service ổn định, nhưng ứng dụng vẫn cần thiết kế giao tiếp đáng tin cậy. Một dịch vụ phụ thuộc có thể chậm, quá tải, từ chối kết nối hoặc trả lỗi. Ứng dụng nên lựa chọn timeout, retry có giới hạn, exponential backoff, circuit breaker và xử lý fallback khi nghiệp vụ cho phép.

Retry phải tính đến tính idempotent. Nếu client không nhận được phản hồi sau khi gửi lệnh tạo thanh toán, không thể mặc định rằng thao tác chưa xảy ra rồi gửi lại vô điều kiện. Ứng dụng cần khóa idempotency hoặc cơ chế đối soát phù hợp để tránh tạo giao dịch lặp.

### 3.5. Thiết kế trạng thái để phù hợp với việc mở rộng và thay thế Pod

Pod có thể bị thay thế bất kỳ lúc nào theo vòng đời workload. Vì vậy, dữ liệu cần tồn tại lâu dài không nên chỉ được lưu trong filesystem tạm của container hoặc bộ nhớ của một replica nếu ứng dụng cần truy cập lại sau khi Pod bị thay thế.

Ứng dụng thường cần đưa trạng thái dùng chung vào database, object storage, cache hoặc hệ thống lưu trữ phù hợp. Nếu trạng thái nằm trong bộ nhớ cục bộ, cần xác định rõ session affinity, đồng bộ trạng thái hoặc cơ chế khôi phục. Khi mở rộng từ ba lên sáu replica, các replica phải phối hợp đúng với cùng nguồn dữ liệu và không tạo ra xung đột.

### 3.6. Bảo mật ở tầng nghiệp vụ và giao diện ứng dụng

Nền tảng quản lý một phần danh tính và ranh giới truy cập cluster. Ứng dụng vẫn cần xác thực danh tính của client, kiểm tra quyền theo vai trò hoặc tài nguyên, xác thực dữ liệu đầu vào, bảo vệ bí mật trong quá trình sử dụng và tránh ghi token hoặc thông tin nhạy cảm vào log.

Ví dụ, một ServiceAccount có quyền đọc Secret trong namespace không có nghĩa mọi người dùng gọi API của ứng dụng đều được phép xem nội dung Secret đó. Ứng dụng phải thực thi quyền của người dùng cuối ở đúng tầng.

### 3.7. Quan sát và đo lường hành vi nghiệp vụ

Cluster có thể cung cấp trạng thái Pod, sự kiện, metrics tài nguyên và log container. Đội ngũ ứng dụng cần bổ sung log có ngữ cảnh, metrics theo nghiệp vụ, trace qua các lời gọi liên dịch vụ và các chỉ số như tỷ lệ lỗi, độ trễ, số giao dịch thành công hoặc độ sâu hàng đợi.

Nếu chỉ quan sát CPU và trạng thái Pod, đội ngũ có thể thấy workload đang chạy nhưng không biết người dùng có đang gặp lỗi hay không. Tín hiệu từ nền tảng và tín hiệu từ ứng dụng cần được kết hợp để chẩn đoán.

## 4. Ranh giới trách nhiệm qua các tình huống thường gặp

| Khả năng | Nền tảng điều phối đảm nhiệm | Ứng dụng hoặc đội ngũ ứng dụng đảm nhiệm |
|---|---|---|
| Scheduling | Chọn node theo tài nguyên và ràng buộc đã khai báo. | Khai báo requests/limits, affinity và yêu cầu tài nguyên sát với tải thực tế. |
| Desired state | So sánh trạng thái thực tế với trạng thái mong muốn và điều chỉnh workload. | Chọn số replica, image, cấu hình và chính sách phù hợp. |
| Self-healing | Khởi động lại container theo chính sách, tạo Pod thay thế và duy trì replica khi có thể. | Xử lý lỗi code, dữ liệu sai, deadlock, lỗi nghiệp vụ và tính idempotent. |
| Health check | Chạy probe và dùng kết quả để quyết định restart hoặc đưa Pod khỏi endpoint phục vụ. | Xây dựng probe phản ánh đúng khả năng khởi động, phục vụ và tiếp tục hoạt động. |
| Rollout | Tạo, thay thế Pod theo chiến lược triển khai và theo dõi điều kiện rollout. | Bảo đảm tương thích API/schema, migration an toàn và xác nhận kết quả nghiệp vụ. |
| Service discovery | Cung cấp Service, DNS và cập nhật endpoint. | Thiết lập timeout, retry, xác thực, xử lý lỗi và tương thích giao thức. |
| Storage | Cấp phát hoặc gắn volume theo cấu hình và driver được hỗ trợ. | Bảo đảm tính đúng đắn khi đọc ghi, backup/restore, migration và phối hợp truy cập đồng thời. |
| Autoscaling | Thay đổi số replica dựa trên metrics và ngưỡng đã cấu hình. | Chọn metric, thiết kế để scale ngang, quản lý trạng thái và kiểm soát tải lên dependency. |
| Security | Cung cấp RBAC, ServiceAccount và chính sách ở cấp cluster. | Xác thực, phân quyền nghiệp vụ, bảo vệ dữ liệu và xử lý bí mật an toàn. |
| Observability | Cung cấp trạng thái và tín hiệu hạ tầng/workload. | Instrument ứng dụng và định nghĩa chỉ số phản ánh trải nghiệm, nghiệp vụ. |

Nhiều khả năng cần cả hai bên cùng thực hiện. Ví dụ, nền tảng chỉ đưa Pod vào endpoint khi readiness thành công, nhưng đội ngũ ứng dụng phải quyết định thế nào là “sẵn sàng”. HPA có thể tăng replica, nhưng ứng dụng phải hỗ trợ nhiều replica cùng hoạt động và các dịch vụ phụ thuộc phải chịu được tải tăng thêm.

## 5. Ví dụ: triển khai một API có ba replica

Giả sử một nhóm phát triển cung cấp API danh mục sản phẩm chạy trên cổng 8080. Nhóm muốn có ba Pod, mỗi Pod có giới hạn tài nguyên, có probe sức khỏe và được truy cập qua một Service ổn định.

Một Deployment minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/catalog-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
~~~

Service cung cấp tên truy cập ổn định cho các Pod có label tương ứng:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Khi áp dụng các khai báo này, nền tảng đảm nhiệm những việc sau:

1. Deployment controller tạo và duy trì ba Pod theo selector.
2. Scheduler chọn node phù hợp với requests và các ràng buộc của Pod.
3. Kubelet trên node khởi chạy container và thực hiện các probe.
4. Service duy trì điểm truy cập ổn định và cập nhật endpoint theo trạng thái Pod.
5. Khi image được cập nhật, Deployment điều phối rollout theo chiến lược đã cấu hình.

Nhóm ứng dụng vẫn phải thực hiện các việc sau:

- Cung cấp image có thể khởi động và lắng nghe đúng cổng.
- Xây dựng **/startupz**, **/readyz** và **/livez** với ngữ nghĩa phù hợp.
- Dừng an toàn trong khoảng thời gian cho phép, xử lý yêu cầu đang chạy và giải phóng kết nối.
- Đảm bảo ba replica có thể cùng xử lý yêu cầu, ví dụ không phụ thuộc vào session chỉ lưu trong bộ nhớ của một Pod.
- Xử lý lỗi khi gọi database hoặc dịch vụ khác, bao gồm timeout và retry an toàn.
- Đảm bảo phiên bản 1.4.0 tương thích với dữ liệu và các phiên bản có thể còn đang chạy trong quá trình rollout.

Nếu một Pod bị xóa, nền tảng có thể tạo Pod thay thế. Nếu phiên bản 1.4.0 có lỗi khiến API tính sai giá sản phẩm, nền tảng có thể vẫn giữ đủ ba Pod ở trạng thái Ready. Lỗi tính giá cần được sửa trong ứng dụng và xử lý qua quy trình phát hành phù hợp.

Ví dụ này cho thấy khai báo Kubernetes mô tả cách chạy ứng dụng. Chất lượng và tính đúng đắn của dịch vụ vẫn phụ thuộc vào cách ứng dụng được xây dựng.

## 6. Đọc đúng các tín hiệu khi có sự cố

Khi chẩn đoán, cần phân biệt lỗi của nền tảng với lỗi bên trong ứng dụng. Một vài tình huống điển hình:

| Triệu chứng | Kiểm tra phía nền tảng | Kiểm tra phía ứng dụng |
|---|---|---|
| Pod ở trạng thái Pending | Requests, node capacity, taints/tolerations, affinity, quota và sự kiện scheduling. | Xem lại mức tài nguyên khai báo và yêu cầu triển khai. |
| Pod ở CrashLoopBackOff | Restart count, trạng thái container, probe, cấu hình và sự kiện của Pod. | Đọc log tiến trình, lỗi khởi động, dependency, deadlock hoặc lỗi cấu hình. |
| Pod Ready nhưng API trả 5xx | Service selector, endpoint, network policy và đường đi traffic. | Handler, log lỗi, truy vấn database, timeout và dependency. |
| Rollout không tiến triển | Trạng thái Deployment/ReplicaSet, Pod mới, readiness và tài nguyên cluster. | Startup/readiness, tương thích phiên bản, migration và lỗi khi khởi tạo. |
| HPA không tăng replica | Metrics API, trạng thái HPA, requests và giới hạn min/max replicas. | Metric có phản ánh đúng tải không; ứng dụng nghẽn ở CPU, database, lock hay hàng đợi? |
| PVC chưa Bound hoặc lỗi mount | StorageClass, provisioner/CSI, quota, quyền và sự kiện volume. | Đường dẫn mount, quyền filesystem và cách ứng dụng xử lý lỗi I/O. |

Một quy trình chẩn đoán hiệu quả thường đi từ ngoài vào trong:

1. **Cluster có thể cấp tài nguyên không?** Kiểm tra node, quota, scheduling và storage.
2. **Workload có được tạo và chạy không?** Kiểm tra Deployment, Pod, container state và sự kiện.
3. **Pod có được xem là sẵn sàng không?** Kiểm tra readiness probe và endpoint của Service.
4. **Yêu cầu có đến đúng ứng dụng không?** Kiểm tra DNS, Service, endpoint và chính sách mạng.
5. **Ứng dụng xử lý yêu cầu có đúng không?** Kiểm tra log, metrics, trace, dữ liệu và dịch vụ phụ thuộc.

Không nên kết luận “cluster khỏe” chỉ vì tất cả Pod đều Running. Running mô tả trạng thái vòng đời của Pod; Ready cho biết các điều kiện sẵn sàng đã cấu hình đạt được; cả hai vẫn không chứng minh mọi nghiệp vụ đều đúng. Ngược lại, một Pod Pending không nhất thiết là lỗi code: có thể cluster chưa có node đáp ứng yêu cầu tài nguyên.

## 7. Các hiểu lầm cần tránh

- **“Có ba replica thì dịch vụ chắc chắn sẵn sàng.”** Ba replica là trạng thái mong muốn. Cluster có thể thiếu tài nguyên, và cả ba replica cũng có thể cùng gặp lỗi ứng dụng hoặc lỗi dependency.
- **“Container được restart là ứng dụng đã tự phục hồi.”** Restart chỉ khởi chạy lại tiến trình. Lỗi logic, dữ liệu sai hoặc cấu hình sai vẫn còn nguyên.
- **“Rollout hoàn tất nghĩa là bản phát hành thành công.”** Rollout phản ánh điều kiện triển khai ở cấp workload. Cần kiểm tra thêm lỗi, độ trễ và kết quả nghiệp vụ.
- **“Service discovery bảo đảm lời gọi liên dịch vụ thành công.”** Service giúp tìm endpoint. Timeout, retry, xác thực và xử lý lỗi vẫn là trách nhiệm của client và server.
- **“PersistentVolumeClaim đồng nghĩa dữ liệu đã được backup.”** PVC biểu diễn yêu cầu lưu trữ. Backup, restore và kiểm thử khôi phục cần có cơ chế riêng.
- **“HPA giải quyết mọi vấn đề về hiệu năng.”** HPA thay đổi số replica theo metric. Nó không sửa truy vấn chậm, lock contention, thuật toán tốn CPU hay dependency quá tải.
- **“RBAC của cluster thay thế phân quyền người dùng.”** RBAC bảo vệ API Kubernetes. Ứng dụng vẫn phải kiểm tra quyền của người dùng và dịch vụ theo quy tắc nghiệp vụ.

## 8. Câu hỏi tự kiểm tra ranh giới trách nhiệm

Với mỗi sự cố hoặc yêu cầu vận hành, hãy tự hỏi:

1. Đây là trạng thái mà Kubernetes có thể quan sát và điều khiển trực tiếp, hay là kết quả nghiệp vụ chỉ ứng dụng hiểu?
2. Nền tảng đã có đủ khai báo để thực hiện chưa: requests, probes, selector, volume, policy, metrics?
3. Ứng dụng đã cung cấp đúng hợp đồng chưa: endpoint sức khỏe, xử lý tín hiệu dừng, timeout, idempotency và tương thích phiên bản?
4. Nếu Pod bị thay thế hoặc số replica thay đổi, trạng thái cần giữ có còn truy cập được và dữ liệu có nhất quán không?
5. Tín hiệu quan sát hiện tại chứng minh điều gì, và còn thiếu tín hiệu nào để xác nhận trải nghiệm người dùng?

Khi trả lời được những câu hỏi này, người học có thể xác định đúng lớp cần kiểm tra và tránh kỳ vọng nền tảng điều phối sẽ tự giải quyết các vấn đề thuộc logic hoặc dữ liệu của ứng dụng.

Nền tảng điều phối cung cấp cơ chế để chạy workload có thể lặp lại, mở rộng và tự điều chỉnh theo trạng thái mong muốn. Ứng dụng cung cấp hành vi có ý nghĩa: xử lý đúng yêu cầu, bảo vệ dữ liệu, giao tiếp an toàn và dừng hoặc khởi động có kiểm soát. Vận hành cluster đáng tin cậy đòi hỏi hai phần phối hợp qua các hợp đồng rõ ràng về tài nguyên, sức khỏe, mạng, lưu trữ và vòng đời tiến trình.

