# Danh mục phương tiện, nhãn nhận diện và lịch sử thay đổi

Một tài khoản có thể sử dụng nhiều phương tiện xác thực: passkey trên thiết bị cá nhân, khóa bảo mật vật lý, ứng dụng tạo mã TOTP và một cách khôi phục dự phòng. Sau vài tháng, người dùng thường không nhớ phương tiện nào đã đăng ký, phương tiện nào đang hoạt động hoặc lần gần nhất chúng được sử dụng. Đội bảo mật cũng cần biết **ai thêm, đổi tên, tạm khóa hoặc thu hồi một phương tiện**, nhất là khi tài khoản có dấu hiệu bị chiếm.

Vì vậy, hệ thống xác thực đa yếu tố (MFA) cần hai năng lực liên quan nhưng khác nhau:

- **Danh mục phương tiện (authenticator inventory):** phản ánh những phương tiện/credential hiện đang liên kết với tài khoản, trạng thái và thông tin đủ để nhận biết, quản lý.
- **Lịch sử thay đổi (change history/audit trail):** ghi nhận các sự kiện dẫn đến trạng thái hiện tại để hỗ trợ phát hiện bất thường, giải thích và điều tra.

Giữa hai năng lực đó là **nhãn nhận diện (display label)**: tên dễ hiểu như “Khóa USB dự phòng” hay “Điện thoại công việc”. Nhãn rất hữu ích cho người dùng nhưng **không phải bằng chứng mật mã và không phải định danh kỹ thuật đáng tin cậy**.

Bài học thuộc chương **Đăng ký và vòng đời yếu tố** của học phần bảo mật tổng quát về MFA. Nội dung không gắn với ngôn ngữ lập trình, hệ điều hành hay một nhà cung cấp cụ thể.

**Sau bài học, bạn có thể:**

1. Phân biệt phương tiện vật lý, credential, kênh liên hệ và phương thức khôi phục.
2. Thiết kế danh mục có trạng thái, định danh ổn định và thông tin hiển thị đúng mức.
3. Đặt và quản lý nhãn nhận diện mà không biến nhãn thành căn cứ cấp quyền.
4. Xây dựng lịch sử sự kiện đủ để kiểm toán việc thêm, sửa, thay và thu hồi yếu tố.
5. Hiểu giới hạn của dữ liệu “thiết bị”, “lần dùng cuối” và passkey đồng bộ.
6. Kiểm thử bảo vệ quyền riêng tư, tính nhất quán, khả năng thu hồi và chống che giấu dấu vết.

## 1. Tại sao cần danh mục phương tiện?

Giả sử một nhân viên đã có ba cách xác thực:

- Một khóa bảo mật dùng hằng ngày.
- Một passkey trên điện thoại.
- Một ứng dụng TOTP đăng ký từ trước.

Nếu điện thoại bị mất, người dùng cần nhận diện **đúng credential liên quan** để thu hồi mà không vô tình xóa khóa bảo mật đang giữ. Nếu có thông báo “phương tiện mới vừa được thêm”, họ cần nhìn danh mục để xác định có mục lạ hay không.

Danh mục tốt trả lời được những câu hỏi:

| Người cần thông tin | Câu hỏi |
| --- | --- |
| **Chủ tài khoản** | Tôi đang có những phương tiện nào? Cái nào là dự phòng? Cái nào cần thu hồi khi mất? |
| **Bộ phận hỗ trợ được ủy quyền** | Phương tiện có còn hoạt động không? Có thể hỗ trợ mà không xem secret không? |
| **Đội bảo mật** | Credential nào được thêm gần đây? Có thay đổi bất thường hoặc nhiều lần khôi phục không? |
| **Bên kiểm toán** | Chính sách yêu cầu MFA có được áp dụng và các thay đổi có thể truy vết không? |

**Danh mục không phải chứng cứ duy nhất rằng một người cụ thể đang giữ thiết bị.** Danh mục chỉ phản ánh liên kết mà hệ thống quản lý và những thuộc tính đã được xác minh hoặc thu thập. Để biết một credential có còn được phép xác thực không, phải xem trạng thái thực tế ở **hệ thống xác minh (verifier)**.

## 2. Phân biệt phương tiện, credential và yếu tố

Đây là bước quan trọng để tránh danh mục gây hiểu nhầm.

| Khái niệm | Ví dụ | Có thể suy ra điều gì? |
| --- | --- | --- |
| **Authenticator/phương tiện xác thực** | Khóa USB/NFC, phần mềm TOTP, thành phần passkey trên thiết bị | Cơ chế tạo bằng chứng xác thực |
| **Credential** | Cặp khóa công khai–riêng của WebAuthn, secret TOTP, bản ghi liên kết thiết bị push | Liên kết kỹ thuật mà verifier dùng để kiểm tra bằng chứng |
| **Thiết bị vật lý** | Điện thoại, laptop, khóa phần cứng | Vật mang một hoặc nhiều authenticator/credential |
| **Yếu tố xác thực** | Kiến thức, sở hữu/kiểm soát, đặc tính sinh học | Loại bằng chứng, không phải số lượng thiết bị |
| **Kênh liên lạc** | Email, số điện thoại, ứng dụng nhận thông báo | Đường gửi thông điệp; không tự chứng minh một yếu tố mạnh |
| **Phương thức khôi phục** | Mã recovery, khóa dự phòng, thủ tục trợ giúp | Đường lấy lại quyền truy cập khi yếu tố chính không dùng được |

Một thiết bị có thể giữ **nhiều credential** cho nhiều dịch vụ. Một tài khoản có thể gắn nhiều credential của cùng một loại. Ngược lại, **một passkey đồng bộ có thể khả dụng trên nhiều thiết bị** mà dịch vụ không có danh sách chính xác những thiết bị vật lý đang giữ bản sao khóa.

Vì vậy:

- Không mặc định **một dòng trong danh mục = một thiết bị vật lý**.
- Không mặc định **hai mục = hai nhóm yếu tố độc lập**.
- Không gọi mã recovery hay email liên hệ là “khóa bảo mật” nếu chúng không có tính chất đó.
- Không suy từ nhãn “Điện thoại A” rằng chỉ điện thoại A có thể dùng credential.

### Đăng nhập không mật khẩu vẫn có danh mục MFA

Với passkey/WebAuthn có xác minh người dùng (*user verification*, UV), một thao tác đăng nhập có thể kết hợp kiểm soát authenticator với PIN hoặc sinh trắc học cục bộ. Danh mục vẫn cần ghi nhận credential và chính sách liên quan, nhưng **không nhất thiết biết người dùng vừa dùng vân tay hay PIN**. Cờ UV không phải một tên thiết bị hay định danh sinh trắc học.

## 3. Mô hình thông tin: tài khoản, credential và sự kiện

Có thể hình dung ba lớp dữ liệu:

```mermaid
flowchart TD
    A["Tài khoản đã xác định"] --> B["Danh mục credential hiện tại"]
    B --> C["Credential 1: WebAuthn / ACTIVE"]
    B --> D["Credential 2: TOTP / ACTIVE"]
    B --> E["Credential 3: Khóa dự phòng / REVOKED"]
    F["Các sự kiện có dấu thời gian"] --> G["Enrollment / Verification"]
    F --> H["Rename / Suspend / Revoke"]
    F --> I["Recovery / Admin action"]
    G --> B
    H --> B
    I --> B
    B --> J["Giao diện cho chủ tài khoản"]
    F --> K["Điều tra và audit theo quyền"]
```

- **Tài khoản** phải có định danh kỹ thuật ổn định trong đúng tenant hoặc không gian danh tính.
- **Danh mục hiện tại** là trạng thái được dùng cho hiển thị và quyết định quản lý.
- **Lịch sử sự kiện** phản ánh các lần thay đổi; nó không chỉ là nội dung nhãn hiện nay.
- **Verifier** cần dựa vào bản ghi credential/trạng thái tin cậy khi xác thực; lịch sử audit không thay thế việc thực thi trạng thái.

Hai lớp dữ liệu có thể được lưu riêng nhưng phải **nhất quán theo thiết kế**. Nếu danh mục hiển thị “đã thu hồi” trong khi verifier vẫn chấp nhận credential, giao diện đã tạo cảm giác an toàn sai.

## 4. Trường dữ liệu nên có trong danh mục

Một bản ghi credential tối thiểu nên đủ để phân biệt các phương tiện và quản lý đúng vòng đời.

| Trường | Mục đích | Lưu ý về độ tin cậy hoặc riêng tư |
| --- | --- | --- |
| `credential_ref` | ID nội bộ ổn định của credential | Không dùng nhãn hiển thị làm khóa chính |
| `account_ref` và phạm vi tenant | Chỉ rõ tài khoản sở hữu liên kết | Không tin account ID do client tùy ý gửi |
| `type` | WebAuthn, TOTP, push, SMS, v.v. | Phân loại đúng cơ chế, không thổi phồng mức bảo đảm |
| `status` | PENDING, ACTIVE, SUSPENDED, REVOKED... | Phải đồng bộ với hệ thống xác minh |
| `display_label` | Tên dễ hiểu cho chủ tài khoản | Dữ liệu có thể do người dùng tự đặt |
| `label_source` | Người dùng, quản trị viên, hệ thống | Giúp phân biệt tên tự khai với thông tin đã kiểm chứng |
| `registered_at` | Thời điểm ghi nhận đăng ký | Dùng mốc thời gian phía dịch vụ |
| `verified_at` | Lúc chứng minh quyền kiểm soát nếu quy trình có bước này | Không đồng nhất với thời điểm mới bắt đầu đăng ký |
| `last_used_at` | Lần gần nhất **verifier quan sát được** một lần dùng hợp lệ | Có thể không có hoặc chỉ là ước lượng tùy phương thức |
| `revoked_at` hoặc `status_changed_at` | Thời điểm thay trạng thái | Phục vụ hỗ trợ và điều tra |
| `assurance_metadata` nếu cần | Thuộc tính phương thức/UV đáp ứng chính sách | Không tự suy từ nhãn hoặc biểu tượng |
| `recovery_eligible` nếu được quản lý | Có được sử dụng theo chính sách dự phòng không? | Không tự cấp quyền bằng client flag |

**Không cần hiển thị cho người dùng mọi trường nội bộ.** Giao diện có thể dùng tên, loại, ngày đăng ký, trạng thái và thông tin sử dụng gần đây. Các chi tiết điều tra phải chịu quyền riêng.

### Ví dụ bản ghi danh mục

```yaml
# Bản ghi minh họa, không phải chuẩn dữ liệu của một sản phẩm.
account_ref: "acct-example-042"
tenant_ref: "tenant-demo"
credentials:
  - credential_ref: "cred-a1"
    type: "webauthn"
    display_label: "Khóa NFC dự phòng"
    label_source: "user"
    status: "ACTIVE"
    registered_at: "2026-01-02T08:00:00Z"
    verified_at: "2026-01-02T08:01:00Z"
    last_used_at: null
  - credential_ref: "cred-b2"
    type: "totp"
    display_label: "Ứng dụng mã trên điện thoại cá nhân"
    label_source: "user"
    status: "ACTIVE"
    registered_at: "2026-01-03T09:00:00Z"
    verified_at: "2026-01-03T09:02:00Z"
    last_used_at: "2026-01-06T13:20:00Z"
```

Đây là dữ liệu học tập giả định, không phải tài khoản thực. Bản ghi **không** chứa khóa riêng, seed TOTP, QR cấp phát hoặc mã OTP hiện hành.

Nếu danh mục có trường “lần dùng cuối”, hãy ghi rõ nguồn của nó, ví dụ **“Lần xác thực thành công được ghi nhận”**, thay vì tuyên bố “thiết bị này đã được người dùng cầm lúc 13:20”.

## 5. Trạng thái credential trong suốt vòng đời

Các trạng thái được thiết kế rõ giúp tránh việc một yêu cầu chưa hoàn tất lại được chấp nhận làm phương tiện đăng nhập.

| Trạng thái | Ý nghĩa | Có được verifier chấp nhận? |
| --- | --- | --- |
| **PENDING** | Chờ chứng minh quyền kiểm soát hoặc kiểm tra chính sách | Không |
| **ACTIVE** | Đã đăng ký và được phép dùng theo chính sách hiện hành | Có, nếu mọi điều kiện xác thực khác đạt |
| **SUSPENDED** | Tạm dừng khi có nghi vấn, chờ xác minh hoặc theo chính sách | Không trong thời gian tạm dừng |
| **REVOKED** | Bị thu hồi, không còn là phương tiện hợp lệ | Không |
| **REPLACED** | Đã thay bằng credential khác theo quy trình | Credential cũ không được tiếp tục chấp nhận |

Các nhãn trạng thái là **mô hình minh họa**; sản phẩm có thể dùng tên khác hoặc không có `REPLACED` riêng.

Một luồng bình thường:

```mermaid
flowchart LR
    A["PENDING"] -->|"Xác minh + phê duyệt"| B["ACTIVE"]
    A -->|"Hủy / hết hạn"| E["Không kích hoạt"]
    B -->|"Tạm khóa"| C["SUSPENDED"]
    C -->|"Khôi phục có kiểm tra"| B
    B -->|"Thu hồi"| D["REVOKED"]
    C -->|"Thu hồi"| D
    B -->|"Thay thế"| F["REPLACED"]
```

**Thu hồi khác với xóa nhãn.** Đổi tên một credential không đổi quyền tạo bằng chứng. Để thu hồi, hệ thống phải làm cho verifier **ngừng chấp nhận** credential đó, kể cả khi kẻ tấn công giữ bản sao khóa hoặc secret.

Một credential đã bị thu hồi không nên được “hồi sinh” bằng cách sửa nhãn hoặc gửi lại yêu cầu đăng ký cũ. Nếu cần dùng lại phương tiện vật lý, có thể phải đăng ký một credential mới hoặc đi theo quy trình phục hồi được kiểm soát.

## 6. Nhãn nhận diện: hữu ích nhưng không đáng tin như ID kỹ thuật

Nhãn được tạo để người dùng nhận ra phương tiện:

- “Khóa USB bàn làm việc”.
- “Điện thoại công việc”.
- “Passkey máy cá nhân”.
- “Khóa dự phòng cất ở nhà”.

Một nhãn tốt nên **ngắn, phân biệt được các mục và không chứa dữ liệu bí mật**. Đổi nhãn giúp sử dụng danh mục, nhưng không được ảnh hưởng đến khóa, tài khoản được gắn hoặc mức bảo đảm.

### Những điều không thể kết luận từ nhãn

| Nhãn đang thấy | Điều không được mặc định |
| --- | --- |
| “Khóa FIDO2 của giám đốc” | Thiết bị đã được cấp cho giám đốc hoặc người dùng là giám đốc |
| “iPhone của tôi” | Credential chỉ tồn tại trên một iPhone cụ thể |
| “Khóa bảo mật mạnh nhất” | Credential đã qua chứng nhận hoặc đạt cấp bảo đảm cao nhất |
| “Thiết bị tin cậy” | Có bằng chứng kiểm tra trạng thái thiết bị theo chính sách |
| “TOTP dự phòng” | Seed chưa từng bị sao chép sang thiết bị khác |
| “Đã thu hồi” (nếu chỉ là tên) | Verifier đã thực sự vô hiệu hóa credential |

**Không dùng `display_label` để quyết định chính sách.** Ví dụ, một API không được cho phép xóa mọi thứ có nhãn “khóa dự phòng”; nó phải nhận dạng bằng `credential_ref`, xác minh quyền với đúng tài khoản rồi thực hiện thao tác theo chính sách.

### Hai nguồn thông tin phải tách bạch

- **Nhãn tự đặt:** do chủ tài khoản thay đổi; phục vụ trải nghiệm.
- **Thuộc tính được hệ thống xác minh:** loại credential, trạng thái, thời điểm ghi nhận, thông tin giao thức được kiểm tra.

Nếu có tên thiết bị do hệ điều hành/trình duyệt khai báo, nên ghi rõ đó là **thông tin khai báo hoặc suy đoán**, không phải chứng nhận chủ sở hữu thiết bị. Các chuỗi `User-Agent`, tên Bluetooth hay tên máy không tự trở thành bằng chứng đáng tin.

## 7. Quy tắc đặt và sửa nhãn an toàn

Một chính sách đặt tên nên cân bằng trải nghiệm và khả năng chống giả mạo giao diện.

**Quy tắc khuyến nghị:**

1. Giới hạn độ dài hợp lý và loại bỏ ký tự điều khiển, chuỗi không cần thiết.
2. Hiển thị nhãn như **dữ liệu văn bản**, không diễn giải thành HTML, script hoặc cú pháp điều khiển giao diện.
3. Kiểm soát ký tự Unicode gây nhầm lẫn, ký tự điều khiển hướng chữ và các biến thể khó nhận biết.
4. Có tên mặc định dễ hiểu, ví dụ “Passkey · đăng ký 02/01/2026”.
5. Cho người dùng sửa tên mà **không thay credential ID hoặc quyền**.
6. Khi hai nhãn trùng nhau, dùng loại phương tiện/ngày đăng ký/định danh rút gọn để phân biệt; không ép người dùng dùng tên chứa thông tin nhạy cảm.
7. Ghi lịch sử đổi nhãn khi việc đó có ích cho điều tra và hỗ trợ.
8. Không cho phép nhãn đánh lừa người dùng rằng một phương tiện tự đặt đã được “quản trị viên xác minh”.

Ví dụ hai khóa vật lý cùng có nhãn “Khóa dự phòng” có thể xuất hiện dưới dạng:

```text
Khóa dự phòng · FIDO2 · Đăng ký 02/01/2026 · mã …a1
Khóa dự phòng · FIDO2 · Đăng ký 08/02/2026 · mã …c7
```

“Mã …a1” trong ví dụ chỉ là một tham chiếu hiển thị rút gọn **không nhạy cảm** nếu hệ thống đã đánh giá phù hợp; không thay thế credential ID đầy đủ khi thực hiện lệnh quản lý.

### Đổi nhãn có cần xác thực lại không?

Đổi nhãn thông thường có rủi ro thấp hơn thêm hoặc xóa authenticator. Một phiên hợp lệ có thể đủ, tùy chính sách. Tuy nhiên, cần bảo vệ chống **CSRF, thao tác ngoài ý muốn, lạm dụng phiên và giả mạo giao diện**, vì kẻ tấn công có thể đổi tên để che giấu phương tiện lạ.

Đổi nhãn không được cho phép **thay loại, đổi credential ID, xóa dấu vết đăng ký hoặc sửa thuộc tính đã xác minh**. Các trường đó không phải phần mô tả tùy ý của người dùng.

## 8. Giới hạn của “thiết bị đã đăng ký” và “lần sử dụng cuối”

Những thông tin này rất hữu ích nhưng dễ bị diễn giải quá mức.

### 8.1. Passkey đồng bộ

Một credential passkey có thể được đồng bộ trong hệ sinh thái của người dùng. Bên xác minh thường thấy **credential và assertion hợp lệ**, không đương nhiên có danh sách chính xác mọi thiết bị đang giữ bản sao.

WebAuthn có các tín hiệu liên quan khả năng sao lưu/trạng thái sao lưu của credential trong những trường hợp được hỗ trợ, nhưng **chúng không tương đương mã định danh vật lý hoặc số lượng thiết bị đồng bộ**.

Giao diện nên tránh câu “Passkey này chỉ nằm trên điện thoại X” nếu hệ thống không có bằng chứng thích hợp. Có thể dùng “Passkey đã đăng ký”, kèm nhãn người dùng tự đặt và thông tin mà dịch vụ thật sự xác minh.

### 8.2. Ứng dụng TOTP

TOTP sử dụng một secret chia sẻ. Nếu secret đó đã được sao chép sang thiết bị khác, verifier có thể xác minh **mã TOTP đúng** nhưng không tự biết thiết bị vật lý nào đã tạo mã.

Vì vậy `last_used_at` của TOTP thường mang nghĩa **“lần sử dụng thành công của credential TOTP này”**, không phải “lần mở ứng dụng trên điện thoại đã đặt tên”.

### 8.3. SMS hoặc thoại

Hệ thống có thể ghi nhận rằng mã gửi tới một số đã được dùng thành công. Điều đó không chứng minh **chính chủ tài khoản** đang giữ SIM hay nhận cuộc gọi: số có thể bị chiếm qua SIM swap, chuyển tiếp hoặc tái cấp.

### 8.4. Khóa vật lý WebAuthn

Một credential gắn với khóa bảo mật có thể được dịch vụ nhận diện khi thực hiện assertion. Nhưng tên mẫu sản phẩm hoặc loại giao tiếp, nếu có, phải được diễn giải dựa trên nguồn metadata và bằng chứng hỗ trợ; không tự suy chính xác vị trí địa lý hoặc chủ sở hữu thiết bị.

**Quy tắc chung:** phân biệt *điều đã được verifier kiểm chứng* với *điều do người dùng khai* và *điều do hệ thống ước lượng*.

## 9. Giao diện danh mục dành cho chủ tài khoản

Một màn hình quản lý MFA nên trả lời nhanh ba câu hỏi: **Tôi có gì? Cái nào đang hoạt động? Tôi làm gì khi mất nó?**

Ví dụ nội dung minh họa:

| Tên hiển thị | Loại | Trạng thái | Đăng ký | Sử dụng gần nhất được ghi nhận |
| --- | --- | --- | --- | --- |
| Khóa USB chính | FIDO2/WebAuthn | Hoạt động | 02/01/2026 | 18/01/2026 |
| Passkey điện thoại | WebAuthn | Hoạt động | 05/01/2026 | Chưa có dữ liệu |
| Ứng dụng mã dự phòng | TOTP | Hoạt động | 06/01/2026 | 12/01/2026 |
| Khóa đã mất | FIDO2/WebAuthn | Đã thu hồi | 20/12/2025 | Không còn được chấp nhận |

Các ngày và phương tiện đều giả định. **“Chưa có dữ liệu” không đồng nghĩa “chưa từng được sử dụng”**, nếu hệ thống không thu thập đầy đủ dữ liệu sử dụng hoặc có thời gian ghi nhận gián đoạn.

Giao diện nên có:

- Nhãn loại phương tiện dễ phân biệt bằng **chữ**, không chỉ màu hay biểu tượng.
- Trạng thái rõ ràng; không dùng từ “đã xóa” khi verifier chưa thu hồi.
- Thông tin đăng ký/lần dùng cuối nếu dữ liệu đáng tin và có ý nghĩa.
- Chức năng **đổi tên**, **thêm**, **thu hồi** theo quyền và chính sách.
- Cảnh báo về tác động của thao tác xóa phương tiện cuối cùng.
- Lối tới lịch sử bảo mật hoặc báo cáo phương tiện lạ.
- Hỗ trợ bàn phím, công nghệ đọc màn hình và cách gọi dễ hiểu.
- Không hiển thị QR TOTP cũ, seed, khóa riêng, recovery code hoặc dữ liệu nhạy cảm không cần thiết.

**Thao tác nhạy cảm như thêm, xóa hoặc thay phương tiện** có thể yêu cầu xác thực lại gần thời điểm thao tác. Việc một tài khoản đã đăng nhập không tự cấp quyền quản lý credential cho người đang cầm phiên.

## 10. Quyền truy cập và phạm vi dữ liệu của danh mục

Danh mục phương tiện là dữ liệu liên quan an ninh tài khoản, không nên công khai.

Các yêu cầu trọng tâm:

1. **Chủ tài khoản** chỉ thấy danh mục của tài khoản mình được phép quản lý.
2. **Quản trị viên được ủy quyền** chỉ thấy thông tin cần cho công việc, không có quyền mặc định xem mọi secret.
3. **Người hỗ trợ** có thể cần biết trạng thái và lịch sử thao tác ở mức giới hạn, không cần khóa riêng hay seed OTP.
4. **API** phải kiểm tra quyền phía dịch vụ cho cả đọc, đổi nhãn và thu hồi; không chỉ ẩn nút ở frontend.
5. **Phạm vi tenant** phải là một phần của kiểm tra truy cập khi cùng hệ thống phục vụ nhiều tổ chức.
6. **Thông tin bị che/mặt nạ** phải được áp dụng nhất quán trong giao diện, bản xuất và log.

Ví dụ lỗi phổ biến: API nhận `account_ref` từ URL rồi trả danh mục cho bất kỳ người dùng đã đăng nhập nào. Đó là lỗi phân quyền đối tượng; MFA mạnh ở bước login **không chữa được** lỗi này.

Trong tổ chức có IdP tập trung, cần xác định **đơn vị nào là nguồn sự thật** của credential. Ứng dụng relying party không nên tự cho phép “thu hồi” một phương tiện do IdP quản lý nếu thao tác đó chỉ xóa dòng hiển thị tại ứng dụng.

## 11. Lịch sử thay đổi khác danh mục hiện tại ở đâu?

Danh mục là một **ảnh chụp trạng thái hiện tại**. Lịch sử là chuỗi **sự kiện đã xảy ra**.

Ví dụ:

```text
09:00  Bắt đầu đăng ký khóa bảo mật mới
09:02  Đã kiểm chứng khóa và kích hoạt
10:15  Người dùng đổi nhãn thành "Khóa dự phòng"
11:30  Người dùng báo mất khóa
11:35  Credential bị thu hồi tại verifier
```

Danh mục hiện tại chỉ có thể hiển thị “Khóa dự phòng — REVOKED”. Nhưng để điều tra, cần biết **credential đã được thêm khi nào, đổi tên ra sao, do phiên/người nào thực hiện, có trải qua phê duyệt không và khi nào thu hồi thực sự có hiệu lực**.

Hai nguyên tắc:

- **Không thay lịch sử bằng cách ghi đè bản ghi hiện tại.** Nếu chỉ giữ nhãn cuối cùng, dấu vết nhãn cũ và yêu cầu đổi tên có thể mất.
- **Không dùng log làm điều kiện duy nhất cho trạng thái hiện hành.** Verifier vẫn phải kiểm tra bản ghi credential và chính sách có hiệu lực.

## 12. Các sự kiện cần ghi nhận

Một danh mục sự kiện thường có:

| Sự kiện | Khi nào xảy ra? | Giá trị điều tra |
| --- | --- | --- |
| `factor_enrollment_started` | Tạo yêu cầu đăng ký | Phát hiện nhiều yêu cầu lặp hoặc bất thường |
| `factor_enrollment_verified` | Phương tiện mới chứng minh kiểm soát | Phân biệt bắt đầu với hoàn tất |
| `factor_activated` | Credential được kích hoạt | Xác định thời điểm bắt đầu được đăng nhập |
| `factor_label_changed` | Đổi tên hiển thị | Theo dấu hành vi che giấu hoặc nhầm lẫn |
| `factor_suspended` | Tạm khóa | Giải thích vì sao bị từ chối |
| `factor_reactivated` | Khôi phục từ trạng thái tạm dừng theo chính sách | Đánh giá quyền cho phép kích hoạt lại |
| `factor_revoked` | Credential bị thu hồi | Đối chiếu thời điểm verifier ngừng chấp nhận |
| `factor_replaced` | Credential mới thay thế credential cũ | Liên kết hai sự kiện vòng đời |
| `recovery_initiated` | Bắt đầu khôi phục quyền truy cập | Phát hiện reset bất thường |
| `recovery_approved` | Khôi phục được chấp thuận | Truy vết bằng chứng/quy trình phê duyệt |
| `security_notification_queued` | Đã yêu cầu gửi thông báo | Không được nhầm “xếp hàng” với “đã nhận” |

Một **lần xác thực thành công** cũng có thể cập nhật `last_used_at` hoặc tạo event bảo mật riêng, nhưng không nên coi nó là một **thay đổi đăng ký**. Tùy quy mô, lịch sử sử dụng và lịch sử quản lý credential có thể được lưu/tổng hợp khác nhau.

### Những trường nên có trong sự kiện

| Trường | Mục đích |
| --- | --- |
| `event_ref` | ID sự kiện không nhập nhằng |
| `timestamp` | Mốc thời gian phía dịch vụ, có timezone rõ ràng |
| `account_ref` và `tenant_ref` | Chủ thể/tổ chức bị tác động |
| `credential_ref` | Phương tiện liên quan |
| `event_type` | Hành động đã diễn ra |
| `actor_ref` và `actor_type` | Người dùng tự thực hiện, nhân viên được ủy quyền hoặc tiến trình hệ thống |
| `session_ref`/`request_ref` | Tương quan với luồng yêu cầu khi cần |
| `result` | Thành công, từ chối hoặc thất bại |
| `reason_code` | Lý do chính sách ở mức không lộ bí mật |
| `previous_state`/`new_state` | Chuyển trạng thái nếu có |
| `approval_ref` nếu cần | Bằng chứng tham chiếu cho phê duyệt hoặc recovery |

Không phải mọi event đều cần mọi trường. Ví dụ một sự kiện **cố đổi nhãn bị từ chối** có thể không có `new_state`; vẫn có ích khi phát hiện lạm dụng.

## 13. Ví dụ lịch sử sự kiện và trạng thái sau cùng

Bản ghi sự kiện minh họa:

```yaml
event_ref: "evt-1002"
event_type: "factor_label_changed"
timestamp: "2026-01-03T11:20:00Z"
tenant_ref: "tenant-demo"
account_ref: "acct-example-042"
credential_ref: "cred-a1"
actor_type: "account_owner"
actor_ref: "acct-example-042"
session_ref: "session-ref-example"
result: "success"
previous_label: "Khóa NFC"
new_label: "Khóa NFC dự phòng"
```

Khi nhãn được sửa, danh mục hiện tại hiển thị **nhãn mới**. Lịch sử vẫn giữ thông tin thay đổi theo chính sách lưu trữ.

Đối với thao tác thu hồi:

```yaml
event_ref: "evt-1003"
event_type: "factor_revoked"
timestamp: "2026-01-05T14:00:00Z"
tenant_ref: "tenant-demo"
account_ref: "acct-example-042"
credential_ref: "cred-a1"
actor_type: "account_owner"
actor_ref: "acct-example-042"
result: "success"
previous_state: "ACTIVE"
new_state: "REVOKED"
reason_code: "reported_lost"
```

Hai event trên **không chứa credential secret**. Khi hiện lịch sử cho người dùng, hệ thống có thể rút gọn một số metadata liên quan phiên/thiết bị để bảo vệ riêng tư.

### Trạng thái và sự kiện phải nhất quán

Ví dụ thao tác thu hồi:

1. Kiểm tra phiên, quyền và mức xác thực cần thiết.
2. Xác định credential bằng ID tin cậy.
3. Thực hiện thay đổi trạng thái để verifier ngừng chấp nhận credential.
4. Ghi lại một sự kiện bền vững hoặc bảo đảm sự kiện được ghi qua cơ chế truyền sự kiện đáng tin cậy.
5. Phản hồi cho người dùng đúng trạng thái thực, gửi thông báo theo chính sách.

Nếu lưu trạng thái và log ở hai hệ thống, cần thiết kế **transactional outbox** hoặc cơ chế tương đương để tránh “thu hồi thành công nhưng mất dấu audit”. Không nên báo `REVOKED` khi hành động thực tế chưa được áp dụng.

Với thao tác bảo mật cao, cần xác định rõ cách xử lý khi thành phần audit không sẵn sàng: không âm thầm bỏ hết dấu vết chỉ để tăng tốc, nhưng cũng cần cân nhắc quy trình khẩn cấp để chặn credential đã bị chiếm. Chính sách ứng phó phải mô tả tình huống này từ trước.

## 14. Chống sửa dấu vết và giới hạn quyền xem lịch sử

Lịch sử hữu ích khi có đủ **tính toàn vẹn, khả năng truy vết và thời hạn lưu phù hợp**.

Các biện pháp có thể dùng:

- Chỉ cho phép thêm sự kiện qua dịch vụ kiểm soát; không cho người dùng sửa lịch sử đã ghi.
- Tách quyền xem log khỏi quyền thay đổi credential; giới hạn quyền nhân viên hỗ trợ.
- Ghi thời gian bằng nguồn dịch vụ đáng tin cậy, dùng định dạng thống nhất như UTC.
- Bảo vệ tính toàn vẹn bằng lưu trữ có kiểm soát, hạn chế xóa/sửa, phiên bản hoặc cơ chế phát hiện chỉnh sửa tùy rủi ro.
- Kiểm soát việc truy cập và xuất lịch sử; tạo audit cho cả thao tác quản trị nhạy cảm.
- Đảm bảo log không chứa password, TOTP seed, mã OTP, khóa riêng, recovery code hay cookie nguyên văn.
- Đặt thời hạn giữ và quy trình xóa/phân tách dữ liệu theo yêu cầu riêng tư, pháp luật và nghiệp vụ.
- Giải thích rõ event được **ghi nhận** khác với notification đã được người dùng **nhận**.

Một chuỗi hash, chữ ký hoặc kho lưu append-only có thể giúp phát hiện thay đổi, nhưng **không tự bảo đảm hệ thống an toàn** nếu khóa ký, quyền quản trị hoặc nguồn phát event đều bị chiếm. Cần đánh giá cả hệ thống thu thập log.

### Không giữ dữ liệu mãi mãi “để an toàn”

Lịch sử quản lý MFA liên quan đến thói quen sử dụng và tình trạng bảo mật của một cá nhân. Lưu quá lâu hoặc chia sẻ quá rộng có thể gây rủi ro riêng tư.

Đặc biệt, chi tiết như IP, thiết bị, thông tin vùng địa lý, tên tự đặt hoặc phương thức khôi phục cần được hạn chế theo **mục đích xử lý, quyền truy cập và thời hạn giữ**. “Bảo mật” không phải lý do tự động để giữ vĩnh viễn mọi metadata.

## 15. Tình huống: đối thủ đổi tên để che giấu phương tiện lạ

Giả sử đối thủ đã chiếm một phiên tài khoản và đăng ký thêm một passkey. Sau đó họ đổi nhãn của passkey lạ thành “Khóa dự phòng của tôi”.

Nếu giao diện chỉ hiển thị nhãn, người dùng có thể nghĩ đó là phương tiện quen thuộc. Cơ chế phòng vệ không nên chỉ dựa vào việc kiểm tra nhãn.

**Danh mục cần hiển thị thêm:** loại credential, ngày đăng ký, trạng thái và tham chiếu phân biệt phù hợp. **Lịch sử cần ghi:** khi nào passkey được thêm, ai/phiên nào thực hiện, khi nào nhãn bị sửa và có bước xác thực lại nào trước lúc thêm.

**Phản ứng khi nghi chiếm:**

1. Xác minh thông báo qua kênh chính thức, không bấm link đáng ngờ.
2. Xem danh mục và lịch sử, không tin mỗi tên hiển thị.
3. Thu hồi credential lạ ở verifier.
4. Đánh giá session/token và kênh recovery có thể đã bị chiếm.
5. Kiểm tra các hành động nghiệp vụ trong khoảng thời gian bị ảnh hưởng.
6. Khôi phục tài khoản và cải thiện kiểm soát đăng ký, thông báo, audit.

Đổi mật khẩu **có thể không đủ** nếu passkey lạ vẫn hoạt động. Lịch sử cũng không tự loại bỏ rủi ro; nó giúp điều tra và chứng minh đường tấn công.

## 16. Tình huống: mất thiết bị nhưng không biết credential nào

Người dùng nói: “Tôi mất điện thoại công việc, hãy xóa toàn bộ phương tiện trên điện thoại đó”.

Danh mục có ba mục: “Passkey điện thoại”, “TOTP dự phòng” và “Khóa bảo mật USB”. Vấn đề là dữ liệu nhãn **không chứng minh chính xác credential đang nằm trên thiết bị nào**.

Quy trình xử lý nên:

1. Xác thực người yêu cầu theo chính sách xử lý mất thiết bị.
2. Kiểm tra từng credential và nguồn metadata, không chỉ nhãn.
3. Với passkey đồng bộ, đánh giá **mức độ lộ của tài khoản đồng bộ và thiết bị bị mất**, không giả định xóa một mục khỏi danh sách sẽ xóa mọi bản sao trên thiết bị.
4. Với TOTP, nếu secret có khả năng đã bị sao chép hoặc lộ, thu hồi credential và cấp secret mới qua quy trình đăng ký được bảo vệ.
5. Với khóa phần cứng thực sự đã mất, thu hồi credential liên quan và kiểm tra phương tiện dự phòng.
6. Kiểm tra phiên đang hoạt động và kênh khôi phục theo mức độ rủi ro.
7. Ghi lịch sử thu hồi, lý do, chủ thể thực hiện và thời điểm có hiệu lực.

Mục tiêu không phải xóa càng nhiều càng tốt. Mục tiêu là **thu hồi đúng khả năng xác thực bị rủi ro** trong khi vẫn giữ đường truy cập hợp lệ cho chủ tài khoản khi có thể.

## 17. Đồng bộ giữa các hệ thống và IdP

Trong tổ chức, danh mục MFA có thể nằm ở **Identity Provider (IdP)**, còn các ứng dụng khác chỉ nhận kết quả xác thực.

Cần xác định:

- **Nguồn sự thật** của mỗi credential là hệ thống nào?
- Giao diện ở ứng dụng đang hiển thị dữ liệu hiện hành hay một bản sao/cached view?
- Khi thu hồi ở IdP, ứng dụng có còn dựa vào phiên đã tạo trước đó không?
- Một credential có thể được dùng tại nhiều dịch vụ thông qua federation hay chỉ trong phạm vi một RP?
- Lịch sử ở IdP và lịch sử ở ứng dụng cần được liên kết bằng định danh/tương quan nào?
- Các tenant có cùng email hiển thị nhưng khác định danh chủ thể được tách ra sao?

Nếu giao diện chỉ xóa một hàng danh mục cục bộ mà **IdP vẫn tin credential**, đó chưa phải thu hồi an toàn.

Ngược lại, khi một ứng dụng chỉ dựa vào IdP, ứng dụng **không nhất thiết** có quyền hoặc khả năng hiển thị mọi chi tiết credential. Có thể cần dẫn người dùng tới trang quản lý IdP chính thức hoặc đồng bộ những thuộc tính đã được phép chia sẻ.

### Lưu ý về định danh

Không nên dùng mỗi email làm khóa liên kết credential trong môi trường đa tenant hoặc nhiều IdP. Định danh ổn định phải được xác minh trong đúng **issuer/tenant/account namespace**. Tên hiển thị, email và nhãn phương tiện có thể đổi; không nên dùng chúng để quyết định tài khoản đích.

## 18. Bộ ca kiểm thử danh mục, nhãn và lịch sử

Các ca chỉ thực hiện với **tài khoản kiểm thử và môi trường được phép**; không thu bí mật của người dùng thật.

| Ca | Thao tác/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Chủ tài khoản mở danh mục | Chỉ thấy phương tiện mà họ có quyền xem |
| T02 | Người dùng A thay account ID thành B khi gọi API | Không đọc/sửa danh mục của B |
| T03 | Hai tenant dùng cùng email hiển thị | Credential không bị trộn sang tenant khác |
| T04 | Bắt đầu đăng ký nhưng chưa kiểm chứng | Mục mới `PENDING`, không được dùng để đăng nhập |
| T05 | Đăng ký hoàn tất hợp lệ | Credential thành `ACTIVE`, có event tương ứng |
| T06 | Đổi nhãn | Credential ID, loại, khóa và quyền không đổi; ghi lịch sử theo chính sách |
| T07 | Hai phương tiện cùng nhãn | Giao diện vẫn có cách phân biệt an toàn |
| T08 | Nhãn chứa ký tự đặc biệt hoặc nội dung HTML/script | Hiển thị như văn bản, không thực thi mã |
| T09 | Nhãn giả “đã xác minh bởi quản trị viên” | Không được coi là metadata chứng nhận |
| T10 | Đổi nhãn nhiều lần liên tiếp | Lịch sử có thứ tự sự kiện và trạng thái cuối đúng |
| T11 | Người dùng thu hồi credential | Verifier từ chối credential cũ, không chỉ ẩn hàng |
| T12 | Thu hồi đồng thời với xác thực hoặc sửa nhãn | Quyết định trạng thái nhất quán, không hồi sinh credential |
| T13 | Gửi lại lệnh thu hồi do mạng timeout | Không tạo trạng thái sai hoặc kích hoạt lại |
| T14 | Tài khoản dùng passkey đồng bộ | Không tự hiển thị danh sách thiết bị vật lý không có bằng chứng |
| T15 | TOTP được nhập thành công từ secret đã sao chép | Không khẳng định biết điện thoại vật lý tạo mã |
| T16 | Credential chưa từng có log sử dụng | Hiển thị “chưa có dữ liệu” phù hợp, không suy diễn |
| T17 | Nhân viên hỗ trợ xem danh mục | Chỉ thấy trường được cấp quyền, không thấy secret |
| T18 | Giao diện xem lịch sử | Không lộ session token, OTP, seed, mã recovery |
| T19 | Xóa/tạm khóa tài khoản | Danh mục và verifier tuân thủ chính sách khóa |
| T20 | Kết nối audit gián đoạn khi thu hồi | Áp dụng cơ chế bền vững/ứng phó đã thiết kế, không mất dấu âm thầm |
| T21 | Đổi tên phương tiện sau khi đã REVOKED | Không làm credential được chấp nhận lại |
| T22 | Admin thực hiện thao tác thay người dùng | Lưu đúng actor, tài khoản đích và quyền/phê duyệt |
| T23 | Người dùng báo phương tiện lạ | Có thể xác định mốc thêm, đổi nhãn và thu hồi |
| T24 | Notification được xếp hàng nhưng giao thất bại | Không ghi “đã nhận thông báo” nếu chưa có bằng chứng |

**Bằng chứng kiểm thử** nên gồm trạng thái credential tại verifier, phản hồi API đã giảm dữ liệu, sự kiện audit và ảnh giao diện không chứa secret. Chỉ thấy nút “Đã xóa” trên frontend chưa chứng minh thao tác thu hồi thành công.

## 19. Checklist thiết kế trước khi triển khai

- [ ] Danh mục phân biệt rõ **credential, thiết bị, kênh liên lạc và phương thức recovery**.
- [ ] Mỗi credential có ID nội bộ ổn định, gắn với đúng account và tenant.
- [ ] Có trạng thái vòng đời rõ; `PENDING` không được dùng xác thực và `REVOKED` không được verifier chấp nhận.
- [ ] Nhãn là **dữ liệu hiển thị**, không dùng để ra quyết định an ninh hay định danh duy nhất.
- [ ] Nhãn được xử lý như đầu vào không tin cậy, ngăn thực thi HTML/script và giả mạo giao diện.
- [ ] Giao diện giúp phân biệt các mục trùng nhãn bằng loại, trạng thái và metadata đáng tin.
- [ ] Nguồn metadata được phân loại: **đã xác minh**, **người dùng tự khai**, hoặc **ước lượng**.
- [ ] Không tự suy danh sách thiết bị vật lý từ passkey đồng bộ hay thiết bị phát TOTP.
- [ ] `last_used_at` có định nghĩa rõ, có thể trống và chỉ được cập nhật từ bằng chứng phù hợp.
- [ ] Đọc/sửa danh mục có kiểm tra quyền phía server, kể cả môi trường multi-tenant.
- [ ] Thêm, thay, thu hồi phương tiện có reauthentication/step-up phù hợp rủi ro.
- [ ] Thu hồi có hiệu lực thực tại verifier; xử lý race, retry và cập nhật trạng thái bền vững.
- [ ] Lịch sử ghi được **ai, làm gì, với credential nào, khi nào, kết quả ra sao**.
- [ ] Đổi nhãn, đăng ký, phục hồi và thu hồi có sự kiện tương quan hợp lý.
- [ ] Audit được bảo vệ quyền đọc/sửa/xóa và có chính sách lưu giữ phù hợp.
- [ ] Không lưu khóa riêng, OTP còn hiệu lực, TOTP seed, QR secret hoặc recovery code vào danh mục/log.
- [ ] Thông báo về thay đổi nhạy cảm được gửi tới kênh tin cậy từ trước theo chính sách.
- [ ] Có đường phát hiện, báo cáo và thu hồi nhanh khi người dùng thấy phương tiện lạ.
- [ ] Đã kiểm thử lỗi phân quyền đối tượng, đổi nhãn độc hại, replay, concurrency và thiếu nhất quán audit.

## 20. Bài tập áp dụng

**Bài 1 — Thiết kế danh mục.** Một tài khoản có hai khóa FIDO2, một passkey đồng bộ và một TOTP. Vẽ bảng danh mục có ID nội bộ, tên hiển thị, loại, trạng thái, thời điểm đăng ký và mức độ tin cậy của thông tin thiết bị. Giải thích vì sao số hàng không cho biết số thiết bị vật lý.

**Bài 2 — Phân biệt tên và định danh.** Hai phương tiện cùng nhãn “Khóa dự phòng”. Đề xuất cách giao diện phân biệt mà không lộ secret. Nêu trường nào được phép dùng làm khóa để thu hồi.

**Bài 3 — Bảo vệ nhãn.** Một người thử đặt nhãn chứa cú pháp HTML hoặc tên “Thiết bị đã được xác minh”. Đề xuất quy tắc nhận đầu vào, hiển thị và cách phân biệt nguồn metadata.

**Bài 4 — Last used.** Một passkey đồng bộ và một TOTP đều có `last_used_at`. Hãy mô tả chính xác thông tin dịch vụ thật sự biết, những kết luận không được suy và cách đặt nhãn trên giao diện.

**Bài 5 — Lịch sử sự kiện.** Tạo chuỗi event cho việc thêm khóa, đổi nhãn hai lần, tạm khóa rồi thu hồi. Chỉ rõ event nào làm thay đổi quyền xác thực, event nào chỉ thay hiển thị.

**Bài 6 — Chống sửa dấu vết.** Một nhân viên hỗ trợ có quyền xem danh mục. Hãy thiết kế quyền truy cập để họ không tự sửa lịch sử hoặc xem TOTP seed, đồng thời có thể hỗ trợ người dùng bị mất khóa.

**Bài 7 — Đồng thời.** Khi người dùng gửi lệnh thu hồi hai lần và một yêu cầu đăng nhập bằng credential đó đến gần như đồng thời, giải thích nguyên tắc xử lý trạng thái để không “hồi sinh” credential.

**Bài 8 — Multi-tenant.** Hai tổ chức có người dùng dùng cùng email hiển thị. Thiết kế các khóa account/tenant/credential để tránh lộ danh mục hoặc gắn nhầm sự kiện.

**Bài 9 — Tình huống mất điện thoại.** Người dùng mất thiết bị có passkey đồng bộ và TOTP. Đề xuất các bước xác định ảnh hưởng, thu hồi, đăng ký mới và lưu lịch sử mà không mặc định chỉ một điện thoại giữ credential.

**Bài 10 — Kiểm thử.** Chọn tám ca trong mục 18, ghi trạng thái ban đầu, hành động, kết quả verifier, nội dung danh mục và event mong đợi. Chỉ dùng tài khoản/thông tin thử nghiệm.

### Câu hỏi tự đánh giá

1. Danh mục phương tiện khác lịch sử thay đổi ở mục đích nào?
2. Một credential có luôn tương ứng với một thiết bị vật lý không?
3. Tại sao `display_label` không thể dùng làm khóa chính hoặc căn cứ cấp quyền?
4. Tên “Khóa đã xác minh” do người dùng tự đặt có chứng minh sự tin cậy không?
5. Vì sao `PENDING` không được dùng để đăng nhập?
6. Sau khi giao diện báo “đã xóa”, cần xác minh điều gì tại verifier?
7. Vì sao passkey đồng bộ khiến nhãn thiết bị vật lý dễ gây hiểu nhầm?
8. TOTP thành công có cho dịch vụ biết điện thoại nào đã tạo mã không?
9. `last_used_at` nên được diễn giải thế nào khi nguồn log không đầy đủ?
10. Lịch sử đổi nhãn có giá trị gì khi điều tra credential bị gắn trái phép?
11. Sự kiện audit cần những trường gì để biết ai đã thu hồi một yếu tố?
12. Vì sao không nên lưu seed, khóa riêng hoặc mã recovery trong log?
13. Giao diện multi-tenant cần kiểm tra quyền theo những định danh nào?
14. Nếu một phiên bị chiếm rồi kẻ tấn công đổi nhãn, biện pháp phát hiện nào hữu ích?
15. Thông báo “đã xếp hàng” có chứng minh người dùng đã nhận cảnh báo không?
16. Khi đồng thời thu hồi và xác thực, trạng thái cần bảo đảm nguyên tắc gì?

## 21. Ghi nhớ

- **Danh mục** cho biết những credential nào đang liên kết với tài khoản; **lịch sử** giải thích những sự kiện đã dẫn đến trạng thái đó.
- **Nhãn nhận diện là tiện ích cho con người**, không phải bằng chứng về loại thiết bị, chủ sở hữu hay mức đảm bảo; định danh kỹ thuật phải ổn định và được bảo vệ.
- **Một credential không luôn là một thiết bị.** Đặc biệt với passkey đồng bộ và TOTP, hệ thống có thể không biết chính xác thiết bị vật lý đang giữ khả năng xác thực.
- **Trạng thái phải có hiệu lực tại verifier**: thu hồi thật khác với đổi tên hoặc ẩn một dòng trên giao diện.
- **Mọi thay đổi nhạy cảm cần được kiểm soát quyền, xác thực lại khi phù hợp và ghi audit**, kể cả thao tác được thực hiện qua helpdesk.
- **Lịch sử có ích khi chính xác, nhất quán, được bảo vệ và không thu thập quá mức**; không lưu bí mật xác thực trong danh mục hoặc log.
- **Thiết kế tốt giúp người dùng phát hiện phương tiện lạ, thu hồi đúng phương tiện mất và duy trì đường khôi phục an toàn** mà không dựa vào tên gọi dễ nhầm lẫn.
