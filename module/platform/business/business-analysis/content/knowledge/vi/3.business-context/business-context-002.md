# Học nghiệp vụ một ngành qua giao dịch, thuật ngữ và quy định

Khi bước vào một ngành mới, BA có thể gặp nhiều tên gọi, biểu mẫu và hệ thống cùng lúc. Đọc một danh sách thuật ngữ giúp nhận ra từ, nhưng chưa đủ để hiểu một giao dịch có hợp lệ không, vì sao phải qua một bước hoặc ai có quyền quyết định khi phát sinh ngoại lệ.

Một cách học có hệ thống là bám vào ba điểm: **giao dịch thực hiện công việc gì, thuật ngữ diễn đạt ý nghĩa gì và quy định ràng buộc hành vi nào**. Ba điểm này phải được đối chiếu với nhau. Một trường dữ liệu tên “đã hoàn” chỉ có ý nghĩa khi biết nó nói về yêu cầu hoàn tiền, khoản tiền thực hiện thành công hay một thông báo được hệ thống tiếp nhận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Khám phá nghiệp vụ qua vòng đời của một giao dịch thay vì chỉ học tên màn hình.
- Xây dựng từ điển thuật ngữ có định nghĩa, ngữ cảnh, ví dụ và nguồn xác nhận.
- Phân biệt quy định bên ngoài, chính sách nội bộ, hợp đồng, hướng dẫn và cách làm thực tế.
- Tách lần gửi thông điệp kỹ thuật khỏi yêu cầu hoặc giao dịch nghiệp vụ.
- Biến điều chưa hiểu thành câu hỏi khảo sát và bằng chứng cần tìm, thay vì tự lấp khoảng trống bằng suy đoán.

## 1. Đừng cố học toàn bộ ngành trước khi bắt đầu

Một ngành có thể gồm nhiều chuỗi hoạt động: thu hút khách hàng, bán hàng, giao nhận, thanh toán, chăm sóc, xử lý khiếu nại và đối soát. BA cần hiểu bối cảnh chung, nhưng mức đào sâu phải theo quyết định đang hỗ trợ.

Nếu công việc là phân tích hoàn tiền, nên bắt đầu từ đặt hàng, thanh toán, yêu cầu hoàn, thực hiện hoàn và kiểm tra kết quả. Chưa cần học mọi nghiệp vụ quản lý kho đến cùng mức chi tiết, trừ khi việc trả hàng hoặc tình trạng hàng ảnh hưởng điều kiện hoàn.

Một bản đồ học ban đầu có thể gồm:

| Câu hỏi định hướng | Nội dung cần biết |
|---|---|
| Tổ chức phục vụ ai và tạo giá trị gì? | Khách hàng, bên hưởng lợi, sản phẩm hoặc dịch vụ, kết quả mong muốn. |
| Giao dịch nào thể hiện giá trị đó? | Đơn hàng, phiếu, hợp đồng, khoản thanh toán, yêu cầu dịch vụ. |
| Ai tham gia và ai quyết định? | Khách hàng, người vận hành, chủ quy trình, đối tác, bên kiểm soát. |
| Dữ liệu hoặc tiền đi qua đâu? | Hệ thống, chứng từ, đơn vị sở hữu dữ liệu và điểm chuyển giao trách nhiệm. |
| Điều gì làm giao dịch hợp lệ? | Điều kiện đầu vào, quyền hạn, quy tắc, nguồn bằng chứng. |
| Khi nào được xem là xong? | Trạng thái kết thúc, xác nhận từ bên liên quan và cách đối soát. |
| Ngoại lệ quan trọng là gì? | Thiếu dữ liệu, gửi trùng, thất bại, gửi lại, tranh chấp, sửa sai. |

Bản đồ là điểm bắt đầu cho khảo sát. Những nội dung chưa được xác nhận phải được đánh dấu, không trình bày như hiểu biết chắc chắn về toàn ngành.

## 2. Dùng một giao dịch để lần theo nghiệp vụ

### 2.1. Chọn mẫu có chủ đích

Bắt đầu với một giao dịch bình thường từ đầu đến cuối, sau đó bổ sung trường hợp ngoại lệ. Chỉ xem luồng thuận lợi có thể khiến BA bỏ sót phần vận hành tốn công nhất.

Nên chọn các mẫu phục vụ câu hỏi cụ thể, chẳng hạn:

- Một giao dịch thành công, đủ thông tin.
- Một giao dịch bị trả lại do thiếu đầu vào.
- Một giao dịch có giá trị đúng điều kiện biên.
- Một giao dịch thất bại hoặc cần gửi lại.
- Một giao dịch liên quan nhiều hệ thống và cần đối soát.

Đây là mẫu để học cơ chế, không tự động là mẫu đại diện về tần suất. Muốn kết luận “phần lớn giao dịch bị lỗi”, cần phương pháp chọn mẫu và dữ liệu phù hợp hơn một vài ví dụ được chọn vì có ngoại lệ.

### 2.2. Lập thẻ giao dịch

```text
Tên loại giao dịch:
Mục đích nghiệp vụ:
Sự kiện khởi tạo:
Các bên tham gia và quyền quyết định:
Mã định danh, dữ liệu đầu vào và chứng từ:
Các trạng thái có ý nghĩa:
Điều kiện chuyển trạng thái:
Tiền, dữ liệu hoặc quyền lợi thay đổi thế nào:
Điều kiện hoàn thành và bằng chứng:
Ngoại lệ, cách sửa và người xử lý:
Hệ thống tham gia, nơi đối soát:
Thuật ngữ chưa thống nhất và quy định cần xác nhận:
```

Không điền thẻ chỉ bằng cách nhìn tên trường trên màn hình. Hỏi người vận hành về một ví dụ cụ thể, đối chiếu dữ liệu và tìm nguồn quy tắc. Nếu một trạng thái không có bằng chứng chuyển vào hoặc chuyển ra rõ ràng, đó là điểm cần khảo sát thêm.

### 2.3. Hỏi bằng câu chuyện thật

Thay vì chỉ hỏi “quy trình hoàn tiền như thế nào?”, có thể yêu cầu: “Hãy mô tả lần gần nhất một yêu cầu hoàn được thực hiện thành công. Ai khởi tạo, ai kiểm tra và bằng chứng nào giúp chị biết tiền đã được hoàn?”.

Sau đó hỏi trường hợp đối chiếu: “Nếu nhận lại cùng yêu cầu vì người gửi không thấy phản hồi thì điều gì xảy ra?”. Hai câu chuyện giúp tìm sự khác nhau giữa quy trình dự kiến và cách hệ thống đang vận hành.

Dùng dữ liệu giả lập hoặc dữ liệu đã giảm chi tiết nhận diện khi đủ cho mục đích học. Không cần sao chép toàn bộ hồ sơ khách hàng để hiểu một điều kiện nghiệp vụ.

## 3. Xây từ điển thuật ngữ có ngữ cảnh

Một từ điển hữu ích không chỉ ghi từ tiếng Anh và bản dịch. Nó phải giúp người dùng phân biệt các khái niệm gần nhau và biết ai xác nhận ý nghĩa.

| Trường của mục từ | Ví dụ cho “yêu cầu hoàn tiền” |
|---|---|
| Thuật ngữ chuẩn trong phạm vi | Yêu cầu hoàn tiền. |
| Định nghĩa | Một đề nghị nghiệp vụ để thực hiện hoàn một số tiền liên quan đến giao dịch gốc. |
| Ngữ cảnh và phạm vi | Luồng hoàn tiền đơn hàng trong tình huống giả lập của bài. |
| Mã hoặc dữ liệu nhận diện | Mã yêu cầu hoàn và mã đơn hàng liên quan. |
| Ví dụ | R02 đề nghị hoàn 200.000 đồng cho đơn O01. |
| Không đồng nghĩa với | Lần gửi API, khoản hoàn đã thành công, yêu cầu trả hàng. |
| Nguồn và người xác nhận | Nguồn khảo sát, chủ nghiệp vụ phụ trách hoàn tiền được chỉ định. |
| Trạng thái mục từ | Đề xuất, đã xác nhận hoặc còn tranh luận. |

Định nghĩa ở bảng là cách dùng trong bài học. Ở tổ chức khác, cùng tên có thể được dùng cho đối tượng khác; BA cần kiểm tra trước khi tái sử dụng.

### Phân biệt những cặp từ dễ nhầm

| Cặp khái niệm | Điều cần phân biệt |
|---|---|
| Đơn hàng và lần thanh toán. | Một đơn hàng là cam kết hoặc đối tượng mua bán theo cách tổ chức định nghĩa; lần thanh toán là một hoạt động xử lý tiền. Không mặc định chúng có quan hệ một-một. |
| Yêu cầu hoàn và khoản hoàn thành công. | Đề nghị thực hiện chưa chứng minh tiền đã hoàn thành công. |
| Gửi lại và tạo mới. | Gửi lại có thể vẫn là cùng ý định nghiệp vụ; cần mã và quy tắc nhận diện. |
| Hủy đơn và hoàn tiền. | Hủy trạng thái đơn không tự chứng minh dòng tiền đã được đảo hoặc hoàn. |
| Sự kiện xảy ra và thông điệp được nhận. | Thời điểm hoạt động xảy ra có thể khác thời điểm hệ thống nhận thông báo. |
| Được phân công duyệt và được chấp thuận. | Có người nhận xử lý chưa có nghĩa yêu cầu đã được chấp thuận. |

Đây là các câu hỏi phân biệt khái niệm, không phải khẳng định mô hình dữ liệu của mọi ngành. BA cần làm rõ mối quan hệ thực trong phạm vi đang phân tích.

### Khi hai bên dùng cùng từ với nghĩa khác nhau

Giả sử nghiệp vụ dùng “đã hoàn” cho lúc ngân hàng xác nhận thành công, còn nhóm kỹ thuật dùng cho lúc đã nhận yêu cầu. BA nên:

1. Ghi cả hai cách dùng cùng người hoặc hệ thống sử dụng.
2. Xác định hai bên thực sự đang nói về hai sự kiện khác nhau hay một sự kiện được hiểu khác.
3. Đề xuất tên hoặc định nghĩa phân biệt, kèm ví dụ.
4. Nhờ đúng người xác nhận ý nghĩa và tác động đến trạng thái, báo cáo, giao tiếp với khách hàng.
5. Cập nhật tài liệu, ánh xạ trường và tiêu chí kiểm tra liên quan.

Không chọn tên của hệ thống có ảnh hưởng nhất làm “sự thật nghiệp vụ” mà chưa xem nguồn ý nghĩa. Cũng không chỉ sửa từ trong tài liệu khi hành vi hoặc dữ liệu phía sau vẫn đang sai.

## 4. Học quy định bằng nguồn, phạm vi và hành vi

“Quy định” trong giao tiếp hàng ngày có thể chỉ nhiều loại nguồn. Cần biết đang nói đến nguồn nào.

| Loại nguồn | Nội dung có thể cung cấp | Điều BA cần kiểm tra |
|---|---|---|
| Quy định bên ngoài áp dụng. | Những nghĩa vụ hoặc giới hạn liên quan trong phạm vi hoạt động. | Nguồn chính thức, phiên bản, phạm vi, ngày hiệu lực và cách giải thích bởi người có chuyên môn được giao. |
| Hợp đồng hoặc thỏa thuận. | Trách nhiệm, điều kiện dịch vụ, thời hạn và cơ chế xử lý giữa các bên. | Các bên, phạm vi, điều khoản liên quan và phiên bản có hiệu lực. |
| Chính sách nội bộ. | Thẩm quyền, điều kiện, mức kiểm soát và trách nhiệm. | Người ban hành, đối tượng áp dụng, ngày hiệu lực và ngoại lệ được cho phép. |
| Hướng dẫn vận hành. | Cách thực hiện công việc để tuân thủ các yêu cầu liên quan. | Hướng dẫn có khớp nguồn chính sách và thực tế không. |
| Cấu hình hoặc hành vi hệ thống. | Cách hệ thống hiện thực hóa một số quy tắc. | Có thể đang lỗi, cũ hoặc thiếu; không coi đây là nguồn chính sách duy nhất. |
| Cách làm được người vận hành kể lại. | Hoạt động thực tế, khó khăn và ngoại lệ. | Có căn cứ, được cho phép hay chỉ là thói quen xử lý. |

Không thể tự đặt một thứ tự đơn giản để xử lý mọi xung đột giữa các nguồn. Cần xác định nguồn nào áp dụng cho câu hỏi cụ thể và chuyển phần cần giải thích hoặc quyết định đến đúng người có thẩm quyền. BA ghi tác động và bằng chứng; không tự diễn giải một nguồn ngoài chuyên môn thành kết luận chắc chắn.

### Chuyển một quy định thành câu hỏi kiểm tra được

Một thẻ quy tắc nên có:

```text
Mã, tên và phát biểu quy tắc:
Nguồn, phiên bản, phần liên quan:
Phạm vi và ngày hiệu lực:
Điều kiện kích hoạt:
Hành vi bắt buộc hoặc bị chặn:
Vai trò có trách nhiệm, thẩm quyền:
Dữ liệu/chứng từ để kiểm tra:
Ngoại lệ đã được xác nhận:
Ví dụ bình thường, điều kiện biên và không hợp lệ:
Người xác nhận, câu hỏi còn mở:
```

Không chỉ chép đoạn văn vào đặc tả rồi coi là đã hiểu. Cần xác định quy tắc ảnh hưởng bước nào, dữ liệu nào và hành vi nào có thể kiểm tra.

### Ví dụ độc lập về chính sách duyệt phiếu

Dữ kiện giả lập trong mô-đun quy định: trước tiên số tiền phải là **số nguyên dương**; nếu hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung **trước khi chọn cấp duyệt**; nếu hợp lệ và đủ chứng từ thì **dưới 20.000.000 đồng** do trưởng bộ phận duyệt, **từ 20.000.000 đồng** do giám đốc duyệt.

Học được tên “phiếu chi” chưa đủ. BA còn cần hiểu:

- “Hợp lệ” đang chỉ điều kiện số tiền hay toàn bộ điều kiện được phân cấp? Cần dùng từ rõ trong tài liệu.
- Phiếu 25 triệu thiếu chứng từ phải được trả lại, không chọn giám đốc trước.
- Phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc.
- Số có phần lẻ không phải số nguyên; không tự làm tròn để hợp thức hóa đầu vào.
- “Duyệt” có thể bị dùng để chỉ phân công, xem xét hoặc chấp thuận; phải tách nghĩa.

Thời gian chờ và tỷ lệ sai cấp là kết quả cần đo của tình huống duyệt phiếu. Đây là bối cảnh độc lập, không dùng dữ liệu của nó để tính số tiền hoàn trong tình huống tiếp theo.

## 5. Tình huống chính: học nghiệp vụ hoàn tiền qua một đơn hàng

### 5.1. Dữ kiện giả lập

Một đơn hàng O01 có giá trị **900.000 đồng**. Có hai yêu cầu hoàn tiền:

- R01: **300.000 đồng**.
- R02: **200.000 đồng**; yêu cầu thứ hai được gửi trùng một lần.

Giả định phục vụ đối chiếu trong bài: R01 và R02 đều đã được thực hiện thành công, bản gửi trùng của R02 không phải một yêu cầu mới và không tạo khoản hoàn thành công bổ sung. Các giá trị tiền đều là đồng Việt Nam. Không có phí, lãi, thuế điều chỉnh hoặc giao dịch khác được đưa vào phép tính của bài.

Ba bản gửi kỹ thuật thể hiện hai yêu cầu nghiệp vụ:

| Lần gửi | Mã đơn hàng | Mã yêu cầu hoàn | Số tiền | Ý nghĩa |
|---|---|---|---:|---|
| T01 | O01 | R01 | 300.000 | Bản gửi của yêu cầu R01. |
| T02 | O01 | R02 | 200.000 | Bản gửi đầu của R02. |
| T03 | O01 | R02 | 200.000 | Gửi lại cùng R02, không phải yêu cầu hoàn mới. |

```text
Tổng hoàn thành công đúng = 300.000 + 200.000 = 500.000 đồng
Phần giá trị đơn hàng chưa hoàn = 900.000 − 500.000 = 400.000 đồng
```

Cộng ba dòng thông điệp thành 700.000 đồng là đếm trùng R02. Chỉ khử trùng theo số tiền cũng sai về nguyên tắc: hai yêu cầu độc lập có thể cùng số tiền. Cần hiểu mã định danh và ý nghĩa nghiệp vụ, không đoán theo trường trông giống nhau.

### 5.2. Lần theo tiền, trạng thái và bằng chứng

BA nên hỏi:

- Ai tạo yêu cầu, từ căn cứ nào và ai có quyền chấp thuận nếu luồng có bước đó?
- “Đã nhận”, “được chấp thuận”, “đã gửi xử lý” và “thành công” khác nhau thế nào?
- Bằng chứng nào xác nhận thành công và ai cung cấp?
- Mã yêu cầu được tạo ở đâu, có giữ nguyên khi gửi lại không?
- Nếu người gọi không nhận được phản hồi, làm sao biết kết quả cũ trước khi tạo hành động mới?
- Nếu cùng mã nhưng số tiền khác nhau, ai quyết định cách xử lý và dựa trên quy tắc nào?
- Đối soát với nguồn nào, theo kỳ nào và ai xử lý sai lệch?

Những câu hỏi này phát hiện khoảng trống cần làm rõ. Bài không tự quy định rằng mọi tổ chức phải dùng cùng một luồng duyệt hoàn hoặc cùng một cơ chế kỹ thuật.

### 5.3. Không suy rộng phép tính sang khái niệm chưa được định nghĩa

400.000 đồng trong bài là **phần giá trị đơn hàng chưa hoàn theo các giao dịch đã cho**. Không tự gọi đây là lợi nhuận, doanh thu đã ghi nhận, số dư tài khoản hay tiền có thể rút. Các khái niệm đó cần dữ kiện và quy tắc riêng.

Cũng không thể kết luận một trạng thái “thành công” trên màn hình là bằng chứng cuối cùng nếu chưa hiểu nguồn cập nhật. Trong bài, thành công được nêu là giả định dữ liệu để luyện đối chiếu; trong khảo sát thật, cần xác nhận nguồn và điều kiện của nó.

## 6. Khi giao dịch đi qua nhiều hệ thống

Một giao dịch nghiệp vụ có thể tạo nhiều thông điệp. Một thông điệp cũng có thể được gửi lại. Vì thế, BA phải phân biệt mã đối tượng nghiệp vụ, mã yêu cầu và mã sự kiện kỹ thuật trong bối cảnh cụ thể.

Ví dụ độc lập: trong API giao hàng, đối soát theo **mã vận đơn và mã sự kiện** để xác định sự kiện liên quan và nhận diện bản gửi trùng. Sự kiện có thể đến sai thứ tự hoặc bị thất lạc; thứ tự hệ thống nhận chưa chắc là thứ tự nghiệp vụ xảy ra.

BA cần hiểu ý nghĩa sự kiện và nguồn có quyền xác nhận trạng thái. Nhóm phân tích hệ thống làm rõ cách liên kết mã, lưu thời điểm xảy ra/nhận, phát hiện thiếu và xử lý trùng. Không tự tạo một sự kiện chưa có bằng chứng để làm chuỗi trạng thái trông hoàn chỉnh.

Các mã dùng ở hoàn tiền và giao hàng không thể sao chép máy móc. `Mã yêu cầu hoàn` trả lời câu hỏi về ý định hoàn; cặp `mã vận đơn + mã sự kiện` trả lời câu hỏi nhận diện sự kiện giao hàng trong dữ kiện đã cho. Phải học ý nghĩa mã trước khi đề xuất cách đối soát.

## 7. Biến điều chưa biết thành kế hoạch học

Có thể giữ một danh sách gọn:

| Điều chưa biết | Tác động nếu hiểu sai | Nguồn hoặc người cần hỏi | Bằng chứng cần có | Trạng thái |
|---|---|---|---|---|
| “Đã hoàn” nghĩa là đã nhận yêu cầu hay tiền đã thành công? | Báo sai cho khách hàng, tính sai tiền. | Chủ nghiệp vụ và nhóm phụ trách thanh toán. | Định nghĩa trạng thái, ví dụ và nguồn kết quả. | Cần xác nhận. |
| Gửi lại có giữ mã yêu cầu không? | Không nhận diện được trùng. | Nhóm tạo yêu cầu và nhóm nhận API. | Hợp đồng API, nhật ký của một lần gửi lại. | Cần đối chiếu. |
| Ai có quyền cho ngoại lệ? | Tự chấp thuận hành vi không được phép. | Chủ quy trình hoặc cơ chế quản trị. | Chính sách và quyết định áp dụng. | Cần xác nhận. |
| Báo cáo tính theo yêu cầu hay thông điệp? | Đếm trùng số lượng và số tiền. | Người phụ trách báo cáo, chủ dữ liệu. | Công thức, dữ liệu nguồn và ví dụ kiểm tra. | Cần kiểm chứng. |

Ưu tiên học theo rủi ro và nhu cầu quyết định. Khái niệm ảnh hưởng đến tiền hoặc thẩm quyền cần được kiểm chứng trước khi đưa vào hành vi giải pháp. Thuật ngữ trang trí hoặc chi tiết chưa thuộc phạm vi có thể để sau.

Khi nhận được câu trả lời, cập nhật từ điển, thẻ quy tắc và các yêu cầu liên quan. Ghi nguồn, thời điểm và người xác nhận. Không để hiểu biết chỉ nằm trong trí nhớ của BA hoặc tin nhắn không có liên kết.

## 8. Bài thực hành: đừng để thông điệp thay thế ý nghĩa giao dịch

### Đề bài

Dùng nguyên dữ kiện O01, R01, R02 và T01–T03 ở mục 5. Hai yêu cầu hoàn độc lập đã thành công; T03 gửi lại cùng R02 và không tạo thêm khoản hoàn.

Sau buổi khảo sát, một thành viên viết bản tóm tắt:

> “Đơn O01 có ba lần hoàn vì có ba dòng API, tổng hoàn là 700.000 đồng. Hệ thống báo đã hoàn nên mọi lần gửi đều được xem là giao dịch thành công mới. Đơn còn doanh thu ròng 200.000 đồng. Chúng ta không cần giữ mã yêu cầu vì có số tiền là đủ để phát hiện trùng.”

Một người vận hành bổ sung: “Ở chỗ tôi, chữ ‘đã hoàn’ đôi khi chỉ có nghĩa đã tiếp nhận yêu cầu”. Chủ nghiệp vụ chưa xác nhận cách dùng từ này. Nhóm chỉ có đoạn hướng dẫn cũ không ghi ngày hiệu lực, chưa có nguồn quy định hiện hành cho các trường hợp ngoại lệ.

Thực hiện:

1. Chỉ ra từng kết luận sai hoặc chưa có căn cứ trong bản tóm tắt.
2. Tính tổng hoàn thành công và phần giá trị đơn hàng chưa hoàn, dùng đúng tên khái niệm.
3. Viết ít nhất sáu mục từ cần thống nhất; mỗi mục có định nghĩa trong phạm vi bài, ví dụ hoặc điều không đồng nghĩa.
4. Nêu năm câu hỏi khảo sát tiếp theo, ghi nguồn cần hỏi hoặc bằng chứng cần tìm.
5. Lập một thẻ quy tắc cho việc gửi lại R02 không tạo thêm khoản hoàn. Tách dữ kiện bài học khỏi nội dung cần xác nhận trong tổ chức thật.
6. Giải thích cách xử lý đoạn hướng dẫn cũ và lời kể khác nhau về “đã hoàn”.

Hãy tự làm trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Những kết luận sai hoặc thiếu căn cứ**

- Có ba dòng API không có nghĩa có ba yêu cầu hoàn độc lập. T03 vẫn là R02.
- Tổng 700.000 đồng đã cộng trùng 200.000 đồng của R02.
- Trạng thái tên “đã hoàn” chưa tự chứng minh mỗi lần gửi là một khoản hoàn mới; ý nghĩa trạng thái đang chưa thống nhất.
- “Doanh thu ròng 200.000 đồng” vừa dùng phép tính sai vừa dùng khái niệm không có dữ liệu và quy tắc xác định trong bài.
- Số tiền không đủ để nhận diện trùng; có thể có nhiều yêu cầu độc lập cùng số tiền.

**2. Phép tính đúng**

```text
Hai yêu cầu độc lập: R01 300.000 đồng và R02 200.000 đồng
Tổng hoàn thành công: 500.000 đồng
Phần giá trị đơn hàng chưa hoàn: 400.000 đồng
```

Không gọi phần giá trị chưa hoàn là lợi nhuận hoặc số dư tiền. Bài chỉ cho đủ dữ kiện để tính hai đại lượng trên.

**3. Một bộ mục từ phù hợp**

| Thuật ngữ | Định nghĩa trong phạm vi bài | Điểm phân biệt |
|---|---|---|
| Đơn hàng O01 | Đối tượng mua bán được cho có giá trị 900.000 đồng. | Không phải một thông điệp API. |
| Yêu cầu hoàn | Một đề nghị nghiệp vụ nhận diện bằng R01 hoặc R02 trong bài. | R02 gửi hai lần vẫn là một yêu cầu. |
| Lần gửi | Một lần truyền yêu cầu, nhận diện bằng T01, T02 hoặc T03 trong dữ liệu bài. | Không tự tương đương khoản hoàn độc lập. |
| Gửi trùng | Lần gửi lại cùng yêu cầu đã được nhận diện. | Không nhận diện chỉ bằng việc cùng số tiền. |
| Hoàn thành công | Kết quả được giả định cho R01 và R02 trong bài. | Trong tổ chức thật cần xác nhận bằng chứng và nguồn trạng thái. |
| Tổng hoàn thành công | Tổng giá trị của các khoản hoàn độc lập đã thành công. | Không cộng mọi bản gửi kỹ thuật. |
| Phần giá trị chưa hoàn | Giá trị đơn 900.000 trừ tổng hoàn thành công đã cho. | Không đồng nghĩa doanh thu hoặc lợi nhuận. |

Có thể thêm “đối soát”, “mã yêu cầu”, “trạng thái”, “gửi lại” nếu định nghĩa và ngữ cảnh rõ. Không cần tạo nhiều mục chỉ để đạt số lượng.

**4. Các câu hỏi khảo sát tiếp**

- Ai tạo mã yêu cầu và mã có giữ nguyên khi gửi lại không? Đối chiếu hợp đồng API và nhật ký hai phía.
- “Đã hoàn” ở từng hệ thống nghĩa là sự kiện nào? Hỏi chủ nghiệp vụ cùng người phụ trách dữ liệu, xem ví dụ trạng thái cụ thể.
- Nguồn nào xác nhận hoàn thành công? Tìm bằng chứng xử lý và cách đối soát đã được xác nhận.
- Khi không nhận được phản hồi, người gửi phải tra cứu hay gửi lại thế nào? Đối chiếu quy trình và hành vi thực tế.
- Nếu cùng mã nhưng số tiền khác, ai xử lý và quy tắc nào áp dụng? Tìm chính sách, hợp đồng cùng người có thẩm quyền xác nhận.
- Đoạn hướng dẫn cũ còn hiệu lực trong phạm vi nào? Tìm người phụ trách, bản hiện hành và quyết định liên quan.

**5. Thẻ quy tắc minh họa**

```text
Mã: RF-DUP-01
Phát biểu: Bản gửi lại cùng yêu cầu R02 không tạo thêm khoản hoàn.
Nguồn: Dữ kiện giả lập của bài học.
Phạm vi: Đơn O01, yêu cầu R02 200.000 đồng; R01 và R02 đã thành công.
Kích hoạt: Nhận T03, cùng yêu cầu R02 với T02.
Kết quả cần giữ: Tổng hoàn thành công là 500.000 đồng.
Ví dụ sai: Cộng T01 + T02 + T03 thành 700.000 đồng.
Cần xác nhận khi áp dụng thật: phạm vi duy nhất của mã, thời hạn lưu dấu,
  cách xử lý gửi đồng thời, gửi lại khi kết quả chưa rõ và dữ liệu xung đột.
```

Thẻ không tự quy định cơ chế cơ sở dữ liệu hoặc quy trình phê duyệt hoàn của tổ chức thật. Nó nối ý nghĩa nghiệp vụ với câu hỏi cần làm rõ cho thiết kế.

**6. Xử lý nguồn chưa chắc chắn**

Giữ đoạn hướng dẫn cũ như một nguồn cần kiểm tra, không mặc định nó còn hiệu lực hoặc vô giá trị. Tìm phiên bản, người phụ trách, phạm vi và nguồn xác nhận hiện hành. Ghi sự khác nhau giữa hướng dẫn, lời kể và hành vi hệ thống.

Với “đã hoàn”, ghi cả hai cách dùng, xác định sự kiện thực mà từng bên muốn diễn đạt và thống nhất tên/định nghĩa trước khi dùng làm căn cứ báo cáo hoặc giao tiếp với khách hàng. Khi chưa thống nhất, phải nêu rõ câu hỏi mở, tránh biến một nhãn trạng thái thành kết luận về tiền đã thực hiện.

Học nghiệp vụ đạt mục đích khi BA giải thích được giao dịch, dùng thuật ngữ nhất quán và chỉ ra căn cứ của các quy tắc quan trọng. Những phần chưa hiểu phải trở thành câu hỏi có nguồn kiểm chứng, thay vì được che bằng từ chuyên ngành hoặc một mô hình trông có vẻ đầy đủ.