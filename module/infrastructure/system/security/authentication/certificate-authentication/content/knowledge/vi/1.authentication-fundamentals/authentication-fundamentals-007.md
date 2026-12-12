# Phân biệt xác thực chủ thể với mã hóa đường truyền và phân quyền truy cập

Trong một hệ thống bảo mật, ba câu hỏi thường bị gộp làm một:

- **Ai đang kết nối?** Đây là câu hỏi về xác thực chủ thể (authentication).
- **Dữ liệu trao đổi có được bảo vệ khi truyền qua mạng không?** Đây là câu hỏi về bảo mật đường truyền, thường bao gồm mã hóa và kiểm tra tính toàn vẹn.
- **Chủ thể đã xác thực được phép làm gì?** Đây là câu hỏi về phân quyền truy cập (authorization).

Ba chức năng có thể phối hợp trong cùng một phiên kết nối, nhưng chúng có mục đích và kết quả khác nhau. Xác thực bằng chứng chỉ số giúp xác minh danh tính gắn với một khóa công khai. Mã hóa đường truyền bảo vệ dữ liệu trong quá trình truyền. Phân quyền quyết định danh tính đó được phép truy cập tài nguyên hoặc thực hiện hành động nào. Một hệ thống an toàn cần thiết kế và kiểm tra riêng cả ba lớp.

## 1. Xác thực chủ thể: xác minh danh tính của bên kết nối

Xác thực là quá trình kiểm tra một chủ thể có đúng là danh tính mà họ khai báo hay không. Chủ thể có thể là người dùng, máy chủ, thiết bị, dịch vụ hoặc một thành phần hệ thống. Kết quả xác thực thường được biểu diễn thành một danh tính hoặc principal để các bước tiếp theo sử dụng.

Với xác thực bằng chứng chỉ số, chứng chỉ khóa công khai (thường là chứng chỉ X.509) liên kết một khóa công khai với thông tin nhận diện chủ thể theo chính sách của tổ chức cấp chứng chỉ. Chứng chỉ thường chứa các thông tin như:

- Chủ thể (Subject) và các tên định danh phù hợp, chẳng hạn Subject Alternative Name (SAN).
- Khóa công khai (public key) tương ứng.
- Tổ chức phát hành (Issuer), số sê-ri và thời hạn hiệu lực.
- Mục đích sử dụng khóa (Key Usage) và mục đích sử dụng mở rộng (Extended Key Usage) nếu có.
- Chữ ký số của tổ chức phát hành để bên kiểm tra có thể xác minh chứng chỉ.

Chứng chỉ là dữ liệu công khai. Bản thân việc gửi một tệp chứng chỉ không chứng minh người gửi đang sở hữu khóa riêng tương ứng. Để xác thực, bên kết nối còn phải chứng minh quyền kiểm soát khóa riêng (private key), thường bằng cách tạo chữ ký số trên một dữ liệu thử thách hoặc dữ liệu bắt tay mà bên kiểm tra có thể xác minh bằng khóa công khai trong chứng chỉ.

Khóa riêng không được gửi cho bên kiểm tra. Nếu chỉ sao chép được chứng chỉ công khai mà không có khóa riêng tương ứng, kẻ khác không thể hoàn tất bước chứng minh quyền kiểm soát khóa trong một giao thức được thiết kế đúng.

### Kiểm tra chứng chỉ gồm những gì?

Một bên xác thực không nên chỉ kiểm tra xem chứng chỉ có chữ ký hợp lệ hay không. Việc xác minh thường cần xem xét toàn bộ chính sách tin cậy:

1. **Chuỗi tin cậy:** chữ ký của chứng chỉ có thể được lần ngược qua các chứng chỉ trung gian đến một CA gốc được cấu hình tin cậy hay không.
2. **Thời hạn:** thời điểm hiện tại có nằm trong khoảng `Not Before` và `Not After` hay không.
3. **Danh tính:** tên trong chứng chỉ có khớp với máy chủ hoặc chủ thể mà bên xác thực mong muốn kết nối hay không. Với tên máy chủ, cần kiểm tra tên DNS/IP phù hợp theo quy tắc của giao thức; không chỉ dựa vào việc chứng chỉ được một CA tin cậy ký.
4. **Mục đích sử dụng:** chứng chỉ có được phép dùng cho mục đích xác thực đang thực hiện hay không, căn cứ vào Key Usage, Extended Key Usage và chính sách áp dụng.
5. **Trạng thái thu hồi:** chứng chỉ có bị thu hồi trước ngày hết hạn hay không, theo cơ chế và chính sách kiểm tra như CRL hoặc OCSP khi được sử dụng.
6. **Chính sách tin cậy:** CA, loại chứng chỉ, thuật toán và độ dài khóa có đáp ứng yêu cầu an toàn của hệ thống hay không.

Xác minh chuỗi chứng chỉ trả lời câu hỏi liệu chứng chỉ có được phát hành dưới một gốc tin cậy hay không. Kiểm tra tên và mục đích sử dụng trả lời liệu chứng chỉ đó có phù hợp với đúng peer và đúng vai trò đang kết nối hay không. Hai bước đều cần thiết.

## 2. Mã hóa đường truyền: bảo vệ dữ liệu trong lúc trao đổi

Mã hóa đường truyền (encryption in transit) nhằm ngăn người không được phép đọc nội dung khi dữ liệu đi qua mạng. Một kênh truyền bảo mật thường còn cung cấp khả năng phát hiện dữ liệu bị sửa đổi trong quá trình truyền (integrity), giúp bên nhận nhận biết thông điệp không còn nguyên vẹn.

TLS là một ví dụ phổ biến về giao thức bảo vệ kênh truyền. Sau quá trình bắt tay, hai bên thiết lập các khóa phiên để bảo vệ dữ liệu trao đổi. Trong cấu hình TLS có xác thực chứng chỉ máy chủ, bên kết nối kiểm tra chứng chỉ và bằng chứng sở hữu khóa riêng của máy chủ trong quá trình bắt tay. Sau đó, dữ liệu ứng dụng được bảo vệ bằng các khóa phiên.

Điều cần phân biệt là **mã hóa và xác thực là hai thuộc tính khác nhau**. Một kết nối có thể mã hóa dữ liệu nhưng danh tính peer vẫn chưa được xác minh theo danh tính mà ứng dụng kỳ vọng. Ví dụ, nếu bỏ qua kiểm tra chứng chỉ hoặc chấp nhận mọi chứng chỉ, kết nối có thể được mã hóa tới một đầu cuối không đáng tin cậy. Khi đó, kẻ trung gian có thể thiết lập hai kết nối mã hóa riêng với hai phía và chuyển tiếp dữ liệu giữa chúng.

Ngược lại, xác thực danh tính ở một tầng không tự động bảo vệ mọi dữ liệu truyền đi. Nếu dữ liệu sau khi xác thực tiếp tục đi qua một kênh không được bảo vệ, nội dung vẫn có thể bị nghe lén hoặc sửa đổi. Cần thiết kế xác thực và bảo vệ kênh truyền cùng nhau.

### Chứng chỉ máy chủ và xác thực hai chiều

Trong một kết nối TLS thông thường có xác thực máy chủ:

- Máy khách xác minh chứng chỉ máy chủ và bằng chứng máy chủ kiểm soát khóa riêng tương ứng.
- Máy chủ được xác thực đối với máy khách theo danh tính và chính sách tin cậy đã cấu hình.
- Hai bên thiết lập khóa phiên để bảo vệ dữ liệu trao đổi.

Trong xác thực TLS hai chiều (mutual TLS, mTLS), máy chủ cũng yêu cầu máy khách cung cấp chứng chỉ và chứng minh quyền kiểm soát khóa riêng tương ứng. Nhờ vậy, cả hai phía có thể xác thực danh tính của nhau. mTLS thường được dùng trong giao tiếp giữa dịch vụ, thiết bị và hệ thống nội bộ.

Xác thực hai chiều vẫn chưa quyết định máy khách được phép gọi mọi API hay máy chủ được phép truy cập mọi tài nguyên của máy khách. Nó chỉ cung cấp danh tính đã được xác thực để chính sách phân quyền sử dụng.

## 3. Phân quyền truy cập: quyết định hành động được phép

Phân quyền (authorization) diễn ra sau khi hệ thống có danh tính đã xác thực, hoặc sau khi hệ thống đánh giá một ngữ cảnh truy cập theo chính sách. Nó trả lời câu hỏi chủ thể được phép làm gì trên tài nguyên nào trong điều kiện nào.

Một quyết định phân quyền có thể dựa trên:

- Danh tính principal đã xác thực.
- Vai trò, nhóm hoặc thuộc tính được gán cho principal.
- Tài nguyên được yêu cầu và hành động cụ thể, ví dụ đọc, tạo, cập nhật hoặc xóa.
- Ngữ cảnh như môi trường, thời điểm, mức độ nhạy cảm hoặc trạng thái thiết bị.
- Chính sách kiểm soát truy cập của tổ chức và ứng dụng.

Ví dụ, một dịch vụ thanh toán có thể xác thực một dịch vụ gọi bằng chứng chỉ máy khách hợp lệ. Danh tính chứng chỉ được ánh xạ tới principal `payment-reporting-service`. Chính sách có thể cho principal này quyền đọc trạng thái giao dịch, nhưng không cho quyền hoàn tiền hoặc thay đổi thông tin tài khoản. Chứng chỉ hợp lệ chứng minh danh tính dịch vụ theo chính sách tin cậy; nó không tự cấp mọi quyền cho dịch vụ đó.

Phân quyền thường được thực hiện ở cổng API, dịch vụ ứng dụng, hệ thống quản lý danh tính hoặc lớp kiểm soát tài nguyên. Việc kiểm tra quyền cần được thực hiện ở nơi có đủ thông tin về principal, tài nguyên và hành động. Không nên xem việc đã thiết lập mTLS là lý do để bỏ qua kiểm tra quyền ở tầng ứng dụng.

## 4. Luồng phối hợp giữa ba chức năng

Một luồng kết nối dịch vụ có thể diễn ra như sau:

1. Dịch vụ A bắt đầu kết nối tới dịch vụ B.
2. B gửi chứng chỉ máy chủ. A kiểm tra chuỗi tin cậy, thời hạn, tên máy chủ, mục đích sử dụng và trạng thái thu hồi theo chính sách.
3. B chứng minh quyền kiểm soát khóa riêng tương ứng với chứng chỉ. Nếu sử dụng mTLS, B cũng yêu cầu A cung cấp chứng chỉ máy khách; A chứng minh quyền kiểm soát khóa riêng, và B xác minh chứng chỉ cùng bằng chứng đó.
4. Hai phía hoàn tất bắt tay và thiết lập khóa phiên. Kênh truyền bảo vệ tính bí mật và tính toàn vẹn của dữ liệu.
5. B ánh xạ danh tính đã xác thực của A thành principal nội bộ.
6. Khi A yêu cầu một thao tác, B kiểm tra chính sách phân quyền cho principal, tài nguyên và hành động đó.
7. B chỉ thực hiện thao tác nếu quyết định phân quyền cho phép; các quyết định và sự kiện bảo mật cần được ghi nhận theo chính sách kiểm toán.

```text
Dịch vụ A                 Kênh bảo mật                  Dịch vụ B
    |                          |                            |
    |---- yêu cầu kết nối ---->|                            |
    |<--- chứng chỉ B ---------|                            |
    | kiểm tra CA, tên, hạn    |                            |
    |---- chứng minh khóa ---->|                            |
    |<=== thiết lập khóa phiên và bảo vệ dữ liệu ==========>|
    |---- yêu cầu hành động được bảo vệ ------------------->|
    |                          |           xác thực principal
    |                          |           kiểm tra quyền
    |<---------------- kết quả cho phép / từ chối ----------|
```

Trong sơ đồ, xác thực chứng chỉ xác minh peer, kênh bảo mật bảo vệ dữ liệu trao đổi, còn phân quyền quyết định yêu cầu cụ thể có được thực hiện hay không. Đây là các bước liên quan nhưng không thay thế lẫn nhau.

## 5. Ví dụ thực tế: một chứng chỉ hợp lệ nhưng yêu cầu vẫn bị từ chối

Giả sử một nền tảng có hai dịch vụ: `inventory-service` quản lý tồn kho và `report-service` tạo báo cáo. Cả hai dịch vụ sử dụng chứng chỉ do CA nội bộ phát hành.

`report-service` kết nối tới `inventory-service` qua mTLS. Chứng chỉ máy khách của `report-service` có chuỗi tin cậy hợp lệ, còn hạn, đúng mục đích xác thực máy khách và bằng chứng khóa riêng hợp lệ. Vì vậy, `inventory-service` xác thực thành công principal tương ứng với `report-service`.

Sau đó, `report-service` gửi yêu cầu xóa một mặt hàng. Chính sách chỉ cho principal này đọc thông tin tồn kho. Kết quả đúng là từ chối yêu cầu xóa, dù kết nối mTLS đã thành công. Nếu `report-service` gửi yêu cầu đọc tồn kho, chính sách có thể cho phép.

Tình huống này cho thấy:

- Chứng chỉ hợp lệ không có nghĩa là mọi hành động đều được phép.
- Kênh truyền được mã hóa không có nghĩa là ứng dụng đã xác minh đúng danh tính nếu bỏ qua kiểm tra chứng chỉ.
- Xác thực thành công không thay thế kiểm tra phân quyền ở từng tài nguyên và hành động.

## 6. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Có chứng chỉ nghĩa là đã xác thực thành công | Cần xác minh chuỗi tin cậy, thời hạn, danh tính, mục đích sử dụng và bằng chứng kiểm soát khóa riêng theo giao thức. |
| Chứng chỉ công khai là bí mật | Chứng chỉ và khóa công khai có thể được chia sẻ; khóa riêng phải được bảo vệ. |
| Kết nối HTTPS nghĩa là ứng dụng đã phân quyền | HTTPS/TLS bảo vệ kênh và có thể xác thực máy chủ; ứng dụng vẫn phải kiểm tra quyền cho từng thao tác. |
| Mã hóa đường truyền chứng minh peer là đúng máy chủ | Cần xác minh chứng chỉ với danh tính đích; nếu bỏ qua xác minh, kênh mã hóa có thể kết thúc ở peer giả mạo. |
| mTLS cho phép hai dịch vụ truy cập mọi chức năng của nhau | mTLS xác thực hai phía; quyền cụ thể vẫn do chính sách phân quyền quyết định. |
| Chứng chỉ còn hạn luôn đáng tin cậy | Chứng chỉ có thể đã bị thu hồi, sai mục đích sử dụng, sai danh tính hoặc không còn đáp ứng chính sách. |
| CA đáng tin cậy có thể cấp quyền cho mọi tài nguyên | CA hỗ trợ thiết lập tin cậy về danh tính theo chính sách phát hành; ứng dụng hoặc hệ thống tài nguyên quyết định quyền. |

## 7. Kiểm tra và vận hành an toàn

Khi thiết kế hoặc rà soát một hệ thống xác thực bằng chứng chỉ, hãy kiểm tra riêng từng lớp.

**Đối với xác thực chủ thể:**

- Chỉ tin cậy các CA và chuỗi chứng chỉ đã được cấu hình rõ ràng.
- Kiểm tra tên peer, thời hạn, mục đích sử dụng và trạng thái thu hồi theo chính sách.
- Xác minh bằng chứng sở hữu khóa riêng; không coi việc nhận được chứng chỉ là đủ.
- Ánh xạ danh tính chứng chỉ sang principal một cách rõ ràng, tránh dựa vào một trường tên không đủ duy nhất.
- Quản lý vòng đời chứng chỉ: cấp phát, phân phối, gia hạn, luân chuyển, thu hồi và xử lý khóa bị lộ.

**Đối với mã hóa đường truyền:**

- Bật giao thức và bộ thuật toán đáp ứng chính sách bảo mật hiện hành.
- Không tắt xác minh chứng chỉ để khắc phục tạm lỗi kết nối.
- Bảo vệ cả các chặng truyền tiếp theo; một chặng TLS không tự bảo vệ dữ liệu sau khi rời khỏi điểm kết thúc TLS.
- Không ghi khóa riêng, bí mật phiên hoặc dữ liệu nhạy cảm vào log.

**Đối với phân quyền:**

- Áp dụng nguyên tắc quyền tối thiểu (least privilege).
- Kiểm tra quyền theo principal, tài nguyên và hành động, thay vì chỉ kiểm tra kết nối đã xác thực.
- Từ chối mặc định khi không có chính sách cho phép rõ ràng.
- Rà soát quyền khi danh tính dịch vụ, vai trò hoặc chứng chỉ được thay đổi.
- Ghi lại quyết định cho phép/từ chối và thông tin cần thiết để kiểm toán, nhưng không ghi bí mật xác thực.

## 8. Các trường hợp cần có trong kiểm thử

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Chứng chỉ hợp lệ, đúng CA, đúng tên và còn hạn | Xác thực chủ thể thành công nếu bằng chứng khóa riêng hợp lệ |
| Chứng chỉ do CA không tin cậy phát hành | Từ chối xác thực |
| Chứng chỉ hết hạn hoặc chưa đến thời điểm hiệu lực | Từ chối theo chính sách kiểm tra thời hạn |
| Tên máy chủ không khớp danh tính trong chứng chỉ | Không chấp nhận peer là máy chủ dự kiến |
| Chứng chỉ không phù hợp mục đích sử dụng | Từ chối dùng chứng chỉ cho mục đích đó |
| Chứng chỉ đã bị thu hồi | Từ chối theo chính sách kiểm tra trạng thái thu hồi |
| Chứng chỉ hợp lệ nhưng không chứng minh được quyền kiểm soát khóa riêng | Xác thực thất bại |
| Kết nối được mã hóa nhưng principal không có quyền đọc tài nguyên | Từ chối yêu cầu ở bước phân quyền |
| Principal có quyền đọc nhưng không có quyền xóa | Cho phép đọc và từ chối xóa |
| Chứng chỉ được gia hạn hoặc luân chuyển | Xác minh hệ thống chấp nhận chứng chỉ mới và xử lý chứng chỉ cũ theo chính sách |

Các kiểm thử nên tách kết quả xác thực, trạng thái kênh truyền và quyết định phân quyền. Ví dụ, một bài kiểm thử xác nhận TLS bắt tay thành công chưa chứng minh principal có quyền đọc dữ liệu. Tương tự, kiểm thử API từ chối một hành động không chứng minh chứng chỉ đã được kiểm tra đúng.

## Ghi nhớ

- Xác thực chủ thể trả lời **ai đang kết nối**; chứng chỉ liên kết danh tính với khóa công khai và giao thức cần xác minh quyền kiểm soát khóa riêng.
- Mã hóa đường truyền bảo vệ **dữ liệu khi truyền**; xác minh chứng chỉ giúp xác định peer đáng tin cậy trong giao thức có xác thực chứng chỉ.
- Phân quyền quyết định **chủ thể được làm gì** trên tài nguyên cụ thể.
- Chứng chỉ hợp lệ và kết nối mTLS thành công không tự cấp quyền truy cập ứng dụng.
- Thiết kế, vận hành và kiểm thử cần tách ba lớp để phát hiện đúng loại lỗi và áp dụng đúng biện pháp bảo vệ.
