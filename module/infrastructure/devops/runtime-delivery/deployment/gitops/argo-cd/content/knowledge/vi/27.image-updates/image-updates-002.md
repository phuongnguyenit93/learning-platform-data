# Kiểm tra tương thích và cách khai báo ImageUpdater theo phiên bản

Cấu hình Argo CD Image Updater cần khớp với controller và API đang được cài. Một file YAML có thể đúng cú pháp nhưng dùng sai thế hệ cấu hình, chứa field chưa được hỗ trợ hoặc dựa vào mặc định đã thay đổi.

Điều cần kiểm tra không chỉ là “đang dùng Image Updater phiên bản nào”, mà là cả bộ thành phần:

~~~text
controller Image Updater
+ CRD đang cài và dữ liệu CR đã lưu
+ phiên bản/cấu hình Argo CD
+ Kubernetes API
+ chart hoặc manifests cài đặt
+ kiểu source và write-back
~~~

Bài học sử dụng hai mốc để minh họa: dòng legacy `0.17` với annotations trên Application và cấu hình CRD đối chiếu tại tag `v1.4.1`. Đây là các mốc tham chiếu cụ thể cho ví dụ, không phải yêu cầu mọi hệ thống phải dùng chúng hoặc khẳng định một cặp phiên bản Argo CD bất kỳ đã được chứng nhận tương thích.

## 1. Phân biệt những số phiên bản trông giống nhau

| Giá trị | Nó biểu diễn điều gì? | Không chứng minh điều gì? |
|---|---|---|
| Image Updater `v1.4.1` | Release của controller/binary updater | Không phải version Argo CD |
| Argo CD version | Release của Argo CD đang quản lý Application | Không nói CRD updater đã cập nhật |
| Helm chart version | Release của gói cài đặt | Không bảo đảm image không bị override |
| Chart `appVersion` | Metadata về ứng dụng trong chart | Không phải bằng chứng binary thực chạy |
| `argocd-image-updater.argoproj.io/v1alpha1` | Group và version của Kubernetes API | Không có nghĩa controller là release 1.0 |
| `argoproj.io/v1alpha1` | API của Application trong ví dụ | Không phải API của ImageUpdater |

Hai release controller khác nhau có thể cùng dùng `v1alpha1` nhưng schema hoặc hành vi mặc định đã đổi. Chỉ nhìn `apiVersion` không đủ để xác định cấu hình thuộc release nào.

Tương tự, nâng version chart chưa chứng minh CRD trong cluster đã được nâng theo. Cần kiểm tra đầu ra triển khai và schema đang được API server phục vụ.

## 2. Hai thế hệ cấu hình chính

### 2.1. Dòng legacy: annotations trên Application

Tài liệu [release-0.17 về Application](https://argocd-image-updater.readthedocs.io/en/release-0.17/configuration/applications/) mô tả việc chọn ứng dụng bằng annotation `image-list` và cấu hình image bằng các annotation tương ứng.

Fragment minh họa:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
  annotations:
    argocd-image-updater.argoproj.io/image-list: catalog=registry.example.com/team/catalog:~1.4.0
    argocd-image-updater.argoproj.io/catalog.update-strategy: semver
~~~

Đây là fragment của Application, chưa có phần `spec` đầy đủ để triển khai. Nó thể hiện nơi lưu cấu hình trong mô hình legacy.

Không tạo `kind: ImageUpdater` rồi đặt nguyên danh sách annotations này trong `spec`. Controller cũ không hiểu một CRD mới chỉ vì tên công cụ không đổi.

### 2.2. Dòng v1.x: ImageUpdater custom resource

Từ v1.0.0, dự án chuyển sang mô hình CRD. [Tài liệu tổng quan](https://argocd-image-updater.readthedocs.io/en/stable/) phân biệt rõ tài liệu v1.x với tài liệu v0.x.

Cấu trúc cơ bản:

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

CR này chọn Application rồi định nghĩa image cần theo dõi. Nó không thay thế Application và không chứa toàn bộ cấu hình triển khai workload.

### 2.3. Không dùng “có annotation” để suy ra toàn bộ cơ chế

Một số bản v1.x hỗ trợ một cầu nối đọc cấu hình từ annotations qua `useAnnotations`. Vì vậy:

~~~text
Có annotations
  ≠ chắc chắn đang dùng controller v0.x

Có CR ImageUpdater
  ≠ chắc chắn mọi cấu hình image đều lấy từ CR
~~~

Muốn biết cấu hình nào có hiệu lực, phải đọc cả CR, chế độ đọc annotations và Application được chọn. Phần sau dùng ví dụ cụ thể tại v1.4.1 để làm rõ cơ chế này.

## 3. Xác định nguồn tài liệu đúng release

Các đường dẫn tài liệu có ý nghĩa khác nhau:

| Nguồn | Dùng để làm gì? |
|---|---|
| Tài liệu nhánh release cũ | Đọc cấu hình của hệ thống legacy tương ứng |
| `stable` | Tham khảo tài liệu của dòng ổn định hiện hành |
| `latest` hoặc `master` | Tìm hiểu tính năng trên nhánh phát triển |
| File trong tag Git cụ thể | Đối chiếu schema và cấu hình của một release đã chọn |
| Release notes | Tìm thay đổi hành vi, sửa lỗi và bước migration |

Không dùng một ví dụ từ `latest` làm bằng chứng một field đã có trong bản đang chạy. Khi cần tái tạo một cấu hình, ghi tag hoặc commit cụ thể của tài liệu/manifests được dùng.

Trong bài, schema được đối chiếu tại [CRD v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/config/crd/bases/argocd-image-updater.argoproj.io_imageupdaters.yaml). Với hệ thống khác, thay mốc tham chiếu này bằng release đã được chọn của hệ thống đó.

Chỉ riêng dependency Argo CD trong `go.mod` của updater cũng không phải bảng bảo đảm mọi tổ hợp triển khai đều tương thích. Cần xem yêu cầu release, kiểu tích hợp đang dùng và kết quả kiểm tra luồng thực tế.

Nếu tài liệu của release chưa xác nhận một tổ hợp cần dùng, ghi nhận trạng thái “chưa xác nhận” và kiểm chứng trong môi trường thử nghiệm. Đừng tự suy ra quy tắc như “mọi updater 1.x chạy với mọi Argo CD 3.x”.

## 4. Lập bản ghi tương thích trước khi sửa cấu hình

Một bản ghi ngắn giúp tránh nâng cấp từng phần mà không biết:

~~~text
Image Updater controller:
  release:
  image reference:
  image digest thực chạy:
  nguồn manifests hoặc chart:

ImageUpdater CRD:
  nguồn release/commit:
  served versions:
  storage version:
  schema đã đối chiếu:

Argo CD:
  server/controller version:
  namespace chứa Application:
  kiểu source:
  cách Application được quản lý:

Kubernetes:
  API server version:
  kubectl version:
  quyền của controller:

Cấu hình:
  CR trực tiếp hay useAnnotations:
  write-back method:
  repository/branch/path được ghi:
  image và Application thử nghiệm:
~~~

Không phải mọi mục đều có sẵn trong một lệnh. Mục đích là ghi lại những thành phần có thể lệch nhau, không tạo một báo cáo dựa hoàn toàn vào tên release Helm.

### 4.1. Xem binary và image thực tế

Các lệnh đọc tham khảo:

~~~bash
argocd-image-updater version

kubectl -n argocd get deployments

kubectl -n argocd get deployment argocd-image-updater-controller \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" image="}{.image}{"\n"}{end}'
~~~

Tên Deployment ở đây phù hợp ví dụ cài đặt của dòng tham chiếu. Nếu dùng chart hoặc tên tùy biến, chọn đúng resource sau khi xem inventory của cluster.

Binary trên máy cá nhân có thể khác controller trong Pod. Khi cần kiểm tra artifact đang chạy, đọc Pod và `status.containerStatuses[].imageID` tương ứng, đồng thời xác nhận Pod đã rollout theo Deployment mong muốn.

### 4.2. Xem Argo CD và Kubernetes

~~~bash
argocd version

kubectl version
~~~

`argocd version` có thể hiển thị cả client và server khi đã kết nối. Phân biệt hai giá trị; một CLI mới trên laptop không nâng cấp application controller.

Nếu Argo CD đang có nhiều thành phần ở các revision khác nhau trong một lần rollout, đọc cấu hình workload tương ứng. Không chốt trạng thái tương thích chỉ từ một container đã lên bản mới.

## 5. Kiểm tra CRD đang phục vụ, không chỉ file CR trong Git

### 5.1. CRD có tồn tại không?

~~~bash
kubectl get crd imageupdaters.argocd-image-updater.argoproj.io
~~~

Nếu không tìm thấy, cần xác định:

- Đang kết nối đúng cluster chứa Application chưa?
- Cluster có dùng mô hình CRD không?
- CRD chưa cài hay đã bị bỏ qua khi nâng chart?
- Context hoặc quyền đọc của tài khoản có đúng không?

Lỗi không thấy CRD không phải lý do để đổi `apiVersion` tùy ý cho tới khi lệnh apply qua được.

### 5.2. API version nào được phục vụ và lưu?

~~~bash
kubectl get crd imageupdaters.argocd-image-updater.argoproj.io \
  -o jsonpath='{range .spec.versions[*]}{.name}{" served="}{.served}{" storage="}{.storage}{"\n"}{end}'
~~~

Trong schema tham chiếu, custom resource là namespaced và API được dùng là `v1alpha1`. Các thông tin này xác định hình thức API, chưa xác định nguồn release của toàn bộ CRD.

Nếu hai release cùng dùng `v1alpha1`, cần so sánh schema, defaulting và validation tại các field liên quan. Không thể đọc `storage=true` rồi kết luận cluster đã có CRD v1.4.1.

### 5.3. Xem field mà API server hiện biết

~~~bash
kubectl explain imageupdater.spec --recursive

kubectl explain imageupdater.spec.applicationRefs --recursive
~~~

Đối chiếu với file CRD đã pin ở nguồn quản lý hạ tầng. Nếu một field có trong tài liệu mới nhưng không có trong schema cluster, đó là dấu hiệu lệch phiên bản cần giải quyết.

Ngược lại, field được schema chấp nhận chưa chắc controller cũ đã thực hiện đúng hành vi của field đó. Schema và binary phải được xem như một cặp.

### 5.4. Chart upgrade không tự chứng minh CRD upgrade

Helm có cơ chế riêng cho CRD đặt trong thư mục `crds/` và không quản lý nâng/xóa chúng giống resource thông thường. [Hướng dẫn CRD của Helm](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/) giải thích giới hạn này.

Một chart cụ thể có thể có cơ chế hoặc quy trình bổ sung. Cần đọc và kiểm tra cách chart đang dùng quản lý CRD, thay vì mặc định mọi chart đều làm giống nhau.

Không xóa CRD để “cài mới cho sạch” trong một hệ thống đang có CR. CRD và các instance mang dữ liệu cấu hình cần được quản lý theo một kế hoạch migration có kiểm soát.

## 6. Cách khai báo CR trực tiếp tại mốc v1.4.1

Ví dụ dưới đây dành cho một Application Helm tên `catalog-dev` trong namespace `argocd`. Registry và repository của bài là placeholder; cần thay bằng môi trường lab của bạn.

Giả định chart sử dụng:

~~~yaml
image:
  repository: registry.example.com/team/catalog
  tag: "1.4.1"
~~~

CR minh họa:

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

Các điểm cần đọc đúng:

| Field | Ý nghĩa trong ví dụ |
|---|---|
| `metadata.namespace` | Namespace của CR và Application được chọn |
| `applicationRefs` | Danh sách quy tắc chọn ứng dụng |
| `namePattern` | Chọn Application theo tên trong phạm vi |
| `images` | Danh sách image có cấu trúc |
| `alias` | Khóa logic cho image |
| `imageName` | Image repository kèm constraint dùng để lựa chọn |
| `manifestTargets.helm` | Mapping sang tham số chart |
| `commonUpdateSettings` | Cấu hình cập nhật tại cấp tương ứng |
| `writeBackConfig` | Cách lưu thay đổi image |

Đây là khai báo CR, chưa bao gồm cài controller, quyền Git/registry hay Application đầy đủ. Apply thành công không chứng minh các điều kiện đó đã sẵn sàng.

Không đặt:

~~~yaml
spec:
  namespace: catalog-dev
~~~

vào ví dụ này để chỉ namespace workload. Field đó không thuộc API tham chiếu hiện hành. Namespace chạy Deployment nằm trong destination của Application hoặc manifest workload, là một khái niệm riêng.

## 7. Chuyển annotations cũ sang field có cấu trúc

Mục tiêu migration là giữ nguyên ý định cập nhật, không chỉ chuyển tên key.

Fragment annotations legacy:

~~~yaml
metadata:
  annotations:
    argocd-image-updater.argoproj.io/image-list: catalog=registry.example.com/team/catalog:~1.4.0
    argocd-image-updater.argoproj.io/catalog.update-strategy: semver
    argocd-image-updater.argoproj.io/catalog.helm.image-name: image.repository
    argocd-image-updater.argoproj.io/catalog.helm.image-tag: image.tag
    argocd-image-updater.argoproj.io/catalog.ignore-tags: latest,dev
    argocd-image-updater.argoproj.io/write-back-method: git
~~~

Đối chiếu cấu trúc CR:

~~~yaml
spec:
  writeBackConfig:
    method: git
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog:~1.4.0
          commonUpdateSettings:
            updateStrategy: semver
            ignoreTags:
              - latest
              - dev
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
~~~

Fragment này tập trung vào ánh xạ field; bổ sung metadata, branch và credential theo thiết kế cụ thể trước khi dùng.

[Hướng dẫn migration tại v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/migration.md) cung cấp các phép chuyển đổi cho image, strategy và write-back. Các lỗi kiểu dữ liệu cần chú ý:

| Dữ liệu | Dạng legacy thường gặp | Dạng CR cần kiểm tra |
|---|---|---|
| Image list | Chuỗi phân cách bằng dấu phẩy | Mảng `images` |
| Ignore tags | Chuỗi annotation | Mảng chuỗi |
| Platforms | Chuỗi annotation | Mảng chuỗi |
| Force update | Giá trị annotation là chuỗi | Boolean |
| Helm parameter | Tên nằm trong annotation key/value | Field `manifestTargets.helm` |
| Write-back | Annotation của Application | Field cấu hình write-back |

Không đổi boolean thành chuỗi chỉ vì cấu hình cũ nằm trong annotation:

~~~yaml
# Kiểu boolean
forceUpdate: false
~~~

khác với:

~~~yaml
# Chuỗi; không phải kiểu boolean mong muốn
forceUpdate: "false"
~~~

Cũng không chép nguyên `"latest,dev"` vào một field mà schema yêu cầu list. YAML parse được không chứng minh kiểu dữ liệu đúng với CRD.

### 7.1. Kiểm tra cả alias và đầu ra render

Alias có thể thay đổi trong quá trình chuyển đổi. Nếu annotation cũ dùng `catalog` nhưng mapping CR mới lại mô tả một image khác, hành vi có thể đổi dù tên Application đúng.

Giữ một bảng trước/sau cho mỗi image: repository, constraint, strategy, filters, platform, mapping, credential reference và write-back. Sau đó kiểm tra manifest render có full image reference mong muốn.

Không tự thêm `forceUpdate: true` để che lỗi image không khớp. Đầu tiên xác định tên image, registry và renderer đã đúng chưa.

## 8. Cầu nối useAnnotations trong một bản hỗ trợ

Với v1.4.1, có thể chọn Application bằng CR nhưng đọc cấu hình image từ annotations:

~~~yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: catalog-annotation-bridge
  namespace: argocd
spec:
  applicationRefs:
    - namePattern: catalog-dev
      labelSelectors:
        matchLabels:
          image-updater-mode: legacy-annotations
      useAnnotations: true
~~~

Application được chọn phải có label tương ứng và annotations image hợp lệ, ví dụ `image-list`.

Đây là một cơ chế tương thích của phiên bản hỗ trợ, không phải việc controller tự quét mọi annotation cũ khi không có CR lựa chọn.

Theo [Application configuration tại v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/configuration/applications.md), khi `useAnnotations: true`, các cấu hình image, common settings và write-back theo CR không được sử dụng như trong chế độ trực tiếp; controller lấy cấu hình tương ứng từ annotations. Cấu hình xác minh image có quy tắc riêng của bản này.

Điều đó tạo một lỗi dễ mắc:

~~~yaml
spec:
  writeBackConfig:
    method: git
  applicationRefs:
    - namePattern: catalog-dev
      useAnnotations: true
~~~

Chỉ nhìn `method: git` ở CR chưa đủ để khẳng định application này sẽ dùng Git write-back. Cần đọc annotation write-back có hiệu lực trong chế độ bridge.

Cách vận hành rõ ràng là chọn một trong hai mô hình cho một Application trong giai đoạn kiểm tra:

- CR trực tiếp: khai báo image và thiết lập liên quan trong CR.
- Bridge annotations: CR chọn ứng dụng, cấu hình tương ứng ở annotations.

Không mở đồng thời hai ImageUpdater CR khác nhau cùng ghi lên một Application chỉ để thử cả hai cách.

### 8.1. Không đoán quy tắc của bản khác

Field `useAnnotations`, cách validation và các ngoại lệ có thể khác theo release. Một ví dụ v1.4.1 không phải bằng chứng rằng mọi v1.x đều có cùng cơ chế.

Nếu field không xuất hiện trong schema được cài, không dùng `--validate=false` để ép apply. Nâng bộ thành phần theo kế hoạch hoặc chọn mô hình thực sự được hỗ trợ.

## 9. Namespace, watch scope và RBAC là ba điều kiện riêng

Một CR được tạo trong đúng cluster nhưng ngoài phạm vi watch vẫn có thể không được controller xử lý. Một controller watch đúng namespace nhưng thiếu quyền API cũng không làm việc được.

### 9.1. Phân biệt các namespace

| Namespace | Vai trò |
|---|---|
| Namespace controller | Nơi Deployment/Pod Image Updater chạy |
| Namespace CR | Nơi lưu ImageUpdater CR |
| Namespace Application | Nơi lưu Application CR |
| Namespace destination | Nơi workload được triển khai trong cluster đích |

Trong mô hình tham chiếu, ImageUpdater CR chọn Application cùng namespace của CR. Controller có thể cần watch namespace đó nếu nó được cài ở một namespace khác.

Ví dụ:

~~~text
controller: updater-system
ImageUpdater CR: team-a
Application: team-a
workload: catalog-runtime
~~~

Chỉ đặt một field namespace trong CR không tự tạo quyền hoặc mở watch scope cho controller.

### 9.2. Default watch scope có thể đổi khi nâng cấp

[Hướng dẫn cài đặt tại v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/install/installation.md) mô tả mặc định watch namespace của chính controller, cùng khả năng cấu hình một danh sách namespace hoặc phạm vi toàn cluster.

Nếu hệ thống trước đây dựa vào watch toàn cluster mặc định, nâng cấp manifests có thể làm mất phạm vi mà nhóm đang kỳ vọng.

Các điều kiện cần cùng đúng:

~~~text
Controller được cấu hình watch namespace
  + ServiceAccount có quyền trong namespace đó
  + CR nằm trong phạm vi watch
  + Application nằm trong phạm vi chọn của CR
~~~

Không dùng `--watch-namespaces="*"` như cách sửa mặc định cho mọi lỗi không thấy ứng dụng. Chọn phạm vi cần thiết và cấp RBAC tương ứng.

### 9.3. Kiểm tra quyền bằng đúng danh tính

Ví dụ trong môi trường cho phép impersonation:

~~~bash
UPDATER_SA="ten-service-account-thuc-te"

kubectl auth can-i list applications.argoproj.io \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$UPDATER_SA"

kubectl auth can-i list imageupdaters.argocd-image-updater.argoproj.io \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$UPDATER_SA"
~~~

Đổi namespace và tên ServiceAccount theo bản cài đặt. Người chạy các lệnh impersonation cũng cần quyền phù hợp; lỗi impersonation khác với việc ServiceAccount thiếu quyền list.

Đây mới là ví dụ kiểm tra quyền đọc. Write-back còn có yêu cầu ghi Application hoặc Git riêng. Không suy từ một lệnh `can-i list` rằng toàn bộ luồng đã được cấp quyền.

### 9.4. Applications in any namespace cần cả hai phía hỗ trợ

Tài liệu release-0.17 có giới hạn riêng đối với Application ngoài namespace control plane. Mô hình mới có watch scope và namespace selection khác, nhưng Argo CD vẫn phải được cấu hình để quản lý Application ở namespace đó.

Đối chiếu [hướng dẫn Applications in any namespace của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/) cùng yêu cầu AppProject, controller và RBAC. Bật khả năng ở updater không tự bật khả năng ở Argo CD.

Trong kiến trúc nhiều cluster, CR cần nằm cùng cluster quản lý Application theo mô hình controller hiện hành, không phải tự đặt vào cluster workload rồi mong updater ở control plane nhìn thấy.

## 10. Kiểm tra defaulting và kế thừa khi nâng lên v1.4.0 trở lên

Một thay đổi tương thích đáng chú ý nằm ở dữ liệu đã được lưu, không chỉ file manifest mới.

[Tài liệu migration mặc định tại tag v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/index.md) nêu rằng CRD v1.0.0 đến v1.3.x có thể mặc định và lưu:

~~~yaml
updateStrategy: semver
forceUpdate: false
~~~

trong các object `commonUpdateSettings` đã tồn tại nhưng bỏ trống các field đó. Giá trị ở cấp con có thể chặn việc kế thừa từ cấp cha.

### 10.1. Ví dụ ý định và dữ liệu đã lưu khác nhau

Ý định ban đầu:

~~~yaml
spec:
  commonUpdateSettings:
    updateStrategy: newest-build
  applicationRefs:
    - namePattern: catalog-dev
      images:
        - alias: catalog
          imageName: registry.example.com/team/catalog
          commonUpdateSettings:
            allowTags: 'regexp:^build-[0-9]+$'
~~~

Người viết muốn image kế thừa `newest-build`, chỉ thêm bộ lọc tag tại cấp image.

Một CR được tạo dưới schema cũ có thể đã có dữ liệu ở cấp image như sau:

~~~yaml
commonUpdateSettings:
  allowTags: 'regexp:^build-[0-9]+$'
  updateStrategy: semver
  forceUpdate: false
~~~

Lúc này cấp con không còn “bỏ trống strategy” trong dữ liệu mà controller đọc. Nó đã mang một giá trị cụ thể.

### 10.2. Nâng CRD không tự xóa dữ liệu cũ

Release v1.4.0 có thay đổi bỏ các default này ở cấp CRD, được ghi trong [release notes v1.4.0](https://github.com/argoproj-labs/argocd-image-updater/releases/tag/v1.4.0). Tuy nhiên, giá trị đã lưu trên CR cũ cần được xem xét riêng.

Hai CR có file nguồn trông giống nhau nhưng được tạo dưới schema khác nhau có thể có dữ liệu live khác nhau. Vì vậy cần đọc đối tượng thực:

~~~bash
kubectl -n argocd get imageupdater catalog-dev-updater -o yaml
~~~

So sánh các cấp global, ApplicationRef và image. Chỉ gỡ những override được xác định là mặc định ngoài ý muốn; giữ các giá trị người vận hành thực sự muốn khai báo.

Không xóa mọi `forceUpdate: false` hoặc `updateStrategy: semver` hàng loạt. Chúng có thể là lựa chọn có chủ đích của một ứng dụng.

### 10.3. Phân biệt absent với false

Trong một hệ thống có kế thừa:

~~~text
Không khai báo forceUpdate
  → có thể kế thừa từ cấp trên

Khai báo forceUpdate: false
  → có một giá trị tường minh tại cấp đó
~~~

Hai trạng thái không tương đương. Tương tự, `semver` ở image có thể chủ động ghi đè `newest-build` ở global.

Theo [tài liệu strategy tại v1.4.1](https://github.com/argoproj-labs/argocd-image-updater/blob/v1.4.1/docs/basics/update-strategies.md), các cấp cấu hình có thứ tự ưu tiên. Muốn xác nhận migration, cần kiểm tra hành vi sau khi dữ liệu live đã được chuẩn hóa theo đúng ý định.

Không mặc định một lần apply lại từ Git sẽ tự loại bỏ mọi default cũ. Cách cập nhật, field ownership và dữ liệu đang được quản lý có thể ảnh hưởng kết quả. Readback là bước cần thiết.

## 11. Xác thực manifest theo nhiều lớp

Một quy trình có thể dùng:

~~~mermaid
flowchart LR
    A[Chọn release] --> B[Đối chiếu schema và binary]
    B --> C[Kiểm tra YAML và kiểu dữ liệu]
    C --> D[Server dry-run]
    D --> E[Đọc đối tượng sau defaulting]
    E --> F[Thử controller với app lab]
    F --> G[Kiểm chứng write-back]
    G --> H[Kiểm tra Argo CD render và sync]
~~~

### 11.1. Kiểm tra cục bộ có giới hạn

Một YAML parser chỉ xác nhận cú pháp. Một validator chưa có schema của ImageUpdater có thể bỏ qua custom resource hoặc báo thiếu schema.

Nếu dùng schema offline, pin đúng file CRD/schema của release cần kiểm tra. Schema lấy từ nhánh mới hơn có thể chấp nhận field mà cluster hiện tại không hiểu.

Đừng bật tùy chọn bỏ qua mọi custom resource rồi báo “manifest đã được validate”.

### 11.2. Dùng server-side dry-run trong môi trường kiểm tra

Khi CRD đúng đã được cài trong cluster kiểm tra:

~~~bash
kubectl --context validation-cluster \
  apply --dry-run=server \
  --validate=strict \
  --filename imageupdater.yaml \
  --output=yaml
~~~

Lệnh này không lưu CR, nhưng gửi request tới API server. Nó kiểm tra trên schema và admission của cluster đó; không chạy vòng reconcile Image Updater.

[Tài liệu kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) mô tả validation strict và dry-run. Khả năng server-side field validation còn phụ thuộc API server; cần hiểu hành vi fallback của bộ công cụ đang dùng.

Không dùng `--validate=false` để “khắc phục” unknown field. Điều đó có thể làm mất dấu một cấu hình bị bỏ qua hoặc bị prune.

### 11.3. Dry-run không mô phỏng registry và Git

Một dry-run thành công chưa xác nhận:

- Controller đang watch namespace đó.
- ServiceAccount có quyền cần thiết.
- Application được selector match.
- Credential đọc được registry.
- Helm/Kustomize/plugin mapping đúng.
- Bot push được Git.
- Argo CD đọc thay đổi và triển khai được.

[Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) mô tả dry-run như request qua xử lý API mà không lưu đối tượng. Nó không thay thế một phép thử controller hoàn chỉnh.

### 11.4. Đọc lại sau apply thật trong lab

Sau khi tạo CR trong môi trường được phép, đọc lại:

~~~bash
kubectl -n argocd get imageupdater catalog-dev-updater -o yaml
~~~

Xem field có bị thay đổi do defaulting, còn tồn tại như kỳ vọng không và trạng thái controller đã quan sát đối tượng chưa. Khi lỗi liên quan kiểu hoặc field lạ, xem cả warning của lần apply, không chỉ exit code.

## 12. Bài thực hành so sánh hai mô hình khai báo

Bài tập dùng môi trường riêng, không yêu cầu cài hai controller cùng ghi lên một ứng dụng.

### 12.1. Chuẩn bị các đầu vào

Có một Application lab tên `catalog-dev` với một image đã biết, một bộ tag thử nghiệm và một repository Git riêng. Xác định trước:

~~~text
Image hiện tại: 1.4.1
Ứng viên hợp lệ mong muốn: 1.4.3
Tag ngoài phạm vi: 1.5.0
Tag prerelease: 1.4.4-rc.1
Write-back mong muốn: Git của lab
Sync ban đầu: manual
~~~

Registry và tên tag phải thực sự tồn tại nếu bạn kiểm tra hành vi registry. Không thể chứng minh lựa chọn ứng viên bằng một URL placeholder.

### 12.2. Với hệ thống legacy được giữ để thử

Đọc tài liệu đúng release, tạo Application annotations theo cấu hình của hệ thống đó và kiểm tra controller nhận đúng ứng dụng.

Không đưa CR v1.4.1 vào một cluster chỉ có controller 0.17 rồi coi lỗi không nhận Kind là lỗi image registry.

### 12.3. Với hệ thống CRD tham chiếu

1. Xác nhận binary, CRD và watch scope.
2. Kiểm tra CR trực tiếp ở phần ví dụ bằng server dry-run.
3. Tạo CR chọn đúng một Application lab.
4. Đọc lại dữ liệu live.
5. Kiểm tra ứng viên được chọn có đúng `1.4.3` không.
6. Kiểm tra commit hoặc override thực sự được ghi.
7. Render desired state và xem full image reference.
8. Chỉ sync sau khi đã review nếu bài thực hành cần chạy workload.

Giữ automated sync tắt ở lần đầu giúp phân biệt “cập nhật cấu hình” với “triển khai”. Nó không ngăn updater ghi Git, vì đó là công việc khác.

### 12.4. Thử bridge annotations như một nhánh riêng

Chuyển quyền quản lý Application lab sang một CR dùng `useAnnotations` theo quy trình của môi trường thử. Bảo đảm không có hai CR cùng xử lý ứng dụng trong thời gian chuyển đổi.

Thử nghiệm có giá trị:

- Đổi strategy trong CR nhưng giữ annotations khác.
- Quan sát cấu hình nào có hiệu lực theo chế độ bridge.
- Kiểm tra write-back method thực sự lấy từ đâu.
- Ghi lại sự khác biệt với chế độ CR trực tiếp.

Mục tiêu là hiểu nguồn cấu hình, không tạo một tổ hợp nhiều nơi ghi rồi đoán thứ tự ưu tiên.

## 13. Quy trình migration có thể review được

Một kế hoạch chuyển từ annotations sang CRD nên tạo ra các sản phẩm cụ thể:

| Bước | Kết quả cần có |
|---|---|
| Inventory | Danh sách Application, image và nơi cấu hình hiện tại |
| Chọn release | Controller, CRD, chart/manifests đã pin |
| Chuyển đổi | Bảng trước/sau của selector, mapping và policy |
| Chuẩn bị quyền | Watch scope, RBAC, Git/registry credential phù hợp |
| Kiểm tra schema | Lỗi field/kiểu/defaulting đã xử lý |
| Thử một Application | Ứng viên và write-back đúng |
| Chuyển quyền ghi | Một chủ sở hữu rõ ràng cho mỗi Application/image |
| Readback | Dữ liệu live và output render khớp ý định |
| Mở rộng | Chuyển theo nhóm, có quan sát và khả năng dừng |
| Kết thúc | Cấu hình cũ không còn gây hiểu nhầm hoặc xung đột |

Không chỉ sao lưu manifest Deployment. Cần giữ cả cấu hình updater, annotations liên quan, dữ liệu CR live, release manifests và commit write-back đã tạo, với cách lưu phù hợp khi có thông tin nhạy cảm.

Nếu Application do ApplicationSet tạo ra, chuyển annotations tại nguồn template tương ứng. Xóa annotation ở child nhưng để template cũ có thể khiến nó xuất hiện lại.

Nếu ImageUpdater CR do GitOps quản lý, cập nhật nguồn Git thay vì chỉ sửa live rồi để Argo CD khôi phục giá trị cũ.

### 13.1. Chuẩn bị rollback trước khi đổi bộ thành phần

Rollback có thể cần xem xét:

- Binary cũ có đọc được CR schema mới không?
- CR cũ có field mới mà binary cũ bỏ qua không?
- Defaulting đã làm thay đổi dữ liệu nào?
- Bot đã ghi commit nào trong thời gian nâng cấp?
- Application đang đọc override ở đâu?
- Có cần giữ nguyên desired image đã được phê duyệt không?

Đổi image controller về tag cũ không tự đảo ngược commit Git mà updater đã tạo. Hạ CRD cũng không nên được xem là thao tác tương đương với hạ Deployment.

Nếu migration gặp lỗi, khoanh vùng tác nhân ghi theo quy trình đã thiết kế và xác định desired state hiệu lực trước khi khôi phục. Không chạy đồng thời controller cũ và mới trên cùng Application để “cái nào được thì dùng”.

## 14. Các lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân cần xét | Kiểm tra tiếp theo |
|---|---|---|
| `no matches for kind ImageUpdater` | CRD chưa có, sai context hoặc sai API | Cluster, CRD và served versions |
| Unknown field `spec.namespace` | Ví dụ không khớp schema hiện tại | Tài liệu release và metadata namespace |
| Sai kiểu boolean/list | Chép nguyên chuỗi annotation sang field CR | Schema và migration mapping |
| CR được tạo nhưng không có xử lý | Watch scope, RBAC hoặc controller lệch bản | Log, args/env, ServiceAccount |
| Không match Application | Namespace, pattern hoặc label sai | Application inventory và selector |
| Sửa CR nhưng hành vi vẫn theo annotations | `useAnnotations: true` | Nguồn cấu hình được chọn |
| Global strategy không có hiệu lực | Override cấp con hoặc default cũ đã lưu | Live CR ở từng cấp |
| Field qua validation nhưng không có tác dụng | Schema mới, controller cũ hoặc đường xử lý không áp dụng | Binary và điều kiện kích hoạt |
| Bot ghi Git nhưng Argo CD vẫn cũ | Sai branch/path/revision hoặc override khác | Write-back diff và desired render |
| Đổi namespace xong lỗi forbidden | RoleBinding hoặc phạm vi quyền chưa khớp | Danh tính controller và RBAC |

Lỗi xác thực registry hoặc Git cũng có thể xuất hiện sau nâng cấp do credential source hoặc quyền đọc Secret khác. Không quy mọi lỗi sau upgrade thành lỗi semver selection; cần xem tầng nào thực sự thất bại.

Với strategy, các tên hiện hành và alias legacy cần được kiểm tra ở đúng release. Không đoán một tên mới sẽ được binary cũ hiểu, cũng không mặc định mọi alias cũ được giữ vĩnh viễn.

## 15. Báo cáo kết quả tương thích theo mức bằng chứng

Một báo cáo có thể viết:

~~~text
Reference release:
  Image Updater: <release đã chọn>
  CRD source: <tag hoặc commit>
  Argo CD: <version thực chạy>
  Kubernetes: <version thực chạy>

Configuration:
  mode: CR trực tiếp hoặc annotations bridge
  namespace: <namespace Application/CR>
  watch scope: <phạm vi đã kiểm chứng>
  write-back: <method và target>

Checks:
  schema validation: PASS/FAIL
  live readback: PASS/FAIL
  controller observation: PASS/FAIL
  Application selection: PASS/FAIL
  registry candidate selection: PASS/FAIL
  write-back: PASS/FAIL
  desired render: PASS/FAIL
  deployment/runtime: PASS/FAIL/NOT_RUN

Unconfirmed:
  <tính năng hoặc tổ hợp chưa kiểm chứng>
~~~

Không ghi “tương thích hoàn toàn” nếu mới kiểm tra một CR qua dry-run. Một phép thử thành công với Helm source đơn cũng không tự chứng minh multi-source, plugin, PR mode và mọi kiểu credential đều hoạt động.

Khi đưa cấu hình vào repository dùng chung, ghi rõ release mục tiêu bên cạnh hướng dẫn sử dụng hoặc trong hồ sơ triển khai phù hợp. Ví dụ phải đủ cụ thể để người sau biết nên kiểm tra schema nào.

Bài học đạt mục tiêu khi bạn xác định được nguồn cấu hình có hiệu lực, đối chiếu nó với binary và CRD đang chạy, rồi chứng minh một cập nhật image đi qua đúng selector, mapping và write-back. Việc chọn đúng thế hệ khai báo là điểm bắt đầu; dữ liệu live và hành vi controller mới là bằng chứng cuối cùng cho cấu hình đó.
