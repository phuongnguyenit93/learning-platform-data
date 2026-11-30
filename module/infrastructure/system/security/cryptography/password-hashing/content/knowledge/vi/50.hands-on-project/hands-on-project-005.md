# Xây flow đăng nhập

Đây là dự án thực hành xây dựng một luồng đăng nhập hoàn chỉnh cho ứng dụng web. Người học sẽ triển khai đăng ký, lưu password hash, xác minh mật khẩu, tạo session, đăng xuất, đổi và đặt lại mật khẩu, nâng cấp hash cũ và kiểm thử các tình huống tấn công thường gặp.

Luồng xác thực sử dụng password hashing chuyên dụng để giảm rủi ro khi database bị lộ và kẻ tấn công thử đoán mật khẩu ngoại tuyến. Dự án chọn Argon2id làm cấu hình tạo hash mục tiêu, đồng thời thiết kế lớp xác minh có thể hỗ trợ bcrypt, scrypt hoặc PBKDF2 trong giai đoạn di trú khi hệ thống có dữ liệu cũ. Salt được tạo riêng cho từng mật khẩu; tham số chi phí được benchmark trên hạ tầng dự kiến; thông tin xác thực không xuất hiện trong log.

Một luồng đăng nhập an toàn cần phối hợp nhiều lớp. Password hashing bảo vệ dữ liệu mật khẩu đã lưu; HTTPS bảo vệ credential trên đường truyền; rate limit và giới hạn concurrency giảm lạm dụng trực tuyến; MFA tăng độ tin cậy xác thực; session management kiểm soát quyền truy cập sau đăng nhập; reset flow bảo vệ quá trình khôi phục tài khoản. Không lớp nào thay thế hoàn toàn các lớp còn lại.

Sau dự án, người học có thể:

- Thiết kế và triển khai các endpoint đăng ký, đăng nhập, đăng xuất, đổi mật khẩu và đặt lại mật khẩu.
- Tạo và xác minh password hash bằng thư viện chuyên dụng.
- Phân biệt Argon2id, bcrypt, scrypt và PBKDF2, lựa chọn thuật toán theo yêu cầu và môi trường.
- Sử dụng salt riêng, chọn tham số chi phí và benchmark trước khi phát hành.
- Hỗ trợ nhiều định dạng hash và nâng cấp hash sau lần đăng nhập thành công.
- Bảo vệ endpoint trước brute force, credential stuffing, account enumeration và cạn tài nguyên.
- Quản lý session, reset token, log, kiểm thử và giám sát luồng xác thực.

## 1. Bối cảnh và yêu cầu dự án

Bạn được giao xây dựng dịch vụ xác thực cho một ứng dụng quản lý công việc. Người dùng có thể đăng ký bằng email và mật khẩu, đăng nhập, đăng xuất, đổi mật khẩu và yêu cầu đặt lại mật khẩu khi quên. Ứng dụng có giao diện web và một API backend.

Phiên bản đầu của hệ thống lưu mật khẩu bằng SHA-256 đơn lẻ. Nhóm bảo mật yêu cầu thay đổi thiết kế để giảm rủi ro khi database hoặc backup bị lấy cắp. Đồng thời, hệ thống phải tiếp tục xác minh các tài khoản cũ trong giai đoạn di trú và nâng cấp hash sau khi người dùng đăng nhập thành công.

### Yêu cầu chức năng

| Mã | Yêu cầu |
| --- | --- |
| F-01 | Người dùng có thể đăng ký bằng email và mật khẩu |
| F-02 | Mỗi tài khoản có một password hash được tạo bằng KDF chuyên dụng |
| F-03 | Người dùng có thể đăng nhập bằng mật khẩu hợp lệ |
| F-04 | Thông báo lỗi không tiết lộ email có tồn tại hay không |
| F-05 | Người dùng có thể đăng xuất và phiên hiện tại bị thu hồi |
| F-06 | Người dùng đã xác thực có thể đổi mật khẩu |
| F-07 | Người dùng có thể yêu cầu email đặt lại mật khẩu |
| F-08 | Reset token chỉ dùng một lần và có thời hạn |
| F-09 | Hash cũ được xác minh theo đúng định dạng; hash yếu được nâng cấp khi có mật khẩu hợp lệ |
| F-10 | Sau đổi/reset mật khẩu, các session hoặc refresh token cũ được xử lý theo chính sách thu hồi |

### Yêu cầu phi chức năng và bảo mật

- Mọi trao đổi credential giữa client và server đi qua HTTPS.
- Mật khẩu không được lưu dạng rõ, không mã hóa hai chiều để lưu và không ghi vào log.
- Dùng Argon2id làm thuật toán tạo hash mới, với tham số được phê duyệt và benchmark.
- Salt ngẫu nhiên riêng cho từng mật khẩu được tạo bởi thư viện.
- API xác minh dùng hàm verify/compare của thư viện.
- Đầu vào có giới hạn kích thước hợp lý để tránh request quá lớn.
- Rate limit và concurrency limit bảo vệ tài nguyên KDF.
- Session cookie có thuộc tính bảo vệ phù hợp.
- Reset token có entropy cao, được lưu dưới dạng hash và chỉ sử dụng một lần.
- Log và metric đủ phục vụ giám sát nhưng không chứa password, hash, token hoặc secret.
- Các lỗi xác thực được xử lý nhất quán và không để lộ chi tiết nội bộ.

## 2. Chọn kiến trúc cho flow đăng nhập

Dự án có thể dùng Node.js với Express và PostgreSQL, hoặc framework tương đương. Các đoạn mã bên dưới minh họa cách tổ chức logic; tên hàm truy cập database, session store và email service cần được thay bằng implementation của dự án.

| Thành phần | Trách nhiệm |
| --- | --- |
| Web client | Thu thập thông tin đăng nhập, gửi request và hiển thị kết quả |
| Authentication API | Kiểm tra đầu vào, điều phối xác minh, đăng ký, reset và đổi mật khẩu |
| Password hashing service | Tạo hash, xác minh hash, nhận diện định dạng và quyết định nâng cấp |
| User database | Lưu định danh tài khoản, password hash, trạng thái và metadata |
| Rate limiter | Giới hạn tốc độ theo tài khoản, nguồn và mức tải |
| Session store | Tạo, tra cứu, xoay vòng và thu hồi phiên |
| Email service | Gửi liên kết đặt lại mật khẩu mà không nhận hoặc lưu mật khẩu |
| Secret manager | Giữ secret ứng dụng và pepper nếu thiết kế có sử dụng |
| Monitoring | Theo dõi latency, lỗi, hoạt động bất thường và sức khỏe dịch vụ |

### Luồng tổng thể

~~~mermaid
flowchart TD
    U[Người dùng] --> W[Web client]
    W -->|HTTPS| API[Authentication API]
    API --> V[Validate input và rate limit]
    V --> H[Password hashing service]
    H <--> DB[(User database)]
    API <--> S[(Session store)]
    API --> E[Email service]
    API --> M[Monitoring và audit]
    DB --> B[(Backup storage)]
    SM[Secret manager] --> H
~~~

### Các endpoint cần xây dựng

| Method | Endpoint | Mục đích | Kết quả chính |
| --- | --- | --- | --- |
| POST | /auth/register | Tạo tài khoản | Tạo hash và bản ghi user |
| POST | /auth/login | Xác minh mật khẩu | Tạo session sau khi xác thực |
| POST | /auth/logout | Đăng xuất | Thu hồi session hiện tại |
| POST | /auth/change-password | Đổi mật khẩu khi đã đăng nhập | Cập nhật hash và xử lý session cũ |
| POST | /auth/forgot-password | Yêu cầu đặt lại mật khẩu | Phản hồi chung và gửi email nếu tài khoản tồn tại |
| POST | /auth/reset-password | Đặt mật khẩu mới bằng token | Dùng token một lần, cập nhật hash |
| GET | /auth/me | Lấy thông tin phiên hiện tại | Trả dữ liệu tài khoản không nhạy cảm |

Không trả password hash, salt, pepper, reset token hoặc secret trong response API. Không tạo endpoint cho phép client gửi thuật toán hoặc tham số hash tùy ý.

## 3. Thiết kế schema dữ liệu

Một schema tối thiểu có thể gồm bảng người dùng, session và reset token. Kiểu dữ liệu, chỉ mục và cú pháp cần điều chỉnh theo hệ quản trị cơ sở dữ liệu.

~~~sql
CREATE TABLE users (
    id                  UUID PRIMARY KEY,
    email_normalized    VARCHAR(320) NOT NULL UNIQUE,
    password_hash       TEXT NOT NULL,
    status              VARCHAR(24) NOT NULL,
    password_changed_at TIMESTAMP NOT NULL,
    auth_version        INTEGER NOT NULL DEFAULT 1,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE sessions (
    id_hash       BYTEA PRIMARY KEY,
    user_id       UUID NOT NULL REFERENCES users(id),
    auth_version  INTEGER NOT NULL,
    created_at    TIMESTAMP NOT NULL,
    expires_at    TIMESTAMP NOT NULL,
    revoked_at    TIMESTAMP NULL
);

CREATE TABLE password_reset_tokens (
    token_hash  BYTEA PRIMARY KEY,
    user_id     UUID NOT NULL REFERENCES users(id),
    created_at  TIMESTAMP NOT NULL,
    expires_at  TIMESTAMP NOT NULL,
    used_at     TIMESTAMP NULL
);
~~~

Trường password_hash lưu chuỗi hash có metadata thuật toán và tham số do thư viện tạo. Với định dạng PHC của Argon2, chuỗi thường chứa phiên bản, tham số, salt và kết quả. Ứng dụng cần lưu nguyên vẹn chuỗi này; không tự cắt hoặc tái tạo các thành phần.

auth_version có thể dùng để vô hiệu hóa các session cũ: mỗi session lưu phiên bản tại thời điểm tạo; khi đổi mật khẩu hoặc có sự cố, tăng phiên bản của user. Mỗi request được xác thực kiểm tra phiên bản session còn khớp với user. Nếu hệ thống dùng session store có cơ chế thu hồi tập trung, có thể triển khai cách tương đương.

Session ID và reset token nên được tạo bằng bộ sinh số ngẫu nhiên mật mã. Chỉ lưu hash của token trong database để nếu bảng token bị đọc, giá trị thô không thể được sử dụng trực tiếp. Token thô chỉ được gửi cho người dùng qua kênh phù hợp và không ghi vào log.

## 4. Bước 1 — Tạo Password Hashing Service

### So sánh thuật toán

| Thuật toán | Đặc tính | Trường hợp sử dụng |
| --- | --- | --- |
| Argon2id | KDF chuyên dụng, kết hợp đặc tính chống side-channel của Argon2i và khả năng chống GPU của Argon2d; memory-hard | Lựa chọn mục tiêu phù hợp cho hệ thống mới khi thư viện được hỗ trợ |
| scrypt | KDF memory-hard, có tham số điều khiển chi phí bộ nhớ và tính toán | Lựa chọn thay thế khi hệ thống hoặc thư viện yêu cầu |
| bcrypt | KDF lâu đời, cost factor tăng theo cấp số nhân; có giới hạn đầu vào 72 byte trong các triển khai truyền thống | Tương thích với tài khoản cũ hoặc hệ thống hiện hữu |
| PBKDF2 | KDF dựa trên HMAC và số vòng lặp; không memory-hard như Argon2id/scrypt | Môi trường có yêu cầu tương thích hoặc sử dụng module mật mã được xác thực theo chính sách |

Dự án này chọn Argon2id để tạo hash mới. Lớp xác minh vẫn cần nhận diện các định dạng cũ như bcrypt, scrypt hoặc PBKDF2 nếu database đã có tài khoản từ hệ thống trước. Không chuyển đổi hash chỉ bằng cách băm chuỗi hash cũ; cần mật khẩu gốc sau khi xác minh thành công hoặc một lần đặt lại mật khẩu.

### Salt riêng cho từng mật khẩu

Salt là giá trị ngẫu nhiên được tạo riêng cho mỗi lần tạo hash. Salt không cần giữ bí mật và thường được lưu cùng hash trong chuỗi định dạng. Hai tài khoản có cùng mật khẩu vẫn phải nhận hai salt khác nhau, vì vậy hash lưu được tạo ra cũng khác nhau.

Không tự dùng email, user ID, ngày sinh hoặc chuỗi cố định làm salt. Không tạo một salt chung cho toàn bộ database. Dùng API của thư viện để tạo salt ngẫu nhiên và đóng gói metadata đúng chuẩn.

### Cấu hình Argon2id

Ví dụ Node.js dùng package argon2:

~~~javascript
const argon2 = require("argon2");

const ARGON2_OPTIONS = Object.freeze({
  type: argon2.argon2id,
  memoryCost: 19456, // KiB; giá trị minh họa để bắt đầu benchmark
  timeCost: 2,
  parallelism: 1
});

async function hashPassword(password) {
  validatePasswordInput(password);
  return await argon2.hash(password, ARGON2_OPTIONS);
}

async function verifyArgon2(passwordHash, password) {
  validatePasswordInput(password);
  return await argon2.verify(passwordHash, password);
}
~~~

Các tham số trong ví dụ là một điểm bắt đầu cho thử nghiệm, không phải cấu hình phù hợp cho mọi production. Nhóm phải benchmark trên CPU, RAM và giới hạn container thực tế; đối chiếu chính sách bảo mật; đo cả verify đơn lẻ lẫn tải đồng thời. Không nhận memoryCost, timeCost, parallelism hoặc thuật toán từ request của client.

### Kiểm tra đầu vào

Mật khẩu cần được xử lý nhất quán ở mọi luồng đăng ký, đăng nhập, đổi và reset. Không tự động trim, lowercase hoặc thay đổi Unicode trừ khi sản phẩm có chính sách chuẩn hóa được xác định rõ và áp dụng nhất quán. Giới hạn kích thước request và độ dài mật khẩu hợp lý để tránh tiêu thụ tài nguyên bất thường.

~~~javascript
const MAX_PASSWORD_BYTES = 1024;

function validatePasswordInput(password) {
  if (typeof password !== "string") {
    throw new Error("INVALID_PASSWORD");
  }

  const bytes = Buffer.byteLength(password, "utf8");
  if (bytes === 0 || bytes > MAX_PASSWORD_BYTES) {
    throw new Error("INVALID_PASSWORD_LENGTH");
  }
}
~~~

Giới hạn ví dụ 1024 byte là chính sách đầu vào của dự án, cần điều chỉnh theo yêu cầu sản phẩm và khả năng vận hành. Argon2id không có giới hạn 72 byte như bcrypt truyền thống, nhưng vẫn cần giới hạn kích thước đầu vào để bảo vệ API. Nếu hệ thống còn bcrypt, phải xử lý riêng giới hạn 72 byte theo byte và hành vi của thư viện cũ; không cắt mật khẩu âm thầm.

## 5. Bước 2 — Benchmark và phê duyệt tham số

Không chọn tham số chỉ vì một ví dụ trên Internet. KDF càng tốn tài nguyên thì mỗi lần đoán mật khẩu càng đắt, nhưng mỗi lần đăng nhập hợp lệ cũng tốn nhiều tài nguyên hơn. Mục tiêu là đạt mức bảo vệ được phê duyệt và vẫn đáp ứng SLO.

### Quy trình benchmark

1. Chọn môi trường tương đương production về CPU, RAM, runtime và giới hạn container.
2. Ghi phiên bản thư viện, kiến trúc CPU, số core và cấu hình worker.
3. Đo hash generation và verify riêng biệt.
4. Đo tải đơn lẻ, tải đồng thời ổn định và tải đỉnh dự kiến.
5. Thu thập p50, p95, p99, throughput, CPU, memory peak, queue và timeout.
6. Thử các cấu hình trong phạm vi chính sách cho phép.
7. Chọn cấu hình đáp ứng yêu cầu bảo mật và có biên tài nguyên an toàn.
8. Lưu kết quả, người phê duyệt và ngày cần review lại.

### Bảng ghi kết quả

| Cấu hình | Memory cost | Time cost | Verify p95 | Throughput | Memory peak | Kết luận |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | So với hiện trạng |
| Candidate A | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | So với SLO |
| Candidate B | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | So với SLO |
| Candidate C | Điền số đo | Điền số đo | Điền số đo | Điền số đo | Điền số đo | So với SLO |

Argon2id và scrypt cần theo dõi memory peak kỹ lưỡng. Nếu mỗi phép verify tiêu thụ nhiều RAM, concurrency không thể chỉ dựa trên số core. bcrypt và PBKDF2 chủ yếu tạo áp lực CPU theo cấu hình; cũng cần giới hạn số phép xác minh đang chạy. Một queue không giới hạn có thể khiến dịch vụ tích tụ request và tăng latency kéo dài.

Không hạ chi phí KDF ngay khi endpoint chậm. Trước tiên đo thời gian KDF riêng với database, network, CPU throttling, queue và các bước khác. Nếu cần thay đổi tham số, ghi rõ tác động bảo mật, phê duyệt ngoại lệ nếu có và kế hoạch review lại.

## 6. Bước 3 — Triển khai đăng ký

Luồng đăng ký:

1. Nhận email và mật khẩu qua HTTPS.
2. Kiểm tra kiểu dữ liệu, kích thước request và chính sách mật khẩu.
3. Chuẩn hóa email theo quy tắc nhất quán của ứng dụng.
4. Kiểm tra trùng lặp bằng unique constraint trong database.
5. Tạo Argon2id hash với salt riêng do thư viện sinh.
6. Lưu user và password hash trong transaction phù hợp.
7. Trả kết quả không chứa hash hoặc secret.

Ví dụ logic:

~~~javascript
async function register({ email, password }) {
  validateEmail(email);
  validatePasswordInput(password);

  const normalizedEmail = normalizeEmail(email);
  const passwordHash = await hashPassword(password);

  try {
    const user = await db.users.insert({
      id: randomUUID(),
      emailNormalized: normalizedEmail,
      passwordHash,
      status: "active",
      passwordChangedAt: new Date(),
      authVersion: 1
    });

    return { userId: user.id };
  } catch (error) {
    if (isUniqueConstraintViolation(error)) {
      throw new Error("ACCOUNT_ALREADY_EXISTS");
    }
    throw error;
  }
}
~~~

Tùy yêu cầu riêng tư, phản hồi đăng ký có thể tránh xác nhận trực tiếp email đã tồn tại và hướng người dùng đến quy trình đăng nhập hoặc khôi phục tài khoản. Quyết định này cần nhất quán với UX và chính sách chống enumeration.

Không kiểm tra trùng email chỉ bằng một câu SELECT trước khi INSERT rồi giả định không có race condition. Unique constraint ở database mới là lớp bảo vệ cuối cùng khi hai request đăng ký cùng lúc.

## 7. Bước 4 — Triển khai đăng nhập

Đăng nhập phải xác minh mật khẩu, xử lý trạng thái tài khoản và tạo session an toàn. Không bao giờ tin một cờ isAuthenticated do client gửi lên.

### Trình tự xử lý

1. Kiểm tra request có cấu trúc hợp lệ và giới hạn kích thước.
2. Áp dụng rate limit theo nhiều tín hiệu.
3. Tra cứu user bằng email đã chuẩn hóa.
4. Chọn hash của user hoặc dummy hash nếu không tìm thấy tài khoản.
5. Xác minh bằng API verify của đúng thuật toán và định dạng.
6. Trả lỗi chung nếu user không tồn tại, mật khẩu sai hoặc tài khoản không được phép đăng nhập.
7. Nếu xác thực thành công, yêu cầu MFA khi chính sách quy định.
8. Xoay vòng session ID và tạo session mới sau khi hoàn tất xác thực.
9. Cập nhật metadata đăng nhập không nhạy cảm.
10. Nếu hash cũ cần nâng cấp, tạo hash mới từ mật khẩu vừa xác minh và cập nhật có điều kiện.

### Pseudocode đăng nhập

~~~javascript
async function login({ email, password, requestContext }) {
  validateLoginInput(email, password);
  await loginRateLimiter.check({
    accountKey: normalizeEmail(email),
    source: requestContext.source
  });

  const user = await db.users.findByEmail(normalizeEmail(email));
  const candidateHash = user?.passwordHash ?? DUMMY_ARGON2_HASH;

  let verified = false;
  if (user) {
    verified = await passwordHasher.verify(
      candidateHash,
      password
    );
  } else {
    // Thực hiện phép verify có chi phí tương tự để giảm timing gap.
    await passwordHasher.verify(candidateHash, password);
  }

  if (!user || !verified || user.status !== "active") {
    await loginRateLimiter.recordFailure({
      accountKey: normalizeEmail(email),
      source: requestContext.source
    });
    throw new Error("INVALID_CREDENTIALS");
  }

  await requireMfaIfConfigured(user, requestContext);
  const session = await sessions.createAfterRotation(user);

  await passwordHasher.upgradeIfNeeded(user, password);
  await audit.recordLoginSuccess({ userId: user.id });

  return { session };
}
~~~

Đoạn mã là khung logic để tổ chức dự án, không phải middleware hoàn chỉnh. DUMMY_ARGON2_HASH phải là hash hợp lệ được tạo trước với cấu hình gần tương đương hash mục tiêu; không tạo hash mới cho mỗi request. Nếu hệ thống có nhiều thuật toán và cost cũ, cần thiết kế dummy verification tương ứng hoặc một chiến lược timing đã được đánh giá. Không để lỗi parse hash hoặc lỗi database bị biến thành đăng nhập thành công.

Ví dụ trên cần mở rộng để xử lý tài khoản bị vô hiệu hóa, yêu cầu MFA, rate limit, timeout và lỗi nội bộ. Phản hồi công khai vẫn nên chung; log nội bộ có thể ghi mã lý do đã giảm thiểu dữ liệu nhưng tuyệt đối không ghi mật khẩu hoặc hash.

### Chống account enumeration

Không trả thông báo khác nhau cho các trường hợp email không tồn tại và mật khẩu sai. Dùng nội dung chung như “Thông tin đăng nhập không hợp lệ”. Dummy hash giúp giảm khác biệt thời gian khi không tìm thấy tài khoản, nhưng không bảo đảm mọi đường thực thi có thời gian giống nhau. Cần kiểm thử timing, giới hạn request và tránh khác biệt về status code hoặc kích thước response có thể quan sát.

Không tiết lộ trạng thái tài khoản bị khóa, chờ xác minh hoặc vô hiệu hóa theo cách cho phép người ngoài lập danh sách tài khoản. Gửi hướng dẫn phù hợp qua kênh đã xác minh nếu sản phẩm cần hỗ trợ người dùng.

## 8. Bước 5 — Xây lớp hỗ trợ nhiều thuật toán và nâng cấp hash

Database có thể chứa nhiều định dạng hash trong thời gian chuyển đổi. Lớp password hashing service nên nhận diện định dạng theo metadata đáng tin cậy, chọn verifier tương ứng và chỉ tạo hash mới bằng cấu hình mục tiêu.

| Định dạng hiện tại | Cách xác minh | Hành động sau xác minh thành công |
| --- | --- | --- |
| Argon2id đạt cấu hình mục tiêu | Argon2 verify | Giữ nguyên nếu chưa cần nâng cấp |
| Argon2id với tham số cũ | Argon2 verify | Rehash bằng tham số mới nếu needsRehash |
| bcrypt | bcrypt compare | Rehash sang Argon2id sau khi xác minh |
| scrypt | scrypt verify | Rehash sang Argon2id sau khi xác minh |
| PBKDF2 | PBKDF2 verify theo PRF và số vòng đã lưu | Rehash sang Argon2id sau khi xác minh |
| Hash nhanh legacy | Chỉ xác minh theo quy trình legacy đã được đánh giá | Ưu tiên yêu cầu đổi mật khẩu hoặc nâng cấp theo chính sách |
| Định dạng không rõ hoặc bị hỏng | Không thử đoán thuật toán | Từ chối an toàn và chuyển quy trình khôi phục tài khoản |

Không chọn verifier bằng cách chỉ nhìn độ dài chuỗi. Dùng định dạng có version/prefix và allowlist các thuật toán được hỗ trợ. Giới hạn tham số đọc từ hash trước khi thực hiện phép tính để một bản ghi bị sửa không thể yêu cầu bộ nhớ hoặc thời gian tùy ý.

### Ví dụ rehash sau login thành công

~~~javascript
async function upgradeIfNeeded(user, password) {
  const needsUpgrade =
    user.hashScheme !== "argon2id" ||
    argon2.needsRehash(user.passwordHash, ARGON2_OPTIONS);

  if (!needsUpgrade) {
    return;
  }

  const newHash = await argon2.hash(password, ARGON2_OPTIONS);

  await db.users.updatePasswordHashIfUnchanged({
    userId: user.id,
    expectedHash: user.passwordHash,
    newHash,
    changedAt: new Date()
  });
}
~~~

Đây là ví dụ với thư viện argon2 có API needsRehash; cần xác nhận API và kiểu tham số theo đúng phiên bản package được khóa trong dự án. updatePasswordHashIfUnchanged phải là cập nhật có điều kiện, chẳng hạn WHERE id = ? AND password_hash = ?, để tránh ghi đè một lần đổi mật khẩu xảy ra đồng thời.

Rehash chỉ thực hiện sau khi mật khẩu đã được xác minh thành công. Không lưu mật khẩu rõ để xử lý batch sau này. Nếu hash bị lộ và có khả năng mật khẩu cũ đã bị dò đoán, rehash cùng mật khẩu đó không loại bỏ nguy cơ; cần yêu cầu người dùng đặt mật khẩu mới và thu hồi phiên/token liên quan.

### Không thể chuyển hash hàng loạt nếu thiếu mật khẩu gốc

Hash là một chiều. Nếu database chỉ có SHA-256 hoặc bcrypt cũ, hệ thống không thể biến trực tiếp chuỗi hash đó thành Argon2id của mật khẩu gốc. Cần một trong các cách:

- Rehash sau khi người dùng đăng nhập và mật khẩu cũ được xác minh.
- Yêu cầu người dùng đặt mật khẩu mới qua quy trình reset an toàn.
- Giữ verifier legacy trong thời gian chuyển đổi có thời hạn và kiểm soát.

## 9. Bước 6 — Quản lý session và đăng xuất

Sau khi xác thực thành công và hoàn tất MFA nếu cần, server tạo session mới. Không dùng password hash làm session ID và không gửi hash về client.

Với web client, cookie session nên có các thuộc tính bảo vệ phù hợp:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Cookie có tiền tố __Host- yêu cầu Secure, Path=/ và không có Domain trong các trình duyệt hỗ trợ. Điều chỉnh SameSite theo kiến trúc đăng nhập và luồng điều hướng; nếu cần cross-site cookie, đánh giá kỹ CSRF và dùng biện pháp bổ sung. Session ID phải được xoay vòng sau đăng nhập hoặc thay đổi đặc quyền để tránh session fixation.

Server cần kiểm tra session còn hiệu lực, chưa bị thu hồi, chưa hết hạn và auth_version vẫn khớp với user. Đăng xuất thu hồi session phía server và xóa cookie ở client. Chỉ xóa cookie mà không thu hồi session server-side có thể để token bị đánh cắp tiếp tục hoạt động.

Với API mobile, có thể dùng access token ngắn hạn và refresh token có khả năng xoay vòng/thu hồi. Không lưu token ở nơi dễ bị đọc bởi script hoặc log. Refresh token cần được phát hiện tái sử dụng nếu kiến trúc hỗ trợ rotation.

## 10. Bước 7 — Đổi mật khẩu và đặt lại mật khẩu

### Đổi mật khẩu khi đã đăng nhập

Luồng đổi mật khẩu cần:

1. Yêu cầu session hợp lệ và xác minh lại mật khẩu hiện tại hoặc step-up authentication.
2. Kiểm tra mật khẩu mới theo chính sách.
3. Tạo hash mới bằng cấu hình mục tiêu và salt mới.
4. Cập nhật hash cùng password_changed_at.
5. Tăng auth_version hoặc thu hồi session/token cũ theo chính sách.
6. Tạo lại session cho thiết bị hiện tại nếu sản phẩm cho phép.
7. Gửi thông báo bảo mật qua kênh đã xác minh, không chứa mật khẩu.

Không cho phép client tự gửi user_id để đổi mật khẩu của tài khoản bất kỳ. User ID phải được lấy từ session đã xác thực.

### Yêu cầu đặt lại mật khẩu

Endpoint forgot-password không được xác nhận công khai email có tồn tại. Với mọi yêu cầu hợp lệ về cấu trúc, trả thông báo chung như “Nếu tài khoản phù hợp tồn tại, hướng dẫn sẽ được gửi đến email đã đăng ký.”

Nếu tài khoản tồn tại:

1. Sinh token ngẫu nhiên mật mã với entropy cao.
2. Lưu hash của token, user ID, thời điểm tạo và thời điểm hết hạn.
3. Gửi token thô trong liên kết HTTPS đến email đã đăng ký.
4. Giới hạn số lần yêu cầu và thời gian gửi để chống spam.
5. Không ghi token vào log, analytics hoặc referrer.

### Hoàn tất reset

Khi người dùng mở liên kết:

1. Kiểm tra token có đúng định dạng và chưa hết hạn.
2. Hash token nhận được và tìm bản ghi tương ứng.
3. Đảm bảo token chưa được sử dụng hoặc thu hồi.
4. Kiểm tra mật khẩu mới theo cùng chính sách.
5. Tạo password hash mới bằng Argon2id.
6. Trong một transaction, cập nhật hash, đánh dấu token đã dùng và tăng auth_version.
7. Thu hồi các session/refresh token cũ.
8. Gửi thông báo hoàn tất qua kênh đã xác minh.

Token phải chỉ dùng một lần. Cập nhật token và password hash cần có tính nguyên tử để hai request đồng thời không cùng sử dụng một token. Không tự động đăng nhập người dùng nếu chính sách yêu cầu xác minh lại hoặc MFA.

## 11. Bước 8 — Bảo vệ luồng đăng nhập trước lạm dụng

KDF có chi phí cao giúp chống dò đoán ngoại tuyến nhưng cũng khiến mỗi request đăng nhập tiêu thụ tài nguyên. Kẻ tấn công có thể lạm dụng endpoint để gây từ chối dịch vụ.

Các biện pháp cần kết hợp:

- Rate limit theo tài khoản đã chuẩn hóa, địa chỉ nguồn và tín hiệu rủi ro.
- Giới hạn concurrency của các phép hash/verify.
- Dùng queue có kích thước hữu hạn và từ chối có kiểm soát khi quá tải.
- Đặt timeout cho các bước truy vấn và xử lý; tránh retry vô hạn.
- Theo dõi credential stuffing, brute force, password spraying và nhiều lần thất bại.
- Không khóa tài khoản vô thời hạn chỉ vì nhiều lần đăng nhập sai; tránh tạo điều kiện DoS nhắm vào nạn nhân.
- Có MFA hoặc step-up authentication cho hành động nhạy cảm.
- Dùng thông báo lỗi chung và kiểm thử timing để giảm account enumeration.
- Giới hạn kích thước request và độ dài mật khẩu trước khi gọi KDF.

Rate limit trực tuyến không ngăn kẻ tấn công thử hash ngoại tuyến sau khi database bị lộ. Ngược lại, KDF mạnh không ngăn được endpoint bị gọi quá mức. Hai rủi ro này cần được quản lý riêng.

### Quy tắc quan sát và cảnh báo

| Tín hiệu | Điều cần kiểm tra |
| --- | --- |
| Login failure tăng đột biến | Credential stuffing, brute force, thay đổi client hoặc lỗi triển khai |
| Nhiều tài khoản bị thử từ một nguồn | Password spraying hoặc automation |
| Một tài khoản bị thử từ nhiều nguồn | Credential stuffing phân tán |
| Verify latency p95/p99 tăng | CPU/RAM bão hòa, tham số KDF thay đổi hoặc dependency lỗi |
| Queue depth tăng liên tục | Concurrency limit hoặc capacity chưa phù hợp |
| Tỷ lệ reset token tăng | Lạm dụng reset flow hoặc phishing |
| Session refresh bất thường | Token bị đánh cắp hoặc tái sử dụng |
| Lỗi parse hash tăng | Dữ liệu bị hỏng, format không tương thích hoặc tham số bất thường |

Log sự kiện nên ghi user ID đã giảm thiểu hoặc định danh nội bộ, thời gian, kết quả, mã lý do và nguồn theo chính sách. Không ghi password, password hash, reset token, session ID thô hoặc API secret.

## 12. Bước 9 — Kiểm thử toàn bộ flow

Không chỉ kiểm tra đăng nhập đúng mật khẩu. Cần kiểm tra các nhánh lỗi, race condition, tương thích hash và hành vi dưới tải.

### Kiểm thử đăng ký

- Đăng ký thành công tạo một bản ghi user và password hash.
- Hai tài khoản dùng cùng mật khẩu có hash khác nhau do salt riêng.
- Mật khẩu sai kiểu dữ liệu hoặc vượt giới hạn bị từ chối.
- Email trùng được xử lý nhất quán và không tạo hai tài khoản.
- Không có password hoặc hash trong log, trace hay response.

### Kiểm thử đăng nhập

- Mật khẩu đúng xác thực thành công.
- Mật khẩu sai thất bại.
- Email không tồn tại và mật khẩu sai có phản hồi công khai tương đương.
- Hash sai định dạng không làm tiến trình sập hoặc bỏ qua xác minh.
- Tài khoản bị vô hiệu hóa không nhận session.
- MFA được yêu cầu theo chính sách.
- Session ID được xoay vòng sau đăng nhập.
- Hash cũ được nâng cấp đúng sau xác minh thành công.
- Hash không được nâng cấp khi xác minh thất bại.

### Kiểm thử đổi và reset mật khẩu

- Đổi mật khẩu yêu cầu xác thực hiện tại hoặc step-up.
- Reset token hết hạn bị từ chối.
- Reset token đã dùng không thể dùng lần thứ hai.
- Hai request reset đồng thời không thể cùng tiêu thụ một token.
- Hash mới được tạo bằng cấu hình mục tiêu.
- Session/token cũ bị thu hồi theo chính sách.
- Thông báo forgot-password không tiết lộ email tồn tại.

### Kiểm thử thuật toán và migration

- Argon2id hash verify đúng với mật khẩu ban đầu.
- Hash bcrypt, scrypt và PBKDF2 cũ được xác minh bằng verifier tương ứng nếu nằm trong phạm vi hỗ trợ.
- Hash legacy thành công được nâng cấp sang Argon2id.
- Hash sai định dạng hoặc thuật toán không nằm trong allowlist bị từ chối an toàn.
- Tham số ngoài phạm vi được chặn trước khi chạy KDF.
- Mật khẩu Unicode và biên kích thước được xử lý nhất quán.
- Hash bcrypt cũ có hành vi giới hạn 72 byte được xử lý theo kế hoạch tương thích, không cắt âm thầm.

### Kiểm thử hiệu năng và chống lạm dụng

- Đo hash/verify p50, p95, p99 trên hạ tầng đại diện.
- Tải đồng thời không làm vượt giới hạn CPU/RAM hoặc gây OOM.
- Rate limit và concurrency limit hoạt động khi có request tăng đột biến.
- Queue có giới hạn và hệ thống từ chối có kiểm soát khi quá tải.
- Timing và response không tạo khác biệt dễ khai thác để enumeration.
- Autoscaling và phục hồi sau tải cao hoạt động trong ngân sách.

## 13. Bước 10 — Triển khai và vận hành

Không phát hành toàn bộ thay đổi cùng lúc nếu hệ thống đang phục vụ người dùng. Chia rollout thành các giai đoạn tương thích.

1. **Chuẩn bị:** kiểm kê định dạng hash, backup, cấu hình KDF và dependency hiện tại.
2. **Thêm verifier mới:** triển khai khả năng verify Argon2id cùng các định dạng cũ được phê duyệt.
3. **Đổi luồng tạo hash:** đăng ký, đổi mật khẩu và reset bắt đầu tạo Argon2id hash mới.
4. **Canary:** bật cho một nhóm nhỏ hoặc một phần traffic, theo dõi latency, lỗi và tài nguyên.
5. **Rehash-on-login:** nâng cấp hash cũ sau khi xác minh thành công.
6. **Theo dõi cohort cũ:** đo số tài khoản còn dùng định dạng cũ mà không ghi hash.
7. **Xử lý tài khoản không hoạt động:** yêu cầu reset hoặc áp dụng ngoại lệ có thời hạn theo chính sách.
8. **Loại bỏ verifier cũ:** chỉ sau khi xác nhận không còn tài khoản hợp lệ cần định dạng đó và đã có phê duyệt.
9. **Review lại:** benchmark định kỳ và sau thay đổi lớn về hạ tầng, runtime, tải hoặc chính sách.

### Rollback

Rollback binary không tự động đảo ngược hash đã được tạo. Phiên bản ứng dụng cũ phải có khả năng đọc định dạng hash mới trước khi hệ thống bắt đầu ghi định dạng đó. Nếu không, người dùng có thể không đăng nhập được sau rollback.

Kế hoạch rollback cần xác định:

- Phiên bản nào có thể verify từng định dạng hash.
- Có thể tắt ghi định dạng mới mà vẫn verify hash mới hay không.
- Cách xử lý user đã rehash trong giai đoạn canary.
- Điều kiện dừng khi p99, error rate hoặc memory/CPU vượt ngưỡng.
- Ai phê duyệt rollback và ai xác minh sau khi rollback.

Không lưu mật khẩu rõ hoặc giữ bản sao mật khẩu để phục vụ rollback. Nếu phiên bản cũ không thể verify hash mới, phải có chiến lược tương thích được thiết kế trước.

## 14. Bảo vệ secret và cấu hình

Hash và salt thường nằm cùng database. Nếu dùng pepper, pepper phải được lưu tách biệt trong secret manager hoặc HSM và quyền sử dụng cần giới hạn theo workload. Không đưa pepper vào source code, image container, file cấu hình công khai hoặc log.

Các nguyên tắc:

- Chỉ authentication service được quyền dùng pepper cần thiết.
- Tách quyền sử dụng secret khỏi quyền đọc, sửa, xuất hoặc xóa secret nếu nền tảng hỗ trợ.
- Ghi audit cho việc đọc và thay đổi secret.
- Có quy trình xoay vòng và tương thích với hash đã tạo.
- Không coi pepper là bắt buộc nếu hệ thống chưa có thiết kế vận hành phù hợp.
- Bảo vệ backup và snapshot bằng policy, mã hóa, phân quyền và audit riêng.
- Không cấp quyền đọc password hash cho support hoặc reporting nếu công việc không cần.

Nếu pepper bị lộ, cần đánh giá nhóm hash phụ thuộc khóa và khả năng kẻ tấn công có cả database. Xoay vòng pepper có thể yêu cầu quy trình chuyển đổi hoặc đặt lại mật khẩu vì không thể tạo lại hash từ mật khẩu gốc nếu người dùng không cung cấp.

## 15. Hồ sơ bàn giao dự án

Khi hoàn tất, nhóm cần bàn giao các artifact sau:

| Artifact | Nội dung |
| --- | --- |
| Sơ đồ kiến trúc | Thành phần, luồng dữ liệu, ranh giới tin cậy và nơi lưu credential |
| API contract | Endpoint, request/response, lỗi và yêu cầu xác thực |
| Schema database | User, hash metadata, session và reset token |
| Password hashing service | Hash, verify, nhận diện định dạng, needs-rehash và migration |
| Benchmark report | Phần cứng, phiên bản thư viện, tham số, latency, throughput, CPU/RAM và quyết định |
| Security test report | Kết quả kiểm thử đăng ký, login, reset, session, rate limit và log |
| Migration plan | Định dạng cũ, cách verify, rehash-on-login, deadline và cohort còn lại |
| Operations runbook | Dashboard, cảnh báo, xử lý quá tải, sự cố credential và rollback |
| Threat/risk register | Rủi ro còn lại, owner, thời hạn và biện pháp |

Không đưa password thật, hash người dùng, pepper hoặc token hoạt động vào artifact bàn giao. Ví dụ trong tài liệu và test fixture phải dùng dữ liệu giả.

### Mẫu cấu hình và quyết định

~~~text
Project:
Environment:
Password hashing target:
Library and version:
Memory cost:
Time cost:
Parallelism:
Benchmark date:
Hardware and container limits:
Verify p50/p95/p99:
Throughput:
CPU and memory peak:
Concurrency limit:
Supported legacy formats:
Migration deadline:
Session revocation policy:
Reset token expiry and one-time policy:
Rate-limit policy:
Monitoring owner:
Security approver:
Rollback criteria:
Residual risks:
Next review date:
~~~

## 16. Bài tập tình huống

Sau khi phát hành canary, nhóm phát hiện ba vấn đề:

1. Một số người dùng cũ không đăng nhập được vì hash được tạo bằng một phiên bản bcrypt có hành vi xử lý mật khẩu dài khác với phiên bản hiện tại.
2. p99 của endpoint đăng nhập tăng mạnh khi nhiều người dùng đăng nhập cùng lúc; CPU throttling xuất hiện trên container.
3. Một dashboard debug vô tình ghi request body của endpoint login trong một số lỗi.

Hãy lập kế hoạch xử lý:

- Xác định cách tìm cohort bcrypt cũ mà không ghi password hoặc hash vào log.
- Đề xuất cách giữ tương thích cho đến khi người dùng đăng nhập hoặc đặt lại mật khẩu.
- Chọn metric để xác định bottleneck là bcrypt, database hay CPU throttling.
- Đưa ra biện pháp giới hạn concurrency và điều kiện dừng canary.
- Xử lý request body đã bị ghi vào log, giới hạn quyền đọc và đánh giá token/credential có thể bị lộ.
- Đề xuất kiểm thử hồi quy cho password Unicode và độ dài tính theo byte.

**Gợi ý trả lời:** Kiểm kê định dạng, phiên bản và metadata hash để xác định cohort; không suy đoán từ email hoặc ghi hash ra log. Duy trì verifier legacy đã được kiểm tra trong thời hạn có kiểm soát, sau khi verify thành công thì rehash nếu mật khẩu được xử lý tương thích; với trường hợp không thể xác minh an toàn, dùng reset flow. Đo thời gian KDF riêng, query latency, CPU throttling, concurrency, queue và p95/p99. Giới hạn số phép verify đồng thời, queue hữu hạn và dừng rollout khi SLO hoặc tài nguyên vượt ngưỡng. Với log, hạn chế quyền truy cập ngay, bảo toàn bằng chứng cần thiết, xử lý theo chính sách retention, xác định nội dung nhạy cảm và thu hồi token nếu có khả năng bị lộ. Kiểm thử bằng dữ liệu giả có biên byte và Unicode qua mọi luồng.

## 17. Tiêu chí nghiệm thu

- [ ] Đăng ký tạo hash bằng Argon2id và salt riêng.
- [ ] Hash được lưu ở định dạng có metadata đủ để verify.
- [ ] Không có mật khẩu dạng rõ hoặc hash trong log, trace và analytics.
- [ ] Đăng nhập xác minh bằng API thư viện và phản hồi lỗi chung.
- [ ] Dummy verification và rate limit được đánh giá để giảm enumeration.
- [ ] KDF concurrency và queue có giới hạn.
- [ ] Session được tạo sau xác thực/MFA và có thể thu hồi.
- [ ] Logout thu hồi session phía server.
- [ ] Change password xác minh người dùng và xử lý session cũ.
- [ ] Reset token có entropy cao, lưu dưới dạng hash, hết hạn và dùng một lần.
- [ ] Hash legacy được xác minh đúng định dạng và nâng cấp sau login thành công.
- [ ] Thuật toán/parameter không nằm trong allowlist bị từ chối an toàn.
- [ ] Benchmark có p95/p99, throughput, CPU, RAM và tải đồng thời.
- [ ] Có test cho mật khẩu Unicode, giới hạn kích thước và bcrypt 72 byte nếu hỗ trợ legacy.
- [ ] Có dashboard, cảnh báo, runbook và điều kiện rollback.
- [ ] Artifact bàn giao không chứa credential hoặc dữ liệu xác thực thật.

## 18. Câu hỏi tự đánh giá

1. Vì sao password hashing phù hợp để lưu mật khẩu hơn mã hóa hai chiều?
2. Salt có cần giữ bí mật không và vì sao mỗi tài khoản cần salt riêng?
3. Vì sao dự án chọn Argon2id cho hash mới nhưng vẫn cần verifier bcrypt hoặc PBKDF2?
4. Tham số memory/time/parallelism ảnh hưởng thế nào đến bảo mật và năng lực hệ thống?
5. Vì sao không thể chuyển toàn bộ hash cũ sang Argon2id nếu không có mật khẩu gốc?
6. Dummy hash giúp giảm account enumeration nhưng không thay thế kiểm soát nào?
7. Vì sao phải giới hạn concurrency khi KDF có chi phí cao?
8. Reset token nên được lưu và sử dụng như thế nào?
9. Khi nào rehash-on-login là phù hợp và khi nào cần yêu cầu đặt mật khẩu mới?
10. Vì sao rollback cần tính đến định dạng hash đã ghi vào database?

**Gợi ý trả lời:** Password hashing là một chiều và cho phép xác minh mà không cần khôi phục mật khẩu. Salt không phải bí mật; salt riêng làm cho cùng mật khẩu tạo hash khác nhau và cản trở bảng tra cứu tính sẵn. Argon2id là mục tiêu mới của dự án, còn verifier cũ giúp duy trì tương thích trong lúc di trú. Tham số KDF tăng chi phí dò đoán nhưng cũng tăng latency và tiêu thụ CPU/RAM. Không thể lấy một hash cũ làm đầu vào rồi coi kết quả mới là hash của mật khẩu gốc; cần mật khẩu sau khi xác minh hoặc reset. Dummy hash giảm chênh lệch xử lý khi tài khoản không tồn tại nhưng không thay rate limit, MFA hoặc kiểm soát timing. Concurrency limit bảo vệ CPU/RAM và giữ queue hữu hạn. Reset token cần ngẫu nhiên, có hạn, lưu hash và chỉ dùng một lần. Rehash-on-login nâng cấp hash khi mật khẩu đã được xác minh; nếu mật khẩu có thể đã bị lộ hoặc đoán được thì phải đặt mật khẩu mới. Rollback cần phiên bản ứng dụng có khả năng verify định dạng hash đã ghi.

## 19. Duy trì flow sau khi phát hành

Luồng đăng nhập không kết thúc ở thời điểm triển khai. Nhóm cần review benchmark định kỳ và sau thay đổi phần cứng, runtime, thư viện, tải hoặc yêu cầu bảo mật. Theo dõi tỷ lệ tài khoản theo thuật toán và tham số để biết tiến độ di trú; đặt thời hạn cho định dạng cũ; kiểm tra reset và session revocation qua diễn tập.

Khi có sự cố database hoặc backup leak, xác định hash, token và secret nào có thể bị truy cập; bảo toàn log; thu hồi phiên/token; yêu cầu đổi mật khẩu theo phạm vi và rủi ro. Rehash cùng mật khẩu cũ không làm mất nguy cơ nếu kẻ tấn công đã dò đoán được mật khẩu.

Một flow đăng nhập hoàn chỉnh phải chứng minh được cả ba điều: mật khẩu được lưu và xác minh đúng bằng KDF phù hợp; endpoint có thể chịu tải và chống lạm dụng; và người dùng có thể khôi phục, đổi mật khẩu, kết thúc phiên an toàn. Khi các yêu cầu này được kiểm thử, giám sát và gắn owner, password hashing trở thành một phần vận hành được của hệ thống xác thực.
