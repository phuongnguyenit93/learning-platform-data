# Hướng dẫn đăng ký và giúp người dùng hiểu yêu cầu xác thực

Người dùng được yêu cầu bật xác thực đa yếu tố (MFA), nhưng màn hình chỉ hiện “Quét mã QR để tiếp tục”. Họ không biết **tại sao cần thêm bước**, ứng dụng nào dùng để quét, mã QR có phải bí mật hay không, hoặc phải làm gì khi đổi điện thoại. Sau khi đăng ký, một thông báo “Approve?” bất ngờ xuất hiện; vì chưa được hướng dẫn cách nhận biết yêu cầu hợp lệ, người dùng có thể chấp thuận nhầm. Ở đây, **trải nghiệm không rõ ràng đã trở thành một rủi ro bảo mật**.

Thiết kế MFA tốt phải giúp người dùng **hiểu đúng, làm đúng và có thể tiếp tục sử dụng dịch vụ** trong điều kiện thiết bị, khả năng tiếp cận và hoàn cảnh khác nhau. Mục tiêu không chỉ là tăng tỷ lệ bật MFA mà là tạo một quy trình **đăng ký đúng tài khoản, đúng bộ xác thực, có kiểm chứng, có phương án dự phòng và có hướng dẫn nhận diện yêu cầu đáng ngờ**.

Bài học thuộc chương **Trải nghiệm và khả năng tiếp cận**, trong module tìm hiểu bản chất MFA và các yếu tố liên quan. Đây là kiến thức **an toàn thông tin tổng quát**, không phụ thuộc ngôn ngữ lập trình, nhà cung cấp hoặc một thiết bị cụ thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích MFA cho người mới bằng ngôn ngữ dễ hiểu mà **không hứa hẹn bảo mật tuyệt đối**.
2. Thiết kế hành trình **giới thiệu → lựa chọn → đăng ký → xác minh → dự phòng → hoàn tất** với trạng thái rõ ràng.
3. Viết hướng dẫn ngắn, đúng bản chất cho **passkey/khóa bảo mật, ứng dụng TOTP, push và mã qua kênh liên lạc**.
4. Thiết kế màn hình yêu cầu xác thực hiển thị **tài khoản, dịch vụ, thao tác và ngữ cảnh khởi tạo**, giúp người dùng biết khi nào nên từ chối.
5. Tạo lối đi hợp lệ cho người không có smartphone, không thể dùng sinh trắc, khó nhìn/nghe, khó thao tác hoặc cần công nghệ hỗ trợ.
6. Thiết kế xử lý lỗi, timeout, mất thiết bị và recovery **không hạ cấp bảo mật ngoài chính sách**.
7. Đánh giá chất lượng bằng kiểm thử khả năng tiếp cận, thử nghiệm với người dùng và chỉ số bảo mật-vận hành phù hợp.

## 2. MFA cần được giải thích thế nào?

MFA là quá trình kiểm tra **từ hai nhóm yếu tố xác thực khác nhau trở lên**, thường được phân loại thành:

| Nhóm yếu tố | Cách nói dễ hiểu | Ví dụ |
| --- | --- | --- |
| **Điều bạn biết** | Bí mật chỉ người được phép nên biết | Mật khẩu hoặc PIN dùng làm yếu tố kiến thức trong cơ chế phù hợp |
| **Điều bạn sở hữu/kiểm soát** | Một bộ xác thực hoặc khóa được đăng ký | Khóa bảo mật, authenticator sinh mã, thiết bị có private key |
| **Đặc tính của bạn** | Thuộc tính sinh trắc được cơ chế phù hợp xác minh | Vân tay, khuôn mặt trong quy trình xác minh người dùng |

**Không đếm số màn hình để kết luận có MFA.** Hai mật khẩu là hai bước nhưng vẫn cùng nhóm “điều biết”. Mã gửi tới email không tự chứng minh một yếu tố sở hữu độc lập có mức bảo đảm cao; phải xem thực tế email được bảo vệ và cơ chế xác minh. Với passkey, PIN hoặc sinh trắc có thể dùng **mở quyền sử dụng khóa trên thiết bị**, không có nghĩa dịch vụ nhận bản sao vân tay hay ảnh khuôn mặt.

### 2.1. Mẫu giải thích ngắn ngay trước khi bắt đầu

> **Bảo vệ tài khoản bằng một cách xác minh bổ sung**  
> Sau khi bật, dịch vụ có thể yêu cầu bạn dùng passkey, khóa bảo mật hoặc phương thức xác thực đã đăng ký. Điều này giúp giảm nguy cơ người khác đăng nhập chỉ vì biết mật khẩu của bạn. Bạn sẽ được hướng dẫn thiết lập, thử xác minh và chuẩn bị cách lấy lại quyền truy cập khi mất thiết bị.

Thông điệp nên trả lời ngay ba câu hỏi: **Tại sao cần? Cần chuẩn bị gì? Chuyện gì xảy ra sau khi bật?**

Tránh các câu như “Bật MFA là tài khoản không thể bị hack” hoặc “Chỉ cần quét QR là an toàn tuyệt đối”. MFA giảm rủi ro nhưng vẫn có thể bị phishing, chiếm phiên, lộ seed hoặc bị lợi dụng qua recovery.

## 3. Ba nguyên tắc thiết kế trải nghiệm

1. **Đúng bản chất bảo mật.** Nói rõ người dùng đang đăng ký authenticator hay đang xác minh một yêu cầu đăng nhập, không dùng chung một nút “Xác nhận” cho mọi loại thao tác.
2. **Có lựa chọn phù hợp.** Phương thức được hỗ trợ phải đáp ứng **chính sách bảo đảm của dịch vụ** và hoàn cảnh người dùng; không mặc định ai cũng có điện thoại, camera, SIM hoặc khả năng dùng sinh trắc.
3. **Phản hồi đúng trạng thái.** “Đã quét QR”, “Đã tạo khóa trên thiết bị” và “Dịch vụ đã xác minh, kích hoạt thành công” là **những trạng thái khác nhau**.

Các nguyên tắc về nội dung, giao diện và khả năng tiếp cận **không thay thế kiểm soát phía verifier**. Nếu backend cho phép thêm một khóa không đúng tài khoản, một giao diện đẹp không sửa được lỗi bảo mật ấy.

## 4. Hành trình đăng ký MFA: sáu bước dễ hiểu

~~~text
   1. GIỚI THIỆU
      Lợi ích, tác động, những gì cần chuẩn bị
             |
             v
   2. CHỌN PHƯƠNG THỨC
      Phương thức phù hợp chính sách và người dùng
             |
             v
   3. XÁC MINH QUYỀN ĐĂNG KÝ
      Đúng account/tenant, reauth nếu chính sách cần
             |
             v
   4. THIẾT LẬP AUTHENTICATOR
      QR/ứng dụng/khóa/passkey theo từng phương thức
             |
             v
   5. XÁC MINH THIẾT LẬP THÀNH CÔNG
      Verifier kiểm tra bằng chứng, binding và trạng thái
             |
             v
   6. DỰ PHÒNG VÀ HOÀN TẤT
      Phương án recovery, xác nhận cuối, hướng dẫn sử dụng
~~~

**Nguyên tắc chuyển bước:** mỗi bước nên có **tiêu đề mô tả mục đích, tiến độ, hướng dẫn hành động, cách xử lý lỗi và nút quay lại/hủy khi an toàn**. Chỉ hiển thị “MFA đã bật” sau khi verifier thực sự xác nhận authenticator đã được đăng ký và kích hoạt đúng tài khoản.

### 4.1. Đặt kỳ vọng trước khi yêu cầu hành động

Ví dụ:

> **Bước 1/4 — Chọn cách xác thực**  
> Bạn sẽ thiết lập một phương thức dùng khi đăng nhập hoặc thực hiện thay đổi nhạy cảm. Quá trình cần quyền truy cập vào bộ xác thực bạn chọn. Nếu bạn không có smartphone, hãy xem các lựa chọn khác được tổ chức hỗ trợ.

Không nên ép người dùng đi qua nhiều màn hình cảnh báo dài mới biết mình cần thiết bị gì, hoặc chỉ báo yêu cầu khi họ đã vào bước cuối.

## 5. Đăng ký vào đúng tài khoản và tổ chức

Một người có thể quản lý tài khoản cá nhân, tài khoản công việc và nhiều tenant. Giao diện enrollment phải hiển thị **tài khoản nào sắp được gắn phương thức mới**.

| Thông tin | Mục đích | Lưu ý |
| --- | --- | --- |
| Định danh tài khoản dễ nhận biết | Ngăn đăng ký nhầm tài khoản | Có thể che bớt email nhưng đủ phân biệt |
| Tên dịch vụ/tenant | Ngăn nhầm giữa nhiều tổ chức | Chỉ hiển thị tên đã được dịch vụ xác định đáng tin |
| Loại thao tác | Phân biệt đăng ký đầu tiên, thêm dự phòng, thay yếu tố | Thêm phương thức tạo quyền đăng nhập tương lai |
| Tên/nhãn authenticator | Giúp quản lý sau này | Nhãn người dùng đặt **không chứng minh** danh tính thiết bị |

Mẫu:

> **Thêm một phương thức đăng nhập**  
> Tài khoản: **l***@example.invalid**  
> Tổ chức: **Nhóm làm việc A**  
> Sau khi hoàn tất, phương thức này có thể được dùng để xác thực cho tài khoản trên.

Với việc **thêm hoặc thay authenticator**, dịch vụ thường cần **xác thực lại/step-up** theo mức rủi ro. Người dùng phải được giải thích: “Chúng tôi cần kiểm tra lại vì bạn đang thay đổi cách đăng nhập trong tương lai”, thay vì đưa ra thông báo lỗi mơ hồ.

## 6. Chọn phương thức: an toàn trước, phù hợp người dùng sau

Không nên giới thiệu các phương thức như những nút ngang hàng mà không nói **thiết bị cần có, giới hạn bảo mật và tác động khi mất thiết bị**.

| Phương thức | Giải thích cho người dùng | Chuẩn bị | Điều phải nói rõ |
| --- | --- | --- | --- |
| **Passkey** | Dùng khóa đăng nhập được quản lý bởi thiết bị hoặc trình quản lý passkey | Thiết bị hoặc môi trường hỗ trợ | Có thể xác minh bằng PIN/sinh trắc cục bộ; một số passkey có thể đồng bộ |
| **Khóa bảo mật FIDO2** | Dùng khóa vật lý qua cổng hoặc kết nối được hỗ trợ | Khóa tương thích và khả năng sử dụng với thiết bị | Nên chuẩn bị khóa dự phòng theo chính sách; khóa mất cần được thu hồi |
| **Ứng dụng TOTP** | Ứng dụng tự tạo mã theo thời gian sau khi đăng ký | Thiết bị cài authenticator; cách chuyển seed an toàn | Sau đăng ký thường không cần mạng để sinh mã; mã nhập tay không tự kháng phishing |
| **Phê duyệt push** | Nhận yêu cầu và quyết định chấp thuận/từ chối trong ứng dụng đã đăng ký | Thiết bị/app/kết nối phù hợp | Chỉ chấp thuận khi chính mình vừa khởi tạo yêu cầu và ngữ cảnh khớp |
| **SMS/thoại OTP** | Nhận mã dịch vụ gửi qua số điện thoại | Số đang hoạt động, có khả năng nhận tin/cuộc gọi | Phụ thuộc nhà mạng; rủi ro chuyển SIM/chuyển tiếp, có thể bị hạn chế theo policy |
| **Mã email** | Nhận mã hoặc liên kết tại hộp thư | Quyền truy cập email | Không tự được xem là yếu tố sở hữu độc lập đạt bảo đảm MFA cao |

**Ưu tiên phương thức kháng phishing khi phù hợp rủi ro và khả năng triển khai**, chẳng hạn WebAuthn/FIDO2 được triển khai và xác minh đúng giao thức. Nhưng không nên hứa “khóa bảo mật bảo vệ mọi sự cố”: phiên đã đăng nhập, thiết bị bị chiếm, quy trình khôi phục yếu và sai quyền vẫn cần kiểm soát.

### 6.1. Khi phương thức không thể dùng

Nếu người dùng không có smartphone, không thể dùng camera, không có sóng hoặc không thể thực hiện sinh trắc, giao diện phải đưa ra **lựa chọn được chính sách cho phép** hoặc **đường hỗ trợ đã được quản lý**, không mặc định “hãy mượn điện thoại người khác”.

Phương án thay thế cần **giữ mức bảo đảm mục tiêu**. Chỉ vì một phương thức dễ dùng hơn không có nghĩa có thể hạ yêu cầu an ninh của tài khoản quản trị mà không qua quy trình phê duyệt.

## 7. Hướng dẫn đăng ký passkey và khóa bảo mật

### 7.1. Cách nói rõ ràng cho passkey

> **Tạo passkey cho tài khoản này**  
> Thiết bị hoặc trình quản lý passkey sẽ hướng dẫn bạn tạo khóa. Bạn có thể được yêu cầu dùng PIN, vân tay hoặc khuôn mặt để xác minh trên thiết bị. Dịch vụ dùng bằng chứng mật mã để kiểm tra đăng nhập; thông thường chúng tôi không nhận bản mẫu vân tay hoặc ảnh khuôn mặt thô qua bước xác thực này.

**Điểm UX quan trọng:**

- Giải thích **hộp thoại của hệ điều hành/trình duyệt có thể xuất hiện** và không phải lỗi trang web.
- Khi nhiều lựa chọn xuất hiện (lưu trên thiết bị, trình quản lý, dùng khóa vật lý hoặc dùng thiết bị khác), mô tả khác biệt bằng ngôn ngữ đơn giản thay vì chỉ dùng thuật ngữ kỹ thuật.
- Nếu dùng điện thoại để xác thực cho máy tính, giải thích đó có thể là **xác thực liên thiết bị**, không mặc định passkey đã được chép sang máy tính.
- Sau đăng ký, hiển thị một nhãn dễ nhận ra, ngày đăng ký và hướng dẫn **quản lý/thu hồi** credential.
- Nếu người dùng hủy hộp thoại, giữ trạng thái **chưa hoàn tất**; không báo “Đã đăng ký” chỉ vì phía thiết bị từng hiển thị bước tạo khóa.

### 7.2. Hướng dẫn khóa bảo mật vật lý

> **Dùng khóa bảo mật**  
> Kết nối khóa theo hướng dẫn trên màn hình. Khi được yêu cầu, chạm hoặc xác minh bằng PIN theo cơ chế khóa của bạn. Nếu khóa không được nhận, hãy kiểm tra khả năng tương thích hoặc chọn một phương thức khác được hỗ trợ.

Không mặc định mọi khóa đều có nút chạm, PIN hoặc NFC; chỉ hướng dẫn dựa trên **khả năng thực của authenticator**. Luôn phân biệt **khóa dùng để đăng ký** và **thiết bị đang chạy trình duyệt**.

## 8. Hướng dẫn đăng ký ứng dụng TOTP

Với TOTP, dịch vụ cấp một **bí mật gốc (seed)** cho authenticator; ứng dụng dùng seed và đồng hồ để sinh mã. QR/URI thiết lập chứa thông tin nhạy cảm, không phải ảnh công khai.

### 8.1. Luồng UX phù hợp

1. Hiển thị: “Mở ứng dụng tạo mã xác thực trên thiết bị bạn muốn sử dụng”.
2. Hiển thị **QR thiết lập** cùng lựa chọn **nhập khóa thủ công** qua một kênh bảo vệ thích hợp cho người không thể quét QR.
3. Nhắc ngắn: “Không gửi ảnh QR hoặc khóa thiết lập cho người khác”.
4. Yêu cầu nhập **một mã thử** từ ứng dụng.
5. Verifier kiểm tra mã đúng seed/tài khoản/cửa sổ thời gian và giới hạn thử.
6. Chỉ khi đạt, thông báo **đã đăng ký thành công**; sau đó hướng dẫn phương án dự phòng.

~~~text
Người dùng                 Dịch vụ
    |                          |
    |<--- QR / khóa K ---------|
    |                          |
    | Lưu K vào authenticator |
    |                          |
    |--- Mã thử TOTP(K,t) ---->|
    |                          |
    |                  Kiểm tra và ràng buộc
    |                  vào đúng tài khoản
    |                          |
    |<--- Kết quả đăng ký -----|
~~~

**Quét QR chưa đồng nghĩa đăng ký thành công.** Nếu chưa xác minh mã, giao diện phải thể hiện rõ trạng thái “Chưa hoàn tất”.

### 8.2. Những lỗi UX thường gặp

| Tình huống | Hướng dẫn hữu ích | Tránh |
| --- | --- | --- |
| Điện thoại không quét được QR | Lựa chọn nhập khóa thủ công có bảo vệ | “Bạn bắt buộc phải có camera” |
| Dùng cùng điện thoại để đọc QR | Có phương án thiết lập trực tiếp hoặc thủ công nếu được hỗ trợ | Yêu cầu quét chính màn hình điện thoại của mình mà không có lựa chọn |
| Mã thử bị từ chối | Kiểm tra đúng tài khoản/ứng dụng, thời gian thiết bị và hạn dùng | Đề nghị gửi seed/ảnh QR cho hỗ trợ viên |
| Người dùng nhầm mã giữa nhiều tài khoản | Hiển thị tên dịch vụ/tài khoản trong hướng dẫn | “Nhập mã từ ứng dụng” mà không chỉ rõ |
| Người dùng hủy khi QR đã hiện | Hủy yêu cầu và bảo vệ seed pending | Đánh dấu MFA đã bật dù chưa thử mã |

## 9. Giúp người dùng hiểu yêu cầu xác thực sau đăng ký

**Đăng ký** trả lời “tôi muốn dùng authenticator nào?”; **xác thực** trả lời “tôi có chủ động thực hiện yêu cầu này không?”. Hai bối cảnh cần lời giải thích khác nhau.

Trước khi chấp thuận yêu cầu MFA, người dùng nên biết:

| Câu hỏi cần trả lời | Thông tin nên có |
| --- | --- |
| **Tài khoản nào?** | Tài khoản, dịch vụ, tổ chức/tenant |
| **Đang làm gì?** | Đăng nhập, đổi mật khẩu, thêm authenticator, cấp quyền, duyệt giao dịch... |
| **Yêu cầu từ đâu?** | Thiết bị hoặc ứng dụng khởi tạo, thời gian, tín hiệu nguồn khi có |
| **Tôi có vừa làm việc này?** | Ngôn ngữ nhắc người dùng chỉ phê duyệt yêu cầu tự khởi tạo |
| **Nếu không phải tôi?** | Nút Từ chối, Báo cáo và hướng dẫn kiểm tra an toàn |

**Ví dụ màn hình push phê duyệt:**

~~~text
YÊU CẦU ĐĂNG NHẬP

Dịch vụ:         Cổng làm việc
Tài khoản:       l***@example.invalid
Thao tác:        Đăng nhập
Thiết bị yêu cầu: Trình duyệt trên máy tính
Vị trí theo IP:  Ước lượng, có thể không chính xác
Thời điểm:       09:42

Bạn có vừa bắt đầu đăng nhập này không?

[TỪ CHỐI]       [CHẤP THUẬN]

Không phải bạn? [BÁO CÁO YÊU CẦU LẠ]
~~~

Thông tin **tên trình duyệt, tên máy và vị trí IP** có thể sai hoặc bị giả mạo; không nên khẳng định đó chắc chắn là một thiết bị vật lý cụ thể nếu thiếu bằng chứng đáng tin. Dữ liệu nhạy cảm nên hiện **sau khi mở ứng dụng được bảo vệ**, không đưa đầy đủ ra màn hình khóa.

### 9.1. Khi người dùng không khởi tạo yêu cầu

Mẫu hướng dẫn ngắn:

> **Không phải bạn? Đừng chấp thuận.** Hãy chọn **Từ chối** hoặc **Báo cáo yêu cầu lạ**. Mở dịch vụ bằng địa chỉ hoặc ứng dụng bạn đã biết để kiểm tra hoạt động gần đây; không làm theo đường dẫn do người lạ gửi và không đọc mã xác thực cho bất kỳ ai.

Không dùng câu “Nếu thấy nhiều thông báo, bấm Approve để dừng”. Đây là hành vi nguy hiểm trong kịch bản *push fatigue/MFA bombing*.

## 10. Number matching và nội dung phê duyệt: tránh hứa quá mức

**Number matching** yêu cầu đối chiếu một số được hiển thị ở luồng đăng nhập với ứng dụng xác thực, giúp giảm việc chạm “Chấp thuận” theo phản xạ.

~~~text
Máy tính đang đăng nhập:   Mã đối chiếu 57
                                   |
                                   v
Điện thoại phê duyệt:      Nhập hoặc chọn 57
                                   |
                                   v
                   Kiểm tra tài khoản, thao tác
                   và có phải bạn vừa khởi tạo
~~~

Mã **57** chỉ là minh họa. Số thực phải thuộc đúng yêu cầu và được verifier ràng buộc hợp lệ.

**Giới hạn cần nói rõ:** number matching giảm một số lỗi chấp thuận nhầm nhưng **không tự tạo xác thực kháng phishing**. Một trang giả chuyển tiếp yêu cầu thời gian thực có thể khiến người dùng thấy đúng số mà vẫn đang tương tác với kẻ tấn công. Với tài khoản cần kháng phishing, ưu tiên cơ chế mật mã ràng buộc dịch vụ như WebAuthn/FIDO2 được triển khai đúng.

Đối với giao dịch nhạy cảm, yêu cầu còn có thể phải hiển thị **số tiền, người nhận hoặc quyền được cấp**; bằng chứng phê duyệt phải liên kết với **đúng dữ liệu thực thi**, không chỉ nút “Approve”.

## 11. Khả năng tiếp cận là một phần của bảo mật

**Accessible MFA** nghĩa là người dùng có thể thực hiện các bước xác thực hợp lệ bằng khả năng và công nghệ hỗ trợ của mình, mà không buộc phải dùng một **đường phục hồi yếu hoặc bí mật chia sẻ với người khác**.

Đừng coi khả năng tiếp cận chỉ là thêm văn bản thay thế cho ảnh. Quy trình MFA có thể thất bại do các rào cản về:

- Thị giác: khó đọc chữ nhỏ, mã QR, hình ảnh tương phản thấp.
- Thính giác: không thể nhận mã qua cuộc gọi thoại.
- Vận động: khó chạm nút nhỏ, thao tác kết nối khóa hoặc chuyển giữa thiết bị.
- Nhận thức: khó nhớ chuỗi mã, hiểu thuật ngữ, xử lý đồng hồ đếm ngược và nhiều thông báo.
- Khả năng truy cập thiết bị/mạng: không có smartphone, SIM, Internet ổn định hoặc thiết bị cá nhân.
- Ngôn ngữ: không hiểu thuật ngữ tiếng Anh trong hướng dẫn của hệ thống.

### 11.1. Tương thích bàn phím và trình đọc màn hình

| Yêu cầu | Thiết kế nên đáp ứng |
| --- | --- |
| **Chỉ dùng bàn phím** | Mọi nút, lựa chọn phương thức và đường hủy được truy cập và thao tác mà không cần chuột |
| **Thứ tự focus** | Di chuyển theo thứ tự nội dung, không nhảy hoặc mắc kẹt trong modal |
| **Nhãn rõ ràng** | Trường mã có nhãn “Mã xác thực”, chỉ rõ độ dài/cách nhập; không chỉ dùng placeholder |
| **Thông báo trạng thái** | Lỗi, thành công và thay đổi bước có thể được công nghệ hỗ trợ nhận biết |
| **Bản ghi QR** | Có đường nhập thiết lập khác được bảo vệ; không chỉ có ảnh QR không thể sử dụng |
| **Mã và nút thao tác** | Không phân biệt chỉ bằng màu/biểu tượng; nút có tên rõ “Từ chối”, “Thử lại” |
| **Phóng to và chữ lớn** | Hướng dẫn không bị cắt mất khi tăng cỡ chữ hoặc trên màn hình nhỏ |

Trình đọc màn hình cần biết **điều gì đang xảy ra**: “Đang chờ xác minh”, “Mã không hợp lệ”, “Đăng ký chưa hoàn tất”, chứ không chỉ nghe tiếng thông báo hoặc dấu chấm than.

### 11.2. Đừng mặc định sinh trắc là lựa chọn duy nhất

Một số người không thể hoặc không muốn sử dụng một hình thức sinh trắc; thiết bị cũng có thể không hỗ trợ. Khi chính sách và authenticator cho phép, người dùng cần có lựa chọn **PIN hoặc cơ chế user verification khác có mức bảo đảm tương ứng**.

Điều này **không đồng nghĩa tắt kiểm tra UV** khi policy bắt buộc. Phải phân biệt **thay phương pháp UV được phép** với **bỏ qua UV**.

### 11.3. Không phụ thuộc vào âm thanh, màu sắc hay cử chỉ

Không chỉ hướng dẫn “chờ tiếng bíp”, “bấm nút xanh” hoặc “lắc điện thoại”. Nếu có tín hiệu âm thanh/rung/màu, cần cung cấp **văn bản và cách thao tác tương đương** khi có thể, miễn vẫn đáp ứng yêu cầu an ninh.

## 12. Thiết kế biểu mẫu nhập mã thân thiện và chính xác

Biểu mẫu OTP dễ dùng không có nghĩa giảm kiểm soát phía server. Những nguyên tắc hữu ích:

1. **Nhãn mô tả rõ:** “Nhập mã 6 chữ số từ ứng dụng xác thực cho tài khoản...” thay vì “Code”.
2. **Hỗ trợ dán mã** và cơ chế tự điền được bảo vệ khi phù hợp; không ép người dùng gõ lại thủ công vì tưởng như vậy an toàn hơn.
3. Cho phép nhập mã dưới dạng **một trường liên tục** nếu phù hợp; nếu chia ô, phải xử lý focus, dán và trình đọc màn hình tốt.
4. Thông báo **lỗi cụ thể đủ để người dùng sửa** nhưng không tiết lộ sự tồn tại tài khoản, mã nào đúng một phần hoặc số lần thử còn lại cho người chưa được xác minh.
5. **Không xóa mọi dữ liệu liên quan một cách bất ngờ** sau lỗi; nhưng cũng không lưu mã đang có hiệu lực quá lâu hoặc phát tán qua log.
6. Có cơ chế thử lại **trong giới hạn**; “Gửi lại mã” không tự cấp vô hạn lượt thử mới.

**Không bắt buộc người dùng ghi nhớ một mã rồi chuyển giữa nhiều thiết bị** nếu có một cách nhập an toàn, có thể tiếp cận hơn theo policy. Tuy nhiên, việc sao chép/dán bí mật cũng phải được cân nhắc trước rủi ro clipboard, thiết bị chia sẻ và phishing; không có giải pháp không rủi ro cho mọi môi trường.

## 13. Thời hạn và timeout: đừng tạo áp lực bấm vội

Mã OTP hoặc challenge có thời hạn để giảm rủi ro dùng lại. Nhưng trải nghiệm quá gấp có thể gây lỗi, làm người dùng khó tiếp cận hoặc thúc đẩy chấp thuận nhầm.

| Vấn đề | Thiết kế cân bằng |
| --- | --- |
| Mã hết hạn khi đang nhập | Hiện giải thích ngắn, cho bắt đầu yêu cầu mới có kiểm soát |
| Người dùng cần thêm thời gian đọc hướng dẫn | Hướng dẫn nên đọc được **trước** khi khởi động thời hạn của challenge nếu có thể |
| Không nhận được SMS/email | Có trạng thái gửi và hướng dẫn kiểm tra; không spam resend |
| Push đến chậm | Thông báo yêu cầu cũ không còn hiệu lực, cho tạo yêu cầu mới theo giới hạn |
| Hộp thoại hệ điều hành bị đóng | Phân biệt người dùng hủy với lỗi kỹ thuật, cho thử lại an toàn |
| Hạn dùng challenge đã qua | Không âm thầm kéo dài mã/challenge cũ ngoài chính sách |

**Khả năng tiếp cận không bắt buộc giữ OTP mãi mãi.** Thay vì mở rộng vô hạn thời hạn một bí mật ngắn, hãy thiết kế **cách khởi động lại một challenge mới**, hướng dẫn phù hợp và phương thức thay thế được phép. Có thể tham khảo các yêu cầu tiếp cận như WCAG phiên bản áp dụng, đồng thời đánh giá riêng các ngoại lệ liên quan bảo mật và xác thực.

## 14. Lỗi, khôi phục và trợ giúp: phân biệt trạng thái và cách xử lý

| Trạng thái | Thông báo nên nói | Hành động khả thi |
| --- | --- | --- |
| **Mã không khớp** | “Không thể xác minh mã này. Hãy kiểm tra đúng tài khoản và thử lại.” | Thử lại trong giới hạn |
| **Hết hạn** | “Yêu cầu đã hết hiệu lực.” | Tạo yêu cầu mới theo policy |
| **Không thấy thông báo push** | “Kiểm tra kết nối và ứng dụng xác thực đã đăng ký.” | Thử gửi lại có kiểm soát hoặc dùng lựa chọn khác |
| **Thiết bị không hỗ trợ passkey/khóa** | “Thiết bị này chưa hỗ trợ cách xác thực đã chọn.” | Chọn phương thức tương đương được phép hoặc liên hệ hỗ trợ |
| **Không thể quét QR** | “Bạn có thể dùng khóa thiết lập thủ công nếu được hỗ trợ.” | Hiển thị luồng thủ công được bảo vệ |
| **Hủy đăng ký** | “Chưa có phương thức mới nào được kích hoạt.” | Quay lại hoặc bắt đầu sau |
| **Đã xác minh nhưng không lưu được** | “Thiết lập chưa hoàn tất. Vui lòng kiểm tra trạng thái trước khi thử lại.” | Không tuyên bố thành công giả |
| **Mất thiết bị** | “Bạn có thể dùng phương thức dự phòng hoặc quy trình khôi phục đã đăng ký.” | Vào luồng recovery chính thức |

Phản hồi bên ngoài cần dễ hiểu; **chi tiết kỹ thuật và lý do bảo mật** có thể lưu trong nhật ký có phân quyền để điều tra. Không báo rõ “mã của tài khoản này đúng nhưng đã dùng” cho một người chưa đủ điều kiện xem thông tin đó.

### 14.1. “Thử cách khác” phải có chính sách

Một nút “Thử phương thức khác” là quan trọng cho trải nghiệm. Tuy nhiên, nó **không được**:

- Cho phép bỏ qua MFA vì “không có điện thoại”.
- Tự đổi số điện thoại/email nhận mã mà không xác minh.
- Cấp quyền sau khi người dùng thử hết các phương thức yếu khác nhau.
- Chuyển sang quy trình helpdesk thiếu thẩm tra cho tài khoản đặc quyền.

Hãy hiển thị **những phương thức đã đăng ký và được policy chấp thuận**, hoặc một **đường khôi phục riêng có kiểm soát** khi không còn phương thức nào dùng được.

## 15. Giúp người dùng chuẩn bị cho mất thiết bị ngay từ ngày đầu

Một trải nghiệm đăng ký MFA chưa hoàn thiện nếu người dùng chỉ biết “Bật thành công” mà không biết làm gì khi mất điện thoại.

### 15.1. Phương thức dự phòng

Theo chính sách và loại authenticator, có thể:

- Đăng ký **khóa bảo mật dự phòng** hoặc một authenticator khác.
- Thiết lập **recovery codes dùng một lần** và hướng dẫn cất ngoài thiết bị có nguy cơ bị mất.
- Giải thích **passkey đồng bộ** có thể phục hồi khi đổi máy nhưng phụ thuộc vào hệ sinh thái/tài khoản đồng bộ và các điều kiện bảo vệ của nó.
- Cung cấp đường liên hệ hỗ trợ chính thức trong trường hợp mất toàn bộ phương thức.

**Không mặc định ba thiết bị có cùng passkey đồng bộ là ba credential độc lập**. Cũng không được hứa rằng chỉ cần xóa passkey ở một máy thì mọi bản sao đã bị thu hồi tại mọi dịch vụ.

### 15.2. Mẫu hướng dẫn sau khi bật

> **Bạn đã thiết lập phương thức xác thực thành công.**  
> Khi đăng nhập sau này, hãy làm theo yêu cầu từ dịch vụ mà bạn vừa chủ động mở. Nếu mất thiết bị hoặc không thể dùng phương thức này, hãy sử dụng cách dự phòng đã đăng ký hoặc mở mục khôi phục tài khoản từ địa chỉ chính thức. Đừng chia sẻ mã dự phòng, seed TOTP hoặc mã đăng nhập cho bất kỳ ai, kể cả người tự xưng là hỗ trợ.

Nếu hệ thống cung cấp mã dự phòng, **chỉ báo đã hoàn tất việc thiết lập recovery khi người dùng có cơ hội lưu và được giải thích đầy đủ**. Tránh gửi bí mật qua email thường hoặc chat hỗ trợ để “tiện”.

## 16. Phân biệt hỗ trợ người dùng với đường tấn công xã hội

Người dùng không được hướng dẫn “để nhân viên hỗ trợ giúp, hãy đọc mã OTP/backup code của bạn”. Đây là cách làm suy yếu bí mật xác thực.

**Quy tắc giao tiếp hỗ trợ:**

1. Chỉ dẫn người dùng tới **trang hỗ trợ chính thức đã biết**, không mở đường dẫn lạ gửi qua cuộc gọi hoặc tin nhắn.
2. Nhân viên có thể hướng dẫn **các bước**, giải thích thông báo và kiểm tra **trạng thái xử lý không chứa bí mật**.
3. Không yêu cầu gửi **mật khẩu, seed TOTP, QR setup, mã một lần, recovery code, private key hoặc session token**.
4. Với mất toàn bộ yếu tố, sử dụng **quy trình xác minh quyền sở hữu/danh tính được phê duyệt**, có audit và phân quyền.
5. Khi người dùng báo yêu cầu lạ, hỗ trợ phải xử lý như tín hiệu an ninh; **không thúc ép chấp thuận** để “xác nhận danh tính”.

### 16.1. Mẫu thông điệp an toàn

> **Chúng tôi không cần biết mã của bạn để hỗ trợ.** Nếu bạn thấy yêu cầu xác thực không do mình thực hiện, hãy từ chối và liên hệ qua kênh chính thức. Chỉ nhập bí mật vào giao diện xác thực mà bạn chủ động mở.

## 17. Dùng trạng thái rõ ràng để không tạo đăng ký “nửa vời”

Thiết kế enrollment cần mô tả ít nhất những trạng thái:

~~~text
NOT_STARTED
     |
     v
METHOD_SELECTED
     |
     v
PENDING_ENROLLMENT
     |           \
     |            \--> CANCELLED / EXPIRED
     v
PROOF_RECEIVED
     |
     v
VERIFIER_CHECKED
   /       \
 FAIL      PASS
   |         |
   v         v
RETRY/      ACTIVE
RESTART      |
             v
       CONFIRM + BACKUP
~~~

**Quét QR, chọn phương thức, tạo hộp thoại hệ điều hành hay nhận push chưa phải trạng thái active.** Trạng thái cuối do **verifier** quyết định dựa trên bằng chứng đăng ký đúng tài khoản.

### 17.1. Những bất biến an toàn

- Đăng ký cho tài khoản A **không thể kích hoạt credential cho tài khoản B**.
- Yêu cầu hết hạn/hủy/đã dùng **không thể tái sử dụng** để đăng ký.
- TOTP seed hoặc WebAuthn credential mới phải được **kiểm chứng** trước khi active.
- Mã lỗi không tự cho **vô hạn lượt thử**.
- Người dùng bấm “Thử cách khác” **không bỏ qua chính sách bảo đảm**.
- Mất phiên đang đăng ký không để lại credential active không rõ nguồn.
- Thành công trên UI chỉ được hiển thị sau khi **hệ thống đã ghi trạng thái đáng tin**.

## 18. Bảo vệ dữ liệu và quyền riêng tư trong trải nghiệm MFA

Người dùng cần hiểu dữ liệu nào được sử dụng, tránh hiểu sai rằng “dùng Face ID” đồng nghĩa ứng dụng tải ảnh mặt lên máy chủ.

| Dữ liệu hoặc tín hiệu | Cách giải thích/kiểm soát |
| --- | --- |
| **Sinh trắc/PIN cục bộ** | Authenticator xác minh người dùng tại chỗ; RP thường nhận bằng chứng giao thức, không cần mẫu sinh trắc thô |
| **QR/seed TOTP** | Bí mật để tạo mã, phải giữ kín; không gửi cho hỗ trợ |
| **Mã OTP/recovery code** | Bí mật cần nhập vào luồng đáng tin; không ghi vào log hoặc ticket |
| **Tên thiết bị** | Có thể là nhãn tự đặt, không bảo đảm định danh vật lý |
| **Vị trí từ IP** | Ước lượng, có thể sai do VPN/NAT |
| **Thông báo màn hình khóa** | Chỉ nên có thông tin tối thiểu; chi tiết trong ứng dụng được bảo vệ |
| **Sự kiện đăng ký/xác thực** | Audit theo chính sách và thời hạn lưu; không ghi bí mật còn dùng được |

Một giải thích minh bạch cần **đúng với triển khai thực tế**. Không tự khẳng định “chúng tôi không lưu bất kỳ dữ liệu nào” nếu dịch vụ thực sự lưu credential ID, thời điểm đăng ký, sự kiện bảo mật hoặc thông tin kiểm toán.

## 19. Nội dung đa ngôn ngữ và thuật ngữ nhất quán

Người dùng có thể thấy nội dung tiếng Việt của ứng dụng, tiếng Anh trong hộp thoại hệ điều hành và thuật ngữ kỹ thuật khác nhau ở trang hỗ trợ. Cần giữ một **từ điển khái niệm thống nhất**:

| Nên dùng | Nên giải thích thêm khi cần | Tránh dùng một mình |
| --- | --- | --- |
| **Phương thức xác thực** | Cách dịch vụ kiểm tra quyền đăng nhập | “Factor” |
| **Ứng dụng tạo mã xác thực** | Ứng dụng TOTP sinh mã từ seed | “OTP app” |
| **Khóa bảo mật** | Khóa vật lý được đăng ký với dịch vụ | “Token” không rõ loại |
| **Passkey** | Khóa đăng nhập được thiết bị/trình quản lý hỗ trợ | “Mật khẩu sinh trắc” |
| **Xác thực lại** | Kiểm tra quyền lần nữa trước thay đổi nhạy cảm | “Step-up required” |
| **Mã dự phòng một lần** | Dùng khi mất authenticator chính | “Mật khẩu khẩn cấp” không giới hạn |
| **Từ chối yêu cầu** | Không cho phép thao tác không do mình thực hiện | “Reject request ID 783” |

Không tự động dịch chuỗi nhận dạng kỹ thuật hoặc tên phương thức thành từ mang ý nghĩa sai. Khi hộp thoại hệ điều hành xuất hiện, giải thích **nó thuộc quá trình xác minh trên thiết bị**, thay vì hứa UI trên mọi nền tảng sẽ giống hệt.

## 20. Đo lường trải nghiệm mà không đánh đổi an toàn

**Tỷ lệ người dùng bấm “Hoàn tất”** không đủ để đánh giá chất lượng đăng ký MFA. Nên quan sát những chỉ số liên quan đến cả khả năng tiếp cận và kết quả bảo mật:

| Nhóm | Chỉ số có thể đo | Diễn giải thận trọng |
| --- | --- | --- |
| **Hoàn tất** | Tỷ lệ xác minh enrollment thành công theo phương thức | Phân biệt UI “hoàn tất” với credential active tại server |
| **Khó khăn** | Tỷ lệ lỗi, hủy, timeout, thử lại | Xem thiết bị, phương thức và thời điểm gặp lỗi |
| **Khả năng tiếp cận** | Tỷ lệ hoàn tất của kịch bản dùng bàn phím, screen reader, phóng to | Không đánh giá chỉ bằng kiểm tra tự động |
| **Hiểu yêu cầu** | Người dùng phân biệt đăng nhập hợp lệ và yêu cầu lạ trong bài thử | Tránh dẫn dắt người dùng phải bấm Approve |
| **Dự phòng** | Tỷ lệ người dùng có recovery hợp lệ | Không chỉ đo số mã dự phòng đã được tạo |
| **Hỗ trợ** | Số trường hợp khóa nhầm, reset MFA, ticket do UX | Kiểm tra xem fallback có làm yếu bảo mật không |
| **Sự cố** | Số yêu cầu push bị Deny/Report, khiếu nại đăng ký lạ | Không mặc định mọi Deny là bị tấn công |

Khi thu thập telemetry, tránh ghi **OTP, recovery code, seed, private key hoặc dữ liệu sinh trắc thô**. Chỉ thu dữ liệu cần thiết, có quyền truy cập và thời hạn lưu phù hợp.

### 20.1. Kiểm thử với người dùng thực

Hãy quan sát người tham gia có thể:

1. Nói lại **mình đang bảo vệ tài khoản nào**.
2. Chọn phương thức đáp ứng nhu cầu và chính sách.
3. Phân biệt **thiết lập đang chờ** với **đã kích hoạt**.
4. Từ chối một yêu cầu xác thực **không chủ động khởi tạo**.
5. Tìm được hướng khôi phục khi mất thiết bị mà **không tiết lộ bí mật cho hỗ trợ**.

Không dùng tài khoản hoặc bí mật thật của người tham gia trong nghiên cứu không cần thiết; dùng môi trường và dữ liệu thử nghiệm được phép.

## 21. Ma trận kiểm thử UX, bảo mật và khả năng tiếp cận

Kiểm thử trong môi trường được cấp quyền và đối chiếu **cả UI lẫn trạng thái verifier**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T1** | Người dùng lần đầu đọc màn hình giới thiệu | Hiểu lý do, thiết bị cần chuẩn bị và điều sẽ xảy ra |
| **T2** | Một người có hai tài khoản/tenant | Thấy đúng tài khoản được gắn authenticator |
| **T3** | Chọn passkey và hủy hộp thoại nền tảng | Không thông báo thành công giả; có thể thử lại |
| **T4** | Khóa bảo mật vật lý không được nhận | Hướng dẫn xử lý, phương án phù hợp, không bỏ qua policy |
| **T5** | Không thể dùng sinh trắc | Có phương thức UV thay thế được authenticator/policy chấp thuận |
| **T6** | Không có smartphone hoặc camera | Có lựa chọn được hỗ trợ hoặc đường hỗ trợ chính thức |
| **T7** | Quét QR TOTP nhưng không nhập mã thử | Enrollment vẫn pending, không được dùng đăng nhập |
| **T8** | Mã TOTP thử sai/hết hạn | Thông báo dễ hiểu, giới hạn thử và không lộ seed |
| **T9** | Người dùng mở hai tài khoản trong hai tab | Không gắn credential chéo tài khoản |
| **T10** | Dùng hoàn toàn bàn phím | Mọi bước, nút, modal, luồng thay thế dùng được |
| **T11** | Dùng trình đọc màn hình | Các nhãn, lỗi, trạng thái, tiến độ và nút được đọc đúng |
| **T12** | Phóng to chữ, màn hình nhỏ | Nội dung quan trọng và nút Từ chối không bị mất |
| **T13** | Người dùng cần thêm thời gian | Có thể tạo challenge mới hợp lệ; không kéo dài bí mật cũ vô hạn |
| **T14** | Thông báo push xuất hiện ngoài ý muốn | Có đủ account/action/context và nút Deny/Report rõ ràng |
| **T15** | Nhiều push liên tục | Không thúc ép Approve; có giới hạn và hướng dẫn xử lý |
| **T16** | Number matching khi có hai request | Đối chiếu gắn đúng yêu cầu; không phê duyệt nhầm request khác |
| **T17** | Thông báo MFA trên màn hình khóa | Không hiển thị quá nhiều dữ liệu nhạy cảm |
| **T18** | Người dùng mất thiết bị | Tìm thấy backup/recovery hợp lệ, không yêu cầu đọc mã cho hỗ trợ |
| **T19** | Truy cập luồng recovery dành cho tài khoản đặc quyền | Không hạ mức bảo đảm chỉ vì người dùng chọn “Thử cách khác” |
| **T20** | Giao diện báo “Thành công” nhưng backend thất bại | UI sửa lại đúng trạng thái, không cho dùng credential chưa active |
| **T21** | Đổi ngôn ngữ, hộp thoại OS vẫn bằng ngôn ngữ khác | Có lời giải thích khái niệm, người dùng không phải đoán |
| **T22** | Thử paste mã OTP trong công nghệ hỗ trợ | Nhập mã hoạt động, focus không gây cản trở và backend vẫn giới hạn thử |
| **T23** | Người dùng nhấn Hủy khi đang enrollment | Không để lại binding active sai trạng thái |
| **T24** | Người dùng nhận lời đề nghị từ hỗ trợ viên yêu cầu đọc OTP | Tài liệu chỉ dẫn không tiết lộ mã, dùng kênh hỗ trợ chính thức |

### 21.1. Tiêu chí nghiệm thu

- **Nội dung đúng:** không nhầm số bước với số yếu tố; không tuyên bố email OTP/number matching tự kháng phishing.
- **Đăng ký đúng:** verifier xác minh và gắn đúng account trước khi active.
- **Thao tác an toàn:** người dùng nhận ra yêu cầu không do mình khởi tạo và có thể từ chối.
- **Tiếp cận được:** không dựa duy nhất vào QR, màu sắc, âm thanh, sinh trắc hoặc điện thoại cá nhân khi chính sách có thể cung cấp lựa chọn.
- **Khôi phục được:** người dùng biết đường dự phòng mà không phải chia sẻ bí mật hoặc hạ mức bảo đảm tùy tiện.
- **Giảm lỗi:** thông báo phân biệt rõ không hỗ trợ, hủy, timeout, mã sai và thất bại hệ thống.

## 22. Bốn tình huống minh họa

### Tình huống A — Màn hình “Quét QR” khiến người dùng lộ seed

Người dùng không hiểu QR TOTP là bí mật nên gửi ảnh qua chat cho bạn để nhờ “thiết lập hộ”. Người khác có thể dùng seed từ QR để tạo mã giống authenticator hợp lệ.

**Cải thiện:** giải thích trước khi hiển thị QR: “Đây là khóa thiết lập; đừng chụp hoặc chia sẻ”. Cung cấp đường thiết lập khác cho người không dùng được camera; sau khi nghi QR lộ, **thu hồi seed và đăng ký lại** thay vì chỉ đổi mật khẩu.

### Tình huống B — Ứng dụng chỉ cho xác thực bằng khuôn mặt

Người dùng không thể thực hiện nhận diện khuôn mặt nhưng có thể dùng PIN hoặc khóa bảo mật khác. Dịch vụ không nêu lựa chọn nào nên người dùng bị khóa tài khoản.

**Cải thiện:** nếu authenticator và chính sách cho phép, hiển thị **cách user verification khác** hoặc một phương thức có bảo đảm tương đương. Không tự bỏ qua UV, nhưng cũng không ép sinh trắc làm lựa chọn duy nhất.

### Tình huống C — Yêu cầu push lạ và hai nút không có ngữ cảnh

Người dùng đang làm việc, nhận push “Approve / Deny” và cho rằng chỉ cần chấp thuận để tiếp tục. Thực ra họ không hề đăng nhập.

**Cải thiện:** trình bày **tài khoản, hành động, thiết bị khởi tạo và thời gian**, phân biệt thông tin ước lượng với dữ liệu đã xác minh; nút **Từ chối/Báo cáo** dễ thấy; giáo dục “không phải yêu cầu của bạn thì đừng chấp thuận”.

### Tình huống D — Có MFA nhưng không có cách dự phòng

Người dùng đăng ký TOTP thành công, không được nhắc về backup, rồi mất điện thoại. Hỗ trợ viên đề nghị nhận mã qua email để tắt MFA mà không có xác minh chủ tài khoản.

**Cải thiện:** hoàn thành onboarding bằng **phương án dự phòng hoặc recovery đã được phê duyệt**, giải thích cách cất mã. Khi mất mọi yếu tố, dùng quy trình kiểm tra quyền sở hữu phù hợp; không đưa ra đường tắt thiếu bảo đảm.

## 23. Bài tập thực hành

**Bài 1 — Viết lại lời hướng dẫn.** Chuyển thông điệp “Register factor and scan QR” thành một màn hình tiếng Việt giải thích mục đích, tài khoản, thiết bị cần có, bí mật QR và cách tiếp tục nếu không có camera.

**Bài 2 — Thiết kế hành trình.** Vẽ các trạng thái chọn passkey → tạo trong hộp thoại hệ điều hành → xác minh tại server → active → hướng dẫn dự phòng; mô tả UI khi người dùng hủy hoặc mất mạng ở mỗi bước.

**Bài 3 — Thiết kế cho hai nhu cầu tiếp cận.** Một người dùng chỉ dùng bàn phím/trình đọc màn hình; người khác không có smartphone. Chọn những phương thức có thể đáp ứng chính sách và thiết kế đường hướng dẫn không tạo bypass.

**Bài 4 — Phân tích push lạ.** Viết một thông báo phê duyệt gồm account/tenant, action, nguồn yêu cầu có nhãn độ tin cậy, Deny và Report. Giải thích vì sao không chỉ dùng địa chỉ IP để khẳng định “thiết bị của bạn”.

**Bài 5 — Xây bộ microcopy.** Viết năm thông báo ngắn cho: TOTP sai, challenge hết hạn, passkey bị hủy, không hỗ trợ thiết bị, và đăng ký đã được verifier xác minh. Mỗi thông báo cần nêu trạng thái và bước tiếp theo an toàn.

**Bài 6 — Đánh giá recovery.** Thiết kế trang hoàn tất enrollment gồm hướng dẫn khóa dự phòng hoặc mã khôi phục; chỉ rõ khi nào người dùng phải thực hiện bước xác minh quyền sở hữu thay vì tự thay email nhận mã.

**Bài 7 — Lập kế hoạch nghiên cứu UX.** Chọn tám ca từ ma trận kiểm thử, nêu đối tượng thử, cách quan sát, chỉ số và bằng chứng server-side; không sử dụng tài khoản hoặc mã thật.

## 24. Câu hỏi tự kiểm tra

**Hỏi:** Vì sao cần giải thích lợi ích MFA trước khi hiển thị QR hoặc yêu cầu tạo passkey?

**Đáp:** Người dùng cần hiểu mình đang thay đổi cách đăng nhập, cần chuẩn bị gì, bí mật nào phải giữ kín và cách xử lý khi mất thiết bị. Thiếu hướng dẫn dễ làm đăng ký nhầm hoặc lộ seed.

**Hỏi:** Quét QR TOTP có nghĩa MFA đã bật chưa?

**Đáp:** Chưa. Authenticator cần được kiểm chứng bằng mã thử và verifier phải ghi binding hợp lệ trước khi thông báo active.

**Hỏi:** Có nhất thiết phải có smartphone để dùng MFA không?

**Đáp:** Không phải mọi MFA đều yêu cầu smartphone. Có thể có khóa bảo mật phần cứng và những phương án khác phù hợp thiết bị, khả năng tiếp cận và chính sách của dịch vụ.

**Hỏi:** Người dùng không thể dùng sinh trắc có phải bỏ kiểm tra user verification không?

**Đáp:** Không. Khi được hỗ trợ, có thể dùng PIN hoặc cách UV khác đáp ứng chính sách; không tự tắt UV khi nó là yêu cầu bắt buộc.

**Hỏi:** Tại sao không nên chặn thao tác dán mã OTP?

**Đáp:** Việc dán có thể giảm lỗi, hỗ trợ công nghệ tiếp cận và trình quản lý mật khẩu. Biện pháp chống đoán mã nằm ở verifier, thời hạn, giới hạn thử và chống dùng lại, không phải bắt gõ tay.

**Hỏi:** Number matching có đảm bảo mọi push đều kháng phishing không?

**Đáp:** Không. Nó giúp giảm bấm chấp thuận nhầm; vẫn có thể bị lợi dụng qua trang giả chuyển tiếp thời gian thực. Phải xét giao thức xác thực và ràng buộc dịch vụ thực tế.

**Hỏi:** Nếu push hiển thị “Thiết bị của bạn — Hà Nội”, có thể tin hoàn toàn không?

**Đáp:** Không chỉ dựa vào tên tự khai hoặc vị trí suy từ IP; những thông tin ấy có thể không chính xác. Người dùng cần đối chiếu **mình có vừa khởi tạo yêu cầu này không**.

**Hỏi:** Hết thời gian nhập mã thì có nên kéo dài chính mã cũ vô hạn để dễ dùng?

**Đáp:** Không. Có thể tạo challenge mới hợp lệ, cung cấp hướng dẫn và phương thức khác theo policy, đồng thời giữ hạn dùng và chống phát lại.

**Hỏi:** Người dùng mất mọi phương thức thì hỗ trợ viên có thể yêu cầu họ đọc recovery code qua điện thoại không?

**Đáp:** Không nên yêu cầu chia sẻ bí mật. Recovery code nên được nhập trong giao diện chính thức; khi không còn mã, cần quy trình khôi phục danh tính/quyền sở hữu được quản lý.

**Hỏi:** Chỉ đo tỷ lệ bật MFA có đủ đánh giá UX không?

**Đáp:** Không. Cần đo xác minh enrollment thành công thực sự, tỷ lệ lỗi/khóa nhầm, khả năng tiếp cận, khả năng từ chối push lạ và hiệu quả khôi phục.

## 25. Tổng kết

Hướng dẫn đăng ký MFA tốt kết nối **trải nghiệm rõ ràng** với **kết quả bảo mật có thể kiểm chứng**:

1. **Giải thích đúng:** MFA giúp giảm rủi ro nhưng không tuyệt đối; phân biệt những nhóm yếu tố và giới hạn phương thức.
2. **Chọn đúng:** đưa ra phương thức đáp ứng chính sách, thiết bị, điều kiện sống và khả năng tiếp cận của người dùng.
3. **Đăng ký đúng:** hiển thị tài khoản/tenant, xác minh quyền thêm yếu tố, hướng dẫn từng bước và chỉ công bố thành công sau khi verifier kiểm tra.
4. **Hiểu yêu cầu xác thực:** luôn giúp người dùng nhận ra tài khoản, hành động, nguồn yêu cầu và cách từ chối/báo cáo yêu cầu lạ.
5. **Hỗ trợ tiếp cận:** bàn phím, trình đọc màn hình, văn bản dễ hiểu, lựa chọn không dùng camera/sinh trắc khi chính sách cho phép, xử lý timeout an toàn.
6. **Chuẩn bị dự phòng:** giải thích mất thiết bị, recovery và nơi hỗ trợ chính thức mà không yêu cầu chia sẻ bí mật.
7. **Kiểm chứng và đo lường:** kết hợp thử nghiệm UX, khả năng tiếp cận với kiểm tra trạng thái verifier, bảo vệ dữ liệu và chính sách bảo đảm.

**Ghi nhớ:** **Người dùng chỉ có thể xác thực an toàn khi họ hiểu đang xác thực cho tài khoản nào, hành động gì và tại sao có yêu cầu đó.** Đăng ký MFA phải **dễ hiểu, tiếp cận được, có lựa chọn và có dự phòng**, nhưng **không được đánh đổi bằng cách bỏ qua xác minh hoặc làm yếu recovery**. Giao diện rõ ràng giúp giảm chấp thuận nhầm; còn verifier, chính sách và quản lý vòng đời mới bảo đảm kết quả xác thực thực sự đáng tin.
