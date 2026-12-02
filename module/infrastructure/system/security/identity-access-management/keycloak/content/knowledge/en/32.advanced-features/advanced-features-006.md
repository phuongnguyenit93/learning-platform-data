# Workflows theo sự kiện và lịch với phạm vi quyền kiểm soát

Keycloak Workflows giúp tự động hóa các thao tác quản trị vòng đời danh tính: cấp quyền khi một người được tiếp nhận, nhắc nhở tài khoản ít sử dụng, hoặc xử lý tài khoản đã được phê duyệt nghỉ việc. Khi một điều kiện nghiệp vụ được chuyển thành bước `grant-role`, `join-group` hay `disable-user`, workflow cũng trở thành một thành phần thực thi chính sách bảo mật.

Trong chương **Tính năng nâng cao** của module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_KEYCLOAK`, bài này tập trung vào cách chọn sự kiện, lập lịch, xác định đối tượng và giới hạn quyền của automation. Các thiết kế áp dụng cho hệ thống dùng OIDC, SAML, liên kết nhà cung cấp danh tính và nhiều loại ứng dụng khác nhau.

## 1. Kết quả cần đạt và phạm vi phiên bản

Sau bài học, bạn có thể:

- Phân biệt sự kiện kích hoạt, lịch quét tài nguyên và thời gian chờ của một bước.
- Viết workflow có điều kiện rõ ràng, tránh xử lý nhầm người dùng hoặc tenant.
- Xác định ai có thể sửa định nghĩa, ai có thể tác động vào điều kiện và ai nhận tác động.
- Thiết kế xử lý lặp, thay đổi trạng thái trong lúc chờ và khôi phục khi bước thất bại.
- Đánh giá kết quả thu hồi quyền cả ở Keycloak và ở ứng dụng tiêu thụ token.

Bạn cần nắm realm, user, role, group, user attribute và quyền quản trị realm. Phòng thực hành nên có một realm riêng, vài tài khoản thử nghiệm và một hệ thống nhận email thử nếu dùng bước thông báo.

Các ví dụ bên dưới dùng tên sự kiện và hàm có dấu gạch ngang theo tài liệu Keycloak 26.8.1, chẳng hạn `user-authenticated` và `has-user-attribute`. Hãy đối chiếu đúng tài liệu của bản triển khai trước khi nhập YAML. Tại thời điểm tham chiếu 30/11/2026, trang tính năng liệt kê `workflows:v1` trong nhóm được hỗ trợ và bật mặc định; hướng dẫn ở những bản cũ có thể có trạng thái khác. Xem [danh sách tính năng chính thức](https://www.keycloak.org/server/features).

## 2. Workflow nằm ở đâu trong kiến trúc IAM?

Một workflow mô tả quan hệ giữa **tín hiệu**, **đối tượng đủ điều kiện** và **chuỗi tác động**. Ví dụ: khi người dùng được thêm vào nhóm đã phê duyệt của đối tác Acme, cấp role đọc cổng thông tin cho chính người đó.

```mermaid
flowchart LR
    A[Sự kiện trong realm] --> C[Chọn tài nguyên và kiểm tra điều kiện]
    B[Lịch quét định kỳ] --> C
    C -->|Đủ điều kiện| D[Tạo execution]
    D --> E[Bước quản trị]
    E --> F[Chờ nếu có after]
    F --> G[Bước tiếp theo]
    G --> H[Hoàn tất hoặc cần xử lý lỗi]
```

Hãy phân biệt ba lớp quyết định trong một hệ thống:

| Lớp quyết định | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Authentication flow | Người dùng phải chứng minh danh tính như thế nào? | Yêu cầu mật khẩu và MFA khi đăng nhập |
| Workflow quản trị | Sau một tín hiệu, trạng thái danh tính nên thay đổi ra sao? | Cấp role khi onboarding được phê duyệt |
| Kiểm tra quyền tại ứng dụng | Yêu cầu hiện tại có được truy cập tài nguyên này không? | Cho đọc hồ sơ của đúng tenant |

Workflow chạy bất đồng bộ; kết quả đăng nhập hoặc thao tác quản trị nguồn không phải là bằng chứng toàn bộ chuỗi đã hoàn tất. Vì vậy, nếu ứng dụng bắt buộc có một quyền trước khi mở chức năng, ứng dụng phải kiểm tra quyền thực tế. Không lấy việc sự kiện đã phát sinh để suy ra quyền đã được cấp. Cơ chế engine được mô tả trong [Server Administration Guide](https://www.keycloak.org/docs/26.8.1/server_admin/#_workflows).

Một cách thiết kế dễ vận hành là để workflow làm một việc nhỏ: nhận tín hiệu tiếp nhận, cấp một tập quyền đã định trước và kết thúc. Những quy trình gồm phê duyệt nhiều cấp, xử lý tiền, cập nhật nhiều hệ thống và bù trừ giao dịch thường cần bộ điều phối nghiệp vụ bên ngoài. Keycloak vẫn giữ vai trò nguồn danh tính và điểm áp dụng những thay đổi IAM đã được phê duyệt.

## 3. Ba loại thời gian thường bị nhầm lẫn

| Thành phần | Ý nghĩa khi thiết kế | Điều cần tránh |
| --- | --- | --- |
| `on` | Phản ứng khi một sự kiện phù hợp xuất hiện | Cho rằng sự kiện quá khứ sẽ tự được phát lại |
| `schedule.after` | Khoảng cách giữa các lần quét đối tượng phù hợp | Hiểu thành biểu thức cron hoặc giờ cố định trong ngày |
| `steps[].after` | Chờ sau bước trước; với bước đầu là chờ sau khi execution được kích hoạt | Tính mọi độ trễ từ cùng một mốc ban đầu |

Ví dụ, bước nhắc sau `90d`, rồi bước vô hiệu hóa sau `7d` tạo ra mốc dự kiến khoảng ngày thứ 97 nếu không có lần khởi động lại và bước trước hoàn thành đúng lúc. Đây là kết quả cộng hai thời gian chờ liên tiếp, không phải vô hiệu hóa vào ngày thứ 7.

`after` là thời điểm đủ điều kiện chạy. Độ trễ quan sát được còn phụ thuộc chu kỳ kiểm tra bước đến hạn, hàng đợi, tải hệ thống và lỗi trước đó. Tài liệu 26.8.1 nêu tác vụ kiểm tra bước đến hạn mặc định chạy mỗi 12 giờ. Do đó, đặt `after: 1h` chưa đủ để cam kết quyền biến mất trong đúng một giờ. Cần đối chiếu và cấu hình tác vụ nền theo bản đang dùng, rồi đo thực tế.

Với quyền nhạy cảm có hạn sử dụng nghiêm ngặt, hãy thiết kế thêm kiểm tra hết hạn tại nơi ra quyết định truy cập. Workflow dọn role là một phần của quy trình, còn giới hạn thời gian truy cập phải được chứng minh trên toàn đường đi của yêu cầu.

Nếu một định nghĩa có cả `on` và `schedule`, hãy hiểu đó là hai đường có thể kích hoạt workflow. Đừng dùng cách ghép này để biểu diễn yêu cầu “phải có sự kiện A rồi mới đến giờ B” nếu chưa có trạng thái nghiệp vụ và điều kiện tương ứng.

## 4. Đọc một định nghĩa theo thứ tự an toàn

Trước khi nhìn vào YAML, viết ra bốn câu:

1. **Đối tượng:** người dùng nào, trong realm nào, thuộc tenant nào?
2. **Nguồn tin:** ai được tạo tín hiệu hoặc sửa dữ liệu điều kiện?
3. **Tác động:** cấp hoặc thu hồi chính xác quyền gì?
4. **Thoát:** điều gì đánh dấu hoàn tất, hủy bỏ hoặc cần can thiệp?

Sau đó ánh xạ sang các trường cấu hình:

| Trường | Cách dùng trong quá trình thiết kế |
| --- | --- |
| `name` | Tên rõ nghiệp vụ và phạm vi, dễ tìm khi xảy ra sự cố |
| `on` | Sự kiện cần bắt, có thể giới hạn bằng tham số |
| `if` | Điều kiện chọn trạng thái của tài nguyên |
| `schedule` | Chu kỳ quét và giới hạn số tài nguyên mỗi đợt |
| `steps` | Chuỗi bước thực thi theo thứ tự |
| `with` | Tham số cho một bước cụ thể |
| `concurrency` | Cách xử lý tín hiệu mới khi execution cùng workflow của tài nguyên còn chạy |
| `enabled` | Công tắc cho định nghĩa workflow |

Không giả định biểu thức `if` là một bộ kiểm tra liên tục trong suốt nhiều ngày chờ. Khi cần thao tác dựa trên trạng thái hiện tại, hãy chỉ ra cơ chế xác minh lại hoặc hủy execution đang chờ. Ví dụ, một tài khoản được chuyển sang diện miễn áp dụng sau khi timer đã được tạo cần được xử lý cả execution cũ.

## 5. Ví dụ theo sự kiện: tiếp nhận đối tác đã được phê duyệt

Giả sử realm `partners-lab` có:

- Nhóm `/tenants/acme` xác định phạm vi đối tác.
- Nhóm `/approvals/acme-portal` chứa người đã được phê duyệt vào cổng thông tin.
- Realm role `acme-portal-reader`, chỉ cấp quyền đọc nghiệp vụ tối thiểu.
- Một người quản trị hoặc dịch vụ tiếp nhận đáng tin cậy quản lý hai nhóm.

Định nghĩa dưới đây chỉ cấp role khi phát sinh sự kiện thêm thành viên vào nhóm phê duyệt và người dùng thuộc nhóm tenant tương ứng:

```yaml
name: Acme - approved portal onboarding
enabled: false
on: user-group-membership-added(/approvals/acme-portal)
if: is-member-of(/tenants/acme)
steps:
  - uses: grant-role
    with:
      role: acme-portal-reader
```

`enabled: false` giúp lưu bản nháp để rà soát trước khi bật. Đây không phải chế độ chạy thử: một workflow bị tắt sẽ không cho bạn bằng chứng rằng các bước đã chạy thành công.

Thiết kế này đòi hỏi thứ tự nghiệp vụ rõ ràng: đưa người vào phạm vi tenant trước, rồi mới thêm vào nhóm phê duyệt. Nếu thêm nhóm phê duyệt trước khi điều kiện tenant đúng, không được chờ engine tự phát lại sự kiện sau đó. Quy trình tiếp nhận phải phát tín hiệu lại theo cách được kiểm soát hoặc có bước đối soát các hồ sơ bị bỏ sót.

Cần kiểm tra cả quyền quản lý membership. Nếu một helpdesk được thêm bất kỳ ai vào `/approvals/acme-portal`, helpdesk đó có khả năng gián tiếp cấp `acme-portal-reader` qua workflow. Quyền đối với nhóm phê duyệt vì vậy phải được xem xét cùng mức nhạy cảm với quyền cấp role.

Không dùng cùng nhóm vừa làm nhãn do người dùng tự khai báo vừa làm bằng chứng được phê duyệt. Cũng cần tránh một workflow khác tự thêm người vào nhóm phê duyệt từ dữ liệu tự phục vụ, vì chuỗi đó có thể làm mất ý nghĩa của bước duyệt ban đầu.

## 6. Ví dụ theo lịch: xử lý hồ sơ nghỉ việc đã duyệt

Giả sử bộ phận nhân sự gửi kết quả đã duyệt qua một tích hợp tin cậy. Tích hợp ghi thuộc tính `termination-state=approved` lên người dùng. Workflow được yêu cầu vô hiệu hóa tài khoản thuộc Acme, rồi đổi thuộc tính thành `processed` để các đợt quét sau không tiếp tục chọn lại hồ sơ đã hoàn tất.

```yaml
name: Acme - approved offboarding sweep
enabled: false
schedule:
  after: 1h
  batch-size: 50
if: is-member-of(/tenants/acme) and has-user-attribute(termination-state=approved)
steps:
  - uses: disable-user
  - uses: set-user-attribute
    with:
      termination-state: processed
```

Các giá trị một giờ và 50 tài khoản là lựa chọn minh họa. Trong môi trường thật, chọn theo số hồ sơ, mức tải và yêu cầu thời gian xử lý. Không có điều kiện phạm vi phù hợp, một workflow theo lịch có thể tác động diện rộng. Đừng bỏ `if` chỉ để xử lý nhanh hơn.

Đánh dấu hoàn tất ở bước cuối có ý nghĩa: nếu thao tác vô hiệu hóa chưa thành công thì hồ sơ chưa được coi là đã xử lý. Tuy nhiên, marker này không thay thế lịch sử kiểm toán. Nó chỉ giúp biểu diễn trạng thái hiện tại cho quy trình đối soát.

Một số câu hỏi cần được trả lời trước khi dùng mẫu này:

- Ai được chuyển `termination-state` từ `processed` về `approved` hoặc xóa nó?
- Người đã được tuyển lại có được tạo hồ sơ vòng đời mới hay tiếp tục dùng tài khoản cũ?
- Nếu tài khoản rời nhóm `/tenants/acme` trước khi lượt quét chạy, quy trình nào chịu trách nhiệm xử lý?
- Nếu đã tạo execution rồi mới có quyết định hủy nghỉ việc, ai sẽ hủy execution đó?
- Tài khoản có nằm trong nguồn liên kết bên ngoài không, và thao tác vô hiệu hóa có phù hợp với chế độ nguồn đó không?

Workflow này chỉ minh họa thay đổi trạng thái tài khoản Keycloak. Quy trình nghỉ việc hoàn chỉnh còn cần xử lý phiên, token, tài khoản ở ứng dụng và quyền tại những hệ thống độc lập. Không lấy marker `processed` làm bằng chứng tất cả các hệ thống đó đã thu hồi truy cập.

## 7. Ví dụ có thời gian chờ: tài khoản không hoạt động

Để quản lý tài khoản đối tác ít sử dụng, ta có thể bắt sự kiện xác thực, tạo chu kỳ nhắc sau 90 ngày và vô hiệu hóa sau 7 ngày nữa. Khi người dùng xác thực trở lại trong thời gian execution còn chạy, chu kỳ được khởi động lại:

```yaml
name: Acme - inactivity lifecycle
enabled: false
on: user-authenticated
if: is-member-of(/tenants/acme) and not has-user-attribute(lifecycle-exempt=true)
concurrency:
  restart-in-progress: true
steps:
  - uses: notify-user
    after: 90d
    with:
      subject: Tài khoản đối tác sắp hết thời gian không hoạt động
      message: Vui lòng đăng nhập lại hoặc liên hệ quản trị viên để kiểm tra nhu cầu sử dụng.
  - uses: disable-user
    after: 7d
```

Ví dụ thực hành chính thức sử dụng cùng cơ chế khởi động lại để đặt lại đồng hồ không hoạt động mỗi lần người dùng xác thực. Xem [Workflows in Practice: Automating Identity Lifecycle](https://www.keycloak.org/2026/11/workflows-part-1-automating-identity-lifecycle).

Để áp dụng đúng, cần định nghĩa “hoạt động” theo nghiệp vụ. Một người sử dụng ứng dụng hằng ngày chưa chắc thực hiện một lần xác thực Keycloak mới hằng ngày; phiên ứng dụng và việc dùng token có thể kéo dài hoạt động mà không tạo tín hiệu như bạn kỳ vọng. Hãy quan sát các sự kiện thực tế của kiến trúc trước khi chọn mốc 90 ngày.

Mẫu này cũng chưa bao phủ người dùng cũ không bao giờ xác thực sau khi workflow được bật. Những người đó cần một kế hoạch khởi tạo execution hoặc một cơ chế đối soát riêng với nguồn thời gian hoạt động đáng tin cậy. Không tự biến “không có execution” thành “không hoạt động”.

`restart-in-progress` phù hợp với việc đặt lại thời gian không hoạt động, nhưng có thể làm gia hạn quyền tạm thời ngoài ý muốn nếu dùng cho mọi sự kiện cấp lại role. Trước khi chọn concurrency, viết một dòng thời gian gồm tín hiệu lần đầu, tín hiệu lặp, thời gian chờ và thời điểm thu hồi dự kiến. Chỉ dùng `cancel-in-progress` khi ý nghĩa của tín hiệu mới thực sự là hủy quy trình, vì hủy không đồng nghĩa hoàn tác các bước đã thành công.

## 8. Kiểm soát quyền ở bốn ranh giới

### 8.1. Quyền sửa workflow

Ai sửa định nghĩa có thể thay thao tác gửi thông báo thành cấp role hoặc vô hiệu hóa tài khoản. Hãy coi cấu hình workflow là cấu hình bảo mật cần quản lý thay đổi.

Trong mã nguồn endpoint Workflows của Keycloak 26.8.1, quyền quản trị realm được kiểm tra ngay khi truy cập tài nguyên Workflows. Vì vậy, không giả định một delegated administrator được quản lý vài user qua Fine-Grained Admin Permissions cũng được sửa workflow. Cần xác minh quyền được hỗ trợ ở đúng bản và kiểm tra bằng tài khoản có quyền hạn chế. Tham chiếu [mã nguồn endpoint chính thức](https://raw.githubusercontent.com/keycloak/keycloak/26.8.1/services/src/main/java/org/keycloak/workflow/admin/resource/WorkflowsResource.java).

Quy trình triển khai nên tách người đề xuất định nghĩa, người rà soát tác động và danh tính triển khai. Nếu bản dùng yêu cầu quyền quản trị rộng để quản lý workflow, hãy giới hạn danh tính đó vào công cụ triển khai có kiểm soát; không đưa credential của nó vào ứng dụng web của người dùng.

### 8.2. Quyền ghi dữ liệu điều kiện

Một thuộc tính không đáng tin có thể trở thành đường vòng để nhận quyền. Ví dụ về thiết kế nguy hiểm là dùng `has-user-attribute(tier=premium)` để cấp role đặc quyền trong khi người dùng tự sửa được `tier` lúc đăng ký hoặc trong Account Console.

Với các thuộc tính như `termination-state` và `lifecycle-exempt`, hãy cấu hình User Profile cho phép quản trị viên chỉnh sửa, kiểm tra chính sách thuộc tính không được quản lý và rà soát các đường ghi từ registration, cập nhật hồ sơ, identity broker, nguồn liên kết và Admin API. Ẩn trường trên giao diện chưa chứng minh người dùng không thể gửi nó qua request.

### 8.3. Phạm vi tài nguyên và tenant

Một điều kiện nhóm là bộ lọc lựa chọn; nó không tự tạo ra sự cô lập quản trị giữa các tenant. Hãy xét đồng thời:

| Thành phần | Bằng chứng cần có |
| --- | --- |
| Realm | Workflow và danh tính triển khai nhắm đúng realm |
| Tenant | Nguồn ghi membership hoặc thuộc tính tenant được kiểm soát |
| Role | Tên và tác dụng của role được xác định trước, không lấy tùy ý từ input |
| Đối tượng | Tài khoản người dùng, service account và tài khoản quản trị được phân loại rõ |
| Tích hợp bên ngoài | Mapping realm/user/tenant không nhận trực tiếp từ trường tự khai báo |

Nếu yêu cầu cô lập tenant rất mạnh, hãy đánh giá việc dùng realm riêng thay vì dựa toàn bộ vào các điều kiện được sao chép trong nhiều workflow. Trong mô hình dùng chung realm, một người dùng có thể liên quan nhiều tenant; vô hiệu hóa toàn bộ user sẽ ảnh hưởng tất cả các quan hệ đó. Khi mục tiêu chỉ là thu hồi quyền của Acme, hãy thiết kế thu hồi membership hoặc entitlement tương ứng thay vì vô hiệu hóa cả danh tính.

### 8.4. Phạm vi tác động sau khi thu hồi

Role trực tiếp, role kế thừa qua group và role qua composite cần được xem xét cùng nhau. Xóa một mapping trực tiếp chưa chắc làm mất quyền hiệu lực nếu quyền vẫn đến từ đường khác.

Tương tự, việc role đã biến mất khỏi dữ liệu Keycloak không tự chứng minh một access token đã phát hành không còn được API chấp nhận. Kế hoạch thu hồi cần xác định tuổi thọ token, quản trị phiên, cách API xác minh token và độ trễ đồng bộ quyền. Với tài khoản nghỉ việc, kiểm thử cả đăng nhập mới lẫn truy cập bằng token đã tồn tại trước thời điểm thu hồi.

## 9. Thiết kế cho retry và thay đổi giữa chừng

Hãy coi các bước có khả năng được thực hiện lại. Các hành động như ghi trạng thái đích rõ ràng thường dễ đối soát hơn hành động tăng bộ đếm hoặc tạo thêm một bản ghi mới sau mỗi lần gọi.

Ví dụ, nếu một tích hợp tạo ticket bên ngoài, có thể chọn khóa nghiệp vụ gồm `realm + resourceId + lifecycleCaseId + action`. Hệ thống nhận lưu khóa này và trả lại cùng kết quả cho các lần gửi lại. Đừng dùng riêng workflow name làm khóa vì một người có thể trải qua nhiều đợt tiếp nhận hoặc nghỉ việc.

Những tình huống thiết kế quan trọng:

| Tình huống | Cách xử lý cần được xác định |
| --- | --- |
| Email lỗi trước bước vô hiệu hóa | Liệu thông báo có được phép chặn hành động bảo mật? |
| Tác động bên ngoài thành công nhưng không ghi được kết quả | Có khóa chống tạo trùng và cách đối soát không? |
| Nhân sự hủy nghỉ việc trong lúc execution chờ | Ai hủy execution và xử lý phần đã làm? |
| Tài khoản đổi tenant | Execution cũ còn đúng đối tượng nghiệp vụ không? |
| Một workflow cấp role, workflow khác thu hồi | Có nguồn quyết định quyền cuối cùng và quy tắc giải quyết xung đột không? |
| Máy chủ khởi động lại | Dữ liệu chờ, tác động đã hoàn tất và lỗi có thể được đối chiếu không? |

Đặt bước bắt buộc cho bảo mật trước bước thông báo tùy chọn khi nghiệp vụ cho phép. Nếu thứ tự phải ngược lại, cần quy trình xử lý khi hệ thống email ngừng hoạt động. Không dùng giả định toàn bộ chuỗi nhiều hệ thống có một giao dịch nguyên tử để xây dựng quy trình khôi phục.

## 10. Quản lý qua Console và REST API

Trong Admin Console, chọn đúng realm rồi vào **Workflows** để tạo và lưu YAML. Chuẩn bị sẵn role, group, attribute và cấu hình email trước khi bật các ví dụ có liên quan.

REST API có các nhóm thao tác quản lý định nghĩa, kích hoạt hoặc hủy cho một tài nguyên, xem workflow có bước đang được lên lịch và di chuyển tài nguyên giữa các bước. Dùng [Admin REST API của đúng phiên bản](https://www.keycloak.org/docs-api/26.8.1/rest-api/index.html#_workflows) để lấy schema và giới hạn của từng thao tác.

Ví dụ chỉ đọc sau dùng cú pháp của một shell tương thích POSIX và token quản trị lấy qua quy trình đã được tổ chức phê duyệt:

```bash
curl --fail-with-body \
  --header "Authorization: Bearer ${KC_ADMIN_TOKEN}" \
  --header 'Accept: application/json' \
  "${KC_BASE_URL}/admin/realms/partners-lab/workflows?first=0&max=50"
```

Không ghi token vào định nghĩa workflow hoặc bản chụp kiểm toán. Với danh sách nhiều trang, lặp theo phân trang thay vì kết luận chỉ có 50 định nghĩa.

Khi xử lý lỗi, phân biệt một workflow bị tắt, execution bị hủy và tác động đã được bù trừ. Đây là ba trạng thái khác nhau. Tắt định nghĩa có thể giúp dừng xử lý tiếp, nhưng không lấy lại một email đã gửi hoặc một quyền đã cấp trước đó.

Không xóa và tạo lại workflow đang có bước chờ chỉ để đổi tên hoặc thử cấu hình. Trước thay đổi chuỗi bước, cần kiểm kê execution, xác định phương án đợi hoàn tất hoặc di chuyển được phiên bản hỗ trợ, và đối chiếu số tài nguyên trước/sau. Những thao tác migration cần bản thiết kế cụ thể vì chọn sai bước đích có thể bỏ qua bước thu hồi quan trọng.

## 11. Kiểm chứng trong phòng thực hành

Các tình huống dưới đây là tiêu chí để người vận hành kiểm chứng trước khi triển khai, không phải khẳng định các ví dụ đã được chạy trên một server:

| Nhóm kiểm chứng | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Điều kiện đúng | Thêm user Acme vào nhóm phê duyệt | Chỉ role đã định trước được cấp |
| Sai tenant | Thêm user ngoài Acme vào cùng nhóm phê duyệt | Không cấp role Acme |
| Ghi dữ liệu trái phép | Người dùng gửi `lifecycle-exempt=true` từ đường tự phục vụ | Không sửa được thuộc tính bảo vệ |
| Sai quyền quản trị | Tài khoản hạn chế gọi API quản lý workflow | Bị từ chối theo quyền của phiên bản |
| Lịch lặp | Hồ sơ đã có `termination-state=processed` được quét lại | Không tạo đợt offboarding mới từ điều kiện `approved` |
| Concurrency | Đăng nhập lại trước thời điểm nhắc | Chu kỳ không hoạt động được đặt lại như thiết kế |
| Độ trễ | Bước đến hạn trong lúc hệ thống tải cao | Đo được độ trễ và đối chiếu với mục tiêu |
| Thu hồi | Dùng token cũ sau khi tài khoản bị xử lý | Hành vi phù hợp chính sách thu hồi đã công bố |
| Phục hồi | Restart trong lúc có bước chờ | Không bỏ sót hoặc tạo tác động ngoài dự kiến |
| Thay đổi nghiệp vụ | Hủy nghỉ việc sau khi execution đã được tạo | Quy trình hủy và khôi phục có kết quả đối chiếu được |

Trong lab, có thể rút ngắn `90d` và `7d` để quan sát, đồng thời chỉnh chu kỳ runner theo tài liệu phiên bản. Sau thử nghiệm, kiểm tra lại mọi mốc thời gian trước khi chuyển cấu hình sang môi trường dùng thật. Không để giá trị thử nghiệm vài giây thành chính sách vô hiệu hóa hàng loạt.

Đối với vận hành, theo dõi ít nhất số tác động thành công, lỗi lặp lại, bước quá hạn và số tài nguyên còn chờ. Lưu bằng chứng ở nơi có chính sách giữ dữ liệu thích hợp: workflow nào, phiên bản cấu hình nào, realm nào, resource nào, tác động gì và kết quả ra sao. Một danh sách workflow hiện tại không thay thế được lịch sử đã thực thi.

## 12. Cách tự đánh giá một workflow trước khi bật

Một workflow có phạm vi kiểm soát rõ ràng khi người rà soát trả lời được các câu sau từ định nghĩa và quy trình đi kèm:

1. Vì sao đúng đối tượng này được chọn, và đối tượng nào chắc chắn bị loại?
2. Ai có thể thay đổi điều kiện hoặc phát tín hiệu làm phát sinh quyền?
3. Tác động có vượt phạm vi tenant hay vô hiệu hóa cả danh tính dùng chung không?
4. Nếu bước chạy lại, quyền và trạng thái cuối có còn đúng không?
5. Trong lúc chờ, điều gì xảy ra khi người dùng đăng nhập lại hoặc nghiệp vụ thay đổi?
6. Có cách xác nhận kết quả ở ứng dụng và cách phục hồi khi đã tác động một phần không?

Một định nghĩa ngắn vẫn cần câu trả lời đầy đủ cho các điểm này. Chất lượng workflow nằm ở việc quyền phát sinh đúng lý do, tác động đến đúng tài nguyên và có thể giải thích được kết quả khi trạng thái thay đổi hoặc hệ thống gặp lỗi.
