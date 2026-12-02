# Đánh giá SkipDryRunOnMissingResource khi phụ thuộc CRD chưa sẵn sàng

## 1. Bỏ qua một bước kiểm tra không làm dependency xuất hiện

Khi đồng bộ custom resource, Argo CD cần làm việc với một loại tài nguyên mà Kubernetes API server biết cách phục vụ. Nếu CustomResourceDefinition chưa được đăng ký, một bước kiểm tra có thể báo không tìm thấy loại resource tương ứng.

`SkipDryRunOnMissingResource=true` cho phép xử lý một trường hợp hẹp: bỏ qua dry run của resource có loại chưa được API server nhận biết trong luồng sync tương ứng. Nó không tự tạo CRD, không cài operator và không chờ toàn bộ dependency trở nên sẵn sàng.

Ví dụ, một controller sẽ tạo CRD sau khi nhận một object cấu hình khác. Argo CD có thể cần đi qua bước kiểm tra sớm trước khi loại API mới xuất hiện. Nhưng nếu đến thời điểm apply thật mà API đó vẫn chưa được phục vụ, request tạo custom resource vẫn có thể thất bại.

Bài này giúp bạn phân biệt các giai đoạn, chọn đúng phạm vi tùy chọn và kiểm chứng bằng một CRD lab đơn giản. Mục tiêu là hiểu điều kiện để custom resource được chấp nhận, thay vì thêm cờ để làm thông báo biến mất.

## 2. Phân biệt object thiếu với loại API chưa tồn tại

| Trường hợp | Ví dụ | Có phải thiếu loại resource không? |
|---|---|---|
| Deployment chưa được tạo | Không có Deployment `api` | Không, nếu API `apps/v1 Deployment` đã được cluster phục vụ |
| CRD chưa được cài | Cluster chưa biết kind `DeliveryNote` | Có thể là trường hợp thiếu loại API |
| Manifest ghi sai apiVersion | CRD có v1 nhưng CR yêu cầu v2 không được phục vụ | Là vấn đề ánh xạ API/version cần sửa |
| Tài khoản không có quyền | Forbidden khi tạo custom resource | Là authorization, không được giải quyết bằng bỏ dry run |
| CRD có nhưng webhook lỗi | Request gọi conversion/admission không thành công | Là dependency/API request khác cần điều tra |

Một resource mới chưa có live object là tình huống triển khai bình thường. Không cần thêm SkipDryRunOnMissingResource cho mọi Deployment, Service hoặc ConfigMap mới.

Trong custom resource, `apiVersion` chứa group/version; `kind` xác định loại object. Tên plural dùng trong URL và CLI do CRD định nghĩa. Kiểm tra đủ group, version, kind và scope thay vì chỉ tìm một tên CRD gần giống.

Nếu manifest viết nhầm kind, thêm skip có thể chỉ chuyển lỗi sang bước sau. Cần sửa danh tính API, không biến một lỗi nhập sai thành ngoại lệ được giữ lâu dài.

## 3. Các bước cần được tách trong một lần sync

Một cách nhìn hữu ích là:

1. Lấy nguồn và render manifest mong muốn.
2. Đối chiếu loại API, resource và các điều kiện cần thiết của luồng sync.
3. Thực hiện dry run theo cơ chế đang dùng khi phù hợp.
4. Gửi yêu cầu apply/create/update thật.
5. Theo dõi resource, controller và health/chức năng liên quan.

Các bước có thể được thực hiện với cache, strategy và thứ tự khác nhau theo phiên bản, nhưng không nên gộp chúng thành một kết quả “YAML hợp lệ”. Render thành công chưa chứng minh API tồn tại. Dry run thành công chưa chứng minh operator đã hoàn tất công việc. Apply thành công chưa chứng minh chức năng nghiệp vụ sẵn sàng.

Kubernetes có cơ chế server dry run để xử lý request mà không lưu thay đổi. Nó vẫn liên quan tới admission, validation và authorization theo quy tắc của API. Đó là một khái niệm cần phân biệt với việc Argo CD quyết định bỏ một bước dry run cho loại chưa biết. Xem [Kubernetes API Concepts: Dry-run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run).

Vì vậy, `kubectl apply --dry-run=server` là một phép thăm dò API hiện tại, không phải mô phỏng đầy đủ mọi quyết định của Argo CD trong một operation nhiều resource.

## 4. Khi CRD và CR thuộc cùng một sync

Nếu CRD cần thiết nằm trong cùng luồng sync và được Argo CD nhận diện, Argo CD có cơ chế tự bỏ dry run sớm cho custom resource tương ứng để cho phép CRD được áp dụng trước. Tài liệu nêu đây là một trong hai tình huống chính của custom resource chưa được cluster biết tới. Xem [Skip Dry Run for new custom resources types](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#skip-dry-run-for-new-custom-resources-types).

Điều này không có nghĩa cứ đặt hai file trong cùng repository là đủ. Cần xác nhận CRD thực sự có trong đầu ra manifest, source/path đã chọn đúng và operation không bỏ qua resource cần thiết.

Ví dụ, chart có thể không sinh CRD theo cấu hình đang dùng; file CRD có thể nằm ngoài overlay Kustomize; hoặc người vận hành đang chọn một operation chỉ gồm một phần resource. Phải xem target manifests và phạm vi operation thực tế.

Có thể dùng wave để thể hiện thứ tự rõ ràng, chẳng hạn CRD ở wave âm và custom resource ở wave sau. Tuy nhiên, số wave không tự sửa một CRD sai, một version không được phục vụ hoặc một webhook chưa hoạt động.

Đừng thêm tùy chọn rộng chỉ vì cả bộ cài lần đầu có một CRD mới. Trước hết xác nhận cơ chế mặc định có phù hợp với tập manifest cùng sync hay không.

## 5. Khi CRD được tạo bên ngoài Application

Một số hệ thống tạo CRD thông qua controller khác hoặc một Application nền tảng riêng. Ví dụ trong tài liệu Argo CD là Gatekeeper tạo loại constraint dựa trên ConstraintTemplate. Khi Argo CD kiểm tra custom resource, CRD tương ứng có thể chưa xuất hiện.

Trường hợp này cần trả lời một chuỗi câu hỏi:

- Thành phần nào chịu trách nhiệm tạo CRD?
- Nó đã được triển khai và có quyền cần thiết chưa?
- Loại API/version sẽ được phục vụ khi nào, dựa trên bằng chứng gì?
- Thời điểm apply custom resource có được điều phối hay chỉ là một cuộc đua?
- Nếu dependency không xuất hiện, operation sẽ kết thúc hoặc được retry theo cách nào?

Skip dry run có thể là một phần của thiết kế bootstrap, nhưng không thay thế những câu trả lời đó. Nếu CRD không được tạo bởi bất cứ thành phần nào, skip chỉ khiến request lỗi ở thời điểm khác.

Đối với hai Application riêng, wave trong Application chứa CR không tạo ra một thứ tự toàn cục giữa hai controller Application. Cần một luồng bootstrap có kiểm tra readiness phù hợp hoặc triển khai từng giai đoạn theo quy trình.

Nếu dependency vốn có thể được cài và xác nhận trước, cách đó thường giúp đầu vào rõ hơn cho lần sync CR. Việc dùng tùy chọn phải có lý do cụ thể, không chỉ vì hệ thống có operator.

## 6. Cấu hình theo resource hoặc theo Application

Phạm vi hẹp trên custom resource:

```yaml
apiVersion: lessons.example.com/v1alpha1
kind: DeliveryNote
metadata:
  name: demo
  namespace: crd-lab
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
spec:
  message: example-only
```

Hoặc cấu hình ở Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - SkipDryRunOnMissingResource=true
```

Đoạn thứ hai chỉ là phần cấu hình, không phải Application đầy đủ. Tùy chọn ở cấp Application ảnh hưởng rộng tới những resource gặp trường hợp thiếu loại trong phạm vi đó. Khi chỉ có một loại CR cần ngoại lệ, annotation theo resource giúp ý định dễ review hơn.

Nếu đã có nhiều sync option trong annotation, khai báo theo cú pháp nối được phiên bản hỗ trợ và giữ đúng các lựa chọn hiện có. Không ghi đè cả annotation để thêm một tùy chọn rồi vô tình bỏ chính sách prune hoặc apply khác.

Với ApplicationSet hoặc Application được quản lý từ Git, sửa đúng nguồn có thẩm quyền rồi xác nhận cấu hình live. Một thay đổi tạm trên object sinh ra có thể không được giữ sau reconcile.

Tùy chọn chỉ thay đổi một phần luồng đồng bộ. Nó không cấp thêm quyền tạo CRD, không đổi AppProject và không tạo namespace đích.

## 7. Điều kiện hẹp của nhánh bỏ dry run

Trong mã nguồn gitops-engine đi cùng Argo CD v3.6.3, khi discovery trả NotFound, task có thể được đánh dấu bỏ dry run nếu tùy chọn tương ứng bật hoặc CRD được nhận diện trong sync. Những lỗi discovery khác đi theo nhánh xử lý lỗi. Xem [sync_context.go tại v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/sync/sync_context.go).

Điểm cần rút ra là không dùng SkipDryRunOnMissingResource như cờ “bỏ mọi kiểm tra”. Forbidden, API không truy cập được, lỗi TLS hoặc một policy từ chối request không trở thành hợp lệ chỉ vì cờ này tồn tại.

Khi CRD đã hiện diện và loại API được biết, tài liệu mô tả dry run vẫn được thực hiện. Vì vậy, annotation có thể vẫn nằm trên resource nhưng không có nghĩa mọi lần sync tương lai đều bỏ dry run.

Nếu cần chẩn đoán, ghi lại lỗi ở giai đoạn nào và loại API có được discovery nhận biết tại thời điểm đó hay chưa. Chỉ tìm chuỗi “resource not found” mà không xem ngữ cảnh có thể nhầm loại chưa tồn tại với object tên cụ thể chưa tồn tại.

## 8. CRD có mặt khác với hệ thống đã sẵn sàng

Các lớp sẵn sàng cần phân biệt:

| Lớp | Bằng chứng ví dụ |
|---|---|
| CRD đã được lưu | Có object CustomResourceDefinition đúng tên |
| API được đăng ký | Condition Established và discovery thấy group/version/resource |
| Version đúng được phục vụ | CRD có version yêu cầu với served phù hợp |
| Webhook dùng được nếu có | Service/endpoints/certificate và request liên quan hoạt động |
| Controller/operator hoạt động | Deployment/Pod/controller có trạng thái phù hợp |
| Custom resource được xử lý xong | Status/conditions theo hợp đồng của controller |
| Chức năng nghiệp vụ đạt | Kiểm tra thực tế của dịch vụ liên quan |

Kubernetes lưu ý rằng endpoint mới có thể cần thời gian xuất hiện sau khi tạo CRD; quan sát discovery là cách xác nhận loại API đã sẵn sàng để sử dụng. Xem [Extend the Kubernetes API with CRDs](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/).

Một CRD chỉ định nghĩa API và schema; không tự tạo logic reconcile của một operator tùy ý. Trong lab không có operator ở phần sau, việc tạo CR thành công chỉ chứng minh API đã chấp nhận object, không chứng minh có workload nghiệp vụ được triển khai.

Nếu custom health được dùng làm điều kiện wave, phải xác định nó phản ánh contract nào. Một trạng thái Healthy tổng hợp không nên được diễn giải vượt quá các kiểm tra đã thực sự triển khai.

## 9. Waves, readiness gate và retry có vai trò khác nhau

Có thể thể hiện thứ tự trong cùng Application:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-wave: "-1"
```

Đặt đoạn annotation phù hợp trên CRD hoặc resource nền tảng, rồi cho CR nằm ở wave sau. Argo CD sắp thứ tự theo phase/wave và các quy tắc liên quan; cơ chế được mô tả trong [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Nhưng wave không phải điều kiện “mọi dependency bên ngoài đã sẵn sàng”. Nếu một controller mới bắt đầu chạy rồi cần thêm thời gian tạo CRD, phải xác định tín hiệu chờ đúng: API discovery, condition của cấu hình tạo CRD hoặc kiểm tra khác được thiết kế.

Một hook kiểm tra readiness phải có timeout, quyền và tiêu chí rõ ràng. Nếu dùng selective sync, nhớ rằng hooks không chạy theo luồng chọn lọc; không dựa vào một gate sẽ bị bỏ qua trong operation thực tế.

Retry có thể giúp khi dependency xuất hiện trễ, nhưng phải hữu hạn và có khả năng quan sát. Nó không thay thế một thành phần cài CRD bị thiếu hoặc manifest sai apiVersion.

Đặt một khoảng sleep cố định rồi hy vọng đủ lâu không chứng minh readiness. Trong một hệ thống nhiều cluster, thời gian khởi tạo có thể khác nhau và thất bại cần thông báo rõ.

## 10. Không nhầm với Validate=false hoặc server-side apply

| Tùy chọn/cơ chế | Vấn đề nó liên quan |
|---|---|
| SkipDryRunOnMissingResource | Ngoại lệ dry run khi loại resource chưa được biết trong luồng phù hợp |
| Validate=false | Điều chỉnh validation của công cụ apply theo tùy chọn Argo CD |
| ServerSideApply=true | Cách API server xử lý ý định apply và field management |
| Retry/backoff | Cách thử lại operation khi có lỗi |
| Custom health | Cách đánh giá trạng thái resource sau khi quan sát được |

Không thêm tất cả các lựa chọn vào một Application chỉ vì một CR chưa tạo được. Mỗi lựa chọn cần gắn với nguyên nhân đã xác minh.

Nếu API đã tồn tại nhưng schema yêu cầu `spec.message` là string, gửi một số nguyên có thể bị từ chối. Skip dry run không sửa kiểu dữ liệu đó. Nếu conversion webhook không hoạt động, phải xử lý webhook. Nếu Argo CD thiếu quyền, phải xử lý authorization đúng phạm vi.

Tương tự, chuyển sang SSA không tạo loại API còn thiếu. Nó thay đổi chiến lược apply và có các vấn đề ownership riêng cần đánh giá.

Một cấu hình đơn giản và có giải thích dễ vận hành hơn một nhóm cờ che lấp giai đoạn lỗi. Giữ lại những kiểm tra còn hữu ích để lỗi được phát hiện trước khi tạo thêm tác động.

## 11. Bài thực hành: thiếu CRD vẫn khiến apply thật thất bại

### Phạm vi và điều kiện chuẩn bị

Dùng cluster lab riêng có quyền tạo một CRD mới dành cho bài. Namespace `crd-lab` đã tồn tại. Application `crd-lab` đã tạo, trỏ tới thư mục Git `labs/crd-missing`, destination đúng cluster/namespace, dùng đồng bộ thủ công và không cấu hình retry tự động cho lượt thử.

Argo CD context `lab-argocd` và Kubernetes context `lab-cluster` là tên minh họa. Thay bằng context thật đã xác nhận. CRD là tài nguyên cấp cluster; dù CR trong bài có scope namespaced, CRD vẫn ảnh hưởng API toàn cluster.

Xác nhận CRD `deliverynotes.lessons.example.com` chưa tồn tại và không thuộc bất kỳ bộ cài nào của môi trường. Nếu đã có resource cùng tên không thuộc lượt thử, dùng group/kind lab mới nhất quán thay vì xóa hoặc ghi đè CRD đó.

Bài không cài operator, không tạo Pod và không có dịch vụ bên ngoài. Không xóa CRD dùng chung để tạo tình huống thiếu dependency.

### Bước 1: chỉ đưa CR vào nguồn

Trong thư mục nguồn Application, tạo `delivery-note.yaml`:

```yaml
apiVersion: lessons.example.com/v1alpha1
kind: DeliveryNote
metadata:
  name: example
  namespace: crd-lab
spec:
  message: hello-from-git
```

Commit/push A. Xem target manifest và thông tin Application. Thử sync theo luồng của môi trường và đọc lỗi/conditions/operation:

```sh
argocd app get crd-lab --argocd-context lab-argocd --refresh
argocd app manifests crd-lab --argocd-context lab-argocd
argocd app sync crd-lab --argocd-context lab-argocd
argocd app get crd-lab --argocd-context lab-argocd --show-operation
```

Kỳ vọng chưa tạo được CR vì cluster chưa phục vụ loại API. Giai đoạn hiển thị lỗi có thể khác theo phiên bản, cache và strategy; ghi nhận thông báo thực tế, không chỉ một phase giả định.

### Bước 2: thêm ngoại lệ theo resource nhưng chưa cài CRD

Thêm annotation vào manifest CR:

```yaml
metadata:
  name: example
  namespace: crd-lab
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
```

Giữ các field apiVersion, kind và spec, commit/push B. Refresh, kiểm tra target đã có annotation rồi sync lại khi operation trước đã kết thúc.

Quan sát kết quả. Tùy chọn có thể cho luồng đi qua bước dry run thiếu loại theo cơ chế đã mô tả, nhưng không có CRD nào được tạo bởi thao tác này. Nếu request apply thật được thực hiện khi endpoint vẫn thiếu, nó vẫn không thể tạo custom resource.

Đây là điểm chính của thử nghiệm: không dùng việc vượt qua một bước kiểm tra làm bằng chứng dependency đã được giải quyết. Nếu lỗi vẫn xuất hiện ở giai đoạn sớm, kiểm tra đúng phiên bản và cơ chế discovery/so sánh; không thêm các cờ khác để ép kết quả theo mô tả.

### Bước 3: tạo CRD lab theo một bước quản trị riêng

Tạo file cục bộ `deliverynote-crd.yaml`, đặt ngoài thư mục nguồn Application đang chứa CR:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: deliverynotes.lessons.example.com
spec:
  group: lessons.example.com
  scope: Namespaced
  names:
    plural: deliverynotes
    singular: deliverynote
    kind: DeliveryNote
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - message
              properties:
                message:
                  type: string
```

Trong lượt lab được phép quản lý CRD này, apply rồi chờ điều kiện:

```sh
kubectl --context lab-cluster apply -f deliverynote-crd.yaml
kubectl --context lab-cluster wait --for=condition=Established --timeout=60s crd/deliverynotes.lessons.example.com
kubectl --context lab-cluster api-resources --api-group=lessons.example.com
```

Kiểm tra discovery thấy `deliverynotes`, version/scope/kind đúng. Nếu chờ hết hạn hoặc discovery chưa có loại mong muốn, điều tra CRD và API server trước khi gửi thêm operation.

Bước này cố ý quản lý CRD bên ngoài Application chứa CR để minh họa dependency nền tảng. Không đổi quyền sở hữu CRD sang Application khác giữa bài mà chưa có kế hoạch.

### Bước 4: đồng bộ lại sau khi API đã sẵn sàng

Khi CRD Established và discovery đã nhận loại, refresh rồi sync Application:

```sh
argocd app get crd-lab --argocd-context lab-argocd --refresh
argocd app sync crd-lab --argocd-context lab-argocd
argocd app get crd-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n crd-lab get deliverynotes.lessons.example.com example -o yaml
```

Kỳ vọng CR được tạo với `spec.message: hello-from-git`. Kiểm tra revision operation thực tế và namespace của object, không chỉ việc lệnh Sync trả về thành công.

Annotation skip vẫn có thể còn trong manifest, nhưng khi loại API đã biết thì cơ chế bình thường vẫn có thể dry run theo tài liệu. Điều kiện đã thay đổi ở đây là API tồn tại; không phải annotation tự cài được CRD.

### Bước 5: kiểm tra schema bằng server dry run riêng

Tạo file cục bộ `invalid-delivery-note.yaml` ngoài nguồn Git:

```yaml
apiVersion: lessons.example.com/v1alpha1
kind: DeliveryNote
metadata:
  name: invalid-example
  namespace: crd-lab
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
spec:
  message: 123
```

Thăm dò bằng:

```sh
kubectl --context lab-cluster apply --dry-run=server -f invalid-delivery-note.yaml
```

Kỳ vọng lỗi kiểu dữ liệu vì schema yêu cầu string. Request dry run không tạo object `invalid-example`. Annotation Argo CD nằm trong metadata không ra lệnh cho kubectl bỏ validation hoặc làm API server chấp nhận dữ liệu sai.

Nếu muốn kiểm chứng riêng trong Argo CD, thiết kế một lượt có thay đổi nguồn và operation rõ ràng; không suy luận rằng lệnh kubectl đã đi qua toàn bộ cùng pipeline như Argo CD. Bài hiện tại chỉ dùng phép thăm dò schema không lưu dữ liệu.

### Bước 6: kết luận đúng phạm vi

| Giai đoạn | Điều đã thay đổi | Điều quan sát được |
|---|---|---|
| A | Chỉ có CR, chưa có CRD | Không thể tạo object của loại chưa được phục vụ |
| B | Thêm annotation skip | Không tự tạo API còn thiếu |
| Sau bước quản trị | CRD được tạo và discovery đã nhận | Apply CR có điều kiện cần để hoạt động |
| Thăm dò schema | Gửi message sai kiểu qua dry run | API vẫn kiểm tra kiểu dữ liệu |

Không có operator trong lab, nên kết quả cuối chỉ chứng minh CR đã được API lưu đúng schema. Không có workload hoặc hệ thống phân phối ứng dụng nào được tạo từ CR giả định này.

Bài không yêu cầu xóa CRD. Xóa một CRD sẽ gỡ endpoint và có thể xóa toàn bộ custom object của loại đó; tạo lại CRD không khôi phục các object đã bị xóa. Chỉ dọn môi trường bằng quy trình đã xác định đúng phạm vi và dữ liệu của lượt lab.

## 12. Biến thể: CRD và CR cùng một Application

Để kiểm chứng cơ chế nhận diện CRD cùng sync, dùng một lượt lab riêng với group/kind chưa được đăng ký. Đưa CRD thật và CR tương ứng vào cùng đầu ra nguồn, giữ custom resource không có annotation skip ban đầu.

Có thể đặt CRD ở wave `-1`, CR ở wave `0`. Kiểm tra target manifests chứa cả hai, source/version đúng và Application có quyền cần thiết. Sau sync, xác minh CRD, discovery, CR và operation.

Đây là một thử nghiệm khác với bài chính. Không xóa CRD của phần trước để tạo lại điều kiện thiếu loại nếu đã có resource khác đang sử dụng nó. Không dùng kết quả khi CRD đã tồn tại từ trước để kết luận đã kiểm thử đúng nhánh bootstrap.

Nếu trong bộ cài thật CRD được một controller sinh ra động, không chép một CRD thủ công vào Application chỉ để giống biến thể này. Phải tuân theo nơi quản lý và cơ chế nâng cấp CRD của hệ thống đó.

## 13. Chẩn đoán theo bằng chứng

Các lệnh quan sát thường hữu ích:

```sh
kubectl --context lab-cluster get crd deliverynotes.lessons.example.com -o yaml
kubectl --context lab-cluster api-resources --api-group=lessons.example.com
argocd app get crd-lab --argocd-context lab-argocd --show-operation
argocd app get crd-lab --argocd-context lab-argocd -o yaml
```

| Thông báo/hiện tượng | Câu hỏi cần trả lời |
|---|---|
| No matches for kind hoặc requested resource không tồn tại | Group/version/kind đúng không, API đã được discovery thấy chưa? |
| CRD có nhưng CR vẫn không tạo được | Served version, scope, schema, webhook và quyền có đúng không? |
| Forbidden | Ai gửi request, verb/resource/namespace nào bị từ chối? |
| Conversion/admission webhook lỗi | Service, endpoint, certificate và controller nền tảng có hoạt động không? |
| Sync qua được rồi resource chưa sẵn sàng | Operator có tồn tại không, contract status/conditions là gì? |
| Chờ/retry kéo dài | Thành phần nào thực sự sẽ tạo dependency, có giới hạn và cảnh báo không? |

Đừng hard refresh liên tục rồi coi đó là sửa lỗi. Nếu cache chưa nhận API mới, cập nhật quan sát có thể cần thiết, nhưng trước hết phải xác nhận API server thực sự phục vụ loại và controller có quyền truy cập.

Cũng không xóa CRD rồi cài lại để xử lý lỗi discovery khi chưa hiểu dữ liệu hiện có. CRD là một ranh giới API cấp cluster, không phải cache tạm có thể dọn tùy ý.

## 14. Ghi nhận lý do giữ tùy chọn

Nếu dùng SkipDryRunOnMissingResource lâu dài, ghi rõ resource nào cần nó, thành phần tạo CRD, điều kiện readiness và hành vi khi dependency không xuất hiện. Một annotation không có lý do dễ bị sao chép sang những Application không cần thiết.

Review lại sau khi cấu trúc bootstrap hoặc operator thay đổi. Có thể một ngoại lệ từng cần nay không còn phù hợp, hoặc dependency đã chuyển sang một Application nền tảng riêng cần gate khác.

Biên bản triển khai nên phân biệt “dry run được bỏ qua vì loại chưa biết”, “apply thật đã thành công” và “controller đã hoàn tất xử lý”. Ba câu này mô tả ba mức bằng chứng khác nhau.

Nếu lỗi xảy ra sau khi một số resource đã được áp dụng, kiểm tra trạng thái thật trước khi retry. Một lần sync thất bại không tự đưa tất cả resource về trạng thái trước đó.

## 15. Câu hỏi tự kiểm tra

1. Một Deployment mới chưa có live object có cần SkipDryRunOnMissingResource chỉ vì nó chưa được tạo không?
2. Tại sao CRD nằm trong repository nhưng không có trong output của overlay chưa giúp được lần sync CR?
3. Tùy chọn skip có tự tạo CRD hoặc chờ operator ready không?
4. Khi CRD đã có, vì sao vẫn cần kiểm tra served version, scope và webhook?
5. Wave cao hơn có tự tạo dependency giữa hai Application riêng không?
6. `Validate=false` và SkipDryRunOnMissingResource giải quyết hai vấn đề nào khác nhau?
7. Bài lab không có operator; tạo được DeliveryNote chứng minh điều gì và chưa chứng minh điều gì?
8. Vì sao không nên xóa CRD để làm một lỗi discovery biến mất?

Dùng tùy chọn này đúng cách nghĩa là hiểu bước nào được bỏ qua và bằng chứng nào vẫn phải có trước khi apply thật. Một luồng bootstrap có thể giải thích được dependency, quyền, readiness và kết quả sẽ dễ chẩn đoán hơn việc chỉ thêm ngoại lệ vào mọi custom resource.