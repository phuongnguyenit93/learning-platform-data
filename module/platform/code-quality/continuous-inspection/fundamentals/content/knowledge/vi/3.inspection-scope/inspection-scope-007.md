# Ranh giới giữa kiểm tra chất lượng mã và kiểm thử hành vi sản phẩm

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, đánh giá chất lượng mã được tích hợp vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Để sử dụng các cơ chế này đúng cách, nhóm cần phân biệt hai hoạt động thường chạy cạnh nhau trong pipeline: **kiểm tra chất lượng mã** và **kiểm thử hành vi sản phẩm**.

Hai hoạt động cùng hướng đến phần mềm đáng tin cậy, nhưng chúng trả lời những câu hỏi khác nhau. Kiểm tra chất lượng mã xem xét cấu trúc, cách triển khai và các dấu hiệu rủi ro trong mã. Kiểm thử hành vi sản phẩm thực thi phần mềm với dữ liệu và tình huống cụ thể để xác minh kết quả có đúng với yêu cầu hay không. Chúng bổ sung cho nhau; kết quả tốt ở một phía không thay thế được bằng chứng ở phía còn lại.

## 1. Hai hoạt động trả lời hai câu hỏi khác nhau

### 1.1. Kiểm tra chất lượng mã là gì?

Kiểm tra chất lượng mã (code quality inspection) là hoạt động phân tích mã nguồn và những dữ liệu liên quan để nhận diện vấn đề về tính nhất quán, khả năng bảo trì, độ tin cậy, hiệu năng tiềm ẩn hoặc bảo mật. Phần lớn hoạt động này có thể được tự động hóa bằng linter, static analyzer, bộ rule chất lượng, công cụ phân tích bảo mật và nền tảng quản lý chất lượng mã.

Một lần kiểm tra có thể phát hiện:

- Biến hoặc import không được sử dụng.
- Nhánh điều kiện không cần thiết hoặc cấu trúc điều khiển quá phức tạp.
- Đoạn mã bị lặp lại ở nhiều nơi.
- Cách xử lý ngoại lệ có thể che giấu lỗi.
- API hoặc thao tác dữ liệu có cách sử dụng không an toàn.
- Thành phần phụ thuộc có dấu hiệu rủi ro theo chính sách của dự án.
- Quy ước đặt tên, định dạng hoặc cấu trúc mã không thống nhất.

Kết quả thường là issue gắn với rule, vị trí trong mã, loại vấn đề, mức độ và gợi ý xử lý. Các metric như complexity và duplication cung cấp góc nhìn định lượng bổ sung.

Câu hỏi trọng tâm của hoạt động này là: **Mã được viết và tổ chức như thế nào, có dấu hiệu rủi ro hoặc khó bảo trì nào cần xử lý không?**

### 1.2. Kiểm thử hành vi sản phẩm là gì?

Kiểm thử hành vi sản phẩm (product behavior testing) xác minh phần mềm thực hiện đúng chức năng đã được yêu cầu trong những điều kiện xác định. Người kiểm thử hoặc bộ kiểm thử cung cấp đầu vào, kích hoạt một luồng xử lý, sau đó so sánh kết quả thực tế với kết quả mong đợi.

Hoạt động này có thể gồm:

- Unit test kiểm tra hành vi của một hàm hoặc đơn vị nhỏ.
- Integration test kiểm tra tương tác giữa các thành phần, dịch vụ hoặc hệ thống dữ liệu.
- API test xác minh hợp đồng, mã trạng thái, dữ liệu trả về và các trường hợp lỗi.
- UI hoặc end-to-end test kiểm tra một luồng người dùng qua nhiều thành phần.
- Acceptance test xác minh tiêu chí chấp nhận của yêu cầu nghiệp vụ.
- Regression test kiểm tra thay đổi mới có làm hỏng hành vi đã hoạt động trước đó không.

Câu hỏi trọng tâm là: **Khi phần mềm được sử dụng trong tình huống cụ thể, nó có tạo ra hành vi và kết quả đúng như yêu cầu không?**

### 1.3. So sánh trực tiếp

| Khía cạnh | Kiểm tra chất lượng mã | Kiểm thử hành vi sản phẩm |
|---|---|---|
| Đối tượng chính | Mã nguồn, cấu trúc, cấu hình và dữ liệu phân tích | Phần mềm đang chạy, API, giao diện và luồng nghiệp vụ |
| Câu hỏi | Mã có dấu hiệu lỗi, rủi ro hoặc khó bảo trì không? | Phần mềm có hoạt động đúng theo yêu cầu không? |
| Cách thực hiện | Phân tích tĩnh, rule, metric và một số phép kiểm tra tự động khác | Thực thi chương trình với dữ liệu và điều kiện kiểm thử |
| Bằng chứng | Issue, vị trí mã, metric, báo cáo phân tích | Kết quả thực tế, assertion, log, response và trạng thái test |
| Phát hiện điển hình | Code smell, complexity cao, duplication, mẫu mã không an toàn | Sai phép tính, sai trạng thái đơn hàng, API trả dữ liệu sai |
| Kết quả thường thấy | Báo cáo chất lượng và trạng thái quality gate | Test report và trạng thái test pass/fail |
| Người sử dụng kết quả | Developer, reviewer, người phụ trách chất lượng và bảo mật | Developer, QA, product owner và reviewer |
| Giới hạn | Không chứng minh mọi luồng nghiệp vụ hoạt động đúng | Không tự động chứng minh cấu trúc mã dễ bảo trì hoặc tuân thủ mọi quy tắc |

Có những vùng giao nhau. Ví dụ, coverage được tạo từ quá trình chạy test nhưng thường được nhập vào hệ thống phân tích chất lượng để làm metric và điều kiện quality gate. Một bài kiểm thử bảo mật có thể xác minh hành vi khai thác; một công cụ phân tích bảo mật tĩnh có thể tìm mẫu mã rủi ro mà không cần chạy ứng dụng. Cần nhìn vào mục tiêu và bằng chứng của từng bước thay vì chỉ dựa vào tên công cụ.

## 2. Ranh giới theo loại vấn đề

Một cách thực tế để phân biệt hai hoạt động là xem loại câu hỏi cần trả lời và loại bằng chứng cần thu thập.

| Tình huống | Kiểm tra chất lượng mã | Kiểm thử hành vi |
|---|---|---|
| Hàm có quá nhiều nhánh điều kiện | Đo hoặc cảnh báo complexity, chỉ ra hàm cần xem xét | Kiểm tra các nhánh nghiệp vụ có cho kết quả đúng không |
| Logic kiểm tra quyền truy cập | Phát hiện mẫu kiểm tra quyền thiếu hoặc không an toàn nếu rule hỗ trợ | Xác minh người dùng đúng quyền được phép và người dùng sai quyền bị từ chối |
| Hai đoạn xử lý dữ liệu bị lặp | Đo duplication và chỉ ra các khối trùng lặp | Xác minh việc dùng chung hoặc refactor không làm thay đổi kết quả |
| Hàm tính phí có biểu thức phức tạp | Đánh giá complexity và khả năng đọc hiểu | Kiểm tra số tiền với các mức giá, thuế, chiết khấu và trường hợp biên |
| Ngoại lệ bị bắt rồi bỏ qua | Rule có thể cảnh báo cách xử lý ngoại lệ đáng ngờ | Kích hoạt lỗi và xác minh hệ thống ghi nhận, trả thông báo hoặc phục hồi đúng |
| Dữ liệu đầu vào có thể chứa nội dung độc hại | Static analysis hoặc rule bảo mật có thể chỉ ra điểm nguy hiểm | Kiểm thử đầu vào thực tế để xác minh hệ thống xử lý an toàn |

Một phát hiện có thể cần cả hai loại kiểm tra. Chẳng hạn, rule phát hiện truy vấn SQL được ghép trực tiếp từ dữ liệu đầu vào. Developer cần sửa cách tạo truy vấn, sau đó kiểm thử với đầu vào thông thường, đầu vào đặc biệt và dữ liệu không hợp lệ để xác minh hành vi.

## 3. Kiểm tra chất lượng mã không thay thế kiểm thử hành vi

Phân tích tĩnh thường không cần chạy toàn bộ ứng dụng. Công cụ đọc cấu trúc mã, kiểu dữ liệu, luồng điều khiển hoặc mẫu sử dụng API để tìm dấu hiệu đáng ngờ. Điều này giúp phát hiện sớm nhiều vấn đề ngay khi developer tạo commit hoặc PR.

Tuy nhiên, một đoạn mã không có cảnh báo vẫn có thể triển khai sai yêu cầu nghiệp vụ. Công cụ phân tích có thể không biết chính sách hoàn tiền của doanh nghiệp, quy tắc làm tròn tiền tệ hoặc thứ tự ưu tiên giữa các loại giảm giá nếu những quy tắc đó không được biểu diễn thành điều kiện kiểm tra cụ thể.

Ví dụ, một hàm có cấu trúc đơn giản, không trùng lặp và không vi phạm rule có thể vẫn tính sai phí giao hàng khi khách hàng sử dụng mã giảm giá. Đây là lỗi hành vi. Nếu bộ kiểm thử không có trường hợp kết hợp giữa mã giảm giá và phí giao hàng, lỗi có thể không bị phát hiện.

Tương tự, quality gate Passed chỉ cho biết các điều kiện đã cấu hình đạt theo dữ liệu phân tích thu thập được. Nó không chứng minh:

- Mọi yêu cầu nghiệp vụ đã được triển khai.
- Tất cả các nhánh có ý nghĩa nghiệp vụ đã được kiểm thử.
- Kết quả API và giao diện phù hợp với kỳ vọng người dùng.
- Hệ thống hoạt động đúng khi dịch vụ phụ thuộc bị chậm hoặc mất kết nối.
- Không còn lỗi logic trong phần mã mới.

Vì vậy, nhóm cần duy trì bộ kiểm thử hành vi phù hợp với rủi ro và yêu cầu sản phẩm, ngay cả khi hệ thống phân tích chất lượng không báo issue.

## 4. Kiểm thử hành vi không thay thế kiểm tra chất lượng mã

Một bộ kiểm thử có thể chạy thành công trong khi mã bên dưới vẫn khó hiểu, dễ thay đổi sai hoặc có rủi ro bảo mật.

Ví dụ, một hàm xử lý đơn hàng có thể vượt qua tất cả test hiện tại nhưng chứa nhiều nhánh lồng nhau và lặp lại cùng logic tính thuế ở nhiều nơi. Khi chính sách thuế thay đổi, developer có thể cập nhật một nhánh mà quên nhánh khác. Test hiện có có thể chưa bao phủ trường hợp bị bỏ sót.

Kiểm thử hành vi cũng có giới hạn về phạm vi. Bộ test chỉ kiểm tra những tình huống đã được thiết kế. Nếu không có test cho một trường hợp, việc toàn bộ test hiện tại Passed không cung cấp bằng chứng cho trường hợp đó.

Một số vấn đề như biến không dùng, cấu trúc mã khó bảo trì, duplication hoặc quy ước không thống nhất có thể không làm test thất bại. Chúng vẫn làm tăng chi phí thay đổi và rủi ro trong tương lai.

Do đó, test pass không đồng nghĩa mã có chất lượng tốt. Kết quả test và kết quả kiểm tra chất lượng cần được đọc cùng nhau.

## 5. Coverage là điểm giao giữa hai hoạt động

Coverage thường gây nhầm lẫn vì nó được tạo ra trong quá trình kiểm thử nhưng được hiển thị như một metric chất lượng mã.

### 5.1. Coverage đo điều gì?

Coverage cho biết phần mã được thực thi khi chạy bộ kiểm thử, tùy theo loại đo và công cụ. Một số dạng thường gặp:

- **Line coverage:** tỷ lệ dòng có thể thực thi đã được chạy.
- **Statement coverage:** tỷ lệ câu lệnh có thể thực thi đã được chạy.
- **Branch coverage:** tỷ lệ nhánh điều khiển đã được thực thi.
- **Condition coverage:** tỷ lệ điều kiện logic đã nhận các kết quả được đo theo phương pháp của công cụ.

Công thức minh họa cho line coverage:

\[
\text{Line Coverage} =
\frac{\text{Số dòng có thể thực thi đã được chạy}}
{\text{Tổng số dòng có thể thực thi}}
\times 100\%
\]

Nếu có 100 dòng có thể thực thi và bộ test chạy qua 75 dòng, line coverage là 75%.

### 5.2. Ai tạo và ai sử dụng coverage?

Bộ kiểm thử chạy ứng dụng và công cụ coverage ghi nhận những dòng hoặc nhánh đã được thực thi. Pipeline sau đó tạo báo cáo coverage. Hệ thống phân tích chất lượng có thể nhập báo cáo này, tính metric và dùng metric làm điều kiện của quality gate.

Như vậy:

- Kiểm thử hành vi tạo ra dữ liệu thực thi và xác minh assertion.
- Công cụ coverage ghi nhận phạm vi mã được chạy.
- Hệ thống chất lượng sử dụng coverage như một tín hiệu về mức độ mã được kiểm tra.

Coverage không cho biết test đã xác minh đúng kết quả. Một test có thể gọi hàm, chạy qua mọi dòng nhưng không có assertion đủ mạnh. Ví dụ, test chỉ gọi hàm tính tổng và không so sánh kết quả với số tiền mong đợi vẫn có thể làm tăng coverage.

Do đó, cần xem coverage cùng với chất lượng test, các trường hợp biên, branch coverage và mức độ rủi ro nghiệp vụ.

### 5.3. Không đặt mục tiêu coverage một cách máy móc

Ngưỡng coverage nên được chọn theo rủi ro và khả năng duy trì test. Một hàm xác thực quyền truy cập hoặc tính tiền cần kiểm thử kỹ hơn một hàm chuyển đổi định dạng ít quan trọng. Nhóm cũng cần xem phần mã nào được đo, cách loại trừ mã sinh tự động và cách công cụ xử lý các tệp không có test.

Coverage cao không tự động chứng minh sản phẩm đúng. Coverage thấp là tín hiệu để tìm phần mã chưa được chạy và đánh giá xem có cần bổ sung test hay không. Chỉ số có giá trị khi dẫn đến câu hỏi và hành động cụ thể.

## 6. Rule, Quality Profile và Quality Gate thuộc phía nào?

Các thành phần này chủ yếu thuộc quy trình kiểm tra chất lượng mã, nhưng có thể nhận dữ liệu do kiểm thử tạo ra.

### 6.1. Rule

Rule xác định điều kiện hoặc mẫu mã cần phát hiện, ví dụ:

- Tránh khai báo biến không sử dụng.
- Không nuốt ngoại lệ.
- Hạn chế độ phức tạp của hàm.
- Không tạo truy vấn dữ liệu bằng cách ghép trực tiếp đầu vào không tin cậy.
- Tránh các cấu trúc mã trùng lặp theo tiêu chí của công cụ.

Rule thường không mô tả toàn bộ yêu cầu hành vi như “người dùng không có quyền không thể xem đơn hàng”. Yêu cầu đó phù hợp hơn với test xác thực quyền truy cập, dù một số rule bảo mật có thể phát hiện mẫu mã liên quan.

### 6.2. Quality Profile

Quality profile chọn và cấu hình các rule áp dụng cho một ngôn ngữ hoặc phạm vi mã. Profile giúp nhóm thống nhất cách kiểm tra giữa developer và các lần chạy CI.

Profile không thay thế test plan hoặc bộ test nghiệp vụ. Nhóm vẫn cần định nghĩa các tình huống kiểm thử, dữ liệu đầu vào, kết quả mong đợi và mức độ ưu tiên theo rủi ro sản phẩm.

### 6.3. Quality Gate và trạng thái test

Quality gate áp dụng các điều kiện chất lượng lên kết quả phân tích, chẳng hạn issue nghiêm trọng mới, coverage mã mới hoặc duplication density. Test gate hoặc trạng thái CI test thường kiểm tra các test bắt buộc có thành công hay không.

Hai trạng thái có thể được kết hợp thành điều kiện bảo vệ PR:

- Test bắt buộc phải Passed.
- Quality gate phải Passed.
- Các kiểm tra build, bảo mật hoặc chính sách khác phải đạt theo yêu cầu dự án.

Ví dụ minh họa:

~~~yaml
pull_request_policy:
  required_checks:
    - name: build
      must_pass: true
    - name: product_tests
      must_pass: true
    - name: code_quality_gate
      must_pass: true
~~~

Đây là cấu hình giả lập để minh họa ý tưởng. Tên trường và cơ chế thực tế tùy thuộc nền tảng CI và hệ thống quản lý repository.

Không nên gộp mọi lỗi thành một thông báo “CI failed” mà không cho biết bước nào thất bại. Người phát triển cần biết build lỗi, test hành vi thất bại, scanner không chạy được hay quality gate không đạt để chọn cách xử lý phù hợp.

## 7. Tổ chức pipeline để cả hai hoạt động hỗ trợ nhau

Một pipeline PR có thể bố trí các bước theo thứ tự sau:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build và kiểm tra định dạng"]
    B --> C["Unit test / Integration test"]
    C --> D["Tạo báo cáo coverage"]
    D --> E["Phân tích chất lượng mã"]
    E --> F["Nhập coverage và tổng hợp metric"]
    F --> G["Đánh giá Quality Gate"]
    G --> H{"Các điều kiện bắt buộc đều đạt?"}
    H -->|Có| I["Review và merge theo chính sách"]
    H -->|Không| J["Xem đúng báo cáo hoặc test thất bại"]
    J --> K["Sửa mã hoặc bổ sung test"]
    K --> B
~~~

Thứ tự cụ thể có thể thay đổi theo công cụ và thời gian chạy. Ví dụ, linter và phân tích tĩnh nhanh có thể chạy song song với unit test. Một số scanner cần dữ liệu coverage trước khi hoàn tất phân tích. Dù tổ chức thế nào, pipeline cần giữ được quan hệ giữa báo cáo, commit và PR đang kiểm tra.

### 7.1. Tách rõ trạng thái của từng bước

Một kết quả CI nên giúp người đọc phân biệt:

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Build Failed | Mã không biên dịch hoặc bước build gặp lỗi | Sửa lỗi build hoặc cấu hình |
| Test Failed | Có test hành vi không đạt kết quả mong đợi hoặc test không chạy thành công | Xem assertion, dữ liệu, log và nguyên nhân lỗi |
| Analysis Failed | Công cụ phân tích không hoàn tất do cấu hình, hạ tầng hoặc dữ liệu đầu vào | Kiểm tra scanner, profile, quyền truy cập và log |
| Quality Gate Failed | Phân tích hoàn tất nhưng ít nhất một điều kiện chất lượng không đạt | Mở báo cáo, xác định metric hoặc issue gây thất bại |
| Passed | Các điều kiện bắt buộc của bước tương ứng đều đạt | Tiếp tục review theo chính sách |

Analysis Failed và Quality Gate Failed cần được phân biệt. Trường hợp đầu tiên có thể không có kết quả đáng tin cậy để đánh giá. Trường hợp thứ hai cho biết phân tích đã có kết quả nhưng chính sách chất lượng chưa được đáp ứng.

### 7.2. Phản hồi nhanh ở commit và đầy đủ ở PR

Ở máy phát triển, nhóm có thể chạy formatter, linter, unit test nhanh và kiểm tra cục bộ để nhận phản hồi sớm. Khi tạo PR, CI chạy các kiểm tra thống nhất trong môi trường dùng chung, tạo báo cáo coverage, phân tích chất lượng và trả trạng thái về PR.

Các kiểm tra chậm hơn như integration test hoặc end-to-end test có thể chạy theo tầng, tùy rủi ro và thời gian pipeline. Những kiểm tra bắt buộc trước merge cần được xác định rõ trong chính sách repository.

Điều quan trọng là không để một bước kiểm tra bị hiểu nhầm là bằng chứng cho bước khác. Linter Passed không chứng minh test nghiệp vụ Passed; test Passed cũng không chứng minh quality gate Passed.

## 8. Ví dụ thực tế: thay đổi luồng hoàn tiền

Giả sử một PR bổ sung chức năng hoàn tiền cho đơn hàng. Yêu cầu sản phẩm quy định:

- Chỉ đơn hàng đã thanh toán mới được hoàn tiền.
- Số tiền hoàn không vượt quá số tiền khách đã thanh toán trừ đi các khoản đã hoàn trước đó.
- Yêu cầu hoàn tiền phải được ghi nhận để tránh xử lý lặp.
- Nếu dịch vụ thanh toán không phản hồi, hệ thống phải ghi nhận trạng thái chờ xử lý và cho phép đối soát.

### 8.1. Kiểm thử hành vi cần xác minh

Bộ test có thể bao gồm:

| Tình huống | Kết quả mong đợi |
|---|---|
| Đơn hàng đã thanh toán, chưa hoàn tiền | Tạo yêu cầu hoàn tiền hợp lệ |
| Đơn hàng chưa thanh toán | Từ chối yêu cầu |
| Số tiền hoàn lớn hơn số dư được phép | Từ chối và không tạo giao dịch hoàn vượt mức |
| Yêu cầu giống nhau được gửi lặp | Không tạo hai giao dịch hoàn tiền |
| Dịch vụ thanh toán tạm thời không phản hồi | Ghi nhận trạng thái chờ và cho phép đối soát |
| Người dùng không có quyền yêu cầu hoàn tiền | Từ chối truy cập |

Các test này xác minh hành vi quan sát được của hệ thống theo yêu cầu nghiệp vụ.

### 8.2. Kiểm tra chất lượng mã cần xem xét

Cùng PR đó, hệ thống phân tích có thể phát hiện:

- Hàm xử lý hoàn tiền có quá nhiều nhánh điều kiện.
- Logic xác định số tiền còn được hoàn bị sao chép từ một dịch vụ khác.
- Ngoại lệ từ dịch vụ thanh toán bị bắt nhưng không được ghi nhận.
- Có nhánh xử lý trạng thái không thể đạt tới.
- Một thao tác truy vấn dữ liệu sử dụng đầu vào không an toàn.

Những phát hiện này giúp developer cải thiện cấu trúc, khả năng bảo trì và độ an toàn của mã.

### 8.3. Đọc kết quả kết hợp

Giả sử test hành vi Passed, coverage mã mới là 88%, nhưng quality gate Failed vì duplication density vượt ngưỡng. Điều này có nghĩa bộ test đã chạy thành công theo các trường hợp hiện có và metric coverage đạt ngưỡng, nhưng chính sách về duplication chưa được đáp ứng.

Nhóm cần mở báo cáo chất lượng để tìm các khối mã bị lặp, đánh giá xem chúng có cùng ý nghĩa nghiệp vụ không rồi quyết định có nên tạo phần dùng chung. Sau refactor, cần chạy lại test để xác minh hành vi không thay đổi và phân tích lại để xác nhận metric.

Một tình huống khác: quality gate Passed nhưng test kiểm tra yêu cầu lặp giao dịch bị Failed. Khi đó, cấu trúc mã có thể đáp ứng các rule và metric hiện tại, nhưng hành vi chống xử lý trùng chưa đúng. PR chưa đáp ứng yêu cầu sản phẩm và cần được sửa.

Hai tình huống cho thấy quyết định merge phải dựa trên tất cả các điều kiện bắt buộc, không chỉ một trạng thái tổng hợp.

## 9. Phân loại vấn đề để chọn đúng cách khắc phục

Khi pipeline báo lỗi, hãy xác định loại bằng chứng trước khi sửa:

1. **Lỗi hành vi:** test chỉ ra kết quả thực tế khác kết quả mong đợi. Kiểm tra yêu cầu, dữ liệu đầu vào, logic và trạng thái hệ thống.
2. **Vấn đề chất lượng mã:** rule hoặc metric chỉ ra cấu trúc mã đáng ngờ. Đọc vị trí phát hiện và đánh giá tác động trước khi refactor.
3. **Lỗi môi trường hoặc pipeline:** build, scanner hoặc test không thể chạy do thiếu phụ thuộc, quyền truy cập, cấu hình hay dịch vụ hạ tầng. Khôi phục điều kiện chạy rồi thực hiện lại.
4. **Dữ liệu phân tích thiếu:** báo cáo coverage không được tạo hoặc không được nhập. Kiểm tra bước test, định dạng và đường dẫn báo cáo trước khi diễn giải metric.
5. **Vấn đề chính sách:** kết quả có đủ nhưng không đạt ngưỡng gate. Xác định điều kiện thất bại, kiểm tra xem chính sách có phù hợp và xử lý theo quy trình của nhóm.

Không nên tắt rule, bỏ qua test hoặc hạ ngưỡng gate chỉ để làm pipeline xanh. Nếu có ngoại lệ hợp lệ, cần ghi rõ lý do, phạm vi, người chấp nhận và thời điểm xem xét lại.

## 10. Cách thiết kế tiêu chí kiểm tra cân bằng

Một quy trình liên tục hiệu quả cần xác định rõ bằng chứng nào là bắt buộc cho từng loại thay đổi.

### Với kiểm tra chất lượng mã

- Chọn quality profile phù hợp với ngôn ngữ và kiến trúc.
- Ưu tiên rule liên quan đến lỗi, bảo mật và khả năng bảo trì.
- Theo dõi issue mới để tránh tích lũy thêm nợ kỹ thuật.
- Dùng coverage, duplication và complexity như tín hiệu có ngữ cảnh.
- Đặt quality gate có thể đo, ổn định và phù hợp với rủi ro.

### Với kiểm thử hành vi sản phẩm

- Chuyển yêu cầu và tiêu chí chấp nhận thành trường hợp kiểm thử.
- Bao phủ luồng thành công, dữ liệu không hợp lệ, quyền truy cập, trường hợp biên và lỗi phụ thuộc.
- Chọn cấp độ unit, integration, API hoặc end-to-end phù hợp.
- Kiểm tra assertion để bảo đảm test xác minh kết quả có ý nghĩa.
- Bổ sung regression test khi sửa lỗi đã xảy ra.

### Với chính sách PR và CI

- Xác định rõ các trạng thái build, test, analysis và quality gate.
- Gắn mọi báo cáo với đúng commit hoặc revision.
- Bảo đảm dữ liệu coverage thuộc đúng lần chạy test.
- Chặn merge khi một điều kiện bắt buộc thất bại theo chính sách repository.
- Giữ log và báo cáo đủ để developer xác định nguyên nhân.
- Theo dõi thời gian pipeline và độ ổn định của test để duy trì phản hồi đáng tin cậy.

## 11. Checklist: đang cần kiểm tra mã hay kiểm thử hành vi?

Khi nhận một cảnh báo hoặc yêu cầu review, hãy tự hỏi:

- [ ] Câu hỏi cần trả lời là về cấu trúc mã hay kết quả chức năng?
- [ ] Bằng chứng hiện có là issue/metric hay kết quả thực thi test?
- [ ] Nếu là vấn đề chất lượng mã, đã xác định rule, vị trí và mức độ ảnh hưởng chưa?
- [ ] Nếu là vấn đề hành vi, đã xác định đầu vào, kết quả mong đợi và điều kiện thực thi chưa?
- [ ] Coverage được tạo từ test của đúng commit và có phạm vi đo rõ ràng không?
- [ ] Các test có assertion xác minh hành vi hay chỉ chạy qua mã?
- [ ] Các vấn đề về complexity, duplication hoặc bảo mật đã được đánh giá trong ngữ cảnh chưa?
- [ ] Sau khi refactor để cải thiện chất lượng, test liên quan đã chạy lại chưa?
- [ ] Sau khi sửa lỗi hành vi, phân tích chất lượng có được chạy lại không?
- [ ] Tất cả điều kiện bắt buộc của PR đã đạt trước khi merge chưa?

## Kết luận

Kiểm tra chất lượng mã và kiểm thử hành vi sản phẩm cùng góp phần tạo ra phần mềm đáng tin cậy, nhưng mỗi hoạt động cung cấp một loại bằng chứng riêng. Kiểm tra chất lượng mã dùng rule, quality profile, issue và metric để đánh giá cách mã được viết, tổ chức và duy trì. Kiểm thử hành vi thực thi phần mềm để xác minh kết quả theo yêu cầu. Coverage là điểm giao: test tạo dữ liệu thực thi, còn hệ thống chất lượng dùng dữ liệu đó làm metric và có thể đưa vào quality gate. Khi CI hiển thị riêng trạng thái build, test, analysis và gate, nhóm có thể xác định đúng nguyên nhân, chọn cách khắc phục phù hợp và ra quyết định merge dựa trên cả chất lượng triển khai lẫn hành vi sản phẩm.
