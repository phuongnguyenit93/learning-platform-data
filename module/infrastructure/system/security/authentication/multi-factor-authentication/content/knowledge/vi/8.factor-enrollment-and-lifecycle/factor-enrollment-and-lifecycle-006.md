# Quản lý thiết bị, thu hồi yếu tố và xử lý đăng ký không còn sử dụng

Một nhân viên đổi điện thoại, đăng ký MFA trên máy mới rồi quên xóa điện thoại cũ. Một người khác có hai khóa bảo mật, trong đó khóa dự phòng không được sử dụng suốt một năm. Khi nhân viên nghỉ việc, quản trị viên xóa tên điện thoại khỏi bảng quản lý thiết bị nhưng phiên đăng nhập và token API vẫn còn hoạt động. **Cả ba tình huống đều liên quan vòng đời xác thực, nhưng không thể xử lý chỉ bằng một nút “Xóa thiết bị”.**

Quản lý MFA hiệu quả phải biết **bằng chứng xác thực nào đang được chấp nhận, nó gắn với tài khoản nào, có còn được kiểm soát bởi người hợp lệ không, và thao tác thu hồi có thực sự ngăn quyền truy cập hay chưa**. Đồng thời, việc dọn dẹp các đăng ký cũ phải tránh khiến người dùng mất phương thức dự phòng cuối cùng.

Bài thuộc chương **Đăng ký và vòng đời yếu tố** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Đây là kiến thức **bảo mật tổng quát, không gắn với ngôn ngữ lập trình hay sản phẩm cụ thể**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thiết bị**, **trình xác thực**, **credential/đăng ký yếu tố** và **phiên đăng nhập**.
2. Thiết kế vòng đời từ đăng ký, kích hoạt, sử dụng, thay thế đến thu hồi và lưu dấu kiểm toán.
3. Đánh giá việc xóa một credential FIDO2, hủy seed TOTP, bỏ liên kết ứng dụng push, thay số điện thoại hoặc vô hiệu mã khôi phục.
4. Phân loại đăng ký **ít sử dụng**, **không còn sử dụng**, **mất kiểm soát** và **bị xâm phạm** thay vì xử lý tất cả như nhau.
5. Lập quy trình chuyển thiết bị, mất thiết bị, nghỉ việc và rà soát định kỳ mà không gây khóa nhầm tài khoản.
6. Kiểm tra hiệu lực thu hồi đối với cả **yếu tố xác thực** lẫn những phiên/token đã cấp trước đó.

## 1. Định nghĩa đúng đối tượng đang quản lý

Trong giao diện sản phẩm, một mục có thể được gọi chung là “Thiết bị của tôi”. Tuy nhiên, nó có thể đại diện cho nhiều đối tượng khác nhau.

| Đối tượng | Bản chất | Ví dụ | Thu hồi đối tượng đó có ý nghĩa gì? |
| --- | --- | --- | --- |
| **Thiết bị vật lý** | Máy hoặc vật mà người dùng có quyền kiểm soát | Điện thoại, laptop, khóa bảo mật USB | Có thể chặn quyền tin cậy của thiết bị; chưa chắc hủy từng credential |
| **Trình xác thực (authenticator)** | Thành phần tạo hoặc giữ bằng chứng xác thực | Ứng dụng TOTP, khóa FIDO2, phần tử bảo mật trên điện thoại | Vô hiệu phương thức/trình xác thực đã đăng ký tại dịch vụ |
| **Credential/bản ghi đăng ký** | Liên kết giữa tài khoản, dịch vụ và dữ liệu xác minh | Credential ID + public key WebAuthn; bản ghi seed TOTP | Dịch vụ ngừng chấp nhận bằng chứng tương ứng |
| **Yếu tố xác thực** | Loại bằng chứng được xác minh | Sở hữu khóa, kiến thức PIN, sinh trắc học | Thu hồi một đăng ký không có nghĩa người dùng mất hẳn loại yếu tố này |
| **Phiên/token** | Bằng chứng được cấp sau xác thực để duy trì quyền truy cập | Cookie phiên, access token, refresh token | Cần cơ chế hết hạn/thu hồi riêng |
| **Đăng ký quản trị thiết bị** | Bản ghi MDM/EMM hoặc thiết bị được tổ chức quản lý | Laptop công ty, điện thoại BYOD đã enroll | Có thể ảnh hưởng posture/tuân thủ, khác với credential MFA tại từng dịch vụ |

Ví dụ một điện thoại có thể giữ passkey, ứng dụng TOTP và ứng dụng push, đồng thời có phiên đăng nhập ở ba dịch vụ. Xóa một bản ghi “thiết bị tin cậy” không tự hủy toàn bộ bí mật, khóa và phiên ấy.

Ngược lại, **một khóa FIDO2 vật lý có thể giữ nhiều credential cho các relying party (RP) khác nhau**. Thu hồi credential tại dịch vụ A không tự xóa quyền sử dụng cùng khóa đó tại dịch vụ B; từng RP cần quản lý credential đã đăng ký với mình.

```mermaid
flowchart TD
    U["Một tài khoản người dùng"] --> R1["Credential WebAuthn tại dịch vụ A"]
    U --> R2["Bản ghi TOTP tại dịch vụ A"]
    U --> R3["Phương thức khôi phục"]
    R1 --> K["Khóa bảo mật hoặc passkey"]
    R2 --> P["Ứng dụng trên điện thoại"]
    U --> S["Phiên đăng nhập đã cấp"]
    K -. "Có thể còn credential của dịch vụ khác" .-> O["Dịch vụ B"]
    P -. "Điện thoại có thể đã mất" .-> D["Trạng thái thiết bị"]
    S -. "Cần kiểm tra riêng" .-> T["Thu hồi phiên/token"]
```

**Quy tắc căn bản:** trước khi xóa, phải trả lời “định danh nào bị thu hồi, tại bên xác minh nào, và những quyền đã cấp trước đó có còn hiệu lực không?”.

## 2. Vòng đời của một đăng ký MFA

Một mô hình quản trị nên có trạng thái rõ, nhưng tên và cách thể hiện có thể khác theo hệ thống.

```mermaid
stateDiagram-v2
    [*] --> Pending: Yêu cầu đăng ký
    Pending --> Active: Xác minh và kích hoạt
    Pending --> Cancelled: Hết hạn/hủy yêu cầu
    Active --> Active: Sử dụng bình thường
    Active --> Suspended: Tạm chặn theo chính sách
    Suspended --> Active: Kiểm tra và mở lại hợp lệ
    Active --> Revoked: Thu hồi/thay thế
    Suspended --> Revoked: Không còn đáng tin
    Active --> Revoked: Phát hiện bị xâm phạm
    Revoked --> Archived: Giữ metadata kiểm toán theo thời hạn
    Cancelled --> Archived
    Archived --> [*]
```

| Trạng thái | Ý nghĩa | Được xác thực bằng credential này? |
| --- | --- | --- |
| **Pending** | Đang chờ chứng minh người đăng ký kiểm soát trình xác thực | **Không** |
| **Active** | Đã ràng buộc với tài khoản và còn được phép dùng | Có, khi đáp ứng đủ chính sách |
| **Suspended** | Tạm ngừng vì rủi ro hoặc kiểm tra định kỳ | Không trong thời gian bị chặn |
| **Revoked** | Bên xác minh đã vô hiệu đăng ký | **Không**; không “khôi phục” seed đã nghi lộ |
| **Archived** | Chỉ còn dữ liệu kiểm toán tối thiểu | Không |

Đây là mô hình **khái niệm**, không phải cấu trúc bắt buộc của NIST hay schema tích hợp sẵn của một nhà cung cấp. Đăng ký bị thu hồi nên được coi là không còn được phép dùng; muốn tiếp tục sử dụng, hãy thực hiện **đăng ký mới và xác minh lại** theo chính sách. Tránh vô tình phục hồi một credential đã bị đánh dấu xâm phạm chỉ bằng đổi nhãn trạng thái.

### Ba nguyên tắc xuyên suốt

1. **Chỉ kích hoạt sau khi kiểm chứng:** một yêu cầu đăng ký chưa hoàn tất không được tính là trình xác thực đang hoạt động.
2. **Quyết định thu hồi phải được thực thi ở điểm xác minh:** ẩn hàng trong giao diện không đủ.
3. **Giữ dấu vết không đồng nghĩa giữ bí mật:** có thể lưu ai/bao giờ/loại yếu tố/trạng thái, nhưng không lưu lại OTP seed, private key hoặc recovery code để “phòng khi cần”.

## 3. Danh mục đăng ký: cần ghi gì và tránh ghi gì?

Muốn quản lý vòng đời phải có **inventory của các trình xác thực đã đăng ký**, nhưng inventory đó cũng là dữ liệu nhạy cảm.

| Trường quản trị | Mục đích | Lưu ý |
| --- | --- | --- |
| Account ID và tenant/realm | Gắn đăng ký với đúng người và phạm vi tổ chức | Kiểm tra chống thao tác nhầm giữa tenant |
| ID bản ghi trình xác thực | Phân biệt từng lần đăng ký | ID nội bộ ổn định; không dùng OTP làm ID |
| Loại phương thức | FIDO2, TOTP, push, SMS, recovery code, v.v. | Không gọi mọi phương thức là “device” |
| Trạng thái | Pending/active/suspended/revoked | Trạng thái hiệu lực phải được kiểm tra khi xác thực |
| Thời điểm đăng ký, xác minh, sử dụng gần nhất | Phát hiện đăng ký cũ và hỗ trợ điều tra | `last_used` không đủ để suy ra thiết bị bị bỏ |
| Mô tả do người dùng đặt | Giúp nhận diện khóa chính/khóa dự phòng | Không xem tên do người dùng đặt là bằng chứng thiết bị |
| Thuộc tính bảo đảm | UV/phishing-resistant/nguồn đăng ký, theo khả năng có bằng chứng | Không tự suy từ tên thiết bị hoặc nhãn passkey |
| Thời điểm và lý do thu hồi | Audit và điều tra | Không ghi bí mật xác thực vào phần lý do |
| Sự kiện cảnh báo/owner xử lý | Theo dõi quản trị và xử lý sự cố | Giới hạn quyền truy cập thông tin |

Một số loại credential có metadata đặc thù: credential ID và public key của WebAuthn, bí mật dùng để xác minh TOTP/HOTP được bảo vệ theo thiết kế, token push hoặc số điện thoại đã kiểm chứng. **Không lưu raw seed OTP hay thông tin khôi phục ở cột thông tin mô tả/nhật ký**. Public key khác với private key; lưu public key tại RP là một phần bình thường của WebAuthn.

### “Lần sử dụng gần nhất” có đáng tin tuyệt đối không?

Không. Một **khóa dự phòng tốt** có thể không được dùng trong nhiều tháng vì người dùng luôn dùng khóa chính. Passkey đồng bộ có thể được sử dụng trên nhiều thiết bị nhưng RP không nhất thiết xác định được chính xác thiết bị vật lý nào đã tạo assertion. Một thiết bị bị mất cũng có thể **không có bản ghi sử dụng mới**.

Vì thế trường `last_used` là **tín hiệu rà soát**, không phải lý do duy nhất để khẳng định một credential vô chủ hoặc bị xâm phạm.

## 4. Đăng ký mới: ngăn kẻ đã chiếm phiên thêm yếu tố của họ

Đăng ký trình xác thực mới là thao tác **thay đổi quyền truy cập tương lai**. Nếu người có được cookie phiên cũ hoặc mật khẩu có thể thêm ngay một khóa mới, họ có thể duy trì quyền truy cập ngay cả sau khi chủ tài khoản phát hiện sự cố.

### Quy trình đăng ký an toàn

1. **Xác định tài khoản và yêu cầu:** người dùng tự đăng ký hay quản trị viên cấp phát? Đúng tenant và đúng tài khoản?
2. **Xác thực lại khi cần:** đòi mức và độ mới xác thực phù hợp, ưu tiên dùng trình xác thực hiện có đã đăng ký; không chỉ tin phiên cũ.
3. **Tạo yêu cầu đăng ký giới hạn thời gian:** challenge mới, gắn với tài khoản và giao dịch; không cho tái sử dụng.
4. **Cấp và chứng minh quyền kiểm soát trình xác thực mới:** kiểm tra phản hồi bằng cơ chế của phương thức (WebAuthn assertion/registration verification, mã OTP kiểm tra hoặc bằng chứng push hợp lệ).
5. **Lưu bản ghi với trạng thái đúng:** chỉ chuyển `Pending` sang `Active` sau khi xác minh đạt và không trùng/lỗi chính sách.
6. **Thông báo bảo mật:** báo thiết bị/yếu tố mới được thêm qua kênh thích hợp, cung cấp cách báo cáo nếu người dùng không thực hiện.
7. **Ghi audit và rà soát phương thức cũ:** giữ dự phòng khi cần, thu hồi phương thức cũ nếu đây là thay thế, hoặc phát hiện dấu hiệu đăng ký trái phép.

```mermaid
flowchart TD
    A["Yêu cầu thêm thiết bị/trình xác thực"] --> B["Kiểm tra phiên, quyền và mức xác thực"]
    B --> C{"Đáp ứng chính sách đăng ký?"}
    C -->|Không| X["Từ chối hoặc recovery được kiểm soát"]
    C -->|Có| D["Tạo challenge/yêu cầu Pending có hạn"]
    D --> E["Kiểm chứng quyền kiểm soát credential mới"]
    E --> F{"Thành công, đúng tài khoản và chưa bị thu hồi?"}
    F -->|Không| G["Hủy Pending, ghi nhận thất bại"]
    F -->|Có| H["Kích hoạt bản ghi, thông báo và audit"]
```

### Ví dụ theo phương thức

- **WebAuthn/FIDO2:** RP kiểm tra challenge, origin, RP ID, dữ liệu đăng ký, cờ UP/UV và điều kiện attestation nếu chính sách yêu cầu; lưu credential ID/public key cho đúng tài khoản.
- **TOTP/HOTP:** seed mới được cấp qua kênh được bảo vệ; bản ghi chưa hoạt động cho tới khi mã kiểm chứng đúng, có giới hạn thử và không để seed/QR lọt vào log.
- **Push:** ràng buộc đúng instance/trình xác thực đã đăng ký, kiểm tra thao tác xác nhận và không chỉ tin một tên máy do client tự gửi.
- **Số điện thoại:** xác minh quyền sử dụng kênh theo chính sách, hiểu rằng SMS chịu rủi ro chuyển số/SIM swap và không tương đương xác thực chống phishing.

**Không coi “điện thoại đã xuất hiện trong MDM” là bằng chứng tự động rằng người đang đăng ký MFA thực sự là chủ tài khoản.** Quản trị thiết bị và đăng ký yếu tố có thể hỗ trợ nhau, nhưng là hai quyết định khác nhau.

## 5. Phân biệt các thao tác thường được gọi chung là “xóa thiết bị”

| Thao tác | Điều gì thay đổi? | Điều gì có thể vẫn còn? |
| --- | --- | --- |
| Xóa tên thiết bị khỏi UI | Danh sách hiển thị hoặc metadata | Credential tại RP, phiên và seed trên thiết bị |
| Thu hồi credential WebAuthn tại RP | RP ngừng chấp nhận credential ID/public key tương ứng | Khóa/credential còn trên authenticator, credential ở RP khác |
| Thu hồi seed TOTP/HOTP | Server không còn dùng seed đó để xác minh mã | Bản sao seed trên các thiết bị; các phiên đã cấp |
| Bỏ liên kết push authenticator | Server không chấp nhận phê duyệt push từ đăng ký ấy | Ứng dụng và dữ liệu cục bộ, các phiên đã cấp |
| Xóa số điện thoại MFA | Ngừng chấp nhận số đó cho chức năng liên quan | SIM hoặc số vẫn tồn tại ngoài dịch vụ; số có thể tái cấp |
| Xóa thiết bị khỏi MDM hoặc remote wipe | Thay đổi quản trị/trạng thái thiết bị theo năng lực MDM | Credential đồng bộ ở nơi khác; phiên/credential tại RP nếu chưa thu hồi |
| Đăng xuất phiên | Hết hạn/thu hồi cookie hoặc token nhất định | Credential MFA vẫn có thể được dùng để đăng nhập mới |
| Khóa tài khoản/thu hồi quyền | Chặn quyền truy cập theo chính sách IAM | Credential vẫn được lưu để phục hồi/audit tùy quy trình |

Khi một thiết bị bị mất, **thu hồi credential ở bên xác minh thường cần thiết hơn việc chỉ gửi yêu cầu xóa dữ liệu từ xa**: thiết bị có thể đang ngoại tuyến và không nhận lệnh xóa. Nhưng thu hồi credential không giải quyết việc dữ liệu đã tải về thiết bị trước đó.

### Phạm vi thu hồi có thể rộng hoặc hẹp

- Thu hồi **một credential** khi chỉ một khóa mất.
- Thu hồi **mọi credential cùng loại** khi phát hiện seed/đăng ký hàng loạt bị xâm phạm.
- Thu hồi **mọi phương thức và phiên của tài khoản** khi có bằng chứng chiếm tài khoản toàn diện.
- Khóa **quyền truy cập tổ chức** ngay khi người dùng nghỉ việc, đồng thời xử lý credential/token/thiết bị theo runbook.

Chọn phạm vi dựa trên mối đe dọa và quyền liên quan; không mặc định xóa tất cả yếu tố trong một yêu cầu thay điện thoại thông thường, vì có thể khiến người dùng không còn đường phục hồi.

## 6. Các trường hợp thu hồi theo loại yếu tố

### 6.1. Khóa bảo mật FIDO2/WebAuthn

RP gắn credential ID với khóa công khai đã đăng ký. Khi thu hồi, RP phải **không chấp nhận assertion mới** từ credential ấy, kể cả khi thiết bị vẫn có thể ký.

Một khóa vật lý có thể chứa credential khác cho cùng hoặc các RP khác. Gỡ một credential khỏi RP không có nghĩa xóa mọi nội dung khỏi khóa. Nếu mất khóa dùng ở nhiều dịch vụ, người dùng cần **thu hồi ở từng RP có liên quan** theo khả năng quản trị của họ.

### 6.2. Passkey đồng bộ và passkey gắn thiết bị

**Passkey đồng bộ** có thể hiện diện trên nhiều thiết bị của hệ sinh thái đồng bộ. RP có thể thấy **một credential** được sử dụng từ các môi trường khác nhau; không nên suy rằng mỗi lần sử dụng tương ứng một thiết bị vật lý riêng.

Khi nghi ngờ credential đồng bộ bị xâm phạm, RP cần thu hồi credential tương ứng; người dùng cũng có thể cần kiểm tra **tài khoản đồng bộ, thiết bị tin cậy và quy trình khôi phục**. Xóa passkey trên một điện thoại **không bảo đảm** tất cả bản sao hoặc phiên tại RP đã bị vô hiệu.

Với **passkey gắn thiết bị**, mất thiết bị có thể là lý do thu hồi credential gắn với thiết bị đó, nhưng mức độ nghiêm trọng phụ thuộc khả năng bảo vệ khóa riêng và user verification.

### 6.3. Ứng dụng TOTP/HOTP

Seed OTP có thể đã được sao chép sang thiết bị khác hoặc bản sao lưu. Nếu thiết bị mất, chỉ xóa ứng dụng trên máy mới **không làm seed cũ mất hiệu lực**.

Nếu có dấu hiệu seed bị lộ hoặc không thể xác nhận quyền kiểm soát, cần:

1. Vô hiệu hóa bản ghi seed cũ tại bên xác minh.
2. Xác minh người có quyền thay đổi yếu tố qua kênh phù hợp.
3. Đăng ký trình xác thực mới với **seed mới**.
4. Kiểm tra mã từ seed cũ không được chấp nhận; xử lý phiên đã cấp nếu rủi ro đòi hỏi.

Với **HOTP**, đẩy bộ đếm lên hoặc đồng bộ lại không phải biện pháp giải quyết việc **lộ seed**. Với **TOTP**, chỉnh đồng hồ cũng không làm seed đã lộ trở nên an toàn.

### 6.4. Push và số điện thoại

Đối với push, gỡ ràng buộc của **instance/trình xác thực đã đăng ký**, không chỉ xóa tên hiển thị “iPhone của tôi”. Kiểm tra phương thức thay thế, phê duyệt trước đó và những thiết bị push khác còn hợp lệ.

Với SMS, một số điện thoại có thể **đổi chủ sở hữu hoặc bị chuyển SIM**. Khi người dùng đổi số hoặc nghỉ việc, phải cập nhật bản ghi và cơ chế recovery liên quan; không coi quyền nhận SMS ở số cũ là bằng chứng sở hữu tài khoản vĩnh viễn.

### 6.5. Recovery codes

Mã khôi phục cũng có vòng đời: tạo, phát hành, sử dụng một lần theo thiết kế, thay thế/thu hồi và giám sát. Khi người dùng báo mất bộ mã hoặc mã đã được chia sẻ, cần **vô hiệu bộ bị nghi lộ và phát hành bộ mới** theo xác minh phù hợp.

Không lưu mã gốc trong nhật ký hoặc ticket hỗ trợ. Việc một mã khôi phục được dùng thành công nên được coi là **sự kiện bảo mật quan trọng**, có cảnh báo và đánh giá tiếp theo theo chính sách.

## 7. Xử lý đăng ký lâu không sử dụng

Một mục “không sử dụng 180 ngày” có thể là:

- Khóa FIDO2 **dự phòng** được cất an toàn.
- Điện thoại cũ đã ngừng dùng nhưng vẫn còn seed TOTP.
- Passkey đồng bộ đã dùng qua thiết bị khác, song chỉ số `last_used` chưa phản ánh chính xác.
- Phương thức SMS gắn với số điện thoại đã đổi chủ.
- Credential từng dùng cho một ứng dụng nay đã đóng, hoặc một tài khoản người dùng đã nghỉ việc.

Vì vậy **ít sử dụng ≠ không cần thiết ≠ bị xâm phạm**.

### 7.1. Quy trình rà soát theo rủi ro

1. **Phát hiện ứng viên:** dựa trên tuổi bản ghi, `last_used`, trạng thái tài khoản, thay đổi thiết bị/số điện thoại và nguồn thông tin được phép.
2. **Phân loại vai trò:** phương thức chính, dự phòng, tài khoản đặc quyền, break-glass hay đã bị thay thế?
3. **Kiểm tra mức độ tin cậy của dữ liệu:** `last_used` có được cập nhật ở mọi kênh, mọi ứng dụng và bản sao đồng bộ không?
4. **Thông báo người dùng hoặc owner:** hiển thị rõ bản ghi nào sẽ bị ảnh hưởng, cách xác nhận còn dùng, cách đăng ký thay thế.
5. **Kiểm tra khả năng truy cập sau thu hồi:** tài khoản còn ít nhất một con đường xác thực/phục hồi đáp ứng chính sách không?
6. **Đặt trạng thái phù hợp:** giữ lại, yêu cầu xác minh lại, tạm chặn hoặc thu hồi; **không tự khóa tất cả phương thức**.
7. **Ghi nhận kết quả và hậu kiểm:** bảo đảm credential bị thu hồi không được chấp nhận, người dùng hợp lệ vẫn có đường đăng nhập.

Một số tổ chức đặt ngưỡng rà soát 90 hoặc 180 ngày, nhưng đó chỉ là **ví dụ về mốc nội bộ**, không phải yêu cầu chuẩn cho mọi loại trình xác thực. Ngưỡng cần điều chỉnh theo vai trò của credential, rủi ro và chính sách lưu giữ.

### 7.2. Không xóa nhầm phương thức dự phòng

Khóa dự phòng được kỳ vọng **hiếm khi sử dụng**. Tự động xóa theo `last_used` có thể khiến người dùng mất đường khôi phục duy nhất vào đúng lúc thiết bị chính bị mất.

Biện pháp tốt hơn:

- Gắn nhãn **“dự phòng”** và kiểm tra chủ sở hữu xác nhận còn giữ khóa.
- Cho người dùng thử xác minh lại bằng một challenge được phép, không tiết lộ bí mật.
- Gửi cảnh báo trước thay đổi và hỗ trợ đăng ký phương thức thay thế.
- Có chính sách riêng cho tài khoản đặc quyền và khẩn cấp.

**Không yêu cầu người dùng gửi mã OTP hoặc seed qua email để chứng minh khóa dự phòng còn hoạt động.** Việc thử cần được thực hiện trong luồng xác thực chính thức.

### 7.3. Khi nào nên thu hồi ngay?

Không đợi đủ “số ngày không dùng” nếu có bằng chứng mạnh như:

- Tài khoản đã kết thúc quyền truy cập theo quyết định nhân sự hoặc hợp đồng.
- Thiết bị/trình xác thực bị báo mất, bị đánh cắp hoặc bị thu hồi khỏi người sử dụng.
- Seed, recovery codes hoặc credential có dấu hiệu lộ.
- Một phương thức được đăng ký trái phép hoặc sai tài khoản.
- Số điện thoại đã xác định không còn do người dùng kiểm soát.
- Chính sách hoặc yêu cầu tuân thủ **không còn cho phép** một loại trình xác thực cụ thể.

Trong sự cố, thu hồi kịp thời quan trọng hơn chờ hết chu kỳ dọn dẹp định kỳ.

## 8. Chuyển thiết bị: tránh khoảng trống và chồng lấn không kiểm soát

### Chuyển đổi có thiết bị cũ còn sử dụng được

Ví dụ người dùng đổi điện thoại đang giữ ứng dụng TOTP:

1. Đăng nhập và **xác thực lại** bằng phương thức được phép.
2. Khởi tạo **bản ghi mới với seed mới**, không yêu cầu copy seed qua kênh hỗ trợ.
3. Hoàn tất xác minh TOTP trên thiết bị mới.
4. Kiểm tra đã có phương thức đáp ứng chính sách và có đường dự phòng.
5. **Thu hồi seed cũ**, xác minh mã từ seed cũ không dùng được.
6. Kiểm tra phiên đang có và gửi cảnh báo thay đổi.

Nếu hệ thống cho khoảng chuyển đổi mà **cả hai phương thức cùng hoạt động**, phạm vi và thời hạn cần được kiểm soát. Đừng để thiết bị cũ tồn tại mãi vì “chuyển rồi nhưng quên xóa”.

### Khi mất thiết bị cũ

1. Kiểm tra người yêu cầu bằng **phương thức dự phòng đã đăng ký hoặc recovery đủ bảo đảm**.
2. Xác định những credential gắn với thiết bị bị mất, phân biệt loại có thể đồng bộ và loại gắn thiết bị.
3. Thu hồi các bản ghi không còn đáng tin; xử lý phiên/token liên quan theo rủi ro.
4. Cho đăng ký mới bằng luồng được bảo vệ; không cấp toàn quyền chỉ dựa trên lời khai “tôi mất điện thoại”.
5. Thông báo, kiểm toán và theo dõi dấu hiệu sử dụng bất thường.

**Khôi phục tài khoản không phải ngoại lệ vĩnh viễn khỏi MFA.** Mục tiêu là quay trở lại tập trình xác thực mạnh được quản lý đúng vòng đời.

## 9. Thu hồi yếu tố khác thu hồi phiên

Đây là một lỗi vận hành có hậu quả lớn: hệ thống thu hồi OTP seed hoặc credential FIDO2 nhưng **cookie đăng nhập vẫn được chấp nhận**. Người đã chiếm thiết bị hoặc phiên trước thời điểm thu hồi vẫn có thể thao tác tới khi phiên hết hạn hoặc bị vô hiệu.

```mermaid
flowchart TD
    A["Mất thiết bị hoặc nghi xâm phạm"] --> B["Thu hồi credential tại bên xác minh"]
    A --> C["Xác định phiên, refresh token và API token liên quan"]
    B --> D["Không cho đăng nhập mới bằng credential cũ"]
    C --> E["Thu hồi/giới hạn phiên theo phạm vi rủi ro"]
    D --> F["Kiểm chứng kết quả"]
    E --> F
    F --> G["Đăng ký trình xác thực mới, xác minh và audit"]
```

| Quyết định | Cần kiểm tra |
| --- | --- |
| Thu hồi một credential | Bên xác minh còn chấp nhận credential ID hoặc seed cũ không? |
| Thu hồi phiên ứng dụng | Cookie/session ID cũ còn hoạt động ở ứng dụng đó không? |
| Thu hồi refresh token | Có thể xin access token mới từ refresh token đã thu hồi không? |
| Access token tự chứa | Có thể bị chấp nhận đến hết hạn nếu hệ thống chỉ kiểm tra chữ ký và không có cơ chế thu hồi tức thời? |
| Phiên IdP/SSO | Đăng xuất ở IdP có thực sự chấm dứt các phiên RP theo chính sách không? |
| Thiết bị quản lý | Lệnh khóa/wipe có thành công không, hay thiết bị đang ngoại tuyến? |

**Đổi mật khẩu hoặc thu hồi một trình xác thực không mặc nhiên thu hồi toàn bộ token API, phiên ứng dụng hoặc thiết bị khác.** Cần kiểm tra cơ chế riêng của từng hệ thống liên quan.

### Khi nào cần thu hồi rộng hơn?

- **Đổi điện thoại chủ động, không có dấu hiệu xâm phạm:** thường chỉ cần thu hồi phương thức cũ và kiểm tra quyền/phiên theo chính sách.
- **Thiết bị bị đánh cắp, PIN/khóa không còn đáng tin:** xem xét thu hồi các phiên trên thiết bị đó và credential liên quan.
- **Có bằng chứng chiếm tài khoản:** có thể phải thu hồi mọi phiên, refresh token, credential mới đăng ký trái phép và quyền/token khác.
- **Nhân viên nghỉ việc:** chấm dứt quyền tổ chức, vô hiệu hóa tài khoản/phiên và xử lý credentials theo quy trình offboarding; không chỉ ẩn thiết bị.

Quyết định phải được ghi trong runbook, dựa trên phạm vi mối đe dọa; **tránh thu hồi toàn bộ người dùng một cách vô cớ** trong một thay đổi bình thường.

## 10. Tình huống tổ chức: onboarding, chuyển vai trò và offboarding

### Khi nhân viên gia nhập

Quy trình nên liên kết đúng **danh tính được cấp quyền**, đúng người nhận thiết bị và đúng credential:

- Xác định tài khoản và quyền trước khi cấp trình xác thực.
- Đăng ký phương thức chính, phương thức dự phòng đủ bảo đảm.
- Kiểm tra đăng ký thành công trong chính dịch vụ bảo vệ.
- Xác định người chịu trách nhiệm khi thiết bị hỏng/mất; hướng dẫn cách báo cáo.

Không phát seed chung cho cả nhóm hoặc dùng một thiết bị MFA chung khi chính sách yêu cầu truy vết cá nhân.

### Khi chuyển vai trò hoặc thay thiết bị công ty

Đánh giá xem quyền quản trị mới có yêu cầu **xác thực chống phishing, user verification hoặc trình xác thực được quản lý** hay không. Một credential TOTP vẫn hoạt động không tự chứng minh nó đủ mạnh cho vai trò mới.

Việc giao thiết bị cũ cho nhân viên khác cần tách **quản trị thiết bị**, **credential của người sử dụng trước** và **phiên/dữ liệu cục bộ**. Tẩy/xóa thiết bị phải đi kèm thu hồi đăng ký tại các dịch vụ tương ứng.

### Khi nghỉ việc hoặc mất quyền truy cập

Một trình tự điển hình:

1. Xác định thời điểm và phạm vi chấm dứt quyền đã được phê duyệt.
2. **Vô hiệu tài khoản/quyền tổ chức tại điểm cấp quyền**, không chờ dọn thiết bị xong mới chặn truy cập.
3. Thu hồi phiên, refresh tokens và credentials liên quan theo chính sách hệ thống.
4. Thu hồi các phương thức MFA, tài khoản quản trị khác, API keys và quyền được ủy quyền khi nằm trong phạm vi.
5. Xử lý thiết bị công ty, bản sao dữ liệu và biện pháp quản trị endpoint.
6. Xác minh không còn quyền truy cập qua SSO, ứng dụng độc lập hoặc kênh cũ.
7. Lưu audit tối thiểu, không giữ lại seed/credential đang hoạt động chỉ để tham khảo.

**Dừng đăng nhập mới** và **kết thúc phiên đang tồn tại** là hai mục kiểm tra khác nhau trong offboarding.

## 11. Tài khoản khẩn cấp và phương thức dự phòng ít sử dụng

Một tài khoản break-glass hoặc khóa dự phòng có thể hiếm khi được dùng **đúng theo thiết kế**. Dọn dẹp dựa duy nhất vào tuổi hoặc `last_used` sẽ gây rủi ro về khả năng phục hồi khi hệ thống xác thực chính gặp sự cố.

Chính sách riêng cho loại đăng ký này cần:

- **Owner rõ ràng**, người giám sát và mục đích được duyệt.
- Trình xác thực bảo vệ độc lập với hạ tầng có thể gặp sự cố chung.
- Kiểm tra định kỳ an toàn về khả năng sử dụng, không công khai bí mật.
- Cảnh báo mọi lần sử dụng bất thường.
- Lộ trình thay thế trước khi credential, thiết bị hoặc nhân sự chịu trách nhiệm hết hiệu lực.

**Không áp dụng tự động “xóa mọi phương thức không dùng sau N ngày”** cho tài khoản khẩn cấp khi chưa xét kế hoạch khôi phục và chính sách bảo đảm.

## 12. Chính sách mẫu: phân loại, nhắc và thu hồi

Một tổ chức có thể diễn đạt chính sách ở mức logic, rồi ánh xạ vào hệ thống IAM/IdP cụ thể.

```yaml
# Mẫu minh họa về chính sách, KHÔNG phải cấu hình tiêu chuẩn của IdP
factor_lifecycle_policy:
  enrollment:
    require_fresh_authentication: true
    verify_new_authenticator_before_activation: true
    notify_existing_contact: true

  inventory:
    track_owner_type_status_and_timestamps: true
    label_backup_authenticators: true
    never_log_otp_secrets_or_recovery_codes: true

  dormant_review:
    candidate_after_days: organization_defined
    require_context_and_owner_review: true
    warn_before_revocation_when_safe: true
    preserve_approved_emergency_and_backup_paths: true

  revocation:
    enforce_at_verifier: true
    review_session_and_refresh_token_scope: true
    keep_minimal_audit_metadata: true
    re_enroll_with_new_secret_if_compromised: true

  offboarding:
    disable_entitlements_at_authorized_time: true
    verify_existing_sessions_are_handled: true
    verify_related_credentials_and_channels: true
```

`organization_defined` là chỗ tổ chức phải chọn ngưỡng sau khi phân tích rủi ro; **không được dùng nguyên mẫu YAML để cho rằng các kiểm soát đã được thực thi**. Phần cưỡng chế phải tồn tại ở verifier/RP, hệ thống phiên và điểm cấp quyền, không chỉ trong biểu mẫu phê duyệt.

### Tách kết quả quản trị khỏi kết quả bảo mật

Một yêu cầu “xóa đăng ký” chỉ hoàn tất nếu có đủ bằng chứng:

```text
Đúng tài khoản + đúng credential
            ↓
Thực thi thu hồi ở bên xác minh
            ↓
Yêu cầu mới với credential cũ bị từ chối
            ↓
Đánh giá và xử lý phiên/token liên quan
            ↓
Audit, thông báo và đường truy cập hợp lệ còn lại
```

Nếu mới xóa hàng trong dashboard nhưng verifier vẫn chấp nhận chữ ký/mã cũ, đó **không phải thu hồi hoàn tất**.

## 13. Runbook ngắn cho ba tình huống

### Tình huống A — Người dùng thay điện thoại, không có dấu hiệu xâm phạm

| Bước | Hành động |
| --- | --- |
| 1 | Kiểm tra tài khoản và phương thức đã đăng ký |
| 2 | Xác thực lại, tạo đăng ký mới và xác minh thành công |
| 3 | Đánh giá các phương thức dự phòng còn lại |
| 4 | Thu hồi bản ghi phương thức cũ; không chỉ xóa tên thiết bị |
| 5 | Thử xác nhận phương thức cũ bị từ chối trong môi trường kiểm tra phù hợp |
| 6 | Thông báo thay đổi và đóng hồ sơ |

### Tình huống B — Thiết bị bị mất, có nghi vấn chiếm quyền

| Bước | Hành động |
| --- | --- |
| 1 | Xác minh yêu cầu báo mất qua kênh đáng tin, phân loại nguy cơ |
| 2 | Thu hồi credential/seed có nguy cơ; xem xét phiên và token trên thiết bị |
| 3 | Kiểm tra đăng ký mới bất thường, đổi email, recovery codes và API keys |
| 4 | Dùng fallback/recovery đủ bảo đảm để đăng ký trình xác thực mới |
| 5 | Xác nhận credential cũ không đăng nhập được, phiên nghi vấn bị xử lý |
| 6 | Ghi timeline và cảnh báo, đánh giá nguồn sự cố |

### Tình huống C — Dọn đăng ký không còn dùng

| Bước | Hành động |
| --- | --- |
| 1 | Lọc ứng viên theo tín hiệu phù hợp: thời gian, vai trò, trạng thái tài khoản |
| 2 | Phân biệt dự phòng hợp lệ với đăng ký thực sự đã bị thay thế |
| 3 | Xác minh owner, thông báo và hỗ trợ tạo phương thức khác nếu cần |
| 4 | Thu hồi bản ghi được xác định không còn cần, theo phạm vi phê duyệt |
| 5 | Kiểm tra không khóa nhầm người dùng và không để credential cũ hiệu lực |
| 6 | Lưu kết quả và các trường hợp chưa thể xác minh để xử lý tiếp |

## 14. Kiểm thử và giám sát hiệu lực

Thử nghiệm nên dùng **tài khoản và thiết bị được cấp phép**, không thử thu hồi credential của người dùng khác.

| Phép kiểm | Kết quả mong muốn |
| --- | --- |
| Bản ghi `Pending` chưa xác minh | Không thể dùng để hoàn tất đăng nhập |
| Đăng ký yếu tố mới khi phiên quá cũ | Bị yêu cầu xác thực lại theo chính sách |
| Thu hồi một credential WebAuthn | Assertion mới với credential ấy bị từ chối tại RP |
| Thu hồi một seed OTP | Mã tạo từ seed cũ không còn được chấp nhận |
| Thu hồi giữa hai yêu cầu đồng thời | Không để yêu cầu sau quyết định thu hồi vẫn được chấp nhận vì cache/trạng thái cũ ngoài giới hạn thiết kế |
| Xóa thiết bị chỉ ở UI | Kiểm thử cho thấy nếu verifier còn chấp nhận thì thao tác quản trị chưa đạt |
| Thu hồi vì mất thiết bị | Những phiên/token thuộc phạm vi rủi ro được xử lý và kiểm chứng |
| Dọn một khóa dự phòng ít dùng | Không làm mất phương thức dự phòng cuối cùng của tài khoản |
| Thu hồi passkey đồng bộ | RP từ chối credential đã thu hồi từ mọi thiết bị đồng bộ |
| Nghỉ việc | Đăng nhập mới, phiên cũ và API trong phạm vi tổ chức đều bị chặn theo chính sách |

### Chỉ số vận hành nên theo dõi

| Chỉ số | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| Số credential còn hoạt động theo tài khoản | Đánh giá khả năng dự phòng và diện tích tấn công | Nhiều credential không mặc nhiên là xấu |
| Số đăng ký cũ chờ rà soát | Phát hiện tồn đọng vòng đời | Không đồng nghĩa tất cả đều phải xóa |
| Sự kiện thêm/xóa yếu tố bất thường | Phát hiện chiếm tài khoản hoặc lạm dụng hỗ trợ | Cần ngữ cảnh và giảm báo động nhầm |
| Thời gian từ báo mất đến thu hồi | Đánh giá tốc độ ứng cứu | Tùy mức ưu tiên sự cố |
| Tỷ lệ thu hồi thất bại/không xác minh được | Phát hiện sai lệch giữa dashboard và verifier | Phải kiểm tra tính nhất quán và cache |
| Tỷ lệ bị khóa khỏi tài khoản sau dọn dẹp | Đo tác động lên người dùng hợp lệ | Cần giảm thiểu qua cảnh báo và fallback |
| Tỷ lệ offboarding còn phiên hiệu lực | Đánh giá lỗ hổng đóng quyền | Phải bao gồm SSO, ứng dụng và token phù hợp |

Không cần lưu seed hoặc token gốc để làm thống kê. Ưu tiên mã sự kiện, ID nội bộ và metadata tối thiểu có kiểm soát quyền/truy cập.

## 15. Sai lầm dễ mắc

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi “thiết bị” và “credential” là một | Thu hồi sai đối tượng hoặc thiếu credential | Quản lý ranh giới rõ theo RP và loại phương thức |
| Xóa một dòng trong UI rồi kết luận đã thu hồi | Verifier có thể vẫn chấp nhận bằng chứng cũ | Kiểm tra hiệu lực phía xác minh |
| Chỉ xóa dữ liệu trên thiết bị cũ | Thiết bị có thể ngoại tuyến; phiên/seed vẫn dùng được | Thu hồi ở verifier và xử lý phiên |
| Xóa mọi mục không dùng sau một thời hạn cố định | Mất khóa dự phòng, gây khóa tài khoản | Phân loại, xác minh owner và giữ đường khôi phục |
| Để seed TOTP cũ tồn tại sau đổi máy | Bản sao cũ vẫn tạo OTP | Phát seed mới và thu hồi seed cũ |
| Tin xóa passkey ở một thiết bị đã xóa mọi bản sao đồng bộ | Credential có thể còn trên thiết bị khác | Thu hồi tại RP, kiểm tra tài khoản đồng bộ |
| Thu hồi MFA mà bỏ qua cookie và refresh token | Phiên trước đó vẫn có thể truy cập | Xử lý vòng đời phiên/token riêng |
| Cho thêm credential mới không cần xác thực lại | Kẻ chiếm phiên có thể duy trì quyền | Step-up và bảo vệ đăng ký |
| Dùng thông tin cá nhân dễ tìm để recovery | Kẻ mạo danh có thể cấp lại yếu tố | Quy trình phục hồi đủ bảo đảm và audit |
| Dọn sạch mọi credential khi không còn sử dụng nhưng chưa tắt quyền tổ chức | Đường khác có thể vẫn truy cập | Chặn ở điểm cấp quyền và xác minh offboarding |

## 16. Bài tập tình huống

**Câu 1.** Một tài khoản có hai khóa FIDO2: khóa chính dùng hằng ngày và khóa dự phòng cất trong két, không dùng một năm. Có nên tự động thu hồi khóa dự phòng?

**Đáp án gợi ý:** Không dựa riêng vào `last_used`. Xác nhận vai trò dự phòng, owner, khả năng sử dụng và chính sách trước khi quyết định. Việc ít dùng có thể là chủ đích.

**Câu 2.** Người dùng xóa ứng dụng TOTP trên điện thoại cũ rồi cài trên máy mới bằng cùng seed. Dịch vụ có chắc đã thu hồi điện thoại cũ không?

**Đáp án gợi ý:** Không. Seed có thể được sao chép hoặc còn trong backup. Muốn cắt hiệu lực seed cũ, thu hồi bản ghi ở verifier và đăng ký seed mới.

**Câu 3.** Quản trị viên xóa tên điện thoại bị mất khỏi dashboard. Sau đó người lạ vẫn đăng nhập bằng cookie đã cấp trước. Đây có phải lỗi thuật toán MFA?

**Đáp án gợi ý:** Không nhất thiết. Đây là vấn đề quản lý phiên/token và phạm vi thu hồi; xóa tên thiết bị không vô hiệu cookie tự động.

**Câu 4.** Một passkey đồng bộ có thể dùng trên hai máy. Người dùng gỡ passkey khỏi máy thứ nhất. Có chắc RP không còn chấp nhận nó từ máy thứ hai?

**Đáp án gợi ý:** Không. Cần xem cơ chế đồng bộ và thu hồi credential tại RP. Xóa một bản cục bộ không đồng nghĩa vô hiệu mọi bản sao.

**Câu 5.** Một khóa bảo mật được dùng cho ba website khác nhau. Website A thu hồi credential tương ứng. Website B và C có mặc định thu hồi theo không?

**Đáp án gợi ý:** Không. Mỗi RP quản lý credential của mình; nếu khóa bị mất, phải xử lý các đăng ký bị ảnh hưởng ở từng dịch vụ.

**Câu 6.** Một quản trị viên thấy đăng ký MFA mới xuất hiện dù người dùng không thực hiện. Nên chỉ đổi nhãn bản ghi thành “không tin cậy” hay xử lý rộng hơn?

**Đáp án gợi ý:** Đây là dấu hiệu có thể bị chiếm tài khoản. Thu hồi bản ghi trái phép, đánh giá phiên/token, phương thức recovery, các thay đổi khác và nguồn truy cập theo quy trình sự cố.

**Câu 7.** Người dùng đổi số điện thoại, nhưng số cũ vẫn là phương thức khôi phục tài khoản. Rủi ro nào tồn tại?

**Đáp án gợi ý:** Số cũ có thể được tái cấp hoặc chiếm quyền, cho phép nhận mã khôi phục. Phải cập nhật và xác minh kênh mới, thu hồi kênh cũ.

**Câu 8.** Nhân viên nghỉ việc, tài khoản IdP bị vô hiệu nhưng một ứng dụng còn cho phép dùng access token đã cấp. Đã offboarding hoàn tất chưa?

**Đáp án gợi ý:** Chưa nếu chính sách đòi chấm dứt quyền ngay. Cần kiểm tra thu hồi/hiệu lực phiên và token tại ứng dụng/API, không chỉ cấm đăng nhập mới ở IdP.

**Câu 9.** Một đăng ký WebAuthn ở trạng thái `Pending`, người dùng chưa chứng minh sở hữu khóa. Có được tính là yếu tố dự phòng hợp lệ không?

**Đáp án gợi ý:** Không. Chỉ bản ghi đã xác minh và kích hoạt mới có thể dùng theo chính sách.

**Câu 10.** Đội vận hành dọn các yếu tố cũ và vô tình xóa trình xác thực cuối cùng, khiến người dùng phải dùng quy trình recovery yếu. Cần cải tiến gì?

**Đáp án gợi ý:** Trước thu hồi phải kiểm tra yếu tố còn hoạt động, phân loại phương thức dự phòng và bảo đảm đường recovery đủ mạnh; cảnh báo, kiểm chứng và có phương án đăng ký thay thế.

## 17. Checklist quản lý vòng đời yếu tố

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| **Inventory** | Có thể xác định đúng account, credential, RP, loại yếu tố, trạng thái và owner |
| **Đăng ký** | Chỉ kích hoạt sau xác minh, có step-up khi cần, challenge không dùng lại |
| **Dữ liệu nhạy cảm** | Không để seed, QR đăng ký, recovery code, private key hoặc token trong log/ticket |
| **Rà soát đăng ký cũ** | Dựa trên nhiều tín hiệu, không chỉ `last_used`; phân biệt khóa dự phòng |
| **Thay thiết bị** | Credential mới được kiểm chứng; credential cũ được thu hồi đúng phạm vi |
| **Mất/đánh cắp thiết bị** | Có kiểm tra yếu tố, phiên/token, thiết bị đồng bộ và quyền khác liên quan |
| **Thu hồi** | Có bằng chứng verifier từ chối credential bị thu hồi |
| **Passkey đồng bộ** | Không nhầm xóa một máy với thu hồi credential tại RP |
| **TOTP/HOTP** | Khi seed nghi lộ, tạo seed mới, không chỉ đổi máy hoặc đồng bộ bộ đếm |
| **Offboarding** | Chấm dứt quyền, đăng nhập mới, phiên/API và xử lý thiết bị theo scope |
| **Khẩn cấp** | Giữ các đường dự phòng đã phê duyệt, không tự xóa chỉ vì ít dùng |
| **Audit** | Có actor, lý do, thời gian, hành động và kết quả xác minh, không lưu bí mật gốc |

## 18. Ghi nhớ

1. **Thiết bị, trình xác thực, credential và phiên là các đối tượng khác nhau.** Thu hồi một đối tượng không bảo đảm các đối tượng khác hết hiệu lực.
2. **Credential mới chỉ có giá trị sau đăng ký và kiểm chứng đầy đủ.** Thêm yếu tố là thao tác nhạy cảm, cần bảo vệ khỏi kẻ chiếm phiên.
3. **Thu hồi phải có hiệu lực tại verifier/RP.** Xóa một hàng giao diện hoặc ứng dụng trên điện thoại không phải bằng chứng thu hồi.
4. **Dọn đăng ký không sử dụng cần phân loại theo rủi ro.** Khóa dự phòng hiếm dùng có thể cực kỳ quan trọng; đừng tự xóa bằng một ngưỡng thời gian cứng.
5. **Passkey đồng bộ và OTP seed có thể tồn tại ở nhiều nơi.** Khi mất quyền kiểm soát, xử lý credential tại dịch vụ và xem xét hệ sinh thái giữ bí mật/khóa.
6. **Thu hồi yếu tố và thu hồi phiên/token là hai việc riêng.** Đăng nhập cũ có thể sống tiếp sau khi yếu tố đã bị xóa.
7. **Chuyển thiết bị và offboarding phải có hậu kiểm.** Đúng người còn truy cập được; người không còn quyền không thể dùng phiên, token hoặc credential ngoài phạm vi cho phép.
8. **Audit tối thiểu nhưng đủ truy vết**, không sao chép bí mật xác thực vào nhật ký để chứng minh đã xóa.

### Tài liệu tham khảo

- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): vòng đời trình xác thực, ràng buộc và thu hồi, khôi phục và quản lý phiên.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): thay đổi yếu tố, đăng ký và phương án dự phòng.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại và quản lý thay đổi thông tin xác thực.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): phân biệt xác thực và vòng đời phiên.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): passkey và cơ chế thiết bị/đồng bộ.
- [W3C — WebAuthn](https://www.w3.org/TR/webauthn-3/): credential, RP ID, xác minh và các cờ liên quan đến sao lưu credential.
- [CISA — Multifactor Authentication](https://www.cisa.gov/mfa): lựa chọn phương thức MFA và bảo vệ tài khoản.

Những mốc rà soát, phạm vi thu hồi và thời hạn lưu audit phải được quy định theo **rủi ro, yêu cầu tuân thủ và khả năng thực tế của hệ thống xác thực**; không có một quy tắc “xóa mọi thiết bị sau N ngày” phù hợp mọi tài khoản.
