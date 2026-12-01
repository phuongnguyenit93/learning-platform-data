# Hiển thị quyền, chi phí dự kiến và phạm vi tác động trước thao tác

## 1. Tại sao phải cho developer biết tác động trước khi bấm xác nhận?

Một **Internal Developer Platform (IDP)** giúp developer tự tạo dịch vụ, yêu cầu database, mở môi trường thử nghiệm, cấp quyền truy cập hoặc triển khai một phiên bản ứng dụng. Khả năng tự phục vụ chỉ thực sự hữu ích khi người dùng **hiểu được quyết định mà mình sắp thực hiện**, thay vì chỉ thấy nút **Create**, **Deploy** hay **Apply**.

Xét ba trường hợp:

- Developer tạo môi trường preview và không biết tài nguyên ấy sẽ tiếp tục phát sinh chi phí sau khi pull request đóng.
- Developer tăng số replica production nhưng không biết thay đổi sẽ ảnh hưởng đến quota, số lượng pod đang chạy và ngân sách của đội.
- Developer đề nghị cho một ứng dụng đọc dữ liệu nhưng không nhận ra quyền được yêu cầu có phạm vi toàn bộ namespace, rộng hơn nhu cầu.

Cả ba yêu cầu đều có thể hợp lệ theo schema. Vấn đề nằm ở **thông tin ra quyết định**: người dùng chưa nhìn thấy quyền, chi phí hoặc phạm vi tác động trước khi hành động xảy ra.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** để lập trình viên tự khởi tạo dịch vụ, cấp tài nguyên và triển khai qua *golden paths*, sử dụng service catalog, template, self-service API và các chính sách bảo vệ (*guardrails*). Vì vậy, giao diện tự phục vụ cần cung cấp một **bản xem trước có thể giải thích** (*pre-action preview*) cho các thao tác có tác động.

Bản xem trước tốt trả lời năm câu hỏi:

1. **Tôi đang yêu cầu điều gì?** Đối tượng, hành động, môi trường và những tham số thay đổi.
2. **Tôi có quyền làm việc đó không?** Danh tính, phạm vi quyền, điều kiện chính sách và phê duyệt cần thiết.
3. **Nó có thể tốn bao nhiêu?** Chi phí gia tăng, chi phí tổng thể dự kiến, thời hạn, giả định và độ bất định.
4. **Nó có thể ảnh hưởng đến đâu?** Dịch vụ, dữ liệu, người dùng, hạ tầng, phụ thuộc, tính sẵn sàng và khả năng phục hồi.
5. **Điều gì xảy ra sau khi tôi xác nhận?** Tạo operation trực tiếp, mở PR, chờ approval hay triển khai; khi nào mới được xem là hoàn tất.

**Quan trọng:** "xem trước" là thông tin hỗ trợ quyết định tại một thời điểm. Kết quả plan có thể thay đổi khi quota, giá, policy, danh tính hoặc trạng thái hạ tầng thay đổi. Backend vẫn phải kiểm tra lại ở thời điểm áp dụng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết kế bản xem trước thể hiện **quyền hiệu lực**, **ước tính chi phí có giả định** và **phạm vi tác động**.
- Phân biệt **ý định người dùng**, **kế hoạch dự kiến**, **quyết định policy** và **trạng thái thực sau khi áp dụng**.
- Kết hợp role/attribute-based authorization, quota, budget, approval và policy-as-code với giao diện dễ hiểu.
- Trình bày cùng một quyết định trên portal, CLI, API và Git/PR.
- Thiết kế kiểm soát thay đổi, lưu audit và đo trải nghiệm mà không tạo cảm giác an toàn giả.

## 2. Một thao tác tự phục vụ có những ranh giới nào?

Một yêu cầu "tạo database" có thể phải đi qua danh tính developer, quyền trên service, policy môi trường, quota, budget và hệ thống cấp phát. Để không trộn lẫn các trách nhiệm, nên định nghĩa:

| Khái niệm | Câu hỏi được giải quyết | Ví dụ |
| --- | --- | --- |
| **Intent** | User muốn đạt kết quả gì? | "Tạo database cho `orders-api` ở staging" |
| **Context** | Thao tác tác động vào đâu? | Service, team, environment, dữ liệu, region |
| **Desired change** | Trạng thái mong muốn khác hiện tại thế nào? | Từ chưa có database sang một database `standard` |
| **Authorization** | Actor có được làm thao tác này không? | Developer có quyền yêu cầu tài nguyên trên service của team |
| **Policy decision** | Thao tác có phù hợp guardrail không? | Được cấp trong quota, network private, dữ liệu internal |
| **Approval** | Cần một chủ thể khác đồng ý không? | Production cần review từ service owner |
| **Cost estimate** | Chi phí dự kiến và mức độ tin cậy là gì? | Phần tăng thêm trong 24 giờ, chưa tính lưu lượng thực |
| **Impact analysis** | Tài nguyên, dependency và người dùng nào bị ảnh hưởng? | Database mới, secret reference, IAM binding, pipeline |
| **Execution plan** | Workflow sẽ thực hiện các bước gì? | Tạo DB → secret reference → binding → kiểm tra |
| **Observed result** | Hệ thống thực tế đã làm gì? | DB READY, binding hoàn tất, test kết nối đạt |

Không nên gộp các kết quả trên thành một trạng thái **PASS** duy nhất. Một yêu cầu có thể:

- Được người dùng đề nghị hợp lệ nhưng cần reviewer chấp thuận;
- Đúng policy nhưng vượt ngân sách khuyến nghị;
- Có ước tính chi phí rõ nhưng không thể dự báo downtime;
- Đã được phê duyệt song vẫn có khả năng provisioning thất bại.

Bản xem trước phải mô tả **cụ thể điều nào đã kiểm tra, điều nào chưa chắc chắn và điều nào đòi hỏi hành động tiếp theo**.

## 3. Thiết kế thứ tự thông tin theo quyết định của người dùng

Thứ tự trình bày ảnh hưởng đến chất lượng quyết định. Với một thao tác thông thường, đề xuất bố cục theo thứ tự:

1. **Bạn sắp làm gì:** hành động, service, environment, tóm tắt phần thay đổi.
2. **Khả năng thực hiện:** có quyền, không có quyền, cần review hoặc đang chờ kiểm tra.
3. **Tác động quan trọng:** downtime, mất dữ liệu, mở rộng quyền, tác động production, phụ thuộc bị ảnh hưởng.
4. **Chi phí và quota:** mức tăng, đơn vị, khoảng thời gian, cảnh báo ngân sách.
5. **Chi tiết kế hoạch:** tài nguyên tạo/sửa/xóa, manifest/plan diff, policy checks và giả định.
6. **Bước xác nhận:** hành động sẽ bắt đầu ngay hay tạo PR; liên kết xem trạng thái sau đó.

Đối với thao tác rủi ro cao, **cảnh báo quan trọng phải ở vùng nhìn thấy trước xác nhận**, không nằm sâu trong phần mở rộng "Advanced".

### Tóm tắt mẫu

Ví dụ minh họa cho thao tác tăng tài nguyên của một dịch vụ:

| Thông tin | Nội dung người dùng cần thấy |
| --- | --- |
| Thao tác | **Tăng replicas** của `team-commerce/orders-api`: từ **2** lên **3** |
| Môi trường | **Production** |
| Danh tính | Đang gửi yêu cầu dưới quyền `team-commerce/developer` |
| Quyền | Có quyền **đề nghị thay đổi**, cần **review** để áp dụng |
| Tác động | Ảnh hưởng workload production; rollout có thể thay đổi số pod đang chạy |
| Chi phí tăng thêm | **Khoảng +36,50 USD/tháng**, theo giả định giá minh họa ở mục sau |
| Hạn mức | Sau thay đổi còn 2 CPU quota trong ví dụ |
| Tiếp theo | **Tạo PR**; chỉ deploy sau review và required checks |

Không được viết "Đã triển khai" trong bản xem trước. Nếu hành động chính chỉ tạo PR, nhãn nút nên là **Tạo yêu cầu thay đổi** hoặc **Tạo pull request**, không phải **Áp dụng production ngay**.

## 4. Hiển thị quyền: ai có thể làm gì, trên đối tượng nào?

Một lỗi thiết kế phổ biến là chỉ cho thấy nút khả dụng/không khả dụng mà không giải thích. User cần biết **quyền hiệu lực đối với thao tác cụ thể**, không cần đọc toàn bộ ACL hay policy của tổ chức.

### 4.1. Phân biệt danh tính, vai trò và quyền hiệu lực

- **Actor:** con người, CI workload hoặc dịch vụ tự động đang gửi yêu cầu.
- **Role/group:** nhóm quyền được cấp qua IAM, RBAC hoặc IdP.
- **Resource scope:** service, namespace, project, cluster, environment, loại dữ liệu.
- **Action:** create, read, update, deploy, rotate, decommission hoặc grant-access.
- **Context/condition:** môi trường production, thời gian, tài khoản, phân loại dữ liệu, tag, giới hạn quota.
- **Effective decision:** được làm, bị từ chối hoặc được đề nghị nhưng cần review.

Một người có role "developer" không có nghĩa được thao tác trên tất cả project. Quyền hiệu lực phải được kiểm tra theo **actor + action + resource + context**.

~~~mermaid
flowchart LR
    Actor["Actor / workload identity"] --> PDP["Authorization + policy decision"]
    Action["Action + target"] --> PDP
    Context["Team, environment, data class"] --> PDP
    PDP --> Allow["ALLOWED"]
    PDP --> Deny["DENIED"]
    PDP --> Review["REQUIRES_APPROVAL"]
    PDP --> Unknown["UNKNOWN / kiểm tra thất bại"]
~~~

`UNKNOWN` phải được thể hiện khác `DENIED`: hệ thống kiểm tra quyền đang lỗi khác với policy đã xác nhận user không đủ quyền. Với thao tác nhạy cảm, nếu không xác minh được quyền, backend cần **từ chối thực thi an toàn**, đồng thời trả thông điệp dễ hiểu.

### 4.2. Nội dung quyền nên hiển thị

Ví dụ trong portal:

> **Quyền cho yêu cầu này:** Bạn có thể tạo database `standard` cho `orders-api` ở staging trong quota. Quyền truy cập mặc định chỉ dành cho workload identity của `orders-api`. Nếu cần chia sẻ database với service khác, hãy tạo yêu cầu thay đổi quyền riêng.

Nếu không đủ quyền:

> **Chưa thể gửi yêu cầu:** Tài khoản hiện tại không có quyền cấp tài nguyên production cho `orders-api`. Bạn có thể chọn staging hoặc mở quy trình yêu cầu quyền. Mã chính sách: `PROD_RESOURCE_PERMISSION_REQUIRED`.

Nếu cần review:

> **Có thể đề nghị, cần phê duyệt:** Thay đổi production phải qua PR và review của service owner. Bạn có thể tạo PR; tài nguyên chưa được thay đổi trước khi các bước kiểm tra hoàn tất.

Trong cả ba trường hợp, **backend phải thực thi lại quyền** khi nhận yêu cầu, kể cả khi form đã ẩn lựa chọn không hợp lệ.

### 4.3. Nêu quyền đang được cấp hoặc mở rộng

Với thao tác cấp quyền, câu hỏi quan trọng không chỉ là "actor có quyền grant không?" mà còn là **quyền mới sẽ cho ai làm gì**.

| Thành phần cần preview | Ví dụ |
| --- | --- |
| Principal nhận quyền | Workload identity của `payments-worker` |
| Resource được truy cập | Topic `orders-events` |
| Actions | `publish`, không bao gồm `consume` hoặc `admin` |
| Phạm vi | Một topic thuộc staging |
| Thời hạn | Duy trì cho đến khi thu hồi theo policy |
| Mức mở rộng | Từ không có quyền → được publish |
| Rủi ro | Có thể phát sinh event ngoài ý muốn; cần audit và quota |
| Phê duyệt | Service owner của topic nếu policy yêu cầu |

Không hiển thị đầy đủ policy document phức tạp rồi mong user tự đọc hiểu. Hãy có **diễn giải bằng ngôn ngữ nghiệp vụ**, kèm chi tiết kỹ thuật để kiểm chứng khi cần.

### 4.4. Bảo vệ thông tin nhạy cảm trong preview

Không nên dùng chức năng "xem quyền" để vô tình tiết lộ:

- Sự tồn tại, tên hoặc owner của tài nguyên thuộc team khác nếu user không có quyền biết.
- Nhóm IAM nhạy cảm, policy nội bộ không công bố hoặc credential.
- Secret value, connection string có mật khẩu hoặc access token.
- Toàn bộ cấu trúc mạng/vùng triển khai ngoài phạm vi user được phép truy cập.

Nên hiện **phần đủ để user quyết định** và cung cấp link tới tài liệu hoặc quy trình xin quyền, thay vì đổ toàn bộ dữ liệu authorization ra giao diện.

## 5. Ước tính chi phí: giúp quyết định, không hứa hóa đơn chính xác

Chi phí dự kiến thường là **ước tính có giả định**, không phải hóa đơn chắc chắn. Một thao tác có thể phát sinh cả phí chạy liên tục lẫn phí theo lưu lượng, dung lượng, bản sao lưu, egress hoặc sự kiện mà nền tảng chưa thể biết trước.

### Những câu hỏi chi phí cần trả lời

1. **Chi phí hiện tại là bao nhiêu?** Nếu có dữ liệu đủ đáng tin.
2. **Nếu áp dụng thay đổi, chi phí dự kiến là bao nhiêu?**
3. **Chênh lệch dự kiến (+/−) là bao nhiêu?** Đây thường là số hữu ích nhất.
4. **Tính cho khoảng thời gian nào?** Theo giờ, ngày, tháng, TTL hoặc năm.
5. **Giá và cấu hình được lấy từ nguồn nào?** Ngày cập nhật, đơn vị tiền, loại chiết khấu.
6. **Ước tính đã tính và chưa tính những khoản nào?**
7. **Có vượt quota/budget/threshold không?** Hard cap khác cảnh báo ngân sách.
8. **Người dùng có thể đổi lựa chọn nào để giảm chi phí?** Profile, size, TTL, số replicas hoặc environment.

### 5.1. Phân tách chi phí cơ bản

| Loại chi phí | Ví dụ | Nên hiển thị thế nào |
| --- | --- | --- |
| **Compute theo thời gian** | CPU, RAM, máy ảo, node | Đơn giá giả định, số lượng, thời gian chạy |
| **Storage** | Volume, database storage, snapshot | Dung lượng, thời gian lưu, mức tăng dự kiến |
| **Network/egress** | Traffic ra Internet/giữa vùng | Nếu thiếu dữ liệu, ghi biến động hoặc chưa ước tính |
| **Managed service** | Database, queue, load balancer | Phí cố định/bậc, mức sử dụng tính phí |
| **Usage-based** | Request, event, query, log ingestion | Ước tính theo dữ liệu lịch sử hoặc khoảng giả định |
| **One-time/change cost** | Migration, sao lưu tạm, chuyển dữ liệu | Tách riêng chi phí một lần nếu có |
| **Shared overhead** | Cluster/observability dùng chung | Nêu có hay không phân bổ nội bộ |
| **Savings/credits** | Discount, reserved capacity, trợ giá nội bộ | Nêu cách tính và mức độ chắc chắn |

Không tự gộp toàn bộ chi phí vào một con số hấp dẫn nếu còn khoản lớn chưa được tính.

### 5.2. Chi phí gia tăng, tổng chi phí và vòng đời

Giả sử workload `orders-api` hiện có **2 replicas**, dự kiến tăng thành **3**. Đặt **giả định minh họa**: mỗi replica có chi phí phân bổ 0,05 USD/giờ; một tháng quy ước 730 giờ; mọi replica chạy liên tục và chưa tính phí phát sinh khác.

~~~text
Hiện tại: 2 replicas × 0,05 USD/giờ × 730 giờ = 73,00 USD/tháng
Dự kiến:  3 replicas × 0,05 USD/giờ × 730 giờ = 109,50 USD/tháng
Gia tăng: 109,50 − 73,00 = +36,50 USD/tháng
Tỷ lệ thay đổi: +50% cho thành phần compute giả định này
~~~

Đây là **phép tính minh họa bằng giá giả định**, không phải bảng giá cloud thực tế. Với billing thực, replica có thể chia sẻ node, có autoscaler, giá ưu đãi, chênh lệch giờ chạy hoặc mức tiêu thụ không tỷ lệ tuyến tính; hãy công bố phương pháp đo thay vì khẳng định tiền sẽ tăng đúng 36,50 USD.

Với preview environment sống 24 giờ, **tổng chi phí tới lúc hết TTL** thường hữu ích hơn một con số theo tháng. Nếu resource không có TTL, phải nêu "tiếp tục phát sinh chi phí cho đến khi thu hồi".

### 5.3. Khoảng ước tính và độ tin cậy

Không phải mọi dự báo đều chính xác ngang nhau. Có thể dùng các mức:

| Trạng thái ước tính | Khi nào | Cách thông báo |
| --- | --- | --- |
| **Tính từ cấu hình tương đối cố định** | Ví dụ số replicas và đơn giá đã biết | "Khoảng X/tháng với giả định chạy liên tục" |
| **Dựa trên lịch sử sử dụng** | Log/network/request có dữ liệu gần đây | "Khoảng X–Y dựa trên 30 ngày gần nhất" |
| **Dựa trên kịch bản** | Chưa có traffic; có profile mức thấp–cao | "Ước tính X–Y với lưu lượng giả định A–B" |
| **Chưa thể ước tính đủ tin cậy** | Thiếu giá, thiếu usage hoặc resource phức tạp | "Chưa có ước tính đáng tin; cần đánh giá" |

Khi thiếu dữ liệu, **không hiển thị 0** như thể miễn phí. "Không ước tính được" là một trạng thái cần được quản lý, nhất là với resource production hoặc ngân sách cao.

### 5.4. Cost breakdown có thể kiểm chứng

Ví dụ bảng preview:

| Thành phần | Hiện tại | Sau thay đổi | Chênh lệch | Chú thích |
| --- | ---: | ---: | ---: | --- |
| Compute phân bổ | 73,00 USD/tháng | 109,50 USD/tháng | +36,50 USD/tháng | Theo giả định ví dụ `0.05 USD/replica-hour` |
| Storage | Chưa tính | Chưa tính | Chưa xác định | Không đổi yêu cầu dung lượng, nhưng có thể đổi hành vi |
| Network egress | Biến động | Biến động | Chưa xác định | Theo traffic thực tế |
| **Phần có thể ước tính** | **73,00** | **109,50** | **+36,50** | Không phải tổng hóa đơn |

**Quy tắc UX:** con số chính có thể là `+36,50 USD/tháng (phần tính được)`; các khoản chưa tính phải ở gần, không chỉ giấu trong tooltip. Nếu tổ chức dùng VND hoặc đơn vị chargeback nội bộ, phải ghi rõ đơn vị và tỷ giá/chính sách quy đổi khi có.

## 6. Quota, budget và quyền là ba câu hỏi khác nhau

Trên form "Resource size", một user có thể có quyền cấp 4 CPU nhưng quota của team chỉ còn 2 CPU, trong khi budget tháng cũng đang vượt ngưỡng cảnh báo.

| Kiểm soát | Mục đích | Ví dụ phản hồi |
| --- | --- | --- |
| **Authorization** | Actor có quyền yêu cầu tài nguyên này không? | "Bạn có thể gửi yêu cầu trên staging" |
| **Quota** | Resource có nằm trong giới hạn kỹ thuật đã cấp không? | "Còn 2 CPU quota; yêu cầu thêm 3 CPU" |
| **Budget** | Dự báo chi phí có vượt mục tiêu tài chính không? | "Ước tính vượt ngưỡng cảnh báo của team 12%" |
| **Policy/guardrail** | Các thuộc tính có tuân chuẩn không? | "Production cần backup và encryption" |
| **Approval** | Có cần người có thẩm quyền chấp thuận không? | "Cần review từ service owner và nhóm FinOps" |

Không nên biểu diễn cả năm bằng một nhãn "Permission denied". Mỗi loại có **đường khắc phục khác nhau**: xin quyền, giảm tài nguyên, đổi TTL, xem lại budget, hoặc mở yêu cầu phê duyệt.

### Quota hiện tại khác capacity thực tế

Việc "còn 2 CPU quota" không đảm bảo node còn đủ chỗ để chạy workload. Plan có thể nói **đạt quota**, trong khi scheduler hoặc provider vẫn có thể thất bại vì capacity. Phải phân biệt **hạn mức**, **năng lực hiện tại** và **kết quả cuối**.

### Hard limit và soft warning

Policy có thể quy định ngưỡng chi phí ước tính **không được vượt** nếu không có phê duyệt (hard guardrail), còn budget warning là tín hiệu cần xem xét. Preview cần ghi rõ:

- **BLOCKED:** không thể thực hiện trong điều kiện hiện tại.
- **REQUIRES_APPROVAL:** có thể gửi yêu cầu, chưa áp dụng.
- **WARNING:** có thể tiếp tục nhưng nên cân nhắc tác động.
- **INFO:** thông tin tham khảo.
- **UNKNOWN:** chưa xác minh được, cần xử lý theo policy về dữ liệu thiếu.

Không dùng màu đơn thuần để phân biệt; kèm văn bản và bước tiếp theo.

## 7. Phạm vi tác động (blast radius): cái gì thực sự có thể thay đổi?

**Blast radius** là phạm vi tài nguyên, dịch vụ, người dùng hoặc quy trình có thể bị ảnh hưởng nếu một thao tác gây thay đổi hoặc gặp lỗi. Không phải cứ ít file trong diff thì phạm vi tác động nhỏ.

Ví dụ đổi cấu hình secret của một service có thể chỉ sửa một manifest nhưng làm đứt kết nối database của nhiều workload phụ thuộc. Ngược lại, tạo môi trường preview cô lập có thể tạo nhiều resource mà tác động đến production gần như không có nếu cách ly đúng.

### Các chiều tác động nên mô tả

| Chiều | Câu hỏi cụ thể |
| --- | --- |
| **Tài nguyên trực tiếp** | Tạo/sửa/xóa service, deployment, DB, secret, IAM, queue nào? |
| **Dependency downstream/upstream** | Consumer, API client, queue subscriber hoặc hệ thống nào phụ thuộc? |
| **Phạm vi môi trường** | Dev, staging, production, nhiều cluster hay nhiều vùng? |
| **Người dùng bị ảnh hưởng** | Team nội bộ, nhân viên, khách hàng hoặc automation nào? |
| **Dữ liệu** | Có rủi ro mất dữ liệu, thay đổi schema, retention, replication hoặc backup? |
| **Tính sẵn sàng** | Có thể downtime, tăng latency, restart, failover hoặc giảm capacity? |
| **Bảo mật** | Quyền được mở rộng/thu hẹp, exposure mạng có thay đổi? |
| **Chi phí và vận hành** | Tài nguyên dùng chung/quota/budget/alert nào bị ảnh hưởng? |
| **Khả năng hoàn nguyên** | Có rollback ngay, phục hồi từng phần hay phải restore dữ liệu? |
| **Phạm vi không biết** | Dependency chưa đăng ký hoặc dữ liệu không đầy đủ ở đâu? |

Một **impact graph** có thể giúp platform tự tạo dự báo:

~~~mermaid
flowchart LR
    Change["Change: orders-api production"] --> App["Deployment / pods"]
    App --> Ingress["Ingress / API endpoint"]
    App --> Database["Orders database"]
    App --> Queue["Order events"]
    Ingress --> Clients["API clients"]
    Queue --> Consumers["Downstream consumers"]
    Database --> Data["Persistent data / backup"]
~~~

Các cạnh trong sơ đồ chỉ là **quan hệ phụ thuộc minh họa**. Phải phân biệt "được tìm thấy trong catalog/telemetry" với "đã xác nhận sẽ bị ảnh hưởng". Service catalog không đầy đủ thì impact estimate cũng không thể đầy đủ.

### Dùng ngôn ngữ mức chắc chắn phù hợp

- **Đã biết:** "Thay đổi manifest của deployment `orders-api` trong production."
- **Có khả năng:** "Rolling update có thể khởi động lại tối đa một phần pod theo chiến lược hiện tại."
- **Chưa biết:** "Chưa có đủ thông tin về consumer bên ngoài API gateway."
- **Điều kiện:** "Nếu readiness fail và không còn pod healthy, request có thể bị lỗi."

Tránh tuyên bố "không downtime" chỉ vì đã có `RollingUpdate`; kết quả còn phụ thuộc readiness, capacity, dependency và cấu hình rollback.

## 8. Kỹ thuật xác định phạm vi tác động từ các nguồn dữ liệu

Không có một nguồn thông tin nào đủ để dự đoán mọi tác động. Một IDP trưởng thành có thể ghép nhiều tín hiệu:

1. **Desired-state diff:** Terraform plan, Kubernetes manifest diff, Helm template diff hoặc GitOps preview.
2. **Service catalog:** ownership, environment, dependency, lifecycle.
3. **Runtime state:** workload đang chạy, replica, health, active connections, traffic.
4. **Policy & IAM:** danh tính nhận quyền, tài nguyên và hành động được phép.
5. **Telemetry:** traces, service map, event flows, logs/metrics theo phạm vi truy cập.
6. **Cost/quota engine:** loại resource, giá dự kiến, budget và usage lịch sử.
7. **Deployment strategy:** rolling, blue/green, canary, migration, database schema changes.
8. **Operational knowledge:** runbook, backup, recovery objective, lịch bảo trì và lịch sử sự cố.

Mỗi nguồn có thể lỗi thời hoặc thiếu dữ liệu. Preview nên kèm **thời điểm quan sát**, **phạm vi dữ liệu dùng để phân tích** và **các hạn chế** quan trọng.

### Danh mục thay đổi: thêm, sửa, xóa, thay thế

Một diff dễ đọc cần phân biệt:

| Loại | Ý nghĩa | Rủi ro cần nhấn |
| --- | --- | --- |
| **CREATE** | Resource mới sẽ được cấp | Chi phí phát sinh, owner, quyền, TTL |
| **UPDATE_IN_PLACE** | Cập nhật resource hiện tại | Restart, downtime, cấu hình/runtime drift |
| **REPLACE** | Xóa và tạo mới vì field không thể sửa tại chỗ | Mất định danh, downtime, dữ liệu và migration |
| **DELETE** | Resource bị thu hồi | Dữ liệu, dependency, retention, rollback |
| **NO_CHANGE** | Không thay đổi trạng thái mong muốn | Có thể vẫn tồn tại drift hoặc observed-state khác |
| **UNKNOWN** | Engine không đủ thông tin để xác định | Phải nêu giới hạn, có thể yêu cầu review |

**REPLACE** cần được tô rõ trong tóm tắt. Một yêu cầu "đổi tên" có thể dẫn đến resource replacement và mất dữ liệu nếu công cụ IaC thực thi theo cơ chế thay thế; người dùng phải được biết trước khi duyệt.

## 9. Bản xem trước phải rõ các mức rủi ro

Có thể nhóm thay đổi theo mức rủi ro để điều chỉnh lượng thông tin và yêu cầu xác nhận. Đây là **khung tham khảo**, không phải bảng phân loại bắt buộc.

| Nhóm thay đổi | Ví dụ | Mức hiển thị/kiểm soát gợi ý |
| --- | --- | --- |
| **Rủi ro thấp, dễ hoàn nguyên** | Tạo preview environment có TTL, trong quota | Tóm tắt ngắn về quyền, chi phí TTL và link dọn dẹp |
| **Rủi ro vừa** | Tăng replicas staging | Diff rõ, ảnh hưởng quota, giá tăng dự kiến và health check |
| **Rủi ro cao** | Sửa production, tăng quyền IAM | Impact analysis nổi bật, policy, phê duyệt, kế hoạch rollback |
| **Có thể phá hủy** | Xóa database, đổi cấu hình gây replacement | Xác nhận đích cụ thể, retention/backup, rủi ro mất dữ liệu và review thích hợp |
| **Chưa rõ tác động** | Thay đổi topology mạng, dữ liệu dependency thiếu | Hiển thị `UNKNOWN`, đòi hỏi kiểm tra bổ sung theo policy |

Phê duyệt phải theo **rủi ro thực và quyền**, không theo việc có bao nhiêu field trên form. Một checkbox "Tôi hiểu rủi ro" không thay thế authorization, review, test hay guardrail.

### Nội dung xác nhận tương xứng

Với thao tác cấp DB dev nhỏ, nút **Tạo database** và tóm tắt ngắn là đủ. Với xóa production database, cần xác nhận rõ resource ID/environment và hệ quả, có thể yêu cầu review độc lập theo chính sách. Không nên dùng cùng một modal "Bạn có chắc không?" cho mọi loại thao tác, vì người dùng sẽ quen bấm bỏ qua.

## 10. Thiết kế luồng plan → review → execute → verify

Một hành trình rõ ràng có thể gồm:

~~~mermaid
flowchart TD
    Intent["Yêu cầu từ portal / CLI / API / Git"] --> Normalize["Chuẩn hóa input và context"]
    Normalize --> Plan["Tạo plan + authorization/policy + cost + impact"]
    Plan --> Decision{"Có thể tiến hành?"}
    Decision -- "Bị chặn" --> Fix["Nêu lý do và đường sửa"]
    Decision -- "Cần approval" --> Review["Review, PR, required checks"]
    Decision -- "Có thể thực hiện" --> Confirm["Xác nhận có chủ đích"]
    Review --> Recheck["Kiểm tra lại trước apply"]
    Confirm --> Recheck
    Recheck --> Execute["Provision / deploy / reconcile"]
    Execute --> Verify["Verify + health + audit"]
    Verify --> Status["Operation và kết quả thực tế"]
    Recheck -- "Plan đã cũ" --> Refresh["Làm mới plan và hiển thị thay đổi"]
    Refresh --> Plan
~~~

### Điểm kiểm soát quan trọng

- **Plan phải là read-only nếu được công bố là dry-run.** Nếu kiểm tra buộc phải tạo resource giữ chỗ, cần nói rõ side effect và vòng đời của reservation; không gọi đó là "chỉ xem".
- **Review duyệt đúng nội dung.** Nếu payload thay đổi sau review, phải đánh giá lại approval.
- **Apply gắn với plan hợp lệ.** Không dùng plan cũ khi chi phí, quyền hoặc tác động thay đổi đáng kể.
- **Verify dùng observed state.** PR merge hoặc API `202 Accepted` không đồng nghĩa resource đã sẵn sàng.
- **Audit xuyên kênh.** Ghi được actor, yêu cầu, plan/manifest version, policy decision, review, operation và kết quả.

Khi quyết định phụ thuộc vào dữ liệu tạm thời, thiết kế có thể dùng `planId` và `expiresAt`. Nhưng ngay cả plan chưa hết hạn cũng không bảo đảm quota/capacity còn nguyên nếu không có cơ chế reservation.

## 11. Hợp đồng dữ liệu cho một bản xem trước

Nên xác định **một hợp đồng plan/preview** để portal, CLI, API và Git trình bày cùng ý nghĩa. Ví dụ một request cho `orders-api`:

~~~yaml
apiVersion: idp.example.internal/v1
kind: DeploymentChangeRequest
metadata:
  name: scale-orders-api
spec:
  serviceRef: team-commerce/orders-api
  environment: production
  action: scale
  desired:
    replicas: 3
  delivery: gitops
~~~

Đây là mô hình **giả định để học thiết kế**, không phải schema của một IDP cụ thể.

Một response preview có thể có cấu trúc:

~~~json
{
  "planId": "plan-4301",
  "serviceId": "team-commerce/orders-api",
  "environment": "production",
  "action": "deployment.scale",
  "baseVersion": "git:abc123",
  "desiredVersion": "git:def456",
  "expiresAt": "2026-12-01T09:30:00Z",
  "authorization": {
    "actorType": "human",
    "decision": "MAY_REQUEST",
    "scope": "team-commerce/orders-api:production",
    "requiresApproval": true,
    "reviewReason": "PRODUCTION_CHANGE"
  },
  "cost": {
    "currency": "USD",
    "period": "month",
    "estimatedDelta": 36.5,
    "estimateType": "ILLUSTRATIVE",
    "assumptions": [
      "1 replica = 0.05 USD/hour",
      "730 runtime hours/month",
      "excludes network and shared infrastructure"
    ]
  },
  "impact": {
    "knownChanges": [
      {
        "kind": "Deployment",
        "id": "orders-api",
        "action": "UPDATE_IN_PLACE",
        "before": {"replicas": 2},
        "after": {"replicas": 3}
      }
    ],
    "affectedEnvironment": "production",
    "potentialRisks": ["rollout may restart pods"],
    "unknowns": ["external client dependency mapping incomplete"]
  },
  "checks": [
    {"code": "SCHEMA_VALID", "status": "PASS"},
    {"code": "POLICY_REVIEW_REQUIRED", "status": "REVIEW"},
    {"code": "QUOTA_AVAILABLE", "status": "PASS"}
  ],
  "nextAction": "CREATE_PULL_REQUEST"
}
~~~

**Giải thích:** các timestamp, giá, ID, trạng thái và risk string hoàn toàn là dữ liệu minh họa. Trong sản phẩm thật, response phải được sinh từ hệ thống chính sách/giá/trạng thái thực tế và được lọc theo quyền. Trường `estimateType` phải cho biết đây là dữ liệu giả định hay ước tính sản xuất.

### Những trường contract không nên thiếu

| Nhóm | Tối thiểu cần có |
| --- | --- |
| **Identity & target** | Actor/role hiệu lực theo quyền xem, service ID, environment, action |
| **Plan version** | `planId`, payload hash hoặc source revision, tạo lúc nào, hết hạn khi nào |
| **Permissions** | Allowed/denied/may-request/needs-review và lý do có thể công bố |
| **Costs** | Currency, kỳ tính, baseline, estimate, delta, breakdown, giả định, độ mới |
| **Impacts** | Change types, resource IDs được phép xem, dependencies, risk, unknowns |
| **Policies** | Rules pass/block/warn/review và remediation |
| **Next action** | Create PR, submit request, apply, request permission hoặc revise |
| **Traceability** | Correlation/request ID và liên kết tới operation sau submit |

API không nên chỉ trả một khối văn bản đã render. Tách dữ liệu cấu trúc khỏi thông điệp hiển thị giúp CLI, portal và PR check trình bày nhất quán.

## 12. Trình bày preview theo từng kênh

Cùng một hợp đồng thông tin nhưng cách hiển thị cần phù hợp ngữ cảnh.

| Kênh | Trình bày được ưu tiên | Cơ chế xác nhận |
| --- | --- | --- |
| **Portal** | Summary, thẻ quyền, cost delta, impact highlights, diff mở rộng | Nút gắn đúng hành động (tạo PR, gửi yêu cầu, apply) |
| **CLI** | Văn bản ngắn, exit code rõ, mode JSON, file plan có version | `--plan-id` hoặc hành động có cờ xác nhận phù hợp |
| **API** | Structured JSON, error codes, decision, cost/impact metadata | Request gắn plan/version và idempotency key |
| **Git/PR** | Diff, plan summary, required checks, comment/annotation theo file | Review/approval và merge; reconciler kiểm tra lại |

### 12.1. Portal: thông tin nhanh trước, chi tiết sau

Một trang preview nên dùng **progressive disclosure**:

- Hàng đầu: action + target + environment + kết quả quyền/approval.
- Vùng nổi bật: bất kỳ DELETE, REPLACE, mở rộng IAM, downtime hoặc tác động dữ liệu production.
- Chi phí: delta theo kỳ, baseline, range/unknown và giả định.
- Phần mở rộng: chi tiết plan, diff, policy codes, resource dependencies và audit.
- Cuối trang: hành động đúng nghĩa, cùng các liên kết sửa form hoặc xem chính sách.

Không nên tràn màn hình bằng 100 dòng Terraform plan trong khi rủi ro phá hủy nằm ở dòng 76.

### 12.2. CLI: bản tóm tắt có thể script được

~~~bash
# Lệnh giả định, không phải CLI thực tế
idp deploy plan --service orders-api --environment production --replicas 3
idp deploy plan --service orders-api --environment production --replicas 3 --output json
idp deploy request --plan-id plan-4301
~~~

Ví dụ output terminal:

~~~text
Plan: plan-4301
Service: team-commerce/orders-api
Environment: production
Change: replicas 2 -> 3

Permission: MAY_REQUEST (production review required)
Estimated compute delta: +36.50 USD/month (example pricing)
Impact: Deployment/orders-api UPDATE_IN_PLACE
Risk: rolling update; external dependencies not fully mapped

Next: create a pull request for review
~~~

CLI cần phân biệt `plan` chỉ xem với `request` tạo yêu cầu; khi run CI, dùng `--output json` và exit code/decision codes để tránh parse câu tiếng Việt. Token, secret, chi tiết IAM nhạy cảm không được in trong output.

### 12.3. API: dữ liệu ổn định cho automation

Có thể thiết kế hai bước:

~~~http
POST /v1/changes:plan
Authorization: Bearer <token>
Content-Type: application/json

{"serviceRef":"team-commerce/orders-api",
 "environment":"production",
 "action":"deployment.scale",
 "desired":{"replicas":3}}
~~~

Phản hồi trả `planId`, cost, impact, authorization và policy checks. Khi user/CI xác nhận:

~~~http
POST /v1/change-requests
Authorization: Bearer <token>
Idempotency-Key: orders-scale-prod-4301
Content-Type: application/json

{"planId":"plan-4301","expectedVersion":"git:abc123"}
~~~

Một yêu cầu bất đồng bộ có thể trả `202 Accepted` + `operationId` hoặc thông tin PR được tạo. Endpoint, method và fields ở đây đều là **ví dụ**, cần định nghĩa rõ trong hợp đồng hệ thống thật. Nếu `planId` không còn hợp lệ, trả lỗi có code `PLAN_STALE` kèm hướng lập plan mới.

### 12.4. Git/PR: đưa quyết định vào nơi review

PR nên cung cấp:

- Summary "đổi cái gì, ở đâu" và liên kết catalog.
- Plan/diff: CREATE/UPDATE/REPLACE/DELETE; nhấn mạnh thay đổi phá hủy.
- Policy và quyền áp dụng; required reviewer/approval.
- Cost estimate và assumptions nếu có.
- Blast radius: affected services, data, khả năng downtime.
- Chênh lệch so với lần plan trước nếu branch đã thay đổi.
- Link tới operation sau merge và trạng thái reconciliation.

PR **được merge** chưa có nghĩa resource đã thay đổi thành công. GitOps controller phải báo trạng thái apply/health trở lại nơi developer có thể theo dõi.

## 13. Kịch bản A: tạo preview environment có TTL

Một developer cần môi trường preview cho pull request `#184` của `orders-api` trong 24 giờ. Phạm vi thường nhỏ hơn production nhưng vẫn có chi phí và quyền truy cập.

### Đầu vào intent

~~~yaml
serviceRef: team-commerce/orders-api
source:
  pullRequest: 184
environmentType: preview
profile: standard
ttlHours: 24
access:
  visibility: team-only
testData: synthetic
~~~

### Preview cần hiển thị

| Trục | Thông tin mẫu |
| --- | --- |
| Quyền | Developer có quyền tạo preview cho repository của team |
| Tài nguyên | Namespace/workload/endpoint tạm; có thể thêm database thử nghiệm theo template |
| Chi phí | Ước tính tổng cho 24 giờ với breakdown; traffic biến động chưa chắc tính đủ |
| Giới hạn | Profile `standard` và TTL tối đa theo quota |
| Dữ liệu | Dữ liệu synthetic; không sao chép production data |
| Bảo mật | URL theo phạm vi team, service identity và secret reference |
| Vòng đời | Tự dọn khi TTL hết; cleanup failure sẽ có cảnh báo/owner |
| Rủi ro | Có thể tiêu thụ quota cluster dùng chung; không dự kiến thay đổi production |
| Hành động | **Tạo preview environment**, nhận operation ID |

**Điểm phải nói rõ:** TTL có được thực thi tự động không và nếu cleanup thất bại thì ai chịu trách nhiệm. "24 giờ" mà không có cơ chế thu hồi đáng tin sẽ khiến chi phí tiếp tục phát sinh sau khi developer quên tài nguyên.

Nếu giá chưa đủ để tính cả network egress, nên nói **"chi phí compute/storage đã ước tính; network chưa ước tính"**. Không nên hiện giá bằng 0 vì thiếu dữ liệu.

## 14. Kịch bản B: thay đổi production có thể gây gián đoạn

Một service đang dùng database production, developer đề nghị tăng storage hoặc đổi phiên bản database engine.

### Những mục cần xuất hiện trước apply

1. **Đối tượng chính xác:** database ID, environment, owner, consumer services.
2. **Loại thay đổi:** update in place, restart, maintenance hoặc replacement theo plan thực tế.
3. **Dữ liệu:** retention, backup gần nhất, RPO/RTO mục tiêu nếu có và được xác minh.
4. **Tính sẵn sàng:** cần downtime dự kiến hay không; nếu chưa rõ, phải ghi rủi ro không xác định.
5. **Chi phí:** phí storage tăng, phí backup/snapshot/migration hoặc lưu trữ tạm.
6. **Quyền và approval:** ai có thể yêu cầu, ai được review, kiểm tra bắt buộc.
7. **Rollback:** có thể quay lại cấu hình cũ, cần restore hay migration không thể đảo ngược.
8. **Thời điểm thực thi:** ngay, sau merge, trong maintenance window hay theo lịch.

### Ví dụ bảng tác động

| Hạng mục | Trước | Dự kiến | Đánh giá |
| --- | --- | --- | --- |
| Engine major version | PostgreSQL 15 | PostgreSQL 16 | Có thể yêu cầu kiểm thử tương thích và migration |
| Storage | 100 GiB | 150 GiB | Chi phí storage tăng theo đơn giá áp dụng |
| Kết nối ứng dụng | Production | Production | Có thể bị gián đoạn khi nâng cấp |
| Backup | Theo chính sách hiện tại | Cần xác nhận khả năng restore trước thay đổi | Chặn nếu policy yêu cầu mà chưa kiểm tra |
| Quay lui | Phiên bản cũ | Không mặc định có downgrade trực tiếp | Cần kế hoạch rollback/restore thực tế |

Đây là **tình huống minh họa**; không được suy ra một engine provider cụ thể có khả năng upgrade/downgrade hay mức downtime nào từ bảng này. Nền tảng thật phải sử dụng capabilities và runbook được công bố cho chính dịch vụ.

**Đặc biệt với dữ liệu:** button **Tôi chấp nhận** không thay được kiểm tra backup hoặc kế hoạch khôi phục. Nếu operation mang rủi ro không thể đảo ngược, chính sách có thể yêu cầu review riêng.

## 15. Kịch bản C: cấp quyền truy cập rộng hơn dự kiến

Một người dùng muốn workload `reporting-job` đọc dữ liệu từ object storage `sales-reports`.

Yêu cầu ban đầu có thể là "cho phép đọc báo cáo", nhưng policy được sinh nhầm thành `storage:*` trên toàn bộ bucket hoặc project.

### Bản xem trước quyền cần cho thấy

~~~text
Principal: workload/reporting-job
Target: bucket/sales-reports
Requested actions: read objects
Effective grant: read, write, delete objects   <-- MỞ RỘNG NGOÀI MỤC TIÊU
Scope: toàn bộ bucket
Duration: indefinite
Policy check: LEAST_PRIVILEGE_VIOLATION
Next action: thu hẹp grant trước khi gửi
~~~

Mô hình này chỉ minh họa. Khi platform phát hiện effective grant rộng hơn nhu cầu, có thể:

- Chặn và đề nghị chọn role chỉ đọc theo golden path.
- Yêu cầu tạo ngoại lệ có thời hạn và review nếu có nhu cầu hợp lệ.
- Giải thích **thực tế những gì principal sẽ được làm**, thay vì chỉ đưa tên IAM role.
- Hiển thị ai có quyền phê duyệt và cách thu hồi grant về sau.

Một IAM policy có thể có denies/conditions từ nhiều lớp. Vì vậy phần **effective grant** phải được tính từ policy engine hoặc cơ chế phân tích thực, không tự suy luận chỉ từ một policy statement; nơi không tính được đầy đủ phải đánh dấu **UNKNOWN/partial**.

## 16. Dữ liệu không đầy đủ và ảnh hưởng không thể dự báo hết

Đây là tình huống thường gặp trong platform engineering. Service catalog có thể thiếu dependency; cost engine có thể chưa có giá một managed service; metric usage có thể chưa đủ ngày lịch sử.

Một preview đáng tin phải trình bày giới hạn theo ngôn ngữ không gây hiểu nhầm.

| Thiếu dữ liệu | Cách xử lý đề xuất |
| --- | --- |
| Không lấy được giá resource | Hiển thị **chưa ước tính được**, nguồn lỗi và hành động phù hợp; không hiển thị 0 |
| Không biết traffic | Hiển thị mô hình range theo kịch bản hoặc phần chi phí chưa tính |
| Dependency catalog thiếu | Ghi "phân tích chỉ dựa trên dependency đã đăng ký"; tăng mức kiểm tra theo rủi ro |
| Runtime status quá cũ | Ghi `observedAt`, yêu cầu refresh với thay đổi quan trọng |
| Authorization service lỗi | Không diễn giải là "đã được phép"; chặn thao tác nhạy cảm và đưa thông báo rõ |
| Quota có thể biến động | Ghi trạng thái tại thời điểm plan; revalidate trước thực thi |
| Provider plan trả resource `UNKNOWN` | Nêu chính xác hạng mục chưa dự báo, xem xét review hoặc kiểm tra bổ sung |

**Không được dùng chữ "an toàn" chung chung** khi chỉ kiểm tra được một phần. Nên nói "Không phát hiện thay đổi phá hủy trong các resource hiện có đã phân tích; dependency bên ngoài chưa được xác minh" nếu đó là giới hạn thật.

### Minh bạch về nguồn và độ mới

Có thể gắn metadata:

~~~yaml
preview:
  generatedAt: "2026-12-01T09:00:00Z"
  planSourceRevision: "git:abc123"
  pricing:
    source: internal-cost-catalog
    updatedAt: "2026-11-30T00:00:00Z"
    confidence: scenario-estimate
  runtime:
    observedAt: "2026-12-01T08:58:00Z"
  dependencyGraph:
    source: service-catalog
    completeness: partial
~~~

Đây là cấu trúc ví dụ, không là chuẩn phải áp dụng nguyên xi. Metadata giúp người dùng phân biệt dữ liệu đã kiểm tra với dự báo.

## 17. Plan có thể cũ: kiểm soát thời điểm xác nhận và thực thi

Một user có thể mở trang preview lúc 9:00, để đó 20 phút và bấm Apply khi quota, giá hoặc policy đã khác. Đó là vấn đề **time-of-check to time-of-use**.

### Nguyên tắc thiết kế

1. Plan gắn với **request hash**, **template/profile version**, **source revision** và ngữ cảnh quan trọng.
2. Plan có **thời gian tạo và hiệu lực** nếu dữ liệu biến động.
3. Thay input hoặc branch/manifest phải **lập lại plan**; không sử dụng kết quả cũ.
4. Trước thực thi, backend **revalidate quyền, policy, quota và phiên bản/điều kiện**.
5. Nếu cost/impact/risk đổi đáng kể, cần **cho người dùng hoặc reviewer xem lại** theo policy.
6. Đối với plan đã review, thay đổi bản manifest phải **vô hiệu approval cũ** khi quy trình yêu cầu.
7. Các thao tác cấp tài nguyên cần **idempotency** để retry mạng không tạo trùng.

Một response lỗi hữu ích:

~~~json
{
  "code": "PLAN_STALE",
  "message": "Bản xem trước không còn khớp trạng thái mới nhất.",
  "planId": "plan-4301",
  "changedFactors": [
    "sourceRevision",
    "quota"
  ],
  "nextAction": "REGENERATE_PLAN"
}
~~~

Nếu giá mới thay đổi nhỏ nhưng policy không bắt review lại, hệ thống vẫn cần lưu bản ước tính đã thấy tại thời điểm xác nhận và kết quả thực tế để đối chiếu sau này.

### Phân biệt xác nhận và thực thi

- **Submit request:** hệ thống ghi nhận ý định, có thể chờ review.
- **Approve:** reviewer chấp thuận ý định trong phạm vi điều kiện đã xem.
- **Apply/Reconcile:** bộ điều phối thay đổi trạng thái hạ tầng.
- **Verify:** runtime đạt điều kiện sẵn sàng.
- **Audit:** ghi nhận điều gì đã được phê duyệt, đã áp dụng, và phần chênh lệch.

Không được báo thành công ở bước Submit nếu người dùng kỳ vọng resource READY.

## 18. Phản hồi lỗi ở bước preview cũng cần có thể hành động

Các lỗi trước khi thực thi không nên là một dòng "Failed to calculate plan".

| Mã lỗi ví dụ | Ý nghĩa | Hành động gợi ý |
| --- | --- | --- |
| `PERMISSION_DENIED` | Actor không được thực hiện yêu cầu trên target | Chọn target được phép hoặc xin quyền |
| `APPROVAL_REQUIRED` | Có thể tạo yêu cầu nhưng chưa apply | Mở PR/review theo policy |
| `QUOTA_EXCEEDED` | Resource vượt hạn mức | Giảm size, TTL hoặc xin quota |
| `BUDGET_THRESHOLD_EXCEEDED` | Dự báo vượt ngưỡng ngân sách | Điều chỉnh cấu hình hoặc xin phê duyệt |
| `IMPACT_UNKNOWN` | Không đủ dữ liệu đánh giá ảnh hưởng | Bổ sung dependency/thực hiện review |
| `DESTRUCTIVE_CHANGE` | Plan chứa DELETE/REPLACE | Kiểm tra backup, tác động và xác nhận theo policy |
| `PLAN_STALE` | Input, source hoặc điều kiện đã thay đổi | Lập plan mới |
| `PRICING_UNAVAILABLE` | Không có nguồn giá đủ tin cậy | Báo giới hạn ước tính, xem quy trình tiếp theo |
| `PROVIDER_UNAVAILABLE` | Không tính được một phần plan vì phụ thuộc lỗi | Retry kiểm tra có kiểm soát hoặc chờ phục hồi |

Mỗi lỗi nên có **code, target/field/step, message, severity, retryability, requestId và hướng xử lý** khi khả dụng. Một số lỗi chỉ là **warning** nếu policy cho phép tiếp tục; mức chặn do policy quyết định, không chỉ do tên code.

### Ví dụ thông điệp tốt

> **Không thể áp dụng ngay:** Bản xem trước cho production bao gồm thay thế database hiện tại. Việc thay thế có thể làm mất dữ liệu nếu không có đường di chuyển hoặc khôi phục. Hãy xem kế hoạch migration, bản sao lưu và yêu cầu review trước khi tiếp tục. Mã plan: `plan-4301`.

Thông điệp không nên hứa "sẽ mất dữ liệu" nếu chưa chắc, nhưng cũng không được giấu rủi ro chỉ vì công cụ IaC báo `replace`.

## 19. Bảo vệ trải nghiệm: từ thông tin đến hành động có chủ đích

Nút bấm, nhãn trạng thái và hộp xác nhận là các thành phần của thiết kế an toàn.

### Đặt tên hành động đúng kết quả ngay sau khi bấm

| Hành động thật | Nhãn nên dùng | Nhãn dễ gây hiểu nhầm |
| --- | --- | --- |
| Tạo bản dự kiến | **Xem kế hoạch** | **Triển khai** |
| Gửi yêu cầu chờ duyệt | **Gửi yêu cầu phê duyệt** | **Hoàn tất** |
| Sinh PR | **Tạo pull request** | **Áp dụng ngay** |
| Bắt đầu provision | **Bắt đầu cấp tài nguyên** | **Đã tạo thành công** |
| Yêu cầu hủy resource | **Yêu cầu thu hồi** | **Xóa ngay** khi còn approval |
| Áp dụng trực tiếp (được phép) | **Áp dụng thay đổi** | **Xem trước** |

### Trải nghiệm sau khi xác nhận

Ngay cả khi preview hoàn chỉnh, apply vẫn là workflow bất đồng bộ. Sau submit, trang trạng thái nên hiển thị:

- Operation/request ID, actor và thời điểm tạo.
- Trạng thái `RECEIVED`, `WAITING_APPROVAL`, `RUNNING`, `READY`, `FAILED`... theo hợp đồng.
- Liên kết tới PR, resource, dashboard, runbook.
- Phần đã tạo/sửa thực tế và khác biệt với plan nếu có.
- Chi phí thực tế hoặc estimated usage sau thời gian vận hành, nếu hệ thống theo dõi.
- Đường rollback/retry/cleanup hợp lệ.

**Preview phải được lưu để đối chiếu** với kết quả: rất khó điều tra khi developer nói "trước khi bấm hệ thống bảo không có downtime" nhưng không còn lưu lời hứa và dữ liệu của plan.

## 20. Trợ năng và ngôn ngữ phản hồi

Một bản preview đầy đủ nhưng khó đọc hoặc không dùng được bằng bàn phím vẫn có thể dẫn đến quyết định sai.

- Trình bày **tóm tắt bằng văn bản** cho các cảnh báo quan trọng; không chỉ dựa vào màu đỏ/xanh.
- Đặt cảnh báo phá hủy/quyền mở rộng trong thứ tự đọc phù hợp với công nghệ hỗ trợ.
- Dùng nhãn rõ cho tất cả nút và checkbox; không bắt user dựa vào icon một mình.
- Kèm **đơn vị, kỳ tính, múi giờ** cho số tiền, thời hạn và timestamp.
- Phân biệt `0 USD` với `unavailable` và `estimated range`.
- Với bảng resource diff dài, có summary và liên kết tới hạng mục rủi ro nhất.
- Dùng từ vựng thống nhất: **Có thể yêu cầu**, **Cần phê duyệt**, **Bị từ chối**, **Đang thực thi**, **Sẵn sàng**.
- Khi trình duyệt cập nhật cost/authorization bất đồng bộ, thông báo rằng dữ liệu đã đổi và yêu cầu xem lại phần ảnh hưởng.
- Tránh bắt người dùng cuộn qua một trang dài để tìm lý do nút xác nhận bị khóa.

Trong CLI, cần mode không dùng màu và output cấu trúc; trong PR, dùng check annotations và summary; trong API, giữ mã trạng thái/field machine-readable ổn định.

## 21. Đo hiệu quả của bản xem trước trong sản phẩm IDP

Một preview đẹp mắt chưa chắc giúp developer quyết định tốt hơn. Cần đo theo **hành trình từ nhu cầu đến kết quả** và các sai sót đã tránh được.

| Chỉ số | Cách đo gợi ý | Vấn đề giúp phát hiện |
| --- | --- | --- |
| **Plan completion rate** | Tỷ lệ xem trước được tạo thành công trên yêu cầu đủ điều kiện | Plan API/cost engine/policy có ổn định? |
| **Time to informed decision** | Thời gian từ plan sẵn sàng tới quyết định có ý nghĩa | Nội dung có khó hiểu hoặc quá dài? |
| **Plan revision rate** | Tỷ lệ user chỉnh input sau khi xem cost/impact | Preview có giúp sửa yêu cầu sớm? |
| **Blocked change recovery** | Tỷ lệ thay đổi bị chặn nhưng được xử lý đúng qua sửa/approval | Thông điệp có đường tiếp theo? |
| **Unexpected cost complaints** | Sự cố/khiếu nại do chi phí khác xa dự báo | Assumptions, data sources và hạn chế có rõ? |
| **Destructive change near misses** | Số plan chứa REPLACE/DELETE được phát hiện trước apply | Guardrail và impact analysis có phát huy? |
| **Approval wait time** | Thời gian chờ review theo risk level | Quy trình có tắc ở đâu? |
| **Time to usable resource** | Từ bắt đầu tới resource READY | Preview có hỗ trợ kết quả cuối mà không tạo chậm trễ quá mức? |
| **Plan vs actual variance** | Chênh lệch dự kiến–thực tế theo resource/time window | Cost model và impact estimation có cần cải tiến? |
| **Developer confidence** | Khảo sát ngắn sau thao tác rủi ro | User có hiểu quyền, chi phí và tác động? |

Các metric cần phân đoạn theo capability, environment, team, loại thao tác và kênh truy cập. "Tỷ lệ user vẫn apply sau khi thấy warning" **không tự chứng minh warning tốt**; có thể user quen bấm bỏ qua. Kết hợp telemetry với phỏng vấn và review sự cố.

### Mô hình sự kiện minh họa

~~~json
{
  "event": "platform.change.preview.confirmed",
  "planId": "plan-4301",
  "serviceId": "team-commerce/orders-api",
  "environment": "production",
  "channel": "portal",
  "decision": "CREATE_PR",
  "costEstimateType": "SCENARIO",
  "riskLevel": "HIGH",
  "hasUnknownImpact": true,
  "requiredApproval": true
}
~~~

Cần tránh ghi các dữ liệu nhạy cảm như secret, token, toàn bộ policy cá nhân hoặc thông tin không cần thiết. Khi event xảy ra nhiều lần, dùng ID nhất quán để chống đếm trùng và liên kết tới operation sau đó.

## 22. Kiểm thử và nghiệm thu theo tình huống

Một số quy tắc khó nhận ra chỉ bằng việc đọc UI specification. Cần kiểm tra **bản preview, backend decision và kết quả thực** trong cùng tình huống.

| Tình huống | Kỳ vọng trước xác nhận |
| --- | --- |
| User có quyền tạo DB dev trong quota | Hiển thị `ALLOWED`, profile, chi phí ước tính, quyền truy cập và output |
| User có quyền đề nghị nhưng không được tự áp dụng production | Hiển thị `MAY_REQUEST`/approval, nút tạo PR, không ghi "deploy ngay" |
| Actor không có quyền trên service khác | Backend từ chối; UI không tiết lộ metadata ngoài quyền |
| Thay đổi mở rộng IAM từ read sang write | Hiển thị trước/sau effective permissions, risk và review |
| Thay đổi có resource REPLACE/DELETE | Cảnh báo nổi bật, dependency/dữ liệu/backup và guardrail |
| Chi phí chưa xác định vì thiếu giá | Không hiện 0; hiện `UNKNOWN` và lối xử lý theo policy |
| Quota đủ ở plan nhưng hết khi apply | Revalidate và phản hồi `QUOTA_EXCEEDED`, không provision trái phép |
| Payload/PR thay đổi sau khi reviewer phê duyệt | Approval/plan được kiểm tra lại theo policy |
| Catalog dependency không đầy đủ | Nêu phạm vi đã phân tích, phần chưa biết, tránh khẳng định zero-impact |
| Preview env có TTL | Hiển thị thời điểm hết hạn, tổng chi phí dự kiến và cơ chế cleanup |
| Submit bị timeout mạng | Có idempotency, tra lại operation, không cấp trùng |
| PR merged nhưng rollout chưa ready | Trạng thái phân biệt reviewed/applied/healthy |
| Portal, CLI, API, Git cùng request | Đồng nhất authorization/cost assumptions/impact codes trên các kênh |
| Dữ liệu nguồn đã cũ hoặc policy engine lỗi | Phản ánh độ mới và trạng thái chưa xác minh; guardrail không bị bỏ qua |

### Tiêu chí Given–When–Then

**Given** user có quyền đề nghị nhưng không được tự triển khai production, **when** họ xem plan, **then** portal hiển thị "Cần review" cùng reviewer policy và nút "Tạo PR"; không cung cấp một đường apply trực tiếp vượt quyền.

**Given** plan tạo ra một thay đổi `REPLACE` đối với database production, **when** user xem trước, **then** trang phải làm rõ rủi ro dữ liệu, dependency, yêu cầu backup/migration và review trước khi được tiến hành.

**Given** hệ thống không có giá egress, **when** tạo ước tính chi phí, **then** preview phải ghi egress chưa tính và không khẳng định con số tổng chắc chắn.

**Given** user đổi số replica hoặc commit sau khi xem plan, **when** submit, **then** plan cũ phải bị đánh dấu không còn khớp và được tạo lại/kiểm tra lại.

**Given** operation đã được tiếp nhận nhưng chưa provision xong, **when** quay về portal/CLI, **then** user nhìn thấy operation ID và trạng thái chưa READY, không bị thông báo resource đã sử dụng được.

**Given** cost estimate trên portal và CLI được tạo cùng một thời điểm từ cùng plan, **when** hai kênh hiển thị chi phí, **then** currency, kỳ tính, giả định và phạm vi khoản đã tính phải thống nhất.

## 23. Bài tập thực hành: thiết kế bản xem trước cho thao tác mở public endpoint

Một developer muốn bật truy cập Internet công khai cho API hiện đang chỉ truy cập nội bộ. Hệ thống có các thông tin:

- Service: `team-commerce/orders-api` ở **production**.
- Hiện tại: endpoint chỉ private.
- Ý định mới: bật public ingress với HTTPS.
- Capability: platform có thể cấp public gateway, WAF policy, rate limits và certificate.
- Quyền: developer có thể tạo đề nghị; security review bắt buộc.
- Chi phí: gateway có phí nền và request/egress phụ thuộc lưu lượng.
- Phụ thuộc: database/queue nội bộ; consumer hiện tại chủ yếu ở trong mạng.

### Thiết kế preview được đề xuất

| Trục | Cần hiển thị |
| --- | --- |
| **Hành động** | Private → Public endpoint cho `orders-api` production |
| **Actor/quyền** | `MAY_REQUEST`, cần security approval |
| **Phạm vi mạng** | Từ chỉ nội bộ → Internet; nguồn truy cập mở rộng |
| **Bảo vệ mặc định** | HTTPS, auth, WAF, rate limit và logging theo policy |
| **Tài nguyên được tạo/sửa** | Public gateway, certificate, ingress, policy rules |
| **Phạm vi ảnh hưởng** | API có thể nhận traffic ngoài tổ chức; backend dependency có thể tăng tải |
| **Chi phí** | Phí gateway cố định + request/egress chưa chắc chắn; kịch bản lưu lượng |
| **Rủi ro** | Tấn công Internet, tăng tải, cấu hình auth sai, chi phí traffic |
| **Rollback** | Tắt public route theo quy trình; kiểm tra tác động đến client đã phụ thuộc |
| **Bước tiếp theo** | Tạo PR/change request, chờ review và verification sau apply |

### Câu hỏi tự đánh giá

1. Quyền "có thể tạo PR" khác gì với "có thể bật public ingress"?
2. Những chi phí nào nên hiển thị như mức tương đối chắc chắn, và khoản nào phải đưa vào scenario range?
3. Blast radius có thể rộng hơn số resource trong manifest như thế nào?
4. Tại sao "Bật HTTPS" chưa đảm bảo endpoint an toàn?
5. Nếu hệ thống chưa biết consumer bên ngoài, thông điệp uncertainty nên viết thế nào?
6. Nếu reviewer đổi policy WAF sau khi user xem plan, cần xác thực lại những gì?
7. Khi merge PR nhưng certificate chưa sẵn sàng, trang trạng thái cần hiển thị mốc nào?

Một đáp án thiết kế tốt phải giúp reviewer đánh giá cùng ba trục: **quyền hiệu lực**, **chi phí có giả định**, **phạm vi tác động cùng những điều chưa biết**.

## 24. Checklist trước khi công bố thao tác tự phục vụ

- [ ] Preview mô tả chính xác action, target, service owner và environment.
- [ ] Danh tính actor và quyền **hiệu lực** theo action/target/context được xác thực ở backend.
- [ ] Phân biệt `ALLOWED`, `DENIED`, `MAY_REQUEST`, `REQUIRES_APPROVAL` và `UNKNOWN` theo hợp đồng.
- [ ] Với cấp quyền IAM/network, hiển thị **quyền thay đổi trước/sau** và phạm vi principal/resource.
- [ ] Cost estimate có currency, kỳ tính, baseline, delta, assumptions, freshness và khoản chưa tính.
- [ ] Không trình bày chi phí chưa ước tính được thành 0.
- [ ] Quota, budget warning, hard guardrail và approval được phân biệt.
- [ ] Impact analysis phân biệt CREATE/UPDATE/REPLACE/DELETE; rủi ro phá hủy được ưu tiên hiển thị.
- [ ] Có thông tin về production, dữ liệu, dependency, downtime, rollback và unknowns khi liên quan.
- [ ] Các nguồn impact/cost/policy có độ mới và giới hạn được công bố khi ảnh hưởng quyết định.
- [ ] Preview read-only đúng như lời hứa, hoặc công khai side effect của reservation nếu có.
- [ ] Plan gắn với input/source revision, policy context và có cơ chế xử lý stale.
- [ ] Review/approval được gắn với chính thay đổi đã xem; thay đổi sau review được kiểm tra lại.
- [ ] Backend tái xác minh quyền, policy và quota tại thời điểm phù hợp trước thực thi.
- [ ] Portal, CLI, API và Git dùng chung domain contract, mã lỗi, cost assumptions và impact semantics.
- [ ] Nút xác nhận mô tả đúng hành động tức thời; sau đó có operation ID và tiến trình.
- [ ] Không tiết lộ credential hoặc metadata không được phép xem trong plan/diff/log.
- [ ] Có kiểm thử tác động, lỗi chi phí, quyền, race conditions, stale plan và thao tác phá hủy.
- [ ] Có telemetry, phản hồi developer và quy trình cải tiến dự báo so với thực tế.

## 25. Kết luận

Giao diện tự phục vụ tốt phải giúp developer **quyết định có hiểu biết trước khi thay đổi hệ thống**. Một màn hình "Xem trước" đáng tin trả lời rõ: **tôi có quyền làm gì, chi phí có thể tăng hoặc giảm ra sao, tài nguyên/dịch vụ/người dùng nào có thể bị ảnh hưởng và mức độ chắc chắn của dự báo**.

Khi IDP chuẩn hóa các thông tin này trong plan contract, service catalog, policy engine, cost model và impact analysis, portal, CLI, API và Git chỉ còn là các cách thể hiện phù hợp với từng hành trình. Người dùng được tự phục vụ trong phạm vi guardrail rõ ràng, còn nhóm platform giữ được khả năng truy vết, quản lý rủi ro và cải tiến **trải nghiệm nhà phát triển như một sản phẩm nội bộ**.
