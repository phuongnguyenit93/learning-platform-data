# Phân biệt chạm thiết bị, hiện diện người dùng và xác minh người dùng

## 1. Ba hành động có vẻ giống nhau nhưng chứng minh những điều khác nhau

Một người đăng nhập tài khoản bằng khóa bảo mật. Website yêu cầu **chạm vào khóa**; người dùng chạm và đăng nhập thành công. Ở một dịch vụ khác, thiết bị yêu cầu **nhập PIN** trước khi chạm khóa. Trên điện thoại, người dùng **quét vân tay** để sử dụng passkey. Cả ba trải nghiệm đều có sự tương tác với thiết bị, nhưng chúng không chứng minh cùng một điều.

Điểm cần phân biệt là:

- **Chạm thiết bị (touch / user gesture):** một *hành động vật lý hoặc thao tác giao diện*. Bản thân thao tác chưa đủ chứng minh danh tính, và không phải lúc nào cũng trở thành bằng chứng mật mã.
- **Hiện diện người dùng (User Presence — UP):** một thuộc tính của **lần thực hiện authenticator** cho biết authenticator đã thực hiện kiểm tra sự hiện diện/tương tác theo cơ chế hỗ trợ. Trong WebAuthn, đây là một cờ được đưa vào dữ liệu xác thực.
- **Xác minh người dùng (User Verification — UV):** authenticator đã thực hiện **kiểm tra cục bộ người sử dụng** bằng một phương thức được hỗ trợ, chẳng hạn PIN hoặc sinh trắc, cho lần xác thực tương ứng.

**UP không đồng nghĩa UV; UV không đồng nghĩa “đã chứng minh danh tính pháp lý”; chạm vật lý không tự động đồng nghĩa có cờ UP hợp lệ.**

Đây là bài thuộc chương **Tính độc lập và mức bảo đảm xác thực** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`. Mục tiêu là **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Toàn bộ kiến thức được trình bày ở mức **an ninh xác thực tổng quát**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành, framework hay nhà cung cấp cụ thể.

Sau bài học, bạn có thể:

1. Phân biệt hành động chạm, cờ UP, cờ UV và bằng chứng sở hữu khóa mật mã.
2. Giải thích vì sao khóa bảo mật chỉ cần chạm **không mặc nhiên là MFA** nếu đứng một mình.
3. Xác định khi nào PIN cục bộ hoặc sinh trắc tạo ra **user verification** trong một authenticator đã đăng ký.
4. Đọc đúng ý nghĩa của các cờ UP/UV trong WebAuthn mà không bỏ qua kiểm tra chữ ký, challenge và nguồn gốc.
5. Phân biệt yêu cầu `required`, `preferred` và `discouraged` về UV với **chính sách thực thi của bên xác minh**.
6. Đánh giá tình huống password + security key, passkey, push approval và recovery theo yếu tố độc lập và mức bảo đảm.
7. Xây dựng bộ câu hỏi kiểm thử nhằm phát hiện hệ thống ghi nhận UP nhưng bỏ qua UV, hoặc chỉ nhìn giao diện mà kết luận sai.

## 2. Định nghĩa cốt lõi và giới hạn của từng khái niệm

| Khái niệm | Nơi xuất hiện | Chứng minh điều gì? | **Không** chứng minh điều gì? |
| --- | --- | --- | --- |
| **Chạm vật lý** | Bề mặt khóa bảo mật, cảm biến, màn hình, nút bấm | Có một tương tác với giao diện/phần cứng | Không tự chứng minh người nào chạm, có đúng authenticator đã đăng ký hay không |
| **User Presence (UP)** | Kết quả hoạt động của authenticator; cờ trong dữ liệu WebAuthn | Authenticator đã xác nhận sự hiện diện/tương tác theo cơ chế của nó cho thao tác | Không chứng minh danh tính người chạm hoặc đã có PIN/sinh trắc |
| **User Verification (UV)** | Kết quả kiểm tra người dùng cục bộ của authenticator | Authenticator đã kiểm tra người dùng theo một phương thức như PIN/sinh trắc | Không tự chứng minh chủ thể có quyền thực hiện giao dịch, không thay thế kiểm tra chữ ký/nguồn gốc |
| **Quyền kiểm soát authenticator** | Khóa bảo mật, thiết bị giữ private key, OTP authenticator | Có khả năng tạo bằng chứng bằng secret/khóa đã được ràng buộc | Không tự chứng minh có yếu tố kiến thức/sinh trắc |
| **Xác thực thành công tại dịch vụ** | Verifier/Relying Party (RP) | Bằng chứng hợp lệ theo chính sách của dịch vụ | Không đồng nghĩa thiết bị không bị xâm nhập hoặc phiên đăng nhập mãi mãi an toàn |

Một **authenticator** là phương tiện tạo bằng chứng để xác thực. Trong mô hình WebAuthn, authenticator giữ hoặc kiểm soát một **credential private key**; dịch vụ lưu **public key** gắn với tài khoản. Việc xác minh chữ ký/challenge là bằng chứng kiểm soát credential. Các cờ UP và UV bổ sung thông tin về cách authenticator được sử dụng.

### 2.1. Ba loại yếu tố xác thực

Để đánh giá MFA, cần nhớ ba loại bằng chứng:

| Yếu tố | Tên thông dụng | Ví dụ |
| --- | --- | --- |
| **Kiến thức** | Something you know | Mật khẩu, PIN được kiểm tra theo quy trình phù hợp |
| **Sở hữu/kiểm soát** | Something you have | Khóa bảo mật hoặc authenticator giữ khóa mật mã đã đăng ký |
| **Sinh trắc** | Something you are | Vân tay/khuôn mặt dùng để kích hoạt authenticator |

Một **PIN cục bộ** được dùng để mở quyền sử dụng khóa mật mã là *activation secret* — yếu tố kiến thức kích hoạt authenticator. Nếu website chỉ hỏi PIN tĩnh rồi so sánh trên máy chủ mà không nhận bằng chứng từ authenticator sở hữu, PIN vẫn chỉ là **bí mật kiến thức**. Tương tự, việc người dùng chạm khóa không biến cú chạm thành một yếu tố thứ hai độc lập.

### 2.2. Phân biệt “đang có người ở gần” và UP có thể kiểm chứng

Cảm biến chuyển động, GPS, Bluetooth ở gần, dấu vân tay thiết bị hoặc việc con trỏ chuột di chuyển có thể gợi ý rằng một người/thiết bị đang hiện diện. Chúng **không tự tương đương** với cờ UP được authenticator tạo và được verifier kiểm tra trong một lần xác thực mật mã hợp lệ.

Trong phạm vi bài này, **UP là thuộc tính của hoạt động authenticator**, không chỉ là quan sát vật lý của hệ thống giám sát.

## 3. Chạm khóa bảo mật: một cử chỉ, không phải xác minh danh tính

Với nhiều khóa bảo mật FIDO, người dùng chạm vào vùng cảm ứng hoặc nút bấm khi trình duyệt yêu cầu. Tác dụng điển hình là xác nhận có tương tác với authenticator tại thời điểm thực hiện thao tác, thay vì để mọi yêu cầu diễn ra hoàn toàn âm thầm.

```text
Dịch vụ yêu cầu xác thực
          |
          v
Trình duyệt/chương trình khách yêu cầu authenticator tạo bằng chứng
          |
          v
Authenticator yêu cầu tương tác -> người dùng chạm
          |
          v
Authenticator tạo bằng chứng mật mã, có thông tin UP
          |
          v
Dịch vụ xác minh bằng chứng và chính sách
```

**Cú chạm có ý nghĩa an ninh** khi được authenticator sử dụng như một phần của giao thức, chứ không phải chỉ vì người dùng đã đặt ngón tay lên một vật.

### 3.1. Cú chạm có thể nói gì?

- Có một người đã tương tác vật lý với khóa, hoặc một cơ chế tương tác được authenticator coi là phù hợp đã xảy ra.
- Authenticator có thể sử dụng tương tác đó để đáp ứng **user presence** khi tạo assertion.
- Giảm nguy cơ một số thao tác ký được thực hiện trong nền mà người dùng hoàn toàn không hay biết.

### 3.2. Cú chạm **không** nói gì?

- Không cho biết ngón tay thuộc **đúng chủ tài khoản**.
- Không chứng minh đã nhập PIN hoặc vượt qua sinh trắc.
- Không chứng minh người dùng đọc, hiểu và phê duyệt **mục đích hoặc nội dung giao dịch**.
- Không cho biết website có kiểm tra đúng chữ ký, challenge, RP ID và origin hay không.
- Không tự biến phương thức thành MFA khi chưa có yếu tố thứ hai.

**Tình huống:** Một người nhặt được khóa bảo mật chỉ yêu cầu chạm có thể chạm nó. Cú chạm đó có thể đáp ứng UP, nhưng không phải bằng chứng rằng người chạm là chủ tài khoản. Việc đăng nhập có thành công hay không còn tùy credential đã đăng ký, chính sách dịch vụ và các bước xác thực khác.

### 3.3. Nút “Tiếp tục” trên website không đồng nghĩa UP

Nhấp chuột vào nút `Tiếp tục`, chạm màn hình hoặc xác nhận trong một hộp thoại thông thường **không tự là UP của authenticator**. Muốn tính là UP trong một đăng nhập WebAuthn, verifier phải nhận và xác minh assertion hợp lệ chứa thông tin do authenticator tạo; không dựa vào biến “đã click” do giao diện gửi lên.

Trên platform authenticator (điện thoại, laptop), một số tương tác có thể không giống việc chạm một khóa rời: hệ thống có thể dùng giao diện, xác nhận sinh trắc hoặc cơ chế hiện diện tích hợp. Vì thế, **UP không có nghĩa luôn phải bấm một nút vật lý**.

## 4. User Presence (UP): hiện diện để thực hiện thao tác

Trong Web Authentication (WebAuthn), **UP** là trạng thái phản ánh authenticator đã xác nhận sự hiện diện/tương tác của người dùng cho một thao tác xác thực. Khi authenticator tạo response, dữ liệu `authenticatorData` chứa các cờ thuộc tính, trong đó có UP.

UP thường giúp hạn chế việc một chương trình tự tạo nhiều bằng chứng **mà không cần bất kỳ tương tác nào**. Nhưng phạm vi bảo vệ có giới hạn:

- Một người khác vẫn có thể chạm khóa bị mất.
- Người dùng có thể bị dụ chạm trong lúc đăng nhập vào trang không mong muốn.
- UP **không** kiểm tra một bí mật mà chỉ chủ sở hữu biết.
- UP không tự chứng minh sinh trắc hay danh tính.

**UP là thuộc tính của giao thức và authenticator; không phải lời khẳng định “đã xác minh chính người sở hữu”.**

### 4.1. UP có phải yếu tố “something you are” không?

Không. Việc chạm ngón tay để xác nhận hiện diện **khác với so khớp dấu vân tay**. Cảm biến chạm thông thường chỉ phát hiện tương tác. Nếu thiết bị có cảm biến vân tay được dùng như một **phương thức kiểm tra sinh trắc**, đó là một quá trình khác — có thể đóng vai trò UV nếu đáp ứng yêu cầu của authenticator/giao thức.

### 4.2. UP có đồng nghĩa “user consent” đối với giao dịch không?

Không. Một thao tác chạm có thể cho biết sự tham gia tại một thời điểm, nhưng không chứng minh người dùng đã **phê duyệt chính xác số tiền, người nhận, quyền truy cập hoặc thay đổi bảo mật**. Xác nhận giao dịch nhạy cảm cần thiết kế ràng buộc dữ liệu được phê duyệt với giao dịch và quy trình kiểm soát riêng; không chỉ hiển thị “Touch your key”.

## 5. User Verification (UV): authenticator kiểm tra ai được dùng khóa

**UV** xảy ra khi authenticator thực hiện một phép kiểm tra người dùng cục bộ trước khi tạo bằng chứng xác thực. Các phương thức thường gặp:

1. **PIN/activation secret:** người dùng nhập một PIN được authenticator hoặc môi trường tin cậy liên quan kiểm tra.
2. **Sinh trắc:** cảm biến vân tay hoặc nhận diện khuôn mặt kiểm tra mẫu đã đăng ký trong thiết bị theo chính sách của authenticator.
3. **Cơ chế xác minh cục bộ khác:** tùy thiết bị, nền tảng và đặc tả được hỗ trợ; không suy đoán UV chỉ từ tên giao diện.

Khi kiểm tra thành công, authenticator có thể đánh dấu **UV** trong response WebAuthn. Đây là **tuyên bố mật mã của authenticator trong assertion hợp lệ**, không phải một dòng trạng thái do website tự tạo ra.

```mermaid
flowchart TD
    A["RP gửi challenge cho authenticator"] --> B["Authenticator đã đăng ký"]
    B --> C{"Yêu cầu và hỗ trợ UV?"}
    C -- Có --> D["Kiểm tra PIN/sinh trắc cục bộ"]
    D --> E{"Kết quả đạt?"}
    E -- Không --> X["Không tạo assertion thỏa yêu cầu UV"]
    E -- Có --> F["Tạo bằng chứng mật mã, ghi nhận UV"]
    C -- Không --> G["Có thể chỉ yêu cầu UP theo policy"]
    G --> H["Tạo bằng chứng, có thể không có UV"]
    F --> I["RP xác minh toàn bộ assertion và cờ yêu cầu"]
    H --> I
    I --> J["Chấp nhận hoặc từ chối theo chính sách"]
```

### 5.1. PIN dùng ở đâu mới là điểm quyết định

| Kiểu PIN | Nơi kiểm tra | Ý nghĩa |
| --- | --- | --- |
| PIN tĩnh đăng nhập tài khoản | Server/verifier kiểm tra như secret tài khoản | Yếu tố kiến thức; không có nghĩa thiết bị đã thực hiện UV |
| PIN kích hoạt khóa bảo mật | Authenticator/thiết bị liên quan kiểm tra cục bộ | Có thể đáp ứng UV để dùng credential mật mã đã ràng buộc |
| PIN mở màn hình điện thoại | Hệ điều hành/thiết bị | Không đủ để khẳng định dịch vụ web đã nhận UV trong lần đăng nhập |
| PIN khôi phục tài khoản | Quy trình recovery của nhà cung cấp | Không phải mặc nhiên UV của authenticator đang dùng |

PIN kích hoạt authenticator không nên bị yêu cầu nhập vào **biểu mẫu trên website** để website tự so sánh như mật khẩu thứ hai. Trong mô hình WebAuthn/FIDO đúng, dịch vụ nhận bằng chứng mật mã và thuộc tính xác minh, **không cần biết PIN cục bộ**.

### 5.2. Sinh trắc và UV: hai điều không nên đánh đồng

Sinh trắc có thể **được dùng để tạo UV**, nhưng giao diện hiện “dấu vân tay thành công” chưa phải bằng chứng độc lập cho website. Website phải xác minh response từ authenticator đã đăng ký. Thêm nữa:

- Một thiết bị có thể cho phép **PIN dự phòng** khi cảm biến lỗi; cả hai có thể là cơ chế UV được hỗ trợ.
- UV nói rằng người dùng đã vượt qua **quy trình kiểm tra cục bộ**, không phải danh tính ngoài đời đã được định danh tuyệt đối.
- Nếu thiết bị dùng chung hoặc nhiều người được phép mở khóa, UV không tự đảm bảo một **cá nhân duy nhất** là người thực hiện.
- Chính sách quản lý PIN, số lần thử, bảo vệ sinh trắc và môi trường tin cậy ảnh hưởng mức assurance.

Theo NIST SP 800-63B-4, sinh trắc được sử dụng trong **kiến trúc xác thực phù hợp kết hợp authenticator vật lý**, không tự động là một authenticator độc lập chỉ vì có cảm biến.

## 6. UP và UV trong dữ liệu WebAuthn được thể hiện thế nào?

Trong WebAuthn, authenticator tạo `authenticatorData` có các bit cờ, gồm:

- **UP:** bit `0x01`.
- **UV:** bit `0x04`.

Đây là **hai thuộc tính riêng**, không được suy luận UV từ UP. Ví dụ minh họa **chỉ xét hai bit này**, bỏ qua các cờ khác:

| Bit UP | Bit UV | Diễn giải về hai thuộc tính |
| --- | --- | --- |
| 1 | 0 | Có UP; **không có bằng chứng UV** trong response |
| 1 | 1 | Có UP và UV, với điều kiện assertion được xác minh hợp lệ |
| 0 | 1 | Có UV nhưng không có UP; cần đối chiếu quy tắc của thao tác và chính sách RP, không tự chấp nhận |
| 0 | 0 | Không có hai thuộc tính này trong response |

Các byte khác trong `authenticatorData` còn chứa thông tin như **RP ID hash** và cấu trúc dữ liệu cần xác minh; không thể quyết định chấp nhận đăng nhập bằng cách chỉ xem một byte flags đã giải mã.

### 6.1. Chỉ đọc flags là chưa đủ

Trong một WebAuthn assertion, chữ ký được tạo trên dữ liệu authenticator phù hợp cùng hash của `clientDataJSON`. Verifier phải xác minh ít nhất:

1. Credential ID và public key có thuộc **tài khoản hoặc phạm vi đăng nhập được phép** hay không.
2. **Chữ ký** bằng public key đã đăng ký có hợp lệ.
3. **Challenge** là giá trị mới, khớp với yêu cầu xác thực đang chờ và không bị dùng lại.
4. **Origin** trong client data là nguồn web được phép; **RP ID hash** khớp RP ID dự kiến.
5. Loại thao tác và các điều kiện bảo mật của phiên/challenge là đúng.
6. **UP** có hiện diện khi quy tắc thao tác yêu cầu.
7. **UV** có hiện diện nếu **chính sách xác thực yêu cầu UV**.
8. Các yêu cầu khác của verifier, chẳng hạn trạng thái credential, chống replay, thời hạn phiên và chính sách tổ chức.

**Một cờ `UV=true` trong JSON do client tự gửi không có giá trị chứng minh** nếu nó không được xác thực theo cơ chế WebAuthn. Phải kiểm tra **assertion được ký và các trường liên quan**.

### 6.2. Giá trị flags không phải “đã xác minh danh tính pháp lý”

UV phản ánh trạng thái xác minh tại **authenticator**. Verifier biết authenticator có private key phù hợp với credential đã đăng ký và đã báo cáo UV theo cơ chế của nó; verifier không nhất thiết biết **người cụ thể nào** đã dùng thiết bị. Ràng buộc thiết bị với tài khoản và chính sách enrollment/recovery vẫn rất quan trọng.

### 6.3. Một response có UP nhưng không có UV có thể hợp lệ khi nào?

Với dịch vụ chỉ yêu cầu **quyền kiểm soát khóa và tương tác hiện diện**, assertion có UP và không có UV có thể đáp ứng yêu cầu *single-factor cryptographic authenticator*. Nhưng khi dịch vụ yêu cầu **multi-factor cryptographic authentication** hoặc chính sách riêng buộc UV, cùng assertion đó **không đủ**. Tính hợp lệ luôn phụ thuộc **loại thao tác và yêu cầu bảo đảm được công bố trước**, không phải “UP=1 tức PASS cho mọi dịch vụ”.

## 7. Tùy chọn `userVerification`: yêu cầu từ dịch vụ khác kết quả thực tế

Trong WebAuthn, khi tạo credential và khi yêu cầu assertion, dịch vụ có thể thể hiện lựa chọn **`userVerification`**:

| Giá trị | Ý nghĩa yêu cầu | Điều phải làm ở verifier |
| --- | --- | --- |
| `required` | Dịch vụ yêu cầu xác minh người dùng | **Từ chối kết quả không có UV hợp lệ**, kể cả khi client trả về thành công |
| `preferred` | Ưu tiên UV khi có thể | Kiểm tra UV thực tế và áp chính sách cho cả trường hợp có/không có UV |
| `discouraged` | Không chủ động yêu cầu UV trong quy trình này nếu có thể | Không được suy ra rằng thiết bị chắc chắn không thực hiện UV; vẫn xét flags thực tế |

**Lỗi thiết kế phổ biến:** giao diện gửi `userVerification: "required"` nhưng backend không kiểm tra cờ UV của assertion. Khi đó policy chỉ là **mong muốn ở phía client**, không phải kiểm soát được thực thi. Một client khác, authenticator khác hoặc lỗi tích hợp có thể tạo ra đường chấp nhận không đúng chính sách.

### 7.1. Phân biệt “đã yêu cầu” và “đã chứng minh”

```text
Chính sách dịch vụ: UV bắt buộc
         |
         v
Gửi yêu cầu tới client: userVerification = required
         |
         v
Authenticator thực hiện hoặc không thực hiện UV
         |
         v
Verifier kiểm tra assertion hợp lệ + UV flag
         |
         +-- UV không đạt / không có -> TỪ CHỐI
         |
         +-- UV đạt -> tiếp tục các kiểm tra khác
```

Một mô hình kiểm chứng ở mức **pseudocode**, không phụ thuộc ngôn ngữ:

```text
assertion = nhận_kết_quả_xác_thực()

kiểm_tra_challenge_origin_rp_id_chữ_ký_và_credential(assertion)

nếu yêu_cầu_UP_và_assertion.không_có_UP_hợp_lệ:
    từ_chối

nếu_chính_sách_yêu_cầu_UV_và_assertion.không_có_UV_hợp_lệ:
    từ_chối

kiểm_tra_các_điều_kiện_còn_lại
chấp_nhận
```

Thứ tự nội bộ trong một thư viện triển khai thực có thể khác; điều bắt buộc là **đầy đủ các phép kiểm tra trước khi tạo phiên đăng nhập**, không lấy giá trị client không có chữ ký làm nguồn sự thật.

### 7.2. `preferred` không phải cam kết MFA

Nếu dịch vụ để `preferred` và chấp nhận kết quả không có UV mà không yêu cầu một yếu tố khác, nó có thể đang chấp nhận **xác thực một yếu tố** ở những phiên đó. Đây có thể là lựa chọn thiết kế hợp lệ cho mức rủi ro nhất định, nhưng không thể tuyên bố mọi đăng nhập đều đạt MFA chỉ vì đã cấu hình `preferred`.

## 8. Touch, UP, UV liên quan thế nào đến MFA?

Xác thực đa yếu tố đòi hỏi **bằng chứng thuộc ít nhất hai loại yếu tố khác nhau** được sử dụng theo cơ chế phù hợp. UP không phải một loại yếu tố riêng bổ sung bên cạnh thiết bị; nó là một thuộc tính tương tác với authenticator.

| Luồng | Bằng chứng theo nguyên lý | Kết luận thường gặp |
| --- | --- | --- |
| Chỉ dùng khóa bảo mật mật mã **cần chạm, không UV** | Kiểm soát khóa (sở hữu), có UP | **Một yếu tố** nếu không có yếu tố khác |
| Mật khẩu + khóa bảo mật chỉ cần chạm | Kiến thức + quyền kiểm soát khóa | **Có thể là MFA**; cú chạm không phải yếu tố thứ ba |
| Khóa bảo mật yêu cầu PIN cục bộ và tạo assertion có UV | Quyền kiểm soát khóa + activation secret | **Có thể là authenticator đa yếu tố** nếu yêu cầu được thực thi và verifier xác minh đúng |
| Passkey có xác minh sinh trắc/PIN cục bộ và UV hợp lệ | Khóa mật mã + yếu tố kích hoạt | **Có thể là MFA** theo chính sách; mức AAL còn tùy đặc tính authenticator |
| Passkey có UP nhưng không UV, không có yếu tố bổ sung | Quyền kiểm soát credential, không chứng minh UV | Không được tự gọi là MFA |
| Mật khẩu + chạm màn hình “Xác nhận” | Kiến thức + thao tác UI | **Không** tự thành MFA |
| Mật khẩu + ứng dụng push đăng ký xác thực mật mã | Kiến thức + quyền kiểm soát authenticator, nếu thực sự được xác minh | **Có thể là MFA**, cần đánh giá chống phishing/fatigue |
| Mở khóa điện thoại bằng vân tay rồi website chỉ kiểm tra mật khẩu | Sinh trắc dùng cho phiên thiết bị, website không nhận assertion liên quan | **Không tự** chứng minh MFA cho website |

### 8.1. Chạm khóa có phải “hai yếu tố: có thiết bị và có ngón tay”?

**Không**. Thiết bị bảo mật là **yếu tố sở hữu**; chạm cảm ứng thường chỉ là kiểm tra **UP**, không phải so khớp dấu vân tay. Nếu muốn có thêm yếu tố kiến thức hoặc sinh trắc để dùng credential, cần **UV** qua cơ chế được authenticator hỗ trợ.

### 8.2. Mật khẩu + chạm khóa không UV có thể là MFA?

**Có**, vì có hai loại yếu tố là **mật khẩu (kiến thức)** và **khóa mật mã đã đăng ký (sở hữu)**. Authenticator không nhất thiết phải tự thực hiện UV nếu một yếu tố kiến thức độc lập đã được verifier kiểm tra theo chính sách.

Nhưng để đáp ứng **một mức bảo đảm cụ thể**, hệ thống còn phải tuân thủ các yêu cầu về giao thức, bảo vệ authenticator, phiên và những điều kiện khác. Không chỉ dựa vào hai từ “password” và “security key”.

### 8.3. Một passkey có UV có thể cung cấp hai yếu tố qua một thao tác?

**Có thể.** Authenticator giữ hoặc kiểm soát private key của credential, đồng thời yêu cầu PIN/sinh trắc cục bộ; assertion phù hợp xác nhận UV. Người dùng có thể chỉ nhìn thấy một bước xác minh sinh trắc, nhưng phía xác thực sử dụng **quyền kiểm soát khóa + yếu tố kích hoạt**.

Không nên mặc định mọi passkey luôn có UV: chính sách `userVerification`, thiết bị và cấu hình có thể khác nhau. Khả năng **đồng bộ passkey** cũng ảnh hưởng đến thuộc tính bảo vệ khóa và việc đánh giá mức assurance.

## 9. Quan hệ với Authentication Assurance Level (AAL)

NIST SP 800-63B-4 mô tả các **Authentication Assurance Levels** để đánh giá độ tin cậy vào quy trình xác thực. Trong phạm vi bài học:

| Mức | Ý nghĩa khái quát | Vai trò của UP và UV |
| --- | --- | --- |
| **AAL1** | Có thể dùng xác thực một yếu tố với các yêu cầu bảo vệ tương ứng | Khóa chỉ có UP có thể nằm trong phương án một yếu tố phù hợp |
| **AAL2** | Yêu cầu bằng chứng hai yếu tố khác loại theo phương pháp được chấp nhận | Có thể kết hợp mật khẩu với authenticator sở hữu; hoặc sử dụng multi-factor cryptographic authenticator có UV phù hợp |
| **AAL3** | Mức bảo đảm cao hơn với yêu cầu mật mã, chống phishing và bảo vệ khóa chặt chẽ | UP/UV thôi **không đủ**; còn cần đặc tính khóa không thể xuất và các yêu cầu khác |

**Cờ UV=true không phải chứng nhận AAL2/AAL3.** Nó là một thuộc tính cần thiết trong một số luồng; verifier phải đánh giá toàn bộ authenticator, giao thức, credential binding, bảo vệ khóa, chính sách và vòng đời tài khoản.

### 9.1. Cờ UP không biến single-factor thành multi-factor

Một thiết bị giữ khóa mật mã đã đăng ký và bắt người dùng chạm để ký challenge vẫn chủ yếu chứng minh **quyền kiểm soát khóa**. UP không thêm một loại yếu tố. Với AAL2, verifier phải có yếu tố khác hợp lệ, hoặc authenticator phải đáp ứng yêu cầu multi-factor cryptographic authentication.

### 9.2. Sinh trắc cục bộ không đồng nghĩa AAL3

Vân tay hoặc nhận diện khuôn mặt có thể đáp ứng UV, nhưng **không đủ kết luận AAL3**. Ví dụ credential có private key có thể đồng bộ hoặc xuất sang thiết bị khác không tự đáp ứng yêu cầu non-exportable key của AAL3. Việc chọn AAL cần đánh giá theo phiên bản tiêu chuẩn và triển khai thực tế.

### 9.3. Chống phishing khác với xác minh người dùng

UV giúp giảm khả năng người lấy được thiết bị sử dụng credential khi không vượt qua được phép kiểm tra cục bộ. Còn **phishing resistance** của WebAuthn đến từ thiết kế gắn bằng chứng với **RP ID/origin và challenge**, khi verifier triển khai đúng. Đây là **hai thuộc tính khác nhau**.

Một authenticator có UV nhưng verifier không kiểm tra origin/RP ID đúng cách không thể được coi là an toàn chỉ nhờ cờ UV. Một khóa bảo mật không UV nhưng được dùng cùng mật khẩu trong WebAuthn đúng cách vẫn có thể cung cấp thành phần chống phishing cho bằng chứng sở hữu.

## 10. Tình huống đánh giá chi tiết

### Tình huống A — Chạm khóa trên màn hình đăng nhập

**Hiện tượng:** trình duyệt hiện “Touch your security key”. Người dùng chạm, khóa ký challenge; máy chủ xác minh chữ ký. Không có password/PIN/biometric riêng.

**Đánh giá:** đây là xác thực bằng khóa sở hữu với UP, **không tự là MFA**. Việc phải chạm không phải bằng chứng sinh trắc hay kiến thức.

**Cần hỏi thêm:** site có yêu cầu một yếu tố khác trước đó không, policy có yêu cầu UV không, verifier đã kiểm tra RP ID/origin/challenge đúng chưa?

### Tình huống B — Mật khẩu, sau đó chạm khóa

**Hiện tượng:** người dùng nhập password, sau đó chạm khóa bảo mật không PIN.

**Đánh giá:** knowledge + possession có thể tạo MFA. UP vẫn chỉ là thuộc tính của khóa. Nếu một người nhặt được khóa nhưng không biết password, luồng vẫn có lớp bảo vệ bổ sung — giả sử các cơ chế khác, đặc biệt recovery, không cho đi vòng.

### Tình huống C — PIN cục bộ trước khi dùng khóa

**Hiện tượng:** hệ thống hiển thị hộp thoại bảo mật của thiết bị yêu cầu PIN, sau đó có hoặc không thêm thao tác chạm; assertion có UV hợp lệ.

**Đánh giá:** authenticator có thể tạo bằng chứng multi-factor cryptographic authentication (possession + knowledge). Dù chỉ một authenticator, có thể đủ hai yếu tố. **Verifier vẫn phải xác minh UV** nếu chính sách yêu cầu.

### Tình huống D — Quét vân tay trên điện thoại khi đăng nhập bằng passkey

**Hiện tượng:** trình duyệt yêu cầu passkey, điện thoại thực hiện so khớp vân tay, sau đó tạo assertion.

**Đánh giá:** đây có thể là xác thực bằng quyền kiểm soát credential và sinh trắc kích hoạt, miễn bằng chứng mật mã hợp lệ và UV đã được xác minh. Đừng suy luận rằng server đã thu hoặc lưu vân tay; WebAuthn không yêu cầu RP nhận mẫu vân tay.

### Tình huống E — Chạm “Approve” trong ứng dụng thông báo

**Hiện tượng:** có thông báo push “Bạn có đang đăng nhập không?”, người dùng chạm Đồng ý.

**Đánh giá:** hành động chạm **không tự là UP/UV WebAuthn**. Nếu ứng dụng đã đăng ký thiết bị/khóa và tạo phản hồi xác thực hợp lệ, nó có thể góp phần chứng minh **quyền kiểm soát authenticator**. Chỉ nhìn nút “Approve” không cho biết đây có phải MFA, có user verification hay có chống phishing hay không.

**Rủi ro:** kẻ tấn công có mật khẩu có thể gửi nhiều yêu cầu để người dùng nhấn nhầm (MFA fatigue/push bombing). Nên cân nhắc number matching, context rõ, giới hạn yêu cầu và phương thức chống phishing tốt hơn cho tài khoản quan trọng.

### Tình huống F — Chỉ quét vân tay để mở điện thoại rồi nhập password web

**Hiện tượng:** điện thoại đã mở bằng sinh trắc, nhưng website không yêu cầu và không nhận assertion của authenticator.

**Đánh giá:** không thể coi website đã sử dụng UV/multi-factor chỉ vì điện thoại từng được mở khóa. Phải xét **lần xác thực của chính dịch vụ đó**.

## 11. Mối đe dọa và giới hạn của từng thuộc tính

| Mối đe dọa | Chạm/UP giúp gì? | UV giúp gì? | Kiểm soát bổ sung |
| --- | --- | --- | --- |
| Ứng dụng âm thầm yêu cầu authenticator ký | Có thể buộc tương tác hiện diện | Có thể yêu cầu kiểm tra người sử dụng | Bảo vệ endpoint, hiển thị yêu cầu rõ, kiểm tra origin |
| Kẻ khác nhặt được khóa không yêu cầu PIN | Chạm khóa có thể **không ngăn** kẻ nhặt dùng | UV cục bộ làm tăng rào cản | Thu hồi credential, đăng ký khóa dự phòng, phát hiện bất thường |
| Phishing hoặc trang giả | UP không đủ | UV không tự chống phishing | WebAuthn RP ID/origin/challenge, kiểm tra assertion |
| Đánh cắp phiên đăng nhập đã tạo | Không tự bảo vệ session đã bị lấy | UV tại lúc đăng nhập không bảo đảm session luôn an toàn | Cookie bảo vệ, timeout, reauthentication/step-up |
| Người dùng bị dụ chạm nhiều lần | Không kiểm tra ý định giao dịch | Có thể thêm rào cản, nhưng vẫn có thể bị dụ xác minh | Hiển thị ngữ cảnh, hạn chế yêu cầu, giao dịch được ràng buộc |
| Thiết bị đã bị chiếm quyền | UP/UV do thiết bị báo có thể bị ảnh hưởng tùy mức xâm nhập | Không thay thế bảo vệ khóa/thiết bị | Hardware isolation, updates, threat monitoring |
| Recovery yếu | Không cứu được tài khoản | Không cứu được tài khoản | Bảo vệ quy trình thêm/thay/khôi phục authenticator |

### 11.1. UP không phải xác nhận giao dịch

Một chữ ký WebAuthn được tạo cho **challenge xác thực** không mặc nhiên ràng buộc **số tiền chuyển khoản** hay **mục tiêu đổi cấu hình** vào quyết định của người dùng. Nếu hệ thống cần phê duyệt giao dịch cụ thể, phải thiết kế một cơ chế hiển thị và xác minh sự phê duyệt có ràng buộc với nội dung giao dịch theo giao thức phù hợp.

### 11.2. UV không phải định danh người thật tuyệt đối

Trong một thiết bị dùng chung, nhiều người có thể biết PIN mở khóa; cấu hình sinh trắc có thể cho phép nhiều mẫu được đăng ký. UV chỉ chứng minh **quá trình xác minh cục bộ đáp ứng policy của authenticator**, không trực tiếp chứng minh ai đang ở trước màn hình bằng tên pháp lý. Muốn đạt yêu cầu quản lý danh tính, còn phải đảm bảo enrollment, account binding, thiết bị và quyền truy cập.

## 12. Đăng ký, mất thiết bị và khôi phục: đừng để đường vòng phá vỡ UV

Một luồng đăng nhập yêu cầu UV chặt chẽ vẫn có thể bị suy yếu nếu kẻ tấn công chỉ cần biết mật khẩu hoặc truy cập email để tự đăng ký một authenticator mới.

Các bước cần kiểm soát:

1. **Enrollment:** ràng buộc credential public key với đúng tài khoản sau khi chủ thể vượt qua mức xác thực/phê duyệt phù hợp.
2. **Thêm authenticator:** nếu yêu cầu xác thực lại, phải đảm bảo bước này không yếu hơn chính sách bảo vệ tài khoản.
3. **Đổi/reset PIN hoặc sinh trắc:** xem ảnh hưởng tới quyền sử dụng authenticator và credential; không giả định mọi thiết bị có cơ chế giống nhau.
4. **Thu hồi:** mất khóa phải có cách chặn credential tương ứng và báo cho người dùng.
5. **Khôi phục:** dùng phương thức dự phòng đủ mạnh, hạn chế social engineering và có nhật ký kiểm toán.
6. **Thông báo:** thông báo khi có credential được thêm/xóa hoặc thay đổi chính sách UV.
7. **Phiên hiện hữu:** sau sự kiện nghiêm trọng như mất thiết bị, có thể cần đánh giá/thu hồi phiên, không chỉ xóa khóa khỏi danh sách.

**Câu hỏi quan trọng:** Nếu đăng nhập thường ngày yêu cầu authenticator có UV, **bước thêm khóa mới hoặc bỏ MFA có được phép chỉ bằng một mật khẩu không?** Nếu có, mức bảo vệ thực tế có thể thấp hơn mức mà màn hình đăng nhập thể hiện.

## 13. Bảng kiểm khi thiết kế hoặc kiểm toán xác thực

Một đội an ninh có thể xem trực tiếp bằng chứng triển khai thay vì dựa vào thông điệp “MFA enabled”.

| Câu hỏi kiểm tra | Bằng chứng mong muốn |
| --- | --- |
| Luồng dùng loại authenticator nào? | Tài liệu kiến trúc, enrollment và giao thức thực tế |
| “Touch” diễn ra ở đâu? | Nút thiết bị, cảm biến, UI ứng dụng hay bước trong authenticator |
| Có bằng chứng UP không? | Cờ UP trong assertion đã **xác minh** và chính sách xử lý |
| Có bằng chứng UV không? | Cờ UV trong assertion đã xác minh; không chỉ ảnh chụp màn hình PIN/vân tay |
| Chế độ `userVerification` được yêu cầu là gì? | `required`/`preferred`/`discouraged` theo loại thao tác |
| Backend có thực thi UV bắt buộc không? | Kiểm thử từ chối assertion hợp lệ về mật mã nhưng thiếu UV khi policy yêu cầu |
| Credential có gắn đúng tài khoản/RP không? | Public key binding, RP ID, origin, challenge và chữ ký hợp lệ |
| Có hai yếu tố độc lập không? | Bảng phân loại knowledge/possession/inherence, không chỉ số bước |
| Có mức AAL mục tiêu không? | Đối chiếu tiêu chuẩn và bằng chứng tất cả điều kiện liên quan |
| Có nguy cơ push fatigue/replay không? | Rate limits, freshness/challenge và kiểm soát yêu cầu |
| Enrollment/recovery có bảo vệ không? | Quy trình thay thế thiết bị, thu hồi, phát hiện bất thường |
| Có hỗ trợ khả năng tiếp cận không? | Phương án thay thế phù hợp cho người không dùng được một tương tác cụ thể |

### Mẫu kết luận kiểm toán ngắn

```text
Phương thức: WebAuthn credential đã đăng ký
Thao tác người dùng: Chạm khóa bảo mật
Bằng chứng mật mã: Đã kiểm tra chữ ký/challenge/RP ID/origin
UP: Có
UV: Không
Yếu tố khác trong cùng luồng: Không
Kết luận: Chứng minh sở hữu authenticator với UP,
           KHÔNG đủ để khẳng định MFA theo luồng này.
Điều kiện nâng cấp: Yêu cầu authenticator thực hiện UV
                    hoặc bổ sung một yếu tố khác phù hợp;
                    verifier phải kiểm tra/thi hành policy.
```

Đây là **mẫu giả định**, không phải kết luận cho một nhà cung cấp cụ thể.

## 14. Ma trận kiểm thử theo hành vi, không theo giao diện

Kiểm thử chỉ thực hiện trên **tài khoản lab và môi trường được ủy quyền**. Không thu thập PIN, vân tay hoặc private key của người khác.

| Ca kiểm thử | Điều kiện thử | Kết quả mong đợi |
| --- | --- | --- |
| K1 — UP bình thường | Authenticator đã đăng ký yêu cầu tương tác hiện diện | Assertion hợp lệ có UP theo policy |
| K2 — Chỉ chạm website | Click nút “Xác nhận” nhưng không có assertion hợp lệ | Không chấp nhận như bằng chứng WebAuthn |
| K3 — Yêu cầu UV | Policy buộc UV, authenticator không thực hiện UV | Verifier **từ chối**, không tạo phiên |
| K4 — UV thành công | PIN/sinh trắc cục bộ đạt, assertion hợp lệ với UV | Có thể chấp nhận nếu **các phép kiểm tra khác** đều đạt |
| K5 — PIN sai nhiều lần | Thử sai trong giới hạn được cho phép | Authenticator áp dụng cơ chế giới hạn/bảo vệ phù hợp |
| K6 — Chữ ký sai | Response không có chữ ký khớp public key | Verifier từ chối, dù cờ UP/UV được giả mạo là 1 |
| K7 — Challenge cũ | Dùng lại response của một phiên trước | Verifier từ chối replay |
| K8 — RP/origin không đúng | Bằng chứng dành cho RP khác | Verifier từ chối |
| K9 — Preferred không UV | Yêu cầu UV `preferred`, thiết bị không cung cấp UV | Xử lý theo policy đã công bố; không tự báo phiên là MFA |
| K10 — Recovery yếu | Thử luồng thêm khóa/khôi phục qua kênh phụ | Không được bỏ qua yêu cầu bảo vệ tài khoản |
| K11 — Khóa bị thu hồi | Dùng credential đã xóa khỏi tài khoản | Verifier từ chối |
| K12 — Hai người dùng chung thiết bị | Một người khác có thể mở khóa bằng PIN hợp lệ | Xác định rủi ro chia sẻ/ủy quyền; không coi UV là danh tính duy nhất |

**Một lỗi đặc biệt nghiêm trọng:** backend chấp nhận assertion có chữ ký đúng nhưng `UV=0` trong khi chính sách nói **UV bắt buộc**. Cần phân loại là lỗi thực thi chính sách; việc client từng gửi yêu cầu `required` không làm hành vi backend trở nên đúng.

### Lưu bằng chứng kiểm thử

Lưu loại authenticator, cấu hình yêu cầu UV, kết quả cờ **đã được xác minh**, trạng thái pass/fail, phiên bản hệ thống, thời điểm và mã ca kiểm thử. Không ghi PIN, dữ liệu sinh trắc, private key hoặc toàn bộ assertion nhạy cảm vào báo cáo công khai.

## 15. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Chạm khóa bằng ngón tay = quét vân tay.” | Cảm biến chạm thông thường là UP, không phải so khớp sinh trắc. |
| “Có UP thì đã xác minh đúng chủ tài khoản.” | UP không nhận diện người chạm. |
| “Có UV thì website không cần kiểm tra chữ ký.” | UV chỉ có giá trị trong assertion được xác minh đầy đủ. |
| “Khóa bảo mật bắt chạm luôn là MFA.” | Nếu chỉ chứng minh sở hữu khóa, đó có thể là một yếu tố. |
| “Mật khẩu + khóa chỉ cần chạm không thể là MFA.” | Hai yếu tố là kiến thức và quyền kiểm soát khóa; UV riêng của khóa không nhất thiết bắt buộc cho tổ hợp đó. |
| “Nhập PIN vào form website giống PIN cục bộ của FIDO.” | PIN kiểm tra trên server và activation secret của authenticator có vai trò khác nhau. |
| “Một passkey luôn có UV và đạt AAL3.” | Phải xét cờ UV thật, chính sách, kiểu khóa và yêu cầu assurance. |
| “`preferred` có nghĩa bắt buộc UV.” | `preferred` không bảo đảm mọi response đều có UV; verifier phải xét kết quả. |
| “Vân tay trên điện thoại nghĩa là mọi website đều dùng sinh trắc.” | Chỉ luồng xác thực có bằng chứng đã ràng buộc với website mới được tính. |
| “UP nghĩa là người dùng phê duyệt một giao dịch.” | UP không tự ràng buộc nội dung giao dịch hoặc quyền được ủy quyền. |
| “MFA chắc chắn chống phishing.” | Loại authenticator và giao thức quyết định mức chống phishing; UV không tự tạo phishing resistance. |
| “Càng nhiều thao tác càng bảo đảm hơn.” | Bằng chứng độc lập, chất lượng giao thức và recovery quan trọng hơn số thao tác. |

## 16. Bài tập thực hành và phân tích tình huống

### Bài tập 1 — Ba thao tác, ba kết luận

Phân tích: (A) nhấp nút trên website; (B) chạm vùng cảm ứng của khóa FIDO khi được yêu cầu; (C) xác minh PIN cục bộ trước khi khóa ký challenge. Với từng trường hợp, xác định **hành động vật lý**, **UP**, **UV** và bằng chứng sở hữu có thể quan sát. Nêu điều kiện còn thiếu trước khi kết luận verifier đã xác thực thành công.

### Bài tập 2 — Phát hiện nhận định MFA sai

Một website cho đăng nhập chỉ bằng khóa bảo mật có chạm, không yêu cầu PIN hoặc sinh trắc, không có password trước đó. Nhóm sản phẩm tuyên bố “Hai yếu tố: khóa bảo mật và chạm ngón tay”. Hãy sửa mô tả và đề xuất cách bổ sung xác thực đa yếu tố phù hợp.

### Bài tập 3 — Password + key touch

Một hệ thống yêu cầu password đúng, sau đó xác thực bằng khóa FIDO cần chạm nhưng không UV. Đây có thể là MFA không? Xác định hai yếu tố theo **loại bằng chứng**, rồi liệt kê các phép kiểm tra còn cần để khẳng định mức assurance.

### Bài tập 4 — Backend bỏ qua UV

Giao diện yêu cầu `userVerification: required`. Trong thử nghiệm kiểm soát, một assertion có chữ ký/challenge hợp lệ nhưng `UV=0` vẫn được backend chấp nhận. Hãy mô tả lỗi, tại sao UP không đủ sửa lỗi, và hành vi backend đúng phải như thế nào.

### Bài tập 5 — Sinh trắc trên máy dùng chung

Hai người dùng chung một thiết bị có nhiều mẫu vân tay đã được thêm vào. Dịch vụ nhận assertion có UV hợp lệ. Câu hỏi: UV có chứng minh chắc chắn người thực hiện là chủ tài khoản duy nhất không? Tổ chức cần thêm chính sách gì về thiết bị dùng chung, enrollment và kiểm soát tài khoản?

### Bài tập 6 — Push approval

Một ứng dụng hiển thị yêu cầu “Approve login” nhưng không cung cấp thông tin xác minh nguồn, dễ bị gửi nhiều push liên tiếp. Hãy phân biệt thao tác chạm nút, bằng chứng sở hữu thiết bị và UV; đề xuất biện pháp chống push fatigue và khi nào cần chuyển sang phishing-resistant authentication.

### Bài tập 7 — Lập bảng quyết định AAL

So sánh các luồng: (1) chạm khóa không UV; (2) password + khóa chạm; (3) khóa có PIN cục bộ và UV; (4) passkey có thể đồng bộ, có UV. Xác định **số yếu tố có thể chứng minh** và vì sao không thể dựa vào UP/UV một mình để tự kết luận AAL3.

### Bài tập 8 — Viết kế hoạch kiểm thử

Tạo một bảng test case cho dịch vụ yêu cầu xác thực WebAuthn với UV bắt buộc, bao gồm: không có UV, chữ ký không hợp lệ, challenge tái sử dụng, origin không khớp, mất thiết bị và đăng ký authenticator thay thế. Mô tả bằng chứng cần lưu mà không làm lộ secrets.

### Câu hỏi tự đánh giá

1. Chạm thiết bị, UP và UV khác nhau như thế nào?
2. Vì sao chạm cảm ứng không tự là sinh trắc?
3. UP có chứng minh chính người đăng ký tài khoản đã chạm khóa không?
4. Nếu `UP=1` nhưng `UV=0`, verifier có thể kết luận điều gì?
5. Tại sao phải kiểm tra chữ ký, challenge, origin và RP ID trước khi tin flags?
6. `required`, `preferred` và `discouraged` trong `userVerification` khác nhau ra sao?
7. Vì sao password + khóa chạm có thể là MFA, nhưng chỉ khóa chạm thì không tự là MFA?
8. PIN kích hoạt authenticator khác với PIN đăng nhập mà server kiểm tra ở đâu?
9. Vì sao UV không tự chứng minh AAL3 hoặc chống phishing?
10. Đường recovery yếu có thể làm suy giảm mức bảo đảm của luồng đăng nhập có UV thế nào?

## 17. Gợi ý đáp án và tiêu chí tự chấm

**Bài tập 1:** A chỉ chứng minh một thao tác UI, chưa phải UP/UV có thể kiểm chứng. B có thể đáp ứng UP trong một WebAuthn assertion hợp lệ, nhưng không tự chứng minh UV. C có thể cung cấp UV nếu PIN được xác minh cục bộ đúng cách; kiểm tra assertion và policy vẫn bắt buộc.

**Bài tập 2:** Khóa mật mã + chạm thông thường thể hiện **một yếu tố sở hữu** với kiểm tra UP. Không được tính cú chạm thành sinh trắc. Có thể bổ sung password độc lập hoặc dùng một authenticator yêu cầu UV phù hợp và được verifier kiểm tra đầy đủ.

**Bài tập 3:** Có thể là MFA nhờ **knowledge + possession**. UP không phải yếu tố thứ ba. Vẫn phải xác minh các yêu cầu về verifier, credential binding, replay, session và loại authenticator theo assurance mục tiêu.

**Bài tập 4:** Đây là lỗi **bỏ qua yêu cầu UV**. Verifier phải từ chối assertion thiếu UV trong luồng bắt buộc UV, không suy ra UV từ UP hoặc lời hứa của client.

**Bài tập 5:** UV chứng minh phép kiểm tra cục bộ của authenticator, **không bảo đảm định danh một người duy nhất** khi nhiều người có khả năng vượt qua kiểm tra. Cần quản trị thiết bị, enrollment, quyền chia sẻ và audit.

**Bài tập 7:** (1) thường một yếu tố possession; (2) có thể hai yếu tố knowledge + possession; (3) có thể multi-factor cryptographic authentication qua possession + activation secret; (4) có thể đa yếu tố nhưng khả năng đồng bộ khóa ảnh hưởng đặc tính bảo đảm. **AAL3 cần thêm yêu cầu ngoài UV**, đặc biệt bảo vệ khóa và chống phishing.

Một bài làm đạt yêu cầu cần phân biệt **bằng chứng mật mã**, **cờ thuộc tính**, **loại yếu tố**, **chính sách verifier** và **độ tin cậy toàn vòng đời**. Không chỉ trả lời “có chạm nên an toàn” hoặc “có PIN nên MFA”.

## 18. Kết luận

**Chạm thiết bị là hành động; User Presence là thuộc tính xác nhận tương tác của authenticator; User Verification là kết quả kiểm tra người sử dụng theo cơ chế cục bộ.** Ba khái niệm liên quan nhưng không tương đương. Một cú chạm có thể đáp ứng UP mà không có UV, và UP **không phải một yếu tố sinh trắc hoặc kiến thức** bổ sung.

Khi đánh giá MFA, hãy xem dịch vụ đang xác minh **quyền kiểm soát authenticator**, **yếu tố kiến thức/sinh trắc**, và **bằng chứng mật mã** nào. Với WebAuthn/FIDO, chỉ tin UP/UV sau khi xác minh chữ ký, challenge, credential binding, origin/RP ID và yêu cầu của verifier. Nếu UV là điều kiện bắt buộc, backend **phải từ chối** response thiếu UV, kể cả khi giao diện đã yêu cầu.

Khả năng xác thực tốt không nằm ở số lần người dùng chạm màn hình hay thiết bị, mà ở **loại bằng chứng độc lập, tính toàn vẹn của giao thức, cách triển khai policy và bảo vệ vòng đời tài khoản**.

### Tài liệu tham khảo

- [W3C Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/) — định nghĩa UP/UV, `authenticatorData`, flags và xác minh assertion.
- [W3C Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/) — các nội dung và cập nhật mới của WebAuthn, cần đối chiếu trạng thái chuẩn và phiên bản áp dụng.
- [NIST SP 800-63-4 — Digital Identity Guidelines](https://pages.nist.gov/800-63-4/) — nền tảng về danh tính và các yếu tố xác thực.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — yêu cầu authenticator, yếu tố kích hoạt và bảo đảm xác thực.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/) — activation secrets, cryptographic authenticators và yêu cầu bảo vệ.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/) — AAL1, AAL2 và AAL3.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) — độc lập yếu tố, phishing, enrollment và recovery.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/) — khái niệm passkey và các phương thức xác thực hiện đại.
