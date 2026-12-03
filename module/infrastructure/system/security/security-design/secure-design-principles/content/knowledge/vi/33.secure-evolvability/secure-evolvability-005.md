# Migration credential an toàn

> **Chương:** Secure evolvability  
> **Bài học:** Migration credential an toàn  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES — vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công khi thay đổi kiến trúc.

## 1. Vì sao di chuyển credential là thay đổi bảo mật có rủi ro cao?

**Credential** là bằng chứng dùng để xác thực một thực thể hoặc chứng minh quyền sử dụng một danh tính. Tùy hệ thống, credential có thể là mật khẩu, khóa bí mật, passkey, khóa bảo mật, yếu tố MFA, chứng chỉ client, khóa API, refresh token hoặc thông tin được hệ thống cấp cho một workload.

**Migration credential** là quá trình chuyển từ cơ chế, định dạng, nhà cung cấp, chính sách hoặc phương thức lưu trữ/xác minh credential hiện tại sang phương thức mới, trong khi duy trì tính đúng đắn về danh tính, quyền truy cập và khả năng vận hành.

Một số ví dụ thường gặp:

- Nâng cấp cơ chế lưu mật khẩu từ hàm băm cũ sang cơ chế băm mật khẩu chuyên dụng với tham số mạnh hơn.
- Cho phép tài khoản đang dùng mật khẩu bổ sung passkey rồi dần nâng mức bảo đảm đăng nhập.
- Chuyển từ OTP qua SMS sang ứng dụng xác thực, khóa bảo mật hoặc passkey theo chính sách.
- Thay khóa API tồn tại lâu bằng credential ngắn hạn, phạm vi hẹp cho ứng dụng và dịch vụ.
- Di chuyển cơ chế xác thực từ hệ thống tự xây sang một nhà cung cấp danh tính, đồng thời giữ đúng liên kết tài khoản và phân quyền.
- Thay chứng chỉ client hoặc khóa ký có hạn sử dụng bằng khóa mới mà không làm gián đoạn các thành phần phụ thuộc.

Điểm khó nằm ở **trạng thái chuyển tiếp**: trong một khoảng thời gian, credential cũ và credential mới có thể cùng tồn tại. Nếu đường cũ yếu hơn nhưng vẫn cho quyền như cũ, kẻ tấn công sẽ tập trung vào đường cũ. Nếu cắt bỏ ngay mà chưa xử lý tài khoản ít hoạt động, người dùng hợp pháp có thể bị khóa.

**Mục tiêu:** thay đổi được cơ chế xác thực mà không đánh mất định danh, làm rộng đặc quyền, rò rỉ bí mật, mở thêm đường đi yếu hoặc bỏ mặc người dùng chưa kịp chuyển đổi.

## 2. Phân biệt các loại credential trước khi thiết kế migration

| Loại | Phía máy chủ cần lưu gì? | Điều cần giữ khi chuyển đổi |
|---|---|---|
| Mật khẩu | Bộ xác minh mật khẩu (password verifier), thường gồm thuật toán, tham số, salt và kết quả băm | Không biết lại mật khẩu gốc từ hash; chỉ đổi verifier khi có bằng chứng đúng |
| Passkey/WebAuthn | Khóa công khai, credential ID, thông tin gắn với tài khoản và policy | Khóa riêng không được chuyển về máy chủ; xác minh RP ID, origin, challenge và cờ theo chính sách |
| TOTP | Bí mật TOTP và metadata bảo vệ | Không tự động sao chép bí mật sang thiết bị mới; thay yếu tố cần chứng minh phù hợp |
| Recovery code | Dẫn xuất an toàn của mã khôi phục, trạng thái đã dùng | Mã dùng một lần, không giữ bản rõ trong log hoặc gửi lại tự động |
| API key | Dẫn xuất/định danh khóa, phạm vi quyền, chủ sở hữu, thời hạn | Không có quyền ngoài mục đích; có khả năng thay thế và thu hồi riêng từng khóa |
| Refresh token | Định danh/giá trị bảo vệ, chuỗi phiên, chính sách xoay vòng | Hạn chế phát lại, biết được phiên nào cần vô hiệu hóa |
| Chứng chỉ client / workload identity | Quan hệ tin cậy với CA, public key, danh tính workload, hạn dùng | Ánh xạ đúng workload, môi trường và phạm vi quyền |
| Phiên đăng nhập | Trạng thái phiên hoặc token với tập claims và thời hạn | Quy tắc giữ/thu hồi phiên khi thay credential không được mơ hồ |

**Credential**, **identity** và **authorization** là ba khái niệm khác nhau. Thay một credential không nên mặc nhiên tạo tài khoản mới, ghép sai hai tài khoản hay thay đổi quyền của người dùng.

Ví dụ, tài khoản `user_id=1729` có thể có mật khẩu cũ, passkey mới và quyền xem hóa đơn. Sau migration, `user_id` vẫn là `1729`; việc thêm passkey không được tự cấp quyền quản trị, và xóa mật khẩu phải có quy trình recovery tương ứng.

## 3. Xác lập bất biến bảo mật và điều kiện thành công

Trước khi chọn giải pháp kỹ thuật, nhóm cần viết rõ những điều **không được thay đổi** trong migration:

1. **Định danh ổn định:** mọi credential phải liên kết đúng thực thể hiện có; không ghép theo tên hiển thị hoặc email chưa xác minh.
2. **Không chuyển bí mật thành dữ liệu có thể đọc:** không xuất mật khẩu, private key hoặc token sống ra báo cáo, hàng đợi, log, sự kiện analytics hay CSV.
3. **Mỗi credential có chủ sở hữu và mục đích:** không dùng credential đăng nhập người dùng cho service-to-service, không dùng khóa của môi trường test cho production.
4. **Không hạ mức xác thực ngoài chính sách:** người dùng đã có MFA mạnh không được tự động quay về SMS hoặc mật khẩu đơn yếu hơn do lỗi chuyển đổi.
5. **Không mở rộng đặc quyền:** token/khóa mới chỉ có scope và quyền thực sự cần; vai trò không phát sinh từ việc di chuyển.
6. **Không kéo dài mãi cơ chế cũ:** giai đoạn cùng tồn tại phải có thời hạn, tiêu chí loại bỏ và người chịu trách nhiệm.
7. **Thu hồi thực sự có hiệu lực:** khi khóa cũ bị thu hồi, mọi đường xác minh liên quan phải ngừng chấp nhận nó theo chính sách nhất quán.
8. **Phục hồi được khi gặp lỗi:** có đường xử lý người dùng hợp pháp bị kẹt nhưng không có bypass không kiểm toán.
9. **Có bằng chứng kiểm chứng:** biết được phiên bản, thời điểm, chính sách và bằng chứng đã dùng mà không phải giữ lại bí mật.
10. **Thất bại an toàn:** không vì hệ thống migration bị lỗi mà tự động chấp nhận credential không xác minh được.

Có thể diễn đạt một yêu cầu kiến trúc:

> Sau khi tài khoản được đánh dấu đã ngừng dùng verifier cũ, **mọi yêu cầu xác thực bằng verifier cũ phải bị từ chối**, kể cả khi dữ liệu cũ vẫn tồn tại trong bộ nhớ đệm hoặc bản sao đọc.

Điều kiện thành công cần đo được: phần trăm thực thể đã chuyển, số lần xác thực còn đi qua đường cũ, tỷ lệ khóa nhầm tài khoản, lỗi xác minh, độ trễ, số ca hỗ trợ và mức độ hoạt động bất thường.

## 4. Vẽ ranh giới tin cậy và xác định tác nhân

Một migration thường vượt qua nhiều ranh giới:

| Ranh giới | Rủi ro | Điều khiển nên có |
|---|---|---|
| Người dùng → trang đăng nhập | Trang giả mạo, nhầm lẫn, credential stuffing | Giao diện nguồn tin cậy, chống lạm dụng, xác thực phía máy chủ |
| Trang đăng nhập → dịch vụ xác thực | Mất tính toàn vẹn tham số, ép thuật toán yếu | Kiểm tra input, cấu hình thuật toán ở máy chủ, không tin `algorithm` do client gửi |
| Dịch vụ xác thực → kho verifier | Đọc/ghi bí mật, race condition khi thay credential | Quyền tối thiểu, mã hóa vận chuyển, truy cập có kiểm soát, cập nhật có điều kiện |
| Dịch vụ xác thực → hệ thống danh tính | Ghép nhầm tài khoản, lỗi ánh xạ nhóm/quyền | ID nội bộ bất biến, cơ chế đối soát và phê duyệt đối với thay đổi nhạy cảm |
| Nhân viên hỗ trợ → luồng recovery | Social engineering, thay MFA trái phép | Quy trình xác minh, phân quyền, ghi nhận/phê duyệt độc lập khi cần |
| Dịch vụ phát hành → dịch vụ xác minh token | Sai phạm vi chấp nhận, tin khóa hết hạn | Quản lý phiên bản khóa, audience, issuer, chữ ký, thời hạn và cache |
| Hệ thống cũ → hệ thống mới | Lộ bí mật trong export/import, dữ liệu lỗi thời | Kênh chuyển bảo vệ, chạy một lần có kiểm soát, kiểm tra nguồn gốc và xử lý xung đột |

### Threat model tối thiểu

Các tác nhân có thể bao gồm người dùng hợp pháp, kẻ tấn công đã biết mật khẩu cũ, người giữ một refresh token bị lộ, một thiết bị đã đăng nhập, một ứng dụng khách chưa nâng cấp, nhân viên vận hành, hoặc service account có đặc quyền quá rộng.

Các đường tấn công đáng xem xét:

- Ép hệ thống dùng lại thuật toán yếu thông qua trường dữ liệu hoặc tham số do client kiểm soát.
- Khai thác một tài khoản được đánh dấu `migrated` nhưng thực tế vẫn có đường đăng nhập legacy.
- Đăng ký passkey dưới danh tính của người khác do ánh xạ sai account ID.
- Dùng đồng thời credential cũ và mới để né phát hiện chiếm đoạt.
- Dùng token cũ chưa bị thu hồi vì cache xác minh chưa được cập nhật.
- Dùng luồng recovery "tạm thời" để bỏ MFA hoặc lấy quyền cao.
- Tìm mật khẩu/API key vô tình được lưu trong log migration hoặc bảng staging.
- Gây từ chối dịch vụ bằng cách kích hoạt hàng loạt luồng nâng cấp khiến người dùng hợp pháp không đăng nhập được.

Threat model phải chỉ rõ **khi nào** đường cũ còn được chấp nhận, **với những tài khoản nào**, **ở đâu** và **ai** có quyền thay đổi chính sách.

## 5. Điều tra hiện trạng và lập hồ sơ migration

Không thể thiết kế migration chỉ bằng cách thay cấu hình thư viện. Phải biết các loại credential đang được dùng, tuổi thọ của chúng và ứng dụng nào phụ thuộc vào chúng.

Lập danh mục theo các trường:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Kiểu credential và phiên bản | Có bao nhiêu định dạng hash, MFA, token, chứng chỉ hiện tồn tại? |
| Owner và định danh | Credential thuộc người dùng, service, workload hay bên thứ ba nào? |
| Nơi xác minh | Có bao nhiêu dịch vụ xác minh? Có bản sao hoặc gateway riêng? |
| Lưu trữ | Verifier ở database, vault, HSM, KMS hay ứng dụng? |
| Quyền truy cập | Credential có quyền gì và có thể giảm scope không? |
| Tuổi thọ | Có hạn dùng, cách thu hồi và vòng đời thay thế hay không? |
| Khả năng hoạt động | Các tài khoản ít đăng nhập, thiết bị ngoại tuyến, client cũ có cập nhật được không? |
| Phục hồi | Người dùng hoặc service có đường thay credential khi không còn bản cũ không? |
| Giám sát | Có phân biệt xác thực bằng cơ chế cũ/mới mà không lộ bí mật không? |
| Ràng buộc | Điều gì là điểm không được gián đoạn, ví dụ luồng thanh toán hoặc quản trị? |

Các nguồn dữ liệu thống kê phải chỉ chứa metadata cần thiết, không thu thập bản rõ của credential chỉ để lập kế hoạch.

Ví dụ: trước khi thay cơ chế băm mật khẩu, cần xác định mật khẩu hiện lưu bằng định dạng nào, dịch vụ nào còn kiểm tra hash cũ, những tài khoản lâu không hoạt động và có thể yêu cầu đặt lại mật khẩu ra sao. Trước khi bỏ khóa API tồn tại lâu, cần biết các job định kỳ chỉ chạy mỗi quý, không chỉ các request hằng ngày.

## 6. Lựa chọn chiến lược chuyển đổi

Có bốn chiến lược thường gặp; một hệ thống thực tế có thể kết hợp chúng.

| Chiến lược | Cách thực hiện | Phù hợp với | Giới hạn |
|---|---|---|---|
| **Nâng cấp khi xác thực thành công** (opportunistic upgrade) | Xác minh credential cũ hợp lệ, rồi tạo verifier mới trong cùng luồng | Di chuyển định dạng password hash | Tài khoản không đăng nhập sẽ còn ở định dạng cũ |
| **Đăng ký yếu tố mới có xác minh** | Người dùng đang có phiên đủ tin cậy xác nhận và đăng ký passkey/MFA mới | Thay phương thức xác thực | Không thể tự động "chuyển" private key sang passkey |
| **Cấp song song, cắt theo hạn** | Cấp credential mới, cho một giai đoạn chuyển tiếp giới hạn, sau đó thu hồi cũ | API key, client certificate, workload identity | Nếu không có ngày cắt, đường cũ trở thành lỗ hổng vĩnh viễn |
| **Bắt buộc thiết lập lại** | Buộc xác minh bằng kênh độc lập hoặc recovery rồi cấp credential mới | Đường cũ không còn tin cậy, tài khoản ít hoạt động, thay định danh | Tăng gián đoạn và chi phí hỗ trợ |

**Nguyên tắc lựa chọn:** chiến lược nào cũng phải chứng minh được rằng credential mới được cấp **cho đúng thực thể**. Từ việc sở hữu một credential yếu không thể tự suy ra người đó đủ điều kiện nhận một credential có khả năng nâng quyền, nhất là khi có dấu hiệu bị chiếm đoạt.

### Không có "chuyển mật khẩu hash" bằng cách giải mã

Nếu máy chủ chỉ lưu hash mật khẩu, không thể khôi phục mật khẩu gốc để tạo hash mới. Cách đúng là:

- Khi người dùng đăng nhập thành công bằng mật khẩu, lấy chính mật khẩu trong **bộ nhớ ngắn hạn của yêu cầu**, tạo verifier theo chính sách mới và thay thế có điều kiện.
- Với người dùng không đăng nhập trong cửa sổ chuyển đổi, dùng quy trình đặt lại mật khẩu hoặc xác minh độc lập phù hợp.
- Nếu cơ chế cũ bị xem là không còn đủ tin cậy, rút ngắn hoặc bỏ đường nâng cấp tự động và yêu cầu recovery có mức bảo đảm cao hơn theo rủi ro.

Không được gửi email yêu cầu người dùng "trả lời kèm mật khẩu" để chuyển đổi.

## 7. Ví dụ 1 — Nâng cấp password verifier một cách an toàn

Giả sử hệ thống đang lưu nhiều định dạng verifier lịch sử và muốn chuẩn hóa sang Argon2id với tham số phù hợp hạ tầng, được rà soát định kỳ. Tên thuật toán và định dạng chỉ do **máy chủ** quyết định.

### Lưu bản ghi có version và tham số

```text
AccountCredential
  account_id           : stable internal identity
  type                 : password
  verifier_format      : approved explicit format/version
  verifier_value       : encoded algorithm + salt + parameters + result
  verifier_version     : monotonically increasing integer
  state                : active | reset_required | disabled
  created_at
  updated_at
```

Định dạng tự mô tả có thể chứa tham số và salt để kiểm tra đúng cách, nhưng phải có **allowlist** phiên bản và không tin bất kỳ chuỗi thuật toán lạ do dữ liệu đầu vào gợi ý. Hash bị hỏng hoặc không nhận diện được cần vào nhánh lỗi an toàn, không thử ngược nhiều thuật toán bằng cách đoán.

### Luồng nâng cấp sau đăng nhập hợp lệ

```mermaid
flowchart TD
    A["Người dùng gửi mật khẩu qua kênh bảo vệ"] --> B["Tải bản ghi verifier và policy phía máy chủ"]
    B --> C{"Định dạng được cho phép?"}
    C -->|Không| X["Từ chối an toàn<br/>Kích hoạt recovery khi phù hợp"]
    C -->|Có| D["Kiểm tra mật khẩu đúng thuật toán"]
    D -->|Không đúng| Y["Từ chối, chống dò và ghi sự kiện"]
    D -->|Đúng| E{"Đã đáp ứng policy mới?"}
    E -->|Có| F["Hoàn tất đánh giá rủi ro và MFA"]
    E -->|Chưa| G["Tạo verifier mới trong bộ nhớ tiến trình"]
    G --> H["CAS update: khớp version cũ"]
    H --> I{"Đã thay thành công?"}
    I -->|Có| F
    I -->|Không| J["Phát hiện cập nhật đồng thời<br/>Nạp lại trạng thái, xử lý theo policy"]
    J --> F
```

Trong sơ đồ, nhánh "nạp lại trạng thái" **không mặc nhiên cấp phiên**: sau khi có thay đổi đồng thời (như đổi mật khẩu hoặc khóa tài khoản), phải kiểm tra lại trạng thái hiện tại và quyết định cho phép hay chặn theo chính sách.

### Pseudocode minh họa

```typescript
type VerifyResult = { ok: false } | { ok: true };

async function verifyAndMaybeUpgrade(
  accountId: string,
  suppliedPassword: string,
): Promise<VerifyResult> {
  // Đây là ví dụ khái niệm; các lớp bảo vệ chống brute force,
  // MFA, quản lý lỗi và cấp phiên nằm ở những thành phần khác.
  const current = await credentialStore.loadPasswordVerifier(accountId);
  if (!current || current.state !== "active") return { ok: false };

  const format = approvedPasswordFormats.get(current.verifierFormat);
  if (!format) return { ok: false };

  const valid = await format.verify(
    current.verifierValue,
    suppliedPassword,
  );
  if (!valid) return { ok: false };

  if (passwordPolicy.needsUpgrade(current)) {
    const replacement = await passwordPolicy.hash(suppliedPassword);
    const updated = await credentialStore.compareAndSwapPasswordVerifier({
      accountId,
      expectedVersion: current.verifierVersion,
      expectedState: "active",
      newFormat: replacement.format,
      newValue: replacement.encoded,
    });

    if (!updated) {
      // Có thay đổi đồng thời: có thể vừa reset mật khẩu/disable tài khoản.
      // Gọi lớp xử lý xung đột; tuyệt đối không ghi đè verifier mới.
      return await handleConcurrentCredentialChange(accountId);
    }
  }

  return { ok: true };
}
```

Giải thích giới hạn của mã:

- `suppliedPassword` chỉ xuất hiện trong yêu cầu xác thực; không ghi log, telemetry, event bus hoặc queue.
- `compareAndSwapPasswordVerifier` phải so sánh version và trạng thái bằng cập nhật nguyên tử; nếu một luồng khác vừa đặt lại mật khẩu, không được ghi đè bằng mật khẩu cũ.
- Hàm minh họa **chưa cấp phiên**. Sau xác minh mật khẩu còn phải kiểm tra MFA, khóa tài khoản, rủi ro, trạng thái hiện thời và chính sách phiên.
- Hàm xử lý xung đột phải xác định lại tính hợp lệ của lần xác thực, không được tự động trả `ok: true`.
- Nếu nâng cấp thất bại do sự cố kho dữ liệu, hệ thống phải áp dụng chính sách rõ ràng: chặn an toàn khi cần hoặc giới hạn khả năng tiếp tục dùng đường cũ trong cửa sổ chuyển tiếp. Không âm thầm bỏ qua lỗi vô thời hạn.
- Triển khai thực tế nên dùng thư viện hash mật khẩu được duy trì, cơ chế kiểm soát tài nguyên và chính sách tham số được kiểm nghiệm trên hạ tầng.

### Tài khoản ít hoạt động

Không thể chỉ dựa vào nâng cấp khi đăng nhập để đạt 100%: có người cả năm không dùng tài khoản. Đặt thời hạn rõ; khi đến mốc cắt, tài khoản chưa đổi phải chuyển sang `reset_required` hoặc đường khôi phục được phê duyệt. Không giữ mã xác minh cũ vô hạn vì "biết đâu họ quay lại".

## 8. Ví dụ 2 — Chuyển từ mật khẩu/MFA cũ sang passkey

Passkey dựa trên xác thực khóa công khai. Một passkey **không phải** bản chuyển đổi trực tiếp từ mật khẩu, TOTP seed hay OTP; đó là một credential mới được tạo trên authenticator, có xác minh challenge, origin và RP ID.

### Các bước an toàn

1. Người dùng đăng nhập và hoàn thành mức xác thực cần thiết để thay đổi phương thức bảo mật.
2. Giao diện giải thích mục đích đăng ký và khả năng dùng thiết bị/khóa dự phòng.
3. Máy chủ tạo yêu cầu đăng ký WebAuthn với challenge khó đoán, gắn phiên và thời hạn.
4. Authenticator tạo cặp khóa và trả về dữ liệu đăng ký; private key phải nằm trong cơ chế bảo vệ của authenticator.
5. Máy chủ kiểm tra challenge, origin, RP ID, dữ liệu credential, yêu cầu user presence/user verification và các thuộc tính bắt buộc theo chính sách.
6. Ghi credential ID và public key vào **đúng account ID**, ngăn bản ghi trùng và xung đột liên kết.
7. Yêu cầu người dùng thử đăng nhập bằng phương thức mới khi phù hợp, đăng ký thêm đường dự phòng.
8. Chỉ hạ hoặc loại bỏ phương thức cũ sau khi có tiêu chí bảo đảm, thông báo, recovery và thời hạn chuyển đổi rõ ràng.

Một số passkey được đồng bộ qua nhà cung cấp nền tảng; một số nằm trên thiết bị/khóa chuyên dụng. Không được mặc định mọi passkey đều sao lưu hoặc dùng được trên thiết bị khác. Trải nghiệm và chính sách cần phản ánh khả năng thực tế.

### Tránh sai lệch định danh khi ghép tài khoản

Email không phải lúc nào cũng là khóa định danh ổn định. Trong môi trường nhiều tenant, cùng email có thể ứng với nhiều danh tính ở các tenant hoặc nhà cung cấp khác nhau. Hệ thống phải liên kết WebAuthn credential với **internal account ID** trong ngữ cảnh tenant chính xác, kiểm tra người dùng đang thực hiện thao tác nhạy cảm và không dựa riêng vào email do client gửi.

### Loại bỏ mật khẩu đúng cách

Không nên bỏ mật khẩu chỉ vì người dùng "đã nhấn thêm passkey" nhưng đăng ký thất bại hoặc không còn đường phục hồi. Xác nhận trạng thái credential mới, khả năng đăng nhập, khả năng khôi phục và chính sách cho tài khoản có quyền cao. Khi vô hiệu hóa đăng nhập bằng mật khẩu, mọi endpoint legacy liên quan phải được kiểm tra, không chỉ ẩn nút trên giao diện.

## 9. Ví dụ 3 — Xoay vòng API key và workload credential

Đối với dịch vụ máy với máy, "người dùng đăng nhập lại" không phải phương án khả thi. Hệ thống có thể cần thay khóa API tĩnh bằng khóa mới hoặc chuyển sang workload identity có credential ngắn hạn.

### Quy trình cấp và cắt khóa có kiểm soát

| Giai đoạn | Thao tác | Điều phải quan sát |
|---|---|---|
| Chuẩn bị | Xác định toàn bộ client, nơi lưu khóa, scope và lịch chạy | Có client không còn owner hoặc chỉ chạy theo tháng không? |
| Cấp mới | Tạo key ID mới, giá trị bí mật chỉ hiển thị một lần qua kênh bảo vệ | Khóa mới có quyền tối thiểu và thời hạn không? |
| Cài đặt | Đưa khóa vào secret manager hoặc cơ chế bảo vệ tương đương | Có lộ qua CI logs, command history hay artifact không? |
| Chạy thử | Cho phép khóa cũ/mới cùng tồn tại trong khoảng xác định | Request có được gắn key ID để biết key nào đang dùng không? |
| Chuyển lưu lượng | Chuyển toàn bộ client sang khóa mới, theo dõi lỗi | Các job ít chạy và client ngoại tuyến đã được xử lý chưa? |
| Thu hồi | Vô hiệu khóa cũ trên mọi điểm xác minh, cập nhật cache | Có request nào vẫn được xác thực bằng khóa cũ? |
| Rà soát | Thu hồi bản sao không cần thiết, chốt nhật ký và owner | Có còn bypass hoặc khóa vô chủ? |

**Không dùng một bí mật chung cho tất cả client** nếu cần xác định từng client và thu hồi riêng. Mỗi khóa nên có ID, owner, scope, ngày cấp/hết hạn và trạng thái để đối soát mà không cần log giá trị bí mật.

Khi chuyển sang token ngắn hạn, phải kiểm tra signature, issuer, audience, time bounds, key ID và quyền ở từng dịch vụ nhận. Nếu là token tham chiếu, introspection và cache trạng thái thu hồi cần có chính sách nhất quán. Token đã ký còn hạn có thể tiếp tục hợp lệ sau khi tắt một issuer nếu verifier vẫn tin khóa cũ; cần chủ động thiết kế thời gian sống và quá trình ngừng tin cậy.

### Giới hạn "zero downtime"

Không phải mọi migration đều cần chấp nhận đồng thời hai credential vô hạn. Khoảng overlap phải đủ cho client cập nhật nhưng có **ngày kết thúc và giới hạn phạm vi**. Với sự cố rò rỉ khóa, ưu tiên thu hồi nhanh có thể quan trọng hơn tính liên tục, và quy trình khẩn cấp phải dự kiến từ trước.

## 10. Kiến trúc chuyển đổi theo trạng thái

Thay vì viết nhiều điều kiện dựa trên ngày tháng rải rác trong mã, hãy quản lý một state machine rõ ràng cho từng credential và một chính sách chung ở máy chủ.

```mermaid
stateDiagram-v2
    [*] --> LegacyActive
    LegacyActive --> UpgradePending: đủ điều kiện và bắt đầu
    UpgradePending --> DualValid: cấp mới và xác minh thành công
    DualValid --> NewPrimary: kiểm tra lưu lượng và quyền hoàn tất
    NewPrimary --> OldRevoked: thu hồi cơ chế cũ
    OldRevoked --> [*]
    UpgradePending --> LegacyActive: hủy an toàn trong cửa sổ
    LegacyActive --> RecoveryRequired: quá hạn hoặc rủi ro cao
    RecoveryRequired --> NewPrimary: hoàn thành recovery có kiểm soát
    DualValid --> RecoveryRequired: phát hiện xung đột/nghi chiếm đoạt
```

Không phải loại credential nào cũng có `DualValid`. Ví dụ, đổi mật khẩu sau sự cố chiếm đoạt nên vô hiệu credential cũ ngay theo chính sách. State machine phải được chuyên biệt hóa theo loại và mức rủi ro.

### Bảng quyền theo trạng thái

| Trạng thái | Xác thực bằng credential cũ | Xác thực bằng credential mới | Thao tác được phép |
|---|---|---|---|
| `legacy_active` | Có, trong chính sách và thời hạn | Chưa | Đăng ký/nâng cấp bằng chứng phù hợp |
| `upgrade_pending` | Có hoặc tạm hạn chế theo chính sách | Chưa coi là hợp lệ | Xác minh credential mới |
| `dual_valid` | Có, chỉ trong cửa sổ ngắn đã xác định | Có | Hoàn tất cutover; thông báo và thu hồi |
| `new_primary` | Theo quy tắc chuyển tiếp đã định | Có | Quản lý credential mới |
| `old_revoked` | Không | Có | Đăng nhập/sử dụng bình thường |
| `recovery_required` | Không hoặc hạn chế chặt theo threat model | Chưa | Chỉ phục hồi có kiểm soát |

Một cờ `isMigrated = true` đơn giản dễ thiếu thông tin. Trạng thái nên biểu diễn được mục đích, deadline, credential ID, thời gian xác minh, actor và phiên bản chính sách — nhưng **không chứa bí mật**.

### Cập nhật có điều kiện và idempotency

Một request migration có thể được gửi lại do timeout; hai phiên có thể cố gắng nâng cấp cùng lúc. Hệ thống cần:

- Khóa logic hoặc compare-and-swap cho cùng credential/account để tránh ghi đè thay đổi mới.
- Idempotency key dùng cho các thao tác cấp, thu hồi hoặc đổi trạng thái có thể retry; phải ràng buộc request và principal.
- Bảo đảm cấp credential, cập nhật trạng thái và sự kiện thông báo có tính nhất quán, ví dụ transaction kết hợp outbox.
- Quy tắc xử lý sự kiện đến trễ, không để một event `enable_legacy` cũ mở lại đường cũ sau `old_revoked`.
- Kiểm tra quyền tại từng endpoint, không tin trạng thái chỉ nằm ở giao diện.

Ví dụ cập nhật trạng thái có điều kiện:

```sql
UPDATE credential_migrations
SET state = 'old_revoked',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE migration_id = :migration_id
  AND state = 'new_primary'
  AND version = :expected_version
  AND cutover_approved = TRUE
RETURNING migration_id;
```

Kết quả không có dòng nào cần được xử lý như một xung đột/trạng thái chưa đáp ứng, không suy đoán thành công. Lệnh trên chỉ mô tả cập nhật metadata; thay đổi trạng thái credential thực tế phải được phối hợp để **mọi verifier** đều từ chối đường cũ.

## 11. Triển khai theo pha, quan sát và điểm dừng

### Pha 0 — Thiết kế và diễn tập

- Xác định policy đích, ranh giới tin cậy, chủ sở hữu từng dependency và điều kiện chấp nhận.
- Tạo dữ liệu thử đại diện: tài khoản mới/cũ, tài khoản ngừng hoạt động, nhiều tenant, MFA bị mất, phiên đang mở, client ngoại tuyến.
- Diễn tập rollback và recovery trong môi trường thử; xác minh tài khoản cũ không có đường bypass.
- Chuẩn bị thông báo cho người dùng, bộ phận hỗ trợ và đội vận hành.

### Pha 1 — Triển khai khả năng hiểu định dạng mới

- Verifier biết cách xác minh định dạng mới; đường phát hành vẫn tuân chính sách hiện tại cho tới khi bật migration.
- Tách logic chọn thuật toán khỏi dữ liệu client; lưu phiên bản định dạng và policy.
- Thêm số liệu về loại credential được dùng mà không ghi bí mật.
- Theo dõi lỗi, độ trễ, CPU/memory nếu thay cơ chế hash mật khẩu.

### Pha 2 — Canary và mở rộng có kiểm soát

Chọn nhóm nhỏ với mức rủi ro phù hợp, tăng dần theo feature flag **phía máy chủ**. Quan sát cả tỷ lệ thành công và dấu hiệu tấn công. Có thể tạm dừng cấp credential mới nếu tỉ lệ lỗi tăng; không tắt kiểm soát xác minh để "giữ biểu đồ đẹp".

### Pha 3 — Cắt đường cũ

Điều kiện cắt có thể gồm:

- Các client trọng yếu đã chuyển, hoặc đã có phương án xử lý chính thức cho phần còn lại.
- Dữ liệu chỉ ra lưu lượng credential cũ đạt ngưỡng mục tiêu qua **đủ chu kỳ sử dụng**, gồm các job hiếm khi chạy.
- Có thông báo, hỗ trợ và recovery an toàn cho đối tượng chưa nâng cấp.
- Mọi gateway, verifier, cache, mobile backend và hệ thống dự phòng đều áp dụng chính sách thu hồi.
- Quy trình ứng phó nếu phát hiện lộ credential được thử nghiệm.

Sau cutover, đường cũ phải bị vô hiệu **tại điểm xác thực**, không chỉ ở giao diện hoặc tài liệu.

### Pha 4 — Dọn sạch và học từ số liệu

Loại bỏ verifier cũ theo chính sách lưu giữ; xóa dead code, feature flag quá hạn và quyền dịch vụ không còn cần. Đối soát tài khoản đã chuyển, ca hỗ trợ và cảnh báo bảo mật; cập nhật hướng dẫn vận hành để migration tiếp theo ít rủi ro hơn.

## 12. Observability không được trở thành nơi rò rỉ credential

Các chỉ số nên trả lời **cơ chế nào còn được sử dụng, bởi ai ở mức tổng hợp, ở trạng thái nào và gặp lỗi gì**, không yêu cầu bí mật.

| Tín hiệu | Ví dụ thông tin an toàn | Dữ liệu không nên thu |
|---|---|---|
| Xác thực | Kết quả, version verifier, mã lỗi đã chuẩn hóa, tenant dạng tổng hợp | Mật khẩu, OTP, token, URL reset đầy đủ |
| Migration | State trước/sau, policy version, request ID nội bộ, thời điểm | Bản rõ API key, TOTP seed, private key |
| Client adoption | Số client dùng key ID mới/cũ, scope, loại ứng dụng | Toàn bộ `Authorization` header, cấu hình secret |
| Lỗi | Xung đột phiên bản, timeout, lỗi phụ thuộc | Payload yêu cầu chứa credential |
| Bảo mật | Nỗ lực replay, downgrade, thay đổi trái chính sách | Chi tiết có thể cho phép tái sử dụng credential |

Ngay cả hash mật khẩu cũng là dữ liệu nhạy cảm: không sao chép verifier vào log hoặc data lake tùy tiện. Trường key ID có thể giúp đối soát mà không lộ bí mật; bảo đảm quyền xem log theo vai trò, thời hạn lưu trữ và mục đích.

**Cảnh báo hữu ích:** số lần dùng credential cũ tăng sau thời điểm cắt; credential cũ vẫn được chấp nhận; nhiều request đăng ký passkey mới cho cùng tài khoản; tỷ lệ lỗi MFA hoặc recovery tăng đột biến; một key ID được dùng từ nguồn bất thường.

## 13. Rollback an toàn: quay lại bản chạy, không mở lại lỗ hổng

Rollback migration có thể có nhiều mức:

1. **Rollback giao diện**: tạm ngừng hiển thị trải nghiệm mới khi có lỗi UX.
2. **Rollback phát hành**: ngừng cấp credential theo định dạng mới khi phát hiện lỗi xử lý.
3. **Rollback đường xác minh**: quay về phiên bản phần mềm trước nhưng vẫn phải hỗ trợ xác minh credential đã được phát hành hợp lệ.
4. **Rollback trạng thái tài khoản**: chỉ thực hiện khi có bằng chứng, quy trình kiểm toán và không mở lại credential đã bị thu hồi vì rủi ro.

Không được hiểu "rollback" là bỏ qua signature, chấp nhận thuật toán cũ hoặc tái kích hoạt khóa đã xác nhận bị lộ. Nếu phần mềm cũ không thể đọc format mới, phải có chiến lược tương thích hoặc bản vá trước khi thực hiện chuyển đổi dữ liệu.

### Ma trận quyết định khi xảy ra lỗi

| Sự cố | Phản ứng ban đầu | Điều không được làm |
|---|---|---|
| Lỗi hash verifier mới trên một node | Dừng rollout, chuyển lưu lượng tới bản được kiểm tra, bảo toàn trạng thái | Chấp nhận mật khẩu khi verifier lỗi |
| Dịch vụ WebAuthn không xử lý registration | Tạm dừng đăng ký mới, giữ đường đã xác thực hợp lệ | Tự gắn passkey vào tài khoản chỉ dựa trên email |
| Client còn dùng API key cũ sau hạn | Xác định owner, hỗ trợ cập nhật, xử lý ngoại lệ theo quy trình | Mở lại khóa cũ cho tất cả client vô thời hạn |
| Phát hiện rò rỉ credential cũ | Thu hồi theo phạm vi, đánh giá phiên/token, thông báo và recovery | Kéo dài overlap để giữ uptime |
| Xung đột phiên bản khi đổi mật khẩu | Kiểm tra lại trạng thái hiện tại, yêu cầu xác minh nếu cần | Ghi đè mật khẩu vừa được thay |
| Nhà cung cấp danh tính mới ngừng hoạt động | Kích hoạt thiết kế dự phòng đã được thử, giới hạn quyền cần thiết | Bật cổng đăng nhập không xác thực hoặc bypass MFA |

Một feature flag là công cụ vận hành, **không phải** giấy phép hạ mức bảo đảm. Nút dừng khẩn cấp nên tách khả năng ngừng migration với khả năng mở lại cơ chế xác thực không an toàn.

## 14. Trải nghiệm người dùng, hỗ trợ và tài khoản đặc biệt

Migration có thể thất bại vì con người dù thuật toán đúng: người dùng bỏ qua thông báo, không có thiết bị phụ, bị nhầm email phishing, mất khóa phần cứng hoặc tài khoản doanh nghiệp có quy trình phê duyệt lâu.

### Hướng dẫn rõ ràng

Ví dụ thông báo trong ứng dụng:

> **Cập nhật cách đăng nhập**  
> Tài khoản của bạn có thể dùng phương thức xác thực mới. Hãy đăng nhập như thường lệ, kiểm tra thiết bị hiện có và thêm một phương thức dự phòng. Bạn có thể xem ngày kết thúc phương thức cũ trong mục Bảo mật tài khoản. Chúng tôi sẽ không yêu cầu bạn gửi mật khẩu hoặc mã xác minh cho nhân viên hỗ trợ.

Thông báo cần được liên kết với vị trí chính thức trong sản phẩm; người dùng không nên bị buộc gửi credential qua email hoặc biểu mẫu không rõ nguồn. Đối với người dùng có khả năng truy cập hạn chế, cung cấp hướng dẫn phù hợp trình đọc màn hình, điều hướng bàn phím và lựa chọn dự phòng.

### Recovery là một phần của kế hoạch chuyển đổi

Cần định nghĩa trước nếu người dùng mất MFA đúng trong lúc chuyển sang passkey: dựa vào recovery code, thiết bị khác hoặc quy trình hỗ trợ có mức xác minh tương xứng. Không được cho phép nút "đang migration nên bỏ MFA" chỉ dựa vào mật khẩu.

### Tài khoản cần xử lý riêng

- **Tài khoản quản trị:** có thể yêu cầu xác thực mạnh, phê duyệt độc lập và bước chuyển quyền theo giai đoạn.
- **Service account không có owner:** tìm lại owner hoặc thu hồi theo quy trình; không được giữ khóa vĩnh viễn vì không ai chịu trách nhiệm.
- **Thiết bị ngoại tuyến:** có lịch cập nhật và hết hạn rõ, tránh cho phép fallback vô thời hạn.
- **Người dùng không còn truy cập kênh cũ:** cần luồng recovery có bảo đảm phù hợp, kể cả khả năng từ chối phục hồi ngay khi không đủ bằng chứng.
- **Tài khoản thuộc nhiều tổ chức:** phân định credential toàn cục và phân quyền từng tenant; không trộn chúng trong migration.

## 15. Kiểm thử và xác minh hiệu quả

### Kiểm thử chức năng

- Credential cũ đúng xác thực được trong đúng cửa sổ cho phép; sau mốc thu hồi bị từ chối tại mọi điểm xác minh.
- Credential mới được liên kết đúng account/workload ID, đúng tenant và scope.
- Tài khoản ít hoạt động có đường thiết lập lại hoặc recovery phù hợp.
- Thiết bị/client cũ được xử lý theo policy; lỗi không làm tự động hạ mức xác thực.
- Giao diện thông báo rõ, không đòi người dùng cung cấp bí mật cho nhân viên.

### Kiểm thử đối kháng

- Gửi version/algorithm do client tự chọn để ép verifier yếu.
- Replay token cũ, dùng API key đã thu hồi qua endpoint ít dùng hoặc cache chậm cập nhật.
- Thử đăng ký passkey cho email trùng trên hai tenant; kiểm tra ràng buộc account ID.
- Đua hai request thay mật khẩu hoặc thu hồi cùng một key; xác nhận không mất cập nhật.
- Khởi tạo recovery khi chưa có bằng chứng; xác nhận không thể bypass MFA.
- Thử lỗi giữa chừng khi tạo credential mới và cập nhật state; không để trạng thái "đã chuyển" khi thực tế chưa xác minh được.
- Kiểm tra trace, audit logs, request dumps, crash reports và notification có chứa bí mật không.
- Diễn tập rollback với dữ liệu thật đã được phát hành ở bản thử; xác minh phiên bản phần mềm quay lại không khóa nhầm toàn bộ tài khoản.

### Kiểm thử khả năng vận hành

- Đặt tải thực tế lên password hashing mới và xác minh hệ thống không cạn CPU/RAM hoặc gây từ chối dịch vụ.
- Kiểm tra hiệu lực thu hồi qua các instance và vùng triển khai.
- Diễn tập ngừng đồng bộ dữ liệu, hệ thống thông báo chậm, IdP mất kết nối và queue replay.
- Thử hỗ trợ người dùng mất tất cả phương thức trong lúc chuyển đổi; ghi nhận thời gian xử lý và trường hợp bị từ chối hợp lệ.
- Thực hiện xác minh sau cutover bằng cả credential cũ và mới từ các đường truy cập được phép.

### Bộ chỉ số sau chuyển đổi

| Chỉ số | Mục tiêu sử dụng |
|---|---|
| Tỷ lệ credential dùng định dạng mới | Tiến độ adoption, phân theo nhóm đối tượng |
| Số yêu cầu vẫn dùng đường cũ | Xác định phụ thuộc chưa chuyển và dấu hiệu tấn công |
| Số credential cũ được chấp nhận sau cutover | Phải điều tra ngay; phản ánh thất bại chính sách |
| Số ca mất quyền truy cập hợp pháp | Đánh giá tính tiếp cận và chất lượng recovery |
| Lỗi nâng cấp hoặc xung đột giao dịch | Kiểm soát tính nhất quán của hệ thống |
| Sự cố rò rỉ/downgrade/replay | Đánh giá hiệu quả bảo mật thực tế |
| Độ trễ xác thực và tài nguyên | Xác định chi phí vận hành, điểm nghẽn |

Không lấy "100% migrate" làm mục tiêu bất chấp các trường hợp bất thường. Một tài khoản chưa đủ bằng chứng phải được xử lý an toàn; một khóa cũ chưa xác định owner phải có quyết định quản trị rõ ràng.

## 16. Tình huống thực hành: nền tảng học trực tuyến chuyển đổi ba loại credential

**Bối cảnh:** hệ thống học trực tuyến có người học, giảng viên và ứng dụng tích hợp trường học. Một phần người học còn mật khẩu được lưu theo cơ chế cũ; giảng viên dùng password + TOTP; các ứng dụng đối tác gọi API bằng khóa tồn tại lâu. Hệ thống muốn tăng bảo đảm nhưng không gây gián đoạn kỳ thi đang diễn ra.

### Yêu cầu thiết kế

1. Lập bảng đối tượng, credential đang dùng, quyền tương ứng và rủi ro chiếm đoạt.
2. Chọn chiến lược chuyển đổi cho từng nhóm: opportunistic upgrade, đăng ký passkey hoặc rotation API key.
3. Xác định ranh giới tin cậy và những endpoint cũ có thể tiếp tục chấp nhận credential sau cutover.
4. Đề xuất trạng thái dữ liệu và điều kiện đổi trạng thái có kiểm soát đồng thời.
5. Thiết kế thông báo và đường recovery cho người học chỉ có một thiết bị, giảng viên và service account không có người quản lý.
6. Lập kế hoạch canary, tiêu chí tạm dừng, bằng chứng chấp nhận và phương án rollback không mở lại đường yếu.
7. Tạo kịch bản kiểm thử: hai lần đổi mật khẩu đồng thời, API client ngủ đông, passkey ghép sai tenant, TOTP bị mất và cache verifier chưa cập nhật.

### Một hướng giải mẫu

- **Người học:** cho phép đăng nhập bằng mật khẩu theo chính sách cũ trong cửa sổ có hạn và nâng cấp verifier sau xác minh hợp lệ; hỗ trợ đặt lại mật khẩu cho tài khoản ít hoạt động. Khuyến khích phương thức dự phòng nhưng không ép một thiết bị phải có thiết bị thứ hai mới được học.
- **Giảng viên:** yêu cầu xác thực có bảo đảm cao trước khi thay MFA hoặc thêm passkey, thử đăng nhập mới, duy trì recovery có kiểm soát; rà soát quyền sửa điểm và mọi phiên còn tồn tại.
- **Ứng dụng đối tác:** cấp khóa mới với scope hẹp hơn, gắn owner và key ID, cho chạy song song trong một lịch trình được phê duyệt; theo dõi cả job chạy không thường xuyên trước khi thu hồi khóa cũ.
- **Toàn hệ thống:** các verifier dùng một policy chung, state machine rõ ràng, ghi sự kiện không kèm bí mật, đối soát ngưỡng cutover và thu hồi trên mọi instance. Nếu phát hiện khóa cũ bị lộ, ngừng dựa vào overlap thông thường và kích hoạt quy trình thu hồi khẩn cấp.

**Câu hỏi suy luận:** Một giảng viên đã đăng ký passkey nhưng vẫn đăng nhập bằng mật khẩu + TOTP qua API cũ. Có nên đánh dấu tài khoản `migrated`? **Không nên chỉ dựa vào việc đã tạo passkey.** Cần kiểm tra policy có thực sự vô hiệu hoặc giới hạn đường cũ ở tất cả điểm xác minh, người dùng đã có đường dự phòng phù hợp, và các thao tác nhạy cảm có yêu cầu mức bảo đảm như mong muốn.

## 17. Checklist review trước khi mở rộng rollout

- [ ] Đã định nghĩa chính xác credential, identity, authorization và phạm vi migration.
- [ ] Có danh mục owner, nơi lưu, nơi xác minh, client phụ thuộc và cách thu hồi.
- [ ] Đã lập threat model cho cả giai đoạn hai cơ chế cùng tồn tại.
- [ ] Có bộ bất biến bảo mật và chính sách mức bảo đảm theo loại tài khoản.
- [ ] Không xuất/ghi log mật khẩu, OTP, private key, seed hoặc token sống.
- [ ] Mọi credential mới được ràng buộc đúng account/workload ID, tenant và scope.
- [ ] Có xử lý đồng thời, retry, idempotency và dữ liệu lỗi thời.
- [ ] Nâng cấp mật khẩu chỉ sau khi xác minh thành công; dùng cập nhật có điều kiện.
- [ ] Passkey/MFA mới được đăng ký và xác minh theo chính sách trước khi bỏ cơ chế cũ.
- [ ] API key/refresh token/chứng chỉ cũ có hạn kết thúc và cơ chế thu hồi thực sự.
- [ ] Feature flag, canary, metrics và cảnh báo không tạo bypass xác thực.
- [ ] Có phương án cho tài khoản ít hoạt động, người dùng mất thiết bị, client ngoại tuyến.
- [ ] Rollback không bật lại credential đã bị thu hồi hoặc thuật toán không còn tin cậy.
- [ ] Kiểm thử post-cutover từ mọi điểm xác minh, kể cả gateway và cache.
- [ ] Tài liệu vận hành nêu rõ người ra quyết định, tiêu chí dừng và trách nhiệm sau rollout.

## 18. Ghi nhớ

Migration credential an toàn là **thay đổi giao thức tin cậy có kiểm soát**. Giá trị của phương thức mới chỉ được bảo đảm khi định danh và quyền không bị sai lệch, những con đường cũ bị đóng đúng hạn, các trạng thái trung gian không tạo bypass và người dùng hợp pháp có cách khôi phục phù hợp. Một thiết kế có thể mở rộng và thay đổi an toàn cần vừa **tăng mức bảo vệ**, vừa **duy trì khả năng tiến hóa** thông qua policy, state machine, quan sát, diễn tập và quy trình cắt bỏ cơ chế cũ có thể kiểm chứng.
