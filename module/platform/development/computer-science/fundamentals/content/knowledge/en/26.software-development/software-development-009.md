# Phụ thuộc, cấu hình và khả năng tái tạo môi trường

Trong phát triển phần mềm, một chương trình không chỉ gồm những dòng mã do nhóm viết. Để chạy được, nó còn dựa vào thư viện, trình biên dịch, hệ điều hành, biến môi trường, dịch vụ cơ sở dữ liệu, dữ liệu khởi tạo và nhiều điều kiện khác. Nếu những đầu vào này thay đổi không kiểm soát, cùng một mã nguồn có thể chạy đúng trên máy người A nhưng thất bại trên máy người B hoặc trong môi trường triển khai.

Bài học thuộc chương **Phát triển phần mềm** của **COMPUTER_SCIENCE_FUNDAMENTALS**, gắn với mục tiêu xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời liên hệ với cách chương trình thực thi trên hệ điều hành, mạng và cơ sở dữ liệu. Trọng tâm là ba vấn đề có liên quan chặt chẽ: **quản lý phụ thuộc**, **thiết kế cấu hình** và **tái tạo môi trường** để phát triển, kiểm thử, xây dựng và vận hành phần mềm đáng tin cậy.

Sau bài học, người học có thể:

- Phân loại phụ thuộc trực tiếp, gián tiếp, phụ thuộc lúc xây dựng và lúc chạy.
- Đọc đồ thị phụ thuộc; giải thích phiên bản, phạm vi tương thích và tệp khóa.
- Phân biệt cấu hình với mã chương trình, dữ liệu nghiệp vụ và bí mật.
- Viết một hợp đồng cấu hình, kiểm tra đầu vào cấu hình và quản lý khác biệt giữa các môi trường.
- Thiết kế quy trình dựng lại môi trường từ mã nguồn, tệp khóa, công cụ và dữ liệu đã xác định.
- Nhận diện nguyên nhân của hiện tượng “chạy được trên máy tôi” và cách điều tra.
- Hiểu khác biệt giữa tái tạo **môi trường**, tái tạo **quá trình build** và tạo ra **artifact giống hệt từng byte**.

## 1. Từ mã nguồn đến một chương trình chạy được

Xét một ứng dụng bán hàng có mã nguồn giống nhau trên máy lập trình viên và máy CI (Continuous Integration). Trên máy cá nhân ứng dụng chạy, nhưng CI báo lỗi không tìm thấy mô-đun; sau khi sửa, môi trường staging lại không kết nối được cơ sở dữ liệu.

Có ít nhất ba câu hỏi cần trả lời:

1. **Phụ thuộc:** Chương trình yêu cầu những thư viện, công cụ, dịch vụ và phiên bản nào?
2. **Cấu hình:** Với cùng một bản chương trình, mỗi nơi phải cung cấp những giá trị nào để chạy đúng?
3. **Khả năng tái tạo:** Người khác hoặc máy tự động có thể thiết lập lại điều kiện chạy và thu được kết quả tương đương hay không?

Có thể hình dung:

~~~mermaid
flowchart TB
    S["Mã nguồn và mã kiểm thử"] --> B["Quá trình build / chạy"]
    D["Thư viện + đồ thị phiên bản đã khóa"] --> B
    T["Toolchain + hệ điều hành + kiến trúc"] --> B
    C["Cấu hình và bí mật được cấp đúng cách"] --> B
    X["Dịch vụ ngoài + schema + dữ liệu"] --> B
    B --> A["Artifact / chương trình vận hành"]
    B --> R["Kết quả kiểm thử"]
~~~

Sơ đồ không có nghĩa mọi đầu vào phải được đưa thẳng vào artifact. Chẳng hạn mật khẩu cơ sở dữ liệu là **cấu hình lúc chạy**, không nên đóng gói vào bản dựng.

Một mô hình tư duy hữu ích:

~~~text
Kết quả = F(
  mã nguồn,
  đồ thị phụ thuộc,
  toolchain,
  hệ điều hành và kiến trúc,
  cấu hình,
  trạng thái dịch vụ và dữ liệu ngoài,
  các yếu tố biến đổi như thời gian / ngẫu nhiên / mạng
)
~~~

Nếu muốn kết quả có thể lặp lại, phải xác định và kiểm soát những đầu vào có ảnh hưởng; chỉ lưu mã nguồn trong Git là chưa đủ.

## 2. Phụ thuộc (dependency) thực sự là gì?

**Phụ thuộc** là một thứ mà thành phần phần mềm cần để xây dựng, kiểm thử, chạy hoặc thực hiện đúng chức năng. Một số phụ thuộc nằm trong cùng tiến trình, một số ở máy khác; có thứ do trình quản lý gói tải về, có thứ do nền tảng triển khai cấp.

| Loại | Ví dụ | Nếu thiếu hoặc khác phiên bản |
| --- | --- | --- |
| Thư viện lúc chạy | Thư viện HTTP, JSON, driver PostgreSQL | Không khởi động, sai API, thay đổi hành vi |
| Thư viện phát triển | Test runner, linter, formatter | Không chạy được kiểm thử hoặc quy trình chất lượng |
| Công cụ build | Compiler, JDK, Node.js, bộ đóng gói | Lỗi biên dịch, khác định dạng artifact |
| Phụ thuộc hệ thống | libc, OpenSSL, thư viện native | Không nạp được tệp nhị phân, lỗi ABI |
| Dịch vụ bên ngoài | PostgreSQL, Redis, hàng đợi, API thanh toán | Kết nối lỗi, dữ liệu hoặc hợp đồng khác |
| Dữ liệu và schema | Migration, dữ liệu mẫu, mã tiền tệ | Truy vấn lỗi, kiểm thử lệch |
| Điều kiện vận hành | Quyền tệp, cổng mạng, chứng chỉ, DNS | Hoạt động khác nhau giữa máy |

Một phụ thuộc có thể **trực tiếp** hoặc **gián tiếp (transitive)**.

Ví dụ ứng dụng khai báo thư viện A, thư viện A dùng B, còn B dùng C:

~~~mermaid
flowchart TD
    APP["Ứng dụng đặt hàng"] --> A["HTTP library A"]
    APP --> DB["Database driver D"]
    A --> B["Parser B"]
    B --> C["Utility C"]
~~~

A và D là phụ thuộc trực tiếp của ứng dụng; B và C là gián tiếp. Ứng dụng vẫn chịu ảnh hưởng khi B hoặc C gặp lỗi tương thích hoặc lỗ hổng, dù lập trình viên không nhập trực tiếp chúng.

Trong một số hệ sinh thái còn có:

- **Development dependencies:** chỉ cần cho hoạt động phát triển như tạo test hoặc tài liệu.
- **Runtime/production dependencies:** cần để chạy phần mềm đã triển khai.
- **Optional dependencies:** thiếu một gói thì có thể tắt một khả năng thay vì dừng toàn bộ chương trình.
- **Peer dependencies:** gói mong đợi môi trường tiêu thụ cung cấp một phiên bản thư viện chung, thường gặp trong plugin/framework.
- **Build-time dependencies:** dùng để tạo artifact, có thể không còn cần sau khi build.

Những nhãn này là quy ước của từng hệ sinh thái, không thể suy ra rằng một phụ thuộc phát triển luôn vô hại ở production. Ví dụ ứng dụng TypeScript phải được biên dịch trước khi chạy thì trình biên dịch vẫn cần có ở **giai đoạn build**, dù không cần ở **container chạy**.

## 3. Phiên bản và bài toán tương thích

Phiên bản được dùng để nhận diện gói, chỉ định phạm vi chấp nhận và hỗ trợ cập nhật có kiểm soát.

### 3.1. Semantic Versioning

Quy ước Semantic Versioning (SemVer) thường biểu diễn:

~~~text
MAJOR.MINOR.PATCH
  3  .  8  .  2
~~~

Theo quy ước SemVer khi dự án thực sự tuân thủ nó:

- **PATCH:** sửa lỗi, không chủ ý phá API tương thích.
- **MINOR:** thêm chức năng vẫn tương thích.
- **MAJOR:** có thể thay đổi API không tương thích.

Đây là cam kết của nhà phát hành, **không phải bằng chứng toán học** rằng hai phiên bản chắc chắn tương thích. Một bản vá cũng có thể chứa lỗi; dự án không theo SemVer có thể dùng cách đánh số khác. Với các bản 0.x, SemVer dành nhiều quyền thay đổi hơn nên không thể áp dụng máy móc giả định ổn định API.

### 3.2. Khai báo phiên bản khác với phiên bản đã cài

Ví dụ trong một dự án npm:

~~~json
{
  "dependencies": {
    "example-library": "^2.4.1"
  }
}
~~~

Ký hiệu ^ thường cho phép các bản phát hành tương thích theo quy tắc của trình quản lý gói, chẳng hạn trong trường hợp 2.4.1 là các phiên bản từ 2.4.1 đến trước 3.0.0. Ký hiệu ~ thường cho phép phạm vi hẹp hơn, như 2.4.1 đến trước 2.5.0.

Tuy nhiên, dòng khai báo này **không xác định duy nhất** phiên bản sẽ được giải quyết ở mọi thời điểm. Hôm nay có thể chọn 2.4.3, tuần sau chọn 2.5.0, nếu chưa có khóa phiên bản và cách phân giải phù hợp.

Cần phân biệt ba mức:

1. **Version constraint:** tập phiên bản được phép chấp nhận, ví dụ ^2.4.1.
2. **Resolved dependency graph:** phiên bản cụ thể của từng gói, kể cả phụ thuộc gián tiếp.
3. **Installed files:** những byte thực sự tải về, giải nén và dùng trong quá trình build.

Hai hệ thống có thể cùng khai báo constraint nhưng chọn đồ thị khác nhau. Ngay cả khi phiên bản giống nhau, nguồn tải không đáng tin cậy hoặc cách cài đặt khác nhau vẫn có thể làm kết quả lệch.

## 4. Tệp khóa (lockfile) giải quyết điều gì?

Một **lockfile** ghi lại kết quả phân giải phụ thuộc để lần cài sau có thể tái sử dụng đồ thị phiên bản đã chọn. Tùy hệ sinh thái, nó còn ghi URL nguồn tải, checksum/integrity, metadata nền tảng hoặc các thông tin liên quan.

Ví dụ tên tệp thường gặp:

| Hệ sinh thái | Khai báo ý định | Cơ chế khóa phổ biến |
| --- | --- | --- |
| npm / Node.js | package.json | package-lock.json |
| Yarn / Node.js | package.json | yarn.lock |
| pnpm / Node.js | package.json | pnpm-lock.yaml |
| Python | pyproject.toml hoặc requirements đầu vào | uv.lock, poetry.lock hoặc tệp requirements đã ghim phiên bản và hash |
| Rust / Cargo | Cargo.toml | Cargo.lock |
| Java / Gradle | build.gradle(.kts) | Dependency locking và verification metadata theo cấu hình dự án |

**Không phải các lockfile này thay thế cho nhau.** Mỗi loại phải được đọc và tạo bằng đúng công cụ, đúng quy ước của hệ sinh thái.

Với ứng dụng npm, quy trình cơ bản:

~~~bash
# Lần đầu giải quyết phụ thuộc và tạo/cập nhật lockfile:
npm install

# Commit cả package.json và package-lock.json.

# CI hoặc máy dựng môi trường: cài theo lockfile.
npm ci

# Chạy bước kiểm thử đã được dự án khai báo.
npm test
~~~

Trong npm, lệnh *npm ci* được thiết kế cho cài đặt sạch, dùng lockfile hiện có và báo lỗi nếu khai báo phụ thuộc không khớp với lockfile theo những quy tắc công cụ áp dụng. Nó có thể xóa và tạo lại thư mục gói đã cài; vì vậy chỉ chạy khi đúng môi trường và thư mục làm việc.

**Vì sao không chỉ dùng npm install trong CI?** Lệnh cài đặt thông thường có thể cập nhật kết quả phân giải hoặc lockfile tùy trạng thái dự án và phiên bản công cụ. CI nên vận hành theo **đồ thị đã được kiểm duyệt và commit**, nhằm hạn chế việc kết quả thay đổi chỉ vì thời điểm chạy.

### 4.1. Những điều lockfile không tự bảo đảm

Lockfile rất quan trọng nhưng không đồng nghĩa tái tạo hoàn toàn:

- Phiên bản runtime, package manager hoặc compiler có thể khác.
- Gói có script cài đặt tải thêm dữ liệu từ mạng hoặc sinh tệp phụ thuộc nền tảng.
- Thư viện native có thể biên dịch khác theo kiến trúc CPU hoặc hệ điều hành.
- Artifact ở kho lưu trữ gói có thể bị xóa, chuyển nguồn hoặc không còn truy cập được.
- Cơ sở dữ liệu, API ngoài, biến môi trường và dữ liệu mẫu không nằm trong lockfile.
- Lockfile có thể khóa **một phiên bản đã có lỗ hổng**; ghim phiên bản không tự vá bảo mật.

Do đó phải kết hợp tệp khóa với kiểm soát nguồn tải, công cụ, nền tảng và quy trình cập nhật.

### 4.2. Ứng dụng và thư viện có nhu cầu khác nhau

Với **ứng dụng triển khai**, thường mong muốn tái sử dụng chính xác đồ thị đã kiểm thử qua lockfile.

Với **thư viện cung cấp cho dự án khác**, cần kiểm thử cả khả năng hoạt động trong phạm vi phiên bản đã công bố, vì người tiêu dùng có thể giải quyết đồ thị khác. Lockfile của nhóm phát triển giúp kiểm thử lặp lại trên dự án thư viện, nhưng không thể thay mặt mọi ứng dụng tiêu thụ khóa tất cả gói mà họ cài.

## 5. Cập nhật phụ thuộc có kiểm soát

Nếu không cập nhật, dự án tích lũy lỗi và lỗ hổng. Nếu cập nhật hàng loạt không kiểm chứng, dự án có thể hỏng dù mã nguồn chính không đổi. Một chu trình hợp lý là:

1. **Kiểm kê:** biết phụ thuộc trực tiếp, gián tiếp và phiên bản đang dùng.
2. **Nhận diện nguyên nhân cập nhật:** bản vá bảo mật, sửa lỗi, hỗ trợ nền tảng hoặc chức năng mới.
3. **Đánh giá thay đổi:** xem tài liệu phát hành, thay đổi API, yêu cầu môi trường và mức độ ảnh hưởng.
4. **Thay đổi có giới hạn:** cập nhật khai báo và lockfile qua công cụ quản lý gói.
5. **Kiểm chứng:** cài sạch, chạy kiểm thử, kiểm thử hợp đồng và chức năng bị tác động.
6. **Theo dõi triển khai:** quan sát lỗi, hiệu năng và chuẩn bị khả năng quay lại phiên bản cũ.

Có thể tự động tạo đề xuất nâng phiên bản theo lịch nhưng vẫn cần kiểm tra trước khi chấp nhận. Các công cụ quét lỗ hổng cung cấp tín hiệu để ưu tiên; một cảnh báo cần được đánh giá theo khả năng khai thác, phạm vi sử dụng và đường dẫn thực tế của ứng dụng.

**Một sai lầm phổ biến:** chạy một lệnh cập nhật “ép buộc” tất cả gói, thấy cài đặt thành công và kết luận an toàn. Cài đặt thành công chỉ chứng minh bộ giải phụ thuộc chọn được tập gói phù hợp với ràng buộc; nó không chứng minh hành vi ứng dụng không đổi.

## 6. Cấu hình là gì và nằm ở đâu?

**Cấu hình (configuration)** là các giá trị quyết định cách một bản phần mềm vận hành trong bối cảnh cụ thể, mà không cần sửa mã nguồn của nó.

Ví dụ:

- Cổng HTTP: 3000 khi chạy local; 8080 trong container.
- Địa chỉ kết nối: máy PostgreSQL local hoặc máy chủ được cấp trong staging.
- Mức ghi log: debug ở môi trường phát triển, info ở production.
- Cờ bật/tắt tính năng: cho phép một nhóm dùng thử chức năng.
- Timeout của dịch vụ: 2 giây hay 5 giây tùy mục tiêu vận hành.
- API key, mật khẩu hoặc token: là **bí mật cấu hình**, cần quản lý riêng.

Cần tách các khái niệm dễ bị nhầm:

| Đối tượng | Ví dụ | Nên quản lý như thế nào |
| --- | --- | --- |
| **Mã nguồn** | Thuật toán tính tổng đơn hàng | Quản lý phiên bản trong repository |
| **Cấu hình không nhạy cảm** | PORT=3000, LOG_LEVEL=info | Khai báo có tài liệu, kiểm tra hợp lệ |
| **Bí mật** | DATABASE_PASSWORD, API_TOKEN | Cấp qua kho bí mật hoặc kênh bảo mật của nền tảng |
| **Dữ liệu nghiệp vụ** | Đơn hàng, số dư, tồn kho | Lưu và bảo vệ bằng hệ thống dữ liệu |
| **Schema và migration** | Tạo bảng orders, thêm chỉ mục | Theo dõi thay đổi, áp dụng có kiểm soát |
| **Trạng thái tạm** | Cache, file tạm, session | Quy định vòng đời, dọn dẹp và khôi phục |

Đừng đặt giá trị cố định theo môi trường trực tiếp trong mã:

~~~js
// Dễ gây vấn đề khi chuyển môi trường:
const databaseHost = "localhost";
const debugMode = true;
~~~

Một hướng thiết kế phù hợp:

~~~js
const databaseHost = requireEnv("DATABASE_HOST");
const debugMode = parseBoolean(process.env.DEBUG_MODE, false);
~~~

Trong ví dụ này, *requireEnv* và *parseBoolean* là các hàm kiểm tra do dự án tự xây dựng. Điểm chính là **mã chỉ mô tả cách đọc và kiểm tra cấu hình; giá trị thực được cung cấp khi chạy**.

Không phải mọi thông số đều nên biến thành cấu hình. Nếu giá trị là quy tắc nghiệp vụ luôn đúng ở mọi môi trường, việc cho phép thay đổi tùy ý có thể tạo ra nhiều tổ hợp khó kiểm chứng. Chỉ cấu hình những gì thực sự cần điều chỉnh theo bối cảnh hoặc có chủ sở hữu rõ ràng.

## 7. Xác định hợp đồng cấu hình

Cấu hình cũng có **hợp đồng**, tương tự một API: tên, kiểu dữ liệu, miền giá trị, đơn vị, mặc định, ràng buộc và phản ứng khi không hợp lệ.

| Biến | Kiểu | Bắt buộc? | Ví dụ / quy tắc |
| --- | --- | --- | --- |
| APP_ENV | enum | Không | development, test, staging, production |
| PORT | số nguyên | Không | 1–65535, mặc định 3000 |
| DATABASE_URL | URL | Có | URL PostgreSQL hợp lệ |
| REQUEST_TIMEOUT_MS | số nguyên | Không | 100–60000, mặc định 5000 |
| LOG_LEVEL | enum | Không | debug, info, warn, error |
| PAYMENT_API_TOKEN | bí mật dạng chuỗi | Tùy chức năng | Chỉ bắt buộc nếu có kết nối thanh toán |

Với URL, cần kiểm tra thêm protocol, hostname và chính sách TLS theo môi trường; việc một chuỗi được lớp URL chấp nhận không đủ bảo đảm kết nối an toàn hoặc đúng đích.

### 7.1. Đọc và kiểm tra lúc khởi động

Đoạn mã TypeScript sau minh họa cách tránh để giá trị môi trường dạng chuỗi được dùng bừa bãi trong toàn ứng dụng:

~~~ts
type AppEnv = "development" | "test" | "staging" | "production";
type LogLevel = "debug" | "info" | "warn" | "error";

interface AppConfig {
  appEnv: AppEnv;
  port: number;
  databaseUrl: string;
  requestTimeoutMs: number;
  logLevel: LogLevel;
}

function required(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) {
    throw new Error("Missing required configuration: " + name);
  }
  return value;
}

function integerInRange(
  name: string,
  fallback: number,
  min: number,
  max: number
): number {
  const raw = process.env[name];
  if (raw === undefined) return fallback;
  if (!/^[0-9]+$/.test(raw)) {
    throw new Error("Invalid integer configuration: " + name);
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n < min || n > max) {
    throw new Error("Out-of-range configuration: " + name);
  }
  return n;
}

function oneOf<const T extends readonly string[]>(
  name: string,
  options: T,
  fallback: T[number]
): T[number] {
  const value = process.env[name] ?? fallback;
  if (!options.includes(value)) {
    throw new Error("Invalid configuration: " + name);
  }
  return value;
}

function readConfig(): Readonly<AppConfig> {
  const databaseUrl = required("DATABASE_URL");
  const parsed = new URL(databaseUrl);
  if (!["postgres:", "postgresql:"].includes(parsed.protocol)) {
    throw new Error("DATABASE_URL must use PostgreSQL protocol");
  }

  return Object.freeze({
    appEnv: oneOf(
      "APP_ENV",
      ["development", "test", "staging", "production"] as const,
      "development"
    ),
    port: integerInRange("PORT", 3000, 1, 65535),
    databaseUrl,
    requestTimeoutMs: integerInRange(
      "REQUEST_TIMEOUT_MS", 5000, 100, 60000
    ),
    logLevel: oneOf(
      "LOG_LEVEL",
      ["debug", "info", "warn", "error"] as const,
      "info"
    ),
  });
}

const config = readConfig();
~~~

Những nguyên tắc quan trọng trong ví dụ:

- **Đọc một lần tại ranh giới khởi động**, chuyển thành đối tượng có kiểu rõ; những thành phần khác nhận config qua tham số hoặc phụ thuộc được truyền vào.
- **Kiểm tra tại nơi đọc:** PORT="abc", PORT=0 và PORT=70000 đều bị từ chối trước khi mở cổng.
- **Phân biệt thiếu và sai:** không có PORT có thể dùng mặc định; PORT đặt thành chuỗi rỗng bị xem là cấu hình lỗi.
- **Báo tên biến bị lỗi**, tránh in cả nội dung bí mật trong thông báo.
- **Không ghi toàn bộ config vào log** vì có thể chứa mật khẩu nhúng trong DATABASE_URL.

Trong ứng dụng thực tế, cần xử lý thêm lỗi URL không hợp lệ theo cơ chế báo lỗi khi khởi động, yêu cầu TLS, bí mật, và các ràng buộc khác. Có thể dùng thư viện schema validation để định nghĩa hợp đồng; điều cần giữ là quy tắc kiểm tra rõ ràng và tập trung.

### 7.2. Giá trị mặc định và thứ tự ưu tiên

Một dự án có thể nhận cùng một thông số từ nhiều nguồn: tham số dòng lệnh, biến môi trường, tệp cấu hình và giá trị mặc định. Nếu không định nghĩa thứ tự ưu tiên, hành vi khó đoán.

Ví dụ **một chính sách có thể lựa chọn**:

~~~text
Tham số dòng lệnh
    > Biến môi trường
    > Tệp cấu hình riêng của môi trường
    > Giá trị mặc định an toàn
~~~

Đây là **chính sách minh họa**, không phải quy tắc bắt buộc của mọi framework. Các ứng dụng nên tài liệu hóa chính sách thực tế và tránh hai nguồn cấu hình cùng âm thầm ghi đè giá trị quan trọng.

Không nên mặc định một mật khẩu nhạy cảm hoặc địa chỉ production. Thiếu bí mật bắt buộc nên khiến chương trình **dừng sớm và báo rõ tên trường thiếu**.

## 8. Tách môi trường và quản lý bí mật

Các môi trường thường gặp:

| Thuộc tính | Local | Test/CI | Staging | Production |
| --- | --- | --- | --- | --- |
| Mục tiêu | Phát triển nhanh | Kiểm thử lặp lại | Kiểm thử gần thực tế | Phục vụ người dùng |
| Dữ liệu | Dữ liệu mẫu | Fixture cô lập | Dữ liệu kiểm thử phù hợp | Dữ liệu thật |
| Quyền | Tài khoản thử | Quyền tối thiểu đủ chạy test | Quyền gần thực tế, giới hạn | Quyền tối thiểu nghiêm ngặt |
| Bí mật | Bí mật local ngắn hạn | Bí mật riêng cho CI | Bí mật staging | Bí mật production |
| Log | Có thể chi tiết | Tập trung chẩn đoán | Phục vụ xác nhận | Có kiểm soát dữ liệu nhạy cảm |

Các môi trường nên chạy cùng **logic sản phẩm và cách đóng gói** tối đa có thể. Tuy vậy, staging không thể bảo đảm giống production nếu khác quy mô tải, quyền mạng, dữ liệu, nhà cung cấp dịch vụ hoặc cấu trúc hệ thống.

### 8.1. Tệp .env và .env.example

Tệp *.env* thường giúp nạp biến môi trường khi phát triển local. Không phải mọi runtime tự đọc *.env*; điều này phụ thuộc công cụ khởi chạy hoặc thư viện nạp biến.

Ví dụ **tệp mẫu không chứa bí mật thật**:

~~~dotenv
# .env.example: chỉ mô tả tên và giá trị local minh họa
APP_ENV=development
PORT=3000
LOG_LEVEL=debug
REQUEST_TIMEOUT_MS=5000
DATABASE_URL=postgresql://app:local_only@localhost:5432/orders
~~~

Một số nguyên tắc:

- Commit *.env.example* để người mới biết cần cấu hình gì.
- Không commit *.env* chứa bí mật hoặc endpoint nhạy cảm; thêm mẫu ignore phù hợp.
- Mật khẩu ví dụ *local_only* chỉ để minh họa môi trường local bị cô lập, **không dùng cho máy public hay dữ liệu thật**.
- Không dựa hoàn toàn vào *.gitignore*: nếu bí mật từng được commit, phải xử lý theo quy trình thu hồi/đổi bí mật và dọn lịch sử theo yêu cầu của tổ chức.
- CI và production nhận bí mật qua secret store hoặc cơ chế cấp phát an toàn của nền tảng, có phân quyền và chính sách luân chuyển.
- Không lưu bí mật trong Docker image, repository, log, URL chia sẻ, ảnh chụp màn hình hoặc kết quả test công khai.

Các công cụ quản lý bí mật không biến hệ thống thành tuyệt đối an toàn. Quyền đọc bí mật, thời hạn, audit, đường truyền và nguy cơ lộ qua log vẫn cần được thiết kế.

### 8.2. Khi nào nên dùng feature flag?

**Feature flag** là một dạng cấu hình kiểm soát hành vi, ví dụ bật một tính năng mới cho 5% người dùng. Cần phân biệt:

- **Cấu hình vận hành:** endpoint, timeout, kích thước pool kết nối.
- **Feature flag:** điều kiện bật/tắt đường đi chức năng, có thể thay đổi thường xuyên.
- **Quy tắc nghiệp vụ:** điều kiện pháp lý, chính sách giá hoặc quyền hạn cần chủ sở hữu và quy trình sửa rõ ràng.

Flag tăng số tổ hợp cần kiểm thử. Nên đặt tên, chủ sở hữu, giá trị mặc định, thời hạn dọn cờ và quy tắc khi hệ thống cung cấp flag không phản hồi.

## 9. “Tái tạo môi trường” có nhiều mức khác nhau

Ba khái niệm gần nhau nhưng cần tách rõ:

1. **Environment reproducibility:** dựng lại môi trường có bộ công cụ, dịch vụ, cấu hình và dữ liệu tương đương để chạy hoặc kiểm thử.
2. **Build reproducibility:** từ tập đầu vào đã xác định, quá trình build có thể lặp lại theo cách dự kiến và sinh artifact tương đương về mặt hoạt động.
3. **Bit-for-bit reproducible build:** hai lần build từ các đầu vào đã xác định sinh artifact có **nội dung byte giống hệt nhau**, nên checksum mật mã trùng nhau.

Mức thứ ba mạnh hơn hai mức đầu. Một chương trình có thể chạy giống nhau dù tệp ZIP chứa timestamp khác nhau, hoặc file nhị phân có đường dẫn build được nhúng khác nhau. Điều đó có thể đạt tương đương chức năng nhưng chưa đạt giống từng byte.

Khái niệm liên quan là **hermetic build**: quá trình build cố gắng chỉ sử dụng những đầu vào đã khai báo, hạn chế đọc tùy tiện từ máy chủ hoặc mạng bên ngoài. Một build hermetic dễ phân tích và tái tạo hơn, nhưng vẫn có thể tạo kết quả khác nhau nếu còn nguồn bất định không được xử lý.

### 9.1. Các tầng cần kiểm soát

~~~text
Tầng 1: Source      -> commit / tag / nội dung mã nguồn cụ thể
Tầng 2: Packages    -> lockfile + integrity + nguồn gói
Tầng 3: Toolchain   -> phiên bản compiler/runtime/build tool
Tầng 4: Platform    -> hệ điều hành, CPU architecture, thư viện hệ thống
Tầng 5: Services    -> database, cache, message broker, schema
Tầng 6: Data        -> fixtures, migrations, dữ liệu đầu vào
Tầng 7: Config      -> biến môi trường, flags, quyền và secret references
Tầng 8: Externality -> đồng hồ, ngẫu nhiên, mạng, DNS, timezone, locale
~~~

Ở tầng 7, **không cần lưu giá trị bí mật** vào hồ sơ công khai. Nên lưu tham chiếu, tên, phiên bản hoặc dấu vân tay an toàn phù hợp với chính sách; chỉ cấp bí mật thật tại môi trường được phép.

Cùng một commit và lockfile nhưng máy A dùng Node.js phiên bản khác, máy B dùng bộ mã hóa khác, ứng dụng vẫn có thể xử lý Unicode hoặc ngày giờ khác. Điều này liên quan trực tiếp đến kiến thức **biểu diễn thông tin** và **hệ điều hành** trong khoa học máy tính.

## 10. Ví dụ thực hành: tái tạo môi trường dự án Node.js

Giả sử nhóm có dịch vụ quản lý đơn hàng viết bằng Node.js. Mục tiêu là để người mới tải mã nguồn về có thể cài đúng phiên bản phụ thuộc, chạy kiểm thử và khởi tạo cơ sở dữ liệu local.

### 10.1. Chỉ rõ runtime và trình quản lý gói

Một cấu trúc tối thiểu:

~~~text
order-service/
├── .nvmrc
├── .env.example
├── .gitignore
├── package.json
├── package-lock.json
├── compose.yaml
├── src/
├── test/
└── db/
    └── migrations/
~~~

Ví dụ *.nvmrc*:

~~~text
22.14.0
~~~

Đây là **phiên bản minh họa** để cho thấy cách ghi phiên bản chính xác, không phải yêu cầu mọi dự án phải chọn Node.js 22.14.0. Trong dự án thật, hãy chọn phiên bản còn được hỗ trợ phù hợp với ứng dụng rồi đồng bộ local, CI và production.

Một phần *package.json* có thể khai báo:

~~~json
{
  "name": "order-service",
  "version": "1.0.0",
  "private": true,
  "engines": {
    "node": ">=22.14.0 <23"
  },
  "scripts": {
    "start": "node src/server.js",
    "test": "node --test"
  },
  "dependencies": {
    "express": "5.1.0"
  }
}
~~~

Đoạn minh họa giả định mã nguồn tương thích với những phiên bản đó. Trường *engines* là thông tin ràng buộc mà mức cưỡng chế phụ thuộc cách cấu hình công cụ; chỉ khai báo trường này **không bắt buộc** mọi môi trường sẽ tự đổi sang đúng runtime.

Tiến trình tạo/đồng bộ lockfile và kiểm thử:

~~~bash
# Chạy khi đã chọn đúng phiên bản Node.js và npm.
npm install
npm test

# Lưu package.json + package-lock.json vào hệ thống quản lý phiên bản.
# Trên một bản checkout sạch hoặc trong CI:
npm ci
npm test
~~~

Để nhóm dùng cùng trình quản lý gói, có thể khai báo phiên bản package manager được chọn và sử dụng công cụ quản lý phiên bản của runtime. Không chỉnh thủ công đồ thị trong lockfile.

### 10.2. Dựng dịch vụ phụ trợ bằng Compose

Ví dụ *compose.yaml* chỉ dùng để dựng **PostgreSQL local**:

~~~yaml
services:
  db:
    image: postgres:16.8
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local_only
      POSTGRES_DB: orders
    ports:
      - "127.0.0.1:5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d orders"]
      interval: 5s
      timeout: 3s
      retries: 10
~~~

Địa chỉ 127.0.0.1 giới hạn cổng được công bố vào loopback của máy host trong ví dụ local; cấu hình mạng thực tế còn phụ thuộc môi trường Docker. Mật khẩu này là dữ liệu demo, không dùng cho hệ thống công khai.

~~~bash
docker compose up -d db
docker compose ps
~~~

Container “đã chạy” không có nghĩa ứng dụng bên trong đã sẵn sàng nhận kết nối. **Healthcheck** giúp phát hiện trạng thái sẵn sàng ở một mức nhất định. Dù vậy, client vẫn cần xử lý lỗi kết nối tạm thời, và kiểm thử có thể cần chờ dịch vụ thực sự healthy trước khi bắt đầu.

Có hai giới hạn quan trọng:

- Tag *postgres:16.8* giúp chọn phiên bản cụ thể hơn *postgres:latest*, nhưng một **tag vẫn có thể được trỏ sang image khác**. Nếu cần mức cố định mạnh hơn, dùng tham chiếu image theo digest SHA-256 do hệ thống build xác minh và ghi nhận.
- Image PostgreSQL không tự định nghĩa schema ứng dụng. Dự án cần migration và dữ liệu khởi tạo có phiên bản; thứ tự áp dụng migration phải có kiểm soát.

Không nên coi việc xóa volume và dựng lại database là thao tác thử nghiệm vô hại trên môi trường có dữ liệu cần giữ. Với bộ kiểm thử có thể tái tạo, dùng **database test cô lập** và phương án reset dữ liệu chỉ dành cho môi trường thử.

### 10.3. Có một nguồn cấu hình rõ ràng

Mã ứng dụng đọc biến môi trường như phần 7. Người phát triển có thể tự tạo *.env* từ mẫu và nhập các giá trị local phù hợp. Dự án cần hướng dẫn công cụ nào nạp *.env*; không giả định lệnh *node src/server.js* tự nạp file đó ở mọi phiên bản và cấu hình.

Khi chạy qua CI, biến môi trường được cấp qua cấu hình job và bí mật được cấp qua secret manager. Ứng dụng chỉ biết **hợp đồng cấu hình**, không phải cách từng nền tảng lưu bí mật.

### 10.4. Ghi lại quy trình có thể lặp lại

Một hướng dẫn onboarding tốt có thể mô tả:

~~~text
Điều kiện:
  - Đã cài đúng Node.js và npm theo phiên bản dự án chọn.
  - Đã có Docker và Docker Compose phù hợp.
  - Có quyền truy cập những gói và image đã khai báo.

Các bước:
  1. Checkout commit cần tái tạo.
  2. Kiểm tra phiên bản toolchain.
  3. Cài phụ thuộc sạch theo lockfile.
  4. Dựng PostgreSQL local đã khai báo.
  5. Nạp cấu hình không chứa bí mật thật.
  6. Áp dụng migration đã được phiên bản hóa.
  7. Nạp fixture nếu dùng database test.
  8. Chạy kiểm thử, ghi kết quả và mã commit.
~~~

Lệnh migration và nạp fixture là **script riêng của từng dự án**; không thể tự đoán tên lệnh. Nên cung cấp script có tên rõ và hướng dẫn dự kiến đầu vào, kết quả, điều kiện dữ liệu sạch. Một quy trình lặp lại tốt phải có cách nhận biết bước nào thất bại.

## 11. Container giúp gì và chưa giải quyết gì?

Container đóng gói nhiều thành phần của môi trường chạy: userspace, thư viện, runtime và artifact ứng dụng. Điều này giảm lệch giữa máy phát triển và máy triển khai, nhưng container **không phải máy ảo hoàn chỉnh**; vẫn chia sẻ nhân hệ điều hành host và chịu ảnh hưởng của kiến trúc CPU cùng cấu hình mạng, volume, quyền và tài nguyên.

Một Dockerfile minh họa:

~~~dockerfile
# Phiên bản minh họa. Với bản build kiểm soát nghiêm ngặt,
# thay tham chiếu tag bằng image digest đã được xác minh.
FROM node:22.14.0-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY --chown=node:node src ./src

USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
~~~

Tệp này nhấn mạnh vài ý tưởng:

- Copy danh sách gói và lockfile **trước** mã nguồn để hỗ trợ cache lớp cài phụ thuộc.
- Cài theo lockfile thay vì phân giải lại.
- Tránh chạy tiến trình ứng dụng với quyền root khi không cần.
- Cần bảo đảm mọi tệp thực sự cần lúc chạy được copy vào image; ví dụ nếu ứng dụng cần migration, template hoặc assets, chúng cũng phải được xử lý.
- Với ứng dụng cần biên dịch TypeScript, cần thêm giai đoạn build có đầy đủ build dependencies; có thể dùng multi-stage build rồi chỉ copy artifact và runtime dependencies sang image cuối.

**Những điều Dockerfile chưa cố định:** image tag thay đổi, nguồn tải package, kết quả script cài đặt, cấu hình lúc chạy, giá trị bí mật, database ngoài, kiến trúc máy và thời điểm đọc mạng. Nếu muốn build gần hermetic hơn, cần đưa các đầu vào này vào cơ chế kiểm soát thích hợp.

Không nhúng token vào Dockerfile qua lệnh tạo layer, biến ARG cho bí mật hoặc lệnh in shell; nhiều cách này có thể làm bí mật xuất hiện trong lịch sử layer hay log build. Sử dụng cơ chế secret cấp riêng cho build khi thực sự cần.

## 12. Build lặp lại và tính tất định (determinism)

Một quá trình **tất định** cho cùng kết quả khi cùng đầu vào được xác định. Đây là khái niệm từ thuật toán và hệ thống máy tính: nếu kết quả thay đổi bởi một yếu tố chưa kiểm soát thì yếu tố đó là một đầu vào ẩn.

Những nguồn bất định thường gặp:

| Nguồn | Ví dụ gây lệch | Cách tiếp cận |
| --- | --- | --- |
| Thời gian | Chèn timestamp hiện tại vào file build | Cố định nguồn thời gian theo chuẩn công cụ hỗ trợ |
| Đường dẫn | Nhúng đường dẫn tuyệt đối của máy build | Chuẩn hóa đường dẫn hoặc loại bỏ metadata không cần |
| Thứ tự | Duyệt tập tệp/đối tượng không ổn định | Sắp xếp theo thứ tự xác định |
| Ngẫu nhiên | Sinh ID ngẫu nhiên trong artifact | Cố định seed nếu phù hợp hoặc loại bỏ giá trị ngẫu nhiên |
| Locale/timezone | Định dạng ngày, số, chữ khác nhau | Xác định locale và timezone khi có liên quan |
| Môi trường native | Biên dịch khác CPU/compiler flags | Khóa toolchain, kiến trúc và cờ biên dịch |
| Mạng | Download tài nguyên mới nhất lúc build | Dùng kho lưu trữ và checksum đã kiểm soát |
| Concurrency | Race condition làm kết quả khác | Loại bỏ phụ thuộc vào thứ tự không được bảo đảm |

Các công cụ build có thể hỗ trợ biến như *SOURCE_DATE_EPOCH* hoặc cơ chế chuẩn hóa metadata để làm artifact ổn định. **Chỉ đặt biến là chưa đủ** nếu compiler, bộ đóng gói hoặc plugin không sử dụng nó.

Muốn xác minh **bit-for-bit reproducibility**, có thể xây dựng cùng đầu vào ở hai môi trường đủ độc lập, lấy hash của artifact và so sánh:

~~~text
build A -> artifact A -> SHA-256: H1
build B -> artifact B -> SHA-256: H2

Nếu H1 == H2:
  Hai artifact có cùng giá trị băm SHA-256
  (bằng chứng rất mạnh cho việc nội dung giống nhau).
Nếu H1 != H2:
  Có ít nhất một khác biệt trong byte của artifact.
~~~

Hash trùng không tự chứng minh chương trình **đúng nghiệp vụ** hoặc không có mã độc; nó chỉ giúp so sánh nội dung và phát hiện khác biệt. Để xác định nguyên nhân lệch, có thể so sánh file bên trong, metadata, thứ tự tệp, debug symbols và đường dẫn sinh ra.

## 13. Phụ thuộc vào dữ liệu, mạng và cơ sở dữ liệu

Một môi trường chạy được HTTP server nhưng không có schema cần thiết thì chưa phải môi trường có thể kiểm thử nghiệp vụ.

### 13.1. Migration và fixture

- **Migration:** chuỗi thay đổi schema hoặc dữ liệu có phiên bản, có thứ tự áp dụng rõ và khả năng theo dõi.
- **Fixture:** tập dữ liệu test được định nghĩa trước, chẳng hạn 3 sản phẩm, 2 khách hàng và 1 đơn hàng.
- **Seed data:** dữ liệu ban đầu dùng để khởi tạo; phải phân biệt với dữ liệu thật của hệ thống.

Kiểm thử nên biết database ở trạng thái nào trước khi chạy. Ví dụ một test dùng “sản phẩm có ID=1” mà sản phẩm này chỉ tồn tại trên máy một lập trình viên thì test không thể tái tạo ở CI. Hãy tạo dữ liệu bằng fixture hoặc qua setup mà bài test sở hữu.

Các migration production cần có quy trình kiểm soát dữ liệu, backup/khôi phục và khả năng tương thích giữa phiên bản ứng dụng và schema; không tùy tiện reset database thật để tái tạo.

### 13.2. Dịch vụ ngoài và hợp đồng

API thanh toán, hệ thống email hoặc bản đồ có thể có trạng thái và chính sách khác nhau theo thời gian. Nếu bài kiểm thử phụ thuộc trực tiếp vào dịch vụ thật, kết quả có thể thay đổi vì hạn mức, mạng, dữ liệu hoặc phiên bản API của nhà cung cấp.

Chiến lược phổ biến:

- **Unit test:** dùng fake/stub để kiểm thử quy tắc nội bộ.
- **Contract test:** bảo đảm yêu cầu/đáp ứng tương thích với hợp đồng mong đợi.
- **Integration test:** dùng dịch vụ test thật hoặc container cô lập, có phiên bản và dữ liệu rõ.
- **End-to-end test:** kiểm tra luồng thực tế trong môi trường kiểm soát hợp lý.

Fake giúp ổn định test nhưng không chứng minh dịch vụ thật đáp ứng hợp đồng. Integration test bổ sung bằng chứng, với chi phí, thời gian và độ bất định cao hơn.

## 14. CI/CD: nơi kiểm tra tính tái tạo

CI có vai trò quan trọng vì nó chạy quy trình trên môi trường tự động, tránh phụ thuộc vào một máy cá nhân. Một pipeline cơ bản có các giai đoạn:

~~~mermaid
flowchart LR
    A["Checkout commit"] --> B["Thiết lập toolchain"]
    B --> C["Cài theo lockfile"]
    C --> D["Dựng dịch vụ test"]
    D --> E["Migration + fixtures"]
    E --> F["Test + build"]
    F --> G["Lưu artifact + metadata"]
    G --> H["Triển khai artifact đã kiểm tra"]
~~~

Nguyên tắc thiết kế:

1. **Chỉ rõ commit và toolchain** để biết chính xác CI đang kiểm tra cái gì.
2. **Dùng cài đặt sạch từ lockfile**; job không nên phụ thuộc vào thư mục package của máy cá nhân.
3. **Khởi tạo dịch vụ và dữ liệu test** từ mô tả có phiên bản.
4. **Không đưa bí mật vào log hoặc artifact**; cấp quyền tối thiểu cho từng job.
5. **Báo lỗi sớm**, giữ log đủ để phân tích nhưng che giá trị nhạy cảm.
6. **Tạo artifact một lần** rồi chuyển cùng artifact đó qua các môi trường khi phù hợp, tránh mỗi môi trường tự build lại từ nguồn và chọn phụ thuộc khác nhau.
7. **Ghi lại dấu vết:** commit, lockfile, toolchain, image digest, build ID và checksum artifact.

Nếu CI có cache, cache là tối ưu hiệu năng chứ không phải **nguồn chân lý**. Cache key cần phụ thuộc vào đầu vào liên quan (như lockfile và toolchain), và phải có khả năng cài sạch khi cache không hợp lệ.

### 14.1. Ví dụ pipeline ở mức ý tưởng

~~~yaml
jobs:
  verify:
    steps:
      - checkout: committed-source
      - setup-runtime: version-from-project
      - install-dependencies: from-lockfile
      - start-test-database: pinned-image
      - migrate-test-database: versioned-scripts
      - load-fixtures: deterministic-data
      - run-unit-and-integration-tests: true
      - build-artifact: true
      - record-build-metadata: true
~~~

Đây là **pseudocode YAML**, không phải cú pháp có thể chạy nguyên trạng trên GitHub Actions, GitLab CI hay một nhà cung cấp cụ thể. Khi triển khai, cần chuyển thành cấu hình hợp lệ của hệ CI, khóa phiên bản các action/plugin được dùng và cấu hình quyền, secret, timeout thực tế.

## 15. An toàn chuỗi cung ứng phần mềm

Phụ thuộc là nguồn mã bên ngoài hoặc công cụ bên ngoài có thể chạy trong quá trình build và lúc runtime. Việc cài đặt gói có thể thực thi script; tài khoản nhà phát hành hoặc kho gói có thể bị xâm nhập; tên gói có thể dễ nhầm với gói khác.

Các biện pháp nên cân nhắc theo mức rủi ro:

- **Giới hạn nguồn gói đáng tin cậy:** cấu hình registry và kiểm tra tên/đơn vị phát hành.
- **Ghim đồ thị đã kiểm tra:** lockfile, kiểm tra integrity/hash nếu hệ sinh thái hỗ trợ.
- **Giới hạn quyền build:** không để script cài package có quyền truy cập các token không cần thiết.
- **Quét phụ thuộc:** phát hiện phiên bản có lỗ hổng đã biết và quyết định ưu tiên.
- **Theo dõi provenance:** biết artifact được build từ mã nguồn, toolchain và quy trình nào.
- **SBOM (Software Bill of Materials):** bản kê các thành phần phần mềm, hữu ích khi cần điều tra một lỗ hổng lan qua phụ thuộc gián tiếp.
- **Ký và kiểm chứng artifact:** khi hệ thống hỗ trợ, xác minh nguồn phát hành và tính toàn vẹn của artifact nhận được.
- **Luân chuyển và cô lập bí mật:** giảm tác động nếu một job hoặc thư viện bị xâm nhập.

Các cơ chế có vai trò khác nhau: **hash** phát hiện thay đổi byte; **chữ ký số** gắn nội dung với khóa ký mà bên kiểm chứng tin cậy; **SBOM** cho biết những thành phần được khai báo; **provenance** nói về nguồn gốc/quy trình tạo artifact. Không cơ chế đơn lẻ nào chứng minh tuyệt đối rằng artifact không có lỗ hổng.

## 16. Điều tra tình huống “trên máy tôi vẫn chạy”

Một quy trình điều tra tốt đi từ dữ liệu quan sát được, không lập tức xóa thư mục package hoặc cài lại mọi thứ.

### Tình huống A: Cùng mã nhưng lỗi import một module

**Dấu hiệu:** máy A chạy thành công; CI báo không tìm thấy module.

Kiểm tra lần lượt:

1. Hai máy có đang ở cùng commit và cùng thư mục dự án?
2. Tệp lockfile có được commit và khớp với manifest?
3. Các máy có sử dụng cùng package manager, runtime và cấu hình cài?
4. Module lỗi được khai báo trực tiếp hay chỉ có mặt tình cờ qua phụ thuộc gián tiếp?
5. Ứng dụng đã loại bỏ các gói development nhưng lại cần chúng ở giai đoạn build?

**Bài học:** Không nên phụ thuộc vào gói “tình cờ có mặt” trong node_modules. Nếu mã trực tiếp import một package, hãy khai báo nó trong đúng nhóm phụ thuộc.

### Tình huống B: Lỗi chỉ xảy ra ở staging

**Dấu hiệu:** local kết nối PostgreSQL được; staging báo timeout.

Cần thu thập **thông tin không nhạy cảm**: hostname/port đã che phần cần thiết, thời điểm lỗi, DNS resolution, trạng thái mạng, TLS policy, service readiness, quyền và firewall. Không in toàn bộ DATABASE_URL hoặc mật khẩu vào log để “dễ debug”.

**Bài học:** Cấu hình đúng về mặt cú pháp không bảo đảm kết nối thành công. Phải xem cả phụ thuộc vận hành như mạng, quyền và tình trạng dịch vụ.

### Tình huống C: Test lúc được lúc không

**Dấu hiệu:** cùng commit, cùng lockfile nhưng kết quả thay đổi theo thời điểm.

Các giả thuyết cần kiểm tra:

- Test dựa vào đồng hồ thực, timezone hoặc locale mặc định.
- Dữ liệu test còn sót từ lần trước.
- Test chia sẻ database hoặc cổng mạng, gây race condition.
- Yêu cầu đến API ngoài phụ thuộc mạng.
- Dữ liệu hoặc thứ tự duyệt không được xác định.
- Có phụ thuộc vào cache cũ hoặc thứ tự thực thi test.

**Bài học:** Phải định nghĩa cả **trạng thái ban đầu** và **điều kiện biên** của kiểm thử. Lockfile không xử lý được race condition hay dữ liệu bẩn.

### Tình huống D: Build ra artifact khác checksum

**Dấu hiệu:** hai pipeline cùng commit, cùng lockfile nhưng SHA-256 artifact khác nhau.

So sánh phiên bản compiler, cờ build, image digest, kiến trúc, timestamp, thứ tự tệp, đường dẫn tuyệt đối nhúng trong binary, cách nén archive và plugin build. Nếu mục tiêu chỉ là tương đương chức năng, cần xác định rõ tiêu chí; nếu mục tiêu là bit-for-bit, mọi nguồn byte không ổn định đều là đối tượng điều tra.

## 17. Thói quen làm việc trong nhóm

Để khả năng tái tạo không phụ thuộc vào một cá nhân, cần có các thỏa thuận chung:

| Nội dung | Thỏa thuận hữu ích |
| --- | --- |
| Quản lý mã | Commit rõ ràng, không build từ nhánh không xác định |
| Quản lý gói | Commit manifest và lockfile phù hợp |
| Toolchain | Ghi phiên bản và phương pháp cài; CI dùng tương ứng |
| Cấu hình | Có tài liệu tên, kiểu, mặc định, nguồn và mức độ nhạy cảm |
| Bí mật | Cấp qua hệ thống an toàn, không commit và không in log |
| Dữ liệu test | Migration và fixture có thể dựng lại |
| CI | Kiểm tra cài sạch, build và test trên môi trường đã mô tả |
| Release | Ghi commit, checksum/digest, phụ thuộc, nguồn gốc |
| Sự cố | Có cách tái tạo theo release đã triển khai |
| Cập nhật | Xem xét lỗ hổng và tương thích theo nhịp đều đặn |

Trong monorepo hoặc hệ thống nhiều dịch vụ, mỗi dịch vụ có thể dùng runtime khác nhau. Khi đó cần định nghĩa hợp đồng tương thích giữa các dịch vụ và cách phối hợp thay đổi; không nhất thiết buộc mọi thành phần dùng chung một runtime hay một lockfile nếu hệ sinh thái không hỗ trợ.

## 18. Sai lầm thường gặp và cách sửa

### 18.1. “Đã đưa code lên Git là có thể tái tạo”

Git lưu mã và nhiều tệp cấu hình, nhưng không tự đóng băng công cụ, môi trường, dữ liệu, registry hay dịch vụ ngoài. Hãy xác định tất cả đầu vào ảnh hưởng đến kết quả.

### 18.2. “Dùng latest để luôn được bản tốt nhất”

Tham chiếu *latest* hoặc một tag có thể thay đổi làm thời điểm chạy ảnh hưởng đến phiên bản đã dùng. Hãy có quy trình cập nhật có chủ đích và kiểm chứng trước khi đổi.

### 18.3. “Có lockfile thì không cần kiểm tra bảo mật”

Lockfile giúp biết đang dùng phiên bản nào, kể cả khi phiên bản đó cũ và có lỗ hổng. Cần quét, đánh giá, cập nhật và kiểm thử định kỳ.

### 18.4. “Cứ lưu toàn bộ cấu hình vào repository cho dễ chia sẻ”

Việc này có thể làm lộ token, mật khẩu hoặc endpoint riêng. Chia sẻ **schema và ví dụ không nhạy cảm**, cấp bí mật bằng kênh phù hợp với quyền và vòng đời.

### 18.5. “Container ở đâu cũng giống nhau”

Container có thể chịu ảnh hưởng CPU architecture, kernel, volume, network, secrets và các dịch vụ ngoài. Khóa image digest và ghi nhận điều kiện triển khai giúp giảm lệch, nhưng không loại bỏ hết.

### 18.6. “Bài test chỉ cần chạy được một lần”

Một lần xanh không chứng minh ổn định. Kiểm thử đáng tin cậy cần trạng thái đầu vào biết trước, không phụ thuộc vào thứ tự may rủi và có kết quả có thể giải thích.

### 18.7. “Cập nhật mọi phụ thuộc cho nhanh”

Nhiều thay đổi cùng lúc khiến khó định vị nguyên nhân khi hỏng. Cập nhật theo nhóm có chủ đích, đọc thay đổi quan trọng và kiểm thử theo rủi ro.

## 19. Bài tập thực hành

### Bài 1 — Phân loại phụ thuộc

Một chương trình Java dùng thư viện HTTP, bộ kiểm thử JUnit, JDK để biên dịch, PostgreSQL khi chạy và Redis để cache. Hãy phân loại chúng theo vai trò **build/test/runtime**, đồng thời chỉ ra yếu tố nào là dịch vụ ngoài tiến trình.

*Gợi ý:* Một phụ thuộc có thể tham gia nhiều giai đoạn. JDK là một phần toolchain; PostgreSQL và Redis có trạng thái, schema hoặc dữ liệu riêng ngoài mã nguồn.

### Bài 2 — Tìm lỗi trong quy trình npm

Một nhóm có *package.json* nhưng không commit *package-lock.json*. Mỗi lập trình viên dùng *npm install* và CI cũng dùng *npm install*.

Hãy giải thích vì sao hai người có thể cài đồ thị phụ thuộc khác nhau. Đề xuất ít nhất ba thay đổi để quá trình cài đặt lặp lại hơn.

*Gợi ý đáp án:* tạo/commit lockfile; dùng *npm ci* cho CI và cài sạch; đồng bộ phiên bản runtime/package manager; kiểm tra nguồn gói và script cài; tự động kiểm thử sau khi thay đổi khóa.

### Bài 3 — Thiết kế hợp đồng cấu hình

Một dịch vụ gửi email cần SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, RETRY_LIMIT và LOG_LEVEL. Hãy lập bảng gồm kiểu, bắt buộc/tùy chọn, miền giá trị và mức độ nhạy cảm. Điều gì phải xảy ra nếu thiếu SMTP_PASSWORD khi chức năng gửi email được bật?

*Gợi ý đáp án:* mật khẩu là bí mật; thiếu giá trị bắt buộc nên gây lỗi khởi động của thành phần cần nó hoặc từ chối kích hoạt chức năng theo hợp đồng đã công bố. Không tự sinh mật khẩu mặc định.

### Bài 4 — Tái tạo một lỗi CI

CI báo lỗi “relation orders does not exist”, còn máy người phát triển chạy đúng. Hãy liệt kê các giả thuyết và bước kiểm tra.

*Gợi ý đáp án:* khác database URL/schema, migration chưa chạy hoặc chạy sai thứ tự, quyền truy cập schema, database test không được khởi tạo, test vô tình dùng database có sẵn trên máy local.

### Bài 5 — Tính tất định

Một script ghi ra file JSON chứa danh sách khóa của đối tượng, thời gian hiện tại và một UUID ngẫu nhiên. Hai lần chạy cùng đầu vào cho file khác checksum. Hãy xác định các nguồn bất định và đề xuất cách khiến artifact kiểm thử ổn định.

*Gợi ý đáp án:* sắp xếp khóa theo thứ tự xác định; dùng đồng hồ giả hoặc timestamp cố định khi test; dùng ID được truyền vào hoặc seed xác định; chuẩn hóa cách serialize.

### Bài 6 — Điều tra chuỗi cung ứng

Một thư viện gián tiếp có lỗ hổng bảo mật, nhưng ứng dụng không import nó trực tiếp. Giải thích cách tìm đường đi tới thư viện này, xác định phiên bản thực tế và chọn phương án cập nhật.

*Gợi ý đáp án:* dùng công cụ hiển thị dependency tree và lockfile; đối chiếu advisory; xác định đường đi phụ thuộc và nơi sử dụng; cập nhật gói trực tiếp có liên quan hoặc dùng biện pháp tương thích; chạy kiểm thử, ghi lại quyết định.

### Bài 7 — Thiết kế checklist release

Hãy lập checklist tối đa mười mục để một nhóm có thể tìm lại chính xác bản ứng dụng đã đưa lên production cách đây hai tuần. Đặc biệt chú ý phần **artifact**, **toolchain**, **cấu hình phi bí mật** và **migration**.

*Gợi ý đáp án:* commit SHA, dependency lockfile, toolchain version, image digest, artifact SHA-256, build ID, migration version, môi trường mục tiêu, tham chiếu phiên bản secret, kết quả kiểm thử/kiểm chứng.

## 20. Checklist áp dụng trước khi bàn giao

- [ ] Biết mã nguồn và commit cụ thể được dùng.
- [ ] Khai báo rõ phụ thuộc trực tiếp, phân loại build/test/runtime phù hợp.
- [ ] Có lockfile hoặc cơ chế khóa tương đương theo hệ sinh thái, được commit và kiểm tra.
- [ ] Ghi phiên bản runtime, trình quản lý gói, công cụ build và yêu cầu nền tảng.
- [ ] Có hợp đồng cấu hình: tên, kiểu, miền giá trị, mặc định và nguồn cấp.
- [ ] Bí mật được cấp riêng, không nằm trong Git, artifact hoặc log.
- [ ] Có cách dựng dịch vụ phụ trợ, migration và dữ liệu test cô lập.
- [ ] CI thực hiện cài sạch, kiểm thử và build có thể lặp lại.
- [ ] Build/release ghi artifact, checksum, toolchain và thông tin nguồn gốc phù hợp.
- [ ] Có quy trình cập nhật phụ thuộc và đánh giá rủi ro chuỗi cung ứng.
- [ ] Đã hiểu và ghi nhận giới hạn tái tạo liên quan đến mạng, dữ liệu, thời gian và hệ thống ngoài.

## 21. Ghi nhớ

**Phụ thuộc** trả lời câu hỏi phần mềm cần những gì; **cấu hình** trả lời chương trình nên vận hành ra sao ở một môi trường; **khả năng tái tạo** giúp người khác dựng lại tập điều kiện đã xác định và kiểm chứng kết quả. Ba yếu tố cần được thiết kế cùng nhau, vì khóa phiên bản thư viện không bù được cho cấu hình sai, còn cấu hình đầy đủ cũng không khắc phục được toolchain và dữ liệu test không kiểm soát.

Tư duy cốt lõi của khoa học máy tính xuất hiện ngay trong công việc này: **xác định đầu vào, mô tả hợp đồng, loại bỏ trạng thái ẩn, kiểm soát tính bất định và kiểm chứng đầu ra**. Khi nhóm có thể trả lời rõ “bản này được dựng từ đâu, với gì, trong điều kiện nào và có thể lặp lại đến mức nào”, phần mềm sẽ dễ bảo trì, kiểm thử và xử lý sự cố hơn.
