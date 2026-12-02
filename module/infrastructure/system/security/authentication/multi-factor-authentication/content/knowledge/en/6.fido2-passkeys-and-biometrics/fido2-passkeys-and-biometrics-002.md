# Vai trò của FIDO2, WebAuthn và CTAP

Khi đăng nhập một dịch vụ bằng passkey, người dùng có thể chạm cảm biến vân tay, nhập PIN thiết bị hoặc cắm khóa bảo mật. Dịch vụ không cần nhận vân tay hay PIN đó; nó kiểm tra một bằng chứng mật mã do trình xác thực tạo ra. Đằng sau trải nghiệm đơn giản ấy là ba khái niệm có vai trò khác nhau: **FIDO2**, **WebAuthn** và **CTAP**.

Hiểu đúng ranh giới giữa chúng giúp trả lời các câu hỏi thực tế: website làm việc với thiết bị bằng cách nào, khóa riêng nằm ở đâu, yếu tố sinh trắc được kiểm tra bởi ai, vì sao trang đăng nhập giả khó lấy được một phản hồi hợp lệ, và những nguy cơ nào vẫn tồn tại sau khi đăng nhập?

Bài học thuộc chương **FIDO2, passkey và sinh trắc học**, trong mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` với mục tiêu hiểu bản chất xác thực đa yếu tố. Nội dung trình bày bảo mật nói chung, **không phụ thuộc ngôn ngữ lập trình, framework, hệ điều hành hay nhà cung cấp**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của bộ tiêu chuẩn **FIDO2**, chuẩn web **WebAuthn** và giao thức **CTAP**.
2. Chỉ ra bên xác thực (*relying party*), client/trình duyệt và trình xác thực (*authenticator*) trong một kiến trúc thực tế.
3. Diễn giải hai luồng: **đăng ký credential** và **dùng credential để xác thực**, trên nền khóa công khai.
4. Hiểu các kiểm tra `challenge`, `origin`, `RP ID`, chữ ký và cờ `user presence`/`user verification`.
5. Phân biệt passkey đồng bộ, passkey gắn thiết bị, khóa bảo mật ngoài và trình xác thực tích hợp.
6. Xác định vì sao FIDO2/WebAuthn có khả năng chống phishing, nhưng **không** thay thế quản lý phiên, phục hồi tài khoản hoặc bảo vệ thiết bị.

## 1. Một câu trả lời ngắn cho ba thuật ngữ

| Thuật ngữ | Bản chất | Vai trò chính | Điều không nên hiểu nhầm |
| --- | --- | --- | --- |
| **FIDO2** | Bộ tiêu chuẩn xác thực mật mã của hệ sinh thái FIDO Alliance/W3C | Cung cấp kiến trúc xác thực dựa trên khóa công khai, hướng tới giảm phụ thuộc mật khẩu và chống phishing | Không phải một ứng dụng hay một thuật toán đơn lẻ |
| **WebAuthn** (*Web Authentication*) | Chuẩn W3C gồm giao diện web và định dạng/giao thức dữ liệu | Cho website/dịch vụ yêu cầu tạo credential và xác thực bằng credential, rồi kiểm chứng kết quả | Không trực tiếp quy định người dùng bắt buộc dùng vân tay |
| **CTAP** (*Client to Authenticator Protocol*) | Giao thức do FIDO Alliance phát triển | Cho client/nền tảng trao đổi lệnh với trình xác thực, đặc biệt khóa bảo mật bên ngoài | Không phải API mà website tự gửi lệnh trực tiếp tới USB/NFC |

Trong cách mô tả phổ biến, **FIDO2 kết hợp WebAuthn và CTAP**. WebAuthn là phần nhìn từ ứng dụng và bên xác thực; CTAP giải quyết đường giao tiếp giữa client với trình xác thực. Một trình xác thực tích hợp trong hệ điều hành có thể sử dụng **giao diện nội bộ riêng** thay vì CTAP qua một thiết bị ngoài. Vì thế đừng hiểu FIDO2 là “mọi lần đăng nhập luôn có một gói CTAP đi qua USB”.

```mermaid
flowchart LR
    subgraph RP["Bên cung cấp dịch vụ (Relying Party)"]
      APP["Website / ứng dụng"]
      VERIFY["Máy chủ xác minh WebAuthn"]
      APP --- VERIFY
    end
    subgraph CLIENT["Thiết bị người dùng"]
      UA["Trình duyệt / client và lớp hệ điều hành"]
      PLATFORM["Trình xác thực tích hợp"]
      UA -->|"API nội bộ khi phù hợp"| PLATFORM
    end
    KEY["Trình xác thực ngoài: khóa bảo mật, điện thoại khác"]
    APP <-->|"WebAuthn: yêu cầu và kết quả"| UA
    UA <-->|"CTAP qua kênh được hỗ trợ"| KEY
    PLATFORM -. "Bằng chứng khóa công khai" .-> UA
```

Sơ đồ biểu diễn **ranh giới trách nhiệm**, không phải chính xác mọi thành phần mạng của từng sản phẩm. Ứng dụng thường trao đổi với máy chủ bằng giao thức web của mình, còn trình duyệt dùng WebAuthn API và lớp nền tảng để làm việc với trình xác thực.

## 2. Các chủ thể tham gia

### Relying Party (RP) — dịch vụ cần xác thực

RP là website hoặc dịch vụ cần xác định người dùng có quyền truy cập tài khoản hay không. RP:

- Khởi tạo yêu cầu đăng ký hoặc xác thực với một **challenge mới, khó đoán**.
- Xác định **RP ID** và chính sách yêu cầu xác minh người dùng.
- Lưu **khóa công khai**, định danh credential và dữ liệu quản lý credential tương ứng với tài khoản.
- Kiểm tra phản hồi WebAuthn ở phía tin cậy: challenge, origin, RP ID, chữ ký, cờ xác minh và trạng thái credential.
- Tạo hoặc tiếp tục phiên ứng dụng chỉ sau khi kết quả phù hợp chính sách.

RP **không cần lưu khóa riêng của người dùng** và không cần nhận mẫu vân tay/khuôn mặt để thực hiện một đăng nhập WebAuthn tiêu chuẩn.

### Client — trình duyệt và nền tảng người dùng

Client tiếp nhận yêu cầu WebAuthn của website, chọn trình xác thực phù hợp, thực hiện kiểm tra ngữ cảnh web và phối hợp với hệ điều hành. Trình duyệt quản lý **origin** của website, thực thi chính sách RP ID và giao diện chọn credential.

Một phần giao tiếp xuống trình xác thực do hệ điều hành hoặc thư viện nền tảng đảm nhiệm; website không được tự quyết rằng “origin là trang thật” chỉ bằng cách khai báo một trường trong request.

### Authenticator — trình xác thực

Trình xác thực tạo, giữ hoặc truy cập khóa riêng và thực hiện thao tác mật mã được phép. Nó có thể:

- Nằm **trong thiết bị** (*platform authenticator*), ví dụ trình xác thực tích hợp điện thoại hoặc máy tính.
- Là thiết bị **ngoài** (*roaming/cross-platform authenticator*), ví dụ khóa bảo mật USB/NFC.
- Được dùng **qua thiết bị khác** bằng luồng cross-device/hybrid được hỗ trợ.

Trình xác thực có thể yêu cầu **tương tác hiện diện** và/hoặc **xác minh người dùng cục bộ** bằng PIN, sinh trắc hoặc cơ chế khác. Cách thực hiện cụ thể phụ thuộc thiết bị và chính sách, không phải mọi trình xác thực đều có cảm biến vân tay.

## 3. Vì sao dùng khóa công khai thay cho bí mật chia sẻ?

Với cơ chế mật khẩu, dịch vụ xác minh một bí mật liên quan tới thông tin người dùng biết; với nhiều loại OTP, dịch vụ và trình xác thực chia sẻ cùng seed bí mật. Với FIDO2/WebAuthn, cơ chế cơ bản khác:

1. Khi đăng ký, trình xác thực tạo hoặc quản lý một **cặp khóa mật mã** cho RP.
2. **Khóa riêng** được giữ hoặc bảo vệ trong hệ sinh thái trình xác thực; với passkey đồng bộ, khóa riêng có thể được bảo vệ và đồng bộ giữa thiết bị theo thiết kế nhà cung cấp.
3. **Khóa công khai** cùng định danh credential được gửi đến RP để lưu.
4. Khi xác thực, trình xác thực tạo **chữ ký** trên dữ liệu gồm challenge và thông tin ràng buộc phiên xác thực theo chuẩn.
5. RP dùng khóa công khai đã lưu để kiểm chứng chữ ký.

```mermaid
flowchart TD
    R["RP yêu cầu tạo credential"] --> A["Trình xác thực tạo cặp khóa cho RP"]
    A --> PRIV["Khóa riêng: được bảo vệ bởi trình xác thực / cơ chế đồng bộ"]
    A --> PUB["Khóa công khai + credential ID"]
    PUB --> SERVER["RP lưu cùng tài khoản"]
    SERVER --> CHALLENGE["Lần đăng nhập sau: RP phát challenge mới"]
    CHALLENGE --> SIGN["Trình xác thực ký bằng khóa riêng"]
    PRIV --> SIGN
    SIGN --> VALIDATE["RP xác minh bằng khóa công khai đã đăng ký"]
```

**Khóa công khai bị lộ không tương đương lộ khóa riêng.** Nếu cơ sở dữ liệu RP bị lộ, việc có danh sách public keys **không tự cho phép** tạo chữ ký hợp lệ như người dùng. Đây là lợi ích đáng kể so với cơ chế một seed OTP chung giữa hai bên. Nhưng tài khoản vẫn có thể bị tác động qua phiên đã cấp, điểm yếu RP, credential lifecycle hoặc khôi phục yếu.

### Credential có tính riêng biệt theo dịch vụ

Credential WebAuthn gắn với **RP ID**. Một khóa dùng cho `example.com` không phải thông tin xác thực dùng tùy tiện cho một website giả khác. Trình duyệt/client và trình xác thực phối hợp để ràng buộc việc dùng credential với đúng ngữ cảnh.

Đây là nền tảng của tính **chống phishing**, không phải một “mã OTP mạnh hơn”.

## 4. Vai trò cụ thể của WebAuthn

WebAuthn chuẩn hóa **cách RP yêu cầu và nhận bằng chứng xác thực khóa công khai**. Trong môi trường web, trình duyệt cung cấp giao diện như:

```text
navigator.credentials.create(...)  — tạo/đăng ký credential
navigator.credentials.get(...)     — dùng credential để xác thực
```

Hai dòng trên chỉ để nhận diện tên API, **không phải chương trình đầy đủ**. WebAuthn API chạy trong các ngữ cảnh bảo mật được hỗ trợ; bên xác thực phải triển khai đầy đủ kiểm chứng ở máy chủ. Việc client báo “thành công” không thay thế bước xác minh chữ ký và chính sách của RP.

### WebAuthn quyết định những gì?

| Nhiệm vụ | Ví dụ dữ liệu/cơ chế |
| --- | --- |
| Mở yêu cầu đăng ký/xác thực | `challenge`, RP ID, chính sách lựa chọn trình xác thực |
| Ngữ cảnh dịch vụ | `origin` và ràng buộc RP ID |
| Định dạng bằng chứng | `clientDataJSON`, `authenticatorData`, chữ ký, credential ID |
| Yêu cầu hiện diện/xác minh | Các tùy chọn `userVerification` và kiểm tra cờ `UP`, `UV` |
| Phân biệt lần tạo và lần dùng | `webauthn.create` và `webauthn.get` trong client data |
| Dữ liệu đăng ký | Attestation object, khóa công khai và metadata credential |

WebAuthn không cung cấp sẵn **toàn bộ nghiệp vụ tài khoản**: RP vẫn phải thực hiện xác thực người có quyền đăng ký credential, phân quyền, giới hạn phiên, chống lạm dụng, thu hồi credential và recovery.

## 5. Vai trò cụ thể của CTAP

**CTAP — Client to Authenticator Protocol** mô tả cách một client/nền tảng giao tiếp với trình xác thực để thực hiện các thao tác như tạo credential, tạo assertion và quản lý một số chức năng trình xác thực.

CTAP đặc biệt quan trọng khi trình xác thực là **một thiết bị riêng**, không phải thành phần nội bộ mà hệ điều hành đã có sẵn API tích hợp.

| Lớp | Đối thoại với ai? | Ví dụ nhiệm vụ |
| --- | --- | --- |
| WebAuthn | RP/website ↔ trình duyệt/client ↔ RP để kiểm chứng | Yêu cầu credential cho domain, xác thực challenge |
| CTAP | Client/nền tảng ↔ trình xác thực tương thích | Yêu cầu tạo credential, lấy assertion, xác minh PIN/UV theo khả năng |
| Kênh truyền CTAP | Phụ thuộc thiết bị và nền tảng | USB, NFC, BLE hoặc cơ chế hybrid/cross-device được hỗ trợ |

### CTAP2 và CTAP1/U2F

- **CTAP2** hỗ trợ các chức năng cần thiết cho trải nghiệm FIDO2 hiện đại, bao gồm các khả năng về credential, xác minh người dùng và nhiều phương thức tương tác tùy trình xác thực.
- **CTAP1/U2F** là lớp tương thích với mô hình FIDO U2F trước đây. U2F thường được dùng như yếu tố bổ sung sau mật khẩu và có phạm vi tính năng khác với trải nghiệm passkey hiện đại.

Không kết luận rằng một khóa “hỗ trợ FIDO” tự động hỗ trợ mọi tính năng CTAP2, PIN, sinh trắc, resident/discoverable credential hoặc passkey. **Khả năng phải được kiểm tra theo model, firmware, chính sách và phần mềm sử dụng.**

### Một trình tự giao tiếp đơn giản

```text
1. Website gửi yêu cầu WebAuthn tới trình duyệt.
2. Trình duyệt/client kiểm tra ngữ cảnh và chọn trình xác thực.
3. Nếu cần giao tiếp với khóa ngoài, lớp client gửi yêu cầu theo CTAP.
4. Trình xác thực kiểm tra tương tác/UV theo yêu cầu và tạo bằng chứng.
5. Client chuyển kết quả WebAuthn về website/RP.
6. RP kiểm tra và quyết định cấp quyền hoặc từ chối.
```

Website **không phải bên trực tiếp tự gửi CTAP qua USB**. Điều này giúp trình duyệt/nền tảng kiểm soát việc truy cập trình xác thực và gắn các yêu cầu với ngữ cảnh web hợp lệ.

## 6. Luồng đăng ký credential: tạo niềm tin ban đầu

Đăng ký (*registration* hoặc *credential creation*) là lúc RP liên kết một khóa công khai mới với tài khoản. Bước này **nhạy cảm như đăng ký một yếu tố MFA mới**: nếu một kẻ tấn công đã chiếm phiên có thể thêm credential của họ, tính an toàn của lần đăng nhập tiếp theo cũng bị ảnh hưởng.

### Trình tự

1. Người dùng yêu cầu thêm passkey hoặc khóa bảo mật.
2. RP xác định tài khoản được phép đăng ký, yêu cầu xác thực lại phù hợp và phát **challenge mới**.
3. Client/trình duyệt nhận tùy chọn WebAuthn: thông tin RP, người dùng, thuật toán được hỗ trợ, yêu cầu về credential và UV.
4. Trình xác thực thực hiện các bước tương tác cục bộ cần thiết rồi tạo credential.
5. Client trả về **credential ID**, dữ liệu attestation/authenticator và dữ liệu client.
6. RP xác minh challenge, origin, RP ID, các cờ chính sách và dữ liệu đăng ký. RP lưu **khóa công khai cùng metadata**, không lưu khóa riêng.
7. RP ghi nhật ký đăng ký và thông báo sự kiện thay đổi yếu tố nếu chính sách yêu cầu.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant RP as Relying Party
    participant C as Client/trình duyệt
    participant A as Authenticator
    U->>RP: Yêu cầu đăng ký passkey
    RP-->>C: WebAuthn create options + challenge
    C->>A: Yêu cầu tạo credential qua nền tảng/CTAP
    U->>A: Touch / PIN / sinh trắc (khi cần)
    A-->>C: Public key, credential ID, dữ liệu xác thực
    C-->>RP: Registration response
    RP->>RP: Kiểm tra challenge/origin/RP ID/flags
    RP->>RP: Lưu khóa công khai gắn tài khoản
```

### Ví dụ cấu trúc yêu cầu đăng ký

Dưới đây là **hợp đồng dữ liệu minh họa**, không phải payload có thể đưa trực tiếp vào API. WebAuthn dùng các trường nhị phân như `challenge` và `user.id` dưới dạng byte arrays/buffers ở phía client; nhiều hệ thống truyền chúng bằng Base64URL giữa server và client.

```json
{
  "rp": { "id": "example.com", "name": "Example Service" },
  "user": {
    "id": "<opaque-user-handle-bytes>",
    "name": "demo@example.com",
    "displayName": "Demo User"
  },
  "challenge": "<cryptographically-random-challenge-bytes>",
  "pubKeyCredParams": [
    { "type": "public-key", "alg": -7 }
  ],
  "authenticatorSelection": {
    "residentKey": "required",
    "userVerification": "required"
  },
  "attestation": "none"
}
```

Trong ví dụ, `alg: -7` biểu thị ES256 theo danh mục thuật toán áp dụng; đó là **một** thuật toán có thể hỗ trợ, không phải lựa chọn bắt buộc cho mọi RP. `residentKey: required` phù hợp khi muốn credential có thể được trình xác thực tìm ra mà không cần server chỉ đích danh trước. Nó có thể hạn chế khả năng tương thích với thiết bị cũ; nên chọn theo nhu cầu. `attestation: none` là lựa chọn thường phù hợp cho nhiều ứng dụng người dùng, không phải chính sách bắt buộc cho mọi hệ thống tổ chức.

**Điểm không được bỏ qua:** phía máy chủ phải kiểm tra phản hồi đăng ký có gắn với **challenge và tài khoản đã khởi tạo thao tác**. Không chấp nhận một public key bất kỳ chỉ vì client gọi API “thêm passkey”.

## 7. Luồng xác thực: chứng minh sở hữu khóa riêng

Khi đã đăng ký credential, RP có thể yêu cầu người dùng xác thực mà không cần nhận mật khẩu hoặc một mã OTP.

### Trình tự

1. RP phát **challenge mới, không dùng lại**, cùng RP ID và chính sách cho lần xác thực này.
2. Client tìm credential phù hợp từ trình xác thực đã đăng ký.
3. Trình xác thực kiểm tra **user presence (UP)** và/hoặc **user verification (UV)** theo yêu cầu, rồi ký dữ liệu xác thực.
4. RP nhận `credential ID`, dữ liệu client/authenticator và **signature**.
5. RP tìm khóa công khai tương ứng, đối chiếu challenge, origin, RP ID và chữ ký; kiểm tra các cờ cần thiết, trạng thái credential và những điều kiện chống replay.
6. Chỉ khi đạt toàn bộ chính sách, RP mới tạo phiên đăng nhập hoặc cho phép thao tác được yêu cầu.

```mermaid
sequenceDiagram
    participant RP as Relying Party
    participant C as Client/trình duyệt
    participant A as Authenticator
    RP-->>C: WebAuthn get options, challenge mới
    C->>A: Yêu cầu assertion (CTAP/nội bộ)
    A->>A: Kiểm tra UP/UV và quyền dùng credential
    A-->>C: Credential ID, authenticatorData, signature
    C-->>RP: Authentication response
    RP->>RP: Kiểm tra origin/RP ID/challenge/chữ ký/UV
    RP-->>C: Tạo phiên hoặc từ chối
```

### Ví dụ yêu cầu xác thực

```json
{
  "challenge": "<new-random-challenge-bytes>",
  "rpId": "example.com",
  "allowCredentials": [],
  "userVerification": "required"
}
```

Đây cũng chỉ là **minh họa dữ liệu**, không phải đoạn mã chạy trực tiếp. Khi `allowCredentials` rỗng, trình xác thực có thể cung cấp credential **discoverable** thuộc RP ID đó cho trải nghiệm lựa chọn tài khoản, nếu có. Với flow đã biết tài khoản, RP có thể gửi danh sách credential ID được phép. RP phải kiểm tra credential ID và user handle gắn với **đúng tài khoản**, không chỉ kiểm chứng một chữ ký hợp lệ thuộc một tài khoản bất kỳ.

### RP thật sự kiểm chứng điều gì?

| Trường hoặc điều kiện | Ý nghĩa bảo mật |
| --- | --- |
| `challenge` | Bằng chứng gắn với **yêu cầu hiện tại**, chống phát lại phản hồi cũ |
| `clientDataJSON.type` | Phân biệt sự kiện tạo credential và sự kiện xác thực |
| `clientDataJSON.origin` | Xác định ngữ cảnh origin mà client ghi nhận và RP chấp nhận theo chính sách |
| RP ID và `rpIdHash` trong authenticator data | Gắn credential với đúng định danh dịch vụ |
| Signature trên dữ liệu được tiêu chuẩn quy định | Chứng minh khóa riêng tương ứng credential đã được sử dụng |
| Cờ **UP** | Có sự hiện diện/tương tác người dùng theo cơ chế trình xác thực |
| Cờ **UV** | Trình xác thực báo đã thực hiện xác minh người dùng cục bộ |
| Credential ID và thông tin tài khoản | Ngăn cấp phiên của sai tài khoản |
| Trạng thái credential, challenge, phiên | Ngăn credential đã thu hồi hoặc challenge cũ được chấp nhận |

Một yêu cầu `userVerification: "required"` **chưa đủ** nếu phía RP không kiểm tra kết quả: máy chủ phải từ chối phản hồi không có UV hợp lệ khi chính sách bắt buộc UV.

### Bộ đếm chữ ký (*sign counter*) và giới hạn

Một số trình xác thực cung cấp bộ đếm để hỗ trợ phát hiện trường hợp credential bị sao chép. Tuy nhiên, **không phải mọi trình xác thực hoặc passkey đồng bộ đều cung cấp bộ đếm tăng đơn điệu hữu ích**; giá trị có thể luôn bằng 0 hoặc thay đổi theo cơ chế của nhà cung cấp.

RP nên xử lý `signCount` theo tài liệu và mô hình rủi ro thực tế. **Không kết luận “chữ ký không an toàn” chỉ vì passkey hợp lệ có bộ đếm bằng 0**, và cũng không coi một bộ đếm tăng là bằng chứng tuyệt đối rằng khóa riêng chưa từng bị sao chép.

## 8. Vì sao WebAuthn có khả năng chống phishing?

Một mã OTP thường được người dùng nhập vào giao diện và có thể bị kẻ tấn công chuyển tiếp tới dịch vụ thật trong thời gian mã còn hiệu lực. WebAuthn hoạt động khác: credential có ràng buộc với RP ID và client ghi nhận origin của yêu cầu.

Ví dụ:

```text
Dịch vụ hợp lệ:
  origin = https://login.example.com
  RP ID  = example.com

Trang giả:
  origin = https://login-example-support.com

Trang giả không thể tùy ý giả làm origin hợp lệ để lấy
một assertion có hiệu lực cho example.com trong mô hình
trình duyệt/WebAuthn được triển khai đúng.
```

Trình duyệt kiểm tra RP ID có phù hợp với origin yêu cầu theo quy tắc của WebAuthn. Trình xác thực ký dữ liệu chứa **hash của RP ID**, còn phía RP xác minh cả origin, RP ID, challenge và chữ ký. Trang giả khác domain thường không thể chỉ “hỏi mã rồi chuyển tiếp” để nhận được bằng chứng hợp lệ cho RP ID thật.

**Phishing-resistant không có nghĩa không thể chiếm tài khoản dưới mọi hình thức.** WebAuthn không tự loại bỏ:

- Mã độc kiểm soát thiết bị hoặc trình duyệt đáng tin.
- Phiên cookie/token bị chiếm **sau khi** người dùng đã đăng nhập.
- Ứng dụng bị lỗi phân quyền hoặc lỗi xác minh WebAuthn phía máy chủ.
- Quy trình thêm credential, mất thiết bị hoặc khôi phục tài khoản yếu.
- Lừa người dùng tự phê duyệt một thao tác có hại trên chính website thật.

Vì vậy bảo vệ phiên, bảo mật ứng dụng và quy trình recovery vẫn cần thiết.

## 9. User Presence (UP) khác User Verification (UV)

Đây là điểm quan trọng để xác định một lần WebAuthn có đáp ứng chính sách MFA hay không.

| Khái niệm | Câu hỏi | Ví dụ | Không chứng minh |
| --- | --- | --- | --- |
| **UP — User Presence** | Có tương tác cho thấy một người hiện diện với trình xác thực không? | Chạm nút trên khóa bảo mật | Không chứng minh đó chính là chủ tài khoản đã đăng ký |
| **UV — User Verification** | Trình xác thực đã xác minh người đang dùng nó theo cơ chế cục bộ chưa? | PIN thiết bị, vân tay, nhận diện khuôn mặt theo chính sách | Không tiết lộ cho RP phương thức sinh trắc cụ thể hay chất lượng chống giả mạo của nó |

Một khóa bảo mật chỉ yêu cầu chạm có thể đáp ứng UP mà **không** có UV. Nếu RP chấp nhận nó như bước bổ sung sau mật khẩu, tổ hợp **mật khẩu + sở hữu khóa** có thể là 2FA. Nhưng nếu RP cho đăng nhập **chỉ bằng khóa** và không đòi UV, không thể mặc định gọi đó là MFA.

Ngược lại, một passkey có **khóa riêng được bảo vệ và UV bằng PIN hoặc sinh trắc phù hợp** có thể tạo xác thực đa yếu tố mật mã trong **một thao tác**: yếu tố kiểm soát trình xác thực kết hợp xác minh người dùng cục bộ.

### Sinh trắc học có được gửi lên website?

Trong luồng WebAuthn/passkey điển hình, vân tay, khuôn mặt hoặc PIN được kiểm tra **trên thiết bị/trình xác thực**; RP nhận phản hồi mật mã và cờ UV, không cần nhận ảnh vân tay hay khuôn mặt. Điều này giúp giảm việc chia sẻ dữ liệu sinh trắc với dịch vụ.

Tuy nhiên, **WebAuthn không tự chuẩn hóa độ chính xác hay PAD (*Presentation Attack Detection*) của từng cảm biến**. Một hệ thống cần mức bảo đảm cao phải đánh giá loại trình xác thực, điều kiện UV, bảo vệ thiết bị và đường phục hồi phù hợp.

## 10. Passkey nằm ở đâu trong kiến trúc?

**Passkey** là cách gọi phổ biến cho credential mật mã dựa trên FIDO, tạo trải nghiệm đăng nhập dễ dùng và chống phishing. Nó **không phải một giao thức cạnh tranh với WebAuthn hay CTAP**.

| Khái niệm | Cách hiểu đúng |
| --- | --- |
| WebAuthn | Cách RP và client yêu cầu/tạo/kiểm chứng credential |
| CTAP | Cách client giao tiếp với trình xác thực phù hợp |
| Passkey | Credential và trải nghiệm đăng nhập dựa trên cơ chế mật mã FIDO |
| Khóa bảo mật vật lý | Một loại trình xác thực có thể giữ credential và dùng CTAP |
| Sinh trắc/PIN cục bộ | Một cách thực hiện UV; không phải public/private key |

### Passkey gắn thiết bị và passkey đồng bộ

- **Device-bound passkey:** credential được giữ trên trình xác thực/thiết bị cụ thể; việc đưa khóa riêng sang thiết bị khác bị giới hạn theo thiết kế.
- **Synced passkey:** credential có thể được bảo vệ và đồng bộ giữa thiết bị thông qua hệ sinh thái nhà cung cấp. Máy chủ RP vẫn kiểm chứng bằng khóa công khai; cơ chế đồng bộ và recovery có thêm ranh giới tin cậy riêng.

Hai loại đều có thể dùng WebAuthn. Passkey đồng bộ không có nghĩa website được xem khóa riêng hoặc sinh trắc, nhưng tài khoản đồng bộ, thiết bị mới và recovery cần được bảo vệ. **Không mặc định mọi synced passkey có cùng độ bảo đảm với mọi device-bound passkey** trong chính sách tài khoản đặc quyền.

Trong dữ liệu WebAuthn có thể có các cờ **backup eligibility (BE)** và **backup state (BS)**. Chúng cung cấp tín hiệu về khả năng/trạng thái sao lưu của credential theo chuẩn, nhưng **không phải báo cáo hoàn chỉnh về bảo mật của nhà cung cấp đồng bộ**.

### Discoverable credential và đăng nhập không cần nhập tên tài khoản trước

Một credential **discoverable** có thể được trình xác thực tìm ra theo RP ID mà không cần RP trước đó liệt kê credential ID của tài khoản. Nhờ vậy ứng dụng có thể cho người dùng chọn passkey/tài khoản rồi xác thực, kể cả trong trải nghiệm username-less hoặc conditional UI.

Ngược lại, một số luồng truyền credential ID đã biết trước cho trình xác thực. Cả hai đều là ứng dụng của WebAuthn; lựa chọn ảnh hưởng trải nghiệm, khả năng tương thích và cách RP xử lý **user handle/credential ownership**.

## 11. Attestation là gì, có bắt buộc không?

Khi tạo credential, trình xác thực có thể cung cấp **attestation**: dữ liệu cho phép RP, theo chính sách và chuỗi tin cậy tương ứng, đánh giá đặc điểm hoặc nguồn của trình xác thực.

Attestation **không đồng nghĩa với chữ ký đăng nhập thông thường**:

| Thành phần | Khi nào xuất hiện? | Mục tiêu |
| --- | --- | --- |
| Attestation | Thường trong luồng đăng ký credential | Hỗ trợ đánh giá nguồn/loại trình xác thực theo chính sách |
| Assertion signature | Trong mỗi luồng xác thực | Chứng minh việc sử dụng khóa riêng của credential đã đăng ký |

Một ứng dụng cho người dùng phổ thông có thể sử dụng **attestation `none`** để giảm nhu cầu thu thập thông tin nhận dạng loại thiết bị và các tác động riêng tư. Một tổ chức có yêu cầu trình xác thực do doanh nghiệp quản lý có thể cần chính sách attestation nghiêm ngặt hơn, cùng cơ chế kiểm chứng chuỗi chứng nhận và danh sách thiết bị được phép.

**Không có attestation không đồng nghĩa chữ ký WebAuthn vô giá trị.** Nó chủ yếu giới hạn những gì RP có thể khẳng định về **đặc tính hoặc nguồn của authenticator**, không tự phá cơ chế xác minh bằng khóa công khai.

Không coi AAGUID hay một tên thiết bị do client gửi là bằng chứng tin cậy nếu chưa có chính sách và kiểm tra phù hợp.

## 12. Ranh giới trách nhiệm và các lỗi thiết kế

| Câu hỏi | Bên chịu trách nhiệm chính | Lỗi dễ mắc |
| --- | --- | --- |
| Website nào đang gọi credential? | Trình duyệt/client và kiểm chứng tại RP | RP bỏ qua kiểm tra `origin` |
| Credential thuộc dịch vụ nào? | RP ID, trình xác thực, RP | RP chấp nhận `rpIdHash` sai |
| Có phải phản hồi của yêu cầu mới? | RP | Dùng lại challenge hoặc không gắn challenge với phiên/tài khoản |
| Ai được đăng ký khóa mới? | RP và chính sách tài khoản | Phiên cũ/bị chiếm thêm credential không cần xác thực lại |
| Người dùng có được xác minh cục bộ? | Authenticator thực hiện, RP kiểm tra UV | Đặt `userVerification: required` nhưng không kiểm tra cờ UV |
| Khóa riêng được bảo vệ ở đâu? | Authenticator/hệ sinh thái đồng bộ | Giả định mọi thiết bị có cơ chế bảo vệ như nhau |
| Chữ ký có hợp lệ và đúng tài khoản? | RP | Kiểm tra signature nhưng gắn sai credential với tài khoản |
| Phiên sau đăng nhập có an toàn? | RP/ứng dụng/IdP | Coi WebAuthn thay thế chống XSS, CSRF và quản lý session |
| Mất thiết bị thì làm gì? | RP và quy trình recovery | Khôi phục bằng kênh yếu, hạ mức bảo đảm |

### Checklist kiểm chứng ở phía RP

Trong đăng ký và xác thực, tùy loại phản hồi, phía tin cậy cần kiểm tra **đúng những điều kiện mà chuẩn quy định cho từng luồng**, gồm:

1. `challenge` là dữ liệu ngẫu nhiên mới, được phát cho đúng giao dịch và hết hạn theo chính sách; không dùng lại.
2. `clientDataJSON.type` đúng là tạo credential hay xác thực.
3. `origin` thuộc danh sách được RP tin cậy; không tin origin do một ứng dụng bên ngoài tự khai báo tùy ý.
4. RP ID được phép và hash của nó khớp `authenticatorData`.
5. Dữ liệu authenticator đúng cấu trúc, đúng flags UP/UV theo chính sách.
6. Chữ ký/cấu trúc credential được kiểm chứng bằng thuật toán và khóa tương ứng.
7. Credential ID, public key và user handle được ánh xạ **đúng tài khoản**; credential bị thu hồi không được chấp nhận.
8. Có chiến lược xử lý sign counter, backup flags, attestation khi cần; không suy diễn quá mức từ từng tín hiệu.
9. Bảo vệ luồng thêm/xóa credential, recovery và phiên đã cấp; lưu audit không chứa dữ liệu nhạy cảm không cần thiết.

**Không tự “xác minh WebAuthn” bằng cách so sánh một vài chuỗi JSON.** Dữ liệu có các cấu trúc nhị phân, yêu cầu thuật toán và điều kiện xác minh chi tiết; triển khai production nên dùng thành phần/library đã được kiểm tra, cập nhật và đối chiếu với đặc tả.

## 13. Bốn tình huống nhận diện đúng vai trò

### Tình huống A — Đăng nhập web bằng khóa USB

Một dịch vụ yêu cầu người dùng cắm khóa bảo mật và chạm nút để đăng nhập.

| Thành phần | Vai trò |
| --- | --- |
| Website và máy chủ | RP, phát challenge và kiểm chứng assertion |
| Trình duyệt/hệ điều hành | WebAuthn client, chọn thiết bị |
| USB security key | Authenticator, giữ khóa riêng và ký |
| Giao tiếp xuống khóa | CTAP qua kênh USB phù hợp |
| Chạm khóa | UP; không tự chứng minh đã có UV |

Nếu dịch vụ còn yêu cầu mật khẩu, mật khẩu + khóa có thể tạo 2FA. Nếu chỉ có thao tác chạm và không có UV, chưa thể khẳng định luồng là MFA.

### Tình huống B — Đăng nhập điện thoại bằng vân tay

Người dùng chọn passkey trên điện thoại rồi quét vân tay:

- Website dùng **WebAuthn** để yêu cầu và nhận bằng chứng.
- Hệ điều hành/trình xác thực tích hợp kiểm tra vân tay **cục bộ** nếu đó là phương thức UV đang dùng.
- Trình xác thực sử dụng khóa riêng để ký challenge.
- RP kiểm chứng chữ ký và cờ UV; **không nhận dấu vân tay**.

Không bắt buộc phải có một khóa USB hay một lần gửi CTAP qua thiết bị ngoài.

### Tình huống C — Đăng nhập máy tính nhờ passkey trên điện thoại khác

Máy tính chưa có credential tương ứng, nhưng điện thoại đã có passkey. Nền tảng hỗ trợ xác thực **cross-device/hybrid**, cho phép người dùng xác nhận trên điện thoại để đáp ứng yêu cầu WebAuthn của website trên máy tính.

CTAP/hệ thống giao tiếp đa thiết bị có thể tham gia theo phương thức và kênh mà nền tảng hỗ trợ. Mã QR, kết nối gần, Bluetooth hoặc kênh bảo vệ khác **là những thành phần của trải nghiệm/protocol cụ thể**, không phải bằng chứng rằng RP được gửi khóa riêng.

RP vẫn phải kiểm chứng phản hồi WebAuthn cho **đúng RP ID và challenge**.

### Tình huống D — Cài đặt “hỗ trợ WebAuthn” nhưng chấp nhận trang giả

Một dịch vụ có giao diện passkey nhưng hệ thống backend bỏ qua `origin` hoặc cho phép tên miền bất kỳ. Đây là lỗi ở **bên xác minh WebAuthn của RP**, không phải lý do để kết luận CTAP yếu.

Khắc phục phải tập trung vào kiểm chứng WebAuthn, cấu hình RP ID, origin được phép và thử nghiệm chống phishing. Một thiết bị có bảo vệ khóa riêng tốt không thể sửa mọi lỗi của ứng dụng.

## 14. Quản lý vòng đời credential là phần không thể bỏ qua

FIDO2 cung cấp nền tảng xác thực mạnh nhưng **không tự hoàn thành** việc quản lý tài khoản.

### Đăng ký

Một kẻ tấn công có được phiên cũ có thể tìm cách thêm passkey của họ. RP cần xác thực lại khi thêm yếu tố theo chính sách, ghi audit và thông báo thay đổi qua kênh phù hợp.

### Mất thiết bị

Người dùng có thể cần passkey đồng bộ, khóa bảo mật thứ hai, một trình xác thực khác hoặc luồng recovery đã kiểm soát. Không mặc định “quên passkey” cho phép bỏ qua mọi yêu cầu xác minh bằng thông tin cá nhân dễ tìm.

### Thu hồi

Nếu credential bị nghi xâm phạm, RP cần có khả năng đánh dấu **credential ID cụ thể** không còn được chấp nhận. Gỡ passkey ở một thiết bị không mặc nhiên đảm bảo credential đã được thu hồi ở **mọi** ứng dụng hoặc bản đồng bộ.

### Phiên đăng nhập

Sau WebAuthn thành công, dịch vụ thường tạo session cookie hoặc token. Bản thân WebAuthn không tự bảo vệ session đó khỏi mọi loại đánh cắp/lạm dụng. Cần kết hợp bảo vệ cookie, chống XSS/CSRF, quyền phiên, thời hạn, thu hồi và xác thực lại cho thao tác nhạy cảm.

### Phương thức dự phòng

Nếu ứng dụng vẫn có luồng đăng nhập bằng mật khẩu một yếu tố hoặc reset tài khoản quá yếu, kẻ tấn công có thể bỏ qua WebAuthn bằng đường khác. Mức bảo đảm thực tế là kết quả của **toàn bộ các đường đăng nhập và khôi phục**, không phải phương thức mạnh nhất trên trang giới thiệu.

## 15. Bộ câu hỏi đánh giá một triển khai FIDO2

| Kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| **Vai trò** | RP, client, authenticator ở đâu? CTAP được dùng qua thiết bị ngoài hay giao diện nội bộ? |
| **RP ID/origin** | Dịch vụ chỉ chấp nhận đúng các origin và RP ID hợp lệ không? |
| **Challenge** | Mỗi đăng ký/xác thực có challenge mới, hết hạn và chống replay không? |
| **Credential** | RP chỉ lưu public key/metadata; khóa riêng được bảo vệ ở đâu? |
| **UP/UV** | Có yêu cầu và kiểm tra kết quả user verification theo mức bảo đảm không? |
| **Thuật toán** | RP và authenticator chỉ dùng tập thuật toán được phép, đã kiểm tra không? |
| **Passkey** | Có hỗ trợ credential discoverable khi cần? Synced hay device-bound có phù hợp chính sách không? |
| **Attestation** | Có thật sự cần kiểm soát nguồn thiết bị? Kiểm tra và quyền riêng tư được xử lý thế nào? |
| **Đăng ký** | Ai được thêm/xóa credential? Có xác thực lại và thông báo không? |
| **Recovery** | Có phương thức dự phòng đủ mạnh, không bỏ qua chính sách xác thực không? |
| **Phiên** | Cookie/token sau đăng nhập có được bảo vệ và thu hồi không? |
| **Kiểm thử** | Có thử origin giả, challenge cũ, UV thiếu, credential sai tài khoản, device lost và revoked credential không? |

## 16. Những hiểu lầm phổ biến

| Nhận định sai hoặc thiếu | Cách hiểu đúng |
| --- | --- |
| “FIDO2 là tên khác của WebAuthn” | FIDO2 là bộ tiêu chuẩn; WebAuthn và CTAP giải quyết các lớp khác nhau |
| “Website gọi CTAP trực tiếp xuống USB” | Website gọi WebAuthn; client/nền tảng làm việc với authenticator, thường bằng CTAP nếu là thiết bị ngoài |
| “CTAP bắt buộc cho mọi thao tác vân tay trên điện thoại” | Trình xác thực tích hợp có thể dùng giao diện nội bộ của nền tảng |
| “Passkey là mật khẩu được lưu trong điện thoại” | Passkey là credential mật mã dựa trên khóa công khai, không chỉ là chuỗi mật khẩu |
| “Mọi passkey đều là 2FA” | Cần đánh giá UP/UV, cơ chế bảo vệ khóa và chính sách xác thực |
| “Cứ có khóa FIDO2 là đã dùng sinh trắc học” | Khóa có thể chỉ yêu cầu chạm hoặc PIN; không phải khóa nào cũng có sinh trắc |
| “Website phải lưu vân tay để kiểm tra passkey” | RP điển hình lưu public key và kiểm chứng chữ ký; UV diễn ra cục bộ |
| “UP bằng UV” | UP biểu thị tương tác/hiện diện; UV biểu thị xác minh người dùng cục bộ |
| “Một challenge được dùng lại cũng không sao vì có chữ ký” | Challenge mới và chống replay là kiểm soát bắt buộc |
| “Có WebAuthn thì không thể bị phishing hoặc chiếm tài khoản nữa” | Ràng buộc origin giúp chống phishing đăng nhập; phiên, thiết bị và recovery vẫn có rủi ro |
| “Credential đồng bộ nghĩa là website có thể xem khóa riêng” | RP vẫn kiểm chứng public key; rủi ro đồng bộ nằm ở hệ sinh thái giữ khóa |
| “Mọi credential phải có attestation mới an toàn” | Nhu cầu attestation phụ thuộc chính sách, privacy và mức assurance |
| “Bộ đếm bằng 0 có nghĩa credential bị clone” | Một số passkey hợp lệ không dùng bộ đếm tăng hữu ích |
| “Đăng nhập bằng passkey tự sửa được reset tài khoản yếu” | Recovery và thay credential vẫn cần thiết kế riêng |

## 17. Bài tập tình huống

**Câu 1.** Một website nói “đã tích hợp CTAP” vì trình duyệt có nút đăng nhập bằng khóa USB. Thành phần nào trong website thường là giao diện chuẩn để bắt đầu xác thực?

**Gợi ý:** WebAuthn API. CTAP nằm ở đường giao tiếp client–authenticator, không phải API web mà RP tự điều khiển thiết bị.

**Câu 2.** Người dùng chạm khóa bảo mật không có PIN/vân tay rồi đăng nhập **không cần mật khẩu**. Có đủ cơ sở gọi đây là MFA chưa?

**Gợi ý:** Chưa. Chạm có thể chứng minh UP nhưng không tự chứng minh UV. Cần xem chính sách và các yếu tố thực sự được kiểm tra.

**Câu 3.** Một RP đặt `userVerification: required`, nhưng máy chủ vẫn chấp nhận assertion không có cờ UV. Lỗi nằm ở đâu?

**Gợi ý:** Kiểm chứng phía RP thiếu yêu cầu UV; option của client không thay kiểm tra máy chủ.

**Câu 4.** Trang giả có tên miền `example-login-help.com` cố dùng credential đã đăng ký cho `example.com`. Vì sao WebAuthn có thể ngăn việc này?

**Gợi ý:** Client ràng buộc origin/RP ID, authenticator ký dữ liệu tương ứng và RP kiểm chứng RP ID hash, origin, challenge và chữ ký.

**Câu 5.** RP đã lưu public key nhưng chấp nhận lại cùng một assertion trong nhiều phiên. Kiểm soát nào bị thiếu?

**Gợi ý:** Challenge mới, ràng buộc challenge với giao dịch và kiểm tra chống replay.

**Câu 6.** Người dùng mất điện thoại nhưng passkey đã đồng bộ sang thiết bị tin cậy khác. Có cần cấp lại mật khẩu cho mọi dịch vụ không?

**Gợi ý:** Không mặc nhiên. Có thể xác thực bằng passkey đã được đồng bộ theo chính sách; vẫn cần bảo vệ tài khoản đồng bộ, khả năng thu hồi và recovery.

**Câu 7.** Một khóa có chữ “FIDO2” trên nhãn nhưng không tạo được credential discoverable. Kết luận gì?

**Gợi ý:** Tính năng phụ thuộc model/firmware/khả năng thiết bị; nhãn hỗ trợ FIDO2 không bảo đảm mọi chức năng WebAuthn/CTAP2.

**Câu 8.** Một trang có WebAuthn nhưng cho phép helpdesk thêm passkey mới chỉ khi người gọi cung cấp ngày sinh. Hàng rào nào yếu?

**Gợi ý:** Đăng ký/recovery credential; tính chống phishing của đăng nhập chính không khắc phục được quy trình hỗ trợ yếu.

**Câu 9.** Máy chủ thấy `signCount=0` trong một assertion hợp lệ từ passkey đồng bộ. Có đủ cơ sở chặn tài khoản vì khóa bị sao chép?

**Gợi ý:** Không. Một số authenticators không có sign counter tăng đơn điệu; phải hiểu semantics và các tín hiệu khác.

**Câu 10.** Người dùng đăng nhập bằng vân tay và dịch vụ muốn lưu ảnh vân tay để “xác minh chữ ký WebAuthn”. Việc đó có cần thiết không?

**Gợi ý:** Không trong mô hình WebAuthn thông thường. RP xác minh public-key cryptography và cờ UV; dữ liệu sinh trắc được xử lý cục bộ tại trình xác thực.

## 18. Tổng kết

1. **FIDO2 là bộ tiêu chuẩn; WebAuthn là giao diện/giao thức phục vụ RP và client; CTAP là giao thức client–authenticator.** Ba khái niệm bổ trợ chứ không thay thế nhau.
2. **Khóa công khai và RP ID** là nền tảng: RP lưu public key, còn khóa riêng được bảo vệ trong trình xác thực hoặc cơ chế đồng bộ.
3. **Đăng ký credential khác xác thực bằng credential.** Cả hai phải kiểm tra challenge, ngữ cảnh dịch vụ và chính sách; đăng ký thêm khóa là sự kiện nhạy cảm.
4. **Origin/RP ID binding tạo đặc tính chống phishing**, không phải cơ chế “OTP khó đoán hơn”.
5. **UP không phải UV**. MFA phụ thuộc yếu tố nào thực sự được kiểm tra; một thao tác bằng passkey có UV có thể đáp ứng chính sách đa yếu tố phù hợp.
6. **Passkey có thể gắn thiết bị hoặc đồng bộ**; mức bảo đảm còn phụ thuộc bảo vệ khóa, hệ sinh thái đồng bộ, yêu cầu UV và recovery.
7. **Attestation không phải chữ ký đăng nhập** và không bắt buộc giống nhau cho mọi hệ thống.
8. **WebAuthn không tự bảo vệ phiên, endpoint hay đường recovery yếu.** Bảo mật tài khoản phải bao trùm cả vòng đời.

### Tài liệu tham khảo

- [FIDO Alliance — FIDO2](https://fidoalliance.org/fido2/): tổng quan bộ tiêu chuẩn và hệ sinh thái FIDO2.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): định dạng dữ liệu, API và thuật toán xác minh WebAuthn.
- [FIDO Alliance — Specifications](https://fidoalliance.org/specifications/download/): đặc tả CTAP và các phiên bản liên quan.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): trải nghiệm passkey, bảo vệ khóa và phương thức đăng nhập.
- [MDN — Web Authentication API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Authentication_API): diễn giải giao diện WebAuthn của trình duyệt.
- [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html): nguyên tắc xác thực, trình xác thực mật mã và mức bảo đảm.

Các yêu cầu tương thích và tiêu chí mức bảo đảm phụ thuộc **phiên bản đặc tả, trình duyệt, nền tảng, trình xác thực và chính sách của RP**. Khi triển khai thực tế, cần kiểm thử trên chính tổ hợp được phép, thay vì chỉ dựa trên nhãn “FIDO2”, “passkey” hoặc “có sinh trắc”.
