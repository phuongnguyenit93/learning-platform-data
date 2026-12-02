# Ngăn dùng lại phương tiện đã thu hồi và kiểm soát phiên đang hoạt động

## 1. Thu hồi MFA không đồng nghĩa đã chấm dứt truy cập

Một nhân viên báo mất khóa bảo mật đã dùng để đăng nhập tài khoản quản trị. Bộ phận hỗ trợ xóa khóa khỏi danh sách phương tiện MFA. Từ thời điểm đó, khóa không còn được dùng để **xác thực mới**. Tuy nhiên, người nhặt được thiết bị hoặc người đã chiếm tài khoản trước đó có thể đang nắm **cookie phiên, refresh token hoặc một phiên SSO hợp lệ**. Những phiên này không tự biến mất chỉ vì khóa đã bị xóa.

Một tình huống khác: điện thoại chứa ứng dụng sinh TOTP bị nghi lộ bí mật. Người dùng xóa ứng dụng trên điện thoại cũ, nhưng dịch vụ vẫn giữ seed TOTP cũ trong cơ sở dữ liệu. Bản sao seed mà kẻ tấn công đã lấy được vẫn có thể sinh mã hợp lệ. **Xóa ứng dụng không phải thu hồi authenticator tại bên xác minh**.

Bài học thuộc chương **Đăng ký và vòng đời yếu tố** trong kiến thức bảo mật **xác thực đa yếu tố (MFA)** tổng quát, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay một nhà cung cấp danh tính cụ thể.

**Sau bài học, bạn có thể:**

- Phân biệt **vô hiệu phương tiện xác thực**, **thu hồi chứng thư/credential**, **hủy thử thách đang chờ** và **thu hồi phiên/token**.
- Thiết kế một vòng đời authenticator có trạng thái rõ ràng, không cho phương tiện đã thu hồi được dùng lại.
- Hiểu vì sao cookie phiên, JWT access token, refresh token, SSO và thiết bị đã ghi nhớ cần được xử lý riêng.
- Chọn phạm vi thu hồi theo rủi ro: một phương tiện, các phiên gắn với thiết bị, hay toàn bộ phiên của tài khoản.
- Ngăn các lỗi cạnh tranh, cache cũ, đăng ký lại không kiểm soát và khôi phục bằng kênh đã bị chiếm.
- Xây dựng runbook và bộ kiểm thử chứng minh việc thu hồi **có hiệu lực**, thay vì chỉ thay đổi giao diện.

> **Nguyên tắc:** không dùng lại phương tiện đã thu hồi nghĩa là **bên xác minh phải từ chối bằng chứng mới của credential đó**. Kiểm soát phiên đang hoạt động là yêu cầu **bổ sung**: phải xử lý các quyền truy cập đã cấp trước khi hoặc trong khi thu hồi.

## 2. Những đối tượng nào thực sự cần thu hồi?

Trong hệ thống MFA, các đối tượng sau có vòng đời riêng:

| Đối tượng | Ý nghĩa | Ví dụ khi thu hồi |
| --- | --- | --- |
| **Authenticator / phương tiện** | Công cụ người dùng kiểm soát để tạo bằng chứng xác thực. | Khóa FIDO2 vật lý, ứng dụng TOTP, thiết bị push, thẻ PIV. |
| **Credential đã liên kết** | Bản ghi phía dịch vụ gắn public key, seed, số/định danh hoặc khóa xác thực với tài khoản. | Xóa/vô hiệu credential ID của passkey khỏi tài khoản. |
| **Authentication challenge** | Yêu cầu xác thực chưa hoàn tất, có thời hạn và trạng thái. | Hủy OTP hoặc push request còn `PENDING`. |
| **Session** | Trạng thái đăng nhập đã được cấp cho trình duyệt/ứng dụng. | Hủy phiên đang hoạt động trên điện thoại bị mất. |
| **Access token** | Bằng chứng ủy quyền truy cập tài nguyên trong một khoảng thời gian. | Chặn token đang hoạt động hoặc đợi hết hạn theo cơ chế được hỗ trợ. |
| **Refresh token / grant** | Phương tiện để xin access token mới mà không đăng nhập lại từ đầu. | Thu hồi refresh token family của thiết bị bị chiếm. |
| **Thiết bị được ghi nhớ** | Bản ghi tin cậy có thể giảm tần suất yêu cầu MFA. | Xóa trạng thái “remember this device” đã gắn với máy thất lạc. |
| **Tài khoản / quyền truy cập** | Danh tính và các quyền mà ứng dụng cho phép. | Khóa tài khoản khi nghi chiếm quyền toàn diện; gỡ vai trò khi nghỉ việc. |
| **Recovery credential** | Mã khôi phục, recovery contact hoặc phương thức khác để cấp lại authenticator. | Vô hiệu bộ recovery code bị lộ và cấp lại theo quy trình. |

**Xóa một dòng trong danh sách phương tiện không thay cho các bước còn lại.** Đặc biệt, thu hồi phương tiện không tự giải quyết các phiên đã được cấp, token có hiệu lực, thiết bị đã ghi nhớ hoặc quyền của tài khoản.

### 2.1. Phân biệt “mất thiết bị” và “lộ credential”

- **Mất điện thoại:** có thể phải thu hồi những credential đã đăng ký trên điện thoại và các phiên gắn với nó, tùy khả năng xác định.
- **Lộ seed TOTP:** không thể chỉ “thu hồi bản sao bị đánh cắp” nếu cả bản hợp lệ và bản sao dùng cùng seed. Cần **thay seed và vô hiệu seed cũ** tại verifier.
- **Lộ passkey của một dịch vụ:** RP phải từ chối credential public key tương ứng; việc xóa bản ghi ở một RP không tự xóa bản sao khóa trên thiết bị hay revoke credential của các RP khác.
- **Mất thẻ có chứng thư:** cần xem trạng thái **thẻ, khóa, chứng thư PKI và phiên**. Thu hồi chứng thư qua CA cũng không tự khóa tài khoản trong mọi dịch vụ hoặc thu hồi toàn bộ cookie.

## 3. Vòng đời của một authenticator

Một mô hình trạng thái tối thiểu có thể dùng:

| Trạng thái | Ý nghĩa | Có chấp nhận xác thực mới không? |
| --- | --- | --- |
| `PENDING_BINDING` | Đang liên kết, chưa hoàn thành kiểm tra ban đầu. | **Không**, trừ thao tác kiểm chứng liên kết có giới hạn. |
| `ACTIVE` | Phương tiện được đăng ký và đủ điều kiện theo chính sách. | **Có**, nếu bằng chứng và các điều kiện khác hợp lệ. |
| `SUSPENDED` | Bị tạm vô hiệu khi điều tra hoặc xử lý vận hành. | **Không** trong thời gian tạm dừng. |
| `REVOKED` | Liên kết đã bị thu hồi, không còn được phép xác thực. | **Không**. |
| `REPLACED` | Credential cũ đã được thay bằng credential mới. | **Không** đối với credential cũ. |
| `EXPIRED` | Credential/chứng thư hết hiệu lực theo chính sách. | **Không**. |

```mermaid
flowchart TD
    A["PENDING_BINDING"] -->|"Kiểm chứng enrollment thành công"| B["ACTIVE"]
    A -->|"Hủy hoặc hết hạn"| C["REVOKED"]
    B -->|"Tạm dừng khi nghi ngờ"| D["SUSPENDED"]
    D -->|"Khôi phục có phê duyệt"| B
    B -->|"Mất, lộ, nghỉ việc, yêu cầu thu hồi"| C
    B -->|"Thay phương tiện"| E["REPLACED"]
    B -->|"Hết hạn credential/chứng thư"| F["EXPIRED"]
    D -->|"Xác nhận rủi ro"| C
    C --> G["Không chấp nhận lại credential cũ"]
    E --> G
    F --> G
```

Mô hình trên là **đề xuất mô hình hóa**, không phải các tên trạng thái bắt buộc của NIST hay mọi nhà cung cấp. Với hệ thống thực tế, mỗi credential cần có **định danh ổn định**, owner, kiểu phương tiện, thời điểm liên kết, thời điểm thay đổi, trạng thái hiện hành và phiên bản trạng thái hoặc dữ liệu tương đương để tránh ghi đè.

### 3.1. Thu hồi là quyết định không thể đảo ngược bằng cách dùng lại bằng chứng cũ

Đối với credential được đánh dấu **thu hồi vĩnh viễn**, không nên đổi lại `ACTIVE` chỉ vì người dùng cắm lại thẻ hoặc OTP cũ bỗng khớp. Nếu cho phép sử dụng trở lại, phải có **quy trình cấp/đăng ký mới với xác minh danh tính phù hợp**, thường với khóa hoặc bí mật mới khi lý do thu hồi liên quan đến lộ lọt.

`SUSPENDED` có thể được mở lại sau điều tra và phê duyệt nếu xác định phương tiện vẫn an toàn. **Mở khóa tạm dừng** khác với **tái sử dụng credential bị xác nhận đã mất tin cậy**.

### 3.2. Cần ghi rõ lý do và thời điểm

Một sự kiện thu hồi nên ghi nhận:

- **Tài khoản và credential ID** bị tác động.
- Lý do: mất, nghi bị chiếm, lộ bí mật, thay thiết bị, chấm dứt hợp đồng hoặc yêu cầu người dùng.
- Chủ thể yêu cầu và người/hệ thống phê duyệt theo chính sách.
- **Thời điểm có hiệu lực** do hệ thống đáng tin cậy ghi nhận.
- Phạm vi: một authenticator, một thiết bị, nhiều phiên hay toàn bộ tài khoản.
- Kết quả thực thi, tình trạng lan truyền tới các dịch vụ liên quan và các lỗi cần xử lý.

Log chỉ lưu metadata cần thiết; **không lưu seed TOTP, private key, mã OTP, PIN, recovery code hoặc session token nguyên văn**.

## 4. Yêu cầu bắt buộc để ngăn dùng lại credential đã thu hồi

Khi nhận một yêu cầu xác thực mới, verifier không được chỉ kiểm tra chữ ký hay mã OTP có đúng. Nó còn cần kiểm tra **credential đang được phép sử dụng tại thời điểm quyết định**.

Một tập điều kiện cơ bản:

1. Credential thuộc đúng **tài khoản** đang xác thực.
2. Credential đã hoàn thành liên kết; trạng thái hiện tại là `ACTIVE`.
3. Credential không hết hạn, không bị thu hồi hoặc khóa theo chính sách.
4. Bằng chứng mật mã, OTP hoặc kết quả authenticator hợp lệ và **gắn đúng challenge/phiên**.
5. Đáp ứng chính sách chống replay, giới hạn số lần thử và mức bảo đảm yêu cầu.
6. Không có hạn chế tài khoản hoặc rủi ro khác cấm cấp quyền.

Ví dụ: khóa WebAuthn tạo được một **chữ ký hợp lệ về mặt toán học**, nhưng credential ID của khóa đã bị xóa khỏi danh sách tin cậy. Kết quả xác thực phải **bị từ chối**. Không được tự coi chữ ký hợp lệ là bằng chứng credential còn được phép đăng nhập.

### 4.1. Không chỉ xóa trên giao diện

Một lỗi nguy hiểm là ẩn phương tiện khỏi trang “Thiết bị của tôi”, trong khi backend vẫn nhận public key/seed cũ. Tác vụ xóa trong UI chỉ là **lệnh yêu cầu**; cần kiểm chứng rằng trạng thái verifier đã được cập nhật.

Mức tối thiểu sau thu hồi:

- Dùng phương tiện cũ tạo một yêu cầu **xác thực mới** trong môi trường kiểm thử → bị từ chối.
- Nếu có nhiều verifier/node, mọi node đều ngăn credential cũ khi quyết định xác thực.
- Một yêu cầu đăng nhập **đang chờ** bằng credential cũ không thể hoàn tất sau thu hồi.
- API liên kết lại không cho đăng ký credential đã thu hồi qua một đường không được phép.

### 4.2. Bảo vệ thao tác thu hồi khỏi lạm dụng

**Thu hồi là thao tác nhạy cảm**, nhưng cũng có thể là hành động khẩn cấp cần làm nhanh. Cần xác định quy trình theo ngữ cảnh:

- **Chủ tài khoản tự thu hồi:** yêu cầu xác thực lại phù hợp, nhất là khi xóa phương tiện mạnh hoặc cuối cùng.
- **Bộ phận hỗ trợ:** xác minh người yêu cầu, giới hạn quyền, ghi nhật ký và phê duyệt khi cần.
- **Hệ thống bảo mật tự thu hồi khi có tín hiệu rõ:** hành động theo quy tắc được phê duyệt, có cảnh báo và khả năng xử lý trường hợp sai.
- **Người quản trị nghỉ việc:** quy trình quản lý danh tính có thể chủ động vô hiệu tài khoản và các credential liên quan.

Nếu người dùng mất thiết bị và không còn authenticator để xác thực lại, họ cần **quy trình recovery**, không phải đường tắt gỡ MFA không cần bằng chứng.

## 5. Trình tự thu hồi an toàn

Một trình tự vận hành có thể gồm:

1. **Xác minh yêu cầu:** người yêu cầu có quyền thu hồi và đúng phạm vi.
2. **Đánh giá rủi ro:** phương tiện chỉ hỏng/mất hay có dấu hiệu kẻ khác đã đăng nhập?
3. **Đánh dấu không còn được chấp nhận tại verifier:** trạng thái credential chuyển sang `REVOKED`, có thời điểm và phiên bản thay đổi.
4. **Hủy thử thách chưa hoàn thành:** OTP/push/challenge liên quan không thể hoàn tất sau mốc thu hồi.
5. **Xử lý các phiên và token đã cấp:** phạm vi theo mức rủi ro; có thể phải hủy toàn bộ phiên và refresh token của tài khoản.
6. **Thu hồi trạng thái phụ:** các dấu tin cậy “remembered device”, phiên SSO, credential recovery bị nghi lộ, tùy trường hợp.
7. **Thông báo và kiểm toán:** gửi cảnh báo qua kênh được bảo vệ, không coi thông báo là bằng chứng đã xác thực.
8. **Đăng ký phương tiện mới:** chỉ sau quy trình xác minh/recovery phù hợp.
9. **Xác minh hiệu lực:** credential cũ không còn dùng được, các phiên cần thu hồi đã bị chặn và phương tiện mới hoạt động.

```mermaid
flowchart TD
    A["Nhận yêu cầu thu hồi"] --> B["Xác minh danh tính/quyền và phạm vi"]
    B --> C["Vô hiệu credential trong nguồn trạng thái tin cậy"]
    C --> D["Hủy challenge đang chờ / khóa tái liên kết trái phép"]
    D --> E{"Rủi ro chiếm phiên/token?"}
    E -->|Cao hoặc không xác định| F["Thu hồi các phiên, refresh token và trust grants liên quan"]
    E -->|Thấp, thay thiết bị theo kế hoạch| G["Quyết định phạm vi phiên theo policy"]
    F --> H["Đồng bộ dịch vụ và kiểm chứng"]
    G --> H
    H --> I["Thông báo, audit, cấp lại có xác minh"]
```

**Thứ tự có ý nghĩa:** trước tiên ngăn **xác thực mới** bằng credential không còn tin cậy, sau đó xử lý những quyền truy cập đã cấp theo phạm vi. Một hệ thống có yêu cầu an toàn cao có thể phải **chặn đồng thời** cả credential và phiên ngay tại thời điểm xử lý sự cố, thay vì chờ các bước chạy nền hoàn tất.

### 5.1. Không đánh đồng “đã nhận lệnh” với “đã có hiệu lực”

Khi một dịch vụ quản lý danh tính báo “đã xóa khóa”, cần biết việc đó nghĩa là:

- Lệnh đã được **ghi vào hàng đợi**?
- Credential đã chuyển `REVOKED` trong **nguồn trạng thái có thẩm quyền**?
- Các verifier/cache đã nhận thay đổi?
- Các phiên/token liên quan đã bị chặn theo chính sách?
- Các ứng dụng phụ thuộc đã cập nhật trạng thái chưa?

Trong hệ thống phân tán, một response thành công không tự chứng minh **mọi đường truy cập** đã ngừng hoạt động.

## 6. Đặc thù thu hồi theo từng phương thức MFA

| Phương tiện | Phải vô hiệu điều gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **FIDO2/WebAuthn security key** | Bản ghi credential ID/public key đã liên kết ở **Relying Party (RP)**. | Xóa trên một dịch vụ không xóa khóa vật lý hoặc credential của dịch vụ khác. |
| **Passkey đồng bộ** | Credential tương ứng ở RP, và nếu cần, các phiên/thiết bị liên quan. | RP có thể không xóa được private key đã đồng bộ trong hệ sinh thái người dùng; từ chối phía RP vẫn là bắt buộc. |
| **TOTP** | Seed/đăng ký TOTP cũ; không chấp nhận mã từ seed đó. | Hai ứng dụng dùng bản sao cùng seed không thể bị phân biệt chỉ từ một mã TOTP; thường phải **xoay seed**. |
| **HOTP** | Credential/bí mật HOTP và trạng thái counter. | Đừng chỉ reset bộ đếm để “thu hồi” một bản sao bí mật đã lộ. |
| **Push authenticator** | Bản ghi thiết bị/khóa xác thực, push binding và challenge đang chờ. | Xóa push token ở bên gửi thông báo không thay cho vô hiệu credential phía verifier. |
| **SMS/thoại OTP** | Ràng buộc số/kênh của tài khoản, các challenge chưa hết hạn và quyền sử dụng số cũ. | Đổi số điện thoại là thao tác nhạy cảm; số bị chuyển SIM/đổi chủ có thể vẫn nhận mã. |
| **Thẻ PKI/PIV** | Chứng thư/khóa hoặc trạng thái thẻ theo PKI, quyền tài khoản và phiên. | CRL/OCSP và cache có độ trễ; thu hồi chứng thư không tự hủy session. |
| **Recovery codes** | Bộ mã hoặc từng mã dùng một lần; trạng thái đã dùng. | Không cấp lại mã mới bằng một đường chỉ dựa vào mã/thiết bị đã mất tin cậy. |
| **Sinh trắc học cục bộ** | Credential/khóa mà sinh trắc được dùng để kích hoạt, hoặc quyền sử dụng authenticator. | Không thể “đổi vân tay” như đổi mật khẩu; xác thực từ xa thường dựa vào bằng chứng mật mã, không phải nhận mẫu vân tay. |

### 6.1. Ví dụ: TOTP đã bị sao chép

Nếu người dùng quét cùng QR chứa seed TOTP lên hai ứng dụng, cả hai có thể tạo **cùng mã** ở cùng bước thời gian. Khi một thiết bị bị mất hoặc seed bị nghi lộ, verifier **không thể biết mã nào đến từ bản sao nào** chỉ bằng giá trị OTP.

Cách xử lý an toàn là **vô hiệu seed cũ**, thực hiện enrollment với seed mới qua quy trình xác minh phù hợp và kiểm tra mã từ seed cũ bị từ chối. Việc xóa ứng dụng trên một điện thoại **không thu hồi** những bản sao đã tồn tại.

### 6.2. Ví dụ: thu hồi một passkey

Một RP có thể cho người dùng xem danh sách credential theo thiết bị/ngày đăng ký. Khi thu hồi credential ID `cred-A`, verifier phải từ chối những yêu cầu WebAuthn dùng `cred-A`, kể cả khi chữ ký vẫn kiểm tra được bằng public key cũ.

Nếu người dùng còn `cred-B` đã đăng ký và đáp ứng chính sách, họ có thể tiếp tục đăng nhập bằng `cred-B`. Không nên xóa mọi passkey trên tài khoản **nếu chỉ một credential mất tin cậy và rủi ro còn lại đã được đánh giá**; ngược lại khi nghi tài khoản bị chiếm hoặc danh sách credential đã bị thay đổi trái phép, có thể cần thu hồi rộng hơn.

## 7. Phiên còn hoạt động: tại sao revoke authenticator chưa đủ?

Một phiên được cấp sau khi MFA thành công có thể tiếp tục hoạt động **mà không hỏi lại MFA trên mọi request**. Nó có thể dựa vào:

- Cookie phiên do ứng dụng cấp.
- Token phiên ở Identity Provider (IdP) phục vụ SSO.
- Access token dùng gọi API.
- Refresh token cấp access token mới.
- Dấu tin cậy của một thiết bị đã được ghi nhớ.
- Phiên ứng dụng trên điện thoại hoặc máy trạm khác.

Ví dụ: kẻ tấn công chiếm phiên quản trị **trước** khi khóa FIDO2 bị thu hồi. Nếu ứng dụng vẫn chấp nhận cookie đó, kẻ tấn công có thể tiếp tục thao tác dù không còn khả năng dùng khóa cho lần đăng nhập mới.

**Hai câu hỏi phải trả lời riêng:**

1. **Credential cũ có thể xác thực mới nữa không?** → kiểm tra trạng thái authenticator.
2. **Quyền truy cập đã cấp trước đó còn được chấp nhận không?** → kiểm tra session/token/grant.

### 7.1. Thu hồi phiên phạm vi hẹp hay toàn bộ?

| Tình huống | Phạm vi nên xem xét | Lý do |
| --- | --- | --- |
| Thay khóa bảo mật theo kế hoạch, không nghi xâm phạm | Thu hồi credential cũ; xử lý phiên theo chính sách và mức rủi ro. | Tránh gián đoạn không cần thiết, nhưng phải đảm bảo thao tác thay khóa được xác thực đúng. |
| Mất một thiết bị, có thể nhận diện rõ các phiên trên thiết bị đó | Thu hồi credential và **phiên/refresh token gắn với thiết bị bị mất**. | Giảm rủi ro thiết bị bị người khác mở hoặc nắm token. |
| Lộ mật khẩu và seed TOTP, không biết attacker đã đăng nhập chưa | Thường cần **thu hồi các phiên/token của tài khoản**, thay bí mật và rà soát authenticator. | Không xác định được phiên nào còn tin cậy. |
| Phát hiện credential lạ được thêm vào tài khoản | Khóa/chặn rủi ro, thu hồi credential lạ và các phiên đáng ngờ; cân nhắc all-sessions revoke. | Có thể đã xảy ra account takeover. |
| Tài khoản nhân viên nghỉ việc | Vô hiệu account, authenticator, phiên/refresh token và quyền liên quan. | Chấm dứt quyền truy cập ở mọi đường. |
| Mất khóa dự phòng chưa từng dùng để đăng nhập trên thiết bị hiện tại | Thu hồi credential; quyết định về phiên đang hoạt động dựa trên tín hiệu rủi ro. | Không phải mọi mất phương tiện đều đồng nghĩa mọi phiên bị chiếm. |

Không có quy tắc “mọi lần thu hồi đều phải logout mọi thiết bị” phù hợp tất cả ứng dụng. Nhưng khi **nghi bị chiếm quyền** hoặc không thể chứng minh phiên nào an toàn, phạm vi thu hồi rộng là lựa chọn cần được xem xét nghiêm túc.

## 8. Cơ chế thu hồi phiên và token

### 8.1. Session server-side

Nếu trình duyệt giữ một **session ID** còn trạng thái lưu tại server, dịch vụ có thể:

1. Đánh dấu session là `REVOKED` hoặc xóa trạng thái có thẩm quyền.
2. Từ chối request sau đó mang session ID đó.
3. Thu hồi các session liên quan nếu chính sách yêu cầu.
4. Vô hiệu cookie ở phía người dùng khi có thể.

**Xóa cookie trên trình duyệt không đủ**: bản sao session ID đã bị đánh cắp vẫn có thể tồn tại ở nơi khác. Điểm quyết định là **server không còn chấp nhận** session ID.

### 8.2. JWT access token có thể tự xác minh

Một access token dạng **JWT ký số** có thể được API kiểm tra chữ ký và hạn sử dụng mà **không gọi lại IdP** trên mỗi request. Sau khi credential MFA bị thu hồi, JWT cũ có thể vẫn còn hợp lệ về mặt chữ ký và thời hạn.

Các phương án kiểm soát có thể gồm:

- **Access token ngắn hạn** để giới hạn thời gian còn có thể dùng nếu không có kiểm tra trạng thái.
- **Introspection hoặc trạng thái phiên/denylist** khi kiến trúc cho phép, đặc biệt cho API nhạy cảm.
- **Token/session version** hoặc mốc thu hồi mà resource server kiểm tra từ nguồn đáng tin.
- **Kiểm tra lại bảo đảm và tính mới** trước hành động đặc quyền, thay vì chỉ đọc claim cũ.
- **Sender-constrained token** trong một số kiến trúc để giảm khả năng dùng token bị sao chép; không thay việc xử lý token đã bị chiếm.

**Không thể bảo đảm thu hồi tức thì cho một JWT tự chứa chỉ bằng cách xóa credential MFA hoặc refresh token** nếu resource server vẫn chấp nhận token đó mà không kiểm tra trạng thái thu hồi. Thời điểm chặn được token phụ thuộc thiết kế và TTL thực tế.

### 8.3. Refresh token và token family

Refresh token thường dùng để xin access token mới. Nếu chỉ chặn access token hiện tại mà để refresh token của thiết bị bị mất còn hiệu lực, phía giữ refresh token có thể tiếp tục xin token mới.

Cần thu hồi **refresh token hoặc grant tương ứng** và, khi phù hợp, **toàn bộ token family** liên quan đến phiên bị chiếm. Nếu hệ thống hỗ trợ refresh token rotation, phải kiểm tra **phát hiện tái sử dụng** và phạm vi vô hiệu hóa theo thiết kế; không coi rotation một mình là thu hồi.

OAuth có tiêu chuẩn **RFC 7009 – Token Revocation** cho cơ chế thu hồi token ở authorization server; **RFC 7662 – Token Introspection** giúp resource server hỏi trạng thái token khi triển khai kiến trúc đó. Các đặc tính thu hồi và phạm vi liên đới phải được xác minh với nhà cung cấp/thực thi cụ thể.

### 8.4. “Remember this device” có thể là đường đi vòng MFA

Một hệ thống có thể lưu trạng thái **thiết bị đã tin cậy** để giảm số lần hỏi MFA. Khi thiết bị bị mất, chỉ thu hồi mã OTP hoặc khóa chưa chắc xóa dấu tin cậy đó.

Cần xác định bản ghi thiết bị/cookie tin cậy được lưu ở đâu, có thể thu hồi như thế nào và nó được phép bỏ qua những bước xác thực nào. Không giữ “trusted device grant” mãi mãi cho thiết bị đã bị báo mất.

## 9. SSO và ứng dụng liên kết: một lệnh thu hồi chưa chắc lan tới mọi nơi

Trong kiến trúc **Single Sign-On (SSO)**, người dùng đăng nhập ở **Identity Provider (IdP)** rồi truy cập nhiều ứng dụng dựa vào kết quả xác thực.

Giả sử người dùng đã đăng nhập ở IdP bằng khóa FIDO2. Sau đó:

1. IdP tạo phiên SSO.
2. Ứng dụng A nhận kết quả xác thực và cấp **phiên riêng của A**.
3. Ứng dụng B nhận token và cấp **phiên riêng của B**.
4. Khóa FIDO2 bị thu hồi tại IdP.

Việc IdP từ chối sử dụng lại khóa ở bước đăng nhập mới là cần thiết, nhưng **phiên của A và B vẫn có thể còn hoạt động**, tùy cách hai ứng dụng quản lý session. Ngay cả khi IdP đã logout, RP có thể vẫn chấp nhận cookie phiên cục bộ nếu không có cơ chế đồng bộ thu hồi hoặc hết hạn.

### 9.1. Các lớp cần kiểm tra

| Lớp | Câu hỏi | Biện pháp có thể cần |
| --- | --- | --- |
| **IdP authenticator registry** | Khóa/credential cũ đã bị vô hiệu chưa? | Từ chối xác thực mới với credential đã thu hồi. |
| **IdP SSO session** | Người dùng có thể tiếp tục SSO không? | Thu hồi phiên SSO phù hợp và các quyền gia hạn. |
| **Authorization server** | Refresh token/grant còn xin token mới được không? | Thu hồi token/grant liên quan. |
| **Relying Party A/B** | Ứng dụng đã cấp session cookie riêng chưa? | Logout/back-channel notification, kiểm tra phiên hoặc TTL phù hợp. |
| **Resource server/API** | JWT cũ có thể còn được chấp nhận offline không? | Introspection, trạng thái thu hồi hoặc thời hạn token đủ ngắn. |
| **Thiết bị được tin cậy** | Có cookie/registration cho phép giảm bước MFA không? | Thu hồi dấu tin cậy và yêu cầu xác thực lại khi cần. |

Một số giao thức/triển khai hỗ trợ **logout notification**, back-channel logout hoặc session management; nhưng không được giả định tất cả ứng dụng đều thực thi đúng việc hủy session khi nhận sự kiện.

### 9.2. Không nhầm xác thực với phân quyền

MFA giúp chứng minh người đang đăng nhập có quyền kiểm soát authenticator. Nhưng **thu hồi quyền** khi nghỉ việc, thay vai trò hoặc kết thúc hợp đồng là hoạt động **authorization/lifecycle** rộng hơn. Một người có thể không còn quyền dù authenticator chưa bị thu hồi; ngược lại, xóa authenticator không có nghĩa người đó lập tức mất mọi vai trò và token.

Với tài khoản bị chấm dứt quyền, kế hoạch cần bao phủ **identity, authenticator, sessions, tokens, application access và credential máy–máy** khi có liên quan.

## 10. Tính nhất quán khi thu hồi trong hệ thống nhiều node

Một hệ thống MFA có thể có nhiều verifier chạy song song, cache bản ghi authenticator và hàng đợi gửi sự kiện. Khi người dùng thu hồi khóa ở node A, node B có thể vẫn giữ bản ghi `ACTIVE` trong cache.

Hai lỗi phổ biến:

- **Stale cache:** node B tiếp tục nhận credential cũ trong khoảng thời gian cache chưa được cập nhật.
- **Race condition:** verifier bắt đầu kiểm tra chữ ký khi credential còn `ACTIVE`; đúng lúc đó một request khác đổi trạng thái thành `REVOKED`. Nếu verifier không kiểm tra lại trước khi cấp phiên, nó có thể chấp nhận sau mốc thu hồi.

### 10.1. Nguồn trạng thái có thẩm quyền

Nên có **nguồn dữ liệu được tin cậy** cho trạng thái credential, cùng quy tắc nhất quán rõ ràng:

- Trạng thái `REVOKED` có **thời điểm và phiên bản**; không bị bản ghi cũ ghi đè thành `ACTIVE`.
- Đường xác thực quyết định trên **trạng thái đủ mới** theo yêu cầu bảo mật. Những tác vụ rủi ro cao có thể cần truy vấn trực tiếp/trạng thái được đồng bộ chặt thay vì tin cache lâu.
- Sự kiện thu hồi được phát tới các node phụ thuộc, nhưng **phát sự kiện không tự là bằng chứng tất cả đã xử lý xong**.
- Hệ thống có cơ chế retry phát sự kiện, phát hiện nơi chưa đồng bộ và kiểm chứng sau thu hồi.
- Khi một node không thể kiểm tra trạng thái authenticator và chính sách yêu cầu chắc chắn đã thu hồi có hiệu lực, **không cấp phiên bảo đảm cao bằng cách giả định trạng thái là ACTIVE**.

Mức nhất quán cụ thể là quyết định kiến trúc. Nếu phải có hiệu lực gần tức thì cho giao dịch rủi ro cao, một cache cập nhật sau vài phút **không đáp ứng mục tiêu**. Nếu có giới hạn kỹ thuật không thể đảm bảo chặn tức thì ở mọi nơi, cần nói rõ **khoảng hiệu lực tối đa còn lại**, áp dụng kiểm soát bù trừ và giám sát.

### 10.2. Thứ tự sự kiện không được đảo ngược trạng thái

Giả sử sự kiện:

```text
10:00:00  Credential K có trạng thái ACTIVE, version 5
10:00:01  Thu hồi K -> REVOKED, version 6
10:00:02  Node B nhận sự kiện REVOKED v6
10:00:03  Node B nhận muộn một sự kiện ACTIVE v5
```

Nếu node B chỉ ghi đè theo **thứ tự nhận message**, credential sẽ bị “hồi sinh”. Phải kiểm tra **version/thứ tự logic** và chính sách trạng thái: sự kiện cũ không thể thay một quyết định thu hồi mới.

Tương tự, request “thêm lại phương tiện” phải qua **quy trình enrollment mới**, không được biến thành thao tác cập nhật `REVOKED→ACTIVE` mà không xác minh.

### 10.3. Khóa cạnh tranh tại thời điểm xác thực

Một thiết kế cần xác định **điểm quyết định cuối cùng**: trước khi cấp phiên/token, verifier phải chắc chắn rằng credential vẫn được phép tại mốc xét theo chính sách. Có thể dùng transaction, conditional update, version check hoặc cơ chế tương đương. Không thể chỉ làm:

```text
Đọc credential ACTIVE
... chờ tính toán / mạng ...
Cấp phiên
```

mà không xét việc credential đã bị thu hồi trong thời gian chờ. Phạm vi đồng bộ, độ trễ tối đa và khả năng fail-closed phải được kiểm thử bằng các yêu cầu cạnh tranh có chủ đích trên môi trường lab.

## 11. Tái đăng ký: tránh “hồi sinh” credential cũ

Sau thu hồi, người dùng có thể được phép đăng ký **authenticator mới**. Tuy nhiên cần ngăn một số đường vòng:

1. Người đang giữ phiên bị chiếm tự thêm authenticator mới trước hoặc sau khi chủ tài khoản thu hồi khóa.
2. Một API enrollment nhận lại **cùng credential ID** đã thu hồi mà không kiểm tra lịch sử.
3. Người dùng bị lừa quét cùng **QR seed TOTP cũ**, khiến bí mật đã lộ tiếp tục được dùng.
4. Recovery workflow chỉ dựa vào email/số điện thoại đã bị chiếm để gỡ MFA rồi thêm thiết bị của kẻ tấn công.
5. Một service phụ dùng bản sao danh sách authenticator cũ, cho phép liên kết credential mà dịch vụ chính đã từ chối.

### 11.1. Đăng ký lại phải là sự kiện có kiểm soát

Một quy trình đúng thường bao gồm:

- Xác minh danh tính bằng phương thức còn tin cậy hoặc **account recovery** phù hợp khi không còn phương tiện.
- Tạo **bí mật hoặc credential mới** khi sự cố liên quan đến lộ seed/khóa; không tái dùng bí mật đã mất tin cậy.
- Kiểm tra challenge enrollment, user verification và yêu cầu bảo đảm.
- Ràng buộc credential mới với đúng tài khoản và **chống đăng ký trùng ngoài ý muốn**.
- Giữ dấu vết lịch sử credential đã thu hồi, ví dụ **tombstone/ID và mốc thu hồi**, trong phạm vi phù hợp để hỗ trợ kiểm soát tái sử dụng.
- Gửi thông báo, ghi audit và kiểm tra danh sách authenticator sau khi hoàn tất.
- Xem xét thu hồi phiên cũ hoặc yêu cầu step-up trước khi cho thay đổi quyền nhạy cảm.

Một khóa bảo mật vật lý có thể tạo **một credential WebAuthn mới** cho cùng RP nếu chính sách và quy trình đăng ký cho phép. Nếu **chính thiết bị vật lý** bị đánh giá không còn tin cậy, không nên cho đăng ký lại chỉ bằng cách tạo credential khác trên thiết bị đó. Vì vậy cần tách khái niệm **thu hồi credential** với **cấm một thiết bị/loại thiết bị** theo chính sách và khả năng nhận diện thực tế.

### 11.2. Không làm mất đường đăng nhập hợp lệ cuối cùng một cách vô ý

Nếu người dùng muốn xóa authenticator cuối cùng đáp ứng chính sách, hệ thống nên cảnh báo và hướng dẫn đăng ký phương tiện thay thế hoặc chuyển sang quy trình recovery có kiểm soát. Không nên vô tình để họ **không còn phương thức đăng nhập hợp lệ**, nhưng cũng không được vì thế tự kích hoạt lại phương tiện đã nghi bị chiếm.

Trong tình huống khẩn cấp, **thu hồi trước để ngăn lạm dụng** có thể quan trọng hơn việc giữ khả năng đăng nhập tức thì. Đường lấy lại quyền truy cập phải nằm trong quy trình khôi phục được phê duyệt.

## 12. Xác thực lại và mức bảo đảm của phiên sau thu hồi

Một phiên đang hoạt động thường mang **ngữ cảnh xác thực**: phương thức đã sử dụng, thời gian xác thực, chính sách đã thỏa và đôi khi thiết bị liên quan. Sau khi một authenticator đã bị thu hồi, không nên chỉ nhìn vào phiên cũ rồi cho phép thao tác đặc quyền vô thời hạn.

Những câu hỏi cần trả lời:

- Phiên được cấp sau một lần xác thực bằng **credential nào**?
- Credential đó bị thu hồi do **thay thiết bị bình thường** hay do **nghi bị chiếm**?
- Phiên được cấp trước hay sau thời điểm cảnh báo?
- Tài nguyên hiện tại yêu cầu MFA ở mức nào và **xác thực gần thời điểm thao tác** đến đâu?
- Còn phương tiện khác tin cậy để **step-up** không?

Ví dụ một nhân viên thay khóa theo kế hoạch nhưng phiên cũ vẫn còn trong thời gian hợp lệ: chính sách có thể cho xem trang ít rủi ro trong phiên hiện có. Tuy nhiên thao tác **thêm quản trị viên** có thể yêu cầu xác thực lại bằng khóa mới đủ bảo đảm.

Ngược lại, khi seed TOTP và mật khẩu đều bị lộ, hệ thống nên xem các phiên từ khoảng thời gian có nguy cơ là **không còn tin cậy**, thu hồi và yêu cầu đăng nhập lại qua phương tiện đã được xác minh.

**Không được “nâng nhãn” phiên** chỉ vì tài khoản sau đó đã đăng ký authenticator mạnh hơn. Mức bảo đảm của phiên phụ thuộc vào **bằng chứng xác thực thực tế đã kiểm tra**, không phải phương tiện hiện có trong profile.

## 13. Runbook thu hồi theo từng kịch bản

### 13.1. Mất điện thoại nhưng chưa thấy dấu hiệu xâm phạm

1. Người dùng báo mất qua kênh chính thức; xác minh quyền yêu cầu.
2. Xác định **authenticator nào có trên điện thoại**: push, passkey, TOTP, SMS binding và các phương tiện khác theo hồ sơ.
3. Thu hồi credential và **các phiên/refresh token gắn với thiết bị**, nếu xác định được; đánh giá thêm khả năng chiếm quyền từ xa.
4. Hủy challenge đang chờ trên thiết bị mất.
5. Dùng phương tiện dự phòng đủ mức bảo đảm hoặc account recovery để đăng ký thiết bị mới.
6. Kiểm tra trạng thái tài khoản, thông báo thay đổi và thử lại bằng credential cũ trong lab/kiểm tra hệ thống.

Không được suy ra mọi credential thuộc điện thoại chỉ từ số điện thoại hoặc nickname: cần **bản ghi liên kết đáng tin**.

### 13.2. Nghi tài khoản bị chiếm và có phương tiện lạ

1. Đánh dấu sự cố, hạn chế các thao tác rủi ro trong khi xử lý.
2. Thu hồi phương tiện lạ và những authenticator bị nghi lộ.
3. **Thu hồi toàn bộ phiên/refresh token có thể đã bị chiếm**, xem xét cả phiên SSO và ứng dụng liên kết.
4. Kiểm tra thay đổi email, số điện thoại, recovery codes, các khóa mới và quyền cấp thêm.
5. Bảo vệ lại tài khoản bằng phương thức được xác minh, đổi bí mật đã lộ, khôi phục quyền đúng.
6. Rà soát log và nguồn xâm phạm (phishing, malware, session theft, helpdesk bypass), theo dõi tái diễn.

Chỉ đổi mật khẩu hoặc chỉ xóa khóa lạ **chưa đủ** nếu token và quyền đã cấp vẫn còn sử dụng được.

### 13.3. Thu hồi do nghỉ việc hoặc chuyển vai trò

1. Vô hiệu hoặc điều chỉnh **tài khoản và quyền** theo yêu cầu nhân sự.
2. Thu hồi phương tiện MFA gắn với quyền không còn hợp lệ.
3. Thu hồi IdP sessions, RP sessions, refresh token và các grant liên quan.
4. Thu hồi chứng thư, credential được quản lý và thiết bị tin cậy theo phạm vi tổ chức.
5. Kiểm tra những ứng dụng độc lập chưa tích hợp SSO hoặc provisioning.
6. Đối soát kết quả, lưu audit và xử lý các hệ thống không thể thu hồi ngay.

Đừng bỏ sót **quyền truy cập ngoài SSO** hoặc một ứng dụng SaaS có phiên riêng dài hạn.

### 13.4. Thu hồi nhầm một credential hợp lệ

Thu hồi nhầm có thể gây gián đoạn. Không nên sửa bằng cách **bật lại credential đã bị gắn mốc REVOKED** nếu chính sách coi thu hồi là vĩnh viễn. Hãy kiểm tra sự cố, thực hiện quy trình cấp lại hoặc khôi phục được phê duyệt, ghi lý do và bảo đảm chỉ người đúng quyền được tái đăng ký.

## 14. Ghi log, giám sát và thông báo an toàn

Thu hồi là sự kiện bảo mật có thể dùng cho kiểm toán và phát hiện chiếm quyền. Nhưng log quá chi tiết có thể tiết lộ dữ liệu nhạy cảm.

| Sự kiện cần quan sát | Dữ liệu phù hợp | Không nên lưu |
| --- | --- | --- |
| Liên kết authenticator | Tài khoản, credential ID dạng tham chiếu, loại, thời gian, người/luồng phê duyệt. | Seed TOTP, QR enrollment, PIN. |
| Thu hồi authenticator | Lý do, người yêu cầu, thời điểm hiệu lực, phạm vi, trạng thái thực thi. | Bí mật, private key, OTP. |
| Xác thực bằng credential đã thu hồi | Định danh tham chiếu, verifier, thời gian, kết quả từ chối, request ID. | Bằng chứng nguyên văn có thể tái sử dụng hoặc thông tin nhạy cảm không cần thiết. |
| Thu hồi session/token | Định danh nội bộ hoặc giá trị đã băm theo chính sách, app/thiết bị, phạm vi. | Session ID/JWT/refresh token đầy đủ. |
| Đăng ký lại/recovery | Phương pháp, người phê duyệt, cảnh báo, thời gian hoàn tất. | Recovery code plaintext hoặc tài liệu chứng minh danh tính không cần lưu. |
| Đồng bộ sự kiện | Node nhận, version trạng thái, độ trễ truyền, lỗi retry. | Secret và payload không cần cho vận hành. |

Các metric hữu ích:

- **Thời gian từ quyết định thu hồi đến khi các verifier từ chối credential cũ**.
- Tỷ lệ kiểm thử chặn credential đã thu hồi thành công.
- **Số phiên/token còn hiệu lực sau mốc thu hồi** trong phạm vi phải hủy.
- Độ trễ và số node/ứng dụng chưa nhận sự kiện.
- Tỷ lệ thu hồi do mất thiết bị, nghi bị chiếm, thay theo kế hoạch hoặc nghỉ việc.
- Số yêu cầu liên kết authenticator mới ngay sau khi thu hồi.
- Tỷ lệ thất bại recovery hợp lệ và các ngoại lệ xử lý thủ công.

Thông báo cho người dùng nên nói rõ **phương tiện nào đã bị thu hồi**, hành động tiếp theo và nơi báo cáo nếu họ không yêu cầu. Một email/push thông báo có thể là dấu hiệu hữu ích, nhưng **không phải một yếu tố xác thực** và không thay cho việc ghi trạng thái tại verifier.

## 15. Logic quyết định tối thiểu, độc lập ngôn ngữ

Đây là **mô tả kiến trúc**, không phải mã triển khai có thể sao chép vào production. Mỗi thành phần phải xác định chính sách, nguồn dữ liệu và bảo đảm nhất quán.

```text
KHI NHẬN YÊU CẦU XÁC THỰC:
  account = tìm danh tính hợp lệ
  credential = tìm credential theo ID và tài khoản

  nếu account bị vô hiệu:
      TỪ CHỐI

  nếu credential không tồn tại hoặc trạng thái != ACTIVE:
      TỪ CHỐI

  nếu bằng chứng không hợp lệ / challenge đã hủy / đã dùng:
      TỪ CHỐI

  nếu không thỏa mức bảo đảm hoặc điều kiện phiên:
      TỪ CHỐI

  kiểm tra trạng thái credential tại điểm quyết định cấp phiên
  nếu credential đã bị thu hồi trong lúc xác minh:
      TỪ CHỐI

  cấp phiên với phương thức, thời gian, credential tham chiếu
  áp dụng giới hạn phiên và ghi log an toàn

KHI THU HỒI CREDENTIAL:
  xác minh thẩm quyền và phạm vi
  cập nhật trạng thái REVOKED trong nguồn tin cậy
  lưu version/thời điểm, tránh ACTIVE cũ ghi đè
  hủy challenge chưa hoàn tất của credential
  đánh giá mức rủi ro để thu hồi session/refresh token
  xóa hoặc vô hiệu trusted-device grants liên quan
  thông báo cho IdP/RP/API và theo dõi việc lan truyền
  thông báo cho người dùng, ghi audit và kiểm chứng kết quả
```

Trong các hệ thống có yêu cầu chặn tức thì, việc **đánh giá trạng thái cuối cùng và cấp phiên** phải được thiết kế tránh khoảng thời gian cạnh tranh. Không nên dùng đoạn giả mã trên để kết luận chỉ cần thêm một lệnh kiểm tra `ACTIVE` là giải quyết được mọi race condition.

## 16. Ma trận kiểm thử thu hồi và kiểm soát phiên

Thử trong **môi trường được phép**, dùng tài khoản và credential test. Không cố dùng khóa hoặc phiên của người khác.

| Bài kiểm tra | Thao tác mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| **Credential đã thu hồi** | Ký một challenge mới bằng khóa cũ. | Verifier từ chối dù chữ ký toán học hợp lệ. |
| **TOTP seed bị lộ** | Thu hồi seed A, đăng ký seed B rồi nhập OTP từ A. | Seed A bị từ chối; chỉ B đủ điều kiện khi đúng chính sách. |
| **Push đang chờ** | Tạo push challenge, sau đó revoke thiết bị trước khi approve. | Challenge không thể chuyển sang verified. |
| **Đến chậm qua hai verifier** | Node B giữ cache ACTIVE sau khi A revoke. | Node B không được cấp phiên mới theo mục tiêu đồng bộ/nhất quán đã định. |
| **Race revoke và login** | Gửi lệnh thu hồi cùng lúc với yêu cầu xác thực. | Không cấp phiên trái chính sách sau điểm thu hồi có hiệu lực. |
| **Sự kiện đảo thứ tự** | Phát lại ACTIVE v5 sau REVOKED v6. | Trạng thái vẫn là REVOKED. |
| **Đăng ký lại credential cũ** | Thử dùng lại credential ID/seed bị thu hồi qua đường enrollment. | Bị từ chối hoặc buộc enrollment mới đúng chính sách; không “hồi sinh” âm thầm. |
| **Session server-side** | Thu hồi phiên rồi gửi request với cookie cũ. | Server từ chối cookie đó. |
| **JWT tự chứa** | Revoke credential nhưng gửi access token chưa hết hạn đến API không introspect. | Nhận diện được **giới hạn còn hợp lệ**; thiết kế phải đáp ứng TTL và chính sách revocation mục tiêu. |
| **Refresh token** | Thu hồi phiên/refresh family rồi xin access token mới. | Bị từ chối. |
| **SSO multi-app** | Logout IdP, thử lại với cookie riêng của RP A/B. | Các RP phải đáp ứng chính sách đã xác định; không giả định logout IdP đủ. |
| **Trusted device** | Thu hồi thiết bị đã ghi nhớ và thực hiện lần đăng nhập mới. | Không còn được bỏ qua MFA dựa trên trust cũ. |
| **Phiên mức thấp** | Dùng phiên chỉ có phương thức yếu sau khi thu hồi khóa mạnh. | Không tự được nâng lên mức mạnh; tác vụ nhạy cảm cần step-up. |
| **Mất phương tiện nhưng có khóa dự phòng** | Dùng khóa dự phòng đúng policy để đăng ký mới. | Quy trình hợp lệ, ghi log và không dùng lại khóa cũ. |
| **Mất mọi phương tiện** | Bắt đầu account recovery với bằng chứng chưa đủ. | Không cấp quyền đặc quyền hoặc liên kết khóa mới khi chưa đạt chính sách. |
| **Nghỉ việc** | Vô hiệu account và thử qua token/app còn tồn tại. | Đường truy cập thuộc phạm vi phải thu hồi bị chặn. |
| **Thiết bị offline** | Thu hồi từ server khi thiết bị mất vẫn offline, rồi thiết bị kết nối lại. | Verifier từ chối credential/phiên bị thu hồi; không đòi xóa khóa trên thiết bị trước mới an toàn. |

**Quan trọng:** riêng bài kiểm tra JWT cần phân biệt **hành vi hệ thống hiện tại** và **mục tiêu bảo mật**. Nếu API được thiết kế chỉ kiểm tra chữ ký và `exp`, JWT cũ có thể tiếp tục dùng tới hạn; kết quả test này bộc lộ giới hạn chứ không phải bằng chứng thu hồi đã đạt yêu cầu. Nếu yêu cầu chặn tức thì, cần thêm cơ chế kiểm tra trạng thái phù hợp.

## 17. Ba tình huống phân tích

### Tình huống A – Thu hồi khóa nhưng cookie còn sống

Người dùng báo mất khóa FIDO2. Dịch vụ xóa credential ID khỏi profile; người đã chiếm một cookie phiên vẫn tiếp tục đọc dữ liệu.

**Câu hỏi:** credential đã được thu hồi đúng chưa? Điều gì còn thiếu ở session management? Cần thu hồi những token/phiên nào nếu chưa xác định được phạm vi xâm phạm?

**Gợi ý:** có thể đã chặn xác thực mới nhưng chưa chặn truy cập qua phiên đã cấp. Phải đánh giá session cookie, IdP session, refresh token và RP sessions.

### Tình huống B – Một seed TOTP được sao chép

Người dùng đăng ký TOTP bằng QR và sao lưu QR vào nơi không an toàn. Sau khi mất điện thoại, họ cài lại ứng dụng bằng đúng QR cũ. Đồng thời kẻ khác đã giữ ảnh QR đó.

**Câu hỏi:** làm sao dịch vụ biết mã do ai tạo? Vì sao xóa ứng dụng cũ không đủ? Phương án sửa có cần seed mới không?

**Gợi ý:** hai bản sao dùng cùng seed tạo mã tương tự. Cần thu hồi seed cũ ở verifier, đăng ký seed mới và bảo vệ quy trình enrollment.

### Tình huống C – Hai node lệch trạng thái

Node A đã ghi `REVOKED v6`, nhưng node B chưa nhận sự kiện và vẫn cho phép đăng nhập bằng dữ liệu `ACTIVE v5`.

**Câu hỏi:** đây là lỗi đồng bộ hay lỗi thuật toán mật mã? Cần cơ chế nào để sự kiện cũ không hồi sinh credential? Làm sao kiểm chứng thời gian có hiệu lực thu hồi?

**Gợi ý:** chữ ký có thể hợp lệ; lỗi là **quản lý trạng thái và tính nhất quán**. Dùng nguồn tin cậy, version, quy tắc chặn và phép thử cạnh tranh.

## 18. Checklist nghiệm thu trước khi công bố tính năng thu hồi

- [ ] Mỗi authenticator có ID, chủ sở hữu, trạng thái và thời điểm thay đổi đủ để theo dõi.
- [ ] Credential `REVOKED`/`REPLACED`/`EXPIRED` không được dùng để xác thực mới.
- [ ] Verifier kiểm tra trạng thái theo mức nhất quán đáp ứng yêu cầu bảo mật.
- [ ] Không có cache hoặc sự kiện cũ có thể ghi đè trạng thái thu hồi.
- [ ] Challenge OTP/push còn chờ của credential thu hồi được vô hiệu hóa.
- [ ] Thử cạnh tranh giữa **revoke và login** đã đạt yêu cầu.
- [ ] Quy tắc thu hồi **session server-side, refresh token và access token** được xác định rõ.
- [ ] Đã biết giới hạn thu hồi JWT tự chứa và khoảng thời gian token có thể còn hợp lệ.
- [ ] Có cơ chế xử lý **phiên SSO và RP sessions** theo phạm vi đã cam kết.
- [ ] Trusted-device grants và các đường bỏ qua MFA liên quan được thu hồi khi cần.
- [ ] Phân biệt **thu hồi một credential** với **thu hồi cả tài khoản hoặc thiết bị**.
- [ ] Khi nghi chiếm quyền, có runbook mở rộng thu hồi phiên/token và điều tra thay đổi quyền.
- [ ] Đăng ký lại authenticator phải được xác minh; credential cũ không bị “hồi sinh”.
- [ ] Recovery và support không cho phép bỏ qua yêu cầu bảo mật bằng kênh đã bị chiếm.
- [ ] Có audit, thông báo, cảnh báo và chỉ số thời gian thu hồi có hiệu lực.
- [ ] Có thử nghiệm trên nhiều node/ứng dụng và tiêu chí **blockers** nếu thu hồi chưa lan truyền.

## 19. Tài liệu tham khảo và kết luận

Tài liệu tham khảo cho việc đánh giá thiết kế MFA và phiên truy cập:

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): vòng đời authenticator, liên kết, mất phương tiện, thu hồi, phiên và khôi phục.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): thay/thu hồi phương tiện, bảo vệ enrollment và recovery.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): phiên đăng nhập, quản lý session ID, hết hạn và vô hiệu hóa.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, bảo vệ thay đổi tài khoản và phiên.
- [IETF RFC 7009 – OAuth 2.0 Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009): cơ chế endpoint thu hồi token.
- [IETF RFC 7662 – OAuth 2.0 Token Introspection](https://datatracker.ietf.org/doc/html/rfc7662): kiểm tra trạng thái token qua authorization server.
- [IETF RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://datatracker.ietf.org/doc/html/rfc9700): bảo vệ token/refresh token và các biện pháp an toàn liên quan.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): credential ID, public-key credential, ràng buộc challenge và xác minh RP.
- [IETF RFC 5280 – X.509 Certificate and CRL Profile](https://datatracker.ietf.org/doc/html/rfc5280): kiểm tra chứng thư và xử lý thu hồi trong hệ thống PKI.

**Kết luận:** thu hồi một phương tiện MFA chỉ có hiệu lực khi **mọi verifier có trách nhiệm không còn chấp nhận credential đó**. Nhưng bảo vệ tài khoản chưa kết thúc ở đây: cookie phiên, refresh token, access token, phiên SSO của ứng dụng liên kết và các dấu tin cậy thiết bị có thể vẫn mở đường truy cập.

Một thiết kế an toàn phải quản lý **trạng thái credential – challenge – session – token – recovery** như những vòng đời liên quan nhưng khác nhau, có chính sách rủi ro rõ, cơ chế đồng bộ nhất quán và phép thử chứng minh việc thu hồi thực sự có hiệu lực. **Câu hỏi cuối cùng không phải “đã xóa khóa chưa?”, mà là “còn đường nào cho phép credential hoặc phiên mất tin cậy tiếp tục cấp quyền không?”**
