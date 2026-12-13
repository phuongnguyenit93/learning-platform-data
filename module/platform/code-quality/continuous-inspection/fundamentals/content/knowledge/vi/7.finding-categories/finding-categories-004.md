# Phân biệt cảnh báo tự động và kết luận lỗi đã được xác nhận

Một công cụ phân tích mã có thể báo một vị trí đáng ngờ, nhưng cảnh báo đó chưa tự động trở thành lỗi đã được xác nhận. Công cụ áp dụng rule lên mã nguồn và dữ liệu được cung cấp; kết quả là tín hiệu cần được kiểm tra trong ngữ cảnh thực tế. Có cảnh báo phản ánh lỗi rõ ràng, có cảnh báo cần chuyên gia đánh giá, có cảnh báo không áp dụng và cũng có vấn đề chỉ xuất hiện khi chạy test hoặc vận hành.

Phân biệt đúng các loại phát hiện giúp nhóm ưu tiên công việc, tránh sửa mã không cần thiết và không bỏ sót rủi ro nghiêm trọng. Trong quy trình kiểm tra chất lượng liên tục, cần phân loại theo bản chất vấn đề, xác minh bằng chứng, đánh giá tác động rồi ghi nhận quyết định xử lý. Số lượng cảnh báo giảm không phải mục tiêu độc lập; mục tiêu là hiểu và xử lý những rủi ro có thật.

## Cảnh báo tự động là tín hiệu, không phải phán quyết

Rule thường tìm một mẫu cú pháp, luồng dữ liệu hoặc cấu trúc có khả năng gây lỗi. Khi mẫu được phát hiện, scanner tạo một finding (phát hiện) với vị trí, rule, loại, mức độ và đôi khi có thông tin về luồng dữ liệu hoặc cách khắc phục.

Một finding có thể đúng về mặt cú pháp nhưng không gây vấn đề trong ngữ cảnh cụ thể. Ví dụ, rule phát hiện một biến có thể null, nhưng hợp đồng của hàm gọi bảo đảm giá trị đã được kiểm tra ở lớp trước. Ngược lại, một lỗi nghiệp vụ có thể hoàn toàn không khớp với rule nào và chỉ được phát hiện qua test, review hoặc phản ánh khi vận hành.

Hãy phân biệt ba khái niệm:

- **Finding / cảnh báo:** công cụ hoặc người đánh giá đã chỉ ra một dấu hiệu cần xem xét.
- **Defect / lỗi đã xác nhận:** có bằng chứng cho thấy hành vi hoặc thuộc tính của phần mềm không đáp ứng yêu cầu, hợp đồng hoặc tiêu chuẩn đã thống nhất.
- **Risk / rủi ro:** khả năng xảy ra cùng mức tác động nếu vấn đề được khai thác hoặc điều kiện kích hoạt xuất hiện. Một cảnh báo có thể biểu thị rủi ro tiềm ẩn trước khi có lỗi quan sát được.

Vì vậy, không nên gọi tất cả finding là bug. Cũng không nên bỏ qua finding chỉ vì chưa tái hiện được ngay; một số lỗ hổng bảo mật hoặc điều kiện hiếm gặp cần phân tích luồng dữ liệu và ngữ cảnh để xác minh.

## Những nhóm phát hiện thường gặp

Tên gọi và cách phân loại có thể khác nhau giữa các công cụ, nhưng các nhóm dưới đây phổ biến trong phân tích chất lượng mã.

| Nhóm | Ý nghĩa | Ví dụ | Cách xác minh |
|---|---|---|---|
| **Bug** | Dấu hiệu có thể khiến chương trình thực hiện sai hoặc hoạt động ngoài dự kiến. | Nhánh điều kiện sai, dereference giá trị null, tài nguyên không được giải phóng. | Đọc luồng điều khiển và dữ liệu, kiểm tra hợp đồng, viết test tái hiện hoặc chứng minh đường đi có thể xảy ra. |
| **Vulnerability** | Điểm yếu bảo mật có khả năng bị khai thác để ảnh hưởng dữ liệu, quyền truy cập hoặc hệ thống. | Truy vấn ghép chuỗi từ đầu vào không tin cậy, thiếu kiểm tra quyền, xử lý bí mật không an toàn. | Truy vết nguồn dữ liệu đến điểm sử dụng, xác định ranh giới tin cậy, điều kiện khai thác và biện pháp bảo vệ. |
| **Code smell** | Dấu hiệu mã khó hiểu, khó thay đổi hoặc dễ phát sinh lỗi về sau. | Hàm quá phức tạp, logic trùng lặp, lớp có quá nhiều trách nhiệm. | Xem tác động bảo trì, tần suất thay đổi, mức độ khó kiểm thử và lợi ích của refactor. |
| **Security hotspot** | Vị trí nhạy cảm về bảo mật cần con người xem xét để xác định có lỗ hổng hay không. | Mã xử lý đường dẫn, mã hóa, xác thực, phân quyền hoặc dữ liệu đầu vào. | Kiểm tra cách dùng thực tế, cấu hình và biện pháp phòng vệ; kết luận rõ có rủi ro hay được bảo vệ phù hợp. |
| **Test failure** | Một test không đạt kết quả mong đợi trong lần chạy cụ thể. | Assertion sai, exception không mong muốn, kiểm thử tích hợp không kết nối được dịch vụ. | Phân biệt lỗi sản phẩm, lỗi test, dữ liệu test và sự cố môi trường; tái chạy có kiểm soát. |
| **CI / infrastructure failure** | Một bước pipeline không hoàn thành vì cấu hình hoặc hạ tầng. | Runner hết tài nguyên, dependency registry không truy cập được, token hết hạn. | Kiểm tra log, dịch vụ phụ thuộc, runner và cấu hình; không mặc định đây là lỗi mã nguồn. |

### Bug và vulnerability

Bug tập trung vào tính đúng đắn của hành vi. Một lỗi có thể làm sai kết quả tính toán, xử lý dữ liệu thiếu, gây crash hoặc không tuân thủ hợp đồng API. Mức độ ảnh hưởng phụ thuộc vào điều kiện kích hoạt và hậu quả đối với người dùng hoặc hệ thống.

Vulnerability tập trung vào khả năng một tác nhân hoặc điều kiện bên ngoài khai thác điểm yếu. Không phải mọi bug đều là lỗ hổng bảo mật; không phải vulnerability nào cũng biểu hiện thành lỗi trong các test thông thường. Khi xác minh, cần xem nguồn dữ liệu có đáng tin hay không, dữ liệu đi qua những bước biến đổi nào, điểm sử dụng có kiểm soát phù hợp không và ai có thể tác động đến luồng đó.

### Code smell và security hotspot

Code smell thường là vấn đề về khả năng bảo trì hoặc thiết kế. Nó có thể làm tăng xác suất phát sinh bug nhưng không nhất thiết là defect hiện tại. Một hàm dài có thể vẫn đúng và ổn định; refactor chỉ nên thực hiện khi lợi ích về hiểu, kiểm thử hoặc thay đổi lớn hơn chi phí và rủi ro.

Security hotspot là lời nhắc kiểm tra một vùng mã nhạy cảm. Công cụ chưa kết luận có vulnerability. Ví dụ, một hàm giải mã dữ liệu cần được xem xét, nhưng nếu dữ liệu luôn được xác thực và khóa được quản lý đúng, hotspot có thể được đánh giá là đã được bảo vệ. Kết luận phải dựa trên cách triển khai thực tế và bằng chứng, không chỉ dựa trên tên rule.

## Đọc thông tin của một finding

Khi mở một cảnh báo, hãy xem toàn bộ thông tin mà công cụ cung cấp thay vì chỉ đọc tiêu đề:

- **Rule ID và mô tả:** quy tắc nào được kích hoạt, mẫu vấn đề được tìm kiếm là gì và giới hạn của rule ra sao.
- **Vị trí:** repository, file, dòng và vùng mã liên quan. Dòng được đánh dấu có thể chỉ là nơi phát hiện, còn nguyên nhân nằm ở nơi khác.
- **Issue type:** bug, vulnerability, code smell, hotspot hoặc nhóm riêng của công cụ.
- **Severity:** mức độ nghiêm trọng theo hệ thống phân loại của công cụ.
- **Effort / remediation estimate:** ước lượng công sức sửa nếu công cụ cung cấp; đây là ước lượng, không phải cam kết thời gian.
- **Confidence hoặc evidence:** mức chắc chắn, đường đi dữ liệu, vị trí nguồn và đích, hoặc bằng chứng rule cung cấp.
- **Trạng thái và lịch sử:** phát hiện mới hay cũ, đã được xác nhận, sửa, chấp nhận hay đang chờ xem xét.
- **Phiên bản mã:** commit SHA và PR tương ứng để bảo đảm finding thuộc đúng snapshot.

Severity do công cụ gán là đầu vào hữu ích nhưng cần kiểm tra ngữ cảnh. Một cảnh báo ở thư viện nội bộ không được truy cập từ bên ngoài có thể có khả năng khai thác thấp hơn một cảnh báo tương tự ở endpoint công khai. Ngược lại, một lỗi nhỏ trong thành phần xác thực hoặc xử lý thanh toán có thể có tác động lớn.

## Severity khác với priority

Hai khái niệm thường bị nhầm lẫn:

- **Severity (mức độ nghiêm trọng):** hậu quả nếu vấn đề xảy ra hoặc bị khai thác. Nó thường phản ánh mức ảnh hưởng đến tính bí mật, toàn vẹn, sẵn sàng, dữ liệu hoặc hành vi sản phẩm.
- **Priority (mức ưu tiên):** thứ tự nhóm quyết định xử lý dựa trên rủi ro, thời điểm, phạm vi, cam kết phát hành và nguồn lực.

Một finding severity cao thường cần ưu tiên cao, nhưng priority vẫn cần xét bối cảnh. Ví dụ, lỗ hổng có khả năng khai thác từ Internet trong luồng xử lý dữ liệu nhạy cảm cần xử lý khẩn cấp. Một code smell severity thấp ở module ít thay đổi có thể được lên kế hoạch sau. Một finding severity trung bình nhưng nằm trong thay đổi sắp phát hành có thể được ưu tiên sửa ngay để tránh tạo thêm nợ kỹ thuật.

Nhóm có thể dùng ma trận đơn giản để hỗ trợ quyết định:

| Mức tác động | Khả năng / điều kiện kích hoạt | Hướng ưu tiên thường gặp |
|---|---|---|
| Rất cao | Có thể xảy ra trong luồng thực tế hoặc có đường khai thác rõ | Xử lý khẩn cấp, cân nhắc chặn hợp nhất/phát hành. |
| Cao | Điều kiện kích hoạt có thể đạt được, ảnh hưởng đáng kể | Ưu tiên trong PR hiện tại hoặc lập kế hoạch sửa gần nhất. |
| Trung bình | Có điều kiện hạn chế hoặc tác động cục bộ | Sửa trong phạm vi phù hợp, theo dõi và gắn người chịu trách nhiệm. |
| Thấp | Khả năng hoặc tác động nhỏ, chủ yếu ảnh hưởng bảo trì | Gom vào backlog hoặc xử lý khi thay đổi khu vực liên quan. |

Đây là hướng dẫn để thảo luận, không phải thang severity dùng chung cho mọi tổ chức. Nhóm cần xác định tiêu chí riêng cho sản phẩm và tuân thủ quy trình ứng phó sự cố, bảo mật hiện hành.

## Quy trình xác minh cảnh báo

Một quy trình triage tốt giúp biến cảnh báo thành quyết định có thể kiểm tra lại.

1. **Xác nhận đúng phiên bản:** kiểm tra project, branch, commit SHA, file và dòng. Nếu cảnh báo thuộc báo cáo cũ, chạy hoặc mở kết quả tương ứng với commit hiện tại.
2. **Hiểu rule:** đọc mô tả, điều kiện kích hoạt, ví dụ và loại vấn đề mà rule nhắm tới. Không chỉ dựa vào tiêu đề hoặc severity.
3. **Đọc ngữ cảnh:** xem các dòng lân cận, hàm gọi, dữ liệu đầu vào, cấu hình và các lớp bảo vệ trước/sau vị trí được báo.
4. **Kiểm tra khả năng xảy ra:** xác định điều kiện nào khiến đường mã được thực thi, ai kiểm soát dữ liệu và có nhánh nào ngăn vấn đề hay không.
5. **Tìm bằng chứng độc lập:** dùng test, log, truy vết luồng dữ liệu, tài liệu yêu cầu, Git history hoặc review của chuyên gia phù hợp.
6. **Đánh giá tác động và phạm vi:** xác định dữ liệu, người dùng, dịch vụ và môi trường có thể bị ảnh hưởng; xem finding nằm trong mã mới hay mã cũ.
7. **Ghi nhận kết luận:** xác nhận defect, xác định false positive, đánh dấu hotspot đã được xem xét, chấp nhận rủi ro có phê duyệt hoặc chuyển sang trạng thái chờ thêm bằng chứng.
8. **Xác nhận sau xử lý:** chạy lại test và phân tích trên commit mới; kiểm tra vấn đề đã được giải quyết và không tạo lỗi khác.

Không phải finding nào cũng cần tái hiện bằng test. Một lỗi có thể được chứng minh bằng phân tích luồng điều khiển hoặc hợp đồng; một lỗ hổng có thể được xác nhận qua luồng dữ liệu và ranh giới tin cậy. Ngược lại, một test không tái hiện được không tự chứng minh cảnh báo là false positive, đặc biệt khi điều kiện xảy ra hiếm hoặc phụ thuộc cấu hình.

## Phân biệt false positive, accepted risk và won't fix

Các trạng thái xử lý cần có ý nghĩa rõ ràng. Tên gọi cụ thể phụ thuộc công cụ, nhưng nên thống nhất cách dùng:

| Quyết định | Khi nào dùng | Bằng chứng hoặc phê duyệt cần có |
|---|---|---|
| **Confirmed / xác nhận** | Có bằng chứng finding phản ánh vấn đề thật. | Mô tả điều kiện xảy ra, tác động và cách xử lý. |
| **False positive / cảnh báo sai** | Rule báo vấn đề nhưng ngữ cảnh chứng minh điều kiện không thể xảy ra hoặc không áp dụng. | Lý do kỹ thuật cụ thể, vị trí kiểm tra và bằng chứng về biện pháp bảo vệ hoặc giới hạn luồng. |
| **Accepted risk / chấp nhận rủi ro** | Vấn đề có thật hoặc chưa thể loại bỏ nhưng tổ chức quyết định tạm chấp nhận. | Đánh giá rủi ro, phạm vi, người có thẩm quyền phê duyệt, biện pháp giảm thiểu và thời hạn xem xét. |
| **Won't fix / không sửa** | Nhóm có lý do chính đáng để không sửa finding, ví dụ mã sắp bị loại bỏ hoặc chi phí/rủi ro sửa lớn hơn lợi ích. | Lý do, người chịu trách nhiệm và đánh giá tác động; với rủi ro bảo mật cần tuân thủ chính sách ngoại lệ. |
| **Fixed / đã sửa** | Mã đã được thay đổi để giải quyết vấn đề. | Commit sửa, test hoặc phân tích xác nhận trên phiên bản mới. |
| **Deferred / hoãn** | Vấn đề đã được xác nhận nhưng được đưa sang thời điểm khác. | Ticket, owner, mức ưu tiên và mốc xem xét lại. |

False positive không đồng nghĩa với “không muốn sửa”. Nếu vấn đề là thật nhưng được chấp nhận vì lý do kinh doanh, cần ghi nhận accepted risk hoặc trạng thái tương đương. Dùng sai trạng thái sẽ làm méo báo cáo, che khuất rủi ro và khiến người xem sau không hiểu quyết định trước đó.

Khi chấp nhận rủi ro, ngoại lệ nên có phạm vi hẹp và có thể rà soát lại. Không tắt toàn bộ rule chỉ vì một finding cụ thể không áp dụng. Nếu rule tạo nhiều cảnh báo sai, người quản lý Quality Profile nên xem xét cấu hình hoặc cải thiện rule theo quy trình có kiểm soát.

## Ví dụ: cảnh báo null trong xử lý đơn hàng

Giả sử scanner đánh dấu dòng `order.getCustomer().getEmail()` vì có thể xảy ra null dereference. Trước khi kết luận, reviewer cần kiểm tra:

- `order` có thể null ở điểm gọi không?
- `getCustomer()` có thể trả về null theo hợp đồng dữ liệu không?
- Có validation nào chạy trước khi gọi hàm này không?
- Validation đó có được áp dụng cho mọi đường gọi hay chỉ một endpoint?
- Dữ liệu có thể được khôi phục từ database cũ hoặc message queue với trạng thái không đầy đủ không?

Nếu một đường gọi hợp lệ có thể cung cấp order không có customer, finding là bug tiềm ẩn có cơ sở. Nhóm có thể xác nhận hợp đồng nghiệp vụ mong đợi, thêm xử lý phù hợp và viết test cho trường hợp thiếu customer. Nếu mọi đường gọi đều được bảo vệ bởi validation bắt buộc, dữ liệu được ràng buộc bằng kiểu hoặc invariant đáng tin cậy, nhóm có thể đánh giá cảnh báo là false positive và ghi rõ bằng chứng.

Nếu scanner chỉ đánh dấu vị trí gọi mà nguyên nhân thực tế nằm ở nơi tạo `order`, không nên chỉ thêm toán tử kiểm tra null để làm biến mất cảnh báo. Cách sửa phải phản ánh hợp đồng nghiệp vụ: từ chối dữ liệu không hợp lệ, trả kết quả phù hợp hoặc xử lý trường hợp thiếu customer theo yêu cầu. Sau đó, test và phân tích lại xác nhận hành vi.

## Ví dụ: security hotspot trong truy vấn dữ liệu

Giả sử một hotspot xuất hiện tại câu lệnh truy vấn có sử dụng giá trị đầu vào. Reviewer cần xác định giá trị đó có thể bị người dùng kiểm soát hay không và cách truy vấn được tạo.

- Nếu đầu vào được nối trực tiếp vào chuỗi SQL, không có tham số hóa hoặc kiểm soát phù hợp, đây có thể là vulnerability cần sửa.
- Nếu câu lệnh dùng parameterized query, tham số được bind đúng và tên bảng/cột động được giới hạn bằng danh sách cho phép, hotspot có thể được đánh giá là đã được bảo vệ.
- Nếu chỉ một phần dữ liệu được làm sạch, cần kiểm tra mọi đường đi và mọi điểm sử dụng; việc gọi một hàm có tên `sanitize` không đủ chứng minh dữ liệu an toàn.

Kết luận nên ghi rõ nguồn dữ liệu, cách truyền tham số, các biện pháp bảo vệ và phạm vi đã kiểm tra. Nếu thiếu bằng chứng hoặc cần chuyên môn bảo mật, giữ trạng thái chờ xác minh và chuyển cho người có trách nhiệm. Không đánh dấu false positive chỉ vì test hiện tại chưa tái hiện được.

## Khi nào test failure là lỗi sản phẩm?

Test failure là bằng chứng một lần chạy test không đạt, nhưng nguyên nhân có thể thuộc nhiều nhóm:

- **Regression trong mã:** thay đổi làm hành vi không còn đáp ứng assertion hoặc hợp đồng. Đây thường là lỗi sản phẩm cần sửa.
- **Test sai hoặc lỗi thời:** assertion không còn đúng với yêu cầu đã thay đổi, fixture không hợp lệ hoặc test phụ thuộc chi tiết triển khai không được cam kết.
- **Flaky test:** test lúc đạt lúc trượt do race condition, thời gian, thứ tự chạy hoặc phụ thuộc không ổn định. Flaky test vẫn là vấn đề chất lượng kiểm thử và cần được điều tra.
- **Môi trường test:** dịch vụ, database, network, credential hoặc runner không sẵn sàng. Đây có thể là lỗi hạ tầng, không phải defect trong mã sản phẩm.
- **Dữ liệu test:** dữ liệu đầu vào không phản ánh điều kiện đã định hoặc bị dùng chung giữa các lần chạy.

Để phân loại, xem stack trace, log, lịch sử lần chạy, tính lặp lại và sự khác biệt giữa môi trường. Nếu test thất bại sau một thay đổi và có thể tái hiện với cùng commit, kiểm tra mã và assertion. Nếu chỉ thất bại khi dịch vụ ngoài gián đoạn, ghi nhận sự cố hạ tầng và chạy lại sau khi khôi phục. Không nên tự động retry vô hạn rồi coi pipeline xanh là bằng chứng lỗi đã biến mất.

## Phối hợp phân loại trong pull request và CI

Một PR có thể nhận nhiều loại phản hồi cùng lúc. Hãy phân loại từng phản hồi và giao cho đúng người:

| Phát hiện | Người thường chịu trách nhiệm chính | Kết quả cần có trước khi hợp nhất |
|---|---|---|
| Bug mới trong mã thay đổi | Người viết và reviewer | Mã sửa hoặc quyết định xử lý có căn cứ; test xác nhận hành vi. |
| Vulnerability | Người viết cùng chuyên gia bảo mật hoặc owner hệ thống | Biện pháp khắc phục và xác minh bảo mật theo quy trình. |
| Code smell | Người viết và reviewer | Refactor phù hợp, hoặc ticket có owner nếu được hoãn. |
| Security hotspot | Người có chuyên môn phù hợp cùng owner mã | Kết luận có bằng chứng về biện pháp bảo vệ hoặc lỗ hổng cần sửa. |
| Test failure | Người viết, owner test hoặc owner CI tùy nguyên nhân | Test đạt trên commit cuối; nguyên nhân flaky hoặc môi trường được ghi nhận và xử lý. |
| CI infrastructure failure | Người duy trì pipeline/hạ tầng | Pipeline đáng tin cậy và kết quả kiểm tra được chạy lại trên đúng commit. |

Quality Gate có thể chặn PR theo những điều kiện đã cấu hình, chẳng hạn không thêm bug hoặc vulnerability nghiêm trọng, coverage mã mới đạt ngưỡng hoặc duplication nằm trong giới hạn. Reviewer vẫn cần đọc các finding ngoài điều kiện gate và đánh giá ngữ cảnh. Gate đạt không chứng minh mọi cảnh báo đã được xem xét; gate trượt cũng không tự cho biết nguyên nhân là lỗi sản phẩm hay dữ liệu phân tích thiếu.

## Ghi nhận quyết định có thể kiểm tra lại

Một finding được xử lý tốt cần để lại dấu vết đủ cho người khác hiểu quyết định. Tùy công cụ, thông tin có thể nằm trong trạng thái issue, bình luận PR, ticket hoặc hệ thống quản lý rủi ro. Nên ghi nhận:

- Rule ID, loại finding, severity và vị trí trong mã.
- Repository, commit SHA và PR liên quan.
- Tình huống hoặc luồng dữ liệu đã kiểm tra.
- Bằng chứng xác nhận hoặc lý do cảnh báo không áp dụng.
- Tác động, khả năng xảy ra và phạm vi ảnh hưởng.
- Quyết định: sửa, false positive, accepted risk, deferred hoặc won't fix.
- Người phê duyệt ngoại lệ và thời điểm xem xét lại nếu có.
- Test hoặc lần phân tích dùng để xác nhận việc sửa.

Tránh ghi nhận chung chung như “đã kiểm tra”, “không ảnh hưởng” hoặc “scanner sai”. Hãy nêu điều kiện và bằng chứng cụ thể. Với finding bảo mật, không đưa dữ liệu nhạy cảm, token hoặc thông tin khai thác vào nơi công khai; dùng kênh và quyền truy cập phù hợp với chính sách của tổ chức.

## Cải thiện chất lượng phân loại theo thời gian

Nếu nhóm thường xuyên gặp cùng một loại cảnh báo sai, hãy phân tích nguyên nhân: rule có quá rộng, profile không phù hợp, mã thiếu invariant rõ ràng hay tài liệu hướng dẫn chưa đủ. Có thể điều chỉnh rule, bổ sung annotation hoặc cấu hình loại trừ có phạm vi hẹp, nhưng cần review thay đổi và theo dõi tác động đến độ bao phủ phát hiện.

Một số chỉ số có thể giúp đánh giá quy trình triage:

- Thời gian từ lúc finding xuất hiện đến khi được phân loại.
- Tỷ lệ finding được xác nhận, false positive và accepted risk theo rule hoặc nhóm.
- Số finding nghiêm trọng còn mở và tuổi của chúng.
- Tỷ lệ finding được sửa trong PR so với chuyển sang backlog.
- Số lỗi lọt qua CI hoặc review và được phát hiện sau khi hợp nhất.
- Tỷ lệ test failure do sản phẩm, test flaky và hạ tầng.

Không nên tối ưu bằng cách giảm số cảnh báo bằng mọi giá. Tỷ lệ false positive thấp là tốt, nhưng nếu nhóm loại trừ quá rộng, các vấn đề thật có thể biến mất khỏi báo cáo. Cần xem số liệu cùng các trường hợp thực tế, audit một số quyết định và kiểm tra xem những lỗ hổng hoặc bug quan trọng có được phát hiện đúng lúc hay không.

## Checklist phân loại một phát hiện

- [ ] Finding thuộc đúng repository, file, commit và PR.
- [ ] Đã đọc rule, loại vấn đề, severity và bằng chứng công cụ cung cấp.
- [ ] Đã kiểm tra ngữ cảnh, đường đi dữ liệu và các biện pháp bảo vệ liên quan.
- [ ] Đã phân biệt bug, vulnerability, code smell, security hotspot, test failure và lỗi hạ tầng.
- [ ] Đã đánh giá khả năng xảy ra, tác động và phạm vi ảnh hưởng.
- [ ] Đã phân biệt severity với priority.
- [ ] Quyết định false positive hoặc accepted risk có lý do và bằng chứng phù hợp.
- [ ] Ngoại lệ có người phê duyệt, phạm vi và thời điểm xem xét lại khi cần.
- [ ] Finding đã sửa được xác nhận bằng test hoặc phân tích trên commit mới.
- [ ] Kết luận được ghi lại để người khác có thể hiểu và kiểm tra lại.

Phân biệt cảnh báo tự động với lỗi đã xác nhận là bước quan trọng để biến kết quả scanner thành hành động có giá trị. Bug và vulnerability cần được xác minh theo hành vi và luồng dữ liệu; code smell cần được cân nhắc theo chi phí bảo trì; security hotspot cần người đánh giá kết luận; test failure và lỗi CI cần được truy nguyên đúng nguyên nhân. Khi nhóm dùng severity và priority đúng cách, ghi nhận ngoại lệ có trách nhiệm và xác nhận sửa trên commit mới, hoạt động kiểm tra liên tục sẽ tập trung vào rủi ro thực sự và cải thiện chất lượng mã theo bằng chứng.
