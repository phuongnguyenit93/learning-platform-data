# Chứng chỉ hợp lệ nhưng tài khoản bị khóa hoặc không đủ quyền

Một chứng chỉ số có thể còn hạn, có chuỗi chữ ký hợp lệ, chưa bị thu hồi và chứng minh được quyền sử dụng khóa riêng tương ứng. Tuy vậy, người dùng hoặc dịch vụ sở hữu chứng chỉ vẫn có thể bị từ chối truy cập. Tài khoản có thể đã bị khóa, chủ thể có thể đã rời tổ chức, thiết bị có thể bị vô hiệu hóa hoặc danh tính đã xác thực không có quyền thực hiện hành động được yêu cầu.

Điều này xảy ra vì **xác minh chứng chỉ, xác thực danh tính, kiểm tra trạng thái tài khoản và cấp quyền là các quyết định khác nhau**. Chứng chỉ cung cấp bằng chứng mật mã về khóa công khai và các thuộc tính định danh được CA xác nhận. Nó không tự bảo đảm tài khoản còn hoạt động và cũng không cấp mọi quyền cho chủ thể. Hệ thống cần kiểm tra trạng thái danh tính hiện tại và áp dụng chính sách cấp quyền ở mỗi ranh giới truy cập phù hợp.

Bài học này giải thích cách xử lý trường hợp chứng chỉ hợp lệ nhưng tài khoản bị khóa hoặc không đủ quyền. Phạm vi là bảo mật và xác thực bằng chứng chỉ nói chung, áp dụng cho người dùng, thiết bị, máy chủ, dịch vụ và workload, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Chứng chỉ hợp lệ không đồng nghĩa được phép truy cập

Chứng chỉ số là một thông tin xác thực có thời hạn. Nó liên kết khóa công khai với một chủ thể hoặc các thuộc tính định danh theo chính sách phát hành. Khi bên xác thực nhận chứng chỉ, họ cần kiểm tra chuỗi CA, thời hạn, mục đích, thuật toán, trạng thái thu hồi và bằng chứng bên gửi kiểm soát khóa riêng.

Nếu các kiểm tra đó thành công, hệ thống có cơ sở để tin rằng bên kết nối đang sử dụng một chứng chỉ được chấp nhận và có thể chứng minh quyền kiểm soát khóa tương ứng. Tuy nhiên, quyết định này chưa trả lời:

- Tài khoản của chủ thể có đang hoạt động không?
- Chủ thể có bị khóa hoặc tạm ngưng do sự cố không?
- Chủ thể còn thuộc tổ chức, tenant hoặc nhóm được phép không?
- Chủ thể có quyền truy cập tài nguyên cụ thể không?
- Quyền đó có áp dụng cho hành động và ngữ cảnh hiện tại không?

Ví dụ, chứng chỉ của một nhân viên vẫn còn hạn sau khi nhân viên rời tổ chức. Nếu hệ thống chỉ xác minh chứng chỉ mà không kiểm tra trạng thái tài khoản, nhân viên có thể tiếp tục kết nối bằng thông tin xác thực chưa được thu hồi. Tương tự, một dịch vụ nội bộ có chứng chỉ hợp lệ có thể xác thực thành công nhưng không có quyền đọc dữ liệu của một dịch vụ khác.

### Bốn lớp quyết định

| Lớp | Câu hỏi | Bằng chứng hoặc dữ liệu chính | Kết quả |
|---|---|---|---|
| Xác minh chứng chỉ | Chứng chỉ có được tin cậy theo chính sách PKI không? | Chuỗi CA, trust anchor, thời hạn, KU/EKU, thuật toán, CRL/OCSP | Chấp nhận hoặc từ chối chứng chỉ |
| Xác thực chủ thể | Bên kết nối có chứng minh được quyền sử dụng khóa và danh tính tương ứng không? | CertificateVerify hoặc bằng chứng giao thức, thuộc tính định danh đã xác minh | Xác định principal được xác thực |
| Kiểm tra trạng thái | Principal hiện có được phép hoạt động không? | Trạng thái tài khoản, thiết bị, dịch vụ, tổ chức và phiên | Active, locked, disabled, suspended, terminated hoặc trạng thái tương đương |
| Cấp quyền | Principal được phép làm gì với tài nguyên nào? | Vai trò, quyền, chính sách, tài nguyên, hành động và ngữ cảnh | Allow, deny hoặc yêu cầu điều kiện bổ sung |

Một yêu cầu chỉ được tiếp tục khi tất cả điều kiện bắt buộc đều đạt. Thành công ở lớp trước không tự động làm các lớp sau thành công.

## 2. Phân biệt trạng thái chứng chỉ với trạng thái tài khoản

Trạng thái chứng chỉ do PKI quản lý, thường dựa trên thời hạn và thông tin thu hồi. Trạng thái tài khoản do hệ thống quản lý danh tính hoặc nguồn nghiệp vụ có thẩm quyền quản lý. Hai vòng đời có liên quan nhưng không đồng nhất.

### Trạng thái chứng chỉ

Một chứng chỉ có thể ở các trạng thái như:

- **Chưa có hiệu lực:** thời điểm hiện tại trước `notBefore`.
- **Đang trong thời hạn:** nằm trong khoảng `notBefore` đến `notAfter`.
- **Hết hạn:** thời điểm hiện tại vượt `notAfter`.
- **Bị thu hồi:** CA đã công bố chứng chỉ không còn được chấp nhận trước ngày hết hạn.
- **Bị thay thế:** chứng chỉ mới đã được cấp và chứng chỉ cũ không còn được dùng theo kế hoạch vòng đời.

Trạng thái thực tế cần được xác định theo chứng chỉ, CA phát hành và chính sách kiểm tra trạng thái. Chứng chỉ hết hạn hoặc bị thu hồi phải bị từ chối theo quy tắc áp dụng, kể cả khi tài khoản chủ thể vẫn đang hoạt động.

### Trạng thái tài khoản hoặc chủ thể

Một tài khoản hoặc chủ thể có thể có trạng thái riêng:

| Trạng thái | Ý nghĩa điển hình | Hành vi truy cập thường gặp |
|---|---|---|
| Active / Enabled | Chủ thể đang hoạt động và đủ điều kiện xác thực | Tiếp tục đánh giá quyền cho hành động cụ thể |
| Locked | Tài khoản bị khóa, ví dụ do nhiều lần xác thực thất bại hoặc sự kiện rủi ro | Từ chối đăng nhập hoặc yêu cầu quy trình mở khóa được phê duyệt |
| Disabled | Tài khoản bị quản trị viên hoặc quy trình vô hiệu hóa | Từ chối truy cập theo chính sách |
| Suspended | Tạm ngưng trong khi chờ điều tra hoặc xử lý | Từ chối hoặc giới hạn ở quy trình khôi phục |
| Terminated | Quan hệ của chủ thể đã kết thúc, ví dụ nhân viên rời tổ chức hoặc workload bị xóa | Từ chối và thu hồi thông tin xác thực liên quan |
| Expired | Tư cách hoặc hợp đồng của chủ thể đã hết hạn | Từ chối cho đến khi được gia hạn hợp lệ |
| Restricted | Chủ thể vẫn tồn tại nhưng chỉ được phép trong phạm vi giới hạn | Chỉ cho phép hành động được nêu rõ trong chính sách |
| Pending | Chưa hoàn tất đăng ký hoặc phê duyệt | Không cấp quyền hoạt động đầy đủ |

Tên và ngữ nghĩa trạng thái có thể khác giữa các hệ thống. Tổ chức cần định nghĩa rõ trạng thái nào ngăn xác thực, trạng thái nào ngăn cấp quyền, trạng thái nào cho phép quy trình khôi phục và trạng thái nào phải chấm dứt phiên hiện có.

### Ma trận hai vòng đời

| Chứng chỉ | Tài khoản | Kết quả tổng quát |
|---|---|---|
| Hợp lệ, chưa bị thu hồi | Active | Có thể xác thực; vẫn phải kiểm tra quyền |
| Hợp lệ, chưa bị thu hồi | Locked | Từ chối truy cập theo trạng thái tài khoản |
| Hợp lệ, chưa bị thu hồi | Disabled hoặc Terminated | Từ chối; xử lý phiên và chứng chỉ theo chính sách vòng đời |
| Hợp lệ, chưa bị thu hồi | Restricted | Chỉ cho phép hành động nằm trong phạm vi hạn chế |
| Bị thu hồi | Active | Từ chối chứng chỉ; chủ thể cần thông tin xác thực khác nếu còn đủ điều kiện |
| Hết hạn | Active | Từ chối chứng chỉ; cần cấp mới hoặc gia hạn hợp lệ |
| Hợp lệ, chưa bị thu hồi | Pending | Chưa cấp quyền hoạt động đầy đủ |

Không được suy ra tài khoản còn hoạt động chỉ vì chứng chỉ chưa bị thu hồi. Ngược lại, tài khoản Active không làm chứng chỉ hết hạn, sai chuỗi hoặc bị thu hồi trở nên hợp lệ.

## 3. Xác thực và cấp quyền trả lời hai câu hỏi khác nhau

**Authentication** xác định danh tính của bên đang kết nối dựa trên bằng chứng. Với xác thực chứng chỉ, bằng chứng gồm chứng chỉ đã được xác minh và khả năng sử dụng khóa riêng tương ứng trong giao thức.

**Authorization** quyết định danh tính đã xác thực được phép thực hiện hành động nào trên tài nguyên nào. Quyết định có thể phụ thuộc vai trò, nhóm, quyền trực tiếp, thuộc tính chủ thể, trạng thái tài khoản, thời gian, thiết bị, vị trí mạng hoặc ngữ cảnh nghiệp vụ.

Một chủ thể có thể xác thực thành công nhưng bị từ chối ở bước cấp quyền. Đây là hành vi bình thường khi chủ thể không có quyền cần thiết. Không nên cấp thêm quyền chỉ để khắc phục lỗi truy cập nếu chưa có phê duyệt từ chủ sở hữu tài nguyên hoặc quy trình quản trị.

### Ví dụ đơn giản

Một người dùng có chứng chỉ client hợp lệ và tài khoản đang Active. Họ có quyền xem báo cáo của nhóm mình nhưng không có quyền sửa cấu hình hệ thống. Khi yêu cầu đọc báo cáo, chính sách có thể cho phép. Khi yêu cầu thay đổi cấu hình, chính sách phải từ chối dù cùng chứng chỉ và cùng phiên xác thực.

### Không dùng chứng chỉ làm danh sách quyền đầy đủ

Chứng chỉ có thể chứa các thuộc tính như Subject, SAN, Key Usage, Extended Key Usage hoặc Certificate Policies. Các thuộc tính này giúp mô tả danh tính, mục đích và điều kiện sử dụng chứng chỉ. Chúng không nên tự động được diễn giải thành quyền truy cập ứng dụng rộng mà không có chính sách cấp quyền riêng.

Ví dụ, EKU cho phép mục đích client authentication không có nghĩa người sở hữu chứng chỉ được phép gọi mọi API. Nó chỉ cho biết chứng chỉ phù hợp với một mục đích xác thực ở lớp chứng chỉ; quyền nghiệp vụ phải được đánh giá riêng.

## 4. Quy trình xử lý một yêu cầu truy cập

Một quy trình tổng quát có thể được tổ chức như sau:

```text
Nhận chứng chỉ và yêu cầu kết nối
              |
              v
Xác minh chuỗi, thời hạn, mục đích và thu hồi
              |
              v
Xác minh quyền kiểm soát khóa riêng
              |
              v
So khớp danh tính với mục tiêu và ánh xạ principal
              |
              v
Kiểm tra trạng thái tài khoản/chủ thể
              |
              v
Đánh giá quyền cho hành động và tài nguyên
              |
              v
Cho phép / Từ chối / Yêu cầu điều kiện bổ sung
```

Thứ tự triển khai có thể khác theo giao thức, nhưng các điều kiện bắt buộc phải được thực thi trước khi hành động được bảo vệ xảy ra. Hệ thống cần giữ kết quả từng lớp riêng để có thể chẩn đoán và kiểm toán.

### Bước 1: xác minh chứng chỉ

Kiểm tra đường dẫn đến trust anchor được chấp nhận, chữ ký, thời hạn, ràng buộc CA, thuật toán, Key Usage, Extended Key Usage và trạng thái thu hồi. Nếu chứng chỉ không hợp lệ, từ chối ngay theo chính sách PKI.

### Bước 2: xác minh quyền kiểm soát khóa

Trong TLS, xác minh CertificateVerify hoặc cơ chế tương ứng để chứng minh bên kết nối có thể sử dụng khóa riêng phù hợp. Không coi việc gửi được chứng chỉ công khai là đủ để xác thực.

### Bước 3: xác định principal

Lấy thuộc tính định danh được phép từ Subject hoặc SAN, kiểm tra namespace và ánh xạ đến một hồ sơ nội bộ duy nhất. Không dùng số sê-ri chứng chỉ hoặc tên hiển thị làm mã chủ thể lâu dài nếu chúng không có bảo đảm phù hợp.

### Bước 4: kiểm tra trạng thái hiện tại

Truy vấn nguồn có thẩm quyền hoặc dữ liệu cache còn trong giới hạn cho phép để xác định tài khoản đang Active, Locked, Disabled, Suspended, Terminated hay Restricted. Nếu trạng thái bắt buộc không thể xác minh, áp dụng chính sách lỗi đã định; không mặc định chủ thể vẫn hoạt động.

### Bước 5: đánh giá quyền

Kiểm tra hành động, tài nguyên, vai trò, quyền, tenant và ngữ cảnh. Kết quả cần có lý do cụ thể như `ALLOW`, `ACCOUNT_LOCKED`, `ACCOUNT_DISABLED`, `INSUFFICIENT_PERMISSION` hoặc mã tương đương.

## 5. Xử lý tài khoản bị khóa

Tài khoản bị khóa thường là trạng thái ngăn chủ thể tiếp tục đăng nhập hoặc sử dụng tài nguyên trong một khoảng thời gian. Nguyên nhân có thể gồm nhiều lần xác thực thất bại, hành vi bất thường, nghi ngờ chiếm đoạt tài khoản, quyết định của quản trị viên hoặc yêu cầu điều tra.

Một chứng chỉ có thể vẫn hợp lệ về mặt mật mã trong suốt thời gian tài khoản bị khóa. Điều này không tạo ra mâu thuẫn: chứng chỉ phản ánh trạng thái phát hành và khóa; hệ thống danh tính phản ánh quyền hoạt động hiện tại.

### Hành vi cần áp dụng

- Từ chối yêu cầu truy cập mới theo chính sách tài khoản.
- Không tạo phiên có quyền chỉ dựa trên chứng chỉ hợp lệ.
- Xem xét chấm dứt phiên và token hiện có nếu trạng thái khóa yêu cầu.
- Ghi nhận lý do từ chối mà không tiết lộ thông tin nhạy cảm cho bên không có quyền.
- Cho phép mở khóa chỉ qua quy trình xác minh và phê duyệt phù hợp.
- Nếu khóa tài khoản xuất phát từ nghi ngờ lộ khóa riêng, đánh giá việc thu hồi chứng chỉ và luân chuyển khóa.

### Khóa tài khoản không tự động tương đương thu hồi chứng chỉ

Nếu tài khoản bị khóa tạm thời do nhập sai thông tin hoặc phát hiện hành vi bất thường, tổ chức có thể giữ chứng chỉ trong trạng thái chưa bị thu hồi và chỉ chặn việc sử dụng qua lớp trạng thái tài khoản. Khi nguyên nhân liên quan đến khóa riêng bị lộ hoặc chứng chỉ được cấp sai, CA có thể cần thu hồi chứng chỉ.

Quyết định thu hồi phải dựa trên nguyên nhân và chính sách. Không nên tự động thu hồi mọi chứng chỉ của một tài khoản chỉ vì một sự kiện khóa tạm thời nếu điều đó không phù hợp; nhưng cũng không được bỏ qua thu hồi khi có bằng chứng khóa bị xâm phạm.

## 6. Xử lý tài khoản bị vô hiệu hóa hoặc chấm dứt

Tài khoản Disabled hoặc Terminated thường biểu thị chủ thể không còn đủ điều kiện sử dụng dịch vụ. Ví dụ, nhân viên đã rời tổ chức, thiết bị bị thanh lý hoặc workload đã bị xóa. Chứng chỉ chưa hết hạn có thể vẫn được trình ra, nhưng hệ thống phải kiểm tra trạng thái hiện tại.

Quy trình chấm dứt nên xem xét nhiều thành phần:

1. Vô hiệu hóa tài khoản hoặc principal trong nguồn có thẩm quyền.
2. Chấm dứt các phiên đang hoạt động và thu hồi token liên quan.
3. Thu hồi các chứng chỉ cần thu hồi theo nguyên nhân và chính sách.
4. Xóa hoặc vô hiệu hóa quyền, vai trò, khóa truy cập và quan hệ ủy quyền.
5. Cập nhật registry thiết bị hoặc workload nếu chủ thể là máy móc.
6. Thông báo trạng thái đến các dịch vụ phụ thuộc.
7. Lưu bằng chứng kiểm toán và xác nhận các bên xác thực đã áp dụng thay đổi.

Không nên dựa hoàn toàn vào thời điểm hết hạn chứng chỉ để chấm dứt quyền. Nếu tài khoản đã kết thúc, việc chờ chứng chỉ hết hạn có thể để lại một khoảng thời gian truy cập không mong muốn.

## 7. Khi tài khoản hoạt động nhưng không đủ quyền

Một principal có thể đang Active và xác thực thành công nhưng không được phép thực hiện một hành động cụ thể. Đây là trường hợp từ chối do thiếu quyền, khác với lỗi chứng chỉ hoặc trạng thái tài khoản.

Ví dụ:

- Người dùng được phép đọc dữ liệu nhưng không được phép xóa dữ liệu.
- Workload được phép gọi dịch vụ A nhưng không được phép gọi dịch vụ B.
- Thiết bị được phép truy cập mạng quản lý nhưng không được phép truy cập kho bí mật.
- Nhân viên thuộc một nhóm nghiệp vụ nhưng không có vai trò phê duyệt giao dịch.
- Tài khoản có quyền trong môi trường thử nghiệm nhưng không có quyền trong môi trường sản xuất.

### Quyết định phải gắn với hành động và tài nguyên

Không nên lưu một cờ chung kiểu `certificate_authenticated=true` rồi cho phép mọi thao tác. Quyết định cấp quyền cần xem xét ít nhất:

- Principal nào đang yêu cầu?
- Hành động nào được yêu cầu?
- Tài nguyên hoặc đối tượng nào bị tác động?
- Chủ thể thuộc tenant, namespace hoặc môi trường nào?
- Trạng thái tài khoản và quyền có còn hiệu lực không?
- Có điều kiện bổ sung như phê duyệt, thời gian hoặc thiết bị tin cậy không?

Kết quả cho một hành động không tự động áp dụng cho hành động khác. Một phiên có thể được phép đọc nhưng bị từ chối ghi; một workload có thể truy cập một dịch vụ nhưng không truy cập dịch vụ khác.

## 8. Mô hình cấp quyền thường gặp

### Role-Based Access Control (RBAC)

RBAC gán quyền cho vai trò; principal được gán một hoặc nhiều vai trò theo quy trình quản trị. Ví dụ, vai trò `report-reader` có quyền đọc báo cáo, còn `system-admin` có quyền quản trị cấu hình.

Chứng chỉ giúp xác thực principal. Sau khi ánh xạ đến tài khoản, hệ thống lấy vai trò từ nguồn quản lý có thẩm quyền. Không nên suy ra vai trò chỉ từ tên CA hoặc một chuỗi Subject chưa được kiểm tra.

### Attribute-Based Access Control (ABAC)

ABAC đánh giá thuộc tính của chủ thể, tài nguyên, hành động và môi trường. Ví dụ, một workload chỉ được đọc dữ liệu khi nó thuộc tenant A, đang Active, gọi từ môi trường được phép và yêu cầu đúng loại tài nguyên.

ABAC phù hợp khi quyết định cần nhiều điều kiện động. Các thuộc tính phải có nguồn tin cậy và thời điểm cập nhật rõ ràng; không dùng thuộc tính do client tự khai mà chưa xác minh.

### Access Control List (ACL)

ACL gắn danh sách chủ thể hoặc nhóm được phép với một tài nguyên cụ thể. Ví dụ, một tài liệu chỉ cho phép các principal thuộc nhóm dự án truy cập. Sau khi xác thực chứng chỉ và ánh xạ danh tính, hệ thống so sánh principal với ACL.

### Kết hợp mô hình

Nhiều hệ thống kết hợp RBAC, ABAC và ACL. Vai trò có thể cung cấp quyền nền; thuộc tính ngữ cảnh giới hạn quyền; ACL có thể áp dụng cho tài nguyên cụ thể. Điều quan trọng là thứ tự ưu tiên, cách xử lý xung đột và nguồn dữ liệu phải được tài liệu hóa.

## 9. Quyền tối thiểu và tách biệt nhiệm vụ

Quyền tối thiểu (least privilege) yêu cầu mỗi principal chỉ có quyền cần thiết để thực hiện nhiệm vụ được giao. Chứng chỉ hợp lệ không nên trở thành lý do cấp quyền rộng. Quyền cần được gán theo vai trò, phạm vi và thời hạn.

Các biện pháp thường dùng:

- Tách quyền đọc, ghi, xóa và quản trị.
- Giới hạn quyền theo tenant, namespace, dự án và môi trường.
- Dùng vai trò riêng cho vận hành, phê duyệt và kiểm toán.
- Hạn chế quyền đặc biệt theo thời gian và yêu cầu phê duyệt.
- Rà soát quyền định kỳ và loại bỏ quyền không còn cần thiết.
- Không dùng chung một principal hoặc chứng chỉ cho nhiều dịch vụ không cùng mức tin cậy.
- Ghi lại nguồn gốc của mỗi quyền và người phê duyệt.

Tách biệt nhiệm vụ giúp ngăn một chủ thể tự khởi tạo và tự phê duyệt hành động nhạy cảm. Chứng chỉ xác thực danh tính của người hoặc dịch vụ; chính sách cấp quyền vẫn có thể yêu cầu một principal khác phê duyệt hành động.

## 10. Không cấp quyền chỉ từ thuộc tính chứng chỉ

Các trường chứng chỉ có thể hữu ích cho quyết định chính sách, nhưng cần hiểu đúng giới hạn:

- **Issuer:** cho biết CA phát hành; không xác định quyền nghiệp vụ của chủ thể.
- **Subject hoặc SAN:** mang thuộc tính định danh; không tự chứng minh tài khoản còn hoạt động.
- **Key Usage / Extended Key Usage:** giới hạn mục đích mật mã hoặc xác thực của chứng chỉ; không liệt kê mọi quyền ứng dụng.
- **Certificate Policies:** có thể mô tả chính sách cấp chứng chỉ; không tự thay thế chính sách cấp quyền của từng tài nguyên.
- **Serial Number:** nhận diện chứng chỉ trong phạm vi CA; không phải vai trò hoặc mã tài khoản.

Nếu tổ chức đưa thuộc tính chứng chỉ vào chính sách cấp quyền, cần xác minh nguồn phát hành, profile, namespace và ngữ nghĩa của thuộc tính. Không nên cấp vai trò quản trị chỉ vì Subject chứa chuỗi `Admin` hoặc chứng chỉ đến từ một CA nội bộ.

Một mẫu thiết kế an toàn là ánh xạ chứng chỉ đã xác minh đến principal ổn định, sau đó lấy vai trò và thuộc tính quyền từ nguồn quản trị có thẩm quyền. Cách này giúp thay chứng chỉ hoặc luân chuyển khóa mà không làm thay đổi quyền ngoài ý muốn.

## 11. Trạng thái tài khoản thay đổi trong khi phiên đang hoạt động

Kiểm tra tài khoản một lần lúc bắt đầu phiên có thể chưa đủ. Một tài khoản có thể bị khóa hoặc chấm dứt trong khi kết nối TLS vẫn mở. Nếu dịch vụ chỉ kiểm tra trạng thái ban đầu và không có cơ chế thu hồi phiên, chủ thể có thể tiếp tục thực hiện hành động sau khi mất quyền.

### Các cách giảm độ trễ

- Giới hạn thời hạn phiên và yêu cầu xác thực lại khi cần.
- Kiểm tra trạng thái tại các hành động nhạy cảm thay vì chỉ khi thiết lập kết nối.
- Phát sự kiện khóa tài khoản hoặc thay đổi quyền đến các dịch vụ phụ thuộc.
- Hỗ trợ chấm dứt phiên và thu hồi token đang hoạt động.
- Giới hạn thời gian cache trạng thái và quyền.
- Kiểm tra phiên bản hoặc thời điểm cập nhật của dữ liệu quyền.
- Ghi nhận thời điểm hệ thống nhận và áp dụng thay đổi.

### Cache quyền và trạng thái

Cache giúp giảm tải cho nguồn danh tính, nhưng có thể khiến thay đổi quyền hoặc khóa tài khoản không được áp dụng ngay. Chính sách cần xác định TTL theo mức rủi ro, cơ chế vô hiệu hóa cache khi có sự kiện khẩn cấp và hành vi khi nguồn dữ liệu không khả dụng.

Không nên làm mới TTL chỉ vì một kết quả cũ được đọc lại. Nếu tài khoản bị khóa nhưng dịch vụ tiếp tục dùng cache `Active` quá lâu, chứng chỉ hợp lệ có thể tiếp tục được chấp nhận ngoài ý muốn.

## 12. Khi không thể kiểm tra trạng thái tài khoản

Nguồn danh tính có thể tạm thời không khả dụng do lỗi mạng, bảo trì hoặc sự cố. Hệ thống cần xác định trước cách xử lý thay vì tùy tiện cho phép truy cập.

| Chính sách | Hành vi | Đánh đổi |
|---|---|---|
| Fail closed | Từ chối nếu không thể xác minh trạng thái bắt buộc | Giảm nguy cơ cho phép tài khoản đã bị khóa, nhưng có thể ảnh hưởng tính sẵn sàng |
| Fail open | Tiếp tục dựa trên các kiểm tra còn lại | Duy trì dịch vụ nhưng có thể chấp nhận chủ thể đã bị vô hiệu hóa |
| Cache có thời hạn | Dùng trạng thái đã xác minh gần nhất trong giới hạn | Cân bằng độ sẵn sàng và độ mới; có cửa sổ rủi ro |
| Ngoại lệ có kiểm soát | Cho phép phạm vi hẹp, thời gian ngắn và có phê duyệt | Duy trì hoạt động thiết yếu nhưng cần giám sát và kiểm toán |

Không có lựa chọn duy nhất cho mọi dịch vụ. Tài nguyên nhạy cảm hoặc thao tác quản trị thường cần chính sách chặt hơn. Nếu sử dụng cache, phải giới hạn tuổi, xác định nguồn có thẩm quyền và có cách nhận sự kiện khóa khẩn cấp.

Không nên chuyển lỗi truy cập nguồn danh tính thành trạng thái `Active`. “Không biết trạng thái” là một kết quả riêng, không phải bằng chứng tài khoản được phép hoạt động.

## 13. Mở khóa và khôi phục quyền

Mở khóa tài khoản không nên chỉ là thao tác đổi trạng thái mà không xác minh nguyên nhân. Nếu tài khoản bị khóa do nghi ngờ chiếm đoạt, cần xác minh lại chủ thể, rà soát phiên, token và các sự kiện bảo mật trước khi cho phép hoạt động trở lại.

Quy trình khôi phục có thể bao gồm:

1. Xác định lý do khóa và nguồn đã tạo trạng thái.
2. Xác minh chủ thể hoặc người yêu cầu mở khóa qua kênh được phê duyệt.
3. Kiểm tra xem khóa riêng hoặc chứng chỉ có dấu hiệu bị lộ hay không.
4. Thu hồi phiên, token hoặc thông tin xác thực bị ảnh hưởng.
5. Cấp chứng chỉ mới hoặc luân chuyển khóa nếu cần.
6. Khôi phục vai trò và quyền theo chính sách hiện hành, không tự động phục hồi mọi quyền cũ.
7. Ghi nhận người phê duyệt, thời điểm và bằng chứng.
8. Theo dõi các yêu cầu truy cập sau khi mở khóa.

Nếu tài khoản bị khóa do vi phạm chính sách hoặc chấm dứt quan hệ, quy trình mở khóa có thể không được phép. Chứng chỉ vẫn còn hạn không tạo quyền yêu cầu khôi phục.

## 14. Ví dụ tổng hợp: chứng chỉ nhân viên còn hạn sau khi tài khoản bị khóa

Một nhân viên có chứng chỉ client do CA nội bộ phát hành. Chứng chỉ còn hạn, chuỗi CA hợp lệ, EKU phù hợp với client authentication và trạng thái thu hồi là chưa bị thu hồi. Nhân viên dùng khóa riêng tương ứng để tạo bằng chứng trong handshake TLS.

Sau một sự kiện bảo mật, hệ thống quản lý danh tính khóa tài khoản để điều tra. Chứng chỉ chưa bị thu hồi vì tổ chức cần xác minh liệu khóa riêng có bị lộ hay không. Khi nhân viên thử kết nối lại, máy chủ xác minh chuỗi và CertificateVerify thành công, ánh xạ chứng chỉ đến đúng principal, sau đó truy vấn trạng thái tài khoản.

Nguồn danh tính trả về `Locked`. Máy chủ từ chối tạo phiên có quyền và ghi nhận lý do `ACCOUNT_LOCKED`. Nếu phiên cũ còn hoạt động, hệ thống phát sự kiện chấm dứt phiên theo chính sách. Nhóm xử lý sự cố đánh giá nguyên nhân khóa; nếu có dấu hiệu lộ khóa riêng, CA thu hồi chứng chỉ và nhân viên chỉ được cấp thông tin xác thực mới sau quy trình xác minh phù hợp.

Trong ví dụ này, chữ ký và chứng chỉ không sai. Việc từ chối đến từ trạng thái tài khoản. Phân biệt đúng nguyên nhân giúp tránh nới lỏng kiểm tra chứng chỉ hoặc cấp quyền ngoài ý muốn.

## 15. Ví dụ tổng hợp: principal hoạt động nhưng thiếu quyền

Một workload có chứng chỉ hợp lệ, danh tính được ánh xạ đến `billing-worker` và trạng thái tài khoản là Active. Workload có quyền gọi API đọc hóa đơn nhưng không có quyền thay đổi thông tin thanh toán.

Khi workload gửi yêu cầu đọc, chính sách RBAC cho phép vì vai trò của nó có quyền `invoice:read`. Khi workload gửi yêu cầu cập nhật tài khoản thanh toán, chính sách kiểm tra hành động `billing-profile:update` và từ chối với lý do `INSUFFICIENT_PERMISSION`.

Máy chủ không cần thu hồi chứng chỉ hoặc khóa tài khoản chỉ vì một yêu cầu thiếu quyền. Chứng chỉ vẫn hợp lệ và principal vẫn hoạt động; chỉ hành động cụ thể bị từ chối. Nếu workload cần quyền mới, chủ sở hữu tài nguyên phải phê duyệt việc thay đổi vai trò hoặc chính sách theo quy trình quản trị.

## 16. Mã lý do từ chối và khả năng kiểm toán

Hệ thống nên phân biệt nguyên nhân từ chối để vận hành có thể xử lý đúng. Các mã nội bộ có thể được chuẩn hóa như sau:

| Mã lý do minh họa | Lớp thất bại | Hành động tiếp theo |
|---|---|---|
| `CERTIFICATE_INVALID` | Xác minh chứng chỉ | Kiểm tra chuỗi, thời hạn, mục đích hoặc chữ ký |
| `CERTIFICATE_REVOKED` | Trạng thái chứng chỉ | Từ chối chứng chỉ và xử lý cấp lại nếu phù hợp |
| `PROOF_OF_POSSESSION_FAILED` | Bằng chứng khóa riêng | Từ chối handshake và điều tra khóa hoặc transcript |
| `IDENTITY_MISMATCH` | Ánh xạ danh tính | Kiểm tra SAN, namespace và hồ sơ chủ thể |
| `ACCOUNT_LOCKED` | Trạng thái tài khoản | Theo quy trình mở khóa hoặc điều tra |
| `ACCOUNT_DISABLED` | Trạng thái tài khoản | Từ chối truy cập; kiểm tra vòng đời chủ thể |
| `ACCOUNT_TERMINATED` | Trạng thái chủ thể | Chấm dứt phiên và xử lý thông tin xác thực liên quan |
| `ACCOUNT_STATUS_UNKNOWN` | Nguồn trạng thái không khả dụng | Áp dụng chính sách fail closed/cache/ngoại lệ |
| `INSUFFICIENT_PERMISSION` | Cấp quyền | Từ chối hành động; yêu cầu phê duyệt quyền nếu cần |
| `RESOURCE_SCOPE_MISMATCH` | Cấp quyền/phạm vi | Kiểm tra tenant, namespace và tài nguyên |

Các mã này là ví dụ thiết kế, không phải mã lỗi bắt buộc của TLS hoặc X.509. Tổ chức nên có bộ mã nhất quán giữa dịch vụ và log.

### Nội dung log nên có

- Mã yêu cầu hoặc phiên.
- Principal nội bộ sau khi ánh xạ.
- Tham chiếu chứng chỉ như Issuer, Serial hoặc fingerprint; không ghi khóa riêng.
- Kết quả xác minh chuỗi và bằng chứng khóa.
- Trạng thái tài khoản cùng nguồn và thời điểm dữ liệu.
- Hành động, tài nguyên và chính sách cấp quyền được đánh giá.
- Kết quả allow/deny và mã lý do.
- Thời điểm quyết định và phiên bản chính sách.

Thông báo cho người dùng cuối có thể tổng quát hóa để tránh tiết lộ liệu một tài khoản cụ thể có tồn tại hoặc đang bị khóa. Log nội bộ cần đủ chi tiết cho người có thẩm quyền điều tra, đồng thời được bảo vệ khỏi sửa đổi và truy cập trái phép.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách kiểm soát |
|---|---|---|
| Coi chứng chỉ hợp lệ là đủ để truy cập | Tài khoản đã khóa vẫn có thể sử dụng chứng chỉ còn hạn | Kiểm tra trạng thái principal riêng |
| Coi trạng thái chưa bị thu hồi là tài khoản Active | Bỏ sót khóa tài khoản hoặc chấm dứt chủ thể | Dùng nguồn danh tính có thẩm quyền |
| Gộp Authentication và Authorization | Principal hợp lệ nhận quyền rộng ngoài dự kiến | Đánh giá quyền theo hành động và tài nguyên |
| Cấp quyền chỉ dựa trên Issuer hoặc Subject | CA hoặc tên hiển thị bị dùng như vai trò | Ánh xạ principal rồi lấy quyền từ chính sách |
| Không chấm dứt phiên khi tài khoản bị khóa | Phiên cũ tiếp tục hoạt động sau khi mất quyền | Có cơ chế thu hồi phiên và token |
| Cache trạng thái không giới hạn | Trạng thái Active cũ tiếp tục được dùng | TTL theo rủi ro và vô hiệu hóa cache khẩn cấp |
| Coi lỗi truy vấn trạng thái là Active | Chủ thể không xác định được vẫn được phép | Trạng thái Unknown riêng và chính sách lỗi rõ ràng |
| Tự động khôi phục mọi quyền khi mở khóa | Quyền cũ hoặc quyền đặc biệt được phục hồi ngoài ý muốn | Rà soát và phê duyệt quyền hiện tại |
| Thu hồi mọi chứng chỉ khi một tài khoản bị khóa tạm thời | Gián đoạn không cần thiết và mất phân biệt nguyên nhân | Quyết định theo nguyên nhân, mức độ và chính sách |
| Không thu hồi chứng chỉ khi khóa riêng bị lộ | Khóa bị xâm phạm vẫn có thể được sử dụng | Thu hồi, luân chuyển khóa và chấm dứt phiên |

## 18. Ma trận kiểm thử trạng thái và quyền

Kiểm thử cần xác nhận từng lớp hoạt động độc lập và quyết định cuối cùng đúng trong các tổ hợp khác nhau.

| Chứng chỉ | Bằng chứng khóa | Trạng thái tài khoản | Quyền hành động | Kết quả mong đợi |
|---|---|---|---|---|
| Hợp lệ | Thành công | Active | Đủ quyền | Cho phép theo chính sách |
| Hợp lệ | Thành công | Locked | Đủ quyền | Từ chối vì tài khoản bị khóa |
| Hợp lệ | Thành công | Disabled | Đủ quyền | Từ chối vì tài khoản bị vô hiệu hóa |
| Hợp lệ | Thành công | Terminated | Đủ quyền | Từ chối và xử lý vòng đời chủ thể |
| Hợp lệ | Thành công | Active | Thiếu quyền | Từ chối hành động cụ thể |
| Hợp lệ | Thành công | Restricted | Hành động trong phạm vi hạn chế | Cho phép nếu mọi điều kiện hạn chế đạt |
| Hợp lệ | Thành công | Restricted | Hành động ngoài phạm vi | Từ chối |
| Bị thu hồi | Thành công | Active | Đủ quyền | Từ chối vì chứng chỉ bị thu hồi |
| Hết hạn | Thành công hoặc không thể tạo bằng chứng phù hợp | Active | Đủ quyền | Từ chối vì chứng chỉ không còn hiệu lực |
| Hợp lệ | Thất bại | Active | Đủ quyền | Từ chối vì không chứng minh được quyền kiểm soát khóa |
| Hợp lệ | Thành công | Không xác định được | Đủ quyền | Áp dụng chính sách trạng thái Unknown; không mặc định Active |
| Hợp lệ | Thành công | Active | Không có quyền trên tài nguyên khác tenant | Từ chối vì sai phạm vi |

### Kiểm thử thay đổi trong phiên

- Thiết lập phiên khi tài khoản Active, sau đó khóa tài khoản và xác minh phiên bị xử lý trong thời hạn chính sách.
- Thu hồi quyền của một vai trò trong khi phiên vẫn mở và kiểm tra hành động tiếp theo.
- Làm mất kết nối đến nguồn danh tính để xác minh chính sách cache và fail closed/fail open.
- Cập nhật trạng thái tài khoản nhưng giữ chứng chỉ chưa bị thu hồi, xác nhận hệ thống vẫn từ chối.
- Giữ tài khoản Active nhưng thu hồi chứng chỉ, xác nhận hệ thống từ chối ở lớp PKI.
- Xác minh log phân biệt `ACCOUNT_LOCKED` với `INSUFFICIENT_PERMISSION`.

## 19. Quy trình chẩn đoán khi truy cập bị từ chối

Khi người dùng hoặc dịch vụ báo rằng chứng chỉ hợp lệ nhưng không truy cập được, không nên bắt đầu bằng cách cấp thêm quyền hoặc phát hành chứng chỉ mới. Cần xác định chính xác lớp gây từ chối:

1. Xác nhận chứng chỉ đang được trình là bản nào, do CA nào phát hành và còn hiệu lực không.
2. Kiểm tra chuỗi, mục đích và trạng thái thu hồi.
3. Xác minh bằng chứng kiểm soát khóa trong phiên.
4. Kiểm tra danh tính trong chứng chỉ được ánh xạ đến principal nào.
5. Đọc trạng thái tài khoản từ nguồn có thẩm quyền và kiểm tra thời điểm dữ liệu.
6. Xác định hành động và tài nguyên bị từ chối.
7. Kiểm tra vai trò, quyền, tenant, namespace và điều kiện chính sách.
8. Xem xét phiên hoặc token cũ có còn tồn tại sau thay đổi trạng thái không.
9. Kiểm tra cache, độ trễ đồng bộ và phiên bản chính sách.
10. Ghi nhận kết luận cùng bằng chứng, sau đó chuyển yêu cầu thay đổi quyền hoặc mở khóa đến đúng người phê duyệt.

Không nên tắt xác minh chứng chỉ để giải quyết lỗi tài khoản. Cũng không nên mở khóa hoặc cấp quyền chỉ dựa trên việc người dùng chứng minh chứng chỉ vẫn còn hạn. Mỗi thay đổi cần đúng quy trình và đúng thẩm quyền.

## 20. Bảng kiểm thiết kế và vận hành

Trước khi triển khai xác thực bằng chứng chỉ gắn với tài khoản và quyền truy cập, hãy xác nhận:

1. Chuỗi chứng chỉ, thời hạn, mục đích, thuật toán và trạng thái thu hồi được kiểm tra.
2. Bằng chứng quyền sử dụng khóa riêng được xác minh trong phiên hiện tại.
3. Thuộc tính định danh được ánh xạ đến principal nội bộ duy nhất.
4. Trạng thái tài khoản được lấy từ nguồn có thẩm quyền.
5. Locked, Disabled, Suspended, Terminated, Restricted và Unknown có cách xử lý rõ.
6. Chứng chỉ hợp lệ không tự động bỏ qua trạng thái tài khoản.
7. Quyền được đánh giá theo hành động, tài nguyên, tenant và ngữ cảnh.
8. Issuer, Subject, SAN, EKU và Serial không bị dùng thay cho vai trò hoặc quyền nếu chưa có chính sách rõ.
9. Phiên và token có thể bị thu hồi khi trạng thái hoặc quyền thay đổi.
10. Cache có TTL và cơ chế vô hiệu hóa khi có sự kiện khẩn cấp.
11. Có chính sách rõ khi nguồn danh tính không khả dụng.
12. Mở khóa và khôi phục quyền cần xác minh, phê duyệt và kiểm toán.
13. Log phân biệt lỗi chứng chỉ, lỗi danh tính, trạng thái tài khoản và thiếu quyền.
14. Ma trận kiểm thử bao gồm tài khoản bị khóa, thiếu quyền và thay đổi trong phiên.

## 21. Những điều cần ghi nhớ

Chứng chỉ hợp lệ chỉ cho biết chứng chỉ đáp ứng các điều kiện PKI được áp dụng. Sau khi xác minh chứng chỉ và quyền sử dụng khóa riêng, hệ thống còn phải ánh xạ đúng chủ thể và kiểm tra trạng thái tài khoản. Một tài khoản bị khóa, vô hiệu hóa hoặc chấm dứt vẫn có thể sở hữu chứng chỉ chưa hết hạn và chưa bị thu hồi; trạng thái tài khoản phải được thực thi độc lập.

Ngay cả khi tài khoản Active và danh tính đã xác thực, chủ thể vẫn có thể không đủ quyền cho hành động hoặc tài nguyên cụ thể. Cấp quyền cần dựa trên vai trò, thuộc tính, ACL và ngữ cảnh có nguồn đáng tin cậy, theo nguyên tắc quyền tối thiểu. Không dùng CA, số sê-ri hoặc tên trong chứng chỉ làm quyền truy cập mặc định.

Hệ thống cũng cần xử lý thay đổi trạng thái trong khi phiên đang hoạt động, giới hạn cache, thu hồi phiên và có chính sách khi nguồn danh tính không khả dụng. Khi phân biệt rõ chứng chỉ, danh tính, trạng thái tài khoản và quyền, việc từ chối trở nên chính xác, dễ chẩn đoán và ít dẫn đến các ngoại lệ làm suy yếu bảo mật.
