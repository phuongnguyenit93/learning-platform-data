# Cloud Config và đánh giá cấu hình tài nguyên trên Alibaba Cloud

Một hệ thống triển khai trên **Alibaba Cloud** có thể vận hành tốt lúc ban đầu nhưng dần xuất hiện sai lệch cấu hình: nhóm bảo mật bị mở cổng ngoài dự kiến, ECS thiếu bảo vệ xóa, bucket OSS cho phép quyền truy cập quá rộng, hoặc tài nguyên thiếu tag để phân bổ chi phí. Việc kiểm tra thủ công từng màn hình console khó duy trì khi số tài nguyên, region và tài khoản tăng.

**Cloud Config** là dịch vụ kiểm kê và đánh giá cấu hình tài nguyên. Dịch vụ ghi nhận trạng thái cấu hình của các loại tài nguyên được hỗ trợ, theo dõi những thay đổi và áp dụng các **rule** để xác định tài nguyên có đáp ứng yêu cầu đã định hay không.

Đây là bài học thuộc chương **Tài khoản và quản trị tài nguyên** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Trong hành trình xây dựng và vận hành ứng dụng trên Alibaba Cloud — từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu tới container, serverless và tích hợp sự kiện — Cloud Config hỗ trợ thiết lập chuẩn kiểm soát cấu hình, xác định sai lệch, giám sát liên tục và cung cấp dữ liệu cho kiểm toán cũng như quản trị chi phí.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Giải thích Cloud Config thu thập thông tin gì và phân biệt **lịch sử cấu hình**, **rule**, **lần đánh giá** và **kết quả tuân thủ**.
2. Chọn đúng **monitoring scope**, **rule type**, **trigger**, **effective scope** và **tham số kiểm tra** cho một yêu cầu quản trị cụ thể.
3. Đọc kết quả `Compliant`, `Non-compliant`, `Not Applicable` và `Ignored`; xác định nguyên nhân và cách đánh giá lại.
4. Thiết lập bộ quy tắc cơ sở cho ECS, OSS và tag; mở rộng tới **compliance package** và **account group** khi quản trị nhiều tài khoản.
5. Thiết kế quy trình phản ứng với sai lệch: cảnh báo, ghi nhận ngoại lệ, khắc phục có kiểm soát, xác minh kết quả và báo cáo.
6. Nhận diện giới hạn về loại tài nguyên được hỗ trợ, độ trễ quan sát, quyền truy cập và chi phí của các dịch vụ tích hợp.

## 2. Cloud Config nằm ở đâu trong kiến trúc quản trị?

Có thể hình dung Cloud Config như một vòng **phát hiện → đánh giá → xử lý → xác minh**:

```mermaid
flowchart TD
    A["ECS · VPC · OSS · RDS · tài nguyên khác"] --> B["Cloud Config: theo dõi cấu hình được hỗ trợ"]
    B --> C["Danh mục tài nguyên + lịch sử cấu hình"]
    C --> D["Rule / compliance package"]
    D --> E{"Kết quả đánh giá"}
    E -->|Compliant| F["Ghi nhận trạng thái đạt chuẩn"]
    E -->|Non-compliant| G["Điều tra, thông báo, phân công xử lý"]
    E -->|Not Applicable / Ignored| H["Xem lại phạm vi hoặc ngoại lệ"]
    G --> I["Khắc phục bằng thay đổi có kiểm soát"]
    I --> J["Đánh giá lại"]
    J --> E
    E --> K["Báo cáo và dữ liệu kiểm toán"]
```

Cloud Config tham gia **quản trị cấu hình**, nhưng không thay thế các lớp kiểm soát sau:

| Công cụ/lớp | Câu hỏi chính | Vai trò điển hình |
| --- | --- | --- |
| **RAM** | Ai được phép thực hiện thao tác nào? | Xác thực, phân quyền principal và tài nguyên |
| **Cloud Config** | Cấu hình tài nguyên hiện tại có đáp ứng quy định không? | Inventory, lịch sử cấu hình, đánh giá rule, remediation |
| **ActionTrail** | Ai đã gọi API gì và vào thời điểm nào? | Dấu vết hoạt động và điều tra thay đổi |
| **CloudMonitor** | Tài nguyên và ứng dụng đang hoạt động ra sao? | Metric, cảnh báo, sự kiện |
| **Security Center / công cụ bảo mật** | Có lỗ hổng hoặc hoạt động đáng ngờ không? | Phát hiện và bảo vệ an ninh theo năng lực sản phẩm |
| **Terraform / IaC / CI** | Hạ tầng được khai báo và triển khai như thế nào? | Thiết lập cấu hình mong muốn, review và tái lập thay đổi |

Ví dụ: một rule báo rằng ECS production thiếu **deletion protection**. Cloud Config xác định **trạng thái sai lệch**; ActionTrail giúp tìm chuỗi thao tác liên quan; đội vận hành khắc phục qua cơ chế thay đổi được duyệt; Cloud Config đánh giá lại để kiểm tra trạng thái mới.

### Những đối tượng cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Resource** | Đối tượng Alibaba Cloud được kiểm kê | Một ECS instance có `InstanceId` riêng |
| **Resource type** | Loại đối tượng được giám sát | ECS Instance, OSS Bucket |
| **Configuration item** | Thông tin cấu hình dịch vụ thu thập cho tài nguyên | Vùng, trạng thái, tag, thuộc tính mạng |
| **Monitoring scope** | Những *loại* tài nguyên Cloud Config sẽ theo dõi | Tất cả loại được hỗ trợ hoặc tập tùy chọn |
| **Rule** | Điều kiện xác định cấu hình đạt/không đạt | ECS có bật deletion protection |
| **Trigger** | Điều kiện chạy đánh giá | Thay đổi cấu hình, lịch định kỳ, thao tác đánh giá lại |
| **Effective scope** | Nhóm tài nguyên mà rule có hiệu lực | ECS thuộc một region hoặc có tag phù hợp |
| **Evaluation result** | Kết quả của rule đối với tài nguyên | `Compliant` hoặc `Non-compliant` |
| **Compliance package** | Bộ rule phục vụ cùng một mục tiêu | Baseline ECS production |
| **Account group** | Tập tài khoản thành viên trong Resource Directory | Nhóm tài khoản production |

**Điểm quan trọng:** một tài nguyên có thể đạt một rule nhưng vi phạm rule khác. Kết quả của **một lần kiểm tra** phải luôn được đọc cùng *rule*, *resource ID*, *account/region*, *thời điểm đánh giá* và *phạm vi áp dụng*.

## 3. Bật dịch vụ và thiết lập phạm vi giám sát

### 3.1 Điều kiện ban đầu

Để thực hành trong một tài khoản lab:

- Có quyền truy cập Alibaba Cloud Console và quyền phù hợp để kích hoạt/xem Cloud Config, tạo và quản lý rule.
- Có ít nhất một tài nguyên được Cloud Config hỗ trợ, ví dụ ECS instance hoặc OSS bucket trong tài khoản lab.
- Có một bộ yêu cầu kiểm soát cụ thể; ví dụ: ECS cần tag `environment`, ECS production phải bật bảo vệ xóa, OSS bucket không cho phép public write.
- Có người chịu trách nhiệm xử lý sai lệch và quyền sửa tài nguyên tương ứng khi đến bước khắc phục.

Vào **Cloud Config Console** và kích hoạt dịch vụ (`Enable Now` khi giao diện yêu cầu). Theo tài liệu Alibaba Cloud, quá trình kích hoạt tạo service-linked role **`AliyunServiceRoleForConfig`**, cho phép dịch vụ đọc cấu hình các tài nguyên. Danh sách tài nguyên ban đầu có thể cần **2–10 phút** để được thu thập.

Service-linked role dùng cho Cloud Config có thể có quyền cần thiết để chuyển dữ liệu tới OSS, Simple Log Service hoặc SMQ/MNS khi bạn bật delivery. Quyền **đọc cấu hình** để giám sát không đồng nghĩa Cloud Config tự ý sửa hạ tầng; thao tác remediation là luồng riêng với cơ chế quyền và cấu hình tương ứng.

### 3.2 Monitoring scope: giám sát *loại tài nguyên*

Cloud Config hỗ trợ hai cách chọn phạm vi:

| Cách cấu hình | Tác dụng | Khi nên dùng |
| --- | --- | --- |
| **All Supported Resource Types** | Theo dõi mọi loại tài nguyên hiện được hỗ trợ; các loại mới được hỗ trợ có thể tự bổ sung | Thiết lập baseline kiểm kê, muốn quan sát bao quát |
| **Custom Resource Types** | Chỉ theo dõi các loại được chọn | Một giai đoạn thử nghiệm với phạm vi có kiểm soát |

**Không nhầm monitoring scope với effective scope của rule.** Monitoring scope quyết định loại tài nguyên nào có dữ liệu cấu hình được thu thập. Effective scope quyết định rule cụ thể đánh giá tài nguyên nào trong tập khả dụng, ví dụ chỉ ECS của production.

Nếu loại tài nguyên bị loại khỏi monitoring scope, Cloud Config ngừng ghi nhận thay đổi của loại đó trong thời gian không giám sát. Lịch sử đã lưu vẫn còn, nhưng không thể coi khoảng trống là bằng chứng rằng cấu hình không thay đổi. Khi đưa loại tài nguyên trở lại, dịch vụ tiếp tục theo dõi từ thời điểm đó.

### 3.3 Giới hạn dữ liệu và độ trễ

Cloud Config chỉ theo dõi **dịch vụ và resource type đã hỗ trợ**; việc không thấy tài nguyên không đủ để kết luận tài nguyên không tồn tại. Ngoài ra:

- Lịch sử bắt đầu từ thời điểm Cloud Config theo dõi tài nguyên, không tự dựng lại toàn bộ cấu hình trước khi kích hoạt.
- Tài liệu Cloud Config công bố cơ chế phát hiện thay đổi theo **khoảng 10 phút**. Một giá trị thay đổi rồi quay lại trong cùng chu kỳ có thể không được ghi nhận.
- Rule theo lịch có thể chưa chạy sau khi bạn sửa tài nguyên; rule theo thay đổi cũng phụ thuộc vào việc thay đổi đã được ghi nhận. Khi cần xác minh ngay, dùng **Re-evaluate** cho rule đang `Active`.
- Kết quả Cloud Config là ảnh chụp tại thời điểm đánh giá; các kiểm soát đòi hỏi phản ứng tức thời cần thêm bảo vệ trực tiếp bằng RAM, mạng, chính sách dịch vụ và cảnh báo thời gian thực phù hợp.

Như vậy, Cloud Config rất hữu ích để **giám sát cấu hình liên tục và kiểm toán**, nhưng không nên xem là tường lửa hay bộ ngăn chặn thao tác không hợp lệ trước khi chúng xảy ra.

## 4. Rule hoạt động như thế nào?

Một rule đặt câu hỏi dạng: **“Với loại tài nguyên X, thuộc tính Y có thỏa điều kiện Z không?”**. Rule có tên, nguồn logic, tham số, mức rủi ro, trigger và phạm vi áp dụng.

Ví dụ yêu cầu nội bộ:

> “Mọi ECS instance có tag `environment=prod` phải bật tính năng deletion protection.”

Ta cần làm rõ:

1. **Resource type:** ECS Instance.
2. **Điều kiện kiểm tra:** tính năng bảo vệ xóa đã bật hay chưa.
3. **Effective scope:** chỉ ECS thuộc production (ví dụ dựa trên tag nhất quán).
4. **Trigger:** đánh giá khi thay đổi cấu hình hoặc theo lịch, tùy khả năng template và mục tiêu quan sát.
5. **Đầu ra:** trạng thái tuân thủ của từng instance.
6. **Hành động:** thông báo chủ sở hữu, cập nhật cấu hình theo quy trình và đánh giá lại.

### 4.1 Ba cách xây dựng rule

| Cách | Nội dung | Ví dụ sử dụng |
| --- | --- | --- |
| **Managed rule / Rule template** | Alibaba Cloud cung cấp logic kiểm tra dựng sẵn, bạn cấu hình tham số và phạm vi | Kiểm tra tag bắt buộc, ECS deletion protection, OSS bucket public write |
| **Custom conditional rule** | Tự định nghĩa thuộc tính + toán tử + giá trị mong muốn qua giao diện, không phải viết Function Compute | Bắt buộc một thuộc tính tài nguyên có giá trị được quy định |
| **Custom function rule** | Dùng Function Compute để thực thi logic kiểm tra tự viết | Quy tắc nhiều điều kiện hoặc logic không được template/condition hỗ trợ |

Không phải mọi thuộc tính đều có sẵn cho custom conditional rule và không phải loại tài nguyên nào cũng có cùng khả năng áp dụng. Đối với custom function rule, cần thiết kế xử lý trường dữ liệu thiếu, payload lớn, quyền truy xuất cấu hình và việc trả kết quả đánh giá đúng giao thức Cloud Config. Kiểm tra tài liệu hiện hành trước khi triển khai logic production.

Một số managed rule có thể tham khảo trong thư viện rule:

- `required-tags`: kiểm tra yêu cầu tag được khai báo; cần cấu hình tham số theo mẫu được cung cấp.
- `ecs-instance-deletion-protection-enabled`: kiểm tra deletion protection của ECS.
- `oss-bucket-public-write-prohibited`: kiểm tra bucket không cho phép public write.
- `ecs-running-instance-no-public-ip`: kiểm tra trường hợp ECS đang chạy và có public IPv4.

Tên rule, các tham số và điều kiện cụ thể phải được xác nhận trên **Rule template list** trong tài khoản đang dùng. Không tự phỏng đoán rằng một rule kiểm tra mọi loại tag, mọi trạng thái của ECS hoặc mọi loại truy cập OSS.

### 4.2 Trigger và phạm vi áp dụng

**Trigger** trả lời “khi nào đánh giá?”, còn **effective scope** trả lời “đánh giá ai?”.

| Trigger | Cơ chế | Trường hợp phù hợp |
| --- | --- | --- |
| **Configuration Change** | Đánh giá khi Cloud Config ghi nhận thay đổi cấu hình liên quan | Phát hiện drift trong các thuộc tính được theo dõi |
| **Periodic** | Chạy theo chu kỳ đã cấu hình | Kiểm tra định kỳ cả khi không có thay đổi được phát hiện |
| **Manual Re-evaluate** | Người vận hành chạy lại rule | Kiểm tra sau khắc phục hoặc sau cập nhật rule |

Một rule dựng sẵn có thể được giới hạn bằng **resource type, excluded resource IDs, region, resource group hoặc tag** tùy khả năng của rule. Đặt phạm vi quá hẹp làm sót tài nguyên; đặt quá rộng có thể áp policy cho môi trường chưa sẵn sàng.

Ví dụ, nếu một rule chỉ áp dụng cho ECS có tag `environment=prod` thì **ECS bị thiếu tag `environment` có thể không được đưa vào phạm vi rule đó**. Vì vậy, nên có *rule riêng kiểm tra tag bắt buộc trên toàn bộ ECS* trước khi dùng tag để khoanh vùng những rule của production.

### 4.3 Kết quả tuân thủ

| Trạng thái | Ý nghĩa thực hành | Hướng xử lý |
| --- | --- | --- |
| **Compliant** | Tài nguyên đạt điều kiện của rule đã chạy | Theo dõi các lần đánh giá tiếp theo |
| **Non-compliant** | Tài nguyên không đáp ứng điều kiện | Xem chi tiết, xác nhận ảnh hưởng, khắc phục hoặc ghi ngoại lệ |
| **Not Applicable** | Điều kiện/rule không phù hợp với tài nguyên cụ thể | Xem lại resource type, phạm vi và cách giải thích mẫu rule |
| **Ignored** | Kết quả đã được người vận hành chủ động bỏ qua | Kiểm tra ai chấp nhận ngoại lệ, lý do và thời hạn |

**`Ignored` không có nghĩa tài nguyên đã được sửa hoặc trở thành `Compliant`.** Không gộp `Not Applicable` và `Ignored` vào số tài nguyên đạt chuẩn khi lập báo cáo nội bộ.

Trong **Rules → chọn rule → Result**, có thể xem số lượng và danh sách đánh giá. Ở trang tài nguyên **Resources → Global Resources → chọn resource**, bạn có thể kiểm tra cấu hình chính, lịch sử thay đổi và **Compliance Timeline** để xác định các lần kiểm tra theo thời gian.

## 5. Thiết kế bộ chính sách cấu hình cho một ứng dụng

Giả sử doanh nghiệp có nền tảng `orders` dùng **VPC, ECS, OSS và RDS**. Hệ thống có môi trường `dev` và `prod`; bộ phận bảo mật yêu cầu giới hạn bề mặt truy cập, trong khi vận hành cần tránh xóa nhầm và kiểm soát chi phí theo nhóm.

Bắt đầu bằng **control matrix**: biến yêu cầu kinh doanh thành điều kiện máy kiểm tra được, có chủ sở hữu và cách xử lý.

| ID nội bộ | Kiểm soát | Phạm vi đề xuất | Mức ưu tiên | Cách triển khai |
| --- | --- | --- | --- | --- |
| `GOV-001` | ECS phải có tag `environment` | Mọi ECS thuộc phạm vi quản trị | Trung bình | Managed rule `required-tags`, tham số phù hợp |
| `GOV-002` | ECS production bật deletion protection | ECS production | Cao | Managed rule `ecs-instance-deletion-protection-enabled` |
| `SEC-001` | OSS bucket không cấp quyền public write | OSS bucket thuộc hệ thống | Rất cao | Managed rule `oss-bucket-public-write-prohibited` |
| `NET-001` | ECS đang chạy không dùng public IPv4 trực tiếp, trừ ngoại lệ duyệt | Tập ECS backend production | Cao | Rule `ecs-running-instance-no-public-ip` kết hợp thiết kế load balancer |
| `GOV-003` | Tài nguyên có tag `cost_center` để đối soát chi phí | Các resource type hỗ trợ kiểm tra tag | Trung bình | Rule phù hợp cho từng loại tài nguyên |
| `OPS-001` | Cấu hình tài nguyên theo tiêu chuẩn backup/HA của tổ chức | RDS hoặc resource type liên quan được hỗ trợ | Cao | Chọn template phù hợp; nếu không có, dùng custom condition/function |

*Bảng là đề xuất thiết kế nội bộ*, không phải policy mặc định Alibaba Cloud. Cần rà soát từng managed rule, vùng hỗ trợ và danh sách thuộc tính thực tế trước khi áp dụng. Với kiểm soát phức hợp, có thể cần nhiều rule thay vì một rule duy nhất.

### 5.1 Chính sách và cấu hình kiểm tra là hai lớp khác nhau

Ví dụ chuẩn nội bộ được lưu ở hệ thống tài liệu hoặc Git:

```yaml
# Ví dụ đặc tả nội bộ, KHÔNG phải schema của Cloud Config API.
baseline: orders-prod
ownerTeam: platform
resources:
  ecs:
    requiredTags:
      - environment
      - project
      - cost_center
    deletionProtection: enabled
    publicIpPolicy: restricted
  oss:
    publicWrite: prohibited
  database:
    backupPolicy: approved-policy
response:
  critical:
    notify: security-oncall
    remediation: require-change-review
  medium:
    notify: resource-owner
    remediation: fix-in-next-approved-window
```

Từ đặc tả này, nhóm vận hành ánh xạ thành **rule thực tế**, tham số, effective scope và danh sách ngoại lệ. Cách tiếp cận này giúp người kiểm toán hiểu yêu cầu gốc và tránh lệ thuộc vào tên riêng của một template.

### 5.2 Chuẩn hóa tag và quan hệ tài khoản

Để giảm nguy cơ kiểm tra sai phạm vi, thống nhất tag như:

```text
environment = dev | stg | prod
project     = orders
owner_team  = platform
cost_center = commerce
managed_by  = terraform | manual
```

Tag hỗ trợ lọc và phân bổ chi phí theo quy trình của doanh nghiệp; **tag không phải quyền RAM**. Tài nguyên không có tag phải được phát hiện bằng rule tag bắt buộc và xử lý như một phần công việc quản trị. Nếu có nhiều tài khoản, lưu thêm account ID và region khi xuất báo cáo để phân biệt resource cùng tên.

## 6. Thực hành trên Console: đánh giá ECS theo tag và bảo vệ xóa

Thực hành nên triển khai trong **tài khoản lab**, với ECS thử nghiệm có thể thay đổi tag và thuộc tính kiểm soát. Có thể chỉ thực hiện đến bước **xem kết quả** nếu tài khoản không cho phép sửa tài nguyên.

### Bước 1. Kiểm kê tài nguyên

1. Vào **Cloud Config → Resources → Global Resources**.
2. Tìm ECS instance theo ID hoặc lọc theo resource type, region.
3. Ghi nhận `account`, `resource ID`, `region`, tag hiện có, thời điểm tạo và trạng thái tài nguyên.
4. Mở chi tiết ECS để xem phần **Core configuration information** và lịch sử cấu hình.

Ví dụ bảng theo dõi của người học:

| Account | Region | Resource ID | Tag `environment` | Deletion protection |
| --- | --- | --- | --- | --- |
| `lab-orders` | `ap-southeast-1` | `<instance-id-1>` | `prod` | Bật |
| `lab-orders` | `ap-southeast-1` | `<instance-id-2>` | Chưa có | Tắt |

Các giá trị `<instance-id-*>` là **placeholder**, không phải ID tài nguyên tồn tại thực. Thuộc tính deletion protection là trạng thái bạn cần quan sát ở ECS và đối chiếu với rule phù hợp.

### Bước 2. Tạo rule kiểm tra tag bắt buộc

1. Vào **Compliance & Audit → Rules → Create Rule**.
2. Chọn **Based on managed rule**.
3. Tìm `required-tags` và đọc mô tả, loại tài nguyên hỗ trợ cùng tham số của template.
4. Cấu hình một điều kiện tag cần kiểm tra, ví dụ khóa `environment`; nếu template yêu cầu giá trị, chọn theo chính sách và kiểu kiểm tra phù hợp.
5. Chọn resource type **ECS Instance**; giữ phạm vi đủ rộng để tài nguyên thiếu tag vẫn được xét.
6. Đặt tên rule dễ tra cứu, ví dụ `orders-ecs-required-environment`, chọn mức rủi ro và trigger phù hợp.
7. Kiểm tra màn hình xác nhận rồi tạo rule.

Không giả định `required-tags` mặc nhiên kiểm tra nhiều khóa cùng lúc. Nếu template và tham số chỉ kiểm tra một cặp key/value, hãy tạo các rule bổ sung cho `project` và `cost_center` hoặc sử dụng cơ chế kiểm tra được hỗ trợ khác.

### Bước 3. Đọc kết quả ban đầu

Trong trang rule, chọn tab **Result**. Với ví dụ giả định:

- `<instance-id-1>` có tag hợp lệ → được kỳ vọng là `Compliant`.
- `<instance-id-2>` thiếu tag cần kiểm tra → được kỳ vọng là `Non-compliant`.
- Nếu một tài nguyên được gắn trạng thái `Not Applicable`, cần kiểm tra loại tài nguyên hoặc các điều kiện áp dụng thay vì mặc định xem là vi phạm.

Kết quả thực tế phụ thuộc **đúng tham số và scope** đã đặt, tình trạng tài nguyên, độ trễ thu thập và rule đã được thực thi hay chưa.

### Bước 4. Khắc phục và đánh giá lại

1. Mở tài nguyên ECS không đạt yêu cầu trong console ECS.
2. Thêm hoặc sửa tag `environment` theo danh mục giá trị hợp lệ của doanh nghiệp.
3. Quay lại rule trên Cloud Config và chạy **Re-evaluate**, với điều kiện rule đang `Active`.
4. Kiểm tra kết quả mới và mở **Compliance Timeline** để xem thời điểm đánh giá.

Ví dụ dòng nhật ký vận hành **do nhóm tự thiết kế**, không phải JSON của Cloud Config API:

```json
{
  "policyId": "GOV-001",
  "ruleName": "orders-ecs-required-environment",
  "accountAlias": "lab-orders",
  "regionId": "ap-southeast-1",
  "resourceId": "<instance-id-2>",
  "before": "Non-compliant",
  "after": "Compliant",
  "changeTicket": "LAB-CHANGE-014",
  "verifiedBy": "platform"
}
```

Đối với rule **`ecs-instance-deletion-protection-enabled`**, có thể làm tương tự để đánh giá ECS. Không tự động bật bảo vệ xóa cho toàn bộ tài nguyên nếu chính sách vòng đời của dự án có những máy thử nghiệm cần giải phóng thường xuyên; xác định effective scope trước.

### Bước 5. Phân biệt ba tình huống

| Tình huống | Cách xử lý đúng |
| --- | --- |
| ECS thiếu tag sau khi tạo | Sửa tag và đánh giá lại |
| ECS đã có tag nhưng rule chưa cập nhật | Kiểm tra rule `Active`, trigger, thời điểm đánh giá, chạy `Re-evaluate` |
| ECS cùng tên không hiện trên Cloud Config | Kiểm tra account, region, resource ID, resource type được hỗ trợ, monitoring scope và thời gian đồng bộ |

## 7. Compliance package: quản trị một bộ kiểm soát

Khi có nhiều rule, gom chúng thành **compliance package** cho cùng mục tiêu: ví dụ `orders-prod-baseline` gồm kiểm tra tag, bảo vệ xóa ECS và chính sách OSS. Cloud Config có các **compliance package template** dựng sẵn; bạn cũng có thể kết hợp rule được chọn.

Quy trình:

1. Xác định rủi ro cần kiểm soát và các resource type có liên quan.
2. Tạo compliance package từ template phù hợp hoặc chọn tập rule.
3. Kiểm tra tham số của từng rule, effective scope và mức rủi ro trước khi áp dụng.
4. Xem **Rule Result** để biết rule nào có tài nguyên không đạt.
5. Xem **Resource Result** để biết tài nguyên nào vi phạm rule nào.
6. Nếu đang ở chế độ nhiều tài khoản, xem thêm **Member Result** để tìm tài khoản có sai lệch.
7. Ghi nhận chủ sở hữu xử lý, ngoại lệ và thời điểm xác minh.

Tài liệu Cloud Config cho biết package mới chạy đánh giá ban đầu; các lần sau phụ thuộc trigger của từng rule hoặc yêu cầu đánh giá lại. Việc tạo compliance package **không đảm bảo mọi tài nguyên đều đạt**, mà tạo cơ chế theo dõi có hệ thống.

### Đo tỷ lệ tuân thủ mà không làm sai số liệu

Một chỉ số đơn giản cho **một rule và một thời điểm báo cáo**:

```text
Tỷ lệ tuân thủ = compliant / (compliant + non-compliant) × 100%
```

Ví dụ: 18 tài nguyên đạt, 2 tài nguyên không đạt, 3 `Not Applicable`, 1 `Ignored`. Tỷ lệ theo công thức này là **18 / 20 = 90%**. Cần báo cáo **riêng** 3 tài nguyên không áp dụng và 1 tài nguyên bị bỏ qua, vì không thuộc mẫu số của công thức nội bộ đã chọn.

Không lấy `Total resources evaluated` tích lũy theo thời gian làm mẫu số “số tài nguyên hiện tại”, vì chỉ số tích lũy của trang rule có thể bao gồm tài nguyên đã bị giải phóng. Khi tổng hợp nhiều rule, tránh cộng số lần vi phạm thành “số tài nguyên duy nhất” nếu một tài nguyên có thể vi phạm nhiều rule.

## 8. Quản trị nhiều tài khoản bằng account group

Với ứng dụng production quy mô lớn, tài nguyên có thể trải trên nhiều Alibaba Cloud account. Cloud Config hỗ trợ **account group** từ **Resource Directory** để ban quản trị hoặc delegated administrator xem dữ liệu và áp dụng baseline trên nhiều thành viên.

```mermaid
flowchart TB
    RD["Resource Directory"] --> M["Management / Delegated Administrator"]
    M --> AG["Cloud Config Account Group: production"]
    AG --> A["Account: orders-prod"]
    AG --> B["Account: payments-prod"]
    AG --> C["Account: shared-services"]
    AG --> Rules["Compliance package / rules của nhóm"]
    Rules --> Results["Kết quả theo rule, resource, member"]
```

**Account group** khác với **resource group**:

- **Account group** tập hợp nhiều tài khoản thành viên để Cloud Config quản trị tập trung.
- **Resource group** tổ chức tài nguyên theo một phạm vi quản trị trong Alibaba Cloud.
- **Tags** mô tả đặc tính tài nguyên và có thể tham gia lọc effective scope.

Theo tài liệu Cloud Config, có thể tạo account group gồm toàn bộ thành viên, nhóm tùy chỉnh hoặc nhóm theo folder của Resource Directory. Thành viên trong nhóm tùy chỉnh **không tự được thêm vào** chỉ vì tổ chức có tài khoản mới; cần chú ý đồng bộ danh sách thành viên theo loại group.

Trong chế độ nhiều tài khoản, rule hoặc compliance package tạo trong account group có thể áp dụng cho các tài nguyên của tài khoản thành viên. Trước khi áp dụng, phải thống nhất baseline toàn tổ chức và xác minh quản trị viên có quyền/ủy quyền phù hợp.

Một số tổ chức nên sử dụng các account group `prod` và `nonprod` khác nhau để áp dụng **baseline nghiêm ngặt và vòng đời ngoại lệ khác nhau**, nhưng vẫn có các rule nền tảng chung về tag và an toàn truy cập.

## 9. Xử lý sai lệch: thông báo, ngoại lệ, khắc phục

### 9.1 Từ kết quả tới hành động

Đối với một `Non-compliant`, nên thu thập ít nhất:

- Account ID/alias, region, resource type, resource ID.
- Rule ID/name, các tham số và effective scope tại thời điểm kiểm tra.
- Trạng thái hiện tại, thời điểm kiểm tra, cấu hình liên quan và lý do không đạt.
- Mức độ ảnh hưởng, chủ tài nguyên, thông tin change ticket và hạn khắc phục.
- Kết quả sau khi sửa, người xác minh, bằng chứng đánh giá lại.

Cloud Config hỗ trợ xem **configuration history** và **compliance timeline**. Khi cần biết ai thực hiện thay đổi, đối chiếu thêm các sự kiện liên quan từ **ActionTrail**; khi cần cảnh báo, cấu hình luồng delivery/CloudMonitor theo sản phẩm.

### 9.2 Remediation tự động hoặc thủ công

Cloud Config hỗ trợ hai hướng remediation chính:

| Cơ chế | Công nghệ liên quan | Thích hợp |
| --- | --- | --- |
| **Template remediation** | **Operation Orchestration Service (OOS)**, áp dụng với một số rule template được hỗ trợ | Hành động sửa cấu hình chuẩn hóa, ít nhánh điều kiện |
| **Custom remediation** | **Function Compute**, logic do nhóm tự triển khai | Quy trình sửa tùy chỉnh, cần kiểm soát điều kiện nghiệp vụ |

Remediation có thể được cấu hình để chạy tự động theo điều kiện. **Việc bật auto-remediation là quyết định thay đổi hạ tầng thực sự**: ví dụ đưa ACL của bucket về `Private` có thể làm gián đoạn hệ thống đang chủ ý cung cấp tài nguyên công khai; dừng ECS có public IP có thể ngắt dịch vụ.

Cách triển khai an toàn cho môi trường học tập và giai đoạn đưa vào production:

1. Bật rule ở chế độ **quan sát và ghi nhận**, đối chiếu kết quả.
2. Thử remediation ở lab/staging với tài nguyên dùng cho thử nghiệm.
3. Xác định rõ điều kiện chạy, hành vi khi lặp lại, quyền RAM tối thiểu và cách khôi phục.
4. Quy định rule nào được tự sửa, rule nào cần phê duyệt thay đổi trước khi chạy.
5. Theo dõi kết quả thực thi remediation, đánh giá lại và phát hiện sai lệch tái diễn.

Một số remediation template chỉ có cho **rule dựng sẵn cụ thể**; không thể giả định mọi rule đều hỗ trợ OOS hoặc các thao tác khắc phục giống nhau.

### 9.3 Quản lý ngoại lệ `Ignored`

Có thể có ngoại lệ được chấp nhận, ví dụ ECS ở một môi trường diễn tập tạm thời cần cấu hình khác chuẩn. Với ngoại lệ như vậy, nên ghi rõ:

```yaml
# Phiếu ngoại lệ nội bộ, KHÔNG phải API request.
exceptionId: EXC-2026-014
resourceId: <instance-id>
ruleName: ecs-running-instance-no-public-ip
reason: "Môi trường diễn tập có public IP tạm thời"
ownerTeam: platform
approvedBy: security-lead
expiresAt: "2026-12-31"
followUp: "Xóa public IP và đánh giá lại rule"
```

Cloud Config có thao tác **Ignore Evaluation Result** và API hỗ trợ đặt thời hạn bỏ qua trong những trường hợp được hỗ trợ. Cần kiểm tra thời hạn và chính sách ngoại lệ, tránh để `Ignored` vĩnh viễn trở thành cách che giấu các cấu hình không an toàn. Khi đánh giá lại, các tài nguyên đã bị ignore có thể **không được đánh giá lại theo mặc định**, trừ khi chọn tùy chọn bao gồm chúng hoặc khôi phục kết quả trước.

## 10. Xuất dữ liệu, cảnh báo và chi phí

Cloud Config có khả năng chuyển dữ liệu cấu hình, lịch sử thay đổi và sự kiện không tuân thủ tới dịch vụ liên quan, tùy loại delivery:

| Đích | Dùng để | Điều cần chuẩn bị |
| --- | --- | --- |
| **Simple Log Service (SLS)** | Truy vấn, phân tích và đối chiếu lịch sử/sự kiện | Logstore, quyền ghi, retention, dự toán lưu trữ/truy vấn |
| **Object Storage Service (OSS)** | Lưu snapshot hoặc dữ liệu phục vụ kiểm toán | Bucket phù hợp, chính sách bảo vệ dữ liệu, lifecycle và retention |
| **Simple Message Queue (formerly MNS)** | Đẩy sự kiện vào hệ thống xử lý tự động | Topic, subscriber, chống xử lý trùng sự kiện |
| **CloudMonitor event alert** | Thông báo khi có sự kiện không tuân thủ được gửi tới CloudMonitor | Bật non-compliance event delivery và cấu hình cảnh báo |

Không bắt buộc bật tất cả đích delivery. Tùy yêu cầu, nhóm có thể chỉ dùng dashboard của Cloud Config; khi cần kiểm toán tập trung hay tự động phân công ticket mới thêm kênh chuyển dữ liệu.

**Chi phí:** tài liệu Alibaba Cloud (cập nhật tháng 6/2026) cho biết bản thân Cloud Config miễn phí trong giai đoạn **public preview** cho tài khoản hợp lệ. Tuy nhiên các dịch vụ dùng kèm như Function Compute, SLS, OSS hoặc MNS có cơ chế tính phí riêng. Vì chính sách thương mại có thể thay đổi, cần kiểm tra tài liệu **Billing** hiện hành trước khi dự toán production.

Một dashboard quản trị có thể theo dõi các chỉ số:

- Số tài nguyên được theo dõi theo account, region, resource type.
- Số rule đang `Active`, số rule chưa có dữ liệu đánh giá.
- Số tài nguyên `Non-compliant` theo mức rủi ro, người phụ trách và tuổi của sự cố.
- Số ngoại lệ `Ignored` sắp hết hạn.
- Thời gian trung bình từ phát hiện đến khắc phục và đánh giá lại.
- Mức sử dụng SLS/OSS/Function Compute phục vụ kiểm toán và remediation.

## 11. Lỗi thường gặp và cách phân tích

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hành động |
| --- | --- | --- |
| Không thấy một ECS/RDS/OSS trong Global Resources | Chưa kích hoạt, đang đồng bộ, sai account, resource type không được hỗ trợ hoặc nằm ngoài monitoring scope | Kiểm tra account/region/ID và danh sách loại được hỗ trợ; xem thời gian đồng bộ |
| Có tài nguyên nhưng chưa có kết quả | Rule chưa chạy, `Inactive`, không đúng scope hoặc trigger chưa xảy ra | Kiểm tra trạng thái rule, effective scope, chạy `Re-evaluate` |
| Rule báo `Not Applicable` ngoài dự tính | Resource type hoặc điều kiện của rule không phù hợp | Đọc lại mô tả template và phạm vi áp dụng |
| ECS thiếu tag nhưng rule production không phát hiện | Rule chỉ xét tài nguyên đã mang tag `environment=prod` | Bổ sung rule kiểm tra tag trên phạm vi rộng |
| Đã sửa tag nhưng kết quả vẫn cũ | Chưa có lần đánh giá mới hoặc đang dùng kết quả cache/old timeline | Kiểm tra thời điểm đánh giá, chạy lại rule |
| Một tài nguyên `Ignored` không được cập nhật | Re-evaluate mặc định bỏ qua tài nguyên ignored | Khôi phục kết quả hoặc chọn đánh giá lại cả tài nguyên ignored |
| Bản báo cáo account group thiếu tài khoản | Sai group, loại group tùy chỉnh chưa thêm thành viên, thiếu quyền quản trị | Kiểm tra Resource Directory và thành viên account group |
| Remediation gây gián đoạn ứng dụng | Hành động sửa thay đổi cấu hình mà ứng dụng phụ thuộc | Dừng tự động hóa, khôi phục theo runbook, rà soát rule và phạm vi |
| Compliance rate có vẻ tăng bất thường | Đếm cả `Not Applicable`/`Ignored` là đạt, hoặc bỏ sót rule ngoài scope | Xác định lại mẫu số và báo cáo trạng thái riêng |
| Chi phí log tăng sau khi bật Cloud Config | Delivery tới SLS/OSS/MNS hoặc custom Function Compute phát sinh sử dụng | Kiểm tra retention, bộ lọc sự kiện, số lần invoke và bảng giá dịch vụ liên quan |

Trình tự điều tra gợi ý:

```text
Tài nguyên có tồn tại?
  -> Đúng account, region và ID?
  -> Resource type được Cloud Config hỗ trợ và đang monitor?
  -> Rule Active, đúng loại tài nguyên và effective scope?
  -> Trigger đã xảy ra hoặc đã Re-evaluate?
  -> Kết quả mới nhất thuộc thời điểm nào?
  -> Nếu Non-compliant: nguyên nhân, tác động và người chịu trách nhiệm?
  -> Khắc phục / ngoại lệ -> đánh giá lại -> lưu bằng chứng.
```

## 12. Bài tập tình huống

**Bối cảnh:** công ty vận hành `orders` tại Singapore với ECS ứng dụng, OSS lưu chứng từ và RDS lưu dữ liệu. Tài khoản `prod` và `dev` thuộc cùng Resource Directory. Quy định nội bộ yêu cầu:

- ECS phải có tag `environment` và `cost_center`.
- ECS production phải bật deletion protection.
- OSS không được cho phép public write.
- Các sai lệch nghiêm trọng phải đến được nhóm bảo mật để xử lý.
- Mỗi tháng phải có số liệu tỷ lệ tuân thủ và tình trạng ngoại lệ.

**Yêu cầu thực hiện:**

1. Vẽ luồng Cloud Config từ theo dõi resource type đến rule evaluation, cảnh báo, remediation và đánh giá lại. Chỉ ra chỗ dùng RAM và ActionTrail.
2. Chọn monitoring scope phù hợp; giải thích hậu quả nếu loại ECS bị bỏ khỏi phạm vi giám sát một tuần.
3. Lập ít nhất **ba rule** có tên, resource type, effective scope, trigger, mức rủi ro và người xử lý. Giải thích cách bắt được ECS **thiếu** tag `environment`.
4. Đề xuất cấu trúc account group và compliance package để tổng hợp `prod`, nhưng không vô tình áp baseline production cho `dev`.
5. Đọc bảng kết quả giả định dưới đây và tính tỷ lệ tuân thủ theo công thức bài học:

   | Rule | Compliant | Non-compliant | Not Applicable | Ignored |
   | --- | ---: | ---: | ---: | ---: |
   | `ecs-instance-deletion-protection-enabled` | 14 | 4 | 2 | 1 |

6. Với một OSS bucket `Non-compliant`, mô tả quy trình điều tra trước khi sửa ACL; nêu khi nào cần phê duyệt thay đổi và bằng chứng nào phải lưu.
7. Lập kế hoạch cảnh báo và báo cáo hằng tháng, chỉ ra dịch vụ tích hợp có thể phát sinh chi phí.

**Gợi ý kiểm tra bài 5:** tỷ lệ theo công thức đã định là `14 / (14 + 4) × 100% ≈ 77,8%`. Cần báo riêng **2 Not Applicable** và **1 Ignored**; không suy ra rằng mọi tài nguyên thuộc hệ thống đều đã được đánh giá.

**Tiêu chí hoàn thành:** giải thích được ranh giới giữa cấu hình tài nguyên và kết quả đánh giá; chọn đúng phạm vi rule; không che khuất tài nguyên thiếu tag; phân biệt cảnh báo với remediation; quản lý ngoại lệ có thời hạn; có quy trình kiểm tra lại sau khi sửa.

## Tài liệu tham khảo chính thức

Các liên kết dưới đây là tài liệu Alibaba Cloud dùng để đối chiếu tính năng và hướng dẫn thực hành; các bước console hoặc khả năng hỗ trợ có thể thay đổi theo phiên bản dịch vụ.

1. [What is Cloud Config?](https://www.alibabacloud.com/help/en/cloud-config/latest/what-is-cloud-config) — mục tiêu, kiến trúc, giới hạn quan sát và tích hợp.
2. [Activate Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/latest/activate-the-configuration-audit-service) và [AliyunServiceRoleForConfig](https://www.alibabacloud.com/help/en/cloud-config/latest/manage-the-service-linked-role-for-cloud-config) — kích hoạt và quyền dịch vụ.
3. [Monitoring scope overview](https://www.alibabacloud.com/help/en/cloud-config/latest/monitoring-scope-overview) — phạm vi resource type và lịch sử khi ngừng theo dõi.
4. [Definition and execution of rules](https://www.alibabacloud.com/help/en/cloud-config/latest/rule-definition-and-implementation) — rule, trigger và kết quả.
5. [Create a rule based on a managed rule](https://www.alibabacloud.com/help/en/cloud-config/latest/create-a-rule-based-on-a-managed-rule), [Custom conditional rules](https://www.alibabacloud.com/help/en/cloud-config/latest/custom-rules-based-on-conditions) và [Custom function rules](https://www.alibabacloud.com/help/en/cloud-config/latest/custom-rule-functions) — ba cách cấu hình rule.
6. [View the compliance evaluation results](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-compliance-evaluation-results) và [Run an on-demand evaluation](https://www.alibabacloud.com/help/en/cloud-config/latest/manually-re-evaluate-resources) — xem trạng thái và đánh giá lại.
7. [View the compliance timeline](https://www.alibabacloud.com/help/en/cloud-config/latest/global-resources-view-the-compliance-timeline-of-a-resource) — đọc lịch sử kiểm tra.
8. [Create a compliance package](https://www.alibabacloud.com/help/en/cloud-config/latest/create-a-compliance-package) và [Create an account group](https://www.alibabacloud.com/help/en/cloud-config/latest/create-an-account-group) — áp dụng baseline và quản trị nhiều tài khoản.
9. [Remediation overview](https://www.alibabacloud.com/help/en/cloud-config/latest/remediation-settings-overview) — OOS, Function Compute và lưu ý tránh gián đoạn.
10. [Compliance Report](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-report), [CloudMonitor non-compliance alerts](https://www.alibabacloud.com/help/en/cloud-config/latest/419303) và [Cloud Config Billing](https://www.alibabacloud.com/help/en/cloud-config/latest/billings-methods) — báo cáo, cảnh báo và chi phí.
