# Quan sát rollout và khôi phục khi triển khai lỗi

Một rollout Keycloak chỉ thành công khi những pod mới không chỉ sẵn sàng theo Kubernetes mà còn thực hiện đúng các luồng danh tính. Trang quản trị mở được hoặc Deployment báo đủ replica chưa chứng minh issuer, MFA, federation, token và refresh hoạt động như trước.

Khi rollout lỗi, cần xác định thay đổi chỉ nằm ở workload hay đã tác động tới schema, dữ liệu, secret hoặc quan hệ tin cậy. Đổi lại image cũ có thể phù hợp trong một số trường hợp, nhưng không tự hoàn tác những lớp đó.

Bài học thuộc chương **Triển khai Kubernetes**, tập trung vào quan sát rollout, tiêu chí dừng và lựa chọn khôi phục Keycloak. Nội dung áp dụng cho hệ thống danh tính chung tích hợp OIDC/SAML, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Xác định ai sở hữu workload

Trước khi thao tác, xác định deployment được quản lý bằng gì:

| Cơ chế | Nguồn ý định cần xem | Lưu ý khi khôi phục |
|---|---|---|
| Deployment trực tiếp | Manifest/revision Pod template | Có thể có lịch sử rollout, nhưng không chứa mọi dữ liệu ngoài template |
| StatefulSet | Manifest, revision và chiến lược cập nhật tương ứng | Không áp dụng máy móc mọi thao tác của Deployment |
| Operator | Custom resource và semantics controller | Sửa workload con có thể bị reconcile ghi đè |
| Helm/GitOps | Release/chart và nguồn cấu hình được reconcile | Thay đổi tay có thể bị hệ thống tự đưa về trạng thái nguồn |

Không mặc định Keycloak luôn chạy bằng một loại controller duy nhất. Kiểm tra `ownerReferences`, resource đích và nguồn quản lý thực tế.

Nếu cần dừng tiến trình thay đổi, dùng cơ chế phù hợp với controller/công cụ. Không dừng hoặc sửa hàng loạt controller ngoài phạm vi chỉ để giữ một pod chẩn đoán.

## 2. Ghi lại hợp đồng của bản phát hành

Một hồ sơ phát hành nên có:

- Image digest và phiên bản Keycloak.
- Provider/theme và lựa chọn build-time thay đổi.
- Runtime configuration không bí mật cùng tham chiếu phiên bản secret phù hợp.
- Thay đổi realm/client/flow nếu có.
- Có migration schema/dữ liệu hay không và đường nâng cấp được hỗ trợ.
- Yêu cầu cluster/cache và khả năng cùng chạy phiên bản cũ/mới.
- Tiêu chí thành công, dừng và phương án khôi phục đã được chọn.

Không lưu mật khẩu, private key hoặc token vào hồ sơ này. Reviewer cần biết thay đổi nào xảy ra và ảnh hưởng gì, không cần giá trị credential.

### Không coi cùng một tag là cùng artifact

Nếu tag có thể được ghi đè, lịch sử ghi một tên tag chưa đủ xác định nội dung từng pod. Dùng digest/image ID và bằng chứng pipeline để đối chiếu.

Tương tự, một image không đổi vẫn có thể nhận Secret/ConfigMap hoặc realm configuration mới. Rollout quan sát cần bao phủ tất cả lớp thay đổi trong lần phát hành.

## 3. Chuẩn bị trước rollout

Các điều kiện quan trọng:

1. Đường nâng cấp và khả năng tương thích đã được xác nhận theo phiên bản.
2. Image optimized/provider đã được thử trong môi trường đại diện.
3. Database backup/khả năng phục hồi được kiểm chứng theo rủi ro thay đổi.
4. Dung lượng cho node tăng tạm và cho trường hợp mất node đã được tính.
5. Probe, draining và termination phù hợp.
6. Có tài khoản/client kiểm thử với phạm vi rõ để chạy các flow quan trọng.
7. Dashboard/log/audit cần thiết có sẵn trước khi thay đổi.

Không giả định một rollout Kubernetes thông thường luôn phù hợp với mọi nâng cấp Keycloak. Nếu phiên bản/schema không cho phép trộn node cũ và mới, phải dùng quy trình nâng cấp được hỗ trợ thay vì cố ép rolling update.

## 4. Nhìn rollout theo nhiều tầng

```mermaid
flowchart LR
    IMAGE[Artifact và cấu hình] --> POD[Pod được tạo và chạy]
    POD --> READY[Probe và endpoint sẵn sàng]
    READY --> CLUSTER[Cluster và database đúng]
    CLUSTER --> FLOW[Flow danh tính hoạt động]
    FLOW --> CLIENT[Ứng dụng/API nhận đúng kết quả]
```

Các tầng không suy ra hoàn toàn từ nhau:

- Pod `Running` có thể chưa ready.
- Ready có thể chưa chứng minh một custom provider hoạt động đúng.
- Token endpoint trả thành công chưa chứng minh audience/role đúng.
- API đang nhận token cache chưa chứng minh pod mới cấp token được.
- Console mở được chưa chứng minh LDAP hoặc SAML đang hoạt động.

Chọn bằng chứng cho từng tầng thay vì chỉ đợi một điều kiện Kubernetes.

## 5. Quan sát điều kiện rollout của controller

Với Deployment do mình quản lý, có thể đọc trạng thái và chờ rollout, ví dụ:

```bash
kubectl get deployment <deployment-name> -n <namespace>

kubectl rollout status deployment/<deployment-name> \
  -n <namespace> --timeout=120s

kubectl rollout history deployment/<deployment-name> \
  -n <namespace>
```

Các lệnh là ví dụ; phải thay đúng resource/namespace. StatefulSet hoặc Operator cần kiểm tra trạng thái và cơ chế tương ứng.

### Hiểu đúng ý nghĩa timeout/deadline

`kubectl rollout status` hết thời gian chờ không tự rollback workload. Controller có thể vẫn tiếp tục làm việc sau khi lệnh trả về.

Một điều kiện như `ProgressDeadlineExceeded` của Deployment cũng không có nghĩa Kubernetes đã tự khôi phục phiên bản trước. Runbook phải quyết định bước tiếp theo theo thiết kế.

Đối chiếu generation/revision và số replica updated/ready/available để tránh nhìn trạng thái cũ. Nếu controller chưa quan sát được ý định mới, chưa thể dùng điều kiện cũ để kết luận bản phát hành thành công.

## 6. Pod, sự kiện và log giải thích điều gì?

Có thể quan sát pod và sự kiện trong phạm vi được phép:

```bash
kubectl get pods -n <namespace> -l app=keycloak -o wide

kubectl describe pod <pod-name> -n <namespace>

kubectl logs <pod-name> -n <namespace> \
  -c keycloak --tail=100

kubectl logs <pod-name> -n <namespace> \
  -c keycloak --previous --tail=100
```

`--previous` hữu ích khi lần container trước đã thoát; log hiện tại có thể không chứa nguyên nhân lần restart trước.

Cần phân biệt:

| Trạng thái/dấu hiệu | Hướng điều tra |
|---|---|
| Pending | Scheduling, resource, volume, policy và image pull prerequisites |
| ImagePullBackOff | Reference/digest, registry, quyền pull và mạng |
| CrashLoopBackOff | Process thoát/restart; xem nguyên nhân, không coi backoff là lỗi gốc |
| OOMKilled | Bộ nhớ, giới hạn, profile tải và thay đổi runtime/provider |
| Running nhưng không ready | Probe, startup, database, cluster hoặc endpoint quản lý |
| Ready rồi lặp lại restart | Liveness, phụ thuộc chung hoặc tài nguyên không ổn định |

Log có thể chứa thông tin nhạy cảm. Giới hạn thời gian/output và xử lý trước khi đưa vào ticket; không in toàn bộ environment hoặc file cấu hình để tìm một lỗi cụ thể.

## 7. Probe và thời gian ổn định

Startup, readiness và liveness phục vụ mục tiêu khác nhau:

- Startup cho phép server hoàn thành khởi tạo trong giới hạn phù hợp.
- Readiness quyết định pod có nên nhận lưu lượng.
- Liveness quyết định khi nào process cần restart theo thiết kế.

Một liveness phụ thuộc quá chặt vào database có thể gây restart hàng loạt khi database chậm. Startup quá ngắn có thể làm node mới không bao giờ hoàn tất công việc hợp lệ.

Nếu dùng một khoảng thời gian ready ổn định trước khi coi replica available, cần chọn theo bằng chứng. Khoảng thời gian đó giúp giảm tín hiệu khỏe tức thời nhưng vẫn không thay thế kiểm thử flow.

Không kéo dài mọi timeout chỉ để rollout qua; xác định giai đoạn đang chậm và nguyên nhân.

## 8. Chiến lược cập nhật và ngân sách dung lượng

Với Deployment, các giá trị như `maxSurge` và `maxUnavailable` ảnh hưởng số pod thêm tạm và số pod có thể không available. Chúng phải phù hợp với đường nâng cấp Keycloak đã chọn.

Cần tính:

- Tổng connection pool khi node cũ và mới cùng tồn tại.
- Năng lực còn lại lúc một node bị drain.
- Tài nguyên để schedule node mới.
- Tải cache lạnh/cluster join.
- Quota của LDAP/IdP và kho khóa ngoài.

Một rollout không làm giảm số replica available vẫn có thể gây database overload vì số connection tăng tạm.

### PodDisruptionBudget không thay thế chiến lược rollout

PDB chủ yếu giới hạn những gián đoạn đi qua cơ chế eviction tự nguyện tương ứng. Không xem nó là công cụ tự động ngăn Deployment controller thực hiện mọi lần xóa pod trong rolling update.

Cần cấu hình chiến lược cập nhật của controller và placement phù hợp, đồng thời hiểu các loại gián đoạn không được PDB ngăn chặn.

## 9. Cluster và database trong quá trình rollout

Mỗi node mới cần tham gia đúng cụm và dùng dữ liệu phù hợp. Quan sát:

- Membership có đúng số và đúng môi trường không.
- Join/leave có hội tụ trong giới hạn mong đợi không.
- Có node liên tục bị nghi ngờ mất liên lạc không.
- Transport/credential/chứng thư có tương thích không.
- Database pool, lock và migration có bình thường không.
- Đối tượng mới sau migration có đúng quyền không.

Không suy rằng node ready thì không có vấn đề cache/state. Kiểm thử request qua node khác nhau theo phạm vi và flow đại diện.

### Migration là điểm quyết định khôi phục

Nếu startup phiên bản mới đã cập nhật schema, phải biết phiên bản cũ có được phép sử dụng schema đó hay không. Không chạy lại image cũ chỉ vì nó từng hoạt động trước rollout.

Khi migration đang chờ hoặc thất bại, xác định tiến trình đang thực hiện và trạng thái database. Không tự sửa schema hoặc xóa lock để buộc rollout tiếp tục.

## 10. Kiểm thử flow danh tính ngay trong rollout

Một bộ kiểm tra đại diện có thể gồm:

| Flow | Bằng chứng cần có |
|---|---|
| OIDC login mới | Đúng redirect, state/nonce/PKCE theo flow và tạo phiên đúng |
| Token request mới | Chữ ký/issuer/audience và quyền đúng |
| Refresh | Hoạt động theo chính sách, kể cả khi chuyển node |
| Client credentials | Automation/dịch vụ lấy token mới thành công |
| MFA/required action | Các bước còn hoạt động với provider/theme mới |
| LDAP/IdP | Không lỗi mapping, timeout hoặc liên kết danh tính |
| SAML | Binding, chữ ký, recipient và callback phù hợp |
| Logout/account | Luồng kết thúc phiên và tự phục vụ cần thiết |
| Admin/automation | Thao tác đúng quyền qua đường được bảo vệ |

Không dùng credential toàn quyền cho mọi phép thử. Không ghi token, code hoặc cookie vào báo cáo để chứng minh thành công.

### Kiểm tra token cũ và token mới riêng

Token cũ có thể còn hợp lệ tại API trong khi Keycloak mới không cấp được token. Token mới cũng có thể cấp được nhưng chứa claim sai do mapper/configuration thay đổi.

Với một quyền vừa thu hồi, cần phân biệt độ trễ phản ánh trong token đã cấp với lỗi cấu hình mới. Đánh giá theo chính sách thực tế, không kết luận chỉ từ một claim trong token cache.

## 11. Theo dõi so với baseline

Trước rollout, ghi baseline đại diện cho cùng khoảng tải/flow. Trong rollout, theo dõi:

- Tỷ lệ lỗi login/token theo nhóm client/realm phù hợp.
- p95/p99 và phân bố latency, không chỉ trung bình.
- Timeout và lỗi do edge hoặc phụ thuộc.
- CPU, bộ nhớ, restart, queue và pool.
- LDAP/IdP quota hoặc thời gian phản hồi.
- Lỗi theme, CSP, redirect loop hoặc issuer mismatch ở trình duyệt/client.

Nếu có thể phân nhóm an toàn, so node/image cũ và mới. Không tạo nhãn metrics theo username hoặc token; chọn mức phân loại có cardinality được kiểm soát.

Không coi “không có cảnh báo” là bằng chứng đủ nếu cảnh báo chưa bao phủ flow vừa thay đổi.

## 12. Tiêu chí dừng phải có trước

Những tín hiệu có thể yêu cầu dừng phát hành thêm:

- Tỷ lệ login/token lỗi vượt giới hạn đã chọn.
- Issuer, chữ ký, audience hoặc quyền sai.
- Migration/schema có trạng thái không rõ.
- Membership không hội tụ hoặc có thành viên ngoài dự kiến.
- Dung lượng database/pool hoặc tài nguyên vượt ngưỡng an toàn.
- Rò rỉ credential/dữ liệu trong log hay response.
- Flow MFA, federation hoặc callback quan trọng bị hỏng.

Ngưỡng phải phù hợp hệ thống, không lấy một tỷ lệ chung để áp cho mọi mức rủi ro. Một lỗi cấp quyền trái phép có thể cần dừng ngay dù số request bị ảnh hưởng rất nhỏ.

Khi dừng, bảo toàn bằng chứng cần thiết và xác định controller còn tiếp tục thay đổi hay không. Không chỉ đóng terminal đang chờ rollout rồi nghĩ tiến trình đã dừng.

## 13. Chọn cách khôi phục theo lớp đã thay đổi

| Tình huống | Hướng xử lý cần đánh giá |
|---|---|
| Sai runtime configuration, chưa có tác động dữ liệu không tương thích | Sửa cấu hình và rollout lại có kiểm soát |
| Image/provider lỗi, schema vẫn tương thích với bản trước | Quay về artifact đã kiểm chứng qua nguồn quản lý phù hợp |
| Migration đã thay schema không hỗ trợ downgrade | Dùng phương án nâng cấp sửa lỗi hoặc quy trình phục hồi được hỗ trợ |
| Secret đã thay/thu hồi | Giữ credential an toàn, sửa workload; không phục hồi secret đã lộ |
| Realm/client bị thay sai | Sửa đúng tài nguyên nếu có thể, đánh giá token/phiên đã phát sinh |
| Database/dữ liệu cần restore | Dùng kế hoạch backup/restore với RPO/RTO và kiểm chứng an ninh |
| Routing/TLS lỗi | Sửa đúng tầng edge/DNS/certificate, giữ issuer và validation |

Không có một nút rollback có thể hoàn tác toàn bộ các hàng trên.

### Khi rollback workload phù hợp

Với Deployment quản lý trực tiếp, lịch sử revision có thể hỗ trợ quay Pod template về bản trước. Trước khi dùng, xác nhận revision đó là artifact mong muốn và tương thích dữ liệu hiện tại.

Với Operator/Helm/GitOps, cập nhật nguồn ý định bằng cơ chế được hỗ trợ. Một thao tác trực tiếp trên resource con có thể bị reconcile thay ngược ngay sau đó.

## 14. Giới hạn của rollback Kubernetes

Pod template revision không tự lưu toàn bộ trạng thái của:

- Database và schema.
- Realm/client configuration.
- Secret/ConfigMap có cùng tên nhưng đã đổi nội dung.
- Endpoint ngoài, chứng thư, DNS và proxy policy.
- Khóa hoặc credential đã bị thu hồi.

Vì vậy, quay về revision cũ có thể vẫn đọc Secret mới. Điều đó có thể đúng và cần thiết, hoặc không tương thích với bản ứng dụng cũ; phải kiểm chứng.

Không đồng bộ rollback image bằng cách phục hồi tất cả secret cũ. Nếu một secret đã bị lộ, khôi phục nó tạo lại đường tấn công. Sửa tổ hợp artifact/configuration để tiếp tục dùng credential an toàn.

Một tag cũ cũng không bảo đảm image cũ nếu tag trôi. Đây là lý do cần digest và hồ sơ phát hành.

## 15. Nếu phải phục hồi database

Restore là một thao tác dữ liệu có phạm vi lớn. Cần chọn mốc, đánh giá mất dữ liệu và bảo đảm không có bên khác tiếp tục ghi trái với kế hoạch.

Trước khi mở lại dịch vụ:

1. Ghép database với image/provider/configuration tương thích.
2. Xác minh hostname/issuer, khóa và secret ngoài database.
3. Áp dụng lại các thu hồi credential/quyền bắt buộc mới hơn mốc backup.
4. Kiểm tra tài khoản, client, role và các flow đại diện.
5. Kiểm tra nguồn dữ liệu/đường routing duy nhất đúng theo topology.
6. Theo dõi kết nối mới, pool và trạng thái cluster.

Không dùng realm export như full database backup khi mục tiêu phục hồi đòi hỏi trạng thái ngoài phạm vi export. Không restore một database cũ vào giữa cụm đang phục vụ mà chưa điều phối theo quy trình.

## 16. Khôi phục xong vẫn cần xác nhận trạng thái ổn định

Hệ thống có thể hết lỗi ngay sau thao tác nhưng còn hàng đợi, connection chết hoặc client retry. Cần quan sát tới khi:

- Số pod và digest đúng nguồn ý định.
- Không còn node cũ/tạm tiếp tục nhận tải ngoài kế hoạch.
- Membership, pool và dependency ổn định.
- Login/token mới và những flow lỗi trước đó hoạt động đúng.
- Latency/tỷ lệ lỗi trở về phạm vi chấp nhận.
- Route, quyền và credential khẩn cấp đã được xử lý.

Ghi lại những thay đổi nào còn giữ, những thay đổi nào đã hoàn tác và giới hạn còn tồn tại. Không chỉ ghi “rollback thành công” từ một mã exit.

## 17. Ví dụ rollout lỗi trong nền tảng học tập

Một nền tảng cập nhật image có theme và provider mới. Kubernetes tạo được pod, readiness thành công, nhưng người dùng qua IdP đối tác gặp lỗi sau callback.

Bộ kiểm thử flow phát hiện lỗi ở node mới; token máy-máy vẫn hoạt động nên dashboard tổng ban đầu không nổi bật. Nhóm dừng phát hành thêm theo cơ chế quản lý workload, giữ log có chọn lọc và xác định schema không thay đổi ngoài phạm vi tương thích.

Nhóm quay về artifact trước bằng nguồn triển khai được quản lý, tiếp tục dùng runtime secret an toàn hiện tại. Sau đó kiểm thử lại callback IdP, MFA, token mới và sự ổn định qua các replica.

Trong một lần nâng cấp khác, startup đã thực hiện migration. Nhóm không dùng lại quy trình rollback image của lần trước. Họ thực hiện phương án khôi phục/nâng cấp phù hợp đã được chuẩn bị cho phiên bản đó, cùng kiểm chứng dữ liệu và các thu hồi bảo mật.

Hai sự cố có cùng triệu chứng “rollout lỗi” nhưng cần quyết định khôi phục khác nhau vì lớp trạng thái đã thay đổi khác nhau.

## 18. Tiêu chí hoàn thành

Một rollout hoặc lần khôi phục đủ cơ sở kết thúc khi:

- Controller/source of truth và revision thực tế đã được xác định.
- Pod, readiness, cluster và database đều có bằng chứng phù hợp.
- Flow danh tính mới hoạt động, không chỉ request dùng token cache.
- Tỷ lệ lỗi/latency đạt mục tiêu trong khoảng theo dõi phù hợp.
- Quyết định rollback đã xét schema, dữ liệu, secret và issuer.
- Không còn controller tự áp lại trạng thái lỗi ngoài kế hoạch.
- Tài nguyên/quyền/route tạm được xử lý và audit được giữ.
- Hồ sơ phát hành phản ánh đúng trạng thái cuối cùng.

Quan sát rollout tốt giúp nhận ra khác biệt giữa pod đã chạy và dịch vụ danh tính đã đúng. Khôi phục tốt bắt đầu bằng việc biết lớp nào đã thay đổi, rồi đưa toàn bộ hệ thống về một tổ hợp artifact, dữ liệu và lòng tin có thể kiểm chứng.