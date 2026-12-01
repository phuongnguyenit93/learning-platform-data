# Xác thực ngoài băng và tính độc lập thực tế của các kênh

Một dịch vụ yêu cầu người dùng nhập mật khẩu trên trình duyệt, sau đó gửi mã đến điện thoại hoặc yêu cầu chấp thuận trong ứng dụng xác thực. Cách thiết kế này thường được gọi là **xác thực ngoài băng** (*out-of-band authentication – OOB*). Ý tưởng là kẻ tấn công kiểm soát luồng đăng nhập chính chưa chắc kiểm soát được **kênh thứ hai**. Nhưng nếu mã gửi qua email cũng đang mở trong cùng trình duyệt, tin nhắn được đồng bộ về máy đang bị chiếm hoặc bộ phận hỗ trợ dễ dàng đổi số nhận mã, tính độc lập có thể chỉ tồn tại trên sơ đồ.

Bài thuộc chương **Xác thực qua kênh liên lạc** của kiến thức **bảo mật xác thực đa yếu tố (MFA) nói chung**, không gắn với ngôn ngữ lập trình hay sản phẩm cụ thể. Trọng tâm là phân biệt **kênh truyền riêng** với **thiết bị vật lý riêng**, đánh giá mức độc lập thực tế và thiết kế một luồng OOB có thể kiểm chứng.

> **Ý chính:** Hai màn hình, hai ứng dụng hoặc hai thông điệp không tự tạo ra hai kênh an toàn. Cần xem ai kiểm soát mỗi kênh, cách thiết bị thứ hai được xác thực, yêu cầu người dùng tham gia, ràng buộc với phiên và đường thay thế/khôi phục.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **kênh chính**, **kênh phụ**, **authenticator ngoài băng** và **verifier**.
- Phân biệt OOB với MFA, TOTP, xác minh hai bước và passwordless.
- Nhận diện các luồng chuyển mã **kênh phụ → kênh chính** và **kênh chính → kênh phụ**.
- Hiểu tại sao hai kênh có thể nằm trên **cùng một điện thoại** nhưng vẫn phải tách biệt về giao thức và quyền điều khiển.
- Đánh giá SMS, cuộc gọi, email, push và ứng dụng xác thực theo khả năng chứng minh quyền kiểm soát thiết bị.
- Phân tích các nguy cơ **SIM swap, chiếm hộp thư, chuyển tiếp phishing, push fatigue, chiếm phiên và recovery bypass**.
- Xác định những kiểm soát verifier cần thực hiện: **gắn phiên, sinh mã ngẫu nhiên, hạn dùng, chống replay, giới hạn thử, giới hạn push**.
- Thiết kế quy trình đăng ký, đổi và thu hồi kênh phụ mà không tạo “cửa sau”.
- Viết ca thử và checklist để đo **tính độc lập thực tế**, không chỉ kiểm tra OTP có gửi tới hay không.

## 2. Xác thực ngoài băng thực sự là gì?

Trong mô hình OOB, người dùng có một **luồng xác thực chính** và một **authenticator có kênh liên lạc riêng với verifier**:

- **Kênh chính (primary channel):** nơi người dùng đang yêu cầu đăng nhập, chẳng hạn trình duyệt nói chuyện với dịch vụ.
- **Kênh phụ (secondary/out-of-band channel):** đường liên lạc khác mà verifier dùng để tiếp cận authenticator được liên kết với tài khoản.
- **Authenticator ngoài băng:** thiết bị/ứng dụng được người dùng kiểm soát, có khả năng được verifier nhận diện theo cơ chế đã đăng ký.
- **Bí mật OOB ngắn hạn:** giá trị ngẫu nhiên gắn lần xác thực cụ thể, giúp chứng minh sự tham gia của người dùng giữa hai kênh.

**Theo NIST SP 800-63B-4 (2025)**, authenticator OOB cần giao tiếp với verifier qua một **kênh tách biệt** và có cơ chế tự xác thực với verifier. Kênh đó **có thể kết thúc trên cùng thiết bị vật lý** với kênh chính nếu thiết bị không tự làm rò rỉ thông tin giữa hai kênh khi người dùng chưa tham gia.

Một SMS gửi đến số đã đăng ký thường thuộc nhóm xác thực OOB qua mạng điện thoại, nhưng có hạn chế bảo mật. **Email không được phép dùng làm kênh OOB authentication theo NIST SP 800-63B-4**; email để xác minh địa chỉ hoặc khôi phục tài khoản thuộc mục đích khác và không tự mang cùng bảo đảm. Nguồn: [NIST SP 800-63B-4, mục 3.1.3](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band-devices).

### OOB không đồng nghĩa MFA

OOB authenticator thường cung cấp bằng chứng **quyền sở hữu/kiểm soát thiết bị**. Nếu được kết hợp với mật khẩu – yếu tố *điều biết* – nó có thể tạo MFA. Nhưng **chỉ một authenticator OOB một yếu tố** không tự trở thành đa yếu tố chỉ vì có hai đường truyền. Ngược lại, **TOTP sinh offline** là cơ chế OTP sở hữu khác; nó không nhất thiết thiết lập một **kênh thứ hai giữa verifier và authenticator** trong từng lượt xác thực, nên không tự gọi là OOB theo định nghĩa trên.

## 3. Hai cách chuyển bí mật giữa các kênh

Luồng OOB có thể được thiết kế theo chiều chuyển một bí mật ngắn hạn.

### Kiểu A: Kênh phụ → kênh chính

1. Người dùng bắt đầu đăng nhập trên trình duyệt.
2. Verifier tạo bí mật ngẫu nhiên mới, gắn với phiên đang chờ.
3. Bí mật được gửi đến **authenticator đã đăng ký** qua kênh phụ.
4. Người dùng **đọc mã ở authenticator** rồi nhập vào trình duyệt.
5. Verifier kiểm tra mã, phiên, hạn dùng, số lần thử và việc mã đã được dùng chưa.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Trình duyệt (chính)
    participant V as Verifier
    participant A as Authenticator (phụ)
    U->>P: Bắt đầu đăng nhập
    P->>V: Yêu cầu xác thực
    V-->>A: Mã ngắn hạn trên kênh phụ
    A-->>U: Hiển thị mã
    U->>P: Nhập mã nhận được
    P->>V: Mã + phiên đang chờ
    V-->>P: Kết quả xác thực
```

**Ví dụ:** mật khẩu trên máy tính + mã SMS tới số điện thoại đã đăng ký. Cơ chế này có ích hơn mật khẩu đơn lẻ nhưng vẫn có thể bị kẻ tấn công lừa người dùng nhập mã vào một trang giả.

### Kiểu B: Kênh chính → kênh phụ

1. Verifier tạo bí mật mới, hiển thị trên màn hình đăng nhập.
2. Người dùng **chuyển bí mật từ màn hình chính sang authenticator**, chẳng hạn gõ số hoặc quét QR chứa thử thách ngắn hạn.
3. Authenticator gửi bí mật lại verifier **qua kênh phụ đã xác thực**, kèm ngữ cảnh phiên.
4. Verifier so khớp và chỉ chấp nhận giao dịch đúng.

Đây là dạng **chuyển thử thách sang ứng dụng đã liên kết với tài khoản**; không phải QR dùng để **cấp seed TOTP lâu dài**. Cả hai có thể là mã QR nhưng nội dung, mục đích và vòng đời bí mật khác nhau.

> Theo NIST SP 800-63B-4, chỉ **hiển thị cùng một số trên hai màn hình rồi bấm “Đồng ý”** không còn là phương thức OOB được chấp nhận trong quy định này. Quy trình phải có **việc chuyển bí mật thực sự giữa các kênh** để gắn hành động với phiên. Đây là khác biệt quan trọng giữa một thiết kế number matching có chuyển mã và một màn hình so số rồi approve đơn thuần. Xem [NIST, Out-of-Band Authenticators/Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band-authenticators).

## 4. “Độc lập” có nhiều tầng, không chỉ hai thiết bị

Cần đánh giá ít nhất sáu chiều:

| Chiều độc lập | Câu hỏi cần hỏi | Ví dụ thiếu độc lập |
| --- | --- | --- |
| **Kênh truyền** | Verifier có đường liên lạc phụ thực sự riêng và được bảo vệ không? | Trang web tự hiện “mã MFA” trong cùng phiên không có authenticator |
| **Danh tính authenticator** | Kênh phụ có xác thực được thiết bị/credential đã đăng ký không? | Tin vào một email/ID do client gửi lên |
| **Quyền kiểm soát** | Kẻ giữ mật khẩu/phiên chính có tự tiếp cận kênh phụ không? | Email chứa OTP đã đăng nhập sẵn trong browser bị chiếm |
| **Thiết bị và môi trường chạy** | Một lỗi trên thiết bị có thể ảnh hưởng cả hai kênh không? | Mã độc trên điện thoại vừa đọc SMS vừa điều khiển trình duyệt |
| **Quản trị và khôi phục** | Có thể đổi kênh phụ bằng đường yếu hơn chính sách MFA không? | Help desk đổi số chỉ theo ngày sinh |
| **Ràng buộc giao dịch** | Mã hoặc chấp thuận có gắn đúng yêu cầu đăng nhập hiện tại không? | Approve chung chung, không có thử thách tương ứng |

**Độc lập về kênh là một thuộc tính kỹ thuật; độc lập về rủi ro là một kết luận từ threat model.** Một cặp thiết bị khác nhau về vật lý vẫn có thể phụ thuộc chung vào cùng tài khoản cloud, hộp thư khôi phục hoặc người quản trị IdP. Ngược lại, hai ứng dụng trong cùng điện thoại **có thể** dùng hai kênh được xác thực riêng, nhưng mức chống chịu khi cả điện thoại bị kiểm soát sẽ thấp hơn tình huống có thiết bị độc lập thật sự.

## 5. Cùng thiết bị: khi nào vẫn được coi là ngoài băng?

**Tình huống:** người dùng mở website trên điện thoại, nhận thông báo xác thực trong ứng dụng trên chính điện thoại đó.

Không thể kết luận “không phải OOB” chỉ vì thiếu thiết bị thứ hai. Cần xác minh:

- Ứng dụng phụ **đã được đăng ký/bind đúng tài khoản** và xác thực với verifier bằng credential hoặc cơ chế được tiêu chuẩn chấp nhận.
- Giao tiếp với verifier qua kênh riêng, được bảo vệ; không chỉ nhận dữ liệu từ trang web rồi trả về một cờ “đã chấp thuận”.
- Việc chuyển bí mật yêu cầu **hành động của người dùng** theo luồng được chấp thuận; thông tin không tự đi từ kênh phụ sang kênh chính một cách im lặng.
- Chính sách ứng dụng/OS ngăn việc một tiến trình không có quyền đọc toàn bộ dữ liệu bên kia.
- Verifier ràng buộc kết quả với **đúng phiên, tài khoản và thử thách**.

**Rủi ro tồn tại:** một thiết bị bị mã độc hoặc bị chiếm quyền ở mức cao có thể tác động đến cả browser và authenticator, hoặc lạm dụng phiên đã xác thực. **Hai kênh logic không tương đương hai môi trường phần cứng độc lập.**

### Tự động điền OTP có phá hỏng tính độc lập?

Không thể đánh giá chỉ từ tên tính năng “autofill”. Điều cần kiểm tra là **có sự tham gia/chấp thuận của người dùng hay không**, dữ liệu được trao đổi qua quyền nào và cơ chế có đáp ứng chính sách OOB hiện hành hay không. Một luồng ứng dụng có thể lộ mã sang trang khác mà không có thao tác của người dùng là dấu hiệu cần điều tra kỹ. Khi mức bảo đảm cao, nên ưu tiên cơ chế ràng buộc mật mã như WebAuthn thay vì dựa vào tự động chuyển mã.

## 6. SMS và thoại: kênh ngoài băng có điều kiện, không phải mặc nhiên mạnh

SMS hoặc cuộc gọi qua mạng điện thoại công cộng (PSTN) có thể được sử dụng để gửi bí mật ngắn hạn tới số đã đăng ký. Tuy nhiên, NIST phân loại việc dùng PSTN cho OOB là **restricted authenticator**, tức phải có các kiểm soát và phương án thay thế theo tiêu chuẩn áp dụng.

### Bề mặt tấn công chính

- **SIM swap**: số điện thoại được chuyển sang SIM/eSIM do người khác kiểm soát.
- **Number porting hoặc chuyển chủ thuê bao**: cùng một số không bảo đảm luôn thuộc cùng người.
- **Điện thoại bị mất, bị chiếm hoặc màn hình khóa hiển thị mã**.
- **Tin nhắn được đồng bộ hoặc chuyển tiếp** sang thiết bị/tài khoản khác.
- Phishing thời gian thực: người dùng nhập OTP vào trang giả, kẻ tấn công sử dụng ngay.
- Chất lượng dịch vụ viễn thông: mất sóng, roaming, lọc tin nhắn và chậm trễ.

### Những yêu cầu vận hành cần chú ý

- Số phải được **đăng ký trước** và thay số phải được xem là **đăng ký authenticator mới**, không phải cập nhật hồ sơ đơn giản.
- Đánh giá dấu hiệu **đổi SIM, chuyển mạng giữ số, thay thiết bị và hành vi bất thường** khi có dữ liệu hợp pháp.
- Cung cấp **phương án xác thực khác** cho người không thể nhận SMS/thoại.
- Hạn chế nội dung tin nhắn ở mức cần thiết; không chèn mật khẩu, token phiên hoặc dữ liệu cá nhân nhạy cảm.
- Mã có hạn, chỉ dùng một lần, giới hạn thử và gắn với giao dịch.
- Với tài khoản đặc quyền hoặc yêu cầu cao, ưu tiên phương thức **chống phishing** thay vì phụ thuộc duy nhất vào SMS.

**SMS chỉ đến đúng số không chứng minh người đang giữ số chính là chủ tài khoản đã đăng ký.** Đây là khác biệt giữa **khả năng gửi thành công** và **bảo đảm quyền kiểm soát danh tính**.

## 7. Email và ứng dụng nhắn tin: phân loại đúng mục đích

Một website gửi mã vào email có thể nói rằng đó là “mã trên kênh khác”, nhưng trong **NIST SP 800-63B-4**, **email không được sử dụng làm OOB authenticator**. Lý do gồm: hộp thư có thể chỉ được bảo vệ bằng mật khẩu, thư có thể bị chặn/chuyển hướng và email không chứng minh quyền kiểm soát một authenticator riêng được nhận diện theo yêu cầu OOB.

Điều này **không có nghĩa email bị cấm cho mọi chức năng**. Mã xác nhận địa chỉ email hoặc thông báo/mã phục vụ một **quy trình khôi phục khác** là mục đích riêng, phải đánh giá theo quy tắc của quy trình đó. Không được gọi chúng là “MFA ngoài băng đạt NIST” chỉ vì mã được gửi qua email.

Với ứng dụng nhắn tin hoặc VoIP, tên ứng dụng **không đủ** để quyết định đạt OOB. Phải xem:

- Kênh có **được bảo vệ và authenticator có được nhận diện** theo cơ chế tiêu chuẩn đòi hỏi không?
- Tin nhắn có đồng bộ vào nhiều thiết bị hoặc phiên web mà kẻ tấn công đã chiếm không?
- Tài khoản nhắn tin được phục hồi/thay đổi ra sao?
- Nhà cung cấp có là một **trung gian tin cậy mà hai phía đều xác thực** hay chỉ đơn giản là hộp thư nhận mã?
- Có ràng buộc bí mật với giao dịch, chống replay và giới hạn thử không?

**Không tự xếp mọi tin nhắn mã hóa đầu cuối là OOB hợp lệ.** Mã hóa đường truyền giải quyết một phần rủi ro, không tự chứng minh thiết bị nhận mã thuộc người đăng nhập.

## 8. Push authentication: tách thông báo với quyết định đã xác thực

Push tiện lợi vì ứng dụng có thể hiển thị một yêu cầu ngay khi người dùng đăng nhập. Nhưng một thông báo “Bạn có muốn đăng nhập? [Cho phép]” đơn thuần dễ gây **MFA fatigue/push bombing**: kẻ tấn công kích hoạt nhiều yêu cầu tới khi người dùng bấm nhầm hoặc bị lừa chấp thuận.

Một luồng push OOB tốt cần:

1. Gửi yêu cầu tới authenticator **đã được bind**, có danh tính mật mã hoặc cơ chế được chấp nhận.
2. Yêu cầu người dùng **chuyển một bí mật từ kênh chính sang kênh phụ** theo nghi thức OOB hiện hành, thay vì bấm Yes/No mà không có liên kết.
3. Hiển thị đủ ngữ cảnh để người dùng nhận biết **mình có khởi tạo đăng nhập hay không**.
4. Giới hạn số lượng và tần suất push, cho phép từ chối/báo cáo.
5. Gắn phê duyệt với **một request đang chờ**, từ chối kết quả đến muộn hoặc bị dùng lại.

**Number matching** có nhiều cách triển khai. **Gõ số hiển thị trên kênh chính vào ứng dụng phụ** là một dạng chuyển bí mật. **Chỉ nhìn hai màn hình có cùng số rồi chạm Approve** không đáp ứng yêu cầu chuyển bí mật của NIST SP 800-63B-4. Đừng đánh đồng một nhãn sản phẩm “number matching” với bằng chứng tuân thủ chi tiết.

### Vì sao vẫn không chống phishing?

Ngay cả khi push có chuyển mã và hai kênh độc lập, kẻ tấn công điều khiển trang phishing **có thể dẫn dụ người dùng chuyển đúng thử thách cho một phiên do kẻ tấn công đang mở trên dịch vụ thật**. Do đó **OOB nói chung không phải phishing-resistant authentication**. Với yêu cầu chống phishing, cần cân nhắc **FIDO2/WebAuthn/passkeys** được verifier kiểm tra đúng origin/RP ID, khóa và user verification khi chính sách yêu cầu.

## 9. Bản đồ rủi ro: độc lập hình thức và độc lập thực chất

| Tình huống | Có vẻ như hai kênh? | Đánh giá thực tế |
| --- | --- | --- |
| Login trên laptop, SMS đến điện thoại đã đăng ký | Có | Có kênh PSTN phụ, nhưng chịu rủi ro SIM swap và phishing; bị hạn chế theo NIST |
| Login trên laptop, mã trong email cũng mở ở laptop | Có hai giao diện | **Không phải OOB authentication theo NIST** |
| Login và ứng dụng xác thực trên cùng điện thoại, hai kết nối tách biệt, app bind riêng | Có | **Có thể là OOB** nếu thỏa điều kiện kênh và sự tham gia; cùng thiết bị là rủi ro chung |
| Browser trên máy tính, ứng dụng push trên điện thoại, chỉ bấm “Approve” | Có | Tách kênh chưa đủ; thiếu chuyển bí mật và dễ push fatigue |
| Browser hiển thị thử thách, người dùng nhập vào app bind rồi app gửi phản hồi | Có | Có thể đáp ứng luồng OOB với các kiểm soát verifier và đăng ký |
| Login và SMS đều được hiển thị tự động trên máy bị chiếm | Bề ngoài có | **Tính độc lập thực tế suy yếu** do một điểm xâm nhập chung |
| Chỉ đọc mã TOTP từ app offline rồi nhập vào website | Hai ứng dụng | Đây là **OTP authenticator**, không mặc nhiên là OOB với kênh phụ đến verifier |
| Passkey ký thử thách cho đúng RP | Không cần “mã qua kênh thứ hai” | Là xác thực mật mã khác, có khả năng chống phishing theo WebAuthn |

**Lưu ý khi đánh giá:** “Có thể là OOB” nghĩa là phải kiểm chứng cách authenticator được bind, bảo vệ kênh, chuyển bí mật và xác minh ở server; không thể kết luận chỉ từ ảnh chụp giao diện.

## 10. Ràng buộc kết quả với đúng phiên và đúng người

Một mã OOB hợp lệ không được biến thành tấm vé chung cho mọi lần đăng nhập đang chờ. Verifier cần gắn thử thách với:

- **Tài khoản** đang được xác thực.
- **Authenticator đã đăng ký** và phương thức được phép.
- **Một phiên/yêu cầu xác thực cụ thể**, không phải tất cả phiên đang mở.
- **Mục đích**: đăng nhập, thêm thiết bị hay xác thực lại trước hành động nhạy cảm.
- **Thời hạn ngắn và trạng thái đã dùng/chưa dùng**.

```text
REQUEST_CREATED
   |
   | Verifier sinh thử thách và gửi/hiển thị trên đúng kênh
   v
WAITING_FOR_OOB
   | \
   |  \-- hết hạn / hủy / giới hạn thử --> REJECTED
   |
   | Mã trả về từ đúng kênh + đúng giao dịch
   v
VERIFIED_ONCE
   |
   | Hoàn tất chính sách xác thực
   v
SESSION_ISSUED
```

**Không chấp nhận mã đến từ giao dịch A để duyệt giao dịch B.** Với hệ thống nhiều máy chủ, việc đánh dấu “đã dùng” phải **nguyên tử** để hai request đồng thời không cùng tận dụng một bí mật.

### Yêu cầu thời gian và giới hạn thử

Theo NIST SP 800-63B-4 đối với OOB:

- Một giao dịch OOB phải trở nên **không hợp lệ nếu không hoàn tất trong 10 phút**; triển khai có thể chọn thời hạn ngắn hơn phù hợp ngữ cảnh.
- Bí mật xác thực được sinh bằng bộ tạo ngẫu nhiên được chấp nhận, **ít nhất sáu chữ số thập phân hoặc mức tương đương**.
- Bí mật **chỉ được chấp nhận một lần** trong thời hạn hiệu lực.
- Nếu bí mật có **dưới 64 bit entropy**, verifier phải **giới hạn số lần xác thực sai liên tiếp** theo chính sách.
- **Yêu cầu mã mới không được reset bộ đếm thử sai** của tài khoản.
- Với push, phải có kiểm soát tần suất hoặc tổng số thông báo nhằm hạn chế quấy rối người dùng.

Đây là các yêu cầu **cho luồng OOB được đề cập trong tiêu chuẩn**, không phải quy định áp dụng nguyên xi cho mọi loại OTP hoặc giao thức xác thực khác. Tham chiếu trực tiếp: [NIST SP 800-63B-4, Out-of-Band Verifiers](https://pages.nist.gov/800-63-4/sp800-63b.html#out-of-band-verifiers).

## 11. Đăng ký kênh phụ: bước quyết định tính độc lập lâu dài

Một ứng dụng push được bảo vệ rất tốt vẫn không hữu ích nếu người khác có thể tự **đổi số, thêm thiết bị hoặc thay authenticator** chỉ bằng mật khẩu đã bị lộ.

Quy trình đăng ký/binding nên:

1. **Xác minh danh tính hiện tại** của người yêu cầu và yêu cầu step-up thích hợp.
2. Tạo một **credential/khóa nhận diện thiết bị** hoặc ghi nhận phương thức OOB theo tiêu chuẩn.
3. Thiết lập kênh liên lạc và **chứng minh quyền kiểm soát** của authenticator mới.
4. Gắn bản ghi authenticator với đúng **account ID**, loại phương thức, thời điểm và trạng thái.
5. Xác minh một thử thách thử nghiệm trước khi kích hoạt.
6. Gửi thông báo qua **kênh đã tin cậy**, không chỉ kênh mới đăng ký.
7. Cho người dùng xem danh sách và thu hồi thiết bị/kênh không còn tin cậy.

**Đổi số điện thoại nhận SMS không chỉ là đổi thông tin liên hệ.** Trong chính sách dùng số làm authenticator, đó là **thay đổi phương thức xác thực** với hệ quả tương tự thêm khóa mới.

### Nguy cơ sau đăng ký

- Một ứng dụng được phép đồng bộ credential qua tài khoản cá nhân có thể mở thêm đường khôi phục.
- Thiết bị bị mất có thể giữ thông báo, phiên hoặc credential nếu chưa thu hồi.
- Hỗ trợ khách hàng có quyền reset vượt quá chính sách đăng ký thông thường.
- Người dùng có thể để **hai số/thiết bị** hoạt động mà không biết.

**Độc lập thực tế phải được xem trong suốt vòng đời**, không chỉ lúc gửi mã đăng nhập.

## 12. Khôi phục, hỗ trợ và bỏ qua MFA

Những đường dễ làm suy yếu OOB nhất thường ở ngoài màn hình đăng nhập:

- **Help desk** đổi số điện thoại khi người gọi đưa thông tin cá nhân công khai.
- **Email recovery** đủ để tắt kênh OOB dù hộp thư chỉ bảo vệ bằng mật khẩu.
- API cũ cho phép login hoặc đổi authenticator không cần xác thực bổ sung.
- Một phiên đã đăng nhập từ lâu được phép thêm thiết bị mới mà không reauthenticate.
- Nhân viên rời tổ chức nhưng kênh push/thiết bị cũ vẫn được cấp quyền.
- Khóa bị mất và hỗ trợ phải chọn giữa **khóa người hợp lệ** hoặc **hạ bảo đảm quá mức**.

Kiểm soát thường cần: phương thức dự phòng được đăng ký từ trước, step-up phù hợp, phân quyền chặt với nhân viên hỗ trợ, phê duyệt tách biệt cho tài khoản đặc quyền, thông báo thay đổi và nhật ký có thể kiểm toán.

**Đừng giải quyết vấn đề mất kênh phụ bằng cách âm thầm bỏ MFA.** Khôi phục tài khoản là một quy trình bảo mật riêng, phải được mô hình hóa và thử nghiệm.

## 13. OOB còn bị giới hạn bởi phiên đăng nhập

Kẻ tấn công có **cookie/token phiên hợp lệ** có thể truy cập mà không cần vượt qua OOB lần nữa nếu dịch vụ không yêu cầu xác thực lại.

Các lớp bảo vệ bổ sung:

- Quản lý phiên/token, thời hạn và khả năng thu hồi sau sự cố.
- Bảo vệ cookie và ứng dụng khỏi XSS, CSRF và lỗ hổng phân quyền.
- Reauthentication/step-up khi thêm yếu tố, đổi kênh recovery hoặc thực hiện thao tác nhạy cảm.
- Theo dõi hoạt động bất thường, không coi vị trí IP là bằng chứng duy nhất.
- Đánh giá cơ chế ràng buộc token với thiết bị/khóa khi phù hợp.

**Việc kênh OOB độc lập lúc đăng nhập không tự bảo vệ mọi hoạt động sau đăng nhập.** Đây là hai giai đoạn cần kiểm soát riêng.

## 14. Quy trình đánh giá một triển khai OOB

Có thể áp dụng thứ tự sau cho một hệ thống mà nhóm có quyền kiểm tra:

**Bước 1 — Vẽ ranh giới.** Ghi rõ trình duyệt/ứng dụng chính, verifier, authenticator phụ, trung gian push/SMS, IdP, hệ thống recovery.

**Bước 2 — Xác định danh tính kênh phụ.** Thiết bị được nhận diện bằng khóa/credential nào, bind vào tài khoản ra sao? Nếu chỉ là địa chỉ email, không gọi là OOB theo NIST.

**Bước 3 — Xem người dùng chuyển bí mật.** Bí mật đi hướng nào? Người dùng có tham gia rõ ràng không? Có tình huống chuyển tự động giữa hai kênh mà không được phép không?

**Bước 4 — Đối chiếu rủi ro chung.** Hai kênh có dùng cùng thiết bị, session cloud, quyền đọc tin nhắn, tài khoản khôi phục, help desk hoặc nhà cung cấp không?

**Bước 5 — Kiểm tra verifier.** Gắn đúng phiên/account/thiết bị, hết hạn, một lần dùng, rate limit và xử lý yêu cầu đồng thời.

**Bước 6 — Kiểm tra đường vòng.** Thêm thiết bị, đổi số, reset MFA, trusted device, login cũ, IdP/SSO và phiên còn tồn tại.

**Bước 7 — Ghi bằng chứng.** Kết quả kiểm thử, phạm vi, người chịu trách nhiệm, mức rủi ro còn lại và kế hoạch cải thiện.

### Mẫu ma trận đánh giá ngắn

| Thành phần | Câu hỏi quyết định | Kết quả cần ghi |
| --- | --- | --- |
| Kênh phụ | Có được xác thực và tách khỏi primary theo tiêu chuẩn? | Cơ chế xác thực thiết bị và bảo vệ kết nối |
| Tính độc lập | Một điểm xâm nhập có thể kiểm soát cả hai? | Common failure modes và residual risk |
| Gắn phiên | Có bắt buộc đúng request đang chờ? | Bằng chứng chống cross-session replay |
| Human participation | Có thực sự chuyển thử thách qua hai kênh? | Sơ đồ luồng và UX test |
| OTP/PSTN | Có giới hạn thử/hạn dùng và đánh giá SIM swap? | Cấu hình + test + phương án khác |
| Lifecycle | Kênh được thêm/đổi/xóa/khôi phục thế nào? | Quy trình step-up, thông báo, audit |
| Phishing | Có chống phishing không hay chỉ chống mất mật khẩu? | Phân loại đúng, có lộ trình FIDO khi cần |

## 15. Các ca kiểm thử an toàn

Chỉ thử trên **tài khoản/thiết bị kiểm thử thuộc quyền quản lý**; không gửi mã tới số hoặc hộp thư người khác, không thử lừa nhân viên hỗ trợ thật.

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Kẻ dùng mật khẩu đúng nhưng không có authenticator phụ | Không hoàn tất chính sách đăng nhập |
| Mã OOB hết hạn | Bị từ chối |
| Dùng lại mã đã được chấp nhận | Bị từ chối |
| Dùng mã của phiên A trong phiên B | Bị từ chối |
| Gửi nhiều mã sai, sau đó yêu cầu mã mới | Bộ đếm thử sai không bị reset trái chính sách |
| Yêu cầu push dồn dập | Bị giới hạn, người dùng có thể từ chối/báo cáo |
| Ứng dụng phụ không được bind vào account | Không thể xác nhận giao dịch |
| Cố chuyển bí mật im lặng giữa hai kênh | Bị chặn hoặc đánh giá là không đáp ứng mô hình OOB |
| Mã gửi qua email nhưng được đánh dấu “OOB đạt NIST” | Phân loại sai, phải sửa thiết kế/khẳng định |
| SMS tới số vừa chuyển SIM | Hệ thống xét tín hiệu rủi ro và chính sách hạn chế khi khả thi |
| Đổi số nhận mã bằng phiên yếu | Yêu cầu xác minh lại/bảo vệ enrollment |
| Chỉ có phiên cũ nhưng muốn thêm authenticator | Yêu cầu step-up phù hợp |
| Thu hồi thiết bị phụ | Thiết bị cũ không còn chấp nhận yêu cầu mới |
| Revoke MFA nhưng session cũ vẫn sống | Được xử lý theo chính sách session và quyền |
| Khôi phục khi mất thiết bị | Có lối khôi phục hợp lệ, không bỏ xác thực tùy tiện |

Đừng kết luận “đã an toàn” chỉ vì một mã OTP đúng được chấp nhận. Điều đó chỉ kiểm tra **happy path**, không kiểm tra kênh phụ có độc lập hoặc bị lạm dụng hay không.

## 16. Tình huống thực tế: nhân viên đăng nhập hệ thống nội bộ

**Bối cảnh:** nhân viên nhập mật khẩu trên laptop; yêu cầu được gửi tới ứng dụng xác thực trên điện thoại. Giao diện laptop hiển thị một số ngắn để nhập vào ứng dụng. Sau khi nhập, ứng dụng gửi kết quả qua kênh đã đăng ký về verifier.

**Phân tích:**

1. **Điểm tích cực:** hai kênh riêng, ứng dụng có credential gắn tài khoản và người dùng chuyển thử thách từ primary sang secondary.
2. **Rủi ro còn lại:** điện thoại bị chiếm quyền; kẻ tấn công phishing dụ người dùng nhập số; session bị lấy sau đăng nhập.
3. **Đường vòng:** bộ phận hỗ trợ có thể reset thiết bị bằng email hoặc dữ liệu nhân sự dễ đoán.
4. **Cần kiểm thử:** dùng số của phiên khác, thử nghiệm yêu cầu lặp, hủy phiên, rút quyền thiết bị và thay số/thiết bị không qua step-up.
5. **Nâng cấp khả thi:** với tài khoản quản trị, ưu tiên **WebAuthn/passkey chống phishing** và kiểm soát vòng đời/phiên, không chỉ đổi giao diện number matching.

**Kết luận:** luồng có thể đáp ứng OOB về kỹ thuật khi cấu hình đúng, nhưng **không nên quảng bá là miễn nhiễm phishing hoặc chiếm tài khoản**.

## 17. Bài tập tự kiểm tra

**Câu 1.** Một người dùng mở trang login và hộp thư trong cùng trình duyệt. Dịch vụ gửi OTP qua email. Đây có phải OOB authentication đạt NIST SP 800-63B-4 không?

**Đáp án:** Không. Email không được dùng làm OOB authenticator theo tiêu chuẩn đó; đồng thời hộp thư trong cùng trình duyệt làm tính độc lập thực tế yếu hơn.

**Câu 2.** Một browser và app bảo mật trên **cùng điện thoại** có thể tham gia luồng OOB không?

**Đáp án:** Có thể nếu hai kênh tách biệt, authenticator được xác thực với verifier, bí mật chỉ được chuyển khi người dùng tham gia và mọi yêu cầu khác được đáp ứng. Nhưng cùng thiết bị tạo điểm thất bại chung, phải đánh giá rủi ro.

**Câu 3.** Người dùng nhìn thấy số 42 trên laptop, số 42 trên điện thoại và bấm Approve. Vì sao chưa đủ theo NIST 63B-4?

**Đáp án:** Chỉ nhìn/so hai số rồi bấm Yes/No không đáp ứng yêu cầu **chuyển bí mật giữa các kênh** của phiên bản NIST này. Cần nghi thức thực sự ràng buộc thử thách với phản hồi OOB.

**Câu 4.** Có SMS OTP sáu chữ số, kẻ tấn công đã chiếm số điện thoại bằng SIM swap. Hệ thống còn hai yếu tố độc lập không?

**Đáp án:** Quyền kiểm soát yếu tố điện thoại đã bị phá vỡ; hai bước giao diện không đồng nghĩa hai yếu tố còn độc lập trước kẻ tấn công này. Cần thu hồi/đổi phương thức theo chính sách và xem xét sự cố.

**Câu 5.** Đã xác thực OOB thành công, nhưng cookie bị đánh cắp. MFA có ngăn mọi truy cập sau đó không?

**Đáp án:** Không. Kênh OOB bảo vệ bước xác thực; cookie/token phiên cần được bảo vệ, thu hồi và có step-up cho hành động nhạy cảm.

## 18. Checklist thiết kế kênh ngoài băng

- [ ] Đã xác định rõ **primary channel, secondary channel, verifier và authenticator**.
- [ ] Có cơ chế xác thực **authenticator phụ với verifier**, không chỉ biết địa chỉ nhận mã.
- [ ] Kênh phụ được bảo vệ theo giao thức/chính sách, có xét các ngoại lệ PSTN.
- [ ] Đã phân biệt **cùng thiết bị** với **cùng kênh** và đánh giá điểm lỗi chung.
- [ ] Kết quả xác thực không chỉ dựa trên Yes/No mơ hồ; có **chuyển bí mật giữa các kênh** theo phiên bản tiêu chuẩn áp dụng.
- [ ] Mã/thử thách được sinh an toàn, gắn đúng **account, authenticator, session và mục đích**.
- [ ] Có thời hạn, chống replay, giới hạn thử và cập nhật trạng thái nguyên tử.
- [ ] Sinh mã mới không xóa sai lịch sử thử thất bại.
- [ ] Push bị giới hạn tần suất; có cách từ chối và báo cáo yêu cầu không do người dùng tạo.
- [ ] Không quảng bá email OTP là OOB authenticator đạt NIST.
- [ ] Nếu dùng SMS/thoại, đã nhận diện trạng thái **restricted**, tín hiệu SIM swap/porting và phương án thay thế.
- [ ] Việc đổi số, thay app và thêm thiết bị được xem là **binding authenticator mới** và có step-up.
- [ ] Có chính sách recovery/help desk không dễ bỏ qua MFA.
- [ ] Có bảo vệ và khả năng thu hồi session/token sau xác thực.
- [ ] Có log đủ truy vết nhưng không lưu OTP, khóa, session token hoặc nội dung bí mật.
- [ ] Phân loại OOB là **không tự chống phishing**; ưu tiên FIDO/WebAuthn cho nhu cầu chống phishing.
- [ ] Đã thử cả happy path, replay, cross-session, sai thiết bị, recovery và thu hồi.
- [ ] Đã đối chiếu **phiên bản tiêu chuẩn** thực sự áp dụng và lưu bằng chứng kiểm thử.

## Ghi nhớ

- **Ngoài băng là kênh liên lạc phụ có authenticator được xác thực**, không phải cứ thêm một bước nhập mã là OOB.
- **Hai kênh có thể nằm trên một thiết bị**, nhưng phải được tách biệt và không tự rò rỉ dữ liệu khi người dùng chưa tham gia; cùng thiết bị vẫn là một rủi ro chung.
- **SMS/thoại có hạn chế, email không được dùng làm OOB authentication theo NIST SP 800-63B-4.**
- **OOB cần ràng buộc thử thách với giao dịch và chuyển bí mật giữa kênh chính/phụ**; chạm Approve chung chung hoặc so số rồi Yes/No không đủ theo NIST 2025.
- **Mã một lần phải có thời hạn, giới hạn thử, chống replay**, và không tái sử dụng qua phiên khác.
- **Đăng ký, thay đổi, khôi phục và thu hồi kênh phụ quyết định mức độc lập lâu dài.**
- **OOB không mặc nhiên chống phishing hoặc chiếm phiên.** Với rủi ro cao, cần xem xét WebAuthn, bảo vệ phiên và quyền truy cập.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 (07/2025) – Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): mục **3.1.3 Out-of-Band Devices**, **3.1.3.1 Out-of-Band Authenticators**, **3.1.3.2 Out-of-Band Verifiers**, **3.1.3.3 Authentication Using the Public Switched Telephone Network**. Đây là bản cập nhật thay thế SP 800-63B trước đó.
- [NIST – Publication record for SP 800-63B-4](https://csrc.nist.gov/pubs/sp/800/63/B/4/final): ngày công bố và trạng thái phiên bản chính thức.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA fatigue, phishing, đổi yếu tố và khôi phục.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): kiểm soát xác thực lại và rủi ro đăng nhập.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ session và token sau xác thực.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): đối chiếu phương thức chống phishing bằng khóa mật mã ràng buộc RP/origin.

**Phạm vi áp dụng:** Bài mô tả nguyên lý bảo mật và một số yêu cầu kỹ thuật từ NIST SP 800-63B-4. Khi đánh giá tuân thủ thật, phải đối chiếu **phạm vi, mức bảo đảm, phiên bản tiêu chuẩn và chính sách ngành/tổ chức**; không suy rằng mọi hệ thống dùng SMS hoặc push đều đạt OOB chỉ vì có hai màn hình.
