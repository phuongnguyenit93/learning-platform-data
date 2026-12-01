# Viết health customization hoặc resource action theo nhu cầu vận hành

Một custom resource có thể đã được áp dụng đúng từ Git nhưng operator vẫn chưa xử lý xong. Ngược lại, một nút retry có thể trả thành công ở API trong khi tác vụ phía operator thất bại sau đó. Health customization và resource action giải quyết hai nhu cầu khác nhau: diễn giải trạng thái và thực hiện một thao tác có giới hạn.

Trong module **DEVOPS_ARGO_CD**, Git giữ trạng thái mong muốn, Argo CD render, đồng bộ và phát hiện drift với Kubernetes. Các tiện ích mở rộng cần bổ sung khả năng quan sát/vận hành mà vẫn làm rõ nguồn sự thật, quyền thay đổi và đường phục hồi. Bài học triển khai cả hai cơ chế trên một ví dụ tự chứa, với hợp đồng CRD giả định được ghi rõ trước khi viết Lua.

Ví dụ dùng `delivery.example.com/v1alpha1`, kind `Delivery`. Đây là API minh họa, không phải CRD có sẵn trong Argo CD. Bài không cài CRD, operator, cập nhật ConfigMap hoặc gọi action trên cluster thật. Muốn chạy end-to-end cần có controller thực hiện đúng hợp đồng bên dưới; fixture chỉ kiểm tra cách diễn giải và biến đổi object.

## 1. Chọn đúng cơ chế cho vấn đề

| Nhu cầu | Cơ chế phù hợp | Kết quả cần kiểm chứng |
|---|---|---|
| Diễn giải Ready/Failed của operator | Health customization | Trạng thái Argo CD phản ánh bằng chứng mới nhất |
| Gửi yêu cầu reconcile một resource | Resource action | Field yêu cầu được đổi đúng và controller xử lý |
| Đổi cấu hình lâu dài, như replica hoặc suspend | Thay đổi Git theo quy trình | Desired state mới được review và đồng bộ |
| Chạy logic sinh manifests | Native renderer hoặc CMP phù hợp | Desired manifests được tạo đúng |
| Kiểm tra giao dịch nghiệp vụ từ ngoài cluster | Monitoring/synthetic test | SLO và hành vi thực tế được quan sát |

Health script nên là một phép diễn giải object, không tự sửa spec, gọi API hoặc thực hiện khôi phục. Action là một thay đổi có tác dụng vận hành; tên nút hiển thị không thay được hợp đồng tác động cụ thể.

Sync và health cần được đọc riêng. Synced nói về tương quan desired/live theo các rule so sánh hiệu lực; Healthy phản ánh phép đánh giá trạng thái. Hai giá trị đó không tự chứng minh giao dịch người dùng đang thành công hoặc mọi dependency bên ngoài đều hoạt động.

```mermaid
flowchart LR
    G[Desired state trong Git] --> S[Argo CD đồng bộ]
    S --> O[Resource trên Kubernetes]
    O --> C[Operator reconcile]
    C --> T[Status và conditions]
    T --> H[Health Lua diễn giải]
    U[Người vận hành có quyền] --> A[Resource action]
    A --> R[Đổi field yêu cầu đã định nghĩa]
    R --> O
```

Nếu vấn đề là operator không xuất đủ thông tin trạng thái, một script luôn trả Healthy chỉ che thiếu sót. Cần bổ sung hợp đồng status của operator hoặc giữ trạng thái chờ có thông điệp rõ ràng và cảnh báo quá hạn bên ngoài.

## 2. Định nghĩa hợp đồng Delivery trước khi viết Lua

Trong lab, chủ sở hữu controller xác nhận hợp đồng sau:

- API hỗ trợ trong ví dụ là delivery.example.com/v1alpha1; phiên bản khác cần được đánh giá riêng.
- spec.suspend là boolean; khi true, tài nguyên được chủ động tạm dừng.
- status.observedGeneration là số nguyên, mô tả generation mà tập conditions hiện tại đánh giá.
- Ready=True nghĩa là lần xử lý tương ứng đã hoàn tất thành công; Ready=False hoặc Unknown chưa đủ để kết luận lỗi vĩnh viễn.
- Failed=True biểu thị thất bại đã được controller phân loại cho lần xử lý hiện tại; nó ưu tiên hơn Ready=True nếu cả hai xuất hiện.
- Mỗi loại condition Ready/Failed xuất hiện nhiều nhất một lần. Giá trị status của condition là chuỗi True, False hoặc Unknown, không phải YAML boolean.
- Annotation ops.example.com/reconcile-request là một bộ đếm nguyên dạng chuỗi, do đường vận hành quản lý; tăng số sẽ yêu cầu một lần xử lý mới.
- status.lastHandledRequest bằng chuỗi yêu cầu chỉ khi controller đã xuất kết quả hoàn tất của yêu cầu ấy, gồm cả trường hợp thành công hoặc thất bại.
- Controller khử trùng lặp cùng một request token. Giá trị token mới được coi là yêu cầu mới, không phải bằng chứng tác vụ đã thành công.

Label ops.example.com/allow-reconcile-action="true" cho biết resource được đưa vào phạm vi lab của action. Label là điều kiện kỹ thuật do script kiểm tra, không phải một cơ chế xác thực người gọi.

Một fixture đã sẵn sàng:

```yaml
apiVersion: delivery.example.com/v1alpha1
kind: Delivery
metadata:
  name: sample
  namespace: team-a
  generation: 4
  labels:
    ops.example.com/allow-reconcile-action: "true"
  annotations:
    ops.example.com/reconcile-request: "7"
spec:
  suspend: false
status:
  observedGeneration: 4
  lastHandledRequest: "7"
  conditions:
    - type: Ready
      status: "True"
    - type: Failed
      status: "False"
```

Đây là snapshot để kiểm thử, có cả metadata/status do Kubernetes/controller quản lý. Không đưa nguyên snapshot này vào Git làm desired manifest rồi yêu cầu Argo CD ghi status. Khi triển khai thật, nguồn Git chỉ giữ các trường cấu hình thuộc quyền của nó.

Đặc biệt, annotation đổi không nhất thiết làm metadata.generation tăng. Vì vậy chỉ kiểm tra observedGeneration có thể vẫn thấy Ready cũ sau khi bấm reconcile. Lab thêm lastHandledRequest để nhận diện kết quả thuộc request nào. Nếu operator thật dùng timestamp, condition-level observedGeneration hoặc trường khác, phải điều chỉnh theo ngữ nghĩa thực của operator đó.

Không dùng mẫu Delivery để suy ra mọi CRD đều có Ready, Failed hoặc lastHandledRequest. Đây là các lựa chọn riêng của ví dụ; nguồn tham chiếu cho hệ thống thực phải là schema, tài liệu và code controller đang chạy.

## 3. Xây dựng bảng quyết định health

Quy tắc lab được áp dụng theo thứ tự sau:

| Bằng chứng | Health được chọn | Lý do |
|---|---|---|
| API version ngoài hợp đồng | Degraded | Customization chưa hỗ trợ schema đó |
| Có deletionTimestamp | Progressing | Tài nguyên đang được xóa, chưa được tuyên bố sẵn sàng |
| spec.suspend=true | Suspended | Chủ động dừng xử lý |
| Chưa có status | Progressing | Chờ controller xuất kết quả |
| Thiếu observedGeneration hoặc khác generation | Progressing | Chưa có bằng chứng cho cấu hình hiện tại |
| Có request nhưng chưa được lastHandledRequest xác nhận | Progressing | Chưa có kết quả hoàn tất cho request ấy |
| Conditions sai hợp đồng hoặc trùng loại cần đọc | Degraded | Không thể tin phép diễn giải hiện tại |
| Failed=True của tập kết quả hiện tại | Degraded | Controller đã báo thất bại |
| Ready=True của tập kết quả hiện tại | Healthy | Đủ bằng chứng sẵn sàng theo hợp đồng |
| Ready=False/Unknown hoặc chưa có Ready | Progressing | Chờ kết quả tiếp theo |

Thứ tự là quyết định vận hành có chủ đích. Ví dụ Ready=True từ generation 3 không được dùng để làm resource generation 4 xanh. Failed=True cũ cũng không nên làm hỏng kết luận cho cấu hình mới khi operator chưa xử lý xong; script chờ độ mới trước khi đọc kết quả.

Việc coi condition lỗi định dạng là Degraded giúp người vận hành thấy hợp đồng đã bị phá vỡ. Nó khác với một tài nguyên Missing vì không tồn tại. Không tự tạo một trạng thái mới như Warning rồi mong Argo CD hiểu ý nghĩa của nó.

Thông điệp trong lab là chuỗi cố định, không nối nội dung status.message tùy ý vào UI. Thực tế, message của controller có thể chứa URL nội bộ, request payload hoặc thông tin nhạy cảm; cần chính sách làm sạch trước khi hiển thị.

Đừng dùng thời gian hiện tại để biến resource thành Healthy sau một khoảng chờ. Hết thời gian mà chưa có bằng chứng nên dẫn tới cảnh báo/điều tra, không thay thế kết quả xử lý của controller.

## 4. Cấu hình health Lua có kiểm tra dữ liệu thiếu và độ mới

Các phần sau là các entry bổ sung vào ConfigMap argocd-cm do hệ thống cài Argo CD quản lý. Ghép chúng bằng Helm/Kustomize/operator theo cách cài thực tế, không thay toàn bộ ConfigMap bằng một ví dụ rút gọn.

Argo CD nhận customization theo group/kind; API version không nằm trong tên key. Vì vậy script có guard apiVersion để tránh áp cùng logic cho một version chưa được hỗ trợ. Cơ chế key, biến obj và kết quả health được mô tả trong [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.customizations.health.delivery.example.com_Delivery: |
    local hs = {status = "Progressing", message = "Waiting for controller status"}
    if obj.apiVersion ~= "delivery.example.com/v1alpha1" then
      return {status = "Degraded", message = "Unsupported Delivery API version"}
    end

    local meta = obj.metadata or {}
    local spec = obj.spec or {}
    if meta.deletionTimestamp ~= nil then
      return {status = "Progressing", message = "Delivery is being deleted"}
    end
    if spec.suspend == true then
      return {status = "Suspended", message = "Delivery is suspended"}
    end
    if obj.status == nil then
      return hs
    end
    if type(obj.status) ~= "table" then
      return {status = "Degraded", message = "Invalid status contract"}
    end

    local state = obj.status
    if type(meta.generation) ~= "number" or
       type(state.observedGeneration) ~= "number" then
      return {status = "Progressing", message = "Waiting for observedGeneration"}
    end
    if state.observedGeneration ~= meta.generation then
      return {status = "Progressing", message = "Waiting for current generation"}
    end

    local annotations = meta.annotations or {}
    local request = annotations["ops.example.com/reconcile-request"]
    if request ~= nil and state.lastHandledRequest ~= request then
      return {status = "Progressing", message = "Waiting for reconcile request acknowledgement"}
    end
    if state.conditions == nil then
      return {status = "Progressing", message = "Waiting for Ready condition"}
    end
    if type(state.conditions) ~= "table" then
      return {status = "Degraded", message = "Invalid conditions contract"}
    end

    local ready = nil
    local failed = nil
    for _, condition in ipairs(state.conditions) do
      if type(condition) ~= "table" then
        return {status = "Degraded", message = "Invalid conditions contract"}
      end
      if condition.type == "Ready" or condition.type == "Failed" then
        if condition.status ~= "True" and condition.status ~= "False" and
           condition.status ~= "Unknown" then
          return {status = "Degraded", message = "Invalid condition status"}
        end
        if condition.type == "Ready" then
          if ready ~= nil then
            return {status = "Degraded", message = "Duplicate Ready condition"}
          end
          ready = condition.status
        else
          if failed ~= nil then
            return {status = "Degraded", message = "Duplicate Failed condition"}
          end
          failed = condition.status
        end
      end
    end
    if failed == "True" then
      return {status = "Degraded", message = "Controller reported failure"}
    end
    if ready == "True" then
      return {status = "Healthy", message = "Current generation is ready"}
    end
    if ready == nil then
      return {status = "Progressing", message = "Waiting for Ready condition"}
    end
    return {status = "Progressing", message = "Waiting for Ready=True"}
```

Lab giả định Kubernetes/controller đã bảo đảm kiểu metadata, spec và cấu trúc condition list theo schema. Các guard xử lý trường chưa xuất hiện và một số vi phạm quan trọng; đây không phải bộ xác thực thay thế CRD schema hoặc admission.

Không bật useOpenLibs chỉ để viết các so sánh và vòng lặp này. Cần thử đúng môi trường Lua của release Argo CD đang dùng; chạy được trong Lua desktop với thư viện mở rộng chưa chứng minh script chạy được trong Argo CD. VM và cách xử lý kết quả có thể kiểm tra tại [mã Lua runtime của Argo CD](https://github.com/argoproj/argo-cd/blob/stable/util/lua/lua.go).

Khi resource đang xóa, cách Argo CD điều chỉnh health/message còn phụ thuộc release và finalizer. Script trên chỉ trả trạng thái chờ, không dựa vào các field mở rộng về deletion của một release mới. Không xóa finalizer hoặc sửa status trong health script để làm hết cảnh báo.

## 5. Kiểm thử health bằng fixture có kết quả mong đợi

Giữ source Lua cùng fixture trong repo quản lý customization, với version controller và Argo CD được ghi nhận. Một bộ case tối thiểu cho hợp đồng lab:

| Case | Thay đổi từ fixture sẵn sàng | Kết quả mong đợi |
|---|---|---|
| healthy | Không đổi | Healthy / Current generation is ready |
| no-status | Bỏ toàn bộ status | Progressing / Waiting for controller status |
| stale-generation | observedGeneration=3, generation=4 | Progressing / Waiting for current generation |
| request-pending | Annotation="8", lastHandledRequest="7" | Progressing / Waiting for reconcile request acknowledgement |
| suspended | spec.suspend=true | Suspended / Delivery is suspended |
| failed | Failed="True", Ready="True" | Degraded / Controller reported failure |
| reconciling | Ready="False", Failed="False" | Progressing / Waiting for Ready=True |
| unknown | Ready="Unknown", Failed="False" | Progressing / Waiting for Ready=True |
| missing-ready | Bỏ condition Ready | Progressing / Waiting for Ready condition |
| malformed | Ready.status là boolean true | Degraded / Invalid condition status |
| duplicate-ready | Thêm condition Ready thứ hai | Degraded / Duplicate Ready condition |
| deleting | Có deletionTimestamp | Script trả Progressing; kiểm tra thêm kết quả tích hợp theo release |
| unsupported-version | apiVersion đổi sang v1beta1 | Degraded / Unsupported Delivery API version |

Tạo mỗi case thành một file hoàn chỉnh bằng fixture ở phần 2 rồi thực hiện đúng biến đổi trong bảng; không dùng nhiều YAML document như thể đó là một resource đầu vào. Với tài nguyên thật, lấy snapshot đã làm sạch từ môi trường lab và giữ đủ status để bảo toàn ngữ nghĩa.

Trong checkout Argo CD dành cho phát triển/test, source có thể đặt dưới resource_customizations/delivery.example.com/Delivery/health.lua; entry ConfigMap và file này phải chứa cùng Lua. Ví dụ phần đầu của health_test.yaml:

```yaml
tests:
  - inputPath: testdata/healthy.yaml
    healthStatus:
      status: Healthy
      message: Current generation is ready
  - inputPath: testdata/no-status.yaml
    healthStatus:
      status: Progressing
      message: Waiting for controller status
  - inputPath: testdata/stale-generation.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current generation
  - inputPath: testdata/request-pending.yaml
    healthStatus:
      status: Progressing
      message: Waiting for reconcile request acknowledgement
```

Bổ sung các case còn lại theo bảng, với expected message đúng. Đây là dữ liệu test cho harness của Argo CD, không phải một Kubernetes manifest để apply. Có thể đối chiếu cấu trúc tại [health_test.yaml của Certificate](https://github.com/argoproj/argo-cd/blob/stable/resource_customizations/cert-manager.io/Certificate/health_test.yaml).

Theo workflow phát triển tương ứng, chạy từ root checkout Argo CD đã pin release và chuẩn bị Go/dependency theo repo đó:

```bash
go test -v ./util/lua/
```

Lệnh này không tự đọc một Lua file bất kỳ ở máy người vận hành. Cần source/testdata nằm đúng chỗ mà harness release ấy sử dụng. Kiểm tra cả cấu hình thư viện của runtime production vì một số môi trường test hỗ trợ khả năng debug khác. [Các test của Lua VM](https://github.com/argoproj/argo-cd/blob/stable/util/lua/lua_test.go) giúp phân biệt lỗi script, return type và quyền thư viện.

Đừng chỉ kiểm tra case Healthy. Case trạng thái cũ và request pending mới chứng minh customization không báo thành công quá sớm. Test script thành công cũng chưa kiểm chứng operator thực hiện đúng lastHandledRequest; điều đó cần test tích hợp controller.

## 6. Thiết kế resource action như một API vận hành nhỏ

Action của lab có tên request-reconcile và chỉ đổi annotation ops.example.com/reconcile-request từ số n sang n+1. Nó giữ nguyên spec, status, identity và các annotation khác. Không tạo Job mới, không xóa resource, không sửa finalizer và không tự đặt Ready=True.

Điều kiện cho phép thực thi:

- Đúng API version lab và có metadata/spec phù hợp.
- Label cho phép action bằng chuỗi true.
- Tài nguyên không đang xóa và không suspend.
- Bộ đếm hiện có là chuỗi số nguyên chuẩn trong khoảng 0 tới 999999; nếu chưa có annotation, coi giá trị trước yêu cầu đầu là 0.
- Nếu annotation đã có, lastHandledRequest phải bằng nó, tức không còn request đang chờ.
- Bộ đếm chưa chạm trần; đến trần cần quy trình bảo trì controller, không tự reset làm trùng token cũ.

Discovery dùng các điều kiện này để bật/tắt nút. Action body kiểm tra lại trước khi tạo output, vì trạng thái có thể đã thay đổi và endpoint có thể được gọi trực tiếp. Guard trong Lua hỗ trợ vận hành, còn ranh giới cấp quyền nằm ở RBAC/admission và quyền sửa chính các field guard.

Mẫu đếm số không bảo đảm một click tương ứng đúng một tác vụ trong mọi tình huống. Hai người có thể đọc cùng token rồi cùng ghi token tiếp theo, làm hai yêu cầu được gộp; gọi lại sau khi token đã hoàn tất lại tạo yêu cầu mới. Nếu cần exactly-once, xếp hàng hoặc kiểm soát concurrency chặt, phải thiết kế controller/API giao dịch đáp ứng yêu cầu đó.

Sau timeout phía client, đọc annotation và lastHandledRequest trước khi gọi lại. Tự động retry mù có thể tạo lần xử lý mới sau khi lần trước đã hoàn tất, dù thao tác người dùng ban đầu chỉ được định thực hiện một lần.
