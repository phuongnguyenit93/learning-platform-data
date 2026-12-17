# Sử dụng sự kiện, thông điệp và callback trong tương tác

> **Trọng tâm bài học:** đặt ranh giới rõ giữa yêu cầu tương tác, kết quả do luật xác nhận và phản ứng của các hệ thống quan sát. **Nguyên tắc cốt lõi:** sự kiện truyền đạt điều đã được ghi nhận, còn callback phải tuân theo thời điểm và vòng đời của đúng chủ sở hữu; một hiệu ứng hoàn tất không được cấp lại phần thưởng.

## Mục tiêu học tập

- Phân biệt yêu cầu hành động, sự kiện kết quả và callback bằng quyền quyết định mà mỗi loại mang theo.
- Chọn lời gọi trực tiếp, phát sự kiện hoặc đưa thông điệp vào hàng chờ theo quan hệ giữa các thành phần.
- Mô tả thời điểm xử lý, dữ liệu và vòng đời của một kết nối sự kiện.
- Tách cập nhật luật chơi khỏi hoạt ảnh, âm thanh và callback hoàn tất trình bày.
- Kiểm tra trường hợp đăng ký trùng, gọi lồng, tháo kết nối và callback đến sau khi đổi cảnh.

Một thao tác giao hàng có thể khiến điểm số thay đổi, giao diện cập nhật, nhân vật phát hoạt ảnh, âm thanh vang lên và phần hướng dẫn chuyển bước. Nếu hàm xử lý nút bấm gọi trực tiếp cả năm hệ thống rồi chờ chúng hoàn tất, một thay đổi ở phần trình bày dễ làm ảnh hưởng tới luật chơi. Ngược lại, nếu mọi thành phần đều phát những thông điệp không có hợp đồng, nhóm sẽ khó biết ai thật sự quyết định kết quả.

Bài học này dùng các tương tác cục bộ trong game để làm rõ ba công cụ: **thông điệp mang dữ liệu**, **sự kiện diễn đạt một điều đã xảy ra** và **callback là hàm được giao cho thành phần khác gọi theo một hợp đồng**. Mục tiêu không phải biến mọi lời gọi hàm thành một hệ thống thông điệp, mà là đặt ranh giới thích hợp giữa yêu cầu, quyết định của luật và phản ứng của những hệ thống phụ thuộc.

## 1. Ba công cụ không nằm trên cùng một trục phân loại

### 1.1. Thông điệp nói về dữ liệu được chuyển giao

**Thông điệp** là một gói dữ liệu có cấu trúc được truyền từ nơi tạo tới nơi nhận. Nó có thể mang một yêu cầu, một kết quả hoặc một sự kiện. Một thông điệp không nhất thiết đi qua mạng, không nhất thiết nằm trong hàng chờ và cũng không bắt buộc phải được xử lý bất đồng bộ.

Ví dụ một yêu cầu trong bộ nhớ của game:

```json
{
  "sessionId": "S1",
  "commandId": "S1/c2",
  "type": "take"
}
```

Thông điệp này chưa chứng minh kiện hàng đã được lấy. Nó chỉ nói rằng một bên muốn thực hiện hành động `take` trong phiên `S1`. Hệ thống luật còn phải kiểm tra vị trí, trạng thái kiện hàng và việc phiên đã kết thúc hay chưa.

Phần lớn giá trị của một thông điệp đến từ **hợp đồng**, không phải từ việc nó được viết bằng JSON. Một object JavaScript trong bộ nhớ cũng có thể là thông điệp; JSON chỉ là một cách biểu diễn để lưu hoặc truyền nó. Với game chạy trong một tiến trình, không nên thêm bước tuần tự hóa rồi phân tích JSON cho mọi sự kiện nếu không có nhu cầu thực tế.

### 1.2. Sự kiện nói về ý nghĩa của điều được thông báo

Trong phần luật của bài này, **sự kiện kết quả** là một sự việc đã được hệ thống có thẩm quyền xác nhận, chẳng hạn:

- `player.moved`: vị trí mới đã được chấp nhận.
- `parcel.picked`: kiện hàng đã chuyển sang trạng thái đang mang.
- `parcel.delivered`: việc giao hàng và điểm thưởng đã được ghi nhận.

Cách đặt tên theo kết quả giúp phân biệt với `move`, `take` và `deliver`, là các yêu cầu có thể bị từ chối.

Từ “event” trong một engine hoặc API có phạm vi rộng hơn quy ước nghiệp vụ này. Chẳng hạn sự kiện nhấn nút chỉ xác nhận rằng giao diện nhận được thao tác, không xác nhận rằng người chơi đủ điều kiện nhận thưởng. Vì thế khi đọc tên `pressed`, `clicked` hay `input`, cần hỏi thêm **sự kiện này chứng minh điều gì và chưa chứng minh điều gì**.

Một ví dụ nối hai ranh giới:

| Ranh giới | Thông tin nhận được | Điều không được suy ra |
| --- | --- | --- |
| Thiết bị → hệ thống đầu vào | Phím tương tác vừa được nhấn | Người chơi đang đứng đúng vị trí |
| Giao diện → luật | Yêu cầu giao hàng đã được đưa vào hàng chờ | Hàng đã được giao |
| Luật → các hệ thống quan sát | `parcel.delivered` với điểm mới | Hoạt ảnh giao hàng đã phát xong |
| Hoạt ảnh → lớp trình bày | Callback báo chuyển động minh họa đã xong | Cần cộng thêm điểm một lần nữa |

Sự kiện không tự tạo ra sự thật. Giá trị xác nhận của nó phụ thuộc vào **nơi phát**, **điều kiện phát** và **thứ tự so với việc ghi trạng thái**.

### 1.3. Callback nói về cách một hàm được gọi

**Callback** là một hàm được truyền hoặc đăng ký để một thành phần khác gọi tại thời điểm đã thỏa thuận. Hàm nhận tín hiệu, hàm xử lý nút bấm và hàm được gọi khi hoạt ảnh hoàn tất đều là các dạng callback.

Callback không đồng nghĩa với bất đồng bộ:

```javascript
function visitItems(items, callback) {
  for (const item of items) callback(item);
}

visitItems(["hạt", "nước"], item => console.log(item));
```

Ở đây callback chạy ngay trong lời gọi `visitItems`. Một API khác có thể giữ callback để gọi sau nhiều khung hình. Thời điểm đó là thuộc tính của API, không phải thuộc tính tự có của từ “callback”. Tài liệu [Node.js về Events](https://nodejs.org/api/events.html) là một ví dụ cụ thể: listener của `EventEmitter` được gọi đồng bộ theo thứ tự đăng ký. Không được suy từ đó rằng mọi signal hoặc event bus của mọi engine có cùng quy tắc.

Listener của một sự kiện là callback; dữ liệu truyền cho callback có thể là một thông điệp. Ba khái niệm có thể cùng xuất hiện trong một tương tác mà không thay thế cho nhau.

## 2. Chọn cơ chế theo loại phụ thuộc

### 2.1. Lời gọi trực tiếp vẫn là lựa chọn tốt khi hợp đồng rõ

Nếu luật cần biết một ô có đi vào được hay không, một lời gọi như `board.canEnter(cell)` có thể rõ hơn việc phát `CanEnterRequested`, chờ một listener ghi kết quả vào một biến dùng chung, rồi tìm xem listener nào trả lời.

Dùng lời gọi trực tiếp khi:

- Bên gọi biết rõ cộng tác viên có trách nhiệm trả lời.
- Cần một kết quả ngay để hoàn tất quyết định.
- Quan hệ này thực sự là một phần của kiến trúc, không phải phụ thuộc tình cờ vào hiệu ứng.

Lời gọi trực tiếp không nhất thiết là thiết kế kém. Vấn đề là gọi nhầm thành phần hoặc để một quyết định quan trọng phụ thuộc vào thứ tự phản ứng không được mô tả.

### 2.2. Sự kiện thích hợp cho các phản ứng độc lập sau xác nhận

Sau khi luật đã ghi việc giao hàng, HUD có thể hiển thị điểm mới, âm thanh có thể chọn tín hiệu phù hợp và hướng dẫn có thể ghi nhận rằng người chơi đã thực hiện được thao tác. Những bên này không cần trở thành tham số bắt buộc của hàm cộng điểm.

Điều kiện quan trọng là **mỗi phản ứng không được sửa lại kết quả nghiệp vụ của sự kiện gốc**. HUD không cộng điểm; âm thanh không xóa kiện hàng; hoạt ảnh không quyết định thắng. Nếu một bước bắt buộc để xác nhận giao dịch, bước đó phải nằm trong quy trình quyết định trước khi sự kiện hoàn tất được phát.

Godot cung cấp signal để các node phản ứng mà không cần giữ tham chiếu trực tiếp tới nhau; có thể xem ví dụ chính thức trong [Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html). Đây là công cụ giảm một loại phụ thuộc, không phải lý do để đặt mọi quy tắc vào những listener rải rác.

### 2.3. Hàng chờ giúp chọn thời điểm xử lý

Đưa một thông điệp vào hàng chờ cho phép nơi nhận xử lý ở một điểm xác định, chẳng hạn đầu bước mô phỏng. Nó hữu ích khi cần:

- Gom yêu cầu đầu vào rồi áp dụng trong pha luật.
- Không sửa danh sách đối tượng ngay giữa lúc đang duyệt danh sách ấy.
- Tách công việc sinh yêu cầu khỏi công việc áp dụng yêu cầu.
- Giới hạn số thông điệp được xử lý trong một bước theo một chính sách cụ thể.

Đánh đổi là trạng thái có thể đã thay đổi trước khi yêu cầu tới lượt. Vì vậy phải kiểm tra điều kiện **khi xử lý**, không chỉ khi bấm nút. Chương [Event Queue của Robert Nystrom](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown) phân tích việc tách thời điểm gửi và thời điểm xử lý; thiết kế hàng chờ trong ví dụ dưới đây là một lựa chọn riêng cho bài học.

| Nhu cầu | Cơ chế khởi đầu hợp lý | Hợp đồng phải làm rõ |
| --- | --- | --- |
| Kiểm tra điều kiện trong một quyết định luật | Lời gọi trực tiếp | Ai trả lời và có được thay đổi trạng thái không |
| Thông báo kết quả cho HUD, âm thanh | Sự kiện sau xác nhận | Payload có đủ dữ kiện, ai được quan sát |
| Áp dụng đầu vào ở đầu bước mô phỏng | Hàng chờ yêu cầu | Thứ tự, thời điểm kiểm tra, giới hạn hàng chờ |
| Tiếp tục phần trình bày khi hiệu ứng hoàn tất | Callback hoàn tất | Có thể hủy không, có thể gọi trùng không, phiên nào sở hữu |
| Tra cứu trạng thái hiện tại | Hàm đọc trạng thái | Đây là ảnh hiện tại hay dữ kiện tại thời điểm sự kiện |

Không nên dùng event bus toàn cục để thay thế tất cả quan hệ trong bảng. Một bus có phạm vi phiên hoặc cảnh thường dễ quản lý hơn một kênh duy nhất tồn tại suốt ứng dụng.

## 3. Hợp đồng của sự kiện gồm cả dữ liệu và thời gian

### 3.1. Tên sự kiện chưa đủ

Một hợp đồng có thể ngắn nhưng cần trả lời được các câu hỏi sau:

| Thành phần | Ví dụ quyết định cho `parcel.delivered` |
| --- | --- |
| Nguồn phát | Bộ luật của đúng phiên chơi |
| Điều kiện phát | Đang mang kiện, ở cổng, phiên chưa kết thúc |
| Thời điểm phát | Sau khi ghi trạng thái giao hàng và điểm |
| Mã liên hệ | `sessionId`, `commandId`, `eventId` |
| Dữ liệu | Ảnh trạng thái ngay sau hành động, không phải tham chiếu đối tượng có thể sửa |
| Người nhận | HUD và lớp trình bày của phiên đó |
| Thứ tự | Theo thứ tự lệnh đã xử lý trong một bước |
| Lỗi listener | Thu thập lỗi trình bày; không hoàn tác phần luật đã xác nhận |
| Vòng đời | Tháo kết nối khi người nhận rời cảnh |

Không cần mang mọi trường này vào mọi tín hiệu đơn giản. Cần đủ để loại bỏ hiểu nhầm ở ranh giới đang thiết kế. Ví dụ `sessionId` có ích khi callback có thể đến sau lần chơi lại; một hàm nội bộ dùng ngay rồi bỏ có thể không cần một hệ thống mã phức tạp.

### 3.2. Payload là ảnh sự việc, không phải con trỏ để sửa thế giới

Nếu phát `event.player = player`, rồi người nghe sửa `player.score`, các bên đã dùng cùng một tham chiếu để thay đổi trạng thái. Thậm chí một listener chỉ giữ tham chiếu để đọc sau cũng có thể thấy vị trí của nhiều bước sau, không phải vị trí khi sự kiện xảy ra.

Có ba cách cần phân biệt:

- **ID:** gửi `playerId`; người nhận tra cứu trạng thái hiện tại khi cần. Phải chấp nhận đối tượng có thể đã bị xóa.
- **Ảnh dữ kiện:** gửi vị trí, điểm hoặc trạng thái sau hành động để diễn đạt đúng sự việc đã xảy ra.
- **Tham chiếu có quyền kiểm soát:** chỉ dùng khi API thực sự cho phép và vòng đời được bảo đảm; không mặc định an toàn chỉ vì nó tiện.

Ví dụ bài học dùng các ảnh trạng thái chỉ chứa giá trị nguyên thủy và được đóng băng. Nếu đổi sang cấu trúc lồng có mảng hoặc object bên trong, `Object.freeze` ở lớp ngoài không tự làm bất biến toàn bộ cây dữ liệu. Khi ấy phải thiết kế việc sao chép, đóng băng hoặc quyền sở hữu sâu hơn một cách rõ ràng.

### 3.3. Đồng bộ và hoãn xử lý phải được gọi đúng tên

Sự kiện đồng bộ có thể gọi listener trước khi hàm phát trả về. Nếu listener lại gọi trực tiếp thao tác đang phát sự kiện, ta có **gọi lồng**: bước xử lý mới chen vào giữa bước cũ.

Trong trình duyệt, [MDN về `dispatchEvent()`](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent) mô tả các listener được gọi đồng bộ. Một listener chạy lâu có thể kéo dài chính lời gọi phát sự kiện. Chuyển một hàm thành listener không làm công việc của nó tự chạy ở luồng nền.

Một quy tắc dễ kiểm tra cho nguyên mẫu:

1. Chụp danh sách yêu cầu có mặt lúc bắt đầu `tick`.
2. Áp dụng luật cho danh sách ấy.
3. Phát các sự kiện đã xác nhận.
4. Yêu cầu mới phát sinh từ listener ở bước 3 chỉ được xét ở `tick` sau.

Quy tắc này không tạo ra chạy song song. Nó tạo ra ranh giới pha ổn định trên cùng một luồng thực thi.

```mermaid
flowchart TD
    A["Đầu vào hoặc kịch bản gửi yêu cầu"] --> B["Hàng chờ của phiên"]
    B --> C["Chụp batch khi bắt đầu tick"]
    C --> D["Kiểm tra luật trên trạng thái hiện tại"]
    D --> E["Ghi trạng thái hoặc giữ nguyên khi từ chối"]
    E --> F["Tạo sự kiện với ảnh dữ kiện"]
    F --> G["Phát cho các listener còn hiệu lực"]
    G --> H["HUD và phần trình bày phản ứng"]
    G --> I["Yêu cầu mới chờ tick sau"]
    I --> B
    H --> J["Callback hoàn tất chỉ kết thúc hiệu ứng"]
```

### 3.4. Lỗi người nghe không có một chính sách chung cho mọi hệ thống

Có nơi cần dừng ngay khi callback lỗi để phát hiện lỗi lập trình; có nơi cần báo lỗi của một hiệu ứng và vẫn cho những người nghe khác nhận sự kiện. Phải chọn chính sách theo vai trò, không gói mọi đoạn mã vào `try/catch` rồi bỏ qua.

Trong ví dụ, listener là các phản ứng **sau khi luật đã cập nhật**. Dispatcher thu thập lỗi để bên điều phối nhìn thấy và tiếp tục gọi những listener khác. Không dùng cách này để xác nhận giao dịch, kiểm tra quyền hoặc thực hiện nhiều thay đổi luật phụ thuộc nhau. Nếu một bước là bắt buộc để giao hàng hợp lệ, không đặt nó vào listener tùy chọn rồi tiếp tục khi nó lỗi.

Dispatcher tự viết cũng không mặc nhiên có cùng quy tắc lỗi với DOM `EventTarget` hay `EventEmitter`. Khi thay bằng API engine, hãy đọc lại các bảo đảm của API ấy thay vì giữ suy đoán từ tên `emit`.

## 4. Kết nối và callback có vòng đời riêng

### 4.1. Mỗi lần đăng ký cần có nơi tháo

Một HUD được mở lại mười lần nhưng không tháo listener cũ có thể phát cùng hiệu ứng nhiều lần, giữ tham chiếu tới cảnh không còn dùng và cập nhật một màn hình đã bị bỏ. “Chỉ đăng ký một lần trong hàm mở” không giải quyết được vấn đề nếu hàm mở chạy lại.

Cách làm dễ rà soát:

- Hàm đăng ký trả về một hàm `off` hoặc một handle kết nối.
- Đối tượng sở hữu giữ các handle ấy.
- Khi đóng đối tượng, nó tháo tất cả kết nối thuộc mình.
- Tháo hai lần không gây lỗi.
- Không xóa kết nối của đối tượng khác để xử lý việc mình bị đăng ký trùng.

Với DOM, việc tháo listener cần khớp đúng định danh hàm và cờ capture; truyền một hàm mũi tên mới có cùng nội dung không phải cùng listener. Xem [MDN về `removeEventListener()`](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener). Với API khác, phải dùng cách nhận diện kết nối mà API đó quy định.

### 4.2. Tháo listener không tự hủy công việc đã được tạo

Giả sử listener nhận `parcel.delivered` rồi giao cho hệ thống hoạt ảnh một callback hoàn tất. Sau đó cảnh đóng và listener bị tháo. Callback đã được tạo vẫn có thể còn nằm trong bộ lập lịch của hoạt ảnh.

Vì vậy cần bảo vệ hai ranh giới khác nhau:

1. **Tháo kết nối:** không nhận sự kiện mới.
2. **Hủy hoặc vô hiệu hóa việc đang chờ:** không để callback cũ tác động vào một chủ sở hữu không còn tồn tại.

Một cờ `active`, token phiên hoặc token tác vụ có thể làm kết quả cũ không còn hiệu lực. Nếu có tài nguyên thật như timer, animation handle, âm thanh hoặc yêu cầu tải, nên dùng cơ chế hủy của chúng khi thích hợp, không chỉ để callback chạy rồi âm thầm bỏ kết quả.

### 4.3. Kết quả đến muộn cần được so với đúng chủ sở hữu

Dùng ID phiên cho biết kết quả thuộc lượt chơi nào. Dùng ID tác vụ cho biết callback nào vẫn là tác vụ đang được chờ. Cờ `done` bảo vệ một callback hoàn tất khỏi việc bị gọi hai lần. Chúng phục vụ những câu hỏi khác nhau:

| Bảo vệ | Câu hỏi trả lời |
| --- | --- |
| `active` | Người nhận còn được phép trình bày không? |
| `sessionId` | Sự việc thuộc đúng lượt chơi này không? |
| `taskId` hoặc generation | Đây có phải công việc mới nhất còn hiệu lực không? |
| `done` | Cùng completion này đã được xử lý chưa? |

Ví dụ dưới đây dùng `active`, `sessionId` và `done`. Nó không có thao tác thay một animation đang chạy bằng animation mới, nên chưa cần token tác vụ thay thế. Khi thêm cơ chế đó, phải mở rộng hợp đồng, không dùng một cờ chung để đoán nhiệm vụ nào vừa xong.

## 5. Ví dụ hoàn chỉnh: giao kiện với hàng chờ, sự kiện và completion

### 5.1. Luật và phạm vi nguyên mẫu

“Chuyến giao ngắn” có ba vị trí trên một hàng: ô bắt đầu `0`, kệ `1`, cổng `2`. Nhân vật bắt đầu ở `0`, kiện nằm trên kệ, điểm bằng `0`.

- `move` nhận hướng `-1` hoặc `1`, không được đi ra ngoài `0..2`.
- `take` chỉ hợp lệ ở ô `1` và kiện còn trên kệ.
- `deliver` chỉ hợp lệ ở ô `2` khi đang mang kiện.
- Giao thành công đặt điểm thành `10`, đánh dấu kiện đã giao và kết thúc phiên.
- Sau khi kết thúc, mọi yêu cầu tương tác bị từ chối mà không đổi điểm.

Đây là chương trình console tự chứa cho việc học kiến trúc tương tác, không phải game đã có đồ họa, mạng hoặc lưu tiến trình. Completion hoạt ảnh được mô phỏng bằng một hàm gọi thủ công để người học điều khiển chính xác thời điểm đến muộn. Mã không dùng thư viện ngoài.

### 5.2. Hợp đồng xử lý được chọn

- `post` chỉ tạo yêu cầu và trả mã của yêu cầu. Nó không thay đổi thế giới ngay.
- Mỗi `tick` xử lý một batch chụp ở đầu bước theo thứ tự gửi.
- Mỗi yêu cầu tạo đúng một sự kiện trong lần xử lý đó: kết quả được chấp nhận hoặc lý do từ chối.
- Ảnh trạng thái trong từng sự kiện là ảnh ngay sau yêu cầu tương ứng. Khi nhận sự kiện đầu batch, `getState()` có thể đã là trạng thái cuối batch.
- Listener được gọi đồng bộ trong pha phát sự kiện, nhưng không được gọi lồng `tick`.
- `post` từ listener được phép; yêu cầu mới chờ bước sau.
- Dispatcher chỉ dùng listener đồng bộ. Nó không chờ Promise mà listener trả về. Tác vụ bất đồng bộ thật phải có giao thức hoàn tất/hủy riêng.
- Mỗi lần `on` tạo một kết nối riêng. Đăng ký cùng hàm hai lần là hai kết nối, không có tự suy đoán rằng đó là lỗi trùng.

Các bảo đảm “một lần” ở đây chỉ áp dụng cho đường đi trong bộ nhớ của một phiên đang chạy. Chương trình không phải hệ thống giao nhận bền vững; không bảo đảm xử lý đúng một lần khi tiến trình bị dừng, khi phát lại log hay khi nhận yêu cầu qua mạng.

### 5.3. Mã chạy được

Lưu khối sau thành `chuyen-giao.cjs` rồi chạy bằng `node chuyen-giao.cjs` trên môi trường Node.js có sẵn. Đoạn kiểm tra ở cuối là một kịch bản điều phối tự động để minh họa thời điểm; trong game thật, các yêu cầu tương ứng thường đến từ đầu vào của người chơi.

```javascript
"use strict";
const assert = require("node:assert/strict");

function createBus() {
  const buckets = new Map();

  function on(type, handler) {
    if (typeof type !== "string" || !type || typeof handler !== "function") {
      throw new TypeError("Kết nối cần tên và hàm xử lý");
    }
    const slot = { handler, active: true };
    const bucket = buckets.get(type) || [];
    bucket.push(slot);
    buckets.set(type, bucket);

    return function off() {
      if (!slot.active) return;
      slot.active = false;
      const current = buckets.get(type);
      if (!current) return;
      const index = current.indexOf(slot);
      if (index >= 0) current.splice(index, 1);
      if (current.length === 0) buckets.delete(type);
    };
  }

  function dispatch(event) {
    const errors = [];
    // Chụp kết nối cho riêng sự kiện này, không cho cả batch.
    const listeners = [...(buckets.get(event.type) || [])];
    for (const slot of listeners) {
      if (!slot.active) continue;
      try {
        slot.handler(event);
      } catch (error) {
        errors.push({ eventId: event.eventId, error });
      }
    }
    return errors;
  }

  return { on, dispatch };
}

function transition(state, command) {
  const reject = reason => ({ state, type: "command.rejected", reason });
  if (state.ended) return reject("session_ended");

  if (command.type === "move") {
    if (command.delta !== -1 && command.delta !== 1) {
      return reject("bad_direction");
    }
    const x = state.x + command.delta;
    if (x < 0 || x > 2) return reject("outside_board");
    return {
      state: Object.freeze({ ...state, x }),
      type: "player.moved"
    };
  }

  if (command.type === "take") {
    if (state.x !== 1) return reject("not_at_shelf");
    if (state.cargo !== "shelf") return reject("parcel_unavailable");
    return {
      state: Object.freeze({ ...state, cargo: "carrying" }),
      type: "parcel.picked"
    };
  }

  if (command.type === "deliver") {
    if (state.x !== 2) return reject("not_at_gate");
    if (state.cargo !== "carrying") return reject("no_parcel");
    return {
      state: Object.freeze({
        ...state, cargo: "delivered", score: 10, ended: true
      }),
      type: "parcel.delivered"
    };
  }

  return reject("unknown_command");
}

function createGame(sessionId) {
  if (typeof sessionId !== "string" || !sessionId) {
    throw new TypeError("Phiên cần ID không rỗng");
  }
  const bus = createBus();
  const inbox = [];
  let commandSequence = 0;
  let eventSequence = 0;
  let ticking = false;
  let state = Object.freeze({
    sessionId, x: 0, cargo: "shelf", score: 0, ended: false
  });

  function post(type, delta) {
    if (typeof type !== "string" || !type) {
      throw new TypeError("Yêu cầu cần type không rỗng");
    }
    if (delta !== undefined && typeof delta !== "number") {
      throw new TypeError("delta phải là số hoặc không được truyền");
    }
    const commandId = `${sessionId}/c${++commandSequence}`;
    inbox.push(Object.freeze({ sessionId, commandId, type, delta }));
    return commandId;
  }

  function tick() {
    if (ticking) throw new Error("Không gọi lồng tick");
    ticking = true;
    try {
      const batch = inbox.splice(0);
      const events = [];
      for (const command of batch) {
        const result = transition(state, command);
        state = result.state;
        events.push(Object.freeze({
          sessionId,
          commandId: command.commandId,
          eventId: `${sessionId}/e${++eventSequence}`,
          type: result.type,
          reason: result.reason || null,
          snapshot: state
        }));
      }
      const errors = [];
      for (const event of events) errors.push(...bus.dispatch(event));
      return { events, errors, state };
    } finally {
      ticking = false;
    }
  }

  // Chỉ công khai đăng ký; người quan sát không có API phát sự kiện luật.
  return { post, tick, on: bus.on, getState: () => state };
}

function createPresentation(game, sessionId) {
  let active = true;
  const lines = [];
  const effects = [];
  const completions = [];
  const types = [
    "player.moved", "parcel.picked", "parcel.delivered", "command.rejected"
  ];
  const canUse = event => active && event.sessionId === sessionId;
  const offs = types.map(type => game.on(type, event => {
    if (!canUse(event)) return;
    const s = event.snapshot;
    lines.push(`${event.type}: x=${s.x}, cargo=${s.cargo}, score=${s.score}`);
  }));

  offs.push(game.on("parcel.delivered", event => {
    if (!canUse(event)) return;
    let done = false;
    // Bộ hoạt ảnh thật sẽ giữ rồi gọi hàm completion này.
    completions.push(function onAnimationFinished() {
      if (done) return "already_done";
      done = true;
      if (!canUse(event)) return "discarded";
      effects.push(`Hoàn tất minh họa ${event.eventId}`);
      // Không cộng điểm hoặc đổi trạng thái kiện ở đây.
      return "played";
    });
  }));

  return {
    lines,
    effects,
    takeCompletion: () => completions.shift() || (() => "empty"),
    dispose() {
      if (!active) return;
      active = false;
      for (const off of offs) off();
      completions.length = 0;
    }
  };
}

const game = createGame("S1");
const view = createPresentation(game, "S1");
const offFollowUp = game.on("parcel.picked", () => {
  // Đây là hai yêu cầu cho tick sau, không phải lời gọi luật chen ngang.
  game.post("move", 1);
  game.post("deliver");
});

game.post("move", 1);
game.post("take");
assert.equal(game.getState().x, 0); // Chưa tick nên chưa di chuyển.
const first = game.tick();
assert.deepEqual(first.events.map(e => e.type), ["player.moved", "parcel.picked"]);
assert.equal(game.getState().x, 1);
assert.equal(game.getState().score, 0);
assert.equal(first.errors.length, 0);

const second = game.tick();
assert.deepEqual(second.events.map(e => e.type), ["player.moved", "parcel.delivered"]);
assert.equal(game.getState().score, 10);
assert.equal(game.getState().ended, true);
assert.equal(view.effects.length, 0); // Chưa chạy completion vẫn đã có điểm.

const finish = view.takeCompletion();
assert.equal(finish(), "played");
assert.equal(finish(), "already_done");
assert.equal(view.effects.length, 1);
assert.equal(game.getState().score, 10);

game.post("deliver");
const lateCommand = game.tick();
assert.equal(lateCommand.events[0].reason, "session_ended");
assert.equal(game.getState().score, 10);

offFollowUp();
view.dispose();
view.dispose(); // Dọn hai lần không làm lỗi.
console.log("PASS: yêu cầu -> luật -> sự kiện -> completion");
```

### 5.4. Đọc dấu vết trước khi thêm engine

| Mốc | Trạng thái có thẩm quyền | Tác dụng trình bày |
| --- | --- | --- |
| Sau hai lần `post` đầu | Vẫn ở `0`, kiện trên kệ, điểm `0` | Chưa có sự kiện kết quả |
| Sau `tick` thứ nhất | Ở `1`, đang mang kiện, điểm `0` | HUD nhận di chuyển và lấy kiện; callback gửi hai yêu cầu mới |
| Sau `tick` thứ hai | Ở `2`, đã giao kiện, điểm `10`, kết thúc | HUD nhận giao hàng; completion đang chờ |
| Gọi completion lần đầu | Không đổi trạng thái game | Ghi một lần kết thúc minh họa |
| Gọi lại cùng completion | Không đổi | Không ghi thêm hiệu ứng |
| Yêu cầu giao sau kết thúc | Không đổi | Nhận lý do từ chối, không có sự kiện giao mới |

Điểm đáng chú ý là `first.events[0].snapshot` vẫn mô tả việc vừa di chuyển tới kệ, dù khi pha phát sự kiện bắt đầu, `game.getState()` đã mô tả trạng thái sau cả việc lấy kiện. Payload giữ nghĩa lịch sử trong phạm vi batch; truy vấn trạng thái trả nghĩa hiện tại. Không dùng lẫn hai nguồn rồi coi sự khác nhau là lỗi ngẫu nhiên của engine.

### 5.5. Vì sao thiết kế như vậy?

1. **Luật tạo kết quả trước phản ứng.** Giao hàng cập nhật kiện, điểm và trạng thái kết thúc trong cùng hàm chuyển. Một lỗi âm thanh không biến lượt giao hợp lệ thành chưa giao.
2. **Hàng chờ đặt ranh giới thời gian.** `splice(0)` lấy đúng batch đầu bước. Callback vẫn có thể gửi ý định tiếp theo, nhưng không chen một `tick` mới vào pha đang phát kết quả.
3. **Sự kiện giữ dữ kiện bất biến.** Bên quan sát không sửa được ảnh trạng thái bằng phép gán thông thường trong chương trình strict; dữ liệu ở ví dụ chỉ chứa các giá trị nguyên thủy.
4. **Người quan sát có chủ sở hữu.** Presentation giữ các hàm `off`, biết phiên mình phục vụ và vô hiệu hóa completion khi bị đóng.
5. **Lỗi phản ứng được trả cho điều phối.** `errors` cho phép test phát hiện listener lỗi. Không vì game vẫn kết thúc đúng mà bỏ qua một HUD đã không được cập nhật.

Đây là phân tích cho nguyên mẫu, không phải yêu cầu xây một event bus tùy biến cho mọi dự án. Khi engine đã có signal, delegate hoặc event channel phù hợp, có thể dùng chúng, rồi giữ các ranh giới luật, thời gian và vòng đời đã được chứng minh.

### 5.6. Các nhánh biên cần thử riêng

**Listener gửi thêm yêu cầu.** Kịch bản chạy được đã thử trường hợp này. Nếu bỏ việc chụp batch mà dùng vòng `while (inbox.length)`, listener có thể liên tục tạo việc mới và làm một `tick` không kết thúc. Nếu muốn xử lý tới khi hàng chờ rỗng, phải có ngân sách và quy tắc khác được công bố; không coi đó là cùng hợp đồng.

**Listener tự tháo hoặc tháo listener khác.** Dispatcher chụp danh sách cho mỗi sự kiện, rồi kiểm tra `slot.active` trước khi gọi. Listener được thêm giữa lần phát không nhận chính sự kiện đang phát; có thể nhận sự kiện kế tiếp trong cùng batch. Listener bị tháo trước lượt gọi sẽ bị bỏ qua. Đây là lựa chọn rõ ràng của code, không phải bảo đảm chung của mọi thư viện.

**Callback cũ đến sau đóng cảnh.** Giữ một completion trong biến, gọi `view.dispose()` rồi gọi biến ấy. Kết quả phải là `discarded`, không thêm hiệu ứng và không thay điểm. Xóa mảng `completions` không đủ bảo vệ biến mà một hệ thống khác đã giữ; cờ `active` mới là kiểm tra còn hiệu lực khi callback chạy.

**Listener lỗi.** Đăng ký một listener chủ động ném lỗi và một listener ghi log cho cùng sự kiện. Sau `tick`, xác nhận luật vẫn ghi đúng, listener ghi log vẫn được gọi và `errors` chứa lỗi. Đây không phải chính sách “bỏ qua”: bên điều phối có bằng chứng để báo lỗi hoặc dừng bản thử.

**Lệnh và payload sai.** Tên rỗng bị API từ chối trước khi xếp hàng; tên chưa biết nhưng có chuỗi hợp lệ tạo `unknown_command` ở pha luật. Hướng `0` hoặc `NaN` tạo `bad_direction`. Quy tắc cho việc truyền `delta` ở lệnh `take` và `deliver` trong mẫu là bỏ qua, vì hai lệnh ấy không sử dụng trường này. Khi nối nguồn dữ liệu ngoài tiến trình, nên thay API hẹp hiện tại bằng schema xác minh đầy đủ ở ranh giới đó.

## 6. Đưa mô hình vào một cảnh game thật

### 6.1. Cắm vào vòng cập nhật, không tạo nhiều vòng riêng

Một cảnh có thể giữ bộ luật của phiên, nhận đầu vào qua adapter rồi gọi `tick` ở pha đã chọn. HUD và âm thanh đăng ký khi được gắn vào cảnh. Khi cảnh bị tháo, chúng ngắt kết nối và hủy công việc của mình.

Không gọi `tick` một lần từ bàn phím, một lần từ nút cảm ứng rồi thêm một lần từ vòng cập nhật. Nếu một đầu vào cần phản hồi tức thời như trạng thái nút đang được giữ, có thể phản ánh trạng thái đầu vào trong lớp UI riêng; không vì vậy mà ghi trước kết quả luật.

Trong game nhiều người, dòng “đã xác nhận” có thể thuộc máy chủ hoặc một mô hình phân quyền khác, không nhất thiết thuộc máy khách hiển thị. Kiến trúc của mẫu chỉ dạy ranh giới cục bộ. Nó không giải quyết độ trễ mạng, dự đoán, đối soát, xác thực yêu cầu hoặc giao nhận bền vững.

### 6.2. Không dùng thứ tự listener để ngầm xây một giao dịch

Nếu tính năng yêu cầu A xóa vật phẩm, B cộng điểm, C kết thúc màn và D ghi tiến trình theo đúng thứ tự, thì đây không còn là bốn phản ứng tùy chọn độc lập. Nên có một quy trình điều phối quyết định kết quả, rồi phát sự kiện đã hoàn tất hoặc mô tả các bước đang chờ theo trạng thái riêng.

Trong mẫu, việc kiện đã giao, điểm bằng `10` và phiên kết thúc được tạo cùng nhau. Listener có thứ tự nhưng **tính đúng của luật không phụ thuộc vào listener nào được đăng ký trước**. Có thể đảo thứ tự đăng ký HUD và hiệu ứng mà không thay kết quả game.

### 6.3. Quan sát hàng chờ và quan hệ nhân quả

Khi gỡ lỗi một tương tác, một dòng “event fired” thường quá ít. Dấu vết hữu ích gồm:

- Phiên và loại yêu cầu.
- Mã yêu cầu để liên hệ với kết quả.
- Trạng thái hoặc phiên bản trước/sau theo mức cần thiết.
- Mã sự kiện và loại kết quả.
- Lý do từ chối nếu có.
- Listener hoặc nhóm phản ứng lỗi, nếu có.

Không cần ghi toàn bộ thế giới vào mọi log. Chọn dữ kiện tái hiện được lỗi và tránh đưa dữ liệu cá nhân không cần thiết vào log. Các ID trong mẫu chỉ có ý nghĩa trong một phiên giả định, không phải định danh tài khoản thật.

Theo dõi thêm độ dài hàng chờ và số phản ứng phát sinh khi tương tác trở nên phức tạp. Một sự kiện nhỏ có hàng trăm người nghe hoặc một chuỗi phản hồi tự tạo yêu cầu có thể làm thời gian khung hình tăng dù từng listener nhìn riêng rất ngắn.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hệ quả cụ thể | Cách điều chỉnh |
| --- | --- | --- |
| Cộng điểm trong callback hoạt ảnh hoàn tất | Bỏ qua hoạt ảnh, đổi cảnh hoặc callback trùng làm sai phần thưởng | Ghi điểm trong luật; completion chỉ dọn hoặc kết thúc trình bày |
| Đặt tên `RewardReceived` cho sự kiện bấm nút nhận | Người nghe hiểu nhầm ý định là kết quả đã xác nhận | Tách `ClaimRequested` khỏi kết quả cấp thưởng thật |
| Đăng ký listener mỗi lần mở HUD nhưng không tháo | Một sự kiện tạo nhiều lần phản hồi, giữ HUD cũ | Gắn kết nối vào vòng đời HUD và giữ handle để tháo |
| Listener gọi trực tiếp vòng xử lý luật đang phát kết quả | Hành động mới chen vào giữa batch; thứ tự khó tái hiện | Chặn gọi lồng và đưa ý định mới vào bước xử lý sau |
| Gửi object thế giới có thể sửa cho mọi người nghe | Người nghe vô tình sửa trạng thái hoặc đọc một thời điểm khác | Chọn ID hay ảnh dữ kiện rõ ràng; hạn chế quyền ghi |
| Bắt mọi lỗi rồi tiếp tục mà không ghi nhận | Game có điểm đúng nhưng người chơi không thấy phản hồi; lỗi bị che | Trả lỗi có mã liên hệ và đặt chính sách xử lý theo vai trò |
| Tưởng tháo listener đã hủy mọi callback | Hiệu ứng của cảnh cũ xuất hiện trên cảnh mới | Hủy handle đang chờ khi có thể và kiểm tra quyền sở hữu lúc hoàn tất |
| Dùng bus toàn cục cho mọi trao đổi | Không rõ ai nghe, ai còn sống và ai có quyền quyết định | Bắt đầu từ phạm vi cảnh/phiên; giữ lời gọi trực tiếp cho quyết định rõ chủ sở hữu |

Bảng này không thay việc đọc hợp đồng API đang dùng. Chẳng hạn semantics của tháo listener giữa lần phát trong dispatcher mẫu được viết tường minh; một thư viện khác có thể chọn semantics khác. Test phải kiểm tra lựa chọn thực tế, không kiểm tra điều người lập trình mong muốn nhưng chưa được hệ thống bảo đảm.

## Bài thực hành

### Bài 1. Phân loại và xác định nơi được phép đổi điểm

Một game có các thông báo sau:

1. `button.pressed` khi người chơi chạm nút giao.
2. `deliver` được gửi vào hàng chờ luật.
3. `parcel.delivered` do luật phát sau khi xác nhận đang mang kiện và đứng ở cổng.
4. `onDeliveryAnimationFinished` được gọi khi hoạt ảnh kết thúc.

Với mỗi mục, ghi rõ nó xác nhận điều gì. Chọn nơi cập nhật kiện, điểm và trạng thái kết thúc. Sau đó nêu kết quả mong muốn nếu người chơi đóng HUD trước khi mục 4 xảy ra. Không được dùng việc “nút đã chuyển màu” làm bằng chứng giao hàng.

### Bài 2. Theo dõi ranh giới batch

Dùng đúng chương trình mẫu, nhưng bỏ listener `offFollowUp` của kịch bản chạy và đăng ký listener sau:

```javascript
game.on("player.moved", event => {
  if (event.snapshot.x === 1 && event.snapshot.cargo === "shelf") {
    game.post("take");
  }
});
```

Từ trạng thái đầu, chỉ gọi `post("move", 1)` một lần. Lập bảng cho hai `tick` đầu: batch đầu bước gồm lệnh nào, trạng thái cuối bước ra sao, sự kiện nào được phát và yêu cầu nào còn chờ. Giải thích vì sao callback đã chạy nhưng kiện chưa đổi trạng thái ở cuối `tick` thứ nhất.

### Bài 3. Completion cũ và kết nối bị tháo

Tạo một game khác với ID `S2`, một presentation đúng `S2`, rồi gửi bốn yêu cầu `move 1`, `take`, `move 1`, `deliver` trước một `tick`. Sau `tick`, lấy completion ra biến `finishOld` nhưng chưa gọi. Ghi lại số dòng trình bày. Tiếp theo:

1. Gọi `dispose` của presentation.
2. Gọi `finishOld` hai lần.
3. Gửi thêm `deliver` và chạy `tick`.

Nêu giá trị trả về ở hai lần gọi completion, điểm cuối cùng, số hiệu ứng và việc số dòng trình bày có tăng ở bước 3 hay không. Phân biệt vai trò của `off`, `active` và `done` trong kết quả.

### Bài 4. Rà hợp đồng thay đổi kết nối và lỗi người nghe

Dùng một `createBus()` độc lập, chưa nối với game. Cả bốn listener ban đầu đăng ký theo thứ tự `A`, `B`, `X`, `D` cho cùng loại `checkpoint.reached`. Một danh sách `log` ban đầu rỗng. Hành vi được xác định như sau:

| Listener | Hành vi mỗi lần được gọi |
| --- | --- |
| A | Thêm chuỗi `A:eventId` vào log. Chỉ ở lần gọi đầu, gọi `offB()` rồi đăng ký C; những lần sau không đổi kết nối |
| B | Thêm `B:eventId` vào log |
| X | Thêm `X:eventId` vào log rồi ném `Error` có thông điệp bằng `eventId` |
| D | Thêm `D:eventId` vào log |
| C | Khi đã được đăng ký, thêm `C:eventId` vào log |

Tạo hai thông điệp bất biến `{ type: "checkpoint.reached", eventId: "E1" }` và tương tự cho `E2`. Gọi `dispatch(E1)` rồi `dispatch(E2)`; lưu riêng danh sách lỗi trả về từ mỗi lần gọi. Không có listener nào gọi lồng `dispatch` hoặc gửi thêm sự kiện trong bài này.

1. Lập bảng thứ tự log và danh sách `eventId` lỗi cho từng lần phát. Giải thích vì sao B và C không nhất thiết cùng hành xử như danh sách đăng ký ở đầu phép thử.
2. Nêu hai kiểm tra hồi quy phát hiện một dispatcher sai: bỏ kiểm tra `slot.active`, hoặc duyệt trực tiếp bucket đang được thêm listener.
3. Giả sử X là âm thanh tùy chọn, còn điểm đã được luật ghi trước khi phát. Điều phối nên báo cáo lỗi và xử lý phần luật ra sao? Nếu X lại là bước bắt buộc xác minh quyền nhận thưởng, cần chuyển trách nhiệm của X tới đâu?

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Mục 1 xác nhận đầu vào giao diện; mục 2 mang ý định đang chờ kiểm tra; mục 3 xác nhận kết quả luật; mục 4 xác nhận phần trình bày vừa hoàn tất. Luật phải cập nhật kiện, điểm và kết thúc trước khi phát mục 3. Đóng HUD không được hoàn tác hoặc làm mất điểm của một lượt giao đã xác nhận; callback của HUD đã đóng bị hủy hoặc không còn hiệu lực.

**Bài 2.** `tick` thứ nhất chụp đúng một lệnh di chuyển. Luật đổi `x` từ `0` sang `1`; kiện vẫn trên kệ. Khi phát `player.moved`, listener gửi `take` nhưng batch cũ đã được lấy ra khỏi inbox. Cuối bước có một yêu cầu `take` đang chờ. `tick` thứ hai lấy yêu cầu ấy, chuyển kiện thành `carrying`, phát `parcel.picked`; không có listener tự gửi thêm hành động trong đề này. Cả hai bước đều có điểm bằng `0`.

| Bước | Batch đầu bước | Trạng thái cuối | Sự kiện | Inbox cuối bước |
| --- | --- | --- | --- | --- |
| `tick 1` | `[move 1]` | `x=1`, `cargo=shelf`, `score=0` | `[player.moved]` | `[take]` |
| `tick 2` | `[take]` | `x=1`, `cargo=carrying`, `score=0` | `[parcel.picked]` | `[]` |

**Bài 3.** Bốn yêu cầu cùng batch đi lần lượt qua vị trí `1`, lấy kiện, đến `2` và giao, nên điểm đã là `10` trước completion và presentation đã ghi **4 dòng**. Lần đầu gọi `finishOld` sau `dispose` trả `discarded`: nó đánh dấu completion đã được xử lý nhưng người nhận không còn hoạt động. Lần thứ hai trả `already_done`. Không có hiệu ứng được thêm. Yêu cầu giao sau kết thúc tạo sự kiện từ chối cho những người nghe còn tồn tại, nhưng presentation đã tháo kết nối nên số dòng của nó vẫn bằng **4**. `off` chặn sự kiện mới; `active` vô hiệu hóa callback đã được bên khác giữ; `done` ngăn xử lý lặp cùng completion.

**Bài 4.** Kết quả của đúng dispatcher trong bài là:

| Lần phát | Chuỗi log bổ sung theo thứ tự | Danh sách mã sự kiện trong lỗi trả về |
| --- | --- | --- |
| `E1` | `A:E1`, `X:E1`, `D:E1` | `["E1"]` |
| `E2` | `A:E2`, `X:E2`, `D:E2`, `C:E2` | `["E2"]` |

Danh sách chụp cho E1 có B, nhưng A đã đánh dấu kết nối B không còn hoạt động trước lượt gọi B, nên B bị bỏ qua. C được thêm vào bucket sau lúc chụp E1, nên chỉ tham gia ảnh danh sách mới của E2; C được đăng ký sau D nên chạy sau D. X lỗi không làm dừng những người nghe còn lại vì dispatcher thu thập lỗi từng kết nối. Tổng log có bảy dòng và tổng số lỗi là hai, không phải một lỗi chung mất dấu sự kiện.

Hai assertion hồi quy có thể kiểm tra rằng `B:E1` không xuất hiện và `C:E1` không xuất hiện. Bỏ kiểm tra `slot.active` làm assertion thứ nhất thất bại; một cách duyệt mảng sống cho phép thấy phần tử vừa thêm có thể làm assertion thứ hai thất bại. Phải chạy các ca này trên dispatcher thực đang dùng, không suy rằng API của mọi engine có cùng lựa chọn. Kiểm tra thêm `D:E1` vẫn có mặt để phát hiện việc vô tình dừng phát sau X.

Khi X là âm thanh sau xác nhận, điều phối giữ điểm đã ghi, lưu lỗi gắn `eventId` và áp dụng chính sách báo lỗi hoặc dừng bản thử; không cấp thêm điểm, không âm thầm tuyên bố mọi phản hồi đều thành công. Nếu X xác minh quyền bắt buộc, phải đưa kiểm tra ấy vào luồng luật trước cập nhật và trước sự kiện hoàn tất. Không thể sửa ranh giới sai bằng cách giữ X là listener tùy chọn rồi đổi chính sách `catch`.

</details>

## Câu hỏi tự kiểm tra

1. Một thông điệp mang yêu cầu có bắt buộc phải được tuần tự hóa thành JSON hoặc đi qua hàng chờ không? Điều gì quyết định nghĩa của nó?
2. Vì sao lời gọi `board.canEnter(cell)` có thể phù hợp hơn một sự kiện `CanEnterRequested` trong khi luật đang chọn nước đi?
3. Khi nhận sự kiện đầu batch, ảnh trạng thái của nó khác `getState()` ở thời điểm hiện tại. Có nhất thiết là lỗi không, và HUD cần chọn nguồn nào nếu muốn diễn đạt chính kết quả sự kiện đó?
4. Nếu listener được khai báo `async` và Promise của nó bị từ chối sau khi đã trả về, `try/catch` đồng bộ trong dispatcher mẫu có tự bắt được lỗi ấy không? Phải bổ sung hợp đồng gì khi thật sự cần tác vụ hoãn?
5. Hàng chờ lệnh đã rỗng sau một `tick` có chứng minh mọi hoạt ảnh, âm thanh và công việc lưu trữ đều đã hoàn tất không? Vì sao?
6. Một `eventId` duy nhất trong phiên có tự mang lại bảo đảm xử lý đúng một lần qua lần khởi động lại tiến trình hoặc qua mạng không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Object trong bộ nhớ và lời chuyển dữ liệu trực tiếp vẫn có thể là thông điệp. Schema, nguồn phát, điều kiện nhận và ý nghĩa yêu cầu/kết quả mới xác định hợp đồng; JSON, mạng và hàng chờ là những lựa chọn biểu diễn hoặc vận chuyển riêng.
2. Luật đang cần một câu trả lời có chủ sở hữu rõ để hoàn tất quyết định. Lời gọi truy vấn trực tiếp có kiểu kết quả và thời điểm trả về rõ hơn việc trông chờ người nghe sửa một biến chung; sự kiện phù hợp hơn để các bên độc lập phản ứng sau kết quả đã xác nhận.
3. **Không nhất thiết.** Mỗi snapshot giữ thời điểm ngay sau lệnh tương ứng, còn `getState()` có thể đã là cuối batch. HUD muốn mô tả việc vừa xảy ra dùng dữ kiện của sự kiện; HUD chỉ muốn vẽ trạng thái cuối cần chủ động dùng nguồn hiện tại và chấp nhận không diễn lại mọi bước trung gian.
4. **Không.** Lời gọi hàm trả Promise không ném đồng bộ lỗi sẽ xảy ra sau đó; dispatcher mẫu không chờ hoặc xử lý Promise. Cần một giao thức tác vụ riêng quy định nhận kết quả/lỗi, hủy và kiểm tra phiên hoặc generation còn hiệu lực. Không gắn listener `async` rồi coi mảng `errors` đồng bộ là đã thu đủ lỗi tác vụ.
5. **Không.** Inbox chỉ phản ánh các lệnh đang chờ luật trong phạm vi này. Completion minh họa có thể còn do hệ khác giữ, âm thanh có thể đang phát và lưu trữ không nằm trong mô hình. Muốn chốt một mốc khác phải có trạng thái/bằng chứng hoàn tất riêng của đúng công việc đó.
6. **Không.** Mã duy nhất hỗ trợ liên hệ và có thể là đầu vào cho cơ chế chống xử lý trùng, nhưng bản thân nó không lưu bền dấu đã xử lý hoặc phục hồi giao dịch. Mẫu chỉ bảo đảm đường đi cục bộ trong phiên đang chạy; thiết kế bền vững hoặc qua mạng cần quy tắc và dữ liệu khác ngoài phạm vi bài.

</details>

## Checklist nghiệm thu tương tác sự kiện và callback

- [ ] Phân biệt được tên đầu vào, yêu cầu luật và kết quả đã xác nhận trong một dấu vết cụ thể.
- [ ] Kiện, điểm và trạng thái kết thúc được cập nhật trước `parcel.delivered`, không phụ thuộc completion.
- [ ] `post` không sửa trạng thái trước `tick`; điều kiện hành động được kiểm tra khi lệnh tới lượt.
- [ ] Lệnh do listener tạo chỉ được xử lý ở batch sau, và gọi lồng `tick` bị chặn rõ ràng.
- [ ] Payload giữ đúng thời điểm của sự việc; người nhận không sửa được dữ kiện luật bằng tham chiếu đã công khai.
- [ ] Mỗi kết nối có chủ sở hữu và handle tháo; đóng HUD hai lần không để lại listener sống ngoài ý muốn.
- [ ] Callback đã được giữ ở bên khác vẫn bị vô hiệu hóa sau khi chủ sở hữu đóng; gọi trùng không thêm hiệu ứng.
- [ ] Có ca thử thêm/tháo listener giữa lần phát theo đúng semantics của dispatcher hoặc engine đã chọn.
- [ ] Lỗi người nghe được trả với mã liên hệ và được điều phối xử lý, không bị bỏ qua hoặc cấp lại điểm.
- [ ] Listener đồng bộ và tác vụ trả Promise có hợp đồng riêng; không coi `try/catch` đồng bộ là đã quản lý lỗi hoãn.
- [ ] Kiểm tra phiên, ID tác vụ và bảo đảm “một lần” được mô tả đúng phạm vi, không suy rộng thành giao nhận bền vững.

## Ghi nhớ khi nối một tương tác

Trước khi chọn công cụ, hãy viết một câu cho từng ranh giới: **ai yêu cầu, ai quyết định, ai được thông báo và ai chỉ hoàn tất trình bày**. Sau đó mới chọn lời gọi trực tiếp, hàng chờ, sự kiện hoặc callback để hiện thực hóa ranh giới ấy.

Một tương tác dễ bảo trì không cần nhiều tầng thông điệp nhất. Nó cần các kết quả quan trọng có nguồn xác nhận rõ, người nghe có vòng đời rõ và những điều xảy ra muộn không được sửa lại sự thật của phiên khác.

## Tài liệu tham khảo

- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): ví dụ chính thức về kết nối node và phản ứng bằng signal; dùng để học cách hiện thực quan hệ quan sát trong engine.
- [Node.js — Events](https://nodejs.org/api/events.html): tra thứ tự và thời điểm gọi listener của `EventEmitter`, cùng các chính sách lỗi của API cụ thể; dispatcher trong bài là implementation riêng, không thay thế API này.
- [MDN — EventTarget: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): tra semantics phát sự kiện đồng bộ trong DOM và tránh suy rằng mọi event đều bất đồng bộ.
- [MDN — EventTarget: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): tra cách khớp listener khi tháo kết nối và lựa chọn dùng `AbortSignal` cho vòng đời listener DOM.
- [Robert Nystrom — Event Queue, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown): nguồn của tác giả về đánh đổi khi tách thời điểm gửi khỏi thời điểm xử lý; dùng để mở rộng quyết định về hàng chờ, không coi nguyên mẫu trong bài là một hệ thống giao nhận bền vững.
