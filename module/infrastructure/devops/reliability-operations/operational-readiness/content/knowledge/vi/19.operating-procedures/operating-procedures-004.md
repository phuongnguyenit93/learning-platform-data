# Mô tả lệnh hoặc thao tác với tham số và điều kiện kiểm tra rõ ràng

Một quy trình vận hành chỉ hữu ích khi người thực hiện biết chính xác phải làm gì, trên đối tượng nào, với tham số nào và dựa vào đâu để xác nhận kết quả. Hướng dẫn kiểu “restart service”, “kiểm tra deployment” hoặc “rollback nếu lỗi” để lại quá nhiều quyết định ngầm. Người trực có thể thao tác nhầm cluster, nhầm namespace, dùng sai revision, bỏ qua điều kiện tiên quyết hoặc kết luận thành công chỉ vì lệnh trả về mà chưa kiểm tra trạng thái thực tế.

Một operating procedure tốt mô tả từng thao tác như một đơn vị có thể thực hiện và kiểm chứng: mục đích, phạm vi, quyền cần có, điều kiện trước, cú pháp, ý nghĩa từng tham số, kết quả mong đợi, điều kiện dừng và bước xác minh sau thao tác. Với hành động có rủi ro, quy trình cần nêu rõ phê duyệt, phương án khôi phục và giới hạn an toàn.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, quy trình thao tác là một phần của việc bàn giao dịch vụ cho production. Service Owner và đội vận hành cần bảo đảm các thao tác thường dùng như kiểm tra sức khỏe, thay đổi cấu hình, điều tiết tải hoặc quay lui có hướng dẫn đủ rõ để on-call thực hiện dưới áp lực. Operational Readiness Review (ORR) cần xem bằng chứng rằng lệnh đã được thử, tham số được định nghĩa, quyền được kiểm soát và điều kiện xác minh phản ánh trạng thái dịch vụ thực tế.

## 1. Mục đích và cấu trúc của một operating procedure

Operating procedure (SOP) hoặc runbook là hướng dẫn có kiểm soát cho một công việc vận hành. Một SOP không chỉ là danh sách lệnh. Nó mô tả mục tiêu, phạm vi, điều kiện, quyết định và bằng chứng để người khác có thể thực hiện cùng một thao tác một cách nhất quán.

### 1.1. Một thao tác cần trả lời những câu hỏi nào?

Trước khi viết lệnh, xác định:

- **Why:** thao tác giải quyết vấn đề hoặc đạt mục tiêu gì?
- **When:** điều kiện nào cho phép thực hiện và khi nào phải dừng?
- **Where:** thao tác chạy ở môi trường, cluster, namespace, region hoặc tài nguyên nào?
- **Who:** ai được phép thực hiện, ai phê duyệt và ai cần được thông báo?
- **What:** chính xác đối tượng và trạng thái nào sẽ bị đọc hoặc thay đổi?
- **How:** cú pháp, tham số, thứ tự và timeout là gì?
- **Expected result:** kết quả bình thường trông như thế nào?
- **Verification:** kiểm tra độc lập nào chứng minh mục tiêu đã đạt?
- **Recovery:** nếu thất bại giữa chừng thì xử lý và quay lui ra sao?

Nếu một câu hỏi quan trọng không có câu trả lời, người thực hiện phải tự suy đoán. Đây là dấu hiệu SOP chưa đủ rõ.

### 1.2. Cấu trúc đề xuất cho một thao tác

| Phần | Nội dung |
|---|---|
| Tên và ID | Tên ngắn, ID duy nhất để tham chiếu trong ticket/incident |
| Mục đích | Kết quả vận hành cần đạt |
| Phạm vi | Service, environment, region, cluster, namespace và resource |
| Điều kiện áp dụng | Triệu chứng hoặc yêu cầu kích hoạt thao tác |
| Rủi ro | Tác động có thể xảy ra, dependency và blast radius |
| Vai trò/quyền | Người thực hiện, approver, quyền tối thiểu |
| Preconditions | Các kiểm tra phải đạt trước khi chạy |
| Lệnh/thao tác | Cú pháp đầy đủ, tham số và giá trị được phép |
| Expected result | Output hoặc trạng thái dự kiến |
| Postconditions | Trạng thái phải đúng sau khi thực hiện |
| Verification | Lệnh hoặc phép kiểm tra xác nhận kết quả |
| Stop conditions | Điều kiện phải dừng và chuyển cấp |
| Recovery/rollback | Cách khôi phục, điều kiện và giới hạn |
| Evidence | Log, output đã làm sạch, change ID và timestamp cần lưu |

Không phải thao tác nào cũng cần mọi phần ở cùng độ dài. Một lệnh đọc trạng thái có thể ngắn; một thao tác thay đổi traffic hoặc dữ liệu cần đầy đủ precondition, approval, verification và recovery.

### 1.3. Phân biệt lệnh, thao tác và quy trình

- **Lệnh (command):** một câu lệnh cụ thể, có cú pháp và tham số, ví dụ truy vấn trạng thái deployment.
- **Thao tác (operation):** một hành động có mục tiêu và điều kiện, có thể gồm nhiều lệnh, ví dụ quay lui một deployment.
- **Quy trình (procedure):** chuỗi thao tác có thứ tự và điểm quyết định, ví dụ điều tra rollout lỗi rồi quyết định pause hoặc rollback.

Một runbook nên chia quy trình thành các thao tác nhỏ có đầu vào/đầu ra rõ. Tránh gộp nhiều lệnh thay đổi vào một dòng shell khiến người thực hiện không biết lệnh nào đã chạy khi có lỗi.

## 2. Mô tả cú pháp và tham số chính xác

Người thực hiện cần biết lệnh sẽ tác động tới đối tượng nào và mỗi tham số làm thay đổi hành vi ra sao. Chỉ đưa một câu lệnh mẫu mà không giải thích placeholder hoặc giá trị mặc định là chưa đủ.

### 2.1. Phân biệt command, argument và option

Một lệnh thường có dạng:

~~~text
command [global-options] subcommand [arguments] [flags]
~~~

Ví dụ:

~~~bash
kubectl rollout status deployment/checkout --namespace=production --timeout=120s
~~~

| Thành phần | Giá trị | Ý nghĩa |
|---|---|---|
| Executable | kubectl | CLI dùng để gửi yêu cầu đến Kubernetes API |
| Subcommand | rollout status | Theo dõi trạng thái rollout |
| Resource argument | deployment/checkout | Loại tài nguyên và tên deployment |
| Namespace flag | --namespace=production | Giới hạn đối tượng trong namespace production |
| Timeout flag | --timeout=120s | Dừng chờ sau tối đa 120 giây |

Không nên bỏ namespace với lý do “đã có namespace mặc định”. Context hiện tại có thể thay đổi giữa các terminal hoặc người dùng. Với thao tác production, ghi rõ cluster/context và namespace cần xác minh.

### 2.2. Phân loại tham số

Mỗi tham số nên được mô tả theo loại:

- **Required:** bắt buộc phải cung cấp.
- **Optional:** có thể bỏ qua; phải nêu giá trị mặc định và ảnh hưởng.
- **Enumerated:** chỉ nhận một tập giá trị, ví dụ environment là staging hoặc production.
- **Numeric/range:** số nguyên, số thực hoặc giới hạn hợp lệ; ghi rõ đơn vị.
- **Duration:** thời gian có đơn vị như ms, s, m hoặc h.
- **Identifier:** tên resource, revision, account, region hoặc release ID.
- **Boolean flag:** bật/tắt một hành vi; giải thích mặc định.
- **Sensitive input:** secret hoặc credential; không ghi giá trị thật vào runbook hoặc command history.

### 2.3. Bảng tham số bắt buộc

Một bảng tham số tốt có thể dùng cấu trúc sau:

| Tên | Bắt buộc | Kiểu/đơn vị | Giá trị hợp lệ hoặc ví dụ | Mặc định | Ý nghĩa |
|---|---|---|---|---|---|
| environment | Có | enum | staging, production | Không có | Môi trường mục tiêu |
| namespace | Có | identifier | production | Không có | Namespace chứa resource |
| resource_name | Có | identifier | checkout | Không có | Tên resource cụ thể |
| timeout | Có với thao tác chờ | duration | 120s | Không có | Thời gian tối đa chờ kết quả |
| revision | Có với rollback chỉ định | integer | 12 | Không có | Revision cần khôi phục |
| dry_run | Tùy lệnh | boolean | true/false | Theo CLI | Chạy kiểm tra mô phỏng nếu lệnh hỗ trợ |

Không dùng từ “mặc định” nếu giá trị thực tế phụ thuộc file cấu hình, context hoặc phiên bản CLI. Trong trường hợp đó, ghi cách kiểm tra giá trị hiện tại.

### 2.4. Placeholder phải có quy ước

Trong runbook, dùng placeholder dễ nhận biết và giải thích trước khi chạy:

~~~text
<CLUSTER_CONTEXT>     context đích đã được phê duyệt
<NAMESPACE>           namespace chứa service
<DEPLOYMENT>          tên deployment
<REVISION>            revision đã xác minh là bản cần khôi phục
<CHANGE_ID>           mã change/incident liên quan
~~~

Không dùng giá trị mẫu như production, latest hoặc 0 một cách mơ hồ. Nếu lệnh có thể chạy với placeholder chưa thay thế, người thực hiện có thể vô tình tác động sai tài nguyên. Runbook nên yêu cầu xác nhận tất cả placeholder trước khi thực hiện.

### 2.5. Đơn vị và phạm vi giá trị

Ghi rõ đơn vị cho timeout, dung lượng, tỷ lệ và số lượng:

- 120s khác 120m.
- 512Mi khác 512M tùy hệ đo.
- 0.8 có thể là tỷ lệ 80% hoặc giá trị số thực tùy trường.
- --replicas=3 là số replica mong muốn, không đảm bảo có đủ replica khả dụng.

Nếu một giá trị là phần trăm, ghi rõ có nhập 80, 80% hay 0.8. Không để người thực hiện tự chuyển đổi.

## 3. Preconditions: kiểm tra trước khi chạy

Precondition là điều kiện phải đúng trước khi thao tác bắt đầu. Nó giúp tránh chạy đúng lệnh nhưng sai môi trường, sai tài nguyên hoặc sai thời điểm.

### 3.1. Xác nhận danh tính và môi trường

Trước thao tác production, cần xác minh:

- Danh tính hiện tại và vai trò được cấp.
- Cluster/account/subscription/region đang kết nối.
- Namespace hoặc resource scope.
- Environment được ghi trong change/incident.
- Thời điểm và cửa sổ thay đổi được phép.
- Không có change freeze hoặc incident khác xung đột.

Với Kubernetes, có thể dùng:

~~~bash
kubectl config current-context
kubectl get namespace production
~~~

Kết quả cần khớp cluster và namespace đã ghi trong change. Nếu context không đúng hoặc không thể xác minh, dừng; không thử lệnh thay đổi để “xem có chạy được không”.

### 3.2. Xác minh quyền tối thiểu

Kiểm tra quyền cần thiết trước khi thao tác. Ví dụ:

~~~bash
kubectl auth can-i get deployments --namespace=production
kubectl auth can-i patch deployments --resource-name=checkout --namespace=production
~~~

Lệnh thứ nhất kiểm tra quyền đọc deployment trong namespace. Lệnh thứ hai kiểm tra quyền patch deployment có tên checkout. Kết quả yes chỉ chứng minh quyền theo authorization hiện tại; nó không thay thế phê duyệt change hoặc xác nhận thao tác phù hợp.

Không yêu cầu quyền cluster-admin nếu thao tác chỉ cần quyền trên một resource trong namespace. Nếu quyền không đủ, chuyển yêu cầu đến owner/IAM theo quy trình; không tìm cách vượt qua kiểm soát.

### 3.3. Kiểm tra trạng thái hiện tại

Trước khi thay đổi, ghi nhận trạng thái baseline:

~~~bash
kubectl get deployment checkout --namespace=production --output=wide
kubectl get pods --namespace=production --selector=app=checkout --output=wide
~~~

Kiểm tra desired replicas, available replicas, image/version, pod readiness, restart count và node placement. Selector app=checkout chỉ đúng nếu resource thực tế có label đó; runbook cần xác minh label selector với cấu hình service trước khi dùng.

### 3.4. Kiểm tra dependency và phạm vi ảnh hưởng

Một thao tác trên deployment có thể ảnh hưởng database, queue, cache, gateway hoặc các service phụ thuộc. Trước khi thực hiện:

- Xác định dependency cần thiết cho chức năng chính.
- Kiểm tra trạng thái dependency và quota.
- Xác nhận capacity còn lại khi một số instance bị restart hoặc drain.
- Xem xét traffic hiện tại, lịch batch và sự kiện kinh doanh.
- Xác định tenant/region/endpoint có thể bị ảnh hưởng.
- Kiểm tra có thay đổi khác đang diễn ra trên cùng resource không.

Không tiến hành rollout hoặc restart khi capacity còn lại không đủ phục vụ tải hiện tại, trừ khi đây là hành động giảm thiểu sự cố đã được Incident Commander quyết định.

### 3.5. Kiểm tra change và approval

Thao tác thay đổi production cần liên kết với change hoặc incident record. Runbook cần chỉ rõ:

- Loại thao tác cần phê duyệt.
- Vai trò có quyền phê duyệt.
- Mã change/incident phải ghi lại.
- Điều kiện bắt buộc thông báo cho các đội phụ thuộc.
- Cửa sổ thực hiện và thời hạn kết thúc.
- Trường hợp khẩn cấp được phép dùng quy trình break-glass.

Không suy ra phê duyệt từ việc có quyền chạy lệnh. Authorization kỹ thuật và authorization vận hành là hai kiểm soát khác nhau.

## 4. Expected result và điều kiện xác minh

Một lệnh có thể trả exit code 0 nhưng chưa chứng minh mục tiêu nghiệp vụ đã đạt. Ví dụ, lệnh scale có thể cập nhật desired replicas thành công nhưng pod mới không khởi động được. Vì vậy, SOP cần tách kết quả của lệnh khỏi kết quả của thao tác.

### 4.1. Phân biệt command result và operation outcome

- **Command result:** CLI/API có chấp nhận yêu cầu không? Lệnh trả exit code nào? Có lỗi cú pháp, quyền hoặc timeout không?
- **Operation outcome:** trạng thái hệ thống sau thao tác có đáp ứng mục tiêu không? Người dùng có thể sử dụng dịch vụ không? SLI/SLO có phục hồi không?

Ví dụ, kubectl rollout status hoàn tất cho biết rollout đã đạt trạng thái mà Kubernetes coi là hoàn tất. Nó không chứng minh payment flow, dữ liệu hoặc trải nghiệm người dùng đúng. Cần thêm smoke test và business SLI.

### 4.2. Ghi rõ output mong đợi

Không chỉ ghi “lệnh chạy thành công”. Mô tả:

- Dòng hoặc trường quan trọng cần xuất hiện.
- Giá trị expected và khoảng cho phép.
- Trạng thái nào là bình thường, trạng thái nào cần dừng.
- Timeout hoặc exit code nào có thể xảy ra.
- Những output nào cần che dữ liệu nhạy cảm trước khi lưu.

Ví dụ, sau rollout, cần thấy deployment đã quan sát generation mới và số replica khả dụng đạt mục tiêu. Nếu availableReplicas thấp hơn spec.replicas, không đánh dấu hoàn tất dù lệnh deploy không trả lỗi.

### 4.3. Kiểm tra độc lập sau thao tác

Ưu tiên một phép kiểm tra không chỉ lặp lại đúng nguồn đã thực hiện thay đổi:

- Thay đổi deployment: kiểm tra pod readiness, service endpoint và synthetic request.
- Thay đổi route: kiểm tra request từ một điểm ngoài hệ thống.
- Thay đổi queue consumer: kiểm tra completion rate, oldest age và DLQ.
- Thay đổi database: kiểm tra kết nối, query nghiệp vụ và consistency.
- Thay đổi alert: tạo canary event và xác nhận đúng on-call nhận.

Kiểm tra độc lập giúp phát hiện trường hợp control plane báo thành công nhưng data plane hoặc nghiệp vụ vẫn lỗi.

### 4.4. Đặt điều kiện PASS/FAIL

Một thao tác nên có tiêu chí chấp nhận cụ thể:

| Kiểm tra | PASS khi | FAIL khi |
|---|---|---|
| Command | Exit code và response theo tài liệu | Lỗi cú pháp, quyền, timeout hoặc response không xác định |
| Resource state | Resource đạt trạng thái mục tiêu | Resource không tiến triển hoặc có trạng thái lỗi |
| Health | Readiness và synthetic check đạt | Probe thất bại hoặc luồng quan trọng không hoàn tất |
| Capacity | Headroom nằm trong ngưỡng đã duyệt | CPU, memory, connection hoặc queue gần giới hạn nguy hiểm |
| User impact | SLI không suy giảm vượt guardrail | Error/latency/business SLI vượt stop condition |
| Evidence | Có output, timestamp, actor và change ID | Không thể truy vết thao tác hoặc kết quả |

Nếu kết quả ở trạng thái chưa xác định, coi là chưa đạt cho đến khi có bằng chứng. Không diễn giải “không thấy lỗi” thành PASS khi telemetry hoặc phép kiểm tra không hoạt động.

## 5. Exit code, lỗi và timeout

Exit code là một tín hiệu quan trọng của CLI, nhưng cách diễn giải phụ thuộc công cụ. Runbook nên nêu các lỗi thường gặp và hành động tương ứng.

### 5.1. Mẫu phân loại lỗi

| Nhóm | Ví dụ | Hành động |
|---|---|---|
| Syntax/argument | Sai tên flag, thiếu tham số | Dừng, sửa runbook hoặc tham số; không thử biến thể ngẫu nhiên trên production |
| Authentication | Token hết hạn, credential sai | Kiểm tra danh tính và quy trình cấp credential |
| Authorization | Không có quyền trên resource | Dừng và chuyển owner/IAM; không mở rộng quyền tùy tiện |
| Not found | Sai namespace hoặc tên resource | Xác minh context, scope và resource ID |
| Conflict | Resource thay đổi đồng thời hoặc resource version cũ | Đọc trạng thái mới, đánh giá thay đổi song song trước khi retry |
| Rate limit/quota | API hoặc dependency từ chối vì vượt giới hạn | Backoff, giảm tốc hoặc yêu cầu điều chỉnh quota |
| Timeout | Không có kết quả trong thời hạn | Xác minh trạng thái thực tế trước khi chạy lại |
| Partial failure | Một số instance hoặc bước thành công, phần còn lại lỗi | Ghi nhận phạm vi, dừng mở rộng và dùng runbook phục hồi |
| Unknown | Lỗi không được phân loại | Bảo toàn output, dừng thao tác rủi ro và chuyển cấp |

### 5.2. Timeout không có nghĩa thao tác đã thất bại

CLI có thể hết thời gian chờ trong khi API server đã nhận yêu cầu và tiếp tục xử lý. Nếu chạy lại ngay, người thực hiện có thể tạo thao tác lặp hoặc xung đột.

Khi timeout:

1. Không chạy lại lệnh thay đổi ngay lập tức.
2. Đọc trạng thái resource bằng lệnh read-only.
3. Kiểm tra audit/event hoặc operation ID nếu công cụ cung cấp.
4. Xác định thao tác chưa bắt đầu, đang chạy hay đã hoàn tất.
5. Chỉ retry khi biết retry an toàn và điều kiện hiện tại cho phép.

### 5.3. Retry có giới hạn

Runbook phải ghi số lần retry tối đa, khoảng chờ và điều kiện dừng. Với API tạm thời bị rate limit, tôn trọng Retry-After nếu có; dùng backoff và jitter khi thích hợp.

Không retry vô hạn các thao tác thay đổi production. Một retry có thể tạo thêm tải, lặp side effect hoặc che dấu một lỗi cần điều tra.

## 6. An toàn khi thực hiện lệnh

Lệnh vận hành có thể thay đổi production rất nhanh. Runbook cần làm rõ blast radius và các cơ chế bảo vệ trước khi cung cấp cú pháp.

### 6.1. Ưu tiên read-only trước write

Quy trình nên tách lệnh đọc trạng thái khỏi lệnh thay đổi:

- Read-only: get, describe, list, status, query.
- Mutating: apply, patch, delete, scale, restart, rollback.

Người thực hiện cần chạy bước đọc và xác minh đối tượng trước. Lệnh thay đổi nên xuất hiện sau precondition và approval, không đặt trước như một thao tác thử.

### 6.2. Dry-run và giới hạn của nó

Nếu công cụ hỗ trợ dry-run, dùng để kiểm tra cấu hình hoặc mô phỏng yêu cầu trước khi áp dụng. Ví dụ:

~~~bash
kubectl apply --filename=deployment.yaml --namespace=production --dry-run=server
~~~

Server-side dry-run yêu cầu API server kiểm tra request theo khả năng của nó mà không lưu thay đổi như một lần apply thông thường. Tuy nhiên, dry-run không chứng minh rollout sẽ thành công, pod có đủ capacity hay ứng dụng đáp ứng SLO. Cần kiểm tra kết quả và tiếp tục xác minh sau khi áp dụng thật.

Không phải mọi lệnh đều có dry-run an toàn hoặc có semantics giống nhau. Ghi rõ công cụ và phiên bản hỗ trợ; không tự thêm flag không được tài liệu công cụ xác nhận.

### 6.3. Tránh đưa secret vào command line

Không ghi password, token, private key hoặc credential thật trong:

- Ví dụ command của runbook.
- Shell history hoặc script lưu lâu dài.
- Ticket, chat, screenshot hoặc output đính kèm.
- Tham số có thể hiển thị trong process list.

Ưu tiên identity/workload identity, secret manager, file descriptor hoặc cơ chế prompt an toàn theo nền tảng. Nếu cần biến môi trường tạm, hướng dẫn cách cấp và xóa theo chuẩn bảo mật; không in giá trị ra log.

### 6.4. Giới hạn blast radius

Trước thao tác, xác định phạm vi tối đa:

- Một resource hay toàn namespace?
- Một tenant hay tất cả tenant?
- Một region hay toàn hệ thống?
- Một partition hay toàn queue?
- Một instance hay toàn deployment?

Ưu tiên canary hoặc thao tác theo batch khi có thể. Không dùng wildcard hoặc selector rộng nếu mục tiêu chỉ là một resource cụ thể. Runbook phải nêu rõ selector được kiểm tra như thế nào.

### 6.5. Phân tách người thực hiện và người phê duyệt

Với thao tác rủi ro cao, người thực hiện và approver có thể là hai vai trò khác nhau. Cần lưu actor, approver, timestamp, change ID và kết quả. Không chia sẻ tài khoản chung vì sẽ mất khả năng truy vết.

## 7. Idempotency và khả năng chạy lại

Một thao tác idempotent khi thực hiện lặp lại với cùng điều kiện không làm thay đổi kết quả cuối ngoài lần đầu. Tính chất này rất quan trọng khi command timeout, người trực không chắc đã chạy hay chưa hoặc automation retry.

### 7.1. Phân loại thao tác

| Loại | Ví dụ | Lưu ý |
|---|---|---|
| Read-only | get deployment, describe pod | Có thể chạy lại, nhưng output có thể khác do trạng thái thay đổi |
| Desired-state apply | Apply manifest đã quản lý | Có thể idempotent theo desired state, nhưng admission webhook/controller vẫn có thể tạo tác động phụ |
| Imperative mutation | Scale, patch, restart | Cần hiểu trạng thái hiện tại và tác động khi lặp |
| One-time action | Xóa dữ liệu, gửi payment, chạy migration | Không retry nếu chưa xác minh trạng thái và idempotency key |
| Compensating action | Rollback, restore hoặc replay | Có thể không đảo ngược side effect; cần điều kiện riêng |

### 7.2. Ghi rõ repeat safety

Mỗi thao tác nên có trường:

- Repeat-safe: Yes nếu chạy lại được theo điều kiện đã nêu.
- Repeat-safe: No nếu có thể tạo side effect lặp.
- Repeat-safe: Conditional nếu chỉ an toàn sau khi kiểm tra trạng thái.

Nếu không idempotent, cần có operation ID, idempotency key, lock hoặc bước kiểm tra trạng thái trước khi retry.

### 7.3. Không đồng nhất desired state với trạng thái thực

Lệnh apply có thể đặt desired state nhưng controller cần thời gian để hội tụ. Một lệnh scale có thể cập nhật replica mong muốn nhưng pod không thể schedule. SOP cần kiểm tra cả desired state lẫn actual/available state.

## 8. Recovery và rollback trong quy trình thao tác

Rollback phải được chuẩn bị trước khi thay đổi. Không phải mọi thao tác đều có thể đảo ngược bằng một lệnh undo.

### 8.1. Ghi rõ điểm quay lui

Trước thay đổi, lưu:

- Revision hoặc artifact đang chạy.
- Configuration version và feature flag state.
- Database schema/migration state.
- Các dependency hoặc message contract liên quan.
- Số replica, traffic share và health baseline.
- Change ID và thời điểm bắt đầu.

Với thao tác xóa hoặc thay đổi dữ liệu, cần xác định backup/restore point và kiểm tra khả năng phục hồi trước khi bắt đầu.

### 8.2. Điều kiện rollback

Ví dụ:

- Rollout không đạt readiness trong timeout.
- Error rate hoặc latency vượt guardrail.
- Business synthetic test thất bại.
- Capacity xuống dưới headroom tối thiểu.
- Có lỗi dữ liệu hoặc không tương thích schema.

Không rollback chỉ vì một metric nhiễu nếu chưa xác nhận. Ngược lại, không chờ đủ mọi dashboard nếu có bằng chứng đáng tin rằng người dùng đang bị ảnh hưởng nghiêm trọng.

### 8.3. Rollback không phải lúc nào cũng là đảo ngược hoàn toàn

Quay lại application image cũ không tự hoàn tác:

- Database migration đã commit.
- Message mới đã được phát vào queue.
- Email, payment hoặc side effect đã gửi ra ngoài.
- Dữ liệu đã được ghi theo schema mới.
- Cache hoặc session đã thay đổi.

Với thay đổi stateful, có thể cần roll-forward, compensating transaction hoặc restore theo quy trình riêng. Runbook phải nêu rõ giới hạn rollback và điều kiện không được thực hiện.

## 9. Ví dụ SOP: kiểm tra rollout và quay lui deployment

Ví dụ sau minh họa cách viết một thao tác đầy đủ cho Kubernetes. Tên cluster, namespace, deployment, revision và timeout là giá trị mẫu; phải thay bằng giá trị đã xác minh trong change record. Không chạy lệnh thay đổi nếu context, revision hoặc approval chưa khớp.

### 9.1. Thông tin thao tác

| Trường | Giá trị mẫu |
|---|---|
| ID | SOP-REL-ROLLBACK-001 |
| Mục đích | Khôi phục deployment checkout về revision đã xác minh khi rollout mới gây suy giảm |
| Phạm vi | Cluster production đã được phê duyệt, namespace production, deployment checkout |
| Người thực hiện | Production on-call hoặc release operator được cấp quyền |
| Approver | Incident Commander hoặc change approver theo severity |
| Rủi ro | Pod restart, giảm capacity tạm thời, không tương thích dữ liệu hoặc message |
| Timeout rollout | 120 giây cho ví dụ này |
| Repeat-safe | Conditional; phải kiểm tra revision và trạng thái trước khi chạy lại |

### 9.2. Điều kiện kích hoạt

Chỉ cân nhắc rollback khi:

- Canary hoặc rollout mới vi phạm stop condition đã thống nhất.
- SLI hoặc synthetic test cho thấy user impact có liên quan đến release.
- Revision đích đã được xác minh là phiên bản ổn định trước đó.
- Revision cũ còn tương thích với schema, message và dependency hiện tại.
- Có đủ capacity để revision cũ nhận traffic.
- Incident/change record ghi rõ người phê duyệt.

Nếu có migration phá vỡ tương thích hoặc side effect không thể đảo ngược, dừng quy trình này và chuyển sang recovery/roll-forward plan đã được thiết kế cho thay đổi đó.

### 9.3. Bước 1 — Xác nhận context và namespace

~~~bash
kubectl config current-context
kubectl get namespace production
~~~

**Tham số và điều kiện:**

| Thành phần | Điều kiện |
|---|---|
| Current context | Phải khớp cluster production ghi trong change/incident |
| Namespace | Phải tồn tại và đúng namespace của checkout |

**PASS:** context và namespace khớp tài liệu change.  
**FAIL:** context không rõ, sai cluster hoặc namespace không tồn tại; dừng và liên hệ platform on-call.

### 9.4. Bước 2 — Kiểm tra quyền và trạng thái deployment

~~~bash
kubectl auth can-i get deployments --namespace=production
kubectl auth can-i patch deployments --resource-name=checkout --namespace=production
kubectl get deployment checkout --namespace=production --output=wide
~~~

**PASS:** quyền đọc và patch đúng phạm vi; deployment tồn tại; image/version hiện tại khớp release đang điều tra.  
**FAIL:** quyền không đủ, resource không tồn tại hoặc trạng thái không khớp; không tiếp tục bằng một resource name khác do suy đoán.

### 9.5. Bước 3 — Ghi nhận revision và rollout history

~~~bash
kubectl rollout history deployment/checkout --namespace=production
~~~

Xác định revision hiện tại và revision trước đó đã được xác nhận ổn định. Nếu cần xem chi tiết một revision:

~~~bash
kubectl rollout history deployment/checkout --namespace=production --revision=12
~~~

Trong ví dụ, 12 là revision mẫu. Người thực hiện phải thay bằng revision đã được release record hoặc người có thẩm quyền xác nhận. Không mặc định revision liền trước luôn là bản tốt: một rollout trung gian có thể đã chứa lỗi.

**PASS:** revision đích tồn tại, artifact/config tương ứng được xác định và tương thích với trạng thái dữ liệu hiện tại.  
**FAIL:** không xác định được revision ổn định hoặc lịch sử không đủ; dừng và chuyển Recovery Lead.

### 9.6. Bước 4 — Phê duyệt và thực hiện rollback

Sau khi approver xác nhận, ghi change/incident ID, actor, revision đích và thời điểm. Ví dụ lệnh:

~~~bash
kubectl rollout undo deployment/checkout --namespace=production --to-revision=12
~~~

**Ý nghĩa tham số:**

| Tham số | Ý nghĩa |
|---|---|
| deployment/checkout | Deployment cần quay lui |
| --namespace=production | Giới hạn trong namespace production |
| --to-revision=12 | Revision đích đã được xác minh |

Lệnh trên thay đổi Pod template của deployment về revision được chỉ định. Nó không tự hoàn tác database migration, event đã phát hoặc side effect bên ngoài.

**Expected command result:** API chấp nhận yêu cầu rollback.  
**Không được kết luận hoàn tất tại bước này:** cần theo dõi rollout và kiểm tra dịch vụ sau khi controller hội tụ.

### 9.7. Bước 5 — Theo dõi rollout

~~~bash
kubectl rollout status deployment/checkout --namespace=production --timeout=120s
~~~

**PASS:** rollout hoàn tất trong timeout và deployment đạt số replica khả dụng theo desired state.  
**FAIL:** timeout, rollout stalled, pod không ready hoặc image pull/crash lỗi. Dừng các thao tác tiếp theo và chuyển incident theo runbook.

Timeout chỉ nói rằng lệnh không nhận được kết quả hoàn tất trong thời gian chờ. Trước khi chạy lại rollback, đọc trạng thái deployment và revision hiện tại để xác định yêu cầu trước đã được thực hiện đến đâu.

### 9.8. Bước 6 — Xác minh pod và user journey

~~~bash
kubectl get deployment checkout --namespace=production --output=wide
kubectl get pods --namespace=production --selector=app=checkout --output=wide
~~~

Sau đó chạy synthetic checkout hoặc smoke test đã được phê duyệt. Kiểm tra error rate, latency, payment authorization và các dependency quan trọng theo dashboard/SLI.

**PASS khi tất cả điều kiện sau đạt:**

- Deployment available replicas đạt desired replicas.
- Pod mới không ở trạng thái CrashLoopBackOff, ImagePullBackOff hoặc NotReady kéo dài.
- Synthetic checkout hoàn tất theo expected result.
- Error rate và latency trở về trong guardrail.
- Không xuất hiện lỗi dữ liệu hoặc side effect mới.

Nếu chỉ deployment healthy nhưng synthetic/business SLI vẫn lỗi, rollback chưa giải quyết được incident. Giữ incident mở và điều tra dependency, data hoặc thay đổi khác.

### 9.9. Bước 7 — Lưu bằng chứng và kết thúc thao tác

Ghi lại:

- Cluster context, namespace, deployment và revision đích.
- Actor, approver, change/incident ID.
- Timestamp, command result và output đã làm sạch.
- Rollout status và số replica khả dụng.
- Synthetic test và SLI trước/sau thao tác.
- Vấn đề còn lại, action owner và thời hạn.

Chỉ đánh dấu SOP hoàn tất khi postconditions đạt và Incident Commander/Service Owner xác nhận theo quy trình. Không xóa revision hoặc artifact cũ trước khi hết rollback window.

## 10. Mẫu mô tả lệnh có thể tái sử dụng

Có thể dùng mẫu dưới đây để viết các thao tác khác. Thay toàn bộ giá trị trong dấu ngoặc nhọn và xóa hướng dẫn không áp dụng sau khi điền.

~~~~markdown
### [ID] Tên thao tác

**Mục đích:** [Kết quả cần đạt]
**Phạm vi:** [Service / environment / region / resource]
**Điều kiện kích hoạt:** [Triệu chứng hoặc yêu cầu]
**Người thực hiện:** [Role/team]
**Approver:** [Role hoặc điều kiện không cần phê duyệt]
**Rủi ro:** [Blast radius và side effect]
**Repeat-safe:** [Yes / No / Conditional]

#### Preconditions
- [ ] [Context/account/region đúng]
- [ ] [Resource và trạng thái hiện tại đã xác minh]
- [ ] [Quyền và approval hợp lệ]
- [ ] [Dependency/capacity đủ]
- [ ] [Rollback/recovery point đã sẵn sàng]

#### Command
~~~bash
[Lệnh đầy đủ với tham số]
~~~

| Tham số | Bắt buộc | Kiểu/đơn vị | Giá trị | Ý nghĩa |
|---|---|---|---|---|
| [name] | [Yes/No] | [type] | [value] | [meaning] |

**Expected result:** [Output/exit code/trạng thái]

#### Verification
1. [Lệnh read-only hoặc phép kiểm tra độc lập]
2. [Điều kiện PASS]
3. [Điều kiện FAIL và hành động]

#### Stop / Recovery
- Dừng khi: [condition]
- Không retry khi: [condition]
- Khôi phục bằng: [procedure/reference]
- Escalate đến: [owner/on-call]

#### Evidence
[Change ID, actor, timestamp, output đã làm sạch, dashboard/test result]
~~~~

Mẫu chỉ là cấu trúc biên soạn. Mỗi lệnh thực tế cần được kiểm tra theo CLI/API version và quyền đang dùng; không sao chép nguyên mẫu với placeholder chưa thay.

## 11. Quản lý thay đổi và phiên bản runbook

Quy trình thao tác cũng là tài liệu vận hành cần được quản lý như một phần của service ownership.

### 11.1. Metadata và ownership của SOP

Mỗi SOP nên có:

- ID và tên ổn định.
- Service owner và technical owner.
- Người phê duyệt nội dung.
- Phiên bản tài liệu và ngày cập nhật.
- Phiên bản CLI/API hoặc nền tảng áp dụng.
- Environment và phạm vi áp dụng.
- Link change, incident hoặc tài liệu liên quan.
- Ngày review tiếp theo.

Không dùng tài liệu không rõ owner hoặc không biết đã áp dụng cho phiên bản công cụ nào để thực hiện thao tác production rủi ro cao.

### 11.2. Khi nào phải cập nhật runbook

Cập nhật khi:

- CLI/API thay đổi cú pháp hoặc semantics.
- Resource name, label, namespace hoặc topology thay đổi.
- IAM role hoặc approval flow thay đổi.
- SLO, threshold hoặc capacity thay đổi.
- Một incident cho thấy bước kiểm tra hoặc recovery còn thiếu.
- Game day phát hiện thao tác không thể thực hiện như tài liệu.
- Service chuyển owner hoặc đội on-call.

Mỗi lần thay đổi cần review và ghi lịch sử. Không sửa tài liệu production ngay trong incident mà không lưu thay đổi; nếu cần workaround khẩn cấp, ghi nhận tạm thời và cập nhật chính thức sau.

### 11.3. Kiểm thử tài liệu

Thực hiện review theo mức rủi ro:

- Lệnh read-only: xác minh cú pháp và output trên môi trường phù hợp.
- Lệnh thay đổi cấu hình: dry-run nếu có, thử trên staging và kiểm tra rollback.
- Lệnh destructive: kiểm tra quyền, backup, scope và approval; dùng môi trường thử riêng.
- Quy trình incident: tabletop/game day với người trực và các đội phụ thuộc.

Một runbook chưa từng được thử có thể chứa tham số sai, quyền không đủ hoặc liên kết đã hỏng. Ghi ngày test và kết quả, không chỉ ngày cập nhật văn bản.

## 12. Bảo mật và kiểm soát khi ghi lại output

Output command là bằng chứng nhưng có thể chứa dữ liệu nhạy cảm. Quy trình cần nói rõ phần nào được lưu, ai có quyền truy cập và cần che gì.

- Che token, password, private key, session cookie và credential.
- Không đưa payload chứa dữ liệu cá nhân vào ticket nếu không cần.
- Không lưu toàn bộ environment dump hoặc cấu hình bí mật.
- Dùng log/audit hệ thống có kiểm soát thay vì copy dữ liệu tùy tiện vào chat.
- Ghi actor, timestamp, resource ID và change ID để truy vết.
- Giới hạn quyền sửa SOP và quyền thực thi lệnh production.
- Dùng tài khoản cá nhân hoặc workload identity có thể audit; tránh tài khoản chia sẻ.
- Thu hồi quyền tạm thời sau khi kết thúc thao tác khẩn cấp.

Nếu lệnh trả về dữ liệu nhạy cảm, runbook cần hướng dẫn cách xác minh tại chỗ và chỉ lưu kết quả đã làm sạch hoặc trạng thái tổng hợp.

## 13. Những lỗi thường gặp khi mô tả thao tác

- **Chỉ ghi tên lệnh:** người thực hiện không biết tham số, scope hoặc giá trị mặc định. Ghi cú pháp đầy đủ và bảng tham số.
- **Không xác minh context:** lệnh chạy đúng nhưng sai cluster/account. Thêm bước xác nhận môi trường trước thao tác.
- **Dùng placeholder không giải thích:** người trực có thể nhập nhầm revision hoặc resource. Định nghĩa placeholder, kiểu và nguồn xác nhận.
- **Không ghi đơn vị:** timeout, memory hoặc threshold có thể bị hiểu sai. Ghi rõ đơn vị và phạm vi.
- **Chỉ kiểm tra exit code:** command thành công nhưng dịch vụ chưa khỏe. Bổ sung postcondition và kiểm tra nghiệp vụ.
- **Retry sau timeout ngay lập tức:** thao tác trước có thể vẫn đang chạy. Kiểm tra trạng thái thực tế trước retry.
- **Không nói rõ idempotency:** lặp lại có thể tạo side effect. Ghi Repeat-safe và điều kiện retry.
- **Không có stop condition:** người thực hiện tiếp tục dù precondition đã sai. Ghi điều kiện dừng và escalation.
- **Rollback không xem xét dữ liệu:** ứng dụng cũ có thể không đọc được schema mới. Nêu giới hạn rollback và phương án roll-forward.
- **Không ghi approval:** quyền kỹ thuật bị nhầm là quyền quyết định. Phân biệt actor và approver.
- **Output chứa secret:** bằng chứng vận hành trở thành rủi ro bảo mật. Làm sạch output trước khi lưu.
- **Runbook lỗi thời:** CLI, resource hoặc owner đã thay đổi. Gắn version, owner và ngày review.
- **Không thử quy trình:** hướng dẫn có vẻ đúng nhưng không chạy được trong tình huống thực. Thực hiện test hoặc game day theo mức rủi ro.

## 14. Bằng chứng trong Operational Readiness Review

ORR cần kiểm tra các thao tác quan trọng có đủ thông tin để đội vận hành thực hiện an toàn và xác minh được kết quả. Không đánh giá readiness chỉ dựa trên việc có một thư mục runbook.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Inventory thao tác | Danh sách SOP theo service và mức rủi ro | Các thao tác vận hành thường dùng và khẩn cấp đã được mô tả chưa? |
| Command specification | Cú pháp, tham số, kiểu, đơn vị và defaults | Người trực có biết chính xác lệnh tác động lên đối tượng nào không? |
| Preconditions | Context, identity, permission, capacity, approval | Có kiểm tra trước khi thay đổi production không? |
| Expected result | Output, exit code và trạng thái mục tiêu | Có phân biệt command success với operation success không? |
| Verification | Postcondition, smoke test, SLI và dashboard | Có bằng chứng độc lập xác nhận kết quả không? |
| Safety | Dry-run, scope, blast radius, repeat safety | Có giảm nguy cơ chạy nhầm hoặc lặp side effect không? |
| Recovery | Rollback/recovery procedure và giới hạn | Có biết khi nào rollback không an toàn không? |
| Security | Secret handling, audit, least privilege | Output và quyền thực thi có được bảo vệ không? |
| Ownership | Document owner, approver, on-call | Ai duy trì và ai chịu trách nhiệm khi SOP sai? |
| Validation | Test record, game day, version compatibility | Lệnh và quy trình đã được thử trên môi trường phù hợp chưa? |

### Checklist readiness

- [ ] Mỗi thao tác quan trọng có mục đích, phạm vi và điều kiện kích hoạt.
- [ ] Tên cluster/account/region/namespace/resource được xác định rõ.
- [ ] Mỗi tham số có kiểu, đơn vị, giá trị hợp lệ và mặc định.
- [ ] Placeholder có quy ước và nguồn xác minh.
- [ ] Preconditions kiểm tra context, identity, quyền, trạng thái và capacity.
- [ ] Approval và change/incident record được quy định.
- [ ] Có expected command result và operation outcome riêng.
- [ ] Postconditions có thể kiểm tra bằng lệnh read-only hoặc synthetic/business test.
- [ ] Timeout, exit code, retry và partial failure được mô tả.
- [ ] Repeat safety và idempotency được xác định.
- [ ] Dry-run được dùng khi công cụ hỗ trợ và giới hạn của nó được nêu.
- [ ] Blast radius, stop condition và escalation rõ ràng.
- [ ] Rollback/recovery có điều kiện và giới hạn dữ liệu.
- [ ] Secret và output nhạy cảm được xử lý an toàn.
- [ ] SOP có owner, version, ngày review và bằng chứng kiểm thử.
- [ ] On-call đã thực hành các thao tác quan trọng hoặc game day tương ứng.

Nếu một thao tác có thể gây mất dữ liệu, gián đoạn diện rộng hoặc thay đổi khó đảo ngược mà chưa có precondition, approval và recovery plan, cần ghi nhận là blocker hoặc rủi ro cần người có thẩm quyền quyết định trước khi bàn giao.

Mô tả lệnh hoặc thao tác với tham số và điều kiện kiểm tra rõ ràng giúp giảm sự phụ thuộc vào trí nhớ cá nhân và hạn chế lỗi do suy đoán trong lúc xử lý sự cố. Khi mỗi bước có scope, precondition, cú pháp, expected result, postcondition, stop condition và recovery, người trực có thể thực hiện nhất quán và chứng minh kết quả bằng dữ liệu. Những SOP đã được owner duy trì và kiểm thử là bằng chứng quan trọng để ORR xác nhận dịch vụ sẵn sàng được bàn giao cho vận hành production.
