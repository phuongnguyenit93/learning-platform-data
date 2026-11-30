# Đọc hóa đơn và phân biệt chi phí tài nguyên với truyền dữ liệu

> **Chương:** Quản lý chi phí  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — tìm hiểu triển khai và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền RAM, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless, tích hợp sự kiện; thực hành thiết kế hạ tầng an toàn, mở rộng được, có giám sát và kiểm soát chi phí.  
> **Phạm vi:** Đọc và giải thích hóa đơn Alibaba Cloud trong **Expenses and Costs**, tách phí tài nguyên khỏi phí truyền dữ liệu, phân tích billable items của ECS, EIP, CDT, NAT Gateway, ALB, OSS và các dịch vụ phụ trợ; thực hiện đối soát, truy tìm thay đổi chi phí và lập kế hoạch tối ưu. Giá trị tiền, số lượng và ID trong bài đều **giả lập**, không phải bảng giá hay hóa đơn của tài khoản thật.

Một ứng dụng thương mại điện tử chạy ổn định có thể vẫn tạo hóa đơn vượt dự toán. Kỹ sư thấy "đã mua ECS Subscription một năm" nhưng hóa đơn hàng tháng tiếp tục xuất hiện tiền **Internet data transfer**, **snapshot storage**, **EIP**, **ALB capacity** hoặc **OSS requests**. Nếu chỉ nhìn tổng số tiền và tên sản phẩm, đội rất dễ nhầm "Alibaba Cloud tính phí máy hai lần". Ngược lại, nếu chỉ tối ưu CPU/RAM mà bỏ qua egress, chi phí vẫn tăng theo lượng người dùng tải hình ảnh, hóa đơn PDF hoặc traffic liên vùng.

Nguyên tắc của bài: **Không suy ra phí từ tên tài nguyên; phải đọc billable item, billing method, usage quantity, đơn vị, billing period, resource ID và cấu trúc chiết khấu.** Một resource có thể phát sinh nhiều loại phí, và cùng một luồng request có thể đi qua nhiều dịch vụ, mỗi dịch vụ thu **những thành phần khác nhau**.

## 1. Mục tiêu học tập và tình huống

Sau bài học, người học có thể:

1. Phân biệt **monthly bill**, **billing details**, **split bill**, **cost details/amortized costs** và **invoice**, hiểu trường hợp nào dùng để thanh toán hay phân bổ chi phí nội bộ.
2. Đọc các trường account, region, product, billable item, resource ID, billing method, consumption time, quantity, unit, list price, discounts, amount payable.
3. Tách **resource capacity/instance fee**, **storage**, **request/operation**, **network processing**, **public Internet traffic**, **inter-region traffic** và **cross-service traffic**.
4. Giải thích sự khác biệt giữa **subscription**, **pay-as-you-go**, **pay-by-bandwidth**, **pay-by-data-transfer**, resource plans và savings plans.
5. Nhận diện những loại chi phí thường gây bất ngờ: ECS data disks/snapshots, EIP, NAT Gateway CU, ALB LCU, OSS Internet outbound, OSS CDN-origin và replication, CDT.
6. Lần theo chi phí từ billable item đến resource, cấu hình mạng, dashboard lưu lượng và thay đổi ứng dụng, tránh kết luận vội "hóa đơn bị tính trùng".
7. Đối soát một mẫu hóa đơn giả lập và đề xuất hành động tối ưu có chủ sở hữu, kiểm tra kết quả và guardrails.

**Tình huống:** Ứng dụng Java `orders-api` trên ECS/ACK được phân phối qua ALB, lưu hóa đơn và ảnh sản phẩm trên OSS, tải package qua NAT Gateway, truy cập RDS trong VPC và đồng bộ dữ liệu tới một region khác. Tháng này tổng tiền tăng 40%. Đội cần xác định tăng do **thêm tài nguyên/cấu hình cố định**, do **traffic/request thực tế**, hay do **resource plan hết hạn/không còn khấu trừ**.

## 2. Ngôn ngữ của một hóa đơn cloud

### 2.1. Năm tầng thông tin

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Account và kỳ** | Ai bị tính phí? Trong khoảng thời gian nào? | Account production, billing month 11/2026 |
| **Product/service** | Dịch vụ Alibaba Cloud nào lập dòng phí? | ECS, OSS, EIP, NAT Gateway, ALB, CDT |
| **Billable item** | Thực sự thu tiền cho việc gì? | ECS instance specification, disk capacity, Internet outbound GB, ALB LCU |
| **Resource/usage** | Resource nào, ở region nào, tiêu thụ bao nhiêu, đơn vị gì? | Một instance `i-...` chạy 720 instance-hours; một EIP có 200 GB outbound |
| **Settlement** | Phí trước giảm giá, khấu trừ, coupon, thuế, số phải trả? | List price, discount, resource-plan deduction, payable |

**Product ≠ Billable item.** Một ECS instance có thể có CPU/RAM, hệ điều hành/image, system disk, data disk, public bandwidth, snapshot và chi phí phụ trợ khác. Không có quy tắc "mỗi ECS chỉ xuất hiện một dòng phí".

**Resource ID ≠ business service.** Một service `orders-api` có thể dùng nhiều instance, ALB, NAT, OSS và RDS. Muốn tính tổng tiền service cần ánh xạ **nhiều dòng hóa đơn** tới owner/cost center, không chỉ lọc theo tên `orders-api`.

### 2.2. Những thuật ngữ cần tách bạch

| Thuật ngữ | Ý nghĩa | Dễ nhầm với |
| --- | --- | --- |
| **Billing month** | Tháng hóa đơn được tập hợp/theo kỳ thanh toán | Thời điểm chính xác traffic xảy ra |
| **Consumption time / billing period** | Thời gian phát sinh sử dụng hoặc kỳ ghi nhận sản phẩm | Ngày hóa đơn hoàn tất |
| **Billing method** | Cách thanh toán subscription/pay-as-you-go | Kiểu tính mạng pay-by-bandwidth/pay-by-data-transfer |
| **Usage quantity** | Lượng tài nguyên/traffic/request trong đơn vị cụ thể | Lượng dữ liệu của ứng dụng ở log không cùng định nghĩa |
| **Unit price / price unit** | Giá cho mỗi đơn vị tính phí trong phạm vi vùng/mức tier | Số tiền cuối cùng sau khuyến mại |
| **List price / pretax amount** | Thành phần giá trước khấu trừ (theo field của report) | Amount payable |
| **Discount / coupon / resource-plan deduction** | Các loại điều chỉnh giá, khấu trừ | Độ giảm của lượng sử dụng thực |
| **Payable amount** | Số tiền phải trả sau các điều chỉnh tương ứng | Giá niêm yết, số tiền đã thanh toán |
| **Amortized cost** | Phân bổ khoản trả trước lên thời gian/resource sử dụng | Dòng tiền đã trả trong tháng |
| **Split bill / cost allocation** | Phân bổ chi phí cho team/project/resource nhỏ hơn | Hóa đơn pháp lý để đối soát thanh toán |

Các nhãn trường khác nhau giữa phiên bản **Bill Details (Legacy)** và **Bill Details (New)**. Đừng dựa vào tên cột của một screenshot cũ. Hãy xác nhận version console/báo cáo, đơn vị, cách tính và quy tắc làm tròn khi xuất CSV.

### 2.3. Subscription và pay-as-you-go

- **Subscription:** Trả trước cho gói được mua trong thời hạn; khoản mua mới/gia hạn xuất hiện trong kỳ thanh toán tương ứng. Không có nghĩa mọi resource đi kèm đều được trả trước.
- **Pay-as-you-go:** Dùng trước, tính theo lượng thực tế, chu kỳ có thể là giờ/ngày/tháng tùy sản phẩm. Khi dừng hoặc xóa resource, cần xem **thời điểm dừng tính phí** và các khoản còn lưu (disk, snapshot, backup, EIP).
- **Mixed billing:** Một instance có thể subscription, nhưng EIP pay-as-you-go, snapshot storage trả theo dung lượng và external bandwidth/traffic phát sinh ngoài gói vẫn tính riêng.
- **Savings plan/resource plan:** Mua cam kết/định mức để khấu trừ loại usage đủ điều kiện. Hết hạn, hết quota hoặc usage không thuộc phạm vi sẽ phát sinh pay-as-you-go. Khi so sánh cost qua tháng phải xét **coverage và utilization** của các plan.

**Ví dụ:** Đã mua một ECS instance theo subscription 12 tháng, nhưng nếu public IPv4 bandwidth được đặt **pay-by-data-transfer**, phần outbound Internet vẫn có thể tạo dòng phí theo sử dụng. Tương tự disk, snapshot, EIP hoặc NAT không nhất thiết nằm trong khoản subscription của compute.

### 2.4. Bill hiện tại có thể chưa phải số quyết toán cuối

Tài liệu **Expenses and Costs – View and analyze bills** cập nhật tháng 10/2026 cho biết:

- Monthly bill và Billing Details tổng hợp chính thức được tạo theo lịch vào đầu tháng sau; với phiên bản được tài liệu này mô tả, mốc là **12:00 ngày 3 (UTC+8)** tháng kế tiếp cho các loại báo cáo đó và **12:00 ngày 4 (UTC+8)** cho split bill.
- Phí pay-as-you-go có thể xuất hiện **trễ vài phút đến vài giờ** theo sản phẩm, và báo cáo tháng hiện tại chưa chắc là số cuối.
- Một số trang tài liệu/version cũ có mốc sinh báo cáo khác, do đó phải **kiểm tra trang báo cáo và phiên bản giao diện đang dùng** khi chốt đối soát.
- Mốc thời gian của bill được trình bày theo **UTC+8 (Beijing Time)**, còn log/monitoring ứng dụng có thể dùng UTC hoặc `Asia/Ho_Chi_Minh` (UTC+7). Phải chuyển múi giờ trước khi ghép với sự kiện deployment.

Ví dụ traffic tăng lúc **23:30 ngày 28/11 giờ Việt Nam** có thể hiển thị là **00:30 ngày 29/11 UTC+8** trong bộ lọc billing. Tìm sai ngày sẽ dễ kết luận không có liên hệ giữa deployment và chi phí.

## 3. Đi đến đúng màn hình Alibaba Cloud Expenses and Costs

### 3.1. Bill Overview, Bill Details, Split Bill và Cost Details

| Màn hình | Mục đích đúng | Không nên dùng để |
| --- | --- | --- |
| **Bill Overview / Monthly Bill** | Xem tổng phí, phải trả, theo account, product, billing month, status thanh toán | Kết luận nguyên nhân một request/network path |
| **Bill Details** | Xem product, billable item, usage, thời điểm, đơn vị, region, instance/resource ID, discount | Phân bổ mọi dòng chi phí tới team khi không có tags/owner |
| **Split Bill** | Phân bổ chi phí theo resource/subresource, tag, resource group, cost center tùy hỗ trợ | Làm căn cứ duy nhất cho thanh toán chính thức |
| **Cost Details** | Phân tích chi phí từng cloud resource và amortization ở phiên bản mới được bật | Chuyển thành số hóa đơn để hạch toán khi chức năng nói rõ chỉ dành phân tích |
| **Cost Analysis/Cost Center** | Xem xu hướng, phân nhóm spending, lập budget và showback | Tự chứng minh traffic bên dưới một khoản egress |
| **Product Usage/Monitoring** | Xem bytes, băng thông, request, CPU và event logs | Thay thế cột payable, khấu trừ và unit price trên hóa đơn |

**Quan trọng cho 2026:** Alibaba Cloud đang triển khai **Bill Details phiên bản mới theo từng nhóm tài khoản**; màn hình và lịch sử có thể không giống nhau. Một số mục như **Cost Details** chỉ có sau khi account được nâng cấp và không tự có dữ liệu lịch sử trước ngày nâng cấp. Không yêu cầu người học tìm một menu chưa được kích hoạt như thể tài khoản nào cũng có.

### 3.2. Quy trình 10 bước đọc một dòng phí

1. Vào Alibaba Cloud console → **Expenses and Costs → Bills → Bill Details** (hoặc giao diện tương đương).
2. Chọn account/currency và **billing month**, ghi lại ngày phân tích và phiên bản báo cáo.
3. Chuyển từ tổng tháng sang **daily details** hoặc **billing period** theo độ phân giải được hỗ trợ để xem khi nào chi phí tăng.
4. Lọc **product** (ECS, OSS, EIP/CDT, NAT, ALB...), nhưng giữ cả **các sản phẩm liên quan** để không bỏ mất network charges.
5. Bật cột **billable item/product detail**, **billing method**, **billing item/resource ID**, **region**, **usage**, **unit**, **unit price**, **list price** và **payable** phù hợp phiên bản.
6. Đọc đơn vị lượng: **instance-hour**, **GB-month**, **GB**, **requests**, **capacity units**, **Mbps-hours** hoặc đơn vị sản phẩm xác định. Không gộp số lượng khác đơn vị.
7. Kiểm tra **discount, resource plan/savings plan, coupon và adjustments**, rồi xác định số phải trả thực tế theo quy tắc report.
8. Mở resource ID trong dịch vụ sở hữu; lấy billing model, instance state, associated EIP, load balancer, bucket hoặc disk.
9. Đối chiếu CloudMonitor/SLS/Access logs/ACR/OSS/CDT metrics theo **cùng thời gian, cùng region và cùng resource** để điều tra usage tăng.
10. Xuất file **CSV từ Bill Details** và lưu bộ lọc, phiên bản hóa đơn, nguồn/đơn vị, người đối soát; nếu cần chia team, xem thêm Split Bill/Cost Allocation Tags.

Với Bill Details phiên bản mới, theo tài liệu Alibaba Cloud, cột **Resource Group** không còn được đặt trực tiếp trong Bill Details; thông tin phân bổ theo Resource Group được lấy ở **Split Bill**. Nếu chỉ tìm Resource Group trong Bill Details và không thấy, đó có thể là khác biệt báo cáo, không phải resource group bị xóa.

### 3.3. Quyền đọc hóa đơn

Một RAM user không tự động có quyền xem dữ liệu billing. Theo tài liệu Expenses and Costs, có thể dùng chính sách **`AliyunBSSReadOnlyAccess`** cho trường hợp đọc hóa đơn; với doanh nghiệp nên giới hạn theo vai trò và phạm vi thông tin tài chính được phép. Người đọc hóa đơn **không** cần quyền thay đổi ECS/EIP/NAT hoặc xóa resource.

Lưu ý dữ liệu billing có thể chứa account/resource identifiers và thông tin thương mại; hạn chế chia sẻ CSV công khai. Khi dạy/lab, dùng dữ liệu giả hoặc báo cáo đã ẩn định danh, không đưa số thẻ, invoice number, account IDs thật vào bài.

## 4. Phân biệt các nhóm chi phí trước khi phân tích

### 4.1. Một taxonomy thực dụng

| Nhóm chi phí | Đơn vị thường gặp | Cơ chế phát sinh | Ví dụ |
| --- | --- | --- | --- |
| **Compute capacity** | instance-hour, vCPU/memory-hour, subscription term | Resource được tạo/cấp phát hoặc sử dụng theo mô hình sản phẩm | ECS instance specification, ACK/SAE compute |
| **Block/file/object storage** | GB-month, GB-hour, số GB phiên bản | Dung lượng và thời gian giữ | ESSD, NAS, OSS Standard, ECS snapshot |
| **Operations/request** | API request, PUT/GET, operations | Số request, loại thao tác | OSS requests, DB requests theo sản phẩm |
| **Network service capacity** | giờ instance, LCU, CU, connection/processed bytes | Phí để duy trì hoặc xử lý traffic trong gateway/load balancer | ALB instance+LCU, NAT instance+CU |
| **Public Internet data transfer** | GB outbound hoặc Mbps theo gói | Byte đi ra Internet hoặc băng thông cấp phát | ECS static IP, EIP, OSS Internet outbound, CDN |
| **Inter-region transfer** | GB giữa các region | Chuyển dữ liệu giữa region qua sản phẩm tính phí | CDT/CEN/peering, OSS replication |
| **Value-added services** | theo loại dịch vụ | Tăng tốc, xử lý ảnh, log, antivirus, backup | OSS Transfer Acceleration/image processing, Cloud Backup |
| **Commitment/discounts** | số tiền/định mức khấu trừ | Giảm/bao phí nếu đủ điều kiện, không làm mất usage | Savings plans, resource plans, coupons |

**Ba lỗi phổ biến:**

1. Thấy `ECS` rồi tưởng **tất cả** là CPU/RAM. System disk/data disk, image, snapshot hoặc Internet bandwidth có dòng riêng.
2. Thấy `OSS` rồi tưởng tất cả là dung lượng lưu trữ. OSS cũng tính **GET/PUT**, outbound Internet, CDN back-to-origin, replication và tính năng tăng cường theo cách riêng.
3. Thấy `ALB` hoặc `NAT` rồi coi tất cả là tiền Internet. ALB/NAT có **phí dịch vụ xử lý**; phí EIP/CDT có thể hiện dưới sản phẩm khác.

### 4.2. Resource fee và transfer fee có thể cùng tồn tại

Một đường request ví dụ:

~~~mermaid
flowchart LR
    User["Khách hàng Internet"] --> EIP["EIP / public network"]
    EIP --> ALB["ALB"]
    ALB --> API["ECS / ACK: orders-api"]
    API --> RDS["RDS trong VPC"]
    API --> OSS["OSS bucket"]
    API --> NAT["NAT Gateway / EIP"]
    NAT --> Partner["API đối tác Internet"]
    OSS --> CDN["CDN edge, nếu bật"]
    CDN --> User
~~~

Bản đồ là **sơ đồ kiến trúc minh họa**, không phải claim mọi đường nối đều đồng thời được tính phí. Cần xác định **luồng dữ liệu thật** theo endpoint, listener, target group, route table, NAT SNAT, OSS Internet/internal endpoint và cấu hình CDT.

Ví dụ với public ALB, có thể thấy **ALB instance fee**, **LCU fee** và **Internet transfer fee qua EIP**. Cùng lượng traffic tạo hai loại chi phí vì chúng đại diện hai dịch vụ khác nhau, **không** phải hai lần tính cùng một "GB Internet" ở hai sản phẩm. Để phát hiện tính trùng thật, phải kiểm tra **metric metering và định nghĩa billable item**, không chỉ cộng số GB từ các dashboard khác nhau.

## 5. Phí ECS: instance, disks, snapshot và public bandwidth

Theo tài liệu Alibaba Cloud ECS Billing Overview và Public Network Bandwidth Billing:

| Thành phần | Lý do phát sinh | Cần đọc trên bill |
| --- | --- | --- |
| **Instance specification** | CPU/memory/instance type được cấp theo subscription hoặc pay-as-you-go | Instance ID, type, payment mode, billed duration |
| **System/data cloud disks** | Dung lượng và/hoặc hiệu năng disk theo loại | Disk ID, disk type, GB, PL/burst/IOPS nếu tính thêm |
| **Image/software** | OS hoặc marketplace license có phí | Image/license billable item và purchase model |
| **Public bandwidth** | Static public IPv4 outbound hoặc bandwidth cam kết | Pay-by-traffic vs pay-by-bandwidth, usage GB hoặc Mbps/time |
| **Snapshots** | Dung lượng snapshot được giữ theo thời gian | Snapshot/region, storage amount, retention |
| **Attached networking** | EIP, NAT, load balancer độc lập | Dòng phí ở sản phẩm EIP/NAT/ALB tương ứng |

**Một instance subscription vẫn có thể bị tính phí theo sử dụng.** Ví dụ automatic snapshot storage, ESSD AutoPL capacity/provisioned performance/burst, attached pay-as-you-go EIP hoặc static public IP pay-by-traffic.

### 5.1. Public IPv4 của ECS: trả theo bandwidth hay traffic?

- **Pay-by-bandwidth:** Phí dựa trên **mức băng thông được cấp và thời gian sử dụng**, không phải số GB truyền thực tế. Mô hình này vẫn có thể tạo phí khi traffic thấp.
- **Pay-by-traffic / pay-by-data-transfer:** Phí dựa trên **lượng outbound Internet** thực tế, còn **peak bandwidth** cấu hình là giới hạn tốc độ/peak cho phép, không phải số GB đã dùng; peak không bảo đảm băng thông ổn định.
- Với **static public IPv4 gắn trực tiếp ECS**, tài liệu ECS công bố **inbound Internet data transfer miễn phí** và phí tính outbound theo cơ chế tương ứng. Đây là **quy tắc của đường static public IPv4**, không nên suy ra mọi network product đều giống hệt.
- Nếu ECS truy cập Internet qua **EIP, NAT Gateway hoặc IPv6**, xem **billing rules của chính sản phẩm đó**. Tránh áp nhãn "ECS static IP" cho một EIP/IPv6 hoặc NAT.

**Ví dụ:** Một instance đã trả trước compute nhưng chạy endpoint tải file tạo 200 GB egress qua static public IP pay-by-traffic. Hóa đơn có thể có một khoản compute được ghi vào tháng mua và khoản traffic trong tháng dùng. Không phải ECS đang tính lại vCPU.

### 5.2. Snapshot không tự biến mất khi instance dừng

Một máy ECS bị stop có thể giảm/khác phí compute theo instance type và setting, nhưng **cloud disk, snapshot và những network resources còn giữ** vẫn có thể phát sinh phí. Giải quyết bill phải nhìn trạng thái từng resource: disk, EIP, public bandwidth, snapshot, custom image, data transfer, chứ không chỉ nút Stop trong ECS console.

### 5.3. Gợi ý điều tra "ECS tăng phí"

1. Filter ECS product và instance ID theo bill month/day.
2. Nhìn **instance-hour** tăng hay **disk/IOPS/snapshot GB** tăng?
3. Kiểm tra event resize instance, thêm ESSD, bật snapshot policy và tạo custom image.
4. Nếu tăng network, xác định đang dùng **static public IP hay EIP/NAT**, vì billable item có thể nằm sản phẩm khác.
5. Đối chiếu deployment change, số ECS nodes tăng do autoscaling, image pull và network egress từ request log.
6. Không xóa instance chỉ vì hóa đơn: cần xem owner, RDS dependency, business SLO và backup/retention.

## 6. EIP và CDT: đếm byte Internet đúng sản phẩm

### 6.1. EIP có thể có nhiều dòng phí

**Elastic IP Address (EIP)** là public IP có thể gắn với tài nguyên được hỗ trợ. Billing tùy payment/bandwidth method:

| Kiểu | Khoản thường phát sinh | Lưu ý |
| --- | --- | --- |
| EIP pay-as-you-go, **pay-by-data-transfer** | Outbound Internet GB và phí EIP configuration/retention nếu áp dụng | Inbound miễn phí theo quy tắc EIP; băng thông peak không phải tiền GB |
| EIP pay-as-you-go, **pay-by-bandwidth** | Bandwidth capacity fee theo thời gian và phí EIP config nếu áp dụng | Phí không tỷ lệ tuyến tính với GB thực tế |
| EIP subscription, pay-by-bandwidth | Khoản trả trước theo gói/term | Cần kiểm tra add-on và các sản phẩm kết nối |

Không thấy số tiền EIP data transfer ở bill EIP **không chứng minh transfer miễn phí**: tùy account đã nâng cấp, phí có thể được ghi trên **CDT**. Cũng không xem EIP fee đã bao gồm ALB/NAT service processing.

### 6.2. Cloud Data Transfer (CDT) là gì?

**Cloud Data Transfer (CDT)** là dịch vụ **thống nhất billing** cho data transfer của các sản phẩm đủ điều kiện. Theo tài liệu CDT cập nhật tháng 9/2026:

- CDT tính phí **pay-as-you-go** cho Internet transfer và **inter-region transfer** của các sản phẩm được hỗ trợ.
- Internet traffic của một số sản phẩm được **gộp theo region** để tính giá theo tiers; inter-region transfer được tính theo quy tắc riêng, **không** áp dụng Internet tier.
- Có sản phẩm tính **outbound traffic**, có sản phẩm tính **hướng có lượng lớn hơn (dominant direction)**. Không được dùng một công thức chung cho toàn bộ CDT.
- CDT **chỉ xử lý billing data transfer**; cấu hình băng thông, instance và throttling vẫn nằm trong console của ECS/EIP/CEN/GA...
- Việc dịch vụ cụ thể có dùng CDT hay chưa tùy trạng thái **upgrade/enablement** và lộ trình hỗ trợ của sản phẩm. Không giả định bật một service trong CDT thì mọi resource và mọi loại băng thông tự đổi ngay.
- Với tính năng Internet transfer, tài liệu CDT 2026 có nói tới **quota miễn phí theo khu vực** và pricing tiers; các quy tắc có điều kiện, do đó phải kiểm tra trạng thái CDT/region, usage và billable item trước khi áp quota vào dự toán.

**Đặc biệt:** Một bill sau khi nâng cấp CDT có thể chuyển từ product `EIP` hoặc `ECS outbound` sang product `CDT` cho cùng **loại truyền dữ liệu**, trong khi phí EIP configuration hoặc ALB instance vẫn xuất hiện ở sản phẩm gốc. Không so sánh "EIP tháng này giảm" mà bỏ qua CDT tăng; phải cộng đúng **network cost group**.

### 6.3. Inbound và outbound: luôn đứng từ phía tài nguyên được tính

| Luồng | Góc nhìn | Nhận định |
| --- | --- | --- |
| Người dùng upload file lên server ECS public IPv4 | **Inbound tới ECS** | Static ECS public IPv4 inbound thường không bị tính theo Internet GB, nhưng có phí dịch vụ khác |
| Người dùng download 2 GB từ ECS public IPv4 | **Outbound từ ECS** | Có thể bị tính theo bandwidth/traffic method |
| Ứng dụng ECS gọi API đối tác qua EIP/NAT | Request outbound và response inbound qua gateway | Kiểm tra EIP/CDT/NAT metering; không tự dùng tổng byte hai chiều làm Internet outbound |
| Client download file từ OSS Internet endpoint | **Outbound từ OSS ra Internet** | Có thể có OSS Internet outbound fee và OSS request fee |
| CEN chuyển dữ liệu từ region A sang B | **Inter-region** | Kiểm tra CDT/CEN billing và hướng dữ liệu được tính |

**Không lấy RX+TX của NIC rồi nhân một giá Internet GB**. Hệ điều hành có thể đếm private VPC traffic, loopback, retry, retransmission hoặc traffic cả hai chiều, trong khi billing chỉ áp dụng một hướng/điểm đo/đơn vị theo sản phẩm. Phải chọn metric tương ứng với billable item.

## 7. NAT Gateway và ALB: phí xử lý không phải phí Internet

### 7.1. NAT Gateway có hai lớp dịch vụ và mạng

Với **Internet NAT Gateway**, theo tài liệu cập nhật tháng 10/2026:

1. **Instance fee:** phí duy trì NAT Gateway theo giờ.
2. **Capacity Unit (CU) fee:** phí xử lý traffic qua NAT, theo cách đo CU của sản phẩm.
3. **EIP/data transfer fee:** nếu NAT ra Internet bằng EIP, phần Internet outbound được tính theo EIP/CDT/bandwidth method.

Do đó một workload ECS gọi API đối tác qua NAT có thể làm tăng **NAT CU** và **EIP/CDT outbound**. Đó là hai lớp giá khác nhau. Phí NAT instance có thể xuất hiện ngay cả khi không có lượng traffic lớn; CU tăng khi dữ liệu được xử lý tăng.

Tài liệu NAT Gateway hiện hành nêu việc tính **CU theo lượng traffic xử lý** từ cuối tháng 9/2025; khi xem hóa đơn cũ hơn, cần đối chiếu quy tắc từng giai đoạn. Không dùng số kết nối mới/concurrent connections theo quy tắc cũ để giải thích CU hiện tại mà không kiểm tra kỳ.

**Đừng gộp tất cả bytes NAT thành Internet outbound:** NAT gateway có thể xử lý cả hướng đi và về, trong khi phí Internet của EIP/CDT thường xét hướng outbound. Hai phần có điểm đo khác nhau.

### 7.2. Application Load Balancer (ALB)

Với ALB public:

| Thành phần | Cơ chế | Phân tích |
| --- | --- | --- |
| **ALB instance fee** | Phí tồn tại instance theo giờ | Tăng khi tạo thêm ALB hoặc duy trì lâu hơn |
| **ALB LCU fee** | Load Balancer Capacity Unit phản ánh một số chỉ tiêu load | Tăng theo connection/request/bytes/rules theo cách định nghĩa của sản phẩm |
| **Internet data transfer** | Public ALB thông qua EIP | Có thể nằm trên EIP/CDT, không nằm trong ALB LCU fee |

**ALB nội bộ** cũng có instance/LCU fee nhưng không phát sinh public ALB Internet egress theo đường này. Chuyển một ALB public sang private có thể thay phí network, nhưng cần xem kiến trúc truy cập và không làm gián đoạn khách hàng.

Một số hệ thống có WAF/CDN hoặc nhiều ALB server groups. Không cộng cùng một byte traffic từ ALB LCU và EIP như hai lần phí GB: LCU là **đơn vị capacity processing**, còn EIP/CDT là **Internet transfer**. Cả hai có thể được tính do cùng request nhưng theo billable items khác nhau.

### 7.3. Bảng đối chiếu traffic path

| Đường truyền thực tế | Dòng phí cần tìm | Điểm thường gây hiểu lầm |
| --- | --- | --- |
| Internet → public ALB → ECS/ACK → trả response | ALB instance/LCU + EIP/CDT outbound | ECS backend không nhất thiết tự có một khoản outbound public IP cho cùng response |
| ECS → NAT → Internet API | NAT instance/CU + EIP/CDT | NAT CU không phải toàn bộ chi phí Internet GB |
| Client → OSS Internet endpoint | OSS request + OSS Internet outbound | Không tự đưa phí này sang ECS public bandwidth |
| Cloud service → OSS internal endpoint cùng phạm vi hỗ trợ | OSS requests/storage, kiểm tra network đặc thù | Internal transfer có thể miễn phí trong quy tắc OSS, request vẫn tính |
| Region A → Region B qua CEN/peering | CEN/CDT inter-region transfer + tài nguyên kết nối liên quan | Không đồng nhất với Internet outbound |
| OSS origin → CDN edge → người dùng | OSS origin-to-CDN + CDN delivery/requests theo sản phẩm | Hai chặng truyền dữ liệu và dịch vụ khác nhau |

## 8. OSS: lưu trữ, request, outbound và replication

Tài liệu **Object Storage Service Billing Overview** cập nhật tháng 9/2026 phân biệt các loại billable items cơ bản và gia tăng. Không thể dự đoán bill OSS từ dung lượng bucket đơn thuần.

### 8.1. Bốn nhóm phí quan trọng

| Nhóm | Ví dụ loại usage | Ý nghĩa |
| --- | --- | --- |
| **Storage** | GB-month lưu object theo storage class và retention | Dữ liệu vẫn tạo phí dù không có download |
| **Request** | PUT, GET, LIST và thao tác khác, quy tắc theo class/API | Nhiều request file nhỏ có thể tạo phí dù tổng GB nhỏ |
| **Traffic** | Internet outbound GB; origin-to-CDN; cross-region replication | Chi phí di chuyển bytes qua các đường được tính |
| **Value-added** | Transfer Acceleration, image processing, lifecycle hoặc chức năng khác | Các khoản phụ tùy tính năng bật |

Dùng đúng **storage class** để so sánh Standard/Infrequent Access/Archive/Cold Archive: class ít truy cập có thể có phí retrieval, minimum storage duration hoặc điều kiện riêng. Không chỉ nhìn giá GB-month thấp rồi kết luận tổng phí giảm.

### 8.2. Internet endpoint và internal endpoint

- Truy cập/download OSS qua **Internet endpoint** thường có **Internet outbound traffic fee** đối với byte đi ra Internet; request tương ứng cũng có thể tính phí.
- Theo tài liệu **OSS traffic fees**, outbound qua **internal endpoint** trong phạm vi nội bộ được hỗ trợ **không bị tính Internet outbound traffic fee của OSS**, nhưng lưu trữ và request vẫn có thể tính phí.
- Endpoint phải đúng **region và phạm vi mạng được hỗ trợ**. Một ECS/ACK trong VPC không tự bảo đảm SDK đang dùng internal endpoint; kiểm tra endpoint thực tế, DNS, NAT và logs.
- OSS **CDN origin traffic** là chặng CDN edge lấy dữ liệu từ OSS, có thể có khoản phí riêng ngoài CDN delivery tới khách hàng.
- **Cross-region replication** có thể có phí transfer cộng storage và request tại đích; không nhầm với traffic nội vùng miễn phí.

**Ví dụ:** Một batch job Java ở ECS tải 1.000 file từ OSS. Nếu SDK dùng Internet endpoint, có thể tạo OSS Internet outbound dù workload đều nằm Alibaba Cloud. Chuyển sang internal endpoint đúng region có thể giảm **phí Internet outbound trên đường đó**, nhưng phải kiểm tra yêu cầu security/VPC connectivity, không hứa giảm toàn bộ phí OSS hay chi phí NAT khác.

### 8.3. Vì sao OSS storage giảm nhưng hóa đơn OSS vẫn tăng?

- Khách hàng download nhiều PDF/hình ảnh hơn → **Outbound Internet GB tăng**.
- Một crawler hoặc ứng dụng lỗi lặp GET/LIST → **Request count tăng**.
- Bật image processing hoặc Transfer Acceleration → **Value-added items xuất hiện**.
- Kích hoạt cross-region replication → **Replication traffic** và storage ở region đích tăng.
- Data lifecycle chuyển sang Infrequent Access/Archive nhưng retrieval nhiều → phí retrieval/độ trễ phát sinh.
- Bật CDN nhưng cache hit ratio thấp → CDN phải fetch origin nhiều, tăng origin traffic/request.

Cần xem **billable item và usage quantity** để phân biệt. Tổng dung lượng bucket không đủ để giải thích mọi nguyên nhân.

## 9. Đọc một hóa đơn giả lập từ đầu đến cuối

Để thấy vì sao "tổng tiền tăng" không thể giải thích bằng một cột CPU, xem ví dụ sau. Tất cả đơn giá, số lượng và giá trị tính bằng **USD chỉ nhằm học phép đối soát**; không phản ánh giá Alibaba Cloud của bất kỳ region nào, không bao gồm tax, discount và không áp dụng miễn phí CDT.

### 9.1. Bill Details tổng hợp theo billable item

| Dòng | Product/billable item | Usage | Đơn giá **giả lập** | Thành tiền (USD) | Nhóm diễn giải |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | ECS instance capacity | 1.440 instance-hour | 0,08 USD/giờ | 115,20 | Compute |
| 2 | ECS cloud disks | 200 GB-month | 0,10 USD/GB-month | 20,00 | Storage |
| 3 | ECS snapshots | 60 GB-month | 0,05 USD/GB-month | 3,00 | Backup storage |
| 4 | ALB instance | 720 instance-hour | 0,01 USD/giờ | 7,20 | Network service |
| 5 | ALB capacity units | 120 LCU-hour | 0,04 USD/LCU-hour | 4,80 | Processing |
| 6 | NAT Gateway instance | 720 instance-hour | 0,02 USD/giờ | 14,40 | Network service |
| 7 | NAT Gateway capacity units | 500 CU | 0,02 USD/CU | 10,00 | Processing |
| 8 | EIP/CDT Internet outbound | 300 GB | 0,08 USD/GB | 24,00 | **Data transfer** |
| 9 | OSS storage | 500 GB-month | 0,02 USD/GB-month | 10,00 | Storage |
| 10 | OSS API requests | 3.000.000 requests | 0,0004 USD/1.000 requests | 1,20 | Operations |
| 11 | OSS Internet outbound | 100 GB | 0,08 USD/GB | 8,00 | **Data transfer** |
| 12 | Inter-region transfer | 50 GB | 0,04 USD/GB | 2,00 | **Data transfer** |
| | **Tổng giả lập trước giảm giá** | | | **219,80** | |

**Giải thích phạm vi không trùng lặp của mẫu:**

- Dòng 8 là traffic Internet qua **EIP/CDT**, ví dụ phần phản hồi từ ALB và các cuộc gọi Internet qua NAT. Không giả định 300 GB lại bị thu thêm một phí public egress ECS cho đúng cùng network path.
- Dòng 11 là **OSS Internet outbound trực tiếp** từ OSS theo đường download riêng, không nằm trong 300 GB ở dòng 8. Nếu một luồng thực tế được proxy qua ECS/ALB, phải xác định từng chặng và billable item thật.
- Dòng 12 là dữ liệu qua một **kết nối inter-region có tính phí**, không phải chặng OSS Internet download ở dòng 11.
- Lượng `CU` và `LCU-hour` ở bảng là **đơn vị đo giả lập** nhằm luyện phân loại; cách làm tròn, điểm đo và công thức chính thức của NAT/ALB có quy tắc riêng.
- Thực tế nhiều báo cáo có nhiều dòng trên cùng resource, tiered pricing, tier usage, discounts và taxes; bảng này cố tình đơn giản để học.

### 9.2. Phân nhóm lại để tránh nhầm "network service" và "network transfer"

| Nhóm phân bổ | Các dòng | Tổng USD |
| --- | --- | ---: |
| **Compute** | 1 | 115,20 |
| **Storage, kể cả backup** | 2, 3, 9 | 33,00 |
| **Network service & processing** | 4, 5, 6, 7 | 36,40 |
| **Network/data transfer** | 8, 11, 12 | 34,00 |
| **Operations/request** | 10 | 1,20 |
| **Tổng** | 1–12 | **219,80** |

Dù các mục **ALB LCU** và **NAT CU** biến động khi traffic tăng, chúng vẫn là **phí processing/service capacity**, không nên cộng thẳng vào "GB Internet outbound". Nếu câu hỏi là "chi phí nào tăng theo traffic", có thể nhìn thêm nhóm processing. Nếu câu hỏi là "Internet egress bill là bao nhiêu", chỉ lấy đúng các dòng data transfer thuộc đường Internet được tính.

Cách đọc này giúp trả lời hai câu hỏi khác nhau:

- **Chi phí tài nguyên/công suất:** Phải trả bao nhiêu để cấp phát compute, disk, ALB, NAT và các capacity units?
- **Chi phí truyền dữ liệu:** Phải trả bao nhiêu cho bytes di chuyển qua Internet/giữa vùng theo network billing rule?

Không dùng thuật ngữ "network cost" mà không định nghĩa nó bao gồm **data transfer only** hay **data transfer + network service/processing**.

### 9.3. Công thức đối soát một dòng

Với đơn giá phẳng và chưa có discount:

~~~text
raw_charge = billed_usage_quantity * price_per_billing_unit

payable = raw_charge
          - eligible_discounts
          - resource_plan_or_savings_plan_deductions
          - eligible_coupon_deductions
          + adjustments_or_taxes_where_applicable
~~~

Công thức là **minh họa nguyên tắc**, không được dùng để tự tính thuế/discount như công thức chính thức của mọi sản phẩm. Trên báo cáo thực, tier, làm tròn, khấu trừ, coupon và thứ tự settlement phải lấy **đúng field trong report** và tài liệu billing phiên bản đó. Với subscription, số tiền mua một kỳ có thể được ghi vào tháng thanh toán, còn chi phí phân bổ để quản trị được spread ra các tháng sử dụng.

Ví dụ dòng OSS requests:

~~~text
3.000.000 requests / 1.000 requests * 0,0004 USD = 1,20 USD
~~~

Đơn vị quan trọng: 0,0004 USD **cho 1.000 requests**, không phải cho 1 request. Nếu đọc nhầm, kết quả sẽ sai 1.000 lần.

### 9.4. CSV đầu vào luyện phân tích

~~~csv
billing_month,product,billable_item,resource_alias,quantity,unit,unit_price_usd,amount_usd,cost_category
2026-11,ECS,instance-capacity,orders-api-ecs,1440,instance-hour,0.08,115.20,compute
2026-11,ECS,cloud-disk,orders-api-disks,200,GB-month,0.10,20.00,storage
2026-11,ECS,snapshot-storage,orders-snapshots,60,GB-month,0.05,3.00,storage
2026-11,ALB,instance-fee,orders-public-alb,720,instance-hour,0.01,7.20,network-service
2026-11,ALB,lcu-fee,orders-public-alb,120,LCU-hour,0.04,4.80,processing
2026-11,NAT,instance-fee,egress-nat,720,instance-hour,0.02,14.40,network-service
2026-11,NAT,cu-fee,egress-nat,500,CU,0.02,10.00,processing
2026-11,CDT,eip-internet-outbound,orders-egress,300,GB,0.08,24.00,data-transfer
2026-11,OSS,storage,invoice-bucket,500,GB-month,0.02,10.00,storage
2026-11,OSS,requests,invoice-bucket,3000000,request,0.0000004,1.20,operations
2026-11,OSS,internet-outbound,invoice-bucket,100,GB,0.08,8.00,data-transfer
2026-11,CDT,inter-region,orders-replication-link,50,GB,0.04,2.00,data-transfer
~~~

Đây là **CSV tự tạo**, không phải mẫu export chính thức của Alibaba Cloud. Tên các cột/alias do bài học đặt. Dòng request trong CSV ghi **USD/request** là `0.0000004` (tương đương 0,0004 USD/1.000 requests ở bảng). Khi dùng Bill Details export thật, giữ **đơn vị nguyên bản và mã billable item**; chỉ chuyển đổi để phân tích sau khi đã lưu raw data.

## 10. Đối soát hóa đơn thật: dữ liệu, khóa và các bẫy

### 10.1. Dữ liệu tối thiểu cần xuất

Một quy trình đối soát tốt lưu:

- **Billing identity:** account, bill month, charge/consumption time, product, billable item code, currency.
- **Resource identity:** resource/instance ID, region, resource group/tag và service owner khi được hỗ trợ.
- **Metering:** usage quantity, unit, duration/period, tier hoặc metering method.
- **Pricing/settlement:** list price, discount, coupon/resource plan/savings plan deduction, payable amount.
- **Traceability:** export time, report version (Legacy/New), filters, file checksum hoặc identifier.
- **Ownership:** application/service, environment, cost center, change/incident ID khi phân tích nguyên nhân.

Khi trích xuất CSV mới, không nên gộp chỉ theo **resource ID**: một resource có nhiều billable items và nhiều vùng/chu kỳ/đơn vị. Khóa phân tích có thể gồm `billing_month + account + product + billable_item + region + resource_id + billing_period + pricing/discount attributes`, nhưng một số reports có nhiều lines/tier ngay cả trong nhóm này. **Giữ line ID hoặc các trường đầy đủ mà nhà cung cấp xuất ra** để không xóa nhầm dòng hợp lệ.

### 10.2. Một quy trình 3 lớp kiểm tra

**Lớp 1 — Finance / settlement:** Tổng amount payable theo tháng của Bill Overview có khớp với kỳ hóa đơn cuối? Có tax/discount/credit, subscription order, prepaid card và refund nào không? Split Bill không dùng làm số thanh toán chính thức.

**Lớp 2 — Bill Details:** Tổng số các dòng đúng account/period/currency/report version có khớp với tầng 1, sau khi xét adjustments? Có product nào bị bỏ sót do bộ lọc? Có khác biệt do báo cáo chưa final?

**Lớp 3 — Resource usage:** Các dòng usage lớn có bằng chứng từ resource config, CloudMonitor, OSS/CDT/ALB/NAT metrics và application logs? Nếu không khớp, giải thích sự khác nhau giữa **metering definition**, sampling, time zone, late billing, tiers và resource-plan deductions trước khi kết luận có sai sót của nhà cung cấp.

### 10.3. Phân biệt account phí và account sở hữu resource

Trong mô hình tổ chức nhiều account, có **resource purchase account**, financial management account, linked account và cost center. Chọn sai account hoặc chỉ export một account con có thể bỏ phí nằm ở account quản lý tài chính hay sản phẩm được mua tập trung. Hãy xác định **consolidated billing scope** trước khi nói "tổng chi phí toàn tổ chức".

Với Cloud Data Transfer, một dòng CDT có thể có cơ chế phân bổ nguồn khác với dòng resource gốc; kiểm tra resource ID/tags và split bill theo tính năng, không tự gán toàn bộ CDT vào "team network" vì tên product không phải tên service hưởng lợi.

## 11. Tìm nguyên nhân chi phí tăng theo phương pháp có kiểm chứng

### 11.1. Phân rã chênh lệch

Tổng thay đổi so với kỳ trước nên xét ít nhất:

~~~text
delta_cost = effect_of_usage_change
           + effect_of_unit_price_or_pricing_tier_change
           + effect_of_discount_or_plan_coverage_change
           + effect_of_resource_configuration_or_time_change
           + effect_of_accounting_adjustments
~~~

Đây là decomposition phục vụ điều tra, không phải công thức kế toán chuẩn cho mọi dòng. Khi quantity và price cùng thay đổi, phải thống nhất cách phân bổ phần tương tác; không gán cùng tăng phí cho cả hai nguồn rồi cộng hai lần.

Một công thức minh họa có thể áp dụng cho hai kỳ giá phẳng:

~~~text
previous_cost = previous_usage * previous_effective_unit_rate
current_cost  = current_usage * current_effective_unit_rate

usage_effect  = (current_usage - previous_usage) * previous_effective_unit_rate
rate_effect   = current_usage * (current_effective_unit_rate - previous_effective_unit_rate)
delta_cost    = usage_effect + rate_effect
~~~

Chỉ dùng sau khi hai kỳ có **cùng đơn vị, billable item, region, loại usage và currency**. Nếu một kỳ có tiered pricing/CDT/resource-plan và kỳ kia không có, hãy mô tả thay đổi policy/coverage riêng.

### 11.2. Quy trình điều tra tăng 40%

1. **Chốt baseline:** Tháng trước cùng số ngày hay normalize theo ngày? Chỉ so kỳ đã final với kỳ đã final khi cần số chính thức.
2. **Tách theo product và item:** Compute vs disk/snapshot vs request/transfer vs network processing.
3. **Sắp xếp delta USD**, không chỉ delta %. Một item tăng từ 0,10 lên 0,30 USD là +200% nhưng ít tác động hơn item tăng 300 USD.
4. **Khoanh thời gian:** Ngày/giờ đầu tiên usage hoặc phí thay đổi; chuyển UTC+8 với logs theo đúng offset.
5. **Map resource:** Resource ID → app/owner/region/tag/resource group; cả EIP, NAT, ALB, bucket và cross-region connection.
6. **Giải thích usage:** Autoscaling, users downloads, retry storm, crawler, cache miss, backup replication, image pull, log export, malware/DDoS?
7. **Giải thích đơn giá/coverage:** Hết resource plan, hết free quota, thay pricing tier, thay billing method, thay region hoặc image/license.
8. **Đối chiếu thay đổi:** Git deployment, ROS/Terraform, ActionTrail, change ticket, traffic routing và CloudMonitor metrics.
9. **Đề xuất hành động cụ thể:** Giảm retries, caching, endpoint internal, right-size, CDN cache policy, resource plans — kèm kiểm tra hậu quả chức năng/bảo mật.
10. **Xác minh sau thay đổi:** Usage giảm đúng meter và phí thực tế về mức dự kiến trong các billing cycles tiếp theo, không tuyên bố "đã tiết kiệm" chỉ vì resource console đổi.

### 11.3. Các giả thuyết cần kiểm định

| Quan sát hóa đơn | Giả thuyết | Dữ liệu đối chiếu |
| --- | --- | --- |
| ECS instance-hour tăng | Autoscaler thêm node/instance hoặc thời gian chạy lâu hơn | ECS instance list, ACK node pools, scaling events |
| EBS/ESSD phí tăng | Disk mới hoặc provisioned performance/IOPS/burst | Cloud disk configs, performance metrics, change ticket |
| ECS snapshot GB tăng | Policy tạo nhiều điểm, retention dài hơn | Snapshot history, backup plan và size |
| CDT/EIP outbound tăng | User downloads, API egress, image pulls, retry loop | EIP/CDT traffic, ALB logs, app traces, NAT logs nếu có |
| NAT CU tăng, EIP outbound không tăng tương ứng | Tăng traffic xử lý nội bộ/hai chiều hoặc path thay đổi | NAT metrics và hướng traffic thực |
| ALB LCU tăng | Connections/requests/processed bytes/rules tăng | ALB metrics, traffic, listener config |
| OSS request fee tăng nhưng Internet GB ổn | Nhiều GET/LIST nhỏ, crawler hoặc retry | OSS access logs, SDK retries, CDN cache hit ratio |
| OSS Internet outbound tăng | SDK dùng Internet endpoint hoặc người dùng download nhiều | OSS endpoint access logs, object downloads |
| Inter-region cost tăng | Backup/replication, batch copy hoặc CEN traffic | Replication tasks, route, transfer logs |
| Payable tăng nhưng raw usage ổn | Discount hết, resource plan hết/không khớp, coupon hết | Deduction/coverage/discount fields |
| Phí hiện ở CDT, EIP network fee giảm | Billing chuyển đường sang CDT | CDT upgrade status và Bill Details ở cả hai product |
| Dừng ECS mà tiền chưa về 0 | Disk/EIP/snapshot/NAT vẫn tồn tại | Resource inventory, billing item, attached resources |

### 11.4. Khi nào nghi ngờ abuse/security incident?

Tăng outbound đột ngột có thể do traffic hợp lệ, campaign marketing, backup hoặc bot; cũng có thể do DDoS, compromised credential, data exfiltration, API lạm dụng. Nếu tăng bất thường:

- Tìm nguồn request từ WAF/ALB/OSS logs, destination egress và thời điểm.
- Kiểm tra RAM/ActionTrail changes, Security Center alerts và exposure của object/bucket.
- **Không tự kết luận tài khoản bị tấn công** từ hóa đơn đơn độc; đối chiếu evidence.
- Nếu có căn cứ, kích hoạt Incident Response: kiểm soát traffic/credential, giữ log và điều chỉnh budget alarm cùng on-call.

## 12. Phân bổ chi phí theo team và ứng dụng

### 12.1. Cần một quy ước ownership

Gợi ý tags:

| Tag | Ví dụ | Mục đích |
| --- | --- | --- |
| `environment` | `production` | Tách prod/staging/dev |
| `application` | `orders-api` | Phân nhóm ứng dụng |
| `owner_team` | `commerce-platform` | Team nhận cảnh báo và quyết định tối ưu |
| `cost_center` | `commerce-ops` | Chargeback/showback |
| `business_service` | `order-processing` | Liên kết nghiệp vụ |
| `managed_by` | `ros` hoặc `terraform` | Biết đường thay đổi hợp lệ |
| `criticality` | `tier-1` | Tránh tự xóa resource quan trọng |

Đây là quy ước nội bộ, không phải tag bắt buộc của Alibaba Cloud. Không phải mọi loại resource có khả năng gắn tags hoặc phân bổ theo tags trong billing. Có thể cần phương án allocation riêng cho các khoản dùng chung như NAT, ALB, CEN, CDN hay backup vault.

### 12.2. Cost allocation tags và Split Bill

Trên **Expenses and Costs → Cost Allocation → Cost Allocation Tags**, có thể bật những tag keys phù hợp để dùng khi xem và tách chi phí. Theo tài liệu **Cost Allocation Tags** cập nhật 2026, việc bật tag không hồi tố toàn bộ báo cáo cũ; dữ liệu có độ trễ và những sản phẩm dùng **split bill** có cách cập nhật riêng.

**Quy trình:**

1. Định nghĩa tag keys/values cùng team finance, platform và service owner.
2. Áp tags theo IaC, service catalog và quyền quản trị phù hợp, hạn chế giá trị sai.
3. Bật cost allocation tags trong phần billing khi chức năng hỗ trợ.
4. Bật **Split Bill** nếu chưa bật, chờ dữ liệu phát sinh theo tài liệu.
5. Kiểm tra tỷ lệ **unallocated costs** và các sản phẩm không hỗ trợ phân bổ tự động.
6. Với phí dùng chung, khai báo quy tắc nội bộ: theo lượng GB, request, số workload, cost center hoặc tỷ lệ kinh doanh, ghi rõ cách tính.
7. Review các phân bổ xung đột mỗi tháng; không cho rằng resource tag luôn thể hiện chủ sở hữu chi phí đúng.

**Split Bill không thay thế Bill Overview để thanh toán.** Dữ liệu phân bổ phục vụ quản trị nội bộ; khi tổng không khớp do timing hoặc version, cần chờ kỳ final và kiểm tra nguồn dữ liệu.

### 12.3. Chi phí chung và công bằng phân bổ

Ví dụ cùng một NAT Gateway phục vụ ba ứng dụng:

- Ứng dụng A sử dụng 70% traffic xử lý, B 20%, C 10% theo log/metric đủ tin cậy.
- Có thể phân bổ **NAT CU** theo processed traffic share, còn NAT instance fee phân bổ theo budget ownership/ưu tiên business.
- **EIP/CDT outbound** nên phân bổ theo Internet egress attributable nếu có dữ liệu; không dùng tỷ lệ NAT CU một cách máy móc nếu direction và metering khác nhau.
- Nếu không đo đủ chính xác, báo **shared/unallocated** và kèm mức tin cậy; đừng bịa số liệu để ép tổng bằng 100%.

Một service xử lý request nhỏ nhưng có dữ liệu cá nhân có thể yêu cầu multi-AZ/bảo mật/backup và do đó có cost floor cao. Chi phí "đắt" chưa phải "lãng phí" nếu nó phục vụ SLO/compliance.

## 13. Dự báo, ngân sách và kiểm soát đột biến chi phí

### 13.1. Đơn vị dự báo phù hợp

Thay vì dự báo chỉ bằng tổng tháng trước, phân tích theo workload drivers:

~~~text
monthly_compute_cost ≈ instance_hours * instance_effective_rate

monthly_storage_cost ≈ average_stored_GB * applicable_storage_rate

monthly_transfer_cost ≈ billable_outbound_GB * effective_transfer_rate

monthly_request_cost ≈ billable_request_units * applicable_request_rate
~~~

Các công thức chỉ minh họa với unit pricing đơn giản; usage có thể nằm trong tier, resource plan hay có minimum duration. Với ALB/NAT/ACK và dịch vụ serverless, còn cần phần **service processing capacity và per-operation costs**.

**Ví dụ workload forecasting:** Nếu lượng hóa đơn PDF tải từ OSS tăng gấp hai nhưng tổng GB lưu trên bucket giữ nguyên, dự báo **Internet outbound** có thể tăng mạnh, còn **storage** không nhất thiết tăng gấp đôi. Nếu mỗi request nhỏ làm tăng GET count nhưng tổng byte giữ nguyên, chi phí **requests** thay đổi mà traffic fee ít biến động.

### 13.2. Giám sát chủ động

- Đặt ngân sách theo **account/project/application** và theo **network transfer** riêng cho workload biến động.
- Sử dụng tính năng Budget/Cost Alerts của Alibaba Cloud nếu account hỗ trợ, cộng với CloudMonitor/SLS/ARMS cho workload indicators.
- Tạo alert theo **USD delta/ngày**, theo **usage GB/hour**, và theo **các dòng có thể bị lạm dụng**.
- Đặt mốc cảnh báo trước khi hết resource plan/quota hoặc tới ngưỡng điều kiện billing.
- Khi báo phí gần real time, hiển thị **data freshness** và độ trễ của billing.
- Liên kết cảnh báo với owner/incident runbook, không tự xóa production resources khi budget vượt.

Một cảnh báo `outbound GB +200%` không đủ để tắt Internet của ứng dụng; cần phân biệt nhu cầu kinh doanh hợp lệ, deployment rollout, API đối tác và traffic bất thường.

## 14. Tối ưu chi phí mà không làm hỏng dịch vụ

### 14.1. Hành động theo đúng loại phí

| Nhóm phí | Phương án tối ưu có điều kiện | Kiểm tra bắt buộc |
| --- | --- | --- |
| Compute | Right-size instance, autoscaling, reserved/commitments khi sử dụng ổn định | CPU/memory p95, latency, HA capacity |
| Disk/snapshot | Xóa disk bỏ không đã xác minh, retention hợp lý, tối ưu storage class | Backup/RPO/RTO, dữ liệu cần giữ, owner approval |
| EIP/CDT egress | Giảm payload, compress, cache, tránh gọi Internet endpoint không cần thiết | Endpoint đúng, bảo mật, latency và routing |
| NAT CU | Giảm request/retry/bytes thừa, chọn đường kết nối private khi phù hợp | Quota, NAT logs, path egress và service connectivity |
| ALB LCU | Tối ưu request/connection reuse, đúng architecture, cache/CDN ở tầng phù hợp | SLO, WAF, listener rules, độ sẵn sàng |
| OSS storage | Lifecycle và storage class đúng tần suất truy cập | Retrieval fee, minimum storage duration, retention/legal hold |
| OSS requests | Batch hợp lý, cache index/metadata, giảm polling/GET/LIST lặp | Consistency, invalidation, latency và correctness |
| OSS Internet outbound | CDN/cache hiệu quả, internal endpoint cho ECS phù hợp, nén dữ liệu | Cache hit, origin cost, bảo mật, tổng chi phí CDN |
| Inter-region | Chỉ đồng bộ dữ liệu cần thiết, nén/batch/có delta sync | RPO/RTO, compliance, disaster recovery |
| Resource plans | Chọn loại plan bao đúng billable items và region | Coverage/utilization, expiry, overage, lock-in |
| Idle test resources | TTL, cleanup có phê duyệt, owner tags | Không xóa backup/DR hoặc môi trường còn dependency |

**Tối ưu phải có giả thuyết và phép đo.** Ví dụ chuyển ứng dụng sang OSS internal endpoint có thể loại bớt OSS outbound Internet trên đường nội bộ được hỗ trợ, nhưng nếu request/replication/storage vẫn là nguồn phí lớn, tổng bill không giảm như kỳ vọng. Sau thay đổi phải kiểm tra đúng dòng billable item của kỳ tiếp theo.

### 14.2. Không chuyển chi phí từ dòng này sang dòng khác rồi báo "tiết kiệm"

Một thay đổi có thể làm:

- OSS Internet egress giảm, nhưng CDN egress và CDN cache refresh tăng.
- ECS public network phí giảm, nhưng NAT instance/CU và EIP phí tăng.
- Subscription phí trong tháng mua tăng, nhưng **amortized cost trên mỗi giờ sử dụng** giảm.
- RDS backup/storage phí tăng, nhưng rủi ro mất dữ liệu giảm và RTO đáp ứng SLO.
- Số instance giảm nhưng latency/error rate tăng do thiếu capacity.

Vì vậy báo cáo tối ưu cần so **total cost of ownership (TCO)** trong cùng phạm vi và **điều kiện chất lượng** của ứng dụng. Một "tiết kiệm 15 USD egress" không phải net saving nếu phát sinh thêm 20 USD phí khác cùng luồng.

## 15. Bài thực hành: đọc hóa đơn giả và xác định nguyên nhân

**Đề bài:** Bạn là kỹ sư platform nhận thông tin "hóa đơn commerce-prod tăng mạnh trong tháng 11/2026". Dùng bảng/CSV giả ở mục 9 và một tập dữ liệu thay đổi bổ sung, phân nhóm phí, tìm network data transfer, nhận diện chi phí dịch vụ và đề xuất cách kiểm chứng. Không sử dụng thông tin thanh toán thật của tổ chức.

### 15.1. Bộ tình huống

Giả sử so với tháng trước:

| Dòng | Tháng trước (USD) | Tháng này (USD) | Tín hiệu giả định |
| --- | ---: | ---: | --- |
| ECS instance capacity | 115,20 | 115,20 | Số instance và thời gian giữ nguyên |
| ECS disks + snapshots | 21,00 | 23,00 | Có thêm snapshot |
| ALB instance + LCU | 10,00 | 12,00 | Traffic tăng nhẹ |
| NAT instance + CU | 17,40 | 24,40 | Batch job bắt đầu gọi external API |
| EIP/CDT Internet outbound | 12,00 | 24,00 | Traffic Internet tăng gấp đôi |
| OSS storage + requests | 10,20 | 11,20 | Storage ổn, request tăng |
| OSS Internet outbound | 4,00 | 8,00 | File download tăng |
| Inter-region traffic | 1,00 | 2,00 | Replication tăng |
| **Tổng** | **190,80** | **219,80** | **Tăng 29,00 USD** |

Các số là **giả lập**, không phải mức tăng 40% của tình huống giới thiệu. Trong tập dữ liệu này, chênh lệch là **29,00 USD** trên tổng trước 190,80 USD. Người học phải diễn giải cả **số tiền** và **nguyên nhân**, tránh chỉ báo "CDT tăng 100%" mà không xét item khác.

### 15.2. Nhiệm vụ

1. Phân loại từng dòng vào compute, storage, network service/processing, data transfer, operations.
2. Tính **tổng phí truyền dữ liệu** ở bảng mục 9 (chỉ các mục EIP/CDT, OSS outbound, inter-region) và tỷ lệ so với tổng.
3. Giải thích vì sao dòng ALB LCU và NAT CU **không** nên cộng vào số GB Internet transfer.
4. Từ bảng so tháng, xếp hạng ba thành phần tăng phí theo **USD delta**, không chỉ theo %.
5. Đề xuất đường kiểm tra cho từng item tăng: filter Bill Details nào, metrics/log nào, resource ID/region nào?
6. Phân biệt trường hợp **EIP chuyển billing qua CDT** với trường hợp outbound Internet thực sự tăng.
7. Thiết kế một báo cáo biến động theo thời gian **sử dụng** và convert UTC+8 sang timezone log.
8. Tạo kế hoạch giảm một khoản phí mà không làm xấu p95 latency, availability và bảo mật.
9. Chỉ ra ít nhất hai nguyên nhân "total payable tăng" nhưng lượng bytes truyền thực tế **không** tăng.
10. Lập runbook khi egress tăng bất thường có thể là do bot, retry storm hay sự cố an ninh.

### 15.3. Một mẫu kết quả điều tra

~~~yaml
# YAML nội bộ của bài tập, không phải Alibaba Cloud billing API.
investigation_id: COST-202611-ORDERS
billing_scope:
  account_alias: commerce-prod
  billing_month: "2026-11"
  report_version: "Bill Details: verified per account"
  bill_timezone: "UTC+08:00"
  application_timezone: "UTC+07:00"

finding:
  product_group: "EIP/CDT Internet outbound"
  billable_item: "pay-by-data-transfer"
  previous_amount_usd: 12.0
  current_amount_usd: 24.0
  delta_amount_usd: 12.0
  suspected_change: "new batch export / application retries"
  confidence: "needs-evidence"

evidence_to_collect:
  - "Bill Details resource IDs, region, billing periods"
  - "CDT/EIP outbound traffic metrics"
  - "NAT processed traffic & batch job logs"
  - "Deployment change / ActionTrail timeline"

owner_team: commerce-platform
proposed_action: "verify traffic sources; limit redundant retries"
success_measure: "lower billable outbound GB with unchanged business SLO"
risk: "do not block legitimate customer downloads"
~~~

Một giả thuyết `suspected_change` chưa được xem là root cause. Chỉ đóng investigation khi số liệu usage, traffic route và thời điểm thay đổi phù hợp nhau; nếu hóa đơn chưa final, ghi đó là **preliminary finding**.

### 15.4. Tiêu chí nghiệm thu

- Phân biệt được **billable item, usage quantity, billing unit, pricing method và payable**.
- Đọc đúng dòng phí tài nguyên, xử lý mạng và data transfer; không cộng hai lần cùng khoản.
- Tính đúng tổng hóa đơn 219,80 USD và nhóm transfer 34,00 USD theo dữ liệu giả.
- Đưa ra bảng delta, các giả thuyết có thể kiểm tra và link nguồn chứng cứ.
- Nêu rõ phạm vi báo cáo/version, account, region, currency, timezone và trạng thái final.
- Phân biệt được Subscription/Pay-as-you-go, pay-by-bandwidth/pay-by-traffic, resource plan và CDT.
- Có ít nhất một phương án tối ưu kèm owner, kiểm soát bảo mật/khả dụng và tiêu chí chứng minh savings.
- Bài làm không sử dụng dữ liệu account, resource ID, invoice hay credential thật.

## 16. Những sai lầm thường gặp

1. **Coi tổng chi phí ECS chỉ là tiền máy:** Bỏ qua disk, snapshot, image, public bandwidth.
2. **Cho rằng subscription bao toàn bộ chi phí mạng:** Outbound, EIP/NAT/ALB hoặc add-on vẫn có thể phát sinh.
3. **Không đọc billable item:** Cùng tên product có nhiều loại usage và mức giá.
4. **Cộng GB của các dashboard khác nhau:** Cùng traffic có thể được đếm ở nhiều lớp nhưng bill chỉ tính theo quy tắc cụ thể.
5. **Đánh đồng LCU/CU với Internet outbound GB:** Dịch vụ xử lý và truyền dữ liệu có cách đo khác nhau.
6. **Không biết CDT đã thay biller của transfer:** Nhìn EIP giảm trong khi CDT tăng rồi báo sai.
7. **Áp quy tắc outbound cho mọi sản phẩm CDT:** Một số loại transfer tính dominant direction.
8. **Lấy peak bandwidth làm dung lượng đã dùng:** Mbps là tốc độ, GB là khối lượng.
9. **Dùng RX+TX OS để tính Internet fee:** Có private traffic, retries và điểm đo khác.
10. **Coi OSS chỉ tính storage:** Quên request, outbound, origin-to-CDN, cross-region replication, retrieval.
11. **Nghĩ internal endpoint miễn phí toàn bộ OSS:** Request/storage vẫn có thể tính.
12. **Cho rằng tài nguyên đã stop không còn chi phí:** Disks, snapshots, EIP, backups, NAT có thể vẫn giữ phí.
13. **So hóa đơn hiện tại chưa final với hóa đơn cuối tháng trước mà không ghi chú:** Dễ có kết luận sai.
14. **Bỏ qua timezone UTC+8 của billing:** Đối chiếu deployment theo ngày sai.
15. **Gộp subscription cash outflow với pay-as-you-go usage không amortize:** So sánh lệch mùa mua/gia hạn.
16. **Lấy Split Bill làm hóa đơn thanh toán chính thức:** Nó phục vụ phân bổ nội bộ và có độ trễ.
17. **Lọc resource group trên Bill Details mới và kết luận không có dữ liệu:** Mục resource group có thể nằm ở Split Bill.
18. **Gán toàn bộ phí shared NAT/CDT cho một team:** Không phản ánh đúng bên hưởng lợi.
19. **Bỏ qua resource plan hết quota/hết hạn:** Usage ổn định nhưng payable tăng.
20. **Tối ưu chỉ một dòng bill mà làm TCO tăng hoặc giảm SLO:** CDN, NAT, traffic tiers và processing fees có liên hệ.
21. **Không lưu nguồn dữ liệu và bộ lọc:** Không thể lặp lại phép đối soát trong tháng sau.
22. **Kết luận data exfiltration chỉ từ egress tăng:** Phải có bằng chứng log, audit và điều tra.

## 17. Tài liệu Alibaba Cloud tham khảo

Các tài liệu sau được đối chiếu trong thời điểm biên soạn; giá và quy tắc có thể khác theo region, billing version, payment method, edition và thời điểm:

- [Expenses and Costs — View and analyze bills](https://www.alibabacloud.com/help/en/user-center/bill-view): Monthly Bill, Bill Details, Split Bill, phiên bản mới và độ trễ hóa đơn.
- [Expenses and Costs — Billing overview](https://www.alibabacloud.com/help/en/user-center/product-overview/quickly-understand-alibaba-cloud-billing): cách đọc hóa đơn, thống kê theo sản phẩm/tài nguyên.
- [Expenses and Costs — New bill fields](https://www.alibabacloud.com/help/en/user-center/v2-version-bill-field-description): billable items, usage, discounts và thay đổi fields.
- [Expenses and Costs — Split bill details](https://www.alibabacloud.com/help/en/user-center/splitting-bill): phân bổ theo resource/tag và mục đích sử dụng nội bộ.
- [Expenses and Costs — Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown): amortization/resource-level cost ở phiên bản mới.
- [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label): cách bật tags và độ trễ của dữ liệu.
- [Expenses and Costs — Amortized cost](https://www.alibabacloud.com/help/en/user-center/amortized-cost): phân bổ khoản trả trước qua thời gian.
- [ECS — Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview): instance, disks, snapshots, image và public bandwidth.
- [ECS — Public bandwidth billing](https://www.alibabacloud.com/help/en/ecs/public-bandwidth): static public IPv4 và pay-by-bandwidth/pay-by-traffic.
- [ECS — View billing details](https://www.alibabacloud.com/help/en/ecs/view-billing-details): những khoản pay-as-you-go dù ECS subscription.
- [EIP — Billing](https://www.alibabacloud.com/help/en/eip/billing-overview): EIP data transfer, bandwidth và configuration fee.
- [CDT — Billing overview](https://www.alibabacloud.com/help/en/cdt/billing-1): pay-as-you-go, hướng metering và nhóm sản phẩm được hỗ trợ.
- [CDT — What is Cloud Data Transfer](https://www.alibabacloud.com/help/en/cdt/product-overview/what-is-cdt/): gộp phí Internet, phân biệt nâng cấp dịch vụ và quy tắc theo vùng.
- [CDT — Inter-region data transfer](https://www.alibabacloud.com/help/en/cdt/inter-region-data-transfers): các đường CEN/peering/GA và billing giữa vùng.
- [NAT Gateway — Billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing): instance fee, CU fee và EIP riêng.
- [ALB — Billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules): ALB instance fee, LCU và EIP Internet transfer.
- [OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview): storage, request, Internet transfer và value-added items.
- [OSS — Traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees): Internet/internal network, CDN-origin và cross-region replication.
