# Chuẩn bị security design review

Một hệ thống có thể vượt qua code review và kiểm thử chức năng nhưng vẫn mang lỗi kiến trúc ngay từ đầu: dịch vụ dùng tài khoản database quản trị, token từ client được chuyển tiếp qua nhiều service mà không kiểm tra quyền tại điểm sử dụng, dữ liệu nhạy cảm đi qua queue không có chính sách lưu giữ, hoặc cơ chế dự phòng tự mở quyền khi dịch vụ xác thực gặp lỗi. Những vấn đề này khó sửa khi đã có dữ liệu thật, nhiều tích hợp và hàng nghìn người dùng.

**Security design review** là hoạt động xem xét một thiết kế dự kiến hoặc một thay đổi kiến trúc để nhận diện tài sản cần bảo vệ, ranh giới tin cậy, đường tấn công, các giả định và những quyết định có thể tạo rủi ro trước khi chi phí thay đổi trở nên lớn. **Chuẩn bị security design review** là công việc biến ý tưởng ban đầu thành một bộ thông tin đủ rõ để người tham gia có thể kiểm tra và đưa ra quyết định có bằng chứng, thay vì chỉ thảo luận cảm tính.

Trong chương **Design review** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, bài học tập trung vào cách chuẩn bị một buổi review có chất lượng, vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công. Không cần xây dựng tài liệu quá dài; cần **đúng thông tin**, **đúng người tham gia** và **đúng câu hỏi rủi ro**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định khi nào cần security design review và chọn thời điểm review trước khi một quyết định quan trọng bị khóa cứng.
2. Chuẩn bị phạm vi, mục tiêu bảo mật, tài sản, dữ liệu, tác nhân, ranh giới tin cậy và sơ đồ luồng dữ liệu cho một thay đổi kiến trúc.
3. Liệt kê giả định, phụ thuộc, yêu cầu an toàn, abuse case và tình huống lỗi để làm đầu vào cho threat modeling.
4. Mô tả các phương án kiến trúc, rủi ro còn lại và sự đánh đổi về bảo mật, khả dụng, vận hành và chi phí.
5. Tổ chức tài liệu, bằng chứng và câu hỏi cho người tham dự; phân biệt kết luận review với quyết định chấp nhận rủi ro.
6. Hoàn thành checklist sẵn sàng trước buổi review và chuyển kết luận thành hành động có người chịu trách nhiệm, điều kiện kiểm chứng.

## 2. Security design review kiểm tra điều gì?

Mục đích không phải chứng minh hệ thống “an toàn tuyệt đối”, cũng không phải tìm cách thêm nhiều công cụ bảo mật nhất có thể. Review đánh giá **thiết kế có đáp ứng mục tiêu an toàn đã xác định trước những kịch bản lạm dụng khả dĩ không**, đồng thời làm rõ giới hạn và phần rủi ro còn lại.

| Câu hỏi review | Đầu vào cần chuẩn bị | Ví dụ kết quả mong muốn |
| --- | --- | --- |
| Bảo vệ cái gì? | Danh sách tài sản, dữ liệu, nghiệp vụ và mức hậu quả | Biết dữ liệu khách hàng nào không được xuất chéo tenant |
| Chống ai, chống điều gì? | Tác nhân, năng lực kẻ tấn công, abuse case | Không chỉ xét người dùng vô tình thao tác sai |
| Ranh giới tin cậy ở đâu? | Sơ đồ thành phần, đường dữ liệu, quyền và mạng | Phân biệt client, gateway, worker, kho dữ liệu, đối tác |
| Quyền nào được cấp? | IAM, role, service identity, API action | Chứng minh worker không cần database admin |
| Mặc định khi lỗi ra sao? | Hành vi timeout, fallback, retry, cache cũ | Không biến lỗi PDP thành `ALLOW` |
| Có phòng vệ nhiều lớp không? | Các điểm thực thi độc lập | Ẩn nút không thay thế phân quyền API |
| Có thể chứng minh bằng gì? | Test dự kiến, telemetry, runbook và tiêu chí nghiệm thu | Kịch bản chéo tenant bị từ chối ở API và worker |
| Ai chấp nhận rủi ro? | Danh sách quyết định, owner, thời hạn và điều kiện | Ngoại lệ được phê duyệt đúng thẩm quyền |

Review thiết kế bổ sung cho, chứ **không thay thế**, các hoạt động khác:

- **Code review:** xem thay đổi mã cụ thể, lỗi logic và khả năng bảo trì.
- **Security testing:** thử nghiệm kiểm soát đã được triển khai.
- **Threat modeling:** phân tích có cấu trúc về tác nhân, hành động lạm dụng và đường tấn công; thường là thành phần quan trọng của design review.
- **Compliance/privacy review:** đối chiếu chính sách, nghĩa vụ và các điều kiện xử lý dữ liệu áp dụng.
- **Operational readiness:** xác minh giám sát, ứng cứu, khôi phục và khả năng quản trị sau triển khai.

Một buổi review tốt phải tạo ra các **quyết định cụ thể có thể thực hiện và kiểm tra**, không chỉ biên bản “security đã xem”.

## 3. Khi nào nên khởi động review?

Nên bắt đầu khi còn khả năng thay đổi ranh giới kiến trúc mà không phải viết lại phần lớn hệ thống. Các trường hợp đáng ưu tiên gồm:

- Mở thêm API hoặc đường truy cập từ Internet/đối tác bên ngoài.
- Thêm loại dữ liệu cá nhân, thông tin tài chính, bí mật hoặc dữ liệu nhạy cảm mới.
- Thay mô hình authentication, authorization, quản lý session, khóa mã hóa hoặc đa tenant.
- Chuyển từ monolith sang microservice, thêm queue, worker, cache, CDN, read replica hay hệ thống analytics.
- Dùng thư viện, SDK, plugin, mô hình AI hoặc dịch vụ bên thứ ba ở ranh giới dữ liệu quan trọng.
- Thay quyền IAM, luồng deploy, cấu hình mạng hoặc môi trường thực thi.
- Thêm cơ chế chia sẻ, xuất dữ liệu, cấp quyền tự phục vụ, quyền quản trị hoặc tài khoản khẩn cấp.
- Thay trạng thái dữ liệu có hậu quả khó phục hồi: xóa hàng loạt, chuyển tiền, cấp khóa, thay owner.
- Triển khai cơ chế fallback/bypass hoặc thay đổi chính sách trong tình huống sự cố.

Một thay đổi nhỏ về số dòng mã vẫn có thể tạo ảnh hưởng lớn khi nó nằm ở **điểm kiểm soát trung tâm**. Ví dụ, chuyển tham số `authorizationRequired` từ `true` sang `false` chỉ là một dòng, nhưng mức độ ưu tiên review cao hơn nhiều thay đổi giao diện thông thường.

### 3.1. Phân loại review theo rủi ro

| Mức thay đổi | Dấu hiệu | Mức chuẩn bị gợi ý |
| --- | --- | --- |
| Thấp | Thay đổi giao diện không thêm dữ liệu/quyền, không đổi ranh giới | Review ngắn theo checklist và ghi nhận lý do |
| Trung bình | Thêm endpoint nội bộ, thay schema, luồng event, quyền service hẹp | Sơ đồ luồng, abuse case, policy, kế hoạch test |
| Cao | Dữ liệu nhạy cảm, đối tác mới, authz, khóa, xuất dữ liệu, đa tenant | Threat model, phương án thay thế, phản biện đa vai trò, bằng chứng/guardrail |
| Khẩn cấp | Vá lỗi đang bị khai thác hoặc chặn sự cố | Review tập trung bất biến quan trọng và hậu kiểm theo quy trình được duyệt |

Đây là phân nhóm minh họa. Tổ chức cần xác định tiêu chí dựa trên **hậu quả và mức thay đổi ranh giới**, không chỉ theo chức danh nhóm thực hiện hay kích thước pull request.

## 4. Xác định phạm vi và mục tiêu trước khi vẽ sơ đồ

Một review thiếu ranh giới phạm vi thường chuyển thành thảo luận không có điểm kết thúc. Trong tài liệu đầu vào, hãy nêu:

1. **Thay đổi gì:** tính năng, dịch vụ, tích hợp, lưu trữ hoặc cách cấp quyền nào được thêm/sửa?
2. **Không thay đổi gì:** hệ thống lân cận nào chỉ là bối cảnh, giả định nào cần kiểm chứng thay vì lặp lại review toàn nền tảng?
3. **Ai sử dụng:** người dùng, nhân viên, workload, tenant và đối tác nào?
4. **Tài sản nào chịu ảnh hưởng:** dữ liệu, tiền, quyền, cấu hình, tính sẵn sàng, log hoặc danh tiếng?
5. **Quyết định nào cần được đưa ra:** chọn kiến trúc A hay B, xác nhận ranh giới, phê duyệt điều kiện rollout hay yêu cầu thay đổi?
6. **Tiêu chí thành công và thất bại:** những bất biến bảo mật nào không được phá vỡ?

Ví dụ:

> Phạm vi: bổ sung luồng tạo báo cáo khách hàng qua worker bất đồng bộ cho tenant doanh nghiệp. Review bao gồm API tạo job, queue, phân quyền dữ liệu, worker, object storage, link tải và quy trình xóa. Không bao gồm việc tái thiết kế IdP, nhưng phải xác nhận cách API và worker xác minh danh tính và quyền.

**Ngoài phạm vi** không có nghĩa bỏ qua dependency có liên quan. Nếu IdP nằm ngoài dự án nhưng cung cấp thuộc tính `tenant_id`, cần ghi rõ nguồn, mức đảm bảo, tình huống mất kết nối và người xác minh giả định đó.

## 5. Chuẩn bị danh sách tài sản và phân loại dữ liệu

Tài sản bảo mật là những gì có giá trị cần giữ bí mật, toàn vẹn hoặc sẵn sàng, không chỉ là bảng dữ liệu. Một quyết định phân quyền sai có thể ảnh hưởng **tính toàn vẹn số dư**, một hệ thống logging lỗi có thể làm mất **khả năng điều tra**, và sự cố điều phối worker có thể làm mất **khả năng phục vụ**.

| Tài sản | Thuộc tính ưu tiên | Hậu quả khi thất bại | Owner cần xác định |
| --- | --- | --- | --- |
| Hồ sơ khách hàng | Bí mật, riêng tư, đúng phạm vi tenant | Rò rỉ, xử lý sai mục đích | Data owner / sản phẩm |
| Trạng thái đơn hàng | Toàn vẹn, khả dụng | Đơn bị sửa sai, gian lận | Nghiệp vụ giao dịch |
| Session và khóa ký | Bí mật, toàn vẹn | Chiếm tài khoản, giả mạo phiên | Identity/security |
| Chính sách quyền | Toàn vẹn, độ mới | Leo thang quyền, stale allow | AuthZ owner |
| Artifact phát hành | Toàn vẹn, truy xuất nguồn | Mã bị thay thế vào production | Platform/release |
| Audit bảo mật | Toàn vẹn, đủ để điều tra | Không truy được hành động trái phép | Security/operations |

### 5.1. Dữ liệu phải được mô tả theo vòng đời

Với mỗi loại dữ liệu có liên quan, ghi ít nhất:

- Thu thập tại đâu, do ai cung cấp và mục đích sử dụng gì?
- Chuyển qua API, queue, event bus hoặc bên thứ ba nào?
- Lưu tại database, object storage, cache, index, log, backup ở đâu?
- Những actor/workload nào cần đọc, sửa, xuất hoặc xóa?
- Có thời hạn lưu, yêu cầu xóa, khôi phục hoặc giới hạn địa điểm xử lý nào?
- Dữ liệu được mã giả hóa, tổng hợp hay mã hóa bằng khóa nào; ai có quyền giải mã?

Không mặc định dữ liệu trong `trace`, metadata của tệp hoặc `dead-letter queue` là không nhạy cảm. Thiết kế phải tính cả dữ liệu phụ trợ và bản sao tạo ra ngoài luồng chính.

## 6. Chuẩn bị sơ đồ kiến trúc theo hai mức

### 6.1. Sơ đồ bối cảnh (context diagram)

Ở mức đầu, biểu diễn tác nhân con người và hệ thống bên ngoài cùng các thành phần chính, để mọi người có cùng ngôn ngữ về phạm vi và trách nhiệm.

```mermaid
flowchart LR
    U[Người dùng thuộc tenant] --> W[Ứng dụng Web]
    W --> API[API nghiệp vụ]
    API --> ID[Identity Provider]
    API --> AZ[Authorization Service]
    API --> DB[(Dữ liệu nghiệp vụ)]
    API --> Q[Job Queue]
    Q --> WK[Worker xử lý]
    WK --> OBJ[(Object Storage)]
    API --> AUD[(Audit Store)]
    WK --> AUD
    EX[Đối tác ngoài] <-->|API contract được kiểm soát| API
```

Sơ đồ bối cảnh **không đủ** nếu chưa chỉ ra thành phần nào nằm ở mạng công khai/nội bộ, kho dữ liệu nào theo tenant, tài khoản service nào có quyền gì và đường nào đi qua bên thứ ba.

### 6.2. Data-flow diagram có ranh giới tin cậy

Bản chi tiết cần thể hiện:

- **Entry point:** Internet, upload, webhook, message queue, công cụ quản trị, job định kỳ.
- **Trust boundary:** client → server, service → service, tenant A → tenant B, app → cloud provider, runtime → secret manager, production → analytics.
- **Dữ liệu đi qua:** loại dữ liệu, độ nhạy cảm, schema, trường định danh, địa điểm lưu.
- **Bằng chứng danh tính:** token, workload identity, mTLS, cơ chế ký webhook, nguồn thuộc tính quyền.
- **Điểm quyết định và thực thi:** PEP/PDP, input validation, giới hạn kích thước, quota, kiểm tra quyền theo đối tượng.
- **Các đường phụ:** retry, dead-letter queue, fallback, cache, admin bypass, backup và phục hồi.

Sơ đồ có ích hơn khi **đánh số luồng** và cung cấp bảng mô tả bên cạnh. Điều này cho phép reviewer chỉ rõ “luồng F07 thiếu kiểm tra tenant” thay vì nói chung chung “worker chưa an toàn”.

### 6.3. Bảng chú giải cho luồng

| ID | Nguồn → đích | Dữ liệu / mục đích | Kiểm soát tại ranh giới | Lỗi cần làm rõ |
| --- | --- | --- | --- | --- |
| F01 | Browser → API | Yêu cầu tạo báo cáo | Authentication, authz theo tenant/action | Token hết hạn, client sửa tenant |
| F02 | API → Queue | Job metadata có phạm vi | Publisher IAM, schema, TTL, idempotency | Message giả, duplicate |
| F03 | Worker → DB | Bản ghi thuộc báo cáo | Workload identity, truy vấn scope, policy DB | Quyền admin, thiếu tenant |
| F04 | Worker → Storage | File kết quả | IAM hẹp, object key theo phạm vi, encryption | Đường dẫn sai, link bị lộ |
| F05 | API → User | URL hoặc luồng tải | Recheck quyền, TTL, logging | Quyền bị thu hồi sau khi cấp link |
| F06 | API/Worker → Audit | Metadata kiểm toán | Write tối thiểu, bảo toàn toàn vẹn | Collector lỗi, log lộ dữ liệu |

Không cần tiết lộ bí mật thực tế trong sơ đồ. Tên tài khoản và khóa có thể được thay bằng tên vai trò, nhưng cần đủ chi tiết để đánh giá quyền **thật** và cách các role liên hệ với tài sản.

## 7. Lập danh sách actor, quyền và ranh giới trách nhiệm

Review cần biết ai có thể thực hiện hành động và với tư cách nào. Phân biệt:

- **End user:** người dùng hợp lệ trong ứng dụng; có thể cố tình truy cập tài nguyên ngoài phạm vi của mình.
- **Tenant admin:** có quyền quản trị trong một tenant, không tự có quyền toàn nền tảng.
- **Support operator:** truy cập dữ liệu có lý do hỗ trợ, theo thời gian/vụ việc và được kiểm toán.
- **Service account/workload:** gọi API hoặc truy vấn dữ liệu tự động, không được mượn quyền toàn cục vô hạn.
- **Platform operator:** vận hành hạ tầng, có thể nhìn thấy cấu hình, secret hoặc dữ liệu backup nếu không tách quyền.
- **Third party:** nhà cung cấp có API hoặc SDK, với trách nhiệm và phạm vi xử lý dữ liệu riêng.
- **Attacker:** chủ thể chưa xác thực, tài khoản bị chiếm, insider lạm dụng hoặc dependency độc hại.

### 7.1. Ma trận quyền trước review

| Chủ thể | Xem dữ liệu tenant | Xuất dữ liệu | Sửa cấu hình production | Xem audit | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| Người dùng tiêu chuẩn | Đúng đối tượng được phân công | Theo quyền và hạn mức | Không | Không | Cần kiểm tra tại API |
| Tenant admin | Theo phạm vi tenant | Theo policy riêng | Không | Chỉ dữ liệu được phép | Không có quyền tenant khác |
| Support operator | Theo vụ việc được giao | Không mặc định | Không | Metadata cần thiết | JIT khi cần, có audit |
| Export worker | Chỉ phạm vi job đã xác thực | Thực thi job được cấp | Không | Chỉ ghi event | Không dùng credential admin |
| Release operator | Không cần dữ liệu khách hàng | Không | Theo quy trình phát hành | Metadata deployment | Quyền môi trường giới hạn |

Ma trận là đề xuất thiết kế, không phải bằng chứng triển khai. Trước buổi review, chủ dự án cần chỉ rõ những quyền **đã tồn tại**, quyền **dự kiến thêm** và khoảng cách còn chưa được xác nhận.

### 7.2. Khi quyền trải qua nhiều service

Chuẩn bị lời giải thích chính xác về cách identity/authorization context được truyền: token có audience, scope và thời hạn nào; service nào được tin để thiết lập tenant; nơi nào kiểm tra quyền lại; và cơ chế ngăn caller tự sửa thuộc tính quyền. Một header `X-User-Role: admin` do client có thể đặt không được xem là chứng cứ xác thực.

## 8. Định nghĩa bất biến bảo mật trước khi review giải pháp

Một **security invariant** là mệnh đề phải luôn đúng ở mọi đường thực thi được cho phép, dù hệ thống đang rollout, retry, fallback hay chịu lỗi hạ tầng. Reviewer cần một danh sách ngắn, cụ thể và kiểm thử được.

Ví dụ:

```text
I1. Không request nào đọc dữ liệu của tenant khác khi thiếu quyền rõ ràng.
I2. Mọi thao tác xuất dữ liệu kiểm tra actor + action + resource.
I3. Export worker không có quyền sửa ACL, khóa hay cấu hình production.
I4. Khi không đánh giá được quyền bắt buộc, không thực hiện thao tác nhạy cảm.
I5. Mọi file export có phạm vi người nhận, hạn sử dụng và sự kiện audit.
I6. Dữ liệu cá nhân không xuất hiện trong log/trace ngoài hợp đồng được duyệt.
I7. Retry không làm phát hành trùng tệp hoặc thao tác nghiệp vụ ngoài dự định.
```

Trong tài liệu review, liên kết mỗi bất biến với **điểm thực thi**, **bằng chứng thiết kế** và **ca kiểm thử**. Một mệnh đề như “hệ thống dùng TLS” chưa phải đầy đủ nếu chưa xác định điểm kết thúc TLS, cách xác thực đích và những luồng không đi qua kết nối đó.

### 8.1. Mẫu ma trận bất biến

| ID | Bất biến | Thực thi tại đâu? | Nếu thiếu thành phần phụ thuộc? | Bằng chứng sẽ kiểm tra |
| --- | --- | --- | --- | --- |
| I1 | Không đọc chéo tenant | API, query, worker, storage | Từ chối nếu không xác định được tenant đáng tin | Test đổi tenant và ID |
| I2 | Quyền xuất phải hợp lệ | API tạo job và worker trước publish | Job chờ hoặc bị từ chối | Test thu hồi quyền khi job đang chạy |
| I3 | Worker không có quyền admin | IAM, role DB, mạng, secret | Không tự tăng quyền khi lỗi | Kiểm thử thực tế credential |
| I4 | Không fail open khi PDP lỗi | PEP tại action nhạy cảm | `UNKNOWN` không thành `ALLOW` | Chaos test timeout/PDP outage |

## 9. Chuẩn bị abuse cases và đường tấn công

Threat modeling hiệu quả cần những tình huống gắn với kiến trúc cụ thể. Có thể dùng **STRIDE** làm gợi ý để không bỏ sót lớp đe dọa:

| Nhóm STRIDE | Câu hỏi điển hình | Ví dụ trong thiết kế |
| --- | --- | --- |
| Spoofing | Có thể giả danh người dùng/workload hay nguồn event không? | Worker tin message không được xác thực |
| Tampering | Có thể sửa request, cấu hình, sự kiện hoặc trạng thái không? | Client tự đổi `tenant_id` |
| Repudiation | Có thiếu bằng chứng xác định ai đã làm gì không? | Audit chỉ ghi `service=worker` |
| Information disclosure | Có thể đọc dữ liệu ngoài phạm vi hoặc qua bản sao không? | URL tệp tải không kiểm tra quyền |
| Denial of service | Một đầu vào hoặc retry có thể làm cạn tài nguyên không? | Job xuất vô hạn hoặc zip bomb |
| Elevation of privilege | Có thể đổi từ quyền thấp thành quyền cao không? | Service có credential DB admin |

STRIDE là **khuôn gợi ý**, không phải danh sách tuyệt đối. Đối với dữ liệu cá nhân, còn phải xét sử dụng sai mục đích, liên kết định danh và thời hạn lưu. Đối với nghiệp vụ tài chính, phải xét thao túng số tiền, người nhận và replay. Một cuộc review tốt đi từ hậu quả cụ thể, sau đó dùng taxonomy để kiểm tra độ bao phủ.

### 9.1. Mẫu abuse case kiểm thử được

```text
ID: ABUSE-03
Tài sản: File báo cáo khách hàng của tenant B
Tác nhân: Người dùng hợp lệ trong tenant A
Điểm vào: POST /reports và GET /reports/{id}/download
Giả định: Attacker biết hoặc đoán được reportId của B
Hành vi: Đổi tenantId/reportId hoặc dùng URL được chuyển tiếp
Hậu quả: Đọc dữ liệu cá nhân ngoài phạm vi
Bất biến: I1, I2, I5
Kiểm soát đề xuất: Authz tại API + worker + download gate; object scope
Kiểm thử: Dùng tài khoản A truy cập ID/link của B phải bị từ chối
```

Đừng chỉ chuẩn bị happy path. Những câu hỏi giá trị thường nằm ở luồng ít được thử: retry, hủy job, migration, cache, chuyển tenant, quyền vừa bị thu hồi, worker restart và khôi phục từ backup.

## 10. Tạo danh sách câu hỏi bảo mật theo ranh giới

Một bộ câu hỏi có cấu trúc giúp reviewer dùng thời gian để kiểm tra các quyết định, thay vì đoán hệ thống hoạt động ra sao. Nên nhóm câu hỏi theo **ranh giới thực tế trong sơ đồ** chứ không chỉ theo tên công cụ.

### 10.1. Identity và authorization

- Danh tính người dùng và workload được xác minh ở đâu? Có xác thực đúng audience, issuer, thời hạn và ngữ cảnh không?
- Những endpoint nào kiểm tra quyền theo **đối tượng và hành động**, không chỉ kiểm tra “đã đăng nhập”?
- Client có thể điều chỉnh role, tenant, ID, thuộc tính owner hoặc “isAdmin” để vượt quyền không?
- Khi quyền bị thu hồi, session, token, job và signed URL đã phát có còn dùng được không; trong thời gian bao lâu?
- Có tài khoản, API key, quyền đặc biệt hoặc luồng break-glass tồn tại ngoài chính sách thông thường không?

### 10.2. Input, API và ranh giới ứng dụng

- Những đầu vào nào do client, đối tác hoặc một nguồn ít tin cậy tạo ra? Schema, kích thước và kiểu dữ liệu được kiểm tra ở đâu?
- Có thao tác nào chấp nhận URL, đường dẫn tệp, template, truy vấn hoặc mã được cung cấp bên ngoài không?
- Request và retry có thể tạo hành động trùng lặp, vượt quota hoặc race condition không?
- API có phản hồi làm lộ sự tồn tại của tài nguyên hoặc thông tin metadata ngoài phạm vi không?
- Có giới hạn tải, chống abuse, phân biệt lỗi client/server và chính sách xử lý timeout không?

### 10.3. Dữ liệu, quyền riêng tư và khóa

- Dữ liệu cá nhân được lưu, truyền, biến đổi, cache, log và xóa ở đâu?
- Có dùng dữ liệu production trong development, analytics hoặc support ngoài phạm vi không?
- Ai có thể giải mã, xuất dữ liệu hoặc truy cập backup? Các quyền này có độc lập với quyền đọc bình thường không?
- Secret, khóa và token nằm trong workload nào; có thể bị một dependency không liên quan đọc được không?
- Khi khách hàng yêu cầu xóa/sửa dữ liệu, các bản sao, index và export được xử lý thế nào?

### 10.4. Hạ tầng, dependency và chuỗi cung ứng

- Quyền IAM, database, filesystem và network egress của từng service có đúng nhiệm vụ không?
- Package, plugin, SDK hoặc binary mới có chạy mã ở bước install/build hay runtime không?
- Có thể xác minh nguồn artifact, version và quyền deploy không?
- Tại sao một service cần admin cloud, quyền đọc toàn bucket hoặc egress toàn mạng?
- Khi một dependency bị thu hồi tin cậy, có thể tắt, cô lập hoặc thay thế mà không làm mất bất biến an toàn không?

### 10.5. Hệ thống phân tán và xử lý lỗi

- Khi PDP/IdP/KMS/queue/cache/registry không sẵn sàng, thao tác nhạy cảm có bị cho phép sai không?
- Thông điệp trùng, đảo thứ tự hoặc đến chậm có thể ghi đè quyết định quyền mới không?
- Một request kiểm tra quyền trước khi enqueue, vậy worker có kiểm tra lại ở điểm thực thi không?
- Có cơ chế hủy, hạn sử dụng, idempotency, dead-letter queue và đối soát trạng thái không?
- Rollback tính năng có thực sự thu hồi các link, credential và job đã cấp không?

### 10.6. Giám sát và ứng cứu

- Quyết định `allow/deny` và thay đổi quyền có audit đủ ngữ cảnh không?
- Telemetry có làm lộ token, payload khách hàng, dữ liệu cá nhân hoặc secret không?
- Ai nhận cảnh báo truy cập chéo tenant, thay đổi IAM bất thường hoặc xuất dữ liệu lớn?
- Runbook có thể chặn một hành vi nguy hiểm ngay cả khi control plane của feature flag gặp lỗi không?
- Có thể tái dựng biến thể code, policy version, flag và owner khi xảy ra sự cố không?

Không nhất thiết trả lời mọi câu hỏi bằng một tài liệu dài. Những câu chưa được trả lời phải được **ghi nhận rõ** với người phụ trách; sự im lặng không được coi là bằng chứng kiểm soát đã tồn tại.

## 11. Chuẩn bị quyết định kiến trúc và phương án thay thế

Review có chất lượng cần xem **vì sao một cách làm được chọn**, không chỉ xem một giải pháp duy nhất và đóng dấu chấp thuận. Với những điểm nhạy cảm, trình bày ít nhất hai phương án và hậu quả khi thất bại.

Ví dụ: quyết định kiến trúc cho chức năng xuất báo cáo đa tenant.

| Phương án | Bảo vệ | Khả dụng / hiệu năng | Chi phí vận hành | Rủi ro còn lại |
| --- | --- | --- | --- | --- |
| A. Export trực tiếp trong API với quyền DB rộng | Khó giữ phạm vi nếu role DB quá mạnh | Đơn giản khi dữ liệu nhỏ, dễ timeout | Ít thành phần nhưng khó scale | Một lỗi ở API có thể đọc nhiều tenant |
| B. Worker riêng, credential phạm vi hẹp, authz ở API và worker | Phân tách quyền rõ hơn, có thể giới hạn workload | Đáp ứng bất đồng bộ, cần queue/job status | Thêm thành phần, monitoring, retry | Quyền có thể đổi sau enqueue; storage link phải bảo vệ |
| C. Dịch vụ báo cáo riêng theo tenant hoặc vùng dữ liệu | Cô lập mạnh theo thiết kế phù hợp | Có overhead vận hành và routing | Chi phí cao hơn | IAM/kho khóa chung hoặc backup vẫn có thể phá ranh giới |

Phương án được chọn phải gắn với **giả định có thể kiểm tra**. Ví dụ chọn B vì dữ liệu xuất có thể rất lớn và cần cô lập worker, nhưng bắt buộc kiểm tra lại quyền trước khi công bố file. Không viết “B an toàn” mà không xác định worker sử dụng credential nào và chính sách truy cập object ra sao.

### 11.1. Architecture Decision Record (ADR) tối thiểu

```markdown
# ADR-SEC-014: Worker xuất báo cáo có giới hạn quyền

## Bối cảnh
Luồng xuất đồng bộ gây timeout và API hiện có quyền DB quá rộng.

## Quyết định
Tách worker với identity riêng; API và worker đều kiểm tra phạm vi
quyền, quota, tenant; file được lưu có thời hạn và kiểm soát người tải.

## Phương án đã xem xét
- Giữ export trong API
- Worker dùng chung credential DB
- Worker riêng có quyền hạn chế (chọn)

## Bất biến và điều kiện
- Không đọc chéo tenant
- Không cho worker sửa ACL hay quyền cloud
- Không publish nếu quyền xuất đã bị thu hồi

## Hậu quả/đánh đổi
Tăng phức tạp queue, trạng thái job và xử lý retry.

## Bằng chứng cần có
Test quyền API/worker, IAM diff, storage policy, runbook lỗi queue.

## Owner và trạng thái
Owner kỹ thuật, reviewer, ngày quyết định, các open action.
```

Đoạn trên là **mẫu nội dung ADR**, không phải một quyết định được phê duyệt thực tế. Mỗi review nên có vị trí lưu ADR hoặc quyết định tương đương để nhóm triển khai không đánh mất lý do thiết kế khi thay người hoặc đổi phương án.

## 12. Chuẩn bị bằng chứng thay cho những tuyên bố chung

Các mệnh đề như “tất cả đã mã hóa”, “worker chỉ có quyền cần thiết” hoặc “không có rò rỉ dữ liệu” là **tuyên bố cần chứng minh**. Trước review, đối chiếu từng tuyên bố với tài liệu hoặc kết quả kỹ thuật có thể kiểm tra.

| Tuyên bố | Bằng chứng nên có | Điều cần cẩn thận |
| --- | --- | --- |
| API chỉ cho phép đúng tenant | Policy, nơi kiểm tra trong đường thực thi, test chéo tenant | Ẩn nút UI không phải authz |
| Worker quyền tối thiểu | Role/IAM đề xuất, scope credential, network và DB policy | Tên role không chứng minh hành động được phép |
| Dữ liệu được mã hóa | Thiết kế key/KMS, đường truyền, nơi giải mã và quyền khóa | Mã hóa không ngăn người có quyền giải mã quá rộng |
| Không lưu dữ liệu nhạy cảm trong log | Event schema, chính sách lọc, mẫu log thử nghiệm | Error/trace có thể chứa payload ngoài dự tính |
| Thu hồi quyền có hiệu lực | Thiết kế kiểm tra ở API, worker, download gate, kiểm thử latency | Commit ACL không đồng nghĩa link cũ đã mất hiệu lực |
| Lỗi dependency không mở quyền | Bảng fallback, negative test, chaos test dự kiến | Timeout có thể đi nhánh `allow` ngoài ý muốn |
| Có thể rollback | Kịch bản DB schema/job/credential/URL và runbook | Tắt flag không xóa tác động đã phát sinh |

Nếu công việc chưa được triển khai, bằng chứng có thể ở dạng **thiết kế kiểm soát, policy dự kiến và kế hoạch kiểm thử cụ thể**. Không nên giả vờ có kết quả pentest hoặc log runtime khi hệ thống mới nằm trên giấy. Review có thể đưa ra điều kiện “phải có test X trước khi production” thay vì yêu cầu hoàn tất mọi hoạt động ngay tại thời điểm chuẩn bị.

### 12.1. Ma trận traceability

Một bảng liên kết yêu cầu với thiết kế và kiểm thử giúp tránh đứt mạch từ review sang triển khai:

| Requirement | Design control | Implementation owner | Verification | Trạng thái |
| --- | --- | --- | --- | --- |
| SEC-01: Không truy cập chéo tenant | Authz API + worker + storage | Backend/platform | Test đổi tenant, report ID và link | Planned |
| SEC-02: Không giữ quyền admin trong worker | IAM role và DB role riêng | Platform | Policy diff + negative integration test | Planned |
| SEC-03: Xử lý lỗi PDP không fail open | `UNKNOWN` → hoãn/từ chối thao tác nhạy cảm | Backend | Timeout/partition test | Planned |
| SEC-04: Audit xuất dữ liệu | Sự kiện trước/sau publish có correlation ID | Security/observability | Test event và log redaction | Planned |

Đừng nhầm **Planned** với **Verified**. Mỗi mục cần được cập nhật trạng thái dựa trên bằng chứng, không chỉ do người viết tài liệu đánh dấu “done”.

## 13. Chuẩn bị phi chức năng: khả dụng, hiệu năng và ranh giới an toàn

Một kiểm soát có thể đúng về logic nhưng không khả thi nếu làm hệ thống dừng mỗi khi mạng chậm. Ngược lại, một tối ưu hiệu năng có thể phá vỡ kiểm tra quyền bằng cách cache `ALLOW` quá lâu. Review cần có số liệu hoặc ước lượng đầu vào đủ để phân tích đánh đổi:

- Lưu lượng dự kiến, số request đồng thời, khối lượng dữ liệu, giới hạn kích thước.
- Độ trễ chấp nhận được ở thao tác thường và nhạy cảm.
- Phạm vi sẵn sàng của IdP, PDP, KMS, queue, broker và vùng dữ liệu.
- Độ trễ cập nhật quyền và kỳ vọng thu hồi quyền.
- Giới hạn retry, timeout, quota, vòng đời signed URL và job.
- Cách giữ dịch vụ hoạt động suy giảm nhưng không bỏ bất biến bảo mật.

### 13.1. Mẫu phân loại tình huống lỗi

| Sự cố | Ảnh hưởng tới tính năng | Hành vi an toàn đã thiết kế | Điều cần làm rõ |
| --- | --- | --- | --- |
| Không truy cập được IdP | Không tạo được session mới | Không giả định người dùng đã xác thực | Session hiện có có hợp lệ không? |
| PDP timeout | Không kiểm tra được quyền mới | Không cho thực thi hành động nhạy cảm nếu thiếu quyết định tin cậy | Có cache chấp nhận được cho dữ liệu ít nhạy cảm không? |
| KMS lỗi | Không giải mã/ký được | Không tự lưu khóa plaintext hoặc bỏ mã hóa | Chức năng nào có thể tiếp tục chỉ đọc? |
| Queue ngừng hoạt động | Job không thể enqueue | Không thực hiện nửa giao dịch hoặc mất dấu yêu cầu | Idempotency và status hiển thị? |
| Audit pipeline lỗi | Thiếu chứng cứ | Với hành động cần audit bắt buộc, áp dụng chính sách trì hoãn/từ chối phù hợp | Buffer an toàn và reconciliation? |
| Cache quá hạn | Quyết định có thể cũ | Không dùng stale allow cho trường hợp đòi hỏi độ mới | TTL và invalidation có cam kết gì? |
| Rollback schema | Code cũ có thể không đọc được dữ liệu mới | Duy trì tương thích hoặc dừng đường nguy hiểm | Có kế hoạch expand/contract và backup? |

Khi phân tích, phân biệt **lỗi sẵn sàng** với **lỗi bảo mật**: không thể vì sợ gián đoạn mà tự tắt những chốt cần thiết. Các phương án khẩn cấp phải được đánh giá, phân quyền và kiểm toán từ trước.

## 14. Chuẩn bị phương án dữ liệu, privacy và vòng đời

Security design review của một hệ thống có dữ liệu cá nhân nên đặt câu hỏi về **toàn bộ hành trình dữ liệu**, không chỉ endpoint chính. Một bảng dữ liệu tối thiểu:

| Nơi dữ liệu xuất hiện | Dữ liệu cần thiết | Owner | Kiểm soát và vòng đời |
| --- | --- | --- | --- |
| Database vận hành | Thông tin đơn hàng, quan hệ tenant | Data owner | Authz, encryption, backup, retention |
| Queue/job payload | Reference, hành động, scope; tránh dữ liệu gốc nếu không cần | Backend | Publisher/consumer auth, TTL, DLQ |
| Object export | File có dữ liệu cá nhân | Storage owner | Scope theo tenant/actor, TTL, audit, xóa |
| Analytics | Số liệu tổng hợp hoặc dữ liệu giảm định danh | Data/analytics | Mục đích, kiểm tra tái nhận dạng, quyền truy vấn |
| Log/trace | Sự kiện và correlation ID | SRE/security | Masking, quyền truy cập, thời gian lưu |
| Backup | Bản sao phục vụ phục hồi | Platform | Encryption, IAM, kỳ hạn, kế hoạch xử lý sau restore |

Mỗi luồng dữ liệu mới cần trả lời: **tại sao cần thu thập hoặc truyền trường này?** Giảm dữ liệu ngay tại nguồn là biện pháp giảm bề mặt tấn công thường hiệu quả hơn việc mở quyền rộng rồi thêm một lớp che ở giao diện.

## 15. Chuẩn bị nội dung riêng cho hệ thống phân tán

Hệ thống dùng queue, cache, event hoặc read replica cần chỉ rõ **độ mới của dữ liệu có ảnh hưởng đến quyền**. Chuẩn bị các kịch bản:

1. Quyền cấp mới chưa đến read model: người dùng hợp lệ bị từ chối.
2. Quyền thu hồi chưa đến cache: stale allow có thể gây lộ dữ liệu.
3. Grant event đến muộn sau revoke: consumer có thể ghi đè quyền mới bằng quyền cũ.
4. Job xuất bị xếp hàng khi còn quyền nhưng chạy sau lúc quyền hết hạn.
5. Tác vụ idempotent nhưng link tải đã phát vẫn tồn tại sau khi thu hồi.
6. Một vùng mất kết nối với PDP và chỉ còn cache ACL cũ.

Tài liệu cần nêu nguồn sự thật, version/epoch, outbox/inbox nếu áp dụng, kiểm tra quyền tại worker hoặc thời điểm commit và cách phân loại hành động cần độ mới cao. Không bắt hệ thống dùng strong consistency cho mọi số liệu; hãy **áp dụng độ nhất quán tương xứng với hậu quả của stale allow**.

### 15.1. Câu hỏi bắt buộc cho đường bất đồng bộ

Một biểu mẫu job có thể giúp reviewer xác định lỗ hổng:

```yaml
# Mẫu minh họa, chưa phải job được phê duyệt
job_type: customer_export
producer_identity: report-api
consumer_identity: export-worker
subject_source: verified_server_context
authorization_checkpoints:
  - request_creation
  - before_sensitive_export
  - before_publish
tenant_scope: required
expires_after: policy_defined
idempotency: required
retry_limit: bounded
dead_letter_policy: restricted_access
audit_required: true
```

Không coi một trường `authorized: true` trong payload là chứng cứ nếu message có thể được sửa, phát lại hoặc quyền đã đổi. Những điểm kiểm tra sau enqueue cần được định nghĩa rõ để reviewer đánh giá TOCTOU.

## 16. Xác định người tham gia và vai trò trong buổi review

Review chỉ có đội làm tính năng có thể thiếu góc nhìn vận hành hoặc privacy; review chỉ có nhóm security lại có thể bỏ sót ràng buộc nghiệp vụ. Tùy rủi ro, các vai trò phù hợp:

| Vai trò | Đóng góp trước buổi review | Trách nhiệm trong buổi review |
| --- | --- | --- |
| Design owner/Tech lead | Phạm vi, sơ đồ, phương án, open questions | Trình bày, trả lời, cam kết cập nhật thiết kế |
| Backend/API owner | Authz, input, transaction, job, dữ liệu | Chứng minh đường thực thi có thẩm quyền |
| Security architect/reviewer | Khung threat model, yêu cầu an toàn, tiêu chí | Kiểm tra giả định, abuse case và khả năng kiểm chứng |
| Platform/SRE | IAM, mạng, KMS, deployment, telemetry | Kiểm tra khả thi vận hành và trạng thái lỗi |
| Identity/AuthZ owner | Nguồn danh tính/quyền và hợp đồng dịch vụ | Xác nhận mức bảo đảm, revocation, policy semantics |
| Data/privacy owner | Dữ liệu cá nhân, mục đích, lưu giữ | Kiểm tra giới hạn xử lý và vòng đời |
| Business/product owner | Hậu quả nghiệp vụ, hành vi người dùng | Xác nhận mức rủi ro chấp nhận, yêu cầu chức năng |
| Risk approver đúng thẩm quyền | Tiêu chí chấp nhận ngoại lệ | Quyết định chính thức về rủi ro theo quy trình |

Không phải mọi dự án đều cần tất cả vai trò tham dự đồng bộ. Với thay đổi ít rủi ro có thể review bất đồng bộ; với dữ liệu nhạy cảm và ranh giới mới, cần đảm bảo người có thể xác nhận chính sách và những phụ thuộc liên quan được mời đủ sớm.

### 16.1. Phân tách vai trò xem xét và chấp nhận rủi ro

Reviewer có thể xác định “thiết kế còn rủi ro A, đề xuất kiểm soát B”. Điều đó **không tự động cấp quyền** cho reviewer chấp nhận rủi ro thay chủ sở hữu nghiệp vụ hoặc lãnh đạo được ủy quyền. Rủi ro còn lại cần có owner, hậu quả, biện pháp giảm thiểu, thời hạn và quyết định đúng thẩm quyền.

## 17. Gửi tài liệu trước buổi review theo cách dễ phản biện

Một bộ tài liệu đầu vào nên có bản **tóm tắt đủ trong vài phút** và phần chi tiết để kiểm tra khi cần:

1. **Mục tiêu, phạm vi, thay đổi chính** và quyết định mong muốn.
2. **Sơ đồ bối cảnh và data-flow** có ranh giới tin cậy.
3. **Tài sản/dữ liệu/actor/quyền** với owner và mức hậu quả.
4. **Bất biến bảo mật** và abuse cases trọng yếu.
5. **Phương án được chọn, lựa chọn đã loại** và lý do.
6. **Giả định và dependencies** cần xác minh.
7. **Kiểm soát dự kiến, open risk, phương án khi lỗi** và test/telemetry.
8. **Câu hỏi cụ thể cho reviewer** và những quyết định đang bị chặn.

Đặt tên, version và ngày cập nhật tài liệu rõ ràng; nếu sơ đồ được sửa ngay trước buổi review, reviewer cần biết thay đổi ở đâu. Với quy trình bất đồng bộ, ghi ý kiến và phản hồi gắn vào từng luồng/ID để không mất dấu các quyết định.

### 17.1. Không đưa bí mật thật vào gói review

Review có thể yêu cầu hiểu role, key scope và luồng xác thực, nhưng không cần phát tán production token, private key, dữ liệu khách hàng thật, mật khẩu hoặc URL signed còn hiệu lực qua tài liệu. Sử dụng sơ đồ quyền và ví dụ giả định đã giảm nhạy cảm; bằng chứng cấu hình nhạy cảm nên được xem ở kênh có quyền truy cập phù hợp.

### 17.2. Chuẩn bị “decision list”

Thay vì kết thúc tài liệu bằng “mong nhận góp ý”, nêu rõ những câu hỏi cần quyết định:

| ID | Quyết định cần review | Phương án đề xuất | Người có thẩm quyền | Trạng thái |
| --- | --- | --- | --- | --- |
| D01 | Worker có được query DB trực tiếp không? | Không; dùng service/API có scope hoặc role hẹp | Backend + data/security | Open |
| D02 | Độ mới quyền ở thời điểm publish? | Recheck với nguồn đủ mới | AuthZ owner | Open |
| D03 | Cách cấp link tải | URL ngắn hạn; quyền tại download gate nếu cần thu hồi nhanh | Storage/security | Open |
| D04 | Hành vi khi PDP không khả dụng | Không tạo/xuất báo cáo nhạy cảm; hỗ trợ retry | Tech lead + SRE | Open |

Những câu hỏi cụ thể khiến cuộc họp hướng vào **các quyết định có hậu quả**, tránh đi sâu vào chi tiết chưa ảnh hưởng ranh giới bảo mật.

## 18. Lập kế hoạch buổi review và cách ghi nhận kết luận

Một agenda minh họa cho phiên review 60 phút với thay đổi có phạm vi trung bình:

| Khoảng | Nội dung | Kết quả cần có |
| --- | --- | --- |
| 0–5 phút | Mục tiêu, phạm vi, quyết định cần đạt | Mọi người thống nhất đối tượng review |
| 5–15 phút | Sơ đồ luồng và ranh giới tin cậy | Xác nhận thành phần, quyền, đường dữ liệu |
| 15–30 phút | Tài sản, bất biến, abuse case quan trọng | Xác định rủi ro ưu tiên và đường tấn công |
| 30–45 phút | Phương án, trade-off, trạng thái lỗi | Quyết định hoặc câu hỏi cần làm rõ |
| 45–55 phút | Kiểm soát, kế hoạch test, rollout, incident | Điều kiện trước production và bằng chứng |
| 55–60 phút | Tóm tắt quyết định, open action, owner | Không bỏ sót trách nhiệm và thời hạn |

Thời lượng chỉ là gợi ý. Với hệ thống có tác động lớn, review có thể phải chia thành nhiều phiên: xác thực/phân quyền, dữ liệu/riêng tư, vận hành và chuỗi cung ứng. Không ép một kiến trúc phức tạp vào cuộc họp ngắn rồi coi việc “không kịp hỏi” là chấp thuận.

### 18.1. Ghi nhận phát hiện theo mức độ và bằng chứng

Một finding nên mô tả:

```text
Finding ID: F-07
Tình trạng: Open
Mô tả: Export worker dùng credential DB có thể đọc mọi tenant.
Đường tấn công: Chiếm worker -> truy cập bảng dữ liệu tenant khác.
Tài sản: Dữ liệu cá nhân trong kho đơn hàng.
Hậu quả: Rò dữ liệu quy mô lớn, vượt phạm vi người yêu cầu.
Mức độ ưu tiên: Cao (đánh giá theo tiêu chí của tổ chức).
Khuyến nghị: Workload identity riêng; scope query; policy tại DB;
             kiểm tra quyền tại worker; test truy cập chéo tenant.
Owner: Platform + Backend
Điều kiện đóng: Role/IAM và test âm tính được review bằng bằng chứng.
```

Không nên chỉ ghi “cần cải thiện auth”. Một finding không có điều kiện đóng rõ ràng dễ bị hiểu khác nhau khi chuyển sang sprint tiếp theo. Mức độ ưu tiên cần căn cứ xác suất và hậu quả, mức tiếp xúc, khả năng khai thác và kiểm soát hiện có; đừng dùng điểm số giả chính xác khi chưa có dữ liệu.

### 18.2. Phân loại kết quả review

Một tổ chức có thể dùng các nhãn như:

- **Sẵn sàng về mặt thiết kế:** các quyết định trọng yếu đã được xem và không còn vấn đề chặn ở mức thiết kế.
- **Có điều kiện:** phải bổ sung kiểm soát hoặc chứng minh bằng test trước rollout.
- **Cần thiết kế lại:** có vi phạm bất biến hoặc ranh giới kiến trúc chưa giải quyết.
- **Chưa đủ thông tin:** thiếu dữ kiện quan trọng nên chưa thể đưa ra đánh giá.

Những trạng thái này khác với “đã an toàn trong production”. Tình trạng **đã review** không thay thế triển khai chính xác, thử nghiệm, rà soát thay đổi thực tế và quan sát sau release.

## 19. Quản lý rủi ro còn lại và ngoại lệ

Sau khi đã thiết kế nhiều lớp bảo vệ, hệ thống vẫn có thể còn rủi ro. Trách nhiệm của design review là **làm rõ rủi ro và đề xuất quyết định**, không che giấu bằng cách ghi “accepted” trong một dòng không có owner.

### 19.1. Mẫu risk register

| ID | Rủi ro còn lại | Nguyên nhân / giả định | Biện pháp giảm thiểu | Hậu quả nếu xảy ra | Owner / bước tiếp |
| --- | --- | --- | --- | --- | --- |
| R1 | Link tải có thể dùng tiếp sau khi quyền bị thu hồi | Signed URL sống 5 phút, storage không introspect ACL | Giảm TTL, ràng buộc đối tượng, đánh giá download proxy | Rò file trong cửa sổ hợp lệ | Security + storage đánh giá |
| R2 | Delay cập nhật quyền ở cache | Consumer event có độ trễ | Version/TTL, recheck thao tác nhạy cảm | Stale allow nếu quên recheck | AuthZ owner kiểm chứng |
| R3 | Worker cần truy cập một kho dữ liệu rộng | Chưa có API truy vấn scope | Thiết kế IAM/DB role riêng hoặc broker | Một worker bị chiếm đọc nhiều bản ghi | Backend/platform quyết định |

### 19.2. Khi nào phải dừng để thiết kế lại?

Không nên chấp nhận rủi ro qua thủ tục thông thường khi một thiết kế cho phép **bỏ qua phân quyền cốt lõi**, truyền secret cho nguồn không kiểm soát, hoặc thực hiện hành động nguy hiểm theo mặc định khi không xác minh được quyền, trừ trường hợp có quyết định hợp lệ và kiểm soát bù trừ được đánh giá theo quy trình của tổ chức. Những điều kiện bắt buộc từ chính sách hoặc nghĩa vụ áp dụng không thể tự “waive” chỉ vì deadline.

Nếu một rủi ro được chấp nhận có thời hạn, ghi rõ giới hạn, biện pháp bù trừ, dấu hiệu cần dừng và thời điểm xem xét lại. Review không có quyền hợp thức hóa một ngoại lệ ngoài thẩm quyền.

## 20. Ví dụ xuyên suốt: chuẩn bị review cho hệ thống xuất dữ liệu khách hàng

### 20.1. Bối cảnh sản phẩm

Một nền tảng SaaS đa tenant có chức năng tải báo cáo lịch sử giao dịch. Phiên bản cũ trả kết quả đồng bộ, gây timeout khi dữ liệu lớn. Nhóm sản phẩm đề xuất phiên bản mới: API nhận yêu cầu, ghi job vào queue, worker đọc database và tạo tệp CSV trong object storage, sau đó gửi liên kết cho người dùng.

Nhóm phát triển đã có thiết kế happy path, nhưng **chưa có bằng chứng** rằng quyền user còn hiệu lực tại lúc worker chạy, rằng tệp không bị tải bởi tenant khác hoặc rằng lỗi queue không dẫn đến ghi/tạo báo cáo lặp.

### 20.2. Gói review tối thiểu

**Mục tiêu thay đổi:** hỗ trợ xuất dữ liệu lớn mà không làm API timeout. **Tài sản:** dữ liệu cá nhân và lịch sử giao dịch khách hàng, thông tin tenant, quyền export và audit. **Đối tượng sử dụng:** nhân viên có quyền trong tenant, support operator có quyền đặc biệt và worker tự động.

Sơ đồ chi tiết:

```mermaid
flowchart TD
    U[Người dùng tenant A] --> G[Gateway / API]
    G --> S[AuthN/AuthZ: tenant, action, resource]
    S -->|ALLOW| J[Create job với phạm vi và TTL]
    S -->|DENY| X[Chặn và ghi audit]
    J --> Q[(Queue được phân quyền)]
    Q --> W[Worker identity riêng]
    W --> R[Recheck authz / scope]
    R -->|ALLOW| DB[(Kho dữ liệu có policy)]
    R -->|DENY hoặc UNKNOWN| Z[Không xuất và ghi trạng thái]
    DB --> V[Giới hạn trường, số bản ghi và kích thước]
    V --> O[(Object storage có policy)]
    O --> D[Download gate kiểm tra quyền]
    D --> U
    G --> A[(Audit độc lập)]
    W --> A
    D --> A
```

**Ranh giới quan trọng:**

1. Client → API: mọi ID, tenant, phạm vi và request header được coi là dữ liệu chưa tin.
2. API → Queue: chỉ producer có quyền mới tạo job; message có schema, idempotency và thời hạn.
3. Queue → Worker: worker xác minh nguồn, không tự tin trường `authorized=true`.
4. Worker → DB: workload chỉ đọc dữ liệu cần thiết, không sở hữu quyền admin rộng.
5. Worker → Storage: output ràng buộc tenant, loại dữ liệu, TTL và quyền tải.
6. Storage → Người dùng: link có thể bị chuyển tiếp; cần cơ chế bảo đảm người nhận theo yêu cầu rủi ro.

### 20.3. Những câu hỏi chủ dự án phải trả lời trước buổi họp

| ID | Câu hỏi | Bằng chứng cần chuẩn bị |
| --- | --- | --- |
| Q01 | Nếu user A gửi `tenant_id=B`, API và worker phản ứng thế nào? | Policy/flow và negative test dự kiến |
| Q02 | Quyền export bị thu hồi trong lúc job chờ xử lý thì sao? | Vị trí recheck và xử lý job bị từ chối |
| Q03 | Worker dùng IAM/DB credential gì? | Bảng quyền theo workload, scope tài nguyên |
| Q04 | Dữ liệu nằm ở đâu sau khi xuất? | Object storage, backup, log, link và TTL |
| Q05 | Nếu PDP/queue/storage thất bại? | Bảng fail secure, retry và trạng thái giao dịch |
| Q06 | Nếu một signed URL bị chuyển tiếp? | Cơ chế download gate hoặc giới hạn URL |
| Q07 | Ai có thể bật/tắt rollout và hủy job? | Phân quyền, runbook, audit và kill switch |
| Q08 | Nhóm sẽ biết có truy cập trái phép bằng cách nào? | Audit schema, metric, alert và owner |

### 20.4. Phương án được đề xuất

Nhóm chọn worker riêng, queue xác thực, service identity có quyền hẹp, recheck authorization trước khi đọc và trước khi công bố file, quota theo tenant, output có thời hạn và đường tải kiểm tra quyền phù hợp. Để review có thể phản biện, nhóm còn ghi lý do loại bỏ việc dùng database admin của API trong worker và những chi phí thêm của thiết kế mới: độ trễ job, monitoring, xử lý lỗi queue, phiên bản schema và khả năng hủy.

### 20.5. Ma trận test dùng làm điều kiện trước rollout

| Test ID | Hành vi mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Người A yêu cầu xuất dữ liệu của tenant B | API từ chối, không tạo job |
| T02 | Người A đoán ID job của tenant B | Không đọc trạng thái hoặc tải tệp |
| T03 | Quyền bị thu hồi trước khi worker bắt đầu | Worker không đọc/xuất dữ liệu |
| T04 | Quyền bị thu hồi trước khi publish | Không công bố file chưa được phép |
| T05 | Queue giao message trùng | Không tạo hai tác động ngoài chủ đích |
| T06 | Message giả mạo được đưa vào queue | Worker/broker từ chối |
| T07 | Worker không gọi được PDP | Job chờ/từ chối theo chính sách, không fail open |
| T08 | Worker cố đọc ngoài tenant/phạm vi | DB/service policy từ chối |
| T09 | Signed URL được chuyển tiếp sau thu hồi | Hành vi khớp cơ chế thu hồi/TTL đã cam kết |
| T10 | Audit collector gặp lỗi | Hành động tuân thủ chính sách audit bắt buộc |
| T11 | Dữ liệu CSV chứa công thức nguy hiểm khi mở bằng spreadsheet | Có chính sách an toàn đầu ra theo mục đích sử dụng |
| T12 | Tệp lớn hoặc retry liên tục | Quota, timeout và idempotency giới hạn tác động |

**Lưu ý CSV:** việc xuất dữ liệu người dùng nhập vào định dạng có thể được mở bằng công cụ bảng tính tạo rủi ro *formula injection*. Review cần kiểm tra định dạng và cách vô hiệu hóa diễn giải công thức theo quy tắc sản phẩm, đồng thời tránh làm hỏng tính đúng đắn của dữ liệu.

### 20.6. Kết luận review giả định

- **Decision D01:** dùng worker riêng có role tối thiểu.
- **Finding F01:** cần bổ sung kiểm tra quyền khi worker thực thi; chặn rollout đến khi có test T03/T04.
- **Finding F02:** phải quyết định chính sách link tải phù hợp yêu cầu thu hồi, không chỉ chọn TTL vì tiện.
- **Finding F03:** hoàn thiện audit và phương án khi collector lỗi.
- **Open assumption A01:** nguồn PDP có đáp ứng yêu cầu độ mới quyền trong mọi vùng hay không; AuthZ owner xác nhận.
- **Điều kiện triển khai:** review các IAM policy, negative tests, kiểm thử sự cố và runbook hủy job trước production.

Đây là ví dụ minh họa một buổi review có thể kết thúc **có điều kiện**, thay vì “đã xem qua”. Không nên ghi mọi finding đều được đóng khi bằng chứng còn chưa tạo ra.

## 21. Những lỗi phổ biến khi chuẩn bị security design review

| Sai lầm | Hậu quả | Cách chuẩn bị tốt hơn |
| --- | --- | --- |
| Chỉ đưa một slide kiến trúc tổng quát | Không thấy đường dữ liệu, quyền và trust boundary | Cung cấp context + data-flow có ID |
| Đợi code gần xong mới review | Khó thay đổi IAM, database và ranh giới | Review khi quyết định kiến trúc còn mở |
| Chỉ mô tả happy path | Bỏ sót fallback, retry, thu hồi và tấn công | Chuẩn bị abuse case và fault scenario |
| Nói “đã có auth” | Không biết action/resource/tenant được kiểm tra ở đâu | Chỉ rõ PEP/PDP và authz semantics |
| Tất cả service dùng chung credential | Rủi ro một điểm lan rộng | Ma trận workload identity và quyền tối thiểu |
| Không xét data copy và telemetry | Dữ liệu nhạy cảm rò vào log, queue, backup | Lập inventory vòng đời và nơi nhận |
| Coi mã hóa là giải pháp duy nhất | Người có quyền giải mã vẫn đọc quá phạm vi | Phòng vệ nhiều lớp, IAM và policy dữ liệu |
| Không có phương án thay thế | Reviewer khó phân tích trade-off | ADR nêu lựa chọn và lý do |
| Không nêu giả định chưa kiểm chứng | Quyết định dựa trên niềm tin sai | Danh sách assumptions có owner |
| Xem finding là “góp ý tùy chọn” | Không ai thực hiện, không có điều kiện đóng | Action có owner, hạn, bằng chứng |
| Nhầm review approval với chấp nhận rủi ro | Ngoại lệ không đúng thẩm quyền | Phân biệt reviewer với risk approver |
| Bỏ kiểm tra sau khi chỉnh thiết kế | Review bản khác với bản được deploy | Theo dõi version/ADR và kiểm tra lại thay đổi trọng yếu |

## 22. Bài tập thực hành

### Tình huống

Một nhóm triển khai dịch vụ chia sẻ tài liệu cho các tổ chức. Người dùng có thể gửi link tài liệu cho đồng nghiệp; quyền truy cập được cache trong Redis 15 phút. Người nhận có thể xuất bản PDF bằng một worker dùng credential object storage toàn bucket. Mọi service dùng chung một token nội bộ và chỉ kiểm tra xem request có header `X-Tenant-Id` hay không. Link tải sống 24 giờ. Khi Redis lỗi, API mặc định cho phép request để giảm gián đoạn. Dịch vụ gửi sự kiện audit qua queue nhưng không kiểm tra việc message đã được nhận bền vững. Nhóm muốn chạy production trong tuần tới và chỉ chuẩn bị một sơ đồ “Browser → API → DB”.

**Yêu cầu:**

1. Viết phạm vi review 5–8 câu, xác định các quyết định chính cần chốt trước production.
2. Liệt kê ít nhất năm tài sản và hậu quả nếu mất bí mật, toàn vẹn hoặc khả dụng.
3. Vẽ data-flow diagram có ranh giới tin cậy từ client qua API, Redis, worker, storage và audit.
4. Tạo ma trận actor/action/resource cho người sở hữu, đồng nghiệp, tenant admin, worker và support operator.
5. Xác định ít nhất tám abuse case hoặc fault scenario, gồm truy cập chéo tenant, stale allow, link bị chuyển tiếp, Redis outage và worker bị chiếm.
6. Viết ít nhất sáu bất biến bảo mật; chỉ ra mỗi bất biến được thực thi tại thành phần nào.
7. Lập hai phương án xử lý quyền khi Redis lỗi và phân tích hậu quả, không dùng phương án tự cho phép.
8. Viết hai ADR ngắn: một cho quyền workload của worker, một cho thời điểm có hiệu lực của thu hồi quyền.
9. Đề xuất mười ca kiểm thử âm tính, ba chỉ số bảo mật và điều kiện rollout.
10. Phân loại các finding thành chặn phát hành, cần làm trước mở rộng hoặc cải tiến theo kế hoạch; chỉ rõ owner và bằng chứng đóng.

### Gợi ý đối chiếu

Các vấn đề chính gồm tin `X-Tenant-Id` không được xác minh, token nội bộ dùng chung không phân biệt workload, cache `ALLOW` kéo dài và fail open khi Redis lỗi, quyền object storage quá rộng, link tải không có ràng buộc người nhận và audit queue thiếu cơ chế phát hiện mất dữ liệu. Design review phải buộc nhóm giải thích nguồn sự thật của quyền, PEP tại API và download, chính sách của worker khi quyền thay đổi, cách hạn chế IAM, tuổi thọ link và hành vi khi không thể kiểm tra quyền. Kết luận không nên là “đã có Redis và HTTPS nên đủ”; cần ghi điều kiện triển khai và bằng chứng xác minh từng bất biến.

## 23. Checklist trước khi gửi lời mời review

- [ ] Có mô tả mục tiêu nghiệp vụ, phạm vi thay đổi, các quyết định cần xem xét và phần ngoài phạm vi.
- [ ] Có tiêu chí chọn mức độ review theo mức nhạy cảm, hậu quả và ranh giới mới.
- [ ] Đã thống kê tài sản, loại dữ liệu, nơi lưu, nơi truyền và owner liên quan.
- [ ] Có context diagram và data-flow diagram với đường đánh số và trust boundary rõ ràng.
- [ ] Đã liệt kê actor con người, service, tenant, third party, role và quyền cần thiết.
- [ ] Cơ chế xác thực, phân quyền theo đối tượng, nơi thực thi PEP và nguồn sự thật được mô tả.
- [ ] Có danh sách bất biến bảo mật có thể kiểm thử, gắn với đường thực thi.
- [ ] Có abuse cases và đường tấn công ưu tiên theo hậu quả, không chỉ happy path.
- [ ] Đã xem xét mặc định an toàn, fallback, timeout, retry, rollback và tình huống mất kết nối.
- [ ] Đã mô tả queue, cache, job, token, URL và yêu cầu độ mới của quyết định truy cập.
- [ ] IAM, secret, khóa, network egress và quyền dependency/workload được ghi rõ.
- [ ] Dữ liệu cá nhân trong analytics, log, backup, index và export được xem xét theo vòng đời.
- [ ] Có phương án kiến trúc thay thế, trade-off và ADR cho các quyết định trọng yếu.
- [ ] Mọi giả định chưa kiểm chứng có owner và kế hoạch xác minh.
- [ ] Có test plan, negative tests, telemetry, alert và runbook/rollout guardrail.
- [ ] Có danh sách câu hỏi cần quyết định, người có thẩm quyền và tài liệu đọc trước.
- [ ] Có cách ghi finding, mức độ ưu tiên, owner, hạn và điều kiện đóng bằng bằng chứng.
- [ ] Tài liệu được version hóa, không chứa secret hoặc dữ liệu khách hàng thật ngoài kênh phù hợp.
- [ ] Đã phân biệt trạng thái review với phê duyệt rủi ro và với bằng chứng kiểm thử production.
- [ ] Có kế hoạch cập nhật review khi thay đổi ranh giới thiết kế sau cuộc họp.

## 24. Ghi nhớ

**Chuẩn bị security design review là chuẩn bị khả năng kiểm chứng một thiết kế trước khi triển khai**, không phải tạo một bộ slide cho đủ thủ tục. Hãy xác định tài sản và hậu quả, mô tả đường dữ liệu cùng ranh giới tin cậy, làm rõ actor và quyền, viết các bất biến bảo mật, hình dung abuse case và lỗi hạ tầng, rồi đặt những quyết định kiến trúc cần phản biện lên bàn. Một review có giá trị khi mỗi finding đi kèm biện pháp, owner và bằng chứng cần đạt; người triển khai biết chính xác điều gì phải đúng trước khi phát hành, còn người chịu rủi ro biết điều gì vẫn chưa được giải quyết. Mục tiêu cuối cùng là **giảm chi phí sửa sai về sau bằng những quyết định an toàn được xem xét đúng thời điểm và có thể kiểm chứng**.
