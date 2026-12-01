# Hiển thị tài khoản, thao tác và thiết bị yêu cầu khi phê duyệt qua push

Một người dùng đang đọc tài liệu thì điện thoại bất ngờ hiện thông báo **“Approve sign-in?”**. Nếu thông báo chỉ có hai nút **Chấp thuận** và **Từ chối**, người đó không biết yêu cầu đến từ tài khoản nào, có phải do mình vừa đăng nhập hay không, và thiết bị nào đang yêu cầu. Khi kẻ tấn công đã biết mật khẩu hoặc liên tục kích hoạt đăng nhập, sự mơ hồ này có thể dẫn tới **chấp thuận nhầm** (*accidental approval*) hoặc **mệt mỏi vì thông báo** (*push fatigue/MFA bombing*).

Thông báo đẩy (*push notification*) chỉ thực sự hữu ích cho xác thực khi người dùng có **ngữ cảnh đủ rõ để quyết định** và dịch vụ **xác minh được rằng sự chấp thuận thuộc đúng yêu cầu đang chờ**. Bài học tập trung vào ba thông tin cốt lõi khi phê duyệt qua push: **tài khoản nào, thao tác gì, thiết bị/phiên nào khởi tạo**, cùng các giới hạn về độ tin cậy, quyền riêng tư, khả năng chống phishing và kiểm soát kỹ thuật phía máy chủ.

Đây là nội dung **an toàn thông tin chung** trong module xác thực đa yếu tố (MFA), không gắn với ngôn ngữ lập trình hay một sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thông báo push**, **ứng dụng/bộ xác thực đã đăng ký** và **bằng chứng phê duyệt** mà bên xác minh (*verifier*) thực sự kiểm tra.
2. Thiết kế thông tin phê duyệt để người dùng nhận biết **đúng tài khoản, đúng hành động, đúng yêu cầu/thiết bị khởi tạo**.
3. Đánh giá mức độ đáng tin của tên thiết bị, trình duyệt, địa chỉ IP, vị trí địa lý và tín hiệu thiết bị đã quản lý.
4. Giải thích vì sao **hiển thị chi tiết và number matching giúp giảm chấp thuận nhầm nhưng không mặc nhiên tạo khả năng chống phishing**.
5. Mô tả cơ chế **ràng buộc yêu cầu – phê duyệt – phiên/giao dịch**, kiểm tra một lần, hết hạn, chống phát lại và xử lý nhiều yêu cầu đồng thời.
6. Thiết kế lựa chọn **Từ chối/Báo cáo bất thường**, giới hạn spam thông báo, bảo vệ riêng tư và phục hồi tài khoản.
7. Lập checklist kiểm thử bằng các tình huống thực tế và xác định khi nào cần phương thức xác thực mạnh hơn push thông thường.

## 2. Push là kênh báo tin; xác thực nằm ở bằng chứng phê duyệt

Một hệ thống có thể dùng dịch vụ gửi thông báo để báo cho điện thoại biết có một yêu cầu mới. **Việc thông báo đã tới máy không tự chứng minh người dùng đã xác thực**.

~~~text
Thiết bị khởi tạo                  Verifier                Thiết bị phê duyệt
(máy tính/trình duyệt)             (dịch vụ)              (authenticator)
         |                            |                            |
         |--- yêu cầu đăng nhập ----->|                            |
         |                            |--- thông báo có yêu cầu --->|
         |                            |                            |
         |                            |<--- ứng dụng mở/yêu cầu ----|
         |                            |     xem chi tiết an toàn    |
         |                            |--- tài khoản/thao tác ----->|
         |                            |     thiết bị/ngữ cảnh       |
         |                            |                            |
         |                            |<--- Approve/Deny + --------|
         |                            |     bằng chứng ràng buộc    |
         |<--- kết quả phiên ---------|                            |
         |                            |                            |
~~~

**Ba thành phần phải được tách bạch:**

- **Thiết bị yêu cầu:** nơi phiên đăng nhập hoặc hành động nhạy cảm được khởi tạo; có thể là máy tính đang dùng trình duyệt, ứng dụng trên điện thoại khác, hoặc chính thiết bị đang nhận thông báo.
- **Thiết bị phê duyệt:** thiết bị/bộ xác thực đã được đăng ký với tài khoản để nhận và xử lý yêu cầu.
- **Verifier:** dịch vụ tạo yêu cầu, xác định ngữ cảnh đáng tin, xác minh bằng chứng phê duyệt và quyết định có cấp quyền hay không.

Tùy thiết kế, phản hồi có thể dùng khóa mật mã gắn với authenticator, cơ chế xác thực của ứng dụng hoặc một phiên đã được bảo vệ. **Một cú chạm trên UI, một push token hay một thông báo đã được giao không tự là bằng chứng của yếu tố sở hữu đủ mạnh**. Muốn kết luận phương thức này đáp ứng MFA, phải xem cơ chế đăng ký thiết bị và xác minh quyền kiểm soát authenticator.

## 3. Ba câu hỏi bắt buộc trước khi chạm “Chấp thuận”

Người dùng cần trả lời được:

| Câu hỏi | Thông tin nên hiển thị | Điều cần đối chiếu |
| --- | --- | --- |
| **Tài khoản nào?** | Định danh tài khoản và, khi có, tổ chức/không gian làm việc | Đây có phải tài khoản mình đang đăng nhập không? |
| **Đang làm gì?** | Loại hành động: đăng nhập, thêm yếu tố MFA, đổi mật khẩu, cấp quyền, duyệt giao dịch... | Có đúng hành động mình vừa chủ động thực hiện không? |
| **Yêu cầu đến từ đâu?** | Thiết bị/ứng dụng/trình duyệt khởi tạo, trạng thái thiết bị, thời gian và tín hiệu vị trí nếu có | Thiết bị và ngữ cảnh có khớp với điều mình đang dùng không? |

Nếu **bất kỳ điều nào không khớp hoặc người dùng không chủ động tạo yêu cầu**, phản ứng mặc định phải là **không chấp thuận**, kiểm tra qua kênh đáng tin và báo cáo nếu có dấu hiệu bất thường.

Các trường này không thay thế bước xác minh kỹ thuật; chúng hỗ trợ **quyết định có nhận thức của người dùng**. Một UI hiển thị đúng thông tin nhưng phản hồi được phép xác nhận nhầm yêu cầu khác vẫn là thiết kế không an toàn.

## 4. Hiển thị tài khoản: đúng danh tính và phạm vi

### 4.1. Những gì nên có

- **Tên hoặc định danh tài khoản** mà người dùng nhận ra được, ví dụ `m***@example.invalid`.
- **Tổ chức/tenant/workspace** khi một người dùng có nhiều tài khoản công việc hoặc nhiều tổ chức.
- **Tên dịch vụ** yêu cầu phê duyệt; tránh nhầm một thông báo từ ứng dụng A với hoạt động trên dịch vụ B.
- Định danh nội bộ của yêu cầu chỉ hiển thị khi hữu ích cho đối chiếu/hỗ trợ, **không thay thế tên tài khoản dễ hiểu**.

Ví dụ:

> **Yêu cầu đăng nhập vào Cổng công việc**  
> Tài khoản: **m***@example.invalid**  
> Tổ chức: **Nhóm vận hành A**

Việc chỉ hiển thị “Hello, user!” hoặc “Authentication required” làm tăng nguy cơ chọn nhầm khi một authenticator quản lý nhiều tài khoản.

### 4.2. Không đánh đổi quyền riêng tư để lấy nhiều thông tin

Thông báo ở **màn hình khóa** có thể bị người khác nhìn thấy. Do đó:

1. Push của hệ điều hành nên có nội dung tối thiểu, ví dụ **“Có yêu cầu xác thực mới — mở ứng dụng để xem”**.
2. Các chi tiết tài khoản, tổ chức và giao dịch nhạy cảm nên hiển thị **trong ứng dụng đã mở và được bảo vệ phù hợp**.
3. Địa chỉ email/ID có thể được che một phần nhưng phải đủ phân biệt các tài khoản mà người dùng sử dụng.
4. Không gửi mật khẩu, OTP đang có hiệu lực, session token, private key hoặc dữ liệu nhạy cảm vào payload thông báo.

**Mục tiêu:** người dùng nhận diện đúng yêu cầu sau khi mở ứng dụng, nhưng người nhìn qua màn hình khóa không đọc được dữ liệu không cần thiết.

## 5. Hiển thị thao tác: “đăng nhập” khác “thay đổi quyền”

Một lỗi UX nguy hiểm là mọi trường hợp đều hiển thị **“Approve sign-in?”** dù yêu cầu thực tế là thêm thiết bị xác thực, đổi email khôi phục hay cấp quyền quản trị.

| Loại thao tác | Nội dung tối thiểu nên thấy | Lý do |
| --- | --- | --- |
| **Đăng nhập** | Dịch vụ/tài khoản, thiết bị hoặc trình duyệt khởi tạo, thời điểm | Đối chiếu với lần đăng nhập vừa bắt đầu |
| **Đăng ký authenticator mới** | Thêm loại yếu tố nào, vào tài khoản nào, thiết bị mới nếu đã được xác định | Đây là thay đổi đường truy cập trong tương lai |
| **Xóa/thay MFA** | Yếu tố nào bị xóa/thay và ý nghĩa bảo mật của thao tác | Kẻ tấn công có thể dùng đường này để vô hiệu hóa MFA |
| **Đổi mật khẩu/email/số khôi phục** | Trường đang đổi và thông tin đích được che phù hợp | Tránh phê duyệt thay đổi không chủ ý |
| **Cấp quyền/ủy quyền** | Quyền nào, cho ai, trong phạm vi nào | Tránh cấp đặc quyền ngoài ý muốn |
| **Giao dịch có giá trị** | Số tiền, đơn vị, người nhận, hành động quan trọng | Người dùng cần xác nhận đúng nội dung giao dịch |

Đối với tác vụ có rủi ro cao, chỉ hiện **“Xác nhận hoạt động”** là không đủ. Bản thân hệ thống cũng cần phân biệt:

- **Xác thực danh tính (*authentication*):** người đang thực hiện yêu cầu có quyền sử dụng authenticator không?
- **Ủy quyền/phê duyệt tác vụ (*authorization/transaction approval*):** người đó có chủ động xác nhận **hành động cụ thể** không?

Một lần push MFA lúc đăng nhập **không tự** là bằng chứng người dùng đã đồng ý với mọi thao tác trong phiên sau đó.

### 5.1. Đối với giao dịch: hiển thị đúng dữ liệu được ràng buộc

Nếu app phê duyệt hiển thị “Chuyển 100 đơn vị cho A” nhưng máy chủ thực thi “Chuyển 900 cho B”, màn hình có đầy đủ chi tiết vẫn vô nghĩa. Cần đảm bảo:

1. Dịch vụ tạo **bản dữ liệu giao dịch chuẩn** cần phê duyệt.
2. Ứng dụng phê duyệt nhận và hiển thị **chính dữ liệu đó từ nguồn xác thực**.
3. Bằng chứng chấp thuận được **gắn với bản dữ liệu/giá trị băm của giao dịch**, mục đích và yêu cầu cụ thể.
4. Máy chủ kiểm tra ràng buộc trước khi thực thi; **thay đổi dữ liệu sau phê duyệt phải yêu cầu phê duyệt lại**.

Đây là yêu cầu mạnh hơn “gửi thông báo push có tên người nhận”. Nếu threat model gồm thiết bị đăng nhập bị mã độc thay đổi giao diện, cần xem **kênh hiển thị độc lập và đáng tin** có đủ để người dùng kiểm tra giao dịch hay không.

## 6. Hiển thị thiết bị yêu cầu: đừng coi mọi nhãn là sự thật

Người dùng thường thấy các thông tin như:

- “Windows · Chrome” hoặc “Android · ứng dụng X”.
- Tên thiết bị đã đăng ký, ví dụ “Laptop công việc”.
- Địa chỉ IP, vùng địa lý ước lượng và thời điểm.
- Trạng thái “thiết bị đã biết” hoặc “thiết bị được quản lý”.

Các thông tin này có **mức tin cậy khác nhau**.

| Trường | Nguồn phổ biến | Mức tin cậy cần hiểu |
| --- | --- | --- |
| Trình duyệt/hệ điều hành | User-Agent hoặc dữ liệu client | **Có thể giả mạo**; chỉ là gợi ý |
| Tên thiết bị tự đặt | Người dùng/client cung cấp | **Không tự chứng minh** đúng thiết bị |
| IP kết nối | Quan sát phía máy chủ/edge | Là IP của kết nối, có thể qua VPN/proxy/NAT |
| Vị trí ước lượng | Suy từ IP hoặc tín hiệu khác | **Không phải vị trí vật lý chính xác**, có thể sai |
| Device ID/cookie thiết bị đã biết | Trạng thái đăng ký từ trước | Có ích nhưng có thể bị sao chép/chiếm tùy cách bảo vệ |
| Thiết bị được quản lý có bằng chứng xác minh | Cơ chế quản lý, chứng nhận hoặc attestation phù hợp | Tin cậy hơn ở thuộc tính đã xác minh; **không bảo đảm không bị mã độc** |

### 6.1. Tránh thông điệp tạo cảm giác chắc chắn giả

Không nên ghi **“Yêu cầu chắc chắn đến từ laptop của bạn tại Hà Nội”** chỉ dựa trên User-Agent và IP. Cách viết phù hợp hơn:

> **Thiết bị yêu cầu (theo thông tin kết nối):** Windows · Chrome  
> **Vị trí ước lượng từ IP:** Hà Nội — có thể không chính xác  
> **Trạng thái đăng ký:** Thiết bị chưa được nhận diện

Nếu có thiết bị đã được ràng buộc mật mã, có thể ghi rõ “thiết bị đã đăng ký” cùng ngữ cảnh phù hợp. Tuy nhiên vẫn phải phân biệt **đã đăng ký** với **đang an toàn** và **người dùng chủ động thao tác**.

### 6.2. Tại sao nguồn thiết bị vẫn có ích dù không tuyệt đối tin cậy?

Thông tin “trình duyệt lạ”, “yêu cầu từ phiên mới” hoặc “từ thiết bị người dùng không nhận ra” giúp người dùng **quyết định từ chối**. Nó là tín hiệu giảm chấp thuận nhầm, không phải một nhân tố xác thực độc lập.

**Nguyên tắc:** hiển thị thông tin nguồn kèm nhãn mức tin cậy, không để metadata dễ giả mạo tự quyết định cho phép đăng nhập.

## 7. Mẫu màn hình phê duyệt có ngữ cảnh

Ví dụ cho **một yêu cầu đăng nhập hợp lệ**:

~~~text
YÊU CẦU ĐĂNG NHẬP

Dịch vụ:         Cổng công việc
Tài khoản:       m***@example.invalid
Tổ chức:         Nhóm vận hành A
Thao tác:        Đăng nhập

Thiết bị yêu cầu:
  Trình duyệt:   Chrome trên Windows (tự khai)
  Thiết bị:      Máy tính chưa được nhận diện
  Vị trí IP:     Hà Nội, ước lượng
  Thời điểm:     10:24

Mã đối chiếu:    42
Hết hạn sau:     00:40

Bạn có vừa yêu cầu thao tác này không?

[TỪ CHỐI]   [CHẤP THUẬN]

Không phải bạn? [BÁO CÁO YÊU CẦU LẠ]
~~~

Các thông tin và con số chỉ là **minh họa**. Mã đối chiếu phải đến từ cơ chế xác minh của phiên thực; không cố định giá trị như ví dụ.

**Điểm thiết kế quan trọng:**

- **Loại thao tác** là dòng nổi bật, không chìm trong các trường metadata.
- **Định danh tài khoản** đủ rõ cho trường hợp nhiều tài khoản/tenant.
- **Thiết bị yêu cầu** được phân biệt với **điện thoại đang phê duyệt**.
- **Thời gian và hạn dùng** giúp người dùng nhận ra yêu cầu cũ.
- **Từ chối/Báo cáo** hiển thị rõ ràng, không bị thiết kế làm khó để khuyến khích chấp thuận.
- Với hành động có giá trị cao, thêm **chi tiết giao dịch** và cơ chế ràng buộc tương ứng, không dùng cùng màn hình đăng nhập chung chung.

### 7.1. Không để “Chấp thuận” là đường đi mặc định

Tránh:

- Đặt nút Chấp thuận quá nổi bật trong khi Từ chối gần như vô hình.
- Để người dùng chấp thuận chỉ bằng **nhấn vào banner** trên màn hình khóa.
- Tự xác nhận sau một khoảng thời gian hoặc khi thông báo đã được mở.
- Đưa ra nhiều yêu cầu không gắn tên tài khoản, khiến người dùng chọn bừa.
- Dùng câu ép buộc “Hãy bấm Accept để tiếp tục dùng tài khoản” cho yêu cầu mà người dùng không khởi tạo.

Một giao diện tốt làm cho **từ chối yêu cầu lạ trở thành thao tác bình thường và an toàn**, không gây cảm giác người dùng làm sai.

## 8. Luồng xác thực an toàn từ máy chủ đến thiết bị

Một ví dụ luồng thiết kế:

~~~text
1. Client gửi yêu cầu thực hiện hành động X trên tài khoản U
                        |
                        v
2. Verifier xác định:
      U, tenant, action X, ngữ cảnh được xác minh,
      challenge_id, nonce, hạn dùng, policy
                        |
                        v
3. Gửi push: "Có yêu cầu mới" (không mang bí mật)
                        |
                        v
4. Ứng dụng xác thực đã đăng ký kết nối tới verifier
   qua kênh được bảo vệ để lấy chi tiết yêu cầu
                        |
                        v
5. App hiển thị đúng account, action và device context
   + yêu cầu user presence/verification nếu policy cần
                        |
                        v
6. App gửi phản hồi phê duyệt/từ chối có xác thực
   và ràng buộc với đúng challenge/account/action
                        |
                        v
7. Verifier kiểm tra:
      authenticator, challenge, action, freshness,
      trạng thái chưa dùng và policy liên quan
                        |
                        v
8. Chỉ thực thi hành động hoặc cấp phiên đúng yêu cầu
   khi mọi kiểm tra đạt; ghi audit phù hợp
~~~

Trong thiết kế này, **dịch vụ gửi push chỉ báo có sự kiện**, còn ứng dụng được tin cậy lấy dữ liệu từ verifier qua một kênh riêng được xác thực. Điều này giảm việc phụ thuộc vào nội dung thông báo do hệ điều hành/nhà cung cấp push có thể hiển thị, trì hoãn hoặc cắt ngắn.

### 8.1. Dữ liệu ngữ cảnh mẫu

~~~json
{
  "request_id": "req-example-1042",
  "account_hint": "m***@example.invalid",
  "tenant": "Nhom van hanh A",
  "action": "sign_in",
  "service": "Cong cong viec",
  "initiating_device": {
    "os_hint": "Windows",
    "browser_hint": "Chrome",
    "recognized": false,
    "ip_location_approximate": "Ha Noi"
  },
  "issued_at": "<server-timestamp>",
  "expires_at": "<server-timestamp>",
  "challenge_reference": "<unpredictable-request-reference>"
}
~~~

Đây là **minh họa cấu trúc dữ liệu**, không phải schema chuẩn hay dữ liệu đủ để tự triển khai xác thực. Trường `os_hint`/`browser_hint` chỉ là gợi ý; verifier phải lưu bản ghi đáng tin của yêu cầu và **không chấp nhận đối tượng JSON client gửi lên như nguồn sự thật để ghi nhận hành động đã được duyệt**.

### 8.2. Ràng buộc phê duyệt vào đúng yêu cầu

Những thuộc tính phía verifier cần kiểm tra ở mức thích hợp với cơ chế:

| Thuộc tính | Vì sao quan trọng |
| --- | --- |
| **Tài khoản/tenant** | Không dùng phê duyệt của tài khoản A để cấp phiên cho B |
| **Request/challenge ID và nonce** | Phản hồi chỉ hợp lệ cho yêu cầu mới, chống phát lại |
| **Authenticator đã đăng ký** | Không tin một phản hồi không đến từ đúng credential |
| **Thao tác/mục đích** | Phê duyệt đăng nhập không phải phê duyệt xóa MFA hay chuyển tiền |
| **Nội dung giao dịch quan trọng** | Không đổi người nhận/số tiền/quyền sau khi người dùng chấp thuận |
| **Hạn dùng/trạng thái** | Chỉ xử lý yêu cầu đang chờ, chưa hết hạn và chưa được dùng |
| **Bằng chứng bảo mật** | Chữ ký/MAC/cơ chế xác thực và user verification khi chính sách yêu cầu |

**Không đủ** nếu app hiển thị “Đăng nhập tài khoản A”, nhưng phản hồi gửi về chỉ là `approved: true` và máy chủ tự gắn nó với “yêu cầu mới nhất của user”. Khi có nhiều yêu cầu đồng thời, sai lầm này dễ dẫn đến **phê duyệt lệch phiên**.

## 9. Chống chọn nhầm khi nhiều yêu cầu xuất hiện

Một người có thể mở hai trình duyệt, hai máy hoặc một kẻ tấn công liên tục kích hoạt yêu cầu MFA. Nếu ứng dụng chỉ hiện danh sách **“Request 1 / Request 2”** mà không có ngữ cảnh, người dùng có thể chấp thuận yêu cầu sai.

Thiết kế an toàn hơn:

1. Mỗi yêu cầu có **mã định danh nội bộ duy nhất, không dự đoán dễ dàng** và được gắn với đúng phiên khởi tạo.
2. Hiển thị riêng từng yêu cầu với **tài khoản, thao tác, thiết bị và thời điểm**.
3. Có cơ chế **hủy và hết hạn** rõ ràng; thông báo đến chậm không mở lại yêu cầu cũ.
4. Khi bấm Chấp thuận, hệ thống phải **xác minh chính request_id đó**, không suy đoán bằng timestamp hoặc “pending request gần nhất”.
5. Xử lý **đồng thời** có kiểm soát: một yêu cầu chỉ chuyển trạng thái được chấp nhận một lần, không cho hai phản hồi trái ngược cùng tạo hiệu lực.

### 9.1. Vòng đời trạng thái

~~~text
     CREATED
        |
        v
     PENDING
      / |  \
     /  |   \
    v   v    v
APPROVED DENIED EXPIRED
    |            |
    v            |
CONSUMED         |
    |            |
    +------------+
        Kết thúc
~~~

`APPROVED` chỉ nên dẫn đến cấp phiên/thực thi khi **toàn bộ policy và điều kiện ràng buộc vẫn hợp lệ**. Khi request đã `DENIED`, `EXPIRED`, `CANCELLED` hoặc `CONSUMED` thì phản hồi đến muộn phải bị từ chối. Các bước chuyển trạng thái cần nhất quán khi xử lý nhiều request song song.

## 10. Number matching: tăng đối chiếu, không phải lá chắn tuyệt đối

**Number matching** thường yêu cầu người dùng xem một số ngắn trên thiết bị khởi tạo rồi nhập/chọn số đó trong ứng dụng phê duyệt. Mục tiêu là khiến người dùng **chủ động đối chiếu một yêu cầu cụ thể**, thay vì chỉ bấm “Có” với thông báo đến bất ngờ.

~~~text
Thiết bị đang đăng nhập          Điện thoại phê duyệt

Mã đối chiếu: 42           ->     Nhập/chọn mã: __

Người dùng so khớp và kiểm tra tài khoản,
thao tác, nguồn thiết bị trước khi chấp thuận
~~~

**Những gì number matching giúp giảm:**

- Bấm đồng ý một cách tự động khi nhận thông báo lạ.
- Chấp thuận nhầm giữa các yêu cầu gần nhau nếu cơ chế gắn đúng request.
- Một số kiểu *MFA bombing/push fatigue* dựa vào phản xạ nhấn Approve.

**Những gì nó không tự giải quyết:**

- Trang phishing đang chuyển tiếp yêu cầu thời gian thực có thể hiển thị số của phiên do kẻ tấn công khởi tạo.
- Thiết bị đăng nhập bị mã độc có thể trình bày ngữ cảnh giả hoặc dùng phiên đã xác thực.
- Nếu verifier không ràng buộc mã với đúng request/account/action, đối chiếu số trên UI có thể bị vô hiệu.
- Number matching **không tự biến push thông thường thành FIDO/WebAuthn phishing-resistant**.

Vì vậy cần kết hợp number matching với **chi tiết ngữ cảnh**, bảo vệ authenticator, kiểm tra phía verifier và phương thức xác thực mạnh hơn cho rủi ro cao.

## 11. Push fatigue và yêu cầu không được người dùng khởi tạo

Một người liên tục nhận thông báo phê duyệt có thể mệt mỏi, nhầm lẫn hoặc bị lừa tin rằng đây là sự cố cần “bấm đồng ý để dừng”. Hệ thống phải coi **yêu cầu bất thường là tín hiệu rủi ro**, không phải lý do thúc ép người dùng.

| Rủi ro | Phòng vệ khả thi |
| --- | --- |
| Nhiều push trong thời gian ngắn | Giới hạn tốc độ và số yêu cầu đang chờ; có thể gộp cảnh báo |
| Người dùng nhận yêu cầu không chủ động | Chỉ dẫn rõ **Từ chối/Báo cáo**; không chấp thuận |
| Cố tình làm phiền/khóa tài khoản bằng yêu cầu giả | Phân biệt giới hạn phía nguồn và chính sách tài khoản để tránh bị lợi dụng gây từ chối dịch vụ |
| Yêu cầu từ IP/thiết bị bất thường | Tăng yêu cầu xác minh, giám sát và điều tra phù hợp |
| Gửi lại push nhiều lần cho một challenge | Không tạo thêm các yêu cầu phê duyệt độc lập; giữ binding và hạn dùng |
| Hỗ trợ viên bảo người dùng “bấm Approve” | Quy trình hỗ trợ phải **không yêu cầu** phê duyệt một yêu cầu mà người dùng không chủ động khởi tạo |

### 11.1. Cần làm gì khi thấy yêu cầu lạ?

Hướng dẫn dễ nhớ dành cho người dùng:

1. **Không chấp thuận** yêu cầu không phải do mình vừa tạo.
2. Chọn **Từ chối** hoặc **Báo cáo yêu cầu lạ** nếu có.
3. Mở dịch vụ bằng **đường truy cập đã biết** để kiểm tra hoạt động đăng nhập gần đây.
4. Nếu có dấu hiệu bị lộ mật khẩu/chiếm tài khoản, thay đổi thông tin xác thực từ **thiết bị đáng tin** và làm theo hướng dẫn ứng cứu.
5. Không đọc mã, số đối chiếu hoặc làm theo yêu cầu phê duyệt do người tự xưng là hỗ trợ viên gửi tới.

**Từ chối không phải lỗi của người dùng.** Hệ thống nên xác nhận việc từ chối và chỉ dẫn bước tiếp theo một cách rõ ràng.

## 12. “Từ chối” và “Báo cáo” không nên là một hành động mơ hồ

Hai thao tác có tác dụng khác nhau:

- **Từ chối (Deny):** đánh dấu yêu cầu hiện tại không được chấp nhận, không cấp phiên/hành động tương ứng.
- **Báo cáo đáng ngờ (Report suspicious):** từ chối yêu cầu và báo một sự kiện an ninh để có thể kích hoạt cảnh báo, giới hạn tạm thời, đánh giá thêm hoặc liên hệ người dùng qua kênh phù hợp.

Không nhất thiết mọi cú bấm Từ chối đều đồng nghĩa tài khoản đã bị chiếm. Có thể người dùng mở nhầm tab hoặc tự hủy đăng nhập. Nhưng khi họ chủ động chọn **“Không phải tôi”**, tín hiệu đó cần được xử lý riêng thay vì chỉ lưu “status=denied”.

**Tránh khóa vĩnh viễn tài khoản chỉ từ một yêu cầu giả**: kẻ tấn công có thể dùng việc gửi push để gây từ chối dịch vụ. Chính sách ứng phó nên cân bằng giữa bảo vệ và khả năng khôi phục, kèm bằng chứng đủ để phân biệt sự cố thật.

## 13. Bảo vệ ứng dụng phê duyệt và phiên sau xác thực

Hiển thị đúng thông tin là một lớp bảo vệ quan trọng, nhưng **chưa đủ** nếu ứng dụng phê duyệt bị chiếm hoặc phản hồi không được xác thực.

Những điểm cần kiểm tra:

1. **Authenticator đã được đăng ký an toàn:** thiết bị/credential được gắn với đúng tài khoản, không thể thêm mới qua một quy trình recovery yếu.
2. **Kênh giữa app và verifier được bảo vệ:** dữ liệu hiển thị phải từ nguồn có thể xác minh, không chỉ từ một payload push thiếu tin cậy.
3. **Người dùng được xác minh khi cần:** yêu cầu mở khóa ứng dụng, PIN hoặc sinh trắc/UV theo thiết kế; không đồng nhất mở màn hình khóa với bằng chứng verifier nhận được.
4. **Phản hồi gắn với yêu cầu thật:** bảo vệ chống giả mạo, dùng lại và chuyển sang tài khoản khác.
5. **Không cấp thêm quyền ngoài phạm vi:** phê duyệt đăng nhập không tự cấp quyền quản trị hay cho đổi authenticator.
6. **Phiên được bảo vệ sau MFA:** session cookie/token, thời hạn, thu hồi và xác thực lại cho tác vụ nhạy cảm vẫn cần kiểm soát riêng.

### 13.1. Push có nhất thiết là yếu tố sở hữu không?

**Không phải mọi thông báo push đều là MFA.** Nếu ứng dụng phê duyệt chỉ gửi một API request không chứng minh quyền sử dụng authenticator đã đăng ký, hoặc một session đăng nhập cũ bị lạm dụng để bấm Approve mà không có bảo vệ thích hợp, mức bảo đảm có thể khác rất nhiều so với bộ xác thực mật mã có key binding và xác minh người dùng.

Số lượng màn hình, thông báo và nút bấm **không thay thế việc phân loại yếu tố và bằng chứng verifier thực sự kiểm tra**.

## 14. Đánh giá ranh giới tin cậy của thông tin hiển thị

Thông tin người dùng nhìn thấy có thể đến từ nhiều nơi. Thiết kế tốt cần phân biệt:

~~~text
Client khởi tạo yêu cầu
  |
  +-- User-Agent/tên máy/IP client ---> Dữ liệu quan sát, có thể sai
  |
  +-- Loại thao tác được yêu cầu ------> Verifier kiểm tra và chuẩn hóa
                                         |
                                         v
                                Bản ghi yêu cầu đáng tin
                                         |
                                         v
                                App phê duyệt đã đăng ký
                                         |
                                         v
                                Người dùng đối chiếu
                                         |
                                         v
                              Phản hồi có xác thực/binding
                                         |
                                         v
                                Verifier kiểm tra lại
~~~

Ví dụ, client gửi `device_name = "Laptop cua toi"` không làm tên đó đáng tin. Dịch vụ nên dựa vào **danh tính thiết bị đã được đăng ký hoặc chứng minh** khi có, và chỉ dùng tên tự khai làm thông tin bổ sung. Tương tự, dịch vụ không nên tin chuỗi `action = "safe-login"` do client tự đặt để che một thay đổi quyền ở phía server.

Với ngữ cảnh giao dịch, nguồn đáng tin phải phản ánh **giá trị cuối mà máy chủ sẽ thực thi**; không đủ nếu ứng dụng phê duyệt chỉ hiển thị bản mô tả do một trình duyệt có thể bị chiếm tự gửi.

## 15. Khi nào cần cơ chế mạnh hơn push thông thường?

| Mức rủi ro/tình huống | Hướng thiết kế |
| --- | --- |
| Đăng nhập vào tài khoản phổ thông | Push có ngữ cảnh, verifier binding, giới hạn spam, Deny/Report rõ ràng |
| Đăng nhập vào dữ liệu nhạy cảm | Ưu tiên MFA mạnh, kiểm tra thiết bị và chính sách phiên phù hợp |
| Tài khoản quản trị/đặc quyền cao | Cân nhắc **xác thực mật mã kháng phishing** và xác minh người dùng; hạn chế fallback yếu |
| Đổi recovery email, xóa yếu tố MFA, thêm thiết bị | **Step-up authentication** và xác minh rõ hành động; audit và cảnh báo |
| Cấp quyền quan trọng hoặc duyệt giao dịch giá trị cao | Phê duyệt **ràng buộc với đúng nội dung hành động**, kênh hiển thị đáng tin |
| Thiết bị khởi tạo bị nghi xâm nhập | Không xem push như bảo đảm endpoint sạch; tăng kiểm soát, cô lập/điều tra theo chính sách |

**Xác thực kháng phishing** như WebAuthn/FIDO2 được thiết kế với ràng buộc mật mã với dịch vụ/origin, khác với việc chỉ thêm số đối chiếu vào push. Đồng thời, xác thực mạnh ở login vẫn phải đi cùng bảo vệ phiên, recovery và các hành động sau đăng nhập.

## 16. Hướng dẫn thiết kế UX: rõ ràng, bảo mật và tiếp cận được

Mục tiêu không phải nhồi càng nhiều dữ liệu càng tốt; **đặt những dữ liệu quyết định lên trước**, giải thích mức tin cậy và bảo đảm người dùng có thể thao tác an toàn.

### 16.1. Thứ tự ưu tiên hiển thị

1. **Loại hành động** (đăng nhập, cấp quyền, thay MFA, giao dịch...) — bằng ngôn ngữ dễ hiểu.
2. **Tài khoản và dịch vụ/tổ chức** — đủ để phân biệt giữa các tài khoản.
3. **Nguồn yêu cầu** — thiết bị/ứng dụng, thời điểm, thông tin vị trí với nhãn “ước lượng”.
4. **Chi tiết tác vụ** — người nhận, phạm vi cấp quyền, số tiền... nếu là hành động cần phê duyệt nội dung.
5. **Mã đối chiếu/hạn dùng** — khi giao thức có sử dụng.
6. **Hành động an toàn** — Từ chối, Chấp thuận, Báo cáo yêu cầu lạ.

### 16.2. Khả năng tiếp cận

- Nhãn hành động phải đủ rõ cho **trình đọc màn hình**, không chỉ dựa vào màu sắc hoặc vị trí nút.
- Văn bản quan trọng không bị cắt khi phóng to chữ, đổi ngôn ngữ hoặc thiết bị màn hình nhỏ.
- Vị trí nút tránh gây bấm nhầm; có mô tả tác động khi phê duyệt.
- Không yêu cầu nhớ quá nhiều số/ký tự nếu người dùng có thể đối chiếu thông qua một giao diện an toàn dễ đọc.
- Hạn dùng cần hợp lý theo threat model, không tạo áp lực khiến người dùng **bấm vội**.

**Độ rõ ràng là kiểm soát bảo mật:** một cơ chế có đủ dữ liệu nhưng quá khó hiểu cũng có thể dẫn tới phê duyệt sai.

## 17. Ma trận kiểm thử chức năng và bảo mật

Mỗi ca kiểm thử cần kiểm tra **UI hiển thị gì** và **verifier thực sự chấp nhận điều gì**. Chỉ test màn hình push trông đẹp là chưa đủ.

| ID | Tình huống lab | Kỳ vọng |
| --- | --- | --- |
| **T1** | Một tài khoản, một yêu cầu đăng nhập hợp lệ | Hiện đúng tài khoản, hành động, thiết bị khởi tạo; chỉ cấp phiên sau phê duyệt hợp lệ |
| **T2** | Hai tài khoản của một người dùng | Mỗi yêu cầu có định danh/tenant rõ; không phê duyệt chéo |
| **T3** | Hai yêu cầu đến cùng lúc | Chọn yêu cầu nào chỉ duyệt yêu cầu đó; không chọn “mới nhất” tùy tiện |
| **T4** | Metadata client khai tên máy gây hiểu nhầm | UI gắn nhãn nguồn dữ liệu hoặc dùng thuộc tính đã xác minh; không coi tên là bằng chứng tin cậy |
| **T5** | Người dùng không khởi tạo yêu cầu | Deny/Report hiện rõ; không cấp phiên, ghi sự kiện rủi ro |
| **T6** | Push đến chậm sau khi yêu cầu hết hạn | Không thể mở lại hoặc phê duyệt request cũ |
| **T7** | Gửi lại phản hồi phê duyệt đã dùng | Verifier từ chối replay, không cấp thêm phiên |
| **T8** | Phê duyệt đăng nhập rồi thử áp dụng cho yêu cầu đổi MFA | Verifier từ chối do khác action/request |
| **T9** | Có mã đối chiếu nhưng chọn số không khớp | Không hoàn tất phê duyệt |
| **T10** | Rất nhiều yêu cầu push trong thời gian ngắn | Có giới hạn tốc độ, kiểm soát spam, không khóa vô lý tài khoản |
| **T11** | Màn hình khóa và thông báo hệ điều hành | Không lộ email đầy đủ hoặc chi tiết nhạy cảm khi chưa mở app |
| **T12** | Bị từ chối hoặc hủy bởi thiết bị yêu cầu | Yêu cầu chuyển terminal state, thông báo cũ không còn hiệu lực |
| **T13** | Giao dịch thay đổi sau lúc người dùng xem | Bằng chứng cũ không chấp nhận cho nội dung mới |
| **T14** | Thu hồi thiết bị phê duyệt đã đăng ký | Thiết bị bị thu hồi không thể phê duyệt request mới |
| **T15** | Thiết bị offline hoặc không nhận push | Có timeout và phương án khôi phục được bảo vệ; không âm thầm bỏ MFA |
| **T16** | Trình đọc màn hình/phóng to/đa ngôn ngữ | Nội dung quan trọng và lựa chọn Deny/Approve dễ hiểu, không bị ẩn |

Thử nghiệm chỉ sử dụng **tài khoản, thiết bị, dữ liệu và hệ thống lab được cấp quyền**. Với các ca replay/đồng thời, đánh giá điều kiện trạng thái và bằng chứng hợp lệ trong môi trường thử nghiệm, không cần thử chiếm tài khoản thực.

### 17.1. Các bất biến cần giữ

- Không có **bằng chứng phê duyệt đúng** → không cấp phiên/thực thi tác vụ.
- Phê duyệt cho **request A** → không có hiệu lực cho **request B**.
- Phê duyệt **đăng nhập** → không có hiệu lực cho **đổi MFA/chuyển tiền**.
- Phê duyệt **giao dịch X** → không được đổi thành **giao dịch Y** sau đó.
- Yêu cầu **hết hạn, bị từ chối, bị hủy hoặc đã dùng** → không thể hoàn tất lần nữa.
- Thông tin **thiết bị/vị trí tự khai** → không được dùng như sự thật bảo mật không cần kiểm chứng.
- Báo cáo yêu cầu lạ → có khả năng điều tra và phản hồi phù hợp; không làm lộ secret.

## 18. Nhật ký, giám sát và ứng cứu

Để điều tra một yêu cầu push bị chấp thuận sai hoặc bị spam, nên ghi **sự kiện**, không ghi bí mật:

| Trường audit | Mục đích |
| --- | --- |
| Request ID, thời điểm tạo/hết hạn | Xác định yêu cầu cụ thể và cửa sổ hiệu lực |
| Tài khoản/tenant, loại hành động | Tránh nhầm tài khoản và mục đích |
| Thiết bị khởi tạo và mức tin cậy dữ liệu | Tái dựng ngữ cảnh mà người dùng đã thấy |
| Authenticator đã xử lý (định danh nội bộ) | Kiểm tra đúng bộ xác thực được đăng ký |
| Kết quả Approve/Deny/Report/Expired | Phân biệt phê duyệt hợp lệ và sự kiện đáng ngờ |
| Phương thức xác minh, trạng thái binding/UV khi phù hợp | Đánh giá điều kiện chính sách thực sự đạt |
| Số lượng yêu cầu theo cửa sổ thời gian | Phát hiện push fatigue hoặc hành vi bất thường |
| Phiên/tác vụ phát sinh sau phê duyệt | Kiểm tra kết quả và truy vết sự cố |

Không ghi raw private key, mã OTP đang hiệu lực, session token, dữ liệu giao dịch nhạy cảm không cần thiết hoặc payload xác thực ở dạng có thể tái sử dụng. Giới hạn quyền truy cập, thời hạn lưu và khả năng kết nối log với dữ liệu định danh theo chính sách riêng tư.

### 18.1. Runbook khi người dùng báo “Tôi không đăng nhập”

1. Xác định **request ID, tài khoản và thời điểm** của push bị báo.
2. Xác nhận yêu cầu bị từ chối/đã hết hạn hoặc dừng theo cơ chế của hệ thống; không gợi ý bấm Approve.
3. Kiểm tra **có phiên mới nào được cấp** và có tác vụ nhạy cảm nào đã thực hiện không.
4. Đối chiếu nhiều yêu cầu liên tiếp, nguồn kết nối và trạng thái authenticator.
5. Nếu nghi lộ mật khẩu hoặc chiếm tài khoản, hướng dẫn đổi thông tin xác thực trên **thiết bị/kênh đáng tin**, thu hồi phiên cần thiết và kiểm tra thiết bị đã đăng ký.
6. Nếu nghi thiết bị phê duyệt bị chiếm, đánh giá khả năng dùng credential trái phép, thu hồi/đăng ký lại theo chính sách.
7. Ghi kết luận, thông báo cho chủ tài khoản và điều chỉnh kiểm soát để hạn chế tái diễn.

Không đồng nhất một yêu cầu push lạ với việc tài khoản **chắc chắn đã bị xâm nhập**; đó là tín hiệu cần xác minh. Ngược lại, không coi việc người dùng bấm **Deny** là bằng chứng chắc chắn không có phiên nào khác bị lạm dụng.

## 19. Ba tình huống vận dụng

### Tình huống A — Thông báo thiếu tài khoản

Một nhân viên có tài khoản cá nhân và công việc dùng cùng authenticator. Điện thoại hiển thị “Approve sign-in” mà không có định danh tài khoản; máy tính làm việc đang đăng nhập vào tài khoản công việc, còn một yêu cầu đăng nhập trái phép tới tài khoản cá nhân được gửi gần cùng lúc.

**Phân tích:** hai yêu cầu dễ bị nhầm. Giao diện phải hiển thị **tài khoản/tenant, loại thao tác, thiết bị khởi tạo và thời điểm** cho từng request; backend không được gộp phê duyệt vào request gần nhất.

### Tình huống B — Metadata thiết bị gây tin tưởng sai

Một push hiện “Yêu cầu từ Laptop của bạn — Hà Nội”. Nhưng tên máy do client tự khai và vị trí được ước lượng từ IP có thể sai. Người dùng nghĩ đây chắc chắn là thiết bị quen thuộc.

**Phân tích:** UI phải ghi rõ **tín hiệu tự khai/ước lượng** và trạng thái thiết bị đã được xác minh nếu có. Không dùng những metadata này làm bằng chứng xác thực độc lập.

### Tình huống C — Phê duyệt giao dịch sai nội dung

Một ứng dụng ngân hàng dùng push hiển thị “Xác nhận giao dịch” và chỉ cho chọn Approve. Người dùng không thấy số tiền hoặc người nhận.

**Phân tích:** đây không phải phê duyệt giao dịch có ngữ cảnh đầy đủ. Với tác vụ có giá trị, cần hiển thị **những trường quan trọng nhất** và dùng bằng chứng được **ràng buộc với đúng nội dung cuối** mà máy chủ sẽ thực thi. Nếu nội dung thay đổi, phải xác nhận lại.

## 20. Bài tập thực hành

**Bài 1 — Thiết kế lại màn hình.** Một push chỉ có “Login attempt detected — Allow / Deny”. Hãy viết lại thành màn hình có tài khoản, dịch vụ, thao tác, thiết bị khởi tạo, thời gian, trạng thái tin cậy, mã đối chiếu (nếu có), Deny và Report.

**Bài 2 — Xếp mức tin cậy.** Phân loại các trường sau thành **được verifier kiểm chứng**, **quan sát được nhưng không xác định chắc nguồn vật lý** và **do client tự khai**: User-Agent, tên thiết bị, IP nguồn, tenant được xác thực, device credential đã ràng buộc, vị trí ước lượng.

**Bài 3 — Phân tích race condition.** Hai yêu cầu đăng nhập vào cùng tài khoản diễn ra gần nhau. Người dùng chấp thuận yêu cầu từ thiết bị mình đang sử dụng. Hãy mô tả tại sao hệ thống không được lấy “request mới nhất” và những trạng thái/binding cần kiểm tra.

**Bài 4 — Phê duyệt hành động nhạy cảm.** Thiết kế nội dung push để thêm một khóa bảo mật mới hoặc cấp quyền quản trị. Nêu chính xác các trường UI phải hiển thị và các thuộc tính backend phải ràng buộc.

**Bài 5 — Tabletop chống push fatigue.** Người dùng nhận mười thông báo bất ngờ trong thời gian ngắn. Đề xuất trải nghiệm Deny/Report, rate limiting, log, cảnh báo và quy trình ứng cứu; giải thích vì sao không yêu cầu “bấm Accept để dừng”.

**Bài 6 — Phân tích giới hạn number matching.** Một trang giả chuyển tiếp yêu cầu xác thực thời gian thực. Hãy giải thích number matching giảm bấm nhầm ra sao nhưng vì sao không tự tạo phishing resistance.

**Bài 7 — Quyền riêng tư.** So sánh thông tin nên xuất hiện trên màn hình khóa với thông tin chỉ nên hiển thị sau khi mở ứng dụng phê duyệt.

## 21. Câu hỏi tự kiểm tra

**Hỏi:** Vì sao thông báo “Approve sign-in?” không đủ?

**Đáp:** Người dùng chưa biết **tài khoản nào, thao tác nào và thiết bị/phiên nào** đang yêu cầu. Thiếu ngữ cảnh dễ dẫn đến chấp thuận nhầm, nhất là khi có nhiều tài khoản hoặc push fatigue.

**Hỏi:** Thiết bị khởi tạo và thiết bị phê duyệt có luôn là một không?

**Đáp:** Không. Thiết bị khởi tạo có thể là trình duyệt trên máy tính; thiết bị phê duyệt là điện thoại/authenticator đã đăng ký. Cũng có thiết kế cả hai bước trên cùng một thiết bị, cần đánh giá riêng.

**Hỏi:** Có nên tin hoàn toàn vào nhãn “Chrome trên Windows tại Hà Nội” không?

**Đáp:** Không. User-Agent có thể giả mạo, vị trí IP chỉ ước lượng và tên thiết bị có thể do client cung cấp. Đây là tín hiệu ngữ cảnh, không phải bằng chứng chắc chắn.

**Hỏi:** Number matching có làm push trở thành xác thực kháng phishing không?

**Đáp:** Không mặc nhiên. Nó giúp đối chiếu và giảm chấp thuận nhầm, nhưng có thể bị lừa trong một luồng phishing chuyển tiếp thời gian thực. Phương thức mật mã ràng buộc origin/RP như WebAuthn có mục tiêu bảo vệ khác.

**Hỏi:** Nếu hai yêu cầu đang chờ, có thể dùng một phê duyệt cho yêu cầu mới nhất không?

**Đáp:** Không. Phản hồi phải gắn với **đúng request/challenge**, tài khoản, thao tác và trạng thái. Chọn theo “gần nhất” có thể cấp quyền cho phiên không được người dùng duyệt.

**Hỏi:** Push “Thêm thiết bị mới” có thể chỉ hiển thị “Đăng nhập” không?

**Đáp:** Không nên. Đây là thao tác thay đổi cơ chế xác thực và quyền truy cập về sau, cần nói rõ loại thao tác và thông tin liên quan, đồng thời áp dụng step-up/binding phù hợp.

**Hỏi:** Chỉ gửi chi tiết đầy đủ trong payload push hệ điều hành có tốt không?

**Đáp:** Không nhất thiết. Màn hình khóa có thể làm lộ thông tin; ứng dụng nên mở kênh được bảo vệ để lấy chi tiết đáng tin và hiển thị sau kiểm soát truy cập phù hợp.

**Hỏi:** Phê duyệt đăng nhập thành công có chứng minh người dùng đã đồng ý chuyển tiền không?

**Đáp:** Không. Xác thực đăng nhập khác phê duyệt giao dịch. Với giao dịch nhạy cảm, cần hiển thị nội dung quan trọng và ràng buộc xác nhận với dữ liệu cuối được thực thi.

**Hỏi:** Có thể dùng thông báo push đã được gửi thành công làm bằng chứng xác thực không?

**Đáp:** Không. Push delivery chỉ chứng minh hạ tầng báo tin đã xử lý thông báo. Verifier phải kiểm tra **phản hồi có xác thực từ authenticator đã đăng ký** và mọi điều kiện ràng buộc/chính sách liên quan.

## 22. Tổng kết

Thiết kế phê duyệt qua push an toàn phải kết hợp **ngữ cảnh mà người dùng hiểu được** với **bằng chứng mà máy chủ kiểm tra được**:

1. **Tài khoản và tổ chức:** ai đang được xác thực?
2. **Thao tác cụ thể:** đăng nhập, thay authenticator, đổi thông tin khôi phục, cấp quyền hay giao dịch gì?
3. **Thiết bị/phiên khởi tạo:** nguồn nào, thông tin nào được xác minh và thông tin nào chỉ tự khai/ước lượng?
4. **Ràng buộc phía verifier:** đúng request, đúng tài khoản, đúng hành động, đúng authenticator, chưa hết hạn và chưa sử dụng.
5. **Quyết định an toàn:** từ chối, báo cáo, giới hạn spam, bảo vệ thông tin trên màn hình khóa và giữ khả năng ứng cứu.

**Ghi nhớ:** **Đừng yêu cầu người dùng “bấm Chấp thuận” mà không cho họ biết chính xác đang chấp thuận điều gì, cho tài khoản nào và từ thiết bị nào.** Nhưng cũng đừng nhầm một màn hình có nhiều chi tiết với xác thực mạnh: **thông tin hiển thị phải đúng nguồn, được ràng buộc với yêu cầu thực tế và được verifier xác minh**. Number matching và chi tiết ngữ cảnh giúp giảm sai sót; với tài khoản/giao dịch rủi ro cao, cần thêm các cơ chế mật mã, bảo vệ thiết bị, phiên và khôi phục phù hợp.
