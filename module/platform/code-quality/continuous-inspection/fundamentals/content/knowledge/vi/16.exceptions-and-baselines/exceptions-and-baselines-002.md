# Phân biệt bỏ qua tệp, tắt quy tắc và chấp nhận một phát hiện

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, nhóm tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI bằng rule, quality profile, quality gate cùng các chỉ số coverage, duplication và complexity. Khi một kết quả phân tích không phù hợp với bối cảnh của dự án, nhóm có thể cần điều chỉnh phạm vi hoặc ghi nhận ngoại lệ. Tuy nhiên, ba hành động thường bị gọi chung là “bỏ qua” có ý nghĩa rất khác nhau: loại tệp khỏi phạm vi phân tích, tắt một quy tắc trong quality profile và chấp nhận hoặc xử lý một finding cụ thể.

Chọn sai cơ chế có thể làm mất dữ liệu quan trọng. Loại cả tệp khỏi phân tích có thể khiến nhiều rule và metric không còn được tính. Tắt rule có thể ảnh hưởng mọi tệp hoặc nhiều nhánh trong phạm vi profile. Chấp nhận một finding chỉ nên áp dụng cho phát hiện đã được xem xét, có lý do và người chịu trách nhiệm. Baseline lại là mốc dùng để xác định mã mới hoặc so sánh chất lượng; nó không mặc nhiên thay thế việc xác minh finding.

Bài học này giúp phân biệt các cơ chế, chọn đúng phạm vi ngoại lệ, quản lý baseline, ghi nhận lý do và thời hạn, đồng thời duy trì khả năng truy vết trong commit, PR và CI.

## 1. Vì sao cần phân biệt các cơ chế?

Continuous inspection cần một phạm vi phân tích rõ ràng và một tập rule phù hợp. Trong thực tế, có những trường hợp công cụ báo kết quả không hữu ích hoặc không thể áp dụng trực tiếp:

- Một thư mục chứa mã sinh tự động, không được chỉnh sửa trực tiếp.
- Một rule không phù hợp với framework hoặc quy ước của dự án.
- Một finding đã được con người xác minh là false positive.
- Một vấn đề có thật nhưng được chấp nhận tạm thời vì có biện pháp giảm thiểu khác.
- Một dự án lâu năm cần dùng baseline để tập trung vào mã mới trước.
- Một loại tệp hoặc thành phần không có ý nghĩa với một metric cụ thể.

Các tình huống này không giống nhau. Cần xác định điều gì đang không phù hợp: **đối tượng phân tích**, **quy tắc đánh giá**, **một kết quả cụ thể** hay **mốc so sánh**.

| Cơ chế | Đối tượng bị tác động | Phạm vi ảnh hưởng thường gặp | Câu hỏi cần trả lời |
|---|---|---|---|
| Bỏ qua tệp hoặc thư mục (file exclusion) | Tệp hoặc đường dẫn | Nhiều rule và metric trên phần mã bị loại | Những tệp này có thực sự nằm ngoài phạm vi sở hữu hoặc đo lường không? |
| Tắt rule (rule deactivation) | Một quy tắc trong quality profile hoặc cấu hình phân tích | Mọi vị trí mà rule áp dụng trong phạm vi profile | Rule có sai, không phù hợp hoặc cần thay bằng quy tắc khác không? |
| Chấp nhận hoặc xử lý finding | Một phát hiện cụ thể | Một issue hoặc một trường hợp đã xác định | Phát hiện này có đúng không, và quyết định xử lý là gì? |
| Baseline / New Code definition | Mốc so sánh và phạm vi mã mới | Cách phân loại mã mới, metric New Code và điều kiện gate | Mã nào được xem là mới kể từ mốc nào? |

Một ngoại lệ tốt cần giải quyết đúng vấn đề với phạm vi nhỏ nhất có thể. Nếu chỉ một finding sai nhưng nhóm loại cả thư mục khỏi phân tích, nhiều kiểm soát khác có thể bị mất theo.

## 2. Bỏ qua tệp hoặc thư mục (File Exclusion)

File exclusion là cấu hình loại một số tệp hoặc đường dẫn ra khỏi một phần hoặc toàn bộ hoạt động phân tích. Tùy công cụ, exclusion có thể áp dụng cho toàn bộ scanner, một ngôn ngữ, một loại rule hoặc một metric cụ thể.

Ví dụ về các khu vực có thể cần xem xét:

- Mã được sinh tự động từ schema hoặc generator.
- Thư viện bên thứ ba được vendoring vào repository.
- Tệp build, minified hoặc artifact được tạo trong pipeline.
- Fixture hoặc dữ liệu mẫu không phải mã ứng dụng.
- Tệp migration hoặc mã tương thích đặc biệt có chính sách kiểm tra riêng.

Không phải mọi thư mục có tên generated, vendor hoặc test đều nên bị loại trừ. Cần xác minh nội dung thực tế, quyền sở hữu và mục đích của từng đường dẫn.

### 2.1. Exclusion làm thay đổi phạm vi đo

Khi loại tệp khỏi phân tích, scanner có thể không chạy rule trên các tệp đó và metric có thể thay đổi:

- Issue trong các tệp bị loại không được báo trong kết quả tương ứng.
- Coverage có thể không tính các dòng trong phạm vi bị loại.
- Duplication có thể giảm vì các bản sao trong tệp bị loại không còn tham gia phép đo.
- Complexity có thể không phản ánh các hàm trong khu vực đó.
- Tổng số dòng hoặc mẫu số của metric có thể thay đổi.

Vì vậy, một tỷ lệ coverage hoặc duplication tốt hơn sau khi thêm exclusion không nhất thiết cho thấy mã đã được cải thiện. Có thể chỉ là phạm vi đo đã thu hẹp.

Trước khi thêm exclusion, hãy ghi nhận phạm vi cũ và mới để người đọc hiểu vì sao metric thay đổi.

### 2.2. Exclusion toàn bộ phân tích và exclusion riêng metric

Một số nền tảng cho phép loại tệp khỏi toàn bộ phân tích; một số cho phép cấu hình riêng cho coverage, duplication hoặc một nhóm rule. Hai cách có tác động khác nhau.

Ví dụ, mã sinh tự động có thể không cần được tính vào coverage của mã do developer sở hữu. Tuy nhiên, nếu mã đó được đưa vào sản phẩm và có rủi ro bảo mật, tổ chức vẫn có thể cần một cơ chế kiểm tra khác hoặc phân tích riêng.

Nếu công cụ hỗ trợ exclusion theo metric, hãy chọn đúng loại. Đừng loại tệp khỏi toàn bộ scanner chỉ vì không muốn tính chúng vào một tỷ lệ coverage.

### 2.3. Cách viết phạm vi exclusion

Ưu tiên phạm vi cụ thể và có thể giải thích:

- Một đường dẫn rõ ràng.
- Một mẫu tệp có quy ước ổn định.
- Một loại mã sinh được xác định bởi generator.
- Một khu vực có owner và quy trình kiểm soát riêng.

Tránh mẫu wildcard quá rộng có thể vô tình loại mã mới trong tương lai. Ví dụ, loại toàn bộ thư mục source chỉ vì một tệp trong đó được sinh tự động sẽ khiến các tệp viết tay cũng bị bỏ qua.

### 2.4. Ví dụ cấu hình minh họa

~~~yaml
analysis_scope:
  source:
    include:
      - "src/**"
    exclude:
      - "src/generated/**"
      - "vendor/**"
  coverage:
    exclude:
      - "src/generated/**"
~~~

Đây là ví dụ khái niệm, không phải cấu hình có thể dùng nguyên trạng cho mọi scanner. Cú pháp, thứ tự ưu tiên và việc một exclusion tác động đến những metric nào phụ thuộc công cụ.

### 2.5. Khi nào nên dùng file exclusion?

Có thể cân nhắc khi:

- Tệp thực sự nằm ngoài phạm vi mã cần đánh giá.
- Tệp được sinh tự động và có nguồn chuẩn khác cần kiểm soát.
- Thư viện vendor được quản lý qua quy trình dependency riêng.
- Một metric không có ý nghĩa với loại tệp đó.
- Có cách kiểm soát tương đương hoặc mạnh hơn ở nơi khác.

Không nên dùng exclusion chỉ vì:

- Tệp có nhiều issue.
- Coverage thấp.
- Duplication cao.
- Gate đang thất bại.
- Nhóm chưa có thời gian sửa.
- Một finding khó hiểu nhưng chưa được điều tra.

Nếu một tệp quan trọng do nhóm sở hữu có nhiều vấn đề, đó có thể là khoản debt cần lập kế hoạch, không phải lý do loại nó khỏi báo cáo.

## 3. Tắt quy tắc trong Quality Profile (Rule Deactivation)

Rule deactivation là việc ngừng áp dụng một quy tắc cụ thể trong quality profile hoặc cấu hình phân tích. Khác với file exclusion, tệp vẫn có thể được phân tích bởi các rule khác.

Ví dụ, một dự án có thể quyết định không dùng rule về một phong cách định dạng vì formatter đã xử lý hoàn toàn vấn đề đó. Hoặc rule không tương thích với framework đang dùng và tạo cảnh báo sai trên hầu hết mã hợp lệ.

### 3.1. Rule deactivation có phạm vi rộng hơn một finding

Khi tắt một rule trong profile, scanner có thể không tạo finding cho mọi vị trí mà rule đó từng áp dụng trong phạm vi profile. Điều này ảnh hưởng đến:

- Các tệp hiện tại.
- Các dòng mã mới được thêm trong tương lai.
- Các branch hoặc project dùng cùng profile.
- Dashboard và báo cáo theo rule.
- Điều kiện quality gate dựa trên finding do rule tạo ra.

Do đó, tắt rule là thay đổi chính sách kiểm tra. Cần xem tác động trên toàn bộ phạm vi được gắn profile, không chỉ một cảnh báo đang thấy trong PR.

### 3.2. Trước khi tắt rule, hãy kiểm tra nguyên nhân

Một rule có thể tạo cảnh báo không phù hợp vì:

- Cấu hình rule quá nghiêm hoặc tham số không đúng.
- Scanner không nhận diện đúng framework hoặc phiên bản thư viện.
- Source path hoặc exclusions sai.
- Rule thực sự không phù hợp với tiêu chuẩn của dự án.
- Finding cụ thể là false positive.
- Developer chưa hiểu yêu cầu của rule hoặc cách khắc phục.

Nếu chỉ một finding sai, hãy xem xét xử lý finding đó thay vì tắt rule cho mọi vị trí. Nếu nhiều finding sai vì một tham số, điều chỉnh tham số có thể phù hợp hơn deactivation.

### 3.3. Tắt rule không xóa trách nhiệm kiểm soát

Nếu rule bị tắt, cần xác định kiểm soát thay thế khi rủi ro vẫn tồn tại:

- Có rule khác kiểm tra cùng điều kiện không?
- Có test hoặc kiểm tra runtime tương đương không?
- Có quy trình review thủ công cụ thể không?
- Có công cụ chuyên biệt khác đảm nhận việc kiểm tra không?
- Ai chịu trách nhiệm xác nhận kiểm soát thay thế hoạt động?

Ví dụ, nếu rule về một pattern bảo mật không hoạt động tốt với framework, nhóm cần xác định cách kiểm tra an toàn tương ứng. Tắt rule mà không có biện pháp thay thế có thể tạo lỗ hổng kiểm soát.

### 3.4. Ví dụ cấu hình minh họa

~~~yaml
quality_profile:
  name: backend-default
  rules:
    - id: STYLE-LEGACY-004
      enabled: false
      reason: "Formatter đã kiểm soát cùng quy ước"
      owner: platform-team
      review_date: 2027-03-31
~~~

Đây là mô hình quản trị minh họa. Nhiều sản phẩm lưu trạng thái rule trong giao diện quản trị, API hoặc cấu hình riêng, không dùng YAML như trên.

### 3.5. Khi nào nên tắt rule?

Có thể cân nhắc khi:

- Rule không áp dụng cho ngôn ngữ, framework hoặc kiến trúc của dự án.
- Rule bị thay thế bởi kiểm soát khác có hiệu lực.
- Rule tạo false positive có hệ thống và chưa có cách cấu hình chính xác.
- Chính sách nội bộ đã quyết định không áp dụng quy tắc đó, có người phê duyệt.

Không nên tắt rule chỉ để làm dashboard xanh hoặc giảm số lượng issue. Nếu rule liên quan bảo mật, reliability hoặc tính đúng đắn, việc tắt cần được xem xét nghiêm ngặt hơn và có kiểm soát thay thế rõ ràng.

## 4. Chấp nhận hoặc xử lý một finding cụ thể

Một finding là kết quả cụ thể do rule hoặc công cụ tạo ra tại một vị trí, thành phần hoặc phạm vi xác định. Xử lý finding cho phép nhóm ghi nhận kết luận sau khi review.

Các nền tảng có thể dùng những trạng thái khác nhau như Confirmed, False Positive, Accepted, Won't Fix, Resolved, Closed hoặc Suppressed. Cần đọc định nghĩa của sản phẩm trước khi ánh xạ sang quy trình nội bộ.

### 4.1. False Positive

False positive là trường hợp công cụ báo một vấn đề nhưng điều kiện thực tế không xảy ra trong ngữ cảnh đã kiểm tra.

Ví dụ, rule nhận diện một tham số có vẻ đến từ đầu vào người dùng, nhưng nhóm đã xác minh nó được tạo từ một tập giá trị cố định, không thể bị điều khiển từ bên ngoài. Để đánh dấu false positive, cần có bằng chứng về nguồn dữ liệu và luồng xử lý.

Hồ sơ nên nêu:

- Finding ID và rule ID.
- Tệp, vị trí, project và revision.
- Điều kiện mà rule cho rằng đang xảy ra.
- Bằng chứng cho thấy điều kiện không đúng.
- Người xác minh và thời điểm.
- Phạm vi mà kết luận có hiệu lực.

Không nên dùng false positive vì cảnh báo khó sửa, vì nhóm không đồng ý với mức severity, hoặc vì deadline PR đang gần.

### 4.2. Accepted Risk

Accepted risk là một finding có thật hoặc rủi ro có cơ sở, nhưng người có thẩm quyền quyết định tạm thời chấp nhận rủi ro đó.

Hồ sơ cần có:

- Mô tả rủi ro và hậu quả có thể xảy ra.
- Lý do chưa xử lý ngay.
- Phạm vi bị ảnh hưởng.
- Biện pháp giảm thiểu đang có.
- Người phê duyệt theo thẩm quyền.
- Owner theo dõi.
- Ngày hoặc điều kiện xem xét lại.

Accepted risk không có nghĩa vấn đề đã được sửa hoặc không còn nguy hiểm. Khi biện pháp giảm thiểu mất hiệu lực, môi trường triển khai thay đổi hoặc xuất hiện bằng chứng mới, phải đánh giá lại.

### 4.3. Deferred

Deferred có nghĩa finding hợp lệ nhưng việc sửa được lên lịch vào thời điểm sau. Cần có ticket liên kết, owner, mức ưu tiên và ngày xem lại. Nếu không có các yếu tố này, deferred dễ trở thành trạng thái trì hoãn vô thời hạn.

Deferred và Accepted Risk có thể gần nhau trong một số công cụ, nhưng về mặt quản trị chúng trả lời hai câu hỏi khác nhau:

- Deferred: nhóm dự định sửa vấn đề vào một thời điểm sau.
- Accepted Risk: người có thẩm quyền chấp nhận tiếp tục vận hành với rủi ro đã nêu trong phạm vi và thời hạn xác định.

### 4.4. Won't Fix hoặc Not Applicable

Một số finding có thể không được sửa vì không phù hợp với thiết kế hoặc bối cảnh của thành phần. Cần ghi rõ lý do và phạm vi.

Không nên dùng Won't Fix như nhãn chung cho mọi việc không muốn làm. Nếu finding có thật và rủi ro vẫn tồn tại, cần phân biệt quyết định không sửa với quyết định chấp nhận rủi ro.

### 4.5. Resolved và Closed

Resolved thường biểu thị kết quả phân tích mới cho thấy điều kiện không còn tồn tại hoặc finding đã được xử lý theo vòng đời nền tảng. Closed thường là trạng thái quy trình sau khi xác nhận không cần theo dõi nữa. Một số công cụ gộp hai trạng thái.

Không nên đánh dấu Resolved chỉ vì developer nói đã sửa. Cần có phân tích trên revision mới, test hoặc bằng chứng thích hợp.

### 4.6. Suppressed không đồng nghĩa với Fixed

Suppressed có thể chỉ có nghĩa finding bị ẩn khỏi một báo cáo hoặc không làm gate thất bại theo cấu hình. Nó không chứng minh mã đã được sửa, cũng không nhất thiết nói rằng finding là false positive.

Khi dùng suppression, phải biết:

- Nó chỉ ẩn hiển thị hay thay đổi gate?
- Có ảnh hưởng đến báo cáo tổng thể không?
- Có được áp dụng cho các lần phân tích sau không?
- Có thời hạn hoặc phạm vi cụ thể không?
- Ai có thể xem lại quyết định?

## 5. Baseline là gì và nó khác ngoại lệ như thế nào?

Baseline là mốc tham chiếu dùng để xác định thay đổi hoặc so sánh kết quả chất lượng. Trong continuous inspection, baseline thường được dùng để xác định New Code hoặc phân biệt finding mới với finding đã tồn tại.

Baseline có thể dựa trên:

- Nhánh chính hoặc nhánh đích của PR.
- Commit cụ thể.
- Phiên bản phát hành.
- Ngày hoặc khoảng thời gian.
- Cơ chế tự động của nền tảng.

Baseline trả lời câu hỏi: “Phần mã nào được xem là mới so với mốc này?” Nó không tự trả lời finding có đúng hay không, có được chấp nhận hay không, hoặc rule có nên tắt hay không.

### 5.1. Baseline giúp kiểm soát mã mới

Với codebase lâu năm, có thể tồn tại nhiều issue cũ. Nếu quality gate yêu cầu toàn bộ codebase phải không có issue, mọi PR có thể bị chặn bởi debt không liên quan đến thay đổi hiện tại.

New Code baseline cho phép gate tập trung vào phần mã mới hoặc thay đổi theo định nghĩa của công cụ. Nhóm có thể yêu cầu thay đổi mới không tạo thêm issue nghiêm trọng, coverage đạt mục tiêu hoặc duplication không vượt ngưỡng, trong khi theo dõi debt cũ qua backlog riêng.

### 5.2. Baseline không nhất thiết loại issue cũ khỏi phân tích

Một số nền tảng vẫn phân tích và hiển thị toàn bộ issue, nhưng phân loại issue theo New Code hoặc Overall Code để đánh giá gate. Một số sản phẩm có quy trình riêng để đánh dấu issue tồn tại trước baseline. Cần đọc tài liệu của nền tảng.

Không nên suy luận rằng “nằm trước baseline” đồng nghĩa với “được chấp nhận”, “đã sửa” hoặc “không còn rủi ro”. Issue cũ vẫn có thể cần xử lý, nhất là khi nó nằm trên luồng quan trọng hoặc có tác động bảo mật.

### 5.3. Chọn và duy trì baseline

Baseline nên phản ánh workflow thực tế:

- Với PR, nhánh đích cần đúng và có đủ lịch sử SCM để xác định diff.
- Với release, mốc phát hành cần được cập nhật theo quy trình.
- Với commit cố định, cần ghi rõ lý do và quản lý thay đổi mốc.
- Với baseline theo thời gian, cần hiểu rằng phạm vi có thể thay đổi theo thời gian.

Khi đổi main branch hoặc release baseline, hãy ghi nhận mốc cũ, mốc mới, ngày hiệu lực và ảnh hưởng đến metric. Không thay baseline chỉ để làm quality gate Passed cho một PR cụ thể.

### 5.4. Những lỗi làm New Code bị nhận diện sai

Các nguyên nhân thường gặp:

- Shallow clone thiếu commit tham chiếu.
- Pipeline checkout sai nhánh đích.
- Thiếu merge base hoặc SCM metadata.
- Rename hoặc move file không được nhận diện đúng.
- Formatter làm diff xuất hiện nhiều dòng hơn thay đổi logic.
- Baseline được đổi mà không thông báo.
- Scanner nhận sai project key hoặc branch metadata.

Khi New Code scope bất thường, hãy điều tra lịch sử SCM, diff, branch và cấu hình baseline trước khi tạo exclusion hoặc tắt rule.

## 6. So sánh bốn cơ chế trong cùng một tình huống

Giả sử một repository có thư mục mã sinh tự động, một rule tạo cảnh báo sai trên một pattern framework và một finding bảo mật cụ thể cần review.

| Tình huống | Cơ chế phù hợp để xem xét | Lý do |
|---|---|---|
| Thư mục generated chứa mã do generator tạo và có nguồn chuẩn riêng | File exclusion có phạm vi cụ thể hoặc exclusion theo metric | Đối tượng cần loại là nhóm tệp xác định |
| Một rule không tương thích với framework và tạo cảnh báo sai trên nhiều vị trí | Điều chỉnh tham số hoặc tắt rule trong profile sau review | Vấn đề nằm ở chính quy tắc áp dụng rộng |
| Một finding cụ thể bị đánh dấu nhầm | Đánh dấu False Positive với bằng chứng | Chỉ một kết quả cần được xử lý |
| Finding có thật nhưng rủi ro được chấp nhận tạm thời | Accepted Risk có approver, mitigation và ngày xem lại | Rủi ro vẫn tồn tại và cần quản trị |
| Repository có nhiều issue cũ, PR chỉ nên bị đánh giá theo thay đổi mới | New Code baseline | Mục tiêu là xác định phạm vi so sánh, không xóa issue |
| Một file có nhiều issue nhưng vẫn là mã quan trọng | Tạo debt item và sửa theo kế hoạch | Không nên loại mã chỉ để che kết quả |

Cùng một dự án có thể cần nhiều cơ chế cho các trường hợp khác nhau. Không nên dùng một ngoại lệ tổng quát để giải quyết mọi loại vấn đề.

## 7. Quy trình quyết định ngoại lệ

Một quy trình thống nhất giúp ngoại lệ có thể kiểm tra và không trở thành cách né quality gate.

### Bước 1: Xác định vấn đề thực sự

Đọc finding, rule, tệp, revision, phạm vi và trạng thái analysis. Xác nhận đây là vấn đề của file scope, rule, finding hay baseline.

### Bước 2: Chọn cơ chế có phạm vi nhỏ nhất

- Nếu đối tượng nằm ngoài phạm vi đo, xem xét exclusion cụ thể.
- Nếu rule không phù hợp trên phạm vi rộng, điều chỉnh rule hoặc profile.
- Nếu chỉ một finding sai, xử lý finding đó.
- Nếu finding có thật nhưng chưa sửa, ghi deferred hoặc accepted risk.
- Nếu vấn đề nằm ở cách phân loại mã mới, kiểm tra baseline và SCM.

### Bước 3: Đánh giá tác động phụ

Trước khi áp dụng, hãy xem:

- Những tệp hoặc issue nào khác bị ảnh hưởng?
- Metric nào thay đổi mẫu số?
- Có rule hoặc kiểm soát nào bị bỏ qua?
- Quality gate có thể đánh giá thiếu dữ liệu không?
- Dashboard và báo cáo lịch sử có bị thay đổi cách diễn giải không?
- Có kiểm soát thay thế cần thiết không?

### Bước 4: Ghi lý do và bằng chứng

Một ngoại lệ phải nêu vấn đề, lý do, phạm vi và bằng chứng. Tránh lý do chung như “false positive” hoặc “legacy code” mà không giải thích.

### Bước 5: Chỉ định owner và người phê duyệt

Owner theo dõi ngoại lệ và nhắc việc xem lại. Người phê duyệt phải có thẩm quyền phù hợp với rủi ro. Ngoại lệ bảo mật có thể cần security owner; thay đổi profile dùng chung có thể cần platform owner.

### Bước 6: Đặt thời hạn hoặc điều kiện xem lại

Ngoại lệ có thời hạn nên tự hết hiệu lực hoặc được rà soát theo quy trình. Với trường hợp không thể đặt ngày, cần một điều kiện cụ thể, chẳng hạn khi framework được nâng cấp hoặc khi module được tái cấu trúc.

### Bước 7: Xác minh sau thay đổi

Chạy lại phân tích trên đúng commit và xác nhận phạm vi ngoại lệ hoạt động như dự định. Kiểm tra rằng các rule khác vẫn phân tích tệp liên quan và metric không bị thay đổi ngoài ý muốn.

~~~mermaid
flowchart TD
    A["Finding hoặc metric bất thường"] --> B["Xác minh project, revision, rule và scope"]
    B --> C{"Vấn đề nằm ở đâu?"}
    C -->|Tệp ngoài phạm vi| D["Xem xét file / metric exclusion"]
    C -->|Rule không phù hợp| E["Điều chỉnh tham số hoặc profile"]
    C -->|Một finding cụ thể| F["False positive, accepted risk hoặc deferred"]
    C -->|Phạm vi mã mới sai| G["Kiểm tra baseline và SCM"]
    D --> H["Đánh giá tác động và kiểm soát thay thế"]
    E --> H
    F --> H
    G --> H
    H --> I["Ghi lý do, owner, approver và thời hạn"]
    I --> J["Áp dụng thay đổi có kiểm soát"]
    J --> K["Chạy phân tích lại và kiểm tra kết quả"]
    K --> L["Theo dõi, rà soát hoặc gỡ ngoại lệ"]
~~~

## 8. Hồ sơ ngoại lệ cần có gì?

Một hồ sơ ngoại lệ có thể dùng ticket, issue workflow, pull request cấu hình hoặc hệ thống quản trị chính sách. Dù lưu ở đâu, nên có các trường sau:

| Trường | Mục đích |
|---|---|
| Exception ID | Định danh để truy vết |
| Exception type | File exclusion, rule deactivation, finding disposition hoặc baseline change |
| Project và branch | Xác định phạm vi áp dụng |
| File path, rule ID hoặc finding ID | Chỉ rõ đối tượng |
| Revision / analysis | Gắn quyết định với bằng chứng |
| Rationale | Giải thích vì sao cần ngoại lệ |
| Evidence | Log, test, luồng dữ liệu hoặc tài liệu hỗ trợ |
| Risk and impact | Nêu rủi ro còn lại |
| Compensating control | Kiểm soát thay thế nếu có |
| Owner | Người theo dõi |
| Approver | Người phê duyệt |
| Created at / review by | Thời điểm tạo và xem lại |
| Expiration / exit criteria | Khi nào ngoại lệ hết hiệu lực |
| Related ticket | Công việc cần làm để loại bỏ ngoại lệ |

### 8.1. Ví dụ hồ sơ Accepted Risk

~~~yaml
exception:
  id: EX-024
  type: accepted_risk
  project: payment-service
  finding_id: FIND-318
  rule_id: SECURITY-RULE-021
  revision: "a81f2c7"
  rationale: "Luồng này hiện chỉ được gọi qua mạng nội bộ đã giới hạn"
  remaining_risk: "Rủi ro tăng nếu ranh giới mạng thay đổi"
  compensating_controls:
    - "Service identity bắt buộc"
    - "Network policy giới hạn caller"
    - "Audit log cho thao tác nhạy cảm"
  owner: payment-platform-owner
  approver: security-owner
  review_by: "2027-02-28"
  exit_criteria: "Hoàn tất thay đổi authorization ở cấp ứng dụng"
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc. Các biện pháp giảm thiểu phải thực sự tồn tại và được xác minh; không ghi một kiểm soát chỉ vì dự định triển khai sau này.

### 8.2. Ví dụ hồ sơ File Exclusion

~~~yaml
exception:
  id: EX-031
  type: file_exclusion
  project: customer-api
  paths:
    - "src/generated/openapi/**"
  scope:
    - "coverage"
  rationale: "Tệp được sinh từ OpenAPI schema; schema và generator được quản lý riêng"
  source_of_truth: "api/openapi.yaml"
  owner: api-platform-team
  review_by: "2027-04-01"
~~~

Ví dụ chỉ loại khỏi coverage. Nếu cần loại khỏi toàn bộ scanner, phải ghi rõ và đánh giá các kiểm soát khác cho khu vực đó.

## 9. Baseline và ngoại lệ cần được quản lý riêng

Một số nhóm dùng baseline để tránh xử lý toàn bộ legacy issue trong một lần. Điều đó hữu ích nhưng dễ bị hiểu nhầm thành cơ chế chấp nhận tất cả vấn đề cũ.

Nên giữ các khái niệm riêng:

- **Baseline:** xác định mốc so sánh và phạm vi New Code.
- **Finding disposition:** ghi nhận kết luận cho một issue cụ thể.
- **Rule profile:** xác định quy tắc nào được áp dụng.
- **File scope:** xác định mã nào được phân tích.
- **Quality gate:** xác định điều kiện nào phải đạt để tiếp tục quy trình.

Một finding có thể là legacy theo baseline nhưng vẫn cần sửa vì rủi ro cao. Một finding trong New Code có thể được xác nhận false positive bằng bằng chứng. Một rule có thể vẫn bật trong profile dù một số finding riêng được chấp nhận có kiểm soát.

### 9.1. Không dùng baseline để che issue mới

Nếu một PR tạo thêm finding nhưng nhóm thay baseline để finding đó không còn nằm trong New Code, gate có thể Passed mà vấn đề vẫn tồn tại. Thay baseline chỉ khi có lý do quản trị như release mới, thay đổi main branch hoặc chính sách New Code được phê duyệt.

Mọi thay đổi baseline cần có ngày hiệu lực và lịch sử. Không nên thay đổi ngược thời gian hoặc lặp lại chỉ để giải quyết một lần gate fail.

### 9.2. Legacy issue vẫn cần backlog

New Code gate có thể ngăn debt mới nhưng không tự giảm nợ cũ. Nhóm cần:

- Theo dõi issue overall.
- Xếp ưu tiên theo rủi ro và tần suất thay đổi.
- Gắn owner và ticket.
- Xử lý khi chạm vào khu vực mã.
- Lập kế hoạch riêng cho hotspot quan trọng.
- Rà soát finding cũ khi bối cảnh thay đổi.

## 10. Tích hợp ngoại lệ vào commit, PR và CI

Ngoại lệ nên được review như một thay đổi có ảnh hưởng đến chính sách chất lượng. Nếu một PR sửa file cấu hình scanner, quality profile hoặc baseline, reviewer cần hiểu rõ phạm vi ảnh hưởng.

Một luồng tham khảo:

1. PR tạo thay đổi mã hoặc đề xuất ngoại lệ.
2. CI chạy scanner với cấu hình hiện hành.
3. Finding hoặc metric được xác minh theo project, branch và commit.
4. Nếu cần ngoại lệ, người đề xuất tạo hồ sơ kèm lý do và bằng chứng.
5. Owner hoặc approver review rủi ro và phạm vi.
6. Cấu hình ngoại lệ được thay đổi qua PR hoặc cơ chế quản trị có audit log.
7. CI chạy lại để xác nhận chỉ đúng đối tượng dự kiến bị ảnh hưởng.
8. Dashboard hiển thị trạng thái ngoại lệ và ngày xem lại.
9. Đến hạn, owner xác nhận gia hạn có lý do hoặc gỡ ngoại lệ.

### 10.1. PR thay đổi quality profile

PR thay đổi profile nên hiển thị:

- Rule nào được bật, tắt hoặc đổi tham số.
- Project và branch nào chịu ảnh hưởng.
- Số finding dự kiến bị ảnh hưởng nếu có dữ liệu.
- Lý do thay đổi.
- Kiểm soát thay thế.
- Người phê duyệt.
- Cách rollback nếu kết quả không như dự kiến.

Không nên gộp một thay đổi profile diện rộng vào PR feature mà không giải thích. Tách thay đổi chính sách có thể giúp reviewer tập trung vào tác động của nó.

### 10.2. CI phải phân biệt ngoại lệ hợp lệ và lỗi phân tích

Một pipeline cần phân biệt:

- Scanner hoàn tất và không có finding.
- Scanner hoàn tất, có finding nhưng finding được xử lý theo trạng thái được phép.
- Scanner thất bại hoặc thiếu dữ liệu.
- Rule bị tắt theo profile.
- Tệp bị loại khỏi scope.
- Gate đang chờ phân tích.

Không có finding vì rule đã tắt hoặc tệp bị loại không giống với không có vấn đề sau khi phân tích đầy đủ. Báo cáo nên giữ thông tin cấu hình để người đọc hiểu giới hạn của kết quả.

## 11. Rà soát và thu hồi ngoại lệ

Ngoại lệ không nên tồn tại mãi chỉ vì đã được cấu hình một lần. Cần rà soát theo ngày hoặc điều kiện đã định.

Khi xem lại, hãy hỏi:

- Lý do ban đầu còn đúng không?
- Phạm vi tệp hoặc rule có còn cần ngoại lệ không?
- Kiểm soát thay thế có còn hoạt động không?
- Có thay đổi framework hoặc công cụ giúp xử lý nguyên nhân không?
- Có finding mới nào xuất hiện trong phạm vi không?
- Owner và approver còn đúng vai trò không?
- Có thể thu hẹp phạm vi hoặc gỡ ngoại lệ không?

### 11.1. Điều kiện kết thúc ngoại lệ

Một ngoại lệ có thể kết thúc khi:

- Mã được sửa và finding được xác minh Resolved.
- Generator hoặc pipeline được sửa để không cần exclusion.
- Rule được cấu hình lại và đã hoạt động đúng.
- Framework được nâng cấp, rule hiện đã phù hợp.
- Kiểm soát thay thế được tích hợp vào quy trình chính thức.
- Rủi ro không còn tồn tại do kiến trúc hoặc môi trường thay đổi.

Sau khi gỡ ngoại lệ, chạy lại analysis và kiểm tra kết quả. Đừng chỉ xóa cấu hình mà không xác nhận rule hoặc metric hoạt động như dự kiến.

### 11.2. Gia hạn ngoại lệ

Nếu vẫn cần ngoại lệ, gia hạn phải có lý do cập nhật. Không nên gia hạn tự động chỉ vì chưa có người xử lý. Owner cần nêu:

- Điều gì đã thay đổi kể từ lần review trước?
- Rủi ro còn lại là gì?
- Kiểm soát giảm thiểu có hiệu lực không?
- Công việc loại bỏ ngoại lệ đang ở trạng thái nào?
- Mốc xem lại tiếp theo là khi nào?

Với rủi ro bảo mật, việc gia hạn cần theo đúng thẩm quyền và chính sách của tổ chức.

## 12. Những sai lầm thường gặp

1. **Loại cả thư mục vì một finding:** làm mất các kiểm tra khác trên mã quan trọng.
2. **Tắt rule để xử lý một false positive:** ảnh hưởng mọi vị trí mà rule áp dụng.
3. **Đánh dấu mọi issue là Won't Fix:** làm mất phân biệt giữa false positive và accepted risk.
4. **Coi Suppressed là Resolved:** che trạng thái thực của vấn đề.
5. **Dùng baseline để loại finding mới:** làm sai mục tiêu kiểm soát New Code.
6. **Không ghi owner và ngày xem lại:** ngoại lệ tồn tại vô thời hạn.
7. **Lý do chung chung:** người khác không thể đánh giá hoặc kiểm toán quyết định.
8. **Không giữ bằng chứng nguồn:** khó truy vết finding và revision.
9. **Exclusion quá rộng:** metric đẹp hơn nhưng phạm vi đo không còn đại diện.
10. **Không kiểm tra kiểm soát thay thế:** tạo khoảng trống bảo mật hoặc reliability.
11. **Không chạy lại analysis:** không biết ngoại lệ có tác động đúng như dự kiến.
12. **Không rà soát sau nâng cấp công cụ:** rule hoặc parser có thể đã được sửa, nhưng ngoại lệ cũ vẫn còn.

## 13. Ví dụ xuyên suốt: một finding, ba quyết định khác nhau

Một scanner báo finding về việc sử dụng một API cũ trong tệp mã sinh tự động. Nhóm cần điều tra trước khi chọn cách xử lý.

**Trường hợp A — Tệp thực sự được sinh tự động và có nguồn chuẩn**

Nếu tệp được tạo từ schema đã được kiểm soát, developer không sửa trực tiếp và có bước kiểm tra schema/generator, nhóm có thể xem xét exclusion có phạm vi cụ thể. Cần xác nhận mã sinh không chứa logic nhạy cảm cần một kiểm soát khác.

**Trường hợp B — Rule không phù hợp với phiên bản framework**

Nếu cùng rule tạo cảnh báo sai trên nhiều tệp viết tay do scanner chưa hỗ trợ phiên bản framework, nhóm có thể điều chỉnh tham số, nâng cấp scanner hoặc tạm tắt rule theo profile sau khi đánh giá rủi ro. Nếu rule liên quan bảo mật, cần có kiểm soát thay thế và phê duyệt phù hợp.

**Trường hợp C — Finding cụ thể bị xác minh là false positive**

Nếu chỉ một vị trí có dữ liệu đầu vào cố định và luồng dữ liệu chứng minh không thể bị điều khiển, nhóm có thể đánh dấu finding đó là false positive với bằng chứng. Rule vẫn tiếp tục chạy trên các vị trí khác.

Ba trường hợp có thể trông giống nhau trên dashboard, nhưng cơ chế và phạm vi tác động khác nhau. Chọn đúng cách giúp giữ các kiểm soát khác hoạt động và tránh che khuất rủi ro.

## 14. Checklist chọn đúng cơ chế ngoại lệ

Trước khi thay đổi scope, profile, finding status hoặc baseline, hãy kiểm tra:

- [ ] Finding thuộc đúng project, branch, commit và analysis.
- [ ] Đã đọc rule và hiểu điều kiện kích hoạt.
- [ ] Đã xác định vấn đề nằm ở file scope, rule, finding hay baseline.
- [ ] File exclusion chỉ áp dụng cho đường dẫn hoặc metric thực sự cần loại.
- [ ] Không loại mã quan trọng chỉ để cải thiện coverage hoặc duplication.
- [ ] Rule deactivation đã xem tác động trên toàn bộ profile và project liên quan.
- [ ] Finding false positive có bằng chứng cụ thể.
- [ ] Accepted risk có remaining risk, mitigation, owner và approver.
- [ ] Deferred có ticket, thời hạn và điều kiện xem lại.
- [ ] Suppressed không bị hiểu nhầm là Fixed hoặc Resolved.
- [ ] Baseline có mốc, lý do và ngày hiệu lực rõ ràng.
- [ ] Issue cũ vẫn được theo dõi trong backlog.
- [ ] Ngoại lệ có lịch sử thay đổi và ngày xem lại.
- [ ] CI phân biệt no finding với missing analysis hoặc rule bị tắt.
- [ ] Đã chạy lại analysis để xác nhận tác động.
- [ ] Có kế hoạch thu hồi ngoại lệ khi nguyên nhân được xử lý.

## Kết luận

File exclusion, rule deactivation, finding disposition và baseline giải quyết các vấn đề khác nhau. Exclusion thay đổi đối tượng hoặc metric được phân tích; tắt rule thay đổi chính sách kiểm tra trên phạm vi profile; xử lý finding ghi nhận kết luận cho một phát hiện cụ thể; baseline xác định mốc so sánh và phạm vi New Code. Nhóm cần chọn cơ chế có phạm vi nhỏ nhất, giữ bằng chứng, nêu lý do, chỉ định owner và approver, đặt thời hạn xem lại, đồng thời kiểm tra tác động đến metric và quality gate. Ngoại lệ có quản trị giúp xử lý những trường hợp không phù hợp mà vẫn duy trì khả năng truy vết; baseline giúp kiểm soát thay đổi mới nhưng không xóa trách nhiệm quản lý nợ kỹ thuật cũ.
