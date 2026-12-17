# Xác định mục tiêu khảo sát và các khoảng trống thông tin

“Gặp người dùng để lấy yêu cầu” chưa đủ để chuẩn bị một buổi khảo sát. BA cần biết sau buổi đó phải hiểu thêm điều gì, thông tin giúp quyết định nào và bằng chứng nào cho biết khoảng trống đã được giải quyết. Nếu không, cuộc trao đổi có thể tạo nhiều ghi chú nhưng vẫn thiếu những điều cần cho mô hình, đặc tả hoặc cách đo.

Bài học mở đầu chương **Chuẩn bị khảo sát** của module **BUSINESS_ANALYSIS**. Khảo sát ở đây gồm những hoạt động tìm hiểu có mục đích như phỏng vấn, quan sát, phân tích tài liệu, kiểm tra dữ liệu, workshop hoặc dùng thử. Mục tiêu là chuẩn bị đầu vào phù hợp cho BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu, đối soát SQL, đánh giá nhà cung cấp và phối hợp giữa các hệ thống.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Chuyển một nhu cầu phân tích thành mục tiêu khảo sát cụ thể.
- Tách điều đã biết, giả định, thông tin mâu thuẫn và điều còn thiếu.
- Lập bảng khoảng trống gắn với quyết định, nguồn và bằng chứng.
- Ưu tiên nội dung theo tác động và thời điểm cần quyết định.
- Định nghĩa kết quả đủ dùng của một đợt khảo sát và việc cần làm tiếp nếu chưa đủ.

## 2. Mục tiêu khảo sát khác mục tiêu kinh doanh và lịch làm việc

| Loại | Câu hỏi | Ví dụ |
|---|---|---|
| Mục tiêu kinh doanh hoặc vận hành | Tổ chức muốn cải thiện kết quả gì? | Giảm thời gian chờ và sai cấp của phiếu chi. |
| Mục tiêu phân tích | Cần làm rõ hoặc lựa chọn điều gì để hỗ trợ thay đổi? | Xác định luồng tiếp nhận, quy tắc và dữ liệu đo cần có. |
| Mục tiêu khảo sát | Cần thu được thông tin hoặc bằng chứng nào? | Xác định tiêu chí đủ chứng từ, người xác nhận và cách ghi nhận kết quả. |
| Hoạt động | Sẽ tìm hiểu bằng cách nào? | Phỏng vấn, xem hồ sơ mẫu và quan sát thao tác. |
| Lịch | Ai tham gia lúc nào? | Buổi làm việc đã được xác nhận với nghiệp vụ. |

“Tổ chức ba cuộc phỏng vấn” là hoạt động, chưa cho biết thông tin nào sẽ có. “Hoàn thành BPMN” là đầu ra phân tích, chưa chỉ ra điều cần tìm hiểu để vẽ đúng. Một mục tiêu khảo sát hữu ích phải thu hẹp được câu hỏi và giúp đánh giá chất lượng kết quả.

### 2.1. Công thức viết mục tiêu

Có thể dùng:

```text
Làm rõ [nội dung] trong [phạm vi/tình huống]
để hỗ trợ [quyết định hoặc đầu ra phân tích].
Kết quả cần có là [thông tin/bằng chứng cụ thể],
được kiểm tra hoặc xác nhận bởi [vai trò phù hợp].
```

Ví dụ: “Làm rõ tiêu chí đủ chứng từ và cách xác nhận trong khâu tiếp nhận phiếu chi, để đặc tả bước kiểm tra trước định tuyến. Kết quả cần có là các điều kiện áp dụng, ví dụ đủ/thiếu, vai trò và dấu vết xác nhận, được chủ quy tắc kiểm tra.”

Mục tiêu này chưa quyết định ai thực tế là chủ quy tắc nếu chưa được cung cấp. Việc tìm đúng người có thể là một khoảng trống phải giải quyết trước hoặc trong đợt khảo sát.

## 3. Khoảng trống thông tin là gì?

Khoảng trống là phần hiểu biết hoặc bằng chứng còn thiếu để thực hiện một quyết định hay công việc phân tích cụ thể. Nó có thể tồn tại dù nhóm đã có nhiều tài liệu.

| Loại khoảng trống | Ví dụ | Vì sao quan trọng? |
|---|---|---|
| Nội dung chưa có | Chưa có tiêu chí đầy đủ chứng từ. | Không biết điều kiện chuyển bước. |
| Nghĩa chưa rõ | “Đã duyệt” dùng cho cả chọn cấp và quyết định đồng ý chi. | Dễ sai mô hình trạng thái và báo cáo. |
| Quyền chưa rõ | Chưa biết ai xác nhận quy tắc hoặc nghiệm thu. | Câu trả lời có thể chưa đủ thẩm quyền. |
| Thực tế chưa kiểm tra | Quy trình có văn bản nhưng chưa quan sát cách thực hiện. | Có thể bỏ sót kênh ngoài hệ thống và ngoại lệ. |
| Nguồn mâu thuẫn | Hai bộ phận giải thích cùng một điều kiện khác nhau. | Không thể dùng đồng thời cho cùng một quyết định. |
| Giả định chưa kiểm chứng | Cho rằng mọi lượt xử lý đều có dấu thời gian cần đo. | Có thể chốt yêu cầu báo cáo không khả thi với dữ liệu hiện có. |
| Bằng chứng chưa đủ phạm vi | Chỉ xem một nhóm hoặc một kênh. | Chưa kết luận được cho toàn phạm vi dự kiến. |

Khoảng trống thông tin khác với khoảng cách giữa nhu cầu và khả năng đáp ứng của giải pháp trong Fit–Gap. Trong bài Fit–Gap so sánh hai CRM, BA có thể cần khảo sát để bổ sung bằng chứng trước khi kết luận một chức năng đáp ứng hay thiếu. Thiếu bằng chứng chưa tự đồng nghĩa chức năng không có.

### 3.1. Đã có câu trả lời chưa chắc đã đủ thông tin

“Nhân viên kiểm soát sẽ kiểm tra” chưa trả lời tiêu chí nào, quyền xác nhận và dấu vết. “Có thời điểm trong hệ thống” chưa cho biết đó là lúc gửi, vào hàng chờ, mở màn hình hay bắt đầu xử lý.

Ngược lại, không phải câu hỏi nào cũng cần cùng mức chi tiết. Để xác định phạm vi ban đầu có thể chỉ cần biết có bước kiểm tra và bên chịu trách nhiệm. Để tự động hóa bước đó cần tiêu chí, dữ liệu, ngoại lệ và cách kiểm chứng cụ thể hơn. BA nên ghi khoảng trống theo mức quyết định đang cần, tránh tìm hiểu quá sâu một phần chưa đến lúc sử dụng.

## 4. Bắt đầu từ quyết định cần hỗ trợ

Trước khi viết danh sách câu hỏi, xác định nhóm sẽ làm gì với kết quả. Ví dụ:

- Mô hình hóa hiện trạng để hiểu điểm chờ.
- Chốt logic định tuyến để viết DMN và tiêu chí nghiệm thu.
- Chọn phần nào có thể tự động hóa.
- Xác nhận dữ liệu đủ để lập đường cơ sở.
- Đánh giá khả năng đáp ứng của phương án hoặc nhà cung cấp.
- Phân định trách nhiệm xử lý sự kiện giữa hệ thống.

Sau đó đi ngược từ quyết định:

```text
Quyết định hoặc đầu ra cần có
               ↓
Thông tin tối thiểu để thực hiện
               ↓
Điều đã có và mức đủ căn cứ
               ↓
Khoảng trống còn lại
               ↓
Nguồn, kỹ thuật và người xác nhận
               ↓
Tiêu chí đủ để tiếp tục
```

Nếu chưa chỉ ra quyết định liên quan, câu hỏi có thể vẫn hữu ích nhưng chưa chắc cần trong đợt này. BA có thể ghi để xem sau, không cần đưa mọi chủ đề vào cùng một buổi.

## 5. Kiểm kê thông tin trước khi hỏi thêm

Một bảng kiểm kê ban đầu giúp tránh hỏi lại những điều đã rõ hoặc vô tình biến dữ kiện bắt buộc thành lựa chọn.

| Nội dung | Tình trạng | Nguồn và phạm vi | Việc cần làm |
|---|---|---|---|
| Quy tắc được cung cấp rõ trong tình huống | Đã biết để áp dụng trong bài. | Dữ kiện giả lập đã giao. | Giữ đúng khi mô hình hóa và dùng làm căn cứ cho câu hỏi tiếp theo. |
| Lời kể của người thực hiện | Thông tin cần đối chiếu tùy tác động. | Người, vai trò, tình huống và thời điểm. | Xác nhận cách ghi, quan sát hoặc xem dữ liệu nếu cần. |
| Giả định lập kế hoạch | Chưa kiểm chứng. | Lý do tạm dùng và quyết định bị ảnh hưởng. | Đặt cách kiểm tra và mốc trước cam kết liên quan. |
| Hai nguồn khác nhau | Mâu thuẫn chưa giải quyết. | Ghi từng nguồn, phiên bản và ví dụ. | Kiểm tra phạm vi rồi trình đúng quyền. |
| Thông tin chưa có | Chưa đủ căn cứ. | Ghi rõ chưa có trong nguồn đã xem. | Chọn người hoặc nguồn phù hợp để tìm. |

“Không thấy trong tài liệu đang có” chưa đủ để kết luận tổ chức không có quy tắc. Cần giữ đúng phạm vi đã kiểm tra và tìm nguồn tiếp theo. Tương tự, người dùng chưa nêu ngoại lệ không chứng minh ngoại lệ không tồn tại.

## 6. Lập bảng khoảng trống gắn với hành động

Có thể dùng các trường:

| Trường | Mục đích |
|---|---|
| Mã | Liên kết với câu hỏi, mô hình và quyết định. |
| Mục tiêu khảo sát | Biết vì sao cần tìm thông tin. |
| Điều đã biết | Tránh hỏi chung từ đầu và giữ quy tắc có hiệu lực. |
| Khoảng trống | Nêu cụ thể nội dung thiếu, mơ hồ hoặc mâu thuẫn. |
| Tác động | Quyết định hoặc đầu ra nào chưa đủ căn cứ? |
| Nguồn và người tham gia | Ai có thông tin, dữ liệu hoặc quyền xác nhận? |
| Cách khai thác | Phỏng vấn, quan sát, tài liệu, dữ liệu, workshop hoặc thử mẫu. |
| Bằng chứng cần có | Kết quả nào đủ dùng cho mục đích? |
| Mốc và trạng thái | Khi nào cần, đang xử lý đến đâu, còn giới hạn gì? |

Đừng chỉ ghi “hỏi nghiệp vụ”. Cần nội dung cụ thể và vai trò có thể trả lời. Nếu chưa biết đầu mối, đó là một việc cần xác minh, không phải lý do tự chọn bất kỳ người nào có mặt.

### Ví dụ câu hỏi trung tính và câu hỏi dẫn dắt

- Câu dẫn dắt: “Có phải cứ thiếu chứng từ là lỗi người gửi không?”
- Câu phù hợp hơn: “Trong phiếu bị trả lại này, thiếu phần nào, người gửi nhận được thông tin gì và các bên thực hiện bước nào tiếp theo?”
- Câu quá rộng: “Dữ liệu đo có đủ không?”
- Câu cụ thể: “Nguồn nào ghi lúc vào hàng chờ và lúc bắt đầu xử lý, hai sự kiện liên kết với lượt nào và đã kiểm tra trên mẫu nào?”

Câu hỏi nên mở đường cho bằng chứng và ngoại lệ. Không đưa nguyên nhân muốn chứng minh sẵn vào cách hỏi.

## 7. Ưu tiên khảo sát theo tác động và mốc quyết định

Có thể chia nội dung thành:

- **Cần trước quyết định sắp tới:** thiếu thông tin sẽ làm yêu cầu hoặc lựa chọn không có căn cứ.
- **Cần làm rõ trước bước triển khai liên quan:** chưa chặn phân tích tổng quan nhưng phải có trước khi xây, kiểm thử hoặc vận hành.
- **Có thể khảo sát sau:** chưa ảnh hưởng quyết định hiện tại, cần lưu để không thất lạc.

Cần xem mức sửa lại nếu hiểu sai, số phần việc phụ thuộc và khả năng tiếp cận nguồn. Một câu hỏi về quyền xác nhận có thể phải giải quyết trước một workshop; một câu hỏi về dữ liệu cần nhóm kỹ thuật kiểm tra trước khi chủ chỉ số chọn cách đo.

Không dùng mức ưu tiên để loại bỏ điều kiện bắt buộc. Nếu phần việc chưa thể xác minh kịp, điều chỉnh phạm vi hoặc mốc với đúng người thay vì tự mặc định đã đáp ứng.

### 7.1. Chọn kỹ thuật theo khoảng trống

| Muốn biết | Cách thu thông tin có thể phù hợp |
|---|---|
| Quy tắc và căn cứ chính thức | Phân tích nguồn quy định, phỏng vấn người sở hữu và xác nhận trên ví dụ. |
| Thao tác thực tế và bàn giao | Quan sát một giao dịch, phỏng vấn người thực hiện, đối chiếu nhật ký. |
| Các bên hiểu khác nhau thế nào | Workshop dùng ca phân biệt và bảng thuật ngữ. |
| Dữ liệu có nghĩa và đủ không | Kiểm tra cấu trúc, mẫu, khóa liên kết và truy vấn đối soát. |
| Người dùng hiểu thông báo không | Nguyên mẫu với nhiệm vụ cụ thể, quan sát kết quả. |
| Phương án có đáp ứng tình huống không | Trình diễn, thử hoặc kiểm tra bằng chứng theo tiêu chí thống nhất. |

Một kỹ thuật có thể hỗ trợ nhiều mục tiêu, nhưng mỗi lần dùng vẫn phải biết cần thu kết quả gì. Phỏng vấn không thay thế được việc kiểm tra dữ liệu nếu câu hỏi đang hỏi độ đầy đủ thực tế.

## 8. Tình huống chính: chuẩn bị khảo sát phiếu chi

### 8.1. Điều đã biết từ dữ kiện bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng phiếu thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

BA không cần đặt câu hỏi “nên chọn mốc 20 hay 25 triệu?” để lấp khoảng trống không tồn tại trong bài. Có thể cần làm rõ nguồn và người xác nhận trong bối cảnh thật, nhưng khi giải tình huống phải giữ nguyên quy tắc đã được giao.

### 8.2. Mục tiêu khảo sát đề xuất

- O1: làm rõ tiêu chí và trách nhiệm kiểm tra chứng từ để mô tả bước tiếp nhận và điều kiện chuyển tiếp.
- O2: xác định cách phiếu đi qua các kênh, người và trạng thái để mô hình hóa hiện trạng cùng ngoại lệ.
- O3: xác minh dữ liệu và định nghĩa đo để lập đường cơ sở chờ, sai cấp và yêu cầu ghi nhận còn thiếu.

Ba mục tiêu có liên kết nhưng cần nguồn khác nhau. Người lập phiếu giải thích thao tác; kiểm soát cung cấp tiêu chí; chủ quy tắc xác nhận nội dung; kỹ thuật/dữ liệu kiểm tra nguồn; chủ chỉ số xác nhận nghĩa đo.

### 8.3. Bảng khoảng trống minh họa

| Mã | Điều cần tìm thêm | Quyết định bị ảnh hưởng | Nguồn và cách thu | Kết quả đủ cho bước tiếp theo |
|---|---|---|---|---|
| G01 | Tiêu chí nào xác định chứng từ đủ theo phạm vi phiếu? | Yêu cầu kiểm tra và ca nghiệm thu. | Người kiểm tra, chủ quy tắc, hướng dẫn và hồ sơ mẫu. | Điều kiện, ví dụ đủ/thiếu và xác nhận đúng quyền. |
| G02 | Ai xác nhận đủ, trả lại và kiểm tra sau bổ sung? | Trách nhiệm BPMN, quyền thao tác, trạng thái. | Quan sát, phân công, phỏng vấn vai trò. | Điểm bàn giao và quyền được xác minh. |
| G03 | Phiếu gửi lại giữ mã, tạo lượt và lưu lịch sử ra sao? | Truy vết và đơn vị đếm chỉ số. | Mẫu phiếu gửi lại, nhật ký và kỹ thuật. | Quan hệ phiếu–lượt được giải thích, đối chiếu được. |
| G04 | Có mốc vào hàng chờ và bắt đầu xử lý không? | Công thức chờ và yêu cầu ghi sự kiện. | Cấu trúc, mẫu dữ liệu, vận hành và chủ chỉ số. | Nguồn, nghĩa sự kiện và giới hạn rõ. |
| G05 | Cấp được chọn thực tế có lưu đầy đủ không? | Tỷ lệ sai cấp và chất lượng báo cáo. | Nhật ký định tuyến, mẫu dữ liệu và đối soát. | Cách xác định cấp lần đầu, phần thiếu và nguồn bổ sung. |
| G06 | Ai xác nhận yêu cầu và mục tiêu đo trong phạm vi? | Điều kiện chuyển bước và kết luận sau thay đổi. | Cơ chế phân công, đầu mối quản trị. | Vai trò, phạm vi quyền và cách ghi quyết định. |

Bảng chưa chứng minh các thông tin này đang thiếu trong toàn tổ chức. Nó cho biết dữ kiện bài chưa cung cấp và nhóm phải xác minh để phục vụ quyết định cụ thể.

## 9. Chuẩn bị khảo sát cách đo mà chưa tạo mục tiêu giả

Có thể đề xuất để các bên xem xét:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Từ công thức, BA lập các câu hỏi về giờ liên tục hay giờ làm việc, lượt gửi lại, lượt đang chờ, dữ liệu thiếu và cách xác định cấp lần đầu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến phải theo dõi riêng như vi phạm tiếp nhận. Mẫu số bằng 0 thì báo không có tập phiếu để đánh giá, không mặc định sai cấp 0%.

Nếu không có mốc bắt đầu xử lý, cần làm rõ nguồn khác, khả năng bổ sung hoặc cách đo thay thế có tên và nghĩa phù hợp. Chỉ có thời điểm gửi và quyết định cuối chưa cho phép gọi khoảng đó là chờ duyệt.

Mục tiêu khảo sát là xác định hiện trạng có thể đo và giới hạn dữ liệu. Nó chưa phải cam kết giảm chờ một tỷ lệ cụ thể. Mức mục tiêu cần được người sở hữu kết quả thống nhất sau khi có căn cứ phù hợp.

## 10. Bài thực hành: chọn mục tiêu và khoảng trống cho hai phiên

### 10.1. Đề bài

Dùng quy tắc mục 8. Thông tin giả lập bổ sung riêng của bài:

- Bạn có một phiên 45 phút với người lập phiếu và người kiểm tra chứng từ.
- Bạn có một phiên 45 phút với kỹ thuật, dữ liệu và vận hành.
- Chưa xác minh người có quyền xác nhận toàn bộ tiêu chí chứng từ; đầu mối hiện tại có thể giới thiệu người cần hỏi tiếp.
- Một người dùng nói thường gửi chứng từ bổ sung qua email. Chưa quan sát hoặc đối chiếu cách gắn email với phiếu.
- Mẫu dữ liệu ban đầu có mã phiếu, số tiền, thời điểm gửi và cấp hiện tại; chưa rõ có lịch sử cấp lần đầu hoặc sự kiện bắt đầu xử lý.

Bốn phiếu để dùng làm ví dụ trong phiên:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| E01 | 0 | Đủ |
| E02 | 25.000.000 | Thiếu |
| E03 | 19.999.999 | Đủ |
| E04 | 20.000.000 | Đủ |

Yêu cầu:

1. Viết một mục tiêu cụ thể cho mỗi phiên, gắn với quyết định hoặc đầu ra.
2. Lập ít nhất sáu khoảng trống; ghi điều đã biết, nguồn và bằng chứng cần có.
3. Chọn ba câu hỏi ưu tiên cho mỗi phiên; không dùng toàn bộ thời gian để hỏi lại ngưỡng đã rõ.
4. Xác định kết quả đúng bốn phiếu và cách dùng chúng trong khảo sát.
5. Nêu hai điều các phiên hiện tại chưa thể tự xác nhận cuối cùng và bước tiếp theo.
6. Đặt tiêu chí kết thúc phiên theo thông tin thu được, không theo số lượng câu hỏi đã đọc.

### 10.2. Tự đối chiếu

Mục tiêu phiên nghiệp vụ có thể là làm rõ cách kiểm tra, trả lại và bổ sung chứng từ để mô hình hóa trách nhiệm và trạng thái hiện tại. Kết quả cần gồm ví dụ đủ/thiếu, luồng email gắn với phiếu và đầu mối có quyền xác nhận phần chưa rõ.

Mục tiêu phiên dữ liệu có thể là xác định khả năng truy lại lượt định tuyến đầu và hai mốc đo chờ, để chọn dữ liệu đường cơ sở và yêu cầu ghi nhận bổ sung. Cần mẫu hoặc bằng chứng kiểm tra, không chỉ ý kiến “hệ thống chắc có”.

Các khoảng trống có thể gồm tiêu chí đủ; quyền xác nhận; luồng gửi email và mã liên kết; cách kiểm tra sau bổ sung; lịch sử cấp; sự kiện vào hàng chờ; sự kiện bắt đầu xử lý; nghĩa cấp hiện tại và cấp lần đầu. Ghi mức ưu tiên theo quyết định đang cần và nguồn có thể tiếp cận.

Ba câu hỏi nghiệp vụ tham khảo:

1. Với một phiếu thiếu chứng từ, xin đi qua từng bước phát hiện, thông báo, bổ sung và xác nhận lại; ai làm và lưu ở đâu?
2. Dựa vào tiêu chí nào để nói đủ, có ví dụ khác loại và ai đủ quyền xác nhận tiêu chí đó?
3. Email bổ sung được gắn với phiếu bằng thông tin nào và nếu không tìm thấy liên kết thì xử lý ra sao?

Ba câu hỏi dữ liệu tham khảo:

1. Cấp hiện tại khác cấp chọn lần đầu như thế nào; có lịch sử và khóa nào để truy lại không?
2. Nguồn nào ghi vào hàng chờ và bắt đầu xử lý; có mẫu cho một lượt cụ thể và nghĩa từng mốc không?
3. Khi phiếu gửi lại hoặc chuyển cấp, mã và lượt thay đổi thế nào; dữ liệu thiếu hoặc trùng được nhận diện ra sao?

| Phiếu | Kết quả đúng | Mục đích làm ví dụ |
|---|---|---|
| E01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. | Làm rõ phản hồi và dấu vết khi kiểm tra đầu vào thất bại. |
| E02 | Trả lại bổ sung; chưa chọn cấp duyệt. | Tìm hiểu luồng bổ sung và tránh chọn cấp trước chứng từ. |
| E03 | Chuyển trưởng bộ phận. | Kiểm tra phía dưới mốc và ghi nhận định tuyến. |
| E04 | Chuyển giám đốc. | Kiểm tra đúng mốc từ 20 triệu đồng. |

Các ca xác định hành vi mong đợi; chưa có cấp thực tế hoặc dấu thời gian nên chưa tính được chỉ số từ bảng này. Khi quan sát, cần phân biệt cách đang làm với kết quả phải đạt.

Hai phiên chưa tự xác nhận cuối cùng chính sách chứng từ nếu người có quyền chưa tham gia, và chưa đủ để đặt mục tiêu giảm chờ nếu chưa có đường cơ sở. Cần đầu mối quyền, kết quả xác minh, dữ liệu và một điểm quyết định tiếp theo.

Tiêu chí kết thúc phiên có thể là mỗi câu hỏi ưu tiên đã có câu trả lời cùng nguồn hoặc được ghi thành vấn đề mở có đầu mối, bằng chứng cần và mốc. Những phát biểu quan trọng được đọc lại để kiểm tra cách hiểu. Không cần ép câu trả lời khi người tham gia chưa đủ thông tin; cần thể hiện rõ điều còn thiếu và ảnh hưởng.

## 11. Áp dụng sang những tình huống khác

**Hoàn tiền:** đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Mục tiêu khảo sát là làm rõ định danh yêu cầu, bản gửi lại, kết quả ghi nhận và nguồn đối soát. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Không hỏi theo hướng mỗi thông điệp chắc chắn là một lần hoàn.

**Fit–Gap:** với hai CRM, cần mục tiêu kiểm chứng khả năng đáp ứng từng tình huống, điều kiện cấu hình/tích hợp và phần thiếu. Khoảng trống về bằng chứng phải được tách khỏi kết luận không đáp ứng.

**Nhà cung cấp:** ba hồ sơ độc lập với Fit–Gap cần khảo sát bằng chứng đủ điều kiện trước bước chấm điểm. Bên chưa chứng minh đủ điều kiện bị loại ở bước đó; lời hứa bổ sung chưa tự là bằng chứng đã đạt. Nếu có cơ chế bổ sung, cần làm rõ theo quyền và quy tắc đã thống nhất.

**API giao hàng:** cần làm rõ nghĩa trạng thái, định danh và trách nhiệm xử lý sự kiện sai thứ tự, trùng hoặc thất lạc theo mã vận đơn và mã sự kiện. Khoảng trống về nguồn kỳ vọng hoặc điều kiện chờ phải được giải quyết trước kết luận thiếu; đầu mối khôi phục phải có người xác nhận.

## 12. Gói chuẩn bị khảo sát đủ dùng

Trước khi bắt đầu, BA nên có phạm vi và quyết định cần hỗ trợ, mục tiêu cụ thể, bảng thông tin đã biết, khoảng trống ưu tiên, người/nguồn cần tiếp cận và tiêu chí đầu ra. Sau phiên, cập nhật điều đã học, bằng chứng, mâu thuẫn và bước tiếp theo vào cùng đường liên kết.

Trong hồ sơ năng lực BA, có thể lưu một bảng khoảng trống trước khảo sát và phiên bản sau khi có bằng chứng. Cần thể hiện câu hỏi nào đã giải quyết được, câu nào phải đổi cách tiếp cận và thông tin đó giúp quyết định gì. Đó là phần phân biệt một đợt khảo sát có mục đích với một tập ghi chú nhiều nội dung nhưng chưa đủ dùng.