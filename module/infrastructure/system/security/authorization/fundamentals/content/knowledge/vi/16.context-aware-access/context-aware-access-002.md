# Địa điểm truy cập — Đưa tín hiệu vị trí vào Context-aware access an toàn

> **Chương:** Context-aware access  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Xem địa điểm và môi trường mạng truy cập là **thuộc tính ngữ cảnh (context attributes)** khi đánh giá phân quyền, không nhầm tín hiệu vị trí với danh tính hoặc bằng chứng đủ để cấp quyền.

Một nhân viên có quyền đọc tài liệu nội bộ khi làm việc ở văn phòng. Khi nhân viên truy cập cùng tài liệu từ mạng công cộng trong chuyến công tác, hệ thống có nên xử lý giống hệt không? Nếu yêu cầu là xem lịch họp, có thể cho phép sau khi xác thực bình thường. Nếu là xuất toàn bộ dữ liệu lương, tổ chức có thể yêu cầu thiết bị đã quản lý, xác thực đa yếu tố gần thời điểm thao tác, phiên truy cập qua kênh mạng được kiểm soát hoặc phê duyệt bổ sung.

Điều này thuộc **context-aware authorization**: quyết định được đưa ra từ **subject – action – resource – context**. Trong đó, **địa điểm truy cập** là một **tín hiệu có độ tin cậy giới hạn**, ví dụ quốc gia suy ra từ IP, mạng văn phòng, đường truy cập qua gateway được kiểm soát, hoặc tọa độ do thiết bị cung cấp. Mỗi tín hiệu có nguồn gốc, khả năng sai lệch, độ mới và rủi ro riêng.

**Không nên kết luận “ở trong văn phòng thì được phép” hoặc “IP thuộc quốc gia X thì chắc chắn người dùng đang ở X”.** Tín hiệu vị trí có ích để giảm rủi ro hoặc kích hoạt bước kiểm tra bổ sung, nhưng quyền theo role, tenant, object và các điều kiện bắt buộc vẫn phải được thỏa.

Sau bài học, người học có thể:

- Phân loại **địa điểm vật lý**, **vị trí IP ước lượng**, **vùng mạng tin cậy** và **vị trí do thiết bị khai báo**.
- Đánh giá nguồn gốc, độ chính xác và giới hạn của tín hiệu vị trí, nhất là qua VPN, proxy, NAT, CDN, IPv6 và mạng di động.
- Thiết kế chính sách ABAC/RBAC kết hợp vị trí với **action, tenant, resource, MFA, trạng thái thiết bị** và quyền đối tượng.
- Thực thi policy bằng PEP/PDP ở server; nhận biết `Forwarded`, `X-Forwarded-For` không được mặc nhiên tin cậy.
- Xử lý location không xác định, cache cũ, di chuyển giữa các mạng, step-up authentication, audit và quyền riêng tư.
- Kiểm thử những tình huống giả mạo vị trí, truy cập chéo tenant, quyền bị thu hồi và những đường API bỏ qua policy.

## 1. Địa điểm truy cập đóng vai trò gì trong authorization?

Xác thực (*authentication*) xác định người đang gọi là ai. Phân quyền (*authorization*) xác định người đó có được làm hành động cụ thể trên tài nguyên cụ thể trong những điều kiện hiện hành hay không.

Ví dụ:

~~~text
subject: u17, đã xác thực
action: payroll.export
resource: payroll-2026-q4, tenant=t1
context:
  networkZone: corporate
  geoIpCountry: VN
  mfaVerifiedAt: thời điểm đã kiểm chứng
  deviceManaged: true

decision: PERMIT hoặc DENY, theo policy của tổ chức
~~~

**`geoIpCountry=VN` không đủ để cấp `payroll.export`.** Trước hết phải có quyền export trong tenant `t1` trên đúng tập bảng lương, tài khoản còn hiệu lực, điều kiện thiết bị/MFA phù hợp và không có lệnh chặn bắt buộc.

Địa điểm thường được dùng để:

- **Giới hạn vùng truy cập:** chỉ cho một hoạt động đặc biệt trong phạm vi mạng/doanh nghiệp được định nghĩa.
- **Đánh giá rủi ro:** truy cập từ nơi mới, mạng không quen thuộc hoặc tín hiệu vị trí bất thường có thể yêu cầu MFA hoặc xác minh bổ sung.
- **Áp chính sách theo phạm vi dữ liệu:** một số hệ thống hạn chế truy cập dữ liệu nhạy cảm qua vùng mạng hoặc môi trường nhất định.
- **Kiểm soát phiên truy cập:** thay đổi vùng mạng giữa phiên có thể kích hoạt đánh giá lại.
- **Hỗ trợ audit:** theo dõi thuộc tính địa điểm đã được dùng trong quyết định mà không thu thập dữ liệu cá nhân quá mức.

Địa điểm là **một chiều ngữ cảnh**, không thay thế RBAC, ABAC, ACL/ReBAC, tenant isolation hoặc enforcement ở server.

## 2. Những loại “vị trí” khác nhau không nên gộp thành một

| Tín hiệu | Nguồn | Có thể suy luận | Không chứng minh |
|---|---|---|---|
| **IP nguồn đã xác định ở trusted edge** | Kết nối mạng và chuỗi proxy tin cậy | Địa chỉ mạng nhìn thấy ở ranh giới server | Vị trí vật lý chính xác của user |
| **GeoIP country/region/city** | Cơ sở dữ liệu vị trí IP | Ước lượng vị trí của địa chỉ IP/gateway | Người dùng thực sự đang ở địa chỉ đó |
| **Corporate network zone** | Chính sách CIDR, gateway, tunnel hoặc đường mạng đã xác thực | Request đi qua phạm vi mạng được tổ chức nhận diện | Danh tính user hoặc mức tin cậy tuyệt đối của thiết bị |
| **VPN/secure gateway** | Kết nối và bằng chứng xác thực gateway | Request đi qua kênh được quản lý | Người dùng đang ở vị trí đặt máy chủ VPN |
| **GPS/device location** | Trình duyệt, OS, app thiết bị (nếu được phép) | Vị trí thiết bị báo cáo tại một thời điểm | Không bị giả mạo hoặc là vị trí user hiện tại |
| **Device posture** | Hệ thống quản lý/đánh giá thiết bị | Thiết bị có đáp ứng tiêu chí quản lý/bảo mật | Vị trí địa lý |
| **Tenant home region** | Cấu hình tenant do hệ thống quản lý | Khu vực đăng ký/lưu trữ dữ liệu của tenant | Vị trí hiện tại của request |
| **User-declared location** | Hồ sơ hoặc body do user nhập | Thông tin tự khai | Bằng chứng đủ tin cậy để cấp quyền nhạy cảm |

Một lỗi thiết kế nghiêm trọng là gọi tất cả các trường trên bằng tên `location` và so sánh chuỗi, ví dụ `if (location === "office") allow`. Không rõ nguồn, ngữ nghĩa và độ mới thì không thể đánh giá an toàn.

### Phân biệt ba câu hỏi

1. **Người dùng ở đâu?** Câu trả lời từ GeoIP hoặc GPS chỉ có độ chính xác nhất định.
2. **Yêu cầu đi qua mạng nào?** Có thể xác minh tốt hơn nếu ứng dụng kiểm soát gateway và nhận bằng chứng kết nối đáng tin cậy.
3. **Người dùng có quyền thực hiện action không?** Chỉ PDP có thể kết luận từ policy và toàn bộ dữ kiện, không phải từ vị trí đơn lẻ.

Nếu chính sách đòi “thiết bị công ty trên đường kết nối đã quản lý”, hãy kiểm chứng **thiết bị và đường kết nối**, không cố dùng “địa chỉ IP nằm gần văn phòng” làm đại diện.

## 3. Mô hình quyết định: subject, action, resource, environment

Một yêu cầu phân quyền có thể biểu diễn:

~~~text
Decision = evaluate(
  subject,
  action,
  resource,
  environment,
  policyVersion
)
~~~

Trong đó, location thuộc **environment/context**. Ví dụ:

~~~json
{
  "subject": { "id": "u17", "accountActive": true },
  "action": "payroll.export",
  "resource": {
    "id": "payroll-q4",
    "tenantId": "t1",
    "classification": "restricted"
  },
  "context": {
    "requestedTenantId": "t1",
    "networkZone": "corporate",
    "geoIpCountry": "VN",
    "locationSignalState": "AVAILABLE",
    "deviceManaged": true,
    "mfaAgeSeconds": 120
  }
}
~~~

Đây là **hợp đồng nội bộ minh họa**, không phải payload cho client tự gửi. Những giá trị như `accountActive`, `tenantId` của resource, `networkZone` hay `mfaAgeSeconds` phải được xác định bởi thành phần có thẩm quyền phía server.

Các thuộc tính bắt buộc và tùy chọn phải được định nghĩa riêng:

| Thuộc tính | Dùng để làm gì | Khi không có dữ liệu |
|---|---|---|
| `subject.id` | Ràng buộc quyền với danh tính xác thực | Không cấp quyền cho API cần đăng nhập |
| `membership.tenantId` | Ngăn truy cập chéo tenant | Không đủ căn cứ để ALLOW |
| `resource.tenantId` | Xác định tenant thật của dữ liệu | Không sử dụng tenant chỉ từ URL |
| `networkZone` | Kiểm tra yêu cầu dùng kênh mạng cho action nhạy cảm | Không tự gán thành `corporate` |
| `geoIpCountry` | Tín hiệu rủi ro hoặc giới hạn vùng theo policy | `UNKNOWN` nếu không đủ tin; không suy ra vùng có lợi |
| `mfaVerifiedAt` | Xác minh bước MFA gần thời điểm thao tác | Không xem là “đã MFA” khi thiếu |
| `deviceManaged` | Yêu cầu thiết bị được quản lý | Không mặc định true |

Điểm quan trọng: **tính bắt buộc của từng thuộc tính phụ thuộc vào action và policy**. Đọc tài liệu công khai có thể không cần location. Xuất dữ liệu hạn chế có thể cần các tín hiệu bổ sung và phải chặn nếu chúng không sẵn sàng.

## 4. Chất lượng tín hiệu vị trí: nguồn gốc, độ mới và độ tin cậy

Một tín hiệu vị trí chỉ có giá trị khi hệ thống biết **nó đến từ đâu** và **được bảo vệ như thế nào**.

### 4.1. Nguồn gốc (provenance)

- IP phải được xác định từ kết nối/chuỗi reverse proxy **đã được cấu hình tin cậy**.
- Kết quả GeoIP phải được lấy từ nguồn/adapter được hệ thống kiểm soát, không nhận chuỗi quốc gia từ client.
- Trạng thái mạng doanh nghiệp cần dựa vào dải mạng, gateway hoặc bằng chứng kết nối đã quản trị.
- Tín hiệu GPS từ browser là dữ liệu phía client; không được nâng thành bằng chứng bảo mật cao nếu không có cơ chế chứng thực bổ sung phù hợp.
- Trạng thái thiết bị cần đến từ hệ thống quản lý/đánh giá thiết bị được tích hợp và xác minh, không phải checkbox user tự bật.

### 4.2. Độ mới (freshness)

Vị trí và mạng có thể thay đổi:

~~~text
09:00: user đăng nhập trên mạng văn phòng.
09:30: user chuyển sang mạng di động.
10:00: user gửi yêu cầu export nhạy cảm.
~~~

Nếu policy export sử dụng `networkZone=corporate` lấy lúc 09:00, quyết định có thể dựa trên **ngữ cảnh cũ**. Hệ thống nên xác định rõ tín hiệu nào cần lấy mỗi request, tín hiệu nào được cache và tuổi tối đa phù hợp với rủi ro.

### 4.3. Độ tin cậy không phải phần trăm chính xác chung

Không nên tạo thang `locationTrusted=100%` rồi dùng cho mọi nguồn. Một địa chỉ IP có thể được xác định rất tin cậy từ proxy nhưng **GeoIP của địa chỉ đó vẫn không phản ánh chính xác vị trí người dùng**. Tin cậy về *nguồn IP* và chính xác về *địa điểm suy ra từ IP* là hai khái niệm khác nhau.

Tương tự, GPS có thể có độ chính xác đo đạc tốt trong điều kiện thuận lợi nhưng không nhất thiết chống được giả mạo phía thiết bị.

## 5. Địa chỉ IP và header proxy: ranh giới tin cậy

Trong kiến trúc hiện đại, request có thể đi qua:

~~~text
Client -> CDN -> WAF -> Load Balancer -> API Gateway -> Application
~~~

Application có thể nhìn thấy IP của load balancer thay vì IP client. Các header như `Forwarded`, `X-Forwarded-For`, `X-Real-IP` có thể chứa thông tin phục vụ tìm IP gốc, nhưng **client cũng có thể tự gửi header tương tự**.

### Mẫu sai: tin ngay header từ client

~~~ts
// KHÔNG AN TOÀN nếu header chưa được xác minh tại trusted edge.
const ip = request.headers["x-forwarded-for"];
const country = geoIpLookup(ip);

if (country === "VN") {
  return "ALLOW";
}
~~~

Các vấn đề:

1. Chuỗi header có thể chứa **nhiều IP** phân tách dấu phẩy.
2. Client có thể **giả mạo header** nếu edge/proxy không kiểm soát.
3. Có thể có cả IPv4 và IPv6, định dạng `Forwarded` khác nhau.
4. Không thể suy ra IP thật chỉ bằng lấy phần tử đầu hoặc cuối trong mọi kiến trúc.
5. IP được xác định đúng cũng **chưa chứng minh** vị trí vật lý user.

### Cách thiết kế đúng hướng

- Xác định **những proxy nào được tin cậy**, theo địa chỉ hoặc mô hình kết nối đã triển khai.
- Ở ranh giới đầu tiên do tổ chức kiểm soát, loại bỏ/chuẩn hóa các header do bên ngoài gửi nếu cần.
- Dùng cơ chế tìm client IP của framework/gateway **được cấu hình chính xác danh sách trusted proxy và thứ tự hop**.
- Không cho request đi thẳng vào backend bỏ qua edge đã kiểm chứng.
- Truyền IP/zone xuống service nội bộ qua **metadata có nguồn đã xác thực** hoặc ngữ cảnh request đáng tin; không biến chuỗi HTTP tùy ý thành thuộc tính phân quyền.
- Nếu không thể xác định nguồn đáng tin, đánh dấu `UNKNOWN` và áp chính sách an toàn.

**Không tự viết thuật toán “lấy IP đầu trong X-Forwarded-For” như một quy tắc dùng được cho mọi hệ thống.** Cách xác định hop tin cậy phụ thuộc chuỗi proxy thật và cấu hình của từng framework.

## 6. GeoIP, VPN, NAT và mạng di động: hiểu đúng giới hạn

Một phép tra cứu GeoIP có thể trả `country=VN`, `region=...` hoặc thành phố ước lượng. Những giá trị này có thể hữu ích cho **phát hiện bất thường**, nhưng cần tránh các kết luận quá mạnh.

| Tình huống | Điều có thể xảy ra | Hệ quả thiết kế |
|---|---|---|
| **VPN doanh nghiệp** | IP lộ ra là egress của VPN, không phải nơi thiết bị đang ở | Đừng suy vị trí người dùng chỉ từ egress |
| **Proxy/CDN** | IP của trung gian khác IP client | Phải xác định trusted proxy chain |
| **NAT/CGNAT** | Nhiều người dùng dùng chung IP public | Không dùng IP như định danh user |
| **Mạng di động** | Egress có thể ở tỉnh/quốc gia khác với thiết bị | GeoIP có thể sai hoặc biến động |
| **IPv6 và prefix thay đổi** | IP thay đổi theo mạng/thiết bị/chính sách | Không hard-code hoặc bỏ qua IPv6 |
| **IP thuộc ISP/cloud** | Khu vực của IP/đơn vị đăng ký có thể lệch vị trí user | Giải thích vị trí là ước lượng |
| **Thiết bị đi du lịch** | Vị trí biến đổi hợp pháp | Hạn chế khóa nhầm và có luồng xác minh |
| **GPS giả mạo** | Client có thể báo vị trí không đúng | Không dùng tín hiệu client làm bằng chứng duy nhất |

Không nên nói “GeoIP xác định chính xác vị trí nhân viên” hoặc “IP của một quốc gia chứng minh dữ liệu không rời khỏi quốc gia”. Nếu phải đáp ứng yêu cầu lưu trữ/xử lý dữ liệu theo khu vực, cần kiến trúc và kiểm soát xử lý dữ liệu thích hợp; **GeoIP một mình không phải bằng chứng tuân thủ**.

### Impossible travel: tín hiệu nghi ngờ, không phải bản án

Hai lần đăng nhập được GeoIP báo ở hai quốc gia cách xa nhau trong thời gian ngắn có thể gợi ý rủi ro. Nhưng VPN, chuyển egress, dữ liệu GeoIP sai hoặc dịch vụ proxy đều có thể tạo hiện tượng này.

Tùy policy, hệ thống có thể:

- Yêu cầu xác minh lại danh tính hoặc MFA.
- Tăng theo dõi trong phiên.
- Tạm chặn action nhạy cảm nếu rủi ro chưa được giải quyết.
- Cung cấp kênh phục hồi cho người dùng đi công tác hợp lệ.

Không nên dùng quy tắc “impossible travel = tài khoản bị tấn công” để tự kết luận khi chưa đối chiếu các tín hiệu khác.

## 7. Vùng mạng tin cậy và địa điểm địa lý là hai policy khác nhau

Một tổ chức có thể quy định xuất dữ liệu nhân sự chỉ qua **kênh mạng doanh nghiệp đã xác thực**:

~~~text
requiredNetworkZone = corporate
~~~

Đây là yêu cầu về **đường truy cập/kênh mạng**, không phải “thiết bị phải ở tòa nhà văn phòng”.

Ngược lại, quy định chỉ hoạt động ở một khu vực địa lý:

~~~text
allowedGeoCountries = [VN, SG]
~~~

dựa vào GeoIP chỉ cung cấp **tín hiệu ước lượng**. Đối với kiểm soát có hậu quả lớn, policy cần nói rõ độ tin cậy/ngoại lệ và tránh nhầm yếu tố địa lý với yêu cầu pháp lý được bảo đảm tuyệt đối.

Một chiến lược thường phù hợp:

| Hoạt động | Tín hiệu vị trí | Hành vi policy minh họa |
|---|---|---|
| Đọc lịch nội bộ | Không bắt buộc | Kiểm role, tenant và dữ liệu |
| Đọc tài liệu nhạy cảm | Mạng lạ là tín hiệu rủi ro | Có thể yêu cầu MFA mới |
| Sửa tài liệu dự án | Mạng/thiết bị và trạng thái resource | Policy role/owner vẫn bắt buộc |
| Xuất dữ liệu lương | Kênh mạng được quản trị + thiết bị/MFA | Chỉ cấp sau khi đủ điều kiện |
| Thay role tenant admin | Thiết bị quản lý/MFA/bước phê duyệt | Tăng kiểm soát, không phụ thuộc GeoIP duy nhất |
| Đăng nhập từ nơi mới | GeoIP và lịch sử đăng nhập | Xem xét step-up, tránh coi vị trí là danh tính |

**Permission vẫn được cấp theo nhu cầu công việc.** Vùng mạng đáng tin không tự trao `payroll.export` cho một người không có role phù hợp.

## 8. Tình huống xuyên suốt: hai tenant và một action nhạy cảm

Giả sử một nền tảng SaaS có:

~~~text
Tenant t1:
  u17: analyst, active
  u18: payroll_exporter, active
  u19: tenant_admin, active

Tenant t2:
  u17: viewer, active
  u20: payroll_exporter, active

Resources:
  report42: tenant=t1, classification=internal
  payroll43: tenant=t1, classification=restricted
  payroll44: tenant=t2, classification=restricted
~~~

**Chính sách minh họa**:

1. `report.read` được cấp cho `analyst`, `payroll_exporter` và `tenant_admin` khi tài nguyên cùng tenant, account/membership đang hoạt động.
2. `payroll.export` chỉ được xem xét cho role `payroll_exporter` trong tenant chứa payroll.
3. Để export, yêu cầu **networkZone=corporate**, thiết bị quản lý và MFA gần thời điểm thao tác.
4. Tín hiệu GeoIP nằm ngoài khu vực quen thuộc có thể kích hoạt kiểm tra rủi ro, nhưng **không tự cấp hoặc thay thế quyền export**.
5. Nếu thiếu một dữ kiện bắt buộc cho export hoặc policy không đánh giá được, **không thực thi**.

### Ma trận quyết định

| Request và ngữ cảnh | Kết quả | Vì sao |
|---|---|---|
| `u17` đọc `report42` từ mạng công cộng | `PERMIT` | Analyst t1 có quyền read; network không bắt buộc cho action này |
| `u17` export `payroll43` từ văn phòng | `DENY` | Không có role export |
| `u18` export `payroll43` qua corporate gateway, thiết bị quản lý, MFA mới | `PERMIT` | Đúng role, tenant và context |
| `u18` export `payroll43` từ mạng công cộng | `DENY` | Không đạt network requirement |
| `u18` export `payroll43` với MFA đã quá hạn | Chặn, có thể yêu cầu MFA lại | Không dùng phiên MFA cũ |
| `u19` export `payroll43` | `DENY` | Tenant admin không tự có quyền dữ liệu lương |
| `u17` đọc `report42` nhưng resource tenant được khai là t2 | `DENY` | Tenant thực của resource không khớp |
| `u18` export `payroll44` ở tenant t2 | `DENY` | Role t1 không cấp quyền t2 |
| `u20` export `payroll44` nhưng networkZone không xác minh được | Không `PERMIT` | Thiếu dữ kiện bắt buộc |
| Client tự gửi `networkZone=corporate` trong body | Không tăng quyền | Giá trị client tự khai không có thẩm quyền |

Một quy tắc có thể có **đầu vào location đáng tin nhưng vẫn DENY**, vì quyền theo role và tenant mới là điều kiện nền. Đó là ý nghĩa của **location as an additional authorization factor**, không phải “location grants permission”.

## 9. Kết hợp RBAC, ABAC, object-level và tenant với vị trí

Mô hình logic:

~~~text
ALLOW = authenticatedSubject
  AND activeMembershipFor(resource.tenantId)
  AND permissionFor(action, resource)
  AND resourceObjectConstraints
  AND mandatoryContextConstraints
  AND noEffectiveDeny
~~~

Đối với `payroll.export` của ví dụ:

~~~text
PERMIT khi:
  subject chưa bị đình chỉ
  AND membership của subject đang active
  AND membership.tenantId = payroll.tenantId
  AND membership.role = payroll_exporter
  AND action = payroll.export
  AND payroll.classification = restricted
  AND networkZone = corporate từ nguồn đáng tin
  AND deviceManaged = true từ hệ thống có thẩm quyền
  AND MFA đã được xác minh gần đây
  AND không có ràng buộc chặn khác
Ngược lại: không thực thi export
~~~

Cần thiết kế rõ điều kiện **theo từng action**:

- Quyền `report.read` không tự cho `payroll.export`.
- `payroll_exporter@t1` không áp dụng cho tenant `t2`.
- `networkZone=corporate` không bù được membership đã bị thu hồi.
- Grant object-level chỉ áp dụng đúng ID/tập resource đã cấp.
- Action export hàng loạt phải lọc **từng bản ghi và trường** theo phạm vi được phép.
- Điều kiện khu vực không thay thế các ràng buộc SoD hoặc việc phê duyệt quy trình.

**Deny by default:** không biết vị trí khi vị trí là điều kiện bắt buộc thì không giả định đó là vùng được phép. Với action không cần location, không nhất thiết chặn chỉ vì GeoIP không hoạt động.

## 10. Kiến trúc PEP – PDP – PIP – PAP cho địa điểm truy cập

~~~mermaid
flowchart TD
    A[Client gọi API] --> B[Trusted edge hoặc gateway]
    B --> C[Xác thực subject, tạo context tin cậy]
    C --> D[PEP xác định action + resource]
    D --> E[PIP tải membership resource thiết bị và mạng]
    F[PAP cung cấp policy và version] --> G[PDP đánh giá ABAC RBAC context]
    E --> G
    G --> H{Final decision}
    H -- PERMIT --> I[PEP thực thi nghĩa vụ và hành động]
    H -- DENY --> J[PEP chặn]
    H -- Cần step-up --> K[Yêu cầu bước xác minh và đánh giá lại]
    I --> L[Audit và outcome]
    J --> L
    K --> L
~~~

| Thành phần | Vai trò với location-aware access |
|---|---|
| **Trusted edge/gateway** | Xác định IP/đường mạng theo cấu hình proxy tin cậy, bỏ thông tin không đáng tin |
| **PIP (Policy Information Point)** | Chuẩn hóa thuộc tính network zone, GeoIP và trạng thái thiết bị; lấy dữ kiện resource/membership |
| **PAP (Policy Administration Point)** | Quản lý yêu cầu nào cần corporate network, MFA, vùng được phép và ngoại lệ |
| **PDP (Policy Decision Point)** | Đánh giá policy trên subject, action, resource và context đã xác minh |
| **PEP (Policy Enforcement Point)** | Chặn hoặc thực thi ở server; nếu cần MFA thì không thực hiện action trước khi đánh giá lại |
| **Audit/observability** | Theo dõi nguồn/độ mới của tín hiệu và lý do quyết định, tránh lộ dữ liệu vị trí chi tiết |

Không bắt buộc phải tạo một microservice PIP riêng. Tầng middleware/repository chịu trách nhiệm xây context đáng tin cũng có thể đóng vai trò PIP. Điều cốt lõi là **mọi đường thực thi phải dùng cùng hợp đồng và chính sách**.

### “Step-up required” là gì?

Một số ứng dụng có thể trả kết quả nghiệp vụ `STEP_UP_REQUIRED` để yêu cầu MFA mới. Đây **không phải PERMIT**. PEP phải chặn hành động hiện tại và chỉ tiếp tục sau khi người dùng hoàn tất bước xác minh, rồi **đánh giá lại policy trên request và context mới**.

Cần phân biệt kết quả nghiệp vụ này với những effect của policy engine cụ thể, ví dụ `Permit`, `Deny`, `NotApplicable`, `Indeterminate`. Dù dùng mô hình nào, **chỉ quyết định cuối cùng PERMIT hợp lệ mới cho phép thực thi**.

## 11. TypeScript: mô hình dữ liệu location có nguồn gốc tin cậy

Ví dụ dưới đây cố tình **không** đặt `ipAddress`, `networkZone` hoặc `geoIpCountry` vào request body của client. Các giá trị được tạo ở server qua edge/network adapter đã cấu hình.

~~~ts
type Role = "viewer" | "analyst" | "payroll_exporter" | "tenant_admin";
type Action = "report.read" | "payroll.export";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Resource = {
  id: string;
  type: "report" | "payroll";
  tenantId: string;
  classification: "internal" | "restricted";
};

type LocationContext = {
  // Được suy ra từ trusted edge và dịch vụ nguồn thuộc tính.
  networkZone: "corporate" | "public" | "unknown";
  geoIpCountry: string | null; // Chỉ là ước lượng từ IP.
  source: "verified_edge" | "unknown";
  observedAtMs: number | null;
};

type SecurityContext = {
  requestedTenantId: string;
  location: LocationContext;
  deviceManaged: boolean | null;
  mfaVerifiedAtMs: number | null;
  nowMs: number;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string }
  | { effect: "STEP_UP_REQUIRED"; reasonCode: string };

const permit = (reasonCode: string): Decision => ({
  effect: "PERMIT", reasonCode
});
const deny = (reasonCode: string): Decision => ({
  effect: "DENY", reasonCode
});
const stepUp = (reasonCode: string): Decision => ({
  effect: "STEP_UP_REQUIRED", reasonCode
});
~~~

Đặc điểm cần chú ý:

- `location.source` mô tả nơi xây dựng thông tin, **không khẳng định GeoIP có độ chính xác tuyệt đối**.
- `networkZone=unknown` khác với `public`; một nguồn lỗi không được giả mạo thành corporate.
- `deviceManaged=null` biểu thị không xác minh được, không được tự coi là true.
- `mfaVerifiedAtMs` phải do hệ thống xác thực/MFA quản lý, không phải timestamp do client đưa.
- `nowMs` được xác định bởi server.
- Đây là các kiểu TypeScript; dữ liệu runtime vẫn cần validation thực tế ở adapter.

## 12. TypeScript: đánh giá policy có kiểm tra location

Chính sách dưới đây triển khai ví dụ mục 8: `report.read` chỉ cần quyền trong tenant, còn `payroll.export` cần cả role và các điều kiện mạng/thiết bị/MFA.

~~~ts
const MFA_MAX_AGE_MS = 5 * 60 * 1000;
const LOCATION_MAX_AGE_MS = 60 * 1000;

function isRecent(
  timeMs: number | null,
  nowMs: number,
  maxAgeMs: number
): boolean {
  return timeMs !== null &&
    Number.isFinite(timeMs) &&
    timeMs <= nowMs &&
    nowMs - timeMs <= maxAgeMs;
}

function evaluatePolicy(
  subject: Subject,
  membership: Membership | null,
  action: Action,
  resource: Resource,
  context: SecurityContext
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== context.requestedTenantId ||
    resource.tenantId !== context.requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  if (action === "report.read") {
    if (resource.type !== "report" ||
        resource.classification !== "internal") {
      return deny("RESOURCE_NOT_READABLE");
    }
    return (
      membership.role === "viewer" ||
      membership.role === "analyst" ||
      membership.role === "payroll_exporter" ||
      membership.role === "tenant_admin"
    ) ? permit("REPORT_READ_ALLOWED") : deny("ROLE_NOT_GRANTED");
  }

  if (action === "payroll.export") {
    if (resource.type !== "payroll" ||
        resource.classification !== "restricted") {
      return deny("ACTION_RESOURCE_MISMATCH");
    }
    if (membership.role !== "payroll_exporter") {
      return deny("EXPORT_PERMISSION_NOT_GRANTED");
    }

    const location = context.location;
    const verifiedLocation =
      location.source === "verified_edge" &&
      isRecent(location.observedAtMs,
        context.nowMs, LOCATION_MAX_AGE_MS);

    if (!verifiedLocation) {
      return deny("LOCATION_CONTEXT_UNAVAILABLE");
    }
    if (location.networkZone !== "corporate") {
      return deny("CORPORATE_NETWORK_REQUIRED");
    }
    if (context.deviceManaged !== true) {
      return deny("MANAGED_DEVICE_REQUIRED");
    }
    if (!isRecent(
      context.mfaVerifiedAtMs,
      context.nowMs, MFA_MAX_AGE_MS
    )) {
      return stepUp("RECENT_MFA_REQUIRED");
    }
    return permit("SENSITIVE_EXPORT_ALLOWED");
  }

  // Bảo vệ runtime khi xuất hiện action chưa biết.
  return deny("UNKNOWN_ACTION");
}
~~~

**Ý nghĩa của thứ tự điều kiện:**

1. Kiểm tài khoản, membership, tenant trước mọi nhánh `PERMIT`.
2. Kiểm action và loại resource, tránh dùng quyền đọc báo cáo để export payroll.
3. Với export nhạy cảm, kiểm **nguồn và độ mới của ngữ cảnh mạng**, không chỉ so chuỗi `networkZone`.
4. Điều kiện corporate network được tính ở **server** và vẫn không tự cấp quyền.
5. Thiết bị phải được xác nhận là quản lý.
6. MFA quá hạn dẫn đến yêu cầu step-up; **không thực hiện export** cho đến khi xác minh và đánh giá lại.
7. `geoIpCountry` được cung cấp cho hệ thống rủi ro/audit, nhưng **không tự dùng làm hard gate** trong chính sách mẫu vì tính chính xác của GeoIP có giới hạn.

Nếu một tổ chức có policy geofence bắt buộc, phải định nghĩa rõ độ tin cậy có thể chấp nhận, trường hợp không xác định, cơ chế xử lý sai lệch và trách nhiệm pháp lý/nghiệp vụ. Không mặc định lấy cùng luật geofence cho tất cả action.

### Thử cùng user ở hai context

~~~ts
const user: Subject = { id: "u18", suspended: false };
const membership: Membership = {
  userId: "u18", tenantId: "t1",
  role: "payroll_exporter", active: true
};
const payroll: Resource = {
  id: "payroll43", type: "payroll",
  tenantId: "t1", classification: "restricted"
};
const now = Date.now();
const trustedContext: SecurityContext = {
  requestedTenantId: "t1",
  location: {
    networkZone: "corporate",
    geoIpCountry: "VN",
    source: "verified_edge",
    observedAtMs: now
  },
  deviceManaged: true,
  mfaVerifiedAtMs: now - 60_000,
  nowMs: now
};

expect(evaluatePolicy(
  user, membership, "payroll.export",
  payroll, trustedContext
).effect).toBe("PERMIT");

expect(evaluatePolicy(
  user, membership, "payroll.export",
  payroll, {
    ...trustedContext,
    location: {
      ...trustedContext.location, networkZone: "public"
    }
  }
).effect).toBe("DENY");

expect(evaluatePolicy(
  user, membership, "payroll.export",
  payroll, {
    ...trustedContext, mfaVerifiedAtMs: now - 10 * 60_000
  }
).effect).toBe("STEP_UP_REQUIRED");
~~~

Với trường hợp `STEP_UP_REQUIRED`, API chỉ phát challenge và giữ request không thực thi; sau MFA thành công phải xây lại context, xác thực action/resource một lần nữa rồi quyết định mới.

## 13. Xây location context tại server: không cho client tự chọn vùng mạng

Ví dụ dưới minh họa **hợp đồng** với trusted edge, không giả vờ rằng có thể kiểm chứng IP thật từ một chuỗi header tùy ý.

~~~ts
type VerifiedEdgeMetadata = {
  // Chỉ được tạo sau khi đã xác thực nguồn và proxy chain.
  clientIp: string | null;
  trusted: boolean;
  observedAtMs: number;
};

type NetworkClassifier = {
  classifyVerifiedIp(
    ip: string
  ): Promise<"corporate" | "public" | "unknown">;
};

type GeoIpProvider = {
  estimateCountry(ip: string): Promise<string | null>;
};

async function buildLocationContext(
  edge: VerifiedEdgeMetadata,
  classifier: NetworkClassifier,
  geoIp: GeoIpProvider
): Promise<LocationContext> {
  if (!edge.trusted || !edge.clientIp) {
    return {
      networkZone: "unknown",
      geoIpCountry: null,
      source: "unknown",
      observedAtMs: null
    };
  }

  try {
    const [networkZone, geoIpCountry] = await Promise.all([
      classifier.classifyVerifiedIp(edge.clientIp),
      geoIp.estimateCountry(edge.clientIp)
    ]);

    return {
      networkZone,
      geoIpCountry,
      source: "verified_edge",
      observedAtMs: edge.observedAtMs
    };
  } catch {
    return {
      networkZone: "unknown",
      geoIpCountry: null,
      source: "unknown",
      observedAtMs: null
    };
  }
}
~~~

**Quan trọng:** `VerifiedEdgeMetadata` là interface giả định đầu vào **đã được xác minh ở ranh giới tin cậy**. Chỉ có field `trusted: true` trong một object TypeScript **không làm nó an toàn**; object phải do middleware/gateway tin cậy tạo ra và không thể bị người dùng ghi đè.

### Nhận diện mạng doanh nghiệp bằng CIDR

Nếu classifier sử dụng CIDR, phải dùng parser/thư viện xử lý địa chỉ IP chuẩn, có hỗ trợ IPv4/IPv6, canonicalization, prefix và lỗi dữ liệu. Không làm kiểu:

~~~ts
// SAI: "10.1." là so chuỗi, không phải kiểm định CIDR.
const corporate = ip.startsWith("10.1.");
~~~

Địa chỉ private, IP nội bộ hoặc địa chỉ đến từ VPN **không tự chứng minh** thiết bị đã xác thực với doanh nghiệp. Đối với policy nhạy cảm, có thể yêu cầu bằng chứng kết nối VPN/gateway, client/device identity hoặc cơ chế quản lý truy cập mạng thay vì chỉ kiểm xem IP nằm trong dải.

Tương tự, nếu API nằm sau nhiều proxy, classifier phải nhận IP do edge đã xác định; không tự lấy `X-Forwarded-For` từ HTTP request không tin cậy.

## 14. SQL: lấy dữ liệu tenant và resource để tránh cấp quyền sai phạm vi

Dù tín hiệu location rất đáng tin, request vẫn phải qua kiểm tra **resource** và **membership**. Ví dụ:

~~~sql
-- $1 = userId từ phiên xác thực
-- $2 = tenantId được yêu cầu và đã validate
SELECT user_id, tenant_id, role, active
FROM tenant_memberships
WHERE user_id = $1
  AND tenant_id = $2;
~~~

Truy vấn payroll theo đúng tenant:

~~~sql
-- $1 = payrollId, $2 = tenantId
SELECT id, tenant_id, classification, status
FROM payroll_documents
WHERE id = $1
  AND tenant_id = $2;
~~~

Nếu chỉ dùng `payrollId` và bỏ tenant, người dùng có thể đoán ID của đối tượng ở tổ chức khác. Location không khắc phục được **Broken Object Level Authorization (BOLA/IDOR)**.

Đối với export nhạy cảm, hệ thống cần bảo đảm mọi bản ghi thuộc **đúng scope cho phép**. Một `PERMIT` cho một tài liệu bảng lương không được tái sử dụng như quyền xuất cả tenant.

### Về kiểm tra ở thời điểm thực thi

Nếu `u18` được PERMIT lúc membership còn hiệu lực nhưng role bị thu hồi ngay trước khi tạo file export, cần cơ chế bảo đảm quyền hiện hành phù hợp ở thời điểm chạy. Tùy độ nhạy có thể:

- Tái đánh giá role và phạm vi resource khi worker bắt đầu chạy.
- Thực hiện truy vấn có điều kiện hoặc bảo vệ bằng transaction phù hợp.
- Khóa phạm vi job theo resource IDs và phiên bản quyền/policy theo thiết kế.
- Vô hiệu hóa job khi quyền bị thu hồi.
- Bảo vệ quyền **download file kết quả** riêng, không chỉ quyền tạo export.

Đây là vấn đề **TOCTOU**; một quyết định PERMIT trong request cũ không phải quyền vĩnh viễn.

## 15. Tích hợp PEP vào API và xử lý step-up an toàn

Ví dụ endpoint export:

~~~ts
async function exportPayroll(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const payrollId = parsePayrollId(request.params.payrollId);
  if (!tenantId || !payrollId) return http(400);

  const [membership, resource] = await Promise.all([
    memberships.findForUserAndTenant(actor.id, tenantId),
    payrolls.findByIdAndTenant(payrollId, tenantId)
  ]);
  if (!membership || !resource) return http(404);

  // Ngữ cảnh được xây bởi middleware/adapter tin cậy của server.
  const context = await securityContextForRequest(request, tenantId);

  const decision = evaluatePolicy(
    actor, membership, "payroll.export", resource, context
  );

  if (decision.effect === "STEP_UP_REQUIRED") {
    return mfaChallengeResponse(decision.reasonCode);
  }
  if (decision.effect !== "PERMIT") {
    return http(403);
  }

  // Backend/worker phải tái kiểm tra quyền, tenant và scope khi cần.
  const job = await payrollExports.createAuthorizedJob({
    actorId: actor.id,
    tenantId, payrollId,
    policyVersion: "payroll-policy-v3"
  });

  return http(202, { jobId: job.id });
}
~~~

Đây là pseudocode server; các interface `Request`, `http`, `securityContextForRequest` và repository cần được triển khai theo framework. `createAuthorizedJob` phải xác minh quy tắc cho phép và giới hạn dữ liệu theo hợp đồng, không được tự tin rằng việc tạo job thành công nghĩa là worker sau đó luôn được export.

**PEP phải kiểm tra mọi đường gọi có hiệu ứng tương đương**, bao gồm REST, GraphQL, gRPC, admin console, batch, internal service, scheduler và worker. Một nút trên frontend chỉ hiện trong văn phòng không có giá trị bảo vệ nếu API cho gọi trực tiếp.

### Phản hồi khi vị trí không đạt

Không nhất thiết mọi trường hợp mạng không đúng đều trả cùng mã HTTP. Hợp đồng API có thể dùng `403`, thông điệp yêu cầu kết nối mạng hợp lệ, hoặc luồng xác minh bổ sung. Tuy nhiên:

- Không cung cấp dữ liệu nhạy cảm trước khi đủ điều kiện.
- Không trả chi tiết mạng nội bộ vượt nhu cầu.
- Không chuyển `DENY` thành `PERMIT` vì người dùng bấm lại nút.
- Tránh vòng lặp MFA: nếu điều kiện còn thiếu là corporate network thì MFA lại **không thể thay thế** điều kiện đó, trừ khi policy cho phép lộ trình ngoại lệ tường minh.

## 16. Cache, thay đổi địa điểm và tính liên tục của phiên

Một cache decision có thể lưu:

~~~text
09:00  (u18, payroll.export, payroll43) -> PERMIT
09:10  user chuyển từ corporate network sang public network
09:15  request export mới dùng PERMIT từ cache cũ
~~~

Nếu cache không chứa context mạng và độ mới, hệ thống đã **tái sử dụng quyết định sai điều kiện**.

Các yếu tố cần quản lý:

| Vấn đề | Giải pháp phù hợp |
|---|---|
| **Khóa cache** | Phân biệt subject, action, resource, tenant, policy version và location-relevant context |
| **TTL** | Ngắn cho action nhạy cảm; có thể chọn không cache final decision |
| **Network changes** | Tái xác định source IP/zone theo request hoặc khi thay đổi tín hiệu |
| **MFA age** | Kiểm soát thời hạn từ timestamp server; không dùng cờ Boolean vô thời hạn |
| **Device posture** | Có cơ chế cập nhật/thu hồi khi thiết bị không còn compliant |
| **Role revocation** | Invalidate hoặc tái đọc membership theo mức đảm bảo cần thiết |
| **GeoIP DB version** | Biết dữ liệu ước lượng lấy từ phiên bản nguồn nào khi cần điều tra |
| **Lỗi nguồn vị trí** | Không mặc định thành corporate; tránh fail-open |
| **Job bất đồng bộ** | Xác định thời điểm tái đánh giá quyền và scope |

Các thay đổi mạng có thể hợp pháp, nhất là với di động hoặc VPN. Cần phân biệt một tín hiệu mạng đang biến động và một bằng chứng tấn công đã được xác định.

## 17. Quyền riêng tư khi dùng dữ liệu địa điểm

Vị trí truy cập có thể là **dữ liệu cá nhân hoặc dữ liệu nhạy cảm tùy ngữ cảnh và pháp luật áp dụng**. Một chính sách phân quyền không nên dẫn đến thu thập liên tục tọa độ GPS của mọi người dùng nếu chỉ cần biết request có đi qua gateway công ty hay không.

Các nguyên tắc thực hành:

1. **Mục đích rõ ràng:** thu thập location để bảo vệ action gì, trong thời gian nào?
2. **Tối thiểu hóa:** nếu cần `networkZone=corporate` thì không nhất thiết lưu GPS chính xác.
3. **Tách dữ liệu nguyên gốc và thuộc tính policy:** PIP có thể trả `networkZone=public` hoặc `geoCountry=UNKNOWN` thay vì đưa cả IP/tọa độ vào mọi log.
4. **Truy cập có kiểm soát:** không để admin tenant A đọc lịch sử vị trí người dùng tenant B.
5. **Thời hạn lưu:** phân biệt log vận hành, audit bắt buộc và telemetry ngắn hạn.
6. **Minh bạch:** người dùng cần được thông tin về việc xử lý dữ liệu theo nghĩa vụ và chính sách áp dụng.
7. **Không dùng dữ liệu sai mục đích:** dữ liệu phục vụ bảo vệ quyền không tự có quyền sử dụng cho theo dõi lao động hoặc mục đích khác.
8. **Kênh thay thế hợp lý:** nếu bắt buộc dùng GPS theo use case, cân nhắc quyền riêng tư, chấp thuận/điều kiện pháp lý thích hợp và cách giải quyết khi người dùng không thể cung cấp.

Ví dụ audit nên ưu tiên:

~~~json
{
  "eventType": "authorization.decision",
  "requestId": "req-payroll-71",
  "actorId": "u18",
  "tenantId": "t1",
  "action": "payroll.export",
  "resourceId": "payroll43",
  "policyVersion": "payroll-policy-v3",
  "networkZone": "public",
  "locationSignalState": "AVAILABLE",
  "effect": "DENY",
  "reasonCode": "CORPORATE_NETWORK_REQUIRED"
}
~~~

Đừng log access token, cookie, địa chỉ GPS chính xác, toàn bộ IP chain hoặc nội dung bảng lương nếu không thực sự cần. Với IP, cũng cần cân nhắc masking/pseudonymization và phân quyền vì IP có thể liên quan tới người dùng.

## 18. Những lỗi bảo mật phổ biến và cách phòng tránh

| Lỗi | Hệ quả | Biện pháp |
|---|---|---|
| Tin `X-Forwarded-For` bất kỳ | Client giả mạo IP/địa điểm | Xác minh chuỗi proxy tại trusted edge |
| Dùng `request.body.country` để ALLOW | Client tự chọn quốc gia được phép | GeoIP/region từ nguồn server quản trị |
| Dùng GeoIP như chứng minh GPS | Chặn sai hoặc cấp sai | Xem GeoIP là ước lượng; dùng tín hiệu phù hợp yêu cầu |
| Coi corporate IP là user đã xác thực | Người khác trên mạng dùng quyền không có | Authentication và membership vẫn bắt buộc |
| Coi VPN egress là vị trí user | Đánh giá địa điểm vật lý sai | Phân biệt vị trí gateway và thiết bị |
| So IPv4 bằng prefix string | Nhận diện sai subnet/IP | Dùng parser CIDR chuẩn và hỗ trợ IPv6 |
| Không xem tenant khi xét location | Người dùng tenant A đọc tenant B | Kiểm tra resource tenant và assignment |
| Role export nhưng bỏ resource scope | Export hàng loạt tài liệu trái quyền | Scope đúng action/resource và lọc từng bản ghi |
| Thiếu location thì mặc định corporate | Fail-open khi PIP/gateway lỗi | UNKNOWN và deny cho action yêu cầu dữ kiện đó |
| MFA timestamp lấy từ client | Dễ giả mạo trạng thái xác minh | Lấy thời điểm từ dịch vụ xác thực |
| Cache PERMIT cũ khi đổi mạng | Thực thi trái context hiện hành | Khóa cache đầy đủ, TTL/invalidation |
| Chỉ khóa nút trên UI | Gọi API trực tiếp vượt geofence | Enforcement ở server và worker |
| Bắt MFA nhưng vẫn export trước challenge | Lộ dữ liệu trước xác minh | STEP_UP không phải PERMIT |
| Log mọi GPS/IP/traces | Tăng rủi ro dữ liệu cá nhân | Minimize/redact/retention và phân quyền log |
| Không có phương án công tác hợp lệ | Từ chối sai và khiến user tìm đường vòng | Quy trình ngoại lệ có phê duyệt và audit |
| Tính vị trí ở lúc đăng nhập rồi không cập nhật | Dữ liệu không phản ánh request mới | Xác định freshness và đánh giá lại phù hợp |

## 19. Kiểm thử location-aware authorization

Cần kiểm thử **dữ liệu vị trí**, **quyền nghiệp vụ** và **enforcement**, không chỉ hàm `isCorporateNetwork()`.

### Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
|---|---|
| Analyst cùng tenant đọc report nội bộ từ public network | `PERMIT` theo policy mẫu |
| Analyst cùng tenant muốn export payroll từ corporate | `DENY`: không có role |
| Exporter đúng tenant, corporate, managed device, MFA còn hiệu lực | `PERMIT` |
| Exporter đúng tenant nhưng public network | `DENY` |
| Exporter đúng tenant nhưng trusted edge không xác minh được | Không `PERMIT` |
| Exporter đúng tenant nhưng MFA quá hạn | `STEP_UP_REQUIRED`; không export |
| Exporter đúng tenant, deviceManaged=null | `DENY` |
| Exporter tenant t1 muốn export resource t2 | `DENY` |
| Tenant admin không có role export | `DENY` dù truy cập qua văn phòng |
| Client gửi header `X-Forwarded-For` giả | Không làm networkZone thành corporate |
| Client gửi `networkZone=corporate` trong body | Không có hiệu lực cấp quyền |
| Địa chỉ IPv6 hoặc chuỗi forwarded không hợp lệ | Phân loại an toàn, không crash/fail-open |
| GeoIP trả quốc gia khác với GPS | Không tự coi một giá trị là bằng chứng chắc chắn |
| Lỗi dịch vụ GeoIP nhưng networkZone được xác định | Tuân đúng thuộc tính policy thực sự yêu cầu |
| Thay đổi source IP giữa request | Quyết định mới dùng ngữ cảnh phù hợp |
| Quyền export bị thu hồi trước worker chạy | Không tạo dữ liệu export trái quyền |
| Kết quả export đã được tạo nhưng quyền download hết hạn | Download được kiểm lại theo chính sách riêng |
| GraphQL/batch/admin API đi đường khác | Không bỏ qua PEP |
| Audit request bị từ chối | Ghi reason/policy version, không log token hoặc payload nhạy cảm |
| Action mới chưa đăng ký | Không PERMIT theo fallback |

### Unit test mẫu

~~~ts
const now = 1_800_000_000_000;

const subject: Subject = {
  id: "u18",
  suspended: false
};
const member: Membership = {
  userId: "u18",
  tenantId: "t1",
  role: "payroll_exporter",
  active: true
};
const payroll: Resource = {
  id: "payroll43",
  tenantId: "t1",
  type: "payroll",
  classification: "restricted"
};
const baseContext: SecurityContext = {
  requestedTenantId: "t1",
  location: {
    networkZone: "corporate",
    geoIpCountry: "VN",
    source: "verified_edge",
    observedAtMs: now - 5_000
  },
  deviceManaged: true,
  mfaVerifiedAtMs: now - 30_000,
  nowMs: now
};

expect(evaluatePolicy(
  subject, member, "payroll.export",
  payroll, baseContext
).effect).toBe("PERMIT");

expect(evaluatePolicy(
  subject, member, "payroll.export",
  { ...payroll, tenantId: "t2" }, baseContext
).effect).toBe("DENY");

expect(evaluatePolicy(
  subject, member, "payroll.export",
  payroll, {
    ...baseContext,
    location: {
      ...baseContext.location, source: "unknown"
    }
  }
).effect).toBe("DENY");

expect(evaluatePolicy(
  subject, member, "payroll.export",
  payroll, {
    ...baseContext,
    mfaVerifiedAtMs: now - 10 * 60_000
  }
).effect).toBe("STEP_UP_REQUIRED");
~~~

**Unit test PDP không đủ**: phải có integration test với trusted proxy/gateway, middleware, API và worker thật. Cố tình gửi header giả, đổi ID resource và tenant, làm hỏng nguồn location, thu hồi membership khi job đang chạy và đối chiếu rằng **không có export file nào bị lộ** khi `DENY` hoặc `STEP_UP_REQUIRED`.

## 20. Bài tập thực hành và tình huống

Giả sử chính sách của mục 8: role `payroll_exporter` trong tenant của payroll, corporate network đã xác minh, thiết bị quản lý và MFA gần đây mới được export.

### Đề bài

1. `u18` có role exporter ở t1, làm việc từ mạng công cộng; quyền export có được cấp vì user đã đăng nhập không?
2. `u17` là analyst t1, đang trong văn phòng; có được export payroll t1 không?
3. `u18` có thể gửi `X-Forwarded-For` với IP văn phòng để vượt điều kiện corporate không?
4. Nếu GeoIP báo quốc gia VN, ta có thể khẳng định laptop đang ở VN không?
5. `u18` có role exporter t1 và muốn export `payroll44` của t2, qua gateway corporate hợp lệ. Decision?
6. Khi PIP trả `networkZone=unknown` do edge lỗi, có nên mặc định là corporate để tránh gián đoạn?
7. `u18` đã MFA lúc 09:00 nhưng export lúc 10:00, policy yêu cầu MFA trong vòng 5 phút. Xử lý thế nào?
8. Nếu `u18` dùng VPN với egress đặt ở văn phòng, có thể kết luận người đó đang ngồi trong văn phòng không?
9. Đọc report nội bộ có thể được cho phép qua public network theo policy mẫu; vì sao vẫn cần xác minh role và tenant?
10. Một export job được đặt lúc ở corporate network, lúc worker chạy membership bị thu hồi. Cần xem xét gì?
11. Nếu API export đã chặn đúng nhưng endpoint download file kết quả không kiểm quyền, lỗ hổng nằm ở đâu?
12. Vì sao chỉ log networkZone và reasonCode có thể tốt hơn lưu toàn bộ GPS khi kiểm toán?
13. Nếu yêu cầu pháp lý đòi dữ liệu lưu ở một khu vực, chỉ chặn user theo GeoIP có đủ không?
14. Nên kiểm thử điều gì để đảm bảo thay đổi IP giữa hai request không tái dùng `PERMIT` cũ?
15. Khi tín hiệu “impossible travel” xảy ra, chính sách có nhất thiết kết luận tài khoản bị chiếm đoạt không?

### Đáp án gợi ý

1. **Không.** Có role là chưa đủ; action export yêu cầu corporate network và những điều kiện khác.
2. **Không.** Địa điểm không thay thế role; analyst không có permission export.
3. **Không được.** Header từ client chưa tin cậy; server chỉ sử dụng IP/zone do trusted edge xác minh.
4. **Không.** GeoIP là ước lượng vị trí của IP/egress, có thể khác vị trí thiết bị.
5. **DENY.** Membership của t1 không dùng cho resource t2.
6. **Không.** Không biết vị trí bắt buộc thì không cấp quyền.
7. **Yêu cầu MFA lại** và đánh giá policy mới, không export trong khi chờ.
8. **Không.** Egress VPN là vị trí gateway, không phải bằng chứng chỗ ngồi của user.
9. Vì chính sách vẫn yêu cầu đúng subject, permission và resource thuộc tenant hợp lệ.
10. Xác định thời điểm tái đánh giá actor, membership, dữ liệu, network và quyền download; không coi PERMIT tạo job là quyền vĩnh viễn.
11. **Bỏ sót enforcement ở đường truy cập phụ**. File kết quả cũng là tài nguyên cần bảo vệ.
12. **Tối thiểu hóa dữ liệu vị trí** giúp giảm rủi ro riêng tư trong khi vẫn có dấu vết quyết định.
13. **Không.** Cần kiểm soát thực tế nơi dữ liệu được lưu, xử lý và truyền, theo yêu cầu cụ thể.
14. Kiểm cache key, thời hạn hiệu lực và việc lấy lại trusted network context cho request mới.
15. **Không.** Đó là tín hiệu rủi ro cần đối chiếu VPN/GeoIP/device và có thể kích hoạt step-up.

### Câu hỏi tự kiểm tra

**Ở mạng công ty có đồng nghĩa có quyền admin?** Không. Mạng chỉ là tín hiệu context; vai trò và scope vẫn cần xác minh.

**Có được dùng GPS phía client làm quyền chắc chắn không?** Không, nếu không có bảo đảm nguồn phù hợp; GPS tự khai có thể bị giả mạo.

**GeoIP chính xác đến địa chỉ nhà?** Không nên kỳ vọng; IP có thể đại diện VPN/proxy/ISP và dữ liệu vị trí chỉ là ước lượng.

**Nếu location không dùng cho một action, dịch vụ GeoIP lỗi có cần chặn mọi request?** Không nhất thiết. Chỉ các thuộc tính **bắt buộc theo policy** mới phải chặn khi không xác minh được; cần thiết kế lỗi phụ thuộc rõ ràng.

**Step-up required có nghĩa đã được PERMIT?** Không. Phải hoàn tất xác minh, đánh giá lại và chỉ thực thi sau PERMIT cuối cùng.

## 21. Checklist áp dụng địa điểm truy cập

- [ ] Mô tả rõ mục đích sử dụng location theo từng action, không coi là quyền độc lập.
- [ ] Phân biệt **IP đã xác định**, GeoIP, corporate network, VPN gateway, GPS và device posture.
- [ ] Xác định nguồn tin cậy, độ mới và trạng thái `UNKNOWN` của từng thuộc tính.
- [ ] Không tin `Forwarded`/`X-Forwarded-For` hoặc trường location trong body do client tự gửi.
- [ ] Cấu hình trusted proxy/edge, chống bypass backend; hỗ trợ IPv4/IPv6 và parser CIDR đúng.
- [ ] Không nhầm GeoIP ước lượng với vị trí vật lý hoặc bằng chứng tuân thủ pháp lý.
- [ ] RBAC, membership và resource tenant được kiểm tra trước khi dùng tín hiệu vị trí cấp action.
- [ ] ACL/object-level và thuộc tính ABAC như owner/classification/status vẫn bắt buộc khi policy yêu cầu.
- [ ] Action nhạy cảm có mạng/thiết bị/MFA và thời hạn phù hợp; không dùng MFA để thay thế điều kiện mạng chưa thỏa.
- [ ] Không có dữ kiện location bắt buộc thì **không PERMIT**; lỗi PIP/PDP không fail-open.
- [ ] Step-up là trạng thái chưa cấp quyền; PEP chỉ thực thi sau khi đánh giá lại thành PERMIT.
- [ ] Phân biệt quyền tạo job, quyền worker thực thi và quyền tải file xuất.
- [ ] Cache PERMIT có phạm vi context hoặc bỏ cache cho action nhạy cảm; có cơ chế thu hồi.
- [ ] Audit quyết định, nguồn/độ mới location và enforcement outcome ở mức cần thiết.
- [ ] Hạn chế lưu dữ liệu vị trí chi tiết; bảo vệ log, retention và quyền truy cập theo tenant.
- [ ] Kiểm thử giả header, VPN/proxy, mobile/IPv6, geolocation missing, tenant/object, MFA cũ, đổi mạng, worker và API phụ.
- [ ] Có quy trình xử lý ngoại lệ được phê duyệt cho người dùng công tác hợp lệ, không tạo backdoor mở quyền.

**Điểm ghi nhớ:** **Địa điểm truy cập là một tín hiệu ngữ cảnh, không phải bằng chứng danh tính hoặc giấy phép truy cập.** Context-aware authorization an toàn khi xác định đúng nguồn và giới hạn của tín hiệu vị trí, kết hợp nó với RBAC/ABAC, đối tượng và tenant, đánh giá ở server với **deny by default**, và thực thi/kiểm thử cả những trường hợp địa điểm không chắc chắn, mạng thay đổi và quyền bị thu hồi.
