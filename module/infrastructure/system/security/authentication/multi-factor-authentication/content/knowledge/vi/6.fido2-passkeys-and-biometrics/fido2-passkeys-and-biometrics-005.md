# Passkey đồng bộ và passkey gắn với thiết bị

**Passkey** là thông tin xác thực dựa trên **mật mã khóa công khai** được sử dụng qua WebAuthn/FIDO2. Thay vì gửi mật khẩu hoặc mã dùng một lần cho website, một **authenticator** giữ khóa riêng và tạo chữ ký cho thử thách (*challenge*) của dịch vụ. Dịch vụ xác minh chữ ký bằng khóa công khai đã lưu, đồng thời kiểm tra **RP ID, origin, challenge** và chính sách xác minh người dùng.

Hai kiểu passkey cần phân biệt là:

- **Passkey đồng bộ (*synced/syncable passkey*, thường tương ứng *multi-device credential*):** khóa xác thực có thể được sao lưu hoặc chuyển sang authenticator khác thông qua một cơ chế đồng bộ/khôi phục được bảo vệ.
- **Passkey gắn với thiết bị (*device-bound passkey*, thường tương ứng *single-device credential*):** khóa riêng được thiết kế để chỉ sử dụng trong authenticator đã tạo nó và **không được sao chép** sang authenticator khác theo cơ chế hỗ trợ.

Cả hai có thể cung cấp **khả năng chống phishing** nhờ WebAuthn khi được triển khai đúng. Khác biệt cốt lõi không phải “cái nào dùng khuôn mặt, cái nào dùng USB”, mà là **khả năng xuất/sao chép khóa xác thực, mô hình tin cậy, khôi phục và mức bảo đảm**.

Bài thuộc chương **FIDO2, passkey và sinh trắc học** trong lộ trình **bảo mật xác thực đa yếu tố (MFA)**. Nội dung độc lập với ngôn ngữ lập trình, trình duyệt hoặc nhà sản xuất thiết bị. Người học sẽ biết cách nhận diện hai loại credential, giải thích các cờ WebAuthn `BE`/`BS`, hiểu vì sao passkey đồng bộ có thể phù hợp AAL2 nhưng không đáp ứng yêu cầu **khóa không xuất được** của AAL3 theo NIST SP 800-63B-4, và xây chính sách thiết bị/khôi phục phù hợp.

## 1. Trước hết: một passkey thực sự gồm những gì?

Mỗi passkey là một **credential** được đăng ký với một **Relying Party (RP)** cụ thể, chẳng hạn một dịch vụ web. Trong quá trình đăng ký, authenticator tạo hoặc quản lý một cặp khóa dành cho RP:

- **Khóa riêng (*private key*):** được authenticator bảo vệ và sử dụng để ký; không được gửi trong phản hồi WebAuthn đến RP.
- **Khóa công khai (*public key*):** được RP lưu cùng **credential ID** và metadata cần cho việc xác minh.
- **RP ID:** ràng buộc credential với miền/phạm vi RP theo WebAuthn. Dịch vụ giả ở miền khác không thể tùy ý xin một chữ ký hợp lệ cho RP ID thật.
- **Challenge:** giá trị ngẫu nhiên, có thời hạn, được RP dùng để chống phát lại (*replay*).
- **UP/UV:** các dấu hiệu người dùng có hiện diện (*User Presence*) và đã được xác minh cục bộ (*User Verification*), tùy cơ chế và chính sách.
- **BE/BS:** các cờ mô tả credential có thể được sao lưu và hiện có được sao lưu hay không.

Một **passkey không phải ảnh vân tay hoặc mẫu khuôn mặt**. PIN, mật mã thiết bị hoặc sinh trắc có thể được authenticator sử dụng **cục bộ** để mở quyền sử dụng khóa riêng; RP nhận bằng chứng mật mã cùng cờ trạng thái, không nhận dữ liệu sinh trắc thô theo giao thức WebAuthn thông thường.

### Passkey và MFA

Một authenticator sử dụng **khóa riêng (possession)** kết hợp **PIN hoặc xác minh sinh trắc cục bộ (activation factor)** có thể hoạt động như **authenticator đa yếu tố**. Nhưng không thể kết luận “mọi lần dùng passkey đều là MFA” nếu chưa kiểm tra loại authenticator, yêu cầu `userVerification` và kết quả `UV`.

Passkey còn có thể được dùng như yếu tố thứ hai bên cạnh mật khẩu, hoặc làm phương thức **đăng nhập không mật khẩu**. Đây là hai cách tích hợp khác nhau; đừng đồng nhất “passwordless” với “không cần kiểm tra mức xác thực”.

## 2. So sánh hai loại passkey

| Tiêu chí | Passkey đồng bộ | Passkey gắn với thiết bị |
| --- | --- | --- |
| **Bản chất** | Credential có thể được sao lưu/sao chép sang authenticator khác theo cơ chế được hỗ trợ. | Credential không cho sao chép khóa riêng sang authenticator khác theo thiết kế. |
| **Khả năng xuất khóa** | **Có thể xuất/sao chép** trong ranh giới dịch vụ đồng bộ; không có nghĩa khóa được hiển thị cho người dùng. | **Không xuất được** là mục tiêu bảo vệ; cần đánh giá cơ chế phần cứng/chính sách để có mức bảo đảm cao. |
| **Cách sử dụng nhiều thiết bị** | Có thể xuất hiện trên nhiều thiết bị đã được quyền truy cập kho đồng bộ. | Một authenticator có thể phục vụ đăng nhập trên nhiều máy, nhưng khóa vẫn ở authenticator đó; có thể đăng ký thêm khóa riêng trên thiết bị khác. |
| **Khôi phục sau mất thiết bị** | Có thể phục hồi khóa từ kho đồng bộ, nếu quyền truy cập và cơ chế recovery còn hoạt động. | Cần authenticator dự phòng đã đăng ký hoặc quy trình khôi phục tài khoản; khóa mất không tự tái tạo được. |
| **Bên cần tin cậy thêm** | Nhà cung cấp đồng bộ, bảo vệ tài khoản cloud, chính sách mã hóa, đồng bộ và khôi phục. | Nhà sản xuất authenticator, cách bảo vệ khóa trên thiết bị, quy trình đăng ký/thay thế. |
| **Bảo vệ chống phishing** | Có khi thực hiện đúng WebAuthn và kiểm RP ID/origin/challenge. | Tương tự; không tự mạnh hơn ở điểm chống phishing chỉ vì không đồng bộ. |
| **WebAuthn `BE`** | Thường `1` — credential đủ điều kiện sao lưu (*multi-device*). | `0` — credential thuộc loại *single-device*. |
| **WebAuthn `BS`** | `0` hoặc `1` tùy trạng thái sao lưu được authenticator báo. | `0`; tổ hợp `BE=0, BS=1` không hợp lệ. |
| **Rủi ro nổi bật** | Tài khoản đồng bộ, recovery và các thiết bị được đồng bộ trở thành bề mặt tấn công. | Mất/hỏng thiết bị, lỗi recovery, người dùng chỉ có một authenticator. |
| **Trường hợp phù hợp** | Dịch vụ đại chúng, nhiều thiết bị cá nhân, ưu tiên giảm khóa tài khoản khi mất máy. | Môi trường quản trị, thiết bị do tổ chức quản lý hoặc chính sách yêu cầu khóa không xuất được. |

**Lưu ý về thuật ngữ:** *Syncable* nói về **khả năng** đồng bộ, không khẳng định credential **đang** nằm trong cloud. Theo WebAuthn, cách chính xác hơn để đọc thuộc tính credential là *multi-device* (backup eligible) và *single-device* (không backup eligible). Một passkey có `BE=1, BS=0` vẫn thuộc loại multi-device dù chưa được báo là đã sao lưu.

## 3. Ba điều thường bị nhầm với “gắn với thiết bị”

**1. Authenticator nằm trong thiết bị (*platform authenticator*)** không đồng nghĩa với **device-bound passkey**. Điện thoại hoặc laptop có thể tạo một passkey dùng được qua đồng bộ. Ngược lại, platform authenticator cũng có thể tạo credential không xuất được nếu nền tảng hỗ trợ và chính sách yêu cầu.

**2. Khóa bảo mật di động (*roaming/cross-platform authenticator*)** không đồng nghĩa với passkey đồng bộ. Một khóa FIDO vật lý có thể cắm vào nhiều laptop để đăng nhập, nhưng **chính khóa riêng vẫn nằm trong cùng khóa vật lý**. Đây có thể là device-bound credential.

**3. Đăng nhập trên laptop bằng passkey ở điện thoại qua QR/cross-device authentication** không nhất thiết là đồng bộ passkey sang laptop. Điện thoại có thể giữ khóa và ký challenge, còn laptop chỉ chuyển yêu cầu qua giao thức được bảo vệ. Nếu chưa có bằng chứng khóa được sao chép, không được kết luận laptop hiện lưu passkey.

```mermaid
flowchart LR
    subgraph SYNC["Passkey đồng bộ"]
      D1["Điện thoại A<br/>bản sao credential"] --> VAULT["Kho đồng bộ / sync fabric<br/>dữ liệu khóa được bảo vệ"]
      VAULT --> D2["Laptop B<br/>bản sao credential"]
      VAULT --> D3["Điện thoại C<br/>bản sao credential"]
    end
    subgraph BOUND["Passkey gắn với thiết bị"]
      K["Khóa FIDO / phần cứng giữ khóa riêng"]
      PC1["Máy tính 1"] --> K
      PC2["Máy tính 2"] --> K
      PC3["Máy tính 3"] --> K
    end
    RP["Relying Party<br/>lưu khóa công khai"]
    D1 -. "WebAuthn assertion" .-> RP
    D2 -. "WebAuthn assertion" .-> RP
    K -. "WebAuthn assertion" .-> RP
```

Trong cả hai mô hình, RP **không cần biết hoặc giữ khóa riêng**. Khác biệt là số authenticator được phép sử dụng **cùng credential** và đường mà khóa riêng có thể được chuyển tới.

## 4. Vì sao WebAuthn cung cấp cờ `BE` và `BS`?

WebAuthn Level 3 định nghĩa hai bit trong `authenticatorData.flags`:

- **`BE` (*Backup Eligibility*):** credential **có khả năng** được sao lưu/sao chép sang authenticator khác hay không. Giá trị được xác định khi tạo credential và **không được đổi** trong vòng đời credential.
- **`BS` (*Backup State*):** credential **hiện được báo là đã sao lưu** hay chưa. Giá trị có thể thay đổi theo trạng thái sao lưu và phải hợp lệ với `BE`.

| `BE` | `BS` | Cách diễn giải |
| :---: | :---: | --- |
| `0` | `0` | **Single-device credential:** không được sao lưu theo mô hình credential này. |
| `0` | `1` | **Không hợp lệ** theo WebAuthn; verifier phải phát hiện và xử lý như lỗi xác minh. |
| `1` | `0` | **Multi-device credential**, nhưng hiện **chưa được báo đã sao lưu**. |
| `1` | `1` | **Multi-device credential**, hiện **được báo đã sao lưu**. |

### Cách dùng các cờ một cách chính xác

1. **Khi đăng ký:** RP kiểm tra cờ hợp lệ và ghi `BE`, `BS` cùng credential record.
2. **Khi đăng nhập:** RP kiểm tra lại cờ trong **authenticator data được chữ ký bảo vệ** theo yêu cầu WebAuthn.
3. **`BE` phải nhất quán:** với cùng credential, không chấp nhận việc từ `0` đổi thành `1` hoặc ngược lại mà không có quy trình riêng theo chuẩn.
4. **`BS` có thể đổi:** dùng để cập nhật thông tin phục hồi và trải nghiệm người dùng, nhưng không thay thế việc xác minh chữ ký hoặc policy.
5. **Nếu `BS` chuyển `1 → 0`:** có thể là vấn đề với kho đồng bộ hoặc người dùng tắt sao lưu; xem xét nhắc thêm authenticator dự phòng.
6. **Nếu `BE=0`:** người dùng có nguy cơ mất quyền truy cập khi thiết bị duy nhất hỏng; thiết kế phương thức dự phòng.

**Không suy diễn quá mức:** `BS=1` không chứng minh có bao nhiêu bản sao khóa, bản sao nằm ở quốc gia nào, nhà cung cấp đã triển khai mã hóa ra sao hoặc thiết bị đích có đủ kiểm soát bảo mật hay không. Các cờ là **thông tin trạng thái do authenticator báo theo giao thức**, không phải chứng chỉ kiểm toán của nhà cung cấp cloud.

### Còn `UP`, `UV` và `signCount`?

- **`UP` (*User Presence*):** thể hiện phép kiểm hiện diện người dùng; không tự chứng minh một yếu tố thứ hai.
- **`UV` (*User Verification*):** thể hiện authenticator đã thực hiện xác minh người dùng. Nếu chính sách yêu cầu xác minh cục bộ để đáp ứng MFA, verifier cần **yêu cầu và kiểm tra `UV`**, không chỉ nhìn màn hình đăng nhập có biểu tượng khuôn mặt.
- **`signCount`:** bộ đếm chữ ký có thể hỗ trợ phát hiện clone trong một số authenticator. Với passkey đồng bộ, một credential có thể hiện diện ở nhiều thiết bị và bộ đếm có thể bằng 0 hoặc không tăng theo cách đơn giản. **Đừng dùng `signCount` không tăng làm bằng chứng chắc chắn bị tấn công**; WebAuthn coi đây là một tín hiệu cần đánh giá theo rủi ro và loại authenticator.

## 5. Luồng đăng ký passkey và chọn loại credential

Đối với RP, luồng tạo passkey thường dựa trên **WebAuthn registration**.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Trình duyệt / Client
    participant RP as Relying Party
    participant A as Authenticator
    U->>C: Yêu cầu thêm passkey
    C->>RP: Bắt đầu đăng ký trong phiên hợp lệ
    RP->>RP: Xác thực lại/step-up nếu cần
    RP-->>C: Challenge, RP ID, user, policy
    C->>A: WebAuthn create()
    A->>A: Tạo credential và bảo vệ khóa riêng
    A-->>C: Khóa công khai, credential ID, authData, attestation data
    C->>RP: Gửi phản hồi đăng ký
    RP->>RP: Kiểm challenge/origin/RP ID, flags, policy, attestation khi cần
    RP->>RP: Lưu khóa công khai + credential ID + BE/BS
    RP-->>C: Đăng ký thành công
```

### RP có thể yêu cầu “chỉ device-bound” không?

WebAuthn cho phép RP lựa chọn loại authenticator và các yêu cầu như `userVerification`, `residentKey` hoặc `authenticatorAttachment`, nhưng **các gợi ý này không phải công tắc bảo đảm passkey sẽ không được đồng bộ**.

Nếu chính sách doanh nghiệp yêu cầu thiết bị/khóa không xuất được, RP cần:

- Định nghĩa rõ credential được chấp nhận và mức bảo đảm cần đạt.
- Kiểm tra `BE=0` cùng những bằng chứng và chính sách bổ sung thích hợp.
- Khi yêu cầu tin cậy vào model authenticator, xác minh **attestation** và chuỗi tin cậy theo chính sách; không coi mọi `AAGUID` hoặc tên thiết bị là bằng chứng đủ.
- Quản lý vòng đời thiết bị và việc cấp phát authenticator theo quyền tổ chức.
- Kiểm chứng yêu cầu **khóa không xuất được và bảo vệ phần cứng** với sản phẩm/tiêu chuẩn áp dụng.

**`BE=0` không tự chứng nhận toàn bộ yêu cầu AAL3** hoặc bảo đảm phần cứng không thể bị khai thác. Cần xem cả cryptographic assurance, user verification, phishing resistance, attestation/validation và quy trình vận hành.

### Tránh enrollment bypass

Nếu một kẻ chỉ biết mật khẩu có thể tự thêm passkey của họ vào tài khoản mà không cần step-up hoặc kiểm soát recovery, thì dù passkey mới rất mạnh, **quy trình enrollment đã trở thành đường chiếm tài khoản**.

Hành động thêm, xóa hoặc thay passkey cần được xác thực lại theo mức rủi ro, có thông báo tin cậy, giới hạn thử và audit. Không cấp quyền quản trị chỉ vì người dùng đã đăng ký thành công một passkey.

## 6. Luồng đăng nhập: hai loại passkey hoạt động giống nhau ở RP

Dù passkey được đồng bộ hay gắn với thiết bị, **luồng xác minh WebAuthn** ở RP có những bước cốt lõi giống nhau:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client / Browser
    participant RP as Relying Party
    participant A as Authenticator
    U->>C: Chọn đăng nhập bằng passkey
    C->>RP: Yêu cầu authentication options
    RP-->>C: Challenge và chính sách xác minh
    C->>A: WebAuthn get() cho RP ID
    A->>A: Kiểm tra UP/UV và sử dụng khóa riêng
    A-->>C: Assertion có chữ ký
    C->>RP: Gửi assertion + credential ID
    RP->>RP: Kiểm challenge, origin, RP ID hash, chữ ký, UP/UV
    RP->>RP: Kiểm BE/BS, policy, trạng thái credential, replay
    RP-->>C: Tạo phiên theo quyền và mức xác thực được chấp nhận
```

Verifier **không hỏi** “khóa riêng có ở laptop hay điện thoại?” để kiểm chữ ký. Nó dùng **khóa công khai của credential** và những ràng buộc WebAuthn. Nếu passkey đã được đồng bộ qua nhiều thiết bị, nhiều bản sao khóa hợp lệ có thể tạo assertion phù hợp với **cùng credential ID**.

### Ví dụ minh họa

- **Tình huống A — Synced:** người dùng đăng ký passkey trên điện thoại, sau đó thiết bị khác truy cập được kho passkey đồng bộ; người dùng có thể đăng nhập từ thiết bị thứ hai với **cùng credential**, nếu nhà cung cấp và chính sách cho phép.
- **Tình huống B — Device-bound:** người dùng tạo passkey trên một khóa bảo mật vật lý. Dùng khóa đó trên máy tính ở văn phòng hoặc ở nhà không làm khóa riêng được đồng bộ lên các máy tính ấy.
- **Tình huống C — Cross-device:** người dùng mở website trên laptop, dùng điện thoại để hoàn thành WebAuthn qua một kết nối chuyển giao được bảo vệ. Điện thoại ký challenge; laptop **không nhất thiết** nhận bản sao khóa.

Trong cả ba trường hợp, tên tài khoản, chữ ký, RP ID/origin, challenge, trạng thái credential và chính sách MFA vẫn phải được kiểm tra đúng.

## 7. Kho đồng bộ (*sync fabric*) và mô hình tin cậy

Một passkey đồng bộ có thể được nhân bản sang thiết bị khác thông qua dịch vụ được người dùng cho phép. Ví dụ quy trình khái niệm:

```mermaid
flowchart TD
    A["Thiết bị A tạo passkey"] --> B["Khóa được bảo vệ trong hệ sinh thái authenticator"]
    B --> C["Mã hóa/bảo vệ vật liệu khóa cho đồng bộ"]
    C --> D["Sync fabric hoặc dịch vụ sao lưu"]
    D --> E["Thiết bị B xác thực quyền truy cập kho"]
    E --> F["Thiết bị B khôi phục passkey theo chính sách"]
    F --> G["Sử dụng khóa cục bộ để ký WebAuthn challenge"]
    G --> H["RP kiểm chữ ký qua khóa công khai đã lưu"]
```

**Đồng bộ không có nghĩa server RP được nhận khóa riêng.** Nếu nhà cung cấp thực hiện cơ chế bảo vệ đúng, khóa riêng được sao lưu/đồng bộ trong hệ sinh thái authenticator và vẫn được sử dụng tại thiết bị người dùng khi tạo chữ ký. **Nhưng** mức bảo vệ phụ thuộc thiết kế của sync fabric, không chỉ tên “passkey”.

### Cần đánh giá gì ở nhà cung cấp đồng bộ?

| Lớp | Câu hỏi quản trị |
| --- | --- |
| **Mã hóa khóa lúc sao lưu** | Vật liệu khóa được mã hóa như thế nào trước/trong khi lưu? Ai có thể giải mã? |
| **Tài khoản kho đồng bộ** | Đăng nhập vào tài khoản đồng bộ có yêu cầu MFA tương xứng không? |
| **Thêm thiết bị mới** | Thiết bị mới được duyệt/trust ra sao? Có bằng chứng từ thiết bị đã tin cậy không? |
| **Khôi phục tài khoản cloud** | Có thể reset và lấy lại passkey bằng quy trình quá yếu không? |
| **Quản lý thiết bị/đối tượng** | Người dùng hoặc tổ chức có thể xem, thu hồi những thiết bị nhận bản sao khóa không? |
| **Bảo vệ khóa ở thiết bị nhận** | Khóa có được bảo vệ bằng secure storage, PIN/sinh trắc và cơ chế chống trích xuất phù hợp không? |
| **Chuyển/sao lưu qua hệ sinh thái khác** | Có tính năng chia sẻ, xuất/nhập hoặc chuyển credential không? Nếu có, chính sách xử lý thế nào? |
| **Khả năng quan sát** | RP thực sự quan sát được gì qua WebAuthn, và phải dựa vào nguồn tin cậy nào khác? |

**Không mặc định mọi sync fabric đều mã hóa đầu cuối giống nhau.** Tiêu chuẩn NIST yêu cầu các bảo vệ cụ thể cho **syncable authenticators** khi dùng trong phạm vi áp dụng. Khi đánh giá sản phẩm, phải xem cam kết kỹ thuật và mô hình khôi phục của chính nhà cung cấp, không suy luận chỉ từ thương hiệu hoặc một nút “Sync enabled”.

### Nguy cơ tập trung

Đồng bộ mang lại thuận tiện nhưng **tài khoản quản lý kho đồng bộ** trở thành một tài sản bảo mật quan trọng: nếu attacker chiếm được quyền thêm thiết bị hoặc vượt quy trình recovery của kho, họ có thể tiếp cận passkey trong phạm vi cơ chế đồng bộ cho phép. Do đó, **bảo vệ tài khoản cloud và quy trình phục hồi** là một phần của mô hình đe dọa passkey, không phải phần phụ.

## 8. AAL2 và AAL3 theo NIST SP 800-63B-4

**Authenticator Assurance Level (AAL)** nói về mức bảo đảm của toàn bộ quy trình xác thực theo yêu cầu tiêu chuẩn, không phải một huy hiệu tự động gắn với từ “passkey”.

| Chủ đề | AAL2 | AAL3 |
| --- | --- | --- |
| **Mức bảo đảm** | Bảo đảm cao hơn AAL1, yêu cầu xác thực đa yếu tố theo các lựa chọn được phép. | Yêu cầu bảo đảm rất cao, có kiểm soát bổ sung về authenticator và phiên. |
| **Khóa xác thực có thể xuất** | Có thể được chấp nhận nếu đáp ứng tất cả yêu cầu liên quan. | **Không được**; cần khóa riêng không xuất được ở authenticator mật mã phù hợp. |
| **Passkey đồng bộ** | **Có thể** đáp ứng AAL2 khi thỏa yêu cầu về authenticator, UV/MFA và bảo vệ sync fabric. | **Không đáp ứng** vì cơ chế đồng bộ cần khả năng xuất/sao chép khóa. |
| **Passkey gắn với thiết bị** | Có thể đáp ứng nếu những điều kiện AAL2 được thỏa. | **Có thể là thành phần phù hợp**, nhưng còn phải thỏa điều kiện AAL3 về bảo vệ khóa phần cứng, phishing resistance và các yêu cầu khác. |
| **Phishing resistance** | Được khuyến nghị và phải có lựa chọn đáp ứng theo yêu cầu của NIST. | **Bắt buộc**. |

Theo NIST, khóa được quản lý bằng **syncable authenticator vốn có khả năng xuất**; do đó NIST cho phép xem xét ở AAL2 nếu thỏa các điều kiện, **không được dùng để đạt AAL3**. Với AAL3, **khóa không xuất được** phải được giữ trong môi trường bảo vệ phù hợp, kết hợp các yêu cầu về intent, cryptography, session, validation và quy trình vận hành.

**Một passkey device-bound không tự là AAL3.** Ví dụ khóa chỉ hoạt động trên một phần mềm không có bảo vệ khóa phần cứng tương ứng, hoặc RP không kiểm tra đúng `UV`/challenge, không thể tự tuyên bố đạt AAL3. Đối với chính sách doanh nghiệp, mức bảo đảm phải được đánh giá trên **toàn bộ thiết kế và sản phẩm cụ thể**.

## 9. Mất thiết bị, khôi phục và thu hồi passkey

### Synced passkey: phục hồi thuận tiện nhưng phải bảo vệ kho đồng bộ

Khi mất điện thoại A, người dùng có thể dùng thiết bị B đã đồng bộ hoặc phục hồi passkey qua nhà cung cấp. Điều đó chỉ an toàn khi:

1. Việc truy cập kho đồng bộ và thêm thiết bị mới được **xác thực đủ mạnh**.
2. Recovery không chỉ dựa vào một thông tin dễ chiếm như số điện thoại/email đơn lẻ cho tài khoản rủi ro cao.
3. Thiết bị mới áp dụng **khóa màn hình/PIN/sinh trắc và chính sách bảo vệ passkey** phù hợp.
4. Có quy trình xác minh danh tính, cảnh báo và kiểm toán khi **thêm hoặc thay thiết bị**.
5. Người dùng biết cách **thu hồi quyền truy cập các thiết bị thất lạc** trong hệ sinh thái đồng bộ.

**Thu hồi một thiết bị khỏi tài khoản đồng bộ không nhất thiết vô hiệu hóa ngay mọi bản sao khóa đã từng tồn tại trên thiết bị đó**, tùy kiến trúc nhà cung cấp. Nếu nghi credential đã bị lộ hoặc sử dụng trái phép, RP cần **thu hồi credential passkey tại tài khoản RP** và hướng dẫn đăng ký credential mới theo chính sách.

### Device-bound passkey: cần dự phòng từ trước

Một khóa vật lý hỏng hoặc điện thoại có credential không xuất được bị mất có thể làm người dùng không còn cách tạo chữ ký cho credential đó. Vì vậy cần:

- Đăng ký **ít nhất một authenticator dự phòng** khi chính sách và khả năng của người dùng cho phép.
- Bảo quản khóa dự phòng ở vị trí an toàn, tách khỏi thiết bị thường dùng.
- Cung cấp **recovery codes/đường phục hồi** có kiểm soát tương xứng với rủi ro.
- Có quy trình thay/thu hồi credential, không mở một lối tắt “bỏ MFA” chỉ dựa vào mật khẩu đã lộ.
- Với tài khoản tổ chức, có cơ chế cấp lại thiết bị, xác minh chủ tài khoản, phê duyệt hỗ trợ và audit.

### Thu hồi trên RP khác thu hồi trên thiết bị

Nếu người dùng xóa passkey trong trình quản lý passkey, credential đó có thể không còn dùng được trên thiết bị ấy, nhưng **RP có thể vẫn lưu khóa công khai và credential record**. Ngược lại, RP vô hiệu hóa credential sẽ ngăn server chấp nhận assertion mới, **kể cả khi bản sao khóa vẫn tồn tại trong sync fabric**.

Với người dùng cuối, hai hành động này cần được giải thích rõ trong giao diện: **“Xóa khỏi thiết bị/kho”** và **“Gỡ phương thức đăng nhập khỏi tài khoản”** có thể khác nhau.

## 10. Các rủi ro cần đánh giá theo loại passkey

| Nguy cơ | Passkey đồng bộ | Passkey gắn với thiết bị | Biện pháp |
| --- | --- | --- | --- |
| **Trang web phishing ở domain khác** | WebAuthn giảm rủi ro nếu xác minh RP ID/origin đúng. | Tương tự. | Kiểm challenge, RP ID, origin, chữ ký, TLS và chính sách. |
| **Kho đồng bộ bị chiếm** | Có thể ảnh hưởng đến khóa được lưu/khôi phục qua kho. | Không có cùng bề mặt xuất khóa nếu credential thực sự không xuất được. | MFA mạnh cho sync account, bảo vệ recovery, thiết bị được tin cậy và mã hóa. |
| **Mất/hỏng một thiết bị** | Có cơ hội phục hồi từ bản sao hợp lệ. | Có nguy cơ mất credential nếu không có dự phòng. | Backup authenticators, recovery an toàn, thông báo và revocation. |
| **Malware hoặc kiểm soát thiết bị** | Có thể lợi dụng passkey khả dụng tại thiết bị hoặc phiên đã xác thực. | Tương tự trong phạm vi thiết bị/khóa bị kiểm soát. | Bảo vệ endpoint, yêu cầu local verification, session controls. |
| **Session/token theft** | Passkey không tự bảo vệ phiên sau khi đăng nhập. | Tương tự. | Cookie/token an toàn, reauthentication, phát hiện và thu hồi. |
| **Recovery bị social engineering** | Có thể dẫn tới truy cập kho passkey. | Có thể dẫn tới đăng ký authenticator mới tại RP. | Identity proofing phù hợp, step-up, giới hạn hỗ trợ và audit. |
| **Lạm dụng device attestation/metadata** | Có thể ảnh hưởng riêng tư hoặc gây loại nhầm thiết bị. | Tương tự. | Thu thập tối thiểu, có cơ sở chính sách và tôn trọng user privacy. |
| **Chính sách quá chặt** | Chặn người dùng có nhu cầu đa thiết bị. | Khóa tài khoản khi mất một khóa duy nhất. | Phân nhóm rủi ro, dự phòng, hỗ trợ tiếp cận và recovery. |

**Cả hai kiểu passkey đều không chữa được mọi đường tấn công.** Một passkey được triển khai sai ở RP, quy trình đổi authenticator yếu hoặc session cookie bị đánh cắp vẫn có thể dẫn đến chiếm tài khoản.

## 11. Chọn loại passkey theo nhu cầu, không theo khẩu hiệu

### Dịch vụ cho người dùng phổ thông

Thường ưu tiên **synced passkey** để người dùng có thể đăng nhập trên nhiều thiết bị và giảm nguy cơ mất quyền truy cập khi thay điện thoại. Điều kiện đi kèm là hướng dẫn người dùng **bảo vệ tài khoản đồng bộ**, cài PIN/sinh trắc cục bộ, cấu hình recovery và quản lý thiết bị.

### Nhân sự vận hành và tài khoản đặc quyền

Có thể yêu cầu **device-bound credential**, khóa phần cứng hoặc authenticator được doanh nghiệp cấp phát, cùng attestation và kiểm soát quản trị nếu yêu cầu bảo đảm cao. Tổ chức phải chuẩn bị **khóa dự phòng**, quy trình thay thế và quản lý lifecycle.

### Tổ chức dùng cả thiết bị công ty và BYOD

Có thể áp dụng **chính sách theo nhóm**: người dùng phổ thông được dùng synced passkey đã đáp ứng điều kiện, còn thao tác quản trị hoặc dữ liệu đặc biệt nhạy cảm yêu cầu authenticator có tính chất mạnh hơn. **Không loại bỏ tất cả synced passkey chỉ vì một nhóm tài khoản cần AAL3** nếu hệ thống có thể áp dụng chính sách chi tiết, nhất quán.

### Bảng quyết định thực dụng

| Nhu cầu | Hướng cân nhắc | Điều kiện không được bỏ |
| --- | --- | --- |
| Dễ dùng, khôi phục khi mất điện thoại | Synced passkey | Sync account/recovery được bảo vệ, có UV và chính sách RP đúng. |
| Không muốn khóa xác thực có thể xuất | Device-bound credential | Xác minh loại credential và thuộc tính bảo vệ khóa, không chỉ tên thiết bị. |
| Đạt AAL3 theo NIST | Authenticator khóa **không xuất được** đáp ứng toàn bộ yêu cầu AAL3 | Hardware protection, validation, UV/factor, phishing resistance, session/intent và policy. |
| Đăng nhập nhiều máy nhưng dùng một khóa vật lý | Device-bound roaming authenticator | Không nhầm việc sử dụng khóa trên nhiều máy với đồng bộ khóa. |
| Cần đăng nhập bằng điện thoại từ laptop khác | Cross-device WebAuthn | Ràng buộc giao thức và user verification; không suy ra laptop đã lưu passkey. |

## 12. Ma trận kiểm thử cho RP/verifier

| Trường hợp | Đầu vào/tình huống | Kỳ vọng |
| --- | --- | --- |
| **Synced credential mới** | `BE=1, BS=0` | Đọc đúng là *multi-device chưa báo backup*, không gắn nhãn single-device. |
| **Credential đã sao lưu** | `BE=1, BS=1` | Ghi trạng thái backup theo policy, không bỏ kiểm signature/origin. |
| **Single-device credential** | `BE=0, BS=0` | Đọc đúng loại credential và hướng dẫn phương thức dự phòng khi cần. |
| **Cặp cờ không hợp lệ** | `BE=0, BS=1` | Từ chối/đánh lỗi theo kiểm tra WebAuthn. |
| **Cờ BE thay đổi** | Credential trước đó `BE=0`, assertion sau báo `BE=1` | Không âm thầm cập nhật; xử lý như dữ liệu không nhất quán. |
| **BS thay đổi** | `BE=1` giữ nguyên, `BS=1 → 0` | Cho phép thay đổi hợp lệ; đánh giá thông báo thêm phương thức dự phòng. |
| **Sai origin/RP ID** | Assertion từ website/miền không đúng | Từ chối dù chữ ký khác có vẻ hợp lệ. |
| **Challenge bị dùng lại** | Gửi assertion cho challenge đã tiêu thụ | Từ chối replay. |
| **Sai credential/account binding** | Credential thuộc tài khoản khác | Không được đăng nhập tài khoản mục tiêu. |
| **Thiếu UV** | Chính sách yêu cầu xác minh người dùng, `UV=0` | Từ chối hoặc yêu cầu bước xác thực khác đạt chính sách. |
| **`signCount` bằng 0** | Synced authenticator không duy trì bộ đếm có ý nghĩa | Không coi đây tự động là bằng chứng bị clone; áp dụng xử lý theo chuẩn. |
| **Đăng nhập trên thiết bị được đồng bộ** | Cùng credential hợp lệ từ thiết bị khác | Chấp nhận khi chữ ký/challenge/policy đúng; không chỉ so khớp device name. |
| **Dùng khóa vật lý trên laptop khác** | Cùng roaming authenticator, cùng credential | Hoạt động theo WebAuthn; không đổi credential thành loại synced. |
| **Credential đã bị revoke trên RP** | Assertion hợp lệ từ khóa cũ | Từ chối vì trạng thái credential không active. |
| **Enrollment không đủ quyền** | Kẻ chỉ biết mật khẩu cố thêm authenticator mới | Chặn theo step-up/recovery policy. |
| **Mất thiết bị không có dự phòng** | Người dùng không thể dùng device-bound credential | Recovery an toàn; không cho một lối tắt bỏ xác thực yếu hơn chính sách. |
| **Cloud recovery bất thường** | Thiết bị mới khôi phục synced credential qua sync fabric | Cần đánh giá rủi ro và log/notification phù hợp ở bên có khả năng quan sát; RP không tự biết chắc mọi sự kiện cloud. |

Các bài kiểm thử cần dùng **tài khoản và authenticator thuộc môi trường được cấp quyền**. Nếu cần mô phỏng flags hoặc assertion lỗi, sử dụng công cụ kiểm thử WebAuthn hợp lệ trong lab; không dùng dữ liệu người dùng thật.

## 13. Các ngộ nhận thường gặp

**“Passkey đồng bộ kém an toàn vì không chống phishing.”** Sai. Nếu thực hiện đúng WebAuthn, **cả synced và device-bound** đều được ràng buộc theo RP ID/origin và chống phishing; khác biệt lớn nằm ở **khả năng sao chép khóa và bề mặt tấn công của sync fabric**.

**“Passkey trên điện thoại chắc chắn là gắn với thiết bị.”** Sai. Một platform authenticator có thể cung cấp passkey đồng bộ. Phải xem thuộc tính credential, không suy ra từ hình dạng thiết bị.

**“Khóa USB được dùng trên nhiều laptop nên đó là synced passkey.”** Sai. Cùng một khóa vật lý có thể được cắm nhiều nơi mà private key vẫn nằm trên khóa.

**“`BE=1` có nghĩa passkey chắc chắn đã được đồng bộ.”** Sai. `BE=1, BS=0` cho biết credential có khả năng backup nhưng chưa được báo là đang backup.

**“`BS=1` chứng minh cloud giữ khóa không an toàn.”** Sai. Nó không tự mô tả cách khóa được mã hóa hoặc kiểm soát trong kho.

**“`BE=0` đủ để tuyên bố AAL3.”** Sai. AAL3 còn có yêu cầu phần cứng, khả năng không xuất khóa, mức bảo đảm và toàn bộ quy trình xác thực.

**“Có Face ID thì server sẽ nhận hình ảnh khuôn mặt.”** Sai theo WebAuthn thông thường. Sinh trắc được dùng cục bộ làm cơ chế kích hoạt; server kiểm chữ ký và cờ UV.

**“Xóa passkey trên điện thoại là thu hồi quyền đăng nhập ở website.”** Không chắc. RP và sync provider có trạng thái riêng; cần thu hồi credential ở tài khoản RP khi cần ngăn tiếp tục sử dụng.

**“Dùng passkey thì không thể bị chiếm tài khoản.”** Sai. Chiếm session, endpoint malware, recovery yếu hoặc enrollment không bảo vệ vẫn là các đường tấn công.

## 14. Checklist đánh giá và triển khai

- [ ] Phân biệt được **credential multi-device có khả năng backup** và **credential single-device không backup**.
- [ ] Biết synced passkey cần đánh giá **sync fabric, tài khoản cloud và recovery**, không chỉ xác minh RP.
- [ ] Hiểu **platform vs roaming authenticator** khác với **synced vs device-bound credential**.
- [ ] Không nhầm **cross-device authentication** qua điện thoại với việc nhân bản khóa sang laptop.
- [ ] Khi đăng ký, RP xác minh challenge, origin, RP ID, credential public key, policy và attestation khi áp dụng.
- [ ] Khi đăng nhập, RP xác minh chữ ký, challenge, RP ID hash, origin, `UP`/`UV` và credential/account binding.
- [ ] Kiểm tra `BE/BS` đúng bốn tổ hợp; biết `BE` bất biến và `BS` có thể thay đổi.
- [ ] Không xem `BS` là bằng chứng về số bản sao, nhà cung cấp hoặc chất lượng mã hóa cloud.
- [ ] Không dùng `signCount` đơn lẻ để kết luận thiết bị bị clone.
- [ ] Bảo vệ **việc thêm, xóa và khôi phục passkey** bằng step-up và thông báo phù hợp.
- [ ] Cung cấp authenticator dự phòng/recovery an toàn, đặc biệt với device-bound credential.
- [ ] Khi yêu cầu **AAL3**, kiểm tra toàn bộ điều kiện NIST; không dùng synced credential có khả năng xuất khóa.
- [ ] Không thu dữ liệu sinh trắc thô về RP chỉ để sử dụng WebAuthn.
- [ ] Có cơ chế thu hồi credential tại RP và quản lý thiết bị tại nhà cung cấp đồng bộ.
- [ ] Áp dụng chính sách theo **mức rủi ro của tài khoản**, không mặc định một lựa chọn cho mọi đối tượng.
- [ ] Đã thử mất thiết bị, thay thiết bị, challenge replay, sai origin, UV thiếu, BE/BS sai và recovery bypass.
- [ ] Có log tối thiểu phục vụ audit nhưng không lưu private key, session token, dữ liệu sinh trắc hoặc payload nhạy cảm.

**Kết luận:** Passkey đồng bộ và passkey gắn với thiết bị đều dựa trên **mật mã khóa công khai và WebAuthn**, nhưng có **mô hình vòng đời khóa khác nhau**. Synced passkey ưu tiên khả năng sử dụng nhiều thiết bị và phục hồi; đổi lại, tài khoản và dịch vụ đồng bộ trở thành ranh giới tin cậy cần bảo vệ. Device-bound passkey ưu tiên **khóa không thể sao chép khỏi authenticator**; đổi lại, cần dự phòng và quy trình cấp lại thiết bị nghiêm túc. Quyết định đúng phải dựa trên **thuộc tính credential thực**, yêu cầu UV/BE/BS, mức bảo đảm AAL, sức mạnh recovery và hành động cần bảo vệ — không dựa trên hình ảnh điện thoại, tên hãng hay khẩu hiệu “không mật khẩu”.

### Tài liệu tham khảo tiêu chuẩn

- [W3C WebAuthn Level 3 — Credential Backup State (BE/BS)](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup)
- [W3C WebAuthn Level 3 — Registration and Authentication Ceremony](https://www.w3.org/TR/webauthn-3/)
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/)
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
