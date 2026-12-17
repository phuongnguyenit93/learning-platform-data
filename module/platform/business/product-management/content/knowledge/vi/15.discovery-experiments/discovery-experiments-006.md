# Kiểm chứng giá trị qua prototype và kịch bản tác vụ thực tế

> **Trọng tâm bài học:** Kiểm chứng xem kết quả do prototype hỗ trợ có đủ giá trị để người dùng cân nhắc đổi cách làm trong một tác vụ thực tế hay không. **Nguyên tắc cốt lõi:** Xuất phát từ quyết định cần đưa ra, quan sát hành vi cùng các đánh đổi và chỉ kết luận trong phạm vi bằng chứng thu được, không đồng nhất hoàn thành giao diện với tạo ra giá trị.

## Mục tiêu học tập

- Biến giả thuyết giá trị thành một thử nghiệm có hành vi quan sát được.
- Chọn độ trung thực của prototype theo rủi ro cần kiểm chứng.
- Viết kịch bản tác vụ phản ánh hoàn cảnh, mục tiêu và ràng buộc thực tế, không hướng dẫn đường bấm.
- Phân biệt bằng chứng về nhu cầu, khả năng sử dụng, niềm tin và ý định chuyển đổi.
- Đưa ra quyết định tiếp theo về giải pháp, ưu tiên và thử nghiệm, không diễn giải quá mức dữ liệu prototype.

## 1. Prototype trả lời câu hỏi gì trong khám phá sản phẩm?

Một prototype là mô hình được tạo ra để học trước khi đầu tư xây dựng sản phẩm hoàn chỉnh. Nó có thể là bản phác trên giấy, luồng màn hình bấm được, bảng tính có thao tác thủ công phía sau hoặc một phiên bản chạy bằng dữ liệu mẫu. Giá trị của prototype không nằm ở mức độ giống sản phẩm thật, mà ở việc nó giúp nhóm giảm một bất định quan trọng đến đâu.

Trong quản lý sản phẩm, câu hỏi cần kiểm chứng không chỉ là **“Người dùng có sử dụng được không?”**, mà còn là **“Giải pháp có giúp họ đạt kết quả đáng quan tâm, tốt hơn cách đang làm và đủ đáng để thay đổi hành vi không?”**

Một người hoàn thành luồng prototype rất nhanh vẫn có thể không cần sản phẩm. Ngược lại, một người gặp khó khăn với nút bấm vẫn có thể rất cần kết quả mà giải pháp hứa hẹn. Hai trường hợp này dẫn tới hai quyết định khác nhau: xem lại giả thuyết giá trị hoặc sửa thiết kế tương tác.

## 2. Tách bốn loại bất định trước khi dựng màn hình

| Bất định | Câu hỏi cốt lõi | Bằng chứng có thể thu từ prototype | Điều prototype chưa đủ chứng minh |
|---|---|---|---|
| Vấn đề | Tình huống này có xảy ra và gây tổn thất đáng kể không? | Người tham gia liên hệ được với sự kiện gần đây, cung cấp cách xử lý và hệ quả cụ thể | Tần suất trên toàn thị trường nếu mẫu chưa đại diện |
| Giá trị | Kết quả mới có đáng để thay cách làm hiện tại không? | Họ lựa chọn kết quả, chấp nhận đánh đổi thực tế, có bước tiếp theo phù hợp | Giá trị bền vững khi dùng nhiều tuần hoặc nhiều tháng |
| Khả năng sử dụng | Họ có hiểu và hoàn thành tác vụ không? | Thành công, lỗi, điểm ngập ngừng, mức trợ giúp cần thiết | Khả năng vận hành ổn định của hệ thống thật |
| Tính khả thi và kinh doanh | Có thể cung cấp giải pháp với chi phí, dữ liệu và mô hình vận hành phù hợp không? | Phát hiện yêu cầu dữ liệu, phê duyệt, hỗ trợ hoặc phụ thuộc mới | Hiệu năng kỹ thuật, chi phí ở quy mô lớn, khả năng sinh lời |

Các bất định có thể xuất hiện cùng lúc. Cần ghi rõ thử nghiệm này ưu tiên trả lời câu hỏi nào. Nếu vừa giới thiệu một khái niệm hoàn toàn mới, vừa kiểm tra giá, vừa yêu cầu tìm chức năng ẩn trong giao diện nhiều tầng, nhóm sẽ khó biết một phản ứng tiêu cực đến từ đâu.

**Nguyên tắc:** lấy quyết định cần đưa ra làm điểm xuất phát, sau đó mới chọn prototype và tác vụ. Không dựng giao diện đẹp trước rồi đi tìm câu hỏi để hợp thức hóa nó.

```mermaid
flowchart TD
    A["Xác định quyết định sản phẩm"] --> B["Chọn giả thuyết rủi ro và bằng chứng phản bác"]
    B --> C["Dựng prototype đủ dữ liệu và nhánh ngoại lệ"]
    C --> D["Giao tác vụ trung lập cho đúng người"]
    D --> E["Ghi hành vi, mức trợ giúp và đánh đổi"]
    E --> F{"Đủ bằng chứng và qua rào chắn?"}
    F -->|Có| G["Kiểm tra rủi ro còn lại trước pilot"]
    F -->|Chưa hoặc có hiểu nhầm nghiêm trọng| H["Sửa giả thuyết hoặc mô hình rồi thử lại"]
    H --> B
```

Nhánh quay lại giữ cho nhóm xử lý đúng nguồn bất định. Một tác vụ không đạt do thiếu dữ liệu mô phỏng cần sửa mô hình; lời khen nhưng không có lý do đổi cách làm cần xem lại giả thuyết giá trị.

## 3. Từ giả thuyết giá trị đến kế hoạch thử nghiệm

### 3.1. Mô tả giá trị theo kết quả, không theo tính năng

Giả thuyết yếu:

> Quản lý cửa hàng sẽ thích chức năng đổi ca tự động.

Giả thuyết có thể kiểm chứng tốt hơn:

> Với quản lý cửa hàng có lịch làm việc thay đổi sát ngày, một luồng đề xuất người thay ca có giải thích điều kiện phù hợp sẽ giúp họ xác định phương án bố trí nhân sự mà không phải nhắn hỏi từng người, đồng thời vẫn kiểm soát được yêu cầu kỹ năng và việc phê duyệt.

Giả thuyết thứ hai nêu rõ:

- **Ai:** quản lý cửa hàng, không phải mọi người lao động.
- **Khi nào:** xuất hiện thay đổi sát ngày, không phải lúc lập lịch từ đầu.
- **Kết quả:** tìm được phương án bố trí hợp lệ với ít phối hợp hơn.
- **Cơ chế tạo giá trị:** đề xuất có giải thích thay vì danh sách tên đơn thuần.
- **Ràng buộc:** kỹ năng, tình trạng sẵn sàng, thẩm quyền phê duyệt.
- **Đối chiếu:** nhắn hỏi từng người theo cách đang làm.

### 3.2. Gắn thử nghiệm với một quyết định

Trước buổi thử, hoàn thành một thẻ thử nghiệm ngắn:

```text
Quyết định: Có đầu tư một pilot đổi ca giới hạn tại vài cửa hàng hay không?

Giả định rủi ro nhất:
Quản lý chấp nhận dùng đề xuất thay ca nếu hiểu vì sao đề xuất phù hợp
và vẫn giữ quyền phê duyệt.

Đối tượng:
Quản lý trực tiếp xử lý các yêu cầu đổi ca gần đây.

Tình huống:
Một nhân viên báo không thể làm ca ngày mai; cửa hàng vẫn phải đủ người
và có ít nhất một người đủ kỹ năng phụ trách quầy pha chế.

Prototype:
Luồng bấm được, dữ liệu giả lập, có đề xuất phù hợp và không phù hợp,
có thể từ chối đề xuất và quay lại cách xử lý khác.

Bằng chứng chính:
Quản lý chọn được phương án hợp lệ, giải thích được vì sao,
nhận ra trạng thái chưa xác nhận và chỉ ra điều kiện để dùng ngoài thực tế.

Bằng chứng phản bác:
Không có vấn đề đủ đáng quan tâm; vẫn phải nhắn hỏi từng người;
không tin dữ liệu; hoặc giải pháp tạo rủi ro bố trí thiếu kỹ năng.

Quyết định tiếp theo:
Tiếp tục pilot, sửa giả thuyết/luồng rồi thử lại, hoặc dừng hướng giải pháp.
```

Không cần ghi mọi chỉ số có thể đo. Chọn một vài bằng chứng có khả năng thay đổi quyết định. Mỗi tác vụ nên gắn được với ít nhất một câu hỏi nghiên cứu; mỗi câu hỏi quan trọng cần có cách quan sát hoặc đối chiếu, không chỉ một câu hỏi “anh/chị có thích không?”.

### 3.3. Định nghĩa trước “đạt kết quả”

Nếu chỉ ghi “đổi ca thành công”, người điều phối dễ chấm thành công khi người tham gia bấm đến màn hình cuối. Thay vào đó, định nghĩa thành công theo trạng thái nghiệp vụ:

- Nhân sự được đề xuất đáp ứng điều kiện kỹ năng và không trùng ca.
- Người dùng nhận biết sự khác nhau giữa đề xuất, lời mời đang chờ và lịch đã xác nhận.
- Quản lý biết ai còn phải thực hiện bước tiếp theo.
- Không phát sinh hiểu nhầm rằng hệ thống đã bảo đảm người thay ca đồng ý.

Một màn hình “Hoàn tất” không thay thế các điều kiện trên. Đặc biệt, một phương án nhanh nhưng sai ràng buộc không phải là bằng chứng tạo giá trị.

## 4. Chọn độ trung thực theo điều cần học

Độ trung thực có nhiều chiều: hình ảnh, tương tác, dữ liệu, nội dung, logic nghiệp vụ và cách vận hành. Không nhất thiết tăng tất cả cùng lúc.

| Hình thức | Hợp để kiểm chứng | Giới hạn cần công bố và tính đến |
|---|---|---|
| Phác giấy hoặc storyboard | Người dùng hiểu lời hứa giá trị, thấy tình huống có liên quan không | Khó quan sát thao tác tự nhiên; không phù hợp để so tốc độ |
| Luồng màn hình bấm được | Cách hiểu thông tin, thứ tự quyết định, sự tự chủ trong tác vụ | Các nhánh cố định có thể che giấu độ phức tạp thật |
| Prototype có dữ liệu và quy tắc mô phỏng | Cách xử lý trường hợp lệch chuẩn, vai trò của dữ liệu và mức tin cậy | Quy tắc có thể chưa tích hợp với hệ thống thật |
| Concierge hoặc xử lý thủ công có hỗ trợ | Người dùng có coi kết quả là hữu ích trong công việc thật không | Công sức con người và chất lượng phục vụ khó giữ ở quy mô lớn |
| Pilot giới hạn bằng sản phẩm chạy được | Hành vi sử dụng trong bối cảnh thật, độ tin cậy, lặp lại | Tốn công và cần kiểm soát rủi ro vận hành nhiều hơn |

Với bài toán đổi ca, hình ảnh không cần hoàn thiện như sản phẩm phát hành. Nhưng dữ liệu về kỹ năng, lịch trùng, thời điểm cập nhật và trạng thái chờ xác nhận phải đủ rõ vì chính chúng quyết định người quản lý có tin kết quả hay không.

### 4.1. Tạo đủ phạm vi để người dùng có lựa chọn thực

Một prototype chỉ có một nút bấm được và luôn dẫn đến kết quả tốt là bài diễn tập có hướng dẫn, không phải phép kiểm chứng mạnh. Tùy câu hỏi, cần có:

- Đường chấp nhận, từ chối và xem chi tiết đề xuất.
- Trường hợp không có phương án phù hợp.
- Trạng thái đang chờ, thất bại hoặc cần người khác xác nhận.
- Cách quay lại, sửa lựa chọn và tiếp tục dùng cách hiện tại.
- Thông tin đủ để người tham gia nhận diện một phương án không hợp lệ.

Không cần xây mọi nhánh. Có thể chuẩn bị các màn hình hoặc thẻ thông tin thay thế cho những nhánh liên quan tới giả thuyết. Khi prototype không hỗ trợ một hành động hợp lý, ghi nhận đó là giới hạn mô hình thay vì chấm người dùng thất bại.

### 4.2. Tránh “phép màu” tạo giá trị giả

Giả sử prototype tự biết ai rảnh, ai đủ kỹ năng và ai sẵn lòng đổi ca, nhưng sản phẩm thật chưa có nguồn dữ liệu đó. Kết quả tốt chỉ chứng minh rằng người dùng muốn một lời giải lý tưởng. Nó chưa chứng minh nhóm có thể cung cấp giá trị ấy.

Vì vậy, cần ghi riêng:

1. Dữ liệu nào đang được giả lập.
2. Công đoạn nào do người điều phối hoặc nhân viên hỗ trợ làm thay.
3. Độ trễ nào bị rút ngắn so với thực tế.
4. Điều kiện nào phải tồn tại để chuyển từ prototype sang pilot.

Không diễn giải thời gian vài giây trong mô hình thành cam kết tiết kiệm thời gian ngoài thực tế nếu các công đoạn chờ và nhập dữ liệu đã bị bỏ đi.

## 5. Thiết kế kịch bản tác vụ thực tế nhưng không dẫn dắt

### 5.1. Một kịch bản tốt cần những thành phần nào?

Một kịch bản tác vụ nên cho người tham gia biết:

- Họ đang ở vai trò nào và tình huống khởi phát ra sao.
- Họ muốn đạt kết quả gì, vì sao kết quả đó quan trọng.
- Những dữ kiện, tài nguyên và giới hạn cần tuân thủ.
- Trạng thái nào có thể xem là hoàn tất hoặc lúc nào cần dừng.

Kịch bản không nên nói tên nút, thứ tự màn hình hay kết luận mong muốn. Nếu câu hỏi nghiên cứu là khả năng hiểu giá trị của đề xuất, câu “Hãy chọn đề xuất thông minh để tiết kiệm thời gian” đã đưa cả giải pháp lẫn đánh giá tích cực vào đầu người dùng.

| Kịch bản dẫn dắt | Kịch bản phù hợp hơn |
|---|---|
| Bấm “Đổi ca”, chọn người phù hợp rồi xác nhận | Một nhân viên báo không thể đi làm ngày mai. Hãy xử lý để cửa hàng vẫn đủ người theo các điều kiện đã cho |
| Dùng gợi ý của hệ thống để tìm người nhanh hơn | Bạn cần quyết định cách giải quyết. Bạn có thể sử dụng thông tin trong công cụ hoặc cho biết bạn sẽ làm cách khác |
| Kiểm tra biểu tượng cảnh báo màu đỏ | Trước khi chốt phương án, hãy xem bạn đã có đủ thông tin để chịu trách nhiệm cho quyết định chưa |
| Bạn thấy tính năng này tiết kiệm thời gian chứ? | So với lần gần nhất bạn xử lý việc tương tự, những bước nào còn cần làm thêm? |

### 5.2. Giữ độ thật ở ràng buộc, không ở chi tiết trang trí

Tên người và cửa hàng có thể là giả. Nhưng ràng buộc phải giống công việc thật. Ví dụ, nếu quản lý thực tế phải hỏi người lao động có đồng ý hay không, tác vụ không được coi việc đổi lịch đơn phương là kết quả hợp lệ.

Nếu dùng một sự kiện thật của người tham gia, hãy xin phép và loại bỏ thông tin định danh không cần thiết. Có thể cho họ tự thay tên người và số liệu nhạy cảm bằng ký hiệu. Không yêu cầu đưa dữ liệu khách hàng, hồ sơ nhân sự hoặc tài khoản thật vào một prototype chưa được kiểm soát.

### 5.3. Bao gồm cả đường không thuận lợi

Một bộ tác vụ nhỏ thường có thể gồm:

1. **Tác vụ lõi:** hoàn thành công việc phổ biến với dữ kiện đủ.
2. **Tác vụ có đánh đổi:** phương án nhanh nhất không đáp ứng một điều kiện quan trọng.
3. **Tác vụ không thể hoàn tất ngay:** chưa có người nhận hoặc dữ liệu chưa cập nhật.

Không biến buổi thử thành bài kiểm tra trí nhớ. Chỉ chọn các biến thể có thể làm thay đổi quyết định sản phẩm. Nên cho xem tác vụ tiếp theo sau khi tác vụ trước đã kết thúc để tránh lộ logic cần tự phát hiện.

### 5.4. Có đối chứng với cách đang làm

Đặt một phương án mới cạnh “không làm gì” dễ làm nó có vẻ hấp dẫn. Đối chứng đúng thường là công cụ và thói quen hiện tại: nhóm chat, bảng tính, cuộc gọi, giấy ghi chú hoặc giao cho đồng nghiệp.

Có thể yêu cầu người tham gia:

- Kể lại một lần gần đây, theo thứ tự các bước và ai đã tham gia.
- Minh họa bằng mẫu đã ẩn thông tin nhạy cảm nếu họ đồng ý.
- Giải cùng một loại vấn đề bằng cách hiện tại và prototype, với dữ kiện tương đương.

Nếu so sánh hai cách trong cùng buổi, lưu ý hiệu ứng học: làm một tác vụ trước giúp người tham gia hiểu dữ liệu khi làm tác vụ sau. Có thể đổi thứ tự giữa các người tham gia và dùng hai bộ dữ kiện tương đương. Chỉ so thời gian khi điểm bắt đầu, điểm kết thúc và phạm vi công việc là tương đương. Một prototype không thực sự gửi lời mời không thể được so trực tiếp với cả quy trình chờ đồng nghiệp phản hồi.

## 6. Chọn người tham gia và bối cảnh quan sát

Người thử cần phù hợp với giả thuyết, không chỉ dễ mời. Với thử nghiệm đổi ca, ưu tiên người trực tiếp xử lý thay đổi lịch và nhớ được tình huống gần đây. Nếu chỉ mời quản lý cấp vùng, họ có thể đánh giá ý tưởng tích cực nhưng không biết các thao tác hàng ngày.

Một bộ câu hỏi sàng lọc có thể gồm:

- Vai trò của anh/chị trong việc lập và điều chỉnh lịch làm việc là gì?
- Lần gần nhất một ca phải thay đổi diễn ra khi nào? Anh/chị đã tham gia bước nào?
- Cửa hàng đang dùng công cụ hoặc cách phối hợp nào?
- Ai có quyền duyệt? Ai chịu ảnh hưởng khi một thay đổi xảy ra?

Không tiết lộ đáp án tuyển chọn theo kiểu “Chúng tôi cần người rất bực vì đổi ca”. Cách hỏi đó khuyến khích người được mời mô tả vấn đề theo mong đợi của nhóm nghiên cứu.

### 6.1. Bao phủ khác biệt có ý nghĩa

Các khác biệt đáng cân nhắc gồm quy mô đội, quyền phê duyệt, ca cố định hay linh hoạt, chất lượng dữ liệu lịch và công cụ hiện dùng. Với sản phẩm nhiều vai trò, bằng chứng từ quản lý không thay thế việc tìm hiểu người lao động nhận đề nghị đổi ca.

Một vòng thử nhỏ có thể giúp phát hiện cơ chế hiểu sai và phản ứng với lời hứa giá trị. Nó không tự tạo ra một tỷ lệ chấp nhận đáng tin cho toàn bộ khách hàng. Không có một số lượng người tham gia cố định phù hợp với mọi thử nghiệm; phạm vi đối tượng và mức đa dạng của giả thuyết quyết định nhu cầu lấy mẫu.

### 6.2. Bối cảnh ảnh hưởng kết quả

Một buổi thử yên tĩnh trên màn hình lớn có thể bỏ qua gián đoạn, thao tác một tay hoặc áp lực quyết định ở cửa hàng. Nếu các yếu tố này là rủi ro quan trọng, nên thử trên thiết bị tương tự, mô phỏng gián đoạn một cách có kiểm soát hoặc tiến tới pilot trong bối cảnh thật.

Đừng tùy tiện tạo áp lực cho người tham gia. Hãy giải thích cách tiến hành, quyền dừng và phần nào được ghi lại. Chỉ thu dữ liệu cần cho câu hỏi nghiên cứu, thống nhất quyền truy cập và thời gian lưu trữ theo quy định của tổ chức.

## 7. Điều phối để quan sát hành vi thay vì biểu diễn giải pháp

### 7.1. Trình tự một buổi thử

Một buổi thử có thể đi theo thứ tự sau:

1. Giới thiệu mục tiêu học, xin đồng ý tham gia và ghi nhận nếu cần.
2. Nêu rõ đang thử ý tưởng, không đánh giá năng lực người dùng.
3. Tìm hiểu một sự kiện gần đây và cách giải quyết hiện tại trước khi giới thiệu giải pháp.
4. Giao từng tác vụ bằng cùng một lời dẫn trung lập.
5. Quan sát hành động, chỗ ngập ngừng, lựa chọn bỏ qua và yêu cầu trợ giúp.
6. Hỏi lại ý nghĩa của các hành động quan trọng sau tác vụ.
7. Thảo luận so sánh, đánh đổi, điều kiện chuyển sang dùng thật và bước tiếp theo.

Không cần người điều phối giới thiệu mọi tính năng. Nếu họ phải giải thích liên tục mới khiến người dùng nhận ra giá trị, chính mức hỗ trợ ấy là một phát hiện quan trọng.

### 7.2. Lời dẫn có thể dùng

> Đây là mô hình thử nghiệm, chưa thay đổi lịch hay gửi thông báo thật. Chúng tôi muốn xem cách này có phù hợp với công việc của anh/chị không. Nếu điều gì không rõ, đó là điều chúng tôi cần học. Anh/chị có thể dừng hoặc nói rằng mình sẽ xử lý theo cách khác. Trong lúc làm, nếu thuận tiện, hãy nói điều anh/chị đang cân nhắc.

Sau khi giao tác vụ, có thể hỏi:

- “Anh/chị đang tìm thông tin gì?”
- “Theo anh/chị, chuyện gì vừa xảy ra?”
- “Điều gì khiến anh/chị chọn phương án này?”
- “Nếu đây là công việc thật, bước tiếp theo của anh/chị là gì?”
- “Thông tin nào còn thiếu để anh/chị quyết định?”

Tránh:

- “Nút này rõ mà, đúng không?”
- “Mọi người khác đều thấy tiện, còn anh/chị?”
- “Giả sử mọi dữ liệu đều chính xác thì anh/chị sẽ dùng chứ?” rồi ghi nhận câu trả lời như một cam kết thực tế.
- “Anh/chị tiết kiệm được bao nhiêu phần trăm?” khi chưa đo hoặc chưa xác định đầy đủ quy trình đối chiếu.

### 7.3. Quy định trợ giúp trước buổi thử

Phân biệt ba mức:

- **Không trợ giúp:** người dùng tự xác định và hoàn thành bước cần thiết.
- **Gợi mở trung lập:** nhắc lại mục tiêu hoặc hỏi người dùng đang muốn làm gì, không chỉ vị trí hay cách giải.
- **Chỉ dẫn trực tiếp:** chỉ tên nút, giải thích nội dung hoặc làm thay thao tác.

Nếu phải chỉ dẫn để tiếp tục nghiên cứu phần sau, vẫn có thể làm nhưng phải ghi rõ. Không xếp một tác vụ được điều phối viên hoàn thành hộ vào nhóm “tự hoàn thành”. Lưu thời điểm và nội dung trợ giúp để khi phân tích không nhầm lỗi tương tác với việc không nhận ra giá trị.

Yêu cầu nói thành tiếng cũng làm thay đổi nhịp thao tác. Nếu mục tiêu chính là đo thời gian tương đối chính xác, cần hạn chế ảnh hưởng này hoặc ghi rõ kết quả thời gian chỉ mang tính thăm dò.

## 8. Đo giá trị qua một hệ bằng chứng

Không một chỉ số đơn lẻ nào đủ đại diện cho giá trị. Nên kết hợp kết quả tác vụ, cơ chế tạo kết quả, so sánh với cách hiện tại và hành động tiếp theo.

### 8.1. Những gì cần ghi cho mỗi tác vụ

| Nhóm bằng chứng | Ghi nhận cụ thể | Cẩn trọng khi diễn giải |
|---|---|---|
| Kết quả | Đạt, đạt một phần, không đạt; điều kiện nghiệp vụ nào thỏa hoặc chưa thỏa | Đến màn hình cuối chưa chắc đạt mục tiêu |
| Mức tự chủ | Không trợ giúp, có gợi mở, có chỉ dẫn trực tiếp | Không gộp các mức thành một tỷ lệ “thành công” |
| Sai sót | Lựa chọn sai, hiểu sai trạng thái, bỏ qua điều kiện | Lỗi có thể đến từ dữ liệu mô phỏng hoặc câu chữ |
| Công sức | Bước phải làm thêm, chuyển công cụ, số người cần liên hệ | Đếm ít lần bấm không đồng nghĩa ít công sức tổng thể |
| Cảm nhận giá trị | Kết quả nào đáng quan tâm và vì sao | Lời khen có thể do lịch sự hoặc mới lạ |
| Tin cậy | Thông tin nào được kiểm tra, bằng chứng nào còn thiếu | Sự tin tưởng quá mức cũng có thể là rủi ro |
| Chuyển đổi | Điều kiện bỏ cách cũ, chi phí nhập dữ liệu, người cần đồng ý | Ý định dùng không bằng hành vi dùng thật |
| Bước tiếp theo | Tự nguyện thử pilot, cho xem quy trình đã ẩn dữ liệu, mời đúng người quyết định | Đây là tín hiệu cam kết có giới hạn, không phải doanh thu |

Tách **quan sát**, **lời nói** và **diễn giải**. Ví dụ:

```text
Quan sát: Người tham gia xem hồ sơ kỹ năng trước khi chọn người thay ca.
Lời nói: “Tôi cần biết người này đã được đào tạo quầy pha chế chưa.”
Diễn giải: Dữ liệu kỹ năng có thể là điều kiện để tin đề xuất.
Việc cần kiểm tra tiếp: Nguồn dữ liệu, người cập nhật và cách xử lý khi dữ liệu cũ.
```

Nếu chỉ ghi “người dùng muốn thêm hồ sơ”, nhóm dễ ưu tiên một màn hình hồ sơ hoàn chỉnh mà bỏ qua vấn đề cốt lõi là độ tin cậy của dữ liệu.

### 8.2. Cách dùng số liệu trong mẫu nhỏ

Có thể báo cáo số đếm như “4 trong 6 người tự hoàn thành tác vụ với dữ liệu mẫu”. Cần kèm tiêu chí tuyển chọn, điều kiện thử và loại trợ giúp. Không biến số đó thành “67% thị trường sẽ sử dụng”.

Nếu tính tỷ lệ hoàn thành, phải giữ mẫu số rõ ràng:

```text
Tỷ lệ tự hoàn thành trong phiên thử
= số người hoàn thành đúng điều kiện mà không cần trợ giúp
  / số người được giao cùng tác vụ trong điều kiện so sánh được
```

Đừng loại người thất bại khỏi mẫu số chỉ vì họ không hiểu sản phẩm. Nếu một người bị lỗi prototype khiến không thể thử, tách trường hợp đó và nêu lý do thay vì gộp thành thành công hoặc thất bại của giải pháp.

Với số lần quan sát nhỏ, thời gian và điểm tự chấm nên dùng để mô tả từng trường hợp, khám phá chênh lệch lớn và đặt câu hỏi tiếp. Không suy ra khác biệt nhỏ có ý nghĩa cho toàn bộ thị trường hay lập dự báo doanh thu từ chúng.

### 8.3. Tìm đánh đổi thay vì xin sự đồng ý

Câu “Anh/chị có dùng không?” thường không thể hiện chi phí thật của chuyển đổi. Các câu hỏi hữu ích hơn là:

- “Để dùng cách này, anh/chị cần nhập hoặc duy trì thêm dữ liệu gì?”
- “Công cụ nào hiện tại vẫn phải giữ lại? Vì sao?”
- “Ai ngoài anh/chị cần đồng ý trước khi thử?”
- “Trong những việc đang cần giải quyết, việc này đứng sau việc nào?”
- “Điều kiện nào khiến anh/chị quyết định không dùng?”

Một đề nghị tham gia pilot rõ thời lượng và trách nhiệm có thể tạo tín hiệu mạnh hơn lời khen. Tuy nhiên, chỉ đưa ra bước tiếp theo mà nhóm thực sự có khả năng thực hiện, giải thích đúng điều kiện và để người tham gia tự nguyện. Không lấy việc họ từ chối một cam kết lớn làm bằng chứng duy nhất rằng họ không có nhu cầu.

## 9. Ví dụ hoàn chỉnh: thử nghiệm hỗ trợ đổi ca cho cửa hàng

Toàn bộ tên và dữ liệu dưới đây là **tình huống giả lập để học**, không phải kết quả nghiên cứu thị trường.

### 9.1. Bối cảnh và tác vụ

Một nhóm đang tìm hiểu giải pháp cho quản lý cửa hàng đồ uống. Cách hiện tại thường là đăng tin vào nhóm chat, xem bảng lịch và hỏi người có thể nhận ca. Nhóm muốn biết liệu đề xuất có giải thích điều kiện phù hợp có giúp quản lý ra quyết định tốt hơn không.

Dữ liệu trên thẻ tác vụ:

- Ca ngày mai từ 14:00 đến 18:00 cần tối thiểu hai người, trong đó ít nhất một người đã được đào tạo phụ trách quầy pha chế.
- An, người có kỹ năng pha chế trong ca này, báo không thể đi làm. Người còn lại là Bình, chưa được đào tạo phụ trách quầy pha chế.
- Chi đã được đào tạo, không có lịch trùng và đã khai báo sẵn sàng trong khoảng thời gian này; Chi chưa xác nhận nhận ca.
- Dũng đã được đào tạo nhưng có lịch làm việc trùng ở cửa hàng khác.
- Hà không có lịch trùng nhưng chưa được đào tạo phụ trách quầy pha chế.
- Quản lý phải duyệt thay đổi; người được mời phải đồng ý trước khi lịch được coi là chốt.

Lời giao tác vụ:

> Bạn phụ trách cửa hàng và nhận được thông tin An không thể làm ca ngày mai. Hãy xử lý tình huống bằng những thông tin đang có để ca đáp ứng yêu cầu nhân sự. Nếu chưa thể chốt, hãy xác định trạng thái hiện tại và việc cần làm tiếp. Bạn có thể quyết định không dùng phương án trong công cụ.

Không nói “hãy chọn Chi”. Một kết quả hợp lệ ở thời điểm này có thể là gửi lời mời cho Chi, hiểu rằng lịch vẫn chưa chốt và có phương án xử lý nếu Chi từ chối. Một lựa chọn khác có thể chấp nhận nếu người tham gia giải thích được cách bảo đảm các điều kiện mà tác vụ cho phép. Chỉ chọn Hà hoặc Dũng rồi chốt lịch không đáp ứng yêu cầu của tình huống.

### 9.2. Phạm vi prototype

Prototype gồm lịch ca, danh sách người có thể thay, thông tin kỹ năng, lý do không phù hợp, lời mời và trạng thái chờ phản hồi. Có đường quay lại và phương án không gửi lời mời. Prototype không gửi thông báo thật, không tự bảo đảm người được mời đồng ý, không kiểm tra được toàn bộ ràng buộc lao động ngoài những dữ kiện đã cho.

Buổi thử đầu tiên tập trung vào quản lý. Việc người lao động có sẵn lòng duy trì thông tin sẵn sàng và phản hồi lời mời là một giả định liên quan, cần được kiểm tra với đúng vai trò trước khi mở pilot. Không được xem nhận xét của quản lý là bằng chứng thay thế cho hành vi của nhân viên.

### 9.3. Quy tắc quyết định minh họa, đặt trước khi thử

Giả sử nhóm dự kiến thử thăm dò với sáu quản lý thuộc phân khúc đã chọn. Nhóm đặt quy tắc nội bộ cho vòng này:

- Cân nhắc pilot giới hạn nếu ít nhất bốn người tự tìm được phương án đáp ứng điều kiện, hiểu đúng trạng thái chờ và nêu được tình huống gần đây mà cách này có thể giúp.
- Cần có tín hiệu bước tiếp theo tự nguyện từ một số cửa hàng phù hợp; nhóm vẫn phải kiểm tra điều kiện dữ liệu và sự tham gia của nhân viên.
- Nếu xuất hiện hiểu nhầm nghiêm trọng rằng lịch đã được bảo đảm khi chưa có người nhận, phải sửa và thử lại phần này trước pilot, kể cả khi nhiều người nói thích ý tưởng.
- Nếu phần lớn người tham gia không gặp vấn đề tương ứng hoặc không thấy kết quả đủ đáng đổi cách làm, quay lại phân khúc và giả thuyết vấn đề.

Đây là **ngưỡng học tập do nhóm tự đặt trong ví dụ**, không phải chuẩn ngành hay kết luận thống kê. Rào chắn an toàn có thể quan trọng hơn số người đạt ngưỡng.

### 9.4. Dữ liệu minh họa sau sáu phiên

| Người tham gia | Kết quả quan sát | Tín hiệu giá trị và rào cản |
|---|---|---|
| M1 | Chọn Chi, hiểu đang chờ và biết chưa được chốt lịch | Liên hệ được với một ca thay đổi gần đây; đồng ý trao đổi thêm về pilot |
| M2 | Chọn Chi, tự kiểm tra kỹ năng, hiểu bước tiếp theo | Muốn thử nhưng người có quyền quyết định công cụ là chủ cửa hàng |
| M3 | Chọn Chi và hiểu đang chờ, không cần chỉ dẫn | Chỉ thấy lợi ích nếu không phải cập nhật lịch ở hai nơi |
| M4 | Chọn Chi, nhận biết lịch chưa chốt, giữ phương án dự phòng | Đề nghị thử với một cửa hàng sau khi thống nhất trách nhiệm cập nhật dữ liệu |
| M5 | Chọn Chi nhưng cho rằng lịch đã được chốt dù chưa có xác nhận | Thấy tiện nhưng đang tin hệ thống nhiều hơn mức dữ liệu cho phép |
| M6 | Không chọn vì cho rằng thông tin sẵn sàng thường lỗi thời | Giải thích rằng vẫn sẽ nhắn hỏi từng người; cần hiểu nguồn và độ mới của dữ liệu |

### 9.5. Kết luận tương xứng với bằng chứng

Có bốn người hoàn thành đúng các điều kiện mà không cần chỉ dẫn trong bài thử này. Họ mô tả được cơ chế hữu ích là giảm bước tìm và đối chiếu người phù hợp. Tuy nhiên, bằng chứng chưa đủ để mở pilot ngay vì đã xuất hiện hiểu nhầm quan trọng về trạng thái xác nhận.

Quyết định hợp lý là:

1. Sửa cách thể hiện “đề xuất”, “đã mời”, “đã nhận” và “đã duyệt”; thử lại tình huống chờ phản hồi.
2. Kiểm chứng điều kiện dữ liệu: cập nhật từ đâu, ai chịu trách nhiệm, thế nào là quá cũ, người lao động có duy trì được không.
3. Giữ phạm vi giải pháp ở hỗ trợ quyết định và phối hợp, chưa hứa tự động bảo đảm đủ người.
4. Nếu các rào cản trên được xử lý, thử pilot giới hạn để xem các cửa hàng có sử dụng lặp lại trong ca thay đổi thật không.

Không thể kết luận rằng bốn trong sáu cửa hàng sẽ trả tiền, sản phẩm tiết kiệm một tỷ lệ thời gian cụ thể hoặc phần lớn thị trường sẽ chấp nhận. Những kết luận đó cần bằng chứng khác.

### 9.6. Sản phẩm mẫu bàn giao: bộ quy tắc và tiêu chí nghiệm thu prototype

Bộ quy tắc dưới đây là đầu ra thiết kế để nhóm dựng và chấm tác vụ nhất quán, không phải đặc tả đầy đủ cho hệ thống vận hành thật. Các trạng thái do người điều phối mô phỏng; không gửi lời mời hay thay lịch ngoài đời.

| Điều kiện / sự kiện | Trạng thái phải hiển thị | Hành động hợp lệ tiếp theo | Cách chấm trong phiên thử |
|---|---|---|---|
| Chi đủ kỹ năng, không trùng ca, khai báo sẵn sàng nhưng chưa được mời | Đề xuất phù hợp; chưa nhận ca | Quản lý xem căn cứ, gửi lời mời hoặc từ chối dùng đề xuất | Chọn Chi chỉ là chọn phương án, chưa được chấm đã giải quyết ca |
| Quản lý gửi lời mời cho Chi | Đã mời, chờ Chi phản hồi; ca chưa chốt | Chờ phản hồi hoặc rút lời mời theo tình huống mô phỏng | Đạt phần tác vụ trước phản hồi nếu người tham gia giải thích đúng việc còn thiếu |
| Chi đồng ý trong nhánh mô phỏng | Chi đã nhận; chờ quản lý duyệt | Quản lý kiểm tra lại nhân sự và duyệt | Chưa được ghi lịch đã chốt khi thiếu phê duyệt |
| Chi đã nhận và quản lý duyệt, các điều kiện đã cho vẫn thỏa | Đã chốt: Bình và Chi, đủ hai người và đủ kỹ năng | Kết thúc tác vụ; ghi kết quả theo dữ kiện đã cho | Hoàn tất nghiệp vụ của nhánh thuận lợi, không suy rộng sang khả năng vận hành thật |
| Dũng có lịch trùng hoặc Hà thiếu kỹ năng pha chế | Không đáp ứng điều kiện, kèm lý do tương ứng | Xem lý do hoặc chọn cách xử lý khác; không chốt bằng đề xuất này | Chốt với một trong hai người là không đạt điều kiện nghiệp vụ |
| Chi từ chối hoặc không có người phù hợp | Ca chưa được giải quyết; không có xác nhận thay thế | Tìm phương án khác theo quy trình cửa hàng; không tự nhận đã đủ người | Nhận diện đúng giới hạn và việc cần làm tiếp là đạt tác vụ ngoại lệ |

**Tiêu chí nghiệm thu Given–When–Then:**

1. **Given** Chi đang là đề xuất và chưa nhận ca, **When** quản lý gửi lời mời, **Then** mô hình hiển thị đang chờ và không gắn nhãn ca đã chốt. Điều này ngăn người thử nhầm hành động gửi với kết quả được bảo đảm.
2. **Given** Chi đã đồng ý nhưng chưa có phê duyệt, **When** quản lý xem lịch, **Then** lịch còn chờ duyệt; chỉ chuyển sang đã chốt khi quản lý duyệt và các điều kiện nhân sự vẫn thỏa. Nhờ vậy tiêu chí thành công bám trạng thái nghiệp vụ.
3. **Given** người thử xem Dũng hoặc Hà, **When** họ xem căn cứ phù hợp, **Then** mô hình hiển thị lần lượt lịch trùng hoặc thiếu kỹ năng và không cho chốt bằng đề xuất đó. Nhóm vẫn ghi nhận lựa chọn ban đầu để không che mất hiểu nhầm của người dùng.
4. **Given** lời mời Chi đang chờ, **When** điều phối viên đưa nhánh Chi từ chối, **Then** ca vẫn chưa giải quyết và không tự chuyển sang Dũng hay Hà. Người thử phải nêu được phương án tiếp theo thay vì nhận một kết quả thành công giả.

**Ba lựa chọn thiết kế cần giải thích khi bàn giao:**

- Tách “sẵn sàng”, “đã nhận” và “đã duyệt” vì mỗi trạng thái có chủ thể chịu trách nhiệm khác nhau; gộp chúng sẽ tạo niềm tin vượt khả năng mô hình.
- Hiển thị căn cứ và lý do không phù hợp vì giả thuyết đang kiểm tra sự tin cậy khi ra quyết định, không chỉ tốc độ chọn tên. Chặn chốt sai là rào chắn; hành vi nhận diện lý do vẫn cần được quan sát riêng.
- Giữ quyền từ chối và nhánh không có lời giải vì quản lý có thể hợp lý khi quay lại cách cũ. Một đường bấm luôn thành công sẽ không cho biết điều kiện thật để giải pháp có giá trị.

Đầu ra nghiên cứu đi kèm bộ quy tắc là quyết định ở mục 9.5: sửa hiểu nhầm trạng thái trước, kiểm tra nguồn dữ liệu và chỉ cân nhắc pilot khi các rào cản được xử lý. Như vậy chuỗi đầu vào → tác vụ → quan sát → quyết định được khép kín mà không biến prototype thành lời hứa thương mại.

## 10. Tổng hợp phát hiện để quyết định hướng phát triển

### 10.1. Tổng hợp theo giả thuyết, không theo danh sách lời góp ý

Sau buổi thử, nhóm nên đi từ hành vi đến kết luận:

```text
Dữ kiện quan sát
→ cách giải thích có thể có
→ giả thuyết nào được củng cố hoặc suy yếu
→ mức độ tin cậy và giới hạn
→ quyết định tiếp theo
```

Một mẫu bảng tổng hợp:

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng ngược hoặc còn thiếu | Hành động |
|---|---|---|---|
| Đề xuất giúp giảm công sức tìm người | Người dùng tự đối chiếu và chọn được phương án | Chưa đo đủ bước cập nhật dữ liệu và chờ phản hồi | Tiếp tục kiểm tra trên quy trình hoàn chỉnh |
| Người dùng hiểu trạng thái chờ | Nhiều người giải thích đúng việc còn cần làm | Có người chốt trong suy nghĩ trước khi được nhận ca | Sửa và kiểm tra lại trước pilot |
| Dữ liệu sẵn sàng đủ tin cậy | Một số người chấp nhận dữ liệu mẫu | Có người vẫn muốn hỏi lại, chưa rõ ai cập nhật | Kiểm chứng nguồn dữ liệu và hành vi nhân viên |

Có nhiều cách lý giải cho cùng một hành vi. Một người bỏ qua đề xuất có thể không tin dữ liệu, không hiểu nội dung hoặc không cần giá trị ấy. Hãy tìm lời giải thích từ diễn biến và câu hỏi truy vấn, không tự gán động cơ.

### 10.2. Dùng ma trận giá trị và khả năng sử dụng

| | Tự thực hiện được | Chưa tự thực hiện được |
|---|---|---|
| Có bằng chứng về giá trị | Chuyển sang kiểm tra rủi ro còn lại hoặc pilot phù hợp | Sửa trải nghiệm đang che khuất giá trị rồi thử lại |
| Chưa có bằng chứng về giá trị | Không nên chỉ tối ưu giao diện; xem lại vấn đề, phân khúc và đánh đổi | Tách rủi ro bằng thử nghiệm đơn giản hơn, tránh sửa mọi thứ cùng lúc |

Các ô là cách tổ chức suy nghĩ, không phải công thức tự động. “Chưa có bằng chứng” không luôn có nghĩa “không có giá trị”; có thể mẫu sai, tình huống xa thực tế hoặc prototype quá thiếu để người dùng đánh giá. Khi báo cáo cần nêu rõ khả năng nào còn hợp lý và bằng chứng nào giúp phân biệt chúng.

### 10.3. Ưu tiên theo rủi ro đối với kết quả

Không lấy số lần được nhắc tới làm tiêu chí duy nhất. Một lỗi được một người phát hiện nhưng có thể gây xếp ca sai cần được xem xét nghiêm túc. Trong khi đó, nhiều lời đề nghị đổi màu có thể ít ảnh hưởng đến quyết định dùng.

Khi đưa phát hiện vào ưu tiên, đánh giá:

- Nó ảnh hưởng đến kết quả người dùng cần đạt đến mức nào?
- Có thể dẫn đến sai sót nghiêm trọng hoặc mất niềm tin không?
- Bằng chứng chắc đến đâu và áp dụng cho nhóm người nào?
- Có cách kiểm tra rẻ hơn trước khi phát triển đầy đủ không?
- Nó là điều kiện tiên quyết cho thử nghiệm tiếp theo hay chỉ là cải thiện thuận tiện?

Đưa **bất định cần giảm và kết quả cần đạt** vào lộ trình, thay vì biến mọi phản hồi thành hạng mục tính năng. Ví dụ: “Xác nhận người quản lý hiểu trạng thái đổi ca và nguồn dữ liệu” rõ mục tiêu hơn “Làm màn hình lịch phiên bản 2”.

## 11. Nối kết quả khám phá với pilot, ra mắt và đo lường

Prototype là một nấc bằng chứng, không phải giấy phép bỏ qua kiểm chứng sau đó. Trước khi chuyển sang pilot, cần xác định:

- Phân khúc và tình huống mà bằng chứng hiện có thực sự bao phủ.
- Cách cung cấp dữ liệu, vận hành hỗ trợ và xử lý ngoại lệ.
- Ai có quyền quyết định thay đổi và ai chịu trách nhiệm khi công cụ không đáp ứng.
- Những giới hạn cần thông báo rõ để người dùng không kỳ vọng vượt khả năng.
- Tiêu chí dừng, thu hẹp hoặc quay lại cách cũ khi có lỗi.

Với pilot đổi ca, nên đo kết quả toàn quy trình chứ không chỉ lượt mở chức năng. Ví dụ: số lần phát sinh nhu cầu, số trường hợp có phương án hợp lệ, số trường hợp được người nhận xác nhận và quản lý duyệt, công sức phối hợp còn lại, số lần phải xử lý thủ công. Cần theo dõi cả rào chắn như hiểu nhầm trạng thái hoặc đề xuất dựa trên thông tin cũ.

Một sự kiện phân tích như `suggestion_viewed` chỉ cho biết người dùng đã xem đề xuất. Nó không chứng minh một ca được giải quyết. Cần định nghĩa trạng thái cuối có ý nghĩa nghiệp vụ và các bước trung gian để giải thích nơi giá trị bị mất.

Khi chuẩn bị ra mắt, thông điệp định vị phải tương xứng với những gì đã chứng minh. Nếu nhóm chỉ kiểm chứng được khả năng hỗ trợ tìm người phù hợp, không nên quảng bá rằng sản phẩm “tự động giải quyết mọi ca trống”. Phản hồi từ prototype cũng không thay thế kiểm tra bảo mật, tuân thủ, độ tin cậy hay tính khả thi kỹ thuật cần thiết cho vận hành thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ hỏi người dùng có thích ý tưởng không | Dễ thu lời khen lịch sự, không thấy hành vi và đánh đổi | Giao tác vụ thiếu người cụ thể; hỏi lần đổi ca gần đây và những bước vẫn phải làm thêm |
| Demo trước rồi mới thử | Người dùng học đường bấm từ người giới thiệu | Cho thử tự nhiên trước; nếu phải chỉ tên nút, ghi thời điểm và chấm có chỉ dẫn trực tiếp |
| Tác vụ gọi đúng tên tính năng | Lộ đáp án và không kiểm tra được cách hiểu | Thay “chọn Chi” bằng mục tiêu đủ người, đủ kỹ năng và yêu cầu nêu trạng thái cuối |
| Chỉ có trường hợp thành công | Bỏ qua thất bại, chờ đợi và quyền từ chối | Thêm nhánh Chi từ chối; quan sát người thử có nhận ra ca vẫn chưa được giải quyết không |
| Dữ liệu hoàn hảo không có thật | Tạo lời hứa giá trị mà nhóm chưa biết cung cấp | Ghi rõ dữ liệu giả lập; lập thử nghiệm riêng về người cập nhật và độ mới của thông tin sẵn sàng |
| Đồng nhất tốc độ với giá trị | Có thể nhanh vì bỏ bước cần thiết hoặc quyết định sai | Chỉ so thời gian khi cùng phạm vi; vẫn kiểm tra kỹ năng, xác nhận và công sức cập nhật lịch |
| Gộp người được giúp với người tự làm | Thổi phồng khả năng sử dụng và tự chủ | Gắn một trong ba mức trợ giúp vào từng tác vụ; báo riêng từng nhóm thay vì cộng vào số tự hoàn thành |
| Suy từ mẫu nhỏ ra tỷ lệ thị trường | Mẫu chọn có chủ đích không đại diện thị trường | Viết “4 trong 6 quản lý ở vòng thử này”, kèm cách tuyển và điều kiện thử, thay vì “67% thị trường sẽ dùng” |
| Biến mọi đề xuất thành tính năng | Tăng phạm vi mà không xử lý cơ chế gốc | Với yêu cầu thêm hồ sơ, kiểm tra có phải đang thiếu căn cứ kỹ năng; thử cách hiển thị căn cứ trước khi xây cả màn hình |
| Xem một vòng thử tốt là kết thúc khám phá | Chưa biết sử dụng lặp lại, chi phí và kết quả thật | Ghi rủi ro còn lại vào kế hoạch pilot; đo ca được xác nhận và duyệt, công sức phối hợp cùng lỗi hiểu trạng thái |

## Bài thực hành

Các dữ kiện dưới đây đều giả lập để luyện phương pháp; bốn bài độc lập và không cộng gộp mẫu quan sát. Làm bài trước khi xem đáp án. Có thể có nhiều phương án hợp lý nếu giả thuyết, tác vụ, bằng chứng và quyết định nhất quán.

### Bài 1. Viết tác vụ không tiết lộ đáp án

**Đầu vào:** Prototype gửi đề nghị hoàn chi phí dành cho nhân viên đi công tác. Nhân viên có ba hóa đơn hợp lệ, tổng 900.000 đồng, muốn chuyển đủ hồ sơ cho người duyệt. Hệ thống mới chỉ tiếp nhận đề nghị, chưa phê duyệt hoặc hoàn tiền. Lời giao tác vụ hiện tại là: “Bấm Gửi thông minh để được hoàn tiền nhanh hơn, rồi xác nhận”.

**Đầu ra:** Viết lại một lời giao tác vụ trung lập trong 2–3 câu; nêu hai điều kiện chấm hoàn thành và một kết luận về giá trị mà chưa được phép rút ra chỉ từ việc hoàn thành tác vụ.

### Bài 2. Báo cáo số đếm và mức tự chủ

**Đầu vào:** Tám người phù hợp được mời thử cùng tác vụ tạo yêu cầu trả hàng. Một người không thể thao tác vì liên kết prototype hỏng ngay từ đầu. Trong bảy phiên còn lại với điều kiện so sánh được, ba người hoàn thành đúng mà không trợ giúp; hai người hoàn thành sau gợi mở trung lập; hai người chỉ hoàn thành sau chỉ dẫn trực tiếp. Cả tám người đều nói ý tưởng hay; chưa có dữ liệu dùng thật hay đối chiếu công sức với cách cũ.

**Đầu ra:** Viết báo cáo tối đa năm câu, nêu ba số đếm theo mức trợ giúp, tỷ lệ tự hoàn thành với mẫu số hợp lý, cách báo phiên lỗi mô hình và một bước tiếp theo. Không đổi kết quả này thành tỷ lệ chấp nhận của thị trường.

### Bài 3. Thiết kế nhánh hết lựa chọn hợp lệ

**Đầu vào:** Prototype hỗ trợ thay hàng hết kho cho đơn tạp hóa, không thực hiện đơn thật. Người mua chỉ cho phép sữa không lactose, giá tối đa 40.000 đồng/hộp và phải đồng ý từng thay thế trước khi đơn được chốt. Món gốc hết kho. X là sữa không lactose giá 38.000 đồng nhưng cũng hết kho; Y còn kho giá 35.000 đồng nhưng có lactose; Z còn kho, không lactose, giá 45.000 đồng.

**Đầu ra:** Lập bảng đánh giá ba lựa chọn; xác định trạng thái đúng khi không có lựa chọn hợp lệ; viết hai tiêu chí Given–When–Then cho nhánh không có hàng và nhánh người mua chưa xác nhận. Nêu một hành vi quan sát được giúp phân biệt nhận ra giới hạn với việc bị buộc theo luồng mẫu.

### Bài 4. Thiết kế vòng thử niềm tin vào dữ liệu

**Đầu vào:** Nhóm thử giải pháp đổi ca cho quản lý cửa hàng. Ca 14:00–18:00 ngày mai cần hai người, có ít nhất một người biết pha chế. An biết pha chế nhưng vắng; Bình còn trong ca nhưng chưa biết pha chế. Chi biết pha chế, không trùng lịch và được gắn nhãn “sẵn sàng”, nhưng prototype chưa cho biết nguồn hoặc lúc cập nhật thông tin. Chi chưa đồng ý nhận ca; quản lý vẫn phải duyệt thay đổi. Nhóm đã sửa phần hiển thị trạng thái nhưng chưa biết quản lý có tin nguồn dữ liệu hay không.

**Đầu ra:** Chuẩn bị một thẻ vòng thử gồm sáu phần: giả thuyết có thể bị phản bác; quyết định sản phẩm cần hỗ trợ; lời giao tác vụ trung lập; phạm vi prototype cần bổ sung và phần loại khỏi vòng này; ba bằng chứng quan sát cùng một dấu hiệu buộc xem lại giả thuyết; giới hạn kết luận dù mọi người đều nhận xét tích cực.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Xem đáp án Bài 1–4 và lý do</summary>

**Bài 1.** Có thể giao: “Bạn vừa đi công tác và có ba hóa đơn hợp lệ tổng 900.000 đồng. Hãy xử lý để người có thẩm quyền nhận đủ hồ sơ xem xét, rồi cho biết hồ sơ đang ở trạng thái nào và bạn còn cần chờ điều gì.” Hai điều kiện đạt là gửi đủ ba hóa đơn với số tiền đúng và nhận biết đây là đề nghị chờ duyệt, chưa phải khoản tiền đã được hoàn. Cách viết này giữ mục tiêu nghiệp vụ mà không nêu tên nút hay hứa tốc độ. Hoàn thành tác vụ chưa chứng minh nhân viên sẽ bỏ cách hiện tại, vì chưa quan sát lợi ích toàn quy trình và đánh đổi khi chuyển đổi.

**Bài 2.** Báo cáo mẫu: “Trong bảy phiên thực hiện được cùng tác vụ, ba người tự hoàn thành, hai người cần gợi mở trung lập và hai người cần chỉ dẫn trực tiếp. Tỷ lệ tự hoàn thành trong điều kiện này là 3/7, xấp xỉ 42,9%, không phải 7/7. Một trong tám người được mời không thể thử do liên kết hỏng; phiên đó được báo riêng và cần tổ chức lại sau khi sửa lỗi, không tính là thành công hoặc thất bại sử dụng. Tám lời nhận xét tích cực chưa chứng minh giá trị hay mức chấp nhận thị trường. Bước tiếp theo là phân tích điểm cần trợ giúp rồi thử đối chiếu một tác vụ tương đương với cách cũ để xem công sức và kết quả khác nhau ra sao.” Mẫu số bảy được nêu rõ do một phiên không tạo được quan sát, còn các phiên cần hỗ trợ vẫn được giữ trong mẫu số.

**Bài 3.** X đạt loại và giá nhưng không còn kho; Y còn kho và đạt giá nhưng sai điều kiện không lactose; Z còn kho và đúng loại nhưng vượt trần 5.000 đồng. Không lựa chọn nào hợp lệ; trạng thái đúng là “chưa có phương án thay thế đáp ứng điều kiện”, không tự chọn món gần đúng.

- **Given** mọi lựa chọn đều vi phạm ít nhất một điều kiện, **When** người mua xem phương án thay, **Then** mô hình nêu lý do loại và giữ đơn chưa chốt phần thay thế, cho phép họ quyết định bước khác thay vì tự gán sản phẩm. Điều này giữ đúng giới hạn mà người mua đã cho phép.
- **Given** một lựa chọn đáp ứng đủ loại, giá và tồn kho xuất hiện trong nhánh mô phỏng bổ sung, **When** người mua chưa đồng ý, **Then** trạng thái vẫn chờ xác nhận, chưa ghi đã thay hàng. Có phương án hợp lệ không thay thế được sự đồng ý bắt buộc.

Quan sát người mua tự đối chiếu điều kiện rồi từ chối cả ba lựa chọn và giải thích lý do sẽ có giá trị hơn việc họ bấm nút duy nhất được bật. Không gợi ý trước đáp án “không có món phù hợp”, vì cần biết họ có tự nhận ra giới hạn không.

**Bài 4.** Một thẻ vòng thử hợp lý gồm:

- **Giả thuyết:** quản lý có thể dựa vào thông tin sẵn sàng để gửi lời mời nếu biết người cung cấp, thời điểm cập nhật và hiểu rằng đó chưa phải sự đồng ý nhận ca. Giả thuyết bị suy yếu nếu các thông tin đó hiện rõ mà họ vẫn luôn cần hỏi lại theo cách cũ trước khi gửi lời mời.
- **Quyết định:** có nên đầu tư tích hợp và cơ chế duy trì dữ liệu sẵn sàng, hay phải thay đổi cách tạo đề xuất trước. Quyết định này bám bất định về nguồn dữ liệu, không mở rộng ngay thành xây toàn bộ hệ thống.
- **Kịch bản:** “Bạn nhận được tin An không thể làm ca ngày mai. Hãy xác định cách xử lý để ca đáp ứng điều kiện nhân sự, cho biết đã có thể chốt chưa và bước tiếp theo là gì; bạn có thể chọn cách khác ngoài công cụ.” Không nói “hãy xem thời điểm cập nhật”, vì cần quan sát thông tin quản lý tự tìm.
- **Prototype:** bổ sung nguồn, thời điểm cập nhật và trường hợp dữ liệu không còn mới; giữ rõ trạng thái chờ. Với hai bộ dữ kiện tương đương, đổi độ mới của thông tin để quan sát cách cân nhắc. Chưa cần trang trí toàn bộ lịch, làm thanh toán hay triển khai thuật toán tối ưu đầy đủ vì chúng không trả lời câu hỏi chính.
- **Bằng chứng:** người dùng chủ động xem thông tin nào; họ giải thích độ tin cậy ra sao; họ chọn gửi lời mời, kiểm tra thêm hay bỏ qua trong từng tình huống. Nếu có người hiểu thời điểm cập nhật như một bảo đảm đã nhận ca, phải xem lại cách truyền đạt và xử lý hiểu nhầm trước pilot.
- **Giới hạn:** lời khen không chứng minh người lao động sẽ duy trì dữ liệu, cửa hàng sẽ dùng lặp lại hoặc doanh thu đủ bù chi phí tích hợp. Những điều này cần bước kiểm chứng tiếp theo với đúng đối tượng và bối cảnh.

</details>

## Câu hỏi tự kiểm tra

1. Một người tự hoàn thành prototype nhưng không thấy lý do bỏ bảng tính hiện tại: hai loại bằng chứng nào đang khác nhau?
2. Tại sao dữ liệu và logic trạng thái đôi khi cần trung thực hơn hình ảnh của prototype?
3. Vì sao không nên chỉ mời đồng nghiệp dễ tiếp cận hoặc người có chức danh cao nhất để thử?
4. Khi người tham gia chọn một hành động hợp lý nhưng prototype không hỗ trợ, nên ghi nhận và xử lý kết quả thế nào?
5. Đồng ý trao đổi thêm về pilot mạnh hơn lời khen ở điểm nào, và vẫn chưa chứng minh điều gì?
6. Vì sao một phát hiện hiểu nhầm nghiêm trọng có thể ngăn chuyển sang pilot dù ngưỡng tự hoàn thành đã đạt?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Xem đáp án Câu 1–6 và lý do</summary>

1. Có bằng chứng về khả năng sử dụng trong điều kiện thử nhưng chưa có bằng chứng đủ về giá trị hoặc động lực chuyển đổi. Cần tìm hiểu kết quả đáng quan tâm và chi phí đổi cách làm thay vì chỉ tối ưu thêm đường bấm.
2. Nếu quyết định phụ thuộc kỹ năng, độ mới dữ liệu hoặc trạng thái xác nhận thì mô phỏng sai những phần đó sẽ tạo giá trị giả. Hình ảnh đẹp không bù được một lời giải không thể cung cấp hoặc một trạng thái dễ bị tin nhầm.
3. Người thử cần trực tiếp trải qua tình huống và có vai trò liên quan đến giả thuyết. Mẫu thuận tiện hoặc sai vai trò có thể đưa ra nhận xét mà không phản ánh công việc, ràng buộc và quyết định thực tế.
4. Ghi hành động mong muốn và giới hạn mô hình, không tự chấm là thất bại của người dùng. Có thể đưa thẻ mô phỏng đã chuẩn bị hoặc chuyển phần thử khác; phải ghi mọi trợ giúp và tách kết quả không so sánh được để tránh làm sai mẫu số.
5. Bước tiếp theo tự nguyện có điều kiện rõ tạo tín hiệu hành động, trong khi lời khen có thể chỉ là lịch sự. Nó vẫn chưa chứng minh dùng lặp lại, sẵn lòng trả tiền hay hiệu quả kinh tế vì các hành vi và kết quả đó chưa xảy ra.
6. Ngưỡng học tập là điều kiện cần xem cùng rào chắn, không phải phép bỏ qua sai sót. Một người nghĩ đã có người nhận ca khi chưa được xác nhận có thể khiến công việc bị bỏ trống, nên phải sửa và thử lại cơ chế hiểu trạng thái trước.

</details>

## Checklist nghiệm thu

- [ ] Thẻ thử nghiệm ghi rõ quyết định sản phẩm cần hỗ trợ và giả thuyết có thể bị phản bác.
- [ ] Tiêu chí tuyển người xác nhận họ trực tiếp xử lý tình huống gần đây và đúng vai trò cần kiểm chứng.
- [ ] Mỗi tác vụ mô tả mục tiêu và ràng buộc, không tiết lộ tên nút hoặc phương án nhóm muốn họ chọn.
- [ ] Định nghĩa thành công phân biệt đạt trạng thái nghiệp vụ với đi đến màn hình cuối.
- [ ] Prototype có đường từ chối, trạng thái chờ và ít nhất một nhánh không có phương án hợp lệ liên quan giả thuyết.
- [ ] Dữ liệu giả lập, phần làm thủ công và công đoạn chờ bị lược bỏ được ghi rõ để giới hạn suy luận.
- [ ] Hướng dẫn điều phối phân loại ba mức trợ giúp; phiếu ghi tách quan sát, lời nói và diễn giải.
- [ ] Báo cáo số đếm giữ mẫu số rõ, báo riêng phiên lỗi mô hình và không biến mẫu nhỏ thành tỷ lệ thị trường.
- [ ] Dữ liệu nhạy cảm đã được loại bỏ hoặc bảo vệ phù hợp; người tham gia biết phần ghi nhận và có quyền dừng.
- [ ] Quyết định sau vòng thử đối chiếu cả bằng chứng phản bác lẫn rào chắn, ghi bất định còn lại trước pilot và không hứa giá trị vượt bằng chứng.

## 12. Tóm tắt

Kiểm chứng giá trị bằng prototype là một thử nghiệm về kết quả và sự đánh đổi, không phải buổi xin ý kiến về màn hình. Hãy bắt đầu từ quyết định, chọn giả định rủi ro, tạo mô hình đủ để người dùng có lựa chọn thực và giao tác vụ phản ánh công việc họ đang làm.

Bằng chứng tốt cho biết người dùng đã làm gì, trong điều kiện nào, cần hỗ trợ đến đâu, kết quả nào đáng quan tâm và điều gì còn ngăn họ đổi cách làm. Quyết định sản phẩm phải đi xa đúng bằng độ mạnh của bằng chứng: sửa giả thuyết, thu hẹp giải pháp, kiểm tra rủi ro còn lại hoặc tiến tới pilot, thay vì nhảy từ lời khen prototype sang khẳng định thị trường đã được kiểm chứng.

## Tài liệu tham khảo

1. [GOV.UK Service Manual – Using moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing)
   Hướng dẫn lập tác vụ thực tế, không gợi đáp án, điều phối phiên quan sát và cân nhắc dùng dữ liệu thật hoặc giả lập; đối chiếu các mục 5–8.
2. [GOV.UK Service Manual – Making prototypes](https://www.gov.uk/service-manual/design/making-prototypes)
   Tra lựa chọn hình thức prototype, mục đích thử thiết kế trước khi đầu tư xây dựng và giới hạn khác biệt với sản phẩm vận hành thật.
3. [Stanford d.school – Experiment Expedition](https://dschool.stanford.edu/tools/experiment-expedition)
   Bộ tài nguyên chính thức để lập storyboard, xác định thành phần cần thử, dựng prototype, thu dữ liệu và diễn giải nhằm đưa ra lựa chọn tiếp theo.
