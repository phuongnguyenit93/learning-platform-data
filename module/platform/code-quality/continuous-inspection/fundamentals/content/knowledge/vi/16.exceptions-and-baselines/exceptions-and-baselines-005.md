# Giới hạn phạm vi suppress hoặc exclusion nhỏ nhất phù hợp

Trong kiểm tra chất lượng mã liên tục, đôi khi một phát hiện cần được xử lý như ngoại lệ: cảnh báo là false positive, rủi ro đã được xem xét và chấp nhận, hoặc tệp được sinh tự động không thuộc phạm vi mà nhóm có thể chỉnh sửa. Ngoài ra, có trường hợp cần loại một phần mã khỏi một phép đo cụ thể. Những quyết định này có thể hữu ích, nhưng nếu áp dụng phạm vi quá rộng, nhóm sẽ che khuất vấn đề thật và làm sai lệch số liệu chất lượng.

Nguyên tắc quan trọng là **chọn phạm vi suppress hoặc exclusion nhỏ nhất vẫn giải quyết đúng lý do ngoại lệ**. Nếu một cảnh báo sai ở một vị trí, không tắt cả rule cho toàn project. Nếu chỉ một tệp được sinh tự động, không loại toàn bộ module có chứa cả mã do con người duy trì. Mỗi ngoại lệ cần có lý do, bằng chứng, người chịu trách nhiệm và thời điểm xem xét lại.

Trong module **Continuous Inspection Fundamentals**, nguyên tắc này giúp duy trì độ tin cậy của rule, quality profile, quality gate và các chỉ số coverage, duplication, complexity. Ngoại lệ được quản lý đúng cách giữ cho kết quả phân tích tập trung vào mã có trách nhiệm chất lượng rõ ràng, đồng thời không biến suppression thành cách né tránh xử lý nợ kỹ thuật.

## 1. Phân biệt suppression và exclusion

Hai thuật ngữ thường được dùng gần nhau nhưng có tác động khác nhau. Tên gọi và hành vi chính xác phụ thuộc công cụ phân tích.

- **Suppression (ẩn/bỏ qua một phát hiện):** công cụ vẫn có thể phân tích mã và nhận diện vấn đề, nhưng một finding cụ thể hoặc một nhóm finding được đánh dấu để không hiển thị, không tạo issue mới hoặc không tham gia một số điều kiện gate theo cấu hình.
- **Exclusion (loại khỏi phạm vi phân tích/đo lường):** một tệp, thư mục, module hoặc phần mã không được đưa vào một bước phân tích hoặc một phép đo nhất định. Vì công cụ không xét phần đó trong phạm vi tương ứng, các issue hoặc measures ở đó có thể không được tạo ra.

Ví dụ, nếu một dòng mã có cảnh báo false positive, nhóm có thể suppress đúng finding đó và vẫn phân tích phần còn lại của tệp. Nếu một tệp client được sinh tự động và không được chỉnh sửa trực tiếp, nhóm có thể loại chính xác tệp đó khỏi một số phân tích theo chính sách. Hai hành động này khác nhau về bằng chứng và ảnh hưởng đến số liệu.

### 1.1. Các loại ngoại lệ thường gặp

| Loại | Phạm vi tác động | Ví dụ |
|---|---|---|
| Issue-level suppression | Một finding cụ thể | Một cảnh báo tại một biểu thức đã được xác minh là false positive |
| Local/rule suppression | Một dòng, symbol hoặc vùng mã đối với một rule | Một trường hợp đặc biệt có lý do rõ ràng và không thể sửa theo cách thông thường |
| Rule deactivation | Rule bị tắt trong profile cho một phạm vi rộng | Rule không áp dụng với framework hoặc ngôn ngữ của project |
| Source exclusion | Tệp/thư mục/module không được phân tích như source | Mã vendor hoặc generated code không thuộc quyền chỉnh sửa |
| Coverage exclusion | Mã không được đưa vào mẫu số coverage | Mã sinh tự động hoặc bootstrap code theo chính sách đo đã thống nhất |
| Duplication exclusion | Mã không tham gia phép đo clone/duplication | Tệp sinh tự động có cấu trúc lặp do generator tạo ra |

Không phải nền tảng nào cũng hỗ trợ mọi loại ngoại lệ hoặc cùng mức độ chi tiết. Trước khi áp dụng, cần xác minh exclusion ảnh hưởng đến toàn bộ phân tích hay chỉ một metric. Đừng suy ra từ tên tùy chọn; hãy kiểm tra tài liệu và kết quả thực tế.

## 2. Thứ tự ưu tiên khi gặp cảnh báo

Trước khi suppress hoặc exclude, cần xác định bản chất của vấn đề. Ngoại lệ không nên là lựa chọn mặc định khi issue khó sửa hoặc làm quality gate fail.

1. **Xác minh phát hiện:** đọc rule, vị trí, ngữ cảnh và điều kiện kích hoạt.
2. **Nếu là vấn đề thật, ưu tiên sửa:** sửa nguyên nhân, bổ sung test và chạy lại phân tích.
3. **Nếu là false positive, ghi nhận bằng chứng:** chỉ suppress finding đã được xác minh là không áp dụng hoặc bị công cụ nhận diện sai.
4. **Nếu rủi ro là thật nhưng được chấp nhận, quản lý accepted risk:** ghi rõ lý do, tác động, biện pháp bù và thời điểm xem xét lại.
5. **Nếu mã thực sự ngoài phạm vi, dùng exclusion hẹp:** chẳng hạn file sinh tự động hoặc vendor source đã được xác định rõ.
6. **Nếu rule không phù hợp trên toàn bộ một phạm vi, xem xét profile:** chỉ tắt rule sau đánh giá và phê duyệt ở cấp phù hợp.

Không dùng `False Positive` để mô tả một rủi ro có thật mà nhóm chưa muốn sửa. Cũng không dùng `Won't Fix` hoặc `Accepted Risk` để che một cảnh báo chưa được điều tra. Trạng thái phải phản ánh đúng quyết định và bằng chứng.

## 3. Chọn phạm vi ngoại lệ nhỏ nhất

Phạm vi có thể được cấu hình ở nhiều cấp, tùy khả năng công cụ:

1. **Một finding:** một issue ID hoặc fingerprint cụ thể.
2. **Một vị trí:** một dòng hoặc biểu thức trong một tệp.
3. **Một symbol:** một hàm, phương thức hoặc lớp.
4. **Một tệp:** một file cụ thể.
5. **Một thư mục hoặc module:** một nhóm tệp có chung đặc tính và quyền sở hữu.
6. **Một project:** toàn bộ phạm vi phân tích của project.
7. **Một tổ chức hoặc profile dùng chung:** nhiều project cùng chịu ảnh hưởng.

Hãy bắt đầu ở cấp hẹp nhất mà công cụ hỗ trợ và chỉ mở rộng khi có bằng chứng rằng lý do ngoại lệ áp dụng cho toàn bộ phạm vi lớn hơn.

### 3.1. Câu hỏi để chọn phạm vi

- Vấn đề chỉ xuất hiện tại một finding hay lặp lại ở nhiều vị trí?
- Những vị trí đó có cùng nguyên nhân và cùng quyền sở hữu không?
- Tệp có hoàn toàn do generator tạo ra hay chứa cả mã được chỉnh sửa thủ công?
- Rule có không phù hợp với toàn bộ ngôn ngữ/module hay chỉ một trường hợp?
- Exclusion có làm mất các kiểm tra khác mà nhóm vẫn cần không?
- Có thể sửa hoặc cấu hình riêng tại vị trí nhỏ hơn không?

Nếu chỉ một biểu thức là ngoại lệ, suppress cả file thường quá rộng. Nếu chỉ một rule không phù hợp với một module, không nên tắt rule trên profile dùng chung cho mọi project.

### 3.2. Ví dụ về phạm vi phù hợp

| Tình huống | Phạm vi thường nên cân nhắc trước | Phạm vi cần tránh nếu chưa có bằng chứng |
|---|---|---|
| Một finding sai tại một biểu thức | Finding hoặc vị trí cụ thể | Tắt rule toàn project |
| Một method generated có cảnh báo lặp | Method hoặc file sinh tự động nếu công cụ không hỗ trợ hẹp hơn | Loại toàn bộ source tree |
| Một thư mục vendor được import nguyên trạng | Đường dẫn vendor cụ thể | Loại cả thư mục `src/` có mã sản phẩm |
| Rule không áp dụng cho một framework riêng | Profile/module dùng framework đó | Tắt rule trong profile tổ chức dùng chung |
| Mã bootstrap không thuộc mục tiêu coverage | Coverage exclusion đúng file/nhóm file đã xác định | Loại toàn bộ module khỏi phân tích |

Các lựa chọn trên là nguyên tắc thiết kế. Cú pháp và cấp phạm vi cụ thể cần theo sản phẩm đang sử dụng.

## 4. Phân biệt false positive, accepted risk và won't fix

Ba trạng thái này không thể thay thế cho nhau.

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| False positive | Phát hiện không đúng hoặc rule không áp dụng trong ngữ cảnh mã đó | Phân tích luồng dữ liệu/điều kiện, tài liệu hoặc kết quả tái hiện chứng minh cảnh báo không hợp lệ |
| Accepted risk | Rủi ro có thật hoặc còn khả năng xảy ra nhưng được người có thẩm quyền chấp nhận | Mô tả tác động, lý do chấp nhận, biện pháp bù, người phê duyệt và thời điểm review |
| Won't Fix | Nhóm quyết định không sửa issue theo đánh giá hiện tại | Lý do không sửa, ảnh hưởng, phạm vi quyết định và người chịu trách nhiệm |
| Duplicate | Bản ghi trùng với issue khác đã được quản lý | Issue chính được liên kết và xác nhận cùng một vấn đề |

Tên trạng thái và khả năng tùy chỉnh phụ thuộc nền tảng. Một số công cụ dùng trạng thái khác hoặc cho phép đóng issue với resolution tương đương. Cần ánh xạ rõ trạng thái nội bộ với ý nghĩa thực tế.

### 4.1. False positive không phải là cách giảm backlog

Nếu issue là thật nhưng khó sửa, không được đánh dấu false positive. Việc phân loại sai làm mất độ tin cậy của lịch sử và khiến người khác nghĩ rủi ro đã được chứng minh là không tồn tại.

### 4.2. Accepted risk phải có người chịu trách nhiệm

Rủi ro được chấp nhận cần có người hoặc vai trò chịu trách nhiệm, phạm vi ảnh hưởng, lý do và điều kiện xem xét lại. Với rủi ro bảo mật hoặc dữ liệu quan trọng, việc chấp nhận cần theo quy trình phê duyệt của tổ chức. Suppress kỹ thuật không thay thế quyết định quản trị rủi ro.

### 4.3. Won't Fix không có nghĩa vấn đề biến mất

Không sửa có thể là quyết định hợp lý khi chi phí sửa lớn hơn lợi ích, hành vi được giữ vì tương thích hoặc issue không ảnh hưởng trong phạm vi sử dụng hiện tại. Tuy nhiên, trạng thái này cần được nhìn thấy trong báo cáo và có thể phải xem xét lại khi kiến trúc hoặc mức độ sử dụng thay đổi.

## 5. Suppression ở mức finding, dòng và symbol

Khi công cụ hỗ trợ ngoại lệ cục bộ, đây thường là lựa chọn ít ảnh hưởng nhất cho một trường hợp đặc biệt.

### 5.1. Suppress một finding cụ thể

Nếu issue có ID/fingerprint ổn định và được quản lý trên server, đánh dấu đúng issue có thể giữ nguyên các finding khác của cùng rule trong file. Cách này phù hợp với false positive đã được xác minh hoặc một finding được xử lý theo trạng thái riêng.

Khi dùng issue workflow, cần giữ lý do và liên kết tới bằng chứng. Nếu source thay đổi làm finding biến mất rồi xuất hiện lại ở vị trí khác, cần xác minh đó có còn là cùng trường hợp không.

### 5.2. Suppress một dòng hoặc vùng mã

Một số analyzer hỗ trợ annotation, pragma hoặc comment để bỏ qua rule ở vị trí nhất định. Cú pháp minh họa dưới đây chỉ thể hiện ý tưởng, không phải cú pháp dùng chung:

```text
// analyzer-specific: ignore RULE_ID
// Reason: value is validated by the framework adapter before this call.
special_case_operation(value)
```

Trong dự án thật, chỉ dùng cú pháp được analyzer hỗ trợ. Comment lý do nên đặt sát ngoại lệ để người review hiểu vì sao nó tồn tại. Nếu suppression chỉ áp dụng một dòng, không nên dùng cấu hình file-level hoặc project-level.

### 5.3. Suppress ở mức symbol

Nếu một method có hành vi đặc biệt và mọi finding của một rule trong method đó đều đã được đánh giá, suppression ở mức symbol có thể phù hợp. Tuy nhiên, nếu method được mở rộng về sau, ngoại lệ cũ có thể vô tình che cảnh báo mới. Nên giới hạn theo rule và kiểm tra lại khi symbol thay đổi.

### 5.4. Tránh suppression không có lý do

Một annotation chỉ có `ignore` mà không có lý do khiến người bảo trì không biết ngoại lệ dựa trên điều gì. Khi công cụ không hỗ trợ trường reason, ghi chú ở vị trí gần nhất hoặc liên kết tới ticket/decision record theo quy ước của nhóm.

## 6. Exclusion ở mức source và module

Exclusion thường có tác động lớn hơn suppression vì mã bị loại có thể không được phân tích. Nếu mã không nằm trong source scope, scanner có thể không phát hiện bug, vulnerability hoặc code smell ở đó.

### 6.1. Generated code

Mã sinh tự động có thể chứa cấu trúc lặp, tên biến hoặc định dạng do generator quyết định. Nếu nhóm không chỉnh sửa file sinh ra trực tiếp, có thể loại các file generated khỏi một số phép đo. Tuy nhiên:

- Xác định chính xác pattern hoặc thư mục output do generator tạo.
- Kiểm tra thư mục có chứa mã được viết thủ công hay không.
- Xác định generator/template có được phân tích riêng không.
- Giữ kiểm tra phù hợp trên mã nguồn tạo ra artifact.
- Đánh giá xem generated code có rủi ro bảo mật hoặc runtime nào vẫn cần kiểm soát không.

Không loại cả module chỉ vì module có một số file generated.

### 6.2. Vendor và third-party code

Thư viện bên thứ ba thường được quản lý bằng dependency/versioning thay vì sửa trực tiếp source. Có thể loại source vendor khỏi phân tích mã do nhóm sở hữu, nhưng vẫn cần quản lý phiên bản, vulnerability của dependency và quy trình cập nhật. Exclude vendor source không có nghĩa bỏ qua rủi ro bảo mật từ thư viện.

### 6.3. Test source và production source

Test code thường được phân loại riêng vì mục tiêu và cách đo khác production code. Việc loại test source khỏi một số measures có thể phù hợp nếu analyzer quy định như vậy, nhưng không nên vô tình loại test khỏi kiểm tra rule nếu nhóm vẫn muốn phát hiện lỗi trong test harness.

Hãy phân biệt cấu hình source scope, test scope, coverage report scope và duplication scope. Một tệp được phân loại là test source không nhất thiết tự động bị loại khỏi mọi loại phân tích.

### 6.4. Không dùng exclusion để che mã khó sửa

Nếu một module có nhiều issue hoặc complexity cao, loại module đó khỏi phân tích chỉ làm dashboard đẹp hơn mà không giảm rủi ro. Thay vào đó, giữ module trong phạm vi, phân loại backlog và đặt kế hoạch cải thiện theo mức độ ưu tiên.

## 7. Exclusion cho coverage và duplication có tác động riêng

Một số công cụ cho phép loại mã khỏi một metric nhưng vẫn giữ mã đó trong các phân tích khác. Cần xác minh chính xác phạm vi.

### 7.1. Coverage exclusion

Coverage exclusion loại một số file khỏi mẫu số hoặc khỏi phép tính coverage theo quy tắc của công cụ. Điều này có thể hợp lý với generated code, bootstrap hoặc mã không thể kiểm thử trực tiếp. Nhưng loại quá rộng sẽ làm tỷ lệ coverage tăng mà không có test mới.

Ví dụ, nếu project có 1.000 dòng có thể thực thi, 700 dòng được cover, coverage là 70%. Nếu loại 200 dòng chưa được cover khỏi mẫu số, coverage trở thành `700 / 800 = 87,5%`. Số test không đổi; chỉ phạm vi đo thay đổi.

Do đó, mỗi coverage exclusion phải có lý do đo lường rõ và được ghi nhận để người đọc hiểu vì sao mẫu số thay đổi.

### 7.2. Duplication exclusion

Duplication exclusion có thể loại generated code hoặc file đặc thù khỏi phép đo clone. Nếu loại một thư mục lớn, tỷ lệ duplication có thể giảm dù các đoạn lặp trong mã sản phẩm vẫn còn. Cần giữ source scope nhất quán qua các lần phân tích và xem xét lại khi generator hoặc cấu trúc repository thay đổi.

### 7.3. Source exclusion và metric exclusion không giống nhau

Source exclusion có thể làm một file biến mất khỏi nhiều phân tích; metric exclusion chỉ tác động đến một phép đo nếu công cụ hỗ trợ. Khi yêu cầu chỉ nhằm loại generated file khỏi coverage, ưu tiên cấu hình coverage exclusion thay vì loại toàn bộ file khỏi scanner nếu vẫn cần kiểm tra security hoặc bug.

## 8. Ảnh hưởng đến quality gate và baseline

Suppression và exclusion có thể làm thay đổi số issue, measures và kết quả gate. Ảnh hưởng phụ thuộc cách công cụ xử lý từng loại ngoại lệ.

| Thay đổi | Ảnh hưởng có thể có | Điều cần xác minh |
|---|---|---|
| Suppress một issue | Issue có thể không còn tham gia một số điều kiện gate | Resolution có được tính là fixed, accepted hay ignored? |
| Tắt rule trong profile | Không còn finding mới từ rule trong phạm vi profile | Những project/module nào chịu tác động? |
| Source exclusion | Issue và LOC của source bị loại có thể không còn trong phân tích | Những metric/rule nào bị mất dữ liệu? |
| Coverage exclusion | Mẫu số coverage giảm | Tỷ lệ thay đổi bao nhiêu và vì sao? |
| Duplication exclusion | Clone và denominator của duplication có thể thay đổi | Overall và new-code duplication thay đổi thế nào? |
| Exclusion trên mã mới | Một phần code có thể không còn tham gia new-code gate | Baseline và branch mapping có còn đúng không? |

### 8.1. Suppression không phải sửa issue

Một issue được suppress hoặc đánh dấu accepted risk không có nghĩa mã đã được sửa. Dashboard cần phân biệt trạng thái đã xử lý, false positive và accepted risk. Nếu chỉ xem số issue đang mở, nhóm có thể bỏ qua các rủi ro đã bị ẩn theo workflow.

### 8.2. Exclusion có thể làm metric trông tốt hơn

Khi loại file khỏi mẫu số, coverage hoặc duplication có thể cải thiện về mặt số học. Đây không phải cải thiện thực tế của mã. Báo cáo nên ghi nhận thay đổi cấu hình và lý do để so sánh theo thời gian công bằng.

### 8.3. New code và overall phải được xem riêng

Một exclusion có thể tác động khác nhau đến overall và new-code metrics. Nếu thay đổi baseline hoặc phạm vi new code cùng lúc, rất khó giải thích biến động. Nên thay đổi từng yếu tố riêng khi có thể, ghi nhận revision và chạy phân tích xác nhận.

## 9. Hồ sơ ngoại lệ cần lưu những gì?

Một ngoại lệ nên có đủ thông tin để người khác có thể review và quyết định giữ, thu hẹp hoặc gỡ bỏ.

| Trường | Nội dung |
|---|---|
| Exception ID | Mã định danh ngoại lệ hoặc ticket liên quan |
| Type | Suppression, source exclusion, coverage exclusion, duplication exclusion... |
| Rule/metric | Rule ID hoặc metric chịu ảnh hưởng |
| Scope | Finding ID, symbol, file, pattern, module hoặc project cụ thể |
| Reason | Lý do kỹ thuật và mục tiêu của ngoại lệ |
| Evidence | Bằng chứng false positive, generated status, dependency hoặc quyết định rủi ro |
| Owner | Người/nhóm chịu trách nhiệm xem xét |
| Approver | Người có thẩm quyền phê duyệt theo chính sách |
| Created at | Thời điểm tạo ngoại lệ |
| Expiry/review date | Ngày hết hạn hoặc ngày bắt buộc xem xét lại |
| Compensating controls | Biện pháp kiểm soát bù nếu rủi ro vẫn tồn tại |
| Related change | PR, commit, issue hoặc quyết định kiến trúc liên quan |

Không phải mọi ngoại lệ đều cần tất cả trường theo cùng một biểu mẫu, nhưng lý do, phạm vi, owner và khả năng xem xét lại là những thông tin cốt lõi. Với ngoại lệ bảo mật hoặc accepted risk, cần thêm phê duyệt và biện pháp kiểm soát theo chính sách tổ chức.

## 10. Thời hạn, rà soát và thu hồi ngoại lệ

Ngoại lệ nên được xem là quyết định có thể thay đổi theo thời gian, không phải cấu hình vĩnh viễn mặc định.

### 10.1. Đặt ngày hết hạn hoặc ngày review

Một ngoại lệ có thể được gắn ngày hết hạn hoặc ngày xem xét lại. Ví dụ:

- Suppression cho một issue trong lúc chờ upstream phát hành bản vá.
- Exclusion tạm thời cho generated code trong khi nhóm chuẩn hóa generator.
- Accepted risk được chấp nhận đến khi hoàn thành một biện pháp kiểm soát khác.

Nếu ngoại lệ có lý do dài hạn, vẫn nên đặt chu kỳ review để xác nhận lý do còn đúng và phạm vi chưa bị mở rộng.

### 10.2. Khi nào cần thu hồi?

Gỡ ngoại lệ khi:

- Nguyên nhân false positive đã được khắc phục trong analyzer hoặc rule.
- Mã không còn được sinh tự động hoặc đã chuyển sang source được duy trì.
- Dependency đã được thay thế hoặc nâng cấp.
- Rủi ro được chấp nhận đã được xử lý bằng bản vá/biện pháp khác.
- Phạm vi module hoặc quyền sở hữu thay đổi.
- Ngoại lệ không còn được owner xác nhận.

Sau khi gỡ, chạy lại phân tích để xác nhận finding và measures trở lại đúng phạm vi. Không xóa lịch sử ngoại lệ; lưu quyết định thu hồi và kết quả xác minh.

### 10.3. Rà soát định kỳ

Nhóm có thể rà soát ngoại lệ theo quý, theo release hoặc theo chu kỳ phù hợp với rủi ro. Ưu tiên ngoại lệ có phạm vi lớn, không có expiry, liên quan security, ảnh hưởng nhiều project hoặc làm thay đổi denominator của metric.

## 11. Quy trình phê duyệt một ngoại lệ

Một luồng kiểm soát đơn giản có thể gồm:

```mermaid
flowchart TD
    A[Phát hiện cần ngoại lệ] --> B[Điều tra và xác minh]
    B --> C{Vấn đề có thể sửa an toàn?}
    C -->|Có| D[Sửa mã và kiểm thử]
    C -->|Không hoặc ngoài phạm vi| E[Chọn loại ngoại lệ phù hợp]
    E --> F[Thu hẹp phạm vi tối thiểu]
    F --> G[Ghi reason, evidence, owner và review date]
    G --> H[Review/phê duyệt]
    H --> I[Áp dụng ngoại lệ]
    I --> J[Chạy lại scanner và kiểm tra metric/gate]
    J --> K[Rà soát định kỳ]
    K --> L{Còn cần ngoại lệ?}
    L -->|Không| M[Thu hồi và xác minh lại]
    L -->|Có| N[Gia hạn có lý do và phê duyệt]
```

Nếu ngoại lệ bị từ chối, finding vẫn ở trạng thái cần xử lý theo workflow của nhóm. Không được tự áp dụng cấu hình tạm thời ngoài quy trình chỉ để làm pipeline xanh.

## 12. Ví dụ thực tế

### 12.1. Một false positive tại một dòng

Scanner báo một cảnh báo null dereference ở dòng gọi API. Review xác minh framework luôn kiểm tra và bảo đảm giá trị không null trước khi gọi, nhưng analyzer không hiểu được contract đó.

Hướng xử lý:

1. Xác minh contract bằng tài liệu hoặc mã adapter.
2. Kiểm tra liệu có thể viết guard hoặc thay đổi code để analyzer hiểu được không.
3. Nếu cảnh báo vẫn là false positive, suppress đúng finding hoặc vị trí nhỏ nhất được hỗ trợ.
4. Ghi rule ID, lý do và bằng chứng.
5. Chạy lại scanner để bảo đảm các finding khác của cùng rule vẫn xuất hiện.

Không tắt rule null-safety trên toàn project chỉ vì một trường hợp này.

### 12.2. Một tệp generated trong module có mã thủ công

Module `api-client` chứa nhiều file được generator tạo và một số adapter do nhóm viết. Generated files có duplication cao do cấu trúc schema lặp.

Hướng xử lý:

- Xác định chính xác output path và pattern của generator.
- Chỉ loại file generated khỏi metric duplication nếu mục tiêu đo là mã do nhóm duy trì.
- Giữ adapter thủ công trong phạm vi phân tích.
- Theo dõi template/schema/generator vì lỗi trong nguồn sinh vẫn có thể tạo ra lỗi ở artifact.
- Kiểm tra lại pattern sau khi generator đổi cách đặt tên file.

Không exclude toàn bộ `api-client/` nếu trong đó còn code được viết và bảo trì thủ công.

### 12.3. Chấp nhận rủi ro tạm thời

Một dependency chưa có bản vá cho một cảnh báo bảo mật đã được xác minh. Nhóm cần tiếp tục phát hành trong thời gian chờ upstream.

Hướng xử lý:

1. Ghi nhận khả năng khai thác và tác động.
2. Xác định phạm vi endpoint/dữ liệu bị ảnh hưởng.
3. Áp dụng biện pháp bù như giới hạn đầu vào, giảm quyền hoặc chặn đường gọi rủi ro nếu phù hợp.
4. Xin phê duyệt theo quy trình risk acceptance.
5. Gắn owner, ngày review và điều kiện thu hồi.
6. Theo dõi bản vá upstream và chạy lại phân tích khi nâng cấp dependency.

Đây là accepted risk, không phải false positive. Suppression nếu được dùng chỉ là cách quản lý finding trên công cụ; quyết định rủi ro và biện pháp bù vẫn phải được lưu riêng.

### 12.4. Coverage thấp trong mã sản phẩm

Một module production có coverage thấp vì chưa có test. Việc exclude module khỏi coverage sẽ làm tỷ lệ tăng nhưng không tạo thêm bằng chứng kiểm thử.

Hướng xử lý phù hợp là xác định vùng rủi ro, bổ sung test và đặt kế hoạch cải thiện. Chỉ exclude nếu có lý do đo lường chính đáng, chẳng hạn phần mã được sinh tự động hoặc nằm ngoài mục tiêu coverage đã định nghĩa, và phải ghi nhận tác động đến mẫu số.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Suppress cả rule vì một finding sai | Che các vấn đề thật ở vị trí khác | Suppress finding hoặc symbol nhỏ nhất |
| Exclude cả module vì vài file generated | Bỏ mất phân tích mã sản phẩm | Dùng pattern chính xác cho file generated |
| Dùng false positive cho issue khó sửa | Sai lệch trạng thái và lịch sử rủi ro | Phân biệt accepted risk, won't fix và false positive |
| Không ghi lý do | Người sau không biết vì sao ngoại lệ tồn tại | Lưu reason và evidence gần cấu hình/issue |
| Không có owner hoặc expiry | Ngoại lệ tồn tại vô thời hạn | Gán owner và review date |
| Exclude để tăng coverage | Mẫu số giảm nhưng test không tăng | Giữ scope đo nhất quán, chỉ loại phần có lý do |
| Tắt rule dùng chung cho nhiều project | Ảnh hưởng lan rộng ngoài dự kiến | Thử nghiệm profile hẹp và đánh giá dependency |
| Dùng suppression để làm gate pass | Rủi ro bị che thay vì xử lý | Review điều kiện gate và quản trị ngoại lệ minh bạch |
| Không kiểm tra lại sau khi đổi scope | Metric và issue có thể sai mà không được nhận ra | Chạy lại scanner, so sánh file inventory và measures |

## 14. Checklist trước khi áp dụng suppress hoặc exclusion

- [ ] Đã xác minh finding và đọc rule/metric liên quan.
- [ ] Đã cân nhắc sửa nguyên nhân trước khi tạo ngoại lệ.
- [ ] Đã phân biệt false positive, accepted risk, won't fix và duplicate.
- [ ] Đã chọn đúng loại ngoại lệ: issue suppression, rule suppression hay metric/source exclusion.
- [ ] Phạm vi là finding/vị trí/symbol/file nhỏ nhất phù hợp.
- [ ] Không loại mã lân cận hoặc module không liên quan.
- [ ] Đã kiểm tra tác động đến source scope, coverage, duplication và quality gate.
- [ ] Có reason, evidence, owner và người phê duyệt phù hợp.
- [ ] Có expiry hoặc review date và điều kiện thu hồi.
- [ ] Biện pháp kiểm soát bù được ghi nếu rủi ro vẫn tồn tại.
- [ ] Cấu hình được review và lưu trong hệ thống quản lý thay đổi phù hợp.
- [ ] Scanner được chạy lại để xác nhận ngoại lệ chỉ tác động đúng phạm vi.
- [ ] Dashboard/báo cáo thể hiện rõ metric hoặc issue chịu ảnh hưởng.
- [ ] Ngoại lệ được rà soát và thu hồi khi không còn cần thiết.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Suppression | Cơ chế bỏ qua/ẩn một finding hoặc phạm vi rule theo hỗ trợ của công cụ |
| Exclusion | Loại mã khỏi một phạm vi phân tích hoặc phép đo |
| Issue-level suppression | Suppress một issue/finding cụ thể |
| Rule deactivation | Tắt rule trong quality profile cho một phạm vi |
| Source exclusion | Loại file/thư mục khỏi phân tích source |
| Coverage exclusion | Loại mã khỏi phép tính coverage theo cấu hình |
| Duplication exclusion | Loại mã khỏi phép đo duplication |
| False positive | Cảnh báo được xác minh là không đúng hoặc không áp dụng |
| Accepted risk | Rủi ro được đánh giá và chấp nhận có chủ đích |
| Won't Fix | Quyết định không sửa issue theo đánh giá hiện tại |
| Compensating control | Biện pháp kiểm soát bù khi rủi ro chưa được loại bỏ |
| Exception owner | Người/nhóm chịu trách nhiệm theo dõi ngoại lệ |
| Expiry/review date | Ngày hết hạn hoặc ngày bắt buộc xem xét lại |

Suppress và exclusion là công cụ quản lý ngoại lệ, không phải bằng chứng rằng vấn đề đã được sửa. Chọn phạm vi nhỏ nhất giúp giữ lại phần lớn tín hiệu phân tích, hạn chế ảnh hưởng đến coverage, duplication và quality gate, đồng thời làm cho quyết định có thể truy vết. Mỗi ngoại lệ cần lý do, bằng chứng, owner và thời điểm review; khi nguyên nhân không còn, phải thu hồi và xác minh lại bằng một lần phân tích hợp lệ.
