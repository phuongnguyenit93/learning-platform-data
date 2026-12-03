# Eventual consistency và quyền truy cập

Hãy xét một hệ thống chia sẻ tài liệu: chủ tài liệu thu hồi quyền xem của một cộng tác viên, dịch vụ quản lý quyền trả về “Đã thu hồi”, nhưng một API đọc tài liệu vẫn dùng bản sao quyền cũ trong vài giây. Trong khoảng trễ đó, cộng tác viên vẫn có thể tải xuống tài liệu mặc dù trên giao diện quyền đã bị xóa. Hệ thống có thể đang hoạt động **đúng theo mô hình nhất quán cuối cùng (eventual consistency)** của dữ liệu, nhưng lại **sai theo kỳ vọng bảo mật** của thao tác thu hồi quyền.

Trong chương **Secure distributed composition** thuộc module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, bài học này xem việc sử dụng dữ liệu nhất quán cuối cùng như một **quyết định kiến trúc bảo mật**. Mục tiêu là kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, ranh giới tin cậy và khả năng vận hành để tránh cho quyền truy cập bị mở rộng do bản sao trễ, sự kiện sai thứ tự hoặc thông điệp chưa được xử lý.

Không có một câu trả lời “dùng eventual consistency là không an toàn”. Mô hình này phù hợp với nhiều dữ liệu ít nhạy cảm, nhưng khi quyết định `allow/deny` dựa trên trạng thái có thể trễ, kiến trúc phải xác định **độ mới tối thiểu**, **thời điểm quyền có hiệu lực**, **giới hạn rủi ro khi chưa đồng bộ** và **cách kiểm chứng**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích eventual consistency, stale read, read replica, cache, event propagation và sự khác nhau giữa dữ liệu hội tụ với quyết định truy cập luôn đúng.
2. Nhận diện các cửa sổ lỗi bảo mật khi cấp quyền, thu hồi quyền, khóa tài khoản, đổi vai trò hoặc chuyển chủ sở hữu trong kiến trúc phân tán.
3. Phân loại thao tác theo yêu cầu nhất quán; chọn kiểm tra quyền trực tiếp, đồng bộ có thứ tự, version/epoch, lease hoặc cache có giới hạn thời gian theo rủi ro.
4. Thiết kế đường thực thi `authorization` tại điểm sử dụng tài nguyên, bảo vệ cả tác vụ bất đồng bộ, truy vấn qua read model và URL/token đã cấp.
5. Xử lý thông điệp mất, trùng, đến muộn hoặc đảo thứ tự; đo độ trễ thu hồi quyền và diễn tập partition mạng.
6. Xây dựng tiêu chí chấp nhận rõ ràng trước khi đưa một quyết định phân quyền phụ thuộc eventual consistency vào production.

## 2. Nhất quán cuối cùng là gì?

Một hệ thống có **eventual consistency** khi sau khi ngừng cập nhật, các bản sao có thể dần hội tụ về cùng trạng thái, với điều kiện hệ thống phân phối/đồng bộ hoạt động theo giả định của thiết kế. Trong thời gian giữa một thay đổi và sự hội tụ, các replica có thể trả về giá trị khác nhau. Bản thân tính nhất quán cuối cùng **không hứa** rằng mọi bản sao sẽ cập nhật trong một thời hạn cố định.

Ví dụ, tại thời điểm `t0`, kho quyền gốc lưu `document:42, user:B, permission:read`. Chủ tài liệu thực hiện thu hồi ở `t1`. Kho gốc ghi `DENY` ở `t2`, nhưng API ở vùng B vẫn đọc bản sao `ALLOW` đến `t5`. Nếu API chấp nhận bản sao này để quyết định quyền, có một **revocation window** từ `t2` đến lúc nhánh đọc quyền mới có hiệu lực.

| Khái niệm | Ý nghĩa | Cần lưu ý về bảo mật |
| --- | --- | --- |
| Strong/linearizable read | Lần đọc phản ánh một thứ tự thao tác thống nhất tại điểm quan sát phù hợp | Có ích cho quyết định cần trạng thái quyền mới; phải chọn đúng nguồn và kiểm tra cam kết của hệ lưu trữ |
| Eventual consistency | Các bản sao có thể tạm bất đồng nhưng hội tụ về sau | Không tự đủ cho thu hồi quyền cần có hiệu lực tức thời |
| Stale read | Đọc trạng thái cũ hơn bản ghi đã hoàn tất ở nguồn có thẩm quyền | Có thể cấp quyền sai hoặc từ chối nhầm |
| Read-your-writes | Chủ thể nhìn thấy thay đổi mình vừa ghi | Cải thiện UX; không đảm bảo **mọi** dịch vụ khác đã áp dụng thay đổi |
| Monotonic reads | Một phiên không đọc trạng thái lùi về phiên bản cũ | Giảm dao động trong phiên; không thay thế kiểm tra quyền ở nơi khác |
| Cache TTL | Giới hạn thời gian sử dụng cache theo chính sách | Không phải cam kết thu hồi hiệu lực ngay; còn phụ thuộc token/URL và các cache khác |
| Authorization snapshot | Quyết định theo một phiên bản/ảnh chụp quyền | Cần xác định có được tiếp tục dùng snapshot sau khi quyền bị thu hồi không |

Điểm then chốt: **“eventual” mô tả hội tụ dữ liệu, còn “được phép” là quyết định nghiệp vụ và bảo mật**. Không thể suy ra quyết định `ALLOW` đúng chỉ vì bản sao quyền cuối cùng sẽ được cập nhật.

## 3. Đặt quyền truy cập trong mô hình phân tán

Trong kiến trúc microservice hoặc đa vùng, việc kiểm tra quyền có thể đi qua:

- **Identity provider (IdP):** xác minh người dùng, service identity và trạng thái phiên.
- **Policy decision point (PDP):** đánh giá quy tắc và mối quan hệ giữa chủ thể, hành động và tài nguyên.
- **Policy enforcement point (PEP):** chặn hoặc cho phép ngay tại API, service, worker hay điểm tải xuống tài nguyên.
- **Kho quyền gốc:** nguồn sự thật có thẩm quyền về role, ACL, quan hệ chia sẻ, trạng thái thu hồi.
- **Bản sao hoặc cache quyền:** phục vụ độ trễ thấp nhưng có nguy cơ dùng dữ liệu cũ.
- **Event bus và consumer:** phân phối sự kiện `permission.granted`, `permission.revoked`, `role.changed`.
- **Read model/search index:** cung cấp danh sách tài nguyên nhìn thấy theo mô hình CQRS, có thể cập nhật bất đồng bộ.
- **Object storage/CDN:** phục vụ tệp bằng credential hoặc URL đã cấp trước đó.

Một hệ thống có thể xác thực người dùng hoàn toàn chính xác nhưng vẫn phân quyền sai nếu PEP dùng chính sách hoặc ACL quá hạn. Cũng cần phân biệt **quyền đọc metadata**, **quyền đọc nội dung**, **quyền thực thi hành động ghi**, **quyền tạo URL tải** và **quyền duy trì tác vụ đang chạy**; các đường này thường có ranh giới thực thi khác nhau.

### 3.1. Kiến trúc tham khảo

```mermaid
flowchart LR
    U[Người dùng hoặc workload] --> API[Gateway và dịch vụ nghiệp vụ]
    API --> PEP[PEP: kiểm tra quyền tại thao tác]
    PEP --> PDP[PDP / policy engine]
    PDP --> A[(Kho quyền có thẩm quyền)]
    A --> O[Outbox sự kiện]
    O --> B[Event bus]
    B --> C[Consumer kiểm tra version]
    C --> V[(Replica / cache / read model)]
    API --> D[(Dữ liệu và object storage)]
    API --> W[Job queue]
    W --> J[Worker có PEP riêng]
    J --> PDP
    PEP --> L[(Audit độc lập)]
    J --> L
```

Sơ đồ là ví dụ. Tùy yêu cầu, PDP có thể dùng replica được kiểm soát độ mới hoặc kho quyền gốc. Điều quan trọng là **PEP chịu trách nhiệm tại mỗi điểm thực thi**, kể cả worker và đường tải nội dung; một bộ lọc trong giao diện hoặc kết quả search không đủ để quyết định quyền.

## 4. Cửa sổ mất đồng bộ trở thành đường tấn công thế nào?

### 4.1. Thu hồi quyền đã xác nhận nhưng vẫn còn hiệu lực ở replica

Giả sử người dùng B trước đó có quyền đọc tài liệu X. Chủ tài liệu thu hồi ở kho gốc, nhưng một API gần B sử dụng cache được cập nhật bằng event. Nếu event đến muộn, B vẫn có thể gọi `GET /documents/X`. Đây là lỗi thuộc **chính sách độ mới của quyết định** chứ không nhất thiết là lỗi xác thực.

### 4.2. Khóa tài khoản nhưng session/token vẫn hợp lệ

Một tài khoản bị khóa do nghi chiếm quyền. IdP ghi trạng thái `disabled`, nhưng token truy cập đã ký và còn hạn có thể vẫn được một service offline chấp nhận. Nếu service chỉ xác minh chữ ký và thời hạn mà không có cơ chế thu hồi trạng thái theo mức rủi ro, việc khóa tài khoản có thể chưa chặn được thao tác.

### 4.3. Thay vai trò sau khi job đã được xếp hàng

Người dùng yêu cầu export khi đang có quyền, sau đó bị thu hồi trước khi worker chạy. Nếu worker chỉ tin payload `authorized=true` lúc tạo job, quá trình xuất dữ liệu có thể hoàn tất sau khi quyền đã bị thu hồi. Đây là vấn đề **thời điểm kiểm tra so với thời điểm sử dụng** (time-of-check/time-of-use, TOCTOU).

### 4.4. Thao tác qua nhiều service với ảnh chụp quyền khác nhau

Gateway thấy vai trò `editor` đã bị thu hồi nhưng service nội bộ vẫn thấy `editor` từ cache cũ. Nếu gateway chuyển tiếp request và service không kiểm tra quyền của hành động cuối cùng, hành động ghi có thể được thực thi sai.

### 4.5. Quyền thay đổi nhưng URL tải đã cấp vẫn còn hoạt động

Một URL ký trước có thể được object storage chấp nhận độc lập với bảng ACL hiện tại. Thu hồi quyền chia sẻ trong ứng dụng không tự thu hồi URL đã phát. Cần thiết kế TTL, cơ chế trung gian kiểm tra quyền hoặc phương án vô hiệu link phù hợp.

## 5. Bảng rủi ro theo loại thay đổi quyền

Không phải tất cả cập nhật quyền đều có cùng hậu quả. Một cập nhật hiển thị tên người dùng có thể chấp nhận độ trễ lớn; khóa tài khoản bị chiếm đang truy cập dữ liệu mật thường đòi hỏi chặn nhanh.

| Thay đổi | Khi replica còn cũ | Rủi ro chính | Gợi ý yêu cầu nhất quán |
| --- | --- | --- | --- |
| Cấp thêm quyền xem | Replica cũ vẫn từ chối | Gián đoạn người dùng hợp lệ | Có thể chấp nhận trễ có giới hạn, hiển thị trạng thái chờ |
| Thu hồi quyền đọc tài liệu nhạy cảm | Replica cũ vẫn cho xem | Lộ dữ liệu | Yêu cầu quyết định đủ mới hoặc cơ chế chặn/thu hồi bổ sung |
| Nâng quyền quản trị | Replica cũ chưa thấy quyền mới | Người dùng bị từ chối tạm thời | Chỉ cấp khi chính sách đã xác minh, không “bù” bằng quyền rộng |
| Hạ quyền quản trị | Replica cũ vẫn cho chỉnh sửa | Thao tác quyền cao trái phép | Ưu tiên độ mới cao và xác minh khi commit |
| Khóa tài khoản hoặc thu hồi phiên | Service vẫn chấp nhận token/phiên | Tài khoản bị chiếm tiếp tục hoạt động | Kiểm soát thu hồi được thực thi tại nơi hành động nhạy cảm |
| Thay ownership hoặc tenant | Consumer dùng quan hệ sở hữu cũ | Truy cập chéo tenant, thay đổi đối tượng sai | Kiểm tra trạng thái có thẩm quyền ở nơi đọc/ghi |
| Thay chính sách lưu trữ dữ liệu | Job dùng policy cũ | Lưu hoặc xuất dữ liệu ngoài chính sách | Gắn policy version và kiểm tra điều kiện trước hành động không thể đảo ngược |

Một quy tắc thiết kế hữu ích là phân loại **hậu quả của stale allow** và **hậu quả của stale deny** riêng biệt. Stale deny thường gây gián đoạn; stale allow có thể tạo lộ dữ liệu hoặc leo thang quyền. Tuy vậy, với những thao tác cứu hộ khẩn cấp, một lần từ chối nhầm cũng có thể có hậu quả lớn; hệ thống cần luồng dự phòng được thiết kế và kiểm toán, không tự bỏ kiểm soát.

## 6. Phân biệt thời điểm có hiệu lực của thay đổi

Một yêu cầu “thu hồi quyền thành công” mơ hồ nếu các service hiểu khác nhau. Cần xác định rõ các mốc:

1. **Command accepted:** server đã nhận yêu cầu, chưa chắc được lưu bền vững.
2. **Source committed:** kho quyền có thẩm quyền đã ghi trạng thái mới.
3. **Decision visible:** PEP có thể đánh giá quyết định theo phiên bản mới.
4. **Propagated:** replica, cache và read model liên quan đã nhận bản cập nhật hoặc bị invalidation.
5. **Enforced on active capabilities:** session, job, URL, lease hoặc credential đã cấp được xử lý theo chính sách thu hồi.
6. **Verified:** có bằng chứng từ telemetry hoặc kiểm tra tại điểm thực thi, tương ứng với cam kết hệ thống.

Nếu hệ thống chỉ đảm bảo bước 2, giao diện nên nói chính xác “Yêu cầu đã ghi nhận” hoặc thông báo phạm vi/độ trễ áp dụng được cam kết. Không tuyên bố “Mọi truy cập đã bị chặn” khi chưa có cơ sở để bảo đảm các điểm thực thi khác và những capability tồn tại trước đó.

### 6.1. Sơ đồ thời gian xảy ra stale allow

```mermaid
sequenceDiagram
    participant O as Chủ tài liệu
    participant A as Kho quyền gốc
    participant B as Event bus
    participant C as Cache quyền khu vực B
    participant P as API đọc tài liệu
    O->>A: Thu hồi quyền user B với tài liệu X
    A-->>O: Đã commit phiên bản 8
    A->>B: permission.revoked v8
    Note over B,C: Event bị trễ
    P->>C: Kiểm tra quyền B với X
    C-->>P: ALLOW từ phiên bản 7
    Note over P: Stale allow nếu P chỉ tin cache
    B->>C: permission.revoked v8
    C-->>P: Những lần kiểm tra sau: DENY
```

Để loại bỏ cửa sổ này cho thao tác cần thu hồi tức thời, thiết kế phải thay đường quyết định hoặc cơ chế chặn; chỉ tăng tốc event bus không tạo được cam kết tức thời tuyệt đối.

## 7. Xác định nguồn sự thật và điểm thực thi

Mỗi loại quyền cần một **nguồn trạng thái có thẩm quyền** (authoritative source). Ví dụ, quyền trên tài liệu nằm ở dịch vụ chia sẻ; trạng thái tài khoản nằm ở IdP; hạn mức chuyển tiền nằm ở dịch vụ tài chính. Không để nhiều consumer tự chỉnh ACL cục bộ và coi mỗi bản là nguồn sự thật ngang nhau nếu không có quy tắc giải quyết xung đột được chứng minh an toàn.

Một request nhạy cảm nên kiểm tra tối thiểu:

- **Chủ thể:** danh tính người dùng/workload đã được xác minh; phân biệt người khởi tạo và service thực thi.
- **Hành động:** đọc, sửa, xuất, chia sẻ, xóa, duyệt hay thay đổi quyền.
- **Tài nguyên:** đối tượng cụ thể, tenant, trạng thái hiện tại và mức nhạy cảm.
- **Ngữ cảnh:** điều kiện xác thực tăng cường, thiết bị, mục đích, thời hạn, phiên và các tín hiệu đáng tin cậy cần thiết.
- **Phiên bản quyền/policy:** quyết định dựa trên trạng thái nào; độ mới này có đủ cho hành động không?
- **Điểm thực thi:** service/worker/storage nào thực sự cho phép hoặc từ chối, và có audit được không?

Tách **PDP** khỏi **PEP** có ích cho tổ chức chính sách, nhưng không nên đưa PEP chỉ ở gateway nếu backend có thể bị gọi trực tiếp từ message queue, service nội bộ hoặc task scheduler. Một khi đường dữ liệu cuối có nhiều cách gọi, mọi cách gọi phải đi qua quyết định quyền tương xứng.

## 8. Mẫu thiết kế 1: kiểm tra quyền có thẩm quyền cho hành động nhạy cảm

Đối với thao tác mà stale allow không được chấp nhận, có thể thực hiện đánh giá trên nguồn quyền có thẩm quyền với mức nhất quán cần thiết tại thời điểm thực thi. Ví dụ: xuất dữ liệu hạn chế, đổi owner, cấp quyền quản trị, thanh toán hoặc xóa dữ liệu.

```text
handle_sensitive_action(request, verified_session):
    actor = authenticate(verified_session)
    resource = load_authoritative_resource(request.resource_id)
    if actor is invalid or resource is unavailable:
        return deny_or_defer()

    decision = authz_service.check_fresh(
        actor = actor,
        action = request.action,
        resource = resource,
        required_consistency = "authoritative"
    )
    if decision != ALLOW:
        return deny_or_defer()

    # Đảm bảo trạng thái và điều kiện quyền còn hợp lệ tại commit.
    return execute_under_transaction_or_version_fence(
        actor, resource, decision.policy_version, request
    )
```

Đây là **giả mã kiến trúc**, không phải API có sẵn. Kiểm tra quyền và cập nhật dữ liệu có thể cần transaction cùng kho, optimistic concurrency, compare-and-swap, lock có giới hạn hoặc một giao thức ràng buộc phiên bản. Một request `check` đến nguồn gốc rồi thực thi thật nhiều phút sau **vẫn có TOCTOU** nếu không có bước kiểm chứng điều kiện ở commit.

### 8.1. Khi check online không sẵn sàng

Với thao tác nhạy cảm, không nên tự chuyển từ `UNKNOWN` sang `ALLOW`. Có thể:

1. Từ chối tạm thời với mã lỗi có thể thử lại.
2. Đặt yêu cầu ở trạng thái `pending` nhưng **chưa thực thi tác động**.
3. Dùng kênh khẩn cấp đã được thiết kế, có kiểm tra quyền độc lập, phạm vi hẹp và audit, nếu nghiệp vụ thực sự cần.

Hãy tránh hai kết luận cực đoan: “mọi thao tác phải gọi nguồn gốc” hoặc “cache luôn đủ”. Yêu cầu độ mới nên được quyết định theo **hậu quả** và **khả năng chặn hậu quả sau này**.

## 9. Mẫu thiết kế 2: version, epoch và kiểm tra thứ tự

Khi cùng một đối tượng quyền có thể thay đổi nhiều lần, sự kiện có thể đến sai thứ tự. Ví dụ:

```text
v10: Cấp quyền xem cho user B
v11: Thu hồi quyền xem của user B

Consumer nhận v11 trước, sau đó nhận lại v10 từ retry.
Nếu chỉ ghi đè theo "event đến sau cùng", quyền đã thu hồi có thể được bật lại.
```

Giải pháp thường là gán **version tăng theo nguồn có thẩm quyền** cho mỗi tập quyền hoặc đối tượng; consumer chỉ áp dụng sự kiện mới hơn phiên bản đã thấy. Phiên bản cần được cấp atomically cùng thay đổi nguồn; timestamp từ đồng hồ các máy không phải nguồn thứ tự đáng tin tuyệt đối.

### 9.1. Giả mã consumer chống sự kiện đảo thứ tự

```text
apply_permission_event(event):
    require(validated_event_origin(event))
    require(valid_schema_and_scope(event))

    transaction:
        current = permission_projection[event.permission_key]
        if event.version <= current.version:
            acknowledge_duplicate_or_stale(event)
            return

        if event.version > current.version + 1:
            mark_gap_and_reconcile_from_authority(event.permission_key)
            return

        permission_projection[event.permission_key] = {
            value: event.new_value,
            version: event.version
        }
        commit()
```

Giả mã mô tả một chính sách **liên tục phiên bản**; không phải mọi hệ thống đều bắt buộc `current + 1`. Nếu sự kiện chứa trạng thái đầy đủ (snapshot) đủ tin cậy, có thể áp dụng phiên bản cao nhất mà không cần nhận tất cả delta trước đó; nếu là event delta, bỏ qua khoảng trống có thể khiến read model sai. Phải xác định quy tắc theo event contract.

### 9.2. Authorization epoch

Một số thiết kế dùng **epoch** hoặc `permissions_version` gắn với tài khoản, tenant hoặc đối tượng. Khi thu hồi quyền, nguồn có thẩm quyền tăng epoch. Các token hoặc capability gắn epoch cũ sẽ bị từ chối **nếu điểm thực thi có thể biết epoch mới đủ kịp thời**. Chỉ thêm trường epoch vào token mà PEP vẫn đọc epoch hiện tại từ cache cũ thì chưa loại bỏ stale allow.

Version/epoch giúp **nhận biết dữ liệu cũ**; muốn thực thi thu hồi nhanh còn cần nguồn kiểm chứng/lan truyền đáng tin, TTL giới hạn hoặc điểm chặn trung tâm có đủ tính nhất quán.

## 10. Mẫu thiết kế 3: cache quyền có giới hạn và invalidation

Không phải mọi lần xem nội dung ít nhạy cảm đều cần đọc ACL trực tiếp từ kho gốc. Cache có thể giảm độ trễ và tải cho PDP, nhưng phải có **hợp đồng độ mới** được lựa chọn theo mức rủi ro.

### 10.1. Phân loại quyết định được phép cache

| Loại quyết định | Ví dụ | Cách tiếp cận |
| --- | --- | --- |
| Quyền đã xác minh đối với nội dung công khai | Xem bài viết công khai | Cache phù hợp, vẫn kiểm soát phiên bản trạng thái công khai nếu cần |
| Quyền xem tài liệu thông thường | Thành viên nhóm xem tài liệu nội bộ | Có thể cache ngắn hạn nếu rủi ro stale allow được đánh giá và chấp nhận |
| Quyền xuất dữ liệu nhạy cảm | Tải hàng nghìn hồ sơ | Kiểm tra quyền mới tại lúc tạo và thực thi tác vụ; không chỉ tin cache dài hạn |
| Quyền sửa ACL, khóa tài khoản hoặc đổi owner | Thay đổi quyền của người khác | Dựa vào nguồn có thẩm quyền và kiểm tra điều kiện tại commit |
| Quyền điều khiển tài chính | Chuyển tiền, đổi hạn mức | Nhất quán theo yêu cầu nghiệp vụ và kiểm soát thời điểm ghi |

Một cache nên lưu **quyết định gắn phạm vi**: actor, action, resource, tenant, mục đích/ngữ cảnh cần thiết, policy version và thời điểm hết hạn. Nếu khóa cache chỉ là `document_id`, quyết định `ALLOW` của người A có thể bị tái sử dụng cho người B. Nếu khóa thiếu `action`, quyền xem có thể bị dùng nhầm cho quyền sửa.

Ví dụ khóa khái niệm:

```text
authz:<tenant>:<principal>:<action>:<resource>:<policy-version>:<context-class>
```

Đây không phải lời khuyên nhúng định danh nhạy cảm trực tiếp vào log hay tên key công khai. Thực tế cần thiết kế bảo vệ dữ liệu, kích thước key, khả năng cache invalidation và tránh cardinality không kiểm soát.

### 10.2. TTL không tạo cam kết thu hồi tức thì

Giả sử TTL = 30 giây. Một mục quyền được cache ngay trước khi thu hồi có thể còn được dùng gần 30 giây **nếu** cache tuân thủ TTL, không tự gia hạn stale allow, đồng hồ/timing được xử lý đúng và không có bản sao hay token khác kéo dài hơn. TTL chỉ là giới hạn của **lớp cache đó**, không tự giới hạn toàn bộ hệ thống.

Invalidation qua event giúp rút ngắn thời gian bình thường, nhưng nếu event mất hoặc mạng bị partition thì TTL vẫn là chốt giới hạn. Đối với thao tác không chấp nhận stale allow, không thể chỉ tuyên bố “có invalidation nên an toàn” mà phải có kiểm tra đủ mới hoặc cơ chế chặn khi chưa đồng bộ.

### 10.3. Stale-while-revalidate có phù hợp không?

Cho phép trả dữ liệu cache cũ và cập nhật nền là tối ưu thường thấy cho nội dung ít nhạy cảm. Với **quyết định ALLOW nhạy cảm**, stale-while-revalidate có thể mở rộng cửa sổ quyền cũ đúng lúc cần thu hồi. Thiết kế nên cấm phục vụ `ALLOW` quá hạn cho những hành động yêu cầu trạng thái quyền mới; khi nguồn quyết định không sẵn sàng, trả `UNKNOWN` và xử lý theo chính sách fail secure.

## 11. Session, access token và capability đã cấp

Một API có thể được bảo vệ bằng JWT hoặc token khác. Cần phân biệt các thuộc tính:

- **Chữ ký hợp lệ:** token do nguồn được tin ký và không bị sửa.
- **Thời hạn còn hiệu lực:** thời gian token cho phép sử dụng theo claim được xác minh.
- **Phạm vi quyền hợp lệ hiện tại:** quyền người dùng vẫn còn với tài nguyên và hành động tại lúc sử dụng.

Hai điều đầu **không tự chứng minh điều thứ ba**. Nếu token chứa vai trò `admin` ở thời điểm phát hành, việc thu hồi vai trò chưa chắc cập nhật những token đã phát. Các lựa chọn có thể gồm token sống ngắn, kiểm tra trạng thái phiên/token với nguồn có thẩm quyền, version/epoch, quyền giới hạn theo tài nguyên, hoặc cơ chế thu hồi phiên được service thực thi.

### 11.1. Chọn chiến lược theo rủi ro

| Kiểu token/capability | Điểm mạnh | Rủi ro thu hồi | Cách giảm tác động |
| --- | --- | --- | --- |
| Token tự chứa, hạn dài | Xác minh offline nhanh | Quyền cũ có thể tiếp tục tới khi hết hạn nếu không kiểm tra thêm | Hạn ngắn phù hợp; step-up/online check cho thao tác nhạy cảm |
| Token sống ngắn | Giảm thời gian sử dụng quyền cũ | Vẫn có cửa sổ đến lúc hết hạn | Làm rõ thời hạn chấp nhận và quy trình refresh |
| Token có introspection | Có thể kiểm tra trạng thái phía máy chủ | PDP/IdP cần khả dụng; cache introspection vẫn có thể cũ | Định nghĩa TTL, fail secure và giới hạn tải |
| Capability hẹp theo resource/action | Hạn chế phạm vi tác động khi bị lộ | Vẫn dùng được trong thời hạn nếu không có cơ chế thu hồi | Ràng buộc đối tượng, người nhận, thời hạn và điều kiện sử dụng |
| Signed URL trực tiếp | Tải tệp hiệu quả qua storage/CDN | Có thể tiếp tục tải sau khi ACL app đổi | TTL ngắn, giới hạn đối tượng, proxy/indirection nếu cần thu hồi nhanh |

Không có chiến lược nào tự giải quyết mọi tình huống. Ví dụ URL có TTL năm phút vẫn có thể được dùng suốt khoảng hợp lệ; nếu cần thu hồi gần như ngay lập tức, nên cân nhắc kiểm tra quyền tại download proxy hoặc lớp lưu trữ có cơ chế từ chối hiệu lực đủ mới. Việc quay vòng một khóa ký dùng chung có thể ảnh hưởng nhiều link hợp lệ; cần hiểu phạm vi và hậu quả.

### 11.2. Đổi quyền trong lúc stream đang tải

Một lần kiểm tra trước khi bắt đầu stream không mặc nhiên chặn byte đã gửi. Kiến trúc cần định nghĩa chính sách cho giao dịch đang diễn ra: cho phép hoàn thành khi đã bắt đầu hợp lệ, chặn các chunk/đợt tải sau, hoặc đóng stream nếu phát hiện thu hồi. Lựa chọn phụ thuộc mức nhạy cảm, khả năng thực thi và cam kết sản phẩm; **không hứa “thu hồi tức thì”** nếu dữ liệu đã đến client hoặc đã được sao chép.

## 12. Tác vụ bất đồng bộ và saga: kiểm tra quyền đúng thời điểm

Một tác vụ chạy nền có thể tồn tại lâu hơn phiên của người dùng. Các bước `request accepted` → `job queued` → `worker started` → `data exported` → `file delivered` có thể cách nhau hàng phút. Mỗi bước nhạy cảm cần xác định có phải đánh giá lại quyền không.

### 12.1. Hợp đồng job tối thiểu

```json
{
  "job_id": "export_job_92",
  "created_at": "2026-12-03T02:10:00Z",
  "requested_by": "principal_pseudonymous_4a",
  "tenant_id": "tenant_12",
  "action": "customer.export",
  "resource_scope": "team_8_customers",
  "purpose": "customer_support",
  "request_authz_version": 51,
  "expires_at": "2026-12-03T02:20:00Z",
  "schema_version": 2
}
```

Đây là dữ liệu mẫu. Một worker **không được tin** `tenant_id`, `requested_by` hoặc `request_authz_version` trong message do client tự tạo. Queue/broker phải xác thực nhà phát hành và workload nhận; job được tạo bởi service đã kiểm tra quyền, gắn phạm vi và thời hạn, có chính sách xử lý trùng lặp.

### 12.2. Giả mã thực thi job có kiểm tra quyền mới

```text
run_export_job(job):
    require(validated_job_origin(job))
    require(job.state == PENDING and job.not_expired())

    actor = resolve_authoritative_principal(job.requested_by)
    target = resolve_authoritative_scope(job.tenant_id, job.resource_scope)
    decision = authz.check_fresh(actor, job.action, target)
    if decision != ALLOW:
        mark_job_denied_and_audit(job)
        return

    # Job có thể kéo dài: giới hạn từng phân đoạn và kiểm tra lại trước
    # hành động không thể thu hồi như công bố link hoặc chuyển dữ liệu.
    data = collect_authorized_pages(job, max_pages, max_bytes)
    if authz.check_fresh(actor, job.action, target) != ALLOW:
        discard_unpublished_output_and_audit(job)
        return

    publish_with_scoped_policy(job, data)
    audit(job, "completed")
```

Giả mã chỉ minh họa. Với job lớn, cần quyết định việc quyền bị thu hồi giữa hai page có dừng ngay hay không; có thể sử dụng kiểm tra theo batch, lease quyền ngắn hạn hoặc khả năng hủy job. Mỗi chiến lược đều có cửa sổ được lựa chọn. Worker phải thực thi chính sách trên dữ liệu thực nhận, không chỉ dựa vào checkbox `authorized` từ khi enqueue.

### 12.3. Saga không tự bảo đảm rollback bảo mật

Trong quy trình nhiều service, saga thường phối hợp hành động và bước bù trừ. Nhưng “đã gửi email chứa tệp” hoặc “đã cung cấp dữ liệu cho bên ngoài” không thể được hoàn tác bằng một event ngược đơn giản. Bởi vậy:

1. Đặt xác thực, phân quyền và kiểm tra nhất quán **trước tác động khó đảo ngược**.
2. Giữ trạng thái `pending` cho đến khi các điều kiện cần thiết được xác minh.
3. Dùng idempotency key để tránh retry gây hai lần thực thi.
4. Xác định hành động bù trừ nào thực sự đảo được trạng thái và hành động nào chỉ giảm hậu quả.
5. Bảo toàn audit, correlation ID và bằng chứng khi một bước thất bại.

## 13. Phân phối sự kiện đáng tin cậy với outbox/inbox

Một lỗi phổ biến: service ghi quyền vào database, rồi phát event qua broker. Nếu process crash sau khi commit nhưng trước khi publish, replica có thể **không bao giờ nhận** sự kiện. “Eventual consistency” khi đó không đảm bảo hội tụ nếu thiếu đường khắc phục.

### 13.1. Transactional outbox

Một thiết kế thường dùng **transactional outbox**: thay đổi ACL và bản ghi outbox được commit trong **cùng một transaction** tại nguồn có thẩm quyền. Bộ phân phối đọc outbox và phát event theo cơ chế thử lại; consumer áp dụng idempotent.

```mermaid
sequenceDiagram
    participant C as Chủ tài nguyên
    participant A as AuthZ Service + DB
    participant O as Outbox Publisher
    participant B as Event Bus
    participant R as Consumer Replica
    C->>A: revoke(resource, principal)
    A->>A: Transaction cập nhật ACL và ghi outbox v19
    A-->>C: Commit thành công
    O->>A: Đọc outbox chưa phát
    O->>B: permission.revoked v19
    B->>R: Phân phối sự kiện
    R->>R: Kiểm tra nguồn, version, idempotency
    R-->>B: Acknowledge sau khi lưu bền
```

Outbox giảm nguy cơ mất event giữa thao tác DB và publish, nhưng không tạo cam kết giao đúng một lần cho toàn hệ thống. Event vẫn có thể gửi trùng, đến muộn hoặc phải thử lại; consumer cần **inbox/deduplication**, xử lý version và đối soát trạng thái định kỳ.

### 13.2. Event contract phục vụ quyền

Sự kiện quyền nên có:

| Trường | Mục đích |
| --- | --- |
| `event_id` | Nhận diện sự kiện, phục vụ deduplication |
| `aggregate_id` / `permission_key` | Khóa trạng thái có quyền và thứ tự liên quan |
| `aggregate_version` | Nhận biết cập nhật cũ/mới, xử lý đảo thứ tự |
| `event_type` | Phân biệt cấp, thu hồi, đổi policy, hủy tài khoản |
| `occurred_at` và `published_at` | Đánh giá thời gian và độ trễ; không dùng timestamp thay phiên bản thứ tự |
| `tenant`, `resource_ref`, `actor_ref` | Xác định phạm vi, có chính sách giảm định danh |
| `policy_version` | Liên hệ với bộ quy tắc được dùng |
| `schema_version` | Tương thích và nâng cấp consumer |
| `correlation_id` | Liên kết chuỗi yêu cầu và kiểm toán |

Đối với event nhạy cảm, nguồn gửi và consumer phải có quyền publish/subscribe tối thiểu, truyền qua kênh bảo vệ và xác thực, có schema validation. Không gửi toàn bộ thông tin cá nhân/ACL có thể nhận dạng cho mọi subscriber chỉ để đồng bộ một thay đổi quyền.

### 13.3. Trùng, mất, đảo thứ tự và poison event

- **Trùng:** cập nhật `v19` không được gây hành động phụ lặp lại như gửi nhiều link hoặc tăng quyền hai lần.
- **Đảo thứ tự:** không để `grant v18` ghi đè `revoke v19`; kiểm tra version tại consumer.
- **Mất/gap:** đối soát từ nguồn quyền, rebuild projection hoặc block hành động cần độ mới cao đến khi bù đủ.
- **Poison event:** thông điệp sai schema không nên bị retry vô hạn làm nghẽn toàn queue; đưa vào vùng lỗi có quyền hạn chế, cảnh báo và xử lý có kiểm toán.
- **Partition mạng:** nếu không phân phối được thu hồi, phải áp dụng chính sách cache/lease và độ mới phù hợp; không coi `last_successful_sync` là vĩnh viễn.

## 14. CQRS, search index và quyền nhìn thấy dữ liệu

Kiến trúc CQRS tách đường ghi có thẩm quyền khỏi **read model** cập nhật bằng event. Việc “danh sách tài liệu người dùng có thể xem” đến từ search index hoặc materialized view là một bài toán dễ gặp.

### 14.1. Read model cũ có thể tiết lộ những gì?

Ngay cả khi endpoint tải nội dung kiểm tra quyền đủ mới, một danh sách search cũ vẫn có thể lộ **tên tài liệu**, **người sở hữu**, **sự tồn tại của hồ sơ**, **đoạn trích**, **số lượng kết quả** hoặc trạng thái nhạy cảm. Cần phân loại metadata có thể lộ và bảo vệ kết quả tìm kiếm, autocomplete, faceted counts theo mức rủi ro.

Mẫu thiết kế:

1. Read model tìm **ứng viên** phù hợp truy vấn, không tự khẳng định quyền truy cập cuối cùng.
2. Tầng phục vụ kết quả kiểm tra lại quyền đối với từng ứng viên theo nguồn/phiên bản đủ mới, đặc biệt trước khi trả metadata nhạy cảm.
3. Phân trang và tổng số kết quả phải được thiết kế cẩn thận; lọc sau khi đếm toàn hệ thống có thể lộ số lượng tài nguyên ngoài phạm vi.
4. API lấy nội dung và API tạo link tải tiếp tục kiểm tra quyền tại điểm thực thi.

Với tập dữ liệu rất lớn, đánh giá quyền từng ứng viên có chi phí đáng kể. Có thể dùng index đã scope theo tenant, projection theo principal hoặc policy-aware search, kết hợp cơ chế version/freshness và kiểm tra bổ sung cho kết quả nhạy cảm. Lựa chọn là một **đánh đổi kiến trúc cần định lượng**, không phải lý do bỏ kiểm tra quyền.

### 14.2. Chuyển quyền giữa hai tenant

Khi một đối tượng chuyển từ tenant A sang B, trong giai đoạn cập nhật không nên để cả hai tenant cùng đọc chỉ vì read model tạm thời chứa hai bản ghi. Đối tượng cần trạng thái chuyển giao rõ ràng, thao tác ở nguồn có thẩm quyền và cơ chế chặn/kiểm tra mới tại đường đọc nội dung. Bất biến về quyền sở hữu phải được thực thi độc lập với việc index cập nhật nhanh hay chậm.

## 15. Nhất quán theo phiên, snapshot và fencing

Một số hệ lưu trữ cung cấp consistency token, read timestamp, snapshot version hoặc khả năng đọc “ít nhất đến phiên bản X”. Các cơ chế này có thể giúp client hoặc service yêu cầu lần đọc **không cũ hơn một cập nhật đã biết**, khi được hệ thống hỗ trợ đúng cách.

Ví dụ, sau khi chủ tài liệu commit thu hồi quyền tại `version=27`, một API tiếp nhận yêu cầu có thể bắt buộc đánh giá trên trạng thái quyền `>=27` thay vì bất kỳ replica nào. Nhưng nếu API không biết rằng đã có thu hồi `v27`, nó không thể tự yêu cầu một phiên bản chưa biết. Phải xác định cách thông tin về phiên bản tối thiểu được truyền, bảo vệ và áp dụng ở PEP.

### 15.1. Chống TOCTOU bằng fencing token

Một **fencing token** là số thế hệ/thứ tự tăng được cấp bởi nguồn có thẩm quyền để chặn tác nhân cũ thực thi sau tác nhân mới. Ví dụ, worker giữ lease thế hệ 41; quyền bị thu hồi và thế hệ tăng lên 42. Kho lưu hoặc service ghi chỉ chấp nhận request có thế hệ còn hợp lệ nếu nó có thể so sánh với trạng thái nguồn đã được cập nhật.

Không gọi một số `version` trong message là fencing đủ mạnh nếu nơi nhận **không thực thi so sánh** tại điểm ghi hoặc có thể bị đánh lừa bởi state cũ. Phải có nguồn cấp thứ tự đáng tin cậy và ràng buộc kiểm tra ở tài nguyên cuối.

### 15.2. Không cố giải quyết mọi việc bằng transaction phân tán

Một transaction mạnh xuyên nhiều service có thể tăng độ phức tạp, giảm tính sẵn sàng và vẫn không kiểm soát được email, URL hoặc tác vụ bên ngoài đã phát. Kiến trúc nên xác định **bất biến cần đồng bộ tại điểm quyết định** và cho phép hội tụ cuối cùng với dữ liệu phụ trợ khi hậu quả có thể chấp nhận. Chẳng hạn, số lượt xem có thể cập nhật bất đồng bộ; quyền thực hiện chuyển tiền cần được xác minh bằng cơ chế mạnh tương xứng tại thời điểm giao dịch.

## 16. An toàn khi partition mạng: độ mới, tính sẵn sàng và fail secure

Trong kiến trúc phân tán, có thời điểm một vùng vẫn nhận request nhưng không thể liên lạc với kho quyền có thẩm quyền. Nếu vùng đó tiếp tục phục vụ `ALLOW` từ cache vô thời hạn để tối ưu tính sẵn sàng, quyền đã bị thu hồi ở vùng khác có thể tiếp tục có hiệu lực lâu ngoài dự kiến. Nếu từ chối toàn bộ mọi thứ, hệ thống có thể ngừng hoạt động ngay cả với dữ liệu công khai.

Thiết kế cần phân loại **khả năng** thay vì đặt một quy tắc chung:

| Thao tác | Khi nguồn quyền không khả dụng | Điều kiện cho phép tiếp tục |
| --- | --- | --- |
| Đọc nội dung công khai | Có thể dùng cache ổn định | Đã xác nhận là công khai, không phụ thuộc quyền cá nhân chưa biết |
| Xem dữ liệu nội bộ ít nhạy cảm | Tùy mức chấp nhận rủi ro | Cache còn hạn và chính sách cho phép stale read có giới hạn |
| Đọc tài liệu mật vừa bị yêu cầu thu hồi | Không dựa vào stale allow không thể kiểm chứng | Cần kiểm tra đủ mới hoặc chặn tạm thời |
| Xuất dữ liệu cá nhân hàng loạt | Hoãn/từ chối khi không thể kiểm tra quyền cần thiết | Chỉ thực thi khi đủ bằng chứng authorization tại thời điểm xuất |
| Thay role/ACL, cấp token quyền cao | Từ chối/hoãn khi không cam kết được thay đổi và thứ tự | Nguồn có thẩm quyền phải hoạt động và ghi bền vững |
| Chạy hành động cứu hộ khẩn cấp | Theo runbook riêng đã được phê duyệt | Nhận diện mạnh, phạm vi hẹp, giới hạn thời gian, audit độc lập |

**Fail secure** là duy trì những bất biến bắt buộc khi lỗi xảy ra; nó không đồng nghĩa “mặc định từ chối mọi lưu lượng” ở mọi tính năng. Tuy nhiên, khi **không thể biết** liệu quyền cao còn hiệu lực hay không, việc đổi `UNKNOWN` thành `ALLOW` phải được coi là một quyết định rủi ro cần đánh giá, không phải fallback vô hại.

### 16.1. Cẩn thận với trạng thái `UNKNOWN`

Nên phân biệt rõ ba kết quả của PDP:

```text
ALLOW   = Có quyết định cho phép hợp lệ ở mức độ mới yêu cầu.
DENY    = Có quyết định từ chối hợp lệ.
UNKNOWN = Không đủ dữ liệu, phiên bản, tính sẵn sàng hoặc độ tin cậy.
```

`UNKNOWN` không có cùng nghĩa với `DENY` về mặt chẩn đoán, nhưng với thao tác nhạy cảm, nó **không được cấp quyền**. Giao diện có thể phản hồi “Không thể kiểm tra quyền lúc này; thao tác chưa được thực hiện” thay vì kết luận rằng người dùng vĩnh viễn không có quyền. Việc phân biệt giúp vận hành và người dùng xử lý lỗi đúng đường.

### 16.2. Giảm bề mặt tấn công khi hệ thống hoạt động suy giảm

Khi mất khả năng kiểm tra quyền mới, có thể cho phép các chức năng không nhạy cảm tiếp tục nhưng hạn chế export, thay đổi chính sách, tạo signed URL, sửa quyền hoặc phát hành credential. Cơ chế giảm chức năng phải được thực thi tại server và worker, không chỉ ẩn nút trong UI.

## 17. Đo thời gian thu hồi và độ trễ hội tụ

Một kiến trúc “thu hồi nhanh” cần số đo có ý nghĩa. Nên phân biệt các khoảng:

```text
T_commit      = lúc nguồn quyền ghi bền vững quyết định thu hồi
T_published   = lúc event được phát thành công
T_consumed    = lúc consumer nhận và xử lý
T_applied     = lúc replica/cache áp dụng version thu hồi
T_effective   = lúc các PEP trọng yếu không còn cho phép thao tác bị thu hồi

Propagation lag = T_applied - T_commit
Effective revocation lag = T_effective - T_commit
```

Trong thực tế, `T_effective` là một khái niệm cần phạm vi rõ: “mọi điểm thực thi trong vùng A và B”, “không còn job mới được tạo”, hoặc “không còn link tải tiếp tục được chấp nhận”. Không thể đo trung thực thời gian thu hồi nếu chỉ đo consumer xử lý event mà bỏ qua cache trong API, session hoặc signed URL.

### 17.1. Các chỉ số hữu ích

| Chỉ số | Câu hỏi cần trả lời | Điểm dễ hiểu sai |
| --- | --- | --- |
| Độ trễ publish outbox | Thay đổi quyền mất bao lâu mới lên bus? | Không phản ánh PEP đã áp dụng |
| Độ trễ consumer và tuổi bản sao | Có region/consumer nào tụt sau không? | Đếm event đã nhận chưa chứng minh quyền đúng |
| Version gap theo resource/tenant | Có event mất hoặc đảo thứ tự chưa đối soát? | Chỉ theo timestamp có thể bỏ sót gap |
| Tỷ lệ `UNKNOWN` ở PDP | Bao nhiêu thao tác không thể xác minh quyền? | Tỷ lệ thấp có thể vì lỗi bị chuyển thành `ALLOW` |
| Tỷ lệ cache hit theo loại hành động | Quyết định nào dựa trên cache? | Cache hit cao không chứng minh an toàn |
| Thời gian thu hồi hiệu lực tại PEP | Mất bao lâu để chặn request từ chủ thể đã bị thu hồi? | Phải kiểm thử thực tế và phân loại kênh truy cập |
| Số job/link còn hiệu lực sau thu hồi | Capability đã phát tồn tại bao lâu? | Phụ thuộc định nghĩa “thu hồi” và điểm chặn |
| Số stale allow xác nhận trong diễn tập | Có thực thi trái chính sách trong cửa sổ hội tụ? | Khó quan sát chỉ bằng log ở nguồn |

Không tự chọn các SLO như “99,9% thu hồi trong 1 giây” nếu kiến trúc chưa chứng minh được. Với mỗi loại hành động, xác định giới hạn chấp nhận được, rồi thiết kế đo tại những PEP liên quan. Độ trễ trung bình thấp không loại trừ trường hợp đuôi phân phối bị kẹt trong một vùng hoặc một worker ít hoạt động.

### 17.2. Audit có ngữ cảnh phiên bản

Một audit event cho quyết định truy cập nhạy cảm có thể ghi:

```json
{
  "event_type": "authorization.decision",
  "occurred_at": "2026-12-03T02:13:07Z",
  "service": "document-api",
  "region": "region-b",
  "request_id": "req_381",
  "principal_ref": "principal_pseudonymous_4a",
  "resource_ref": "document_42",
  "action": "document.download",
  "decision": "deny",
  "policy_version": 12,
  "resource_acl_version": 27,
  "decision_source": "authoritative_check",
  "freshness_status": "verified"
}
```

Đây là sự kiện giả định, không phải schema chuẩn chung. Log cần có nguồn danh tính đã xác minh, correlation ID và thông tin độ mới đủ để điều tra, nhưng không được chứa token, nội dung tài liệu hoặc dữ liệu cá nhân không phục vụ mục đích. Hệ thống audit cũng cần bảo vệ khỏi việc xóa/sửa bởi workload có thể bị xâm nhập.

## 18. Ví dụ thiết kế xuyên suốt: chia sẻ tài liệu đa vùng

### 18.1. Bối cảnh

Nền tảng cộng tác có hai vùng `Region A` và `Region B`. Kho ACL gốc ghi các quan hệ chia sẻ và phát sự kiện tới cache quyền ở mỗi vùng. API tra cứu và tải tệp được triển khai ở cả hai nơi; job tạo bản PDF và URL tải chạy bất đồng bộ. Chủ sở hữu kỳ vọng khi thu hồi quyền của một cộng tác viên, người đó không thể tiếp tục tải tài liệu mật.

Hệ thống hiện tại:

1. `POST /permissions/revoke` ghi `DENY` ở kho gốc và trả HTTP 200.
2. Một event được gửi qua queue để hai vùng xóa cache.
3. `GET /documents/:id` tin `ALLOW` từ cache tối đa 5 phút.
4. API tạo URL tải sống 30 phút, được object storage chấp nhận trực tiếp.
5. Job export tin rằng quyền ở thời điểm enqueue vẫn đủ cho lúc publish.

**Điểm yếu:** một thao tác thu hồi thành công tại nguồn có thể không chặn được API dùng cache cũ, URL còn hiệu lực hoặc job đã xếp hàng. Thay đổi TTL từ 5 phút xuống 5 giây giảm một phần cửa sổ nhưng không thu hồi được link sống 30 phút.

### 18.2. Yêu cầu an toàn

- Đường đọc metadata nhạy cảm và nội dung phải kiểm tra quyền với mức độ mới tương xứng.
- Thu hồi quyền tăng version tại nguồn có thẩm quyền; không để event grant cũ ghi đè event revoke.
- Từ chối cấp URL tải mới khi chủ thể không còn quyền.
- Với tài liệu yêu cầu thu hồi nhanh, không cấp URL trực tiếp sống lâu nếu storage không có cách chặn tại lúc tải.
- Worker kiểm tra lại quyền trước khi tạo tệp và trước khi công bố/trao quyền tải; job bị hủy hoặc kết thúc an toàn khi không còn quyền.
- Chỉ nhận event ACL từ service đáng tin, có outbox, deduplication và đối soát gap.
- Có audit đủ bằng chứng để xác định điểm thực thi đã dùng phiên bản quyền nào.

### 18.3. Luồng thu hồi thiết kế lại

```mermaid
sequenceDiagram
    participant O as Owner
    participant A as AuthZ Authority
    participant E as Outbox và Bus
    participant P as API/PEP
    participant W as Export Worker
    participant S as Storage Download Gate
    O->>A: Revoke principal B trên tài liệu X
    A->>A: Commit ACL v28 và outbox
    A-->>O: Committed v28
    A->>E: permission.revoked v28
    E->>P: Invalidate cache / cập nhật version
    E->>W: Invalidate pending capability
    P->>A: Kiểm tra mới cho download nhạy cảm
    A-->>P: DENY v28
    P-->>O: Trạng thái thu hồi theo cam kết đã xác minh
    W->>A: Kiểm tra lại trước khi publish
    A-->>W: DENY v28
    W->>W: Hủy output chưa công bố
    S->>A: Kiểm tra quyền tải mới nếu chính sách yêu cầu
```

Sơ đồ chỉ thể hiện các điểm kiểm soát mong muốn. Không phải mọi thành phần nhận event đồng thời, và câu trả lời cho chủ sở hữu phải phản ánh đúng mức đảm bảo thực tế. Nếu download gate không thể kiểm tra quyền trực tuyến, cần thiết kế capability hẹp, TTL tương xứng và công bố rõ giới hạn thu hồi đối với URL đã cấp.

### 18.4. Phân chia hành động theo yêu cầu nhất quán

| Hành động | Đường quyết định đề xuất | Nếu chưa đủ dữ liệu nhất quán |
| --- | --- | --- |
| Hiển thị bộ đếm lượt xem | Eventual read model | Hiển thị số liệu trễ có ghi chú khi cần |
| Liệt kê tên tài liệu mật | Read model có kiểm tra quyền đủ mới trước khi lộ metadata | Ẩn kết quả chưa xác minh |
| Đọc nội dung tài liệu mật | PEP kiểm tra ACL theo nguồn/cơ chế có độ mới đã cam kết | Từ chối/hoãn |
| Tạo URL tải | Kiểm tra quyền mới và ràng buộc phạm vi URL | Không tạo link |
| Thực thi export nền | Kiểm tra tại enqueue và trước publish, có hủy job | Không công bố kết quả |
| Thu hồi/chuyển owner | Commit có thứ tự ở nguồn có thẩm quyền | Không báo đã hoàn tất khi commit thất bại |
| Tìm kiếm dữ liệu ít nhạy cảm | Cache/read model theo TTL được duyệt | Có thể phục vụ dữ liệu đã được xác định an toàn |

### 18.5. Điều kiện nghiệm thu

Không chỉ kiểm tra “event đã xuất hiện trong queue”. Cần thử từ tài khoản thực sự bị thu hồi qua **mọi đường**: API đọc nội dung, tìm kiếm/metadata, URL đã phát, token, job export và service ở hai vùng. Kết quả phải khớp với hợp đồng thu hồi được tài liệu hóa. Nếu một đường được phép chậm áp dụng, phải có giới hạn, cảnh báo và lý do chấp nhận rủi ro.

## 19. Các lỗi thiết kế thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa ở kiến trúc |
| --- | --- | --- |
| `JWT signature valid` được xem là đủ quyền | Vai trò trong token có thể đã bị thu hồi | Kiểm tra quyền hiện tại cho thao tác nhạy cảm, chiến lược thu hồi token |
| Cache trả `ALLOW` khi policy service timeout | Biến mất kết nối thành cho phép | Trạng thái `UNKNOWN` và fail secure theo loại hành động |
| Cache key không có actor/tenant/action | Dùng nhầm quyết định của người khác | Scope key và policy version đầy đủ |
| `grant` event đến muộn bật lại quyền đã thu hồi | Consumer ghi đè theo thứ tự nhận | Version từ nguồn, idempotency, xử lý event gap |
| Chỉ gọi check ở gateway | Worker/endpoint nội bộ có thể bypass | PEP ở mọi điểm thực thi |
| Dùng search index như authority | Index trễ vẫn liệt kê tài nguyên đã thu hồi | Recheck quyền trước khi trả dữ liệu nhạy cảm |
| Chỉ kiểm tra quyền khi enqueue job | Job chạy sau khi quyền đã đổi | Recheck trước tác động, hủy/lease/fencing |
| Thu hồi ACL nhưng không xét signed URL | Link cũ vẫn tải được | TTL hẹp, gate có kiểm tra, quản lý revocation của capability |
| Publish event tách rời DB commit | Crash có thể mất thông báo thay đổi | Transactional outbox, retry, reconciliation |
| Ghi nhận thu hồi “hoàn tất” khi chỉ commit | Người dùng tưởng mọi PEP đã chặn | Nêu rõ mốc có hiệu lực và phạm vi cam kết |
| Chỉ đo độ trễ trung bình event | Bỏ sót replica/worker bị kẹt | Theo dõi độ trễ đuôi và kiểm chứng tại PEP |
| Dùng timestamp máy như version tuyệt đối | Đồng hồ lệch, đảo thứ tự ghi | Version/sequence có thứ tự từ authority |

## 20. Bài tập thực hành

### Tình huống

Một hệ thống SaaS có ba service: `identity`, `documents` và `export-worker`. Quyền được lưu tại `identity`, thay đổi được phát qua event bus sang Redis cache ở `documents`. Token của người dùng sống 60 phút; cache quyền sống 10 phút. Mỗi job export được tạo khi API kiểm tra quyền và sẽ chạy sau 5–20 phút. Object storage phát signed URL có thời hạn 1 giờ. Khi quản trị viên khóa một tài khoản bị nghi bị chiếm quyền, `identity` xác nhận “Đã khóa” ngay khi ghi database, nhưng các service khác chỉ nhận event theo cơ chế best effort.

**Yêu cầu:**

1. Vẽ sơ đồ ranh giới tin cậy và chỉ ra **ít nhất sáu** nơi quyền cũ có thể tiếp tục được sử dụng sau khi khóa tài khoản.
2. Phân biệt mốc `command accepted`, `source committed`, `replica applied` và `effective at PEP`; viết lại phản hồi UI để không hứa sai.
3. Đề xuất chiến lược cho API đọc tài liệu, export nhạy cảm, thay owner và xem số liệu tổng hợp; giải thích hành động nào cần kiểm tra đủ mới.
4. Mô tả cách dùng version/epoch, outbox và consumer idempotent để ngăn sự kiện cấp quyền cũ ghi đè thu hồi.
5. Đề xuất chính sách cho token đang còn hạn, job đang chờ/chạy và signed URL đã phát; chỉ rõ giới hạn nào không thể hoàn tác.
6. Thiết kế hành vi của `documents` và worker khi không kết nối được PDP trong 30 phút, tránh mặc định `ALLOW`.
7. Viết **ít nhất tám ca kiểm thử âm tính**, gồm đảo thứ tự event, mất event, stale cache, partition mạng, replay job, cache key thiếu tenant, URL còn hiệu lực và thay quyền giữa transaction.
8. Xác định metric, audit field và tiêu chí nghiệm thu dùng để chứng minh một lần khóa tài khoản đã có hiệu lực trên các điểm thực thi quan trọng.

### Gợi ý đối chiếu

Các cửa sổ stale có thể tồn tại ở token tự chứa, Redis cache, read replica, search index, job queue/worker, signed URL, CDN và request đang thực thi. Đường xử lý nhạy cảm cần kiểm tra quyền mới tại điểm sử dụng hoặc áp dụng cơ chế lease/version đủ mạnh; các đường ít nhạy cảm có thể dùng cache với TTL được duyệt. Một outbox commit cùng thay đổi gốc giúp không mất event ở ranh giới ghi/publish, nhưng consumer vẫn phải xử lý retry, duplicate, gap và sai thứ tự. Thu hồi token và URL cần cơ chế riêng; khi không có khả năng thu hồi trực tuyến, thời hạn đã phát là giới hạn còn tồn tại. Đặc biệt phải đo kết quả từ PEP, thay vì chỉ xác nhận database hoặc queue đã cập nhật.

## 21. Checklist cho review thiết kế

- [ ] Đã xác định nguồn sự thật cho tài khoản, vai trò, ACL, sở hữu tài nguyên và chính sách.
- [ ] Mỗi hành động nhạy cảm có PEP tại nơi thực thi; không dựa vào giao diện hay gateway duy nhất.
- [ ] Đã phân loại hậu quả của stale `ALLOW` và stale `DENY` với từng loại thao tác.
- [ ] Có mô tả mức nhất quán, độ mới và thời điểm quyết định truy cập có hiệu lực.
- [ ] Cache quyền có scope đầy đủ, TTL phù hợp, invalidation và hành vi rõ khi stale.
- [ ] Không chuyển lỗi `UNKNOWN` từ PDP thành `ALLOW` cho thao tác cần bảo vệ.
- [ ] Quyền bị thu hồi có version/epoch hoặc cơ chế tương đương được thực thi ở điểm sử dụng.
- [ ] Event ACL có nguồn xác thực, version, schema, idempotency và cơ chế xử lý gap.
- [ ] Ghi quyền nguồn và outbox có cơ chế tránh mất thông điệp ở ranh giới commit/publish.
- [ ] Các replica/read model có reconciliation và cảnh báo khi vượt độ trễ cho phép.
- [ ] Worker/job kiểm tra quyền đúng thời điểm, có expiration, idempotency và khả năng hủy.
- [ ] Token, session, lease, signed URL và cache tại storage/CDN có chính sách thu hồi riêng.
- [ ] Các thao tác ghi nhiều bước được bảo vệ khỏi TOCTOU bằng transaction/version/fencing phù hợp.
- [ ] Khi partition mạng, hệ thống giảm chức năng theo mức rủi ro và vẫn giữ đặc quyền tối thiểu.
- [ ] Audit ghi actor, resource, action, decision, policy/version, nguồn quyết định và correlation ID.
- [ ] Đã thử event đến muộn, trùng, mất, đổi thứ tự, cache hết hạn, token cũ và job đang chạy.
- [ ] Có chỉ số chứng minh thu hồi hiệu lực tại PEP, không chỉ chứng minh event đã được xử lý.
- [ ] Phản hồi giao diện và runbook mô tả đúng thời điểm commit, áp dụng và giới hạn không thể thu hồi.

## 22. Ghi nhớ

**Eventual consistency không tự làm hệ thống kém an toàn; rủi ro xuất hiện khi quyết định truy cập cần trạng thái mới nhưng lại tin vào dữ liệu cũ.** Kiến trúc phân tán an toàn phải xác định nguồn sự thật và ranh giới thực thi, phân loại thao tác theo hậu quả của stale allow, thiết kế version/epoch cùng cơ chế phân phối và đối soát, đồng thời kiểm tra quyền ở đúng thời điểm trước tác động nhạy cảm. Cache, token, job và signed URL có vòng đời độc lập nên phải có giới hạn thu hồi riêng. Khi chưa xác minh được quyền, hệ thống duy trì mặc định an toàn và phản hồi trạng thái chính xác; khi công bố đã thu hồi, phải biết cam kết đó có hiệu lực ở những PEP nào và được kiểm chứng ra sao.
