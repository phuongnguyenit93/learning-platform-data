# Hiểu cách trạng thái tài nguyên đóng góp vào sức khỏe Application

## Mục tiêu bài học

Sau bài này, bạn có thể lần từ health tổng thể của Application tới resource đang đóng góp trạng thái, phân biệt resource khai báo trực tiếp với đối tượng con trong cây và đọc message/status làm bằng chứng. Bạn cũng sẽ hiểu những giới hạn khi dùng Healthy làm tiêu chí hoàn tất triển khai.

Bài thuộc chương **Sức khỏe ứng dụng** của module `DEVOPS_ARGO_CD`. Trọng tâm là mô hình tổng hợp và cách quan sát, chưa yêu cầu viết health check tùy chỉnh cho một operator cụ thể.

## 1. Health tổng thể bắt nguồn từ đánh giá tài nguyên

Argo CD đánh giá sức khỏe của các loại tài nguyên được hỗ trợ, rồi dùng những kết quả phù hợp để xác định health của Application.

```text
Trạng thái live của resource
       → health check tương ứng loại resource/cấu hình
         → resource health và message
           → tổng hợp cho Application
```

Một Application có nhiều Deployment, Service và PVC không được đánh giá chỉ bằng việc đối tượng Application đã tồn tại. Phải xem những resource nào đang đóng góp và health check của chúng đọc dữ liệu gì.

Tài liệu Argo CD mô tả Application health suy ra từ các resource trực tiếp thể hiện trong source; resource health được tính từ thông tin của chính đối tượng đó. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#health-checks).

Cụm “trực tiếp” ở đây là quan hệ với tập tài nguyên Application quản lý, không có nghĩa mọi resource đều có Kubernetes ownerReference trỏ tới đối tượng Application.

## 2. Phân biệt health, sync và operation

| Thông tin | Câu hỏi chính |
| --- | --- |
| Sync status | Live có phù hợp target theo quy tắc so sánh hiện hành không? |
| Resource health | Đối tượng đang ở trạng thái nào theo health check áp dụng? |
| Application health | Những resource tham gia tổng hợp đang cho kết quả chung nào? |
| Operation | Thao tác sync vừa/chưa hoàn thành với kết quả gì? |
| Kiểm tra chức năng | Ứng dụng có thực hiện đúng hành vi cần kiểm chứng không? |

Ví dụ một Deployment đã nhận đúng image mới nên target/live khớp, nhưng rollout chưa đủ replica sẵn sàng. Synced và Progressing có thể cùng xuất hiện hợp lý.

Ngược lại, bản cũ vẫn khỏe trong lúc Git đã yêu cầu image mới chưa sync. Application có thể OutOfSync nhưng các resource live vẫn Healthy theo check của chúng.

Đừng diễn giải operation thành công là mọi resource đã đạt chức năng. Cũng đừng lấy một health tổng thể làm bằng chứng revision đang hiển thị đã được triển khai; đối chiếu operation/history và live.

## 3. Các trạng thái health mang thông tin khác nhau

| Trạng thái | Cách đọc ban đầu |
| --- | --- |
| Healthy | Resource đáp ứng tiêu chí health đang áp dụng |
| Suspended | Resource được dừng/tạm ngưng theo tiêu chí tương ứng |
| Progressing | Resource chưa đạt Healthy nhưng đang trong trạng thái có thể tiến tới đó |
| Missing | Resource cần quan sát không có live tương ứng trong tình huống được đánh giá |
| Degraded | Check nhận diện lỗi hoặc trạng thái không đạt điều kiện mong đợi |
| Unknown | Không xác định được health theo kết quả đánh giá hiện tại |

Đây là mã phân loại của Argo CD, không phải một tập phase Kubernetes dùng giống nhau cho mọi kind. Đọc message và loại resource để biết nghĩa cụ thể. [Health status codes](https://github.com/argoproj/argo-cd/blob/v3.6.3/gitops-engine/pkg/health/health.go).

Progressing không phải lời hứa sẽ tự khỏi sau một thời gian cố định. Suspended cũng không mặc định là sự cố nếu việc tạm dừng là chủ đích. Unknown cần điều tra điều kiện đánh giá; không tự chứng minh ứng dụng đã hỏng hoặc hoàn toàn khỏe.

## 4. Tổng hợp có mức ưu tiên, không phải lấy trung bình

Mô hình health sử dụng thứ tự từ khỏe hơn tới kém hơn:

```text
Healthy → Suspended → Progressing → Missing → Degraded → Unknown
```

Trong tập kết quả được tham gia tổng hợp, một trạng thái ưu tiên kém hơn có thể quyết định health Application. Mười resource Healthy không bù điểm cho một resource Degraded theo kiểu lấy trung bình.

Ví dụ giả định những resource dưới đây đều có kết quả và đủ điều kiện tham gia:

| Resource A | Resource B | Resource C | Kết quả cần suy luận |
| --- | --- | --- | --- |
| Healthy | Healthy | Progressing | Progressing |
| Healthy | Progressing | Degraded | Degraded |
| Healthy | Degraded | Unknown | Unknown |

Không xem thứ tự đó như công thức áp cho mọi node nhìn thấy trong UI. Phải xác định tập resource đủ điều kiện và ngoại lệ theo phiên bản/cấu hình trước khi suy kết quả.

Một bảng trạng thái cụ thể có ích để tìm tác nhân đóng góp; nó không thay message hoặc quy tắc check của từng loại tài nguyên.

## 5. Những resource nhìn thấy trong cây không đều được tổng hợp trực tiếp

Giả sử source khai báo Deployment catalog và Service catalog:

```text
Application
├── Deployment catalog                  ← resource khai báo trực tiếp
│   ├── ReplicaSet bản đang phục vụ      ← controller tạo
│   │   └── Pod sẵn sàng
│   └── ReplicaSet của bản cũ            ← controller tạo
│       └── Pod cũ đang lỗi/dừng
└── Service catalog                     ← resource khai báo trực tiếp
```

Cây tài nguyên giúp điều tra quan hệ, nhưng không có quy tắc “chỉ cần một Pod đỏ ở bất kỳ độ sâu nào thì Application luôn đỏ”. Deployment health được đánh giá theo dữ liệu Deployment; thông tin rollout/replica mà controller phản ánh mới là đầu vào liên quan.

Ví dụ một ReplicaSet cũ còn lưu để phục vụ lịch sử rollout có thể không đại diện trạng thái bản đang được yêu cầu. Khi thấy node lỗi, xác định revision/owner/role trước khi quy nó là nguyên nhân health tổng thể.

Điều này không làm Pod lỗi trở nên không quan trọng. Nó chỉ thay đổi cách chứng minh đường ảnh hưởng: Pod lỗi → trạng thái workload/controller → health check của resource trực tiếp, hoặc một Pod được khai báo trực tiếp có check riêng.

## 6. Không phải mọi resource đều có một check đóng góp giống nhau

Một số loại có built-in check, một số có health check tùy chỉnh, còn một số không có kết quả health riêng được trả về. Không có check không tự đồng nghĩa resource nhận Unknown rồi kéo toàn Application xuống.

Luồng controller còn xét các trường hợp như hook, resource được bỏ qua health hoặc tình huống resource missing. Chẳng hạn mã nguồn v3.6.3 xử lý riêng resource chưa có live và trường hợp toàn bộ tập cần có đều chưa có live. Vì vậy, không khẳng định một resource Missing bất kỳ luôn làm health cha Missing trong mọi bản. [Luồng tổng hợp Application health v3.6.3](https://github.com/argoproj/argo-cd/blob/v3.6.3/controller/health.go).

Hệ thống đang chạy cần đối chiếu đúng phiên bản và customizations. Dùng nguồn phiên bản cụ thể để giải thích ngoại lệ thay vì áp quy tắc đơn giản từ một ảnh chụp cũ.

Khi một ConfigMap hiện hữu không có check riêng, việc nó không làm Application Degraded chưa chứng minh các key cấu hình có ý nghĩa nghiệp vụ đúng. Đó là một giới hạn quan sát cần bổ sung bằng kiểm tra consumer/chức năng.

## 7. Deployment đưa tín hiệu rollout vào đối tượng của chính nó

Khi điều tra Deployment, xem:

- spec và metadata.generation của yêu cầu hiện tại.
- status.observedGeneration cho biết controller đã quan sát tới thế hệ nào.
- Số replica updated/available/ready liên quan.
- Conditions, reason và message của rollout.
- ReplicaSet/Pod của revision đang được yêu cầu.

Một status cũ chưa phản ánh spec mới có thể khiến việc kết luận quá sớm sai. observedGeneration và các counters phải được hiểu cùng trạng thái controller, không chỉ nhìn replica tổng.

Kubernetes Deployment controller quản lý rollout và ghi thông tin tiến triển; khi cần nguyên nhân chi tiết, dùng status/conditions và tài nguyên con. [Deployment status](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Nếu Pod mới không kéo được image, cần điều tra image reference/credential/mạng phù hợp. Nếu Pod chạy nhưng chưa Ready, cần xem readiness và điều kiện ứng dụng. Hai nguyên nhân có thể cùng khiến rollout chưa đạt mong muốn nhưng đòi hỏi cách sửa khác nhau.

## 8. Cùng chữ Progressing có thể đến từ những resource rất khác

| Resource đang chờ | Câu hỏi cần đặt |
| --- | --- |
| Deployment | Controller đã quan sát spec và rollout đã đủ điều kiện chưa? |
| PVC | Việc cấp/bind lưu trữ đang ở trạng thái nào? |
| Service LoadBalancer | Hệ thống cung cấp load balancer đã ghi trạng thái địa chỉ phù hợp chưa? |
| Job | Tác vụ đã hoàn thành, đang chạy, lỗi hay được suspend? |
| Custom resource | Operator phản ánh điều kiện nào và check đang diễn giải ra sao? |

Tên trạng thái tổng thể không tự chỉ ra nhóm hạ tầng nào bị lỗi. Một Application Progressing vì chờ storage cần hướng điều tra khác với một Deployment chờ Pod Ready.

Trong một ca thực tế, lập bảng gồm định danh resource, health, message, thời điểm quan sát và câu hỏi tiếp theo. Bảng đó giúp tránh sửa workload trong khi tín hiệu đang đến từ bộ cấp phát lưu trữ hoặc controller khác.

Các tiêu chí check cụ thể cần đối chiếu phiên bản/customization, không suy rằng resource loại nào cũng được kiểm tra bằng cùng một số replica.

## 9. Với operator, status của resource cha quyết định chất lượng quan sát

Một mô hình operator có thể là:

```text
Application
└── CustomResource database             ← được khai báo trong source
    └── StatefulSet do operator tạo
        └── Pod database
```

Nếu custom health check chỉ nói “CR tồn tại là Healthy”, Application có thể thiếu tín hiệu khi hệ thống database phía dưới gặp vấn đề. Không có cơ chế tự động truy đệ quy mọi node rồi sửa ý nghĩa check cho CR.

Thiết kế cần operator phản ánh tình trạng cần thiết trong status/conditions của CR, và health check diễn giải đúng hợp đồng đó. Nếu status stale hoặc không phản ánh lỗi con, sửa một dòng tổng hợp Application không giải quyết được chất lượng dữ liệu đầu vào.

Ví dụ thiết kế có thể yêu cầu điều kiện Ready phù hợp với generation hiện tại và reason/message có ý nghĩa. Cách đọc chính xác phụ thuộc API/operator thật; không có schema conditions bắt buộc giống nhau cho mọi CR.

Trong điều tra, đọc CR, trạng thái operator và tài nguyên con để phân biệt check sai, controller chưa cập nhật hay workload thật đang lỗi.

## 10. App of Apps và ApplicationSet có hai lớp trạng thái

Với App of Apps, resource trực tiếp của cha có thể là các đối tượng Application con. Không mặc định health của workload con luôn tự truyền lên cha. Cần biết health check cho Application resource có được cấu hình và hoạt động theo thiết kế không.

Với ApplicationSet, việc tạo đúng Application con cũng khác việc các Application đó đã sync/healthy. Controller sinh Application và controller quản lý workload chịu những trách nhiệm khác nhau.

Khi báo trạng thái, nêu đúng lớp:

```text
Đã khai báo đủ Application con
→ Từng Application đã render/sync tới revision nào?
→ Resource nào đang đóng góp health của từng Application?
→ Kiểm tra chức năng nào đã đạt?
```

Một root Application Synced có thể chỉ xác nhận các spec con đúng Git. Không dùng kết quả đó làm bằng chứng mọi dịch vụ ở mọi cluster đã sẵn sàng.

Nếu dùng health làm điều kiện triển khai theo wave hoặc pipeline, cần xác minh cơ chế truyền trạng thái của mô hình thực tế trước.

## 11. Bỏ qua health làm thay đổi ý nghĩa tín hiệu tổng thể

Một số cấu hình có thể loại health của resource trực tiếp khỏi việc tổng hợp, chẳng hạn annotation ignore-healthcheck trong phiên bản hỗ trợ. Điều đó thay tập đầu vào của kết quả tổng thể; nó không làm resource tự khỏe lên.

Trước khi bỏ qua, cần ghi:

- Resource nào được loại khỏi tín hiệu và vì sao.
- Ai còn quan sát sự cố của resource đó.
- Application Healthy sau thay đổi sẽ chứng minh chính xác điều gì.
- Pipeline hoặc sync logic nào đang dựa vào health tổng thể.
- Khi nào cần xem lại quyết định này.

Đừng thêm bỏ qua health chỉ để bước wait hoàn thành. Nếu check không phù hợp, đánh giá sửa check theo hợp đồng resource; nếu resource thật lỗi, xử lý nguyên nhân và kiểm chứng.

Tương tự, loại cả kind khỏi discovery hoặc ignore field khi diff có ý nghĩa khác với bỏ đóng góp health. Không dùng lẫn các cơ chế vì chúng cùng làm giao diện bớt trạng thái cần chú ý.

## 12. Lần từ Application xuống resource bằng thao tác đọc

Ví dụ với Application đã có trong lab:

```bash
argocd app get catalog-health-lab --refresh
argocd app get catalog-health-lab -o tree=detailed
argocd app get catalog-health-lab --show-operation
```

Cây chi tiết giúp tìm resource và quan hệ; kiểm tra message ở node/resource đang được đánh giá. Cách lưu/hiển thị health từng resource có thể thay đổi theo phiên bản/cấu hình, nên không giả định mọi bản đều đặt cùng dữ liệu tại cùng field YAML trong Application. [app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Sau đó đọc resource tại đúng cluster/namespace. Ví dụ cần thay lab-cluster bằng context thật:

```bash
kubectl --context lab-cluster -n catalog-lab get deployment catalog -o yaml
kubectl --context lab-cluster -n catalog-lab describe deployment catalog
kubectl --context lab-cluster -n catalog-lab get replicasets,pods -l app=catalog-health-lab
```

Selector ở lệnh là giả định cho workload lab tương ứng; không dùng nó để kết luận thiếu Pod nếu ứng dụng thật có nhãn khác. Tìm đúng resource trực tiếp trước, rồi theo quan hệ con và label thực tế.

Không cần sync lại chỉ để đọc health. Refresh/quan sát là bước khác với thay đổi cluster.

## 13. Bài thực hành lập bảng đóng góp health

Chọn một Application thử nghiệm có Deployment và các tài nguyên phụ trợ, được phép quan sát. Bài không yêu cầu tự tạo lỗi trên production.

Lập bảng từ dữ liệu thật:

| Resource | Trực tiếp từ source? | Health/message quan sát | Có tham gia tổng hợp? | Bằng chứng tiếp theo |
| --- | --- | --- | --- | --- |
| Deployment catalog | Cần xác nhận | Ghi nguyên trạng thái có ý nghĩa | Theo check/cấu hình | status/conditions |
| Service catalog | Cần xác nhận | Ghi theo quan sát | Theo check/cấu hình | spec và status |
| ConfigMap catalog-settings | Cần xác nhận | Có thể không có check riêng | Không suy đoán từ dấu trống | Consumer và dữ liệu |
| Pod của ReplicaSet mới | Thường do controller tạo | Ghi nếu công cụ có hiển thị | Không tự coi là đầu vào trực tiếp | Pod conditions/events |
| ReplicaSet cũ | Thường do controller tạo | Ghi nếu liên quan | Xem vai trò trong rollout | Revision/owner |

Tên trong bảng minh họa cách ghi; thay bằng resource có thật. Đối chiếu source manifest và tracking để xác định tập quản lý. Không sửa tracking metadata chỉ để làm một node tham gia hoặc biến mất khỏi kết quả.

Kết quả bài cần giải thích được Application đang mang trạng thái nào do resource đủ điều kiện nào và message/status nào hỗ trợ nhận định đó.

## 14. Quan sát một lượt triển khai lab có kiểm soát

Nếu đã có thay đổi lab được review và quyền triển khai phù hợp, quan sát trước/trong/sau lượt sync mà quy trình đang dùng cho phép. Ghi thời điểm và revision để tránh ghép trạng thái từ hai lần triển khai khác nhau.

Có thể dùng wait với điều kiện rõ và timeout phù hợp bài thử, ví dụ 60 giây để có một điểm kiểm tra ban đầu:

```bash
argocd app wait catalog-health-lab --sync --health --timeout 60
```

Timeout này không phải cam kết workload phải khỏe trong 60 giây. Nếu hết hạn, đọc resource đang chờ và tiến triển thực tế thay vì tự tăng timeout vô hạn hoặc bỏ check. Lệnh wait quan sát điều kiện, không tự sửa workload. [app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

So bảng trước/sau:

```text
Manifest đã được đồng bộ chưa?
Resource nào đã chuyển trạng thái?
Controller đã quan sát generation mới chưa?
Resource nào đang giữ Application ở Progressing/Degraded/Unknown?
Kiểm tra chức năng còn thiếu gì?
```

Khi cần đọc Pod, phân biệt phase, container state và conditions. Running không tự đồng nghĩa Ready hoặc ứng dụng phục vụ đúng. [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

## 15. Diễn giải kết quả với giới hạn rõ ràng

Một báo cáo hữu ích có thể là:

> Application đã Synced tới revision được chọn. Deployment catalog đang Progressing vì status chưa đạt điều kiện rollout; cần kiểm tra Pod mới và controller message. Service không phải tác nhân giữ trạng thái hiện tại.

Hoặc:

> Những resource có check tham gia tổng hợp đang Healthy. Kiểm tra chức năng và phụ thuộc ngoài phạm vi Application chưa được thực hiện.

Tránh các kết luận quá rộng:

| Suy luận | Điều cần xác minh thêm |
| --- | --- |
| Mọi node trong cây đều quyết định health cha | Tập resource trực tiếp, check và ngoại lệ |
| Một Pod cũ lỗi nghĩa là release mới lỗi | Vai trò revision và trạng thái Deployment |
| Không có health ở ConfigMap nghĩa là Unknown | Có check/kết quả riêng hay không |
| Parent Healthy nghĩa là mọi Application con khỏe | Cơ chế health của Application resource |
| Synced nghĩa là dịch vụ sẵn sàng | Health workload và kiểm tra chức năng |
| Bỏ ignore-healthcheck là sửa lỗi ứng dụng | Resource thật và tín hiệu quan sát thay đổi gì |

Nếu health không phản ánh tình trạng thực tế, xác định vấn đề ở dữ liệu status, logic check, phạm vi tổng hợp hoặc độ mới quan sát. Mỗi lớp có cách xử lý khác nhau.

## 16. Tự kiểm tra

Một Application khai báo Deployment, Service và CR database. Cây có Pod của ReplicaSet cũ lỗi, Deployment hiện Healthy, CR được custom check trả Healthy dù operator chưa phản ánh lỗi StatefulSet con. Một ConfigMap hiện hữu không có health check riêng.

Hãy giải thích:

1. Những đối tượng nào cần được xem xét là đầu vào trực tiếp của Application health?
2. Vì sao Pod cũ lỗi không tự buộc Application Degraded?
3. Đường truyền tín hiệu nào còn thiếu từ database con tới CR/check?
4. Vì sao ConfigMap không có check chưa tự là Unknown hoặc chứng minh cấu hình đúng?
5. Cần bổ sung bằng chứng nào trước khi thông báo dịch vụ đã sẵn sàng cho người dùng?

Hoàn thành bài khi bạn lần được **health tổng thể → resource đóng góp → check đang dùng → status/message thực tế**, đồng thời nêu được phần nào còn ngoài phạm vi tín hiệu. Đó là cơ sở để dùng Application health trong triển khai và xử lý sự cố một cách có thể kiểm chứng.