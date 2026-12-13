# Phát hiện đúng, báo sai và vấn đề bị bỏ sót

Một công cụ phân tích mã có thể cảnh báo một dòng code là nguy hiểm dù ngữ cảnh cho thấy nó an toàn. Đây là một phát hiện báo sai (false positive). Ngược lại, một lỗi thực sự có thể tồn tại nhưng công cụ không đưa ra cảnh báo nào. Đây là vấn đề bị bỏ sót (false negative). Cả hai trường hợp đều ảnh hưởng đến chất lượng của continuous inspection: báo sai làm nhóm mất thời gian và dần bỏ qua cảnh báo; bỏ sót tạo cảm giác an toàn trong khi rủi ro vẫn còn.

Muốn sử dụng rule và quality profile hiệu quả, nhóm cần phân biệt độ đúng của phát hiện với loại và mức độ nghiêm trọng của vấn đề. Một phát hiện có thể là bug, vulnerability hoặc code smell; mỗi phát hiện lại có thể đúng, báo sai hoặc chưa được phát hiện. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, hướng dẫn cách phân loại kết quả, xác minh cảnh báo, đo chất lượng phát hiện và cải thiện rule dựa trên bằng chứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt true positive, false positive, false negative và true negative.
- Giải thích precision và recall, cũng như giới hạn của hai chỉ số.
- Phân biệt tính đúng của phát hiện với loại issue, severity, confidence và priority.
- Xác minh một cảnh báo bằng source, luồng dữ liệu, test và ngữ cảnh thực tế.
- Điều tra các nguyên nhân khiến công cụ báo sai hoặc bỏ sót vấn đề.
- Điều chỉnh rule, quality profile, phạm vi phân tích và quality gate mà không làm giảm khả năng phát hiện ngoài ý muốn.
- Quản lý ngoại lệ và theo dõi chất lượng phát hiện qua các lần CI.

## 2. Bốn kết quả khi công cụ phân tích

Để phân loại kết quả, cần so sánh hai điều: **thực tế có vấn đề hay không** và **công cụ có phát cảnh báo hay không**. Khi đã xác minh thực tế, mỗi trường hợp thuộc một trong bốn nhóm:

| Thực tế | Công cụ phát cảnh báo | Phân loại | Ý nghĩa |
|---|---|---|---|
| Có vấn đề | Có | **True positive (TP)** – phát hiện đúng | Cảnh báo tương ứng với một vấn đề có thật. |
| Không có vấn đề | Có | **False positive (FP)** – báo sai | Công cụ cảnh báo nhưng ngữ cảnh không thỏa điều kiện có vấn đề. |
| Có vấn đề | Không | **False negative (FN)** – bỏ sót | Vấn đề có thật nhưng công cụ không phát hiện. |
| Không có vấn đề | Không | **True negative (TN)** – loại trừ đúng | Công cụ không cảnh báo và thực tế không có vấn đề thuộc phạm vi đang xét. |

```mermaid
flowchart TD
    A[Một tình huống trong mã] --> B{Thực tế có vấn đề?}
    B -- Có --> C{Công cụ có cảnh báo?}
    B -- Không --> D{Công cụ có cảnh báo?}
    C -- Có --> TP[True positive: phát hiện đúng]
    C -- Không --> FN[False negative: bỏ sót]
    D -- Có --> FP[False positive: báo sai]
    D -- Không --> TN[True negative: không cảnh báo đúng]
```

Ví dụ với rule phát hiện truy vấn SQL được tạo bằng cách nối chuỗi:

- **TP:** dữ liệu do người dùng kiểm soát được nối trực tiếp vào câu SQL và công cụ cảnh báo đúng vị trí.
- **FP:** công cụ cảnh báo một truy vấn có tham số hóa an toàn vì không nhận diện được API wrapper của framework.
- **FN:** một truy vấn nguy hiểm nằm trong helper hoặc đường gọi không được rule theo dõi nên không có cảnh báo.
- **TN:** truy vấn dùng tham số đúng cách và công cụ không phát cảnh báo.

TN thường khó đếm trong thực tế. Nhóm không thể dễ dàng liệt kê mọi đoạn mã không có lỗi để xác nhận tất cả đều được công cụ xử lý đúng. Vì vậy, báo cáo precision/recall cần nói rõ tập mẫu đã kiểm tra, cách xác định ground truth và những giới hạn của mẫu.

## 3. Phân biệt độ đúng với loại và mức độ của vấn đề

Các chiều phân loại sau trả lời những câu hỏi khác nhau:

| Chiều phân loại | Câu hỏi | Ví dụ |
|---|---|---|
| **Loại issue** | Vấn đề thuộc nhóm nào? | Bug, vulnerability, code smell, vi phạm kiến trúc. |
| **Độ đúng của phát hiện** | Cảnh báo có phản ánh vấn đề thực tế không? | TP hoặc FP; vấn đề chưa được phát hiện là FN. |
| **Severity** | Nếu vấn đề là thật, mức độ nghiêm trọng kỹ thuật là bao nhiêu? | Critical, high, medium, low theo thang của công cụ/chính sách. |
| **Confidence** | Công cụ chắc chắn đến mức nào rằng điều kiện rule đã xảy ra? | High, medium, low hoặc xác suất theo công cụ. |
| **Priority** | Nhóm nên xử lý trước đến mức nào? | Ưu tiên theo tác động sản phẩm, khả năng xảy ra, phạm vi và thời hạn. |

Không nên gọi một issue là false positive chỉ vì nó có severity thấp hoặc nhóm quyết định chưa sửa. Nếu vấn đề có thật nhưng tác động nhỏ, đó vẫn là phát hiện đúng; nhóm có thể xếp priority thấp hoặc ghi nhận chấp nhận rủi ro. Ngược lại, một cảnh báo có severity cao vẫn có thể là false positive nếu ngữ cảnh chứng minh điều kiện nguy hiểm không xảy ra.

Confidence cũng không thay thế việc xác minh. Một rule có confidence cao có thể vẫn báo sai do thiếu ngữ cảnh; một cảnh báo confidence thấp có thể chỉ ra rủi ro đáng kiểm tra ở khu vực quan trọng.

## 4. Precision và recall đo điều gì?

Precision và recall thường được dùng để đánh giá chất lượng của một bộ phát hiện trên một tập mẫu đã gán nhãn.

**Precision** trả lời: trong số cảnh báo mà công cụ đưa ra, có bao nhiêu cảnh báo đúng?

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

Precision thấp nghĩa là nhiều cảnh báo không đúng, làm tăng công sức triage và nguy cơ nhóm mất niềm tin vào công cụ.

**Recall** trả lời: trong số vấn đề thực sự có trong tập mẫu, công cụ phát hiện được bao nhiêu?

\[
\text{Recall} = \frac{TP}{TP + FN}
\]

Recall thấp nghĩa là nhiều vấn đề thật bị bỏ sót. Với các vấn đề bảo mật hoặc tính đúng đắn có tác động cao, bỏ sót có thể gây hậu quả lớn.

### Ví dụ tính toán

Giả sử nhóm đánh giá một rule trên 100 trường hợp đã được chuyên gia xác minh:

- 30 trường hợp có vấn đề thật và công cụ cảnh báo đúng (TP = 30).
- 10 cảnh báo không tương ứng với vấn đề thật (FP = 10).
- 5 vấn đề thật không được công cụ phát hiện (FN = 5).
- 55 trường hợp không có vấn đề và không bị cảnh báo (TN = 55).

Khi đó:

\[
\text{Precision} = \frac{30}{30+10} = 75\%
\]

\[
\text{Recall} = \frac{30}{30+5} \approx 85.7\%
\]

Rule phát hiện được khoảng 85.7% vấn đề trong tập mẫu, nhưng một phần tư số cảnh báo là báo sai. Nhóm cần cân nhắc cả hai mặt trước khi dùng rule làm điều kiện chặn merge.

### Giới hạn khi đọc precision và recall

- Kết quả chỉ phản ánh tập mẫu được đánh giá; mẫu không đại diện có thể tạo ra con số đẹp nhưng thiếu ý nghĩa.
- Ground truth cần được xác minh bởi người có chuyên môn và có hướng dẫn gán nhãn nhất quán.
- Một issue có thể xuất hiện nhiều lần ở nhiều vị trí; cách đếm theo finding, file hay root cause sẽ làm kết quả khác nhau.
- Precision/recall thay đổi theo ngôn ngữ, framework, cấu hình rule và loại repository.
- Không nên so sánh hai phiên bản công cụ nếu phạm vi, mẫu và cách gán nhãn khác nhau mà không ghi chú.

Không có một ngưỡng precision hoặc recall chung cho mọi rule. Rule chặn merge cần có độ tin cậy và mức hữu ích phù hợp với tác động của vi phạm. Với rule bảo mật quan trọng, nhóm có thể chấp nhận điều tra thêm để giữ recall cao; với cảnh báo phong cách ít rủi ro, precision cao có thể quan trọng hơn để giảm nhiễu.

## 5. Vì sao công cụ báo sai?

False positive thường xuất hiện khi rule nhìn thấy một mẫu cú pháp giống nguy hiểm nhưng không hiểu đủ ngữ cảnh để xác nhận điều kiện thực sự xảy ra.

### Thiếu hiểu biết về framework hoặc abstraction

Công cụ có thể không nhận diện một API wrapper, helper hoặc thư viện đã xử lý an toàn dữ liệu. Ví dụ, rule tìm nối chuỗi trong SQL nhìn thấy một hàm tạo query, nhưng không biết giá trị đã được bind bằng parameter trước đó.

### Phân tích luồng dữ liệu chưa đầy đủ

Rule taint analysis có thể không hiểu dữ liệu đã được validate, encode hoặc sanitize qua một hàm tùy chỉnh. Nó tiếp tục đánh dấu dữ liệu là không an toàn và báo cảnh báo ở sink, dù đường đi thực tế đã có kiểm soát phù hợp. Cũng có thể công cụ không nhận diện sanitizer đúng vì cấu hình thiếu.

### Cấu hình và phạm vi phân tích sai

Pattern source, test, generated code, thư mục loại trừ hoặc classpath có thể không đúng. Công cụ đọc thiếu dependency, dùng sai phiên bản framework hoặc không có cấu hình build cần thiết nên diễn giải mã không chính xác.

### Rule quá rộng hoặc không phù hợp với ngữ cảnh

Một rule được bật cho mọi package có thể không phù hợp với mã test, adapter, mã tương thích ngược hoặc một convention riêng của dự án. Nếu rule chỉ nhận diện hình thức mà không xét vai trò của thành phần, cảnh báo sẽ tăng.

### Baseline và metadata không nhất quán

Một issue cũ có thể bị hiển thị như mới nếu baseline thay đổi. Metadata SCM thiếu hoặc commit tham chiếu sai cũng có thể làm vị trí và trạng thái issue bị diễn giải không đúng. Đây là vấn đề về kết quả báo cáo; cần kiểm tra trước khi gán nhãn false positive cho rule.

## 6. Vì sao công cụ bỏ sót vấn đề?

False negative nguy hiểm vì pipeline có thể xanh trong khi vấn đề vẫn tồn tại. Một số nguyên nhân phổ biến:

### Rule chưa được bật hoặc chưa tồn tại

Quality profile có thể không bật rule phù hợp, hoặc phiên bản analyzer chưa có khả năng phát hiện mẫu lỗi mới. Nếu nhóm chỉ dựa vào profile mặc định, một số rủi ro đặc thù của framework hoặc domain có thể không được kiểm tra.

### Phạm vi bị loại trừ quá rộng

Pattern loại trừ có thể vô tình bỏ qua source code do nhóm sở hữu, module quan trọng, file cấu hình hoặc đường xử lý bảo mật. Cần rà soát phạm vi phân tích và lý do loại trừ định kỳ.

### Công cụ không theo được đường đi thực tế

Phân tích tĩnh có thể không theo được dữ liệu qua reflection, dynamic dispatch, callback, dependency injection, serialization hoặc hệ thống message. Một đường gọi bị ẩn qua nhiều lớp abstraction có thể vượt khỏi mô hình của analyzer.

### Thiếu dữ liệu hoặc cấu hình build

Nếu CI không tải đủ dependency, không phân tích đúng source set, thiếu generated metadata hoặc dùng sai cấu hình compiler, analyzer có thể bỏ qua một phần mã hoặc không tạo được quan hệ phụ thuộc chính xác.

### Test không kiểm tra điều kiện quan trọng

Unit test có thể chạy qua dòng code mà không kiểm tra kết quả. Nếu test không có assertion, không có trường hợp biên hoặc không mô phỏng quyền truy cập sai, một lỗi logic có thể tồn tại dù test pass và coverage cao. Đây là giới hạn của bằng chứng test, không nhất thiết là lỗi của static analyzer.

### Chỉ phân tích mã mới

Changed-code analysis hữu ích để ngăn vấn đề mới, nhưng không tự tìm hết vấn đề cũ. Nếu một lỗ hổng nằm trong mã chưa thay đổi, pipeline PR có thể không hiển thị nó theo chính sách chỉ xét mã mới. Cần kết hợp quét toàn bộ và kiểm tra định kỳ.

## 7. Quy trình xác minh một cảnh báo

Khi công cụ đưa ra finding, hãy xử lý theo các bước sau:

1. **Đọc rule và điều kiện kích hoạt.** Xác định rule tìm mẫu gì, cần điều kiện nào và loại issue mà nó nhắm tới.
2. **Mở đoạn mã và ngữ cảnh gọi.** Xem nơi dữ liệu được tạo, kiểm tra, biến đổi và sử dụng; đừng chỉ đọc một dòng bị đánh dấu.
3. **Lần theo luồng dữ liệu hoặc dependency.** Với vấn đề bảo mật, xác định source, sanitizer/validator và sink. Với vấn đề kiến trúc, xác định module nguồn, module đích và đường phụ thuộc.
4. **Tìm bằng chứng độc lập.** Kiểm tra test, log, contract, cấu hình framework, dependency graph hoặc tài liệu API phù hợp.
5. **Gán trạng thái có căn cứ.** Xác định phát hiện đúng, báo sai, chưa đủ thông tin hoặc vấn đề đã được xác minh nhưng chấp nhận rủi ro.
6. **Chọn hành động.** Sửa code, bổ sung test, cấu hình rule, thu hẹp ngoại lệ hoặc chuyển thành công việc theo dõi.
7. **Chạy lại và ghi nhận.** Xác minh kết quả trên đúng commit, lưu lý do và owner nếu finding được miễn hoặc hoãn.

### Ví dụ: cảnh báo truy vấn SQL

Giả sử analyzer cảnh báo một câu truy vấn được tạo trong `CustomerRepository`:

```java
String sql = "select * from customers where id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, customerId);
```

Nếu rule chỉ đánh dấu mọi truy vấn SQL trong repository, cảnh báo có thể là false positive vì giá trị đầu vào được truyền qua parameter binding. Tuy nhiên, cần kiểm tra API thực tế và đường thực thi trước khi kết luận. Nếu code có một helper tự xây dựng câu SQL bằng cách nối `customerId` trước khi gọi `prepareStatement`, việc dùng `PreparedStatement` sau đó không tự làm chuỗi đã nối trở nên an toàn.

Sau khi xác minh, nhóm có thể cấu hình analyzer nhận diện API wrapper an toàn hoặc tinh chỉnh rule cho đúng ngữ cảnh. Không nên loại trừ toàn bộ `CustomerRepository` vì như vậy có thể che những truy vấn nguy hiểm khác.

## 8. Quy trình điều tra một vấn đề bị bỏ sót

Không có cảnh báo không đồng nghĩa không có vấn đề. Khi lỗi được phát hiện qua review, kiểm thử thủ công, sự cố hoặc kiểm thử bảo mật, hãy dùng nó làm mẫu để đánh giá khả năng phát hiện:

1. **Tái hiện và xác nhận vấn đề.** Ghi lại đầu vào, điều kiện và tác động để thống nhất ground truth.
2. **Xác định phạm vi bỏ sót.** Vấn đề nằm trong file nào, module nào, loại dữ liệu hoặc đường gọi nào?
3. **Kiểm tra profile và phiên bản.** Rule liên quan có được bật không? Analyzer có hỗ trợ ngôn ngữ và framework đang dùng không?
4. **Kiểm tra phạm vi và cấu hình.** File có bị loại trừ? CI có phân tích đúng source set, dependency và build variant không?
5. **Kiểm tra giới hạn phân tích.** Vấn đề có liên quan đến reflection, dynamic dispatch, luồng dữ liệu xuyên service hoặc logic nghiệp vụ mà rule không mô hình hóa không?
6. **Tạo regression sample.** Bổ sung một ví dụ tối thiểu thể hiện mẫu lỗi để kiểm tra rule hoặc analyzer sau khi điều chỉnh.
7. **Bổ sung biện pháp bù.** Nếu công cụ không thể phát hiện đáng tin cậy, dùng test, contract, architecture rule, review hoặc kiểm soát runtime phù hợp.
8. **Theo dõi sau thay đổi.** Chạy lại trên sample đã biết, các trường hợp an toàn tương tự và pipeline của repository.

Ví dụ, một lỗ hổng được tìm thấy trong endpoint mới nhưng analyzer không cảnh báo. Nhóm xác nhận endpoint lấy dữ liệu từ request và truyền vào một truy vấn qua helper tùy chỉnh. Điều tra cho thấy helper chưa được khai báo như một sink trong cấu hình analyzer. Nhóm có thể bổ sung mô hình cho helper, tạo test mẫu có đầu vào nguy hiểm và một test an toàn dùng parameter binding, sau đó chạy lại analyzer để kiểm tra cả khả năng phát hiện lẫn báo sai.

## 9. Điều chỉnh rule và quality profile

Mục tiêu của việc tinh chỉnh là tăng tính hữu ích của cảnh báo trong khi duy trì khả năng phát hiện vấn đề thật.

### Khi cần giảm false positive

- Xác minh API wrapper, sanitizer và framework abstraction thực sự an toàn trước khi cấu hình chúng.
- Thu hẹp rule vào đúng loại mã hoặc phạm vi áp dụng.
- Điều chỉnh pattern source/test/generated code dựa trên cấu trúc repository.
- Cập nhật phiên bản analyzer nếu phiên bản mới cải thiện khả năng hiểu framework.
- Thêm test mẫu cho cả trường hợp nguy hiểm và an toàn để kiểm tra thay đổi.

### Khi cần giảm false negative

- Bật rule phù hợp và kiểm tra quality profile đang được CI sử dụng.
- Mở rộng phạm vi phân tích đến những source set hoặc module quan trọng bị bỏ qua.
- Cấu hình source, sanitizer, sink hoặc framework model nếu analyzer hỗ trợ.
- Bổ sung architecture test, contract test hoặc test nghiệp vụ cho rủi ro mà static analysis không thể xác minh.
- Chạy full scan định kỳ để tìm vấn đề nằm ngoài diff của PR.

### Kiểm soát thay đổi cấu hình

Mỗi thay đổi rule/profile nên có:

- Lý do và ví dụ finding dẫn đến thay đổi.
- Phạm vi repository, ngôn ngữ và module bị ảnh hưởng.
- Kết quả trước/sau trên tập mẫu có nhãn.
- Người review và phê duyệt.
- Phiên bản hoặc mốc thời gian áp dụng.
- Cách rollback nếu thay đổi làm tăng false negative hoặc tạo quá nhiều cảnh báo.

Không nên tắt rule trên toàn tổ chức chỉ vì một vài cảnh báo khó xử lý. Nếu cần miễn trừ, hãy giới hạn theo rule, file, module hoặc finding cụ thể tùy khả năng của công cụ.

## 10. Ngoại lệ và trạng thái xử lý

Các công cụ có tên trạng thái khác nhau, nhưng nhóm nên duy trì ý nghĩa rõ ràng:

| Trạng thái quyết định | Ý nghĩa | Cách quản lý |
|---|---|---|
| **Confirmed / True positive** | Đã xác minh có vấn đề thật. | Sửa, giảm thiểu rủi ro hoặc tạo backlog có priority và owner. |
| **False positive** | Đã xác minh điều kiện rule không phản ánh vấn đề trong ngữ cảnh này. | Ghi bằng chứng và điều chỉnh rule hoặc miễn trừ hẹp. |
| **Accepted risk / Won't fix** | Vấn đề có thật nhưng nhóm quyết định chấp nhận rủi ro hoặc chưa sửa. | Ghi lý do, người phê duyệt, phạm vi và thời điểm xem xét lại. |
| **Needs review / Unknown** | Chưa đủ bằng chứng để kết luận. | Giao người xác minh và thời hạn; không tự động xem như false positive. |
| **Fixed / Resolved** | Vấn đề đã được sửa và xác nhận lại. | Chạy analyzer/test trên commit mới để xác minh. |

Ngoại lệ cần có phạm vi nhỏ nhất có thể, lý do, người chịu trách nhiệm và ngày xem xét lại. Nếu công cụ hỗ trợ suppression comment hoặc issue workflow, hãy dùng cơ chế có thể truy vết. Tránh suppression toàn thư mục hoặc tắt rule vĩnh viễn nếu vấn đề chỉ xảy ra ở một vị trí.

## 11. Đưa phân loại vào quality gate

Quality gate cần phản ánh tác động và độ tin cậy của phát hiện. Có thể chia rule thành các nhóm:

- **Chặn merge:** vấn đề mới có tác động cao và rule đã được kiểm chứng đủ tốt, ví dụ vulnerability nghiêm trọng hoặc vi phạm ranh giới quan trọng.
- **Yêu cầu review:** cảnh báo có thể đúng nhưng cần đánh giá ngữ cảnh, hoặc confidence chưa đủ để tự động chặn.
- **Theo dõi:** vấn đề cũ, code smell ít rủi ro hoặc chỉ số xu hướng cần có owner và kế hoạch.

Khi một rule có nhiều false positive, việc chặn merge tự động có thể khiến nhóm quen với việc override. Trước khi bật gate, hãy đánh giá precision trên tập mẫu đại diện và xác minh quy trình xử lý ngoại lệ. Với rủi ro bảo mật cao, cần xem xét cả recall và các biện pháp bổ sung để giảm bỏ sót.

Không nên biến precision/recall thành điều kiện duy nhất của gate. Hai chỉ số này thường được tính trên mẫu đánh giá, không phải lúc nào cũng có sẵn cho mỗi PR. Gate cần dùng điều kiện có thể đo và kiểm chứng tại thời điểm pipeline chạy.

## 12. Theo dõi chất lượng phát hiện theo thời gian

Nhóm có thể theo dõi một số tín hiệu:

| Tín hiệu | Điều cần quan sát | Cách diễn giải |
|---|---|---|
| **Tỷ lệ cảnh báo bị xác nhận báo sai** | Số FP trên tổng cảnh báo đã được triage. | Tăng liên tục có thể cho thấy rule/configuration tạo nhiều nhiễu. |
| **Vấn đề phát hiện muộn** | Bug hoặc vulnerability được tìm thấy sau khi analyzer đã chạy trên commit tương ứng. | Có thể gợi ý FN hoặc thiếu phạm vi; cần xác minh vấn đề có thực sự nằm trong khả năng rule không. |
| **Thời gian triage** | Thời gian từ lúc có cảnh báo đến khi có quyết định. | Thời gian dài có thể phản ánh thiếu ngữ cảnh, owner hoặc báo cáo khó hiểu. |
| **Tỷ lệ cảnh báo được xử lý** | Số finding đã sửa/đóng so với số finding cần hành động. | Cho biết khả năng chuyển kết quả thành cải tiến; không nên tối ưu bằng cách đóng hàng loạt. |
| **Ngoại lệ đang hiệu lực** | Số lượng, phạm vi, tuổi và owner của suppression/accepted risk. | Ngoại lệ lâu ngày hoặc quá rộng cần được xem xét. |
| **Regression sample pass rate** | Các mẫu lỗi và mẫu an toàn đã biết có được phân loại đúng sau khi cập nhật rule không. | Giúp kiểm tra thay đổi analyzer/profile có cải thiện hay gây hồi quy. |

Không nên chỉ báo cáo số FP hoặc FN như thể có thể biết toàn bộ ground truth của codebase. Hãy nêu mẫu đã kiểm tra, phương pháp gán nhãn, thời gian và giới hạn dữ liệu. Một finding được phát hiện qua incident có thể là tín hiệu quan trọng, nhưng không đủ để kết luận toàn bộ analyzer có recall thấp nếu chưa biết phạm vi áp dụng.

## 13. Ví dụ xuyên suốt: rule kiểm tra dữ liệu đầu vào

Một nhóm bật rule phát hiện dữ liệu request được đưa vào câu truy vấn. Trong PR đầu tiên, rule báo ba finding:

1. Một finding nằm trong truy vấn nối chuỗi trực tiếp với tham số request. Nhóm xác minh đây là TP và yêu cầu sửa bằng parameter binding.
2. Một finding nằm trong helper dùng prepared statement với binding đúng. Nhóm kiểm tra implementation và test, xác nhận đây là FP do analyzer chưa nhận diện wrapper.
3. Một đường truy vấn khác không bị cảnh báo. Khi review, nhóm phát hiện nó đi qua một helper dynamic query không nằm trong mô hình phân tích. Đây là mẫu FN cần điều tra.

Nhóm thêm regression sample cho cả ba tình huống, cấu hình helper an toàn và mô hình hóa sink phù hợp. Sau đó analyzer chạy lại trên mẫu và PR. Kết quả mong muốn là cảnh báo truy vấn nối chuỗi nguy hiểm, không cảnh báo helper an toàn và nhận diện đường dynamic query có rủi ro. Nếu analyzer không hỗ trợ mô hình hóa đường đi đó, nhóm bổ sung test và review bắt buộc cho module tương ứng.

Nhóm ghi lại thay đổi profile, bằng chứng xác minh, người phê duyệt và phiên bản áp dụng. Quality gate chỉ chặn finding mới có độ tin cậy và tác động phù hợp; các finding chưa đủ thông tin được chuyển review với owner và thời hạn.

## 14. Checklist phân loại và xác minh

### Với một cảnh báo mới

- [ ] Đã đọc rule, loại issue, severity và confidence.
- [ ] Đã mở source và ngữ cảnh gọi liên quan.
- [ ] Đã lần theo dữ liệu hoặc dependency khi cần.
- [ ] Đã kiểm tra test, contract, cấu hình framework hoặc bằng chứng độc lập.
- [ ] Đã phân loại TP, FP hoặc chưa đủ thông tin; không nhầm với accepted risk.
- [ ] Đã ghi owner, hành động và lý do nếu không sửa ngay.

### Khi phát hiện một vấn đề bị bỏ sót

- [ ] Đã xác nhận vấn đề và điều kiện tái hiện.
- [ ] Đã kiểm tra rule, quality profile, phiên bản analyzer và phạm vi quét.
- [ ] Đã kiểm tra source set, file exclusion và metadata build/SCM.
- [ ] Đã tạo regression sample thể hiện trường hợp nguy hiểm và an toàn.
- [ ] Đã điều chỉnh rule hoặc bổ sung test/kiểm soát bù phù hợp.
- [ ] Đã chạy lại trên mẫu và pipeline để xác nhận không tạo báo sai mới.

### Quản trị chất lượng phát hiện

- [ ] Rule có owner, mục đích và phạm vi áp dụng rõ ràng.
- [ ] Thay đổi profile có review và lưu lịch sử.
- [ ] Ngoại lệ có phạm vi hẹp, lý do và ngày xem xét lại.
- [ ] Gate chặn các rủi ro có tác động cao với độ tin cậy phù hợp.
- [ ] Precision/recall được báo cáo cùng mẫu và phương pháp gán nhãn.
- [ ] Full scan và changed-code analysis được kết hợp để kiểm soát cả nợ cũ lẫn vấn đề mới.

Phân loại đúng giúp nhóm tránh hai cực đoan: tin mọi cảnh báo hoặc bỏ qua cảnh báo vì đã gặp quá nhiều báo sai. Hãy xác minh từng finding bằng ngữ cảnh và bằng chứng, điều chỉnh rule có kiểm soát, đồng thời dùng test và review để tìm những vấn đề mà công cụ chưa thể phát hiện. Nhờ vậy, continuous inspection trở thành nguồn phản hồi đáng tin cậy cho mỗi commit và PR.
