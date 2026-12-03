# Tránh custom crypto và custom auth

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **economy of mechanism**: giữ cơ chế bảo mật nhỏ, dễ hiểu, ít trạng thái và có khả năng kiểm chứng; phân biệt **đơn giản** với **đơn giản hóa bỏ kiểm soát**.
2. Nhận ra các dấu hiệu rủi ro khi tự tạo thuật toán mật mã, giao thức mã hóa, cơ chế đăng nhập, định dạng token hoặc quy trình quản lý phiên.
3. Chọn giải pháp dựa trên tiêu chuẩn, thư viện và dịch vụ đáng tin cậy cho mật mã, xác thực, phân quyền và quản lý khóa.
4. Thiết kế ranh giới tin cậy giữa ứng dụng, identity provider, resource server và kho dữ liệu; bảo đảm **xác thực đúng chưa đồng nghĩa được cấp quyền**.
5. Xử lý lỗi theo hướng an toàn, thiết kế kiểm thử âm tính, kiểm soát cấu hình/phiên bản, đánh giá phương án thay thế cơ chế tự phát triển trước khi triển khai.

## 1. Economy of mechanism: ít cơ chế hơn, nhưng không ít bảo vệ hơn

**Economy of mechanism** là nguyên tắc thiết kế khuyến khích các cơ chế bảo vệ **đơn giản, tối thiểu, nhất quán và đủ nhỏ để có thể hiểu, đánh giá và kiểm thử**. Nó không bảo rằng mọi hệ thống phải ít dòng mã nhất hoặc phải bỏ kiểm tra bảo mật để tăng tốc.

Một cơ chế chứa quá nhiều trường hợp đặc biệt, cách cấp quyền và đường xử lý lỗi sẽ tạo ra những trạng thái khó dự đoán. Càng khó hiểu hành vi, càng dễ có nhánh bỏ qua xác thực, sử dụng khóa sai, quên kiểm tra quyền hoặc xử lý ngoại lệ theo hướng cấp quyền.

**Ví dụ:** một đội phát triển muốn bảo vệ API, nên tự viết:

- Một hàm “mã hóa” mật khẩu trước khi lưu database.
- Một token đăng nhập bằng chuỗi ghép từ email và thời gian.
- Một chữ ký request dùng thuật toán băm với khóa bí mật do nhóm tự lựa chọn cách ghép.
- Một cơ chế làm mới phiên, thu hồi token và trao đổi danh tính giữa các dịch vụ.

Hệ thống có vẻ nhỏ và dễ kiểm soát lúc ban đầu. Nhưng đội phát triển vừa trở thành người thiết kế **thuật toán, giao thức, lưu trữ khóa, vòng đời phiên, xác minh danh tính và xử lý lỗi**. Mỗi thành phần có các giả định an toàn riêng và có thể bị khai thác khi tương tác.

Thiết kế theo economy of mechanism thường chọn một **giao thức xác thực đã được chuẩn hóa và triển khai tốt**, một thư viện hoặc dịch vụ mật mã đáng tin cậy, cộng với một lớp chính sách nghiệp vụ rõ ràng và nhỏ ở ứng dụng. Điều này giúp tập trung công sức vào điều thực sự đặc thù: *ai được làm gì trên tài nguyên nào*.

> **Thông điệp chính:** Đừng tự phát minh cơ chế bảo mật nền tảng khi đã có giao thức và thư viện được cộng đồng chuyên môn đánh giá. Hãy giảm mã bảo mật tự viết, **nhưng vẫn giữ các kiểm soát cần thiết tại ranh giới tin cậy**.

## 2. Ba vấn đề khác nhau: mật mã, xác thực và phân quyền

Nhiều lỗi bắt đầu từ việc dùng một công nghệ để giải quyết nhầm bài toán.

| Bài toán | Câu hỏi | Cơ chế thường phù hợp | Điều cơ chế đó không tự bảo đảm |
| --- | --- | --- | --- |
| **Mật mã (cryptography)** | Dữ liệu có được giữ bí mật/toàn vẹn/xác thực bằng khóa phù hợp không? | TLS, AEAD, MAC, chữ ký số, KMS, thư viện đã kiểm định | Không quyết định người dùng nào được xem tài liệu |
| **Xác thực (authentication, AuthN)** | Chủ thể đang gọi là ai; bằng chứng danh tính có hợp lệ không? | Identity provider, OIDC, phiên đã xác minh, xác thực workload | Không có nghĩa chủ thể được phép thao tác với mọi tài nguyên |
| **Phân quyền (authorization, AuthZ)** | Chủ thể đã xác thực được làm gì với tài nguyên cụ thể, trong ngữ cảnh nào? | Chính sách tại resource server; RBAC/ABAC hoặc mô hình quyền phù hợp | Không thay thế việc xác minh danh tính hoặc mã hóa dữ liệu |

Ví dụ, một JWT có chữ ký hợp lệ chỉ cho biết token được xác minh theo **những điều kiện tin cậy nhất định**. Nếu token dành cho dịch vụ khác, đã hết hạn hoặc không có quyền đọc tài liệu đang yêu cầu, API vẫn phải từ chối.

Một kết nối HTTPS bảo vệ đường truyền nhưng không có nghĩa request bên trong được cấp quyền. Dữ liệu đã mã hóa ở database vẫn có thể bị lộ nếu ứng dụng giải mã rồi trả cho sai người dùng.

### 2.1. Vì sao “custom crypto” đặc biệt nguy hiểm?

Mật mã phụ thuộc nhiều điều kiện khó quan sát bằng thử nghiệm thông thường: nguồn ngẫu nhiên, nonce/IV, tính toàn vẹn, phân tách mục đích khóa, quản lý khóa, thông điệp lỗi và khả năng chống tấn công tương tác.

Một giải thuật “tự nghĩ ra” có thể vượt qua mọi unit test do nhóm viết mà vẫn có điểm yếu nền tảng. Ngay cả khi sử dụng thuật toán mạnh như AES, **sử dụng sai chế độ hoạt động hoặc vòng đời khóa** vẫn làm hệ thống mất an toàn.

### 2.2. Vì sao “custom auth” thường phình to ngoài dự kiến?

Đăng nhập tưởng là thao tác so sánh mật khẩu, nhưng một hệ thống thực tế còn có:

- Xác minh và quản lý danh tính; thay đổi email, khôi phục tài khoản, đăng nhập nhiều thiết bị.
- Xác thực tăng cường khi thao tác nhạy cảm, chống lạm dụng và chống chiếm tài khoản.
- Vòng đời phiên, cookie, token, logout, thu hồi và xoay vòng thông tin xác thực.
- Ủy nhiệm giữa client, identity provider và API; xử lý nhiều đối tượng nhận khác nhau.
- Tách tenant, phân quyền tài nguyên, ghi log và xử lý khi IdP không sẵn sàng.
- Chuyển đổi phiên bản giao thức, khóa ký, thư viện và các chính sách mới.

Nếu tự viết tất cả, nhóm phải duy trì một hệ thống an ninh chuyên biệt lâu dài. Đây không phải chi phí chỉ phát sinh ở lần triển khai đầu tiên.

## 3. Quy tắc thực dụng: tái sử dụng cơ chế, tự viết chính sách nghiệp vụ

Không có nghĩa tuyệt đối không được viết **bất kỳ đoạn code** nào liên quan mật mã hoặc xác thực. Ứng dụng vẫn phải cấu hình, gọi thư viện, xác minh kết quả và áp dụng quyền cho tài nguyên cụ thể.

Ranh giới nên đặt như sau:

| Nên tái sử dụng | Ứng dụng vẫn phải quyết định |
| --- | --- |
| TLS stack được hỗ trợ; thư viện AEAD/chữ ký/MAC | Dữ liệu nào cần bảo vệ, khóa nào được dùng cho mục đích nào |
| Bộ sinh số ngẫu nhiên mật mã của hệ điều hành hoặc thư viện | Độ dài token, vòng đời, nơi lưu và phạm vi sử dụng |
| Thư viện băm mật khẩu chuyên dụng | Chính sách đăng ký/đổi mật khẩu, chống thử đoán và khôi phục tài khoản |
| OIDC/OAuth2 client và verifier đáng tin cậy | API nào cần đăng nhập, quyền đối với tenant/tài liệu, yêu cầu xác thực tăng cường |
| IdP hoặc nền tảng quản lý phiên được đánh giá | Thời hạn phiên, dữ liệu nào gắn với phiên, điều kiện thu hồi và log |
| KMS/secret manager và cơ chế workload identity | Ai được gọi sử dụng khóa, giới hạn môi trường/tài nguyên, kế hoạch xoay vòng |

Đôi khi tổ chức thực sự cần một giao thức mới hoặc cách tích hợp đặc thù. Khi đó phải xác định đây là **công việc nghiên cứu và đánh giá bảo mật riêng**, có chuyên gia phù hợp, mô hình đe dọa, kiểm chứng độc lập và kế hoạch bảo trì; không coi nó là một hàm tiện ích có thể hoàn thành theo cảm tính.

## 4. Sơ đồ tin cậy: giảm logic tự chế ở ứng dụng

Giả sử một ứng dụng web quản lý tài liệu cho nhiều tổ chức. Một kiến trúc thường dễ kiểm chứng hơn việc mỗi microservice tự thực hiện toàn bộ quy trình đăng nhập:

```mermaid
flowchart LR
    U["Người dùng / trình duyệt"]
    BFF["Web backend / BFF<br/>quản lý phiên"]
    IDP["Identity Provider<br/>OIDC, xác thực người dùng"]
    API["Document API<br/>phân quyền theo tài nguyên"]
    DB[("Kho tài liệu<br/>giới hạn tenant và quyền")]
    KMS["KMS / Secret Manager<br/>quản lý khóa và secret"]
    AUDIT[("Audit store<br/>quyền ghi có kiểm soát")]

    U -->|"HTTPS + session an toàn"| BFF
    BFF <-->|"OIDC qua thư viện được hỗ trợ"| IDP
    BFF -->|"Danh tính/yêu cầu được xác minh"| API
    API -->|"Kiểm tra quyền và phạm vi tenant"| DB
    API -->|"Sử dụng khóa theo mục đích"| KMS
    API -.->|"Sự kiện không chứa secret"| AUDIT
```

**Những ranh giới phải kiểm tra:**

1. **Trình duyệt → backend:** dữ liệu client là không đáng tin cậy; xác thực phiên, chống CSRF khi dùng cookie, kiểm soát input và hành động nhạy cảm.
2. **Backend → IdP:** dùng thư viện giao thức đúng vai trò client, xác minh kết quả của flow và đối tượng nhận. Không tự tin một giá trị danh tính gửi trong query string.
3. **Backend → API:** phải có cơ chế tin cậy để API biết người dùng/workload nào gọi và scope của ngữ cảnh; không đơn thuần tin một HTTP header mà client có thể đặt.
4. **API → dữ liệu:** kiểm tra quyền với **đối tượng cụ thể**, ràng buộc tenant ở nơi truy cập; credential DB không nên là tài khoản quản trị toàn bộ dữ liệu.
5. **API → KMS:** API được phép dùng những khóa cần thiết, không mặc nhiên có quyền xuất hoặc xóa toàn bộ khóa.
6. **API → audit:** tài khoản ứng dụng không được tự xóa toàn bộ dấu vết hoạt động nhạy cảm.

Sơ đồ không có nghĩa IdP và KMS tự động bảo đảm ứng dụng an toàn. Chúng là các phụ thuộc bảo mật trọng yếu phải được cấu hình, phân quyền, quan sát và kiểm tra theo **trạng thái thực tế sau triển khai**.

## 5. Tránh tự tạo thuật toán hoặc giao thức mã hóa

### 5.1. Những mẫu thiết kế có rủi ro cao

| Ý tưởng tự chế | Vấn đề nền tảng |
| --- | --- |
| XOR dữ liệu với khóa hoặc cộng/trừ ký tự rồi gọi là “mã hóa” | Không được thiết kế để chống tấn công mật mã hiện đại |
| Tự ghép hash của mật khẩu và timestamp làm khóa mã hóa | Chất lượng khóa phụ thuộc dữ liệu dễ đoán, thiếu KDF phù hợp |
| Mã hóa mà không xác minh tính toàn vẹn | Dữ liệu có thể bị sửa theo cách ứng dụng không phát hiện |
| Tái sử dụng nonce/IV trái yêu cầu của chế độ mã hóa | Có thể phá vỡ những bảo đảm bảo mật quan trọng |
| Tự viết thuật toán ký thay vì dùng thư viện chuẩn | Dễ sai định dạng, encoding, khóa, so sánh hoặc xử lý biên |
| Dùng một khóa cho mọi mục đích và mọi tenant | Một lần lộ khóa có thể ảnh hưởng dữ liệu và chức năng rộng |
| Tự phát minh “TLS nhẹ” trên HTTP thường | Bỏ qua xác minh chứng chỉ, danh tính endpoint, tính toàn vẹn hoặc chống replay |

Chọn thuật toán chỉ là **một phần** của thiết kế. Cần quản lý khóa, chính sách truy cập, cách chuyển dữ liệu, lỗi giải mã, metadata và những đường khác có thể đọc bản rõ.

### 5.2. Chọn primitive phù hợp theo mục tiêu

| Nhu cầu | Hướng tiếp cận nên ưu tiên | Ghi chú |
| --- | --- | --- |
| Kết nối client–server hoặc service–service | TLS được thư viện/nền tảng hỗ trợ và xác minh endpoint đúng | Không vô hiệu kiểm tra chứng chỉ để “chạy tạm” |
| Mã hóa dữ liệu và kiểm tra toàn vẹn | AEAD qua thư viện đáng tin cậy, ví dụ AES-GCM hoặc ChaCha20-Poly1305 khi phù hợp | Tuân thủ yêu cầu nonce và cách quản lý khóa của thư viện |
| Lưu mật khẩu người dùng | Thuật toán băm mật khẩu chuyên dụng, ví dụ Argon2id khi môi trường hỗ trợ và được cấu hình phù hợp | Băm mật khẩu khác với mã hóa có thể giải mã |
| Ký hoặc xác minh thông điệp | Thư viện chữ ký số/MAC theo tiêu chuẩn và định dạng được phê duyệt | Phân biệt chữ ký, MAC và hash thông thường |
| Phát hành token bí mật | Nguồn ngẫu nhiên mật mã, token không thể đoán và được bảo vệ khi lưu | Không dùng Math.random hay timestamp làm toàn bộ bí mật |
| Quản lý khóa và rotation | KMS/HSM/secret manager phù hợp cùng IAM tối thiểu | Dịch vụ quản lý khóa không tự thay thế quyền ứng dụng |

**Quan trọng:** AES-GCM hoặc ChaCha20-Poly1305 cần sử dụng đúng theo API được cung cấp; nonce không được lặp theo cách vi phạm bảo đảm của thuật toán. Với các hệ thống có nhiều tiến trình cùng mã hóa, chiến lược cấp nonce, giới hạn số bản mã, quản lý khóa và rotation phải được giải quyết theo tài liệu của thư viện/nhà cung cấp, không tự thiết kế bằng một bộ đếm cục bộ thiếu đồng bộ.

AEAD cung cấp xác thực tính toàn vẹn **của bản mã và dữ liệu liên kết được bảo vệ**, chứ không xác thực người dùng cuối hay quyết định quyền của người gọi. Những vấn đề đó thuộc lớp AuthN/AuthZ.

### 5.3. Băm mật khẩu không giống băm tài liệu

Hash thông thường như SHA-256 có thể hữu ích cho kiểm tra nội dung theo mục đích phù hợp nhưng **không nên dùng trực tiếp để lưu mật khẩu**. Mật khẩu con người thường có entropy thấp; hash nhanh hỗ trợ kẻ tấn công thử đoán số lượng lớn khi database bị lộ.

Một cơ chế lưu mật khẩu được thiết kế đúng thường:

- Dùng thư viện băm mật khẩu chuyên dụng và cấu hình chi phí phù hợp môi trường.
- Dùng salt ngẫu nhiên riêng cho từng mật khẩu theo cách thư viện hỗ trợ; lưu định dạng hash có thông số cần thiết để xác minh.
- Không lưu plaintext hoặc mật khẩu đã “mã hóa” bằng khóa dùng chung để sau này giải mã.
- Giới hạn đăng nhập thử sai, theo dõi lạm dụng, bảo vệ quy trình đổi và đặt lại mật khẩu.
- Xem xét rehash khi thuật toán/tham số cũ cần nâng cấp; không ép mọi người dùng đặt lại mật khẩu tùy tiện nếu có con đường chuyển đổi an toàn.

Không tự chế bằng `SHA256(password + salt)` hoặc lặp SHA-256 một số lần tùy ý rồi coi là tương đương thuật toán băm mật khẩu chuyên dụng. Nếu dùng pepper như lớp bổ sung, phải có quản lý bí mật và vòng đời rõ; pepper không thay thế salt và thuật toán băm mật khẩu phù hợp.

## 6. Mẫu mã: gọi thư viện thay vì tự tạo primitive

Đoạn TypeScript sau thể hiện **ranh giới trách nhiệm**, không phải code hoàn chỉnh có thể copy trực tiếp vào production. `passwordHasher` là lớp bao quanh thư viện băm mật khẩu đáng tin cậy đã chọn, được cấu hình theo chính sách tổ chức.

```ts
type PasswordHasher = {
  hash(password: string): Promise<string>;
  verify(storedHash: string, password: string): Promise<boolean>;
  needsRehash(storedHash: string): boolean;
};

async function registerUser(
  email: string,
  password: string,
  passwordHasher: PasswordHasher
): Promise<void> {
  // Trước bước này: kiểm tra đầu vào và chính sách đăng ký/tài khoản.
  const storedHash = await passwordHasher.hash(password);

  // Lưu dạng hash do thư viện trả về; không ghi password vào log.
  await userRepository.create({
    normalizedEmail: normalizeEmailForLookup(email),
    passwordHash: storedHash
  });
}

async function verifyLoginPassword(
  userId: string,
  candidatePassword: string,
  passwordHasher: PasswordHasher
): Promise<boolean> {
  const user = await userRepository.findById(userId);
  if (!user) return false;

  const valid = await passwordHasher.verify(
    user.passwordHash,
    candidatePassword
  );
  if (!valid) return false;

  if (passwordHasher.needsRehash(user.passwordHash)) {
    const strongerHash = await passwordHasher.hash(candidatePassword);
    await userRepository.updatePasswordHashSafely(
      user.id, user.passwordHash, strongerHash
    );
  }
  return true;
}
```

Trong hệ thống thực, còn cần chống dò tài khoản, rate limit, xử lý cạnh tranh khi cập nhật hash, chuẩn hóa đầu vào phù hợp, chính sách phiên và những đường khôi phục tài khoản. Một số thư viện tự cung cấp thao tác rehash hoặc có khả năng so sánh không làm lộ trạng thái; phải đọc hợp đồng và áp dụng đúng.

**Điều cần học:** ứng dụng quyết định *khi nào lưu/xác minh mật khẩu* và *chính sách nghiệp vụ*, còn tính đúng đắn của primitive băm mật khẩu nên do thư viện có hỗ trợ bảo mật đảm nhận.

### 6.1. Mẫu mã không an toàn

```ts
// Sai về nguyên tắc: hash nhanh không phù hợp để lưu mật khẩu.
function insecurePasswordHash(password: string): string {
  return sha256(password);
}

// Sai: token có thể đoán khi chỉ dựa vào timestamp và mã người dùng.
function insecureResetToken(userId: string): string {
  return base64Encode(userId + ":" + Date.now());
}
```

`sha256` và `base64Encode` trong ví dụ là tên hàm minh họa. **Base64 là mã hóa biểu diễn, không phải biện pháp bảo mật**. Một reset token cần được sinh bằng nguồn ngẫu nhiên mật mã, có thời hạn, phạm vi sử dụng, khả năng vô hiệu và được kiểm soát khi lưu/xác minh; không nên tự ghép các trường có thể suy đoán.

## 7. Mã hóa dữ liệu: để dịch vụ hoặc thư viện chuyên dụng làm phần khó

Một ứng dụng có thể cần mã hóa tài liệu lưu trữ. Cách giảm cơ chế tự phát triển là dùng dịch vụ lưu trữ cung cấp mã hóa được cấu hình đúng hoặc thư viện AEAD cùng KMS/secret manager theo chính sách quản lý khóa.

### 7.1. Ví dụ envelope encryption ở mức kiến trúc

```mermaid
sequenceDiagram
    participant APP as Document Service
    participant KMS as Key Management Service
    participant ENC as Thư viện AEAD
    participant STORE as Object Store

    APP->>KMS: Yêu cầu vật liệu khóa dữ liệu theo chính sách
    KMS-->>APP: Khóa dữ liệu và bản được bảo vệ theo API KMS
    APP->>ENC: Mã hóa với nonce phù hợp và dữ liệu liên kết
    ENC-->>APP: Ciphertext + authentication tag + metadata cần thiết
    APP->>STORE: Lưu ciphertext và metadata không bí mật cần thiết
    Note over APP,KMS: Quyền sử dụng khóa giới hạn theo workload và mục đích
```

Đây là **luồng khái niệm**: nhiều dịch vụ KMS hỗ trợ tạo khóa dữ liệu hoặc thực hiện mã hóa trực tiếp theo các API khác nhau. Nhóm phải dùng API, định dạng bản mã và chính sách được hỗ trợ thay vì tự phát minh envelope format hoặc giao thức trao đổi khóa không được review.

Cần đặc biệt xác định:

- **Ranh giới dữ liệu bản rõ:** tại đâu dữ liệu được giải mã, ai có quyền đọc bản rõ, dữ liệu tạm có được xóa/bảo vệ không?
- **Quyền KMS:** dịch vụ có thể yêu cầu giải mã khóa cho mọi tenant hay chỉ tài nguyên cần thiết?
- **Metadata:** thuật toán, phiên bản và thông tin giải mã được lưu như thế nào để không tự tạo sự mơ hồ?
- **Integrity:** lỗi xác thực bản mã phải từ chối sử dụng dữ liệu, không trả dữ liệu sai hoặc thử đường giải mã kém an toàn.
- **Rotation:** thay khóa theo quy trình; thử phục hồi dữ liệu cũ và xử lý khóa đã lộ.
- **Backup/khôi phục:** bản sao lưu, quyền xóa, bản sao khóa và cơ chế phục hồi không nằm hoàn toàn dưới một credential của ứng dụng.

Đừng tự động ghi bản rõ ra log khi giải mã thất bại để phục vụ debug. Và không dùng mật mã để che lấp lỗi phân quyền: nếu API đọc được bản rõ từ kho mã hóa, API vẫn phải kiểm tra người nhận có quyền trước khi trả dữ liệu.

## 8. Tránh custom auth: chọn đúng giao thức và thành phần

Một lựa chọn phổ biến cho **đăng nhập người dùng** là dùng identity provider hỗ trợ **OpenID Connect (OIDC)**, xây trên nền OAuth 2.0. Với ứng dụng web và nhiều client, flow và cơ chế bảo vệ cần chọn theo loại ứng dụng, thay vì tự tạo endpoint phát token và tự phát minh cách client tin vào token.

Phân biệt:

- **OIDC:** lớp danh tính dùng cho xác thực người dùng; ID token có vai trò thể hiện sự kiện xác thực cho client thích hợp.
- **OAuth 2.0:** khung ủy quyền truy cập tài nguyên, ví dụ client nhận quyền gọi API theo phạm vi đã được cấp.
- **Access token:** bằng chứng để resource server đánh giá quyền gọi API; có thể là token tự chứa hoặc token opaque, **không mặc định là JWT**.
- **Session cookie:** một cách giữ phiên cho trình duyệt; cần cấu hình thời hạn, bảo vệ cookie, chống CSRF khi thích hợp và thu hồi.

**Không dùng ID token như access token** để cấp quyền gọi API. ID token dành cho client (relying party) theo giao thức OIDC; API phải kiểm tra loại token/bằng chứng phù hợp với **đối tượng nhận** của mình.

### 8.1. Authorization Code Flow và PKCE

Trong những trường hợp được hỗ trợ, dùng Authorization Code Flow với **PKCE** giúp ràng buộc quá trình đổi authorization code theo giao thức. Với client công khai (không giữ được client secret), PKCE đặc biệt quan trọng; client có khả năng giữ bí mật cũng có thể sử dụng PKCE theo hướng dẫn của nhà cung cấp và thư viện.

Những bước này phải do thư viện giao thức đáng tin cậy đảm nhận:

1. Ứng dụng tạo request đăng nhập kèm tham số chống giả mạo và liên kết với phiên phù hợp.
2. Người dùng xác thực với IdP.
3. IdP trả authorization code về redirect URI đã đăng ký.
4. Client dùng cơ chế phù hợp, gồm PKCE, để đổi code tại token endpoint.
5. Client xác minh kết quả theo hợp đồng OIDC, sau đó thiết lập phiên phù hợp cho ứng dụng.

Không tự bỏ kiểm tra `state`, `nonce` (khi flow yêu cầu), redirect URI hoặc đối tượng nhận với lý do “đã chạy HTTPS”. Không ghi token, authorization code hoặc secret vào URL/log ngoài những gì giao thức và cơ chế bảo vệ cho phép.

### 8.2. Mẫu luồng đăng nhập và gọi API

```mermaid
sequenceDiagram
    participant U as Browser
    participant WEB as Web Backend / BFF
    participant IDP as OIDC Provider
    participant API as Resource API

    U->>WEB: Truy cập chức năng yêu cầu đăng nhập
    WEB-->>U: Điều hướng đến IdP kèm state/PKCE đúng chuẩn
    U->>IDP: Xác thực người dùng
    IDP-->>WEB: Authorization code qua redirect đã đăng ký
    WEB->>IDP: Đổi code bằng cơ chế thư viện hỗ trợ
    IDP-->>WEB: Kết quả token phù hợp
    WEB->>WEB: Xác minh giao thức, tạo phiên an toàn
    WEB-->>U: Cookie phiên được bảo vệ
    U->>WEB: Yêu cầu đọc tài liệu
    WEB->>API: Yêu cầu mang danh tính/ủy nhiệm được xác minh
    API->>API: Xác thực token/phiên và phân quyền theo tài liệu/tenant
    API-->>WEB: Dữ liệu được phép hoặc lỗi từ chối
```

Sơ đồ chỉ là một **kiến trúc tham khảo**, không phải yêu cầu phải dùng BFF cho mọi ứng dụng. Mobile, SPA, server-rendered web, service-to-service và CLI có đặc tính lưu bí mật, phiên và token khác nhau. Hãy chọn flow, thư viện và mô hình lưu token theo threat model và tài liệu IdP tương ứng.

### 8.3. Không tự làm một “OIDC gần giống”

Các lỗi phổ biến khi tự xử lý giao thức gồm:

- Tin vào bất kỳ redirect hoặc tham số callback do client gửi.
- Chấp nhận ID token có `aud` của client khác hoặc token từ issuer khác.
- Bỏ kiểm tra chữ ký/hạn dùng vì “dù sao cũng qua HTTPS”.
- Dùng access token cho nhầm API, hoặc tin `scope` mà không kiểm tra tài nguyên thực.
- Giữ refresh token trong vị trí dễ bị script không đáng tin đọc nếu không có đánh giá rủi ro.
- Không vô hiệu phiên khi đổi mật khẩu, vô hiệu tài khoản hoặc thu hồi quyền theo chính sách.

Ngay cả khi có SDK, cấu hình sai issuer, audience, redirect URI, token storage hoặc quyền ở API vẫn có thể tạo lỗ hổng. **Tái sử dụng không loại bỏ trách nhiệm cấu hình và kiểm chứng.**

## 9. Xác minh token: thư viện làm phần mật mã, API làm phần chính sách

Một API nhận access token không nên tự cắt chuỗi JWT, base64-decode payload và tin nội dung mà không kiểm tra. **Giải mã nội dung base64url không phải xác minh chữ ký**.

Đoạn TypeScript sau là **mã giả giao diện thư viện**; tên hàm `trustedTokenVerifier.verify` biểu diễn thư viện/gateway xác minh token được cấu hình cho hệ thống cụ thể.

```ts
type VerifiedAccessToken = {
  subject: string;
  issuer: string;
  audience: string[];
  scopes: string[];
  tenantId: string; // Bắt buộc, được lấy từ ngữ cảnh token đã xác minh
};

type TokenVerifier = {
  verify(
    token: string,
    expected: { issuer: string; audience: string }
  ): Promise<VerifiedAccessToken>;
};

async function exportDocument(
  rawAccessToken: string,
  documentId: string,
  verifier: TokenVerifier
): Promise<DocumentExport> {
  // Thư viện/verifier xác minh chữ ký hoặc introspection, expiry,
  // issuer, audience, thuật toán được chấp nhận và các điều kiện token.
  const identity = await verifier.verify(rawAccessToken, {
    issuer: "https://idp.example.invalid/",
    audience: "document-api"
  });

  if (!identity.scopes.includes("document:export")) {
    throw new ForbiddenError();
  }

  // tenantId phải xuất phát từ ngữ cảnh đã được xác minh và phù hợp
  // chính sách; không nhận từ client rồi tự coi là đáng tin.
  const document = await documentRepository.findVisibleToTenant(
    documentId, identity.tenantId
  );
  if (!document) {
    throw new NotFoundError();
  }

  if (!(await documentPolicy.mayExport(identity.subject, document))) {
    throw new ForbiddenError();
  }

  return exportService.exportAuthorized(document);
}
```

**Cách hiểu ví dụ:**

1. Verifier đảm nhận **chứng minh token đáng tin** theo quy tắc đã cấu hình: issuer, audience, thời gian, chữ ký/nguồn khóa, thuật toán hoặc introspection tương ứng loại token.
2. Ứng dụng vẫn kiểm tra **scope phù hợp**, tài liệu và tenant cụ thể, quyền xuất dữ liệu và tình trạng đối tượng tại thời điểm thao tác.
3. Nếu IdP, verifier hoặc nguồn khóa bị lỗi, thao tác nhạy cảm không được tự động chuyển thành `ALLOW`.
4. Phải quy định hành vi khi quyền bị thu hồi nhưng token tự chứa vẫn còn hạn; có thể dùng TTL ngắn và cơ chế kiểm tra trạng thái/thu hồi phù hợp với rủi ro.
5. Phải phân biệt **issuer đáng tin** với endpoint do client tự cung cấp; không tải khóa xác minh từ nguồn tùy ý theo dữ liệu không đáng tin.

Một thư viện JWT vẫn có thể bị cấu hình sai nếu ứng dụng cho phép thuật toán không dự kiến, không xác minh audience hoặc tin những trường không có nguồn gốc được bảo vệ. Đừng “viết lại phần verify” chỉ để bỏ qua một lỗi cấu hình khó hiểu; hãy sửa chính sách và dùng API chuẩn của thư viện.

## 10. Phiên đăng nhập: càng ít “ngoại lệ thông minh” càng an toàn

Khi dùng phiên web dựa trên cookie, một thiết kế có thể dùng session identifier ngẫu nhiên mạnh và trạng thái phiên được quản lý ở phía server. Cookie của phiên cần cấu hình theo threat model, ví dụ:

```text
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Đây là **cấu hình minh họa**, không phải giá trị phiên thật. Prefix `__Host-` có những ràng buộc về `Secure`, `Path=/` và không có thuộc tính `Domain`; trình duyệt phải hỗ trợ và ứng dụng phải đặt cookie đúng cách. `SameSite=Lax` là một lớp hỗ trợ, **không thay thế đầy đủ bảo vệ CSRF** cho mọi nghiệp vụ.

Thiết kế phiên còn cần:

- Thời hạn tuyệt đối và/hoặc thời gian không hoạt động phù hợp với mức rủi ro.
- Đổi session identifier vào những thời điểm liên quan để giảm nguy cơ session fixation.
- Logout và thu hồi phiên có hiệu lực tại server nếu chính sách yêu cầu.
- Chống CSRF cho các thao tác thay đổi trạng thái khi mô hình phiên dựa vào cookie; kiểm tra Origin và/hoặc token CSRF theo thiết kế.
- Không đưa session ID/access token vào query string, analytics, log hoặc thông báo lỗi.
- Cấu hình cookie và cơ chế truy cập cross-site đúng với kiến trúc; không mở `SameSite=None` hoặc CORS credentials rộng chỉ để xử lý một lỗi tích hợp.

Một hệ thống có phiên “được mã hóa bằng thuật toán tự chế” nhưng không thể thu hồi, không kiểm tra CSRF và có quyền rộng **không an toàn hơn** một session manager tiêu chuẩn được cấu hình phù hợp.

## 11. Mật mã và auth cần giới hạn theo thời gian, tài nguyên và đặc quyền

Economy of mechanism không có nghĩa gom mọi quyền vào một khóa hoặc một API “cho đơn giản”. Cơ chế có thể được tái sử dụng, nhưng **chính sách và phạm vi phải tách biệt**:

| Tài sản | Thiết kế dễ gây xâm phạm diện rộng | Thiết kế giảm phạm vi |
| --- | --- | --- |
| Token truy cập | Một token dùng cho mọi API, mọi tenant, thời hạn dài | Audience, scope, expiry và kiểm tra quyền theo tài nguyên |
| Khóa mã hóa | Một master key có mặt trong tất cả container | KMS với danh tính, mục đích và quyền sử dụng khóa giới hạn |
| Mật khẩu người dùng | Hash nhanh tự viết, không có chính sách chống dò | Thư viện password hashing phù hợp, rate limit, xử lý khôi phục được kiểm soát |
| Phiên quản trị | Session không hết hạn, quyền admin thường trực | Xác thực mạnh, quyền có hạn, kiểm toán và thu hồi |
| Service-to-service | Một shared secret dùng chung mọi service | Workload identity hoặc cơ chế được quản lý với audience/scope rõ |
| Signed URL | Link được ghép từ user ID + timestamp | Cơ chế URL có chữ ký được hỗ trợ, scope hẹp, TTL và khả năng thu hồi theo nhu cầu |
| JWT | Tự parse và tin payload | Verifier chuẩn, nguồn khóa đáng tin và chính sách tài nguyên |

Hãy tránh **một điểm xâm phạm toàn diện**: một secret bị lộ không được mặc nhiên cấp quyền giải mã toàn bộ dữ liệu, giả mạo mọi user, thay IAM và xóa audit. Dùng nhiều lớp bảo vệ có mục tiêu rõ ràng, độc lập tương đối và kiểm thử được.

## 12. Các quyết định thường bị hiểu sai

### 12.1. “Thư viện chuẩn thì không cần xem xét gì nữa”

Sai. Một thư viện tốt vẫn cần cập nhật, cấu hình đúng, xác định thuật toán/phiên bản được phép, bảo vệ khóa và kiểm tra phản ứng khi lỗi. Hãy biết rõ ai chịu trách nhiệm phát hành bản vá, giám sát cảnh báo và kiểm thử khi nâng phiên bản.

### 12.2. “Chúng ta chỉ tự viết một lớp wrapper mỏng, nên không rủi ro”

Wrapper mỏng có thể hữu ích khi nó **giảm sự khác biệt cấu hình**. Nhưng nếu wrapper tự xử lý nonce, tự tạo định dạng token, tự quyết định thuật toán, nuốt ngoại lệ hoặc âm thầm cấp quyền, nó đã trở thành một giao thức bảo mật tự viết.

Wrapper đúng nên có giao diện nhỏ, kiểm tra đầu vào, giữ nguyên lỗi xác thực mật mã, gọi thư viện đúng hợp đồng, hạn chế thuật toán/cấu hình được phép và có kiểm thử âm tính.

### 12.3. “Mã hóa rồi thì không cần phân quyền”

Sai. Dữ liệu có thể được giải mã trong ứng dụng hoặc dịch vụ lưu trữ theo tài khoản hợp lệ. Nếu ứng dụng có thể truy cập mọi dữ liệu rồi trả cho sai user, mã hóa ở trạng thái lưu trữ không ngăn lộ thông tin.

### 12.4. “JWT có chữ ký hợp lệ nghĩa là có quyền”

Sai. Chữ ký chỉ là một điều kiện để xác minh nguồn và tính toàn vẹn của token. Phải kiểm tra issuer, audience, expiry và điều kiện cần thiết; rồi đánh giá quyền đối với **hành động và tài nguyên**. Các trường `role` hoặc `tenant_id` không phải chính sách hoàn chỉnh cho mọi endpoint.

### 12.5. “Tự làm auth để tránh phụ thuộc nhà cung cấp”

Tự xây một IdP hoặc giao thức không loại bỏ phụ thuộc; nó chuyển toàn bộ rủi ro vận hành và bảo mật sang đội phát triển. Nếu lo ngại vendor lock-in, hãy ưu tiên **giao thức tương tác chuẩn**, tách adapter tích hợp và chuẩn bị phương án di trú danh tính/phiên có kiểm soát, thay vì phát minh cơ chế xác thực mới.

### 12.6. “Nhiều lớp tự viết sẽ an toàn hơn”

Hai lớp cùng dựa trên secret, logic hoặc cơ chế cấp quyền lỗi có thể thất bại đồng thời. Defense in depth tốt không phải là ba lần parse cùng một token bằng ba hàm tự viết, mà là **các ranh giới thực thi độc lập**: xác minh token đáng tin, phân quyền ở resource server, giới hạn quyền database, bảo vệ khóa và kiểm toán.

## 13. Chọn thành phần bảo mật bằng tiêu chí có thể kiểm chứng

Khi phải chọn thư viện, IdP, KMS hoặc nền tảng quản lý phiên, dùng ma trận thay vì chọn theo số sao hoặc lời quảng cáo:

| Tiêu chí | Câu hỏi kiểm chứng |
| --- | --- |
| **Nhu cầu bảo mật** | Thành phần giải quyết đúng nhu cầu mã hóa, xác thực, phân quyền hay quản lý phiên nào? |
| **Tuân thủ giao thức** | Có dùng đúng chuẩn liên quan và flow phù hợp loại client không? Có kiểm thử tương tác không? |
| **Bảo trì** | Dự án còn được duy trì, có bản vá và thông báo lỗ hổng kịp thời không? |
| **API an toàn** | Mặc định từ chối cấu hình nguy hiểm, yêu cầu nonce/issuer/audience rõ, cung cấp primitive cấp cao phù hợp không? |
| **Quản lý khóa/secret** | Có hỗ trợ KMS, rotation, phân tách quyền và thu hồi không? |
| **Giới hạn quyền** | Có phân biệt dev, staging, production, workload và tenant không? |
| **Khả năng kiểm toán** | Có ghi nhận hành động quan trọng mà không lộ token hoặc bản rõ không? |
| **Phản ứng lỗi** | Hết hạn, sai chữ ký, mất IdP, mất KMS hoặc dữ liệu hỏng được từ chối an toàn như thế nào? |
| **Khả năng kiểm thử** | Có thể kiểm tra token sai, truy cập trái tenant, hết hạn và failover trong môi trường test không? |
| **Vận hành/migration** | Ai sở hữu cấu hình, patch, sao lưu, khôi phục và kế hoạch đổi nhà cung cấp? |

Tránh phụ thuộc vào một package không rõ nguồn gốc chỉ vì API tiện lợi. Nhưng cũng tránh tự copy mã thuật toán mật mã từ một bài blog vào production khi đã có thư viện hoặc dịch vụ đã được đánh giá.

## 14. Thiết kế hành vi lỗi: bảo vệ thay vì tự mở quyền

Các phụ thuộc bảo mật có thể mất kết nối, trả lỗi, hết hạn hoặc thay khóa. Cần quyết định trước hệ thống phản ứng như thế nào.

| Tình huống | Phản ứng nên áp dụng cho thao tác nhạy cảm | Sai lầm cần tránh |
| --- | --- | --- |
| Chữ ký hoặc MAC không hợp lệ | Từ chối; không sử dụng dữ liệu/token | Bỏ xác minh khi token “có vẻ hợp lệ” |
| Token sai issuer, audience hoặc thời hạn | Từ chối | Chỉ đọc payload rồi tin `sub` hoặc `role` |
| IdP không phản hồi trong lần đăng nhập mới | Không tự tạo phiên xác thực từ dữ liệu client | Bật “chế độ bỏ qua login” |
| API không xác minh được quyền | Không cấp quyền cho hành động nhạy cảm | `catch { return true; }` |
| KMS không giải mã được | Trả lỗi có kiểm soát, không phát bản rõ hoặc bản mã giả | Tự fallback sang lưu không mã hóa |
| Xác thực bản mã AEAD thất bại | Không sử dụng plaintext từ thông điệp không hợp lệ | Bỏ qua authentication tag để đọc cho được |
| Token đã thu hồi nhưng cache còn `ALLOW` | Thực thi chính sách độ mới/thu hồi đã thiết kế | Gia hạn cache vô điều kiện |
| Chứng chỉ TLS không được xác minh | Từ chối kết nối tới endpoint nhạy cảm | Tắt kiểm tra chứng chỉ trong production |
| Khóa ký được xoay | Tải và xác minh khóa từ nguồn tin cậy theo quy trình | Chấp nhận khóa do token tự chỉ định từ URL bất kỳ |
| Gặp cấu hình thuật toán không được phép | Từ chối cấu hình hoặc token | Để input không đáng tin quyết định thuật toán xác minh |

**Fail securely** không nhất thiết dừng toàn hệ thống. Ví dụ, nếu IdP lỗi, hệ thống vẫn có thể phục vụ tài nguyên công khai hoặc các request có trạng thái phiên hợp lệ theo chính sách sẵn có. Điều không được làm là biến **thiếu bằng chứng xác thực/quyền** thành **quyền mới**.

## 15. Kiểm thử ranh giới mật mã và AuthN/AuthZ

Một bài kiểm tra “đăng nhập thành công với đúng mật khẩu” chưa chứng minh giải pháp an toàn. Cần kiểm tra **điều kiện từ chối** và các tương tác giữa nhiều lớp.

### 15.1. Ma trận kiểm thử

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| Password hashing | Đăng ký, xác minh đúng/sai, nâng tham số hash | Không lưu plaintext, đúng mật khẩu được nhận, sai bị từ chối |
| Password reset | Token đoán được, hết hạn, dùng lại, đổi mật khẩu | Token không thể dự đoán, hết hạn và không thể dùng lại trái chính sách |
| OIDC callback | Sai `state`, `nonce` khi cần, redirect không hợp lệ | Từ chối đăng nhập/callback |
| Token | Sai chữ ký, sai issuer/audience, sai thời gian, sai loại token | Từ chối ở đúng resource server |
| Phân quyền | User A dùng token hợp lệ đọc tài liệu của tenant B | Từ chối, không rò dữ liệu |
| Session | Logout, session fixation, CSRF, hết hạn và đổi vai trò | Phiên cũ mất hiệu lực theo chính sách, thao tác trái quyền bị chặn |
| Mã hóa | Sửa ciphertext/tag/associated data | Giải mã xác thực thất bại, không trả bản rõ |
| Key rotation | Đổi khóa theo quy trình, đọc dữ liệu cần hỗ trợ phiên bản cũ | Phục hồi đúng trong phạm vi policy, không mở khóa tùy ý |
| Dependency lỗi | IdP/KMS/verifier không khả dụng | Không cấp thêm quyền hoặc xuất dữ liệu chưa xác minh |
| Cấu hình drift | Debug auth, verify flag, token audience bị thay đổi trong deployment | Policy và kiểm tra runtime phát hiện/chặn |
| Logging | Login lỗi, token sai, giải mã thất bại | Có sự kiện kiểm toán phù hợp, không lộ token, mật khẩu, khóa |

### 15.2. Kiểm tra ngay tại ranh giới tin cậy

Không chỉ kiểm tra hàm `verifyPassword` hoặc `verifyToken` bằng unit test. Cần kiểm thử tích hợp tới điểm thực thi:

1. Gửi token hợp lệ cho **đúng API** nhưng yêu cầu tài liệu thuộc tenant khác.
2. Gửi token có chữ ký hợp lệ nhưng **audience dành cho API khác**.
3. Gửi token hợp lệ khi người dùng vừa bị thu hồi quyền.
4. Gửi request thiếu token khi IdP/verifier đang gặp lỗi.
5. Thay ciphertext hoặc metadata liên kết trong kho dữ liệu rồi yêu cầu giải mã.
6. Xác minh API không trả dữ liệu nhạy cảm, log không chứa bí mật và lỗi được phân loại hợp lý.

Nếu chỉ kiểm tra việc thư viện “không ném ngoại lệ”, nhóm có thể bỏ sót lỗi nghiệp vụ: một token hợp lệ nhưng **được dùng sai mục đích**.

## 16. Tình huống xuyên suốt: thay hệ thống custom auth cũ

Một nền tảng quản lý tài liệu có những đặc điểm:

```text
Custom login:
- Password lưu dưới SHA256(password).
- Session token = Base64(userId + ":" + timestamp).
- API chỉ đọc userId từ token, không xác minh bằng chứng đầy đủ.
- Role "admin" lấy từ request body ở một endpoint cũ.

Custom crypto:
- Tài liệu được "mã hóa" bằng cách XOR với một khóa chung.
- Khóa nằm trong biến môi trường của mọi API và worker.
- Khi giải mã lỗi, API thử trả tệp không mã hóa từ thư mục tạm.

Deployment:
- Debug authentication có thể bật bằng biến môi trường.
- Cùng service account có thể đọc mọi tenant và thay policy truy cập.
```

### 16.1. Phân tích rủi ro

| Vấn đề | Vì sao nguy hiểm? | Hướng thiết kế thay thế |
| --- | --- | --- |
| Băm mật khẩu bằng SHA-256 trực tiếp | Hash nhanh khiến việc thử đoán mật khẩu bị lộ dễ hơn | Thư viện password hashing chuyên dụng; kế hoạch chuyển đổi |
| Session token chỉ ghép userId và thời gian | Dữ liệu có thể suy đoán; không có bảo đảm xác thực đầy đủ | IdP/session manager tiêu chuẩn hoặc token ngẫu nhiên mạnh được quản lý |
| Tin `role` từ request body | Client tự khai quyền | Lấy danh tính đã xác minh, phân quyền tại resource server |
| XOR dữ liệu bằng khóa chung | Không phải cơ chế mã hóa an toàn được đánh giá | Dùng mã hóa được hỗ trợ và quản lý khóa phù hợp |
| Một khóa trong mọi worker | Lộ một workload có thể ảnh hưởng toàn bộ dữ liệu | Giới hạn quyền sử dụng khóa và phân tách danh tính |
| Fallback trả bản rõ | Biến lỗi mật mã thành lộ dữ liệu | Từ chối truy cập/giải mã khi không xác minh được |
| Debug auth bật bằng biến môi trường | Một override có thể bỏ toàn bộ kiểm soát đăng nhập | Loại bỏ đường bypass ở môi trường chứa dữ liệu thật; kiểm tra cấu hình |

### 16.2. Kế hoạch thay thế theo giai đoạn

Không nên gỡ bỏ cơ chế cũ đột ngột nếu chưa biết cách xử lý dữ liệu, phiên và người dùng đang tồn tại. Một kế hoạch migration có kiểm soát có thể gồm:

**Bước 1 — Kiểm kê và giảm phơi lộ ngay.** Xác định endpoint và client còn dùng custom auth/crypto, dữ liệu đã mã hóa theo định dạng cũ, nơi khóa hiện diện và các đường có thể bypass. Vô hiệu đường trả bản rõ và hạn chế các credential quá rộng theo phương án an toàn được kiểm thử.

**Bước 2 — Thiết lập baseline mới.** Chọn IdP, flow và thư viện xác minh phù hợp; xác định quyền tài nguyên, mô hình phiên, thuật toán/password hashing, KMS và chính sách khóa. Ghi ranh giới và người chịu trách nhiệm.

**Bước 3 — Triển khai song song có kiểm soát.** Các luồng mới phải sử dụng cơ chế chuẩn. Với hash mật khẩu cũ, nếu có đường xác minh an toàn trong giai đoạn chuyển tiếp, có thể **rehash tại lần đăng nhập thành công**; những trường hợp không thể chuyển đổi an toàn cần quy trình đặt lại mật khẩu. Không hạ chuẩn của luồng mới để tương thích vô thời hạn.

**Bước 4 — Di trú dữ liệu mã hóa.** Đánh giá khả năng đọc dữ liệu cũ, khóa hiện có, tính toàn vẹn chưa được bảo đảm và cách tái mã hóa bằng cơ chế hỗ trợ. Phải có backup được bảo vệ, kiểm chứng đọc/ghi, giới hạn quyền migration và cách xử lý dữ liệu bị lỗi hoặc thiếu.

**Bước 5 — Chuyển luồng và thu hồi.** Giảm dần thời hạn hỗ trợ token/phiên cũ, thu hồi các khóa và đường bypass khi đã chuyển đổi, vô hiệu endpoint cũ, loại bỏ logic chuyển tiếp sau khi hoàn tất.

**Bước 6 — Kiểm chứng sau migration.** Chạy kiểm thử quyền chéo tenant, token sai nguồn, CSRF, reset mật khẩu, giải mã lỗi, rotation, truy cập backup và kiểm tra cấu hình runtime. Ghi rủi ro còn lại nếu còn dữ liệu hoặc client legacy.

**Lưu ý:** Nếu định dạng mã hóa cũ không bảo đảm tính toàn vẹn, không thể mặc nhiên chứng minh dữ liệu legacy chưa bị sửa. Migration phải coi dữ liệu đầu vào là không đáng tin, thực hiện kiểm tra theo nghiệp vụ và có cách cô lập bản ghi nghi ngờ.

## 17. Ghi Architecture Decision Record (ADR)

```text
ADR-036: Không duy trì custom crypto/custom login cho Document Platform

Bối cảnh:
- Nền tảng xử lý tài liệu riêng của nhiều tenant.
- Cơ chế login và mã hóa tự viết khó đánh giá và không có quy trình
  vá lỗi, quản lý khóa/phiên đủ rõ.
- Lỗi của một token hoặc khóa có thể ảnh hưởng dữ liệu diện rộng.

Quyết định:
- Dùng IdP và OIDC/OAuth2 flow được hỗ trợ cho loại client phù hợp.
- Dùng thư viện xác minh token/session có cấu hình issuer, audience,
  thời hạn và cơ chế thu hồi theo yêu cầu.
- API tiếp tục phân quyền tại tài nguyên/tenant, không tin role client.
- Dùng thư viện/managed encryption và KMS theo chính sách được duyệt;
  không tạo thuật toán, mode hoặc giao thức mã hóa riêng.
- Lưu mật khẩu bằng cơ chế password hashing chuyên dụng; chuyển đổi
  hash cũ có kiểm soát.
- Mọi thao tác nhạy cảm đều fail-secure khi không xác minh được.
- Bảo vệ secret, log, backup, quyền dịch vụ và đường deploy.

Phương án loại bỏ:
- Tiếp tục duy trì custom login và custom XOR encryption để tiết kiệm chi phí.

Lý do:
- Chi phí bảo mật và rủi ro của cơ chế tự chế cao, trong khi khó
  chứng minh an toàn trước các thay đổi lâu dài.

Đánh đổi:
- Phụ thuộc vào IdP, KMS, thư viện và cơ chế quản lý phiên/khóa.
- Cần kế hoạch xử lý người dùng, dữ liệu và client legacy.

Kiểm chứng:
- Token sai issuer/audience/expiry hoặc thiếu quyền bị từ chối.
- Không còn đường dùng token tự ghép hoặc bypass auth.
- Mã hóa/giải mã phát hiện ciphertext hoặc metadata bị sửa.
- Worker không có quyền dùng khóa hoặc đọc tenant ngoài nhiệm vụ.
- Đăng nhập, đặt lại mật khẩu, logout, thu hồi, key rotation và
  khôi phục dữ liệu được kiểm thử.

Rủi ro còn lại:
- Cấu hình IdP/KMS, quyền quản trị và supply chain của thư viện
  vẫn có thể bị xâm phạm; cần phòng vệ chiều sâu, theo dõi và vá lỗi.
```

ADR mô tả **lý do không tự chế**, nhưng phải đi cùng threat model, bằng chứng cấu hình thực tế và kiểm thử. Không thể chỉ ghi tên một công nghệ phổ biến rồi coi như đã giải quyết mọi rủi ro.

## 18. Bài tập: review đề xuất “tự làm cho nhanh”

### Đề bài

Nhóm phát triển xây một API tải hóa đơn cho nhiều tổ chức. Trong buổi review, nhóm đề xuất:

1. Dùng `SHA256(password + companyId)` để lưu mật khẩu vì “đã có salt”.
2. Sau đăng nhập, phát token là `Base64(userId + expiry)`; API chỉ cần giải mã token và kiểm tra `expiry`.
3. Cho client gửi `tenantId` và `role` trong request để đơn giản hóa phân quyền.
4. Dùng cùng một khóa cho chữ ký token, mã hóa hóa đơn và xác thực webhook.
5. Nếu thư viện giải mã trả lỗi, API thử đọc bản sao hóa đơn chưa mã hóa trong storage.
6. Cho phép vô hiệu xác minh token bằng biến môi trường `SKIP_AUTH_CHECK` trong production để hỗ trợ sự cố.
7. Khi IdP mất kết nối, cho phép các request xuất hóa đơn vì “dịch vụ cần sẵn sàng”.

**Yêu cầu:**

1. Phân loại từng đề xuất thành lỗi về **mật mã**, **xác thực**, **phân quyền**, **mặc định an toàn** hoặc **xử lý lỗi**; một đề xuất có thể vi phạm nhiều nhóm.
2. Chỉ ra ít nhất ba ranh giới tin cậy đang bị vượt qua hoặc không được thực thi.
3. Đề xuất một kiến trúc thay thế dùng cơ chế có tiêu chuẩn/được hỗ trợ, đồng thời giữ logic phân quyền riêng cho từng hóa đơn và tenant.
4. Thiết kế phản ứng khi IdP/KMS gặp lỗi sao cho chức năng không nhạy cảm có thể tiếp tục nhưng không mở thêm quyền xuất dữ liệu.
5. Viết ít nhất năm kiểm thử âm tính: token giả, token sai audience, sai tenant, quyền hết hạn, giải mã sai hoặc lỗi dependency.
6. Nêu kế hoạch migration không làm mất khả năng đọc hóa đơn hợp lệ, nhưng loại bỏ cơ chế legacy và quyền quá rộng theo từng giai đoạn.

### Gợi ý đối chiếu

- Mật khẩu cần thư viện password hashing chuyên dụng; `companyId` không tự thay thế salt ngẫu nhiên và KDF phù hợp.
- Base64 không tạo tính xác thực; token phải được phát hành và xác minh qua cơ chế tin cậy, có vòng đời, phạm vi và khả năng thu hồi.
- `tenantId`/`role` từ client là đầu vào không đáng tin; API dùng danh tính đã xác minh và kiểm tra quyền trên hóa đơn.
- Một khóa cho nhiều mục đích làm tăng phạm vi thiệt hại khi khóa lộ; quản lý khóa cần tách quyền và mục đích.
- Không giải mã được là tín hiệu cần từ chối hoặc xử lý sự cố, **không phải lý do phát bản rõ**.
- Không để đường `SKIP_AUTH_CHECK` có thể bật cho dữ liệu production; kiểm soát deploy và cấu hình phải chặn.
- Khi IdP lỗi, request xuất hóa đơn thiếu bằng chứng hợp lệ phải bị từ chối; chỉ những khả năng còn đủ điều kiện an toàn mới được tiếp tục.

## 19. Checklist đánh giá trước khi triển khai

- [ ] Đã tách rõ nhu cầu mật mã, xác thực, phân quyền và quản lý phiên.
- [ ] Không tự phát minh thuật toán mã hóa, chữ ký, MAC, password hashing hoặc cách trao đổi khóa.
- [ ] Chọn thư viện/giao thức được hỗ trợ, có chủ sở hữu bảo trì và kế hoạch vá lỗi.
- [ ] Các API mật mã được dùng đúng mục đích, nonce/IV và khóa theo hợp đồng thư viện.
- [ ] Không dùng hash nhanh trực tiếp để lưu mật khẩu; có chính sách chống dò và khôi phục tài khoản.
- [ ] Không dùng Base64, timestamp hoặc Math.random như bằng chứng xác thực bí mật.
- [ ] OIDC/OAuth2 flow phù hợp client; có kiểm tra state/PKCE/nonce/redirect theo giao thức.
- [ ] Không dùng ID token như access token cho API; xác minh đúng token/đối tượng nhận.
- [ ] Resource server kiểm tra issuer, audience, thời hạn, chữ ký/nguồn và các điều kiện cần thiết.
- [ ] Có phân quyền riêng cho hành động, tài nguyên và tenant, không chỉ kiểm tra token hợp lệ.
- [ ] Phiên và cookie có cấu hình an toàn; có chiến lược CSRF, logout, rotation và thu hồi.
- [ ] KMS/secret manager được phân quyền theo workload, mục đích và môi trường.
- [ ] Không ghi mật khẩu, token, khóa hoặc bản rõ nhạy cảm vào log/debug.
- [ ] Khi IdP, verifier, KMS hoặc thư viện mật mã lỗi, thao tác nhạy cảm **không được tự động cấp quyền**.
- [ ] Không có đường “debug bypass” có thể bật cho dữ liệu production ngoài kiểm soát.
- [ ] Có kiểm thử âm tính ở ranh giới dữ liệu và khi bị drift cấu hình sau triển khai.
- [ ] Nếu còn cơ chế legacy, đã lập kế hoạch migration, thu hồi và loại bỏ có bằng chứng.
- [ ] Quyết định kiến trúc, đánh đổi, phụ thuộc chung và rủi ro còn lại được ghi rõ.

## 20. Câu hỏi tự đánh giá

1. Economy of mechanism khác gì với việc cắt bỏ kiểm soát bảo mật để giảm số dòng code?
2. Vì sao mã hóa dữ liệu và xác thực người dùng không thay thế được phân quyền tài nguyên?
3. Tại sao tự thiết kế một token bằng Base64 và timestamp không an toàn, dù API sử dụng HTTPS?
4. Hash mật khẩu khác gì với hash một tệp tải về để phát hiện thay đổi?
5. Vì sao một thư viện JWT đáng tin vẫn có thể bị dùng sai nếu cấu hình audience hoặc issuer không đúng?
6. OAuth 2.0, OIDC, ID token và access token khác nhau theo mục đích như thế nào?
7. Vì sao không nên dùng một khóa cho mã hóa dữ liệu, ký token và xác thực webhook?
8. Khi KMS hoặc IdP mất kết nối, làm sao giữ mặc định an toàn và hạn chế ảnh hưởng tới chức năng không nhạy cảm?
9. Khi chuyển từ custom auth sang IdP, những phần nào của ứng dụng vẫn phải tự thiết kế và kiểm thử?
10. Làm sao chứng minh một lớp mã hóa hoặc một middleware xác thực đã được thực thi tại **đúng ranh giới tin cậy**?

**Ghi nhớ:** **Tránh custom crypto và custom auth là ứng dụng của economy of mechanism: giảm những cơ chế bảo mật tự phát triển khó đánh giá, sử dụng primitive và giao thức được hỗ trợ, rồi tập trung thiết kế chính sách nghiệp vụ tại các ranh giới tin cậy.** Bảo mật không đến từ việc có tên thuật toán mạnh hoặc dùng một IdP phổ biến; nó đến từ cấu hình đúng, đặc quyền tối thiểu, mặc định từ chối, phòng vệ chiều sâu, quản lý khóa/phiên và bằng chứng kiểm thử các trường hợp thất bại trước khi triển khai.
