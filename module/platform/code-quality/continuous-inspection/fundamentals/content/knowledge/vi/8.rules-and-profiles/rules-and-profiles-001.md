# Quy tắc phân tích gồm điều kiện phát hiện, mô tả và cách khắc phục

Trong continuous inspection, rule là đơn vị mô tả một mẫu mã, hành vi hoặc điều kiện chất lượng mà công cụ cần kiểm tra. Rule giúp chuyển một kỳ vọng kỹ thuật thành tiêu chí có thể áp dụng lặp lại trên commit, pull request và CI. Khi scanner phát hiện một đoạn mã khớp điều kiện của rule, nó tạo finding để lập trình viên xem xét, hiểu rủi ro và chọn cách khắc phục.

Một rule hữu ích cần trả lời rõ ba câu hỏi: **Điều kiện nào khiến công cụ phát hiện vấn đề? Vì sao vấn đề đó đáng quan tâm? Người phát triển nên làm gì để xử lý?** Nếu chỉ có một thông báo ngắn mà không nêu điều kiện, ngữ cảnh và hướng khắc phục, người nhận khó xác minh cảnh báo và dễ xử lý sai nguyên nhân.

## 1. Rule là gì và hoạt động ở đâu?

Rule phân tích mô tả một điều kiện có thể kiểm tra trong mã hoặc cấu hình. Điều kiện có thể dựa trên cú pháp, cấu trúc chương trình, luồng dữ liệu, cách gọi API, chỉ số hoặc chính sách của dự án. Scanner áp dụng các rule đang được bật trong quality profile phù hợp với ngôn ngữ và phạm vi phân tích.

Luồng khái quát:

~~~text
Mã nguồn và cấu hình dự án
          |
          v
Scanner nhận diện ngôn ngữ, tệp và cấu trúc
          |
          v
Quality profile chọn các rule đang bật
          |
          v
Rule kiểm tra điều kiện phát hiện
          |
          v
Finding: vị trí + mô tả + bằng chứng + mức độ
          |
          v
Lập trình viên xác minh và khắc phục
          |
          v
Phân tích lại trên commit mới
~~~

Rule thường gắn với một hoặc nhiều ngôn ngữ, loại tệp hay framework. Một rule phát hiện cách xử lý ngoại lệ trong Java không nhất thiết áp dụng được cho JavaScript. Một rule kiểm tra cấu hình quyền truy cập có thể cần hiểu schema của nền tảng triển khai. Phạm vi áp dụng phải được mô tả rõ để tránh hiểu rằng mọi rule đều kiểm tra mọi tệp.

Rule không phải là kết luận rằng chương trình chắc chắn có lỗi trong mọi trường hợp. Nó là một phép kiểm tra dựa trên mô hình và điều kiện đã định nghĩa. Người phát triển cần xem ngữ cảnh, xác minh khả năng kích hoạt và đánh giá tác động trước khi quyết định sửa, chuyển trạng thái hoặc yêu cầu xem xét thêm.

## 2. Cấu trúc của một rule tốt

Một rule nên có đủ thông tin để công cụ phát hiện nhất quán và để người đọc hiểu, xác minh, khắc phục finding.

| Thành phần | Nội dung cần có | Câu hỏi được trả lời |
| --- | --- | --- |
| Rule ID | Mã định danh ổn định, duy nhất trong phạm vi công cụ hoặc bộ rule. | Finding đến từ rule nào? |
| Tên rule | Tiêu đề ngắn, diễn đạt hành vi hoặc vấn đề. | Vấn đề đang được nói tới là gì? |
| Mục đích | Lý do rule tồn tại và rủi ro muốn giảm. | Vì sao nhóm cần kiểm tra điều này? |
| Điều kiện phát hiện | Mẫu cú pháp, cấu trúc, luồng dữ liệu hoặc điều kiện logic được kiểm tra. | Khi nào scanner tạo finding? |
| Phạm vi áp dụng | Ngôn ngữ, framework, loại tệp, phiên bản hoặc ngữ cảnh hỗ trợ. | Rule có áp dụng cho đoạn mã này không? |
| Mô tả | Giải thích vấn đề, nguyên nhân thường gặp và hậu quả có thể xảy ra. | Điều gì có thể sai và vì sao? |
| Bằng chứng | Vị trí, đoạn mã, code flow, tham số hoặc dữ liệu liên quan. | Scanner dựa vào đâu để cảnh báo? |
| Mức độ | Severity hoặc phân loại ưu tiên theo quy ước của công cụ. | Hậu quả tiềm tàng nghiêm trọng tới đâu? |
| Cách khắc phục | Các bước hoặc mẫu sửa an toàn, có thể áp dụng trong ngữ cảnh phù hợp. | Người phát triển nên làm gì tiếp theo? |
| Tham chiếu | Tài liệu ngôn ngữ, API, tiêu chuẩn hoặc hướng dẫn nội bộ. | Có thể tìm hiểu sâu hơn ở đâu? |
| Ngoại lệ và giới hạn | Trường hợp hợp lệ, giới hạn phân tích hoặc cách xử lý false positive. | Khi nào cần xem xét thêm? |

Tên rule và message nên cụ thể. Ví dụ, “Kiểm tra mã” không cho biết người đọc cần chú ý điều gì. “Không đóng tài nguyên trong mọi nhánh thoát” giúp người phát triển hình dung vấn đề và tìm đúng đoạn mã hơn.

Rule ID nên ổn định qua các phiên bản nếu ý nghĩa không đổi. Nếu điều kiện phát hiện thay đổi đáng kể hoặc rule được thay bằng một khái niệm khác, cần ghi nhận phiên bản hoặc quan hệ thay thế để người dùng hiểu lịch sử finding.

## 3. Điều kiện phát hiện: scanner tìm thấy điều gì?

Điều kiện phát hiện là phần kỹ thuật cốt lõi của rule. Nó xác định mẫu nào được coi là đáng cảnh báo và phạm vi nào được kiểm tra. Một rule quá rộng có thể tạo nhiều finding không hữu ích; một rule quá hẹp có thể bỏ sót biến thể quan trọng.

### 3.1. Rule dựa trên cú pháp và cấu trúc

Nhóm rule này kiểm tra cấu trúc có thể nhận diện trực tiếp trong mã, chẳng hạn:

- Một câu lệnh hoặc API cụ thể được sử dụng.
- Một biến được khai báo nhưng không dùng.
- Một nhánh điều kiện luôn đúng hoặc luôn sai.
- Một khối mã có quá nhiều nhánh lồng nhau.
- Một tài nguyên được mở nhưng không có thao tác đóng tương ứng trong cấu trúc được nhận diện.

Ưu điểm là có thể chạy nhanh và cho vị trí finding rõ ràng. Hạn chế là cú pháp giống nhau chưa chắc có cùng ý nghĩa. Một lệnh có thể hợp lệ trong một framework hoặc ngữ cảnh nhất định nhưng nguy hiểm trong ngữ cảnh khác.

### 3.2. Rule dựa trên ngữ nghĩa và kiểu dữ liệu

Rule ngữ nghĩa sử dụng thông tin về kiểu, biểu thức, lời gọi hàm và cấu trúc chương trình để hiểu cách mã hoạt động. Ví dụ, scanner có thể nhận diện một giá trị nullable được truyền vào hàm yêu cầu giá trị không null, hoặc phát hiện một kết quả bất đồng bộ không được chờ theo quy tắc của framework.

Các rule này thường cần compiler metadata, symbol resolution hoặc mô hình thư viện. Kết quả có thể chính xác hơn rule chỉ dựa trên chuỗi văn bản, nhưng phụ thuộc vào khả năng phân tích ngôn ngữ, cấu hình build và phiên bản framework.

### 3.3. Rule dựa trên luồng dữ liệu

Rule data-flow theo dõi dữ liệu từ nguồn đến điểm sử dụng. Một số rule bảo mật tìm dữ liệu không tin cậy đi tới thao tác nhạy cảm mà thiếu validation hoặc sanitization phù hợp.

Các khái niệm thường gặp:

- **Source:** nơi dữ liệu đi vào, như HTTP request, message, file hoặc biến môi trường.
- **Propagation:** các bước dữ liệu đi qua biến, hàm và thành phần.
- **Sanitizer/validator:** thao tác làm sạch hoặc xác thực dữ liệu trong một ngữ cảnh cụ thể.
- **Sink:** nơi dữ liệu được sử dụng trong thao tác nhạy cảm, như truy vấn, lệnh, truy cập file hoặc phản hồi trình duyệt.

Một rule cần biết loại sanitizer nào phù hợp với sink. Escape cho HTML không tự động bảo vệ dữ liệu khi đưa vào SQL; validation theo định dạng cũng không thay thế parameterized query. Vì vậy, điều kiện phát hiện phải xét ngữ cảnh sử dụng, không chỉ tìm một hàm có tên “sanitize”.

### 3.4. Rule dựa trên chỉ số và ngưỡng

Một số rule tạo finding khi metric vượt ngưỡng, chẳng hạn complexity của hàm cao hơn giới hạn, số tham số quá nhiều hoặc một cấu trúc vượt quy ước maintainability của nhóm.

Ngưỡng cần phù hợp với ngôn ngữ, framework và đặc điểm dự án. Giá trị vượt ngưỡng là tín hiệu để review, không tự động chứng minh đoạn mã phải được chia nhỏ. Người phát triển cần cân nhắc trách nhiệm nghiệp vụ, khả năng đọc hiểu và cách kiểm thử trước khi tái cấu trúc.

### 3.5. Rule cấu hình và hạ tầng

Rule có thể kiểm tra tài nguyên cấu hình như manifest triển khai, pipeline CI, Dockerfile, Infrastructure as Code hoặc tệp cấu hình ứng dụng. Ví dụ, rule có thể phát hiện quyền truy cập quá rộng, cấu hình TLS không phù hợp, secret được ghi trực tiếp hoặc một job triển khai thiếu bước kiểm tra bắt buộc.

Những rule này thường cần schema hoặc mô hình riêng cho định dạng. Không nên áp dụng ngưỡng complexity của mã nguồn lên một tệp khai báo thuần túy; hãy dùng rule về schema, policy, quyền và giá trị cấu hình.

## 4. Mô tả finding phải giải thích vấn đề và hậu quả

Phần mô tả nên giải thích:

1. Hành vi nào đã được phát hiện.
2. Vì sao hành vi đó có thể gây lỗi hoặc làm tăng rủi ro.
3. Điều kiện nào khiến vấn đề xảy ra.
4. Phạm vi và giới hạn của kết luận.

Tránh dùng mô tả chung như “đây là cách viết không tốt”. Hãy nêu cụ thể hậu quả có thể có. Ví dụ: “Nếu luồng xử lý thoát trước khi đóng stream, tài nguyên có thể bị giữ lại và làm cạn pool khi có nhiều yêu cầu đồng thời.”

Mô tả cần phân biệt lỗi chắc chắn theo điều kiện của rule với rủi ro phụ thuộc ngữ cảnh. Nếu scanner chỉ phát hiện một security hotspot cần review, thông báo phải nói rõ đây là vị trí cần đánh giá bảo mật, không mặc định rằng đã xác nhận vulnerability.

### Ví dụ: sử dụng dữ liệu đầu vào trong truy vấn

**Tên rule:** Không nối trực tiếp dữ liệu không tin cậy vào câu truy vấn.

**Mục đích:** Giảm nguy cơ dữ liệu đầu vào làm thay đổi cấu trúc câu truy vấn.

**Điều kiện phát hiện minh họa:**

- Dữ liệu từ nguồn không tin cậy được truyền tới thao tác thực thi truy vấn.
- Dữ liệu được nối vào chuỗi truy vấn hoặc cấu trúc câu lệnh.
- Không có cơ chế tham số hóa được scanner nhận diện trên đường đi.

**Mô tả:** Nếu dữ liệu đầu vào có thể điều khiển một phần cú pháp truy vấn, người gọi có thể làm thay đổi ý nghĩa câu lệnh. Hậu quả phụ thuộc quyền của tài khoản truy cập dữ liệu và loại thao tác được thực thi.

**Bằng chứng:** Scanner đánh dấu biến đầu vào, các bước truyền qua service và điểm thực thi truy vấn. Người review cần mở toàn bộ code flow và xác minh các bước kiểm soát ở những lớp liên quan.

Ví dụ mã minh họa:

~~~javascript
// Mẫu có rủi ro: dữ liệu đầu vào được nối vào câu truy vấn.
const sql = "SELECT * FROM users WHERE email = '" + email + "'";
database.execute(sql);

// Mẫu an toàn hơn: dùng tham số theo API của thư viện.
database.execute(
  "SELECT * FROM users WHERE email = ?",
  [email]
);
~~~

Ví dụ chỉ minh họa nguyên tắc. Cú pháp tham số hóa thực tế phụ thuộc thư viện cơ sở dữ liệu. Với một framework có query builder, cần dùng đúng API và xác minh cách nó truyền tham số xuống driver.

## 5. Cách khắc phục phải khả thi và có thể kiểm chứng

Hướng dẫn remediation nên chỉ ra hành động giúp loại bỏ nguyên nhân hoặc giảm rủi ro. Một hướng dẫn tốt không chỉ nói “sửa đoạn mã” hay “làm theo best practice”.

Có thể trình bày theo cấu trúc:

- **Hành động chính:** thay đổi điều gì.
- **Cách thực hiện:** API, cấu trúc hoặc mẫu triển khai phù hợp.
- **Điểm cần giữ:** hành vi nghiệp vụ hoặc hợp đồng cần được bảo toàn.
- **Cách xác minh:** test, build, scanner hoặc kiểm tra thủ công nào chứng minh việc sửa có hiệu quả.
- **Ngoại lệ:** trường hợp hợp lệ cần đánh giá hoặc tài liệu hóa.

Ví dụ theo loại vấn đề:

| Vấn đề | Hướng khắc phục | Cách xác minh |
| --- | --- | --- |
| Dữ liệu không tin cậy được nối vào truy vấn | Dùng parameterized query hoặc API an toàn tương đương; xác minh mọi đường gọi liên quan. | Unit/integration test với dữ liệu đặc biệt và phân tích lại data flow. |
| Tài nguyên không được đóng | Dùng cơ chế quản lý vòng đời như try/finally, context manager hoặc construct tương ứng của ngôn ngữ. | Kiểm tra mọi nhánh thoát và chạy test cho cả thành công lẫn lỗi. |
| Giá trị có thể null chưa được xử lý | Xác thực trước khi sử dụng, biểu diễn trạng thái optional rõ ràng hoặc cung cấp nhánh xử lý phù hợp. | Test với cả giá trị có và không có; kiểm tra kiểu và phân tích lại. |
| Hàm có complexity cao | Tách trách nhiệm theo ý nghĩa nghiệp vụ, làm rõ điều kiện và giảm lồng nhánh khi có lợi cho khả năng hiểu. | Chạy test hồi quy và xem lại complexity cùng tính dễ đọc. |
| Dependency có phiên bản bị ảnh hưởng | Nâng cấp package hoặc áp dụng bản vá được nhà cung cấp xác nhận; cập nhật lockfile. | Build, test, kiểm tra dependency graph và chạy lại dependency scan. |
| Cấu hình quyền quá rộng | Thu hẹp quyền theo nguyên tắc tối thiểu và xác định đúng principal cần truy cập. | Validate manifest/policy và kiểm tra quyền trong môi trường phù hợp. |

Không nên đưa một cách sửa duy nhất nếu có nhiều phương án phụ thuộc ngữ cảnh. Hãy nêu nguyên tắc an toàn, chỉ ra lựa chọn phổ biến và cảnh báo những cách sửa có thể làm thay đổi hành vi nghiệp vụ.

## 6. Severity, loại issue và độ tin cậy

Severity mô tả mức độ nghiêm trọng tiềm tàng theo thang của công cụ hoặc chính sách nhóm. Nó không đồng nghĩa với xác suất xảy ra, độ chắc chắn của finding hay mức độ dễ khai thác.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Issue type | Đây là loại vấn đề gì? | Bug, vulnerability, code smell, security hotspot. |
| Severity | Nếu vấn đề xảy ra, hậu quả nghiêm trọng tới đâu theo định nghĩa? | Blocker, Critical, Major hoặc thang riêng của công cụ. |
| Confidence | Scanner chắc chắn đến mức nào rằng điều kiện rule thực sự khớp? | Finding dựa trên code flow đầy đủ hoặc chỉ dựa trên mẫu cú pháp. |
| Exploitability/reachability | Đường gây hại có thể được kích hoạt trong ngữ cảnh nào? | Endpoint có công khai không; package có được gọi không? |
| Priority | Nhóm nên xử lý trước việc nào? | Kết hợp severity, exposure, impact, khả năng sửa và yêu cầu vận hành. |

Không tự suy ra một mức severity chuẩn cho mọi công cụ. Khi chuyển rule giữa các nền tảng, hãy ánh xạ theo định nghĩa và chính sách đã thống nhất. Một rule có severity cao nhưng confidence thấp vẫn cần điều tra; một finding có confidence cao nhưng tác động nhỏ vẫn cần được xử lý theo ưu tiên phù hợp.

## 7. Rule được tổ chức trong quality profile như thế nào?

Rule mô tả phép kiểm tra riêng lẻ. Quality profile là tập rule được bật cho một ngôn ngữ hoặc phạm vi dự án, kèm cấu hình và tham số áp dụng. Vì vậy, một rule tồn tại trong thư viện công cụ chưa chắc đã được chạy trên dự án.

Profile có thể quyết định:

- Rule nào được bật hoặc tắt.
- Mức severity hoặc mức ưu tiên theo khả năng cấu hình của nền tảng.
- Tham số của rule, như ngưỡng complexity.
- Ngôn ngữ hoặc phiên bản framework được áp dụng.
- Quy ước phân tích riêng cho nhóm hoặc dự án.

Ví dụ minh họa profile:

~~~yaml
quality_profile:
  name: backend-service
  language: java
  rules:
    - id: resource-must-be-closed
      enabled: true
      severity: major
    - id: avoid-empty-catch
      enabled: true
      severity: critical
    - id: method-complexity-limit
      enabled: true
      parameters:
        max_complexity: 12
    - id: legacy-style-rule
      enabled: false
~~~

Đây là cấu trúc khái niệm, không phải cú pháp của một sản phẩm cụ thể. Tên rule, tham số và severity phải theo scanner đang sử dụng.

Profile cần được quản lý như cấu hình kỹ thuật có ảnh hưởng tới kết quả CI. Thay đổi profile có thể làm số issue tăng hoặc giảm dù source không đổi. Nhóm nên review thay đổi, ghi phiên bản và thông báo thời điểm áp dụng để reviewer hiểu sự khác biệt giữa các lần phân tích.

Không nên bật mọi rule chỉ vì công cụ cung cấp chúng. Hãy chọn rule phù hợp với ngôn ngữ, rủi ro, kiến trúc và năng lực xử lý cảnh báo. Một profile hữu ích tạo ra phản hồi có thể hành động và nhất quán với tiêu chuẩn của nhóm.

## 8. Quy trình đọc và xử lý một finding

Khi một finding xuất hiện trong pull request, có thể làm theo quy trình:

### Bước 1: Xác nhận finding thuộc đúng revision

Kiểm tra project, branch, commit SHA, analysis ID và vị trí mã. Đảm bảo finding được tạo từ commit đang review, không phải kết quả cũ.

### Bước 2: Đọc rule và điều kiện phát hiện

Mở rule ID, xem ngôn ngữ/phạm vi hỗ trợ, điều kiện kích hoạt, giới hạn và ví dụ. Xác định scanner đang cảnh báo dựa trên cấu trúc cú pháp, ngữ nghĩa hay data flow.

### Bước 3: Kiểm tra ngữ cảnh và bằng chứng

Đọc đoạn mã xung quanh, các hàm gọi liên quan, source/sink nếu có và bước validation. Với rule metric, kiểm tra cách tính và phạm vi hàm hoặc tệp được đo.

### Bước 4: Đánh giá tác động

Xác định điều kiện để vấn đề xảy ra, thành phần chịu ảnh hưởng, hậu quả nghiệp vụ và khả năng kích hoạt. Phân biệt finding đã được xác nhận với hotspot hoặc cảnh báo cần review.

### Bước 5: Chọn cách xử lý

Sửa nguyên nhân, bổ sung kiểm thử hoặc chuyển cho người có chuyên môn. Nếu cho rằng false positive, ghi bằng chứng giải thích vì sao điều kiện rule không áp dụng. Nếu chấp nhận rủi ro, ghi người phê duyệt, phạm vi và thời hạn xem xét.

### Bước 6: Chạy lại kiểm tra

Push commit sửa và chạy lại test, scanner hoặc kiểm tra chuyên biệt. Xác nhận finding đã được xử lý và việc sửa không tạo regression hoặc issue mới.

## 9. Ví dụ rule về tài nguyên không được giải phóng

**Mục đích:** phát hiện đường xử lý có thể giữ tài nguyên sau khi hoàn thành thao tác.

**Điều kiện phát hiện minh họa:**

- Mã gọi thao tác mở file, stream hoặc connection.
- Tài nguyên được sử dụng trong một vùng thực thi.
- Có nhánh thoát mà scanner không tìm thấy thao tác đóng hoặc cơ chế quản lý vòng đời tương đương.

**Mô tả:** Nếu tài nguyên không được giải phóng khi thao tác kết thúc hoặc thất bại, tiến trình có thể giữ file handle hoặc connection lâu hơn dự kiến. Khi nhiều yêu cầu xảy ra, hệ thống có thể cạn tài nguyên hoặc không tiếp nhận thêm công việc.

**Ví dụ mã có rủi ro:**

~~~java
InputStream input = openFile(path);
process(input);
input.close();
~~~

Nếu process ném exception, lệnh close có thể không được thực hiện.

**Mẫu khắc phục minh họa:**

~~~java
try (InputStream input = openFile(path)) {
    process(input);
}
~~~

Với construct quản lý tài nguyên của ngôn ngữ, việc đóng được thực hiện khi thoát khỏi khối theo quy tắc runtime. Người phát triển vẫn cần kiểm tra các tài nguyên phụ thuộc và hành vi của hàm mở/đóng thực tế.

**Cách xác minh:** chạy test cho cả trường hợp process thành công và ném exception; kiểm tra tài nguyên được giải phóng trong cả hai nhánh; chạy lại rule và xác nhận finding biến mất.

## 10. Chất lượng của chính bộ rule

Rule cũng cần được đánh giá và cải tiến. Một rule tốt phải cân bằng giữa khả năng phát hiện, độ chính xác, tốc độ phân tích và khả năng giải thích.

Nhóm có thể đánh giá rule theo các tiêu chí:

- **Precision:** trong các finding được tạo, tỷ lệ nào thực sự là vấn đề theo điều kiện đã định nghĩa.
- **Recall:** trong các vấn đề thuộc phạm vi rule, tỷ lệ nào được phát hiện. Việc đo recall thường khó vì cần tập mẫu lỗi đã biết.
- **Actionability:** người phát triển có đủ thông tin để xác minh và sửa không.
- **Stability:** cùng mã và cùng cấu hình có tạo kết quả nhất quán không.
- **Performance:** rule có làm thời gian phân tích tăng đáng kể không.
- **Maintainability:** rule có được cập nhật khi API, ngôn ngữ hoặc framework thay đổi không.

Khi rule tạo quá nhiều false positive, hãy xác định nguyên nhân trước khi tắt rule toàn dự án. Có thể điều chỉnh tham số, thu hẹp phạm vi, bổ sung mô hình framework hoặc cải thiện điều kiện phát hiện. Nếu rule có tác động bảo mật quan trọng, cần cân nhắc hậu quả của việc tắt hoặc bỏ qua trước khi thay đổi.

Khi rule bỏ sót vấn đề đã biết, hãy tạo mẫu tái hiện tối thiểu và xem scanner có đủ thông tin để hiểu luồng xử lý không. Mẫu kiểm thử của rule nên bao gồm trường hợp cần phát hiện và trường hợp hợp lệ không nên cảnh báo. Điều này giúp tránh việc sửa rule để bắt thêm một trường hợp nhưng tạo ra nhiều cảnh báo sai khác.

## 11. Những lỗi thường gặp khi sử dụng rule

**Chỉ đọc message mà không đọc điều kiện rule:** người phát triển có thể sửa triệu chứng nhưng bỏ sót nguyên nhân. Hãy xem mô tả, phạm vi, bằng chứng và ví dụ của rule.

**Coi mọi finding là lỗi đã xác nhận:** một số finding cần xem xét ngữ cảnh hoặc là security hotspot. Hãy phân biệt loại issue và mức tin cậy.

**Sửa theo ví dụ mà không kiểm tra ngữ cảnh:** một mẫu khắc phục có thể không phù hợp với framework hoặc hợp đồng nghiệp vụ. Hãy chọn cách sửa tương thích với API và kiến trúc thực tế.

**Đồng nhất severity với priority:** severity không phản ánh đầy đủ exposure, reachability và tác động của hệ thống. Hãy đánh giá rủi ro trong ngữ cảnh.

**Tắt rule để làm sạch dashboard:** việc này có thể che giấu vấn đề trên các commit tiếp theo. Hãy xem lại điều kiện phát hiện, tham số hoặc ngoại lệ có kiểm soát.

**Không ghi lý do false positive hoặc accepted risk:** nhóm không thể hiểu quyết định cũ khi finding xuất hiện lại. Hãy lưu bằng chứng, người xác nhận và thời hạn nếu có.

**Không quản lý phiên bản profile:** kết quả phân tích giữa hai lần chạy có thể khác nhưng không ai biết rule nào đã thay đổi. Hãy lưu lịch sử profile và thông báo thay đổi.

**Chỉ hướng dẫn sửa mà không hướng dẫn kiểm chứng:** người phát triển không biết cần chạy test hoặc scanner nào để xác nhận. Hãy bổ sung bước xác minh cụ thể.

## 12. Checklist đánh giá một rule

- [ ] Rule có ID ổn định và tên mô tả đúng vấn đề.
- [ ] Mục đích và rủi ro cần giảm được giải thích rõ.
- [ ] Điều kiện phát hiện có thể hiểu và kiểm chứng.
- [ ] Ngôn ngữ, framework, loại tệp và giới hạn hỗ trợ được nêu rõ.
- [ ] Finding có vị trí và bằng chứng đủ để điều tra.
- [ ] Mô tả phân biệt vấn đề đã xác nhận với cảnh báo cần review.
- [ ] Severity và các khái niệm confidence/priority được phân biệt.
- [ ] Cách khắc phục có hành động cụ thể và bảo toàn hành vi cần thiết.
- [ ] Có hướng dẫn kiểm chứng sau khi sửa.
- [ ] Có trường hợp hợp lệ và giới hạn để giảm false positive.
- [ ] Rule được bật trong quality profile phù hợp và profile có lịch sử phiên bản.
- [ ] Thay đổi rule/profile được review và thông báo cho nhóm.

Một rule có giá trị khi nó giúp phát hiện một điều kiện có ý nghĩa, giải thích được bằng chứng và hướng người phát triển tới một cách xử lý có thể kiểm chứng. Khi rule được tổ chức trong quality profile phù hợp và duy trì nhất quán, continuous inspection có thể cung cấp phản hồi rõ ràng trong từng commit, pull request và lần chạy CI.
