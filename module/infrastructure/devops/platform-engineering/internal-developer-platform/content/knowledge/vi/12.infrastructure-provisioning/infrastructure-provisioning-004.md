# Xem trước thay đổi, chi phí và thao tác phá hủy trước khi áp dụng

Infrastructure provisioning trong Internal Developer Platform (IDP) cho phép developer yêu cầu database, queue, bucket, namespace, network hoặc môi trường chạy thông qua workflow tự phục vụ. Khi nền tảng chuyển yêu cầu thành thay đổi hạ tầng, một thao tác có vẻ nhỏ trong form có thể tạo nhiều resource, thay đổi quyền truy cập, phát sinh chi phí định kỳ hoặc xóa dữ liệu đang được ứng dụng sử dụng.

Vì vậy, trước khi áp dụng thay đổi, người yêu cầu và người phê duyệt cần biết hệ thống dự định làm gì, tài nguyên nào sẽ được tạo hoặc sửa, tài nguyên nào sẽ bị thay thế hay phá hủy, chi phí dự kiến thay đổi ra sao và những giả định nào còn chưa chắc chắn. Cơ chế preview/plan cung cấp một bản xem trước có cấu trúc để review và phê duyệt. Nó không phải lời cam kết rằng mọi thứ chắc chắn sẽ diễn ra đúng như dự kiến: trạng thái thực tế, giá nhà cung cấp, quota và dependency có thể thay đổi giữa lúc lập kế hoạch và lúc áp dụng.

Trong IDP, preview cần là một phần của hợp đồng provisioning. Nó giúp developer tự đánh giá tác động, giúp platform team áp dụng guardrail nhất quán và giúp người có thẩm quyền đưa ra quyết định dựa trên cùng một bản kế hoạch. Đặc biệt, các thao tác thay thế hoặc phá hủy phải được nhận diện nổi bật, giải thích được tác động và có cơ chế xác nhận tương xứng với rủi ro.

## Vì sao cần preview trước khi apply?

Một yêu cầu provisioning thường được chuyển qua nhiều lớp: API tiếp nhận, policy engine, module Infrastructure as Code (IaC), provider plugin, state store và hệ thống cloud hoặc cluster. Một thay đổi ở đầu vào có thể ảnh hưởng tới nhiều tài nguyên phụ thuộc. Ví dụ, đổi thuộc tính của database có thể khiến provider phải thay thế instance; thay thế instance có thể ảnh hưởng endpoint, kết nối, replica, backup hoặc dữ liệu.

Preview giúp trả lời các câu hỏi trước khi thay đổi được thực hiện:

- Resource nào sẽ được tạo mới, cập nhật tại chỗ, thay thế hoặc xóa?
- Thay đổi nào có thể làm gián đoạn dịch vụ hoặc mất dữ liệu?
- Có resource phụ thuộc nào bị ảnh hưởng theo dây chuyền không?
- Quyền, network rule, encryption hoặc policy nào thay đổi?
- Chi phí định kỳ và chi phí một lần thay đổi ra sao?
- Có trường nào chưa xác định được cho tới khi apply không?
- Bản plan có còn phản ánh trạng thái hiện tại khi người dùng bấm xác nhận không?
- Ai đã review và phê duyệt đúng bản plan sẽ được áp dụng?

Nếu bỏ qua bước này, developer có thể vô tình tạo resource vượt ngân sách, xóa database đang chứa dữ liệu production hoặc thay đổi firewall làm gián đoạn kết nối. Review trước apply giúp phát hiện tác động đó khi vẫn còn khả năng điều chỉnh yêu cầu.

### Phân biệt preview, approval và apply

Ba hoạt động này có mục đích khác nhau:

| Hoạt động | Mục đích | Kết quả |
| --- | --- | --- |
| Preview / Plan | Tính toán thay đổi dự kiến dựa trên input, code, state và dữ liệu provider tại thời điểm lập kế hoạch | Plan artifact, diff, cảnh báo, cost estimate và metadata |
| Review / Approval | Đánh giá tính đúng đắn, rủi ro, chi phí và thẩm quyền của thay đổi | Quyết định approve, reject hoặc yêu cầu chỉnh sửa |
| Apply | Thực thi đúng kế hoạch đã được chấp thuận theo policy | Resource thực tế, kết quả từng bước, state mới và audit record |

Một plan được tạo thành công không có nghĩa thay đổi đã được phê duyệt. Một approval cũng không nên được hiểu là quyền apply vô thời hạn. Approval cần gắn với đúng plan, đúng phạm vi resource, đúng môi trường và thời hạn hiệu lực.

## Luồng preview trong IDP

Một workflow phổ biến bắt đầu khi developer chọn capability và khai báo cấu hình mong muốn. Nền tảng xác thực người yêu cầu, kiểm tra policy, tạo plan, ước tính chi phí và trình bày tác động. Sau khi review, hệ thống kiểm tra lại tính hợp lệ của plan rồi mới apply.

```mermaid
flowchart TD
    A[Developer gửi yêu cầu provisioning] --> B[Xác thực identity và scope]
    B --> C[Validate input, quota và policy]
    C --> D[Tạo IaC plan]
    D --> E[Phân tích diff và dependency]
    E --> F[Ước tính chi phí]
    F --> G[Kiểm tra destructive action và guardrail]
    G --> H[Hiển thị preview cho developer]
    H --> I{Review và approval}
    I -->|Từ chối hoặc cần sửa| J[Điều chỉnh request]
    J --> D
    I -->|Chấp thuận| K[Kiểm tra plan còn hợp lệ]
    K --> L{Plan còn fresh?}
    L -->|Không| D
    L -->|Có| M[Apply đúng plan đã duyệt]
    M --> N[Đối soát state và ghi audit]
```

Preview nên xuất hiện trước khi hệ thống tạo side effect. Một số provider cần đọc API hoặc tạo dữ liệu tạm để lập plan; những thao tác đó phải được giới hạn, ghi nhận và không được vô tình tạo resource tính phí mà không thông báo.

## Nội dung cần có trong một bản plan

Một bản plan hữu ích phải vừa đủ chi tiết cho reviewer kỹ thuật, vừa đủ dễ hiểu cho developer và người quản lý ngân sách. Không nên chỉ hiển thị raw output của công cụ IaC.

### Tóm tắt thay đổi

Tóm tắt nên cho biết:

- project, environment và người yêu cầu;
- operation và capability đang được thực hiện;
- thời điểm tạo plan và thời hạn hiệu lực;
- số resource sẽ tạo, cập nhật, thay thế và xóa;
- resource quan trọng bị ảnh hưởng;
- ước tính chi phí trước và sau;
- policy check, warning và approval cần thiết;
- plan ID, fingerprint hoặc digest để liên kết với approval.

Ví dụ summary:

| Hạng mục | Dự kiến |
| --- | ---: |
| Tạo mới | 2 resource |
| Cập nhật tại chỗ | 1 resource |
| Thay thế | 1 resource |
| Phá hủy | 1 resource |
| Chi phí định kỳ trước | 180 USD/tháng |
| Chi phí định kỳ sau | 246 USD/tháng |
| Chênh lệch ước tính | +66 USD/tháng |
| Cảnh báo | 1 thay thế có thể gây gián đoạn; 1 thao tác xóa cần kiểm tra dữ liệu |

Các con số trên chỉ minh họa cách trình bày. Trong thực tế, cost estimate phải chỉ rõ currency, khoảng thời gian, giả định sử dụng, vùng triển khai, discount và những thành phần chưa tính được.

### Diff theo từng resource

Developer cần biết thay đổi nào gắn với resource nào và vì sao. Một diff nên thể hiện:

- định danh resource và loại resource;
- action dự kiến: create, update, replace, destroy hoặc no-op;
- thuộc tính thay đổi trước và sau;
- nguyên nhân provider hoặc IaC engine yêu cầu replacement;
- dependency liên quan;
- mức độ ảnh hưởng và cảnh báo;
- liên kết tới tài liệu hoặc runbook phù hợp.

Không nên chỉ hiển thị số lượng tổng. Hai plan cùng có một resource bị xóa nhưng mức độ rủi ro có thể rất khác: xóa một namespace thử nghiệm rỗng và xóa database production không thể được trình bày như nhau.

## Hiểu các loại thay đổi của IaC

Các công cụ IaC thường biểu diễn thay đổi theo action. Cú pháp cụ thể tùy công cụ, nhưng các khái niệm cơ bản tương tự nhau.

| Action | Ý nghĩa | Tác động cần xem xét |
| --- | --- | --- |
| Create (`+`) | Tạo resource mới | Chi phí mới, quota, network exposure, identity và dependency |
| Update in-place (`~`) | Sửa thuộc tính mà không thay resource identity | Có thể gây restart, thay đổi behavior hoặc gián đoạn ngắn |
| Replace (`-/+` hoặc tương đương) | Xóa resource cũ và tạo resource mới hoặc ngược lại theo chiến lược provider | Downtime, thay đổi endpoint/ID, mất dữ liệu hoặc cần migration |
| Destroy (`-`) | Xóa resource | Mất dữ liệu, dependency đứt, giải phóng IP hoặc ảnh hưởng ứng dụng |
| No-op | Không có thay đổi cần áp dụng | Có thể xác nhận trạng thái đã hội tụ |
| Read / Unknown | Đọc dữ liệu hoặc giá trị chưa xác định tại thời điểm plan | Kết quả cuối cùng có thể phụ thuộc vào apply hoặc provider |

Trong một số công cụ, ký hiệu replacement thể hiện cả thao tác xóa và tạo; thứ tự cụ thể phụ thuộc chiến lược và provider. Reviewer cần xem chi tiết action, không suy luận chỉ từ một ký hiệu.

### Vì sao một update có thể trở thành replacement?

Một thuộc tính có thể không sửa được tại chỗ theo API của provider. Ví dụ, đổi một thuộc tính định danh, vùng triển khai hoặc loại storage có thể yêu cầu tạo resource mới. IaC engine sẽ thể hiện việc thay thế dù người dùng chỉ sửa một trường trong form.

Do đó, giao diện nên giải thích “vì sao phải thay thế” và “điều gì sẽ xảy ra với resource cũ”. Nếu không có lý do rõ ràng, plan cần được xem xét trước khi apply. Không nên tự động phê duyệt replacement chỉ vì số lượng field thay đổi ít.

### Theo dõi dependency và tác động dây chuyền

Resource thường liên kết với nhau. Xóa một network, IAM role hoặc database có thể ảnh hưởng nhiều service. Plan nên thể hiện dependency trực tiếp và, với thay đổi quan trọng, dependency bắc cầu có thể bị tác động.

Ví dụ:

```mermaid
flowchart TD
    APP[ledger-api] --> DB[(ledger-db)]
    APP --> SECRET[database-secret]
    APP --> SG[database-security-group]
    DB --> SUBNET[private-subnet]
    SG --> VPC[payments-vpc]
    SUBNET --> VPC
    VPC --> ROUTE[route-table]
```

Nếu plan thay thế `payments-vpc`, tác động không dừng ở một resource mạng. Database subnet, route, security group và ứng dụng có thể cần thay đổi hoặc gián đoạn. Với resource có dependency rộng, preview nên hiển thị danh sách consumer và owner bị ảnh hưởng, đồng thời yêu cầu phối hợp theo policy.

## Nhận diện thao tác phá hủy và thay thế

Thao tác phá hủy là phần cần được làm rõ nhất trong preview. Người dùng phải phân biệt việc xóa resource khỏi IaC state với việc xóa resource thực tế ở provider, cũng như phân biệt resource có thể tạo lại với dữ liệu không thể khôi phục.

### Phân loại mức độ tác động

Có thể phân loại theo tác động kết hợp với criticality và data classification:

| Mức tác động | Ví dụ | Kiểm soát gợi ý |
| --- | --- | --- |
| Thấp | Xóa namespace development rỗng hoặc resource tạm | Owner review, kiểm tra không có workload đang chạy |
| Trung bình | Thay thế load balancer hoặc cache có thể tái tạo | Hiển thị downtime, dependency và rollback plan |
| Cao | Thay database production, xóa bucket có dữ liệu hoặc thay đổi network boundary | Approval của owner, backup/recovery evidence, change window và xác nhận tác động |
| Rất cao | Xóa dữ liệu quan trọng, khóa mã hóa hoặc resource dùng chung nhiều hệ thống | Quy trình đặc biệt, separation of duties và phê duyệt của control owner theo policy |

Đây là phân loại tham khảo. Tổ chức cần ánh xạ vào policy thực tế, không dùng nhãn màu thay cho quyết định có thẩm quyền.

### Các câu hỏi bắt buộc trước khi destroy

Trước khi cho phép xóa hoặc thay thế resource quan trọng, cần xác minh:

- resource có đúng environment, project và owner không;
- có service hoặc consumer nào còn phụ thuộc không;
- resource có chứa dữ liệu hay state không thể tái tạo không;
- backup gần nhất có hợp lệ và đã kiểm tra restore chưa;
- có retention, legal hold hoặc yêu cầu lưu trữ nào không;
- endpoint, IP, key hoặc identity có bị thay đổi không;
- ứng dụng có cần migration hoặc cutover không;
- có downtime, maintenance window hoặc rollback plan không;
- người phê duyệt có đúng thẩm quyền và đã xem đúng plan không.

Một hộp thoại “Bạn có chắc chắn?” không đủ cho thao tác phá hủy. Xác nhận cần nêu resource cụ thể, môi trường, dữ liệu hoặc consumer bị ảnh hưởng và hậu quả nếu tiếp tục.

### Delete, replace và detach không giống nhau

Các thao tác có vẻ tương tự nhưng semantics khác nhau:

- **Destroy:** xóa resource khỏi provider và thường xóa nó khỏi state.
- **Replace:** tạo resource mới và loại bỏ resource cũ theo trình tự được plan xác định.
- **Detach / forget:** ngừng quản lý resource trong state nhưng resource thực tế có thể vẫn tồn tại.
- **Retain:** giữ resource cũ trong quá trình chuyển đổi hoặc sau khi thay thế.
- **Decommission:** quy trình rộng hơn gồm ngừng traffic, lưu dữ liệu, thu hồi quyền, xóa resource và cập nhật catalog.

Preview phải cho biết operation thực sự là gì. Nếu chỉ detach resource khỏi state, giao diện không được mô tả như thể resource đã bị xóa khỏi cloud. Ngược lại, nếu provider sẽ xóa dữ liệu, không được dùng từ “remove from configuration” để che khuất tác động đó.

## Ước tính chi phí trước khi áp dụng

Cost estimate giúp developer và owner hiểu tác động tài chính của thay đổi. Một estimate tốt thể hiện chi phí hiện tại, chi phí dự kiến sau apply, chênh lệch và các giả định. Nó cũng chỉ ra những thành phần không thể ước tính chính xác.

### Thành phần chi phí

Chi phí hạ tầng có thể bao gồm:

- compute theo loại instance, số replica, thời gian chạy và autoscaling;
- storage theo dung lượng, IOPS, throughput, snapshot và backup;
- network theo data transfer, NAT, load balancer, IP và kết nối liên vùng;
- managed services theo request, throughput, capacity unit hoặc số operation;
- license, support plan và chi phí control plane;
- logging, metrics, tracing và retention;
- chi phí một lần như migration, snapshot hoặc data transfer khi chuyển vùng.

Cost estimate cần tính theo mô hình sử dụng thực tế. Một database có phí instance cố định và phí storage tăng theo dung lượng; một queue có thể tính theo request hoặc throughput; egress có thể thay đổi đáng kể theo traffic. Chỉ nhân đơn giá với số resource có thể bỏ sót các thành phần này.

### Trình bày before/after và delta

Ví dụ bảng cost preview:

| Hạng mục | Hiện tại/tháng | Sau apply/tháng | Chênh lệch |
| --- | ---: | ---: | ---: |
| Database compute | 90 USD | 140 USD | +50 USD |
| Database storage | 25 USD | 32 USD | +7 USD |
| Backup storage | 10 USD | 14 USD | +4 USD |
| Network | 20 USD | 25 USD | +5 USD |
| Observability | 15 USD | 20 USD | +5 USD |
| **Tổng ước tính** | **160 USD** | **231 USD** | **+71 USD** |

Các số liệu chỉ minh họa. Trong hệ thống thực, cần nêu rõ:

- currency và vùng giá;
- chu kỳ tính, chẳng hạn theo giờ hoặc tháng;
- giả định utilization và thời gian chạy;
- discount, committed use hoặc enterprise agreement có được tính không;
- chi phí data transfer và request có dựa trên dự báo hay chưa;
- chi phí một lần có tách khỏi chi phí định kỳ không;
- estimate có bao gồm thuế, support và chi phí dùng chung không.

Không nên trình bày một con số duy nhất với độ chính xác giả tạo. Nếu utilization chưa biết, có thể hiển thị khoảng thấp/cơ sở/cao và ghi rõ giả định. Với resource mới chưa có lịch sử, estimate có thể dựa trên profile chuẩn và cần được cập nhật sau khi workload hoạt động.

### Cost estimate không phải hóa đơn

Giá thực tế có thể thay đổi do traffic, autoscaling, storage growth, data egress, request volume, region, discount và bảng giá provider. Vì vậy, preview nên ghi thời điểm lấy bảng giá và mức độ tin cậy của estimate.

Sau khi apply, IDP cần so sánh estimate với usage/billing thực tế. Sai lệch lớn có thể cho thấy giả định không phù hợp, resource sizing sai hoặc thiếu cost component. Dữ liệu này giúp cải thiện profile và estimate cho lần yêu cầu tiếp theo.

### Phát hiện ngân sách và quota

Preview nên đối chiếu cost delta với:

- budget của project hoặc team;
- quota của loại resource và environment;
- giới hạn concurrency hoặc capacity;
- cost center và owner;
- policy về resource class hoặc region;
- ngưỡng yêu cầu approval.

Nếu chi phí dự kiến vượt budget, hệ thống cần giải thích phần vượt, chỉ ra lựa chọn thay thế hoặc yêu cầu approval đúng thẩm quyền. Không nên âm thầm hạ cấu hình hoặc bỏ qua resource để làm plan có vẻ nằm trong ngân sách.

## Policy và guardrail trong giai đoạn plan

Policy nên được đánh giá trước apply và kết quả cần xuất hiện trong preview. Một số policy có thể chặn request; một số yêu cầu approval; một số tạo cảnh báo hoặc đề xuất cấu hình tốt hơn.

Ví dụ các guardrail:

- cấm public access cho storage chứa dữ liệu nội bộ;
- bắt buộc encryption at rest và in transit;
- giới hạn region theo data residency;
- yêu cầu backup policy cho database production;
- không cho xóa resource có legal hold;
- yêu cầu owner và cost center hợp lệ;
- giới hạn instance class theo environment;
- bắt buộc tag quản trị và audit;
- giới hạn thay đổi IAM hoặc network rule.

Một kết quả policy nên phân biệt `PASS`, `WARN`, `REQUIRES_APPROVAL` và `DENY`. Thông báo cần có policy ID hoặc tên quy tắc, lý do và remediation có thể thực hiện. Không tiết lộ chi tiết policy nhạy cảm cho người không có quyền.

```mermaid
flowchart TD
    P[Plan được tạo] --> V[Policy evaluation]
    V --> A{Kết quả}
    A -->|PASS| R[Cho phép review tiếp]
    A -->|WARN| W[Hiển thị cảnh báo và tác động]
    A -->|REQUIRES_APPROVAL| H[Chuyển đúng approver]
    A -->|DENY| D[Chặn apply và nêu remediation]
    H --> X{Approval hợp lệ?}
    X -->|Có| R
    X -->|Không| D
    R --> F[Freshness check trước apply]
```

Policy đánh giá trên plan có thể phát hiện tác động mà request ban đầu không thể hiện. Ví dụ, request chỉ tăng dung lượng database nhưng plan provider yêu cầu thay thế instance. Policy có thể yêu cầu approval vì replacement gây gián đoạn, dù request không có trường “delete”.

## Bảo đảm plan được review chính là plan được apply

Một rủi ro quan trọng là plan thay đổi sau khi được review. Nếu người dùng chỉnh input, module IaC, provider version hoặc state trong lúc chờ approval, plan cũ có thể không còn đúng. Hệ thống phải ràng buộc approval với một artifact bất biến và xác minh lại trước apply.

### Plan artifact cần có định danh và fingerprint

Plan artifact có thể lưu:

- `plan_id` và digest/fingerprint;
- request ID và requester identity;
- project, environment và resource scope;
- source revision của IaC/module/template;
- provider/plugin version;
- state version hoặc serial được đọc khi plan;
- policy bundle version và kết quả evaluation;
- cost catalog timestamp và giả định estimate;
- thời điểm tạo, expiry và trạng thái;
- diff, warning, destructive action và dependency summary.

Plan cần được lưu an toàn. Raw plan có thể chứa giá trị nhạy cảm như tên resource, endpoint hoặc dữ liệu cấu hình. Cần phân quyền đọc, mã hóa khi lưu và loại bỏ secret khỏi preview. Không nên đưa raw plan vào URL công khai hoặc log không kiểm soát.

### Approval gắn với đúng fingerprint

Khi approver chấp thuận, hệ thống lưu:

- plan ID và fingerprint;
- principal phê duyệt;
- phạm vi được phê duyệt;
- thời điểm và thời hạn;
- policy/approval rule đã áp dụng;
- điều kiện bổ sung như maintenance window hoặc backup evidence.

Nếu bất kỳ thành phần nào làm thay đổi semantics của plan, approval cũ phải bị vô hiệu hóa hoặc yêu cầu review lại. Không được áp dụng một plan mới chỉ vì nó xuất phát từ cùng request ID.

### Kiểm tra freshness và state drift

Một plan có thể trở nên stale khi:

- resource bị thay đổi ngoài IaC;
- một workflow khác đã apply vào cùng state;
- state serial/version thay đổi;
- provider hoặc module version thay đổi;
- policy hoặc quota thay đổi;
- plan hết hạn;
- giá provider hoặc cost catalog thay đổi đáng kể.

Trước apply, hệ thống cần kiểm tra plan expiry, state version, lock, source revision, provider version và policy. Nếu điều kiện không còn khớp, hãy tạo plan mới và yêu cầu review lại khi diff hoặc risk thay đổi.

State lock giúp ngăn hai workflow cùng ghi state một cách xung đột, nhưng không tự ngăn thay đổi ngoài băng (out-of-band) từ console hoặc công cụ khác. Có thể cần refresh/plan lại để phát hiện drift. Với thao tác nhạy cảm, freshness window nên ngắn và có revalidation ngay trước apply.

## Approval theo rủi ro và separation of duties

Không phải mọi plan đều cần cùng một cấp phê duyệt. Tạo một bucket development trong quota có thể được tự động phê duyệt; xóa database production cần người có thẩm quyền xem tác động và xác nhận bằng chứng backup.

### Ví dụ ma trận approval

| Tình huống | Approval gợi ý | Bằng chứng cần xem |
| --- | --- | --- |
| Tạo resource development trong profile chuẩn | Policy tự động hoặc owner team | Quota, cost estimate, policy pass |
| Tăng capacity trong budget | Owner team hoặc cost owner theo ngưỡng | Cost delta, quota và utilization |
| Thay thế load balancer staging | Service owner | Dependency, endpoint change và rollout plan |
| Thay database production | Service owner và approver theo policy | Backup/restore, downtime, migration, rollback và cost |
| Xóa storage có dữ liệu | Data owner và control owner theo policy | Retention, legal hold, backup và xác nhận resource |
| Thay đổi IAM hoặc network boundary | Security/control owner | Principal, permission delta, egress/ingress và blast radius |

Ma trận cần được cấu hình trong policy của tổ chức. Người tạo request không nên tự phê duyệt thay đổi có separation-of-duties requirement. Nếu một người giữ nhiều vai trò, hệ thống cần kiểm tra xung đột quyền thay vì chỉ dựa trên tên nhóm.

### Nội dung approver cần thấy

Trang approval nên tóm tắt:

1. Ai yêu cầu và vì sao?
2. Project, environment và resource nào bị tác động?
3. Có create/update/replace/destroy nào?
4. Chi phí tăng/giảm và giả định ra sao?
5. Policy check nào pass, warn, deny hoặc cần approval?
6. Có downtime, data loss hoặc dependency impact nào?
7. Backup, rollback và recovery evidence ở đâu?
8. Plan fingerprint nào đang được phê duyệt và khi nào hết hạn?

Approval phải có thể audit. Không dùng một nút “Approve” chung không có thông tin về tác động hoặc không liên kết tới plan cụ thể.

## Áp dụng an toàn sau khi được duyệt

Sau khi approval hợp lệ, apply service cần xác minh lại plan và thực thi bằng identity có quyền tối thiểu. Workflow nên ghi nhận từng bước, tránh tạo side effect ngoài phạm vi plan và xử lý lỗi một cách có thể phục hồi.

### State lock và concurrency control

Khi nhiều yêu cầu cùng thay đổi một state hoặc resource, cần cơ chế khóa hoặc concurrency control. Với IaC state, lock giúp một lần apply ghi state tại một thời điểm. Lock phải có owner, thời gian tạo, timeout và cơ chế xử lý lock bị bỏ lại khi worker chết.

Không nên tự ý force-unlock chỉ để làm workflow chạy tiếp. Trước khi giải phóng lock, cần xác minh không có apply đang hoạt động và kiểm tra state backend. Việc phá lock sai thời điểm có thể làm state hỏng hoặc ghi đè kết quả.

### Apply đúng plan đã review

Nếu công cụ IaC hỗ trợ saved plan, hãy lưu plan artifact và apply chính artifact đó thay vì chạy lại lệnh plan/apply theo trạng thái mới mà không review. Điều này giúp gắn approval với diff cụ thể. Tuy nhiên, saved plan không loại bỏ mọi thay đổi ngoài băng; vẫn cần freshness checks, provider semantics và kiểm tra lỗi khi apply.

Workflow có thể theo trình tự:

1. Xác thực approval và fingerprint.
2. Kiểm tra plan chưa hết hạn.
3. Lấy state lock phù hợp.
4. Kiểm tra state version và điều kiện freshness.
5. Xác minh policy, quota và maintenance window.
6. Thực thi saved plan với workload identity có scope giới hạn.
7. Ghi output, state version và kết quả từng resource.
8. Đối soát resource thực tế và cập nhật catalog.
9. Nhả lock và ghi audit event.

Nếu apply thất bại giữa chừng, không giả định mọi resource đã rollback tự động. Một số provider API có side effect không thể đảo ngược. Workflow cần đối soát state thực tế, xác định resource đã tạo hoặc thay đổi và lập kế hoạch tiếp tục hoặc khôi phục.

## Thiết kế preview cho developer

Preview nên trình bày theo nhiều lớp để phục vụ cả người dùng phổ thông và reviewer kỹ thuật.

### Tóm tắt trước, chi tiết khi cần

Trang preview có thể có các khu vực:

- **Summary:** số resource create/update/replace/destroy và cost delta.
- **Impact:** environment, service consumer, dependency và downtime.
- **Destructive actions:** danh sách resource có nguy cơ mất dữ liệu hoặc cần migration.
- **Policy:** pass/warn/approval/deny cùng remediation.
- **Cost details:** breakdown theo resource, chu kỳ và giả định.
- **Plan details:** diff kỹ thuật và raw attributes dành cho reviewer có quyền.
- **Approval history:** ai đã review, quyết định nào và plan fingerprint.

Các thao tác phá hủy cần hiển thị rõ resource name, environment, action và hậu quả. Không chỉ dùng màu đỏ; phải có nhãn và văn bản mô tả. Nếu cần xác nhận bổ sung, yêu cầu người dùng nhập định danh resource hoặc lý do theo policy thay vì một cú click vô tình.

### Ví dụ preview minh họa

```text
Provisioning plan: plan-8c21
Project: payments
Environment: production
Requested by: team:payments-platform
Expires: 2026-12-01T11:00:00+07:00

Resource changes
  +  database-replica       create
  ~  database-primary       update in-place
  -/+ database-storage      replace (provider requires replacement)
  -  legacy-snapshot        destroy

Cost estimate
  Current:  420 USD/month
  Planned:  515 USD/month
  Delta:    +95 USD/month

Impact
  - Primary database may restart during update.
  - Storage replacement requires data migration.
  - Legacy snapshot deletion is irreversible after retention window.

Policy
  PASS: encryption and private network
  WARN: monthly budget utilization will reach 88%
  APPROVAL REQUIRED: production database replacement
  DENY: none

Approval: pending service owner and data owner
Plan fingerprint: sha256:...
```

Đây là ví dụ giao diện, không phải kết quả thực của provider. Trong sản phẩm, mỗi dòng resource cần liên kết tới diff và dependency chi tiết; các thông báo chi phí cần chỉ rõ giả định.

## API cho plan, review và apply

Một API self-service có thể biểu diễn plan như một resource có vòng đời riêng:

```http
POST /v1/provisioning/plans
```

Request ví dụ:

```json
{
  "project": "payments",
  "environment": "production",
  "operation": "update-database-profile",
  "parameters": {
    "database": "ledger-db",
    "instance_profile": "db-standard-large"
  },
  "reason": "Increase capacity for forecast transaction growth"
}
```

Response:

```json
{
  "plan_id": "plan-8c21",
  "status": "READY_FOR_REVIEW",
  "summary": {
    "create": 1,
    "update": 1,
    "replace": 1,
    "destroy": 0
  },
  "cost_delta": {
    "currency": "USD",
    "monthly": 95
  },
  "expires_at": "2026-12-01T11:00:00+07:00",
  "fingerprint": "sha256:..."
}
```

Các endpoint tiếp theo có thể là:

| Endpoint | Mục đích |
| --- | --- |
| `GET /v1/provisioning/plans/{plan_id}` | Đọc summary, diff và trạng thái plan theo quyền |
| `GET /v1/provisioning/plans/{plan_id}/cost` | Đọc cost breakdown và assumptions |
| `POST /v1/provisioning/plans/{plan_id}/approvals` | Ghi quyết định review theo policy |
| `POST /v1/provisioning/plans/{plan_id}/apply` | Yêu cầu apply plan đã được duyệt |
| `POST /v1/provisioning/plans/{plan_id}/cancel` | Hủy plan chưa apply |
| `GET /v1/provisioning/operations/{operation_id}` | Theo dõi tiến trình apply và kết quả |

API apply phải kiểm tra fingerprint, approval, expiry, requester scope và policy hiện hành. Không cho phép client gửi lại một diff tùy ý rồi yêu cầu backend thực thi. Server phải lấy plan artifact đã lưu, kiểm tra tính toàn vẹn và thực thi bằng identity phù hợp.

## Bảo vệ dữ liệu trong plan và state

Plan và IaC state có thể chứa dữ liệu nhạy cảm như password, endpoint nội bộ, account ID, secret reference và cấu hình network. Dù công cụ đánh dấu một thuộc tính là sensitive, giá trị đó vẫn có thể tồn tại trong artifact hoặc state.

Các biện pháp cần có:

- mã hóa plan artifact và state khi lưu, dùng kênh truyền bảo mật;
- RBAC/ABAC để chỉ người có quyền xem resource tương ứng;
- redaction secret và dữ liệu không cần thiết khỏi diff, log và notification;
- retention có giới hạn cho plan đã hết hạn hoặc đã apply;
- audit cho việc đọc, download, approve và apply plan;
- workload identity riêng cho planner và applier, với quyền tối thiểu;
- không dùng raw plan làm artifact chia sẻ công khai;
- không đưa credential dài hạn vào request hoặc output.

Plan viewer cần kiểm tra quyền trên từng resource. Một approver có thể được quyền xem summary chi phí nhưng không có quyền đọc cấu hình secret hoặc dữ liệu nhạy cảm. Việc hiển thị diff cũng cần tôn trọng data classification.

## Quan sát và audit vòng đời plan

Để vận hành tin cậy, cần theo dõi từ lúc request được gửi tới khi apply và đối soát hoàn tất.

Các event nên ghi nhận:

- `plan.requested`, `plan.created`, `plan.expired`, `plan.rejected`;
- `plan.reviewed`, `plan.approved`, `plan.approval_revoked`;
- `plan.stale_detected`, `plan.replanned`;
- `apply.started`, `apply.resource_succeeded`, `apply.resource_failed`;
- `apply.completed`, `apply.partial_failure`, `apply.reconciled`.

Event nên có plan ID, request ID, project, environment, principal, channel, fingerprint, state version, timestamp và correlation ID. Không ghi secret hoặc toàn bộ payload nhạy cảm vào audit event.

Metric hữu ích:

| Chỉ số | Mục đích |
| --- | --- |
| Plan generation time | Đo thời gian tạo preview |
| Plan-to-apply conversion | Hiểu tỷ lệ plan được chấp thuận và áp dụng |
| Stale plan rate | Đo mức độ plan hết hạn hoặc state thay đổi trước apply |
| Destructive action count | Theo dõi số lượng thao tác phá hủy theo environment và owner |
| Approval lead time | Phát hiện điểm nghẽn review |
| Cost estimate variance | So sánh estimate với billing/usage thực tế |
| Apply failure rate | Đánh giá độ tin cậy của provisioning |
| Unplanned drift rate | Phát hiện thay đổi ngoài workflow được quản lý |
| Policy denial rate | Xác định yêu cầu không phù hợp hoặc policy khó hiểu |

Không nên tối ưu để giảm approval lead time bằng cách bỏ qua review cần thiết. Hãy phân biệt thời gian chờ do thiếu thông tin, thiếu approver và kiểm soát rủi ro thực sự.

## Ví dụ end-to-end: nâng cấp database production

Một team `payments-platform` muốn tăng capacity cho `ledger-db` vì dự báo transaction tăng. Developer mở IDP, chọn database profile lớn hơn và gửi request kèm lý do.

1. **Tiếp nhận:** API xác thực requester, project, environment và quyền thay đổi database.
2. **Validation:** schema, quota, budget và policy được kiểm tra. Request thiếu owner hoặc cost center sẽ bị trả lại trước khi plan.
3. **Plan:** IaC engine đọc state và provider, tính diff. Plan cho thấy primary instance có thể update tại chỗ, storage class cần replacement và một snapshot cũ được đề xuất xóa.
4. **Cost:** cost estimator tính chi phí compute, storage, backup và network; hiển thị delta cùng giả định utilization.
5. **Impact:** dependency graph xác định `ledger-api` và một reporting service sử dụng database. Giao diện cảnh báo về endpoint, downtime và migration.
6. **Policy:** encryption và private network pass; budget utilization vượt ngưỡng cảnh báo; replacement production yêu cầu approval của service owner và data owner.
7. **Review:** approver kiểm tra backup gần nhất, kết quả restore test, migration plan, maintenance window, rollback và fingerprint.
8. **Freshness check:** trước apply, workflow xác minh state version, provider version, policy và expiry. Nếu state đã thay đổi, plan bị đánh dấu stale và phải tạo lại.
9. **Apply:** applier dùng workload identity giới hạn, lấy state lock và áp dụng đúng saved plan đã duyệt.
10. **Reconcile:** hệ thống kiểm tra resource thực tế, cập nhật catalog, lưu state version và ghi audit. Nếu apply chỉ hoàn thành một phần, workflow ghi rõ resource nào đã thay đổi và yêu cầu xử lý tiếp.

Trong ví dụ này, người dùng nhìn thấy tác động trước khi thay đổi xảy ra. Approval dựa trên diff và chi phí cụ thể; workflow không thể âm thầm thay một plan khác sau khi được duyệt.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ hiển thị raw IaC output | Developer khó hiểu tác động thực tế | Tóm tắt theo resource, action, cost và impact |
| Không phân biệt update và replacement | Người dùng không nhận ra nguy cơ downtime hoặc data loss | Giải thích replacement reason và hậu quả |
| Cost estimate chỉ có một con số | Người duyệt không biết giả định và độ tin cậy | Hiển thị breakdown, currency, period và assumptions |
| Approval không gắn với plan fingerprint | Có thể apply thay đổi khác với nội dung đã duyệt | Phê duyệt artifact bất biến và kiểm tra hash |
| Plan có thể dùng vô thời hạn | State hoặc policy thay đổi khiến preview lỗi thời | Đặt expiry và freshness checks |
| Cho phép hai apply đồng thời lên cùng state | State conflict hoặc resource drift | State lock, concurrency control và reconciliation |
| Hộp thoại xác nhận chung cho mọi destroy | Không thể hiện mức độ rủi ro khác nhau | Approval theo criticality, data classification và blast radius |
| Không kiểm tra backup trước khi xóa dữ liệu | Khó hoặc không thể phục hồi | Yêu cầu backup/restore evidence theo policy |
| Coi apply thất bại là không có side effect | Resource có thể đã được tạo hoặc thay đổi một phần | Đối soát provider và lưu kết quả từng resource |
| Đưa secret vào plan output hoặc log | Lộ thông tin xác thực | Redaction, access control và retention |
| Bỏ qua thay đổi ngoài IaC | Saved plan có thể không phản ánh thực tế | Detect drift và re-plan khi state thay đổi |
| Tính cost delta nhưng không so budget | Có thể tạo resource vượt khả năng chi trả | Budget/quota policy và approval threshold |

## Checklist trước khi cho phép apply

Trước khi apply một plan provisioning, hệ thống và người review nên xác nhận:

- request có requester, owner, project và environment hợp lệ;
- plan artifact có ID, fingerprint, source revision, provider version và thời hạn;
- diff thể hiện rõ create, update, replace, destroy và dependency;
- destructive action được phân loại theo criticality và data classification;
- cost estimate có before/after, delta, currency, period và assumptions;
- quota, budget và policy đã được đánh giá;
- warning, deny và approval requirement được hiển thị rõ;
- approval gắn với đúng fingerprint và principal có thẩm quyền;
- backup, restore, migration, maintenance window và rollback được xác minh khi cần;
- plan còn fresh, state version hợp lệ và state lock được kiểm soát;
- applier dùng identity có quyền tối thiểu và chỉ apply plan đã duyệt;
- kết quả apply được đối soát, ghi audit và cập nhật catalog;
- partial failure có quy trình reconciliation và hướng xử lý an toàn.

Preview có giá trị khi nó giúp người dùng hiểu tác động trước khi cấp phát hoặc thay đổi hạ tầng. Một IDP đáng tin cậy trình bày rõ diff theo resource, chi phí cùng giả định, dependency, policy và thao tác phá hủy; gắn approval với đúng plan; kiểm tra freshness trước apply; và ghi nhận kết quả sau khi thực thi. Nhờ đó, developer có thể tự phục vụ với hiểu biết tốt hơn, còn tổ chức giữ được khả năng kiểm soát chi phí, dữ liệu và rủi ro vận hành.
