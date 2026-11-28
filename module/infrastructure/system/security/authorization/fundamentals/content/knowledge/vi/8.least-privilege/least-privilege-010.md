# Thu hồi quyền dư trong nguyên tắc Least Privilege

## Mục tiêu học tập

**Thu hồi quyền dư** (revocation of excessive or unnecessary privileges) là quá trình phát hiện và loại bỏ những quyền truy cập **không còn cần thiết, vượt phạm vi nhiệm vụ hoặc tồn tại lâu hơn thời hạn được phê duyệt**. Đây là phần thiết yếu của **least privilege**: chỉ cấp quyền tối thiểu cần thiết chưa đủ; khi công việc, vai trò hoặc ranh giới tài nguyên thay đổi, quyền cũng phải được thu hẹp hoặc kết thúc.

Trong một nền tảng học tập nhiều tổ chức (tenant), giảng viên An từng được phân công chấm bài tại khóa học `course-42` thuộc tenant A. Sau khi học kỳ kết thúc, An không còn nhiệm vụ chấm bài, nhưng quyền `submission:grade` vẫn còn. Nếu hệ thống giữ quyền này vô thời hạn, tài khoản An có thể tiếp tục sửa điểm, dù việc cấp quyền ban đầu là hoàn toàn hợp lệ.

Sau bài học, bạn có thể:

1. Phân biệt **quyền dư**, quyền hợp lệ đang sử dụng và quyền cần giữ cho nhiệm vụ hiếm gặp hoặc khẩn cấp.
2. Tìm nguồn quyền hiệu lực từ **role, nhóm, grant trực tiếp, quan hệ với đối tượng, chính sách ABAC và quyền ở cấp tenant**.
3. Thiết kế quy trình phát hiện, đánh giá, phê duyệt và thu hồi quyền có thể kiểm toán.
4. Hiểu sự khác biệt giữa **thu hồi grant** và **chặn truy cập thực tế** qua session, token, cache, API, job nền và đường dẫn tải file.
5. Thực thi thu hồi an toàn trên server, xử lý truy cập đồng thời và kiểm thử chống truy cập tiếp sau khi thu hồi.

## 1. Quyền dư là gì?

Một quyền chỉ thực sự phù hợp khi nó cần thiết cho **chủ thể, hành động, tài nguyên và ngữ cảnh** đang xét:

```text
authorize(subject, action, resource, context) -> Permit | Deny
```

Ví dụ:

| Thành phần | Khi còn nhiệm vụ | Sau khi kết thúc nhiệm vụ |
| --- | --- | --- |
| Subject | An, trợ giảng tenant A | Vẫn là An, tài khoản có thể còn hoạt động |
| Action | `submission:grade` | Không còn cần action chấm bài |
| Resource | Bài nộp của `course-42` | Khóa học đã bàn giao |
| Context | Trong học kỳ, được phân công | Học kỳ kết thúc, assignment đã thu hồi |
| Kỳ vọng | `Permit` nếu đáp ứng chính sách | `Deny` cho hành động không còn được ủy quyền |

**Quyền dư** có thể xuất hiện ngay lúc cấp (quyền quá rộng), sau khi công việc thay đổi (quyền tồn dư), hoặc khi chính sách cho phép nhiều hơn mức người dùng thật sự cần. Nên phân biệt:

- **Excessive privilege:** quyền rộng hơn yêu cầu nghiệp vụ, ví dụ `tenant_admin` cho người chỉ cần cập nhật khóa học.
- **Stale privilege:** quyền từng hợp lệ nhưng không còn cần thiết, ví dụ giáo viên đã rời nhóm dự án vẫn có `course:update`.
- **Orphaned access:** quyền của tài khoản, khóa API, service account hoặc nhóm không còn chủ sở hữu/trách nhiệm vận hành rõ ràng.
- **Privilege creep:** quyền tích lũy qua nhiều dự án, đợt hỗ trợ hoặc lần thay vai trò mà không được gỡ quyền cũ.
- **Standing privilege:** quyền đặc biệt có hiệu lực thường trực dù công việc chỉ cần kích hoạt trong thời gian ngắn.

Không phải mọi quyền ít dùng đều là quyền dư. Quyền phục hồi sự cố hiếm khi sử dụng có thể chính đáng; nên giữ qua **quy trình riêng có kiểm soát**, với phạm vi, thời hạn, trách nhiệm, phương thức kích hoạt và audit rõ ràng, thay vì xóa dựa vào một chỉ số duy nhất.

## 2. Thu hồi quyền là một quyết định quản trị và một yêu cầu thực thi

Có hai việc cần đạt được:

1. **Quyết định nguồn quyền:** grant, membership, quan hệ, role hoặc policy gây ra quyền dư phải được thay đổi hoặc hết hiệu lực theo đúng quy trình.
2. **Thực thi kết quả:** mọi đường truy cập còn lại phải không cho phép hành động trái quyền, kể cả khi người dùng đã đăng nhập, có token cũ, mở sẵn giao diện hoặc đã tạo một job trước đó.

Ví dụ, sau khi gỡ role `editor` của An ở tenant A, trang quản trị hiển thị role mới đúng. Nhưng một JWT tự chứa cấp trước khi gỡ vẫn mang claim `editor` và API tin claim đó suốt nhiều giờ. Về mặt quản trị role đã bị thu hồi, nhưng **quyền thực tế chưa chắc đã bị chặn**.

Vì thế, quy trình thu hồi phải định nghĩa rõ:

- **Quyền nào** bị thu hồi: action, role, membership, grant trên đối tượng hoặc capability.
- **Trong phạm vi nào**: đối tượng, dự án, tenant hay toàn hệ thống.
- **Từ lúc nào** quyền phải mất hiệu lực.
- **Thành phần nào** thực thi và làm mới trạng thái quyền.
- **Bằng chứng nào** cho thấy truy cập sau thu hồi bị từ chối.

## 3. Tìm đúng nguồn của quyền hiệu lực

Không thể thu hồi hiệu quả nếu chỉ xóa một permission trực tiếp trong khi quyền còn đến từ role hoặc nhóm khác.

Ví dụ An có quyền đọc báo cáo theo nhiều đường:

```mermaid
flowchart TD
    U[User An] --> M[Membership tenant A]
    U --> G[Nhóm học vụ]
    U --> D[Grant trực tiếp cho report:read]
    M --> R[Role analyst]
    G --> GR[Group permission report:read]
    R --> RP[Role permission report:read]
    D --> P[Quyền đọc báo cáo]
    GR --> P
    RP --> P
```

Nếu thu hồi **một** grant trực tiếp nhưng An vẫn thuộc nhóm học vụ, kết quả đánh giá quyền có thể vẫn là `Permit`. Hệ thống phải xác định toàn bộ **nguồn tạo ra quyền hiệu lực** (effective permissions).

| Nguồn quyền | Ví dụ | Cách thu hẹp/thu hồi |
| --- | --- | --- |
| Role gán trực tiếp | `editor` ở tenant A | Gỡ role tại membership của tenant A |
| Group/nhóm | Nhóm `report_reviewers` có quyền xem báo cáo | Gỡ thành viên khỏi nhóm hoặc sửa quyền nhóm, tùy phạm vi ảnh hưởng |
| Grant trực tiếp | `document:read` trên `doc-42` | Thu hồi grant của đúng subject/resource |
| ACL/chia sẻ | Tài liệu chia sẻ cho một người hoặc nhóm | Gỡ entry ACL hoặc quyền chia sẻ |
| Quan hệ sở hữu/phân công | An là reviewer của `course-42` | Cập nhật quan hệ reviewer/assignment |
| Chính sách ABAC | `department=sales` được xem dashboard | Cập nhật thuộc tính đúng sự thật hoặc chính sách theo nhiệm vụ; không “giả” thuộc tính để lách quyền |
| Tenant membership | An còn thuộc tenant B dù đã chuyển bộ phận | Thu hồi membership trong tenant B |
| Service credential/capability | API key, token tải hoặc liên kết chia sẻ | Vô hiệu hóa/thu hồi credential hoặc scope thích hợp |

**Cần phân biệt sửa chính sách toàn cục và thu hồi quyền của một người.** Nếu chỉ An không còn cần đọc báo cáo, không nên xóa permission `report:read` khỏi role `analyst` của tất cả nhân viên. Hãy thay đúng nguồn quyền của An, trừ khi kết quả rà soát xác định **cả role** đang bị cấp quá rộng.

### Một nguồn quyền có thể tác động nhiều người

Khi gỡ `report:export` khỏi role `tenant_admin`, mọi người đang giữ role đó có thể mất quyền xuất. Đây có thể là mục đích bảo mật đúng, nhưng cần đánh giá các tác động nghiệp vụ và có người phê duyệt thay đổi policy. Với quyền nhóm, phải phân biệt **gỡ một thành viên** với **gỡ quyền của nhóm**.

### Thứ tự ưu tiên khi có nhiều policy

Một số policy engine có quy tắc kết hợp giữa `Permit`, `Deny`, `NotApplicable` và `Indeterminate`. Không nên giả định “xóa một dòng grant” chắc chắn tạo `Deny` nếu vẫn còn đường cấp quyền khác. Phải hiểu semantics của engine, quy tắc kế thừa và thứ tự ưu tiên chính sách, rồi kiểm tra **quyền hiệu lực sau thay đổi**.

## 4. Phân biệt quyền dư với quyền cần thiết

Việc tìm quyền ít sử dụng là tín hiệu tốt để rà soát, nhưng **không đủ để ra quyết định thu hồi**. Ví dụ người phụ trách khôi phục dữ liệu chỉ dùng quyền mỗi quý, người hỗ trợ sự cố có nhiệm vụ đột xuất, hoặc nhóm chuyên trách cần xem audit khi điều tra.

Một bảng đánh giá có thể gồm:

| Tiêu chí | Câu hỏi rà soát |
| --- | --- |
| Nhiệm vụ hiện tại | Công việc nào đang yêu cầu quyền này? |
| Chủ sở hữu | Người/quản lý nào xác nhận nhiệm vụ đó? |
| Action | Có cần `delete`/`export` hay chỉ `read`/`comment`? |
| Resource | Có thể thu hẹp xuống một khóa học, tài liệu hoặc dataset không? |
| Tenant | Quyền có bị mở rộng sang tenant không liên quan không? |
| Thời hạn | Có thể cấp tạm hoặc JIT thay vì thường trực không? |
| Hoạt động sử dụng | Khi nào quyền được sử dụng gần nhất? Có thể giải thích được không? |
| Rủi ro | Nếu tài khoản bị chiếm, phạm vi ảnh hưởng của quyền này là gì? |
| Phụ thuộc | Có integration, job định kỳ hoặc luồng khôi phục thật sự cần quyền không? |

Ví dụ khi An rời dự án, quyết định phù hợp có thể là **thu hồi ngay role `editor` của dự án**, nhưng giữ role `viewer` trong tenant nếu An vẫn là người học hoặc nhân viên của tenant đó.

Thu hồi nên được thực hiện **theo đúng phạm vi thay đổi**, tránh tự động khóa tài khoản hoặc xóa mọi permission khi chỉ cần giảm một quyền riêng.

## 5. Những sự kiện nên kích hoạt rà soát hoặc thu hồi

Thu hồi quyền dư cần gắn vào vòng đời tổ chức và tài nguyên, thay vì chỉ kiểm tra định kỳ khi có thời gian.

| Sự kiện | Quyền cần xét | Thời điểm/nguyên tắc |
| --- | --- | --- |
| Nhân viên nghỉ việc | Session, membership, role, credential và access của người đó | Theo thời điểm chấm dứt được phê duyệt, có luồng khẩn cấp khi cần |
| Chuyển bộ phận | Role, group và quyền thuộc bộ phận cũ | Rà soát quyền cũ và cấp phạm vi mới |
| Kết thúc khóa học/dự án | Quyền editor, reviewer, grader trên đối tượng | Gỡ assignment/grant khi nhiệm vụ kết thúc |
| Hết thời hạn hỗ trợ | Admin tạm, quyền debug/export và JIT | Tự hết hạn, xác minh đã mất hiệu lực |
| Tenant membership chấm dứt | Quyền của user trong đúng tenant đó | Thu hồi tenant-scoped grants và quyền kế thừa |
| Service đã nghỉ dùng | API key, workload identity, secret, permission DB | Vô hiệu hóa credential và gỡ quyền tài nguyên |
| Lỗi cấp quyền quá rộng được phát hiện | Grants/policy gây vượt quyền | Đánh giá tác động, ưu tiên thu hẹp hoặc thu hồi khẩn cấp |
| Đối tượng chuyển trạng thái | Quyền sửa bản nháp, quyền xuất dữ liệu tạm | Re-evaluate theo status/ownership, cập nhật grant nếu cần |
| Review định kỳ | Role hiếm dùng, quyền lâu dài, group lớn | Xác nhận, giảm phạm vi hoặc thu hồi có audit |

Mỗi tổ chức có thể đặt mức ưu tiên và thời hạn xử lý khác nhau. Các quyền có thể xóa dữ liệu, cấp role, tải dữ liệu nhạy cảm hoặc vượt tenant thường cần quy trình nhanh và xác minh nghiêm ngặt hơn.

## 6. Thiết kế quy trình thu hồi có thể kiểm chứng

Một quy trình thực tế có thể gồm các bước:

1. **Phát hiện:** hệ thống IAM, audit, job rà soát, quản lý nhân sự hoặc chủ sở hữu tài nguyên phát hiện quyền cần kiểm tra.
2. **Xác nhận phạm vi:** xác định subject, action, resource, tenant, grant ID, nguồn quyền, thời điểm thu hồi và phụ thuộc.
3. **Ra quyết định:** người có thẩm quyền xác nhận thu hồi theo policy; ngoại lệ được ghi lý do, người phê duyệt và ngày hết hạn.
4. **Thực hiện ở nguồn quyền:** xóa/gỡ membership, role, ACL hoặc đánh dấu grant bị thu hồi trong dữ liệu tin cậy; không chỉ cập nhật giao diện.
5. **Phát tán hiệu lực:** vô hiệu hóa session hoặc credential thích hợp, làm mới cache, đánh giá job và quyền tải file đang còn hiệu lực.
6. **Xác minh:** truy vấn quyền hiệu lực và gửi yêu cầu kiểm thử sau thu hồi để chắc chắn action không được thực hiện.
7. **Ghi audit và theo dõi:** lưu ai yêu cầu, ai phê duyệt, grant nào thay đổi, thời điểm, kết quả và các sự cố phát tán.

Sơ đồ:

```mermaid
flowchart TD
    A[Phát hiện grant có thể dư] --> B[Xác định nguồn quyền và phạm vi]
    B --> C{Còn cần cho công việc?}
    C -->|Có và được xác nhận| D[Giữ với giới hạn hoặc thời hạn rõ]
    C -->|Không| E[Phê duyệt hoặc áp quy tắc thu hồi]
    E --> F[Cập nhật nguồn quyền tin cậy]
    F --> G[Đồng bộ hiệu lực token cache session job]
    G --> H[Kiểm tra quyền hiệu lực và API thực tế]
    H -->|Chưa bị chặn| I[Điều tra nguồn cấp khác hoặc dữ liệu cũ]
    I --> G
    H -->|Đã bị chặn| J[Ghi nhận kết quả và đóng yêu cầu]
```

**Điểm kết thúc thực sự** là quyền không còn cho phép truy cập trái phạm vi. Một lệnh API “revoke succeeded” chỉ chứng minh **thao tác cập nhật grant** thành công, chưa chứng minh mọi điểm thực thi đã quan sát thay đổi.

### Thu hồi thường xuyên và thu hồi khẩn cấp

- **Thường xuyên:** trong quy trình rời dự án, hết kỳ phân công hoặc rà soát định kỳ; có thể lên lịch và thông báo người liên quan.
- **Khẩn cấp:** khi có nguy cơ tài khoản bị chiếm, khóa bị lộ hoặc grant gây lộ dữ liệu; cần cơ chế chặn nhanh, vô hiệu hóa session/token phù hợp và tăng giám sát.

Trong trường hợp cấp quyền quá rộng đang bị khai thác, không nên chờ chu kỳ review tiếp theo. Sau khi chặn, cần rà soát các thao tác đã xảy ra và dữ liệu có thể bị ảnh hưởng theo quy trình ứng phó sự cố của hệ thống.

## 7. Quyền đã thu hồi nhưng vẫn còn hiệu lực: những đường dễ sót

### 7.1. Session và token tự chứa

Một JWT đã ký có thể chứa `roles: ["editor"]`, còn hạn 60 phút. Khi role bị gỡ ở database, một API **chỉ dựa vào claim này** vẫn có thể cho phép tới khi token hết hạn.

Các chiến lược thường dùng:

- **Token ngắn hạn:** hạn chế cửa sổ quyền cũ, nhưng không đảm bảo thu hồi tức thì.
- **Tra cứu quyền hiện hành:** xác minh membership/role ở backend khi thực hiện action nhạy cảm.
- **Session/token version:** gắn phiên bản quyền hoặc phiên bản session, kiểm tra với trạng thái server và từ chối phiên bản cũ.
- **Token introspection hoặc revocation state:** với kiến trúc hỗ trợ, kiểm tra hiệu lực của credential trên mỗi yêu cầu hoặc tại các điểm nhạy cảm.
- **Vô hiệu hóa phiên phù hợp:** khi người dùng rời hệ thống hoặc credential bị nghi lộ, kết thúc những session liên quan.

Không có một kỹ thuật chung tốt nhất cho mọi ứng dụng. Điểm quan trọng là **định nghĩa yêu cầu độ trễ thu hồi** và không hứa quyền “mất hiệu lực ngay” nếu API chỉ tin token tự chứa còn hạn mà không có bước kiểm tra trạng thái quyền hiện hành.

### 7.2. Cache của PDP, middleware và service

Một quyết định đã cache:

```text
Permit(user-17, course:update, course-42)
```

có thể trở nên sai ngay khi owner thay đổi, role bị gỡ hoặc course được xuất bản. Cache cần giới hạn thời gian sống, phạm vi khóa và cơ chế invalidation.

Nếu cache key thiếu tenant, role version, action hoặc resource, quyết định `Permit` của tenant A có thể bị dùng nhầm cho tenant B. Thu hồi phải được xét trong **tất cả các lớp cache**: ứng dụng, PDP, gateway, service, máy chủ download và kết quả truy vấn.

### 7.3. Job nền, lệnh đã xếp hàng và tác vụ lâu dài

An được phép xuất báo cáo lúc 9 giờ; lúc 9 giờ 05 quyền bị thu hồi; worker bắt đầu lúc 9 giờ 10. Job có còn được thực hiện không?

Hệ thống cần chính sách rõ:

- **Đánh giá lại khi chạy:** worker kiểm tra quyền hiện hành của actor, action, dataset và tenant.
- **Ủy nhiệm có hạn:** sử dụng một capability/authorization lease đã phê duyệt, phạm vi chặt và hiệu lực ngắn nếu quy trình yêu cầu tiếp tục.
- **Hủy tác vụ:** đối với thu hồi khẩn cấp hoặc tác vụ nhạy cảm, hủy job chờ và chặn quyền tải kết quả.
- **Giới hạn dữ liệu bất biến:** dù job còn được chạy, truy vấn vẫn phải giữ đúng tenant, hàng/cột và điều kiện đã cấp.

Một boolean `isAuthorized: true` đặt trong queue message không tự chứng minh quyền sau thu hồi. Dịch vụ nền thường có quyền hạ tầng rộng; cần tránh việc nó trở thành đường vòng (*confused deputy*) cho người dùng đã mất quyền.

### 7.4. File đã xuất, signed URL và cache phân phối nội dung

Thu hồi `report:export` **không tự động xóa** file đã tạo hoặc vô hiệu hóa signed URL đang còn hiệu lực. Nếu chính sách yêu cầu dừng truy cập, cần kiểm tra quyền `report:download` trên file, vô hiệu hóa link/capability hoặc thu hồi/di chuyển đối tượng lưu trữ phù hợp.

Một signed URL tự chứa có thể không thu hồi được ngay nếu không có cơ chế chặn ở gateway hoặc tầng storage. Vì vậy phải quản lý TTL, phạm vi, phiên bản khóa và khả năng thu hồi theo độ nhạy dữ liệu. Nếu CDN cache phản hồi riêng tư, cần thiết kế cache policy để không trả dữ liệu cho người đã mất quyền.

### 7.5. Các đường truy cập khác API chính

Một role đã được gỡ nhưng GraphQL resolver, WebSocket subscription, endpoint export, batch API, CLI nội bộ hoặc thao tác database bằng service account vẫn dùng role cũ. Thu hồi chỉ an toàn khi **tất cả điểm thực thi (PEP)** cùng tôn trọng trạng thái mới.

## 8. Thu hồi quyền theo đối tượng và tenant

Giả sử An có những quyền:

```text
tenant-A:
  role = teacher
  course-42 -> submission:grade (assignment riêng)
  course-43 -> submission:read

tenant-B:
  role = viewer
  course-99 -> course:read
```

Khi An không còn chấm ở `course-42`, lựa chọn hợp lý là **gỡ assignment/grant chấm ở course-42 trong tenant A**. Không nên vô tình gỡ toàn bộ quyền tại tenant B, đồng thời cũng không được giữ một grant chấm rộng như `submission:grade tenant-A/*` nếu nó tiếp tục tạo quyền tương đương.

### Phân biệt grant theo vai trò với quyền từ quan hệ

Nếu chính sách cho phép giảng viên chấm bài chỉ khi `assignedCourseIds` chứa course, việc gỡ assignment có thể lập tức khiến PDP trả `Deny` khi đánh giá lại. Nhưng nếu vẫn tồn tại một role `teacher` cho phép chấm **mọi khóa học trong tenant**, gỡ assignment sẽ không đủ.

Nên thiết kế khả năng **giải thích quyết định cấp quyền**: vì sao yêu cầu được `Permit`, policy nào áp dụng, role/quan hệ/grant nào tạo ra quyền. Điều này vừa hỗ trợ điều tra vừa tránh thu hồi không đúng nguồn.

### Thu hồi membership không đồng nghĩa xóa dữ liệu

Gỡ An khỏi tenant A phải chặn truy cập tài nguyên của tenant A; việc giữ lại lịch sử chấm điểm hoặc log trước đó là một vấn đề vòng đời dữ liệu riêng. Không tự động xóa bài nộp hoặc audit vì người dùng mất quyền, trừ khi chính sách lưu giữ/xóa dữ liệu yêu cầu.

## 9. Code minh họa: kiểm tra quyền hiện hành sau thu hồi

Ví dụ TypeScript dưới đây dùng một grant cụ thể cho action `submission:grade`. Hệ thống thực tế có thể kết hợp RBAC, ABAC, ACL và quan hệ nhóm; ví dụ tập trung vào **thời gian hiệu lực, tenant và trạng thái thu hồi**.

```ts
type Grant = {
  id: string;
  subjectId: string;
  action: "submission:grade";
  tenantId: string;
  courseId: string;
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
};

type Subject = {
  id: string;                   // Đã được xác thực.
  activeTenantId: string;       // Backend đã xác minh membership.
};

type Submission = {
  id: string;
  tenantId: string;
  courseId: string;
  status: "submitted" | "graded" | "locked";
};

function canGrade(
  subject: Subject,
  submission: Submission,
  grants: ReadonlyArray<Grant>,
  nowMs: number,
): boolean {
  if (subject.activeTenantId !== submission.tenantId) return false;
  if (submission.status !== "submitted") return false;

  return grants.some((grant) =>
    grant.subjectId === subject.id &&
    grant.action === "submission:grade" &&
    grant.tenantId === submission.tenantId &&
    grant.courseId === submission.courseId &&
    grant.revokedAtMs === null &&
    grant.validFromMs <= nowMs &&
    nowMs < grant.expiresAtMs
  );
}
```

Hàm này chỉ cho `Permit` nếu có **ít nhất một grant còn hiệu lực và khớp tài nguyên**. Nếu grant đã bị thu hồi hoặc hết hạn, quyết định chuyển thành `Deny`. Trong hệ thống có nhiều nguồn permission khác, cần kiểm tra **tổng quyền hiệu lực**; không được cho rằng một grant hết hạn sẽ chặn mọi grant khác.

### 9.1. PEP tại endpoint chấm bài

```ts
// Các interface request/repository/audit là minh họa.
async function gradeSubmission(req: RequestContext, res: ResponseContext) {
  const subject: Subject = req.authenticatedSubject;
  const submission = await submissions.findByIdAndTenant(
    req.params.submissionId,
    subject.activeTenantId,
  );
  if (!submission) return res.sendStatus(404);

  // Đọc trạng thái quyền hiện hành từ nguồn tin cậy hoặc cache
  // có đảm bảo thu hồi theo chính sách của hệ thống.
  const grants = await grantsRepository.findEffectiveCandidates(
    subject.id,
    "submission:grade",
    submission.tenantId,
    submission.courseId,
  );
  if (!canGrade(subject, submission, grants, Date.now())) {
    await auditAccess("submission:grade", subject.id, submission.id, "Deny");
    return res.sendStatus(403);
  }

  const grade = validateGradeInput(req.body);

  // Repository PHẢI kiểm tra lại role/membership, grant chưa
  // bị thu hồi, thời hạn grant và status submission tại lúc ghi
  // trong transaction hoặc cơ chế nhất quán tương đương.
  const result = await submissions.gradeWithAuthorizationGuards({
    actorId: subject.id,
    submissionId: submission.id,
    tenantId: submission.tenantId,
    courseId: submission.courseId,
    requiredAction: "submission:grade",
    grade,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  await auditAccess("submission:grade", subject.id, submission.id, "Applied");
  return res.sendStatus(204);
}
```

Hợp đồng `gradeWithAuthorizationGuards` cần được hiện thực thật. Chỉ đặt tên hàm có chữ “Guards” không tạo ra bảo mật. Nếu grant bị thu hồi **sau khi PDP trả `Permit` nhưng trước lúc cập nhật**, transaction/điểm ghi phải xử lý theo mô hình nhất quán của hệ thống (*time of check/time of use*). Với nghiệp vụ không cho phép hành động sau thời điểm thu hồi, kiểm tra quyền hiện hành phải được đồng bộ với transaction ghi.

### 9.2. Thu hồi grant với quyền của người thực hiện

Thu hồi bản thân cũng là **admin action**, ví dụ `permission:revoke`. Backend phải kiểm tra người yêu cầu có quyền quản lý grant của **đúng tenant, đúng phạm vi**; không cho người dùng đoán grant ID ở tenant khác để chỉnh sửa tùy ý.

```ts
// Minh họa API thu hồi một grant cá nhân trong tenant.
// authorizeRevoker và revokeGrantInTransaction là các hợp đồng
// cần thực thi đầy đủ ở backend.
async function revokeGradeGrant(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;
  const grant = await grantsRepository.findById(req.params.grantId);

  // Không tiết lộ grant ngoài phạm vi tenant.
  if (!grant || grant.tenantId !== tenantId) {
    return res.sendStatus(404);
  }

  // Kiểm tra action permission:revoke trên chính grant này.
  if (!(await authorizeRevoker(actor, "permission:revoke", grant))) {
    return res.sendStatus(403);
  }

  const result = await grantsRepository.revokeGrantInTransaction({
    grantId: grant.id,
    tenantId,
    actorId: actor.id,
    revokedAtMs: Date.now(),
    requiredAction: "permission:revoke",
    // Phần transaction kiểm tra actor VẪN có quyền thu hồi
    // và ghi audit/outbox một cách đáng tin cậy.
  });

  if (result === "not_authorized") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);

  // Hệ thống cần bảo đảm sự kiện invalidation được phát đi
  // đáng tin cậy (ví dụ transactional outbox).
  return res.sendStatus(204);
}
```

Việc thu hồi nên có tính **idempotent** khi phù hợp: gọi lại cùng thao tác thu hồi không được tái cấp quyền hoặc làm hỏng trạng thái. Tuy nhiên, kết quả HTTP, hành vi khi grant không tồn tại và log được quyết định bởi hợp đồng API; không được dùng idempotency để bỏ kiểm tra quyền của người gọi.

**Thứ tự an toàn:** commit thay đổi grant và sự kiện cần phát tán theo một cơ chế tin cậy (ví dụ outbox cùng transaction), sau đó các thành phần tiêu thụ sự kiện làm mới trạng thái. Nếu yêu cầu thu hồi khẩn cấp với độ trễ rất thấp, có thể cần đường kiểm tra quyền hiện hành tại mỗi hành động nhạy cảm, thay vì chỉ đợi cache invalidation bất đồng bộ.

## 10. Kiểm soát các bất biến khi thu hồi quyền quản trị

Một số quyền quản trị không nên bị xóa tùy tiện nếu việc đó làm mất khả năng vận hành và khôi phục của tổ chức. Ví dụ tenant A có hai admin; trước khi thu hồi admin cuối cùng, chính sách có thể yêu cầu có người thay thế hoặc một quy trình phục hồi đặc biệt.

Các quy tắc thường cần xét:

- **Không tự nâng quyền thông qua API thu hồi:** người dùng không được dùng một request “revoke” để chuyển owner hoặc cấp quyền mới cho mình.
- **Thẩm quyền thu hồi:** tenant admin chỉ thu hồi grant trong tenant được giao; quyền global cần cơ chế riêng.
- **Quyền cấp cao được bảo vệ:** gỡ role của admin khác có thể cần phê duyệt hoặc điều kiện đặc biệt.
- **Bất biến admin cuối cùng:** nếu nghiệp vụ yêu cầu ít nhất một admin hoạt động, thao tác thu hồi phải kiểm tra invariant trong transaction.
- **Cấp quyền thay thế:** trước khi gỡ đặc quyền đang cần cho vận hành, có thể thực hiện bàn giao có kiểm chứng.
- **Audit không thể chỉnh sửa tùy tiện:** người thực hiện thao tác thu hồi không được âm thầm xóa lịch sử cấp/thu hồi quyền.
- **Break-glass:** tài khoản hoặc quyền phục hồi khẩn cấp cần được kiểm soát riêng, không trở thành quyền mặc định thường trực.

Những ràng buộc này **không có nghĩa phải giữ quyền dư vô hạn**. Chúng định nghĩa cách thu hồi an toàn, đặc biệt với hệ thống sản xuất có tác vụ quan trọng.

## 11. Kiểm toán và giải thích trạng thái quyền

Một bản ghi thu hồi cần trả lời: **ai yêu cầu, ai quyết định, quyền nào bị thu hồi, thuộc tenant/tài nguyên nào, thời điểm có hiệu lực và việc thực thi có hoàn tất không?**

Ví dụ log:

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "tenant-admin-7",
  "subjectId": "user-17",
  "tenantId": "tenant-A",
  "action": "permission:revoke",
  "grantId": "grant-52",
  "revokedPermission": "submission:grade",
  "resourceScope": "course-42",
  "reasonCode": "ASSIGNMENT_ENDED",
  "authorizationDecision": "Permit",
  "operationOutcome": "Applied",
  "policyVersion": "v8",
  "traceId": "req-abc123"
}
```

Đây là dữ liệu minh họa. Nên phân biệt **quyết định cho phép thu hồi** với **kết quả thao tác thu hồi**. Nếu database ghi thất bại, không báo `Applied`. Nếu việc đổi grant thành công nhưng thành phần cache chưa áp thay đổi, có thể cần theo dõi trạng thái phát tán riêng.

Audit nên ghi đủ lý do nghiệp vụ và phạm vi để điều tra, nhưng không chứa password, token, secret hoặc thông tin cá nhân không cần thiết. Log cần kiểm soát quyền đọc, chống sửa đổi trái phép và thời hạn lưu phù hợp.

### Những chỉ số đáng theo dõi

- Số grant quá hạn vẫn còn hiệu lực thực tế.
- Số user/service account không có chủ sở hữu quản lý.
- Số quyền admin dài hạn trong mỗi tenant.
- Tỉ lệ grant được xác nhận cần thiết/được thu hồi sau mỗi đợt review.
- Độ trễ từ lúc thu hồi ở nguồn đến lúc mọi PEP nhạy cảm từ chối.
- Những lần dùng role/token cũ bị chặn sau thu hồi.
- Quyền phát sinh qua nhiều nhóm/role không còn mục đích rõ.

Các chỉ số này giúp **chọn đối tượng rà soát và phát hiện vấn đề**, không tự đủ để quyết định xóa hàng loạt quyền.

## 12. Các lỗi thường gặp khi thu hồi quyền dư

### 12.1. Chỉ ẩn quyền trên giao diện

Trang quản trị không còn hiển thị nút “Chấm bài” nhưng API vẫn chấp nhận `POST /submissions/{id}/grade`. Cần PEP ở server xác minh quyền hiện hành, không dựa vào UI.

### 12.2. Xóa grant trực tiếp nhưng quên quyền kế thừa

An vẫn đọc báo cáo qua role `analyst` hoặc nhóm `report_reviewers`. Phải tính và xác minh **quyền hiệu lực sau thu hồi**, không chỉ xác nhận một hàng grant đã bị xóa.

### 12.3. Thu hồi role ở tenant A nhưng cache dùng claim toàn hệ thống

API chỉ kiểm tra `roles.includes("editor")` nên một role editor tại tenant B vẫn bị hiểu là có quyền sửa tài nguyên tenant A. Cần scope tenant và key cache phù hợp.

### 12.4. Session tồn tại dài hơn yêu cầu thu hồi

Tài khoản bị vô hiệu hóa nhưng refresh token còn hoạt động, hoặc JWT tự chứa vẫn hợp lệ. Cần định nghĩa cách chặn các session/token liên quan theo độ nhạy, thay vì coi cập nhật database là đủ.

### 12.5. Worker tiếp tục dùng quyền trước khi thu hồi

Job xuất dữ liệu xếp hàng đã lâu, quyền người yêu cầu bị gỡ nhưng job vẫn chạy bằng service account rộng quyền. Cần đánh giá lại, hủy hoặc kiểm soát ủy nhiệm và giới hạn dữ liệu.

### 12.6. Thu hồi quá rộng gây gián đoạn không cần thiết

Chỉ cần gỡ quyền `submission:grade` cho một course, nhưng hệ thống xóa toàn bộ membership của nhân viên trong tenant, làm mất quyền đọc hợp lệ. Cần xác định chính xác source, scope và công việc còn lại.

### 12.7. Thu hồi quyền nhưng file và link vẫn mở

Quyền xuất bị gỡ nhưng file CSV cũ hoặc signed URL vẫn tải được. Cần chính sách riêng cho quyền download, thời hạn tồn tại và khả năng vô hiệu hóa artifact.

### 12.8. Chỉ kiểm tra HTTP status, bỏ qua dữ liệu

API trả `403` nhưng trước đó đã cập nhật điểm, tạo job hoặc phát sự kiện. Phải kiểm tra hậu quả sau từ chối, nhất là ở các thao tác nhạy cảm.

### 12.9. Bỏ qua lỗi từ policy engine

Một service không đọc được trạng thái grant mới nên cho phép dựa trên quyết định cũ. Với action nhạy cảm, phải định nghĩa hành vi **fail closed** phù hợp: khi không xác minh được quyền, không cho thực hiện thao tác trái quyền.

## 13. Ma trận kiểm thử quyền sau thu hồi

Giả định An là trợ giảng tenant A; quyền `submission:grade` ở `course-42` đã bị thu hồi tại thời điểm `T`.

| Tình huống | Action và tài nguyên | Kỳ vọng sau thời điểm T |
| --- | --- | --- |
| An gọi trực tiếp API chấm bài | `submission:grade` ở `course-42` | `Deny`, điểm không đổi |
| An mở sẵn trang chấm bài | Gửi request từ UI cũ | Server từ chối dù nút vẫn hiển thị |
| An dùng access token cấp trước T | Chấm bài ở `course-42` | Từ chối theo cam kết hiệu lực thu hồi của hệ thống |
| An vẫn có `submission:read` hợp lệ | Đọc bài được phép tại `course-42` | Có thể `Permit` nếu policy vẫn cho phép |
| An có quyền chấm ở course khác | `submission:grade` ở `course-43` | Có thể `Permit` nếu grant riêng còn hợp lệ |
| An thử thay ID sang tenant B | Chấm bài thuộc tenant B | `Deny` |
| An có grant khác qua nhóm | Chấm bài ở course được nhóm cấp | Quyết định theo **toàn bộ nguồn quyền hiệu lực**, cần review nguồn còn lại |
| Job chấm hàng loạt đã enqueue trước T | Chấm ở `course-42` sau T | Theo chính sách thu hồi/ủy nhiệm: chặn hoặc xử lý an toàn đã định |
| Actor không có quyền revoke | Gửi API thu hồi grant của người khác | `Deny`, grant không thay đổi |
| Tenant admin A cố thu hồi grant của B | `permission:revoke` trên grant tenant B | `Deny`/che giấu, không đổi quyền B |
| Quyền thu hồi của admin bị rút trong lúc xử lý | Thu hồi grant tại transaction ghi | Không commit thao tác nếu không còn được ủy quyền theo chính sách |

### Hai loại kiểm thử cần thực hiện

**Unit test cho PDP:** kiểm tra điều kiện `revokedAtMs`, `expiresAtMs`, role/group/assignment, tenant, resource cụ thể và policy kết hợp. Chú ý cùng một quyền có nhiều nguồn; xóa một grant có thể vẫn còn `Permit` nếu một nguồn hợp lệ khác tiếp tục cấp quyền.

**Integration test cho PEP:** gọi API chấm bài trước và sau khi thu hồi, sử dụng token cũ, đổi resource ID, chạy GraphQL/worker và truy cập qua endpoint phụ. Cần kiểm tra **dữ liệu và tác dụng phụ thực tế**, không chỉ mã phản hồi.

Ví dụ đặc tả:

```text
Given: An có grant chấm bài ở course-42 trong tenant A
When:  tenant_admin A thu hồi grant và thao tác có hiệu lực
Then:  grant được đánh dấu revoked với audit hợp lệ

Given: grant chấm bài của An ở course-42 đã bị thu hồi
When:  An dùng token cũ gọi POST /submissions/sub-7/grade
Then:  API từ chối theo chính sách hiệu lực
And:   điểm, trạng thái bài nộp, version không thay đổi
And:   không phát event SubmissionGraded

Given: An vẫn có grant đọc bài nộp hợp lệ
When:  An gọi GET /submissions/sub-7
Then:  chỉ trả dữ liệu theo quyền đọc còn hiệu lực

Given: An đã bị rút role editor của tenant A nhưng vẫn là viewer B
When:  An yêu cầu thay đổi tài nguyên tenant A
Then:  role tại tenant B không được dùng để cấp quyền tại A

Given: job chấm hàng loạt bắt đầu sau khi grant bị thu hồi
When:  worker nhận message cũ ghi isAuthorized=true
Then:  worker không chấm trái quyền bằng credential hệ thống
```

Với yêu cầu thu hồi gần thời gian thực, cần thử cả **race condition** khi hành động và thu hồi đồng thời, nhiều instance API với cache khác nhau, token refresh và worker đang chạy. Đo **độ trễ hiệu lực thực tế** so với mức bảo đảm sản phẩm quy định.

## 14. Bài tập thực hành

Một nền tảng học tập có ba tenant A, B và C. Người dùng Mai từng là `tenant_admin` của A, `editor` của B và `viewer` của C. Mai chuyển bộ phận, chỉ còn cần xem dữ liệu trong C. Đồng thời, một service account từng xuất báo cáo A vẫn có quyền đọc dữ liệu ở cả A, B và C.

Hãy thiết kế quy trình xử lý:

1. Liệt kê các nguồn cấp quyền của Mai: role trực tiếp, nhóm, membership, ACL, grant trên từng khóa học và token/session cũ.
2. Đề xuất **thu hồi đúng phạm vi** ở A và B nhưng bảo toàn quyền `viewer` hợp lệ trong C.
3. Thiết kế quyền tối thiểu cho service account: dataset, bảng/cột cần đọc, tenant được phép, thời hạn và cơ chế thu hồi credential.
4. Mô tả cách làm mới trạng thái quyền tại PEP của REST API, GraphQL, worker báo cáo, database và gateway tải tệp.
5. Viết ít nhất sáu kiểm thử: dùng token cũ, đổi tenant ID, quyền tới từ nhóm, job chờ trong queue, signed URL còn hạn và thay quyền đồng thời với giao dịch ghi.
6. Đề xuất mẫu audit và cách xác minh **quyền hiệu lực sau khi đã gỡ grant**.

**Câu hỏi tự đánh giá:** Mai không còn role admin ở A, nhưng vẫn có thể gán role cho người khác trong A bằng token cũ. Đâu là lỗi? **Nguồn quyền đã thay đổi nhưng đường thực thi chưa quan sát được trạng thái thu hồi**. Cần thiết kế cơ chế kiểm tra hiện hành, vô hiệu hóa session/token hoặc thời hạn token phù hợp, và kiểm thử thao tác gán role thật sự bị chặn.

## Ghi nhớ

**Thu hồi quyền dư là phần tiếp diễn của least privilege trong toàn bộ vòng đời truy cập.** Hệ thống cần biết **vì sao một chủ thể có quyền**, quyền đó bắt nguồn từ role, nhóm, grant, quan hệ hay chính sách nào, và nhiệm vụ nào còn cần nó. Khi thu hồi, phải giới hạn chính xác action, resource, tenant và thời gian; đồng thời bảo đảm API, service, token, cache, job nền và file kết quả **thực sự ngừng cho phép truy cập ngoài thẩm quyền**. Quản lý chính sách, audit và kiểm thử ở cả PDP lẫn PEP giúp chứng minh trạng thái quyền đã thay đổi một cách an toàn, nhất quán và có thể truy vết.
