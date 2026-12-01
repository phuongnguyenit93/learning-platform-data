# Phát hiện sai lệch giữa cấu hình mong muốn và hệ thống thực tế

Một cụm production có thể vẫn phục vụ người dùng bình thường dù cấu hình đã khác với thiết kế được phê duyệt. Một cổng mạng được mở thủ công để xử lý sự cố có thể vẫn tồn tại sau khi sự cố kết thúc. Một máy chủ được sửa trực tiếp nhưng không cập nhật vào mã Infrastructure as Code (IaC) có thể bị ghi đè ở lần triển khai tiếp theo. Một workload Kubernetes có thể chạy với image tag hoặc resource limit khác với cấu hình trong Git.

Những khác biệt đó được gọi là **configuration drift** hoặc **infrastructure drift**: trạng thái thực tế của hạ tầng và môi trường không còn khớp với trạng thái mong muốn đã được định nghĩa và kiểm soát. Drift có thể xuất hiện do thao tác thủ công, thay đổi khẩn cấp, pipeline lỗi, cấu hình mặc định của nền tảng, thay đổi từ nhà cung cấp, tự động mở rộng hoặc thiếu đồng bộ giữa các công cụ.

Trong Operational Readiness, phát hiện drift giúp nhóm biết production đang chạy theo cấu hình nào, thay đổi nào đã được phê duyệt, thay đổi nào chưa được ghi nhận và rủi ro nào có thể ảnh hưởng đến độ tin cậy hoặc bảo mật. Mục tiêu không phải ép mọi tài nguyên luôn giống hệt một bản khai báo tĩnh, mà là phát hiện và xử lý những khác biệt ngoài dự kiến theo quy tắc đã thống nhất.

## 1. Desired state và actual state

**Desired state (trạng thái mong muốn)** là cấu hình mà tổ chức đã xác định cần có cho một môi trường hoặc workload. Nó có thể được lưu trong repository IaC, manifest Kubernetes, hệ thống quản lý cấu hình, policy, template hoặc cấu hình nền tảng đã được phê duyệt.

**Actual state (trạng thái thực tế)** là những gì đang tồn tại và hoạt động tại thời điểm quan sát: tài nguyên cloud, network rule, package, process, quyền IAM, deployment, biến cấu hình, phiên bản runtime và các thuộc tính có thể truy vấn từ hệ thống.

Một hệ thống quản lý drift so sánh hai trạng thái này để tìm khác biệt:

~~~mermaid
flowchart LR
    G[Desired State<br/>Git / IaC / Policy] --> C[Drift Detection]
    A[Actual State<br/>Cloud / Cluster / Runtime] --> C
    C --> D{Có khác biệt?}
    D -->|Không| N[Record compliant]
    D -->|Có| R[Classify and assess]
    R --> H[Review and approve remediation]
    H --> F[Reconcile actual state]
    F --> V[Verify and record]
~~~

Desired state cần có nguồn sở hữu rõ ràng. Nếu cùng một thuộc tính được định nghĩa ở nhiều nơi, chẳng hạn Terraform, console cloud và một script triển khai riêng, nhóm phải xác định nguồn nào là nguồn chuẩn. Nếu không, công cụ có thể báo drift liên tục hoặc ghi đè thay đổi hợp lệ.

Actual state cũng cần được quan sát đủ chính xác. Một bản scan cũ, API trả dữ liệu thiếu quyền hoặc collector không truy cập được một vùng không thể chứng minh rằng môi trường đang tuân thủ. Kết quả kiểm tra nên thể hiện thời điểm, phạm vi và trạng thái thu thập dữ liệu.

## 2. Drift có thể xuất hiện ở những đâu?

Drift không chỉ là thay đổi một giá trị trong file cấu hình. Nó có thể xuất hiện ở nhiều lớp của hạ tầng:

| Lớp | Ví dụ trạng thái mong muốn | Ví dụ drift |
|---|---|---|
| Compute | Instance type, số replica, image và disk đã khai báo | Instance được đổi size thủ công, image chạy sai phiên bản |
| Network | Security group, firewall, route và subnet theo policy | Mở thêm port, đổi route hoặc gán public IP ngoài kế hoạch |
| Identity và access | Role, policy, service account theo quyền tối thiểu | Cấp thêm quyền admin hoặc thêm credential ngoài quy trình |
| Storage và database | Encryption, retention, backup, parameter group | Tắt encryption, đổi retention hoặc sửa cấu hình backup |
| Kubernetes | Deployment, namespace, resource requests/limits, admission policy | Sửa trực tiếp object, thay replica hoặc image ngoài Git |
| Operating system | Package, patch level, service và kernel settings | Cài package thủ công, tắt agent hoặc sửa file hệ thống |
| Runtime và application | Version, environment variables, feature flags | Thay biến môi trường hoặc bật flag không được ghi nhận |
| Observability | Agent, log routing, alert rule và retention | Tắt exporter, bỏ target khỏi scrape hoặc đổi ngưỡng cảnh báo |
| Backup và recovery | Lịch backup, bản sao, quyền restore và retention | Job backup bị tắt, retention ngắn hơn hoặc restore role bị mất |
| CI/CD và artifact | Pipeline, runner, registry và deployment policy | Dùng artifact khác, sửa pipeline trực tiếp hoặc bỏ bước kiểm tra |

Drift cũng có thể xảy ra ở các thuộc tính không nhìn thấy ngay trong ứng dụng. Ví dụ, một role được cấp quyền đọc rộng hơn có thể chưa gây lỗi chức năng nhưng làm tăng phạm vi truy cập dữ liệu. Một thay đổi DNS có thể chỉ ảnh hưởng một nhóm vùng. Một agent giám sát bị gỡ khỏi vài node có thể khiến hệ thống vẫn chạy nhưng mất khả năng phát hiện lỗi ở những node đó.

## 3. Phân biệt drift với thay đổi hợp lệ và trạng thái động

Không phải mọi khác biệt giữa desired state và actual state đều là lỗi. Hệ thống production có những thuộc tính được phép thay đổi theo tải hoặc hoạt động bình thường.

Ví dụ:

- Autoscaler tăng số replica từ 4 lên 8 theo tải là thay đổi động hợp lệ nếu policy cho phép khoảng đó.
- Kubernetes controller tạo Pod mới thay cho Pod bị lỗi là hoạt động reconcile bình thường.
- Địa chỉ IP của instance có thể thay đổi theo cơ chế cấp phát động.
- Một thay đổi khẩn cấp được phê duyệt có thể tạo drift tạm thời trong lúc nhóm chuẩn bị cập nhật IaC.
- Một thuộc tính do nhà cung cấp quản lý có thể được cập nhật tự động theo phiên bản dịch vụ.

Để tránh báo động sai, desired state cần mô tả cả phần bất biến lẫn phần được phép biến động. Với autoscaling, nên khai báo min/max và policy thay vì cố định một số replica duy nhất. Với tài nguyên do nền tảng tự quản lý, cần xác định thuộc tính nào do nền tảng kiểm soát và thuộc tính nào thuộc trách nhiệm của nhóm.

Có thể phân biệt:

- **Expected dynamic change:** khác biệt được tạo ra bởi controller hoặc policy đã phê duyệt.
- **Approved temporary change:** thay đổi khẩn cấp có người chấp nhận, phạm vi và thời hạn.
- **Unapproved drift:** khác biệt không có hồ sơ phê duyệt hoặc vượt ngoài policy.
- **Unknown state:** chưa thể xác minh actual state vì thiếu dữ liệu, quyền hoặc kết nối.

Unknown state không nên được báo cáo là compliant. Hệ thống cần thể hiện rõ không đủ dữ liệu để kết luận.

## 4. Nguyên nhân phổ biến gây drift

### Thay đổi thủ công

Kỹ sư có thể sửa trực tiếp trên cloud console, SSH vào máy chủ, dùng kubectl edit hoặc thay cấu hình trong giao diện quản trị để xử lý nhanh. Nếu thay đổi không được đưa trở lại nguồn chuẩn, môi trường sẽ khác với mã khai báo.

Thay đổi thủ công thường xuất hiện khi:

- Cần khôi phục dịch vụ khẩn cấp.
- Người vận hành không có pipeline hoặc quyền cần thiết để thay đổi qua quy trình chuẩn.
- Một thao tác thử nghiệm bị quên chưa hoàn nguyên.
- Tài liệu hướng dẫn yêu cầu sửa trực tiếp nhưng không có bước cập nhật IaC.

### Pipeline và công cụ quản lý cấu hình không đồng bộ

Pipeline có thể triển khai một phần tài nguyên rồi thất bại ở bước tiếp theo. Công cụ quản lý cấu hình có thể không chạy trên một số node. Một repository có thể được cập nhật nhưng apply chưa hoàn tất, khiến desired state và actual state lệch nhau.

### Thay đổi ngoài phạm vi kiểm soát

Nhà cung cấp cloud, hệ điều hành, image nền hoặc dịch vụ được quản lý có thể thay đổi thuộc tính theo chính sách của họ. Một nhóm khác cũng có thể thay đổi tài nguyên dùng chung mà không thông báo cho consumer.

### Thiếu ownership và nguồn chuẩn

Khi không có owner cho một tài nguyên hoặc nhiều nhóm cùng quản lý một thuộc tính, thay đổi dễ bị thực hiện ở nhiều nơi. Không ai chịu trách nhiệm đối chiếu trạng thái và đưa thay đổi trở lại nguồn chuẩn.

### Cấu hình theo môi trường bị phân nhánh

Development, staging và production có thể phát triển từ các file cấu hình riêng, sau đó khác nhau dần theo thời gian. Một bản sửa ở staging không được đưa vào production, hoặc production có thêm tham số mà nhóm không biết khi tái tạo môi trường.

## 5. Xây dựng nguồn chuẩn cho desired state

Muốn phát hiện drift đáng tin cậy, nhóm cần xác định nơi thể hiện cấu hình mong muốn và ai có quyền thay đổi nó.

Các nguyên tắc nên áp dụng:

1. **Định nghĩa bằng mã hoặc cấu hình có version:** lưu hạ tầng, policy và cấu hình có ý nghĩa vận hành trong repository được quản lý.
2. **Có owner:** mỗi module, resource group hoặc cấu hình quan trọng có nhóm chịu trách nhiệm.
3. **Review thay đổi:** pull request hoặc cơ chế tương đương cần thể hiện lý do, phạm vi ảnh hưởng, người phê duyệt và kết quả kiểm tra.
4. **Tách tham số theo môi trường:** dùng biến hoặc overlay có cấu trúc thay vì sao chép nhiều bộ cấu hình không liên hệ.
5. **Quản lý secret riêng:** mã cấu hình chỉ tham chiếu tới secret store; không commit password, token hoặc private key.
6. **Ghi rõ thuộc tính động:** mô tả khoảng giá trị và policy được phép thay đổi.
7. **Lưu trạng thái áp dụng:** có thể truy vết commit, module version, deployment hoặc thời điểm cấu hình được triển khai.

Infrastructure as Code giúp cấu hình được review, tái sử dụng và tái tạo. Tuy nhiên, chỉ có IaC không tự động ngăn drift. Nếu người dùng vẫn có thể sửa trực tiếp tài nguyên hoặc công cụ không chạy kiểm tra định kỳ, actual state vẫn có thể thay đổi ngoài mã nguồn.

Với hệ thống GitOps, repository thường là nguồn mong muốn và controller liên tục đối chiếu trạng thái cluster. Với Terraform, state file phản ánh tài nguyên mà Terraform quản lý; cần chạy plan hoặc refresh theo quy trình để phát hiện thay đổi ngoài Terraform. Với công cụ quản lý cấu hình hệ điều hành, cần có inventory và kết quả compliance theo node.

Không nên dùng nhiều công cụ để quản lý cùng một thuộc tính nếu chưa phân định quyền sở hữu. Ví dụ, nếu Terraform và một controller khác cùng thay đổi replica count, hai hệ thống có thể liên tục ghi đè lẫn nhau.

## 6. Các phương pháp phát hiện drift

Không có một phương pháp duy nhất phù hợp cho mọi lớp. Có thể kết hợp kiểm tra từ nguồn khai báo, nền tảng runtime và hệ thống audit.

### So sánh desired state với actual state

Đây là phương pháp trực tiếp: đọc cấu hình mong muốn, truy vấn trạng thái thực tế và so sánh các thuộc tính cần kiểm soát. Công cụ cần chuẩn hóa định dạng trước khi so sánh để tránh báo drift do thứ tự field, timestamp hoặc giá trị mặc định không có ý nghĩa.

### Plan hoặc preview trước khi apply

Các công cụ IaC thường có chế độ plan/preview để cho biết tài nguyên nào sẽ được tạo, sửa hoặc xóa nếu áp dụng cấu hình hiện tại. Một plan bất ngờ có thể chỉ ra drift hoặc thay đổi trong mã nguồn chưa được review.

Plan nên được xem như bằng chứng để con người đánh giá. Không tự động apply mọi plan chỉ vì công cụ phát hiện khác biệt. Một thay đổi có thể phá hủy dữ liệu, thay endpoint hoặc làm gián đoạn dịch vụ.

### Reconciliation của controller

Các hệ thống khai báo trạng thái như Kubernetes hoặc GitOps controller liên tục so sánh trạng thái hiện tại với manifest mong muốn và có thể tự đưa hệ thống về trạng thái khai báo.

Reconciliation hữu ích để sửa drift nhanh, nhưng cần hiểu controller có quyền sửa thuộc tính nào. Nếu một thay đổi khẩn cấp đang được điều tra, controller có thể hoàn nguyên nó ngay lập tức. Cần có cơ chế tạm dừng hoặc ngoại lệ được kiểm soát khi cần.

### Audit log và sự kiện thay đổi

Cloud audit log, Kubernetes audit log, hệ điều hành và hệ thống IAM có thể cho biết ai đã thay đổi tài nguyên, thời điểm nào và thông qua API nào. Audit log giúp tìm nguyên nhân và người thực hiện, nhưng bản thân nó không chứng minh cấu hình hiện tại đúng hay sai. Cần kết hợp với desired state.

### Configuration scanning và compliance policy

Công cụ scan có thể kiểm tra cấu hình thực tế so với policy như encryption bật, storage public access bị chặn, port quản trị giới hạn, backup được bật hoặc quyền IAM không quá rộng. Policy-as-code giúp tiêu chí được kiểm tra nhất quán trong pipeline và theo lịch.

### Kiểm tra package và phiên bản runtime

Agent hoặc inventory có thể thu thập package, kernel, runtime, image digest và trạng thái patch trên từng máy hoặc workload. Kết quả được so sánh với baseline được phê duyệt để phát hiện node bị thiếu bản vá hoặc chạy phiên bản ngoài chuẩn.

## 7. Kiểm tra định kỳ và kiểm tra liên tục

Drift có thể xuất hiện ngay sau một lần triển khai, nên chỉ kiểm tra trước release là chưa đủ. Tần suất kiểm tra nên dựa trên mức độ quan trọng, tốc độ thay đổi và mức độ rủi ro.

| Cách kiểm tra | Mục đích | Điểm cần lưu ý |
|---|---|---|
| Pull request validation | Phát hiện cấu hình sai trước khi merge | Không phát hiện thay đổi trực tiếp trên runtime sau triển khai |
| Pre-deployment plan | Xem tác động trước khi apply | Cần review plan và xử lý thay đổi bất ngờ |
| Continuous reconciliation | Giữ actual state gần desired state | Cần kiểm soát phạm vi tự sửa và ngoại lệ |
| Scheduled drift scan | Kiểm tra định kỳ trên nhiều tài nguyên | Có độ trễ giữa hai lần scan |
| Event-driven audit | Phát hiện thay đổi ngay khi có sự kiện | Phải xử lý mất log, trùng event và độ trễ ingest |
| Periodic compliance review | Đánh giá policy và bằng chứng quản trị | Phù hợp với review định kỳ, không thay thế alert tức thời |

Một mô hình thực tế có thể dùng kiểm tra trong pull request, plan trước triển khai, audit event khi tài nguyên thay đổi và scan định kỳ hàng ngày hoặc hàng tuần. Tài nguyên critical như IAM, network exposure, encryption và backup có thể cần phát hiện gần thời gian thực.

Khi công cụ không truy cập được API, không có quyền đọc hoặc scan thất bại, kết quả phải ghi trạng thái kiểm tra không hoàn tất. Không nên bỏ qua lỗi scan rồi hiển thị dashboard xanh.

## 8. Chuẩn hóa kết quả để giảm false positive

Một hệ thống drift detection có thể tạo quá nhiều cảnh báo nếu so sánh mọi thuộc tính một cách máy móc. Một số field thay đổi thường xuyên hoặc được nền tảng tự quản lý.

Để giảm nhiễu:

- Chỉ so sánh các thuộc tính có ý nghĩa đối với độ tin cậy, bảo mật, chi phí hoặc khả năng phục hồi.
- Chuẩn hóa thứ tự danh sách, kiểu dữ liệu, đơn vị và giá trị mặc định trước khi so sánh.
- Loại bỏ metadata sinh tự động như timestamp, resource version hoặc ID tạm thời khi chúng không thuộc desired state.
- Mô tả khoảng giá trị được phép cho autoscaling và tài nguyên động.
- Phân biệt thuộc tính do provider quản lý với thuộc tính do nhóm sở hữu.
- Gộp các thay đổi liên quan thành một finding có ngữ cảnh thay vì tạo hàng trăm cảnh báo rời.
- Ghi lại thời điểm scan và nguồn dữ liệu để tránh so sánh hai snapshot không đồng thời.

Không nên loại bỏ một field khỏi kiểm tra chỉ vì nó thường tạo cảnh báo. Nếu field có thể ảnh hưởng tới quyền truy cập, encryption, network hoặc backup, cần tìm cách định nghĩa trạng thái hợp lệ chính xác hơn.

## 9. Phân loại mức độ nghiêm trọng của drift

Không phải drift nào cũng cần xử lý ngay. Cần phân loại dựa trên tác động tiềm ẩn, khả năng khai thác, mức độ quan trọng của dịch vụ và khả năng phục hồi.

| Mức độ | Ví dụ | Hành động phù hợp |
|---|---|---|
| Critical | Public access ngoài ý muốn vào dữ liệu nhạy cảm; quyền admin không được phê duyệt; encryption bị tắt trên dữ liệu quan trọng | Kích hoạt xử lý khẩn, giới hạn truy cập hoặc cô lập theo quy trình, thông báo owner và ghi nhận sự cố |
| High | Mở port quản trị rộng, backup bị tắt, replica hoặc network policy lệch ở dịch vụ critical | Ưu tiên xử lý trong thời gian ngắn, đánh giá tác động và kiểm tra phục hồi |
| Medium | Runtime hoặc resource limit lệch baseline nhưng chưa gây tác động trực tiếp | Tạo ticket có owner và hạn xử lý, kiểm tra trong change window phù hợp |
| Low | Metadata hoặc tag không ảnh hưởng vận hành, drift đã được giải thích | Cập nhật nguồn chuẩn hoặc ghi nhận ngoại lệ có thời hạn |
| Unknown | Không thu thập được actual state hoặc không xác định được nguồn chuẩn | Xử lý khoảng trống quan sát và xác minh trước khi kết luận compliant |

Mức độ cần được điều chỉnh theo ngữ cảnh. Một thay đổi nhỏ về network route có thể nghiêm trọng nếu nó mở đường truy cập tới hệ thống dữ liệu quan trọng. Một package version lệch baseline có thể là High nếu chứa lỗ hổng đang bị khai thác.

Mỗi finding nên ghi:

- Resource và môi trường bị ảnh hưởng.
- Thuộc tính mong muốn và giá trị thực tế.
- Nguồn desired state và thời điểm lấy actual state.
- Thời điểm drift bắt đầu nếu xác định được.
- Người hoặc hệ thống tạo thay đổi nếu audit log cung cấp.
- Mức độ, tác động và rủi ro liên quan.
- Owner, hành động đề xuất, hạn xử lý và trạng thái.

## 10. Quy trình xử lý drift an toàn

Phát hiện drift chỉ là bước đầu. Nhóm cần một quy trình xử lý để tránh sửa sai hoặc xóa mất thay đổi khẩn cấp có giá trị.

1. **Xác nhận finding:** kiểm tra dữ liệu actual state mới nhất, phạm vi scan và quy tắc so sánh.
2. **Xác định nguồn chuẩn:** tìm repository, module, policy hoặc quyết định được phê duyệt đang định nghĩa thuộc tính đó.
3. **Tìm nguyên nhân:** kiểm tra audit log, ticket, deployment, change record và trao đổi vận hành liên quan.
4. **Đánh giá tác động:** xác định ảnh hưởng tới người dùng, bảo mật, capacity, availability, dữ liệu và dependency.
5. **Chọn cách xử lý:** cập nhật desired state nếu thay đổi hợp lệ; hoặc reconcile actual state về desired state nếu thay đổi không được phép.
6. **Phê duyệt:** yêu cầu người có thẩm quyền duyệt thay đổi hoặc phương án khôi phục theo mức độ.
7. **Thực hiện có kiểm soát:** dùng pipeline hoặc công cụ quản lý cấu hình đã thống nhất, theo dõi tác động và có phương án rollback.
8. **Xác minh:** chạy lại drift scan, kiểm tra health/SLI và xác nhận dịch vụ hoạt động đúng.
9. **Đóng finding:** ghi kết quả, bằng chứng, người thực hiện và bài học để ngăn tái diễn.

Hai hướng xử lý thường gặp:

- **Update desired state:** dùng khi actual state đã thay đổi vì một yêu cầu hợp lệ và tổ chức quyết định giữ thay đổi đó. Cần cập nhật mã nguồn, review, kiểm tra và lưu hồ sơ phê duyệt.
- **Reconcile actual state:** dùng khi actual state thay đổi ngoài ý muốn và cần đưa về cấu hình đã được phê duyệt. Cần đánh giá tác động trước khi apply vì thao tác có thể xóa dữ liệu, đóng kết nối hoặc làm gián đoạn dịch vụ.

Không nên sửa desired state chỉ để làm mất cảnh báo mà chưa xác minh thay đổi có hợp lệ hay không. Cũng không nên tự động xóa mọi drift mà không xem xét liệu đó có phải thay đổi khẩn cấp đang bảo vệ dịch vụ.

## 11. Quản lý thay đổi khẩn cấp và ngoại lệ tạm thời

Trong sự cố, kỹ sư có thể cần mở tạm một network rule, tăng capacity, đổi replica hoặc tắt một chức năng để khôi phục dịch vụ. Việc này có thể tạo drift nhưng vẫn cần thiết trong tình huống khẩn cấp.

Thay đổi khẩn cấp nên có:

- Người yêu cầu và người phê duyệt theo quy trình incident/emergency change.
- Lý do, phạm vi, resource và thuộc tính được thay đổi.
- Thời điểm bắt đầu, thời hạn hiệu lực và người chịu trách nhiệm.
- Biện pháp giảm thiểu trong thời gian ngoại lệ.
- Kế hoạch cập nhật desired state hoặc hoàn nguyên.
- Cách xác minh và thông báo tới các nhóm liên quan.

Ngoại lệ cần có thời hạn. Nếu thay đổi tạm thời trở thành trạng thái lâu dài, owner phải đưa nó vào nguồn chuẩn qua quy trình review. Nếu hết hạn mà chưa xử lý, hệ thống nên tạo cảnh báo hoặc escalation.

Một ngoại lệ không nên được dùng để bỏ qua kiểm soát bảo mật vô thời hạn. Với drift Critical, việc chấp nhận rủi ro phải thuộc người có thẩm quyền và cần được ghi nhận rõ ràng.

## 12. Ngăn drift từ thiết kế và quy trình

Phát hiện sớm rất cần thiết, nhưng giảm nguyên nhân tạo drift giúp vận hành ổn định hơn.

### Hạn chế thay đổi trực tiếp

Áp dụng quyền truy cập theo vai trò, quyền tối thiểu và quy trình thay đổi có audit. Với tài nguyên được quản lý bằng IaC, chỉ cấp quyền sửa trực tiếp cho nhóm cần thiết. Có thể dùng policy hoặc admission control để ngăn cấu hình không hợp lệ trước khi được áp dụng.

Không nên loại bỏ hoàn toàn khả năng truy cập khẩn cấp. Cần có break-glass access được kiểm soát, có thời hạn, audit và review sau sử dụng.

### Dùng pipeline và GitOps nhất quán

Thay đổi nên đi qua pull request, review, kiểm tra policy và pipeline. GitOps controller có thể duy trì cấu hình khai báo trong cluster. Tuy nhiên, cần phân định rõ trường nào do controller sở hữu và cách xử lý khi có thay đổi khẩn cấp.

### Tự động kiểm tra policy

Policy-as-code có thể kiểm tra các thuộc tính như public exposure, encryption, tag bắt buộc, giới hạn quyền, backup và resource limits. Kiểm tra nên được thực hiện cả trước khi triển khai và trên tài nguyên đang chạy.

### Đồng bộ môi trường

Development, staging và production nên dùng cùng cấu trúc module, template và pipeline. Các khác biệt cần thiết như kích thước tài nguyên, endpoint hoặc secret phải được thể hiện thành biến môi trường có kiểm soát. Không sao chép file cấu hình rồi chỉnh thủ công theo từng môi trường.

### Quản lý phiên bản và baseline

Định nghĩa rõ phiên bản hệ điều hành, runtime, base image, agent, package và policy. Theo dõi thời hạn hỗ trợ và kế hoạch cập nhật. Baseline phải có owner và chu kỳ review để không trở thành chuẩn lỗi thời.

## 13. Kiểm soát drift giữa các môi trường

Môi trường phát triển, kiểm thử, staging và production không nhất thiết giống nhau về quy mô hoặc dữ liệu. Tuy nhiên, khác biệt về cấu trúc và cách cấu hình cần được quản lý để kết quả kiểm thử có giá trị.

Nên giữ nhất quán:

- Cùng module IaC hoặc template nền.
- Cùng phiên bản ứng dụng, runtime và base image khi xác minh một bản phát hành.
- Cùng policy bảo mật và cơ chế quản lý secret.
- Cùng quy trình triển khai, migration và rollback.
- Cùng cách thu thập telemetry và định nghĩa health check.

Có thể khác nhau theo môi trường:

- Kích thước instance, số replica và quota theo tải.
- Endpoint của dependency và dữ liệu kiểm thử.
- Secret, certificate và quyền truy cập theo môi trường.
- Một số tính năng hoặc tích hợp chỉ có ở production.

Những khác biệt này nên được khai báo thành biến, overlay hoặc policy rõ ràng. Nếu staging bỏ qua TLS, dùng database khác loại hoặc có quyền IAM rộng hơn production, kết quả kiểm thử có thể không phát hiện vấn đề sẽ xuất hiện sau khi triển khai.

Một cách kiểm tra hữu ích là so sánh cấu trúc và policy giữa các môi trường, đồng thời cho phép các tham số có lý do khác nhau. Không nên so sánh từng giá trị một cách tuyệt đối khi thiết kế đã quy định chúng khác nhau.

## 14. Ví dụ: Network rule được mở thủ công

Một API production chỉ nên nhận traffic từ load balancer nội bộ. Trong lúc xử lý sự cố, kỹ sư mở thêm inbound port từ một dải IP rộng để kiểm tra kết nối. API hoạt động trở lại nhưng thay đổi không được ghi vào IaC và không có thời hạn hoàn nguyên.

Drift scan phát hiện security group hiện có một rule không xuất hiện trong desired state. Finding cần ghi resource, port, source CIDR, thời điểm thay đổi và người thực hiện nếu audit log có dữ liệu.

Nhóm đánh giá đây là drift High hoặc Critical tùy loại port và dữ liệu có thể truy cập. Owner kiểm tra incident record để xác nhận lý do mở rule. Nếu không còn cần thiết, nhóm đóng rule qua pipeline và xác minh load balancer vẫn truy cập được. Nếu thay đổi được chứng minh là cần thiết lâu dài, nhóm cập nhật IaC qua pull request, review rủi ro, kiểm tra policy và triển khai chính thức.

Sau khi xử lý, scan phải xác nhận rule thực tế khớp với nguồn chuẩn. Nhóm cũng cần cập nhật runbook để lần điều tra sau không yêu cầu mở rộng quyền truy cập tùy tiện.

## 15. Ví dụ: Kubernetes workload lệch với manifest trong Git

Một Deployment trong Git khai báo 4 replica, image digest cụ thể và memory limit 1 GiB. Trong production, người vận hành dùng kubectl edit để tăng replica lên 10 và đổi image tag sang latest để thử khắc phục lỗi.

Nếu không có controller hoặc kiểm tra drift, thay đổi có thể tồn tại mà không có lịch sử review trong repository. Khi pipeline triển khai lại, cấu hình có thể bị ghi đè; hoặc ngược lại, thay đổi không mong muốn tiếp tục tồn tại và khiến các lần rollout sau không tái tạo được.

Quy trình xử lý cần xác minh:

- Replica 10 có phải thay đổi tạm thời để đáp ứng tải hay không.
- Image thực tế có đúng artifact đã được phê duyệt không.
- Tăng replica có làm vượt capacity của node pool hoặc dependency không.
- HPA có phải nguồn điều khiển replica hay Deployment manifest đang sở hữu trường đó.
- Có controller nào khác cùng quản lý object và gây ghi đè không.

Nếu HPA là nguồn điều khiển replica, desired state nên mô tả min/max và policy autoscaling; không nên cố định replica count trong một manifest khác. Image cần được ghim bằng digest hoặc version đã xác minh. Sau khi thống nhất nguồn sở hữu, nhóm cập nhật cấu hình hoặc reconcile actual state, triển khai qua quy trình chuẩn và kiểm tra lại SLI cùng trạng thái workload.

## 16. Đưa drift detection vào Operational Readiness Review

ORR cần xác nhận rằng nhóm biết cấu hình mong muốn nằm ở đâu, actual state được kiểm tra như thế nào và finding được xử lý ra sao. Chỉ nói “hạ tầng được quản lý bằng IaC” chưa đủ để chứng minh drift được kiểm soát.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Source of truth | Desired state được lưu ở đâu và ai sở hữu? | Repository, module, policy, owner và quy trình review |
| Coverage | Những lớp và tài nguyên nào được kiểm tra? | Inventory, scope scan, danh sách loại trừ có lý do |
| Detection | Drift được phát hiện bằng cách nào và tần suất ra sao? | Plan, scan report, controller status, audit event |
| Data quality | Có tài nguyên nào chưa scan được hoặc thiếu quyền đọc không? | Scan coverage, lỗi collector, trạng thái unknown |
| Classification | Finding được phân loại theo mức độ và tác động ra sao? | Severity policy, ví dụ finding và risk register |
| Remediation | Ai xác nhận, phê duyệt và xử lý drift? | Runbook, ticket workflow, approval record |
| Emergency change | Drift khẩn cấp có thời hạn và người chịu trách nhiệm không? | Emergency change record, exception register |
| Verification | Làm sao biết actual state đã khớp và dịch vụ vẫn khỏe? | Scan sau sửa, deployment record, health/SLI evidence |
| Environment parity | Khác biệt giữa staging và production có được khai báo không? | Module dùng chung, variable/overlay và comparison report |

Trước buổi review, Technical Owner nên chuẩn bị một báo cáo drift gần nhất, phạm vi scan, finding chưa đóng, ngoại lệ đang hiệu lực và bằng chứng xử lý một finding đại diện. Với tài nguyên Critical, cần có cách phát hiện nhanh và owner nhận cảnh báo.

Nếu dịch vụ chưa có drift detection tự động, ORR cần ghi rõ khoảng trống, biện pháp kiểm tra tạm thời, người chịu trách nhiệm và thời hạn triển khai kiểm soát. Nếu không thể xác minh một phần actual state, cần nêu rõ phạm vi chưa biết và đánh giá rủi ro tương ứng.

## 17. Checklist phát hiện và quản lý drift

Trước khi đưa dịch vụ vào production hoặc bàn giao cho nhóm vận hành, hãy kiểm tra:

1. Desired state có nguồn chuẩn, version và owner rõ ràng.
2. Actual state được thu thập từ nguồn đáng tin cậy với thời điểm và phạm vi xác định.
3. Các lớp quan trọng như network, IAM, compute, storage, runtime, Kubernetes, backup và observability nằm trong phạm vi kiểm tra.
4. Thuộc tính động và thay đổi được phép đã được mô tả để tránh false positive.
5. Drift được phát hiện trong pull request, trước triển khai, liên tục hoặc theo lịch phù hợp với mức độ rủi ro.
6. Lỗi scan, thiếu quyền hoặc unknown state được hiển thị rõ, không bị coi là compliant.
7. Finding có resource, giá trị mong muốn/thực tế, severity, owner và bằng chứng.
8. Có quy trình phân loại, điều tra, phê duyệt và remediation.
9. Thay đổi khẩn cấp có thời hạn, người chịu trách nhiệm và kế hoạch hoàn nguyên hoặc cập nhật nguồn chuẩn.
10. Reconciliation có kiểm soát và có đánh giá tác động trước khi sửa actual state.
11. Môi trường dùng chung template/module và khai báo khác biệt qua biến hoặc overlay.
12. Scan sau xử lý xác nhận drift đã hết và SLI/health của dịch vụ vẫn đạt yêu cầu.
13. Báo cáo drift, ngoại lệ và quyết định chấp nhận rủi ro được lưu làm bằng chứng ORR.

Drift là tín hiệu cho thấy trạng thái vận hành đang rời xa những gì tổ chức đã thiết kế và phê duyệt. Khi desired state có nguồn chuẩn, actual state được quan sát thường xuyên và mọi finding có owner cùng quy trình xử lý, nhóm có thể phát hiện thay đổi ngoài dự kiến trước khi chúng trở thành rủi ro lớn, đồng thời giữ cho production có thể giải thích, kiểm tra và tái tạo.
