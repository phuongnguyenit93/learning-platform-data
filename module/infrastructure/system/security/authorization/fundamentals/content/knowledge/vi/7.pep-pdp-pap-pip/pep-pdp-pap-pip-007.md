# PAP quản lý policy trong kiến trúc Authorization

## 1. PAP là gì?

**Policy Administration Point (PAP)** là thành phần hoặc chức năng **quản lý vòng đời chính sách cấp quyền (authorization policy)**: soạn thảo, kiểm tra, rà soát, phê duyệt, lưu phiên bản, phát hành và thu hồi hoặc khôi phục phiên bản chính sách. PAP bảo đảm các quy tắc dùng để quyết định quyền truy cập được quản trị có kiểm soát.

Trong hệ thống quản lý tài liệu SaaS, một quy tắc có thể phát biểu:

> Người có vai trò `editor` được sửa nội dung tài liệu ở trạng thái `draft` khi tài liệu thuộc tenant hiện hành; người có vai trò `viewer` chỉ được xem tài liệu mà chính sách cho phép.

Khi doanh nghiệp muốn bổ sung quyền xem cho vai trò `reviewer`, câu hỏi của **PAP** là: *Ai được sửa quy tắc? Ai kiểm tra rủi ro? Phiên bản nào đã được phê duyệt, phát hành, đang có hiệu lực? Làm sao quay lại phiên bản cũ nếu phát hiện sai?* Câu hỏi của **PDP** trong lúc người dùng truy cập là: *Yêu cầu cụ thể này được `PERMIT` hay `DENY`?*

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, PAP kết nối việc xây policy theo **chủ thể – hành động – tài nguyên – ngữ cảnh** với RBAC, ABAC, quyền đối tượng, ranh giới tenant, thực thi tại server và các hoạt động kiểm toán, kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của PAP so với **PEP**, **PDP** và **PIP**.
2. Mô tả các bước đưa policy từ bản nháp tới phiên bản có hiệu lực, gồm kiểm thử, phê duyệt và phát hành.
3. Thiết kế mô hình lưu policy có ID, phạm vi áp dụng, phiên bản, trạng thái, lịch sử thay đổi và người chịu trách nhiệm.
4. Bảo vệ chức năng quản trị policy khỏi việc tự nâng quyền, phát hành trái phép và thay đổi không được kiểm toán.
5. Thiết kế cơ chế triển khai, giám sát, rollback và kiểm thử chính sách trong môi trường đa tenant.

## 2. PAP nằm ở đâu giữa PEP, PDP và PIP?

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| **PAP – Policy Administration Point** | Tạo, rà soát, phê duyệt, quản lý phiên bản và đưa policy được phê duyệt đến môi trường đánh giá | Kho policy, trang quản trị, quy trình review và pipeline phát hành |
| **PDP – Policy Decision Point** | Đánh giá yêu cầu dựa vào policy hiện hành và dữ kiện phù hợp, trả về quyết định | Authorization service hoặc policy evaluator |
| **PEP – Policy Enforcement Point** | Chặn/cho phép thao tác tại điểm truy cập theo quyết định cuối | Middleware API, service method, file gateway |
| **PIP – Policy Information Point** | Cung cấp thuộc tính đáng tin cậy về subject, resource và context | IAM, membership store, database tài liệu, nguồn trạng thái MFA |

```mermaid
flowchart LR
    Owner["Người soạn / người phê duyệt"] --> PAP["PAP: quản trị policy"]
    PAP --> Repo["Kho phiên bản đã phát hành"]
    Repo --> PDP["PDP: đánh giá policy"]
    PIP["PIP: role, membership, resource, context"] --> PDP
    Client["Client"] --> PEP["PEP tại server"]
    PEP -->|Yêu cầu kiểm tra quyền| PDP
    PDP -->|PERMIT / DENY / lỗi đánh giá| PEP
    PEP -->|Chỉ khi được phép| Resource["Resource / thao tác nghiệp vụ"]
```

Sơ đồ diễn tả **hai luồng riêng**:

- **Luồng quản trị:** người có thẩm quyền sửa và phê duyệt policy qua PAP, sau đó hệ thống phân phối bản phát hành đến nơi PDP sử dụng.
- **Luồng truy cập:** PEP nhận yêu cầu, PDP đánh giá theo policy đang có hiệu lực và thông tin từ PIP, rồi PEP thực thi quyết định tại server.

PAP **không cần tham gia trực tiếp vào mọi request**. Một hệ thống có thể phát hành policy dưới dạng gói cấu hình tới các PDP cục bộ, hoặc để PDP đọc từ một kho tập trung. Đây là lựa chọn kiến trúc; trách nhiệm quản trị và đánh giá vẫn cần phân biệt.

**Phân biệt quan trọng:** PAP quản lý *quy tắc* nói ai được làm gì; hệ thống IAM hoặc cơ sở dữ liệu membership thường quản lý *thực tế ai đang có vai trò/quyền nào*. Một giao diện quản trị có thể cho phép thay đổi cả hai, nhưng phải kiểm soát và ghi log hai loại thay đổi riêng. Việc gán role `admin` cho An là thay đổi entitlement; việc đổi quy tắc “admin được xuất báo cáo mật khi có MFA” là thay đổi policy.

## 3. PAP quản lý những gì?

Một policy có thể được lưu dưới dạng mã nguồn, YAML/JSON, bảng cấu hình hoặc biểu thức theo ngôn ngữ của engine. Tùy công cụ, PAP cần quản lý một số thuộc tính:

| Trường quản trị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Policy ID** | Nhận diện ổn định một chính sách | `document-access` |
| **Version** | Phân biệt các bản chính sách | `v3`, `v4` |
| **Scope** | Giới hạn nơi có hiệu lực | Service `documents`, tenant `T1`, toàn hệ thống |
| **Actions / resources** | Phân loại thao tác và đối tượng áp dụng | `document:read`, `document:update` |
| **Rules / effects** | Điều kiện dẫn đến `PERMIT` hoặc `DENY` | Editor sửa bản nháp cùng tenant |
| **Default / combining** | Cách xử lý khi không quy tắc nào cho phép hoặc các quy tắc xung đột | Mặc định từ chối; `deny-overrides` |
| **Schema / dependencies** | Các thuộc tính bắt buộc và nguồn dữ liệu | `membership.active`, `document.tenantId` |
| **Owner / approvers** | Đơn vị chịu trách nhiệm và người duyệt | Nhóm bảo mật, nhóm sở hữu nghiệp vụ |
| **Lifecycle status** | Trạng thái quản trị | `draft`, `approved`, `published`, `retired` |
| **Audit metadata** | Ai thay đổi, khi nào, vì sao, liên quan yêu cầu nào | Tác giả, reviewer, ticket thay đổi, thời điểm |
| **Integrity / digest** | Xác nhận đúng nội dung đã được phê duyệt/phát hành | Hash của bản policy bất biến |

Mỗi hệ thống có thể dùng tên trường và trạng thái khác nhau. **Tên và cấu trúc trên là thiết kế minh họa**, không phải một schema bắt buộc của XACML hay một policy engine cụ thể.

### Ví dụ policy minh họa

Giả sử tenant dùng ứng dụng quản lý tài liệu. Policy `document-access` mô tả:

```yaml
# Schema minh họa; không phải cấu hình chạy trực tiếp của một engine cụ thể.
policyId: document-access
version: 4
scope: documents-service
status: draft
defaultEffect: DENY
combiningAlgorithm: deny-overrides

rules:
  - id: deny-cross-tenant
    effect: DENY
    when: resource.tenantId != context.activeTenantId
  - id: deny-inactive-membership
    effect: DENY
    when: subject.membership.active != true
  - id: allow-reviewer-read
    effect: PERMIT
    action: document:read
    when: >-
      subject.membership.tenantId == context.activeTenantId
      and subject.membership.role == reviewer
      and resource.status != deleted
      and resource.classification == internal
```

Ở đây PAP có thể lưu và cho review bản nháp `v4`; chỉ **phiên bản được duyệt và công bố là có hiệu lực** mới được PDP sử dụng. Trường `status: draft` trong ví dụ nhấn mạnh rằng lưu một bản nháp **không tự động cấp quyền**.

Rào chắn tenant cần được thiết kế chắc chắn: nếu không xác minh được tenant hoặc thiếu thuộc tính bắt buộc, hệ thống không được suy luận rằng điều kiện `resource.tenantId != context.activeTenantId` là sai để cho phép. Trình đánh giá có thể trả `INDETERMINATE` khi thiếu dữ liệu; PEP vẫn **không thực thi khi chưa nhận quyết định `PERMIT` hợp lệ**.

## 4. Vòng đời policy do PAP quản lý

Quản lý policy là một vòng đời có phản hồi liên tục, không kết thúc ở nút “Save”.

```mermaid
flowchart TD
    A["Yêu cầu thay đổi nghiệp vụ / bảo mật"] --> B["Soạn policy draft"]
    B --> C["Validate schema, cú pháp, phạm vi"]
    C --> D["Kiểm thử quyết định và phân tích khác biệt"]
    D --> E{"Review và phê duyệt?"}
    E -->|Không| B
    E -->|Có| F["Đóng gói phiên bản bất biến"]
    F --> G["Phát hành theo quy trình kiểm soát"]
    G --> H["PDP nạp/đồng bộ phiên bản"]
    H --> I["Giám sát quyết định và lỗi"]
    I --> J{"Có vấn đề nghiêm trọng?"}
    J -->|Có| K["Rollback về phiên bản đã duyệt"]
    J -->|Không| L["Duy trì; cập nhật khi có yêu cầu mới"]
    K --> I
    L --> A
```

### Bước 1. Tiếp nhận và mô tả yêu cầu

Đầu vào nên là **quy tắc nghiệp vụ có thể kiểm thử**, chẳng hạn: “Reviewer được đọc tài liệu `internal` của tenant mình, không được xuất và không được xem tài liệu `restricted`”. Cần chỉ rõ subject, action, resource, context, ranh giới tenant và hành vi mặc định.

Một yêu cầu thiếu cụ thể như “cho reviewer nhiều quyền hơn” cần được làm rõ trước khi triển khai; nếu áp dụng nguyên văn rất dễ mở rộng permission ngoài ý định.

### Bước 2. Soạn bản nháp và kiểm tra cấu trúc

PAP tiếp nhận bản nháp, xác thực người soạn có quyền sửa policy ở **đúng scope**, kiểm tra schema, cú pháp, action đã tồn tại, resource type, biểu thức điều kiện và những thuộc tính mà PIP có thể cung cấp. Cần phân biệt **lỗi policy** với **yêu cầu bị từ chối hợp lệ**.

Không để một người quản trị của tenant `T1` tạo quy tắc áp dụng cho `T2` hoặc sửa rào chắn toàn cục nếu họ chỉ được phép chỉnh cấu hình trong `T1`.

### Bước 3. Kiểm thử và đánh giá tác động

Trước khi phê duyệt, PAP hoặc pipeline đi kèm cần chạy bộ kiểm thử quyết định, bao gồm cả `PERMIT`, `DENY`, `NOT_APPLICABLE`, lỗi dữ liệu dẫn tới `INDETERMINATE` nếu engine hỗ trợ. Khi đổi `v3` sang `v4`, cần so sánh các yêu cầu đã thay đổi kết quả, đặc biệt **`DENY → PERMIT`** vì đó là quyền vừa được mở rộng.

Kiểm thử chỉ dựa trên vài ví dụ thành công là không đủ. Cần kiểm tra BOLA/IDOR, tenant khác, đối tượng không thuộc quyền, thuộc tính thiếu, role bị thu hồi và đường tải/export ngoài giao diện.

### Bước 4. Review và phê duyệt

Với policy nhạy cảm, nên tách vai trò **người soạn**, **người kiểm tra** và **người phê duyệt phát hành**. Dùng cơ chế *separation of duties* và phê duyệt bởi người hiểu tác động bảo mật/nghiệp vụ. Chỉ cấp quyền duyệt theo phạm vi cần thiết.

Một thay đổi mở rộng quyền đọc dữ liệu cá nhân có thể cần mức phê duyệt cao hơn thay đổi sửa mô tả hoặc thông báo. Nguyên tắc này do tổ chức xác định theo mức rủi ro, không phải mọi thay đổi đều cần cùng số người duyệt.

### Bước 5. Phát hành và phân phối

PAP tạo một **artifact bất biến** gắn với phiên bản/hash đã phê duyệt, sau đó phát hành tới môi trường được phép. Việc **được phê duyệt**, **đã xuất bản** và **đang có hiệu lực ở từng PDP** có thể là các trạng thái khác nhau.

Ví dụ, `v4` đã được phát hành nhưng một PDP tại khu vực khác còn dùng `v3` do đồng bộ chậm. PAP và cơ chế phân phối phải có cách biết **PDP nào đang dùng phiên bản nào**, đưa ra thời hạn đồng bộ và xử lý bất nhất phù hợp với rủi ro.

### Bước 6. Quan sát và xử lý sự cố

Sau phát hành, theo dõi số lượng `PERMIT`/`DENY`, lỗi policy, `INDETERMINATE`, độ trễ PDP, truy cập chéo tenant bị chặn và hành vi bất thường. Khi phát hiện lỗi, có thể **ngừng rollout**, chuyển lại phiên bản đã duyệt, hoặc sửa và phát hành bản mới.

Rollback phải có quy trình và quyền hạn cụ thể; không nên chỉ sửa trực tiếp một file đang chạy mà không tạo dấu vết lịch sử. Nếu phiên bản cũ cũng có lỗ hổng, cần chọn bản phục hồi an toàn hoặc cơ chế vô hiệu hóa thao tác nhạy cảm.

## 5. Phân biệt draft, approved, published và effective

| Trạng thái | Ý nghĩa vận hành | PDP có nên dùng chưa? |
| --- | --- | --- |
| **Draft** | Đang soạn và có thể sửa | **Không** |
| **Validated** | Đạt kiểm tra schema/test đã định nghĩa | **Chưa**; vẫn cần xét phê duyệt |
| **Approved** | Được người có thẩm quyền chấp thuận nội dung | Chỉ sau khi thực sự phát hành theo cơ chế triển khai |
| **Published** | Artifact đã được phát hành tới kho/đường phân phối | Có thể chưa được mọi PDP nạp |
| **Effective / Active** | Đang được PDP dùng trong một môi trường/phạm vi cụ thể | **Có**, khi đúng version và scope |
| **Retired** | Ngừng làm bản được chọn để phát hành mới | Không dùng cho quyết định mới sau khi chuyển phiên bản hoàn tất |

Các nhãn trên là gợi ý thiết kế. Một hệ thống có thể có trạng thái `scheduled`, `paused`, `rolled-back` hoặc quản lý trạng thái ở hệ thống triển khai thay vì bên trong bản policy. Điều thiết yếu là **không nhầm trạng thái quản trị với trạng thái thực thi**.

Một phiên bản được phê duyệt nên **bất biến**: nếu nội dung thay đổi sau review, phải tạo revision mới và yêu cầu phê duyệt lại. Cách này cho phép liên kết chính xác nội dung policy với log đánh giá và sự kiện phê duyệt.

## 6. PAP có thể triển khai theo mô hình nào?

| Mô hình | Cách hoạt động | Điểm cần kiểm soát |
| --- | --- | --- |
| **Policy as Code / Git** | Policy được lưu trong repository, sửa qua pull request, review, kiểm thử và pipeline | Quyền merge/phát hành, kiểm tra CI, version, rollback và bí mật triển khai |
| **PAP quản trị qua giao diện** | Quản trị viên chỉnh rule trong UI, hệ thống lưu revision và phát hành | RBAC cho chức năng admin, audit đầy đủ, chống thao tác trực tiếp bỏ qua approval |
| **API quản trị policy** | Công cụ hoặc hệ thống nội bộ gọi API tạo/duyệt/phát hành | Xác thực mạnh, quyền theo scope, chống ghi đè đồng thời, idempotency và kiểm toán |
| **Kết hợp** | Policy core quản trị qua Git; policy tenant được cấu hình qua UI/API theo giới hạn | Quy tắc kế thừa và ưu tiên, tránh tenant override rào chắn bảo mật chung |

Không có một lựa chọn phù hợp mọi sản phẩm. Điều quan trọng là mọi đường sửa chính sách đều tuân theo **cùng tiêu chuẩn phân quyền, review, validation và audit**, kể cả script hỗ trợ khẩn cấp.

### Chính sách toàn cục và chính sách theo tenant

Một ứng dụng đa tenant có thể cho quản trị viên tenant tạo rule hẹp, ví dụ “Trong `T1`, nhóm `auditor` được đọc báo cáo tổng hợp”. Tuy nhiên:

1. Rào chắn bảo mật toàn cục như **không truy cập chéo tenant** cần được bảo vệ ở phạm vi có thẩm quyền cao hơn.
2. PAP phải kiểm tra quản trị viên chỉ sửa được policy trong **tenant thực sự thuộc quyền quản trị**.
3. Cách phối hợp global và tenant policy cần được định nghĩa; một rule `PERMIT` của tenant không được vô tình vô hiệu `DENY` bắt buộc ở lớp toàn cục.
4. Policy tenant không được sử dụng tùy ý thuộc tính không có nguồn đáng tin cậy từ PIP.
5. Các action nhạy cảm như quản lý policy, thay quyền chia sẻ, đổi owner hoặc xuất dữ liệu mật có thể cần giới hạn thêm và xác thực mạnh.

Nếu cho phép tenant tự tạo biểu thức policy tùy ý, cần phòng ngừa việc biểu thức làm lộ dữ liệu, tiêu tốn quá nhiều tài nguyên hoặc gọi nguồn dữ liệu ngoài phạm vi. Một tập quy tắc cho phép (*allowlist*) hoặc ngôn ngữ chính sách có giới hạn có thể dễ kiểm soát hơn.

## 7. Bảo mật chính PAP: ai được thay đổi quyền?

**PAP là bề mặt tấn công quan trọng:** nếu kẻ tấn công sửa được policy, họ có thể cấp quyền mà không cần xâm nhập từng endpoint. Vì vậy chức năng quản trị policy cũng phải có **authorization policy** và được bảo vệ tại server.

| Rủi ro | Hậu quả | Kiểm soát cần thiết |
| --- | --- | --- |
| Người dùng thường sửa policy | Tự cấp quyền hoặc vô hiệu điều kiện kiểm tra | Chặn API quản trị ở server, role/quyền chuyên biệt, mặc định từ chối |
| Admin tenant A sửa policy tenant B | Truy cập hoặc cấp quyền chéo tenant | Kiểm tra scope từ membership đáng tin cậy và policy ID đích |
| Người soạn tự phê duyệt thay đổi nhạy cảm | Thiếu kiểm soát độc lập | Phân tách trách nhiệm, áp dụng approval theo mức rủi ro |
| Policy bị thay đổi sau phê duyệt | Triển khai nội dung chưa được review | Artifact bất biến, hash/signature hoặc kiểm tra tính toàn vẹn tương đương |
| API phát hành bỏ qua kiểm thử | Rule lỗi hoặc mở rộng quyền ngoài dự tính | Gate kiểm tra schema, test, diff và approval |
| Nhân viên đã bị thu hồi vẫn dùng quyền quản trị cũ | Tiếp tục thay đổi policy | Kiểm tra entitlement hiện hành, phiên hạn ngắn/thu hồi, MFA phù hợp |
| Lộ token hoặc khóa phát hành | Kẻ khác phát hành policy giả | Quản lý bí mật, phân quyền dịch vụ, luân chuyển và ghi nhận truy cập |
| Hành động rollback không được kiểm soát | Khôi phục phiên bản có lỗ hổng | Chỉ được rollback về artifact đã xác minh; kiểm toán quyết định |

Tùy mức nhạy cảm, đường quản trị PAP có thể yêu cầu **MFA, phê duyệt nhiều bên, môi trường cách ly, ký artifact, hạn mức thay đổi**, và giám sát bất thường. Các biện pháp phải gắn với mô hình đe dọa, không nên dựa riêng vào việc ẩn nút chỉnh sửa.

## 8. Ví dụ: thay đổi role reviewer từ v3 lên v4

Giả sử policy `document-access/v3` cho phép `viewer` đọc tài liệu `internal`, `editor` sửa tài liệu nháp. Yêu cầu mới: thêm role `reviewer` được đọc tài liệu `internal` trong tenant của mình; không được sửa, xuất file mật hoặc truy cập tài liệu từ tenant khác.

### Bước 1. Tạo change request rõ ràng

```text
Change ID: AUTHZ-142
Policy: document-access
From: v3
To: v4
Scope: documents-service

Change:
  PERMIT document:read khi:
    membership.active == true
    AND membership.role == reviewer
    AND membership.tenantId == activeTenantId
    AND resource.tenantId == activeTenantId
    AND resource.classification == internal
    AND resource.status != deleted

Unchanged:
  DENY truy cập chéo tenant;
  DENY khi membership hết hiệu lực;
  DENY update/export của reviewer nếu không có rule phù hợp.
```

### Bước 2. So sánh hành vi trước/sau

| Yêu cầu mẫu | v3 | v4 | Điều cần kiểm tra |
| --- | --- | --- | --- |
| Reviewer ở T1 đọc tài liệu `internal` T1 | `DENY` | `PERMIT` | Mở quyền đúng mục tiêu |
| Reviewer ở T1 đọc tài liệu `restricted` T1 | `DENY` | `DENY` | Không mở rộng vào dữ liệu mật |
| Reviewer ở T1 đọc tài liệu T2 | `DENY` | `DENY` | Rào chắn tenant còn nguyên |
| Reviewer ở T1 sửa tài liệu nháp T1 | `DENY` | `DENY` | Action mới chỉ là read |
| Reviewer có membership hết hiệu lực | `DENY` | `DENY` | Thu hồi vẫn có hiệu lực |
| Editor ở T1 sửa tài liệu nháp hợp lệ | `PERMIT` | `PERMIT` | Không gây hồi quy quyền cũ |

Khi kiểm tra **chuyển từ `DENY` sang `PERMIT`**, người review cần xác nhận đó thực sự là hành vi mong muốn. Một policy mới có thể có lỗi dù tất cả ca `PERMIT` cũ vẫn vượt qua.

### Bước 3. Duyệt, phát hành và xác nhận phiên bản hiệu lực

Giả sử bản `v4` qua kiểm thử. Người có quyền quản trị gửi yêu cầu phê duyệt; reviewer có thẩm quyền chấp thuận; pipeline xuất bản artifact gắn phiên bản và digest; PDP nạp và phản hồi trạng thái. Chỉ sau khi xác minh đúng phiên bản, nhóm vận hành mới kết luận `v4` đã có hiệu lực ở các service yêu cầu.

```mermaid
sequenceDiagram
    actor Author as Người soạn
    actor Approver as Người duyệt
    participant PAP as PAP / kho policy
    participant CI as Validation và kiểm thử
    participant PDP as PDP
    participant PEP as API / PEP
    Author->>PAP: Gửi draft v4
    PAP->>CI: Validate và test v4
    CI-->>PAP: PASS + báo cáo khác biệt
    PAP->>Approver: Yêu cầu review
    Approver->>PAP: Phê duyệt digest của v4
    PAP->>PDP: Phát hành artifact v4
    PDP-->>PAP: Đã nạp v4 / trạng thái
    PEP->>PDP: Check quyền truy cập
    PDP-->>PEP: Decision + policyVersion=v4
```

Ví dụ này mô tả các bước tổng quát; thực tế một PDP có thể lấy policy từ kho qua cơ chế *pull* thay vì PAP trực tiếp đẩy bản phát hành. Phê duyệt cũng có thể diễn ra qua pull request, workflow nội bộ hoặc hệ thống quản trị riêng.

## 9. Pseudocode kiểm soát phát hành policy

Ví dụ TypeScript sau minh họa **các chốt kiểm soát** của PAP. Những hàm bên ngoài là giao diện giả định; ứng dụng cần triển khai chúng cùng cơ sở dữ liệu, kiểm soát quyền, transaction và cơ chế phân phối:

```ts
type PolicyRevision = {
  policyId: string;
  version: number;
  scope: { kind: "global" } | { kind: "tenant"; tenantId: string };
  authorId: string;
  digest: string;
  state: "draft" | "validated" | "approved" | "published";
};

type Actor = {
  id: string;
  mfaVerified: boolean;
};

async function approvePolicyRevision(
  actor: Actor,
  policyId: string,
  version: number,
  expectedDigest: string,
) {
  // Lấy actor từ phiên đã xác thực, không từ request body tự khai.
  if (!actor.mfaVerified) throw new ForbiddenError();

  return withPolicyTransaction(async (tx) => {
    const revision: PolicyRevision = await tx.lockRevision(policyId, version);
    if (!(await tx.canApprovePolicy(actor.id, revision.scope))) {
      throw new ForbiddenError();
    }
    if (revision.authorId === actor.id) {
      throw new ForbiddenError("Separate reviewer required");
    }
    if (revision.state !== "validated" || revision.digest !== expectedDigest) {
      throw new ConflictError("Revision changed or not validated");
    }
    if (!(await tx.validationPassed(revision.policyId, version, revision.digest))) {
      throw new ConflictError("Validation evidence missing");
    }

    await tx.markApproved({
      policyId,
      version,
      digest: revision.digest,
      approvedBy: actor.id,
    });
    await tx.appendAudit({
      event: "policy.approved",
      policyId,
      version,
      actorId: actor.id,
      digest: revision.digest,
    });
  });
}
```

Đoạn mã tập trung vào bước **approval**. Một bước **publish** riêng phải xác minh revision đã được phê duyệt, đúng artifact/digest, actor có quyền phát hành, môi trường/scope hợp lệ và kế hoạch rollout; đồng thời lưu dấu vết đầy đủ. Nếu phát hành tới nhiều PDP không đồng bộ, cần theo dõi trạng thái từng nơi; không tuyên bố hoàn thành chỉ vì lệnh publish đã được gửi.

Trình tự lock, ghi audit và đánh dấu trạng thái cần có tính nhất quán theo thiết kế lưu trữ. Trong môi trường thực tế, phải bảo đảm việc thay đổi nội dung sau khi validate không thể tái sử dụng bằng chứng kiểm thử hoặc approval của digest cũ.

## 10. Quản lý triển khai, đồng bộ và khôi phục

PAP quản trị policy nhưng **PDP là nơi dùng policy để đánh giá**. Điều này làm phát sinh một số vấn đề vận hành:

### Phân phối và tính nhất quán

- **Pin version:** request hoặc log của PDP cần xác định được policy version đã dùng. Tránh một request áp dụng lẫn phần từ `v3` và phần từ `v4` do cập nhật cấu hình dở dang.
- **Atomic activation:** nạp và kiểm tra một gói policy hoàn chỉnh trước khi kích hoạt bản mới, không phục vụ từ cấu hình nửa cũ nửa mới.
- **Rollout có quan sát:** có thể dùng staging, canary hoặc triển khai theo nhóm PDP; theo dõi tỷ lệ lỗi/decision và xác nhận phiên bản đã nạp.
- **Timeout hoặc không nạp được policy:** PDP/PEP không được mặc định cho phép yêu cầu; cần báo lỗi và xử lý an toàn theo hợp đồng hệ thống.
- **Policy và PIP schema:** nếu `v4` cần trường `resource.classification`, phải kiểm tra mọi PDP/PIP mục tiêu cung cấp và hiểu thuộc tính đó trước khi phát hành.

### Rollback an toàn

Nếu `v4` vô tình mở quyền xem tài liệu mật, PAP cần khả năng chuyển về một artifact đã phê duyệt, theo dõi PDP đã áp dụng trạng thái phục hồi, đồng thời ghi lại người thực hiện, lý do và thời điểm. Nếu không thể bảo đảm an toàn ngay lập tức, có thể tạm chặn action nhạy cảm bằng một biện pháp được thiết kế sẵn.

Rollback **không tự thu hồi dữ liệu đã bị đọc/trích xuất**, nên phản ứng sự cố còn cần kiểm toán các quyết định và truy cập đã xảy ra trong khoảng thời gian phiên bản lỗi có hiệu lực.

### Cache

Policy có thể được cache tại PDP để giảm độ trễ, nhưng cần có thời gian sống, cơ chế cập nhật/invalidation và phiên bản rõ ràng. **Cache policy** (tập quy tắc) khác **cache quyết định** (`PERMIT`/`DENY` theo request); hai loại có rủi ro khác nhau. Quyền hoặc trạng thái tài nguyên thay đổi ở PIP cũng có thể làm một decision được cache trở nên không còn hợp lệ.

## 11. Kiểm toán các thay đổi policy

Việc thay đổi policy là sự kiện có tác động đến quyền của nhiều chủ thể. Nên tách:

1. **Audit quản trị:** ai tạo/sửa/duyệt/xuất bản/rollback policy, phiên bản và digest nào, phạm vi nào, lý do và kết quả.
2. **Audit quyết định truy cập:** subject, action, resource, tenant, quyết định, phiên bản policy được PDP sử dụng và mã lý do phù hợp.

Ví dụ log quản trị policy (minh họa):

```json
{
  "event": "policy.published",
  "policyId": "document-access",
  "version": 4,
  "scope": "documents-service",
  "artifactDigest": "sha256:<digest>",
  "actorId": "policy-publisher-7",
  "approvedBy": "security-reviewer-2",
  "changeId": "AUTHZ-142",
  "result": "SUCCESS"
}
```

Digest trong ví dụ là chỗ dành cho giá trị hash thực tế, không phải chuỗi hash hợp lệ để sử dụng. Nhật ký cần gắn với nguồn sự thật về sự kiện phát hành, có thời gian và mã tương quan trong triển khai thực tế.

Tránh ghi access token, khóa ký, bí mật kết nối hay dữ liệu nhạy cảm không cần thiết. Bảo vệ log để người không có quyền không thể xóa hoặc sửa dấu vết. Có thể cần lưu **cả lịch sử thay đổi policy** và **policy version thực sự được sử dụng** để điều tra một quyết định `PERMIT` bất thường.

## 12. Kiểm thử PAP và cơ chế quản trị policy

Nên kiểm tra không chỉ tính đúng đắn của biểu thức policy mà cả **đường quản trị và đường phân phối**.

| Ca kiểm thử | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| User thường cố tạo policy | Gọi API quản trị trực tiếp | Từ chối tại server, không lưu bản nháp |
| Admin tenant T1 sửa policy của T2 | Đổi `tenantId` / `policyId` trong request | Từ chối, không vượt scope |
| Người soạn tự duyệt bản nhạy cảm | Cùng actor làm author và approver | Bị chặn theo quy trình separation of duties |
| Dùng bản draft để ra quyết định | Tạo draft `v4` chưa publish | PDP tiếp tục dùng bản active hợp lệ |
| Sai cấu trúc policy | Trường action/resource hoặc biểu thức không hợp lệ | Validation lỗi; không được phát hành |
| Thêm `PERMIT` chéo tenant | Viết rule rộng hơn policy nền | Kiểm thử bất biến thất bại, chặn phát hành |
| Sửa policy sau khi được duyệt | Nội dung đổi, digest khác | Approval cũ không còn hiệu lực |
| Phát hành không có approval | Bỏ qua API approve | Publish bị từ chối |
| PDP không thể nạp bản mới | Schema không tương thích, lỗi phân phối | Báo trạng thái lỗi; không dùng policy lỗi để cấp quyền |
| Rollout một phần | Một PDP còn v3, PDP khác v4 | Có thể quan sát phiên bản từng PDP; thực hiện kế hoạch khắc phục |
| Policy nhạy cảm thay đổi kết quả | So sánh `DENY → PERMIT` giữa v3/v4 | Có báo cáo khác biệt để reviewer đánh giá |
| Rollback | Khôi phục artifact đã phê duyệt | Version active thay đổi đúng; có log và xác nhận hiệu lực |
| Membership bị thu hồi | Role dùng bởi một policy không còn hiệu lực | PIP/PDP/PEP không cấp quyền ngoài độ trễ thu hồi được chấp thuận |
| Lỗi PAP trong lúc người dùng truy cập | PAP không hoạt động, PDP vẫn có policy active đáng tin cậy | PDP có thể tiếp tục đánh giá theo kiến trúc đã thiết kế; không tự cấp quyền mới |

Một **bất biến bảo mật** quan trọng cần kiểm tra xuyên suốt mọi phiên bản là:

```text
Với mọi người dùng chỉ có membership tại tenant T1,
với mọi tài nguyên chỉ thuộc tenant T2,
không policy tenant nào được biến yêu cầu truy cập thành PERMIT
trừ khi có cơ chế chia sẻ liên tenant được cho phép rõ ràng.
```

Có thể dùng test bảng quyết định, property-based test và kiểm thử tích hợp với API thực tế. **PAP có thể kiểm thử policy bằng mô phỏng**, nhưng quyết định mô phỏng không thay thế kiểm tra tại PEP ở runtime.

## 13. Bài tập vận dụng

Một ứng dụng quản lý chi phí có policy `expense-approval/v2`:

- `employee` chỉ được xem chi phí của mình trong tenant.
- `manager` được duyệt chi phí của nhân viên trong tenant khi giá trị không vượt `approvalLimit`.
- `finance_admin` được xem và xuất báo cáo chi phí của tenant khi MFA hợp lệ.
- Không role nào được truy cập chi phí của tenant khác.

Yêu cầu mới: thêm role `auditor` được xem báo cáo tổng hợp nhưng không được xuất dữ liệu chi tiết.

Hãy thiết kế một quy trình PAP cho `v3`:

1. Xác định **policy ID, scope, owner, author, approver** và quyền quản trị cần thiết.
2. Viết điều kiện `PERMIT` dành riêng cho `auditor`, bảo đảm không mở quyền `export`, `approve` và không truy cập chéo tenant.
3. Lập bảng so sánh trước/sau cho ít nhất tám trường hợp, gồm cả `DENY → PERMIT`, dữ liệu ngoài tenant, vai trò hết hiệu lực, mức nhạy cảm và MFA.
4. Mô tả đường đi `draft → validation → approval → publish → effective`; giải thích vì sao không được dùng bản draft ở PDP.
5. Chỉ ra ít nhất ba dữ kiện kiểm toán cần lưu khi phát hành và khi một PDP tính quyết định.
6. Đề xuất cách phát hiện và rollback nếu `v3` vô tình cho `auditor` xuất dữ liệu chi tiết.

**Gợi ý tự đối chiếu:** nếu quyền mới chỉ là `report:read-summary`, việc thêm `PERMIT` cho role `auditor` không được tự động áp dụng sang `report:export-detail`. Các rào chắn tenant phải giữ nguyên. Người review cần nhìn thấy mọi khác biệt quyết định giữa v2 và v3; bản có hiệu lực tại PDP phải có version rõ ràng và bằng chứng đã phê duyệt.

## 14. Ghi nhớ

**PAP chịu trách nhiệm quản trị policy**, từ lúc đề xuất và soạn thảo tới phê duyệt, phát hành, theo dõi và khôi phục. **PDP đánh giá**, **PEP thực thi**, còn **PIP cung cấp dữ kiện đáng tin cậy** để đánh giá. Việc sửa policy có khả năng thay đổi quyền của cả hệ thống, vì thế PAP cần kiểm soát quyền quản trị theo scope, kiểm thử trường hợp bị từ chối, quản lý phiên bản bất biến, tách trách nhiệm phê duyệt, bảo vệ đường phân phối và ghi log đầy đủ. Chỉ policy đã được phát hành đúng quy trình và đang có hiệu lực mới được dùng để quyết định một yêu cầu truy cập tại server.
