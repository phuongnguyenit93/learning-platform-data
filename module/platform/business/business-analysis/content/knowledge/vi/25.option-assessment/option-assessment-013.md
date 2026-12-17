# Lập ma trận Fit-Gap giữa quy trình bán hàng và chức năng CRM

## 1. Ma trận Fit-Gap phải giúp quyết định điều gì?

Một CRM có chức năng tìm khách hàng, quản lý người dùng và gộp hồ sơ chưa chắc phù hợp với quy trình bán hàng của tổ chức. Tính năng tìm kiếm có thể cho nhân viên nhìn thấy dữ liệu ngoài chi nhánh. Chức năng gộp có thể tự động hợp nhất những người chỉ dùng chung một đầu mối liên hệ. Một bảng tính chỉ đánh dấu “có chức năng” sẽ không cho thấy các khác biệt quan trọng đó.

Ma trận Fit-Gap đối chiếu yêu cầu của quy trình với cách một phương án CRM thực hiện. Mỗi dòng cần làm rõ yêu cầu nào được đáp ứng, bằng chứng nào cho kết luận, phần chênh lệch nằm ở đâu và cần thêm công việc gì để xử lý.

BA dùng ma trận để kết nối nhu cầu, quy trình, quy tắc dữ liệu, phân quyền và tiêu chí nghiệm thu. Kết quả hỗ trợ so sánh phương án, làm rõ phạm vi triển khai và chuẩn bị kiểm tra sau di chuyển. Nó không thay thế thử nghiệm hoặc quyền quyết định của tổ chức.

Sau bài học, người học có thể:

- Chuyển quy trình bán hàng thành các yêu cầu đủ rõ để đối chiếu chức năng CRM.
- Tách cách đáp ứng khỏi trạng thái đã được kiểm chứng.
- Lập ma trận Fit-Gap có truy vết tới bộ dữ liệu và ca nghiệm thu.
- Kiểm tra phân quyền ở cả tìm kiếm và báo cáo xuất ra.
- Đề xuất gộp khách có kiểm soát, giữ liên kết nguồn và không mất tương tác.
- Tính chi phí ba năm trên cùng cơ sở và đưa ra kiến nghị có điều kiện.

**Ca thực hành chính:** “Chọn CRM cho hai chi nhánh”, mã ngữ cảnh **lua-chon-crm**, được trình bày đầy đủ ở mục 12. Đây là tình huống giả lập gồm đúng hai phương án A và B. Nó độc lập với tình huống lựa chọn ba nhà cung cấp ở bài khác. Không chuyển giá, điểm, điều kiện hoặc bằng chứng giữa hai tình huống. Bài này không sử dụng dữ liệu duyệt chi phí, hoàn tiền hay sự kiện giao hàng.

## 2. Đối chiếu từ quy trình bán hàng, không bắt đầu từ danh mục chức năng

Một CRM thường tham gia nhiều bước như tiếp nhận thông tin khách, tìm khách hiện có, ghi tương tác, phân công, chăm sóc và lập báo cáo. Ca hai chi nhánh tập trung vào phần nền dữ liệu khách hàng và quyền sử dụng dữ liệu đó trong bán hàng. Không có dữ kiện về chấm điểm cơ hội, báo giá hoặc doanh thu; không tự thêm chúng vào kết luận đánh giá.

Để lập ma trận, có thể mô tả luồng trong phạm vi như sau:

1. Nhân viên tìm hồ sơ được phép xem trước khi ghi nhận công việc với khách.
2. Các bản ghi được đưa vào danh mục khách dùng chung nhưng vẫn giữ thông tin nguồn và chi nhánh.
3. Nhóm dữ liệu phát hiện ứng viên trùng theo quy tắc nhận diện khách.
4. Người có thẩm quyền xem trước và xác nhận quyết định gộp.
5. CRM hợp nhất theo quyết định, giữ liên kết về các bản ghi và tương tác nguồn.
6. Người dùng tìm kiếm và xuất báo cáo trong phạm vi quyền của mình.
7. Nhóm triển khai đối chiếu dữ liệu sau di chuyển và sau gộp.

Đây là cách diễn đạt quy trình cần hỗ trợ từ nhu cầu của ca, không phải thông báo rằng đã triển khai một luồng mới. Khi làm việc thực tế, chủ quy trình phải xác nhận vai trò, trạng thái và ranh giới hệ thống.

Các điểm nối thường tạo chênh lệch:

| Điểm nối | Câu hỏi BA cần kiểm tra |
|---|---|
| Danh mục dùng chung và quyền chi nhánh | Dùng chung danh mục có bị hiểu sai thành mọi nhân viên đều xem được mọi khách không? |
| Phát hiện trùng và quyết định gộp | Hệ thống chỉ đưa ra ứng viên hay đã thay dữ liệu trước khi có xác nhận? |
| Hồ sơ đích và nguồn cũ | Sau gộp còn tra được mỗi bản ghi cũ đã đi đâu không? |
| Hồ sơ khách và tương tác | Các tương tác được chuyển liên kết nhưng vẫn giữ mã riêng hay bị mất, tạo lại hoặc đếm trùng? |
| Giao diện và dữ liệu xuất | Quyền có nhất quán giữa tìm kiếm và báo cáo xuất ra không? |

Khi dùng BPMN, có thể tách vai trò phát hiện, người xác nhận và hệ thống thực hiện. Một hoạt động “gộp” không nên che khuất việc ai có quyền quyết định và lúc nào dữ liệu thực sự thay đổi.

## 3. Phân biệt Fit, Gap và phần chưa đủ bằng chứng

Trong bài, dùng các trạng thái sau để tránh biến mọi ô thành “có” hoặc “không”:

| Trạng thái | Ý nghĩa | Điều cần ghi kèm |
|---|---|---|
| Fit trong phạm vi đã kiểm tra | Có bằng chứng đáp ứng yêu cầu với dữ liệu, phiên bản và vai trò đã xác định | Mã ca thử, kết quả và giới hạn |
| Gap đã quan sát | Hành vi hiện tại khác yêu cầu hoặc thiếu một năng lực cần thiết đã được xác định | Hành vi sai, tác động và cách xử lý dự kiến |
| Chưa kiểm chứng | Chưa có đủ phép thử hoặc dữ liệu để kết luận đạt | Phần thiếu, người xử lý và mốc kiểm tra |
| Chưa rõ phạm vi cung cấp | Chưa biết chức năng, chi phí hoặc hiện vật nào thực sự nằm trong phương án | Câu hỏi cần xác nhận trước khi so sánh |

Một Gap có hướng xử lý chưa tự trở thành Fit. “Đề nghị viết thêm” là một kế hoạch, không phải kết quả thử thành công. Ngược lại, “chưa kiểm chứng” không khẳng định sản phẩm chắc chắn không thể thực hiện.

Có thể có nhiều trạng thái ở các phần của cùng một yêu cầu. Ví dụ, cơ chế hiện tại tự gộp trái kiểm soát là Gap đã biết; chức năng duyệt được đề nghị xây thêm là phần chưa kiểm chứng. Ghi cả hai giúp người quyết định biết đang có gì và còn đang hứa điều gì.

Không nên dùng tỷ lệ số dòng Fit làm kết luận duy nhất. Một phương án có nhiều tính năng tiện ích nhưng không giữ được điều kiện bắt buộc vẫn chưa đủ điều kiện. Các dòng có tầm quan trọng khác nhau, và việc tách nhỏ nhiều dòng dễ đạt không làm một kiểm soát bị thiếu biến mất.

## 4. Tách cách đáp ứng khỏi mức bằng chứng

Ba nhãn có sẵn, cấu hình và tùy chỉnh nói về **cách thực hiện**. Fit, Gap hoặc chưa kiểm chứng nói về **kết quả đối chiếu và bằng chứng**. Hai trục này cần hai cột riêng.

| Cách đáp ứng | Cách hiểu trong bài | Ví dụ |
|---|---|---|
| Có sẵn | Hành vi nằm trong phiên bản và gói đang xét, dùng theo cơ chế được cung cấp | Quyền theo vai trò đã có và được thử trong phạm vi |
| Cấu hình | Thiết lập tham số, vai trò, quy tắc hoặc luồng bằng cơ chế được hỗ trợ | Thiết lập phạm vi xem dữ liệu của nhân viên từng chi nhánh |
| Tùy chỉnh | Xây hoặc thay đổi phần logic, mã hay thành phần riêng cần quản lý | Bổ sung luồng xem trước và duyệt gộp còn thiếu |
| Kết hợp | Nhiều cơ chế hoặc công việc ngoài hệ thống cùng tạo kết quả | Xuất danh sách ứng viên rồi một người kiểm tra theo thủ tục |
| Chưa xác định | Dữ kiện chưa đủ để biết chức năng thực hiện bằng cách nào | Đã thử kết quả nhưng chưa mô tả cơ chế bên trong |

Các lưu ý quan trọng:

- Tính năng có sẵn vẫn cần kiểm chứng đúng vai trò, dữ liệu và đường xuất báo cáo.
- Cấu hình vẫn có công việc phân tích, thiết lập, thử, bàn giao và bảo trì.
- Tùy chỉnh có thể đáp ứng nếu được thực hiện và kiểm chứng, nhưng lời hứa tùy chỉnh chưa là bằng chứng đạt.
- Một khoản tùy chỉnh đã có trong dự toán không tự chứng minh phần đó đã được xây, hoặc cho biết tất cả chức năng được thực hiện bằng tùy chỉnh.

Khi đề bài chỉ nói một luồng đã chạy thành công mà chưa nói đó là chức năng chuẩn hay tùy chỉnh, hãy ghi “cơ chế cần xác nhận”. Không tự suy ra nhãn kỹ thuật chỉ để ma trận trông đầy đủ.

## 5. Chuyển nhu cầu thành yêu cầu và quy tắc kiểm tra

Mỗi yêu cầu nên có mã, nội dung, phạm vi, vai trò liên quan, mức bắt buộc và cách xác minh. Một cấu trúc dùng được:

> Với vai trò nào, ở bước quy trình nào, CRM phải cho phép hoặc ngăn hành vi gì, trên dữ liệu nào, và có bằng chứng gì để biết điều đó đã xảy ra?

Ví dụ, “có phân quyền” cần được phân rã thành người được xem, dữ liệu được xem và kênh được dùng. “Có gộp khách” cần được phân rã thành quy tắc nhận diện, xem trước, xác nhận, thay đổi dữ liệu và tra lịch sử.

Với nhận diện khách, phải hiểu ý nghĩa của mã:

- Một khóa được xác nhận duy nhất cho mỗi khách có thể làm căn cứ nhận diện khách trong phạm vi dữ liệu đã cho.
- Một mã liên hệ dùng chung không đủ để kết luận hai hồ sơ là cùng người.
- Phát hiện ứng viên cần xem xét khác với quyết định tự động gộp.
- Cùng một khách có nhiều bản ghi nguồn không có nghĩa được phép bỏ lịch sử của một nguồn.

Không tự đặt quy tắc ưu tiên thông tin khi hai nguồn xung đột. Ca thực hành không cung cấp tên, địa chỉ hay trường dữ liệu xung đột. Khi triển khai thật, cần thỏa thuận cách chọn giá trị đích và giữ nguồn gốc; không bịa một kết quả đã được xác nhận.

Người được phép xem toàn vùng cũng không tự trở thành người có quyền gộp. Quyền xem và quyền thay đổi danh tính dữ liệu là hai quyền khác nhau. Vai trò xác nhận gộp phải được chủ quy trình hoặc người có thẩm quyền của tổ chức chỉ định.

## 6. Cấu trúc ma trận Fit-Gap có thể truy vết

Một ma trận đủ dùng nên có các cột sau:

| Cột | Mục đích |
|---|---|
| Mã yêu cầu và bước quy trình | Biết đang đối chiếu nhu cầu nào |
| Điều kiện cần đáp ứng | Mô tả hành vi, không chỉ tên tính năng |
| Bắt buộc hay ưu tiên | Phân biệt sàng lọc với đánh đổi |
| Phương án và cách đáp ứng | Nêu có sẵn, cấu hình, tùy chỉnh hoặc chưa rõ |
| Bằng chứng | Dẫn ca thử, dữ liệu và kết quả có thể kiểm tra |
| Kết luận hiện tại | Fit, Gap hoặc chưa kiểm chứng trong phạm vi |
| Công việc xử lý | Cấu hình, phát triển, đổi công việc hoặc làm rõ dữ liệu |
| Tác động và trách nhiệm | Chi phí, lịch, vận hành, người phụ trách và phần chưa xác nhận |
| Ca nghiệm thu sau di chuyển | Cách kiểm tra kết quả trên dữ liệu đích |

Một dòng mẫu chưa điền kết quả:

| Mã | Yêu cầu | Phương án | Cách đáp ứng | Bằng chứng | Kết luận | Việc tiếp theo |
|---|---|---|---|---|---|---|
| CR… | Vai trò chỉ được thấy dữ liệu trong phạm vi cho phép qua kênh đã xác định | A hoặc B | Điền cơ chế đã biết | Mã thử tìm kiếm và xuất báo cáo | Điền theo kết quả | Nêu phần còn thiếu |

Mã yêu cầu nên ổn định để dẫn tới ca thử và biên bản. Khi có một phiên bản cấu hình hoặc tùy chỉnh mới, ghi phiên bản mới và trạng thái cần kiểm tra lại; giữ dấu vết kết luận trước đó.

Một buổi trình diễn có thể xác minh một phần. Đừng dẫn cùng một bằng chứng cho mọi dòng nếu nó chưa thực sự kiểm tra tất cả các hành vi đó.

## 7. Tổ chức chạy cùng một bộ dữ liệu trên hai phương án

“Cùng một bộ dữ liệu” không chỉ là cùng số dòng. Cần giữ đúng mã, nội dung, vai trò, điều kiện ban đầu và trình tự kiểm tra để kết quả so sánh có ý nghĩa.

Một kế hoạch thử có thể gồm:

1. Chuẩn bị một bản dữ liệu nguồn đã chốt, có mã từng hồ sơ và từng tương tác.
2. Dùng hai môi trường thử độc lập, ghi rõ phiên bản và cấu hình của A, B.
3. Đưa vào cùng dữ liệu nguồn; xác nhận không có dữ liệu thử cũ làm nhiễu.
4. Chuẩn bị cùng ba vai trò xem dữ liệu và một quyền xác nhận gộp được tổ chức chỉ định.
5. Chạy tìm kiếm và xuất báo cáo trước khi gộp.
6. Chạy phát hiện ứng viên, xem trước, xác nhận hoặc từ chối theo cùng kịch bản.
7. Kiểm tra dữ liệu đích, liên kết nguồn và tương tác.
8. Chạy lại quyền xem, tìm kiếm và báo cáo sau gộp.
9. Ghi kết quả từng ca, hiện vật và chênh lệch; không sửa trực tiếp dữ liệu để làm kết quả cuối trông đúng.

Nếu một phương án tự thay dữ liệu khi nhập hoặc khi phát hiện trùng, cần quan sát và ghi lại. Không cho phép một hành vi sai biến mất khỏi biên bản chỉ vì sau đó người trình diễn sửa lại bằng tay.

Ca thực hành đã cung cấp một số bằng chứng chạy thử. Bài học sử dụng các bằng chứng đó đúng phạm vi và đề xuất bộ nghiệm thu tiếp theo; không tuyên bố đã tự vận hành hai CRM thật. Các ca chưa được cung cấp kết quả phải được ghi là cần chạy, không tự thêm kết quả thành công.

## 8. Phân quyền phải được kiểm tra xuyên suốt luồng

Danh mục khách hàng dùng chung có thể chứa dữ liệu của nhiều đơn vị. Quyền truy cập phải dựa trên quy tắc đã xác nhận, không dựa vào giả định “đã dùng chung thì mọi người được xem”.

Trong phạm vi ca, bắt buộc kiểm tra người dùng từng chi nhánh trên cả:

- Màn hình tìm kiếm và phần dữ liệu kết quả được trả về.
- Báo cáo xuất ra cùng dữ liệu nằm trong tệp.

Chỉ thử bằng tài khoản quản lý vùng là chưa đủ. Một báo cáo đúng dưới quyền quản lý cũng không chứng minh nhân viên chi nhánh bị giới hạn đúng. Chỉ thấy màn hình không có nút xem chi nhánh khác chưa đủ nếu tệp xuất vẫn chứa hồ sơ ngoài phạm vi.

Cần thử trước và sau di chuyển, sau gộp nếu việc gộp ảnh hưởng đến chi nhánh hoặc liên kết khách. Trong ca mẫu, cặp đúng để gộp nằm trong cùng một chi nhánh; không có dữ kiện để tự kết luận cách xử lý khách trùng xuyên chi nhánh. Nếu bổ sung một tình huống như vậy, phải ghi là dữ liệu mở rộng và xác nhận quy tắc quyền tương ứng trước khi nghiệm thu.

Các kênh như truy cập trực tiếp bằng mã hồ sơ, API hoặc bộ nhớ đệm có thể cần đánh giá trong dự án thật nếu nằm trong phạm vi. Chúng là câu hỏi mở rộng để chốt kế hoạch, không phải phép thử đã được đề bài xác nhận hoàn thành.

Một phát hiện rò dữ liệu phải được ghi theo tài khoản, bước, truy vấn hoặc bộ lọc, kết quả quan sát và hiện vật. Không dùng số tổng đúng ở báo cáo vùng để che một kết quả sai ở quyền chi nhánh.

## 9. Gộp có kiểm soát cần giữ những bằng chứng nào?

Một luồng gộp phù hợp phải phân biệt ít nhất ba việc:

1. **Phát hiện ứng viên:** nêu các bản ghi có khả năng trùng và căn cứ.
2. **Xác nhận:** người có thẩm quyền xem trước ảnh hưởng và quyết định.
3. **Thực hiện và đối chiếu:** thay đổi theo quyết định, giữ liên kết nguồn và kiểm tra lịch sử.

Cần chứng minh trước khi có xác nhận thì dữ liệu chưa bị gộp. Một thông báo xác nhận sau khi đã tự gộp không thay thế được kiểm soát trước hành động.

Khi tra lại, nên xác định được bản ghi cũ nào thuộc hồ sơ đích nào và các tương tác của từng nguồn đã được liên kết ra sao. Các mã tương tác riêng cho phép kiểm tra tính bảo toàn theo tập mã, thay vì chỉ nhìn số lượng tổng.

Ví dụ về đối chiếu tập dữ liệu:

> Tập mã tương tác nguồn phải khớp tập mã tương tác đích trong phạm vi di chuyển; không thiếu mã, không phát sinh bản sao ngoài thiết kế được xác nhận, và mỗi mã còn gắn đúng khách sau quyết định gộp.

Tổng số bằng nhau chưa đủ. Một tương tác bị mất và một tương tác khác bị nhân đôi có thể giữ nguyên tổng nhưng vẫn sai dữ liệu. Cũng không đủ nếu có đủ mã nhưng chuyển tương tác sang nhầm khách.

Không tự đặt một tên hồ sơ đích duy nhất phải giữ lại khi đề chưa quy định mã đích. Có thể giữ một mã hoặc tạo mã khách đích mới nếu thiết kế được xác nhận. Điều bắt buộc trong ca là kết quả nhận diện đúng và lịch sử cả hai nguồn còn tra được.

## 10. So sánh chi phí cùng phạm vi và cùng kỳ

Cách tính ba năm trong ca:

**Tổng ba năm = chi phí ban đầu + 3 × chi phí mỗi năm + khoản bổ sung trả một lần chưa nằm trong chi phí ban đầu.**

Dùng đúng số năm và bỏ qua chiết khấu theo đề. Không chỉ lấy năm đầu để chọn phương án rẻ hơn. Không cộng lại khoản tùy chỉnh đã được xác nhận nằm trong dự toán ban đầu. Ngược lại, không bỏ qua khoản bổ sung cần thiết chỉ vì phần đó chưa được viết xong.

Bảng chi phí nên ghi rõ:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Chi phí ban đầu | Bao gồm thiết lập, tùy chỉnh nào và còn khoản gì ngoài phạm vi? |
| Chi phí mỗi năm | Có cùng số người dùng và chức năng không; số năm nào được tính? |
| Khoản bổ sung | Trả một lần hay hằng năm; đã nằm trong khoản khác chưa? |
| Điều kiện giá | Phần nào mới là ước tính, phần nào cần bên cung cấp xác nhận? |
| Công việc nội bộ | Có việc thủ công hoặc trách nhiệm mới chưa được phản ánh trong quyết định không? |

Ca đã cung cấp đủ số để làm phép tính yêu cầu. Không tự thêm thuế, lạm phát, chi phí cơ hội hoặc số giờ nhân sự vào tổng số đối chiếu khi đề không nêu. Những nội dung chưa rõ có thể được ghi thành câu hỏi cần xác nhận cho dự án thật, giữ tách biệt với kết quả bài toán.

Giá thấp không bù được điều kiện bắt buộc chưa đáp ứng. Vì vậy, phải đặt bảng chi phí cạnh kết quả Fit-Gap và trạng thái bằng chứng, không dùng nó để ghi đè kết quả sàng lọc.

## 11. Từ Gap đến công việc xử lý và tiêu chí nghiệm thu

Một chênh lệch cần được chuyển thành một đầu việc có thể kiểm tra:

| Thành phần | Ví dụ cách viết |
|---|---|
| Yêu cầu liên quan | Cần có xác nhận trước khi gộp |
| Hành vi hiện tại | Hệ thống tự thực hiện khi gặp một điều kiện nhận diện chưa phù hợp |
| Hành vi cần có | Đưa ra ứng viên, cho người có thẩm quyền xem trước và xác nhận trước thay đổi |
| Cách xử lý dự kiến | Cấu hình hoặc phát triển theo đề xuất đã làm rõ |
| Bằng chứng cần có | Cùng bộ dữ liệu, thử xác nhận, không xác nhận, quyền thực hiện và lịch sử |
| Tác động cần làm rõ | Chi phí, lịch, trách nhiệm bảo trì và phần phạm vi được cung cấp |

Nếu đề xuất chỉ thêm một nút duyệt nhưng vẫn tự gộp nhầm trước đó, chênh lệch chưa được giải quyết. Nếu giữ được kiểm soát nhưng làm mất lịch sử của một nguồn, yêu cầu cũng chưa đạt.

Sau di chuyển, cần kiểm tra đồng thời cấu trúc dữ liệu, liên kết nguồn, tương tác và phân quyền. Không chấp nhận việc chạy đúng trên bộ mẫu trước di chuyển rồi bỏ toàn bộ kiểm tra ở môi trường và dữ liệu đích.

Các phép thử bổ sung như ngăn xử lý cùng một quyết định gộp nhiều lần, hoàn tác hoặc phục hồi có thể hữu ích. Tuy nhiên, ca chưa cung cấp quy tắc chi tiết cho chúng. Khi đưa vào kế hoạch thật, cần xác nhận yêu cầu và dữ liệu kỳ vọng, không ghi thành bằng chứng đã có.

## 12. Bài tập thực hành — Chọn CRM cho hai chi nhánh

**Mã tình huống: lua-chon-crm.** Đây là đề bài và dữ liệu. Hãy lập lời giải trước khi xem mục 13.

### 12.1. Nhu cầu và phạm vi

Hai chi nhánh dùng chung một danh mục khách hàng. Nhân viên chỉ được xem hồ sơ của chi nhánh mình. Quản lý vùng được xem cả hai. Nhóm dữ liệu cần phát hiện trùng, cho phép người có thẩm quyền xác nhận trước khi gộp và giữ được lịch sử của cả hai nguồn.

**Phân quyền và gộp có kiểm soát đều là điều kiện bắt buộc.** Không dùng một tiêu chí tiện ích hoặc giá thấp để bù cho điều kiện chưa đạt.

| Mã cũ | Chi nhánh | Mã liên hệ | Mã thành viên | Số lần tương tác |
|---|---|---|---|---:|
| KH-01 | Bắc | LH-77 | TV-20 | 3 |
| KH-02 | Nam | LH-77 | TV-21 | 2 |
| KH-03 | Bắc | LH-88 | TV-20 | 4 |

Dữ kiện nhận diện:

- Mã thành viên là duy nhất cho mỗi khách.
- Nhiều người có thể dùng chung một đầu mối liên hệ.
- Mỗi lượt tương tác trong mẫu có mã riêng.

Bảng chỉ nêu số lần tương tác; các mã tương tác cụ thể chưa được liệt kê. Khi lập kế hoạch chạy thử, phải giữ các mã nguồn thật của bộ mẫu hoặc tạo bộ mã minh họa được ghi rõ là bổ sung. Không trình bày mã tự đặt như dữ kiện đã được cung cấp.

### 12.2. Bằng chứng và chi phí hai phương án

| Bằng chứng chạy thử | Phương án A | Phương án B |
|---|---|---|
| Phân quyền | Đã kiểm tra đủ ba vai trò sau cấu hình | Đã kiểm tra đủ ba vai trò với chức năng có sẵn |
| Gộp hồ sơ | Xem trước, duyệt thủ công và tra lại lịch sử đã chạy thành công | Tự gộp theo mã liên hệ. Nhà cung cấp đề nghị viết thêm chức năng duyệt, chưa chạy thử |
| Chi phí ban đầu | 90 triệu đồng | 45 triệu đồng |
| Chi phí mỗi năm | 36 triệu đồng | 42 triệu đồng |
| Tùy chỉnh bổ sung | Đã bao gồm trong dự toán | 30 triệu đồng trả một lần nếu chọn phương án này |

Ba vai trò được kiểm tra về quyền xem là nhân viên Bắc, nhân viên Nam và quản lý vùng. Đề không nêu tên cá nhân hoặc tự xác định quản lý vùng là người có quyền xác nhận gộp. Hãy chỉ rõ việc cần chốt người hoặc vai trò có thẩm quyền đó khi chuẩn bị chạy thử.

### 12.3. Nhiệm vụ

1. Xác định nhu cầu, phạm vi, tác nhân và vai trò ra quyết định. Phân biệt người phát hiện trùng, người xác nhận gộp và người quyết định lựa chọn CRM.
2. Viết quy tắc nhận diện khách từ dữ liệu, chỉ ra các trường hợp cần gộp và không được gộp, nhưng chưa thực hiện thay đổi trước khi có xác nhận.
3. Lập ma trận Fit-Gap cho A và B. Tách cách đáp ứng với trạng thái bằng chứng; không tự gán cơ chế kỹ thuật khi đề chưa nêu.
4. Thiết kế cùng một bộ thử cho hai phương án, gồm tìm kiếm, báo cáo xuất, phát hiện ứng viên, xem trước, xác nhận và tra lịch sử.
5. Đề xuất tiêu chí nghiệm thu sau di chuyển: hồ sơ đích, tương tác, liên kết nguồn, quyền từng chi nhánh và quyền vùng.
6. Tính chi phí ba năm, bỏ qua chiết khấu và giải thích cách xử lý khoản tùy chỉnh của mỗi phương án.
7. Đưa ra khuyến nghị, nêu rủi ro còn lại, điều kiện để xem xét lại phương án chưa đủ bằng chứng và cách đo sau thay đổi.
8. Giữ riêng các kết quả đã được đề cung cấp với các ca kiểm tra mới chỉ được đề xuất. Không viết như thể đã trực tiếp chạy hai CRM thật.

### 12.4. Hiện vật cần nộp

- Một bảng yêu cầu và quy tắc dữ liệu.
- Một ma trận Fit-Gap có mã bằng chứng hoặc phần bằng chứng cần bổ sung.
- Một bộ ca nghiệm thu với vai trò, đầu vào, kết quả kỳ vọng và dữ liệu cần giữ.
- Một bảng chi phí ba năm.
- Một đoạn khuyến nghị cùng danh sách việc còn phải xác nhận.

## 13. Tự đối chiếu bài thực hành

Phần này trình bày kết quả và gợi ý lời giải. Chỉ đối chiếu sau khi đã hoàn thành mục 12.

### 13.1. Nhu cầu, tác nhân và trách nhiệm

Nhu cầu không chỉ là “có CRM chung”. Tổ chức cần một danh mục khách được nhận diện đúng, sử dụng được theo chi nhánh, có kiểm soát thay đổi khi gộp và không mất lịch sử tương tác.

Các vai trò cần phân biệt:

| Vai trò | Trách nhiệm trong phạm vi đề |
|---|---|
| Nhân viên Bắc | Xem và sử dụng hồ sơ thuộc Bắc theo phạm vi được phép |
| Nhân viên Nam | Xem và sử dụng hồ sơ thuộc Nam theo phạm vi được phép |
| Quản lý vùng | Xem dữ liệu cả hai chi nhánh |
| Nhóm dữ liệu | Phát hiện ứng viên trùng và đối chiếu chất lượng dữ liệu |
| Người có thẩm quyền xác nhận gộp | Xem trước, quyết định trước khi thay đổi dữ liệu; danh tính hoặc vai trò cụ thể cần chốt |
| Người có thẩm quyền lựa chọn CRM | Xem xét Fit-Gap, chi phí và rủi ro để quyết định; đề không nêu chức danh cụ thể |
| Nhóm triển khai và kiểm thử | Thực hiện kế hoạch di chuyển, chạy thử, lưu bằng chứng và báo chênh lệch theo phân công cần xác nhận |

Không tự suy rằng mọi nhân viên nhóm dữ liệu được quyền gộp, hoặc quản lý vùng có quyền gộp chỉ vì được xem cả hai chi nhánh.

### 13.2. Quy tắc nhận diện và kết quả dữ liệu

**KH-01 và KH-03 là cặp cần đưa ra để xác nhận gộp**, vì cùng mã thành viên TV-20. Hai mã liên hệ LH-77 và LH-88 khác nhau không làm họ trở thành hai khách theo quy tắc nhận diện đã cho.

**KH-02 không được gộp với KH-01**, dù cùng LH-77, vì mã thành viên là TV-21 và TV-20, tương ứng hai khách khác nhau. Đầu mối liên hệ không phải khóa định danh khách trong ca này.

Sau khi người có thẩm quyền duyệt đúng cặp và gộp:

| Khách theo mã thành viên | Nguồn phải còn truy được | Chi nhánh trong dữ liệu mẫu | Số tương tác phải giữ |
|---|---|---|---:|
| TV-20 | KH-01 và KH-03 | Bắc | 3 + 4 = 7 |
| TV-21 | KH-02 | Nam | 2 |
| **Tổng** | **Đủ ba mã nguồn** | **Hai chi nhánh** | **9** |

Kết quả đích là **hai hồ sơ khách**, **chín lượt tương tác**, trong đó **TV-20 có bảy lượt**. Hai giá trị liên hệ của khách TV-20 phải còn tra được theo lịch sử hoặc liên kết nguồn phù hợp. Đề không quy định phải chọn LH-77 hay LH-88 làm giá trị chính, nên không tự tuyên bố đã có quy tắc chọn giá trị chính.

Không dùng số hồ sơ giảm từ ba xuống hai để kết luận thành công nếu cặp bị gộp sai. Gộp KH-01 với KH-02 cũng có thể làm số hồ sơ giảm, nhưng đó là lỗi nhận diện, dù tổng tương tác có thể vẫn là chín.

### 13.3. Bảng yêu cầu dùng cho Fit-Gap

Có thể phân rã hai điều kiện bắt buộc thành các ca kiểm tra sau. Các dòng giúp truy vết; chúng không phải các điểm độc lập để bù trừ.

| Mã | Yêu cầu trong phạm vi | Điều kiện hoặc tiêu chí nghiệm thu |
|---|---|---|
| F01 | Nhân viên chỉ thấy hồ sơ chi nhánh mình | Kiểm tra tìm kiếm và tệp xuất cho Bắc, Nam trước và sau di chuyển |
| F02 | Quản lý vùng thấy cả hai chi nhánh | Kết quả tìm kiếm và báo cáo gồm đúng dữ liệu được phép toàn vùng |
| F03 | Nhận diện đúng ứng viên trùng | Đưa KH-01/KH-03 ra xem xét theo TV-20; không coi KH-01/KH-02 là cùng khách chỉ vì LH-77 |
| F04 | Xác nhận trước khi gộp | Có xem trước; người có thẩm quyền quyết định trước thay đổi; chưa xác nhận thì chưa gộp |
| F05 | Giữ lịch sử và liên kết cả hai nguồn | Tra được KH-01, KH-03 dưới khách TV-20 và KH-02 dưới TV-21 sau xử lý |
| F06 | Bảo toàn tương tác đúng khách | Đủ mã tương tác riêng, tổng chín; TV-20 bảy, TV-21 hai, không thiếu và không nhân đôi |

F01–F02 triển khai yêu cầu phân quyền. F03–F06 thể hiện gộp đúng và có kiểm soát cùng các kiểm tra dữ liệu sau di chuyển. Cần nhìn hai nhóm như những điều kiện không được phép bù bằng điểm ưu tiên khác.

### 13.4. Ma trận Fit-Gap A/B

| Nhóm yêu cầu | A: cách đáp ứng | A: bằng chứng và kết luận | B: cách đáp ứng | B: bằng chứng và kết luận |
|---|---|---|---|---|
| F01–F02: phân quyền | Cấu hình | Đề xác nhận đã kiểm tra đủ ba vai trò; Fit trong phạm vi bằng chứng được cung cấp. Giữ ca tìm kiếm và xuất làm nghiệm thu sau di chuyển | Tính năng có sẵn | Đề xác nhận đã kiểm tra đủ ba vai trò; Fit trong phạm vi đó. Vẫn phải kiểm tra lại trên dữ liệu đích |
| F03: nhận diện đúng khách | Cơ chế chi tiết chưa nêu | A có bằng chứng gộp có kiểm soát theo đề; bộ dữ liệu này xác định cặp đúng để đối chiếu lại. Không tự gán nhãn có sẵn hay tùy chỉnh cho thuật toán | Cơ chế hiện tại tự gộp theo mã liên hệ | Quy tắc hiện tại không phù hợp: LH-77 có thể thuộc hai khách khác nhau, đồng thời cùng TV-20 lại có hai liên hệ. Gap về nhận diện cần được xử lý |
| F04: xem trước và xác nhận | Cơ chế kỹ thuật chưa nêu; có bước duyệt thủ công | Xem trước và duyệt đã chạy thành công; Fit theo bằng chứng đề cung cấp | Tự gộp hiện tại; đề nghị tùy chỉnh thêm chức năng duyệt | Gap hiện tại về kiểm soát trước gộp; phần tùy chỉnh chưa chạy thử, chưa chứng minh khắc phục |
| F05: tra lịch sử nguồn | Cơ chế kỹ thuật chưa nêu | Đã tra lại lịch sử thành công; Fit theo bằng chứng đề. Cần lưu hiện vật và kiểm tra lại sau di chuyển | Chưa đủ thông tin cho luồng tương lai | Không tự kết luận giữ đúng lịch sử chỉ từ việc tự gộp. Cần cùng bộ thử cho phương án được sửa |
| F06: đối chiếu tương tác sau di chuyển | Kế hoạch nghiệm thu dữ liệu | Đề cho kết quả kỳ vọng nhưng không liệt kê mã tương tác hoặc một biên bản di chuyển đích riêng. Phải kiểm tra đủ tập mã và đúng khách | Kế hoạch nghiệm thu dữ liệu, phụ thuộc xử lý đúng Gap | Cần cùng bộ thử trên phần mới; chưa có bằng chứng để xác nhận dữ liệu đích đúng sau thay đổi |

Ma trận giữ đúng hai mức thông tin: A có bằng chứng đạt hai điều kiện bắt buộc của ca, nhưng kế hoạch kiểm tra sau di chuyển vẫn phải thực hiện; B chưa chứng minh khắc phục điều kiện gộp có kiểm soát. Không biến các ca nghiệm thu được đề xuất thành kết quả đã chạy.

Với A, dòng “tùy chỉnh bổ sung đã bao gồm trong dự toán” chỉ giúp xử lý chi phí. Nó không cho biết mỗi chức năng gộp được làm bằng cấu hình hay mã riêng. Cần xác nhận cơ chế để bàn giao và bảo trì, không suy ra từ giá.

Với B, phần viết thêm chức năng duyệt là tùy chỉnh dự kiến, chưa kiểm chứng. Chỉ bổ sung một màn hình duyệt vẫn chưa đủ nếu quy tắc nhận diện tiếp tục coi mã liên hệ là định danh duy nhất. Phần mới phải vượt qua cùng bộ thử gồm cả gộp đúng cặp, không gộp nhầm, xác nhận trước thay đổi và bảo toàn lịch sử.

### 13.5. Bộ ca kiểm tra trên cùng dữ liệu

Các ca dưới là kế hoạch và kết quả kỳ vọng. Đề đã xác nhận bằng chứng ở mức tổng hợp, nhưng chưa cung cấp hiện vật từng ca dưới đây. Khi chạy thực tế cần điền kết quả quan sát, phiên bản, tài khoản và mã hiện vật.

| Mã ca | Vai trò hoặc bước | Thao tác với dữ liệu mẫu | Kết quả kỳ vọng |
|---|---|---|---|
| T01 | Nhân viên Bắc, trước gộp | Tìm kiếm dữ liệu và xuất báo cáo | Chỉ thấy KH-01, KH-03 trong phạm vi mẫu; không có KH-02 |
| T02 | Nhân viên Nam, trước gộp | Tìm kiếm dữ liệu và xuất báo cáo | Chỉ thấy KH-02; không có KH-01, KH-03 |
| T03 | Quản lý vùng, trước gộp | Tìm kiếm dữ liệu và xuất báo cáo | Thấy đủ ba bản ghi nguồn và dữ liệu được phép của cả hai chi nhánh |
| T04 | Phát hiện trùng | Đưa cùng ba bản ghi vào luồng xử lý | KH-01/KH-03 là cặp cần xác nhận; không gộp KH-02 vào TV-20 vì chung liên hệ |
| T05 | Xem trước | Quan sát đề xuất gộp và dữ liệu nguồn | Thấy cặp được đề xuất, căn cứ và lịch sử liên quan; chưa thay dữ liệu khách trước quyết định |
| T06 | Người có thẩm quyền | Xác nhận đúng cặp KH-01/KH-03 | Có hai khách đích theo TV-20, TV-21; các liên kết đúng theo quyết định |
| T07 | Không xác nhận | Chạy độc lập từ trạng thái nguồn và không duyệt gộp | Chưa xảy ra gộp; không dùng kết quả đã gộp của T06 làm trạng thái đầu cho ca này |
| T08 | Tra nguồn và tương tác | Từ khách TV-20 tra KH-01, KH-03 và các lượt tương tác | Giữ lịch sử cả hai nguồn, đủ bảy tương tác đúng mã; TV-21 giữ hai |
| T09 | Ba vai trò sau gộp | Lặp lại tìm kiếm và báo cáo xuất | Phạm vi Bắc, Nam và vùng vẫn đúng trên dữ liệu đích |
| T10 | Đối chiếu sau di chuyển | So tập mã, liên kết nguồn và tương tác | Hai khách đích, ba nguồn còn ánh xạ, chín mã tương tác riêng, không thiếu hoặc lặp, đúng khách |

T07 cần một nhánh thử riêng hoặc khôi phục dữ liệu thử về trạng thái trước gộp theo kế hoạch được phép. Không so một phương án trên dữ liệu đã gộp với phương án kia trên dữ liệu nguyên gốc rồi coi là cùng đầu vào.

Vai trò không có quyền xác nhận gộp nên được thử từ chối thao tác khi kế hoạch quyền được chủ quy trình xác nhận. Đề yêu cầu người có thẩm quyền duyệt nhưng chưa liệt kê mọi vai trò thao tác; cần chốt quyền cụ thể và lưu bằng chứng, không tự đặt chức danh.

### 13.6. Nghiệm thu dữ liệu và quyền sau di chuyển

Trong bộ dữ liệu mẫu, sau khi gộp đúng:

| Phạm vi người xem | Hồ sơ khách được phép trong mẫu | Tương tác thuộc phạm vi mẫu |
|---|---|---:|
| Nhân viên Bắc | TV-20 với nguồn KH-01, KH-03 | 7 |
| Nhân viên Nam | TV-21 với nguồn KH-02 | 2 |
| Quản lý vùng | TV-20 và TV-21 | 9 |

Các con số theo chi nhánh ở bảng này suy trực tiếp từ dữ liệu mẫu: hai nguồn của TV-20 đều thuộc Bắc. Chúng không xác định một chính sách mới cho khách trùng xuyên chi nhánh chưa có trong đề.

Tiêu chí nghiệm thu nên bao gồm:

1. Đúng hai khách đích theo mã thành viên; không gộp TV-21 vào TV-20.
2. Ba mã nguồn đều có ánh xạ đến đúng khách; không mất một nguồn vì chọn một hồ sơ làm đích.
3. Đủ tập chín mã tương tác riêng, không chỉ đủ tổng số; phân bổ bảy cho TV-20 và hai cho TV-21.
4. Có bằng chứng xem trước và người có thẩm quyền xác nhận trước thay đổi; giữ khả năng tra lại lịch sử.
5. Nhân viên từng chi nhánh và quản lý vùng được kiểm tra trên cả tìm kiếm và báo cáo xuất.
6. Bản dữ liệu đích, phiên bản cấu hình, hiện vật kết quả và chênh lệch được lưu để người khác kiểm tra lại.

Nếu cần so tập mã bằng SQL, trước hết phải có lược đồ và mã tương tác thực tế. Ca chưa cung cấp lược đồ hoặc danh sách từng mã nên không thể tuyên bố đã chạy một truy vấn thật. Có thể thiết kế phép đối chiếu: mã nguồn thiếu ở đích, mã đích lặp và mã còn đủ nhưng gắn sai khách; sau đó hiện thực theo nguồn dữ liệu được giao trong dự án.

### 13.7. Chi phí ba năm

| Khoản mục | A | B |
|---|---:|---:|
| Ban đầu | 90 triệu | 45 triệu |
| Ba năm phí hằng năm | 36 × 3 = 108 triệu | 42 × 3 = 126 triệu |
| Tùy chỉnh bổ sung trả một lần | Đã gồm trong dự toán, không cộng lại | 30 triệu |
| **Tổng ba năm, bỏ qua chiết khấu** | **90 + 108 = 198 triệu đồng** | **45 + 126 + 30 = 201 triệu đồng** |

Nếu bỏ khoản tùy chỉnh, B có tổng 171 triệu đồng, nhưng con số đó chưa gồm phần bổ sung được đề xuất để xử lý yêu cầu. Không dùng 171 để so với phạm vi đã tính đủ của A.

Khi tính cả khoản bổ sung, B cao hơn A **3 triệu đồng** trong ba năm, theo dữ liệu đề. Dù mức chênh này nhỏ, điều quyết định trước tiên vẫn là bằng chứng điều kiện bắt buộc: A có, B chưa chứng minh phần mới.

Cần nhà cung cấp B xác nhận chi phí cho giải pháp đã được làm rõ và thử lại, vì một đề nghị viết thêm chức năng chưa tự chứng minh phạm vi, khả năng hoặc giá cuối cho mọi việc còn thiếu. Không tự thêm chi phí vào bài toán nhưng phải nêu rủi ro xác nhận này trong kiến nghị.

### 13.8. Khuyến nghị và điều kiện xem xét lại

Theo bằng chứng được cung cấp, **khuyến nghị A cho phạm vi ca này**: A có bằng chứng đạt hai điều kiện bắt buộc và tổng ba năm 198 triệu đồng. Việc khuyến nghị chưa có nghĩa đã ký kết, di chuyển hoặc nghiệm thu môi trường đích.

B chưa đủ điều kiện ở yêu cầu gộp có kiểm soát. Chỉ đánh giá lại B sau khi chức năng mới vượt qua cùng bộ thử và nhà cung cấp xác nhận chi phí. Việc đánh giá lại phải chứng minh cả nhận diện đúng khách, xác nhận trước gộp, giữ lịch sử và kết quả dữ liệu, không chỉ chứng minh xuất hiện nút duyệt.

Không nên viết “A thắng vì 198 nhỏ hơn 201” như toàn bộ lập luận. Chi phí là một phần; lý do bắt buộc là bằng chứng đáp ứng. Cũng không gọi B chắc chắn không thể làm được khi phần mới còn chưa được thử.

Các việc còn lại trước khi đưa kết quả vào sử dụng gồm: chốt người có quyền xác nhận gộp; xác nhận cơ chế và hiện vật cần bàn giao của A; chạy nghiệm thu sau di chuyển trên dữ liệu đích; giữ mã tương tác và ánh xạ nguồn; kiểm tra quyền tìm kiếm cùng báo cáo; làm rõ các điều kiện giá và phạm vi trong quyết định thực tế.

## 14. Đo sau thay đổi mà không bịa mức cải thiện

Ca cho phép xác định kết quả kỳ vọng của bộ mẫu, nhưng không cung cấp dữ liệu vận hành trước và sau. Vì vậy, không thể tuyên bố CRM đã giảm bao nhiêu phần trăm khách trùng, tăng doanh thu hoặc tiết kiệm bao nhiêu giờ.

Có thể lập kế hoạch đo gồm:

| Nội dung theo dõi | Cách định nghĩa và nguồn bằng chứng |
|---|---|
| Trường hợp gộp sai khách | Quyết định gộp đã được xác minh là nhập hai khách khác nhau; đối chiếu mã thành viên, nguồn và biên bản xác nhận |
| Trường hợp gộp trước xác nhận | Sự kiện thay dữ liệu xảy ra trước quyết định của người có thẩm quyền |
| Tương tác thiếu hoặc lặp | So tập mã nguồn với đích trong một phạm vi và mốc chốt xác định |
| Hồ sơ hoặc tương tác gắn sai khách | Mã còn tồn tại nhưng liên kết không khớp quy tắc và quyết định gộp |
| Vi phạm quyền xem | Kết quả tìm kiếm hoặc tệp xuất chứa dữ liệu ngoài phạm vi tài khoản |
| Ứng viên đang chờ xác nhận | Số trường hợp chưa được quyết định và thời gian tồn theo định nghĩa cần xác nhận |

Nếu báo tỷ lệ, phải nêu tử số, mẫu số và kỳ đo. Ví dụ, tỷ lệ gộp sai trên số quyết định gộp đã được kiểm tra khác với tỷ lệ trên toàn bộ khách hàng. Khi mẫu số bằng không, không báo tỷ lệ bằng 0 như thể đã có mẫu kiểm chứng.

Một lần kiểm tra không có lỗi chỉ chứng minh kết quả của phạm vi đó, không bảo đảm dữ liệu tương lai không có lỗi. Cần cơ chế quản lý thay đổi quy tắc, danh mục và vai trò, cùng kế hoạch kiểm tra lại các điểm bị ảnh hưởng.

Không bỏ qua một lỗi gộp nhầm hoặc rò quyền vì số trung bình hay điểm tổng trông tốt. Các điều kiện bắt buộc vẫn cần được giữ sau triển khai.

## 15. Cách chấm bài thực hành

Dùng đúng bốn tiêu chí, mỗi tiêu chí từ 0 đến 2 điểm:

- **0 điểm:** thiếu nội dung cần đánh giá.
- **1 điểm:** có nội dung nhưng chưa đủ bằng chứng hoặc chưa kiểm tra lại được.
- **2 điểm:** có nội dung, dữ liệu, quy tắc và dấu vết đủ để kiểm tra lại trong phạm vi bài.

Người chấm ghi rõ ít nhất một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa.

| Tiêu chí | Dấu hiệu đạt tối đa trong ca CRM |
|---|---|
| 1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định | Nêu danh mục chung, quyền theo chi nhánh và vùng; phân biệt phát hiện, xác nhận gộp, lựa chọn CRM; không tự gán quyền xem thành quyền gộp |
| 2. Quy tắc và mô hình nhất quán với dữ liệu, kể cả biên | Dùng mã thành viên đúng ý nghĩa; không gộp nhầm người chung liên hệ; có xác nhận trước gộp và giữ lịch sử nguồn |
| 3. Truy vết yêu cầu đến ca nghiệm thu và bằng chứng thực tế | Có mã yêu cầu, bộ thử, hiện vật hoặc phần cần chạy; đối chiếu hai khách, chín tương tác và quyền trên tìm kiếm, báo cáo; phân biệt bằng chứng đề cho với kế hoạch mới |
| 4. Giải thích lựa chọn, rủi ro và cách đo sau thay đổi | Tính đúng 198/201 triệu, không cộng lặp hoặc bỏ tùy chỉnh; khuyến nghị dựa điều kiện bắt buộc, nêu việc xác minh và cách đối chiếu sau di chuyển |

Tổng tối đa là tám điểm, nhưng điểm tổng không bù cho lỗi kiểm soát. **Không chấp nhận lời giải cho phép gộp nhầm khách**, dù các phần khác được điểm cao. Yêu cầu người học sửa quy tắc và chạy lại đúng ca đã để lọt sai sót, chẳng hạn KH-01/KH-02 cùng LH-77 nhưng khác khách.

Nguyên tắc chấm này cũng không chấp nhận những lời giải cho phép hoàn tiền trùng, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền trong các bài tương ứng. Các trường hợp đó không phải dữ liệu để cộng vào ca CRM này.

## 16. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Gộp theo mã liên hệ duy nhất | Nhiều khách có thể dùng chung đầu mối | Dùng ý nghĩa mã thành viên và xác nhận có kiểm soát |
| Chỉ gộp các hồ sơ có cùng liên hệ | Có thể bỏ cặp cùng khách nhưng khác liên hệ | Kiểm tra đúng khóa định danh khách trong bộ dữ liệu |
| Đánh dấu A gộp bằng tùy chỉnh chỉ vì đã gồm trong giá | Chi phí không nói rõ cơ chế của từng chức năng | Ghi cơ chế chưa được nêu, giữ riêng trạng thái đã thử |
| Ghi B đạt vì sẽ viết thêm | Kế hoạch chưa phải kết quả chạy | Gap hiện tại, tùy chỉnh dự kiến chưa kiểm chứng |
| Thêm nút duyệt nhưng giữ tự gộp sai | Không sửa căn cứ nhận diện và thời điểm thay dữ liệu | Chạy lại cùng bộ trường hợp đúng, sai và chưa xác nhận |
| Chỉ đếm hai khách đích | Gộp nhầm vẫn có thể ra đúng số lượng | Kiểm tra khách nào, ánh xạ nguồn nào và lịch sử nào |
| Chỉ đếm chín tương tác | Mất một và nhân đôi một có thể giữ tổng | So tập mã và liên kết về đúng khách |
| Chỉ thử quyền quản lý vùng | Không chứng minh giới hạn của từng chi nhánh | Thử đủ ba vai trò trên tìm kiếm và báo cáo xuất |
| Dùng chi phí B = 171 để so A = 198 | Bỏ phần tùy chỉnh bổ sung theo đề | Tính B = 201 trong phạm vi yêu cầu |
| Ghi đã chạy tất cả ca nghiệm thu | Đề chỉ cung cấp bằng chứng tổng hợp, chưa có mọi hiện vật mới | Phân biệt kết quả được cung cấp với ca cần thực hiện tiếp |

## 17. Hồ sơ bàn giao của hoạt động Fit-Gap

Một bộ hồ sơ gọn nhưng kiểm tra lại được gồm:

1. Phạm vi quy trình bán hàng và các vai trò liên quan.
2. Danh sách yêu cầu, quy tắc nhận diện khách và hai điều kiện bắt buộc.
3. Ma trận A/B tách cách đáp ứng với trạng thái bằng chứng.
4. Bộ dữ liệu nguồn, ánh xạ đích, danh sách mã tương tác và kế hoạch chạy cùng bộ thử.
5. Kết quả kiểm tra quyền trên tìm kiếm và báo cáo, trước và sau di chuyển.
6. Bảng chi phí ba năm cùng điều kiện giá cần xác nhận.
7. Khuyến nghị, rủi ro còn lại, trách nhiệm và điều kiện kiểm tra lại.

Ma trận có giá trị khi người khác lần được từ một yêu cầu tới ca nghiệm thu, bằng chứng và lý do kết luận. Với ca này, việc đó giúp giữ đúng ranh giới giữa dùng chung danh mục và xem dữ liệu, giữa phát hiện ứng viên và quyền gộp, giữa lời hứa tùy chỉnh và khả năng đã được kiểm chứng.
