# Yêu cầu, lựa chọn và xác thực chứng chỉ phía máy khách

Trong xác thực hai chiều bằng TLS (mutual TLS, mTLS), máy chủ yêu cầu phía máy khách trình chứng chỉ để chứng minh danh tính. Máy khách cần chọn một chứng chỉ phù hợp với yêu cầu, chứng minh quyền kiểm soát khóa riêng tương ứng, còn máy chủ phải kiểm tra chuỗi tin cậy, mục đích, định danh và trạng thái của chứng chỉ trước khi chấp nhận kết nối.

Chứng chỉ phía máy khách có thể đại diện cho người dùng, thiết bị hoặc một dịch vụ. Việc lựa chọn và xác minh cần dựa trên chính sách bảo mật của hệ thống, không chỉ dựa vào việc chứng chỉ có sẵn trong kho khóa. Bài học này trình bày quy trình ở mức giao thức và nguyên tắc an toàn thông tin, độc lập với ngôn ngữ lập trình, hệ điều hành hay nền tảng triển khai.

Sau bài học, bạn có thể:

- Giải thích khi nào máy chủ yêu cầu chứng chỉ phía máy khách và thông tin nào có thể xuất hiện trong yêu cầu.
- Chọn chứng chỉ dựa trên danh tính, issuer, mục đích, thuật toán và khả năng sử dụng khóa.
- Mô tả cách máy khách chứng minh quyền kiểm soát khóa riêng trong phiên TLS.
- Xác minh chứng chỉ máy khách theo chuỗi tin cậy, EKU, Key Usage, định danh và trạng thái thu hồi.
- Phân biệt xác thực chứng chỉ với ánh xạ danh tính và phân quyền ứng dụng.
- Xử lý trường hợp không có chứng chỉ phù hợp hoặc xác minh thất bại theo chính sách rõ ràng.

## 1. mTLS và vai trò của chứng chỉ phía máy khách

Trong kết nối TLS thông thường, máy khách xác minh chứng chỉ máy chủ để biết nó đang kết nối đến đúng đầu cuối dự kiến. Với mTLS, máy chủ cũng yêu cầu máy khách xác thực bằng chứng chỉ. Như vậy, hai phía đều có thể xác minh danh tính của phía còn lại.

| Phía | Chứng chỉ được trình | Bên xác minh | Mục đích |
|---|---|---|---|
| Máy chủ | Chứng chỉ máy chủ | Máy khách | Xác thực đầu cuối mà máy khách kết nối |
| Máy khách | Chứng chỉ máy khách | Máy chủ | Xác thực người dùng, thiết bị hoặc dịch vụ đang kết nối |

Chứng chỉ máy khách thường chứa khóa công khai và các định danh trong Subject/SAN. Máy khách giữ khóa riêng tương ứng và dùng nó để tạo bằng chứng mật mã trong quá trình bắt tay. Khóa riêng không được gửi cho máy chủ.

mTLS phù hợp khi hệ thống cần xác thực ở lớp kết nối, ví dụ:

- Một dịch vụ gọi API nội bộ và cần chứng minh danh tính workload.
- Một thiết bị cần xác thực trước khi được phép kết nối vào mạng hoặc dịch vụ quản lý.
- Một người dùng truy cập hệ thống yêu cầu chứng chỉ cá nhân.
- Hai hệ thống thuộc các miền quản trị khác nhau cần xác thực lẫn nhau trước khi trao đổi dữ liệu.

mTLS xác thực danh tính của đầu kết nối theo chính sách chứng chỉ. Nó không tự quyết định đầu kết nối được phép gọi API nào hoặc truy cập dữ liệu nào; phân quyền vẫn là bước riêng.

## 2. Khi nào máy chủ yêu cầu chứng chỉ máy khách?

Máy chủ có thể cấu hình xác thực máy khách theo nhiều mức:

- **Bắt buộc:** kết nối chỉ được tiếp tục nếu máy khách trình chứng chỉ hợp lệ và chứng minh được quyền kiểm soát khóa riêng.
- **Tùy chọn:** máy chủ yêu cầu chứng chỉ nhưng có thể tiếp tục phiên khi máy khách không trình chứng chỉ, nếu chính sách cho phép.
- **Theo yêu cầu tài nguyên hoặc giai đoạn:** một số hệ thống có thể yêu cầu xác thực bổ sung trước khi truy cập một nhóm tài nguyên hoặc khi thực hiện một hành động nhạy cảm.

Việc chọn chế độ phụ thuộc vào mô hình rủi ro. Với API chỉ dành cho workload đã đăng ký, bắt buộc mTLS có thể là điều kiện để thiết lập kết nối. Với hệ thống có nhiều nhóm người dùng và phương thức xác thực khác nhau, chế độ tùy chọn có thể tồn tại nhưng cần xác định rõ tài nguyên nào không được truy cập nếu không có chứng chỉ.

### Yêu cầu chứng chỉ trong quá trình bắt tay

Trong TLS, máy chủ có thể gửi thông điệp yêu cầu chứng chỉ máy khách (thường được gọi là `CertificateRequest`). Tùy phiên bản TLS và cấu hình, yêu cầu có thể cung cấp các gợi ý hoặc giới hạn như:

- Các CA hoặc issuer được chấp nhận.
- Các thuật toán chữ ký mà máy chủ có thể xác minh.
- Các loại khóa hoặc định dạng chứng chỉ phù hợp.
- Các phần mở rộng hoặc thông tin ngữ cảnh cần thiết theo phiên bản giao thức.

Các gợi ý này giúp máy khách chọn chứng chỉ phù hợp, nhưng không thay thế việc máy chủ xác minh chứng chỉ nhận được. Danh sách CA được gửi trong yêu cầu không phải bằng chứng rằng mọi chứng chỉ do CA đó phát hành đều được phép truy cập hệ thống.

Chi tiết thông điệp và khả năng yêu cầu chứng chỉ có thể khác giữa các phiên bản TLS. Khi thiết kế, cần dựa trên đặc tả giao thức và cấu hình thực tế, không giả định mọi phiên bản có cùng hành vi.

## 3. Máy khách chọn chứng chỉ phù hợp

Một máy khách có thể có nhiều chứng chỉ: chứng chỉ người dùng, chứng chỉ thiết bị, chứng chỉ dịch vụ, chứng chỉ đã hết hạn hoặc chứng chỉ được cấp cho mục đích khác. Không nên chọn chứng chỉ chỉ vì nó là chứng chỉ đầu tiên trong kho khóa.

Quy trình lựa chọn nên đánh giá các tiêu chí sau:

| Tiêu chí | Điều cần kiểm tra |
|---|---|
| Danh tính | Subject/SAN có đại diện cho đúng người dùng, thiết bị hoặc dịch vụ cần kết nối không? |
| Issuer | Chứng chỉ có được cấp bởi CA mà máy chủ dự kiến chấp nhận không? |
| Thời hạn | Chứng chỉ đã có hiệu lực và chưa hết hạn chưa? |
| EKU | Có cho phép mục đích xác thực máy khách theo chính sách không? |
| Key Usage | Có cho phép thao tác chữ ký mà giao thức yêu cầu không? |
| Thuật toán | Khóa công khai và thuật toán chữ ký có đáp ứng chính sách không? |
| Khóa riêng | Máy khách có quyền sử dụng khóa riêng tương ứng không? |
| Trạng thái | Chứng chỉ có bị thu hồi hoặc bị vô hiệu hóa theo chính sách không? |
| Phạm vi | Chứng chỉ có thuộc đúng tổ chức, môi trường hoặc miền dịch vụ không? |

Máy khách nên chọn chứng chỉ đáp ứng đúng vai trò và nguyên tắc quyền tối thiểu. Ví dụ, một thiết bị có cả chứng chỉ xác thực mạng và chứng chỉ ký dữ liệu không nên tự động dùng chứng chỉ ký dữ liệu cho mọi yêu cầu mTLS.

### Khi có nhiều chứng chỉ phù hợp

Nếu nhiều chứng chỉ cùng đáp ứng yêu cầu kỹ thuật, máy khách cần áp dụng quy tắc lựa chọn rõ ràng, chẳng hạn ưu tiên chứng chỉ gắn với đúng định danh dịch vụ hoặc tài khoản, đúng môi trường và đúng thời hạn. Với chứng chỉ cá nhân, có thể cần người dùng xác nhận trước khi sử dụng nếu thao tác có ý nghĩa bảo mật hoặc pháp lý.

Không nên tự động gửi mọi chứng chỉ đang có. Việc trình nhiều chứng chỉ không cần thiết có thể làm lộ thông tin về người dùng, thiết bị, tổ chức hoặc các miền tin cậy mà máy khách tham gia.

### Không có chứng chỉ phù hợp

Nếu không có chứng chỉ phù hợp, máy khách nên báo lỗi có ý nghĩa và dừng hoặc sử dụng phương thức thay thế đã được chính sách cho phép. Không nên tự động chọn một chứng chỉ sai mục đích chỉ để hoàn tất kết nối. Nếu máy chủ yêu cầu mTLS bắt buộc, việc không có chứng chỉ phù hợp phải dẫn đến từ chối xác thực.

## 4. Kiểm tra chứng chỉ trước khi trình

Máy khách có thể thực hiện một số kiểm tra cục bộ trước khi gửi chứng chỉ để tránh trình nhầm hoặc chứng chỉ không thể sử dụng. Tuy nhiên, kiểm tra phía máy khách không thay thế kiểm tra độc lập của máy chủ.

Các kiểm tra cục bộ nên bao gồm:

- Chứng chỉ thuộc đúng người dùng, thiết bị hoặc dịch vụ dự kiến.
- Chứng chỉ nằm trong khoảng hiệu lực.
- EKU cho phép xác thực máy khách theo profile.
- Key Usage tương thích với thao tác chứng minh khóa trong giao thức.
- Thuật toán và tham số khóa đáp ứng chính sách của máy khách.
- Khóa riêng tương ứng có thể được sử dụng và không bị vô hiệu hóa cục bộ.
- Chuỗi chứng chỉ cần thiết có sẵn hoặc có thể được cung cấp theo quy tắc phù hợp.

Nếu máy khách biết chứng chỉ đã bị thu hồi hoặc khóa bị lộ, nó không nên tiếp tục trình chứng chỉ đó. Tuy vậy, trạng thái cục bộ có thể chưa cập nhật; máy chủ vẫn cần tự kiểm tra trạng thái theo chính sách của mình.

## 5. Trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng

Trong quá trình bắt tay, máy khách gửi chứng chỉ và các chứng chỉ trung gian cần thiết theo quy tắc giao thức. Sau đó, máy khách cần chứng minh rằng nó có thể sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ.

Với TLS hiện đại, bằng chứng này thường được thực hiện bằng thông điệp chữ ký gắn với transcript của phiên bắt tay (ví dụ `CertificateVerify`). Máy chủ xác minh chữ ký bằng khóa công khai trong chứng chỉ. Dữ liệu được ký gắn với phiên hiện tại giúp chống việc lấy một chữ ký cũ rồi phát lại trong kết nối khác.

```text
Máy khách                                      Máy chủ
    |                                             |
    |<------ yêu cầu chứng chỉ máy khách ---------|
    |                                             |
    |------ chứng chỉ máy khách và chuỗi -------->|
    |                                             |
    |------ bằng chứng kiểm soát khóa riêng ------>|
    |                                             |
    |                              xác minh chuỗi,
    |                              mục đích, định danh,
    |                              trạng thái và chữ ký
    |                                             |
    |<------ tiếp tục hoặc từ chối bắt tay --------|
    |                                             |
    |------ yêu cầu ứng dụng đã xác thực -------->|
```

Máy chủ không cần và không được nhận khóa riêng. Nó chỉ nhận chứng chỉ, chữ ký và dữ liệu giao thức cần thiết để xác minh. Nếu chữ ký không hợp lệ hoặc không gắn với đúng phiên, máy chủ phải từ chối xác thực.

### Chứng minh khóa không đồng nghĩa danh tính đã đúng

Một chữ ký hợp lệ chỉ chứng minh bên tham gia có khả năng sử dụng khóa riêng tương ứng. Để kết luận khóa thuộc về người dùng, thiết bị hoặc dịch vụ nào, máy chủ còn phải xác minh chứng chỉ và ánh xạ định danh theo chính sách. Nếu khóa bị sao chép cho nhiều bên, chữ ký không tự phân biệt được bên hợp pháp với bên đang sử dụng bản sao trái phép.

## 6. Máy chủ xác minh chứng chỉ máy khách

Máy chủ phải thực hiện xác minh độc lập, ngay cả khi máy khách đã kiểm tra chứng chỉ trước khi trình. Các bước thường gồm:

1. **Xây dựng đường dẫn:** tìm chuỗi từ chứng chỉ máy khách qua các CA trung gian đến trust anchor được máy chủ chấp nhận.
2. **Xác minh chữ ký:** kiểm tra chữ ký trên từng chứng chỉ trong đường dẫn.
3. **Kiểm tra vai trò CA:** kiểm tra Basic Constraints, Key Usage và các giới hạn đường dẫn cần thiết.
4. **Kiểm tra thời hạn:** xác nhận chứng chỉ và các CA trung gian còn hiệu lực tại thời điểm xác minh.
5. **Kiểm tra định danh:** đọc Subject/SAN theo loại chủ thể và chính sách ánh xạ.
6. **Kiểm tra mục đích:** EKU phải cho phép xác thực máy khách; Key Usage phải tương thích với thao tác mật mã.
7. **Kiểm tra thuật toán:** khóa công khai và thuật toán chữ ký đáp ứng chính sách mật mã.
8. **Kiểm tra trạng thái:** xác minh CRL/OCSP hoặc cơ chế trạng thái được chấp nhận.
9. **Xác minh bằng chứng khóa:** kiểm tra chữ ký của máy khách và ràng buộc với phiên TLS.
10. **Ánh xạ danh tính:** chuyển định danh đã xác minh thành principal, tài khoản, thiết bị hoặc workload nội bộ.

Thứ tự chi tiết có thể phụ thuộc phiên bản giao thức và thư viện xác minh. Tuy nhiên, máy chủ không được bỏ qua một kiểm tra bắt buộc chỉ vì kiểm tra khác đã thành công.

### Xác minh chuỗi tin cậy

Máy chủ cần có trust store được quản lý rõ ràng. Không nên chấp nhận mọi CA có trong một kho tin cậy rộng nếu dịch vụ chỉ cần xác thực một nhóm chủ thể nội bộ. Có thể dùng một miền CA riêng hoặc chính sách giới hạn issuer để giảm phạm vi tin cậy, miễn là việc phân phối và thay đổi trust anchor được quản lý an toàn.

### Xác minh EKU và Key Usage

Chứng chỉ máy khách thường cần EKU phù hợp với `clientAuth` theo chính sách. Nếu EKU không có, cách xử lý phụ thuộc chuẩn, profile và chính sách relying party; không nên tự suy đoán. Key Usage phải cho phép thao tác mật mã mà giao thức yêu cầu, thường liên quan đến chữ ký số trong quá trình chứng minh khóa.

Một chứng chỉ máy chủ có EKU chỉ dành cho `serverAuth` không nên được chấp nhận làm chứng chỉ máy khách nếu chính sách yêu cầu EKU `clientAuth`. Chứng chỉ có chuỗi tin cậy hợp lệ vẫn có thể sai mục đích.

## 7. Ánh xạ định danh sang tài khoản hoặc workload

Sau khi chứng chỉ và bằng chứng khóa được xác minh, máy chủ cần xác định principal nội bộ tương ứng. Đây là bước ánh xạ danh tính, không nên nhầm với xác minh chữ ký.

Các nguồn định danh có thể bao gồm:

- Subject Distinguished Name.
- DNS SAN đối với thiết bị hoặc dịch vụ được quản lý theo tên.
- URI SAN đối với workload hoặc danh tính dịch vụ trong một namespace.
- Email SAN hoặc định danh người dùng theo chính sách.
- Một định danh tổ chức riêng được ghi trong phần mở rộng phù hợp.

Ánh xạ cần bảo đảm:

- Định danh là duy nhất trong phạm vi quản lý.
- Không dựa đơn thuần vào tên hiển thị có thể thay đổi hoặc bị tái sử dụng.
- Có kiểm tra trạng thái tài khoản, thiết bị hoặc workload.
- Không cho phép một định danh quá rộng đại diện cho nhiều chủ thể độc lập nếu không có kiểm soát rõ ràng.
- Có thể truy vết từ principal về chứng chỉ, issuer, số sê-ri và quy trình cấp phát.

Nếu chứng chỉ hợp lệ nhưng không ánh xạ được sang một principal được chấp nhận, máy chủ cần từ chối hoặc chuyển sang quy trình đã xác định. Không nên tạo tài khoản mới hoặc cấp quyền tự động chỉ vì chứng chỉ được CA tin cậy ký.

## 8. Xác thực và phân quyền là hai bước riêng

mTLS xác nhận danh tính ở lớp kết nối. Sau khi xác thực thành công, ứng dụng vẫn phải quyết định principal được phép làm gì.

Ví dụ, hai dịch vụ có thể xác thực mTLS thành công:

- `inventory-api` được phép đọc dữ liệu tồn kho.
- `billing-api` được phép tạo yêu cầu thanh toán nhưng không được truy cập khóa bí mật của dịch vụ khác.
- Một thiết bị được xác thực có thể chỉ được phép gửi dữ liệu telemetry, không được truy cập giao diện quản trị.

Không nên cấp quyền rộng chỉ vì chứng chỉ được phát hành bởi CA nội bộ. Quyền phải dựa trên danh tính đã ánh xạ, tài nguyên, hành động, môi trường và nguyên tắc quyền tối thiểu.

### Liên kết chứng chỉ với phiên và phiên ứng dụng

Một phiên TLS đã xác thực không tự động có nghĩa mọi phiên ứng dụng hoặc kết nối được tái sử dụng đều có cùng chính sách. Hệ thống cần xác định cách gắn principal đã xác thực với phiên ứng dụng, cách xử lý session resumption, thay đổi trạng thái tài khoản và thu hồi chứng chỉ. Khi có thay đổi quan trọng, cần xác định liệu phiên đang mở phải bị kết thúc hoặc xác thực lại hay không.

## 9. Chứng chỉ người dùng, thiết bị và dịch vụ có yêu cầu khác nhau

Chứng chỉ máy khách không phải lúc nào cũng đại diện cho một cá nhân. Chính sách lựa chọn và xác minh cần xét loại chủ thể.

| Loại chủ thể | Định danh thường gặp | Điểm cần xác minh bổ sung |
|---|---|---|
| Người dùng | Subject, email SAN hoặc mã định danh tổ chức | Trạng thái tài khoản, quan hệ nhân sự, quyền sử dụng chứng chỉ và có cần xác nhận người dùng không |
| Thiết bị | Mã tài sản, DNS SAN, định danh thiết bị hoặc URI SAN | Thiết bị có còn được quản lý, chưa bị mất và đáp ứng trạng thái tuân thủ không |
| Dịch vụ/workload | URI SAN hoặc DNS SAN trong namespace quản lý | Workload có thuộc dịch vụ được đăng ký, đúng môi trường và đúng chủ sở hữu không |

Với chứng chỉ người dùng, khóa có thể được bảo vệ bởi phần cứng hoặc kho khóa cá nhân và việc sử dụng có thể cần xác nhận của người dùng. Với thiết bị hoặc dịch vụ, khóa có thể được tạo và giữ trong phần cứng hoặc vùng bảo vệ của workload. Mỗi loại cần quy trình cấp phát, gia hạn, thay thế và thu hồi riêng.

## 10. Quyền riêng tư khi trình chứng chỉ máy khách

Chứng chỉ máy khách có thể tiết lộ tên cá nhân, địa chỉ email, mã thiết bị, tên tổ chức hoặc cấu trúc nội bộ. Máy khách không nên trình chứng chỉ cho mọi máy chủ chỉ vì máy chủ gửi yêu cầu.

Các biện pháp cần xem xét:

- Chỉ trình chứng chỉ khi máy khách đã xác minh danh tính máy chủ và chính sách cho phép.
- Chọn chứng chỉ đúng phạm vi dịch vụ; không gửi chứng chỉ nội bộ cho một máy chủ công khai không liên quan.
- Hạn chế Subject/SAN chứa thông tin cá nhân hoặc dữ liệu nội bộ không cần thiết.
- Không trình nhiều chứng chỉ nếu một chứng chỉ phù hợp đã đủ.
- Với người dùng, cung cấp thông tin rõ ràng và yêu cầu xác nhận khi việc chọn chứng chỉ có ý nghĩa bảo mật.
- Đánh giá việc máy chủ có thể suy luận tổ chức, tài khoản hoặc thiết bị từ issuer và định danh trong chứng chỉ.

Việc máy chủ yêu cầu chứng chỉ không có nghĩa máy khách phải gửi bất kỳ chứng chỉ nào đang có. Máy khách cần áp dụng chính sách lựa chọn và quyền riêng tư trước khi trình.

## 11. Lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| Không có chứng chỉ được chọn | Không có chứng chỉ phù hợp hoặc máy khách không được phép dùng khóa | Dừng hoặc dùng phương thức thay thế được chính sách cho phép |
| Chứng chỉ không được máy chủ chấp nhận | Issuer không nằm trong miền tin cậy, chuỗi thiếu hoặc sai | Kiểm tra trust store, chuỗi và chính sách CA |
| EKU không phù hợp | Chứng chỉ được cấp cho mục đích khác | Dùng chứng chỉ đúng profile; không bỏ qua EKU |
| Chữ ký chứng minh khóa không hợp lệ | Sai khóa, khóa không truy cập được hoặc chữ ký không gắn với phiên | Từ chối bắt tay và điều tra khóa/chứng chỉ |
| Chứng chỉ hết hạn hoặc bị thu hồi | Vòng đời chưa được quản lý hoặc khóa/chủ thể không còn hợp lệ | Cấp lại theo quy trình và xử lý chứng chỉ cũ |
| Định danh không ánh xạ được | SAN/Subject không khớp tài khoản hoặc workload | Từ chối hoặc xử lý qua quy trình đăng ký danh tính |
| Thuật toán không được phép | Khóa hoặc chữ ký không đáp ứng chính sách | Thay khóa/chứng chỉ theo profile hiện hành |
| Không kiểm tra được trạng thái | CRL/OCSP không khả dụng hoặc dữ liệu cũ | Áp dụng chính sách fail-closed/soft-fail đã duyệt |

Thông báo lỗi cho người dùng nên đủ rõ để khắc phục nhưng không tiết lộ chi tiết nội bộ, tên CA riêng hoặc thông tin có thể hỗ trợ dò tìm hệ thống. Nhật ký vận hành có thể lưu mã lỗi chi tiết hơn theo quyền truy cập.

## 12. Kiểm thử triển khai mTLS

Kiểm thử cần bao phủ cả trường hợp thành công và thất bại ở hai phía.

### Trường hợp thành công

- Máy khách trình chứng chỉ được CA tin cậy cấp và đúng mục đích.
- Chuỗi chứng chỉ đầy đủ hoặc có thể xây dựng theo chính sách.
- Chứng chỉ còn hiệu lực và trạng thái thu hồi đáp ứng yêu cầu.
- SAN/Subject ánh xạ được sang đúng principal.
- Máy khách chứng minh được quyền kiểm soát khóa riêng trong phiên.
- Máy chủ cấp đúng quyền ứng dụng sau khi xác thực.

### Trường hợp thất bại

- Không trình chứng chỉ khi mTLS bắt buộc.
- Chứng chỉ do CA không được tin cậy cấp.
- Chứng chỉ sai EKU hoặc Key Usage.
- Chứng chỉ hết hạn, chưa có hiệu lực hoặc bị thu hồi.
- SAN/Subject không đúng hoặc không ánh xạ được.
- Khóa riêng không khả dụng hoặc chữ ký chứng minh khóa không hợp lệ.
- Thuật toán hoặc tham số khóa không đáp ứng chính sách.
- Không lấy được trạng thái thu hồi hoặc dữ liệu trạng thái quá cũ.
- Chứng chỉ máy khách bị trình cho máy chủ không được phép nhận thông tin đó.
- Session resumption hoặc kết nối dài hạn xử lý sai khi danh tính bị vô hiệu hóa.

### Kiểm thử phân quyền sau xác thực

- Một chứng chỉ hợp lệ nhưng không có quyền phải bị từ chối truy cập tài nguyên.
- Hai danh tính khác nhau phải nhận quyền đúng theo chính sách riêng.
- Chứng chỉ của thiết bị không được tự động ánh xạ thành danh tính người dùng.
- Chủ thể bị vô hiệu hóa phải không thể tiếp tục truy cập theo chính sách phiên.
- Nhật ký phải liên kết được danh tính đã xác thực với quyết định truy cập.

## 13. Checklist triển khai và vận hành

### Phía máy chủ

- [ ] Xác định rõ mTLS là bắt buộc, tùy chọn hay áp dụng theo tài nguyên.
- [ ] Trust store chỉ chứa CA phù hợp với nhóm máy khách dự kiến.
- [ ] Chính sách yêu cầu chứng chỉ nêu rõ mục đích, issuer và thuật toán được chấp nhận.
- [ ] Xác minh đầy đủ chuỗi, thời hạn, SAN/Subject, EKU, KU và trạng thái.
- [ ] Kiểm tra bằng chứng kiểm soát khóa riêng gắn với phiên.
- [ ] Ánh xạ danh tính sang principal ổn định và phân quyền riêng.
- [ ] Có quy trình cập nhật trust anchor, thu hồi và vô hiệu hóa phiên khi cần.

### Phía máy khách

- [ ] Chỉ chọn chứng chỉ đúng danh tính, mục đích và môi trường.
- [ ] Không trình chứng chỉ cho máy chủ chưa được xác minh hoặc không thuộc phạm vi.
- [ ] Khóa riêng được bảo vệ và không được gửi qua mạng.
- [ ] Có xử lý rõ khi không có chứng chỉ phù hợp hoặc người dùng từ chối chọn.
- [ ] Có quy trình gia hạn, thay khóa và thu hồi.
- [ ] Hạn chế lộ thông tin định danh không cần thiết.

### Vận hành chung

- [ ] Nhật ký ghi nhận kết quả xác thực, principal và lý do từ chối ở mức phù hợp.
- [ ] Không ghi khóa riêng, mật khẩu hoặc bí mật phiên vào log.
- [ ] Theo dõi chứng chỉ sắp hết hạn và lỗi xác minh tăng bất thường.
- [ ] Có kiểm thử định kỳ cho chứng chỉ sai, bị thu hồi và thuật toán bị cấm.
- [ ] Chính sách tương thích cũ có phạm vi, thời hạn và chủ sở hữu rủi ro.

## 14. Tình huống tự đánh giá

**Tình huống 1: Máy chủ gửi yêu cầu chứng chỉ nhưng máy khách chỉ có chứng chỉ `serverAuth`.** Có nên trình chứng chỉ đó để xác thực máy khách không?

Không nếu chính sách yêu cầu EKU `clientAuth`. Máy khách cần chọn chứng chỉ đúng mục đích hoặc dừng kết nối; máy chủ cũng phải tự kiểm tra EKU.

**Tình huống 2: Máy khách trình chứng chỉ do CA nội bộ tin cậy cấp và chữ ký chứng minh khóa hợp lệ.** Máy chủ có thể cấp quyền quản trị ngay không?

Không. Máy chủ phải ánh xạ định danh sang principal và áp dụng chính sách phân quyền. Xác thực thành công không tự cấp quyền quản trị.

**Tình huống 3: Máy khách có nhiều chứng chỉ hợp lệ cho nhiều dịch vụ.** Có nên gửi tất cả để máy chủ tự chọn không?

Không. Máy khách nên chọn chứng chỉ phù hợp với yêu cầu và đúng phạm vi, tránh tiết lộ thông tin định danh không liên quan.

**Tình huống 4: Chứng chỉ còn hạn nhưng đã bị thu hồi do khóa riêng bị lộ.** Chữ ký chứng minh khóa có thể vẫn hợp lệ về mặt toán học; máy chủ có nên chấp nhận không?

Không. Máy chủ phải kiểm tra trạng thái thu hồi và từ chối chứng chỉ theo chính sách. Chữ ký hợp lệ không làm chứng chỉ đã thu hồi trở lại đáng tin.

**Tình huống 5: Máy chủ không ánh xạ được SAN của chứng chỉ sang một tài khoản hoặc workload.** Có nên tự tạo principal dựa trên tên trong chứng chỉ không?

Không. Việc ánh xạ phải dựa trên quy trình đăng ký và định danh ổn định. Nếu không xác định được principal được chấp nhận, máy chủ cần từ chối hoặc yêu cầu đăng ký theo quy trình.

## 15. Kết luận

Trong mTLS, máy chủ yêu cầu chứng chỉ phía máy khách khi cần xác thực người dùng, thiết bị hoặc dịch vụ ở đầu kết nối. Máy khách cần lựa chọn chứng chỉ đúng danh tính và mục đích, bảo vệ khóa riêng và chứng minh quyền kiểm soát khóa trong phiên. Máy chủ phải tự xác minh chuỗi tin cậy, thời hạn, định danh, EKU, Key Usage, thuật toán, trạng thái thu hồi và chữ ký gắn với phiên.

Sau xác thực, hệ thống cần ánh xạ danh tính sang principal và thực hiện phân quyền riêng. Thiết kế tốt cũng giới hạn chứng chỉ được trình, bảo vệ quyền riêng tư, xử lý rõ trường hợp không có chứng chỉ phù hợp và kiểm thử cả lỗi xác thực lẫn lỗi phân quyền. Khi hai phía thực hiện đúng trách nhiệm, mTLS tạo ra bằng chứng danh tính hai chiều có thể kiểm tra và quản lý xuyên suốt vòng đời chứng chỉ.
