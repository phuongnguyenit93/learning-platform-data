# Trust boundary crossing

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Attack path**. Nội dung tập trung vào việc nhận diện các điểm mà dữ liệu, danh tính, quyền hoặc lệnh đi qua ranh giới giữa những vùng có mức độ tin cậy khác nhau. Khi lập bản đồ đường tấn công, mỗi lần vượt ranh giới có thể tạo cơ hội để giả mạo, sửa đổi dữ liệu, mở rộng quyền hoặc làm lộ tài sản. Vì vậy, cần hiểu rõ điều gì đang được tin cậy, ai chịu trách nhiệm kiểm soát và điều kiện nào phải được xác minh tại từng điểm chuyển tiếp.

## 1. Trust boundary crossing là gì?

**Trust boundary** là ranh giới giữa hai miền có giả định, quyền kiểm soát hoặc chính sách bảo mật khác nhau. **Trust boundary crossing** xảy ra khi dữ liệu, request, danh tính, credential, lệnh hoặc luồng điều khiển đi từ miền này sang miền kia. Tại điểm đó, bên nhận phải đánh giá lại điều kiện tin cậy trước khi cho phép dữ liệu hoặc hành động tiếp tục.

Ranh giới tin cậy có thể xuất hiện ở nhiều nơi:

- Từ trình duyệt hoặc thiết bị di động của người dùng vào API công khai.
- Từ Internet qua reverse proxy, WAF hoặc API gateway vào mạng dịch vụ nội bộ.
- Giữa hai microservice có danh tính, quyền hoặc chủ sở hữu khác nhau.
- Từ workload trong một VPC, subnet hoặc cloud account sang vùng dữ liệu khác.
- Từ ứng dụng sang message broker, queue, worker hoặc hệ thống xử lý nền.
- Từ hệ thống nội bộ sang SaaS, nhà cung cấp thanh toán hoặc API đối tác.
- Từ tenant này sang tenant khác, hoặc từ người dùng thông thường sang chức năng quản trị.
- Từ pipeline build/deploy sang registry, môi trường production hoặc control plane.

Ranh giới không nhất thiết trùng với đường biên mạng. Hai service nằm cùng subnet vẫn có thể thuộc hai miền tin cậy khác nhau nếu chúng có chủ sở hữu, danh tính, dữ liệu hoặc quyền khác nhau. Ngược lại, một proxy có thể nằm giữa hai mạng nhưng không tạo ra ranh giới bảo mật có ý nghĩa nếu mọi request vẫn được tin cậy như cũ.

## 2. Xác định các miền tin cậy

Không nên gán mức tin cậy chỉ dựa trên tên vùng như `internal`, `private` hoặc `production`. Hãy mô tả từng miền bằng các thuộc tính có thể kiểm chứng:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Chủ sở hữu | Nhóm hoặc tổ chức nào chịu trách nhiệm vận hành miền này? |
| Principal | Người dùng, service account, workload hoặc đối tác nào có thể gửi yêu cầu? |
| Tài sản | Dữ liệu, API, khóa, tài nguyên hoặc chức năng nào tồn tại trong miền? |
| Quyền | Principal được đọc, ghi, thực thi hoặc quản trị những gì? |
| Kiểm soát | Cơ chế xác thực, phân quyền, kiểm tra dữ liệu và giám sát nào đang áp dụng? |
| Mức phơi bày | Miền có thể được truy cập từ Internet, mạng nội bộ, tenant khác hay pipeline không? |
| Hậu quả | Nếu miền bị xâm nhập, kẻ tấn công có thể tiếp cận tài sản nào tiếp theo? |

Ví dụ, một hệ thống có thể có các miền: client không được kiểm soát, edge gateway, dịch vụ nghiệp vụ, dữ liệu nhạy cảm, hệ thống quản trị và nhà cung cấp bên ngoài. Mỗi miền cần chính sách riêng. Không nên mặc định request đã qua gateway thì mọi service phía sau đều có thể tin request đó.

## 3. Điểm crossing và luồng đi qua ranh giới

Một crossing point là nơi request hoặc dữ liệu chuyển từ miền nguồn sang miền đích. Hãy lập danh sách crossing point theo cả luồng dữ liệu và luồng điều khiển. Với mỗi điểm, ghi rõ nguồn, đích, loại dữ liệu, principal, giao thức, quyền cần có, kiểm soát trước khi chuyển tiếp và bằng chứng được ghi nhận.

```mermaid
flowchart LR
    subgraph EXT[Miền bên ngoài]
        C[Browser / Mobile]
    end
    subgraph EDGE[Miền Edge]
        G[Gateway / WAF]
    end
    subgraph APP[Miền ứng dụng]
        A[API service]
        W[Background worker]
        Q[(Message queue)]
    end
    subgraph DATA[Miền dữ liệu]
        D[(Sensitive database)]
    end
    C -->|1. Request không đáng tin cậy| G
    G -->|2. Principal và policy đã xác minh ở edge| A
    A -->|3. Message có schema và context| Q
    Q -->|4. Worker xác thực message và quyền| W
    W -->|5. Truy vấn theo quyền được cấp| D
```

Sơ đồ minh họa nhiều ranh giới khác nhau. Gateway kiểm soát lưu lượng ở edge, nhưng API vẫn phải xác minh principal, audience, quyền tài nguyên và dữ liệu. Worker cũng cần xác minh nguồn message, loại message, tenant và quyền của hành động; message nằm trong queue không tự động trở nên đáng tin cậy.

Với mỗi crossing point, hãy trả lời các câu hỏi:

1. Dữ liệu hoặc lệnh nào đang đi qua? Có trường nào do người dùng hay hệ thống bên ngoài kiểm soát không?
2. Danh tính của bên gửi được chứng minh bằng cách nào? Bên nhận có xác minh issuer, audience, thời hạn và mục đích của credential không?
3. Quyền nào được yêu cầu? Quyền đó có giới hạn theo tài nguyên, tenant, hành động và thời gian không?
4. Dữ liệu có được kiểm tra schema, kích thước, định dạng, trạng thái và quan hệ nghiệp vụ không?
5. Có cơ chế chống giả mạo, sửa đổi, replay hoặc gửi trùng không?
6. Nếu kiểm tra thất bại, request bị từ chối, cách ly hay chuyển sang luồng xử lý nào?
7. Sự kiện có được ghi audit đủ để điều tra mà không làm lộ bí mật không?

## 4. Vì sao crossing tạo thành đường tấn công?

Kẻ tấn công thường không cần phá vỡ mọi lớp bảo vệ. Họ tìm một crossing point có kiểm soát yếu, sau đó dùng quyền hoặc vị trí đạt được để tiếp cận miền tiếp theo. Một đường tấn công có thể gồm nhiều bước:

```text
Client bị kiểm soát
    -> gửi request có tenantId do người dùng sửa
    -> gateway chỉ kiểm tra token hợp lệ
    -> API tin tenantId trong body
    -> service đọc dữ liệu tenant khác
    -> response chứa thông tin nhạy cảm
```

Trong ví dụ này, token hợp lệ chỉ chứng minh một danh tính đã được xác thực. Nó không chứng minh người gọi có quyền truy cập tenant được nêu trong body. Lỗi xuất hiện tại crossing từ miền client sang miền ứng dụng và tiếp tục lan đến miền dữ liệu vì API không kiểm tra quyền theo tài nguyên.

Các kiểu tấn công thường gắn với crossing point:

| Kiểu tấn công | Lỗi tại ranh giới | Tác động |
|---|---|---|
| Spoofing | Chấp nhận danh tính hoặc nguồn gửi không được xác minh | Kẻ tấn công giả người dùng, service hoặc đối tác |
| Tampering | Nhận dữ liệu mà không kiểm tra tính toàn vẹn hoặc schema | Dữ liệu, trạng thái hoặc lệnh bị sửa đổi |
| Repudiation | Thiếu dấu vết về principal, nguồn và hành động | Khó xác định ai đã thực hiện thao tác |
| Information disclosure | Cho phép dữ liệu vượt sang miền không có quyền nhận | Lộ dữ liệu giữa tenant, service hoặc tổ chức |
| Denial of service | Không giới hạn kích thước, tần suất hoặc chi phí xử lý | Cạn tài nguyên ở miền đích |
| Elevation of privilege | Tin quyền từ miền nguồn hoặc truyền quyền quá rộng | Người dùng hoặc workload có quyền cao hơn dự kiến |

Đây là cách dùng STRIDE để xem xét từng crossing. Một điểm có thể mang nhiều loại rủi ro cùng lúc. Ví dụ, webhook giả vừa là spoofing vừa có thể gây tampering trạng thái thanh toán.

## 5. Thiết kế kiểm soát tại mỗi ranh giới

### Xác minh danh tính và ngữ cảnh

Bên nhận phải xác minh danh tính bằng cơ chế phù hợp: session đã được kiểm tra, access token, workload identity, certificate hoặc chữ ký thông điệp. Với token, kiểm tra chữ ký, issuer, audience, thời hạn và các claim cần thiết. Không chấp nhận `userId`, `role`, `tenantId` hoặc tên service do request tự khai báo làm bằng chứng danh tính.

Danh tính đã xác thực cần được gắn với ngữ cảnh rõ ràng: principal, tenant, loại client, hành động, tài nguyên và mục đích. Khi chuyển request qua service khác, chỉ truyền claim cần thiết và giới hạn audience của token cho đúng service nhận. Nếu cần đổi phạm vi quyền, dùng token exchange hoặc cơ chế delegation có kiểm soát thay vì chuyển nguyên credential quyền cao.

### Phân quyền tại miền đích

Miền đích phải thực hiện authorization theo tài nguyên và hành động. Không suy ra quyền từ vị trí mạng, tên queue, header do proxy thêm hoặc việc request đến từ service nội bộ. Áp dụng mặc định từ chối, quyền nhỏ nhất và kiểm tra tenant ở lớp xử lý dữ liệu.

Ví dụ, một worker có quyền `invoice:read` không tự động có quyền `invoice:refund`. Một service được phép gọi API trong tenant A không thể sử dụng cùng credential để đọc tenant B. Nếu service trung gian hoạt động như một deputy, nó phải kiểm tra quyền của principal gốc và giới hạn hành động mà nó thực hiện thay mặt principal đó.

### Kiểm tra dữ liệu và giao thức

Kiểm tra dữ liệu ngay tại điểm nhận trước khi dùng nó trong truy vấn, quyết định quyền hoặc thao tác nghiệp vụ. Dùng schema rõ ràng, allowlist trường, giới hạn kích thước, kiểu, độ dài, miền giá trị và phiên bản hợp đồng. Phân biệt dữ liệu đã được parse với dữ liệu đã được xác thực: JSON hợp lệ vẫn có thể chứa một lệnh trái phép.

Khi chuyển đổi giao thức hoặc định dạng, xác định rõ trường nào được giữ, loại bỏ hoặc suy ra. Không để dữ liệu chưa xác minh trở thành header tin cậy, claim quyền, câu lệnh, đường dẫn tệp hoặc tên tài nguyên. Dùng truy vấn tham số hóa, mã hóa đầu ra theo ngữ cảnh và cơ chế chống injection phù hợp.

### Bảo vệ tính toàn vẹn và chống replay

Với message, webhook hoặc request có tác động nhạy cảm, dùng chữ ký hoặc MAC theo giao thức đã thống nhất, xác minh timestamp hoặc nonce khi phù hợp và lưu event ID để xử lý idempotent. Với kết nối workload-to-workload, TLS và mTLS có thể bảo vệ kênh và xác thực peer; vẫn cần kiểm tra quyền ở tầng ứng dụng.

Không coi mã hóa đường truyền là bằng chứng rằng nội dung hợp lệ. TLS bảo vệ kênh giữa hai đầu cuối, nhưng không ngăn một client hợp lệ gửi dữ liệu sai hoặc một service bị xâm nhập dùng quyền hiện có.

### Giới hạn lưu lượng và tác động

Áp dụng rate limit, quota, timeout, giới hạn concurrency, kích thước request và ngân sách xử lý tại các crossing point có thể bị lạm dụng. Tách hàng đợi theo mức độ tin cậy hoặc mức độ quan trọng nếu cần. Khi xác minh thất bại, từ chối an toàn hoặc cách ly; không tự động hạ cấp sang chế độ bỏ qua xác minh.

### Audit và giám sát

Ghi lại principal đã xác minh, miền nguồn, miền đích, hành động, tài nguyên, kết quả policy, correlation ID và thời điểm. Bảo vệ log khỏi sửa đổi trái phép, giới hạn quyền đọc và loại bỏ token, secret cùng dữ liệu nhạy cảm không cần thiết. Theo dõi tỷ lệ từ chối, lỗi chữ ký, truy cập cross-tenant, thay đổi quyền, lưu lượng bất thường và các lần vượt policy.

## 6. Không nhầm vị trí mạng với mức độ tin cậy

Một hệ thống nội bộ có thể bị xâm nhập thông qua máy trạm, dependency, tài khoản dịch vụ, pipeline hoặc lỗ hổng ứng dụng. Vì vậy, request từ mạng private không mặc nhiên đáng tin. Nguyên tắc zero trust yêu cầu xác minh rõ danh tính, thiết bị hoặc workload, ngữ cảnh và quyền cho từng truy cập cần bảo vệ.

Phân đoạn mạng vẫn có ích để giảm khả năng di chuyển ngang và giới hạn blast radius. Tuy nhiên, segmentation chỉ là một lớp kiểm soát. Mỗi service cần danh tính riêng, quyền giới hạn và policy enforcement tại nơi truy cập tài nguyên. Tránh dùng một shared secret hoặc service account chung cho nhiều workload vì khi một workload bị chiếm, kẻ tấn công có thể dùng credential đó vượt qua nhiều ranh giới.

## 7. Ví dụ: request đi qua API, queue và worker

Giả sử người dùng yêu cầu xuất hóa đơn. Luồng gồm browser, API, queue, worker và database. Mỗi bước là một crossing với điều kiện tin cậy riêng.

**Browser sang API:** API xác minh session hoặc token, lấy principal từ credential, kiểm tra quyền `invoice:export` trên tenant và hóa đơn, giới hạn bộ lọc và số lượng bản ghi. Không tin tenant ID hoặc quyền quản trị trong body.

**API sang queue:** API tạo message có schema và phiên bản rõ ràng, ghi principal khởi tạo, tenant, phạm vi tài nguyên và correlation ID. Message được gửi bằng workload identity có quyền publish đúng queue. Không đưa access token người dùng hoặc secret vào payload.

**Queue sang worker:** worker xác thực danh tính broker hoặc nguồn message, kiểm tra schema, loại công việc, tenant và trạng thái. Worker xác minh lại quyền cần thiết hoặc dùng delegation có thời hạn và phạm vi hẹp. Không giả định message đã được API tạo thì luôn an toàn; queue có thể nhận message cũ, trùng hoặc bị gửi từ một producer khác có quyền.

**Worker sang database:** truy vấn giới hạn theo tenant và tập hóa đơn được phép. Worker chỉ có quyền đọc trường cần xuất. File kết quả được lưu trong vùng riêng, mã hóa, gắn thời hạn và cấp link tải có thời gian sống ngắn. Việc xuất file và truy cập file đều được audit.

Pseudocode rút gọn cho API:

```text
principal = verify_session_or_token(request.credential)
input = validate_export_request(request.body)

authorize(principal, "invoice:export", input.tenant_id)
scope = resolve_allowed_invoice_scope(principal, input)

message = {
    "job_id": new_job_id(),
    "tenant_id": principal.tenant_id,
    "principal_id": principal.id,
    "scope_id": scope.id,
    "schema_version": 1,
    "correlation_id": request.correlation_id
}

publish_with_workload_identity("invoice-export", message)
```

Đây là pseudocode mô tả các điểm kiểm soát. Triển khai thật cần xác định cách bảo vệ message, kiểm tra quyền ở worker, thời hạn delegation, xử lý job trùng và quyền truy cập file đầu ra. Nếu quyền người dùng bị thu hồi trước khi worker chạy, chính sách phải quy định worker kiểm tra lại quyền hiện tại hay sử dụng delegation đã được cấp hợp lệ tại thời điểm tạo job.

## 8. Lập bản đồ attack path qua nhiều crossing

Để tìm đường tấn công, bắt đầu từ một điểm vào có thể bị kiểm soát rồi lần theo các quyền và kết nối mà điểm đó có thể tiếp cận. Với mỗi bước, ghi lại điều kiện cần thiết để vượt ranh giới và kiểm soát đang ngăn bước đó.

| Bước | Miền nguồn → miền đích | Giả định hoặc điểm yếu cần kiểm tra | Kiểm soát mong đợi |
|---|---|---|---|
| 1 | Client → API | Client sửa ID hoặc tenant | Xác minh principal và quyền trên tài nguyên |
| 2 | API → Queue | Producer có thể publish message tùy ý | Workload identity, ACL queue và schema |
| 3 | Queue → Worker | Worker tin mọi message hoặc xử lý replay | Xác minh nguồn, version, event ID và idempotency |
| 4 | Worker → Database | Worker có quyền đọc toàn bộ tenant | Query scope, row-level policy và quyền nhỏ nhất |
| 5 | Database → Export storage | File được lưu công khai hoặc link sống lâu | Bucket policy, mã hóa và URL có thời hạn |

Đánh giá cả đường đi thành công và các nhánh thất bại. Một path có thể cần nhiều điều kiện đồng thời, ví dụ token bị đánh cắp cộng với quyền API quá rộng và queue ACL sai. Ghi rõ điều kiện khai thác, tài sản cuối, tác động, khả năng phát hiện và biện pháp ngắt chuỗi.

Ưu tiên xử lý theo mức độ nhạy cảm của tài sản cuối, khả năng tiếp cận từ điểm vào, mức quyền có thể đạt được, số ranh giới bị vượt và mức độ dễ phát hiện. Một crossing yếu dẫn đến dữ liệu công khai có thể ít nghiêm trọng hơn crossing yếu dẫn đến kho bí mật hoặc control plane.

## 9. Kiểm thử crossing point

Kiểm thử theo từng ranh giới và theo toàn bộ đường đi. Chỉ thực hiện trên hệ thống, tenant và môi trường được phép. Một bộ tình huống cơ bản gồm:

1. Gửi request không có credential, credential sai chữ ký, hết hạn, sai issuer hoặc sai audience; miền đích phải từ chối.
2. Dùng principal hợp lệ nhưng thay tenant, resource ID, role hoặc scope; không được vượt quyền tại miền đích.
3. Gửi request từ mạng nội bộ hoặc service account khác; không được tự động nhận quyền chỉ vì nguồn nằm trong private network.
4. Gửi message sai schema, sai version, payload quá lớn hoặc chứa trường quyền không được hỗ trợ; worker phải từ chối hoặc cách ly.
5. Gửi lại message, webhook hoặc lệnh nhạy cảm; không được lặp side effect ngoài chính sách idempotency.
6. Thử dùng credential của workload A để truy cập API hoặc queue chỉ cấp cho workload B; truy cập phải bị từ chối.
7. Mô phỏng service trung gian bị xâm nhập và kiểm tra giới hạn quyền, egress, phạm vi dữ liệu và blast radius.
8. Kiểm tra log để xác nhận có thể truy vết principal và crossing point nhưng không lộ token hoặc dữ liệu nhạy cảm.
9. Thu hồi quyền trong lúc job đang chờ; xác minh worker áp dụng đúng chính sách delegation và quyền hiện tại.
10. Kiểm tra các đường thất bại như timeout, queue retry, dead-letter và lỗi policy để bảo đảm không có nhánh bỏ qua kiểm tra.

Kết quả nên ghi theo crossing ID, miền nguồn, miền đích, principal, dữ liệu thử, policy mong đợi, kết quả thực tế và bằng chứng. Khi phát hiện lỗi, xác định điểm kiểm soát còn thiếu và các đường tấn công tiếp theo có thể mở ra.

## 10. Checklist quản lý trust boundary crossing

- [ ] Các miền tin cậy được xác định theo chủ sở hữu, principal, tài sản, quyền và kiểm soát.
- [ ] Đã lập danh sách crossing point cho luồng dữ liệu và luồng điều khiển.
- [ ] Mỗi crossing có xác minh danh tính và audience phù hợp.
- [ ] Miền đích kiểm tra quyền theo tài nguyên, tenant và hành động.
- [ ] Dữ liệu được kiểm tra schema, kích thước, phiên bản và trạng thái nghiệp vụ.
- [ ] Quyền không được kế thừa chỉ từ mạng private, gateway hoặc vị trí trong queue.
- [ ] Token, message và credential có phạm vi, thời hạn và cơ chế chống replay phù hợp.
- [ ] Có rate limit, quota, timeout và giới hạn tác động tại điểm dễ bị lạm dụng.
- [ ] Log và audit đủ để truy vết crossing nhưng không làm lộ bí mật.
- [ ] Attack path được đánh giá từ điểm vào đến tài sản cuối và có biện pháp ngắt chuỗi.
- [ ] Các trường hợp giả mạo, sửa dữ liệu, replay, cross-tenant và leo thang quyền đã được kiểm thử.
- [ ] Ranh giới và policy được rà soát khi kiến trúc, chủ sở hữu, quyền hoặc luồng dữ liệu thay đổi.

## Kết luận

Mỗi lần dữ liệu, danh tính hoặc lệnh đi qua một ranh giới tin cậy là một điểm cần xác minh. Hãy xác định rõ miền nguồn và miền đích, chứng minh danh tính, kiểm tra quyền tại nơi sử dụng tài nguyên, xác thực dữ liệu và ghi nhận kết quả. Khi các crossing point được bảo vệ nhất quán, kẻ tấn công khó chuyển từ một điểm vào ban đầu sang tài sản có giá trị cao hơn.
