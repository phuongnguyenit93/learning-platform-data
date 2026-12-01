# Ngừng dịch vụ rồi xác minh quyền, dữ liệu và tài nguyên đã được xử lý đúng

Ngừng một dịch vụ là một thay đổi vòng đời có ảnh hưởng tới người dùng, dữ liệu, danh tính workload và chi phí hạ tầng. Tắt một deployment mới chỉ dừng một phần của hệ thống. Route, DNS, tài khoản dịch vụ, quyền truy cập database, khóa API, lịch chạy, queue, volume, bản sao lưu, pipeline và cảnh báo vẫn có thể tồn tại sau khi ứng dụng ngừng chạy.

Trong bài thực hành này, bạn sẽ lập và thực hiện quy trình ngừng dịch vụ mẫu `legacy-reporting-api` trong môi trường sandbox. Bạn sẽ kiểm kê phụ thuộc, thông báo và ngừng nhận lưu lượng, quyết định cách xử lý dữ liệu, thu hồi quyền, loại bỏ tài nguyên, cập nhật service catalog và thu thập bằng chứng xác minh. Các bước được thiết kế để có thể ánh xạ sang quy trình nội bộ và công cụ IDP đang sử dụng.

**Nguyên tắc thực hành:** mọi thao tác có thể xóa dữ liệu hoặc tài nguyên chỉ được thực hiện trên tài nguyên sandbox do bạn tạo và đã xác nhận đúng owner. Với production, bài học chỉ yêu cầu lập kế hoạch, bằng chứng và cổng phê duyệt; không thực hiện thao tác ngừng hoặc xóa thực tế.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Lập danh mục đầy đủ các thành phần gắn với một dịch vụ trước khi ngừng hoạt động.
- Tìm và xác nhận consumer, dependency, owner và tài nguyên dùng chung.
- Xây dựng kế hoạch decommission có thứ tự, thời hạn thông báo, cửa sổ rollback và người phê duyệt.
- Chọn cách giữ lại, lưu trữ hoặc xóa dữ liệu theo phân loại, thời hạn lưu giữ và yêu cầu legal hold.
- Ngừng lưu lượng và workload theo từng bước, đồng thời xác nhận dịch vụ không còn được sử dụng.
- Thu hồi service account, role, secret, token, certificate và quyền của pipeline; kiểm tra truy cập đã bị từ chối.
- Loại bỏ compute, network, storage, integration và tài nguyên quan sát sau khi đã xử lý phụ thuộc.
- Cập nhật catalog và lưu bằng chứng để chứng minh dịch vụ đã được nghỉ hưu an toàn.

## Bối cảnh và phạm vi bài tập

Nhóm Analytics thay thế `legacy-reporting-api` bằng một API báo cáo mới. Dịch vụ cũ chạy trong namespace `lab-decommission`, nhận request nội bộ, đọc dữ liệu từ schema báo cáo và gửi tác vụ xuất file vào queue. Một scheduled job gọi API theo lịch. Dịch vụ có service account riêng, quyền đọc database, quyền tiêu thụ queue, secret tham chiếu từ secret manager, pipeline triển khai, DNS nội bộ, dashboard và cảnh báo.

Nhóm muốn ngừng dịch vụ cũ sau khi consumer đã chuyển sang API mới. Họ cần bảo đảm:

- Không còn consumer hoặc lịch chạy gọi endpoint cũ.
- Lưu lượng đã dừng và workload không còn chạy.
- Dữ liệu được giữ, lưu trữ hoặc xóa theo quyết định có thẩm quyền.
- Backup cần thiết có thể khôi phục và tuân theo thời hạn lưu giữ.
- Danh tính và quyền truy cập riêng của dịch vụ cũ đã bị thu hồi.
- Tài nguyên không còn sử dụng được loại bỏ; tài nguyên dùng chung vẫn được bảo vệ.
- Catalog, dashboard, alert, tài liệu và hồ sơ thay đổi phản ánh đúng trạng thái cuối.

Bài tập sử dụng tên tài nguyên minh họa. Hãy thay bằng tên sandbox do bạn tạo. Không giả định rằng mọi dịch vụ đều có cùng loại database, queue hoặc cloud resource; danh mục phải xuất phát từ bằng chứng của môi trường.

## Điều kiện chuẩn bị

Bạn cần:

- Hiểu cơ bản về service catalog, service account, RBAC/IAM, secret, deployment và storage.
- Có quyền đọc metadata của catalog và inventory tài nguyên trong môi trường thử nghiệm.
- Có một dịch vụ mẫu hoặc bộ manifest giả lập để kiểm tra quy trình.
- Có quyền xem log/audit và trạng thái pipeline nếu muốn kiểm chứng thu hồi quyền.
- Có bản sao dữ liệu giả lập hoặc bộ dữ liệu không nhạy cảm nếu thực hành bước archive/restore.
- Có người đóng vai service owner, data owner và approver; một người có thể đảm nhận nhiều vai trong bài tập nhưng phải ghi rõ vai trò.

Chuẩn bị một vùng thử nghiệm riêng. Ví dụ:

- Service: `legacy-reporting-api`
- Owner: `group:default/analytics`
- System: `system:default/analytics`
- Namespace: `lab-decommission`
- Workload: `deployment/legacy-reporting-api`
- Service account: `legacy-reporting-api`
- Queue và schema: dùng tên giả lập hoặc tài nguyên thử nghiệm được cấp riêng.

Nếu dùng Kubernetes, xác nhận context và namespace trước khi chạy bất kỳ lệnh thay đổi nào:

```bash
kubectl config current-context
kubectl get namespace lab-decommission --show-labels
kubectl get deployments,services,ingresses -n lab-decommission
```

Nếu namespace không phải sandbox của bạn, dừng lại và chọn môi trường khác. Khi kiểm tra secret, chỉ xem tên và metadata; không in giá trị secret vào terminal, log hoặc bằng chứng. Không dùng dữ liệu khách hàng thật trong bài tập.

## Sản phẩm cần bàn giao

Tạo một hồ sơ decommission cho `legacy-reporting-api` gồm:

| Artifact | Nội dung cần có |
|---|---|
| Decommission request | Lý do ngừng dịch vụ, phạm vi môi trường, owner, ngày dự kiến và dịch vụ thay thế |
| Dependency inventory | Consumer, endpoint, scheduled job, queue, database, integration và tài nguyên liên quan |
| Resource inventory | Tên/ID tài nguyên, owner, loại, shared hay dedicated, hành động và cách xác minh |
| Data disposition record | Phân loại dữ liệu, quyết định retain/archive/delete, thời hạn, backup và phê duyệt |
| Access revocation record | Danh tính, quyền, secret/certificate, thời điểm thu hồi và kết quả kiểm tra truy cập |
| Execution log | Thời điểm từng bước, người thực hiện, kết quả, lỗi và quyết định rollback nếu có |
| Final verification | Bằng chứng không còn traffic, workload, quyền và tài nguyên mồ côi |
| Catalog closure | Trạng thái cuối, liên kết hồ sơ, owner và dịch vụ thay thế |

Bạn có thể lưu các artifact trong một thư mục `decommission/legacy-reporting-api/` của vùng lab. Nếu tổ chức có change management hoặc CMDB, hãy dùng hồ sơ chuẩn của tổ chức và ghi lại liên kết tham chiếu.

## Hoạt động 1: Xác định phạm vi, owner và điều kiện kết thúc

**Bước 1. Tạo yêu cầu ngừng dịch vụ.** Ghi rõ lý do ngừng, môi trường, thời gian dự kiến, dịch vụ thay thế và tác động tới người dùng. Phân biệt việc ngừng một môi trường với việc ngừng toàn bộ dịch vụ. Ví dụ, bài tập chỉ xử lý `legacy-reporting-api` trong namespace thử nghiệm.

**Bước 2. Xác nhận người chịu trách nhiệm.** Ghi các vai trò sau:

- Service owner: chịu trách nhiệm xác nhận dịch vụ không còn nhu cầu nghiệp vụ.
- Data owner: quyết định dữ liệu được giữ, lưu trữ, ẩn danh hay xóa.
- Platform owner: xác nhận tài nguyên và dependency hạ tầng.
- Security/IAM owner: xác nhận danh tính và quyền đã thu hồi.
- Approver/change owner: phê duyệt cửa sổ thay đổi và kết quả cuối.

Ghi tên nhóm hoặc vai trò thay vì chỉ ghi tên cá nhân. Mỗi quyết định cần có người chịu trách nhiệm và thời điểm.

**Bước 3. Định nghĩa điều kiện hoàn thành.** Viết các điều kiện có thể kiểm chứng, ví dụ: không có request mới; queue không còn consumer hoặc message chưa xử lý; không còn workload; quyền của service identity bị từ chối; dữ liệu đã có quyết định xử lý và bằng chứng; tài nguyên dedicated đã được loại bỏ; catalog có trạng thái nghỉ hưu và liên kết hồ sơ.

**Bước 4. Xác định cửa sổ rollback.** Chọn khoảng thời gian giữ khả năng khôi phục sau khi ngừng traffic. Trong cửa sổ này, giữ lại những artifact cần thiết để khởi động lại theo quy trình, chẳng hạn image đã phát hành, manifest, backup và cấu hình đã được phê duyệt. Không giữ secret đang hoạt động chỉ để thuận tiện; nếu cần khôi phục, dùng quy trình cấp lại credential có kiểm soát.

**Bằng chứng:** decommission request có phạm vi rõ, owner cho từng nhóm quyết định, điều kiện hoàn thành và cửa sổ rollback.

## Hoạt động 2: Kiểm kê dependency và toàn bộ tài nguyên

Không bắt đầu xóa tài nguyên từ danh sách nhớ được. Hãy kết hợp catalog, cấu hình triển khai, audit log, network route, cloud inventory và xác nhận của các consumer.

**Bước 1. Tìm entity trong service catalog.** Ghi lại owner, system, lifecycle, repository, tài liệu, API được cung cấp/tiêu thụ, môi trường triển khai và các liên kết tới dashboard/runbook. Kiểm tra entity có alias hoặc tên cũ nào cần tìm thêm không.

**Bước 2. Tìm consumer và luồng gọi.** Kiểm tra API gateway, ingress, service mesh, DNS, client config, scheduled job, webhook, queue subscription và repository tham chiếu tới endpoint. Hỏi các nhóm consumer xác nhận họ đã chuyển sang dịch vụ thay thế. Nếu có access log, dùng khoảng thời gian đủ dài để nhận diện cả consumer chạy theo lịch ít thường xuyên.

**Bước 3. Kiểm kê theo nhóm tài nguyên.**

| Nhóm | Ví dụ cần tìm | Câu hỏi xác minh |
|---|---|---|
| Compute | Deployment, Pod, Job, CronJob, HPA, serverless function | Có workload nào còn chạy hoặc tự tạo lại không? |
| Network | Service, Ingress, gateway route, DNS, service mesh policy, certificate | Có endpoint hoặc route nào còn trỏ tới dịch vụ không? |
| Data | Database/schema, table, queue/topic, object storage, cache, PVC/PV | Dữ liệu nào cần giữ, ai sở hữu và có consumer dùng chung không? |
| Identity | Service account, IAM role, RoleBinding, API key, OAuth client, DB user | Danh tính nào chỉ phục vụ dịch vụ này? Quyền nào được kế thừa? |
| Delivery | CI workflow, deploy key, webhook, registry image, artifact | Pipeline hoặc automation nào còn có thể triển khai lại dịch vụ? |
| Observability | Dashboard, alert, SLO, log pipeline, trace retention | Cần lưu lịch sử nào và tắt cảnh báo nào sau khi dừng? |
| Chi phí/tổ chức | Resource tag, budget, quota, owner, support rotation | Có chi phí hoặc trách nhiệm nào tiếp tục phát sinh? |

**Bước 4. Ghi rõ tài nguyên dùng chung.** Với từng tài nguyên, đánh dấu `dedicated`, `shared` hoặc `unknown`. Nếu không xác định được owner hoặc phạm vi dùng chung, không xóa tài nguyên đó. Tìm các workload khác đang tham chiếu secret, role, queue, bucket, database hoặc network policy trước khi lên kế hoạch thu hồi.

**Bước 5. Gắn bằng chứng cho inventory.** Lưu tên tài nguyên, ID, namespace/account/project, tag owner, nguồn phát hiện và thời điểm kiểm tra. Không lưu giá trị credential hoặc payload dữ liệu. Với tài nguyên không tìm thấy, ghi rõ truy vấn hoặc nguồn đã kiểm tra để người duyệt hiểu mức độ bao phủ.

**Bằng chứng:** dependency inventory và resource inventory có owner, trạng thái shared/dedicated, hành động dự kiến và nguồn bằng chứng.

## Hoạt động 3: Quyết định dữ liệu, thông báo và phê duyệt

Dữ liệu cần được xử lý theo chính sách và quyết định của data owner. Ngừng ứng dụng không đồng nghĩa dữ liệu được phép xóa ngay.

**Bước 1. Phân loại từng kho dữ liệu.** Ghi database/schema, queue/topic, object storage, cache, volume, backup và log liên quan. Với mỗi kho, xác định loại dữ liệu, mức phân loại, owner, consumer còn lại và yêu cầu lưu giữ. Không suy luận rằng dữ liệu trong backup có cùng thời hạn với dữ liệu đang hoạt động; kiểm tra chính sách cho từng bản sao.

**Bước 2. Chọn disposition.** Mỗi kho phải có một quyết định được phê duyệt:

- **Retain:** giữ dữ liệu tại vị trí hiện tại hoặc chuyển sang vùng lưu trữ có quyền truy cập hạn chế.
- **Archive:** tạo bản lưu trữ có kiểm soát, ghi nhận định dạng, vị trí, thời hạn và người có quyền khôi phục.
- **Delete:** xóa khi đã hết thời hạn lưu giữ, không có legal hold và có phê duyệt.
- **Anonymize/aggregate:** chỉ áp dụng khi phương pháp được chấp nhận và vẫn đáp ứng mục đích sử dụng.

Ghi thời điểm được phép xóa, người phê duyệt và cách xác minh. Nếu có legal hold, tranh chấp, yêu cầu kiểm toán hoặc retention chưa rõ, dừng bước xóa và chuyển câu hỏi tới data/compliance owner.

**Bước 3. Kiểm tra khả năng khôi phục.** Nếu quyết định archive hoặc retain dựa trên backup, kiểm tra bản backup tồn tại, có thể đọc và có quy trình restore. Với dữ liệu quan trọng, thực hiện restore thử vào môi trường cách ly bằng dữ liệu lab. Ghi mã job, thời điểm, kết quả và checksum hoặc số lượng bản ghi đã đối chiếu. Không đưa dữ liệu nhạy cảm vào báo cáo bằng chứng.

**Bước 4. Thông báo cho consumer.** Gửi thông báo theo quy trình nội bộ tới owner của API client, job, dashboard hoặc integration. Nêu thời gian ngừng, endpoint thay thế, thời điểm ngừng nhận request, người liên hệ và cách báo lỗi. Ghi nhận xác nhận của các consumer trọng yếu.

**Bước 5. Phê duyệt kế hoạch.** Yêu cầu service owner, data owner, platform owner và approver xác nhận inventory, quyết định dữ liệu, quyền và cửa sổ rollback. Nếu còn consumer chưa xác nhận, tài nguyên chưa rõ owner hoặc data disposition chưa được duyệt, chưa chuyển sang bước xóa.

**Bằng chứng:** data disposition record; kết quả backup/restore; thông báo và xác nhận consumer; phê duyệt có thời điểm.

## Hoạt động 4: Ngừng tiếp nhận lưu lượng và dừng workload

Hãy ngừng dịch vụ theo thứ tự có thể quan sát và có khả năng quay lại. Giữ hồ sơ và catalog trong trạng thái đang ngừng cho đến khi hoàn tất kiểm chứng.

**Bước 1. Đánh dấu trạng thái decommissioning.** Cập nhật catalog hoặc hồ sơ thay đổi để developer biết dịch vụ đang được ngừng. Ghi dịch vụ thay thế, ngày dự kiến dừng và owner. Không xóa entity khỏi catalog ở giai đoạn này vì nhóm vận hành vẫn cần tìm metadata và liên kết.

**Bước 2. Đóng băng thay đổi.** Ngừng tạo consumer mới và khóa các thay đổi không liên quan trên pipeline/deployment. Ghi lại phiên bản đang chạy, cấu hình và artifact cần cho rollback. Xác nhận automation không tự khôi phục số replica hoặc tái tạo tài nguyên trong khi thực hiện decommission.

**Bước 3. Chuyển consumer và drain.** Chuyển traffic sang endpoint thay thế theo kế hoạch. Với queue, ngừng producer mới hoặc chuyển producer trước, sau đó để consumer xử lý hết message theo quy trình. Kiểm tra scheduled job, webhook và client chạy theo lịch đã được cập nhật hoặc tắt.

**Bước 4. Xác nhận traffic đã về 0 hoặc ngưỡng chấp nhận.** Dùng access log, gateway metrics, request metrics và queue metrics. Chọn khoảng quan sát phù hợp với chu kỳ chạy của consumer. Nếu vẫn còn traffic, tìm caller và dừng bước tiếp theo cho đến khi owner xác nhận cách xử lý.

**Bước 5. Dừng workload trong sandbox.** Nếu dùng Kubernetes, trước tiên xác nhận context, namespace và tên deployment. Lệnh scale về 0 có thể đảo ngược:

```bash
kubectl config current-context
kubectl get deployment legacy-reporting-api -n lab-decommission
kubectl scale deployment/legacy-reporting-api --replicas=0 -n lab-decommission
kubectl get pods -n lab-decommission -l app=legacy-reporting-api
```

Xác nhận không còn Pod của dịch vụ và không có HPA, operator hoặc GitOps controller tự đưa replica trở lại. Trong môi trường thực tế, dùng quy trình change đã phê duyệt và kiểm tra cơ chế reconciliation trước khi scale.

**Bước 6. Kiểm tra khả năng rollback.** Nếu phát hiện request còn tới endpoint cũ, queue chưa drain, backup không restore được hoặc consumer chưa chuyển, dừng quy trình và kích hoạt tiêu chí rollback. Không xóa deployment, network route hay dữ liệu cho tới khi điều kiện dừng đã đạt.

**Bằng chứng:** catalog đánh dấu đang ngừng; bản ghi traffic trước/sau; trạng thái queue; lệnh và kết quả scale; xác nhận không còn workload; ghi nhận quyết định tiếp tục hoặc rollback.

## Hoạt động 5: Xử lý dữ liệu và xác minh thời hạn lưu giữ

**Bước 1. Chặn ghi mới.** Sau khi traffic và producer đã dừng, xác nhận không còn writer hoặc job nền ghi vào kho dữ liệu. Với database, kiểm tra connection/activity theo quyền được cấp. Với object storage, kiểm tra tiến trình export và lifecycle policy. Với queue, xác nhận không còn producer và đã xử lý message theo chính sách.

**Bước 2. Thực hiện disposition đã duyệt.** Tạo archive hoặc giữ dữ liệu theo vị trí và quyền đã phê duyệt. Nếu xóa, chỉ xóa đúng đối tượng đã ghi trong record, đúng môi trường và sau khi kiểm tra legal hold cùng retention. Không xóa database, bucket hoặc volume nếu inventory cho thấy chúng dùng chung.

**Bước 3. Xác minh kết quả.** Với archive, kiểm tra metadata, checksum, số lượng đối tượng/bản ghi và thử đọc/restore theo kế hoạch. Với delete, kiểm tra kết quả của job xóa, audit log và phạm vi đối tượng bị ảnh hưởng. Với retain, xác nhận ACL, encryption, owner và ngày xem xét lại.

**Bước 4. Xử lý backup và bản sao.** Ghi rõ backup nào tiếp tục được giữ, khi nào hết hạn và ai được khôi phục. Xóa bản sao chỉ khi chính sách cho phép và thời hạn đã qua. Đừng coi việc xóa dữ liệu chính là bằng chứng mọi bản sao đã biến mất.

**Bằng chứng:** disposition record đã cập nhật; kết quả archive/restore hoặc delete job; checksum/count; audit event; thời hạn lưu giữ còn lại. Bằng chứng phải được làm sạch để không lộ nội dung dữ liệu.

## Hoạt động 6: Thu hồi danh tính và xác minh quyền truy cập

Một workload đã dừng vẫn có thể có credential còn hiệu lực. Hãy tìm và thu hồi quyền theo từng danh tính, đồng thời kiểm tra tác động tới consumer khác.

**Bước 1. Liệt kê danh tính.** Kiểm tra service account, workload identity, IAM role, RoleBinding/ClusterRoleBinding, database user, queue credential, OAuth client, API key, deploy key, certificate, webhook token và danh tính CI/CD. Phân biệt danh tính riêng với danh tính dùng chung.

**Bước 2. Thu hồi theo thứ tự.** Sau khi workload đã dừng và owner xác nhận không còn consumer, vô hiệu hóa hoặc thu hồi credential/permission của danh tính riêng. Thu hồi quyền ở nguồn cấp quyền (IAM/RBAC/database/broker) trước khi xóa secret reference. Sau đó xóa secret hoặc phiên bản credential chỉ thuộc dịch vụ theo chính sách. Với certificate, revoke và kiểm tra trust store/rotation nếu cần.

**Bước 3. Kiểm tra quyền Kubernetes.** Nếu có quyền impersonation phù hợp, lệnh sau kiểm tra service account có còn quyền đọc Secret trong namespace hay không:

```bash
kubectl auth can-i get secrets --as=system:serviceaccount:lab-decommission:legacy-reporting-api -n lab-decommission
```

Sau khi thu hồi RoleBinding/Role hoặc quyền tương ứng, chạy lại và xác nhận kết quả là `no` đối với quyền đã thu hồi. Thực hiện kiểm tra tương tự với các API hoặc tài nguyên mà workload từng được cấp quyền. Nếu tài khoản của bạn không có quyền impersonation, dùng báo cáo RBAC/IAM hoặc nhờ owner có thẩm quyền thực hiện; không tự cấp quyền cao hơn chỉ để chạy phép thử.

**Bước 4. Kiểm tra credential bên ngoài.** Kiểm tra secret manager, IAM, database, broker và API gateway để xác nhận token hoặc key đã bị vô hiệu hóa. Tìm các lần xác thực gần nhất trong audit log sau thời điểm thu hồi. Không thử đăng nhập bằng cách in hoặc sao chép secret; dùng kiểm tra trạng thái credential hoặc phép thử deny được phê duyệt.

**Bước 5. Xác nhận không ảnh hưởng dịch vụ khác.** Nếu role, policy, certificate hoặc secret được dùng chung, chỉ loại bỏ binding/permission dành riêng cho dịch vụ cũ. Không xóa principal hoặc secret dùng chung. Ghi lại owner mới nếu tài nguyên được chuyển giao.

**Bằng chứng:** danh sách identity và quyền trước/sau; trạng thái revoke/disable; kết quả truy cập bị từ chối; audit log đã che dữ liệu nhạy cảm; xác nhận tài nguyên dùng chung được giữ an toàn.

## Hoạt động 7: Loại bỏ tài nguyên và integration còn lại

Chỉ bắt đầu bước này khi traffic đã dừng, data disposition được duyệt và access revocation đã được xác minh.

**Bước 1. Tái kiểm tra inventory.** Đối chiếu resource inventory với cloud/Kubernetes inventory hiện tại. Tìm tài nguyên có tag service ID, owner, namespace hoặc tên cũ. Kiểm tra cả tài nguyên được tạo gián tiếp bởi operator, autoscaler, Terraform hoặc GitOps.

**Bước 2. Loại bỏ tài nguyên dedicated.** Theo change đã duyệt, loại bỏ deployment, service, ingress, HPA, cronjob, service account, role binding, volume và các tài nguyên riêng của dịch vụ. Kiểm tra manifest/state của công cụ quản lý hạ tầng để tài nguyên không bị tạo lại. Với storage, chỉ xóa sau khi hoàn tất data disposition và kiểm tra snapshot/retention.

**Bước 3. Dọn network và integration.** Gỡ route/API gateway, DNS record, service mesh entry, webhook, scheduled job, queue subscription và certificate riêng. Xác nhận endpoint cũ không còn phân giải hoặc route tới workload. Nếu DNS được dùng chung, chỉ xóa record cụ thể đã xác minh.

**Bước 4. Dọn delivery artifact.** Tắt pipeline triển khai và webhook tự động. Thu hồi deploy key/token. Giữ image, package và build artifact theo chính sách lưu trữ; chỉ xóa khi hết thời hạn và không còn consumer hoặc yêu cầu rollback.

**Bước 5. Rà soát tài nguyên mồ côi.** Kiểm tra volume, snapshot, IP, load balancer, bucket, queue, database user, log sink và registry artifact vẫn tính phí hoặc có quyền truy cập. Mỗi mục phải được gắn owner mới, quyết định giữ lại hoặc bằng chứng đã xóa.

**Bước 6. Kiểm tra trạng thái sau dọn dẹp.** Chạy lại các truy vấn inventory. Xác nhận không còn tài nguyên dedicated đang hoạt động và không có automation tái tạo chúng. Với tài nguyên không thể xóa do retention hoặc dùng chung, ghi lý do, owner và ngày xem xét lại.

**Bằng chứng:** resource inventory đã đối chiếu; kết quả truy vấn sau cleanup; danh sách tài nguyên được giữ lại kèm owner/lý do; audit record của thao tác xóa.

## Hoạt động 8: Đóng catalog, observability và hồ sơ ngừng dịch vụ

**Bước 1. Giữ lịch sử quan sát cần thiết.** Lưu dashboard hoặc truy vấn phục vụ kiểm toán, xu hướng và điều tra sự cố theo thời hạn của tổ chức. Tắt alert chỉ dành cho dịch vụ sau khi workload đã dừng và không còn traffic. Kiểm tra alert routing không còn gửi thông báo tới rotation không tồn tại.

**Bước 2. Cập nhật tài liệu.** Đánh dấu README/runbook cũ là dịch vụ đã ngừng, thêm liên kết tới dịch vụ thay thế và hồ sơ decommission. Không để tài liệu cũ hướng dẫn developer gọi endpoint đã đóng.

**Bước 3. Cập nhật catalog.** Chuyển entity sang trạng thái retired/archived theo quy ước của tổ chức. Giữ metadata cần thiết để tra cứu owner cũ, hệ thống liên quan, dịch vụ thay thế và ngày ngừng. Chỉ xóa entity hoàn toàn nếu chính sách catalog cho phép và hồ sơ lịch sử vẫn có thể truy xuất.

**Bước 4. Đối chiếu chi phí và owner.** Xác nhận không còn tài nguyên tính phí chưa có owner. Nếu còn backup, log hoặc archive theo retention, gán owner và ngày hết hạn. Chuyển support rotation và trách nhiệm vận hành về đúng nhóm.

**Bằng chứng:** dashboard/alert được lưu hoặc tắt đúng thời điểm; tài liệu có thông báo ngừng; catalog ở trạng thái cuối; báo cáo chi phí và owner của tài nguyên còn giữ.

## Hoạt động 9: Kiểm tra cuối và quyết định đóng hồ sơ

Dùng checklist dưới đây để đối chiếu từng điều kiện. Không đánh dấu đạt chỉ dựa trên lời xác nhận miệng; gắn đường dẫn, mã job, truy vấn hoặc bản ghi audit tương ứng.

| Nhóm xác minh | Câu hỏi | Bằng chứng đạt |
|---|---|---|
| Phạm vi | Đúng service, môi trường và owner đã xử lý? | Request và approval khớp service ID/environment |
| Dependency | Consumer, scheduled job, route và queue đã chuyển hoặc dừng? | Xác nhận consumer, traffic/queue metrics |
| Workload | Không còn process/pod/function tự chạy lại? | Inventory runtime sau khi dừng |
| Dữ liệu | Mỗi kho có quyết định retain/archive/delete được duyệt? | Data disposition, backup/restore hoặc delete audit |
| Quyền | Identity và credential riêng đã bị thu hồi? | IAM/RBAC state, deny test, audit log |
| Tài nguyên | Không còn tài nguyên dedicated mồ côi? | Inventory sau cleanup, owner của tài nguyên giữ lại |
| Delivery | Pipeline/webhook không thể triển khai lại dịch vụ cũ? | Workflow disabled, credential revoked |
| Quan sát | Alert phù hợp đã tắt; lịch sử cần thiết còn giữ? | Dashboard/alert state và retention record |
| Catalog | Entity đã nghỉ hưu và có liên kết thay thế/hồ sơ? | Catalog record cuối |
| Chi phí | Không còn chi phí chưa có owner hoặc quyết định? | Báo cáo cost/resource owner |

Nếu một mục chưa có bằng chứng, ghi trạng thái `pending`, owner và ngày xử lý. Chỉ đóng hồ sơ khi các điều kiện bắt buộc đạt hoặc ngoại lệ được người có thẩm quyền chấp nhận.

### Điều kiện rollback

Kích hoạt rollback hoặc tạm dừng decommission nếu xảy ra một trong các tình huống:

- Consumer quan trọng vẫn gọi endpoint cũ hoặc queue chưa xử lý xong.
- Không xác định được owner của database, bucket, role hoặc resource.
- Backup không đọc/restore được trong khi quyết định phụ thuộc vào backup đó.
- Phát hiện legal hold hoặc retention policy chưa được giải quyết.
- Credential bị thu hồi ảnh hưởng tới workload khác.
- Route, workload hoặc automation tự xuất hiện lại.
- Không thể chứng minh dữ liệu hoặc quyền đã được xử lý đúng.

Rollback phải có owner điều phối. Tùy tình huống, khôi phục route, bật lại workload từ artifact đã giữ, khôi phục cấu hình và cấp credential mới qua secret manager/IAM. Không tái sử dụng token đã bị revoke. Ghi rõ nguyên nhân, bước đã đảo ngược, tác động và điều kiện thử lại. Nếu dữ liệu đã xóa theo quyết định hợp lệ thì không giả định có thể rollback dữ liệu; đây là lý do phải hoàn tất kiểm tra retention và backup trước bước xóa.

## Dọn dẹp môi trường thực hành

Khi kết thúc bài lab:

1. Nếu bạn tạo workload trong namespace sandbox, xác nhận namespace chỉ chứa tài nguyên của bài tập trước khi xóa các tài nguyên còn lại.
2. Thu hồi credential tạm và xóa secret thử nghiệm theo quy trình của môi trường.
3. Xóa dữ liệu giả lập sau khi đã lưu bằng chứng cần thiết; không xóa bản archive dùng để minh họa retention.
4. Gỡ route, DNS, dashboard hoặc alert thử nghiệm do bạn tạo nếu chúng không còn cần thiết.
5. Giữ lại hồ sơ decommission, kết quả kiểm chứng và quyết định dữ liệu trong thư mục bài tập.
6. Kiểm tra lại cloud/Kubernetes inventory để xác nhận không còn tài nguyên lab tính phí hoặc không có owner.

Không xóa namespace, database, bucket, role, secret hay dashboard dùng chung. Nếu không chắc phạm vi sở hữu, để tài nguyên ở trạng thái an toàn và ghi lại blocker cho người quản trị.

## Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Vẫn có request sau khi đã chuyển traffic | Consumer cũ, cron hoặc client cache chưa cập nhật | Dùng access log/gateway metrics để xác định caller; liên hệ owner và giữ route cho đến khi xử lý xong |
| Workload tự tăng replica trở lại | HPA, operator hoặc GitOps controller reconciliation | Kiểm tra controller và desired state; cập nhật nguồn khai báo theo change đã duyệt |
| Queue vẫn còn message | Producer chưa dừng, consumer lỗi hoặc message cần xử lý theo retention | Kiểm tra producer/consumer, dead-letter queue và data owner trước khi purge |
| Không rõ database/bucket có dùng chung không | Tag hoặc ownership thiếu, nhiều ứng dụng dùng chung | Kiểm tra connection/access log và hỏi owner; đánh dấu unknown và không xóa |
| Service account vẫn có quyền sau khi xóa Secret | Quyền nằm ở RoleBinding/IAM policy hoặc credential khác | Kiểm tra nguồn cấp quyền, token issuer và audit log; thu hồi ở đúng control plane |
| Lệnh kiểm tra quyền trả lỗi forbidden | Người thực hiện không có quyền impersonation hoặc đọc RBAC | Dùng báo cáo IAM/RBAC hoặc nhờ operator có thẩm quyền; không cấp quyền cao hơn chỉ để bỏ qua lỗi |
| Restore backup thất bại | Backup hỏng, thiếu encryption key hoặc sai phiên bản | Dừng bước xóa; xác minh backup, key và quy trình restore với data owner |
| Tài nguyên xuất hiện lại sau cleanup | Terraform, Helm, operator hoặc pipeline vẫn quản lý tài nguyên | Tìm nguồn desired state, cập nhật cấu hình và chạy lại inventory |
| Alert vẫn gửi sau khi dịch vụ nghỉ hưu | Alert rule hoặc notification route còn hoạt động | Kiểm tra rule, label và routing; lưu lịch sử cần thiết rồi tắt đúng alert |
| Chi phí vẫn tăng | Snapshot, IP, load balancer, log retention hoặc artifact còn tồn tại | Đối chiếu billing với resource inventory; gán owner hoặc xử lý theo retention |

## Câu hỏi phản tư

1. Những nguồn nào có thể giúp phát hiện dependency mà service catalog chưa ghi nhận?
2. Bạn cần quan sát traffic trong bao lâu để có thể kết luận consumer theo lịch đã ngừng?
3. Ai có quyền quyết định dữ liệu được giữ, archive hoặc xóa? Bằng chứng nào chứng minh quyết định đó đã được thực hiện?
4. Tại sao cần kiểm tra khả năng restore trước khi xóa workload hoặc storage?
5. Làm thế nào phân biệt credential riêng của dịch vụ với credential dùng chung?
6. Khi nào nên giữ entity trong catalog ở trạng thái archived thay vì xóa hoàn toàn?
7. Những tài nguyên nào có thể tiếp tục phát sinh chi phí sau khi ứng dụng đã dừng?
8. Bạn sẽ cải thiện template/service catalog để lần decommission tiếp theo có inventory và owner đầy đủ ngay từ đầu như thế nào?

## Tiêu chí hoàn thành

Bài thực hành hoàn tất khi bạn có decommission request được xác định phạm vi và owner; dependency/resource inventory có nguồn bằng chứng; dữ liệu có quyết định xử lý được phê duyệt; lưu lượng và workload sandbox đã được dừng hoặc mô phỏng có ghi rõ; quyền truy cập đã được thu hồi và có kiểm tra deny; tài nguyên dedicated đã được đối chiếu; catalog, tài liệu và observability đã được cập nhật; cuối cùng là checklist xác minh và điều kiện rollback.

Ghi rõ bước nào đã thực hiện trên sandbox, bước nào được mô phỏng và bước nào cần approver hoặc quyền quản trị. Một hồ sơ ngừng dịch vụ tốt phải cho phép người khác xác minh được chuyện gì đã xảy ra, dữ liệu nào còn được giữ, quyền nào đã bị thu hồi và ai chịu trách nhiệm với mọi tài nguyên còn tồn tại.

