# Kết hợp bằng chứng tĩnh với bằng chứng thực thi

## Mục tiêu học tập

Một lần chạy chương trình cho thấy phần mềm đã hành xử như thế nào trong điều kiện cụ thể. Việc xem xét yêu cầu, thiết kế, mã nguồn hoặc cấu hình có thể phát hiện vấn đề ngay cả trước khi chương trình được chạy. Hai loại hoạt động này tạo ra những bằng chứng khác nhau. Nếu chỉ dựa vào kết quả chạy, nhóm có thể bỏ sót mâu thuẫn trong yêu cầu, lỗ hổng trong thiết kế hoặc đường đi chưa được thực thi. Nếu chỉ xem xét tài liệu và mã nguồn, nhóm chưa biết phần mềm thực sự vận hành ra sao trong môi trường và dữ liệu cụ thể.

Sau bài học, người học có thể:

- Phân biệt kiểm thử tĩnh và kiểm thử động, đồng thời giải thích loại bằng chứng mà mỗi cách tiếp cận tạo ra.
- Nhận diện bằng chứng từ review yêu cầu, thiết kế, mã nguồn, cấu hình và từ kết quả thực thi phần mềm.
- Kết hợp phát hiện tĩnh với ca kiểm thử động để xác minh rủi ro, điều tra lỗi và kiểm tra bản sửa.
- Xây dựng mối liên kết từ yêu cầu đến review finding, test condition, test case, kết quả chạy và defect.
- Đánh giá giới hạn của từng loại bằng chứng, tránh suy luận quá mức từ một cảnh báo hoặc một lần chạy thành công.
- Chọn phạm vi kết hợp kiểm thử tĩnh và động theo rủi ro, cấp độ kiểm thử và vòng đời phát triển.

## 1. Vì sao cần kết hợp hai loại bằng chứng?

Hãy xét quy tắc tính phí giao hàng: đơn hàng có giá trị từ 500.000 VND trở lên được miễn phí giao hàng; đơn dưới ngưỡng phải trả 30.000 VND. Nhóm có thể đọc yêu cầu và mã nguồn để xem điều kiện so sánh có đúng với quy tắc hay không. Nhóm cũng có thể chạy hàm với các giá trị 499.999, 500.000 và 500.001 VND để quan sát kết quả.

Hai hoạt động trả lời hai câu hỏi khác nhau:

- **Bằng chứng tĩnh:** yêu cầu, thiết kế hoặc mã nguồn có dấu hiệu mơ hồ, thiếu điều kiện, mâu thuẫn hoặc vi phạm quy tắc nào không?
- **Bằng chứng thực thi:** khi phần mềm chạy với đầu vào và môi trường đã chọn, hành vi thực tế có đáp ứng kỳ vọng không?

Nếu review mã phát hiện toán tử so sánh có thể sai, đó là một phát hiện đáng điều tra. Nếu chạy tại đúng ngưỡng và nhận phí 30.000 VND trong khi kỳ vọng là 0 VND, đó là bằng chứng động về một failure. Khi kết hợp, nhóm có thể liên kết hành vi sai với đoạn mã đáng nghi, sửa đúng nguyên nhân và chạy lại để xác minh.

Kết hợp không có nghĩa là mọi tài liệu đều phải review và mọi dòng mã đều phải chạy test. Nhóm chọn cách kiểm tra dựa trên mục tiêu, rủi ro, chi phí và loại bằng chứng cần có. Một yêu cầu có thể được review trước khi mã tồn tại; một bản build có thể cần kiểm thử động sau khi môi trường sẵn sàng; một phát hiện từ vận hành có thể yêu cầu cả phân tích log, review thay đổi và tái hiện có kiểm soát.

## 2. Phân biệt kiểm thử tĩnh và kiểm thử động

### 2.1. Kiểm thử tĩnh (static testing)

**Kiểm thử tĩnh** đánh giá một sản phẩm công việc mà không thực thi chính sản phẩm đó. Đối tượng có thể là yêu cầu, tiêu chí chấp nhận, thiết kế, sơ đồ, mã nguồn, cấu hình, script kiểm thử hoặc tài liệu hướng dẫn.

Các cách làm phổ biến:

- Review yêu cầu để tìm chỗ mơ hồ, thiếu, mâu thuẫn hoặc không thể kiểm chứng.
- Review thiết kế và kiến trúc để nhận diện phụ thuộc, điểm lỗi, rủi ro bảo mật hoặc thiếu cơ chế phục hồi.
- Review mã nguồn để kiểm tra logic, khả năng đọc hiểu, quy tắc lập trình và cách xử lý lỗi.
- Phân tích tĩnh bằng công cụ để tìm mẫu mã nguy hiểm, biến không dùng, kiểu dữ liệu không phù hợp, đường đi có thể gây lỗi hoặc vi phạm quy tắc.
- Review test case và dữ liệu để phát hiện expected result không có căn cứ, thiếu trường hợp biên hoặc bước không thể tái hiện.

Một công cụ phân tích tĩnh vẫn được chạy như một chương trình, nhưng nó phân tích artifact mục tiêu mà không chạy ứng dụng hoặc hàm đang được đánh giá. Vì vậy, việc công cụ thực thi không biến hoạt động đó thành kiểm thử động của ứng dụng.

### 2.2. Kiểm thử động (dynamic testing)

**Kiểm thử động** đánh giá phần mềm bằng cách thực thi nó trong những điều kiện đã chọn, quan sát kết quả và đối chiếu với kỳ vọng hoặc tiêu chí chấp nhận.

Ví dụ:

- Gọi hàm với dữ liệu đầu vào cụ thể và so sánh giá trị trả về.
- Gửi request đến API và kiểm tra status, schema, dữ liệu cùng tác động phụ.
- Thao tác trên giao diện và xác minh thông báo, trạng thái hoặc hành trình người dùng.
- Chạy kiểm thử tích hợp để quan sát dữ liệu qua nhiều service.
- Đo thời gian phản hồi trong tải và môi trường đã xác định.

Kết quả động có thể gồm output, response, log, trace, metric, thay đổi trong cơ sở dữ liệu, trạng thái giao dịch hoặc failure quan sát được. Một lần chạy chỉ cung cấp bằng chứng cho điều kiện đã thực hiện; nó không đại diện tự động cho mọi dữ liệu, thiết bị hoặc đường đi.

### 2.3. Bảng phân biệt

| Khía cạnh | Kiểm thử tĩnh | Kiểm thử động |
| --- | --- | --- |
| Đối tượng thường gặp | Yêu cầu, thiết kế, mã, cấu hình, testware | Chương trình hoặc hệ thống đang chạy |
| Có thực thi đối tượng mục tiêu không? | Không | Có |
| Câu hỏi chính | Artifact có vấn đề, thiếu sót hoặc mâu thuẫn nào? | Hành vi thực tế có đúng trong điều kiện này không? |
| Thời điểm có thể làm | Từ khi có bản nháp yêu cầu hoặc thiết kế | Khi có phần mềm hoặc thành phần thực thi được |
| Kỹ thuật | Review, walkthrough, inspection, static analysis | Unit, API, UI, integration, system, performance test |
| Bằng chứng | Finding, nhận xét, cảnh báo phân tích, quyết định review | Kết quả chạy, output, response, log, trace, trạng thái dữ liệu |
| Giới hạn | Không chứng minh hành vi thực tế khi chạy | Không bao phủ mọi đường đi và trạng thái có thể có |

### 2.4. Phân biệt “phát hiện tĩnh” với “failure”

Một review finding có thể chỉ ra rằng mã có nguy cơ sai, nhưng chưa phải lúc nào cũng là failure đã quan sát được. Ví dụ, một nhánh xử lý lỗi thiếu kiểm tra có thể tạo ra lỗi khi một điều kiện hiếm xảy ra; nếu điều kiện chưa được thực thi, nhóm chưa có bằng chứng động về failure đó.

Ngược lại, một ca kiểm thử động có thể thất bại dù chưa biết nguyên nhân. Phần mềm có thể trả kết quả sai do defect trong mã, dữ liệu không đúng, cấu hình, môi trường hoặc test oracle sai. Cần điều tra trước khi kết luận.

## 3. Các nguồn bằng chứng tĩnh

### 3.1. Review yêu cầu và tiêu chí chấp nhận

Review yêu cầu giúp phát hiện vấn đề trước khi nhóm đầu tư vào thiết kế và triển khai. Một yêu cầu có thể được xem xét theo các câu hỏi:

- Có diễn đạt rõ tác nhân, điều kiện và hành vi cần có không?
- Có kết quả mong đợi quan sát hoặc kiểm chứng được không?
- Có thiếu giá trị biên, điều kiện từ chối hoặc luồng ngoại lệ không?
- Có mâu thuẫn với yêu cầu khác hoặc quy tắc nghiệp vụ không?
- Có định nghĩa dữ liệu, đơn vị, múi giờ, độ chính xác và cách làm tròn khi cần không?
- Có nêu hành vi khi phụ thuộc timeout, dữ liệu không hợp lệ hoặc thao tác lặp không?

Ví dụ, câu “đơn lớn được miễn phí giao hàng” chưa đủ rõ. “Lớn” là bao nhiêu? So sánh trước hay sau giảm giá? Có bao gồm thuế không? Giá trị đúng bằng ngưỡng được xử lý thế nào? Review có thể biến câu mơ hồ thành câu hỏi cần Product xác nhận trước khi viết test.

### 3.2. Review thiết kế và kiến trúc

Review thiết kế xem xét cách các thành phần phối hợp để đáp ứng yêu cầu. Nhóm có thể tìm:

- Thành phần chịu trách nhiệm cho một quy tắc nghiệp vụ chưa rõ.
- Giao diện thiếu kiểm tra đầu vào hoặc thiếu phản hồi lỗi.
- Luồng dữ liệu có thể tạo trạng thái không nhất quán.
- Thiếu xử lý timeout, retry, idempotency hoặc rollback.
- Điểm tích hợp có rủi ro về quyền, tin cậy hoặc bảo mật.
- Thiếu khả năng quan sát để điều tra failure.

Một sơ đồ kiến trúc có thể cho thấy đơn hàng được tạo trước khi xác minh thanh toán. Đây là dấu hiệu cần làm rõ trạng thái trung gian và cách xử lý khi thanh toán bị từ chối. Kiểm thử động sau đó có thể xác minh trạng thái thực tế, nhưng review thiết kế giúp nhận diện câu hỏi sớm.

### 3.3. Review mã nguồn và cấu hình

Review mã nguồn có thể tìm logic điều kiện sai, kiểm tra biên thiếu, xử lý exception không phù hợp, biến hoặc nhánh không dùng, xử lý dữ liệu nhạy cảm sai cách và vi phạm quy ước. Review cấu hình có thể phát hiện endpoint trỏ nhầm môi trường, quyền quá rộng, timeout không phù hợp hoặc cờ tính năng được đặt sai.

Một review finding nên chỉ rõ vị trí, điều kiện hoặc quy tắc liên quan, rủi ro và cách đề nghị xác minh. Nhận xét như “đoạn này có vẻ không ổn” khó hành động hơn nhận xét: “Yêu cầu nói miễn phí từ 500.000 VND trở lên; điều kiện hiện tại dùng lớn hơn, nên giá trị đúng bằng ngưỡng không đi vào nhánh miễn phí.”

### 3.4. Phân tích tĩnh bằng công cụ

Công cụ phân tích tĩnh có thể kiểm tra nhiều mẫu mã nhất quán và lặp lại, ví dụ:

- Lỗi kiểu dữ liệu hoặc đường đi có thể dùng giá trị chưa khởi tạo.
- Biến, import hoặc nhánh không được sử dụng.
- Vấn đề về nullability hoặc xử lý giá trị rỗng.
- Mẫu truy vấn hoặc thao tác có nguy cơ không an toàn.
- Vi phạm coding standard hoặc quy tắc kiến trúc.
- Phụ thuộc có lỗ hổng đã biết theo dữ liệu công cụ sử dụng.

Kết quả công cụ cần được xem xét. Một cảnh báo có thể là **false positive** do công cụ không hiểu đầy đủ ngữ cảnh; cũng có thể là cảnh báo đúng nhưng mức độ rủi ro thấp hơn dự đoán. Nhóm cần phân loại, xác nhận, ghi nhận lý do loại trừ nếu bỏ qua và cập nhật quy tắc công cụ khi phù hợp.

### 3.5. Review testware

Test case, test data, script và kế hoạch kiểm thử cũng là sản phẩm công việc có thể review tĩnh. Nhóm nên kiểm tra:

- Test case có truy vết đến yêu cầu hoặc rủi ro không?
- Expected result có xuất phát từ căn cứ đáng tin không?
- Các bước có đủ rõ để người khác thực hiện không?
- Dữ liệu có đại diện cho phân vùng và giá trị biên cần kiểm tra không?
- Test script có thể vô tình luôn pass hoặc kiểm tra sai điều kiện không?
- Bộ test có phụ thuộc ngầm vào thứ tự hoặc dữ liệu dùng chung không?

Review testware giúp tránh tự động hóa một phép kiểm tra sai. Một test chạy xanh không có nhiều giá trị nếu nó so sánh kết quả với chính kết quả thực tế hoặc dùng expected result được sao chép từ logic đang kiểm tra.

## 4. Các nguồn bằng chứng từ thực thi

### 4.1. Kết quả của test case

Kết quả thực thi nên liên kết với test ID, phiên bản, môi trường, dữ liệu, thời điểm, người hoặc worker thực hiện và trạng thái. PASS có nghĩa là kết quả quan sát phù hợp với tiêu chí của ca trong điều kiện đã chạy. FAIL có nghĩa là đã quan sát được sai lệch so với tiêu chí. BLOCKED nghĩa là chưa đánh giá được vì một điều kiện cản trở. NOT RUN nghĩa là chưa thực hiện.

Không nên gộp BLOCKED và NOT RUN vào PASS. Cũng không nên xem mọi lỗi hạ tầng là defect của sản phẩm đang kiểm thử khi chưa có bằng chứng.

### 4.2. Output và response

Với hàm hoặc API, output và response có thể cho biết giá trị, mã trạng thái, schema, header và nội dung phản hồi. Cần đối chiếu với hợp đồng hoặc quy tắc độc lập. Một HTTP 200 không bảo đảm dữ liệu trong body đúng; một màn hình hiển thị “thành công” không bảo đảm giao dịch được ghi đúng.

### 4.3. Trạng thái và tác động phụ

Một số hành vi chỉ có thể xác minh bằng cách quan sát trạng thái sau thao tác: bản ghi được tạo, tồn kho được giữ, phiên đăng nhập được cấp, giao dịch được ghi nhận hoặc sự kiện được phát đi. Nên chọn điểm quan sát đáng tin cậy và được phép truy cập.

### 4.4. Log, metric và trace

Log, metric và trace có thể bổ sung ngữ cảnh cho kết quả chạy. Chúng giúp xác định thành phần liên quan, thời gian, số lần thử và đường đi qua các dịch vụ. Tuy nhiên, chúng cần được gắn với request ID hoặc correlation ID và diễn giải cùng điều kiện thực thi. Một log cảnh báo không tự chứng minh người dùng đã gặp failure; một metric tổng hợp không luôn giải thích nguyên nhân.

### 4.5. Điều kiện thực thi

Mỗi kết quả động cần được hiểu cùng với:

- Phiên bản hoặc build đang chạy.
- Môi trường và cấu hình liên quan.
- Dữ liệu đầu vào và trạng thái ban đầu.
- Vai trò và quyền của tác nhân.
- Thiết bị, trình duyệt hoặc nền tảng nếu có ảnh hưởng.
- Trạng thái các dịch vụ phụ thuộc.
- Thời điểm và tải nếu kiểm thử liên quan hiệu năng hoặc thời gian.

Thiếu những thông tin này có thể khiến nhóm không tái hiện được kết quả hoặc so sánh nhầm hai lần chạy trong điều kiện khác nhau.

## 5. Hai loại bằng chứng bổ sung cho nhau như thế nào?

| Tình huống | Bằng chứng tĩnh có thể đóng góp | Bằng chứng thực thi có thể đóng góp |
| --- | --- | --- |
| Yêu cầu mơ hồ | Phát hiện thiếu ngưỡng, đơn vị, ngoại lệ hoặc expected result | Xác minh hành vi sau khi yêu cầu được làm rõ |
| Logic tính toán | Review công thức, toán tử, kiểu dữ liệu và làm tròn | Chạy dữ liệu đại diện, biên và đối chiếu kết quả |
| Phân quyền | Review thiết kế quyền và các điểm kiểm tra truy cập | Thử các vai trò được phép và không được phép |
| Xử lý lỗi phụ thuộc | Review timeout, retry, rollback và trạng thái trung gian | Mô phỏng timeout hoặc lỗi và quan sát trạng thái thực tế |
| Hiệu năng | Review kiến trúc, truy vấn và điểm nghẽn có thể có | Đo độ trễ và tài nguyên dưới tải xác định |
| Bảo mật | Review mã, cấu hình và luồng dữ liệu | Kiểm tra hành vi trong môi trường được phép và cấu hình thực tế |
| Test automation | Review assertion, fixture, dữ liệu và tính độc lập | Chạy script để quan sát pass/fail và tính ổn định |

Kiểm thử tĩnh có thể phát hiện lỗi sớm và giúp chọn ca động có giá trị. Kiểm thử động có thể xác nhận tác động thực tế và cho thấy những điều review chưa nhận ra. Kết hợp hai nguồn giúp tăng độ tin cậy của quyết định, nhưng không biến chúng thành bằng chứng tuyệt đối rằng phần mềm không còn lỗi.

## 6. Quy trình kết hợp bằng chứng

Một quy trình thực tế có thể đi qua các bước sau. Nhóm có thể lặp lại hoặc thực hiện song song một số hoạt động tùy bối cảnh.

### Bước 1: Xác định mục tiêu và rủi ro

Nêu hành vi, yêu cầu hoặc thuộc tính chất lượng cần xác minh. Xác định hậu quả nếu sai, phạm vi người dùng và điều kiện kích hoạt. Đây là cơ sở để chọn artifact cần review và ca động cần thực hiện.

### Bước 2: Review căn cứ kiểm thử

Đọc yêu cầu, tiêu chí chấp nhận, quy tắc nghiệp vụ và hợp đồng liên quan. Ghi câu hỏi, mâu thuẫn và giả định. Chưa nên tự biến một giả định chưa được xác nhận thành expected result.

### Bước 3: Review thiết kế, mã hoặc cấu hình có liên quan

Chọn artifact liên quan trực tiếp đến rủi ro. Ghi finding có vị trí, căn cứ và tác động tiềm ẩn. Nếu chưa có mã, review thiết kế hoặc hợp đồng; nếu đã có mã, review thay đổi và phân tích tĩnh.

### Bước 4: Chuyển phát hiện thành điều kiện kiểm thử

Mỗi finding đáng quan tâm có thể dẫn đến câu hỏi động: điều kiện nào sẽ làm rủi ro xuất hiện? Dữ liệu nào kích hoạt? Cần quan sát kết quả hoặc trạng thái nào? Nếu finding là lỗi chắc chắn trong artifact nhưng chưa thể tái hiện, ghi rõ phần nào đã được xác minh tĩnh và phần nào còn chờ thực thi.

### Bước 5: Thiết kế và chuẩn bị kiểm thử động

Chọn kỹ thuật, dữ liệu, môi trường, test oracle và cách thu thập bằng chứng. Đảm bảo expected result độc lập với cách triển khai đang được kiểm tra. Chuẩn bị dữ liệu có thể tái lập và tránh tác động không mong muốn đến hệ thống thật.

### Bước 6: Thực thi và đối chiếu

Chạy ca, ghi trạng thái, lưu bằng chứng và so sánh với kỳ vọng. Khi có sai lệch, ghi hiện tượng trước, chưa vội gán nguyên nhân cho finding tĩnh.

### Bước 7: Đối chiếu hai nguồn bằng chứng

Kiểm tra xem finding tĩnh có giải thích được failure không. Nếu không, mở rộng điều tra: dữ liệu, môi trường, cấu hình, phụ thuộc, oracle và đường đi thực thi. Một failure có thể có nguyên nhân khác với nghi ngờ ban đầu.

### Bước 8: Sửa, review lại và kiểm thử lại

Sau thay đổi, review diff hoặc cấu hình để xem bản sửa có xử lý đúng nguyên nhân và không tạo rủi ro mới. Chạy lại ca đã thất bại và chọn phạm vi hồi quy theo ảnh hưởng. Ghi nhận bằng chứng trước và sau thay đổi.

### Bước 9: Tổng hợp kết luận và rủi ro còn lại

Nêu rõ yêu cầu nào đã được review, finding nào đã xử lý, ca nào đã chạy, kết quả nào đạt hoặc thất bại, phần nào bị chặn và giới hạn của kết luận. Không gộp số lượng finding tĩnh với số ca động thành một tỷ lệ bao phủ duy nhất nếu hai số đo có ý nghĩa khác nhau.

## 7. Ví dụ xuyên suốt: tính phí giao hàng tại ngưỡng

Giả sử yêu cầu đã được xác nhận:

> Đối với đơn hàng hợp lệ, không áp dụng khuyến mãi và thuộc vùng giao tiêu chuẩn, giá trị hàng hóa từ 500.000 VND trở lên được miễn phí giao hàng. Dưới ngưỡng phải trả 30.000 VND.

### 7.1. Bằng chứng tĩnh từ review yêu cầu

Người review kiểm tra xem yêu cầu có xác định:

- Giá trị so sánh là tổng hàng hóa trước hay sau giảm giá.
- Có tính thuế vào giá trị xét ngưỡng không.
- Ngưỡng 500.000 VND có được bao gồm hay không.
- Quy tắc có áp dụng cho mọi vùng giao hàng không.
- Đơn bị hủy hoặc đơn không hợp lệ có nằm trong phạm vi không.

Trong ví dụ, các điều kiện đã được giới hạn rõ. Nếu yêu cầu ban đầu chỉ ghi “đơn từ 500.000 được miễn phí” mà chưa xác định vùng giao hoặc khuyến mãi, review phải ghi câu hỏi để Product xác nhận.

### 7.2. Bằng chứng tĩnh từ review mã

Đoạn mã minh họa có lỗi ở điều kiện ngưỡng:

~~~python
def shipping_fee(order_total_vnd: int) -> int:
    if order_total_vnd > 500_000:
        return 0
    return 30_000
~~~

Review có thể ghi finding:

~~~text
Finding: F-PRICE-01
Vị trí: điều kiện so sánh trong shipping_fee
Căn cứ: yêu cầu quy định từ 500.000 VND trở lên được miễn phí
Quan sát tĩnh: mã dùng toán tử >, không bao gồm giá trị bằng 500.000
Rủi ro: đơn đúng ngưỡng bị tính phí 30.000 VND
Đề nghị: xác minh quy tắc và dùng điều kiện bao gồm ngưỡng
~~~

Đây là phát hiện từ mã nguồn. Nó chỉ ra mâu thuẫn giữa triển khai và yêu cầu; nhóm vẫn cần kiểm tra hành vi trong môi trường chạy phù hợp.

### 7.3. Thiết kế kiểm thử động từ finding

Chọn các giá trị quanh ngưỡng để kiểm tra:

| Test ID | Đầu vào (VND) | Lý do chọn | Kỳ vọng (VND) |
| --- | ---: | --- | ---: |
| PRICE-01 | 499.999 | Ngay dưới ngưỡng | 30.000 |
| PRICE-02 | 500.000 | Chính ngưỡng | 0 |
| PRICE-03 | 500.001 | Ngay trên ngưỡng | 0 |

Thực thi hàm ban đầu:

~~~python
cases = [
    (499_999, 30_000),
    (500_000, 0),
    (500_001, 0),
]

for amount, expected in cases:
    actual = shipping_fee(amount)
    result = "PASS" if actual == expected else "FAIL"
    print(amount, expected, actual, result)
~~~

Kết quả dự kiến với mã lỗi:

| Đầu vào | Mong đợi | Thực tế | Kết quả |
| ---: | ---: | ---: | --- |
| 499.999 | 30.000 | 30.000 | PASS |
| 500.000 | 0 | 30.000 | FAIL |
| 500.001 | 0 | 0 | PASS |

Ca PRICE-02 tạo bằng chứng động rằng hành vi ở đúng ngưỡng sai. Kết quả này phù hợp với finding F-PRICE-01, giúp khoanh vùng nguyên nhân. Hai ca PASS không chứng minh mọi trường hợp phí giao hàng đều đúng; chúng chỉ xác nhận hai giá trị đã chạy.

### 7.4. Sau khi sửa, kết hợp review và thực thi lại

Bản sửa minh họa:

~~~python
def shipping_fee(order_total_vnd: int) -> int:
    if order_total_vnd >= 500_000:
        return 0
    return 30_000
~~~

Sau khi sửa, nhóm:

1. Review thay đổi để xác nhận điều kiện bao gồm đúng ngưỡng và không sửa nhầm quy tắc khác.
2. Chạy lại PRICE-01, PRICE-02 và PRICE-03.
3. Chạy thêm ca liên quan nếu tổng tiền có thể bị ảnh hưởng bởi giảm giá, thuế hoặc vùng giao hàng.
4. Ghi phiên bản, kết quả và bằng chứng mới.
5. Đóng finding khi có đủ căn cứ rằng nguyên nhân đã được xử lý trong phạm vi xác minh.

Review bản sửa là bằng chứng tĩnh về nội dung thay đổi; chạy lại là bằng chứng động về hành vi. Cả hai cùng hỗ trợ kết luận tốt hơn.

## 8. Ví dụ thứ hai: kiểm tra quyền truy cập

Giả sử yêu cầu quy định chỉ người có vai trò quản trị mới được xem báo cáo doanh thu toàn tổ chức.

### Bằng chứng tĩnh

Review thiết kế hoặc mã có thể kiểm tra:

- Điểm kiểm tra quyền nằm ở phía máy chủ hay chỉ ẩn nút trên giao diện.
- Vai trò được lấy từ nguồn xác thực đáng tin cậy nào.
- Endpoint nào trả dữ liệu báo cáo.
- Có đường đi thay thế hoặc endpoint khác bỏ qua kiểm tra không.
- Log có ghi nhận truy cập bị từ chối mà không lộ dữ liệu nhạy cảm không.

Một finding có thể chỉ ra rằng API chỉ kiểm tra người dùng đã đăng nhập mà không kiểm tra vai trò quản trị. Đây là rủi ro từ review; cần xác minh trong môi trường được phép.

### Bằng chứng động

Chuẩn bị tài khoản thử nghiệm với vai trò quản trị và nhân viên thông thường:

| Vai trò | Hành động | Kỳ vọng |
| --- | --- | --- |
| Quản trị | Gọi API báo cáo | Được phép và nhận dữ liệu đúng phạm vi |
| Nhân viên | Gọi cùng API | Bị từ chối theo hợp đồng, không nhận dữ liệu báo cáo |
| Chưa đăng nhập | Gọi API | Bị yêu cầu xác thực hoặc từ chối theo chính sách |

Kiểm tra trực tiếp API quan trọng vì việc ẩn nút trên giao diện không bảo đảm endpoint được bảo vệ. Nếu nhân viên nhận được dữ liệu, đó là failure quan sát được và cần xử lý theo quy trình bảo mật phù hợp.

### Kết hợp hai nguồn

Review giúp tìm đường đi có thể thiếu kiểm tra; kiểm thử động xác minh quyền thực tế qua giao diện/API. Nếu ca động thất bại, nhóm dùng finding tĩnh để định hướng điều tra. Nếu ca động pass, nhóm vẫn nên xem xét những endpoint hoặc đường đi chưa được kiểm tra và giới hạn của bộ dữ liệu vai trò.

## 9. Truy vết từ yêu cầu đến kết luận

Để kết hợp bằng chứng có hệ thống, hãy liên kết các artifact bằng ID ổn định. Một chuỗi truy vết minh họa:

~~~text
REQ-PRICE-01
    |
    +--> REV-REQ-04: Review làm rõ ngưỡng bao gồm giá trị 500.000
    |
    +--> F-PRICE-01: Review mã phát hiện toán tử so sánh loại trừ ngưỡng
              |
              +--> TC-PRICE-02: Kiểm thử động tại 500.000 VND
                        |
                        +--> RUN-2026-014: FAIL trên build 1.8.0
                        |
                        +--> FIX-238: Thay điều kiện so sánh
                                  |
                                  +--> REV-FIX-07: Review bản sửa
                                  |
                                  +--> RUN-2026-019: PASS trên build 1.8.1
~~~

Chuỗi này giúp trả lời:

- Yêu cầu nào tạo ra phép kiểm tra?
- Review finding nào dẫn đến ca động?
- Ca đã chạy trên build và môi trường nào?
- Bản sửa nào xử lý finding?
- Bằng chứng nào xác nhận bản sửa?
- Còn yêu cầu hoặc rủi ro nào chưa có bằng chứng?

### 9.1. Ma trận truy vết ví dụ

| Yêu cầu / rủi ro | Bằng chứng tĩnh | Kiểm thử động | Kết luận |
| --- | --- | --- | --- |
| Miễn phí đúng ngưỡng | Review yêu cầu và điều kiện trong mã | Giá trị dưới, bằng và trên ngưỡng | Xác minh quy tắc ngưỡng trong các giá trị đã chọn |
| Nhân viên không xem được báo cáo | Review kiểm tra quyền tại API | Gọi API với vai trò quản trị, nhân viên và khách | Xác minh hành vi phân quyền trong các vai trò đã thử |
| Timeout không tạo giao dịch trùng | Review thiết kế idempotency và trạng thái giao dịch | Mô phỏng timeout và gửi lại cùng yêu cầu | Xác minh xử lý retry trong kịch bản đã mô phỏng |

Không phải mọi hàng đều cần một finding. Review có thể không phát hiện vấn đề; kết quả đó cũng nên được ghi rõ phạm vi và người tham gia. Một finding có thể dẫn đến nhiều ca động, và một ca động có thể hỗ trợ xác minh nhiều điều kiện liên quan nếu expected result vẫn tách bạch.

## 10. Khi hai nguồn bằng chứng không khớp nhau

Không phải lúc nào review và thực thi cũng đưa ra tín hiệu giống nhau. Hãy xem các trường hợp:

| Quan sát | Cách diễn giải và bước tiếp theo |
| --- | --- |
| Review cảnh báo rủi ro, test động PASS | Kiểm tra điều kiện kích hoạt đã được thực thi chưa; có thể ca chưa chạm đến đường đi rủi ro. Giữ finding nếu chưa có căn cứ loại bỏ. |
| Review không thấy vấn đề, test động FAIL | Xác minh oracle, dữ liệu, môi trường và trạng thái; mở rộng review theo đường đi thực tế. |
| Static analyzer báo cảnh báo nhưng review cho là false positive | Ghi lý do, ngữ cảnh và quyết định; cân nhắc cập nhật rule hoặc suppression có kiểm soát. |
| Test động FAIL nhưng không tái hiện lại được | Giữ bằng chứng lần đầu, kiểm tra điều kiện thời điểm, tải, dữ liệu và tính ổn định; không xóa kết quả chỉ vì lần sau pass. |
| Review finding đã sửa nhưng test vẫn FAIL | Có thể sửa chưa đúng nguyên nhân, thiếu nhánh khác hoặc test oracle/môi trường có vấn đề; tiếp tục điều tra. |
| Test PASS nhưng metric production xấu đi | Kiểm tra khác biệt dữ liệu, tải, cấu hình, người dùng và môi trường; mở rộng kiểm thử hoặc giám sát phù hợp. |

### 10.1. Đừng ép hai loại bằng chứng phải xác nhận lẫn nhau

Review và thực thi có thể phát hiện những vấn đề độc lập. Một review finding về khả năng bảo trì có thể không có ca động tương ứng. Một failure chỉ xuất hiện dưới tải thực tế có thể không dễ nhận ra khi review mã. Mục tiêu là kết hợp thông tin khi chúng liên quan, không phải tìm một test chạy để chứng minh mọi nhận xét review hoặc bỏ mọi finding nếu một số ca đã pass.

### 10.2. Xử lý false positive và false negative

- **False positive:** công cụ hoặc người review báo một vấn đề nhưng sau khi kiểm tra, điều kiện đó không tạo ra rủi ro như nhận định. Ghi rõ căn cứ loại trừ; không chỉ xóa cảnh báo để làm báo cáo sạch.
- **False negative:** phương pháp kiểm tra không phát hiện một vấn đề đang tồn tại. Không có finding không chứng minh artifact hoàn hảo; cần xem phạm vi, quy tắc, kỹ năng review và loại rủi ro chưa được kiểm tra.

Trong kiểm thử động, một test có thể pass do dữ liệu chưa kích hoạt defect hoặc assertion quá yếu. Vì vậy, chất lượng test oracle và thiết kế dữ liệu cũng cần được review tĩnh.

## 11. Tích hợp vào vòng đời phát triển và CI

Kết hợp bằng chứng không chỉ xảy ra trước ngày phát hành. Có thể bố trí theo các thời điểm:

| Thời điểm | Hoạt động tĩnh | Hoạt động động |
| --- | --- | --- |
| Khi tạo yêu cầu | Review tính rõ ràng, đầy đủ, khả năng kiểm chứng | Prototype hoặc kiểm tra tương tác nếu cần xác nhận giả định |
| Khi thiết kế | Review kiến trúc, luồng dữ liệu và rủi ro | Proof of concept hoặc test thành phần sớm khi có thể |
| Khi phát triển | Code review, lint, static analysis, review cấu hình | Unit/component test, test API trên build |
| Khi tích hợp | Review hợp đồng, migration và cấu hình | Integration test, contract test, system test |
| Trước phát hành | Review kết quả, finding mở và rủi ro còn lại | Regression, smoke, acceptance và kiểm tra phi chức năng theo kế hoạch |
| Sau phát hành | Review incident, thay đổi và nguyên nhân góp phần | Monitoring, kiểm tra production có kiểm soát và xác minh sau sửa |

### 11.1. Ví dụ pipeline

~~~mermaid
flowchart TD
    CHANGE[Pull request / thay đổi] --> STATIC[Review + lint + static analysis]
    STATIC --> GATE{Finding nghiêm trọng?}
    GATE -->|Có| REVIEW[Điều tra / sửa / review lại]
    REVIEW --> STATIC
    GATE -->|Không| BUILD[Build artifact]
    BUILD --> DYNAMIC[Unit / API / integration tests]
    DYNAMIC --> RESULT{Kết quả đạt?}
    RESULT -->|Không| DEBUG[Điều tra failure và cập nhật test]
    DEBUG --> CHANGE
    RESULT -->|Có| REPORT[Tổng hợp bằng chứng và rủi ro]
    REPORT --> RELEASE[Quyết định bước phát hành]
~~~

Đây là ví dụ tổ chức, không phải mọi cảnh báo tĩnh đều phải chặn build. Nhóm cần định nghĩa ngưỡng, loại finding, ngoại lệ và người có quyền chấp thuận. Những cảnh báo nghiêm trọng hoặc rủi ro bảo mật có thể cần xử lý trước; cảnh báo khác có thể được ghi nhận và theo dõi theo chính sách.

### 11.2. Không biến pipeline thành một con số xanh duy nhất

Một pipeline nên báo cáo tách bạch:

- Kết quả review và số finding theo mức độ.
- Kết quả phân tích tĩnh, rule được áp dụng và ngoại lệ đã duyệt.
- Test suite nào thực sự chạy, test suite nào bị bỏ qua.
- PASS, FAIL, BLOCKED và NOT RUN.
- Mức bao phủ yêu cầu/rủi ro và giới hạn còn lại.
- Phiên bản artifact, môi trường và liên kết bằng chứng.

Một trạng thái “green” có ý nghĩa khi người ra quyết định hiểu nó bao gồm những kiểm tra nào và không bao gồm những gì.

## 12. Đánh giá chất lượng bằng chứng

Một bằng chứng hữu ích cần có nguồn, ngữ cảnh, tính liên quan và khả năng kiểm tra lại.

### 12.1. Tính liên quan

Bằng chứng phải trả lời đúng câu hỏi đang đặt ra. Screenshot của trang chủ không xác minh được dữ liệu đơn hàng đã lưu. Một finding về biến không dùng không trực tiếp chứng minh quy tắc tính phí sai. Chọn bằng chứng theo mục tiêu và tiêu chí.

### 12.2. Tính truy vết

Gắn bằng chứng với yêu cầu, artifact, test ID, finding, build và môi trường. Nếu bằng chứng không có mã tham chiếu hoặc nguồn, người khác khó biết nó thuộc lần chạy nào.

### 12.3. Tính tái lập

Ghi điều kiện, dữ liệu, phiên bản và bước thực hiện đủ rõ để có thể kiểm tra lại khi cần. Review cũng nên ghi vị trí artifact, phiên bản hoặc commit được xem xét.

### 12.4. Tính độc lập của expected result

Expected result cần dựa trên yêu cầu hoặc oracle đáng tin cậy, không sao chép từ kết quả của chính phần mềm đang kiểm tra. Nếu cùng một lỗi xuất hiện trong cả mã và test oracle, test có thể pass dù sản phẩm sai.

### 12.5. Tính đầy đủ và giới hạn

Nêu phần nào đã được kiểm tra, phần nào chưa, các điều kiện bị loại trừ và giả định còn mở. Đừng biến “không phát hiện finding” thành “không có defect”, hoặc “tất cả test đã chạy đều pass” thành “sản phẩm không có lỗi”.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Static analysis pass nghĩa là mã không có lỗi” | Công cụ chỉ kiểm tra các quy tắc và mẫu nó biết; phạm vi và cấu hình có giới hạn |
| “Review không tìm thấy vấn đề thì không cần chạy test” | Review không xác minh hành vi thực tế trong các điều kiện chạy |
| “Test động pass thì review mã không còn cần thiết” | Test chỉ bao phủ các điều kiện đã chạy; review có thể tìm rủi ro ở đường đi chưa được thực thi |
| “Mọi finding tĩnh đều là defect đã xảy ra” | Finding có thể là rủi ro tiềm ẩn hoặc false positive; cần xác minh và phân loại |
| “Một failure động chứng minh mã là nguyên nhân” | Dữ liệu, môi trường, phụ thuộc, cấu hình hoặc oracle cũng có thể sai |
| “Tăng số lượng test là đủ để tăng độ tin cậy” | Cần test oracle đúng, dữ liệu phù hợp, truy vết và phạm vi theo rủi ro |
| “Tỷ lệ bao phủ mã cao chứng minh yêu cầu đã được xác minh” | Code coverage không cho biết assertion có kiểm tra đúng hành vi hay không |
| “Bằng chứng tĩnh và động phải luôn khớp nhau” | Chúng có thể phát hiện các loại vấn đề độc lập; cần giải thích sự khác biệt |

## 14. Mẫu ghi nhận kết hợp bằng chứng

Có thể dùng mẫu sau cho một yêu cầu hoặc rủi ro cần xác minh:

~~~
Mã yêu cầu / rủi ro:
Mục tiêu cần xác minh:
Căn cứ và expected result:

Bằng chứng tĩnh:
- Artifact và phiên bản/commit:
- Cách review hoặc công cụ:
- Finding / nhận xét:
- Mức rủi ro và quyết định:

Bằng chứng động:
- Test ID / build:
- Môi trường và dữ liệu:
- Bước hoặc điều kiện thực thi:
- Expected result:
- Actual result:
- PASS / FAIL / BLOCKED / NOT RUN:
- Log / trace / trạng thái / liên kết bằng chứng:

Liên kết giữa finding và test:
Thay đổi hoặc bản sửa:
Review bản sửa:
Kết quả chạy lại và hồi quy:
Phần chưa kiểm tra / giả định / rủi ro còn lại:
Kết luận trong phạm vi:
~~~

Không cần điền mọi trường cho mọi hoạt động. Mục đích của mẫu là làm rõ nguồn và giới hạn của bằng chứng để người khác có thể xem xét quyết định.

## 15. Checklist trước khi kết luận

Trước khi nói rằng một yêu cầu đã được xác minh, hãy tự hỏi:

1. **Căn cứ:** Yêu cầu và expected result đã rõ, nhất quán và có nguồn chưa?
2. **Review tĩnh:** Artifact liên quan nào đã được xem xét? Phiên bản nào? Finding nào còn mở?
3. **Phân tích tĩnh:** Công cụ nào đã chạy, rule nào được bật và ngoại lệ nào đã được duyệt?
4. **Kiểm thử động:** Ca nào thực sự được chạy trên build và môi trường nào?
5. **Dữ liệu:** Đầu vào có bao gồm phân vùng, giá trị biên và trạng thái rủi ro không?
6. **Quan sát:** Đã kiểm tra output, trạng thái và tác động phụ cần thiết chưa?
7. **Đối chiếu:** Finding tĩnh có liên quan đến failure không? Có giả thuyết khác cần kiểm tra không?
8. **Bản sửa:** Thay đổi đã được review và kiểm thử lại chưa?
9. **Truy vết:** Có thể nối yêu cầu, finding, test, build và kết quả bằng ID hoặc liên kết không?
10. **Giới hạn:** Ca bị chặn, phần chưa kiểm tra và rủi ro còn lại đã được nêu rõ chưa?

## 16. Bài tập tự kiểm tra

Một dịch vụ báo cáo chỉ cho phép người dùng có vai trò quản trị xem dữ liệu doanh thu. Nhóm thực hiện các hoạt động sau:

**Tình huống A.** Review mã phát hiện endpoint chỉ kiểm tra người dùng đã đăng nhập, chưa thấy kiểm tra vai trò quản trị.

**Tình huống B.** Một test gọi endpoint với tài khoản nhân viên và nhận HTTP 403; test được đánh dấu PASS theo hợp đồng.

**Tình huống C.** Công cụ phân tích tĩnh báo một cảnh báo về nhánh mã không thể truy cập, nhưng nhóm xác minh điều kiện cấu hình khiến nhánh đó không được biên dịch trong build hiện tại.

**Tình huống D.** Tất cả test hiện có đều pass, nhưng chưa có ca nào kiểm tra quyền truy cập trực tiếp vào endpoint khi người dùng gọi API ngoài giao diện.

**Tình huống E.** Sau bản sửa, review xác nhận kiểm tra vai trò đã được thêm vào API; test với tài khoản nhân viên và quản trị đều chạy đạt.

Hãy phân loại loại bằng chứng, nêu điều đã được xác minh và giới hạn của kết luận.

<details>
<summary>Gợi ý đáp án</summary>

- **A — Bằng chứng tĩnh từ review mã.** Đây là finding về rủi ro thiếu kiểm tra quyền; chưa tự nó chứng minh một người dùng trái quyền đã truy cập được dữ liệu.
- **B — Bằng chứng động.** Kết quả cho thấy tài khoản nhân viên bị từ chối trong điều kiện ca đã chạy. Cần biết endpoint, build, dữ liệu và expected result có đúng không.
- **C — Kết quả phân tích tĩnh cần được xác minh theo cấu hình build.** Có thể ghi nhận là cảnh báo không áp dụng cho artifact hiện tại nếu có bằng chứng về điều kiện biên dịch; vẫn cần kiểm tra cấu hình hoặc nhánh ở các build có liên quan.
- **D — Phạm vi bằng chứng chưa đủ.** Test hiện có không kiểm tra trực tiếp endpoint nên chưa xác minh ranh giới bảo vệ phía máy chủ. Cần thêm ca API với vai trò và trạng thái xác thực khác nhau.
- **E — Bằng chứng tĩnh và động bổ sung cho nhau.** Review cho thấy thay đổi được đặt ở API; test thực thi xác minh hai vai trò trong các điều kiện đã chọn. Vẫn cần nêu các vai trò, endpoint và đường đi chưa được kiểm tra nếu còn.

</details>

## Ghi nhớ

Kiểm thử tĩnh giúp phát hiện vấn đề trong yêu cầu, thiết kế, mã, cấu hình và testware mà không cần thực thi đối tượng mục tiêu. Kiểm thử động cho biết hành vi thực tế khi phần mềm chạy với dữ liệu và môi trường cụ thể. Hãy dùng review và phân tích tĩnh để làm rõ căn cứ, tìm rủi ro và định hướng ca kiểm thử; dùng thực thi để xác minh hành vi, thu thập failure và kiểm tra bản sửa. Liên kết hai loại bằng chứng với yêu cầu, finding, test ID, phiên bản và kết quả giúp nhóm đưa ra kết luận có căn cứ, đồng thời nói rõ những gì vẫn chưa được xác minh.
