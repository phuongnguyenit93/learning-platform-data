# Khôi phục truy cập quản trị qua quy trình được kiểm soát

Mất quyền quản trị Keycloak là sự cố của mặt phẳng điều khiển danh tính: tổ chức có thể vẫn đăng nhập ứng dụng bình thường nhưng không thể sửa cấu hình, khóa tài khoản hoặc xử lý một sự cố khác. Khôi phục quyền quản trị vì vậy phải đồng thời đáp ứng hai mục tiêu: lấy lại khả năng điều hành và chứng minh người nhận quyền là người được phép. Một lần đăng nhập thành công bằng tài khoản quyền cao chưa đủ để kết luận đã khôi phục an toàn.

Bài học này trình bày quy trình cho nền tảng quản lý danh tính tập trung, áp dụng cho Admin Console, Admin REST API, tài khoản quản trị trong realm, tài khoản ở `master`, MFA và nhà cung cấp danh tính bên ngoài. Quy trình độc lập với ngôn ngữ lập trình của ứng dụng sử dụng Keycloak.

## 1. Hiểu đúng loại truy cập đang bị mất

Cần phân biệt bốn vấn đề thường có biểu hiện gần giống nhau:

| Hiện tượng | Nhóm nguyên nhân cần kiểm tra | Hướng xử lý ban đầu |
|---|---|---|
| Không tải được trang quản trị, lỗi DNS, TLS hoặc proxy | Đường truy cập, chứng chỉ, cân bằng tải, cấu hình hostname | Sửa đường quản trị được phê duyệt; chưa thay đổi danh tính hoặc role |
| Đăng nhập thất bại trước khi có phiên | Mất MFA, tài khoản bị vô hiệu hóa, khóa chống brute force, lỗi IdP hoặc federation | Xác minh trạng thái tài khoản và nguyên nhân xác thực |
| Đăng nhập được nhưng thao tác bị từ chối | Role, group mapping, fine-grained admin permissions hoặc nhầm realm | Kiểm tra quyền hiệu lực trong đúng phạm vi |
| Không còn bất kỳ danh tính quản trị hợp lệ nào | Xóa nhầm quản trị viên, thay đổi quyền diện rộng, mất thông tin truy cập dự phòng | Kích hoạt quy trình khôi phục đặc quyền |

Một lỗi `403` không phải bằng chứng cần đặt lại mật khẩu. Một vòng lặp chuyển hướng tới IdP không có nghĩa cơ sở dữ liệu đã mất tài khoản. Việc tạo ngay một quản trị viên mới có thể che lấp lỗi thực và tạo thêm đường truy cập khó kiểm soát.

Cũng phải xác định phạm vi bị ảnh hưởng:

- Một người mất thiết bị MFA nhưng đồng nghiệp vẫn quản trị được.
- Một tenant mất quyền quản trị realm riêng.
- Tất cả quản trị viên phụ thuộc cùng IdP hoặc cùng dịch vụ federation đang lỗi.
- Quyền quản trị toàn hệ thống từ `master` không còn khả dụng.
- Có dấu hiệu kẻ tấn công đã thay đổi danh tính quản trị.

Sự cố ở một realm không mặc nhiên cho phép cấp quyền toàn hệ thống. `master` có ý nghĩa đặc biệt trong quản trị Keycloak; quyền cấp tại đây phải được xem là thay đổi có phạm vi ảnh hưởng rộng.

## 2. Các nguyên tắc không được phá vỡ

### 2.1. Quyền khôi phục phải có nguồn tin cậy độc lập

Nếu chính Keycloak đang mất khả năng xác thực quản trị, không thể dùng một phiên đăng nhập vào hệ thống đó làm bằng chứng duy nhất để phê duyệt khôi phục. Tổ chức cần nguồn xác minh khác đã thiết lập trước: danh bạ trực ca, xác minh trực tiếp, kênh liên lạc khẩn cấp hoặc hệ thống quản lý truy cập đặc quyền có miền tin cậy phù hợp.

Một tin nhắn “tôi là quản trị viên, hãy reset MFA” không đủ, kể cả khi tên hiển thị và ảnh đại diện đúng. Kẻ tấn công có thể chiếm hộp thư, thiết bị hoặc tài khoản chat của người đó.

### 2.2. Quyền tạm phải có chủ sở hữu và thời điểm thu hồi

Mỗi danh tính được cấp để khôi phục cần gắn với mã sự cố, người nhận quyền, người phê duyệt, phạm vi quyền và hạn sử dụng. Nếu cơ chế được chọn không tự hết hạn, hạn đó phải được thực thi bằng tác vụ có kiểm chứng hoặc bằng bước thu hồi bắt buộc trong runbook.

Đổi tên tài khoản thành `temporary-admin` không làm tài khoản tự hết hạn. Ghi một thời hạn trong ticket cũng không tự thu hồi role, phiên hoặc thông tin xác thực.

### 2.3. Chọn đường khôi phục ít quyền nhất đủ giải quyết nguyên nhân

Ưu tiên dùng quản trị viên còn hoạt động để sửa một tài khoản trước khi dùng tài khoản khẩn cấp. Ưu tiên tài khoản khẩn cấp đã kiểm thử trước khi tạo danh tính đặc quyền mới. Chỉ dùng cơ chế khôi phục ngoại tuyến khi các đường nhẹ hơn không sử dụng được hoặc không còn đáng tin.

Không sửa trực tiếp bảng dữ liệu để gán role hoặc chèn credential. Những thao tác này có thể phá quan hệ dữ liệu, bỏ qua kiểm soát của sản phẩm và làm mất khả năng giải thích thay đổi.

### 2.4. Nếu nghi có xâm nhập, “lấy lại quyền” chưa phải “lấy lại sự tin cậy”

Kẻ tấn công có thể còn giữ phiên, token, client secret, quyền trong group hoặc danh tính quản trị thứ hai. Quy trình phải kiểm tra các đường tồn tại đó. Chỉ đổi mật khẩu của quản trị viên bị mất quyền không chứng minh đã loại bỏ kẻ tấn công.

## 3. Chuẩn bị trước sự cố

Một quy trình có kiểm soát cần được xây dựng khi hệ thống còn hoạt động tốt.

### 3.1. Bố trí vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Chỉ huy sự cố | Xác định phạm vi, mức ưu tiên và điều kiện chuyển sang đường khôi phục mạnh hơn |
| Người xác minh và phê duyệt | Xác nhận danh tính người nhận quyền, căn cứ nghiệp vụ và thời hạn |
| Người vận hành | Thực hiện các bước kỹ thuật đã được phê duyệt |
| Người kiểm tra | Đối chiếu kết quả, phạm vi quyền và việc thu hồi quyền tạm |

Một người có thể kiêm nhiệm trong tổ chức nhỏ, nhưng thao tác tạo hoặc sử dụng quản trị viên quyền cao nên có kiểm tra độc lập. Cơ chế trực khẩn cấp cần quy định rõ khi nào được tiến hành trước và ai phải rà soát sau; không để người xử lý tự sáng tạo ngoại lệ trong lúc sự cố.

### 3.2. Thiết kế tài khoản khẩn cấp

Tài khoản break-glass là danh tính dự phòng dùng khi luồng quản trị thông thường không khả dụng. Một thiết kế phù hợp thường có các thuộc tính:

- Không phụ thuộc duy nhất vào IdP hoặc user federation đang bảo vệ đăng nhập hằng ngày.
- Có thông tin xác thực riêng, đủ mạnh và được giữ trong kho bí mật với kiểm soát truy xuất.
- Có MFA nếu luồng và loại tài khoản hỗ trợ; vật liệu khôi phục được bảo quản độc lập với thiết bị thường dùng.
- Chỉ truy cập qua đường mạng quản trị được cho phép.
- Mỗi lần sử dụng đều tạo cảnh báo và liên kết được với một sự cố hoặc buổi diễn tập.
- Được kiểm thử định kỳ, kể cả việc người trực có lấy được thông tin xác thực khi SSO hoặc kho phụ thuộc gặp lỗi.

Không nên tạo một tài khoản cục bộ “để phòng” rồi để mật khẩu trong tài liệu dùng chung. Tài khoản dự phòng luôn hoạt động nhưng không được theo dõi có thể trở thành đường chiếm quyền thuận tiện nhất.

Nếu tổ chức chọn danh tính dịch vụ cho một phần quy trình, cần xác định rõ cách xác thực và bảo quản khóa hoặc secret của nó. MFA dành cho người dùng không tự áp dụng cho luồng client authentication. Danh tính dịch vụ cũng phải có giới hạn quyền, thời hạn và cơ chế kiểm toán tương ứng.

### 3.3. Chuẩn bị runbook theo phiên bản triển khai

Runbook cần ghi rõ:

- Phiên bản, bản phân phối và cách triển khai Keycloak hiện tại.
- Các realm, cụm và miền cơ sở dữ liệu liên quan.
- Nơi lấy công cụ quản trị và tài liệu vận hành đã xác nhận tương thích.
- Đường quản trị qua VPN, bastion hoặc ingress nội bộ.
- Cách dừng và khởi động đủ các nút nếu phải sử dụng phương án ngoại tuyến.
- Cách kiểm tra database, schema, cấu hình mã hóa và bí mật kết nối của thao tác khôi phục.
- Cách xác thực sau sửa đổi, thu hồi thông tin truy cập tạm và lưu bằng chứng.

Các tùy chọn bootstrap và cách tạo quản trị viên khôi phục thay đổi theo phiên bản. Runbook phải ghi đúng lệnh đã diễn tập cho bản đang chạy. Không lấy một ví dụ lệnh trên mạng rồi chạy vào production mà chưa kiểm tra điều kiện áp dụng.

## 4. Luồng quyết định tổng quát

```mermaid
flowchart TD
    A[Phát hiện mất truy cập quản trị] --> B[Xác minh người yêu cầu và mở hồ sơ sự cố]
    B --> C{Đường mạng hoặc dịch vụ lỗi?}
    C -->|Có| D[Sửa hạ tầng theo phạm vi được phép]
    C -->|Không| E{Còn quản trị viên hợp lệ?}
    D --> E
    E -->|Có| F[Khôi phục tài khoản hoặc quyền trong phạm vi cần thiết]
    E -->|Không| G{Break-glass sử dụng được và còn đáng tin?}
    G -->|Có| H[Kích hoạt truy cập khẩn cấp có giám sát]
    G -->|Không| I[Phê duyệt phương án khôi phục theo phiên bản]
    I --> J[Thực hiện quy trình ngoại tuyến nếu cơ chế yêu cầu]
    F --> K[Xác minh quyền và hoạt động hệ thống]
    H --> K
    J --> K
    K --> L[Thu hồi quyền tạm, xử lý phiên và lưu bằng chứng]
    L --> M[Kiểm tra độc lập và đóng sự cố]
```

Dấu hiệu xâm nhập là điều kiện tăng cường xác minh và khoanh vùng ở bất kỳ bước nào. Không cần chờ khôi phục xong mới bắt đầu bảo toàn log hoặc xác định các thay đổi đáng ngờ.

## 5. Giai đoạn 1: Tiếp nhận, xác minh và khoanh vùng

### 5.1. Tạo hồ sơ trước khi thay đổi quyền

Hồ sơ tối thiểu cần có mã sự cố, thời gian và múi giờ, người yêu cầu, realm bị ảnh hưởng, biểu hiện lỗi, thời điểm đăng nhập thành công gần nhất và tác động nghiệp vụ. Sau đó ghi người xác minh, căn cứ xác minh, người phê duyệt, phương án dự kiến và giới hạn quyền.

Không ghi mật khẩu, OTP, recovery code, private key hoặc token vào hồ sơ. Nếu cần lưu phản hồi lỗi, phải loại bỏ cookie, header `Authorization`, authorization code và các tham số nhạy cảm.

### 5.2. Xác minh danh tính qua kênh đã thiết lập

Ví dụ, người trực gọi lại số liên hệ trong danh bạ được quản lý, đối chiếu ca trực và xác nhận yêu cầu với người có thẩm quyền. Không lấy số điện thoại mới trong chính tin nhắn yêu cầu làm căn cứ gọi lại duy nhất.

Đối với yêu cầu reset MFA, cần phân biệt người dùng thực sự mất thiết bị với người đang bị ép phê duyệt hoặc tài khoản vừa bị chiếm. Các dấu hiệu như đổi thiết bị, nguồn truy cập lạ và thay đổi mật khẩu ngay trước đó cần được xem xét trong quyết định khôi phục.

### 5.3. Kiểm tra đường quản trị

Kiểm tra DNS, chứng chỉ, proxy, URL công khai được cấu hình và khả năng kết nối tới cụm qua đường nội bộ được phép. Nếu lỗi nằm ở một luật ingress, sửa luật đó theo phạm vi cần thiết.

Không mở Admin Console ra Internet để “thử nhanh”, không tắt kiểm tra TLS và không coi việc bỏ kiểm soát hostname là cách khôi phục danh tính. Cũng không mặc định cổng management phục vụ health hoặc metrics là cổng đăng nhập Admin Console; phải dùng endpoint quản trị thực tế của triển khai.

### 5.4. Bảo toàn bằng chứng sớm

Thu thập khoảng thời gian liên quan từ log reverse proxy, log máy chủ, sự kiện đăng nhập và admin events nếu đã bật. Lưu thêm nhật ký truy xuất kho bí mật, bastion và thao tác orchestration khi dùng các thành phần đó.

Sự kiện chưa được bật hoặc đã hết thời gian lưu không thể được tái tạo chỉ bằng cách bật logging sau sự cố. Cần ghi rõ khoảng trống bằng chứng thay vì kết luận “không có thay đổi trái phép” từ dữ liệu không đầy đủ.

## 6. Giai đoạn 2: Khôi phục bằng quản trị viên còn hợp lệ

Đây thường là phương án có tác động nhỏ nhất. Người thực hiện phải có quyền cho đúng đối tượng và đúng realm.

### 6.1. Khi mất hoặc thay đổi MFA

Sau khi xác minh danh tính, người có quyền quản trị xử lý credential bị mất theo cơ chế được hỗ trợ và yêu cầu đăng ký lại yếu tố xác thực phù hợp. Nếu credential có khả năng đã bị đánh cắp, phải coi đây là tình huống thu hồi thông tin xác thực bị lộ, không chỉ là hỗ trợ người dùng.

Trước khi yêu cầu người dùng đăng ký lại, kiểm tra luồng đăng nhập và required action. Nếu cấu hình vẫn bắt buộc yếu tố mà người dùng vừa mất trước khi có thể vào bước đăng ký, việc xóa credential đơn thuần có thể không khôi phục được truy cập.

Đường vào tạm thời phải được thiết kế trong runbook, giới hạn vào đúng người dùng và thời gian. Sau đó xác nhận yếu tố mới đã hoạt động và yếu tố cũ không còn được chấp nhận. Không vô hiệu hóa MFA cho toàn realm để sửa một tài khoản.

### 6.2. Khi mất role hoặc group mapping

Đối chiếu quyền hiệu lực với cấu hình chuẩn và lịch sử thay đổi. Xem cả quyền cấp trực tiếp, quyền từ group, composite role và fine-grained admin permissions nếu triển khai sử dụng.

Trong realm thông thường, các quyền quản trị thường liên quan tới client `realm-management`, nhưng quyền cần thiết phụ thuộc thao tác và mô hình phân quyền. Không giả định tạo một realm role tên `admin` bất kỳ sẽ cấp quyền quản trị. Với quản trị qua `master`, phải đánh giá đúng quyền và phạm vi quản trị liên realm.

Chỉ khôi phục quyền tối thiểu cần thiết. Nếu người dùng cần quản lý một nhóm tài khoản, không tự động cấp quyền quản trị toàn realm để giải quyết nhanh. Ghi lại trạng thái trước và sau dưới dạng mô tả hoặc bản xuất đã lọc bí mật.

### 6.3. Khi bị khóa bởi cơ chế chống brute force

Kiểm tra nguyên nhân khóa trước khi gỡ. Nếu vẫn có đăng nhập thất bại từ nguồn đáng ngờ, việc gỡ khóa liên tục có thể chỉ tạo thêm cơ hội cho kẻ tấn công.

Xử lý nguồn tấn công hoặc credential cũ đang bị một tác vụ sử dụng, rồi mới gỡ khóa theo chính sách. Giữ cơ chế bảo vệ của realm hoạt động; không tắt chống brute force toàn cục để mở khóa một tài khoản.

### 6.4. Khi IdP hoặc federation lỗi

Xác định đây là lỗi kết nối, lỗi ánh xạ, thay đổi trust hay mất tài khoản tại nguồn. Quản trị viên còn hoạt động có thể sửa cấu hình tích hợp trong phạm vi được phê duyệt. Nếu dùng break-glass cục bộ để vào hệ thống, không chuyển tất cả người dùng liên kết thành tài khoản cục bộ hoặc tự động cấp mật khẩu mới diện rộng.

Sau khi IdP hoạt động lại, phải thử luồng thông thường. Khả năng đăng nhập bằng tài khoản khẩn cấp không chứng minh đăng nhập của người dùng doanh nghiệp đã được phục hồi.

## 7. Giai đoạn 3: Kích hoạt break-glass

Khi không còn quản trị viên thông thường sử dụng được, chỉ huy sự cố quyết định kích hoạt đường khẩn cấp theo điều kiện đã quy định.

Trình tự thực hiện:

1. Xác nhận lại phạm vi cần quản trị, người vận hành và thời điểm phải kết thúc.
2. Phê duyệt việc lấy thông tin xác thực hoặc kích hoạt danh tính từ kho bảo quản.
3. Truy cập qua máy và đường mạng quản trị được tin cậy; ghi nhận thao tác theo chính sách.
4. Đăng nhập bằng tài khoản khẩn cấp và đối chiếu đúng cụm, đúng realm trước khi thay đổi.
5. Sửa nguyên nhân gốc hoặc tạo lại đường quản trị thường lệ theo quyền tối thiểu.
6. Kiểm thử quản trị thường lệ bằng một phiên mới.
7. Kết thúc phiên khẩn cấp, thu hồi hoặc luân chuyển thông tin xác thực đã được sử dụng theo thiết kế của tổ chức.
8. Kiểm tra độc lập trạng thái cuối và cảnh báo sử dụng break-glass.

Nếu mật khẩu break-glass đã được tiết lộ cho nhiều người trong quá trình xử lý, cần luân chuyển trước khi đóng sự cố. Phải cập nhật kho bí mật và kiểm thử khả năng sử dụng theo quy trình để tránh tạo ra một tài khoản dự phòng không ai còn biết mật khẩu đúng.

Tài khoản dùng chung khiến việc quy trách nhiệm khó hơn. Khi không thể tránh dùng chung, nhật ký lấy bí mật, phiên bastion và hồ sơ người vận hành phải giúp nối được tài khoản kỹ thuật với người thực hiện thực tế.

## 8. Giai đoạn 4: Không còn đường quản trị tin cậy

Đây là nhánh có rủi ro và tác động vận hành lớn nhất. Cần dùng cơ chế khôi phục được hỗ trợ cho phiên bản Keycloak đang triển khai.

### 8.1. Phân biệt bootstrap ban đầu và khôi phục hệ thống đã tồn tại

Thông tin tạo quản trị viên ở lần khởi tạo đầu tiên không mặc nhiên tạo thêm quản trị viên trong một cài đặt đã có `master`. Việc thêm biến môi trường bootstrap rồi khởi động lại cụm không phải phương án khôi phục phổ quát.

Các phiên bản có thể cung cấp cơ chế tạo quản trị viên khôi phục tạm thời bằng công cụ chuyên dụng. Một số phiên bản cũ có cơ chế và giới hạn khác. Người vận hành phải đối chiếu runbook với phiên bản hiện tại trước khi chọn thao tác. Bài học này không cung cấp một lệnh chung vì lệnh sai ngữ cảnh có thể chạy nhầm cơ sở dữ liệu hoặc không đáp ứng điều kiện của cụm.

### 8.2. Chuẩn bị thao tác ngoại tuyến

Nếu cơ chế được chọn yêu cầu các nút Keycloak dừng, phải dừng toàn bộ nút liên quan trước khi chạy, kể cả replica ở địa điểm khác dùng chung cơ sở dữ liệu. Đồng thời kiểm soát autoscaling, tự phục hồi và tác vụ rollout để không có nút tự bật lại giữa chừng.

Cần làm rõ tác động: thao tác ngoại tuyến có thể làm gián đoạn cả xác thực và cấp token. Các ứng dụng có thể còn chấp nhận token đã cấp tùy cách xác minh, nhưng điều đó không bảo đảm hoạt động đăng nhập, refresh hoặc logout vẫn bình thường.

Trước thay đổi, xác nhận:

- Đã có phê duyệt gián đoạn và thông báo theo quy trình sự cố.
- Bản sao lưu và phương án quay lui phù hợp với mô hình cơ sở dữ liệu, khóa và phiên bản.
- Công cụ khôi phục sử dụng đúng phiên bản, cấu hình và database đích.
- Tên danh tính tạm rõ ràng, không trùng với danh tính hiện có.
- Secret được đưa vào bằng cơ chế bảo mật đã hỗ trợ, không lưu trong lịch sử shell hoặc log pipeline.
- Các ghi nhận ngoài Keycloak như ticket, bastion và orchestration vẫn hoạt động.

Không thử thao tác trên một cấu hình mặc định rồi suy ra đã sửa production. Một công cụ khởi chạy với sai cấu hình có thể kết nối sang database khác và tạo cảm giác khôi phục thành công.

### 8.3. Tạo danh tính tạm và trở lại vận hành

Thực hiện đúng cơ chế khôi phục đã được xác nhận, sau đó khởi động lại cụm theo runbook. Kiểm tra cụm trỏ đúng database, các nút đạt trạng thái sẵn sàng và đường quản trị được kiểm soát hoạt động.

Dùng danh tính tạm để sửa nguyên nhân gây mất quản trị và thiết lập lại danh tính quản trị thường lệ. Không biến danh tính khôi phục thành tài khoản cá nhân lâu dài bằng cách đổi tên rồi giữ nguyên quyền cao.

Nếu phiên bản cung cấp tài khoản khôi phục tạm có giới hạn chức năng hoặc cảnh báo riêng, phải giữ nguyên những giới hạn đó và hoàn tất mục đích khôi phục. Không coi chữ “tạm” là bảo đảm tài khoản hoặc credential sẽ tự biến mất; xác nhận cơ chế hết hạn thực tế và thực hiện thu hồi theo runbook.

### 8.4. Khi nào cân nhắc phục hồi từ bản sao lưu

Phục hồi toàn bộ database là biện pháp cho tình huống dữ liệu hoặc cấu hình bị hỏng nghiêm trọng, không phải lựa chọn đầu tiên khi chỉ mất một tài khoản quản trị.

Khôi phục bản sao cũ có thể đưa trở lại mật khẩu, role, client secret, phiên hoặc cấu hình đã bị thu hồi sau thời điểm sao lưu. Nó cũng có thể làm mất thay đổi hợp lệ của nhiều tenant. Quyết định cần đánh giá điểm phục hồi, thời gian gián đoạn, trạng thái khóa và kế hoạch đối soát dữ liệu sau phục hồi.

Không sửa thủ công hash mật khẩu hoặc chèn quyền vào database để tránh bước phê duyệt. Nếu không có phương án được hỗ trợ đã xác nhận cho phiên bản đang chạy, cần dùng kênh hỗ trợ sản phẩm hoặc quy trình phục hồi đã được tổ chức phê duyệt.

## 9. Xác minh kết quả bằng quyền hiệu lực

Thử đăng nhập Admin Console thành công chỉ chứng minh một phần của kết quả. Cần dùng phiên mới và kiểm tra cả khả năng được phép lẫn giới hạn phải giữ.

| Kiểm tra | Kết quả cần đạt |
|---|---|
| Đăng nhập bằng quản trị viên thường lệ | Thành công với đúng MFA và nguồn danh tính dự kiến |
| Thao tác quản trị đã được phê duyệt | Hoạt động trong đúng realm và đúng loại tài nguyên |
| Thao tác vượt phạm vi | Bị từ chối; không có quyền thừa do role hoặc group mapping |
| Truy cập tenant khác | Không được mở rộng ngoài thiết kế |
| Đăng nhập và refresh của ứng dụng đại diện | Hoạt động theo mức ảnh hưởng đã công bố |
| Tài khoản hoặc credential tạm | Đã bị thu hồi sau khi hoàn tất |
| Đường truy cập khẩn cấp | Trở lại trạng thái bảo quản và giám sát đã thiết kế |
| Nhật ký và hồ sơ | Nối được người thực hiện, thay đổi, thời gian và người kiểm tra |

Nên dùng tài khoản hoặc tài nguyên thử đã được cho phép để xác minh thao tác, tránh tạo thay đổi thật không cần thiết trên người dùng. Nếu phải dùng thao tác có ghi dữ liệu, ghi rõ cách hoàn nguyên và kiểm tra sau hoàn nguyên.

Trong trường hợp nghi bị xâm nhập, mở rộng kiểm tra sang quản trị viên mới, service account, client role, group membership, thay đổi MFA, cấu hình IdP và các thay đổi liên quan đến khả năng cấp hoặc sử dụng token. Phạm vi điều tra tùy bằng chứng; không mặc định chỉ tài khoản báo lỗi bị ảnh hưởng.

## 10. Thu hồi quyền tạm và xử lý phiên

Thu hồi có nhiều lớp, mỗi lớp giải quyết một dạng tồn tại khác nhau:

1. Thu hồi role hoặc group membership cấp trong sự cố.
2. Vô hiệu hóa hoặc xóa danh tính tạm theo cơ chế và chính sách áp dụng.
3. Kết thúc phiên quản trị, phiên của tài khoản bị ảnh hưởng và offline session nếu thuộc phạm vi cần xử lý.
4. Luân chuyển mật khẩu, client secret, khóa hoặc recovery code đã có khả năng lộ.
5. Thu hồi quyền truy cập kho bí mật và đường mạng mở tạm.
6. Xác minh lại bằng một lần yêu cầu mới sau thu hồi.

Cần phân biệt phiên ở Keycloak, phiên riêng của ứng dụng, refresh token và access token. Đăng xuất ở Keycloak không bảo đảm mọi ứng dụng đã kết thúc phiên cục bộ. Một access token dạng JWT được ứng dụng kiểm tra chữ ký cục bộ có thể còn được chấp nhận đến khi hết hạn, tùy cơ chế kiểm tra trạng thái và chính sách của ứng dụng.

Vì vậy, không tuyên bố “mọi token đã mất hiệu lực ngay” chỉ vì đã xóa tài khoản tạm hoặc kết thúc phiên. Phải xác định cửa sổ token còn hiệu lực, khả năng logout hoặc kiểm tra trạng thái của từng ứng dụng liên quan và biện pháp khoanh vùng bổ sung khi cần.

Tương tự, thu hồi quyền quản trị không đồng nghĩa vô hiệu hóa được bí mật mà người có quyền đó đã đọc trước đó. Nếu có bằng chứng hoặc khả năng hợp lý rằng client secret đã bị lộ, cần xử lý vòng đời bí mật riêng.

## 11. Ví dụ: SSO lỗi khiến nhóm quản trị không vào được

Một tổ chức có nhiều tenant. Quản trị viên thường lệ đăng nhập qua IdP doanh nghiệp. Sau khi thay chứng chỉ ở IdP, toàn bộ nhóm quản trị bị lỗi đăng nhập, trong khi một số ứng dụng vẫn chấp nhận access token đã cấp. Không có bằng chứng database bị hỏng.

Cách xử lý có kiểm soát:

1. Mở sự cố, xác nhận lỗi bắt đầu sau thay đổi IdP và kiểm tra đường mạng quản trị vẫn hoạt động.
2. Xác minh người trực qua danh bạ độc lập; người có thẩm quyền phê duyệt sử dụng break-glass.
3. Lấy credential từ kho được kiểm soát, đăng nhập qua đường quản trị nội bộ bằng tài khoản không phụ thuộc IdP đó.
4. Kiểm tra và sửa phần tích hợp liên quan trong phạm vi được duyệt, hoặc hoàn nguyên thay đổi IdP qua nhóm chịu trách nhiệm.
5. Kiểm thử đăng nhập quản trị thông thường bằng phiên mới; kiểm tra ít nhất một ứng dụng đại diện theo luồng bị ảnh hưởng.
6. Kết thúc truy cập khẩn cấp, xử lý thông tin xác thực đã được sử dụng và lưu bằng chứng.
7. Rà soát vì sao kiểm thử thay đổi chứng chỉ chưa phát hiện tác động tới quản trị.

Trong tình huống này, tạo quản trị viên toàn hệ thống mới hoặc phục hồi database không giải quyết đúng nguyên nhân. Đường dự phòng giúp sửa tích hợp mà vẫn giữ được phạm vi và lịch sử thay đổi.

## 12. Mẫu hồ sơ và cổng kiểm soát

Mẫu dưới đây là dữ liệu vận hành minh họa, không phải cấu hình để import vào Keycloak:

```yaml
incident_id: IAM-2026-042
scope:
  environment: production
  realm: tenant-a
  required_action: restore_realm_administration
identity_verification:
  requester: operator-17
  verifier: duty-manager-03
  method: approved_callback_and_roster_check
approval:
  approver: incident-commander-02
  recovery_path: existing_authorized_administrator
  permission_scope: tenant-a_only
  revoke_by: 2026-11-30T11:00:00Z
execution:
  operator: iam-engineer-08
  credential_reference: vault-record-reference-only
  before_state_reference: evidence-reference-01
  after_state_reference: evidence-reference-02
verification:
  fresh_login: pending
  allowed_operation: pending
  out_of_scope_denied: pending
  temporary_access_revoked: pending
closure:
  reviewer: security-reviewer-04
  completed_at: null
```

Các giá trị `pending` phải được cập nhật bằng kết quả thực và bằng chứng phù hợp. Không đóng sự cố khi tài khoản tạm vẫn hoạt động hoặc người kiểm tra chưa xác nhận phạm vi quyền.

Có thể dùng các cổng kiểm soát sau để tránh bỏ bước khi chịu áp lực thời gian:

| Cổng | Điều kiện đi tiếp |
|---|---|
| G1: Cho phép xử lý | Danh tính người yêu cầu và quyền phê duyệt đã được xác minh |
| G2: Cho phép dùng đặc quyền | Phương án, phạm vi, chủ sở hữu và thời hạn đã rõ |
| G3: Xác nhận khôi phục | Quản trị thường lệ hoạt động, quyền hiệu lực phù hợp và ứng dụng liên quan đã được kiểm tra |
| G4: Cho phép đóng | Quyền tạm và bí mật liên quan đã được xử lý; bằng chứng và kiểm tra độc lập hoàn tất |

## 13. Diễn tập và cải tiến sau sự cố

Các buổi diễn tập nên bao phủ mất thiết bị MFA, mất quyền do group mapping, IdP không khả dụng và tình huống không còn quản trị viên hoạt động. Nhánh ngoại tuyến cần được thử trên môi trường đại diện với cùng phiên bản và mô hình cấu hình; không thử lần đầu trên production trong lúc khẩn cấp.

Đo thời gian khôi phục theo từng giai đoạn: xác minh người yêu cầu, lấy phê duyệt, có đường quản trị hợp lệ, phục hồi luồng thông thường và thu hồi hết quyền tạm. Nếu chỉ đo tới thời điểm đăng nhập được, nhóm có thể bỏ sót nhiều giờ đặc quyền dư thừa sau đó.

Sau mỗi lần dùng break-glass, cần trả lời: nguyên nhân mất truy cập là gì, người nào có thể tạo cùng sự cố, kiểm soát nào phát hiện được việc sử dụng, quyền tạm có thực sự bị thu hồi không và runbook có chạy được khi các dịch vụ phụ thuộc đồng thời gặp lỗi không.

Một quy trình hoàn chỉnh kết thúc khi tổ chức có lại quản trị viên thường lệ với quyền phù hợp, các đường khẩn cấp đã được đưa về trạng thái kiểm soát và bằng chứng đủ để người độc lập giải thích toàn bộ quá trình.