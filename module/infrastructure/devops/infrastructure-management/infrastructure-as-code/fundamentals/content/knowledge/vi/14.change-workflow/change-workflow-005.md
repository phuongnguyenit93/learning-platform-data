# Đọc phạm vi tác động trước khi phê duyệt thay đổi

Một kế hoạch thay đổi hạ tầng có thể chỉ liệt kê vài tài nguyên sẽ được cập nhật, nhưng tác động thực tế có thể lan đến nhiều ứng dụng, nhóm vận hành hoặc môi trường. Thay đổi một route table dùng chung có thể làm gián đoạn nhiều subnet; thu hẹp một IAM policy có thể khiến workload không đọc được dữ liệu; thay thế một database có thể ảnh hưởng đến dữ liệu và thời gian sẵn sàng của dịch vụ. Vì vậy, trước khi phê duyệt một thay đổi Infrastructure as Code (IaC), cần hiểu cả những gì công cụ định thay đổi lẫn những thành phần phụ thuộc vào chúng.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, IaC mô tả trạng thái hạ tầng mong muốn và dùng state, quan hệ phụ thuộc cùng kế hoạch thay đổi để quản lý vòng đời tài nguyên. Đọc phạm vi tác động giúp reviewer đánh giá đúng rủi ro, xác định người cần tham gia, chuẩn bị biện pháp giảm thiểu và chỉ phê duyệt khi kế hoạch phù hợp với mục tiêu thay đổi.

## Phạm vi tác động là gì?

**Phạm vi tác động (impact scope)** là tập hợp tài nguyên, dịch vụ, dữ liệu, người dùng, quy trình và môi trường có thể bị ảnh hưởng bởi một thay đổi. Phạm vi này gồm ba lớp:

- **Tác động trực tiếp:** tài nguyên mà plan dự kiến tạo, cập nhật, thay thế hoặc xóa.
- **Tác động gián tiếp:** workload, tài nguyên phụ thuộc hoặc người dùng có thể chịu ảnh hưởng do thay đổi ở lớp nền tảng.
- **Tác động ngoài phạm vi state:** hệ thống, state khác, script, dịch vụ bên thứ ba hoặc quy trình thủ công liên quan nhưng không được thể hiện đầy đủ trong plan hiện tại.

Ví dụ, plan chỉ cập nhật một security group. Tác động trực tiếp là security group; tác động gián tiếp có thể là các máy ảo, load balancer hoặc dịch vụ dùng security group đó; tác động ngoài phạm vi state có thể là một nhóm vận hành đang dựa vào luồng kết nối hiện tại. Reviewer cần xem xét cả ba lớp.

Một thay đổi nhỏ về số lượng dòng trong diff không đồng nghĩa với rủi ro thấp. Ngược lại, một plan có nhiều cập nhật metadata hoặc tag có thể ít tác động hơn một thao tác xóa một tài nguyên lưu trữ quan trọng. Hãy đánh giá theo vai trò và hệ quả của tài nguyên, không chỉ theo số lượng thao tác.

## Bắt đầu từ mục tiêu và ranh giới thay đổi

Trước khi đọc từng dòng plan, hãy xác định:

1. **Vấn đề cần giải quyết:** lỗi, yêu cầu tính năng, bảo mật, hiệu năng, chi phí hay thay đổi kiến trúc?
2. **Kết quả mong muốn:** trạng thái nào phải khác sau khi apply và điều gì phải tiếp tục hoạt động?
3. **Môi trường và phạm vi sở hữu:** development, staging hay production; tài khoản, project, subscription, region và workspace/state nào?
4. **Tài nguyên trọng yếu:** có dữ liệu, mạng dùng chung, danh tính, khóa mã hóa, DNS, backup hoặc thành phần nền tảng chung không?
5. **Điều kiện triển khai:** có thời gian bảo trì, phụ thuộc từ nhóm khác, phê duyệt bổ sung hoặc giới hạn thay đổi nào không?

Mục tiêu rõ ràng giúp reviewer phát hiện plan đi xa hơn yêu cầu. Nếu ticket yêu cầu thêm một quyền đọc object cho workload nhưng plan lại thay thế role, cập nhật trust policy và thay đổi nhiều tài nguyên mạng, cần giải thích vì sao các thay đổi đó cần thiết.

## Đọc kế hoạch Terraform

Với Terraform, `terraform plan` so sánh cấu hình, state và trạng thái tài nguyên được provider đọc để đề xuất các hành động. Một quy trình review phổ biến:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

`terraform plan -out=tfplan` lưu kế hoạch để có thể review và áp dụng đúng kế hoạch đó. `terraform show tfplan` hiển thị nội dung kế hoạch đã lưu. Cần xác minh rằng plan được tạo từ đúng repository revision, workspace, backend, provider version và đầu vào của môi trường dự kiến triển khai.

Các ký hiệu phổ biến trong plan dạng văn bản:

| Ký hiệu | Hành động | Ý nghĩa cần đánh giá |
| --- | --- | --- |
| `+` | Create | Tài nguyên mới; kiểm tra quyền, kết nối, chi phí và tác động phụ |
| `~` | Update in-place | Tài nguyên được cập nhật; xem thuộc tính thay đổi có gây gián đoạn hay thay đổi hành vi không |
| `-` | Destroy | Tài nguyên bị xóa; kiểm tra dữ liệu, dependency và khả năng phục hồi |
| `-/+` | Destroy then create | Tài nguyên bị thay thế; đánh giá downtime, dữ liệu và thứ tự tạo/xóa |
| `+/-` | Create then destroy | Tạo tài nguyên mới trước khi xóa cũ khi lifecycle cho phép; kiểm tra khả năng tồn tại song song và xung đột tên/IP/quota |
| `<=` | Read | Data source được đọc; xem dữ liệu đọc có ảnh hưởng đến quyết định hoặc plan không |

Ký hiệu và cách trình bày có thể thay đổi theo phiên bản Terraform và ngữ cảnh. Hãy đọc thông báo hành động cụ thể, không dựa vào ký hiệu đơn lẻ. Một update in-place vẫn có thể gây downtime nếu API hoặc dịch vụ áp dụng cấu hình theo cách làm gián đoạn kết nối.

### Phân biệt update và replacement

Update in-place nghĩa là provider dự kiến sửa đối tượng hiện có. Điều đó không đảm bảo thao tác không ảnh hưởng người dùng. Ví dụ, đổi policy, route hoặc cấu hình database có thể làm thay đổi kết nối hoặc quyền ngay khi cập nhật.

Replacement nghĩa là công cụ cần thay đối tượng bằng một đối tượng khác. Các nguyên nhân thường gặp gồm thuộc tính không thể cập nhật tại chỗ, thay đổi định danh hoặc một số điều kiện của provider. Cần xem plan chỉ rõ thuộc tính nào buộc thay thế, tài nguyên cũ bị xóa khi nào và dữ liệu có được giữ lại hay không.

`create_before_destroy` có thể giúp tạo đối tượng mới trước khi xóa đối tượng cũ trong các trường hợp phù hợp. Tuy nhiên, không phải tài nguyên nào cũng có thể tồn tại song song: có thể trùng tên, giới hạn quota, địa chỉ IP, khóa duy nhất hoặc xung đột dữ liệu. Lifecycle này cũng không tự bảo đảm chuyển traffic hoặc đồng bộ dữ liệu an toàn.

### Chú ý giá trị chưa biết trong plan

Plan có thể hiển thị `(known after apply)` khi giá trị chỉ xác định được trong lúc áp dụng. Giá trị chưa biết có thể ảnh hưởng đến tài nguyên phụ thuộc, policy hoặc cấu hình ứng dụng. Nếu reviewer không thể xác định chính xác tác động từ plan, cần tìm hiểu nguồn của giá trị, bổ sung kiểm tra hoặc chia thay đổi thành các bước có thể đánh giá rõ hơn.

Không nên xem giá trị unknown là lỗi mặc định. Một số giá trị như ID tài nguyên mới chỉ có sau khi tạo là bình thường. Điều quan trọng là xác định các quyết định nhạy cảm hoặc hành động phá hủy có đang phụ thuộc vào dữ liệu chưa biết hay không.

## Lần theo đồ thị phụ thuộc và tác động lan truyền

Plan cho biết hành động của Terraform đối với các đối tượng được quản lý trong phạm vi hiện tại. Để hiểu trình tự và quan hệ giữa chúng, có thể xem dependency graph:

```bash
terraform graph
```

Đồ thị giúp nhận diện tài nguyên nào phụ thuộc tài nguyên nào và thứ tự thực thi dự kiến. Tuy nhiên, nó chỉ thể hiện những quan hệ Terraform biết từ cấu hình và state. Logic bên trong script, file cục bộ, state khác, API bên ngoài hoặc quy ước vận hành có thể không xuất hiện trong graph.

Khi review, hãy lần theo các câu hỏi:

- Tài nguyên thay đổi có được nhiều workload hoặc module sử dụng không?
- Có tài nguyên phụ thuộc nào sẽ bị thay thế, đọc lại hoặc cập nhật theo không?
- Có phụ thuộc ẩn qua script, file, DNS, IAM, secret manager hoặc dịch vụ bên ngoài không?
- Có state khác hoặc nhóm khác đang tiêu thụ output của tài nguyên này không?
- Thứ tự thực thi có đủ để bảo đảm readiness, hay cần health check/waiter riêng?
- Nếu thao tác thất bại giữa chừng, tài nguyên nào có thể ở trạng thái dở dang?

Ví dụ, thay đổi CIDR hoặc route của mạng dùng chung có thể ảnh hưởng nhiều workload dù plan chỉ cập nhật một hoặc hai resource. Thay đổi role có thể ảnh hưởng mọi workload đang sử dụng role đó. Thay đổi DNS có thể tác động đến client cache và dịch vụ phụ thuộc. Reviewer cần hiểu mối quan hệ sử dụng, không chỉ quan hệ phụ thuộc mà công cụ thể hiện.

## Đánh giá theo loại tài nguyên

### Mạng và kết nối

Khi thay đổi VPC, subnet, route table, security group, firewall, load balancer hoặc DNS, hãy kiểm tra:

- Phạm vi địa chỉ và khả năng trùng CIDR.
- Luồng ingress/egress trước và sau thay đổi.
- Các subnet, workload và dịch vụ đang dùng route hoặc security group.
- Kết nối đến database, API nội bộ, endpoint riêng và hệ thống on-premises.
- DNS record, TTL, cache và thời gian lan truyền.
- Khả năng duy trì traffic trong quá trình thay đổi.

Một rule firewall bị xóa có thể làm gián đoạn nhiều dịch vụ mà không xóa bất kỳ máy chủ nào. Vì vậy, hãy xác định luồng giao tiếp nghiệp vụ bị ảnh hưởng và kiểm thử kết nối sau thay đổi.

### Danh tính và quyền truy cập

Khi thay đổi IAM role, policy, service account, trust relationship hoặc quyền của runner, hãy đánh giá:

- Chủ thể nào được cấp hoặc mất quyền?
- Quyền mới có vượt quá nhu cầu không?
- Có workload hoặc pipeline đang dùng role đó không?
- Có nguy cơ khóa nhóm vận hành khỏi quyền quản trị hoặc phục hồi không?
- Trust policy có cho phép đúng danh tính và nguồn thực thi không?
- Quyền đã được lan truyền và có thể kiểm tra bằng một thao tác thực tế chưa?

Giảm quyền có thể là thay đổi bảo mật cần thiết, nhưng nếu thu hồi quyền đang được workload sử dụng thì dịch vụ có thể ngừng hoạt động. Tăng quyền có thể làm giảm rào cản vận hành nhưng mở rộng phạm vi truy cập ngoài ý muốn. Cần kiểm tra cả hai hướng.

### Lưu trữ và dữ liệu

Với bucket, volume, database, snapshot, backup và khóa mã hóa, hãy kiểm tra:

- Có thao tác destroy hoặc replacement không?
- Dữ liệu có được giữ lại, sao lưu hoặc di chuyển không?
- Encryption key và quyền sử dụng key có thay đổi không?
- Retention, versioning, lifecycle và deletion protection có bị ảnh hưởng không?
- Có yêu cầu backup/restore test trước khi thay đổi không?
- RTO/RPO và cửa sổ phục hồi có còn đáp ứng không?

Không phê duyệt thao tác xóa hoặc thay thế tài nguyên có dữ liệu chỉ dựa trên việc plan không báo lỗi. Cần có xác nhận về backup, khả năng phục hồi và quyền sở hữu dữ liệu.

### Tính toán, nền tảng và workload

Khi thay đổi máy ảo, autoscaling group, cluster, node pool hoặc cấu hình Kubernetes, hãy kiểm tra:

- Số lượng instance/node trước và sau thay đổi.
- Tài nguyên có đủ capacity để tạo bản mới trước khi xóa bản cũ không?
- Workload có thể được reschedule và giữ trạng thái không?
- Phiên bản runtime, image, kernel hoặc API có tương thích không?
- Có yêu cầu bảo trì, drain node, rollout hoặc rollback không?
- Health check và readiness có phát hiện lỗi sau thay đổi không?

Một thay đổi capacity có thể làm tăng chi phí hoặc chạm quota. Một thay đổi cluster version có thể ảnh hưởng API deprecated và workload chưa tương thích. Cần xem cả vận hành lẫn tương thích ứng dụng.

## Xem xét tác động ngoài plan

Không phải mọi hệ quả đều được Terraform thể hiện. Một số nội dung cần được kiểm tra ngoài plan:

- Script provisioner hoặc script CI gọi CLI/API để thay đổi hệ thống khác.
- File được tạo, sửa hoặc xóa trên runner và máy chủ.
- Dịch vụ do nhóm khác hoặc nhà cung cấp bên ngoài sở hữu.
- Tài nguyên được quản lý bởi state khác hoặc công cụ khác.
- Thay đổi thủ công chưa được phản ánh trong state hoặc mã.
- Tác động nghiệp vụ như gián đoạn giao dịch, thông báo người dùng hoặc thay đổi lịch vận hành.

Để kiểm tra các phạm vi này, reviewer có thể cần đọc diff mã nguồn, script, pipeline, tài liệu kiến trúc, output của state khác, sơ đồ dịch vụ và thông tin từ nhóm sở hữu. Nếu không có bằng chứng đủ để xác định tác động, hãy ghi rõ phần chưa xác định và yêu cầu bổ sung trước khi phê duyệt.

## Đánh giá rủi ro, không chỉ đếm số resource

Rủi ro thay đổi phụ thuộc vào xác suất xảy ra sự cố và mức độ ảnh hưởng. Có thể đánh giá theo các chiều:

| Chiều đánh giá | Câu hỏi | Ví dụ tín hiệu rủi ro cao |
| --- | --- | --- |
| Mức độ ảnh hưởng | Nếu sai, dịch vụ hoặc dữ liệu nào bị ảnh hưởng? | Production, dữ liệu quan trọng, mạng dùng chung |
| Khả năng gián đoạn | Thay đổi có cần restart, replacement hoặc cutover không? | Destroy/create, thay route, đổi endpoint |
| Khả năng phục hồi | Có thể rollback hoặc khôi phục dữ liệu không? | Không có backup đã kiểm thử, thao tác không đảo ngược |
| Phạm vi quyền | Quyền được mở rộng hay thu hẹp đến đâu? | Quyền quản trị rộng, public access, trust policy thay đổi |
| Độ không chắc chắn | Có giá trị unknown hoặc phụ thuộc ngoài phạm vi không? | Output state khác chưa xác minh, script ẩn |
| Khả năng quan sát | Có phát hiện nhanh khi thay đổi gây lỗi không? | Thiếu health check, metric hoặc log |
| Tác động chi phí | Chi phí định kỳ hoặc chi phí chuyển đổi thay đổi ra sao? | Tăng node, bật dịch vụ đắt tiền, lưu trữ dài hạn |

Một ma trận đơn giản có thể xếp rủi ro theo mức thấp, trung bình hoặc cao. Quy tắc phân loại cần phù hợp với chính sách tổ chức; không nên dùng một điểm số duy nhất để thay thế đánh giá chuyên môn đối với thay đổi dữ liệu, bảo mật hoặc production.

## Dùng dữ liệu plan để hỗ trợ review

Ngoài dạng văn bản, Terraform có thể xuất plan thành JSON để công cụ kiểm tra tự động hoặc policy engine phân tích:

```bash
terraform show -json tfplan > tfplan.json
```

Trong dữ liệu JSON, `resource_changes` mô tả các thay đổi theo địa chỉ tài nguyên; trường `change.actions` thể hiện loại hành động dự kiến. Các trường `before`, `after`, `after_unknown` giúp so sánh giá trị trước/sau và nhận diện giá trị chưa xác định. `replace_paths` có thể cho biết thuộc tính nào dẫn đến replacement trong cấu trúc plan tương ứng.

Ví dụ logic kiểm tra ở mức khái niệm:

```text
Đọc plan JSON
Với mỗi resource change:
    Lấy địa chỉ và actions
    Nếu actions có delete hoặc replacement:
        Đánh dấu cần review tăng cường
    Nếu resource thuộc nhóm dữ liệu hoặc mạng dùng chung:
        Gắn owner và dependency cần xác minh
    Nếu after_unknown ảnh hưởng thuộc tính trọng yếu:
        Yêu cầu làm rõ trước approval
Tổng hợp báo cáo tác động cho reviewer
```

JSON plan có thể chứa dữ liệu nhạy cảm, kể cả giá trị được đánh dấu sensitive trong giao diện hiển thị. Hãy bảo vệ file plan và JSON plan như hiện vật nhạy cảm: giới hạn quyền đọc, tránh upload công khai, không in nội dung nhạy cảm vào log và xóa theo chính sách lưu trữ. Công cụ phân tích tự động chỉ hỗ trợ phân loại; nó không thay thế hiểu biết về kiến trúc và tác động nghiệp vụ.

## Chuẩn bị rollback và phục hồi

Trước khi phê duyệt, cần xác định cách xử lý nếu thay đổi gây lỗi. Không phải thay đổi nào cũng có thể rollback bằng cách chạy lại commit cũ.

- Với cấu hình có thể đảo ngược, xác định phiên bản mã và plan phục hồi.
- Với database hoặc tài nguyên có dữ liệu, xác định backup, snapshot, restore test và người có quyền phục hồi.
- Với thay đổi DNS hoặc traffic, xác định cách chuyển lại endpoint và thời gian cache có thể còn hiệu lực.
- Với IAM, bảo đảm còn một danh tính quản trị an toàn để khôi phục quyền.
- Với replacement, xác định liệu tài nguyên cũ còn tồn tại trong thời gian chuyển đổi và điều kiện xóa nó.
- Với thao tác không thể đảo ngược, cân nhắc migration theo giai đoạn, backup và xác nhận bổ sung.

Rollback cũng cần được kiểm thử hoặc diễn tập khi rủi ro cao. Một kế hoạch khôi phục chỉ tồn tại trên giấy mà không có quyền, dữ liệu hoặc thời gian thực hiện phù hợp thì chưa đủ.

## Quy trình review và phê duyệt

Một quy trình review có thể tổ chức theo các bước sau:

1. **Xác nhận mục tiêu:** đối chiếu yêu cầu thay đổi với diff mã và môi trường đích.
2. **Tạo plan có thể truy vết:** ghi nhận commit, workspace, provider version, đầu vào và thời điểm tạo plan.
3. **Phân loại hành động:** xác định create, update, replace, destroy, data read và giá trị unknown.
4. **Lần theo tác động:** xem dependency graph, tài nguyên dùng chung, state khác, script và dịch vụ bên ngoài.
5. **Đánh giá rủi ro:** kiểm tra bảo mật, dữ liệu, availability, chi phí, quota và khả năng phục hồi.
6. **Xác định người review:** mời owner của network, identity, data hoặc application khi tài nguyên của họ bị ảnh hưởng.
7. **Đặt điều kiện triển khai:** chọn maintenance window, canary, staged rollout, backup, health check hoặc approval bổ sung.
8. **Phê duyệt đúng hiện vật:** bảo đảm plan được áp dụng là plan đã được review; nếu mã, state hoặc đầu vào thay đổi, tạo và review plan mới.
9. **Theo dõi sau apply:** kiểm tra trạng thái tài nguyên, metric, log, kết nối và các chỉ số nghiệp vụ.
10. **Lưu bằng chứng:** giữ plan, approval, commit, kết quả apply và kiểm tra sau triển khai theo chính sách.

```mermaid
flowchart TD
    A[Pull request và yêu cầu thay đổi] --> B[Validate và tạo Terraform plan]
    B --> C[Phân loại create/update/replace/destroy]
    C --> D[Lần theo dependency và tài nguyên ngoài phạm vi]
    D --> E[Đánh giá bảo mật, dữ liệu, availability và chi phí]
    E --> F{Đủ bằng chứng và kiểm soát?}
    F -- Chưa --> G[Yêu cầu sửa hoặc bổ sung review]
    G --> B
    F -- Đủ --> H[Phê duyệt plan cụ thể]
    H --> I[Apply saved plan]
    I --> J[Health check và theo dõi]
    J --> K{Kết quả đạt?}
    K -- Không --> L[Rollback hoặc phục hồi theo runbook]
    K -- Có --> M[Lưu bằng chứng và đóng thay đổi]
```

### Phê duyệt phải gắn với đúng plan

Phê duyệt một pull request không tự động đồng nghĩa với phê duyệt mọi plan có thể được tạo sau đó. Plan có thể thay đổi khi state, biến đầu vào, provider, workspace hoặc mã nguồn thay đổi. Với quy trình production, hãy gắn approval với plan artifact cụ thể và áp dụng chính artifact đã được review.

Nếu plan không còn phù hợp hoặc Terraform từ chối áp dụng saved plan vì state đã thay đổi, cần tạo plan mới và review lại. Không bỏ qua cảnh báo stale plan hoặc chạy apply mới chỉ vì pull request trước đó đã được phê duyệt.

## Checklist trước khi phê duyệt

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Plan có đúng môi trường và state không? | Workspace, backend, account/project, region và commit |
| Hành động tạo/sửa/thay thế/xóa đã được hiểu chưa? | Plan đã lưu và phần giải thích cho từng thay đổi trọng yếu |
| Có tác động đến tài nguyên dùng chung không? | Dependency graph, service map và xác nhận owner |
| Có phụ thuộc ẩn hoặc ngoài state không? | Review script, file, state khác, API và pipeline |
| Có thay đổi quyền, public access hoặc encryption không? | Diff policy, danh tính và kiểm tra bảo mật |
| Có dữ liệu cần bảo vệ hoặc di chuyển không? | Backup, snapshot, retention và kế hoạch restore |
| Có thể gián đoạn dịch vụ không? | Maintenance window, rollout, health check và thông báo |
| Có giá trị unknown quan trọng không? | Nguồn dữ liệu và cách xác minh sau apply |
| Có thể phục hồi khi lỗi không? | Runbook, quyền phục hồi, backup đã kiểm thử |
| Người có trách nhiệm đã review chưa? | Approval và xác nhận từ owner liên quan |
| Plan được apply có đúng plan đã duyệt không? | Plan artifact, commit và trạng thái state |

Nếu một câu hỏi trọng yếu chưa có câu trả lời, reviewer nên yêu cầu thêm bằng chứng hoặc thu hẹp phạm vi thay đổi. Phê duyệt có điều kiện cần nêu rõ điều kiện, người xác nhận và thời điểm kiểm tra.

## Ví dụ: thay đổi route table dùng chung

Giả sử một pull request xóa route đến một mạng đối tác khỏi route table được nhiều subnet production sử dụng. Terraform plan chỉ hiển thị một thao tác update cho route table. Nếu chỉ đếm resource, thay đổi có vẻ nhỏ.

Review phạm vi tác động cần xác định:

- Những subnet nào gắn với route table đó?
- Ứng dụng nào trong các subnet cần kết nối đến mạng đối tác?
- Có luồng batch, backup, monitoring hoặc kết nối quản trị nào dùng route này không?
- Route có được khai báo trong một state khác hoặc được script quản lý bổ sung không?
- Việc xóa route có làm mất kết nối ngay hay có đường dự phòng?
- Có thể thử nghiệm trong staging hoặc một subnet đại diện trước không?
- Nếu phát sinh lỗi, route cũ có thể được khôi phục nhanh và đúng không?

Nếu route chỉ được sử dụng bởi một ứng dụng đã ngừng hoạt động, nhóm có thể tiến hành sau khi xác nhận owner và giám sát. Nếu nhiều dịch vụ còn sử dụng, cần phối hợp với các nhóm liên quan, có cửa sổ thay đổi và kiểm tra kết nối sau apply. Cùng một plan nhưng phạm vi tác động và mức rủi ro khác nhau tùy kiến trúc thực tế.

## Những sai lầm thường gặp

- **Chỉ nhìn số lượng resource thay đổi.** Một resource dùng chung có thể ảnh hưởng hàng chục dịch vụ.
- **Coi update in-place là không gián đoạn.** API có thể restart, thay kết nối hoặc áp dụng policy ngay lập tức.
- **Bỏ qua replacement và destroy.** Cần hiểu thuộc tính gây thay thế, thứ tự xóa/tạo và tác động dữ liệu.
- **Chỉ đọc plan mà không đọc diff mã.** Plan cho biết hành động dự kiến; diff giúp hiểu ý định và nguyên nhân thay đổi.
- **Bỏ qua giá trị unknown.** Giá trị chưa xác định có thể làm reviewer chưa đủ cơ sở đánh giá một phần tác động.
- **Cho rằng dependency graph bao gồm mọi quan hệ.** Script, file, state khác và dịch vụ ngoài có thể không được thể hiện.
- **Phê duyệt pull request thay cho plan cụ thể.** Plan mới có thể khác sau khi state hoặc đầu vào thay đổi.
- **Không có phương án phục hồi thực tế.** Backup chưa kiểm thử hoặc thiếu quyền restore không phải phương án khôi phục đáng tin cậy.
- **Bỏ qua chi phí và quota.** Tạo thêm tài nguyên hoặc bật tính năng mới có thể làm thay đổi chi phí định kỳ.
- **Không theo dõi sau apply.** Apply thành công không bảo đảm ứng dụng và luồng nghiệp vụ hoạt động bình thường.

## Bài tập tự kiểm tra

Một plan production có ba thay đổi: cập nhật policy của một IAM role dùng chung, thay thế một instance chạy dịch vụ nội bộ và xóa một rule ingress cũ. Hãy lập danh sách bằng chứng cần có trước khi phê duyệt:

1. Workload và pipeline nào đang sử dụng IAM role? Quyền nào được thêm hoặc bỏ?
2. Vì sao instance phải replacement? Dữ liệu hoặc cấu hình cục bộ nào cần giữ lại?
3. Rule ingress bị xóa có phục vụ luồng kết nối nào còn hoạt động không?
4. Có dependency hoặc tài nguyên ngoài state nào cần xác minh?
5. Có thể triển khai theo giai đoạn, dùng health check hoặc maintenance window không?
6. Nếu một trong các thay đổi gây lỗi, rollback hoặc phục hồi được thực hiện thế nào?
7. Ai cần review và approval phải gắn với plan artifact nào?

Một reviewer tốt không chỉ xác nhận plan hợp lệ về cú pháp. Họ phải hiểu thay đổi tác động đến thành phần nào, mức độ ảnh hưởng ra sao, bằng chứng nào hỗ trợ quyết định và cách phát hiện/phục hồi khi kết quả không như mong đợi. Đọc phạm vi tác động trước khi phê duyệt giúp IaC thay đổi có kiểm soát, giảm sự cố lan truyền và giữ cho hạ tầng vận hành nhất quán.
