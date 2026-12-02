# Heap dump: khi bộ nhớ dùng để xác minh mật khẩu trở thành dữ liệu nhạy cảm

**Heap dump** là bản chụp hoặc bản xuất dữ liệu của vùng **heap** mà một runtime dùng để quản lý các đối tượng, ví dụ chuỗi ký tự, mảng byte, cấu trúc dữ liệu, trạng thái request và một phần đối tượng của thư viện mật mã. Nó thường được tạo để điều tra lỗi thiếu bộ nhớ, memory leak hoặc sự cố hiệu năng. Nhưng nếu tiến trình đang xử lý đăng ký, đăng nhập, đổi mật khẩu hay reset tài khoản, heap dump có thể vô tình chứa **mật khẩu plaintext vừa được nhập, token reset, session token, TOTP secret, pepper hoặc những bản sao dữ liệu nhạy cảm khác**.

Vấn đề này khác với chuyện database lưu password hash. Ứng dụng vẫn phải nhận mật khẩu gốc **tạm thời trong bộ nhớ** để kiểm tra hoặc tạo hash. Dù database lưu Argon2id, bcrypt, scrypt hay PBKDF2 với **salt riêng và work factor đủ mạnh**, điều đó **không mã hóa ngược lại những byte plaintext đã tồn tại trong RAM** và không bảo đảm một file dump thu thập đúng lúc sẽ không chứa chúng.

Bài thuộc chương **Secret và bộ nhớ** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu chung của module là hiểu password hashing một chiều và xác minh an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Chủ đề **Heap dump** bổ sung một lớp bảo vệ khác: **giảm khả năng secret lọt vào bản chụp bộ nhớ, hạn chế người có thể tạo/đọc dump, quản lý dump như dữ liệu mật và ứng phó nếu dump bị lộ**.

**Nguyên tắc trọng tâm:** heap dump không phải file debug vô hại. Nó là **bản sao tiềm năng của dữ liệu đang hoạt động trong tiến trình**, và có thể nhạy cảm hơn nhiều so với một bộ log đã được che thông tin.

## 1. Heap là gì và heap dump thực sự ghi lại điều gì?

Một chương trình thường có nhiều vùng lưu trữ và cấu trúc quản lý bộ nhớ:

- **Heap:** vùng cấp phát động chứa object, mảng, string, buffer hoặc cấu trúc tương tự, tùy ngôn ngữ/runtime.
- **Stack:** vùng phục vụ lời gọi hàm và biến cục bộ theo cơ chế runtime; đôi khi biến cục bộ chỉ là tham chiếu tới object trong heap.
- **Vùng nhớ native hoặc ngoài heap:** thư viện native, vùng ánh xạ, direct buffer, bộ nhớ do thư viện mật mã tự cấp phát.
- **Thanh ghi và trạng thái hệ điều hành:** có thể xuất hiện trong một bản chụp tiến trình ở cấp thấp, nhưng không nhất thiết trong heap dump cấp runtime.

**Heap dump** không phải lúc nào cũng ghi mọi byte RAM của một tiến trình. Định dạng và phạm vi phụ thuộc môi trường: Java HPROF heap dump thường lưu object và quan hệ tham chiếu; V8 heap snapshot mô tả object graph và có thể chứa giá trị chuỗi; một **core dump** ở cấp hệ điều hành có phạm vi khác và có thể chứa các vùng bộ nhớ không nằm trong heap quản lý.

| Loại dữ liệu chẩn đoán | Mục tiêu thông thường | Có thể chứa plaintext secret? | Điểm cần nhớ |
|---|---|---|---|
| **Heap dump / heap snapshot** | Xem object, tham chiếu, retained size, memory leak | **Có thể** | Cần xử lý như dữ liệu nhạy cảm vì object chứa secret |
| **Core dump / crash dump** | Điều tra trạng thái tiến trình khi lỗi | **Có thể**, kể cả vùng nhớ ngoài managed heap | Phạm vi phụ thuộc OS/cấu hình và định dạng |
| **Thread dump / stack trace** | Kiểm tra luồng, stack frame, deadlock | Có thể lộ metadata hoặc giá trị nếu công cụ ghi tham số; thường khác heap dump | Không coi mọi thread dump là bản sao toàn heap |
| **Allocation profile** | Thống kê vị trí/số lượng cấp phát | **Phụ thuộc công cụ**, thường không cần nội dung object | Không đánh đồng profile tổng hợp với full dump |
| **Go heap pprof profile thông thường** | Tổng hợp thông tin allocation/in-use objects theo stack | Thông thường **không** chứa toàn bộ byte object | Vẫn cần bảo vệ endpoint chẩn đoán và metadata |
| **Python `tracemalloc` snapshot** | Theo dõi vị trí và lượng bộ nhớ cấp phát | Thông thường **không** là bản dump plaintext của mọi object | Các công cụ khác có thể chụp nội dung memory sâu hơn |
| **Application log/tracing** | Quan sát hành vi và lỗi | Có thể, nếu code ghi bí mật | Che log không đồng nghĩa dump cũng sạch |

Vì thế không nên kết luận “chúng tôi chỉ xuất profile” hoặc “công cụ này gọi là snapshot” mà chưa xem **nó thực sự thu thập những trường gì**. Ngược lại, không nên tuyên bố mọi loại memory profile đều chứa mật khẩu plaintext như full heap dump.

## 2. Secret nào có thể xuất hiện trong heap?

Trong một dịch vụ xử lý xác thực, những giá trị nhạy cảm có thể xuất hiện trong heap ở nhiều thời điểm:

| Loại dữ liệu | Nguồn xuất hiện | Hậu quả khi lộ |
|---|---|---|
| **Mật khẩu plaintext** | Body request, input DTO, string, buffer trước/sau mã hóa UTF-8 | Có thể dùng để thử đăng nhập hoặc ở dịch vụ khác nếu bị tái sử dụng |
| **Password hash, salt, cost** | Bản ghi credential được tải từ DB, đối tượng verifier | Có thể hỗ trợ dò đoán ngoại tuyến nếu hash bị lấy |
| **Pepper hoặc khóa HMAC phục vụ password hashing** | Cấu hình, secret manager, cache, thư viện mật mã | Nếu lộ cùng hash, có thể giảm hiệu quả lớp bảo vệ tách biệt |
| **Reset/recovery token** | Link, request body, cấu trúc challenge | Có thể dùng để đặt lại mật khẩu nếu token còn hiệu lực |
| **Session cookie, access/refresh token** | Header, middleware, auth context, cache | Có thể cho truy cập mà không cần nhập lại password/MFA |
| **TOTP shared secret hoặc recovery code** | Enrollment, verification, secret cache | Có thể giúp vượt lớp xác thực thứ hai |
| **API key/DB credentials** | Environment/config object, client SDK | Có thể mở rộng phạm vi xâm nhập sang hạ tầng khác |
| **Dữ liệu người dùng trong request** | Form, JSON, object model, queue | Nguy cơ rò rỉ thông tin cá nhân và nghiệp vụ |

Một dump có thể chứa **nhiều bản sao của cùng secret**. Ví dụ mật khẩu nhập ở form đi qua raw request body, parser JSON, DTO, validator, hàm encode, adapter thư viện KDF và một object exception. Giải phóng một biến không chứng minh mọi bản sao đã biến mất.

### Dòng đi của một mật khẩu trong tiến trình

~~~mermaid
flowchart TD
    A["HTTPS request có mật khẩu"] --> B["TLS termination / framework nhận dữ liệu"]
    B --> C["Body buffer và parser"]
    C --> D["Object request / DTO / validator"]
    D --> E["Chính sách encoding và Unicode"]
    E --> F["Password KDF verify/hash"]
    F --> G["Chỉ lưu hash có salt/cost trong DB"]
    C -. "Có thể còn bản sao" .-> H["Heap dump / memory snapshot"]
    D -. "Có thể còn tham chiếu" .-> H
    E -. "Có thể còn byte array" .-> H
    F -. "Phụ thuộc thư viện/native buffer" .-> H
    H --> I["File debug cần được bảo vệ như dữ liệu nhạy cảm"]
~~~

Sơ đồ mô tả **nguy cơ**, không khẳng định mọi dump chắc chắn chứa mọi bí mật. Sự hiện diện phụ thuộc **thời điểm**, object còn tồn tại hay đã được GC thu gom, cách runtime biểu diễn dữ liệu và mức độ chi tiết của công cụ.

## 3. Hai mô hình tấn công cần phân biệt

### 3.1. Lộ database password hash

Giả sử đối thủ lấy được bảng:

~~~text
account_id | algorithm | params | salt | password_hash
u-101      | Argon2id  | m,t,p  | S1   | H1
u-102      | bcrypt    | cost   | S2   | H2
~~~

Để tìm mật khẩu, họ thường phải thử từng ứng viên qua password KDF tương ứng. **Salt ngẫu nhiên riêng** giảm khả năng dùng lại phép tính giữa tài khoản; **work factor và memory hardness** tăng chi phí thử ngoại tuyến.

### 3.2. Lộ heap dump đúng lúc xử lý mật khẩu

Giả sử một dump vô tình lưu:

~~~text
request.password: "<ví dụ mật khẩu minh họa>"
user.passwordHash: "$argon2id$..."
session.refreshToken: "<giá trị đã che>"
runtimeConfig.pepper: "<giá trị đã che>"
~~~

Nếu plaintext thực sự hiện diện trong dump, đối thủ **không cần bẻ password hash để lấy plaintext đó**. Nếu refresh token còn sống, họ có thể tìm cách sử dụng quyền phiên theo thiết kế hệ thống. Nếu pepper nằm trong cùng phạm vi lộ, lớp bảo vệ tách biệt khỏi database có thể bị suy giảm.

**Không được đồng nhất hai trường hợp:** KDF vẫn có giá trị lớn khi chỉ hash bị lộ. Nhưng nó không thay thế kiểm soát **bộ nhớ tiến trình và artifact chẩn đoán**.

### 3.3. Heap dump không phải lỗi duy nhất có thể lộ secret trong RAM

Cùng mô hình dữ liệu này còn liên quan tới core dump, swap, hibernation, memory introspection của runtime, debugging console, crash report, cấu hình chụp trace quá chi tiết và dump được gửi tới hệ thống hỗ trợ. Bài tập trung vào heap dump, nhưng chính sách bảo vệ phải xem xét **mọi đường trích xuất bộ nhớ có thể chứa secret**, không chỉ đuôi file `.hprof`.

## 4. Heap dump được tạo ra bằng những con đường nào?

Heap dump có thể xuất hiện do thao tác chủ động hoặc một hành vi tự động:

1. **Điều tra memory leak:** kỹ sư tạo snapshot để tìm object giữ bộ nhớ quá lâu.
2. **Sự kiện out-of-memory:** runtime được bật tùy chọn tự xuất dump khi hết heap.
3. **Profiler/inspector:** công cụ chẩn đoán lấy heap snapshot, đôi khi từ xa.
4. **Crash collection:** hệ thống giám sát hoặc agent tự lấy artifact theo cấu hình.
5. **Container/VM troubleshooting:** operator lấy dữ liệu chẩn đoán từ workload để chuyển cho đội khác.
6. **CI/staging debug:** dump từ môi trường thử nghiệm có thể chứa **dữ liệu production bị sao chép sang**.
7. **Endpoint quản trị:** một API nội bộ cho phép xuất snapshot nếu không được bảo vệ và kiểm toán.

**Không nên mặc định rằng chỉ có admin hệ điều hành mới tạo được dump.** Tùy runtime, quyền attach/debug, quyền trong container, cổng inspector, endpoint diagnostics hoặc tài khoản dịch vụ có thể mở khả năng này. Phải xác minh **ai có quyền kích hoạt dump**, không chỉ ai có quyền đọc file sau khi tạo.

### Phân loại đường tạo dump theo mức rủi ro

| Đường tạo | Rủi ro chính | Biện pháp quản trị |
|---|---|---|
| Tự động khi OutOfMemory | Tạo dump đúng thời điểm có nhiều request/secret trong memory | Tắt mặc định ở production nếu không cần; khi bật phải có đường lưu và bảo vệ được phê duyệt |
| Chẩn đoán thủ công trên production | Operator có thể truy cập secret ngoài phạm vi công việc | Phê duyệt, quyền tối thiểu, ghi audit, giới hạn phạm vi và thời hạn |
| Cổng profiler/inspector mở mạng | Bên không có quyền có thể truy cập trạng thái runtime | Không công khai cổng; phân tách mạng, xác thực/quyền và chính sách không mở production tùy tiện |
| Tự động upload crash artifact | Dump có thể ra ngoài miền tin cậy đến nhà cung cấp | Kiểm soát loại artifact, encryption, retention, hợp đồng và quyền đọc |
| Copy dump vào ticket/chat | Dữ liệu nhạy cảm lan sang nơi không được quản lý | Chặn/đào tạo, kênh truyền bảo mật, DLP và quy trình thay thế |
| Dump lưu trên shared volume | Người dùng/workload khác đọc được file | Tách volume, quyền file, encryption và xóa theo TTL |

**Quan trọng:** chỉ đổi tên file thành `debug.bin` hoặc nén file không làm nội dung ít nhạy cảm hơn.

## 5. Runtime khác nhau, khả năng lộ khác nhau

### 5.1. Java/JVM

Với nhiều triển khai JVM, heap dump định dạng HPROF chứa object, mảng và chuỗi còn được ghi nhận. Một `String` mật khẩu ở object request, một `char[]` chưa xóa hoặc đối tượng cấu hình giữ secret có thể xuất hiện nếu nằm trong snapshot. Tên trường/metadata có thể khiến việc xác định nơi lưu bí mật trở nên dễ hơn.

JVM HotSpot có tùy chọn **tạo heap dump khi OutOfMemoryError** nếu được bật. Chính sách production cần kiểm tra các tùy chọn dump, quyền attach và đường lưu. Không nên bật một tùy chọn tự tạo file lớn chứa secret tại thư mục chia sẻ chỉ vì nó giúp debug dễ hơn.

**Lưu ý:** xóa một `char[]` được ứng dụng sở hữu có thể giảm thời gian còn plaintext trong buffer ấy, nhưng không chứng minh parser, `String`, JNI hoặc thư viện không tạo bản sao khác.

### 5.2. Node.js/V8

Heap snapshot V8 có thể mô tả object graph, string và dữ liệu JavaScript còn được giữ tham chiếu. Một request body chứa `password`, object middleware, biến module chứa API key, hoặc string được giữ bởi closure có thể trở thành dữ liệu nhạy cảm trong snapshot.

Trong Node.js, `Buffer` có thể chứa byte nhạy cảm; việc nó được thể hiện đầy đủ trong **V8 heap snapshot** hay không phụ thuộc cách cấp phát và phạm vi snapshot, vì có các vùng **external/native memory**. Một snapshot V8 **không nhất thiết chứa mọi byte trong Buffer ngoài heap**, nhưng **không được suy ra từ đó rằng các Buffer bí mật luôn an toàn**: object tham chiếu, chuỗi gốc, file core dump hoặc công cụ memory khác vẫn có thể làm lộ dữ liệu.

Một ứng dụng dùng `JSON.stringify(request)` để ghi log có thể lộ mật khẩu mà không cần dump; việc chỉ che log cũng không khiến object trong heap biến mất.

### 5.3. Python

Python thường giữ mật khẩu dạng `str` và `bytes` immutable. Runtime/garbage collector không cung cấp bảo đảm rằng mọi bản sao đã được ghi đè ngay khi object hết tham chiếu. **`tracemalloc` snapshot** phục vụ theo dõi allocation không phải full memory dump của tất cả object values; cần phân biệt nó với debugger hoặc công cụ đọc bộ nhớ sâu hơn.

### 5.4. Go và thư viện native

Trong Go, string immutable và các byte slice có thể tồn tại trong heap tùy escape analysis và hành vi runtime. **Go heap profile pprof thông thường** tập trung vào thống kê cấp phát và stack, không phải bản xuất toàn bộ giá trị object. Nhưng một core dump, debugger hoặc snapshot khác vẫn có thể chứa dữ liệu tiến trình.

Các thư viện password KDF có thể dùng bộ nhớ native, vùng cấp phát lớn và các cơ chế dọn dữ liệu khác nhau. Không nên suy từ việc “object Java/Go đã bị GC” rằng native memory cũng đã được xóa, hoặc suy ngược lại.

### 5.5. Trình duyệt/mobile

Password input, DOM/JS strings, autofill và các trạng thái ứng dụng có thể ở bộ nhớ phía client. Heap snapshot trong DevTools chỉ nên dùng trên **dữ liệu test** khi có thể. Nếu người dùng hoặc extension độc hại có quyền đọc nội dung trang, việc lưu mật khẩu trong state lâu, analytics hoặc browser storage tăng bề mặt rò rỉ.

Trong ứng dụng web, JavaScript bị chèn qua **XSS** có thể đọc dữ liệu mà trang được phép truy cập, bao gồm input mật khẩu nếu code/DOM không được bảo vệ; password hashing tại server **không** giải quyết XSS trên client.

## 6. Vì sao xóa biến hoặc chờ Garbage Collector không đủ?

Đoạn code giả định:

~~~text
password = receivePassword()
hash = passwordHasher.hash(password)
password = null
~~~

Việc đặt biến bằng `null` thường chỉ **bỏ một tham chiếu**. Nó không phải lệnh bắt runtime ghi số 0 lên tất cả byte chứa secret. Có thể còn:

- Bản sao từ HTTP parser hoặc string decoder.
- Object DTO, validation result, closure hoặc exception được giữ tham chiếu.
- String immutable không hỗ trợ xóa tại chỗ.
- Byte buffer tạm do API encode tạo ra.
- Native allocation của thư viện.
- Vùng nhớ đã được giải phóng logic nhưng chưa được ghi đè vật lý.
- Cấu trúc cache hoặc async queue giữ request quá thời gian cần thiết.

Ngay cả khi đã **GC**, việc các byte cũ bị xóa khỏi mọi vùng nhớ **không phải bảo đảm chung**. Tùy thuật toán GC, thời điểm thu gom và cách sao chép/di chuyển object, có thể còn vùng nhớ chưa bị ghi đè. Đồng thời, dump phản ánh một **thời điểm**: secret có thể nằm trong buffer khi snapshot được tạo, dù sau đó code sẽ xóa nó.

### “Memory-hard” không có nghĩa “tự xóa bộ nhớ”

Argon2id và scrypt sử dụng tài nguyên bộ nhớ để tăng chi phí tấn công ngoại tuyến. **Memory-hardness không phải cơ chế bảo mật chống heap dump**. Dù thư viện có xóa các vùng làm việc sau phép tính, ứng dụng vẫn phải xem xét input plaintext, bản sao trước KDF, token, pepper và metadata còn ở runtime.

Ngược lại, **không nên giảm memory cost của Argon2id để dump nhỏ hơn**. Cần bảo vệ quy trình dump và giới hạn tài nguyên KDF, chứ không làm yếu password hashing.

## 7. Nguyên tắc giảm thời gian và phạm vi tồn tại của secret

Không thể xử lý mật khẩu mà **không có bất kỳ biểu diễn nào của nó trong bộ nhớ**. Mục tiêu thực tế là **giảm số bản sao, thời gian sống, số thành phần có quyền thấy secret và số artifact có thể trích xuất**.

### 7.1. Chỉ đưa secret tới nơi cần sử dụng

- Tách API xác thực khỏi các service nghiệp vụ không cần nhìn thấy plaintext.
- Không truyền password vào event bus, queue, cache phân tán hoặc hệ thống analytics.
- Không đưa password vào URL/query string; dùng kênh truyền phù hợp qua HTTPS.
- Không lưu cả request object trong cache của middleware hoặc telemetry.
- Nếu một request có cả mật khẩu và metadata, chỉ truyền **giá trị cần thiết** vào hàm password KDF; không truyền nguyên `request` vào nơi sẽ ghi debug.

### 7.2. Giảm lifetime

- Nhận mật khẩu, kiểm tra điều kiện rẻ và thực hiện hash/verify trong phạm vi xử lý rõ.
- Hạn chế giữ secret qua async boundary khi không cần, không đưa nó vào closure/scheduled job tồn tại lâu.
- Không lưu plaintext password để “hash về sau” nếu queue đang quá tải; dùng admission control và từ chối an toàn.
- Sau hash/verify, giải phóng tham chiếu và xóa **buffer mutable mà ứng dụng sở hữu** khi API cho phép.
- Thiết kế giới hạn đồng thời cho KDF để tránh tạo quá nhiều request object còn giữ secret trong queue.

### 7.3. Cẩn trọng với immutable strings

Trong nhiều môi trường, string là immutable. Không thể bảo đảm xóa tại chỗ một string đã được framework tạo. Chọn API nhận **mutable byte/char buffers** khi có thể và thích hợp, nhưng phải xác định số bản sao mà framework hoặc thư viện tạo ra.

Việc xóa một buffer **không được quảng bá là “mật khẩu chắc chắn biến mất khỏi RAM”**. Nó là biện pháp giảm thời gian tồn tại của **một bản sao đã biết**, không thay thế quyền và kiểm soát tạo heap dump.

## 8. Mã minh họa: xóa buffer mutable với giới hạn rõ ràng

### 8.1. Node.js: `Buffer.fill(0)` giảm thời gian tồn tại của một bản sao

Ví dụ giáo dục dùng mật khẩu giả:

~~~javascript
import argon2 from 'argon2';

// Chỉ minh họa cách xử lý một Buffer ứng dụng sở hữu.
// Trong HTTP handler, framework có thể đã tạo JS string/Buffer khác.
export async function createPasswordHashFromString(inputPassword) {
  const passwordBytes = Buffer.from(inputPassword, 'utf8');
  try {
    return await argon2.hash(passwordBytes, {
      type: argon2.argon2id,
      memoryCost: 65536,
      timeCost: 3,
      parallelism: 1,
    });
  } finally {
    // Xóa đúng Buffer này dù hash thành công hay thất bại.
    passwordBytes.fill(0);
  }
}
~~~

**Giới hạn cần hiểu trước khi dùng:**

1. `Buffer.from(inputPassword, 'utf8')` tạo **một bản sao byte mới**. `inputPassword` là JS string immutable vẫn có thể tồn tại trong bộ nhớ; `fill(0)` **không xóa string đó**.
2. Parser HTTP, framework validation và thư viện có thể đã/đang giữ bản sao khác.
3. Không đưa `passwordBytes` cho một tác vụ bất đồng bộ còn sử dụng sau khi `finally` chạy; vùng nhớ bị zero có thể phá tính đúng của phép xử lý.
4. Đảm bảo thư viện password hashing **thực sự hỗ trợ Buffer trong phiên bản sử dụng**, đồng thời có policy giới hạn byte/Unicode và KDF concurrency.
5. Các tham số Argon2id ở đây chỉ minh họa, không phải cấu hình được phê duyệt tự động cho mọi hệ thống.

**Đừng log `inputPassword` hoặc `passwordBytes` để chứng minh đã xóa đúng.** Thử nghiệm trên dữ liệu tổng hợp và tránh in bí mật ra console.

### 8.2. Java: xử lý `char[]` và xóa mảng do ứng dụng sở hữu

~~~java
import java.util.Arrays;

public final class PasswordInputExample {
    public static byte[] examplePasswordProcessing(char[] supplied) {
        try {
            // Pseudocode: triển khai thực tế cần encode Unicode nhất quán,
            // chọn password KDF được kiểm chứng và không giữ plaintext.
            return approvedPasswordKdfHash(supplied);
        } finally {
            Arrays.fill(supplied, '\0');
        }
    }

    private static byte[] approvedPasswordKdfHash(char[] supplied) {
        throw new UnsupportedOperationException(
            "Minh họa hợp đồng; dùng thư viện KDF thực tế"
        );
    }
}
~~~

Trong ví dụ này, `supplied` được xem là mảng mà phương thức **được phép xóa**. Trong code thật cần thỏa thuận ownership: nếu caller vẫn cần dùng `char[]`, việc xóa trong callee có thể gây lỗi chức năng. Ngoài ra, thao tác `Arrays.fill` không xóa các bản sao khác trong `String`, parser hay byte buffer native. Không coi ví dụ trên là một implementation KDF hoàn chỉnh.

### 8.3. Khi nào không được zero một buffer?

- Khi thư viện vẫn cần buffer để hoàn tất một phép tính bất đồng bộ.
- Khi buffer thuộc quyền sở hữu của thành phần khác và được chia sẻ hợp lệ.
- Khi hàm xử lý đã trả về nhưng một job còn dùng cùng dữ liệu.
- Khi việc xóa sai thời điểm khiến verify thất bại hoặc làm hỏng tính nhất quán.

Chính sách đúng là **có ownership và lifecycle rõ**, không “gọi `fill(0)` ở mọi nơi” theo phản xạ.

## 9. Pepper, KMS/HSM và ranh giới bộ nhớ

**Salt** là dữ liệu công khai, độc lập cho mỗi hash; nó thường được lưu cùng hash. **Pepper** là bí mật riêng phía máy chủ có thể hỗ trợ giảm nguy cơ khi **chỉ database chứa hash bị lộ**. Nhưng nếu code tải pepper từ secret manager rồi giữ dưới dạng string trong heap suốt vòng đời process, một heap dump có thể chứa bí mật đó.

Một hệ thống có pepper cần xét:

| Thiết kế | Điểm mạnh | Rủi ro với heap dump |
|---|---|---|
| Pepper hardcode trong source/config | Gần như không có lợi ích quản trị | Lộ trong mã nguồn, binary, dump và artifact |
| Pepper lấy từ environment rồi giữ trong JS/Java string | Dễ triển khai nhưng có bản sao trong tiến trình | Dump có thể chứa string/config object; core dump còn rộng hơn |
| Pepper lấy từ secret manager rồi cache trong memory | Tách khỏi DB, hỗ trợ quản lý truy cập | Cache vẫn có thể xuất hiện trong dump; cần TTL/quyền/rotation |
| Khóa HMAC được giữ trong HSM/KMS, ứng dụng gửi dữ liệu tới thao tác ký/MAC | Giảm nguy cơ khóa xuất hiện trong heap ứng dụng nếu giao thức phù hợp | Input/response vẫn có thể ở RAM; API phải giới hạn scope và quyền |

Không thể mặc định rằng dùng KMS/HSM khiến mọi secret **không bao giờ** xuất hiện trong bộ nhớ ứng dụng. Nếu API trả **giá trị khóa** cho process, giá trị đó vẫn có thể bị dump. Chỉ khi thao tác mật mã thực sự diễn ra trong vùng bảo vệ khóa và **khóa không được xuất thô**, ranh giới phơi nhiễm mới thay đổi rõ.

**Pepper không thay thế KDF có salt và work factor**, còn KMS không thay thế quản lý heap dump. Nếu pepper có khả năng đã bị lấy từ dump, cần đánh giá xoay vòng, chiến lược tái tạo hash từ plaintext hợp lệ hoặc reset, và phạm vi ảnh hưởng tới dữ liệu hash đã bị lộ.

## 10. Quản lý heap dump như một artifact mật

Các biện pháp giảm secret trong memory chỉ làm giảm xác suất/phạm vi lộ. **Quyền tạo và đọc dump** mới là rào chắn quan trọng nếu một dump thực sự cần xuất hiện.

### 10.1. Chính sách tạo dump

- **Không tự động tạo full heap dump trên production** khi không có nhu cầu được đánh giá/phê duyệt.
- Khi cần điều tra, tạo ticket có mục tiêu, chủ sở hữu, phạm vi, thời hạn, người phê duyệt và người được xem.
- Ưu tiên metric, stack trace được che, allocation profile tổng hợp hoặc tái hiện bằng **dữ liệu giả lập** trước khi quyết định cần full dump.
- Với dump production, xác nhận quy trình giảm tải rủi ro, nơi lưu và xóa, hạn mức dung lượng và đường vận chuyển trước khi bắt đầu.
- Không bật profiler hoặc inspector trên giao diện mạng công khai, không cấu hình endpoint dump cho mọi nhân viên truy cập.

### 10.2. Chính sách lưu trữ

| Kiểm soát | Mục tiêu |
|---|---|
| **Phân loại dữ liệu** | Xem dump có thể chứa credential, PII và secret, không phải “log kỹ thuật bình thường” |
| **Encryption at rest** | Giảm rủi ro nếu thiết bị/đối tượng lưu trữ bị sao chép không có quyền khóa |
| **TLS và kênh vận chuyển riêng** | Tránh rò rỉ khi chuyển dump cho người được phê duyệt |
| **Least privilege/RBAC** | Chỉ người cần thiết được tạo, tải, phân tích và xóa |
| **Quản lý key và log truy cập** | Có thể kiểm toán việc giải mã/tải và thu hồi quyền |
| **Retention ngắn có kiểm soát** | Tránh dump tồn tại nhiều tháng trong bucket/ticket/backup |
| **Cấm public URL và link chia sẻ không kiểm soát** | Tránh làm artifact lộ qua cấu hình cloud hoặc forwarding |
| **DLP/quét metadata theo chính sách** | Giúp phát hiện dump bị chuyển tới kênh không phù hợp |
| **Deletion và kiểm tra bản sao** | Xóa cả cache, download, artifact mirror, snapshot/backup theo khả năng và chính sách |

**Không nên dùng email thông thường, ticket không có phân quyền, chat nhóm rộng hoặc public object storage** để chuyển một dump production. Nếu cần cho nhà cung cấp phân tích, phải có phê duyệt và điều kiện xử lý dữ liệu phù hợp.

### 10.3. File đã xóa có còn tồn tại ở đâu khác?

Việc xóa file gốc không nhất thiết xóa:

- Bản sao tải về máy kỹ sư.
- File tạm của công cụ phân tích.
- Artifact CI/CD hoặc log của profiler.
- Bản sao tự đồng bộ trong cloud drive.
- Object versions, snapshots, backups hoặc kho lưu giữ theo chính sách.
- Bản sao đã đưa cho bên hỗ trợ thứ ba.

Trong môi trường lưu trữ được mã hóa đúng, **cryptographic erasure** (hủy khóa mã hóa dữ liệu) có thể hỗ trợ vô hiệu hóa bản sao còn sót, nhưng chỉ khi khóa được quản lý riêng và không còn khả năng giải mã qua bản sao khóa khác. Không tự tuyên bố mọi bản sao đã bị xóa chỉ vì một lệnh `delete` báo thành công.

## 11. Quyền tạo dump và môi trường container/cloud

Một dịch vụ chạy trong container không tự nhiên an toàn trước heap dump. Điều kiện thực tế phụ thuộc quyền của tiến trình, host, Kubernetes, runtime, tài khoản cloud và công cụ chẩn đoán.

### Những ranh giới nên kiểm tra

1. **Quyền attach/debug:** ai có thể gắn profiler hoặc debugger vào process?
2. **Quyền đọc hệ thống file:** dump được tạo ở volume nào, mode file và group ra sao?
3. **Quyền của workload:** container chạy với quyền tối thiểu hay có đặc quyền thừa?
4. **Đường xuất artifact:** sidecar, agent, log collector, support bundle có tự upload dump không?
5. **Network exposure:** có cổng debugging/profiling được public, port-forward không được kiểm soát hoặc API chẩn đoán không xác thực không?
6. **Quyền cloud IAM:** ai có quyền đọc object dump, tạo presigned URL, xem backup hoặc thay chính sách retention?
7. **Môi trường staging:** có dùng bản sao dữ liệu production hoặc tài khoản thật để reproduce lỗi không?

**Không nên cấp quyền debug production rộng chỉ để “tiện vận hành”**. Hãy dùng quyền có thời hạn, phê duyệt theo nhu cầu, audit và tách vai trò khi có thể. Một tổ chức có thể cho kỹ sư xem **thông số memory usage** mà không cấp quyền tải toàn bộ heap.

## 12. Tối ưu khả năng quan sát mà không cần full heap dump

Không phải mọi lỗi bộ nhớ đều cần dump chứa toàn bộ object. Có thể bắt đầu bằng các tín hiệu ít nhạy cảm hơn:

- Heap size, RSS, memory limit, garbage collection pause và allocation rate.
- KDF latency, số tác vụ đồng thời, thời gian chờ trong KDF queue.
- Số lượng request đang chờ, HTTP body size histogram, timeout và retry rate.
- Allocation profile tổng hợp theo stack, không thu giá trị object.
- Metric cache size, object count, TTL và retained references theo loại dữ liệu không nhạy cảm.
- Tái hiện tải trong staging với **tài khoản và mật khẩu giả**.
- Heap dump từ môi trường dùng **dữ liệu tổng hợp** khi bug có thể tái hiện mà không cần dữ liệu production.

### Tại sao Argon2id/scrypt có thể gây áp lực bộ nhớ?

Những KDF memory-hard cố ý dùng bộ nhớ để tăng chi phí dò đoán offline. Nếu mỗi phép Argon2id cấu hình dùng `M=64 MiB` và hệ thống cho `C=8` phép đồng thời, vùng làm việc cấu hình có thể xấp xỉ:

\[
M_{\mathrm{KDF}}\approx C\times M=8\times64=512\ \mathrm{MiB}.
\]

Đây là **ví dụ tính công suất**, không phải cấu hình mặc định. Tổng RSS còn bao gồm heap ứng dụng, overhead, memory allocator, native buffer, stack và cache. Với Argon2id và scrypt, phần bộ nhớ KDF có thể **không nằm trong heap được quản lý bởi JVM/V8**; heap dump không nhất thiết cho thấy toàn bộ chi phí bộ nhớ đang gây OOM.

Vì vậy, trước khi lấy dump để giải thích OOM, cần phân biệt:

~~~text
Managed heap pressure:
  objects, requests, cached strings, retained closures

Native/external memory pressure:
  KDF work areas, native allocations, direct buffers

Container/OS pressure:
  combined RSS, memory limits, page cache and other processes
~~~

Nếu OOM xuất phát từ memory-hard KDF chạy đồng thời quá mức, full heap dump có thể vừa **không phản ánh đủ native allocation**, vừa tạo ra một file nhạy cảm lớn. Điều tra nên kết hợp metric bộ nhớ process và giới hạn KDF concurrency.

## 13. Tình huống thực tế: dump khi out-of-memory

Giả sử một dịch vụ login có các đặc điểm:

~~~text
Argon2id memory cost        = 64 MiB / verification (ví dụ)
Max concurrent verifications = chưa có giới hạn
Incoming login requests      = tăng đột biến
Production heap dump on OOM  = đang bật
Dump storage                 = thư mục dùng chung trong container
~~~

Một đợt bot gửi request có thể làm tăng số phép verify và lượng RAM. Khi tiến trình OOM, cấu hình chẩn đoán tự tạo dump. Nếu dump giữ request objects hoặc secret trong heap, một cuộc tấn công **gây quá tải tài nguyên** có thể dẫn tới **artifact nhạy cảm** dù đối thủ không trực tiếp đọc RAM trong lúc gửi request.

**Hướng sửa đa tầng:**

1. Áp dụng rate limit và input size limit trước phép KDF đắt.
2. Giới hạn số phép KDF chạy đồng thời và hàng đợi hữu hạn.
3. Không tự hạ work factor khi tải tăng; điều chỉnh capacity và admission control.
4. Xem lại việc tạo dump tự động trên production.
5. Nếu được phép tạo dump, lưu ở nơi đã phân quyền, mã hóa và có retention.
6. Giám sát xem agent/volume có tạo hoặc upload dump không mong muốn.

**Không thể chữa mọi lỗi chỉ bằng việc “tắt heap dump”**; đó chỉ đóng một đường rò rỉ. Dịch vụ vẫn cần chống DoS, quản lý secret trong memory và bảo vệ những artifact khác.

## 14. Quy trình phê duyệt tạo và sử dụng dump production

Một quy trình thực tế có thể gồm các bước:

~~~mermaid
flowchart TD
    A["Có lỗi cần điều tra"] --> B{"Có thể giải quyết bằng metric/profile tổng hợp?"}
    B -->|Có| C["Điều tra không lấy dump chứa object"]
    B -->|Không| D["Đánh giá nguy cơ dữ liệu nhạy cảm"]
    D --> E["Phê duyệt phạm vi, quyền, nơi lưu và TTL"]
    E --> F["Tạo dump bằng công cụ được phê duyệt"]
    F --> G["Mã hóa, giới hạn quyền, audit truy cập"]
    G --> H["Phân tích ở môi trường kiểm soát"]
    H --> I["Ghi kết luận không chứa secret"]
    I --> J["Thu hồi quyền, xóa artifact và bản sao theo policy"]
    J --> K["Xác minh retention và đóng ticket"]
~~~

Một checklist ngắn trước khi bấm “take heap dump”:

- Ai yêu cầu? Mục đích chẩn đoán cụ thể là gì?
- Có thể tái hiện với dữ liệu giả hoặc dùng allocation profile không?
- Có đang xử lý plaintext password, refresh token hay pepper không?
- Ai có quyền đọc kết quả, ai sẽ nhận file và qua kênh nào?
- File có được mã hóa ngay lúc ghi hay ít nhất ở nơi lưu được bảo vệ không?
- Có tự đồng bộ tới cloud/ticket/backup không?
- Ai chịu trách nhiệm xóa, và kiểm tra xóa như thế nào?
- Có cần tư vấn security/privacy trước khi chia sẻ bên ngoài không?

**Không được coi phê duyệt của người dùng cuối là điều kiện mặc định thay thế cho quản trị an toàn nội bộ**: dữ liệu trong dump có thể thuộc nhiều người dùng cùng lúc, và còn có bí mật hạ tầng do tổ chức quản lý.

## 15. Khi phát hiện heap dump đã bị lộ

Một heap dump bị đặt ở public bucket, được chia sẻ nhầm trong ticket hoặc tải lên hệ thống chưa được phê duyệt cần được xử lý như **sự cố có khả năng làm lộ secret**, không chỉ là lỗi tài liệu.

### Các bước ứng phó

1. **Ngăn lộ tiếp:** thu hồi link chia sẻ, chặn public access, ngừng upload tự động và giữ bằng chứng theo quy trình sự cố.
2. **Ghi nhận phạm vi:** dump xuất từ service nào, thời điểm nào, bao nhiêu file/bản sao, ai đã có quyền truy cập, có backup hoặc tải về không.
3. **Phân loại dữ liệu có thể có:** password plaintext, password hash/salt, pepper, session token, recovery token, TOTP secret, dữ liệu cá nhân.
4. **Điều tra trong môi trường kiểm soát:** không phát tán dump thêm để nhờ nhiều người tìm thử secret. Kết quả điều tra nên là **thống kê/loại dữ liệu và bằng chứng tối thiểu**, không sao chép plaintext sang báo cáo.
5. **Ưu tiên thu hồi bí mật có hiệu lực:** refresh token, API key, credential hạ tầng, reset/recovery token hoặc pepper nếu đánh giá có nguy cơ lộ.
6. **Đánh giá tài khoản bị ảnh hưởng:** liệu plaintext password xuất hiện, hash/salt bị lộ, MFA secret bị lộ hoặc phiên còn sống không; quyết định reset/reauth/session revocation phù hợp.
7. **Thông báo và tuân thủ:** phối hợp security, privacy, pháp lý, vận hành theo bằng chứng và nghĩa vụ áp dụng; không đưa kết luận quá mức.
8. **Khắc phục nguyên nhân:** sửa cấu hình tạo dump, quyền file/bucket, quy trình chia sẻ, các bản sao secret và dữ liệu quan sát.
9. **Kiểm tra sau sự cố:** xác minh các đường khác không còn tự tạo hoặc tải dump tới nơi không an toàn; cập nhật runbook và kiểm thử.

### Phản ứng theo loại bí mật có thể bị lộ

| Dữ liệu có trong dump | Rủi ro | Hành động cần đánh giá |
|---|---|---|
| Plaintext password của một số request | Có thể đăng nhập hoặc dùng lại ở nơi khác | Password reset/rotation cho tài khoản liên quan, kiểm tra MFA và phiên |
| Password hash + salt | Có nguy cơ offline cracking | Đánh giá KDF/cost, phạm vi, buộc đổi mật khẩu khi phù hợp |
| Pepper hoặc khóa HMAC | Giảm lớp bảo vệ bổ sung cho hash/token liên quan | Rotation theo thiết kế; đánh giá cùng dữ liệu hash đã lộ |
| Session/refresh token | Quyền truy cập có thể bị tái sử dụng | Revocation/epoch/rotation hiệu lực ở các dịch vụ nhận token |
| Token reset còn sống | Có thể thay password nếu token được chấp nhận | Vô hiệu thử thách, kiểm tra replay và phát hành lại an toàn khi cần |
| TOTP secret/recovery code | Có thể vượt yếu tố bổ sung | Reenrollment/revoke yếu tố liên quan và thông báo phù hợp |
| API key/DB credential | Có thể mở rộng xâm nhập hệ thống | Rotate, giảm quyền, theo dõi việc sử dụng và đánh giá lateral movement |

**Không nên khẳng định mọi password của mọi tài khoản đã lộ chỉ vì một dump được tìm thấy.** Phải đánh giá đúng thời điểm, phạm vi process và bằng chứng. Nhưng cũng không được tuyên bố “không ảnh hưởng” chỉ vì database dùng Argon2id nếu dump có thể chứa plaintext.

## 16. Bảo vệ vòng đời mật khẩu dù heap dump tồn tại

Kiểm soát heap dump **không thay thế** thiết kế password hashing:

| Tác vụ | Yêu cầu với password hash | Liên hệ với heap dump |
|---|---|---|
| **Đăng ký** | Hash mật khẩu bằng Argon2id/bcrypt/scrypt/PBKDF2 với salt CSPRNG riêng | Plaintext tồn tại ngắn trong request/KDF; không được log hoặc chụp dump tùy tiện |
| **Đăng nhập** | Verify bằng salt/cost của hash đã lưu | Không sinh salt mới khi verify; hạn chế request body và số bản sao |
| **Đổi mật khẩu** | Verify credential cũ, hash mật khẩu mới với salt mới và cost hiện hành | Có thể đồng thời có **hai plaintext** trong cùng request, cần xử lý lifetime |
| **Đặt lại mật khẩu** | Xác minh token TTL/single-use, tạo KDF hash mới với salt mới | Token reset lẫn mật khẩu mới có thể cùng xuất hiện trong heap |
| **Rehash sau login** | Tạo hash thay thế từ plaintext vừa verify đúng, cập nhật CAS | Không giữ password trong queue để hash bất đồng bộ lâu |
| **MFA** | Bảo vệ và xác minh yếu tố bổ sung | TOTP secret/recovery code/session state là các bí mật khác cũng có thể ở memory |
| **Phản ứng sau database leak** | Đánh giá offline cracking và nâng cấp/rotation | Không suy rằng việc xoay hash hiện tại xóa dump/backup cũ |

### Salt không phải pepper

Salt thường xuất hiện trong database và cũng có thể xuất hiện trong heap, **điều đó tự nó không phải sự cố lộ khóa bí mật**. Pepper là bí mật và cần kiểm soát mạnh hơn. Nếu đánh giá dump, phân biệt **salt công khai** với **pepper có thể làm giảm hiệu quả bảo vệ bổ sung nếu bị lộ**, thay vì gắn nhãn cả hai là cùng một loại secret.

### Password hash mạnh không cho phép gửi plaintext vào queue

Để đối phó tải cao, một thiết kế sai thường là:

~~~text
HTTP request có password plaintext
       -> đưa request/password vào message queue
       -> vài phút sau worker thực hiện Argon2id
~~~

Điều này làm plaintext tồn tại lâu hơn trong memory, queue, backup và hệ thống giám sát. Cách phù hợp hơn là xử lý hash trong đường được kiểm soát với **semaphore KDF, giới hạn chờ và từ chối có kiểm soát khi quá tải**, hoặc thiết kế lại luồng nghiệp vụ để **chưa thu mật khẩu** cho tới khi đủ điều kiện xử lý.

## 17. Những lỗi quan niệm và triển khai thường gặp

| Nhận định/sai lầm | Vì sao không đúng? | Hướng xử lý |
|---|---|---|
| “Database hash Argon2id nên dump không có plaintext” | Request password có thể còn trong RAM trước KDF | Bảo vệ memory artifact và giảm secret lifetime |
| “Gọi GC là xóa sạch password” | GC không hứa ghi đè mọi bản sao byte | Xóa buffer mutable khi thích hợp; không phụ thuộc GC |
| “`password = null` làm mật khẩu biến mất” | Chỉ bỏ một tham chiếu | Xác định toàn bộ copies và ownership |
| “Heap snapshot luôn chứa toàn bộ RAM” | Full heap dump khác core dump/native memory | Xác định format/phạm vi công cụ |
| “Go pprof heap profile là dump mọi object plaintext” | Profile thông thường là số liệu allocation, không raw heap | Phân loại đúng artifact nhưng vẫn bảo vệ endpoint |
| “Node Buffer ngoài V8 heap nên không bao giờ bị lộ” | Có thể còn JS string và memory artifact khác | Không coi một công cụ không thấy byte là bảo đảm |
| “Chỉ cần `fill(0)` là giải quyết heap dump” | String/parser/native buffer có thể giữ bản sao khác | Giảm copies, lifecycle và hạn chế dump/access |
| “Pepper ở environment không thể vào heap” | Code có thể giữ một bản sao trong config object | Quản lý secret và tránh cache/đưa vào dump |
| “KMS luôn giữ khóa ngoài process” | Một số API trả raw secret/key cho process | Kiểm tra API và ranh giới khóa thực tế |
| “Heap dump chỉ là file debug, gửi ticket thoải mái” | Có thể chứa mật khẩu, token, dữ liệu cá nhân | Mã hóa, RBAC, retention, kênh an toàn |
| “Xóa dump trên server là đủ” | Có thể có download, backup, object version | Truy vết mọi bản sao và xác minh xử lý |
| “Dùng KDF cost thấp hơn để giảm dump/OOM” | Làm giảm chống dò đoán offline | Giới hạn concurrency, điều chỉnh capacity |
| “Tắt dump là hết rủi ro memory” | Core dump, profiler, logs và quyền debug vẫn có thể lộ | Kiểm soát nhiều đường chẩn đoán |
| “Tất cả dump chắc chắn chứa password” | Phụ thuộc thời điểm, heap contents và công cụ | Điều tra theo bằng chứng, không khẳng định quá mức |
| “Heap dump lộ đồng nghĩa mọi mật khẩu phải reset” | Phạm vi secret thực tế có thể hẹp | Phân loại và ứng phó theo loại dữ liệu có thể lộ |

## 18. Tình huống thực hành

### Tình huống A — Dump bị upload vào ticket support

Một kỹ sư debug memory leak, đính kèm `heap.hprof` từ production vào ticket mà nhiều bộ phận có thể mở.

**Phân tích:** Dump có thể chứa plaintext password, secret và dữ liệu cá nhân. Cần thu hồi quyền truy cập, xác định ai đã tải, lưu bằng chứng trong kênh kiểm soát, phân loại nội dung/phạm vi theo quy trình bảo mật, rồi xóa bản sao không còn cần. Không sao chép mật khẩu từ dump vào ticket để chứng minh.

### Tình huống B — OutOfMemory và Argon2id chạy đồng thời

Ứng dụng không giới hạn số phép verify Argon2id. Đợt bot traffic làm container hết memory; runtime tự tạo heap dump ngay trong thư mục public artifact.

**Phân tích:** Đây là kết hợp của **DoS và nguy cơ rò rỉ artifact**. Cần KDF semaphore, queue hữu hạn, giới hạn request, chính sách dump production và nơi lưu an toàn; không hạ Argon2id cost.

### Tình huống C — Đội phát triển đã zero byte buffer

Hàm hash dùng `Buffer.fill(0)` trong `finally`. Nhóm tuyên bố mọi password đã biến mất khỏi RAM.

**Phân tích:** Chỉ một buffer được zero. String đầu vào, parser, object validation và các bản sao khác có thể còn. Hành động zeroization hữu ích nhưng **không phải bằng chứng tuyệt đối** chống heap dump.

### Tình huống D — Pepper tải từ secret manager

Server lấy pepper lúc khởi động, giữ trong biến toàn cục dưới dạng string để gọi nhanh. Một heap snapshot được tạo khi debug.

**Phân tích:** Pepper có thể nằm trong heap của process. Cần đánh giá quyền dump, cache, rotation và nếu phù hợp dùng khóa không xuất thô qua HSM/KMS. Không mặc định rằng “pepper được lưu trong secret manager” nghĩa là không có bản sao trên máy ứng dụng.

### Tình huống E — Go heap profile nhưng bị gọi nhầm heap dump

Hệ thống thu pprof heap profile để đo allocation. Một người kết luận file chắc chắn chứa mọi token đang có trong RAM.

**Phân tích:** Go heap profile thông thường là thống kê allocation/stack, không phải full raw memory dump. Cần xác định loại artifact trước khi mô tả rủi ro. Tuy nhiên endpoint profiling và metadata vẫn cần quyền thích hợp, và core dump có thể chứa dữ liệu nhạy cảm khác.

### Tình huống F — Mật khẩu nằm trong async queue

Endpoint đăng ký cho mỗi request chờ vài phút trong một queue trong memory cùng plaintext để đợi suất KDF. Snapshot được tạo khi latency tăng cao.

**Phân tích:** Hàng đợi dài làm nhiều secret cùng hiện diện và tăng thời gian giữ. Cần giới hạn hàng đợi, admission control, trả lỗi quá tải an toàn hoặc điều chỉnh thời điểm thu password. Không đẩy plaintext sang queue bền vững.

### Tình huống G — Phản ứng khi dump có refresh token

Một dump vô tình công khai, chứa một số refresh token được xác định là còn hiệu lực. Nhóm chỉ yêu cầu người dùng đổi mật khẩu.

**Phân tích:** Đổi mật khẩu không tự thu hồi token. Cần revoke refresh token, security/session epoch và bảo đảm các API downstream thực thi; đồng thời đánh giá password plaintext/hash/pepper và những bí mật khác.

### Tình huống H — Debug trên staging sử dụng dữ liệu thật

Staging nhận bản sao database production và một số tài khoản vận hành dùng mật khẩu thật. Nhóm lấy dump rồi đưa vào bộ dữ liệu đào tạo nội bộ.

**Phân tích:** Môi trường staging không tự ít nhạy cảm hơn nếu dùng secret thật. Cần dữ liệu tổng hợp, chính sách tách môi trường, quyền bảo vệ dump và tránh tái sử dụng credential production.

### Tình huống I — Core dump và heap dump bị đánh đồng

Một người rà soát heap snapshot JVM và không thấy vùng memory native của KDF, nên nói không có nguy cơ rò bí mật ở cấp process.

**Phân tích:** Snapshot JVM không nhất thiết bao phủ native allocation. Cần phân biệt heap, off-heap và core dump; việc không thấy secret trong **một loại artifact** không chứng minh nó vắng mặt khỏi mọi memory artifact.

### Tình huống J — Sự cố lộ dump từ hai tuần trước

Tổ chức phát hiện một file dump cũ từng public trong thời gian ngắn, nhưng không biết ai đã tải về. Nhóm xóa file và kết luận không có ảnh hưởng vì hiện tại đã đổi cấu hình.

**Phân tích:** Một bản sao đã tải xuống có thể vẫn tồn tại. Cần xem log truy cập, phạm vi secret có thể nằm trong dump ở thời điểm đó, rotation/revocation theo nguy cơ, thông báo theo nghĩa vụ và kiểm tra bản sao/backup. Đổi cấu hình hiện tại không xóa dấu vết cũ.

## 19. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Kiểm tra cấu hình production | Không có cơ chế full heap dump tự động ngoài chính sách được phê duyệt |
| Kích hoạt thử OOM trong môi trường test | Hành vi tạo/lưu artifact đúng cấu hình, không upload tự do |
| Người dùng thường thử truy cập endpoint dump | Bị từ chối; không lộ snapshot/profile nhạy cảm |
| Operator không có quyền debug production | Không thể tự tạo hoặc tải heap dump |
| Operator được phê duyệt có thời hạn | Chỉ dùng quyền đúng phạm vi và có audit |
| Dump được tạo ở nơi lưu đã phân quyền | File không nằm ở thư mục public hoặc artifact chung |
| Truyền dump giữa môi trường | Có kênh bảo vệ và xác thực người nhận |
| Retention TTL của dump | File/bản sao được xử lý đúng hạn theo policy |
| Bản sao trong bucket versioned/backup | Được kiểm kê và có kế hoạch xử lý phù hợp |
| Crash report tự động upload | Không mang full heap dump ra ngoài miền tin cậy khi không được duyệt |
| Dùng memory profile thay dump | Có thể điều tra metric allocation mà không lưu raw object values nếu công cụ hỗ trợ |
| Java `String` và `char[]` với secret giả | Đánh giá khả năng còn trong snapshot; không dùng dữ liệu thật |
| Node.js string và Buffer với dữ liệu giả | Hiểu rõ loại snapshot, external memory và giới hạn của `fill(0)` |
| Go pprof heap profile | Không bị phân loại sai thành full raw heap dump |
| Python `tracemalloc` snapshot | Không bị hiểu nhầm là file chứa toàn bộ object values |
| Chạy verify password hợp lệ | Dùng salt/cost đã lưu, không sinh salt mới khi verify |
| Tạo hash mới | KDF được phê duyệt, salt CSPRNG mới, cost đúng policy |
| Kiểm thử input cực dài | Bị giới hạn trước KDF, không giữ plaintext vô hạn trong queue |
| Nhiều request KDF đồng thời | Có semaphore, queue hữu hạn và giới hạn RAM/CPU |
| KDF sử dụng memory ngoài heap | Quan sát cả RSS/native allocations, không chỉ managed heap |
| Sau hash, buffer mutable thuộc ứng dụng | Được zero đúng thời điểm khi có cơ chế phù hợp, không phá async work |
| Sau khi zero buffer, JS/Java string vẫn có thể tồn tại | Tài liệu và kiểm thử không hứa xóa tuyệt đối toàn RAM |
| Secret không được đưa vào queue/log/analytics | Không có plaintext password hoặc token thô trong artifact phụ |
| Pepper từ secret manager | Kiểm tra ranh giới khóa, cache lifetime và quyền trong memory |
| Mô phỏng dump có token giả còn hiệu lực | Có playbook revoke/rotate và kiểm tra downstream |
| Phát hiện dump public giả lập | Quy trình incident response/thu hồi chia sẻ hoạt động |
| Phân loại phạm vi sự cố | Không mặc định mọi account bị ảnh hưởng, cũng không phủ nhận rủi ro thiếu bằng chứng |
| Người dùng bị yêu cầu reset sau incident | Có token TTL/single-use, hash mới và session revocation phù hợp |
| Support hoặc ticket chứa artifact nhạy cảm | Cơ chế ngăn chia sẻ, phân quyền và xóa theo quy trình |
| Kiểm tra log/trace/test reports | Không xuất plaintext password, pepper, reset token hoặc TOTP secret |

**Không nên lấy dump từ production thật chỉ để kiểm thử liệu plaintext có xuất hiện**. Tạo account và secret **giả lập** trong môi trường cô lập để kiểm tra công cụ/kiểu dữ liệu; kiểm thử production nên ưu tiên **kiểm tra chính sách, quyền và cấu hình**. Khi cần dump thật cho điều tra, dùng quy trình phê duyệt và xử lý bảo mật.

## 20. Checklist vận hành

- [ ] Đã phân biệt full heap dump, core dump, heap profile, `tracemalloc` và thread dump; không đánh đồng mức độ dữ liệu.
- [ ] Đã phân loại dump là artifact có thể chứa credential, token và dữ liệu cá nhân.
- [ ] Đã kiểm kê cấu hình runtime tạo dump tự động và quyền attach/debug trên production.
- [ ] Không có cổng inspector/profiler hoặc API dump công khai thiếu kiểm soát.
- [ ] Có cơ chế phê duyệt/chứng minh nhu cầu trước khi lấy full dump production.
- [ ] Ưu tiên metric, allocation profile tổng hợp hoặc tái hiện trên dữ liệu giả.
- [ ] Dump được lưu ở nơi có quyền tối thiểu, encryption, audit và retention có thời hạn.
- [ ] Không chia sẻ dump qua public bucket, ticket/chat rộng hoặc email không được bảo vệ.
- [ ] Có quy trình quản lý bản sao tải về, artifact mirror, cloud backup và xóa sau điều tra.
- [ ] Password plaintext không được đưa vào log, queue, cache lâu dài hoặc telemetry.
- [ ] Buffer mutable thuộc ứng dụng được xử lý/xóa khi thích hợp; không giả định GC xóa mọi bản sao.
- [ ] Không giữ plaintext trong closure/async queue quá thời gian thực sự cần thiết.
- [ ] Pepper/API key/TOTP secret có chính sách cache, quyền đọc và rotation phù hợp.
- [ ] Đã xác định liệu khóa KMS/HSM được giữ ngoài process hay API trả raw key về memory.
- [ ] Password hash mới vẫn dùng Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt với salt CSPRNG riêng và work factor benchmark.
- [ ] Verify dùng salt/cost đã lưu; không tự tạo salt mới trong đường login.
- [ ] Có rate limit và giới hạn KDF concurrency, không hạ cost chỉ để tránh OOM.
- [ ] Kết hợp theo dõi managed heap và native/RSS khi dùng memory-hard KDF.
- [ ] Có playbook khi dump bị lộ: containment, scope, revocation/rotation, notification và remediation.
- [ ] Đã kiểm thử quyền, retention, artifact upload, hành vi OOM và response với dữ liệu giả.

**Kết luận:** **Heap dump là một bản chụp có thể chứa bí mật đang tồn tại trong ứng dụng**, nên không được đối xử như file debug vô hại. Password KDF có salt và work factor vẫn thiết yếu để bảo vệ hash trong database trước dò đoán ngoại tuyến, nhưng **không bảo vệ plaintext password, session token hay pepper nếu chúng đã lọt vào một dump được truy cập trái phép**. Thiết kế tốt cần kết hợp **giảm số bản sao và lifetime của secret**, hiểu giới hạn của việc zero buffer/GC, phân biệt heap dump với core dump và allocation profile, **kiểm soát nghiêm ngặt việc tạo, lưu, chia sẻ, xóa dump**, đồng thời sẵn sàng thu hồi bí mật và xử lý sự cố khi artifact bị lộ. Mục tiêu không phải hứa rằng RAM không bao giờ chứa password, mà là **giảm rủi ro và kiểm soát mọi đường biến dữ liệu tạm thời trong bộ nhớ thành dữ liệu lâu dài có thể bị lấy cắp**.
