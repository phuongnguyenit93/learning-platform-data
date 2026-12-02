# Bổ sung health assessment cho custom resource khi cần

Custom resource có thể được đồng bộ thành công nhưng Argo CD vẫn thiếu thông tin để biết operator đã hoàn thành công việc hay chưa. Một đối tượng đã tồn tại trong Kubernetes chưa đủ chứng minh cơ sở dữ liệu đã nhận kết nối, bản phát hành đã sẵn sàng hoặc chứng chỉ đã được cấp. Custom health assessment chuyển tín hiệu do controller công bố thành trạng thái có ý nghĩa trong Argo CD.

Mục tiêu là xây dựng phép đánh giá có thể giải thích và kiểm chứng. Khi trả về `Healthy`, người vận hành phải chỉ ra được bằng chứng trong đối tượng đang đọc. Khi dữ liệu chưa đủ hoặc còn thuộc lần cấu hình trước, kết quả phải thể hiện đang chờ. Một script luôn trả về `Healthy` làm giao diện đẹp hơn nhưng loại bỏ thông tin cần thiết cho vận hành.

## 1. Xác định có cần viết health check riêng không

Trước khi thêm cấu hình, ghi nhận phiên bản Argo CD, phiên bản CRD, phiên bản operator và group/kind chính xác của resource. Kiểm tra health check đã được cung cấp trong phiên bản Argo CD đang dùng. Một script trong nhánh phát triển của dự án chưa chứng minh bản cài đặt hiện tại đã có cùng hành vi.

Các tình huống phù hợp để bổ sung hoặc điều chỉnh đánh giá gồm:

- CR chưa có health check và nhóm cần dùng trạng thái của nó để theo dõi việc triển khai.
- Health check hiện tại đọc trường status đã thay đổi sau khi operator nâng cấp.
- Phép đánh giá đang nhận trạng thái cũ là đã sẵn sàng, dù controller chưa xử lý spec mới.
- Operator có trạng thái tạm dừng hoặc lỗi kết thúc nhưng giao diện chưa thể hiện được sự khác biệt.

Nếu resource đang `Progressing` vì operator mất quyền truy cập, không tạo được Pod hoặc không kết nối được dịch vụ ngoài, sửa health check không giải quyết nguyên nhân đó. Trước hết phải xác định script đọc sai tín hiệu hay controller thực sự chưa đạt điều kiện mong muốn.

Tài liệu Argo CD khuyến nghị đọc tài liệu hoặc mã controller vì các CRD không có một định dạng status chung. Đánh giá sức khỏe của resource cũng chỉ có đối tượng đó làm đầu vào; controller phải phản ánh tình trạng tài nguyên con vào status nếu muốn dùng tín hiệu ấy. [Resource Health của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

## 2. Hiểu đường đi của thông tin

Có thể hình dung quá trình như sau:

~~~text
Git: spec mong muốn
        |
        v
Argo CD đồng bộ CustomResource
        |
        v
Operator xử lý spec và cập nhật status
        |
        v
Health script đọc obj của CustomResource
        |
        v
Trạng thái resource trong Argo CD
        |
        v
Đánh giá Application cùng các resource liên quan
~~~

Có ba trách nhiệm khác nhau:

| Thành phần | Trách nhiệm cần giữ rõ |
| --- | --- |
| Argo CD sync | Đưa cấu hình mong muốn tới Kubernetes |
| Operator | Thực hiện công việc của CR và công bố kết quả |
| Health assessment | Diễn giải bằng chứng controller đã công bố |

Script không cài operator, không tạo CRD, không gọi Helm để hoàn thành một thao tác còn thiếu và không cập nhật status thay cho controller. Nếu status không chứa thông tin về việc nhận lưu lượng, script cũng không thể suy ra điều đó chỉ từ tên resource.

Kubernetes cho phép mở rộng API bằng custom resource; khi kết hợp với custom controller, chúng tạo ra API khai báo để controller đưa hệ thống về trạng thái mong muốn. Vì thế, cần tìm hiểu cả CRD lẫn hành vi controller, không chỉ nhìn schema của một đối tượng. [Custom Resources của Kubernetes](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)

## 3. Viết hợp đồng status trước khi viết Lua

Lấy vài bản chụp thực tế của CR: vừa tạo, đang xử lý, đã sẵn sàng, lỗi cấu hình, lỗi tạm thời, tạm dừng và thay đổi spec sau khi từng sẵn sàng. Giữ nguyên toàn bộ status khi phân tích. Không chỉ giữ lại condition `Ready=True` vì phần bị bỏ có thể chứa tín hiệu đang phát hành hoặc lỗi có mức ưu tiên cao hơn.

Với mỗi trường được sử dụng, trả lời các câu hỏi sau:

| Câu hỏi | Ý nghĩa đối với phép đánh giá |
| --- | --- |
| Ai ghi trường này? | Biết controller nào chịu trách nhiệm và cần xem log ở đâu |
| Khi nào trường được cập nhật? | Phân biệt đã tiếp nhận yêu cầu với đã hoàn thành |
| Trường có thể vắng mặt không? | Xác định kết quả khi CR vừa tạo hoặc operator chưa chạy |
| Tín hiệu thuộc generation nào? | Tránh dùng kết quả của spec trước |
| `False` biểu thị đang chờ hay thất bại? | Không biến mọi giai đoạn bình thường thành `Degraded` |
| Có thể có nhiều condition cùng lúc không? | Cần thứ tự ưu tiên rõ ràng, không phụ thuộc thứ tự danh sách |
| Tạm dừng được xác nhận bằng spec hay status? | Phân biệt yêu cầu tạm dừng với controller đã thực hiện |

`Ready`, `Available`, `Synced`, `Reconciling` và `Failed` không có một cách ghép chung áp dụng cho mọi operator. Chẳng hạn, condition mang tên `Synced` có thể chỉ nói controller đã gửi cấu hình tới hệ thống ngoài; nó chưa chắc xác nhận hệ thống đó phục vụ được người dùng.

Một kết luận hữu ích thường có dạng: “Với operator phiên bản này, Ready=True chỉ được ghi khi các kiểm tra A và B hoàn tất; condition có observedGeneration để xác định spec đã được đánh giá”. Từ đó mới viết quy tắc ánh xạ sang health.

## 4. Phân biệt generation với thông tin thời gian

`metadata.generation` gắn với thế hệ cấu hình của đối tượng theo cách API đó quản lý. `observedGeneration` do controller công bố cho biết thế hệ mà kết quả đánh giá dựa vào, nếu controller thực hiện hợp đồng này.

Ví dụ:

~~~yaml
metadata:
  generation: 8
status:
  observedGeneration: 7
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 7
~~~

CR từng sẵn sàng ở generation 7. Spec hiện đã chuyển sang generation 8. Tín hiệu ở trên chưa chứng minh generation 8 sẵn sàng; một phép đánh giá phù hợp phải chờ controller cập nhật kết quả mới.

Định nghĩa `metav1.Condition` của Kubernetes mô tả `observedGeneration` trên condition là generation mà condition được thiết lập dựa trên đó. Nếu giá trị nhỏ hơn generation hiện tại thì condition đã cũ so với cấu hình hiện tại. [Định nghĩa Condition trong Kubernetes apimachinery](https://github.com/kubernetes/apimachinery/blob/master/pkg/apis/meta/v1/types.go)

Không dùng `metadata.resourceVersion` để thay thế phép so sánh này. Việc status được cập nhật có thể làm resourceVersion đổi nhưng không tự chứng minh controller đã hoàn thành spec mới. `lastTransitionTime` cũng không phải mã phiên bản cấu hình: condition có thể giữ nguyên `True` qua nhiều lần đối soát và không đổi thời điểm chuyển trạng thái.

Chỉ yêu cầu observedGeneration nếu controller thực sự cung cấp và sử dụng đúng trường đó. Thêm một điều kiện bắt buộc vào script cho CRD không bao giờ ghi trường tương ứng sẽ khiến resource chờ vô hạn. Khi API không có cách nhận biết kết quả đã cũ, cần tìm tín hiệu tương đương được operator cam kết hoặc cải thiện status của operator.

## 5. Hợp đồng minh họa cho Delivery

Phần tiếp theo dùng CR giả định `platform.example.com/Delivery` để trình bày thuật toán. Đây là mô hình phục vụ học tập, không phải một CRD có sẵn để cài bằng các ví dụ dưới đây.

Giả sử operator của nhóm công bố hợp đồng sau:

- `status.observedGeneration` bắt buộc có sau khi operator bắt đầu đánh giá cấu hình.
- Mỗi condition có `type`, `status` và `observedGeneration`; chỉ condition của generation hiện tại được dùng để kết luận.
- Mỗi loại condition xuất hiện tối đa một lần.
- `Ready=True` xác nhận các tiêu chí sẵn sàng của Delivery đã đạt.
- `Failed=True` biểu thị lỗi kết thúc cần can thiệp; nó được ưu tiên cao hơn Ready.
- `Suspended=True` xác nhận controller đã tạm dừng; nó được ưu tiên sau Failed.
- `Ready=False` hoặc `Ready=Unknown`, khi không có Failed hay Suspended hiện hành, biểu thị chưa đủ điều kiện sẵn sàng.
- Condition cũ có thể còn trong danh sách trong lúc controller cập nhật kết quả.

Đây là lựa chọn cụ thể của ví dụ. Không sao chép những ý nghĩa này sang operator khác chỉ vì cùng dùng tên `Ready` hoặc `Failed`.

Một đối tượng đã sẵn sàng theo hợp đồng:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 4
spec:
  release: catalog-2026-11
status:
  observedGeneration: 4
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 4
      reason: ChecksPassed
      message: Delivery checks passed
      lastTransitionTime: "2026-11-30T01:00:00Z"
~~~

Các trường `status: "True"` trong condition là chuỗi. Chúng khác với boolean YAML `true`. Viết và kiểm thử với đúng kiểu dữ liệu mà API thực tế trả về.

## 6. Đặt thuật toán theo thứ tự ưu tiên

Trước khi xem cú pháp cấu hình, viết logic bằng ngôn ngữ tự nhiên:

1. Mặc định là `Progressing` vì chưa có bằng chứng sẵn sàng.
2. Nếu thiếu metadata, generation hoặc status cần thiết, tiếp tục chờ với thông báo cụ thể.
3. Nếu status chưa quan sát generation hiện tại, tiếp tục chờ.
4. Lọc condition theo generation hiện tại.
5. Nếu `Failed=True` hiện hành, trả `Degraded`.
6. Nếu `Suspended=True` hiện hành, trả `Suspended`.
7. Nếu `Ready=True` hiện hành, trả `Healthy`.
8. Các trường hợp còn lại trả `Progressing` với thông điệp đang chờ.

Điểm quan trọng là đọc hết danh sách condition trước khi chọn kết luận. Nếu gặp Ready=True rồi trả Healthy ngay, script có thể bỏ qua Failed=True ở phần tử phía sau. Đổi thứ tự hai condition khi đó sẽ đổi sức khỏe của resource dù nội dung thực tế không đổi.

Quy tắc ưu tiên phải phản ánh hợp đồng operator. Ví dụ này cố ý ưu tiên lỗi để không che một mâu thuẫn Ready=True và Failed=True. Với một API khác, condition lỗi cũ có thể được giữ lại theo thiết kế; cách xử lý khi ấy phải dựa vào generation, reason và tài liệu của API đó.

## 7. Cấu hình health check trong argocd-cm

Argo CD hỗ trợ cấu hình health theo group/kind trong `argocd-cm`. Ví dụ dưới đây minh họa phần cấu hình cho Delivery, với namespace cài Argo CD là `argocd`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.customizations.health.platform.example.com_Delivery: |
    local hs = {
      status = "Progressing",
      message = "Waiting for controller status"
    }

    if obj.metadata == nil or obj.metadata.generation == nil then
      hs.message = "Waiting for resource generation"
      return hs
    end

    if obj.status == nil then
      return hs
    end

    local generation = obj.metadata.generation
    if obj.status.observedGeneration == nil
      or obj.status.observedGeneration ~= generation then
      hs.message = "Waiting for current generation"
      return hs
    end

    local ready = nil
    local failed = nil
    local suspended = nil

    if obj.status.conditions ~= nil then
      for _, condition in ipairs(obj.status.conditions) do
        if condition.observedGeneration == generation then
          if condition.type == "Ready" then
            ready = condition
          elseif condition.type == "Failed" and condition.status == "True" then
            failed = condition
          elseif condition.type == "Suspended" and condition.status == "True" then
            suspended = condition
          end
        end
      end
    end

    if failed ~= nil then
      hs.status = "Degraded"
      hs.message = failed.message or "Controller reported a failure"
      return hs
    end

    if suspended ~= nil then
      hs.status = "Suspended"
      hs.message = suspended.message or "Controller confirmed suspension"
      return hs
    end

    if ready ~= nil and ready.status == "True" then
      hs.status = "Healthy"
      hs.message = ready.message or "Delivery checks passed"
      return hs
    end

    hs.message = "Waiting for current Ready condition"
    if ready ~= nil and ready.message ~= nil and ready.message ~= "" then
      hs.message = ready.message
    end
    return hs
~~~

`obj` là đối tượng resource mà Argo CD đưa vào script. Kết quả trả về là một bảng Lua có `status` và có thể có `message`. Ví dụ sử dụng bốn kết quả `Healthy`, `Progressing`, `Degraded` và `Suspended`; viết đúng chữ hoa, chữ thường. Không trả chuỗi đơn lẻ hoặc tên tự đặt như `Ready` thay cho kết quả health. Cơ chế thực thi Lua của Argo CD kiểm tra kiểu dữ liệu và mã trạng thái trả về. [Mã thực thi health Lua](https://github.com/argoproj/argo-cd/blob/master/util/lua/lua.go)

Script cố ý không đọc spec để tự nhận rằng thao tác đã hoàn tất. Một cờ yêu cầu tạm dừng trong spec chỉ thể hiện ý định; điều kiện Suspended của generation hiện hành mới là xác nhận theo hợp đồng của ví dụ.

## 8. Hiểu phạm vi và cách đưa cấu hình vào hệ thống

Trong key `resource.customizations.health.platform.example.com_Delivery`:

| Phần | Giá trị |
| --- | --- |
| Tiền tố cấu hình | `resource.customizations.health.` |
| API group | `platform.example.com` |
| Dấu ngăn cách | `_` |
| Kind, giữ đúng chữ hoa | `Delivery` |

Key này không chứa API version `v1alpha1`, không chứa namespace workload và không giới hạn vào một Application cụ thể. Cần kiểm tra tác động tới những Delivery khác mà cùng Argo CD quản lý, kể cả các phiên bản API cùng group/kind.

Cấu hình là một mục trong ConfigMap hiện có. Không thay toàn bộ `argocd-cm` bằng ví dụ tối giản mà bỏ các mục SSO, URL hay các tùy chỉnh đang được sử dụng. Đưa key vào nguồn quản lý thật của bản cài đặt, chẳng hạn manifest Git hoặc cấu hình Helm tương ứng. Khi dùng operator quản lý Argo CD, kiểm tra giao diện cấu hình của operator để tránh bị đối soát ghi đè. Cấu trúc các key tùy chỉnh được minh họa trong [mẫu argocd-cm chính thức](https://github.com/argoproj/argo-cd/blob/master/docs/operator-manual/argocd-cm.yaml).

Một custom check có thể thay thế đánh giá được cung cấp sẵn cho resource tương ứng. Vì thế, trước khi thêm override cho một kind phổ biến, lưu lại hành vi hiện tại và lý do cần thay đổi. Dùng group/kind cụ thể giúp phạm vi dễ xem xét hơn một quy tắc khớp nhiều API khác nhau.

Nếu cần wildcard, tra đúng cú pháp `resource.customizations` của phiên bản đang chạy. Không đặt dấu `*` trực tiếp vào kiểu key phẳng trên vì ConfigMap key không chấp nhận ký tự đó. Bài này chọn một group/kind cụ thể để tập trung vào ý nghĩa status. [Cú pháp cấu hình custom health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

## 9. Giữ script nhỏ và không phụ thuộc tác dụng ngoài

Health assessment cần cho cùng kết quả khi được đưa cùng một đối tượng. Hạn chế thuật toán vào đọc dữ liệu và chọn trạng thái. Việc chờ đủ lâu, thử lại kết nối và xác nhận thao tác ngoài cluster thuộc trách nhiệm operator hoặc một bước kiểm thử vận hành riêng.

Script minh họa không cần mở toàn bộ thư viện Lua tiêu chuẩn. Argo CD mặc định hạn chế chúng; chỉ bật `resource.customizations.useOpenLibs.<group>_<kind>` khi có nhu cầu cụ thể và hiểu phạm vi của thay đổi. [Cấu hình thư viện Lua](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Các thực hành có ích khi triển khai:

- Chọn một giá trị mặc định rõ ràng và có nhánh xử lý status chưa tồn tại.
- Giữ vòng lặp và điều kiện dễ đọc; để người vận hành đối chiếu được với hợp đồng operator.
- Không đưa bí mật từ status vào thông báo hiển thị.
- Dùng message để cho biết đang chờ điều kiện nào hoặc controller đã báo lỗi gì.
- Không dùng đồng hồ hiện tại để tự biến “chờ lâu” thành thành công.
- Không suy ra Ready chỉ từ một endpoint, tên Service hay sự tồn tại của status.

Thông báo cần có giá trị chẩn đoán. “Waiting for current generation” dẫn người đọc tới chênh lệch generation; “All good” không giải thích bằng chứng nào đã được kiểm tra.

Đối tượng đang xóa còn chịu cách xử lý terminating của Argo CD theo phiên bản. Không hứa rằng kết quả trả từ nhánh Ready sẽ luôn hiện nguyên trạng trong giai đoạn xóa; kiểm tra thêm deletionTimestamp, finalizer và tài liệu của bản cài đặt khi điều tra tình huống đó.

## 10. Tạo ma trận kiểm thử trước khi tích hợp

Một ca Healthy duy nhất không đủ kiểm chứng phép đánh giá. Sai lầm nguy hiểm thường nằm ở ca thiếu dữ liệu, dữ liệu cũ và condition mâu thuẫn.

Với hợp đồng Delivery, ma trận tối thiểu gồm:

| Đầu vào | Kết quả mong đợi | Điều được kiểm chứng |
| --- | --- | --- |
| Không có status | `Progressing` | CR vừa tạo không bị nhận nhầm là đã sẵn sàng |
| Không có observedGeneration | `Progressing` | Thiếu bằng chứng controller đã quan sát spec |
| Status thuộc generation trước | `Progressing` | Không dùng kết quả cũ |
| Status mới nhưng Ready thuộc generation trước | `Progressing` | Kiểm tra freshness ở cấp condition |
| Ready=False hiện hành | `Progressing` | Giai đoạn bình thường không tự thành lỗi |
| Ready=Unknown hiện hành | `Progressing` | Chưa đủ bằng chứng không phải thành công |
| Ready=True hiện hành | `Healthy` | Nhánh sẵn sàng hoạt động |
| Failed=True hiện hành | `Degraded` | Lỗi được thể hiện |
| Ready=True và Failed=True hiện hành | `Degraded` | Lỗi được ưu tiên |
| Đảo thứ tự hai condition trên | `Degraded` | Kết quả không lệ thuộc thứ tự danh sách |
| Suspended=True hiện hành, không Failed | `Suspended` | Tạm dừng được phân biệt |
| Failed cũ, Ready hiện hành | `Healthy` | Không giữ lỗi của spec trước theo hợp đồng giả định |
| Danh sách conditions rỗng | `Progressing` | Mảng rỗng không làm script lỗi |

Nếu CRD cho phép condition trùng type, hợp đồng và script trên chưa đủ: phải quy định cách xử lý trùng, hoặc sửa schema/controller để bảo đảm tính duy nhất. Tương tự, nếu operator không có observedGeneration trên từng condition thì phải thiết kế lại nhánh freshness cho API ấy. Không xóa điều kiện kiểm tra chỉ để fixture chuyển sang màu xanh.

## 11. Một số fixture hoàn chỉnh

Các manifest trong phần này là dữ liệu đầu vào cho kiểm thử Lua. Không chạy `kubectl apply` với chúng: bài không cung cấp CRD hoặc operator Delivery, và status giả lập không thay thế kết quả do controller ghi.

Fixture `testdata/no-status.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
~~~

Kết quả mong đợi là `Progressing`, thông báo `Waiting for controller status`.

Fixture `testdata/stale-ready.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
status:
  observedGeneration: 1
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 1
      reason: ChecksPassed
      message: Previous delivery was ready
      lastTransitionTime: "2026-11-30T01:00:00Z"
~~~

Kết quả mong đợi là `Progressing`, thông báo `Waiting for current generation`. Đây là ca phát hiện lỗi khi script chỉ tìm Ready=True.

Fixture `testdata/healthy.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
status:
  observedGeneration: 2
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 2
      reason: ChecksPassed
      message: Delivery checks passed
      lastTransitionTime: "2026-11-30T01:05:00Z"
~~~

Kết quả mong đợi là `Healthy`, thông báo `Delivery checks passed`. Từ fixture này, tạo thêm bản có top-level observedGeneration bằng 2 nhưng condition observedGeneration bằng 1; kết quả phải trở về `Progressing`.

Fixture `testdata/failed-with-ready.yaml`:

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: Delivery
metadata:
  name: catalog
  namespace: delivery-lab
  generation: 2
spec:
  release: catalog-v2
status:
  observedGeneration: 2
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 2
      reason: ChecksPassed
      message: Delivery checks passed
      lastTransitionTime: "2026-11-30T01:05:00Z"
    - type: Failed
      status: "True"
      observedGeneration: 2
      reason: VerificationFailed
      message: External verification failed
      lastTransitionTime: "2026-11-30T01:06:00Z"
~~~

Kết quả mong đợi là `Degraded`, thông báo `External verification failed`. Đổi thứ tự hai condition và chạy lại để kiểm chứng quy tắc ưu tiên.

Với operator thật, fixture nên xuất phát từ đối tượng đã quan sát trong cluster thử nghiệm, được loại thông tin nhạy cảm, nhưng giữ đầy đủ status cần cho đánh giá. Các fixture giả định ở đây giải thích thuật toán; chúng không xác nhận hợp đồng của một sản phẩm khác.

## 12. Chạy kiểm thử bằng cơ chế của Argo CD

Để đóng góp health check vào mã nguồn Argo CD hoặc kiểm chứng bằng bộ kiểm thử chính thức, tổ chức dữ liệu trong một checkout phù hợp phiên bản:

~~~text
resource_customizations/
└── platform.example.com/
    └── Delivery/
        ├── health.lua
        ├── health_test.yaml
        └── testdata/
            ├── no-status.yaml
            ├── stale-ready.yaml
            ├── healthy.yaml
            └── failed-with-ready.yaml
~~~

`health.lua` chứa phần Lua trong block cấu hình, bỏ thụt lề YAML và không kèm key ConfigMap. `health_test.yaml` cho bốn fixture trên:

~~~yaml
tests:
  - inputPath: testdata/no-status.yaml
    healthStatus:
      status: Progressing
      message: Waiting for controller status

  - inputPath: testdata/stale-ready.yaml
    healthStatus:
      status: Progressing
      message: Waiting for current generation

  - inputPath: testdata/healthy.yaml
    healthStatus:
      status: Healthy
      message: Delivery checks passed

  - inputPath: testdata/failed-with-ready.yaml
    healthStatus:
      status: Degraded
      message: External verification failed
~~~

Trong thư mục gốc checkout mã nguồn Argo CD, với môi trường phát triển đáp ứng yêu cầu của phiên bản đó, chạy:

~~~shell
go test -v ./util/lua/
~~~

Đây là lệnh cho checkout mã nguồn Argo CD, không phải lệnh thực hiện trong repository chỉ chứa manifest ứng dụng. Tài liệu hướng dẫn cấu trúc fixture và lệnh kiểm thử này khi đóng góp custom health check. [Hướng dẫn đóng góp health check](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

Bổ sung các hàng còn lại của ma trận trước khi xem bộ kiểm thử đã đủ. Lưu kết quả thực chạy cùng phiên bản checkout. Chạy script bằng một Lua interpreter bất kỳ chỉ kiểm tra được một phần cú pháp; nó chưa chứng minh tương thích với môi trường thực thi, cách chuyển obj và kiểm tra kết quả của Argo CD.

Các ví dụ trong bài là hướng dẫn xây dựng bài thực hành, không phải báo cáo rằng một cluster hoặc bộ kiểm thử đã được chạy sẵn.

## 13. Kiểm chứng tích hợp với operator thật

Sau khi thay group/kind và logic bằng hợp đồng của một CRD thật, thực hiện trong môi trường thử nghiệm có operator hoạt động:

1. Ghi nhận phiên bản và lưu bản status của CR trước thay đổi.
2. Kiểm tra Application thực sự quản lý CR đó và Argo CD đọc được resource.
3. Đưa custom health vào nguồn cấu hình của Argo CD, kiểm tra key và nội dung đã xuất hiện trong ConfigMap hiệu lực.
4. Yêu cầu Argo CD cập nhật trạng thái Application và xem health của chính CR.
5. Đối chiếu health message với status, generation, condition và log operator.
6. Tạo một thay đổi spec hợp lệ trong Git, quan sát khoảng chuyển tiếp trước khi operator cập nhật status.
7. Thực hiện một ca lỗi có kiểm soát và một ca hồi phục theo hướng dẫn của operator.
8. Kiểm tra ảnh hưởng tới Application và quy trình chờ triển khai của nhóm.

Có thể lấy bằng chứng với lệnh đọc, thay resource, namespace và tên bằng giá trị thực:

~~~shell
kubectl -n delivery-lab get deliveries.platform.example.com catalog -o yaml
argocd app get catalog-delivery --refresh
argocd app resources catalog-delivery
~~~

Tên resource số nhiều phải lấy từ CRD/API thực tế; không suy ra bằng cách thêm `s` cho mọi kind. Tên Application cũng không nhất thiết giống tên CR.

Refresh yêu cầu cập nhật đánh giá, không tự tạo status cho operator. Nếu Application bật auto-sync, các thay đổi Git còn có thể kích hoạt đối soát theo chính sách đang dùng; vì vậy hãy ghi nhận cấu hình đồng bộ khi diễn giải diễn biến thực hành.

Trong ca sửa spec, cần quan sát được trạng thái chờ thay vì tiếp tục Healthy dựa vào kết quả cũ. Sau khi controller cập nhật generation và Ready, kết quả mới chuyển Healthy. Việc này kiểm chứng đúng vấn đề mà kiểm tra freshness cần giải quyết.

## 14. Chẩn đoán các kết quả bất ngờ

| Hiện tượng | Bằng chứng cần đọc | Hướng xử lý |
| --- | --- | --- |
| Custom check dường như không chạy | Key ConfigMap, group/kind, cấu hình cài đặt hiệu lực | Sửa tên hoặc nguồn cấu hình đang ghi đè |
| Chờ current generation mãi | Generation hiện tại, các observedGeneration, log operator | Xác minh controller có thực hiện hợp đồng đang giả định |
| Ready=True nhưng vẫn Progressing | Generation của Ready, top-level observedGeneration, nhánh ưu tiên | Xác định tín hiệu cũ hay có điều kiện khác còn chặn |
| CR vừa đổi spec vẫn Healthy | Fixture dữ liệu cũ và logic freshness | Sửa phép đánh giá hoặc hợp đồng status |
| Xuất hiện lỗi Lua hoặc kết quả không hợp lệ | Cú pháp, bảng trả về, kiểu conditions, trạng thái hỗ trợ | Tái hiện với fixture đầy đủ trong harness |
| CR Healthy nhưng dịch vụ chưa phục vụ | Nội dung Ready và tiêu chí operator thực sự kiểm tra | Bổ sung tín hiệu ở controller hoặc kiểm thử bên ngoài |
| Tài nguyên con lỗi nhưng CR Healthy | Status của CR có phản ánh lỗi con không | Điều chỉnh operator hoặc cách đánh giá theo bằng chứng đã công bố |
| Cấu hình vừa sửa tự mất | Nguồn Git, Helm hoặc operator quản lý Argo CD | Sửa nguồn có quyền đối soát cấu hình |

Không kết luận “Argo CD bỏ qua Pod lỗi” chỉ từ màu của CR. Health của CR không phải phép duyệt tùy ý mọi tài nguyên con. Nếu operator coi một Pod cũ thất bại là bình thường trong quá trình thay thế, Ready của CR có thể vẫn hợp lý; nếu Pod đang phục vụ bắt buộc bị lỗi mà status không phản ánh, đó là thiếu sót trong hợp đồng quan sát.

Cũng cần xem trạng thái sync và kết quả operation riêng. Health check mô tả trạng thái sống theo quy tắc đã viết; nó không chứng minh manifest Git đã khớp, không thay thế diff và không bảo đảm operation gần nhất thành công.

## 15. Quản lý thay đổi và hoàn tác

Lưu script, mô tả hợp đồng status, fixture và phiên bản operator tương ứng cùng nhau. Người xem thay đổi cần thấy vì sao một condition dẫn tới Degraded hoặc tại sao một trường bị bắt buộc, thay vì chỉ thấy một chuỗi Lua dài trong ConfigMap.

Trước nâng cấp operator, lấy mẫu status mới và chạy lại ma trận. Một thay đổi nhỏ như condition mới, kiểu generation khác hoặc Ready được giữ lại trong lúc cập nhật có thể làm phép đánh giá cũ sai. Trước nâng cấp Argo CD, kiểm tra health check đi kèm bản mới và xem override hiện tại còn cần thiết hay đang che mất cải tiến đã có.

Khi hoàn tác một custom check có vấn đề, đưa riêng key đã thêm về trạng thái trước thay đổi thông qua nguồn cấu hình được quản lý. Không xóa toàn bộ `argocd-cm`. Sau đó quan sát lại health resource, message và Application, vì bỏ override sẽ đưa resource về hành vi mặc định của phiên bản đang chạy.

Nếu trước đó CR chưa có đánh giá, việc gỡ script không tự khôi phục một phép kiểm tra tương đương. Quy trình triển khai đang chờ health của CR cũng cần được xem lại. Ghi nhận rõ sự thay đổi để người trực vận hành hiểu vì sao trạng thái hoặc thời điểm chờ khác trước.

## 16. Bài thực hành và tiêu chí hoàn thành

Chọn một CRD thật trong môi trường thử nghiệm của nhóm và lập hồ sơ ngắn gồm group/kind, phiên bản operator, trường status cần đọc và ý nghĩa của từng condition. Nếu không có controller thật, chỉ thực hiện phần fixture với mô hình Delivery và ghi rõ giới hạn đó.

Hoàn thành các sản phẩm sau:

- Một bảng ánh xạ trạng thái dựa trên tài liệu hoặc mã operator.
- Một health script có nhánh thiếu status, nhánh dữ liệu cũ và thứ tự ưu tiên rõ ràng.
- Fixture cho các ca Healthy, Progressing, Degraded và Suspended nếu API hỗ trợ.
- Ca kiểm thử Ready=True thuộc generation cũ và ca đảo thứ tự condition.
- Bằng chứng tích hợp cho một lần đổi spec, nếu có operator và cluster thử nghiệm.
- Cách hoàn tác riêng cấu hình health đã bổ sung.

Tự kiểm tra bằng ba câu hỏi: “Thông tin nào cho phép trả Healthy?”, “Làm sao biết thông tin ấy thuộc spec hiện tại?” và “Điều gì xảy ra khi thông tin chưa tồn tại?”. Nếu một câu chưa có đáp án, phép đánh giá chưa đủ cơ sở để trở thành tín hiệu vận hành.

Custom health assessment hữu ích khi biến đúng hợp đồng status của controller thành kết quả mà nhóm có thể tin cậy. Giá trị của nó nằm ở khả năng nhận ra đang chờ, đang lỗi và đã sẵn sàng bằng dữ liệu cụ thể, cùng những giới hạn được hiểu rõ.
