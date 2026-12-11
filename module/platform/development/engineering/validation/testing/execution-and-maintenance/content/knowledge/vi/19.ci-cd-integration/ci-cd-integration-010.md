# Đồng nhất điều kiện tái hiện giữa máy cá nhân và CI

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, nhóm kỹ thuật cần tổ chức kiểm thử sao cho kết quả có thể tái lập và truy vết từ máy phát triển đến pipeline CI/CD. Một tình huống thường gặp là test chạy đạt trên máy cá nhân nhưng thất bại trên CI, hoặc ngược lại. Nguyên nhân có thể nằm ở phiên bản runtime, dependency, hệ điều hành, cấu hình, dữ liệu, thời gian, quyền truy cập, tải nền hay dịch vụ phụ trợ.

Mục tiêu của bài học là thiết kế điều kiện chạy đủ nhất quán để một lỗi có thể được tái hiện và điều tra ở cả hai nơi. Đồng nhất không có nghĩa mọi máy phải giống hệt nhau. Máy cá nhân và runner CI vẫn có thể khác về hệ điều hành, kiến trúc hoặc tài nguyên; điều quan trọng là nhóm biết rõ khác biệt nào được phép, khác biệt nào cần kiểm soát và cách ghi lại chúng trong bằng chứng kiểm thử.

## 1. Vì sao cùng một test lại cho kết quả khác nhau?

Một test không chạy trong khoảng trống. Kết quả của nó phụ thuộc vào mã nguồn, công cụ, dependency, cấu hình, dữ liệu, dịch vụ và trạng thái của máy thực thi. Nếu một trong các yếu tố này thay đổi, test có thể có hành vi khác.

Các nhóm nguyên nhân phổ biến gồm:

| Nhóm điều kiện | Khác biệt thường gặp | Ví dụ hậu quả |
|---|---|---|
| Mã nguồn và dependency | Commit khác, lockfile không được dùng, package được cập nhật ngoài dự kiến | API hoặc hành vi thư viện khác nhau |
| Runtime và công cụ | Phiên bản Node.js, Java, Python, compiler hoặc browser khác | Khác cú pháp, thuật toán, warning hoặc hành vi runtime |
| Hệ điều hành và kiến trúc | Linux/Windows/macOS, ARM/x86, filesystem phân biệt hoa thường | Đường dẫn, quyền file, binary hoặc thứ tự file khác nhau |
| Biến môi trường và cấu hình | Thiếu biến, giá trị mặc định khác, feature flag khác | Ứng dụng kết nối nhầm dịch vụ hoặc chạy nhánh logic khác |
| Dữ liệu và trạng thái | Database sạch so với dữ liệu cũ, seed khác, test chạy sai thứ tự | Trùng khóa, thiếu bản ghi, trạng thái còn sót |
| Thời gian và vùng địa phương | Timezone, locale, đồng hồ, định dạng ngày khác | Lỗi ngày chuyển tháng, dấu thập phân hoặc hết hạn token |
| Dịch vụ và mạng | Phiên bản database, DNS, proxy, rate limit hoặc độ trễ khác | Timeout, lỗi kết nối, phản hồi không ổn định |
| Tài nguyên và đồng thời | CPU/RAM, số worker, giới hạn file descriptor, tải nền | Race condition, timeout, hết bộ nhớ |
| Cache và artifact | Cache cũ, build khác, file sinh ra chưa được commit | Kết quả phụ thuộc trạng thái máy hoặc thứ tự job |

Vì vậy, thông tin “máy tôi chạy được” chưa đủ để kết luận thay đổi an toàn. Cần biết chính xác commit, lệnh chạy, phiên bản công cụ, cấu hình và dữ liệu mà lần chạy đó đã sử dụng.

## 2. Xác định phần cần đồng nhất và phần được phép khác

Hãy bắt đầu bằng một hợp đồng môi trường kiểm thử. Hợp đồng này mô tả điều kiện bắt buộc và cách xác minh chúng, thay vì dựa vào trí nhớ hoặc hướng dẫn truyền miệng.

| Thành phần | Điều cần cố định hoặc ghi nhận | Cách kiểm soát gợi ý |
|---|---|---|
| Commit | Cùng revision khi so sánh một lỗi | Ghi commit SHA và branch vào report |
| Runtime | Phiên bản chính xác hoặc dải được hỗ trợ | File version, toolchain manifest hoặc image đã pin |
| Dependency | Cùng phiên bản đã giải quyết | Lockfile và lệnh cài đặt frozen/clean |
| Lệnh kiểm thử | Cùng entry point và tham số | Script dùng chung trong repository |
| Cấu hình | Tập biến bắt buộc và giá trị mặc định an toàn | Config mẫu, schema validation, CI variables |
| Dữ liệu | Fixture, seed và trạng thái ban đầu xác định | Migration/seed có phiên bản, dữ liệu tổng hợp |
| Dịch vụ phụ trợ | Phiên bản và cấu hình tương thích | Container image được pin hoặc dịch vụ kiểm thử được quản lý |
| Thời gian và locale | Timezone, locale và quy tắc đồng hồ | Thiết lập rõ trong runner và test |
| Tài nguyên | Số worker, giới hạn CPU/RAM và timeout | Cấu hình test/runner được khai báo |
| Khác biệt nền tảng | Những khác biệt có chủ đích | Ma trận kiểm thử và ghi metadata theo job |

Không phải lúc nào cũng cần đồng nhất tuyệt đối hệ điều hành. Nếu sản phẩm hỗ trợ Windows, Linux và macOS, khác biệt hệ điều hành là một chiều kiểm thử có chủ đích. Khi đó, cần chọn một môi trường chuẩn để tái hiện lỗi và chạy ma trận để xác minh tương thích. Ngược lại, nếu mục tiêu là điều tra lỗi do dependency, nên giữ nguyên hệ điều hành và thay đổi từng yếu tố một.

## 3. Khóa phiên bản runtime, công cụ và dependency

### 3.1. Khai báo phiên bản runtime

Không nên phụ thuộc vào phiên bản runtime đang được cài sẵn trên máy. Khai báo phiên bản trong repository bằng cơ chế phù hợp với hệ sinh thái, ví dụ `.nvmrc`, `.node-version`, `.python-version`, `toolchain` của Gradle hoặc cấu hình SDK. CI cần đọc cùng khai báo hoặc xác minh rằng phiên bản thực tế khớp với yêu cầu.

Nếu dự án hỗ trợ nhiều phiên bản runtime, chọn một phiên bản mặc định cho phát triển và thêm các phiên bản còn lại vào ma trận tương thích. Ghi phiên bản runtime thực tế vào log để có thể phân biệt lỗi do phiên bản với lỗi do mã nguồn.

### 3.2. Dùng lockfile và chế độ cài đặt xác định

Manifest khai báo dải phiên bản dependency cho biết dự án chấp nhận những phiên bản nào; lockfile ghi lại phiên bản đã được giải quyết cho lần cài đặt. Trong CI, nên dùng chế độ cài đặt tôn trọng lockfile và thất bại khi lockfile không đồng bộ với manifest.

Ví dụ với dự án Node.js dùng npm:

```bash
# Cài dependency đúng theo package-lock.json
npm ci

# Chạy cùng bộ kiểm tra được định nghĩa trong package.json
npm run verify:ci
```

Máy cá nhân và CI nên dùng cùng hai lệnh này khi cần tái hiện kết quả pipeline. Không dùng `npm install` như một thay thế tương đương trong quy trình xác minh nếu lệnh đó có thể cập nhật lockfile hoặc giải quyết dependency khác. Với hệ sinh thái khác, chọn chế độ tương đương như frozen lockfile, locked mode hoặc dependency verification.

Lockfile cũng không tự khóa mọi yếu tố. Cần xem xét phiên bản package manager, registry, dependency tải từ Git, binary được tải trong lúc cài đặt và các dependency gián tiếp. Nếu một package được tham chiếu bằng nhánh Git thay đổi liên tục, lockfile hoặc quy trình build phải bảo đảm nguồn được cố định theo revision.

### 3.3. Kiểm soát công cụ build và artifact

Ghi phiên bản compiler, SDK, browser driver, generator, linter và các công cụ có ảnh hưởng đến kết quả. Nếu build tạo mã nguồn hoặc schema, xác minh file sinh ra được tạo từ đúng đầu vào và không phụ thuộc vào file còn sót trên máy. Artifact cần có định danh gắn với commit và cấu hình build.

Không nên dùng một cache build cũ làm bằng chứng cho một thay đổi mới. Cache có thể tăng tốc, nhưng khóa cache phải dựa trên các đầu vào quan trọng như lockfile, phiên bản runtime, cấu hình build và hệ điều hành. Khi nghi ngờ cache làm sai lệch kết quả, chạy một lần clean build và lưu lại bằng chứng so sánh.

## 4. Dùng cùng lệnh kiểm thử trên máy cá nhân và CI

Một nguồn sai lệch phổ biến là mỗi nơi tự xây dựng một chuỗi lệnh riêng. Máy cá nhân có thể chạy lint, test và build theo một thứ tự; CI lại bỏ một bước, thêm tham số hoặc dùng một cấu hình khác.

Đặt entry point kiểm tra trong repository, ví dụ script `verify:ci` trong `package.json`, task Gradle hoặc script shell/PowerShell dùng chung. Script nên gọi các bước cần thiết theo thứ tự, trả mã thoát khác 0 khi một bước bắt buộc thất bại và xuất report ở vị trí thống nhất.

Ví dụ cấu hình khái niệm cho npm:

```json
{
  "scripts": {
    "lint": "eslint .",
    "test:unit": "vitest run",
    "test:integration": "vitest run --config vitest.integration.config.ts",
    "build": "tsc -p tsconfig.json",
    "verify:ci": "npm run lint && npm run test:unit && npm run test:integration && npm run build"
  }
}
```

Trong ví dụ này, lệnh `npm run verify:ci` là hợp đồng thực thi. Máy cá nhân có thể chạy toàn bộ lệnh để tái hiện CI hoặc chạy riêng script thành phần khi cần khoanh vùng. CI cũng gọi chính entry point này sau bước cài dependency và chuẩn bị dịch vụ. Nếu cần chia các job để chạy song song, có thể giữ từng script thành phần và bảo đảm tập hợp job bắt buộc tương đương với `verify:ci`.

Khi có lệnh phụ thuộc hệ điều hành, cung cấp wrapper đa nền tảng hoặc các script riêng nhưng có cùng hợp đồng đầu vào, đầu ra và mã thoát. Tránh viết logic kiểm thử quan trọng chỉ nằm trong YAML của một nhà cung cấp CI, vì khi đó người phát triển khó chạy lại chính xác trên máy cá nhân.

## 5. Chuẩn hóa cấu hình và biến môi trường

Ứng dụng thường đọc cấu hình từ biến môi trường, file cấu hình hoặc secret store. Nếu máy cá nhân có một biến được đặt từ nhiều tháng trước nhưng CI không có biến đó, hai môi trường có thể đi vào hai nhánh logic khác nhau.

Nên quản lý cấu hình theo nguyên tắc:

- Có danh sách biến bắt buộc, kiểu dữ liệu, ý nghĩa và giá trị mặc định nếu được phép.
- Cung cấp file mẫu như `.env.example` chỉ chứa tên biến và giá trị giả lập an toàn.
- Kiểm tra cấu hình ngay đầu pipeline và báo lỗi rõ nếu thiếu biến bắt buộc.
- Tách cấu hình kiểm thử khỏi cấu hình production; không sao chép secret thật vào file mẫu.
- Ghi tên biến hoặc trạng thái đã cấu hình vào report khi cần, nhưng không ghi giá trị bí mật.
- Chuẩn hóa feature flag và endpoint dịch vụ để máy cá nhân không vô tình dùng dịch vụ production.

Ví dụ file cấu hình mẫu:

```dotenv
APP_ENV=test
DATABASE_URL=postgres://test:test@localhost:5432/app_test
TIMEZONE=UTC
LOCALE=en_US
TEST_SEED=20261211
```

Đây chỉ là ví dụ minh họa. Mật khẩu trong môi trường thật phải là giá trị giả lập dùng riêng cho container cục bộ hoặc được cấp từ secret store của CI. Không commit token, private key hay thông tin xác thực có quyền truy cập hệ thống thật.

Thêm bước validate config để phát hiện sớm trường hợp thiếu biến. Không nên âm thầm thay biến bắt buộc bằng một giá trị mặc định có thể kết nối đến dịch vụ thật hoặc che giấu lỗi cấu hình.

## 6. Đồng nhất dịch vụ phụ trợ và dữ liệu kiểm thử

### 6.1. Dựng dịch vụ phụ trợ có thể tái tạo

Integration test thường phụ thuộc database, cache, queue, object storage giả lập hoặc API bên ngoài. Nếu máy cá nhân dùng PostgreSQL phiên bản mới nhưng CI dùng phiên bản cũ, lỗi có thể xuất hiện chỉ ở một nơi.

Có thể dùng Docker Compose hoặc môi trường tạm thời để khởi chạy dịch vụ với phiên bản và cấu hình được khai báo. Ví dụ khái niệm:

```yaml
services:
  database:
    image: postgres:16.4
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: test
      POSTGRES_PASSWORD: test
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test -d app_test"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Phiên bản image ở đây là ví dụ; nhóm cần chọn phiên bản đang hỗ trợ và pin theo chính sách của dự án. Với yêu cầu tái lập nghiêm ngặt, có thể pin digest của image để cố định chính xác nội dung image. Health check giúp test chỉ bắt đầu khi dịch vụ sẵn sàng, thay vì chờ một khoảng sleep cố định.

Không nên cho mọi job cùng ghi vào một database hoặc queue dùng chung nếu test có thể làm thay đổi trạng thái. Tạo database/schema/tenant riêng theo run ID hoặc shard, hoặc reset trạng thái trước từng test. Nếu buộc phải dùng dịch vụ chia sẻ, giới hạn dữ liệu và khóa tài nguyên một cách rõ ràng.

### 6.2. Quản lý migration, seed và fixture

Máy cá nhân thường có dữ liệu tồn tại lâu ngày; CI thường tạo database mới. Vì vậy, test dựa vào bản ghi cũ có thể pass trên máy cá nhân nhưng fail trên CI sạch.

Quy trình đáng tin cậy nên gồm:

1. Tạo database hoặc namespace rỗng với schema đúng phiên bản.
2. Chạy toàn bộ migration theo cùng thứ tự như môi trường ứng dụng.
3. Nạp fixture hoặc seed có phiên bản, chứa đúng dữ liệu test cần thiết.
4. Thực thi test độc lập, không phụ thuộc dữ liệu do test trước để lại.
5. Dọn dữ liệu và tài nguyên theo phạm vi của lần chạy.

Nếu dữ liệu có yếu tố ngẫu nhiên, ghi seed vào report để có thể tạo lại. Dữ liệu dùng cho test nên là dữ liệu tổng hợp hoặc đã được xử lý theo chính sách; không đưa dữ liệu nhạy cảm vào log và artifact.

### 6.3. Cô lập file, cổng và tài khoản

Test chạy song song có thể ghi đè cùng file tạm, bind cùng cổng, dùng chung tài khoản hoặc tiêu thụ cùng message. Tạo namespace theo test/worker, cấp cổng động, dùng tài khoản và session riêng, và dọn đúng phần tài nguyên do test sở hữu. Đây là điều kiện cần để cùng một lệnh cho kết quả ổn định khi chạy trên máy nhiều người hoặc trên CI có nhiều worker.

## 7. Chuẩn hóa thời gian, locale và đặc tính hệ điều hành

Thời gian và vùng địa phương là nguồn sai lệch khó nhận ra. Ví dụ, một test tạo bản ghi vào gần nửa đêm có thể thuộc ngày khác nhau tùy timezone. Chuỗi ngày tháng `03/04/2026` có thể được hiểu là ngày 3 tháng 4 hoặc ngày 4 tháng 3. Dấu thập phân có thể là dấu chấm hoặc dấu phẩy.

Để kiểm soát:

- Dùng UTC cho lưu trữ và so sánh timestamp khi phù hợp; chỉ chuyển timezone ở lớp hiển thị hoặc nơi nghiệp vụ yêu cầu.
- Thiết lập locale rõ ràng cho test phụ thuộc định dạng số, tiền tệ hoặc ngày tháng.
- Dùng clock giả lập hoặc time provider có thể điều khiển khi test logic hết hạn, lịch, khoảng thời gian và chuyển ngày.
- Tránh phụ thuộc vào `sleep` để đợi một sự kiện; ưu tiên chờ điều kiện có timeout.
- Ghi lại timezone, locale và thời điểm bắt đầu/kết thúc của lần chạy.
- Kiểm tra khác biệt filesystem như phân biệt hoa thường, dấu phân cách đường dẫn, quyền thực thi và ký tự đặc biệt.

Ví dụ: test tìm file `Config.json` có thể pass trên filesystem không phân biệt hoa thường nhưng fail trên Linux nếu file thật là `config.json`. Cách sửa đúng là thống nhất tên file và cách tham chiếu trong repository, không đổi runner để che sai lệch.

Không nên ép tất cả môi trường về cùng timezone nếu sản phẩm cần hỗ trợ nhiều múi giờ. Hãy dùng UTC làm điều kiện chuẩn cho logic chung, sau đó bổ sung test ma trận cho các timezone quan trọng của nghiệp vụ.

## 8. Đồng nhất tài nguyên và mức độ đồng thời

Máy cá nhân có thể có nhiều CPU và RAM hơn runner CI, hoặc ngược lại. Test có timeout quá ngắn có thể pass trên máy nhanh nhưng fail trên runner chậm. Test song song có thể tạo tải lên database hoặc API cao hơn dự kiến.

Hãy ghi rõ và kiểm soát:

- Số worker hoặc shard chạy đồng thời.
- Giới hạn CPU, RAM và dung lượng đĩa của container/runner.
- Pool kết nối database, giới hạn request và quota dịch vụ.
- Timeout khởi động dịch vụ, timeout từng test và timeout toàn job.
- Cách xử lý job bị hủy, runner mất kết nối và cleanup không hoàn tất.

Timeout nên dựa trên hành vi cần chờ và mức tài nguyên được cấp, có khoảng dự phòng hợp lý. Tăng timeout toàn cục có thể che hiệu năng suy giảm hoặc deadlock. Khi test chỉ fail dưới tải cao, cần xem đó là tín hiệu về race condition, giới hạn tài nguyên hoặc năng lực hệ thống, không mặc định là lỗi CI.

Đo queue time và execution time riêng. Nếu job chờ runner lâu nhưng thực thi nhanh, tăng timeout test không giải quyết được vấn đề. Nếu execution time tăng khi có nhiều job đồng thời, xem xét giới hạn concurrency hoặc cô lập dịch vụ phụ trợ.

## 9. Đóng gói môi trường phát triển và CI

Với dự án có nhiều người tham gia hoặc nhiều dependency hệ thống, có thể dùng container phát triển, Dev Container hoặc công cụ quản lý toolchain để mô tả môi trường chuẩn. Cấu hình nên chứa:

- Phiên bản runtime và công cụ build.
- Dependency hệ thống cần thiết.
- Lệnh khởi tạo, cài dependency và chạy test.
- Dịch vụ phụ trợ và health check.
- Quyền truy cập thư mục và cách nạp biến môi trường.

Container giúp giảm khác biệt giữa máy chủ, nhưng không tự giải quyết mọi khác biệt. Container Linux chạy trên Windows/macOS vẫn có thể khác về filesystem mount, networking, kiến trúc CPU, giới hạn tài nguyên hoặc driver. CI cũng cần dùng image tương thích với cấu hình phát triển và pin phiên bản. Nếu mục tiêu là kiểm tra hành vi native trên Windows hoặc macOS, vẫn cần runner của hệ điều hành tương ứng.

Không nhất thiết phải đóng gói toàn bộ máy phát triển. Hãy bắt đầu với runtime, dependency và dịch vụ phụ trợ gây sai lệch thường xuyên; giữ cấu hình đủ nhỏ để nhóm hiểu và bảo trì được.

## 10. Quy trình tái hiện lỗi CI trên máy cá nhân

Khi CI báo lỗi, thực hiện theo một trình tự có thể lặp lại:

1. **Chụp lại ngữ cảnh lần chạy:** lấy commit SHA, tên job, lệnh thực thi, phiên bản runner, runtime, dependency, biến cấu hình không bí mật, seed, số worker và report.
2. **Đưa máy về đúng commit:** checkout đúng revision đã thất bại; tránh điều tra trên branch mới nhất nếu mã nguồn đã thay đổi.
3. **Làm sạch trạng thái:** dùng working tree sạch, xóa build output và cache khi cần; khởi tạo database/fixture theo quy trình chuẩn.
4. **Đồng bộ toolchain:** xác minh phiên bản runtime, package manager, compiler, browser và dịch vụ phụ trợ.
5. **Chạy đúng entry point:** dùng chính script và tham số CI gọi, không tự thay bằng lệnh gần giống.
6. **Giữ nguyên điều kiện quan trọng:** cùng seed, timezone, locale, feature flag, số worker và cấu hình dịch vụ.
7. **Thu hẹp có kiểm soát:** chạy test lỗi riêng, sau đó chạy nhóm liên quan; chỉ thay đổi một yếu tố mỗi lần để xác định nguyên nhân.
8. **Ghi lại kết luận:** lưu điều kiện làm lỗi xuất hiện, thay đổi đã thử, log và bằng chứng xác nhận bản sửa.

Nếu không thể tái hiện trên máy cá nhân, thử dùng cùng container image hoặc một runner có cấu hình gần tương đương CI. Không kết luận lỗi đã biến mất chỉ vì một lần chạy local pass; cần lặp lại theo điều kiện đã gây lỗi và xác minh trên pipeline sau khi sửa.

## 11. Điều tra tình huống local và CI không đồng nhất

| Triệu chứng | Điều tra trước | Hướng xử lý thường gặp |
|---|---|---|
| Local pass, CI fail ngay khi cài dependency | Lockfile, package manager, registry, quyền và network | Dùng clean install, cố định toolchain, lưu log cài đặt |
| Local pass, CI fail khi chạy test | Commit, biến môi trường, seed, timezone, dịch vụ, filesystem | Tái hiện đúng commit và cấu hình; tạo fixture độc lập |
| Local pass, CI timeout | Tài nguyên runner, queue time, tải đồng thời, timeout và test chờ cố định | Đo từng bước, loại bỏ chờ không cần thiết, cân bằng worker |
| CI pass, local fail | Phiên bản công cụ cũ, dữ liệu cũ, file chưa commit, service local khác | Đồng bộ toolchain, làm sạch trạng thái, kiểm tra working tree |
| Chỉ fail trên một hệ điều hành | Phân biệt hoa thường, path, quyền, newline, binary hoặc shell | Sửa tính tương thích hoặc bổ sung test ma trận |
| Chỉ fail khi chạy song song | Dữ liệu dùng chung, fixture mutable, cổng, queue hoặc thứ tự | Cô lập tài nguyên, sửa race condition và kiểm tra lại nhiều lần |
| Chỉ fail ngẫu nhiên | Seed, tải nền, network, thời gian, retry và lịch sử test | Thu thập bằng chứng nhiều lần, phân loại flaky hay hạ tầng |

Khi phân tích, phân biệt defect sản phẩm, lỗi test, sai lệch cấu hình và lỗi hạ tầng. Một lỗi tái hiện ổn định ở CI vẫn là defect cần xử lý, dù local chưa tái hiện được. Một lỗi chỉ xuất hiện dưới tải hoặc trên một nền tảng vẫn có thể là lỗi sản phẩm nếu nền tảng đó nằm trong phạm vi hỗ trợ.

## 12. Ví dụ cấu hình kiểm tra dùng chung trong CI

Đoạn dưới đây là mô hình khái niệm để minh họa cách CI dùng lại cùng lệnh kiểm tra; cú pháp thực tế phụ thuộc nền tảng:

```yaml
jobs:
  verify:
    runs-on: linux-runner
    steps:
      - checkout: exact-commit
      - setup-runtime: read-version-from-repository
      - install-dependencies: frozen-lockfile
      - start-services: pinned-test-services
      - validate-config: required-test-variables
      - run: npm run verify:ci
      - publish-on-failure:
          - test-report
          - logs
          - environment-manifest
```

Trong pipeline thực tế, `environment-manifest` nên ghi phiên bản hệ điều hành/runner, runtime, package manager, commit, image dịch vụ, số worker, timezone, locale và mã lần chạy. Không ghi secret hoặc giá trị cấu hình nhạy cảm. Nếu pipeline chia kiểm tra thành nhiều job song song, mỗi job phải gọi các script thành phần đã được chuẩn hóa và quality gate phải kiểm tra đầy đủ mọi job bắt buộc.

## 13. Duy trì hợp đồng môi trường theo thời gian

Hợp đồng môi trường có thể lỗi thời khi runtime, dependency, runner hoặc dịch vụ phụ trợ được nâng cấp. Nên rà soát khi:

- Thay phiên bản runtime, compiler, package manager hoặc browser.
- Cập nhật lockfile, base image, database hoặc message broker.
- Chuyển runner, thay giới hạn CPU/RAM hoặc bật thêm worker.
- Thay schema, migration, seed, fixture hoặc cách tạo dữ liệu.
- Thay đổi timezone, locale, feature flag, network policy hoặc secret store.
- Xuất hiện lỗi chỉ xảy ra trên một môi trường hoặc tỷ lệ flaky tăng.

Khi nâng cấp, thay đổi một nhóm yếu tố có kiểm soát và ghi lại thời điểm áp dụng. Cập nhật file version, manifest, hướng dẫn phát triển và pipeline trong cùng một thay đổi nếu có thể. Chạy bộ kiểm thử chuẩn trên môi trường chính, sau đó chạy ma trận tương thích cần thiết. Giữ bằng chứng trước/sau để xác định nâng cấp nào làm thay đổi kết quả.

## 14. Checklist trước khi kết luận lỗi đã tái hiện

- [ ] Đúng commit SHA và working tree sạch.
- [ ] Runtime, package manager, compiler và browser đúng phiên bản.
- [ ] Dependency được cài theo lockfile ở chế độ xác định.
- [ ] Cùng entry point, tham số và thứ tự kiểm tra như CI.
- [ ] Cấu hình bắt buộc, feature flag và endpoint đã được xác minh.
- [ ] Dịch vụ phụ trợ, schema, migration, seed và fixture tương đương.
- [ ] Timezone, locale, đồng hồ và seed ngẫu nhiên được ghi nhận.
- [ ] Số worker, giới hạn tài nguyên và timeout được kiểm soát.
- [ ] Cache và build output đã được kiểm tra; có clean run khi cần.
- [ ] Log, report, environment manifest và mã lần chạy được lưu.
- [ ] Lỗi được phân loại và có bước tái hiện sau khi sửa.
- [ ] Kết quả được xác nhận lại trên CI với cùng điều kiện đã ghi nhận.

Điều kiện tái hiện đáng tin cậy bắt đầu từ việc mô tả môi trường thành dữ liệu có phiên bản, dùng cùng lệnh kiểm thử và tạo trạng thái ban đầu có thể lặp lại. Khi máy cá nhân và CI tuân theo một hợp đồng rõ ràng, nhóm có thể phân biệt lỗi sản phẩm với sai lệch môi trường, giảm thời gian điều tra và giữ bằng chứng đủ để xác minh bản sửa.
