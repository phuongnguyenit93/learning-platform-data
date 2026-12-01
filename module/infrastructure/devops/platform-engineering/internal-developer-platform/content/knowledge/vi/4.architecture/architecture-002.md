# Phân biệt mặt phẳng điều khiển nền tảng với nơi ứng dụng thực thi

Một Internal Developer Platform (IDP) thường kết nối hai nhóm năng lực có mục tiêu khác nhau: nơi người dùng khai báo, quản lý và điều phối dịch vụ; và nơi mã ứng dụng thực sự chạy, xử lý yêu cầu và lưu trữ dữ liệu. Nhóm thứ nhất thường được gọi là **control plane của nền tảng**; nhóm thứ hai là **execution plane** hoặc **runtime plane của ứng dụng**.

Phân biệt hai mặt phẳng này giúp đội platform engineering xác định ranh giới kiến trúc và trách nhiệm vận hành. Người phát triển cần một giao diện và API thống nhất để yêu cầu dịch vụ, tài nguyên và triển khai. Ứng dụng cần môi trường thực thi ổn định, đủ tài nguyên, có mạng, lưu trữ và khả năng quan sát. Control plane điều phối việc tạo và quản lý môi trường; execution plane cung cấp nơi các workload hoạt động.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, cách phân chia này giúp giải thích IDP như một sản phẩm nội bộ: service catalog, template, self-service API và chính sách nằm trong luồng quản lý nền tảng; ứng dụng được triển khai vào các môi trường thực thi phù hợp. Hai mặt phẳng phối hợp chặt chẽ nhưng có vòng đời, đặc tính lỗi và yêu cầu bảo mật riêng.

## Hai mặt phẳng giải quyết hai loại công việc

### Control plane của nền tảng

Control plane là tập hợp các thành phần tiếp nhận ý định của người dùng, kiểm tra yêu cầu, lưu trạng thái mong muốn, điều phối công việc và theo dõi kết quả. Nó cung cấp giao diện để lập trình viên yêu cầu năng lực nền tảng mà không cần trực tiếp thao tác mọi hệ thống hạ tầng.

Các thành phần thường gặp gồm:

- **Developer portal và CLI:** điểm truy cập để khám phá tài liệu, template, dịch vụ và khởi chạy công việc.
- **Service catalog:** thông tin có cấu trúc về dịch vụ, nhóm sở hữu, repository, môi trường và phụ thuộc.
- **Template và golden path:** cấu trúc dự án, cấu hình mặc định và quy trình đã được kiểm chứng.
- **Self-service API:** hợp đồng máy có thể gọi để tạo dịch vụ, yêu cầu tài nguyên hoặc thay đổi cấu hình.
- **Workflow engine và orchestrator:** điều phối các bước như tạo repository, cấp namespace, thiết lập pipeline và đăng ký dịch vụ.
- **Identity, authorization và policy:** xác thực người dùng, phân quyền và kiểm tra guardrails.
- **Desired-state store và controller:** lưu trạng thái mong muốn, so sánh với trạng thái thực tế và đưa hệ thống về trạng thái phù hợp.
- **Integration adapters:** kết nối hệ thống quản lý mã nguồn, CI/CD, cloud, Kubernetes, secrets và observability.

Control plane có thể bao gồm nhiều dịch vụ và kho dữ liệu, được triển khai trên một hoặc nhiều cụm hạ tầng. Vì vậy, “mặt phẳng” ở đây là ranh giới chức năng và trách nhiệm, không nhất thiết là một máy chủ hoặc một mạng vật lý riêng.

### Execution plane của ứng dụng

Execution plane là nơi workload của ứng dụng được khởi chạy và phục vụ công việc nghiệp vụ. Tùy kiến trúc tổ chức, đây có thể là Kubernetes, máy ảo, nền tảng container, serverless hoặc môi trường ứng dụng được quản lý.

Execution plane thường bao gồm:

- **Compute:** node, máy ảo, container runtime, function runtime hoặc tài nguyên xử lý khác.
- **Application workloads:** API, worker, scheduled job, frontend, consumer và các thành phần nghiệp vụ.
- **Network path:** ingress, load balancer, service discovery, network policy và kết nối giữa các dịch vụ.
- **Storage:** volume, object storage, database và các hệ thống lưu trữ mà ứng dụng sử dụng.
- **Runtime configuration:** biến môi trường, tham số chạy, cấu hình kết nối và tham chiếu đến secrets.
- **Workload observability:** log, metrics, traces, health checks và tín hiệu phục vụ vận hành ứng dụng.

Đội sở hữu ứng dụng chịu trách nhiệm về mã nguồn, hành vi nghiệp vụ, cấu hình dịch vụ và cách ứng dụng phản ứng với lỗi. Đội nền tảng cung cấp các môi trường và năng lực dùng chung để ứng dụng chạy an toàn, đáng tin cậy và có thể mở rộng.

## Sơ đồ kiến trúc khái niệm

Sơ đồ dưới đây thể hiện luồng từ yêu cầu của lập trình viên đến việc workload chạy trong môi trường thực thi. Các thành phần cụ thể có thể khác nhau tùy tổ chức.

~~~mermaid
flowchart TB
    Dev["Lập trình viên / Nhóm sản phẩm"]

    subgraph CP["Control plane của IDP"]
        Portal["Developer portal / CLI"]
        API["Self-service API"]
        Catalog["Service catalog và templates"]
        Auth["Identity, authorization và policy"]
        Orchestrator["Workflow / Orchestrator"]
        Desired["Desired-state store"]
        Controller["Provisioning controllers"]
    end

    subgraph EP["Execution plane của ứng dụng"]
        Infra["Cloud / Kubernetes / VM / Serverless"]
        Runtime["Application runtime"]
        Workload["API, worker và jobs"]
        Data["Network, storage và database"]
        Telemetry["Logs, metrics, traces"]
    end

    Dev --> Portal
    Dev --> API
    Portal --> Catalog
    Portal --> API
    API --> Auth
    Auth --> Orchestrator
    Catalog --> Orchestrator
    Orchestrator --> Desired
    Desired --> Controller
    Controller --> Infra
    Infra --> Runtime
    Runtime --> Workload
    Workload <--> Data
    Workload --> Telemetry
    Telemetry --> Portal
    Controller --> Desired
~~~

Control plane nhận yêu cầu và điều phối thay đổi; execution plane nhận cấu hình và tài nguyên để chạy workload. Tín hiệu quan sát từ execution plane có thể được đưa về hệ thống giám sát và portal để người dùng xem trạng thái. Đây là luồng thông tin phản hồi, không có nghĩa mọi dữ liệu nghiệp vụ phải đi xuyên qua control plane.

## Luồng yêu cầu từ khai báo đến thực thi

Một IDP thường sử dụng mô hình khai báo: người dùng mô tả kết quả mong muốn, hệ thống nền tảng thực hiện các bước cần thiết để tạo ra kết quả đó. Cách làm này giúp tách ý định khỏi chi tiết triển khai.

Giả sử một nhóm muốn tạo dịch vụ API mới. Luồng có thể diễn ra như sau:

1. **Khám phá:** lập trình viên tìm loại dịch vụ phù hợp trong service catalog và chọn template đã được tổ chức hỗ trợ.
2. **Khai báo:** người dùng cung cấp tên dịch vụ, nhóm sở hữu, môi trường, mức tài nguyên dự kiến và các thông tin bắt buộc.
3. **Xác thực và kiểm tra chính sách:** control plane xác minh danh tính, quyền tạo dịch vụ, giới hạn tài nguyên và các điều kiện bảo mật.
4. **Lưu trạng thái mong muốn:** yêu cầu hợp lệ được ghi nhận cùng thông tin về phiên bản template, cấu hình và đích triển khai.
5. **Điều phối cấp phát:** workflow gọi các hệ thống liên quan để tạo repository, cấu hình pipeline, cấp namespace hoặc môi trường, gắn danh tính và thiết lập tài nguyên.
6. **Đưa workload vào execution plane:** pipeline đóng gói ứng dụng và triển khai workload vào môi trường thực thi được chọn.
7. **Kiểm tra trạng thái:** controller và các hệ thống quan sát kiểm tra tài nguyên đã sẵn sàng hay chưa; kết quả được cập nhật về control plane.
8. **Hiển thị và duy trì:** portal hiển thị trạng thái, endpoint, tài liệu, chủ sở hữu và thông tin vận hành để nhóm tiếp tục phát triển dịch vụ.

Trong quy trình này, lập trình viên mô tả nhu cầu ở mức dịch vụ. Control plane xử lý việc kiểm tra và phối hợp. Execution plane chạy chương trình và phục vụ lưu lượng thực tế.

### Ví dụ về một khai báo dịch vụ

Một manifest minh họa có thể mô tả những thuộc tính mà người dùng quan tâm:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  name: orders-api
  owner: team-commerce
spec:
  template: web-api
  runtime:
    type: kubernetes
    environment: production
  resources:
    cpu: "500m"
    memory: "512Mi"
  exposure:
    visibility: internal
  observability:
    logs: enabled
    metrics: enabled
    traces: enabled
~~~

Đây là ví dụ khái niệm, không phải schema chuẩn của một sản phẩm cụ thể. Người dùng khai báo tên, chủ sở hữu, loại template, môi trường, tài nguyên và nhu cầu quan sát. Control plane xác thực khai báo, áp dụng chính sách và chuyển đổi nó thành các cấu hình hoặc lệnh dành cho hệ thống đích.

Manifest không nhất thiết phải chứa mật khẩu, token hoặc giá trị bí mật. Nó nên tham chiếu đến danh tính hay secret đã được quản lý bởi hệ thống chuyên trách. Quyền truy cập thực tế cần được cấp theo nguyên tắc tối thiểu.

## Desired state, actual state và reconciliation

Một điểm quan trọng trong kiến trúc control plane là phân biệt **desired state** (trạng thái mong muốn) với **actual state** (trạng thái thực tế).

- Desired state mô tả kết quả hệ thống cần đạt, chẳng hạn một dịch vụ có hai replica, dùng một phiên bản image cụ thể và có endpoint nội bộ.
- Actual state phản ánh những gì đang tồn tại trong môi trường: số replica đang chạy, phiên bản image đã triển khai, trạng thái health check và tài nguyên được cấp.

Controller theo dõi sự khác biệt giữa hai trạng thái. Nếu số replica thực tế thấp hơn số mong muốn, controller có thể yêu cầu runtime tạo thêm replica. Nếu một tài nguyên chưa được cấp, controller có thể thử lại thao tác hoặc báo trạng thái chờ xử lý.

Quá trình liên tục quan sát, so sánh và điều chỉnh này thường được gọi là **reconciliation**. Nó giúp hệ thống phục hồi sau những thay đổi tạm thời và giảm phụ thuộc vào việc con người phải thực hiện lại từng bước.

Một luồng reconciliation đơn giản:

~~~mermaid
flowchart TD
    A["Đọc desired state"] --> B["Quan sát actual state"]
    B --> C{"Hai trạng thái đã khớp?"}
    C -->|Có| D["Ghi nhận Ready"]
    C -->|Chưa| E["Tính toán phần chênh lệch"]
    E --> F["Thực hiện thay đổi an toàn"]
    F --> G["Ghi nhận kết quả và lỗi nếu có"]
    G --> B
~~~

Controller cần được thiết kế để xử lý việc chạy lại an toàn. Trong thực tế, một yêu cầu có thể được gửi nhiều lần do timeout hoặc retry. Vì vậy, các thao tác cấp phát cần tính đến idempotency, định danh tài nguyên ổn định và khả năng phát hiện tài nguyên đã tồn tại. Nếu không, retry có thể tạo tài nguyên trùng lặp hoặc làm phát sinh chi phí ngoài dự kiến.

Không phải mọi hành động đều phù hợp với reconciliation tự động. Những thay đổi có rủi ro cao, có thể gây mất dữ liệu hoặc cần phê duyệt cần có cơ chế kiểm soát rõ ràng trước khi thực thi.

## Ranh giới trách nhiệm giữa hai mặt phẳng

Ranh giới tốt giúp người dùng biết họ có thể tự làm gì, đội nền tảng cam kết điều gì và nhóm ứng dụng chịu trách nhiệm phần nào.

| Công việc | Control plane của nền tảng | Execution plane và nhóm ứng dụng |
|---|---|---|
| Khởi tạo dịch vụ | Cung cấp catalog, template, API và workflow | Nhóm ứng dụng xác nhận tên, chủ sở hữu và nhu cầu nghiệp vụ |
| Cấp tài nguyên | Kiểm tra quyền, quota, policy và điều phối provisioning | Runtime cung cấp compute, network, storage theo cấu hình |
| Triển khai | Cung cấp pipeline, thông tin môi trường và cơ chế promotion | Workload được triển khai và chạy trong môi trường đích |
| Cấu hình bảo mật | Đưa guardrails, identity và secret reference vào lộ trình | Ứng dụng sử dụng danh tính, quyền và cấu hình đúng mục đích |
| Quan sát | Cung cấp nền tảng telemetry và chuẩn tích hợp | Nhóm ứng dụng định nghĩa tín hiệu nghiệp vụ và xử lý cảnh báo dịch vụ |
| Sự cố nền tảng | Khôi phục portal, API, orchestrator và controller | Nhóm ứng dụng xử lý lỗi logic và hành vi của workload |
| Vòng đời dịch vụ | Quản lý template, policy, API và năng lực nền tảng | Nhóm ứng dụng cập nhật mã nguồn, cấu hình và phiên bản dịch vụ |

Bảng này mô tả trách nhiệm điển hình. Ranh giới cụ thể cần được thống nhất theo mô hình tổ chức và hợp đồng dịch vụ nội bộ. Ví dụ, đội nền tảng có thể quản lý cụm Kubernetes nhưng nhóm ứng dụng vẫn phải chịu trách nhiệm về cấu hình readiness probe và giới hạn tài nguyên của workload.

Một nguyên tắc hữu ích là control plane chịu trách nhiệm cung cấp cách thức an toàn, nhất quán để yêu cầu và quản lý năng lực; nhóm ứng dụng chịu trách nhiệm về ứng dụng mà họ triển khai và cách ứng dụng sử dụng năng lực đó.

## Phân biệt với control plane và data plane của Kubernetes

Cần chú ý rằng cụm từ “control plane” còn được dùng trong kiến trúc Kubernetes và mạng. Đây là các phạm vi khác nhau.

Trong Kubernetes:

- **Kubernetes control plane** quản lý trạng thái cụm, lập lịch Pod, cung cấp API server và điều khiển các đối tượng trong cluster.
- **Kubernetes worker nodes** chạy Pod và container thông qua kubelet và container runtime.
- **Data plane của mạng** xử lý chuyển tiếp lưu lượng giữa Pod, node, service và các endpoint.

Trong IDP:

- **IDP control plane** là lớp sản phẩm nội bộ quản lý yêu cầu và điều phối các năng lực nền tảng.
- **Application execution plane** là môi trường chạy workload của ứng dụng.

IDP control plane có thể gọi Kubernetes API để tạo namespace, workload hoặc cấu hình tài nguyên. Khi đó, Kubernetes control plane tiếp tục điều khiển cụm. Có thể hình dung hai lớp quản lý lồng nhau: IDP quản lý trải nghiệm và vòng đời dịch vụ; Kubernetes quản lý trạng thái và tài nguyên trong cụm.

Vì vậy, không nên đồng nhất IDP control plane với Kubernetes control plane, cũng không nên gọi mọi thành phần chạy ứng dụng là Kubernetes data plane. Thuật ngữ cần được nêu rõ phạm vi trong tài liệu kiến trúc để tránh hiểu nhầm.

## Bảo mật tại ranh giới giữa hai mặt phẳng

Control plane có quyền điều phối và thường có khả năng tạo, sửa hoặc xóa tài nguyên trong execution plane. Nếu quyền này bị lạm dụng hoặc bị lộ, phạm vi ảnh hưởng có thể rất lớn. Vì vậy, ranh giới giữa hai mặt phẳng cần được thiết kế cùng với mô hình danh tính và phân quyền.

Một số nguyên tắc quan trọng:

- **Xác thực người dùng ở đầu vào:** mọi yêu cầu self-service cần gắn với danh tính và ngữ cảnh của người yêu cầu.
- **Phân quyền theo phạm vi:** người dùng chỉ được thao tác với dịch vụ, môi trường và tài nguyên thuộc quyền của họ.
- **Danh tính máy riêng biệt:** controller và integration adapter dùng service identity riêng, có quyền tối thiểu cần thiết.
- **Không chia sẻ quyền quản trị rộng:** portal không nên giữ một credential quản trị toàn cụm rồi sử dụng tùy tiện cho mọi người dùng.
- **Quản lý secrets tập trung:** secret được lưu trong hệ thống phù hợp; manifest và catalog chỉ chứa tham chiếu cần thiết.
- **Kiểm tra policy trước khi thực thi:** giới hạn vùng triển khai, loại tài nguyên, quota, image và cấu hình mạng cần được xác minh.
- **Audit trail:** ghi lại ai yêu cầu, yêu cầu gì, policy nào được áp dụng và controller đã thực hiện thay đổi nào.

Cần xem xét cả đường đi của dữ liệu. Metadata dịch vụ như owner, repository và môi trường có thể phù hợp để lưu trong catalog; dữ liệu nghiệp vụ của ứng dụng, token và secrets không nên bị đưa vào control plane nếu không có lý do rõ ràng và biện pháp bảo vệ tương ứng.

## Độ tin cậy và cô lập lỗi

Hai mặt phẳng có đặc tính lỗi khác nhau. Nếu portal hoặc API của IDP tạm thời không truy cập được, các workload đang chạy thường vẫn tiếp tục phục vụ yêu cầu. Tuy nhiên, người dùng có thể không tạo được dịch vụ mới, thay đổi cấu hình hoặc xem trạng thái qua giao diện. Một số controller cũng có thể ngừng reconciliation nếu control plane của nền tảng không hoạt động.

Ngược lại, nếu execution plane gặp sự cố, ứng dụng có thể mất khả năng phục vụ dù portal vẫn truy cập bình thường. Người dùng có thể xem trạng thái lỗi và mở yêu cầu khắc phục qua IDP, nhưng giao diện không thể tự biến một runtime hỏng thành runtime khỏe mạnh nếu hạ tầng phía sau không đáp ứng.

| Tình huống | Ảnh hưởng đến control plane | Ảnh hưởng đến ứng dụng |
|---|---|---|
| Portal ngừng hoạt động | Người dùng mất một điểm truy cập; API có thể vẫn hoạt động | Workload hiện có thường tiếp tục chạy |
| API/orchestrator lỗi | Không nhận hoặc điều phối được yêu cầu mới | Workload đang chạy thường không bị dừng ngay |
| Controller ngừng reconciliation | Trạng thái mong muốn không được áp dụng hoặc sửa sai lệch | Workload có thể tiếp tục chạy nhưng thay đổi mới bị trì hoãn |
| Kubernetes/runtime gặp sự cố | Control plane có thể báo trạng thái degraded | Workload trên môi trường bị ảnh hưởng có thể gián đoạn |
| Network hoặc storage của ứng dụng lỗi | Portal có thể vẫn hoạt động và hiển thị tín hiệu cảnh báo | Ứng dụng có thể mất kết nối hoặc không đọc/ghi được dữ liệu |

Để giảm tác động, cần xác định rõ các mục tiêu sẵn sàng và phục hồi cho từng mặt phẳng. Control plane nên có khả năng chịu lỗi của các tích hợp, hàng đợi yêu cầu bền vững khi phù hợp, retry có giới hạn, timeout, trạng thái lỗi dễ hiểu và quy trình khôi phục. Execution plane cần các cơ chế riêng như phân tán workload, health check, autoscaling, backup và disaster recovery theo yêu cầu của ứng dụng.

Không nên giả định rằng portal sẵn sàng cao đồng nghĩa với ứng dụng sẵn sàng cao. Hai mặt phẳng cần được giám sát và kiểm thử theo các mục tiêu khác nhau.

## Các cách triển khai ranh giới kiến trúc

Không có một cách triển khai duy nhất cho mọi tổ chức. Một số mô hình phổ biến:

### Control plane tập trung, execution plane phân tán

Một control plane quản lý catalog, policy và workflow chung; workload chạy ở nhiều cluster, tài khoản cloud, vùng địa lý hoặc môi trường. Mô hình này giúp thống nhất trải nghiệm và quản trị, đồng thời cho phép ứng dụng chạy gần người dùng hoặc dữ liệu.

Đổi lại, control plane cần quản lý kết nối đến nhiều môi trường và xử lý khác biệt giữa các đích triển khai. Mất kết nối đến một cluster không nên làm hỏng toàn bộ khả năng quản lý các cluster còn lại.

### Control plane theo miền hoặc theo vùng

Tổ chức lớn có thể triển khai nhiều control plane theo miền sản phẩm, khu vực hoặc mức độ nhạy cảm. Mỗi miền có thể quản lý policy và tích hợp riêng trong một khung chuẩn chung.

Mô hình này giúp giảm phạm vi ảnh hưởng và đáp ứng yêu cầu pháp lý hoặc mạng, nhưng cần quản lý tính nhất quán của API, template, catalog và quy trình nâng cấp.

### Mô hình liên kết hoặc hybrid

Một control plane chung cung cấp catalog, tiêu chuẩn và API; các execution environment hoặc platform team tại từng khu vực thực hiện cấp phát và vận hành cục bộ. Cách này cân bằng giữa tiêu chuẩn chung và quyền tự chủ của từng miền.

Dù chọn mô hình nào, tổ chức cần xác định ai sở hữu metadata, policy, controller, runtime, secrets và quá trình hỗ trợ. Ranh giới không rõ dễ dẫn đến việc một thay đổi bị nhiều nhóm cùng quản lý hoặc không nhóm nào chịu trách nhiệm.

## Những quyết định thiết kế cần cân nhắc

Khi thiết kế ranh giới giữa control plane và execution plane, đội platform engineering nên trả lời các câu hỏi sau:

1. **Control plane quản lý những đối tượng nào?** Service, environment, deployment, resource request hay cả cấu hình vận hành?
2. **Đâu là nguồn dữ liệu chuẩn?** Catalog, repository khai báo, database trạng thái hay hệ thống cloud đích?
3. **Thay đổi được thực thi đồng bộ hay bất đồng bộ?** Tác vụ cấp tài nguyên lâu nên có request ID và trạng thái để người dùng theo dõi.
4. **Controller chạy ở đâu?** Tập trung trong control plane hay đặt gần từng cluster để giảm phụ thuộc kết nối?
5. **Quyền được phân phối thế nào?** Người dùng, controller và hệ thống tích hợp cần các danh tính và phạm vi quyền riêng.
6. **Điều gì xảy ra khi một mặt phẳng mất kết nối?** Workload có tiếp tục chạy không, yêu cầu có được lưu lại không và trạng thái có được cập nhật sau khi khôi phục không?
7. **Làm sao hỗ trợ ngoại lệ?** Các ứng dụng có yêu cầu đặc biệt cần quy trình mở rộng hoặc phê duyệt rõ ràng.
8. **Đo thành công bằng gì?** Thời gian cấp môi trường, tỷ lệ workflow thành công, độ sẵn sàng runtime và trải nghiệm developer cần được đo riêng.

Các câu trả lời này tạo thành hợp đồng kiến trúc và vận hành giữa đội nền tảng với các nhóm sản phẩm.

## Chỉ số theo dõi từng mặt phẳng

Vì hai mặt phẳng có mục tiêu khác nhau, không nên dùng một bộ chỉ số duy nhất để đánh giá cả hai.

| Góc nhìn | Chỉ số của control plane | Chỉ số của execution plane |
|---|---|---|
| Khả dụng | Độ sẵn sàng portal/API, tỷ lệ yêu cầu được tiếp nhận | Độ sẵn sàng dịch vụ, tỷ lệ request thành công |
| Hiệu năng | Thời gian phản hồi API, thời gian hoàn tất workflow | Latency, throughput, thời gian xử lý request |
| Độ tin cậy | Tỷ lệ provisioning thành công, độ trễ reconciliation, số yêu cầu bị kẹt | Restart, crash, saturation, lỗi phụ thuộc |
| Bảo mật | Số yêu cầu bị policy từ chối, audit coverage, quyền quá rộng | Lỗ hổng runtime, cấu hình sai, sự kiện truy cập bất thường |
| Trải nghiệm | Thời gian từ yêu cầu đến môi trường sẵn sàng, số bước cần can thiệp | Chất lượng phục vụ người dùng cuối, lỗi nghiệp vụ và thời gian gián đoạn |

Một workflow hoàn tất thành công không đảm bảo ứng dụng hoạt động tốt; tương tự, ứng dụng có latency thấp không chứng minh quá trình tạo và quản lý dịch vụ dễ sử dụng. Cần liên kết hai nhóm chỉ số bằng định danh dịch vụ và deployment để truy vết từ yêu cầu của developer đến workload thực tế.

## Kết luận

Control plane của IDP tiếp nhận ý định, kiểm tra chính sách, quản lý trạng thái mong muốn và điều phối việc cung cấp năng lực nền tảng. Execution plane cung cấp compute, network, storage và runtime để workload ứng dụng thực sự chạy. Hai mặt phẳng phối hợp thông qua API, workflow, controller và tín hiệu quan sát, nhưng cần có ranh giới trách nhiệm, bảo mật, độ tin cậy và chỉ số riêng.

Thiết kế rõ ràng hai mặt phẳng giúp lập trình viên sử dụng self-service và golden path thuận tiện, trong khi đội nền tảng duy trì được khả năng quản trị ở quy mô lớn. Quan trọng hơn, nó giúp tổ chức biết sự cố hoặc điểm nghẽn nằm ở quy trình điều phối nền tảng hay ở môi trường chạy ứng dụng, từ đó xử lý đúng nơi và phát triển IDP như một sản phẩm nội bộ đáng tin cậy.

