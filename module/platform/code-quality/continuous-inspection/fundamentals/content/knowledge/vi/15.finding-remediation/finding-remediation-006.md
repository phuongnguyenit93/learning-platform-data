# Chọn cách khắc phục thay vì chỉ làm mất cảnh báo

Khi công cụ continuous inspection tạo ra một finding, mục tiêu của nhóm là xử lý vấn đề kỹ thuật mà finding phản ánh. Việc làm cho cảnh báo biến mất khỏi báo cáo chưa chắc đã cải thiện mã nguồn. Một warning có thể biến mất vì nguyên nhân đã được sửa, nhưng cũng có thể biến mất do tắt rule, loại trừ tệp, suppress finding hoặc thay đổi cấu hình để analyzer không còn nhìn thấy vấn đề.

Một cách khắc phục tốt phải giải quyết nguyên nhân ở phạm vi phù hợp, giữ đúng hành vi nghiệp vụ, có bằng chứng kiểm thử và được xác minh bằng lần phân tích mới. Trong một số trường hợp, kết luận đúng là false positive hoặc accepted risk; khi đó nhóm cần ghi nhận lý do và người chịu trách nhiệm thay vì giả vờ rằng vấn đề đã được sửa.

Bài học này trình bày cách triage finding, tìm nguyên nhân gốc, lựa chọn biện pháp remediation theo loại vấn đề, quản lý ngoại lệ và xác minh kết quả trong commit, pull request (PR) và CI.

## 1. Mục tiêu của remediation

Remediation là quá trình xử lý một vấn đề đã được phát hiện để giảm hoặc loại bỏ nguyên nhân gây lỗi, rủi ro hay chi phí bảo trì. Công việc có thể bao gồm sửa logic, thay đổi thiết kế, bổ sung test, nâng cấp dependency, cập nhật cấu hình hoặc điều chỉnh quy trình.

Một remediation có chất lượng cần đạt bốn mục tiêu:

1. **Đúng nguyên nhân:** xử lý điều tạo ra vấn đề, không chỉ che dấu biểu hiện.
2. **Giữ đúng hợp đồng:** không làm thay đổi hành vi nghiệp vụ ngoài phạm vi đã thống nhất.
3. **Có bằng chứng:** test, review và phân tích lại xác nhận thay đổi đạt mục tiêu.
4. **Có thể truy vết:** finding, quyết định, thay đổi và kết quả xác minh được liên kết với nhau.

Ví dụ, analyzer báo SQL injection vì dữ liệu người dùng được nối trực tiếp vào câu truy vấn. Thêm suppression có thể làm finding biến mất, nhưng đầu vào vẫn có thể thay đổi cấu trúc câu SQL. Remediation phù hợp là dùng parameterized query hoặc cơ chế truy vấn an toàn tương đương, sau đó kiểm tra hành vi với dữ liệu đặc biệt và chạy lại security analysis.

## 2. Phân biệt sửa vấn đề với làm mất cảnh báo

Có nhiều cách khiến một finding không còn xuất hiện. Chúng có ý nghĩa khác nhau và cần được ghi nhận đúng.

| Hành động | Khi nào phù hợp | Có sửa nguyên nhân không? |
|---|---|---|
| Sửa mã | Finding phản ánh lỗi hoặc cấu trúc cần cải thiện | Có, nếu sửa đúng nguyên nhân |
| Thay đổi thiết kế | Vấn đề đến từ ranh giới, trách nhiệm hoặc dependency | Có, nếu xử lý đúng nguyên nhân cấu trúc |
| Bổ sung test | Thiếu bằng chứng kiểm thử hoặc cần bảo vệ hành vi khi refactor | Giảm rủi ro kiểm thử; không tự sửa logic sai |
| Nâng cấp dependency | Finding đến từ thư viện lỗi thời hoặc có lỗ hổng | Có thể, nếu phiên bản mới khắc phục đúng vấn đề |
| Sửa cấu hình | Rule hoặc công cụ đang dùng sai phạm vi/tham số | Có, nếu cấu hình cũ là nguyên nhân sai |
| Đánh dấu false positive | Analyzer nhận diện nhầm và có bằng chứng xác minh | Không sửa mã; sửa cách phân loại finding |
| Chấp nhận rủi ro có thời hạn | Vấn đề có thật nhưng chưa thể xử lý ngay, có phê duyệt và giảm thiểu | Không; ghi nhận quyết định tiếp tục chịu rủi ro |
| Suppress hoặc exclude | Trường hợp đặc biệt được chính sách cho phép và có lý do | Không; chỉ thay đổi việc báo cáo |
| Đóng finding | Vấn đề đã được xử lý hoặc trạng thái được xác minh theo quy trình | Phụ thuộc lý do đóng |

Một finding biến mất không phải bằng chứng đầy đủ rằng remediation thành công. Cần biết nó biến mất vì mã đã thay đổi, phạm vi đo thay đổi, rule bị tắt hay trạng thái finding được điều chỉnh thủ công.

### 2.1. Ba kết quả cần phân biệt

- **Fixed:** nguyên nhân đã được khắc phục và có bằng chứng xác minh.
- **False positive:** finding không phản ánh vấn đề thật trong ngữ cảnh đã phân tích; cần có lý do và bằng chứng.
- **Accepted risk:** vấn đề có thật nhưng được chấp nhận trong phạm vi, thời hạn và trách nhiệm đã xác định.

Không nên dùng false positive cho một vấn đề có thật chỉ vì chi phí sửa cao. Cũng không nên dùng accepted risk để hợp thức hóa một cảnh báo mà nhóm chưa điều tra.

## 3. Triage trước khi chọn cách sửa

Không nên bắt đầu bằng việc chỉnh mã ngay khi nhìn thấy một cảnh báo. Trước hết cần xác minh finding, hiểu tác động và xác định phạm vi.

### 3.1. Xác minh finding

Thu thập các thông tin:

- Rule key, tên rule và mô tả vấn đề.
- Vị trí file, dòng, hàm, lớp hoặc module.
- Loại finding: bug, vulnerability, security hotspot, code smell hay metric.
- Severity và trạng thái hiện tại.
- Commit SHA và lần phân tích tạo ra finding.
- Quality profile, phiên bản analyzer và tham số đã sử dụng.
- Đường dữ liệu hoặc điều kiện dẫn đến finding nếu công cụ cung cấp.

Sau đó đọc mã trong ngữ cảnh. Một dòng riêng lẻ có thể không cho thấy validation đã được thực hiện ở tầng trước, một wrapper nội bộ có thể thay đổi ý nghĩa API, hoặc analyzer có thể chưa hiểu framework.

### 3.2. Xác định tác động

Hãy hỏi:

- Vấn đề có thể gây hành vi sai, mất dữ liệu hoặc sự cố không?
- Có thể bị khai thác hoặc làm lộ dữ liệu không?
- Bao nhiêu consumer hoặc module bị ảnh hưởng?
- Vấn đề xuất hiện trong mã mới hay đã tồn tại từ trước?
- Khu vực này thay đổi thường xuyên không?
- Có workaround an toàn hiện tại không?
- Nếu trì hoãn, chi phí hoặc rủi ro có tăng không?

Severity của analyzer là đầu vào để ưu tiên, nhưng cần xét thêm khả năng xảy ra, mức phơi lộ, tác động nghiệp vụ và bằng chứng thực tế.

### 3.3. Xác định phạm vi remediation

Một finding có thể được xử lý ở nhiều cấp:

- Method: sửa điều kiện, xử lý lỗi hoặc tách trách nhiệm.
- Class: thay đổi cohesion, dependency hoặc trách nhiệm.
- Module: sửa ranh giới, dependency cycle hoặc API nội bộ.
- Repository: nâng cấp cấu hình, dependency hoặc pipeline.
- Hệ thống: thay đổi giao thức, kiến trúc hoặc quy trình vận hành.

Sửa ở cấp quá nhỏ có thể để nguyên nguyên nhân cấu trúc. Sửa ở cấp quá rộng có thể tạo một đợt refactor rủi ro không cần thiết. Chọn phạm vi nhỏ nhất đủ để giải quyết nguyên nhân và bảo vệ hợp đồng.

### 3.4. Quy trình triage

~~~mermaid
flowchart TD
    A[Nhận finding từ analyzer] --> B[Xác minh rule và vị trí]
    B --> C[Đọc ngữ cảnh và tái hiện]
    C --> D{Finding có phản ánh vấn đề thật?}
    D -- Không --> E[Ghi bằng chứng false positive]
    D -- Có --> F[Đánh giá impact và phạm vi]
    F --> G[Tìm nguyên nhân gốc]
    G --> H[Chọn remediation]
    H --> I[Thực hiện và kiểm thử]
    I --> J[Chạy lại inspection]
    J --> K{Nguyên nhân đã được xử lý?}
    K -- Có --> L[Đóng finding và ghi kết quả]
    K -- Không --> G
~~~

## 4. Tìm nguyên nhân gốc thay vì xử lý triệu chứng

Một finding thường là biểu hiện quan sát được. Nếu chỉ sửa đúng dòng bị cảnh báo mà không hiểu vì sao vấn đề xuất hiện, cùng lỗi có thể quay lại ở vị trí khác.

### 4.1. Dùng câu hỏi “vì sao” có giới hạn

Ví dụ duplication xuất hiện ở ba API:

- Vì sao có ba đoạn validation? Vì mỗi API tự kiểm tra đầu vào.
- Vì sao validation bị sao chép? Vì chưa có quy tắc chung hoặc module dùng chung phù hợp.
- Vì sao module chung chưa có? Vì hai API từng thuộc các nhóm khác nhau và chưa thống nhất ownership.
- Vấn đề cần giải quyết là gì? Chính sách validation chung chưa có nơi sở hữu rõ ràng.

Nguyên nhân có thể không chỉ là thiếu một hàm helper. Nhóm cần xác định ai sở hữu chính sách và các consumer có thực sự cùng hợp đồng hay không.

Không nên tiếp tục hỏi vô hạn hoặc tìm một nguyên nhân duy nhất cho mọi vấn đề. Mục tiêu là tìm yếu tố có thể thay đổi để giảm khả năng tái diễn.

### 4.2. Phân biệt nguyên nhân trực tiếp và nguyên nhân hệ thống

| Mức | Ví dụ | Hành động |
|---|---|---|
| Triệu chứng | Một method có nhiều nhánh lồng nhau | Xác định các quyết định và trạng thái |
| Nguyên nhân trực tiếp | Method vừa xác thực, tính toán và gọi dịch vụ | Tách trách nhiệm có ranh giới rõ |
| Nguyên nhân hệ thống | Không có quy ước về ownership của validation | Xác định module sở hữu và hợp đồng dùng chung |
| Điều kiện góp phần | Thiếu test và review không kiểm tra nhánh lỗi | Bổ sung test và tiêu chí review |

Có thể cần nhiều hành động để xử lý cả nguyên nhân trực tiếp và điều kiện góp phần. Không nhất thiết mỗi finding phải mở một dự án cải tiến quy mô lớn; chọn biện pháp tương xứng với tác động.

## 5. Chọn remediation theo loại finding

Mỗi loại finding có cách xử lý khác nhau. Không nên dùng một kỹ thuật chung cho mọi cảnh báo.

### 5.1. Bug hoặc lỗi logic

Khi finding chỉ ra hành vi sai:

1. Tạo test tái hiện lỗi hoặc xác định ví dụ đầu vào làm sai.
2. Xác nhận kết quả đúng theo yêu cầu.
3. Sửa logic tại nơi sở hữu hành vi.
4. Bổ sung test cho đường thành công, thất bại và trường hợp biên liên quan.
5. Chạy regression test để kiểm tra vùng bị ảnh hưởng.

Ví dụ, điều kiện kiểm tra hạn mức dùng toán tử sai:

~~~typescript
function canWithdraw(balance: number, amount: number): boolean {
  return amount < balance;
}
~~~

Nếu nghiệp vụ cho phép rút hết số dư, điều kiện cần cho phép bằng nhau:

~~~typescript
function canWithdraw(balance: number, amount: number): boolean {
  return amount <= balance;
}
~~~

Test cần kiểm tra amount nhỏ hơn, bằng và lớn hơn balance. Chỉ sửa toán tử mà không có test ranh giới có thể khiến lỗi quay lại.

### 5.2. Vulnerability hoặc finding bảo mật

Với finding bảo mật, cần xác minh đường dữ liệu, nguồn đầu vào, điểm sử dụng và các lớp kiểm soát liên quan.

Ví dụ SQL injection:

~~~typescript
const query = "SELECT * FROM users WHERE email = '" + email + "'";
const result = await database.query(query);
~~~

Cách xử lý là dùng parameterized query:

~~~typescript
const result = await database.query(
  "SELECT * FROM users WHERE email = ?",
  [email]
);
~~~

Cú pháp placeholder phụ thuộc driver. Với ORM hoặc query builder, cần dùng API tham số hóa đúng cách và kiểm tra không có đường ghép chuỗi khác.

Sau sửa, cần:
- Test đầu vào có dấu nháy và ký tự đặc biệt.
- Xác minh dữ liệu được xem là giá trị, không phải cấu trúc truy vấn.
- Kiểm tra authorization và tenant boundary liên quan.
- Chạy lại SAST hoặc scanner tương ứng.
- Review thủ công nếu finding thuộc vùng nhạy cảm.

Không chỉ thêm validation chuỗi để chặn một số ký tự rồi giữ nguyên truy vấn động không an toàn. Validation có thể là lớp bổ sung, nhưng không thay thế cơ chế truy vấn tham số hóa.

### 5.3. Code smell hoặc complexity cao

Khi method có nhiều nhánh, trước tiên cần hiểu các nhánh có đại diện cho quy tắc nghiệp vụ riêng hay chỉ là cách triển khai rối.

Ví dụ:

~~~typescript
function getDiscount(customer: Customer, order: Order): number {
  if (customer.isMember) {
    if (order.total > 1000) {
      return 20;
    }
    return 10;
  }

  if (order.total > 1000) {
    return 5;
  }

  return 0;
}
~~~

Có thể làm rõ điều kiện bằng hàm nhỏ hoặc bảng chính sách nếu quy tắc tiếp tục mở rộng. Nhưng không nên tách từng nhánh thành helper chỉ để giảm điểm complexity. Sau refactor, test phải chứng minh các tổ hợp khách hàng và giá trị đơn hàng vẫn cho kết quả đúng.

### 5.4. Duplication

Trước khi hợp nhất clone, hãy xác định hai đoạn có cùng ý nghĩa và cùng lý do thay đổi hay không.

Có thể trích xuất logic chung nếu:
- Quy tắc nghiệp vụ giống nhau.
- Các consumer cần cùng hợp đồng.
- Có thể đặt abstraction tại module phù hợp.
- Thay đổi chung sẽ được kiểm thử cho tất cả consumer.

Nên giữ riêng nếu:
- Logic chỉ tình cờ giống cú pháp.
- Các module có chính sách hoặc vòng đời thay đổi khác nhau.
- Abstraction chung cần quá nhiều tham số và nhánh.
- Việc hợp nhất tạo dependency không phù hợp.

Sau khi trích xuất, chạy test của từng consumer và kiểm tra duplication analysis. Mục tiêu là giảm chi phí thay đổi, không phải đạt tỷ lệ duplication thấp bằng mọi giá.

### 5.5. Thiếu test hoặc coverage thấp

Nếu finding phản ánh nhánh chưa được kiểm thử, cần xác định hành vi và dữ liệu đầu vào tương ứng. Viết test với assertion có ý nghĩa, kiểm tra kết quả, lỗi và tác dụng phụ. Không viết test chỉ gọi hàm để tăng line coverage.

Nếu hành vi khó test vì phụ thuộc hạ tầng, có thể cần tách logic thuần khỏi adapter hoặc bổ sung test seam phù hợp. Sau đó cân nhắc unit test, integration test hoặc contract test theo loại rủi ro.

### 5.6. Dependency lỗi thời hoặc có lỗ hổng

Remediation có thể gồm:
- Xác định dependency trực tiếp và dependency bắc cầu.
- Chọn phiên bản còn được hỗ trợ và phù hợp với runtime.
- Đọc breaking changes và hướng dẫn migration.
- Cập nhật lockfile và cấu hình build.
- Chạy test tương thích và security scan.
- Triển khai theo môi trường và theo dõi lỗi.

Nếu chưa thể nâng cấp ngay, có thể áp dụng biện pháp giảm thiểu đã được security owner chấp thuận, nhưng cần ghi thời hạn và điều kiện đánh giá lại. Không đánh dấu vulnerability đã fixed chỉ vì finding được suppress.

### 5.7. Finding do cấu hình analyzer

Đôi khi vấn đề nằm ở cấu hình: rule áp dụng nhầm ngôn ngữ, đường dẫn generated code chưa được xác định, tham số không phù hợp hoặc profile chưa hiểu wrapper nội bộ.

Có thể sửa profile hoặc model cấu hình khi có bằng chứng rằng analyzer đang đánh giá sai phạm vi. Cần ghi lại revision profile, tác động lên finding và xác nhận các rule khác vẫn chạy như mong đợi.

## 6. Chọn giữa sửa, refactor, cấu hình, false positive và accepted risk

Một quyết định remediation cần nêu rõ trạng thái và lý do.

| Tình huống | Quyết định phù hợp | Bằng chứng cần có |
|---|---|---|
| Code thực sự sai | Sửa logic | Test tái hiện trước sửa và pass sau sửa |
| Thiết kế làm thay đổi khó kiểm soát | Refactor | Hợp đồng được bảo vệ, dependency và metric được xem lại |
| Analyzer dùng sai scope hoặc tham số | Sửa cấu hình | Tài liệu rule, ví dụ hợp lệ và kết quả phân tích thử |
| Finding không đúng trong ngữ cảnh | False positive | Bằng chứng cho thấy điều kiện rủi ro không xảy ra |
| Vấn đề có thật nhưng chưa xử lý ngay | Accepted risk có thời hạn | Impact, biện pháp giảm thiểu, owner và ngày xem xét |
| Finding đã được xử lý trước đó | Đóng theo quy trình | Commit hoặc bằng chứng thay đổi và kết quả scan mới |
| Chưa đủ thông tin | Điều tra thêm | Câu hỏi cần trả lời, phạm vi và người phụ trách |

Không chọn suppress chỉ vì finding gây khó chịu hoặc làm gate đỏ. Nếu rule quá nhiễu, hãy tìm nguyên nhân: rule không phù hợp, tham số sai, analyzer thiếu model hay mã thực sự vi phạm chuẩn.

## 7. Khi nào được suppress hoặc exclude?

Suppression và exclusion có thể cần thiết trong một số tình huống, nhưng chúng cần được xem là ngoại lệ có kiểm soát.

### 7.1. Trường hợp có thể cân nhắc

- Analyzer nhận diện sai do không hiểu wrapper hoặc framework nội bộ.
- Mã sinh tự động không thuộc phạm vi review thủ công và có quy trình kiểm tra khác.
- Một finding đã được đánh giá và có quyết định accepted risk.
- Rule không áp dụng cho một loại tệp hoặc thành phần cụ thể theo chính sách.
- Có giới hạn kỹ thuật tạm thời và biện pháp giảm thiểu được phê duyệt.

### 7.2. Nội dung cần ghi khi suppress

Một ngoại lệ nên lưu:

- Finding ID và rule key.
- File, method hoặc phạm vi được áp dụng.
- Lý do kỹ thuật cụ thể.
- Bằng chứng hỗ trợ.
- Người tạo và người phê duyệt nếu chính sách yêu cầu.
- Ngày tạo và ngày xem xét lại.
- Điều kiện khiến ngoại lệ phải được gỡ.
- Biện pháp giảm thiểu nếu vấn đề có thật.

Tránh suppression toàn cục nếu chỉ một vị trí cần ngoại lệ. Phạm vi càng hẹp, khả năng giữ được phát hiện ở những nơi khác càng cao.

### 7.3. Phân biệt false positive với accepted risk

False positive có nghĩa finding không phản ánh vấn đề thật trong ngữ cảnh được phân tích. Accepted risk có nghĩa vấn đề là thật nhưng nhóm quyết định tạm thời hoặc lâu dài chấp nhận rủi ro.

Không nên đổi nhãn accepted risk thành false positive để làm báo cáo sạch hơn. Hai quyết định có ý nghĩa quản trị khác nhau.

## 8. Giữ nguyên hành vi khi remediation

Một thay đổi có thể làm finding biến mất nhưng vô tình thay đổi nghiệp vụ. Vì vậy, cần xác định hợp đồng trước khi refactor.

### 8.1. Characterization test

Khi sửa mã legacy, có thể viết test ghi nhận hành vi hiện tại trước khi thay đổi. Test này giúp nhóm hiểu các trường hợp đang được hệ thống hỗ trợ, bao gồm cả hành vi đặc biệt đã trở thành phụ thuộc của consumer.

Sau đó, đối chiếu với yêu cầu để phân loại:
- Hành vi đúng cần giữ.
- Hành vi sai cần sửa có chủ đích.
- Hành vi chưa rõ cần product/domain owner xác nhận.
- Hành vi không còn được sử dụng có thể loại bỏ theo kế hoạch.

Không nên mặc định mọi hành vi hiện tại đều là đúng. Characterization test ghi nhận hiện trạng, còn yêu cầu nghiệp vụ quyết định trạng thái mong muốn.

### 8.2. Assertion có ý nghĩa

Test cần xác minh:
- Giá trị trả về.
- Trạng thái dữ liệu sau thao tác.
- Ngoại lệ hoặc mã lỗi thuộc hợp đồng.
- Tác dụng phụ như event, email hoặc giao dịch.
- Điều kiện không được xảy ra, chẳng hạn không ghi dữ liệu khi authorization thất bại.

Expected value phải được xác định độc lập với logic đang kiểm tra. Một test chỉ gọi hàm hoặc chỉ assert object tồn tại không đủ bảo vệ hành vi.

### 8.3. Kiểm tra tương thích

Nếu remediation thay đổi API, schema hoặc event contract, cần kiểm tra consumer và phiên bản tương thích. Có thể dùng contract test, migration test, backward compatibility test hoặc triển khai theo giai đoạn.

Không nên gộp refactor nội bộ và thay đổi hợp đồng bên ngoài vào cùng một thay đổi lớn nếu có thể tách để review và rollback an toàn hơn.

## 9. Xác minh remediation bằng bằng chứng

Sau khi sửa, không chỉ nhìn vào việc finding biến mất. Cần xác nhận nguyên nhân được xử lý và không tạo ra hồi quy.

### 9.1. Các lớp xác minh

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Unit test | Logic tại đơn vị có đúng không? | Test pass với assertion cho nhánh liên quan |
| Integration test | Các thành phần phối hợp có đúng không? | Test với adapter/database/service phù hợp |
| Contract test | API hoặc event có giữ hợp đồng không? | Consumer/provider contract pass |
| Static analysis | Rule liên quan còn phát hiện vấn đề không? | Re-analysis trên commit mới |
| Security analysis | Đường khai thác đã được xử lý chưa? | SAST/DAST hoặc review bảo mật phù hợp |
| Metrics | Coverage, duplication, complexity thay đổi thế nào? | Report cùng phạm vi và cấu hình |
| Review | Giải pháp có xử lý đúng nguyên nhân không? | Reviewer xác nhận diff và quyết định |
| Runtime | Có hồi quy khi triển khai không? | Log, metric, trace và theo dõi sau release |

Không phải finding nào cũng cần tất cả lớp xác minh. Chọn các kiểm tra phù hợp với loại vấn đề và tác động.

### 9.2. So sánh trước và sau

Khi so sánh metric, cần bảo đảm:
- Cùng phạm vi mã hoặc giải thích rõ phạm vi thay đổi.
- Cùng phiên bản analyzer hoặc ghi rõ thay đổi phiên bản.
- Cùng quality profile hoặc lưu revision.
- Cùng định nghĩa metric và cấu hình exclusion.
- Báo cáo gắn với commit tương ứng.

Nếu complexity giảm vì đổi analyzer version hoặc duplication giảm vì exclude thư mục, không thể kết luận remediation đã cải thiện mã.

### 9.3. Đóng finding sau khi có bằng chứng

Một finding có thể được đóng khi:
- Mã đã thay đổi đúng nguyên nhân.
- Test và các kiểm tra bắt buộc đã hoàn tất.
- Analyzer chạy lại trên đúng commit.
- Trạng thái finding được cập nhật theo quy trình.
- Liên kết đến PR, commit và report được lưu.

Nếu analyzer không còn tạo finding vì rule bị tắt, không nên đánh dấu fixed. Cần ghi rõ cấu hình đã thay đổi và lý do.

## 10. Xử lý finding trong pull request và CI

Continuous inspection giúp remediation diễn ra gần thời điểm vấn đề được tạo ra.

### 10.1. Trước commit

Lập trình viên có thể chạy test mục tiêu, linter và analyzer cục bộ để xác minh thay đổi. Nếu finding có thể tái hiện nhanh, xử lý ngay khi ngữ cảnh còn rõ.

### 10.2. Trong PR

PR nên thể hiện:
- Finding nào được xử lý.
- Nguyên nhân và biện pháp sửa.
- Test mới hoặc test được cập nhật.
- Các thay đổi metric liên quan.
- Ngoại lệ hoặc suppression mới và lý do.
- Ảnh hưởng đến API, dependency hoặc module khác.

Reviewer cần kiểm tra finding có thực sự được xử lý và giải pháp có tạo vấn đề mới không.

### 10.3. Trong CI

CI nên chạy lại các kiểm tra liên quan trên commit mới và lưu report. Quality gate có thể chặn các finding mới có rủi ro cao, nhưng cần phân biệt:
- Finding mới chưa xử lý.
- Finding cũ nằm ngoài phạm vi thay đổi.
- False positive đã được xác minh.
- Accepted risk còn hiệu lực.
- Lỗi kỹ thuật khiến scan không hoàn tất.

Nếu scan lỗi hoặc thiếu dữ liệu, trạng thái cần thể hiện rõ chưa có kết luận thay vì coi như đã đạt.

### 10.4. Luồng xác minh

~~~mermaid
flowchart TD
    A[Developer chọn finding] --> B[Điều tra nguyên nhân và tác động]
    B --> C[Chọn sửa, refactor hoặc ngoại lệ]
    C --> D[Thay đổi mã/cấu hình]
    D --> E[Viết hoặc cập nhật test]
    E --> F[Chạy test và analyzer]
    F --> G{Kết quả có xác minh nguyên nhân?}
    G -- Có --> H[Review và liên kết bằng chứng]
    H --> I[Đóng finding theo trạng thái đúng]
    G -- Không --> J[Điều tra lại hoặc đổi phương án]
    J --> B
~~~

## 11. Ví dụ: xử lý finding complexity mà không chỉ chuyển code đi nơi khác

Analyzer báo method xử lý đơn hàng có complexity cao. Cách xử lý bề ngoài là chuyển toàn bộ nhánh sang một helper method lớn khác. Finding ban đầu có thể biến mất, nhưng complexity chỉ di chuyển.

Một remediation có mục tiêu hơn:

1. Xác định các nhóm quyết định: kiểm tra trạng thái đơn hàng, quyền người dùng, tồn kho và thanh toán.
2. Viết test cho các tổ hợp nghiệp vụ quan trọng.
3. Tách phần kiểm tra hợp lệ khỏi phần tạo tác dụng phụ.
4. Đưa quy tắc tính phí hoặc eligibility vào thành phần có trách nhiệm rõ nếu nó có vòng đời riêng.
5. Giữ orchestration ở nơi dễ đọc và xác định rõ thứ tự thao tác.
6. Chạy lại test, complexity analysis và review dependency.

Sau thay đổi, kiểm tra:
- Method mới có tên thể hiện trách nhiệm không?
- Class có tăng coupling bất hợp lý không?
- Module có xuất hiện dependency cycle không?
- Test có kiểm tra các trường hợp lỗi và trạng thái không?
- Người đọc có thể hiểu luồng xử lý tổng thể không?

Mục tiêu là giảm độ khó hiểu và kiểm thử của luồng nghiệp vụ, không chỉ chuyển một con số sang vị trí khác.

## 12. Ví dụ: xử lý duplication mà không tạo abstraction sai

Analyzer tìm thấy hai đoạn tính phí vận chuyển giống nhau trong Order và Return.

Trước khi hợp nhất, nhóm cần xác minh:
- Cả hai có dùng cùng biểu phí không?
- Đơn hàng và hoàn hàng có cùng quy tắc trọng lượng, vùng và phụ phí không?
- Chính sách có thay đổi cùng thời điểm không?
- Ai sở hữu biểu phí?
- Các consumer cần cùng API hay cần hai hợp đồng khác nhau?

Nếu hai luồng thực sự dùng cùng một chính sách, có thể tạo ShippingFeePolicy và viết test cho các trường hợp chung. Nếu hoàn hàng có quy tắc khác, giữ riêng phần nghiệp vụ và chỉ chia sẻ primitive hoặc dữ liệu thật sự chung.

Sau refactor, chạy test của cả hai luồng, so sánh kết quả trên bộ dữ liệu đã xác nhận và kiểm tra duplication analysis. Không gộp chỉ vì công cụ báo clone.

## 13. Ví dụ: xử lý false positive có kiểm soát

Analyzer cảnh báo một lời gọi API có thể thực thi lệnh động. Sau điều tra, nhóm xác định API nhận một giá trị enum từ danh sách hằng số nội bộ; dữ liệu bên ngoài đã được ánh xạ và kiểm tra trước đó. Rule không theo dõi được wrapper nên đánh dấu nhầm.

Quy trình phù hợp:
1. Xác định source và sink mà analyzer báo.
2. Đọc toàn bộ luồng dữ liệu và xác minh nơi kiểm tra.
3. Viết hoặc tham chiếu test chứng minh chỉ các giá trị cho phép đi tới API.
4. Xem tài liệu rule và cơ chế model wrapper của analyzer.
5. Nếu có thể, bổ sung model để analyzer hiểu luồng dữ liệu.
6. Nếu vẫn cần false-positive disposition, ghi bằng chứng, phạm vi và reviewer.
7. Chạy lại analysis để xác nhận ngoại lệ chỉ áp dụng đúng vị trí.

Nếu không chứng minh được dữ liệu đã được giới hạn, không được kết luận false positive chỉ dựa trên tên biến hoặc giả định của người viết.

## 14. Đo kết quả remediation

Không nên chỉ đo số finding đã đóng. Cần đánh giá vấn đề có giảm và chi phí thay đổi có được cải thiện không.

Có thể theo dõi:
- Số finding mới được xử lý trên mã mới.
- Thời gian từ lúc phát hiện đến lúc xác minh.
- Tỷ lệ finding được xác nhận là vấn đề thật, false positive hoặc accepted risk.
- Tỷ lệ finding tái xuất hiện sau remediation.
- Coverage và branch coverage của hành vi liên quan.
- Duplication và complexity trong phạm vi đã sửa.
- Số dependency cycle hoặc dependency rủi ro được loại bỏ.
- Số lỗi hồi quy sau thay đổi.
- Thời gian review và pipeline.
- Số ngoại lệ còn hiệu lực và tuổi của chúng.

Một remediation tốt có thể không làm giảm tổng số warning ngay lập tức. Ví dụ, nhóm bật thêm rule bảo mật nên số finding tăng, nhưng khả năng phát hiện được cải thiện. Cần phân biệt thay đổi do cấu hình với thay đổi do mã.

## 15. Các lỗi thường gặp khi khắc phục finding

| Cách làm | Vấn đề | Cách xử lý phù hợp |
|---|---|---|
| Suppress để gate xanh | Nguyên nhân vẫn còn | Điều tra và sửa; chỉ suppress khi có căn cứ |
| Tắt rule toàn profile vì một finding | Mất khả năng phát hiện ở nơi khác | Sửa scope/model hoặc ngoại lệ hẹp |
| Chỉ sửa dòng được báo | Có thể bỏ sót nguyên nhân ở caller hoặc module | Theo dõi luồng dữ liệu và dependency |
| Refactor chỉ để giảm điểm metric | Complexity có thể chuyển sang helper hoặc class khác | Đánh giá khả năng hiểu, test và coupling |
| Gộp mọi clone | Tạo abstraction không đúng domain | Xác minh cùng ý nghĩa và lý do thay đổi |
| Viết test chỉ để tăng coverage | Không xác minh hành vi | Dùng assertion độc lập và test biên |
| Đóng finding trước khi scan lại | Không có bằng chứng sau sửa | Chờ analysis hoàn tất trên đúng commit |
| Dùng false positive cho vấn đề khó sửa | Làm sai dữ liệu rủi ro | Dùng accepted risk có thời hạn |
| Không ghi owner cho ngoại lệ | Suppression tồn tại vô hạn | Gán người chịu trách nhiệm và ngày review |
| So sánh metric khác cấu hình | Kết luận sai về hiệu quả | So sánh cùng phạm vi và revision |
| Gộp refactor với đổi API lớn | Khó review và rollback | Tách bước hoặc ghi rõ compatibility plan |

## 16. Checklist chọn và xác minh remediation

- [ ] Đã đọc rule, vị trí, commit và ngữ cảnh đầy đủ.
- [ ] Đã xác minh finding có phản ánh vấn đề thật không.
- [ ] Đã đánh giá impact, likelihood và phạm vi ảnh hưởng.
- [ ] Đã tìm nguyên nhân trực tiếp và điều kiện góp phần.
- [ ] Đã chọn cấp xử lý phù hợp: method, class, module, repository hoặc hệ thống.
- [ ] Đã xác định hành vi và hợp đồng cần giữ.
- [ ] Đã chọn biện pháp sửa, refactor, cấu hình hoặc ngoại lệ có lý do.
- [ ] Không dùng suppression để che một vấn đề có thật.
- [ ] False positive có bằng chứng và phạm vi cụ thể.
- [ ] Accepted risk có owner, biện pháp giảm thiểu và ngày xem xét.
- [ ] Test có assertion cho kết quả, lỗi, trạng thái và tác dụng phụ quan trọng.
- [ ] Test biên và regression test được bổ sung theo rủi ro.
- [ ] Dependency, API và schema compatibility được kiểm tra khi liên quan.
- [ ] Analyzer được chạy lại trên đúng commit và profile revision.
- [ ] Metric được so sánh trên cùng phạm vi và cấu hình.
- [ ] Reviewer xác nhận nguyên nhân đã được xử lý.
- [ ] Finding được đóng theo trạng thái đúng và liên kết với bằng chứng.
- [ ] Sau triển khai, vùng rủi ro được theo dõi để phát hiện hồi quy.

Chọn cách khắc phục đúng nghĩa là xử lý nguyên nhân của finding và xác minh tác động bằng test, review cùng lần phân tích mới. Sửa mã, refactor, thay đổi cấu hình, false positive và accepted risk là các quyết định khác nhau; cần ghi đúng trạng thái và bằng chứng cho từng trường hợp. Khi nhóm triage theo tác động, chọn phạm vi vừa đủ, giữ hợp đồng nghiệp vụ và xác minh trên đúng commit, continuous inspection trở thành vòng phản hồi giúp cải thiện chất lượng thật thay vì chỉ làm báo cáo ít cảnh báo hơn.

