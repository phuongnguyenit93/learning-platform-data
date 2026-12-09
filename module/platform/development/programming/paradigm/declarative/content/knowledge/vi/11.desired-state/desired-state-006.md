# Phát hiện sai lệch (drift) do thay đổi bên ngoài

Trong mô hình desired state, người vận hành khai báo trạng thái hệ thống cần đạt, còn controller hoặc engine quan sát hệ thống thực tế và điều chỉnh để hai trạng thái hội tụ. Nhưng hệ thống vẫn có thể bị thay đổi từ bên ngoài: một người sửa cấu hình bằng giao diện quản trị, một script gọi API trực tiếp, một công cụ tự động khác cập nhật tài nguyên, hoặc nhà cung cấp thay đổi giá trị mặc định.

Khi trạng thái thực tế khác với trạng thái đã khai báo ngoài những khác biệt được cho phép, ta có **configuration drift (sai lệch cấu hình)**. Drift làm cho cấu hình trong source of truth không còn phản ánh đúng hệ thống đang chạy. Nếu không phát hiện, nhóm vận hành có thể tin rằng hệ thống đang ở trạng thái đã khai báo trong khi thực tế đã khác.

Phát hiện drift vì vậy là một phần quan trọng của lập trình khai báo. Hệ thống cần biết trạng thái mong muốn là gì, quan sát được trạng thái thực tế nào, phần khác biệt thuộc quyền quản lý của ai và chính sách nào quyết định việc sửa lại hay chấp nhận thay đổi.

## 1. Desired state, actual state và drift

Ba khái niệm cần phân biệt:

- **Desired state:** trạng thái mục tiêu được mô tả trong cấu hình, manifest, policy hoặc nguồn quản lý phiên bản.
- **Actual/observed state:** trạng thái mà hệ thống hoặc controller quan sát được tại thời điểm kiểm tra.
- **Drift:** khác biệt có ý nghĩa giữa trạng thái mong muốn và trạng thái quan sát được, sau khi loại trừ các trường động hoặc khác biệt được chính sách cho phép.

Ví dụ, cấu hình khai báo dịch vụ cần ba bản sao:

~~~yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v4
~~~

Một người vận hành sửa trực tiếp hệ thống đang chạy thành năm bản sao và đổi image sang v5. Source of truth vẫn khai báo ba bản sao và image v4. So sánh hai trạng thái cho thấy hai khác biệt:

| Thuộc tính | Desired state | Observed state | Nhận định |
|---|---|---|---|
| replicas | 3 | 5 | Drift về số bản sao. |
| image | api:v4 | api:v5 | Drift về phiên bản triển khai. |

Một bộ điều khiển có thể đưa hệ thống trở lại ba bản sao và image v4, nhưng hành động đó chỉ đúng nếu controller thực sự sở hữu hai thuộc tính này và chính sách yêu cầu khôi phục desired state. Nếu image v5 là thay đổi khẩn cấp đã được phê duyệt nhưng chưa cập nhật Git, cần quyết định có chấp nhận thay đổi và cập nhật source of truth hay không.

**Không phải mọi khác biệt đều là drift cần sửa.** Một số trường là trạng thái runtime do hệ thống tự sinh, chẳng hạn địa chỉ IP được cấp động, thời điểm cập nhật, số lần restart hoặc trạng thái health. Việc so sánh phải hiểu ngữ nghĩa của từng trường.

## 2. Drift hình thành từ đâu?

Drift thường xuất hiện khi có một thay đổi ngoài quy trình quản lý trạng thái đã khai báo.

| Nguồn thay đổi | Ví dụ | Rủi ro |
|---|---|---|
| Thao tác thủ công | Sửa replica, firewall rule hoặc biến môi trường bằng console. | Cấu hình chạy khác cấu hình được review và lưu trong Git. |
| Script hoặc automation khác | Cron job, shell script hoặc pipeline gọi API trực tiếp. | Nhiều nguồn cùng điều khiển một tài nguyên. |
| Công cụ quản lý khác | Một controller khác thay đổi field do controller hiện tại cũng quản lý. | Hai hệ thống liên tục ghi đè lẫn nhau. |
| Thay đổi từ nhà cung cấp | Giá trị mặc định, metadata hoặc thuộc tính dịch vụ thay đổi. | Snapshot quan sát khác với cấu hình đã lưu. |
| Sự cố và xử lý khẩn cấp | Kỹ sư mở cổng mạng hoặc tăng capacity để phục hồi dịch vụ. | Thay đổi tạm thời bị quên và tồn tại lâu dài. |
| Tự động mở rộng | HPA hoặc autoscaler thay đổi số bản sao theo tải. | So sánh với giá trị tĩnh có thể báo drift giả. |
| Thay đổi ngoài vòng đời | Tài nguyên bị xóa, tạo lại hoặc thay thế bằng tài nguyên khác. | ID, liên kết và phụ thuộc không còn như mong đợi. |
| Cập nhật state store | State file, inventory hoặc metadata quản lý bị sửa sai. | Công cụ mất khả năng đối chiếu chính xác với tài nguyên thật. |

Drift cũng có thể là kết quả của một thay đổi hợp lệ nhưng chưa được phản ánh vào nguồn khai báo. Ví dụ, nhóm vận hành tăng giới hạn kết nối sau khi có phê duyệt. Nếu thay đổi đó là quyết định mới, cách xử lý đúng có thể là cập nhật desired state để các lần reconcile sau không hoàn tác nó.

## 3. Drift khác với trạng thái đang hội tụ

Trong hệ thống desired state, observed state thường không trùng desired state ngay sau khi cấu hình thay đổi. Controller cần thời gian để tạo tài nguyên, cập nhật cấu hình hoặc chờ dịch vụ khởi động. Khoảng chênh lệch trong lúc này có thể là tiến trình hội tụ bình thường.

Hãy phân biệt:

- **Reconciliation in progress:** controller đã nhận desired state mới và đang thực hiện các bước để đạt mục tiêu.
- **Transient difference:** khác biệt ngắn hạn do độ trễ mạng, cache, eventual consistency hoặc cập nhật chưa lan truyền.
- **Drift:** khác biệt ổn định hoặc không được giải thích bởi tiến trình đang chạy, đặc biệt khi thay đổi xuất phát từ nguồn ngoài quyền quản lý.
- **Unknown state:** controller không đủ quyền hoặc không lấy được dữ liệu để xác định trạng thái thật.

Không nên coi lỗi đọc API là drift. Khi không quan sát được, trạng thái phải được ghi nhận là unknown hoặc stale; nếu dùng dữ liệu cũ để tự động sửa, controller có thể tạo thêm sai lệch.

Một bộ phát hiện tốt cần có thời gian ổn định (stabilization window), thông tin lần reconcile gần nhất và trạng thái quan sát. Với hệ thống eventual consistency, có thể cần kiểm tra lại sau một khoảng thời gian trước khi tạo cảnh báo hoặc remediation.

## 4. Phát hiện drift bằng cách so sánh trạng thái

Quy trình cơ bản:

1. Đọc desired state từ nguồn được chọn làm chuẩn.
2. Lấy observed state từ API, provider hoặc hệ thống đích.
3. Chuẩn hóa hai biểu diễn về cùng schema và ngữ nghĩa.
4. Loại trừ trường động, trường không thuộc quyền sở hữu và khác biệt được cho phép.
5. Tính diff theo tài nguyên và thuộc tính.
6. Phân loại mức độ, nguồn gốc và chính sách xử lý.
7. Ghi nhận kết quả, phát cảnh báo hoặc chuyển sang reconcile/remediation.

~~~text
Nguồn desired state
        |
        v
  Parse / normalize
        |
        +----------------------+
                               |
                               v
                        So sánh trạng thái
                               ^
                               |
  Observe actual state         |
        |                      |
        v                      |
  Parse / normalize -----------+
                               |
                               v
                         Drift diff
                               |
                 +-------------+-------------+
                 |             |             |
                 v             v             v
              Không lệch     Có lệch      Không rõ
                 |             |             |
                 v             v             v
             Ghi nhận       Phân loại    Retry / cảnh báo
                              |
                              v
                       Policy quyết định
                              |
                 +------------+------------+
                 |            |            |
                 v            v            v
             Tự sửa       Yêu cầu duyệt   Chấp nhận
~~~

### So sánh theo ngữ nghĩa, không chỉ theo văn bản

Hai cấu hình có thể khác nhau về cách viết nhưng tương đương về ý nghĩa:

~~~yaml
ports:
  - 8080
  - 8443
~~~

và:

~~~yaml
ports:
  - 8443
  - 8080
~~~

Nếu ports được định nghĩa là một tập không có thứ tự, đổi thứ tự không phải drift. Nhưng với danh sách mà thứ tự biểu diễn ưu tiên hoặc thứ tự xử lý, đổi vị trí có thể làm thay đổi hành vi. Bộ so sánh phải hiểu schema thay vì mặc định mọi mảng đều có thể sắp xếp lại.

Các trường hợp cần chuẩn hóa:

- Giá trị mặc định do API tự điền khi trường bị bỏ trống.
- Đơn vị tương đương, chẳng hạn 1 GiB và 1024 MiB nếu schema cho phép quy đổi.
- Danh sách không có thứ tự so với danh sách có thứ tự.
- null, trường không xuất hiện và giá trị mặc định.
- ID hoặc timestamp do hệ thống sinh.
- Trường computed/read-only chỉ phản ánh trạng thái runtime.
- Chuỗi hoặc số được chuẩn hóa theo quy tắc của provider.

Chuẩn hóa quá rộng có thể che giấu drift thật. Ví dụ, bỏ qua toàn bộ trường securityContext chỉ vì một số thuộc tính được provider tự điền có thể khiến thay đổi quyền chạy container không bị phát hiện. Chỉ loại trừ trường khi có lý do và phạm vi rõ ràng.

## 5. Chọn nguồn sự thật và xác định quyền sở hữu

Phát hiện drift chỉ có ý nghĩa khi biết nguồn nào là chuẩn. Một hệ thống có thể có nhiều cấu hình: Git, Terraform state, API server, inventory, policy engine và controller chuyên biệt. Chúng không có vai trò giống nhau.

| Nguồn | Vai trò thường gặp | Câu hỏi cần xác định |
|---|---|---|
| Git hoặc cấu hình đã review | Desired state được phê duyệt. | Commit/branch nào là chuẩn cho môi trường này? |
| State store của công cụ | Ghi nhớ tài nguyên và thuộc tính đã biết ở lần chạy trước. | State có đồng bộ với provider và có bị sửa ngoài luồng không? |
| API của hệ thống đích | Quan sát trạng thái đang tồn tại. | Có đủ quyền đọc và dữ liệu có mới không? |
| Controller khác | Có thể sở hữu một số trường hoặc tài nguyên. | Field nào do controller nào quản lý? |
| Policy | Định nghĩa trạng thái được phép. | Khác biệt nào là ngoại lệ hợp lệ? |

### Không nên để nhiều controller cùng sở hữu một trường

Nếu hai controller đều cho rằng chúng có quyền đặt replicas, chúng có thể liên tục ghi đè nhau. Ví dụ, một manifest khai báo replicas bằng 3 trong khi autoscaler muốn điều chỉnh theo tải. Nếu cả hai cùng áp đặt giá trị, hệ thống có thể dao động hoặc liên tục báo drift.

Thiết kế tốt cần xác định quyền sở hữu ở cấp tài nguyên hoặc trường:

- Controller triển khai quản lý image, template và cấu hình ứng dụng.
- Autoscaler quản lý số bản sao dựa trên metric.
- Controller chứng thư quản lý trạng thái chứng thư.
- Nhà cung cấp quản lý các trường runtime hoặc computed.

Phân chia này phải được thể hiện trong schema, cấu hình apply hoặc cơ chế field ownership của nền tảng. Khi một trường do bên khác quản lý, bộ phát hiện không nên so sánh nó như thể thuộc quyền điều khiển của mình.

## 6. Ví dụ drift trong Kubernetes

Giả sử manifest Deployment khai báo:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v4
~~~

Một người dùng có quyền cập nhật Deployment chạy lệnh scale trực tiếp và đặt replicas thành 5. Manifest trong Git vẫn là 3. Khi so sánh manifest với object trên API server, có drift ở spec.replicas.

Deployment controller theo dõi giá trị spec.replicas hiện có trên API server và điều chỉnh ReplicaSet/Pod để đạt con số đó. Nếu người dùng sửa trực tiếp spec.replicas từ 3 thành 5, Deployment controller sẽ xem 5 là mục tiêu hiện tại và duy trì năm bản sao; nó không tự biết manifest trong Git vẫn khai báo 3. Một GitOps controller hoặc công cụ reconcile cấu hình bên ngoài cần phát hiện diff và áp dụng lại manifest thì spec.replicas mới trở về 3.

Nếu Horizontal Pod Autoscaler (HPA) đang quản lý số bản sao, HPA có thể cập nhật spec.replicas theo metric. Trong trường hợp đó, manifest triển khai nên tránh tranh quyền sở hữu replicas với HPA; cách cấu hình cụ thể phụ thuộc workflow apply và công cụ quản lý manifest. Deployment controller sau đó tiếp tục điều chỉnh ReplicaSet theo giá trị mà HPA đặt trên Deployment.

Một số lưu ý:

- Deployment controller quản lý số Pod thực tế theo spec.replicas, nhưng không phải mọi khác biệt trong cluster đều do controller này sửa.
- Pod do người khác tạo thủ công không nhất thiết được Deployment nhận làm Pod thuộc workload nếu selector/owner reference không phù hợp.
- Trường status phản ánh quan sát runtime, không phải phần cấu hình cần ép về giá trị trong Git.
- Admission controller hoặc mutating webhook có thể bổ sung/default field; diff cần tính đến các trường được hệ thống tự động thêm.
- Server-side apply có cơ chế quản lý field ownership qua managed fields; xung đột quyền sở hữu cần được xử lý có chủ đích.

Vì vậy, kubectl diff có khác biệt không tự động có nghĩa phải ghi đè mọi field. Cần xem ai sở hữu field, có controller khác quản lý hay không và khác biệt có phải do defaulting hợp lệ không.

## 7. Ví dụ drift trong Terraform

Terraform mô tả hạ tầng mong muốn bằng configuration. State file ghi lại ánh xạ giữa địa chỉ tài nguyên trong cấu hình và đối tượng mà Terraform đã tạo hoặc nhận diện. Provider đọc trạng thái từ hệ thống đích để refresh thông tin.

Ví dụ cấu hình:

~~~hcl
resource "example_instance" "api" {
  name          = "api-prod"
  instance_type = "small"
  tags = {
    owner = "platform"
  }
}
~~~

Một người vận hành đổi instance type trực tiếp trong console thành large. Lần terraform plan tiếp theo có thể đọc trạng thái từ provider, phát hiện cấu hình và tài nguyên thực tế khác nhau, rồi đề xuất thay đổi để đưa tài nguyên về small nếu đó vẫn là desired state.

Phân biệt ba thành phần:

- Configuration: điều Terraform được yêu cầu duy trì.
- State: thông tin Terraform lưu về tài nguyên và lần quan sát trước.
- Remote object: tài nguyên thực tế trong cloud/provider.

State không phải bản thân desired state và cũng không phải trạng thái thực tế tuyệt đối. Nó là dữ liệu quản lý cần được refresh/đối chiếu với provider.

Một số lệnh thường dùng:

~~~bash
terraform plan
terraform plan -refresh-only
~~~

terraform plan thông thường refresh thông tin provider theo quy trình của Terraform rồi lập kế hoạch thay đổi để đưa remote object về cấu hình. terraform plan -refresh-only tạo kế hoạch chỉ cập nhật state theo những thay đổi được quan sát ở remote object; nếu muốn ghi nhận state mới, cần xem và áp dụng kế hoạch refresh-only theo quy trình phê duyệt. Nó không tự sửa cấu hình hạ tầng từ remote object.

Không nên tự động apply mọi kế hoạch drift. Một thay đổi ngoài luồng có thể là cố ý, có phê duyệt hoặc đang phục vụ xử lý sự cố. Cần xác minh ý định trước khi hoàn tác.

## 8. Các chiến lược xử lý drift

Sau khi phát hiện, hệ thống cần quyết định phải làm gì. Không phải drift nào cũng nên tự sửa ngay.

| Chiến lược | Khi phù hợp | Hành vi |
|---|---|---|
| Auto-reconcile | Drift nhỏ, có quyền sở hữu rõ và hành động an toàn. | Controller tự đưa tài nguyên về desired state. |
| Alert-only | Thay đổi cần con người đánh giá hoặc có rủi ro cao. | Gửi cảnh báo và lưu diff, không sửa. |
| Approval-based remediation | Có thể sửa nhưng cần phê duyệt. | Tạo plan, người có thẩm quyền xem rồi mới apply. |
| Adopt external change | Thay đổi ngoài luồng được xác nhận là mong muốn mới. | Cập nhật source of truth hoặc import trạng thái phù hợp. |
| Ignore by policy | Trường động hoặc do controller khác sở hữu. | Loại trừ đúng trường/phạm vi khỏi so sánh. |
| Quarantine/contain | Drift có nguy cơ bảo mật hoặc ảnh hưởng lớn. | Cô lập tài nguyên hoặc chặn thay đổi tiếp theo theo quy trình sự cố. |

### Auto-reconcile không phải lúc nào cũng an toàn

Tự động sửa phù hợp khi:

- Desired state có nguồn chuẩn rõ ràng.
- Controller sở hữu trường bị lệch.
- Hành động có thể lặp an toàn (idempotent).
- Không có thay đổi đang được phê duyệt hoặc rollout.
- Việc khôi phục không gây mất dữ liệu hoặc gián đoạn nghiêm trọng.

Với thay đổi có thể phá hủy tài nguyên, xoay khóa, giảm dung lượng hoặc xóa dữ liệu, cần chính sách phê duyệt, kiểm tra tác động và khả năng rollback.

### Adopt thay đổi bên ngoài

Nếu người vận hành đã tăng dung lượng vì tải thực tế thay đổi và quyết định đó sẽ được duy trì, không nên để controller liên tục hoàn tác. Hãy cập nhật cấu hình nguồn, review thay đổi và triển khai lại. Việc adopt có thể bao gồm import tài nguyên, cập nhật state hoặc sửa manifest tùy công cụ.

Điều quan trọng là biến thay đổi hợp lệ thành một phần của source of truth. Nếu chỉ sửa trực tiếp môi trường mà không cập nhật cấu hình, drift sẽ tái xuất hiện ở lần reconcile tiếp theo.

## 9. Tránh drift giả và cảnh báo nhiễu

Một bộ phát hiện quá nhạy sẽ tạo nhiều cảnh báo không có giá trị, khiến nhóm vận hành bỏ qua cảnh báo thật. Các nguyên nhân thường gặp:

- API tự điền giá trị mặc định sau khi tạo tài nguyên.
- Trường status thay đổi liên tục theo hoạt động runtime.
- Timestamp, ID, endpoint hoặc địa chỉ được cấp động.
- Danh sách không có thứ tự bị so sánh như danh sách có thứ tự.
- Hai biểu diễn tương đương nhưng khác định dạng hoặc đơn vị.
- Controller khác đang quản lý một phần field.
- Dữ liệu quan sát bị stale hoặc lấy từ nhiều thời điểm không đồng nhất.
- Reconcile chưa hoàn tất nhưng bộ phát hiện đã so sánh giữa hai trạng thái.

Các cách giảm nhiễu:

1. Chuẩn hóa dữ liệu trước khi diff.
2. Dùng schema để phân biệt field bắt buộc, mặc định, computed, read-only và runtime.
3. Khai báo allowlist/ignore rule ở cấp trường, có người sở hữu và lý do.
4. Đợi trạng thái ổn định hoặc reconcile hoàn tất trước khi báo drift.
5. Phân biệt unknown, stale, in-progress và drift.
6. Gộp cảnh báo lặp theo tài nguyên và fingerprint của diff.
7. Đặt thời gian tồn tại hoặc ngày rà soát lại cho ngoại lệ được bỏ qua.

Ignore rule nên hẹp và có thời hạn khi có thể. Bỏ qua cả tài nguyên hoặc cả nhánh cấu hình có thể che giấu thay đổi nguy hiểm.

## 10. Quyền sở hữu, cạnh tranh và vòng lặp ghi đè

Drift thường là dấu hiệu nhiều tác nhân cùng thay đổi một hệ thống. Nếu không xác định quyền sở hữu, controller có thể tạo ra vòng lặp:

~~~text
Controller A đặt replicas = 3
          |
          v
Controller B đặt replicas = 5
          |
          v
Controller A phát hiện drift và đặt lại = 3
          |
          v
Controller B phát hiện drift và đặt lại = 5
          |
          +---- lặp lại
~~~

Đây là một dạng controller conflict. Hậu quả có thể là:

- API nhận liên tục các lần cập nhật.
- Hệ thống dao động và không hội tụ.
- Audit log khó đọc, cảnh báo tăng đột biến.
- Tài nguyên hoặc dịch vụ liên tục khởi động lại.
- Người vận hành khó xác định nguồn thay đổi ban đầu.

Giải pháp là xác định một chủ sở hữu cho từng thuộc tính, dùng field ownership hoặc phân chia phạm vi quản lý, và định nghĩa cách phối hợp giữa controller. Nếu hai nguồn cần đóng góp vào cùng một trạng thái, hãy thiết kế một API hoặc policy tổng hợp để hợp nhất ý định trước khi controller thực hiện.

## 11. Drift và bảo mật

Một thay đổi ngoài luồng có thể là lỗi thao tác, nhưng cũng có thể là dấu hiệu tài khoản bị xâm phạm hoặc quyền truy cập quá rộng. Drift detection nên cung cấp đủ thông tin để điều tra:

- Tài nguyên và trường bị thay đổi.
- Giá trị trước và sau (nếu được phép lưu).
- Thời điểm quan sát và thời điểm thay đổi theo audit log.
- Actor, service account hoặc credential thực hiện thay đổi.
- Nguồn sự kiện: console, API, pipeline hay controller.
- Commit/configuration version tương ứng với desired state.
- Hành động reconcile đã chạy và kết quả.

Không nên ghi secret, token hoặc dữ liệu nhạy cảm vào diff log. Có thể ghi nhận fingerprint hoặc trạng thái thay đổi mà không lưu giá trị bí mật.

Với drift liên quan đến IAM, firewall, encryption, public access hoặc policy bảo mật, mức độ ưu tiên cần cao hơn thay đổi metadata thông thường. Tuy vậy, auto-remediation vẫn phải theo chính sách ứng phó sự cố: một thay đổi khẩn cấp có thể đang ngăn chặn tác động lớn hơn và cần được điều tra trước khi hoàn tác.

## 12. Thiết kế hệ thống phát hiện drift đáng tin cậy

Một thiết kế vận hành tốt nên có các thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| Desired-state source | Lưu cấu hình đã phê duyệt, phiên bản và phạm vi môi trường. |
| Observer | Đọc trạng thái thực tế với quyền tối thiểu cần thiết. |
| Normalizer | Chuẩn hóa default, đơn vị, thứ tự và trường động theo schema. |
| Diff engine | Tạo khác biệt theo resource path và field. |
| Ownership/policy layer | Xác định controller sở hữu trường và drift nào được phép. |
| Reconciler | Tạo kế hoạch và đưa trạng thái về mục tiêu khi được phép. |
| Audit/alerting | Ghi nhận nguồn thay đổi, lịch sử, cảnh báo và kết quả xử lý. |

### Polling và event-driven detection

**Polling** định kỳ đọc trạng thái thực tế rồi so sánh với desired state. Cách này đơn giản, có thể phát hiện cả những thay đổi không phát ra sự kiện mà hệ thống tiêu thụ được. Đổi lại, phát hiện có độ trễ theo chu kỳ và có thể tạo tải đọc lớn.

**Event-driven detection** nhận sự kiện từ audit log, watch API hoặc notification của provider. Cách này có thể phát hiện nhanh hơn và giúp xác định actor. Nhưng sự kiện có thể bị mất, đến trễ hoặc không bao phủ mọi loại thay đổi. Vì vậy, nhiều hệ thống kết hợp event để phát hiện nhanh với polling định kỳ để đối soát đầy đủ.

### Không chỉ so sánh một lần

Trạng thái có thể thay đổi giữa lúc observe và lúc apply. Đây là race condition:

1. Controller đọc thấy replicas = 5.
2. Người vận hành hoặc autoscaler đổi thành 6.
3. Controller áp dụng kế hoạch được tạo từ snapshot cũ và ghi replicas = 3.

Để giảm rủi ro, hệ thống có thể dùng resource version, ETag, generation, compare-and-swap hoặc optimistic concurrency nếu API hỗ trợ. Trước khi apply, kiểm tra phiên bản tài nguyên có còn như lúc lập kế hoạch không; nếu đã thay đổi, đọc lại và lập kế hoạch mới.

## 13. Kiểm thử drift detection và reconciliation

Kiểm thử không chỉ xác minh diff có được tạo. Cần kiểm tra cả cách hệ thống phân loại và xử lý drift.

### Kiểm thử phát hiện

- Tạo thay đổi ngoài luồng ở một field do controller sở hữu.
- Xóa tài nguyên cần có hoặc tạo thêm tài nguyên ngoài khai báo.
- Đổi giá trị sang một giá trị khác nhưng hợp lệ về schema.
- Thay đổi field động hoặc do provider default để xác nhận không báo drift giả.
- Mô phỏng API chậm, lỗi quyền hoặc dữ liệu quan sát stale.
- Kiểm tra thời gian từ lúc thay đổi đến lúc drift được phát hiện.

### Kiểm thử reconcile

- Xác nhận controller khôi phục đúng field thuộc quyền sở hữu.
- Xác nhận không ghi đè field do autoscaler hoặc controller khác quản lý.
- Chạy reconcile nhiều lần để kiểm tra idempotency và khả năng hội tụ.
- Mô phỏng thay đổi đồng thời giữa observe và apply.
- Kiểm tra hành vi khi apply thất bại một phần hoặc tài nguyên không còn tồn tại.
- Xác minh các hành động nguy hiểm cần approval theo policy.

### Kiểm thử adopt và ngoại lệ

- Xác nhận thay đổi được phê duyệt có thể cập nhật source of truth.
- Kiểm tra ignore rule chỉ áp dụng đúng tài nguyên và trường.
- Xác nhận ngoại lệ hết hạn hoặc có người chịu trách nhiệm rà soát.
- Đảm bảo xóa ignore rule sẽ làm drift thật xuất hiện lại trong lần kiểm tra sau.

### Đo lường vận hành

Theo dõi:

- Số tài nguyên có drift theo mức độ.
- Số diff mới, diff lặp và thời gian tồn tại của drift.
- Thời gian phát hiện (MTTD) và thời gian hội tụ/khắc phục.
- Tỷ lệ auto-remediation thành công và số lần retry.
- Số lần controller conflict hoặc update bị từ chối do version mismatch.
- Tỷ lệ cảnh báo sai và số ngoại lệ đang có hiệu lực.
- Số lần reconcile không tạo thay đổi (no-op), thể hiện trạng thái đã hội tụ.

## 14. Quy trình xử lý một drift trong thực tế

Khi nhận cảnh báo, có thể thực hiện theo trình tự:

1. **Xác nhận tài nguyên:** đúng môi trường, đúng ID và đúng phiên bản desired state đang áp dụng.
2. **Đọc diff:** trường nào thay đổi, giá trị mong muốn và giá trị quan sát khác nhau ra sao.
3. **Xác định nguồn:** ai hoặc hệ thống nào đã thay đổi; kiểm tra audit log và pipeline liên quan.
4. **Kiểm tra quyền sở hữu:** field này thuộc controller hiện tại hay autoscaler/controller khác?
5. **Đánh giá ý định:** thay đổi là trái phép, vô tình, khẩn cấp hay đã được phê duyệt?
6. **Chọn chính sách:** hoàn tác, adopt, yêu cầu duyệt, bỏ qua có thời hạn hoặc cô lập.
7. **Lập kế hoạch:** xem trước tác động, đặc biệt với thay đổi có thể xóa hoặc thay thế tài nguyên.
8. **Thực hiện và xác minh:** áp dụng thay đổi, quan sát lại trạng thái và xác nhận hội tụ.
9. **Cập nhật nguồn chuẩn:** nếu thay đổi được chấp nhận, cập nhật Git/configuration và ghi lại quyết định.
10. **Rà soát nguyên nhân:** điều chỉnh quyền truy cập, quy trình hoặc ownership để tránh drift lặp lại.

## Ghi nhớ

Drift là khác biệt có ý nghĩa giữa desired state và trạng thái thực tế sau khi đã xét đến trường động, quyền sở hữu và tiến trình hội tụ. Phát hiện đáng tin cậy cần nguồn sự thật rõ ràng, quan sát đủ mới, so sánh theo ngữ nghĩa và chính sách xử lý cụ thể. Controller chỉ nên tự sửa những trường nó sở hữu và những thay đổi được phép tự động khôi phục; thay đổi hợp lệ cần được adopt vào source of truth. Khi thiết kế, hãy kết hợp diff, audit, ownership, concurrency control, kiểm thử và đo thời gian hội tụ để hệ thống vừa phát hiện drift sớm vừa tránh ghi đè ngoài ý muốn.
