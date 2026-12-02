# Vòng đời khóa bảo mật, thu hồi khóa khi mất thiết bị và ranh giới passkey đồng bộ

Một người dùng đăng ký khóa bảo mật để đăng nhập bằng FIDO2, sau đó làm mất chiếc khóa. Một người khác đăng ký passkey trên điện thoại, rồi nhận thấy passkey cũng sử dụng được trên máy tính bảng nhờ đồng bộ. Trong cả hai tình huống, câu hỏi quan trọng không chỉ là **“làm thế nào đăng nhập lại?”** mà còn là **“bằng chứng xác thực nào còn được dịch vụ chấp nhận, ai có thể dùng bản khóa còn tồn tại và thao tác thu hồi thực sự có hiệu lực ở đâu?”**

Khóa bảo mật và passkey sử dụng mật mã khóa công khai để giảm phụ thuộc vào mật khẩu và chống nhiều hình thức phishing. Tuy nhiên, **đăng ký, sử dụng, thay thế, thất lạc, thu hồi, khôi phục và ngừng sử dụng** đều là những giai đoạn có rủi ro. Đặc biệt, **xóa một passkey khỏi điện thoại**, **xóa một credential khỏi tài khoản dịch vụ**, **thu hồi các phiên đăng nhập** và **chặn tài khoản đồng bộ** là những hành động khác nhau; không được coi chúng tự động thay thế lẫn nhau.

Bài thuộc chương **FIDO2, passkey và sinh trắc học** trong module xác thực đa yếu tố. Nội dung là kiến thức an toàn thông tin tổng quát, không gắn với ngôn ngữ lập trình hay nhà cung cấp cụ thể.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vòng đời của **authenticator**, **WebAuthn credential** và **phiên đăng nhập**, đồng thời không nhầm ba đối tượng này với nhau.
2. Giải thích cách passkey/khóa bảo mật dùng **private key để ký** và **public key tại relying party để xác minh**, cùng vai trò của **user presence (UP)** và **user verification (UV)**.
3. Phân biệt **khóa bảo mật phần cứng**, **passkey gắn thiết bị** và **passkey có thể đồng bộ**, không suy luận chỉ từ hình dạng thiết bị.
4. Xác định ranh giới khi thu hồi: xóa credential ở dịch vụ, xóa bản khóa ở thiết bị, quản trị tài khoản đồng bộ và thu hồi phiên hiện có.
5. Lập runbook khi mất thiết bị theo các mức rủi ro: chỉ thất lạc, bị lấy cắp, mất máy đang mở khóa hoặc nghi tài khoản đồng bộ bị chiếm.
6. Thiết kế quy trình **đăng ký dự phòng, thay thiết bị, khôi phục, quản trị và kiểm toán** tránh tạo đường bypass MFA.
7. Phân tích tín hiệu **backup eligibility (BE)**, **backup state (BS)**, attestation và signature counter mà không gán cho chúng ý nghĩa vượt quá khả năng.
8. Xây bài kiểm thử thu hồi có chứng cứ, bao phủ cả những credential đã đồng bộ và các phiên đăng nhập đã được cấp trước đó.

## 2. Trước hết: “khóa bảo mật” chỉ cái gì?

Trong thảo luận MFA, từ *khóa* có thể chỉ hai đối tượng:

- **Thiết bị khóa bảo mật** (*security key/authenticator*): một vật hoặc môi trường cung cấp khả năng xác thực, ví dụ thiết bị FIDO2 cắm USB/NFC hoặc authenticator tích hợp điện thoại.
- **Khóa mật mã của credential**: cặp **private key/public key** được tạo để xác thực với một dịch vụ nhất định.

Với WebAuthn, dịch vụ xác thực (*relying party – RP*) thường lưu **credential ID**, **public key**, thông tin liên kết tài khoản và metadata cần thiết. **Private key** được giữ và sử dụng bởi authenticator hoặc hệ sinh thái quản lý passkey tương ứng.

~~~text
       Người dùng / authenticator                 Dịch vụ (RP)
                    |                                 |
          Tạo credential cho RP                        |
          private key + public key                      |
                    |--- public key, credential ID --->|
                    |                                 | Lưu thông tin đăng ký
                    |                                 |
        Khi đăng nhập: ký thử thách                     |
                    |<------ challenge mới ------------|
                    |------- assertion có chữ ký ----->|
                    |                                 | Kiểm tra khóa công khai,
                    |                                 | challenge, RP, origin,
                    |                                 | các cờ và chính sách
~~~

**Lưu ý:** có thể có nhiều credential khác nhau trong **một** authenticator, và một tài khoản dịch vụ có thể đăng ký **nhiều** authenticator. Với passkey được đồng bộ, **cùng một credential** có thể có bản sử dụng được trên nhiều thiết bị. Điều này khác với việc đăng ký nhiều credential độc lập.

### 2.1. Những từ dễ bị nhầm

| Thuật ngữ | Ý nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| **Authenticator** | Công cụ lưu/dùng credential và tạo bằng chứng | Một tài khoản người dùng |
| **Credential ID** | Định danh credential để RP tìm đúng public key | Số sê-ri chắc chắn của thiết bị vật lý |
| **Private key** | Thành phần mật mã cần bảo vệ và dùng ký | Mật khẩu hoặc mã OTP do RP cấp |
| **Public key** | Thành phần RP dùng xác minh chữ ký | Bí mật phải giấu như private key |
| **Passkey** | Credential đăng nhập dựa trên công nghệ FIDO/WebAuthn theo hệ sinh thái hỗ trợ | Mặc nhiên là khóa không thể đồng bộ |
| **UP** | Có sự hiện diện/tương tác theo cơ chế authenticator | Đã xác minh PIN/sinh trắc |
| **UV** | Authenticator đã xác minh người dùng cục bộ theo cơ chế được hỗ trợ | Thiết bị không có mã độc hoặc người dùng không thể bị lừa |
| **Session/token** | Quyền truy cập được cấp sau khi xác thực | Credential WebAuthn còn tồn tại |
| **Thu hồi ở RP** | Không chấp nhận một credential khi xác thực tài khoản đó | Xóa private key ở mọi thiết bị |

## 3. Vòng đời cần quản lý ở ba lớp

Thực tế có **ba vòng đời liên quan nhưng không trùng nhau**:

1. **Thiết bị/bộ xác thực:** mua hoặc cấp phát → khởi tạo → sử dụng → đổi chủ/mất/hỏng → xử lý khi ngừng dùng.
2. **Credential tại dịch vụ:** đăng ký → kích hoạt → dùng → giám sát → thay thế/thu hồi → không còn được chấp nhận.
3. **Phiên truy cập:** đăng nhập thành công → cấp session/token → sử dụng/step-up → hết hạn hoặc bị thu hồi.

~~~text
Thiết bị / authenticator
  Cấp phát -> Khởi tạo -> Đang dùng -> Mất/Hỏng/Thay -> Hủy/Trả
                 |            |
                 v            v
Credential ở relying party
  Tạo & ràng buộc -> Active -> Suspended? -> Revoked/Removed
                        |
                        v
Phiên đăng nhập
  Verified -> Session issued -> Active -> Expired/Revoked
~~~

**Hệ quả:** thu hồi credential **không tự chứng minh** các session/token được cấp từ trước đã bị chấm dứt. Tương tự, xóa passkey khỏi một thiết bị **không tự chứng minh** RP đã từ chối credential đó hoặc các thiết bị đồng bộ khác cũng đã xóa bản sao.

### 3.1. Bảng phân trách nhiệm

| Đối tượng | Ai thường quản lý? | Tác vụ chính |
| --- | --- | --- |
| Tài khoản và WebAuthn credential được phép đăng nhập | RP/dịch vụ | Đăng ký, liên kết, kiểm tra, vô hiệu hóa/loại bỏ credential |
| Private key gắn phần cứng | Authenticator/thiết bị hoặc đơn vị quản lý thiết bị | Bảo vệ khóa, khóa thiết bị, reset/xử lý vật lý khi thích hợp |
| Passkey đồng bộ | Authenticator và nhà cung cấp hệ sinh thái đồng bộ | Phân phối/khôi phục bản credential theo cơ chế của nhà cung cấp |
| Session, refresh token, trusted device state | RP, hệ thống quản lý phiên | Hết hạn, thu hồi, kiểm tra tác vụ nhạy cảm |
| Thiết bị thuộc tổ chức | Đơn vị quản lý thiết bị/IT | Cấp phát, kiểm kê, báo mất, khóa/xóa quản lý nếu khả dụng |

**Không có một thao tác “thu hồi tất cả” chung cho mọi hệ sinh thái.** Runbook cần chỉ rõ từng lớp và điều gì đã được xác minh.

## 4. Giai đoạn đăng ký: tạo đúng credential và ràng buộc đúng tài khoản

Một đăng ký WebAuthn an toàn thường gồm các bước khái niệm:

1. Người dùng truy cập dịch vụ qua **origin hợp lệ** và đã được xác minh đủ để thêm authenticator mới.
2. RP phát hành một **challenge ngẫu nhiên, tươi mới**, chỉ dùng cho đăng ký này và gắn với tài khoản/quy trình cụ thể.
3. Authenticator tạo credential tương ứng với **RP ID** và trả về dữ liệu đăng ký, public key cùng thông tin giao thức.
4. RP kiểm tra challenge, origin, RP ID và dữ liệu đăng ký theo WebAuthn/policy; xác định yêu cầu **UV** hoặc **attestation** nếu có.
5. RP lưu **credential ID, public key và metadata cần thiết**, ràng buộc với đúng tài khoản.
6. Hệ thống thông báo có authenticator mới, lưu audit và cập nhật danh mục phương thức khôi phục.

**Không được thêm credential mới chỉ vì người dùng gửi lên một public key bất kỳ**. Bước enrollment phải kiểm tra đúng giao thức, nguồn yêu cầu và quyền người đăng ký.

### 4.1. Thêm khóa mới là một thao tác nhạy cảm

Nếu kẻ tấn công đã chiếm một session, họ có thể cố gắng **đăng ký khóa của chính mình**. Vì vậy RP nên cân nhắc:

- Xác thực lại/step-up bằng phương thức đủ mạnh trước khi **thêm hoặc thay authenticator**.
- Ghi rõ **tài khoản, loại thao tác và credential sắp thêm** trong luồng xác nhận.
- Thông báo tới các kênh đã đăng ký, phát hiện thiết bị/địa điểm bất thường.
- Giới hạn quyền helpdesk và đường recovery; dùng phê duyệt bổ sung cho tài khoản đặc quyền.
- Không để cơ chế thêm credential trở thành cách **hạ cấp MFA**.

### 4.2. Đăng ký khóa dự phòng trước khi có sự cố

Một thiết kế thực tế là cho người dùng đăng ký **ít nhất một phương thức dự phòng mạnh, độc lập ở mức phù hợp**, chẳng hạn:

- Khóa bảo mật phần cứng thứ hai cất ở nơi được bảo vệ.
- Một passkey hoặc authenticator khác được đăng ký với cùng tài khoản sau xác minh thích hợp.
- Một quy trình phục hồi được phê duyệt, có kiểm toán, khi không còn bất kỳ authenticator nào.

**Không mặc định** passkey cùng tài khoản đồng bộ trên ba thiết bị là ba credential độc lập. Nó có thể là **một credential có nhiều bản sử dụng**. Nếu mục tiêu là khả năng dự phòng trước sự cố tài khoản đồng bộ, cần xem **phụ thuộc chung** chứ không chỉ đếm số thiết bị.

## 5. Ba mô hình cần phân biệt: khóa rời, passkey gắn thiết bị, passkey đồng bộ

| Đặc điểm | Khóa bảo mật rời | Credential gắn thiết bị | Passkey đồng bộ |
| --- | --- | --- | --- |
| **Ví dụ dạng sử dụng** | USB/NFC/BLE security key | Authenticator nền tảng hoặc phần cứng quản lý | Passkey manager/hệ sinh thái đồng bộ |
| **Private key** | Thường được bảo vệ tại khóa rời | Được ràng buộc với thiết bị/authenticator tương ứng | Có thể được phân phối/khôi phục theo chính sách nhà cung cấp |
| **Khi đổi máy** | Có thể tiếp tục dùng khóa rời nếu tương thích | Thường cần đăng ký credential mới hoặc quy trình chuyển theo hỗ trợ | Có thể xuất hiện trên máy mới sau đồng bộ |
| **Khi mất một thiết bị** | Cần xác định những credential đăng ký trên khóa đó | Thu hồi credential liên quan | Cần đánh giá cả bản sao khác và tài khoản đồng bộ |
| **Thu hồi riêng một thiết bị** | Thường khả thi bằng thu hồi các credential độc lập đã đăng ký trên khóa | Tùy RP quản lý credential riêng | Không thể mặc định thu hồi riêng một bản copy của cùng credential chỉ từ RP |
| **Ưu điểm** | Có thể tách vật lý khỏi máy đăng nhập, hỗ trợ kiểm soát vật lý | Có thể gắn với kiểm soát thiết bị rõ ràng | Thuận tiện và phục hồi tốt khi mất máy |
| **Rủi ro cần xem** | Mất khóa, PIN, backup, quản lý cấp phát | Thiết bị bị chiếm, quyền sử dụng khóa, phục hồi | Tài khoản đồng bộ, thêm thiết bị, khôi phục, nhiều bản khóa |

Đây là **mô hình phân tích**, không phải phân loại tuyệt đối theo hình thức. Một *platform authenticator* không mặc nhiên đồng bộ; một khóa vật lý không mặc nhiên đáp ứng tất cả chính sách UV; và một passkey có thể đồng bộ không tự đồng nghĩa private key đã lộ ra công khai.

### 5.1. Hai khái niệm dễ trộn lẫn

**Passkey đồng bộ:** cùng credential có thể được dùng ở nhiều thiết bị nhờ cơ chế của hệ sinh thái quản lý credential.

**Xác thực liên thiết bị (*cross-device authentication*):** máy tính đang đăng nhập yêu cầu một điện thoại/thiết bị khác **thực hiện xác thực từ xa trong phiên đó**. Cơ chế này có thể sử dụng QR, xác nhận khoảng cách và kết nối bảo vệ theo nền tảng; **không đồng nghĩa** private key được sao chép sang máy tính.

~~~text
A. Đồng bộ credential
 Điện thoại [credential K] <--- nhà cung cấp đồng bộ ---> Máy tính bảng [K]

B. Xác thực liên thiết bị
 Máy tính [khởi tạo đăng nhập] <--- luồng xác thực ---> Điện thoại [giữ K và ký]
 Máy tính không nhất thiết nhận bản sao private key
~~~

Một user có thể trải nghiệm “dùng passkey từ điện thoại trên máy tính” ở cả hai tình huống, nhưng **ranh giới lưu khóa và thu hồi khác nhau**.

## 6. Tín hiệu backup eligibility và backup state: dùng đúng ý nghĩa

WebAuthn có các cờ liên quan đến **backup eligibility (BE)** và **backup state (BS)** trong dữ liệu authenticator phù hợp với đặc tả. Về mặt khái niệm:

- **BE:** credential **có thuộc loại đủ điều kiện được sao lưu/đồng bộ** hay không theo thông tin mà authenticator báo.
- **BS:** authenticator báo credential **đang ở trạng thái được backup** tại thời điểm được phản ánh.

Những tín hiệu này giúp RP hiểu thêm đặc tính credential, nhưng **không thể xem chúng là danh sách thiết bị đang giữ private key**.

| Quan sát | Có thể gợi ý | Không chứng minh |
| --- | --- | --- |
| BE = 0 | Credential được báo không đủ điều kiện backup theo cơ chế đó | Toàn bộ hệ thống/thiết bị miễn nhiễm mọi tấn công |
| BE = 1 | Credential được báo có khả năng backup | Đã thực sự tồn tại bản sao trên thiết bị khác |
| BS = 1 | Authenticator báo trạng thái backup | Có chính xác bao nhiêu bản sao, đang ở thiết bị nào |
| BS = 0 | Chưa được báo ở trạng thái backup | Credential sẽ không bao giờ được backup |

Giá trị hợp lệ và quan hệ giữa BE/BS phải được diễn giải theo đặc tả; kiểm tra cả tính nhất quán khi xử lý assertion, không chấp nhận dữ liệu tùy tiện do client tự khai. Một số hệ thống có thể áp dụng chính sách rủi ro dựa trên loại credential, nhưng **chỉ riêng hai cờ này không đủ để xác nhận “khóa nằm trên đúng một thiết bị do công ty quản lý”**.

### 6.1. Attestation có thể hỗ trợ điều gì?

Trong những bối cảnh cần quản trị authenticator, **attestation** có thể giúp RP kiểm tra thuộc tính hoặc loại authenticator khi có bằng chứng và chuỗi tin cậy phù hợp. Tuy nhiên:

- Attestation không mặc nhiên bật hoặc được hỗ trợ theo chính sách của mọi trình duyệt/thiết bị.
- **AAGUID** thường giúp nhận biết loại/mẫu authenticator, **không phải số sê-ri duy nhất của từng thiết bị**.
- Attestation không tự chứng minh người chủ tài khoản là người đang cầm thiết bị ở mọi phiên.
- Việc thu thập dấu vết thiết bị/attestation phải cân nhắc quyền riêng tư, tính sẵn dùng và chính sách tổ chức.

Đối với chính sách bắt buộc khóa không đồng bộ hoặc thiết bị được quản lý, cần **kết hợp** loại authenticator được phép, cơ chế attestation phù hợp, quản lý thiết bị và chính sách enrollment; không gán khả năng kiểm soát thiết bị quá mức cho một trường metadata.

## 7. Trong lúc sử dụng: xác minh assertion, không chỉ thấy “đăng nhập thành công”

Một RP triển khai WebAuthn cần kiểm tra assertion theo giao thức và policy, bao gồm những nội dung cốt lõi:

1. **Credential ID** liên kết với tài khoản hoặc quá trình xác định tài khoản đúng.
2. **Challenge mới** do RP phát hành, đúng phiên/yêu cầu, còn hiệu lực và không bị dùng lại.
3. **RP ID hash** và **origin** phù hợp với dịch vụ được phép.
4. **Chữ ký** hợp lệ theo public key đã đăng ký, với đúng dữ liệu được bảo vệ.
5. **User presence (UP)** và **user verification (UV)** khi chính sách yêu cầu.
6. Những trường bổ sung như **user handle**, backup flags, signature counter và các chính sách kiểm soát credential khác khi áp dụng.
7. Trạng thái credential tại RP còn **active/được phép dùng**.

**Không tự viết lại giao thức mật mã chỉ từ sơ đồ**. Các sản phẩm thực tế nên sử dụng thư viện xác minh WebAuthn được kiểm thử và triển khai các điều kiện theo đặc tả/phiên bản chính sách đang áp dụng.

### 7.1. Sinh trắc học mở khóa credential nhưng không thay public key

Trong nhiều triển khai passkey, vân tay/khuôn mặt hoặc PIN là cơ chế **xác minh người dùng cục bộ (UV)** để authenticator cho phép dùng private key. RP thường kiểm tra bằng chứng giao thức/UV, chứ **không cần nhận mẫu vân tay hay ảnh khuôn mặt thô** để xác minh WebAuthn.

Hai vấn đề riêng:

- **UP** biểu thị sự hiện diện/tương tác phù hợp, không có nghĩa PIN/sinh trắc đã được kiểm tra.
- **UV** biểu thị authenticator đã xác minh người dùng cục bộ, nhưng không tự chứng minh thiết bị không có mã độc hoặc phiên sau đăng nhập không bị chiếm.

### 7.2. Signature counter và passkey đồng bộ

Một số authenticator sử dụng **signature counter** để hỗ trợ phát hiện trường hợp credential được nhân bản hoặc sử dụng không nhất quán. Tuy nhiên, với passkey có thể đồng bộ hoặc những authenticator đặt counter bằng 0/không tăng, giá trị counter có thể **không cho phép phân biệt đáng tin cậy thiết bị nào đã ký**.

Vì vậy:

- Không khẳng định “counter không tăng = chắc chắn khóa bị đánh cắp”.
- Không khẳng định “counter tăng đều = chắc chắn chỉ có một bản private key”.
- Khi có bất thường, cần kết hợp lịch sử xác thực, thuộc tính credential và tín hiệu rủi ro.
- Không dùng signature counter làm **cơ chế thu hồi riêng từng bản sao passkey đồng bộ**.

## 8. Kiểm kê: tài khoản có những credential nào?

Giao diện quản lý bảo mật nên giúp người dùng hoặc quản trị viên được cấp quyền thấy:

| Trường gợi ý | Giá trị sử dụng | Hạn chế |
| --- | --- | --- |
| Tên dễ nhận biết do người dùng đặt | “Khóa dự phòng ở két”, “Điện thoại cá nhân” | Có thể sai hoặc chưa được cập nhật khi đổi thiết bị |
| Ngày đăng ký | Đối chiếu với sự kiện enrollment | Không chứng minh thiết bị hiện ở đâu |
| Lần sử dụng gần nhất | Hỗ trợ nhận biết credential không dùng | Với bản đồng bộ, không biết chắc bản sao vật lý nào |
| Loại/đặc tính authenticator theo metadata phù hợp | Đối chiếu policy | Không suy ra tính duy nhất thiết bị |
| BE/BS khi khả dụng | Biết tín hiệu backup/sync | Không liệt kê số bản sao/thiết bị |
| Trạng thái credential | Active, revoked, removed | Khác trạng thái session hiện tại |
| Phương thức dự phòng | Tránh khóa tài khoản khi mất khóa | Cần kiểm soát đường recovery |

Không cần và không nên hiển thị **private key**. Credential ID hoặc các identifier kỹ thuật nếu đưa vào log/UI phải được xử lý theo chính sách dữ liệu cá nhân và bảo mật.

### 8.1. Không tự tin quá mức với tên thiết bị

Người dùng có thể đặt tên “Khóa USB A” rồi sau đó credential lại được đồng bộ sang nhiều máy. Tên hiển thị chỉ là **nhãn quản lý**. Một lượt đăng nhập bởi passkey đồng bộ có thể không cung cấp đủ bằng chứng để RP biết **thiết bị vật lý nào** đã sử dụng private key.

## 9. Mất thiết bị: phân loại tình huống trước khi hành động

Không phải mọi trường hợp “mất khóa” có cùng mức nguy cơ:

| Tình huống | Rủi ro trọng tâm | Hành động ưu tiên |
| --- | --- | --- |
| Làm thất lạc khóa bảo mật rời có PIN/UV | Người nhặt có thiết bị nhưng có thể chưa dùng được | Đánh giá mức bảo vệ, thu hồi credential ở RP và thay thế |
| Mất khóa rời không có UV hoặc fallback yếu | Khả năng dùng khóa nếu có quyền truy cập cần thiết | Thu hồi sớm, kiểm tra phương thức kết hợp/phụ thuộc |
| Điện thoại mất nhưng đang khóa, không nghi tài khoản sync bị lộ | Rủi ro truy cập vật lý và credential gắn máy | Khóa/quản lý thiết bị nếu khả dụng, đánh giá thu hồi theo threat model |
| Điện thoại mất khi đang mở khóa hoặc nghi bị chiếm | Authenticator và session có thể bị sử dụng trái phép | Thu hồi phiên, kiểm kê credential, thu hồi/khôi phục theo mức khẩn cấp |
| Tài khoản đồng bộ passkey bị nghi chiếm | Có thể có bản credential trên thiết bị khác đã được cấp quyền | Bảo vệ tài khoản đồng bộ, thu hồi credential tại các RP bị ảnh hưởng |
| Mất một máy trong hệ sinh thái đồng bộ, bản sao khác còn an toàn | Có thể vẫn đăng nhập từ máy khác | Kiểm tra tình trạng máy mất và quyền đồng bộ, quyết định có thu hồi credential hay không |
| Mất tất cả authenticator đã đăng ký | Có nguy cơ mất quyền truy cập hoặc bị lợi dụng recovery | Quy trình khôi phục danh tính được phê duyệt, không bỏ qua kiểm tra |

**Không khẳng định chỉ vì điện thoại còn passcode là an toàn tuyệt đối**, nhưng cũng không mặc định bất kỳ ai nhặt được máy đều sử dụng được private key. Đánh giá phải xét thiết bị đang khóa hay mở, điều kiện UV, bảo vệ khóa, session hiện có và bằng chứng xâm nhập.

## 10. Runbook khi mất khóa bảo mật hoặc thiết bị chứa passkey

### Giai đoạn A — Xác nhận và khoanh vùng

1. **Xác định tài khoản, RP/dịch vụ, thiết bị bị mất và thời điểm**. Với một khóa dùng trên nhiều dịch vụ, lập danh sách các RP liên quan.
2. Phân loại sự cố: thất lạc chưa rõ ai giữ, trộm cắp, máy đang mở khóa, nghi mã độc hoặc nghi tài khoản đồng bộ bị chiếm.
3. Dùng **thiết bị và kênh đáng tin còn lại** để quản lý tài khoản; nếu nghi thiết bị mất đã bị kiểm soát, không tiếp tục dùng nó để nhập bí mật mới.
4. Kiểm tra hoạt động đăng nhập gần đây, authenticator mới được thêm và các thay đổi tài khoản quan trọng.

### Giai đoạn B — Chặn quyền xác thực không mong muốn

5. Vào mục quản lý phương thức đăng nhập tại **từng RP** và xác định chính xác credential liên quan.
6. **Vô hiệu hóa hoặc loại bỏ credential** bị ảnh hưởng theo chức năng được RP cung cấp. Với khóa rời chứa nhiều credential cho nhiều RP, cần xử lý **mỗi RP có liên quan**; không có giả định một cú xóa ở dịch vụ A sẽ thu hồi quyền tại dịch vụ B.
7. Nếu tài khoản có **passkey đồng bộ**, hiểu rằng thu hồi credential tại một RP sẽ làm **mọi bản sao dùng chung credential đó** không đăng nhập được vào chính RP này; nhưng không nhất thiết xóa bản sao khỏi thiết bị hoặc nhà cung cấp đồng bộ.
8. Khi cần, **thu hồi session/token và thiết bị tin cậy** đã cấp trước đó; kiểm tra các tác vụ nhạy cảm sau thời điểm nghi mất.
9. Nếu nghi tài khoản đồng bộ bị xâm nhập, bảo vệ/khôi phục chính tài khoản đó và kiểm tra thiết bị mới đã được thêm. **Bảo vệ tài khoản đồng bộ và thu hồi credential ở RP là hai luồng bổ sung nhau**.

### Giai đoạn C — Phục hồi truy cập hợp lệ

10. Đăng nhập bằng **authenticator dự phòng đã đăng ký**, nếu có và được phép.
11. Nếu không còn authenticator, sử dụng **quy trình recovery có xác minh tương ứng mức rủi ro**, không dựa vào một email/hỗ trợ viên thiếu kiểm soát để tắt MFA.
12. Tạo và đăng ký **credential mới** sau khi xác minh người dùng. Với device-bound, thường là một credential mới; với hệ sinh thái đồng bộ, kiểm tra lại cơ chế quản lý bản sao và thiết bị được phép.
13. Thử một lượt đăng nhập hợp lệ, xác nhận credential cũ **không còn được RP chấp nhận**, kiểm tra session và quyền tài khoản.
14. Lưu audit, thông báo sự cố và cập nhật danh sách phương thức dự phòng.

**Cần phân biệt:** “đã bấm Remove” không phải bằng chứng đủ rằng mọi rủi ro đã được xử lý. Phải kiểm tra **RP từ chối credential đã thu hồi**, đồng thời xem xét session tồn tại trước khi thu hồi.

### 10.1. Vì sao không chỉ thay mật khẩu?

Một credential FIDO/WebAuthn được RP xác minh bằng **public key**, không phụ thuộc việc người dùng vừa thay mật khẩu ở cùng dịch vụ. Nếu credential cũ vẫn ở trạng thái active, **đổi mật khẩu không tự thu hồi quyền dùng credential đó**. Ngược lại, chỉ thu hồi credential cũng không nhất thiết hủy **phiên đã được cấp trước đó**.

## 11. Ranh giới thu hồi: RP chặn credential, nhưng không xóa được mọi bản khóa

Đây là khác biệt quan trọng nhất giữa quản lý passkey ở ứng dụng và quản lý thiết bị:

~~~text
       RP: Dịch vụ A
       ┌─────────────────────────────┐
       │ Credential ID = C          │
       │ Public key = P             │
       │ Trạng thái = REVOKED       │
       └─────────────────────────────┘
                  |
                  | Mọi assertion dùng C không còn
                  | được dịch vụ A chấp nhận
                  v
    Thiết bị 1 [private key C]      Thiết bị 2 [bản đồng bộ C]
         (có thể vẫn lưu)               (có thể vẫn lưu)
                  \                       /
                   \___ Nhà cung cấp sync /
                        có lifecycle riêng
~~~

**Thu hồi ở RP** là một quyết định **không chấp nhận credential** khi xác thực với dịch vụ đó. Nó thường không thể bắt buộc mọi phần mềm, khóa phần cứng hoặc hệ thống đồng bộ **xóa ngay private key** ở tất cả thiết bị.

### 11.1. Khi passkey được đồng bộ, có thể thu hồi riêng một bản sao không?

Giả sử cùng passkey **C** được đồng bộ sang điện thoại A và máy tính bảng B. Nếu cả hai tạo assertion hợp lệ dựa trên **cùng credential C**, RP thường **không có định danh mật mã riêng của từng bản sao vật lý** để chỉ từ đó nói “từ chối A nhưng tiếp tục tin C trên B”.

Do đó:

- **Thu hồi C tại RP** → các bản sao C không còn được dùng để đăng nhập vào RP đó.
- **Xóa C khỏi A** → chưa chứng minh bản sao trên B hay dịch vụ đồng bộ đã bị xóa.
- **Gỡ A khỏi tài khoản đồng bộ** → không tự đồng nghĩa RP đã thu hồi credential C.
- **Muốn giữ quyền đăng nhập chỉ trên B** → thường cần đăng ký **credential độc lập mới** theo quy trình phù hợp rồi thu hồi credential C cũ; không giả định có thể “thu hồi một bản C” nếu RP không có cơ chế phân biệt đó.

Một số nhà cung cấp có khả năng quản lý thiết bị/bản sao ở phía hệ sinh thái của họ, nhưng đây là **quyền quản lý của bên cung cấp**, không phải quyền thu hồi tùy ý mà mọi RP có thể thực hiện qua WebAuthn.

### 11.2. Một khóa vật lý có thể dùng cho nhiều dịch vụ

Nếu một khóa phần cứng đã đăng ký credential riêng tại ba dịch vụ, việc thu hồi credential tại **dịch vụ A không xóa quyền ở B và C**. Khi khóa mất, cần:

- Liệt kê dịch vụ có credential trên khóa đó nếu có hồ sơ quản lý.
- Thu hồi hoặc xử lý rủi ro tại **từng dịch vụ** theo chính sách.
- Kiểm tra riêng các tài khoản/phiên đã hoạt động.
- Nếu là thiết bị thuộc tổ chức, cập nhật kiểm kê vật lý và trạng thái xử lý/khai báo mất.

Đây là lý do nên kiểm kê **quan hệ thiết bị – tài khoản – RP – credential**, không chỉ lưu tên “USB key 01”.

## 12. Xóa passkey ở thiết bị, xóa ở RP và xóa tài khoản đồng bộ

| Hành động | Có thể đạt được | Điều **không được mặc định** |
| --- | --- | --- |
| Xóa passkey khỏi một thiết bị | Gỡ bản lưu/khả năng sử dụng trên thiết bị đó theo cơ chế nhà cung cấp | Mọi bản sync đã bị xóa; RP đã từ chối credential |
| Xóa passkey khỏi trình quản lý đồng bộ | Xử lý credential trong phạm vi dịch vụ quản lý tương ứng | RP tự xóa public key/credential ID hoặc session |
| Remove/Revoke credential tại RP | RP ngừng chấp nhận credential đó theo trạng thái thực thi | Private key đã biến mất khỏi mọi thiết bị |
| Thu hồi session/token | Ngừng quyền sử dụng phiên/token tương ứng | Credential WebAuthn không còn được dùng đăng nhập mới |
| Khóa tài khoản đồng bộ | Giảm đường phân phối/khôi phục passkey ở hệ sinh thái đó | Mọi RP bên ngoài đã hủy credential và phiên |
| Remote lock/wipe thiết bị qua MDM khi khả dụng | Giảm rủi ro truy cập một thiết bị bị mất | Có thể xóa mọi thiết bị, bảo đảm xóa thành công khi offline |

**Lưu ý về thiết bị offline:** lệnh khóa/xóa từ xa có thể chỉ được thực thi khi thiết bị kết nối và đáp ứng điều kiện của nền tảng. Đừng đánh dấu sự cố “đã xử lý xong” chỉ vì quản trị viên đã **gửi lệnh**.

## 13. Bảo vệ tài khoản đồng bộ: một ranh giới tin cậy mới

Passkey đồng bộ cải thiện khả năng sử dụng khi mất hoặc thay thiết bị, nhưng thêm **tài khoản và dịch vụ đồng bộ** vào mô hình đe dọa.

Các câu hỏi trọng tâm:

1. **Ai có quyền đăng nhập tài khoản đồng bộ?** Có MFA đủ mạnh cho tài khoản đó không?
2. **Thiết bị mới được thêm như thế nào?** Có xác minh lại, kiểm soát thiết bị và thông báo bất thường không?
3. **Credential được bảo vệ như thế nào trong quá trình đồng bộ và lưu trữ?** Cơ chế mã hóa, khóa phục hồi và quyền truy cập phụ thuộc nhà cung cấp.
4. **Khi tài khoản đồng bộ bị chiếm, có thể xuất hiện những bản passkey mới không?** Cần xem cách hệ sinh thái cấp quyền.
5. **Người dùng có thể xem, thu hồi thiết bị và kiểm tra sự kiện bảo mật không?**
6. **Đường recovery của tài khoản đồng bộ** có yếu hơn chính passkey dùng ở các RP không?

Không kết luận **“passkey đồng bộ = không an toàn”**. Nhiều mô hình có cơ chế mã hóa và xác minh người dùng mạnh. Nhưng đồng bộ **khác** ràng buộc tuyệt đối với một thiết bị duy nhất; chính sách bảo đảm cần phản ánh điều đó.

### 13.1. Cùng một bản đồng bộ có thể giữ tính kháng phishing

WebAuthn xác minh chữ ký và các ràng buộc với challenge/RP/origin. Một credential được đồng bộ **vẫn có thể tạo assertion kháng nhiều kiểu phishing** khi giao thức được thực hiện đúng. Khả năng chống phishing **không đồng nghĩa** RP có thể xác định chính xác thiết bị vật lý, và **khả năng đồng bộ không tự xóa** giá trị bảo mật của xác thực mật mã.

### 13.2. Quy định thiết bị không đồng bộ cho nhóm rủi ro cao

Một số tổ chức có thể yêu cầu **device-bound authenticator** cho tài khoản hoặc thao tác có rủi ro đặc biệt cao. Khi đó phải có quy trình:

- Chọn loại authenticator được phép dựa trên bằng chứng và chính sách.
- Kiểm soát enrollment, thay thế và thất lạc.
- Dùng attestation/tín hiệu BE/BS **đúng giới hạn** cùng quản lý thiết bị khi cần.
- Bảo đảm fallback hoặc recovery **không lách yêu cầu** bằng một phương thức yếu hơn.
- Thực hiện kiểm thử trên đúng loại browser/OS/authenticator được triển khai.

Không áp dụng máy móc “phải tắt toàn bộ passkey đồng bộ” cho mọi tài khoản; quyết định nên dựa trên mức bảo đảm, khả năng tiếp cận, rủi ro và tính khả thi của tổ chức.

## 14. Thu hồi an toàn phải đi cùng quản lý phiên

Một người dùng mất điện thoại đã đăng nhập vào các ứng dụng trước đó. Dù RP từ chối passkey cũ trong **lượt xác thực WebAuthn tiếp theo**, những **session cookie, access token, refresh token hoặc phiên ứng dụng khác** vẫn có thể còn hiệu lực tùy thiết kế.

~~~text
     Trước khi mất thiết bị
             |
        WebAuthn thành công
             |
        RP cấp session S
             |
    Thiết bị bị mất / bị nghi chiếm
             |
         Revoke credential C
             |
       C không đăng nhập mới
             |
       NHƯNG session S còn?
             |
       Phải kiểm tra/thu hồi riêng
~~~

Kiểm soát cần xem:

- Dịch vụ có **đăng xuất mọi thiết bị** hoặc thu hồi phiên theo tài khoản/thiết bị không?
- Refresh tokens có bị thu hồi hoặc rotation state được cập nhật không?
- Có session hoặc trusted-device cookie nào **bỏ qua bước MFA** ở lần tới không?
- Có cần khóa tạm thao tác nhạy cảm cho tới khi hoàn thành tái đăng ký không?
- Những đăng nhập thành công sau thời điểm mất có cần điều tra không?

**Không báo cáo “đã thu hồi quyền truy cập” khi mới chỉ xóa credential nhưng không biết trạng thái phiên.**

## 15. Khôi phục khi mất hết khóa: đừng biến fallback thành đường yếu nhất

Không phải lúc nào người dùng cũng còn khóa dự phòng. Một quy trình recovery phải cân bằng **khả năng lấy lại tài khoản** và **ngăn kẻ tấn công thay authenticator trái phép**.

### 15.1. Các cơ chế cần xem xét

- **Authenticator dự phòng đăng ký trước:** thường là đường ít rủi ro hơn nếu được bảo vệ đúng.
- **Recovery code:** bí mật khôi phục cần đủ mạnh, bảo quản an toàn, giới hạn lần dùng và thu hồi khi đã sử dụng; không tự mặc định nó là yếu tố sở hữu độc lập.
- **Xác minh danh tính bổ sung:** có thể cần với tài khoản nhạy cảm, theo phương pháp được tổ chức phê duyệt.
- **Helpdesk/nhân viên hỗ trợ:** phải có quy trình xác minh yêu cầu, giới hạn thẩm quyền, ghi audit và khả năng giám sát.
- **Thời gian chờ hoặc thông báo tới kênh cũ:** có thể giúp phát hiện recovery gian lận ở bối cảnh phù hợp, nhưng không thay cho xác minh danh tính.

Không khôi phục chỉ bằng **một email chưa được bảo vệ** nếu email ấy cũng là đường cho phép xóa tất cả các yếu tố mạnh. Tránh đưa seed, private key, mã dự phòng hoặc thông tin nhạy cảm vào ticket.

### 15.2. Trình tự recovery tham khảo

~~~text
 Không còn authenticator hợp lệ
                 |
                 v
    Tạm dừng yêu cầu rủi ro cao
                 |
                 v
 Xác minh người yêu cầu theo chính sách
                 |
          Đạt yêu cầu?
           /      \
         Không      Có
          |         |
          v         v
      Từ chối     Thu hồi credential
      và ghi log  bị nghi mất/lộ
                    |
                    v
             Đăng ký mới an toàn
                    |
                    v
             Xác minh đăng nhập
             và phiên sau phục hồi
                    |
                    v
             Thông báo + audit
~~~

Mức xác minh phải tương xứng với rủi ro; không được coi bước recovery chỉ là “chỉnh một cờ MFA trong database”.

## 16. Thông báo cho người dùng: chữ “xóa” có thể gây hiểu lầm

Trong giao diện quản lý, các nút **“Xóa passkey”**, **“Gỡ thiết bị”**, **“Đăng xuất”** rất dễ bị hiểu như cùng một việc. Nên diễn đạt **đúng phạm vi hiệu lực**.

| Nút thao tác | Thông điệp nên làm rõ |
| --- | --- |
| **Ngừng cho phép dùng passkey này với dịch vụ** | Dịch vụ sẽ không chấp nhận credential này khi đăng nhập mới; các bản lưu trên thiết bị có thể cần xóa riêng |
| **Xóa bản passkey trên thiết bị** | Đây là thao tác trong phạm vi thiết bị/hệ sinh thái, không thay thế thu hồi tại dịch vụ |
| **Đăng xuất mọi phiên** | Chấm dứt quyền truy cập phiên theo khả năng hệ thống; không nhất thiết xóa passkey |
| **Gỡ thiết bị khỏi tài khoản đồng bộ** | Kiểm soát quyền tham gia đồng bộ, không tự báo đã xóa credential khỏi tất cả RP |
| **Thu hồi thiết bị công ty bị mất** | Có thể bao gồm khóa thiết bị, xử lý kiểm kê, thu hồi credential và session theo từng dịch vụ |

Giao diện tốt nên:

1. Cho người dùng biết **credential nào** đang bị vô hiệu hóa và **tài khoản nào** chịu tác động.
2. Cảnh báo nếu đây là **phương thức đăng nhập cuối cùng** và không còn recovery phù hợp.
3. Giải thích tác động với passkey đồng bộ: **mọi bản sao của credential bị RP thu hồi** sẽ không còn đăng nhập dịch vụ đó.
4. Đưa hướng dẫn bước tiếp theo để xóa bản lưu không cần thiết ở thiết bị/nhà cung cấp nếu muốn.
5. Có xác thực lại, thông báo và audit cho tác vụ nhạy cảm, không chỉ một cú chạm từ phiên rủi ro.

## 17. Ba tình huống thực tế

### 17.1. Mất khóa USB dùng cho nhiều dịch vụ

Một nhân viên có khóa bảo mật USB đã đăng ký tại email công việc, hệ thống VPN và trang quản trị. Họ làm mất khóa trên đường đi làm.

**Xử lý đúng:** xác định phạm vi ba RP, đánh giá PIN/UV và nguy cơ thiết bị bị người khác sử dụng, thu hồi credential liên quan ở **từng dịch vụ**, kiểm tra session/trusted devices, dùng khóa dự phòng để đăng ký mới và cập nhật kiểm kê thiết bị.

**Sai lầm cần tránh:** xóa khóa khỏi danh sách của hệ thống email rồi kết luận VPN và trang quản trị cũng đã an toàn.

### 17.2. Mất một điện thoại nhưng passkey còn trên máy tính bảng

Người dùng có passkey đồng bộ **C** và vẫn dùng được trên máy tính bảng. Điện thoại bị mất, không rõ trạng thái khóa màn hình.

Có hai hướng tùy đánh giá rủi ro:

- Nếu chỉ thất lạc máy đã khóa, không có dấu hiệu đồng bộ bị chiếm và chính sách cho phép, đội vận hành có thể tập trung **khóa/gỡ thiết bị mất khỏi hệ sinh thái**, kiểm tra session và giám sát, rồi quyết định có cần thu hồi C ở RP hay không.
- Nếu có nguy cơ private key hoặc phiên đã bị dùng trái phép, **thu hồi C tại RP**, bảo vệ tài khoản đồng bộ, xử lý session và **đăng ký credential mới** từ thiết bị đáng tin.

**Điểm mấu chốt:** không thể mặc định RP “chặn bản C trên điện thoại mất nhưng vẫn tin cùng C trên máy tính bảng” nếu hai bản cùng dùng một credential và RP không có cơ chế phân biệt được xác minh.

### 17.3. Bị nghi chiếm tài khoản đồng bộ passkey

Người dùng phát hiện một thiết bị lạ được thêm vào hệ sinh thái đồng bộ và có hoạt động đăng nhập bất thường ở vài dịch vụ.

**Xử lý đúng:** bảo vệ tài khoản đồng bộ từ kênh tin cậy, thu hồi thiết bị/phiên bất thường theo khả năng nhà cung cấp; **tại mỗi RP liên quan** xem lại credential, thu hồi những credential có nguy cơ, đăng ký mới khi cần và thu hồi phiên dịch vụ. Kiểm tra recovery của cả tài khoản đồng bộ lẫn các RP.

**Sai lầm cần tránh:** đổi mật khẩu tài khoản đồng bộ rồi khẳng định mọi passkey đã đồng bộ trước đó không còn sử dụng được tại các RP.

## 18. Ma trận kiểm thử thu hồi và phục hồi

Kiểm thử trên **tài khoản, thiết bị và dịch vụ lab được cấp quyền**, không thử xóa hoặc sử dụng credential của người khác.

| ID | Tình huống kiểm thử | Kết quả cần xác minh |
| --- | --- | --- |
| **T1** | Đăng ký authenticator đầu tiên | Credential được liên kết đúng tài khoản/RP, có challenge và kiểm tra cần thiết |
| **T2** | Đăng ký authenticator dự phòng | Hai credential độc lập được quản lý riêng khi thiết kế yêu cầu |
| **T3** | Thử assertion từ credential đã bị RP thu hồi | RP từ chối dù thiết bị vẫn có private key |
| **T4** | Xóa một bản passkey trên thiết bị đồng bộ | Không suy ra mọi bản đồng bộ/credential ở RP đã bị xóa; kiểm tra hiệu lực thực tế |
| **T5** | Thu hồi credential được đồng bộ dùng trên hai thiết bị | Cả hai bản sử dụng cùng credential bị RP từ chối |
| **T6** | Thu hồi credential nhưng giữ session còn hiệu lực trong lab | Xác định rõ session còn hay đã bị thu hồi theo chính sách |
| **T7** | Thu hồi cả credential và session | Không đăng nhập mới với credential cũ, phiên cũ cũng không tiếp tục truy cập |
| **T8** | Mất khóa rời có credential tại nhiều RP | Kiểm tra thu hồi từng RP độc lập |
| **T9** | Account recovery sau khi mất hết authenticator | Người yêu cầu được xác minh đủ mạnh; có audit, thông báo và credential mới |
| **T10** | Thử thêm passkey mới từ session không đạt step-up | Bị từ chối theo chính sách enrollment |
| **T11** | Thử passkey với UV thiếu khi policy yêu cầu | RP từ chối assertion không đáp ứng UV |
| **T12** | BE/BS thay đổi theo hỗ trợ của authenticator lab | RP xử lý nhất quán, không suy diễn bản sao vật lý từ flag |
| **T13** | Signature counter bằng 0 hoặc không tăng trên credential đồng bộ | Không tự khóa nhầm tài khoản nếu không có bằng chứng/policy hợp lý |
| **T14** | Lệnh remote wipe gửi tới thiết bị offline | Ghi đúng trạng thái “đã gửi/chưa xác nhận”, không tuyên bố xóa hoàn tất |
| **T15** | Thử đường recovery chỉ qua email không đáp ứng policy | Không thể bỏ qua cơ chế xác minh cần thiết |
| **T16** | Cố tái sử dụng phản hồi cho challenge cũ | Verifier từ chối replay theo kiểm tra WebAuthn |

### 18.1. Bằng chứng cần lưu

- **Change/incident ID**, ngày giờ và phạm vi tài khoản/RP bị ảnh hưởng.
- **Credential identifier được che hoặc tham chiếu nội bộ an toàn**, trạng thái trước/sau tại RP.
- Loại authenticator và thuộc tính cần thiết được xác minh, không ghi private key.
- Trạng thái **session/token** sau thu hồi.
- Kết quả thử credential cũ tại RP: phải bị từ chối nếu đã revoked.
- Trạng thái xử lý thiết bị mất và **tài khoản đồng bộ** nếu liên quan.
- Kết quả khôi phục, người thực hiện/duyệt và thông báo tới chủ tài khoản.

Không lưu dữ liệu sinh trắc thô, private key, mã khôi phục hoặc token còn hiệu lực vào hồ sơ sự cố.

## 19. Chính sách vận hành theo mức rủi ro

| Nhóm tài khoản | Hướng quản lý khóa/khôi phục |
| --- | --- |
| **Phổ thông** | Ưu tiên trải nghiệm dễ dùng, hỗ trợ nhiều passkey/thiết bị và recovery có bảo vệ |
| **Có dữ liệu cá nhân/tài chính** | Đăng ký dự phòng, cảnh báo thay authenticator, step-up cho tác vụ nhạy cảm |
| **Nhân viên tổ chức** | Quản lý vòng đời thiết bị, thu hồi khi nghỉ việc/mất máy, kiểm kê credential và phiên |
| **Quản trị/đặc quyền cao** | Authenticator mạnh theo policy, kiểm soát enrollment/recovery, bằng chứng về loại thiết bị nếu cần |
| **Break-glass/khẩn cấp** | Phương án dự phòng quản trị có kiểm toán, bảo vệ vật lý/tổ chức và diễn tập định kỳ |

Không suy ra mức bảo đảm chỉ từ tên “passkey” hoặc “security key”. Chính sách cần nêu **loại authenticator, yêu cầu UV, quản lý bản sao, recovery, kiểm soát phiên và rủi ro chấp nhận được**. Khi cần đối chiếu AAL hoặc tiêu chuẩn riêng, phải dùng **đúng phiên bản yêu cầu áp dụng**, không gán mức chỉ qua một cờ BE/BS.

## 20. Những sai lầm thường gặp

1. **“Đổi mật khẩu sẽ vô hiệu hóa khóa FIDO cũ.”** Không tự động; credential còn active có thể vẫn đăng nhập.
2. **“Xóa passkey khỏi điện thoại là đã thu hồi ở dịch vụ.”** Không được mặc định.
3. **“Thu hồi ở RP thì private key đã bị xóa khắp nơi.”** Sai phạm vi; RP chủ yếu kiểm soát chấp nhận credential.
4. **“Một passkey đồng bộ ở ba thiết bị là ba credential độc lập.”** Có thể chỉ là một credential với nhiều bản sử dụng.
5. **“RP luôn thu hồi được một bản sync trên một máy.”** Thường không có định danh riêng đủ tin cậy để chặn một bản khi vẫn chấp nhận cùng credential ở máy khác.
6. **“Cross-device authentication nghĩa là máy tính đã nhận private key.”** Không nhất thiết; có thể điện thoại giữ và sử dụng khóa.
7. **“BE/BS cho biết chính xác khóa có ở thiết bị nào.”** Các cờ không cung cấp danh sách bản sao.
8. **“Signature counter đứng yên chứng minh khóa đã bị nhân bản.”** Không đúng với nhiều trường hợp, nhất là credential đồng bộ.
9. **“Có UP tức là đã xác minh sinh trắc.”** UP không thay UV.
10. **“Thu hồi credential là đủ, không cần xem session.”** Phiên hiện có có vòng đời riêng.
11. **“Xóa khóa ở email cũng xóa khóa ở mọi dịch vụ khác.”** RP quản lý trạng thái credential riêng.
12. **“MFA mạnh cho đăng nhập nên email recovery yếu không đáng ngại.”** Recovery có thể là đường bypass quan trọng.
13. **“Có attestation nghĩa là biết chính xác người nào đang cầm khóa.”** Attestation không đồng nhất với chứng minh chủ thể tại từng thời điểm.
14. **“Thiết bị được báo đã wipe nghĩa là chắc chắn xóa thành công.”** Với thiết bị offline hoặc chính sách hạn chế, phải kiểm tra trạng thái thực tế.

## 21. Bài tập vận dụng

### Bài 1 — Vẽ vòng đời

Vẽ ba luồng riêng cho **thiết bị**, **credential** và **phiên**. Xác định bước nào xảy ra khi mất một điện thoại đã đăng nhập, và vì sao chỉ thu hồi một luồng không đủ.

### Bài 2 — Passkey đồng bộ

Một credential được đồng bộ trên điện thoại A và máy tính bảng B. Điện thoại A bị mất khi đang mở khóa. Hãy nêu:

- Vì sao RP thường không thể chỉ từ WebAuthn xác định bản private key ở A?
- Điều gì xảy ra khi RP thu hồi credential chung?
- Cần làm gì với **session**, **tài khoản đồng bộ** và **bản sao còn trên B**?
- Làm thế nào giữ khả năng đăng nhập hợp lệ bằng credential mới sau khôi phục?

### Bài 3 — Khóa rời dùng ở nhiều RP

Một khóa FIDO được đăng ký ở ba dịch vụ. Hãy thiết kế bảng kiểm kê gồm **RP, tài khoản, credential ID tham chiếu, ngày đăng ký, loại authenticator, trạng thái, quyền quản lý và đường phục hồi**. Lập runbook thu hồi nếu khóa mất.

### Bài 4 — Đọc đúng tín hiệu

Cho bốn nhận định:

1. “BE=1 nghĩa là chắc chắn private key ở ít nhất hai máy.”
2. “BS=0 nghĩa là khóa không bao giờ đồng bộ.”
3. “UV=1 chứng minh authenticator đã xác minh người dùng cục bộ theo cơ chế của nó.”
4. “Counter bằng 0 chứng minh thiết bị bị đánh cắp.”

Hãy xác định nhận định nào phù hợp hơn với ý nghĩa giao thức và phần nào cần bổ sung điều kiện.

### Bài 5 — Soạn chính sách recovery

Thiết kế quy trình cho một tài khoản quản trị bị mất cả hai khóa bảo mật. Nêu **bằng chứng xác minh người yêu cầu, quyền phê duyệt, audit, thời điểm thu hồi, cấp khóa mới, xử lý session và phương án khôi phục khẩn cấp**. Không chọn “gửi một email rồi tắt mọi MFA” làm câu trả lời mặc định.

### Bài 6 — Bản ghi sự cố

Viết hồ sơ giả định gồm:

| Trường | Ví dụ nội dung |
| --- | --- |
| Sự kiện | Mất điện thoại chứa passkey, có phiên công việc |
| Phạm vi | Hai RP, một tài khoản đồng bộ |
| Nguy cơ | Thiết bị đang mở khóa hoặc trạng thái chưa rõ |
| Biện pháp | Thu hồi credential tại RP theo rủi ro, khóa thiết bị, xử lý sync, thu hồi session |
| Kiểm chứng | Credential cũ bị từ chối; session cũ không truy cập; credential mới hoạt động |
| Rủi ro còn lại | Những dịch vụ chưa xác định hoặc thiết bị chưa xác nhận wipe |

## 22. Câu hỏi tự kiểm tra

**Hỏi:** Khi dùng FIDO2, dịch vụ giữ private key hay public key?

**Đáp:** RP thường lưu **public key** và thông tin liên kết credential. Private key được quản lý bởi authenticator/hệ sinh thái tương ứng; RP kiểm tra assertion bằng public key.

**Hỏi:** Xóa passkey khỏi một điện thoại có tự làm các bản đồng bộ khác ngừng hoạt động không?

**Đáp:** Không được mặc định. Điều đó phụ thuộc cơ chế quản lý/đồng bộ. Muốn dịch vụ không chấp nhận credential, cần **thu hồi credential tại RP**.

**Hỏi:** Nếu một passkey có bản trên hai thiết bị, RP có thể luôn khóa riêng một thiết bị mà vẫn giữ nguyên credential không?

**Đáp:** Không. Khi các bản cùng dùng một credential, RP thường không có bằng chứng riêng để nhận diện và thu hồi từng bản vật lý chỉ từ WebAuthn. Có thể phải tạo credential khác rồi thu hồi credential chung.

**Hỏi:** Thu hồi WebAuthn credential có tự chấm dứt mọi phiên đăng nhập đã cấp không?

**Đáp:** Không chắc. Credential và session có vòng đời riêng. Khi có sự cố, phải kiểm tra và thu hồi session/token theo chính sách.

**Hỏi:** BE và BS có cho biết passkey đang nằm trên chính xác những máy nào không?

**Đáp:** Không. Đây là tín hiệu về khả năng/trạng thái backup của credential theo giao thức, **không phải danh sách thiết bị giữ bản sao**.

**Hỏi:** Một passkey đồng bộ có còn chống phishing không?

**Đáp:** Có thể. Khi xác minh WebAuthn đúng, bằng chứng được ràng buộc với RP/origin/challenge. Đồng bộ thay đổi mô hình bảo vệ khóa và recovery, nhưng không tự xóa tính chất ràng buộc với dịch vụ.

**Hỏi:** Khi mất khóa USB đã đăng ký ở nhiều dịch vụ, chỉ cần xóa ở một dịch vụ chứ?

**Đáp:** Không. Mỗi RP quản lý những credential nó chấp nhận. Phải kiểm tra và xử lý từng dịch vụ liên quan.

**Hỏi:** Vân tay có phải dữ liệu mà RP cần nhận để kiểm tra passkey không?

**Đáp:** Thông thường không. Sinh trắc hoặc PIN được authenticator dùng để **user verification** tại chỗ; RP kiểm tra bằng chứng giao thức và yêu cầu UV theo chính sách.

**Hỏi:** Vì sao recovery có thể làm suy yếu hệ thống dù đăng nhập bằng khóa mạnh?

**Đáp:** Vì nếu kẻ tấn công thêm authenticator mới hoặc xóa khóa cũ qua một đường phục hồi yếu, họ không cần vượt qua khóa ban đầu. Enrollment/recovery phải có mức kiểm soát tương ứng.

## 23. Tổng kết

Để vận hành **khóa bảo mật và passkey** an toàn, phải theo dõi **ba đối tượng riêng**: **thiết bị**, **credential** và **phiên truy cập**. Trong đó:

1. **Đăng ký:** tạo credential đúng dịch vụ/tài khoản, xác minh người yêu cầu, bảo vệ thao tác thêm authenticator.
2. **Sử dụng:** kiểm tra chữ ký, challenge, RP/origin và UP/UV theo chính sách.
3. **Dự phòng và khôi phục:** có phương thức mạnh đủ dùng khi mất thiết bị, nhưng không tạo đường bypass yếu.
4. **Thu hồi:** ngừng chấp nhận credential tại **từng RP**, xử lý **session/token** và thiết bị/tài khoản đồng bộ theo phạm vi thực tế.
5. **Passkey đồng bộ:** cùng credential có thể tồn tại ở nhiều thiết bị; **RP không mặc nhiên quản lý hoặc thu hồi được từng bản sao vật lý**.
6. **Kiểm chứng:** chỉ tuyên bố hoàn tất khi credential cũ bị từ chối, phiên liên quan được xử lý, quyền truy cập hợp lệ được khôi phục và audit đầy đủ.

**Ghi nhớ:** **Thu hồi credential tại dịch vụ không đồng nghĩa xóa private key trên mọi thiết bị; xóa bản passkey trên thiết bị không đồng nghĩa dịch vụ đã chặn đăng nhập; và cả hai đều không tự thu hồi phiên đã cấp.** Với passkey đồng bộ, ranh giới quan trọng là **credential dùng chung – tài khoản đồng bộ – các RP độc lập**. Hiểu rõ ranh giới này là nền tảng để xử lý mất thiết bị và duy trì mức bảo đảm MFA trong toàn bộ vòng đời xác thực.
