# Phát hiện và xử lý sai lệch do thay đổi thủ công

Trong mô hình GitOps, trạng thái mong muốn của hệ thống được khai báo trong Git và một controller liên tục đưa môi trường chạy về trạng thái đó. Tuy nhiên, production vẫn có thể bị thay đổi trực tiếp: người trực tăng số replica bằng lệnh kubectl, sửa biến môi trường trên một workload, đổi routing tại ingress, chỉnh cấu hình autoscaler hoặc xóa một resource để xử lý sự cố. Những thay đổi này có thể hữu ích trong thời điểm khẩn cấp, nhưng nếu không được ghi lại trong nguồn khai báo, chúng tạo ra **configuration drift** — sai lệch giữa trạng thái mong muốn và trạng thái thực tế.

Drift không chỉ là vấn đề “Git khác cluster”. Nó có thể làm lần reconcile tiếp theo ghi đè một điều chỉnh khẩn cấp, khiến hệ thống quay lại lỗi ban đầu hoặc xóa một tài nguyên mà người vận hành vừa tạo. Ngược lại, nếu controller không phát hiện hoặc không sửa drift, môi trường production có thể tiếp tục chạy với cấu hình không được review, không được kiểm thử và không có lịch sử thay đổi rõ ràng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nhóm cần xây dựng quy trình phát hiện, phân loại và xử lý drift có chủ đích. Quy trình đó phải xác định field nào do GitOps quản lý, thay đổi nào được phép tồn tại tạm thời, khi nào tự động reconcile, khi nào cần phê duyệt và cách đưa thay đổi khẩn cấp trở lại Git. Mục tiêu là giữ trạng thái production có thể giải thích, kiểm toán và tái tạo.

## 1. Desired state, live state và configuration drift

GitOps bắt đầu từ một trạng thái mong muốn (desired state) được mô tả bằng manifest, chart, template hoặc cấu hình khai báo trong Git. Pipeline có thể render các cấu hình theo môi trường, sau đó controller áp dụng chúng lên cluster hoặc hệ thống đích.

Cần phân biệt ba khái niệm:

- **Source state:** cấu hình được lưu trong Git, gồm commit, branch/tag và các overlay hoặc values được chọn.
- **Rendered desired state:** cấu hình cuối cùng sau khi áp dụng template, variable, overlay và policy cho một môi trường cụ thể.
- **Live state:** trạng thái tài nguyên mà API hoặc hệ thống đích hiện đang ghi nhận.

Drift xuất hiện khi live state khác rendered desired state ở những thuộc tính mà GitOps có trách nhiệm quản lý.

Ví dụ, Git khai báo Deployment có 3 replica, nhưng một người vận hành chạy lệnh scale trực tiếp và cluster hiện có 8 replica. Nếu trường replicas do GitOps quản lý, đây là drift. Nếu replicas được chủ động giao cho Horizontal Pod Autoscaler (HPA), giá trị live thay đổi theo metric có thể là hành vi dự kiến, không phải drift cần sửa.

Vì vậy, không thể chỉ so sánh toàn bộ YAML một cách máy móc. Cần biết ai sở hữu từng field và trường nào được phép do controller khác điều khiển.

## 2. Vì sao thay đổi thủ công xảy ra?

Thay đổi trực tiếp trên môi trường có thể đến từ nhiều nguyên nhân:

- Người trực xử lý sự cố cần tăng capacity hoặc tạm tắt một route.
- Một kỹ sư chỉnh cấu hình để kiểm tra giả thuyết.
- Một pipeline ngoài GitOps cập nhật cùng resource.
- Một operator hoặc controller khác tự thay đổi field.
- Admission webhook bổ sung hoặc sửa thuộc tính khi tạo resource.
- Autoscaler điều chỉnh replica hoặc số node.
- Cloud provider thay đổi field do platform quản lý.
- Một công cụ quản trị sửa resource mà không tạo commit Git.
- Một thay đổi thủ công được thực hiện trong lúc migration hoặc rollout đang diễn ra.

Không phải mọi thay đổi ngoài Git đều là sai phạm. Có thể có thay đổi hợp lệ do controller chuyên trách hoặc do nền tảng tự sinh. Vấn đề là thay đổi đó có nằm trong ownership contract đã định nghĩa hay không, và có được ghi nhận theo đúng quy trình hay không.

## 3. Tác động của drift tới triển khai

Drift không được phát hiện có thể gây ra các hậu quả sau:

- Môi trường production khác cấu hình đã review và kiểm thử.
- Lần sync tiếp theo ghi đè một hotfix hoặc điều chỉnh khẩn cấp.
- Controller tự tạo lại resource vừa bị xóa thủ công.
- Prune xóa resource thuộc inventory quản lý khi nó không còn trong desired state; resource tạo ngoài Git chỉ bị ảnh hưởng nếu controller nhận diện nó thuộc phạm vi quản lý.
- Hai controller liên tục ghi đè cùng một field.
- Rollback hoặc tái tạo môi trường cho kết quả khác với môi trường đang chạy.
- Sự cố tái diễn vì nguyên nhân đã sửa trực tiếp nhưng chưa được ghi vào Git.
- Audit không xác định được ai thay đổi cấu hình và vì sao.
- Môi trường staging và production dần khác nhau dù cùng được cho là dùng một release.

Một thay đổi trực tiếp có thể giúp phục hồi dịch vụ trong vài phút, nhưng nếu không được chuyển thành commit hoặc được hoàn nguyên có chủ đích, nó tạo ra khoản nợ vận hành và khiến lần triển khai sau khó dự đoán.

## 4. GitOps controller phát hiện và xử lý drift như thế nào?

Một controller GitOps thường thực hiện vòng lặp reconcile:

1. Đọc revision nguồn đã cấu hình.
2. Render manifest hoặc desired state cho môi trường.
3. Đọc live state từ hệ thống đích.
4. So sánh các thuộc tính được quản lý.
5. Tính toán phần khác biệt.
6. Tùy policy, cảnh báo, yêu cầu phê duyệt hoặc áp dụng thay đổi.
7. Lặp lại theo chu kỳ hoặc khi nhận sự kiện.

Vòng lặp này giúp trạng thái không bị phụ thuộc vào một lần chạy pipeline. Nếu có người thay đổi resource sau khi sync, controller có thể phát hiện trong lần kiểm tra kế tiếp.

~~~mermaid
flowchart TD
    A["Git revision được chọn"] --> B["Render desired state"]
    B --> C["Đọc live state"]
    C --> D["So sánh field thuộc quyền quản lý"]
    D --> E{"Có drift?"}
    E -->|Không| F["Đánh dấu Synced / Healthy theo policy"]
    E -->|Có| G["Phân loại và ghi nhận diff"]
    G --> H{"Chính sách xử lý"}
    H -->|Alert only| I["Cảnh báo và chờ người xử lý"]
    H -->|Manual approval| J["Tạo yêu cầu review/sync"]
    H -->|Auto reconcile| K["Áp dụng desired state"]
    I --> L["Cập nhật Git hoặc hoàn nguyên thay đổi"]
    J --> L
    K --> M["Xác minh live state sau reconcile"]
    L --> B
    M --> D
~~~

Tên trạng thái và thời điểm kiểm tra khác nhau giữa các sản phẩm. Một số controller phát hiện drift qua polling định kỳ, một số kết hợp watch event và periodic resync. Không nên giả định thay đổi thủ công sẽ được phát hiện tức thì; cần biết chu kỳ, độ trễ và điều kiện refresh của công cụ đang dùng.

## 5. Phân biệt drift thật với khác biệt được mong đợi

So sánh desired và live state có thể tạo ra diff không cần sửa. Một số field do API server, admission controller hoặc controller chuyên biệt tự quản lý.

Ví dụ:

- metadata.resourceVersion, UID và thời điểm tạo do Kubernetes API server quản lý.
- status phản ánh trạng thái quan sát được, không phải cấu hình desired.
- HPA quản lý số replica trong khi GitOps quản lý phần còn lại của Deployment.
- Service mesh sidecar injector thêm container hoặc annotation.
- Certificate controller cập nhật secret và thời hạn chứng chỉ.
- Một controller chuyên dụng cập nhật status hoặc endpoint.
- Cloud provider gán địa chỉ IP hoặc giá trị mặc định.
- Một webhook chuẩn hóa cấu hình khi resource được tạo.

Nếu coi mọi khác biệt là drift cần ghi đè, controller có thể liên tục sửa một field mà thành phần khác cần quản lý. Điều này tạo reconcile loop, cảnh báo giả hoặc làm hỏng hành vi của operator.

Cần định nghĩa rõ:

- Field nào thuộc GitOps.
- Field nào thuộc controller khác.
- Field nào do API server sinh ra.
- Field nào được phép khác trong giới hạn đã xác định.
- Field nào cần cảnh báo nhưng không tự sửa.
- Field nào tuyệt đối không được thay đổi thủ công.

Việc bỏ qua diff phải có lý do và phạm vi rõ ràng. Không nên ignore toàn bộ resource chỉ vì một vài field động.

## 6. Resource ownership và field ownership

Một hệ thống có thể có nhiều controller cùng tương tác với một resource. Để tránh tranh chấp, cần phân định quyền sở hữu ở cấp resource và cấp field.

Ví dụ với một Deployment:

- GitOps quản lý image, command, environment, resource requests/limits và pod template.
- HPA quản lý số replica.
- Kubernetes quản lý status và các metadata hệ thống.
- Admission webhook có thể bổ sung sidecar hoặc security context theo policy.

Nếu GitOps và HPA cùng quản lý replicas, controller có thể liên tục đưa số replica về giá trị khác với autoscaler mong muốn. Đây là xung đột ownership, không đơn thuần là một thao tác cần chạy sync nhiều lần.

Khi dùng Kubernetes Server-Side Apply, managedFields có thể giúp xem manager nào đang sở hữu field. Tuy nhiên, managedFields không thay thế ownership contract của tổ chức; nó chỉ là dữ liệu kỹ thuật hỗ trợ điều tra.

Một nguyên tắc thực tế là mỗi field quan trọng nên có một chủ sở hữu rõ ràng. Nếu ownership thay đổi, cần cập nhật manifest, cấu hình controller và quy trình vận hành cùng lúc.

## 7. Phân loại drift theo mức độ rủi ro

Không phải drift nào cũng cần phản ứng giống nhau. Có thể phân loại theo tác động và ý định.

| Nhóm drift | Ví dụ | Hướng xử lý |
|---|---|---|
| Drift vận hành khẩn cấp | Tăng replica để giảm tải | Giữ tạm trong thời gian giới hạn, ghi nhận và chuyển thay đổi vào Git hoặc hoàn nguyên |
| Drift cấu hình không được phê duyệt | Sửa image hoặc command trực tiếp | Cảnh báo mức cao, xác định actor và reconcile theo policy |
| Drift do controller khác | HPA thay đổi replicas | Sửa ownership hoặc ignore đúng field có chủ đích |
| Drift do nền tảng | API server thêm metadata | Loại khỏi so sánh theo cơ chế chuẩn |
| Drift bảo mật | Mở rộng quyền RBAC, đổi network policy | Ưu tiên xử lý, kiểm tra audit và khôi phục policy đã phê duyệt |
| Drift dữ liệu hoặc stateful resource | Thay đổi PVC, storage class hoặc database config | Đánh giá ảnh hưởng dữ liệu trước khi reconcile |
| Drift ngoài dự kiến do pipeline khác | Một công cụ khác cập nhật cùng resource | Dừng xung đột, xác định source of truth và hợp nhất quy trình |

Mức độ nghiêm trọng nên xét cả phạm vi, khả năng gây gián đoạn và khả năng mất dữ liệu. Một thay đổi replica có thể dễ đảo ngược; một thay đổi storage hoặc quyền truy cập có thể gây hậu quả lớn hơn nhiều.

## 8. Các chế độ phát hiện và reconcile

Nhóm cần chọn chế độ phản ứng phù hợp với từng môi trường và loại resource.

### Alert-only

Controller phát hiện drift và cảnh báo nhưng không tự thay đổi live state. Chế độ này phù hợp khi:

- Môi trường có thao tác khẩn cấp thường xuyên.
- Resource có tác dụng phụ khó đảo ngược.
- Nhóm đang đánh giá ownership hoặc mức độ an toàn của auto-heal.
- Một thay đổi cần điều tra trước khi sửa.

Alert-only không có nghĩa là bỏ mặc drift. Cần có người nhận cảnh báo, thời hạn xử lý và cách ghi nhận quyết định.

### Manual approval

Controller hiển thị diff và chờ người có thẩm quyền xác nhận trước khi sync. Chế độ này tạo điểm kiểm soát cho production hoặc thay đổi có rủi ro cao.

Người duyệt cần xem:

- Revision Git và nguồn render.
- Resource và field sẽ thay đổi.
- Live state hiện tại.
- Tác động dự kiến.
- Có thao tác prune hoặc restart hay không.
- Có ảnh hưởng tới dữ liệu hoặc traffic không.

### Auto-reconcile

Controller tự đưa live state về desired state khi phát hiện drift. Chế độ này hữu ích cho cấu hình stateless, có thể tái tạo và có contract ownership rõ ràng.

Auto-reconcile giúp sửa sai lệch nhanh, nhưng cũng có thể ghi đè một điều chỉnh khẩn cấp chưa được ghi vào Git. Với resource quan trọng, cần xác định rõ policy, điểm dừng, cảnh báo và quy trình break-glass trước khi bật.

### Auto-reconcile có điều kiện

Một số hệ thống có thể tự sửa nhóm field an toàn nhưng yêu cầu phê duyệt hoặc chỉ cảnh báo với field rủi ro cao. Đây là cách tiếp cận phù hợp khi resource có nhiều nhóm thuộc tính với mức tác động khác nhau.

## 9. Phát hiện drift bằng diff có thể giải thích

Một cảnh báo chỉ nói “resource OutOfSync” thường chưa đủ để người trực ra quyết định. Diff nên cho biết:

- Resource nào bị thay đổi.
- Namespace, cluster hoặc môi trường nào bị ảnh hưởng.
- Field nào khác desired state.
- Giá trị mong muốn và giá trị live.
- Revision Git dùng để so sánh.
- Thời điểm phát hiện và actor nếu audit có dữ liệu.
- Controller hoặc manager nào có thể sở hữu field.
- Thay đổi có gây restart, traffic shift, prune hoặc data impact không.

Ví dụ:

~~~diff
spec:
  replicas:
-   3
+   8
~~~

Diff này cho biết số replica live đang là 8 trong khi desired state là 3. Nhưng trước khi sửa, cần xác minh replicas có thuộc quyền GitOps hay đang được HPA quản lý. Nếu người trực tăng replica để xử lý traffic spike, auto-sync ngay có thể làm capacity giảm trong khi sự cố vẫn đang diễn ra.

Diff nên được tạo từ rendered desired state đúng môi trường. So sánh file template chưa render với live state có thể đưa ra kết luận sai vì bỏ qua values, overlays hoặc biến môi trường.

## 10. Phát hiện theo chu kỳ và theo sự kiện

Có hai cách phổ biến để phát hiện drift:

- **Periodic comparison:** controller định kỳ đọc desired và live state rồi tính diff.
- **Event-driven detection:** hệ thống nhận sự kiện khi resource thay đổi và kích hoạt kiểm tra.

Periodic comparison đơn giản và có thể phát hiện thay đổi mà event đã bị bỏ lỡ. Event-driven detection giúp phản ứng nhanh hơn nhưng cần xử lý event trùng, trễ hoặc mất.

Một thiết kế đáng tin cậy thường kết hợp cả hai: event giúp phát hiện sớm, periodic resync giúp xác nhận trạng thái cuối. Cần đặt chu kỳ phù hợp với tải API server và mức độ khẩn cấp. Polling quá thường xuyên có thể tạo áp lực không cần thiết; polling quá thưa làm drift tồn tại lâu.

Cần đo thời gian từ lúc thay đổi live state tới lúc phát hiện, từ lúc phát hiện tới lúc quyết định, và từ lúc quyết định tới khi reconcile hoàn tất.

## 11. Quy trình xử lý thay đổi thủ công hợp lệ

Trong sự cố, có thể cần thay đổi trực tiếp để giảm tác động nhanh hơn quy trình Git review thông thường. Đây là break-glass operation.

Một quy trình break-glass nên có:

1. Lý do và người chịu trách nhiệm.
2. Phạm vi resource/field được phép thay đổi.
3. Thời hạn hiệu lực hoặc điều kiện kết thúc.
4. Cách ghi lại giá trị trước và sau thay đổi.
5. Quyền truy cập khẩn cấp có giới hạn.
6. Cách ngăn controller ghi đè trong lúc xử lý nếu cần.
7. Cách xác minh dịch vụ sau thay đổi.
8. Bước chuyển thay đổi vào Git hoặc hoàn nguyên.
9. Audit record và review sau sự cố.

Không nên vô hiệu hóa toàn bộ GitOps controller một cách tùy tiện. Nếu cần tạm dừng reconcile, phạm vi và thời hạn phải cụ thể, có người chịu trách nhiệm và có cảnh báo khi hết hạn.

### Chuyển hotfix vào Git

Sau khi hệ thống ổn định:

- So sánh live state với revision Git hiện tại.
- Xác định phần thay đổi nào cần giữ.
- Cập nhật manifest hoặc values trong nhánh phù hợp.
- Review diff và kiểm tra policy.
- Merge theo quy trình phê duyệt.
- Xác nhận controller đã reconcile tới revision mới.
- Gỡ trạng thái tạm dừng hoặc ngoại lệ nếu đã dùng.
- Lưu liên kết giữa incident, commit và thay đổi production.

Nếu hotfix không còn cần thiết, hãy hoàn nguyên live state theo policy và xác nhận controller hội tụ. Không nên để một thay đổi tạm thời tồn tại vô thời hạn chỉ vì sự cố đã kết thúc.

## 12. Khi nào nên tự động sửa drift?

Auto-heal phù hợp khi điều kiện sau được đáp ứng:

- Desired state đã được review và đáng tin cậy.
- Field bị drift thuộc quyền GitOps.
- Thay đổi có thể đảo ngược hoặc tái tạo an toàn.
- Không có thao tác khẩn cấp đang được phê duyệt.
- Reconcile không gây mất dữ liệu hoặc gián đoạn vượt mức chấp nhận.
- Controller có đủ quyền và có audit.
- Có cách xác minh trạng thái sau khi sửa.

Ví dụ, một ConfigMap stateless bị sửa trực tiếp ngoài Git có thể được tự động khôi phục nếu ứng dụng có khả năng rollout an toàn. Nhưng việc tự động xóa một PVC hoặc sửa storage configuration không nên được bật chỉ vì controller có thể làm điều đó.

Auto-heal phải gắn với resource class hoặc field policy. Không nên đặt một cờ “self-heal” toàn cục mà không đánh giá tác động của từng loại resource.

## 13. Cẩn trọng với prune và resource bị xóa thủ công

Prune là hành vi xóa resource live không còn xuất hiện trong desired state hoặc không còn được quản lý theo policy. Nó có thể là bước dọn tài nguyên hợp lệ, nhưng cũng là hành động có tác động lớn.

Có hai trường hợp khác nhau:

- Resource bị xóa thủ công nhưng vẫn còn trong Git: controller có thể tạo lại resource nếu policy cho phép.
- Resource bị tạo thủ công nhưng không có trong Git: controller có thể bỏ qua hoặc prune nó tùy cấu hình ownership và prune policy.

Cần đặc biệt cẩn trọng với:

- PersistentVolumeClaim và PersistentVolume.
- Database, bucket hoặc storage có dữ liệu.
- Namespace chứa nhiều ứng dụng.
- Secret và certificate.
- Resource dùng chung giữa nhiều controller.
- Resource có finalizer hoặc dependency chưa được giải phóng.

Trước khi bật prune tự động, cần xác minh inventory, ownership, deletion policy, finalizer và cơ chế backup. Có thể yêu cầu phê duyệt cho resource stateful hoặc loại trừ chúng khỏi prune tự động theo quy tắc cụ thể.

## 14. Tránh xung đột giữa GitOps và autoscaler/controller khác

Một nguyên nhân drift phổ biến là nhiều controller cùng ghi một field.

Ví dụ, manifest Git khai báo replicas: 3. HPA tăng replicas lên 7 khi CPU cao. Nếu GitOps tiếp tục áp desired replicas: 3, HPA lại tăng lên 7. Hai controller có thể liên tục ghi đè nhau hoặc tạo cảnh báo OutOfSync không có ý nghĩa.

Cách xử lý là giao ownership rõ ràng:

- GitOps quản lý Deployment template và cấu hình ứng dụng.
- HPA quản lý số replica.
- GitOps không áp đặt field replicas nếu field đó được giao cho HPA, hoặc cấu hình diff ignore đúng trường theo công cụ.
- HPA có min/max và metric phù hợp.
- Quy trình thay đổi min/max của HPA vẫn đi qua Git.

Tương tự, cần phân định quyền sở hữu với certificate controller, service mesh, operator database, external-dns, secrets operator và admission webhook.

Không nên ignore toàn bộ resource để tránh cảnh báo. Việc đó có thể che giấu thay đổi trái phép ở image, security context, RBAC hoặc network policy.

## 15. Drift ở cấu hình bảo mật cần ưu tiên cao

Một thay đổi thủ công về bảo mật có thể tạo rủi ro ngay cả khi ứng dụng vẫn hoạt động bình thường.

Ví dụ:

- Thêm quyền cluster-admin cho service account.
- Mở network policy cho toàn bộ nguồn truy cập.
- Đổi image sang tag không xác định.
- Tắt pod security controls.
- Gắn secret khác môi trường.
- Mở cổng quản trị ra ngoài.
- Tắt TLS hoặc thay certificate không được phê duyệt.

Các thay đổi này cần cảnh báo ưu tiên cao, audit actor và thời điểm. Có thể dùng policy engine hoặc admission control để ngăn một số cấu hình không hợp lệ ngay từ lúc ghi vào API.

Nếu drift bảo mật được phát hiện, không nên tự động sửa mà bỏ qua điều tra. Cần xác định đây là thay đổi khẩn cấp có phê duyệt, lỗi cấu hình hay hành vi trái phép. Sau khi đánh giá, khôi phục policy đã được duyệt và ghi nhận sự cố.

## 16. Quản lý secret và tránh lộ dữ liệu trong diff

Diff là công cụ quan trọng nhưng có thể chứa giá trị nhạy cảm. Nếu một Secret bị sửa, hiển thị toàn bộ giá trị trước/sau trong UI, log hoặc notification có thể làm lộ credential.

Nên:

- Redact secret value trong diff và log.
- Chỉ hiển thị metadata, hash hoặc trạng thái version khi phù hợp.
- Hạn chế quyền xem diff của resource nhạy cảm.
- Không lưu plaintext secret trong Git.
- Dùng secret manager hoặc encryption-at-rest theo mô hình được chọn.
- Ghi nhận secret version hoặc reference thay vì nội dung.
- Kiểm tra audit access khi có thay đổi secret.

Một thay đổi secret có thể gây lỗi kết nối hoặc yêu cầu restart workload. Reconcile cần có kế hoạch rollout và xác minh ứng dụng sử dụng đúng version mới.

## 17. Quan sát drift và đo thời gian hội tụ

Một quy trình drift management cần metric để biết sai lệch tồn tại bao lâu và xử lý có hiệu quả hay không.

Các chỉ số hữu ích:

- Số resource OutOfSync theo cluster, namespace và ứng dụng.
- Số field drift theo mức độ rủi ro.
- Thời gian từ thay đổi tới phát hiện.
- Thời gian từ phát hiện tới reconcile.
- Thời gian từ reconcile tới Healthy/Synced.
- Số lần auto-heal thành công và thất bại.
- Số drift được xác nhận là expected/controller-managed.
- Số break-glass exception còn hiệu lực.
- Số resource bị prune.
- Số xung đột field ownership.
- Số lần drift tái diễn sau khi đã sửa.

Log nên chứa resource identity, Git revision, controller, field path, actor nếu xác định được và quyết định xử lý. Không ghi secret value hoặc toàn bộ dữ liệu nhạy cảm.

Dashboard cần phân biệt “drift đang chờ xử lý”, “đang reconcile”, “đã hội tụ” và “được chấp nhận tạm thời”. Nếu chỉ có một màu đỏ OutOfSync, người trực khó biết việc gì cần ưu tiên.

## 18. Ngăn drift tái diễn bằng quyền và quy trình

Phát hiện drift là lớp kiểm soát sau thay đổi. Phòng ngừa giúp giảm số lần phải xử lý.

Các biện pháp:

- Dùng RBAC giới hạn quyền ghi trực tiếp vào production.
- Dành quyền thay đổi resource cho GitOps controller và nhóm vận hành có trách nhiệm.
- Cấp quyền break-glass có thời hạn và audit.
- Dùng admission policy để chặn cấu hình không đáp ứng tiêu chuẩn.
- Không cho nhiều pipeline quản lý cùng một resource.
- Chuẩn hóa cách khai báo environment overlay và values.
- Bắt buộc mọi hotfix phải có issue/incident reference.
- Tự động tạo ticket hoặc PR từ thay đổi trực tiếp khi công cụ hỗ trợ.
- Review định kỳ quyền truy cập và các ngoại lệ còn tồn tại.
- Xóa quyền tạm sau khi kết thúc sự cố.

Không nên cấm mọi thao tác trực tiếp trong mọi tình huống nếu tổ chức cần break-glass để phục hồi. Điều quan trọng là quyền khẩn cấp phải có giới hạn, được ghi nhận và có bước đưa trạng thái về nguồn quản lý.

## 19. Ví dụ: phát hiện replica bị thay đổi thủ công

Git khai báo một Deployment có 3 replica. Trong một đợt traffic tăng, người trực dùng lệnh scale trực tiếp lên 8 replica để giảm độ trễ. Sau vài phút, GitOps controller phát hiện live state khác desired state.

Nhóm xử lý theo quy trình:

1. Xác định diff: desired replicas là 3, live replicas là 8.
2. Kiểm tra audit để biết actor, thời điểm và lý do.
3. Xác minh HPA có quản lý replicas hay không.
4. Nếu đây là break-glass hợp lệ, đánh dấu ngoại lệ có thời hạn và tránh auto-reconcile ghi đè khi incident còn diễn ra.
5. Theo dõi capacity, latency và database connection để xác định mức replica phù hợp.
6. Nếu cần giữ 8 replica, cập nhật cấu hình nguồn hoặc HPA policy trong Git.
7. Review và merge thay đổi theo quy trình.
8. Xác nhận controller hội tụ tới revision mới.
9. Nếu không cần giữ thay đổi, hoàn nguyên theo kế hoạch và xác minh dịch vụ.
10. Gỡ ngoại lệ và đóng audit record.

~~~mermaid
sequenceDiagram
    participant Op as Người trực
    participant Cluster as Cluster
    participant Git as Git repository
    participant Ctrl as GitOps controller
    participant Obs as Dashboard
    Op->>Cluster: Scale Deployment lên 8 replica
    Ctrl->>Cluster: Đọc live state
    Ctrl->>Git: Đọc desired state (3 replica)
    Ctrl->>Ctrl: Phát hiện drift
    Ctrl->>Obs: Cảnh báo OutOfSync và diff
    Op->>Obs: Xác minh lý do và audit
    Op->>Git: Tạo thay đổi replicas/HPA đã review
    Git-->>Ctrl: Revision mới
    Ctrl->>Cluster: Reconcile theo desired state mới
    Ctrl->>Obs: Báo trạng thái hội tụ
~~~

Nếu HPA mới là chủ sở hữu replicas, cách sửa đúng là cập nhật HPA hoặc bỏ field replicas khỏi phần do GitOps áp dụng. Không nên buộc GitOps và HPA tranh nhau ghi cùng một giá trị.

## 20. Ví dụ: drift do hotfix network policy

Giả sử một service không thể gọi dependency sau khi triển khai. Người trực tạm mở ingress rule trực tiếp trên cluster để khôi phục traffic. Sau đó controller phát hiện NetworkPolicy khác desired state.

Nhóm cần:

- Xác minh rule được thêm có đúng nguồn, cổng và protocol cần thiết không.
- Kiểm tra audit và incident để xác định người thực hiện.
- Đánh giá rủi ro bảo mật của rule tạm.
- Nếu rule hợp lệ, cập nhật manifest Git với phạm vi tối thiểu.
- Chạy policy check và review trước khi merge.
- Reconcile và xác minh traffic hoạt động.
- Nếu rule không còn cần, hoàn nguyên và kiểm tra connectivity.
- Đặt thời hạn rõ cho ngoại lệ nếu chưa thể chuyển ngay vào Git.

Không nên chỉ tắt drift detection cho NetworkPolicy để loại bỏ cảnh báo. Điều đó có thể che giấu một thay đổi mở rộng quyền truy cập ngoài ý muốn.

## 21. Runbook xử lý drift

Khi nhận cảnh báo drift, người trực có thể thực hiện theo trình tự:

1. Xác định cluster, namespace, application và resource bị ảnh hưởng.
2. Ghi nhận Git revision và rendered desired state đang được áp dụng.
3. Xem diff theo field, không chỉ trạng thái tổng quát.
4. Xác định field ownership và controller có liên quan.
5. Kiểm tra audit log, actor, thời điểm và ticket/incident.
6. Phân loại drift: expected, break-glass, accidental, conflicting controller hoặc security-sensitive.
7. Đánh giá tác động nếu auto-reconcile ngay.
8. Chọn alert-only, manual approval, auto-reconcile hoặc tạm dừng có giới hạn.
9. Nếu giữ thay đổi, cập nhật nguồn Git; nếu không, hoàn nguyên live state theo kế hoạch.
10. Xác minh trạng thái sau reconcile và ghi nhận kết quả.
11. Gỡ ngoại lệ tạm và rà soát nguyên nhân tái diễn.

Nếu không xác định được ownership hoặc tác động, không nên chạy sync/prune mù. Hãy kiểm tra dependency và resource state trước khi thực hiện thay đổi có thể phá hủy.

## 22. Thiết kế policy ignore diff có kiểm soát

Một số field cần được loại khỏi so sánh vì chúng do controller khác hoặc API server quản lý. Tuy nhiên, ignore rule quá rộng làm giảm khả năng phát hiện thay đổi trái phép.

Một ignore rule tốt nên:

- Chỉ áp dụng cho resource cụ thể hoặc nhóm resource có cùng ownership.
- Chỉ bỏ qua field path cụ thể.
- Có lý do và chủ sở hữu được ghi nhận.
- Có kiểm thử để bảo đảm field nhạy cảm khác vẫn được so sánh.
- Có thời hạn review hoặc điều kiện loại bỏ.
- Không che giấu thay đổi image, command, RBAC, security context hoặc network policy ngoài ý muốn.

Ví dụ, bỏ qua trường replicas khi HPA sở hữu field này có thể hợp lý. Bỏ qua toàn bộ spec của Deployment thì không, vì nó có thể che giấu thay đổi image hoặc quyền chạy container.

## 23. Phân biệt drift với rollout chưa hội tụ

Một ứng dụng đang rolling update có thể tạm thời có replica cũ và mới cùng tồn tại. Đây không nhất thiết là drift. Nó có thể là trạng thái chuyển tiếp hợp lệ trong quá trình controller thực hiện desired state.

Cần phân biệt:

- **Desired state mismatch:** spec live khác cấu hình mong muốn.
- **Progressing:** controller đang thực hiện thay đổi theo desired state.
- **Unhealthy:** resource không đạt điều kiện sức khỏe.
- **Drift:** field thuộc quyền quản lý đã bị thay đổi ngoài quá trình reconcile mong đợi.
- **Stale observation:** công cụ đang hiển thị dữ liệu chưa được refresh.

Trước khi kết luận drift, cần xem generation, observedGeneration, rollout status và trạng thái controller. Nếu chỉ nhìn số replica tại một thời điểm giữa rollout, có thể tạo cảnh báo sai.

Tương tự, một resource có thể đã được cập nhật spec nhưng Pod chưa thay đổi vì rollout đang chờ readiness hoặc capacity. Đây là vấn đề tiến độ triển khai, không nhất thiết là drift.

## 24. Git là nguồn chuẩn nhưng cần xác định revision chính xác

Nói “Git là source of truth” chưa đủ nếu không biết revision và quy trình chọn nguồn.

Cần xác định:

- Branch, tag hoặc commit nào được môi trường theo dõi.
- Overlay hoặc values nào áp dụng cho môi trường.
- Renderer và phiên bản tool nào tạo manifest.
- Secret reference và external configuration nào tham gia render.
- Policy nào quyết định prune và auto-heal.
- Cách xử lý khi branch bị force-push hoặc revision bị thu hồi.
- Cách ghi nhận artifact digest liên kết với cấu hình triển khai.

Một drift report nên chỉ ra desired state được render từ commit cụ thể. Nếu controller theo dõi branch đang thay đổi, cùng một đường dẫn có thể cho kết quả khác theo thời gian. Với production, nên có release revision rõ ràng và audit được.

## 25. Kiểm thử drift và reconcile trước production

Trước khi bật auto-heal, cần thử trong môi trường tương đương:

- Sửa field do GitOps sở hữu và xác nhận drift được phát hiện.
- Sửa field do HPA hoặc controller khác sở hữu và xác nhận không có reconcile loop.
- Xóa resource trong Git và kiểm tra prune policy.
- Xóa resource live vẫn còn trong Git và kiểm tra hành vi tạo lại.
- Tạo resource thủ công ngoài Git và kiểm tra inventory/ownership.
- Thay đổi một field bảo mật và xác nhận cảnh báo phù hợp.
- Tạo diff chứa Secret và kiểm tra redaction.
- Mất kết nối Git hoặc API server rồi phục hồi.
- Tạm dừng reconcile trong break-glass và xác minh thời hạn/alert.
- Cập nhật Git trong khi một thay đổi thủ công đang diễn ra.
- Kiểm tra controller không ghi đè field do controller khác quản lý.

Nên bắt đầu với alert-only, quan sát false positive và xác minh ownership. Sau đó mới bật auto-reconcile cho nhóm resource có rủi ro thấp và mở rộng dần.

## 26. Những nhầm lẫn thường gặp

**“Mọi khác biệt giữa Git và cluster đều là drift.”** Một số field do HPA, API server, webhook hoặc operator quản lý. Cần so sánh theo ownership.

**“Auto-heal luôn an toàn.”** Auto-heal có thể ghi đè hotfix đang cần thiết hoặc gây tác động lên resource stateful. Cần policy theo resource và field.

**“Thay đổi thủ công nào cũng trái phép.”** Break-glass có thể cần thiết khi production gặp sự cố. Thay đổi đó phải có lý do, thời hạn và bước đồng bộ lại vào Git.

**“Tắt reconcile sẽ giữ nguyên hệ thống mãi mãi.”** Tạm dừng chỉ trì hoãn vòng lặp; cần thời hạn, cảnh báo và người chịu trách nhiệm bật lại.

**“Ignore diff toàn resource là cách giải quyết xung đột.”** Cách này che giấu cả những field quan trọng. Chỉ bỏ qua field được controller khác sở hữu.

**“Sync thành công nghĩa là ứng dụng khỏe.”** Sync chỉ cho biết desired state đã được áp dụng theo cơ chế controller. Cần kiểm tra readiness, traffic và kết quả nghiệp vụ.

**“Prune chỉ xóa tài nguyên thừa vô hại.”** Prune có thể xóa storage, Secret hoặc resource dùng chung. Cần ownership, backup và policy riêng.

**“Một drift được sửa là vấn đề đã kết thúc.”** Nếu nguyên nhân là quyền ghi trực tiếp hoặc nhiều controller cùng sở hữu field, drift sẽ tái diễn.

## 27. Checklist quản lý drift do thay đổi thủ công

Trước khi vận hành GitOps trong production, nhóm nên xác nhận:

- Desired state được render từ commit/revision cụ thể chưa?
- Resource và field ownership đã được phân định chưa?
- Controller nào khác được phép thay đổi resource?
- Chu kỳ phát hiện drift và thời gian hội tụ đã được xác định chưa?
- Diff có chỉ rõ resource, field, desired value và live value không?
- Secret và dữ liệu nhạy cảm có được redacted không?
- Có phân loại drift theo mức độ rủi ro không?
- Alert-only, manual approval và auto-reconcile được chọn theo resource class chưa?
- Auto-heal có tránh ghi đè thao tác break-glass đang diễn ra không?
- Break-glass có lý do, người chịu trách nhiệm, thời hạn và audit không?
- Hotfix có quy trình chuyển trở lại Git không?
- Prune có được bảo vệ cho stateful/shared resources không?
- Ignore rule có giới hạn field, lý do và lịch review không?
- RBAC và admission policy có giảm thay đổi ngoài quy trình không?
- Dashboard đo thời gian phát hiện, thời gian reconcile và drift tái diễn không?
- Đã kiểm thử controller conflict, rollout in-progress và mất kết nối chưa?
- Runbook có bước xác minh trước và sau khi reconcile không?

## 28. Kết nối drift management với vòng đời triển khai

GitOps giúp biến cấu hình môi trường thành một phần có version và có thể review của quá trình triển khai. Nhưng khi có thay đổi trực tiếp trên production, hệ thống cần phát hiện và xử lý sai lệch theo ownership và mức độ rủi ro.

Một quy trình hiệu quả render desired state từ revision xác định, so sánh với live state ở cấp field, phân biệt drift thật với thay đổi do controller khác, rồi chọn cảnh báo, phê duyệt hoặc tự động reconcile. Với break-glass, nhóm cần ghi nhận lý do, giới hạn thời gian và chuyển thay đổi hợp lệ trở lại Git. Với thay đổi không được chấp nhận, cần hoàn nguyên có kiểm soát và xác minh dịch vụ sau đó.

Khi drift detection, field ownership, audit, prune policy và auto-heal được thiết kế cùng nhau, GitOps có thể giữ môi trường hội tụ mà vẫn hỗ trợ xử lý sự cố. Người vận hành biết trạng thái nào là mong muốn, ai có quyền thay đổi và điều gì sẽ xảy ra khi controller chạy vòng reconcile tiếp theo.

