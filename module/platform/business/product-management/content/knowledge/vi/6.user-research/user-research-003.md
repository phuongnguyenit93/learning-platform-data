# Thiết kế kịch bản phỏng vấn dựa trên hành vi đã xảy ra

> **Trọng tâm bài học:** Thiết kế kịch bản bán cấu trúc để tái dựng một việc người dùng đã thực sự làm, từ tác nhân khởi đầu đến kết quả và trường hợp đối chiếu. **Nguyên tắc cốt lõi:** Hỏi trung tính, theo sát sự kiện và giữ riêng lời kể, quan sát, diễn giải; không biến ý định tương lai hoặc một câu chuyện đơn lẻ thành bằng chứng để chốt tính năng.

## Mục tiêu học tập

- Phân biệt giả thuyết sản phẩm, câu hỏi nghiên cứu và câu hỏi trực tiếp dành cho người tham gia.
- Viết tiêu chí tuyển chọn theo hành vi cùng khoảng thời gian gợi nhớ có lý do rõ ràng.
- Thiết kế chuỗi câu hỏi tái dựng tác nhân, các bước, điểm quyết định, cách xử lý và kết quả của một sự kiện.
- Chuyển câu hỏi dẫn dắt hoặc giả định tương lai thành câu hỏi mở về trải nghiệm đã xảy ra.
- Xây dựng nhánh xử lý khi không nhớ, không có trải nghiệm, trải nghiệm thuận lợi hoặc không muốn chia sẻ.
- Ghi nhận bằng chứng đúng nguồn, mức chắc chắn và giới hạn để đề xuất câu hỏi nghiên cứu tiếp theo.

Một người nói “Tôi rất cần công cụ quản lý công việc tốt hơn” chưa cho nhóm sản phẩm biết họ đang làm gì, vướng ở đâu và có sẵn sàng thay đổi cách làm hay không. Một câu chuyện cụ thể như “Chiều thứ Sáu, tôi mở lại ba đoạn chat để tìm ngày giao, rồi gọi đồng nghiệp vì hai nơi ghi khác nhau” cung cấp nhiều đầu mối hơn để điều tra.

Trong quản lý sản phẩm, phỏng vấn dựa trên hành vi đã xảy ra giúp tái dựng cách người dùng giải quyết một việc trong bối cảnh thật. Kết quả hỗ trợ xác định vấn đề, kiểm chứng giả thuyết và hiểu những lựa chọn mà sản phẩm phải cạnh tranh. Kết quả không tự động quyết định tính năng, thứ tự ưu tiên hay quy mô thị trường. Những quyết định đó còn cần các nguồn bằng chứng khác và thử nghiệm tiếp theo.

Bài học này hướng dẫn xây dựng một kịch bản bán cấu trúc: có câu hỏi cốt lõi để so sánh các cuộc phỏng vấn, đồng thời có nhánh hỏi tiếp để theo sát trải nghiệm của từng người.

## 1. Đầu ra cần đạt trước khi viết câu hỏi

Sau bài học, người học có thể tạo một kịch bản phỏng vấn có đủ:

- Quyết định sản phẩm mà nghiên cứu cần hỗ trợ.
- Giả thuyết có thể bị bác bỏ, thay vì chỉ có điều nhóm muốn nghe.
- Tiêu chí chọn người từng trải qua tình huống liên quan.
- Câu hỏi mở đầu dẫn về một sự kiện cụ thể, cùng chuỗi câu hỏi tái dựng diễn biến.
- Nhánh hỏi về cách giải quyết hiện tại, hệ quả, lựa chọn thay thế và trường hợp vấn đề không xảy ra.
- Cách xử lý khi người tham gia không nhớ, không có trải nghiệm hoặc không muốn chia sẻ.
- Mẫu ghi nhận giúp phân biệt điều người tham gia kể, điều nhóm thực sự quan sát và suy luận của người nghiên cứu.

Kịch bản tốt giúp người phỏng vấn lắng nghe có định hướng. Nó không phải danh sách bắt người tham gia trả lời tuần tự cho hết.

## 2. Từ quyết định sản phẩm đến câu hỏi nghiên cứu

### 2.1. Chọn một quyết định đủ hẹp

Giả sử nhóm đang tìm hiểu hoạt động theo dõi đơn đặt hàng tại các cửa hàng nhỏ. Nhóm chưa nên bắt đầu bằng quyết định “xây bảng điều khiển thông minh”. Một quyết định nghiên cứu phù hợp hơn là:

> Có nên dành vòng khám phá tiếp theo cho khó khăn khi người phụ trách xác định trạng thái và ngày giao đơn, hay nên chuyển sang một vấn đề khác?

Đây là tình huống minh họa xuyên suốt bài, không phải dữ liệu về một thị trường thực tế. Tên người, phát biểu và số liệu trong ví dụ đều được tạo để học cách thiết kế câu hỏi.

Quyết định hẹp giúp giới hạn nội dung. Nếu nhóm chỉ có một cuộc phỏng vấn ngắn, việc đồng thời hỏi về nhập kho, kế toán, chăm sóc khách hàng, marketing và vận chuyển sẽ làm mỗi phần quá nông.

### 2.2. Tách ba tầng câu hỏi

| Tầng | Ví dụ | Vai trò |
|---|---|---|
| Giả thuyết của nhóm | Khi thông tin ngày giao nằm ở nhiều nơi, người phụ trách phải xác minh lại trước khi trả lời khách | Nhận định cần được kiểm chứng hoặc điều chỉnh |
| Câu hỏi nghiên cứu | Trong hoàn cảnh nào người phụ trách phải xác minh trạng thái đơn, và việc đó ảnh hưởng ra sao? | Điều nhóm cần học qua nhiều nguồn bằng chứng |
| Câu hỏi phỏng vấn | “Bạn kể lại lần gần nhất một khách hỏi về tiến độ đơn, từ lúc nhận câu hỏi đến khi trả lời được nhé?” | Lời mời người tham gia kể một trải nghiệm cụ thể |

Không nên đọc nguyên giả thuyết cho người tham gia rồi hỏi “Có đúng không?”. Cách đó cho họ biết đáp án mà nhóm đang mong đợi.

### 2.3. Xác định cả tín hiệu ủng hộ và tín hiệu trái chiều

Trước khi phỏng vấn, viết ra điều gì có thể làm nhóm đổi ý:

| Điều muốn tìm hiểu | Bằng chứng có thể ủng hộ | Bằng chứng có thể làm yếu giả thuyết |
|---|---|---|
| Có phải xác minh lại thông tin không? | Người tham gia kể được lần phải đối chiếu nhiều nguồn hoặc hỏi người khác trước khi trả lời | Các lần được kể đều tra được từ một nguồn đáng tin cậy, không cần xác minh thêm |
| Hệ quả có đáng quan tâm không? | Có việc bị gián đoạn, phải làm lại hoặc khách phải chờ, với diễn biến cụ thể | Việc tra cứu diễn ra nhanh trong quy trình sẵn có, người tham gia không phải bỏ dở việc khác |
| Cách làm hiện tại có hạn chế gì? | Có nỗ lực sửa quy trình nhưng vẫn còn điểm vướng được mô tả rõ | Cách làm hiện tại xử lý tốt tình huống, chi phí chuyển đổi có thể lớn hơn lợi ích |

Những dấu hiệu này định hướng hỏi sâu, không phải thang điểm để “chấm” người tham gia. Nếu một cuộc kể chuyện không nhắc đến hệ quả, chưa thể kết luận rằng không có hệ quả. Cần phân biệt “đã hỏi và họ nói không có” với “chưa hỏi hoặc chưa rõ”.

## 3. Chọn người có trải nghiệm và chọn khoảng thời gian gợi nhớ

### 3.1. Chọn theo hành vi liên quan

Chức danh là thông tin hữu ích nhưng không bảo đảm người đó đã trực tiếp thực hiện công việc. Với tình huống theo dõi đơn hàng, tiêu chí có thể là:

- Đang làm việc tại loại cửa hàng thuộc phạm vi nhóm muốn tìm hiểu.
- Trực tiếp kiểm tra trạng thái đơn hoặc trả lời khách về tiến độ trong khoảng thời gian gần đây.
- Có thể kể lại ít nhất một lần đã làm việc đó, dù lần đó thuận lợi hay khó khăn.

Câu hỏi sàng lọc nên trung tính: “Trong bốn tuần vừa rồi, bạn có trực tiếp kiểm tra trạng thái đơn để trả lời khách không? Nếu có, lần gần nhất là khi nào?”. Khoảng bốn tuần chỉ là lựa chọn minh họa cho một công việc diễn ra tương đối thường xuyên; không phải quy tắc chung.

Tránh chỉ tuyển “người rất bực vì quản lý đơn”. Mẫu đó có thể hữu ích nếu mục tiêu đã được giới hạn rõ vào nhóm đang gặp khó khăn, nhưng không phù hợp để tìm hiểu trung lập khi nào công việc thuận lợi hoặc bất thuận. Khi chỉ tuyển người đang dùng sản phẩm của mình, cũng cần ghi rõ rằng nghiên cứu chưa phản ánh người chưa dùng, người bỏ dùng hay người dùng giải pháp khác.

### 3.2. Chọn sự kiện có khả năng nhớ được

Một sự kiện gần, có điểm bắt đầu và kết thúc rõ thường dễ tái dựng hơn nhận xét về “cách tôi thường làm”. Tuy vậy, lần gần nhất có thể không đại diện cho các lần khác. Kịch bản nên khai thác sâu một sự kiện rồi hỏi thêm một trường hợp đối chiếu nếu thời gian cho phép.

- Với công việc hằng ngày, có thể bắt đầu từ hôm qua hoặc lần gần nhất trong tuần.
- Với việc ít xảy ra, như đổi nhà cung cấp hoặc hủy một hợp đồng, cần khoảng thời gian rộng hơn và mốc gợi nhớ phù hợp.
- Nếu sự kiện liên quan đến mùa vụ hoặc sự cố lớn, ghi rõ bối cảnh đó thay vì coi là trạng thái thông thường.

Không thúc ép người tham gia đoán ngày giờ hoặc số lần để lấp chỗ trống. “Không nhớ rõ” là giới hạn dữ liệu cần giữ lại. Nếu họ chỉ nhớ “khoảng giữa tháng”, ghi đúng mức chi tiết đó.

## 4. Cấu trúc một cuộc phỏng vấn hành vi

Một trình tự dễ sử dụng gồm:

```mermaid
flowchart TD
    A["Giới thiệu và xác nhận đồng ý tham gia"] --> B["Làm rõ vai trò và công việc trực tiếp"]
    B --> C{"Có trải nghiệm trong phạm vi?"}
    C -->|Có| D["Chọn một sự kiện cụ thể đã xảy ra"]
    C -->|Không| X["Ghi nhận không phù hợp và kết thúc hoặc chuyển phần phù hợp"]
    D --> E{"Nhớ đủ để kể tiếp?"}
    E -->|Có| F["Tái dựng tác nhân, các bước, quyết định và kết quả"]
    E -->|Không| Y["Mời chọn một lần khác nhớ rõ hơn"]
    Y --> K{"Có sự kiện khác đủ chi tiết?"}
    K -->|Có| F
    K -->|Không| L["Ghi giới hạn hồi ức và bỏ qua nhánh"]
    L --> H["Tóm tắt để được sửa và kết thúc"]
    F --> G["Hỏi sâu hệ quả, cách xử lý và điều diễn ra thuận lợi"]
    G --> I["Đối chiếu với lần khác và lựa chọn thay thế"]
    I --> H
    X --> H
    H --> J["Tách bằng chứng khỏi diễn giải và xác định điều cần học tiếp"]
```

Trình tự này tạo một đường dẫn, không tạo ra yêu cầu rằng câu chuyện phải có trở ngại. Nếu lần được kể diễn ra thuận lợi, hãy tìm hiểu điều gì làm nó thuận lợi. Không cố biến câu chuyện thành bằng chứng về “nỗi đau”.

### 4.1. Mở đầu bằng sự an toàn và kỳ vọng rõ ràng

Người tham gia cần biết mục đích cuộc trao đổi, cách dùng thông tin và quyền từ chối. Có thể nói:

> “Cảm ơn bạn dành thời gian. Hôm nay mình muốn hiểu cách bạn xử lý các câu hỏi về tiến độ đơn hàng qua những lần đã xảy ra. Không có câu trả lời đúng hay sai; mình không đánh giá hiệu quả làm việc của bạn. Bạn có thể bỏ qua câu hỏi hoặc dừng bất cứ lúc nào. Mình sẽ ghi chú để tổng hợp cho nhóm nghiên cứu theo cách đã thống nhất với bạn.”

Nếu cần ghi âm, xin phép riêng trước khi bắt đầu ghi. Nói đúng ai được truy cập, mục đích, cách lưu và thời hạn sử dụng đã được nhóm xác định. Không hứa “ẩn danh hoàn toàn” nếu nhóm chưa có cơ chế thực hiện cam kết đó. Nếu không được đồng ý ghi âm, tiếp tục bằng ghi chú khi người tham gia đồng ý.

Trong môi trường doanh nghiệp, việc người quản lý có mặt có thể làm người tham gia dè dặt. Cần cân nhắc bố trí cuộc trao đổi riêng và giải thích rõ phạm vi chia sẻ. Không yêu cầu mở dữ liệu khách hàng hoặc tài liệu nội bộ chỉ để câu chuyện có vẻ đáng tin hơn.

### 4.2. Khởi động bằng bối cảnh, không khởi động bằng lời chào hàng

Hỏi ngắn về vai trò, việc họ trực tiếp làm và những người phối hợp. Chưa giới thiệu tính năng đang định xây. Nếu mở đầu bằng bản giới thiệu “công cụ giúp hết thất lạc đơn”, các câu trả lời sau đó dễ xoay quanh giải pháp được gợi ý thay vì công việc thật.

### 4.3. Neo vào một sự kiện

Câu mở đầu nên chứa một công việc và một mốc sự kiện:

> “Lần gần nhất một khách hỏi bạn về tiến độ đơn là khi nào? Bạn kể lại từ lúc nhận câu hỏi đó nhé.”

Nếu câu trả lời là “Bên tôi thường xem trong nhóm chat”, có thể kéo về sự kiện:

> “Mình muốn hiểu kỹ một lần. Lần gần nhất bạn làm như vậy, khách hỏi qua đâu và lúc đó bạn đang làm gì?”

Nếu họ chưa từng trực tiếp làm công việc đó, không yêu cầu tưởng tượng mình là người làm. Xác nhận lại phạm vi vai trò, ghi nhận không có trải nghiệm phù hợp và chuyển sang nội dung khác nằm trong mục tiêu nghiên cứu nếu có; nếu không, kết thúc lịch sự. Lời kể về đồng nghiệp phải được đánh dấu là thông tin gián tiếp.

## 5. Bộ câu hỏi tái dựng sự kiện

### 5.1. Tác nhân khởi đầu và mục tiêu lúc đó

Tìm hiểu vì sao công việc bắt đầu và người tham gia đang cố đạt điều gì:

- “Điều gì khiến bạn bắt đầu kiểm tra đơn ở lần đó?”
- “Khi nhận câu hỏi, bạn cần biết thông tin gì để trả lời được?”
- “Lúc đó bạn đang ở đâu và đang làm việc gì khác?”
- “Có điều gì khiến câu trả lời cần có ngay, hay bạn có thể xử lý sau?”

Câu cuối đưa ra hai khả năng để tránh mặc định sự việc khẩn cấp. Nếu bối cảnh đã rõ, không cần hỏi lại mọi câu trong danh sách.

### 5.2. Các bước thực sự đã làm

Theo diễn biến thay vì chỉ xin một bản tóm tắt:

- “Bạn làm gì đầu tiên?”
- “Sau đó chuyện gì xảy ra?”
- “Bạn tìm thông tin ở đâu?”
- “Điều gì khiến bạn chọn chỗ đó trước?”
- “Bạn dựa vào đâu để quyết định thông tin này đủ tin cậy?”
- “Ở bước này có ai khác tham gia không? Họ làm phần nào?”

Tránh hỏi nhiều ý trong một lượt như “Bạn dùng công cụ nào, mất bao lâu, gặp khó gì và có thích không?”. Người tham gia dễ chỉ trả lời ý cuối, còn người hỏi khó biết phần nào chưa có dữ liệu.

### 5.3. Trở ngại và cách ứng phó

Không mặc định có lỗi hoặc bất tiện:

- “Có đoạn nào khác với điều bạn dự tính không?”
- “Khi thấy hai thông tin khác nhau, bạn đã làm gì tiếp?” Chỉ dùng câu này sau khi người tham gia đã kể về hai thông tin khác nhau.
- “Bạn có phải dừng việc khác để xử lý không? Nếu có, đó là việc gì?”
- “Bạn đã nhờ ai hoặc dùng cách nào để giải quyết lúc đó?”
- “Cách đó giải quyết được phần nào? Còn phần nào chưa rõ?”

Các bảng tính tự tạo, ảnh chụp màn hình, sổ tay, cuộc gọi và thao tác sao chép thủ công đều có thể là giải pháp đang được dùng. Đừng bỏ qua chỉ vì chúng không phải sản phẩm cạnh tranh có thương hiệu.

### 5.4. Kết quả và hệ quả

Đi từ điều đã diễn ra tới ý nghĩa của nó:

- “Cuối cùng bạn đã trả lời khách như thế nào?”
- “Sau câu trả lời đó còn việc gì phải làm tiếp không?”
- “Bạn biết việc này đã xong bằng dấu hiệu nào?”
- “Lần đó có ảnh hưởng gì đến công việc khác hoặc người khác không?”
- “Bạn có nhớ khoảng thời gian từ khi nhận câu hỏi đến khi trả lời được không? Bạn dựa vào mốc nào để nhớ?”

Nếu người tham gia ước lượng “chắc khoảng mười phút”, ghi là ước lượng do họ kể. Không chuyển thành thời gian đã được đo. Nếu họ nói “rất khó chịu”, có thể hỏi “Điều gì trong lần đó làm bạn khó chịu nhất?” thay vì tự suy ra khó chịu đồng nghĩa với thiệt hại doanh thu.

Hệ quả có thể là mất thời gian, sai quyết định, phụ thuộc người khác, bỏ lỡ một việc hoặc phải giải thích lại. Cũng có trường hợp người tham gia không thấy hệ quả đáng kể. Giữ cả hai loại kết quả.

### 5.5. Lựa chọn thay thế và những lần đã thay đổi

- “Trước cách làm hiện tại, bạn đã từng xử lý việc này theo cách nào khác?”
- “Lần gần nhất bạn thử thay đổi cách làm là khi nào? Điều gì khởi đầu việc đó?”
- “Bạn đã thử những bước gì và điều gì xảy ra sau đó?”
- “Ai quyết định sử dụng cách mới? Ai trực tiếp làm và ai chịu chi phí?”
- “Có điều gì khiến bạn quay lại cách cũ hoặc chưa đổi tiếp không?”

Người sử dụng, người mua và người phê duyệt có thể là các vai trò khác nhau. Không suy từ lời người sử dụng rằng tổ chức đã có ngân sách hoặc quyền mua. Khi chưa có lần thay đổi nào, ghi nhận điều đó; không ép người tham gia chọn một lý do từ danh sách nhóm đưa ra.

### 5.6. Trường hợp đối chiếu

Một sự kiện sâu chưa đủ để biết phạm vi của vấn đề. Có thể hỏi thêm:

- “Bạn nhớ một lần khác mà việc này diễn ra theo cách khác không?”
- “Có lần nào bạn trả lời được ngay? Bạn kể lại lần đó nhé.”
- “Giữa hai lần vừa kể, điều gì khác nhau về người tham gia, loại đơn hoặc nguồn thông tin?”
- “Theo bạn, lần vừa kể có giống các lần gần đây khác không? Có ví dụ nào giúp mình hiểu điểm giống hoặc khác đó?”

Câu trả lời tổng quát ở phần này là cách người tham gia nhìn nhận mẫu hành vi của mình, chưa phải số đo tần suất. Muốn biết bao nhiêu phần trăm đơn bị ảnh hưởng, nhóm cần một phương pháp đo phù hợp khác, chẳng hạn phân tích dữ liệu vận hành nếu có quyền truy cập và định nghĩa sự kiện rõ ràng.

## 6. Nhận diện và sửa câu hỏi gây lệch

| Câu hỏi dễ gây lệch | Vấn đề | Cách hỏi gắn với hành vi |
|---|---|---|
| “Bạn có thường bị thất lạc thông tin đơn không?” | Từ “thường” mơ hồ, câu hỏi đưa sẵn loại vấn đề | “Lần gần nhất cần biết tiến độ một đơn, bạn đã tìm thông tin như thế nào?” |
| “Chắc bạn rất mất thời gian vì phải xem nhiều nơi?” | Gợi cả nguyên nhân lẫn hệ quả | “Lần đó bạn xem những nguồn nào? Chuyện gì xảy ra ở mỗi bước?” |
| “Tại sao bạn không dùng phần mềm chuyên nghiệp?” | Phán xét cách làm và giả định giải pháp tốt hơn | “Trước đây bạn đã thử cách làm hoặc công cụ nào khác? Bạn kể một lần đã thử nhé.” |
| “Nếu có ứng dụng tự nhắc, bạn sẽ dùng chứ?” | Lời hứa tương lai dễ được đồng ý cho lịch sự | “Lần gần nhất cần nhớ việc giao đơn, bạn đã làm gì để không quên?” |
| “Bạn sẽ trả bao nhiêu cho tính năng này?” | Giá giả định không phải hành vi mua | “Lần gần nhất đơn vị bạn trả tiền cho công cụ hỗ trợ việc này, quyết định diễn ra như thế nào?” |
| “Bạn muốn bảng tổng hợp hay thông báo tự động?” | Ép chọn giữa hai giải pháp chưa được chứng minh | “Trong lần vừa kể, bạn thiếu thông tin gì ở thời điểm cần quyết định?” |
| “Công cụ này dễ dùng đúng không?” | Mời xác nhận đánh giá của người hỏi | Nếu đang tìm hiểu công cụ hiện tại: “Bạn kể lần gần nhất thực hiện việc đó bằng công cụ này nhé.” |

Câu hỏi tương lai đôi khi có ích để thu nhận ý tưởng hoặc kỳ vọng, nhưng phải ghi đúng loại dữ liệu. “Tôi sẽ dùng” là ý định được phát biểu tại thời điểm phỏng vấn, không phải bằng chứng đã chấp nhận sản phẩm. Nếu cần đánh giá khả năng sử dụng một thiết kế, tổ chức hoạt động quan sát người tham gia làm nhiệm vụ với thiết kế đó và phân biệt với phỏng vấn khám phá vấn đề.

Không cần tránh mọi câu hỏi “tại sao”. Điều cần tránh là giọng chất vấn và việc chấp nhận một lý do tổng quát như thể đã giải thích đầy đủ hành vi. “Lúc đó điều gì khiến bạn chọn gọi điện?” thường đưa người tham gia trở lại bối cảnh tốt hơn “Tại sao bạn không làm cách khác?”.

## 7. Sản phẩm mẫu: kịch bản phỏng vấn hành vi 40 phút

Thời lượng dưới đây là khung minh họa, không phải chuẩn bắt buộc. Nếu câu chuyện giàu thông tin, ưu tiên hiểu trọn một sự kiện hơn cố đi qua nhiều sự kiện nông.

### Phiếu chuẩn bị của người phỏng vấn

**Quyết định cần hỗ trợ:** Có tiếp tục khám phá vấn đề xác định trạng thái và ngày giao đơn ở nhóm cửa hàng nhỏ hay không?

**Câu hỏi nghiên cứu:** Người phụ trách lấy thông tin ở đâu; khi nào phải xác minh thêm; hệ quả là gì; cách làm hiện tại đang giải quyết tốt và chưa tốt phần nào?

**Giả thuyết cần giữ mở:** Phân tán thông tin có thể làm tăng nhu cầu xác minh, nhưng công việc cũng có thể được xử lý tốt nhờ quy ước phối hợp hiện có.

**Đối tượng:** Người trực tiếp kiểm tra trạng thái đơn và trả lời khách trong phạm vi thời gian tuyển chọn. Không loại người có trải nghiệm thuận lợi chỉ vì họ không xác nhận vấn đề.

**Không làm trong cuộc này:** Chào bán sản phẩm, xin người tham gia cam kết mua, giới thiệu bản mẫu trước khi tìm hiểu sự kiện, yêu cầu chia sẻ dữ liệu nhận dạng khách hàng.

| Thời lượng dự kiến | Phần | Câu hỏi cốt lõi và hành động |
|---|---|---|
| 0–4 phút | Giới thiệu | Nêu mục đích, quyền bỏ qua/dừng, cách dùng ghi chú; xin phép riêng nếu ghi âm |
| 4–8 phút | Bối cảnh | “Bạn phụ trách những phần nào khi khách hỏi tiến độ đơn? Phần nào bạn trực tiếp làm?” |
| 8–23 phút | Sự kiện chính | “Lần gần nhất là khi nào? Bạn kể từ lúc nhận câu hỏi nhé.” Sau đó lần theo tác nhân, các bước, người liên quan, điểm quyết định và kết quả |
| 23–29 phút | Hệ quả và cách xử lý | Hỏi tiếp về phần phát sinh trong câu chuyện; làm rõ điều đã thử, việc phải làm lại, mốc thời gian và mức chắc chắn của hồi ức |
| 29–35 phút | Đối chiếu và thay thế | Hỏi một lần khác; hỏi về lần đã thử đổi cách làm nếu có; làm rõ vì sao hai tình huống khác nhau |
| 35–40 phút | Xác nhận và kết thúc | Tóm tắt diễn biến bằng từ ngữ trung tính, mời sửa; hỏi điều quan trọng còn bỏ sót, cảm ơn và nhắc lại cách sử dụng thông tin đã thống nhất |

### Các nhánh cần viết sẵn

**Nếu trả lời quá tổng quát:**

> “Mình hiểu đó là cách thường dùng. Để hiểu rõ hơn, bạn chọn một lần gần nhất và kể lại từ lúc bắt đầu được không?”

**Nếu không nhớ lần gần nhất:**

> “Không cần nhớ chính xác ngày. Có lần nào gần đây bạn nhớ rõ hơn không? Nếu không thì mình bỏ qua phần này.”

**Nếu lần được kể không có trở ngại:**

> “Điều gì giúp bạn lấy được thông tin ở lần đó? Bạn dựa vào đâu để biết thông tin đã cập nhật?”

Không chuyển ngay sang hỏi “Vậy có lần nào rất tệ không?” chỉ để tìm xác nhận tiêu cực. Khi hỏi thêm một lần khác, giữ lời mời trung tính và ghi rõ cách đã chọn sự kiện.

**Nếu họ nhắc đến một tính năng muốn có:**

> “Mình ghi nhận ý tưởng đó. Bạn nhớ lần nào khiến bạn nghĩ đến việc cần tính năng này không? Lúc đó bạn đã xử lý bằng cách nào?”

**Nếu họ kể điều nghe từ người khác:**

> “Phần nào bạn trực tiếp tham gia hoặc chứng kiến? Phần nào bạn được kể lại?”

**Nếu họ muốn cho xem một màn hình hoặc tài liệu:**

Chỉ xem khi nội dung liên quan và được phép chia sẻ. Nhắc họ che tên, số điện thoại, địa chỉ, mã đơn và các thông tin nhạy cảm không cần thiết. Xin phép trước khi chụp hoặc lưu; được cho xem không đồng nghĩa được sao chép. Nếu không thể chia sẻ an toàn, tiếp tục bằng mô tả.

**Nếu họ hỏi sản phẩm của nhóm sẽ có gì:**

> “Phần trao đổi này tập trung vào cách bạn đang làm để nhóm không áp sẵn một giải pháp. Mình xin hoàn thành phần trải nghiệm trước.”

Nếu nghiên cứu có phần giới thiệu ý tưởng riêng, tách rõ thời điểm bắt đầu phần đó trong ghi chú. Không trộn phản hồi sau khi xem ý tưởng với dữ liệu khám phá ban đầu.

### Đầu vào và bản bàn giao hoàn chỉnh

Để dùng kịch bản trên cho một ca đầu-cuối, nhóm đặt mã nghiên cứu **DH-01** và mã người tham gia **P01**. P01 trực tiếp trả lời khách về tiến độ đơn trong bốn tuần gần đây; đây là khoảng gợi nhớ minh họa đã chọn khi tuyển, không phải chuẩn cho mọi nghiên cứu. Nhóm chỉ ghi chú, không thu âm và không lưu tài liệu khách hàng. Trước buổi trao đổi, nhóm đã thống nhất với người tham gia: chỉ người phỏng vấn và người ghi chú được đọc bản ghi thô; nhóm sản phẩm nhận bản tổng hợp không chứa thông tin định danh; bản ghi thô được xóa sau 30 ngày kể từ buổi trao đổi. Mốc 30 ngày là quy ước giả định của ca, không phải thời hạn pháp lý mặc định.

**Bộ đầu ra dùng ngay:** phiếu chuẩn bị, lịch trình và các nhánh ở trên; lời mở đầu tại mục 4.1 được điều chỉnh đúng phạm vi dữ liệu vừa nêu; mẫu ghi nhận tại mục 9; phiếu kết quả dưới đây sau hội thoại minh họa ở mục 10. Các phần này tạo thành một kịch bản có đầu vào, cách điều phối và đầu ra để người khác trong nhóm có thể tiếp tục sử dụng.

| Trường trong phiếu kết quả DH-01/P01 | Nội dung hoàn chỉnh của ca minh họa |
|---|---|
| Sự kiện và cách chọn | Một lần khách hỏi tiến độ gần đây mà P01 nhớ rõ, chiều thứ Sáu tuần trước; được chọn sau khi lời kể ban đầu còn tổng quát |
| Vai trò, tác nhân và mục tiêu | P01 đang kiểm hàng nhập, nhận tin nhắn từ khách và cần xác nhận ngày giao để trả lời |
| Chuỗi hành vi được kể | Mở bảng thấy ngày thứ Bảy → tìm chat thấy thông tin chuyển thứ Hai chưa rõ đã chốt → gọi người kho xác nhận → nhắn khách → tiếp tục kiểm hàng |
| Kết quả, hệ quả và mức chắc chắn | Đã trả lời khách ngày thứ Hai; việc kiểm hàng bị tạm dừng, chưa có việc trễ được kể. Thời gian khoảng mười phút là ước lượng, không phải đo trực tiếp |
| Trường hợp đối chiếu | P01 kể một đơn không đổi lịch, xem bảng là trả lời được; cần tìm hiểu thêm điều kiện khác nhau giữa hai lần |
| Nguồn và phần chưa biết | Tất cả diễn biến quá khứ là lời kể. Nhóm chưa xem mốc tin nhắn, chưa có dữ liệu về tần suất xác minh, mức hài lòng của khách hoặc khả năng chi trả |
| Diễn giải tạm thời | Ở sự kiện này, thông tin đổi ngày chưa đủ rõ để P01 trả lời ngay; chưa đủ căn cứ khái quát cho mọi cửa hàng |
| Hành động tiếp theo | Tiếp tục hỏi các trường hợp đổi ngày và không đổi ngày trong phạm vi tuyển chọn; chưa đưa tính năng thông báo tự động vào cam kết lộ trình |

**Quy tắc nghiệm thu dạng Given–When–Then cho người điều phối:**

| Given: điều kiện | When: diễn biến | Then: hành động và dấu vết phải có |
|---|---|---|
| P01 đồng ý ghi chú, không có thỏa thuận ghi âm | Bắt đầu buổi phỏng vấn | Không bật ghi âm; ghi lại phạm vi đồng ý và dùng mã P01 trong phiếu |
| P01 có trải nghiệm phù hợp | P01 chỉ nói “hay xem chat, khá rối” | Mời chọn một lần nhớ rõ và hỏi bước đầu; chưa ghi “quy trình luôn rối” là phát hiện |
| P01 mô tả một lần không gặp trở ngại | Câu chuyện kết thúc thuận lợi | Hỏi điều gì giúp hoàn thành và tìm một lần đối chiếu trung tính; không ép kể thất bại |
| P01 không nhớ được sự kiện dù đã gợi mở trung tính | Không còn dữ kiện để tái dựng | Ghi “không nhớ đủ chi tiết”, bỏ qua nhánh đó; không điền suy đoán của người hỏi |
| P01 đề nghị mở một màn hình có tên khách | Nội dung có nguy cơ lộ định danh | Yêu cầu che phần không cần thiết trước khi xem; không chụp hoặc lưu, có thể tiếp tục bằng lời kể |

### Vì sao chọn thiết kế này?

1. **Giữ một sự kiện làm trục chính:** các câu hỏi nối vào cùng một chuỗi nên nhóm biết công cụ, quyết định và hệ quả thuộc lần nào. Nhờ đó không ghép nhiều hồi ức thành một hành trình chưa từng tồn tại.
2. **Có cả đường thuận lợi và đường chưa nhớ:** giả thuyết có cơ hội bị làm yếu; khoảng trống dữ liệu được giữ nguyên thay vì bị lấp bằng câu hỏi dẫn dắt.
3. **Chốt bằng phiếu kết quả, không bằng danh sách tính năng:** nhóm nhận được bằng chứng truy nguyên được cùng điều chưa biết. Một ước lượng thời gian không bị biến thành số đo hay cam kết lợi ích sản phẩm.
4. **Giới hạn dữ liệu ngay khi thiết kế:** chỉ ghi phần cần cho quyết định nghiên cứu, quy định người xem và thời hạn giữ. Kịch bản có thể chạy mà không đòi người tham gia mở dữ liệu khách hàng.

**Nhánh ngoại lệ quan trọng:** nếu P01 rút đồng ý trong buổi, dừng phần đang thực hiện, làm rõ dữ liệu nào không còn được sử dụng và xử lý theo thỏa thuận nghiên cứu đã thông báo. Không tiếp tục hỏi cho đủ lịch trình hoặc dùng dữ liệu ngoài phạm vi đồng ý. Nếu chỉ không nhớ một sự kiện, đó là giới hạn hồi ức, không được ghi thành “không có vấn đề”.

## 8. Cách điều phối để câu chuyện không biến thành cuộc xác nhận

### Hỏi ngắn, đợi câu trả lời và theo đúng từ người tham gia dùng

Một khoảng dừng ngắn có thể giúp người tham gia nhớ tiếp. Không vội lấp khoảng trống bằng ví dụ về vấn đề nhóm muốn tìm. Nếu họ nói “bị treo”, hãy hỏi “Bạn nói ‘bị treo’ là thế nào trong lần này?” thay vì tự đổi thành “hệ thống lỗi”.

Những lời như “Đúng rồi!”, “Đó chính là vấn đề bên mình thấy!” có thể khuyến khích người tham gia tiếp tục xác nhận. Có thể đáp trung tính: “Mình hiểu, rồi bạn làm gì tiếp?”.

### Theo sát một điểm chưa rõ trước khi chuyển chủ đề

Khi nghe “Tôi phải gọi người kho”, chưa nên kết luận có phụ thuộc nghiêm trọng. Cần biết gọi để hỏi điều gì, cuộc gọi có phải một bước bình thường, có liên hệ được không và kết quả ra sao. Một thao tác chỉ có ý nghĩa khi được đặt trong bối cảnh.

### Giữ quyền điều khiển trải nghiệm ở người tham gia

Không tranh luận rằng cách họ làm là sai. Không hướng dẫn họ dùng công cụ trong lúc đang tìm hiểu hành vi quá khứ. Nếu phải hỗ trợ một tình huống khác, ghi rõ phần can thiệp để không nhầm với hành vi tự nhiên.

### Tóm tắt để được sửa, không để được đồng ý cho xong

Thay vì nói “Vậy bạn cần hệ thống tập trung đúng không?”, có thể nói:

> “Mình đang hiểu là lúc khách hỏi, bạn mở bảng theo dõi trước, rồi xem tin nhắn để kiểm tra ngày đã đổi; sau đó bạn gọi người phụ trách kho và mới trả lời khách. Mình có bỏ sót hoặc đảo sai bước nào không?”

Đây là kiểm tra diễn biến. Người tham gia xác nhận diễn biến không có nghĩa họ đã xác nhận một giải pháp sản phẩm.

## 9. Ghi nhận để giữ nguyên chất lượng bằng chứng

Một mẫu ghi chú theo sự kiện giúp nhóm tránh chỉ lưu các câu nói gây ấn tượng:

```text
Mã người tham gia: [mã nghiên cứu, không dùng tên khách hàng]
Vai trò trực tiếp trong công việc:
Sự kiện được kể và khoảng thời gian:
Cách chọn sự kiện: lần gần nhất / lần nhớ rõ / trường hợp đối chiếu
Tác nhân khởi đầu:
Mục tiêu lúc đó:
Các bước theo thứ tự:
Nguồn thông tin, công cụ và người liên quan:
Điểm quyết định và căn cứ được kể:
Trở ngại hoặc điều diễn ra thuận lợi:
Cách xử lý đã làm:
Kết quả và hệ quả được kể:
Thời gian, tần suất, chi phí: [đo được / tự ước lượng / chưa rõ]
Trường hợp khác để đối chiếu:
Nguồn bằng chứng: [lời kể / quan sát trực tiếp / tài liệu được phép xem]
Phần không nhớ, không hỏi hoặc không muốn trả lời:
Trích dẫn nguyên văn: [chỉ ghi khi giữ được đúng lời]
Diễn giải của người nghiên cứu: [tách riêng]
Câu hỏi còn mở cho vòng sau:
```

Ba lớp sau phải được phân biệt:

| Lớp dữ liệu | Ví dụ | Giới hạn |
|---|---|---|
| Lời kể | “Người tham gia kể rằng đã mở bảng theo dõi rồi gọi người kho” | Là hồi ức của họ, không phải nhóm đã quan sát sự kiện lúc nó xảy ra |
| Quan sát trong cuộc nghiên cứu | “Trong cuộc trao đổi, người tham gia mở mẫu bảng đã che thông tin riêng và chỉ vào hai cột ngày” | Cho thấy mẫu bảng được xem lúc đó; không chứng minh toàn bộ diễn biến quá khứ |
| Diễn giải | “Có thể việc đổi ngày chưa được cập nhật nhất quán giữa các nguồn” | Giả thuyết phân tích cần tiếp tục kiểm chứng |

Không đặt trong ngoặc kép câu đã được người ghi chú viết lại bằng ý mình. Nếu không ghi được nguyên văn, dùng cách diễn đạt “Người tham gia mô tả rằng…”. Giữ thông tin định danh ngoài bản tổng hợp khi không cần, và chỉ chia sẻ trong phạm vi đã được đồng ý.

## 10. Ví dụ ngắn: từ câu trả lời chung đến một sự kiện có thể phân tích

Đoạn hội thoại sau được tạo để minh họa kỹ thuật hỏi, không phải trích từ nghiên cứu thực tế.

**Người hỏi:** Lần gần nhất một khách hỏi bạn về tiến độ đơn là khi nào? Bạn kể từ lúc nhận câu hỏi nhé.

**Người tham gia:** Bên tôi hay phải xem chat, khá rối.

**Người hỏi:** Bạn chọn một lần gần đây mà bạn nhớ rõ được không? Khi đó khách hỏi qua đâu?

**Người tham gia:** Chiều thứ Sáu tuần trước, khách nhắn vào số cửa hàng. Tôi đang kiểm hàng nhập.

**Người hỏi:** Bạn làm gì đầu tiên?

**Người tham gia:** Tôi xem bảng theo dõi. Bảng ghi giao thứ Bảy, nhưng tôi nhớ người kho có nhắn đổi lịch.

**Người hỏi:** Sau khi thấy ngày đó, bạn làm gì tiếp?

**Người tham gia:** Tôi tìm lại đoạn chat. Có tin nhắn nói chuyển sang thứ Hai nhưng không rõ đã chốt chưa, nên tôi gọi người kho.

**Người hỏi:** Cuộc gọi giúp bạn biết điều gì?

**Người tham gia:** Biết là đã đổi sang thứ Hai. Tôi nhắn lại khách rồi mới quay lại kiểm hàng.

**Người hỏi:** Bạn nhớ khoảng thời gian từ khi khách hỏi đến khi trả lời được không? Bạn dựa vào mốc nào để nhớ?

**Người tham gia:** Chắc khoảng mười phút, tôi không nhớ chính xác và chưa kiểm tra lại giờ tin nhắn.

**Người hỏi:** Việc đang kiểm hàng lúc đó có bị ảnh hưởng gì không?

**Người tham gia:** Chỉ phải tạm dừng, sau đó làm tiếp. Hôm đó chưa thấy có việc gì trễ vì chuyện này.

**Người hỏi:** Có lần gần đây nào bạn trả lời được theo cách khác không?

**Người tham gia:** Hôm trước có đơn không đổi lịch, tôi xem bảng là trả lời ngay.

### Cách ghi nhận phù hợp

- Có một sự kiện được kể đủ chuỗi: khách hỏi, xem bảng, tìm chat, gọi người kho, trả lời khách và quay lại việc cũ.
- Ở sự kiện đó, người tham gia cần xác nhận một lần đổi ngày trước khi trả lời.
- “Khoảng mười phút” là tự ước lượng, chưa được đối chiếu với mốc thời gian.
- Người tham gia kể việc kiểm hàng bị tạm dừng nhưng không nêu việc bị trễ; không ghi thành “gây chậm vận hành”.
- Trường hợp không đổi lịch được kể là có thể trả lời từ bảng. Đây là hướng đối chiếu đáng tìm hiểu thêm, chưa phải kết luận nhân quả.

### Những kết luận chưa có căn cứ

- “Mọi cửa hàng đều mất mười phút mỗi lần khách hỏi.” Một sự kiện không cho phép tính thời gian trung bình hay mức phổ biến.
- “Cần xây thông báo tự động.” Câu chuyện chưa so sánh các cách giải quyết và chưa chứng minh thông báo là phương án phù hợp.
- “Cửa hàng sẽ trả tiền cho sản phẩm.” Cuộc trao đổi chưa có hành vi mua hoặc bằng chứng về người có quyền quyết định ngân sách.
- “Khách không hài lòng.” Đoạn kể chưa cung cấp phản ứng đó của khách.

### Một bước học tiếp hợp lý

Nhóm có thể tiếp tục tìm hiểu cách cập nhật khi ngày giao thay đổi và so sánh với những đơn không đổi ngày. Nếu có dữ liệu vận hành được phép sử dụng, nhóm có thể thiết kế phép đo số lần cần xác minh theo định nghĩa rõ ràng. Sau khi hiểu vấn đề đủ sâu, mới chọn một giả thuyết giải pháp để thử. Phỏng vấn giúp thu hẹp điều cần học, không thay thế phép đo hoặc thử nghiệm đó.

## 11. Mẫu kịch bản có thể điền cho chủ đề khác

```text
Tên nghiên cứu:
Quyết định sản phẩm cần hỗ trợ:
Phạm vi người dùng và công việc:
Điều nhóm đang giả định:
Điều có thể làm nhóm đổi ý:
Tiêu chí người tham gia:
Khoảng thời gian gợi nhớ và lý do chọn:
Thời lượng dự kiến:
Quy ước ghi chú, đồng ý tham gia và bảo vệ thông tin:

MỞ ĐẦU
- Nêu mục đích, quyền bỏ qua/dừng và cách dùng dữ liệu.
- Xin phép riêng cho ghi âm hoặc lưu hình ảnh nếu có.

BỐI CẢNH
- Bạn trực tiếp phụ trách phần nào của [công việc]?
- Ai khác tham gia và họ làm phần nào?

SỰ KIỆN CHÍNH
- Lần gần nhất bạn [hành vi cụ thể] là khi nào?
- Điều gì khởi đầu lần đó?
- Bạn muốn đạt kết quả gì vào lúc ấy?
- Bạn làm gì đầu tiên? Sau đó chuyện gì xảy ra?
- Bạn dùng nguồn thông tin hoặc công cụ nào, dựa vào đâu để chọn?
- Có điểm nào khác dự tính không? Bạn xử lý thế nào?
- Cuối cùng kết quả ra sao? Bạn biết việc đã xong bằng cách nào?
- Có ảnh hưởng gì đến việc khác hoặc người khác không?

ĐỐI CHIẾU
- Bạn nhớ một lần khác diễn ra theo cách khác không?
- Những điều kiện nào khác giữa hai lần?
- Bạn đã từng thử đổi cách làm chưa? Kể lại một lần nếu có.

NHÁNH DỰ PHÒNG
- Nếu không có trải nghiệm: xác nhận phạm vi, không hỏi giả định thay thế.
- Nếu không nhớ: xin một lần nhớ rõ hơn hoặc bỏ qua.
- Nếu chỉ phát biểu ý kiến: hỏi sự kiện dẫn tới nhận xét đó.
- Nếu có thông tin nhạy cảm: không thu thập phần không cần thiết.

KẾT THÚC
- Tóm tắt diễn biến và mời sửa.
- Hỏi điều quan trọng còn thiếu trong phạm vi nghiên cứu.
- Cảm ơn, nhắc lại cách sử dụng thông tin đã thống nhất.
```

Trước buổi chính thức, đọc thử lời mở đầu và diễn tập kịch bản với một người trong nhóm. Hoạt động này giúp phát hiện câu quá dài, từ khó hiểu và lịch trình không khả thi. Không đưa câu trả lời của đồng nghiệp trong buổi diễn tập vào tập bằng chứng người dùng nếu họ không thuộc đối tượng nghiên cứu và không tham gia theo quy trình tương ứng.

## Lỗi thường gặp và cách sửa

Các câu hỏi dễ gây lệch đã được đối chiếu ở mục 6. Bảng dưới tập trung vào lỗi khi tuyển người, điều phối và bàn giao dữ liệu.

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ tuyển người vừa than phiền về quy trình | Mẫu được chọn theo kết luận mong đợi nên khó tìm điều kiện công việc đang diễn ra tốt | Sai: “chỉ người thấy quản lý đơn rất phiền”. Đúng: “người trực tiếp trả lời tiến độ trong bốn tuần”, ghi rõ có cả trải nghiệm thuận lợi và bất thuận |
| Ghép các câu “thường làm” thành một sự kiện | Không có mốc để biết các bước có thực sự nối nhau; câu chuyện tổng hợp có thể chưa từng xảy ra | Xin một lần cụ thể; ghi riêng lần chính và lần đối chiếu. Nếu vẫn không nhớ, đánh dấu chưa đủ dữ kiện thay vì tự dựng chuỗi |
| Hỏi đủ mọi dòng kịch bản dù người tham gia đã trả lời | Xem kịch bản là biểu mẫu cứng, làm lặp câu và mất thời gian hỏi sâu điểm chưa rõ | Đánh dấu chủ đề đã có dữ liệu, hỏi tiếp bằng chính từ người tham gia dùng và ưu tiên hoàn tất một sự kiện |
| Ghi “mất 10 phút” như số đo của hệ thống | Bỏ nguồn và độ chắc chắn, khiến người đọc tưởng thời gian đã được xác minh | Ghi “P01 ước lượng khoảng mười phút, chưa đối chiếu giờ tin nhắn”; muốn dùng số đo thì thiết kế phép đo riêng có quyền truy cập |
| Bật thu âm vì người tham gia đã đồng ý nói chuyện | Nhầm đồng ý tham gia với đồng ý thu âm, thu thập dữ liệu ngoài thỏa thuận | Xin phép thu âm riêng trước khi bật; nếu không được phép, chỉ ghi chú khi cách này đã được đồng ý |
| Chốt xây tính năng ngay khi nghe một câu chuyện nổi bật | Thiên lệch do câu chuyện dễ nhớ; chưa biết mức phổ biến, lựa chọn thay thế hay người quyết định mua | Bàn giao sự kiện, giới hạn và điều cần kiểm chứng tiếp; giữ đề xuất tính năng ở dạng giả thuyết, chưa cam kết vào lộ trình |

## Bài thực hành

Các dữ kiện dưới đây đều là tình huống giả định dùng cho học tập. Bốn bài có đầu vào độc lập, tăng dần từ sửa câu hỏi đến xử lý biên và thiết kế kịch bản hoàn chỉnh.

### Bài 1. Sửa câu hỏi để thu được sự kiện

**Đầu vào:** nhóm tìm hiểu cách nhân viên xử lý yêu cầu đổi ca làm. Bản nháp có ba câu: “Ứng dụng đổi ca mới chắc sẽ tiện hơn đúng không?”, “Bạn thường mất bao lâu và bực thế nào khi đổi ca?”, “Nếu được báo tự động, bạn sẽ dùng chứ?”. Nhóm chưa xây ứng dụng và chưa biết có trở ngại hay không.

**Đầu ra:** viết lại ba câu hỏi mở, mỗi câu một ý, dẫn về hành vi đã xảy ra; kèm một câu giải thích loại lệch đã loại bỏ ở mỗi câu. Không giới thiệu giải pháp mới trong câu sửa.

### Bài 2. Tuyển đúng trải nghiệm mà không chọn sẵn kết luận

**Đầu vào:** nhóm muốn tìm hiểu người mua thực phẩm đặt giao về nhà tại một khu vực đã chọn. Công việc thường lặp hằng tuần. Có bốn hồ sơ giả định: A trực tiếp đặt hôm qua và nhận đủ hàng; B trực tiếp đặt tuần trước rồi đổi sang mua tại cửa hàng; C chưa từng đặt, chỉ nghe bạn phàn nàn; D từng đặt lần cuối tám tháng trước. Nhóm có thể phỏng vấn hai người ở vòng đầu, mục tiêu là tìm hiểu quá trình đặt gần đây chứ không chỉ lỗi giao hàng.

**Đầu ra:** đề xuất một tiêu chí hành vi, một khoảng gợi nhớ có lý do, hai câu sàng lọc trung tính và hai hồ sơ phù hợp. Nêu rõ vì sao chưa chọn hai người còn lại, không suy rằng người đặt thành công không có gì để học.

### Bài 3. Xử lý ngoại lệ và giữ đúng loại bằng chứng

**Đầu vào:** khi hỏi lần gần nhất gửi yêu cầu hoàn tiền, người tham gia trả lời: “Không nhớ lần nào rõ, nhưng chắc mất cả giờ; đồng nghiệp tôi kể thế. Tôi không muốn ghi âm. Tôi có thể mở màn hình, nhưng có thông tin tài khoản của khách”.

**Đầu ra:** viết ba bước điều phối tiếp theo; viết một dòng ghi chú tách lời kể gián tiếp khỏi điều chưa biết; nêu một kết luận không được rút ra. Không yêu cầu người tham gia đoán thêm thời gian hoặc chia sẻ định danh.

### Bài 4. Thiết kế kịch bản tổng hợp cho việc đặt lịch học thử

**Đầu vào:**

Bạn là người quản lý sản phẩm đang tìm hiểu việc học viên đặt lịch học thử tại một trung tâm. Nhóm đang cân nhắc có nên khám phá sâu hơn vấn đề học viên bỏ dở trước khi xác nhận lịch. Nhóm chưa quyết định xây tính năng nhắc lịch hay đổi giao diện đặt lịch. Chưa có dữ liệu về tỷ lệ bỏ dở, nguyên nhân hoặc khả năng chi trả.

Hãy tạo kịch bản cho một cuộc phỏng vấn 30 phút với một người đã bắt đầu đặt lịch học thử gần đây. Giữ mở cả khả năng họ đã xác nhận, đổi sang kênh khác hoặc dừng lại. Không giả định mọi trường hợp chưa xác nhận đều xuất phát từ giao diện.

Yêu cầu:

1. Viết một quyết định cần hỗ trợ, hai câu hỏi nghiên cứu và một giả thuyết có thể bị bác bỏ.
2. Viết tiêu chí chọn người theo hành vi, kèm khoảng thời gian gợi nhớ do bạn lựa chọn và lý do.
3. Viết câu mở đầu dẫn đến một lần đặt lịch cụ thể, sau đó tối đa tám câu hỏi cốt lõi theo diễn biến.
4. Viết ba nhánh: không nhớ rõ; chuyển sang gọi điện; dừng vì chưa quyết định học.
5. Sửa câu “Nếu được nhắc tự động, bạn sẽ hoàn thành đặt lịch chứ?” thành một câu hỏi tìm hiểu hành vi đã xảy ra.
6. Viết cách ghi nhận giới hạn dữ liệu nếu người tham gia chỉ nhớ “lúc đó hơi bận” mà không kể thêm được chi tiết.

**Đầu ra:** kịch bản 30 phút có đủ sáu phần yêu cầu trên và phân bổ thời lượng; kèm mẫu ghi nhận ngắn, không gộp người đổi kênh với người chưa hoàn tất. Dùng tối đa tám câu hỏi cốt lõi, còn nhánh dự phòng chỉ dùng khi điều kiện tương ứng xuất hiện.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Một cách sửa:

1. “Lần gần nhất bạn cần đổi ca là khi nào? Bạn kể từ lúc nảy sinh nhu cầu đó nhé.” Câu này bỏ lời giới thiệu giải pháp và lời mời xác nhận; phần mốc thời gian chỉ giúp neo vào một sự kiện.
2. “Ở lần vừa kể, từ lúc đề nghị đổi đến khi biết kết quả, những bước nào đã diễn ra?” Câu này tập trung vào diễn biến thay vì gán sẵn vừa tốn thời gian vừa bực bội. Chỉ hỏi riêng thời gian hoặc cảm xúc khi cần làm rõ sau câu trả lời.
3. “Trong lần đó, bạn biết đề nghị đổi ca đã được chấp nhận hay chưa bằng cách nào?” Câu này tìm cơ chế đang dùng, không đòi dự đoán sẽ dùng thông báo tự động.

**Bài 2.** Tiêu chí: người trực tiếp bắt đầu một lần đặt thực phẩm giao về nhà trong bốn tuần gần nhất tại khu vực nghiên cứu, bất kể nhận hàng thành công, đổi kênh hay dừng lại. Bốn tuần là một lựa chọn cho vòng này vì công việc lặp hằng tuần và cần ưu tiên hồi ức còn gần; vẫn ghi rõ lần được kể thực sự xảy ra lúc nào.

- Sàng lọc 1: “Trong bốn tuần gần đây, bạn có trực tiếp bắt đầu đặt thực phẩm giao về nhà không?”
- Sàng lọc 2: “Lần gần nhất là khi nào và việc đó kết thúc ra sao?”. Không hỏi “có bị giao sai không?” làm điều kiện tuyển.
- Chọn A và B vì cả hai có hành vi trực tiếp, gần đây, nhưng kết quả khác nhau để học điều kiện dẫn đến từng kết quả. Chưa chọn C vì chỉ có thông tin gián tiếp; D ngoài khoảng gợi nhớ đã đặt. Đây là quyết định tuyển cho một vòng, không chứng minh câu chuyện của D vô giá trị trong mọi nghiên cứu.

**Bài 3.** Ba bước phù hợp:

1. Xác nhận không ghi âm; chỉ tiếp tục bằng ghi chú nếu được đồng ý. Quyền trao đổi không tự bao gồm quyền thu âm.
2. Không mở màn hình có dữ liệu tài khoản khách. Đề nghị mô tả bằng lời hoặc chỉ xem sau khi phần nhạy cảm được che an toàn, không chụp/lưu. Được đề nghị cho xem chưa đủ để bỏ qua việc giảm thiểu dữ liệu.
3. Hỏi “Có lần nào bạn trực tiếp gửi yêu cầu và nhớ rõ hơn không?”. Nếu không, ghi không có sự kiện đủ chi tiết và bỏ qua nhánh; không kéo lời đồng nghiệp thành trải nghiệm trực tiếp.

Dòng ghi chú: “Người tham gia không nhớ một lần trực tiếp đủ rõ; nhắc ước lượng ‘cả giờ’ từ lời đồng nghiệp, chưa xác minh, không có số đo thời gian; không đồng ý ghi âm; chưa xem màn hình khách”. Không được kết luận quy trình hoàn tiền trung bình mất một giờ vì nguồn hiện tại vừa gián tiếp vừa không có phép đo.

**Bài 4.** Phương án gợi ý giữ mở các kết quả:

Không có một bộ câu hỏi duy nhất đúng. Một phương án phù hợp có thể là:

- **Quyết định:** Có tiếp tục nghiên cứu trở ngại trong quá trình xác nhận lịch học thử không, và nhóm cần làm rõ giai đoạn nào trước?
- **Câu hỏi nghiên cứu:** Người học chuyển từ nhu cầu học thử đến lựa chọn lịch ra sao? Những điều kiện nào dẫn tới xác nhận, đổi kênh hoặc dừng lại?
- **Giả thuyết:** Thiếu thông tin cần thiết để chọn buổi học có thể khiến một số người dừng việc đặt lịch. Giả thuyết yếu đi nếu các sự kiện được kể cho thấy thông tin đã đầy đủ nhưng họ dừng vì lý do khác, hoặc nếu họ hoàn thành qua một kênh khác thuận tiện.
- **Tiêu chí:** Người đã trực tiếp bắt đầu đặt lịch trong khoảng thời gian được giải thích là đủ gần để có thể nhớ các bước. Không chỉ chọn người đã báo lỗi giao diện.
- **Câu mở đầu:** “Lần gần nhất bạn bắt đầu đặt lịch học thử là khi nào? Bạn kể từ lúc nghĩ đến việc đặt lịch đó nhé.”
- **Các ý hỏi cốt lõi:** Điều khởi đầu; nơi bắt đầu; thông tin cần biết; bước đầu; bước tiếp; điểm quyết định; việc đã làm khi gặp điều chưa rõ; kết quả cuối cùng.
- **Nhánh gọi điện:** “Điều gì khiến bạn chuyển sang gọi ở thời điểm đó? Trong cuộc gọi, bạn đã làm được điều gì tiếp theo?”. Không ghi là bỏ cuộc nếu họ đã hoàn tất bằng điện thoại.
- **Nhánh chưa quyết định học:** “Ở thời điểm đó bạn đang cân nhắc những gì? Sau khi dừng, bạn đã làm gì tiếp?”. Không gán ngay việc này cho lỗi luồng đặt lịch.
- **Nhánh không nhớ rõ:** “Có lần bắt đầu đặt lịch nào gần đây bạn nhớ rõ hơn không?”. Nếu vẫn không nhớ, bỏ qua diễn biến và ghi thiếu dữ kiện; không tự gợi một nguyên nhân để họ chọn.
- **Câu thay thế về nhắc lịch:** “Trong lần vừa kể, sau khi tạm dừng bạn có quay lại không? Điều gì khiến bạn quay lại hoặc nhớ tới việc đó?”. Câu này không giả định có lời nhắc và cũng chấp nhận kết quả không quay lại.
- **Giới hạn dữ liệu:** Ghi rằng người tham gia nhớ mình bận nhưng chưa tái dựng được tác nhân, thời điểm hoặc các việc xen vào; chưa đủ căn cứ kết luận bận là nguyên nhân chính. Không lấp chỗ trống bằng suy đoán của nhóm.

Một khoảng gợi nhớ khả thi cho vòng minh họa là bốn tuần, được chọn để ưu tiên lần đặt còn nhớ rõ; cần điều chỉnh nếu chu kỳ cân nhắc học thử của nhóm thực tế dài hơn. Lịch 30 phút có thể là: 0–3 giới thiệu và đồng ý; 3–6 vai trò/bối cảnh; 6–20 tái dựng một lần đặt; 20–26 hỏi sâu và đối chiếu; 26–30 tóm tắt, mời sửa và kết thúc. Không thêm phần giới thiệu ý tưởng nhắc lịch trong 30 phút này.

Tám câu hỏi cốt lõi dùng lần lượt khi chưa có thông tin: (1) “Điều gì khiến bạn bắt đầu nghĩ tới buổi học thử lần đó?”; (2) “Bạn bắt đầu tìm nơi đặt ở đâu?”; (3) “Bạn cần biết thông tin gì để chọn buổi học?”; (4) “Bạn làm gì đầu tiên khi bắt đầu đặt?”; (5) “Sau đó chuyện gì xảy ra?”; (6) “Ở điểm bạn vừa kể, điều gì khiến bạn chọn bước tiếp theo?”; (7) “Khi gặp điều chưa rõ, bạn đã xử lý thế nào?” nếu có điều chưa rõ; (8) “Cuối cùng lần đặt đó kết thúc ra sao?”. Câu mở đầu neo sự kiện và các nhánh đã nêu được dùng khi cần, không đọc toàn bộ như một bảng hỏi cứng.

Mẫu ghi nhận ngắn: mã người tham gia; lần đặt và cách chọn; các bước; kênh bắt đầu/kênh kết thúc; kết quả đã xác nhận/chưa xác nhận/chưa rõ; điều kiện quyết định theo lời kể; nguồn và mức chắc chắn; giới hạn; diễn giải riêng; điều cần hỏi tiếp. Tách kênh khỏi kết quả vì chuyển sang điện thoại vẫn có thể hoàn tất việc đặt.

Nếu kịch bản khiến người được hỏi dễ dàng trả lời toàn bộ bằng “có”, “không” hoặc dự đoán tương lai mà không kể một lần đã xảy ra, cần viết lại các câu cốt lõi. Nếu kịch bản chỉ có thể thu được chuyện thất bại, cần thêm đường dẫn cho trải nghiệm thuận lợi và những lựa chọn khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không nên đọc nguyên giả thuyết của nhóm rồi hỏi người tham gia “Có đúng không?”?
2. “Bạn có thích ý tưởng nhắc lịch không?” và “Lần đó bạn nhớ quay lại bằng cách nào?” tạo ra hai loại dữ liệu khác nhau thế nào?
3. Lần gần nhất có luôn đại diện cho cách người dùng làm việc không? Nên bổ sung gì trong kịch bản?
4. Người tham gia ước lượng một việc mất mười phút. Điều gì xảy ra nếu nhóm ghi nó như số đo đã kiểm chứng?
5. Nếu lần được kể diễn ra thuận lợi, người phỏng vấn nên khai thác điều gì thay vì cố tìm nỗi đau?
6. Đồng ý tham gia, đồng ý ghi âm và cho xem màn hình có đồng nghĩa được lưu và chia sẻ mọi dữ liệu không? Vì sao?

<details>
<summary>Mở đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Cách hỏi đó tiết lộ đáp án nhóm mong đợi, dễ thu được sự đồng thuận hoặc lời xác nhận cho lịch sự. Chuyển điều muốn biết thành lời mời kể một sự kiện cụ thể, rồi đối chiếu diễn biến với giả thuyết khi phân tích.
2. Câu thứ nhất thu phản ứng hoặc sở thích về ý tưởng đang được giới thiệu; câu thứ hai thu lời kể về tác nhân trong một sự kiện quá khứ. Cả hai đều có giới hạn, nhưng sở thích không chứng minh hành vi sử dụng trong tương lai và hồi ức không tự trở thành quan sát trực tiếp.
3. Không. Lần gần nhất có thể chịu điều kiện đặc biệt hoặc chỉ là một trường hợp trong nhiều trường hợp. Hỏi thêm một lần đối chiếu, ghi điều kiện khác nhau và không suy ra tần suất từ số câu chuyện trong cuộc phỏng vấn.
4. Người đọc có thể dùng con số đó để tính lợi ích hoặc ưu tiên như thể đã đo chính xác. Cần ghi rõ ai ước lượng, mốc dựa vào và phần chưa xác minh; muốn tính thời gian thực tế thì cần phép đo riêng phù hợp.
5. Hỏi cách họ đạt kết quả, nguồn đáng tin cậy, điều kiện phối hợp và dấu hiệu biết việc đã xong; sau đó mời một trường hợp khác trung tính. Hiểu điều đang hoạt động tốt giúp tránh phá bỏ giải pháp hiện tại chỉ vì nhóm muốn có vấn đề để giải.
6. Không. Mỗi cách thu thập và sử dụng có phạm vi riêng; xem không đồng nghĩa sao chép, lưu hay chia sẻ. Kịch bản phải nói rõ cách dùng, người truy cập và giới hạn đã thống nhất, đồng thời không thu dữ liệu không cần cho mục tiêu.

</details>

## Checklist nghiệm thu

- [ ] Quyết định sản phẩm cần hỗ trợ và giới hạn nghiên cứu được viết rõ, chưa ngầm chốt giải pháp.
- [ ] Có câu hỏi nghiên cứu, giả thuyết và ít nhất một loại dữ kiện có thể làm nhóm đổi ý.
- [ ] Tiêu chí tuyển dựa trên hành vi trực tiếp, có khoảng gợi nhớ và lý do chọn khoảng đó.
- [ ] Lời mở đầu nêu mục đích, quyền bỏ qua/dừng, cách dùng dữ liệu; ghi âm được xin phép riêng nếu có.
- [ ] Câu mở đầu neo vào một sự kiện; chuỗi hỏi bao phủ tác nhân, các bước, điểm quyết định và kết quả.
- [ ] Không còn câu gán sẵn cảm xúc, mức thiệt hại hoặc yêu cầu hứa sử dụng một tính năng tương lai.
- [ ] Có nhánh cho không nhớ, không có trải nghiệm trực tiếp và không muốn chia sẻ, không ép đoán câu trả lời.
- [ ] Có đường hỏi trải nghiệm thuận lợi và một trường hợp đối chiếu, không chỉ thu chuyện thất bại.
- [ ] Mẫu ghi chú tách lời kể, quan sát và diễn giải; mọi con số có nhãn đo được/ước lượng/chưa rõ.
- [ ] Quy tắc dữ liệu xác định phần cần thu, người được xem, thời hạn giữ và cách xử lý yêu cầu dừng; không yêu cầu định danh khách hàng không cần thiết.
- [ ] Kịch bản đã được đọc thử hoặc diễn tập để kiểm tra thời lượng và câu hỏi khó hiểu; dữ liệu diễn tập không trộn vào bằng chứng người dùng.
- [ ] Bản bàn giao giữ cả điều chưa biết và câu hỏi tiếp theo, không suy rộng tần suất, nguyên nhân hay cam kết tính năng từ một sự kiện.

## Kết luận

Một kịch bản phỏng vấn hành vi có giá trị khi giúp nhóm đi từ lời nhận xét chung đến sự kiện có bối cảnh, trình tự, quyết định và kết quả. Hãy chuẩn bị để nghe cả điều ủng hộ lẫn điều làm yếu giả thuyết, giữ riêng lời kể với quan sát và diễn giải, đồng thời thừa nhận điều chưa biết. Đó là nền tảng để nhóm sản phẩm chọn đúng câu hỏi tiếp theo trước khi đầu tư vào tính năng, lộ trình hoặc ra mắt.

## Tài liệu tham khảo

- [GOV.UK Service Manual — Using in-depth interviews](https://www.gov.uk/service-manual/user-research/using-in-depth-interviews)
  - Tra cứu cách xây discussion guide, sắp xếp chủ đề, đặt câu hỏi mở và theo sát câu chuyện hoặc ví dụ thực tế thay vì nhận xét chung.
- [GOV.UK Service Manual — Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research)
  - Tra cứu nội dung cần thông báo, phạm vi đồng ý, cách ghi nhận và quyền dừng/rút đồng ý. Khi áp dụng thực tế, đối chiếu thêm quy định và chính sách dữ liệu của tổ chức.
- [GOV.UK Service Manual — Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session)
  - Tra cứu cách tách điều nhìn thấy/nghe thấy khỏi diễn giải, nhóm bằng chứng và chuyển thành câu hỏi hoặc hành động nghiên cứu tiếp theo.
