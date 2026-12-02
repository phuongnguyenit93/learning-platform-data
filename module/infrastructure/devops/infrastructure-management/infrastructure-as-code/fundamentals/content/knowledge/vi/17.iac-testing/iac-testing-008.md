# Kiểm thử truy cập mạng, quyền và khả năng sẵn sàng sau triển khai

Triển khai IaC thành công chỉ cho biết công cụ đã tạo hoặc cập nhật tài nguyên theo kế hoạch. Điều đó chưa chứng minh ứng dụng có thể kết nối qua mạng, danh tính có đúng quyền hoặc dịch vụ đã sẵn sàng nhận tải. Một virtual machine có thể ở trạng thái running nhưng ứng dụng chưa khởi động; load balancer có thể đã được tạo nhưng không có target healthy; service account có thể tồn tại nhưng thiếu quyền đọc secret hoặc ghi vào storage.

Vì vậy, kiểm thử IaC cần đi xa hơn bước kiểm tra cú pháp và plan. Sau khi triển khai, nhóm cần xác minh đường đi mạng, quyền truy cập được phép và bị từ chối, trạng thái sẵn sàng của tài nguyên và hành vi của dịch vụ. Các kiểm tra này nên chạy tự động từ đúng vị trí mạng, dùng đúng danh tính và có kết quả đủ rõ để pipeline quyết định tiếp tục hay dừng.

Bài viết trình bày cách tổ chức kiểm thử từ mã nguồn đến sau triển khai, tập trung vào ba nhóm: **network reachability**, **permissions** và **readiness**.

## 1. Kiểm thử IaC xác minh điều gì?

Một cấu hình IaC có thể hợp lệ về cú pháp nhưng vẫn tạo ra hệ thống không hoạt động. Ví dụ:

- Security group cho phép HTTPS nhưng route table không có đường đến subnet đích.
- DNS record tồn tại nhưng trỏ đến địa chỉ sai.
- Load balancer đã được tạo nhưng health check dùng sai path.
- Workload chạy bằng service account thiếu quyền đọc secret.
- Database đã chuyển sang trạng thái available nhưng ứng dụng không xác thực được.
- Kubernetes Deployment đã được apply nhưng Pod chưa Ready.
- Network policy cho phép lưu lượng từ namespace ứng dụng nhưng chặn nhầm DNS.

Kiểm thử cần trả lời các câu hỏi thực tế:

1. Cấu hình có hợp lệ và tuân thủ quy ước không?
2. Plan có tạo đúng tài nguyên và quyền như mong đợi không?
3. Từ đúng nguồn mạng, workload có đến được dịch vụ cần thiết không?
4. Danh tính của workload có đúng quyền cần thiết và bị từ chối ở các quyền không được phép không?
5. Tài nguyên và ứng dụng đã sẵn sàng nhận lưu lượng chưa?
6. Kết quả có thể được tái hiện, lưu lại và truy vết theo commit, môi trường và lần triển khai không?

Kiểm thử nên được chia theo tầng để lỗi được phát hiện sớm:

~~~mermaid
flowchart TD
    CODE["Mã IaC và module"] --> STATIC["Format, validate, lint và scan"]
    STATIC --> PLAN["Plan và policy checks"]
    PLAN --> DEPLOY["Triển khai vào môi trường kiểm thử"]
    DEPLOY --> NETWORK["Kiểm thử DNS, route, TCP và TLS"]
    DEPLOY --> PERM["Kiểm thử danh tính và quyền"]
    DEPLOY --> READY["Kiểm thử health và readiness"]
    NETWORK --> RESULT["Tổng hợp kết quả"]
    PERM --> RESULT
    READY --> RESULT
    RESULT --> GATE{"Đạt tất cả điều kiện?"}
    GATE -- "Không" --> FAIL["Dừng promotion và điều tra"]
    GATE -- "Có" --> PROMOTE["Cho phép bước tiếp theo"]
~~~

Kiểm tra tĩnh và plan giúp phát hiện lỗi trước khi tạo hạ tầng. Kiểm thử sau triển khai xác minh hệ thống thực tế đã hoạt động theo hợp đồng mong đợi.

## 2. Phân biệt kiểm tra resource với kiểm tra dịch vụ

Trạng thái resource do provider báo cáo không đồng nghĩa với trạng thái sẵn sàng của dịch vụ.

| Tầng | Ví dụ | Điều được xác minh |
|---|---|---|
| IaC configuration | Format, validate, lint | Mã có cấu trúc hợp lệ và đáp ứng quy tắc |
| Deployment plan | Terraform plan, policy check | Tài nguyên và thay đổi dự kiến phù hợp |
| Cloud resource | VM running, database available | Nền tảng đã cấp phát tài nguyên |
| Network path | DNS, TCP, TLS, HTTP | Các thành phần có thể giao tiếp qua đường mong đợi |
| Permission | IAM, RBAC, secret access | Danh tính có quyền đúng phạm vi |
| Workload readiness | Pod Ready, target healthy | Ứng dụng đã khởi động và có thể nhận tải |
| Service behavior | Smoke test, API test | Chức năng cơ bản thực hiện được |

Một VM có thể running nhưng service bên trong chưa listen port. Một database có thể available nhưng user ứng dụng chưa được cấp quyền. Một Pod có thể tồn tại nhưng readiness probe vẫn thất bại. Cần kiểm tra ở tầng phù hợp với điều kiện cần xác minh.

## 3. Xây dựng chiến lược kiểm thử theo rủi ro

Không phải mọi tài nguyên đều cần cùng một bộ kiểm thử. Hãy chọn test theo tác động nếu cấu hình sai.

Các tài nguyên mạng, IAM, database, secret, encryption và backup thường cần kiểm thử sâu vì sai sót có thể ảnh hưởng bảo mật hoặc dữ liệu. Tag hoặc metadata ít rủi ro có thể được kiểm tra bằng static policy.

| Thành phần | Kiểm thử chính | Ví dụ điều kiện đạt |
|---|---|---|
| VPC/VNet và subnet | CIDR, route, DNS và luồng kết nối | Workload đến được endpoint được phép |
| Firewall/security group | Allow và deny test | Cổng cần thiết mở; cổng không được phép bị chặn |
| Load balancer | Listener, target health, TLS | Có target healthy và chứng thư hợp lệ |
| IAM/service account | Identity và authorization | Được phép thao tác cần thiết, bị từ chối thao tác ngoài phạm vi |
| Secret manager | Truy cập theo role | Workload đọc được secret cần thiết mà không in giá trị |
| Database | Kết nối, xác thực, truy vấn kiểm tra | Ứng dụng kết nối bằng danh tính được cấp |
| Kubernetes | Rollout, readiness và NetworkPolicy | Workload Ready và giao tiếp đúng policy |
| Storage/queue | Quyền đọc/ghi và mã hóa | Chỉ workload được phép mới truy cập |

Mỗi test cần có điều kiện đầu vào, điểm chạy, kết quả mong đợi, timeout và cách xử lý khi thất bại. Một test chỉ báo “deployment failed” mà không chỉ ra endpoint, identity hoặc resource liên quan sẽ khó điều tra.

## 4. Kiểm tra trước khi triển khai

Kiểm thử sau triển khai cần được hỗ trợ bởi các bước kiểm tra trước đó. Một pipeline điển hình có thể chạy:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

Các lệnh này kiểm tra định dạng, khởi tạo provider/module cần thiết mà không kết nối backend thật và xác nhận cấu hình Terraform hợp lệ. Tùy dự án, có thể bổ sung:

- TFLint để phát hiện cấu hình và quy tắc provider đáng ngờ.
- Checkov hoặc công cụ tương đương để quét cấu hình bảo mật.
- Secret scanner để phát hiện credential bị đưa vào repository.
- Policy as code để chặn public storage, quyền quá rộng hoặc thiếu encryption.
- Kiểm tra phiên bản provider và module theo lock file.

Sau đó tạo plan trong đúng root configuration, backend, workspace và môi trường:

~~~bash
terraform plan -out=tfplan
~~~

Plan cần được kiểm tra trước khi apply. Đặc biệt xem các thao tác create, update, replace và destroy; thay đổi IAM, route, firewall, encryption, backup và public exposure.

Plan không thay thế kiểm thử thực tế. Nó mô tả hành động dự kiến dựa trên cấu hình và thông tin provider, còn network và readiness test cần chạy sau khi tài nguyên đã tồn tại.

## 5. Kiểm thử truy cập mạng

Network test cần xác minh đường đi từ nguồn thực tế đến đích thực tế. Một rule firewall có vẻ đúng trong mã chưa chứng minh lưu lượng sẽ đến được dịch vụ. Kết nối còn phụ thuộc DNS, route, subnet, gateway, network ACL, security group, firewall, proxy và listener ở đích.

### Xác định rõ nguồn và đích

Trước khi chạy test, ghi nhận:

- Workload hoặc network source nơi test được thực hiện.
- Destination hostname hoặc IP.
- Protocol và port.
- DNS resolver được sử dụng.
- Route và security policy liên quan.
- Kết quả mong đợi: allow hay deny.

Test từ laptop của kỹ sư có thể không đại diện cho đường đi của workload trong private subnet. Nên chạy probe từ runner hoặc test agent có vị trí mạng tương đương workload cần kiểm tra.

Ví dụ, ứng dụng trong private subnet cần kết nối database qua TCP port 5432. Kiểm tra từ một runner nằm trong cùng network boundary hoặc một test workload được triển khai riêng cho mục đích này.

### Kiểm tra DNS

Tên dịch vụ cần phân giải về địa chỉ mong đợi:

~~~bash
dig +short database.internal.example
~~~

Hoặc trên Linux:

~~~bash
getent hosts database.internal.example
~~~

Kết quả cần được so sánh với vùng địa chỉ hoặc endpoint đã được phê duyệt. Chỉ nhận được một địa chỉ IP không có nghĩa địa chỉ đó đúng. Với private DNS, cần xác minh resolver và zone association của đúng VPC/VNet.

### Kiểm tra TCP

Có thể dùng netcat để xác minh cổng TCP có thể kết nối:

~~~bash
nc -z -w 5 database.internal.example 5432
~~~

Lệnh thành công chỉ chứng minh TCP handshake đến được cổng đích. Nó chưa chứng minh database chấp nhận thông tin xác thực hoặc truy vấn hoạt động.

Nếu test thất bại, kiểm tra theo đường đi:

1. Hostname có phân giải đúng không?
2. Source subnet có route đến destination không?
3. Network ACL, security group và firewall có cho phép đúng chiều không?
4. Listener có đang mở trên port đó không?
5. Destination có route trả lời về source không?

ICMP ping có thể bị chặn theo policy dù ứng dụng vẫn hoạt động. Vì vậy, không dùng ping làm bằng chứng duy nhất về khả năng truy cập dịch vụ.

### Kiểm tra HTTP và TLS

Với endpoint HTTPS, cần xác minh DNS, kết nối TCP, TLS certificate và phản hồi HTTP:

~~~bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  https://api.staging.example/healthz
~~~

Nếu dùng CA nội bộ, cung cấp CA bundle được tin cậy:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/ssl/certs/company-ca.pem \
  https://api.staging.example/healthz
~~~

Không dùng tùy chọn bỏ qua xác minh chứng thư trong test đạt chuẩn. Tùy chọn đó có thể hữu ích để điều tra tạm thời, nhưng không chứng minh client có thể xác minh danh tính server trong vận hành thật.

Kiểm tra HTTP nên xác minh status code và nội dung phản hồi ở mức cần thiết. Endpoint trả về 200 nhưng phụ thuộc database đang lỗi vẫn có thể không đáp ứng yêu cầu readiness.

### Kiểm tra cả allow và deny

Một bộ network test tốt kiểm tra cả kết nối cần có lẫn kết nối cần bị chặn.

| Nguồn | Đích | Kết quả mong đợi |
|---|---|---|
| App subnet | Database private endpoint, port được cấp | Allow |
| App subnet | Secret manager private endpoint | Allow |
| Internet không tin cậy | Database private endpoint | Deny |
| Dev workload | Database production | Deny |
| Workload ứng dụng | Endpoint nội bộ được phê duyệt | Allow |
| Namespace không liên quan | Service nội bộ bị giới hạn | Deny |

Negative test rất quan trọng. Nếu chỉ kiểm tra đường được phép, nhóm có thể bỏ sót rule quá rộng khiến môi trường không còn được cô lập.

## 6. Kiểm tra quyền truy cập và danh tính

Permission test cần xác minh hai mặt:

- Danh tính có thể thực hiện những thao tác ứng dụng cần.
- Danh tính không thể thực hiện các thao tác nằm ngoài phạm vi được cấp.

Chỉ kiểm tra role hoặc policy tồn tại là chưa đủ. Quyền thực tế còn có thể bị ảnh hưởng bởi resource policy, permission boundary, organization policy, session policy, key policy và điều kiện theo network hoặc tag.

### Xác minh danh tính thực thi

Trước khi kiểm tra quyền, xác nhận test đang dùng đúng account, project và role.

Ví dụ với AWS:

~~~bash
aws sts get-caller-identity
~~~

Trong pipeline, có thể so sánh account ID trả về với giá trị môi trường mong đợi. Không ghi credential vào log. Nếu account hoặc role không đúng, dừng test trước khi chạy các thao tác tiếp theo.

Với Kubernetes, xác minh context và namespace trước khi kiểm tra:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments -n application
~~~

Lệnh auth can-i giúp kiểm tra một hành động cụ thể theo danh tính hiện tại. Có thể kiểm tra thêm quyền bị từ chối:

~~~bash
kubectl auth can-i delete secrets -n production
~~~

Kết quả mong đợi có thể là no đối với danh tính không được phép xóa secret production.

### Kiểm tra quyền dương tính và âm tính

Ví dụ với workload ứng dụng:

~~~text
Test principal: application-runtime-role

Expected allow:
- Read secret/application/config
- Write logs/application
- Read objects from application-assets

Expected deny:
- Read secret/production/payments
- Change IAM policy
- Delete production database
- Modify network firewall rules
~~~

Negative test phải được thiết kế an toàn. Dùng một thao tác chỉ đọc hoặc một yêu cầu được kỳ vọng bị từ chối; không thử xóa tài nguyên thật để chứng minh quyền bị chặn.

### Kết hợp mô phỏng policy và kiểm thử thực tế

Các công cụ mô phỏng IAM có thể giúp kiểm tra policy trước khi triển khai. Tuy nhiên, mô phỏng có thể không bao quát mọi điều kiện thực tế như resource policy, service control policy, permission boundary, session context hoặc KMS key policy.

Vì vậy:

- Dùng policy simulation để phát hiện lỗi sớm.
- Dùng danh tính thực tế của workload trong môi trường kiểm thử để xác minh quyền.
- Kiểm tra cả allow và deny.
- Ghi lại action, resource scope và principal được kiểm tra.
- Không dùng quyền admin để chạy test thay cho danh tính ứng dụng.

### Kiểm tra quyền đọc secret mà không làm lộ secret

Một test secret nên xác minh workload có thể gọi secret manager bằng danh tính được cấp và nhận phản hồi thành công. Giá trị bí mật không được in ra stdout, log, artifact hoặc báo cáo test.

Có thể kiểm tra trong code test bằng SDK: gọi API lấy secret, xác nhận response có dữ liệu cần thiết, sau đó chỉ ghi kết quả PASS/FAIL. Không ghi response object hoặc payload bí mật vào log.

## 7. Kiểm tra khả năng sẵn sàng sau triển khai

Readiness là khả năng một thành phần thực hiện công việc cần thiết và nhận lưu lượng. Nó khác với trạng thái đã tạo hoặc đã khởi động.

Một quy trình readiness có thể kiểm tra nhiều tầng:

1. Resource đã được nền tảng cấp phát.
2. Agent hoặc service bên trong đã khởi động.
3. Port cần thiết đang listen.
4. Dependency như database, queue và secret manager có thể truy cập.
5. Health endpoint trả về trạng thái tốt.
6. Load balancer đánh dấu target healthy.
7. Ứng dụng hoàn thành startup và sẵn sàng nhận request.

### Phân biệt liveness và readiness

- **Liveness** cho biết tiến trình có còn sống hay cần được khởi động lại.
- **Readiness** cho biết instance có thể nhận request ở thời điểm hiện tại.

Một tiến trình có thể còn sống nhưng chưa kết nối được database. Liveness có thể thành công trong khi readiness thất bại. Nếu dùng chung một endpoint cho cả hai mục đích, hệ thống có thể restart liên tục khi dependency tạm thời chưa sẵn sàng.

Endpoint readiness nên kiểm tra những dependency thực sự cần để phục vụ request, với timeout hợp lý. Tránh đưa các dependency tùy chọn vào readiness nếu chúng không ảnh hưởng đến chức năng cốt lõi.

### Kiểm tra compute và load balancer

Với máy chủ hoặc nhóm máy chủ, kiểm tra:

- Instance ở trạng thái phù hợp.
- Bootstrap hoặc cloud-init đã hoàn tất.
- Service đã khởi động.
- Port ứng dụng đang listen.
- Health check của load balancer nhận target healthy.
- TLS certificate và listener hoạt động.

Một load balancer tồn tại nhưng không có target healthy không nên được xem là triển khai thành công.

### Kiểm tra Kubernetes

Với Kubernetes, có thể chờ rollout hoàn tất:

~~~bash
kubectl rollout status deployment/api \
  --namespace application \
  --timeout=120s
~~~

Sau đó kiểm tra Pod và Service:

~~~bash
kubectl get pods -n application
kubectl get endpointslices -n application
~~~

Cần xác minh số replica Ready, image digest đúng và endpoint có backend healthy. Pod ở trạng thái Running nhưng chưa Ready không nên nhận traffic.

Readiness probe trong manifest cần phản ánh khả năng phục vụ thực tế. Startup probe có thể dành cho ứng dụng cần thời gian khởi động dài; liveness probe cần tránh restart do dependency bên ngoài tạm thời bị gián đoạn.

### Kiểm tra database và dependency

Database ở trạng thái available vẫn có thể từ chối kết nối do security group, DNS, TLS, username hoặc quyền database.

Kiểm tra tối thiểu:

- Endpoint và port phân giải đúng.
- TLS được xác minh.
- Danh tính ứng dụng xác thực thành công.
- Có thể chạy một truy vấn read-only an toàn.
- Schema hoặc migration ở phiên bản mong đợi.
- Connection pool không vượt giới hạn.

Với queue hoặc object storage, kiểm tra thao tác nhỏ trong namespace hoặc resource dành cho test. Dùng dữ liệu có thể xóa và tránh thao tác destructive trên production.

## 8. Thiết kế smoke test sau triển khai

Smoke test là bộ kiểm tra ngắn xác minh các chức năng thiết yếu ngay sau deployment. Nó không thay thế toàn bộ integration test hoặc performance test, nhưng giúp phát hiện nhanh cấu hình sai.

Một smoke test cho API có thể kiểm tra:

- DNS phân giải endpoint.
- TLS certificate hợp lệ.
- Endpoint readiness trả về status mong đợi.
- API thực hiện được một request đọc an toàn.
- Request có xác thực được chấp nhận.
- Request không có quyền bị từ chối.
- Ứng dụng kết nối được dependency bắt buộc.

Ví dụ script chạy trên Linux runner:

~~~bash
#!/usr/bin/env bash
set -eo pipefail

if [ -z "$APP_URL" ]; then
  echo "FAIL: APP_URL is required"
  exit 1
fi

if [ -z "$EXPECTED_ACCOUNT_ID" ]; then
  echo "FAIL: EXPECTED_ACCOUNT_ID is required"
  exit 1
fi

actual_account_id="$(aws sts get-caller-identity --query Account --output text)"

if [ "$actual_account_id" != "$EXPECTED_ACCOUNT_ID" ]; then
  echo "FAIL: deployment identity is in an unexpected account"
  exit 1
fi

curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  "$APP_URL/readyz" >/dev/null

echo "PASS: account identity and application readiness"
~~~

Script trên là ví dụ tối thiểu. Trong pipeline thật, nên thêm kiểm tra role ARN, DNS, các endpoint phụ thuộc và negative permission test. Giá trị APP_URL và account ID phải đến từ cấu hình môi trường đã được bảo vệ. Không truyền token hoặc secret bằng tham số dòng lệnh có thể bị ghi vào process list hoặc log.

Smoke test cần chạy từ đúng network location. Nếu API chỉ có private endpoint, runner phải có route và quyền truy cập phù hợp.

## 9. Kiểm thử trong CI/CD

Một pipeline có thể chia thành các gate:

| Giai đoạn | Kiểm thử | Điều kiện đi tiếp |
|---|---|---|
| Pull request | Format, validate, lint, secret scan | Không có lỗi cấu hình hoặc bí mật |
| Plan | Review plan và policy | Không có thay đổi vi phạm hoặc ngoài dự kiến |
| Test module | Unit/test với mock provider khi phù hợp | Logic và giao diện module đạt |
| Deploy test | Tạo hạ tầng trong account/project thử nghiệm | Apply hoàn tất |
| Post-deploy | Network, permission, readiness và smoke test | Tất cả điều kiện bắt buộc đạt |
| Promotion | Triển khai artifact/config đã được xác minh sang môi trường tiếp theo | Có phê duyệt và bằng chứng test |
| Production verify | Health, target status, telemetry và synthetic check | Dịch vụ ổn định theo ngưỡng |

Pipeline cần dùng cùng commit và bộ biến đã được phê duyệt cho plan và apply. Nếu state, commit hoặc input thay đổi, cần tạo plan mới.

Không nên cho phép một test job dùng quyền production rộng chỉ để thuận tiện. Dùng role riêng theo môi trường và giới hạn test chỉ tác động đến resource hoặc dữ liệu được tạo cho mục đích kiểm thử.

## 10. Unit test, integration test và test sau triển khai

Các loại test bổ trợ cho nhau:

**Unit test hoặc module test** kiểm tra logic, biến, output và hành vi của module trong phạm vi nhỏ. Terraform có lệnh terraform test; các phiên bản hỗ trợ mock provider có thể chạy một số test mà không tạo tài nguyên cloud thật. Cần kiểm tra phiên bản Terraform và khả năng mock của provider trước khi chọn cách viết test.

**Integration test** triển khai nhiều thành phần trong môi trường cô lập và kiểm tra tương tác thật, ví dụ ứng dụng kết nối database qua private subnet hoặc workload lấy secret từ secret manager.

**Post-deployment test** xác minh môi trường đã triển khai đúng đích, đúng quyền, có network reachability và readiness. Các test này thường cần chạy từ một runner có vị trí mạng và danh tính tương đương workload.

**Acceptance test** kiểm tra các yêu cầu của người dùng hoặc vận hành, ví dụ endpoint trả dữ liệu hợp lệ hoặc ứng dụng có thể hoàn thành một luồng nghiệp vụ an toàn.

Không nên dùng unit test để tuyên bố đã xác minh network path thực tế. Mock provider có thể kiểm tra logic cấu hình nhưng không thể chứng minh firewall, DNS hoặc IAM trong cloud đang hoạt động như dự kiến.

## 11. Test fixture và môi trường kiểm thử

Integration test cần tài nguyên và dữ liệu đầu vào có thể tái lập. Một test fixture nên định nghĩa:

- Môi trường hoặc account/project test.
- CIDR, subnet và endpoint dành cho test.
- Danh tính và quyền tối thiểu.
- Dữ liệu giả lập, không chứa dữ liệu production.
- Tên resource có thể nhận diện theo lần chạy.
- Thời gian sống và cách cleanup.
- Điều kiện trước và sau test.

Môi trường ephemeral giúp mỗi lần test có phạm vi riêng và có thể hủy sau khi hoàn thành. Tuy nhiên, cleanup cần được thiết kế cẩn thận: chỉ xóa resource do test tạo và xác minh workspace/state đúng trước khi destroy.

Nếu dùng chung một môi trường integration lâu dài, cần quản lý test data, lịch chạy và khả năng test chạy đồng thời. Hai test không nên ghi vào cùng một resource hoặc dữ liệu dùng chung nếu kết quả có thể ảnh hưởng lẫn nhau.

## 12. Kiểm tra lỗi và tính ổn định của test

Một test tốt phải phân biệt lỗi cấu hình với lỗi tạm thời của nền tảng.

Các dịch vụ cloud có thể cần thời gian để cập nhật DNS, load balancer target, IAM propagation hoặc endpoint. Test nên có:

- Timeout tổng thể.
- Retry có giới hạn cho lỗi tạm thời.
- Khoảng chờ tăng dần nếu phù hợp.
- Thông báo rõ bước và endpoint thất bại.
- Không retry vô hạn với lỗi cấu hình hoặc quyền bị từ chối.
- Thu thập log và trạng thái resource khi thất bại.

Ví dụ, target load balancer có thể cần thời gian chuyển sang healthy sau khi instance khởi động. Một vòng chờ có giới hạn là hợp lý; nhưng nếu target liên tục unhealthy, cần dừng và điều tra health check path, security group, listener và ứng dụng.

Permission denied thường là lỗi cấu hình hoặc policy, không nên retry liên tục. DNS NXDOMAIN có thể là record chưa được tạo hoặc sai zone; cần báo đúng nguyên nhân thay vì chỉ báo timeout.

## 13. Kiểm thử các trường hợp bị từ chối

Kiểm thử bảo mật phải chứng minh cả quyền được cấp và quyền không được cấp.

Ví dụ:

~~~text
Test principal: application-runtime-role

Expected allow:
- Read secret/application/config
- Write logs/application
- Read objects from application-assets

Expected deny:
- Read secret/production/payments
- Change IAM policy
- Delete production database
- Modify network firewall rules
~~~

Có thể kiểm tra một phần quyền bằng policy simulator, kubectl auth can-i hoặc policy analyzer. Sau đó xác minh bằng danh tính thực tế trong môi trường test.

Khi chạy negative test, chỉ gọi các API an toàn và có thể xác nhận lỗi authorization. Tránh dùng thao tác xóa, sửa hoặc tạo tài nguyên production để thử quyền bị từ chối.

Test cần phân biệt lỗi authorization với lỗi network hoặc lỗi service. Một request timeout không chứng minh quyền đã bị từ chối; nó có thể chưa đến được endpoint. Nên thu thập status code hoặc error code đủ để phân loại nhưng không ghi secret.

## 14. Kiểm tra sau triển khai đối với các loại tài nguyên thường gặp

| Tài nguyên | Kiểm tra sau triển khai |
|---|---|
| VPC/VNet | CIDR, route, DNS, kết nối được phép và kết nối bị chặn |
| Security group/firewall | Rule đúng port, protocol, source và destination |
| Load balancer | Listener, TLS, target health và routing |
| VM/compute | Instance status, bootstrap, service port và health endpoint |
| Kubernetes cluster | Node Ready, rollout, Pod Ready, service endpoints và NetworkPolicy |
| Database | DNS, TCP, TLS, authentication, read-only query và schema |
| Object storage | Encryption, private access, quyền đọc/ghi và public access bị chặn |
| Secret manager | Workload identity đọc đúng secret, không đọc secret ngoài phạm vi |
| Queue/event bus | Producer/consumer được phép, message test được xử lý và cleanup |
| Monitoring | Metrics, logs, alerts và dashboard nhận dữ liệu |

Mỗi loại tài nguyên nên có test phù hợp với cách dịch vụ vận hành. Không cần ép mọi resource phải có HTTP health endpoint.

## 15. Thu thập bằng chứng và báo cáo kết quả

Một kết quả kiểm thử có ích cần chỉ ra test nào chạy, trên môi trường nào và bằng danh tính nào.

Báo cáo có thể gồm:

- Commit hoặc phiên bản module được kiểm tra.
- Environment, account/project và region.
- Backend/workspace hoặc deployment identifier.
- Principal hoặc role dùng trong test, không ghi credential.
- Nguồn mạng và endpoint đích.
- Test case, kết quả mong đợi và kết quả thực tế.
- Thời gian bắt đầu, kết thúc và timeout.
- Log hoặc trace liên quan đã được lọc dữ liệu nhạy cảm.
- Lý do fail và owner xử lý.

Ví dụ bảng kết quả:

| Test | Kết quả mong đợi | Kết quả | Trạng thái |
|---|---|---|---|
| DNS API endpoint | Resolve đến private endpoint | Đúng | PASS |
| HTTPS readiness | HTTP 200 và TLS hợp lệ | HTTP 200 | PASS |
| App đến database | TCP và query read-only thành công | Kết nối thành công | PASS |
| App role đọc secret được cấp | Authorization allow | Allow | PASS |
| App role đọc secret production khác | Authorization deny | Deny | PASS |
| Load balancer target | Có target healthy | 2 healthy | PASS |

Không đưa secret, token, private key, toàn bộ state hoặc dữ liệu người dùng vào báo cáo. Log cần đủ thông tin để điều tra nhưng phải tuân theo chính sách bảo vệ dữ liệu.

## 16. Các lỗi thường gặp khi kiểm thử sau triển khai

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra Terraform apply thành công | Resource có thể tồn tại nhưng service chưa sẵn sàng | Chạy network, permission và readiness test |
| Chạy network test từ laptop ngoài môi trường | Kết quả không phản ánh đường đi của workload | Dùng runner hoặc test agent đúng network boundary |
| Chỉ kiểm tra TCP port | Không phát hiện lỗi TLS, xác thực hoặc ứng dụng | Bổ sung HTTP, TLS và dependency test |
| Chỉ test quyền allow | Bỏ sót quyền quá rộng | Thêm negative authorization test |
| Dùng admin role để kiểm thử | Che giấu lỗi thiếu quyền của workload | Dùng đúng runtime identity |
| In secret ra log để xác minh | Làm lộ dữ liệu nhạy cảm | Chỉ ghi kết quả PASS/FAIL |
| Xem Pod Running là đủ | Pod có thể chưa Ready | Kiểm tra readiness probe và rollout |
| Dùng liveness thay readiness | Restart không cần thiết khi dependency tạm thời lỗi | Thiết kế probe theo đúng mục đích |
| Không có timeout hoặc retry giới hạn | Pipeline treo hoặc che giấu lỗi | Đặt timeout và retry có điều kiện |
| Mock test được xem là integration test | Không xác minh network và cloud permission thật | Chạy integration test trong môi trường cô lập |
| Test dùng dữ liệu production | Tăng nguy cơ lộ hoặc sửa dữ liệu thật | Dùng synthetic data và resource test |
| Cleanup xóa nhầm tài nguyên | Gây gián đoạn ngoài phạm vi test | Gắn ownership marker và xác minh state trước destroy |

## Danh sách kiểm tra trước khi cho phép promotion

- [ ] Format, validate, lint và secret scan đã đạt.
- [ ] Plan được review và policy check đã đạt.
- [ ] Test chạy đúng commit, biến, backend và môi trường.
- [ ] Network test chạy từ đúng vị trí nguồn.
- [ ] DNS, route, TCP và TLS được kiểm tra theo yêu cầu dịch vụ.
- [ ] Cả kết nối allow và deny đều được xác minh.
- [ ] Identity/account/role của test đã được xác nhận.
- [ ] Quyền cần thiết hoạt động và quyền ngoài phạm vi bị từ chối.
- [ ] Secret được kiểm tra mà không in giá trị ra log.
- [ ] Resource status, workload readiness và dependency health đều đạt.
- [ ] Smoke test xác minh endpoint hoặc luồng chức năng cơ bản.
- [ ] Test có timeout, retry giới hạn và thông báo lỗi rõ.
- [ ] Môi trường và test data được cô lập; cleanup có phạm vi an toàn.
- [ ] Bằng chứng test được lưu cùng commit, môi trường và lần triển khai.
- [ ] Chỉ promotion khi tất cả gate bắt buộc đạt và có phê duyệt tương ứng.

Kiểm thử IaC hoàn chỉnh cần chứng minh hệ thống hoạt động từ góc nhìn của workload thực tế. Network test xác minh đường đi, permission test xác minh danh tính và quyền, readiness test xác minh dịch vụ có thể nhận tải. Khi các kiểm tra này được tự động hóa, chạy trong đúng môi trường và lưu bằng chứng rõ ràng, nhóm có thể phát hiện lỗi cấu hình sớm hơn và promotion hạ tầng với độ tin cậy cao hơn.

