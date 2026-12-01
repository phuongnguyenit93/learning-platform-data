# Theo dõi cảnh báo bảo mật, luân chuyển thông tin xác thực và ứng phó sự cố

Argo CD nằm trên đường đi từ cấu hình trong Git đến tài nguyên Kubernetes. Vì vậy, một lỗi bảo mật trong hệ thống phân phối có thể ảnh hưởng nhiều ứng dụng cùng lúc; một token Git có quyền ghi bị lộ cũng có thể tạo thay đổi triển khai hợp lệ về mặt cơ chế đồng bộ. Vận hành an toàn cần trả lời được ba câu hỏi: hệ thống nào đang bị ảnh hưởng, quyền truy cập nào cần thay đổi, và bằng chứng nào đủ để mở lại hoạt động phân phối.

Bài học xây dựng một quy trình vận hành mẫu cho đội dùng Argo CD theo GitOps. Các mốc xử lý, biểu mẫu và tình huống dưới đây là thiết kế minh họa để đội điều chỉnh theo hệ thống thực tế. Đây không phải danh sách CVE hiện hành hay cam kết rằng một phiên bản cố định luôn an toàn.

## 1. Mục tiêu và kiến thức nền

Sau bài này, bạn có thể:

- Đối chiếu một cảnh báo với phiên bản, thành phần và cấu hình thật đang chạy.
- Lập danh mục thông tin xác thực theo nơi cấp, nơi sử dụng, phạm vi quyền và cơ chế thu hồi.
- Thực hiện luân chuyển có kế hoạch mà vẫn chứng minh được thông tin mới đã được dùng.
- Phân biệt luân chuyển định kỳ với ứng phó khi có dấu hiệu bị lộ hoặc sử dụng trái phép.
- Bảo toàn bằng chứng cần thiết, giới hạn tác động và phục hồi từ một trạng thái đáng tin cậy.
- Đặt điều kiện đóng sự cố và mở lại tự động hóa.

Bạn nên hiểu Application, ApplicationSet, AppProject, đồng bộ thủ công và tự động, Kubernetes Secret, ServiceAccount và RBAC. Trong bài, **credential** chỉ token, mật khẩu, khóa riêng, chứng chỉ kèm khóa riêng hoặc thông tin tương đương giúp xác thực. **Issuer** là nơi cấp hoặc quản lý hiệu lực credential; **consumer** là tiến trình thực sự dùng credential đó.

Một AppProject hay chính sách RBAC đúng là lớp giảm tác động. Nó không thay thế việc vá thành phần có lỗi, bảo vệ Git và kiểm soát credential ở nơi cấp.

## 2. Tổ chức vòng đời xử lý

Nên duy trì hai luồng công việc có liên hệ:

| Luồng | Đầu vào | Kết quả cần có |
|---|---|---|
| Quản lý lỗ hổng | Advisory, cảnh báo dependency, kết quả quét image | Kết luận ảnh hưởng có căn cứ, bản vá hoặc biện pháp tạm có chủ sở hữu |
| Quản lý truy cập | Credential đến hạn, đổi nhân sự, thay quyền, nghi lộ | Credential mới hoạt động đúng phạm vi; credential cũ mất hiệu lực theo cơ chế của issuer |

Nếu xuất hiện bằng chứng sử dụng trái phép, mở luồng ứng phó sự cố để điều phối cả hai. Chỉ nâng phiên bản phần mềm không xử lý hết các quyền mà kẻ tấn công có thể đã lấy được. Chỉ đổi token cũng chưa loại bỏ thành phần hoặc cấu hình gây lộ token.

~~~mermaid
flowchart TD
    A[Cảnh báo hoặc dấu hiệu bất thường] --> B[Đối chiếu tài sản và bằng chứng]
    B --> C{Có dấu hiệu bị xâm nhập?}
    C -->|Chưa có| D[Vá hoặc luân chuyển theo kế hoạch]
    C -->|Có hoặc nghi ngờ đáng kể| E[Điều phối sự cố và giới hạn tác động]
    E --> F[Thu hồi quyền bị lộ và loại bỏ nguyên nhân]
    D --> G[Kiểm chứng bằng thao tác mới]
    F --> G
    G --> H[Phục hồi từng phần và theo dõi]
    H --> I[Đóng công việc với bằng chứng]
~~~

Phân công trước khi có sự cố giúp tránh khoảng trống trách nhiệm. Ví dụ, đội nền tảng quản lý bản cài Argo CD; đội Kubernetes quản lý danh tính truy cập cluster; đội quản trị Git quản lý quyền repo; đội danh tính quản lý SSO; đội ứng dụng đánh giá thay đổi workload. Với sự cố thực tế, chỉ định một người điều phối và người ghi dòng thời gian, kể cả khi một người đảm nhận nhiều vai trò.

## 3. Chuẩn bị danh mục tài sản có thể đối chiếu

Một dòng “Argo CD đang chạy phiên bản X” thường chưa đủ. Bản cài có thể chứa repo-server, API server, application-controller, ApplicationSet controller, Dex, Redis, Config Management Plugin và các công cụ bổ sung. Image Updater hoặc operator quản lý bản cài cũng có vòng đời riêng.

Danh mục đề xuất:

| Trường | Ví dụ minh họa | Mục đích |
|---|---|---|
| Định danh instance | `delivery-prod-region-a` | Khoanh đúng bản cài |
| Cluster và namespace quản trị | Context quản trị đã xác minh, namespace `argocd` | Tránh thao tác sai đích |
| Thành phần và container | `repo-server`, sidecar plugin | Xác định đường khai thác |
| Image được cấu hình | Repository, tag hoặc digest | Đối chiếu nguồn khai báo |
| Image thực tế | `imageID` của container đang chạy | Phát hiện khác biệt giữa khai báo và runtime |
| Phiên bản chương trình | Version hoặc build đã kiểm chứng | Đối chiếu affected range |
| Cách cài | Helm, manifest, operator; phiên bản cấu hình | Chọn đúng đường nâng cấp |
| Quyền và kết nối | Git được đọc, cluster được ghi, đường ra mạng | Ước lượng phạm vi tác động |
| Chủ sở hữu | Người chịu trách nhiệm và kênh trực | Chuyển việc đúng người |
| Thời điểm thu thập | UTC và nguồn bằng chứng | Tránh dùng dữ liệu cũ |

Không đồng nhất phiên bản Helm chart với phiên bản Argo CD. Không suy ra image đang chạy chỉ từ tag trong Deployment; khi rollout chưa hoàn tất có thể có nhiều phiên bản cùng tồn tại. Với image tự đóng gói, cần biết cả các công cụ và sidecar được thêm vào.

Các lệnh sau chỉ đọc một số trường, dành cho môi trường bạn có quyền quan sát. Thay context và namespace bằng giá trị đã kiểm chứng:

~~~bash
kubectl --context delivery-admin -n argocd get pods \
  -o 'custom-columns=POD:.metadata.name,CONTAINERS:.spec.containers[*].name,IMAGES:.spec.containers[*].image,IMAGE_IDS:.status.containerStatuses[*].imageID'

kubectl --context delivery-admin -n argocd get deployments,statefulsets \
  -o 'custom-columns=KIND:.kind,NAME:.metadata.name,IMAGES:.spec.template.spec.containers[*].image'
~~~

Đầu ra này không in nội dung Secret nhưng vẫn có thông tin hạ tầng nội bộ. Chỉ lưu trong phạm vi được phép. Nó cũng chưa xác nhận phiên bản của từng binary được gắn thêm qua volume hoặc init container; phần đó cần bằng chứng bổ sung từ quy trình đóng gói.

## 4. Nhận và phân loại cảnh báo

### 4.1. Chọn nguồn và người tiếp nhận

Dùng [GitHub Security Advisories của Argo CD](https://github.com/argoproj/argo-cd/security/advisories) làm nguồn chính cho cảnh báo do dự án công bố. Theo dõi thêm cảnh báo của các thành phần được triển khai riêng như Kubernetes, Dex, Redis, plugin, Image Updater và nhà cung cấp danh tính.

[Security Policy của Argo CD](https://github.com/argoproj/argo-cd/blob/master/SECURITY.md) mô tả chính sách hỗ trợ và tiếp nhận báo cáo. Tại thời điểm đối chiếu cho bài học, dự án nêu hỗ trợ ba minor gần nhất; chính sách có thể thay đổi nên cần kiểm tra lại khi xử lý. Một số nhánh cũ chỉ có thể nhận bản vá theo khả năng của dự án. Kết quả scanner cần được xác minh về khả năng ảnh hưởng trong ngữ cảnh Argo CD, đặc biệt với dependency đi kèm image.

Tạo công việc xử lý khi có cảnh báo mới hoặc advisory cập nhật. Ghi ngày công bố, ngày cập nhật và thời điểm đội nhận được. Mỗi công việc phải có người nhận, thời điểm đánh giá tiếp theo và đường chuyển sang trực sự cố nếu xuất hiện bằng chứng mới.

### 4.2. Đánh giá khả năng ảnh hưởng

Đừng kết luận chỉ từ mức độ Critical/High. Với từng instance, đi qua các câu hỏi:

1. Thành phần bị nêu trong advisory có tồn tại và đang chạy không?
2. Phiên bản hoặc build có thuộc khoảng ảnh hưởng, gồm cả backport của nhà phân phối nếu có, không?
3. Tính năng và cấu hình cần cho đường khai thác có được bật không?
4. Ai có thể tiếp cận đường đó: người chưa đăng nhập, người có tài khoản, người sửa repo, hay plugin nội bộ?
5. Nếu bị khai thác, tiến trình có thể đọc credential nào và tác động tới những cluster nào?
6. Đã có bằng chứng hoạt động trái phép hay mới chỉ có khả năng bị ảnh hưởng?

Kết quả nên dùng trạng thái rõ ràng: **đang xác minh**, **có ảnh hưởng**, **không ảnh hưởng có bằng chứng**, **đã giảm rủi ro tạm thời**, hoặc **đã khắc phục và kiểm chứng**. “Không thấy log bất thường” thường chỉ đủ để nói chưa phát hiện, nhất là khi log thiếu hoặc thời gian lưu ngắn.

Ví dụ một phiếu đánh giá do đội tự thiết kế:

~~~yaml
trackingId: SEC-DELIVERY-EXAMPLE
advisoryUrl: "URL của advisory chính thức"
instance: delivery-prod-region-a
component: repo-server
observedVersion: "phiên bản đã xác minh"
observedImageDigest: "digest đã thu thập"
applicability: investigating
prerequisites:
  featureEnabled: unknown
  reachableByUntrustedSource: unknown
owner: platform-oncall
nextReviewAt: "thời điểm UTC"
evidenceRefs:
  - "mã bằng chứng kiểm kê"
  - "mã cấu hình đã loại dữ liệu nhạy cảm"
~~~

Đây là hồ sơ công việc, không phải Custom Resource của Argo CD. Không đưa token, khóa riêng, nội dung Secret hoặc đường dẫn có mật khẩu vào phiếu.

Một ví dụ cho thấy cần xem cập nhật advisory là [GHSA-jj8j-82j2-7ph7](https://github.com/argoproj/argo-cd/security/advisories/GHSA-jj8j-82j2-7ph7), công bố ngày 20/11/2026, mô tả trường hợp che dữ liệu Secret bị bỏ qua và được nêu là bản sửa chưa đầy đủ cho một lỗi trước đó. Bài không dùng mã này để suy ra phiên bản của hệ thống bạn. Khi xử lý, đọc trực tiếp phần affected versions, patched versions và điều kiện trong advisory hiện hành; không mặc định rằng đã vá một lần thì mọi biến thể đều được xử lý.

## 5. Từ kết luận ảnh hưởng đến bản vá có thể kiểm chứng

Đề xuất một quy trình vá gồm sáu cổng:

| Cổng | Việc thực hiện | Bằng chứng để đi tiếp |
|---|---|---|
| Xác định đích | Chọn phiên bản có bản sửa cho nhánh phù hợp | Advisory và release tương ứng |
| Xác minh nguồn | Kiểm tra artifact, image, chữ ký hoặc provenance phù hợp | Digest và kết quả kiểm tra nguồn gốc |
| Đánh giá thay đổi | Đọc hướng dẫn nâng cấp, cấu hình, CRD và tương thích plugin | Danh sách thay đổi cần thực hiện |
| Thử ở phạm vi hẹp | Chạy thử trên bản cài thử nghiệm đại diện | Đọc Git, render, so sánh và sync canary đạt |
| Triển khai | Cập nhật qua cơ chế đang sở hữu bản cài | Rollout hoàn tất, cấu hình đúng |
| Xác nhận sau vá | Kiểm tra mọi replica và hành vi liên quan | Không còn thành phần cũ trong phạm vi đã định |

[Hướng dẫn nâng cấp Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/) yêu cầu đọc các thay đổi giữa phiên bản và khuyến nghị áp dụng bộ manifest phù hợp thay vì chỉ đổi image. Với bản cài do Helm hoặc operator quản lý, thực hiện qua nguồn quản lý đó để tránh thay đổi bị ghi đè. Đọc các bước nâng cấp trung gian nếu vượt nhiều minor.

[Tài liệu xác minh artifact](https://argo-cd.readthedocs.io/en/stable/operator-manual/signed-release-assets/) mô tả kiểm tra chữ ký image và provenance. Khi áp dụng, dùng hướng dẫn khớp release, ràng buộc danh tính phát hành dự kiến và xác minh chính digest sẽ triển khai. Một chữ ký hợp lệ cho artifact khác không chứng minh artifact đang chạy là đúng.

Nếu chưa thể vá ngay, lấy workaround từ advisory và đánh giá trên cấu hình cụ thể. Ghi ai chịu trách nhiệm, phạm vi áp dụng, hạn hết hiệu lực và phép kiểm chứng. Ví dụ, giới hạn đầu vào tới thành phần liên quan có thể giảm khả năng tiếp cận; kết luận giảm rủi ro đó phải có bằng chứng rằng mọi đường tương đương đã được xem xét.

Không dùng “tắt xác minh TLS” như cách chữa lỗi kết nối trong lúc vá. Không đánh dấu hoàn tất chỉ vì scanner hết báo nếu phiên bản runtime hoặc điều kiện giảm thiểu chưa được kiểm tra. Nếu phải quay về bản có lỗ hổng vì lỗi tương thích, mở lại công việc rủi ro và duy trì kiểm soát tạm tương ứng.

## 6. Lập bản đồ credential trước khi luân chuyển

Danh mục credential không chứa giá trị bí mật. Nó nên có ID tại issuer, phạm vi quyền, thời hạn, consumer, nơi cấp phát cấu hình, cách nạp lại và người có quyền thu hồi.

| Nhóm | Consumer điển hình | Nơi kiểm soát hiệu lực cần tìm | Điểm cần tách biệt |
|---|---|---|---|
| Git đọc | Argo CD khi lấy nguồn | Git hosting, deploy key, app installation hoặc hệ thống cấp token | Quyền đọc nguồn khác quyền ghi thay đổi |
| Git ghi | CI hoặc Image Updater | Git hosting và danh tính của bot | Có thể ảnh hưởng cấu hình mong muốn |
| Registry đọc | Tiến trình kiểm tra image hoặc kubelet | Registry, cloud IAM, hệ thống cấp token | Credential của updater không tự là imagePullSecret của workload |
| Cluster | Controller hoặc API server theo chức năng | Kubernetes RBAC, issuer token/chứng chỉ hoặc cloud IAM | Xóa đăng ký cluster không tự thu hồi mọi quyền ở cluster đích |
| Argo CD API | Bot hoặc người vận hành | Tài khoản hoặc project role trong Argo CD | Thu hồi đúng token và loại danh tính |
| SSO/Dex | Người dùng và thành phần xác thực | IdP, cấu hình client, phiên hoặc token liên quan | Client secret và phiên người dùng có vòng đời khác nhau |
| Webhook | Nơi gửi và nơi nhận webhook | Cấu hình xác thực ở hai đầu | Đổi một đầu sớm có thể làm mất xác thực sự kiện |
| Khóa ký hoặc giải mã | CI, plugin, secret operator | KMS, kho khóa, hệ thống quản trị khóa | Khóa công khai tin cậy không phải khóa riêng bị lộ |

Argo CD có nhiều kiểu cấu hình truy cập cluster, gồm bearer token, cấu hình IAM và exec provider; xem [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters). Cần chọn cơ chế được phiên bản và image đang triển khai hỗ trợ. Nếu dùng exec provider, chương trình cần thiết phải tồn tại trong image.

[Kubernetes khuyến nghị token ServiceAccount có thời hạn](https://kubernetes.io/docs/concepts/security/service-accounts/) cho các trường hợp phù hợp. Tuy nhiên, chép một token ngắn hạn vào trường `bearerToken` không tự tạo cơ chế xin token mới. Phải chỉ rõ tiến trình nào gia hạn, khi nào nạp lại và cách phát hiện khi việc đó thất bại.

Để đánh giá tác động khi một namespace quản trị bị xâm nhập, xem cả quyền gián tiếp. Người có quyền tạo hoặc thay Pod có thể tiếp cận credential được Pod sử dụng, ngay cả khi không có quyền đọc Secret trực tiếp. Quyền `list` Secret cũng có thể trả nội dung Secret; quyền xem metadata bằng một câu lệnh chọn cột không tạo ra một loại RBAC chỉ được xem metadata. [Hướng dẫn bảo vệ Secret của Kubernetes](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) giải thích các đường truy cập này.

## 7. Luân chuyển định kỳ: chuyển từ A sang B có kiểm chứng

Gọi credential đang dùng là **A**, credential mới là **B**. Quy trình dưới đây giả định issuer hỗ trợ khoảng chuyển tiếp có kiểm soát, chưa có dấu hiệu A bị lộ, và consumer còn đáng tin cậy. Nếu issuer chỉ cho phép một credential hoạt động, cần thiết kế cửa sổ gián đoạn hoặc cơ chế chuyển đổi phù hợp ngay từ đầu.

### Bước 1: Xác định phạm vi và đường phục hồi

Liệt kê mọi consumer của A: instance Argo CD, CI job, updater, ứng dụng thử nghiệm và tác vụ ít chạy. Kiểm tra có nhiều repo dùng chung credential template hay nhiều cluster dùng chung danh tính hay không.

Xác định trước ai có thể cấp B nếu A hết hạn, và làm thế nào cập nhật cấu hình khi Argo CD không còn đọc được repo. Quyền quản trị khẩn cấp phải có cách truy cập độc lập, được kiểm soát và được ghi nhận sử dụng. Không phụ thuộc hoàn toàn vào đúng đường xác thực sắp bị thay đổi.

### Bước 2: Cấp B với phạm vi cần thiết

Cấp tại issuer, chọn thời hạn phù hợp và ghi ID cùng ngày hết hạn vào hồ sơ. Với bot đọc Git, đừng tăng lên quyền ghi chỉ để vượt qua lỗi kiểm thử. Với danh tính ghi Git, giới hạn repo, nhánh và thao tác theo khả năng của nền tảng.

Nếu đồng thời thu hẹp quyền, ghi rõ đây là thay đổi quyền bên cạnh thay đổi credential. Việc đó giúp giải thích lỗi `403` có thể do thiếu quyền dự kiến, thay vì nhầm rằng chuỗi token sai.

### Bước 3: Kiểm tra B qua đường độc lập và được giới hạn

Kiểm tra một thao tác cần thiết bằng B từ môi trường tin cậy. Không đưa B vào tham số dòng lệnh, ghi ra log hoặc gửi vào ticket. Dùng cơ chế cấp phát bí mật được đội quản trị chấp thuận và chỉ xuất kết quả thành công/thất bại cùng ID phép thử.

Ví dụ với Git, phép thử đọc cần chạm đúng repo riêng tư. Với registry, phép thử cần đi tới đúng repository image. Với cluster, kiểm tra danh tính và thao tác được phép theo phạm vi đã thiết kế. Một phép thử trên endpoint công khai không chứng minh B hợp lệ.

### Bước 4: Cập nhật nguồn cấu hình đang sở hữu credential

Nếu Secret do operator đồng bộ từ secret manager, thay giá trị hoặc phiên bản tại nguồn đó rồi kiểm tra operator đã cập nhật đúng đối tượng. Nếu Secret được quản lý bằng cấu hình mã hóa trong Git, dùng đúng quy trình mã hóa và triển khai hiện hành. Sửa riêng đối tượng live có thể bị nguồn quản lý ghi đè trở lại.

Giữ riêng bằng chứng “nguồn đã thay đổi”, “Secret đã thay đổi” và “consumer đã nạp thay đổi”. Ba mốc này có thể khác nhau.

### Bước 5: Nạp lại ở consumer theo cơ chế thật

Không có một thao tác restart chung cho mọi trường hợp. Xác định component đọc Secret trực tiếp, nhận qua biến môi trường, đọc file, hay dùng cache của ứng dụng.

Với Secret được đưa vào biến môi trường, Kubernetes không cập nhật biến của container đang chạy khi Secret đổi; container cần được khởi động lại theo quy trình rollout phù hợp. File Secret thay đổi cũng chưa chứng minh ứng dụng đã đọc lại giá trị. Xem [cách phân phối credential cho Pod](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

Với token được cache hoặc có cơ chế cấp lại, kiểm tra thời gian cache và yêu cầu nạp mới theo tài liệu đúng phiên bản. Không nhầm việc đọc lại một token đã hết hạn với việc xin token mới. Một giá trị TTL trong cấu hình không tự tạo chức năng gia hạn ở issuer.

### Bước 6: Chứng minh có yêu cầu mới dùng B

Tạo phép thử có thể phân biệt kết quả mới với dữ liệu đã cache, đồng thời giới hạn tác động. Ví dụ:

| Consumer | Phép thử đề xuất | Bằng chứng cần tìm |
|---|---|---|
| Argo CD đọc Git | Đọc một commit canary mới, không chứa dữ liệu nhạy cảm | Kết quả đọc/render mới và audit tại Git nếu có |
| Bot ghi Git | Tạo thay đổi vô hại trong nhánh thử đã định | Danh tính đúng, quyền đúng, không ghi được ngoài phạm vi |
| Registry client | Yêu cầu mới tới repository canary riêng tư | Phản hồi phù hợp và log xác thực đã loại dữ liệu bí mật |
| Argo CD quản lý cluster | Thao tác canary được phép trong namespace thử | Audit ở API đích và kết quả canary |
| Bot dùng Argo CD API | Yêu cầu mới đọc hoặc thao tác được cho phép | Token ID hoặc danh tính tương ứng, kết quả theo RBAC |

Repo đã clone trước đó, image đã có trên node, kết nối giữ sống hoặc trang UI đang hiển thị dữ liệu cũ đều có thể tạo cảm giác thành công. Nếu provider không ghi ID credential trong audit, thiết kế phép thử và thời điểm chuyển đổi sao cho có cơ sở kết luận; ghi rõ giới hạn của bằng chứng nếu vẫn chưa phân biệt được.

Refresh Application có thể làm controller nhận ra thay đổi nguồn; với auto-sync đang bật, điều này có thể dẫn tới triển khai. Vì vậy, phép thử Git canary cần nguồn và chính sách đồng bộ đã được kiểm soát.

### Bước 7: Thu hồi A tại issuer

Sau khi các consumer trong phạm vi đã dùng B, thu hồi A tại hệ thống quản lý hiệu lực. Xóa bản sao A trong Kubernetes chỉ làm mất một nơi lưu trữ. Bản sao đã lọt ra ngoài vẫn có thể được dùng nếu issuer còn chấp nhận.

Với token có thời hạn hoặc phiên đã được cấp, xác định cả vòng đời access token, refresh token và phiên liên quan. Việc thu hồi một cơ chế cấp mới không luôn làm mất hiệu lực ngay những token đã được cấp trước đó; cần biết hành vi của issuer và bên xác minh.

### Bước 8: Kiểm tra âm và kết thúc

Từ môi trường kiểm thử được phép, xác nhận A không còn có thể truy cập tài nguyên đã định. Không in A khi kiểm tra. Ưu tiên thêm bằng chứng trạng thái revoked/deleted tại issuer.

Phân biệt các kết quả:

- Bị chặn mạng: chứng minh đường mạng bị chặn, chưa chứng minh issuer đã thu hồi A.
- `403`: có thể đã xác thực nhưng không đủ quyền; không tự chứng minh token mất hiệu lực.
- `401` hoặc phản hồi từ chối phù hợp: cần diễn giải theo giao thức và issuer đang dùng.
- Một phép thử thành công từ kết nối cũ: phải xem lại cache, phiên hoặc token con còn hiệu lực.

Nếu chưa có quyền thu hồi A hoặc một consumer chưa chuyển xong, hồ sơ vẫn đang mở. Ghi người phụ trách và rủi ro còn lại, không đóng bằng ghi chú “đã cập nhật Secret”.

## 8. Áp dụng cho các loại credential trong Argo CD

### 8.1. Credential Git và bot ghi

Đánh giá cả credential riêng của repo lẫn template dùng chung. Nếu thay template nhưng repo đang dùng credential riêng, phép thử có thể vẫn đi qua credential cũ. Ghi chính xác repo nào được kiểm chứng và nguồn cấp credential nào có hiệu lực.

Tách đường đọc nguồn của Argo CD với đường ghi Git của CI hoặc updater. Khi luân chuyển bot ghi, kiểm tra tác vụ định kỳ ít chạy và khả năng tạo token con nếu bot sử dụng Git App. Quyền của installation và credential dùng để cấp token đều cần người quản lý rõ ràng.

### 8.2. Token truy cập Argo CD API

Phân loại local account API token, project role token và phiên SSO trước khi thu hồi. Chúng không có cùng nơi quản lý.

Ví dụ, CLI có thao tác xóa token của local account bằng **ID token**, không phải chuỗi bí mật:

~~~bash
# Ví dụ minh họa: thực hiện với phiên quản trị tin cậy,
# account và ID đã được đối chiếu trong hồ sơ thay đổi.
argocd account delete-token --account delivery-bot token-id-A
~~~

Thao tác này thay đổi hiệu lực token, không phải lệnh quan sát. Chỉ dùng sau khi xác nhận đúng instance, account và ID cần xử lý. Xem [tham chiếu argocd account delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/).

Project role token được quản lý theo project role; tài liệu [Security của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#authentication) mô tả thu hồi qua tham chiếu JWT tương ứng. Token SSO lại chịu cơ chế của IdP. Không dùng việc đổi một mật khẩu local để kết luận mọi API token và phiên SSO đã mất hiệu lực.

### 8.3. Credential cluster

Phân biệt hai phía: cấu hình kết nối Argo CD giữ và danh tính được cluster đích tin cậy. Thu hồi hoặc thu hẹp quyền phải xét ở phía đích, chẳng hạn RBAC hay IAM, theo cơ chế thực tế.

Không áp dụng hàng loạt một lệnh xóa ServiceAccount hoặc ClusterRole chung cho nhiều cluster. Danh tính có thể phục vụ nhiều ứng dụng; thao tác đó có thể làm mất toàn bộ khả năng đối soát. Đối chiếu binding, phạm vi tài nguyên và consumer trước khi chọn hành động.

### 8.4. Chứng chỉ, webhook và khóa mật mã

Luân chuyển chứng chỉ cần kiểm tra chuỗi tin cậy, tên endpoint, thời hạn và phía đang xác minh. Thêm CA mới vào trust store không tự thay chứng chỉ đang phục vụ; thay chứng chỉ cũng chưa bảo đảm mọi client đã tin CA mới.

Với webhook, phối hợp hai đầu và kiểm tra sự kiện mới được xác thực. Với khóa ký hoặc giải mã, xác định tài sản nào được ký/mã hóa bằng khóa cũ, ai còn giữ bản sao và dữ liệu lịch sử nào cần xử lý. Đổi khóa mã hóa không tự đổi mật khẩu ứng dụng đã từng bị lộ. Trường hợp nghi khóa riêng bị lấy cắp cần xử lý theo đường sự cố, không kéo dài khoảng tin cậy khóa cũ như một vòng đổi định kỳ thông thường.

## 9. Khi nghi xâm nhập: thay đổi thứ tự ưu tiên

Luân chuyển định kỳ ưu tiên chuyển tiếp có kiểm soát. Khi có bằng chứng token đang bị sử dụng trái phép, trì hoãn thu hồi để chờ mọi phép thử B hoàn tất có thể kéo dài thiệt hại. Người điều phối cần chọn hành động giới hạn tác động phù hợp, kể cả chấp nhận tạm dừng phân phối.

Quy trình đề xuất:

1. **Mở sự cố và xác định phạm vi ban đầu.** Ghi điều đã biết, giả thuyết, mức độ tin cậy, chủ sở hữu và các hệ thống cần phối hợp.
2. **Bảo toàn bằng chứng tối thiểu đồng thời với giới hạn tác động.** Thu ID credential, thời điểm, commit/digest, request ID và sự kiện quan trọng từ nguồn tin cậy. Không chờ thu thập hoàn hảo mới thu hồi một token đang bị lạm dụng.
3. **Chặn đường sử dụng trái phép.** Thu hồi ở issuer, hạn chế quyền hoặc đường kết nối liên quan; mỗi hành động có phạm vi và tác động dự kiến.
4. **Xác định và loại bỏ nguyên nhân.** Vá lỗi, sửa quy trình CI, thay image hoặc môi trường đã bị chiếm quyền, loại bỏ cấu hình duy trì truy cập.
5. **Cấp lại quyền cho thành phần đáng tin cậy.** Không đưa credential mới vào một Pod, runner hoặc plugin vẫn có thể bị kẻ tấn công kiểm soát.
6. **Phục hồi từng phần và theo dõi.** Chỉ mở lại khi nguồn cấu hình, danh tính và phép thử phục hồi đã đạt điều kiện định trước.

Nếu chính control plane Argo CD bị nghi xâm nhập, dữ liệu từ UI hoặc log của nó có thể không đủ đáng tin. Đối chiếu Git hosting audit, Kubernetes audit và dữ liệu nhà cung cấp từ đường quản trị độc lập. Kiểm tra các credential mà thành phần bị xâm nhập có khả năng đọc, không chỉ credential đã nhìn thấy trong cảnh báo.

Khi một bí mật đã bị đưa lên Git, [GitHub hướng dẫn ưu tiên thu hồi hoặc luân chuyển](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository) trước khi cân nhắc làm sạch lịch sử. Xóa commit khỏi đầu nhánh không làm các bản sao token mất hiệu lực. Việc sửa lịch sử còn có tác động tới clone và mã commit, nên cần được điều phối riêng.

## 10. Giới hạn tác động đúng lớp điều khiển

Hệ thống GitOps thường có nhiều nguồn ghi. Mỗi lớp cần một quyết định riêng:

| Lớp | Câu hỏi khi cô lập | Điều không được suy ra |
|---|---|---|
| Git và artifact | Ai còn có thể ghi repo hoặc xuất bản image? | Tắt sync không thu hồi quyền ghi Git |
| CI và Image Updater | Job hoặc bot nào có thể tạo thêm thay đổi? | Dừng một job không dừng mọi writer |
| ApplicationSet | Controller có thể tạo lại hoặc sửa Application nào? | Sửa Application con chắc chắn sẽ được giữ nguyên |
| Auto-sync | Controller còn được tự áp dụng thay đổi nào? | Tắt auto-sync sẽ hủy operation đang chạy |
| Operation hiện tại | Đang có apply, prune hoặc hook nào? | Dừng operation sẽ đảo ngược mọi tác dụng đã xảy ra |
| Kubernetes và cloud API | Danh tính nào còn ghi trực tiếp được? | AppProject ngăn được người có quyền API trực tiếp |

[Tài liệu automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) chỉ ra Application do ApplicationSet quản lý cần được xử lý qua cơ chế quản lý tương ứng khi thay đổi auto-sync. Trong sự cố, phải kiểm tra cả trạng thái hiệu lực sau thay đổi và việc controller có ghi trở lại hay không.

Chọn phạm vi hẹp nhất đủ ngăn đường gây hại đã xác định, nhưng đừng bỏ sót quyền tương đương. Ví dụ, chặn ingress công khai chưa đủ nếu credential bị lấy có thể gọi API qua mạng nội bộ. Ngược lại, một policy chặn toàn bộ egress của controller có thể làm mất khả năng đối soát nhiều cluster; cần ghi tác động và cách khôi phục.

Đừng xóa Application hoặc ApplicationSet để “tạm dừng” khi chưa phân tích vòng đời xóa và finalizer. Hành động xóa có thể kéo theo tài nguyên mà đội đang cố bảo vệ.

## 11. Thu thập bằng chứng mà không tạo thêm điểm lộ

Một bộ bằng chứng hữu ích cần nối được **ai, dùng danh tính nào, làm gì, vào lúc nào, trên tài nguyên nào, và kết quả ra sao**. Ghi thời gian theo UTC hoặc giữ múi giờ rõ ràng; đừng ghép log có đồng hồ lệch mà không đánh dấu sai số.

Nguồn đề xuất cho đội:

| Nguồn | Dữ kiện cần giữ | Giới hạn |
|---|---|---|
| Git hosting | Actor, token/app ID nếu có, commit, thay đổi quyền, hoạt động push | Tác giả commit không luôn là danh tính thực hiện push |
| Argo CD | Application, project, operation, revision, thay đổi cấu hình | Có thể thiếu dữ liệu hoặc bị ảnh hưởng nếu control plane bị chiếm |
| Kubernetes audit | User, verb, resource, namespace, request UID, response code | Chỉ có những sự kiện được policy/backend ghi lại |
| Registry | Repository, digest, thao tác push/pull, principal | Image đã cache có thể không sinh lần pull mới |
| IdP hoặc cloud IAM | Phiên, cấp token, thay quyền, thu hồi, principal | Hành vi hiệu lực token phụ thuộc dịch vụ |
| CI và runner | Workflow, lần chạy, actor, artifact ID, thay đổi môi trường | Log hoặc artifact có thể chứa bí mật bị lộ |

Dùng mã tham chiếu tới nơi lưu bằng chứng có kiểm soát. Không sao chép nguyên credential vào ticket để “lưu dấu”. Nếu bằng chứng gốc chứa bí mật, lưu bản gốc theo cơ chế bảo vệ của đội và dùng bản đã loại dữ liệu nhạy cảm cho trao đổi thông thường. Ghi người thu thập, nguồn, thời điểm và cách kiểm tra tính toàn vẹn.

Với Kubernetes audit, mức `Metadata` lưu thông tin yêu cầu nhưng không lưu body request/response; rule được chọn theo thứ tự khớp đầu tiên. Đoạn sau minh họa phần rule dành cho Secret và phải đặt trước rule rộng có mức chi tiết hơn:

~~~yaml
# Một phần của audit policy do quản trị control plane quản lý.
# Đây không phải manifest workload để kubectl apply.
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets"]
  # Ghép các rule khác của hệ thống sau khi đánh giá dữ liệu cần ghi.
~~~

Cần cấu hình policy và backend phù hợp với cách vận hành cluster; đoạn YAML trong tài liệu không tự bật audit. Nó cũng không khôi phục log đã không được ghi trong quá khứ. Xem [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

Không giả định mọi log đều đã che dữ liệu an toàn. Proxy, script CI, plugin và log hỗ trợ có thể có chính sách khác. Tránh bật debug toàn hệ thống rồi xuất toàn bộ log vào kênh chat. Tìm theo khoảng thời gian, component và request ID, kiểm tra phần trích trước khi chia sẻ.

## 12. Phục hồi từ trạng thái đáng tin cậy

Đề xuất ba điều kiện bắt buộc trước khi mở lại tự động hóa:

**Nguồn cấu hình đã được xác minh.** Repo, nhánh, quyền ghi, cấu hình Application/ApplicationSet và artifact được triển khai đều đã được kiểm tra. Một commit “trông giống bản cũ” chưa đủ nếu các dependency hoặc tag image bên ngoài vẫn có thể thay đổi. Xem cả các thay đổi cấu hình quyền, webhook, bot và nguồn sinh Application.

**Môi trường thực thi đã được làm sạch hoặc dựng lại theo đánh giá sự cố.** Thành phần bị chiếm quyền không tiếp tục giữ credential mới. Chỉ restart cùng image và volume chưa đủ để kết luận đã loại bỏ cơ chế duy trì truy cập. Nếu thay image, xác nhận artifact và cấu hình khởi chạy đáng tin cậy trước khi cấp quyền lại.

**Quyền truy cập đã được kiểm chứng.** Credential mới thực hiện được thao tác cần thiết, credential cũ đã được xử lý ở issuer, và quyền ngoài phạm vi bị từ chối. Nếu còn cửa sổ token hoặc phiên cũ chưa hết hiệu lực, ghi rõ kiểm soát đang giới hạn cửa sổ đó.

Sau đó, phục hồi theo thứ tự đã thiết kế:

1. Chọn Application canary ít phụ thuộc và có phép thử nghiệp vụ rõ ràng.
2. Đọc mới nguồn Git, render và xem thay đổi tại nơi có kiểm soát dữ liệu nhạy cảm.
3. Xác định revision sẽ áp dụng, thao tác prune/hook có thể chạy và operation còn dang dở.
4. Thực hiện thay đổi canary bằng đường quản trị tin cậy.
5. Kiểm tra kết quả trên Kubernetes và hành vi ứng dụng.
6. Mở lại theo nhóm, theo dõi lỗi xác thực, hoạt động ghi và thay đổi ngoài dự kiến.
7. Gỡ kiểm soát tạm theo từng mục, ghi người chịu trách nhiệm và kết quả.

Ví dụ quan sát trạng thái bằng Bash:

~~~bash
kubectl --context delivery-admin -n argocd get applications.argoproj.io catalog-canary \
  -o 'custom-columns=APP:.metadata.name,SYNC:.status.sync.status,HEALTH:.status.health.status,REVISION:.status.sync.revision,REVISIONS:.status.sync.revisions,OP_PHASE:.status.operationState.phase'
~~~

`OP_PHASE` là trạng thái operation được báo cáo, có thể thuộc lần chạy trước; cần đối chiếu thời điểm và revision của operation đang đánh giá. `Synced` và `Healthy` hỗ trợ đánh giá phục hồi nhưng chưa chứng minh ứng dụng không bị can thiệp hoặc nghiệp vụ đã hoạt động đúng. Đội ứng dụng cần xác nhận thêm qua phép thử của mình.

Nếu Git vẫn chứa cấu hình gây hại, mở auto-sync có thể áp dụng lại cấu hình đó. Phải sửa trạng thái mong muốn và các nguồn ghi trước khi mở lại. Với rollback, xem cả ảnh hưởng migration, hook và dữ liệu; đưa manifest cũ trở lại không tự hoàn tác các tác dụng ngoài Kubernetes.

Bản sao lưu cũng là tài sản nhạy cảm. [Argo CD Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/) mô tả export/import dữ liệu của bản cài. Khi dùng trong sự cố, bảo vệ bản sao lưu và kiểm tra lại cấu hình, quyền, credential sau restore. Snapshot cũ có thể chứa credential đã thu hồi hoặc cấu hình không còn được tin cậy; cần cấp phát lại từ nguồn đáng tin thay vì coi restore thành công là kết thúc xử lý.

## 13. Tình huống mẫu: token ghi Git bị lộ trong artifact CI

Đội vận hành có các thành phần sau:

- Argo CD đọc repo `delivery-config` bằng credential chỉ đọc.
- Một bot CI có token ghi nhánh cấu hình ứng dụng.
- Application `catalog-prod` theo dõi nhánh đó và có auto-sync.
- Artifact của một workflow vô tình chứa token của bot ghi.

Đây là tình huống giả lập. Các nhãn commit `C17`, `C18` chỉ để giải thích dòng thời gian, không phải SHA dùng để chạy lệnh.

| Mốc minh họa | Dữ kiện | Quyết định của đội |
|---|---|---|
| 09:00 UTC | Cảnh báo chỉ ra artifact chứa token | Mở sự cố; ghi artifact ID và credential ID, không sao chép token |
| 09:03 UTC | Audit Git có push không phù hợp từ bot, tạo `C18` | Coi token có khả năng đã bị sử dụng; thu hồi tại Git hosting |
| 09:05 UTC | `C18` sửa image của ứng dụng | Giới hạn nguồn ghi và sync của phạm vi liên quan; kiểm tra operation thực tế |
| 09:08 UTC | Một phần workload có thể đã nhận image mới | Chuyển đánh giá xuống cluster/runtime, không chỉ sửa Git |
| 09:12 UTC | Đã xác định nguồn token bị đưa vào artifact | Sửa workflow và kiểm tra runner trước khi cấp token mới |
| Giai đoạn phục hồi | Commit và artifact được đối chiếu lại | Áp dụng cấu hình tin cậy qua canary, xác nhận runtime rồi mở theo nhóm |

Các mốc trên minh họa thứ tự thông tin xuất hiện, không phải SLA áp dụng cho mọi sự cố. Thu hồi và giới hạn tác động có thể cần diễn ra đồng thời, sớm hơn các bước điều tra chi tiết.

Những điều phải kiểm chứng trong tình huống này:

- Token bị lộ là token ghi của bot; đổi credential chỉ đọc của Argo CD không giải quyết quyền ghi đã bị lộ.
- Thu hồi token ngăn truy cập tiếp theo theo cơ chế của issuer, nhưng không tự xóa commit `C18` hoặc thay workload đã triển khai.
- Gỡ artifact khỏi nơi người dùng tải xuống không chứng minh chưa ai giữ bản sao.
- Nếu image bị thay đã chạy, cần đánh giá quyền runtime của nó và credential ứng dụng có thể tiếp cận.
- Cấp token B vào runner vẫn còn bị kiểm soát có thể làm lộ B ngay.
- Mở auto-sync khi nhánh vẫn trỏ đến `C18` có thể tái áp dụng thay đổi gây hại.

Một báo cáo phục hồi mẫu có thể ghi: “Token A đã bị thu hồi tại Git hosting; bot chuyển sang B trong môi trường đã được kiểm tra; nhánh cấu hình đã được sửa; canary và nhóm workload trong phạm vi đã dùng artifact được xác minh; chưa phát hiện hoạt động ghi ngoài dự kiến trong khoảng theo dõi đã định.” Nếu log thiếu, phải nêu phạm vi thiếu thay vì khẳng định tuyệt đối không có truy cập trái phép.

## 14. Diễn tập mà không gây sự cố thật

### Bài tập A: Bàn giấy về advisory

Chọn một advisory chính thức và một bản kiểm kê giả lập gồm ba instance: một instance thuộc affected range, một instance không bật tính năng cần thiết, một instance thiếu bằng chứng phiên bản.

Lập phiếu cho từng instance, ghi kết luận và bằng chứng còn thiếu. Đề xuất bản vá hoặc workaround, người nhận, thời điểm đánh giá lại và cách chứng minh sau triển khai. Không chạy payload khai thác trên hệ thống đang phục vụ.

Kết quả tốt phải phân biệt “không ảnh hưởng đã xác minh” với “chưa biết”. Nếu dựa vào tính năng đã tắt, cần chỉ ra nơi kiểm tra cấu hình hiệu lực và đường có thể bật lại.

### Bài tập B: Luân chuyển hai credential thử nghiệm

Dùng repo riêng tư thử nghiệm, không có dữ liệu thật; một Application canary tách khỏi production; và hai credential A/B có quyền tối thiểu. Không tái sử dụng token của môi trường thật.

Thực hiện:

1. Ghi danh mục consumer và xác nhận A đang dùng cho đúng repo thử.
2. Cấp B, kiểm tra đọc repo qua đường tin cậy.
3. Cập nhật qua nguồn sở hữu cấu hình; kiểm tra quá trình cấp phát tới consumer.
4. Thêm thay đổi canary vô hại để có phép đọc mới.
5. Xác minh consumer đọc được thay đổi bằng B theo thiết kế bằng chứng.
6. Thu hồi A tại issuer; kiểm tra A bị từ chối.
7. Ghi các kết quả chỉ bằng ID và trạng thái, không đưa giá trị bí mật vào báo cáo.

Dừng bài thực hành nếu phát hiện đã dùng nhầm context hoặc có liên kết tới nguồn production. Việc dọn tài nguyên thử nghiệm phải theo phạm vi đã tạo và vòng đời xóa đã hiểu rõ.

### Bài tập C: Đổi từ luân chuyển sang ứng phó

Trong bài bàn giấy, người hướng dẫn bổ sung dữ kiện: “Có push không được phép bằng A trước khi B được kiểm tra xong.”

Người học phải đổi kế hoạch: xem xét thu hồi A ngay và chấp nhận tạm dừng thay đổi, bảo toàn bằng chứng tối thiểu, đánh giá commit/workload đã bị ảnh hưởng, kiểm tra nơi cấp phát B còn đáng tin cậy. Không tiếp tục giữ A hoạt động chỉ để hoàn thành tuần tự bài tập B.

Bản nộp đạt yêu cầu khi giải thích được đánh đổi giữa tính sẵn sàng và việc duy trì đường truy cập trái phép, cùng điều kiện cụ thể để phục hồi.

## 15. Đo lường công việc và đóng sự cố

Có thể bắt đầu bằng những chỉ số có người chịu trách nhiệm xử lý:

| Chỉ số | Câu hỏi vận hành |
|---|---|
| Thời gian từ khi nhận advisory tới khi phân loại | Đội có biết instance nào cần xử lý không? |
| Số instance còn bị ảnh hưởng và mức độ tiếp cận | Phần tồn đọng nào cần ưu tiên? |
| Số workaround quá hạn | Kiểm soát tạm nào đang bị quên? |
| Credential không có owner hoặc ngày hết hạn rõ ràng | Ai sẽ xử lý khi cần thu hồi? |
| Luân chuyển còn thiếu bằng chứng dùng B hoặc thu hồi A | Công việc nào mới hoàn thành một phần? |
| Thời gian từ xác nhận lộ tới khi giới hạn quyền liên quan | Đội có thể hành động ở issuer nhanh đến đâu? |
| Diễn tập có đầy đủ phép thử phục hồi | Quy trình có chạy được khi mất đường truy cập chính không? |

Theo dõi lỗi xác thực theo ngữ cảnh. Một `401` khi bắt tay registry chưa đủ để kết luận token bị đánh cắp; một `403` sau thu hẹp RBAC có thể là hành vi đúng; `429` thường cần xem giới hạn yêu cầu. Cảnh báo nên gắn với nguồn dữ liệu và hướng điều tra, tránh biến mọi lỗi kết nối thành một sự cố bảo mật.

Trước khi đóng, người điều phối nên xác nhận:

- Advisory đã có kết luận cho mọi instance trong phạm vi; phần chưa giải quyết có owner và hạn xử lý.
- Credential bị ảnh hưởng đã được phân loại, thu hồi hoặc có kiểm soát cửa sổ hiệu lực còn lại.
- Nguyên nhân gây lộ hoặc đường xâm nhập đã được xử lý theo bằng chứng hiện có.
- Git, cấu hình controller, quyền và artifact phục hồi đã được xác minh.
- Phép thử mới và kiểm tra phạm vi quyền đạt; ứng dụng đạt điều kiện phục hồi.
- Những khoảng trống log hoặc phạm vi chưa đủ bằng chứng được nêu rõ.
- Kiểm soát tạm được gỡ có chủ đích hoặc có người quản lý tiếp.
- Hành động cải tiến có người nhận và thời điểm hoàn thành.

Ghi bài học bằng các điều kiện cụ thể. Ví dụ: “Workflow xuất toàn bộ biến môi trường vào artifact; thay bằng danh sách trường cho phép và kiểm tra artifact trước phát hành” rõ hơn “cần tăng cường bảo mật”. Không quy toàn bộ nguyên nhân cho người bấm nút cuối cùng nếu thiết kế quyền và quy trình đã cho phép lỗi lan rộng.

## 16. Câu hỏi tự kiểm tra

**1. Secret trong namespace Argo CD đã đổi, nhưng Git vẫn báo truy cập thành công sau khi A bị thu hồi. Có thể kết luận B đã được dùng chưa?**

Chưa. Cần xác định đúng nguồn credential hiệu lực, dữ liệu cache hoặc phiên đang dùng và một yêu cầu mới tới nguồn riêng tư. Đối chiếu audit ở Git nếu có. Thành công đọc dữ liệu cũ từ cache không đủ bằng chứng.

**2. Image mới đã có bản vá và canary hoạt động. Vì sao vẫn phải kiểm tra các replica còn lại?**

Rollout có thể chưa hoàn tất hoặc sidecar/plugin vẫn giữ thành phần bị ảnh hưởng. Kết luận khắc phục phải khớp toàn bộ phạm vi công việc, gồm cấu hình cần thiết của bản sửa.

**3. Token ghi Git bị lộ, nhưng Argo CD chỉ có credential Git chỉ đọc. Workload có thể bị ảnh hưởng không?**

Có. Bên có quyền ghi repo được theo dõi có thể sửa trạng thái mong muốn. Khả năng lan tới cluster phụ thuộc nguồn được theo dõi, chính sách đồng bộ và các lớp kiểm soát khác; cần kiểm tra thay đổi đã thực sự được áp dụng.

**4. Tắt auto-sync đã đủ để cô lập một bản cài bị nghi xâm nhập chưa?**

Chưa. Cần xem writer trong Git, CI/updater, ApplicationSet, operation đang chạy và quyền ghi API trực tiếp. Mỗi đường có khả năng tạo tác động cần quyết định và bằng chứng riêng.

**5. Khi phát hiện A đang bị sử dụng trái phép, có luôn phải đợi B sẵn sàng rồi mới thu hồi A không?**

Không. Người điều phối có thể cần thu hồi ngay và chấp nhận gián đoạn để giới hạn thiệt hại. Không cấp B vào môi trường chưa đáng tin; phục hồi bằng đường quản trị độc lập sau khi đã xử lý nguyên nhân.

**6. Restore cấu hình Argo CD từ snapshot trước sự cố có khôi phục được toàn bộ độ tin cậy không?**

Không tự động. Cần kiểm tra snapshot, quyền, credential, cấu hình nguồn và môi trường thực thi. Credential cũ có thể đã bị thu hồi hoặc bị lộ; một trạng thái ứng dụng được khôi phục trong dữ liệu cũng không thay phép thử runtime mới.
