# Phát hiện dữ liệu bị truy cập sai

> **Chương:** Sự cố và vi phạm dữ liệu  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu; áp dụng Privacy by Design trong chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **truy cập dữ liệu sai** là gì và phân biệt hành vi bất thường, truy cập trái phép, sử dụng sai mục đích, sự cố an ninh và **vi phạm dữ liệu cá nhân**.
2. Xác định các điểm cần quan sát trong API, cơ sở dữ liệu, kho đối tượng, môi trường cloud, ứng dụng SaaS và quy trình xuất dữ liệu.
3. Thiết kế **audit log có cấu trúc** đủ điều tra nhưng không đưa thêm dữ liệu cá nhân, mật khẩu hoặc token vào log.
4. Áp dụng kết hợp **phát hiện vi phạm chính sách**, **quy tắc theo ngữ cảnh**, **phân tích hành vi bất thường** và **tương quan nhiều nguồn**.
5. Phân loại cảnh báo dựa trên dấu vết kỹ thuật, ước lượng phạm vi tác động và thực hiện những bước ứng phó đầu tiên có thể kiểm chứng.
6. Xây dựng ca kiểm thử, chỉ số phát hiện, quy trình cải tiến và trách nhiệm vận hành theo Privacy by Design.

## 2. “Dữ liệu bị truy cập sai” là gì?

**Truy cập sai** là việc một chủ thể tiếp cận, xem, truy vấn, tải, chia sẻ hoặc sử dụng dữ liệu **ngoài phạm vi được cho phép hoặc ngoài mục đích xử lý hợp lệ** trong bối cảnh cụ thể. Chủ thể có thể là người dùng, nhân viên nội bộ, ứng dụng, service account, đối tác, tác vụ tự động hoặc kẻ tấn công.

Không phải tất cả hành vi “lạ” đều trái phép: nhân viên trực sự cố có thể truy cập nhiều bản ghi trong một khoảng ngắn theo quy trình được phê duyệt. Ngược lại, một nhân viên có quyền đọc dữ liệu để hỗ trợ khách hàng vẫn có thể **dùng quyền đúng kỹ thuật nhưng sai mục đích** nếu mở hồ sơ không liên quan đến công việc.

| Khái niệm | Bản chất | Ví dụ |
|---|---|---|
| **Sự kiện truy cập** (*access event*) | Dấu vết của một hành động với dữ liệu | Service A đọc 1 hồ sơ qua API lúc 10:15 |
| **Bất thường** (*anomaly*) | Khác mức hành vi thông thường; chưa kết luận vi phạm | Một nhân viên tải nhiều tài liệu hơn mức trung bình |
| **Vi phạm chính sách truy cập** | Hành động không đáp ứng quyền/điều kiện đã định | Caller của tenant A yêu cầu dữ liệu của tenant B |
| **Sử dụng sai mục đích** | Quyền kỹ thuật có thể tồn tại nhưng lý do xử lý không hợp lệ | Xem địa chỉ khách hàng để phục vụ marketing khi chỉ được dùng để giao hàng |
| **Sự cố an ninh** | Sự kiện ảnh hưởng hoặc đe dọa tới an toàn hệ thống/dữ liệu | Tài khoản nhân viên bị chiếm quyền và truy vấn hồ sơ |
| **Vi phạm dữ liệu cá nhân** (*personal data breach*) | Sự cố làm mất an toàn dữ liệu cá nhân, có thể liên quan đến truy cập/tiết lộ trái phép, mất hoặc thay đổi dữ liệu, tùy định nghĩa pháp luật áp dụng | Kho lưu không giới hạn quyền khiến người ngoài đọc dữ liệu cá nhân |

**Điểm quan trọng:** chỉ thấy yêu cầu `403 Forbidden` không chứng minh dữ liệu đã lộ, vì hệ thống có thể đã chặn thành công. Ngược lại, một yêu cầu `200 OK` cũng không chứng minh truy cập hợp lệ: chính API có thể có lỗi kiểm tra quyền, tài khoản có thể bị chiếm hoặc mục đích sử dụng có thể sai.

**Truy cập không cần tải dữ liệu ra ngoài vẫn có thể là sự cố bảo mật hoặc riêng tư.** Cần đánh giá việc ai đã có khả năng xem dữ liệu, hành động thực tế và phạm vi dữ liệu bị ảnh hưởng; không chỉ tìm dấu hiệu exfiltration.

## 3. Bối cảnh Privacy by Design: phát hiện phải gắn với mục đích

Việc phát hiện truy cập sai là một phần của quản trị quyền riêng tư xuyên suốt vòng đời dữ liệu:

- **Xác định mục đích:** biết dữ liệu được phép dùng để làm gì giúp nhận ra hành vi lệch mục đích.
- **Giảm thu thập và chia sẻ:** ít bản sao và ít bên nhận hơn giúp thu hẹp bề mặt truy cập sai.
- **Thông báo minh bạch và quyền chủ thể:** yêu cầu dữ liệu được xử lý đúng theo kỳ vọng và điều kiện áp dụng; phát hiện vi phạm giúp xác định khi nào cần xem xét việc thông báo và xử lý quyền.
- **Mã hóa, giả danh hóa và che giấu:** giảm hậu quả khi dữ liệu bị truy cập không phù hợp, nhưng không thay thế kiểm soát quyền hoặc phát hiện.
- **Lưu giữ và xóa:** dữ liệu hết hạn vẫn còn trong kho, cache hoặc bản xuất tạo cơ hội truy cập sai và làm tăng phạm vi sự cố.
- **Đánh giá tác động quyền riêng tư:** nhận diện trước các kịch bản lạm dụng và đặt mục tiêu giám sát phù hợp với mức rủi ro.

Một chỉ số như “số lượt tải dữ liệu” chỉ có ý nghĩa khi đặt cạnh **vai trò, tác vụ nghiệp vụ, chủ thể dữ liệu, loại dữ liệu, người nhận và thời điểm**. Vì vậy, nhóm bảo mật cần phối hợp với chủ dữ liệu, đội ứng dụng, privacy, pháp chế và vận hành.

## 4. Phân tích mô hình đe dọa trước khi viết cảnh báo

Các câu hỏi tối thiểu:

1. **Tài sản nào cần bảo vệ?** Hồ sơ khách hàng, dữ liệu sức khỏe, lịch sử thanh toán, tài liệu nhân sự, bản ghi trẻ em, dữ liệu định danh, dữ liệu nhạy cảm khác.
2. **Ai có thể truy cập?** Người dùng cuối, nhân viên hỗ trợ, quản trị, nhà thầu, đối tác, tài khoản máy, hệ thống sao lưu.
3. **Quyền hợp lệ là gì?** Phạm vi tenant, vai trò, quyền đối tượng, mục đích, thời gian, phiên được phê duyệt, quan hệ với hồ sơ.
4. **Đường đi nào tới dữ liệu?** API, truy vấn trực tiếp DB, SQL console, kho đối tượng, file export, log, data warehouse, công cụ BI, sao lưu, SaaS.
5. **Truy cập sai có thể biểu hiện thế nào?** Đọc hồ sơ khác tenant, xem nhiều hồ sơ không liên quan, xuất toàn bộ dataset, chia sẻ công khai file, dùng credential cũ.
6. **Khả năng phát hiện đang có gì?** Log được bật ở lớp nào, có ID nguồn và đích để đối chiếu không, dữ liệu có bị ẩn hoàn toàn trong lớp mã hóa không?
7. **Tín hiệu nào có thể gây hiểu nhầm?** Tác vụ migration, trực xử lý sự cố, khách hàng lớn, lịch chạy batch, proxy/VPN, dịch vụ tích hợp có mức sử dụng dao động.

Ví dụ, yêu cầu `GET /accounts/{accountId}/statements` cần kiểm tra **quyền theo đối tượng**. Nếu chỉ log “người dùng đã xác thực” mà không log kết quả quyết định quyền, tổ chức rất khó xác định liệu một lần trả `200` cho accountId khác có hợp lệ hay không.

## 5. Những vị trí cần thu thập bằng chứng

### 5.1. Bản đồ điểm quan sát

| Lớp hệ thống | Dấu vết hữu ích | Hạn chế cần chú ý |
|---|---|---|
| **Ứng dụng/API** | Caller đã xác thực, hành động, object/tenant, kết quả kiểm tra quyền, request ID, purpose và số bản ghi trả về | API có thể không thấy truy cập DB trực tiếp |
| **Identity/IAM** | Đăng nhập, MFA, token/role, thay đổi quyền, cấp credential, truy cập từ thiết bị lạ | Đăng nhập thành công không xác minh mọi lần đọc dữ liệu hợp lệ |
| **API gateway / WAF** | Route, IP/ASN, user agent, tốc độ, mã HTTP, xu hướng dò ID | Không nên log token, query string chứa PII; khó hiểu mục đích nghiệp vụ |
| **Database audit** | Principal, câu lệnh hoặc dạng truy vấn đã chuẩn hóa, đối tượng bảng, số hàng, thời gian | Query log có thể chứa literal nhạy cảm; không phải DB nào cũng có audit ở mức hàng |
| **Object storage** | Get/Put/List, đối tượng, bucket, principal, thay đổi ACL, public access, batch download | Phải bật đúng loại log; dữ liệu truy cập có thể ở nhiều dự án/tài khoản |
| **Data lake/warehouse/BI** | Query job, download, dashboard export, bảng nhạy cảm, người chia sẻ | Kết quả export có thể ra khỏi hệ thống theo dõi nguồn |
| **SaaS và công cụ nội bộ** | Tìm kiếm, xem tài liệu, tải file, chia sẻ link, quyền guest, hoạt động quản trị | Khả năng audit và độ trễ khác nhau theo sản phẩm/gói |
| **Endpoint / DLP / egress** | Sao chép file, upload ra miền khác, thiết bị ngoại vi, khối lượng truyền | Không phải mọi truy cập sai đều kéo theo truyền dữ liệu |
| **Tác vụ nền / CI/CD** | Service account dùng dữ liệu, job mới, thay đổi secrets và schedule | Một lượng truy cập lớn có thể là batch được phê duyệt |

**Không chỉ quan sát yêu cầu bị từ chối.** Một **lần đọc thành công do policy sai** hoặc **thực thi bởi tài khoản đặc quyền** có thể nghiêm trọng hơn nhiều lần thử bị chặn.

### 5.2. Dữ liệu tối thiểu để điều tra một access event

Sơ đồ sự kiện khái niệm:

```json
{
  "event_type": "data_access",
  "occurred_at": "2026-11-30T03:45:00Z",
  "event_id": "evt_demo_104",
  "request_id": "req_demo_428",
  "actor_id": "principal_27",
  "actor_type": "employee",
  "actor_role": "support_agent",
  "tenant_id": "tenant_4",
  "resource_type": "customer_profile",
  "resource_reference": "profile_ref_813",
  "resource_classification": "personal",
  "action": "read",
  "purpose_id": "customer_support",
  "business_context_ref": "ticket_ref_72",
  "policy_decision": "allow",
  "outcome": "success",
  "records_returned": 1,
  "source_channel": "support_portal",
  "source_network_ref": "net_ref_5"
}
```

Đây là **dữ liệu minh họa**, không chứa token hay thông tin người thật. `actor_id`, `resource_reference`, `request_id` và `business_context_ref` là mã phục vụ tương quan; nếu liên kết được về cá nhân thì vẫn phải được quản lý như dữ liệu có khả năng nhận dạng. Khi không cần truy ngược, nên dùng số liệu gộp hoặc mã ít khả năng liên kết hơn.

Trường nên quan tâm:

- **Ai:** định danh principal đã được xác thực, loại principal, vai trò, trạng thái tài khoản; không tin một username do caller tự khai.
- **Đã làm gì:** đọc, tìm kiếm, liệt kê, xuất, chia sẻ, thay đổi quyền; phân biệt thử truy cập và truy cập thành công.
- **Với dữ liệu nào:** loại và phân loại nhạy cảm, tham chiếu đối tượng hoặc tập đối tượng, tenant và số lượng; tránh ghi nguyên nội dung.
- **Vì mục đích gì:** purpose đã được kiểm tra và tham chiếu quy trình đáng tin; không coi header `X-Purpose` tự khai là chứng cứ đủ.
- **Ở đâu và lúc nào:** thời gian UTC, kênh, vùng hệ thống, nguồn mạng/thiết bị được chuẩn hóa khi cần.
- **Kết quả gì:** `allow/deny`, `success/failure`, lượng dữ liệu trả về và mã chính sách đã dùng.
- **Liên kết điều tra:** `event_id`, `request_id`, `trace_id`, phiên bản policy, tương quan với sự kiện IAM và hoạt động xuất.

### 5.3. Log đúng giúp giảm rủi ro mới

Không ghi password, cookie phiên, access token, refresh token, dữ liệu thẻ, nội dung hồ sơ hoặc request/response body nếu không thực sự cần cho mục đích bảo mật được phê duyệt.

Audit log có thể chứa dữ liệu cá nhân vì ghi lại nhân viên nào truy cập hồ sơ nào. Do đó:

1. Giới hạn người xem, phân tách quyền điều tra và quyền quản trị nguồn log.
2. Mã hóa khi truyền/lưu, dùng cơ chế bảo vệ tính toàn vẹn và lịch sử thay đổi.
3. Giới hạn thời hạn lưu theo nhu cầu, chính sách và yêu cầu áp dụng.
4. Giảm dữ liệu chi tiết đưa vào dashboard hoặc cảnh báo gửi chat/email.
5. Giới hạn truy vấn theo nhu cầu, theo dõi người đã mở log.
6. Thiết kế cơ chế yêu cầu truy cập/xóa dữ liệu log có xét ngoại lệ hợp lệ cho điều tra hoặc nghĩa vụ lưu giữ.

Một hệ thống “giám sát để bảo vệ riêng tư” sẽ phản tác dụng nếu **chép toàn bộ dữ liệu cá nhân vào log chỉ để dễ điều tra**.

## 6. Phát hiện truy cập sai bằng quy tắc

Quy tắc là phương án hiệu quả khi có những điều kiện **không bao giờ được phép** hoặc **phải có bằng chứng phê duyệt rõ ràng**.

### 6.1. Những quy tắc có độ tin cậy cao

| Dấu hiệu | Quy tắc minh họa | Cần xác nhận |
|---|---|---|
| **Đọc khác tenant** | Principal tenant A đọc thành công resource tenant B khi không có quan hệ chia sẻ hợp lệ | Bối cảnh multi-tenant, các ngoại lệ hỗ trợ được phê duyệt |
| **Truy cập sau thu hồi quyền** | Principal bị khóa vẫn đọc thành công dữ liệu | Trễ đồng bộ IAM, session/token cũ, mốc thay đổi quyền |
| **Truy cập qua API không được cấp** | Service account chỉ dành shipping đọc bảng nhạy cảm khác mục đích | Quyền, danh sách API và luồng nghiệp vụ |
| **Đọc không có hồ sơ nghiệp vụ** | Support xem hồ sơ mà không có ticket/giao dịch được giao và không có ngoại lệ | Mô hình ticket, tình huống trực khẩn cấp |
| **Tải bản xuất ngoài chính sách** | Principal tải dữ liệu nhạy cảm dù export chưa được phê duyệt | Có quy trình break-glass hợp lệ không |
| **Mở quyền công khai** | Bucket chứa dữ liệu cá nhân đổi ACL sang public hoặc tạo link chia sẻ toàn tổ chức | Cơ chế kiểm soát, hiệu lực thực tế, khả năng truy cập |
| **Truy cập sai mục đích** | Marketing lấy định danh từ dữ liệu xử lý đơn hàng khi điều kiện sử dụng không hợp lệ | Căn cứ, trạng thái lựa chọn, lịch sử chính sách |
| **Đọc bởi tài khoản đã rời tổ chức** | Credential còn hoạt động sau khi bị vô hiệu đáng lẽ phải chấm dứt | Đồng bộ định danh và phạm vi tài khoản máy |

Cần xác định trước điều kiện **deny tuyệt đối** và điều kiện **có ngoại lệ theo quy trình**, để cảnh báo không đánh đồng một lần truy cập khẩn cấp được duyệt với vi phạm.

### 6.2. Ví dụ phát hiện đọc thành công khác tenant

Giả sử bảng audit có các trường `actor_tenant_id`, `resource_tenant_id`, `outcome`, `action` và `cross_tenant_grant_id`. Một truy vấn SQL dạng PostgreSQL:

```sql
SELECT
    event_id,
    occurred_at,
    actor_id,
    resource_reference,
    actor_tenant_id,
    resource_tenant_id,
    request_id
FROM access_audit
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '15 minutes'
  AND action = 'read'
  AND outcome = 'success'
  AND actor_tenant_id IS DISTINCT FROM resource_tenant_id
  AND cross_tenant_grant_id IS NULL;
```

**Giải thích:** điều kiện này tìm sự kiện đã đọc thành công mà principal thuộc tenant khác với tài nguyên và không ghi nhận grant cho phép chia sẻ. Đây là **tín hiệu cần điều tra**, không mặc nhiên là bằng chứng cuối cùng: dữ liệu audit có thể thiếu grant vì lỗi ghi log, tài khoản quản trị có quyền điều phối hoặc một cơ chế ủy quyền khác chưa được biểu diễn.

**Quan trọng:** để phát hiện lỗi authorization thực sự, việc xác định `actor_tenant_id`, `resource_tenant_id` và grant phải lấy từ **nguồn dữ liệu đáng tin tại thời điểm xử lý**, không phải từ trường do request tự gửi. Đồng thời, API phải **ngăn quyền sai khi thực thi**, không chờ cảnh báo sau khi dữ liệu đã trả về.

### 6.3. Rule không thay thế phân quyền

Một hệ thống đã có RBAC, ABAC hoặc ReBAC vẫn cần giám sát vì:

- Luồng nghiệp vụ mới có thể thiếu kiểm tra quyền.
- Policy cấu hình sai hoặc quá rộng.
- Tài khoản được cấp quyền hợp lệ bị chiếm đoạt.
- Người có quyền đọc sử dụng sai mục đích.
- Bản xuất và bản sao được tạo ra ngoài API kiểm soát.

**Nguyên tắc:** *prevent before detect*: kiểm tra quyền ngay tại điểm truy cập, sau đó quan sát hành vi thành công, thất bại và thay đổi chính sách để phát hiện điểm mù.

## 7. Phát hiện bất thường theo hành vi

Nhiều sự cố không vi phạm một điều kiện đơn lẻ. Ví dụ, nhân viên hỗ trợ có quyền đọc hồ sơ đúng role nhưng đột nhiên mở hàng nghìn hồ sơ không liên quan.

Những tín hiệu cần xem xét:

- **Khối lượng:** số bản ghi đọc, số khách hàng khác nhau, số file tải, số byte xuất tăng bất thường.
- **Tần suất:** hàng trăm yêu cầu trong vài phút, quét ID liên tiếp, nhiều lỗi `403/404` rồi đột ngột thành công.
- **Thời điểm:** ngoài ca trực hoặc lịch batch đã định; dùng múi giờ và lịch thực tế.
- **Thiết bị, mạng, vùng:** đăng nhập từ môi trường mới, phiên song song bất thường, thay đổi mạng liên tiếp.
- **Độ nhạy:** chuyển từ dữ liệu vận hành thông thường sang hồ sơ nhạy cảm.
- **Hành trình:** tìm kiếm rộng → mở nhiều hồ sơ → export CSV → tạo chia sẻ ngoài tổ chức.
- **Thay đổi quyền:** cấp vai trò cao ngay trước truy vấn số lượng lớn.
- **Khoảng cách mục đích:** hỗ trợ đọc dữ liệu người không có ticket, analytics xuất dữ liệu cá nhân mức bản ghi không cần thiết.

### 7.1. Baseline phải theo nhóm ngang hàng

Một ngưỡng cố định như “100 lần đọc/giờ là xấu” thường tạo nhiều cảnh báo sai. Khối lượng bình thường phụ thuộc:

- Vai trò hỗ trợ, analyst, nhân viên vận hành hay service account.
- Ca trực, ngày trong tuần, mùa vụ và chiến dịch lớn.
- Số lượng khách hàng/đơn hàng được giao.
- Cấu hình hệ thống và batching/pagination.
- Hành động `read`, `search`, `download` hay `export`.
- Tài nguyên thuộc loại thường hay đặc biệt nhạy cảm.

Một nhân viên hỗ trợ xử lý chiến dịch hoàn tiền có thể đọc nhiều hồ sơ hợp lệ. Một nhân viên tài chính chỉ đọc **một** hồ sơ sức khỏe ngoài phạm vi cũng có thể cần xem xét nghiêm trọng hơn.

### 7.2. Truy vấn phát hiện khối lượng bất thường

Ví dụ minh họa trên PostgreSQL: đếm số tài nguyên khác nhau được đọc bởi từng actor trong 15 phút gần nhất.

```sql
SELECT
    actor_id,
    COUNT(*) AS successful_reads,
    COUNT(DISTINCT resource_reference) AS distinct_resources
FROM access_audit
WHERE occurred_at >= CURRENT_TIMESTAMP - INTERVAL '15 minutes'
  AND action = 'read'
  AND outcome = 'success'
  AND resource_classification IN ('personal', 'sensitive_personal')
GROUP BY actor_id
HAVING COUNT(DISTINCT resource_reference) >= 100
ORDER BY distinct_resources DESC;
```

Ngưỡng **100** chỉ là ví dụ để minh họa cú pháp. Cần hiệu chỉnh từ dữ liệu thật, phân nhóm vai trò, loại nhiệm vụ, kỳ vọng theo thời gian và độ nhạy; service tự động có thể cần cách đánh giá khác nhân viên.

**Không nên đưa danh sách đầy đủ hồ sơ vào cảnh báo gửi chat.** Cảnh báo có thể chỉ mang actor, tổng số, loại dữ liệu, độ lệch và đường dẫn tới công cụ điều tra phân quyền, trong khi danh sách object chi tiết được giữ ở kho audit bảo vệ.

### 7.3. Các tín hiệu dễ gây kết luận sai

- **IP mới** có thể do VPN, proxy hoặc mạng di động.
- **Vị trí địa lý “bất khả thi”** có thể do geolocation không chính xác, dịch vụ đám mây hoặc chuyển vùng.
- **Đọc hàng loạt** có thể là job kiểm kê, migration hay yêu cầu dữ liệu hợp lệ.
- **Truy cập ngoài giờ** có thể là trực sự cố, nhóm làm việc khác múi giờ.
- **Dữ liệu xuất lớn** có thể là bản dữ liệu đã ẩn danh cho báo cáo.

Không nên coi các tín hiệu này riêng lẻ là bằng chứng vi phạm. Hãy kết hợp **danh tính, mục đích, phê duyệt, dữ liệu, độ nhạy và dấu vết thực tế**.

## 8. Tương quan nhiều nguồn để dựng chuỗi truy cập

Một cảnh báo có giá trị hơn khi các mảnh bằng chứng tạo thành **chuỗi sự kiện nhất quán**.

Ví dụ:

1. IAM ghi nhận đăng nhập bất thường bằng tài khoản nhân viên.
2. Hệ thống quản trị ghi nhận cấp một quyền đọc dữ liệu rộng hơn.
3. API audit cho thấy hàng nghìn hồ sơ nhạy cảm được đọc thành công.
4. Warehouse ghi nhận tạo export mới.
5. Công cụ chia sẻ ghi nhận một link có phạm vi ngoài tổ chức.

Chuỗi này không tự động chứng minh dữ liệu đã bị rò ra ngoài, nhưng nó ưu tiên điều tra hơn một cảnh báo “IP mới” đơn lẻ.

### 8.1. Pipeline phát hiện tham khảo

```mermaid
flowchart TD
    A["API / DB / Object Storage / SaaS / IAM"] --> B["Thu thập audit tối thiểu có bảo vệ"]
    B --> C["Chuẩn hóa thời gian, actor, resource, action, outcome"]
    C --> D["Đối chiếu role, tenant, purpose, phê duyệt và dữ liệu nhạy cảm"]
    D --> E["Quy tắc vi phạm chính sách"]
    D --> F["Phân tích hành vi, khối lượng, trình tự"]
    E --> G["Tương quan và chấm mức ưu tiên"]
    F --> G
    G --> H["Cảnh báo có tham chiếu bằng chứng"]
    H --> I["Triage / điều tra / ứng phó"]
    I --> J["Kết luận, xử lý quyền riêng tư, cải tiến quy tắc"]
```

**Giới hạn của pipeline:** không nguồn log nào luôn bao phủ mọi đường truy cập. Nếu đội BI có kết nối DB trực tiếp nhưng hệ thống chỉ thu API log, chuỗi sẽ thiếu đoạn quan trọng. Phải kiểm kê và xác minh các **đường đọc thực tế** cùng quyền truy cập của công cụ quản trị.

### 8.2. Chỉ số tương quan nên bảo vệ riêng tư

Thay vì đính kèm bản sao dữ liệu người bị ảnh hưởng vào cảnh báo, có thể dùng:

```json
{
  "alert_type": "unexpected_bulk_sensitive_access",
  "alert_id": "alert_demo_18",
  "principal_ref": "principal_27",
  "window_minutes": 15,
  "successful_read_count": 482,
  "unique_resource_count": 451,
  "resource_classification": "sensitive_personal",
  "policy_exception_found": false,
  "linked_events": ["evt_demo_104", "evt_demo_105"],
  "priority": "needs_review"
}
```

Thông tin đủ để đưa người điều tra tới kho audit có quyền; không cần đưa tên, email hoặc tài liệu chi tiết vào trang cảnh báo.

## 9. Phát hiện sử dụng sai mục đích: khó hơn kiểm tra quyền kỹ thuật

RBAC có thể cho nhân viên hỗ trợ quyền `customer.profile.read`, nhưng không nói liệu họ đang đọc hồ sơ để **xử lý ticket được giao** hay tò mò ngoài công việc.

### 9.1. Thiết kế liên kết với bối cảnh nghiệp vụ

Để phát hiện lệch mục đích, cần liên kết sự kiện truy cập với:

- Ticket, yêu cầu dịch vụ, giao dịch, chiến dịch hoặc tác vụ có thật.
- Quan hệ phân công: nhân viên/đội nào được giao xử lý hồ sơ.
- Thời điểm, hiệu lực và phạm vi của căn cứ xử lý hoặc ngoại lệ.
- Trạng thái lựa chọn của chủ thể dữ liệu khi mục đích phụ thuộc lựa chọn.
- Chính sách tách nhiệm vụ và điều kiện truy cập khẩn cấp (*break-glass*).

**Ví dụ:**

- `Support` đọc hồ sơ `C123`.
- Hệ thống kiểm tra không có ticket đang hoạt động nào cho `C123` được giao cho nhân viên đó.
- Không có phiên hỗ trợ có xác thực hoặc ngoại lệ được phê duyệt.
- Đây là tín hiệu **sai bối cảnh nghiệp vụ** cần điều tra dù database query thành công và role vẫn hợp lệ.

### 9.2. Break-glass phải có trách nhiệm giải trình

Một số hệ thống y tế hoặc vận hành quan trọng cần quyền truy cập khẩn cấp. Thiết kế có thể cho phép một luồng break-glass đã kiểm soát, nhưng cần:

1. Nhân viên xác thực mạnh và chọn lý do phù hợp.
2. Ghi phạm vi đối tượng, thời gian, điều kiện, người phê duyệt khi thích hợp.
3. Cấp quyền ngắn hạn, ít quyền nhất có thể.
4. Audit mọi truy cập trong phiên khẩn cấp.
5. Rà soát hậu kiểm độc lập, đặc biệt với dữ liệu nhạy cảm.

Nếu mọi tài khoản có thể tự chọn `purpose=emergency` và đọc bất kỳ hồ sơ nào, quyền khẩn cấp biến thành đường vòng qua chính sách. **Một reason string tự khai không phải bằng chứng đủ**.

## 10. Triage: từ tín hiệu đến kết luận có bằng chứng

Khi cảnh báo đến, người điều tra nên đặt câu hỏi theo thứ tự nhằm **giảm thời gian phản ứng nhưng tránh kết luận vội**.

### 10.1. Quy trình triage

```mermaid
flowchart TD
    A["Có tín hiệu truy cập sai"] --> B["Xác minh sự kiện thật và log đáng tin"]
    B --> C{"Truy cập có thành công?"}
    C -- "Không, đã bị chặn" --> D["Đánh giá hành vi thử truy cập, tần suất và lỗ hổng"]
    C -- "Có hoặc chưa rõ" --> E["Kiểm tra danh tính, quyền, mục đích và phê duyệt"]
    E --> F{"Có căn cứ và bối cảnh hợp lệ?"}
    F -- "Có" --> G["Ghi kết luận, xử lý false positive và hiệu chỉnh rule"]
    F -- "Không hoặc nghi ngờ" --> H["Cô lập/thu hồi quyền phù hợp và bảo toàn bằng chứng"]
    D --> H
    H --> I["Xác định dữ liệu, thời gian, người nhận và mức ảnh hưởng"]
    I --> J["Phối hợp security, privacy, pháp lý, chủ dữ liệu"]
    J --> K["Ra quyết định ứng phó, thông báo khi áp dụng, khắc phục"]
    K --> L["Hậu kiểm, cập nhật chính sách và khả năng phát hiện"]
```

**Lưu ý:** nhánh “đã bị chặn” không luôn yêu cầu cô lập tài khoản. Cần cân nhắc mức độ rủi ro, hành vi, tác động và quy trình ứng phó; sơ đồ thể hiện hướng xem xét, không phải lệnh tự động cho mọi cảnh báo. Khi có bằng chứng tài khoản bị chiếm hoặc đang xuất dữ liệu, có thể phải hành động nhanh trước khi triage đầy đủ.

### 10.2. Sáu câu hỏi bắt buộc

1. **Truy cập thật đã diễn ra chưa?** Phân biệt attempt, allow, dữ liệu được đọc/trả về, export đã tạo và dữ liệu đã ra ngoài.
2. **Ai thực hiện?** Actor đã xác thực, tài khoản có bị chia sẻ/chiếm, có service account, token hoặc automation liên quan?
3. **Dữ liệu nào?** Loại dữ liệu, độ nhạy, số đối tượng có khả năng bị ảnh hưởng, thuộc nhóm chủ thể nào?
4. **Phạm vi nào?** Bắt đầu/kết thúc, số lần, hệ thống, tenant, bản sao, đối tác và nơi xuất.
5. **Có căn cứ hợp lệ không?** Vai trò, nhiệm vụ được giao, policy, ngoại lệ có hiệu lực, mục đích, điều kiện chia sẻ.
6. **Cần làm gì ngay?** Thu hồi token, khóa quyền, tắt chia sẻ công khai, cô lập hệ thống, bảo toàn log, báo đầu mối liên quan.

**Ước lượng phạm vi khác với số lượng đã xác nhận.** Một câu lệnh quét 1 triệu bản ghi chưa có nghĩa 1 triệu người đã bị lộ; ngược lại, việc tải 20 file có thể chứa dữ liệu của hàng nghìn người. Báo cáo phải tách **đã xác minh, có khả năng, chưa biết**.

### 10.3. Mức ưu tiên dựa trên tác động và độ tin cậy

| Tín hiệu | Ưu tiên đánh giá ban đầu | Lý do |
|---|---|---|
| Nhiều yêu cầu sai quyền nhưng bị chặn | Tùy bối cảnh | Có thể là quét ID/lỗ hổng, nhưng chưa thấy dữ liệu được trả |
| Đọc thành công khác tenant do thiếu kiểm tra quyền | Cao | Vi phạm ranh giới đối tượng; cần xác định phạm vi ngay |
| Tài khoản đặc quyền tải dữ liệu nhạy cảm rất lớn | Cao nếu không có kế hoạch/phê duyệt | Có thể là thao tác hợp lệ hoặc sự cố nặng; cần xác minh khẩn |
| Nhân viên đọc vài hồ sơ không có ticket | Cần điều tra | Khối lượng ít không loại trừ sử dụng sai mục đích |
| Bucket chứa dữ liệu cá nhân bị chia sẻ công khai | Cao, tùy khả năng truy cập thực tế | Cần đóng đường truy cập và đánh giá log lưu trữ |
| Cảnh báo IP mới nhưng hành vi bình thường | Thường thấp hơn | Nhiều nguyên nhân hợp lệ; cần các tín hiệu bổ sung |

Mức ưu tiên cuối cùng còn phụ thuộc đặc tính dữ liệu, số người, khả năng truy cập, bằng chứng exfiltration, nghĩa vụ, mức thiệt hại có thể xảy ra và tốc độ khắc phục.

## 11. Ứng phó ban đầu và bảo toàn bằng chứng

Một quy trình phát hiện tốt phải kết nối với **hành động có chủ sở hữu**. Nếu không, cảnh báo chỉ là số liệu trên dashboard.

### 11.1. Các biện pháp khống chế thường gặp

- Thu hồi phiên/credential, yêu cầu xác thực lại hoặc cô lập principal đáng ngờ theo quy trình.
- Gỡ quyền chia sẻ công khai, hạn chế IAM, tắt API/export endpoint có lỗi, chặn đường truy cập sai.
- Tạm dừng batch export hoặc tích hợp đang phát tán dữ liệu.
- Khóa bản sao nhạy cảm trong data lake, dashboard hoặc thư mục chia sẻ ngoài ý muốn.
- Bật giám sát bổ sung ở đúng lớp liên quan, không mở rộng thu thập PII vô hạn.
- Thông báo đội sở hữu service, an ninh, quyền riêng tư và pháp lý theo chính sách phân loại sự cố.

Biện pháp khống chế phải tính đến hoạt động thiết yếu và khả năng làm mất bằng chứng. Ví dụ, xóa log nghi ngờ hoặc tự ý dọn database trước khi bảo toàn dấu vết có thể phá hỏng điều tra.

### 11.2. Bảo toàn và chuỗi bàn giao bằng chứng

Cần quản lý:

- Thời điểm phát hiện, người thu thập và nguồn chính xác.
- Phiên bản cấu hình, role/policy tại thời điểm sự kiện; tránh dùng policy hiện tại để suy ngược quá khứ.
- Bản log gốc/tập trích xuất có kiểm soát, kiểm tra tính toàn vẹn khi phù hợp.
- Thời gian đồng bộ UTC và chênh lệch đồng hồ giữa nguồn.
- Quyền truy cập tới chứng cứ, thời gian giữ và nhật ký ai đã xem/chuyển giao.
- Bản mô tả ngắn phân biệt **bằng chứng trực tiếp, giả thuyết và kết luận**.

Bảo vệ chứng cứ **không đồng nghĩa chia sẻ rộng toàn bộ dữ liệu cá nhân** trong sự cố. Nên lưu bằng chứng nhạy cảm ở kho giới hạn, chia sẻ báo cáo redaction hoặc số liệu gộp cho các bên chỉ cần tổng quan.

### 11.3. Nghĩa vụ liên quan vi phạm dữ liệu

Khi có khả năng xảy ra vi phạm dữ liệu cá nhân, đội ứng phó phải đánh giá **định nghĩa vi phạm, rủi ro đối với chủ thể dữ liệu và nghĩa vụ thông báo, lưu hồ sơ, phối hợp cơ quan/bên liên quan** theo pháp luật, hợp đồng và chính sách áp dụng.

Không dùng **một thời hạn thông báo cố định** cho mọi quốc gia, tổ chức và loại sự cố. Mốc thời gian tính theo thời điểm phát hiện/xác nhận và các điều kiện áp dụng có thể khác nhau. Đội an ninh cần cung cấp đủ bằng chứng để privacy/pháp lý ra quyết định, thay vì chờ “điều tra xong hoàn toàn” mới nêu nghi vấn.

## 12. Thiết kế detection engineering có thể kiểm chứng

Một quy tắc cảnh báo cần có **hồ sơ kiểm soát** chứ không chỉ câu truy vấn.

| Thành phần | Ví dụ nội dung phải có |
|---|---|
| **Tên quy tắc** | `successful_cross_tenant_read` |
| **Mục tiêu** | Phát hiện truy cập hồ sơ khác tenant không có grant hợp lệ |
| **Tài sản** | API đọc hồ sơ cá nhân |
| **Nguồn audit** | Application access audit, policy decision log, IAM |
| **Điều kiện** | `outcome=success`, actor tenant khác resource tenant, không có grant được kiểm tra |
| **Ngoại lệ** | Chỉ định rõ các workflow đã phê duyệt; có thời hạn và audit |
| **Mức ưu tiên** | Theo độ nhạy, số lượng và khả năng lộ thực tế |
| **Người nhận** | SOC, chủ service, đầu mối privacy khi đáp ứng tiêu chí |
| **Runbook** | Kiểm tra event, grant, trạng thái tài khoản, phạm vi, khống chế |
| **Test cases** | Đọc đúng tenant, đọc khác tenant bị chặn, được ủy quyền hợp lệ, lỗi thiếu audit |
| **Chỉ số** | Số tín hiệu, tỷ lệ đúng, thời gian phát hiện/triage, điểm mù nguồn log |
| **Chủ sở hữu** | Đội chịu trách nhiệm cập nhật theo thay đổi API, IAM và mục đích |

### 12.1. Quy tắc theo ngữ cảnh cần đủ dữ liệu để kiểm tra

Nếu không có `resource_tenant_id` trong audit, rất khó tìm lỗi khác tenant. Nếu không có `business_context_ref`, khó xác minh việc xem hồ sơ có ticket liên quan. Nếu không có `records_returned` hoặc dấu vết export, khó ước lượng phạm vi.

Nhưng mỗi trường thêm vào audit cũng có **chi phí quyền riêng tư**. Thiết kế phải đạt cân bằng: giữ những **tham chiếu tối thiểu có kiểm soát**, thay vì sao chép nội dung hoặc hồ sơ đầy đủ.

### 12.2. Quy tắc phải được rà soát khi hệ thống đổi

Mỗi lần thêm endpoint, vai trò, bên xử lý, loại dữ liệu, cơ chế đăng nhập hoặc workflow ngoại lệ, cần đánh giá:

1. Ranh giới quyền nào đã thay đổi?
2. Audit có còn thể hiện đúng actor, dữ liệu, mục đích và kết quả?
3. Mức khối lượng bình thường có thay đổi?
4. Có cần thêm/chỉnh sửa rule và test?
5. Dữ liệu log có thêm trường nhạy cảm không?
6. Thời hạn, quyền truy cập và trách nhiệm ứng phó có còn đúng?

## 13. Kiểm thử bằng dữ liệu giả và kịch bản thực tế

**Không dùng hồ sơ cá nhân thật hoặc credential hoạt động** để cố tạo dấu hiệu vi phạm trong môi trường sản xuất. Dùng dữ liệu giả, tài khoản và tenant thử, hoặc diễn tập được phê duyệt trong môi trường cô lập.

### 13.1. Ma trận kiểm thử đề xuất

| Kịch bản kiểm thử | Kỳ vọng từ hệ thống |
|---|---|
| Nhân viên đọc hồ sơ được giao đúng ticket | Cho phép và ghi audit tối thiểu; không báo sai mục đích |
| Cùng nhân viên thử đọc hồ sơ ngoài ticket | Bị chặn nếu policy yêu cầu; có audit và tín hiệu khi phù hợp |
| Người dùng tenant A đổi ID và đọc tenant B | API từ chối; nếu có dữ liệu trả thành công thì cảnh báo mức cao |
| Service account Shipping gọi endpoint Finance | Bị từ chối và ghi dấu vết theo scope/service identity |
| Tài khoản bị vô hiệu còn dùng token cũ | Máy chủ từ chối theo thiết kế; cảnh báo khi xuất hiện thành công trái chính sách |
| Job batch được phê duyệt đọc nhiều bản ghi | Không bị phân loại là vi phạm chỉ vì khối lượng; vẫn có audit |
| Một actor không có phê duyệt thực hiện export lớn | Cảnh báo có đủ ngữ cảnh, không gửi danh sách PII ra kênh chung |
| Bucket nhạy cảm chuyển sang chia sẻ công khai | Có tín hiệu từ thay đổi cấu hình và kiểm chứng khả năng truy cập |
| Audit pipeline dừng nhận dữ liệu từ một service | Có cảnh báo **mất telemetry**, không âm thầm coi là không có sự cố |
| Người quản trị chỉnh quyền rồi đọc dữ liệu | Tương quan được thay đổi quyền với hoạt động đọc và export |
| Một bản ghi nhạy cảm bị đọc ngoài mục đích | Có khả năng phát hiện dựa trên policy/ticket dù khối lượng nhỏ |
| Revoke quyền rồi khôi phục snapshot/backup cũ | Không tự phục hồi quyền hoặc dữ liệu sai phạm vi; có kiểm soát sau restore |

### 13.2. Kiểm thử tính đầy đủ và tính đúng của log

Đối chiếu một tác vụ với dấu vết mong đợi:

```text
Given:
  employee E được phân công ticket T cho khách hàng C1
  employee E không được phân công ticket nào cho khách hàng C2

When:
  E đọc hồ sơ C1 qua Support API
Then:
  access audit có actor E, resource C1, ticket T, policy=allow, outcome=success

When:
  E đọc hồ sơ C2 qua Support API
Then:
  API từ chối nếu không có ngoại lệ
  access audit có actor E, resource C2, policy=deny, outcome=failure
  nếu API trả dữ liệu trái policy: detector phát cảnh báo cần điều tra
```

Kiểm tra cả **đường thành công do lỗi**: thiết lập một phiên bản môi trường thử có kiểm tra quyền giả lập sai để xác nhận detector vẫn phát hiện `allow` bất hợp lệ. Không tạo lỗ hổng này ở môi trường sản xuất.

### 13.3. Kiểm thử khả năng đáp ứng

- **Độ trễ phát hiện:** từ thời điểm truy cập tới khi alert được tạo.
- **Độ trễ triage:** từ alert đến khi có người phụ trách.
- **Chất lượng cảnh báo:** tỷ lệ tín hiệu có đủ bằng chứng và có kết luận.
- **Tỷ lệ báo sai:** phân loại theo nguồn log, vai trò, rule và quy mô dữ liệu.
- **Độ bao phủ:** bao nhiêu đường đọc/export nhạy cảm có audit đáng tin.
- **Khả năng khống chế:** có thể thu hồi quyền/đóng chia sẻ thực sự trong quy trình không.
- **Phạm vi chứng cứ:** có tái tạo được thời gian, principal, đối tượng, kết quả mà không cần sao chép PII không.

Nếu detector “không có cảnh báo” vì một collector mất kết nối hoặc bị tắt, đó **không phải bằng chứng hệ thống an toàn**. Cần theo dõi heartbeat, độ trễ ingestion, khoảng trống sự kiện và thay đổi cấu hình audit.

## 14. Những thách thức vận hành thường bị bỏ sót

### 14.1. Service account và quyền máy

Tài khoản máy thường có khối lượng truy cập lớn và ít hành vi “giống người”, khiến các ngưỡng anomaly thông thường kém hiệu quả. Cần kiểm tra:

- Vai trò và scope đã cấp, kho dữ liệu được phép đọc.
- Service đã được triển khai ở đâu và có dùng đúng danh tính không.
- Thay đổi lịch batch, vị trí hệ thống, số lượng truy vấn.
- Credential được xoay/thu hồi ra sao và có dùng ngoài môi trường dự kiến không.
- Có event nào tự động xuất dữ liệu qua queue, storage hoặc đối tác không.

Nên dùng **service identity riêng và ít quyền** cho từng workload thay vì dùng một tài khoản admin chia sẻ giữa nhiều service. Phát hiện theo purpose và danh sách hành vi cho phép thường có giá trị hơn so sánh với trung bình của tất cả người dùng.

### 14.2. Admin, break-glass và DBA

Một quản trị viên có thể cần quyền cao để xử lý lỗi nhưng cũng tạo vùng rủi ro lớn. Nên dùng:

- Quyền được cấp có thời hạn, theo yêu cầu được duyệt.
- Session recording/audit phù hợp với yêu cầu riêng tư và chính sách lao động.
- Rà soát độc lập những truy vấn dữ liệu cá nhân nhạy cảm.
- Cảnh báo với export, share hoặc thay đổi logging không tương ứng nhiệm vụ.
- Phân tách quyền quản trị dữ liệu và quyền xóa/chỉnh sửa audit.

### 14.3. SaaS, nhà cung cấp và dữ liệu đi ra ngoài

Có thể phát sinh truy cập sai ở hệ thống ngoài tổ chức: link chia sẻ công khai, tài khoản đối tác bị lộ, phân quyền sai trong ứng dụng SaaS, hoặc bên xử lý dùng dữ liệu ngoài mục đích. Vì thế, hợp đồng và vận hành cần làm rõ:

- Bên nhận được phép làm gì, với dữ liệu nào.
- Audit và thông báo sự cố có khả dụng đến mức nào.
- Ai chịu trách nhiệm kiểm tra export, chia sẻ và xóa dữ liệu.
- Cách thu hồi quyền, đóng link, chấm dứt tích hợp.
- Cách xác minh giới hạn lưu và xử lý bản sao.

Nếu không có log trực tiếp từ nhà cung cấp, phải ghi **khoảng trống bằng chứng** và dùng cơ chế giám sát/điều khoản bổ sung phù hợp thay vì khẳng định đã bao phủ đầy đủ.

### 14.4. Khác biệt giữa phát hiện rò rỉ và phát hiện truy cập sai

DLP, giám sát egress và thống kê download có thể chỉ ra dữ liệu được đưa ra ngoài. Nhưng chúng có thể bỏ qua **việc xem dữ liệu trực tiếp trong UI** hoặc truy vấn nội bộ sai mục đích. Ngược lại, hệ thống audit quyền có thể thấy truy cập sai nhưng không biết bản tải xuống đã được chuyển tiếp tới đâu.

Hai nhóm kiểm soát bổ sung cho nhau: **ai được thấy dữ liệu** và **dữ liệu đã di chuyển tới đâu**.

## 15. Tình huống thực hành: truy cập hồ sơ không có nhiệm vụ hỗ trợ

**Bối cảnh:** một nền tảng dịch vụ có 100 nhân viên hỗ trợ. Mỗi người được cấp quyền xem hồ sơ khách hàng để giải quyết ticket. Một tài khoản đọc 260 hồ sơ trong 20 phút và export một file CSV. Hệ thống phát cảnh báo “đọc vượt ngưỡng”.

### 15.1. Không nên kết luận chỉ từ số lượng

Có ít nhất ba khả năng:

1. **Hợp lệ:** nhân viên được phân công xử lý sự cố diện rộng, có ticket nhóm và export được phê duyệt.
2. **Lạm dụng quyền:** nhân viên có tài khoản hợp lệ nhưng xem hồ sơ không có lý do nghiệp vụ.
3. **Chiếm đoạt tài khoản:** kẻ khác dùng credential/phiên của nhân viên để quét hồ sơ.

Điều tra cần ghép dấu vết IAM, phân công ticket, phiên truy cập, API audit, export, quyền chia sẻ và hành vi sau đó.

### 15.2. Quy trình xử lý hợp lý

**Bước 1:** Xác minh `260` là số *lượt đọc* hay số *hồ sơ khác nhau*; bao nhiêu lần đọc thành công; CSV chứa gì; file đã được tải/chia sẻ chưa.

**Bước 2:** Kiểm tra tài khoản, session, thiết bị, IAM changes và lịch ca trực. Không mặc định “IP lạ” = tài khoản bị chiếm.

**Bước 3:** Đối chiếu từng nhóm hồ sơ với ticket/chiến dịch hợp lệ, lịch sử phân công và ngoại lệ đã duyệt. Không cần đưa tên khách hàng vào kênh thông báo chung.

**Bước 4:** Nếu không có căn cứ hoặc nguy cơ đang tiếp diễn, thu hồi phiên/quyền export phù hợp, hạn chế file CSV và bảo toàn dấu vết có kiểm soát.

**Bước 5:** Xác định loại dữ liệu, số người có thể ảnh hưởng, khoảng thời gian và liệu bản CSV đã tới người nhận ngoài phạm vi. Tách số liệu đã chứng minh khỏi ước lượng.

**Bước 6:** Phối hợp với nhóm an ninh, privacy, pháp lý và chủ hệ thống để phân loại sự cố và quyết định biện pháp xử lý, thông báo khi áp dụng.

**Bước 7:** Khắc phục nguyên nhân: thêm kiểm tra ticket ở điểm đọc, làm rõ break-glass, giới hạn export, cải thiện rule và hậu kiểm quyền.

### 15.3. Vì sao phương án phát hiện tốt cần nhiều lớp?

Nếu chỉ có rate-limit, một tài khoản lạm dụng có thể đọc **ít nhưng rất nhạy cảm**. Nếu chỉ có kiểm tra ticket, một tài khoản bị chiếm có thể dùng ticket được phân công thật. Nếu chỉ có phát hiện IP mới, nhân viên đổi mạng dễ bị cảnh báo sai. Nếu chỉ có DLP, việc xem trực tiếp trên màn hình có thể không có dấu vết xuất.

Kết hợp **kiểm tra quyền tại nguồn, audit có mục đích, phát hiện hành vi, kiểm soát export và triage có ngữ cảnh** tạo khả năng phát hiện đáng tin hơn.

## 16. Ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “HTTP 200 nghĩa là người gọi được phép.” | API có thể kiểm tra sai quyền hoặc bị dùng ngoài mục đích. |
| “HTTP 403 chứng minh đã rò dữ liệu.” | Thường cho thấy lần thử bị chặn; cần kiểm tra có đường khác trả thành công không. |
| “Người có role admin thì mọi truy cập đều hợp lệ.” | Quyền kỹ thuật rộng không đồng nghĩa có mục đích và nhiệm vụ hợp lệ. |
| “Chỉ tải dữ liệu ra internet mới là vi phạm.” | Đọc/xem dữ liệu trái phép cũng có thể ảnh hưởng đến tính bí mật và quyền riêng tư. |
| “Ngưỡng 100 request/giờ dùng được cho mọi role.” | Cần baseline theo nhiệm vụ, loại dữ liệu, mùa vụ và người dùng cùng nhóm. |
| “Địa chỉ IP khác thường chắc chắn là kẻ tấn công.” | VPN, proxy, roaming và hệ thống cloud có thể tạo tín hiệu giả. |
| “Có mã hóa là không cần phát hiện truy cập sai.” | Người có quyền giải mã hoặc ứng dụng bị chiếm vẫn có thể đọc và xuất dữ liệu. |
| “Chỉ cần log mọi request body để điều tra.” | Điều này tạo kho PII/bí mật mới và có thể làm tăng hậu quả sự cố. |
| “Không có cảnh báo nghĩa là không có sự cố.” | Có thể thiếu điểm quan sát, mất collector, rule không bao phủ hoặc hoạt động nhỏ nhưng nhạy cảm. |
| “Đã cảnh báo thì cứ khóa mọi tài khoản.” | Biện pháp phải theo mức rủi ro, bằng chứng và ảnh hưởng vận hành; cảnh báo không luôn là kết luận. |
| “Chỉ cần điều tra từ policy hiện tại.” | Cần quyền, mục đích và cấu hình **tại thời điểm sự kiện** vì chúng có thể đã thay đổi. |
| “Biết số file tải là biết số người bị ảnh hưởng.” | Mỗi file có thể chứa nhiều người, hoặc không có dữ liệu cá nhân; phải xác minh nội dung và phạm vi. |

## 17. Checklist triển khai

- [ ] Đã có danh mục dữ liệu cá nhân, mức nhạy cảm, owner, mục đích và người nhận.
- [ ] Đã lập sơ đồ các **đường đọc/xuất** qua API, DB, storage, warehouse, BI, SaaS và đối tác.
- [ ] Mọi điểm đọc nhạy cảm quan trọng có **kiểm tra quyền theo đối tượng/tenant và ngữ cảnh nghiệp vụ**, không chỉ xác thực.
- [ ] Audit cho biết actor đáng tin, action, loại resource, thời gian, purpose, policy, outcome và correlation ID phù hợp.
- [ ] Không đưa mật khẩu, token, nội dung hồ sơ hoặc payload nhạy cảm nguyên vẹn vào audit và cảnh báo.
- [ ] Kho audit có phân quyền, bảo vệ toàn vẹn, thời hạn lưu, đồng bộ thời gian và theo dõi người truy cập.
- [ ] Có quy tắc phát hiện truy cập thành công sai tenant, ngoài scope, sau thu hồi quyền, thiếu căn cứ nghiệp vụ.
- [ ] Có baseline cho bulk access, export và thay đổi hành vi theo role, workload, độ nhạy.
- [ ] Tương quan được IAM, API, DB, storage, thay đổi quyền và các đường export khi cần.
- [ ] Có giám sát tình trạng **mất audit/collector**, không nhầm “không có event” thành “không có rủi ro”.
- [ ] Cảnh báo có owner, mức ưu tiên, bằng chứng vừa đủ và runbook triage.
- [ ] Có cơ chế thu hồi phiên, đóng chia sẻ, khống chế luồng dữ liệu và bảo toàn bằng chứng.
- [ ] Việc phân loại sự cố, thông báo, xử lý quyền chủ thể được phối hợp theo chính sách và pháp luật áp dụng.
- [ ] Có test tình huống hợp lệ, sai quyền, lạm dụng quyền, exception, export, collector lỗi và restore.
- [ ] Rule được rà soát khi API, role, mục đích, dữ liệu, đối tác và thời hạn lưu thay đổi.
- [ ] Việc giám sát nhân viên và audit được thực hiện minh bạch, đúng phạm vi và có quyền truy cập phù hợp.

## 18. Tự kiểm tra

**Câu 1.** API trả `200 OK` cho nhân viên Support đọc hồ sơ khách hàng không có ticket được giao. Có thể kết luận truy cập hợp lệ không?

**Gợi ý:** Không. Phải xác minh quyền theo đối tượng và nhiệm vụ, purpose, ngoại lệ được phê duyệt và khả năng tài khoản bị chiếm; `200` chỉ thể hiện API đã trả thành công.

**Câu 2.** Một nhân viên có 500 lần truy cập trong 10 phút nhưng đó là batch kiểm tra sự cố được duyệt. Ngưỡng bất thường nên hoạt động thế nào?

**Gợi ý:** Cần baseline theo role, workflow và ngoại lệ có thời hạn; vẫn ghi audit nhưng tránh kết luận vi phạm chỉ từ số lần đọc. Có thể cảnh báo kiểm tra nếu dữ liệu hoặc phạm vi vượt phê duyệt.

**Câu 3.** Hệ thống log mọi request body để “dễ phát hiện”, bao gồm email, OTP và access token. Vấn đề là gì?

**Gợi ý:** Audit đã tạo thêm kho dữ liệu cá nhân và bí mật. Nên dùng sự kiện có cấu trúc, tham chiếu, policy decision và kết quả, tránh payload nguyên văn; áp dụng redaction khi cần.

**Câu 4.** Một policy mới đã sửa lỗi cho phép đọc khác tenant. Có nên dùng policy hiện tại để kết luận mọi lượt đọc trước đây hợp lệ?

**Gợi ý:** Không. Phải kiểm tra quyền và policy **tại thời điểm sự kiện**, gồm phiên bản cấu hình, grant và log truy cập thực tế.

**Câu 5.** Không có cảnh báo trong 24 giờ nhưng collector audit của database đã ngừng nhận sự kiện từ tối hôm trước. Kết luận nào đúng?

**Gợi ý:** Không thể kết luận không có truy cập sai. Đây là khoảng trống giám sát cần cảnh báo, khôi phục telemetry và đánh giá truy cập trong thời gian mất bằng chứng.

**Câu 6.** Một tài khoản đọc một hồ sơ sức khỏe không liên quan đến công việc. Vì chỉ có một hồ sơ nên không cần điều tra?

**Gợi ý:** Sai. Khối lượng ít không loại trừ tác động lớn; mục đích, tính nhạy cảm và quyền theo đối tượng mới là yếu tố quan trọng.

**Câu 7.** Object storage bị cấu hình public nhưng chưa có bằng chứng ai bên ngoài đã tải file. Có thể khẳng định đã có exfiltration không?

**Gợi ý:** Chưa thể khẳng định. Cần đóng quyền public, đánh giá khả năng truy cập, log truy xuất, thời gian, phạm vi dữ liệu và nghĩa vụ xử lý theo bối cảnh; phân biệt “có thể truy cập” với “đã xác nhận được tải”.

### Ghi nhớ cốt lõi

**Phát hiện dữ liệu bị truy cập sai** là khả năng nhận ra **ai đã hoặc có thể đọc dữ liệu gì, bằng con đường nào, theo quyền và mục đích nào, với kết quả ra sao**. Hệ thống tốt cần **kiểm soát quyền tại điểm truy cập, audit tối thiểu nhưng đủ ngữ cảnh, quy tắc vi phạm chính sách, phát hiện bất thường và quy trình triage có bằng chứng**. Việc phát hiện phải dẫn tới **khống chế, đánh giá tác động riêng tư, quản lý chia sẻ/lưu giữ, thông báo khi áp dụng và cải tiến thiết kế** — không dừng ở việc tạo một cảnh báo.
