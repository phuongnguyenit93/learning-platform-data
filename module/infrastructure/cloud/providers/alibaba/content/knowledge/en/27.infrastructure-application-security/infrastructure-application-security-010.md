# Phát hiện hành vi bất thường từ log và audit trail

> **Chương:** Bảo vệ hạ tầng và ứng dụng  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` – xây dựng, triển khai và vận hành ứng dụng trên Alibaba Cloud với ECS, VPC, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện, chú trọng bảo mật, khả năng mở rộng, giám sát và chi phí.  
> **Phạm vi:** Dùng Alibaba Cloud ActionTrail, Simple Log Service (SLS), Security Center và log ứng dụng/hạ tầng để phát hiện dấu hiệu truy cập bất thường, thay đổi quyền, cấu hình mạng và truy xuất dữ liệu trái kỳ vọng. Những tên tài khoản, IP, quy tắc, ngưỡng và thời gian trong ví dụ đều là dữ liệu giả lập.

Một ứng dụng có thể không trả lỗi HTTP nào nhưng hạ tầng đã bị thay đổi trái phép: một RAM user tạo AccessKey mới, một Security Group mở cổng quản trị ra Internet, một principal đọc hàng nghìn đối tượng OSS lúc đêm khuya. Các hoạt động này thường để lại **audit trail** và log chuyên biệt. Giá trị của hệ thống quan sát bảo mật nằm ở khả năng ghép những dấu vết đó thành thông tin đủ để trả lời **ai, làm gì, với tài nguyên nào, từ đâu và có hợp lệ trong hoàn cảnh đó hay không**.

Phát hiện bất thường không đồng nghĩa kết luận bị tấn công. Một hành động từ IP mới có thể do VPN thay đổi, một lượng download lớn có thể là job backup đã phê duyệt. Người vận hành cần biết khi nào tạo cảnh báo, bằng chứng cần kiểm tra và cách chặn rủi ro mà không vô tình gây gián đoạn.

## 1. Mục tiêu học tập và bối cảnh

Sau bài này, người học có thể:

1. Phân biệt audit trail của thao tác cloud control plane với log data plane, hệ điều hành, mạng, database và ứng dụng.
2. Cấu hình luồng thu thập ActionTrail đến SLS/OSS và đặt retention, phân quyền, điều kiện kiểm tra tính đầy đủ.
3. Chuẩn hóa các trường `actor`, `action`, `resource`, `source_ip`, `result`, `event_time` và `region` để viết quy tắc phát hiện.
4. Thiết kế rule dựa trên ngưỡng, baseline, chuỗi sự kiện và bối cảnh thay đổi đã được phê duyệt.
5. Sử dụng Security Center, SLS Alerting và tín hiệu từ WAF/ALB/ECS/ACK/RDS/OSS để điều tra chéo nhiều nguồn.
6. Viết runbook bảo toàn bằng chứng, phản ứng khi nghi ngờ lộ credential và đánh giá độ hiệu quả của detection.
7. Diễn tập bằng dữ liệu giả, kiểm tra false positive, false negative, detection latency và chi phí.

**Tình huống:** Một hệ thống bán hàng dùng ACK/ECS chạy backend Java, ALB để nhận request, RDS lưu đơn hàng, OSS lưu hóa đơn và RAM để phân quyền. Lúc 02:10, có đăng nhập console từ một nguồn IP mới; lúc 02:12 cùng tài khoản tạo AccessKey; lúc 02:16 có thay đổi Security Group; đến 02:18 số lần đọc OSS tăng mạnh. Hệ thống cần phát hiện chuỗi đáng ngờ, liên kết actor và tài nguyên, kiểm tra change ticket, rồi báo đúng đội an ninh.

## 2. Bản đồ nguồn log và phạm vi quan sát

| Nguồn | Có thể cho biết | Trường hợp sử dụng | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **ActionTrail – management events** | Thao tác console, API, SDK đối với tài nguyên và quyền Alibaba Cloud | Tạo AccessKey, sửa RAM policy, đổi Security Group, tắt trail, đăng nhập console | Không tự ghi các phiên SSH, mọi câu SQL hay mọi HTTP request |
| **ActionTrail – data events** | Thao tác trên dữ liệu của dịch vụ/tài nguyên được hỗ trợ, ví dụ đọc object OSS | Đọc lượng lớn dữ liệu nhạy cảm | Không thu mặc định; phải bật trail data events đúng phạm vi |
| **SLS** | Thu thập, lưu, index, truy vấn, thống kê và cảnh báo trên log đã đưa vào | Tìm event, phân tích chuỗi, tạo alert | Không tự nhận mọi nguồn nếu chưa cấu hình ingestion/delivery |
| **Security Center** | Host log và security alerts tùy gói: login, process, malware, baseline | Đăng nhập ECS bất thường, malware, suspicious process | Khả năng log analysis/threat detection khác theo edition/region |
| **WAF/ALB access log** | HTTP request metadata, WAF rule hit, status, URL/tần suất | Quét endpoint, brute force, tăng lượng request đáng ngờ | Không cho biết ai thay RAM policy |
| **VPC Flow Logs** | Metadata luồng kết nối từ interface/network scope đã bật | Kết nối đến đích chưa biết, quét cổng, lưu lượng egress lạ | Không có payload; cần bật collector và phạm vi |
| **ECS/ACK/OS log** | Authentication, process, container log, Kubernetes API audit nếu được bật | SSH/sudo lạ, pod nghi vấn, quyền service account | ActionTrail không tương đương kube-apiserver audit |
| **RDS audit / SQL log** | Hoạt động database tùy engine/tính năng | Truy vấn bất thường, đăng nhập DB trái phép | Cần đúng phiên bản dịch vụ, phạm vi và quyền |
| **OSS access logging** | Metadata truy cập object/bucket theo cơ chế OSS | Nhiều download, IP nguồn bất thường | Không nhầm với ActionTrail data events |
| **Cloud Config** | Trạng thái và lịch sử cấu hình/đánh giá compliance | Bucket public, cấu hình mạng lệch baseline | Có ích để kiểm tra hậu quả nhưng không đủ xác định actor |

Phân biệt hai góc nhìn: **ActionTrail cho biết hành động quản trị đã được gọi**; trạng thái resource hiện tại cho biết **hậu quả còn tồn tại hay không**. Với lệnh API thất bại, phải kiểm tra `errorCode` trước khi khẳng định tài nguyên đã thay đổi.

### Luồng phát hiện tổng thể

~~~mermaid
flowchart LR
    A["ActionTrail management/data events"] --> L["SLS indexed Logstores"]
    A --> H["OSS archive / audit retention"]
    B["WAF / ALB / VPC / RDS / host logs"] --> L
    C["Security Center alerts"] --> N["Enrichment + correlation"]
    L --> N
    N --> D["Detection rule / anomaly scoring"]
    D --> E["Alert routing + on-call"]
    E --> F["Triage và điều tra"]
    F --> G["Containment / recovery"]
    F --> T["Tuning rule, baseline, playbook"]
    T --> D
~~~

Đây là sơ đồ kiến trúc khái niệm. Việc ghi WAF, VPC, DB hay Security Center vào một Logstore đòi hỏi bật nguồn và cấu hình riêng; không giả định các log tự được thu về cùng nơi.

## 3. ActionTrail: audit control plane, data plane và retention

### 3.1. Management events mặc định và data events tùy chọn

Alibaba Cloud **ActionTrail** theo dõi các hoạt động của tài khoản thông qua Management Console, OpenAPI và công cụ phát triển. Tài liệu chính thức phân biệt:

- **Management events:** thao tác tạo/sửa/xóa tài nguyên và các hoạt động quản trị như `ConsoleSignin`. Theo mặc định có thể truy vấn lịch sử management events trong **90 ngày gần nhất**.
- **Data events:** thao tác đọc/ghi trên dữ liệu của sản phẩm được hỗ trợ, chẳng hạn yêu cầu OSS object. **Không được thu thập/lưu mặc định**; phải tạo trail và kích hoạt theo đúng tài nguyên, loại event và đích.
- **Long-term storage:** tạo **trail** để chuyển event đến SLS hoặc OSS; nếu cần lịch sử trước khi tạo trail, kiểm tra cơ chế backfill và quyền hỗ trợ tương ứng.

Không có ActionTrail data events trong bộ dữ liệu phân tích không có nghĩa không ai truy cập object. Nếu muốn phát hiện exfiltration từ OSS, phải xác minh có nguồn dữ liệu truy cập phù hợp, phạm vi đúng bucket và thời gian còn trong retention.

**Độ trễ delivery:** ActionTrail ghi nhận và chuyển sự kiện theo pipeline bất đồng bộ; sự kiện có thể đến SLS/OSS sau một khoảng trễ, không phải streaming đồng bộ từng giây. Cần đo độ trễ end-to-end từ `eventTime` đến rule firing. Với phản ứng cần gần như tức thời, bổ sung tín hiệu chặn trực tiếp từ WAF, IAM/control tương ứng thay vì dựa độc nhất vào lịch chạy SLS alert.

### 3.2. Cấu hình một trail dùng cho điều tra

1. Xác định account, region, nguồn cần giám sát và vùng lưu trữ phù hợp với quy định dữ liệu.
2. Mở **ActionTrail → Trails**, tạo single-account hoặc multi-account trail tùy kiến trúc tổ chức; lưu lại tên, owner và danh sách nguồn.
3. Chọn **management events** cho các hành động quản trị quan trọng. Chỉ bật thêm **data events** cho dịch vụ và tài nguyên được hỗ trợ, bắt đầu từ nơi chứa dữ liệu nhạy cảm để đánh giá volume/cost.
4. Chọn đích **SLS** để truy vấn/alert và/hoặc **OSS** để lưu lịch sử theo yêu cầu. Kiểm tra trạng thái trail, quyền delivery và quy định lưu dữ liệu.
5. Thiết lập encryption, role truy cập, retention, giới hạn quyền xóa/sửa log. Đặt cảnh báo cho việc sửa, tắt hoặc xóa trail và lỗi delivery.
6. Tạo một thao tác test không ảnh hưởng (ví dụ kiểm tra truy vấn event quản trị đã phát sinh hợp lệ), tìm event tại nguồn ActionTrail và đích SLS để đối chiếu thời gian/định dạng.
7. Ghi rõ nguồn nào **chưa** bật, tránh đánh dấu use case là đã bao phủ khi thiếu data events hoặc event source.

**Lưu ý:** Khi dùng nhiều trail, tránh gửi cùng loại event từ cùng region đến cùng destination trùng lặp làm tăng phí. Đối với nhiều account, phải kiểm soát phạm vi query, cross-account permissions và mục tiêu lưu trữ.

### 3.3. Bảo vệ log trước thay đổi trái phép

Log dùng để điều tra cần được bảo vệ độc lập với quyền mà người bị nghi ngờ có thể đã kiểm soát. Thực hành gợi ý:

- Tách **quyền đọc audit**, **tạo/sửa detection rule**, **quản lý trail**, **xóa log**, **điều tra bảo mật** theo RAM roles.
- Đặt archive trong storage boundary được quản lý riêng khi có khả năng; dùng encryption và cơ chế bảo vệ bản ghi/retention được sản phẩm và region hỗ trợ.
- Ghi cả thời gian sự kiện và thời gian ingestion, đồng bộ UTC, lưu event IDs và truy vấn dùng lấy bằng chứng.
- Không xóa raw events sau khi chuẩn hóa; lưu raw reference và checksum của evidence export nếu chuyển tài liệu điều tra.
- Giám sát hành động có thể vô hiệu hóa chính nguồn audit; làm logging gap alert với nguồn kiểm chứng độc lập.
- Khi phải đổi retention hoặc quyền dữ liệu, lưu lịch sử review/approval; một thay đổi "bảo trì" vẫn cần truy nguyên.

## 4. Đọc cấu trúc ActionTrail và chuẩn hóa log

### 4.1. Các trường quan trọng

| Trường ActionTrail | Ý nghĩa khi điều tra | Bẫy thường gặp |
| --- | --- | --- |
| `eventId` | Định danh event để tra cứu/dedup | Đừng nhầm với ID của incident |
| `eventTime` | Thời điểm xảy ra theo UTC | Không phải thời gian log được ingest |
| `eventName` | Tên thao tác/API | Một mục tiêu có thể có nhiều biến thể operation |
| `eventType` / `eventRW` | Loại hoạt động và read/write khi có | Không tự thể hiện độ rủi ro |
| `serviceName` | Sản phẩm Alibaba Cloud liên quan | Giá trị không giống tên service nội bộ |
| `userIdentity.type` | RAM user, assumed role, root account, system... | Service gọi thay user có thể ghi identity khác |
| `userIdentity.userName` / `principalId` | Danh tính/role session | Không phải event nào cũng có userName |
| `sourceIpAddress` | Nguồn request hoặc `Internal`/định danh dịch vụ | Có thể không phải public IP của người thật |
| `acsRegion` / `isGlobal` | Region và trạng thái global nếu có | Một số event không thuộc đúng một region |
| `referencedResources` / `resourceName` | Tài nguyên tham chiếu | Có thể là object/mảng, không phải chuỗi đơn |
| `requestId` / `requestParameters` | API request và tham số | Có thể chứa thông tin nhạy cảm |
| `errorCode` / `errorMessage` | Lỗi khi request thất bại | Empty, null và missing cần xử lý riêng |
| `eventAttributes.SensitiveAction` | Cờ hành động nhạy cảm khi có | Không bao phủ mọi hành động rủi ro |

Đăng nhập console có tên `ConsoleSignin`. Thuộc tính MFA nằm trong những trường phụ như `additionalEventData.isMFAChecked` hoặc biến thể `mfaChecked`, tùy loại sign-in/event. Không hard-code logic "không có trường MFA = không có MFA"; cần kiểm tra mẫu sự kiện thực tế.

### 4.2. Bản ghi audit minh họa

~~~json
{
  "eventId": "c4e9e79a-26cd-4d57-9db4-f763c3f61ec8",
  "eventTime": "2026-11-29T02:12:17Z",
  "eventName": "CreateAccessKey",
  "eventType": "ApiCall",
  "eventRW": "Write",
  "serviceName": "Ram",
  "acsRegion": "cn-hangzhou",
  "sourceIpAddress": "203.0.113.24",
  "userIdentity": {
    "type": "ram-user",
    "userName": "deploy-automation",
    "principalId": "example-principal-id"
  },
  "requestId": "req-example-81ab",
  "errorCode": ""
}
~~~

Đây là **dữ liệu giả lập**. IP `203.0.113.24` thuộc dải dành cho tài liệu. Event này chỉ khẳng định hành động tạo key đã được gọi; để kết luận bất thường phải kiểm tra thành công/thất bại, principal đích, lịch change, role và việc key có được dùng sau đó hay không.

### 4.3. Schema chuẩn hóa dùng cho nhiều nguồn

~~~json
{
  "event_id": "c4e9e79a-26cd-4d57-9db4-f763c3f61ec8",
  "event_time": "2026-11-29T02:12:17Z",
  "ingest_time": "2026-11-29T02:12:44Z",
  "cloud": "alibaba",
  "account_alias": "commerce-production",
  "region": "cn-hangzhou",
  "source": "actiontrail-management",
  "actor_type": "ram-user",
  "actor_id": "example-principal-id",
  "actor_name": "deploy-automation",
  "action": "CreateAccessKey",
  "service": "Ram",
  "resource_id": "example-ram-resource",
  "source_ip": "203.0.113.24",
  "result": "success",
  "environment": "production",
  "risk_tags": ["credential_change", "unusual_source"],
  "change_id": null,
  "schema_version": 1,
  "raw_event_ref": "sls://audit-project/actiontrail-logstore?event_id=..."
}
~~~

Đây là **schema nội bộ minh họa**, không phải JSON được Alibaba Cloud tự sinh với các field trên. Pipeline phải xử lý event có cấu trúc lồng nhau, kết quả success/failure, actor không xác định và trùng event. Không thay thế raw audit bằng bản chuẩn hóa.

Một contract tốt bao gồm: field bắt buộc, field nullable, enum cho `result`, mapping `actor_id`, version schema, cách parse `requestParameters` và cách nối với resource ownership. Không đưa API key, secret hoặc dữ liệu người dùng trực tiếp vào chỉ số/notification.

## 5. Thiết kế use case phát hiện bất thường

### 5.1. Danh mục rule đề xuất

| Mã | Dấu hiệu cần quan tâm | Nguồn tối thiểu | Ngữ cảnh cần bổ sung | Mức ưu tiên gợi ý |
| --- | --- | --- | --- | --- |
| D01 | Root/privileged console sign-in từ nguồn hoặc thời điểm lạ | ActionTrail `ConsoleSignin` | MFA, lịch trực, VPN, thay đổi đã duyệt | Cao tại production |
| D02 | Brute force login hoặc thất bại nhiều lần rồi thành công | ActionTrail sign-in, host auth | Actor/source, rate, IP NAT, mức quyền | Trung bình → cao |
| D03 | Tạo key hoặc mở rộng RAM policy ngoài quy trình | ActionTrail RAM events | Người tạo, principal đích, quyền tăng, change ID | Cao |
| D04 | Security Group/ACL mở cổng quản trị rộng bất ngờ | ActionTrail + trạng thái VPC/ECS | CIDR/port, exposure, owner, thời gian | Cao |
| D05 | Trail/audit/log collection bị tắt hoặc chuyển đích | ActionTrail + kiểm tra collector | Actor, quyền, trạng thái delivery, change ID | Cao |
| D06 | Đọc OSS object tăng đột biến | ActionTrail data events/OSS access log | Bucket nhạy cảm, actor, bytes, IP, backup job | Cao nếu dữ liệu nhạy cảm |
| D07 | Đăng nhập ECS/`sudo` hoặc process lạ | Security Center/OS logs | User, host, binary hash, change | Trung bình → cao |
| D08 | Scan/khai thác web đi kèm request thành công bất thường | WAF/ALB/app logs | Route, response, session, host impact | Cao nếu có hậu quả |
| D09 | RDS data access từ principal/nguồn lạ | DB audit + network log | SQL user, volume, thời gian, sensitivity | Cao |
| D10 | Chuỗi login → sửa quyền → mở mạng → đọc dữ liệu | Nhiều nguồn ở trên | Cùng actor/session/resource chain | Cao hơn từng rule đơn |

Mỗi rule cần mô tả **tín hiệu**, **tiêu chí firing**, **owner**, **cách triage**, **nguồn evidence** và **false-positive thường gặp**. Không đánh giá mọi event bất thường là tấn công.

### 5.2. Rule tĩnh có giá trị bảo vệ cao

Những hành động có hậu quả trực tiếp thường nên tạo signal nhanh:

- Tài khoản root đăng nhập không nằm trong quy trình break-glass.
- RAM principal mới được cấp policy quá rộng hoặc một AccessKey mới xuất hiện ngoài change window.
- Tắt/sửa ActionTrail trail, đổi delivery destination, thay đổi quyền xóa log audit.
- Security Group mở `0.0.0.0/0` hoặc `::/0` vào SSH/RDP hay cổng quản trị nhạy cảm; kiểm tra rule có tác dụng thật không.
- OSS bucket nhạy cảm thay đổi ACL/policy làm tăng quyền đọc công khai.
- Credential của account automation dùng từ nguồn chưa phê duyệt kèm thao tác tạo resource ngoài phạm vi.

Chỉ dựa vào `eventName` là chưa đủ. Một thao tác `AuthorizeSecurityGroup` thành công có thể là thay đổi hợp lệ cho health check; cần đọc CIDR, port, target group và trạng thái cuối. Một lệnh bị từ chối vẫn đáng theo dõi như hành vi thử quyền nhưng **chưa chứng minh** resource đã thay đổi.

### 5.3. Baseline theo actor và môi trường

Một script batch có thể đọc 10.000 object/ngày và đó là bình thường; cùng số lượng ấy ở tài khoản chỉ đăng nhập vài lần/tháng lại đáng ngờ. Xây baseline bằng các cửa sổ tương đương, có phân nhóm:

- Actor/role, account, region, ngày trong tuần và giờ hoạt động.
- Số API calls theo operation, số lần lỗi quyền và nguồn IP.
- Số object/byte đọc từ bucket, số tài nguyên bị sửa và tần suất đổi policy.
- Lượng network egress, API endpoint nhạy cảm và tỷ lệ hành động bị chặn.

Một cách tính độ lệch bền vững với outlier:

\[
z_{\mathrm{robust}}(x) =
\frac{x-\operatorname{median}(X)}
     {1.4826 \cdot \operatorname{MAD}(X)+\epsilon}
\]

Trong đó `X` là giá trị lịch sử của những cửa sổ tương đồng. Giá trị cao tạo **ứng viên bất thường**; threshold phải hiệu chỉnh theo volume, mùa vụ, rủi ro và tập dữ liệu thật. Với actor mới chưa có baseline, dùng rule tĩnh/allowlist có thời hạn và xét duyệt thủ công. Khi baseline gần bằng 0, thêm điều kiện số lượng tối thiểu để tránh một request làm bắn nhiều cảnh báo.

### 5.4. Tương quan sự kiện thành chuỗi

~~~text
02:10  ConsoleSignin thành công từ IP chưa thấy trong 30 ngày
02:12  CreateAccessKey bởi principal vừa đăng nhập
02:14  RAM policy gắn quyền mới cho role production
02:16  Network rule được đổi để mở cổng quản trị
02:18  OSS data read events tăng mạnh trên bucket chứa hóa đơn
~~~

Không phải mọi step đều có cùng `userIdentity.userName` khi một role được assume qua STS. Để nối chuỗi, dùng `account`, `principal/session`, resource IDs, mốc thời gian và thông tin dependency; tránh kết luận theo IP đơn lẻ vì NAT có thể dùng chung.

Pseudocode detection policy:

~~~yaml
# Quy ước logic nội bộ; không phải schema import của SLS hay Security Center.
rule_id: suspicious-privilege-change-and-data-access
window: 15m
correlation_keys: [account_alias, actor_id]
required_signals:
  - privileged_signin_from_new_source
  - accesskey_or_policy_change
  - network_exposure_or_sensitive_data_read
severity: high
route_to: cloud-security-oncall
allow_exception:
  - approved_change_with_matching_scope_and_time
evidence_fields: [event_id, event_time, resource_id, raw_event_ref]
~~~

Khi có đủ ba thành phần trên, có thể nâng priority so với cảnh báo đơn lẻ. Nếu chỉ thấy một bước, vẫn giữ evidence và cảnh báo theo mức của từng hành động nguy hiểm.

## 6. Triển khai truy vấn và alert trong SLS

### 6.1. Chuẩn bị dữ liệu và index

Trước khi viết query, xác minh ActionTrail có gửi đến SLS đúng Logstore, đúng region, thời gian và event mẫu. Đối với event JSON lồng nhau, kiểm tra phương pháp ingest/index: field có thể là JSON string, đã được tách trường hoặc raw full-text. **Không giả định** `userIdentity.userName` là field có thể dùng trực tiếp trong SQL của mọi Logstore.

Một cách giảng dạy dễ kiểm tra là tạo Logstore học tập `normalized-security-events` với field phẳng: `event_time`, `actor_id`, `action`, `source_ip`, `result`, `resource_id`, `source`, `account_alias`. Đảm bảo đã bật index cho các field dùng trong query. Trong production phải giữ raw event reference và quyền truy cập nguyên bản.

### 6.2. Truy vấn: nhiều login failure trong 5 phút

Giả sử Logstore đã chứa **field chuẩn hóa** với tên nêu trên:

~~~sql
* | SELECT actor_id, source_ip,
           COUNT(*) AS failed_attempts
    WHERE action = 'ConsoleSignin'
      AND result = 'failed'
    GROUP BY actor_id, source_ip
    HAVING COUNT(*) >= 8
    ORDER BY failed_attempts DESC
    LIMIT 100
~~~

Lên lịch SLS Alert Monitoring Rule cho cửa sổ **5 phút** và tần suất thích hợp với ingestion delay; trigger khi query có ít nhất một dòng. Đây là SQL mẫu trên field phẳng, **không phải query có thể dán vào mọi raw ActionTrail Logstore**. Việc ánh xạ các error code thành `result='failed'` phải được xác nhận bằng log thực.

Ngưỡng 8 lần/5 phút chỉ là điểm khởi đầu để thực hành; nếu cùng source có nhiều account failed rồi một success, xem xét correlation để nâng severity. Không khóa actor tự động chỉ vì một IP mới.

### 6.3. Truy vấn: thay đổi quyền nhạy cảm

~~~sql
* | SELECT actor_id,
           COUNT(*) AS sensitive_changes,
           COUNT(DISTINCT source_ip) AS source_ip_count
    WHERE source = 'actiontrail-management'
      AND action IN (
        'CreateAccessKey',
        'AttachPolicyToUser',
        'AttachPolicyToRole',
        'CreatePolicyVersion'
      )
      AND result = 'success'
    GROUP BY actor_id
    HAVING COUNT(*) >= 2
    ORDER BY sensitive_changes DESC
    LIMIT 100
~~~

Cần đối chiếu eventName thực tế theo API/region/tính năng RAM và bổ sung inline policy, role assumption hoặc các operations tương đương. **Một thao tác có tác động nghiêm trọng** vẫn cần rule riêng dù chưa đủ hai sự kiện.

### 6.4. Truy vấn: đọc OSS bất thường

~~~sql
* | SELECT actor_id, resource_id AS bucket_or_resource,
           COUNT(*) AS read_calls
    WHERE source = 'actiontrail-data'
      AND action = 'GetObject'
      AND result = 'success'
    GROUP BY actor_id, resource_id
    HAVING COUNT(*) > 1000
    ORDER BY read_calls DESC
    LIMIT 100
~~~

Nếu chưa bật OSS data events cho tài nguyên đó, query không cho kết quả **không có nghĩa không có truy xuất**. Ngoài số lần đọc, kiểm tra byte tải, loại dữ liệu, nguồn IP, tác vụ backup/migration và đường đi Internet.

### 6.5. Từ query tới thông báo có người chịu trách nhiệm

Trong SLS:

1. Mở Project/Logstore, chạy query ở **Query and Analysis** với time range đúng và kiểm tra kết quả bằng event giả hợp lệ.
2. Tạo **Alert Monitoring Rule** dùng query, evaluation schedule và điều kiện (ví dụ có dòng trả về hoặc số đếm vượt ngưỡng).
3. Gắn label về account, environment, rule ID, severity, service/resource owner, runbook.
4. Cấu hình **Alert Policy** để grouping/dedup và silence theo phạm vi; **Action Policy** để định tuyến tới on-call và kênh phù hợp.
5. Kiểm thử event firing, notification, độ trễ, recovery và việc không nhân đôi thông báo cho cùng một incident.
6. Theo dõi chi phí query/ingestion và giới hạn quyền, vì chính notification có thể vô tình tiết lộ account IDs hoặc IP.

Những use case Security Center hỗ trợ phát hiện sẵn có nên dùng nguồn chính thống và đánh giá khả năng threat correlation của **Threat Analysis and Response** theo edition/region. Điều này bổ sung cho SLS custom rules; không nên gửi nhiều bộ cảnh báo trùng nhau không có correlation.

## 7. Đánh giá ngữ cảnh, độ tin cậy và giảm nhiễu

Một hành động trở nên đáng ưu tiên khi kết hợp nhiều yếu tố:

| Tín hiệu | Có thể hợp lệ khi | Đáng ngờ hơn nếu |
| --- | --- | --- |
| Đăng nhập từ IP mới | VPN, CI runner hoặc người trực đổi địa điểm | Tài khoản root, ngoài lịch, không MFA, tiếp tục tăng quyền |
| Thêm Security Group rule | Change đã duyệt, cổng hẹp, CIDR đúng | Mở internet vào cổng quản trị, không ticket |
| Đọc nhiều OSS objects | Batch export/backup có lịch, role chuyên trách | Dữ liệu nhạy cảm, actor mới, IP lạ, tăng tải ra ngoài |
| Nhiều denied API calls | Client bị lỗi config đang được sửa | Tập API nhạy cảm thay đổi liên tục như dò quyền |
| Mất ActionTrail delivery | Network/collector/permission xảy ra sự cố | Xảy ra sau thao tác giảm quyền logging hoặc xóa trail |

Một hệ thống có thể dùng risk scoring nội bộ để xếp hàng triage:

\[
R=w_I I_\mathrm{identity}+w_A I_\mathrm{action}
+w_T I_\mathrm{target}+w_C I_\mathrm{context}
+w_S I_\mathrm{sequence}
\]

Các giá trị `I` và trọng số phải được xây từ dữ liệu sự cố/đánh giá thật. **Score chỉ hỗ trợ ưu tiên điều tra**, không chứng minh động cơ hay danh tính kẻ tấn công.

Giảm nhiễu đúng cách: gom theo account + actor + rule + tài nguyên, giữ raw events; tạo allowlist có owner, change ID và thời hạn; phân biệt staging với production; không silence quy tắc xóa log hoặc mở quyền rộng chỉ vì một đợt deployment. Khi nguồn telemetry mất dữ liệu, cần rule riêng kiểm tra health của trail/collector/destination.

## 8. Điều tra và phản ứng khi có chuỗi bất thường

### 8.1. Timeline sự cố mẫu

| Thời gian UTC | Bằng chứng | Câu hỏi điều tra |
| --- | --- | --- |
| 02:10 | `ConsoleSignin` từ IP mới | Actor là ai? MFA/VPN hợp lệ? |
| 02:12 | `CreateAccessKey` | API thành công? Key thuộc principal nào? |
| 02:14 | RAM policy thay đổi | Quyền nào tăng? Có change ticket? |
| 02:16 | Security Group thay đổi | CIDR/port nào mở, có đang phơi lộ thật? |
| 02:18 | OSS reads tăng | Bucket nhạy cảm? Bao nhiêu object/bytes? |
| 02:19 | Correlation alert | Có host/WAF/DB alerts liên quan không? |

Các câu hỏi cần trả lời trước khi đóng incident: raw event có thật và thuộc account/region đúng không; có duplicate không; actor là RAM user, assumed role hay system; source IP có phải NAT/Internal không; thao tác đã thành công và làm thay đổi trạng thái resource chưa; có job/maintenance hợp lệ không; credential/session có dấu hiệu bị dùng ở bước tiếp theo không.

### 8.2. Phiếu điều tra giả lập

~~~yaml
# Mẫu nội bộ, không phải một Alibaba Cloud API payload.
incident_id: SEC-20261129-014
detected_at: "2026-11-29T02:19:00Z"
priority: P1
status: investigating
owner: cloud-security-oncall
subject: "Unexpected privilege change followed by OSS access"
account_alias: commerce-production
actors: ["example-principal-id"]
resources: ["invoice-bucket", "orders-prod-security-group"]
raw_event_ids:
  - event-signin-example
  - event-key-create-example
  - event-policy-example
  - event-object-read-example
change_ticket: null
evidence_refs:
  - "sls://audit-project/actiontrail-logstore"
  - "oss://audit-archive/security-case/SEC-20261129-014/"
~~~

Trong ticket, tách **fact** (đã thấy trong event), **hypothesis** (chưa chứng minh) và **response action** (người xử lý đã làm). Không sao chép requestParameters nhạy cảm vào ticket công khai.

### 8.3. Runbook phản ứng

1. **Xác nhận và bảo toàn:** Ghi incident ID, time range, nguồn, raw event IDs, query, log reference, các kết quả điều tra; giới hạn người truy cập bằng chứng. Giữ nguyên evidence trước khi remediation.
2. **Khoanh vùng:** Xác định account, principal/session, AccessKey/role, resource, VPC, region, host, bucket và dữ liệu liên quan. Ghép ActionTrail với Security Center, VPC/WAF, DB/OSS access logs.
3. **Đánh giá mức độ tin cậy và impact:** So sánh change ticket, lịch trực, CI/CD, MFA, owner; tìm hành vi tiếp nối, tài nguyên đã đổi và dữ liệu có thể bị tác động.
4. **Chặn rủi ro theo quy trình:** Nếu có đủ căn cứ và quyền, thu hồi/rotate credential, gỡ quyền bất thường, hạn chế Security Group hoặc cô lập workload nghi vấn. Trước khi khóa role production, chuẩn bị credential/dịch vụ thay thế để không gây outage ngoài chủ đích.
5. **Xác minh:** Truy cập nguy hiểm đã bị chặn, logs vẫn hoạt động, không còn persistence, ứng dụng quan trọng chạy bình thường, các kiểm soát/phê duyệt mới có hiệu lực.
6. **RCA và cải thiện:** Viết timeline, root cause đã xác minh, tác động, rule bị thiếu, alert đến ai và thời gian phát hiện; cập nhật playbook và kiểm thử lại.

Không tự động xóa host, event log, bucket hoặc tài khoản hàng loạt chỉ để giảm số alert: điều này có thể phá bằng chứng. Nếu dùng auto-remediation với Function Compute/EventBridge hoặc công cụ SOC, action phải có quyền tối thiểu, idempotency, rate limit và audit trail.

## 9. Vận hành Security Center, nhiều account và kiểm soát chi phí

**Security Center** có Log Analysis và Threat Analysis and Response, cho phép phân tích nhiều nguồn log/security alerts và dùng detection/correlation rules theo edition và vùng hỗ trợ. Khi sử dụng, kiểm tra nguồn nào thật sự có dữ liệu và chính sách sản phẩm. Một số luồng phân phối network logs trong Security Center Log Analysis/CTDR đã thay đổi kể từ tháng 3/2025; không xem đó là nguồn bảo đảm cho toàn bộ DNS/network session/Web logs.

Với nhiều account, cần xác định ranh giới sở hữu: ứng dụng được xem log dịch vụ, security được query và tạo detection, audit có quyền xem bằng chứng, platform duy trì pipeline; người có thể sửa ActionTrail không nên đồng thời có thể xóa mọi bản sao archive mà không được kiểm soát. Sử dụng RAM role ngắn hạn/STS và quản lý bảo mật theo quyền tối thiểu.

Chi phí đến từ volume ActionTrail data events, log mạng/web/DB, số field được index, lưu lâu dài, query cảnh báo và cảnh báo kênh ngoài. Ưu tiên:

- Lưu **control-plane actions nhạy cảm** đầy đủ và có khả năng điều tra dài hạn.
- Chọn data event scope cho bucket/tài nguyên nhạy cảm, đánh giá volume thực trước khi mở rộng.
- Giữ log truy vấn nóng tại SLS theo nhu cầu điều tra; có archive dài hạn phù hợp ở OSS cùng kiểm soát bảo mật.
- Không tắt một nguồn vì tiết kiệm khi nó là evidence duy nhất cho một use case quan trọng; phải ghi rõ **coverage gap**.
- Theo dõi lỗi delivery, ingest delay, quota và thiếu log như một loại sự cố monitoring riêng.

## 10. Đánh giá hiệu quả detection

| Chỉ số | Định nghĩa | Điều cần cảnh giác |
| --- | --- | --- |
| Coverage | Use case có nguồn dữ liệu + field + rule + người nhận hoạt động | Chỉ tồn tại rule không đủ, nhất là khi data events chưa bật |
| Detection latency | `alert_time - event_time` | Phụ thuộc trail delivery, log indexing và lịch evaluation |
| MTTD | Từ lúc hành vi nguy hiểm bắt đầu đến khi phát hiện có căn cứ | Cần mốc sự cố thực, không chỉ timestamp cuối |
| MTTA | Từ alert delivery đến lúc responder ACK | Cần lịch trực và kênh đáng tin |
| Precision | Số true positives / tổng alert đã đánh giá | Precision cao không đảm bảo recall cao |
| Recall | Số true positives / tổng tình huống phát hiện được trong tập kiểm thử | Khó đo nếu không có ground truth/purple team |
| False positives | Alert do hoạt động hợp lệ không cần phản ứng | Phân nhóm theo rule, account, region, giờ |
| Missing-log duration | Khoảng thiếu dữ liệu khi nguồn dự kiến vẫn hoạt động | Mất log có thể là kỹ thuật hoặc bị cố tình phá |
| Notifications/incident | Khối lượng thông báo mỗi sự cố thực | Group quá rộng cũng có thể che sự cố độc lập |
| Cost/use case | Chi phí thu thập, phân tích và vận hành cho mỗi use case | Cần đánh đổi với mức rủi ro được chấp nhận |

Để đo false negatives, xây bộ test có hành vi bất thường đã biết, tiến hành diễn tập định kỳ, so sánh nguồn độc lập và xem lại các sự cố chỉ được phát hiện qua người dùng hoặc kiểm toán.

## 11. Bài thực hành: truy tìm một chuỗi hoạt động nghi vấn

**Đề bài:** Trong tài khoản Alibaba Cloud thử nghiệm, dùng ActionTrail management events, SLS và dữ liệu giả để thiết kế quy trình phát hiện. Nếu bật data events, chỉ dùng bucket mẫu có dữ liệu giả và kiểm tra chi phí. Không tạo AccessKey quyền rộng, không mở cổng quản trị ra Internet, không thao tác trên dữ liệu người dùng production.

### Các bước

1. Tạo/kiểm tra trail ActionTrail management events đến SLS; xác minh một event quản trị an toàn đã xuất hiện. Ghi region, account, Logstore, retention.
2. Tạo Logstore thử nghiệm với schema chuẩn hóa và nạp tập 100–500 event bình thường cộng chuỗi 5–10 event giả lập D01–D10. Không ghi đè Logstore do ActionTrail quản lý.
3. Thực hiện query login failure và change quyền nhạy cảm; thêm một correlation rule giả lập theo account/actor/time window.
4. Cấu hình alert routing theo severity, owner, kênh, grouping/dedup; tạo canary alert để kiểm tra delivery.
5. Mô phỏng logging gap (không bằng cách tắt trail production) và kiểm tra cơ chế phát hiện.
6. Điều tra event timeline, xác định hypothesis, evidence và khuyến nghị phản ứng.
7. Đo false positives, detection latency, số notification, coverage và chi phí; ghi lại thay đổi rule sau khi tuning.

### Bộ test tối thiểu

| Kịch bản | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| T01 | Đăng nhập từ IP đã phê duyệt trong giờ thường lệ | Log tra cứu được, không page P1 |
| T02 | Chín lần login failure/5 phút | Alert thất bại lặp lại |
| T03 | Login nguồn mới → tạo key → policy update | Correlation alert ưu tiên cao |
| T04 | Network rule mở rộng bất thường | Alert gắn resource/CIDR/port |
| T05 | 2.000 object read events trên bucket nhạy cảm | Alert nếu data event source có coverage |
| T06 | Collector thiếu dữ liệu dù có test event nguồn | Logging gap alert |
| T07 | CI/CD hợp lệ thay IP có change ticket | Cảnh báo được giảm với scope + TTL minh bạch |
| T08 | Hai sự cố độc lập ở hai account | Không bị gộp thành một incident |
| T09 | Webhook notification thử nghiệm lỗi | Có telemetry delivery failure, kênh dự phòng |

**Tiêu chí nghiệm thu:** Có mapping raw/normalized fields và event IDs; query hoạt động đúng trên Logstore thử nghiệm; phát hiện chuỗi đáng ngờ và logging gap; không che event nguy hiểm; alert có owner/runbook; bằng chứng không chứa secret/PII; quy trình containment có xác minh hậu quả và giới hạn tác động; nguồn chưa bật được ghi rõ là coverage gap.

## 12. Những lỗi thiết kế cần tránh

1. **Đồng nhất ActionTrail với toàn bộ activity log:** Nó không ghi mọi truy vấn SQL, kết nối SSH hay HTTP request.
2. **Nghĩ data events được bật tự động:** Cần trail đúng scope cho loại hoạt động trên dữ liệu.
3. **Chỉ dùng retention 90 ngày mặc định:** Sự cố dài hạn có thể vượt khả năng truy vết.
4. **Phát hiện bằng eventName đơn độc:** Không biết actor, kết quả, params, thay đổi có tác động thật hay không.
5. **Xem source IP là danh tính:** IP có thể dùng chung NAT, là Internal hoặc một service identity.
6. **Để người bị nghi ngờ có thể xóa log:** Audit phải có bảo vệ quyền và cơ chế kiểm tra integrity.
7. **Dùng ngưỡng tuyệt đối cho mọi user:** Batch job gây nhiễu; hành động nguy hiểm đơn lẻ bị bỏ sót.
8. **Auto-lock mọi principal có nguồn IP mới:** Có thể gián đoạn dịch vụ hợp lệ, thiếu bằng chứng.
9. **Không theo dõi logging gap:** Không thấy alert không có nghĩa không có tấn công.
10. **Không đo false negatives:** Chỉ xem các alert đã xảy ra là đánh giá thiếu toàn diện.
11. **Tương quan qua IP duy nhất:** Dễ nhầm nhiều actor chung NAT hoặc bỏ sót role/session changes.
12. **Đồng nhất alert với kết luận điều tra:** Alert là tín hiệu, phải được xác minh theo runbook.

## 13. Tài liệu Alibaba Cloud tham khảo

Các chức năng có thể khác theo region, edition, console version và thời điểm áp dụng; xác minh trên môi trường sử dụng:

- [ActionTrail – Product overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): management/data events và delivery.
- [ActionTrail – Management event structure](https://www.alibabacloud.com/help/en/actiontrail/user-guide/management-event-structure): `eventName`, `userIdentity`, `errorCode`, `requestParameters` và các trường audit.
- [ActionTrail – Create a single-account trail](https://www.alibabacloud.com/help/en/actiontrail/user-guide/create-a-single-account-trail): loại event, destination, quyền, backfill.
- [ActionTrail – Single-account trail overview](https://www.alibabacloud.com/help/en/actiontrail/user-guide/single-account-trail-overview): delivery và lưu trữ.
- [ActionTrail – Query events quickly](https://www.alibabacloud.com/help/en/actiontrail/quick-query-events): truy vấn lịch sử management events.
- [ActionTrail – Security for auditing](https://www.alibabacloud.com/help/en/actiontrail/use-cases/guarantee-the-security-of-events-for-auditing): bảo vệ audit events khỏi thay đổi trái phép.
- [SLS – Create an alert rule](https://www.alibabacloud.com/help/en/sls/create-an-alert-monitoring-rule-for-logs): quy tắc alert theo log query.
- [SLS – Alerting](https://www.alibabacloud.com/help/en/sls/sls-alerting/): architecture, query, alert management và action policies.
- [Security Center – Manage log data](https://www.alibabacloud.com/help/en/security-center/user-guide/manage-log-data): host/security log analysis.
- [Security Center – Detection rules](https://www.alibabacloud.com/help/en/security-center/rule-management): predefined/custom rules và correlation.
- [Security Center – Notice on log analysis changes](https://www.alibabacloud.com/help/en/security-center/notification-log-analysis-and-threat-analysis-and-response-function-update): thay đổi hỗ trợ network logs từ 2025.
