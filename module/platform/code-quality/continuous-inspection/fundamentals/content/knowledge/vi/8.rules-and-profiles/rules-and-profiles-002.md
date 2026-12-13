# Hồ sơ chất lượng là tập quy tắc được bật cho một phạm vi

Trong kiểm tra chất lượng mã liên tục, rule mô tả một điều kiện hoặc mẫu mã cần được phát hiện; quality profile (hồ sơ chất lượng) xác định những rule nào được bật và cách chúng được cấu hình cho một phạm vi mã cụ thể. Nhờ profile, nhóm có thể áp dụng cùng một chuẩn phân tích cho các repository, module hoặc ngôn ngữ tương tự, đồng thời điều chỉnh mức kiểm tra theo rủi ro và mục tiêu của sản phẩm.

Một profile có thể bật rule về lỗi tiềm ẩn, khả năng bảo trì, bảo mật, quy ước mã hoặc độ phức tạp. Kết quả phân tích từ profile được dùng để tạo finding và cung cấp bằng chứng cho pull request (PR), CI và quality gate. Profile quyết định hệ thống tìm những vấn đề nào; quality gate quyết định kết quả có đáp ứng điều kiện để tiếp tục quy trình hay không.

## 1. Rule và quality profile là gì?

### 1.1. Rule là một quy tắc phân tích cụ thể

Rule mô tả một mẫu mã, điều kiện hoặc hành vi mà công cụ cần nhận diện. Khi phân tích mã, engine áp dụng rule lên tệp, cấu trúc cú pháp, luồng dữ liệu hoặc thông tin dự án để tìm vị trí có khả năng vi phạm.

Một rule thường có các thông tin:

- **ID hoặc key:** mã định danh ổn định để tham chiếu, cấu hình và theo dõi.
- **Tên và mô tả:** giải thích vấn đề mà rule tìm kiếm.
- **Ngôn ngữ hoặc nền tảng:** xác định rule áp dụng cho Java, TypeScript, Python, SQL hoặc công nghệ cụ thể.
- **Loại vấn đề:** bug, vulnerability, security hotspot, code smell hoặc nhóm phân loại tương đương.
- **Mức độ nghiêm trọng mặc định:** thông tin hỗ trợ ưu tiên xử lý.
- **Tham số:** ngưỡng hoặc tùy chọn điều chỉnh hành vi phát hiện.
- **Tài liệu và hướng sửa:** giải thích vì sao mẫu mã rủi ro và cách xử lý phù hợp.
- **Phiên bản hoặc trạng thái hỗ trợ:** cho biết rule đang hoạt động, đã thay thế hay không còn được khuyến nghị.

Ví dụ, một rule có thể cảnh báo khi hàm có độ phức tạp điều khiển vượt ngưỡng, khi biến được khai báo nhưng không sử dụng, hoặc khi dữ liệu đầu vào không tin cậy được nối trực tiếp vào câu truy vấn SQL.

Rule là đơn vị kiểm tra riêng lẻ. Nó không tự quyết định toàn bộ chất lượng của một repository. Giá trị của nó phụ thuộc vào độ chính xác, phạm vi áp dụng, ngữ cảnh mà engine hiểu được và cách nhóm xử lý finding.

### 1.2. Quality profile là tập rule được bật cho một phạm vi

Quality profile là cấu hình tập trung xác định rule nào được bật, tham số nào được sử dụng và các tùy chỉnh nào áp dụng trong một phạm vi phân tích.

Ví dụ, một profile cho TypeScript backend có thể bật:

- Rule phát hiện biến không sử dụng và lỗi kiểu dữ liệu.
- Rule phát hiện xử lý Promise hoặc exception không an toàn.
- Rule phát hiện truy vấn dữ liệu có nguy cơ injection.
- Rule cảnh báo complexity quá cao.
- Rule kiểm tra cấu trúc và khả năng bảo trì.
- Rule phát hiện API hoặc thư viện có cách sử dụng không còn được khuyến nghị.

Một profile cho frontend có thể dùng một phần rule chung nhưng bổ sung rule về xử lý DOM, XSS, quản lý trạng thái và các mẫu sử dụng framework. Một profile dành cho dịch vụ xử lý dữ liệu nhạy cảm có thể bật thêm rule bảo mật và yêu cầu cấu hình nghiêm ngặt hơn.

Profile không nhất thiết chỉ là một danh sách rule. Nó còn xác định các tham số, phạm vi ngôn ngữ, phiên bản cấu hình và cách thay đổi được phê duyệt, để cùng một commit được phân tích theo một chuẩn có thể tái lập.

### 1.3. Phân biệt rule, profile và quality gate

| Thành phần | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Rule | Cần phát hiện mẫu vấn đề nào? | Cảnh báo khi hàm có cyclomatic complexity vượt ngưỡng |
| Quality profile | Rule nào được bật và cấu hình ra sao cho phạm vi này? | Profile TypeScript backend bật rule complexity với ngưỡng đã chọn |
| Analysis finding | Công cụ phát hiện vấn đề cụ thể ở đâu? | Hàm calculateFee có complexity vượt ngưỡng |
| Quality gate | Kết quả phân tích có đạt điều kiện đã thống nhất không? | Không cho merge nếu có lỗi nghiêm trọng mới chưa xử lý |
| Quality report | Những chỉ số và finding nào được ghi nhận? | Coverage, duplication, complexity và danh sách cảnh báo |

Một profile có thể tạo ra nhiều finding, nhưng không phải finding nào cũng chặn merge. Gate có thể chọn một tập điều kiện để kiểm soát những rủi ro quan trọng. Việc tách hai cấu hình giúp nhóm điều chỉnh cách phát hiện mà không làm lẫn lộn với chính sách chấp nhận kết quả.

## 2. Phạm vi áp dụng của quality profile

Profile chỉ hữu ích khi hệ thống biết chính xác nó được áp dụng cho phần mã nào. Phạm vi có thể được xác định theo ngôn ngữ, repository, dự án, module, loại ứng dụng hoặc mức rủi ro.

### 2.1. Phạm vi theo ngôn ngữ

Mỗi ngôn ngữ có cú pháp, thư viện, framework và kiểu rủi ro riêng. Profile cần sử dụng rule phù hợp với ngôn ngữ và công cụ phân tích hỗ trợ.

Ví dụ:

| Phạm vi mã | Nhóm rule thường cần |
|---|---|
| Java hoặc Kotlin backend | Exception handling, null safety, resource lifecycle, SQL access, concurrency |
| TypeScript/JavaScript frontend | Type safety, Promise handling, DOM security, XSS, framework patterns |
| Python service | Input validation, exception handling, resource management, dependency usage |
| SQL và migration | Query construction, transaction, schema compatibility, data integrity |
| Infrastructure as Code | Public exposure, quyền truy cập, encryption, cấu hình tài nguyên |

Không nên bật rule của một ngôn ngữ lên toàn repository nếu engine không thể phân tích chính xác loại tệp đó. Một repository đa ngôn ngữ có thể cần nhiều profile hoặc cấu hình profile theo thành phần.

### 2.2. Phạm vi theo repository, module và loại hệ thống

Cùng một ngôn ngữ nhưng các module có thể có mức rủi ro khác nhau. Dịch vụ xử lý thanh toán, xác thực hoặc dữ liệu nhạy cảm thường cần kiểm tra bảo mật chặt hơn module tạo báo cáo nội bộ.

Có thể tổ chức phạm vi như sau:

- **Toàn tổ chức:** các rule nền tảng bắt buộc, quy ước chung và chính sách bảo mật tối thiểu.
- **Repository:** profile phù hợp với ngôn ngữ, framework và cấu trúc dự án.
- **Module:** cấu hình bổ sung cho phần có yêu cầu đặc biệt, nếu công cụ hỗ trợ phạm vi con.
- **Loại mã:** mã sản phẩm, mã test, mã sinh tự động, script migration hoặc ví dụ có thể có cách xử lý khác nhau.

Cần tránh để cùng một tệp bị phân tích bằng các profile xung đột mà không có quy tắc ưu tiên rõ ràng. Nếu profile được kế thừa hoặc kết hợp, hệ thống cần công bố cách xử lý khi một rule bị bật ở profile này nhưng bị tắt ở profile khác.

### 2.3. Phạm vi theo mã mới và mã hiện có

Repository lâu năm có thể chứa nhiều cảnh báo tồn đọng. Nếu profile mới bật quá nhiều rule rồi gate chặn toàn bộ repository, nhóm có thể phải xử lý một khối nợ kỹ thuật lớn trước khi tiếp tục phát triển.

Một cách triển khai thực tế là:

- Chạy profile trên toàn repository để tạo baseline.
- Áp dụng gate nghiêm với finding mới hoặc phần mã thay đổi.
- Theo dõi cảnh báo cũ và lập kế hoạch xử lý theo rủi ro.
- Khi sửa một module cũ, đưa phần đó vào phạm vi cải thiện.
- Đánh giá lại baseline khi rule hoặc engine thay đổi đáng kể.

Cách này giúp chuẩn chất lượng mới được áp dụng ngay cho thay đổi hiện tại, đồng thời tạo đường đi có kiểm soát để giảm nợ cũ.

## 3. Thành phần cấu hình của một quality profile

Một profile dễ vận hành cần có cấu trúc đủ rõ để người quản trị hiểu được nội dung, lý do và phạm vi thay đổi.

### 3.1. Metadata của profile

Metadata thường bao gồm:

- **Profile key:** định danh ổn định.
- **Tên hiển thị:** ví dụ TypeScript Backend Standard.
- **Ngôn ngữ:** ngôn ngữ hoặc loại mã được phân tích.
- **Mục đích:** chuẩn mã và rủi ro mà profile muốn kiểm soát.
- **Chủ sở hữu:** nhóm chịu trách nhiệm cập nhật.
- **Phiên bản:** phiên bản cấu hình hoặc revision.
- **Profile nền:** profile mặc định hoặc profile cha nếu có kế thừa.
- **Phạm vi gán:** repository, project hoặc nhóm module áp dụng.
- **Ngày hiệu lực và ghi chú thay đổi:** hỗ trợ truy vết.

Metadata giúp phân biệt các profile có tên gần giống nhau và trả lời ai có quyền thay đổi. Không nên dùng tên hiển thị làm định danh duy nhất vì tên có thể được đổi để dễ hiểu hơn.

### 3.2. Danh sách rule và trạng thái

Mỗi rule trong profile cần có trạng thái và cấu hình rõ:

| Trường | Ý nghĩa |
|---|---|
| Rule key | Định danh rule trong engine |
| Enabled | Rule có được thực thi trong profile không |
| Parameters | Tham số cụ thể cho rule |
| Severity override | Mức ưu tiên tùy chỉnh nếu công cụ hỗ trợ |
| Scope/filter | Phạm vi tệp hoặc thành phần áp dụng |
| Rationale | Lý do bật, tắt hoặc thay đổi cấu hình |
| Review date | Ngày cần xem xét lại cấu hình |

Không nên bật tất cả rule mà không đánh giá. Một profile có quá nhiều rule không phù hợp sẽ tạo cảnh báo nhiễu, tăng thời gian phân tích và làm người phát triển bỏ qua những finding quan trọng.

### 3.3. Tham số của rule

Một rule có thể cung cấp tham số để điều chỉnh cách phát hiện. Ví dụ:

- Ngưỡng complexity của hàm.
- Số dòng tối đa được phép trong một hàm.
- Độ sâu lồng nhau.
- Số tham số tối đa.
- Danh sách API hoặc package bị cấm.
- Mẫu tên hoặc đường dẫn được áp dụng.
- Cách xử lý một số framework hoặc wrapper nội bộ.

Giá trị tham số cần có đơn vị, phạm vi và lý do lựa chọn. Khi thay đổi ngưỡng, nhóm cần biết nó tác động đến số lượng finding ra sao và liệu có làm bỏ sót vấn đề hay tạo quá nhiều cảnh báo hay không.

Ví dụ, một rule complexity đặt ngưỡng 15 có thể cảnh báo các hàm có điểm lớn hơn 15. Con số này chỉ minh họa; ngưỡng thực tế cần dựa trên cách tính của công cụ, ngôn ngữ và đặc điểm codebase.

### 3.4. Ví dụ cấu hình minh họa

Cấu trúc dưới đây là mô hình khái niệm, không phải định dạng cấu hình bắt buộc của một công cụ cụ thể:

~~~yaml
profile:
  key: typescript-backend-standard
  name: TypeScript Backend Standard
  language: typescript
  owner: platform-quality
  revision: 4
  purpose: >
    Kiểm soát lỗi lập trình, bảo mật và khả năng bảo trì
    cho các dịch vụ backend TypeScript.

rules:
  - key: unused-variable
    enabled: true

  - key: unsafe-sql-construction
    enabled: true
    severity: critical

  - key: function-complexity
    enabled: true
    parameters:
      max: 15

  - key: legacy-api-usage
    enabled: false
    rationale: >
      Rule đang tạo false positive với wrapper nội bộ;
      sẽ xem xét lại sau khi bổ sung model.

scope:
  repositories:
    - order-service
    - identity-service
  paths:
    include:
      - src/**
    exclude:
      - generated/**
      - vendor/**
~~~

Trong hệ thống thật, cấu trúc field, tên rule và cách gán profile phụ thuộc sản phẩm phân tích. Cần lưu cấu hình theo định dạng được công cụ hỗ trợ và xác minh profile thực sự được engine nạp trước khi dùng làm điều kiện gate.

## 4. Cách lựa chọn rule cho profile

Một profile nên được xây dựng dựa trên rủi ro và mục tiêu của dự án. Số lượng rule lớn không tự động làm profile tốt hơn.

### 4.1. Bắt đầu từ loại vấn đề cần kiểm soát

Có thể chia rule thành các nhóm:

| Nhóm rule | Mục tiêu | Ví dụ |
|---|---|---|
| Bug correctness | Phát hiện lỗi logic có thể gây hành vi sai | So sánh sai kiểu, nhánh không thể chạy, tài nguyên không được đóng |
| Security | Phát hiện mẫu có nguy cơ bị khai thác | SQL injection, XSS, xử lý dữ liệu không tin cậy |
| Reliability | Tăng khả năng chịu lỗi | Xử lý exception, timeout, retry và tài nguyên |
| Maintainability | Giảm chi phí hiểu và sửa mã | Hàm quá phức tạp, code smell, tên khó hiểu |
| Duplication | Phát hiện logic bị sao chép | Khối mã giống nhau vượt tiêu chí |
| Testing | Hỗ trợ đánh giá chất lượng kiểm thử | Thiếu test cho nhánh hoặc thay đổi quan trọng |
| Convention | Duy trì quy ước của nhóm | Quy tắc đặt tên, import và cấu trúc mã |

Không phải mọi nhóm đều do một công cụ hoặc profile xử lý. Ví dụ coverage thường đến từ test runner và công cụ coverage; duplication và complexity có thể đến từ static analyzer; dependency vulnerability có thể do SCA. Cần xác định nguồn metric và nơi quản lý cấu hình tương ứng để tránh nghĩ rằng một quality profile đã bao phủ mọi phép kiểm tra.

### 4.2. Ưu tiên theo rủi ro

Khi chọn rule, nhóm có thể đánh giá theo:

- Mức độ hậu quả nếu vấn đề xảy ra.
- Khả năng khai thác hoặc khả năng gây lỗi.
- Mức độ tiếp cận của mã hoặc dependency.
- Mức phơi lộ của chức năng.
- Độ tin cậy của rule và bằng chứng mà công cụ cung cấp.
- Tần suất thay đổi và lịch sử lỗi của module.
- Chi phí xử lý cảnh báo và thời gian chạy phân tích.

Các rule bảo mật có bằng chứng rõ và liên quan đến đường xử lý dữ liệu không tin cậy thường cần ưu tiên cao. Các rule về style có thể hữu ích cho tính nhất quán, nhưng nếu formatter đã xử lý thì không cần tạo thêm cảnh báo trùng lặp.

### 4.3. Đánh giá chất lượng rule trước khi bật rộng

Trước khi áp dụng rule cho nhiều repository, nên thử trên một tập mã đại diện:

1. Chọn repository có ngôn ngữ, framework và cấu trúc tương tự phạm vi dự kiến.
2. Chạy rule trên baseline hiện tại.
3. Kiểm tra mẫu finding đúng, false positive và trường hợp bị bỏ sót đã biết.
4. Đánh giá thời gian chạy và mức ảnh hưởng đến PR.
5. Điều chỉnh tham số hoặc model framework nếu cần.
6. Ghi lại kết quả thử nghiệm và người phê duyệt.
7. Mở rộng dần sang các repository còn lại.

Một rule tốt cần đưa ra finding có thể xác minh và hướng sửa phù hợp. Nếu rule tạo quá nhiều kết quả không liên quan, cần tìm nguyên nhân cấu hình hoặc phạm vi trước khi bật nó làm điều kiện chặn.

## 5. Phân biệt rule mặc định, rule tùy chỉnh và profile kế thừa

Tùy công cụ, nhóm có thể dùng rule được nhà cung cấp cung cấp, rule tự định nghĩa hoặc profile được xây dựng từ profile nền.

### 5.1. Rule mặc định

Rule mặc định thường được phát triển và cập nhật cùng engine. Ưu điểm là có tài liệu, được kiểm thử trên nhiều codebase và có thể nhận bản sửa khi công cụ nâng cấp.

Nhóm cần theo dõi thay đổi giữa các phiên bản engine vì rule có thể được thêm, đổi cách phân loại, đổi tham số hoặc ngừng hỗ trợ. Một lần nâng cấp có thể làm xuất hiện finding mới dù mã nguồn không thay đổi.

### 5.2. Rule tùy chỉnh

Rule tùy chỉnh phù hợp khi dự án có quy ước hoặc API nội bộ mà bộ rule chung không hiểu. Ví dụ:

- Cấm gọi trực tiếp một API truy cập dữ liệu đã bị thay thế.
- Yêu cầu một wrapper chuẩn khi gọi dịch vụ ngoài.
- Kiểm tra cách ghi log theo chính sách dữ liệu.
- Yêu cầu một số annotation hoặc cấu trúc trong module nghiệp vụ.

Rule tùy chỉnh cần được kiểm thử như mã phần mềm. Cần có ví dụ mã hợp lệ, mã không hợp lệ, trường hợp biên và kiểm tra false positive. Rule không nên dựa trên biểu thức tìm kiếm đơn giản nếu cần hiểu cú pháp, kiểu hoặc luồng dữ liệu; trong trường hợp đó nên dùng cơ chế AST hoặc API mở rộng phù hợp của analyzer.

### 5.3. Profile kế thừa

Một số hệ thống cho phép profile con kế thừa rule từ profile cha. Cách này giúp chia sẻ chuẩn chung:

- Profile nền bật các rule bắt buộc cho mọi dự án.
- Profile backend bổ sung rule liên quan đến dịch vụ và truy cập dữ liệu.
- Profile bảo mật cao bổ sung rule nghiêm ngặt cho khu vực nhạy cảm.
- Profile theo framework thêm rule hiểu các API đặc thù.

Nếu dùng kế thừa, cần quy định rõ profile con có thể bật/tắt rule cha hay chỉ bổ sung rule. Cũng cần tránh chuỗi kế thừa quá sâu khiến khó xác định một rule cuối cùng được bật vì cấu hình nào.

Một cách tổ chức đơn giản là giữ profile nền ngắn và ổn định, còn profile chuyên biệt chỉ bổ sung những khác biệt có lý do.

## 6. Severity, loại vấn đề và cách xử lý finding

Rule có thể gắn với mức độ nghiêm trọng mặc định, nhưng nhóm cần phân biệt severity của finding với quyết định chặn merge.

### 6.1. Phân loại finding

Tùy công cụ, finding có thể được chia thành:

- **Bug:** mẫu mã có khả năng tạo hành vi sai.
- **Vulnerability:** điểm yếu có thể bị khai thác.
- **Security hotspot:** đoạn mã cần người có chuyên môn xem xét để xác định có rủi ro thật hay không.
- **Code smell:** cấu trúc có thể làm tăng chi phí bảo trì hoặc gây lỗi trong tương lai.
- **Duplication finding:** khối mã trùng lặp vượt tiêu chí.
- **Metric finding:** chỉ số như complexity hoặc coverage không đạt ngưỡng đã đặt.

Các loại này không nên bị gom thành một trạng thái duy nhất. Một security hotspot có thể cần review thủ công trước khi kết luận; một bug nghiêm trọng có thể cần chặn ngay; một code smell nhỏ có thể được đưa vào backlog.

### 6.2. Severity không phải là quality gate

Severity mô tả mức hậu quả hoặc độ ưu tiên của một finding theo mô hình công cụ. Quality gate là tập điều kiện áp dụng cho kết quả phân tích.

Ví dụ, nhóm có thể đặt chính sách:

- Finding bảo mật nghiêm trọng mới đã xác nhận phải được xử lý trước merge.
- Security hotspot cần review và có kết luận.
- Code smell mới ở mức thấp có thể được ghi nhận nhưng không chặn.
- Coverage của mã mới cần đạt mục tiêu.
- Duplication mới không được vượt ngưỡng đã thống nhất.

Cách phân loại này giúp nhóm phản ứng tương xứng với rủi ro. Không nên mặc định mọi finding mức thấp đều không quan trọng; một cảnh báo nhỏ trong đường xác thực hoặc phân quyền có thể cần xem xét sớm hơn một cảnh báo có điểm cao nhưng không áp dụng cho môi trường thực tế.

### 6.3. Quản lý false positive và ngoại lệ

Một finding có thể được đánh dấu false positive khi bằng chứng cho thấy rule nhận diện nhầm hoặc không hiểu đúng ngữ cảnh. Một số finding có thể được chấp nhận có điều kiện nếu nhóm hiểu rủi ro và có quyết định quản lý phù hợp.

Ngoại lệ nên ghi:

- Finding ID và rule key.
- Vị trí hoặc phạm vi áp dụng.
- Bằng chứng và lý do kỹ thuật.
- Trạng thái: false positive, accepted risk hoặc trạng thái tương đương của công cụ.
- Người chịu trách nhiệm hoặc người phê duyệt.
- Ngày tạo và thời hạn xem xét lại.
- Điều kiện khiến ngoại lệ phải được mở lại.

Tránh tắt rule trên toàn profile chỉ vì một vài false positive. Nếu vấn đề đến từ wrapper nội bộ hoặc framework, hãy cân nhắc bổ sung model để analyzer hiểu đúng cách sử dụng.

## 7. Xây dựng và vận hành profile theo vòng đời

Quality profile cần được quản lý như một cấu hình có ảnh hưởng đến toàn bộ quy trình phát triển. Mỗi thay đổi có thể làm số finding thay đổi, ảnh hưởng thời gian CI và thay đổi điều kiện merge.

### 7.1. Quy trình xây dựng ban đầu

Một quy trình có thể gồm:

1. **Xác định phạm vi:** ngôn ngữ, repository, framework, module và mức rủi ro.
2. **Chọn mục tiêu:** bug, security, maintainability, duplication hoặc quy ước cần kiểm soát.
3. **Chọn rule:** ưu tiên rule có độ tin cậy và hướng sửa rõ.
4. **Cấu hình tham số:** đặt ngưỡng phù hợp với codebase và chính sách nhóm.
5. **Chạy thử baseline:** thu thập finding trên mã hiện tại.
6. **Hiệu chỉnh:** xem false positive, thời gian chạy và các vấn đề bị bỏ sót đã biết.
7. **Phê duyệt:** xác định chủ sở hữu, revision và ngày áp dụng.
8. **Gán profile:** liên kết profile với phạm vi dự án đã xác định.
9. **Theo dõi:** quan sát chất lượng finding và ảnh hưởng tới PR/CI.

Không nên bật một profile nghiêm ngặt cho tất cả repository ngay sau khi tạo. Chạy thử trên tập đại diện giúp phát hiện rule không phù hợp trước khi nó ảnh hưởng diện rộng.

### 7.2. Thay đổi profile có kiểm soát

Khi bật thêm rule, đổi severity hoặc thay tham số, cần ghi lại:

- Rule nào được thêm, bỏ hoặc thay đổi.
- Lý do thay đổi.
- Số finding dự kiến tăng hoặc giảm.
- Repository và module chịu ảnh hưởng.
- Cách xử lý finding mới phát sinh từ baseline.
- Người phê duyệt và thời điểm có hiệu lực.

Profile nên được lưu trong hệ thống quản lý cấu hình hoặc cơ chế version control phù hợp. Nếu công cụ chỉ lưu profile trên máy chủ, cần có quy trình export, backup hoặc ghi nhận revision để có thể tái tạo cấu hình.

### 7.3. Phiên bản hóa và khả năng tái lập

Một báo cáo phân tích cần gắn với:

- Commit hoặc revision mã nguồn.
- Phiên bản engine/analyzer.
- Profile key và revision.
- Phiên bản rule set nếu có.
- Tham số và phạm vi phân tích.
- Thời điểm chạy và môi trường.

Nếu cùng một commit được phân tích bằng hai revision profile khác nhau, kết quả có thể khác nhau. Việc lưu metadata giúp nhóm hiểu sự thay đổi đến từ mã nguồn hay cấu hình.

Khi nâng cấp engine, nên kiểm tra các rule mới, rule đã thay đổi và rule bị loại bỏ. Không nên âm thầm thay profile đang dùng ở nhiều dự án nếu thay đổi đó làm gate chuyển trạng thái hàng loạt mà chưa có đánh giá.

## 8. Gán profile và tích hợp với commit, PR và CI

Profile cần được gán rõ cho dự án để kết quả không phụ thuộc vào lựa chọn ngẫu nhiên của người chạy.

### 8.1. Luồng áp dụng

~~~mermaid
flowchart TD
    A[Repository hoặc module được đăng ký] --> B[Xác định ngôn ngữ và rủi ro]
    B --> C[Chọn quality profile]
    C --> D[Engine nạp rule và tham số]
    D --> E[Phân tích mã và tạo finding]
    E --> F[Đính finding vào commit hoặc PR]
    F --> G[Quality gate đánh giá kết quả]
    G --> H{Đạt điều kiện?}
    H -- Có --> I[Cho phép bước tiếp theo]
    H -- Không --> J[Hiển thị finding và hướng xử lý]
    J --> K[Sửa mã hoặc xử lý ngoại lệ]
    K --> E
~~~

Profile có thể được chọn thủ công theo project hoặc tự gán dựa trên ngôn ngữ và loại repository. Nếu tự động gán, quy tắc ánh xạ cần rõ ràng và có thể kiểm tra lại. Repository đa ngôn ngữ có thể cần nhiều profile cùng chạy trên các phần mã tương ứng.

### 8.2. Trước commit

Ở máy lập trình viên, có thể chạy một tập rule nhanh hoặc lint cục bộ để nhận phản hồi sớm. Các rule tốn thời gian hoặc cần thông tin toàn dự án có thể được để cho CI.

Cấu hình local nên tương thích với profile trung tâm. Nếu mỗi người dùng một bộ rule khác nhau, lỗi có thể chỉ xuất hiện khi PR chạy trên CI và làm giảm niềm tin vào quy trình.

### 8.3. Trong pull request

PR là nơi phù hợp để phân tích phần thay đổi và gắn finding vào dòng mã liên quan. Báo cáo nên cho biết:

- Rule nào phát hiện vấn đề.
- Vị trí và đoạn mã liên quan.
- Vì sao mẫu mã có rủi ro.
- Severity và loại finding.
- Hướng sửa hoặc liên kết tài liệu.
- Finding là mới hay đã tồn tại từ baseline.
- Quality gate đạt hay không đạt và điều kiện nào bị vi phạm.

Người review có thể dùng profile để hiểu chuẩn chất lượng mà thay đổi cần đáp ứng. Khi profile thay đổi, PR cần biết revision nào đã được sử dụng để tránh kết quả không thể giải thích.

### 8.4. Trong CI trên nhánh chính

CI thường chạy phạm vi rộng hơn PR để đánh giá toàn bộ trạng thái tích hợp. Có thể chạy thêm rule cần call graph đầy đủ, kiểm tra liên module hoặc phân tích dependency.

Kết quả nên được lưu theo commit/build. Nếu nhánh chính có finding mới nghiêm trọng, nhóm cần xác định thay đổi gây ra, khôi phục trạng thái đạt và cập nhật profile nếu vấn đề đến từ cấu hình không phù hợp.

## 9. Kết hợp quality profile với các chỉ số chất lượng

Profile có thể bật rule phân tích cấu trúc mã và phát hiện vấn đề. Một số chỉ số lại được tạo bởi các công cụ khác, vì vậy cần phân biệt nguồn dữ liệu.

| Chỉ số | Nguồn thường gặp | Cách profile hoặc cấu hình liên quan |
|---|---|---|
| Coverage | Test runner và coverage collector | Cấu hình phạm vi đo, loại coverage, exclusion và ngưỡng gate |
| Duplication | Static analyzer hoặc clone detector | Bật rule/phân tích clone, đặt phạm vi và ngưỡng |
| Complexity | Static analyzer | Bật rule complexity và cấu hình ngưỡng cảnh báo |
| Bug và code smell | Static analyzer | Bật rule theo ngôn ngữ và nhóm vấn đề |
| Vulnerability | SAST, SCA hoặc công cụ bảo mật chuyên biệt | Chọn rule và chính sách severity phù hợp |
| Secret | Secret scanner | Cấu hình pattern, đường dẫn và xử lý ngoại lệ |

Quality profile có thể điều khiển rule complexity nhưng coverage thường cần cấu hình ở test runner và bước thu thập báo cáo. Quality gate có thể đọc kết quả từ nhiều nguồn nếu nền tảng hỗ trợ tích hợp.

Ví dụ, một PR có thể được đánh giá bằng các điều kiện:

- Test bắt buộc thành công.
- Coverage của mã mới đạt ngưỡng.
- Không có vulnerability nghiêm trọng mới.
- Duplication mới không vượt ngưỡng.
- Hàm mới không vượt mức complexity cần review bổ sung.

Các điều kiện trên là chính sách gate. Profile cung cấp rule và tham số để tạo ra một phần bằng chứng cho các điều kiện đó.

## 10. Ví dụ: xây dựng profile cho dịch vụ backend

Giả sử nhóm có hai repository TypeScript: order-service và identity-service. Cả hai dùng cùng chuẩn cơ bản nhưng dịch vụ identity xử lý xác thực và thông tin nhạy cảm nên cần thêm rule bảo mật.

Có thể thiết kế:

| Nhóm | Profile backend nền | Profile identity bổ sung |
|---|---|---|
| Correctness | Bật | Kế thừa |
| Promise/exception handling | Bật | Kế thừa |
| Complexity | Bật, ngưỡng theo chuẩn nhóm | Kế thừa hoặc điều chỉnh có lý do |
| SQL/input handling | Bật | Bật nghiêm ngặt hơn nếu phù hợp |
| Authentication/session | Rule chung | Bổ sung rule theo framework và policy |
| Secret handling | Bật kiểm tra phù hợp | Bổ sung kiểm tra khu vực nhạy cảm |
| Logging sensitive data | Bật rule chung | Bổ sung rule về dữ liệu định danh |
| Test coverage | Đọc báo cáo từ test runner | Gate có thể đặt mục tiêu riêng cho mã xác thực |

Quy trình áp dụng:

1. Chạy profile backend nền trên cả hai repository để thu baseline.
2. Chọn một tập finding đại diện và xác minh rule hoạt động đúng.
3. Thử profile bổ sung trên identity-service.
4. Xem xét false positive, các API wrapper nội bộ và thời gian chạy.
5. Điều chỉnh tham số và ghi lại revision.
6. Gán profile chính thức cho repository.
7. Kết nối kết quả với PR và quality gate.
8. Theo dõi finding mới, ngoại lệ và xu hướng chất lượng.

Không cần tạo một profile hoàn toàn mới cho mọi repository. Nếu khác biệt chỉ nằm ở một vài rule, profile nền kết hợp cấu hình bổ sung có thể giảm trùng lặp. Nếu hai hệ thống có kiến trúc và rủi ro khác hẳn, profile độc lập có thể dễ quản lý hơn.

## 11. Quản trị quyền thay đổi và trách nhiệm sở hữu profile

Profile ảnh hưởng đến hàng loạt PR và quyết định merge. Vì vậy, quyền chỉnh sửa cần được kiểm soát như quyền thay đổi chính sách kỹ thuật.

Một mô hình trách nhiệm có thể gồm:

- **Platform/quality owner:** quản lý profile nền, rule bắt buộc và quy trình nâng cấp.
- **Security owner:** tư vấn hoặc phê duyệt thay đổi rule bảo mật quan trọng.
- **Repository maintainer:** đề xuất điều chỉnh phù hợp với đặc thù repository.
- **Developer:** phản hồi false positive, đề xuất rule mới và xử lý finding.
- **Reviewer:** xác minh lý do ngoại lệ và tác động của thay đổi profile.

Các thay đổi có ảnh hưởng rộng nên có review và thông báo trước. Tránh cho phép mỗi repository tự tắt rule bảo mật bắt buộc mà không lưu lý do hoặc không có người phê duyệt.

Profile cần có lịch rà soát định kỳ. Rule không còn phù hợp, rule bị thay thế hoặc rule thường xuyên tạo cảnh báo nhiễu cần được đánh giá lại. Khi framework hoặc kiến trúc thay đổi, profile cũng cần được cập nhật để giữ độ bao phủ.

## 12. Những lỗi thường gặp khi quản lý quality profile

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Bật mọi rule mặc định | Nhiều cảnh báo không phù hợp, khó ưu tiên | Chọn rule theo ngôn ngữ, framework và rủi ro |
| Dùng một profile cho mọi loại repository | Rule không phù hợp với cấu trúc hoặc nghiệp vụ | Có profile nền và profile chuyên biệt khi cần |
| Không lưu revision | Khó giải thích vì sao cùng commit có kết quả khác | Version hóa profile và ghi metadata phân tích |
| Thay đổi profile trực tiếp mà không review | Gate có thể đổi trạng thái hàng loạt | Review, chạy thử baseline và thông báo trước |
| Tắt rule vì false positive đơn lẻ | Mất khả năng phát hiện các vấn đề thật | Điều chỉnh scope, tham số hoặc model framework |
| Nhầm profile với quality gate | Không rõ rule nào tìm vấn đề và điều kiện nào chặn merge | Tách cấu hình phân tích khỏi chính sách gate |
| Không gán profile rõ ràng | Repository có thể dùng cấu hình không nhất quán | Gán theo phạm vi và xác minh profile hiệu lực |
| Không xem xét rule sau nâng cấp engine | Finding thay đổi mà không rõ nguyên nhân | Kiểm tra rule mới, thay đổi và rule bị loại bỏ |
| Không có chủ sở hữu | Profile lỗi thời và ngoại lệ kéo dài | Chỉ định owner và lịch rà soát |

## 13. Checklist xây dựng và vận hành quality profile

- [ ] Mỗi profile có key, tên, ngôn ngữ, mục đích, owner và revision.
- [ ] Phạm vi repository, module và loại mã được xác định rõ.
- [ ] Rule được chọn theo rủi ro, framework và khả năng phát hiện của công cụ.
- [ ] Mỗi rule có trạng thái bật/tắt và tham số được ghi nhận.
- [ ] Các rule tùy chỉnh có test cho mã hợp lệ, không hợp lệ và trường hợp biên.
- [ ] Profile được chạy thử trên baseline trước khi áp dụng rộng.
- [ ] False positive được phân tích và xử lý theo phạm vi hẹp.
- [ ] Profile nền và profile chuyên biệt có quan hệ kế thừa rõ ràng nếu sử dụng.
- [ ] Thay đổi profile có review, revision và ghi chú.
- [ ] Báo cáo phân tích ghi nhận commit, engine và profile revision.
- [ ] Profile được gán rõ cho repository hoặc module.
- [ ] Finding được phân loại theo loại vấn đề và severity.
- [ ] Quality gate được cấu hình riêng và giải thích điều kiện không đạt.
- [ ] Coverage, duplication và complexity có nguồn đo và phạm vi rõ.
- [ ] Ngoại lệ có lý do, người chịu trách nhiệm và ngày xem xét lại.
- [ ] Có lịch rà soát rule, profile và tác động sau nâng cấp công cụ.

Quality profile là nền tảng để áp dụng một chuẩn phân tích nhất quán cho từng phạm vi mã. Khi rule được chọn theo rủi ro, tham số có lý do, profile được version hóa và kết quả được nối với PR/CI, nhóm có thể phát hiện vấn đề sớm mà vẫn kiểm soát được cảnh báo nhiễu. Tách rõ rule, quality profile, finding và quality gate giúp mọi người hiểu hệ thống đang kiểm tra điều gì, kết quả có ý nghĩa ra sao và điều kiện nào cần được đáp ứng trước khi thay đổi tiếp tục.

