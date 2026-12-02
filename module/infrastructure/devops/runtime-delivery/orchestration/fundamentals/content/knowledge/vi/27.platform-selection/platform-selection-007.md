# Kiểm tra tương thích ứng dụng và sự phụ thuộc vào thành phần mở rộng

Khi lựa chọn nền tảng điều phối container, câu hỏi quan trọng không chỉ là nền tảng có chạy được Kubernetes hay không. Cần xác định ứng dụng có thể vận hành ổn định trên phiên bản cluster dự kiến, có sử dụng được các dịch vụ nền tảng cần thiết và có phụ thuộc vào những thành phần mở rộng nào. Một ứng dụng có thể triển khai thành công nhưng vẫn không hoạt động đúng nếu thiếu bộ điều khiển lưu trữ, plugin mạng, API mở rộng hoặc cơ chế xác thực mà ứng dụng mong đợi.

Bài học này thuộc chương **Lựa chọn nền tảng** của module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**. Module giúp người học nắm nguyên lý điều phối container qua trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời workload trên cluster; từ đó thực hành rollout, tự phục hồi, autoscaling, phân quyền và chẩn đoán sự cố dựa trên các khái niệm phổ biến ở Kubernetes. Trong phạm vi lựa chọn nền tảng, kiểm tra tương thích là bước xác minh các giả định kỹ thuật đó có đúng với môi trường mục tiêu hay không.

## 1. Tương thích ứng dụng nghĩa là gì?

Một ứng dụng tương thích với nền tảng khi toàn bộ thành phần của ứng dụng có thể được triển khai, kết nối, bảo vệ, mở rộng, giám sát và nâng cấp trên nền tảng đó trong những điều kiện đã xác định. Việc Pod chuyển sang trạng thái `Running` chỉ chứng minh container đã được khởi chạy; nó chưa chứng minh ứng dụng có thể nhận lưu lượng, truy cập dữ liệu, đáp ứng yêu cầu bảo mật hoặc phục hồi sau sự cố.

Nên kiểm tra tương thích theo nhiều lớp:

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ vấn đề |
|---|---|---|
| Hệ điều hành và kiến trúc | Image có chạy trên hệ điều hành và CPU của node không? | Image chỉ có `linux/amd64`, trong khi node dùng ARM64 hoặc Windows. |
| Runtime và tài nguyên | Runtime, thư viện hệ thống và giới hạn tài nguyên có đáp ứng không? | Image phụ thuộc thư viện native không có trong image nền; ứng dụng cần nhiều bộ nhớ hơn quota cho phép. |
| Kubernetes API | Manifest và controller có tương thích với phiên bản Kubernetes đích không? | Manifest dùng API đã bị loại bỏ hoặc field không còn được hỗ trợ. |
| Mạng và khám phá dịch vụ | Ứng dụng có thể giao tiếp trong và ngoài cluster theo yêu cầu không? | CNI, DNS, NetworkPolicy hoặc Ingress/Gateway không đáp ứng luồng kết nối. |
| Lưu trữ và dữ liệu | Volume có đúng chế độ truy cập, hiệu năng và vòng đời dữ liệu không? | Ứng dụng cần volume dùng chung nhưng StorageClass chỉ cấp volume gắn một node tại một thời điểm. |
| Bảo mật | Chính sách của cluster có cho phép workload chạy đúng cách không? | Container yêu cầu chạy root hoặc privileged nhưng admission policy từ chối. |
| Thành phần mở rộng | Các API, controller và plugin mà ứng dụng cần có được cài đặt và hỗ trợ không? | Thiếu CRD, CSI driver, External Secrets Operator hoặc metrics adapter. |
| Vận hành | Có thể triển khai, quan sát, nâng cấp và khôi phục ứng dụng theo quy trình của tổ chức không? | Không có cơ chế thu thập metric hoặc quy trình nâng cấp CRD an toàn. |

Tương thích vì vậy là thuộc tính của cả hệ thống ứng dụng và môi trường chạy, không phải chỉ của một image container. Phạm vi đánh giá cần bao gồm workload, dịch vụ phụ trợ, cấu hình, dữ liệu, luồng mạng và các tích hợp vận hành.

## 2. Lập danh mục yêu cầu của ứng dụng

Trước khi so sánh các nền tảng, hãy chuyển yêu cầu của ứng dụng thành những điều kiện có thể kiểm chứng. Tài liệu triển khai, Dockerfile, Helm chart, manifest, mã nguồn và kinh nghiệm vận hành là các nguồn để lập danh mục. Với mỗi yêu cầu, cần ghi rõ nó bắt buộc hay tùy chọn, cách xác minh và hậu quả nếu không đáp ứng.

### 2.1. Yêu cầu về image, hệ điều hành và node

Kiểm tra image có manifest cho kiến trúc CPU của node hay không. Image đa kiến trúc thường cung cấp nhiều biến thể, nhưng không nên suy đoán từ tên tag; cần kiểm tra manifest thực tế và thử khởi chạy trên loại node mục tiêu. Xác định ứng dụng chỉ hỗ trợ Linux hay còn cần Windows node, có phụ thuộc vào kernel, thư viện native, thiết bị phần cứng hoặc khả năng tăng tốc đặc biệt hay không.

Các ràng buộc như `nodeSelector`, node affinity, toleration và yêu cầu GPU có thể khiến Pod không được lập lịch nếu cluster không có node phù hợp. Một ứng dụng chạy tốt trên máy phát triển `amd64` vẫn có thể thất bại trên node `arm64` nếu image hoặc thư viện native không hỗ trợ kiến trúc đó.

### 2.2. Yêu cầu về phiên bản Kubernetes và API

Ghi lại phiên bản Kubernetes tối thiểu, tối đa đã được nhà cung cấp ứng dụng kiểm thử, cùng các API mà manifest sử dụng. API Kubernetes có vòng đời riêng: một API có thể được đánh dấu deprecated trước khi bị loại bỏ ở phiên bản sau. Khi API bị loại bỏ, manifest cũ có thể không còn được API server chấp nhận dù container không thay đổi.

Không chỉ kiểm tra file Deployment. Helm chart, custom resource, admission webhook, operator và controller đi kèm cũng có thể phụ thuộc vào phiên bản API cụ thể. Cần đối chiếu ma trận tương thích của từng thành phần với phiên bản cluster dự kiến, đặc biệt khi nền tảng được quản lý tự động nâng cấp control plane.

### 2.3. Yêu cầu mạng và dịch vụ

Vẽ các luồng giao tiếp mà ứng dụng cần: người dùng đến ứng dụng, giữa các service, từ Pod đến hệ thống bên ngoài, và từ hệ thống bên ngoài quay lại cluster. Ghi rõ giao thức, cổng, DNS, yêu cầu địa chỉ IP, kết nối hai chiều, timeout và chính sách mã hóa.

Kiểm tra CNI có đáp ứng mô hình địa chỉ Pod, định tuyến, NetworkPolicy và yêu cầu hiệu năng hay không. Nếu ứng dụng cần công bố HTTP/HTTPS, xác định nền tảng cung cấp Ingress controller, Gateway API controller hay một cơ chế khác. Tài nguyên `Ingress` hoặc `Gateway` chỉ mô tả cấu hình; cần có controller tương ứng để thực thi cấu hình đó.

### 2.4. Yêu cầu lưu trữ và dữ liệu

Xác định dữ liệu nào là tạm thời, dữ liệu nào phải tồn tại sau khi Pod bị thay thế. Với từng volume, ghi dung lượng, tốc độ đọc ghi, độ trễ, chế độ truy cập, topology, khả năng mở rộng và yêu cầu snapshot hoặc backup. Kiểm tra StorageClass, CSI driver và chính sách reclaim của nền tảng.

Không nên coi các chế độ truy cập volume là tương đương. Ví dụ, `ReadWriteOnce` thường cho phép volume được mount đọc ghi bởi một node tại một thời điểm; nó không đồng nghĩa với việc nhiều Pod ở nhiều node có thể ghi đồng thời. Nếu ứng dụng cần filesystem dùng chung, cần xác minh driver và dịch vụ lưu trữ thực sự hỗ trợ mô hình đó.

### 2.5. Yêu cầu bảo mật và vận hành

Ghi nhận UID/GID, Linux capabilities, quyền ghi filesystem, yêu cầu privileged, host network, host path, seccomp, secret, chứng thư và danh tính workload. Đối chiếu các yêu cầu này với Pod Security, admission policy, RBAC và cơ chế quản lý secret của nền tảng.

Đồng thời xác định yêu cầu về readiness/liveness/startup probe, graceful shutdown, log, metric, trace, autoscaling và cảnh báo. Một ứng dụng có thể chạy mà không có quan sát đầy đủ, nhưng khi có sự cố, đội vận hành sẽ khó xác định nguyên nhân và đánh giá mức độ ảnh hưởng.

## 3. Nhận diện sự phụ thuộc vào thành phần mở rộng

Kubernetes cung cấp API và các cơ chế lõi, nhưng nhiều khả năng của một nền tảng thực tế được bổ sung bởi controller, driver, plugin hoặc dịch vụ tích hợp. Các thành phần này thường được gọi chung là add-on hoặc extension. Chúng có thể do nhà cung cấp nền tảng cài sẵn, do đội vận hành quản lý hoặc do nhóm ứng dụng tự cài đặt.

Điều cần xác định là ứng dụng phụ thuộc vào **khả năng** nào, thành phần nào cung cấp khả năng đó, ai chịu trách nhiệm vận hành và phiên bản nào tương thích. Không nên chỉ ghi tên một add-on mà bỏ qua API, controller và dịch vụ bên dưới.

### 3.1. Các nhóm thành phần mở rộng thường gặp

| Nhóm | Khả năng cung cấp | Dấu hiệu ứng dụng phụ thuộc |
|---|---|---|
| CNI plugin | Kết nối mạng Pod, định tuyến, NetworkPolicy và đôi khi cả khả năng quan sát mạng | Ứng dụng cần chính sách mạng, địa chỉ Pod có thể định tuyến hoặc tính năng mạng đặc thù. |
| CSI driver | Cấp phát, gắn, tháo và quản lý volume | Workload khai báo PVC hoặc yêu cầu snapshot, mở rộng volume, filesystem hay block volume. |
| Ingress/Gateway controller | Nhận và định tuyến lưu lượng vào cluster | Ứng dụng khai báo Ingress, Gateway hoặc HTTPRoute để công bố endpoint. |
| DNS và service discovery | Phân giải tên dịch vụ và tên miền | Ứng dụng gọi service bằng DNS nội bộ hoặc cần cập nhật endpoint động. |
| Metrics server/metrics adapter | Cung cấp metric tài nguyên hoặc metric tùy chỉnh cho autoscaling | HPA sử dụng CPU, bộ nhớ hoặc metric từ hàng đợi, hệ thống giám sát. |
| Operator và CRD | Mở rộng Kubernetes API và tự động hóa vòng đời một hệ thống | Manifest tạo custom resource như database cluster, message broker hoặc secret store. |
| Admission controller/policy engine | Kiểm tra hoặc biến đổi yêu cầu tạo tài nguyên | Workload cần nhãn, cấu hình bảo mật hoặc quy tắc admission cụ thể. |
| Secret/certificate controller | Đồng bộ secret, cấp và gia hạn chứng thư | Ứng dụng tham chiếu secret được đồng bộ từ hệ thống ngoài hoặc certificate tự động. |
| Service mesh | Quản lý lưu lượng service-to-service, mTLS và telemetry | Ứng dụng dựa vào sidecar, ambient proxy, policy hoặc tài nguyên mesh. |
| Observability agent/operator | Thu thập log, metric, trace và cấu hình cảnh báo | Ứng dụng cần dashboard, metric tùy chỉnh hoặc quy ước telemetry của nền tảng. |

Một tài nguyên Kubernetes có thể tồn tại mà khả năng tương ứng chưa hoạt động. Chẳng hạn, API server có thể chấp nhận một đối tượng `Ingress`, nhưng nếu không có Ingress controller theo dõi đối tượng đó thì không có bộ định tuyến nào cấu hình để phục vụ ứng dụng. Tương tự, PVC có thể ở trạng thái `Pending` nếu StorageClass hoặc CSI provisioner cần thiết không có sẵn.

### 3.2. Phân loại mức độ phụ thuộc

Phân loại mỗi phụ thuộc thành ba nhóm:

- **Bắt buộc:** ứng dụng không thể khởi chạy hoặc không thể cung cấp chức năng cốt lõi nếu thiếu thành phần. Ví dụ: CSI driver cho volume dữ liệu bắt buộc, hoặc CRD và operator quản lý database mà ứng dụng cần.
- **Có điều kiện:** chỉ cần trong một cấu hình, môi trường hoặc quy mô nhất định. Ví dụ: service mesh chỉ bắt buộc khi bật mTLS giữa các service; GPU plugin chỉ cần cho workload xử lý mô hình.
- **Tùy chọn:** thiếu thành phần thì ứng dụng vẫn chạy, nhưng mất một khả năng bổ sung. Ví dụ: dashboard chuyên biệt hoặc cơ chế trace nâng cao.

Với mỗi phụ thuộc, ghi thêm phương án thay thế. Một ứng dụng yêu cầu Ingress controller cụ thể có thể chuyển sang Gateway controller khác nếu các tính năng, annotation, TLS và hành vi định tuyến đều tương đương. Việc thay thế phải được kiểm thử; hai thành phần cùng triển khai một API không có nghĩa chúng hỗ trợ mọi tính năng giống nhau.

## 4. Kiểm tra vòng đời và khả năng tương thích của extension

Thành phần mở rộng có vòng đời phát hành, nâng cấp và hỗ trợ riêng. Khi lựa chọn nền tảng, cần xác minh ít nhất các điểm sau:

1. **Tương thích phiên bản:** phiên bản extension có hỗ trợ phiên bản Kubernetes mục tiêu không? Có ràng buộc với phiên bản kernel, hệ điều hành node, runtime hoặc dịch vụ đám mây không?
2. **Phạm vi hỗ trợ:** thành phần do nhà cung cấp nền tảng quản lý hay do người dùng tự cài đặt? Khi xảy ra sự cố, bên nào tiếp nhận và xử lý?
3. **API và CRD:** extension có cài CRD không, custom resource đang dùng phiên bản API nào, có conversion webhook hay không? CRD và controller có yêu cầu thứ tự nâng cấp cụ thể không?
4. **Tính sẵn sàng:** controller có chạy nhiều replica, có leader election, disruption budget và cơ chế phục hồi không? Admission webhook có thể làm gián đoạn việc tạo tài nguyên nếu dịch vụ webhook không sẵn sàng không?
5. **Nâng cấp và quay lui:** có thể nâng cấp độc lập với cluster không? Có bước chuyển đổi dữ liệu hoặc API một chiều không? Phiên bản cũ còn được hỗ trợ trong khoảng thời gian nào?
6. **Tài nguyên và quyền:** extension cần quyền RBAC, host access, kernel module, daemon trên mọi node hoặc tài nguyên đặc biệt nào? Những quyền đó có phù hợp chính sách bảo mật không?
7. **Tích hợp vận hành:** log, metric, cảnh báo, backup và hướng dẫn xử lý sự cố có sẵn không? Có thể kiểm soát cấu hình và phiên bản bằng quy trình triển khai của tổ chức không?

CRD cần được chú ý đặc biệt. CRD mở rộng schema API của cluster, còn controller/operator theo dõi custom resource và thực hiện hành động tương ứng. Chỉ cài CRD mà không có controller thường không tạo ra chức năng mong muốn. Ngược lại, nâng cấp controller mà chưa nâng cấp CRD theo yêu cầu có thể khiến custom resource không được đọc hoặc xử lý đúng. Xóa một CRD cũng có thể xóa các custom resource thuộc loại đó; vì vậy phải hiểu rõ tác động dữ liệu trước khi gỡ extension.

Admission webhook là một phụ thuộc vận hành khác. API server có thể gọi webhook để kiểm tra hoặc biến đổi tài nguyên trước khi lưu. Nếu webhook không truy cập được, yêu cầu API có thể bị từ chối hoặc phải chờ tùy cấu hình failure policy. Một extension có quyền can thiệp vào mọi lần tạo Pod vì thế có thể ảnh hưởng rộng hơn một ứng dụng đơn lẻ.

## 5. Xây dựng ma trận tương thích

Sau khi lập danh mục ứng dụng và extension, đối chiếu chúng với từng nền tảng ứng viên. Dùng trạng thái rõ ràng để tránh biến giả định thành kết luận:

- **Đạt:** có tài liệu hỗ trợ phù hợp và đã kiểm thử trên cấu hình mục tiêu.
- **Đạt có điều kiện:** có thể đáp ứng nếu bổ sung cấu hình, extension hoặc thay đổi ứng dụng đã xác định.
- **Không đạt:** có xung đột kỹ thuật hoặc yêu cầu không thể đáp ứng trong phạm vi nền tảng.
- **Chưa xác minh:** thiếu bằng chứng, tài liệu hoặc kết quả thử nghiệm. Trạng thái này không được xem là đạt.

Ví dụ ma trận cho một ứng dụng web có API, worker và cơ sở dữ liệu:

| Yêu cầu | Nền tảng A | Nền tảng B | Bằng chứng cần thu thập |
|---|---|---|---|
| Image hỗ trợ `linux/amd64` và `linux/arm64` | Đạt | Đạt có điều kiện | Manifest image và thử chạy trên node thực tế. |
| Kubernetes API được ứng dụng sử dụng còn được hỗ trợ | Đạt | Chưa xác minh | Ma trận API theo phiên bản cluster và kết quả kiểm tra manifest. |
| Ingress có TLS và định tuyến theo host/path | Đạt | Đạt có điều kiện | Controller được cung cấp, cấu hình TLS và kiểm thử truy cập. |
| PVC có khả năng snapshot và mở rộng | Đạt | Không đạt | StorageClass, CSI driver, snapshot controller và thử nghiệm restore. |
| HPA dùng metric CPU và metric hàng đợi | Đạt có điều kiện | Chưa xác minh | Metrics server, adapter và kết quả scale trong thử nghiệm. |
| Policy cho phép chạy non-root, read-only root filesystem | Đạt | Đạt | Admission policy và Pod thử nghiệm với security context thực tế. |
| Operator quản lý database được hỗ trợ | Đạt | Đạt có điều kiện | Phiên bản operator, CRD, support matrix và quy trình nâng cấp. |

Ma trận cần ghi rõ phiên bản và cấu hình đã đánh giá. “Nền tảng A hỗ trợ CSI” là thông tin quá chung; cần nêu driver nào, phiên bản nào, loại volume nào, vùng triển khai nào và có hỗ trợ snapshot/restore hay không. Tương tự, “có autoscaling” chưa đủ nếu ứng dụng dựa vào custom metric mà nền tảng chỉ cung cấp metric CPU và bộ nhớ.

## 6. Quy trình xác minh trên môi trường mục tiêu

### Bước 1: Chốt cấu hình nền tảng cần đánh giá

Ghi phiên bản Kubernetes, loại node, hệ điều hành, kiến trúc CPU, vùng triển khai, CNI, CSI, Ingress/Gateway, cơ chế identity, policy và các add-on do nhà cung cấp quản lý. Với nền tảng managed Kubernetes, kiểm tra lịch phát hành, cửa sổ nâng cấp và danh sách extension được hỗ trợ của nhà cung cấp.

### Bước 2: Kiểm tra manifest và chart

Render Helm chart để xem tài nguyên thực tế được tạo ra; kiểm tra phiên bản API, trường cấu hình, image, security context, affinity, toleration, volume và service account. Các lệnh sau hỗ trợ khảo sát:

```bash
# Phiên bản client và control plane
kubectl version

# Hệ điều hành và kiến trúc của các node
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch

# API resource và CRD hiện có
kubectl api-resources
kubectl get crd

# StorageClass hiện có
kubectl get storageclass

# Render và kiểm tra Helm chart
helm lint ./chart
helm template sample ./chart --values values-target.yaml
```

Các lệnh khảo sát chỉ phản ánh cluster đang truy cập và cấu hình hiện tại. Chúng không thay thế tài liệu hỗ trợ phiên bản của nhà cung cấp, cũng không chứng minh toàn bộ luồng ứng dụng đã hoạt động.

### Bước 3: Kiểm tra với API server

Khi đã có manifest, có thể yêu cầu API server kiểm tra schema và admission bằng server-side dry run:

```bash
kubectl apply --dry-run=server -f rendered-manifests/
```

Kết quả thành công cho thấy API server hiện tại chấp nhận các tài nguyên trong lần kiểm tra đó. Nó không chứng minh controller đã reconcile thành công, volume có thể mount, DNS hoạt động hoặc ứng dụng xử lý được lưu lượng. Custom resource cũng chỉ kiểm tra được khi CRD tương ứng đã có mặt và schema phù hợp.

### Bước 4: Xác minh từng extension

Với từng phụ thuộc, kiểm tra tài liệu phát hành và trạng thái runtime. Ví dụ: kiểm tra controller của Ingress/Gateway đã sẵn sàng; tạo PVC thử để xác minh provision và mount; tạo custom resource thử để xác minh operator reconcile; kiểm tra metric thực sự xuất hiện trước khi cấu hình HPA dùng metric đó.

Không nên chỉ dựa vào việc Pod của extension ở trạng thái `Running`. Hãy xác minh chức năng mà extension cung cấp. Một CSI controller có thể chạy nhưng không cấp phát được volume do thiếu quyền ở hệ thống lưu trữ; một metrics adapter có thể chạy nhưng không truy vấn được metric nguồn.

### Bước 5: Chạy thử nghiệm tích hợp

Triển khai một lát cắt nhỏ của ứng dụng trên môi trường gần với production. Kiểm tra luồng từ bên ngoài đến service, giao tiếp giữa các service, truy cập dữ liệu, xoay vòng secret, TLS, probe, autoscaling và graceful shutdown. Thử cả tình huống lỗi như Pod bị xóa, node bị drain, volume được gắn lại và controller tạm thời khởi động lại.

### Bước 6: Diễn tập nâng cấp

Đánh giá kịch bản nâng cấp Kubernetes và extension theo thứ tự mà nhà cung cấp yêu cầu. Kiểm tra API deprecated, CRD, conversion webhook, chart, image và custom resource. Thử phục hồi dữ liệu từ backup, kiểm tra khả năng quay lui và ghi nhận những thay đổi không thể đảo ngược.

### Bước 7: Chốt quyết định và điều kiện vận hành

Gắn mỗi kết quả vào một bằng chứng có thể xem lại: tài liệu hỗ trợ, cấu hình đã kiểm thử, log, kết quả lệnh hoặc biên bản thử nghiệm. Với các mục “đạt có điều kiện” và “chưa xác minh”, ghi người phụ trách, hành động cần hoàn tất và thời điểm phải hoàn tất trước khi đưa hệ thống vào production.

## 7. Ví dụ: đánh giá một ứng dụng web có nhiều tích hợp

Giả sử ứng dụng gồm API, worker và PostgreSQL. API nhận HTTPS từ người dùng; worker đọc công việc từ hàng đợi; cả hai cần truy cập secret bên ngoài cluster. PostgreSQL cần volume bền vững, snapshot định kỳ và khả năng khôi phục. Hệ thống dùng HPA để tăng số worker theo độ dài hàng đợi.

Danh mục phụ thuộc có thể được lập như sau:

| Phụ thuộc | Mức độ | Cách xác minh | Phương án khi không đáp ứng |
|---|---|---|---|
| Ingress hoặc Gateway controller | Bắt buộc | Kiểm tra TLS, host/path routing và health check từ bên ngoài. | Dùng controller khác sau khi kiểm thử lại annotation và hành vi định tuyến. |
| CSI driver và StorageClass | Bắt buộc | Tạo PVC, mount vào Pod, ghi/đọc dữ liệu, thử mở rộng và snapshot/restore. | Chọn driver hoặc dịch vụ lưu trữ khác; đánh giá lại hiệu năng và tính nhất quán. |
| Secret controller | Bắt buộc nếu dùng secret ngoài cluster | Kiểm tra đồng bộ, quyền truy cập, cập nhật và xử lý khi nguồn secret tạm gián đoạn. | Tích hợp cơ chế secret được nền tảng hỗ trợ và sửa cấu hình ứng dụng nếu cần. |
| Metrics adapter | Bắt buộc cho autoscaling theo hàng đợi | Xác minh metric xuất hiện qua API và HPA thực sự tăng/giảm replica. | Dùng adapter tương thích khác hoặc điều chỉnh thiết kế scaling. |
| Operator quản lý PostgreSQL | Có điều kiện | Kiểm tra CRD, phiên bản operator, backup, restore, failover và nâng cấp. | Tự quản lý database theo quy trình khác hoặc dùng dịch vụ database bên ngoài. |
| Observability agent | Tùy chọn đối với khả năng khởi chạy, bắt buộc theo yêu cầu vận hành | Kiểm tra log, metric, trace và cảnh báo đến đúng hệ thống. | Dùng pipeline quan sát khác đã được tổ chức hỗ trợ. |

Trong ví dụ này, nền tảng chỉ được coi là đáp ứng yêu cầu production khi các phụ thuộc bắt buộc đã được xác minh và các điều kiện vận hành được chấp nhận. Nếu metric hàng đợi chưa hoạt động, API vẫn có thể phục vụ người dùng nhưng worker sẽ không tự mở rộng theo tải như thiết kế. Nếu snapshot tạo được nhưng chưa từng restore thử, khả năng khôi phục dữ liệu vẫn chưa được chứng minh.

## 8. Những sai lầm thường gặp

**Chỉ kiểm tra Pod ở trạng thái `Running`.** Trạng thái này không phản ánh đầy đủ khả năng phục vụ, kết nối dữ liệu, chính sách bảo mật hoặc hành vi khi tải tăng. Cần kiểm thử theo luồng nghiệp vụ và các điều kiện lỗi.

**Cho rằng Kubernetes API giống nhau ở mọi bản phân phối.** API lõi có thể tương đồng, nhưng phiên bản, cấu hình mặc định, quyền truy cập và danh sách add-on được hỗ trợ có thể khác nhau. Phải đánh giá đúng bản phân phối và cấu hình cụ thể.

**Coi CRD là toàn bộ extension.** CRD chỉ định nghĩa API; controller/operator mới thực hiện hành vi mong muốn. Cần kiểm tra cả hai, cùng webhook và dịch vụ phụ trợ nếu có.

**Dùng tên add-on thay cho bằng chứng tương thích.** Hai nền tảng cùng có “Ingress”, “CSI” hoặc “autoscaling” vẫn có thể khác về tính năng, phiên bản, giới hạn và trách nhiệm hỗ trợ. Ghi rõ implementation và capability đã thử nghiệm.

**Bỏ qua vòng đời nâng cấp.** Một extension đang chạy tốt có thể trở thành điểm nghẽn khi cluster nâng phiên bản. Kiểm tra kế hoạch nâng cấp đồng bộ, API bị loại bỏ, chuyển đổi CRD và khả năng phục hồi trước khi chọn nền tảng.

**Đánh đồng “chưa biết” với “đạt”.** Thiếu tài liệu hoặc chưa có môi trường thử nghiệm là một rủi ro còn mở. Hãy giữ trạng thái “chưa xác minh”, chỉ định người xử lý và đặt điều kiện hoàn tất rõ ràng.

## 9. Checklist trước khi chọn nền tảng

- [ ] Đã ghi phiên bản Kubernetes mục tiêu và thời gian hỗ trợ/nâng cấp của nhà cung cấp.
- [ ] Đã xác minh image, hệ điều hành, kiến trúc CPU và yêu cầu phần cứng của workload.
- [ ] Đã rà soát API Kubernetes, Helm chart, manifest và custom resource.
- [ ] Đã lập danh mục CNI, CSI, Ingress/Gateway, DNS, metrics, secret, policy, operator và observability cần dùng.
- [ ] Mỗi extension có phiên bản tương thích, chủ sở hữu vận hành và hướng dẫn hỗ trợ rõ ràng.
- [ ] Đã kiểm tra CRD, controller, webhook, RBAC và thứ tự nâng cấp của extension.
- [ ] Đã xác minh mạng, lưu trữ, snapshot/restore, bảo mật và autoscaling bằng thử nghiệm thực tế.
- [ ] Đã kiểm tra hành vi khi Pod, node hoặc controller gặp sự cố.
- [ ] Đã diễn tập nâng cấp và xác định cách khôi phục khi thay đổi thất bại.
- [ ] Mọi mục chưa xác minh hoặc đạt có điều kiện đều có người phụ trách và thời hạn xử lý.

## 10. Kết luận

Kiểm tra tương thích ứng dụng giúp biến yêu cầu triển khai thành bằng chứng cụ thể để so sánh nền tảng. Cần đánh giá đồng thời phiên bản Kubernetes, image và node, API, mạng, lưu trữ, bảo mật, khả năng quan sát và các extension mà ứng dụng sử dụng. Với mỗi extension, phải xác định capability, phiên bản, CRD/controller liên quan, trách nhiệm hỗ trợ và đường nâng cấp.

Một lựa chọn nền tảng đáng tin cậy là lựa chọn mà các phụ thuộc bắt buộc đã được xác minh trên cấu hình mục tiêu, các điều kiện còn lại được ghi nhận minh bạch và đội vận hành có thể duy trì chúng qua toàn bộ vòng đời cluster. Đây là cơ sở để triển khai workload, tự phục hồi, mở rộng và nâng cấp một cách có kiểm soát.
