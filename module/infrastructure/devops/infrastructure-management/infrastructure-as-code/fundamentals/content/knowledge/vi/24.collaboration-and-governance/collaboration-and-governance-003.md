# Phạm vi ảnh hưởng và cách chia đợt thay đổi

Một thay đổi IaC có thể tác động đến nhiều tài nguyên và dịch vụ hơn những gì thể hiện trong một pull request. Sửa một module mạng dùng chung có thể ảnh hưởng đến nhiều VPC, workload và nhóm vận hành. Thay đổi IAM role có thể làm gián đoạn nhiều ứng dụng đang dùng cùng danh tính. Cập nhật một module database có thể ảnh hưởng đến dữ liệu, kết nối và lịch bảo trì của nhiều môi trường.

Trước khi triển khai, nhóm cần xác định **phạm vi ảnh hưởng (blast radius)** và chia thay đổi thành những đợt có thể kiểm soát. Một đợt thay đổi tốt có phạm vi rõ, dependency đã được hiểu, owner đã đồng ý, có tiêu chí thành công và có điều kiện dừng. Nếu đợt đầu phát hiện vấn đề, nhóm có thể dừng trước khi lỗi lan sang phần còn lại.

Bài viết trình bày cách phân tích phạm vi ảnh hưởng, lập thứ tự thay đổi, chia rollout thành canary và các wave, phối hợp giữa các nhóm, kiểm soát thay đổi song song và chuẩn bị rollback hoặc forward-fix.

## 1. Phạm vi ảnh hưởng và blast radius

Blast radius là phạm vi tài nguyên, dịch vụ, người dùng và nhóm có thể bị ảnh hưởng khi một thay đổi gặp lỗi. Phạm vi này không chỉ gồm resource được sửa trực tiếp. Nó còn gồm các thành phần phụ thuộc, consumer dùng chung, luồng mạng, danh tính, dữ liệu và quy trình vận hành liên quan.

Ví dụ, một pull request chỉ sửa module security group có thể ảnh hưởng đến:

- Tất cả workload dùng security group đó.
- Load balancer hoặc database cần các rule đang được thay đổi.
- Các môi trường dùng chung module version.
- Nhóm ứng dụng chịu trách nhiệm kiểm thử kết nối.
- Nhóm bảo mật phê duyệt thay đổi ingress hoặc egress.
- Người dùng cuối nếu kết nối bị gián đoạn.

Vì vậy, không thể đo phạm vi chỉ bằng số dòng diff hoặc số resource trong plan. Cần hiểu quan hệ giữa resource và dịch vụ.

### Các chiều cần xem xét

| Chiều ảnh hưởng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tài nguyên | Những resource nào bị tạo, sửa, thay thế hoặc xóa? | Subnet, IAM role, database |
| Phụ thuộc | Thành phần nào cần resource này để hoạt động? | API phụ thuộc database |
| Môi trường | Thay đổi áp dụng ở dev, staging hay production? | Module dùng chung cho ba môi trường |
| Người dùng | Ai có thể bị ảnh hưởng? | Khách hàng, nhóm nội bộ |
| Dữ liệu | Có thể mất, thay đổi hoặc lộ dữ liệu không? | Database, bucket, secret |
| Bảo mật | Có thay đổi quyền hoặc ranh giới mạng không? | IAM policy, firewall |
| Vận hành | Alert, backup, runbook hoặc quy trình trực bị ảnh hưởng không? | Đổi endpoint monitoring |
| Tổ chức | Nhóm nào cần review hoặc phối hợp? | Platform, App, Security, Data |

Một thay đổi có thể có số lượng resource nhỏ nhưng blast radius lớn. Ví dụ sửa một IAM policy gắn với role dùng chung có thể ảnh hưởng hàng chục workload.

## 2. Xác định tài nguyên thay đổi trực tiếp và gián tiếp

Bắt đầu bằng việc đọc plan và xác định chính xác hành động Terraform dự kiến.

Các nhóm hành động thường gặp:

- Create: tạo resource mới.
- Update in-place: cập nhật resource tại chỗ.
- Replace: hủy và tạo lại resource theo vòng đời provider.
- Destroy: xóa resource.
- Read: đọc dữ liệu hoặc data source.
- Import: liên kết resource hiện hữu với state.

Cần chú ý các thao tác replace và destroy, nhưng update in-place cũng có thể gây tác động lớn nếu thay đổi route, policy, listener hoặc cấu hình database.

Ví dụ, một thay đổi chỉ cập nhật route table có thể làm mất đường đi đến nhiều subnet. Một thay đổi IAM policy có thể không thay resource nào nhưng thay đổi quyền của nhiều principal.

### Đọc plan theo nhóm hành động

Trước khi phê duyệt, phân loại các resource trong plan:

| Nhóm | Điều cần xác minh |
|---|---|
| Resource mới | Có tạo đúng account, region, network và owner không? |
| Resource cập nhật | Thuộc tính nào thay đổi và consumer nào phụ thuộc? |
| Resource replace | Có downtime, mất IP, mất kết nối hoặc thay đổi định danh không? |
| Resource destroy | Có dữ liệu, dependency hoặc consumer còn hoạt động không? |
| Data source | Có đọc đúng resource và môi trường không? |
| Import | Có đúng resource ID, state và quyền sở hữu không? |

Đừng chỉ đọc phần summary. Cần xem diff thuộc tính của các resource quan trọng và đối chiếu với dependency graph.

## 3. Lập dependency graph và change graph

Dependency graph mô tả quan hệ giữa các thành phần. Change graph bổ sung thông tin về những thành phần bị tác động bởi một thay đổi cụ thể.

Ví dụ một ứng dụng:

~~~mermaid
flowchart TD
    DNS["DNS zone / record"] --> LB["Load balancer"]
    LB --> APP["Application"]
    APP --> DB["Database"]
    APP --> CACHE["Cache"]
    APP --> SECRET["Secret manager"]
    APP --> QUEUE["Message queue"]
    NET["VPC / Subnets / Routes"] --> LB
    NET --> APP
    NET --> DB
    IAM["Runtime IAM role"] --> APP
    IAM --> SECRET
    OBS["Logging / Metrics"] --> APP
~~~

Nếu thay đổi VPC hoặc route table, phạm vi có thể bao gồm LB, app, database và các dịch vụ nội bộ. Nếu thay đổi runtime IAM role, phạm vi gồm ứng dụng và những API mà role được phép gọi.

### Nguồn dữ liệu để dựng graph

Có thể kết hợp:

- Terraform resource references và module inputs/outputs.
- State list và state show.
- Plan JSON hoặc plan summary đã được bảo vệ.
- Cloud resource graph và API.
- Network flow, route table và security policy.
- IAM trust relationship và policy attachment.
- Service catalog, ownership registry và tài liệu kiến trúc.
- Monitoring dependency và alert routing.

Terraform graph có thể hỗ trợ nhìn dependency trong cấu hình:

~~~bash
terraform graph
~~~

Có thể chuyển đầu ra sang công cụ hiển thị Graphviz nếu môi trường có cài đặt phù hợp. Đồ thị Terraform thể hiện dependency trong cấu hình và không tự động thay thế sơ đồ quan hệ vận hành đầy đủ. Các quan hệ do DNS, quyền, hệ thống ngoài Terraform hoặc quy trình tổ chức tạo ra cần được bổ sung.

## 4. Xác định owner và consumer bị ảnh hưởng

Một resource dùng chung có thể có owner quản lý vòng đời và nhiều consumer phụ thuộc. Trước khi thay đổi, cần xác định cả hai nhóm.

| Vai trò | Trách nhiệm |
|---|---|
| Resource owner | Duy trì cấu hình, bảo mật và vòng đời resource |
| Service owner | Xác nhận tác động đến chức năng dịch vụ |
| Consumer team | Kiểm tra tương thích và readiness của workload |
| Platform/IaC team | Điều phối module, state, plan và rollout |
| Security owner | Review IAM, network boundary và policy |
| Operations/SRE | Xác nhận monitoring, runbook và khả năng phục hồi |
| Change approver | Xác nhận rủi ro và điều kiện triển khai |

Ví dụ, Platform team sở hữu module VPC nhưng các nhóm ứng dụng là consumer. Platform chịu trách nhiệm về module và hạ tầng nền; từng nhóm ứng dụng cần xác nhận route, DNS và kết nối của workload.

Không nên giả định một người approve pull request có thể đại diện cho tất cả consumer. Thay đổi có blast radius rộng cần review từ owner của các dịch vụ chịu ảnh hưởng.

## 5. Đánh giá rủi ro trước khi chia đợt

Đánh giá rủi ro giúp chọn kích thước và thứ tự rollout. Một mô hình đơn giản có thể xem xét:

- Mức độ nghiêm trọng nếu thay đổi thất bại.
- Số lượng và mức quan trọng của consumer.
- Khả năng phát hiện lỗi.
- Khả năng rollback hoặc phục hồi.
- Tính mới của module, provider hoặc mẫu triển khai.
- Mức độ thay đổi quyền, mạng và dữ liệu.
- Mức độ phụ thuộc vào dịch vụ bên ngoài.

Có thể dùng ma trận định tính:

| Rủi ro | Blast radius | Khả năng phục hồi | Cách rollout |
|---|---|---|---|
| Thấp | Một workload không trọng yếu | Dễ | Một đợt nhỏ |
| Trung bình | Một dịch vụ hoặc một môi trường | Có thể rollback rõ | Canary rồi mở rộng |
| Cao | Nhiều dịch vụ hoặc shared infrastructure | Khó hoặc cần phối hợp | Nhiều wave, approval và soak time |
| Rất cao | Production trọng yếu, dữ liệu hoặc security boundary | Khó đảo ngược | Pilot riêng, change window, owner cấp cao và kế hoạch phục hồi chi tiết |

Đây là khung tham khảo. Tổ chức cần điều chỉnh theo phân loại dịch vụ, SLA, RTO/RPO và quy trình change management.

### Dấu hiệu cần chia nhỏ hơn

- Có thao tác replace hoặc destroy.
- Thay đổi IAM, encryption, network boundary hoặc DNS dùng chung.
- Nhiều nhóm consumer chưa được xác nhận.
- Có dữ liệu hoặc trạng thái không thể tái tạo.
- Rollback chưa được thử nghiệm.
- Module hoặc provider vừa thay đổi lớn.
- Chưa có test tự động cho hành vi quan trọng.

## 6. Chia thay đổi theo ranh giới hợp lý

Một đợt thay đổi nên có phạm vi đủ nhỏ để hiểu và đủ lớn để tạo ra một kết quả có ý nghĩa. Có thể chia theo nhiều ranh giới:

### Theo môi trường

Thứ tự phổ biến là development, staging rồi production. Mỗi môi trường cung cấp bằng chứng trước khi mở rộng.

### Theo workload hoặc domain

Chia theo ứng dụng, nhóm tài nguyên hoặc miền nghiệp vụ. Cách này hữu ích khi nhiều dịch vụ dùng chung nền tảng nhưng có lịch phát hành khác nhau.

### Theo vùng hoặc cụm

Với hệ thống đa region hoặc nhiều cluster, triển khai từng vùng/cụm giúp giới hạn sự cố trong một phần hệ thống.

### Theo lớp hạ tầng

Chia theo network, identity, compute, data và observability. Cách này phù hợp khi dependency giữa các lớp đã rõ và có thể xác minh từng lớp.

### Theo loại rủi ro

Tách thay đổi dễ đảo ngược khỏi thay đổi có thể gây mất dữ liệu hoặc thay thế resource. Không gộp thay đổi database destructive với cập nhật tag nhỏ trong cùng một lần apply chỉ vì chúng nằm trong một module.

| Ranh giới chia | Khi phù hợp | Điều cần lưu ý |
|---|---|---|
| Environment | Môi trường có cấu hình và approval riêng | Không để dev và prod dùng chung state |
| Workload/domain | Consumer có owner riêng | Cần theo dõi dependency dùng chung |
| Region/cluster | Hệ thống phân tán nhiều vùng | Kiểm tra failover và traffic routing |
| Layer | Thay đổi network, IAM, compute tách biệt | Có thể cần nhiều lần triển khai theo dependency |
| Risk class | Thay đổi có mức tác động khác nhau | Giữ các thay đổi liên quan trong cùng change record khi cần |

Không chia một thay đổi theo cách làm mất tính nguyên tử cần thiết. Nếu hai resource phải thay đổi cùng nhau để hệ thống hoạt động, cần triển khai chúng trong một đợt hoặc có cơ chế chuyển tiếp tương thích.

## 7. Thiết kế canary và rollout theo wave

Canary là triển khai thay đổi cho một phạm vi nhỏ đại diện trước khi mở rộng. Wave là nhóm triển khai kế tiếp theo thứ tự đã định.

Ví dụ với module dùng chung:

- Canary: một môi trường test hoặc một workload ít rủi ro.
- Wave 1: một nhóm staging có consumer đại diện.
- Wave 2: một phần production có blast radius giới hạn.
- Wave 3: các workload production còn lại.

~~~mermaid
flowchart TD
    PREP["Review, plan và test trước triển khai"] --> CANARY["Canary: một workload / môi trường"]
    CANARY --> CHECK1{"Health, error rate và policy đạt?"}
    CHECK1 -- "Không" --> STOP["Dừng rollout, điều tra và phục hồi"]
    CHECK1 -- "Có" --> W1["Wave 1: nhóm consumer nhỏ"]
    W1 --> CHECK2{"Tiêu chí wave 1 đạt?"}
    CHECK2 -- "Không" --> STOP
    CHECK2 -- "Có" --> W2["Wave 2: phạm vi production tiếp theo"]
    W2 --> CHECK3{"Tiêu chí wave 2 đạt?"}
    CHECK3 -- "Không" --> STOP
    CHECK3 -- "Có" --> ALL["Mở rộng phần còn lại"]
    ALL --> VERIFY["Xác minh cuối và đóng change"]
~~~

### Chọn canary đại diện

Canary nên có dependency và traffic đủ đại diện để phát hiện vấn đề, nhưng blast radius đủ nhỏ để có thể xử lý. Canary quá đơn giản có thể không phát hiện lỗi chỉ xuất hiện ở workload phức tạp. Canary quá lớn có thể làm mất lợi ích giới hạn phạm vi.

### Xác định soak time

Sau mỗi wave, dành một khoảng theo dõi để phát hiện lỗi trễ. Soak time phụ thuộc loại dịch vụ và cách lỗi biểu hiện. Thay đổi route có thể cần kiểm tra traffic và flow log; thay đổi database có thể cần theo dõi connection, latency và replication; thay đổi IAM có thể cần quan sát denied request trong các luồng thực tế.

Không mở wave tiếp theo chỉ vì apply kết thúc thành công. Cần chờ các chỉ số và test bắt buộc đạt.

## 8. Đặt tiêu chí tiếp tục, dừng và quay lui

Mỗi wave cần có điều kiện go/no-go được xác định trước.

Ví dụ:

| Nhóm kiểm tra | Điều kiện tiếp tục | Điều kiện dừng |
|---|---|---|
| Availability | Health check đạt ngưỡng | Target unhealthy hoặc endpoint mất kết nối |
| Error rate | Không tăng vượt ngưỡng đã định | Lỗi 5xx tăng đáng kể |
| Latency | Trong SLO hoặc ngưỡng change | Latency vượt ngưỡng |
| Security | Không phát hiện quyền hoặc exposure ngoài dự kiến | Public access hoặc privilege bất thường |
| Data | Không có dấu hiệu mất hoặc sai dữ liệu | Replication lag, corruption hoặc write failure |
| Operations | Alert, log và dashboard hoạt động | Không quan sát được trạng thái sau change |

Ngưỡng cụ thể cần lấy từ SLO, baseline và chính sách dịch vụ. Không nên đặt một con số tùy ý giống nhau cho mọi hệ thống.

### Dừng rollout

Khi một tiêu chí dừng bị vi phạm:

1. Không bắt đầu wave tiếp theo.
2. Giữ lại plan, apply log và bằng chứng.
3. Xác định phạm vi đã thay đổi.
4. Thông báo owner và incident/change coordinator.
5. Quyết định rollback, forward-fix hoặc containment.
6. Chỉ tiếp tục khi có đánh giá mới và approval phù hợp.

Dừng rollout không nhất thiết có nghĩa rollback ngay. Có thể cần giữ nguyên trạng thái để tránh làm mất dữ liệu hoặc mở rộng lỗi, sau đó chọn phương án phục hồi an toàn.

## 9. Giữ các thay đổi tương thích giữa các wave

Một số thay đổi cần được triển khai theo trình tự để các phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.

Ví dụ đổi endpoint database hoặc secret path:

1. Tạo endpoint hoặc secret mới.
2. Cấp quyền cho workload sử dụng endpoint mới.
3. Cập nhật một canary để đọc endpoint mới.
4. Xác minh kết nối và hành vi.
5. Mở rộng sang các consumer còn lại.
6. Theo dõi không còn consumer dùng endpoint cũ.
7. Chỉ sau đó mới gỡ endpoint hoặc quyền cũ.

Đây là mô hình expand-and-contract. Giai đoạn expand bổ sung thành phần mới trong khi giữ tương thích; giai đoạn contract loại bỏ thành phần cũ sau khi consumer đã chuyển.

Không xóa ngay resource cũ trong cùng wave tạo resource mới nếu consumer chưa kịp chuyển. Với database schema, cần xem xét backward compatibility và kế hoạch migration riêng.

## 10. Quản lý state và concurrency giữa các đợt

Chia wave không có nghĩa các pipeline có thể ghi cùng state đồng thời. Terraform state là ranh giới quản lý quan trọng; thao tác ghi đồng thời có thể gây lock conflict hoặc trạng thái khó dự đoán.

Nguyên tắc:

- Một state chỉ có một luồng apply tại một thời điểm.
- Dùng backend locking được hỗ trợ.
- Giới hạn concurrency theo backend key/workspace.
- Không chạy plan/apply từ hai pipeline độc lập trên cùng state mà không điều phối.
- Tạo plan mới nếu state hoặc input thay đổi sau khi plan được tạo.
- Không tái sử dụng plan cũ sau một thay đổi state không tương thích.
- Phân tách state theo ownership và lifecycle, không chỉ để tăng tốc pipeline.

Nếu hai wave tác động đến hai state độc lập, có thể chạy song song sau khi xác minh dependency. Nếu chúng cùng thay đổi một resource hoặc cùng phụ thuộc vào state dùng chung, cần tuần tự hóa.

Ví dụ sơ đồ điều phối:

~~~mermaid
flowchart TD
    A["Wave A: state network"] --> LOCKA["Lock state network"]
    B["Wave B: state application"] --> CHECK{"Có phụ thuộc network?"}
    LOCKA --> APPLYA["Apply network"]
    APPLYA --> UNLOCKA["Hoàn tất và unlock"]
    UNLOCKA --> CHECK
    CHECK -- "Có" --> PLANB["Tạo plan mới cho application"]
    CHECK -- "Không" --> PARALLEL["Cho phép chạy song song nếu độc lập"]
    PLANB --> APPLYB["Apply application"]
~~~

Concurrency control trong CI/CD nên được cấu hình theo state key hoặc môi trường. Chỉ dùng một nhóm concurrency chung cho toàn repository có thể làm chậm các thay đổi độc lập; không có kiểm soát lại có thể gây xung đột.

## 11. Tách plan và apply theo từng phạm vi

Một plan tổng hợp có thể bao gồm nhiều resource và nhiều loại thay đổi. Khi blast radius lớn, cân nhắc tách root configuration hoặc pipeline theo ownership boundary để review và triển khai độc lập.

Không nên tách state chỉ vì một plan dài. Tách state cần dựa trên vòng đời, ownership, dependency và khả năng vận hành. Nếu tách không đúng, nhóm có thể tạo ra dependency xuyên state phức tạp hoặc mất khả năng quản lý quan hệ resource.

Trước khi chia plan, kiểm tra:

- Resource nào phải thay đổi cùng nhau?
- Có dependency bắt buộc theo thứ tự không?
- Có output hoặc remote state reference giữa các root không?
- Ai sở hữu từng state?
- Có resource dùng chung cần một owner duy nhất không?
- Nếu một phần thất bại, các phần còn lại có hoạt động an toàn không?

Mỗi phạm vi plan cần có commit, biến, backend, workspace và approval rõ. Bằng chứng của một plan không được dùng để phê duyệt phạm vi khác.

## 12. Phối hợp review và phê duyệt thay đổi

Review cần phản ánh blast radius, không chỉ xem code style.

Pull request có thể yêu cầu các loại review khác nhau:

| Thay đổi | Reviewer phù hợp |
|---|---|
| Module dùng chung | Module owner và consumer đại diện |
| Network route/firewall | Network owner và security |
| IAM role/policy | IAM/security owner và service owner |
| Database/storage | Data owner và application owner |
| Backend/state layout | IaC/platform owner |
| Monitoring/alert | Operations/SRE |
| Production wave | Change approver hoặc release manager |

Một approval cần xác nhận:

- Phạm vi tài nguyên và consumer đã được nhận diện.
- Plan khớp với nội dung pull request.
- Rủi ro và tác động đã được mô tả.
- Test và tiêu chí go/no-go đã sẵn sàng.
- Owner của các thành phần phụ thuộc đã được thông báo.
- Phương án dừng và phục hồi có thể thực hiện.
- Thời gian triển khai phù hợp với change window.

Approval không nên là một checkbox hình thức. Người duyệt cần có đủ thông tin để đánh giá hành động cụ thể trong plan.

## 13. Quản lý thay đổi khẩn cấp và ngoại lệ

Trong incident, có thể cần thay đổi nhanh hơn quy trình thông thường. Quy trình break-glass cần có:

- Điều kiện kích hoạt.
- Người được phép sử dụng.
- Danh tính đặc biệt và thời hạn.
- Audit log.
- Người phê duyệt hoặc người được thông báo.
- Cách ghi nhận thay đổi ngoài IaC.
- Hạn chót cập nhật mã hoặc hoàn nguyên.

Sau khi ổn định dịch vụ, mọi thay đổi khẩn cấp cần được đối chiếu với IaC. Nếu thay đổi được giữ lại, cập nhật mã qua pull request và review. Nếu chỉ là workaround tạm thời, ghi nhận owner và thời hạn rồi lên kế hoạch gỡ bỏ.

Ngoại lệ không được để tồn tại vô thời hạn. Cần ghi rõ resource, thuộc tính, môi trường, lý do, biện pháp bù trừ, owner và ngày xem xét lại.

## 14. Chuẩn bị rollback và forward-fix theo từng wave

Mỗi wave cần biết cách xử lý nếu test thất bại.

Rollback có thể phù hợp khi phiên bản trước tương thích với state và dữ liệu hiện tại. Forward-fix phù hợp khi thay đổi đã tạo ra trạng thái mới không thể đảo ngược an toàn hoặc sửa tại chỗ ít rủi ro hơn.

Trước rollout, ghi rõ:

- Resource nào có thể replace hoặc destroy.
- Có dữ liệu hoặc schema migration không.
- Backup/restore point.
- Cách khôi phục endpoint, route và permission.
- Phiên bản module và commit trước đó.
- Điều kiện kích hoạt rollback.
- Người quyết định và người thực hiện.
- Test cần chạy sau phục hồi.

Với IaC, không chỉ checkout commit cũ rồi apply. Phải tạo plan mới từ state hiện tại, đọc toàn bộ thao tác và xác minh tác động. State có thể đã thay đổi sau wave trước.

Nếu một wave thất bại, không tự động rollback tất cả các wave đã thành công. Đánh giá dependency và khả năng tương thích; có thể chỉ cần dừng phần chưa triển khai và forward-fix phạm vi bị ảnh hưởng.

## 15. Ví dụ: chia đợt thay đổi module mạng dùng chung

Giả sử một module network được cập nhật để thay đổi quy tắc egress. Module đang được dùng bởi nhiều môi trường và nhiều workload.

### Bước 1: Phân tích phạm vi

Lập danh sách:

- Root configuration dùng module.
- VPC/subnet/security group bị tác động.
- Workload kết nối đến database, API và external service.
- DNS, proxy hoặc NAT dependency.
- Owner của từng workload.
- Luồng traffic cần allow và deny.

### Bước 2: Chuẩn bị test

Tạo test matrix:

| Test | Kết quả mong đợi |
|---|---|
| App đến database qua port được cấp | Allow |
| App đến secret endpoint | Allow |
| App đến destination không được phép | Deny |
| DNS lookup cho dependency | Thành công |
| Health endpoint của app | Thành công |
| Flow log không có denied traffic ngoài dự kiến | Không có |

### Bước 3: Rollout

- Canary trên một workload test.
- Wave 1 trên staging.
- Wave 2 trên một workload production ít rủi ro.
- Wave 3 trên các workload production còn lại theo owner approval.

Sau mỗi wave, theo dõi error rate, connection failure, latency, flow log và alert.

### Bước 4: Điều kiện dừng

Dừng nếu có một trong các tình huống:

- App không kết nối được database.
- DNS hoặc external dependency bị mất.
- Denied traffic tăng bất thường.
- Health check hoặc SLO vượt ngưỡng.
- Có workload không nằm trong inventory bị ảnh hưởng.

### Bước 5: Đóng thay đổi

Khi tất cả wave đạt, lưu plan/apply evidence, cập nhật module version, thông báo owner và đóng change record.

## 16. Theo dõi và truyền thông trong rollout

Truyền thông cần diễn ra trước, trong và sau mỗi wave.

Trước rollout:

- Thông báo phạm vi, thời gian và dịch vụ liên quan.
- Chia sẻ tiêu chí go/no-go.
- Xác nhận owner và người trực.
- Ghi rõ hành động có thể gây downtime.
- Đảm bảo dashboard và kênh incident hoạt động.

Trong rollout:

- Ghi thời điểm bắt đầu và kết thúc từng wave.
- Theo dõi metrics và test result.
- Cập nhật trạng thái go/no-go.
- Báo ngay khi có điều kiện dừng.
- Không bắt đầu wave tiếp theo khi chưa có kết luận.

Sau rollout:

- Xác nhận các consumer đã hoạt động.
- Thông báo kết quả và known issue.
- Cập nhật tài liệu, inventory và dependency map.
- Lưu bằng chứng và action item còn lại.

Một change record nên liên kết pull request, plan, pipeline run, approval, test artifact và incident record nếu có.

## 17. Những lỗi thường gặp khi chia đợt thay đổi

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Đánh giá blast radius theo số dòng code | Bỏ sót consumer và dependency gián tiếp | Dùng dependency graph và ownership inventory |
| Gộp nhiều thay đổi không liên quan | Khó xác định nguyên nhân khi thất bại | Chia theo lifecycle và risk boundary |
| Canary quá nhỏ, không đại diện | Không phát hiện lỗi ở workload thật | Chọn canary có dependency và traffic đại diện |
| Mở wave mới ngay sau apply | Bỏ qua lỗi trễ hoặc propagation | Đặt soak time và tiêu chí health |
| Không có điều kiện dừng | Rollout tiếp tục khi đã có tín hiệu lỗi | Định nghĩa go/no-go trước change |
| Nhiều pipeline ghi cùng state | Lock conflict hoặc state race | Concurrency control theo state |
| Tách state chỉ để chạy nhanh | Dependency xuyên state phức tạp | Tách theo ownership và lifecycle |
| Không thông báo consumer | Đội ứng dụng phát hiện thay đổi quá muộn | Review và thông báo owner liên quan |
| Rollback không xem state mới | Có thể gây replace hoặc destroy ngoài ý muốn | Tạo plan mới và review từ state hiện tại |
| Không ghi nhận emergency change | Drift và thiếu audit | Break-glass record và follow-up PR |
| Không theo dõi sau rollout | Lỗi chỉ xuất hiện dưới tải thật | Soak period, metrics và synthetic test |
| Không lưu bằng chứng theo wave | Khó truy vết phạm vi đã triển khai | Gắn wave ID với plan, run và test artifact |

## Danh sách kiểm tra trước khi triển khai thay đổi theo đợt

- [ ] Đã xác định resource thay đổi trực tiếp và gián tiếp.
- [ ] Đã lập dependency graph và change graph.
- [ ] Đã xác định owner, consumer và nhóm cần review.
- [ ] Đã đánh giá tác động đến môi trường, người dùng, dữ liệu, bảo mật và vận hành.
- [ ] Đã phân loại create, update, replace, destroy và import.
- [ ] Đã chọn ranh giới chia theo environment, workload, region, layer hoặc risk.
- [ ] Canary đại diện và có blast radius nhỏ.
- [ ] Mỗi wave có test, soak time và tiêu chí go/no-go.
- [ ] Đã xác định điều kiện dừng và người có quyền dừng rollout.
- [ ] Pipeline có concurrency control theo state/backend.
- [ ] Các thay đổi phụ thuộc được triển khai theo thứ tự tương thích.
- [ ] Consumer và operator đã được thông báo.
- [ ] Approval phản ánh đúng phạm vi và rủi ro.
- [ ] Rollback hoặc forward-fix đã được đánh giá từ state hiện tại.
- [ ] Có backup và kế hoạch phục hồi cho dữ liệu nhạy cảm.
- [ ] Plan, apply log và test evidence được liên kết với từng wave.
- [ ] Chỉ mở rộng rollout khi wave trước đạt tiêu chí.

Phạm vi ảnh hưởng cần được hiểu trước khi chọn cách triển khai. Dependency graph và ownership giúp biết ai và thành phần nào có thể bị tác động; risk assessment xác định kích thước đợt; canary và wave giới hạn hậu quả; concurrency control và tiêu chí dừng giữ rollout trong tầm kiểm soát. Khi mỗi đợt có bằng chứng, owner và phương án phục hồi rõ ràng, nhóm có thể triển khai thay đổi IaC trên hạ tầng dùng chung một cách có phối hợp và dễ kiểm soát hơn.
