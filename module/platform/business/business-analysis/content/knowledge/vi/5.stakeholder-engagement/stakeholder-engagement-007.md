# Xử lý xung đột lợi ích và sự khác biệt về ngôn ngữ nghiệp vụ

Trong một cuộc khảo sát, vận hành có thể muốn xử lý nhanh, kiểm soát muốn đủ bằng chứng, kỹ thuật muốn quy tắc nhất quán và người dùng muốn ít thao tác. Những nhu cầu đó có thể cùng hợp lý nhưng tạo ra phương án khác nhau. Cùng lúc, mỗi nhóm có thể dùng từ “hợp lệ”, “đã duyệt” hoặc “trùng” với một nghĩa riêng. Nếu BA chưa tách khác biệt về nghĩa khỏi khác biệt về mục tiêu, cuộc họp dễ kết thúc bằng một câu đồng ý mà mỗi người hiểu theo một cách.

Bài học thuộc chương **Các bên liên quan** của module **BUSINESS_ANALYSIS**. Năng lực xử lý bất đồng giúp kết quả khảo sát, BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu và đối soát SQL được diễn đạt nhất quán. Nó cũng cần thiết khi so sánh nhà cung cấp, phân định trách nhiệm API và đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt bất đồng về từ ngữ, dữ kiện, lợi ích, phương án và thẩm quyền.
- Tìm nhu cầu phía sau một yêu cầu hoặc lập trường.
- Dùng ví dụ phân biệt để làm rõ thuật ngữ và quy tắc.
- So sánh lựa chọn theo tiêu chí, ràng buộc và bằng chứng.
- Ghi quyết định, đánh đổi và phần chưa giải quyết mà không tự thay người có quyền.

## 2. Xác định đang bất đồng về điều gì

Trước khi đề xuất cách hòa giải, BA cần phân loại nội dung:

| Loại bất đồng | Dấu hiệu | Cách xử lý đầu tiên |
|---|---|---|
| Ngôn ngữ | Cùng một từ nhưng ví dụ hoặc kết quả khác nhau. | Viết định nghĩa, ranh giới và ví dụ; thay từ mơ hồ bằng trạng thái cụ thể. |
| Dữ kiện | Hai bên báo hiện trạng, số liệu hoặc sự kiện khác nhau. | Kiểm tra nguồn, phạm vi, thời điểm và chất lượng dữ liệu. |
| Lợi ích hoặc mục tiêu | Các bên muốn tối ưu những kết quả khác nhau. | Làm rõ người hưởng lợi, công việc tăng/giảm và đánh đổi. |
| Phương án | Các bên cùng mục tiêu nhưng chọn cách đáp ứng khác nhau. | So sánh theo tiêu chí và thử nghiệm khi cần. |
| Quy tắc hoặc quyền | Hai bên có cách hiểu về chính sách hoặc người quyết định khác nhau. | Xác minh nguồn quy tắc, hiệu lực và thẩm quyền. |

Một cuộc tranh luận có thể chứa nhiều loại. “Để phiếu hợp lệ vào duyệt ngay” có thể vừa chứa khác nghĩa của “hợp lệ”, vừa thể hiện ưu tiên tốc độ, vừa đề nghị thay thứ tự kiểm tra. Cần tách từng phần để biết việc nào cần định nghĩa, bằng chứng hoặc quyết định.

### 2.1. Tránh quy kết động cơ quá sớm

Người phản đối một chức năng có thể đang biết ngoại lệ mà nhóm chưa xem, lo tăng thao tác hoặc chưa hiểu cách thay đổi sẽ vận hành. BA cần hỏi tình huống và tác động cụ thể trước khi gọi đó là “chống đối thay đổi”.

Không phải mọi bất đồng đều được giải quyết bằng thêm dữ liệu. Nếu hai bên đã hiểu cùng một sự thật nhưng ưu tiên khác nhau, cần làm rõ đánh đổi và người có quyền quyết định. Ngược lại, biểu quyết về một dữ kiện chưa được kiểm tra không làm dữ kiện đó trở nên đúng.

## 3. Tách lập trường khỏi lợi ích và nhu cầu

**Lập trường** là điều một bên đang yêu cầu hoặc bảo vệ. **Lợi ích hoặc nhu cầu phía sau** giải thích vì sao họ muốn điều đó.

| Lập trường được nêu | Nhu cầu có thể nằm phía sau, cần hỏi lại | Câu hỏi làm rõ |
|---|---|---|
| “Bỏ bước kiểm tra chứng từ.” | Muốn giảm chờ hoặc tránh kiểm tra lặp. | Bước nào đang tốn thời gian, có ví dụ nào và phần nào thực sự lặp? |
| “Mọi phiếu phải qua nhóm tôi.” | Muốn giữ kiểm soát hoặc nắm tình trạng. | Quyết định nào cần nhóm này, dữ liệu nào họ cần và tại sao? |
| “Phải dùng một CRM cụ thể.” | Muốn tận dụng năng lực sẵn có hoặc tránh chuyển đổi. | Quyết định đã được đưa ra chưa; nhu cầu và chi phí chuyển đổi là gì? |
| “Đối tác phải sửa toàn bộ lỗi API.” | Muốn có đầu mối chịu trách nhiệm và khôi phục nhanh. | Lỗi phát, nhận hay xử lý; bằng chứng và trách nhiệm đã thống nhất ra sao? |

Cột nhu cầu là giả thuyết để hỏi, chưa phải kết luận về động cơ của người nói. BA có thể hỏi: “Nếu đạt được kết quả này bằng cách khác, điều gì vẫn phải được giữ?” Câu trả lời giúp phân biệt yêu cầu bắt buộc với một phương án đang được ưu tiên.

### 3.1. Đặt mục tiêu chung nhưng giữ hiển thị đánh đổi

“Cùng muốn quy trình tốt hơn” quá rộng. Trong phiếu chi, có thể xác định mục tiêu chung là xử lý đúng điều kiện, đúng trách nhiệm và giảm chờ có thể tránh. Sau đó vẫn phải xem ai thêm công việc, dữ liệu nào cần ghi và chi phí ra sao.

Không nên làm câu chữ chung đến mức mọi người đồng ý nhưng không còn biết phải thực hiện điều gì. Cũng không mặc định chia đôi mỗi yêu cầu sẽ tạo ra phương án phù hợp; một điều kiện bắt buộc không thể bị giảm một nửa để dung hòa.

## 4. Làm rõ ngôn ngữ bằng định nghĩa và ví dụ phân biệt

Một bảng thuật ngữ tốt không chỉ có tên và diễn giải. Nó cần chỉ ra phạm vi, dấu hiệu nhận biết và những từ dễ nhầm.

| Trường | Nội dung cần ghi |
|---|---|
| Thuật ngữ | Từ được sử dụng trong trao đổi và tài liệu. |
| Nghĩa trong phạm vi | Diễn giải cụ thể, tránh dùng lại chính từ đang cần giải thích. |
| Điều kiện hoặc dữ liệu | Dấu hiệu nào cho biết đối tượng thuộc khái niệm? |
| Ví dụ và phản ví dụ | Trường hợp thuộc và không thuộc để kiểm tra ranh giới. |
| Nguồn hoặc chủ xác nhận | Ai xác nhận nghĩa, căn cứ và phạm vi áp dụng? |
| Quan hệ với thuật ngữ khác | Đồng nghĩa, khác nghĩa hoặc một phần của khái niệm nào? |

Không nhất thiết ép mọi đơn vị bỏ từ quen dùng. Có thể giữ tên tại từng nguồn nhưng lập ánh xạ rõ sang khái niệm chung, nhất là khi tích hợp hệ thống. Điều quan trọng là yêu cầu và kết quả đối soát không phụ thuộc vào việc người đọc tự đoán nghĩa.

### 4.1. Ví dụ phiếu chi

| Từ dễ nhầm | Cách diễn đạt rõ hơn để xác nhận |
|---|---|
| “Số tiền hợp lệ” | Số tiền là số nguyên dương, theo đơn vị đồng. |
| “Phiếu đủ điều kiện chọn cấp” | Số tiền hợp lệ và chứng từ được xác nhận đủ theo tiêu chí đã thống nhất. |
| “Đã chọn cấp” | Đã xác định trưởng bộ phận hoặc giám đốc theo quy tắc; chưa nói người đó đồng ý chi. |
| “Đã phê duyệt” | Có quyết định chấp thuận nghiệp vụ của người đủ quyền, theo trạng thái cần được mô tả. |
| “Chờ duyệt” | Cần định nghĩa điểm vào hàng chờ và thời điểm kết thúc chờ, tách khỏi bổ sung và xử lý. |

Một phiếu 25 triệu đồng thiếu chứng từ có số tiền hợp lệ nhưng chưa đủ điều kiện chọn cấp. Ví dụ này phân biệt hai cách dùng từ “hợp lệ” tốt hơn một cuộc tranh luận chỉ xoay quanh định nghĩa chung chung.

### 4.2. Ví dụ dữ liệu tích hợp

“Một vận đơn có hai sự kiện” khác với “một sự kiện bị gửi hai lần”. Mã vận đơn nhận diện lô giao; mã sự kiện giúp phân biệt sự kiện và bản gửi lại theo quy tắc định danh đã thống nhất. Cần làm rõ phạm vi duy nhất của mã và cách đối chiếu, không chỉ dùng từ “trùng”.

“Sự kiện nhận sau” cũng khác “sự kiện xảy ra sau”. Thứ tự nhận chưa đủ để quyết định trạng thái nếu API có thể đến sai thứ tự. Muốn kết luận thất lạc, cần nguồn sự kiện kỳ vọng và điều kiện chờ, không chỉ một bản ghi hiện chưa thấy.

## 5. Quy trình xử lý một bất đồng

### Bước 1: Ghi phát biểu và tình huống

Ghi trung tính: ai nói với vai trò nào, về đối tượng và tình huống nào. Tách điều quan sát được khỏi cách giải thích hoặc đề nghị. Tránh tóm tắt “phòng A không hợp tác” khi phát biểu thực tế là họ thiếu dữ liệu để xác nhận.

### Bước 2: Chỉ ra điểm khác nhau

Dùng một câu cụ thể: “Hai bên đang dùng ‘hợp lệ’ khác nhau: một bên xét số tiền, một bên xét cả chứng từ.” Hoặc: “Hai bên đã đồng ý quy tắc, nhưng ưu tiên tốc độ và công sức kiểm soát khác nhau.”

### Bước 3: Xác định nền chung và giới hạn

Liệt kê mục tiêu chung, quy tắc có hiệu lực và thông tin đã được xác nhận. Điều gì chưa rõ phải giữ là câu hỏi mở. Nếu đề nghị thay quy tắc, cần tách khỏi cách thực hiện theo quy tắc hiện hành.

### Bước 4: So sánh lựa chọn và bằng chứng

Với từng phương án, xem kết quả mong đợi, người chịu tác động, công sức, dữ liệu, rủi ro và phụ thuộc. Nếu chưa biết người dùng có hiểu thông báo hay không, dùng nguyên mẫu và nhiệm vụ thử. Nếu chưa biết dữ liệu có đủ, kiểm tra mẫu và nhật ký.

### Bước 5: Trình đúng người quyết định

BA cung cấp phân tích và đề xuất, làm rõ giới hạn. Người có quyền chọn theo phạm vi được giao. Nếu vấn đề vượt quyền, chuyển cấp theo cơ chế; không tự dùng số người đồng ý để thay thẩm quyền.

### Bước 6: Ghi kết quả và theo dõi

Lưu nội dung, phiên bản, quyết định, lý do, đánh đổi, phần chưa giải quyết và hành động. Cập nhật mô hình, yêu cầu, ca nghiệm thu, dữ liệu đo và thông báo cho bên bị ảnh hưởng. Nếu quyết định dựa trên giả định, ghi điều kiện kiểm tra lại.

## 6. Tình huống chính: tốc độ và kiểm soát trong phiếu chi

### 6.1. Quy tắc bắt buộc

Áp dụng nguyên vẹn:

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Các dữ kiện không quy định chi tiết danh mục chứng từ, cơ chế ủy quyền hay toàn bộ điều kiện chi. Cần khảo sát phần liên quan mà chưa tự thêm chính sách.

### 6.2. Bất đồng giả lập

- Vận hành nói: “Phiếu hợp lệ cứ gửi người duyệt ngay để giảm chờ.”
- Kiểm soát nói: “Phải đủ hồ sơ mới được vào hàng chờ.”
- Kỹ thuật hỏi: “Hợp lệ là tiền đúng hay mọi điều kiện đều đúng?”
- Người dùng nói: “Tôi chỉ muốn biết còn thiếu gì để sửa một lần.”

Ở đây có hai loại vấn đề. Khác biệt về nghĩa “hợp lệ” cần định nghĩa. Khác biệt về cách giảm chờ cần tìm hiểu nguồn chậm và phương án. Quy tắc đang có đã yêu cầu đủ chứng từ trước chọn cấp; chưa có căn cứ cho phép bỏ bước này.

### 6.3. Cách BA dẫn dắt

Trước tiên, dùng hai ví dụ: một phiếu 20 triệu đồng đủ chứng từ và một phiếu 20 triệu đồng thiếu chứng từ. Yêu cầu các bên nêu bước tiếp theo, rồi thống nhất hai thuật ngữ “số tiền hợp lệ” và “đủ điều kiện chọn cấp”.

Tiếp theo, làm rõ lợi ích: vận hành muốn giảm chờ ở đâu; kiểm soát cần bằng chứng gì; người dùng đang bị trả lại nhiều lần vì điều gì. Những phương án có thể phân tích gồm làm rõ hướng dẫn chứng từ, phản hồi thiếu cụ thể hơn hoặc giảm kiểm tra lặp trong phạm vi vẫn giữ điều kiện bắt buộc.

Cuối cùng, xác định phần nào đủ thông tin để quyết định và phần nào cần thử hoặc dữ liệu. Nếu có đề nghị đổi chính sách, trình riêng với đúng thẩm quyền. Trong lúc chưa có thay đổi, phiếu thiếu chứng từ vẫn trả lại bổ sung, chưa chọn cấp.

### 6.4. Dùng chỉ số cùng điều kiện bảo vệ

Có thể đề xuất để các bên xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ liên tục hay giờ làm việc, gửi lại, dữ liệu thiếu và phiếu còn chờ. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng. Mẫu số bằng 0 thì báo không có tập phiếu để đánh giá, không mặc định sai cấp 0%.

Định nghĩa giúp tránh tranh luận dựa vào hai khoảng thời gian khác nhau. Cần kiểm tra dữ liệu trước khi đặt mục tiêu; chưa có đường cơ sở thì chưa được hứa mức giảm. Giảm chờ không bù được vi phạm điều kiện tiếp nhận.

## 7. Giữ cuộc trao đổi tập trung vào công việc

BA có thể dùng những câu hỏi sau:

- “Anh/chị đang dùng từ này cho trường hợp nào? Có ví dụ không thuộc khái niệm đó không?”
- “Kết quả nào anh/chị cần giữ nếu chúng ta thay cách thực hiện?”
- “Đây là cách đang làm, quy tắc có hiệu lực hay một đề nghị mới?”
- “Hai phương án khác nhau ở kết quả nào và cần bằng chứng gì để chọn?”
- “Ai có quyền quyết định nội dung này, phần nào cần chuyển cấp?”

Khi trao đổi nóng lên, có thể dừng phần tranh luận, viết lại điểm bất đồng bằng ngôn ngữ trung tính và kiểm tra hai bên có đồng ý rằng đó là vấn đề đang cần giải quyết không. Nếu thiếu dữ liệu hoặc đúng người, chuyển thành việc có đầu mối và mốc thay vì buộc cuộc họp phải chốt ngay.

Không cần ép tất cả cùng thích một quyết định. Cần bảo đảm người quyết định hiểu bằng chứng, tác động và ý kiến chưa được chấp nhận; người thực hiện biết điều có hiệu lực và việc tiếp theo.

### 7.1. Khi có lợi ích riêng ảnh hưởng đến đánh giá

Trong đánh giá nhà cung cấp, ngoài khác ưu tiên công việc còn có thể có quan hệ hoặc lợi ích riêng ảnh hưởng đến tính độc lập. BA cần ghi nhận thông tin có căn cứ, đưa đến đầu mối quản trị theo cơ chế của tổ chức và làm rõ vai trò tham gia đánh giá. Không suy động cơ cá nhân chỉ từ việc một người thích phương án nào.

Có thể cần người kiểm tra độc lập hoặc phân vai lại theo quyết định có thẩm quyền. Cách xử lý phải được ghi rõ để kết quả đánh giá dựa trên bằng chứng và tiêu chí, không chỉ mức ảnh hưởng của người ủng hộ.

## 8. Bảng thuật ngữ và sổ quyết định phải kết nối nhau

Có thể ghi một mục bất đồng theo mẫu:

```text
Mã và nội dung:
Các bên, vai trò và phát biểu:
Loại khác biệt: nghĩa / dữ kiện / lợi ích / phương án / quyền
Ví dụ cho kết quả khác nhau:
Quy tắc và bằng chứng đã có:
Lựa chọn, tác động và phần chưa biết:
Người quyết định:
Kết quả, lý do và giới hạn:
Thuật ngữ, mô hình, yêu cầu và ca kiểm thử cần cập nhật:
Cách kiểm tra sau quyết định:
```

Nếu đã thống nhất nghĩa “đủ điều kiện” nhưng BPMN, DMN và ca kiểm thử vẫn dùng “hợp lệ” theo ba nghĩa khác, bất đồng có thể quay lại khi triển khai. Cần cập nhật những điểm sử dụng quan trọng, không chỉ ghi kết luận trong biên bản.

Khi hai hệ thống dùng cùng từ với nghĩa khác nhau, ghi cả tên tại nguồn và ánh xạ. Đổi tên hiển thị một chỗ không tự giải quyết khác biệt dữ liệu hoặc trách nhiệm xử lý.

## 9. Bài thực hành: phân tích một cuộc họp có nhiều loại bất đồng

### 9.1. Đề bài

Dùng quy tắc phiếu chi mục 6. Các phát biểu sau là giả lập để phân tích:

| Mã | Phát biểu |
|---|---|
| C1 | Mai ở vận hành: “Hợp lệ nghĩa là số tiền đúng, như vậy đưa đi duyệt ngay.” |
| C2 | Bình ở kiểm soát: “Tôi chỉ gọi hợp lệ khi chứng từ cũng đã đủ.” |
| C3 | Nam ở kỹ thuật: “Tôi ghi trạng thái ‘đã duyệt’ ngay khi chọn được người duyệt.” |
| C4 | Hà làm báo cáo: “Thời gian chờ tính từ lúc gửi đầu đến quyết định cuối.” |
| C5 | Người gửi: “Tôi muốn biết chính xác thiếu giấy tờ nào, đừng trả lại chung chung.” |
| C6 | Một trưởng bộ phận: “Cứ để phiếu 20 triệu đồng thiếu chứng từ vào giám đốc trước.” |

Chưa có dữ liệu nguyên nhân chậm, mức thời gian hiện tại hoặc quyết định cho phép thay chính sách. Những vai trò trên cũng chưa được xác nhận có quyền sửa chính sách.

Các phiếu dùng làm ví dụ phân biệt:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| X01 | 0 | Đủ |
| X02 | 20.000.000 | Thiếu |
| X03 | 19.999.999 | Đủ |
| X04 | 20.000.000 | Đủ |

Yêu cầu:

1. Phân loại khác biệt trong C1–C6; một câu có thể chứa nhiều loại.
2. Viết bốn mục thuật ngữ để tránh nhầm trạng thái và cách đo.
3. Nêu kết quả đúng X01–X04; chọn cặp ví dụ giúp giải quyết khác nghĩa “hợp lệ”.
4. Đề xuất hai phương án cần khảo sát để phục vụ lợi ích của vận hành và người gửi mà vẫn giữ quy tắc.
5. Viết bản ghi xử lý C6, gồm tác động, quyền chưa rõ và quy tắc hiện hành.
6. Nêu bằng chứng cần thêm trước khi kết luận một phương án sẽ giảm chờ.

### 9.2. Tự đối chiếu

| Phát biểu | Nội dung cần xử lý |
|---|---|
| C1–C2 | Khác nghĩa “hợp lệ”. C1 còn suy từ hợp lệ về tiền sang đủ điều kiện chọn cấp. |
| C3 | Nhầm trạng thái được phân công với quyết định phê duyệt. Cần tách nghĩa và kiểm tra dữ liệu sử dụng trạng thái. |
| C4 | Khác định nghĩa thời gian: khoảng toàn trình có thể gồm bổ sung, chờ và xử lý, chưa phải chờ duyệt. |
| C5 | Nhu cầu thông tin cụ thể để bổ sung hiệu quả; cần làm rõ tiêu chí và cách thử thông báo. |
| C6 | Đề nghị thay hành vi trái thứ tự đã giao; cần phân tích tác động và đúng quyền quyết định. |

Bốn mục thuật ngữ có thể là số tiền hợp lệ, đủ điều kiện chọn cấp, đã chọn cấp và thời gian chờ duyệt. Cần thêm hoặc sửa nghĩa “đã phê duyệt” nếu thuật ngữ này tiếp tục dùng trong trạng thái nghiệp vụ. Chọn tên không đủ; phải có điều kiện và ví dụ.

| Phiếu | Kết quả đúng |
|---|---|
| X01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| X02 | Trả lại bổ sung; chưa chọn cấp duyệt. |
| X03 | Chuyển trưởng bộ phận. |
| X04 | Chuyển giám đốc. |

X02 và X04 có cùng số tiền nhưng khác chứng từ. Cặp này cho thấy số tiền hợp lệ chưa đồng nghĩa đủ điều kiện chọn cấp. X03 và X04 kiểm tra hai phía ngưỡng; X01 nhắc rằng kiểm tra số tiền phải đứng trước.

Hai phương án có thể khảo sát là làm rõ hướng dẫn chứng từ trước khi gửi và phản hồi cụ thể phần thiếu khi trả lại. Cần người sở hữu tiêu chí xác nhận nội dung, người gửi thử nhiệm vụ và dữ liệu gửi lại/chờ để đánh giá. Chưa được khẳng định các phương án chắc chắn giảm chờ nếu chưa có bằng chứng.

Bản ghi C6 tham khảo:

```text
Nội dung: Đề nghị cho phiếu 20 triệu đồng thiếu chứng từ vào giám đốc trước
Điều đã biết: Quy tắc có hiệu lực yêu cầu trả lại bổ sung trước chọn cấp
Tác động cần xem: Điều kiện tiếp nhận, hàng chờ, kiểm soát, trạng thái, ca kiểm thử và chỉ số
Nhu cầu phía sau: Cần hỏi rõ phần chờ muốn giảm và tình huống cụ thể
Quyền quyết định: Chưa xác nhận người được thay chính sách
Kết quả hiện tại: Chưa áp dụng đề nghị; X02 trả lại, chưa chọn cấp
Việc tiếp: BA làm rõ mục đích và tác động, trình đúng người nếu tiếp tục xem xét
```

Trước kết luận giảm chờ, cần định nghĩa đo, dữ liệu đường cơ sở, nguồn nguyên nhân và bằng chứng từ thử nghiệm hoặc giai đoạn sử dụng phù hợp. Cần xem phiếu còn chờ, chất lượng dữ liệu và thay đổi về lượng phiếu hoặc nhân sự, tránh quy mọi khác biệt cho một chức năng.

## 10. Liên hệ các tình huống khác của module

**Hoàn tiền:** đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Các bên có thể dùng “ba yêu cầu nhận được” và “hai lần hoàn” mà đều đang đếm đúng đối tượng riêng. Cần tách lần nhận thông điệp, yêu cầu nghiệp vụ và giao dịch hoàn. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn là 500.000 đồng, còn 400.000 đồng.

**Fit–Gap:** hai phương án CRM có thể cùng được gọi “đáp ứng” nhưng một bên nghĩa là có sẵn, bên khác nghĩa là cần tùy biến. Cần định nghĩa loại đáp ứng, phần thiếu, bằng chứng và tác động. Người bán muốn tính năng được nhìn nhận tốt, người dùng muốn làm được việc, kỹ thuật cần biết công sức tích hợp; so sánh phải dựa trên nhu cầu và tình huống chung.

**Nhà cung cấp:** ba hồ sơ độc lập với Fit–Gap phải loại bên chưa chứng minh đủ điều kiện trước chấm điểm. Nếu một bên muốn chấm điểm để bù cho bằng chứng còn thiếu, cần làm rõ đó là đề nghị trái cổng điều kiện. Ưu tiên thương mại hoặc ý kiến ủng hộ không tự thay quy tắc đã thống nhất.

**API giao hàng:** đối soát theo mã vận đơn và mã sự kiện cần thống nhất “gửi trùng”, “đến muộn”, “thiếu” và “đã xử lý”. Người phát có thể nói đã gửi trong khi người nhận nói chưa xử lý; hai câu có thể nói về hai bước khác nhau. Cần lần theo bằng chứng và trách nhiệm từng bước thay vì quy toàn bộ lỗi cho một bên.

## 11. Dấu hiệu bất đồng đã được xử lý đủ để tiếp tục

Các bên cần biết đang dùng thuật ngữ theo nghĩa nào, quy tắc nào có hiệu lực, quyết định nào đã đưa ra, ai chịu việc tiếp theo và điều gì còn chưa được chứng minh. Nếu vẫn còn bất đồng, phải ghi nó ảnh hưởng đến phần nào và có chặn bước tiếp theo hay không.

Trong hồ sơ năng lực BA, có thể lưu một bảng thuật ngữ trước–sau, ví dụ phân biệt và bản ghi quyết định có đánh đổi. Những sản phẩm này cần cho thấy bạn đã làm rõ khác biệt và đưa nó đến quyết định có căn cứ, không chỉ làm cuộc họp bớt tranh luận.