# Quản lý monitor ownership, tags và quyền chỉnh sửa

Một monitor có query đúng vẫn có thể trở thành điểm yếu vận hành nếu không ai chịu trách nhiệm duy trì, tag khiến thông báo đi sai đội hoặc quyền sửa rộng đến mức người không liên quan vô tình đổi cấu hình. Quản lý monitor cần gắn trách nhiệm, khả năng tìm kiếm và quyền thao tác vào cùng một quy trình có thể kiểm chứng.

Bài học thuộc chương **Định tuyến thông báo**, tập trung ownership, monitor tags và quyền chỉnh sửa trong Datadog. Các đội, service, metric và chính sách minh họa đều tự dựng cho lab. Nội dung hướng dẫn người học thiết kế và xác minh trong phạm vi được giao; bài viết không tự đổi quyền, sửa monitor, thay policy tổ chức hay gửi thông báo thật.

## 1. Tách bốn câu hỏi thường bị gộp làm một

Trước khi thay cấu hình, trả lời riêng bốn câu hỏi:

| Khía cạnh | Câu hỏi cần trả lời | Bằng chứng nên kiểm tra |
|---|---|---|
| Ownership | Ai chịu trách nhiệm monitor còn hữu ích và được bảo trì? | Đội phụ trách, người dự phòng và quy trình bàn giao |
| Tags | Monitor thuộc service/environment/mục đích nào? | Metadata gắn vào monitor, cùng quy ước giá trị |
| Quyền thao tác | Ai được xem, sửa hoặc làm im thông báo? | Role permissions và hạn chế trên tài nguyên |
| Routing | Transition/group này thực sự thông báo cho ai? | Recipient, template và notification rules có hiệu lực |

Một monitor được gắn đội `checkout-lab` không tự chứng minh người trực của đội đã nhận Page. Một tag `team:checkout-lab` cũng không đủ để kết luận chỉ đội đó được sửa monitor. Cần kiểm tra cơ chế ownership, access và routing đang được cấu hình trong organization.

Mặt khác, không nên nói tags không bao giờ ảnh hưởng quyền. Datadog có Team-based Restriction Policies đang Preview và các cơ chế dựa trên Team; khi tổ chức áp dụng, tag/đội có thể tham gia chính sách quyền. Tham khảo [Manage Your Access with Teams](https://docs.datadoghq.com/account_management/guide/teams-and-access/).

Vì vậy, cách làm đúng là tìm policy thực có hiệu lực, thay vì suy quyền từ tên tag hoặc suy rằng thay metadata luôn không có tác động.

## 2. Ownership là trách nhiệm duy trì, không chỉ tên người tạo

Creator cho biết ai tạo tài nguyên; owner vận hành là người hoặc đội nhận trách nhiệm về mục tiêu, cấu hình và vòng đời của monitor. Hai vai trò có thể trùng lúc đầu rồi khác nhau khi nhân sự hoặc hệ thống thay đổi.

Một đội sở hữu monitor nên biết:

- Monitor bảo vệ triệu chứng hoặc mục tiêu nào của service/hạ tầng.
- Query dùng metric, log hay trace nào; đơn vị và phạm vi dữ liệu là gì.
- Threshold, evaluation window và missing-data behavior có lý do gì.
- Notification tới đâu, ai xử lý chính và recovery được chuyển giao thế nào.
- Ai được sửa cấu hình, ai có thể mute trong sự cố và cách tìm người dự phòng.
- Khi nào cần sửa, chuyển giao hoặc ngừng sử dụng monitor.

Ví dụ, đội checkout sở hữu monitor latency của endpoint thanh toán, còn đội platform duy trì Datadog Agent. Khi latency tăng, checkout điều tra đường request; khi telemetry mất, platform có thể hỗ trợ khôi phục nguồn dữ liệu. Cần có owner chính của monitor và đường phối hợp rõ, tránh gắn nhiều đội rồi để mọi đội đều nghĩ đội khác phụ trách.

Không cần biến mọi thay đổi nhỏ thành một quy trình phê duyệt mới. Cần xác định sẵn phạm vi đội được chủ động sửa, trường hợp ảnh hưởng chéo cần phối hợp và cách ghi lại lý do thay đổi. Chính sách cụ thể do tổ chức thống nhất, không phải một workflow bắt buộc được Datadog tự suy từ ownership.

## 3. Biểu diễn đội sở hữu bằng một danh tính ổn định

Datadog Teams giúp tổ chức tài nguyên theo đội. Trang team có Resources và phần cấu hình On-Call riêng; nguồn tài nguyên sở hữu và cấu hình lịch trực cần được xác minh riêng. Xem [Team Management](https://docs.datadoghq.com/account_management/teams/manage/).

Một hồ sơ ownership lab có thể gồm:

```text
Monitor: [LAB] Checkout latency
Owner chính: checkout-lab
Đầu mối phối hợp telemetry: platform-lab
Mục tiêu: phát hiện độ trễ cần người lab điều tra
Nguồn cấu hình chuẩn: vị trí cấu hình do nhóm chỉ định
Đích nhận việc: route lab đã kiểm chứng
Người/đội xử lý khi owner chính không sẵn sàng: theo quy trình lab
```

Đây là mô tả trách nhiệm, không phải payload API. Khi gắn đội trong giao diện, chọn đúng Team đang tồn tại và đối chiếu handle, membership cùng người quản lý. Tên hiển thị gần giống không bảo đảm là cùng đội.

Ưu tiên đội có vòng đời rõ thay cho một tên cá nhân trong title. Tuy vậy, chỉ gắn Team cũng không giải quyết ownership nếu membership đã lỗi thời, không ai đọc route hoặc không ai biết mục tiêu monitor.

Một số monitor nền tảng có phạm vi nhiều service. Với chúng, có thể để đội platform chịu trách nhiệm cấu hình chung và chỉ rõ các đội ứng dụng phối hợp. Không gán `service:checkout` cho monitor toàn cụm chỉ để tận dụng route checkout nếu metadata đó làm người đọc hiểu sai phạm vi.

## 4. Phân biệt monitor tags, query tags và group tags

Ba loại thông tin có thể dùng cùng tên key nhưng nằm ở các vị trí khác nhau:

| Vị trí | Ví dụ | Tác dụng cần hiểu |
|---|---|---|
| Tag gắn lên monitor | `team:checkout-lab`, `env:lab` | Mô tả tài nguyên monitor; có thể tham gia tìm kiếm, rule hoặc policy tương ứng |
| Filter trong query | `{env:lab,service:checkout}` | Chọn telemetry được query |
| Dimension được group | `by {host}` | Tạo các nhóm giá trị để đánh giá theo query/cấu hình |

Datadog định nghĩa trường `tags` của monitor riêng với trường `query`; xem [Monitors API — Create a monitor](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/). Thêm metadata vào monitor không tự thay filter của phép đo.

Ví dụ query tự dựng cho metric lab, đơn vị giả định là mili giây:

```text
avg(last_5m):avg:lab.checkout.duration_ms{env:lab,service:checkout} > 300
```

Metadata tương ứng có thể là:

```json
{
  "tags": [
    "env:lab",
    "service:checkout",
    "team:checkout-lab",
    "monitor_purpose:latency"
  ]
}
```

Đây chỉ là hai mảnh minh họa, không phải cấu hình tạo monitor hoàn chỉnh và chưa được chạy. Metric, window và threshold không phải khuyến nghị cho production.

Nếu metadata vẫn `env:lab` nhưng query bị đổi thành `env:prod`, monitor có thể đo production trong khi người tìm theo metadata hoặc rule hiểu nó là lab. Nếu query đúng `env:lab` nhưng metadata bị gắn `env:prod`, routing hoặc quản lý tài nguyên có thể sai theo chiều ngược lại.

Khi thay tag, vì thế cần hỏi “tag ở đâu?” trước. Sửa tag metadata để tìm monitor không tự chữa được dữ liệu đầu vào thiếu tag. Thay dimension trong query cũng có thể thay số group và cách cảnh báo; đó là thay đổi logic đánh giá cần xem riêng.

## 5. Xây một quy ước tag nhỏ và có ý nghĩa

Một bộ tag tốt phục vụ tìm kiếm, phân công và các policy thực sự cần dùng. Không cần sao chép mọi tag của host hoặc container lên monitor.

Ví dụ quy ước của lab:

| Key minh họa | Giá trị mẫu | Quy tắc thiết kế của lab |
|---|---|---|
| `service` | `checkout` | Tên service ổn định, khớp phạm vi mục tiêu |
| `env` | `lab` | Nêu environment đúng với cách monitor được dùng |
| `team` | `checkout-lab` | Đối chiếu Team thực và quy ước ownership đang áp dụng |
| `monitor_purpose` | `latency` | Phân loại mục tiêu theo danh sách nhóm đã thống nhất |
| `managed_by` | `platform-config` | Cho biết nơi chịu trách nhiệm duy trì cấu hình |

`monitor_purpose` và `managed_by` là quy ước tự dựng, không phải key bắt buộc phổ quát của Datadog. Đừng dùng tên tag như một cam kết tự động hóa nếu chưa có cơ chế đọc và áp dụng nó.

Quy ước nên định nghĩa cả các trường hợp khó:

- Monitor nhiều environment dùng giá trị nào, hoặc có cần tách thành monitor riêng?
- Monitor chung nhiều service thuộc ai và có thật sự cần tag `service` đơn trị không?
- Ai cập nhật ownership khi service chuyển đội?
- Giá trị cũ được đổi tên ra sao để rule tìm kiếm và routing không bị bỏ lại?
- Tag nào có thể bỏ, tag nào phải giữ vì policy hoặc tích hợp đang dùng?

Tránh đưa email cá nhân, credential, request ID hoặc nội dung người dùng vào tag quản trị monitor. Những giá trị đó thường không giúp ownership ổn định và có thể làm metadata khó quản lý hoặc lộ thông tin.

Tag quản trị monitor và tag trên custom metric là hai lớp khác nhau. Gắn thêm một tag vào monitor không tự có nghĩa đã tăng số timeseries metric; ngược lại, sửa instrumentation để phát thêm tag lên telemetry có tác động riêng tới cardinality/thu thập cần được đánh giá theo cấu hình sản phẩm.

## 6. Dùng tag policies để kiểm tra quy ước

Datadog Monitor Settings có ba dạng tag policy: bắt buộc key và giá trị trong danh sách; bắt buộc key nhưng cho tự chọn giá trị; hoặc key tùy chọn nhưng nếu có thì giá trị phải hợp lệ. Policy áp dụng cho toàn bộ monitor trong organization. Xem [Monitor Settings — Tag policies](https://docs.datadoghq.com/monitors/settings/#tag-policies).

Thiết kế giả định:

| Chính sách lab | Ý nghĩa |
|---|---|
| Bắt buộc `env`, chỉ chấp nhận các giá trị đã thống nhất | Tránh nhiều cách viết environment gây lệch scope quản trị |
| Bắt buộc key mô tả owner theo mô hình tổ chức | Không tạo tài nguyên mới thiếu thông tin phân công |
| Mục đích monitor tùy chọn, nếu có phải trong danh sách | Hỗ trợ phân loại mà chưa ép mọi loại monitor vào cùng một mẫu |

Tag hợp lệ về cú pháp chưa bảo đảm ownership có thật. Giá trị `team:checkout-lab` có thể được viết đúng nhưng đội không còn người quản lý hoặc không sở hữu service đó. Policy validation và kiểm chứng vận hành bổ sung cho nhau.

Monitor cũ không phù hợp policy vẫn tiếp tục alert/notify, nhưng cần sửa tag để đáp ứng policy trước khi đổi cấu hình khác. Vì vậy, triển khai policy cần kiểm tra tác động lên tài nguyên đang có, không coi policy mới sẽ tự dừng mọi monitor chưa hợp lệ.

Quyền sửa policy cấu hình tổ chức khác quyền sửa một monitor. Đối chiếu `monitor_config_policy_write` trong [Role Permissions — Monitors](https://docs.datadoghq.com/account_management/rbac/permissions/#monitors). Trong bài tập, chỉ thiết kế policy trừ khi phạm vi được giao bao gồm thay policy organization; không bật policy toàn tổ chức chỉ để sửa một tag lab.

## 7. Đọc quyền nền theo hành động cần làm

Role permissions là một lớp của quyền hữu hiệu. Datadog liệt kê các quyền monitor riêng; đừng suy quyền chỉ từ tên role hiển thị. Tham khảo [Datadog Role Permissions — Monitors](https://docs.datadoghq.com/account_management/rbac/permissions/#monitors).

| Quyền | Phạm vi hành động cần phân biệt |
|---|---|
| `monitors_read` | Xem monitor |
| `monitors_write` | Sửa, xóa và resolve monitor riêng lẻ |
| `monitors_downtime` | Đặt downtime để mute, đồng thời phải đáp ứng quyền trên monitor |
| `monitor_config_policy_write` | Quản lý monitor configuration policies |
| `monitor_notification_rules_write` | Quản lý monitor notification rules |

Người cần đọc cấu hình để điều tra không mặc nhiên cần quyền quản lý policy toàn tổ chức. Người cần chỉnh một monitor cũng chưa chắc được phép thay rule có ảnh hưởng nhiều đội.

Một cách thiết kế phân công lab:

| Vai trò công việc | Nhu cầu thực tế | Câu hỏi trước khi cấp quyền |
|---|---|---|
| Người quan sát | Đọc trạng thái và cấu hình cần thiết | Có thật sự cần thao tác thay đổi không? |
| Người duy trì checkout lab | Sửa monitor thuộc phạm vi đội | Những monitor nào thuộc trách nhiệm của họ? |
| Người trực | Điều tra và có thể mute theo quy trình | Có thể tách mute khỏi sửa cấu hình trong organization này không? |
| Người quản lý policy | Duy trì chuẩn tag/routing/quyền | Tác động tới đội khác đã rõ chưa? |
| Tự động hóa | Áp cấu hình đã được quản lý | Danh tính, scope và tài nguyên được phép thay đổi là gì? |

Đây là ma trận nhu cầu, không phải năm role có sẵn bắt buộc trong sản phẩm. Khi triển khai, kiểm tra các role và nguồn quyền thực mà tài khoản đang có.

Nếu người dùng bị từ chối, phân biệt thiếu quyền nền với bị giới hạn trên tài nguyên. Thêm một quyền nền rất rộng để chữa mọi lỗi truy cập có thể làm quyền vượt quá phạm vi cần thiết mà vẫn không giải thích được chính sách hạn chế monitor.

## 8. Hạn chế quyền trên từng monitor

Datadog cho phép hạn chế thao tác trên monitor theo Team, role hoặc user; hạn chế áp dụng cả UI và API. Creator có edit rights theo hành vi mặc định. Xem [Configure Monitors — Permissions](https://docs.datadoghq.com/monitors/configuration/#permissions).

Các mức trên monitor bị hạn chế cần phân biệt:

| Mức trên tài nguyên | Khả năng được mô tả |
|---|---|
| Viewer | Xem monitor |
| Muter | Xem và mute; không sửa/xóa |
| Editor | Xem, mute, sửa và xóa |

Muter và downtime access controls hiện được tài liệu đánh dấu Preview; organization chưa có Muter cần đối chiếu mô hình được hỗ trợ. Không hứa rằng ở mọi tài khoản đều có thể cấp mute-only theo cùng giao diện.

Trong môi trường lab được phép, luồng cấu hình được hướng dẫn là mở **Define permissions and audit notifications → Edit Access → Restrict Access**, chọn principal và access level. Hộp thoại yêu cầu giữ ít nhất một role hoặc team mà người cấu hình thuộc về với Editor trước khi lưu. Xem [Granular access controls for monitors](https://docs.datadoghq.com/monitors/configuration/#granular-access-controls).

Trước khi lưu, đối chiếu mô hình mong muốn:

```text
Monitor checkout lab
- Đội duy trì được xác nhận: quyền sửa phù hợp
- Người chỉ đọc: không được sửa cấu hình
- Người trực: quyền xử lý cần thiết theo cơ chế có sẵn
- Danh tính triển khai cấu hình: quyền đúng với quy trình quản lý
- Đường khôi phục quyền khi bàn giao: đã có chủ thể chịu trách nhiệm
```

Danh sách này không tự cấp quyền nền. Ngược lại, có quyền nền phù hợp cũng không có nghĩa bỏ qua được hạn chế trên monitor. Xác minh hành động dưới danh tính thực cần làm việc, không chỉ nhìn tài khoản quản trị đang mở được nút Edit.

Hạn chế chỉnh sửa giúp quản lý thay đổi; không nên mô tả nó như biện pháp tự động ẩn mọi nội dung monitor hoặc telemetry khỏi người khác. Cần kiểm tra quyền đọc và kiểm soát dữ liệu ở lớp tương ứng.

## 9. Quyền mute khác quyền thay logic cảnh báo

Mute làm im notification theo cơ chế đang dùng; nó không sửa nguồn lỗi hay chứng minh hệ thống đã khỏe. Người trực có thể cần mute một phần trong cửa sổ bảo trì nhưng không cần đổi query, threshold hoặc xóa monitor.

Theo cấu hình quyền monitor hiện hành, mute còn yêu cầu **Manage Downtimes**; quyền Viewer trên monitor không đủ để mute thông qua downtime. Nếu có Muter, có thể dùng để tách khả năng này khỏi quyền sửa. Đối chiếu [Monitor access levels](https://docs.datadoghq.com/monitors/configuration/#access-levels).

Khi thiết kế quyền trực vận hành, ghi rõ:

- Đối tượng nào được phép im thông báo: một group hay phạm vi rộng hơn?
- Khoảng thời gian và lý do mute được ghi ở đâu?
- Ai theo dõi hết thời gian hoặc khôi phục trạng thái nhận thông báo?
- Nếu cần đổi threshold/query, chuyển cho ai chịu trách nhiệm cấu hình?

Không cấp quyền Editor chỉ để tiện bấm mute nếu organization đã có cơ chế mute-only phù hợp và nhu cầu đã được xác định. Nếu chưa có, ghi đúng giới hạn đang tồn tại và phân công xử lý theo quy trình hiện có; không giả lập một quyền mà sản phẩm chưa hỗ trợ tại tài khoản đó.

Trong một monitor nhiều group, người trực cần hiểu phạm vi thao tác trước khi làm. Mục tiêu “tạm giảm nhiễu của host lab” khác với làm im toàn bộ service. Đây là trách nhiệm vận hành bổ sung cho việc giao diện có cho phép thao tác hay không.

## 10. Membership của Team là một phần của quản lý quyền

Nếu quyền tài nguyên được gắn cho Team, ai được vào Team trở thành câu hỏi về quyền truy cập. Theo [Team Management — Team modification permissions](https://docs.datadoghq.com/account_management/teams/manage/#team-modification-permissions), invite-only teams có thể dùng làm access-control recipients; open teams cho phép bất kỳ ai trong organization sửa membership thì không dùng được theo cách đó.

Không nên chọn một Team làm principal rồi bỏ qua người có quyền thêm thành viên. Hãy xác minh:

| Đối tượng quản lý | Điều cần biết |
|---|---|
| Thành viên đội | Ai thực sự cần truy cập monitor? |
| Người quản lý membership | Ai được thêm/bớt người và theo quy trình nào? |
| Đội cha/đội con | Có cấu hình kế thừa quyền nào tham gia không? |
| Nguồn đồng bộ danh tính | Membership được quản lý trực tiếp hay từ hệ thống danh tính? |
| Người rời đội | Các role hoặc grant cá nhân khác còn giữ quyền không? |

Việc rời một Team không chứng minh đã mất mọi quyền nếu người đó vẫn được cấp qua role hoặc grant khác. Ngược lại, một thành viên mới có thể chưa làm được việc nếu role nền, quyền tài nguyên hoặc quyền dữ liệu chưa đáp ứng nhu cầu.

Các cơ chế Team-linked Roles và Team-based Restriction Policies có trạng thái hỗ trợ riêng. Xem [Manage Your Access with Teams](https://docs.datadoghq.com/account_management/guide/teams-and-access/) và xác nhận cơ chế organization đã bật. Một tag `team` dùng để lọc giao diện không tự chứng minh cùng cơ chế đang quản lý quyền.

Khi chuyển service sang đội mới, bàn giao cả ownership, membership/principal hợp lệ và routing. Đổi mỗi tên đội trong mô tả sẽ để lại các grant cũ hoặc đường nhận thông báo cũ nếu chúng được quản lý riêng.

## 11. API và tự động hóa phải dùng cùng mô hình trách nhiệm

Một monitor do pipeline triển khai vẫn cần owner vận hành. Tài khoản tự động tạo ra tài nguyên không thay thế đội quyết định mục tiêu và xử lý khi cấu hình gây bỏ sót cảnh báo.

Datadog có `restricted_roles` để giới hạn theo role; `null` có nghĩa mở chỉnh sửa cho người có Monitors Write phù hợp, không phải mở cho công chúng. Restriction Policies API hỗ trợ quản lý theo team/user ngoài roles; mute-only dùng cơ chế policy tương ứng thay vì suy từ `restricted_roles`. Xem [How to set up RBAC for Monitors](https://docs.datadoghq.com/monitors/guide/how-to-set-up-rbac-for-monitors/).

Không cần gọi API hoặc tạo credential để làm bài thiết kế này. Khi triển khai tự động hóa thực tế, ghi rõ:

1. Danh tính nào thực hiện request và ai quản lý danh tính đó.
2. Quyền/scopes và restrictions nào cần để sửa đúng tài nguyên.
3. File hoặc hệ thống nào là nguồn cấu hình được nhóm công nhận.
4. Cách xử lý thay đổi tạm thời qua UI khi pipeline sẽ áp lại cấu hình.
5. Cách nhận biết request thất bại, drift và các thay đổi ngoài ý muốn.

Datadog service accounts là danh tính không tương tác có thể sở hữu application keys; dùng chúng cho tự động hóa giúp tránh phụ thuộc application key cá nhân ngừng hoạt động khi người đó bị vô hiệu hóa. Tham khảo [Service Accounts](https://docs.datadoghq.com/account_management/org_settings/service_accounts/). Service account vẫn cần quyền phù hợp và người chịu trách nhiệm quản lý; nó không mặc nhiên là administrator.

Nếu pipeline coi một file là nguồn chuẩn, thay đổi qua UI có thể bị lần triển khai tiếp theo ghi đè tùy thiết kế pipeline. Khi xử lý khẩn, cần đưa thay đổi hợp lệ về nguồn quản lý hoặc thống nhất cách khôi phục. Gắn tag `managed_by` không tự tạo đồng bộ giữa UI và repository.

Không chia sẻ key cá nhân để nhóm khác “sửa hộ”. Bàn giao quyền tài nguyên và danh tính triển khai bằng cơ chế quản lý đã có, giữ secret trong nơi được chỉ định.

## 12. Quyền monitor không thay thế kiểm soát telemetry nhạy cảm

Quyền xem/sửa monitor, quyền trực tiếp đọc telemetry và nội dung được đưa ra notification là các lớp cần xem riêng. Có quyền sửa monitor không tự có nghĩa được đọc mọi log qua Explorer; có quyền đọc một số log cũng không tự xác định toàn bộ dữ liệu monitor có thể đánh giá.

Đặc biệt, tài liệu [Data Access Control — Monitors](https://docs.datadoghq.com/account_management/rbac/data_access/#monitors) nêu monitor hoạt động dưới system user có toàn quyền dữ liệu, trong khi người dùng trực tiếp query bị giới hạn theo quyền dữ liệu của họ. Vì vậy, cần quản lý việc tạo/sửa monitor đọc dữ liệu nhạy cảm và nội dung nó xuất ra; không giả định monitor chỉ thấy đúng phần Explorer của người tạo.

Ví dụ tự dựng: một nhóm có quyền duy trì monitor đếm lỗi cần bảo vệ thông tin khách hàng. Message chỉ cần service, environment, triệu chứng và đường điều tra phù hợp. Chép raw log chứa payload khách hàng vào channel rộng có thể tạo bản sao dữ liệu ở nơi không được kiểm soát như nguồn ban đầu.

Khi xem xét một thay đổi monitor, hỏi:

- Query có đi vào dữ liệu ngoài mục tiêu cần bảo vệ không?
- Message, snapshot hoặc biến template có thể làm lộ thông tin gì?
- Ai có thể đọc đích nhận thông báo, kể cả người không mở được log nguồn?
- Đội xử lý có quyền tới tài nguyên điều tra cần thiết theo phạm vi được giao không?

Đừng khắc phục lỗi người trực không mở được log bằng cách tùy tiện cấp quyền rộng hoặc chép toàn bộ dữ liệu vào message. Chọn cách cấp quyền và context phù hợp với mục tiêu điều tra.

## 13. Đánh giá tác động của tag và ownership tới routing

Monitor notification rules match theo notification tagset, không đơn giản chỉ đọc tên trong title. Recipient có thể tới từ rule ngoài message; xem [Monitor Notification Rules](https://docs.datadoghq.com/monitors/notify/notification_rules/).

Nếu rule dựa vào `team`, `service` hoặc `env`, sửa metadata có thể thay đích nhận theo cấu hình rule đang có. Với monitor nhiều group, kiểm tra theo group/transition liên quan và Recipient Summary; đừng suy rằng mọi filter trong query đều biến thành cùng một bộ metadata định tuyến.

Ví dụ thay đội sở hữu từ `checkout-lab` sang `commerce-lab`:

| Thành phần | Điều cần đối chiếu khi chuyển giao |
|---|---|
| Team liên kết với monitor | Đội mới có đúng là owner đã nhận trách nhiệm không? |
| Monitor tag `team` | Có đang được rule, policy quyền hoặc công cụ quản lý dùng không? |
| Query | Phạm vi cần phát hiện có đổi hay chỉ đổi người duy trì? |
| Recipient trong message | Có handle cũ được viết trực tiếp trong template không? |
| Recipient từ rule | Rule nào áp dụng trước/sau thay đổi và tại group nào? |
| Access principals | Ai được sửa/mute sau khi ownership đổi? |
| Tài nguyên liên quan | Runbook, dashboard và quyền đọc dữ liệu có cần bàn giao không? |

Không gắn thêm mọi biến thể tên đội để “đảm bảo khớp” nếu chúng làm thông tin mâu thuẫn. Cần quy ước rõ một monitor nhiều owner có được hỗ trợ thế nào và nguồn nào xác định routing thực.

Khi organization dùng dynamic routing, điều kiện hỗ trợ và cấu hình service/Team còn tham gia. Tài liệu hiện đánh dấu dynamic routing là Preview; xác minh tài khoản đã dùng cơ chế đó trước khi dựa vào nó để bàn giao.

Sửa tag có thể không đổi điều kiện vượt threshold nhưng vẫn đổi ai biết sự cố hoặc ai có quyền sửa. Vì vậy, metadata là cấu hình vận hành có tác động, không chỉ trang trí cho danh sách monitor.

## 14. Một quy trình thay đổi có phạm vi rõ

Quy trình sau là gợi ý cho nhóm lab, có thể điều chỉnh theo cách tổ chức đang làm. Nó nối mục tiêu thay đổi với bằng chứng cần giữ.

1. **Chốt vấn đề.** Đang sửa owner sai, thiếu tag, quyền quá rộng hay người trực không thao tác được? Đừng gộp tất cả vào một thay đổi khó giải thích.
2. **Xác định đúng tài nguyên.** Dùng monitor ID, organization/site và environment; title giống nhau chưa đủ.
3. **Ghi cấu hình trước.** Giữ ownership, tags, query, recipients và access policy liên quan bằng cách quản lý được phép, không kèm secret.
4. **Lập trạng thái mong muốn.** Ai chịu trách nhiệm, ai sửa/mute, ai chỉ đọc, notification đi đâu và policy nào tham gia.
5. **Đối chiếu tác động chéo.** Kiểm tra rule routing, tag policies, danh tính triển khai và người cần duy trì quyền sau khi lưu.
6. **Thực hiện đúng phạm vi đã được giao.** Ưu tiên một tài nguyên hoặc tập nhỏ đã xác định trước khi áp dụng hàng loạt.
7. **Xác minh kết quả và bàn giao.** Kiểm tra cấu hình đã lưu, quyền hữu hiệu cần thiết và đường nhận thông báo chịu tác động; ghi phần chưa kiểm chứng.

Nếu chỉ đổi ownership, tránh vô tình sửa window, query hoặc threshold cùng lúc. Nếu mục tiêu buộc phải đổi nhiều thành phần, ghi rõ quan hệ giữa chúng và kết quả mong đợi.

Cách khôi phục cũng cần cụ thể. “Đổi tag lại” chưa đủ khi đã thay role principal, rule routing hoặc nguồn triển khai. Nêu thành phần cần đưa về trạng thái nào và ai còn quyền làm điều đó.

Việc có quyền thao tác không tự xác định trách nhiệm thay đổi. Một kỹ sư có Editor vì vai trò hỗ trợ vẫn cần tuân theo phạm vi đội đã thống nhất. Ngược lại, người là owner nghiệp vụ nhưng chưa có quyền sửa cần đường phối hợp phù hợp, không dùng chung tài khoản của đồng nghiệp.

## 15. Theo dõi ai đã đổi cấu hình và đổi điều gì

Audit hữu ích khi trạng thái hiện tại không giải thích được một cảnh báo trước đó hoặc khi quyền/tags thay đổi ngoài dự kiến.

Nếu organization có khả năng Audit Trail và người học được cấp quyền xem, có thể lọc các thay đổi monitor bằng ví dụ chính thức:

```text
@evt.name:Monitor @asset.type:monitor @action:modified
```

Sau đó dùng facet như Asset ID để thu hẹp vào đúng monitor và thời gian. Tài liệu hướng dẫn xem người thực hiện, tóm tắt và **Inspect Changes (Diff)**; xem [Track Monitor Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/).

Đây là query tra cứu minh họa, chưa được chạy trong bài. Không giả định lịch sử có sẵn vô hạn hoặc tài khoản nào cũng có cùng khả năng; ghi khoảng thời gian và bằng chứng thực sự nhìn thấy.

Khi đọc một thay đổi, nối nó với tác động:

| Thay đổi | Câu hỏi vận hành |
|---|---|
| Owner/Team | Đội mới có xác nhận trách nhiệm và quyền phù hợp không? |
| `env`, `service`, `team` | Routing, tìm kiếm hoặc policy quyền bị ảnh hưởng ra sao? |
| Access restriction | Có grant ngoài dự kiến hoặc người duy trì mất quyền không? |
| Query/threshold | Đây có phải thay đổi logic đã được dự kiến hay chỉ là thao tác kèm theo? |
| Recipient/rule | Đường trigger và recovery có còn phù hợp không? |

Datadog cũng có cấu hình audit notifications cho thay đổi monitor trong phần permissions/audit của editor. Nếu sử dụng, ghi rõ ai nhận và việc bật nó có thể phát sinh notification theo cấu hình. Audit notification là tín hiệu theo dõi, không tự thay thế quyền hạn chế sửa hoặc quy trình bàn giao.

Một log cho thấy ai đã sửa không tự chứng minh sửa đúng mục tiêu. Cần xem lý do, cấu hình trước/sau và kết quả liên quan. Với thay đổi qua service account, đội quản lý pipeline phải giúp liên kết danh tính tự động với lần triển khai hoặc yêu cầu cụ thể theo khả năng ghi nhận đang có.

## 16. Tình huống minh họa: gắn tên đội nhưng chưa kiểm soát quyền

Giả sử lab có monitor latency checkout. Người tạo gắn `team:checkout-lab` và nghĩ chỉ đội này được sửa. Một kỹ sư của đội khác vẫn chỉnh được query vì quyền hữu hiệu chưa bị hạn chế như người tạo tưởng.

Tình huống này chưa cho thấy Datadog bỏ qua ACL. Giả thuyết đầu tiên cần kiểm tra là ACL/policy nào thực sự tồn tại, thay vì coi tag đã là ACL.

Một trình tự phân tích:

1. Xác định monitor ID và đọc trạng thái quyền hiện tại.
2. Xác minh role nền của danh tính đã sửa và những principal được phép trên monitor.
3. Kiểm tra organization có Team-based Restriction Policy liên quan hay chỉ gắn metadata.
4. Đối chiếu audit để biết thay đổi nào đã diễn ra, vào lúc nào.
5. Thiết kế grant cho đội duy trì và khả năng xử lý của người trực theo nhu cầu thực.
6. Sau thay đổi được phép, kiểm tra lại cả trường hợp cần được phép lẫn trường hợp cần bị từ chối.

Tiếp theo, giả sử monitor có metadata `env:lab` nhưng query đã trỏ sang production. Đổi ACL sẽ giảm nguy cơ thay đổi tiếp, nhưng không tự sửa phạm vi query sai đang tồn tại. Cần owner đánh giá lại logic, scope và đường notification bằng dữ kiện phù hợp.

Cuối cùng, nếu đội đã chuyển từ checkout sang commerce nhưng message còn handle checkout, đổi Team liên kết không chắc xóa handle cũ viết trực tiếp trong template. Cần bàn giao routing riêng.

Các ví dụ này là tự dựng, không kết luận về tài khoản thật. Chúng cho thấy ba việc cần làm cùng nhau: sửa trạng thái sai, quản lý quyền thay đổi và xác nhận người chịu trách nhiệm tiếp tục duy trì.

## 17. Bài thực hành với một monitor lab

Mục tiêu là tạo được một hồ sơ ownership, tag contract và ma trận quyền có thể kiểm chứng. Không cần thay role hoặc policy toàn organization để hoàn thành phần thiết kế.

### Bước 1: chốt đối tượng và chủ sở hữu

Chọn một monitor lab trong phạm vi được giao, hoặc dùng mô tả giả định nếu chưa có quyền tài khoản. Ghi monitor ID tham chiếu nếu có, site, service, environment, mục tiêu và owner chính.

Đọc query để phân biệt scope dữ liệu với tags quản trị. Nếu có group, ghi các dimension liên quan; không suy chúng từ title.

### Bước 2: viết bảng trạng thái mong muốn

Ví dụ dưới đây là thiết kế lab, không khẳng định quyền của người dùng thật:

| Danh tính/công việc | Xem | Sửa cấu hình | Mute | Ghi chú |
|---|---|---|---|---|
| Người đọc lab | Theo quyền đọc được cấp | Không cần | Không cần | Chỉ điều tra thông tin được phép |
| Đội duy trì checkout lab | Có | Có trong phạm vi đã giao | Theo cơ chế quyền hợp lệ | Owner mục tiêu và cấu hình |
| Người trực lab | Có | Không mặc định cần | Nếu được phân công và có hỗ trợ phù hợp | Xem xét Muter và Manage Downtimes |
| Danh tính triển khai | Đủ cho quy trình | Chỉ tài nguyên được quản lý | Chỉ nếu quy trình cần | Không dùng tài khoản cá nhân chia sẻ |

Ghi rõ những capability chưa có ở organization, ví dụ chưa bật Muter. Không điền “đã tách mute-only” chỉ vì mô hình lý tưởng của bảng có cột đó.

### Bước 3: lập tag contract và rà routing

Đề xuất metadata nhất quán với mục tiêu, chẳng hạn `env:lab`, `service:checkout`, Team thực tương ứng và một phân loại mục đích. Đối chiếu các policy đang có; chỉ đề xuất thay policy tổ chức nếu thuộc phạm vi bài được giao.

Xác định recipient đến từ message hay notification rule. Nếu cần đổi Team/tag, ghi đích trước/sau mong muốn và các transition cần kiểm tra lại. Đánh dấu đường liên quan production để tránh đưa vào thử nghiệm lab.

### Bước 4: xác minh quyền một cách phù hợp

Ưu tiên đọc cấu hình quyền hữu hiệu và dùng danh tính kiểm tra đã được cấp cho lab. Nếu bài cho phép xác minh thao tác sửa, dùng thay đổi nhỏ, có thể khôi phục trên monitor lab và kiểm tra đúng phần đã đổi. Không thử xóa tài nguyên thật hoặc tìm cách vượt restriction để “chứng minh bị chặn”.

Cần có cả trường hợp dương và âm: người được giao duy trì làm được việc cần thiết; người chỉ đọc không có khả năng sửa ngoài thiết kế. Nếu chỉ dùng tài khoản administrator để nhìn cấu hình, ghi rằng hành vi của người đọc/người trực chưa được xác minh trực tiếp.

Mute hoặc gửi test notification là hành động có tác động riêng, cần thuộc phạm vi thực hành. Việc kiểm tra quyền sửa không tự yêu cầu gây sự cố, tắt cảnh báo hoặc gọi người trực.

### Bước 5: ghi kết quả và điều còn thiếu

Tách các kết luận:

- Ownership đã được đội xác nhận hay mới chỉ gắn nhãn.
- Tags hợp lệ theo quy ước và có khớp scope mục tiêu không.
- Access policy mong muốn đã lưu chưa; danh tính nào đã được kiểm chứng.
- Routing có chịu tác động và đã kiểm tra tới mức nào.
- Nguồn cấu hình tự động có cần cập nhật để tránh ghi đè không.

Bài tập đạt mục tiêu khi người học giải thích được ai chịu trách nhiệm, ai được thao tác và bằng chứng nào hỗ trợ kết luận. Một tag đúng cú pháp hoặc một ảnh hộp thoại quyền chưa đủ cho tất cả các câu hỏi đó.

## 18. Duy trì danh mục và bàn giao khi đội thay đổi

Monitor List hỗ trợ tìm kiếm và các thao tác quản trị, gồm chỉnh tags và Teams hàng loạt. Xem [Monitor List](https://docs.datadoghq.com/monitors/manage/) và [Search Monitors](https://docs.datadoghq.com/monitors/manage/search/). Bắt đầu bằng tìm/đọc tài nguyên đúng phạm vi; không dùng chọn tất cả để sửa khi chưa xác định tập tác động.

Một lượt rà danh mục có thể tìm các nhóm vấn đề sau:

| Nhóm vấn đề | Việc cần làm rõ |
|---|---|
| Không rõ owner | Đội nào xác nhận mục tiêu và nhận trách nhiệm duy trì? |
| Tag thiếu hoặc mâu thuẫn | Metadata sai, contract thiếu hay query đang có phạm vi khác dự kiến? |
| Chỉ một cá nhân có quyền cần thiết | Có kế hoạch bàn giao và chủ thể dự phòng không? |
| Grant cũ sau chuyển đội | Người/role nào còn truy cập qua các nguồn khác? |
| Monitor do tự động hóa quản lý nhưng bị sửa ngoài nguồn chuẩn | Thay đổi nào hợp lệ và lần triển khai sau sẽ làm gì? |
| Routing cũ | Template, rule hoặc cấu hình đội nào còn trỏ sai? |
| Monitor không còn phục vụ mục tiêu | Có phụ thuộc hoặc trách nhiệm nào cần xử lý trước khi thay vòng đời? |

Không xóa monitor chỉ vì không nhận ra tên owner. Nó có thể đang bảo vệ một mục tiêu chưa được ghi lại đầy đủ hoặc được tài nguyên khác sử dụng. Trước hết tìm người chịu trách nhiệm và xác định tác động của quyết định.

Khi thành viên rời đội hoặc service đổi chủ, bàn giao theo danh tính đội/role ổn định và rà các grant cá nhân, nguồn credential tự động, routing cùng tài liệu điều tra. Không vô hiệu hóa hàng loạt credential hoặc gỡ grant mà chưa biết danh tính nào đang triển khai cấu hình.

Nếu áp chỉnh sửa hàng loạt, dùng tập monitor đã được xác định bằng ID/phạm vi và giữ khả năng đối chiếu trước/sau. Cùng một tag có thể phục vụ routing hoặc policy khác nhau giữa các đội; thay một giá trị phổ biến có thể ảnh hưởng nhiều hơn dự kiến.

Những chỉ số quản trị như tỷ lệ monitor có owner được xác nhận hoặc số grant chưa giải thích có thể giúp ưu tiên công việc. Chúng không chứng minh monitor phát hiện đúng incident; đánh giá chất lượng cảnh báo cần bằng chứng về hành vi và mục tiêu riêng.

## 19. Mẫu hồ sơ quản lý một monitor

Dùng mẫu sau để kết nối ownership, tags, quyền và routing trong cùng một bản bàn giao:

```text
Monitor ID / organization / site:
Tên và mục tiêu cần bảo vệ:
Service / environment / phạm vi query / group:
Owner chính và đội phối hợp:
Đầu mối dự phòng hoặc quy trình chuyển giao:
Monitor tags và ý nghĩa từng key:
Nguồn cấu hình chuẩn; danh tính triển khai nếu có:
Role permissions cần thiết:
Principal và access level trên tài nguyên:
Membership/policy Team có tham gia quyền không:
Phạm vi mute và người chịu trách nhiệm theo dõi:
Recipient trực tiếp và notification rules liên quan:
Các transition/group đã kiểm tra routing:
Quyền đọc telemetry và context đưa ra notification:
Mốc thay đổi, lý do và bằng chứng trước/sau:
Danh tính/hành động đã kiểm chứng; phần chưa xác minh:
Cách khôi phục và chủ thể còn quyền thực hiện:
Điều kiện cần rà lại khi service, đội hoặc policy thay đổi:
```

Hồ sơ không chứa token hoặc secret. Nó cần đủ để người tiếp quản tìm được cấu hình, hiểu mục tiêu và biết trách nhiệm của mình.

Ownership giúp monitor có người duy trì; tags giúp tổ chức, tìm kiếm và áp dụng các rule phù hợp; quyền chỉnh sửa giới hạn ai có thể đổi hành vi. Quản lý đồng thời ba phần, rồi đối chiếu routing và quyền dữ liệu, giúp tín hiệu metrics, logs và traces tiếp tục phục vụ đúng đội vận hành qua các thay đổi của hệ thống.
