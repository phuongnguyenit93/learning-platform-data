# Tách đọc bí mật và sử dụng bí mật

Trong một hệ thống, **bí mật (secret)** có thể là khóa ký số, khóa giải mã, mật khẩu cơ sở dữ liệu, API token, chứng chỉ có khóa riêng hoặc thông tin đăng nhập dùng để gọi dịch vụ đối tác. Bí mật thường tồn tại để **cho phép một hành động được bảo vệ**: ký lệnh, giải mã dữ liệu, xác thực với hệ thống khác hay thiết lập kết nối.

Một quyết định kiến trúc quan trọng là: **người hoặc tiến trình được phép dùng chức năng phụ thuộc bí mật có nhất thiết phải nhìn thấy giá trị bí mật hay không?** Nếu mọi người có thể yêu cầu ký một chứng từ đều được đọc khóa ký, việc rò rỉ khóa có thể khiến họ ký ở ngoài hệ thống, vượt hạn mức và tiếp tục lạm dụng cho đến khi khóa bị thu hồi. Nếu một job chỉ cần gửi một thông báo nhưng được tải toàn bộ API key của nhiều đối tác, nguy cơ xâm nhập sẽ lan xa hơn nhiệm vụ của nó.

Trong chương **Separation of duties (phân tách nhiệm vụ)** của secure design, nguyên tắc **tách đọc bí mật và sử dụng bí mật** nhằm cấp những khả năng khác nhau cho các chủ thể khác nhau, tại các ranh giới tin cậy phù hợp. Đây là một ứng dụng của **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **giảm bề mặt tấn công** và **xử lý lỗi theo hướng bảo vệ hệ thống**.

Điểm quan trọng: **khả năng dùng bí mật có thể mang quyền lực tương đương việc sở hữu bí mật**, tùy API được cung cấp. Tách quyền giúp thu hẹp đường lộ *giá trị* bí mật, nhưng không tự động ngăn lạm dụng *chức năng* của bí mật. Muốn an toàn phải giới hạn cả hai.

## 1. “Đọc” và “sử dụng” một bí mật là hai quyền khác nhau

**Quyền đọc bí mật (read/export secret)** là khả năng lấy giá trị của bí mật hoặc khóa riêng ở dạng có thể sao chép, chẳng hạn đọc plaintext của API token từ secret manager, tải private key hoặc giải mã rồi xuất dữ liệu khóa. Sau khi đã có giá trị này, chủ thể có thể đem bí mật sang môi trường khác, dùng ngoài luồng kiểm soát và đôi khi sử dụng cho đến khi khóa/token bị thu hồi.

**Quyền sử dụng bí mật (use/execute operation)** là khả năng yêu cầu một thành phần đáng tin thực hiện **một thao tác cụ thể có dựa trên bí mật**, ví dụ ký digest trong HSM, dùng một khóa không xuất được để ký, hoặc gọi dịch vụ đối tác thông qua broker giữ token. Chủ thể gọi chức năng có thể nhận **kết quả thao tác** mà không nhận **giá trị bí mật**.

Phân biệt bằng câu hỏi: *chủ thể có thể lấy được vật liệu bí mật để mang đi dùng tùy ý, hay chỉ có thể gọi đúng một hành động được kiểm soát?*

| Khía cạnh | Đọc bí mật | Sử dụng bí mật qua dịch vụ kiểm soát |
|---|---|---|
| Đầu ra trực tiếp | Giá trị token, mật khẩu, private key hoặc dữ liệu bí mật. | Chữ ký, kết quả xác minh, kết quả thao tác hoặc phản hồi từ đối tác. |
| Phạm vi sau khi kết thúc phiên | Bản sao đã bị lấy có thể tiếp tục dùng ngoài hệ thống. | Có thể giới hạn bằng xác thực, policy, thời điểm và lưu vết mỗi yêu cầu. |
| Kiểm soát theo hành động | Thường khó giới hạn từng lần dùng nếu bí mật đã được lấy. | Có thể kiểm tra danh tính, loại thao tác, tài nguyên, nội dung, hạn mức. |
| Khả năng quan sát | Có thể biết một lần đọc; khó biết mọi lần dùng tiếp theo. | Có thể ghi sự kiện cho từng thao tác thực hiện qua điểm kiểm soát. |
| Rủi ro còn lại | Sao chép, phát tán, dùng lâu dài, dùng sai môi trường. | Lạm dụng API dùng bí mật, tạo nhiều chữ ký/lệnh hoặc khai thác đầu ra như oracle. |

**Lưu ý thuật ngữ:** nhiều sản phẩm secret manager gọi hành động lấy giá trị là “get”, “access secret version” hoặc “read”; đó là quyền **nhìn thấy secret**. Ngược lại, một KMS/HSM có thể cung cấp thao tác ký mà không cho xuất vật liệu private key. Tên quyền khác nhau theo sản phẩm; luôn xem **hành vi thực tế của API và dữ liệu trả về**.

## 2. Vì sao việc phân tách quan trọng?

### 2.1. Giảm khả năng sao chép và dùng bí mật ngoài hệ thống

Nếu nhân viên hỗ trợ cần tạo chứng từ xác thực nhưng được tải khóa ký, một bản sao ngoài tầm quản lý có thể tiếp tục được sử dụng ngay cả sau khi nhân viên mất quyền trên ứng dụng. Với khóa **không xuất được** ở KMS/HSM và dịch vụ ký kiểm tra từng yêu cầu, người đó chỉ có thể thao tác thông qua luồng đã được kiểm soát.

### 2.2. Hạn chế tác động của một tài khoản bị chiếm

Giả sử một worker bị khai thác lỗi thực thi mã. Nếu worker giữ API key dài hạn trong biến môi trường, kẻ tấn công có thể lấy key và dùng từ nơi khác. Nếu worker chỉ được gọi một broker có policy giới hạn, kẻ tấn công vẫn có thể cố lạm dụng broker nhưng khó sao chép bí mật để sử dụng tự do sau khi workload bị cô lập. **Mức giảm rủi ro phụ thuộc broker có kiểm tra từng lệnh hay không.**

### 2.3. Tạo điểm thực thi và kiểm toán rõ ràng

Khi hành động chỉ đi qua dịch vụ kiểm soát, hệ thống có thể kiểm tra loại đối tượng, hạn mức, trạng thái phê duyệt, người yêu cầu, danh tính workload và nội dung được phép ký/gửi. Nhật ký cần cho phép truy vết **ai yêu cầu, service nào thực thi, secret/key định danh nào được dùng, thao tác nào đã xảy ra**, nhưng không ghi chính bí mật.

### 2.4. Giảm đặc quyền theo nhiệm vụ

Một hệ thống có ít nhất bốn trách nhiệm khác nhau:

- **Quản trị vòng đời bí mật:** tạo, luân chuyển, vô hiệu hoặc lên lịch hủy theo quy trình.
- **Cấp quyền dùng bí mật:** xác định ai được gọi loại thao tác nào và trong điều kiện nào.
- **Sử dụng bí mật:** thực thi đúng tác vụ qua điểm kiểm soát.
- **Kiểm toán và giám sát:** xem bằng chứng, phát hiện lạm dụng và rà soát sự kiện.

Các trách nhiệm này có thể cần những chủ thể khác nhau hoặc cơ chế phê duyệt riêng. Người có quyền xem audit **không mặc nhiên** phải được đọc private key; người triển khai service **không mặc nhiên** được sửa policy cho phép service dùng key.

## 3. Không nhầm “không đọc được khóa” với “không thể lạm dụng khóa”

Phân tách hữu ích nhất khi API sử dụng bí mật **giới hạn hành động và nội dung**. Ví dụ:

- **Ký số:** HSM giữ private key, chỉ cho service ký. Nhưng nếu service được yêu cầu ký **bất kỳ byte nào**, kẻ tấn công chiếm service có thể tạo chữ ký cho nội dung gian lận mà không cần lấy private key.
- **Tạo JWT:** Nếu API ký tùy ý cho phép caller tự điền vai trò quản trị, audience hoặc thời hạn token, quyền “sign” có thể dẫn tới tự cấp quyền. Cần dịch vụ phát hành token xác minh claims, loại token, issuer, audience, TTL và người nhận; API ký thô không thay thế kiểm tra nghiệp vụ.
- **Giải mã:** Một số API KMS Decrypt trả **plaintext** cho caller, dù **không trả vật liệu khóa**. Như vậy caller không đọc được key nhưng có thể đọc dữ liệu nhạy cảm đã được mã hóa nếu có ciphertext thích hợp. Không thể gọi đó là “chỉ sử dụng nhưng không đọc bí mật” nếu dữ liệu cần bảo vệ chính là plaintext được trả về.
- **Proxy dùng token:** Dù token không bao giờ đến client, nếu proxy cho gửi yêu cầu HTTP tùy ý tới đối tác thì người gọi vẫn có thể thực hiện mọi việc mà token đối tác được quyền làm.

Do đó cần phân biệt ba câu hỏi độc lập:

1. **Bí mật gốc có bị xuất khỏi kho đáng tin không?**
2. **Người gọi có thể tạo ra hành động hoặc đầu ra nguy hiểm bằng quyền sử dụng không?**
3. **Điểm kiểm soát có hạn chế được danh tính, mục đích, dữ liệu, tần suất và thời điểm của hành động không?**

Đảm bảo một điều kiện trong số này **không thay thế** hai điều kiện còn lại.

## 4. Áp dụng separation of duties bằng ma trận quyền

Xét một hệ thống ký chứng từ thanh toán. Khóa ký lưu trong HSM/KMS hỗ trợ khóa bất đối xứng **không cho xuất private key**, còn ứng dụng ký chứng từ gọi thao tác ký được kiểm soát.

| Vai trò hoặc chủ thể | Được làm | Không nên được làm |
|---|---|---|
| **Người tạo yêu cầu** | Soạn chứng từ, yêu cầu ký trong phạm vi nhiệm vụ. | Đọc private key, tự phê duyệt giao dịch vượt hạn mức, thay policy ký. |
| **Người phê duyệt** | Kiểm tra thông tin giao dịch và phê duyệt theo ngưỡng/quy tắc. | Trực tiếp xuất khóa, tự sửa audit hoặc tự đổi điều kiện phê duyệt. |
| **Signing service** | Gọi thao tác ký với key cụ thể cho chứng từ đã được xác minh/phê duyệt. | Xuất private key, đổi policy key, tạo key quản trị, ký dữ liệu không thuộc nghiệp vụ. |
| **Key administrator** | Quản lý key lifecycle theo phân quyền và quy trình thay đổi. | Tự cấp quyền ký mọi chứng từ ngoài kiểm soát hoặc tự thực hiện giao dịch. |
| **Security reviewer/auditor** | Xem metadata, policy, log ký và lịch sử thay đổi. | Đọc private key, tự thay nội dung chứng từ, xóa log làm mất bằng chứng. |
| **Service deployer** | Triển khai đúng image và cấu hình được chấp thuận. | Tự cấp thêm quyền KMS cho workload, lấy secret production hoặc tắt audit. |

Ma trận là **mục tiêu thiết kế**, chưa đủ để bảo đảm phân tách nhiệm vụ. Nếu người quản trị key đồng thời có quyền tự sửa policy, tự cấp grant rồi gọi Sign, hoặc một tài khoản CI/CD có thể chiếm quyền signing service, các vai trò hiển thị khác nhau vẫn có **đường kết hợp đặc quyền**.

Cần xem **quyền gián tiếp và khả năng leo thang quyền**: ai có thể gán role, thay trust policy, tạo service account, triển khai mã mới, sửa môi trường chạy, đọc memory/log hoặc thay policy của key? Một người có quyền triển khai mã tùy ý vào service đang giữ quyền Sign có thể thực thi tác vụ với quyền của service đó, dù chính họ không có quyền Sign trực tiếp.

### 4.1. Phân tách nhiệm vụ theo người và theo hệ thống

**Static separation of duties** đặt giới hạn ngay từ cấp quyền, chẳng hạn một danh tính không được có đồng thời hai vai trò xung đột. **Dynamic separation of duties** cho phép cùng một người nắm các vai trò trong những ngữ cảnh khác nhau nhưng không được tự hoàn tất cùng giao dịch với hai vai trò. Ví dụ một người có quyền tạo và quyền phê duyệt chung theo lịch phân công, song **không được tự phê duyệt yêu cầu do chính mình tạo**.

Tại tầng kỹ thuật, mỗi workload nên có danh tính riêng và quyền đúng chức năng. Tại tầng nghiệp vụ, cần kiểm tra **người tạo khác người phê duyệt** và điều kiện dữ liệu/giá trị giao dịch. Không nên đánh đồng “hai nút ở hai màn hình” với “hai chủ thể độc lập”.

## 5. Kiến trúc điển hình: yêu cầu ký mà không nhận private key

Một thiết kế tham khảo:

~~~mermaid
flowchart LR
    User["Người tạo chứng từ"] --> API["Payment API: xác thực và kiểm tra quyền"]
    API --> Approve["Quy trình phê duyệt"]
    Approve --> SignSvc["Signing service: xác minh dữ liệu/phê duyệt"]
    SignSvc -->|"Sign theo keyId và policy"| KMS[("KMS/HSM: key không xuất được")]
    KMS -->|"Chữ ký"| SignSvc
    SignSvc --> Artifact["Chứng từ đã ký"]
    SignSvc --> Audit[("Audit độc lập")]
    Approve --> Audit
    Artifact --> Verify["Bên nhận: kiểm tra chữ ký bằng public key"]
~~~

Trong thiết kế này:

1. **Người yêu cầu** không có đường đọc khóa và không gọi trực tiếp API ký thô.
2. **Payment API** xác thực danh tính, quyền trên giao dịch và kiểm tra tham số đầu vào.
3. **Người phê duyệt** đánh giá đúng nội dung chứng từ, hạn mức, người nhận và trạng thái giao dịch. Quyết định phê duyệt được gắn với **nội dung không thể thay thế tùy ý** sau khi duyệt.
4. **Signing service** xác minh rằng nội dung cần ký khớp nội dung đã duyệt, chưa bị xử lý lặp ngoài policy, đúng loại chứng từ, đúng key được phép dùng và vẫn trong điều kiện hiệu lực.
5. **KMS/HSM** thực hiện ký bằng khóa không xuất được; chỉ trả chữ ký, không trả private key.
6. **Bên nhận** kiểm tra chữ ký bằng public key và tiếp tục kiểm tra các quy tắc nghiệp vụ liên quan; chữ ký hợp lệ không tự có nghĩa toàn bộ nghiệp vụ được phép.
7. **Audit** ghi thông tin cần truy vết ở nơi caller không dễ sửa/xóa.

Lưu ý: KMS/HSM thường chỉ có đủ ngữ cảnh để kiểm tra **quyền gọi API ký theo key**; nó không tự biết một giao dịch đã được cấp có đúng mức tiền, chủ sở hữu hay phê duyệt hay chưa. Những kiểm soát nghiệp vụ vẫn phải ở service phù hợp. Phòng vệ chiều sâu có thể bổ sung ràng buộc cryptographic, chính sách tài nguyên và xác minh tại bên nhận.

## 6. Ví dụ mã giả: tách yêu cầu ký và ký thô

### 6.1. Ví dụ thiếu an toàn

~~~typescript
// Không an toàn: caller quyết định mọi byte được ký.
// Token dùng signing API có thể bị lạm dụng để ký tài liệu tùy ý.
async function signAnything(userInput: Uint8Array) {
  return kms.sign({ keyId: "payment-signing-key", message: userInput });
}
~~~

Dù hàm không cung cấp private key, một người được quyền gọi có thể ký thông điệp giả. Việc tách giá trị key khỏi user là cần thiết nhưng **không đủ**.

### 6.2. Mô hình có kiểm tra nghiệp vụ

~~~typescript
// Mã mô tả, không phải code production.
// Service identity của tiến trình được quản lý riêng; caller không gửi credential KMS.
async function signApprovedPayment(ctx: VerifiedContext, paymentId: string) {
  if (!ctx.authenticated) return { status: 401 };

  const payment = await paymentStore.read(paymentId);
  if (!payment) return { status: 404 };

  // Quyền trên đúng đối tượng, không chỉ "đã đăng nhập".
  if (!await policy.canRequestSignature(ctx.userId, payment)) {
    return { status: 403 };
  }

  // Phê duyệt phải gắn với nội dung hiện tại của giao dịch.
  if (!payment.hasValidIndependentApproval) {
    return { status: 409, code: "APPROVAL_REQUIRED" };
  }
  if (payment.approvedPayloadHash !== hashCanonicalPayment(payment)) {
    return { status: 409, code: "PAYLOAD_CHANGED" };
  }

  // Chặn ký lặp bằng trạng thái giao dịch/khóa idempotency phù hợp.
  const reserved = await signingLedger.reserveOnce(payment.id, payment.version);
  if (!reserved.ok) return reserved.existingResult;

  // Chỉ signing service mới có quyền Sign với đúng key.
  const payload = serializeApprovedPayment(payment);
  const signature = await kmsSigner.sign(
    "payment-signing-key",
    payload
  );

  await signingLedger.complete(payment.id, signature);
  await audit.recordSigningEvent({
    requesterId: ctx.userId,
    paymentId: payment.id,
    keyAlias: "payment-signing-key",
    result: "SIGNED"
  });

  return { status: 200, signature };
}
~~~

Ví dụ trên diễn đạt **điều kiện bảo mật**, không bảo đảm tính nguyên tử nếu dùng nguyên xi. Triển khai thật phải giải quyết race giữa kiểm tra phê duyệt và ký, phiên bản đối tượng, kết quả không xác định khi KMS timeout, thao tác hoàn tất sau crash, cơ chế retry/idempotency, bảo vệ audit và kiểm chứng chữ ký từ phía bên nhận. Không được coi một lần ký bị timeout là chưa từng diễn ra.

**Ràng buộc then chốt:** signing service có quyền **Sign** chỉ với key cần thiết, còn người dùng, dịch vụ API thông thường và pipeline triển khai không có quyền tải private key hoặc tự cấp Sign ngoài quy trình.

## 7. Ba mẫu triển khai thực tế và giới hạn của từng mẫu

### 7.1. KMS/HSM với khóa không xuất được

Phù hợp với **ký bất đối xứng, thao tác mật mã dùng key được giữ trong hệ thống quản lý khóa**, tùy khả năng cụ thể của nền tảng.

- **Cấp cho runtime:** quyền thao tác cryptographic cụ thể trên đúng key, theo điều kiện policy thích hợp.
- **Không cấp:** quyền xuất vật liệu khóa, đổi policy, tạo grant tùy ý, vô hiệu kiểm toán hoặc xóa key khi không cần.
- **Thêm lớp nghiệp vụ:** dịch vụ kiểm tra người gọi và nội dung được ký trước khi gọi KMS/HSM.
- **Hạn chế:** quyền Sign có thể bị lạm dụng để tạo chữ ký hợp lệ; Decrypt có thể trả plaintext dữ liệu. Đừng giả định KMS kiểm soát nghiệp vụ thay cho ứng dụng.

### 7.2. Broker/proxy giữ credential đối tác

Một số hệ thống đối tác chỉ hỗ trợ API key hoặc mật khẩu. Khi đó ứng dụng có thể gọi một **broker** giữ credential và chỉ cho thực hiện vài hành động được định nghĩa, ví dụ “gửi thông báo theo mẫu đã duyệt” thay vì “gọi URL bất kỳ với Authorization header”.

- Broker xác thực danh tính workload và quyền thực hiện từng hành động.
- Không cho caller tùy ý đặt đích, header nhạy cảm hoặc nội dung vượt policy.
- Hạn chế hạn mức, recipient, template, loại API, thời gian và phạm vi tenant.
- Secret chỉ được nạp ở phạm vi broker; giới hạn log, bộ nhớ, quyền vận hành, egress và khả năng deploy lại broker.
- Ghi log theo kết quả gọi API, nhưng không ghi token hoặc dữ liệu nhạy cảm.

**Rủi ro còn lại:** broker vẫn có thể đọc secret trong quá trình thực thi và có thể bị chiếm. Phân tách quyền **đối với caller** không đồng nghĩa secret tuyệt đối không tồn tại ở dạng plaintext tại bất kỳ đâu.

### 7.3. Managed identity thay credential tĩnh

Khi nền tảng hỗ trợ, service có thể dùng **workload identity / managed identity** để lấy token ngắn hạn đúng audience và scope, thay vì lưu lâu dài một API key có thể sao chép.

Điều này giảm gánh nặng phát tán secret, nhưng workload bị chiếm vẫn có thể gọi các API trong quyền của danh tính đó. Cần kiểm tra chính sách cấp token, quyền của service, giới hạn dữ liệu, khả năng thu hồi và cảnh báo khi sử dụng khác thường.

| Trường hợp | Hướng thiết kế | Điều vẫn phải kiểm soát |
|---|---|---|
| Ký chứng từ với private key | KMS/HSM không xuất key + signing service kiểm tra nghiệp vụ. | Ai được yêu cầu ký, ký nội dung gì, kiểm toán và giới hạn tần suất. |
| Gọi API đối tác bằng token tĩnh | Broker giữ token và cung cấp operation hẹp. | Broker có thể dùng token tới đâu, ai có quyền deploy/sửa broker, egress. |
| Service gọi dịch vụ cloud | Workload identity, quyền và token ngắn hạn. | IAM, trust relationship, audience, tài nguyên và vòng đời workload. |
| Ứng dụng cần truy vấn DB | Tài khoản DB riêng với role tối thiểu; nếu hỗ trợ dùng xác thực danh tính workload. | Truy vấn theo tenant, hạn mức, phân quyền trên bản ghi, RLS khi phù hợp. |
| Dịch vụ phải giải mã để xử lý dữ liệu | Chỉ cấp Decrypt đúng key/ciphertext, kiểm tra quyền trên dữ liệu; xử lý plaintext ở miền tin cậy phù hợp. | Plaintext vẫn đến service, nguy cơ oracle giải mã và truy cập dữ liệu trái phép. |

## 8. Phân biệt quyền với khóa, ciphertext và plaintext

Cần nắm được các lớp dữ liệu để tránh kết luận sai về “không đọc được secret”:

- **Private key vật liệu:** với khóa bất đối xứng không xuất được ở KMS/HSM, thao tác Sign có thể không tiết lộ private key. Việc kiểm chứng bằng public key không cần quyền Sign.
- **Data encryption key (DEK):** trong cơ chế *envelope encryption*, dữ liệu được mã hóa bằng DEK và DEK được bọc bởi khóa khác (KEK). Một API có thể trả plaintext DEK hoặc plaintext dữ liệu cho bên được phép giải mã. Cần kiểm tra khả năng xuất DEK của cơ chế triển khai.
- **Ciphertext:** bản thân ciphertext thường không phải bí mật ngang plaintext, nhưng cần bảo vệ metadata, quyền truy cập và ngữ cảnh để tránh bị dùng làm đầu vào cho dịch vụ giải mã ngoài phạm vi.
- **Plaintext dữ liệu nghiệp vụ:** nếu người gọi có thể yêu cầu giải mã tùy ý và nhận plaintext, rủi ro lộ dữ liệu vẫn hiện hữu ngay cả khi người đó không thể lấy vật liệu KEK.
- **API token và mật khẩu:** thường được sử dụng bằng cách đưa giá trị vào giao thức xác thực. Nếu service phải trực tiếp gửi token, secret có thể xuất hiện trong bộ nhớ của service; tách quyền bằng broker hoặc chuyển sang managed identity khi có thể.

Điều quan trọng là xác định **bí mật nào cần bảo vệ khỏi ai**. Một ứng dụng hợp lệ có thể cần đọc plaintext của một hồ sơ để hiển thị cho đúng chủ sở hữu; không nên nhầm yêu cầu này với quyền xuất private key dùng để mã hóa hồ sơ.

### 8.1. Nguy cơ “oracle” khi chỉ cấp quyền sử dụng

Một dịch vụ có thể không trả secret mà vẫn làm lộ thông tin qua đầu ra. Ví dụ:

- **Signing oracle:** ký tài liệu do người gọi tự tạo, cho phép tạo chứng từ giả.
- **Decryption oracle:** nhận ciphertext tùy ý và trả plaintext hoặc thông tin lỗi chi tiết, hỗ trợ đọc dữ liệu ngoài quyền.
- **Token minting oracle:** cấp token mang claim hoặc audience do caller tự chọn.
- **Credentialed proxy:** dùng API key đối tác để gọi endpoint vượt phạm vi mà caller thực sự được phép.

Biện pháp chính là **giới hạn semantics của thao tác**: định danh tài nguyên, kiểm tra quyền theo đối tượng, hạn chế mẫu/định dạng, chống replay, quota, tính toàn vẹn của yêu cầu và giảm thông tin tiết lộ qua lỗi. Nếu một API crypto cần quyền ký thô, nên giới hạn ai có thể gọi trực tiếp và dùng service nghiệp vụ làm lớp kiểm soát trước nó.

## 9. Ranh giới tin cậy và các đường leo thang quyền gián tiếp

Một bảng IAM chỉ liệt kê quyền “GetSecret” và “Sign” chưa cho biết toàn bộ đường lộ bí mật. Cần kiểm tra các quyền **có thể chuyển hóa thành quyền đọc hoặc quyền dùng**:

| Đường gián tiếp | Điều có thể xảy ra | Kiểm soát phù hợp |
|---|---|---|
| **Deploy mã vào signing service** | Kẻ có quyền deploy thay code để gọi Sign cho nội dung tùy ý hoặc lộ dữ liệu runtime. | Quyền deploy được tách khỏi IAM key, kiểm duyệt image/thay đổi, kiểm tra runtime và audit. |
| **Thay key policy / cấp grant** | Người quản trị tự cấp quyền dùng hoặc xuất secret mà không cần role ban đầu. | Quyền sửa policy rất hẹp, yêu cầu phê duyệt độc lập cho thay đổi nhạy cảm, phát hiện thay đổi. |
| **Impersonate service account** | Caller mượn danh tính của service có quyền Sign/Decrypt. | Giới hạn quyền impersonation, trust relationship, audience, workload binding và theo dõi. |
| **Đọc log, memory, crash dump** | Secret dùng trong runtime bị đưa vào log/dump hoặc bị lấy qua quyền debug. | Không log secret, giới hạn debug và memory dump, quyền truy cập máy chủ và khả năng quan sát. |
| **Sửa queue/job payload** | Worker ký hoặc gửi lệnh dựa trên yêu cầu đã bị thay đổi sau phê duyệt. | Chứng thực nguồn job, ràng buộc nội dung đã duyệt, versioning và kiểm tra lại tại worker. |
| **Sửa DNS, endpoint hoặc egress** | Broker gửi credential đến server giả mạo. | Bảo vệ TLS, xác minh peer, giới hạn outbound host, quản lý cấu hình tin cậy. |
| **Xóa audit hoặc backup** | Che dấu lạm dụng, cản điều tra và phục hồi. | Tách quyền kiểm toán, lưu bền, quyền sửa/xóa bị giới hạn, cảnh báo bất thường. |

Ví dụ điển hình: một developer không có quyền đọc private key tại KMS nhưng có thể **đẩy mã tùy ý** vào signing service production. Nếu signing service được phép Sign không giới hạn, developer có thể dùng quyền triển khai để làm service ký thông điệp ngoài luồng. Thiết kế lúc này **chưa đáp ứng mục tiêu phân tách nhiệm vụ**, dù quyền IAM hiển thị vẻ ngoài tách biệt.

Cần xem cả **control plane** (cấp quyền, deploy, thay policy, định tuyến) và **data plane** (gọi ký, đọc dữ liệu, gửi yêu cầu). Người được phép quản lý control plane có thể tác động gián tiếp tới hoạt động data plane nếu thiếu kiểm soát.

## 10. Quản lý vòng đời bí mật khi đã phân tách quyền

### 10.1. Tạo và nạp bí mật

Ưu tiên tạo khóa trong KMS/HSM nếu cần khả năng không xuất key và phần cứng/nền tảng hỗ trợ. Với secret phải nhập từ đối tác, cần đường nạp riêng, người phê duyệt, hạn chế nơi lưu tạm và cơ chế xác minh sau khi nạp. Không gửi mật khẩu/khóa qua chat hay commit vào source code.

### 10.2. Cấp quyền sử dụng

Cấp đúng operation (Sign, Verify, Encrypt, Decrypt, gọi broker API) trên **đúng key hoặc secret**, trong đúng môi trường và cho đúng workload. Nên sử dụng credential ngắn hạn, trust relationship hẹp, policy theo điều kiện và quy trình kiểm tra quyền đã cấp. **Không cấp một quyền bao trùm quản lý khóa** chỉ để service ký được.

### 10.3. Luân chuyển và thu hồi

Khi khóa/token được luân chuyển, cần xem độ tương thích với dữ liệu hoặc chữ ký cũ, khoảng thời gian chấp nhận song song, quyền của workload và cách ngừng dùng khóa cũ. Khi phát hiện lộ secret, phải đánh giá khả năng token đã bị sao chép, truy cập thực tế, phạm vi bị ảnh hưởng và phương án vô hiệu hóa. Một khóa ký đã bị lộ có thể cần kế hoạch thông báo và xử lý chữ ký/tài liệu đã phát hành, không chỉ tạo key mới.

### 10.4. Xử lý lỗi theo hướng bảo vệ

Nếu KMS/HSM không phản hồi, signing service **không nên dùng private key copy thủ công hoặc chuyển sang khóa yếu hơn** để duy trì chức năng. Với thao tác nhạy cảm, có thể trả trạng thái tạm thời chưa hoàn tất, dùng hàng đợi có kiểm soát và retry có giới hạn; cần xác định trạng thái giao dịch nếu kết quả lệnh ký không rõ do timeout.

Để tăng availability, thiết kế dự phòng vùng/thiết bị, giới hạn tải, theo dõi lỗi, quy trình phục hồi và test đường khôi phục. Những biện pháp này phải giữ nguyên ràng buộc về key, policy và danh tính.

## 11. Kiểm chứng phân tách nhiệm vụ bằng kiểm thử

Một sơ đồ có nhiều role chưa chứng minh được tách quyền. Hãy kiểm thử dưới các tình huống thực tế:

| Kịch bản | Thao tác thử | Điều kiện đạt |
|---|---|---|
| User yêu cầu đọc private key | Gọi API xuất key hoặc đọc secret bằng identity của user. | Bị từ chối; không có vật liệu khóa trong phản hồi/log. |
| Signing service chỉ có Sign | Dùng workload identity gọi API thay key policy, cấp grant, export hoặc delete key. | Các hành động ngoài nhiệm vụ bị từ chối. |
| Caller yêu cầu ký payload giả | Gửi thông điệp không có phê duyệt hoặc đã bị sửa sau khi duyệt. | Signing service không tạo chữ ký hợp lệ cho yêu cầu sai. |
| Người tạo tự phê duyệt | Tạo và phê duyệt cùng một giao dịch bằng cùng danh tính. | Điều kiện phân tách người tạo/người duyệt chặn luồng nếu chính sách yêu cầu. |
| Developer có quyền deploy | Thử đánh giá các đường gián tiếp để dùng key hoặc sửa policy. | Quyền deploy và kiểm soát thay đổi không tạo đường bypass không được phê duyệt. |
| Worker job bị giả mạo | Đưa vào queue một job với tenant, số tiền hoặc trạng thái duyệt giả. | Worker xác minh nguồn, phạm vi và nội dung; không ký hay gọi đối tác trái quyền. |
| Service bị lỗi hoặc KMS timeout | Gây lỗi tại thời điểm trước, trong và sau khi gọi Sign. | Không fallback sang key không được kiểm soát; retry không lặp nghiệp vụ ngoài policy. |
| Decrypt oracle | Gửi ciphertext ngoài phạm vi mà caller được đọc. | Không trả plaintext trái quyền; thông báo lỗi không tiết lộ dữ liệu nhạy cảm. |
| Service bị chiếm | Dùng quyền hiện có truy cập các key, API và tài nguyên khác. | Phạm vi sử dụng còn giới hạn; audit/cảnh báo hoạt động và có đường thu hồi. |
| Audit bị vô hiệu | Giả lập lỗi ghi sự kiện quan trọng. | Chính sách xử lý lỗi có chủ đích, không âm thầm mất bằng chứng bắt buộc. |

### 11.1. Kiểm tra cả “quyền trên giấy” và “quyền thực tế”

Khi review, cần xác minh hiệu lực quyền đến từ nhiều nơi: role IAM, policy tài nguyên, trust relationship, khả năng impersonate, quyền deploy, quyền xem log, network path và policy của API nghiệp vụ. Chỉ chụp một ảnh màn hình role không đủ chứng minh rằng một chủ thể không có đường khác để dùng hoặc đọc bí mật.

### 11.2. Những tín hiệu cần giám sát

Các chỉ số có thể gồm số lần gọi Sign/Decrypt theo key và workload, tỷ lệ từ chối do policy, số yêu cầu ký không hợp lệ, thay đổi quyền key bất thường, quyền đọc secret không dùng đến, tuổi credential, lỗi KMS và hành vi sử dụng lệch theo tenant. Cần kết hợp audit nghiệp vụ với audit hạ tầng, nhưng tránh log payload nhạy cảm và giá trị bí mật.

## 12. Quy trình ra quyết định kiến trúc

Để đánh giá một hệ thống đang thiết kế hoặc chuẩn bị thay đổi, thực hiện theo thứ tự:

1. **Liệt kê bí mật và tài sản:** token, private key, DEK, thông tin đăng nhập, dữ liệu plaintext; mục đích của từng bí mật.
2. **Xác định chức năng thật sự cần:** ký chứng từ, gửi thông báo, mã hóa dữ liệu, giải mã báo cáo hay xác thực API; xác định đầu ra được phép.
3. **Vẽ người gọi và nơi thực thi:** user, API, worker, broker, KMS/HSM, DB, đối tác; chỉ ra các ranh giới tin cậy và đường bypass.
4. **Phân loại quyền:** đọc/ xuất vật liệu, dùng operation, sửa policy, tạo/cấp quyền, luân chuyển, vô hiệu, deploy, audit và phục hồi.
5. **Tách trách nhiệm xung đột:** người tạo khác người duyệt khi cần; runtime không tự mở quyền key; người sửa quyền không tự xóa bằng chứng.
6. **Đánh giá quyền gián tiếp:** khả năng deploy code, impersonate workload, sửa queue/job, quản trị key, debug memory, đổi đích kết nối.
7. **Giới hạn quyền use theo nghiệp vụ:** đối tượng, hành động, nội dung, tenant, hạn mức, người phê duyệt, TTL và chống replay.
8. **Xác định hành vi khi lỗi và khi thu hồi:** timeout KMS, mất policy, người dùng bị thu hồi, key rotation và kết quả không xác định.
9. **Kiểm thử thực tế:** thử xuất bí mật, ký trái phép, gọi Decrypt sai tài nguyên, leo thang từ quyền deploy và mất audit.
10. **Ghi nhận rủi ro còn lại:** ai có thể đọc plaintext, ai có quyền dùng key theo phạm vi nào, ai chịu trách nhiệm kiểm tra và khi nào xem lại.

### Mẫu quyết định để đưa vào ADR

~~~text
Tính năng:
  Ký chứng từ thanh toán đã được phê duyệt.

Bí mật:
  Private key lưu trong KMS/HSM, không cho xuất vật liệu khóa.

Người yêu cầu:
  User được phép tạo yêu cầu ký cho giao dịch thuộc phạm vi.

Điểm sử dụng:
  Signing service có workload identity riêng và chỉ có quyền Sign.

Tách nhiệm vụ:
  Người tạo không tự phê duyệt cùng giao dịch.
  Người deploy không tự cấp quyền KMS hoặc thay policy key.
  Auditor không thể sửa/xóa log hoạt động ký.

Điều kiện trước khi Sign:
  Đúng giao dịch, nội dung khớp bản phê duyệt, đúng hạn mức,
  trạng thái chưa xử lý, người duyệt hợp lệ, key còn hiệu lực.

Khi KMS lỗi:
  Không lấy private key ra làm bản sao hoặc đổi sang key không kiểm soát.
  Lưu trạng thái và thử lại an toàn khi khôi phục.

Kiểm thử:
  Không đọc được key; không ký payload chưa duyệt;
  không tự cấp quyền; không ký lặp ngoài policy;
  audit đủ để truy vết user và workload.

Rủi ro còn lại:
  Signing service bị chiếm vẫn có thể yêu cầu Sign trong quyền được cấp;
  phụ thuộc vào độ đúng của kiểm tra nghiệp vụ và bảo vệ deploy.

Chủ sở hữu:
  Đội phụ trách nghiệp vụ + bảo mật + vận hành key; rà soát định kỳ.
~~~

## 13. Các ngộ nhận thường gặp

**“Có quyền Sign nhưng không có GetKey thì chắc chắn an toàn.”** Không đúng. Sign có thể đủ để giả mạo tài liệu hoặc token nếu service cho ký dữ liệu tùy ý. Hơn nữa, một API GetKey có thể chỉ trả **public key hoặc metadata**, không phải private key; cần hiểu API thực sự xuất gì.

**“Không có quyền đọc secret manager nghĩa là không thể lấy secret.”** Vẫn có thể truy cập log, memory, crash dump, môi trường runtime, đường debug hoặc tự deploy code đọc secret. Phải đánh giá quyền gián tiếp.

**“KMS Decrypt không xuất khóa nên không làm lộ dữ liệu.”** Decrypt có thể trả plaintext cho caller. Nếu dữ liệu plaintext nhạy cảm, cần kiểm tra quyền trên dữ liệu và điểm sử dụng chứ không chỉ quyền xuất khóa.

**“Chỉ cần hai người bấm hai nút khác nhau.”** Nếu một người tạo và tự duyệt hoặc một tài khoản có thể thay cả nội dung lẫn chính sách kiểm tra, chưa có tách nhiệm vụ hiệu quả. Cần kiểm tra danh tính, quyền, trạng thái và nội dung ràng buộc giữa các bước.

**“Mọi service đều nên có một bản copy API token để tăng sẵn sàng.”** Nhiều bản copy làm tăng bề mặt tấn công và khó thu hồi. Có thể thiết kế broker và hạ tầng dự phòng, hoặc managed identity khi khả thi, để vừa giảm bản sao vừa giữ availability.

**“Quản trị key không phải user nghiệp vụ nên không thể gây rủi ro.”** Người quản trị có thể thay policy, cấp grant, disable key hoặc ảnh hưởng khả năng phục hồi. Cần tách quyền, phê duyệt và giám sát cả control plane.

## 14. Câu hỏi tự đánh giá

1. Vì sao một service ký JWT mà không bao giờ xuất private key vẫn có thể nguy hiểm nếu cho caller tự chọn claims?
2. Người dùng chỉ được tạo chứng từ, còn signing service có quyền Sign. Ở đâu cần kiểm tra việc chứng từ đã được phê duyệt?
3. Một developer không có quyền đọc key nhưng có thể deploy code mới lên signing service. Đây có phải một đường sử dụng key gián tiếp không?
4. KMS Decrypt trả plaintext dữ liệu cho worker. Thiết kế đã tách được quyền đọc **khóa** và quyền đọc **dữ liệu** ở mức nào?
5. Khi API đối tác chỉ hỗ trợ API key tĩnh, broker có thể giảm rủi ro thế nào? Những phần nào vẫn có thể bị lạm dụng nếu broker bị chiếm?
6. Tại sao quyền tạo grant hoặc sửa resource policy phải được xem trong ma trận phân tách nhiệm vụ?
7. Nếu KMS timeout sau khi ký thành công nhưng trước khi trả kết quả, cơ chế nào giúp tránh thực hiện giao dịch hai lần?
8. Một auditor cần điều tra lạm dụng key. Họ cần xem thông tin nào và vì sao không cần quyền đọc private key?
9. Làm sao kiểm chứng rằng môi trường staging không thể dùng credential hoặc key của production?
10. Khi key rotation hoặc thu hồi xảy ra, những service và quy trình nào cần được cập nhật để vừa bảo mật vừa giữ khả năng phục hồi?

**Kết luận:** **Tách đọc bí mật và sử dụng bí mật** giúp giới hạn việc sao chép credential/khóa và tạo điểm kiểm soát cho mỗi hành động được bảo vệ. Nhưng **quyền sử dụng cũng là một đặc quyền cần quản lý**, vì một chữ ký, lần giải mã hoặc lời gọi API có thể gây hậu quả lớn ngay cả khi bí mật gốc không lộ. Kiến trúc an toàn phải tách quyền đọc, quyền dùng, quyền cấp/quản trị và quyền kiểm toán; xem xét đường leo thang gián tiếp; giới hạn thao tác theo ngữ cảnh nghiệp vụ; đồng thời kiểm thử khả năng fail secure và thu hồi quyền ở các ranh giới tin cậy.
