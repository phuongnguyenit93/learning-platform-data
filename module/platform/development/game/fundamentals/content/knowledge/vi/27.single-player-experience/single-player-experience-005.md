# Kiểm soát nhịp độ bằng màn chơi, tài nguyên và AI

> **Trọng tâm bài học:** Kiểm soát nhịp chơi đơn bằng khối lượng hữu hạn, số việc đồng thời, nguồn lực theo đoạn và trợ giúp có ngân sách, thay vì dùng một timer để liên tục đẩy việc cho người chơi.
> **Nguyên tắc cốt lõi:** Tách kế hoạch khỏi trạng thái thực thi và kiểm chứng quyền bắt đầu, nghỉ, tiếp tục của người chơi bằng các bất biến tài nguyên, đồng hồ và danh tính sự kiện; mô hình đúng không tự chứng minh trải nghiệm hấp dẫn hay dễ tiếp cận.

## Mục tiêu học tập

1. Phân biệt nhịp dự kiến của nhà thiết kế với thời gian và cảm nhận thực tế của người chơi.
2. Chỉ ra ít nhất ba cách thay đổi nhịp bằng không gian màn chơi mà không tăng lượng nội dung bắt buộc.
3. Lập ngân sách nguồn lực theo từng đoạn, bao gồm phần đã giữ chỗ cho việc đang thực hiện.
4. Tách tổng khối lượng công việc, số việc đồng thời và tần suất trợ giúp của NPC thành các tham số riêng.
5. Thiết kế khoảng nghỉ không tự sinh thêm áp lực, cùng cổng bắt đầu và chuyển cảnh do người chơi kiểm soát.
6. Viết kiểm thử cho tạm dừng, sự kiện cũ, hoàn tất trùng, tải cảnh thất bại và bảo toàn tài nguyên.

## 1. Bối cảnh và kiến thức đầu vào

Một màn chơi có thể chứa toàn những thao tác đơn giản nhưng vẫn khiến người chơi luôn bị đuổi theo: vừa tưới xong một chậu thì ba yêu cầu mới xuất hiện, mở túi đồ vẫn làm đồng hồ chạy, chuyển phòng xong người trợ giúp đã tự nhận việc tiếp. Ngược lại, một khu vườn rất đẹp có thể mất nhịp nếu người chơi chỉ đi một quãng dài để đổi một con số mà không có quyết định nào đáng chú ý.

Vấn đề không nằm riêng ở số lượng chậu cây, lượng nước hay độ thông minh của NPC. Nhịp độ xuất hiện từ cách **không gian, nguồn lực, khối lượng công việc và cơ hội dừng** tác động lên nhau. Bài này xây dựng một lát cắt chơi đơn không bạo lực: người chơi chăm hai khu nhà kính, có người máy trợ giúp tùy chọn, nhìn thấy trước mỗi đợt việc và tự quyết định khi nào tiếp tục.

Đích đến không phải một bộ điều khiển bí mật luôn “giữ người chơi căng thẳng”. Ta muốn một chính sách có thể giải thích, có giới hạn, dễ thử lại và không biến lựa chọn hỗ trợ thành hình phạt. Mô hình số trong bài kiểm tra hợp đồng đó; nó không đo cảm xúc hay chứng minh một nhịp chơi hấp dẫn với mọi người.

Bạn nên biết vòng lặp cập nhật, trạng thái hữu hạn, mảng/hàng đợi và phép kiểm tra điều kiện. Phần JavaScript cần môi trường Node.js có `structuredClone` và private fields. Không cần cài engine hay gói ngoài để chạy mô hình. Khi tích hợp vào engine, bạn còn phải kiểm tra đầu vào, điều hướng, bố cục và cảnh thực tế; các bước đó không được thay thế bởi số lượng assertion.

## 2. Nhịp độ không phải một con số duy nhất

### 2.1. Tách ba lớp quan sát

| Lớp | Câu hỏi | Ví dụ trong nhà kính | Không được tự suy ra |
|---|---|---|---|
| Kế hoạch | Đoạn này muốn người chơi làm gì? | Hai chậu, tối đa một chậu đang mở, sau đó được nghỉ | Người chơi thực sự nhận ra mục tiêu |
| Hành vi hệ thống | Luật thực sự phát bao nhiêu việc, lúc nào? | Đã mở hai việc, không mở việc thứ ba trong REST | Người chơi cảm thấy vừa sức |
| Trải nghiệm quan sát | Người chơi thấy, hiểu và lựa chọn thế nào? | Họ dừng để đọc bảng, bỏ qua trợ giúp, chọn tiếp tục | Sự dừng lại luôn có nghĩa là chán |

Hai người hoàn tất cùng một đợt trong 20 giây có thể có trải nghiệm khác hẳn: một người thoải mái ngắm cây, người kia không đọc được nhãn nhỏ và phải đoán. Vì vậy, “thời gian hoàn tất giảm” không phải lúc nào cũng là cải tiến. Nếu mục tiêu là hiểu lựa chọn và làm chủ nhịp, hãy quan sát cả quyền dừng, sự rõ ràng của bước tiếp theo và việc thông tin cần thiết có đến đúng lúc hay không.

Các con số thời gian dùng trong bản thiết kế là **ước lượng phục vụ thử nghiệm**, không phải chuẩn tốc độ cho người chơi. Trong mã mẫu, tick chỉ là một bước mô phỏng; ta không quy đổi nó thành giây thực hay thời gian phản ứng của con người.

### 2.2. Một véc-tơ tải thay vì “độ căng 72%”

Có thể mô tả một đoạn bằng những đại lượng độc lập:

- Số yêu cầu chưa xử lý.
- Số lựa chọn đồng thời cần giữ trong đầu.
- Độ dài và độ rõ của đường đi.
- Lượng tài nguyên đã cam kết và khả năng sửa sai.
- Số tín hiệu mới phải giải mã.
- Việc có thể dừng mà không mất tiến trình hay không.

Đó là một bảng chẩn đoán, không phải cảm biến tâm lý. Không cộng tùy tiện một chậu cây với ba giây đi bộ thành một “điểm căng thẳng”. Nếu muốn dùng chỉ số tổng hợp trong dự án, bạn phải công bố thành phần, trọng số, miền áp dụng và cách đối chiếu với quan sát thực tế.

Một thay đổi nhỏ có thể tác động nhiều trục. Di chuyển trạm nước gần lối ra giảm đi bộ, nhưng nếu che khuất bảng đợt tiếp theo thì lại tăng gánh nặng thông tin. Cho NPC hoàn thành nhanh hơn giảm việc thủ công, nhưng nếu họ liên tục thay đổi mục tiêu trước mắt người chơi thì việc theo dõi có thể khó hơn.

### 2.3. Nhịp lên xuống không đồng nghĩa phải gây áp lực

Một chu kỳ có thể là:

**Định hướng → lựa chọn → thực hiện → xác nhận → nghỉ hoặc chuyển đoạn.**

Đoạn thực hiện không nhất thiết có thời hạn. Độ tập trung có thể đến từ việc chọn thứ tự tưới, phối hợp với trợ lý và nhận biết chậu đã hoàn tất. Khoảng nghỉ không nhất thiết là màn hình trắng: người chơi có thể nhìn thành quả, đọc chuyện ngắn, đổi lựa chọn hỗ trợ hoặc sắp lại mục tiêu.

Điều quan trọng là **hợp đồng của khoảng nghỉ**. Nếu nó được gọi là “nghỉ” nhưng nước vẫn hao, NPC vẫn sinh yêu cầu mới và cửa tiếp theo tự mở sau năm giây, người chơi chưa thực sự được quyền dừng.

## 3. Ba đòn bẩy: màn chơi, tài nguyên và AI

### 3.1. Màn chơi điều khiển thứ tự, tầm nhìn và khoảng cách

Không gian tạo nhịp trước cả khi viết một “director”:

- Một ngưỡng cửa giúp tách việc đọc bảng khỏi việc chọn chậu.
- Một đường vòng tùy chọn cho người muốn khám phá, nhưng không bắt người chơi quay lại để lấy thứ bắt buộc bị giấu.
- Một trạm nước tại điểm nghỉ cho phép chuẩn bị trước khi nhận việc.
- Một chỗ ngắm kết quả có thể tạo đối lập với khu thao tác dày đặc.
- Một lối ra dễ nhận biết giúp người chơi biết đợt đã xong thay vì tiếp tục tìm việc không tồn tại.

Đừng dùng đi bộ trống làm vật thay thế tự động cho khoảng nghỉ. Đi vòng khó hiểu, phải nhớ nhiều giao lộ hoặc phải nhấn giữ liên tục vẫn có thể là tải. Cần kiểm tra đường đi thật với camera, điểm tương tác và cách điều khiển của bản dựng.

Trong ví dụ, mỗi khu có bảng PREVIEW và điểm REST. Các chậu trong một đợt ở cùng vùng thao tác. Việc này là giả định không gian phải được nhóm thiết kế hiện thực hóa, **không phải điều mà mô hình mảng bên dưới chứng minh được**.

### 3.2. Tài nguyên tạo cam kết và dự báo

Một lượt tưới tiêu thụ một đơn vị nước. Người chơi nhìn thấy:

- Trong bình có bao nhiêu.
- Trong kho có bao nhiêu.
- Đợt tiếp theo cần tổng cộng bao nhiêu.
- Bao nhiêu nước trong bình đã giữ chỗ cho chậu đang mở.

Chỉ hiển thị “còn 3 nước” là chưa đủ nếu cả ba đã được cam kết. Ta dùng:

`available = water - reserved`

Ở đây mỗi việc đang mở giữ chỗ đúng một đơn vị, nên `reserved = active.length`. Nước chỉ được trừ thật khi việc hoàn tất được chấp nhận. Mô hình không cho hủy việc giữa chừng, vì vậy không cần chính sách hoàn trả cam kết. Nếu dự án có hủy, đổi loại cây hoặc nhiều giá tưới, phải thêm hợp đồng giải phóng/giữ nguyên phí; không thể chỉ xóa sprite.

### 3.3. AI điều khiển sự phân bố công việc, không sở hữu mục tiêu người chơi

Trợ lý có thể góp tối đa một số lượt cố định trong đợt. Ba tham số không được trộn lẫn:

| Tham số | Ý nghĩa | Tác động dự kiến |
|---|---|---|
| `quota` | Tổng số việc của đợt | Khối lượng cần hoàn tất |
| `maxActive` | Số việc được mở cùng lúc | Mức đồng thời và thông tin trước mắt |
| `helperMax` / `helperEvery` | Số lượt trợ giúp tối đa / khoảng tick giữa lượt | Ai làm việc và thời điểm hỗ trợ |

Tăng `maxActive` từ 1 lên 2 không tự tăng `quota`. Giảm khoảng trợ giúp từ 3 xuống 2 không cấp thêm lượt ngoài `helperMax`. Nếu hỗ trợ đang bật mà người chơi đứng yên, trợ lý chỉ làm phần được công bố, sau đó dừng; không “bù” bằng cách mở thêm chậu.

Trong mã, trợ lý là bộ chọn việc theo thứ tự và hoàn tất tức thời tại tick hợp lệ. Nó **không** chạy tìm đường, animation hoặc xác minh va chạm. Một trợ lý thật có thể bị chặn. Lúc đó, người chơi vẫn phải có khả năng làm cùng việc, hoặc có lựa chọn phục hồi rõ ràng; không treo đợt chỉ vì một đường đi NPC thất bại.

### 3.4. Giới hạn CPU là hợp đồng khác

Ngân sách `helperMax` ở đây là ngân sách **đóng góp gameplay**, không phải số microsecond CPU. Cũng không nên giảm tần suất mô phỏng của NPC rồi coi đó là “giảm áp lực” nếu hành vi trở nên giật hoặc phản hồi chậm bất ngờ.

Trong engine, hãy lập ngân sách tính đường/ra quyết định riêng, đo trên thiết bị đích và quy định độ cũ tối đa của quyết định. Director nhịp độ chỉ nên yêu cầu nhiệm vụ có giới hạn; adapter AI quyết định cách hoàn thành trong các điều kiện thực tế.

## 4. Thiết kế lát cắt nhà kính có thể giải thích

### 4.1. Dữ kiện và đơn vị

Người chơi cần chăm chín chậu trong hai khu. Mỗi chậu tốn một đơn vị nước, bất kể người chơi hay trợ lý hoàn tất. Bình chứa tối đa năm đơn vị. Kho là lượng nước có sẵn để rót, không phải tiền và không có mua bán.

| Khu | Đợt | Chậu bắt buộc | Mở đồng thời tối đa | Trợ lý tối đa | Khoảng trợ lý |
|---|---:|---:|---:|---:|---:|
| `seed-hall` | 0 | 2 | 1 | 1 | 2 tick |
| `seed-hall` | 1 | 2 | 2 | 0 | 2 tick, không dùng vì ngân sách 0 |
| `glass-house` | 0 | 3 | 2 | 1 | 3 tick |
| `glass-house` | 1 | 2 | 1 | 1 | 2 tick |

Kho nhận bốn đơn vị khi phiên bắt đầu ở khu đầu và thêm năm đơn vị **sau khi khu thứ hai được xác nhận đã gắn thành công**. Tổng cung chín bằng tổng phí bắt buộc chín. Không có hao hụt theo thời gian, phần thưởng ngẫu nhiên, vật phẩm bỏ lỡ hay nhiệm vụ phụ lấy nước.

Cấu hình cố ý giảm đồng thời ở đợt cuối, thay vì cứ tăng mọi tham số. Đây là quyết định thiết kế để tạo một đoạn kết đơn giản hơn về số việc trước mắt, không phải kết luận rằng người chơi sẽ tự nhiên thư giãn.

### 4.2. Chính sách người chơi nhìn thấy

Trước khi bắt đầu, bảng hiển thị số chậu, phí, giới hạn đồng thời và tùy chọn trợ lý. Người chơi có thể rót nước và thay chế độ trợ giúp ở PREVIEW hoặc REST. Không tự đổi chế độ trong WORK.

Khi hoàn tất đủ chậu:

1. Không tạo thêm việc.
2. Không tính “nợ việc” theo thời gian chờ.
3. Không hao nước.
4. Không tự bắt đầu đợt tiếp theo.
5. Nút Tiếp tục vẫn có thể chọn ngay; không bắt ngồi hết một đồng hồ “nghỉ”.

Bởi vậy, nghỉ là một **quyền trì hoãn bước kế tiếp**, không phải một cooldown áp lên người chơi. Nếu người chơi thích làm liên tục, họ có thể tiếp tục. Nếu họ đổi tùy chọn, đọc mô tả hay dừng lâu hơn, hệ thống không tăng bù khối lượng.

### 4.3. Vì sao dùng cả PREVIEW và REST?

PREVIEW nói về **cam kết sắp nhận**: còn cần chuẩn bị gì, có đủ nước chưa. REST nói về **kết quả đã xác nhận**: đợt vừa xong, hiện không còn việc đang chạy.

Hai trạng thái cùng cho rót nước nhưng không đồng nghĩa:

- Lệnh Bắt đầu chỉ có nghĩa ở PREVIEW.
- Lệnh Tiếp tục chỉ có nghĩa ở REST.
- Hoàn tất của chậu cũ không được áp vào PREVIEW mới.
- Một menu tạm dừng phủ bên trên không được vô tình biến REST thành WORK.

Nếu gộp chúng thành biến `idle = true`, những khác biệt này dễ bị đẩy vào các điều kiện rải rác.

### 4.4. Điều kiện đủ nước trước đợt

Mô hình yêu cầu trong bình có đủ phí cho **cả đợt**, không chỉ cho các chậu đang mở. Đó là chính sách chống đứt quãng giữa công việc của lát cắt này. Ví dụ, đợt ba chậu mở tối đa hai chậu vẫn cần ba nước trước khi bắt đầu.

Thiết kế khác hoàn toàn có thể cho lấy nước giữa đợt. Khi đó hãy xác nhận đường đến trạm luôn dùng được, việc đang chờ không hao nguồn lực và người chơi hiểu vì sao nên quay lại. Đừng bỏ chốt đủ cả đợt chỉ để mã chạy được rồi vô tình tạo một tình huống không còn cách hoàn tất.

Bộ kiểm tra kế hoạch còn xét lượng cung tích lũy tại cuối từng khu. Nước tương lai không thể cứu một khu chưa đủ để rời đi. Với chính sách kho được mang tiếp và không mất nước, đây là một điều kiện khả thi về số lượng; nó không kiểm tra đường đi hay độ dễ sử dụng của trạm nước.

## 5. Trạng thái, đồng hồ và sự kiện

### 5.1. Sơ đồ điều phối

```mermaid
flowchart TD
  A["PREVIEW: đọc kế hoạch và chuẩn bị"] --> B{"Bắt đầu và đủ nước?"}
  B -->|"Chưa đủ"| A
  B -->|"Đủ"| C["WORK: mở việc trong giới hạn"]
  C --> D{"Hoàn tất hợp lệ từ người chơi hoặc trợ lý?"}
  D -->|"Không / sự kiện cũ"| C
  D -->|"Có, còn việc"| C
  D -->|"Đủ quota"| E["REST: không sinh việc mới"]
  E --> F{"Người chơi chọn Tiếp tục"}
  F -->|"Còn đợt cùng khu"| A
  F -->|"Còn khu"| G["LOADING: chờ gắn cảnh đúng ticket"]
  F -->|"Hết khu"| H["COMPLETE"]
  G --> I{"Kết quả ticket hiện hành"}
  I -->|"Thành công"| A
  I -->|"Thất bại"| J["LOAD_FAILED: thử lại hoặc hủy"]
  J -->|"Thử lại"| G
  J -->|"Hủy"| E
  G -->|"Hủy"| E
```

Sơ đồ không có đường từ REST về WORK chỉ vì hết thời gian. Đó là chi tiết quan trọng hơn hình dạng đường cong nhịp độ.

### 5.2. Những trường không dùng thay cho nhau

| Trường | Sở hữu | Mục đích |
|---|---|---|
| `runId` | Lần chơi | Không nhận lệnh của một phiên khác |
| `epoch` | Ngữ cảnh điều khiển | Không nhận lệnh từ đợt hoặc chế độ tải cũ |
| `room`, `beat` | Tiến trình kế hoạch | Chọn cấu hình hiện hành |
| `ticket.serial` | Lần yêu cầu gắn cảnh | Loại kết quả tải của lần thử đã bị thay |
| `now` | Đồng hồ mô phỏng nguyên | Tính lịch trợ lý và độ dài nghỉ trong mô hình |
| `done` | Đợt hiện hành | Số việc đã hoàn tất trong đợt |
| `spent` | Toàn phiên | Tổng nước đã tiêu thụ |

`runId` và ticket là danh tính logic của chương trình mẫu, không xác thực người dùng hay ngăn một bên cố tình giả mạo. Mã chạy trong một tiến trình tin cậy và không phải giao thức mạng.

### 5.3. Bắt sự kiện cũ ngay ở biên

UI lấy `token()` khi gắn vào ngữ cảnh hiện hành. Một nút đã xếp hàng lệnh của đợt 0 phải giữ token đó; không lấy token mới vào lúc xử lý để “làm mới” lệnh cũ.

Khi chuyển sang đợt mới, `epoch` tăng. Lệnh cũ trả `STALE_CONTEXT` và không tiêu thụ nước. Trong cùng một đợt, task đã hoàn tất không còn trong danh sách active, nên callback trùng trả `NOT_ACTIVE`. Hai chốt giải quyết hai lỗi khác nhau:

- Sai thế hệ đợt: kiểm tra ngữ cảnh.
- Trùng hoàn tất của cùng việc trong đợt: kiểm tra vòng đời task.

Không dùng `done++` trong callback animation trước khi hệ thống chấp nhận. Hình tưới nước có thể lặp, bị bỏ qua hoặc kết thúc sau khi cảnh đổi; nó không tự tạo quyền hoàn tất gameplay.

### 5.4. Đồng hồ mô phỏng không phải đồng hồ hệ thống

`advance(n)` nhận số tick mô phỏng nguyên, không nhận số millisecond. Khi đang pause, tải cảnh hoặc hoàn tất, những tick được yêu cầu không tạo tiến trình. Không giữ chúng thành nợ để bù sau.

Trong engine, adapter phải có chính sách chuyển thời gian sang tick và hủy phần tích lũy thuộc thời gian pause. Không làm vòng lặp “bù hai phút nghỉ” sau khi mở menu. Đồng hồ tải/spinner có thể dùng thời gian không bị scale, nhưng không được tự biến thời gian đó thành tiến trình chăm cây.

Tài liệu Godot phân biệt đồng hồ hệ thống có thể bị điều chỉnh với các bộ đếm tick đơn điệu. Vì vậy, nếu đo độ dài thực của thao tác tải, dùng đồng hồ đơn điệu phù hợp và lưu rõ đơn vị; không trừ hai thời điểm lịch như thể chúng là đồng hồ gameplay. [Godot Time](https://docs.godotengine.org/en/stable/classes/class_time.html)

### 5.5. Một thứ tự cập nhật có thể tái hiện

Ví dụ cho lệnh người chơi tác động ngay tại `now` hiện hành; sau đó `advance` xử lý các tick trợ lý. Không có hai luồng cùng sửa state. Adapter thật cần tuần tự hóa các yêu cầu theo quy tắc đã chọn, chẳng hạn lệnh đã hợp lệ ở đầu tick trước, trợ lý sau.

Nếu người chơi và NPC cùng báo hoàn tất một chậu, chỉ lần đầu tìm thấy chậu trong active được chấp nhận. Lần còn lại không trừ nước lần hai. Quy tắc “ai trước” có thể thay đổi theo dự án, nhưng phải tái hiện được và không làm mất tổng công việc.

## 6. Giữ nhịp bằng các bất biến

### 6.1. Bảo toàn nguồn lực

Trong mọi trạng thái của ví dụ:

`water + pantry + spent = delivered`

Bốn trường đều là số đơn vị nước nguyên. Không có hao, thưởng hay tràn bị giấu. `refill` chỉ chuyển nước từ kho vào bình; hoàn tất chỉ chuyển một nước từ bình sang `spent`.

Nếu bạn thêm bốc hơi, đổ tràn hoặc nhiệm vụ thưởng, phải thêm hạng tương ứng vào phương trình và log lý do. Một bộ điều phối “cân bằng” nước bằng cách sửa lặng lẽ inventory làm cả thiết kế lẫn kiểm thử khó tin cậy.

### 6.2. Bảo toàn khối lượng đợt

Trong WORK:

`done + pending.length + active.length = quota`

Đây là ngân sách nội dung, không phụ thuộc người chơi chậm hay nhanh. Số việc đồng thời không vượt `maxActive`. Trợ lý không vượt `helperMax`. Vì vậy, một khoảng đứng yên không thể làm tổng chậu của đợt tăng mãi.

### 6.3. Nghỉ phải không có tồn dư công việc

Bất kỳ trạng thái nào ngoài WORK đều không giữ active hoặc pending. Trước khi bước vào REST, toàn bộ phí của đợt đã được quyết toán. `advance` trong REST chỉ tăng số tick nghỉ; không tiêu nước hay gọi trợ lý.

Một dự án muốn giữ animation trang trí ở REST có thể làm điều đó trong tầng trình bày, miễn nó không phát yêu cầu gameplay mới. Tắt âm thanh hay giảm chuyển động cũng không được bỏ sót trạng thái “đã xong” trên UI.

### 6.4. Tải thành công không đồng nghĩa đã gắn cảnh

Một yêu cầu nạp asset có thể thành công nhưng điểm xuất hiện, collider hoặc bảng PREVIEW chưa sẵn sàng. Ví dụ dùng `settleScene(ticket, true)` như tín hiệu **adapter đã xác nhận đủ điều kiện gắn và vận hành**. Nó không phải kết quả của `fetch` hay callback đọc file bất kỳ.

Nếu tải lỗi, vẫn giữ state khu cũ, không cấp năm nước của khu tương lai. Thử lại tạo ticket mới. Hủy tải quay về REST đã hoàn tất, không hoàn trả nước đã tiêu và không hoàn tất đợt lần hai. Cách gắn cảnh, hủy công việc nền và phục hồi camera thật nằm ngoài mô hình.

## 7. Sản phẩm mẫu: director có ngân sách và quyền nghỉ

### 7.1. Cách chạy và điều cần đọc trong kết quả

**Đầu vào của ca hoàn chỉnh:** PLAN ở mục 7.2 định nghĩa hai khu, bốn đợt, tổng chín chậu và chín nước; người chơi có bình cap năm. Chuỗi demo bắt đầu khi bình rỗng, thử Bắt đầu bị từ chối, rót nước, nhận một lượt trợ giúp, tự chọn rời REST, gặp một lần lỗi chuyển khu rồi thử lại.

**Sản phẩm bàn giao:** một chương trình Node.js tự chứa gồm cấu hình, Director, chuỗi demo và bộ assertion; đầu ra JSON mục 7.3 cùng bảng vết chạy mục 7.4 là hợp đồng đối chiếu, không phải ảnh chụp hay số đo người chơi. Chỉ chấp nhận COMPLETE khi thao tác Tiếp tục cuối đã được gửi; kết quả phải là spent = delivered = 9 và water = pantry = 0.

Bốn lựa chọn thiết kế giải thích đầu ra đó:

- Tạo quota một lần rồi giới hạn active để đổi mức đồng thời mà không lén tăng nội dung; phân tích ở mục 8.1.
- Kiểm nguồn cung theo từng khu và giữ chỗ cho việc active để không dựa vào nước tương lai hay tiêu một đơn vị hai lần; phân tích ở mục 8.2.
- REST không tự thoát: giữ quyền đi tiếp ngay hoặc chờ, thay vì ép một thời gian nghỉ; phân tích ở mục 8.3.
- Phân biệt token đợt và ticket tải cảnh: sự kiện cũ không được tự đổi nguồn lực hay công bố khu mới, kể cả khi khu đích trùng nhau; xem mục 5.2–5.3 và 6.4.

**Nhánh ngoại lệ bắt buộc:** thiếu nước không mở việc một phần; callback trùng không trừ nước lại; pause không tích nợ; tải thất bại hoặc ticket cũ không nhận cung của khu sau. Mỗi nhánh có assertion, nhưng mô hình chưa xác nhận đường đi, animation, camera hay việc người chơi nhận ra nút tiếp tục trong build.

Lưu **toàn bộ** khối JavaScript sau vào một file tạm do bạn chọn, chẳng hạn `pacing-demo.cjs`, rồi chạy `node pacing-demo.cjs`. Chương trình chỉ dùng thư viện chuẩn, không đọc/ghi save game, không tải dữ liệu mạng và không điều khiển thiết bị.

Các assertion bên trong kiểm tra số học, vòng đời và các vết chạy tổng hợp. Đếm assertion bao gồm kiểm tra bất biến sau thao tác, vì vậy số kiểm tra không phải số tình huống độc lập. Đây cũng không phải benchmark CPU.

Cấu hình là dữ liệu do tác giả sở hữu, nhỏ và không có tham chiếu vòng. `compile` kiểm tra những trường cần cho hợp đồng gameplay; nó không phải parser/schema an toàn cho cấu hình bất kỳ từ mạng. Việc xác thực cấu hình không tin cậy cần tầng riêng.

### 7.2. Chương trình đầy đủ

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function check(ok, message = "check") {
  checks += 1;
  assert.ok(ok, message);
}
function eq(actual, expected) {
  checks += 1;
  assert.deepEqual(actual, expected);
}
function integer(x, lo, hi, label) {
  if (!Number.isSafeInteger(x) || x < lo || x > hi) {
    throw new Error("INVALID_" + label);
  }
}
const copy = value => structuredClone(value);
function freeze(value) {
  if (value && typeof value === "object") {
    Object.freeze(value);
    for (const child of Object.values(value)) freeze(child);
  }
  return value;
}
function compile(raw) {
  const c = copy(raw);
  integer(c.waterCap, 1, 20, "WATER_CAP");
  if (!Array.isArray(c.rooms) || c.rooms.length < 1 ||
      c.rooms.length > 16) throw new Error("INVALID_ROOMS");
  const ids = new Set();
  let budget = 0;
  for (const room of c.rooms) {
    if (typeof room.id !== "string" || !/^[a-z-]{1,24}$/.test(room.id) ||
        ids.has(room.id)) throw new Error("INVALID_ROOM_ID");
    ids.add(room.id);
    integer(room.supply, 0, 100, "SUPPLY");
    if (!Array.isArray(room.beats) || room.beats.length < 1 ||
        room.beats.length > 8) throw new Error("INVALID_BEATS");
    budget += room.supply;
    for (const b of room.beats) {
      integer(b.quota, 1, c.waterCap, "QUOTA");
      integer(b.maxActive, 1, b.quota, "ACTIVE_CAP");
      integer(b.helperMax, 0, b.quota, "HELPER_MAX");
      integer(b.helperEvery, 1, 100, "HELPER_EVERY");
      budget -= b.quota;
    }
    if (budget < 0) throw new Error("PLAN_SUPPLY_AT_" + room.id);
  }
  return freeze(c);
}
const PLAN = {
  waterCap: 5,
  rooms: [
    { id: "seed-hall", supply: 4, beats: [
      { quota: 2, maxActive: 1, helperMax: 1, helperEvery: 2 },
      { quota: 2, maxActive: 2, helperMax: 0, helperEvery: 2 }
    ] },
    { id: "glass-house", supply: 5, beats: [
      { quota: 3, maxActive: 2, helperMax: 1, helperEvery: 3 },
      { quota: 2, maxActive: 1, helperMax: 1, helperEvery: 2 }
    ] }
  ]
};
class Director {
  #c;
  #s;
  constructor(raw, runId = "demo") {
    if (typeof runId !== "string" ||
        !/^[a-z0-9-]{1,24}$/.test(runId)) throw new Error("INVALID_RUN");
    this.#c = compile(raw);
    this.#s = {
      runId, epoch: 1, now: 0, phase: "PREVIEW", paused: false,
      room: 0, beat: 0, water: 0, pantry: this.#c.rooms[0].supply,
      delivered: this.#c.rooms[0].supply, spent: 0,
      pending: [], active: [], done: 0, helperOn: true,
      helperUsed: 0, nextHelper: null, restSince: null,
      ticketSerial: 0, ticket: null, log: []
    };
    this.#invariants();
  }
  #room() { return this.#c.rooms[this.#s.room]; }
  #beat() { return this.#room().beats[this.#s.beat]; }
  #note(kind) {
    const s = this.#s;
    s.log.push({ tick: s.now, kind, room: s.room, beat: s.beat });
    if (s.log.length > 16) s.log.shift();
  }
  #guard(token, phases) {
    const s = this.#s;
    if (!token || token.runId !== s.runId || token.epoch !== s.epoch)
      return "STALE_CONTEXT";
    if (s.paused) return "PAUSED";
    if (!phases.includes(s.phase)) return "WRONG_PHASE";
    return null;
  }
  #invariants() {
    const s = this.#s;
    check(s.water >= 0 && s.water <= this.#c.waterCap, "water capacity");
    check(s.pantry >= 0, "pantry nonnegative");
    eq(s.water + s.pantry + s.spent, s.delivered);
    check(s.active.length <= this.#beat().maxActive, "concurrency cap");
    check(s.helperUsed <= this.#beat().helperMax, "finite helper budget");
    check(s.water >= s.active.length, "one reserved water per active task");
    check(s.log.length <= 16, "bounded diagnostic log");
    if (s.phase === "WORK") {
      eq(s.done + s.pending.length + s.active.length, this.#beat().quota);
      const ids = [...s.pending, ...s.active];
      eq(new Set(ids).size, ids.length);
    } else {
      eq(s.pending.length + s.active.length, 0);
    }
  }
  snapshot() {
    const s = copy(this.#s);
    s.roomId = this.#room().id;
    s.plan = copy(this.#beat());
    s.reserved = s.active.length;
    s.available = s.water - s.reserved;
    s.restTicks = s.phase === "REST" ? s.now - s.restSince : null;
    return freeze(s);
  }
  token() {
    return freeze({ runId: this.#s.runId, epoch: this.#s.epoch });
  }
  pause(value) {
    if (typeof value !== "boolean") throw new Error("INVALID_PAUSE");
    this.#s.paused = value;
    return "OK";
  }
  refill(amount, token) {
    const err = this.#guard(token, ["PREVIEW", "REST"]);
    if (err) return err;
    integer(amount, 1, this.#c.waterCap, "REFILL");
    const s = this.#s;
    if (amount > s.pantry || s.water + amount > this.#c.waterCap)
      return "REFILL_NOT_AVAILABLE";
    s.water += amount;
    s.pantry -= amount;
    this.#note("refill");
    this.#invariants();
    return "OK";
  }
  setHelper(value, token) {
    const err = this.#guard(token, ["PREVIEW", "REST"]);
    if (err) return err;
    if (typeof value !== "boolean") throw new Error("INVALID_HELPER");
    this.#s.helperOn = value;
    this.#invariants();
    return "OK";
  }
  #admit() {
    const s = this.#s;
    while (s.pending.length && s.active.length < this.#beat().maxActive) {
      if (s.water - s.active.length < 1) throw new Error("RESERVATION_BUG");
      s.active.push(s.pending.shift());
    }
  }
  begin(token) {
    const err = this.#guard(token, ["PREVIEW"]);
    if (err) return err;
    const s = this.#s, b = this.#beat();
    if (s.water < b.quota) return "INSUFFICIENT_WATER";
    s.phase = "WORK";
    s.done = 0;
    s.helperUsed = 0;
    s.nextHelper = s.now + b.helperEvery;
    s.pending = Array.from({ length: b.quota },
      (_, i) => this.#room().id + ":" + s.beat + ":" + i);
    this.#admit();
    this.#note("begin");
    this.#invariants();
    return "OK";
  }
  #complete(id, actor) {
    const s = this.#s;
    const i = s.active.indexOf(id);
    if (i < 0) return "NOT_ACTIVE";
    s.active.splice(i, 1);
    s.water -= 1;
    s.spent += 1;
    s.done += 1;
    if (actor === "helper") s.helperUsed += 1;
    this.#note(actor + "-completed");
    this.#admit();
    if (s.done === this.#beat().quota) {
      s.phase = "REST";
      s.restSince = s.now;
      s.nextHelper = null;
      this.#note("rest");
    }
    this.#invariants();
    return "OK";
  }
  tend(id, token) {
    const err = this.#guard(token, ["WORK"]);
    if (err) return err;
    return this.#complete(id, "player");
  }
  advance(ticks) {
    integer(ticks, 0, 10000, "TICKS");
    const s = this.#s;
    if (s.now > Number.MAX_SAFE_INTEGER - ticks)
      throw new Error("CLOCK_OVERFLOW");
    for (let i = 0; i < ticks; i += 1) {
      if (s.paused || !["PREVIEW", "WORK", "REST"].includes(s.phase))
        continue;
      s.now += 1;
      const b = this.#beat();
      if (s.phase === "WORK" && s.helperOn &&
          s.helperUsed < b.helperMax && s.now >= s.nextHelper) {
        const id = s.active[0];
        if (id === undefined) throw new Error("MISSING_ACTIVE_TASK");
        this.#complete(id, "helper");
        if (s.phase === "WORK") s.nextHelper = s.now + b.helperEvery;
      }
    }
    this.#invariants();
  }
  #preview() {
    const s = this.#s;
    s.phase = "PREVIEW";
    s.epoch += 1;
    s.pending = []; s.active = [];
    s.done = 0; s.helperUsed = 0;
    s.nextHelper = null; s.restSince = null; s.ticket = null;
    this.#note("preview");
  }
  continue(token) {
    const err = this.#guard(token, ["REST"]);
    if (err) return err;
    const s = this.#s;
    if (s.beat + 1 < this.#room().beats.length) {
      s.beat += 1;
      this.#preview();
    } else if (s.room + 1 < this.#c.rooms.length) {
      this.#load();
    } else {
      s.phase = "COMPLETE";
      s.epoch += 1;
      this.#note("complete");
    }
    this.#invariants();
    return "OK";
  }
  #load() {
    const s = this.#s;
    s.phase = "LOADING";
    s.epoch += 1;
    s.ticket = { runId: s.runId, serial: ++s.ticketSerial,
      target: s.room + 1 };
    this.#note("loading");
  }
  settleScene(ticket, mounted) {
    const s = this.#s;
    if (!ticket || !s.ticket || s.phase !== "LOADING" ||
        ticket.runId !== s.ticket.runId ||
        ticket.serial !== s.ticket.serial ||
        ticket.target !== s.ticket.target) return "STALE_TICKET";
    if (s.paused) return "PAUSED";
    if (typeof mounted !== "boolean") throw new Error("INVALID_MOUNTED");
    if (!mounted) {
      s.phase = "LOAD_FAILED";
      this.#note("load-failed");
    } else {
      s.room = s.ticket.target;
      s.beat = 0;
      const supply = this.#room().supply;
      s.pantry += supply;
      s.delivered += supply;
      this.#preview();
    }
    this.#invariants();
    return "OK";
  }
  retryScene(token) {
    const err = this.#guard(token, ["LOAD_FAILED"]);
    if (err) return err;
    this.#load();
    this.#invariants();
    return "OK";
  }
  cancelScene(token) {
    const err = this.#guard(token, ["LOADING", "LOAD_FAILED"]);
    if (err) return err;
    const s = this.#s;
    s.phase = "REST";
    s.epoch += 1;
    s.ticket = null;
    s.restSince = s.now;
    this.#note("cancel-load");
    this.#invariants();
    return "OK";
  }
}
function manualBeat(d) {
  eq(d.begin(d.token()), "OK");
  while (d.snapshot().phase === "WORK") {
    eq(d.tend(d.snapshot().active[0], d.token()), "OK");
  }
}
function topUp(d, amount) { eq(d.refill(amount, d.token()), "OK"); }

// Trace: one helper contribution, player-owned rest, one scene failure.
const demo = new Director(PLAN, "garden");
eq(demo.begin(demo.token()), "INSUFFICIENT_WATER");
topUp(demo, 4);
eq(demo.begin(demo.token()), "OK");
demo.advance(2);
eq(demo.snapshot().helperUsed, 1);
eq(demo.snapshot().done, 1);
eq(demo.tend(demo.snapshot().active[0], demo.token()), "OK");
eq(demo.snapshot().phase, "REST");
demo.advance(20);
eq(demo.snapshot().restTicks, 20);
eq(demo.snapshot().spent, 2);
eq(demo.continue(demo.token()), "OK");
manualBeat(demo);
eq(demo.continue(demo.token()), "OK");
const oldTicket = demo.snapshot().ticket;
eq(demo.settleScene(oldTicket, false), "OK");
eq(demo.snapshot().pantry, 0);
eq(demo.retryScene(demo.token()), "OK");
eq(demo.settleScene(oldTicket, true), "STALE_TICKET");
eq(demo.settleScene(demo.snapshot().ticket, true), "OK");
topUp(demo, 5);
manualBeat(demo);
eq(demo.continue(demo.token()), "OK");
manualBeat(demo);
eq(demo.continue(demo.token()), "OK");
const final = demo.snapshot();
eq([final.phase, final.spent, final.water, final.pantry, final.delivered],
   ["COMPLETE", 9, 0, 0, 9]);

// Duplicate task, stale beat input, immutable snapshots.
const a = new Director(PLAN, "a");
topUp(a, 4);
eq(a.setHelper(false, a.token()), "OK");
eq(a.begin(a.token()), "OK");
const oldToken = a.token(), first = a.snapshot().active[0];
eq(a.tend(first, oldToken), "OK");
const beforeDuplicate = a.snapshot();
eq(a.tend(first, oldToken), "NOT_ACTIVE");
eq(a.snapshot(), beforeDuplicate);
eq(a.setHelper(true, oldToken), "WRONG_PHASE");
eq(a.refill(1, oldToken), "WRONG_PHASE");
a.advance(100);
eq(a.snapshot().done, 1);
eq(a.tend(a.snapshot().active[0], oldToken), "OK");
eq(a.continue(a.token()), "OK");
eq(a.tend(first, oldToken), "STALE_CONTEXT");
eq(a.snapshot().plan.maxActive, 2);
assert.throws(() => { a.snapshot().plan.quota = 20; }); checks += 1;

// Pause cannot consume helper ticks; long rest causes no work debt.
const p = new Director(PLAN, "p");
topUp(p, 4);
eq(p.begin(p.token()), "OK");
p.advance(1); p.pause(true);
const paused = p.snapshot();
p.advance(1000);
eq(p.snapshot(), paused);
eq(p.tend(p.snapshot().active[0], p.token()), "PAUSED");
p.pause(false); p.advance(1);
eq(p.snapshot().done, 1);
eq(p.tend(p.snapshot().active[0], p.token()), "OK");
const restSpent = p.snapshot().spent;
p.advance(1000);
eq(p.snapshot().spent, restSpent);
eq(p.snapshot().phase, "REST");

// All helper-on/off combinations complete manually with exact accounting.
for (let mask = 0; mask < 16; mask += 1) {
  const d = new Director(PLAN, "m" + mask);
  let beatOrdinal = 0;
  for (let room = 0; room < PLAN.rooms.length; room += 1) {
    topUp(d, room === 0 ? 4 : 5);
    for (let beat = 0; beat < PLAN.rooms[room].beats.length; beat += 1) {
      const helperOn = Boolean(mask & (1 << beatOrdinal++));
      eq(d.setHelper(helperOn, d.token()), "OK");
      eq(d.begin(d.token()), "OK");
      d.advance(5);
      let attempts = 0;
      while (d.snapshot().phase === "WORK") {
        eq(d.tend(d.snapshot().active[0], d.token()), "OK");
        check(++attempts <= 3);
      }
      d.advance(7);
      eq(d.continue(d.token()), "OK");
      if (d.snapshot().phase === "LOADING") {
        const ticket = d.snapshot().ticket;
        const old = d.snapshot();
        d.advance(100);
        eq(d.snapshot(), old);
        eq(d.settleScene(ticket, true), "OK");
        eq(d.settleScene(ticket, true), "STALE_TICKET");
      }
    }
  }
  const s = d.snapshot();
  eq([s.phase, s.spent, s.delivered], ["COMPLETE", 9, 9]);
  check(s.log.length <= 16);
}

// Tick partition equivalence, independent of caller grouping.
for (let n = 0; n <= 32; n += 1) {
  const x = new Director(PLAN, "same"), y = new Director(PLAN, "same");
  for (const d of [x, y]) { topUp(d, 4); eq(d.begin(d.token()), "OK"); }
  x.advance(n);
  for (let j = 0; j < n; j += 1) y.advance(1);
  eq(x.snapshot(), y.snapshot());
}

// Scene cancellation never delivers future-room supply.
const c = new Director(PLAN, "cancel");
topUp(c, 4); manualBeat(c); eq(c.continue(c.token()), "OK");
manualBeat(c); eq(c.continue(c.token()), "OK");
const cancelledTicket = c.snapshot().ticket;
eq(c.cancelScene(c.token()), "OK");
eq(c.settleScene(cancelledTicket, true), "STALE_TICKET");
eq(c.snapshot().delivered, 4);
eq(c.continue(c.token()), "OK");
eq(c.settleScene(c.snapshot().ticket, true), "OK");
eq(c.snapshot().delivered, 9);

// Invalid plans cannot silently enter play.
for (const mutate of [
  x => { x.waterCap = 0; },
  x => { x.rooms[0].supply = 3; },
  x => { x.rooms[0].beats[0].quota = 6; },
  x => { x.rooms[0].beats[0].helperEvery = 0; },
  x => { x.rooms[1].id = x.rooms[0].id; }
]) {
  const bad = copy(PLAN); mutate(bad);
  assert.throws(() => new Director(bad)); checks += 1;
}
assert.throws(() => a.advance(-1)); checks += 1;
assert.throws(() => a.advance(1.5)); checks += 1;
assert.throws(() => a.advance(10001)); checks += 1;

console.log(JSON.stringify({
  phase: final.phase, spent: final.spent, delivered: final.delivered,
  water: final.water, pantry: final.pantry,
  logEntries: final.log.length, checks
}, null, 2));

```

### 7.3. Đầu ra đã kiểm tra

```json
{
  "phase": "COMPLETE",
  "spent": 9,
  "delivered": 9,
  "water": 0,
  "pantry": 0,
  "logEntries": 16,
  "checks": 13063
}
```

Đầu ra này thuộc đúng cấu hình và bộ assertion trong khối mã, không phải dữ liệu của người chơi. `logEntries: 16` là kết quả của giới hạn bộ nhớ chẩn đoán, không có nghĩa toàn phiên chỉ xảy ra 16 sự kiện.

Trong demo, trợ lý góp một chậu của đợt đầu; người chơi hoàn tất các chậu còn lại. Bộ kiểm tra phía sau còn thử đủ 16 cách bật/tắt trợ lý cho bốn đợt. Mọi cách đó đều kết thúc với chín nước đã tiêu, nhưng số thao tác thủ công khác nhau.

### 7.4. Vết chạy mấu chốt

| Bước | Pha sau bước | Nước trong bình | Kho | Đã tiêu | Điều cần nhận ra |
|---|---|---:|---:|---:|---|
| Khởi tạo | PREVIEW | 0 | 4 | 0 | Có kế hoạch nhưng chưa đủ nước trong bình |
| Gọi Bắt đầu ngay | PREVIEW | 0 | 4 | 0 | Bị từ chối, không nhận việc một phần |
| Rót 4, bắt đầu đợt đầu | WORK | 4 | 0 | 0 | Một việc active, một pending |
| Tiến 2 tick | WORK | 3 | 0 | 1 | Trợ lý dùng đúng một lượt |
| Người chơi hoàn tất chậu còn lại | REST | 2 | 0 | 2 | Không tự mở đợt mới |
| Nghỉ 20 tick | REST | 2 | 0 | 2 | Không phát sinh nợ việc |
| Tiếp tục, làm hai chậu đợt 1 | REST | 0 | 0 | 4 | Ngân sách trợ lý đợt này bằng 0 |
| Yêu cầu chuyển khu rồi báo lỗi | LOAD_FAILED | 0 | 0 | 4 | Chưa cấp nguồn nước tương lai |
| Thử lại, callback cũ tới | LOADING | 0 | 0 | 4 | Ticket cũ bị loại |
| Ticket mới được xác nhận | PREVIEW | 0 | 5 | 4 | Chỉ lúc này khu mới được công bố |
| Rót 5, hoàn tất hai đợt | COMPLETE | 0 | 0 | 9 | Cung và phí khớp |

Thứ tự trên còn cho thấy một điều không nên đoán từ ảnh chụp cuối: năm nước ở khu hai được **đưa vào kho**, không tự xuất hiện trong bình. UI cần hiển thị lời nhắc rót nước, không để người chơi đoán vì sao Bắt đầu bị từ chối.

## 8. Đọc đúng những quyết định thiết kế trong chương trình

### 8.1. Vì sao công việc được tạo một lần lúc Bắt đầu?

Một cách dễ gây tải không kiểm soát là chạy một timer “mỗi hai giây tạo chậu mới”. Khi người chơi đọc bảng lâu hơn, hàng đợi tăng vô hạn; khi họ pause sai tầng, áp lực tích tụ ngoài màn hình.

Ở đây `pending` được tạo từ quota cố định một lần. `#admit` chỉ chuyển việc đã tồn tại sang active theo giới hạn đồng thời. Không có nguồn việc mới ngoài kế hoạch. Nhờ đó có thể hỏi rõ: “Đợt này gồm bao nhiêu việc?”, không chỉ “hiện đang thấy mấy việc?”.

Đổi lại, mô hình không cung cấp chế độ vô tận hay mô phỏng một khu vườn tự phát triển liên tục. Nếu muốn thêm chế độ đó, cần ngân sách hàng đợi, quy tắc từ chối/dồn/giảm việc, quyền tạm dừng và tiêu chí kết thúc riêng. Không gắn timer phát vô hạn vào chương trình hiện tại rồi giữ nguyên lời hứa REST.

### 8.2. Vì sao giữ chỗ trước nhưng trừ khi hoàn tất?

Giữ chỗ làm các chậu đang mở có khả năng được thanh toán. Trừ khi hoàn tất làm trạng thái nguồn lực gắn với kết quả đã được chấp nhận, không gắn với hiệu ứng chuẩn bị.

Trong một đợt quota 3 và cap 2:

- Lúc đầu có 3 nước, 2 active, 1 pending.
- Sau một hoàn tất, còn 2 nước; việc pending được mở, vẫn có 2 active.
- Sau hai hoàn tất nữa, còn 0 nước và không còn việc.

Đây không phải một hệ đặt chỗ tổng quát. Mỗi job chỉ có một phí cố định, không có hai loại tài nguyên, không hoàn tiền, không hủy và không tranh chấp mạng. Nếu thêm cơ chế đó, bất biến và đường lỗi phải đổi tương ứng.

### 8.3. Vì sao không tự khóa người chơi trong một khoảng nghỉ tối thiểu?

Nhà thiết kế có thể muốn một nhịp dịu, nhưng không nên đồng nhất nó với việc lấy mất điều khiển. Mẫu cho phép Tiếp tục ngay và cũng cho phép chờ vô hạn. Nhịp dự kiến nằm trong cách trình bày kết quả, lựa chọn tiếp theo và bố cục, không phải một khoảng đếm lùi bắt buộc.

Nếu có một đoạn cần đợi vì hệ thống thật sự chưa sẵn sàng, hãy gọi đúng tên là đang chuẩn bị/tải, nêu trạng thái và cho hủy nếu có thể. Không dùng một lý do kỹ thuật như thể đó là bằng chứng người chơi “đang cần nghỉ”.

### 8.4. Vì sao trợ lý không được đổi mode giữa WORK?

Đây là một lựa chọn giúp ví dụ nhỏ có kế hoạch ổn định: bảng đã công bố một tập quy tắc trước khi bắt đầu. Người chơi đổi lựa chọn trước đợt kế tiếp.

Dự án thực tế có thể cho bật hỗ trợ tức thời, đặc biệt khi người chơi đang gặp rào cản. Khi thiết kế như vậy, cần xác định:

- Lượt trợ giúp đã dùng có giữ nguyên không?
- Việc NPC đang nhận được hủy hay tiếp tục?
- Lịch kế tiếp tính từ thời điểm đổi hay theo lịch cũ?
- Có phát lại hiệu ứng vừa bỏ qua không?
- Việc đổi có làm mất chi phí đã giữ chỗ hay không?

Không có lý do kỹ thuật bắt buộc phải khóa lựa chọn đến hết cả màn. Ranh giới trong mẫu là ranh giới của bài thực hành, không phải khuyến nghị hạn chế quyền truy cập cài đặt.

### 8.5. Vì sao không có công thức tự tăng áp lực theo thành tích?

Bài kiểm soát nhịp bằng kế hoạch hữu hạn và lựa chọn công khai. Nó không suy mức mệt, sự khéo léo hay nhu cầu hỗ trợ từ một lỗi nhập liệu. Không có cơ chế âm thầm làm khó hơn khi người chơi dùng trợ lý.

Nếu dự án thêm thích nghi, hãy tách nó thành chính sách có thể giải thích và kiểm chứng, giữ các tùy chọn trợ năng độc lập, cho người chơi biết điều gì sẽ đổi và không đánh đồng tốc độ đọc với kỹ năng. Kết quả từ một mô hình số không đủ để xác nhận thích nghi đó công bằng.

## 9. Từ mô hình số tới engine

### 9.1. Chia quyền sở hữu trước khi nối signal

| Thành phần | Sở hữu | Không được tự sửa |
|---|---|---|
| Kế hoạch nội dung | Quota, giới hạn, nguồn cung, đoạn chuyển | State của một phiên đang chơi |
| Director runtime | Pha, ngân sách, danh tính task/ticket | Pose/đường đi cụ thể của NPC |
| Hệ công việc | Việc nào đã hoàn tất hợp lệ | Tổng quota hoặc nguồn nước tương lai |
| Adapter trợ lý | Di chuyển và thao tác dự kiến | Tự trừ nước chỉ vì đến vị trí |
| UI | Hiển thị snapshot, phát ý định có token | Tăng done hoặc cấp lại cung |
| Adapter cảnh | Tạo/gắn/xác nhận cảnh và hủy công việc nền | Chấp nhận kết quả của ticket cũ |
| Tầng đo | Vết sự kiện được đồng ý thu thập | Thay luật để “làm đẹp” số đo |

Godot Resources thích hợp làm container dữ liệu cấu hình. Chúng có thể được chia sẻ khi tải; vì vậy đừng đặt `water`, `done` hay danh sách task của một lần chơi vào resource dùng chung mà không chủ động tách state. Kế hoạch được đóng băng trong ví dụ nhằm làm khác biệt này rõ ràng. [Godot Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html)

Không cần dùng chính class JavaScript trong engine. Có thể viết lại bằng ngôn ngữ của dự án, nhưng phải giữ các đầu vào/đầu ra và bất biến rồi chạy lại fixture. Việc có cùng tên enum không đảm bảo hai bản triển khai có cùng thứ tự xử lý.

### 9.2. Tạm dừng không tự vô hiệu mọi callback

Trong Godot, `SceneTree.paused` và process mode điều khiển việc nhiều node tiếp tục hay dừng; signal vẫn có thể gọi hàm đã kết nối trên một node không xử lý thường xuyên. Vì vậy, ngoài cấu hình pause của cây cảnh, handler gameplay vẫn phải kiểm tra trạng thái/ngữ cảnh trước khi tiêu nguồn lực. [Godot Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html)

Đừng suy “đã dừng _process nên không thể có hoàn tất cũ”. Tải nền, UI, callback animation hoặc hàng đợi có thể có vòng đời khác. Token và phase guard vẫn cần thiết.

Nếu màn tùy chọn phải dùng được trong lúc pause, nó cần process mode phù hợp và quyền nhập liệu riêng. Đóng menu phải phục hồi focus/đầu vào rõ ràng; không phát lại nút Tiếp tục vốn đã được nhấn để đóng menu.

### 9.3. Một Timer không phải toàn bộ hợp đồng thời gian

Godot Timer có chế độ chịu hoặc bỏ qua time scale và lựa chọn xử lý theo physics/idle. Cấu hình timer trợ lý phải phù hợp đồng hồ bạn chọn; timer UI không nên tự làm tiến trình công việc. [Godot Timer](https://docs.godotengine.org/en/stable/classes/class_timer.html)

Trong bản dựng, hãy thử cùng một chuỗi input với FPS hiển thị khác nhau và có pause giữa lịch trợ lý. Tiêu chí không chỉ là “timer đã timeout”, mà là số lượt được chấp nhận, nước tiêu và pha cuối khớp. Nếu thay tick bằng giây dấu phẩy động, còn phải quy định cách xử lý biên thời gian và sai số; đừng sao chép phép so sánh nguyên rồi giả định không đổi.

### 9.4. Trợ lý tới chậu chưa phải chậu đã được tưới

NavigationAgent2D cung cấp thông tin điều hướng, cần dữ liệu navigation và có các yêu cầu cập nhật riêng. Nó không thay việc điều khiển actor, xác nhận thao tác hay ghi nguồn lực của game. Đọc tài liệu theo đúng phiên bản vì lớp được đánh dấu có thể thay đổi. [Godot NavigationAgent2D](https://docs.godotengine.org/en/stable/classes/class_navigationagent2d.html)

Adapter nên phân biệt ít nhất:

1. Đã nhận task.
2. Đang đi tới.
3. Đã tới vị trí thao tác theo điều kiện game.
4. Đã xác nhận thao tác.
5. Bị hủy hoặc không thể thực hiện.

Chỉ bước phù hợp với hợp đồng gameplay mới yêu cầu commit. Nếu task bị người chơi hoàn tất trước, hủy animation/đường đi dư của trợ lý. Nếu NPC không thể tới, đưa việc lại cho người chơi hoặc cho một lựa chọn phục hồi minh bạch; không xóa chậu để làm số đếm “đẹp”.

Mẫu chỉ giả lập bước commit theo lịch; nó chưa kiểm tra bất kỳ bước điều hướng nào ở trên.

### 9.5. Chuyển cảnh theo một điểm công bố

SceneTree có các API chuyển cảnh và tín hiệu `scene_changed` khi cảnh mới đã được thêm và khởi tạo. Đây là một điểm hữu ích để adapter bắt đầu kiểm tra điều kiện readiness, không phải sự đảm bảo toàn bộ logic tùy chỉnh của game đã đạt yêu cầu. [Godot SceneTree](https://docs.godotengine.org/en/stable/classes/class_scenetree.html)

Một quy trình thực tế có thể là: nhận ticket → tải tài nguyên → tạo cảnh tạm → xác nhận node/bảng/trạm/vị trí xuất hiện → công bố → gửi kết quả với đúng ticket. Cần xác định khả năng hủy ở từng bước. Nếu đã thay thế cảnh mà không thể quay lại nguyên trạng, hãy dùng màn phục hồi/điểm vào an toàn đã thiết kế, thay vì hứa “Hủy” giống mô hình.

Không trao nước của phòng mới trong cả `ready` lẫn `scene_changed`. Một đường commit có danh tính là cách tránh nhân đôi nguồn cung khi nhiều tín hiệu cùng tới.

### 9.6. Hỗ trợ là chiều độc lập

Điều chỉnh số việc đồng thời, tốc độ trợ lý hoặc việc có thời hạn là các lựa chọn khác nhau. Các preset có thể tiện, nhưng nên nói rõ chúng đổi gì và cho phép điều chỉnh thích hợp với game. Hướng dẫn Xbox xem độ khó là nhiều chiều và khuyến khích lựa chọn hỗ trợ có thể dùng được, không gắn nhãn hạ thấp người chơi. [Xbox Accessibility Guideline 108](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options)

Mẫu không chạy đánh giá khả năng tiếp cận. Một checkbox “trợ lý” không thay cho kiểm tra đọc chữ, nhập liệu thay thế, tín hiệu ngoài màu hay thử với người có nhu cầu khác nhau. Cũng không nên dùng mode trợ lý làm điều kiện tước phần thưởng vốn không liên quan.

## 10. Kiểm tra nhịp trong một bản dựng thật

### 10.1. Ma trận kiểm tra tối thiểu

| Trường hợp | Điều cần quan sát trực tiếp | Điều kiện kỹ thuật đối chiếu |
|---|---|---|
| Người chơi đọc PREVIEW lâu | Không bị thúc bằng việc mới; biết phí/tiếp theo | Không sinh task trước BEGIN |
| Mở tùy chọn giữa WORK | Các kênh hiển thị giải thích đang pause | Không tiến lịch trợ lý, không tiêu nước do callback cũ |
| Nghỉ lâu sau đợt | Có quyền tiếp tục hoặc dừng; không bị mất trạng thái | Active/pending rỗng, nguồn lực không đổi |
| Bật/tắt hỗ trợ trước đợt | Thay đổi có mô tả, không che chi phí | Quota/cung giữ như hợp đồng |
| Trợ lý bị vật cản chặn | Có cách hoàn tất hoặc phục hồi dễ nhận ra | Không treo không giới hạn, không xóa nguồn lực |
| Tải cảnh lỗi hoặc chậm | Có trạng thái/lựa chọn thật, không progress giả | Không commit cảnh/cung bằng ticket cũ |
| Tắt tiếng/giảm chuyển động | Vẫn nhận biết hoàn tất và nút tiếp tục | Snapshot đúng dù hiệu ứng bị bỏ |
| Quay lại từ pause/đổi thiết bị | Không tự bấm tiếp hoặc tưới chậu khác | Đầu vào cũ bị vô hiệu, cần lần nhấn hợp lệ |

Các hàng là đề xuất kiểm tra, không phải việc đã được thực hiện trong bài.

### 10.2. Thu thập bằng chứng có câu hỏi cụ thể

Trước thử chơi, chọn một câu hỏi như: “Người chơi có nhận ra sau khi xong đợt họ được quyền chờ không?”. Quan sát sự lựa chọn, yêu cầu giải thích của họ nếu đồng ý, và ghi sự cố kỹ thuật riêng. Không đánh giá “không thích nghỉ” từ việc họ bấm tiếp ngay.

Dữ kiện hữu ích có thể gồm:

- Pha và phiên bản kế hoạch tại mỗi sự kiện.
- Số việc khi vào/ra WORK.
- Tổng nước rót/tiêu và nguồn cung đã commit.
- Khoảng thời gian REST có cơ hội tương tác thật.
- Lần nhập bị loại vì sai ngữ cảnh.
- Lần tải cảnh lỗi, thử lại hoặc hủy.
- Cài đặt hỗ trợ có liên quan và thiết bị đầu vào trong phạm vi cần thiết.

Không cần danh tính thật, dữ liệu nhạy cảm hay suy đoán trạng thái sức khỏe để kiểm tra bất biến nhịp. Việc thử với con người phải có đồng ý phù hợp, quyền dừng và chính sách lưu dữ liệu rõ ràng.

### 10.3. Giữ mẫu số đúng

Nếu muốn báo “70% phiên tự chọn nghỉ”, trước hết định nghĩa:

- Phiên nào thực sự tới được REST?
- “Nghỉ” có nghĩa là chờ hơn ngưỡng thiết kế, mở menu, hay tự báo muốn dừng?
- Thời gian tải hoặc lỗi nhập có bị nhầm thành nghỉ không?
- Có tính phiên người chơi rút lui hay chưa tới đợt không?

Báo số lượng và những loại kết quả riêng. Log 16 sự kiện trong ví dụ chỉ hỗ trợ chẩn đoán ngắn hạn, không đủ tính tỷ lệ toàn phiên nếu sự kiện cũ đã bị loại. Không lấy ảnh chụp cuối rồi dựng ngược lịch sử người chơi.

### 10.4. Thay một giả thuyết có thể kiểm tra

Ví dụ giả thuyết: “Giữ quota 3 nhưng mở tối đa 1 thay vì 2 việc sẽ làm bước kế tiếp dễ nhận ra hơn trong khu hai”. Giữ cung, vị trí trạm, nội dung bảng, trợ giúp và nhiệm vụ tương đương; so sánh cách người chơi nhận ra/đổi việc theo một kế hoạch thử phù hợp.

Đừng đồng thời giảm quota, tăng nước, tăng tốc NPC, rút ngắn đường và thay font rồi quy mọi thay đổi cho cap. Kiểm tra số trước để tránh lỗi, sau đó thử trong bản dựng. Một kết quả tốt trong mẫu tổng hợp không chứng minh hiệu quả với người chơi hay mọi thiết bị.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân khả dĩ | Hướng kiểm tra và sửa cụ thể |
|---|---|---|
| Đang đọc bảng mà việc cứ tăng | Timer phát việc độc lập với pha | Chỉ tạo quota lúc BEGIN; log nguồn tạo task; chặn mọi phát việc ở PREVIEW/REST |
| Chỉ hai chậu hiện ra nhưng đợt không kết thúc | Có pending bị giấu hoặc callback mất | Hiển thị số còn lại; kiểm tra done + pending + active; đừng chỉ đếm node đang thấy |
| Còn nước nhưng không dùng được | UI không phân biệt đã giữ chỗ | Hiển thị water/reserved/available theo đúng nghĩa; không trừ phí ở hai tầng |
| NPC và người chơi cùng tưới, mất hai nước | Hai callback đều ghi inventory | Commit qua task identity; callback sau bị từ chối và không đổi state |
| Trợ lý bật lâu làm toàn bộ màn tự hoàn tất | Thiếu ngân sách theo đợt | Chặn bằng helperMax, không chỉ cooldown; phân biệt thay người làm với tăng quota |
| Hết pause, trợ lý làm liền hàng loạt | Tích nợ thời gian lúc pause | Ngừng đồng hồ mô phỏng và bỏ phần tích lũy pause; kiểm thử không catch-up |
| Nghỉ lâu thì đợt sau khó hơn mà không báo | Thời gian nghỉ đi vào luật thích nghi bí mật | Tách quyền nghỉ khỏi điều chỉnh tải; công khai chính sách và tránh trừng phạt hỗ trợ |
| Hủy tải nhưng vẫn nhận nước phòng sau | Kết quả bất đồng bộ không còn chủ sở hữu | Kiểm ticket và phase trước commit; hủy làm mất hiệu lực ticket cũ |
| Load lại cùng phòng cấp thêm cung | Supply gắn với nhiều signal ready | Cấp tại một điểm commit với danh tính duy nhất; thử callback lặp |
| Bật trợ lý không cứu được NPC mắc kẹt | Đồng nhất nhận task với hoàn tất | Theo dõi lifecycle/timeout thực có giới hạn; cho người chơi làm thay hoặc phục hồi rõ ràng |
| Kho đủ tổng màn nhưng kẹt ở phòng đầu | Dùng cung tương lai để bù thiếu cục bộ | Kiểm tra cung tích lũy theo mốc chuyển; thêm nguồn hợp lệ trước điểm thiếu |
| Chín chậu đã xong nhưng chưa thấy COMPLETE | Chưa có bước xác nhận tiếp tục cuối | Phân biệt xong việc với rời màn; UI phải nói rõ bước cuối, không tự đoán |
| Tăng FPS làm nhịp nhanh hơn | Đếm frame hiển thị thay vì thời gian/tick | Dùng đồng hồ đúng miền và kiểm cùng input ở nhiều cấu hình render |
| Mode hỗ trợ sửa cả điểm thưởng ngoài dự kiến | Preset trộn hỗ trợ với luật tiến trình | Tách chiều cấu hình; mô tả và thử invariant của phần không được phép đổi |
| “Nghỉ trung bình” tăng đột biến sau bản cập nhật | Loading/lỗi UI bị gộp vào REST | Chốt ready/exposure, tách kỹ thuật/censored khỏi thời gian lựa chọn thật |
| Kiểm thử logic xanh nhưng người chơi không hiểu | Mô hình không chứa font, camera, diễn giải | Thử trong build với tác vụ thật; ghi giới hạn chứng cứ thay vì tăng assertion để thay thế |

Không phải mọi lỗi đều cần thêm trạng thái. Trước tiên hỏi ai sở hữu sự thật, sự kiện nào tạo quyền thay đổi và tín hiệu nào đang bị hiểu sai.

## Bài thực hành

Mỗi bài dưới đây độc lập, bắt đầu từ cấu hình PLAN và class Director nguyên bản. Không nối state của bài trước sang bài sau. Các helper `topUp` và `manualBeat` có sẵn trong chương trình; nếu chỉ lấy class, hãy giữ chúng khi chạy bài tập.

### Bài 1 — Đọc ngân sách thay vì đoán từ số chậu

Tạo `d = new Director(PLAN, "ex1")`. Rót 4 nước, bắt đầu, gọi `advance(2)` nhưng chưa cho người chơi tưới. Tính water, pantry, spent, done, active, pending, reserved, available.

Sau đó người chơi hoàn tất chậu active còn lại. Chờ 50 tick. Hãy dự đoán pha, lượng nước, số việc và giải thích vì sao chờ lâu không làm đợt hai bắt đầu.

**Sản phẩm:** hai hàng snapshot số và một assertion rằng spent không đổi trong lúc REST.

### Bài 2 — Phân biệt hoàn tất trùng với ngữ cảnh cũ

Tạo phiên mới, rót 4, tắt trợ lý trong PREVIEW rồi bắt đầu. Giữ token và ID active đầu tiên. Người chơi hoàn tất ID đó; gọi lại cùng ID ngay khi đợt vẫn còn một chậu.

Hoàn tất chậu còn lại, chọn Tiếp tục. Gửi ID đầu tiên với token cũ lần nữa. Nêu hai mã trả về khác nhau và tổng phí đã tiêu. Thử sửa `snapshot().plan.quota` và giải thích vì sao hành động đó không đổi runtime.

**Sản phẩm:** kiểm tra không có lần trừ nước thứ ba; kiểm tra `STALE_CONTEXT` sau khi đổi đợt.

### Bài 3 — Trợ lý đổi người làm, không đổi nền kinh tế

Chạy cả bốn đợt. Trong mỗi đợt bật trợ lý, bắt đầu, chờ 100 tick, rồi hoàn tất thủ công các chậu còn lại. Chọn Tiếp tục và xác nhận cảnh mới khi cần; rót 4 ở khu đầu, 5 ở khu sau.

Đếm số lượt trợ lý và số lượt thủ công. Làm lại với trợ lý luôn tắt. So sánh tổng quota, cung đã nhận (trường delivered) và spent; không kết luận về cảm giác hay thời gian thực.

**Sản phẩm:** hai hàng tổng hợp và một câu giải thích tại sao số thao tác thủ công ít hơn không chứng minh mọi người thấy dễ hiểu hơn.

### Bài 4 — Không trả nợ công việc sau pause

Tạo phiên mới, rót 4, bắt đầu, tiến 1 tick rồi pause. Yêu cầu tiến thêm 500 tick, thử tưới trong pause, sau đó resume và tiến 1 tick.

Dự đoán now, done và mã trả về của lần tưới lúc pause. Hoàn tất chậu còn lại rồi đợi 500 tick ở REST. Hãy chứng minh không có chậu mới, nước không giảm và không có “500 tick trợ lý” được phát bù.

**Sản phẩm:** snapshot khi đã pause, trước và sau yêu cầu advance(500), phải bằng nhau; thêm ít nhất ba assertion cho REST.

### Bài 5 — Thử lại cảnh mà không nhân đôi nguồn cung

Tạo phiên mới, rót 4, làm thủ công hết hai đợt khu đầu, rồi Tiếp tục để nhận ticket `t1`. Báo `settleScene(t1, false)`. Chọn thử lại để nhận `t2`. Gửi thành công cho `t1` rồi cho `t2`, cuối cùng gửi thành công cho `t2` lần nữa.

Ghi pha và delivered sau từng kết quả. Với nhánh độc lập khác, thay vì thử lại hãy Hủy tải, sau đó gửi thành công cho ticket đã hủy. Có cấp thêm nước không?

**Sản phẩm:** mã từ chối của các kết quả cũ và tổng cung đúng một lần.

### Bài 6 — Một thay đổi kế hoạch kéo theo nghĩa vụ gì?

Tạo bản sao PLAN, tăng quota đợt đầu khu một từ 2 lên 3, giữ maxActive = 1 và helperMax = 1. Không đổi các trường khác. Constructor có chấp nhận không? Vì sao tổng cung toàn tuyến trông chỉ thiếu một đơn vị lại cần chỉ rõ mốc khu đầu?

Sửa supply khu đầu thành 5. Chạy cả tuyến với tất cả thao tác thủ công. Đầu ra nguồn lực cuối là gì? Việc “kiểm thử số đã xong” còn thiếu những bước gì trước khi nói nhịp mới tốt hơn?

**Sản phẩm:** một test từ chối, một test bản sửa có thể hoàn tất, và ba kiểm tra trong bản dựng thật.

<details>
<summary>Đáp án gợi ý và giải thích</summary>

**Bài 1.** Sau hai tick: water = 3, pantry = 0, spent = 1, done = 1, active = 1, pending = 0, reserved = 1, available = 2. Trợ lý đã dùng một lượt, không còn ngân sách trợ giúp ở đợt này. Sau người chơi hoàn tất: REST, water = 2, spent = 2, active = pending = 0. Chờ 50 tick chỉ làm restTicks tăng 50; không có cạnh chuyển theo thời gian từ REST sang WORK. Cần lệnh Tiếp tục và một lần Bắt đầu riêng ở PREVIEW kế tiếp.

**Bài 2.** Lần lặp ID ngay trong WORK trả NOT_ACTIVE, vì việc đầu đã bị gỡ; một việc thứ hai vẫn đang mở. Sau hoàn tất cả đợt và Tiếp tục, epoch đổi nên lệnh mang token cũ trả STALE_CONTEXT trước khi xét ID. spent = 2. Trong chế độ strict của chương trình, sửa snapshot đã freeze ném lỗi; dù bỏ strict thì không được dựa vào sửa bản sao để điều khiển state. Muốn đổi kế hoạch phải đi qua một hợp đồng cấu hình khác, không sửa DTO hiển thị.

**Bài 3.** Trợ lý tối đa từng đợt là 1, 0, 1, 1: tổng 3. Chờ 100 tick đủ cho từng đóng góp được phép trong mô hình, nhưng không sinh thêm đóng góp. Người chơi làm 9 − 3 = 6 chậu. Khi luôn tắt, người chơi làm 9, trợ lý 0. Cả hai trường hợp quota tổng = 9, delivered = spent = 9, water = pantry = 0 lúc COMPLETE. Phân bố ai làm và tín hiệu chuyển trạng thái có thể ảnh hưởng khả năng theo dõi; cần thử thực chứ không suy từ tổng thao tác.

**Bài 4.** Tại pause, now = 1 và done = 0. advance(500) không đổi snapshot; tend trả PAUSED, không tiêu nước. Sau resume + một tick, now = 2, trợ lý hoàn tất đúng một chậu: done = 1, water = 3. Người chơi làm chậu còn lại rồi REST: water = 2, spent = 2. Đợi 500 tick giữ REST, không có active/pending, spent = 2 và helperUsed vẫn bằng 1. Đây là mô phỏng tick, chưa kiểm cách adapter biến thời gian thật thành tick.

**Bài 5.** Trước đổi khu: delivered = spent = 4. t1 thất bại đưa tới LOAD_FAILED, delivered vẫn 4. Retry tạo t2 và LOADING. Thành công t1 trả STALE_TICKET, giữ 4. Thành công t2 đưa tới PREVIEW của glass-house, delivered = 9 và pantry = 5. Lặp t2 trả STALE_TICKET, không cộng thêm. Ở nhánh Hủy độc lập, ticket bị mất hiệu lực và delivered giữ 4; trở về REST không cấp phần cung tương lai. Hủy không hoàn lại bốn nước đã tưới hợp lệ.

**Bài 6.** Khu đầu cần 3 + 2 = 5 nhưng chỉ nhận 4, nên compile ném PLAN_SUPPLY_AT_seed-hall. Không được dùng năm nước của khu hai để hợp thức hóa đường vào khu hai chưa thể tới. Supply khu đầu = 5 sửa cân bằng tiền tố; quota tổng mới 10, delivered = spent = 10, water = pantry = 0. Bình cap 5 vẫn đủ cho từng đợt. Cần rót 5 ở mỗi khu trong bản chạy đã sửa. Trước khi khen nhịp mới, hãy kiểm: bảng có công bố đúng ba chậu/phí/trợ lý; chậu thứ ba có ở vị trí thao tác dễ hiểu và reachable; người chơi thực có hiểu/trải nghiệm đoạn dài hơn theo kế hoạch quan sát có đồng ý. Kiểm camera, input và hỗ trợ vẫn cần dù mô hình số không lỗi.

</details>

## Câu hỏi tự kiểm tra

1. Hai đợt cùng quota nhưng khác maxActive có thể khác nhịp ở điểm nào?
2. Vì sao “water còn 3” và “available còn 3” không phải cùng thông tin?
3. Một trợ lý không tìm được đường có nên báo hoàn tất để director khỏi treo không?
4. REST không có đồng hồ tự thoát giúp giữ lời hứa gì? Nó có chứng minh người chơi đã nghỉ không?
5. Vì sao callback cảnh cần ticket riêng ngoài chỉ số khu đích?
6. Tại sao nguồn lực tương lai không được dùng để chứng minh khu hiện hành có thể rời đi?
7. Đếm assertion, đếm tick và đo thời gian thực khác nhau như thế nào?
8. Nếu thêm chế độ thích nghi, những lựa chọn nào không được âm thầm trộn vào đánh giá kỹ năng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Khác số việc cần theo dõi/chọn cùng lúc, số lần chuyển sự chú ý và hình ảnh tại khu thao tác; tổng nội dung không nhất thiết đổi.
2. Water gồm phần đã giữ chỗ. Available là phần chưa bị cam kết; dùng sai dễ bán/tiêu cùng một đơn vị cho nhiều việc.
3. Không. Tìm đường, thực hiện và commit là các mốc khác nhau. Cần cho người chơi làm thay hoặc đường phục hồi rõ, không tạo sự thật giả.
4. Giữ quyền chờ mà không phát sinh đợt/nợ việc. REST là trạng thái hệ thống; người chơi có thể vẫn đang đọc, lúng túng hoặc muốn tiếp tục.
5. Cùng một khu có thể có nhiều lần thử/hủy. Serial phân biệt chủ sở hữu của từng yêu cầu, ngăn lần cũ cấp nguồn hoặc gắn cảnh sau lần mới.
6. Nếu nguồn tương lai chỉ có sau khi rời khu, dùng nó để trả chi phí ra khỏi khu là lập luận vòng. Cần kiểm tại từng mốc cấp cung.
7. Assertion là điều kiện số đã kiểm trong những fixture đã chạy; tick là đơn vị mô phỏng; thời gian thực cần đồng hồ/thiết bị và protocol đo phù hợp. Không đại lượng nào tự đo cảm nhận.
8. Tốc độ đọc, cách nhập liệu, cài đặt trợ năng và việc chọn nghỉ không tự biểu thị thiếu kỹ năng. Tách hỗ trợ/độ khó/nhịp, công khai thay đổi và có lựa chọn phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đợt có tổng việc hữu hạn và giới hạn đồng thời được ghi riêng.
- [ ] Bảng trước đợt nêu rõ phí, nguồn cung, hỗ trợ và cách tiếp tục.
- [ ] Màn chơi có nơi chuẩn bị/nghỉ thực sự có thể sử dụng bằng đầu vào hỗ trợ.
- [ ] Phương trình nguồn lực bao gồm mọi nguồn vào, chi và hao nếu có.
- [ ] Việc đang active có ngân sách giữ chỗ phù hợp, không tiêu hai lần do callback trùng.
- [ ] Trợ lý có giới hạn đóng góp và đường xử lý khi không thể làm việc.
- [ ] Người chơi dừng ở PREVIEW/REST không tạo thêm nợ hoặc nội dung bắt buộc.
- [ ] Pause và miền thời gian được thử ở cả đầu vào lẫn callback gameplay.
- [ ] Lệnh UI giữ token lúc xếp hàng; sự kiện của đợt cũ không được “làm mới” lúc nhận.
- [ ] Thử lại/hủy cảnh không cấp cung tương lai hoặc công bố cảnh bằng ticket cũ.
- [ ] UI phân biệt xong việc, đang chuyển cảnh, tải lỗi và kết thúc tuyến.
- [ ] Cấu hình tác giả được tách khỏi state từng phiên; snapshot hiển thị không sửa runtime.
- [ ] Đã có kế hoạch thử bản dựng cho font, camera, đường đi NPC và tín hiệu thay thế.
- [ ] Báo cáo nêu rõ phần nào mới là mô hình số, phần nào đã quan sát thật; không chứng nhận trải nghiệm hoặc khả năng tiếp cận chỉ bằng test.

## Tài liệu tham khảo

Các nguồn dưới đây được mở kiểm tra khi biên soạn. API trong tài liệu trực tuyến có thể đổi; khóa phiên bản engine của dự án trước khi áp dụng. Kế hoạch nhà kính, số lượng chậu, ngân sách nước, class Director, bài tập và kết quả assertion là ví dụ học tập tự xây dựng, không phải thuật toán điều phối do các nguồn này cung cấp.

1. [Godot — Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html): phân biệt container dữ liệu với hành vi node và lưu ý chia sẻ resource; dùng khi tách kế hoạch khỏi state từng phiên.
2. [Godot — Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html): cấu hình xử lý khi pause và vòng đời signal, cần cho adapter gameplay/UI.
3. [Godot — Timer](https://docs.godotengine.org/en/stable/classes/class_timer.html): time scale, pause và chế độ cập nhật timer; không cung cấp chính sách nhịp của ví dụ.
4. [Godot — Time](https://docs.godotengine.org/en/stable/classes/class_time.html): phân biệt thời gian hệ thống và bộ đếm đơn điệu khi đo khoảng thời gian.
5. [Godot — SceneTree](https://docs.godotengine.org/en/stable/classes/class_scenetree.html): chuyển cảnh và scene_changed; readiness game-specific vẫn là trách nhiệm của adapter.
6. [Godot — NavigationAgent2D](https://docs.godotengine.org/en/stable/classes/class_navigationagent2d.html): hợp đồng cập nhật và dữ liệu điều hướng, không đồng nhất tới đích với commit công việc.
7. [Xbox Accessibility Guideline 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): tham khảo về lựa chọn độ khó nhiều chiều và hỗ trợ, không phải chứng nhận khả năng tiếp cận cho mô hình.
