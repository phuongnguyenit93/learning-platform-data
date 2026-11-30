# Đăng nhập dùng bcrypt

Bài case study này mô tả cách một cổng khách hàng triển khai đăng nhập bằng bcrypt, từ lúc người dùng tạo mật khẩu đến khi xác minh, nâng cấp hash và theo dõi vận hành. Tình huống tập trung vào những quyết định thường gặp: chọn cost factor, xử lý mật khẩu dài, tránh tiết lộ tài khoản tồn tại, giới hạn tải xác minh và di trú hash cũ.

Password hashing là một phần quan trọng của hệ thống xác thực. Khi database bị lộ, password hash có thể bị dùng để thử đoán mật khẩu ngoại tuyến. bcrypt làm cho mỗi lần thử tốn tài nguyên hơn so với hash nhanh thông thường, nhưng mức bảo vệ phụ thuộc vào cost factor, độ mạnh của mật khẩu, cách thư viện xử lý đầu vào và việc hệ thống có giữ bí mật hash hay không. bcrypt cũng không thay thế HTTPS, MFA, rate limit hoặc quản lý phiên.

Sau case study, người học có thể:

- Mô tả luồng đăng ký, đăng nhập và xác minh mật khẩu bằng bcrypt.
- Chọn cost factor dựa trên benchmark và ngân sách tài nguyên.
- Xử lý giới hạn đầu vào bcrypt theo byte và tránh cắt mật khẩu âm thầm.
- Giảm rủi ro account enumeration và lạm dụng endpoint đăng nhập.
- Nâng cấp cost factor sau lần đăng nhập thành công và di trú hash cũ.
- Xây dựng kiểm thử và giám sát cho luồng xác thực.

## 1. Bối cảnh hệ thống

Một cổng khách hàng cho phép người dùng đăng ký bằng email và mật khẩu. Dịch vụ xác thực được xây dựng bằng Node.js, dùng một thư viện bcrypt được duy trì để tạo và xác minh hash. Database lưu email đã chuẩn hóa theo chính sách của sản phẩm, password hash và metadata tài khoản. Dịch vụ dùng HTTPS, tạo session sau khi đăng nhập thành công và hỗ trợ MFA cho các thao tác có rủi ro cao.

Ban đầu, hệ thống được triển khai với một cost factor cố định. Sau vài năm, số người dùng và lưu lượng đăng nhập tăng. Một đợt review phát hiện cost factor chưa được benchmark lại trên hạ tầng hiện tại; một số tài khoản cũ được tạo bằng phiên bản thư viện khác; và biểu mẫu đăng ký không nói rõ giới hạn đầu vào của bcrypt.

Nhóm kỹ thuật đặt mục tiêu thiết kế lại luồng đăng nhập theo các yêu cầu:

1. Mật khẩu được băm bằng bcrypt với salt riêng cho mỗi tài khoản.
2. Cost factor được chọn từ benchmark trên hạ tầng tương đương production.
3. Xác minh dùng API của thư viện, không tự viết thuật toán hoặc so sánh hash thủ công.
4. Người dùng không thể phân biệt tài khoản không tồn tại với mật khẩu sai qua thông báo lỗi.
5. Tải xác minh được giới hạn để tránh endpoint đăng nhập tiêu thụ hết CPU.
6. Hash cũ có thể được xác minh trong giai đoạn chuyển đổi và nâng cấp có kiểm soát.
7. Không có mật khẩu hoặc hash người dùng xuất hiện trong log, analytics hay báo cáo.

## 2. Kiến trúc và luồng dữ liệu

Các thành phần chính:

| Thành phần | Trách nhiệm |
| --- | --- |
| Web/mobile client | Thu thập email và mật khẩu, gửi qua HTTPS |
| Authentication API | Kiểm tra dữ liệu đầu vào, rate limit, điều phối xác minh bcrypt |
| User database | Lưu định danh tài khoản, password hash và trạng thái |
| bcrypt library | Tạo hash và xác minh mật khẩu theo định dạng đã lưu |
| Session service | Tạo, làm mới và thu hồi phiên sau khi xác thực |
| Monitoring/SIEM | Theo dõi latency, lỗi, hành vi đăng nhập và dấu hiệu lạm dụng |

Luồng đăng ký:

~~~mermaid
flowchart TD
    A[Người dùng nhập email và mật khẩu] --> B[Client gửi qua HTTPS]
    B --> C[API kiểm tra dữ liệu và chính sách mật khẩu]
    C --> D[Đo độ dài đầu vào theo byte]
    D --> E[bcrypt tạo salt và hash với cost đã chọn]
    E --> F[Lưu hash và metadata tài khoản]
    F --> G[Trả kết quả đăng ký]
~~~

Luồng đăng nhập:

~~~mermaid
flowchart TD
    A[Người dùng gửi thông tin đăng nhập] --> B[HTTPS và rate limit]
    B --> C[Tra cứu tài khoản]
    C --> D{Có tài khoản và đầu vào hợp lệ?}
    D -->|Có| E[bcrypt compare với hash đã lưu]
    D -->|Không| F[bcrypt compare với dummy hash]
    E --> G{Mật khẩu đúng?}
    F --> H[Trả lỗi chung]
    G -->|Không| H
    G -->|Có| I[Kiểm tra MFA và trạng thái tài khoản]
    I --> J[Tạo session]
    J --> K[Kiểm tra cost và nâng cấp hash nếu cần]
~~~

Sơ đồ là luồng logic minh họa. Triển khai thực tế cần kiểm soát thứ tự xử lý, giới hạn concurrency và các trường hợp tài khoản bị khóa, vô hiệu hóa hoặc yêu cầu MFA.

## 3. Tạo mật khẩu và lưu bcrypt hash

Khi người dùng đăng ký hoặc đổi mật khẩu, ứng dụng không mã hóa mật khẩu để lưu lại. Ứng dụng gọi hàm hash của thư viện bcrypt. Thư viện tạo salt ngẫu nhiên và đưa salt cùng mật khẩu qua thuật toán để tạo giá trị hash. Salt được lưu trong định dạng hash; không cần lưu một salt dùng chung trong bảng riêng.

Một chuỗi bcrypt thường mã hóa thông tin phiên bản, cost factor, salt và kết quả hash trong cùng một định dạng. Cấu trúc cụ thể phụ thuộc biến thể và thư viện. Khi xác minh, thư viện đọc thông tin này để thực hiện phép tính tương ứng. Không tự cắt chuỗi, tự tách salt hoặc tự ghép các trường bằng mã ứng dụng nếu thư viện đã cung cấp API chuẩn.

### Ví dụ tạo hash bằng Node.js

Ví dụ dùng API bất đồng bộ của một thư viện bcrypt tương thích. Tên package và cách import cần điều chỉnh theo thư viện đã được dự án phê duyệt.

~~~javascript
const bcrypt = require("bcrypt");

const BCRYPT_COST = loadApprovedCostFromConfig();
const MAX_BCRYPT_INPUT_BYTES = 72;

async function createPasswordHash(password) {
  if (typeof password !== "string") {
    throw new Error("Invalid password input");
  }

  const byteLength = Buffer.byteLength(password, "utf8");
  if (byteLength > MAX_BCRYPT_INPUT_BYTES) {
    throw new Error("Password exceeds the supported length");
  }

  // bcrypt.hash tạo salt ngẫu nhiên riêng cho lần gọi này.
  return await bcrypt.hash(password, BCRYPT_COST);
}
~~~

Các điểm cần giữ:

- Cost được lấy từ cấu hình đã được phê duyệt và benchmark, không nhận từ request của người dùng.
- Dùng API bất đồng bộ để tránh chặn event loop trong lúc bcrypt tính toán.
- Không tự tạo salt cố định hoặc dùng cùng salt cho nhiều tài khoản.
- Không ghi password, salt hay hash vào log.
- Không cắt mật khẩu khi vượt giới hạn đầu vào.
- Không dùng hash nhanh như SHA-256 đơn lẻ thay cho bcrypt.

### Giới hạn 72 byte

Các triển khai bcrypt truyền thống chỉ xử lý tối đa 72 byte đầu vào. Một số thư viện từ chối đầu vào dài hơn, trong khi một số triển khai cũ có thể cắt phần vượt quá. Giới hạn tính theo byte, không phải số ký tự. Mật khẩu có Unicode có thể chiếm nhiều byte cho một ký tự.

Ví dụ, hai mật khẩu có cùng 72 byte đầu tiên nhưng phần sau khác nhau có thể bị xem như cùng đầu vào nếu thư viện cắt phần vượt quá. Điều này làm giảm tính duy nhất của mật khẩu và có thể tạo ra hành vi xác thực ngoài mong đợi.

Đối với tài khoản mới, nếu dùng bcrypt trực tiếp, chính sách sản phẩm cần giới hạn độ dài theo byte và từ chối đầu vào vượt giới hạn với thông báo có thể hiểu được. Không tự cắt rồi tiếp tục đăng ký. Nếu sản phẩm cần hỗ trợ passphrase dài hơn, hãy cân nhắc thuật toán phù hợp như Argon2id hoặc một cấu trúc tiền xử lý bcrypt đã được thiết kế, kiểm thử và tài liệu hóa bởi thư viện đáng tin cậy. Không tự ghép SHA-256 rồi đưa vào bcrypt theo cách tùy tiện.

Đối với tài khoản cũ được tạo bởi thư viện có hành vi cắt đầu vào, không áp dụng ngay quy tắc mới mà chưa đánh giá tương thích. Xác định cohort bị ảnh hưởng, kiểm tra tài liệu phiên bản thư viện và lập kế hoạch yêu cầu đặt lại mật khẩu hoặc di trú an toàn. Không âm thầm đổi cách diễn giải mật khẩu khiến người dùng hợp lệ bị khóa ngoài tài khoản.

## 4. Chọn cost factor bằng benchmark

Cost factor của bcrypt điều khiển số vòng công việc theo cấp số nhân. Tăng cost thường làm thời gian tạo hash và xác minh tăng đáng kể. Điều này làm tăng chi phí cho mỗi lần thử mật khẩu của kẻ tấn công, nhưng cũng tăng chi phí cho mỗi lần đăng nhập hợp lệ.

Không có một cost factor duy nhất phù hợp với mọi hệ thống. Nhóm cần benchmark trên phần cứng và giới hạn tài nguyên gần production, với tải đơn lẻ và tải đồng thời. Chọn mục tiêu dựa trên:

- Ngân sách latency của endpoint đăng nhập.
- p50, p95 và p99 của thao tác verify.
- Throughput khi có nhiều đăng nhập cùng lúc.
- CPU utilization, CPU throttling và độ dài queue.
- Tỷ lệ timeout, lỗi và restart.
- Biên dự phòng cho giờ cao điểm và các sự kiện đăng nhập đồng loạt.
- Chi phí dò đoán ngoại tuyến cần đạt theo chính sách bảo mật.

Quy trình chọn cost:

1. Đo cấu hình hiện tại để tạo baseline.
2. Thử các cost factor được thư viện và chính sách bảo mật cho phép.
3. Đo hash generation và verify riêng biệt.
4. Chạy tải tăng dần để xác định điểm p95/p99 vượt SLO.
5. Kiểm tra năng lực khi một instance mất hoặc autoscaling chưa kịp mở rộng.
6. Chọn cost cao nhất vẫn đáp ứng yêu cầu bảo mật, latency và capacity với biên an toàn.
7. Ghi phiên bản thư viện, loại CPU, số core, runtime, cấu hình worker và ngày đo.

Không giảm cost chỉ để làm cho endpoint nhanh hơn khi chưa phân tích nguyên nhân. Database query chậm, CPU throttling, giới hạn thread pool hoặc queue không giới hạn cũng có thể gây latency. Cần đo riêng thời gian bcrypt để tránh quy nhầm mọi độ trễ cho thuật toán.

### Ví dụ bảng kết quả benchmark

Bảng sau là mẫu ghi kết quả; các ô được điền bằng số đo thực tế của môi trường, không phải giá trị khuyến nghị cố định.

| Cost factor | Verify p50 | Verify p95 | Verify p99 | CPU/RAM dưới tải | Đánh giá |
| --- | --- | --- | --- | --- | --- |
| Cũ | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | Baseline |
| Mức thử A | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | So với SLO và chính sách |
| Mức thử B | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | So với SLO và chính sách |
| Mức thử C | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | Ghi kết quả đo | So với SLO và chính sách |

Một cost được chọn phải được kiểm tra trong điều kiện tải cao điểm, không chỉ ở máy benchmark đang rảnh. bcrypt chủ yếu tiêu thụ CPU; khi số phép xác minh tăng, CPU và worker có thể bão hòa. Giới hạn concurrency và queue hữu hạn giúp tránh một đợt đăng nhập bất thường làm cạn tài nguyên.

## 5. Xác minh mật khẩu khi đăng nhập

Khi người dùng gửi email và mật khẩu, API tra cứu tài khoản rồi gọi hàm compare của thư viện bcrypt. Hàm compare nhận mật khẩu người dùng nhập và hash đã lưu, đọc salt/cost trong định dạng hash và tính toán để kiểm tra kết quả. Ứng dụng không cần tự tạo salt mới khi đăng nhập.

Ví dụ logic:

~~~javascript
const bcrypt = require("bcrypt");

async function verifyLogin(email, password) {
  if (typeof password !== "string") {
    return { authenticated: false };
  }

  const user = await users.findByNormalizedEmail(normalizeEmail(email));
  const byteLength = Buffer.byteLength(password, "utf8");
  const withinBcryptLimit = byteLength <= 72;

  // DUMMY_HASH là hash thử nghiệm được tạo trước bằng cost tương đương.
  // Không tạo dummy hash mới cho từng request.
  const hashToCheck =
    user && withinBcryptLimit ? user.passwordHash : DUMMY_HASH;

  const matches = await bcrypt.compare(password, hashToCheck);

  if (!user || !withinBcryptLimit || !matches) {
    return { authenticated: false };
  }

  if (!user.isActive) {
    return { authenticated: false };
  }

  return { authenticated: true, userId: user.id };
}
~~~

Đây là pseudocode minh họa cho hệ thống có chính sách từ đầu rằng mật khẩu bcrypt không vượt quá 72 byte. DUMMY_HASH phải có định dạng hợp lệ và cost gần với nhóm hash đang dùng. Với hệ thống có nhiều cost cũ, cần cân nhắc chiến lược dummy hash phù hợp và đánh giá timing bằng kiểm thử; không dùng một dummy hash cost thấp làm lộ khác biệt quá rõ.

Đối với hệ thống legacy từng chấp nhận mật khẩu dài hơn giới hạn bcrypt, phải xây dựng luồng tương thích riêng trước khi áp dụng kiểm tra độ dài ở trên. Không được thay đổi quy tắc xác minh đang hoạt động mà chưa xác định tài khoản bị ảnh hưởng. Có thể cần yêu cầu đặt lại mật khẩu cho cohort đã bị cắt đầu vào.

### Tránh account enumeration

Thông báo đăng nhập nên dùng cùng một nội dung cho email không tồn tại, mật khẩu sai hoặc tài khoản không được phép đăng nhập. Ví dụ: “Email hoặc mật khẩu không đúng.” Không trả về “Email chưa đăng ký” ở một trường hợp và “Sai mật khẩu” ở trường hợp khác nếu điều đó cho phép người ngoài dò danh sách tài khoản.

Một kỹ thuật bổ sung là dùng dummy hash đã tạo trước để thực hiện phép compare có chi phí tương đương khi tài khoản không tồn tại. Kỹ thuật này giúp giảm chênh lệch thời gian dễ quan sát, nhưng không bảo đảm timing hoàn toàn giống nhau. Cần đo thực tế, giữ thông báo chung và áp dụng rate limit.

Không dùng một thao tác bcrypt đồng bộ trong request handler nếu nó chặn event loop. Dùng API bất đồng bộ và giới hạn số phép xác minh đang chạy. Một kẻ tấn công có thể cố tình gửi nhiều yêu cầu để làm cạn CPU ngay cả khi không biết tài khoản hợp lệ.

## 6. Bảo vệ endpoint đăng nhập

KDF chậm làm tăng chi phí xác minh. Vì vậy, endpoint phải được bảo vệ khỏi việc bị gọi quá mức. Các kiểm soát nên phối hợp:

- Rate limit theo tài khoản, nguồn và tín hiệu rủi ro; không chỉ dựa vào IP vì nhiều người có thể dùng chung mạng.
- Giới hạn concurrency và dùng queue có kích thước hữu hạn.
- Đặt timeout và từ chối có kiểm soát khi hệ thống quá tải.
- Giám sát credential stuffing, brute force, nhiều lần thất bại và các đợt thử trên nhiều tài khoản.
- Tránh khóa tài khoản vĩnh viễn chỉ dựa trên số lần thất bại vì kẻ tấn công có thể lợi dụng để gây từ chối dịch vụ.
- Dùng MFA hoặc xác minh tăng cường cho thao tác nhạy cảm và tín hiệu rủi ro cao.
- Không tiết lộ tài khoản có tồn tại qua thông báo, mã lỗi hoặc khác biệt dễ đo thời gian.
- Giới hạn độ dài request body và kiểu dữ liệu đầu vào để tránh tiêu thụ tài nguyên ngoài dự kiến.

Rate limit bảo vệ luồng xác minh trực tuyến. Nó không giới hạn việc dò đoán ngoại tuyến nếu kẻ tấn công đã lấy được database hash. Khi database bị lộ, độ mạnh mật khẩu, cost factor, salt riêng và thời gian kẻ tấn công có thể tính toán trở nên quan trọng.

### Session sau khi xác thực

Sau khi bcrypt compare thành công, ứng dụng cần hoàn tất các bước kiểm tra trạng thái tài khoản và MFA trước khi tạo phiên có quyền truy cập. Session ID phải khó đoán, được bảo vệ qua HTTPS, có thời hạn phù hợp và có khả năng thu hồi. Đổi mật khẩu hoặc phát hiện tài khoản bị xâm phạm cần kích hoạt chính sách thu hồi phiên/token phù hợp.

Không đưa password hash vào session, cookie hoặc token. Session chỉ chứa định danh và thông tin cần thiết để tham chiếu trạng thái xác thực; quyền và thông tin nhạy cảm cần được kiểm tra ở phía máy chủ.

## 7. Nâng cấp cost factor sau đăng nhập thành công

Cost factor có thể cần tăng khi phần cứng mạnh hơn hoặc chính sách bảo mật thay đổi. bcrypt hash thường chứa cost đã dùng khi tạo. Sau khi compare thành công, ứng dụng có thể đọc cost từ hash thông qua API của thư viện. Nếu cost thấp hơn cấu hình mục tiêu, ứng dụng có thể tạo hash mới bằng mật khẩu vừa được xác minh rồi cập nhật database.

Ví dụ:

~~~javascript
const bcrypt = require("bcrypt");

async function upgradeHashIfNeeded(user, password) {
  const currentCost = bcrypt.getRounds(user.passwordHash);
  const targetCost = loadApprovedCostFromConfig();

  if (currentCost >= targetCost) {
    return;
  }

  const upgradedHash = await bcrypt.hash(password, targetCost);

  // Cập nhật có điều kiện để không ghi đè lần đổi mật khẩu đồng thời.
  await users.updatePasswordHashIfUnchanged({
    userId: user.id,
    expectedOldHash: user.passwordHash,
    newHash: upgradedHash
  });
}
~~~

Điều kiện quan trọng:

- Chỉ nâng cấp sau khi mật khẩu đã được xác minh thành công.
- Tạo salt mới thông qua thư viện bcrypt.
- Không lưu mật khẩu rõ để nâng cấp sau này.
- Cập nhật có điều kiện dựa trên hash cũ để tránh ghi đè một lần đổi mật khẩu xảy ra đồng thời.
- Ghi nhận kết quả nâng cấp bằng metadata không nhạy cảm, không ghi hash hoặc password.
- Nếu parse hash lỗi hoặc cost nằm ngoài phạm vi được hỗ trợ, không tiếp tục một phép tính không giới hạn; xử lý theo quy trình lỗi và điều tra dữ liệu.

Rehash trong lần đăng nhập thành công chỉ nâng cấp cách lưu mật khẩu. Nếu hash cũ đã bị lộ và mật khẩu có thể đã bị dò đoán, rehash cùng mật khẩu đó không làm mật khẩu trở nên mới. Người dùng thuộc phạm vi rủi ro cần được yêu cầu đặt mật khẩu mới và thu hồi phiên/token có liên quan.

## 8. Di trú hash từ hệ thống cũ

Giả sử hệ thống có ba nhóm tài khoản:

| Nhóm | Cách lưu hiện tại | Hướng xử lý |
| --- | --- | --- |
| A | bcrypt với cost đạt mục tiêu | Tiếp tục verify; không cần rehash nếu cấu hình còn được duyệt |
| B | bcrypt với cost thấp hơn mục tiêu | Rehash sau lần đăng nhập thành công |
| C | Hash nhanh cũ hoặc định dạng không còn được chấp nhận | Xác minh theo quy trình tương thích có kiểm soát, sau đó rehash hoặc yêu cầu đặt lại mật khẩu |

Trước khi di trú, kiểm kê định dạng hash, cost, phiên bản thư viện và cohort tài khoản. Không suy đoán thuật toán chỉ từ độ dài chuỗi. Xác định thư viện nào tạo hash, cách xử lý Unicode và giới hạn đầu vào ở từng phiên bản.

### Kế hoạch di trú

1. Triển khai code có thể nhận diện và verify các định dạng hợp lệ đang tồn tại.
2. Chuẩn hóa luồng tạo tài khoản và đổi mật khẩu sang cấu hình bcrypt mục tiêu.
3. Với tài khoản dùng bcrypt cost thấp, nâng cấp hash sau lần đăng nhập thành công.
4. Với tài khoản dùng hash nhanh hoặc định dạng không an toàn, đặt thời hạn chuyển đổi và xác định có cần yêu cầu reset ngay không.
5. Theo dõi số tài khoản còn dùng định dạng cũ mà không ghi giá trị hash vào metric.
6. Sau thời hạn, xử lý tài khoản không hoạt động theo chính sách: yêu cầu reset, khóa theo quy trình hoặc tiếp tục hỗ trợ có ngoại lệ được phê duyệt.
7. Gỡ bỏ code verify cũ sau khi xác nhận không còn tài khoản cần nó và có kế hoạch khôi phục phù hợp.

Không thể rehash hàng loạt hash cũ sang bcrypt nếu không có mật khẩu gốc. Hash là một chiều; hệ thống chỉ có thể nâng cấp khi người dùng cung cấp mật khẩu hợp lệ trong lần đăng nhập hoặc đặt mật khẩu mới. Không giải mã, dò đoán hoặc gửi hash cũ đến dịch vụ bên ngoài để tìm mật khẩu.

## 9. Xử lý sự cố nếu database bcrypt bị lộ

Nếu database chứa bcrypt hash bị truy cập trái phép, nhóm ứng phó cần xác định dữ liệu thực sự bị đọc hoặc trích xuất, khoảng thời gian, số tài khoản và các trường khác có trong bản sao. bcrypt làm chậm thử đoán ngoại tuyến nhưng không loại bỏ nguy cơ, đặc biệt khi người dùng chọn mật khẩu yếu hoặc cost factor thấp.

Các bước chính:

1. Bảo toàn audit log, IAM, network flow, backup metadata và bằng chứng truy cập.
2. Xác định database, replica, snapshot và file export nào có thể bị lộ.
3. Kiểm kê thuật toán, cost, định dạng và nhóm tài khoản trong phạm vi.
4. Xác minh pepper hoặc secret bổ sung có tồn tại và có bị truy cập hay không.
5. Thu hồi session/token có nguy cơ bị lộ; xoay vòng API key và secret dịch vụ nếu nằm trong dữ liệu bị ảnh hưởng.
6. Yêu cầu người dùng đặt mật khẩu mới theo đánh giá rủi ro, ưu tiên hash yếu hoặc tài khoản có dấu hiệu bị dò đoán.
7. Giám sát đăng nhập bất thường, credential stuffing và dấu hiệu sử dụng lại mật khẩu.
8. Thông báo theo quy trình pháp lý, quyền riêng tư và hợp đồng áp dụng.

Salt của bcrypt không phải bí mật và không cần xoay vòng riêng như một khóa. Việc tạo hash mới sẽ sinh salt mới. Nếu hệ thống có pepper bổ sung, phải đánh giá khóa đó riêng biệt và xử lý qua secret manager/HSM theo kế hoạch tương thích.

## 10. Kiểm thử và giám sát

Kiểm thử cần bao phủ cả tính đúng đắn, bảo mật và hiệu năng.

### Kiểm thử chức năng

- Đăng ký tạo hash bcrypt mới và salt khác nhau cho hai tài khoản có cùng mật khẩu.
- Đăng nhập đúng mật khẩu thành công.
- Đăng nhập sai mật khẩu thất bại với thông báo chung.
- Tài khoản không tồn tại nhận phản hồi không tiết lộ sự khác biệt.
- Hash có cost cũ được verify và nâng cấp đúng sau đăng nhập thành công.
- Hash không hợp lệ hoặc định dạng không hỗ trợ được xử lý an toàn.
- Đổi mật khẩu tạo hash mới và không làm lộ mật khẩu cũ.
- Cập nhật hash có điều kiện không ghi đè thay đổi mật khẩu đồng thời.

### Kiểm thử giới hạn đầu vào

- Mật khẩu ASCII trong giới hạn được xử lý nguyên vẹn.
- Mật khẩu Unicode được đo độ dài theo byte UTF-8.
- Mật khẩu vượt giới hạn được từ chối theo chính sách, không bị cắt im lặng.
- Tài khoản legacy có hành vi đầu vào cũ được xử lý theo kế hoạch di trú.
- Không có bước trim, lowercase hoặc chuẩn hóa ký tự ngoài chính sách đã công bố.

### Kiểm thử bảo mật và hiệu năng

- Kiểm tra rate limit và giới hạn concurrency.
- Gửi tải đồng thời có kiểm soát để xác nhận p95/p99, CPU và queue nằm trong ngưỡng.
- Kiểm tra endpoint không tiết lộ tài khoản tồn tại qua thông báo hoặc timing rõ rệt.
- Xác nhận mật khẩu, hash, salt và token không xuất hiện trong log, trace, analytics hoặc crash report.
- Kiểm tra session có thể thu hồi sau đổi mật khẩu hoặc sự cố.
- Kiểm tra thư viện và runtime được cập nhật theo quy trình quản lý dependency.

### Metric vận hành

| Metric | Mục đích |
| --- | --- |
| Login success/failure rate | Phát hiện thay đổi hành vi xác thực |
| bcrypt verify latency p50/p95/p99 | Theo dõi trải nghiệm và chi phí KDF |
| bcrypt operations in flight | Theo dõi concurrency |
| CPU utilization/throttling | Phát hiện bão hòa CPU |
| Queue depth và timeout | Phát hiện yêu cầu chờ hoặc bị loại bỏ |
| Tỷ lệ tài khoản theo nhóm cost | Theo dõi tiến độ nâng cấp mà không lộ hash |
| Số lỗi định dạng hash | Phát hiện dữ liệu lỗi hoặc thay đổi không tương thích |
| Rate-limit events | Nhận diện lạm dụng endpoint |

Metric không được chứa email đầy đủ nếu không cần thiết, mật khẩu, hash, salt, session token hoặc API key. Dùng định danh đã giảm thiểu hoặc số liệu tổng hợp phù hợp với mục đích vận hành.

## 11. Những quyết định sai thường gặp

- **Dùng một cost factor vì thấy ví dụ trên Internet.** Phần cứng và tải của mỗi hệ thống khác nhau; cần benchmark và áp dụng chính sách được phê duyệt.
- **Dùng SHA-256 đơn lẻ trước bcrypt.** Không tự thêm một lớp tiền xử lý không được thiết kế và kiểm thử; có thể tạo vấn đề tương thích hoặc cấu trúc bảo vệ sai.
- **Tự tạo salt cố định.** Mỗi mật khẩu cần salt riêng; dùng API hash chuẩn để thư viện quản lý salt.
- **Cắt mật khẩu về 72 byte.** Hai mật khẩu khác nhau có thể trở thành cùng đầu vào; phải từ chối hoặc dùng giải pháp phù hợp với passphrase dài.
- **So sánh hash bằng toán tử chuỗi.** Dùng API compare của thư viện bcrypt.
- **Chạy bcrypt đồng bộ trong request handler.** Có thể chặn event loop và làm suy giảm toàn bộ dịch vụ.
- **Không giới hạn số lần verify đồng thời.** Một đợt request có thể làm cạn CPU.
- **Thông báo riêng cho email không tồn tại.** Làm lộ danh sách tài khoản.
- **Nâng cost mà không hỗ trợ hash cũ.** Có thể khiến tài khoản chưa đăng nhập bị khóa ngoài hệ thống.
- **Rehash mật khẩu cũ sau sự cố và coi như đã khắc phục.** Nếu mật khẩu đã bị dò đoán, cần yêu cầu người dùng tạo mật khẩu mới.
- **Ghi hash vào log để debug.** Log trở thành bản sao database credentials và mở thêm đường rò rỉ.

## 12. Kết luận tình huống và câu hỏi thảo luận

Trong case study, nhóm kỹ thuật triển khai luồng đăng nhập dùng bcrypt với salt riêng do thư viện tạo, cost factor được benchmark trên hạ tầng thực tế, API bất đồng bộ và giới hạn concurrency. Endpoint dùng thông báo lỗi chung, rate limit, kiểm tra MFA và quản lý session. Đầu vào được kiểm tra theo byte để tránh hành vi cắt mật khẩu không mong muốn; nhóm tài khoản legacy được xử lý bằng kế hoạch tương thích và đặt lại mật khẩu khi cần.

Hash bcrypt cũ có cost thấp được nâng cấp sau lần đăng nhập thành công bằng cách xác minh trước rồi tạo hash mới. Nhóm hash yếu hoặc có nguy cơ bị lộ được yêu cầu đổi mật khẩu theo phạm vi sự cố. Dashboard theo dõi latency, CPU, queue, lỗi và tiến độ di trú mà không lưu password hoặc hash vào metric.

Hãy thảo luận:

1. Vì sao cost factor cần được chọn từ benchmark của chính hệ thống?
2. Điều gì có thể xảy ra nếu thư viện bcrypt cắt mật khẩu vượt 72 byte?
3. Dummy hash giúp giảm rủi ro account enumeration như thế nào và nó không giải quyết được điều gì?
4. Vì sao nâng cost sau login thành công không thể thay thế việc reset mật khẩu sau database leak?
5. Những metric nào cần theo dõi để biết bcrypt đang làm chậm endpoint hoặc gây quá tải?

**Gợi ý trả lời:** Cost factor ảnh hưởng trực tiếp đến thời gian xác minh và khả năng chịu tải, nên cần được đo trên hạ tầng và lưu lượng thực tế. Giới hạn 72 byte có thể khiến các mật khẩu có cùng tiền tố được xem như nhau nếu thư viện cắt đầu vào. Dummy hash giúp làm cho trường hợp tài khoản không tồn tại vẫn thực hiện một phép bcrypt có chi phí tương tự, nhưng không bảo đảm timing bằng nhau và không thay thế rate limit. Nâng cost chỉ thay đổi chi phí hash của cùng mật khẩu; nếu mật khẩu cũ đã bị đoán, người dùng vẫn cần mật khẩu mới. Theo dõi p95/p99, throughput, CPU, concurrency, queue, timeout và tỷ lệ lỗi để đánh giá vận hành.

Đăng nhập dùng bcrypt an toàn là kết quả của nhiều quyết định phối hợp: tạo hash bằng thư viện chuẩn, salt riêng, cost được benchmark, xử lý đúng giới hạn đầu vào, xác minh có kiểm soát tải, bảo vệ phiên và di trú có kế hoạch. Khi từng quyết định được kiểm thử và giám sát, hệ thống vừa bảo vệ tốt hơn trước dò đoán ngoại tuyến vừa duy trì được trải nghiệm đăng nhập ổn định.
