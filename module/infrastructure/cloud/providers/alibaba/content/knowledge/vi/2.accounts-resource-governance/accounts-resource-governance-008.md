# ActionTrail và truy vết thao tác quản trị

Trong Alibaba Cloud, một thay đổi nhỏ như mở cổng mạng trên security group, sửa chính sách RAM, xóa đối tượng lưu trữ hoặc dừng máy chủ ECS có thể làm gián đoạn ứng dụng hay tạo rủi ro bảo mật. Khi sự cố xảy ra, nhóm vận hành cần trả lời được: **ai đã thao tác, thao tác gì, vào lúc nào, tại account và region nào, từ đâu, kết quả ra sao?** **ActionTrail** là dịch vụ ghi nhận các sự kiện hoạt động trong tài khoản Alibaba Cloud, hỗ trợ điều tra, kiểm toán và theo dõi thay đổi tài nguyên.

Bài học **ActionTrail và truy vết thao tác quản trị** nằm trong chương **Tài khoản và quản trị tài nguyên** của module **CLOUD_PROVIDERS_ALIBABA**. Nội dung kết nối việc quản lý account/RAM với quá trình xây dựng và vận hành ứng dụng trên VPC, ECS, OSS, cơ sở dữ liệu, container và serverless; đồng thời đặt trọng tâm vào an toàn, khả năng mở rộng, quan sát và kiểm soát chi phí lưu nhật ký.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ActionTrail ghi lại những hoạt động nào và phân biệt **management event**, **data event** và **Insights event**.
2. Đọc bản ghi sự kiện, nhận diện `eventTime`, `eventName`, `userIdentity`, `acsRegion`, `sourceIpAddress`, `requestId` và kết quả thực thi.
3. Truy vết một thay đổi tài nguyên qua Console, đối chiếu bằng chứng từ API và các dịch vụ quan sát liên quan.
4. Thiết kế trail gửi sự kiện về Simple Log Service (SLS) hoặc Object Storage Service (OSS) để phục vụ lưu trữ dài hạn.
5. Xây dựng quy trình truy vết nhiều account với Resource Directory, phân quyền RAM, kiểm soát quyền sửa/xóa log và kiểm tra tính liên tục của luồng audit.
6. Nhận biết giới hạn thời gian lưu mặc định, độ trễ cung cấp sự kiện, sự khác biệt về loại sự kiện và các khoản phí có thể phát sinh.

## 1. ActionTrail giải quyết vấn đề gì?

Một hạ tầng cloud có thể được thay đổi qua Console, Alibaba Cloud CLI, SDK, OpenAPI, tự động hóa CI/CD hoặc hành động từ các dịch vụ. Nếu chỉ xem **trạng thái hiện tại** của tài nguyên, ta thường không biết chuỗi thao tác dẫn đến trạng thái đó. ActionTrail cung cấp **dấu vết hoạt động (audit trail)**: các sự kiện ghi nhận thao tác liên quan đến tài khoản và tài nguyên.

Ví dụ: một ứng dụng web trên ECS bỗng truy cập được từ Internet vào một cổng quản trị. Kiểm tra security group chỉ cho biết quy tắc **đang tồn tại**; ActionTrail có thể giúp tìm thao tác thêm/sửa quy tắc, danh tính thực hiện, địa chỉ IP nguồn và thời điểm. Sau đó nhóm vận hành đối chiếu với lịch sử triển khai và thay đổi được phê duyệt để xác định nguyên nhân.

ActionTrail hỗ trợ ba mục đích thường gặp:

| Mục đích | Câu hỏi điều tra | Ví dụ |
|---|---|---|
| **Theo dõi thay đổi** | Ai tạo, sửa, xóa tài nguyên? | Ai thêm quy tắc ingress vào security group của ECS? |
| **Kiểm toán quyền** | Ai dùng quyền nào để thực hiện thao tác nhạy cảm? | Ai sửa RAM policy hoặc tạo một RAM user mới? |
| **Phân tích sự cố và an ninh** | Có dấu hiệu truy cập khác thường hoặc thay đổi bất ngờ không? | Có nhiều lệnh API lỗi từ một nguồn lạ trước khi tài nguyên bị thay đổi? |

**ActionTrail không thay thế log ứng dụng hay giám sát hiệu năng.** Khi lỗi HTTP 500 xảy ra trên backend, log ứng dụng giúp đọc stack trace; CloudMonitor hỗ trợ kiểm tra CPU, bộ nhớ hoặc trạng thái giám sát; ActionTrail giúp điều tra liệu có thao tác quản trị cloud nào diễn ra gần thời điểm lỗi hay không.

## 2. Sự kiện quản trị, sự kiện dữ liệu và Insights

### 2.1. Management events: hoạt động ở lớp điều khiển

**Management event** ghi nhận các thao tác quản lý tài nguyên (control plane), chẳng hạn tạo ECS instance, cập nhật security group, thay đổi cấu hình mạng, tạo VPC, sửa chính sách RAM hoặc đăng nhập Console. Một số thao tác chỉ đọc cấu hình cũng là management event.

Theo tài liệu ActionTrail, mặc định hệ thống lưu và cho tra cứu **management events trong cửa sổ 90 ngày gần nhất** của từng tài khoản, không cần tạo trail mới để bắt đầu tra cứu các sự kiện này. Để giữ dữ liệu lâu hơn, cần thiết lập nơi nhận sự kiện. Mặc định này **không đồng nghĩa mọi loại hoạt động đều được thu thập**.

### 2.2. Data events: hoạt động trên dữ liệu trong tài nguyên

**Data event** ghi nhận một số thao tác đọc/ghi thuộc lớp dữ liệu (data plane), chẳng hạn truy xuất object trong OSS hoặc các thao tác dữ liệu được dịch vụ hỗ trợ. Loại sự kiện này có thể có tần suất rất cao.

**Data events không được ActionTrail thu thập và lưu mặc định.** Cần tạo trail, chọn các loại data event mà dịch vụ hỗ trợ và thiết lập đích chuyển sự kiện. Không nên kỳ vọng có đầy đủ lịch sử đọc object trong OSS nếu trước đó chỉ sử dụng lịch sử management event mặc định.

### 2.3. Insights events: phát hiện hoạt động bất thường

**Insights** phân tích management events để phát hiện một số dấu hiệu khác thường như tần suất gọi API tăng đột biến, tỷ lệ API lỗi bất thường, địa chỉ IP lạ, thay đổi quyền hoặc dấu hiệu che giấu trail. Đây là loại sự kiện phân tích bổ sung, cần kiểm tra tính khả dụng, cách bật và thiết lập tương ứng trước khi sử dụng.

| Đặc tính | Management events | Data events | Insights events |
|---|---|---|---|
| Đối tượng | Thao tác quản trị tài nguyên/tài khoản | Thao tác trên dữ liệu trong dịch vụ được hỗ trợ | Hoạt động bất thường suy ra từ management events |
| Ví dụ | `CreateVpc`, `CreateUser`, `AuthorizeSecurityGroup` | Đọc/ghi object OSS khi đã bật ghi nhận phù hợp | Bất thường về IP hoặc tỷ lệ lỗi API |
| Mặc định | Có lịch sử 90 ngày để truy vấn | Không thu thập/lưu mặc định | Cần kiểm tra và bật tính năng theo nhu cầu |
| Giá trị điều tra | Tìm ai thay đổi cấu hình | Tìm ai tương tác với dữ liệu | Ưu tiên điều tra dấu hiệu khác thường |
| Lưu ý chi phí | Trail gửi SLS/OSS có thể phát sinh phí | Khối lượng lớn, cần chọn lọc | Kiểm tra định giá và giới hạn tính năng |

**Điểm dễ nhầm:** thuộc tính `eventRW` với giá trị `Read` hoặc `Write` là cách phân loại thao tác **trong một management event**. Nó khác với khái niệm **data event**. Một API `DescribeInstances` là thao tác quản trị dạng đọc, còn việc ứng dụng đọc nội dung một OSS object là thao tác ở lớp dữ liệu.

## 3. Bản ghi ActionTrail gồm những gì?

Khi một hoạt động được ghi nhận, ActionTrail tạo **event** có các trường mô tả nguồn, thời điểm, danh tính và kết quả. Tập trường cụ thể có thể thay đổi theo dịch vụ, loại sự kiện và phương thức gọi.

| Trường | Ý nghĩa khi truy vết | Cách sử dụng |
|---|---|---|
| `eventId` | Mã định danh sự kiện trong ActionTrail | Đối chiếu sự kiện cụ thể, tránh nhầm với bản ghi khác |
| `eventTime` | Thời gian xảy ra sự kiện, thể hiện theo UTC | Đưa vào dòng thời gian điều tra; quy đổi múi giờ khi lập báo cáo |
| `serviceName` / `eventSource` | Dịch vụ nguồn | Lọc theo ECS, RAM, VPC, OSS ... |
| `eventName` | Tên hành động API hoặc sự kiện | Tìm thao tác như `CreateUser`, `CreateVpc` |
| `eventType` | Dạng sự kiện, ví dụ `ApiCall`, `ConsoleSignin`, `ConsoleOperation` | Phân biệt gọi API, đăng nhập Console và thao tác khác |
| `eventCategory` | Phân loại như `Management` | Giới hạn kiểu sự kiện cần điều tra |
| `eventRW` | `Read` hoặc `Write` của management event | Ưu tiên các thao tác có thay đổi cấu hình |
| `acsRegion` | Region liên quan | Khoanh vùng tài nguyên; kết hợp thông tin về global event |
| `userIdentity` | Danh tính gửi yêu cầu | Kiểm tra account, RAM user, assumed role hoặc hệ thống |
| `sourceIpAddress` | Nguồn của yêu cầu, có thể là IP hoặc tên dịch vụ | Tìm điểm xuất phát, đối chiếu mạng/VPN/NAT |
| `userAgent` | Thông tin client tạo yêu cầu | Gợi ý Console, SDK, CLI hay công cụ tự động |
| `requestParameters` | Tham số yêu cầu được ghi nhận | Kiểm tra tài nguyên và giá trị cấu hình bị tác động |
| `responseElements` | Thông tin phản hồi được ghi nhận | Kiểm tra kết quả được hệ thống trả về |
| `errorCode` / `errorMessage` | Lỗi nếu thực hiện không thành công | Phân biệt yêu cầu thành công, lỗi quyền, lỗi tham số ... |
| `requestId` | Mã yêu cầu API của dịch vụ | Ghép với log API, yêu cầu hỗ trợ và dữ liệu quan sát khác |
| `resourceType` / `resourceName` | Kiểu/tên tài nguyên liên quan nếu có | Tìm theo Instance ID, VPC ID hoặc security group |

`eventId` và `requestId` phục vụ những mục đích khác nhau: một mã xác định bản ghi audit, mã kia liên quan đến yêu cầu của dịch vụ. Không nên dùng hai giá trị thay thế nhau.

### JSON minh họa: ai vừa mở thêm một quy tắc security group?

Ví dụ **giả lập đã rút gọn** dưới đây nhằm giải thích cách đọc dữ liệu, không phải log thật của một tài khoản:

~~~json
{
  "eventId": "a1111111-b222-c333-d444-e55555555555",
  "eventTime": "2026-11-29T03:10:00Z",
  "eventCategory": "Management",
  "eventType": "ApiCall",
  "eventRW": "Write",
  "serviceName": "Ecs",
  "eventName": "AuthorizeSecurityGroup",
  "acsRegion": "ap-southeast-1",
  "sourceIpAddress": "203.0.113.10",
  "userAgent": "AlibabaCloudCLI/example",
  "userIdentity": {
    "type": "ram-user",
    "accountId": "1234567890123456",
    "principalId": "example-principal",
    "userName": "ops-lab"
  },
  "requestParameters": {
    "RegionId": "ap-southeast-1",
    "SecurityGroupId": "sg-example",
    "IpProtocol": "tcp",
    "PortRange": "22/22",
    "SourceCidrIp": "0.0.0.0/0"
  },
  "requestId": "EXAMPLE-REQUEST-ID"
}
~~~

Kết quả phân tích ban đầu:

- **Lúc nào?** `2026-11-29T03:10:00Z` (UTC); ở Việt Nam (UTC+7) là 10:10 cùng ngày.
- **Ai?** Theo log, một danh tính RAM user có tên `ops-lab` trong account nêu trên gửi yêu cầu. Muốn quy trách nhiệm cho **con người**, còn cần đối chiếu quyền sở hữu tài khoản, lịch sử đăng nhập, quy trình phê duyệt và tình trạng lộ credentials.
- **Làm gì?** Gọi `AuthorizeSecurityGroup`, có tham số mở TCP/22 với nguồn `0.0.0.0/0` (mọi địa chỉ IPv4) cho security group ví dụ.
- **Ở đâu?** Region Singapore (`ap-southeast-1`); IP nguồn minh họa `203.0.113.10` là địa chỉ dùng cho tài liệu.
- **Kết quả?** Đoạn log rút gọn chưa đủ dữ liệu để kết luận yêu cầu thực sự thành công. Cần xem phản hồi, lỗi và trạng thái quy tắc hiện tại.

**Lưu ý bảo mật:** bản ghi có thể chứa thông tin tài nguyên, danh tính, tham số yêu cầu hoặc dữ liệu nhạy cảm. Trước khi chia sẻ log ra ngoài đội điều tra, cần che tài khoản, IP thực tế và các trường nhạy cảm theo chính sách của tổ chức.

## 4. Truy vấn lịch sử 90 ngày trên ActionTrail Console

Để tra cứu một sự kiện quản trị gần đây mà chưa có hệ thống lưu trữ log riêng, bắt đầu ở **ActionTrail Console**:

1. Đăng nhập bằng account/RAM role có quyền truy vấn ActionTrail theo chính sách tổ chức.
2. Mở **ActionTrail → Events → Event Query** (nhãn giao diện có thể thay đổi).
3. Chọn **region xảy ra sự kiện**. Với API/tài nguyên thuộc một region, chọn region tương ứng; một số **global event** được tra cứu tại **Singapore** theo hướng dẫn Console hiện hành.
4. Chọn khoảng thời gian đủ bao phủ mốc nghi ngờ. Tránh chọn mặc định quá hẹp khi điều tra.
5. Lọc theo một tiêu chí phù hợp, chẳng hạn tên dịch vụ, `eventName`, operator, resource, loại đọc/ghi hoặc Event ID.
6. Mở **View Event Details** để xem thông tin và JSON đầy đủ; ghi lại `eventId`, `requestId`, `eventTime`, `userIdentity`, region và kết quả.
7. Đối chiếu tiếp với hệ thống lưu dấu vết thay đổi ứng dụng, hạ tầng và lịch phê duyệt.

**Một vài giới hạn cần nhớ:**

- Truy vấn sự kiện quản trị mặc định chỉ có **90 ngày gần nhất**; nếu sự kiện cũ hơn, cần có trail gửi log đến nơi lưu trữ lâu dài đã thiết lập trước đó.
- Tài liệu ActionTrail nêu có thể phải **đợi khoảng 10 phút** sau khi hoạt động phát sinh trước khi tìm thấy nó trong phần Event Query Console. Không tìm thấy ngay lập tức chưa đủ để kết luận không có sự kiện.
- Tra cứu mặc định trong Console gắn với **region đang chọn** và có những giới hạn bộ lọc. Với truy vấn nhiều điều kiện, nhiều region hoặc lưu dài hạn, nên dùng nguồn log đã chuyển đến SLS hay khả năng advanced query phù hợp.
- Phạm vi dữ liệu theo **account**: cần xác nhận mình đang đăng nhập đúng account. Nếu hạ tầng nhiều account, xem phần multi-account trail bên dưới.

### Ví dụ: tìm ai đã tạo RAM user

Thao tác `CreateUser` thuộc RAM có thể là global event. Theo hướng dẫn hiện hành, vào Event Query tại region Singapore, tìm `CreateUser`, mở JSON và kiểm tra `userIdentity`. Thông tin `userName` hữu ích nhưng khi `type=assumed-role` có thể biểu thị vai trò và tên phiên; cần theo dấu phiên role để biết nguồn danh tính thực tế.

### Ví dụ: tìm ai đã tạo VPC

Chọn region của VPC, đặt dịch vụ **VPC** và lọc thao tác ghi hoặc `CreateVpc`. Tại event tương ứng, dùng `userIdentity`, `requestParameters`, `acsRegion` và `eventTime` để đối chiếu kế hoạch triển khai. Một môi trường nhiều region phải tìm ở đúng vùng phát sinh sự kiện.

## 5. Thiết kế trail để giữ lịch sử lâu dài

**Trail** là cấu hình chuyển sự kiện ActionTrail tới đích lưu trữ hoặc phân tích. Nó cần được thiết kế từ sớm, trước khi xảy ra sự cố cần tra cứu lịch sử dài hạn. Nên coi việc thu thập và lưu audit là một phần của **quản trị nền tảng cloud**, cùng với RAM, mạng và kiểm soát tài nguyên.

~~~mermaid
flowchart LR
    A["Console / CLI / SDK / OpenAPI"] --> B["Dịch vụ Alibaba Cloud"]
    B --> C["ActionTrail: sự kiện"]
    C --> D["Truy vấn quản trị mặc định<br/>90 ngày"]
    C --> E["Trail: cấu hình chuyển sự kiện"]
    E --> F["SLS Logstore"]
    E --> G["OSS bucket"]
    F --> H["Tra cứu, phân tích, cảnh báo"]
    G --> I["Lưu trữ, lưu giữ bằng chứng"]
    H --> J["Điều tra sự cố / kiểm toán"]
    I --> J
~~~

### Chọn đích: SLS hay OSS?

| Tiêu chí | Simple Log Service (SLS) | Object Storage Service (OSS) |
|---|---|---|
| Nhu cầu chính | Tra cứu, thống kê, phân tích và cảnh báo | Lưu trữ log dạng tệp, lưu lịch sử dài hạn |
| Cách dùng phổ biến | Truy vấn theo trường sự kiện, dựng báo cáo audit | Tổ chức log theo thời gian, lưu trữ và xuất phục vụ điều tra |
| Vận hành | Cần thiết lập thời gian lưu, chỉ mục và quyền truy cập | Cần quy tắc retention/lifecycle, quyền bucket, cơ chế bảo vệ xóa |
| Chi phí | Có thể tính theo ingest, lưu trữ, chỉ mục, truy vấn và các tài nguyên liên quan | Có thể tính theo dung lượng, yêu cầu, truy xuất và vòng đời lưu trữ |
| Phù hợp | SOC, vận hành hàng ngày, phân tích API | Lưu giữ bằng chứng dài hạn và kiểm toán định kỳ |

Một thiết kế có thể sử dụng **SLS để tìm kiếm nhanh** và **OSS để lưu trữ dài hạn** nếu tính năng, quyền và ngân sách cho phép. Không nên giả định có log ở cả hai nơi nếu chưa cấu hình và kiểm tra thực tế.

### Tạo single-account trail theo Console

1. Xác định account cần audit, phạm vi region và các yêu cầu thời gian lưu.
2. Mở ActionTrail → **Trails** và chọn region quản lý cấu hình trail (*home region*).
3. Chọn **Create Trail** và đặt tên nhận diện rõ, ví dụ `audit-management-prod`.
4. Chọn **Management Event**: ưu tiên bao phủ cả **Read** và **Write** khi yêu cầu kiểm toán đầy đủ; cân nhắc các event loại dữ liệu nếu thực sự cần và được hỗ trợ.
5. Chọn đích SLS (project/Logstore) hoặc OSS (bucket), xem cấu hình region, quyền dịch vụ và thông số nhận log.
6. Kiểm tra tùy chọn bao phủ các region. Tài liệu hiện hành cho biết trail có thể áp dụng trên tất cả region mặc định, nhưng cần xác minh trực tiếp cấu hình và mục tiêu hệ thống.
7. Xác nhận tạo trail; sau đó phát sinh một **thao tác thử chỉ đọc** đã biết và kiểm tra sự kiện có được chuyển đến đích hay chưa.
8. Ghi lại tên trail, tài khoản sở hữu, đích lưu, chính sách retention, người chịu trách nhiệm và cơ chế cảnh báo khi luồng chuyển log lỗi.

**Quan trọng:** tạo trail chủ yếu chuyển **các sự kiện phát sinh sau khi trail được tạo**. Nếu cần bổ sung lịch sử gần đây, kiểm tra tính năng **data backfill** và điều kiện sử dụng; theo tài liệu 2026, việc dùng backfill có thể yêu cầu được cấp quyền qua hỗ trợ Alibaba Cloud. Không nên giả định tạo trail hôm nay sẽ tự động nạp toàn bộ 90 ngày quá khứ vào SLS/OSS.

### Khả năng duy trì audit

Để lịch sử hữu ích sau nhiều tháng hoặc nhiều năm, phải quản lý đồng thời:

- **Thu thập:** loại sự kiện, account, region và trạng thái trail.
- **Vận chuyển:** tình trạng chuyển log, quyền ghi vào đích, quota và lỗi giao nhận.
- **Lưu trữ:** thời gian giữ log thực tế trong SLS/OSS, bảo vệ khỏi xóa/sửa trái phép và chính sách vòng đời.
- **Tra cứu:** chỉ mục trường, quyền đọc, thời gian hệ thống và cách khôi phục log khi cần.
- **Chi phí:** dung lượng theo ngày, số lượng sự kiện, data events và mức sử dụng phân tích.

## 6. Nhiều account: đặt kiểm toán ở phạm vi tổ chức

Khi hệ thống có account cho development, staging, production hoặc từng đơn vị kinh doanh, lưu log riêng trong từng account dễ gây khó khăn cho giám sát tập trung. **Resource Directory** cung cấp cấu trúc quản trị nhiều account; **multi-account trail** có thể thu thập management events từ các member trong directory và gửi tới nơi lưu tập trung.

Theo tài liệu Alibaba Cloud, quản lý một **multi-account trail** có thể do **management account** hoặc một **delegated administrator account** được chỉ định thực hiện. Cách tổ chức khuyến nghị cho đội ngũ nhiều người là trao nhiệm vụ audit cho account chuyên trách, tách khỏi account vận hành workload.

~~~mermaid
flowchart TB
    A["Resource Directory"] --> B["Account development"]
    A --> C["Account staging"]
    A --> D["Account production"]
    B --> E["Multi-account trail"]
    C --> E
    D --> E
    E --> F["Audit account / delegated admin"]
    F --> G["SLS hoặc OSS tập trung"]
    G --> H["Đội kiểm toán / SOC"]
~~~

Khi thiết kế, cần xác định:

1. Account và member nào thuộc phạm vi Resource Directory.
2. Ai có quyền tạo, sửa, vô hiệu hóa hoặc xóa trail.
3. Nơi lưu log tập trung có độc lập với người quản trị workload hay không.
4. Nhóm nào được quyền đọc raw log, xuất dữ liệu hoặc thay retention.
5. Có cảnh báo khi trail bị tắt, bị sửa đích hoặc ngừng chuyển sự kiện không.

**Lưu ý giới hạn:** multi-account trail chủ yếu phục vụ thu thập tập trung management events; truy vấn bản ghi từ multi-account trail thường thực hiện qua **SLS/OSS** hoặc tính năng **advanced query** phù hợp, tùy cấu hình và quyền. Không nên giả định trang Event Query đơn giản của một member account nhìn thấy toàn bộ sự kiện của cả tổ chức.

## 7. Quy trình điều tra thao tác quản trị

Một quy trình điều tra hiệu quả có thể diễn ra theo sáu bước. Ví dụ giả định: vào 10:15 một dịch vụ backend trên ECS mất kết nối do security group bị thay đổi.

### Bước 1 — Xác định phạm vi và mốc thời gian

Ghi nhận ticket, thời điểm phát hiện (kèm múi giờ), account, region, resource ID, tác động và người quan sát đầu tiên. Thời gian hiển thị ở Console hoặc log ứng dụng có thể là UTC+7; sự kiện ActionTrail dùng UTC, vì vậy phải **quy đổi trước khi ghép dòng thời gian**.

Ví dụ:

| Nguồn | Mốc thời gian | Ý nghĩa |
|---|---|---|
| Cảnh báo giám sát | 10:15 UTC+7 | Backend tăng lỗi kết nối |
| ActionTrail | 03:10 UTC | Thao tác thay đổi security group, tương đương 10:10 UTC+7 |
| Ticket triển khai | 10:05 UTC+7 | Có phiên deploy dự kiến |
| Tài nguyên ECS | 10:20 UTC+7 | Kiểm tra trạng thái security group thực tế |

### Bước 2 — Tìm sự kiện liên quan

Tra ActionTrail theo region, thời điểm, resource ID và các thao tác `Write`. Không dừng ở một kết quả đầu tiên: một thay đổi có thể đi cùng chuỗi API gồm tạo cấu hình, sửa, rollback và kiểm tra.

### Bước 3 — Xác định danh tính

Đọc `userIdentity.type`, `accountId`, `userName`, `principalId`, thông tin role/session và `sourceIpAddress`. Khi dùng **assumed role**, có thể thấy tên role và tên phiên nhưng cần tiếp tục điều tra cách role được sử dụng. Khi yêu cầu xuất phát từ hệ thống tự động, đối chiếu lịch chạy pipeline, tài khoản máy và lịch cấp STS.

**Không đồng nhất RAM user với một nhân viên cụ thể.** Nếu AccessKey bị dùng chung hoặc bị lộ, bản ghi audit thường chỉ thể hiện danh tính kỹ thuật đã ký yêu cầu.

### Bước 4 — Kiểm tra hành động và kết quả

Xem `eventName`, `requestParameters`, `responseElements`, mã lỗi và `requestId`. Một yêu cầu có log không đảm bảo đã thành công; một thay đổi cũng có thể được tự động đảo ngược sau đó. Đối chiếu với cấu hình tài nguyên hiện tại và các sự kiện kế tiếp.

### Bước 5 — Kết hợp nguồn bằng chứng

Liên kết với các hệ thống có liên quan:

- **Cloud Config** hoặc lịch sử cấu hình để hiểu trạng thái tài nguyên trước/sau thay đổi (nếu tổ chức đã bật).
- **CloudMonitor** để so sánh tác động theo chỉ số và cảnh báo.
- **Log ứng dụng, log truy cập và log CI/CD** để xác định chuỗi thời gian ở lớp workload.
- **Nhật ký xác thực, quản trị RAM, ticket và quy trình change management** để xác minh người hoặc automation có thẩm quyền.

### Bước 6 — Lưu bằng chứng và khắc phục

Đưa vào biên bản: thời gian chuẩn hóa, ID tài nguyên, account/region, `eventId`, `requestId`, tên API, danh tính, tham số liên quan, kết quả và nguồn log. Với sự cố bảo mật, giữ bản sao bằng chứng theo quy trình và phân quyền, thực hiện thay đổi khắc phục theo phê duyệt; tránh xóa ngay dữ liệu có thể cần để điều tra.

## 8. Truy vấn trong SLS cho điều tra thường xuyên

Khi trail đã chuyển event vào **SLS Logstore**, người học có thể truy vấn theo nhiều trường và dựng dashboard. Tên trường thường dùng có tiền tố `event.` trong các bản ghi được lập chỉ mục, chẳng hạn `event.eventName`, `event.sourceIpAddress`, `event.userIdentity.userName`. Cú pháp cụ thể phụ thuộc vào cấu hình SLS, chỉ mục trường và phiên bản tính năng.

Ví dụ minh họa truy vấn tìm các management event đến từ một IP tài liệu `192.0.2.10`:

~~~sql
* AND "event.eventCategory": Management
  AND "event.sourceIpAddress": "192.0.2.10"
| SELECT from_unixtime(__time__) AS eventTime,
         "event.eventName" AS eventName,
         "event.serviceName" AS serviceName,
         "event.sourceIpAddress" AS sourceIp,
         "event.userIdentity.userName" AS userName
~~~

Đây là mẫu dựa trên cấu trúc sự kiện đã được chuyển vào SLS; cần chọn đúng **time range** trong Console và đảm bảo các trường cần truy vấn có chỉ mục. IP `192.0.2.10` chỉ là địa chỉ ví dụ, phải thay bằng giá trị đã được phép điều tra. Tùy cách log được gửi và ánh xạ trường, truy vấn có thể cần hiệu chỉnh.

Khi tạo dashboard hoặc alert, các chỉ số có ích gồm:

| Chỉ số / truy vấn | Ý nghĩa | Gợi ý phản ứng |
|---|---|---|
| Số lượng API `Write` theo account, người dùng và giờ | Phát hiện đột biến thay đổi cấu hình | So sánh với maintenance window |
| Nhiều API lỗi quyền từ cùng nguồn | Phát hiện sai cấu hình hoặc hành vi dò quyền | Kiểm tra danh tính và IP |
| Thay đổi RAM policy, tạo AccessKey hoặc role | Nhận biết thay đổi bề mặt phân quyền | Rà soát phê duyệt và quyền mới |
| Sửa hoặc vô hiệu hóa trail | Nhận diện rủi ro mất dấu vết | Cảnh báo đội audit và kiểm tra giao nhận |
| Thao tác nhạy cảm ngoài giờ | Hỗ trợ rà soát bất thường | Đối chiếu lịch trực và ticket |
| Sự kiện `ConsoleSignin` bất thường | Tìm hoạt động đăng nhập đáng chú ý | Kiểm tra MFA, nguồn đăng nhập và phiên |

**Không dùng một điều kiện đơn lẻ như IP khác thường để kết luận xâm nhập.** VPN, NAT, hệ thống tự động và hạ tầng cloud trung gian có thể làm IP nguồn khác kỳ vọng. Cảnh báo cần đi kèm ngữ cảnh, ngưỡng và bước xác minh.

## 9. Phân quyền và bảo vệ dấu vết kiểm toán

Một thiết kế an toàn phải coi nhật ký audit là tài sản quan trọng của tổ chức. Nếu người có quyền vận hành ứng dụng đồng thời có quyền xóa trail, xóa bucket log hoặc rút ngắn retention, họ có thể vô tình hoặc cố ý khiến cuộc điều tra thiếu bằng chứng.

**Các nguyên tắc nên áp dụng:**

- **Least privilege:** phân quyền riêng giữa người xem sự kiện, người quản trị cấu hình trail và người quản trị nơi lưu trữ log.
- **Separation of duties:** tài khoản vận hành workload không đương nhiên có quyền sửa hệ thống audit trung tâm.
- **MFA và danh tính tạm thời:** bảo vệ account quản trị; ưu tiên RAM role/STS cho workload và automation.
- **Bảo vệ dữ liệu lưu trữ:** giới hạn quyền xóa/sửa, thiết lập cơ chế retention, versioning hoặc khả năng bảo vệ log theo sản phẩm và yêu cầu tổ chức.
- **Kiểm tra trail liên tục:** giám sát trạng thái bật/tắt, thay đổi cấu hình, quyền giao nhận và độ trễ log.
- **Quản lý dữ liệu nhạy cảm:** hạn chế chia sẻ raw logs; quản lý ai được xem thông tin request, source IP, ARN hoặc tài khoản.
- **Kiểm soát thời gian:** đồng bộ thời gian hệ thống ứng dụng và ghi rõ múi giờ trong mọi báo cáo.

ActionTrail ghi nhận thao tác quản trị và hỗ trợ điều tra, nhưng không thể tự chứng minh rằng tất cả hành động đã được phê duyệt hoặc mọi sự kiện đều đầy đủ nếu cấu hình thu thập/retention đã sai. Do đó cần kiểm thử khả năng truy vết thường xuyên.

## 10. Vận hành và kiểm soát chi phí

Lưu log càng chi tiết và lâu dài càng hữu ích cho kiểm toán, nhưng cũng tăng dữ liệu và chi phí. Chọn chính sách thu thập dựa trên độ nhạy của hệ thống, yêu cầu tuân thủ và ngân sách.

| Quyết định vận hành | Lợi ích | Chi phí / rủi ro cần cân nhắc |
|---|---|---|
| Giữ management events dài hạn qua trail | Điều tra thay đổi sau hơn 90 ngày | Lưu trữ, truy vấn và quyền truy cập đích |
| Thu data events OSS khi cần | Điều tra truy cập đối tượng dữ liệu | Khối lượng sự kiện lớn, chi phí ingest/storage |
| SLS cho audit truy vấn thường xuyên | Tìm nhanh, thống kê, cảnh báo | Chỉ mục, dung lượng giữ log, tần suất truy vấn |
| OSS cho archive dài hạn | Lưu dữ liệu qua nhiều kỳ audit | Chi phí lưu, truy xuất, chuyển lớp lưu trữ |
| Multi-account trail | Giám sát tập trung | Quản lý quyền, phạm vi member và dung lượng toàn tổ chức |
| Cảnh báo theo hành động nhạy cảm | Rút ngắn thời gian phát hiện | Nhiều cảnh báo sai nếu thiếu ngữ cảnh và ngưỡng |

**Cách lập ngân sách:** đo lượng sự kiện theo ngày của môi trường lab, ước lượng quy mô production theo số account và service, xác định thời gian giữ theo chính sách, sau đó đối chiếu bảng giá SLS/OSS và hoạt động truy vấn thực tế. Những thay đổi như bật data events trên bucket có lượng truy cập cao cần được kiểm tra chi phí trước.

Bên cạnh đó, cần lập bài kiểm tra định kỳ: phát sinh một thao tác đọc đơn giản, xác nhận có bản ghi, kiểm tra thời gian xuất hiện ở Console/SLS, xác thực đích nhận và thử tìm lại sự kiện theo một mã đã lưu. Việc này phát hiện sớm cấu hình trail sai hoặc log ngừng chuyển.

## 11. Thực hành: truy vết một thao tác chỉ đọc

**Bối cảnh lab:** bạn là thành viên đội nền tảng của một hệ thống thương mại điện tử trên Alibaba Cloud. Đội cần chứng minh có thể truy vết các lệnh vận hành ECS trước khi cho phép tự động hóa thay đổi network và triển khai.

**Điều kiện:** có tài khoản lab, quyền truy vấn ECS và quyền xem ActionTrail. Bài tập không yêu cầu tạo ECS, mở security group hoặc bật dịch vụ tính phí. Nếu account không có ECS nào, vẫn có thể thử một thao tác đọc phù hợp.

### Phần A — Phát sinh một yêu cầu có kiểm soát

Ở Cloud Shell hoặc CLI được cấu hình cho tài khoản lab, gọi:

~~~bash
aliyun ecs DescribeInstances --RegionId ap-southeast-1 --PageSize 10
~~~

Ghi lại thời điểm gọi, múi giờ, danh tính sử dụng, region và `RequestId` trong phản hồi nếu thành công. Không đưa credentials hoặc AccessKey Secret vào báo cáo.

### Phần B — Tìm sự kiện trong ActionTrail

1. Mở ActionTrail Console, chọn region Singapore.
2. Đặt khoảng thời gian bao gồm lúc gọi API; chờ đủ thời gian để sự kiện xuất hiện theo đặc tính của Event Query.
3. Lọc dịch vụ ECS hoặc tên API `DescribeInstances`.
4. Mở JSON của sự kiện phù hợp, đối chiếu `eventTime`, `userIdentity`, `sourceIpAddress`, `requestId` và `eventRW`.
5. Nếu không thấy, kiểm tra lại account, region, khoảng thời gian, quyền xem event, và độ trễ ghi nhận trước khi đưa ra kết luận.

Một `DescribeInstances` có thể được ghi là management event dạng `Read`; điều kiện lọc chỉ sự kiện `Write` sẽ làm bỏ sót bài thực hành này.

### Phần C — Lập biên bản

| Trường cần ghi | Giá trị thực tế của lab |
|---|---|
| Account/role đã xác minh | … |
| Thời gian phát sinh (UTC) | … |
| Region | `ap-southeast-1` |
| API | `DescribeInstances` |
| Event ID | … |
| Request ID | … |
| Event RW | … |
| Identity type / username | … |
| Source IP / UserAgent (nếu có) | … |
| Trạng thái đối chiếu | Khớp / chưa khớp / cần bổ sung |

**Tiêu chí đạt:** giải thích được bằng chứng giúp ghép sự kiện với lời gọi, lý do sự kiện có thể chưa xuất hiện ngay và việc cần làm để giữ audit quá 90 ngày.

### Bài tập tình huống mở rộng

Giả sử lúc 15:00 UTC+7 có thay đổi bất ngờ trên VPC trong production, nhưng đội chỉ phát hiện vào ngày hôm sau. Hãy mô tả cách:

1. Xác định đúng account, region, ID tài nguyên và chuyển giờ UTC+7 sang UTC.
2. Lọc management events dạng `Write` và mở bản ghi tương ứng.
3. Kiểm tra `userIdentity`, `eventName`, `requestParameters`, `requestId` cùng dấu vết role/session.
4. So sánh với Cloud Config, lịch triển khai và ticket change request.
5. Báo cáo kết luận có căn cứ, phân biệt **yêu cầu đã được gửi**, **kết quả API trả về** và **trạng thái tài nguyên hiện tại**.

## 12. Các lỗi hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Có ActionTrail nên mọi thao tác với dữ liệu OSS đều được ghi.” | Mặc định chỉ có management events; cần trail và cấu hình data events nếu muốn thu thập hoạt động dữ liệu được hỗ trợ. |
| “Không tìm thấy log ngay sau khi gọi API nghĩa là không có thao tác.” | Event Query có độ trễ; kiểm tra lại thời gian, region, account, loại sự kiện và quyền. |
| “90 ngày mặc định nghĩa là đã đủ cho mọi chính sách tuân thủ.” | Thời gian lưu theo yêu cầu tổ chức có thể dài hơn; cần cấu hình trail và retention tại đích. |
| “Tạo trail bây giờ sẽ tự có lịch sử mấy năm trước.” | Trail thu thập sự kiện mới; việc bù lịch sử có giới hạn và điều kiện riêng. |
| “Log ghi tên RAM user thì chắc chắn người đó trực tiếp thao tác.” | RAM credentials có thể được dùng bởi chương trình hoặc bị lộ; cần ghép các nguồn chứng cứ. |
| “Thao tác được ghi thì chắc chắn đã thành công.” | Phải xem mã lỗi, kết quả trả về và trạng thái thực tế. |
| “SLS và OSS chỉ khác tên sản phẩm.” | SLS tối ưu tra cứu/phân tích; OSS phù hợp lưu trữ tệp/archival, với cấu hình và chi phí khác nhau. |
| “Audit log có thể thay thế log lỗi ứng dụng.” | ActionTrail theo dõi hoạt động cloud; log ứng dụng và metric quan sát một lớp khác. |

## 13. Tổng kết kiến thức và nguồn tra cứu

ActionTrail là lớp bằng chứng quan trọng trong kiến trúc quản trị Alibaba Cloud. Với **Tài khoản và quản trị tài nguyên**, người học cần luôn nắm bốn trục điều tra: **danh tính — hành động — thời gian — phạm vi**. Kết hợp thêm `requestId`, kết quả API và trạng thái hệ thống sẽ giúp chuyển từ nghi ngờ sang kết luận có thể kiểm chứng.

Kiến thức này được dùng trực tiếp khi làm việc với **RAM và Resource Directory**, kiểm soát thay đổi **VPC/ECS/OSS/cơ sở dữ liệu**, kiểm toán thao tác triển khai **container/serverless**, và tổ chức hệ thống **giám sát/cảnh báo** phù hợp ngân sách. Trong hệ thống production, hãy cấu hình cơ chế lưu audit và quyền truy cập trước khi cần điều tra sự cố.

**Tài liệu chính thức nên kiểm tra khi triển khai:**

- [ActionTrail – Tổng quan sản phẩm](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): loại sự kiện và hành vi thu thập mặc định.
- [Management event structure](https://www.alibabacloud.com/help/en/actiontrail/user-guide/management-event-structure): định nghĩa các trường `eventId`, `userIdentity`, `eventRW`, `requestId` và thời gian.
- [Query events in the ActionTrail console](https://www.alibabacloud.com/help/en/actiontrail/user-guide/query-events-in-the-actiontrail-console): các bộ lọc, region và giới hạn truy vấn.
- [Create a single-account trail](https://www.alibabacloud.com/help/en/actiontrail/user-guide/create-a-single-account-trail): tạo trail chuyển sự kiện.
- [Overview of multi-account trails](https://www.alibabacloud.com/help/en/actiontrail/user-guide/overview-2): thu thập tập trung từ Resource Directory.
- [Advanced event query](https://www.alibabacloud.com/help/en/actiontrail/use-advanced-event-query-feature-to-query-events): tra cứu theo điều kiện mở rộng và dữ liệu dài hạn.
- [Analyze events with SLS](https://www.alibabacloud.com/help/en/actiontrail/use-cases/use-log-service-to-analyze-events): ví dụ điều tra và phân tích log.

Tài liệu sản phẩm và giao diện Alibaba Cloud có thể tiếp tục được cập nhật. Khi triển khai thực tế, cần kiểm tra hỗ trợ event theo dịch vụ, quyền RAM cần thiết, đặc tính region, khả năng truy vấn, giới hạn và bảng giá tại thời điểm triển khai.
