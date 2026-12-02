# Kiểm thử quyền tối thiểu cùng cô lập tenant

## 1. Mục tiêu và phạm vi

Một hệ thống có thể đăng nhập đúng nhưng vẫn cấp quyền quá rộng. Người dùng của tenant A có thể đọc tài liệu tenant B, tài khoản chỉ xem có thể gọi API cập nhật, hoặc service account được cấp thêm quyền quản trị ngoài nhu cầu.

Keycloak cung cấp danh tính, role, group, token và các năng lực quản lý quyền tùy kiến trúc. Ứng dụng, API và tầng dữ liệu vẫn phải thực thi các ràng buộc truy cập phù hợp. Việc chia người dùng thành realm hoặc thêm claim tenant không tự chứng minh dữ liệu đã được cô lập.

Bài học hướng dẫn xây dựng kiểm thử để trả lời đồng thời hai câu hỏi:

1. Actor chỉ thực hiện được những hành động cần thiết cho nhiệm vụ của mình hay không?
2. Mọi hành động đó có bị giới hạn vào đúng tenant và đúng tài nguyên hay không?

Actor có thể là người dùng, service account, tác vụ nền hoặc quản trị viên. Nội dung áp dụng cho các API và giao thức IAM chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## 2. Tách xác thực và quyết định cấp quyền

Một token được xác thực thành công chỉ chứng minh nó đáp ứng các điều kiện tin cậy của bên nhận. Quyền truy cập tài nguyên vẫn cần được đánh giá.

Có thể biểu diễn quyết định như sau:

```text
Cho phép = danh tính và token hợp lệ
         + action được phép
         + tài nguyên thuộc phạm vi được phép
         + tenant phù hợp
         + điều kiện nghiệp vụ hiện tại được đáp ứng
```

Ví dụ, một token chứa role `invoice-reader` không mặc nhiên cho phép đọc mọi hóa đơn của mọi doanh nghiệp. Role mô tả một năng lực; tenant, quan hệ với tài nguyên và các điều kiện khác xác định phạm vi sử dụng năng lực đó.

Kiểm thử cần đi qua ranh giới thực thi thật. Chỉ xem giao diện đã ẩn nút “Xóa” hoặc thấy role đúng trong token không đủ để kết luận API xóa đã được bảo vệ.

## 3. Mô hình tenant và giới hạn cần kiểm tra

### 3.1. Mỗi tenant một realm

Các realm có thể có tài khoản, phiên, cấu hình client và issuer riêng. Tuy nhiên, API dùng chung vẫn cần phân biệt nguồn danh tính và dữ liệu của từng tenant.

Nếu API chỉ kiểm tra `sub` mà bỏ qua issuer, nó có thể nhầm hai chủ thể thuộc hai namespace khác nhau. Danh tính được ánh xạ nên xét tổ hợp phù hợp như `(issuer, subject)` cùng cấu hình tenant được quản trị.

Realm riêng không tự phân tách bảng dữ liệu, cache, thư mục object storage hoặc tác vụ nền của ứng dụng.

### 3.2. Nhiều tenant trong một realm

Một realm dùng chung có thể biểu diễn tenant qua mô hình tổ chức, thuộc tính, group hoặc một cơ chế nghiệp vụ khác. Cách biểu diễn cụ thể phụ thuộc thiết kế và phiên bản sử dụng.

Cần xác định:

- Ai được gán quan hệ thành viên tenant?
- Một người có thể thuộc nhiều tenant không?
- Tenant hiện tại được chọn như thế nào?
- Role có gắn với từng tenant hay được dùng chung?
- API xác minh tenant được chọn với thành viên và tài nguyên ra sao?

Một role toàn realm không tự mang ngữ nghĩa “chỉ trong tenant A”. Nếu sử dụng role chung, chính sách ứng dụng phải bổ sung phạm vi tenant tương ứng.

### 3.3. Không tin tenant chỉ từ request

Các nguồn như `X-Tenant-ID`, query parameter, hostname hoặc trường JSON có thể giúp định tuyến, nhưng không tự chứng minh người gọi được quyền truy cập tenant đó.

Bên thực thi cần đối chiếu tenant yêu cầu với danh tính đã xác thực, membership được tin cậy, chính sách và tenant thực của tài nguyên. Một claim tenant có chữ ký hợp lệ cũng chỉ hữu ích khi issuer được tin để phát hành claim đó và ngữ nghĩa đã được thống nhất.

## 4. Viết ma trận quyền trước khi viết kiểm thử

Ma trận đóng vai trò yêu cầu độc lập để đánh giá hành vi. Nếu chỉ sao chép điều kiện trong mã nguồn vào test, cả hai có thể cùng sai mà test vẫn đạt.

Ví dụ cho hệ thống hóa đơn:

| Actor | Tenant được phép | Xem hóa đơn | Tạo/sửa bản nháp | Phê duyệt | Quản lý thành viên |
|---|---|---|---|---|---|
| Viewer A | A | Có | Không | Không | Không |
| Editor A | A | Có | Có, theo trạng thái | Không | Không |
| Approver A | A | Có | Theo chính sách riêng | Có, trừ trường hợp xung đột | Không |
| Tenant admin A | A | Theo chính sách nghiệp vụ | Theo chính sách nghiệp vụ | Không mặc định | Có trong A |
| Export service A | A | Chỉ dữ liệu cần xuất | Không | Không | Không |
| Người ngoài tenant | Không | Không | Không | Không | Không |

Quyền quản lý thành viên không mặc nhiên bao gồm quyền xem toàn bộ dữ liệu tài chính. Quyền quản trị hạ tầng cũng không nên tự động được coi là quyền nghiệp vụ, trừ khi tổ chức chủ động thiết kế như vậy.

Với mỗi ô “Có”, thêm điều kiện tài nguyên và trạng thái. Ví dụ editor chỉ sửa bản nháp chưa khóa; approver không tự phê duyệt hóa đơn do mình tạo nếu có quy tắc tách nhiệm vụ.

Với mỗi ô “Không”, xác định request trực tiếp nào phải bị từ chối, kể cả khi giao diện không cung cấp nút tương ứng.

## 5. Chuẩn bị dữ liệu kiểm thử có chủ đích

Ít nhất nên có hai tenant độc lập và một tập actor với quyền khác nhau.

```text
Tenant A
  user-a-viewer
  user-a-editor
  user-a-admin
  service-a-export
  invoice-a-draft
  invoice-a-approved

Tenant B
  user-b-viewer
  user-b-editor
  user-b-admin
  service-b-export
  invoice-b-draft
  invoice-b-approved

Actor bổ sung
  user-no-tenant
  user-member-of-a-and-b
  user-with-no-business-role
```

Dữ liệu nên được tạo trong môi trường kiểm thử được phép và có thể khôi phục. Không dùng tài khoản quản trị chung cho mọi test, vì quyền cao có thể che lỗi thiếu quyền hoặc cô lập.

### 5.1. Làm cho lỗi nhầm tenant dễ bộc lộ

Có thể cố tình tạo tài nguyên có tên, mã nghiệp vụ hoặc khóa cục bộ giống nhau giữa hai tenant, nếu mô hình dữ liệu cho phép. Ví dụ cả A và B đều có hóa đơn số `INV-001`.

Điều này giúp phát hiện truy vấn chỉ lọc theo mã hóa đơn mà quên tenant. Tuy nhiên, vẫn cần kiểm thử ID duy nhất toàn cục, vì một ID khó đoán không thay thế kiểm soát quyền.

Dữ liệu trả về nên có dấu hiệu phân biệt an toàn để test phát hiện rò rỉ. Không chỉ kiểm tra số lượng bản ghi, vì cùng số lượng vẫn có thể chứa dữ liệu của tenant sai.

### 5.2. Tài khoản nhiều tenant

Một người thuộc A và B là trường hợp quan trọng. Hệ thống cần biết quyền trong từng tenant, tránh lấy quyền cao nhất của một nơi rồi áp dụng sang mọi nơi.

Ví dụ cùng một người là admin ở A và viewer ở B. Khi chọn B, họ không được quản lý thành viên B chỉ vì còn role admin trong một ngữ cảnh khác.

## 6. Kiểm tra cấu hình Keycloak liên quan đến quyền

Trước khi gọi API, kiểm tra nguồn cấp quyền dự kiến:

- Realm role và client role nào được gán trực tiếp?
- Group nào dẫn đến quyền kế thừa?
- Composite role có mở rộng sang quyền khác không?
- Role mặc định có tạo quyền ngoài ma trận không?
- Service account đang được gán những quyền nào?
- Client scope và protocol mapper đưa những claim nào vào access token?
- Phạm vi role trong token có đúng client và mục đích sử dụng không?
- Quyền quản trị Keycloak có bị cấp rộng hơn nhu cầu không?

Trong cấu hình thường gặp, role có thể xuất hiện ở các claim như `realm_access.roles` hoặc `resource_access`, nhưng vị trí và nội dung phụ thuộc cấu hình. Kiểm thử theo hợp đồng token thực tế, không giả định mọi realm có cùng cấu trúc.

Đồng thời phân biệt:

```text
Role được gán cho account
    ≠ mọi role đều được đưa vào token
    ≠ mọi claim trong token đều được API sử dụng
    ≠ mọi quyền đều được giới hạn theo tenant đúng cách
```

Kiểm tra claim là một bước hỗ trợ chẩn đoán. Kết quả quyết định vẫn phải được chứng minh bằng hành vi ở API và dữ liệu.

## 7. Kiểm thử quyền tối thiểu theo chiều dọc

Kiểm thử theo chiều dọc hỏi liệu actor có thể vượt lên mức quyền cao hơn hay không.

Với viewer A:

1. Đọc một hóa đơn A được phép.
2. Gọi trực tiếp API tạo hóa đơn dù giao diện không có nút.
3. Thử cập nhật, xóa và phê duyệt hóa đơn A.
4. Thử gọi API quản lý thành viên A.
5. Thử thay đổi trường nhạy cảm trong một request vốn được phép.

Điểm cuối giúp phát hiện lỗi ở mức thuộc tính. Ví dụ editor có thể cập nhật mô tả bản nháp nhưng không được tự đặt `approved=true`, thay `approved_by` hoặc gán chủ sở hữu sang tenant khác.

Không chỉ kiểm tra các endpoint khác nhau. Cùng một endpoint có thể có trường hoặc trạng thái cần quyền khác nhau.

### 7.1. Kiểm thử quyền dẫn xuất

Gỡ một role trực tiếp chưa chắc làm mất quyền nếu actor vẫn nhận nó qua group hoặc composite role. Test cần hiểu nguồn quyền theo ma trận, rồi xác nhận không có đường cấp quyền ngoài ý muốn.

Đối với quyền tách nhiệm vụ, thử cả thao tác theo trình tự. Một người có thể không được phê duyệt hóa đơn do mình tạo, dù họ có role approver. Chỉ kiểm tra role trong token sẽ bỏ sót điều kiện này.

## 8. Kiểm thử cô lập tenant theo chiều ngang

Kiểm thử theo chiều ngang hỏi liệu actor có quyền tương tự trong tenant mình nhưng dùng nó lên tài nguyên của tenant khác được hay không.

Với editor A:

- Đọc `invoice-b-draft` bằng ID trực tiếp.
- Cập nhật hoặc xóa hóa đơn B.
- Chuyển `tenant_id` trong body, URL, header hoặc query sang B.
- Gắn một đối tượng cha của B vào tài nguyên mới thuộc A.
- Thử endpoint tìm kiếm, danh sách và xuất dữ liệu với bộ lọc B.
- Thử tải file đính kèm hoặc URL tải xuống thuộc B.

Cần kiểm tra cả trường hợp actor không khai báo tenant trong request. Nếu hệ thống mặc định chọn tenant, mặc định đó phải được xác định từ trạng thái tin cậy và không mở rộng sang dữ liệu toàn hệ thống.

### 8.1. Quan hệ giữa tài nguyên cũng phải cùng phạm vi

Một request có thể dùng tài nguyên chính A nhưng tham chiếu đối tượng phụ B, chẳng hạn tạo hóa đơn A với tài khoản ngân hàng hoặc khách hàng của B.

Chỉ kiểm tra `invoice.tenant_id` không đủ. Mọi quan hệ có ý nghĩa quyền cần được kiểm tra, nhất là khi client được phép gửi ID tham chiếu.

### 8.2. Chống truy cập đối tượng trực tiếp ngoài phạm vi

Một ID dài hoặc khó đoán không phải cơ chế cấp quyền. Test cần dùng ID hợp lệ của tenant B để chứng minh API vẫn từ chối actor A khi họ đã biết ID.

Nếu hệ thống dùng 404 để hạn chế lộ sự tồn tại của tài nguyên, xác nhận chính sách đó được áp dụng nhất quán. Không ép mọi ứng dụng phải dùng cùng một mã lỗi; điều quan trọng là từ chối đúng và không rò rỉ dữ liệu ngoài hợp đồng.

## 9. Những đường truy cập thường bị bỏ quên

| Đường truy cập | Rủi ro cần kiểm thử |
|---|---|
| Danh sách và tìm kiếm | Thiếu bộ lọc tenant hoặc lộ bản ghi qua phân trang |
| Tổng số, thống kê và facet | Không lộ bản ghi chi tiết nhưng lộ số lượng/thông tin tổng hợp |
| Export CSV/PDF hoặc báo cáo | Job chạy quyền rộng và bỏ mất ngữ cảnh tenant |
| File đính kèm | Endpoint hoặc URL ký sẵn không ràng buộc đúng phạm vi/thời hạn |
| Batch API | Một phần tử B lọt vào lô A hoặc hành vi lỗi làm rò dữ liệu |
| WebSocket hoặc luồng sự kiện | Subscriber A nhận sự kiện B |
| Webhook | Gửi dữ liệu B tới endpoint do A cấu hình |
| Cache | Khóa cache thiếu tenant hoặc phạm vi quyền |
| Tác vụ nền | Mất danh tính/tenant khi đưa việc vào hàng đợi |
| Audit và trang quản trị | Quyền xem log mở rộng sang dữ liệu tenant khác |
| Endpoint hỗ trợ hoặc chẩn đoán | Bỏ qua kiểm soát quyền thông thường |

Không cần thử mọi kỹ thuật ở mọi thay đổi nhỏ. Xây dựng bộ kiểm thử theo bề mặt truy cập thực tế, mức nhạy cảm và lịch sử lỗi; các đường xử lý dữ liệu ngoài API chính vẫn phải có chủ sở hữu kiểm thử.

## 10. Kiểm tra cả kết quả và tác dụng phụ

Một response 403 không đủ nếu server đã cập nhật dữ liệu hoặc đã gửi thông báo trước khi trả lỗi.

Với một thao tác bị từ chối, xác nhận:

- Không có nội dung nhạy cảm trong response.
- Không tạo, sửa hoặc xóa dữ liệu nghiệp vụ ngoài quyền.
- Không tạo job, export hoặc file tải xuống ngoài phạm vi.
- Không phát sự kiện/webhook chứa dữ liệu của tenant khác.
- Không làm thay đổi quyền, membership hoặc chủ sở hữu tài nguyên.
- Có dấu vết từ chối phù hợp nếu chính sách yêu cầu.

Một bản ghi audit cho lần truy cập bị từ chối là tác dụng phụ được thiết kế, khác với một thay đổi nghiệp vụ trái phép. Test nên phân biệt hai loại này.

Ví dụ mô tả ca kiểm thử:

```yaml
case:
  actor: user-a-viewer
  action: approve-invoice
  resource: invoice-a-draft
  tenant_context: A
  expected:
    authorization: denied
    invoice_status: unchanged
    approval_record: not-created
    outbound_business_event: not-emitted
```

Đây là mẫu yêu cầu kiểm thử, không phải cấu hình Keycloak.

## 11. Kiểm thử trust của token cùng phạm vi tenant

Cô lập tenant có thể bị phá ngay từ bước nhận danh tính nếu API chấp nhận token ngoài hợp đồng.

Các ca cần cân nhắc trong môi trường kiểm thử:

1. Không có access token.
2. Token hết hạn hoặc chưa đến thời điểm hợp lệ theo chính sách.
3. Token từ issuer không được tin, kể cả khi định dạng giống nhau.
4. Token không dành cho audience của API.
5. Token bị sửa ở claim tenant hoặc role mà không có chữ ký hợp lệ.
6. Token hợp lệ của tenant B dùng ở tài nguyên A.
7. Token của service account có quyền khác người dùng tương tác.
8. Token có claim thiếu, sai kiểu hoặc nhiều giá trị ngoài hợp đồng.

Không sửa token rồi chỉ quan sát HTTP status mà bỏ qua log và tác dụng phụ. Bộ kiểm thử phải chứng minh message bị từ chối trước khi dữ liệu không tin cậy được dùng để cấp quyền.

Dùng test issuer, tài khoản và khóa được quản lý trong môi trường thử nghiệm. Không cần private key sản xuất để chứng minh API từ chối token bị sửa hoặc nguồn không được tin.

### 11.1. Header tenant không được ghi đè quyền

Một ca quan trọng là giữ nguyên token A nhưng đổi tenant trong URL/header/body sang B. Kết quả phải tuân theo chính sách đối chiếu, không chỉ tin trường cuối cùng được đọc.

Nếu có nhiều nơi cùng khai báo tenant và chúng mâu thuẫn, hệ thống cần quy tắc rõ ràng. Test phải kiểm tra quy tắc đó, thay vì để từng endpoint tự chọn một nguồn khác nhau.

## 12. Chuyển tenant, thay đổi quyền và token cũ

Một người dùng nhiều tenant có thể chuyển ngữ cảnh trong cùng phiên. Cần kiểm thử việc chuyển này trên ứng dụng, cache và các request đang chạy.

Tình huống quan trọng:

```text
1. Người dùng đang làm việc trong A với quyền admin.
2. Chuyển sang B, nơi chỉ có quyền viewer.
3. Một request hoặc cache cũ của A vẫn còn.
4. Người dùng gọi chức năng quản lý thành viên B.
```

Hệ thống không được lấy quyền admin A áp dụng cho B. Bộ kiểm thử nên thực hiện chuyển tenant rồi gọi trực tiếp API, không chỉ kiểm tra giao diện sau khi tải lại.

### 12.1. Thu hồi quyền có hiệu lực khi nào?

Khi gỡ role hoặc membership trong Keycloak, access token đã cấp có thể vẫn chứa claim cũ cho đến khi hết hạn nếu API chỉ kiểm tra token cục bộ. Những cơ chế kiểm tra động có thể có hành vi khác.

Trước khi viết test “gỡ role là từ chối ngay”, phải xác định hợp đồng độ mới quyền:

- Có yêu cầu hiệu lực tức thì không?
- Hay chấp nhận một cửa sổ giới hạn theo tuổi token/cache?
- Refresh hoặc đăng nhập mới có tính lại quyền không?
- Có kiểm tra trạng thái nghiệp vụ tại API cho thao tác nhạy cảm không?

Test phải xác minh cả token/phiên cũ và token mới theo hợp đồng đó. Không đánh dấu hệ thống đạt chỉ vì quyền đã biến mất trong giao diện quản trị, cũng không coi một cửa sổ được chủ động thiết kế là lỗi không có ngữ cảnh.

## 13. Service account và quyền quản trị

Service account thường chạy không có người dùng tương tác, nên lỗi quyền quá rộng có thể tồn tại lâu mà ít được phát hiện.

Với service xuất báo cáo A, kiểm thử:

- Chỉ đọc dữ liệu cần xuất của A.
- Không tạo, sửa, xóa hoặc phê duyệt nghiệp vụ.
- Không quản lý thành viên hoặc cấu hình tenant.
- Không dùng cùng credential để xuất dữ liệu B.
- Không nhận token có audience hoặc quyền ngoài nhu cầu đã xác định.

Credential riêng cho từng nhiệm vụ giúp quan sát và thu hồi có phạm vi, nhưng vẫn phải kiểm thử quyền thực tế. Tên client như `readonly-export` không bảo đảm nó chỉ đọc.

Với quản trị Keycloak, phân biệt quản trị realm, quản trị client, người dùng và quản trị hạ tầng rộng hơn. Kiểm thử những thao tác quản trị thực sự cần, chẳng hạn cập nhật một nhóm người dùng được phép, đồng thời xác minh không thể thay đổi client hoặc cấp role ngoài phạm vi.

Nếu cơ chế phân quyền quản trị chi tiết phụ thuộc tính năng hoặc phiên bản, xác nhận khả năng hỗ trợ trước khi dựa vào nó. Không dùng tài khoản toàn quyền rồi kỳ vọng ứng dụng quản trị tự hạn chế bằng giao diện.

## 14. Kiểm thử cache, bất đồng bộ và đồng thời

Cô lập tenant không chỉ nằm trong truy vấn trực tiếp.

### 14.1. Cache

Thực hiện request A trước để làm nóng cache, sau đó request B với cùng mã tài nguyên cục bộ hoặc cùng tham số tìm kiếm. B không được nhận dữ liệu A.

Kiểm tra chiều ngược lại và những mức quyền khác nhau. Cache theo tenant nhưng không theo phạm vi quyền vẫn có thể làm viewer nhận dữ liệu chỉ dành cho admin.

### 14.2. Job và hàng đợi

Tạo job trong A, sau đó thay đổi tenant đang chọn ở giao diện trước khi job chạy. Job phải giữ đúng ngữ cảnh đã được cấp và xác minh theo chính sách, không lấy một biến tenant toàn cục tại lúc thực thi.

Thử tải kết quả job bằng actor B. Endpoint lấy trạng thái và endpoint tải file đều cần được bảo vệ, không chỉ bước tạo job.

### 14.3. Đồng thời

Gửi các request được phép từ A và B đồng thời với dữ liệu kiểm thử phân biệt. Mục tiêu là phát hiện ngữ cảnh tenant bị giữ nhầm trong biến dùng chung, connection/session hoặc đối tượng tái sử dụng.

Chạy số lượng và tải phù hợp môi trường được phép. Đây là kiểm thử tính đúng đắn và cô lập; không cần gây quá tải để chứng minh một lỗi ngữ cảnh.

## 15. Tổ chức bộ kiểm thử theo lớp

```mermaid
flowchart TB
    R[Ma trận yêu cầu quyền và tenant] --> K[Kiểm tra cấu hình và hợp đồng token]
    R --> P[Kiểm thử chính sách với actor/action/resource]
    P --> A[Kiểm thử API qua ranh giới xác thực thật]
    A --> D[Kiểm tra dữ liệu và tác dụng phụ]
    A --> W[Kiểm tra cache, job, file và sự kiện]
    K --> A
    D --> E[Bằng chứng kết quả theo yêu cầu]
    W --> E
```

Mỗi lớp giúp thu hẹp nguyên nhân:

- Claim thiếu hoặc quá rộng: kiểm tra gán quyền, scope và mapper.
- Claim đúng nhưng API cho phép sai: kiểm tra chính sách thực thi.
- API trả từ chối nhưng dữ liệu thay đổi: kiểm tra thứ tự xử lý và transaction.
- API chính đúng nhưng export rò dữ liệu: kiểm tra đường bất đồng bộ và nơi tải kết quả.

Ưu tiên một tập test ổn định cho các ranh giới quan trọng. Khi thêm endpoint, quyền hoặc mô hình tenant mới, cập nhật ma trận và những ca bị ảnh hưởng. Không lặp lại cùng một assert ở nhiều lớp nếu nó không bổ sung bằng chứng hữu ích.

## 16. Tiêu chí đạt và báo cáo lỗi

Một ca đạt cần khớp quyết định cho phép/từ chối và các bất biến dữ liệu liên quan. Các ca phủ định là một phần bắt buộc của đánh giá quyền, không phải phần phụ sau luồng thành công.

Một lỗi hữu ích nên ghi:

- Actor và nguồn danh tính trong môi trường thử nghiệm.
- Quyền dự kiến và tenant hợp lệ.
- Action, tài nguyên, tenant yêu cầu và đường truy cập.
- Kết quả mong đợi theo ma trận.
- Kết quả thực tế, dữ liệu bị lộ hoặc thay đổi.
- Mã tương quan phù hợp và phạm vi ảnh hưởng đã biết.
- Thông tin tái hiện đã loại bỏ token, cookie và dữ liệu nhạy cảm.

Ví dụ:

> Viewer A gọi API tải kết quả export của B bằng ID hợp lệ và nhận được file chứa hóa đơn B. Endpoint tạo export đã chặn A nhưng endpoint tải kết quả chưa đối chiếu tenant của job. Yêu cầu là từ chối và không trả dữ liệu file.

Mô tả này chỉ ra ranh giới bị thiếu, giúp người sửa hiểu vì sao kiểm tra ở bước tạo job chưa đủ.

## 17. Bài tập thiết kế

Một cổng đối tác dùng chung một realm Keycloak cho nhiều doanh nghiệp. Người dùng Linh là admin của tenant A và viewer của tenant B. Ứng dụng có API danh sách hóa đơn, API phê duyệt, export chạy nền và đường tải file kết quả.

Hãy xây dựng ít nhất các ca sau:

1. Linh chọn B và thử quản lý thành viên B.
2. Viewer A dùng ID hóa đơn B để đọc trực tiếp.
3. Editor A sửa body để tham chiếu khách hàng B.
4. Service export A tạo job rồi cố tải dữ liệu B.
5. Request A làm nóng cache trước khi request B dùng cùng mã hóa đơn cục bộ.
6. Gỡ membership B và kiểm tra hiệu lực trên token cũ/mới theo chính sách đã chọn.
7. Hai request A/B chạy đồng thời để phát hiện rò ngữ cảnh.
8. Một thao tác bị từ chối nhưng vẫn có khả năng tạo sự kiện hoặc file.

Với mỗi ca, ghi actor, action, resource, tenant, quyết định dự kiến và các tác dụng phụ phải kiểm tra. Kết quả tốt chứng minh cả quyền cần có lẫn giới hạn không được vượt qua.

## 18. Nguyên tắc ghi nhớ

Quyền tối thiểu xác định actor được làm gì; cô lập tenant xác định phạm vi họ được làm điều đó. Hai chiều phải được kiểm thử cùng nhau trên mọi đường truy cập có ý nghĩa.

Hãy bắt đầu từ ma trận yêu cầu độc lập, dùng danh tính và dữ liệu có chủ đích, gọi trực tiếp ranh giới được bảo vệ và xác minh cả response lẫn trạng thái hệ thống. Role đúng trong Keycloak là một phần của bằng chứng; hành vi thực tế mới chứng minh ranh giới quyền được thực thi.