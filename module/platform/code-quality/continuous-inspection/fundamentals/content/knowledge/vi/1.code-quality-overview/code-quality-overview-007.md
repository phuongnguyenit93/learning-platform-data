# Những giới hạn của kết luận chất lượng dựa trên công cụ

## 1. Công cụ cung cấp bằng chứng, không đưa ra phán quyết tuyệt đối

Trong quy trình kiểm tra chất lượng mã liên tục, các công cụ được tích hợp vào commit, pull request (PR) và CI giúp nhóm phát hiện vấn đề sớm, áp dụng quy tắc nhất quán và theo dõi xu hướng. Một cấu hình thường gồm **rule** (quy tắc kiểm tra), **quality profile** (tập quy tắc được bật cho một ngôn ngữ hoặc phạm vi mã), **quality gate** (điều kiện để đánh giá kết quả) và các chỉ số như **coverage**, **duplication** và **complexity**.

Các thành phần này rất hữu ích, nhưng kết quả của chúng chỉ phản ánh những gì công cụ đã được cấu hình để quan sát trên phần mã và dữ liệu mà nó thực sự phân tích. Công cụ có thể báo một quy tắc bị vi phạm, một ngưỡng không đạt hoặc một xu hướng thay đổi. Từ đó, nhóm cần diễn giải bằng kiến thức về hệ thống, yêu cầu nghiệp vụ và bối cảnh triển khai.

Vì vậy, cần phân biệt ba mức độ:

1. **Quan sát:** công cụ đã đo hoặc phát hiện điều gì, trên phạm vi nào và với cấu hình nào?
2. **Diễn giải:** tín hiệu đó có ý nghĩa gì trong ngữ cảnh của mã, luồng xử lý và yêu cầu sản phẩm?
3. **Quyết định:** nhóm sẽ sửa, kiểm tra thêm, chấp nhận rủi ro hay điều chỉnh quy tắc như thế nào?

Ví dụ, thông báo “quality gate không đạt” chứng minh rằng ít nhất một điều kiện đã cấu hình không được đáp ứng trong lần phân tích đó. Nó không tự chứng minh toàn bộ thay đổi là kém chất lượng, cũng không cho biết mọi lỗi tiềm ẩn đã được tìm thấy. Ngược lại, “quality gate đạt” chỉ cho biết các điều kiện được kiểm tra đã đạt; nó không chứng minh mã không có lỗi.

## 2. Phạm vi quan sát của công cụ luôn có giới hạn

### 2.1. Phân tích mã không đồng nghĩa với hiểu toàn bộ hành vi của hệ thống

Công cụ phân tích tĩnh thường kiểm tra cấu trúc mã, luồng điều khiển, kiểu dữ liệu, cách sử dụng API và những mẫu có khả năng gây lỗi. Đây là cách hiệu quả để phát hiện nhiều vấn đề mà không cần chạy ứng dụng. Tuy nhiên, một phần quan trọng của hành vi chỉ xuất hiện khi chương trình thực thi.

Chẳng hạn, phân tích tĩnh có thể phát hiện một nhánh điều kiện không được xử lý hoặc một lời gọi API có cách sử dụng đáng ngờ. Nhưng để kết luận một giao dịch có thể bị ghi trùng khi hai yêu cầu chạy đồng thời, nhóm có thể cần xem xét lịch thực thi, transaction, khóa, cấu hình hạ tầng và hành vi của cơ sở dữ liệu. Tương tự, lỗi phụ thuộc vào dữ liệu thực tế, quyền người dùng, cấu hình môi trường hoặc phản hồi của dịch vụ bên ngoài có thể nằm ngoài khả năng quan sát của một lần quét mã.

Các công cụ cũng có thể gặp khó khăn với reflection, dynamic dispatch, mã sinh tự động, framework có quy ước đặc biệt hoặc những luồng xử lý được quyết định ở thời điểm chạy. Mức độ hỗ trợ phụ thuộc ngôn ngữ, phiên bản bộ phân tích, cấu hình build và dữ liệu phụ trợ mà công cụ nhận được.

Do đó, kết quả phân tích tĩnh nên được kết hợp với kiểm thử, code review và bằng chứng từ môi trường chạy. Không nên dùng một lần quét mã để khẳng định hệ thống chắc chắn đúng, an toàn, ổn định hoặc đáp ứng mọi yêu cầu nghiệp vụ.

### 2.2. Công cụ chỉ kiểm tra những gì nằm trong phạm vi phân tích

Một báo cáo có thể bỏ sót mã nguồn nếu cấu hình loại trừ nhầm thư mục, file, module hoặc loại tệp. Mã sinh tự động, mã bên thứ ba, file cấu hình, script triển khai và truy vấn cơ sở dữ liệu cũng có thể không nằm trong phạm vi được phân tích. Việc loại trừ đôi khi hợp lý để giảm nhiễu, nhưng mỗi ngoại lệ làm thay đổi ý nghĩa của báo cáo.

Trước khi dựa vào kết quả, cần xác minh:

- Đúng repository, branch, commit và tập file cần kiểm tra đã được phân tích.
- Các thư mục quan trọng không bị loại trừ ngoài chủ đích.
- Công cụ nhận được thông tin build, dependency và cấu hình cần thiết cho phân tích.
- Báo cáo coverage hoặc kết quả kiểm thử thuộc đúng commit và lần chạy hiện tại.
- Các module, ngôn ngữ và loại tệp quan trọng có được công cụ hỗ trợ hay không.

Nếu một báo cáo thiếu dữ liệu, kết luận phù hợp là “chưa đủ dữ liệu để đánh giá phạm vi này”, không phải “không phát hiện vấn đề nên mã đạt chất lượng”.

## 3. Rule và quality profile phản ánh lựa chọn của nhóm

Rule mã hóa một mẫu hành vi mà nhóm muốn phát hiện hoặc một quy ước mà nhóm muốn duy trì. Quality profile xác định những rule nào được bật, cách phân loại và đôi khi cả mức độ nghiêm trọng. Chúng giúp chuẩn hóa kiểm tra giữa các thành viên, nhưng bản thân chúng vẫn là một mô hình gần đúng về chất lượng.

### 3.1. Rule có thể tạo cảnh báo sai hoặc bỏ sót vấn đề

- **False positive (cảnh báo sai):** công cụ báo một vấn đề nhưng khi xét đúng ngữ cảnh, mã không có lỗi hoặc mẫu đó được dùng có chủ đích và an toàn.
- **False negative (bỏ sót):** mã có vấn đề nhưng không có rule phù hợp, rule không được kích hoạt hoặc công cụ không suy luận được luồng dữ liệu liên quan.

Ví dụ, một rule có thể cảnh báo khi phương thức có nhiều nhánh điều kiện. Nhưng các nhánh đó có thể biểu diễn những quy tắc nghiệp vụ độc lập và dễ hiểu. Ở chiều ngược lại, một phương thức ngắn vẫn có thể chứa lỗi nghiêm trọng do kiểm tra quyền không đầy đủ hoặc xử lý sai một giá trị biên.

Không nên đánh giá chất lượng rule chỉ bằng số cảnh báo. Nhóm cần xem cảnh báo có dẫn đến lỗi thực tế hay không, mức độ hữu ích, số trường hợp cảnh báo sai và những loại vấn đề thường bị bỏ sót. Rule quá lỏng làm giảm khả năng phát hiện; rule quá chặt hoặc không phù hợp với kiến trúc có thể tạo nhiều nhiễu và khiến nhóm mất niềm tin vào báo cáo.

### 3.2. Mức độ nghiêm trọng không tự động bằng mức độ rủi ro thực tế

Severity trong công cụ là cách phân loại theo quy tắc hoặc cấu hình. Nó giúp sắp xếp việc xử lý, nhưng rủi ro thực tế còn phụ thuộc vào khả năng kích hoạt, tác động, mức độ phơi nhiễm và biện pháp kiểm soát hiện có.

Một cảnh báo có severity cao trong đoạn mã nội bộ không thể truy cập từ bên ngoài có thể có rủi ro thấp hơn dự kiến. Ngược lại, một cảnh báo mức trung bình trong luồng xác thực hoặc xử lý dữ liệu nhạy cảm có thể cần ưu tiên cao. Nhóm nên xem xét ít nhất:

- Thành phần bị ảnh hưởng và vai trò của nó trong hệ thống.
- Điều kiện để vấn đề xảy ra và khả năng người dùng hoặc hệ thống bên ngoài kích hoạt.
- Phạm vi dữ liệu, quyền và dịch vụ có thể bị ảnh hưởng.
- Khả năng phát hiện, khôi phục và giảm thiểu hậu quả.
- Bằng chứng bổ sung từ kiểm thử, log, giám sát và đánh giá bảo mật.

Nếu nhóm điều chỉnh severity hoặc đánh dấu một cảnh báo là false positive, quyết định nên có lý do và người chịu trách nhiệm. Với rủi ro được chấp nhận, nên ghi rõ phạm vi, biện pháp giảm thiểu và thời điểm xem xét lại.

### 3.3. Quality profile cần được duy trì theo sự thay đổi của hệ thống

Một profile phù hợp với dự án ở giai đoạn đầu có thể không còn phù hợp khi ngôn ngữ, framework, kiến trúc hoặc tiêu chuẩn nội bộ thay đổi. Nâng phiên bản bộ phân tích có thể bổ sung rule, thay đổi cách tính hoặc làm thay đổi kết quả. Hai báo cáo chỉ nên được so sánh trực tiếp khi nhóm hiểu rõ các khác biệt về phiên bản, profile và cấu hình.

Nhóm nên quản lý thay đổi profile như một phần của quy trình kỹ thuật: giải thích mục tiêu của rule mới, đánh giá ảnh hưởng trên mã hiện tại, xử lý cảnh báo phát sinh và thông báo cách áp dụng. Tránh bật hàng loạt rule mà không xem xét khối lượng cảnh báo và khả năng xử lý của nhóm.

## 4. Các chỉ số chất lượng chỉ đo một phần của vấn đề

Chỉ số giúp biến một số thuộc tính khó quan sát thành tín hiệu có thể theo dõi. Tuy nhiên, mỗi chỉ số có định nghĩa và điểm mù riêng. Không nên dùng một con số đơn lẻ để đại diện cho toàn bộ chất lượng mã.

### 4.1. Coverage đo mức thực thi, không đo chất lượng kiểm thử

Coverage cho biết phần mã được thực thi trong một lần hoặc một tập lần chạy kiểm thử. Tùy công cụ, báo cáo có thể gồm line coverage, statement coverage, branch coverage hoặc các dạng đo khác. Các loại coverage này không hoàn toàn tương đương.

Một dòng lệnh được chạy không có nghĩa là kết quả của nó đã được kiểm tra đúng. Ví dụ, bài kiểm thử có thể gọi hàm tính phí và chạy qua nhánh giảm giá, nhưng không có assertion xác minh số tiền cuối cùng. Coverage vẫn tăng dù bài kiểm thử chưa bảo vệ được hành vi mong đợi.

Coverage cao cũng không đảm bảo đã kiểm tra:

- Giá trị biên, dữ liệu không hợp lệ và các trường hợp lỗi.
- Tương tác giữa nhiều thành phần hoặc dịch vụ bên ngoài.
- Hành vi đồng thời, timeout, retry và phục hồi sau sự cố.
- Các yêu cầu nghiệp vụ quan trọng và điều kiện bảo mật.

Ngược lại, một đoạn mã ít được thực thi có thể là mã khởi tạo, adapter mỏng hoặc nhánh dự phòng hiếm gặp; mức độ rủi ro của nó cần được đánh giá theo vai trò. Khi xem coverage, hãy hỏi mã nào chưa được chạy, vì sao chưa được chạy và kiểm thử hiện tại xác minh điều gì. Kết hợp coverage với chất lượng assertion, thiết kế test case, mutation testing nếu phù hợp và kiểm thử ở nhiều cấp độ.

### 4.2. Duplication đo sự giống nhau theo cách công cụ định nghĩa

Chỉ số duplication thường phát hiện những đoạn mã có cấu trúc hoặc token tương tự. Nó giúp nhận ra logic bị sao chép, vốn có thể khiến một thay đổi phải được thực hiện ở nhiều nơi. Tuy vậy, không phải mọi đoạn mã giống nhau đều nên trừu tượng hóa thành một hàm hoặc module dùng chung.

Các đoạn mã lặp lại có thể là cấu trúc sinh tự động, khai báo theo khuôn mẫu hoặc phần triển khai độc lập có lý do nghiệp vụ. Ngược lại, hai đoạn mã khác cú pháp vẫn có thể lặp lại cùng một quy tắc nghiệp vụ và cần được xem xét thống nhất. Kết quả cũng phụ thuộc cách công cụ chuẩn hóa token, số dòng tối thiểu, loại file và phạm vi loại trừ.

Trước khi refactor để giảm duplication, cần cân nhắc liệu hai đoạn mã có cùng ý nghĩa và có khả năng thay đổi cùng nhau hay không. Gom những phần chỉ giống hình thức nhưng khác lý do thay đổi có thể tạo abstraction khó hiểu, tăng coupling và làm cho thay đổi sau này phức tạp hơn.

### 4.3. Complexity là tín hiệu cần xem xét, không phải thước đo trực tiếp khả năng bảo trì

Cyclomatic complexity thường phản ánh số đường đi độc lập dựa trên cấu trúc điều khiển; cognitive complexity cố gắng phản ánh mức độ khó theo dõi của luồng logic. Các công cụ có thể sử dụng định nghĩa và ngưỡng khác nhau.

Complexity cao có thể báo hiệu nhiều nhánh cần kiểm thử hoặc một phương thức đang đảm nhiệm quá nhiều trường hợp. Nhưng chỉ số thấp không đảm bảo mã dễ hiểu. Một phương thức ngắn có thể gọi qua nhiều lớp, phụ thuộc trạng thái ẩn hoặc dùng tên không rõ nghĩa. Một phương thức có nhiều nhánh vẫn có thể dễ đọc nếu mỗi nhánh biểu diễn một quy tắc rõ ràng và được đặt tên tốt.

Khi complexity vượt ngưỡng, hãy kiểm tra mục đích của từng nhánh, mức độ lồng nhau, sự kết hợp trách nhiệm và khả năng kiểm thử. Chỉ tách hàm hoặc thêm abstraction khi việc đó làm rõ ý nghĩa, giảm phụ thuộc hoặc giúp kiểm tra hành vi. Không nên tối ưu con số bằng cách chia nhỏ mã một cách máy móc.

### 4.4. Không có một chỉ số tổng hợp nào thay thế được đánh giá theo ngữ cảnh

Các chỉ số như technical debt, maintainability rating, bug count hoặc vulnerability count có thể giúp theo dõi xu hướng. Tuy nhiên, chúng phụ thuộc mô hình ước lượng, bộ rule, dữ liệu đầu vào và cách nhóm cấu hình. Hai dự án khác nhau không nhất thiết có thể so sánh trực tiếp chỉ vì cùng tên chỉ số.

Chất lượng còn bao gồm tính đúng đắn theo nghiệp vụ, khả năng thay đổi, độ tin cậy, bảo mật, hiệu năng, khả năng quan sát, khả năng vận hành và trải nghiệm người dùng. Một số thuộc tính cần được đánh giá bằng kiến trúc, kiểm thử, vận hành hoặc phản hồi người dùng, thay vì chỉ bằng phân tích mã.

| Tín hiệu từ công cụ | Có thể kết luận | Không thể tự kết luận |
|---|---|---|
| Coverage tăng | Nhiều phần mã hơn đã được thực thi theo loại coverage đang đo | Bộ kiểm thử đã xác minh đúng mọi hành vi |
| Duplication giảm | Ít đoạn mã trùng theo cách đo của công cụ hơn | Thiết kế đã tốt hơn hoặc abstraction mới phù hợp |
| Complexity giảm | Chỉ số complexity được đo đã giảm | Mã chắc chắn dễ hiểu, dễ bảo trì hơn |
| Số bug được báo giảm | Công cụ phát hiện ít vấn đề thuộc tập rule hiện tại hơn | Số lỗi thực tế trong sản phẩm đã giảm tương ứng |
| Quality gate đạt | Các điều kiện gate được cấu hình đã đạt trên dữ liệu phân tích | Thay đổi không có lỗi hoặc không có rủi ro |

## 5. Chất lượng của kết quả phụ thuộc dữ liệu và cách chạy phân tích

Ngay cả khi rule và chỉ số được chọn hợp lý, báo cáo vẫn có thể sai lệch nếu đầu vào không đầy đủ hoặc không nhất quán. Một số nguyên nhân thường gặp là:

- **Sai phạm vi phiên bản:** CI phân tích commit khác với commit được review hoặc merge.
- **Thiếu dữ liệu build:** dependency, symbol hoặc thông tin kiểu không được tải đầy đủ, khiến phân tích mất độ chính xác.
- **Báo cáo test cũ hoặc thiếu:** coverage được nhập từ lần chạy trước, sai đường dẫn hoặc chỉ gồm một phần module.
- **Cấu hình loại trừ thay đổi:** số liệu tăng hoặc giảm vì phạm vi đo thay đổi, không phải vì mã thay đổi.
- **Khác phiên bản công cụ hoặc profile:** rule, cách tính và ngưỡng có thể đã thay đổi giữa hai lần đo.
- **Khác điều kiện CI:** cache, biến môi trường, lệnh build hoặc bước kiểm thử không giống nhau.
- **Phân tích PR không đầy đủ:** nhánh đích, merge base hoặc định nghĩa “new code” không đúng với thay đổi đang xem xét.

Khi số liệu bất thường, hãy kiểm tra tính toàn vẹn của lần phân tích trước khi giải thích xu hướng. Báo cáo nên ghi nhận commit, branch, phiên bản công cụ, profile, cấu hình gate và thời điểm chạy. Khi so sánh theo thời gian, giữ các điều kiện đo ổn định hoặc ghi rõ thay đổi để người đọc không nhầm biến động do công cụ với cải thiện trong mã.

## 6. Quality gate là chính sách kiểm soát, không phải chứng nhận chất lượng

Quality gate chuyển một số mục tiêu của nhóm thành điều kiện có thể tự động kiểm tra. Ví dụ, nhóm có thể yêu cầu không có cảnh báo blocker mới, coverage trên mã mới đạt một ngưỡng hoặc duplication không vượt mức đã chọn.

Gate có hai giá trị lớn: tạo phản hồi nhất quán ngay trong PR và giúp nhóm duy trì một mức tối thiểu theo thời gian. Nhưng kết quả của gate chỉ có ý nghĩa trong phạm vi các điều kiện được cấu hình. Nếu gate không kiểm tra hiệu năng, khả năng phục hồi hoặc tính đúng đắn nghiệp vụ, trạng thái “passed” không cung cấp bằng chứng về các thuộc tính đó.

Ngưỡng gate cũng là quyết định quản trị. Ngưỡng quá thấp có thể không tạo được động lực cải thiện; ngưỡng quá cao ngay từ đầu có thể chặn thay đổi hợp lệ và khuyến khích hành vi đối phó chỉ số. Khi đặt hoặc điều chỉnh gate, nhóm nên:

1. Xác định rủi ro hoặc hành vi muốn kiểm soát.
2. Chọn chỉ số có liên hệ rõ với mục tiêu đó.
3. Xác định phạm vi đo, đặc biệt là mã mới và mã hiện hữu.
4. Đặt ngưỡng có thể giải thích và có khả năng đạt được.
5. Theo dõi cảnh báo sai, thời gian xử lý và tác động đến luồng PR.
6. Rà soát gate khi kiến trúc, tiêu chuẩn hoặc rủi ro của hệ thống thay đổi.

Một gate không đạt cần dẫn đến điều tra có mục tiêu. Nếu dữ liệu bị thiếu hoặc sai, sửa pipeline trước khi đánh giá mã. Nếu có vi phạm thực sự, xác định tác động và cách sửa. Nếu rule không phù hợp, điều chỉnh có kiểm soát và ghi lại lý do. Không nên bỏ qua gate thường xuyên hoặc hạ ngưỡng chỉ để làm cho pipeline xanh trở lại.

## 7. Ưu tiên kiểm tra mã mới nhưng vẫn quản lý nợ chất lượng cũ

Nhiều nhóm áp dụng quality gate cho **new code** để ngăn vấn đề mới tăng thêm trong khi từng bước cải thiện phần mã cũ. Cách làm này giảm nguy cơ một kho mã lâu năm với nhiều cảnh báo lịch sử khiến mọi PR đều bị chặn.

Tuy nhiên, kết luận về mã mới chỉ đáng tin khi baseline được xác định đúng. Cần thống nhất định nghĩa new code, nhánh đích, mốc thời gian hoặc commit tham chiếu. Nếu baseline bị dịch chuyển ngoài dự kiến, một cảnh báo cũ có thể bị tính thành mới hoặc vấn đề mới có thể không được đưa vào phạm vi gate.

Chỉ tập trung vào mã mới cũng có giới hạn: thay đổi nhỏ có thể làm lộ lỗi trong một module cũ, hoặc sửa một dòng có thể tác động đến luồng rộng hơn. Vì vậy, nhóm nên kết hợp kiểm tra phần thay đổi với kiểm thử hồi quy và đánh giá những thành phần bị ảnh hưởng. Đồng thời, cần có kế hoạch xử lý nợ chất lượng cũ dựa trên rủi ro, tần suất thay đổi và chi phí bảo trì, thay vì để các cảnh báo lịch sử tồn tại vô thời hạn.

## 8. Kết hợp nhiều nguồn bằng chứng trước khi đưa ra quyết định

Một kết luận đáng tin cậy thường được hình thành từ nhiều nguồn có khả năng bù đắp điểm mù của nhau:

| Nguồn bằng chứng | Câu hỏi nó giúp trả lời |
|---|---|
| Phân tích tĩnh và rule | Có mẫu mã đáng ngờ hoặc vi phạm quy ước nào không? |
| Unit và integration test | Các hành vi và tương tác đã chọn có hoạt động như mong đợi không? |
| End-to-end và kiểm thử hồi quy | Luồng quan trọng của người dùng có còn hoạt động không? |
| Code review | Thiết kế, tên gọi, abstraction và lựa chọn triển khai có hợp lý không? |
| Log, metrics và tracing | Hệ thống biểu hiện thế nào trong môi trường thực tế? |
| Incident và phản hồi người dùng | Vấn đề nào đã xảy ra và tác động thực tế là gì? |
| Đánh giá kiến trúc, bảo mật và nghiệp vụ | Các rủi ro hoặc yêu cầu chuyên biệt đã được xem xét chưa? |

Không phải PR nào cũng cần mọi loại kiểm tra ở cùng mức độ. Mức bằng chứng nên tương xứng với tác động của thay đổi. Một chỉnh sửa giao diện nhỏ có thể cần bộ kiểm thử giao diện phù hợp; thay đổi xác thực, thanh toán hoặc xử lý dữ liệu quan trọng cần đánh giá sâu hơn về quyền, tính nhất quán và khả năng phục hồi.

Có thể áp dụng trình tự sau khi xem một kết quả phân tích:

```mermaid
flowchart TD
    A[Nhận kết quả phân tích] --> B{Dữ liệu và phạm vi có đầy đủ?}
    B -- Không --> C[Kiểm tra pipeline, cấu hình và báo cáo]
    C --> A
    B -- Có --> D[Đọc rule, vị trí và ngữ cảnh mã]
    D --> E{Có vấn đề thực tế?}
    E -- Chưa rõ --> F[Bổ sung test, review hoặc bằng chứng runtime]
    F --> D
    E -- Có --> G[Đánh giá tác động và ưu tiên]
    E -- Không --> H[Ghi nhận false positive hoặc ngoại lệ có lý do]
    G --> I[Sửa, kiểm thử và phân tích lại]
    H --> J[Rà soát cấu hình nếu cần]
    I --> K[Theo dõi kết quả trên cùng phạm vi đo]
    J --> K
```

Khi phân loại một cảnh báo, nhóm có thể dùng các trạng thái làm việc sau:

- **Đã xác nhận:** có bằng chứng cho thấy vấn đề tồn tại; tạo công việc sửa với mức ưu tiên phù hợp.
- **Cần điều tra:** chưa đủ ngữ cảnh để xác định; chỉ rõ bằng chứng cần bổ sung và người phụ trách.
- **False positive:** rule không phản ánh đúng trường hợp này; ghi lý do và phạm vi ngoại lệ nếu cần.
- **Chấp nhận rủi ro:** vấn đề được hiểu rõ nhưng tạm thời chưa sửa; ghi người phê duyệt, biện pháp giảm thiểu và thời điểm xem xét lại.
- **Lỗi dữ liệu hoặc cấu hình:** kết quả phân tích không đáng tin vì pipeline, báo cáo hoặc phạm vi đầu vào có vấn đề; sửa nguyên nhân rồi chạy lại.

Các trạng thái này giúp phân biệt vấn đề trong mã với vấn đề trong cách đo. Việc đóng một cảnh báo cần để lại lý do đủ rõ để người khác có thể hiểu và xem xét lại quyết định.

## 9. Diễn đạt kết luận đúng với mức độ bằng chứng

Ngôn ngữ trong báo cáo ảnh hưởng đến cách người đọc hiểu kết quả. Hãy nêu rõ điều công cụ quan sát được, phạm vi và giới hạn của kết luận.

| Cách diễn đạt thiếu chính xác | Cách diễn đạt có căn cứ hơn |
|---|---|
| “Mã đã sạch lỗi.” | “Lần phân tích trên commit này không phát hiện vi phạm thuộc các rule đang bật.” |
| “Test đạt 90% nên chức năng đúng.” | “Line coverage đạt 90%; cần xem thêm assertion, nhánh chưa chạy và các luồng nghiệp vụ quan trọng.” |
| “Duplication giảm nên thiết kế tốt hơn.” | “Tỷ lệ duplication theo bộ đo hiện tại đã giảm; cần review abstraction mới và khả năng thay đổi cùng nhau.” |
| “Complexity thấp nên dễ bảo trì.” | “Chỉ số complexity nằm dưới ngưỡng; khả năng đọc hiểu và mức độ phụ thuộc vẫn cần được review.” |
| “Quality gate đạt nên có thể merge an toàn.” | “Các điều kiện quality gate đã đạt; quyết định merge còn phụ thuộc review, kiểm thử và các yêu cầu phát hành khác.” |

Một kết luận tốt nên trả lời được: công cụ nào đã chạy, trên commit và phạm vi nào, dùng profile và gate nào, phát hiện gì, dữ liệu nào còn thiếu, nhóm đã xác minh ra sao và quyết định tiếp theo là gì. Cách ghi này giúp người review phân biệt sự kiện đã đo với nhận định của nhóm.

## 10. Ví dụ: xử lý một PR có coverage thấp và complexity cao

Giả sử một PR bổ sung quy tắc tính phí. CI báo coverage trên mã mới thấp hơn ngưỡng của gate và một phương thức vượt ngưỡng complexity.

Không nên kết luận ngay rằng toàn bộ PR kém chất lượng. Nhóm có thể xử lý theo các bước:

1. **Xác minh đầu vào:** kiểm tra báo cáo coverage có thuộc đúng commit, có bao gồm module tính phí và có chạy đủ test liên quan không.
2. **Tìm phần chưa được kiểm tra:** xác định các nhánh chưa chạy, chẳng hạn khách hàng không đủ điều kiện giảm giá, giá trị biên hoặc lỗi từ dịch vụ thuế.
3. **Đánh giá test:** kiểm tra assertion có xác minh tổng tiền, thuế và làm tròn hay chỉ gọi hàm để tăng coverage.
4. **Đọc cảnh báo complexity:** xác định các nhánh tương ứng với quy tắc nghiệp vụ nào; xem có thể đặt tên hoặc tách phần tính toán để làm rõ ý nghĩa không.
5. **Đối chiếu yêu cầu:** hỏi chủ sản phẩm hoặc người hiểu nghiệp vụ về thứ tự áp dụng giảm giá, thuế và phí; bổ sung test cho các trường hợp đã xác nhận.
6. **Chạy lại trên cùng phạm vi:** kiểm tra gate và chỉ số sau thay đổi, đồng thời review để bảo đảm refactor không làm thay đổi hành vi.

Kết quả cuối cùng có thể là bổ sung test, đơn giản hóa phương thức, giữ nguyên một số nhánh có chủ đích hoặc điều chỉnh rule nếu rule không phù hợp. Quyết định nào cũng cần dựa trên bằng chứng và được ghi nhận. Mục tiêu là giảm rủi ro và làm mã dễ thay đổi hơn, không phải chỉ làm cho bảng số liệu đẹp hơn.

## 11. Thói quen giúp sử dụng công cụ có trách nhiệm

- Đọc mô tả rule và vị trí cảnh báo trước khi quyết định sửa hoặc bỏ qua.
- Kiểm tra commit, branch, phạm vi file, phiên bản công cụ và độ mới của báo cáo.
- Xem coverage cùng assertion và trường hợp kiểm thử, không dùng coverage làm mục tiêu duy nhất.
- Review duplication và complexity trong ngữ cảnh thiết kế, không refactor chỉ để giảm số.
- Theo dõi chất lượng mã mới, đồng thời lập kế hoạch xử lý nợ chất lượng cũ theo rủi ro.
- Ghi lý do cho false positive, ngoại lệ và rủi ro được chấp nhận; định kỳ xem lại chúng.
- Kết hợp phân tích tự động với code review, kiểm thử và dữ liệu vận hành phù hợp với mức độ ảnh hưởng.
- So sánh xu hướng trên cùng định nghĩa và điều kiện đo; ghi rõ khi cấu hình hoặc công cụ thay đổi.
- Dùng quality gate như một điểm kiểm soát có thể giải thích, và cải tiến gate khi bằng chứng cho thấy nó không còn phù hợp.

Trong hoạt động kiểm tra chất lượng mã liên tục, công cụ tạo ra phản hồi nhanh và có thể lặp lại ở mỗi commit, PR và lần chạy CI. Giá trị của chúng đến từ việc cung cấp bằng chứng nhất quán để nhóm điều tra, ưu tiên và cải tiến. Chất lượng của kết luận cuối cùng vẫn phụ thuộc vào phạm vi đo, độ tin cậy của dữ liệu, cách diễn giải và hiểu biết của con người về hệ thống.
