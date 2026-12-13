# Kiểm tra quy tắc mới trước khi áp dụng diện rộng

Một rule mới có thể giúp phát hiện lỗi mà bộ quy tắc hiện tại bỏ sót, nhưng cũng có thể tạo ra hàng loạt cảnh báo không liên quan, làm chậm pipeline hoặc chặn những pull request (PR) hợp lệ. Nếu bật rule ngay trên toàn bộ repository và đưa nó vào quality gate, nhóm có thể phải xử lý một lượng lớn cảnh báo trước khi biết rule có thực sự hữu ích hay không.

Vì vậy, rule mới cần được kiểm tra có kiểm soát trước khi áp dụng diện rộng. Việc kiểm tra phải chứng minh rule phát hiện được các trường hợp mục tiêu, không báo quá nhiều trường hợp hợp lệ, hoạt động đúng với phiên bản ngôn ngữ và framework của dự án, đồng thời có chi phí thực thi chấp nhận được. Sau đó, nhóm thử nghiệm trong phạm vi nhỏ, theo dõi tác động lên developer và CI, điều chỉnh cấu hình rồi mới đưa vào quality profile dùng chung hoặc quality gate.

## Vì sao không nên bật rule mới ngay trên toàn dự án?

Rule là một phép kiểm tra được định nghĩa để nhận diện mẫu mã có thể gây lỗi, giảm khả năng bảo trì hoặc tạo rủi ro bảo mật. Rule có thể được cung cấp sẵn bởi công cụ hoặc do nhóm tự xây dựng. Dù nguồn nào, rule cũng dựa trên những giả định nhất định về ngôn ngữ, framework, luồng dữ liệu và cách tổ chức mã.

Một rule chưa được kiểm chứng có thể gặp các vấn đề sau:

- **False positive tăng:** rule cảnh báo các trường hợp thực tế an toàn, khiến lập trình viên mất thời gian điều tra và dần bỏ qua kết quả.
- **False negative tồn tại:** rule bỏ sót những biến thể của vấn đề mà nhóm muốn phát hiện, tạo cảm giác an toàn giả.
- **Phạm vi khớp quá rộng:** một pattern tổng quát có thể áp dụng cho mã sinh tự động, test hoặc module không thuộc mục tiêu.
- **Phụ thuộc sai vào phiên bản:** rule hiểu sai cú pháp, API hoặc hành vi framework ở phiên bản mà dự án đang sử dụng.
- **Severity không phù hợp:** cảnh báo có thể bị gán mức nghiêm trọng quá cao hoặc quá thấp, làm sai thứ tự ưu tiên.
- **Chi phí thực thi lớn:** phân tích có thể chậm đáng kể, tiêu thụ tài nguyên CI hoặc làm pipeline không ổn định.
- **Tương tác ngoài dự kiến:** rule mới có thể tạo cảnh báo trùng với rule hiện có, làm thay đổi rating hoặc khiến quality gate thất bại hàng loạt.
- **Hướng dẫn sửa không rõ:** lập trình viên thấy cảnh báo nhưng không hiểu nguyên nhân hoặc không biết cách khắc phục an toàn.

Thử nghiệm trước giúp nhóm tìm các vấn đề này khi phạm vi ảnh hưởng còn nhỏ. Mục tiêu không phải chứng minh rule hoàn hảo trong mọi tình huống, mà là hiểu rõ khả năng phát hiện, giới hạn và chi phí của rule trước khi dựa vào nó để kiểm soát chất lượng.

## Xác định mục tiêu và hợp đồng của rule

Trước khi chạy thử, nhóm cần viết rõ rule nhằm phát hiện điều gì và trường hợp nào được xem là hợp lệ. Mô tả càng cụ thể thì việc tạo dữ liệu thử, đánh giá kết quả và quyết định bật rule càng dễ.

Một hợp đồng rule nên nêu:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Vấn đề mục tiêu | Mẫu lỗi, rủi ro hoặc cấu trúc nào cần phát hiện? |
| Lý do | Vấn đề gây tác động gì đến chức năng, bảo mật hoặc bảo trì? |
| Ngữ cảnh áp dụng | Ngôn ngữ, framework, phiên bản, module và loại file nào nằm trong phạm vi? |
| Điều kiện phát hiện | Những đặc điểm nào khiến rule tạo cảnh báo? |
| Trường hợp hợp lệ | Những trường hợp trông giống mẫu nhưng an toàn cần được bỏ qua? |
| Mức độ | Severity được gán theo hậu quả và độ tin cậy nào? |
| Hướng khắc phục | Developer cần thay đổi gì và có ví dụ sửa đúng không? |
| Giới hạn | Rule không thể phát hiện trường hợp nào hoặc cần review thủ công ở đâu? |
| Chi phí | Thời gian và tài nguyên phân tích dự kiến là bao nhiêu? |

Ví dụ, rule phát hiện truy vấn SQL được tạo bằng cách nối chuỗi cần mô tả rõ liệu nó có theo dõi dữ liệu không tin cậy từ nguồn đầu vào đến điểm thực thi hay chỉ tìm toán tử nối chuỗi trong biểu thức SQL. Hai cách tiếp cận có độ chính xác khác nhau. Nếu rule chỉ khớp cú pháp nối chuỗi, nó có thể báo cả chuỗi hằng được tạo an toàn và bỏ sót truy vấn được xây dựng qua helper hoặc lớp trung gian.

Hợp đồng này là cơ sở để viết test và đánh giá kết quả. Nếu nhóm không thể diễn đạt điều kiện phát hiện và trường hợp loại trừ một cách rõ ràng, rule chưa sẵn sàng để đưa vào profile chung.

## Chuẩn bị bộ dữ liệu thử đại diện

Rule cần được kiểm tra trên các đoạn mã có kết quả mong đợi đã biết. Một bộ dữ liệu tốt gồm cả trường hợp cần phát hiện và trường hợp không nên phát hiện, đồng thời phản ánh cách mã thực tế được viết trong repository.

### Trường hợp dương tính: rule phải phát hiện

Trường hợp dương tính (positive case) là đoạn mã chứa mẫu mà rule được thiết kế để nhận diện. Mỗi trường hợp nên gắn với lý do vì sao nó thuộc phạm vi rule và cảnh báo mong đợi là gì.

Ví dụ với rule phát hiện truy vấn SQL không tham số hóa:

```java
String sql = "SELECT id FROM customer WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

Nếu `email` đến từ dữ liệu không tin cậy và được ghép trực tiếp vào câu truy vấn, rule phân tích luồng dữ liệu nên phát hiện đường đi từ nguồn đến điểm thực thi. Trường hợp này là ví dụ dương tính cho mục tiêu kiểm tra.

### Trường hợp âm tính: rule không nên phát hiện

Trường hợp âm tính (negative case) là đoạn mã có hình thức tương tự nhưng an toàn hoặc nằm ngoài mục tiêu. Đây là dữ liệu quan trọng để đo false positive.

```java
String sql = "SELECT id FROM customer WHERE status = 'ACTIVE'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

Chuỗi truy vấn ở đây là hằng số, không ghép dữ liệu đầu vào. Nếu mục tiêu của rule là phát hiện dữ liệu không tin cậy được đưa vào SQL, cảnh báo ở trường hợp này có thể là false positive. Một rule chỉ dò `executeQuery` hoặc toán tử `+` mà không xét ngữ cảnh có thể khớp quá rộng.

### Trường hợp biên và biến thể

Ngoài các trường hợp rõ ràng, cần tạo các biến thể như:

- Dữ liệu đi qua một hoặc nhiều phương thức trung gian trước khi đến điểm sử dụng.
- Dữ liệu đã được kiểm tra, chuẩn hóa hoặc ràng buộc theo một hợp đồng xác định.
- Cùng API được gọi trong mã sản phẩm, mã test và mã sinh tự động.
- Cú pháp khác nhau do overload, generic, lambda hoặc annotation.
- Framework hoặc thư viện có cách triển khai wrapper riêng.
- Mã có nhiều module và dependency khác phiên bản.
- Mẫu tương tự nhưng không thực sự thực thi hành vi mà rule quan tâm.

Với rule complexity, bộ thử nên gồm hàm ít nhánh, hàm có đúng ngưỡng, hàm vượt ngưỡng, biểu thức điều kiện lồng nhau và cấu trúc mà công cụ đếm khác nhau. Với rule code smell, cần có ví dụ refactor hợp lệ để chắc rằng rule không ép mọi mã về một kiểu hình thức duy nhất.

### Dùng cả ví dụ tổng hợp và mã thật

Ví dụ nhỏ, độc lập giúp kiểm tra logic của rule và dễ xác định kết quả mong đợi. Tuy nhiên, chúng không thay thế được việc thử trên mã thật. Repository thực tế có framework, helper, naming convention và cấu trúc module mà ví dụ tổng hợp thường không thể hiện.

Nên kết hợp:

1. **Fixture nhỏ có kết quả xác định:** mỗi trường hợp dương tính và âm tính có thể chạy tự động trong test của rule.
2. **Corpus đại diện:** tập mã đã được rà soát từ nhiều module, ngôn ngữ hoặc phiên bản framework nằm trong phạm vi.
3. **Lịch sử commit:** các phiên bản mã trước đây giúp xem rule sẽ tác động thế nào đến cảnh báo tồn đọng.
4. **PR gần đây:** cho biết rule có tạo nhiễu trong thay đổi hàng ngày hay không.

Không nên chỉ chọn một module sạch hoặc một vài file dễ phân tích rồi kết luận rule phù hợp toàn dự án.

## Đo chất lượng phát hiện bằng precision và recall

Khi có bộ dữ liệu đã được con người xác định nhãn đúng, nhóm có thể đánh giá khả năng phát hiện của rule bằng precision và recall. Hai chỉ số này nhìn từ hai góc khác nhau.

- **True positive (TP):** rule phát hiện một trường hợp thực sự thuộc mục tiêu.
- **False positive (FP):** rule cảnh báo một trường hợp không phải vấn đề cần phát hiện.
- **False negative (FN):** trường hợp thực sự thuộc mục tiêu nhưng rule bỏ sót.

Precision và recall được tính như sau:

\[
\text{Precision} = \frac{TP}{TP + FP} \times 100\%
\]

\[
\text{Recall} = \frac{TP}{TP + FN} \times 100\%
\]

Precision cao nghĩa là phần lớn cảnh báo của rule là đúng theo bộ dữ liệu đã gán nhãn. Recall cao nghĩa là rule tìm được phần lớn trường hợp mục tiêu trong bộ dữ liệu đó. Một rule có precision cao nhưng recall thấp có thể bỏ sót nhiều biến thể. Một rule có recall cao nhưng precision thấp có thể tạo quá nhiều cảnh báo không liên quan.

Ví dụ, nhóm thử rule trên 100 trường hợp đã được review. Trong đó, rule cảnh báo 30 trường hợp; 27 trường hợp thực sự thuộc mục tiêu và 3 trường hợp không thuộc mục tiêu. Bộ dữ liệu có tổng cộng 36 trường hợp mục tiêu, nên rule đã bỏ sót 9 trường hợp.

\[
\text{Precision} = \frac{27}{27 + 3} = 90\%
\]

\[
\text{Recall} = \frac{27}{27 + 9} = 75\%
\]

Rule có precision 90% và recall 75% trên bộ thử này. Điều đó cho thấy phần lớn cảnh báo là có ích, nhưng vẫn còn một phần tư số trường hợp mục tiêu bị bỏ sót. Nhóm cần xem các trường hợp FN để quyết định có mở rộng rule hay chấp nhận giới hạn đã ghi nhận.

Các tỷ lệ trên chỉ phản ánh corpus được chọn và cách gán nhãn. Nếu corpus không có đủ biến thể hoặc chứa quá nhiều ví dụ tương tự nhau, số liệu có thể tạo cảm giác tốt hơn thực tế. Với phân tích tĩnh trên repository lớn, true negative thường khó đếm đầy đủ vì không thể xác minh thủ công mọi vị trí không bị cảnh báo. Do đó, precision và recall thường được ước lượng trên bộ dữ liệu kiểm thử có chủ đích, không phải bằng chứng tuyệt đối về toàn bộ mã.

### Đừng tối ưu precision bằng cách làm rule quá hẹp

Nếu rule chỉ phát hiện một cú pháp rất cụ thể, false positive có thể giảm nhưng nhiều biến thể nguy hiểm sẽ bị bỏ sót. Ngược lại, nếu rule được mở rộng để khớp mọi trường hợp gần giống, số cảnh báo không liên quan có thể tăng.

Nhóm cần cân bằng precision và recall dựa trên hậu quả của từng loại vấn đề. Với vulnerability nghiêm trọng, bỏ sót một trường hợp có thể gây tác động lớn; nhóm có thể chấp nhận thêm một số cảnh báo cần review thủ công. Với code smell mang tính khuyến nghị, precision thấp có thể khiến developer mất niềm tin và bỏ qua rule. Không có một ngưỡng precision/recall chung cho mọi rule.

## Kiểm tra tính đúng đắn của rule theo nhiều lớp

Một rule nên được kiểm tra ở cấp logic, cấp repository và cấp quy trình. Mỗi lớp phát hiện một loại vấn đề khác nhau.

### Test logic của rule

Nếu nhóm tự viết rule hoặc tùy chỉnh rule có hỗ trợ test, hãy tạo test tự động cho từng fixture. Kiểm tra không chỉ việc có cảnh báo mà còn vị trí, loại issue, message, severity và cách rule xử lý nhiều cảnh báo trong cùng file.

Test cần bao gồm:

- Positive cases mà rule bắt buộc phát hiện.
- Negative cases mà rule phải bỏ qua.
- Boundary cases tại ngưỡng hoặc điều kiện chuyển tiếp.
- Regression cases cho các false positive đã từng được sửa.
- Phiên bản cú pháp hoặc framework nằm trong phạm vi hỗ trợ.

Khi thay đổi implementation hoặc cấu hình rule, chạy lại toàn bộ bộ test để tránh sửa một trường hợp nhưng làm hỏng trường hợp khác.

### Replay trên corpus đại diện

Chạy rule trên bản sao hoặc snapshot của repository để biết số cảnh báo và vị trí cụ thể. So sánh kết quả với bộ rule hiện tại nhằm xác định cảnh báo mới, cảnh báo trùng lặp và thay đổi về thời gian phân tích.

Nên chọn corpus có đủ module quan trọng, mã sản phẩm, test, mã sinh và các framework đang dùng. Nếu rule chỉ áp dụng cho một module, phạm vi thử có thể hẹp hơn nhưng cần giải thích vì sao module đó đại diện cho các trường hợp mục tiêu.

### Review thủ công kết quả

Không chỉ nhìn số lượng cảnh báo. Người có chuyên môn cần lấy mẫu cả cảnh báo và trường hợp không cảnh báo để xác minh:

- Cảnh báo có thực sự thỏa điều kiện của rule không?
- Message có giải thích đúng vấn đề và vị trí không?
- Có trường hợp an toàn nào bị báo nhầm không?
- Có biến thể mục tiêu nào không bị phát hiện không?
- Hướng sửa có an toàn và phù hợp với kiến trúc không?

Khi chọn mẫu, ưu tiên các cảnh báo severity cao, các module quan trọng, các pattern mới và các nhóm trường hợp mà rule vừa thay đổi. Ghi lại lý do kết luận để có thể tái sử dụng làm fixture.

### Đo hiệu năng và độ ổn định

Chạy thử trên cùng môi trường và cùng commit nhiều lần khi cần để xác định độ biến động. Ghi nhận thời gian phân tích, mức sử dụng tài nguyên nếu có, tỷ lệ pipeline thất bại và khả năng tái lập kết quả. Rule không nên tạo ra timeout hoặc khiến pipeline lúc đạt lúc thất bại vì điều kiện không ổn định.

## Tinh chỉnh rule và cấu hình profile

Khi kết quả thử chưa đạt, nhóm cần xác định nguyên nhân trước khi sửa. Vấn đề có thể nằm trong logic rule, phạm vi file, tham số, severity, cách nhận diện framework hoặc dữ liệu đầu vào của analyzer.

### Điều chỉnh phạm vi áp dụng

Có thể giới hạn rule theo ngôn ngữ, module, source root hoặc loại file. Tuy nhiên, phạm vi cần phản ánh ranh giới kỹ thuật thực tế. Không nên loại cả thư mục lớn chỉ để giảm cảnh báo nếu trong đó còn mã sản phẩm quan trọng.

### Điều chỉnh tham số

Một số rule cho phép cấu hình ngưỡng, danh sách API, package hoặc pattern. Thay đổi tham số cần có ví dụ chứng minh tác động. Ví dụ, nếu rule complexity cảnh báo hàm có điểm lớn hơn một ngưỡng, nhóm nên xem phân bố complexity và loại hàm trong dự án trước khi chọn giá trị.

### Điều chỉnh severity

Severity cần phản ánh mức hậu quả và độ tin cậy của phát hiện theo định nghĩa công cụ. Nếu rule chỉ là khuyến nghị về khả năng bảo trì, gán mức blocker có thể khiến gate bị chặn không phù hợp. Nếu rule phát hiện điểm yếu bảo mật có thể khai thác, mức quá thấp có thể khiến vấn đề không được chú ý.

Không dùng severity để thay thế priority. Một cảnh báo có thể giữ nguyên severity theo rule nhưng được nhóm lên lịch xử lý khác nhau tùy mức phơi nhiễm và tác động nghiệp vụ.

### Chỉnh message và hướng khắc phục

Message nên nêu vấn đề cụ thể, vị trí hoặc biểu thức liên quan và lý do cần quan tâm. Hướng sửa cần đủ rõ để developer biết cách xử lý mà không tạo ra một vấn đề khác. Với rule phức tạp, liên kết đến tài liệu nội bộ hoặc ví dụ chuẩn có thể giúp giảm thời gian triage.

### Kiểm tra tương tác với profile hiện có

Quality profile là tập hợp rule và cấu hình được áp dụng cho một ngôn ngữ hoặc phạm vi. Trước khi thêm rule mới vào profile dùng chung, kiểm tra xem có rule khác đã phát hiện cùng mẫu, có xung đột về severity hoặc có nhiều cảnh báo trùng trên một đoạn mã không.

Nếu hai rule phát hiện cùng một vấn đề nhưng message và cách phân loại khác nhau, nhóm cần quyết định giữ rule nào, kết hợp chúng hay điều chỉnh phạm vi. Profile cũng cần được quản lý phiên bản hoặc có lịch sử thay đổi để kết quả trước và sau có thể giải thích.

## Thử nghiệm trong phạm vi nhỏ trước khi triển khai rộng

Sau khi test logic và replay corpus, hãy triển khai theo từng giai đoạn. Có thể dùng chế độ chỉ báo cáo (report-only) hoặc profile thử nghiệm để quan sát tác động mà chưa chặn merge.

### Giai đoạn 1: Chạy thử ngoại tuyến

Chạy rule trên fixture và snapshot repository. Xác nhận các trường hợp dương tính, âm tính, trường hợp biên, precision/recall ước lượng và thời gian thực thi. Sửa các lỗi rõ ràng trước khi chuyển sang CI.

### Giai đoạn 2: Report-only trên CI

Bật rule ở chế độ chỉ báo cáo cho một số repository hoặc module đại diện. Kết quả được lưu để nhóm xem nhưng chưa làm quality gate thất bại. Giai đoạn này cho biết rule hoạt động trong môi trường build thật, có đủ bytecode và dependency, và developer có hiểu message hay không.

### Giai đoạn 3: Pilot với nhóm nhỏ

Chọn một nhóm sở hữu module hoặc repository phù hợp. Thông báo rõ mục tiêu, thời gian thử, cách phản hồi false positive và cách ghi nhận issue. Thu thập phản hồi từ người trực tiếp sửa cảnh báo: họ có hiểu rule không, có thể tái hiện vấn đề không, và hướng sửa có hợp lý không?

### Giai đoạn 4: Áp dụng gate có giới hạn

Khi rule đã ổn định, có thể đưa điều kiện vào quality gate cho mã mới hoặc một phạm vi nhỏ. Theo dõi số PR bị chặn, lý do thất bại, thời gian xử lý và ngoại lệ được yêu cầu. Nếu rule tạo ảnh hưởng không mong muốn, quay lại report-only hoặc profile trước đó theo quy trình đã định.

### Giai đoạn 5: Mở rộng và giám sát

Mở rộng sang các module hoặc repository khác sau khi pilot đạt tiêu chí. Ghi rõ profile, phiên bản rule, phạm vi và ngày áp dụng. Tiếp tục theo dõi chất lượng cảnh báo sau khi mở rộng vì các module mới có thể có cách dùng framework khác với corpus ban đầu.

```mermaid
flowchart TD
    A[Định nghĩa mục tiêu và hợp đồng rule] --> B[Tạo fixture dương tính, âm tính và biên]
    B --> C[Test logic và replay corpus]
    C --> D{Đạt tiêu chí thử nghiệm?}
    D -->|Không| E[Phân tích FP, FN, phạm vi và hiệu năng]
    E --> B
    D -->|Có| F[Report-only trên CI]
    F --> G[Pilot với nhóm nhỏ]
    G --> H{Tác động chấp nhận được?}
    H -->|Không| E
    H -->|Có| I[Áp dụng gate có giới hạn]
    I --> J[Theo dõi và mở rộng dần]
```

## Tiêu chí quyết định rule đã sẵn sàng

Không nên quyết định chỉ dựa trên một tỷ lệ hoặc số lượng cảnh báo. Cần đánh giá đồng thời tính đúng đắn, mức hữu ích, khả năng vận hành và tác động đến nhóm phát triển.

| Tiêu chí | Bằng chứng cần có | Dấu hiệu chưa sẵn sàng |
|---|---|---|
| Đúng mục tiêu | Positive cases được phát hiện đúng | Bỏ sót mẫu cơ bản đã cam kết |
| Ít cảnh báo sai | Negative cases và mẫu cảnh báo thật đã được review | Nhiều false positive hoặc kết luận phụ thuộc suy đoán |
| Bao phủ biến thể quan trọng | Corpus có framework, phiên bản và pattern thực tế | Chỉ chạy được với một cú pháp hẹp |
| Severity phù hợp | Mức độ gắn với hậu quả và độ tin cậy | Cảnh báo nhẹ bị gán mức chặn hoặc rủi ro cao bị hạ thấp |
| Hướng sửa rõ | Developer hiểu và có thể áp dụng cách khắc phục | Message mơ hồ hoặc hướng sửa gây hồi quy |
| Hiệu năng ổn định | Thời gian và tài nguyên trong giới hạn CI | Timeout, dao động lớn hoặc lỗi ngẫu nhiên |
| Tương thích | Hoạt động với phiên bản ngôn ngữ và framework được hỗ trợ | Phân tích sai cú pháp hoặc thiếu module |
| Có chủ sở hữu | Có người duy trì rule, profile và xử lý phản hồi | Không ai chịu trách nhiệm khi rule sai hoặc cần cập nhật |
| Có kế hoạch triển khai | Có report-only, pilot, theo dõi và phương án quay lại | Bật toàn bộ cùng lúc mà không có dữ liệu thử |

Ngưỡng chấp nhận cần được xác định trước pilot và phù hợp loại rule. Ví dụ, rule bảo mật có thể ưu tiên recall cao và chấp nhận một số hotspot cần review; rule style hoặc maintainability cần precision đủ tốt để không tạo nhiễu trong mỗi PR. Nhóm cần ghi rõ lý do chọn ngưỡng thay vì áp dụng một tỷ lệ chung cho mọi rule.

## Theo dõi tác động sau khi bật rule

Sau rollout, việc kiểm tra chưa kết thúc. Rule có thể trở nên kém chính xác khi framework nâng phiên bản, mã nguồn thay đổi hoặc nhóm áp dụng một pattern mới.

Những thông tin nên theo dõi gồm:

- **Số cảnh báo theo thời gian:** phân biệt cảnh báo mới, tồn đọng và tái xuất hiện.
- **Tỷ lệ false positive được xác nhận:** cho biết rule có đang tạo nhiễu hay không.
- **Tỷ lệ issue được xác nhận là đúng:** phản ánh mức hữu ích của cảnh báo sau triage.
- **Số PR bị chặn:** xem rule có gây gián đoạn bất thường hoặc làm gate thất bại hàng loạt không.
- **Thời gian triage và khắc phục:** đo chi phí mà rule tạo ra cho developer và reviewer.
- **Thời gian phân tích CI:** xác định rule có làm pipeline chậm đáng kể không.
- **Số ngoại lệ:** xem có module hoặc pattern nào liên tục phải miễn trừ và tìm nguyên nhân chung.
- **Phản hồi của developer:** ghi nhận message khó hiểu, hướng sửa thiếu hoặc trường hợp thực tế rule xử lý sai.

Khi số false positive tăng, cần phân tích theo rule, module, phiên bản framework và loại file để xác định nguyên nhân. Không nên tắt rule toàn dự án ngay khi một nhóm gặp trường hợp đặc biệt. Có thể cần sửa logic, điều chỉnh phạm vi hoặc tạo ngoại lệ hẹp có lý do.

## Quản lý ngoại lệ trong giai đoạn thử nghiệm

Trong pilot, có thể xuất hiện một số trường hợp hợp lệ nhưng rule chưa nhận diện được. Nhóm cần có quy trình ghi nhận để tránh biến ngoại lệ tạm thời thành cấu hình không kiểm soát.

Một ngoại lệ nên có:

- ID hoặc liên kết đến issue và vị trí mã.
- Rule và phiên bản profile liên quan.
- Lý do kỹ thuật khiến cảnh báo không áp dụng trong ngữ cảnh đó.
- Bằng chứng xác minh, ví dụ hợp đồng dữ liệu hoặc kiểm soát ở tầng khác.
- Phạm vi loại trừ nhỏ nhất có thể.
- Người phê duyệt và chủ sở hữu.
- Thời điểm hoặc điều kiện rà soát lại.

Nếu phát hiện là false positive, ghi rõ bằng chứng và dùng cơ chế xử lý issue cụ thể của công cụ nếu có. Nếu vấn đề có thật nhưng được hoãn sửa, ghi nhận là chấp nhận rủi ro hoặc won't fix theo workflow phù hợp. Không dùng nhãn false positive để làm quality gate đạt khi chưa xác minh.

## Rollout và rollback profile an toàn

Trước khi mở rộng rule, lưu cấu hình profile hiện tại, phiên bản rule, tham số, severity, phạm vi và quality gate đang sử dụng. Việc này giúp nhóm biết thay đổi nào gây ra tác động và có thể khôi phục cấu hình trước nếu cần.

Khi rollout:

1. Thay đổi profile qua quy trình review cấu hình.
2. Ghi rõ rule mới, lý do, phạm vi và trạng thái report-only hay gate-enforced.
3. Thông báo cho nhóm sở hữu module và người review PR.
4. Theo dõi kết quả trong thời gian pilot đã thống nhất.
5. Chỉ mở rộng sau khi các tiêu chí chấp nhận được đáp ứng.

Khi cần rollback:

1. Xác định tác động gây ra quyết định rollback, ví dụ false positive diện rộng, lỗi analyzer hoặc thời gian CI tăng vượt giới hạn.
2. Khôi phục phiên bản profile hoặc tham số đã lưu, hoặc chuyển rule về report-only nếu đó là phương án được hỗ trợ.
3. Chạy lại một số PR đại diện để xác minh pipeline hoạt động bình thường.
4. Ghi nhận nguyên nhân, phạm vi bị ảnh hưởng và dữ liệu thử nghiệm cần bổ sung.
5. Chỉ thử rollout lại sau khi rule đã được sửa và bộ test được cập nhật.

Rollback cấu hình không xóa lịch sử issue hoặc quyết định đã được ghi nhận. Cần giữ dữ liệu để giải thích vì sao rule bị tắt và tránh lặp lại cùng lỗi triển khai.

## Ví dụ: thử nghiệm rule phát hiện API xử lý đường dẫn không an toàn

Một nhóm muốn bổ sung rule phát hiện việc sử dụng dữ liệu đầu vào để tạo đường dẫn file. Mục tiêu là nhận diện trường hợp người dùng có thể cung cấp đường dẫn vượt ra ngoài thư mục được phép.

Nhóm bắt đầu bằng cách xác định nguồn dữ liệu, các API thao tác file và điều kiện kiểm tra đường dẫn. Bộ fixture gồm:

- Trường hợp dương tính: đường dẫn từ request được dùng trực tiếp để mở file.
- Trường hợp âm tính: tên file được chọn từ danh sách cố định do ứng dụng kiểm soát.
- Trường hợp biên: dữ liệu đi qua helper, được chuẩn hóa hoặc kiểm tra thư mục gốc trước khi sử dụng.
- Trường hợp framework: đường dẫn được tạo bởi abstraction nội bộ và wrapper thư viện.

Test logic xác nhận rule tìm được trường hợp dương tính và bỏ qua trường hợp âm tính. Sau đó, nhóm replay rule trên các module có chức năng upload, download và import file. Review thủ công các cảnh báo cho thấy một số trường hợp đã được kiểm tra bằng allowlist nhưng rule chưa hiểu helper nội bộ. Nhóm cập nhật mô hình nhận diện helper và thêm các fixture hồi quy.

Khi chạy report-only trên CI, nhóm ghi nhận số cảnh báo, false positive, thời gian phân tích và phản hồi của developer. Sau pilot, rule được bật cho mã mới trong module upload trước, với hướng dẫn review rõ ràng. Khi kết quả ổn định, nhóm mới mở rộng sang các module khác. Nếu framework hoặc helper thay đổi, bộ test và corpus cần được cập nhật trước khi thay đổi rule.

Ví dụ cho thấy một rule bảo mật cần hiểu nguồn dữ liệu, điểm sử dụng và biện pháp bảo vệ trong ngữ cảnh. Chỉ tìm một lời gọi API nhạy cảm thường chưa đủ để kết luận có lỗ hổng.

## Những sai lầm cần tránh

- **Bật rule trực tiếp trên toàn bộ profile:** chưa có dữ liệu về false positive, hiệu năng và ảnh hưởng đến gate.
- **Chỉ test positive cases:** biết rule phát hiện được ví dụ mục tiêu nhưng không biết nó báo nhầm bao nhiêu trường hợp.
- **Chỉ thử trên fixture nhỏ:** bỏ qua framework, module và pattern thật của repository.
- **Dùng số cảnh báo làm thước đo duy nhất:** nhiều cảnh báo không đồng nghĩa rule tốt; ít cảnh báo không đồng nghĩa rule chính xác.
- **Không kiểm tra false negative:** bỏ sót biến thể quan trọng nhưng vẫn kết luận rule đạt vì các ví dụ dương tính đơn giản đều được phát hiện.
- **Chỉnh severity để giảm số gate thất bại:** thay đổi mức nghiêm trọng không giải quyết nguyên nhân rule sai.
- **Loại trừ thư mục rộng:** che cả mã hợp lệ và vấn đề thật thay vì sửa điều kiện phát hiện.
- **Không ghi phiên bản profile:** khó tái hiện vì sao kết quả thay đổi giữa các lần chạy.
- **Không có người sở hữu rule:** phản hồi từ developer không được xử lý và rule dần lỗi thời.
- **Không có kế hoạch rollback:** khi rule gây gián đoạn, nhóm không biết cách khôi phục cấu hình an toàn.

## Checklist trước khi áp dụng rule diện rộng

- [ ] Mục tiêu, phạm vi, giả định và giới hạn của rule được mô tả rõ.
- [ ] Có fixture dương tính, âm tính, trường hợp biên và regression cases.
- [ ] Rule đã được chạy trên corpus đại diện và các module quan trọng.
- [ ] Cảnh báo và mẫu không cảnh báo đã được review thủ công.
- [ ] Precision/recall được ước lượng trên bộ dữ liệu có nhãn phù hợp khi có thể.
- [ ] Severity, message và hướng khắc phục phù hợp với bản chất vấn đề.
- [ ] Tương thích với phiên bản ngôn ngữ, framework và build của dự án.
- [ ] Thời gian phân tích và độ ổn định CI nằm trong giới hạn chấp nhận.
- [ ] Tương tác với rule, profile và quality gate hiện có đã được kiểm tra.
- [ ] Có giai đoạn report-only, pilot, tiêu chí mở rộng và phương án rollback.
- [ ] Có chủ sở hữu, quy trình tiếp nhận false positive và lịch rà soát.
- [ ] Phiên bản profile và quyết định rollout được ghi nhận.

## Kết luận

Rule mới cần được đánh giá bằng dữ liệu thử có nhãn, corpus đại diện và phản hồi từ quy trình phát triển thật. Positive cases cho biết rule có tìm được vấn đề mục tiêu; negative cases giúp phát hiện false positive; các biến thể và review thủ công giúp tìm false negative. Precision, recall, severity, hiệu năng và mức tác động lên CI cung cấp các góc nhìn bổ sung. Khi rule đã qua kiểm tra logic, replay, report-only và pilot, nhóm có thể mở rộng dần qua quality profile và quality gate, đồng thời giữ phiên bản cấu hình, chủ sở hữu và phương án rollback để duy trì độ tin cậy lâu dài.
