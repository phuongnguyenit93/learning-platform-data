# So sánh cam kết sử dụng với nhu cầu và mức độ biến động tải

## 1. Bài toán quản lý chi phí trong một hệ thống Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud với tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, sự kiện, giám sát và kiểm soát chi phí. Một hệ thống Java/Spring Boot có thể chạy liên tục trên ECS hoặc ACK, nhưng số lượng instance thay đổi theo giờ do Auto Scaling, hoạt động theo chiến dịch, batch job, môi trường thử nghiệm và thời điểm bảo trì.

Nếu luôn mua tài nguyên theo hình thức linh hoạt **Pay-as-you-go**, đội vận hành trả giá đơn vị thường cao hơn các hình thức cam kết. Ngược lại, nếu mua quá nhiều **Subscription**, **Reserved Instances (RI)** hoặc **Savings Plans**, phần cam kết không sử dụng vẫn có thể phải trả tiền. Do đó, câu hỏi không chỉ là *mua gói nào giảm giá nhiều nhất*, mà là **mức nhu cầu nào tồn tại đủ ổn định trong thời hạn cam kết, mức nhu cầu nào cần giữ linh hoạt và cách ứng phó khi tải tăng hoặc giảm đột ngột**.

Bài thuộc chương **Quản lý chi phí** và hướng đến những năng lực:

1. Phân biệt **mua trước tài nguyên**, **cam kết chi tiêu theo giờ**, **cam kết được giảm giá theo cấu hình**, **gói định mức tài nguyên** và **thuê theo mức sử dụng**.
2. Đọc workload profile theo **giờ, ngày, tuần, mùa vụ, region, instance family và billing item**, không ra quyết định chỉ từ tải trung bình.
3. So sánh Pay-as-you-go, Subscription, Savings Plans, RI, resource plans và Spot theo chi phí, khả năng điều chỉnh và rủi ro.
4. Tính **hòa vốn, coverage, utilization, overage, phần cam kết bỏ phí**, và mô phỏng biến động tải.
5. Phối hợp **tải nền ổn định + phần tăng trưởng + đỉnh tải + tác vụ có thể gián đoạn** thành nhiều lớp mua tài nguyên.
6. Sử dụng **Expenses and Costs, Cost Analysis, Savings Plan reports, Budget Management và cost allocation tags** để kiểm chứng.
7. Viết phương án mua cam kết có giả định, tiêu chí phê duyệt, giới hạn ngân sách và lịch đánh giá lại.

**Phạm vi:** số tiền trong các ví dụ là **giá giả định để học cách tính**, không phải báo giá hiện hành của Alibaba Cloud. Giá, tỷ lệ chiết khấu, loại tài nguyên đủ điều kiện, region, quota, phí thuế và phương thức thanh toán phải đối chiếu console/bảng giá thực tế trước khi mua.

## 2. Phân biệt cam kết tài chính với nhu cầu và capacity

### 2.1. Cam kết có ít nhất ba ý nghĩa

| Khái niệm | Cam kết điều gì? | Điều không tự được bảo đảm |
| --- | --- | --- |
| **Subscription ECS** | Trả trước cho **instance/cấu hình** và thời hạn cụ thể | Không tự giảm tiền khi workload ngừng dùng giữa kỳ; có thể còn phí ngoài gói |
| **Savings Plan** | Trả mức **chi tiêu đã cam kết theo giờ** để được chiết khấu cho bill đủ điều kiện | **Không cấp instance, không giữ capacity** và không tự giảm cam kết khi workload co lại |
| **Reserved Instance (RI)** | Mua quyền chiết khấu cho **ECS Pay-as-you-go** khớp thuộc tính trong thời hạn | **Regional RI không giữ capacity**; **Zonal RI** mới có cơ chế dự trữ capacity theo cấu hình |
| **Resource plan** | Mua trước **lượng sử dụng/định mức** của một billing item | Không tự áp dụng cho mọi dịch vụ, có thể hết hạn hoặc mất phần chưa dùng |
| **Pay-as-you-go** | Thanh toán khi dùng tài nguyên theo billing rule | Không có ưu đãi cam kết mặc định hoặc bảo đảm giá đơn vị thấp hơn |
| **Spot ECS** | Dùng capacity nhàn rỗi theo giá biến động | Không có bảo đảm sẽ chạy liên tục; instance có thể bị thu hồi |

Một sản phẩm tên "Reserved Instance" có thể gây hiểu nhầm: **regional RI** chủ yếu là quyền giảm giá; **zonal RI** có thêm **capacity reservation**. **Savings Plan** không phải một ECS instance hay giấy phép được "bật" lên cho một máy cụ thể; đó là lớp giảm giá ở **hóa đơn đủ điều kiện**.

### 2.2. Đơn vị tiêu thụ khác đơn vị hiệu năng

Để đánh giá chi phí, cần tách:

- **Nhu cầu nghiệp vụ:** request/second, transactions/minute, jobs/hour, bytes truyền, số object, dung lượng dữ liệu.
- **Nhu cầu kỹ thuật:** số ECS/ECI cần chạy, loại instance, vCPU/GB RAM, disk GiB, băng thông, region/zone.
- **Đơn vị tính phí:** instance-hour/second, GiB-month, request, GB transfer, provisioned IOPS hoặc loại billing item khác.
- **Đơn vị cam kết:** USD/hour cho Savings Plan, số RI tương ứng công suất quy đổi, thời hạn của Subscription, GB/requests trong resource plan.

Không thể suy trực tiếp từ "CPU trung bình 40%" rằng có thể giảm 60% instance. Phải xem **CPU peak, RAM, throughput, latency, concurrency, availability zones, replica tối thiểu, quota và kiến trúc stateful**.

## 3. Đo nhu cầu thật thay vì sử dụng một con số trung bình

### 3.1. Tạo workload profile theo từng giờ

Một bản kê nên có các chiều:

| Chiều dữ liệu | Nguồn thu thập | Lý do cần |
| --- | --- | --- |
| Account, region, zone, resource group | Resource inventory, ECS/ACK/ECI console | Kiểm tra scope Savings Plan/RI và vị trí workload |
| Instance ID, instance type/family, OS | ECS billing/instance detail | Xác định bill có thể được chiết khấu |
| Billing method và item | Detailed bills trong Expenses and Costs | Không trộn phí compute với disk/network không đủ điều kiện |
| Giờ sử dụng/instance-hours | Hóa đơn chi tiết, Auto Scaling history | Đo số lượng thực dùng mỗi giờ |
| CPU, memory, p95 latency, connection | CloudMonitor/ARMS và metrics ứng dụng | Biết giảm tài nguyên có làm vi phạm SLO hay không |
| Peak, business events, batch schedule | Time series theo 15 phút/giờ | Phân biệt tải thường xuyên và đột biến |
| Tag như `env`, `team`, `service` | Tags đã bật cost allocation | Quy trách nhiệm và kiểm tra chi phí theo workload |
| Các RI/Savings Plans hiện có | Savings Plan/RI Overview & utilization reports | Không mua trùng phần nhu cầu đã được che phủ |

Chọn tối thiểu **một chu kỳ kinh doanh đủ đại diện**; thường xem nhiều tuần/tháng và các chiến dịch gần nhất, đồng thời nêu rõ những gì dữ liệu **không** chứa. Ví dụ dữ liệu 30 ngày bình thường không phản ánh mùa mua sắm cuối năm; dữ liệu từ đầu tuần lễ khuyến mại lại không đại diện cho 11 tháng còn lại.

### 3.2. Nhìn theo phân phối, không chỉ trung bình

Giả sử hệ thống cần số ECS cùng cấu hình:

| Khung giờ trong ngày | Thời lượng | ECS trung bình hoạt động | Ý nghĩa |
| --- | ---: | ---: | --- |
| Thấp điểm | 8 giờ | 6 | Phần nhu cầu thấp nhất trong ngày |
| Bình thường | 12 giờ | 10 | Baseline giờ hành chính/khách sử dụng ổn định |
| Cao điểm | 4 giờ | 20 | Có thể dùng Autoscaling để bổ sung |
| **Tổng** | **24 giờ** | **10,33 instance trung bình** | **248 instance-giờ**, không phải 10,33 instance chạy mọi giờ |

Trong ví dụ, con số trung bình **10,33** không cho biết khi nào cần 20 instance hoặc lúc nào chỉ còn 6. Nếu mua cam kết đủ 12 instance cho mọi giờ, có **8 giờ mỗi ngày chỉ dùng 6 instance**; phần cam kết không được sử dụng vẫn có chi phí.

### 3.3. Các thống kê hữu ích

| Thước đo | Trả lời câu hỏi | Cách dùng |
| --- | --- | --- |
| **Minimum** | Mức thấp nhất quan sát được? | Là dữ liệu tham khảo, không tự động là baseline nếu có downtime |
| **P10** | 90% số giờ có tải bằng hoặc cao hơn ngưỡng nào? | Gợi ý mức nền thận trọng sau khi loại dữ liệu lỗi |
| **P50** | Giờ điển hình tiêu thụ bao nhiêu? | Hữu ích cho ngân sách nhưng chưa chắc nên cam kết đến đây |
| **P90/P95/P99** | Đỉnh thường gặp và hiếm gặp? | Dành cho Pay-as-you-go, scaling và kiểm tra capacity |
| **Coefficient of variation** | Dao động so với trung bình lớn tới đâu? | So mức ổn định tương đối giữa các workload |
| **Hourly eligible spend** | Bill đủ điều kiện để Savings Plan offset là bao nhiêu? | Chọn mức cam kết tài chính thay vì đếm mỗi ECS |
| **Coverage/utilization** | Gói đang giảm được bao nhiêu và có lãng phí không? | Đánh giá sau khi mua |

Chọn baseline phải xét **tải nền tối thiểu theo SLO**. Một ứng dụng API cần 3 replica ở ba zone để chịu lỗi node không thể giảm còn 1 instance chỉ vì CPU thấp.

## 4. Những lựa chọn thanh toán trên Alibaba Cloud

### 4.1. Pay-as-you-go

ECS Pay-as-you-go phù hợp với nhu cầu **không chắc chắn, biến động, staging, phát triển, batch, campaign, mở rộng tạm**. Mô hình chi phí đơn giản của một billing item:

~~~text
Cost_PAYG = tổng theo các kỳ [usage_in_period × PAYG_unit_price]
~~~

Tuy vậy, tính phí thực tế của ECS có **chu kỳ hóa đơn, thời lượng tối thiểu khi giải phóng theo loại instance**, và các item như disk, image, EIP, bandwidth hoặc snapshot có quy tắc riêng. **Dừng instance không nhất thiết dừng mọi khoản phí**; với ECS, chế độ economical có điều kiện áp dụng và storage/EIP/snapshot có thể còn phí.

Ưu điểm là giữ tính linh hoạt: tải xuống thì scale-in/release. Nhược điểm là giá đơn vị compute thường cao hơn mức có cam kết thích hợp. Dự báo ngân sách phải tính cả khả năng **peak kéo dài** chứ không chỉ peak vài giờ.

### 4.2. Subscription

**Subscription ECS** là hình thức trả trước cho một thời hạn và cấu hình nhất định, phù hợp server hoặc nhóm instance **hoạt động liên tục và khá cố định**. Đổi kiểu máy, billing method hoặc hủy có các điều kiện/quy định refund; **không được giả định có thể hủy và lấy lại tiền theo tỷ lệ thời gian còn lại trong mọi trường hợp**.

Khi đọc hóa đơn subscription, phải tách các item được trả trước với item Pay-as-you-go còn lại, chẳng hạn snapshot, EIP/NAT, băng thông theo traffic hoặc performance burst của cloud disk. Giá Subscription của một instance **không đồng nghĩa toàn bộ hệ thống đã hết chi phí**.

### 4.3. Savings Plans: cam kết chi tiêu thay vì khóa instance

**Savings Plan** giảm giá bill Pay-as-you-go đủ điều kiện trong thời hạn cam kết. Người mua định mức **USD/hour**, trả tổng chi phí tương đương mức cam kết đó theo phương thức **All Upfront / Partial Upfront / No Upfront** nếu được hỗ trợ:

- **All Upfront:** trả toàn bộ lúc mua, thường có mức chiết khấu tốt hơn nhưng cần vốn ban đầu.
- **Partial Upfront:** trả một phần trước, phần còn lại theo giờ; chi phí tổng thể phụ thuộc bảng giá.
- **No Upfront:** trả cam kết theo giờ, có điều kiện eligibility/tài khoản; không có nghĩa *không phải cam kết*.

Với **ECS compute Savings Plan**, tài liệu hiện hành đưa ra thời hạn **1 năm hoặc 3 năm**, phạm vi theo loại instance/family và region cụ thể. **General-purpose Savings Plan** có độ linh hoạt rộng hơn giữa region và instance family, đồng thời có thể bao phủ nhiều billing item hơn theo bảng eligible item. Một số loại Savings Plan khác dành cho Transit Router hoặc mô hình AI; **không suy rằng ECS Savings Plan giảm giá cho mọi sản phẩm Alibaba Cloud**.

**Cốt lõi:** nếu trong một giờ không có đủ mức tiêu thụ được chiết khấu để dùng hết cam kết, **phần còn lại không được chuyển sang giờ kế tiếp** và tiền cam kết vẫn tính. Nếu mức tiêu thụ vượt cam kết, phần ngoài scope hoặc vượt capacity offset được tính theo quy tắc Pay-as-you-go/discount còn lại.

### 4.4. Reserved Instances (RI)

RI giảm giá **compute vCPU/RAM của ECS Pay-as-you-go khớp thuộc tính**, không áp dụng cho Spot; phần lớn disk và network không được RI bao phủ, với ngoại lệ cho image Windows theo loại RI. Hai dạng chính:

- **Regional RI:** khớp trong region được chọn, có linh hoạt qua zone và normalization trong instance family khi loại instance hỗ trợ; **không** là chỗ giữ sẵn capacity.
- **Zonal RI:** gắn với **zone và instance type cụ thể**, có cơ chế **capacity reservation**; ít linh hoạt hơn khi workload chuyển region/zone.

Đối với đội có nhu cầu **giữ capacity cố định tại một zone** và đủ chắc chắn về cấu hình, zonal RI là phương án đáng so. Với workload chuyển vùng, điều chỉnh family hoặc nhiều account, cần xem **Savings Plan general-purpose** và khả năng áp dụng cross-account theo cấu hình quản lý tài chính. Alibaba Cloud hiện khuyến nghị ưu tiên xem xét Savings Plans vì linh hoạt hơn RI trong nhiều trường hợp.

### 4.5. Resource plans và Spot

**Resource plan** thường mua trước **định mức sử dụng** như OSS storage, CDN data transfer hoặc Storage Capacity Unit (SCU) cho các mục được hỗ trợ. Nó có thể hết hạn hoặc không chuyển lượng chưa dùng sang kỳ sau; kiểm tra **billing item, vùng, điều kiện khấu trừ, thời hạn, cách dùng hết quota** trước khi mua.

**Spot ECS** dùng capacity dư thừa, giá biến động và có thể bị thu hồi. Theo tài liệu Spot, khi có sự kiện thu hồi, thông thường có thông báo trước **khoảng 5 phút** để ứng dụng checkpoint/stop; không nên dựa vào thông báo đó để bảo vệ dữ liệu stateful quan trọng. Spot hợp lý với batch **idempotent, checkpoint được, retry/di chuyển được**, không phải nơi duy nhất giữ hệ thống P0.

## 5. So sánh theo đặc tính workload

| Mô hình | Ưu thế chi phí | Ràng buộc/cam kết | Tính linh hoạt | Workload điển hình |
| --- | --- | --- | --- | --- |
| Pay-as-you-go | Không trả theo kỳ dài khi không dùng (theo quy tắc release/billing item) | Không có cam kết dài hạn | Cao | Campaign, dev, spikes |
| Subscription | Giá đơn vị thấp hơn PAYG khi dùng đều | Cấu hình/tài nguyên + thời hạn trả trước | Thấp đến trung bình | Server cố định 24/7 |
| Savings Plan (ECS compute) | Chiết khấu cho PAYG đủ điều kiện | USD/hour + kỳ hạn; scope loại máy/region | Trung bình đến cao trong phạm vi | Tổng nhu cầu ổn định nhưng thay instance theo Auto Scaling |
| Savings Plan (general-purpose) | Chiết khấu với scope rộng hơn | USD/hour + kỳ hạn; mức giảm có thể khác | Cao hơn về family/region và eligible items | Nhiều family/region, ECS/ECI |
| Regional RI | Chiết khấu compute cho PAYG khớp | RI count/type/family/region/term | Linh hoạt trong region theo matching rule | Nhóm ECS ổn định trong region |
| Zonal RI | Chiết khấu + capacity reservation cho cấu hình khớp | Zone/instance type/term | Thấp hơn | Capacity cố định quan trọng ở zone |
| Resource plan | Giảm phí định mức tiêu thụ đủ điều kiện | Lượng quota + thời hạn | Theo sản phẩm | OSS/CDN/SCU có tiêu thụ dự báo được |
| Spot | Đơn giá compute có thể thấp | Gián đoạn, giá/nguồn cung thay đổi | Cao về chi phí, thấp về độ bảo đảm chạy | Batch, worker có checkpoint |

Không có lựa chọn nào tối ưu cho mọi vùng, mọi gia đình instance và mọi giờ trong năm. Với ứng dụng nhiều lớp, nên **phối hợp** các lựa chọn thay vì chọn một hình thức mua cho toàn bộ.

## 6. Savings Plan: cách cam kết được trừ trên hóa đơn

### 6.1. Trừ theo từng giờ và phạm vi đủ điều kiện

Giả sử có **C USD/hour** cam kết và hóa đơn Pay-as-you-go đủ điều kiện sau mức giá Savings Plan là **D USD/hour**. Với mô hình đơn giản không có ưu đãi khác:

~~~text
DiscountedUsageCovered = min(D, C)
CommitmentBilled       = C          (dù D thấp hơn C)
UnusedCommitment       = max(C - D, 0)
Overage                = chi phí PAYG của phần sử dụng ngoài cam kết
TotalHourlyCost        = C + Overage + các phí không đủ điều kiện
~~~

Với nhiều loại instance, các mức giảm có thể khác nhau và thứ tự apply offset phụ thuộc chính sách. Vì vậy, **không dùng một tỷ lệ chiết khấu duy nhất cho toàn bộ ECS/ECI khi lập forecast thật**. Trong hóa đơn thực tế, các ưu đãi còn lại, invoice status và phương thức trả trước cũng ảnh hưởng số tiền được ghi vào kỳ cụ thể.

### 6.2. Thứ tự ưu tiên khi đã có RI và resource plan

Theo tài liệu về điều kiện và quy tắc trừ của ECS Savings Plan, thứ tự phổ biến:

1. **Reserved Instances và Storage Capacity Units (SCU)** phù hợp.
2. **ECS compute Savings Plans** phù hợp.
3. **General-purpose Savings Plans** phù hợp.
4. **Coupons/ưu đãi khác** theo rule áp dụng.

Vì vậy **không lấy tổng Pay-as-you-go đã được RI che phủ rồi mua Savings Plan che phủ lần nữa**. Phải tính **eligible residual spend** sau ưu đãi đứng trước.

Đối với **nhiều Savings Plans đang tồn tại**, tài liệu chi tiết về offset có quy tắc ưu tiên theo **thời điểm hết hạn và thời điểm mua khi cùng hạn**; không tự sắp xếp theo plan có % giảm cao nhất hoặc suy từ thứ tự hiển thị ở console. Một số tài liệu giới thiệu tóm tắt quy tắc khác nhau; trong triển khai cần dựa vào **billing rules chi tiết và deduction report thực tế** của account.

### 6.3. Không gắn Savings Plan cho tài nguyên không đủ điều kiện

| Billing item | ECS compute Savings Plan | General-purpose Savings Plan |
| --- | --- | --- |
| ECS instance type Pay-as-you-go | Đủ điều kiện trong scope | Đủ điều kiện trong scope |
| ECS system disk và image/license hợp lệ | Có điều kiện theo bảng eligible items | Có điều kiện theo bảng eligible items |
| ECS bandwidth kiểu pay-by-bandwidth | Có điều kiện | Có điều kiện |
| ECI dựa trên một ECS instance type cụ thể | Có điều kiện | Có điều kiện |
| ECI basic mode theo vCPU và memory | Không | Có |
| Data disks và ESSD AutoPL provision/burst | Không | Có điều kiện |
| Immediate Capacity Reservation | Có điều kiện | Có điều kiện |
| ECS Spot | Không | Không |
| OSS object storage, RDS managed, CDN transfer, NAT Gateway | **Không mặc định thuộc ECS Savings Plan** | **Không mặc định thuộc ECS General-purpose Savings Plan** |

Bảng chỉ tóm tắt scope theo tài liệu **Savings Plan eligible items**; phải kiểm tra **region, instance family, billing method, offset rule và giá cụ thể**. Đặc biệt, không vì một workload chạy trên ACK mà cho rằng phí mọi thành phần ACK/cluster/RDS/OSS đều được Savings Plan che phủ. Chỉ những **ECS/ECI và billing items thực sự đủ điều kiện** mới được tính.

## 7. Bài toán định lượng: cam kết bao nhiêu khi tải dao động?

### 7.1. Giả định mô phỏng một ngày

Để tính toán minh bạch, giả định:

- Mọi instance cùng một loại, dùng Pay-as-you-go với **USD 0,40/instance-giờ** chỉ cho compute được xét.
- Khi có Savings Plan phù hợp, mức giá chiết khấu giả định là **USD 0,24/instance-giờ**.
- Không có RI/SCU hay gói khác, không có taxes, disk/network, upfront financing và không có biến động giá.
- Cam kết là **USD/hour theo từng giờ**, không được chuyển phần chưa dùng qua giờ khác.
- Lịch: **6 instance trong 8 giờ**, **10 instance trong 12 giờ**, **20 instance trong 4 giờ**.

~~~mermaid
xychart-beta
    title "Profile tải trong một ngày (ví dụ giả định)"
    x-axis ["00-08", "08-20", "20-24"]
    y-axis "Số ECS đồng thời" 0 --> 22
    bar [6, 10, 20]
~~~

Ở đây trục x là **ba khoảng giờ có độ dài khác nhau**; biểu đồ thể hiện **mức tải trong từng khoảng**, không biểu thị diện tích tỷ lệ thời lượng. Tổng nhu cầu:

~~~text
InstanceHours = 6×8 + 10×12 + 20×4 = 248 instance-giờ/ngày
Cost_PAYG     = 248 × 0,40 = 99,20 USD/ngày
~~~

### 7.2. Nếu cam kết tương đương 10 instance mỗi giờ

Chọn mức cam kết **C = 10 × 0,24 = USD 2,40/hour**. Nó tương đương tối đa 10 instance-giờ mỗi giờ trong giả định này.

| Khoảng | Nhu cầu | Phần được cover | Phần PAYG ngoài cam kết | Phí cam kết của khoảng | Phí ngoài cam kết |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thấp điểm: 8 giờ | 6 ECS | 6 ECS/giờ | 0 | 8×2,40 = **19,20 USD** | **0 USD** |
| Bình thường: 12 giờ | 10 ECS | 10 ECS/giờ | 0 | 12×2,40 = **28,80 USD** | **0 USD** |
| Cao điểm: 4 giờ | 20 ECS | 10 ECS/giờ | 10 ECS/giờ | 4×2,40 = **9,60 USD** | 4×10×0,40 = **16,00 USD** |
| **Tổng ngày** | **248 instance-giờ** | | | **57,60 USD** | **16,00 USD** |

Tổng mô phỏng: **USD 73,60/ngày**, thấp hơn **USD 99,20/ngày** Pay-as-you-go thuần, tiết kiệm **USD 25,60/ngày (~25,8%)**. Tuy nhiên trong 8 giờ thấp điểm, chỉ dùng `6×0,24 = 1,44 USD` trên cam kết `2,40 USD/hour`, tương đương **USD 7,68 cam kết bỏ phí trong một ngày**.

Nếu workload biến mất một tháng nhưng plan vẫn còn hiệu lực, **USD 2,40/giờ vẫn phải trả** cho thời hạn còn lại theo điều kiện thanh toán của gói. Vì vậy phép tính trên **chỉ mô tả một ngày tiêu biểu**, không đủ để ký cam kết 1 hoặc 3 năm.

### 7.3. Thử các mức cam kết khác

Giữ các giả định như trên, mô phỏng 4 phương án:

| Sức mua cam kết tương đương | Cam kết USD/hour | Tổng cam kết 24 giờ | PAYG vượt cam kết | **Tổng/ngày** |
| --- | ---: | ---: | ---: | ---: |
| **0 ECS** (toàn PAYG) | 0,00 | 0,00 | 99,20 | **99,20 USD** |
| **6 ECS** | 1,44 | 34,56 | 41,60 | **76,16 USD** |
| **10 ECS** | 2,40 | 57,60 | 16,00 | **73,60 USD** |
| **12 ECS** | 2,88 | 69,12 | 12,80 | **81,92 USD** |

Tại profile giả định này, mức 10 ECS là phương án rẻ nhất **trong bốn mức được khảo sát**, không có nghĩa nó luôn tối ưu khi có thêm loại instance, thay đổi giá hoặc xu hướng workload. Mức 12 ECS làm phí tăng vì nhiều giờ không sử dụng hết cam kết.

### 7.4. Công thức tổng quát khi mô phỏng theo giờ

Với mỗi giờ `h` và từng loại resource `i`:

~~~text
PAYG_Hour_h  = Σ_i usage(h,i) × paygPrice(i)
DiscountedEligible_h = Σ_i usage(h,i) × savingsPrice(i)

CommitmentOffset_h = min(C, DiscountedEligible_h)
UnusedCommitment_h = max(C - DiscountedEligible_h, 0)

Total_SP = Σ_h [ C + PAYG_Equivalent_Of_Uncovered_Usage_h
                    + NonEligibleBill_h ]

Total_PAYG = Σ_h [ PAYG_Hour_h + NonEligibleBill_h ]
Saving     = Total_PAYG - Total_SP
~~~

Phần `PAYG_Equivalent_Of_Uncovered_Usage_h` phải được mô phỏng theo **quy tắc matching/partial coverage và billing discount** thật. Không chỉ lấy chênh lệch giữa `DiscountedEligible_h` và `C` rồi nhân một tỷ lệ chung cho nhiều loại instance. Khi có RI/SCU, cần trừ chúng **trước** và so sánh dựa trên **residual eligible usage**.

### 7.5. Mã mô phỏng học tập (không giao dịch, không gọi cloud)

~~~python
from typing import Iterable

def compare_single_type(hourly_instances: Iterable[int],
                        payg_rate: float,
                        savings_rate: float,
                        committed_instances: int):
    """Mô hình đơn giản: 1 loại instance, giá cố định, không có ưu đãi khác."""
    payg_total = 0.0
    committed_total = 0.0
    overage_total = 0.0
    unused_commitment = 0.0

    hourly_commitment = committed_instances * savings_rate
    for count in hourly_instances:
        if count < 0:
            raise ValueError("Instance count must be nonnegative")
        payg_total += count * payg_rate
        committed_total += hourly_commitment
        covered = min(count, committed_instances)
        unused_commitment += (committed_instances - covered) * savings_rate
        overage_total += max(count - committed_instances, 0) * payg_rate

    return {
        "payg": round(payg_total, 2),
        "with_plan": round(committed_total + overage_total, 2),
        "unused_commitment": round(unused_commitment, 2)
    }

daily = [6] * 8 + [10] * 12 + [20] * 4
for commitment in (0, 6, 10, 12):
    print(commitment, compare_single_type(daily, 0.40, 0.24, commitment))
~~~

Đây là **mẫu mô phỏng toán học**, không phải engine tính bill Alibaba Cloud; không được dùng nó làm bằng chứng giá mua. Cần nâng cấp để mô phỏng nhiều family/region, các discount khác nhau, fractional offset, resource plans, RI, billing item và thời hạn thực tế.

## 8. Điểm hòa vốn Subscription so với Pay-as-you-go

Khi có **một instance cố định** trong một khoảng thời gian, đặt:

- `P` = đơn giá PAYG cho các billing item tương đương, USD/hour.
- `S` = giá Subscription cho cùng cấu hình và thời hạn, USD/kỳ.
- `H` = số giờ dự kiến thực sự cần tài nguyên trong kỳ.

~~~text
PAYG_cost = H × P
Subscription_cost = S
BreakEvenHours = S / P

Nếu H > BreakEvenHours, Subscription rẻ hơn PAYG trong giả định
không có các thay đổi cấu hình, hủy sớm và phí khác.
~~~

Ví dụ giả định trong một tháng **730 giờ**, máy có PAYG compute **0,40 USD/hour** và báo giá Subscription tương đương **190 USD/tháng**:

~~~text
BreakEvenHours = 190 / 0,40 = 475 giờ
BreakEvenUtilization = 475 / 730 = khoảng 65,1%

Nếu chạy 730 giờ: PAYG = 292 USD; Subscription = 190 USD.
Nếu chỉ chạy 240 giờ: PAYG = 96 USD; Subscription = 190 USD.
~~~

Kết luận **chỉ đúng nếu hai phương án bao gồm cùng billing items**, quyền lợi, giá và tài nguyên đủ dùng. Trong thực tế, Subscription có thể gộp một số disk/bandwidth/image, còn PAYG trả riêng; phải chuẩn hóa báo giá **apple-to-apple**. Không nên đổi billing method chỉ vì công thức hòa vốn mà chưa đọc chính sách refund và yêu cầu khả dụng trong tương lai.

## 9. Chọn cấu trúc cam kết theo đặc tính tải

### 9.1. Workload tải ổn định, ít thay đổi

**Ví dụ:** API production có 4 ECS chạy 24/7, một số node được yêu cầu cố định theo AZ, trong 12–24 tháng dự kiến cùng instance family. Cân nhắc:

- Subscription cho những ECS **thực sự ít thay đổi**, sau khi so chi phí và điều kiện hủy.
- RI khi giữ ECS PAYG nhưng cần ưu đãi matching; zonal RI chỉ khi có yêu cầu capacity tại zone đó.
- Savings Plan loại có scope đủ hẹp và mức giảm phù hợp nếu vẫn thay máy trong cùng family.

Đừng cam kết dựa trên số lượng instance vật lý nếu kế hoạch đang chuyển từ ECS sang ECI, đổi region hoặc thay cấu hình lớn trong vài tháng. Tiếp tục xem các mức chiết khấu **sau khi xét toàn bộ kế hoạch kiến trúc**.

### 9.2. Tải theo giờ hành chính và ban đêm

Nếu môi trường chỉ chạy **10 giờ/ngày, 5 ngày/tuần**, Pay-as-you-go có thể thích hợp cho phần chỉ cần theo lịch. Một Savings Plan được tính **24 giờ/ngày, 7 ngày/tuần**, nên mức sử dụng thấp ngoài giờ sẽ tạo **unused commitment**. Chỉ cân nhắc cam kết cho phần hoạt động liên tục xuyên tuần, không lấy peak ngày làm mức mua mặc định.

Nếu một nhóm Pay-as-you-go tắt theo lịch nhưng **disk/EIP vẫn phát sinh phí**, vẫn cần tối ưu chi phí storage/network riêng; dừng compute không đồng nghĩa chi phí toàn bộ resource về 0.

### 9.3. Tải theo mùa, campaign và sự kiện khó dự đoán

Chiến lược lớp:

~~~mermaid
flowchart TB
  ALL["Tổng nhu cầu compute theo thời điểm"]
  BASE["Lớp A: baseline 24/7<br/>subscription hoặc discount commitment phù hợp"]
  FLEX["Lớp B: nhu cầu dự báo biến đổi<br/>Pay-as-you-go + Auto Scaling"]
  PEAK["Lớp C: peak sự kiện<br/>Pay-as-you-go + kiểm tra quota/capacity"]
  BATCH["Lớp D: batch gián đoạn được<br/>Spot / queue / checkpoint"]
  ALL --> BASE
  ALL --> FLEX
  ALL --> PEAK
  ALL --> BATCH
~~~

Mua cam kết cho **tải nền có xác suất sử dụng cao**, không phải toàn bộ đỉnh hiếm. Phần biến đổi đi theo Auto Scaling và giới hạn ngân sách/quotas. Spot chỉ dành cho tác vụ được thiết kế để chịu thu hồi, có checkpoint và không giữ state quan trọng độc nhất.

### 9.4. Workload đổi family/region hoặc chuyển kiến trúc

Ví dụ nhóm dự kiến chuyển từ ECS `ecs.g` sang `ecs.c`, mở region mới và thay một phần workload bằng ECI:

- Kiểm tra **General-purpose Savings Plan** nếu eligible spend còn ổn định **trên toàn scope được hỗ trợ**, dù thành phần instance thay đổi.
- Không mua RI theo instance type/zone hiện tại nếu chắc chắn sẽ đổi ngoài rule matching.
- Không mua Subscription dài hạn cho một máy sắp bị thay thế.
- Lập kế hoạch chi phí **overlap** trong migration: thời gian cùng chạy old và new, snapshot, dữ liệu chuyển vùng và traffic có thể lớn hơn steady state.

## 10. Chiết khấu không thay thế thiết kế độ tin cậy

Một quyết định mua cam kết chỉ hợp lệ nếu không làm giảm SLO/RTO/RPO hoặc tính an toàn của ứng dụng.

| Quyết định chi phí | Rủi ro vận hành | Guardrail |
| --- | --- | --- |
| Mua Subscription cả cụm rồi ngừng Autoscaling | Không đủ capacity khi spike | Giữ phần biến động bằng PAYG và test peak |
| Dùng toàn bộ Spot cho API giao dịch | Bị thu hồi đúng lúc cao điểm | Replica cốt lõi trên capacity phù hợp, Spot chỉ làm phần đàn hồi |
| Mua zonal RI chỉ vì có chữ "reserved" | Quá tập trung một zone, khó đổi AZ | Phân bố đa AZ theo HA plan và đánh giá resource reservation cụ thể |
| Mua Savings Plan lớn vì thấy % giảm cao | Cam kết bỏ phí khi nhu cầu giảm | Dựa trên hourly p10/p50 eligible spend và stress scenarios |
| Hạ disk/network capacity để "dùng hết commitment" | Latency, backup, availability xấu đi | Tối ưu theo benchmark/SLO, không cố dùng tài nguyên lãng phí |
| Dùng cloud disk/ECI ngoài offset scope | Hóa đơn vẫn tăng dù có plan | Kiểm tra eligible billing items và offset rules |
| Giảm tối đa node ACK | Pod không đủ capacity khi drain/nâng cấp | Replica tối thiểu, PDB, cluster autoscaler và quota |
| Không để dư budget cho sự cố | Failover/restore phải chờ phê duyệt ngân sách | Dự phòng kinh phí cho DR/cross-region và spike bắt buộc |

**Savings Plan là discount contract, không phải capacity reservation.** Trong mùa cao điểm, vẫn phải kiểm tra **ECS quota, available capacity, autoscaling, load test và chi phí phần overage**. Ngược lại, zonal RI có reservation không thay thế kiến trúc đa vùng hoặc backup/DR.

## 11. Đo hiệu quả sau khi mua: utilization, coverage và savings

### 11.1. Hai tỷ lệ rất dễ nhầm

Theo báo cáo Savings Plans của Alibaba Cloud:

~~~text
Savings Plan utilization
  = Số tiền Savings Plan thực dùng để offset hóa đơn
    / Tổng giá trị cam kết Savings Plan trong kỳ

Savings Plan coverage
  = Số tiền offset bởi Savings Plan
    / Tổng chi tiêu đủ điều kiện Savings Plan theo định nghĩa báo cáo
~~~

**Utilization** trả lời *cam kết đang được dùng hết hay bỏ phí?*. **Coverage** trả lời *bao nhiêu phần chi phí đủ điều kiện đang được kế hoạch che phủ?*.

Tài liệu giải thích denominator coverage bao gồm **chi phí gói và chi phí PAYG vượt cam kết** trong cách hiển thị tương ứng. Vì phương pháp định giá của billing report có thể khác phép so sánh chi phí **list PAYG**, không tự trộn numerator tính theo discounted amount với denominator tính theo undiscounted list price rồi so với UI. Dùng **chính báo cáo Utilization/Coverage** làm nguồn thống nhất khi đánh giá account.

### 11.2. Diễn giải bốn trạng thái

| Utilization | Coverage | Diễn giải | Hướng xử lý |
| --- | --- | --- | --- |
| Cao | Cao | Cam kết phù hợp với nhu cầu đủ điều kiện | Theo dõi growth và mốc hết hạn |
| Cao | Thấp | Gói được dùng hết nhưng nhiều bill vẫn ngoài phạm vi | Xem loại bill, vùng/family và phương án tăng cam kết nếu dự báo ổn định |
| Thấp | Cao | Tài nguyên ít ngoài cover nhưng có phần cam kết bỏ phí | Không mua thêm; đánh giá nhu cầu/tái phân bổ/đợi kỳ hết hạn |
| Thấp | Thấp | Có thể có cam kết sai scope, tải giảm hoặc offset rule chưa phù hợp | Kiểm tra billing item, plan type, account, thời điểm hiệu lực và policy |

Các từ **cao/thấp** phải được định nghĩa bằng ngưỡng nội bộ; ví dụ cảnh báo utilization dưới 80% hoặc coverage dưới 60% **chỉ là ngưỡng minh họa**, không phải tiêu chuẩn Alibaba Cloud.

### 11.3. Phí tiết kiệm thực tế cần so với một đối chứng

Không tính "tiết kiệm" bằng cách lấy tổng invoice tháng trước trừ tháng này khi tải tháng này khác tháng trước. Nên dùng:

~~~text
Counterfactual_PAYG_Cost = giá trị nếu cùng actual usage được tính
                           theo quy tắc PAYG không có commitment

Observed_Full_Cost = amortized/committed cost hợp lệ
                    + actual overage + chi phí không đủ điều kiện

Estimated_Savings = Counterfactual_PAYG_Cost - Observed_Full_Cost
~~~

Nêu rõ có/không gồm thuế, khuyến mại, phần trả trước được phân bổ (amortized cost), tỷ giá và tài nguyên khác. Phải phân biệt **tiết kiệm do giảm lượng sử dụng** với **tiết kiệm do đổi cách thanh toán**.

## 12. Dữ liệu và công cụ Alibaba Cloud cần dùng

### 12.1. Expenses and Costs và Cost Analysis

Trong **Expenses and Costs**, dùng:

- **Bill Details/Cost Analysis:** lọc theo account, product, region, instance, billing item, resource group, tag và time range; kiểm tra phí thực trước/sau.
- **Savings Plan Recommendation và Calculator:** lấy gợi ý cam kết từ usage lịch sử hoặc danh sách cấu hình dự kiến, rồi kiểm tra mô hình thủ công.
- **Savings Plan Overview:** xem committed spend, expiration, utilization, coverage, usage details và actual savings.
- **Reserved Instances console:** xem matching/deductible instances, utilization/coverage của RI, zonal/regional scope.
- **Budget Management:** đặt cost budget và usage/coverage budget, tạo cảnh báo dưới ngưỡng cho Savings Plans/RI.
- **Cost allocation tags / Cost Centers:** phân bổ giá trị theo team, env, service và owner.

Theo tài liệu Cost Analysis cập nhật 2026, dữ liệu sử dụng **hóa đơn đã chốt và có độ trễ**; báo cáo Cost Analysis hiện tại không nhất thiết khớp số dư real-time. Vì vậy **không dùng một dashboard trễ một ngày làm cơ chế ngăn vượt ngân sách trong vài phút**. Kết hợp quota, scaling limits, alarm và bill details mới nhất.

### 12.2. Tag và billing dimension

Quy ước tag minh họa:

| Tag | Ví dụ | Mục đích |
| --- | --- | --- |
| `environment` | `production`, `staging` | Tránh lấy bill lab để quyết định cam kết prod |
| `service` | `order-api`, `recommendation` | Phân biệt phần cốt lõi và phụ trợ |
| `team` | `platform`, `checkout` | Quy trách nhiệm và hạn mức ngân sách |
| `cost-center` | `commerce` | Showback/chargeback |
| `lifecycle` | `steady`, `temporary` | Phân biệt tải nền và thử nghiệm |
| `commitment-owner` | `finops-core` | Trách nhiệm review gói ưu đãi |

Để các tag này xuất hiện phù hợp trong Expenses and Costs, cần **bật cost allocation tags** và xác minh sản phẩm/billing item có hỗ trợ. Một tag trên resource **không chứng minh** mọi phí liên quan được tự phân bổ về đó, nhất là phí chung như network hoặc gói cam kết tài chính; nên xác định allocation rule cho shared cost.

### 12.3. Quy trình rà soát định kỳ

| Nhịp | Công việc | Bằng chứng |
| --- | --- | --- |
| Hằng ngày | Phát hiện cost anomaly, spike ECS/ECI, overage và kế hoạch mới có hiệu lực | CloudMonitor/Expenses alerts, recent bills |
| Hằng tuần | Kiểm tra utilization/coverage, workloads mới, resource bị orphan | Saved cost report + action items |
| Hằng tháng | So actual với forecast, chargeback theo team, thay đổi baseline | Cost Analysis, instance inventory, forecast |
| Trước mua/renew | Mô phỏng cả kỳ, stress scenario, review tài chính và kiến trúc | Commitment decision record |
| Trước hết hạn | Kiểm tra phí chuyển về PAYG và có cần gói mới hay không | Expiry report + quote mới |

Khi Savings Plan hết hạn, **instance Pay-as-you-go không tự bị xóa**, nhưng **ưu đãi hết hiệu lực**, nên invoice có thể tăng nếu không gia hạn/thay thế. Ngược lại, mua thêm gói chỉ để "hết overage" khi usage đang giảm có thể tạo lãng phí lâu dài.

## 13. Quy trình ra quyết định mua cam kết có kiểm soát

~~~mermaid
flowchart TD
    S["Inventory + billing data theo giờ"]
    E["Loại phí không đủ điều kiện và trừ ưu đãi hiện có"]
    A{"Nhu cầu nền ổn định đủ lâu?"}
    NO["Giữ PAYG / Auto Scaling / Spot cho batch phù hợp"]
    YES["So sánh Subscription / RI / Savings Plans"]
    MODEL["Mô phỏng 12-36 tháng và kịch bản stress"]
    R{"Đủ lợi ích sau rủi ro và chi phí vốn?"}
    HOLD["Chưa mua, tiếp tục đo và rightsizing"]
    OK["Phê duyệt scope, mức cam kết, term, thanh toán"]
    MON["Theo dõi coverage, utilization, cost, expiry"]
    S --> E --> A
    A -->|"Không"| NO
    A -->|"Có"| YES --> MODEL --> R
    R -->|"Không"| HOLD
    R -->|"Có"| OK --> MON
~~~

Quy trình đề xuất:

1. **Xác minh danh tính và phạm vi:** account IDs, region, người sở hữu, billing account/financial association, resource group và resource tags.
2. **Lấy dữ liệu đầy đủ:** theo giờ, ít nhất các chu kỳ bình thường, peak, cuối tuần, mùa vụ và thay đổi kiến trúc dự kiến.
3. **Loại phần không đủ điều kiện:** OSS/RDS/network/snapshot/licensing ngoài scope, tài nguyên Spot, discount đã trừ trước.
4. **Lập 3–5 kịch bản:** không tăng trưởng, tăng 20%, giảm 30%, migration sang family/region khác, campaign kéo dài hơn dự kiến.
5. **Tính theo giờ suốt thời hạn cam kết:** mô phỏng plan types/discounts/payment options, phần chưa dùng và overage, không chỉ dùng average tháng.
6. **So sánh tổng chi phí và cash flow:** All Upfront vs Partial/No Upfront, cost of capital, rủi ro không refund, thời hạn 1 vs 3 năm.
7. **Kiểm tra độ tin cậy:** capacity/quota, availability zones, Autoscaling, failover, mục tiêu SLA và nhu cầu DR.
8. **Phê duyệt mua:** finance + platform + service owner, lưu báo giá/time/version, các giả định và người chịu trách nhiệm.
9. **Sau mua:** theo dõi hai báo cáo, cost budget, expiry, scope offset và quyết định tăng/giảm commitment ở các kỳ tương lai.

Không mua theo % giảm tối đa của trang quảng cáo nếu **mức sử dụng không thể dùng hết phần cam kết**. Thông thường nên cam kết **theo từng lớp**, bắt đầu từ mức nền chắc chắn thay vì cam kết luôn toàn bộ forecast có rủi ro.

### 13.1. Mẫu decision record

~~~yaml
# MÔ HÌNH HỌC TẬP, không phải cấu hình mua gói Alibaba Cloud qua API.
decisionId: COMMIT-2026-Q4-001
module: CLOUD_PROVIDERS_ALIBABA
environment: production
owner: team-platform
accountScope: "Danh sách account đã kiểm tra"
regions: ["ap-southeast-1"]
observedPeriod: "2026-08 đến 2026-10, có dữ liệu campaign"
scope:
  service: shop-api
  billingItems: ["ECS eligible compute"]
  existingDiscountsRemoved: true
options:
  - "PAYG only"
  - "Subscription cho baseline cố định"
  - "Savings Plan cho residual eligible spend"
  - "RI nếu có nhu cầu matching/capacity"
assumptions:
  baselineInstances: "Được suy ra từ hourly usage, không từ một snapshot"
  peakPlan: "PAYG Auto Scaling"
  architectureChanges: "Xem roadmap 12-36 tháng"
  priceSource: "Báo giá Alibaba Cloud tại ngày mua"
scenarios: ["base", "growth_20pct", "decline_30pct", "family_migration"]
approval:
  finance: PENDING
  platform: PENDING
  serviceOwner: PENDING
monitoring:
  utilizationAlert: "80% chỉ là ngưỡng thử nghiệm"
  coverageAlert: "60% chỉ là ngưỡng thử nghiệm"
  reviewCadence: monthly
  expiryOwner: finops-core
~~~

Mẫu không chứa thông tin tài khoản thật, không phát sinh đơn hàng và không phải cấu hình Terraform/ROS. Nó giúp ghi rõ **ai đã phê duyệt cam kết với giả định nào** để có thể đánh giá lại khi nhu cầu thay đổi.

## 14. Bài thực hành: phối hợp cam kết và tải biến động cho ứng dụng Java

**Bối cảnh:** một ứng dụng Spring Boot chạy trên **ACK có ECS worker nodes**, sử dụng RDS MySQL, OSS, ALB và Redis. ECS nodes là Pay-as-you-go; đỉnh tải tăng trong giờ chạy chiến dịch. Đội FinOps đề xuất Savings Plan trong 1 năm, còn nhóm vận hành muốn giữ khả năng thay instance type và tăng node khi sự cố.

### Nhiệm vụ 1 — Lập inventory và workload profile

Từ số liệu giả định của phần 7, xây bảng **24 giờ** (6 ECS × 8 giờ, 10 ECS × 12 giờ, 20 ECS × 4 giờ). Ghi theo từng giờ: số ECS, loại instance, region, đơn giá PAYG, mức giá discount giả định và các phí không nằm trong phạm vi. Giải thích tại sao trung bình 10,33 ECS không có nghĩa nên mua gói cho đúng 10,33 ECS ở mọi giờ.

### Nhiệm vụ 2 — Tính bốn phương án

Tính tổng một ngày cho `C=0`, `C=1,44`, `C=2,40` và `C=2,88` USD/hour. Với mỗi phương án trình bày:

- Tổng phí cam kết.
- Phí overage PAYG.
- Cam kết không sử dụng trong các giờ thấp điểm.
- Tổng chi phí và savings so với PAYG không cam kết.
- Hạn chế của phép tính khi mở rộng sang 1 hoặc 3 năm.

### Nhiệm vụ 3 — Thêm ba kịch bản tương lai

1. **Tải giảm:** trong 6 tháng tiếp theo chỉ còn 4–6 ECS, các tháng sau tăng lại. Mức cam kết 10 ECS còn hợp lý không?
2. **Tải tăng:** cơ sở tăng lên 15 ECS và peak 30 ECS, cùng khả năng mở thêm AZ. Phần nào nên PAYG và có nên mua thêm cam kết không?
3. **Đổi kiến trúc:** chuyển một phần sang ECI/region khác và thay instance family. ECS compute Savings Plan hay general-purpose có tính linh hoạt phù hợp hơn, dựa trên bảng eligible?

Đưa bảng **best/base/worst-case cost** và mô tả rủi ro giảm tải, release instance, kế hoạch migration.

### Nhiệm vụ 4 — Đối chiếu cam kết với độ tin cậy

Xác định số worker nodes tối thiểu để ACK chịu được một node bị lỗi và vẫn có khả năng drain node. Thiết kế đỉnh tải bằng Autoscaling, quan sát Pod Pending/quota/capacity. Nếu đề xuất dùng Spot cho 25% batch workers, trình bày checkpoint, retry, queue, idempotency và cách chịu thu hồi.

### Nhiệm vụ 5 — Đề xuất kế hoạch mua và giám sát

Chọn phương án cam kết có thể bảo vệ được bằng dữ liệu, liệt kê lý do không chọn các phương án còn lại. Thiết kế các report sau mua: Cost Analysis theo tag, Savings Plan utilization/coverage, PAYG overage, Spot interruption, budget alerts và lịch rà soát trước khi plan hết hạn.

### Nhiệm vụ 6 — Trình bày bằng chứng

| Tài liệu nộp | Nội dung |
| --- | --- |
| `hourly-demand-profile.md` | Dữ liệu theo giờ, vùng/family/billing item và chất lượng dữ liệu |
| `commitment-scenarios.md` | Bảng mô phỏng cost, overage, unused commitment và sensitivity |
| `eligibility-matrix.md` | RI/SCU/Savings Plan/Spot/Subscription scope, thứ tự ưu đãi |
| `decision-record.md` | Lựa chọn, thời hạn, loại thanh toán, rủi ro và approvers |
| `finops-monitoring.md` | KPIs/alerts, owner, kế hoạch kiểm tra định kỳ |

Đây là **tên deliverable minh họa cho bài tập**, không phải hướng dẫn tạo thêm tệp trong module khi biên soạn bài học này.

## 15. Những lỗi thiết kế cần tránh

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| **Mua Savings Plan bằng chi phí trung bình tháng** | Bỏ qua nhiều giờ thấp điểm, commitment bị lãng phí | Mô phỏng theo giờ và kịch bản tương lai |
| **Cam kết theo peak traffic một ngày** | Peak không tồn tại 24/7 trong 1–3 năm | Cam kết baseline, peak dùng PAYG/scaling |
| **Nhầm Savings Plan với Capacity Reservation** | Có discount không đồng nghĩa có sẵn instance | Kiểm tra quota/capacity hoặc zonal RI nếu cần |
| **Nhầm regional RI với zonal RI** | Chỉ zonal RI có reserve capacity theo quy tắc | Xem zone/family/instance matching và tính linh hoạt |
| **Cho rằng ECS Savings Plan cover cả RDS/OSS/NAT** | Scope nằm ở từng eligible billing item | Tách hóa đơn theo dịch vụ và offset rules |
| **Bỏ qua RI/SCU đã mua** | Trùng cam kết, utilization Savings Plan giảm | Trừ ưu đãi ưu tiên trước khi forecast residual spend |
| **Cho rằng Spot cũng dùng Savings Plan được** | Spot không đủ điều kiện và có nguy cơ thu hồi | Dùng cho batch chịu lỗi, tính riêng |
| **Tắt ECS = hết tất cả phí** | Disk, EIP, snapshot và hình thức billing vẫn có thể tính phí | Xem billable items và trạng thái economical/release |
| **Tin % discount là % giảm hóa đơn toàn hệ thống** | Nhiều phí không nằm trong scope, có overage và commitment dư | Dùng tổng chi phí đã phân bổ, so counterfactual |
| **Mua 3 năm khi chuẩn bị đổi region/family** | Cam kết có thể không match tài nguyên mới | Review roadmap và stress scenarios |
| **Không giám sát utilization/coverage** | Lãng phí kéo dài hoặc bỏ lỡ cơ hội cover usage mới | Monthly review, budget alerts và expiry owner |
| **Dựa vào Cost Analysis real-time** | Báo cáo có độ trễ, không thay thế cảnh báo vận hành | Kết hợp quota, bill details, CloudMonitor và budgets |
| **Chỉ tối ưu giá, bỏ qua capacity/HA** | Giảm độ tin cậy và tăng chi phí sự cố | Kiểm tra SLO, AZ spread, DR và scaling |

## 16. Câu hỏi tự kiểm tra

1. Vì sao mức tải trung bình của một ngày có thể khiến doanh nghiệp mua Savings Plan quá lớn?
2. Khác nhau căn bản giữa **Subscription ECS**, **Savings Plan**, **regional RI** và **zonal RI** là gì?
3. Một Savings Plan cam kết USD 2/hour, nhưng chỉ offset được USD 0,50/hour trong 8 giờ. Phần không dùng có chuyển sang hôm sau không? Tổng tiền commitment trong 8 giờ là bao nhiêu?
4. Trong ví dụ 248 instance-giờ, vì sao cam kết tương đương 12 ECS tốn hơn cam kết 10 ECS?
5. Vì sao Savings Plan không giảm giá cho Spot ECS, và Spot không nên là capacity duy nhất của API thanh toán?
6. Khi đã mua RI và SCU, cần mô phỏng phí Savings Plan trên **gross usage** hay **residual eligible usage**?
7. Coverage cao nhưng utilization thấp cho thấy rủi ro gì? Có nên mua thêm cam kết để cải thiện savings không?
8. Vì sao một workflow ACK chạy trên ECI phải xét **loại ECI**, thay vì giả định mọi bill đều được ECS compute Savings Plan cover?
9. Phân biệt phần tiền trả trước với **amortized cost** khi so sánh các phương thức thanh toán.
10. Nếu Savings Plan hết hạn vào cuối tháng nhưng ECS vẫn chạy, điều gì xảy ra với ưu đãi và hóa đơn?
11. Khi mua RI theo zone, cần đánh giá gì về thiết kế đa AZ và chuyển vùng khi sự cố?
12. Những bằng chứng nào cần có trước khi một nhóm ký cam kết 3 năm trong bối cảnh dự kiến chuyển region?

## 17. Tài liệu Alibaba Cloud tham khảo

Các tài liệu chính thức dưới đây dùng để đối chiếu **phạm vi dịch vụ, quy tắc chiết khấu, thời hạn, giá và UI** tại thời điểm ra quyết định; không dùng mức giá giả định trong bài như báo giá mua thực tế:

1. [Savings Plans — What is a savings plan?](https://www.alibabacloud.com/help/en/user-center/what-is-the-saving-plan) — cam kết theo giờ, overage, phạm vi và điều kiện.
2. [Savings Plans — Purchase a savings plan](https://www.alibabacloud.com/help/en/user-center/how-to-buy-a-savings-plan) — thời hạn, thanh toán và yếu tố chiết khấu.
3. [ECS — Purchase a savings plan](https://www.alibabacloud.com/help/en/ecs/purchase-savings-plan) — compute/general-purpose và phương pháp tính commitment.
4. [ECS — Eligible resources and deduction rules](https://www.alibabacloud.com/help/en/ecs/savings-plan-credit-rules) — billing item đủ điều kiện và offset priority.
5. [ECS — Query and optimize Savings Plan usage](https://www.alibabacloud.com/help/en/ecs/analysis-and-optimization-of-saving-plan-effect) — utilization/coverage và tối ưu.
6. [Savings Plan FAQ](https://www.alibabacloud.com/help/en/user-center/support/savings-plan-faq) — không reserve capacity, Spot, expiration và refund.
7. [ECS — What is a reserved instance?](https://www.alibabacloud.com/help/en/ecs/reserved-instances) — regional/zonal RI, capacity reservation.
8. [ECS — Reserved instance matching rules](https://www.alibabacloud.com/help/en/ecs/match-between-reserved-instances-and-pay-as-you-go-instances) — family, zone, normalization.
9. [ECS — View reserved instance usage](https://www.alibabacloud.com/help/en/ecs/view-reserved-instances) — deductible instances, utilization, coverage.
10. [ECS — Overview of billing methods](https://www.alibabacloud.com/help/en/ecs/overview-of-billing-methods) — Subscription, PAYG, Spot và Savings Plans.
11. [ECS — Subscription billing method](https://www.alibabacloud.com/help/en/ecs/subscription) — thời hạn, item trả trước, refund.
12. [ECS — Instance type billing](https://www.alibabacloud.com/help/en/ecs/instance-types) — giá theo kiểu instance và minimum billing duration.
13. [ECS — Spot instance billing](https://www.alibabacloud.com/help/en/ecs/spot-instance) — giá biến động, cơ chế thu hồi.
14. [Expenses and Costs — Understand billing methods](https://www.alibabacloud.com/help/en/user-center/product-overview/quickly-understand-the-billing-modes-of-alibaba-cloud-products) — resource plans và cam kết.
15. [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — báo cáo, dữ liệu có độ trễ và phân tích theo dimensions.
16. [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — gắn tag và phân bổ chi phí.
17. [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — cost budgets và utilization/coverage budgets.

**Điểm cốt lõi:** lựa chọn cam kết trên Alibaba Cloud phải xuất phát từ **nhu cầu thực theo giờ, phần tải nền có thể dự báo, giới hạn của các billing item đủ điều kiện và kế hoạch kiến trúc tương lai**. Cam kết hợp lý giúp giảm đơn giá mà vẫn giữ được phần đàn hồi cho tải biến động; cam kết quá cao biến ưu đãi thành chi phí cố định không dùng hết. Quyết định tốt là quyết định có mô phỏng, được phê duyệt và được kiểm chứng bằng utilization, coverage, hóa đơn cùng chỉ số vận hành sau khi mua.
