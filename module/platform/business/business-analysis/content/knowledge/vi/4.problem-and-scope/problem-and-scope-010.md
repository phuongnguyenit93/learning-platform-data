# Thống nhất phạm vi khám phá và điều kiện điều chỉnh phạm vi

Khám phá giúp nhóm hiểu đúng vấn đề và giảm phần chưa chắc chắn trước một quyết định. Nếu không thống nhất ranh giới, hoạt động này có thể mở rộng liên tục theo mỗi cuộc phỏng vấn. Nếu giữ ranh giới quá cứng, nhóm lại có thể bỏ qua bằng chứng cho thấy vấn đề ban đầu được hiểu sai. BA cần một thỏa thuận đủ rõ để tập trung và đủ linh hoạt để cập nhật khi có lý do.

Trong module BUSINESS_ANALYSIS, phạm vi khám phá liên kết khảo sát nhu cầu, quan sát quy trình, kiểm tra quy tắc, dữ liệu và phương án. Nó chuẩn bị đầu vào cho BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị. Khám phá không tự đồng nghĩa cam kết xây mọi khả năng được nhắc tới.

Sau bài học, bạn có thể:

- Xác định câu hỏi, ranh giới, bằng chứng và quyết định của một đợt khám phá.
- Đặt điều kiện dừng, tiếp tục hoặc điều chỉnh theo mức hiểu biết.
- Phân biệt phát hiện cần làm rõ trong phạm vi với mở rộng sang vấn đề mới.
- Ghi nhận thay đổi và tác động để người có thẩm quyền ra quyết định.

## 1. Phạm vi khám phá là gì?

**Phạm vi khám phá** xác định nhóm cần tìm hiểu điều gì, với đối tượng và nguồn nào, ở mức đủ để hỗ trợ một quyết định cụ thể. Đầu ra có thể là kết luận, giả thuyết đã được kiểm tra, vấn đề được định nghĩa lại, phương án hoặc kế hoạch khảo sát tiếp.

| Nội dung | Phạm vi khám phá | Phạm vi triển khai |
|---|---|---|
| Trọng tâm | Câu hỏi và phần chưa biết | Khả năng hoặc thay đổi đã được chọn để thực hiện |
| Cam kết chính | Cách thu thập bằng chứng, đầu ra và mốc xem xét | Hành vi, dữ liệu, tích hợp và điều kiện nghiệm thu |
| Kết quả có thể có | Tiếp tục, đổi hướng, thu hẹp, mở rộng có điều kiện hoặc dừng | Sản phẩm hoặc quy trình đáp ứng phần đã thống nhất |
| Ví dụ | Kiểm tra vì sao phiếu bị giao sai cấp và có đủ dữ liệu đo chờ không | Thực hiện kiểm tra, trả lại và giao cấp theo quy tắc đã xác nhận |

Khám phá có thể gồm bản mẫu hoặc kiểm tra dữ liệu nhỏ để học thêm. Việc tạo bản mẫu chưa tự xác nhận giao diện cuối cùng; một truy vấn thử chưa tự thành báo cáo vận hành.

### Tìm hiểu một phần không tự cam kết xây phần đó

BA có thể cần biết dữ liệu đi từ duyệt sang thanh toán để hiểu tác động hoặc ranh giới, trong khi đợt hiện tại chỉ quyết định có nên cải tiến tiếp nhận và giao duyệt. Cần phân biệt việc khảo sát giao tiếp với việc nhận thêm toàn bộ chức năng thanh toán.

Ngược lại, không nên lấy câu “ngoài phạm vi” để bỏ một phụ thuộc bắt buộc. Nếu mục tiêu là đo thời gian chờ từ giao đến bắt đầu xử lý, nhóm phải xác định nguồn của mốc bắt đầu dù nó nằm ở hệ thống khác.

## 2. Bắt đầu từ quyết định và phần chưa chắc chắn

Một yêu cầu như “khám phá quy trình phiếu chi” quá rộng. Có thể làm rõ thành:

> Cần xác định điểm gây giao sai cấp, khả năng đo thời gian chờ và phạm vi cải tiến phù hợp, để người có thẩm quyền quyết định bước tiếp theo đối với quy trình tiếp nhận đến giao duyệt.

Sau đó tách các câu hỏi:

- Hiện tượng giao sai xuất hiện trong những trường hợp nào?
- Các bên hiểu quy tắc và thứ tự kiểm tra có nhất quán không?
- Phiếu thiếu chứng từ được trả lại ra sao?
- Dữ liệu có phản ánh cấp giao lần đầu và các mốc cần đo không?
- Có thể giải quyết nhu cầu bằng quy trình và công cụ hiện có đến đâu?

Mỗi câu hỏi phải liên hệ với quyết định. Nếu câu trả lời không thể làm thay đổi lựa chọn, phạm vi hoặc cách kiểm chứng, cần xem lại mức ưu tiên của nó.

### Phân biệt ba mức chưa biết

| Mức chưa biết | Ví dụ | Cách xử lý trong khám phá |
|---|---|---|
| Thiếu dữ kiện | Chưa biết nhật ký có lưu mốc bắt đầu xử lý không | Kiểm tra nguồn, cấu trúc và dữ liệu mẫu |
| Chưa thống nhất ý nghĩa hoặc quy tắc | Các nhóm hiểu khác “đủ chứng từ” | Làm rõ thuật ngữ, ví dụ và thẩm quyền xác nhận |
| Chưa biết tác động của một lựa chọn | Chưa biết hướng dẫn mới có giảm lượt bổ sung không | Thiết kế thử nghiệm hoặc quan sát phù hợp, nêu giả thuyết và giới hạn |

Ba loại này có thể đòi hỏi thời gian và kỹ thuật khác nhau. Không dùng một cuộc họp đồng thuận thay cho kiểm tra dữ liệu, cũng không dùng số dòng nhật ký thay cho quyết định về quy tắc.

## 3. Lập thỏa thuận khám phá ngắn

Một bản thỏa thuận không cần dài nhưng phải trả lời các nội dung sau:

| Thành phần | Nội dung cần thống nhất |
|---|---|
| Lý do và quyết định | Vì sao cần khám phá; ai sẽ dùng kết quả để quyết định điều gì? |
| Câu hỏi ưu tiên | Những phần chưa biết phải giải quyết trong đợt này |
| Ranh giới | Đối tượng, quy trình, vai trò, nguồn, thời gian và các phần giao tiếp |
| Dữ kiện đã có | Quy tắc, nguồn và quyết định được dùng làm căn cứ |
| Giả thuyết | Cách giải thích hoặc hướng đáp ứng cần kiểm chứng |
| Cách thu thập bằng chứng | Phỏng vấn, quan sát, hồ sơ, dữ liệu, bản mẫu hoặc cách kết hợp |
| Kết quả bàn giao | Phát hiện, nguồn, mô hình mức phù hợp, câu hỏi mở và đề xuất bước tiếp |
| Giới hạn nguồn lực và mốc | Thời gian thực hiện, đầu mối và các điều kiện sẵn sàng |
| Điều kiện kết thúc | Khi nào đủ căn cứ cho quyết định; xử lý thế nào nếu vẫn thiếu |
| Điều kiện điều chỉnh | Dấu hiệu nào khiến phải xem lại phạm vi và ai có quyền quyết định |

Không điền dữ kiện chưa biết bằng giả định im lặng. Ví dụ, nếu chưa có quyền truy cập dữ liệu, đó là phụ thuộc phải giải quyết; không viết kế hoạch như thể đã có nguồn đầy đủ.

### Đầu ra tối thiểu có ích

Đợt khám phá nên để lại:

- Phát biểu vấn đề cùng phạm vi và mức bằng chứng.
- Những điều đã xác nhận, điều bị bác bỏ và phần còn chưa biết.
- Nguồn hoặc cách kiểm tra đủ để người khác hiểu căn cứ.
- Các lựa chọn hoặc câu hỏi quyết định tiếp theo.
- Giới hạn, phụ thuộc và đề nghị điều chỉnh nếu có.

Một danh sách các buổi họp đã thực hiện chưa đủ chứng minh mục tiêu khám phá đã đạt.

## 4. Tình huống giả lập: khám phá quy trình phiếu đề nghị chi

### 4.1. Quy tắc đã cho

Dùng đúng các dữ kiện sau trong bài:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không vượt qua bước này.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Các quy tắc này là căn cứ của bài tập. Không đặt giả thuyết rằng phiếu khẩn được bỏ qua chứng từ như một ngoại lệ đã có hiệu lực. Có thể ghi nhận cách làm khác để điều tra hiện trạng, nhưng nó không tự thay đổi quy tắc.

Danh mục chứng từ, người kiểm tra, cách gửi lại sau bổ sung và người có quyền xác nhận chưa được cung cấp. Đây là các câu hỏi cần giải quyết ở mức phù hợp với quyết định đang xét.

### 4.2. Bản thỏa thuận khám phá mẫu

Giả sử một bài tập nhỏ có một đợt khám phá ban đầu trong **ba ngày làm việc**, với người cần trao đổi và dữ liệu mẫu có thể tiếp cận. Đây là giới hạn giả lập để luyện cách ra quyết định, không phải thời lượng chuẩn cho mọi nhiệm vụ.

| Thành phần | Nội dung mẫu |
|---|---|
| Quyết định | Có đủ căn cứ để chọn phạm vi cải tiến tiếp nhận đến giao cấp, hay cần khám phá bổ sung? |
| Q1 | Các điều kiện đầu vào và cấp duyệt được hiểu, áp dụng thế nào? |
| Q2 | Giao sai cấp hoặc trả lại hồ sơ xảy ra trong tình huống nào, với tác động đã biết gì? |
| Q3 | Có thể đo chờ và sai cấp từ nguồn hiện tại không? |
| Trong phạm vi | Tiếp nhận, kiểm tra số tiền, chứng từ, nhánh trả lại, giao lần đầu và dữ liệu liên quan |
| Giao tiếp cần hiểu | Danh mục người giữ vai trò, danh mục chứng từ và nguồn sự kiện bắt đầu xử lý |
| Chưa cam kết xây dựng | Thanh toán ngân hàng, hạch toán, quản lý ngân sách và thay toàn bộ hệ thống |
| Bằng chứng | Đi qua hồ sơ cụ thể, trao đổi với người thực hiện và người xác nhận quy tắc, kiểm tra dữ liệu mẫu |
| Bàn giao | Phát hiện có nguồn, mô hình hoặc bảng quy tắc mức phù hợp, giới hạn dữ liệu và đề xuất bước tiếp |
| Mốc xem xét | Cuối mỗi ngày kiểm tra phát hiện ảnh hưởng phạm vi; cuối ngày 3 đưa ra khuyến nghị cùng phần chưa biết |

Không coi ba ngày là lý do phải kết luận một nguyên nhân duy nhất. Nếu chưa đủ bằng chứng, kết quả phải nói rõ thiếu gì, ảnh hưởng quyết định ra sao và đề xuất cách xử lý cụ thể.

### 4.3. Định nghĩa phép đo để giới hạn đúng câu hỏi dữ liệu

Trong bài tập, dùng:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ đến thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã được giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số của tỷ lệ sai cấp này. Nếu mẫu số bằng 0, báo chưa có dữ liệu để tính. Một phiếu tính một lần cho chỉ số giao đầu tiên; không dùng số dòng lịch sử như số phiếu.

Định nghĩa trên giúp nhóm biết phải kiểm tra những trường và sự kiện nào. Chưa có dữ liệu bắt đầu xử lý thì chưa thể tính đúng thời gian chờ đó. Có thể ghi nhận khoảng thiếu và đề nghị bổ sung dữ liệu, không tự thay mốc rồi giữ nguyên tên chỉ số.

## 5. Đặt điều kiện kết thúc khám phá

Điều kiện kết thúc phải gắn với quyết định và mức tác động, không chỉ là hết lịch hoặc hết câu hỏi.

### 5.1. Khi nào có thể kết thúc ở phạm vi hiện tại?

Có thể kết thúc một đợt khi:

- Các câu hỏi quyết định trọng yếu đã có câu trả lời với nguồn phù hợp.
- Các quy tắc cốt lõi và ranh giới có cách hiểu đủ nhất quán.
- Những giả thuyết ảnh hưởng lựa chọn đã được kiểm tra đến mức cần thiết.
- Phần chưa biết còn lại được nêu rõ, có tác động và cách xử lý.
- Có thể đưa ra lựa chọn tiếp theo hoặc lý do chưa nên tiếp tục.

Không cần đạt chắc chắn tuyệt đối. Tuy nhiên, phần chưa biết làm thay đổi đáng kể kết quả không được che bằng một câu “sẽ làm rõ khi phát triển”.

### 5.2. Khi nào dừng một hướng khảo sát?

Có thể dừng một hướng nếu bằng chứng bác bỏ giả thuyết trong phạm vi, câu hỏi đã đủ rõ, kết quả không còn ảnh hưởng quyết định hoặc chi phí tìm thêm thông tin không tương xứng với giá trị dự kiến. Cần ghi lý do và giới hạn của việc dừng.

Ví dụ, nếu đối soát xác nhận một lỗi chỉ nằm ở một truy vấn báo cáo, chưa có bằng chứng giao dịch sai, không nhất thiết tiếp tục mở rộng ngay sang mọi nghiệp vụ tài chính. Có thể khoanh hướng kiểm tra báo cáo và nêu riêng điều kiện cần xem lại phạm vi.

### 5.3. Hết thời gian mà chưa đủ căn cứ

Không tự kéo dài vô hạn. Tại mốc đã thống nhất, trình bày:

- Điều đã biết và điều chưa biết.
- Quyết định nào vẫn có thể đưa ra, quyết định nào chưa đủ cơ sở.
- Bằng chứng bổ sung có khả năng thay đổi lựa chọn.
- Thời gian, nguồn lực và phụ thuộc cần cho phần tiếp theo.
- Các lựa chọn như thu hẹp, kéo dài có mục tiêu, tách đợt hoặc dừng.

Việc chấp thuận thay đổi cam kết phải theo thẩm quyền của nhiệm vụ. Người dùng kết quả cần thấy một đề nghị cụ thể, không chỉ câu “cần thêm thời gian”.

## 6. Xác định điều kiện điều chỉnh phạm vi

| Dấu hiệu | Câu hỏi cần xem xét | Hướng xử lý có thể phù hợp |
|---|---|---|
| Giả thuyết vấn đề ban đầu bị bác bỏ | Quyết định cần hỗ trợ có thay đổi không? | Định nghĩa lại câu hỏi hoặc dừng một hướng |
| Phát hiện một phụ thuộc bắt buộc chưa có | Có thể trả lời câu hỏi mà thiếu kết quả đó không? | Làm rõ giao tiếp, bổ sung nguồn hoặc điều chỉnh đợt |
| Dữ liệu không đủ hoặc sai đơn vị | Có nguồn khác phù hợp không; giới hạn kết luận là gì? | Kiểm tra nguồn, thu thập mẫu có giới hạn hoặc thiết kế ghi nhận bổ sung |
| Tác động vượt ranh giới đã chọn | Cần mở rộng để hiểu đúng hay là vấn đề mới độc lập? | Khảo sát sơ bộ và trình lựa chọn phạm vi |
| Xuất hiện nhu cầu khác | Có phục vụ quyết định hiện tại không? | Ghi nhận, ưu tiên hoặc tách sang đề nghị riêng |
| Thay đổi ưu tiên hoặc điều kiện tổ chức | Mục tiêu ban đầu còn áp dụng không? | Xác nhận lại mục tiêu, thời hạn và kết quả bàn giao |
| Phát hiện quy tắc chưa có thẩm quyền xác nhận | Có thể dùng tạm ở mức giả thuyết không, hay đang chặn quyết định? | Tìm đúng người xác nhận và ghi điều kiện tiếp tục |

Dấu hiệu chỉ kích hoạt **việc xem xét**, không tự động cho phép mở rộng. Chẳng hạn, một phản ánh mới có thể đáng ghi nhận nhưng chưa đủ để chuyển đợt khám phá phiếu chi thành một chương trình thay đổi toàn bộ tài chính.

### Phân biệt làm rõ với mở rộng

- Kiểm tra đúng 20.000.000 đồng thuộc ai là làm rõ quy tắc “từ 20 triệu”, đã nằm trong câu hỏi phân cấp.
- Kiểm tra nguồn mốc bắt đầu xử lý là phụ thuộc của phép đo đã chọn.
- Xây chức năng chuyển tiền ngân hàng là khả năng mới nếu đợt hiện tại chỉ đến giao duyệt.
- Tìm hiểu sơ bộ tác động sang thanh toán có thể cần cho ranh giới; nó chưa phải cam kết xây tích hợp.
- Gặp danh mục chứng từ chưa thống nhất có thể yêu cầu quyết định về phạm vi khám phá bổ sung, thay vì tự tạo danh mục.

## 7. Cách điều chỉnh mà vẫn giữ khả năng kiểm soát

### Bước 1: ghi phát hiện và nguồn

Mô tả điều mới biết, phạm vi và mức chắc chắn. Tách lời phản ánh, dữ liệu quan sát và kết luận kiểm chứng. Không dùng câu “mọi người thấy cần” thay cho căn cứ.

### Bước 2: chỉ ra tác động lên câu hỏi và quyết định

Nêu câu hỏi nào không còn đúng, chưa trả lời được hoặc cần thêm ranh giới. Nếu một phát hiện không ảnh hưởng quyết định hiện tại, có thể đưa vào danh sách xem xét sau.

### Bước 3: chuẩn bị các lựa chọn cụ thể

Có thể gồm tiếp tục như kế hoạch kèm giới hạn, thay một câu hỏi ưu tiên, bổ sung một hoạt động hẹp, tách đợt tiếp theo, thay mốc hoặc dừng hướng không còn giá trị. Mỗi lựa chọn phải nêu phần được trả lời và phần còn lại.

### Bước 4: xác nhận theo thẩm quyền

Những điều chỉnh trong giới hạn đã được giao có thể do nhóm tự xử lý. Thay đổi mục tiêu, cam kết, thời hạn hoặc nguồn lực ngoài quyền đó cần người có thẩm quyền quyết định. Không đặt một luồng xin phép mới cho mọi chi tiết nhỏ.

### Bước 5: cập nhật thỏa thuận và thông báo phần liên quan

Ghi phiên bản, lý do, nội dung đổi, người quyết định và tác động. Cập nhật câu hỏi, bằng chứng cần có, đầu ra, lịch cùng phụ thuộc liên quan. Giữ lại đủ lý do để người đọc hiểu vì sao phạm vi hiện tại khác bản đầu.

## 8. Thực hành: quyết định ở giữa đợt khám phá

### Đề bài

Dùng thỏa thuận ba ngày và các quy tắc phiếu chi ở phần 4. Cuối ngày 1, nhóm có các phát hiện giả lập:

| Mã | Phát hiện hoặc đề nghị |
|---|---|
| F01 | Dữ liệu mẫu có mã phiếu, số tiền, trạng thái chứng từ và cấp giao đầu tiên; chưa có mốc bắt đầu xử lý |
| F02 | Một phiếu 20.000.000 đồng, đủ chứng từ, đã được giao trưởng bộ phận |
| F03 | Hai nhóm dùng hai hướng dẫn chứng từ khác nhau; chưa có người xác nhận nguồn chính |
| F04 | Một người đề nghị muốn bổ sung luôn thanh toán ngân hàng; chưa nêu trường hợp hoặc tác động cụ thể |
| F05 | Một người vận hành nói phiếu khẩn 25.000.000 đồng có thể chuyển trước dù thiếu chứng từ; chưa có căn cứ cho phép |
| F06 | Người nắm dữ liệu của hệ thống duyệt có thể tham gia một buổi ngắn ngày 2 để kiểm tra nguồn mốc bắt đầu |
| F07 | Nhóm chưa tiếp cận các phiếu đang chờ nên không biết dữ liệu có thiếu nhóm này không |

Dữ liệu mẫu đã kiểm tra không có dòng trùng. Trong phần đủ điều kiện có **sáu phiếu đã giao lần đầu**, gồm phiếu F02 và một phiếu khác sai cấp; bốn phiếu còn lại đúng cấp. Chưa có dấu thời gian bắt đầu của cả sáu phiếu. Đây là mẫu luyện tập, chưa được xác nhận đại diện toàn kỳ.

Hãy thực hiện:

1. Với F01–F07, phân biệt việc làm rõ trong phạm vi, dấu hiệu cần xem xét điều chỉnh và đề nghị mới chưa đủ căn cứ.
2. Tính chỉ số nào hiện có thể tính, chỉ số nào chưa thể tính; nêu giới hạn.
3. Chọn ba hoạt động ưu tiên cho ngày 2 và bằng chứng mong đợi.
4. Viết điều kiện kết thúc vào ngày 3 mà không hứa giải quyết mọi câu hỏi mới.
5. Chuẩn bị một đề nghị điều chỉnh hẹp nếu danh mục chứng từ chưa thể xác nhận trong đợt này.
6. Giải thích cách xử lý đề nghị thanh toán và phát biểu phiếu khẩn.

### Tự đối chiếu: phân loại phát hiện

| Phát hiện | Cách hiểu và xử lý |
|---|---|
| F01 | Khoảng thiếu dữ liệu của Q3; cần kiểm tra nguồn, không tự đổi phép đo |
| F02 | Bằng chứng giao sai ở đúng ngưỡng, thuộc Q1–Q2; cần đi qua trường hợp và cơ chế giao |
| F03 | Mâu thuẫn ảnh hưởng điều kiện đủ hồ sơ; thuộc câu hỏi khám phá nhưng có thể cần điều chỉnh phần xác nhận và mốc |
| F04 | Nhu cầu hoặc phương án mới chưa rõ; ghi nhận và làm rõ sơ bộ, chưa nhận toàn bộ vào đợt hiện tại |
| F05 | Lời kể về cách làm trái quy tắc đã cho; cần xác minh hiện trạng, không ghi như ngoại lệ hợp lệ |
| F06 | Cơ hội giải quyết phụ thuộc dữ liệu trong giới hạn hiện tại; ưu tiên nếu giúp Q3 |
| F07 | Khoảng thiếu về tính đầy đủ và nhóm còn mở; cần kiểm tra trước khi kết luận hiện trạng chờ |

F03 không đồng nghĩa phải chuẩn hóa toàn bộ danh mục ngay trong ba ngày. Có thể cần đủ hiểu biết để nêu khoảng thiếu, chủ sở hữu và điều kiện trước khi đặc tả; phần ban hành danh mục có thể là công việc tiếp theo được quyết định riêng.

### Tự đối chiếu: chỉ số và giới hạn

```text
Tỷ lệ sai cấp khi giao lần đầu trong mẫu = 2 / 6 × 100%
                                       ≈ 33,33%
```

Có thể tính tỷ lệ cho sáu phiếu đủ điều kiện đã giao theo dữ kiện. Chưa thể coi đây là tỷ lệ toàn kỳ, vì mẫu chưa được xác nhận đại diện và chưa kiểm tra tính đầy đủ của nhóm phiếu.

Chưa tính được thời gian chờ theo định nghĩa đã chọn vì thiếu mốc bắt đầu xử lý. Không lấy thời điểm cuối ngày làm mốc kết thúc rồi gọi đó là chờ hoàn tất. Nếu biết thời điểm giao và thời điểm chốt, chỉ có thể tính tuổi chờ cho những lượt được xác nhận còn chưa bắt đầu, với trạng thái đủ tin cậy.

### Tự đối chiếu: ba hoạt động ưu tiên

| Hoạt động ngày 2 | Bằng chứng mong đợi |
|---|---|
| Đi qua F02 và trường hợp sai cấp còn lại với người giao cùng người xác nhận quy tắc | Dữ kiện đầu vào, cách áp dụng ngưỡng và thao tác hoặc cơ chế dẫn tới giao sai |
| Làm việc với người nắm dữ liệu hệ thống duyệt, kiểm tra cả nhóm đang chờ | Nguồn mốc bắt đầu, khóa nối, đơn vị dòng, khả năng thiếu dữ liệu và phần đo được |
| So sánh hai hướng dẫn chứng từ và tìm vai trò có quyền xác nhận | Nội dung khác nhau, phạm vi áp dụng, chủ nguồn và phương án xử lý mâu thuẫn |

Các hoạt động này trực tiếp phục vụ Q1–Q3. Không cần bắt đầu bằng bản mẫu thanh toán hoặc khảo sát mọi nghiệp vụ tài chính chỉ vì F04 xuất hiện.

### Tự đối chiếu: kết thúc và điều chỉnh hẹp

Điều kiện kết thúc ngày 3 có thể là: đã kiểm tra các ca sai cấp trong mẫu ở mức đủ để mô tả cơ chế hoặc phần chưa xác định; biết nguồn và giới hạn đo; phân biệt quy tắc đã cho với phần chứng từ chưa thống nhất; trình được lựa chọn bước tiếp cùng bằng chứng và câu hỏi còn mở.

Nếu danh mục chứng từ chưa thể xác nhận, một đề nghị điều chỉnh hẹp có thể gồm:

- Giữ mục tiêu phân cấp và đánh giá khả năng đo trong đợt hiện tại.
- Bàn giao bảng khác biệt hai hướng dẫn cùng tác động, không ban hành danh mục thay người có thẩm quyền.
- Tách một hoạt động tiếp theo để chủ danh mục và các vai trò liên quan thống nhất phần khác biệt.
- Chỉ rõ đặc tả chi tiết kiểm tra chứng từ phải chờ kết quả nào.
- Xin quyết định về người phụ trách và mốc cụ thể theo thẩm quyền thực tế, chưa tự đặt như cam kết đã có.

Có thể kết thúc đợt khám phá bằng đề nghị này nếu nó đủ phục vụ quyết định. Không đánh dấu toàn bộ đặc tả chứng từ sẵn sàng triển khai khi điều kiện cốt lõi chưa được giải quyết.

### Tự đối chiếu: đề nghị mới và quy tắc bắt buộc

Với F04, cần hỏi thanh toán ngân hàng giải quyết vấn đề gì, ai chịu tác động và có phụ thuộc nào. Phần khảo sát sơ bộ giúp phân loại nhu cầu; tích hợp đầy đủ là đề nghị phạm vi riêng hoặc phải có quyết định thay cam kết.

Với F05, giữ kết quả đúng: số tiền hợp lệ nhưng thiếu chứng từ phải trả lại trước chọn cấp. Cần kiểm tra có thực sự xảy ra cách làm chuyển trước không và tác động gì. Lời kể chưa tạo căn cứ cho nhánh “khẩn”. Nếu tổ chức muốn thay đổi quy tắc trong một nhiệm vụ thật, đó là quyết định riêng có thẩm quyền và hiệu lực, không phải quyền tự điều chỉnh của hoạt động khám phá.

## 9. Kiểm tra trước khi bắt đầu và tại mỗi mốc xem xét

- Có quyết định cụ thể sử dụng kết quả khám phá không?
- Câu hỏi nào bắt buộc phải trả lời, câu hỏi nào để sau nếu không ảnh hưởng quyết định?
- Ranh giới và giao tiếp có đủ rõ để nhận biết một nhu cầu mới không?
- Dữ kiện, giả thuyết và quy tắc có trạng thái cùng nguồn không?
- Có điều kiện kết thúc, cách báo thiếu bằng chứng và lựa chọn tiếp theo không?
- Những dấu hiệu điều chỉnh đã được gắn với việc đánh giá tác động và thẩm quyền phù hợp chưa?
- Đầu ra có giữ được căn cứ cho người tiếp tục công việc sau đợt này không?

Một thỏa thuận khám phá tốt giúp nhóm tập trung vào việc học có ích cho quyết định. Khi bằng chứng thay đổi, BA cập nhật câu hỏi và phạm vi có lý do, đồng thời giữ rõ phần đã cam kết, phần mới được đề xuất và phần chưa đủ căn cứ để thực hiện.