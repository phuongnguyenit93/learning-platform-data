# Phân biệt chuỗi hợp lệ, danh tính mong đợi và trạng thái tài khoản

Khi xác thực bằng chứng chỉ số, một kết quả kiểm tra chữ ký thành công chưa đủ để cho phép kết nối hoặc thực hiện hành động. Hệ thống cần trả lời ba câu hỏi riêng biệt: **chuỗi chứng chỉ có hợp lệ và kết thúc ở điểm neo được tin cậy không; chứng chỉ có đại diện đúng danh tính mà bên xác thực mong đợi không; và tài khoản hoặc chủ thể đó hiện có được phép hoạt động không?** Ba câu hỏi này liên quan với nhau nhưng kiểm tra các thuộc tính khác nhau.

Một chứng chỉ có thể tạo được chuỗi hợp lệ nhưng chứa tên máy chủ khác với tên đang kết nối. Một chứng chỉ có thể khớp đúng danh tính nhưng đã bị thu hồi. Một chứng chỉ và chuỗi có thể hoàn toàn hợp lệ, danh tính cũng đúng, nhưng tài khoản người dùng đã bị khóa hoặc dịch vụ đã bị ngừng hoạt động. Nếu gộp các kết quả này thành một kiểm tra “chứng chỉ hợp lệ”, hệ thống dễ chấp nhận sai danh tính hoặc cấp quyền cho một chủ thể không còn đủ điều kiện.

Bài học trình bày cách tách ba lớp đánh giá trong PKI và xác thực danh tính, áp dụng cho máy chủ, người dùng, thiết bị, dịch vụ và workload. Nội dung giữ phạm vi bảo mật tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Ba câu hỏi cần được trả lời riêng

### Chuỗi chứng chỉ có hợp lệ không?

Đây là câu hỏi về **niềm tin mật mã và chính sách chứng chỉ**. Bên xác thực xây dựng đường dẫn từ chứng chỉ chủ thể qua các CA trung gian đến một trust anchor được chấp nhận. Quá trình xác minh kiểm tra chữ ký, thời hạn, ràng buộc CA, mục đích sử dụng, thuật toán, chính sách và trạng thái thu hồi theo yêu cầu.

Kết quả cho biết chứng chỉ được phát hành qua một chuỗi mà bên xác thực chấp nhận và đáp ứng các điều kiện kiểm tra đã áp dụng. Nó không tự chứng minh chứng chỉ đại diện cho đúng máy chủ hoặc tài khoản mà bên gọi định truy cập.

### Chứng chỉ có đại diện đúng danh tính mong đợi không?

Đây là câu hỏi về **sự phù hợp giữa danh tính trong chứng chỉ và mục tiêu xác thực**. Bên xác thực phải biết trước mình muốn kết nối với ai hoặc muốn chấp nhận chủ thể nào, rồi so sánh mục tiêu đó với thuộc tính định danh trong chứng chỉ theo quy tắc của loại danh tính.

Ví dụ, khi truy cập một dịch vụ tại `payments.example.internal`, bên gọi cần xác minh chứng chỉ máy chủ đại diện cho đúng tên đó. Một chứng chỉ có chuỗi hợp lệ nhưng chỉ chứa `reports.example.internal` không đáp ứng mục tiêu, dù cả hai chứng chỉ cùng do một CA đáng tin phát hành.

### Tài khoản hoặc chủ thể hiện có được phép hoạt động không?

Đây là câu hỏi về **trạng thái danh tính trong hệ thống quản lý và chính sách truy cập**. Tài khoản có thể đang hoạt động, bị khóa, tạm ngưng, hết hạn, bị vô hiệu hóa hoặc đã chấm dứt. Một dịch vụ có thể đang hoạt động hoặc đã bị ngừng; một thiết bị có thể còn được quản lý hoặc đã bị đánh dấu mất.

Trạng thái này thường được xác định từ nguồn quản lý danh tính hoặc hệ thống nghiệp vụ có thẩm quyền. Chứng chỉ còn hạn và chưa bị thu hồi không tự chứng minh tài khoản vẫn được phép đăng nhập hoặc thực hiện hành động.

| Lớp đánh giá | Câu hỏi chính | Dữ liệu thường dùng | Kết quả có ý nghĩa |
|---|---|---|---|
| Xác minh chuỗi | Chứng chỉ có được tin cậy theo chính sách không? | Chứng chỉ, chữ ký, CA trung gian, trust anchor, thời hạn, phần mở rộng, trạng thái thu hồi | Chuỗi được chấp nhận hoặc bị từ chối |
| Xác minh danh tính mong đợi | Chứng chỉ có đại diện đúng chủ thể cần xác thực không? | Tên DNS, IP, URI, SAN, định danh người dùng hoặc thiết bị, mục tiêu do bên gọi cung cấp | Danh tính khớp hoặc không khớp |
| Kiểm tra trạng thái tài khoản | Chủ thể có còn đủ điều kiện hoạt động không? | Hồ sơ tài khoản, trạng thái thiết bị/dịch vụ, trạng thái tổ chức, chính sách vòng đời | Chủ thể đang hoạt động, bị hạn chế hoặc không được phép |
| Cấp quyền | Chủ thể đã xác thực được làm gì? | Vai trò, quyền, tài nguyên, hành động, tenant, ngữ cảnh | Cho phép hoặc từ chối hành động cụ thể |

Ba lớp đầu hỗ trợ xác định ai đang tham gia và họ có đủ điều kiện được chấp nhận hay không. Cấp quyền là bước riêng để quyết định chủ thể đã xác thực được phép làm gì.

## 2. Lớp thứ nhất: xác minh chuỗi chứng chỉ

Chứng chỉ chủ thể thường được CA trung gian ký. CA trung gian có thể được CA cấp cao hơn ký, cho đến khi đường dẫn kết thúc ở trust anchor do bên xác thực cấu hình. Quá trình xây dựng và xác minh đường dẫn cần kiểm tra từng liên kết và các giới hạn áp dụng.

Các kiểm tra phổ biến gồm:

- Chữ ký của mỗi chứng chỉ trong đường dẫn xác minh được bằng khóa công khai của bên phát hành tương ứng.
- Đường dẫn kết thúc tại trust anchor được chấp nhận cho mục đích hiện tại.
- Chứng chỉ còn trong thời hạn hiệu lực tại thời điểm kiểm tra.
- Chứng chỉ CA trung gian có quyền phát hành chứng chỉ khác theo Basic Constraints và Key Usage.
- Giới hạn độ sâu đường dẫn, Name Constraints và Certificate Policies được tuân thủ nếu có.
- Thuật toán và độ mạnh khóa đáp ứng chính sách mật mã.
- Key Usage và Extended Key Usage phù hợp với loại xác thực đang thực hiện.
- Trạng thái thu hồi được kiểm tra theo chính sách của bên xác thực.

Một đường dẫn có thể thất bại dù từng chữ ký riêng lẻ có vẻ đúng. Ví dụ, CA trung gian có thể hết hạn, không được phép phát hành loại chứng chỉ đó, hoặc chuỗi không kết thúc ở một điểm neo được bên xác thực chấp nhận. Vì vậy, không nên chỉ kiểm tra chữ ký của chứng chỉ chủ thể rồi kết luận toàn bộ chuỗi hợp lệ.

### Chuỗi hợp lệ không đồng nghĩa danh tính đúng

Giả sử một CA công cộng được tin cậy phát hành hai chứng chỉ:

- Chứng chỉ A dành cho `payments.example.internal`.
- Chứng chỉ B dành cho `reports.example.internal`.

Cả hai đều có thể có chữ ký hợp lệ, còn hạn và đúng mục đích xác thực máy chủ. Khi một bên gọi muốn kết nối đến `payments.example.internal`, chứng chỉ B vẫn phải bị từ chối vì không đại diện cho tên được yêu cầu. Kết quả xác minh chuỗi của B có thể là thành công, nhưng kết quả xác minh danh tính là thất bại.

### Trạng thái thu hồi của chứng chỉ cũng thuộc lớp này

CRL hoặc OCSP có thể cung cấp thông tin về việc một chứng chỉ cụ thể đã bị thu hồi hay chưa. Đây là trạng thái của chứng chỉ trong PKI, không phải trạng thái tài khoản của người dùng hoặc dịch vụ.

Một chứng chỉ chưa bị thu hồi vẫn có thể thuộc về tài khoản đã bị khóa. Ngược lại, tài khoản có thể còn hoạt động nhưng chứng chỉ cụ thể đã bị thu hồi do khóa bị lộ. Hai trạng thái cần được kiểm tra riêng.

Nếu không thể lấy trạng thái thu hồi, bên xác thực cần áp dụng chính sách đã định như từ chối, dùng dữ liệu cache trong giới hạn hoặc một ngoại lệ có kiểm soát. Không được coi lỗi truy cập CRL/OCSP là bằng chứng chứng chỉ chưa bị thu hồi.

## 3. Lớp thứ hai: xác minh danh tính mong đợi

Sau khi xác minh đường dẫn, bên xác thực phải so sánh danh tính được chứng chỉ thể hiện với mục tiêu xác thực. Mục tiêu này phải đến từ một nguồn có thẩm quyền trong ngữ cảnh kết nối, chẳng hạn tên dịch vụ mà người dùng yêu cầu, danh tính client đã đăng ký hoặc mã định danh thiết bị dự kiến.

### Với danh tính máy chủ

Khi xác minh máy chủ, bên gọi thường có một tên DNS hoặc địa chỉ IP mà nó định truy cập. Bên gọi cần kiểm tra tên đó có khớp với SAN trong chứng chỉ theo quy tắc áp dụng hay không. Tên trong trường Subject Common Name không nên được dùng thay cho kiểm tra SAN nếu chính sách hoặc tiêu chuẩn hiện hành yêu cầu SAN.

Các điểm cần chú ý:

- Tên được so khớp phải là tên thực sự được yêu cầu trong kết nối hoặc cấu hình đáng tin cậy.
- Tên DNS và địa chỉ IP là các loại định danh khác nhau; không chuyển đổi tùy tiện giữa chúng.
- Wildcard chỉ được chấp nhận theo quy tắc phạm vi xác định, không mở rộng sang mọi cấp tên miền.
- Bí danh, tên chuẩn hóa và tên quốc tế hóa phải được xử lý nhất quán theo tiêu chuẩn.
- Không được bỏ qua kiểm tra tên chỉ vì chuỗi CA hợp lệ hoặc kết nối được mã hóa.

Ví dụ, bên gọi yêu cầu `api.example.internal`. Chứng chỉ có SAN `api.example.internal` có thể khớp; chứng chỉ chỉ có SAN `admin.example.internal` không khớp. Nếu chứng chỉ có wildcard, bên xác thực phải áp dụng đúng quy tắc wildcard đã được giao thức và chính sách chấp nhận.

### Với danh tính người dùng, thiết bị hoặc workload

Trong xác thực client, chứng chỉ có thể chứa URI, mã định danh tổ chức, định danh thiết bị hoặc thuộc tính khác theo profile. Bên xác thực cần kiểm tra thuộc tính đó thuộc namespace được phép và ánh xạ đến đúng hồ sơ nội bộ.

Không nên chỉ so sánh một tên hiển thị. Một tên có thể trùng giữa các tổ chức, tenant hoặc môi trường. Ánh xạ cần xem xét miền quản trị, loại chủ thể và nguồn phát hành. Ví dụ, `worker-17` trong tenant A không nhất thiết là cùng một danh tính với `worker-17` trong tenant B.

### Danh tính mong đợi phải được xác định trước

Nếu bên xác thực lấy danh tính từ chính chứng chỉ mà không có mục tiêu độc lập để so sánh, nó chỉ biết chứng chỉ tự khai hoặc được CA xác nhận cho một danh tính nào đó. Nó chưa chứng minh đó là danh tính mà bên gọi đang cần.

Mục tiêu cần được xác định từ một nguồn tin cậy: tên đích do người dùng yêu cầu, cấu hình dịch vụ đã được quản trị, danh mục workload, hồ sơ thiết bị hoặc danh tính client được giao thức quy định. Không để dữ liệu không tin cậy do đối thủ điều khiển quyết định cả mục tiêu lẫn kết quả so khớp.

## 4. Lớp thứ ba: trạng thái tài khoản và chủ thể

Trạng thái tài khoản là thông tin về vòng đời và điều kiện hoạt động của danh tính trong hệ thống quản lý. Nó có thể thay đổi nhanh hơn thời hạn chứng chỉ. Một nhân viên có thể rời tổ chức hôm nay trong khi chứng chỉ vẫn còn hiệu lực nhiều tuần. Một workload có thể bị xóa trong khi chứng chỉ chưa đến ngày hết hạn. Một thiết bị có thể bị báo mất trước khi CA phát hành hoặc công bố thu hồi chứng chỉ.

Vì vậy, hệ thống cần một nguồn có thẩm quyền để kiểm tra trạng thái chủ thể tại thời điểm xác thực hoặc trước khi thực hiện hành động nhạy cảm.

### Các trạng thái thường gặp

Tên trạng thái cụ thể tùy thuộc hệ thống, nhưng ý nghĩa thường có thể được nhóm như sau:

| Trạng thái | Ý nghĩa điển hình | Hướng xử lý thường gặp |
|---|---|---|
| Active / Enabled | Chủ thể đang hoạt động và đủ điều kiện xác thực | Tiếp tục đánh giá quyền theo chính sách |
| Disabled | Chủ thể bị vô hiệu hóa bởi quản trị hoặc quy trình | Từ chối xác thực hoặc vô hiệu hóa phiên theo chính sách |
| Suspended / Locked | Chủ thể bị tạm ngưng hoặc khóa, có thể do sự cố hoặc vi phạm | Từ chối hoặc yêu cầu quy trình khôi phục được phê duyệt |
| Expired | Tài khoản hoặc tư cách hoạt động đã hết hạn | Từ chối cho đến khi được gia hạn hợp lệ |
| Revoked / Terminated | Quan hệ hoặc tư cách của chủ thể đã kết thúc | Từ chối và xử lý thông tin xác thực liên quan |
| Pending | Chưa hoàn tất đăng ký hoặc phê duyệt | Không cấp quyền hoạt động đầy đủ |
| Restricted | Chỉ được phép một số hành động hoặc điều kiện giới hạn | Áp dụng quyền hạn chế đã định nghĩa |

Không nên giả định mọi hệ thống dùng cùng tên hoặc cùng ý nghĩa trạng thái. Chính sách cần xác định trạng thái nào cho phép xác thực, trạng thái nào chỉ cho phép khôi phục và trạng thái nào yêu cầu chấm dứt mọi phiên.

### Trạng thái tài khoản khác trạng thái chứng chỉ

| Tình huống | Trạng thái chứng chỉ | Trạng thái tài khoản | Kết quả cần xem xét |
|---|---|---|---|
| Người dùng còn làm việc, chứng chỉ chưa hết hạn | Hợp lệ, chưa bị thu hồi | Active | Có thể xác thực; vẫn phải kiểm tra quyền hành động |
| Người dùng rời tổ chức nhưng chứng chỉ còn hạn | Có thể vẫn hợp lệ về PKI | Terminated hoặc Disabled | Từ chối theo chính sách tài khoản; thu hồi chứng chỉ khi cần |
| Khóa riêng bị lộ, tài khoản vẫn hoạt động | Chứng chỉ bị thu hồi hoặc cần bị thu hồi | Active | Không chấp nhận chứng chỉ cũ; xử lý sự cố khóa và cấp lại nếu đủ điều kiện |
| Dịch vụ bị ngừng nhưng chứng chỉ còn hạn | Có thể chưa bị thu hồi | Service inactive | Không cho phép danh tính dịch vụ hoạt động; cập nhật trạng thái và thông tin xác thực |
| Thiết bị bị báo mất | Có thể còn hạn và chưa được cập nhật thu hồi | Device lost / Disabled | Từ chối thiết bị, thu hồi chứng chỉ và chặn phiên liên quan |
| Tài khoản đang bị hạn chế | Chứng chỉ hợp lệ | Restricted | Chỉ cho phép hành động nằm trong phạm vi hạn chế |

Một hệ thống có thể đồng bộ sự kiện trạng thái tài khoản sang việc thu hồi chứng chỉ. Tuy nhiên, hai quy trình có độ trễ và mục tiêu khác nhau. Không nên chỉ dựa vào CRL hoặc OCSP để thay thế việc kiểm tra tài khoản nếu chính sách yêu cầu biết trạng thái hiện tại của chủ thể.

## 5. Xác thực thành công không đồng nghĩa được cấp mọi quyền

Sau khi chuỗi hợp lệ, danh tính khớp và trạng thái chủ thể cho phép hoạt động, hệ thống vẫn phải quyết định hành động cụ thể có được phép hay không. Đây là bước cấp quyền (authorization).

Ví dụ, một chứng chỉ xác thực workload có thể chứng minh kết nối đến từ `billing-worker` trong tenant A. Tài khoản workload đang hoạt động. Điều đó không có nghĩa workload được đọc mọi dữ liệu trong tenant A hoặc truy cập tài nguyên của tenant B. Chính sách cấp quyền cần đánh giá hành động, tài nguyên, tenant, môi trường và điều kiện phiên.

Quyết định hoàn chỉnh thường có thể được mô hình hóa như sau:

```text
Chứng chỉ được trình ra
          |
          v
1. Xác minh đường dẫn đến trust anchor
          |
          v
2. Kiểm tra thời hạn, mục đích, thuật toán, thu hồi
          |
          v
3. So khớp danh tính mong đợi
          |
          v
4. Kiểm tra trạng thái tài khoản/chủ thể
          |
          v
5. Xác minh quyền kiểm soát khóa trong phiên
          |
          v
6. Đánh giá quyền đối với hành động và tài nguyên
          |
          v
     Cho phép hoặc từ chối
```

Thứ tự triển khai cụ thể có thể khác theo giao thức, nhưng mỗi điều kiện phải được đáp ứng trước khi hệ thống thực hiện hành động cần bảo vệ. Nếu một điều kiện bắt buộc thất bại, kết quả cần là từ chối hoặc chuyển sang quy trình ngoại lệ được phê duyệt, không âm thầm bỏ qua kiểm tra.

## 6. Ví dụ tổng hợp: chứng chỉ hợp lệ nhưng tài khoản đã bị khóa

Một nhân viên có chứng chỉ client do CA nội bộ phát hành. Chứng chỉ còn hạn, chữ ký và chuỗi CA hợp lệ, EKU phù hợp với xác thực client. Danh tính trong chứng chỉ ánh xạ chính xác đến hồ sơ nhân viên trong hệ thống quản lý danh tính.

Sau đó, nhân viên rời tổ chức. Hệ thống quản lý danh tính chuyển tài khoản sang trạng thái `Terminated`, nhưng quy trình thu hồi chứng chỉ chưa hoàn tất. Nếu dịch vụ chỉ kiểm tra chuỗi CA và danh tính trong chứng chỉ, kết nối vẫn có thể được chấp nhận vì chứng chỉ còn hạn và chưa bị thu hồi.

Một thiết kế đúng cần kiểm tra trạng thái tài khoản từ nguồn có thẩm quyền trước khi cho phép hoạt động. Khi trạng thái là `Terminated`, dịch vụ từ chối xác thực hoặc vô hiệu hóa phiên theo chính sách. Quy trình vòng đời đồng thời yêu cầu thu hồi chứng chỉ, chấm dứt phiên hiện có và loại bỏ quyền truy cập. Nếu thông tin trạng thái tài khoản tạm thời không khả dụng, hệ thống áp dụng chính sách đã định cho dịch vụ nhạy cảm thay vì mặc định tài khoản vẫn hoạt động.

Ví dụ này cho thấy chứng chỉ và tài khoản có vòng đời khác nhau. Chứng chỉ phản ánh một liên kết mật mã được CA ký trong một khoảng thời gian; tài khoản phản ánh tư cách hiện tại của chủ thể trong tổ chức hoặc dịch vụ.

## 7. Ví dụ tổng hợp: chuỗi hợp lệ nhưng sai danh tính máy chủ

Một người dùng muốn truy cập `portal.example.internal`. Máy chủ trả về chứng chỉ do một CA được hệ thống tin cậy phát hành. Chữ ký trong chuỗi hợp lệ, chứng chỉ còn hạn, trạng thái thu hồi đạt yêu cầu và EKU phù hợp với xác thực máy chủ.

Tuy nhiên, SAN của chứng chỉ chỉ chứa `archive.example.internal`. Nếu bên gọi chỉ kiểm tra rằng CA được tin cậy mà bỏ qua so khớp tên, nó có thể chấp nhận sai máy chủ. Một đối thủ kiểm soát máy chủ khác trong cùng miền tin cậy có thể lợi dụng lỗi này để giả mạo dịch vụ.

Bên gọi phải so khớp danh tính chứng chỉ với tên đích `portal.example.internal`. Khi không khớp, kết nối phải bị từ chối dù chuỗi chứng chỉ hợp lệ. Trạng thái tài khoản của máy chủ cũng không thể thay thế bước này: một dịch vụ có thể đang hoạt động nhưng chứng chỉ của nó vẫn đại diện cho tên khác.

## 8. Xử lý khi nguồn trạng thái tài khoản không khả dụng

Trạng thái tài khoản thường được lấy từ danh mục danh tính, hệ thống quản lý thiết bị, registry workload hoặc dịch vụ nghiệp vụ. Nếu nguồn này không truy cập được, bên xác thực phải quyết định có tiếp tục chấp nhận hay không.

| Cách xử lý | Hành vi | Đánh đổi |
|---|---|---|
| Fail closed | Từ chối khi không thể xác minh trạng thái bắt buộc | Giảm nguy cơ chấp nhận chủ thể đã bị khóa nhưng có thể làm gián đoạn dịch vụ |
| Fail open | Tiếp tục dựa trên các kiểm tra còn lại | Tăng tính sẵn sàng nhưng có thể chấp nhận tài khoản đã bị vô hiệu hóa |
| Cache có thời hạn | Dùng trạng thái đã xác minh gần nhất trong giới hạn xác định | Giảm phụ thuộc tức thời nhưng có độ trễ khi trạng thái thay đổi |
| Quy trình ngoại lệ | Chỉ cho phép phạm vi hẹp với phê duyệt, thời hạn và ghi nhận | Có thể duy trì hoạt động thiết yếu nhưng cần kiểm soát nghiêm ngặt |

Không có lựa chọn chung cho mọi hệ thống. Dịch vụ xử lý dữ liệu nhạy cảm hoặc quyền cao thường cần chính sách thận trọng hơn một dịch vụ công khai ít rủi ro. Nếu dùng cache, phải xác định thời gian tối đa, cách cập nhật, xử lý sự kiện khóa tài khoản khẩn cấp và hành vi khi cache hết hạn.

Không nên giữ phiên vô thời hạn chỉ vì tài khoản đã được kiểm tra một lần lúc đăng nhập. Phiên dài hạn có thể tiếp tục hoạt động sau khi tài khoản bị khóa. Hệ thống cần có thời hạn phiên, kiểm tra lại trạng thái ở các điểm phù hợp, khả năng thu hồi phiên và quy tắc áp dụng cho kết nối đang mở.

## 9. Tính nhất quán và độ trễ giữa các hệ thống

Trong một tổ chức lớn, CA, kho tin cậy, danh mục tài khoản và dịch vụ cấp quyền có thể là các hệ thống riêng. Một sự kiện như nhân viên rời tổ chức hoặc thiết bị bị mất có thể cần cập nhật ở nhiều nơi. Nếu các hệ thống cập nhật không đồng thời, có một khoảng thời gian mà chứng chỉ vẫn được xem là hợp lệ trong khi tài khoản đã bị vô hiệu hóa.

### Những độ trễ cần tính đến

- Thời gian từ khi tài khoản bị khóa đến khi dịch vụ xác thực nhận trạng thái mới.
- Thời gian từ khi CA thu hồi chứng chỉ đến khi CRL hoặc OCSP phản ánh thay đổi.
- Thời gian cache trạng thái còn hiệu lực ở các bên xác thực.
- Thời gian phiên hiện tại còn được phép hoạt động sau khi tài khoản thay đổi.
- Thời gian cập nhật cấu hình hoặc trust store khi CA bị loại bỏ.

Thiết kế cần xác định mục tiêu thời gian lan truyền cho từng loại sự kiện. Với sự kiện khẩn cấp như khóa bị lộ hoặc tài khoản bị xâm nhập, có thể cần cơ chế thông báo và vô hiệu hóa chủ động thay vì chờ chu kỳ đồng bộ thông thường.

### Kiểm soát nhất quán

- Dùng nguồn có thẩm quyền cho trạng thái tài khoản và định danh.
- Gắn thời điểm cập nhật hoặc phiên bản trạng thái để phát hiện dữ liệu cũ.
- Giới hạn thời gian cache theo mức rủi ro.
- Phát sự kiện thu hồi phiên khi tài khoản bị khóa hoặc chấm dứt.
- Theo dõi các hệ thống chưa nhận thay đổi và cảnh báo khi vượt thời hạn.
- Ghi lại thời điểm sự kiện, thời điểm từng thành phần áp dụng và kết quả.
- Kiểm tra lại trạng thái trước hành động nhạy cảm nếu phiên có thể tồn tại lâu.

## 10. Lỗi thiết kế thường gặp

| Lỗi | Vì sao sai | Cách kiểm soát |
|---|---|---|
| Coi chuỗi hợp lệ là đủ để xác thực | Không xác nhận chứng chỉ đại diện cho đúng danh tính mong đợi | So khớp tên hoặc định danh theo mục tiêu kết nối |
| Bỏ qua SAN và chỉ tin CA | Chứng chỉ đúng CA nhưng có thể chứa tên khác | Kiểm tra SAN theo quy tắc loại danh tính |
| Coi chứng chỉ chưa bị thu hồi là tài khoản đang hoạt động | Thu hồi chứng chỉ và trạng thái tài khoản là hai dữ liệu khác nhau | Kiểm tra nguồn trạng thái chủ thể có thẩm quyền |
| Coi tài khoản Active là chứng chỉ hợp lệ | Tài khoản hoạt động không làm chứng chỉ hết hạn hoặc sai chuỗi trở nên hợp lệ | Xác minh PKI độc lập |
| Dùng tên hiển thị làm định danh duy nhất | Tên có thể trùng hoặc được tái sử dụng giữa các miền | Ánh xạ bằng định danh ổn định và namespace |
| Bỏ qua trạng thái tài khoản sau đăng nhập | Phiên cũ có thể tiếp tục sau khi tài khoản bị khóa | Có thời hạn phiên và cơ chế thu hồi/kiểm tra lại |
| Fail open khi dịch vụ trạng thái lỗi mà không giới hạn | Tài khoản đã bị vô hiệu hóa vẫn có thể hoạt động | Chính sách theo rủi ro, cache có hạn hoặc từ chối |
| Gộp xác thực và cấp quyền | Chủ thể hợp lệ có thể nhận quyền vượt mức | Đánh giá quyền theo hành động và tài nguyên |
| Chỉ kiểm tra một lần rồi dùng kết quả vô thời hạn | Trạng thái và quyền có thể thay đổi | Kiểm tra lại tại các điểm quyết định phù hợp |

## 11. Quy trình đánh giá một yêu cầu xác thực

Một quy trình có thể được tổ chức thành các bước sau:

1. **Xác định mục tiêu:** xác định tên máy chủ hoặc danh tính client mong đợi từ nguồn đáng tin cậy.
2. **Nhận chứng chỉ:** lấy chứng chỉ và thông tin chuỗi được bên kia cung cấp hoặc nguồn phát hành cho phép.
3. **Xác minh chuỗi:** kiểm tra chữ ký, trust anchor, thời hạn, ràng buộc, mục đích, thuật toán và trạng thái thu hồi.
4. **So khớp danh tính:** kiểm tra SAN hoặc thuộc tính định danh phù hợp với mục tiêu, namespace và miền quản trị.
5. **Xác minh quyền kiểm soát khóa:** xác nhận bên kết nối có thể sử dụng khóa riêng tương ứng trong phiên hiện tại theo giao thức.
6. **Kiểm tra trạng thái tài khoản/chủ thể:** truy vấn nguồn có thẩm quyền hoặc dữ liệu cache còn trong giới hạn cho phép.
7. **Đánh giá cấp quyền:** kiểm tra vai trò, tài nguyên, hành động, tenant và ngữ cảnh.
8. **Tạo phiên và giám sát:** giới hạn thời hạn, ghi nhận kết quả và duy trì khả năng thu hồi khi trạng thái thay đổi.

Mỗi bước cần có kết quả riêng để chẩn đoán. Ví dụ, lỗi “không tìm thấy trust anchor” khác lỗi “SAN không khớp”, và cả hai khác lỗi “tài khoản bị khóa”. Thông báo cho người dùng có thể được tổng quát hóa để tránh tiết lộ thông tin nhạy cảm, nhưng log vận hành cần ghi đủ mã lỗi và ngữ cảnh để đội ngũ có thẩm quyền điều tra.

## 12. Ma trận kiểm thử ba lớp

Kiểm thử cần chứng minh mỗi lớp được thực thi độc lập và kết quả tổng thể đúng trong các tổ hợp khác nhau.

| Chuỗi chứng chỉ | Danh tính mong đợi | Trạng thái tài khoản | Kết quả mong đợi |
|---|---|---|---|
| Hợp lệ | Khớp | Active | Có thể tiếp tục đến bước cấp quyền |
| Hợp lệ | Không khớp | Active | Từ chối vì sai danh tính |
| Không hợp lệ | Khớp | Active | Từ chối vì chuỗi hoặc chính sách chứng chỉ |
| Hợp lệ | Khớp | Disabled | Từ chối theo trạng thái tài khoản |
| Hợp lệ | Khớp | Terminated | Từ chối và xử lý thông tin xác thực theo vòng đời |
| Bị thu hồi | Khớp | Active | Từ chối chứng chỉ cụ thể; xử lý thay khóa nếu cần |
| Hợp lệ | Khớp | Restricted | Chỉ cho phép hành động nằm trong phạm vi hạn chế |
| Hợp lệ | Khớp | Không xác định được | Áp dụng chính sách khi nguồn trạng thái không khả dụng |
| Hợp lệ | Khớp | Active nhưng không có quyền cho tài nguyên | Từ chối hành động ở bước cấp quyền |
| Hợp lệ | Khớp một bí danh đã hết hiệu lực | Active | Từ chối nếu bí danh không còn được liên kết |

### Các trường hợp biên cần bổ sung

- Chứng chỉ còn hạn nhưng tài khoản bị khóa giữa phiên.
- Chứng chỉ được gia hạn với cùng khóa nhưng số sê-ri và dấu vân tay thay đổi.
- Chủ thể chuyển tenant hoặc tổ chức nhưng tên hiển thị không đổi.
- Thiết bị bị báo mất trước khi trạng thái thu hồi chứng chỉ được cập nhật.
- Nguồn trạng thái tài khoản trả về dữ liệu cũ hoặc phiên bản không nhất quán.
- Chứng chỉ có nhiều SAN nhưng chỉ một tên khớp mục tiêu.
- Wildcard hoặc bí danh khớp theo cú pháp nhưng không được phép theo chính sách.
- Tài khoản Active nhưng quyền đối với hành động đã hết hạn.
- Phiên hiện tại tiếp tục tồn tại sau khi danh tính bị vô hiệu hóa.

## 13. Ví dụ: xác thực dịch vụ giữa hai miền quản trị

Một dịch vụ nhận kết nối từ workload trong hai tenant. Mỗi workload có chứng chỉ được CA nội bộ phát hành. Chứng chỉ chứa URI định danh và chuỗi CA có thể được xác minh đến trust anchor của tổ chức.

Khi nhận kết nối, dịch vụ thực hiện ba kiểm tra riêng:

1. **Chuỗi:** chứng chỉ có chữ ký hợp lệ, đúng mục đích, còn hạn, chưa bị thu hồi theo chính sách và kết thúc ở CA được phép cho workload.
2. **Danh tính:** URI trong chứng chỉ ánh xạ đến đúng workload mong đợi và thuộc tenant được yêu cầu. Một URI giống nhau trong namespace khác không được coi là cùng danh tính.
3. **Trạng thái:** workload vẫn được đăng ký, đang hoạt động và chưa bị vô hiệu hóa trong hệ thống quản lý workload.

Sau đó, dịch vụ kiểm tra workload có quyền gọi API cụ thể hay không. Workload có thể vượt qua ba lớp xác thực nhưng vẫn không có quyền gọi một API quản trị. Nếu workload bị xóa trong khi chứng chỉ còn hạn, lớp trạng thái phải từ chối và quy trình vòng đời sẽ thu hồi chứng chỉ, chấm dứt phiên và xóa quyền liên quan.

## 14. Ghi nhận và chẩn đoán kết quả

Việc tách ba lớp giúp log và kiểm toán rõ ràng hơn. Một kết quả tổng thể “authentication failed” có thể hữu ích cho người dùng cuối, nhưng đội vận hành cần biết lớp nào thất bại để sửa đúng nguyên nhân.

Thông tin ghi nhận có thể gồm:

- Mã định danh yêu cầu hoặc phiên.
- Danh tính mong đợi và loại định danh được kiểm tra.
- Dấu vân tay hoặc số sê-ri chứng chỉ, không ghi khóa riêng.
- Kết quả xây dựng đường dẫn và điểm neo được chọn.
- Kết quả kiểm tra thời hạn, mục đích và trạng thái thu hồi.
- Kết quả so khớp tên hoặc thuộc tính định danh.
- Nguồn và phiên bản trạng thái tài khoản đã sử dụng.
- Kết quả cấp quyền và mã lý do từ chối.
- Thời điểm kiểm tra, thời hạn cache và phiên bản chính sách.

Log cần tránh tiết lộ thông tin cá nhân hoặc dữ liệu nhạy cảm không cần thiết. Quyền truy cập, thời hạn lưu giữ và tính toàn vẹn của log phải tuân thủ chính sách quản trị. Nếu một hệ thống chỉ ghi “chứng chỉ sai” cho mọi lỗi, việc điều tra sẽ khó phân biệt CA không tin cậy, sai tên, tài khoản bị khóa hay thiếu quyền.

## 15. Bảng kiểm thiết kế

Trước khi đưa xác thực bằng chứng chỉ vào vận hành, hãy xác nhận:

1. Có quy trình xác minh chuỗi đầy đủ đến trust anchor được chấp nhận.
2. Các điều kiện thời hạn, thuật toán, mục đích, ràng buộc và thu hồi được thực thi.
3. Danh tính mong đợi được lấy từ nguồn đáng tin cậy, độc lập với chứng chỉ nhận được.
4. Tên DNS, IP, URI hoặc định danh khác được so khớp theo đúng loại và namespace.
5. Trạng thái tài khoản, thiết bị hoặc dịch vụ được lấy từ nguồn có thẩm quyền.
6. Chính sách xác định rõ cách xử lý trạng thái Disabled, Suspended, Terminated, Restricted và Unknown.
7. Có giới hạn cache và mục tiêu thời gian lan truyền khi trạng thái thay đổi.
8. Phiên hiện tại có thể bị thu hồi hoặc kiểm tra lại khi chủ thể bị vô hiệu hóa.
9. Xác thực được tách khỏi cấp quyền cho từng hành động và tài nguyên.
10. Log phân biệt lỗi chuỗi, lỗi danh tính, lỗi trạng thái và lỗi cấp quyền.
11. Các tổ hợp hợp lệ và không hợp lệ trong ma trận kiểm thử đã được xác minh.

## 16. Những điều cần ghi nhớ

Chuỗi chứng chỉ hợp lệ cho biết chứng chỉ được chấp nhận theo cơ sở tin cậy và chính sách PKI. Danh tính mong đợi được xác minh riêng bằng cách so khớp thuộc tính trong chứng chỉ với mục tiêu kết nối hoặc chủ thể mà hệ thống cần nhận diện. Trạng thái tài khoản cho biết chủ thể hiện có còn đủ điều kiện hoạt động hay không; thông tin này thường đến từ hệ thống quản lý danh tính hoặc nguồn nghiệp vụ có thẩm quyền.

Trạng thái thu hồi chứng chỉ không thay thế trạng thái tài khoản. Tài khoản đang hoạt động không làm một chứng chỉ sai chuỗi hoặc sai tên trở nên hợp lệ. Và một chứng chỉ hợp lệ, đúng danh tính, thuộc tài khoản đang hoạt động cũng không tự cấp mọi quyền. Hệ thống cần thực hiện riêng từng lớp, ghi nhận kết quả và áp dụng chính sách khi nguồn dữ liệu không khả dụng.

Khi tách rõ chuỗi, danh tính, trạng thái và cấp quyền, hệ thống có thể giải thích chính xác vì sao một kết nối được chấp nhận hoặc từ chối, đồng thời giảm nguy cơ chứng chỉ hợp lệ bị dùng cho sai chủ thể hoặc tài khoản đã bị vô hiệu hóa.
