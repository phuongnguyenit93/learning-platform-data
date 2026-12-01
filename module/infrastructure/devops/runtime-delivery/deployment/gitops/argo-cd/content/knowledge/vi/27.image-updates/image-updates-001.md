# Vai trò và phạm vi riêng của Argo CD Image Updater

Argo CD Image Updater bổ sung một công việc cụ thể vào luồng phân phối: tìm image phù hợp với chính sách đã khai báo và ghi lại lựa chọn đó để Argo CD có thể sử dụng. Nó hữu ích khi registry liên tục có phiên bản mới nhưng cấu hình triển khai vẫn cần một cơ chế cập nhật image có kiểm soát.

Để hiểu đúng công cụ, hãy tách ba câu hỏi:

1. Image nào nên trở thành ứng viên triển khai tiếp theo?
2. Desired state phải được cập nhật ở đâu để biểu diễn lựa chọn đó?
3. Ai đưa desired state vào cluster và xác nhận ứng dụng chạy được?

Image Updater chủ yếu xử lý hai câu hỏi đầu. Argo CD thực hiện đối soát và đồng bộ theo cấu hình Application; Kubernetes và các bước quan sát vận hành tiếp tục xử lý câu hỏi cuối.

## 1. Khoảng trống giữa “đã build image” và “đã đổi desired state”

Giả sử một Deployment đang dùng:

~~~yaml
containers:
  - name: catalog
    image: registry.example.com/team/catalog:1.4.1
~~~

CI build và đẩy thêm `1.4.2` lên registry. Trong Git, cấu hình vẫn là `1.4.1`.

Nếu không có một thành phần cập nhật desired state, Argo CD có thể tiếp tục xác nhận ứng dụng Synced với cấu hình cũ. Registry có tag mới không tự thay đổi dòng image trong repository.

Có nhiều cách nối khoảng trống này:

- Người vận hành sửa image trong Git.
- CI tạo commit hoặc pull request cập nhật image vừa build.
- Một công cụ tự động kiểm tra registry và cập nhật cấu hình theo chính sách.
- Một quy trình promotion lấy artifact đã được duyệt để đưa sang môi trường tiếp theo.

Argo CD Image Updater thuộc nhóm thứ ba. Nó không phải thành phần bắt buộc để dùng Argo CD. Nếu CI đã cập nhật image đúng cách, bạn có thể không cần thêm một bộ tự động cùng ghi lên trường đó.

[Tài liệu CI của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/) mô tả việc cập nhật cấu hình trong Git sau khi build image. Image Updater là một lựa chọn để tự động hóa việc chọn và ghi thay đổi image; quyết định dùng nó cần phù hợp với cách tổ chức quản lý artifact và review.

## 2. Những thành phần nào đang tham gia?

~~~mermaid
flowchart LR
    A[CI build và kiểm tra] --> B[Container registry]
    B --> C[Image Updater đọc ứng viên]
    D[Chính sách cập nhật] --> C
    C --> E{Cách ghi lại lựa chọn}
    E --> F[Git write-back]
    E --> G[Tham số Application]
    F --> H[Argo CD render và compare]
    G --> H
    H --> I[Sync theo chính sách]
    I --> J[Kubernetes chạy workload]
    J --> K[Health và kiểm tra runtime]
~~~

Bảng phân công trách nhiệm:

| Thành phần | Trách nhiệm chính trong ví dụ | Bằng chứng điển hình |
|---|---|---|
| CI | Build, test, tạo và publish artifact | Build record, digest, kết quả kiểm tra |
| Registry | Lưu image, tag, manifest và metadata | Image reference, tag, digest |
| Image Updater | Chọn ứng viên theo cấu hình và write-back | Trạng thái controller, commit hoặc thay đổi tham số |
| Git và quy trình review | Lưu desired state và quyết định chấp nhận thay đổi | Commit, PR, approval, branch policy |
| Argo CD | Render, so sánh, đồng bộ tài nguyên | Revision, diff, operation, health |
| Kubernetes | Tạo Pod, kéo image, vận hành controller | Deployment, ReplicaSet, Pod, event |
| Quan sát ứng dụng | Xác nhận dịch vụ hoạt động đúng | Request thành công, metric, SLO |

Tên “Image Updater” dễ tạo cảm giác nó trực tiếp thay image của mọi Pod trong cluster. Mô hình chính cần nhớ là nó cập nhật đầu vào của quá trình triển khai do Argo CD quản lý. Nó không thay thế Deployment controller hoặc kubelet.

## 3. Phạm vi phiên bản: v1.x khác nhiều hướng dẫn v0.x

Dự án có sự thay đổi lớn ở phiên bản 1.0: dòng hiện đại dùng custom resource `ImageUpdater`, còn nhiều bài hướng dẫn cũ cấu hình chủ yếu bằng annotations trên Application.

[Tổng quan chính thức](https://argocd-image-updater.readthedocs.io/en/stable/) phân biệt tài liệu v1.x dùng CRD với tài liệu legacy v0.x. Vì vậy, trước khi sao chép ví dụ, cần biết:

- Phiên bản controller Image Updater.
- Phiên bản CRD được cài.
- Phiên bản Argo CD tương thích.
- Tài liệu cấu hình dành cho đúng dòng phiên bản.
- Cơ chế quản lý cấu hình hiện tại của tổ chức.

Tên có chữ “Argo CD” không có nghĩa controller Image Updater và Argo CD có cùng version hoặc cùng vòng phát hành.

### 3.1. Ví dụ nhận diện mô hình CRD

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-dev-updater
  namespace: argocd
spec:
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
~~~

Đây là ví dụ cấu trúc để đọc hiểu, chưa đủ thông tin để triển khai an toàn. Các phần chọn strategy, write-back, mapping và credential sẽ quyết định hành vi thực.

Trong mô hình hiện hành, namespace của CR là namespace tìm Application, không phải namespace chạy Pod của ứng dụng. Không thêm `spec.namespace` từ một ví dụ khác: tài liệu hiện hành đã loại bỏ field đó. Việc kiểm tra schema cài trong cluster giúp tránh nhầm lẫn giữa các bản API.

### 3.2. Kiểm tra khả năng của hệ thống đang dùng

Các lệnh đọc tham khảo:

~~~bash
argocd-image-updater version

kubectl get crd imageupdaters.argocd-image-updater.argoproj.io

kubectl explain imageupdater.spec --recursive
~~~

Lệnh đầu đọc phiên bản binary đang gọi, chưa chắc là binary trong controller Pod. Đối chiếu image của workload controller và release được triển khai khi cần xác định bản thực chạy.

Nếu cluster không có CRD, không kết luận rằng controller v0.x bị lỗi. Có thể hệ thống đang dùng một mô hình cấu hình cũ. Khi nâng cấp, làm theo [hướng dẫn migration của dự án](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/) thay vì trộn annotations, field CRD và mặc định của nhiều phiên bản.

## 4. Image Updater thực sự làm gì trong một vòng kiểm tra?

Có thể diễn giải một vòng theo các bước:

1. Đọc cấu hình chọn Application và image.
2. Xác định ứng dụng nào thuộc phạm vi quản lý.
3. Xác định image hiện tại và đầu vào có thể cập nhật.
4. Truy cập registry để tìm ứng viên.
5. Áp dụng strategy, ràng buộc version, tag và platform.
6. Ghi thay đổi bằng write-back method đã chọn.
7. Ghi nhận kết quả hoặc lỗi để tiếp tục đối soát.

[Tài liệu Updating images](https://argocd-image-updater.readthedocs.io/en/stable/basics/update/) mô tả vòng điều khiển dựa trên `ImageUpdater` CR và việc truy vấn registry. Nó cũng cho thấy một image không chỉ được nhận diện bởi tên ngắn: registry và đường dẫn repository là phần quan trọng của danh tính.

Trong vận hành, cần xem đây là nhiều điều kiện có thể thất bại độc lập. Ví dụ:

~~~text
Tìm thấy tag mới
  ≠ tag được chính sách cho phép
  ≠ ghi Git thành công
  ≠ Argo CD đã đọc commit mới
  ≠ sync thành công
  ≠ Pod chạy image mới
  ≠ dịch vụ đạt yêu cầu
~~~

Một controller không có lỗi kết nối registry vẫn có thể không cập nhật gì vì không có ứng viên hợp lệ. Ngược lại, nó có thể ghi Git thành công nhưng Argo CD đang chờ manual sync.

## 5. “Mới nhất” là một chính sách, không phải một khái niệm duy nhất

Với các tag:

~~~text
1.4.1
1.4.3
1.5.0
1.4.4-rc.1
latest
build-820
~~~

Không có một đáp án “mới nhất” đúng cho mọi môi trường. Một đội muốn patch mới nhất của nhánh 1.4; đội khác muốn build vừa tạo; môi trường production có thể chỉ nhận digest đã qua staging.

Các kiểu chọn thường gặp:

| Strategy | Cơ sở lựa chọn | Câu hỏi cần làm rõ |
|---|---|---|
| `semver` | Thứ tự semantic version và constraint | Cho phép patch, minor, major hoặc prerelease nào? |
| `newest-build` | Metadata thời gian build | Thời gian build có đáng tin và phù hợp quy trình không? |
| `digest` | Digest của một tag đang theo dõi | Có chủ động theo dõi tag mutable không? |
| `alphabetical` | Thứ tự tên tag | Quy ước tên có bảo đảm thứ tự mong muốn không? |

[Tài liệu update strategies](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-strategies/) mô tả các cơ chế này; các bản mới còn có thể bổ sung strategy khác. Không dùng tên legacy `latest` hoặc `name` từ một hướng dẫn cũ mà không kiểm tra phiên bản và tên strategy hiện hành.

Ở mức vai trò, điều quan trọng là: Image Updater thực thi tiêu chí bạn khai báo. Nó không tự biết phiên bản nào đã được doanh nghiệp phê duyệt.

### 5.1. Ví dụ quyết định cho nhánh 1.4

Chính sách học tập:

~~~text
Image: registry.example.com/team/catalog
Phiên bản đang dùng: 1.4.1
Chỉ chấp nhận release ổn định thuộc 1.4.x
Không chấp nhận prerelease
~~~

Theo chính sách đó:

| Tag | Kết luận mong muốn |
|---|---|
| `1.4.1` | Trạng thái hiện tại |
| `1.4.3` | Ứng viên phù hợp |
| `1.5.0` | Ngoài phạm vi |
| `1.4.4-rc.1` | Không phù hợp quy tắc release ổn định |
| `latest` | Không biểu diễn version theo quy tắc trên |
| `build-820` | Không thuộc định dạng được chọn |

Bảng này là yêu cầu thiết kế của ví dụ. Khi cấu hình công cụ, cần kiểm tra constraint và bộ lọc thực sự tạo đúng kết quả này.

Số version tăng không bảo đảm tương thích ứng dụng. Một patch vẫn có thể gây regression; semver là quy ước phát hành, không phải phép kiểm tra runtime.

## 6. Write-back quyết định thay đổi được lưu ở đâu

Image Updater cần một nơi ghi lại lựa chọn image. Hai phương thức chính là `argocd` và `git`.

### 6.1. Ghi trực tiếp tham số của Application

Phương thức `argocd` cập nhật cấu hình nguồn/tham số của Application đang tồn tại. Tên phương thức không có nghĩa nó phải sửa trực tiếp Deployment trong cluster đích.

Trong mô hình CRD hiện hành, [tài liệu write-back](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#argocd-write-back-method) mô tả việc thay đổi Application qua Kubernetes API. Không mang nguyên giả định về credential và cách gọi API của một phiên bản cũ sang bản mới.

Điểm cần đánh giá là độ bền của thay đổi. Nếu Application được tạo lại từ Git hoặc một controller khác áp lại cấu hình cũ, tham số vừa cập nhật có thể mất hoặc bị ghi đè.

Ví dụ:

~~~text
Application trong Git:
  image.tag = 1.4.1

Image Updater sửa Application trong cluster:
  image.tag = 1.4.3

Controller quản lý Application áp lại Git:
  image.tag có thể quay về 1.4.1
~~~

Đó là xung đột quyền ghi desired state. Cần xác định thành phần nào là chủ sở hữu của trường đang cập nhật, thay vì chỉ tăng tần suất reconcile để hai bên ghi đè nhau nhanh hơn.

### 6.2. Ghi thay đổi vào Git

Phương thức `git` tạo một thay đổi trong repository. Đích ghi có thể là file tham số dành cho Argo CD hoặc cấu hình Helm/Kustomize, tùy phiên bản và cấu hình write-back target.

Không mặc định nó luôn sửa trực tiếp `deployment.yaml` hoặc luôn đổi `values.yaml` mà bạn đang nhìn. Xem file thực sự thay đổi và manifest sau render.

Một thiết kế dùng Git thường giúp:

- Lưu lịch sử image đã chọn.
- Đối chiếu người hoặc bot tạo thay đổi.
- Chạy kiểm tra PR nếu luồng write-back dùng review.
- Tái tạo desired state khi cài lại Application.
- Revert chính xác nơi biểu diễn image.

Đây là lợi ích của thiết kế lưu desired state trong Git; chúng chỉ có giá trị nếu Argo CD thực sự đọc repository, branch và file được cập nhật.

Commit vào branch `image-bot` không tự ảnh hưởng Application theo dõi `main`. Với Application pin một commit cũ, đẩy thêm commit lên cùng repository cũng không tự thay `targetRevision`.

### 6.3. Git commit không đồng nghĩa đã có review

Có hai mô hình khác nhau:

~~~text
Bot push trực tiếp vào nhánh triển khai
  → Argo CD có thể đọc thay đổi ngay

Bot tạo nhánh và pull request
  → kiểm tra và review
  → merge vào nhánh triển khai
  → Argo CD đọc thay đổi
~~~

Tài liệu hiện hành có mô tả Git pull request mode, nhưng cần kiểm tra tính năng, nhà cung cấp và CRD của phiên bản đang dùng trước khi cấu hình. Nếu chưa có tính năng phù hợp, có thể bố trí một hệ thống tạo PR bên ngoài. Không gọi mọi Git write-back là “đã được review”.

Nếu branch protection yêu cầu PR, cấp cho bot quyền phù hợp với quy trình đó; không mặc định bỏ branch protection để một lệnh push trực tiếp thành công.

## 7. Những gì Image Updater không thay thế

### 7.1. CI build và kiểm tra artifact

Image Updater không phải pipeline biên dịch source code, chạy unit test và build container cho mỗi commit. Nó thường làm việc với image đã tồn tại trong registry.

Nếu CI đẩy cả image chưa đạt kiểm tra và image đã được duyệt vào cùng một tập tag mà updater theo dõi, lựa chọn “mới hơn” có thể bao gồm artifact không mong muốn. Thiết kế repository/tag promotion cần biểu diễn rõ trạng thái được phép dùng.

### 7.2. Quy trình chấp nhận thay đổi

Một bot chọn được tag đúng cú pháp chưa chứng minh thay đổi đã được business owner hoặc đội vận hành chấp thuận. Nếu tổ chức cần approval, phải thể hiện gate đó trong luồng Git, promotion hoặc điều khiển triển khai.

Tự động hóa không nhất thiết là tự động đưa mọi image mới vào production. Bạn có thể cho phép dev cập nhật tự động trong một phạm vi hẹp, còn production chỉ nhận artifact đã đi qua staging.

### 7.3. Argo CD sync và Kubernetes rollout

Image Updater không thay thế sync policy, sync window, quyền triển khai hay cơ chế apply của Argo CD. Nó cũng không thực hiện công việc lập lịch Pod và kéo image của kubelet.

Khi automated sync tắt, write-back vẫn có thể làm desired state thay đổi. Application có thể cần manual sync trước khi workload đổi image.

Khi automated sync bật, điều đó vẫn không bảo đảm một lần cập nhật thành công: có thể có lỗi manifest, admission, quota, registry hoặc ứng dụng.

### 7.4. Quản lý mọi dependency

Image version, chart version và version của ứng dụng là những trục khác nhau. Đổi image tag trong values không có nghĩa chart đã được nâng cấp. Đổi chart version không chắc đổi image nếu chart giữ một tag cố định hoặc bị override.

Image Updater không nên được hiểu là một bot tổng quát tự nâng Kubernetes, CRD, database schema, chart dependency và toàn bộ thư viện ứng dụng.

### 7.5. An toàn chuỗi cung ứng và tính đúng của ứng dụng

Không nên suy rằng “image được updater chọn” tương đương “image an toàn”. Các bước scan, kiểm tra provenance, xác minh chữ ký, policy admission và kiểm thử runtime có mục tiêu khác nhau.

Một số phiên bản hiện hành hỗ trợ xác minh chữ ký image khi được cấu hình. [Tài liệu images](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#image-signature-verification) mô tả khả năng này. Khả năng có sẵn không đồng nghĩa mọi cài đặt mặc định đã bật kiểm tra hoặc đã cấu hình đúng trust policy.

Một chữ ký hợp lệ cũng không tự chứng minh image không có lỗ hổng hoặc không gây lỗi nghiệp vụ.

## 8. Phạm vi ứng dụng và đường ánh xạ phải rõ ràng

Theo [tài liệu Application configuration](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/), CR hiện hành chọn Application trong namespace của nó, qua tiêu chí như tên hoặc label. Chỉ những Application phù hợp với yêu cầu hỗ trợ mới nằm trong phạm vi cập nhật.

Điều này dẫn tới ba lớp ánh xạ:

~~~text
ImageUpdater
  → Application nào được chọn?
  → image nào trong Application?
  → tham số nào thực sự tạo image trong manifest?
~~~

Lỗi ở bất kỳ lớp nào cũng có thể khiến không có thay đổi hoặc đổi sai phạm vi.

### 8.1. Namespace Application khác namespace workload

Ví dụ:

~~~text
ImageUpdater: argocd/catalog-dev-updater
Application: argocd/catalog-dev
Deployment: catalog-dev/catalog
~~~

Hai đối tượng đầu cùng namespace control plane. Deployment nằm ở namespace đích.

Không chuyển ImageUpdater sang `catalog-dev` chỉ vì Pod chạy ở đó, trừ khi Application và kiến trúc quản lý của bạn cũng được đặt đúng trong phạm vi namespace đó.

### 8.2. Image alias không phải tên container bắt buộc

Alias là khóa cấu hình logic của image trong updater. Đừng coi alias giống container name, Helm parameter hoặc registry repository trong mọi trường hợp.

Ví dụ:

~~~text
alias: catalog
container name: web
registry repository: registry.example.com/team/catalog
Helm repository parameter: workload.image.repository
Helm tag parameter: workload.image.tag
~~~

Các giá trị khác nhau vẫn có thể hợp lệ nếu mapping đúng.

### 8.3. Hỗ trợ renderer phụ thuộc phiên bản

Tài liệu hiện hành liệt kê Helm, Kustomize và Config Management Plugin với cách tích hợp phù hợp. Không áp dụng giới hạn của các bản cũ rằng chỉ có Helm/Kustomize cho mọi phiên bản.

Dù renderer được hỗ trợ, updater vẫn cần một đầu vào có thể điều khiển. Với Helm, chart phải thực sự dùng tham số image tương ứng. Với plugin, cần hiểu plugin nhận dữ liệu từ environment hay file cấu hình nào.

Một file YAML thuần có chuỗi image hardcode không tự trở thành template có thể cập nhật chỉ vì thêm một alias.

## 9. Ví dụ cấu hình hẹp cho một Application dev

Mục tiêu ví dụ:

~~~text
Chỉ chọn Application catalog-dev.
Chỉ theo dõi image registry.example.com/team/catalog.
Chọn release ổn định trong nhánh 1.4.
Ghi thay đổi vào Git của lab.
Để Argo CD xử lý việc triển khai.
~~~

Đây là ví dụ đọc hiểu và thực hành trong môi trường riêng. Các URL `example.com` là placeholder; không có registry hoặc repository thật đi kèm.

Giả định Application `catalog-dev`:

- Nằm trong namespace `argocd`.
- Dùng Helm chart nằm trong một repository Git của lab.
- Theo dõi nhánh `main`.
- Chart dùng `image.repository` và `image.tag`.
- Image hiện tại đã xuất hiện trong manifest/trạng thái ứng dụng.
- Credential Git và registry của updater đã được cấp đúng phạm vi.
- Controller và CRD tương thích với cấu trúc bên dưới.

### 9.1. Đầu vào của chart

Values minh họa:

~~~yaml
image:
  repository: registry.example.com/team/catalog
  tag: "1.4.1"
~~~

Đoạn template phải thực sự sử dụng chúng:

~~~yaml
containers:
  - name: catalog
    image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
~~~

Nếu chart lại đọc `workload.image.tag`, mapping trong updater phải đổi theo. Kiểm tra đầu ra render quan trọng hơn việc chỉ thấy một key có tên `image.tag` trong values.

### 9.2. ImageUpdater CR minh họa

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-dev-updater
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    allowTags: 'regexp:^1\.4\.[0-9]+$'
  writeBackConfig:
    method: git
    gitConfig:
      branch: main
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
~~~

Các giới hạn được khai báo có chủ đích:

- Tên Application chính xác giúp tránh vô tình chọn production.
- Constraint biểu diễn nhánh version được phép.
- Bộ lọc tag thể hiện định dạng release ổn định của lab.
- Helm mapping chỉ rõ hai tham số cần điều khiển.
- Write-back được khai báo là Git để tránh dựa vào mặc định không được chú ý.

Theo [tài liệu Helm mapping của Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/#specifying-helm-parameter-names), cần khai báo đúng tên tham số khi chart không dùng cấu trúc mong đợi. Đừng đổi tag trong cấu hình nhưng bỏ qua một values/parameter ưu tiên cao hơn làm kết quả render vẫn cũ.

CR này chưa khai báo PR mode và chưa chọn một write-back target riêng cho values. Với cơ chế Git mặc định của dòng hỗ trợ tương ứng, có thể thấy file `.argocd-source-catalog-dev.yaml` được tạo hoặc cập nhật. Nó có thể chứa override mà Argo CD sử dụng dù file values ban đầu vẫn giữ tag cũ. Phải đọc commit thực tế để biết điều gì đã đổi.

### 9.3. Ý nghĩa của kết quả, không chỉ điều kiện apply CR

Việc API server chấp nhận CR chỉ xác nhận một lớp cấu hình. Để chứng minh luồng hoạt động, cần kiểm tra tiếp:

~~~text
CR hợp lệ
  → chọn đúng 1 Application
  → nhận diện đúng image
  → ứng viên đúng policy
  → write-back thành công
  → render ra image mới
  → Argo CD so sánh revision phù hợp
  → sync được phép và hoàn tất
  → runtime đạt điều kiện
~~~

Nếu chỉ mục tiêu học vai trò của updater, có thể giữ automated sync tắt và dừng ở quan sát desired diff. Việc này tách rõ cập nhật nguồn khỏi triển khai workload.

Không tạo CR trong môi trường thật cho tới khi đã biết write-back sẽ ghi vào đâu và bot có quyền gì. Apply CR là hành động kích hoạt một controller có thể ghi thay đổi, không chỉ lưu một bản mô tả thụ động.

## 10. Tag, digest và điều gì thực sự làm workload đổi

Tag là một tên tham chiếu trong registry; digest nhận diện nội dung theo cơ chế content addressing. Với tag mutable, cùng chuỗi tag có thể trỏ tới nội dung khác ở thời điểm khác.

[Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/) giải thích cách tham chiếu image bằng tag hoặc digest và hành vi image pull policy. Trong luồng cập nhật, cần phân biệt:

| Tình huống | Desired manifest có nhất thiết đổi không? |
|---|---|
| Có tag `1.4.3` nhưng manifest vẫn `1.4.1` | Không |
| Tag `latest` bị ghi đè, manifest vẫn chuỗi `latest` | Không |
| Desired image đổi từ `1.4.1` sang `1.4.3` | Có |
| Desired image đổi từ digest A sang digest B | Có |

`imagePullPolicy: Always` không tự tạo một rollout định kỳ cho các Pod đang chạy. Nó ảnh hưởng quá trình kéo/resolve image khi container được khởi chạy theo cơ chế Kubernetes, không thay thế việc cập nhật desired state.

Với chiến lược theo digest, mục tiêu có thể là ghi một image reference khác khi nội dung của tag được theo dõi thay đổi. Điều đó giúp biểu diễn thay đổi nội dung thành desired state có thể quan sát, nhưng vẫn cần cấu hình renderer và write-back đúng.

Digest cũng không chứng minh artifact an toàn. Nó giúp xác định nội dung; các quyết định về tin cậy và chất lượng vẫn cần bằng chứng khác.

Với multi-architecture image, digest của image index và digest của manifest cho một platform có thể khác nhau. Khi xác minh runtime, không kết luận sai chỉ vì mọi trường image ID không giống hệt một chuỗi digest ở tầng khác; phải hiểu registry và runtime đang biểu diễn đối tượng nào.

## 11. Quyền và credential thuộc những miền khác nhau

Một cấu hình thường liên quan ít nhất ba đường quyền:

| Đường quyền | Công việc cần thực hiện | Không nên nhầm với |
|---|---|---|
| Đọc registry | Liệt kê tag, đọc manifest/metadata phù hợp | Quyền push image của CI |
| Kubernetes/control plane | Đọc Application, quản lý dữ liệu updater, ghi theo method | Quyền thao tác mọi workload ở mọi cluster |
| Ghi Git hoặc SCM | Push commit, tạo nhánh/PR nếu được cấu hình | Credential chỉ đọc repository của Argo CD |
| Kéo image runtime | Kubelet đọc image khi chạy workload | Registry credential riêng của updater |

[Tài liệu authentication của Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/) mô tả ServiceAccount và các nguồn registry credential. Cấu hình mặc định và phạm vi đọc Secret cần được kiểm tra ở bản cài đặt thực tế.

Từ bảng này có thể rút ra các kiểm tra vận hành:

- Updater đọc được registry không chứng minh node kéo được image.
- Argo CD clone được Git không chứng minh bot push được commit.
- Bot push được một nhánh không chứng minh được phép merge vào nhánh triển khai.
- Một Secret tồn tại ở cluster đích không tự có mặt nơi updater đang chạy.

Credential nên đáp ứng đúng công việc được giao. Registry reader không cần mang quyền xóa repository; bot ghi một repo cấu hình không cần quyền quản trị mọi repository.

Với hệ thống nhiều đội, chọn Application hẹp và RBAC hẹp là hai lớp bổ sung. Name pattern trong CR thể hiện ý định; quyền API thể hiện biên cưỡng chế thực tế. Không coi một selector là thay thế cho RBAC.

## 12. Ai được quyền ghi image cuối cùng?

Một hệ thống dễ gặp xung đột khi nhiều tác nhân cùng cập nhật desired image:

~~~text
CI ghi tag mới vào values
Image Updater ghi override khác
ApplicationSet tạo lại Application theo template
Người vận hành sửa Application bằng CLI
~~~

Không có một thứ tự ưu tiên chung giải quyết mọi tổ hợp này. Phải xem từng nơi ghi, renderer và controller quản lý.

Ví dụ một lỗi khó nhận thấy:

~~~text
values-prod.yaml:
  tag = 1.4.1

.argocd-source-catalog-prod.yaml:
  override tag = 1.4.3

Người vận hành revert values về 1.4.0.
Output render vẫn có thể dùng override 1.4.3.
~~~

Bài học không phải luôn cấm override, mà là phải biết desired state hiệu lực nằm ở đâu.

Quy tắc thiết kế hữu ích là chọn một chủ sở hữu rõ ràng cho từng trường ở từng môi trường:

| Môi trường | Chủ sở hữu image đề xuất trong một mô hình minh họa |
|---|---|
| Dev | Image Updater theo phạm vi cho phép |
| Staging | PR promotion hoặc một updater được cấu hình riêng |
| Production | Promotion của artifact đã được duyệt |

Đây là ví dụ tổ chức công việc, không phải mặc định của công cụ. Một tổ chức khác có thể tự động hóa production, nhưng vẫn phải biểu diễn chính sách chấp nhận và quyền ghi một cách rõ ràng.

### 12.1. ApplicationSet và App of Apps

Khi Application là đầu ra của ApplicationSet hoặc được một Application cha quản lý từ Git, cập nhật trực tiếp child Application có thể cạnh tranh với controller nguồn.

Git write-back thường phù hợp hơn nếu thay đổi cần tồn tại trong desired state có thể tái tạo. Tuy nhiên, vẫn phải ghi đúng repository/path mà luồng đó thực sự đọc. Ghi vào một nơi “có Git” nhưng không thuộc đường render sẽ không giải quyết xung đột.

Không dùng hai ImageUpdater CR cùng quản lý một image của cùng Application mà không hiểu cách phối hợp. Mỗi controller có thể có ý định hợp lệ riêng nhưng tạo chuỗi thay đổi khó giải thích.

## 13. Quan sát và chẩn đoán theo ranh giới trách nhiệm

Các lệnh đọc cho mô hình CRD:

~~~bash
kubectl -n argocd get imageupdaters

kubectl -n argocd get imageupdater catalog-dev-updater -o yaml

kubectl -n argocd get application catalog-dev -o yaml
~~~

Xem log của workload controller Image Updater theo tên và label thực tế trong bản cài đặt, rồi xem Argo CD ở bước tiếp theo. Không mặc định tên Deployment hoặc label của mọi chart đều giống nhau.

Các câu hỏi nên kiểm tra theo thứ tự:

| Câu hỏi | Bằng chứng cần tìm |
|---|---|
| Controller thấy CR chưa? | Trạng thái và log của Image Updater |
| Có chọn đúng Application không? | Namespace, name/label, số ứng dụng được match |
| Có nhận diện image không? | Image name đầy đủ, trạng thái ứng dụng, mapping |
| Có ứng viên hợp lệ không? | Tag, constraint, filter, platform, registry response |
| Đã ghi thay đổi chưa? | Commit/diff hoặc Application parameters |
| Argo CD đã đọc chưa? | Revision so sánh và desired manifest |
| Đã sync chưa? | Operation, sync status, lỗi apply |
| Workload đổi chưa? | Deployment template, ReplicaSet, Pod |
| Dịch vụ chạy đúng chưa? | Kiểm tra runtime và tín hiệu ứng dụng |

Trạng thái `Ready` của updater không thể dùng làm bằng chứng thay cho `Healthy` của ứng dụng, và `Healthy` cũng cần được hiểu trong phạm vi các health check đang có.

### 13.1. Không có ứng viên không nhất thiết là lỗi

Nếu mọi tag mới đều ngoài nhánh 1.4, việc không cập nhật là kết quả đúng. Báo cáo cần phân biệt “không có ứng viên” với “không đọc được registry”.

Ngược lại, số Application được match bằng 0 có thể là một lỗi cấu hình dù controller vẫn chạy bình thường.

### 13.2. Ghi Git thành công nhưng workload cũ

Kiểm tra branch được ghi, revision Application theo dõi, file được Argo CD đọc, nguồn override, trạng thái refresh và sync policy. Đừng bắt đầu bằng cách xóa Pod: việc đó không sửa desired state trỏ sai nơi.

### 13.3. Image mới được apply nhưng Pod không chạy

Chuyển sang quyền pull ở cluster đích, platform, image tồn tại, admission, scheduling và lỗi ứng dụng. Đây có thể là thất bại sau ranh giới write-back; không đồng nhất mọi lỗi triển khai với lỗi chọn tag.

### 13.4. Tần suất kiểm tra và webhook là hai hệ thống khác

Updater có cơ chế kiểm tra registry riêng. Webhook registry tới updater, nếu bản dùng hỗ trợ và được cấu hình, không phải webhook Git tới Argo CD.

[Tài liệu webhook của Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/configuration/webhook/) mô tả một đường nhận sự kiện riêng. Ngay cả khi event giúp updater phát hiện image sớm, phần write-back và phát hiện thay đổi của Argo CD vẫn cần hoạt động.

## 14. Thực hành xác định vai trò trước khi tự động hóa

Có thể bắt đầu bằng bài tập không cho bot ghi vào production.

### 14.1. Lập bảng hợp đồng cập nhật

Điền bằng thông tin của một ứng dụng lab:

| Nội dung | Câu trả lời mẫu |
|---|---|
| Application | `catalog-dev` |
| Namespace Application | `argocd` |
| Namespace workload | `catalog-dev` |
| Image repository | `registry.example.com/team/catalog` |
| Version hiện tại | `1.4.1` |
| Phạm vi được phép | Stable 1.4.x |
| Đích write-back | Git của lab, nhánh được chỉ định |
| Chủ sở hữu trường image | Một bot duy nhất trong lab |
| Chế độ sync | Manual trong lần học đầu |
| Điều kiện thành công | Chọn đúng, ghi đúng, render đúng |
| Điều kiện triển khai thành công | Bằng chứng sync và runtime riêng |

Nếu chưa trả lời được nơi write-back hoặc ai đang quản lý Application, chưa nên bật tự động ghi.

### 14.2. Thử riêng khả năng đọc và chọn ứng viên

Binary có lệnh test để kiểm tra registry và hành vi chọn image:

~~~bash
argocd-image-updater test --help

argocd-image-updater test registry.example.com/team/catalog
~~~

Thay placeholder bằng image của lab và cấu hình credential phù hợp. Lệnh test có thể cần truy cập registry; nếu dùng Secret trong Kubernetes thì có thể cần kết nối Kubernetes.

Theo [hướng dẫn testing của dự án](https://argocd-image-updater.readthedocs.io/en/stable/install/testing/), bước này có thể thực hiện mà không sửa Application. Tuy nhiên, lệnh cơ bản trên chưa tự áp dụng toàn bộ policy của CR. Đối chiếu các option của binary và cấu hình cùng strategy/constraint khi muốn kiểm tra một quyết định cụ thể.

Kết quả test registry không chứng minh Git write-back hoặc Argo CD sync sẽ thành công.

### 14.3. Thử luồng write-back trong lab

Khi đã có một controller/CRD tương thích và credential được cấp riêng:

1. Chuẩn bị Application với image ban đầu đã biết.
2. Chỉ chọn đúng Application lab.
3. Giữ automated sync tắt để tách hai giai đoạn.
4. Tạo ứng viên tag mới theo quy trình build của lab.
5. Quan sát quyết định updater và thay đổi write-back.
6. Render cấu hình đã thay đổi, kiểm tra full image reference.
7. Xác nhận Application có desired diff phù hợp.
8. Review rồi manual sync nếu mục tiêu bài thực hành có triển khai.
9. Kiểm tra Pod và runtime sau sync.

Ghi kết quả theo ba dòng riêng:

~~~text
IMAGE_SELECTION=<ứng viên và lý do>
WRITE_BACK=<commit hoặc thay đổi tham số>
DEPLOYMENT=<chưa sync / sync lỗi / đã xác minh runtime>
~~~

Cách ghi này tránh một báo cáo “update thành công” nhưng không ai biết thành công ở bước nào.

## 15. Rollback cần tính tới bộ tự động đang ghi image

Giả sử updater đã chọn `1.4.3`, sau đó ứng dụng có lỗi. Người vận hành muốn quay về `1.4.1`.

Nếu chính sách vẫn xem `1.4.3` là ứng viên được phép và updater vẫn có quyền ghi, nó có thể đề xuất hoặc ghi lại image mà bạn đang cố rời khỏi. Revert Git đơn lẻ không nhất thiết ngăn một vòng lựa chọn tiếp theo.

Một quy trình cần giải quyết các câu hỏi:

- Ai đang ghi desired image?
- Cần tạm ngăn đề xuất mới ở phạm vi nào?
- Phiên bản lỗi đã bị loại khỏi tập ứng viên chưa?
- Giá trị rollback phải ghi tại file/override nào?
- Sync policy hiện tại có cho phép hành động dự kiến không?
- Làm thế nào xác nhận runtime đã về artifact mong muốn?

Ví dụ trình tự trong một mô hình dùng Git:

~~~text
Khoanh vùng tác nhân đang ghi
  → ngăn cập nhật ngoài ý muốn theo cơ chế được hỗ trợ
  → xác định và sửa desired state hiệu lực về artifact tốt
  → loại ứng viên lỗi khỏi policy nếu cần
  → review và sync theo quy trình
  → xác minh runtime
  → khôi phục tự động hóa sau khi policy đã phù hợp
~~~

Đây là khung xử lý vận hành, không phải một lệnh pause áp dụng chung cho mọi phiên bản.

Tắt automated sync của Argo CD không tự ngừng bot ghi Git. Ngược lại, dừng updater không hủy operation Argo CD đã bắt đầu. Hai thành phần phải được điều khiển theo đúng phạm vi công việc của chúng.

Không tự động xóa tag hoặc artifact cũ để “dọn dẹp rollback”. Việc giữ artifact có thể tái triển khai cần được phối hợp với retention của registry và yêu cầu phục hồi.

## 16. Khi nào nên dùng, khi nào chưa cần thêm?

| Tình huống | Đánh giá |
|---|---|
| Dev cần theo dõi patch mới của image có sẵn | Phù hợp để thử với phạm vi hẹp |
| Nhiều Application lặp lại cùng quy tắc kiểm tra registry | Có thể giảm công việc thủ công |
| CI đã tạo PR chính xác cho image vừa build | Cân nhắc giữ một luồng ghi duy nhất |
| Production chỉ nhận digest đã được promotion | Updater cần tích hợp đúng gate; không mặc định theo tag mới |
| Workload không do Argo CD quản lý | Không thuộc mục tiêu chính của công cụ |
| Renderer hardcode image, không có mapping phù hợp | Cần sửa hợp đồng đầu vào hoặc chọn cách khác |
| Chưa rõ quyền ghi và rollback | Hoàn thiện thiết kế trước khi mở rộng |
| Cần canary hoặc phân phối traffic theo tỷ lệ | Cần cơ chế rollout/traffic phù hợp ở giai đoạn triển khai |

Không cần thêm updater chỉ vì hệ thống có Argo CD. Giá trị của nó nằm ở một nhu cầu cụ thể: tự động chọn image trong phạm vi được phép và ghi lại lựa chọn bằng một đường có thể kiểm soát.

Trước khi mở rộng từ một Application lab sang cả đội, cần chứng minh được bốn điều: chọn đúng đối tượng, chọn đúng artifact, ghi đúng nơi và giữ được ranh giới với quá trình triển khai. Khi bốn điều đó rõ ràng, Image Updater trở thành một thành phần có trách nhiệm xác định trong luồng GitOps thay vì một tác nhân tự động khó đoán.
