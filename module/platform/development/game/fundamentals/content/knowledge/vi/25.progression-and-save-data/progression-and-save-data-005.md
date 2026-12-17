# Lưu tự động, lưu thủ công và checkpoint

> **Trọng tâm bài học:** Phân biệt thời điểm chụp và ý nghĩa của tự lưu, lưu thủ công, checkpoint để mỗi xác nhận bảo vệ đúng snapshot mà người chơi yêu cầu. **Nguyên tắc cốt lõi:** Chụp nhất quán trước khi xếp hàng, giữ riêng đích lưu và phiên bản đã xác nhận, không biến một ACK bộ nhớ thành lời hứa về độ bền trên thiết bị.

## Mục tiêu học tập

- Viết hợp đồng riêng cho tự lưu, lưu do người chơi yêu cầu và checkpoint, thay vì chỉ khác tên nút gọi.
- Chụp một snapshot nhất quán giữa nhân vật, thế giới và túi đồ ở ranh giới cập nhật đã xác định.
- Gộp yêu cầu tự lưu chưa chạy mà không thay thế âm thầm ý định lưu thủ công đã được chấp nhận.
- Đối chiếu xác nhận với đúng ô lưu, snapshot và vòng đời; không xóa cờ cần lưu chỉ vì một tác vụ cũ hoàn thành.
- Tách “đã ghi”, “chưa ghi” và “chưa biết kết quả”, đồng thời giải thích giới hạn của xác nhận backend.
- Chọn checkpoint có thể tiếp tục màn chơi, hoặc trả về một phương án khôi phục dự phòng được công bố rõ.

Một robot đang chăm khu vườn trong trò chơi. Robot đã nhặt chìa khóa ở phòng K, gieo một hạt giống, rồi đến trạm C. Người chơi bấm **Lưu vào ô 1**. Gần như cùng lúc, hệ thống tự lưu nhận thêm một thay đổi, còn trạm C muốn trở thành điểm khởi động lại.

Nếu ba nơi cùng gọi một hàm ghi tệp, kết quả có thể đúng ở lần chơi đầu nhưng sai khi thao tác diễn ra sát nhau: ô thủ công lưu trạng thái sau cú bấm thay vì tại cú bấm; bản tự lưu cũ làm giao diện báo “đã lưu” cho tiến trình mới; checkpoint giữ vị trí ở C nhưng quên chìa khóa. Bài này thiết kế phần điều phối để phân biệt các ý nghĩa ấy trước khi chọn định dạng hay API lưu trữ.

Ví dụ dùng một trò chơi làm vườn hư cấu, không có dữ liệu tài khoản thật. Chương trình chạy được hoàn toàn trong bộ nhớ. Từ “COMMITTED” trong chương trình chỉ có nghĩa **bản ghi đã được backend bộ nhớ của ví dụ chấp nhận**. Nó không chứng minh có dữ liệu trên đĩa, chống mất điện hay đồng bộ đám mây.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Bạn cần biết biến, đối tượng, hàm, hàng đợi và cách một vòng lặp trò chơi cập nhật trạng thái. Phần mã dùng JavaScript chạy bằng Node.js và không cần engine. Nếu chưa quen bất đồng bộ, hãy coi backend là một quầy nhận phiếu: nhận phiếu không đồng nghĩa đã xử lý, và phiếu trả về phải khớp với đơn đã gửi.

Bài tập trung vào **lúc nào chụp, chụp cái gì, yêu cầu nào được xếp hàng và lúc nào được báo thành công**. Định dạng lưu có phiên bản, xử lý tệp hỏng, migration và khôi phục scene thật là các phần liên quan nhưng không được giả vờ giải quyết hết bằng bộ điều phối dưới đây.

## 2. Ba kiểu lưu không chỉ là ba nút gọi cùng một hàm

### 2.1. Lưu tự động: giảm mất tiến trình mà không phá nhịp chơi

Lưu tự động là một chính sách của trò chơi. Các mốc có thể gồm hoàn tất nhiệm vụ, vào khu vực ổn định, vượt qua cửa chuyển màn hoặc tới khoảng thời gian kiểm tra định kỳ. Không phải mọi frame đều là một mốc lưu có ý nghĩa.

Một thay đổi được tính là “dirty” khi nó ảnh hưởng đến dữ liệu mà người chơi trông đợi sẽ khôi phục. Nhặt chìa khóa và gieo hạt thường có; dịch con trỏ qua một nút hoặc một hạt bụi bay qua thường không có. Đồng hồ chơi có thể thuộc dữ liệu lưu hoặc chỉ là telemetry tùy thiết kế, nhưng phải quyết định rõ, không để nó vô tình làm hệ thống luôn dirty.

Trong mô hình của bài:

- Mỗi thay đổi bền về mặt gameplay tăng revision.
- Yêu cầu tự lưu chụp ngay một trạng thái nhất quán.
- Nếu bản tự lưu trước còn **đang đợi**, bản mới có thể thay nó.
- Nếu bản trước đã **bắt đầu ghi**, không sửa nội dung nó đang ghi; bản mới trở thành việc đang đợi tiếp theo.
- Tự lưu ghi vào ô riêng, không đè ô thủ công hoặc checkpoint.

“Bền về gameplay” ở đây mô tả ý định dữ liệu, không phải bằng chứng vật lý rằng RAM đã biến thành dữ liệu bền trên thiết bị.

### 2.2. Lưu thủ công: giữ ý định của một hành động cụ thể

Khi người chơi chọn ô 1 và xác nhận lưu, cần biết điều họ đã yêu cầu là gì. Có ít nhất hai hợp đồng hợp lệ:

1. **Snapshot tại lúc chấp nhận yêu cầu:** giữ đúng trạng thái ở ranh giới an toàn gắn với cú bấm.
2. **Snapshot tại lúc thực thi:** giao diện nói rõ yêu cầu sẽ lưu trạng thái ở lần ghi kế tiếp.

Bài chọn hợp đồng thứ nhất. Sau khi yêu cầu được chấp nhận, việc robot tiếp tục đi không được đổi snapshot của ô 1. Nếu không thể chụp tại ranh giới nhất quán, hệ thống từ chối hoặc đưa nút về trạng thái đợi rõ ràng, không tự gán cho cú bấm một thời điểm khác rồi báo như đã làm đúng.

Lưu thủ công vào cùng ô khi ô đó đang đợi hoặc đang ghi sẽ nhận TARGET_BUSY trong ví dụ. Đây là lựa chọn giảm độ phức tạp cho bài học, không phải quy tắc chung cho mọi trò chơi. Một sản phẩm có thể dùng hàng đợi nhiều phiên bản, nhưng khi ấy phải có danh tính, giới hạn và phản hồi riêng cho từng yêu cầu.

### 2.3. Checkpoint: hợp đồng tiếp tục cuộc chơi

Checkpoint trả lời câu hỏi “nếu phải bắt đầu lại, trò chơi đặt người chơi vào trạng thái nào?”. Nó không chỉ là tọa độ của một bảng hiệu.

Cần quyết định ít nhất:

- Giữ hay đặt lại chìa khóa, vật phẩm đã lấy và cửa đã mở?
- Giữ hay đặt lại hạt giống, luống cây, nhiệm vụ và bộ đếm?
- Khởi động tại đâu, hướng nào, với tài nguyên nào?
- Thao tác đang dở bị hủy hay được tái dựng?
- Nếu checkpoint không còn tương thích, phương án dự phòng là gì?
- Checkpoint đã được kích hoạt trong phiên hiện tại, hay đã được lưu để phiên sau cũng dùng được?

Bài chọn một checkpoint có snapshot đầy đủ của trạng thái gameplay nhỏ. Nó chỉ được chấp nhận tại C khi từ trạng thái đó còn có đường tới lối ra. Chưa có xác nhận thì giao diện chỉ được nói “đang ghi checkpoint”. Sản phẩm có thể cho checkpoint có hiệu lực ngay trong RAM rồi lưu sau, nhưng phải tách rõ **checkpoint của phiên đang chạy** với **checkpoint đã lưu cho lần mở lại**.

| Kiểu | Ai khởi phát? | Snapshot của ví dụ | Có được gộp bản đang đợi? | Đích ghi |
| --- | --- | --- | --- | --- |
| Tự lưu | Chính sách của trò chơi | Ranh giới nhất quán lúc yêu cầu | Có, chỉ giữ bản mới nhất trong batch | auto |
| Thủ công | Người chơi xác nhận một ô | Ranh giới gắn với lần bấm được chấp nhận | Không; cùng ô bận thì từ chối rõ | manual:m-one hoặc manual:m-two |
| Checkpoint | Mốc gameplay hợp lệ | Vị trí khởi động cùng thế giới và túi đồ | Không trong mô hình này | checkpoint |

Ba kiểu có thể dùng cùng serializer và backend. **Chung công cụ không có nghĩa chung semantics**.

## 3. Chụp một trạng thái đúng trước khi lo ghi nhanh

### 3.1. Ranh giới nhất quán là một phần của thiết kế

Giả sử sự kiện gieo hạt gồm hai thay đổi:

- Số hạt trong túi giảm từ 3 xuống 2.
- Số luống đã gieo tăng từ 0 lên 1.

Nếu snapshot được lấy sau thay đổi thứ nhất nhưng trước thay đổi thứ hai, người chơi mất hạt mà không có luống. Nếu lấy hai phần ở hai tick khác nhau, lỗi vẫn có thể xuất hiện dù mỗi thành phần tự nó hợp lệ.

Một trình tự dễ kiểm soát trong game đơn người chơi là:

1. Nhận và chuẩn hóa input.
2. Xác thực hành động.
3. Áp dụng giao dịch gameplay của tick.
4. Hoàn thành cập nhật các dữ liệu bền liên quan.
5. Công bố revision mới.
6. Cho hệ thống lưu chụp DTO chỉ đọc.
7. Cho renderer và I/O dùng bản đã chụp, không đọc từng phần từ thế giới đang đổi.

DTO là đối tượng dữ liệu được chọn để chuyển đi. Nó không phải toàn bộ scene graph, con trỏ node, callback hay nguồn phát âm thanh. Trong chương trình, cờ stable mô phỏng quyền chụp ở bước 6. Trong engine, cờ boolean tự đặt không tạo ra một hàng rào đồng bộ; bạn phải gắn nó với thứ tự cập nhật thực, hoặc cơ chế snapshot/lock/copy-on-write phù hợp.

### 3.2. Revision của trạng thái khác danh tính yêu cầu

Các số và nhãn sau không thay thế nhau:

| Giá trị | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| profile, run | Snapshot thuộc hồ sơ và lượt chơi nào? | p-one, run-one |
| revision | Trạng thái gameplay nào đã được chụp? | 5 |
| capturedTick | Nó được quan sát ở tick mô phỏng nào? | 5 |
| target | Ghi vào ô nào? | manual:m-one |
| token | Yêu cầu điều phối cụ thể nào? | epoch-demo:3 |
| lease | Thế hệ quyền ghi nào còn hiệu lực ở backend? | 1 |
| schema, layout | Dữ liệu và bố cục dùng hợp đồng nào? | 1, greenhouse-v1 |

Một yêu cầu thủ công và checkpoint có thể cùng chụp revision 5 nhưng không phải cùng việc. Ngược lại, một yêu cầu tự lưu revision 2 có thể hoàn thành sau khi game đã lên revision 5. Nó chỉ xác nhận bản revision 2 tại đích của nó.

Trong một timeline đang chạy, mọi thay đổi của các field gameplay được lưu phải làm revision tiến lên. Nếu tải một lịch sử cũ vào runtime, hãy tạo vòng đời điều phối mới; đừng dùng revision thấp hơn trong cùng coordinator rồi hy vọng các ACK cũ tự phân biệt được.

### 3.3. Bản sao sâu và bất biến giải quyết một lỗi rất cụ thể

Không xếp hàng tham chiếu tới inventory đang sống. Đối tượng được chụp phải tự giữ nội dung của nó. Ví dụ sử dụng dữ liệu JSON thuần, bản sao sâu và đóng băng đệ quy. Vì schema chỉ có số nguyên, chuỗi, boolean và đối tượng nhỏ, JSON copy là đủ cho miền này.

Không suy ra JSON copy là serializer tổng quát cho Date, Map, BigInt, số không hữu hạn, tài nguyên engine hay đồ thị có chu trình. Muốn lưu các kiểu đó, cần ánh xạ có phiên bản. Tương tự, Object.freeze là bảo vệ trong bộ nhớ JavaScript của ví dụ; nó không phải chữ ký chống sửa dữ liệu và không thay thế quyền sở hữu backend.

Bản sao còn cần dùng cho **đường đọc**: giao diện sửa một bản hiển thị không được sửa âm thầm bản ghi nguồn. MemoryBackend.read trả bản sao mới để bài kiểm tra được lỗi này.

## 4. Khi nào yêu cầu lưu được phép vào hàng đợi?

### 4.1. Chọn mốc thay vì gắn “save” vào mọi event

Đặt chính sách ở lớp hiểu gameplay. Một callback vật lý có thể xảy ra nhiều lần khi robot đứng trên trạm. Nếu mỗi callback đều tạo yêu cầu, bạn đang biến tần suất engine thành thiết kế lưu.

Một chính sách thực tế có thể là:

- Nhiệm vụ đã được xác nhận: đánh dấu dirty và yêu cầu tự lưu.
- Đi vào checkpoint mới: xác thực rồi chụp checkpoint một lần.
- Thay tùy chọn âm lượng: lưu cấu hình theo luồng riêng, không tạo bản tiến trình khổng lồ.
- Hết chu kỳ kiểm tra: nếu dirty và có ranh giới phù hợp, tạo tự lưu.
- Người chơi yêu cầu quay về màn hình chính: tạo rào cản lưu và đợi kết quả trong thời hạn đã công bố.

Các con số 200 ms và 700 ms trong chương trình chỉ để thấy ranh giới ở ví dụ, không phải khuyến nghị dùng cho mọi thiết bị hoặc mọi game.

### 4.2. Debounce có giới hạn đợi

Debounce đợi một khoảng yên sau sự kiện mới nhất. Nó gộp một cụm thay đổi nhỏ thành một lần ghi. Nếu cứ có sự kiện là dời lịch, game hoạt động liên tục có thể không tự lưu bao giờ. Thêm giới hạn đợi tính từ đầu batch:

**dueAt = min(lastRequestAt + quietMs, firstRequestAt + maxWaitMs)**

Với quietMs = 200 và maxWaitMs = 700:

| Lúc yêu cầu, ms | Trạng thái được chụp | Hạn đủ điều kiện mới |
| --- | --- | --- |
| 0 | revision 0 | 200 |
| 200 | revision 1 | 400 |
| 390 | revision 2 | 590 |
| 580 | revision 3 | 700, không phải 780 |

Đến 700, batch đủ điều kiện. Không có nghĩa chắc chắn backend đã ghi xong lúc 700. Nếu có việc đang ghi, game không gọi pump, hệ điều hành không cấp thời gian hoặc thiết bị gặp lỗi, completion còn muộn hơn. Do đó maxWait là **giới hạn trì hoãn do debounce**, không phải cam kết thời gian bền toàn hệ thống.

Đồng hồ phục vụ bộ điều phối dùng thời gian tăng đơn điệu, không bị giảm về 0 khi pause game và không lấy ngày giờ hệ thống để sắp thứ tự. Chương trình nhận số ms do bài kiểm thử cấp. Trong engine thật, dùng đồng hồ dịch vụ phù hợp, chuyển về mốc tương đối và xử lý suspend có chủ đích; không giả lập hàng trăm sự kiện lưu để “bù” thời gian app bị treo nền.

### 4.3. Một writer đang chạy và bộ đệm có giới hạn

Mô hình có tối đa:

- Một I/O đang chạy hoặc đang ở trạng thái chưa biết kết quả.
- Một bản tự lưu đang đợi.
- Một checkpoint đang đợi.
- Hai ô thủ công, mỗi ô tối đa một việc đang đợi.

Một tự lưu đang chạy có thể cùng tồn tại với một tự lưu mới đang đợi. Điều này không phải ghi song song; đó là hai snapshot khác nhau, một được backend xử lý và một chưa được gửi.

Khi chọn việc chạy, lấy việc đã đủ điều kiện có thứ tự vào hàng lâu nhất. Bản tự lưu bị thay nội dung giữ thứ tự của batch ban đầu để không liên tục rơi xuống cuối hàng. Lưu thủ công không có debounce, nhưng không chen vào giữa một lần ghi đang chạy. Đây là chính sách có thể giải thích và kiểm thử, không phải bộ lập lịch tối ưu cho mọi game.

Hàng đợi đầy không được làm mất ý định mà vẫn báo accepted. Ví dụ chỉ có bốn đích định sẵn nên không cần hàng đợi không giới hạn; cùng ô thủ công bận bị từ chối. Nếu sản phẩm có nhiều ô, hãy đặt trần dung lượng, kích thước snapshot, số yêu cầu đang sống và lịch sử thông báo.

## 5. Xác nhận, thất bại và kết quả chưa biết

### 5.1. Đừng gọi mọi callback là “đã lưu”

Một vòng đời yêu cầu có thể được đọc như sau:

```mermaid
flowchart TD
    A["Sự kiện gameplay hoặc nút lưu"] --> B["Chụp DTO ở ranh giới nhất quán"]
    B --> C{"Snapshot và scope hợp lệ?"}
    C -->|"Không"| R["Từ chối có lý do"]
    C -->|"Có"| Q["QUEUED: đợi theo chính sách"]
    Q --> D["WRITING: đúng một writer gửi backend"]
    D --> O{"Kết quả được xác nhận?"}
    O -->|"Có ghi"| S["COMMITTED cho đúng token và đích"]
    O -->|"Không ghi"| F["FAILED: giữ dữ liệu chưa lưu"]
    O -->|"Chưa biết"| U["UNKNOWN: chưa báo thành công"]
    U --> V["Đối chiếu backend khi có bằng chứng dứt điểm"]
    V --> O
```

Ba mức cần tách:

1. Bộ điều phối **chấp nhận yêu cầu**.
2. Backend **hoàn thành giao dịch theo hợp đồng của nó**.
3. Dữ liệu **chịu được dạng sự cố và thời gian giữ** mà sản phẩm yêu cầu.

Chương trình chỉ mô hình hóa mức 1 và backend bộ nhớ ở mức 2. Đọc lại cùng Map không chứng minh mức 3.

Ví dụ trong IndexedDB, W3C nêu phải nghe complete của transaction để biết transaction thành công, không lấy success của một request làm bằng chứng cuối. Tài liệu cũng phân biệt durability hint. Điều đó minh họa vì sao adapter phải mô tả ACK chính xác, không làm cho mọi backend bỗng có cùng tính bền. [Indexed Database API 3.0](https://www.w3.org/TR/IndexedDB-3/#transaction-lifecycle)

### 5.2. Một ACK phải khớp một công việc

Kiểm tra token thôi chưa đủ nếu token có thể lặp giữa các vòng đời. Bộ điều phối đối chiếu operation, token, lease, namespace, target và revision của công việc đang ghi. ACK cho ô 1 không được giải phóng ô 2. ACK trùng sau khi công việc đã kết thúc không tạo thêm một lần thành công.

Có thể thêm hash payload ở adapter thật để đối chiếu byte hoặc nội dung canonical đã thống nhất. Hash dùng phát hiện nhầm dữ liệu không tự tạo ra xác thực người dùng hay giao dịch nguyên tử.

Quan trọng hơn, bỏ qua callback cũ chỉ bảo vệ RAM của coordinator. Nếu tác vụ cũ vẫn có quyền ghi vào cùng tệp sau khi tác vụ mới hoàn thành, dữ liệu trên backend vẫn có thể bị lùi. Ví dụ vì vậy mô hình hóa một **fencing lease**: backend kiểm tra thế hệ quyền ghi ngay tại thời điểm hoàn tất; công việc thuộc lease cũ không được thay bản ghi. Backend thật phải thực thi rào chắn tương đương, hoặc bạn phải giữ một writer duy nhất, hoàn tất/thu hồi nó an toàn trước khi chuyển vòng đời.

### 5.3. Dirty là theo đích và phiên bản, không phải một boolean toàn cục

Nếu auto đang ghi revision 2 và game đã lên revision 5:

- ACK auto 2 chỉ cập nhật mốc đã tự lưu tới 2.
- manual 5 có thể thành công mà mốc auto vẫn là 2.
- checkpoint 5 có thể thành công mà mốc auto vẫn là 2.
- Không được lấy “đã có một bản ghi revision 5 ở đâu đó” làm “mọi cơ chế lưu đều sạch”.

Trong ví dụ, autoDirty so revision gameplay với revision đã ACK của riêng auto. Nó không kiểm tra một đám mây có bản tương ứng, cũng không phát hiện người dùng xóa dữ liệu từ bên ngoài backend sau đó. Khi load thực, sản phẩm cần khởi tạo trạng thái “đã lưu” từ bằng chứng đã xác thực; constructor đơn giản của bài bắt đầu với chưa có ACK.

### 5.4. UNKNOWN không phải lỗi chắc chắn và cũng không phải thành công

Một timeout có thể xảy ra trước commit hoặc sau commit nhưng trước lúc ứng dụng nhận xác nhận. Gửi lại vô điều kiện có thể tạo một lần ghi thêm hoặc ghi đè sai lịch sử. Nếu việc ghi là thay thế cùng nội dung và backend có idempotency rõ ràng thì retry có thể hợp lệ; đừng giả định điều ấy khi chưa có hợp đồng.

MemoryBackend cho bài thử hai tình huống: UNKNOWN_BEFORE chưa thay bản ghi, UNKNOWN_AFTER đã thay bản ghi. Cả hai trả UNKNOWN cho coordinator. Nó giữ rào cản writer cho tới reconcile.

Tại đây reconcile có quyền kết luận vì thao tác giả lập đã kết thúc và read trả trạng thái nguồn đúng ngay lập tức. Ở một API thật còn eventual consistency, một thao tác chưa kết thúc, hoặc một phiên đọc không có đảm bảo cần thiết, “không thấy token” chưa chứng minh “chưa ghi”. Bạn phải tiếp tục giữ UNKNOWN, hỏi trạng thái giao dịch, hoặc giải quyết theo hợp đồng backend. Chương trình không triển khai timeout hay retry mạng.

## 6. Checkpoint đúng cả đường đi lẫn dữ liệu đi kèm

### 6.1. Sáu địa điểm và một bước rơi một chiều

Sơ đồ logic dùng trong mã:

- S là lối vào.
- F là ngã rẽ.
- K chứa chìa khóa, nhặt tự động và giữ mãi.
- C là trạm checkpoint.
- G là cổng chỉ đi qua khi có chìa.
- E là lối ra.

Các liên kết: S đi qua lại F; F đi qua lại K; F chỉ đi một chiều tới C; C tới G cần chìa; G tới E. Không có lệnh quay về đầu hay dịch chuyển ngược nào ngầm tồn tại.

Đường S → F → K → F → C → G → E hoàn thành được. Nhưng nếu chọn S → F → C trước khi nhặt chìa, C không có chìa là trạng thái mắc kẹt. Do đó “trên màn có đường từ đầu tới cuối” chưa chứng minh “đặt checkpoint ở bất kỳ trạng thái nào của C cũng an toàn”.

Bộ capture của bài từ chối snapshot không còn đường hoàn thành theo đúng mô hình nhỏ này. Đây là chính sách minh họa, không phải khuyến nghị chạy tìm kiếm toàn bộ game khi bấm lưu. Với game lớn, điều kiện có thể đến từ cấu trúc level đã xác minh, snapshot checkpoint chuẩn bị sẵn, validator theo vùng và kiểm thử hồi quy. Phải nói rõ miền chứng minh.

### 6.2. Tại C, khóa và thế giới là cùng một sự thật

Một checkpoint hợp lệ của ví dụ có thể chứa:

- place = C;
- hasKey = true trong túi;
- keyTaken = true ở thế giới;
- gateOpen = false vì chưa đi qua G;
- seeds = 2 và watered = 1.

Hai bất biến rất dễ kiểm thử là hasKey bằng keyTaken, và seeds cộng watered bằng 3. Chúng ngăn hai lỗi điển hình: chìa biến mất nhưng không ở túi; hoặc gieo cây mà không trừ hạt. Chúng **không** chứng minh toàn bộ game thật nhất quán, vì ví dụ chỉ có một chìa không tiêu hao và ba hạt.

Sau khi ACK checkpoint, vẫn phải xác thực khi tải. Một bản ghi có layout không hỗ trợ, sai scope hoặc cặp world/inventory mâu thuẫn không được phục hồi nửa chừng. chooseRestart chọn checkpoint hợp lệ hoặc trả rõ entry-fallback, là bản vào màn đã xác thực. Nó chỉ trả dữ liệu; chưa dỡ scene, dựng node hay điều khiển input.

### 6.3. Khi checkpoint cần chính sách khác

Có trò chơi muốn giữ tiền toàn phiên nhưng đặt lại vật phẩm tiêu hao của đoạn. Khi ấy snapshot không nhất thiết là ảnh nguyên trạng; nó có thể là một công thức khôi phục gồm phần giữ, phần đặt lại và phần tính lại.

Ví dụ “đặt lại vị trí và luống cây nhưng giữ túi” có thể sinh thêm hạt nếu luống được thu hoạch lại. Hãy thử cùng một chu kỳ khôi phục nhiều lần và kiểm tra bảo toàn tài nguyên. Nếu thiết kế cố ý cho tài nguyên tái sinh, đó phải là luật công bố rõ, không phải lỗi được gọi là phần thưởng.

Với chìa tiêu hao, nhiều cổng và đường một chiều, chỉ kiểm tra vị trí cùng một boolean không đủ. Trạng thái khôi phục cần số lượng hoặc định danh vật phẩm, lịch sử mở cổng liên quan và quy tắc đã phiên bản hóa. Không dùng canFinish của ví dụ để chứng minh miền phức tạp hơn nó mô hình hóa.

## 7. Ví dụ hoàn chỉnh: điều phối ba kiểu lưu trong khu vườn

**Đầu vào:** Garden mới ở S với 3 hạt, chưa có chìa; graph S/F/K/C/G/E ở mục 6; hai ô manual, một auto, một checkpoint; quietMs = 200 và maxWaitMs = 700. Backend rỗng, chỉ hoàn tất khi test gọi complete. Lịch demo đi F và yêu cầu auto ở 0 ms, đi K và yêu cầu auto ở 120 ms, rồi đi F, gieo một hạt, tới C trước yêu cầu manual 130 ms và checkpoint 140 ms.

**Sản phẩm đầu ra:** Chương trình Node.js tự chứa cùng mười nhóm assertion, lịch demo và JSON đầy đủ ở mục 7.3. Ca đúng phải có manual = 5, checkpoint = 5, auto = 2, live = 5, autoDirty = true và hai ticket manual/checkpoint COMMITTED theo hợp đồng bộ nhớ. Không được “sửa” autoDirty thành false chỉ vì hai đích khác đã hoàn tất.

**Bốn quyết định thiết kế:** (1) DTO bất biến lúc accepted giữ ý nghĩa cú bấm dù backend chậm; (2) chỉ coalesce auto đang chờ để giới hạn RAM mà không đổi ý định manual; (3) ACK riêng từng target tránh làm sạch nhầm revision mới; (4) fencing ở backend chặn writer cũ, còn cặp world–inventory cùng kiểm tra đường hoàn thành bảo vệ checkpoint. Mục 8 phân tích đánh đổi cụ thể của những lựa chọn này.

**Ngoại lệ phải kiểm được:** C không chìa bị từ chối NOT_RECOVERABLE mà không thêm job; checkpoint lỗi dùng entry-fallback đã xác thực; UNKNOWN giữ writer chờ đối chiếu; lease cũ trả STALE mà không hạ revision của record. Tất cả nằm trong bộ chạy dưới đây, không dựa vào tệp thật hay engine.

### 7.1. Hợp đồng chương trình

Chép toàn bộ khối JavaScript sau vào một file thử nghiệm và chạy bằng Node.js. Nó chỉ dùng thư viện assert có sẵn. Không tạo tệp lưu, không gửi mạng, không truy cập thư mục tài khoản và không phát âm thanh.

Để đọc đỡ rối, theo thứ tự:

1. Garden và capture: một thay đổi gameplay và một snapshot.
2. MemoryBackend: quầy nhận job, do bài kiểm thử chỉ định lúc hoàn tất.
3. SaveCoordinator: pending, flight, ticket và mốc ACK.
4. Mười nhóm test: các lịch xen kẽ cụ thể.
5. Demo cuối: cùng một phiên có manual, checkpoint và auto khác revision.

Giới hạn giao diện có chủ đích:

- Chỉ hai ô thủ công, một ô tự lưu, một ô checkpoint cho mỗi profile/run.
- Một coordinator là chủ của namespace đang hoạt động; tạo coordinator mới cho cùng namespace làm lease cũ mất hiệu lực ở backend bộ nhớ.
- Các số nguyên phải trong miền biểu diễn chính xác của JavaScript. Bộ đếm từ chối tăng vượt miền; đồng hồ dịch vụ không được lùi.
- Lịch sử ticket giữ tối đa 32 mục; không phải kho receipt vĩnh viễn. Bản ghi hiện tại của mỗi ô không phải lịch sử nhiều phiên bản.
- Xác nhận giả lập đáng tin trong tiến trình; không trình bày nó như dữ liệu mạng tùy ý.
- Mô hình graph không có vật lý liên tục, đa người chơi hay nội dung ngẫu nhiên.
- pump phải được chủ dịch vụ gọi. Không có scheduler nền hoặc tác vụ tự chạy sau khi process dừng.

### 7.2. Mã chạy được

```javascript
"use strict";

const assert = require("node:assert/strict");
let checks = 0;
function check(condition, message = "check failed") {
  checks++;
  assert.ok(condition, message);
}
function eq(actual, expected, message) {
  checks++;
  assert.deepEqual(actual, expected, message);
}
function throws(fn, pattern) {
  checks++;
  assert.throws(fn, pattern);
}
function requireThat(condition, code) {
  if (!condition) throw new Error(code);
}
function integer(value, min = 0, max = Number.MAX_SAFE_INTEGER) {
  return Number.isSafeInteger(value) && value >= min && value <= max;
}
function nextInteger(value) {
  requireThat(integer(value, 0, Number.MAX_SAFE_INTEGER - 1), "COUNTER_LIMIT");
  return value + 1;
}
function copy(value) {
  return JSON.parse(JSON.stringify(value));
}
function freeze(value) {
  if (value && typeof value === "object") {
    Object.values(value).forEach(freeze);
    Object.freeze(value);
  }
  return value;
}
function exactObject(value, names) {
  return value !== null &&
    Object.getPrototypeOf(value) === Object.prototype &&
    JSON.stringify(Object.keys(value).sort()) ===
      JSON.stringify([...names].sort());
}
function validId(value) {
  return typeof value === "string" &&
    /^[a-z][a-z0-9-]{0,31}$/.test(value);
}
function validateScope(scope) {
  requireThat(exactObject(scope, ["profile", "run"]), "BAD_SCOPE");
  requireThat(validId(scope.profile) && validId(scope.run), "BAD_SCOPE");
}
const PLACES = ["S", "F", "K", "C", "G", "E"];
const EDGES = {
  S: ["F"], F: ["S", "K", "C"], K: ["F"],
  C: ["G"], G: ["E"], E: []
};
function validateState(state) {
  requireThat(exactObject(state, [
    "place", "hasKey", "keyTaken", "gateOpen", "seeds", "watered"
  ]), "BAD_STATE_SHAPE");
  requireThat(PLACES.includes(state.place), "BAD_PLACE");
  for (const name of ["hasKey", "keyTaken", "gateOpen"]) {
    requireThat(typeof state[name] === "boolean", "BAD_FLAG");
  }
  requireThat(state.hasKey === state.keyTaken, "KEY_WORLD_MISMATCH");
  requireThat(!state.gateOpen || state.hasKey, "OPEN_GATE_WITHOUT_KEY");
  requireThat(state.place !== "K" || state.hasKey, "KEY_NOT_COLLECTED");
  requireThat(!["G", "E"].includes(state.place) || state.gateOpen,
    "BEYOND_CLOSED_GATE");
  requireThat(integer(state.seeds, 0, 3) &&
    integer(state.watered, 0, 3) &&
    state.seeds + state.watered === 3, "RESOURCE_WORLD_MISMATCH");
}
function moveState(state, destination) {
  validateState(state);
  requireThat(EDGES[state.place].includes(destination), "NO_EDGE");
  requireThat(!(state.place === "C" &&
    destination === "G" && !state.hasKey), "NEED_KEY");
  const next = copy(state);
  next.place = destination;
  if (destination === "K") next.hasKey = next.keyTaken = true;
  if (destination === "G") next.gateOpen = true;
  validateState(next);
  return next;
}
function canFinish(state) {
  validateState(state);
  const queue = [copy(state)];
  const seen = new Set();
  for (let index = 0; index < queue.length; index++) {
    const current = queue[index];
    const key = JSON.stringify([
      current.place, current.hasKey, current.gateOpen
    ]);
    if (seen.has(key)) continue;
    seen.add(key);
    if (current.place === "E") return true;
    for (const destination of EDGES[current.place]) {
      if (current.place === "C" && !current.hasKey) continue;
      queue.push(moveState(current, destination));
    }
  }
  return false;
}
class Garden {
  constructor(profile = "p-one", run = "run-one") {
    this.scope = freeze({ profile, run });
    validateScope(this.scope);
    this.revision = 0;
    this.tick = 0;
    this.stable = true;
    this.state = {
      place: "S", hasKey: false, keyTaken: false,
      gateOpen: false, seeds: 3, watered: 0
    };
  }
  move(destination) {
    requireThat(this.stable, "NOT_AT_BARRIER");
    const next = moveState(this.state, destination);
    const revision = nextInteger(this.revision);
    const tick = nextInteger(this.tick);
    this.state = next;
    this.revision = revision;
    this.tick = tick;
  }
  water() {
    requireThat(this.stable, "NOT_AT_BARRIER");
    requireThat(this.state.seeds > 0, "NO_SEEDS");
    const next = copy(this.state);
    next.seeds--;
    next.watered++;
    validateState(next);
    const revision = nextInteger(this.revision);
    const tick = nextInteger(this.tick);
    this.state = next;
    this.revision = revision;
    this.tick = tick;
  }
}
function validateSnapshot(snapshot) {
  requireThat(exactObject(snapshot, [
    "schema", "layout", "scope", "revision", "capturedTick",
    "mode", "checkpointId", "state"
  ]), "BAD_SNAPSHOT_SHAPE");
  requireThat(snapshot.schema === 1 &&
    snapshot.layout === "greenhouse-v1", "INCOMPATIBLE_SNAPSHOT");
  validateScope(snapshot.scope);
  requireThat(integer(snapshot.revision) &&
    integer(snapshot.capturedTick) &&
    snapshot.capturedTick >= snapshot.revision, "BAD_REVISION_TICK");
  requireThat(["resume", "checkpoint"].includes(snapshot.mode), "BAD_MODE");
  validateState(snapshot.state);
  if (snapshot.mode === "checkpoint") {
    requireThat(snapshot.checkpointId === "cp-c" &&
      snapshot.state.place === "C", "BAD_CHECKPOINT");
  } else {
    requireThat(snapshot.checkpointId === null, "UNEXPECTED_CHECKPOINT");
  }
}
function capture(game, mode) {
  requireThat(game.stable === true, "NOT_AT_BARRIER");
  const snapshot = {
    schema: 1, layout: "greenhouse-v1", scope: copy(game.scope),
    revision: game.revision, capturedTick: game.tick,
    mode, checkpointId: mode === "checkpoint" ? "cp-c" : null,
    state: copy(game.state)
  };
  validateSnapshot(snapshot);
  requireThat(canFinish(snapshot.state), "NOT_RECOVERABLE");
  return freeze(snapshot);
}
function chooseRestart(checkpoint, entry) {
  validateSnapshot(entry);
  requireThat(entry.mode === "resume" &&
    entry.state.place === "S" && canFinish(entry.state), "BAD_ENTRY");
  if (checkpoint !== null) {
    try {
      validateSnapshot(checkpoint);
      requireThat(checkpoint.mode === "checkpoint", "NOT_CHECKPOINT");
      requireThat(scopeKey(checkpoint.scope) === scopeKey(entry.scope), "WRONG_SCOPE");
      requireThat(canFinish(checkpoint.state), "NOT_RECOVERABLE");
      return { source: "checkpoint", state: copy(checkpoint.state) };
    } catch {
      // The caller receives an explicit fallback outcome, not silent success.
    }
  }
  return { source: "entry-fallback", state: copy(entry.state) };
}
function scopeKey(scope) {
  validateScope(scope);
  return JSON.stringify([scope.profile, scope.run]);
}
function recordKey(scope, target) {
  return JSON.stringify([scope.profile, scope.run, target]);
}
class MemoryBackend {
  constructor() {
    this.leases = new Map();
    this.records = new Map();
    this.operations = new Map();
    this.nextOperation = 1;
  }
  activate(scope) {
    const key = scopeKey(scope);
    const lease = nextInteger(this.leases.get(key) || 0);
    this.leases.set(key, lease);
    return lease;
  }
  retire(scope, lease) {
    const key = scopeKey(scope);
    if (this.leases.get(key) === lease) this.leases.set(key, nextInteger(lease));
  }
  begin(job) {
    const op = this.nextOperation;
    this.nextOperation = nextInteger(op);
    this.operations.set(op, freeze(copy(job)));
    return op;
  }
  complete(op, mode = "OK") {
    requireThat(["OK", "ERROR", "UNKNOWN_BEFORE", "UNKNOWN_AFTER"]
      .includes(mode), "BAD_COMPLETION_MODE");
    const job = this.operations.get(op);
    requireThat(job !== undefined, "NO_OPERATION");
    this.operations.delete(op);
    const current = this.leases.get(scopeKey(job.snapshot.scope));
    const stale = current !== job.lease;
    const commits = !stale && ["OK", "UNKNOWN_AFTER"].includes(mode);
    if (commits) {
      this.records.set(recordKey(job.snapshot.scope, job.target),
        freeze(copy(job)));
    }
    return freeze({
      op, token: job.token, lease: job.lease,
      scope: scopeKey(job.snapshot.scope), target: job.target,
      revision: job.snapshot.revision,
      outcome: stale ? "STALE" :
        mode.startsWith("UNKNOWN") ? "UNKNOWN" : mode
    });
  }
  read(scope, target) {
    const record = this.records.get(recordKey(scope, target));
    return record ? copy(record) : null;
  }
}
class SaveCoordinator {
  constructor(backend, scope, epoch, quietMs = 200, maxWaitMs = 700) {
    validateScope(scope);
    requireThat(validId(epoch), "BAD_EPOCH");
    requireThat(integer(quietMs) && integer(maxWaitMs) &&
      quietMs <= maxWaitMs, "BAD_TIMING_POLICY");
    this.backend = backend;
    this.scope = freeze(copy(scope));
    this.epoch = epoch;
    this.lease = backend.activate(scope);
    this.quietMs = quietMs;
    this.maxWaitMs = maxWaitMs;
    this.now = 0;
    this.sequence = 0;
    this.latestRevision = -1;
    this.pending = new Map();
    this.flight = null;
    this.tickets = new Map();
    this.ackedRevision = new Map();
    this.closed = false;
  }
  clock(now) {
    requireThat(integer(now, 0, Number.MAX_SAFE_INTEGER - this.maxWaitMs) &&
      now >= this.now, "BAD_CLOCK");
    this.now = now;
  }
  setTicket(token, status) {
    this.tickets.set(token, status);
    const live = new Set(["QUEUED", "WRITING", "UNKNOWN"]);
    while (this.tickets.size > 32) {
      const old = [...this.tickets].find(([, value]) => !live.has(value));
      requireThat(old !== undefined, "TOO_MANY_LIVE_TICKETS");
      this.tickets.delete(old[0]);
    }
  }
  request(kind, game, now, manualSlot = null) {
    this.clock(now);
    if (this.closed) return { accepted: false, reason: "CLOSED" };
    let target, snapshot;
    try {
      requireThat(["auto", "manual", "checkpoint"].includes(kind), "BAD_KIND");
      if (kind === "manual") {
        requireThat(["m-one", "m-two"].includes(manualSlot), "BAD_MANUAL_SLOT");
        target = "manual:" + manualSlot;
      } else {
        requireThat(manualSlot === null, "UNEXPECTED_MANUAL_SLOT");
        target = kind;
      }
      snapshot = capture(game, kind === "checkpoint" ?
        "checkpoint" : "resume");
      requireThat(scopeKey(snapshot.scope) === scopeKey(this.scope),
        "WRONG_SCOPE");
      requireThat(snapshot.revision >= this.latestRevision,
        "REVISION_REGRESSION");
    } catch (error) {
      return { accepted: false, reason: error.message };
    }
    const previous = this.pending.get(target);
    if (kind !== "auto" && (previous || this.flight?.job.target === target)) {
      return { accepted: false, reason: "TARGET_BUSY" };
    }
    this.sequence = nextInteger(this.sequence);
    const token = this.epoch + ":" + this.sequence;
    const firstAt = previous ? previous.firstAt : now;
    const order = previous ? previous.order : this.sequence;
    const dueAt = kind === "auto" ?
      Math.min(now + this.quietMs, firstAt + this.maxWaitMs) : now;
    const job = freeze({
      token, kind, target, lease: this.lease,
      firstAt, order, dueAt, snapshot
    });
    if (previous) this.setTicket(previous.token, "SUPERSEDED");
    this.pending.set(target, job);
    this.latestRevision = snapshot.revision;
    this.setTicket(token, "QUEUED");
    return { accepted: true, token, capturedRevision: snapshot.revision };
  }
  pump(now) {
    this.clock(now);
    if (this.closed || this.flight) return null;
    const ready = [...this.pending.values()]
      .filter(job => job.dueAt <= now)
      .sort((a, b) => a.order - b.order);
    if (!ready.length) return null;
    const job = ready[0];
    this.pending.delete(job.target);
    const op = this.backend.begin(job);
    this.flight = { op, job, uncertain: false };
    this.setTicket(job.token, "WRITING");
    return { op, token: job.token, target: job.target };
  }
  acceptAck(ack) {
    const flight = this.flight;
    if (this.closed || !flight || flight.uncertain) return false;
    const job = flight.job;
    if (ack.op !== flight.op || ack.token !== job.token ||
      ack.lease !== job.lease || ack.scope !== scopeKey(this.scope) ||
      ack.target !== job.target || ack.revision !== job.snapshot.revision ||
      !["OK", "ERROR", "UNKNOWN", "STALE"].includes(ack.outcome)) return false;
    if (ack.outcome === "UNKNOWN") {
      flight.uncertain = true;
      this.setTicket(job.token, "UNKNOWN");
    } else {
      this.finishKnown(ack.outcome === "OK");
    }
    return true;
  }
  finishKnown(committed) {
    const job = this.flight.job;
    if (committed) {
      const previous = this.ackedRevision.get(job.target) ?? -1;
      this.ackedRevision.set(job.target,
        Math.max(previous, job.snapshot.revision));
    }
    this.setTicket(job.token, committed ? "COMMITTED" : "FAILED");
    this.flight = null;
  }
  reconcile() {
    requireThat(this.flight?.uncertain, "NOT_UNCERTAIN");
    const flight = this.flight;
    // This backend's read is authoritative after complete() ended the operation.
    requireThat(!this.backend.operations.has(flight.op), "STILL_RUNNING");
    const record = this.backend.read(this.scope, flight.job.target);
    const committed = record?.token === flight.job.token &&
      record.lease === flight.job.lease &&
      record.snapshot.revision === flight.job.snapshot.revision;
    this.finishKnown(committed);
    return committed ? "COMMITTED" : "NOT_COMMITTED";
  }
  autoDirty(game) {
    requireThat(scopeKey(game.scope) === scopeKey(this.scope), "WRONG_SCOPE");
    return game.revision > (this.ackedRevision.get("auto") ?? -1);
  }
  close() {
    if (this.closed) return;
    for (const job of this.pending.values()) {
      this.setTicket(job.token, "CANCELLED");
    }
    this.pending.clear();
    if (this.flight) this.setTicket(this.flight.job.token, "CANCELLED");
    this.flight = null;
    this.backend.retire(this.scope, this.lease);
    this.closed = true;
  }
}
function fixture(epoch = "epoch-one") {
  const game = new Garden();
  const backend = new MemoryBackend();
  const saves = new SaveCoordinator(backend, game.scope, epoch);
  return { game, backend, saves };
}
function complete(saves, backend, operation, mode = "OK") {
  const ack = backend.complete(operation.op, mode);
  check(saves.acceptAck(ack));
  return ack;
}

// 1. Manual means the accepted click's snapshot, not the later write's live state.
{
  const { game, backend, saves } = fixture();
  game.move("F");
  const manual = saves.request("manual", game, 0, "m-one");
  check(manual.accepted);
  game.move("K");
  const operation = saves.pump(0);
  complete(saves, backend, operation);
  const saved = backend.read(game.scope, "manual:m-one").snapshot;
  eq(saved.state.place, "F");
  eq(saved.state.hasKey, false);
  eq(saved.revision, 1);
  eq(saves.tickets.get(manual.token), "COMMITTED");
  check(saves.autoDirty(game));
  saved.state.place = "E";
  eq(backend.read(game.scope, "manual:m-one").snapshot.state.place, "F");
}
// 2. Debounce coalesces only queued auto jobs and preserves max-wait/order.
{
  const { game, backend, saves } = fixture();
  const first = saves.request("auto", game, 0);
  eq(saves.pump(199), null);
  game.move("F");
  const second = saves.request("auto", game, 200);
  eq(saves.tickets.get(first.token), "SUPERSEDED");
  eq(saves.pending.get("auto").dueAt, 400);
  game.move("K");
  saves.request("auto", game, 390);
  game.move("F");
  saves.request("auto", game, 580);
  eq(saves.pending.get("auto").dueAt, 700);
  eq(saves.pending.size, 1);
  eq(saves.pump(699), null);
  const operation = saves.pump(700);
  complete(saves, backend, operation);
  eq(backend.read(game.scope, "auto").snapshot.revision, 3);
  eq(saves.tickets.get(second.token), "SUPERSEDED");
  check(!saves.autoDirty(game));
}
// 3. A newer change while writing remains dirty; it needs another auto job.
{
  const { game, backend, saves } = fixture();
  saves.request("auto", game, 0);
  const old = saves.pump(200);
  game.move("F");
  const newer = saves.request("auto", game, 210);
  complete(saves, backend, old);
  check(saves.autoDirty(game));
  eq(saves.pump(409), null);
  complete(saves, backend, saves.pump(410));
  check(!saves.autoDirty(game));
  eq(saves.tickets.get(newer.token), "COMMITTED");
}
// 4. Same manual/checkpoint target is bounded; different slots are independent.
{
  const { game, backend, saves } = fixture();
  const a = saves.request("manual", game, 0, "m-one");
  eq(saves.request("manual", game, 0, "m-one").reason, "TARGET_BUSY");
  const b = saves.request("manual", game, 0, "m-two");
  check(a.accepted && b.accepted);
  const op = saves.pump(0);
  eq(saves.pump(0), null);
  eq(saves.request("manual", game, 0, "m-one").reason, "TARGET_BUSY");
  complete(saves, backend, op);
  complete(saves, backend, saves.pump(0));
  eq([...backend.records.keys()].length, 2);
}
// 5. Checkpoint captures world and inventory together; no-key C is rejected.
{
  const { game, backend, saves } = fixture();
  const entry = capture(game, "resume");
  game.move("F");
  game.move("C");
  eq(saves.request("checkpoint", game, 0).reason, "NOT_RECOVERABLE");
  eq(saves.pending.size, 0);
  const fallback = chooseRestart(null, entry);
  eq(fallback.source, "entry-fallback");
  eq(fallback.state.place, "S");
  const good = new Garden();
  good.move("F"); good.move("K"); good.move("F"); good.water(); good.move("C");
  const request = saves.request("checkpoint", good, 0);
  check(request.accepted);
  complete(saves, backend, saves.pump(0));
  const checkpoint = backend.read(good.scope, "checkpoint").snapshot;
  const restart = chooseRestart(checkpoint, entry);
  eq(restart.source, "checkpoint");
  eq(restart.state, {
    place: "C", hasKey: true, keyTaken: true,
    gateOpen: false, seeds: 2, watered: 1
  });
  check(canFinish(restart.state));
  const broken = copy(checkpoint);
  broken.state.hasKey = false;
  eq(chooseRestart(broken, entry).source, "entry-fallback");
  const unknownLayout = copy(checkpoint);
  unknownLayout.layout = "greenhouse-v-next";
  eq(chooseRestart(unknownLayout, entry).source, "entry-fallback");
}
// 6. A confirmed failure does not erase the old record or mark new data saved.
{
  const { game, backend, saves } = fixture();
  saves.request("auto", game, 0);
  complete(saves, backend, saves.pump(200));
  game.water();
  const failed = saves.request("auto", game, 210);
  complete(saves, backend, saves.pump(410), "ERROR");
  eq(saves.tickets.get(failed.token), "FAILED");
  eq(backend.read(game.scope, "auto").snapshot.revision, 0);
  check(saves.autoDirty(game));
}
// 7. UNKNOWN blocks further writes until an authoritative reconciliation.
for (const mode of ["UNKNOWN_BEFORE", "UNKNOWN_AFTER"]) {
  const { game, backend, saves } = fixture();
  const request = saves.request("manual", game, 0, "m-one");
  const operation = saves.pump(0);
  complete(saves, backend, operation, mode);
  eq(saves.tickets.get(request.token), "UNKNOWN");
  saves.request("manual", game, 1, "m-two");
  eq(saves.pump(1), null);
  const expected = mode === "UNKNOWN_AFTER" ? "COMMITTED" : "NOT_COMMITTED";
  eq(saves.reconcile(), expected);
  eq(saves.tickets.get(request.token),
    mode === "UNKNOWN_AFTER" ? "COMMITTED" : "FAILED");
  check(saves.pump(1) !== null);
}
// 8. Ignoring a stale callback is insufficient; backend fencing prevents its write.
{
  const { game, backend, saves: oldSaves } = fixture("epoch-old");
  oldSaves.request("manual", game, 0, "m-one");
  const oldOp = oldSaves.pump(0);
  const fresh = new SaveCoordinator(backend, game.scope, "epoch-new");
  game.move("F");
  fresh.request("manual", game, 1, "m-one");
  complete(fresh, backend, fresh.pump(1));
  const oldAck = backend.complete(oldOp.op, "OK");
  eq(oldAck.outcome, "STALE");
  check(oldSaves.acceptAck(oldAck));
  eq(backend.read(game.scope, "manual:m-one").snapshot.revision, 1);
  eq(oldSaves.tickets.get(oldAck.token), "FAILED");
}
// 9. Callback identity, closing, namespace and unsafe barriers.
{
  const { game, backend, saves } = fixture();
  game.stable = false;
  eq(saves.request("auto", game, 0).reason, "NOT_AT_BARRIER");
  game.stable = true;
  eq(saves.request("manual", game, 0, "../bad").reason, "BAD_MANUAL_SLOT");
  eq(saves.request("auto", new Garden("other", "run-one"), 0).reason,
    "WRONG_SCOPE");
  const request = saves.request("manual", game, 0, "m-one");
  const operation = saves.pump(0);
  const fake = {
    op: operation.op, token: "wrong", lease: saves.lease,
    scope: scopeKey(game.scope), target: "manual:m-one",
    revision: 0, outcome: "OK"
  };
  check(!saves.acceptAck(fake));
  eq(saves.tickets.get(request.token), "WRITING");
  saves.close();
  const late = backend.complete(operation.op);
  eq(late.outcome, "STALE");
  check(!saves.acceptAck(late));
  eq(backend.read(game.scope, "manual:m-one"), null);
  eq(saves.request("auto", game, 1).reason, "CLOSED");
  throws(() => saves.pump(0), /BAD_CLOCK/);
}
// 10. Repeated gameplay/save cycles keep queue and ticket memory bounded.
{
  const { game, backend, saves } = fixture();
  for (let i = 0; i < 160; i++) {
    game.move(game.state.place === "S" ? "F" : "S");
    const now = i * 1000;
    const a = saves.request("auto", game, now);
    check(a.accepted);
    const op = saves.pump(now + 200);
    complete(saves, backend, op);
    eq(backend.read(game.scope, "auto").snapshot.revision, i + 1);
    check(!saves.autoDirty(game));
    check(saves.pending.size <= 4 && saves.tickets.size <= 32);
    eq(backend.operations.size, 0);
    eq(backend.records.size, 1);
  }
}
const demo = fixture("epoch-demo");
demo.game.move("F");
demo.saves.request("auto", demo.game, 0);
demo.game.move("K");
demo.saves.request("auto", demo.game, 120);
demo.game.move("F");
demo.game.water();
demo.game.move("C");
const manual = demo.saves.request("manual", demo.game, 130, "m-one");
const checkpoint = demo.saves.request("checkpoint", demo.game, 140);
complete(demo.saves, demo.backend, demo.saves.pump(140));
complete(demo.saves, demo.backend, demo.saves.pump(140));
complete(demo.saves, demo.backend, demo.saves.pump(320));
console.log(JSON.stringify({
  manual: demo.backend.read(demo.game.scope, "manual:m-one").snapshot.revision,
  checkpoint: demo.backend.read(demo.game.scope, "checkpoint").snapshot.revision,
  auto: demo.backend.read(demo.game.scope, "auto").snapshot.revision,
  live: demo.game.revision,
  autoDirty: demo.saves.autoDirty(demo.game),
  manualStatus: demo.saves.tickets.get(manual.token),
  checkpointStatus: demo.saves.tickets.get(checkpoint.token)
}, null, 2));
console.log("checks=" + checks);
```

### 7.3. Kết quả và cách đọc đúng

Khi chạy, demo cuối in:

```text
{
  "manual": 5,
  "checkpoint": 5,
  "auto": 2,
  "live": 5,
  "autoDirty": true,
  "manualStatus": "COMMITTED",
  "checkpointStatus": "COMMITTED"
}
checks=1197
```

Đây không phải một lỗi cần “sửa” bằng cách gán autoDirty = false. Demo chủ ý không gửi yêu cầu auto mới sau revision 2. Dòng thời gian:

| Mốc dịch vụ | Gameplay hoặc yêu cầu | Điều cần giữ |
| --- | --- | --- |
| 0 ms | Đi S → F, revision 1; yêu cầu auto | Auto đang đợi chụp revision 1 |
| 120 ms | Đi F → K, revision 2; yêu cầu auto | Batch auto đổi sang revision 2, đủ điều kiện lúc 320 |
| Trước 130 ms | Đi K → F, gieo một hạt, đi F → C | Trạng thái sống lên revision 5 |
| 130 ms | Lưu thủ công vào m-one | Snapshot revision 5 cố định |
| 140 ms | Yêu cầu checkpoint | Snapshot checkpoint revision 5 có chìa và luống cây khớp nhau |
| 140 ms | Gọi pump, hoàn tất manual; gọi lại, hoàn tất checkpoint | Auto chưa đủ điều kiện; hai đích khác đã ACK |
| 320 ms | Gọi pump và hoàn tất auto | Chỉ xác nhận revision 2 của ô auto |
| Sau đó | Đọc autoDirty | true vì 5 lớn hơn 2 |

Nếu muốn auto theo kịp, chủ gameplay phải tạo yêu cầu sau thay đổi có ý nghĩa rồi cho nó chạy. Một bản manual mới không tự biến thành auto vì người chơi có thể muốn giữ ô manual ấy trong khi tiếp tục thử những lựa chọn khác.

Nhóm test “newer change while writing” còn kiểm tra trường hợp khác: auto revision 0 đã bắt đầu, gameplay thay đổi, auto revision 1 được xếp tiếp. ACK revision 0 không xóa nhu cầu của revision 1. Khi cả hai lần hoàn tất theo đúng hợp đồng, auto mới sạch.

Con số 1197 là số assertion của bài chạy này, không phải số lỗi đã tìm thấy, độ bao phủ toàn game hay thước đo hiệu năng. Các vòng lặp lặp lại giúp bắt lỗi giới hạn hàng đợi và ticket; không thay thế kiểm thử lưu trữ thật.

## 8. Những quyết định thiết kế đáng bảo vệ và những chỗ chưa giải quyết

### 8.1. Vì sao chụp trước khi xếp hàng?

Nếu job chỉ giữ một hàm “lấy trạng thái hiện tại”, trạng thái của lưu thủ công thay đổi theo độ chậm của backend. Chụp sớm làm ý định kiểm thử được: revision được trả ngay khi accepted.

Đổi lại, snapshot chiếm bộ nhớ và có thể trở nên cũ trước khi ghi. Vì vậy chương trình giới hạn các đích, coalesces auto đang đợi, không gom thêm vô hạn. Với thế giới lớn, có thể serialize theo chunk bất biến hoặc dùng copy-on-write, nhưng phải bảo đảm các chunk cùng một phiên bản logic; chép nhiều phần trong nhiều frame không tự tạo snapshot nhất quán.

### 8.2. Vì sao không coalesce manual và checkpoint giống auto?

Tự lưu đang đợi có nghĩa “hãy bảo vệ tiến trình gần nhất khi có thể”. Thay nó bằng bản mới hơn phù hợp hợp đồng đó. Manual có nghĩa “lưu cú bấm đã chấp nhận vào ô này”. Thay âm thầm nó là đổi yêu cầu.

Checkpoint có thể có nhiều chính sách. Ví dụ này chọn cùng đích đang bận thì từ chối. Gameplay có thể thử lại checkpoint mới sau khi đích rảnh, nhưng phải còn kiểm tra điều kiện và chụp snapshot mới. Không giữ một callback đọc game sống rồi gọi nó sau như thể đó là snapshot cũ.

Nếu sản phẩm cần chấp nhận checkpoint liên tục, hãy thiết kế rõ “chỉ checkpoint mới nhất đang đợi được giữ”, thông báo sự thay thế và đảm bảo bản đã commit trước vẫn còn khôi phục được. Đừng triển khai sự thay thế ấy bằng cách sửa object job đang ghi.

### 8.3. Vì sao namespace không dùng tên hiển thị?

Hai hồ sơ có thể cùng tên; một màn có thể đổi tên bản địa hóa; run cũ có thể dùng cùng phòng “Vườn chính” với run mới. Đích lưu phải dựa trên ID ổn định và phạm vi đủ phân biệt.

Mô hình dùng JSON của mảng ID để tránh nhập nhằng do nối chuỗi, chẳng hạn ghép hai cặp khác nhau cùng tạo một chuỗi không có biên. Nó không tạo quyền truy cập, không che thông tin và không phải một đường dẫn tệp an toàn để dùng nguyên xi. Adapter file thật cần ánh xạ ID sang tên tệp theo chính sách riêng, không nối dữ liệu tùy ý thành đường dẫn.

Tạo một coordinator cho từng widget HUD là sai quyền sở hữu: đóng HUD không được hủy save service của game, và mở HUD thứ hai không được vô tình thay lease của widget thứ nhất. Save service thuộc profile/run đang được điều phối; widget chỉ quan sát trạng thái và gửi ý định.

### 8.4. Vì sao tuần tự hóa writer mà vẫn cần fencing?

Một coordinator không gửi hai lần ghi cùng lúc. Nhưng sau scene đổi, profile đổi hoặc service được dựng lại, tác vụ cũ có thể vẫn đang sống ngoài coordinator. Tuần tự trong một object không đủ cho nhiều vòng đời.

Fencing ở MemoryBackend bảo vệ chính điểm thay bản ghi, không chỉ giao diện. Trong môi trường thật, cách đạt điều này phụ thuộc backend: một worker giữ hàng đợi, giao dịch có kiểm tra generation/version hoặc tên artifact bất biến cùng bước công bố được điều phối. Không gắn nhãn “có lease” trong payload rồi để backend bỏ qua trường ấy.

Không phải cứ có fencing là mọi dữ liệu đều an toàn. Nó không sửa snapshot không nhất quán, không phát hiện tệp hỏng và không bảo đảm thiết bị giữ dữ liệu qua sự cố.

### 8.5. Vì sao UNKNOWN giữ rào cản thay vì lập tức chạy tiếp?

Nếu chưa biết một thao tác có thể còn ghi đích hay không, cho việc mới ghi cùng namespace có thể tạo cạnh tranh thứ tự. Mô hình dùng chính sách thận trọng: một kết quả chưa biết giữ flight, chặn các lần pump mới cho tới đối chiếu dứt điểm.

Nó có thể làm trải nghiệm kém linh hoạt khi backend chậm. Sản phẩm có thể tách rào cản theo ô, dùng artifact bất biến hoặc đưa giao dịch sang dịch vụ lưu riêng. Nhưng khi tăng song song phải chứng minh thứ tự và quyền ghi lại từ đầu, không chỉ bỏ dòng kiểm tra flight.

Đặc biệt, một hộp thoại timeout không nên khuyên người chơi đóng app bằng lời khẳng định “lưu đã hủy” nếu backend không chứng minh hủy. UI nên nói điều ứng dụng biết và cho lựa chọn không phá bản tốt đã có.

## 9. Tích hợp với engine và bộ lưu trữ thật

### 9.1. Lớp adapter cần công bố những gì?

Trước khi thay MemoryBackend, viết một mô tả ngắn:

| Khía cạnh | Câu hỏi phải trả lời |
| --- | --- |
| Thành công | ACK xác nhận nhận buffer, hoàn thành transaction hay một mức bền cụ thể? |
| Thứ tự | Một writer độc quyền, hay nhiều nguồn có thể ghi cùng ô? |
| Thu hồi | Thao tác cũ bị ngăn công bố bằng cách nào khi phiên đổi? |
| Lỗi | Loại nào chứng minh chưa ghi, loại nào còn chưa biết? |
| Đối chiếu | Đọc nào là nguồn quyết định và khi nào đủ để xác nhận token? |
| Khả năng giữ | Dữ liệu có thể bị xóa do quota, người dùng, gỡ app hay chính sách nền tảng không? |
| Đổi phiên bản | Có phân biệt schema, layout và phiên bản trò chơi không? |
| Khôi phục | Đọc vào vùng staging hay sửa thẳng thế giới đang chạy? |
| Ngân sách | Kích thước và thời gian chụp/serialize/ghi có được đo riêng không? |

Nếu chưa trả lời được một ô quan trọng, trạng thái đúng của tính năng là chưa hoàn tất hợp đồng, không phải “cứ gọi await là ổn”.

### 9.2. Godot: chọn dữ liệu và gắn vào vòng cập nhật

Hướng dẫn Saving games của Godot minh họa việc xác định đối tượng cần giữ và serialize dữ liệu được chọn. Dùng tư tưởng chọn dữ liệu đó để tạo DTO; đừng kết luận serialize được từng node là đã có ảnh thế giới nhất quán. Tài liệu cũng chỉ ra cấu hình có thể dùng ConfigFile, giúp tách luồng tùy chọn khỏi tiến trình. [Godot 4.5 — Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html)

Khi dùng FileAccess, kiểm tra việc mở, lỗi ghi, đóng/flush và nơi lưu theo bản xuất mục tiêu. Tài liệu mô tả flush ghi buffer và lưu ý chi phí khi gọi thường xuyên. Điều ấy không thay thế giao thức công bố nguyên tử, sao lưu hay đo sự cố thật. Chương trình của bài không gọi FileAccess và không kiểm thử hệ thống tệp. [Godot 4.5 — FileAccess](https://docs.godotengine.org/en/4.5/classes/class_fileaccess.html)

Một cách ghép lớp ở mức thiết kế:

- Mô hình gameplay công bố trạng thái cuối tick.
- Save service chụp DTO trên luồng có quyền đọc nhất quán.
- Tác vụ serialize/ghi chỉ dùng DTO độc lập.
- Callback quay về service với định danh công việc.
- Adapter hiển thị cập nhật nhãn trạng thái, không sửa revision và không tự quyết định checkpoint.
- Khi thay run, chủ runtime thu hồi writer hoặc hoàn tất rào chắn rồi mới cấp quyền cho vòng đời tiếp theo.

Chưa thử trên engine thì ghi rõ đây là cách phân lớp dự kiến. Đặc biệt, việc engine cho gọi API nào từ worker thread phải kiểm tra trong tài liệu đúng phiên bản, không suy từ ví dụ JavaScript một luồng.

### 9.3. Unity: không biến PlayerPrefs thành một hệ save world đã được chứng minh

PlayerPrefs.Save lưu các preference đã thay đổi. API ấy hữu ích trong phạm vi của nó, nhưng tên Save không tạo ra hợp đồng snapshot thế giới, phiên bản checkpoint hay xác nhận theo từng yêu cầu của bài. Nếu dùng cho tùy chọn, vẫn cần xem xét lúc gọi và phản hồi lỗi phù hợp nền tảng. Không dùng tên hàm làm bằng chứng chống gián đoạn ghi cho toàn bộ tiến trình. [Unity 6000.0 — PlayerPrefs.Save](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playerprefs/save)

Một lớp save tùy biến trong Unity cũng cần các bước chọn dữ liệu, nhất quán mô phỏng và quyền sở hữu writer. Không để mỗi MonoBehaviour tự ghi một phần inventory/world rồi coi thứ tự callback bất kỳ là transaction. Bài không cung cấp adapter Unity đã chạy, không đo hitch và không mô phỏng vòng đời app trên thiết bị.

### 9.4. Trình duyệt: transaction và vòng đời trang khác vòng đời game

Web Storage lưu chuỗi theo cơ chế của nền tảng và có thể từ chối setItem, chẳng hạn khi không thể lưu vì quota hoặc chính sách. WHATWG còn khuyên không giả định có cơ chế khóa cho thao tác đọc–sửa–ghi dùng localStorage giữa các ngữ cảnh. Vì vậy một cặp localStorage đọc rồi tăng revision không tự thành một writer đa tab. [HTML Standard — Web storage](https://html.spec.whatwg.org/multipage/webstorage.html)

Nếu dùng IndexedDB cho dữ liệu có nhiều record liên quan, xác nhận theo transaction và xử lý abort/error. Chọn chính sách durability dựa trên yêu cầu và kiểm tra hỗ trợ thực, không dùng một callback request đơn lẻ để phát nhãn “đã lưu xong”. Draft IndexedDB 3.0 được tham chiếu ở đây là tài liệu đang phát triển, không phải lời hứa mọi trình duyệt có cùng triển khai. [W3C — Indexed Database API 3.0](https://www.w3.org/TR/IndexedDB-3/)

Thông báo visibility thay đổi mô tả khả năng hiển thị của trang, không phải một hợp đồng cho bạn đủ thời gian hoàn thành bất kỳ công việc bất đồng bộ nào trước khi tiến trình bị kết thúc. Dùng mốc vòng đời như một cơ hội bổ sung, không làm nó thành mốc duy nhất bảo vệ cả phiên chơi. [HTML Standard — Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility)

### 9.5. Tính nguyên tử và độ bền không phải cùng một mệnh đề

“Hoặc nhận toàn bộ snapshot, hoặc không nhận” là nguyên tử ở hợp đồng dữ liệu. “Snapshot đã nhận sẽ tồn tại sau loại sự cố X” là độ bền đối với một miền sự cố.

SQLite có tài liệu riêng giải thích atomic commit cùng những giả định về phần cứng và các trường hợp có thể sai. Dẫn tài liệu ấy để hiểu rằng một bảo đảm lưu trữ có cơ chế và điều kiện, không phải để nói backend Map hay một hàm ghi chuỗi tự có cùng bảo đảm. [SQLite — Atomic Commit](https://sqlite.org/atomiccommit.html)

Trong sản phẩm thật, hãy thử fault injection trên dữ liệu thử không nhạy cảm: gián đoạn ở giai đoạn cho phép, lỗi quota hoặc backend giả lập, đọc lại sau khởi động và kiểm tra chọn bản hợp lệ. Quy trình tệp tạm/đổi tên/backup có nhiều chi tiết phụ thuộc nền tảng; đây không phải bài triển khai đầy đủ giao thức ấy.

## 10. Lưu, đổi scene và thoát trò chơi

### 10.1. Đừng chờ lúc cuối mới bắt đầu bảo vệ tiến trình

Một chiến lược hợp lý thường có các mốc ổn định trong phiên, lưu thủ công có ý nghĩa và một lần cố gắng bổ sung khi chuyển nền hoặc thoát. Không thể bảo đảm mọi lần đóng ứng dụng đều đi qua nút menu của bạn.

Giảm cửa sổ mất dữ liệu bằng thiết kế mốc, không bằng cách phát một thông báo chắc chắn không có bằng chứng. Khi game cho tiếp tục trong lúc ghi, nói đúng snapshot nào đã được bảo vệ và cập nhật chỉ báo khi có thay đổi tiếp theo. Nếu hành động quan trọng cần bảo đảm trước khi rời scene, hãy tạo rào cản rõ, không gọi ghi rồi dỡ nguồn dữ liệu ngay.

### 10.2. Một rào cản “lưu rồi về menu” gồm nhiều quyết định

Ví dụ một luồng an toàn về ý nghĩa:

1. Nhận ý định rời run và chặn nhận lại cùng hành động trong khi đang xử lý.
2. Hoàn thành hoặc hủy có chủ đích giao dịch gameplay đang dở.
3. Chụp snapshot tại ranh giới đã công bố.
4. Gửi yêu cầu tới đúng ô tự lưu hoặc exit-save đã thiết kế.
5. Chờ completion phù hợp, cho phép hủy rời menu nếu hợp đồng cho phép.
6. Khi thành công, thực hiện bước rời run; khi lỗi, giữ bản đã có và nêu lựa chọn.
7. Khi kết quả chưa biết, không nói “chưa lưu gì” hoặc “đã lưu hết”; giải quyết writer trước khi chuyển quyền.
8. Sau khi runtime thực sự đổi, vô hiệu hóa input/callback cũ bằng identity của run/epoch.

Không phải trò chơi nào cũng được pause. Trong phiên nhiều người chơi, menu của một người không dừng mô phỏng có thẩm quyền. Chính sách chụp và snapshot server/client cần được thiết kế riêng. Bộ điều phối một người chơi trong bài không làm máy khách có thẩm quyền quyết định tiến trình mạng.

### 10.3. Phản hồi giao diện phải dễ hiểu và có đường xử lý

Gợi ý nhãn ngắn, phải điều chỉnh theo backend thực:

| Trạng thái nội bộ | Cách diễn đạt có thể dùng | Điều không nên ngầm hứa |
| --- | --- | --- |
| QUEUED | Đang chờ lưu vào ô 1 | Đã ghi hoặc chắc chắn sắp xong |
| WRITING | Đang lưu bản lúc đến trạm C | Đã đồng bộ mọi thiết bị |
| COMMITTED | Đã lưu ô 1 theo xác nhận của bộ lưu trữ | Chống mọi sự cố và xóa dữ liệu ngoài ứng dụng |
| FAILED | Chưa lưu được bản mới; bản trước vẫn giữ nguyên theo hợp đồng backend | Mọi lỗi backend đều chắc chắn không ghi |
| UNKNOWN | Chưa xác định kết quả lưu, đang kiểm tra | Đã hủy chắc chắn hoặc đã thành công |
| SUPERSEDED | Bản tự lưu đang chờ đã được thay bằng bản mới hơn | Một bản manual đã thành công |
| CANCELLED | Yêu cầu chưa gửi đã hủy, hoặc quyền phiên đã thu hồi theo hợp đồng | Mọi I/O vật lý ngoài ứng dụng đã dừng |

Nếu không chứng minh bản trước còn nguyên thì đừng dùng nguyên câu “bản trước vẫn giữ nguyên”. Trong chương trình nó đúng ở ERROR vì MemoryBackend được định nghĩa như vậy. Khi ghép backend khác, thông báo phải theo bằng chứng thực của backend đó.

Thông báo cần có chữ hoặc cách truyền thông tin tương đương, không chỉ một biểu tượng đĩa đổi màu. Người chơi cũng cần xem ô nào, thời điểm snapshot hoặc mốc gameplay nào, và lựa chọn thử lại/chọn ô khác/giữ nguyên phiên. Không phát thông báo lặp mỗi frame hoặc mỗi bản tự lưu bị coalesce.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân dễ gặp | Kiểm tra hoặc sửa cụ thể |
| --- | --- | --- |
| Ô thủ công lưu robot ở chỗ đi tới sau cú bấm | Job giữ tham chiếu runtime hoặc chụp lúc ghi | Đi thêm sau accepted nhưng trước pump; kiểm tra DTO giữ place cũ |
| Đứng trên checkpoint làm hàng đợi tăng liên tục | Dùng callback overlap làm hành động một lần | Phân biệt vào vùng với ở trong vùng; khóa target đang bận và xác định điều kiện thử lại |
| Chơi liên tục không bao giờ tự lưu | Debounce bị dời vô hạn | Ghi firstAt riêng, kiểm tra dueAt không vượt firstAt + maxWait |
| Auto vừa báo xong nhưng thay đổi mới mất | ACK cũ xóa dirty toàn cục | So revision được ACK với revision sống của đúng target |
| Checkpoint ở C nhưng không mở được cổng | Chỉ lưu vị trí, hoặc snapshot world/túi khác tick | Kiểm tra hasKey/keyTaken và canFinish ở trạng thái khôi phục |
| Có hạt được gieo mà túi vẫn đủ 3 | Chụp giữa giao dịch, hoặc reset hai phần khác nhau | Xác nhận seeds + watered = 3 cho mỗi snapshot và sau retry |
| Có hai thao tác ghi cùng ô sau scene đổi | Mỗi scene tạo writer mới mà không thu hồi writer cũ | Kiểm tra quyền tại backend, không chỉ bỏ callback; dùng test old lease hoàn tất muộn |
| Timeout rồi bấm lại làm trạng thái khó giải thích | Lỗi chưa biết bị coi như chưa ghi chắc chắn | Giữ UNKNOWN và đối chiếu token theo hợp đồng trước retry |
| Mở một HUD mới làm tác vụ lưu cũ thất bại | UI vô tình làm chủ SaveCoordinator/lease | Đặt service ở chủ profile/run; HUD chỉ subscribe và gửi command |
| Bản từ hồ sơ khác xuất hiện ở cùng tên ô | Khóa thiếu profile/run, dùng tên hiển thị | Dùng ID ổn định đầy đủ và test namespace chéo |
| Memory tăng theo thời gian chơi | Giữ toàn bộ ticket/snapshot đã kết thúc | Giới hạn lịch sử; giữ bản hiện tại và metadata cần dùng, không coi RAM log là journal |
| Nhấn lại cùng ô bị bỏ qua mà không hiểu vì sao | Cùng target bận nhưng UI vẫn giả accepted | Hiển thị target-busy, cho chờ hoặc chọn ô khác, không gửi hàng loạt |
| Snapshot sai định dạng vẫn sửa nửa runtime | Đọc và áp trực tiếp trước validation | Nạp vào staging, xác thực shape/semantics/scope/version rồi mới áp nguyên khối |
| Bản sao để hiển thị sửa luôn nguồn | Backend trả object nội bộ | Kiểm tra sửa kết quả read không đổi record lần đọc sau |
| Kiểm thử pass nhưng bản build vẫn mất save | Chỉ kiểm tra Map, chưa thử backend/vòng đời thật | Báo phạm vi đúng; chạy thêm integration/failure tests trên thiết bị mục tiêu |
| Người chơi không biết bản nào được bảo vệ | Mọi target dùng chung nhãn “đã lưu” | Gắn phản hồi với ô, mốc snapshot và kết quả đã xác nhận |

## 12. Bài thực hành

Các bài độc lập; trừ khi ghi khác, mỗi bài bắt đầu từ fixture mới, quietMs = 200, maxWaitMs = 700, không có thao tác đang ghi và đồng hồ dịch vụ bắt đầu ở 0. Dùng đúng graph S/F/K/C/G/E và quy tắc nhặt chìa khi vào K. Không suy diễn I/O đĩa thật từ kết quả.

### Bài 1 — Hai lần bấm khác nhau có cùng ý nghĩa không?

Robot bắt đầu ở S. Tại thời gian dịch vụ 0, đi tới F rồi yêu cầu manual:m-one. Trước khi gọi pump, đi tới K. Tại 10 ms, yêu cầu auto và cho nó hoàn thành đúng lúc đủ điều kiện.

Hãy chỉ ra revision, place, hasKey trong hai ô sau khi hoàn tất; trạng thái autoDirty cuối cùng là gì? Viết assertion chứng minh manual không bị trạng thái K làm thay đổi. Nêu điều sẽ sai nếu job chỉ giữ tham chiếu game.state.

### Bài 2 — Tính lịch đủ điều kiện, không tính thời gian hoàn tất tưởng tượng

Tự lưu được yêu cầu ở 0, 150, 300, 450 và 600 ms. Không yêu cầu nào đã gửi backend. Mỗi yêu cầu sau chụp revision lớn hơn trước; nội dung không ảnh hưởng phép tính lịch.

Tính dueAt sau từng yêu cầu. Tại 699 và 700 ms, điều gì có thể khẳng định nếu writer rảnh và chủ dịch vụ gọi pump? Có thể khẳng định đã có dữ liệu bền lúc 700 không? Nếu một thao tác manual đang chạy tới 900, auto đủ điều kiện lúc nào và bắt đầu sớm nhất lúc nào trong lịch đó?

### Bài 3 — Đừng hợp nhất ba mốc ACK

Một fixture mới đi S → F, revision 1, yêu cầu auto lúc 0 và bắt đầu ghi lúc 200. Trong khi auto còn chạy, robot đi F → K → F → C, lên revision 4, rồi yêu cầu checkpoint lúc 210. Auto hoàn tất thành công; sau đó checkpoint được pump và hoàn tất.

Không có yêu cầu auto mới. Ghi mốc ACK của auto, revision checkpoint, revision sống và autoDirty. Viết câu thông báo ngắn không gây hiểu nhầm rằng mọi ô đều đã bắt kịp.

### Bài 4 — Checkpoint có tọa độ đúng nhưng không có lối tiếp tục

Từ fixture mới, chụp entry ở S, sau đó đi S → F → C mà không ghé K. Gửi yêu cầu checkpoint. Cho biết accepted/reason và hàng đợi có thêm job không.

Ở một Garden khác cùng scope, đi S → F → K → F, gieo một hạt, đi tới C, rồi lưu checkpoint thành công. Viết chính xác sáu field state khi khôi phục. Nếu hasKey bị sửa thành false nhưng keyTaken vẫn true, chooseRestart trả nguồn nào khi có entry hợp lệ? Nêu vì sao không chỉ tự thêm chìa vào bản hỏng.

### Bài 5 — Một UNKNOWN cần hai kết quả kiểm chứng

Tạo hai fixture độc lập. Mỗi fixture gửi manual:m-one ở revision 0 rồi bắt đầu ghi. Fixture A hoàn tất giả lập với UNKNOWN_BEFORE, fixture B với UNKNOWN_AFTER. Trong cả hai, thử xếp manual:m-two và gọi pump trước reconcile.

Lập bảng trạng thái ticket m-one trước reconcile, khả năng pump, kết quả reconcile và ticket cuối. Mô tả điều kiện khiến phép đọc không thấy token ở backend thật vẫn chưa đủ để kết luận NOT_COMMITTED.

### Bài 6 — Thử stale writer và giới hạn trạng thái

Thiết kế test có đủ các bước:

1. Coordinator epoch-old gửi manual:m-one tại revision 0, chưa hoàn tất.
2. Tạo coordinator epoch-new trên cùng backend và scope; đi S → F, lưu manual:m-one revision 1 thành công.
3. Cho thao tác cũ hoàn tất với mode OK.
4. Kiểm tra record không lùi về revision 0.
5. Thực hiện 160 chu kỳ tự lưu hoàn tất, kiểm tra hàng đợi, số operation và lịch sử ticket có giới hạn.

Hãy viết các giá trị kỳ vọng, phân biệt vai trò lease với token và nêu ít nhất hai kiểm thử bổ sung bắt buộc trước khi nói tính năng hoạt động trên thiết bị mục tiêu.

<details>
<summary>Đáp án và gợi ý đối chiếu sáu bài</summary>

**Bài 1.** Đi F tạo revision 1; manual lưu place F, hasKey false, revision 1. Đi K tạo revision 2; auto lúc 10 đủ điều kiện lúc 210 và lưu place K, hasKey true, revision 2. Sau ACK auto 2, revision sống cũng 2 nên autoDirty false. Có thể kiểm tra record manual revision/place/key lần nữa sau ACK auto. Nếu dùng tham chiếu runtime thì manual có thể thành K hoặc một trạng thái còn muộn hơn, làm ý định cú bấm phụ thuộc tốc độ ghi.

**Bài 2.**

| Yêu cầu lúc, ms | dueAt sau yêu cầu, ms |
| --- | --- |
| 0 | 200 |
| 150 | 350 |
| 300 | 500 |
| 450 | 650 |
| 600 | 700 |

Lúc 699 chưa đủ điều kiện. Lúc 700, nếu writer rảnh và pump được gọi, một job auto có thể bắt đầu. Chưa có completion, chưa nói được mức bền nào. Nếu manual còn chạy tới 900 thì auto vẫn đủ điều kiện từ 700 nhưng chưa bắt đầu; trong lịch đã cho, sớm nhất là lần pump ở 900 sau khi manual đã được xử lý ACK. Nếu chủ dịch vụ gọi muộn hơn thì auto bắt đầu muộn hơn. Không đẩy maxWait lên 900 chỉ vì có I/O đang chạy.

**Bài 3.** Auto ACK ở revision 1, checkpoint lưu revision 4, runtime revision 4, autoDirty true. Một nhãn phù hợp là “Checkpoint tại C đã được bộ lưu trữ xác nhận; bản tự lưu hiện có còn ở revision 1.” Trong UI sản phẩm thường dùng mốc gameplay/thời điểm dễ hiểu thay vì số revision nội bộ, nhưng không được nói “mọi tiến trình mới nhất đã tự lưu”.

**Bài 4.** Checkpoint tại C0 bị từ chối với NOT_RECOVERABLE và pending không thêm job. Bản đúng có place C, hasKey true, keyTaken true, gateOpen false, seeds 2, watered 1. Bản có hai field chìa mâu thuẫn không hợp lệ; chọn entry-fallback khi entry hợp lệ. Tự thêm chìa là chính sách sửa dữ liệu chưa được người thiết kế phê duyệt, có thể phá progression hay che lỗi snapshot. Bài chọn fallback đã biết thay vì đoán ý định từ bản hỏng.

**Bài 5.**

| Fixture | Ticket trước đối chiếu | Pump việc mới trước đối chiếu | reconcile | Ticket cuối m-one |
| --- | --- | --- | --- | --- |
| A: UNKNOWN_BEFORE | UNKNOWN | Bị chặn | NOT_COMMITTED | FAILED |
| B: UNKNOWN_AFTER | UNKNOWN | Bị chặn | COMMITTED | COMMITTED |

Các yêu cầu cho m-two vẫn có thể được xếp khi target rảnh, nhưng writer không gửi tiếp trước reconcile. Trong backend thật, nếu thao tác ghi còn đang chạy hoặc read có thể trả dữ liệu cũ, không thấy token chưa đủ chứng minh chưa commit. Cần trạng thái giao dịch hoặc phép đọc có đảm bảo tương ứng. Không gọi reconcile của mô hình như một thuật toán giải quyết mọi timeout mạng.

**Bài 6.** Thao tác epoch-old trả STALE do lease của nó không còn là lease hiện hành. Epoch-new giữ bản revision 1; ACK STALE không được đánh dấu COMMITTED. Token giúp nhận diện yêu cầu; backend lease mới là rào cản ngăn thao tác cũ thay record tại điểm công bố. Bỏ qua callback mà không chặn backend là chưa đủ.

Với từng chu kỳ hoàn tất tuần tự, pending rỗng sau pump/completion, operations bằng 0, tickets không quá 32; chỉ dùng một ô auto thì backend giữ một record auto cho namespace đó, ngoài các ô khác đã được tạo bởi test. Không dùng tổng backend.records bằng 1 nếu trước đó test đã lưu manual.

Kiểm thử bổ sung có thể gồm: lỗi quota/ghi của adapter thật và giữ bản trước; đọc lại sau khởi động thật; đổi profile/scene trong lúc ghi; gián đoạn ở các pha công bố trên dữ liệu thử; layout/schema không tương thích; kiểm tra thông báo bằng bàn phím/tay cầm và đầu ra phi thị giác thực. Một test Map hoặc một checksum không chứng minh tất cả các tình huống đó.

</details>

## 13. Câu hỏi tự kiểm tra

Trả lời bằng hợp đồng và một lịch cụ thể, không chỉ bằng tên thư viện:

1. Vì sao “đã nhận yêu cầu” và “đã ghi xong” phải là hai trạng thái khác nhau?
2. Tại sao một snapshot manual bất biến có thể hợp lệ dù runtime đã tiến thêm?
3. Giới hạn maxWait của debounce bảo đảm điều gì và không bảo đảm điều gì?
4. Khi auto đang ghi bản cũ, điều gì giúp thay đổi mới không bị coi là đã lưu?
5. Bỏ callback cũ có đủ ngăn stale writer làm lùi bản ghi không?
6. Trong điều kiện nào có thể đối chiếu UNKNOWN thành NOT_COMMITTED?
7. Vì sao checkpoint cần giữ world và inventory theo cùng hợp đồng khôi phục?
8. Có thể kết luận điều gì sau khi toàn bộ assertion JavaScript pass, và điều gì vẫn phải thử trên bản build?

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Accepted chỉ xác nhận đã vào bộ điều phối.** Job còn chờ, đang ghi, lỗi hoặc UNKNOWN; completion khớp hợp đồng backend mới cập nhật mốc đã xác nhận của đúng đích. Vì thế không báo thành công ngay sau request.
2. **Manual lưu mốc có chủ đích, không nhất thiết là runtime mới nhất lúc I/O xong.** Snapshot bất biến gắn với cú bấm đã chấp nhận; runtime tiến thêm không làm snapshot sai. Thay đổi sau đó vẫn cần yêu cầu lưu phù hợp.
3. **maxWait chỉ giới hạn dời dueAt do debounce.** Nó không làm writer rảnh, không gọi pump, không đặt hạn completion hay độ bền. Auto đủ điều kiện 700 ms nhưng có thể chỉ bắt đầu sau manual ở 900 ms trong lịch bài 2.
4. **Revision và ACK riêng của auto giữ khoảng chênh lệch.** ACK auto 2 khi runtime 5 khiến autoDirty còn true; cần yêu cầu auto mới cho trạng thái muốn giữ. ACK manual/checkpoint 5 không thay ACK auto.
5. **Không đủ: callback và quyền công bố backend là hai ranh giới khác nhau.** Bỏ callback bảo vệ RAM nhưng I/O cũ vẫn có thể thay record. Mô hình so lease tại complete để từ chối STALE; adapter thật phải thực thi rào cản tương đương.
6. **Chỉ khi operation cũ đã dứt điểm và phép đối chiếu đủ thẩm quyền.** Ví dụ cho complete kết thúc việc và read đọc nguồn tức thời nên thiếu token có thể là NOT_COMMITTED. Read cũ hoặc operation còn chạy thì giữ UNKNOWN, không suy từ sự vắng mặt.
7. **Khả năng tiếp tục phụ thuộc quan hệ giữa các phần.** C cần chìa trong túi khớp keyTaken, hạt còn lại khớp luống đã gieo; snapshot lệch tick có thể mất/nhân đồ hoặc mắc kẹt. Bản lỗi dùng fallback được định nghĩa, không đoán cách sửa.
8. **Assertion pass xác nhận lịch và bất biến trong miền bộ nhớ đã thử.** Nó chưa chứng minh I/O thật, công bố nguyên tử, độ bền hay thông báo dùng được. Cần adapter failure tests, đọc sau khởi động và kiểm tra UI/đầu ra hỗ trợ thực trên bản build mục tiêu.

</details>

Không cần thuộc lòng mọi field trong chương trình. Điều quan trọng là tự chỉ ra được nơi chụp trạng thái, nơi quyết định quyền ghi, nơi nhận bằng chứng hoàn tất và nơi giao diện biến bằng chứng ấy thành lời nói với người chơi.

## 14. Checklist nghiệm thu

Một buổi tích hợp có ích nên tạo ra các bằng chứng nhỏ sau. Chỉ đánh dấu khi có artifact hoặc test tương ứng; chưa chạy adapter thật thì để trống các dòng yêu cầu bản build:

- [ ] Vẽ sơ đồ ai sở hữu save service, ai chỉ gửi yêu cầu, ai thực sự ghi backend.
- [ ] Lập bảng cho từng loại lưu: trigger, snapshot time, target, quy tắc gộp và kết quả khi đang bận.
- [ ] Ghi rõ danh sách dữ liệu giữ/đặt lại/tính lại của checkpoint, kèm một ca chìa khóa qua đường một chiều.
- [ ] Kiểm tra trace có request, captured revision, target, writer generation và kết quả xác nhận, không ghi dữ liệu cá nhân không cần thiết.
- [ ] Chạy một ca thay đổi gameplay trong lúc đang ghi; ACK cũ không làm sạch thay đổi mới.
- [ ] Chạy một ca I/O cũ trả về sau khi service thay vòng đời; cả RAM lẫn backend đều không bị lùi.
- [ ] Chạy một ca lỗi chắc chắn, một ca chưa biết và một phép đối chiếu đủ thẩm quyền.
- [ ] Thử một lần mở lại nguyên mẫu và đối chiếu dữ liệu qua adapter thật, thay vì chỉ xem dòng log “saved”.
- [ ] Kiểm tra cách hiển thị chờ/lưu/lỗi/chưa biết có thông tin chữ hoặc kênh tương đương, không chỉ màu.
- [ ] Ghi trong tài liệu ranh giới chưa làm: không biến kiểm thử bộ nhớ thành chứng nhận độ bền hoặc đồng bộ đa người chơi.
- [ ] Chạy manual ở F rồi đi K trước pump: record vẫn ở F; lịch debounce 0/150/300/450/600 ms cho dueAt cuối 700, không coi đó là thời điểm lưu bền.
- [ ] Chạy 160 chu kỳ tự lưu hoàn tất: pending trở về rỗng, operations bằng 0, tickets không quá 32 và chỉ một record auto trong namespace này.

Nếu nguyên mẫu mới có RAM backend, hãy gọi nó đúng là nguyên mẫu điều phối. Phần này vẫn có giá trị: nó cho phép bạn sửa những lỗi ý nghĩa và thứ tự trước khi trộn thêm filesystem, engine, nền tảng và giao diện thật.

## 15. Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu khi soạn bài. Các số liệu, sơ đồ, graph khu vườn và chương trình là mô hình tự xây dựng của bài, không phải benchmark hoặc bảo đảm do các nguồn này cấp. Khóa phiên bản engine và kiểm tra hành vi nền tảng mục tiêu trước khi dùng API.

1. [Godot 4.5 — Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html): chọn dữ liệu cần giữ, serialize và phân biệt cấu hình với dữ liệu save.
2. [Godot 4.5 — FileAccess](https://docs.godotengine.org/en/4.5/classes/class_fileaccess.html): mở, đọc, ghi, đóng và flush; không thay thế kiểm thử giao thức snapshot của dự án.
3. [Unity 6000.0 — PlayerPrefs.Save](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playerprefs/save): lưu các preference đã sửa; chỉ dùng trong phạm vi API công bố.
4. [W3C — Indexed Database API 3.0](https://www.w3.org/TR/IndexedDB-3/): transaction completion, abort và durability hint; bản tham chiếu là Working Draft.
5. [WHATWG — Web storage](https://html.spec.whatwg.org/multipage/webstorage.html): semantics lưu chuỗi, lỗi lưu và giới hạn giả định về khóa giữa các ngữ cảnh.
6. [WHATWG — Page visibility](https://html.spec.whatwg.org/multipage/interaction.html#page-visibility): tín hiệu hiển thị của trang, không phải bảo đảm thời gian hoàn tất công việc lưu khi process kết thúc.
7. [SQLite — Atomic Commit](https://sqlite.org/atomiccommit.html): hiểu cơ chế, giả định và miền sự cố của tính nguyên tử thay vì suy nó từ tên một hàm ghi.
