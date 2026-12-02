# Vai trò của lập trình viên, nhóm nền tảng và người vận hành

Argo CD tự động đối soát ứng dụng Kubernetes với cấu hình mong muốn, nhưng con người vẫn phải quyết định cấu hình nào được chấp nhận, ai được thay đổi và ai chịu trách nhiệm khi dịch vụ có vấn đề. Một hệ thống có thể chạy đồng bộ rất nhanh mà vẫn khó vận hành nếu các nhóm không biết giới hạn trách nhiệm của mình.

Trong phần **Tổng quan** của module Argo CD, bài học này tập trung vào cách phối hợp giữa lập trình viên, nhóm nền tảng và người vận hành. Những khái niệm Application, ApplicationSet, Helm/Kustomize, RBAC, drift, rollback và nâng cấp được đặt vào bối cảnh công việc của từng vai trò.

Sau bài học, bạn có thể:

- Xác định người sở hữu hành vi ứng dụng, hệ thống phân phối và quá trình ứng phó sự cố.
- Phân biệt quyền kỹ thuật, quyền phê duyệt và trách nhiệm về kết quả.
- Thiết kế cách bàn giao từ thay đổi Git tới triển khai và xác nhận dịch vụ.
- Phân công xử lý drift, rollback, sự cố quyền truy cập và nâng cấp Argo CD.
- Viết một thỏa thuận trách nhiệm đủ cụ thể để dùng trong công việc hằng ngày.

## 1. Vai trò là một tập trách nhiệm

Ba vai trò trong bài không nhất thiết tương ứng với ba phòng ban:

- **Lập trình viên hoặc nhóm ứng dụng** sở hữu dịch vụ và hiểu hành vi mà dịch vụ cần cung cấp.
- **Nhóm nền tảng** xây dựng, chuẩn hóa và duy trì khả năng phân phối ứng dụng bằng Argo CD cùng hạ tầng liên quan.
- **Người vận hành** theo dõi hoạt động, điều phối thay đổi có ảnh hưởng vận hành và phục hồi khi có sự cố.

Một nhóm sản phẩm có thể vừa phát triển vừa trực vận hành dịch vụ. Trong tổ chức nhỏ, cùng một người có thể đảm nhiệm cả ba vai trò. Việc cần làm vẫn là xác định họ đang thực hiện trách nhiệm nào, bằng quyền nào và với bằng chứng gì.

Các phân công dưới đây là **mô hình tổ chức minh họa**, không phải quy định bắt buộc của Argo CD. Mỗi tổ chức cần điều chỉnh theo năng lực, quy mô và yêu cầu kiểm soát thay đổi.

### Ba câu hỏi để kiểm tra một cách phân công

| Câu hỏi | Nội dung cần xác định |
|---|---|
| Ai hiểu điều đúng cần đạt? | Hành vi ứng dụng, điều kiện sẵn sàng, tính tương thích và yêu cầu phục vụ |
| Ai duy trì khả năng thực hiện? | Argo CD, quyền truy cập, nguồn cấu hình, cluster và công cụ hỗ trợ |
| Ai quyết định và theo dõi lúc có rủi ro? | Người chấp thuận thay đổi, người điều phối sự cố và người xác nhận phục hồi |

Nếu câu trả lời chỉ là “DevOps làm”, cách phân công chưa đủ để biết ai sẽ sửa một readiness probe sai, ai xoay vòng credential Git và ai chấp nhận kết quả rollback.

## 2. Lập trình viên sở hữu điều gì?

### 2.1. Hành vi và khả năng vận hành của ứng dụng

Nhóm ứng dụng hiểu rõ một thay đổi mã có làm dịch vụ hoạt động đúng hay không. Trách nhiệm này tiếp tục sau khi image được build:

- Xác định cổng, lệnh khởi động, biến cấu hình và dependency cần thiết.
- Thiết kế startup, readiness và liveness probe phù hợp với ứng dụng.
- Đề xuất requests/limits dựa trên hiểu biết và đo đạc.
- Cung cấp log, metric và cách kiểm tra chức năng.
- Giải thích tính tương thích của phiên bản mới với dữ liệu và các dịch vụ liên quan.
- Duy trì hướng dẫn chẩn đoán những lỗi đặc thù của dịch vụ.

Ví dụ, nếu readiness probe trả thành công trong khi ứng dụng chưa kết nối được dependency bắt buộc, Argo CD có thể nhìn thấy các điều kiện tài nguyên có vẻ ổn nhưng người dùng vẫn gặp lỗi. Nhóm nền tảng có thể cung cấp mẫu probe; nhóm ứng dụng vẫn phải xác nhận mẫu đó diễn đạt đúng sự sẵn sàng của dịch vụ.

### 2.2. Thay đổi cấu hình ứng dụng trong phạm vi được giao

Lập trình viên có thể đề xuất thay đổi Helm values, Kustomize overlay hoặc manifest của dịch vụ thông qua pull request. Thay đổi cần giải thích được:

1. Vì sao cần sửa.
2. Môi trường nào bị ảnh hưởng.
3. Artifact và cấu hình nào sẽ chạy.
4. Cách xác nhận sau triển khai.
5. Cách khôi phục hoặc xử lý nếu phát sinh lỗi.

Quyền đề xuất không đồng nghĩa quyền tự phê duyệt mọi thay đổi. Một nhóm có thể được tự phục vụ môi trường dev, còn thay đổi namespace, chính sách truy cập hay tài nguyên dùng chung cần reviewer khác.

Nhóm ứng dụng cũng cần biết cấu hình đang được sinh từ đâu. Nếu Application do ApplicationSet tạo, sửa một trường trực tiếp trên Application có thể chỉ tạo ra thay đổi tạm thời rồi bị controller ghi đè. Đề xuất lâu dài phải đi vào template hoặc dữ liệu nguồn thích hợp.

### 2.3. Bằng chứng bàn giao

Một lần bàn giao tốt có thể gồm:

| Thông tin | Ví dụ nội dung |
|---|---|
| Phiên bản | Commit mã nguồn và image digest đầy đủ |
| Thay đổi triển khai | Pull request cấu hình và môi trường đích |
| Kết quả kiểm tra | Pipeline, test tích hợp và các cổng chất lượng liên quan |
| Tính tương thích | Có migration, thay đổi schema hoặc dependency cần phối hợp hay không |
| Xác minh | Thao tác nghiệp vụ, metric hoặc log cần quan sát |
| Khôi phục | Artifact trước đó và điều kiện để dùng lại an toàn |
| Liên hệ | Nhóm sở hữu dịch vụ và ca trực hỗ trợ |

Thông tin này giúp người nhận đánh giá quyết định phát hành mà không cần suy đoán từ tên image hoặc một dòng “CI xanh”.

## 3. Nhóm nền tảng sở hữu điều gì?

### 3.1. Khả năng phân phối ứng dụng

Nhóm nền tảng tạo ra một con đường đáng tin cậy để nhiều nhóm ứng dụng sử dụng Argo CD:

- Cài đặt, cấu hình và duy trì các thành phần Argo CD.
- Quản lý tích hợp danh tính, RBAC và phạm vi AppProject.
- Thiết lập truy cập repository và cluster theo mô hình được chọn.
- Cung cấp cấu trúc Application/ApplicationSet và quy ước tổ chức cấu hình.
- Chuẩn hóa cách render Helm/Kustomize và kiểm tra cấu hình.
- Theo dõi tình trạng của chính hệ thống GitOps.
- Chuẩn bị sao lưu, khôi phục và kế hoạch nâng cấp phù hợp.

Mục tiêu thực tế là nhóm ứng dụng có thể triển khai trong giới hạn đã được thiết kế, đồng thời nhóm nền tảng quản lý được các thay đổi ảnh hưởng nhiều dịch vụ.

Một mẫu Application tốt cần dễ hiểu về repository, revision, path, project, destination và sync policy. Nếu người dùng phải sửa trực tiếp hệ thống nền tảng để đổi một image của dịch vụ, trải nghiệm tự phục vụ còn thiếu phần bàn giao.

### 3.2. Phạm vi được phép

AppProject cho phép giới hạn các nguồn cấu hình, đích triển khai và loại tài nguyên Application có thể dùng. Nhóm nền tảng cần chuyển các ranh giới tổ chức thành cấu hình cụ thể, rồi kiểm tra chúng cùng quyền Kubernetes và Argo CD RBAC. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Ví dụ, nhóm `orders` có thể được triển khai Deployment và Service trong namespace của mình. Việc thêm một ClusterRole hoặc sửa ingress controller dùng chung cần được xét như thay đổi nền tảng vì phạm vi tác động rộng hơn.

Đặt tên project theo nhóm giúp tổ chức tài nguyên, nhưng tên gọi không tự tạo ra sự cô lập. Phải xem toàn bộ nguồn được tin cậy, tài nguyên có thể tạo và quyền thực tế của controller.

### 3.3. Chuẩn hóa có người sở hữu

Các quy ước chung cần có người duy trì:

| Quy ước hoặc thành phần | Câu hỏi nhóm nền tảng cần trả lời |
|---|---|
| Template Application | Trường nào nhóm ứng dụng được thay đổi? Trường nào là ranh giới bảo vệ? |
| Helm chart dùng chung | Ai phát hành phiên bản? Ai xác nhận tương thích? |
| Kustomize base dùng chung | Những overlay nào chịu ảnh hưởng khi sửa base? |
| ApplicationSet | Generator lấy dữ liệu từ đâu? Ai kiểm soát dữ liệu đó? |
| RBAC | Nhóm danh tính nào được thao tác lên phạm vi nào? |
| Chính sách sync | Khi nào auto-sync, prune hoặc self-heal được phép? |
| Credential | Ai cấp, lưu, xoay vòng và thu hồi? |
| Nâng cấp Argo CD | Ai đánh giá thay đổi, thử nghiệm và quyết định triển khai? |

Một thay đổi template dùng chung có thể ảnh hưởng nhiều ứng dụng dù diff chỉ có một dòng. Vì vậy, nhóm nền tảng cần xác định tập ứng dụng bị ảnh hưởng và thông báo cách chuyển đổi.

## 4. Người vận hành sở hữu điều gì?

### 4.1. Quan sát và điều phối

Người vận hành cần theo dõi cả khả năng phân phối lẫn chất lượng dịch vụ:

- Argo CD có truy cập nguồn và cluster được không?
- Application đang Synced, OutOfSync hay gặp lỗi so sánh?
- Tài nguyên đang Healthy, Progressing hoặc Degraded?
- Dịch vụ có đáp ứng tiêu chí phục vụ thực tế?
- Có thay đổi hoặc can thiệp nào đang diễn ra?
- Ai đang điều tra, ai quyết định bước tiếp theo và khi nào cần phối hợp thêm?

Một Application OutOfSync có thể do thay đổi Git chưa được sync, drift hoặc điều kiện khác cần kiểm tra. Đây là thông tin để điều tra; chưa đủ để kết luận dịch vụ đang gián đoạn.

Ngược lại, trạng thái Synced không bảo đảm mọi chức năng nghiệp vụ hoạt động. Người vận hành cần kết hợp thông tin Argo CD với event Kubernetes, log, metric và kiểm tra dịch vụ.

### 4.2. Tổ chức quá trình phục hồi

Trong một sự cố đa nhóm, người điều phối giúp giữ một bức tranh chung:

1. Xác định mức ảnh hưởng và phạm vi dịch vụ.
2. Ghi nhận phiên bản đang chạy, thay đổi gần nhất và trạng thái hệ thống.
3. Giao các nhánh điều tra cho người có chuyên môn.
4. Chốt phương án giảm ảnh hưởng theo thẩm quyền đã định.
5. Theo dõi kết quả sau mỗi thay đổi.
6. Xác nhận phục hồi bằng tiêu chí thống nhất.
7. Bàn giao công việc sửa lâu dài và khôi phục chính sách bình thường.

Điều phối không có nghĩa người trực phải tự sửa mọi lỗi. Với lỗi xử lý dữ liệu của ứng dụng, nhóm ứng dụng cung cấp phân tích và phương án. Với credential Git hết hạn, nhóm quản lý kết nối xử lý. Người điều phối giữ cho các hoạt động không xung đột và không bị bỏ sót.

### 4.3. Duy trì khả năng trực

Runbook cần chỉ ra nơi lấy bằng chứng, dấu hiệu cần nâng mức xử lý, người cần liên hệ và cách xác nhận phục hồi. Một runbook chỉ chứa lệnh sync hoặc restart chưa đủ nếu không giải thích khi nào dùng, tác động gì và kết quả cần quan sát.

Người trực cũng cần một đường truy cập khi Git hoặc giao diện Argo CD có vấn đề. Quyền khẩn cấp phải có phạm vi, thời hạn và cơ chế ghi nhận được tổ chức quy định trước.

## 5. Ma trận trách nhiệm minh họa

Có thể dùng RACI để làm rõ phân công:

- **R — Responsible:** thực hiện công việc.
- **A — Accountable:** chịu trách nhiệm cuối cùng cho quyết định hoặc kết quả của công việc đó.
- **C — Consulted:** được tham vấn.
- **I — Informed:** được thông báo.

Trong bảng dưới, `A/R` nghĩa là cùng vai trò vừa thực hiện vừa chịu trách nhiệm cuối cùng. Mỗi dòng có một đầu mối A; một công việc có thể có nhiều người thực hiện.

| Công việc | Nhóm ứng dụng | Nhóm nền tảng | Vận hành |
|---|---|---|---|
| Thiết kế hành vi, probe và cách kiểm tra dịch vụ | A/R | C | C |
| Build, kiểm tra và công bố artifact ứng dụng | A/R | C | I |
| Thiết lập đường triển khai cho dịch vụ mới | R | A/R | C |
| Duy trì AppProject và chính sách quyền chung | C | A/R | C |
| Đề xuất phát hành ứng dụng trong phạm vi được giao | A/R | I | C |
| Duy trì template hoặc chart dùng chung | C | A/R | C |
| Duy trì runbook đặc thù của dịch vụ | A/R | C | C |
| Tổ chức trực, định tuyến cảnh báo và điều phối sự cố | C | R | A/R |
| Phục hồi sự cố đa nhóm theo phương án đã chốt | R | R | A/R |
| Nâng cấp và xác minh hệ thống Argo CD | C | A/R | R |
| Ngừng cung cấp một dịch vụ | A/R | R | C |

Bảng cần điều chỉnh khi lập trình viên cũng trực dịch vụ hoặc khi người phê duyệt production thuộc một vai trò khác. RACI không tự cấp quyền kỹ thuật và không thay thế quy định phê duyệt.

Để ma trận có ích, mỗi dòng phải đi kèm nhóm hoặc người liên hệ thực tế. “Nhóm nền tảng” là tên vai trò; trong vận hành cần biết đó là nhóm nào và liên hệ bằng cách nào.

## 6. Quyền truy cập phải khớp với trách nhiệm

### 6.1. Ba lớp cần phân biệt

~~~mermaid
flowchart TD
    Human["Danh tính người hoặc automation"]
    Human --> Git["Quyền Git: đề xuất, duyệt, merge"]
    Human --> Argo["Quyền Argo CD: xem, sync, sửa cấu hình"]
    Human --> Direct["Quyền Kubernetes trực tiếp"]
    Git --> Desired["Nguồn trạng thái mong muốn"]
    Desired --> Controller["Argo CD controller"]
    Argo --> Controller
    Controller --> Kube["Kubernetes API trong phạm vi được cấp"]
    Direct --> Kube
~~~

Ba lớp này phục vụ các mục đích khác nhau:

| Lớp quyền | Câu hỏi |
|---|---|
| Git | Ai có thể thay đổi cấu hình được tin cậy? Ai phê duyệt thay đổi đó? |
| Argo CD | Ai có thể xem, sync hoặc quản lý các đối tượng của hệ thống phân phối? |
| Kubernetes | Controller và người dùng có thể thực hiện thao tác nào trên API cluster? |

Một người không có nút sync vẫn có thể ảnh hưởng triển khai nếu họ merge được cấu hình của Application đang auto-sync. Quyền Git vì vậy cần được xem cùng quyền triển khai. Tài liệu bảo mật Argo CD cũng nêu rằng khả năng ghi vào repository được tin cậy có thể làm thay đổi tài nguyên được triển khai. [Security Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/)

Ngược lại, cấp quyền xem Application không có nghĩa cấp quyền xem mọi log hoặc chạy exec vào workload. Các thao tác có mức ảnh hưởng và khả năng tiếp cận dữ liệu khác nhau cần được xem xét riêng.

### 6.2. Ví dụ quyền thao tác theo vai trò

Đoạn dưới minh họa các dòng trong `policy.csv`, giả định Application ở cách tổ chức namespace thông thường và object được định danh bằng `<project>/<application>`:

~~~csv
p, role:orders-dev, applications, get, orders/*, allow
p, role:orders-dev, applications, sync, orders/orders-dev, allow
g, org:orders-developers, role:orders-dev

p, role:orders-oncall, applications, get, orders/*, allow
p, role:orders-oncall, applications, sync, orders/orders-prod, allow
g, org:orders-oncall, role:orders-oncall
~~~

Trong ví dụ:

- Nhóm phát triển xem các Application thuộc project `orders` và được sync Application dev.
- Nhóm trực xem cùng phạm vi và được sync Application production.
- Tên nhóm SSO là minh họa; cấu hình thật phải khớp claim danh tính mà hệ thống nhận được.

Đây là đoạn trích để giải thích ý tưởng, không phải cấu hình RBAC hoàn chỉnh. Nếu dùng Applications in any namespace, cấu trúc object và phạm vi policy cần được điều chỉnh theo cấu hình tương ứng.

Argo CD hỗ trợ ánh xạ người dùng hoặc nhóm sang role và khai báo policy theo resource, action, object. Quyền mặc định từ `policy.default` cũng ảnh hưởng quyền hiệu lực, nên các dòng hẹp ở trên không tự thu hồi quyền đã có từ nơi khác. Cần kiểm tra policy thực tế với các danh tính đại diện. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)

Quyền `sync` cũng không thay thế việc kiểm tra nội dung đã merge. Nếu source đang trỏ tới revision không phù hợp, người có quyền sync cần biết chính xác mình đang yêu cầu triển khai cái gì.

### 6.3. Quyền quản lý ApplicationSet

ApplicationSet có thể tác động nhiều Application và nguồn dữ liệu generator cũng có thể ảnh hưởng kết quả sinh. Vì vậy, tổ chức phải kiểm soát cả quyền sửa ApplicationSet lẫn quyền ghi vào các đầu vào mà nó tin cậy.

Tài liệu bảo mật ApplicationSet yêu cầu quyền tạo, sửa, xóa ApplicationSet được cấp cho quản trị viên, đồng thời nhấn mạnh kiểm soát nguồn đầu vào, đặc biệt khi trường project được template hóa. Đây là lý do công việc quản trị ApplicationSet cần ranh giới chặt hơn việc cập nhật một tham chiếu image trong phạm vi dịch vụ. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)

Một mô hình tự phục vụ có thể cho nhóm ứng dụng đề xuất file dữ liệu theo schema hạn chế, còn nhóm nền tảng quản lý template và quyền chấp thuận. Phạm vi sửa file cần được đánh giá dựa trên khả năng nó tạo ra Application nào.

## 7. Phối hợp trong một thay đổi bình thường

Xét dịch vụ `orders` cần tăng phiên bản image và bổ sung một cấu hình mới.

### Bước 1: Nhóm ứng dụng chuẩn bị

Nhóm ứng dụng cung cấp artifact đã kiểm tra, giải thích biến cấu hình mới và xác định phiên bản cũ có còn tương thích hay không. Pull request cấu hình cần chỉ rõ môi trường đích và cách kiểm tra sau triển khai.

Nếu thay đổi chỉ nằm trong các trường mà nhóm đã được giao quyền, quy trình có thể vận hành tự phục vụ. Nếu cần namespace mới, quyền truy cập mới hoặc tài nguyên dùng chung, nhóm nền tảng tham gia trước khi triển khai.

### Bước 2: Quy trình kiểm tra và review áp dụng đúng phạm vi

Kiểm tra tự động có thể render Helm/Kustomize, kiểm tra schema và chính sách. Reviewer xem diff cùng các môi trường phụ thuộc phần dùng chung.

Người duyệt cần hiểu quyền phê duyệt của mình. Review hành vi ứng dụng, review ranh giới nền tảng và quyết định triển khai trong một cửa sổ vận hành là những trách nhiệm khác nhau; có thể cùng một người thực hiện nếu được giao rõ.

### Bước 3: Argo CD thực hiện theo chính sách

Sau khi thay đổi vào nguồn được theo dõi, Argo CD đối soát. Người vận hành hoặc người trực của nhóm ứng dụng quan sát revision, kết quả sync và health trong phạm vi trách nhiệm.

Nếu dùng cửa sổ sync, nhóm cần giải thích thời điểm và điều kiện được áp dụng. Sync window là cơ chế kiểm soát khi nào đồng bộ được cho phép hoặc bị chặn theo cấu hình, không tự chứng minh nội dung phát hành đã được phê duyệt. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

### Bước 4: Nhóm ứng dụng xác nhận kết quả

Nhóm ứng dụng xác nhận chức năng, dependency và chỉ số liên quan. Người theo dõi phát hành ghi nhận kết quả và chốt hoàn tất theo tiêu chí của dịch vụ.

Có thể biểu diễn quá trình phối hợp như sau:

~~~mermaid
sequenceDiagram
    participant App as Nhóm ứng dụng
    participant Git as Quy trình Git và review
    participant Plat as Nhóm nền tảng
    participant Argo as Argo CD
    participant Ops as Vận hành hoặc ca trực
    App->>Git: Đề xuất artifact và cấu hình
    opt Thay đổi chạm ranh giới nền tảng
        Git->>Plat: Yêu cầu đánh giá phạm vi
        Plat-->>Git: Quyết định và điều kiện áp dụng
    end
    Git->>Git: Kiểm tra và chấp nhận thay đổi
    Argo->>Git: Đọc revision được theo dõi
    Argo-->>Ops: Trạng thái sync và health
    Ops->>App: Phối hợp xác minh dịch vụ
    App-->>Ops: Kết quả chức năng và tiêu chí phục vụ
~~~

Với dịch vụ do nhóm phát triển trực tiếp vận hành, App và Ops có thể là cùng một nhóm. Sơ đồ vẫn hữu ích vì nó giữ riêng bước tạo thay đổi, bước thực thi và bước xác nhận.

## 8. Phối hợp khi xảy ra sự cố

### 8.1. Sau sync, ứng dụng lỗi khởi động

Giả sử Argo CD đã áp dụng đúng image được chọn, nhưng Pod liên tục khởi động lại:

- Người trực ghi nhận mức ảnh hưởng, revision cấu hình, image và thời điểm phát hành.
- Nhóm ứng dụng đọc log, kiểm tra lệnh khởi động, cấu hình và tính tương thích của phiên bản.
- Nhóm nền tảng hỗ trợ nếu có dấu hiệu lỗi render, admission, quyền, node hoặc kết nối thuộc phạm vi họ quản lý.
- Người có trách nhiệm quyết định phương án giảm ảnh hưởng dựa trên bằng chứng.
- Nhóm ứng dụng và người trực xác nhận kết quả sau thay đổi.

Cách phối hợp này tránh gửi mọi vấn đề về Argo CD chỉ vì sự cố xuất hiện sau một lần sync. Argo CD có thể đã thực hiện đúng một cấu hình chưa phù hợp với ứng dụng.

### 8.2. Repository không truy cập được

Nếu nhiều Application cùng lỗi lấy nguồn sau một lần xoay vòng credential:

- Người trực xác định các Application và repository bị ảnh hưởng.
- Nhóm quản lý credential kiểm tra quyền, thời hạn, kết nối và cấu hình mới.
- Nhóm nền tảng khôi phục khả năng truy cập theo quy trình.
- Nhóm ứng dụng phối hợp xác nhận các lần phát hành bị chậm và mức ảnh hưởng dịch vụ.

Lỗi lấy nguồn không tự chứng minh mọi workload đang chạy đều dừng. Cần tách ảnh hưởng tới khả năng triển khai khỏi ảnh hưởng tới khả năng phục vụ hiện tại.

### 8.3. Drift do thay đổi trực tiếp

Người trực tăng replica để giảm tải, trong khi Git vẫn khai báo giá trị khác. Nếu self-heal hoạt động và trường đó thuộc phạm vi Argo CD quản lý, thay đổi trực tiếp có thể bị đưa về giá trị mong muốn.

Quy trình xử lý cần xác định:

1. Ai được phép can thiệp trong sự cố.
2. Controller nào đang quản lý trường dữ liệu.
3. Có cần điều chỉnh đối soát theo quy trình khẩn cấp không.
4. Ai đưa quyết định lâu dài trở lại Git.
5. Ai khôi phục chính sách bình thường sau sự cố.

Đừng tắt một cơ chế đối soát diện rộng chỉ vì chưa tìm ra nguồn của một trường. Trong hệ thống có ApplicationSet, HPA hoặc operator, cần xem đầy đủ chuỗi sở hữu.

### 8.4. Rollback cần nhiều hơn quyền bấm nút

Người có quyền thực hiện rollback chưa chắc là người đủ thông tin để kết luận rollback an toàn.

Nhóm ứng dụng cần giải thích khả năng dùng lại artifact cũ, đặc biệt khi có migration dữ liệu hoặc thay đổi giao thức. Người trực phối hợp thời điểm và theo dõi ảnh hưởng. Nhóm nền tảng hỗ trợ điều chỉnh nguồn hoặc cơ chế đối soát khi cần.

Một phương án thường dùng là tạo thay đổi Git đưa cấu hình tới trạng thái phục hồi đã được chọn. Sau đó Argo CD thực hiện như một thay đổi được quản lý. Nếu phải dùng thao tác khẩn cấp ngoài luồng này, cần hòa giải nguồn quản lý sau khi giảm ảnh hưởng.

Bằng chứng hoàn tất phục hồi phải bao gồm dịch vụ hoạt động và các thay đổi tạm thời đã được xử lý. Chỉ nhìn thấy image cũ trong Deployment chưa đủ.

## 9. Nâng cấp Argo CD là công việc phối hợp

Nhóm nền tảng thường chủ trì nâng cấp Argo CD vì đây là thay đổi hệ thống phân phối dùng chung. Nhóm ứng dụng và vận hành cung cấp các trường hợp cần xác minh.

| Vai trò | Đóng góp trước nâng cấp | Đóng góp sau nâng cấp |
|---|---|---|
| Nhóm nền tảng | Đọc hướng dẫn theo lộ trình phiên bản, đánh giá cấu hình và tính năng bị ảnh hưởng, chuẩn bị phương án khôi phục | Kiểm tra controller, nguồn, xác thực, quyền và các luồng phân phối |
| Nhóm ứng dụng | Cung cấp ứng dụng đại diện, chart/overlay đặc thù và tiêu chí chức năng | Xác nhận render, triển khai và hành vi dịch vụ phù hợp |
| Vận hành | Thống nhất thời điểm, cách theo dõi và người điều phối | Theo dõi lỗi, cảnh báo, khả năng thao tác và các dấu hiệu bất thường |

Cần tham khảo hướng dẫn nâng cấp tương ứng với đường đi phiên bản thực tế, thay vì giả định mọi lần nâng cấp đều có cùng bước. Tài liệu chính thức tổ chức hướng dẫn tổng quan và hướng dẫn chuyển phiên bản để phục vụ việc đánh giá này. [Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

Bộ ứng dụng đại diện nên bao phủ những cách triển khai đang dùng: Helm, Kustomize, ApplicationSet và các tích hợp đặc thù có ảnh hưởng. Mức kiểm tra phải phù hợp phạm vi thay đổi; không cần biến một nâng cấp nhỏ thành việc kiểm tra lại toàn bộ nghiệp vụ nếu không có cơ sở.

Ngoài việc thành phần Argo CD chạy lại, cần xác nhận quyền của người dùng vẫn đúng và các nhóm vẫn thực hiện được thao tác đã được giao.

## 10. Viết thỏa thuận trách nhiệm cho một dịch vụ

Một tài liệu ngắn, có người cập nhật, thường hữu ích hơn một sơ đồ tổ chức chung. Với dịch vụ `orders`, có thể ghi:

~~~text
Dịch vụ: orders
Nhóm sở hữu: nhóm ứng dụng Orders
Nhóm hỗ trợ nền tảng: nhóm Platform
Đầu mối trực: ca trực Orders, phối hợp trực Platform khi cần

Nguồn triển khai:
- Repository cấu hình và đường dẫn theo từng môi trường
- Application/ApplicationSet liên quan
- Cluster, namespace và AppProject

Quyền thay đổi:
- Ai đề xuất, ai duyệt, ai được merge
- Ai được sync trong mỗi môi trường
- Những thay đổi cần review nền tảng

Tiêu chí hoàn tất:
- Revision cấu hình dự kiến đã được đối soát
- Workload đạt điều kiện sẵn sàng
- Kiểm tra chức năng và chỉ số dịch vụ đạt yêu cầu

Xử lý sự cố:
- Ai điều phối, ai quyết định phương án khôi phục
- Cách liên hệ và điều kiện chuyển cấp hỗ trợ
- Cách dùng, thu hồi quyền khẩn cấp
- Ai cập nhật Git và khôi phục chính sách tạm thay đổi

Bảo trì:
- Người sở hữu credential và lịch xoay vòng
- Người sở hữu chart/base/template dùng chung
- Người xác nhận khi nâng cấp Argo CD
~~~

Các đường dẫn và đầu mối phải điền bằng dữ liệu thực. Với dịch vụ chưa có người trực riêng, cần ghi rõ cơ chế hỗ trợ được thống nhất thay vì để trống.

### Khi nào cần cập nhật thỏa thuận?

Cập nhật khi dịch vụ đổi nhóm sở hữu, chuyển cluster, đổi mô hình ApplicationSet, thêm môi trường, thay đổi quyền production hoặc thay đổi cơ chế trực. Thu hồi quyền cũ là một phần của việc chuyển giao sở hữu.

Khi ngừng dịch vụ, phải xác định ai chấp thuận xóa workload, dữ liệu nào cần giữ và Application/ApplicationSet nào tạo ra tài nguyên. Cách xóa ứng dụng có thể liên quan finalizer, prune và tài nguyên có trạng thái; cần đánh giá trước khi thực hiện.

## 11. Dấu hiệu mô hình phối hợp đang gặp vấn đề

| Dấu hiệu | Điều cần xem lại |
|---|---|
| Nhóm nền tảng phải sửa từng image cho mọi đội | Phạm vi tự phục vụ và khả năng kiểm tra tự động |
| Không ai biết ai duyệt thay đổi production | Trách nhiệm A và quy trình phê duyệt thực tế |
| Mọi người dùng chung tài khoản admin | Danh tính cá nhân, quyền theo vai trò và khả năng truy vết |
| Lỗi sau deploy luôn được chuyển qua lại giữa các nhóm | Bằng chứng bàn giao và tiêu chí phân loại sự cố |
| Người trực biết dịch vụ lỗi nhưng không có quyền quan sát | Quyền xem trạng thái, log và công cụ chẩn đoán cần thiết |
| Sửa tay thường bị hoàn nguyên mà không rõ lý do | Nguồn trạng thái mong muốn và chuỗi controller sở hữu |
| Template thay đổi làm nhiều dịch vụ lỗi cùng lúc | Phạm vi review, kiểm tra tương thích và cách phát hành thay đổi chung |
| Đã phục hồi nhưng auto-sync vẫn bị tắt nhiều ngày | Bàn giao sau sự cố và người chịu trách nhiệm khôi phục chính sách |

Các chỉ số có thể theo dõi gồm thời gian từ đề xuất tới triển khai, thời gian chờ review, số lần chuyển trách nhiệm trong sự cố và số thay đổi khẩn cấp chưa được hòa giải về Git. Chúng nên giúp tìm điểm nghẽn của quy trình, không dùng để quy lỗi máy móc cho một vai trò.

## 12. Thực hành phân công trước khi cấp quyền

Chọn một dịch vụ dev hoặc một ví dụ giả lập, rồi thực hiện các bước sau:

1. Ghi tên nhóm ứng dụng, nhóm nền tảng và đầu mối vận hành thực tế.
2. Liệt kê các đầu vào đang được Argo CD tin cậy: repository, chart, base, template và dữ liệu generator nếu có.
3. Xác định ai có thể sửa từng đầu vào và ai phê duyệt thay đổi.
4. Lập ma trận trách nhiệm cho tạo dịch vụ, phát hành, chẩn đoán, rollback, nâng cấp và ngừng dịch vụ.
5. Mô tả các quyền Git, Argo CD và Kubernetes cần cho từng vai trò.
6. Dùng danh tính thực hành để xác minh các quyền quan sát và thao tác trong phạm vi được phép.
7. Diễn tập trên bàn một lần rollout lỗi và một lần credential nguồn hết hạn.
8. Ghi nhận thông tin còn thiếu, đầu mối chưa rõ hoặc quyền chưa phù hợp rồi cập nhật thỏa thuận.

Không cần gây gián đoạn hệ thống thật để hoàn thành bài tập. Với diễn tập trên bàn, kết quả cần có là một chuỗi quyết định rõ: ai nhận tín hiệu, ai thu thập bằng chứng, ai chọn cách xử lý, ai thực hiện và ai xác nhận kết quả.

Khi ba vai trò có thể trả lời thống nhất các câu hỏi đó, Argo CD trở thành một phần dễ hiểu trong quy trình vận hành: nhóm ứng dụng biết cách đưa thay đổi của mình vào hệ thống, nhóm nền tảng duy trì con đường thực hiện, và người vận hành có đủ thông tin để phối hợp khi kết quả không như mong đợi.
