# Xác nhận quy tắc, ngoại lệ và chỉ số ngành với chuyên gia nghiệp vụ

Chuyên gia nghiệp vụ giúp BA hiểu ý nghĩa của thuật ngữ, cách tổ chức vận hành và những trường hợp không thể suy ra từ một quy trình tổng quan. Tuy nhiên, một lời giải thích trong cuộc họp chưa tự trở thành quy tắc đã được chấp thuận. BA cần xác định nguồn, phạm vi, thời điểm áp dụng, thẩm quyền và bằng chứng xác nhận.

Trong chương Bối cảnh kinh doanh của module BUSINESS_ANALYSIS, bài này hướng dẫn làm việc với chuyên gia nghiệp vụ để chuyển tri thức thành quy tắc rõ, ngoại lệ có giới hạn và chỉ số có định nghĩa dùng được. Kết quả là đầu vào cho BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị sau thay đổi.

Sau bài học, bạn có thể:

- Chọn chuyên gia phù hợp với câu hỏi và phân biệt hiểu biết với quyền quyết định.
- Dùng ví dụ, phản ví dụ và trường hợp biên để xác nhận quy tắc.
- Phân loại ngoại lệ mà không hợp thức hóa cách làm tùy tiện.
- Xác nhận ý nghĩa và cách tính chỉ số trước khi dùng để so sánh hoặc đặt mục tiêu.
- Lưu lại kết quả xác nhận có nguồn, phiên bản và các câu hỏi còn mở.

## 1. Chuyên gia nghiệp vụ xác nhận điều gì?

Chuyên gia nghiệp vụ, thường được gọi là **SME — Subject Matter Expert**, có hiểu biết sâu về một lĩnh vực hoặc hoạt động. Họ có thể hiểu quy định, nghiệp vụ vận hành, cấu trúc dữ liệu hoặc những tình huống hiếm mà tài liệu chưa ghi rõ.

Không nên mặc định một người trả lời được mọi loại câu hỏi:

| Cần xác nhận | Người có thể cung cấp tri thức | Điều phải kiểm tra thêm |
|---|---|---|
| Cách xử lý thực tế | Người vận hành có kinh nghiệm | Cách làm đó có đúng quy định đang áp dụng không? |
| Quy tắc phải tuân theo | Chủ quy trình hoặc người quản lý quy tắc | Người này có quyền xác nhận hoặc thay đổi cho phạm vi đang xét không? |
| Ý nghĩa dữ liệu | Người hiểu nguồn tạo dữ liệu và người vận hành | Trường dữ liệu có phản ánh đúng sự kiện nghiệp vụ không? |
| Định nghĩa chỉ số | Chủ chỉ số và người tạo báo cáo | Có cùng phạm vi, công thức và thời điểm chốt không? |
| Hành vi hệ thống | Người phát triển, vận hành hệ thống hoặc tích hợp | Hành vi hiện tại có phải hành vi mong muốn hay là hạn chế cần sửa? |

Một chuyên gia có thể giữ nhiều vai trò, nhưng cần làm rõ họ đang phát biểu với tư cách nào. Người dùng biết điều thường xảy ra chưa chắc có quyền phê duyệt ngoại lệ. Người quản lý có quyền quyết định chưa chắc nắm mọi chi tiết dữ liệu.

BA chịu trách nhiệm làm rõ và đối chiếu thông tin trong phạm vi được giao; BA không tự thay chuyên gia hay người có thẩm quyền ban hành quy tắc.

## 2. Phân biệt dữ kiện, quy tắc, ngoại lệ và đề xuất

### 2.1. Quy tắc không phải mọi câu mô tả công việc

**Quy tắc nghiệp vụ** là phát biểu định hướng hoặc ràng buộc hành vi, quyết định hay cấu trúc thông tin nghiệp vụ. Ví dụ: chỉ phiếu có số tiền là số nguyên dương và đủ chứng từ mới được chọn cấp duyệt.

“Nhân viên thường gửi phiếu vào cuối ngày” là nhận định về hành vi hiện tại. “Có thể thêm thông báo nhắc việc” là đề xuất giải pháp. Hai câu này có thể liên quan đến phân tích nhưng không tự trở thành quy tắc.

Khi chuyên gia nói “luôn”, “thường”, “tùy trường hợp” hoặc “như cũ”, cần hỏi điều kiện cụ thể. Những từ này có thể che các cách hiểu khác nhau.

### 2.2. Ngoại lệ cần được phân loại

| Loại tình huống | Cách hiểu | Việc BA cần làm |
|---|---|---|
| Nhánh nghiệp vụ đã có điều kiện rõ | Một phần hợp lệ của quy trình, dù không xảy ra thường xuyên | Mô tả điều kiện, hành vi và trách nhiệm |
| Ngoại lệ được cho phép | Có cơ chế khác quy trình thông thường trong giới hạn xác định | Xác nhận căn cứ, người quyết định, phạm vi và dấu vết cần lưu |
| Dữ liệu không hợp lệ | Đầu vào không đáp ứng điều kiện | Xác định kết quả xử lý, không coi là quyền bỏ qua quy tắc |
| Lỗi kỹ thuật hoặc thiếu thông tin | Chưa thể xác định hoặc hoàn tất kết quả | Làm rõ trạng thái, đối soát và cách chuyển xử lý |
| Cách làm tạm hoặc vi phạm | Thực tế có người thực hiện nhưng chưa có căn cứ cho phép | Ghi nhận hiện trạng, tác động và đề nghị quyết định; không ghi như quy tắc hợp lệ |

Một tình huống ít gặp chưa chắc là ngoại lệ. Ngược lại, lời nói “cứ xử lý linh động” chưa đủ để đặc tả một ngoại lệ. Cần biết ai được làm gì, khi nào, trong giới hạn nào và bằng chứng nào chứng minh đã được phép.

## 3. Chuẩn bị trước buổi xác nhận

### 3.1. Khoanh vùng câu hỏi và nguồn

Chuẩn bị một danh sách ngắn gồm các quy tắc cần xác nhận, nguồn đang có, điểm mâu thuẫn và ví dụ cần chuyên gia giải thích. Không dùng cuộc họp để đọc nguyên tài liệu dài rồi hỏi “có đúng không?”.

Với mỗi quy tắc, có thể dùng cấu trúc:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Mã và phát biểu | Một phát biểu đủ rõ để tham chiếu |
| Điều kiện áp dụng | Đối tượng, trạng thái và phạm vi |
| Kết quả hoặc ràng buộc | Điều phải xảy ra hoặc không được xảy ra |
| Nguồn | Tài liệu, quyết định, quan sát hoặc người cung cấp |
| Hiệu lực | Thời điểm và phạm vi áp dụng nếu có |
| Trạng thái | Đã xác nhận, đề xuất, còn mâu thuẫn hoặc chờ trả lời |
| Ví dụ kiểm tra | Trường hợp đúng, sai và biên |
| Người xác nhận | Vai trò và thẩm quyền cần có |

Không cần mọi quy tắc đều thành một biểu mẫu riêng. Có thể dùng bảng chung hoặc kho quản lý phù hợp, miễn không mất nguồn và trạng thái.

### 3.2. Chọn ví dụ có khả năng làm lộ chỗ thiếu

Ví dụ nên bao gồm:

- Trường hợp thông thường đáp ứng đủ điều kiện.
- Giá trị ngay dưới, đúng và ngay trên ngưỡng.
- Thiếu điều kiện tiên quyết.
- Dữ liệu thiếu, sai kiểu hoặc ngoài phạm vi.
- Hai điều kiện cùng xuất hiện và có thể gây hiểu khác thứ tự.
- Tình huống chuyên gia nói cần xử lý khác, nhưng chưa rõ căn cứ.

Không hỏi nhiều biến cùng lúc nếu điều đó khiến khó xác định nguyên nhân của kết quả. Có thể bắt đầu bằng một điều kiện thay đổi, sau đó kết hợp để kiểm tra tính nhất quán.

### 3.3. Chuẩn bị chỉ số theo cấu phần

Với mỗi chỉ số, cần biết câu hỏi kinh doanh, đơn vị đo, tử số và mẫu số nếu có, thời điểm, nguồn và cách xử lý dữ liệu thiếu. Nếu dùng một chỉ số phổ biến trong ngành, vẫn phải hỏi tổ chức đang sử dụng định nghĩa nào.

Tên giống nhau không bảo đảm cách tính giống nhau. Một chỉ số “giao đúng hạn” có thể dùng thời điểm dự kiến, thời điểm cam kết hoặc mốc được cập nhật sau thay đổi. Không so sánh kết quả khi chưa biết các định nghĩa có tương thích không.

## 4. Thực hiện xác nhận bằng tình huống cụ thể

### 4.1. Bắt đầu từ ý nghĩa nghiệp vụ

Có thể hỏi theo trình tự:

1. Quy tắc nhằm bảo đảm điều gì, đối với đối tượng nào?
2. Điều kiện cần và điều kiện đủ là gì?
3. Nếu điều kiện không đạt thì kết quả nào đúng?
4. Có trường hợp được làm khác không, căn cứ và quyền quyết định là gì?
5. Khi dữ kiện thay đổi theo thời gian, quy tắc nào áp dụng?
6. Bằng chứng nào giúp người khác xác nhận đã thực hiện đúng?

Hỏi “có đúng không?” thường dễ nhận được đồng ý chung. Hỏi “với phiếu này, bước tiếp theo là gì và vì sao?” giúp kiểm tra cách hiểu thực sự.

### 4.2. Dùng phản ví dụ và diễn giải lại

Sau khi chuyên gia giải thích, BA diễn giải ngắn bằng lời của mình rồi đưa một trường hợp gần giống nhưng thay đổi điều kiện trọng yếu. Nếu kết quả không nhất quán, cần tìm nguyên nhân trước khi ghi nhận đã xác nhận.

Ví dụ, sau câu “từ 20 triệu thuộc giám đốc”, hãy hỏi tiếp “25 triệu nhưng thiếu chứng từ thì đã chọn giám đốc chưa?”. Câu hỏi thứ hai kiểm tra điều kiện tiên quyết, không chỉ lặp lại ngưỡng tiền.

### 4.3. Xử lý khác biệt giữa chuyên gia

Khi hai người trả lời khác nhau:

- Ghi hai cách hiểu cùng điều kiện và nguồn, không tự gộp thành một câu mơ hồ.
- Kiểm tra có khác phạm vi, thời điểm, loại hồ sơ hoặc vai trò không.
- Đối chiếu quyết định hoặc nguồn hiện hành nếu được cung cấp.
- Xác định người có quyền giải quyết phần mâu thuẫn.
- Đánh dấu nội dung chưa được phép dùng như quy tắc đã chốt và ghi tác động lên công việc tiếp theo.

Không biểu quyết theo số người nếu nội dung cần thẩm quyền nghiệp vụ. Cũng không chọn ý kiến của người nói tự tin hơn. Một bất đồng có thể cho thấy quy tắc thực sự chưa được ban hành, cần quyết định mới thay vì chỉ cần “giải thích lại”.

## 5. Ví dụ xác nhận quy tắc phiếu đề nghị chi

### 5.1. Dữ kiện giả lập đã cho

- **Trước tiên kiểm tra số tiền phải là số nguyên dương.**
- Nếu hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
- Phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng**, do trưởng bộ phận duyệt.
- Phiếu hợp lệ và đủ chứng từ, **từ 20.000.000 đồng**, do giám đốc duyệt.
- Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Các quy tắc này là chuẩn của bài tập. Bài không cho phép tự thêm ngoại lệ bỏ qua chứng từ hoặc đổi ngưỡng. Danh mục chứng từ, cách báo lỗi và cơ chế gửi lại sau bổ sung chưa được cung cấp, nên cần xác nhận nếu đi vào đặc tả chi tiết.

### 5.2. Bộ câu hỏi và kết quả mong muốn

| Câu hỏi đưa cho chuyên gia | Kết quả theo dữ kiện bài tập | Ý nghĩa kiểm tra |
|---|---|---|
| Số tiền 0, dù đủ chứng từ, có được chọn cấp không? | Không; chưa vượt qua kiểm tra số nguyên dương | Điều kiện tiên quyết |
| Số tiền 19.999.999 đồng, đủ chứng từ, cấp nào duyệt? | Trưởng bộ phận | Ngay dưới ngưỡng |
| Số tiền đúng 20.000.000 đồng, đủ chứng từ, cấp nào duyệt? | Giám đốc | Ngưỡng có bao gồm giá trị bằng |
| Số tiền 25.000.000 đồng, thiếu chứng từ, đã chọn cấp chưa? | Chưa; trả lại bổ sung | Thứ tự kiểm tra |
| Số tiền 20.000.000,5 đồng, đủ chứng từ, có làm tròn rồi giao không? | Không; giá trị không phải số nguyên | Không biến dữ liệu sai thành hợp lệ |

Dấu phẩy trong 20.000.000,5 biểu thị phần thập phân. Giá trị thiếu, âm hoặc không phải số nguyên dương cũng chưa đủ điều kiện chuyển duyệt.

### 5.3. Ngoại lệ được đề nghị không tự thành quy tắc

Giả sử một người vận hành nói: “Phiếu khẩn thì cứ chuyển trước rồi bổ sung sau.” BA cần ghi đây là **cách làm hoặc đề xuất cần kiểm tra**, vì nó xung đột với dữ kiện đã cho.

Cần hỏi: thế nào là khẩn, có căn cứ cho phép không, ai được quyết định, đã xảy ra ở đâu và có dấu vết gì? Trong bài tập hiện tại, kết quả vẫn là trả lại bổ sung trước chọn cấp. Không ghi một nhánh “khẩn” như ngoại lệ hợp lệ chỉ vì có người nhắc đến.

Nếu một tổ chức thật quyết định thay đổi quy tắc, phải quản lý như thay đổi có thẩm quyền, hiệu lực và tác động lên mô hình, đặc tả, tiêu chí nghiệm thu cùng phép đo. Việc khảo sát hiện trạng không tự tạo quyền thay đổi.

## 6. Xác nhận chỉ số ngành và chỉ số vận hành

### 6.1. Tên chỉ số chỉ là điểm bắt đầu

Các thuật ngữ như thời gian xử lý, tỷ lệ sai, tỷ lệ hoàn hoặc giao đúng hạn có thể quen thuộc trong một ngành, nhưng cách tính còn tùy mục đích và nguồn. Khi chuyên gia viện dẫn mức tham chiếu của ngành, cần kiểm tra:

- Nguồn nào, kỳ công bố nào và nhóm tổ chức nào?
- Đối tượng, đơn vị, kỳ đo và cách chọn mẫu có giống phạm vi đang xét không?
- Công thức và điều kiện loại trừ có tương thích không?
- Đó là số quan sát, mục tiêu hay yêu cầu bắt buộc?
- Có điều kiện bối cảnh nào khiến so sánh trực tiếp không phù hợp?

Không gọi một con số là “chuẩn ngành” chỉ vì được nhắc trong cuộc họp. Nếu chưa được cung cấp nguồn, ghi là thông tin cần kiểm chứng. Bài này không đặt một mức chuẩn ngành cụ thể.

### 6.2. Thẻ định nghĩa chỉ số

| Nội dung | Ví dụ câu hỏi cần chuyên gia và người quản lý dữ liệu trả lời |
|---|---|
| Mục đích | Chỉ số hỗ trợ quyết định nào và ai sử dụng? |
| Đối tượng và đơn vị | Đếm phiếu, lượt giao, yêu cầu hay giao dịch? |
| Công thức | Tử số, mẫu số và đơn vị thời gian là gì? |
| Điều kiện đưa vào | Trạng thái, nhóm hồ sơ, kỳ đo và thời điểm chốt nào? |
| Nguồn | Dữ liệu nào phản ánh sự kiện cần đo và ai sở hữu? |
| Dữ liệu thiếu hoặc trùng | Bản ghi nào chưa tính được; khóa nào nhận diện lặp? |
| Mục tiêu | Ai xác nhận mức chấp nhận và dựa trên dữ liệu nền nào? |
| Giới hạn | Chỉ số chưa cho biết điều gì? |

Một người có thể xác nhận ý nghĩa nghiệp vụ nhưng cần người khác kiểm tra nguồn có đủ dữ liệu hay không. Hai nội dung phải cùng khớp trước khi báo cáo được dùng để quyết định.

### 6.3. Hai định nghĩa làm việc cho tình huống phiếu chi

**Thời gian chờ lượt giao đầu tiên** là thời điểm người được giao bắt đầu xử lý trừ thời điểm lượt đó được giao, theo thời gian trôi qua. Lượt chưa bắt đầu xử lý phải báo riêng tuổi chờ đến thời điểm quan sát; chưa có thời gian chờ hoàn tất.

**Tỷ lệ sai cấp khi giao lần đầu** là số phiếu hợp lệ, đủ chứng từ có cấp giao lần đầu khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã được giao lần đầu trong cùng tập đo, nhân 100%.

Theo các định nghĩa này:

- Phiếu số tiền sai hoặc thiếu chứng từ, chưa giao, không thuộc mẫu số tỷ lệ sai cấp.
- Mỗi phiếu chỉ tính một lần cho chỉ số giao đầu tiên.
- Mẫu số bằng 0 thì báo chưa có dữ liệu để tính, không mặc định 0%.
- Thời gian bổ sung hồ sơ không tự được tính vào chờ tại cấp duyệt.
- Nếu giao sai rồi giao lại, thời gian đến khi đúng người xử lý cần một chỉ số hoặc dữ liệu bổ sung; không suy ra từ lượt đầu.

Đây là định nghĩa làm việc của bài học, cần được xác nhận với mục đích và nguồn dữ liệu trong một nhiệm vụ thật. Mức thời gian hay tỷ lệ mục tiêu chưa được cho, nên không tự bổ sung như cam kết.

## 7. Ghi kết quả xác nhận để sử dụng tiếp

Một bản ghi sau buổi làm việc nên có:

- Phạm vi và ngày trao đổi; người tham gia cùng vai trò xác nhận.
- Các quy tắc đã thống nhất, nguồn và thời điểm áp dụng nếu có.
- Các ví dụ đã dùng để kiểm tra cách hiểu.
- Ngoại lệ được phép và căn cứ; tình huống chỉ là hiện trạng hoặc đề xuất phải được phân biệt.
- Định nghĩa chỉ số, nguồn dữ liệu và phần chưa kiểm chứng được.
- Bất đồng hoặc câu hỏi mở, người xử lý và tác động lên phần việc tiếp theo.
- Trạng thái của bản ghi: cần phản hồi, đã xác nhận hoặc được chấp nhận có điều kiện.

Gửi bản ghi không tự chứng minh đã được xác nhận. Phải biết người nhận có thẩm quyền với nội dung nào và phản hồi nào thể hiện chấp nhận. Nếu chỉ một phần được xác nhận, không gắn trạng thái hoàn tất cho toàn bộ.

### Chuyển sang sản phẩm BA khác

| Kết quả xác nhận | Sản phẩm dùng tiếp | Điểm kiểm tra nhất quán |
|---|---|---|
| Thứ tự kiểm tra và nhánh trả lại | BPMN hoặc diễn giải quy trình | Chưa chọn cấp khi số tiền sai hoặc hồ sơ thiếu |
| Điều kiện và kết quả duyệt | Bảng quyết định hoặc DMN | Đúng ngưỡng, đúng điều kiện tiên quyết và kiểu dữ liệu |
| Ví dụ cốt lõi và ngoại lệ hợp lệ | Tiêu chí nghiệm thu | Có đầu vào và kết quả quan sát được |
| Định nghĩa chỉ số và nguồn | Truy vấn đối soát, báo cáo, kế hoạch đo | Đúng đơn vị dòng, khóa và tập đo |
| Câu hỏi mở | Kế hoạch khảo sát và quyết định | Không bị mất khi chuyển người hoặc chuyển giai đoạn |

## 8. Thực hành: xử lý phát biểu của chuyên gia

### Đề bài

Dùng các quy tắc phiếu chi ở phần 5. Trong một buổi làm việc giả lập, bạn ghi được:

| Mã | Phát biểu |
|---|---|
| S01 | Người vận hành: “Có lúc tôi chuyển phiếu 25 triệu thiếu chứng từ cho giám đốc trước vì người đề nghị nói gấp” |
| S02 | Chuyên gia quy trình: “Phiếu đúng 20 triệu và đủ chứng từ thuộc giám đốc” |
| S03 | Người tạo báo cáo: “Tôi đếm các dòng giao việc để tính số phiếu, nhưng chưa kiểm tra một phiếu có nhiều dòng không” |
| S04 | Một quản lý: “Thời gian chờ phải dưới 10 phút, tôi nhớ bên khác đang dùng mức đó” |
| S05 | Nhóm dữ liệu: “Có thời điểm giao và bắt đầu xử lý, nhưng chưa biết dữ liệu có đủ các phiếu còn chờ không” |
| S06 | Chưa có người xác nhận danh mục chứng từ hoặc cơ chế ủy quyền |

Nhật ký mẫu cùng một ngày, cùng múi giờ:

| Phiếu | Số tiền, đồng | Đủ chứng từ | Cấp giao đầu tiên | Giao | Bắt đầu xử lý |
|---|---:|---|---|---|---|
| P01 | 19.000.000 | Có | Trưởng bộ phận | 09:00 | 09:15 |
| P02 | 20.000.000 | Có | Trưởng bộ phận | 09:05 | 09:25 |
| P03 | 25.000.000 | Không | Chưa giao | — | — |
| P04 | 0 | Có | Chưa giao | — | — |
| P05 | 21.000.000 | Có | Giám đốc | 09:10 | 09:40 |

Mỗi phiếu có đúng một dòng trong mẫu; không có bản ghi trùng. Mẫu chỉ dùng luyện tính, không đại diện toàn kỳ.

Hãy thực hiện:

1. Phân loại S01–S06 thành dữ kiện hiện trạng, xác nhận phù hợp dữ kiện, đề xuất, vấn đề dữ liệu hoặc câu hỏi mở.
2. Nêu câu hỏi tiếp theo và vai trò có thể xác nhận cho từng điểm quan trọng.
3. Xác định cấp chuẩn hoặc kết quả đúng của P01–P05.
4. Tính hai chỉ số theo định nghĩa trong bài; nêu mẫu số.
5. Viết một bản ghi quyết định ngắn, chỉ rõ nội dung đã có căn cứ và nội dung chưa được xác nhận.
6. Giải thích vì sao chưa thể dùng 10 phút làm chuẩn nghiệm thu hoặc chuẩn ngành.

### Tự đối chiếu: xử lý phát biểu

| Phát biểu | Cách xử lý phù hợp |
|---|---|
| S01 | Lời kể về hiện trạng có dấu hiệu vi phạm thứ tự; cần bằng chứng và nguồn cho phép nếu có. Không ghi thành ngoại lệ hợp lệ |
| S02 | Phù hợp quy tắc đã cho; cần ghi người xác nhận và phạm vi nếu dùng trong hồ sơ thật |
| S03 | Vấn đề đơn vị dòng và khả năng đếm trùng; cần kiểm tra khóa, lịch sử giao và công thức |
| S04 | Đề xuất mức mục tiêu kèm thông tin tham chiếu chưa có nguồn; chưa phải chỉ tiêu hoặc chuẩn ngành đã xác nhận |
| S05 | Dữ liệu có một phần trường cần thiết nhưng tính đầy đủ chưa rõ; cần đối chiếu tổng thể và phiếu đang chờ |
| S06 | Câu hỏi mở có thể ảnh hưởng đặc tả kiểm tra hồ sơ và xác định người duyệt |

Với S01, cần trao đổi với chủ quy trình hoặc người có quyền quản lý ngoại lệ, đồng thời đối chiếu trường hợp thực tế. Với S03 và S05, cần người hiểu nguồn dữ liệu cùng chủ chỉ số. Với S04, cần nguồn tham chiếu, định nghĩa, nhóm so sánh và người có quyền chấp thuận mục tiêu.

### Tự đối chiếu: quy tắc và chỉ số

P01 thuộc trưởng bộ phận và được giao đúng. P02 thuộc giám đốc, nên giao đầu tiên cho trưởng bộ phận là sai cấp. P03 thiếu chứng từ nên trả lại bổ sung, chưa chọn cấp. P04 không có số tiền nguyên dương nên chưa chuyển duyệt. P05 thuộc giám đốc và được giao đúng.

```text
Tập đo: P01, P02, P05
Thời gian chờ: 15, 20, 30 phút
Trung bình = (15 + 20 + 30) / 3 ≈ 21,67 phút
Tỷ lệ sai cấp khi giao lần đầu = 1 / 3 × 100% ≈ 33,33%
```

P03 và P04 không thuộc mẫu số vì chưa đủ điều kiện giao duyệt. P02 vẫn thuộc tập đo chờ lượt đầu theo định nghĩa, nhưng số liệu đó chưa phản ánh thời gian đến khi đúng người có thẩm quyền bắt đầu xử lý.

Không dùng kết quả mẫu để kết luận tỷ lệ toàn kỳ. S05 còn cho thấy dữ liệu phiếu đang chờ cần kiểm tra trước khi báo cáo tình hình vận hành.

### Tự đối chiếu: bản ghi xác nhận mẫu

Một bản ghi ngắn có thể nêu: quy tắc phân cấp dùng ngưỡng từ 20 triệu đồng; thiếu chứng từ trả lại trước chọn cấp; không chấp nhận nhánh “khẩn” nếu chưa có căn cứ thay đổi hợp lệ. Ba phiếu đủ điều kiện trong mẫu có một phiếu sai cấp và chờ trung bình khoảng 21,67 phút.

Phần còn mở gồm danh mục chứng từ, quyền xác nhận, cơ chế ủy quyền nếu cần trong phạm vi, tính đầy đủ dữ liệu, cách nhận diện lượt giao và căn cứ cho mục tiêu thời gian. Ghi người phụ trách làm rõ từng mục và phần đặc tả chịu ảnh hưởng.

Mức 10 phút chưa thể dùng làm chuẩn vì mới là lời nhớ lại về một nơi khác, không có nguồn, công thức, phạm vi hoặc quyết định chấp nhận. Ngay cả khi có nguồn hợp lệ, vẫn phải kiểm tra khả năng so sánh và sự phù hợp với tổ chức trước khi chọn làm mục tiêu.

## 9. Kiểm tra trước khi đưa nội dung vào đặc tả

- Quy tắc đã có điều kiện, kết quả, phạm vi và nguồn chưa?
- Người cung cấp tri thức và người có quyền xác nhận đã được phân biệt chưa?
- Các giá trị biên và điều kiện tiên quyết đã được thử bằng ví dụ chưa?
- Ngoại lệ hợp lệ có được tách khỏi cách làm tạm hoặc vi phạm không?
- Chỉ số đã có đơn vị, công thức, tập đo, nguồn và xử lý dữ liệu thiếu chưa?
- Thông tin tham chiếu ngành có nguồn và điều kiện so sánh rõ không?
- Câu hỏi mở và bất đồng có người phụ trách, tác động và quyết định tiếp theo chưa?

Xác nhận với chuyên gia là một vòng làm rõ có bằng chứng, không chỉ là xin một lời đồng ý. Khi quy tắc, ngoại lệ và chỉ số được diễn đạt cùng nguồn và phạm vi rõ, các bước mô hình hóa, đặc tả, nghiệm thu và đo giá trị mới có cơ sở dùng chung.