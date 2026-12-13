# Phân biệt hồ sơ quy tắc và cổng chất lượng

## 1. Vì sao cần phân biệt hai khái niệm?

Trong quy trình kiểm tra chất lượng mã liên tục, công cụ phân tích mã cần trả lời hai câu hỏi khác nhau:

1. **Cần kiểm tra những gì và nhận diện vấn đề bằng cách nào?**
2. **Kết quả phân tích như thế nào thì được xem là đạt yêu cầu của nhóm?**

Câu hỏi thứ nhất được giải quyết chủ yếu bằng **hồ sơ quy tắc (quality profile)**. Hồ sơ quy tắc xác định những rule nào được kích hoạt cho một ngôn ngữ hoặc phạm vi mã, cùng các tham số và cách phân loại mà công cụ hỗ trợ.

Câu hỏi thứ hai được giải quyết bằng **cổng chất lượng (quality gate)**. Cổng chất lượng đặt ra các điều kiện trên kết quả phân tích, chẳng hạn số lỗi mới, tỷ lệ coverage trên mã mới hoặc mức duplication tối đa. Hệ thống đối chiếu các measure với điều kiện đã cấu hình để đưa ra trạng thái đạt hoặc không đạt.

Hai thành phần có liên quan nhưng không thay thế nhau. Hồ sơ quy tắc quyết định công cụ tìm và phân loại vấn đề nào; cổng chất lượng quyết định kết quả có đáp ứng chính sách chất lượng hay không. Một profile có thể tạo ra nhiều finding nhưng gate vẫn đạt nếu các điều kiện gate được thỏa mãn. Ngược lại, gate có thể không đạt vì coverage thấp dù không có rule nào báo lỗi.

Hiểu đúng hai khái niệm giúp nhóm cấu hình phân tích nhất quán, đặt ngưỡng hợp lý và giải thích được vì sao một pull request (PR) bị chặn hoặc được chấp nhận.

## 2. Các thành phần liên quan trong một lần phân tích

Trước khi so sánh, cần phân biệt một số thuật ngữ thường xuất hiện trong báo cáo:

- **Rule:** một quy tắc kiểm tra cụ thể, mô tả mẫu mã hoặc hành vi cần phát hiện. Ví dụ: biến không được sử dụng, xử lý exception không phù hợp, hoặc dữ liệu không tin cậy được nối trực tiếp vào câu truy vấn.
- **Quality profile:** tập hợp các rule được chọn và cấu hình cho một ngôn ngữ hoặc phạm vi mã.
- **Issue/finding:** vấn đề mà công cụ phát hiện khi áp dụng rule lên mã nguồn.
- **Measure:** số liệu được tính từ quá trình phân tích hoặc dữ liệu kiểm thử, ví dụ coverage, duplication, complexity hoặc số issue theo loại.
- **Quality gate:** tập điều kiện dùng để đánh giá các measure và kết quả phân tích.
- **Analysis result:** kết quả của một lần phân tích gắn với project, branch, commit hoặc PR.

Có thể hình dung chuỗi xử lý như sau:

~~~text
Source code + build/test data
            |
            v
     Quality profile
       (active rules)
            |
            v
       Code analysis
            |
       +----+-----+
       |          |
       v          v
    Issues     Measures
       |          |
       +----+-----+
            |
            v
       Quality gate
      (conditions)
            |
            v
     Passed / Failed
~~~

Hồ sơ quy tắc tác động đến tập finding được tạo ra. Cổng chất lượng đọc các finding và measure mà nền tảng cung cấp, sau đó đánh giá chúng theo chính sách. Chi tiết thực thi có thể khác nhau giữa các sản phẩm, nhưng sự phân biệt về mục đích vẫn giữ nguyên.

## 3. Hồ sơ quy tắc (quality profile) là gì?

Quality profile là cấu hình quy định các rule được áp dụng khi phân tích mã thuộc một ngôn ngữ hoặc phạm vi nhất định. Profile giúp nhóm thống nhất cách phát hiện vấn đề giữa các thành viên và các lần chạy CI.

Một profile thường chứa:

- Danh sách rule đang bật.
- Ngôn ngữ hoặc loại mã mà profile áp dụng.
- Tham số của từng rule nếu rule hỗ trợ cấu hình.
- Mức độ nghiêm trọng hoặc loại issue theo cách phân loại của công cụ.
- Thông tin kế thừa hoặc profile cha nếu nền tảng hỗ trợ.
- Phiên bản, thời điểm cập nhật và người chịu trách nhiệm quản lý.

Ví dụ, một nhóm có thể dùng profile Java với các rule phát hiện lỗi logic, code smell và vấn đề bảo mật. Một profile JavaScript khác có thể có tập rule riêng phù hợp với hệ sinh thái và quy ước của ngôn ngữ đó.

### 3.1. Kích hoạt và cấu hình rule

Một rule có thể tồn tại trong thư viện rule của công cụ nhưng chưa được kích hoạt trong profile của dự án. Khi rule chưa active, công cụ thường không tạo issue theo rule đó trong lần phân tích tương ứng.

Khi kích hoạt rule, nhóm cần hiểu:

- Rule phát hiện mẫu nào và có áp dụng cho phiên bản ngôn ngữ đang dùng không?
- Rule có tham số nào, ví dụ số nhánh tối đa hoặc giới hạn độ dài?
- Rule tạo loại issue nào và severity mặc định ra sao?
- Rule có hỗ trợ framework hoặc thư viện mà dự án đang dùng không?
- Rule có tạo nhiều cảnh báo sai trong cấu trúc mã hiện tại không?

Không nên bật rule chỉ vì tên nghe có vẻ hữu ích. Hãy đọc mô tả, ví dụ, giới hạn và hướng khắc phục để xác định rule có phù hợp với mục tiêu của nhóm hay không.

### 3.2. Profile theo ngôn ngữ và dự án

Một repository có thể chứa nhiều ngôn ngữ. Vì vậy, nền tảng thường cho phép gán profile theo ngôn ngữ, project hoặc một cơ chế lựa chọn tương đương.

Ví dụ:

| Phạm vi mã | Profile có thể áp dụng |
|---|---|
| Backend Java | Java service profile |
| Frontend TypeScript | TypeScript application profile |
| Script Python | Python automation profile |
| IaC hoặc cấu hình | Profile chuyên biệt nếu công cụ hỗ trợ |

Tên profile và cơ chế gán phụ thuộc sản phẩm. Nhóm cần xác nhận file được phân tích đã nhận đúng profile, đặc biệt khi project có nhiều module hoặc cấu hình kế thừa.

### 3.3. Rule severity không phải trạng thái quality gate

Rule có thể gán mức độ nghiêm trọng cho issue, chẳng hạn blocker, critical, major hoặc minor. Severity giúp người đọc hiểu mức độ quan trọng của từng phát hiện theo mô hình của công cụ.

Severity của issue không tự động quyết định gate. Cổng chất lượng chỉ bị ảnh hưởng khi có điều kiện tương ứng, ví dụ số blocker mới phải bằng 0 hoặc rating bảo mật phải đạt ngưỡng đã đặt.

Một issue severity cao có thể xuất hiện trong báo cáo nhưng không làm gate fail nếu gate không kiểm tra điều kiện liên quan. Điều đó không có nghĩa issue nên bị bỏ qua; nó cho thấy chính sách gate và chính sách xử lý issue cần được xem xét cùng nhau.

## 4. Cổng chất lượng (quality gate) là gì?

Quality gate là tập điều kiện đánh giá kết quả phân tích so với ngưỡng mà nhóm hoặc tổ chức đặt ra. Gate chuyển mục tiêu chất lượng thành quyết định có thể kiểm tra tự động trong CI hoặc PR.

Một gate có thể gồm các điều kiện như:

- Không có blocker hoặc critical issue mới.
- Số bug mới không vượt quá ngưỡng cho phép.
- Coverage trên mã mới đạt tối thiểu một tỷ lệ.
- Duplication trên mã mới không vượt quá một tỷ lệ.
- Reliability, security hoặc maintainability rating đạt mức yêu cầu.
- Số lỗ hổng bảo mật mới hoặc finding có mức rủi ro cao bằng 0.

Không phải sản phẩm nào cũng hỗ trợ tất cả các điều kiện này. Cần dùng những measure và comparator thực sự được nền tảng cung cấp.

### 4.1. Một điều kiện gate gồm những gì?

Một điều kiện thường có ba thành phần:

1. **Measure:** số liệu được kiểm tra, ví dụ new-code coverage.
2. **Comparator:** phép so sánh, ví dụ lớn hơn hoặc bằng, nhỏ hơn hoặc bằng, bằng 0.
3. **Threshold:** ngưỡng phải đạt, ví dụ coverage tối thiểu 80%.

Ví dụ minh họa:

| Measure | Comparator | Threshold | Ý nghĩa |
|---|---|---:|---|
| Coverage on new code | >= | 80% | Mã mới cần được kiểm thử đủ mức đã chọn |
| Duplicated lines on new code | <= | 3% | Hạn chế lặp mã mới |
| New blocker issues | = | 0 | Không chấp nhận blocker mới |
| New critical vulnerabilities | = | 0 | Không chấp nhận lỗ hổng nghiêm trọng mới |

Các con số trên chỉ là ví dụ. Ngưỡng thực tế cần dựa trên mục tiêu, baseline, khả năng kiểm thử và mức rủi ro của sản phẩm.

### 4.2. Gate có thể đánh giá mã mới và toàn bộ mã

Một số nền tảng cho phép đặt điều kiện trên:

- **New code:** phần mã mới hoặc phần thay đổi theo định nghĩa baseline.
- **Overall code:** toàn bộ mã trong phạm vi phân tích.

Gate trên mã mới giúp PR tránh đưa thêm nợ chất lượng trong khi nhóm cải thiện dần mã cũ. Gate trên toàn bộ mã có thể hữu ích với dự án mới hoặc thành phần quan trọng đã có baseline ổn định.

Cần hiểu cách nền tảng xác định new code: theo ngày, theo phiên bản, theo nhánh đích, theo commit hoặc theo một mốc tham chiếu khác. Nếu baseline sai, gate có thể đánh giá nhầm finding cũ thành mới hoặc bỏ sót thay đổi thực tế.

### 4.3. Gate passed và gate failed có ý nghĩa gì?

- **Passed:** tất cả điều kiện gate đang áp dụng đều đạt trên kết quả phân tích được đánh giá.
- **Failed:** ít nhất một điều kiện gate không đạt.
- **No gate / not evaluated:** gate chưa được cấu hình, không áp dụng cho loại phân tích hoặc chưa có kết quả để đánh giá; cần xử lý theo chính sách CI.

Gate passed không chứng minh mã không có lỗi. Nó chỉ chứng minh những điều kiện đã cấu hình đều đạt. Gate failed cũng không nhất thiết là scanner lỗi; có thể phân tích đã thành công và phát hiện kết quả không đáp ứng ngưỡng.

## 5. So sánh quality profile và quality gate

| Tiêu chí | Quality profile | Quality gate |
|---|---|---|
| Mục tiêu | Xác định những gì cần kiểm tra | Xác định kết quả nào được chấp nhận |
| Câu hỏi | Rule nào sẽ chạy? | Các measure có đạt ngưỡng không? |
| Đầu vào chính | Rule, tham số, ngôn ngữ, phạm vi | Issue, measures và baseline |
| Đầu ra | Tập rule active và issue được phát hiện | Passed, failed hoặc trạng thái chưa đánh giá |
| Thời điểm tác động | Trong quá trình phân tích rule | Sau khi có kết quả và measure cần thiết |
| Người quản lý | Nhóm kỹ thuật, người phụ trách tiêu chuẩn mã | Nhóm kỹ thuật và người sở hữu chính sách chất lượng |
| Thay đổi thường gặp | Bật/tắt rule, đổi tham số, cập nhật profile | Đổi measure, comparator, threshold hoặc phạm vi |
| Ví dụ | Bật rule phát hiện SQL injection | Không chấp nhận vulnerability mới có severity cao |

Có thể nhớ ngắn gọn:

- Profile quyết định **phát hiện điều gì**.
- Gate quyết định **kết quả có đạt chính sách hay không**.

## 6. Hai thành phần phối hợp trong CI như thế nào?

Một quy trình phổ biến:

~~~mermaid
flowchart TD
    A[Commit hoặc pull request] --> B[CI build và chạy test]
    B --> C[Scanner phân tích source và dữ liệu]
    C --> D[Áp dụng quality profile]
    D --> E[Tạo issues và measures]
    E --> F[Máy chủ lưu kết quả phân tích]
    F --> G[Đánh giá quality gate]
    G --> H{Tất cả điều kiện đạt?}
    H -->|Có| I[Quality gate passed]
    H -->|Không| J[Quality gate failed]
    I --> K[CI tiếp tục theo chính sách]
    J --> L[CI báo điều kiện không đạt]
~~~

Trình tự chi tiết có thể khác nếu scanner thực hiện một phần công việc ở client và máy chủ xử lý bất đồng bộ. Dù vậy, quyết định gate cần dựa trên kết quả của đúng lần phân tích và đúng commit.

### 6.1. Ví dụ một PR có issue nhưng gate vẫn đạt

Giả sử profile Java bật rule phát hiện code smell mức major. PR tạo ra một issue mới thuộc rule đó. Gate hiện tại chỉ yêu cầu:

- Không có blocker mới.
- Coverage mã mới ít nhất 80%.
- Duplication mã mới không vượt 3%.

Nếu issue major không làm vi phạm điều kiện nào và các measure còn lại đều đạt, gate có thể passed. Nhóm vẫn nên review và xử lý issue major theo quy trình, vì gate không nhất thiết kiểm soát mọi issue.

### 6.2. Ví dụ gate fail dù không có issue mới

Giả sử PR không tạo bug hoặc vulnerability mới, nhưng coverage mã mới chỉ đạt 62% trong khi gate yêu cầu tối thiểu 80%. Gate sẽ failed vì điều kiện coverage không đạt.

Điều này cho thấy gate có thể kiểm tra cả measure không phải issue. Hồ sơ quy tắc không thể thay thế gate vì bật thêm rule không tự làm coverage tăng hoặc giảm.

## 7. Thay đổi profile có thể làm thay đổi kết quả gate

Profile và gate tách biệt về mục đích nhưng có quan hệ qua dữ liệu phân tích.

Khi nhóm bật thêm rule hoặc thay tham số, lần phân tích sau có thể tạo thêm hoặc giảm issue. Nếu gate kiểm tra số issue, rating hoặc loại phát hiện liên quan, trạng thái gate cũng có thể thay đổi dù source code không đổi.

Ví dụ:

- Trước khi bật rule mới, scanner không báo issue thuộc rule đó và gate passed.
- Nhóm bật rule bảo mật mới.
- Lần phân tích kế tiếp phát hiện một vulnerability.
- Gate có điều kiện không chấp nhận vulnerability mới nên chuyển sang failed.

Thay đổi gate cũng có thể làm trạng thái passed/failed đổi mà không cần sửa source hoặc profile. Ví dụ, nhóm nâng ngưỡng coverage từ 70% lên 80%; cùng một kết quả 75% sẽ chuyển từ đạt sang không đạt.

Do đó, khi so sánh kết quả giữa hai lần chạy, cần ghi nhận cả commit, phiên bản scanner, profile, rule active, gate và baseline. Nếu chỉ nhìn trạng thái gate, nhóm có thể hiểu nhầm thay đổi chính sách thành thay đổi chất lượng mã.

## 8. Thiết kế quality profile phù hợp

Một profile hữu ích cần đủ nghiêm để phát hiện vấn đề quan trọng và đủ phù hợp để nhóm xử lý cảnh báo.

### 8.1. Chọn rule theo mục tiêu và rủi ro

Có thể phân nhóm rule theo:

- Correctness: lỗi logic và hành vi không mong muốn.
- Reliability: mẫu mã có thể gây lỗi hoặc làm hệ thống thiếu ổn định.
- Security: điểm yếu có thể tạo ra lỗ hổng.
- Maintainability: code smell, cấu trúc khó hiểu hoặc khó thay đổi.
- Convention/style: quy ước đặt tên, format và cách viết mã.

Không phải rule nào cũng cần có mức ưu tiên như nhau. Nhóm nên ưu tiên rule liên quan trực tiếp đến rủi ro của sản phẩm, ngôn ngữ, framework và quy trình vận hành.

### 8.2. Bắt đầu từ profile chuẩn và tùy chỉnh có kiểm soát

Nếu nền tảng cung cấp profile mặc định hoặc profile được khuyến nghị, nhóm có thể dùng làm điểm xuất phát. Sau đó:

1. Xem danh sách rule đang active.
2. Xác định rule quan trọng còn thiếu.
3. Kiểm tra các rule tạo nhiễu hoặc không phù hợp.
4. Điều chỉnh tham số theo chuẩn nội bộ.
5. Thử trên một nhánh hoặc tập mã đại diện.
6. Đánh giá khối lượng finding và khả năng xử lý.
7. Công bố phiên bản profile và ngày áp dụng.

Không nên thay đổi nhiều rule cùng lúc mà không lưu lại lý do, vì khó xác định thay đổi nào làm kết quả khác đi.

### 8.3. Tránh profile quá lỏng hoặc quá chặt

Profile quá lỏng có thể bỏ qua những vấn đề nhóm cần phát hiện. Profile quá chặt có thể tạo quá nhiều cảnh báo sai hoặc cảnh báo có giá trị thấp, khiến nhóm mất thời gian và giảm niềm tin vào scanner.

Nên theo dõi:

- Tỷ lệ finding được xác nhận.
- Số false positive theo rule.
- Thời gian triage và khắc phục.
- Những loại vấn đề thực tế mà profile không phát hiện.
- Tác động của rule mới đến thời gian CI và khối lượng review.

Khi một rule tạo nhiễu, hãy xem lại ngữ cảnh, tham số hoặc khả năng hỗ trợ của công cụ trước khi loại bỏ rộng rãi.

## 9. Thiết kế quality gate có thể thực thi

Gate nên chuyển mục tiêu chất lượng thành điều kiện rõ ràng, đo được và có thể giải thích.

### 9.1. Đặt điều kiện theo mã mới

Với repository đã có nhiều nợ kỹ thuật, gate trên mã mới thường giúp nhóm cải thiện dần mà không chặn mọi PR vì vấn đề lịch sử.

Ví dụ minh họa:

- Không có blocker hoặc vulnerability nghiêm trọng mới.
- Coverage trên mã mới đạt ngưỡng do nhóm thống nhất.
- Duplication trên mã mới nằm dưới giới hạn.
- Không tăng thêm một số loại issue đã được xác định.

Điều kiện phải gắn với measure mà công cụ tính được. Nếu muốn kiểm soát một rủi ro nhưng công cụ không cung cấp measure tương ứng, cần bổ sung bước kiểm tra khác hoặc quy trình review phù hợp.

### 9.2. Chọn ngưỡng dựa trên dữ liệu

Không nên sao chép ngưỡng từ dự án khác mà không xét baseline và khả năng hiện tại. Có thể thực hiện theo trình tự:

1. Đo baseline trên nhánh chính.
2. Xem phân bố coverage, duplication và issue trên các PR gần đây.
3. Chọn ngưỡng có liên hệ với mục tiêu chất lượng.
4. Áp dụng thử và quan sát số lần gate fail cùng nguyên nhân.
5. Điều chỉnh khi có bằng chứng cho thấy ngưỡng quá lỏng hoặc không khả thi.
6. Ghi rõ lý do và thời điểm thay đổi.

Một gate quá nghiêm ngay từ đầu có thể khiến nhóm tìm cách né kiểm tra. Một gate quá lỏng có thể tạo cảm giác kiểm soát nhưng không ngăn được rủi ro quan trọng.

### 9.3. Không dùng một gate để đại diện cho mọi loại chất lượng

Coverage cao không chứng minh mã an toàn. Duplication thấp không chứng minh thiết kế tốt. Không có bug finding không chứng minh mọi luồng nghiệp vụ đúng.

Gate nên kết hợp các measure phù hợp và được bổ sung bởi test, review, SAST, SCA, secret scanning và kiểm tra vận hành theo mức rủi ro. Cần tránh biến một con số duy nhất thành mục tiêu khiến nhóm tối ưu chỉ số thay vì cải thiện sản phẩm.

## 10. Quản trị thay đổi profile và gate

Cả profile và gate đều là cấu hình có ảnh hưởng đến quyết định CI. Thay đổi chúng cần có chủ sở hữu và lịch sử rõ ràng.

### 10.1. Quản trị quality profile

Nên ghi nhận:

- Tên profile, ngôn ngữ và phạm vi áp dụng.
- Rule được bật/tắt và lý do.
- Tham số đã tùy chỉnh.
- Severity hoặc phân loại được thay đổi nếu công cụ hỗ trợ.
- Người phê duyệt, người quản lý và ngày hiệu lực.
- Ảnh hưởng dự kiến đến finding và thời gian phân tích.

Khi nâng cấp bộ phân tích hoặc đồng bộ profile mặc định, hãy xem xét rule mới, rule đã lỗi thời và thay đổi hành vi của rule hiện có. Nên thử trên mã đại diện trước khi áp dụng rộng.

### 10.2. Quản trị quality gate

Nên ghi nhận:

- Measure được kiểm tra.
- Comparator và threshold.
- Phạm vi new code hoặc overall code.
- Baseline hoặc định nghĩa new code.
- Lý do chọn ngưỡng và mục tiêu rủi ro.
- Chủ sở hữu, người phê duyệt và thời điểm hiệu lực.
- Cách xử lý khi measure không có dữ liệu hoặc gate chưa được đánh giá.

Nếu gate được sửa, hãy kiểm tra tác động trên một số kết quả phân tích đã biết. Điều này giúp dự đoán PR nào sẽ chuyển trạng thái và tránh thay đổi bất ngờ trong CI.

### 10.3. Theo dõi cấu hình như một phần của quy trình kỹ thuật

Nếu nền tảng hỗ trợ export hoặc version control cấu hình, nên lưu profile và gate trong quy trình quản lý thay đổi. Nếu cấu hình chỉ được chỉnh trong giao diện quản trị, hãy duy trì tài liệu thay đổi và kiểm tra định kỳ cấu hình thực tế.

Không nên để một người thay đổi rule hoặc threshold mà không thông báo cho nhóm đang phụ thuộc vào kết quả CI. Cấu hình thay đổi có thể làm pipeline fail trên một commit không hề thay đổi.

## 11. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu chính xác |
|---|---|
| Profile passed nghĩa là dự án đạt chất lượng | Profile là tập rule; trạng thái gate mới đánh giá các điều kiện chất lượng đã cấu hình |
| Gate quyết định rule nào được chạy | Profile quyết định rule active; gate đánh giá kết quả sau phân tích |
| Bật thêm rule luôn làm gate nghiêm hơn | Rule mới có thể tạo thêm finding, nhưng gate chỉ đổi nếu điều kiện liên quan bị vi phạm |
| Gate passed nghĩa là không có lỗi | Gate chỉ kiểm tra những measure và ngưỡng đã cấu hình |
| Gate failed nghĩa là scanner bị lỗi | Phân tích có thể thành công nhưng kết quả không đạt điều kiện |
| Issue severity cao luôn làm gate fail | Chỉ khi gate có điều kiện phù hợp hoặc chính sách khác chặn issue đó |
| Coverage cao chứng minh test tốt | Coverage đo phần mã được thực thi, không tự chứng minh assertion và kịch bản kiểm thử có chất lượng |
| Đổi threshold không ảnh hưởng kết quả cũ | Cùng một measure có thể đạt hoặc không đạt tùy threshold và cách nền tảng đánh giá lại |

## 12. Ví dụ tổng hợp: thiết lập profile và gate cho một dịch vụ

Giả sử nhóm phát triển một dịch vụ Java có API nhận dữ liệu khách hàng và một frontend TypeScript.

### Bước 1: Chọn profile

- Gán Java profile cho backend.
- Gán TypeScript profile cho frontend.
- Bật các rule quan trọng về correctness, security và maintainability.
- Kiểm tra rule theo framework đang sử dụng và điều chỉnh tham số khi cần.

### Bước 2: Phân tích và đọc finding

Scanner chạy trên PR, áp dụng profile tương ứng và tạo issue. Nhóm review finding mới, phân loại false positive và xác định những vấn đề cần sửa.

### Bước 3: Đặt gate

Nhóm cấu hình gate trên mã mới, ví dụ:

| Điều kiện | Ngưỡng minh họa |
|---|---:|
| New blocker issues | 0 |
| New critical vulnerabilities | 0 |
| New-code coverage | >= 80% |
| New-code duplication | <= 3% |

Các ngưỡng cần được xác nhận theo baseline và chính sách của nhóm.

### Bước 4: Đọc kết quả PR

Giả sử PR có một code smell major, coverage 86%, duplication 2% và không có blocker hoặc vulnerability nghiêm trọng mới. Gate có thể passed vì các điều kiện đều đạt. Code smell vẫn được hiển thị để reviewer quyết định xử lý theo chính sách.

Nếu PR khác có coverage 65% trong khi các điều kiện còn lại đạt, gate sẽ failed vì coverage dưới ngưỡng. Nhóm cần bổ sung test phù hợp hoặc xem xét lại tính hợp lý của ngưỡng nếu có bằng chứng cho thấy gate đang đo sai mục tiêu.

Ví dụ này thể hiện profile và gate phối hợp: profile tạo ra các finding, còn gate áp dụng điều kiện lên kết quả để đưa ra quyết định nhất quán.

## 13. Quy trình xử lý khi gate không đạt

Khi CI báo gate failed, không nên chỉ nhìn trạng thái tổng thể. Hãy mở danh sách điều kiện không đạt và xử lý theo từng loại:

1. Xác nhận analysis thuộc đúng commit và PR.
2. Xem điều kiện gate nào failed và measure hiện tại là bao nhiêu.
3. Nếu điều kiện dựa trên issue, mở finding tương ứng và kiểm tra rule, vị trí, severity, confidence.
4. Nếu điều kiện dựa trên coverage hoặc duplication, xem báo cáo chi tiết và phạm vi mã mới.
5. Xác định nguyên nhân nằm ở mã, test, profile, baseline hay gate configuration.
6. Sửa mã hoặc test; nếu cấu hình không phù hợp, đề xuất thay đổi có lý do và người phê duyệt.
7. Chạy lại pipeline và xác nhận kết quả của commit mới.
8. Ghi nhận ngoại lệ nếu rủi ro được chấp nhận theo chính sách.

Nếu gate failed vì một issue được tạo ra sau khi profile thay đổi, cần xem xét thay đổi profile có chủ đích và có đúng phạm vi hay không. Nếu gate failed vì threshold vừa được nâng, cần xác nhận nhóm đã thông báo và chuẩn bị cho thay đổi đó.

## 14. Checklist khi thiết lập và sử dụng

### Quality profile

- [ ] Đã xác định đúng ngôn ngữ và phạm vi áp dụng.
- [ ] Đã đọc mô tả và mục tiêu của các rule active.
- [ ] Đã cấu hình tham số và severity theo chuẩn nội bộ nếu cần.
- [ ] Đã đánh giá false positive và khả năng xử lý finding.
- [ ] Có chủ sở hữu và lịch sử thay đổi profile.
- [ ] Đã kiểm tra tác động khi nâng cấp scanner hoặc rule set.

### Quality gate

- [ ] Các điều kiện gắn với measure có ý nghĩa và công cụ hỗ trợ.
- [ ] Comparator và threshold rõ ràng.
- [ ] Đã xác định gate áp dụng cho mã mới hay toàn bộ mã.
- [ ] Baseline và định nghĩa new code đã được xác minh.
- [ ] Ngưỡng dựa trên dữ liệu và mục tiêu rủi ro.
- [ ] Có cách xử lý khi measure thiếu hoặc gate chưa được đánh giá.
- [ ] Có chủ sở hữu và lịch sử thay đổi gate.

### Khi vận hành CI/PR

- [ ] Kết quả thuộc đúng commit, branch và PR.
- [ ] Phân biệt task phân tích hoàn tất với quality gate passed.
- [ ] Đọc từng điều kiện failed thay vì chỉ xem trạng thái tổng.
- [ ] Không bỏ qua issue ngoài phạm vi gate chỉ vì gate passed.
- [ ] Mọi ngoại lệ đều có lý do, người phê duyệt và thời hạn.
- [ ] Sau khi sửa, đã chạy lại phân tích để xác minh.

## 15. Kết luận

Quality profile và quality gate là hai cấu hình bổ sung cho nhau trong continuous inspection. Profile xác định rule nào được áp dụng để phát hiện vấn đề trong mã. Gate xác định những điều kiện mà kết quả phân tích phải đáp ứng trước khi CI hoặc nhóm chấp nhận thay đổi.

Một quy trình tốt quản lý profile như tiêu chuẩn phát hiện vấn đề và quản lý gate như chính sách chấp nhận kết quả. Khi cả hai được cấu hình rõ ràng, có chủ sở hữu và được rà soát theo bằng chứng, nhóm có thể tạo phản hồi nhất quán ở commit, PR và CI, theo dõi chất lượng mã mới và cải tiến hệ thống theo thời gian.
