# TOTP, HOTP và chính sách OTP

Một mã gồm sáu chữ số có thể thay đổi sau mỗi khoảng thời gian hoặc sau mỗi lần thiết bị sinh mã. Hai cách đó tương ứng với TOTP và HOTP. Chúng cùng dựa vào một secret dùng chung, nhưng khác ở dữ liệu làm mã thay đổi và cách máy chủ giữ đồng bộ với thiết bị.

Trong Keycloak, chọn loại OTP mới chỉ là một phần của thiết kế. Cần thống nhất thuật toán, số chữ số, cửa sổ chấp nhận, chống dùng lại, giới hạn thử sai, cách đăng ký credential và vị trí yêu cầu OTP trong authentication flow.

Bài học giải thích cơ chế và các quyết định vận hành này trong bối cảnh nền tảng quản lý danh tính tập trung, áp dụng cho nhiều loại ứng dụng và ngôn ngữ tích hợp.

## 1. OTP là kết quả ngắn từ một secret dài

OTP là viết tắt của one-time password. Với HOTP và TOTP, thiết bị và bên xác minh có thông tin cần thiết để tính ra cùng một mã mà không phải gửi secret ở mỗi lần đăng nhập.

Các thành phần chính:

| Thành phần | Vai trò |
|---|---|
| Secret `K` | Khóa bí mật dùng chung của credential |
| Moving factor | Giá trị làm mã thay đổi: bộ đếm hoặc bước thời gian |
| HMAC | Tính giá trị xác thực từ secret và moving factor |
| Truncation | Rút kết quả thành một giá trị số |
| Số chữ số `d` | Quyết định độ dài mã hiển thị |

Mã người dùng gõ là đầu ra ngắn, không phải secret. Biết một mã không có nghĩa đã biết toàn bộ secret; ngược lại, có secret thì có thể tạo các mã tương ứng cho nhiều lần xác thực cho đến khi credential bị thay đổi hoặc thu hồi.

Đó là lý do QR đăng ký OTP và chuỗi secret cần được bảo vệ như thông tin xác thực dài hạn. Một ảnh chụp QR có thể cho phép người khác tạo bản sao của phương thức OTP.

### OTP không đồng nghĩa mọi loại mã gửi một lần

TOTP/HOTP là mã do một bộ sinh và bên xác minh tính từ secret. Mã được gửi qua email hoặc SMS có thể dùng một cơ chế cấp, lưu và kiểm tra khác. Không áp dụng công thức đồng bộ counter hoặc thời gian của TOTP/HOTP cho mọi loại mã chỉ vì chúng cùng được gọi là OTP.

## 2. HOTP: mã thay đổi theo bộ đếm

HOTP dùng một bộ đếm `C` làm moving factor. Ở mức khái niệm:

```text
HOTP(K, C, d) = lấy d chữ số từ kết quả HMAC và dynamic truncation
```

Trong HOTP gốc của RFC 4226, thuật toán dùng HMAC-SHA-1; counter được biểu diễn theo quy tắc của chuẩn. Không dùng cách nối chuỗi tùy ý như `SHA1(secret + counter)` để thay thế. [RFC 4226 về HOTP](https://www.rfc-editor.org/rfc/rfc4226.html).

Thiết bị sinh mã và máy chủ cần biết mốc counter tương ứng. Nếu thiết bị đã sinh thêm mã nhưng người dùng chưa đăng nhập, counter phía thiết bị có thể đi trước máy chủ.

```text
Thiết bị: C = 41 → sinh mã
          C = 42 → sinh mã nhưng không sử dụng
          C = 43 → người dùng gửi mã

Máy chủ: đang kỳ vọng mốc kế tiếp từ vùng counter đã lưu
         cần tìm trong cửa sổ cho phép và đồng bộ sau khi khớp
```

Một triển khai HOTP cần:

1. Một phạm vi tìm hữu hạn để xử lý thiết bị đi trước.
2. Cập nhật trạng thái counter sau khi xác minh thành công.
3. Ngăn việc quay lại chấp nhận mã đã tiêu thụ ngoài chính sách.
4. Xử lý đồng thời sao cho hai request không cùng dùng một trạng thái cũ để tạo hai kết quả không mong muốn.

HOTP không phụ thuộc đồng hồ để tạo moving factor. Tuy nhiên, mã chưa được tiêu thụ không tự hết hạn chỉ vì đã qua 30 giây như TOTP. Các giới hạn của phiên login hoặc chính sách khác vẫn có thể làm yêu cầu cụ thể hết hiệu lực.

### Ví dụ kiểm tra theo chuẩn

Với secret thử nghiệm là các byte ASCII của chuỗi `12345678901234567890`, HMAC-SHA-1 và sáu chữ số:

| Counter | HOTP |
|---:|---|
| 0 | `755224` |
| 1 | `287082` |
| 2 | `359152` |

Đây là dữ liệu công khai trong bộ test của RFC, chỉ dùng để kiểm tra triển khai. Không dùng secret này cho tài khoản thật. [Test vectors của RFC 4226](https://www.rfc-editor.org/rfc/rfc4226.html).

## 3. TOTP: dùng bước thời gian làm bộ đếm

TOTP xây trên cơ chế HOTP nhưng lấy moving factor từ thời gian:

```text
T = floor((UnixTime - T0) / X)
TOTP = HOTP(K, T)
```

Trong đó:

- `UnixTime` là thời gian hiện tại theo số giây từ Unix epoch.
- `T0` là mốc bắt đầu tính.
- `X` là độ dài một time step, tính bằng giây.
- `floor` là lấy phần nguyên xuống.

RFC 6238 mô tả bước mặc định 30 giây và cho phép dùng họ HMAC phù hợp với profile đã thống nhất. Thiết bị và bên xác minh phải dùng cùng các tham số. [RFC 6238 về TOTP](https://www.rfc-editor.org/rfc/rfc6238.html).

Ví dụ với `T0 = 0`, `X = 30`:

```text
UnixTime = 59  → T = 1
UnixTime = 60  → T = 2
UnixTime = 89  → T = 2
UnixTime = 90  → T = 3
```

Trong cùng một time step, đầu ra của cùng credential là như nhau. Điều đó là đặc tính của cách sinh mã; nó không đồng nghĩa máy chủ phải chấp nhận cùng mã nhiều lần.

```mermaid
flowchart LR
    Time[Thời gian Unix] --> Step[Tính time step T]
    Secret[Secret credential K] --> HMAC[HMAC và truncation]
    Step --> HMAC
    HMAC --> OTP[Mã d chữ số]
```

TOTP dùng thời gian tuyệt đối, không dùng chuỗi giờ theo múi giờ hiển thị. Việc đổi định dạng đồng hồ trên giao diện không sửa được một thiết bị có thời gian hệ thống bị lệch.

## 4. So sánh TOTP và HOTP theo vấn đề cần quản lý

| Tiêu chí | TOTP | HOTP |
|---|---|---|
| Moving factor | Bước thời gian | Bộ đếm |
| Nguyên nhân lệch thường gặp | Đồng hồ hoặc độ trễ nhập/truyền | Thiết bị sinh thêm mã chưa dùng |
| Trạng thái đồng bộ chính | Thời gian và chính sách cửa sổ | Counter được lưu và cập nhật |
| Khi nào mã đổi? | Khi sang bước thời gian mới | Theo tiến trình counter của bộ sinh |
| Vòng đời mã | Bị giới hạn bởi thời gian và chính sách | Phụ thuộc counter, tiêu thụ và chính sách liên quan |
| Điều cần thử ở cụm máy chủ | Đồng hồ, cửa sổ, chống dùng lại | Cập nhật counter nguyên tử và đồng bộ |
| Trải nghiệm | Phải nhập trong khoảng thời gian chấp nhận | Không cần chạy theo một time step ngắn |

Không đánh giá an toàn chỉ bằng nhãn TOTP hay HOTP. Cửa sổ quá rộng, thử sai không giới hạn, secret bị lộ hoặc quy trình khôi phục yếu đều có thể làm suy giảm cả hai.

TOTP thường thuận tiện với ứng dụng xác thực phổ biến vì không cần người dùng tự đồng bộ counter. HOTP có thể phù hợp với loại thiết bị và quy trình dùng counter cụ thể, nhưng cần quản lý trạng thái đó có chủ đích.

## 5. Chính sách OTP ở Keycloak

Chính sách OTP trong realm điều khiển các tham số được dùng cho việc cấu hình và xác minh OTP theo tính năng được hỗ trợ. Tài liệu Keycloak mô tả các trường như loại OTP, hash algorithm, số chữ số, cửa sổ chấp nhận, period cho TOTP và initial counter cho HOTP. [OTP Policy trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

| Trường hoặc nhóm cấu hình | Quyết định cần hiểu |
|---|---|
| Loại OTP | Dùng TOTP hay HOTP |
| OTP hash algorithm | Thuật toán HMAC tương thích giữa bên sinh và bên xác minh |
| Number of digits | Độ dài mã người dùng nhập |
| Look around window | Phạm vi moving factor được thử khi xác minh |
| OTP token period | Độ dài time step của TOTP |
| Initial counter | Counter ban đầu cho HOTP |
| Reusable code, khi phiên bản hỗ trợ | Có cho chấp nhận lại mã TOTP còn trong cửa sổ hay không |

Giao diện và giá trị được hỗ trợ có thể khác theo phiên bản. Cần đối chiếu với phiên bản Keycloak đang triển khai, ứng dụng tạo mã và credential thực tế của người dùng.

### Thuật toán phải tương thích

Các lựa chọn SHA1, SHA256 hoặc SHA512 trong ngữ cảnh này chỉ họ hàm dùng với HMAC của OTP. Chúng không có nghĩa đem secret đi băm như một mật khẩu rồi cắt lấy chữ số.

Không mặc định mọi bộ sinh OTP hoặc thiết bị đều thực hiện đúng mọi lựa chọn có trên giao diện máy chủ. Khi thay thuật toán, kiểm tra việc đăng ký, sinh mã, xác minh và khôi phục trên những bộ sinh thực sự được tổ chức hỗ trợ.

Độ dài đầu ra ngắn và số lượt thử vẫn là các yếu tố trực tiếp của tấn công đoán mã online. Đổi thuật toán mà không quản lý các yếu tố ấy không tự giải quyết rủi ro đoán mã.

### Chính sách không phải bản cập nhật từ xa cho bộ sinh

Thay period hoặc số chữ số ở realm không tự sửa cấu hình đã nằm trong thiết bị người dùng. Cần biết credential đang giữ tham số nào, thay đổi phía server áp dụng ra sao và có cần đăng ký lại không.

Vì vậy, mọi thay đổi chính sách ảnh hưởng khả năng tương tác cần có thử nghiệm cho credential cũ và credential mới, kế hoạch chuyển đổi và đường khôi phục. Không chỉ kiểm tra một tài khoản vừa đăng ký sau thay đổi.

## 6. Cửa sổ TOTP: độ dễ dùng và số mã được chấp nhận

Nếu thiết bị và máy chủ đều hoàn toàn đồng bộ, có thể so mã với time step hiện tại. Trong thực tế, người dùng có thể bắt đầu gõ sát thời điểm đổi mã hoặc đồng hồ thiết bị lệch một khoảng nhỏ.

Một cửa sổ cho phép xét các bước lân cận giúp giảm từ chối nhầm. Ví dụ minh họa với cửa sổ đối xứng `w = 1`:

```text
Máy chủ đang ở bước T = 100
Các bước được xét: 99, 100, 101
```

Với period 30 giây, đó là ba time step ứng viên. Tài liệu Keycloak dùng ví dụ cửa sổ 1 cho tổng vùng ba bước thời gian. Tuy nhiên, không diễn giải thành “mỗi mã luôn còn đúng 90 giây kể từ lúc người dùng nhìn thấy nó”. Thời gian còn được chấp nhận còn tùy vị trí trong time step, độ lệch và trạng thái đã sử dụng.

### Tác động đến đoán mã

Một mã sáu chữ số có khoảng một triệu giá trị có thể biểu diễn; tám chữ số có khoảng một trăm triệu. Nếu máy chủ đồng thời xét nhiều moving factor, có thể tồn tại nhiều đầu ra được chấp nhận ở một lần thử.

Một ước lượng đơn giản cho xác suất đoán trúng ở một lần là:

```text
số đầu ra ứng viên khác nhau / 10^d
```

Nếu xét ba đầu ra sáu chữ số khác nhau, xấp xỉ là `3 / 1.000.000` cho một lần đoán ngẫu nhiên. Đây chỉ là mô hình minh họa; việc dùng lại, xung đột đầu ra, số lượt thử và các kiểm soát khác làm thay đổi tình huống thực tế.

Cửa sổ rộng hơn làm tăng khả năng chấp nhận sai lệch nhưng cũng tăng phạm vi mã có thể được thử khớp. Khi nhiều người dùng báo OTP sai, ưu tiên kiểm tra đồng hồ, tham số và độ trễ trước khi tăng cửa sổ trên toàn realm.

## 7. Cửa sổ HOTP và đồng bộ counter

Với HOTP, vấn đề thường là bộ sinh đi trước máy chủ. Ví dụ, người dùng bấm nút sinh mã nhiều lần nhưng chỉ gửi mã cuối.

Máy chủ có thể tìm trong một phạm vi counter cho phép. Nếu tìm được mã ở counter phù hợp, trạng thái cần tiến đến mốc sau mã đã được chấp nhận theo cơ chế triển khai.

```text
Server kỳ vọng: counter 20
Thiết bị đang gửi mã ở counter 23
Cửa sổ có bao phủ 23 không?
  Có    → có thể xác minh và đồng bộ theo chính sách
  Không → cần quy trình đồng bộ hoặc khôi phục phù hợp
```

Không tăng cửa sổ lên rất lớn như một cách thay thế quản lý counter. Nó làm tăng số mã được thử và chi phí xác minh, đồng thời có thể che một vấn đề cấp phát hoặc sử dụng thiết bị.

Trong môi trường nhiều node, cần thử hai yêu cầu cùng dùng một mã HOTP. Việc cập nhật counter phải có hiệu lực nhất quán. Nếu hai node cùng đọc counter cũ rồi cùng cho phép một mã, tính dùng một lần có thể không đạt kỳ vọng.

Không tự đặt counter lùi về một giá trị bất kỳ để làm một mã cũ hoạt động. Thao tác đồng bộ và thu hồi credential cần theo đúng quy trình được hỗ trợ và có bằng chứng về chủ thể yêu cầu.

## 8. Mã sinh giống nhau không đồng nghĩa được phép dùng lại

Với TOTP, hai lần mở ứng dụng trong cùng time step có thể hiển thị cùng mã. Máy chủ có thể vẫn từ chối lượt nhập thứ hai sau khi mã đã được dùng thành công.

Tài liệu Keycloak hiện có lựa chọn Reusable code và mô tả mặc định không cho tái sử dụng, trừ khi quản trị viên cho phép. Do đó, không dùng nhận định cũ “TOTP luôn không giữ trạng thái và luôn được dùng lại trong một period” như một quy tắc cho mọi triển khai. [Cấu hình TOTP của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html).

Cần phân biệt:

```text
Sinh mã:
  K và T không đổi → đầu ra có thể giống nhau

Chấp nhận mã:
  còn phụ thuộc cửa sổ, trạng thái đã dùng,
  tài khoản, phiên và chính sách của bên xác minh
```

Nếu người dùng đăng nhập liên tiếp ở hai nơi và mã còn trên màn hình đã bị tiêu thụ, trải nghiệm có thể cần chờ mã tiếp theo. Không bật tái sử dụng chỉ để xử lý triệu chứng mà chưa đánh giá chính sách chống phát lại.

NIST SP 800-63B-4 yêu cầu bên xác minh chỉ chấp nhận một OTP một lần trong thời hạn hiệu lực để chống replay, đồng thời kiểm soát số lần thử sai. Nếu triển khai có yêu cầu tuân theo tiêu chí này, cấu hình và hành vi thực tế phải được kiểm tra tương ứng. [Hướng dẫn OTP của NIST](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 9. Đăng ký credential và yêu cầu OTP khi đăng nhập

Chính sách OTP mô tả cách OTP hoạt động. Nó không tự chứng minh mọi người dùng đều được yêu cầu OTP ở mọi đường đăng nhập.

Có hai nhiệm vụ riêng:

1. **Đăng ký**: tạo secret, đưa cấu hình cho bộ sinh, kiểm tra thiết lập và lưu credential theo cơ chế Keycloak.
2. **Xác thực**: flow yêu cầu người dùng chứng minh bằng credential OTP theo chính sách.

```mermaid
flowchart TB
    Policy[OTP Policy] --> Enroll[Quy trình Configure OTP]
    Enroll --> Credential[Credential gắn với tài khoản]
    Credential --> Verify[OTP Form trong flow phù hợp]
    Flow[Requirement và nhánh flow] --> Verify
    Verify --> Result[Kết quả xác thực]
```

Một người chưa có OTP có thể bị đưa sang đăng ký, được bỏ qua một nhóm Conditional hoặc bị từ chối tùy thiết kế. Cần lựa chọn và kiểm thử rõ; không suy hành vi chỉ từ việc realm có OTP Policy.

Việc tự đăng ký một OTP mới sau khi nhập mật khẩu không chứng minh người dùng đã sở hữu yếu tố đó từ trước. Nếu client nhạy cảm yêu cầu yếu tố đã được cấp trước, cần chính sách onboarding và xác thực phù hợp.

SSO cũng cần được xét riêng. Một nhánh Cookie có thể tái sử dụng phiên mà không hiển thị OTP Form trong lượt mới. Yêu cầu MFA, độ mới xác thực hoặc step-up phải được biểu diễn theo cơ chế tương ứng, không chỉ bằng sự hiện diện của OTP trong một nhánh.

## 10. Bảo vệ secret và quy trình thay thiết bị

Bên xác minh cần secret hoặc khả năng sử dụng secret để tính đầu ra OTP. Không thể coi nó giống một mật khẩu chỉ cần lưu hash một chiều rồi vẫn tính TOTP/HOTP theo cùng cơ chế.

Các lớp cần xem xét gồm:

- Quyền truy cập kho credential và cơ sở dữ liệu.
- Bảo vệ bản sao lưu, bản export, công cụ hỗ trợ và môi trường thử nghiệm.
- Kênh TLS khi đăng ký và gửi mã.
- Tránh log secret, QR, mã OTP và dữ liệu nhạy cảm trong URL hoặc telemetry.
- Chính sách đồng bộ hoặc sao lưu của ứng dụng tạo mã.
- Quy trình thu hồi khi mất thiết bị hoặc nghi secret đã bị sao chép.

Không giả định một lớp mã hóa cụ thể đã tồn tại chỉ vì credential được quản lý bởi Keycloak. Cần kiểm tra các cơ chế bảo vệ trong triển khai và giới hạn quyền truy cập thực tế.

### Một secret trên hai thiết bị vẫn là một credential bị sao chép

Nếu cùng một secret được nhập vào hai bộ sinh, chúng có thể tạo cùng chuỗi mã theo cùng tham số. Đó không mặc nhiên là hai credential có thể thu hồi độc lập.

Khi cần quản lý từng thiết bị riêng, xem khả năng đăng ký nhiều credential và định danh của chúng theo tính năng được hỗ trợ. Nếu secret chung đã lộ, xóa ứng dụng trên một thiết bị không làm các bản sao khác mất khả năng sinh mã.

### Khôi phục không được biến thành bỏ MFA

Mất OTP cần một đường khôi phục đã được thiết kế: phương thức dự phòng đã cấp, quy trình xác minh phù hợp hoặc quản trị credential theo chính sách tổ chức.

Không chỉ xóa OTP rồi cho nhập mật khẩu để tự cấp yếu tố mới đối với mọi trường hợp mà không đánh giá bằng chứng. Quy trình thay yếu tố cần bảo vệ đúng mức vì nó quyết định ai được gắn một secret mới vào tài khoản.

## 11. Giới hạn thử sai và giới hạn chống phishing

OTP có đầu ra ngắn nên cần kiểm soát việc đoán mã online. Một chính sách vận hành phải bao gồm số lần thử, khoảng chờ, cơ chế khóa phù hợp và quan sát được lỗi. Không chỉ giới hạn theo IP vì nhiều nguồn có thể cùng thử một tài khoản, còn nhiều người dùng hợp lệ có thể chia sẻ một địa chỉ mạng.

Nếu dùng cơ chế brute-force detection của Keycloak, kiểm tra nó được bật và áp dụng đúng các đường xác thực liên quan. Thử nghiệm bằng tài khoản lab có ngưỡng được biết trước để phân biệt mã sai, khóa tạm thời và sự cố đồng bộ.

OTP nhập thủ công cũng không tự chống được phishing. Một trang giả có thể lấy mã và chuyển tiếp kịp thời đến dịch vụ thật. Cửa sổ ngắn và chống dùng lại làm giảm một số cơ hội nhưng không gắn mã với origin hoặc hành động cụ thể mà người dùng tưởng đang xác thực.

NIST phân loại OTP là phương thức không có tính chống phishing. Khi yêu cầu bảo vệ cần ràng buộc với nhà cung cấp xác thực, phải xem phương thức phù hợp như WebAuthn cùng chính sách sử dụng của hệ thống. [OTP và phishing resistance theo NIST](https://pages.nist.gov/800-63-4/sp800-63b.html).

Đừng nhầm khả năng sinh mã khi điện thoại offline với quyền truy cập offline của OAuth. Bộ sinh TOTP/HOTP có thể hoạt động không mạng, nhưng người dùng vẫn cần gửi bằng chứng đến Keycloak để hệ thống xác minh lượt đăng nhập.

## 12. Kiểm thử chính sách OTP có thể tái lập

| Ca thử | Kết quả cần xác minh |
|---|---|
| TOTP đúng ở giữa time step | Được chấp nhận khi các điều kiện khác hợp lệ |
| Gửi sát ranh giới đổi mã | Xử lý theo cửa sổ đã cấu hình |
| Đồng hồ lệch trong và ngoài cửa sổ | Chấp nhận hoặc từ chối đúng phạm vi |
| Cùng mã TOTP sau một lần thành công | Hành vi đúng chính sách chống dùng lại |
| HOTP đi trước vài counter | Đồng bộ đúng trong phạm vi cho phép |
| HOTP vượt cửa sổ | Không mở rộng tìm kiếm vô hạn |
| Hai request đồng thời dùng một mã | Không tạo kết quả trái chính sách một lần |
| Mã có chữ số 0 đầu | Không làm mất chữ số do xử lý như số nguyên trên giao diện |
| Sai thuật toán, số chữ số hoặc period | Từ chối và có thể chẩn đoán cấu hình |
| Credential cũ sau đổi chính sách | Có kết quả tương thích hoặc đường chuyển đổi đã định |
| Người chưa có OTP | Đăng ký, bỏ qua hay từ chối đúng chính sách flow |
| Nhiều lần sai | Giới hạn thử và trạng thái khóa hoạt động như thiết kế |
| Mất thiết bị hoặc thu hồi credential | Mã từ secret cũ không tiếp tục được chấp nhận ngoài ý định |
| SSO còn hiệu lực | Yêu cầu MFA/step-up không bị suy sai từ việc không thấy form |

Với TOTP, bài kiểm thử cần kiểm soát thời gian hoặc ghi nhận chính xác time step. Một test gõ mã ở cuối chu kỳ có thể không ổn định nếu không tính thời gian truyền và cửa sổ chấp nhận.

Với HOTP, cần khôi phục fixture counter đúng cách sau từng ca. Không tái sử dụng một bản dữ liệu thử đã bị tiến counter rồi so với kỳ vọng ban đầu.

Khi có nhiều node, chạy các ca chống dùng lại và đồng bộ qua những node khác nhau. Đồng thời kiểm tra đồng hồ và khả năng cập nhật trạng thái, thay vì chỉ thử liên tiếp trên một kết nối cố định.

## 13. Chẩn đoán khi người dùng báo mã luôn sai

Có thể kiểm tra theo thứ tự:

1. Xác nhận đúng tài khoản và đúng credential trên bộ sinh.
2. Xác nhận TOTP hay HOTP, tránh dùng nhầm loại.
3. Kiểm tra thời gian hệ thống với TOTP hoặc counter với HOTP.
4. Đối chiếu thuật toán, số chữ số và period của credential thực tế.
5. Kiểm tra mã đã được dùng, cửa sổ và trạng thái giới hạn thử sai.
6. Kiểm tra credential có bị thu hồi, thay thế hoặc thay chính sách không.
7. Kiểm tra lỗi authentication session hoặc flow trước khi quy toàn bộ cho phép tính OTP.

Không yêu cầu người dùng gửi ảnh QR hoặc secret để tiện hỗ trợ. Bằng chứng chẩn đoán nên là loại credential, cấu hình không bí mật, mốc thời gian, mã lỗi đã làm sạch và thông tin về đường xác thực.

Một chính sách OTP tốt phối hợp đúng ba phần: bộ sinh và Keycloak thống nhất tham số, flow yêu cầu bằng chứng đúng đối tượng, và vận hành kiểm soát secret, replay, thử sai cùng khôi phục. TOTP và HOTP là cơ chế tạo mã; hiệu quả MFA còn phụ thuộc cách các phần ấy được ghép thành một vòng đời xác thực hoàn chỉnh.