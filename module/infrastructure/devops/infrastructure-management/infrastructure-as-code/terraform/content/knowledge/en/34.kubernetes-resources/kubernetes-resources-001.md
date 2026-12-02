# Phân định Terraform quản lý cụm với công cụ triển khai ứng dụng lên cụm

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt lớp hạ tầng và cấu hình nền tảng của Kubernetes với vòng đời ứng dụng chạy trên cụm.
- Xác định phần việc phù hợp cho Terraform, Helm, kubectl và công cụ GitOps như Argo CD hoặc Flux.
- Thiết kế ranh giới sở hữu tài nguyên để tránh nhiều công cụ cùng sửa một đối tượng.
- Tổ chức quy trình thay đổi, kiểm tra và bàn giao giữa nhóm hạ tầng với nhóm phát triển ứng dụng.

## Vì sao cần phân định trách nhiệm?

Một hệ thống Kubernetes thường có hai nhóm thay đổi diễn ra với nhịp độ khác nhau. Nhóm thứ nhất tạo và duy trì môi trường để workload có thể chạy: mạng, cụm điều khiển, node, danh tính, quyền truy cập, lưu trữ và các thành phần nền tảng. Nhóm thứ hai đưa phiên bản ứng dụng vào môi trường đó: Deployment, Service, cấu hình, phiên bản image, số bản sao và quy tắc phát hành.

Terraform được thiết kế để mô tả hạ tầng bằng cấu hình khai báo, lập kế hoạch thay đổi và quản lý vòng đời tài nguyên thông qua state. Các công cụ Kubernetes như kubectl, Helm và bộ điều khiển GitOps tập trung vào việc áp dụng hoặc duy trì trạng thái mong muốn của workload trong cụm. Chúng có thể thao tác lên cùng một API Kubernetes, nhưng phục vụ những mục tiêu vận hành khác nhau.

Nếu không thống nhất quyền sở hữu, hai công cụ có thể liên tục ghi đè thay đổi của nhau. Ví dụ, Terraform đặt số replica của một Deployment là hai, trong khi một bộ điều khiển khác tăng lên bốn. Lần `terraform apply` tiếp theo có thể đưa số replica về hai; bộ điều khiển còn lại lại điều chỉnh về bốn. Kết quả là trạng thái khó dự đoán, kế hoạch thay đổi gây nhiễu và việc xử lý sự cố trở nên phức tạp.

Ranh giới rõ ràng giúp mỗi tài nguyên có một nơi chịu trách nhiệm chính, đồng thời vẫn cho phép Terraform và công cụ triển khai phối hợp trong một quy trình thống nhất.

## Terraform quản lý những gì?

Terraform phù hợp với các tài nguyên có vòng đời tương đối dài và cần được quản lý có kiểm soát qua môi trường, tài khoản hoặc vùng triển khai. Trong bối cảnh Kubernetes, phạm vi thường gồm:

| Nhóm tài nguyên | Ví dụ | Trách nhiệm điển hình của Terraform |
|---|---|---|
| Hạ tầng cụm | Cụm Kubernetes, control plane được quản lý, node pool hoặc nhóm máy chủ | Tạo, cấu hình, nâng cấp theo kế hoạch và hủy cụm khi được phê duyệt |
| Mạng và kết nối | VPC/VNet, subnet, route, firewall/security group, load balancer nền tảng | Thiết lập đường kết nối và chính sách mạng ở lớp hạ tầng |
| Danh tính và quyền | IAM/service account phía nhà cung cấp, vai trò truy cập cụm, liên kết danh tính | Cấp quyền cho người vận hành, node và workload theo mô hình bảo mật đã chọn |
| Lưu trữ nền tảng | Disk, volume, storage account, cấu hình tích hợp CSI | Chuẩn bị dịch vụ lưu trữ và các phụ thuộc ở lớp hạ tầng |
| Thành phần nền tảng | Add-on mạng, DNS, ingress controller, metrics hoặc policy engine | Cài đặt khi thành phần đó được xem là một phần của nền tảng và có chủ sở hữu rõ ràng |
| Tài nguyên dùng chung | Namespace nền tảng, quota hoặc một số policy cấp cụm | Quản lý khi chúng thuộc hợp đồng vận hành của nền tảng và không bị công cụ khác quản lý |

Phạm vi chính xác phụ thuộc nhà cung cấp và kiến trúc. Với dịch vụ Kubernetes được quản lý, Terraform thường tạo cụm, node pool, cấu hình mạng và quyền truy cập thông qua provider của nhà cung cấp. Với cụm tự vận hành, Terraform có thể cấp máy ảo, mạng, đĩa và các thành phần phụ trợ; công cụ cài đặt Kubernetes có thể đảm nhận phần khởi tạo cụm.

Terraform cũng có provider Kubernetes và Helm. Vì vậy, về mặt kỹ thuật, Terraform có thể tạo Namespace, ConfigMap, Secret, Deployment hoặc cài Helm chart. Khả năng này không có nghĩa mọi đối tượng ứng dụng đều nên được đưa vào Terraform. Quyết định cần dựa trên quyền sở hữu và vòng đời: tài nguyên đó có phải cấu hình nền tảng ổn định, hay là một phần của nhịp phát hành ứng dụng?

## Công cụ triển khai ứng dụng quản lý những gì?

Sau khi cụm sẵn sàng, nhóm ứng dụng cần một quy trình phát hành thường xuyên. Các công cụ dưới đây hỗ trợ những kiểu quy trình khác nhau:

- **kubectl** gửi manifest hoặc lệnh trực tiếp đến Kubernetes API. Nó hữu ích cho thao tác có chủ đích, kiểm tra và xử lý sự cố; các lệnh thủ công cần được ghi nhận để tránh tạo ra cấu hình ngoài quy trình.
- **Helm** đóng gói các manifest thành chart, cho phép cấu hình bằng values, quản lý phiên bản release, nâng cấp và rollback. Helm thường phù hợp với ứng dụng có nhiều tài nguyên Kubernetes cần phát hành cùng nhau.
- **Argo CD hoặc Flux** theo dõi cấu hình được lưu trong Git và liên tục đối chiếu trạng thái trong cụm với trạng thái đã khai báo. Đây là cách tiếp cận GitOps, phù hợp khi muốn thay đổi ứng dụng đi qua review và lịch sử commit.
- **Pipeline CI/CD** kiểm thử, xây dựng image, quét image, cập nhật manifest hoặc chart và kích hoạt quá trình phát hành. Pipeline thường điều phối các công cụ trên thay vì tự trở thành nơi lưu trạng thái lâu dài của cụm.

Nhóm ứng dụng thường sở hữu Deployment, StatefulSet, DaemonSet của ứng dụng, Service, Ingress hoặc Gateway route ở cấp ứng dụng, ConfigMap, Secret được cung cấp theo cơ chế bảo mật của tổ chức, HPA, Job và phiên bản image. Nhóm nền tảng vẫn có thể đặt tiêu chuẩn, policy và giới hạn cho các đối tượng đó.

Không có một danh sách tài nguyên áp dụng cho mọi tổ chức. Chẳng hạn, một Ingress Controller là thành phần nền tảng, trong khi một Ingress định tuyến đến ứng dụng cụ thể thường thuộc nhóm ứng dụng. Tương tự, Namespace có thể do nền tảng tạo trước, còn các Deployment bên trong do nhóm ứng dụng quản lý.

## Ranh giới trách nhiệm đề xuất

Một cách phân chia dễ vận hành là coi Terraform quản lý **nơi ứng dụng chạy**, còn công cụ phát hành quản lý **ứng dụng chạy như thế nào**.

```mermaid
flowchart TB
    subgraph TF[Terraform - vòng đời nền tảng]
        A[Cloud account và mạng]
        B[Cụm Kubernetes và node pool]
        C[Danh tính và quyền truy cập]
        D[Add-on nền tảng dùng chung]
        A --> B
        B --> C
        B --> D
    end
    subgraph APP[Công cụ triển khai ứng dụng]
        E[Git repository của ứng dụng]
        F[CI: kiểm thử và đóng gói image]
        G[Helm hoặc GitOps controller]
        H[Deployment, Service và cấu hình ứng dụng]
        E --> F --> G --> H
    end
    B -->|Cung cấp endpoint và thông tin truy cập| G
```

Terraform tạo cụm và cung cấp đầu ra cần thiết như endpoint, chứng thư CA hoặc thông tin tham chiếu để quy trình triển khai kết nối. Thông tin xác thực nên được lấy qua cơ chế danh tính ngắn hạn hoặc secret manager phù hợp; tránh ghi token nhạy cảm trực tiếp vào mã nguồn hay đầu ra state có quyền truy cập rộng.

Sau khi cụm sẵn sàng, pipeline hoặc GitOps controller triển khai ứng dụng. Quy trình ứng dụng có thể chạy độc lập nhiều lần mà không cần `terraform apply` mỗi khi đổi image hoặc số replica. Ngược lại, thay đổi node pool hay mạng không nên buộc nhóm ứng dụng phát hành lại toàn bộ workload.

Ví dụ về cấu trúc kho mã:

```text
infrastructure/
  environments/
    dev/
    staging/
    production/
  modules/
    network/
    kubernetes-cluster/
    cluster-addons/

applications/
  catalog-api/
    chart/
    values-dev.yaml
    values-production.yaml
  checkout-worker/
    base/
    overlays/
```

Đây là một cách tổ chức minh họa. Có thể dùng kho riêng cho hạ tầng và ứng dụng, hoặc mono-repo với quyền review riêng. Điều quan trọng là quy trình thay đổi, quyền ghi và chủ sở hữu của từng thư mục phải rõ ràng.

## Khi nào Terraform có thể quản lý tài nguyên bên trong cụm?

Có những trường hợp hợp lý để Terraform quản lý tài nguyên Kubernetes hoặc Helm release:

1. Tài nguyên là điều kiện để cụm hoạt động, ví dụ một add-on nền tảng cần có trước khi workload được triển khai.
2. Tài nguyên có vòng đời gắn chặt với cụm và thay đổi ít, ví dụ một số Namespace nền tảng, policy cấp cụm hoặc cấu hình tích hợp.
3. Nhóm nền tảng chịu trách nhiệm từ đầu đến cuối và đã xác định Terraform là nguồn khai báo duy nhất cho các tài nguyên đó.
4. Quy trình tạo cụm và cài thành phần nền tảng có thứ tự rõ ràng, xử lý được phụ thuộc và quyền truy cập.

Ví dụ, một Helm chart cho thành phần giám sát dùng chung có thể được cài bởi Terraform nếu nhóm nền tảng quản lý cả phiên bản chart lẫn cấu hình của nó. Khi đó, GitOps hoặc một pipeline khác không được đồng thời quản lý cùng release.

Ngược lại, ứng dụng nghiệp vụ thường phát hành nhiều lần mỗi ngày và có quy trình rollback riêng. Đưa toàn bộ Deployment và Helm release của ứng dụng vào cùng state Terraform với mạng và cụm làm tăng phạm vi ảnh hưởng của mỗi lần apply. Một thay đổi image có thể khiến người vận hành phải chạy quy trình có quyền thay đổi hạ tầng rộng hơn mức cần thiết.

Nếu vẫn chọn Terraform để quản lý workload, hãy giới hạn rõ module, state, quyền truy cập và quy trình review. Không để Terraform và GitOps cùng ghi vào một đối tượng hoặc cùng quản lý một Helm release.

## Tránh xung đột giữa các công cụ

Kubernetes cho phép nhiều client gửi cập nhật đến API server. Vì thế, chỉ đặt tên công cụ trong tài liệu là chưa đủ; cần quy định quyền sở hữu ở cấp tài nguyên và trường dữ liệu.

Một số nguyên tắc thực hành:

- **Một chủ sở hữu cho mỗi đối tượng:** xác định công cụ chịu trách nhiệm tạo, cập nhật và xóa từng Deployment, Helm release, Namespace hoặc add-on.
- **Một nguồn khai báo cho mỗi trường được quản lý:** tránh để Terraform đặt `spec.replicas` trong khi một bộ điều khiển khác cũng liên tục ghi trường đó. Nếu dùng Horizontal Pod Autoscaler, hãy thiết kế cấu hình để bộ điều khiển scale và công cụ triển khai không tranh quyền sở hữu replica.
- **Tách state theo vòng đời và quyền hạn:** state hạ tầng cụm nên có phạm vi và quyền truy cập phù hợp với thay đổi mạng, node và IAM; ứng dụng nên có quy trình phát hành với quyền hẹp hơn.
- **Quy định ranh giới add-on:** lập danh sách add-on do Terraform cài, add-on do nhà cung cấp quản lý và add-on do GitOps quản lý. Không đưa một chart vào hai cơ chế cài đặt.
- **Quản lý bí mật đúng cách:** không commit kubeconfig, token hay mật khẩu. Hạn chế dữ liệu nhạy cảm trong state, bảo vệ backend, mã hóa khi lưu và kiểm soát người có quyền đọc state.
- **Có quy trình bàn giao:** Terraform chỉ báo cụm và phụ thuộc nền tảng đã sẵn sàng sau khi kiểm tra thành công; pipeline ứng dụng chỉ triển khai khi endpoint, quyền và các add-on bắt buộc hoạt động.
- **Xử lý drift có chủ đích:** phân biệt thay đổi ngoài quy trình với thay đổi tự động hợp lệ như replica do HPA điều chỉnh. Không áp dụng kế hoạch chỉ để xóa mọi khác biệt trước khi hiểu nguyên nhân.

Khi cần chuyển quyền sở hữu, hãy thực hiện như một thay đổi có kế hoạch: xác định công cụ mới, ngừng reconcile từ công cụ cũ, nhập hoặc bàn giao trạng thái theo cơ chế phù hợp, rồi xác minh công cụ mới nhận đúng đối tượng. Không xóa đối tượng đang chạy chỉ để làm sạch state nếu chưa đánh giá tác động.

## Quy trình phối hợp từ tạo cụm đến phát hành

Một quy trình mẫu có thể gồm các bước sau:

1. **Chuẩn bị thay đổi hạ tầng.** Nhóm nền tảng cập nhật Terraform, định dạng và xác thực cấu hình, kiểm tra provider/module và chạy `terraform plan` để xem tài nguyên sẽ được tạo, sửa hoặc xóa.
2. **Review kế hoạch.** Người có thẩm quyền kiểm tra tác động, đặc biệt với thay đổi thay thế cụm, node pool, mạng, IAM và lưu trữ. Chỉ áp dụng kế hoạch đã được duyệt.
3. **Tạo hoặc cập nhật cụm.** Chạy `terraform apply` theo quy trình được kiểm soát. Sau đó xác minh cụm truy cập được, node sẵn sàng và các tích hợp nền tảng cần thiết hoạt động.
4. **Cung cấp thông tin kết nối.** Xuất hoặc phân phối endpoint và cơ chế xác thực an toàn cho pipeline/GitOps. Tránh chia sẻ thông tin truy cập rộng hơn phạm vi cần thiết.
5. **Phát hành ứng dụng.** Pipeline kiểm thử và đẩy image; Helm hoặc GitOps controller cập nhật workload theo cấu hình đã review. Theo dõi rollout và kiểm tra health/readiness.
6. **Theo dõi và rollback.** Nếu rollout lỗi, nhóm ứng dụng rollback phiên bản ứng dụng theo cơ chế của công cụ phát hành. Nếu nguyên nhân nằm ở hạ tầng, nhóm nền tảng xử lý bằng quy trình Terraform tương ứng.

Hai quy trình có thể được tự động hóa trong một hệ thống CI/CD, nhưng nên có quyền, phê duyệt và lịch sử thay đổi phù hợp với mức ảnh hưởng của từng loại tài nguyên.

## Ví dụ tình huống

Một nhóm triển khai dịch vụ `catalog-api` lên cụm Kubernetes. Cụm chạy trên hạ tầng đám mây, có ba node worker, một ingress controller dùng chung và một GitOps controller.

| Thay đổi | Công cụ phù hợp | Lý do |
|---|---|---|
| Tăng node pool từ ba lên năm node | Terraform | Thay đổi năng lực hạ tầng và vòng đời node |
| Tạo subnet mới cho node | Terraform | Thuộc mạng nền tảng |
| Nâng phiên bản ingress controller dùng chung | Công cụ đang sở hữu add-on, ví dụ Terraform hoặc GitOps | Phải theo đúng một chủ sở hữu đã được quy định |
| Phát hành image `catalog-api` phiên bản mới | Pipeline ứng dụng và Helm/GitOps | Là thay đổi phiên bản ứng dụng |
| Tăng số replica theo lưu lượng | HPA | Đây là điều chỉnh runtime do autoscaler đảm nhiệm |
| Tạo database được quản lý bên ngoài cụm | Terraform hoặc quy trình hạ tầng dữ liệu | Là dịch vụ hạ tầng có vòng đời độc lập với release ứng dụng |

Giả sử Terraform quản lý Deployment của `catalog-api` với hai replica, còn HPA tự điều chỉnh số replica theo CPU. Nếu cấu hình Terraform liên tục khẳng định giá trị replica bằng hai, lần apply có thể xung đột với HPA. Thiết kế cần thống nhất rằng HPA chịu trách nhiệm số replica trong runtime và cấu hình triển khai không giành lại trường này. Cách biểu diễn cụ thể phụ thuộc provider và phiên bản tài nguyên; phải kiểm tra hành vi lập kế hoạch trước khi áp dụng.

Tình huống này cho thấy ranh giới không chỉ nằm ở tên công cụ. Nó còn nằm ở việc công cụ nào được phép điều khiển một trường cụ thể trong suốt vòng đời tài nguyên.

## Kiểm tra trước khi thay đổi

Trước khi thêm một tài nguyên Kubernetes vào Terraform hoặc chuyển nó sang Helm/GitOps, hãy trả lời:

1. Tài nguyên thuộc nền tảng dùng chung hay thuộc một ứng dụng cụ thể?
2. Ai chịu trách nhiệm tạo, cập nhật, rollback và xóa tài nguyên?
3. Công cụ nào hiện đang quản lý đối tượng và những trường nào nó ghi?
4. Có HPA, operator hoặc controller nào khác cũng điều chỉnh trạng thái này không?
5. Tài nguyên có cần thay đổi độc lập với cụm hoặc release ứng dụng không?
6. State, quyền truy cập, bí mật và quy trình khôi phục đã phù hợp với phạm vi ảnh hưởng chưa?
7. Có thể chứng minh thay đổi bằng plan, review, rollout status và kiểm tra sau triển khai không?

Nếu chưa trả lời được ai sở hữu đối tượng, chưa nên đưa đối tượng đó vào một công cụ quản lý mới. Hãy thống nhất chủ sở hữu và cách bàn giao trước khi thay đổi cấu hình.

## Những hiểu lầm thường gặp

**“Terraform có provider Kubernetes nên mọi manifest đều nên nằm trong Terraform.”** Provider chỉ cung cấp khả năng quản lý. Việc có nên dùng hay không phụ thuộc nhịp thay đổi, quyền hạn, state và chủ sở hữu tài nguyên.

**“Helm thay thế Terraform.”** Helm quản lý release của chart trong Kubernetes; nó không thay thế toàn bộ việc tạo mạng, cụm, node pool hoặc quyền ở lớp nhà cung cấp.

**“GitOps tự động giải quyết mọi xung đột.”** GitOps giúp đối chiếu trạng thái với Git, nhưng vẫn có thể xung đột nếu Terraform hoặc một controller khác sửa cùng đối tượng. Cần ranh giới sở hữu rõ ràng.

**“Chỉ cần tách hai kho Git là đủ.”** Hai kho riêng giúp phân quyền và review, nhưng không ngăn hai hệ thống cùng ghi vào một tài nguyên. Cần kiểm soát cả quyền sở hữu trong cụm.

**“Terraform plan luôn phản ánh mọi thay đổi runtime.”** Plan phản ánh cách Terraform nhìn thấy tài nguyên qua provider và state. Các controller, autoscaler và thay đổi ngoài Terraform có thể tạo khác biệt; cần hiểu drift trước khi apply.

## Kết luận

Terraform thường là công cụ phù hợp để tạo và duy trì hạ tầng Kubernetes cùng các thành phần nền tảng có vòng đời dài. Helm, kubectl, pipeline CI/CD và GitOps thường phù hợp hơn với vòng đời phát hành ứng dụng. Terraform vẫn có thể quản lý một số tài nguyên trong cụm, miễn là phạm vi đó được xác định rõ và mỗi đối tượng chỉ có một chủ sở hữu điều khiển.

Khi thiết kế quy trình, hãy bắt đầu từ vòng đời và quyền sở hữu của tài nguyên, sau đó mới chọn công cụ. Cách làm này giúp nhóm nền tảng thay đổi cụm có kiểm soát, nhóm ứng dụng phát hành độc lập và cả hai phối hợp mà không ghi đè trạng thái của nhau.
