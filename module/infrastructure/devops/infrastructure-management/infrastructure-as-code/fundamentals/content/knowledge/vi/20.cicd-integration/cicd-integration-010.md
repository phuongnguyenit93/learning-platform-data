# Xác minh sau áp dụng và chuyển giao kết quả cho người vận hành

Một lần chạy IaC kết thúc thành công chỉ cho biết công cụ đã thực hiện các thao tác theo plan mà không báo lỗi ở cấp triển khai. Điều đó chưa chứng minh hệ thống đã sẵn sàng phục vụ người dùng, đường mạng hoạt động đúng, quyền truy cập được giới hạn hoặc đội vận hành có đủ thông tin để tiếp nhận.

Sau bước apply, pipeline cần xác minh kết quả trên hạ tầng thực tế, kiểm tra các điều kiện vận hành và tạo gói bàn giao có thể truy vết. Gói này giúp người vận hành biết phiên bản nào đã được triển khai, tài nguyên nào thay đổi, dịch vụ truy cập ở đâu, kiểm tra sức khỏe bằng cách nào, cảnh báo nào cần theo dõi và xử lý ra sao khi có sự cố.

Bài viết tập trung vào hai nhiệm vụ liên kết với nhau: **xác minh sau áp dụng (post-apply verification)** và **chuyển giao cho vận hành (operational handover)** trong quy trình CI/CD của Infrastructure as Code.

## 1. Vì sao cần xác minh sau apply?

Apply có thể tạo thành công resource nhưng vẫn để lại một hệ thống chưa hoạt động đúng. Ví dụ:

- Máy ảo đã ở trạng thái running nhưng dịch vụ bên trong chưa khởi động.
- Load balancer đã được tạo nhưng không có target healthy.
- DNS record tồn tại nhưng trỏ đến endpoint cũ.
- Ứng dụng truy cập được API nhưng không đọc được secret hoặc kết nối database.
- Pod đã được tạo nhưng readiness probe chưa đạt.
- Database đã available nhưng chưa có backup hoặc cảnh báo dung lượng.
- Rule mạng cho phép luồng cần thiết nhưng cũng vô tình mở truy cập từ nguồn không tin cậy.

Do đó, cần phân biệt các trạng thái sau:

| Trạng thái | Ý nghĩa | Bằng chứng |
|---|---|---|
| Apply thành công | Công cụ đã hoàn thành các thao tác trong lần chạy | Exit code, log và kết quả apply |
| Resource được cấp phát | Nền tảng báo resource đã tạo hoặc cập nhật | Resource status từ API cloud |
| Kết nối hoạt động | Client từ nguồn hợp lệ đến được endpoint | DNS, TCP, TLS hoặc HTTP test |
| Dịch vụ sẵn sàng | Workload có thể nhận và xử lý request | Readiness, target health, smoke test |
| Vận hành có thể tiếp nhận | Owner có thông tin, quyền, cảnh báo và runbook | Handover record được chấp nhận |

Một quy trình CI/CD đáng tin cậy cần kiểm tra các tầng này trước khi đánh dấu triển khai hoàn tất hoặc promotion sang môi trường tiếp theo.

## 2. Xác định tiêu chí nghiệm thu trước khi triển khai

Không nên đợi đến sau apply mới nghĩ xem cần kiểm tra điều gì. Tiêu chí nghiệm thu cần được xác định khi thiết kế thay đổi hoặc pull request.

Mỗi tiêu chí nên nêu rõ:

- Thành phần hoặc dịch vụ cần xác minh.
- Điều kiện mong đợi và ngưỡng đạt.
- Điểm thực hiện test: runner, subnet, cluster hoặc máy vận hành.
- Danh tính được dùng để kiểm tra.
- Thời gian chờ và timeout.
- Nguồn bằng chứng.
- Owner chịu trách nhiệm xử lý nếu test thất bại.

Ví dụ:

| Thành phần | Điều kiện nghiệm thu | Nơi kiểm tra |
|---|---|---|
| API nội bộ | DNS phân giải đúng, TLS hợp lệ, readiness trả HTTP 200 | Runner trong private network |
| Database | Kết nối TLS và truy vấn read-only thành công | Test workload có runtime identity |
| IAM role | Đọc secret được cấp và bị từ chối khi đọc secret ngoài phạm vi | Job dùng đúng role ứng dụng |
| Load balancer | Có target healthy và listener đúng port | Pipeline qua API cloud và health endpoint |
| Backup | Policy backup được bật, lần backup đầu tiên hoàn tất | API backup và hệ thống giám sát |
| Monitoring | Metric và log xuất hiện, alert rule được nạp | Hệ thống observability |

Tiêu chí cần kiểm tra cả điều kiện dương tính và âm tính. Ví dụ, ứng dụng phải truy cập được database của chính nó và không được truy cập database production của nhóm khác.

Với thay đổi có rủi ro cao, cần xác định trước tiêu chí dừng. Nếu test bảo mật hoặc tính toàn vẹn dữ liệu thất bại, pipeline phải chặn promotion và chuyển kết quả đến owner có trách nhiệm.

## 3. Gắn kết quả xác minh với đúng lần triển khai

Bằng chứng sau apply chỉ có giá trị khi xác định được nó thuộc lần triển khai nào. Pipeline nên ghi nhận tối thiểu:

- Commit SHA hoặc phiên bản source.
- Module version và provider lock file.
- Environment, account/project, region.
- Root configuration, workspace và backend/state key.
- Pipeline run ID và thời điểm thực hiện.
- Danh tính hoặc role thực thi.
- Plan đã được review và lần apply tương ứng.
- Bộ test và phiên bản test runner.
- Kết quả từng test cùng thời gian chạy.

Không nên chỉ lưu một dòng “deployment successful”. Nếu có sự cố vài ngày sau, đội vận hành cần biết chính xác commit nào đã thay đổi network, IAM, database hoặc service.

Các artifact như plan file, state export và log có thể chứa thông tin nhạy cảm. Nếu cần lưu để phục vụ kiểm toán, hãy đặt chúng trong kho artifact có phân quyền và thời hạn lưu giữ phù hợp. Không đưa state hoặc plan thô vào log công khai hay ticket không được bảo vệ.

## 4. Kiểm tra đúng môi trường và danh tính trước khi xác minh

Một test có thể trả kết quả tốt nhưng đang chạy nhầm account, subscription, project hoặc cluster. Vì vậy, trước khi gọi endpoint hay kiểm tra quyền, cần xác minh ngữ cảnh triển khai.

Ví dụ với AWS:

~~~bash
aws sts get-caller-identity
~~~

Pipeline có thể so sánh account ID với giá trị đã khai báo cho môi trường. Với Kubernetes, xác minh context và namespace:

~~~bash
kubectl config current-context
kubectl get namespace application
~~~

Các thông tin cần đối chiếu:

- Account hoặc project ID.
- Region và provider alias.
- Role hoặc workload identity.
- Backend và workspace.
- Namespace hoặc cluster context.
- Commit và artifact version.
- Environment label.

Nếu bất kỳ giá trị quan trọng nào không khớp, dừng xác minh. Không tiếp tục kiểm tra endpoint hoặc chạy smoke test với danh tính sai, vì kết quả có thể tạo cảm giác an toàn giả.

Danh tính dùng để xác minh cũng nên có quyền tối thiểu. Job kiểm tra health thường chỉ cần quyền đọc trạng thái hoặc gọi endpoint, không cần quyền quản trị hạ tầng.

## 5. Đối chiếu kết quả apply với resource và output

Sau apply, lấy các output cần thiết từ root configuration và đối chiếu với tài nguyên trên nền tảng.

Ví dụ Terraform:

~~~bash
terraform output -raw service_endpoint
terraform state list
~~~

Chỉ lấy output không nhạy cảm dành cho kiểm tra. Lệnh terraform output -json có thể hiển thị cả giá trị của output sensitive trong dữ liệu JSON; không đưa toàn bộ kết quả vào log hoặc artifact không được bảo vệ.

Đối với từng resource quan trọng, xác minh:

- Resource ID và tên định danh đúng.
- Account, region, project hoặc subscription đúng.
- Resource status ở trạng thái mong đợi.
- Các thuộc tính quan trọng khớp với cấu hình đã phê duyệt.
- Quan hệ phụ thuộc đã được tạo, ví dụ target đã đăng ký vào load balancer.
- Tag, owner và environment metadata được gắn đúng.
- Không có resource ngoài phạm vi bị thay đổi.

Không nên coi output của Terraform là bằng chứng duy nhất. Output có thể phản ánh giá trị state nhưng không chứng minh dịch vụ đích đang hoạt động. Cần kết hợp với API của nền tảng và kiểm tra từ góc nhìn của workload.

## 6. Xác minh mạng và endpoint

Kiểm tra mạng cần được chạy từ vị trí đại diện cho client thật. Runner bên ngoài private network không thể chứng minh workload trong subnet riêng truy cập được database hoặc internal API.

Các bước kiểm tra có thể gồm:

1. DNS phân giải đến endpoint mong đợi.
2. Route và firewall cho phép đường kết nối cần thiết.
3. TCP handshake đến đúng port.
4. TLS certificate hợp lệ và đúng hostname.
5. HTTP endpoint trả về status và nội dung mong đợi.
6. Các đường kết nối không được phép vẫn bị chặn.

Ví dụ kiểm tra HTTPS:

~~~bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  https://api.internal.example/readyz
~~~

Nếu dùng CA nội bộ, runner phải có CA bundle được tin cậy. Không tắt xác minh TLS để làm test xanh.

Nên kiểm tra cả positive và negative path:

| Nguồn | Đích | Kết quả mong đợi |
|---|---|---|
| App subnet | API nội bộ qua HTTPS | Allow |
| App subnet | Database qua port được cấp | Allow |
| Internet không tin cậy | Database private endpoint | Deny |
| Dev workload | Database production | Deny |
| Runner vận hành được cấp quyền | Metrics endpoint | Allow |
| Namespace không liên quan | Internal admin endpoint | Deny |

Nếu một test thất bại, ghi rõ hostname, port, source location và bước lỗi. “Network test failed” không đủ để người vận hành phân biệt DNS, route, firewall, TLS hay listener.

## 7. Xác minh quyền truy cập và bảo mật

Sau apply, cần kiểm tra quyền thực tế bằng danh tính của workload hoặc principal được cấp, thay vì chỉ kiểm tra policy resource tồn tại.

Một permission test nên có hai nhóm:

**Quyền cần được cấp:**

- Workload đọc secret cấu hình của chính ứng dụng.
- Ứng dụng ghi log vào đúng stream.
- Service account đọc object trong bucket được cấp.
- Operator đọc metric và log thuộc phạm vi vận hành.

**Quyền phải bị từ chối:**

- Workload đọc secret của ứng dụng khác.
- Role runtime thay đổi IAM policy.
- Job development sửa resource production.
- Service account xóa database hoặc thay đổi network firewall ngoài phạm vi.

Với Kubernetes, có thể kiểm tra một hành động cụ thể:

~~~bash
kubectl auth can-i get deployments -n application
kubectl auth can-i delete secrets -n production
~~~

Kết quả cần được diễn giải theo danh tính hiện tại và đúng context. Với cloud IAM, có thể kết hợp policy simulator với một số kiểm tra thực tế trong môi trường test.

Không dùng thao tác destructive trên tài nguyên thật để chứng minh quyền bị từ chối. Hãy dùng API an toàn, policy simulation hoặc resource thử nghiệm.

Secret access test chỉ ghi kết quả PASS/FAIL. Không in secret value, token, credential hoặc response chứa dữ liệu nhạy cảm vào log.

## 8. Kiểm tra readiness và hành vi của dịch vụ

Resource status không tương đương service readiness. Một máy ảo running có thể chưa khởi động ứng dụng; database available có thể chưa chấp nhận kết nối từ runtime identity.

Một chuỗi kiểm tra readiness có thể gồm:

- Bootstrap hoặc cloud-init hoàn tất.
- Service process đã khởi động.
- Port ứng dụng đang listen.
- Dependency thiết yếu có thể truy cập.
- Health endpoint trả về trạng thái mong đợi.
- Load balancer target ở trạng thái healthy.
- Pod hoặc task đạt điều kiện Ready.
- Ứng dụng xử lý được một request an toàn.

Với Kubernetes:

~~~bash
kubectl rollout status deployment/api \
  --namespace application \
  --timeout=120s

kubectl get pods -n application
kubectl get endpointslices -n application
~~~

Cần xác minh số replica Ready, image digest và endpoint backend. Pod Running nhưng chưa Ready chưa nên nhận traffic.

Với database, kiểm tra DNS, TCP, TLS, xác thực và một truy vấn read-only. Với queue, có thể gửi một message test có định danh riêng, xác minh consumer xử lý và cleanup dữ liệu test sau đó.

Readiness endpoint nên kiểm tra các dependency thiết yếu cho việc phục vụ request. Không đưa dependency tùy chọn vào readiness nếu việc đó khiến dịch vụ bị đánh dấu không sẵn sàng trong khi chức năng cốt lõi vẫn hoạt động.

## 9. Kiểm tra backup, monitoring và khả năng vận hành

Một thay đổi hạ tầng có thể tạo ra dịch vụ chạy được nhưng chưa đủ điều kiện vận hành. Trước khi bàn giao, cần kiểm tra các cơ chế bảo vệ và quan sát.

### Backup và phục hồi

- Backup policy được bật cho resource cần bảo vệ.
- Lịch backup và retention đúng môi trường.
- Backup đầu tiên đã hoàn tất nếu yêu cầu nghiệm thu cần có bản backup.
- Encryption và quyền truy cập backup phù hợp.
- Có runbook restore và người chịu trách nhiệm.
- Với thay đổi quan trọng, có bằng chứng đã kiểm thử restore theo lịch hoặc trong môi trường phù hợp.

Chỉ thấy backup policy tồn tại chưa chứng minh có thể phục hồi. Trạng thái job và kết quả restore test mới cung cấp bằng chứng mạnh hơn.

### Monitoring và cảnh báo

- Metrics cần thiết đã xuất hiện.
- Log được gửi vào đúng workspace, stream hoặc tenant.
- Dashboard có thể truy cập bởi nhóm vận hành.
- Alert rule đã được nạp và có route đến đúng kênh trực.
- Alert không bị tắt hoặc đặt ngưỡng sai.
- Có hướng dẫn phân biệt cảnh báo thông tin và cảnh báo cần hành động.

Có thể phát một sự kiện test có đánh dấu để xác minh đường đi alert, nhưng cần tránh tạo cảnh báo giả gây nhiễu cho đội trực.

### Khả năng hỗ trợ

- Owner dịch vụ được xác định.
- Runbook và sơ đồ kiến trúc được cập nhật.
- Quyền truy cập vận hành được kiểm tra.
- Capacity, quota và giới hạn dịch vụ được ghi nhận.
- Các dependency và điểm liên hệ hỗ trợ được nêu rõ.

## 10. Tổ chức post-apply verification trong CI/CD

Pipeline nên chia việc xác minh thành các gate có kết quả rõ ràng. Không nên gộp mọi kiểm tra vào một script dài chỉ trả về exit code chung.

~~~mermaid
flowchart TD
    PR["Pull request và review"] --> PLAN["Plan và policy checks"]
    PLAN --> APPROVE["Phê duyệt thay đổi"]
    APPROVE --> APPLY["Terraform apply"]
    APPLY --> ID["Xác minh account, role và backend"]
    ID --> RESOURCE["Kiểm tra resource và output"]
    RESOURCE --> NET["Network và endpoint tests"]
    RESOURCE --> PERM["Permission tests"]
    RESOURCE --> READY["Readiness và smoke tests"]
    NET --> OBS["Backup, monitoring và evidence"]
    PERM --> OBS
    READY --> OBS
    OBS --> GATE{"Đạt tiêu chí nghiệm thu?"}
    GATE -- "Không" --> HOLD["Giữ deployment, thông báo owner"]
    GATE -- "Có" --> HANDOVER["Tạo gói bàn giao"]
    HANDOVER --> PROMOTE["Cho phép promotion hoặc đóng triển khai"]
~~~

Các gate nên có trách nhiệm riêng:

| Gate | Mục đích | Khi thất bại |
|---|---|---|
| Identity/context | Xác nhận đúng account, role, region và workspace | Dừng ngay, không tiếp tục kiểm tra |
| Resource verification | Xác nhận ID, trạng thái và output | Thu thập resource details và chuyển owner |
| Network | Xác nhận DNS, route, TCP, TLS và allow/deny | Giữ deployment, chuyển nhóm network |
| Permission | Xác nhận quyền cần và quyền bị cấm | Chặn promotion, chuyển nhóm IAM/security |
| Readiness | Xác nhận service và dependency hoạt động | Chờ có giới hạn rồi điều tra |
| Operational controls | Backup, monitoring, alert và runbook | Chặn handover nếu yêu cầu bắt buộc chưa đạt |
| Handover | Tạo evidence và xác nhận owner tiếp nhận | Giữ trạng thái pending handover |

Pipeline có thể dùng chung workflow cho nhiều môi trường, nhưng phải chọn backend, credential và endpoint theo môi trường một cách tường minh. Production cần approval và quyền apply riêng.

## 11. Chờ các dịch vụ hội tụ với timeout có giới hạn

Một số thay đổi cloud cần thời gian để lan truyền. DNS, IAM policy, load balancer target và endpoint có thể chưa sẵn sàng ngay sau khi apply.

Vì vậy, test nên có:

- Thời gian chờ tối đa cho từng điều kiện.
- Retry có giới hạn cho lỗi tạm thời.
- Khoảng chờ tăng dần nếu phù hợp.
- Phân biệt lỗi timeout, authorization, DNS và application health.
- Kết thúc sớm với lỗi cấu hình rõ ràng.
- Lưu số lần thử và thời gian đạt trạng thái.

Không retry vô hạn để pipeline cuối cùng chuyển xanh. Nếu target load balancer vẫn unhealthy sau timeout, cần báo endpoint, target và health check reason để người phụ trách điều tra.

Permission denied thường chỉ ra policy hoặc identity chưa đúng; retry liên tục ít có ích. DNS NXDOMAIN có thể do record sai hoặc chưa được tạo; cần phân loại thay vì báo chung là dịch vụ chưa sẵn sàng.

## 12. Xử lý khi xác minh thất bại

Khi post-apply test thất bại, trạng thái triển khai nên được đánh dấu rõ, ví dụ APPLY_SUCCEEDED_VERIFICATION_FAILED hoặc HANDOVER_PENDING. Không nên gắn nhãn hoàn tất chỉ vì lệnh apply đã trả về thành công.

Quy trình xử lý:

1. Dừng promotion sang môi trường tiếp theo.
2. Giữ lại commit, pipeline run ID, plan/apply log và kết quả test.
3. Xác định gate thất bại và phạm vi ảnh hưởng.
4. Phân biệt lỗi hạ tầng, network, identity, application hoặc test runner.
5. Thông báo đúng owner với bằng chứng có thể tái hiện.
6. Quyết định sửa cấu hình, chạy lại test, áp dụng forward fix hoặc rollback theo runbook.
7. Chạy lại toàn bộ kiểm tra bị ảnh hưởng sau khi khắc phục.
8. Chỉ mở gate khi tiêu chí nghiệm thu đã đạt hoặc ngoại lệ được phê duyệt.

Không tự động rollback mọi thay đổi khi một health check thất bại. Một lần rollback có thể làm mất dữ liệu hoặc phá vỡ phụ thuộc đã được tạo. Cần phân biệt lỗi có thể sửa tại chỗ, lỗi cần rollback ứng dụng và lỗi cần phục hồi hạ tầng.

## 13. Rollback và phục hồi cần có kế hoạch riêng

Rollback ứng dụng và rollback hạ tầng không giống nhau.

**Ứng dụng:** thường có thể quay lại artifact hoặc image digest trước đó nếu tương thích với schema và hạ tầng hiện tại.

**Hạ tầng:** có thể cần một thay đổi IaC mới để đưa cấu hình về phiên bản trước. Không phải mọi thay đổi đều đảo ngược an toàn; việc xóa database, đổi encryption key hoặc thay đổi schema có thể không thể rollback đơn giản.

Trước triển khai, cần xác định:

- Resource nào có thể thay thế hoặc xóa.
- Thao tác nào có nguy cơ mất dữ liệu.
- Backup và restore point.
- Tương thích giữa phiên bản ứng dụng và schema.
- Phương án forward fix.
- Điều kiện kích hoạt rollback.
- Người có quyền quyết định và thực hiện.

Nếu Terraform apply thất bại giữa chừng, một phần resource có thể đã được tạo và state có thể đã cập nhật một phần. Không sửa state bằng tay hoặc chạy lại apply một cách mù quáng. Hãy kiểm tra state, tạo plan mới và review các hành động tiếp theo.

Rollback nên được thực hiện qua quy trình có kiểm soát, dùng mã và plan được review. Tránh dùng lệnh destroy toàn bộ root module chỉ để đưa pipeline về trạng thái xanh.

## 14. Gói bàn giao cho người vận hành

Handover package là tập hợp thông tin giúp đội vận hành tiếp nhận hệ thống mà không phải tái dựng lịch sử triển khai từ log rời rạc.

Một gói bàn giao nên gồm:

### Thông tin triển khai

- Tên dịch vụ và môi trường.
- Commit SHA hoặc release version.
- Pipeline run ID và thời điểm apply.
- Root configuration, module version và provider version.
- Account/project, region, backend và workspace.
- Người hoặc role thực hiện triển khai.
- Tóm tắt resource được tạo, cập nhật hoặc thay thế.

### Thông tin sử dụng

- Endpoint, DNS name và port.
- Resource ID quan trọng.
- Dependency bên ngoài.
- Danh tính runtime và quyền đã cấp.
- Hướng dẫn truy cập dashboard, log và metrics.
- Giới hạn capacity, quota và scaling.

Chỉ bàn giao reference hoặc đường dẫn tới secret manager. Không ghi secret value, token hoặc private key vào handover document.

### Thông tin vận hành

- Health check và smoke test.
- Dashboard và alert.
- Backup policy, retention và restore procedure.
- Runbook triển khai, restart, scale và xử lý sự cố.
- Các lỗi đã biết và giới hạn hiện tại.
- Owner dịch vụ, nhóm trực và kênh liên hệ.
- Quy trình yêu cầu thay đổi và phê duyệt.
- Rollback hoặc recovery plan.

### Bằng chứng

- Kết quả post-apply test.
- Kết quả policy và permission test.
- Resource verification.
- Bằng chứng backup và monitoring.
- Link đến pull request, plan review và pipeline run.
- Danh sách ngoại lệ đã được phê duyệt cùng thời hạn.

## 15. Mẫu bản ghi bàn giao

Có thể dùng một mẫu thống nhất trong artifact hoặc ticket triển khai:

~~~yaml
service: payments-api
environment: staging
release:
  commit: "<commit-sha>"
  pipeline_run: "<pipeline-run-id>"
  applied_at: "<timestamp>"
  module_version: "<module-version>"
target:
  account_or_project: "<target-id>"
  region: "<region>"
  workspace: "<workspace>"
  backend_reference: "<backend-reference>"
resources:
  - name: application-load-balancer
    id: "<resource-id>"
    status: verified
  - name: application-database
    id: "<resource-id>"
    status: available
verification:
  network: passed
  permissions: passed
  readiness: passed
  backup: passed
  monitoring: passed
handover:
  service_owner: "<team>"
  operations_owner: "<team>"
  runbook: "<internal-link>"
  dashboard: "<internal-link>"
  known_issues: []
  exceptions: []
  accepted_by: "<operator-or-team>"
  accepted_at: "<timestamp>"
~~~

Đây là mẫu cấu trúc, cần điều chỉnh theo hệ thống ticket hoặc deployment record của tổ chức. Không điền dữ liệu giả như thể đó là kết quả thực tế. Các giá trị placeholder phải được pipeline hoặc người triển khai thay bằng dữ liệu có thể xác minh.

Không lưu thông tin bí mật trong bản ghi. Backend reference, endpoint nội bộ và resource ID cũng cần tuân theo chính sách phân loại thông tin của tổ chức.

## 16. Xác định trách nhiệm bàn giao

Bàn giao cần có người tạo bằng chứng và người tiếp nhận trách nhiệm vận hành.

| Vai trò | Trách nhiệm |
|---|---|
| IaC/Platform engineer | Mã, plan, apply, resource verification và tài liệu hạ tầng |
| Application owner | Kiểm tra chức năng, dependency và readiness của ứng dụng |
| Security/IAM owner | Xác nhận policy, quyền và ngoại lệ bảo mật |
| Operations/SRE | Dashboard, alert, runbook, backup và tiếp nhận vận hành |
| Release manager hoặc approver | Xác nhận gate, phê duyệt promotion và lưu hồ sơ |

Một nhóm có thể kiêm nhiều vai trò, nhưng trách nhiệm cần được ghi rõ. Nếu chưa có operator hoặc owner nhận bàn giao, trạng thái nên là pending handover và phải có người theo dõi tiếp.

Bàn giao hoàn tất khi người tiếp nhận xác nhận họ có thể tìm được tài liệu, truy cập công cụ cần thiết và biết cách phản ứng với cảnh báo hoặc sự cố.

## 17. Theo dõi sau bàn giao

Một số vấn đề chỉ xuất hiện sau khi workload nhận tải thật. Vì vậy, nên có giai đoạn theo dõi sau triển khai (post-deployment observation hoặc soak period).

Trong giai đoạn này:

- Theo dõi error rate, latency và saturation.
- Kiểm tra target health và tỷ lệ request thành công.
- Xem log lỗi và cảnh báo mới.
- Xác nhận backup job chạy theo lịch.
- Theo dõi quota, capacity và chi phí bất thường.
- Xác nhận người trực biết cách xử lý alert.
- Ghi nhận sự cố và cập nhật runbook.

Thời gian theo dõi tùy loại thay đổi và yêu cầu dịch vụ. Một thay đổi tag nhỏ có thể không cần soak period dài; thay đổi network, database hoặc load balancer có thể cần theo dõi kỹ hơn.

Không nên đóng hoàn toàn change record nếu tiêu chí hậu kiểm bắt buộc chưa được xác nhận. Nếu có ngoại lệ, phải ghi rõ owner và thời hạn xem xét.

## 18. Các lỗi thường gặp khi xác minh và bàn giao

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Coi apply thành công là triển khai hoàn tất | Dịch vụ có thể chưa sẵn sàng | Thêm network, permission và readiness gates |
| Kiểm tra nhầm account hoặc workspace | Bằng chứng không thuộc môi trường vừa triển khai | Xác minh identity và backend trước test |
| Chỉ kiểm tra resource status | Không phát hiện lỗi kết nối hoặc ứng dụng | Kiểm tra từ góc nhìn workload |
| Chỉ test quyền được phép | Bỏ sót quyền quá rộng | Thêm negative permission test |
| Chạy test từ vị trí mạng không đại diện | Kết quả sai lệch so với người dùng hoặc workload | Dùng runner trong network boundary phù hợp |
| Retry vô hạn | Che giấu lỗi và làm pipeline treo | Dùng timeout, retry giới hạn và phân loại lỗi |
| Đưa output nhạy cảm vào log | Có thể lộ dữ liệu | Chỉ công bố output cần thiết và bảo vệ artifact |
| Không kiểm tra backup và alert | Hệ thống chạy nhưng chưa sẵn sàng vận hành | Thêm operational readiness gate |
| Handover chỉ có link pipeline | Operator thiếu endpoint, runbook và owner | Dùng mẫu bàn giao thống nhất |
| Không xác nhận người tiếp nhận | Không rõ ai chịu trách nhiệm sau release | Ghi operator owner và acceptance |
| Rollback tự động khi mọi test fail | Có thể gây mất dữ liệu hoặc gián đoạn lớn hơn | Chọn phương án theo runbook và loại thay đổi |
| Không theo dõi sau bàn giao | Lỗi xuất hiện dưới tải thật không được phát hiện sớm | Có soak period và post-release monitoring |

## Danh sách kiểm tra trước khi đánh dấu triển khai hoàn tất

- [ ] Commit, pipeline run, environment và module version được ghi nhận.
- [ ] Account/project, region, role, backend và workspace đã được xác minh.
- [ ] Resource ID, output và trạng thái tài nguyên khớp với phạm vi triển khai.
- [ ] DNS, route, TCP, TLS và endpoint được kiểm tra từ vị trí phù hợp.
- [ ] Kết nối được phép hoạt động và kết nối ngoài phạm vi bị chặn.
- [ ] Workload có đúng quyền cần thiết; quyền nhạy cảm ngoài phạm vi bị từ chối.
- [ ] Readiness, target health và smoke test đạt.
- [ ] Database, queue và dependency thiết yếu hoạt động.
- [ ] Backup, encryption, monitoring, log và alert đã được kiểm tra.
- [ ] Các test có timeout, retry giới hạn và bằng chứng rõ ràng.
- [ ] Không có secret hoặc state nhạy cảm trong log và handover artifact.
- [ ] Runbook, dashboard, owner và recovery plan được cập nhật.
- [ ] Người vận hành đã xác nhận tiếp nhận trách nhiệm.
- [ ] Ngoại lệ và known issue có owner, phạm vi và thời hạn.
- [ ] Giai đoạn theo dõi sau triển khai có người chịu trách nhiệm.

Xác minh sau apply biến kết quả triển khai thành bằng chứng vận hành. Khi pipeline xác nhận đúng môi trường, kiểm tra resource, mạng, quyền, readiness và các cơ chế bảo vệ, đội triển khai có thể chuyển giao một hệ thống có thể quan sát và hỗ trợ. Handover hoàn chỉnh kết nối thay đổi trong mã với trách nhiệm vận hành sau release, giúp người tiếp nhận hiểu hệ thống đang chạy phiên bản nào, cần theo dõi điều gì và phải làm gì khi có sự cố.

