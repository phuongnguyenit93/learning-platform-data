# Lựa chọn truyền dữ liệu tin cậy hoặc không tin cậy theo tác vụ

> **Trọng tâm bài học:** Chọn cách giao dữ liệu từ hậu quả của việc mất, trễ, lặp hoặc đổi thứ tự: fact kinh tế, snapshot đầy đủ và thông báo tùy chọn không có cùng hợp đồng. **Nguyên tắc cốt lõi:** Bảo toàn dependency và trạng thái đã xác nhận ở tầng game; ACK vận chuyển không đồng nghĩa commit nghiệp vụ, lưu bền hay người chơi đã thấy kết quả.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt độ tin cậy, thứ tự, tính mới, hạn sử dụng và xác nhận nghiệp vụ thay vì gộp thành một nhãn “quan trọng”.
- Chọn cách truyền cho một thay đổi tài nguyên, một snapshot đầy đủ, một lệnh giữ liên tục và một hiệu ứng trang trí.
- Giải thích phạm vi của thứ tự: trong một stream, một object hay một channel, không mặc nhiên trên toàn trò chơi.
- Thiết kế số thứ tự, khóa phiên và đời object để dữ liệu cũ không ghi đè lần chơi mới.
- Xử lý bản giao lại, khoảng trống, thiếu dependency và buffer đầy bằng chính sách có giới hạn, không âm thầm bỏ qua sự kiện làm thay đổi luật.
- Đọc được bằng chứng từ lịch giao giả lập và chỉ ra phần vẫn phải kiểm tra trong engine, trên thiết bị và trong điều kiện mạng được phép.

## 1. Bối cảnh và kiến thức đầu vào

Trong trò chơi mạng, câu hỏi đúng không phải là “TCP hay UDP nhanh hơn?”, mà là “nếu thông tin này đến muộn, mất, lặp hoặc đổi thứ tự thì luật chơi và trải nghiệm bị ảnh hưởng thế nào?”. Một thông báo đã thu hoạch không thể được xử lý như vị trí mới nhất của người làm vườn. Ngược lại, bắt mọi vị trí cũ chờ được giao đủ có thể làm hình ảnh tụt xa trạng thái hiện tại.

Bài học dùng một nhà kính giả lập, không có bạo lực và không có kết nối mạng thật. Ta phân loại tác vụ, thiết kế hợp đồng giao nhận, rồi chạy một chương trình JavaScript thuần bộ nhớ. Chương trình không mở socket, không tạo gói mạng và không dùng dữ liệu người chơi thật. Mục đích là kiểm tra lựa chọn ngữ nghĩa trước khi nối với thư viện mạng của engine.

Cần biết hàm, mảng, `Map`, phép sao chép object và vòng cập nhật game. Sẽ hữu ích nếu đã phân biệt trạng thái có thẩm quyền với trạng thái chỉ dùng để hiển thị. Không cần tự cài TCP, UDP, mã hóa hay thuật toán truyền lại.

### 1.1. Một vốn từ nhỏ nhưng phải dùng chính xác

| Thuật ngữ | Nghĩa thực dụng trong bài |
|---|---|
| Message ứng dụng | Đơn vị mà luật game hiểu, ví dụ “fact thứ 3 của vòng nhà kính” |
| Packet/datagram | Đơn vị ở một tầng vận chuyển; không nhất thiết trùng message game |
| Reliable | Tầng được chọn có cơ chế phục hồi mất dữ liệu theo hợp đồng của nó |
| Ordered | Tầng đó giao dữ liệu theo thứ tự trong một phạm vi được công bố |
| Unreliable | Không có bảo đảm phục hồi mọi bản gửi mất ở tầng đang nói tới; không có nghĩa dữ liệu được miễn kiểm tra |
| Sequenced/newest-wins | Không để bản cũ hơn quay lại thay thế bản mới đã thấy |
| Snapshot đầy đủ | Tự mô tả đủ phần trạng thái đã định nghĩa, không cần cộng các snapshot bị bỏ |
| Delta | Phần thay đổi phụ thuộc một baseline hay lịch sử cụ thể |
| Commit nghiệp vụ | Luật có thẩm quyền đã quyết định và áp dụng kết quả hợp lệ |
| ACK | Xác nhận ở một tầng; phải nói rõ tầng đó xác nhận điều gì |

Một RPC là lời gọi từ xa theo API engine. Nó không phải giấy phép bỏ qua xác minh dữ liệu hay bảo đảm lưu bền. Từ “executed” trong tài liệu API không tự chứng minh giao dịch game đã hợp lệ, được ghi đĩa hoặc được người chơi nhìn thấy.

## 2. Viết hợp đồng tác vụ trước khi chọn chế độ truyền

### 2.1. Yêu cầu, sự thật và hình ảnh là ba loại khác nhau

**Yêu cầu** là ý định: người chơi muốn tưới. Máy có thẩm quyền còn phải kiểm tra luống, nước, trạng thái và thứ tự.

**Sự thật đã xác nhận** là kết quả: hai đơn vị nước đã chuyển từ bồn sang luống tại revision nào đó. Bản sao dùng sự thật này để hội tụ, không tự quyết lại thành một thao tác mới.

**Hình ảnh** là cách biểu diễn: tay robot đang ở đâu, biểu tượng lá nào xuất hiện. Nó có thể được lấy mẫu ít hơn hoặc bỏ lỡ một lần mà điểm và nước vẫn đúng.

Một lần nhấn có thể đi qua năm bước: client tạo ý định; authority chấp nhận hoặc từ chối; kinh tế thay đổi; bản sao nhận kết quả; UI hiển thị giá trị thật. Không gộp chúng thành một RPC “vẽ hiệu ứng và cộng điểm” rồi cho rằng đặt reliable là đủ.

### 2.2. Có thể thay thế bản này bằng bản mới hơn không?

Ba snapshot vị trí tuyệt đối `x=1`, `x=2`, `x=3` của cùng robot cho phép bỏ bản giữa nếu chỉ cần biết vị trí mới nhất. Nhưng ba sự kiện “nhặt hạt”, “dùng hạt”, “thu hoạch điểm” không thay nhau được. Bỏ bản giữa làm sai tài nguyên.

Tần suất là dấu hiệu về chi phí, không phải tiêu chí duy nhất. Một sự kiện hiếm vẫn có thể là trang trí; luồng 30 mẫu mỗi giây vẫn không được bỏ phần chứa một cạnh nhấn chưa được ghi nhận.

### 2.3. Thứ tự cần trong miền nào?

“Trồng rồi tưới” có quan hệ nhân quả. “Robot A cập nhật vị trí” và “robot B cập nhật vị trí” không cần chung một bộ đếm newest-wins.

Phân biệt:

- Miền nhân quả: tưới phụ thuộc cây đã tồn tại.
- Miền stream: ledger có các seq liên tiếp.
- Miền presentation: mỗi object có revision riêng.

Channel độc lập không xóa dependency. Nếu pose mô tả robot đã quay về sau thu hoạch mà bản sao chưa có fact thu hoạch, phải chờ barrier thích hợp hoặc tách phần hiển thị sao cho không mâu thuẫn.

### 2.4. Thông tin còn ích trong bao lâu?

Hạn còn có ích cho presentation, hạn UI còn chờ, hạn luật chấp nhận thao tác và hạn vận chuyển giữ dữ liệu không đồng nhất. Timeout của UI không có nghĩa yêu cầu chưa từng commit ở authority.

Ví dụ: UI hết chờ sau một khoảng địa phương, nhưng authority đã cộng năm điểm và kết quả đang tới. UI nên báo “chưa xác nhận”, giữ định danh thao tác và đồng bộ lại. Không tạo một lần thu hoạch mới để “bù” thời gian chờ.

### 2.5. Bản giao lại có tạo tác dụng lần nữa không?

`score=5` từ snapshot có revision khác với `score+=5` mỗi khi nhận message. Có thể dùng ID thao tác, cursor, receipt hữu hạn và projection giá trị tuyệt đối. Nhưng chống lặp luôn có phạm vi.

Nếu đã bỏ receipt cũ, ta vẫn có thể biết seq đó được baseline bao phủ và không chạy lại, nhưng không còn bằng chứng so khớp payload với lịch sử đã bỏ. Đừng gọi bộ nhớ hữu hạn đó là “exactly once vĩnh viễn”.

### 2.6. Khi không phục hồi được thì làm gì?

Mất biểu tượng lá có thể bỏ qua. Mất fact giảm bồn nước không thể giải quyết bằng cách bỏ seq thiếu rồi áp dụng thu hoạch phía sau.

Chính sách cần ghi rõ: chờ bao lâu, trần bộ nhớ, khi nào xin baseline, bản sao bị đóng băng đến đâu và thông báo nào trung thực với người chơi. “Chờ mãi” và “cứ chạy tiếp như đã nhận” đều không phải mặc định tốt.

## 3. Ma trận lựa chọn theo tác vụ

Bảng sau dành cho một game có nơi quyết định trạng thái rõ ràng. Nó không phải cấu hình mặc định cho mọi engine.

| Tác vụ | Điều phải bảo toàn | Cách thường phù hợp | Phần ứng dụng vẫn phải xử lý |
|---|---|---|---|
| Chọn chế độ, xác nhận sẵn sàng | Ý định và kết quả rõ | Reliable cùng kết quả nghiệp vụ | Phiên, revision, ý định đã hết hiệu lực |
| Fact trồng/tưới/thu hoạch | Không bỏ quan hệ phụ thuộc hay nhân tác dụng | Ledger tin cậy có cursor hoặc baseline nhất quán | Tính hợp lệ và nguồn dữ liệu |
| Bắt đầu vòng, chuyển scene | Không dùng scene/input đời cũ | Reliable và handshake thích hợp | ACK tải xong khác nhận tên scene |
| Vị trí để render | Bản đầy đủ mới nhất của đúng đời object | Unreliable-sequenced/newest-wins nếu phù hợp | Generation, revision, nội suy, độ cũ |
| Trạng thái nút đang giữ | Ý định hiện tại | Mẫu trạng thái đầy đủ mới nhất | Mẫu thả, neutral rearm, stale timeout |
| Cạnh nhấn một lần | Không mất hành động có ý nghĩa | ID thao tác và xác nhận/phục hồi | Không giấu cạnh duy nhất trong mẫu dễ mất |
| Xoay một vật trang trí liên tục | Tính mới | Snapshot mới nhất | Không trộn resource delta vào cùng |
| Biểu tượng phụ sau thu hoạch | Đúng ngữ cảnh, không quá muộn | Có thể không tin cậy, có TTL | Điểm phải đến bằng đường khác |
| Lỗi cần người dùng giải quyết | Tồn tại đủ lâu | Trạng thái lỗi, không chỉ toast | Giao tin không chứng minh đã đọc |
| Baseline lớn lúc vào vòng | Đủ và cùng phiên | Cơ chế tải có kiểm soát | Kích thước, hoàn tất, version, apply nguyên tử |
| Chat theo hội thoại | Thứ tự riêng | Luồng reliable riêng khi hỗ trợ | Không mặc định độc lập băng thông |
| Tổng điểm HUD | Giá trị xác nhận mới nhất | Snapshot/revision hoặc projection ledger | Không cộng điểm từ mỗi toast |

Với “nút đang giữ”, mẫu mới phải thật sự đầy đủ, gồm cả `wateringHeld:false`. Nếu mất mẫu thả mà không có refresh hoặc stale policy, robot có thể tưới mãi. Nếu mỗi lần nhấn là một hành động rời rạc có chi phí, cần hợp đồng thao tác riêng; không suy từ ví dụ pose sang input cạnh.

## 4. Tin cậy và có thứ tự: lợi ích, chi phí, phạm vi

### 4.1. Reliable không có nghĩa đến ngay hoặc thành công nghiệp vụ

TCP cung cấp byte-stream tin cậy có thứ tự, không giữ ranh giới message game. Nếu dùng byte-stream trực tiếp, ứng dụng phải có cách xác định khung message. Xem [RFC 9293, mục 2.2](https://datatracker.ietf.org/doc/html/rfc9293#section-2.2).

Phục hồi dữ liệu không bảo vệ khỏi việc ứng dụng đóng, phiên hết hiệu lực hoặc kết nối chấm dứt. API có thể trả lỗi. Giao theo hợp đồng kết nối không có nghĩa mọi thao tác game chắc chắn được chấp nhận.

Chi phí có thể gồm dữ liệu gửi lại, bộ nhớ chờ và thời gian giữ dữ liệu phía sau. Nếu xếp hàng nhiều vị trí có thể thay thế, client có thể nhận rất đủ một lịch sử không còn hữu ích.

### 4.2. Head-of-line blocking phải gắn với miền thứ tự

Stream cần A rồi B; B đã tới nhưng A chưa được giao. Để giữ thứ tự, tầng dưới có thể phải giữ B. Tách fact và pose giúp không buộc hai loại dữ liệu dùng chung một hàng đợi không cần thiết. Tuy vậy, dependency thật giữa chúng vẫn phải được giải quyết.

QUIC cho phép nhiều stream mà không đặt thứ tự giao giữa các stream khác nhau. Chúng vẫn chia sẻ tài nguyên kết nối và có thể chịu tác động chung của điều khiển tắc nghẽn. Không diễn giải nhiều stream thành nhiều đường mạng không liên quan. Xem [RFC 9000, mục 2](https://datatracker.ietf.org/doc/html/rfc9000#section-2).

Một luồng chat và một luồng kết quả vòng có thể tách riêng. Không nên tạo thật nhiều channel chỉ vì nghĩ rằng mỗi channel nhận một phần băng thông miễn phí.

### 4.3. Ordered của engine không mặc nhiên là toàn cục

Netcode for GameObjects 2.7 mô tả thứ tự thực thi reliable RPC theo từng `NetworkObject`, không phải mọi object. Do đó RPC tạo luống trên A và RPC tưới trên B không tự thành một giao dịch toàn cục. Xem [Unity, Reliability](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/message-system/reliability.html).

Godot có các transfer mode và channel; tài liệu giải thích `unreliable`, `unreliable_ordered`, `reliable` và lợi ích của việc tách các stream khác loại. Khi đã tách, quan hệ phụ thuộc của game vẫn thuộc ứng dụng. Xem [Godot, High-level multiplayer](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html#channels).

Trước khi ghi “ordered” trong thiết kế, thêm ba câu: ordered trong phạm vi nào, ai cấp thứ tự, sau reconnect có giữ cùng miền thứ tự không? Không sao chép tên mode giữa hai engine rồi mặc định tương đương.

## 5. Không tin cậy và newest-wins: bỏ đúng thứ có thể bỏ

### 5.1. Unreliable không có nghĩa khỏi quản lý tải

UDP không tự phục hồi bản mất hay sắp thứ tự datagram. Ứng dụng hoặc thư viện phải bổ sung phần cần thiết. Chọn nó cũng không bỏ trách nhiệm về tắc nghẽn, kích thước và trùng lặp. Xem [RFC 8085](https://datatracker.ietf.org/doc/html/rfc8085), nhất là mục 3.1 và 3.3.

Đừng viết vòng “gửi càng nhiều càng tốt để bù mất”. Với game thật, ưu tiên stack được engine/nền tảng hỗ trợ và tôn trọng ngân sách của nó. Bài thực hành chỉ nhận object trong bộ nhớ.

QUIC có phần mở rộng datagram không tin cậy bên cạnh stream tin cậy. Vì vậy reliable/unreliable là khả năng và chính sách, không ánh xạ một-một vào TCP/UDP. [RFC 9221](https://datatracker.ietf.org/doc/html/rfc9221) là ví dụ tiêu chuẩn, không phải yêu cầu đổi engine sang QUIC.

### 5.2. Snapshot đầy đủ và delta khác hợp đồng phục hồi

Snapshot vị trí đầy đủ mang `x`, `y` và phần trạng thái được định nghĩa. Revision 12 có thể thay 10 mà không cần 11 nếu không có dependency khác.

Delta kiểu `S12=S11+delta12` cần đúng baseline. Nhận delta 12 không có 11 không tự cho biết `S12`. Gọi delta là “mẫu mới nhất” không làm nó tự chứa.

Nếu nén delta, cần baseline ID, xác nhận baseline, giới hạn chờ và full-state recovery. Demo dưới đây không nén delta và không được dùng để chứng minh một giao thức delta sẽ hoạt động.

### 5.3. Tính mới theo nguồn, không theo giờ callback

Revision 12 tới trước 11 thì 11 vẫn cũ dù callback chạy sau. Dùng thời gian nhận để chọn mẫu “mới hơn” làm robot giật lùi.

Miền so sánh cần ít nhất:

`(epoch, entityId, generation, stream)`

Revision 100 của robot A không làm revision 1 của robot B thành cũ. Robot mới tái sử dụng tên A nhưng khác generation không được nhận pose đời trước.

Code bind sẵn hai helper generation 1 từ baseline. Unknown ID và generation khác bị từ chối. Spawn/despawn động không được cài; triển khai thật phải có hợp đồng bind/unbind xác nhận thay vì tự tạo object từ snapshot lạ.

### 5.4. Mới nhất đã nhận chưa chắc đủ tươi

“Mẫu cao revision nhất đã thấy” khác “mẫu còn đủ mới để dùng”. Nếu không nhận được gì, bản mới nhất cũng có thể đã cũ.

Game cần giới hạn suy diễn chuyển động, stale indicator hoặc xin đồng bộ lại. Không trừ thời gian nguồn với đồng hồ nhận chưa được đồng bộ để tính one-way latency. `sampleTick` trong code là tick nguồn; `t` là thời gian giả lập bên nhận. Hai số không có cùng gốc thời gian.

## 6. Giao đủ không có nghĩa đúng một lần nghiệp vụ

Một lần thu hoạch có bốn mốc: gửi yêu cầu, tầng dưới giao, authority commit, client biết kết quả. Có thể authority đã commit nhưng client chưa biết. Khi chờ hết hạn, UI nên giữ “chưa rõ”, truy vấn lại trạng thái hoặc dùng lại cùng ID thao tác; không tự cộng thưởng hay tạo thao tác mới.

Demo không có luồng gửi yêu cầu tới authority. Nó bắt đầu từ fact được giả định đã commit. Vì vậy, chống lặp tại replica không được gọi là thiết kế giao dịch máy chủ hoàn chỉnh.

### 6.1. Cursor khác receipt

Cursor 3 nghĩa bản sao đã bao phủ liên tiếp tới fact 3. Receipt cho seq 3 giúp so nội dung một bản giao lại gần đó. Với lịch sử chỉ giữ một receipt:

- Giao lại seq 3 giống payload trả `DUPLICATE`.
- Seq 1 đã được bao phủ nhưng receipt bỏ rồi trả `OLD_COVERED`.
- Seq 1 không được chạy lại.
- Code không khẳng định đã so payload seq 1 với lịch sử không còn.

Baseline mới phải gói state và cursor nhất quán. Tầng điều phối chịu trách nhiệm xác minh nó thuộc đúng phiên, còn hợp lệ và không phải callback cũ.

### 6.2. Số thứ tự game không phải số thứ tự vận chuyển

Thư viện có thể có sequence nội bộ. Game vẫn cần ID logic xuyên retry, rebind và baseline. Số thứ tự tầng dưới không tự nói “đây là lần thu hoạch nào”.

`seq` trong code là cursor của ledger ứng dụng. Nó không phải sequence TCP và không thực hiện retransmission.

### 6.3. Gap phải có giới hạn

Giữ seq 3 chờ 2 cần cửa sổ seq, số entry, thời gian chờ và nhánh phục hồi. Nếu buffer đầy mà tự xóa fact cũ để đi tiếp, game có thể sai luật. Nếu chờ vô hạn, phiên treo mà UI vẫn có vẻ hoạt động.

Demo dùng `NEED_BASELINE` khi không thể tiếp tục. Timeout này đo thời gian nhận địa phương, không kết luận bản gốc chưa commit và không xác định nguyên nhân packet bị chậm.

## 7. Ví dụ hoàn chỉnh: ba luồng trong nhà kính

Luống ban đầu chưa có cây; có hai hạt, bồn sáu đơn vị nước, điểm 0. Cây cần hai đơn vị nước để thu hoạch. Đây là đơn vị của mô hình, không liên quan kinh tế thật.

**Hợp đồng đầu-cuối của sản phẩm mẫu:**

- **Đầu vào:** ba fact đã xác nhận `PLANT(1)`, `WATER(2)`, `HARVEST(5)` mang seq 1–3; pose đầy đủ theo từng helper; notice có hạn. Dùng lịch giao cụ thể ở mục 7.4, không dùng thứ tự callback làm thứ tự luật chơi.
- **Sản phẩm bàn giao:** toàn bộ chương trình Node.js tại mục 8.2 chạy độc lập, in trace và trạng thái cuối để đối chiếu với mục 9. Sáu lý do chọn thiết kế ở mục 7.5 giải thích trách nhiệm của từng luồng.
- **Điều kiện nghiệm thu:** cursor 3; hạt 1, bồn 4, nước luống 0, không còn cây, điểm 5; helper A ở x=6/rev=3; pendingFacts 0, replica `LIVE`; đúng một quyết định notice tùy chọn.
- **Nhánh ngoại lệ:** với `gapWait:8`, seq 3 đến ở t=2 nhưng seq 1 chỉ đến ở t=10 thì replica chuyển `NEED_BASELINE` trước khi áp dụng, không bỏ gap hay kết luận authority chưa commit. Mục 8.2 kiểm tra đúng biên này; Bài 3 yêu cầu so sánh với phục hồi trước deadline.

### 7.1. Fact kinh tế cần đủ và liên tiếp

| Seq | Fact đã được authority xác nhận | Điều kiện bản sao kiểm tra | Kết quả |
|---:|---|---|---|
| 1 | `PLANT`, value 1 | Chưa có cây, còn hạt | Hạt 2→1, có cây |
| 2 | `WATER`, value 2 | Có cây, đủ bồn, luống không vượt 3 | Bồn 6→4, nước luống 0→2 |
| 3 | `HARVEST`, value 5 | Có cây đủ nước, điểm trong miền | Thu cây, nước luống về 0, điểm 0→5 |

Đây là fact đã commit, không phải dữ liệu từ client được mặc nhiên tin. Authority thật phải xác minh yêu cầu trước khi phát fact. Kiểm tra invariant tại replica là hàng rào phát hiện bất nhất, không thay thế xác thực nguồn.

### 7.2. Pose đầy đủ giữ bản mới theo helper

Pose gồm epoch, ID và generation đã bind, revision, tick nguồn, ledger barrier `requiresSeq` và tọa độ tuyệt đối. Mỗi helper giữ một high-water mark, một pose đang hiển thị và tối đa một candidate chờ dependency.

Pose rev 2 phụ thuộc seq 3 phải chờ nếu ledger đang ở 0. Khi cursor bao phủ 3, áp dụng candidate mới nhất, không phát lại mọi vị trí trung gian. Game khác có thể cho tọa độ độc lập chạy ngay, chỉ trì hoãn label thu hoạch; đó là quyết định về dependency, không chỉ về transport.

### 7.3. Thông báo trang trí được phép bỏ

Một thông báo biểu tượng lá có ID và deadline địa phương. Mô hình chỉ đếm quyết định trình bày, không vẽ/phát âm:

- Bản lặp trước deadline không trình bày thêm.
- Đến đúng deadline hoặc muộn hơn bị bỏ.
- Cache đầy có thể bỏ thông báo mới.
- Điểm 5 vẫn đến từ ledger.

Thông tin cần cho quyết định phải có đường khác. HUD đọc trạng thái xác nhận; lỗi cần xử lý phải có nơi tồn tại đủ lâu, không chỉ một hiệu ứng tùy chọn.

### 7.4. Lịch đến khác lịch phát

| Thời điểm nhận `t` | Dữ liệu | Kỳ vọng |
|---:|---|---|
| 1 | Pose rev 2 cần seq 3 | Chờ dependency |
| 2 | Fact seq 3 | Buffer, không cộng điểm sớm |
| 3 | Fact seq 1 | Áp dụng trồng, cursor 1 |
| 4 | Pose rev 1 | Cũ hơn rev 2 đã thấy, bỏ |
| 5 | Fact seq 2 | Tưới rồi drain fact 3; cursor 3, điểm 5 |
| 6 | Fact seq 3 giao lại | Không thêm điểm |
| 7 | Pose rev 3 cần seq 3 | Áp dụng ngay |

Một đơn vị `t` là thời gian giả lập địa phương, không được quảng bá là một mili giây mạng thật.

### 7.5. Lý do thiết kế

1. **Fact không thay thế nhau:** bỏ WATER làm HARVEST mất điều kiện.
2. **Pose thay thế được:** rev 3 đầy đủ đã đủ để biết vị trí hiện tại.
3. **Thông báo có tuổi ích:** một biểu tượng quá muộn không nên bị giao “cho đủ”.
4. **Dependency minh bạch:** tách luồng không xóa quan hệ với ledger.
5. **Phục hồi đúng miền:** gap kinh tế cần baseline; mất trang trí không dừng luật.
6. **Bộ nhớ có trần:** seq window, receipt, candidate và notice đều hữu hạn.

Hằng số nhỏ trong bài phục vụ kiểm chứng, không phải cấu hình khuyến nghị cho mạng thật.

### 7.6. Sơ đồ hợp đồng, không phải sơ đồ transport

```mermaid
flowchart TD
  A["Dữ liệu ứng dụng đã qua kiểm tra nguồn và schema"] --> B{"Thuộc loại nào?"}
  B -->|"Fact kinh tế đã commit"| C["Ledger seq liên tiếp và chống tác dụng lặp"]
  C --> D{"Có thể áp dụng an toàn?"}
  D -->|"Có"| E["Cập nhật state và cursor"]
  D -->|"Gap quá hạn hoặc vượt giới hạn"| F["NEED_BASELINE: không tự đoán lịch sử"]
  B -->|"Pose đầy đủ"| G["So epoch, generation và revision theo helper"]
  G --> H{"Đã đủ dependency?"}
  H -->|"Có"| I["Áp dụng bản mới nhất"]
  H -->|"Chưa"| J["Giữ tối đa một candidate mỗi helper"]
  E --> J
  J -->|"Cursor đã đủ"| I
  B -->|"Notice tùy chọn"| K["ID, deadline địa phương và capacity"]
  K --> L["Trình bày hoặc bỏ; không sửa kinh tế"]
```

Sơ đồ diễn tả trách nhiệm ứng dụng, không cài giao thức hay chỉ định mọi nhánh phải dùng một socket riêng. Cả ledger và pose đều cần kiểm tra phiên; nhánh fact cũng có kiểm tra shape/invariant. Khi thiếu dữ liệu vô thời hạn, baseline phải có quy trình lấy từ nguồn có thẩm quyền, không phải tự tạo một state thuận mắt.

## 8. Thực hành tự chứa bằng JavaScript

Chép toàn bộ khối sau thành một chương trình Node.js rồi chạy. Không cần package ngoài. Code không đọc/ghi file, không mở kết nối, không dùng timer thực và không render hiệu ứng.

Chuỗi delivery không phải mô phỏng TCP/UDP hoàn chỉnh. Nó kiểm tra ứng dụng **sau khi tầng dưới đã giao một message**, với lịch nhận bất lợi. Khi dùng API reliable thật đã giữ thứ tự, phần buffer có thể chỉ còn là kiểm tra invariant hoặc dùng cho ghép/recovery; không mặc định RPC reliable thật sẽ giao đảo trong phạm vi được bảo đảm.

`GardenReplica` nhận baseline đã được tầng điều phối tin cậy. Constructor kiểm tra shape và miền số, nhưng không xác thực nguồn hay cài handshake. Hai stream pose được bind sẵn. `OptionalNotice` chỉ nhận diện bản trình bày tùy chọn.


### 8.1. Đọc schema và kết quả trước khi chạy

| Thành phần | Trường và ý nghĩa |
|---|---|
| Fact | `epoch` là vòng; `seq` là thứ tự ledger; `kind/value` là sự thật đã commit |
| Pose | `id/generation` là object đã bind; `rev` là bản mới theo stream; `sampleTick` thuộc nguồn |
| Barrier | `requiresSeq` là cursor kinh tế tối thiểu để publish pose này |
| Notice | `id` định danh lần trình bày; `expiresAt` trong cùng đồng hồ nhận của fixture |
| `APPLIED` | Message làm tiến state liên quan, có thể drain nhiều fact |
| `BUFFERED` / `WAIT_DEPENDENCY` | Đã giữ hữu hạn, chưa thể áp dụng |
| `DUPLICATE` / `OLD_COVERED` | Không làm lại tác dụng; mức bằng chứng lịch sử khác nhau |
| `REJECTED` / `OLDER` | Không nhận payload sai hợp đồng hoặc không quay về pose cũ |
| `NEED_BASELINE` | Replica đóng băng áp dụng tiếp; yêu cầu quy trình phục hồi bên ngoài model |

Miền số nhỏ, số stream cố định, cửa sổ/receipt hữu hạn và ID notice tối đa 64 ký tự giúp giới hạn dữ liệu giữ lại trong ví dụ. Giới hạn này không tự chứng minh một parser byte hay callback engine thật có cùng bộ nhớ. `now` phải tăng không giảm; có thể có nhiều delivery tại cùng một thời điểm.

### 8.2. Chương trình hoàn chỉnh

```javascript
"use strict";
// Mô hình học tập thuần bộ nhớ. Không socket, timer thực, file hay engine.
let checks = 0;
function ok(condition, label) {
  checks++;
  if (!condition) throw new Error("FAIL: " + label);
}
function eq(actual, expected, label) {
  ok(JSON.stringify(actual) === JSON.stringify(expected), label);
}
function integer(n, min, max) {
  return Number.isSafeInteger(n) && n >= min && n <= max;
}
function exact(o, keys) {
  return o !== null && typeof o === "object" &&
    Object.getPrototypeOf(o) === Object.prototype &&
    Object.keys(o).sort().join("|") === [...keys].sort().join("|");
}
const clone = o => JSON.parse(JSON.stringify(o));
const initial = () => ({
  seeds: 2, tank: 6, bedWater: 0, crop: false, score: 0
});
function validState(s) {
  return exact(s, ["seeds", "tank", "bedWater", "crop", "score"]) &&
    integer(s.seeds, 0, 100) && integer(s.tank, 0, 100) &&
    integer(s.bedWater, 0, 3) && typeof s.crop === "boolean" &&
    integer(s.score, 0, 10000) && (s.crop || s.bedWater === 0);
}
function normalizeEvent(e, epoch) {
  if (!exact(e, ["epoch", "seq", "kind", "value"]) ||
      e.epoch !== epoch || !integer(e.seq, 1, 1000000) ||
      !["PLANT", "WATER", "HARVEST"].includes(e.kind) ||
      !integer(e.value, 1, 100)) return null;
  if (e.kind === "PLANT" && e.value !== 1) return null;
  return {epoch: e.epoch, seq: e.seq, kind: e.kind, value: e.value};
}
function reduceFact(s, e) {
  const n = {...s};
  if (e.kind === "PLANT") {
    if (n.crop || n.seeds < 1) return null;
    n.seeds--; n.crop = true; n.bedWater = 0;
  } else if (e.kind === "WATER") {
    if (!n.crop || e.value > n.tank || n.bedWater + e.value > 3) return null;
    n.tank -= e.value; n.bedWater += e.value;
  } else {
    if (!n.crop || n.bedWater < 2 || n.score + e.value > 10000) return null;
    n.crop = false; n.bedWater = 0; n.score += e.value;
  }
  return validState(n) ? n : null;
}
class GardenReplica {
  constructor({epoch = "garden-1", cursor = 0, state = initial(),
               maxGap = 4, maxBuffered = 4, history = 4,
               gapWait = 8, now = 0} = {}) {
    if (typeof epoch !== "string" || !epoch || epoch.length > 64 ||
        !integer(cursor, 0, 1000000) || !validState(state) ||
        !integer(maxGap, 1, 32) || !integer(maxBuffered, 1, 32) ||
        !integer(history, 1, 32) || !integer(gapWait, 1, 1000) ||
        !integer(now, 0, 1000000)) throw new Error("bad baseline/options");
    this.epoch = epoch; this.cursor = cursor; this.state = clone(state);
    this.maxGap = maxGap; this.maxBuffered = maxBuffered;
    this.history = history; this.gapWait = gapWait; this.now = now;
    this.status = "LIVE"; this.reason = null;
    this.pending = new Map(); this.receipts = new Map(); this.gapSince = null;
    // Hai stream được bind từ baseline; không tự tạo object từ dữ liệu đến.
    this.poses = new Map(["helper-A", "helper-B"].map(id => [id, {
      generation: 1, seen: null, pending: null, applied: null
    }]));
  }
  fail(reason) {
    this.status = "NEED_BASELINE"; this.reason = reason;
    this.pending.clear(); this.gapSince = null;
    for (const p of this.poses.values()) p.pending = null;
    return "NEED_BASELINE";
  }
  advance(now) {
    if (!integer(now, this.now, 1000000)) throw new Error("clock reversed");
    this.now = now;
    if (this.status === "LIVE" && this.gapSince !== null &&
        now - this.gapSince >= this.gapWait) this.fail("GAP_TIMEOUT");
  }
  view() {
    return {epoch: this.epoch, cursor: this.cursor,
      state: clone(this.state), status: this.status,
      pendingFacts: this.pending.size, reason: this.reason};
  }
  flushPoses() {
    for (const p of this.poses.values()) {
      if (p.pending && p.pending.requiresSeq <= this.cursor) {
        p.applied = clone(p.pending); p.pending = null;
      }
    }
  }
  receiveFact(raw, now) {
    this.advance(now);
    if (this.status !== "LIVE") return "NEED_BASELINE";
    const e = normalizeEvent(raw, this.epoch);
    if (!e) return "REJECTED";
    const sig = JSON.stringify(e);
    if (e.seq <= this.cursor) {
      if (this.receipts.has(e.seq) && this.receipts.get(e.seq) !== sig)
        return this.fail("FACT_CONFLICT");
      return this.receipts.has(e.seq) ? "DUPLICATE" : "OLD_COVERED";
    }
    if (e.seq > this.cursor + this.maxGap) return this.fail("GAP_WINDOW");
    if (this.pending.has(e.seq)) {
      if (JSON.stringify(this.pending.get(e.seq)) !== sig)
        return this.fail("FACT_CONFLICT");
      return "DUPLICATE_BUFFERED";
    }
    // Event kế tiếp được phép lấp gap dù buffer đang đầy.
    if (e.seq !== this.cursor + 1 && this.pending.size >= this.maxBuffered)
      return this.fail("BUFFER_LIMIT");
    this.pending.set(e.seq, e);
    while (this.pending.has(this.cursor + 1)) {
      const next = this.pending.get(this.cursor + 1);
      const candidate = reduceFact(this.state, next);
      if (!candidate) return this.fail("INVALID_FACT_SEQUENCE");
      this.state = candidate; this.cursor = next.seq;
      this.pending.delete(next.seq);
      this.receipts.set(next.seq, JSON.stringify(next));
      while (this.receipts.size > this.history)
        this.receipts.delete(this.receipts.keys().next().value);
    }
    if (this.pending.size === 0) this.gapSince = null;
    else if (this.gapSince === null) this.gapSince = now;
    this.flushPoses();
    return e.seq <= this.cursor ? "APPLIED" : "BUFFERED";
  }
  receivePose(raw, now) {
    this.advance(now);
    if (this.status !== "LIVE") return "NEED_BASELINE";
    if (!exact(raw, ["epoch", "id", "generation", "rev", "sampleTick",
                     "requiresSeq", "x", "y"]) ||
        raw.epoch !== this.epoch || !this.poses.has(raw.id) ||
        raw.generation !== this.poses.get(raw.id).generation ||
        !integer(raw.rev, 1, 1000000) ||
        !integer(raw.sampleTick, 0, 1000000) ||
        !integer(raw.requiresSeq, 0, 1000000) ||
        !Number.isFinite(raw.x) || !Number.isFinite(raw.y) ||
        Math.abs(raw.x) > 100 || Math.abs(raw.y) > 100) return "REJECTED";
    const s = {epoch: raw.epoch, id: raw.id, generation: raw.generation,
      rev: raw.rev, sampleTick: raw.sampleTick, requiresSeq: raw.requiresSeq,
      x: raw.x, y: raw.y};
    const p = this.poses.get(s.id);
    if (p.seen) {
      if (s.rev < p.seen.rev) return "OLDER";
      if (s.rev === p.seen.rev) {
        if (JSON.stringify(s) !== JSON.stringify(p.seen))
          return this.fail("POSE_CONFLICT");
        return "DUPLICATE";
      }
      if (s.sampleTick < p.seen.sampleTick ||
          s.requiresSeq < p.seen.requiresSeq)
        return this.fail("POSE_CLOCK_OR_BARRIER_REGRESSION");
    }
    p.seen = s; // Một high-water mark và tối đa một candidate mỗi stream.
    if (s.requiresSeq > this.cursor) {
      p.pending = s;
      return "WAIT_DEPENDENCY";
    }
    p.applied = clone(s); p.pending = null;
    return "APPLIED";
  }
  pose(id) {
    const p = this.poses.get(id);
    return p && p.applied ? clone(p.applied) : null;
  }
}
// Mô phỏng hiệu ứng phụ TÙY CHỌN: chỉ ghi nhận ID, không vẽ/phát âm.
class OptionalNotice {
  constructor(epoch, capacity = 3) {
    if (typeof epoch !== "string" || !epoch || epoch.length > 64 ||
        !integer(capacity, 1, 32))
      throw new Error("bad notice options");
    this.epoch = epoch; this.capacity = capacity;
    this.now = 0; this.seen = new Map(); this.count = 0;
  }
  receive(n, now) {
    if (!integer(now, this.now, 1000000)) throw new Error("clock reversed");
    this.now = now;
    for (const [id, end] of this.seen)
      if (end <= now) this.seen.delete(id);
    if (!exact(n, ["epoch", "id", "expiresAt"]) ||
        n.epoch !== this.epoch || typeof n.id !== "string" || !n.id ||
        n.id.length > 64 ||
        !integer(n.expiresAt, 0, 1000000)) return "REJECTED";
    if (now >= n.expiresAt) return "EXPIRED";
    if (this.seen.has(n.id)) return "DUPLICATE";
    if (this.seen.size >= this.capacity) return "DROPPED_CAPACITY";
    this.seen.set(n.id, n.expiresAt); this.count++;
    return "PRESENTATION_ONLY";
  }
}
const E = (seq, kind, value = 1, epoch = "garden-1") =>
  ({epoch, seq, kind, value});
const P = (rev, x, requiresSeq = 0, id = "helper-A") => ({
  epoch: "garden-1", id, generation: 1, rev, sampleTick: rev * 10,
  requiresSeq, x, y: 0
});
const facts = [E(1, "PLANT"), E(2, "WATER", 2), E(3, "HARVEST", 5)];
const expected = {seeds: 1, tank: 4, bedWater: 0, crop: false, score: 5};

// Case: thứ tự đến và thứ tự phụ thuộc không phải cùng một thứ.
const r = new GardenReplica();
const trace = [];
function record(t, lane, result) {
  trace.push({t, lane, result, cursor: r.cursor, score: r.state.score});
}
record(1, "pose", r.receivePose(P(2, 4, 3), 1));
record(2, "facts", r.receiveFact(facts[2], 2));
record(3, "facts", r.receiveFact(facts[0], 3));
record(4, "pose", r.receivePose(P(1, 2, 0), 4));
record(5, "facts", r.receiveFact(facts[1], 5));
record(6, "facts", r.receiveFact(facts[2], 6));
record(7, "pose", r.receivePose(P(3, 6, 3), 7));
eq(r.state, expected, "case economy");
eq(r.pose("helper-A").x, 6, "latest full state");
eq(r.cursor, 3, "fact cursor");
eq(trace.map(x => x.result),
 ["WAIT_DEPENDENCY", "BUFFERED", "APPLIED", "OLDER",
  "APPLIED", "DUPLICATE", "APPLIED"], "case trace");

// Kiểm thử mọi hoán vị ba fact, thêm bản giao lại không sinh thưởng lần hai.
function permutations(a) {
  if (a.length === 0) return [[]];
  return a.flatMap((v, i) => permutations(a.filter((_, j) => i !== j))
    .map(rest => [v, ...rest]));
}
for (const order of permutations(facts)) {
  const q = new GardenReplica();
  order.forEach((e, i) => q.receiveFact(e, i));
  eq(q.state, expected, "permuted facts");
  for (const e of facts) eq(q.receiveFact(e, 4), "DUPLICATE", "repeated fact");
  eq(q.state, expected, "no repeated reward");
}
for (const order of permutations([P(1, 1), P(2, 2), P(3, 3)])) {
  const q = new GardenReplica();
  order.forEach((s, i) => q.receivePose(s, i));
  eq(q.pose("helper-A").rev, 3, "pose permutation highest rev");
  eq(q.pose("helper-A").x, 3, "pose value");
}
// Tất cả 120 lịch xen kẽ fact/pose đều phải hội tụ như nhau.
for (const order of permutations([
  ...facts.map(data => ({lane: "fact", data})),
  {lane: "pose", data: P(2, 4, 3)},
  {lane: "pose", data: P(3, 6, 3)}
])) {
  const q = new GardenReplica();
  order.forEach((item, i) => item.lane === "fact" ?
    q.receiveFact(item.data, i) : q.receivePose(item.data, i));
  eq(q.status, "LIVE", "mixed schedule live");
  eq(q.cursor, 3, "mixed schedule cursor");
  eq(q.state, expected, "mixed schedule economic state");
  eq(q.pose("helper-A").x, 6, "mixed schedule latest pose");
  facts.forEach(e => q.receiveFact(e, 6));
  q.receivePose(P(3, 6, 3), 6);
  eq(q.state, expected, "mixed duplicate economic isolation");
  eq(q.pending.size, 0, "mixed schedule drains");
  ok(q.receipts.size <= q.history, "mixed receipt bound");
}
// Entity stream B không bị rev cao của A làm mất dữ liệu.
const separate = new GardenReplica();
separate.receivePose(P(100, 10), 0);
eq(separate.receivePose(P(1, 2, 0, "helper-B"), 1), "APPLIED", "per stream");
eq(separate.pose("helper-B").rev, 1, "B revision independent");
// Bỏ S2 an toàn vì S3 là bản đầy đủ, không phải delta.
const loss = new GardenReplica();
loss.receivePose(P(1, 1), 0); loss.receivePose(P(3, 3), 1);
eq(loss.pose("helper-A").x, 3, "missing full snapshot");
// Chờ dependency chỉ giữ bản mới nhất, không xếp hàng lịch sử pose.
const wait = new GardenReplica();
wait.receivePose(P(2, 2, 3), 0); wait.receivePose(P(3, 3, 3), 1);
eq(wait.pose("helper-A"), null, "barrier waits");
for (const e of facts) wait.receiveFact(e, 2);
eq(wait.pose("helper-A").rev, 3, "barrier flush latest");
// Timeout là UNKNOWN đối với việc bản gốc đã commit ở nơi khác.
const gap = new GardenReplica({gapWait: 8});
gap.receiveFact(facts[2], 2); gap.advance(10);
eq(gap.status, "NEED_BASELINE", "half-open gap deadline");
eq(gap.cursor, 0, "do not skip fact");
eq(gap.receiveFact(facts[0], 11), "NEED_BASELINE", "freeze after gap");
const before = new GardenReplica({gapWait: 8});
before.receiveFact(facts[2], 2);
before.receiveFact(facts[0], 9); before.receiveFact(facts[1], 9);
eq(before.state, expected, "recover before deadline");
const boundary = new GardenReplica({gapWait: 8});
boundary.receiveFact(facts[2], 2);
eq(boundary.receiveFact(facts[0], 10), "NEED_BASELINE", "exact boundary");
// Giới hạn buffer không được tự xóa fact quan trọng để tiếp tục.
const bounded = new GardenReplica({maxBuffered: 1});
eq(bounded.receiveFact(facts[2], 0), "BUFFERED", "first future fact");
eq(bounded.receiveFact(facts[0], 1), "APPLIED", "next bypasses buffer cap");
eq(bounded.receiveFact(facts[1], 2), "APPLIED", "drain with cap");
eq(bounded.state, expected, "bounded final");
const overflow = new GardenReplica({maxBuffered: 1});
overflow.receiveFact(facts[2], 0);
eq(overflow.receiveFact(facts[1], 1), "NEED_BASELINE", "future cap fail");
const windowed = new GardenReplica({maxGap: 2});
eq(windowed.receiveFact(facts[2], 0), "NEED_BASELINE", "gap window fail");
// Payload sai: không áp dụng fact hay pose lỗi.
const malformed = new GardenReplica();
const oldView = malformed.view();
eq(malformed.receiveFact({...facts[0], value: 0}, 0), "REJECTED", "invalid fact");
eq(malformed.view(), oldView, "no economic mutation");
eq(malformed.receivePose({...P(1, 0), x: NaN}, 0), "REJECTED", "finite position");
eq(malformed.receivePose({...P(1, 0), generation: 2}, 0), "REJECTED", "generation");
eq(malformed.receivePose({...P(1, 0), epoch: "old"}, 0), "REJECTED", "epoch");
eq(malformed.receiveFact(E(1, "HARVEST", 5), 0), "NEED_BASELINE",
 "semantically impossible committed stream");
// Cùng seq/rev nhưng nội dung khác là lỗi hợp đồng, không last-arrival-wins.
const conflict = new GardenReplica();
conflict.receiveFact(facts[0], 0);
eq(conflict.receiveFact(E(1, "WATER", 1), 1), "NEED_BASELINE", "fact conflict");
const poseConflict = new GardenReplica();
poseConflict.receivePose(P(1, 1), 0);
eq(poseConflict.receivePose(P(1, 2), 1), "NEED_BASELINE", "pose conflict");
// Baseline đáng tin cậy đã chứa cursor 3, không phát lại hiệu ứng/điểm cũ.
const baseline = new GardenReplica({cursor: 3, state: expected, now: 20});
eq(baseline.receiveFact(facts[0], 20), "OLD_COVERED", "baseline covered");
eq(baseline.state, expected, "no replay after baseline");
// Receipt chỉ hữu hạn: không tuyên bố so payload của lịch sử đã bỏ.
const shortHistory = new GardenReplica({history: 1});
facts.forEach(e => shortHistory.receiveFact(e, 0));
eq(shortHistory.receiveFact(facts[0], 1), "OLD_COVERED", "history bounded");
eq(shortHistory.receipts.size, 1, "history cap");
// Dữ liệu đã nhận là snapshot nội bộ; không giữ alias do caller sửa.
const alias = new GardenReplica();
const mutable = P(1, 3);
alias.receivePose(mutable, 0); mutable.x = 99;
eq(alias.pose("helper-A").x, 3, "input alias isolated");
const external = alias.pose("helper-A"); external.x = 88;
eq(alias.pose("helper-A").x, 3, "output alias isolated");
// Thông báo tùy chọn dùng deadline địa phương, không mang phần thưởng.
const notice = new OptionalNotice("garden-1", 1);
const n = {epoch: "garden-1", id: "harvest-3", expiresAt: 10};
eq(notice.receive(n, 5), "PRESENTATION_ONLY", "notice once");
eq(notice.receive(n, 6), "DUPLICATE", "notice duplicate");
eq(notice.receive({...n, id: "another"}, 7), "DROPPED_CAPACITY", "notice cap");
eq(notice.receive(n, 10), "EXPIRED", "notice exact deadline");
eq(notice.count, 1, "only one logical notice");
eq(r.state, expected, "notices cannot change economy");
console.log(JSON.stringify({checks, trace, final: r.view(),
  helperA: r.pose("helper-A"), logicalNotices: notice.count}, null, 2));

```

## 9. Đọc kết quả, không chỉ nhìn số test

Chương trình in `checks:922`. Đây là số assertion đã chạy, không phải số người dùng, packet hay kịch bản mạng thật. Trong đó có cả 120 hoán vị của ba fact và hai pose, mỗi lịch được kiểm tra bằng cùng invariant kinh tế.

Trace chính phải có các kết quả sau:

| `t` | Kết quả nhận | Cursor | Điểm |
|---:|---|---:|---:|
| 1 | `WAIT_DEPENDENCY` | 0 | 0 |
| 2 | `BUFFERED` | 0 | 0 |
| 3 | `APPLIED` | 1 | 0 |
| 4 | `OLDER` | 1 | 0 |
| 5 | `APPLIED` | 3 | 5 |
| 6 | `DUPLICATE` | 3 | 5 |
| 7 | `APPLIED` | 3 | 5 |

State cuối:

- Hạt còn 1, bồn còn 4, luống không có cây và nước luống 0.
- Điểm bằng 5, không phải 10.
- Helper A ở x=6, y=0, rev=3, sampleTick=30, requiresSeq=3.
- Không còn fact chờ; replica `LIVE`.
- Bộ đếm notice tùy chọn bằng 1, không tác động state kinh tế.

### 9.1. “Áp dụng” là áp dụng phần nào?

Khi fact 2 tới ở `t=5`, hàm trả một lần `APPLIED` nhưng drain được cả fact 2 lẫn fact 3 đã chờ. Không được dùng số callback trả `APPLIED` như số thao tác kinh tế. Cursor và state mới là bằng chứng đúng ở đây.

Pose rev 1 bị bỏ sau khi rev 2 đã được **thấy**, mặc dù rev 2 còn chờ barrier. Đây là chính sách không quay về mẫu cũ hơn trong cùng stream. Nó có thể tạo khoảng chờ hiển thị; nếu game muốn dùng pose cũ tạm thời thì phải thiết kế rõ nhánh đó, không âm thầm hạ revision đã thấy.

### 9.2. Prefix hợp lệ không phải giao dịch gộp cả buffer

`reduceFact` tính candidate cho **một fact** trước khi đổi state. Nếu fact tiếp theo vi phạm invariant, replica dừng tại prefix hợp lệ gần nhất. Cả chuỗi buffer không được coi là một giao dịch nguyên tử có rollback mọi fact trước đó.

Ví dụ: fact 1 trồng hợp lệ; fact 2 được gắn WATER nhưng yêu cầu vượt sức chứa. Prefix cursor 1 vẫn có cây và đã dùng một hạt. Hệ thống không hoàn nguyên fact 1 để giả như chưa có gì. Nó yêu cầu baseline từ nguồn có thẩm quyền và không tiếp tục đoán.

Ứng dụng thật có thể dùng các event chứa snapshot giao dịch nguyên tử phức tạp hơn. Khi đó ranh giới transaction phải được cấp bởi mô hình authority, không do số packet gom chung quyết định.

### 9.3. Giới hạn bộ nhớ và liveness

| Phần | Trần trong cấu hình mặc định | Khi thiếu/đầy |
|---|---:|---|
| Seq đi trước cursor | 4 | Vượt cửa sổ → `NEED_BASELINE` |
| Fact tương lai trong buffer | 4 | Không tự vứt fact để chạy tiếp |
| Receipt so payload gần nhất | 4 | Bản cũ hơn vẫn không chạy lại, nhưng không so lại payload lịch sử |
| Stream pose đã bind | 2 | ID lạ bị từ chối |
| Candidate pose chờ | 1 mỗi helper | Candidate mới thay cũ |
| Notice đang giữ ID | 3 | Có thể bỏ notice mới |
| Gap liên tục | 8 đơn vị thời gian nhận | Tới deadline → `NEED_BASELINE` |

Fact tiếp theo đúng cursor được phép lấp gap dù buffer tương lai đang đầy. Nếu ngược lại, buffer đầy có thể ngăn chính dữ liệu cần để giải phóng nó.

Timer gap không được gia hạn chỉ vì có thêm fact tương lai. Trong model, nó bắt đầu ở lần xuất hiện gap đang chờ và được xóa khi buffer trống. Nhận một phần prefix nhưng vẫn còn gap không làm “quên” tuổi chờ đã có. Đây là chính sách bảo thủ để tránh chờ vô tận, không phải mô hình retransmission của transport.

Candidate pose phụ thuộc một cursor xa nhưng chưa có fact tương lai không tự khởi động timer gap. Bộ nhớ vẫn bị chặn ở một candidate mỗi helper, nhưng demo **không bảo đảm tiến triển** cho nhánh đó. Adapter thực phải có stale/dependency timeout và quy tắc xin baseline hoặc hạ cấp presentation thích hợp. Không được lấy assertion bộ nhớ có trần làm bằng chứng liveness hoàn chỉnh.

### 9.4. Điều code chưa chứng minh

- Không có mất gói vật lý, băng thông, congestion control, MTU, phân mảnh hay retransmission thật.
- Không có xác thực nguồn, mã hóa, chống giả mạo hay authority yêu cầu.
- Không kiểm tra parser byte, schema trên đường truyền, compression hoặc delta baseline.
- Không có sequence wrap-around; seq/rev chỉ tăng trong miền số nguyên nhỏ và đổi baseline trước khi vượt miền.
- Không có spawn/despawn động, host migration, reconnect handshake hoặc đồng bộ đĩa.
- Không có interpolation, extrapolation hay hình ảnh thực; pose chỉ là object số.
- Không có exactly-once bền vững khi tiến trình authority mất bộ nhớ.
- Notice dùng deadline cùng đồng hồ nhận của fixture; không đem `expiresAt` kiểu này giữa hai máy không cùng gốc thời gian.
- Constructor baseline là ranh giới tin cậy đã giả định. Không dùng nó làm API “ai cũng được gửi state mới”.

Code kiểm tra lỗi logic của hợp đồng. Sau khi tích hợp, vẫn phải chứng minh lời gọi engine và vòng đời thực đúng với hợp đồng đó.

## 10. Ánh xạ sang engine mà không gắn nhãn quá mức

Một quy trình triển khai tốt bắt đầu bằng bảng tác vụ, không bắt đầu bằng một annotation phủ lên mọi hàm.

### 10.1. Bảng thiết kế cần lưu cùng tính năng

Mỗi mục nên có:

1. Nguồn có thẩm quyền.
2. Loại dữ liệu: request, confirmed fact, full snapshot, delta hay presentation.
3. Khóa phiên/object/generation.
4. Miền thứ tự và ID.
5. Mode/channel hay loại stream đã chọn.
6. Kích thước/tần suất dự kiến, hàng đợi tối đa.
7. Dependency giữa các miền.
8. Thời hạn và ngữ nghĩa timeout.
9. Nhánh phục hồi, bao gồm baseline và callback cũ.
10. Bằng chứng kiểm tra: model, engine, thiết bị hay người chơi.

Ví dụ một dòng hợp lý:

“Fact kinh tế nhà kính do server quyết định; ledger seq theo vòng; reliable theo stream kinh tế; client áp dụng liên tiếp; thiếu seq quá ngưỡng thì xin baseline state+cursor; callback baseline cũ không được publish; UI không tự tăng điểm vì toast.”

Một dòng thiếu là:

“Điểm quan trọng nên reliable.”

### 10.2. Dùng Godot hoặc Unity theo tài liệu của đúng phiên bản

Trong Godot, xác định transfer mode, channel và quy tắc RPC của đúng peer backend. Chia chat khỏi gameplay khi độc lập; chia các luồng newest-wins không liên quan để revision hoặc thứ tự của bên này không loại dữ liệu bên kia. Chỉ dùng `unreliable_ordered` cho tập mẫu mà bỏ mẫu cũ là chấp nhận được.

Trong Unity NGO, kiểm tra phạm vi `NetworkObject` của bảo đảm thứ tự và vòng đời object. Đừng chia hai RPC phụ thuộc lên hai object rồi dựa vào thứ tự thời gian gọi cục bộ. Có thể dùng một nơi điều phối, cùng miền sequence hoặc dependency ứng dụng; chọn cách đơn giản nhất đúng với kiến trúc.

Các ví dụ engine này không phải ma trận tương đương chính xác giữa API. Tên mode, cách packetize, khả năng backend và phiên bản đều ảnh hưởng. Bài không cung cấp RPC chạy trực tiếp vì chương trình thực hành muốn cô lập ngữ nghĩa khỏi việc thiết lập mạng thật.

### 10.3. Nhận message rồi chuyển vào đâu?

Adapter nên tách ba vùng:

- **Ingress đã kiểm tra:** xác định sender/phiên, schema và giới hạn theo cơ chế được hỗ trợ.
- **Simulation hoặc replica state:** thao tác theo tick/sequence và luật có thẩm quyền.
- **Presentation:** đọc state và tiêu thụ thông báo tùy chọn, không tự quyết lại giao dịch.

Không để callback render và callback networking cùng sửa bồn nước tùy thứ tự scheduler. Nếu API chạy ở thread khác, chuyển quyền sở hữu qua cơ chế đồng bộ phù hợp engine; lớp JavaScript một luồng trong demo không chứng minh thread safety.

Khi thay scene hoặc reconnect, tăng context/generation thích hợp, hủy callback cũ và nạp baseline theo handshake. Một epoch trong payload chỉ là định danh; nó không xác thực chính nó.

### 10.4. Bootstrap và đổi baseline

Một baseline thực cần đi cùng:

- ID phiên/vòng và nội dung/schema tương thích.
- Cursor của ledger đã bao phủ.
- State kinh tế nhất quán với cursor.
- Danh sách object/generation được bind.
- Revision/ticket của yêu cầu đồng bộ để từ chối kết quả bất đồng bộ cũ.
- Chính sách notice: có hiện lại lịch sử hay chỉ đọc state hiện tại?

Ở model, tạo `new GardenReplica({cursor:3,state:expected,now:20})` chứng minh khi baseline đã bao phủ fact 1 thì nhận lại fact 1 không tăng thưởng. Nó không chứng minh baseline đúng hay được tải nguyên vẹn.

Nếu baseline tải theo nhiều phần, không publish nửa luống mới với nửa inventory cũ. Stage, validate và chuyển một snapshot hợp lệ vào nơi sở hữu state. Việc tải đáng tin cậy không tự tạo nguyên tử cho đối tượng game.

### 10.5. Hiển thị trung thực khi chưa rõ

Nên phân biệt ít nhất:

| Trạng thái UI | Người dùng có thể hiểu |
|---|---|
| Chưa gửi/không có ý định | Chưa bắt đầu hành động |
| Đang chờ kết quả | Có yêu cầu, chưa có xác nhận nghiệp vụ |
| Kết quả chưa rõ, đang đồng bộ | Không kết luận thất bại hay thành công; chặn thao tác trùng nếu cần |
| Đã xác nhận | Giá trị có thẩm quyền đã biết |
| Bị từ chối | Có kết quả nghiệp vụ rõ, nêu lý do có ích |
| Không thể tiếp tục phiên | Đường phục hồi đã thất bại theo chính sách; cho người dùng lựa chọn thích hợp |

Một biểu tượng mạng xanh không nên thay thế những trạng thái này. Người chơi quan tâm nước và điểm có đúng không, không chỉ socket còn được báo connected hay không.

## 11. Ước lượng chi phí và lập bằng chứng

### 11.1. Một phép tính tải hữu ích nhưng không phải benchmark

Giả sử nhóm thiết kế **ước lượng**:

- 2 helper.
- Mỗi snapshot đã mã hóa dự kiến 64 byte.
- 20 snapshot/giây/helper.
- Bình quân 3 fact/giây, mỗi fact dự kiến 96 byte.

Phần payload snapshot tới một người nhận:

\[
B_{\text{pose}} = 2 \times 20 \times 64 = 2560\ \text{byte/giây}
\]

Payload fact:

\[
B_{\text{fact}} = 3 \times 96 = 288\ \text{byte/giây}
\]

Tổng payload dự kiến 2848 byte/giây, chưa có header, ACK, handshake, mã hóa, retransmission, batching, overhead engine hoặc dữ liệu khác. JSON trong chương trình không được đo là 64 hay 96 byte; đây là giả định độc lập để học cách lập ngân sách.

Nếu có 4 người nhận riêng biệt cùng dữ liệu, một cấu hình gửi unicast lặp có thể nhân phần gửi tương ứng. Không tự giả định multicast hoặc tính năng nền tảng chưa có. Băng thông đủ cũng không chứng minh độ trễ đủ tốt, và unreliable không chắc luôn rẻ hơn trong mọi cấu hình.

### 11.2. Thêm reliable vào mọi pose sẽ tích lịch sử như thế nào?

Nếu nguồn tạo 20 mẫu/giây nhưng ứng dụng chỉ xử lý hữu ích 10 mẫu/giây trong một giai đoạn, một hàng FIFO không coalescing có thể tăng thêm 10 mẫu mỗi giây. Đây là mô hình số học về tốc độ sản xuất/tiêu thụ, không phải khẳng định transport cụ thể sẽ xếp hàng không giới hạn.

Với dữ liệu thay thế được, coalescing **trước khi giao tầng gửi** thường có ý nghĩa hơn là để 100 mẫu cũ nằm trong hàng reliable rồi hy vọng bên nhận bỏ hết. Phải kiểm tra thư viện có hỗ trợ queue/replace/expiry ở đâu; không thể tùy tiện rút bytes đã đưa vào một byte-stream.

Với fact, coalescing chỉ hợp lệ nếu đã chuyển sang một snapshot hoặc phép hợp có ngữ nghĩa được chứng minh. Xóa các fact ở giữa không phải tối ưu hóa vô hại.

### 11.3. Bộ test tối thiểu theo tầng

| Tầng | Kiểm tra | Điều không suy rộng |
|---|---|---|
| Reducer thuần | Invariant, thứ tự, trùng lặp | Chưa có engine |
| Delivery object giả lập | Đảo lịch, thiếu, lặp, timeout | Không phải đo packet thật |
| Adapter engine | Mode/channel, object lifecycle, callback order | Chưa nói thiết bị mọi nền tảng đều như nhau |
| Môi trường thử có kiểm soát | Tải, latency/jitter/loss được phép và tái lập | Không coi một LAN tốt là đại diện mọi đường mạng |
| Trải nghiệm người chơi | Phản hồi, chờ, lỗi có hiểu được không | Không suy từ số packet rằng mọi người đều thấy công bằng |
| Recovery | Rebind/baseline và thao tác đang chưa rõ | Chưa có lưu bền nếu backend chưa kiểm tra |

Trong phạm vi bài, ta chỉ chạy hai hàng đầu. Khi làm dự án thật, dùng công cụ mô phỏng chính thức phù hợp môi trường được phép của nhóm. Không thử lỗi trên phiên công cộng hay dịch vụ không thuộc phạm vi kiểm thử.

### 11.4. Chọn số đo theo hợp đồng

Với ledger:

- Cursor có tiến liên tiếp không?
- Có prefix sai invariant không?
- Từ lúc phát hiện gap đến yêu cầu baseline bao lâu theo đồng hồ nào?
- Có cộng thưởng lần hai khi giao lại hoặc rebind không?
- Khi receipt bị loại, code trả kết quả hữu hạn đúng như tài liệu không?

Với snapshot:

- Revision có bao giờ lùi trong một stream không?
- Mẫu của A có làm mất mẫu hợp lệ của B không?
- Tuổi presentation có bị giấu khi không có mẫu mới không?
- Candidate chờ barrier có trần và có nhánh stale/recovery không?
- Giá trị hiển thị có thuộc generation đang bind không?

Với notice:

- Có bị lặp cùng ID trong cửa sổ còn ích không?
- Notice quá hạn có bị phát lại sau scene change không?
- Mất notice có làm mất thông tin bắt buộc không?
- Presentation có vô tình thay điểm hoặc tài nguyên không?

Các số này trả lời những câu hỏi khác nhau. Không gộp chúng thành “tỉ lệ network tốt” duy nhất.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Hệ quả | Hướng sửa |
|---|---|---|---|
| Đặt reliable cho mọi message | Phân loại theo cảm giác quan trọng | Hàng cũ tích lại, trạng thái mới bị trễ | Tách fact không thể bỏ khỏi snapshot thay được; coalesce tại nơi cho phép |
| Robot giật lùi | Lấy callback đến sau làm mẫu mới | Bản cũ ghi đè bản mới | Revision theo stream, không chỉ thời gian nhận |
| Robot B đứng yên khi A cập nhật mạnh | Dùng high-water mark chung | Rev nhỏ của B bị coi cũ | Tách khóa theo object/generation/stream |
| Mất thao tác nhấn một lần | Nhét cạnh nhấn vào mẫu dễ mất | Ý định không tới luật | ID thao tác và hợp đồng xác nhận/phục hồi hoặc biểu diễn lịch sử thích hợp |
| Nước/điểm nhân đôi | Chạy lại delta cho mỗi lần giao | Sai kinh tế | Cursor/receipt/ID logic, authority commit và state projection |
| Cây được thu trước khi trồng | Dựa vào thứ tự giữa hai channel | Bản sao không hợp lệ | Cùng miền thứ tự hoặc dependency/barrier/baseline |
| Trông như đứng hình nhưng UI vẫn báo ổn | Chờ gap không có deadline | Phiên treo không rõ | Timer địa phương, status thiếu đồng bộ và recovery hữu hạn |
| Buffer tăng mãi | Giữ mọi fact/pose đến sau | Vượt bộ nhớ, làm việc với lịch sử cũ | Cap/window, newest candidate cho snapshot, không âm thầm bỏ fact |
| Buffer đầy chặn luôn fact cần lấp gap | Kiểm tra cap trước mọi message | Không thể tự giải phóng | Cho next contiguous fact đi qua đường drain được chứng minh an toàn |
| “Đã gửi” được hiển thị thành “Đã lưu” | Nhầm ACK vận chuyển với commit/lưu bền | Mất niềm tin và thao tác trùng | Tách trạng thái gửi, xác nhận nghiệp vụ và durability |
| Delta nhận thiếu baseline vẫn áp dụng | Tưởng revision cao là đủ | State sai dù số thứ tự tăng | Baseline ID/recovery hoặc full snapshot |
| Scene mới nhận lại dữ liệu cũ | Chỉ kiểm tra tên entity | Hồi sinh sai object hay phát hiệu ứng cũ | Epoch/generation/ticket, unbind và hủy callback cũ |
| Notice quá muộn vẫn xuất hiện | Mọi thứ đi reliable và không có hạn ích | Phản hồi sai ngữ cảnh | TTL hoặc render từ state; không đặt logic bắt buộc vào notice |
| Đổi channel mà vẫn chậm | Hiểu channel là băng thông độc lập | Che khuất nguồn tắc nghẽn chung | Đo toàn kết nối, kích thước, tần suất, queue và backend thực |
| Timeout bị coi là chắc chắn thất bại | Không có kết quả nghiệp vụ nên tự kết luận | Retry ID mới gây nhiều tác dụng | Trạng thái UNKNOWN, query/reconcile cùng ID theo hợp đồng |
| Bản sao kiểm tra invariant rồi bỏ xác thực | Nhầm đúng shape với đúng nguồn | Nơi không có thẩm quyền sửa luật | Xác thực/ủy quyền trong stack dự án; demo chỉ giả định nguồn hợp lệ |

Đặc biệt, không chữa một invariant sai bằng cách tự chỉnh điểm hoặc bồn cho “có vẻ hợp lý”. Khi stream đã không thể áp dụng, đồng bộ lại từ nguồn có thẩm quyền có thể tốt hơn việc tự sáng tác lịch sử.

## Bài thực hành

Các bài dưới đây độc lập. Mỗi bài tạo instance mới với trạng thái ban đầu, trừ khi đề nói khác. Dùng các hàm `E`, `P` và `facts` trong chương trình; không dùng state đã bị thay đổi từ trace chính.

### Bài 1 — Phân loại sáu tác vụ

Một game nhà kính có:

A. Giá trị tuyệt đối x/y của robot, gửi đều, mỗi mẫu đầy đủ.  
B. Sự kiện đã chuyển hai nước từ bồn sang luống.  
C. Hạt lá trang trí sau thu hoạch, mất không ảnh hưởng thông tin bắt buộc.  
D. Một cạnh nhấn “xác nhận sẵn sàng” mà UI đang chờ kết quả.  
E. Một thông báo lỗi inventory cần người dùng chọn cách xử lý.  
F. Một delta vị trí phụ thuộc chính xác snapshot revision 10.

Với mỗi mục, nêu có thể bỏ khi có bản mới hơn không, cần thứ tự/dependency gì, và chọn cách truyền/phục hồi khởi đầu. Không trả lời chỉ bằng TCP/UDP.

### Bài 2 — Giải một lịch xen kẽ

Tạo `r=new GardenReplica()`. Giao theo thứ tự:

1. `P(3,6,3)` ở t=0.
2. `facts[2]` ở t=1.
3. `facts[1]` ở t=2.
4. `P(2,4,3)` ở t=3.
5. `facts[0]` ở t=4.

Cho biết kết quả trả về từng bước, cursor/điểm cuối, pose áp dụng và số fact còn chờ. Thêm một lần giao lại `facts[2]` ở t=5 thì thay đổi gì?

### Bài 3 — Deadline là nửa mở, không phải ước lượng

Hai replica độc lập đều có `gapWait:8`. Cả hai nhận fact seq 3 ở t=2.

- A nhận fact seq 1 ở t=9 và fact seq 2 cũng ở t=9.
- B nhận fact seq 1 ở t=10, rồi fact seq 2 ở t=10.

Nêu state/status cuối từng replica. B có thể kết luận authority chưa thu hoạch không? Vì sao?

### Bài 4 — Full state, delta và miền revision

Ba snapshot đầy đủ của một helper có `(rev,x)=(1,10),(2,20),(3,35)`. Chỉ nhận rev 1 rồi rev 3 rồi rev 2.

a. Nếu dùng newest-wins, x cuối là bao nhiêu?  
b. Nếu thay bằng delta nối tiếp `+10,+10,+15` từ baseline 0, bỏ delta thứ hai rồi cộng phần còn lại cho ra gì? Điều đó chứng minh gì?  
c. Trong một instance khác, nhận `P(100,10,0,"helper-A")` rồi `P(1,2,0,"helper-B")`. Revision và x của B là bao nhiêu? Có được dùng một high-water mark chung không?

Không coi delta ở b là dữ liệu hợp lệ cho API `receivePose`; b là phép đối chiếu ngữ nghĩa riêng.

### Bài 5 — Cap, baseline và lịch sử hữu hạn

Tạo hai replica độc lập `maxBuffered:1`:

- A nhận seq 3 ở t=0, seq 2 ở t=1, seq 1 ở t=2.
- B nhận seq 3 ở t=0, seq 1 ở t=1, seq 2 ở t=2.

a. So sánh status/cursor/điểm cuối.  
b. Tạo C với `history:1`, nhận 1,2,3 ở t=0 rồi giao lại seq 1 ở t=1. Tên kết quả là gì? Điểm? Có còn bằng chứng so payload seq 1 không?  
c. Tạo D từ baseline tin cậy `cursor:3,state:expected,now:20`. Giao lại seq 1 ở t=20. Có nên phát lại thưởng và mọi hiệu ứng lịch sử không?

### Bài 6 — Thiết kế bằng chứng, không nhầm tầng

Một thao tác logic `harvest-op-7` được authority commit đúng một lần ở t=4, tăng điểm từ 0 lên 5. Kết quả trả về chưa tới client. Client timeout ở t=8. Authority vẫn chạy và còn receipt của thao tác. Tất cả thời điểm trong đề là một timeline giả lập, không phải phép đo đồng hồ khác máy.

a. UI nên gọi trạng thái ở t=8 là gì?  
b. Nếu thử lại theo chính sách của game, giữ hay đổi ID? Authority cần trả gì để không cộng lại?  
c. Một ACK vận chuyển của message yêu cầu có đủ để UI gọi “đã lưu bền” không?  
d. Nếu authority khởi động lại và mất mọi receipt/state trong bộ nhớ, bài thực hành này có bảo đảm đúng một lần bền vững không?  
e. Nếu notice tùy chọn không tới nhưng snapshot điểm đã xác nhận là 5, HUD phải hiển thị gì?

<details>
<summary>Đáp án và giải thích cho sáu bài tập</summary>

**Bài 1**

- **A:** Full state mới có thể thay cũ của đúng helper/generation. Có thể dùng unreliable-sequenced/newest-wins. Vẫn cần giới hạn độ cũ, bind lifecycle và phục hồi khi im lặng.
- **B:** Không tự bỏ một fact chuyển tài nguyên. Chọn ledger tin cậy có sequence hoặc snapshot giao dịch nhất quán. Giữ quan hệ trồng→tưới; apply/reconcile không nhân tác dụng.
- **C:** Có thể bỏ, có ID/deadline/cap. Không dùng nó làm nơi duy nhất mang điểm hay thông tin bắt buộc.
- **D:** Không nên đặt cạnh duy nhất trong mẫu dễ mất. Cần ID ý định, kết quả nghiệp vụ, retry/reconcile cùng ID và điều kiện phiên. Reliable là một phần hợp lý của đường gửi, không phải toàn bộ giải pháp.
- **E:** Biểu diễn thành state lỗi tồn tại cho đến khi được xử lý/hết hiệu lực, kèm cách đọc/điều khiển phù hợp. Một toast reliable không chứng minh đã được đọc.
- **F:** Không được dùng newest-wins mù quáng. Cần baseline 10 đúng, hoặc xin full state/thay đổi biểu diễn. Chọn mode nào cũng phải thỏa dependency.

**Bài 2**

Kết quả lần lượt:

1. `WAIT_DEPENDENCY`: pose rev 3 được giữ, chưa áp dụng.
2. `BUFFERED`: seq 3 chờ seq 1.
3. `BUFFERED`: seq 2 cũng chờ seq 1.
4. `OLDER`: rev 2 thấp hơn rev 3 đã thấy.
5. `APPLIED`: seq 1 mở đường drain cả 2 và 3.

Cuối cùng cursor 3, điểm 5, state bằng `expected`, pose rev 3 x=6, pendingFacts 0. Giao lại seq 3 ở t=5 trả `DUPLICATE`, không thêm điểm. Buffer đã trống trước deadline nên không timeout.

**Bài 3**

A hoàn tất trước deadline t=10: cursor 3, state `expected`, `LIVE`. B gọi `advance(10)` trước khi tiếp nhận fact ở thời điểm đó. Vì `10-2>=8`, B chuyển `NEED_BASELINE`, giữ cursor 0 và state ban đầu; fact 1 và 2 sau đó không được tự áp dụng.

B chỉ biết replica không theo kịp hợp đồng chờ. Nó không biết authority đã commit hay chưa. Do đó không tự hoàn tiền hoặc tạo thao tác mới. Hệ thống lấy baseline/kết quả có thẩm quyền theo chính sách.

**Bài 4**

a. x=35 ở rev 3. Rev 2 đến muộn không ghi đè.  
b. `0+10+15=25`, khác 35. Bỏ một delta phụ thuộc làm mất thông tin; phép cộng này không tương đương nhận full snapshot rev 3.  
c. B vẫn rev 1, x=2. Rev của A không thuộc cùng miền. High-water mark chung làm mất dữ liệu B sai cách.

**Bài 5**

a. A buffer seq 3, sau đó seq 2 còn là future fact trong lúc cap đã đầy. Nó chuyển `NEED_BASELINE` ở t=1; seq 1 đến sau không tự mở khóa. Cursor 0, điểm 0. B cho seq 1 đi qua đường next-contiguous dù buffer đầy, cursor thành 1; seq 2 tiếp tục lấp gap và drain 3. B `LIVE`, cursor 3, điểm 5.

b. C trả `OLD_COVERED`, điểm vẫn 5. Receipt chỉ còn seq 3, nên không còn bằng chứng so nội dung seq 1; cursor vẫn đủ để không chạy lại nó.

c. D cũng trả `OLD_COVERED` và giữ điểm 5. Baseline dùng để dựng state hiện tại, không mặc định phát lại toàn bộ lịch sử thưởng/notice. Chính sách phát thông báo tóm tắt lúc trở lại, nếu có, phải riêng và không sửa kinh tế.

**Bài 6**

a. “Chưa có xác nhận kết quả/đang đối chiếu”, không phải chắc chắn thất bại.  
b. Giữ `harvest-op-7` cho cùng yêu cầu logic. Authority còn receipt trả kết quả đã commit cho cùng payload, không thực hiện lần mới; payload xung đột phải bị từ chối theo hợp đồng.  
c. Không. Nó không chứng minh commit game, ghi đĩa, replicated durability hoặc người dùng đã thấy.  
d. Không. In-memory receipt không sống qua mất tiến trình. Muốn tính chất bền vững cần thiết kế/lưu trữ/kiểm thử riêng; không suy từ reliable.  
e. HUD hiển thị 5 từ state xác nhận. Mất notice không làm mất thưởng và không là lý do cộng thêm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao unreliable không đồng nghĩa dữ liệu không quan trọng hay không cần validation?
2. Vì sao transport có thứ tự vẫn không bảo đảm đúng thứ tự toàn game?
3. Khi nào có thể bỏ snapshot trung gian? Tại sao delta khác?
4. Một timestamp nhận mới hơn có chứng minh nội dung mới hơn không?
5. Tại sao code giữ `requiresSeq` khi pose và ledger đã tách luồng?
6. Vì sao buffer/cap/timeout không được biến thành quy tắc bỏ fact tùy ý?
7. `DUPLICATE` và `OLD_COVERED` khác nhau ở bằng chứng nào?
8. Một vòng test giả lập hội tụ có chứng minh game thật có latency thấp hay không?

<details>
<summary>Tự đối chiếu</summary>

1. Nó chỉ nói về bảo đảm giao ở tầng đang xét. Snapshot rất quan trọng cho hiển thị vẫn có thể thay thế; dữ liệu nhận được luôn cần đúng nguồn/phạm vi/schema và giới hạn.
2. Thứ tự có miền, có thể theo stream/channel/object. Quan hệ giữa các miền và transaction nghiệp vụ không tự xuất hiện.
3. Khi bản mới tự chứa đủ phần state cần và dependency khác vẫn thỏa. Delta cần baseline/lịch sử nên không được bỏ mù quáng.
4. Không. Bản cũ có thể bị chậm. Dùng revision/tick nguồn đúng miền và epoch/generation, cộng chính sách stale riêng.
5. Vì độc lập vận chuyển không xóa dependency hiển thị. Barrier ngăn pose có quan hệ với một sự thật chưa được bản sao bao phủ.
6. Vì fact bỏ đi có thể thay đổi luật/tài nguyên. Chạm giới hạn phải chuyển recovery hoặc trạng thái chưa rõ theo hợp đồng.
7. `DUPLICATE` có receipt gần đây để so payload; `OLD_COVERED` chỉ có cursor/baseline cho biết không cần áp dụng lại. Không được tuyên bố so lịch sử đã loại.
8. Không. Nó chứng minh các invariant trong lịch object/giới hạn đã thử. Engine, transport, thiết bị, contention và trải nghiệm thực cần bằng chứng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Với từng loại message, ghi rõ request/fact/full snapshot/delta/presentation.
- [ ] Nêu điều gì được phép mất và vì sao bản thay thế vẫn đủ.
- [ ] Nêu miền thứ tự và khóa epoch/object/generation/stream.
- [ ] Phân biệt seq ứng dụng, ID thao tác và sequence nội bộ của transport.
- [ ] Với fact không thay thế, kiểm tra cursor liên tiếp và tác dụng không nhân đôi.
- [ ] Với snapshot, kiểm tra bản cũ đến muộn và hai object revision độc lập.
- [ ] Với delta, xác định baseline ID và nhánh thiếu baseline trước khi tối ưu.
- [ ] Đặt cap, deadline và recovery trung thực cho mọi hàng chờ.
- [ ] Phân biệt transport ACK, commit nghiệp vụ, durability và presentation.
- [ ] Kiểm tra rebind/baseline không phát lại thưởng hay dữ liệu scene cũ.
- [ ] Bảo đảm thông tin bắt buộc không chỉ nằm trong notice tùy chọn.
- [ ] Kiểm tra mode/channel trên đúng engine/package/backend mục tiêu.
- [ ] Ghi rõ test nào chỉ là model, test nào có engine/thiết bị và test nào có người chơi.
- [ ] Không gọi một kết quả giả lập là chứng nhận latency, an toàn, tính công bằng hay khả năng tiếp cận.

## Ghi nhớ

Giá trị của việc chọn đúng mode không nằm ở số nhãn reliable đã thêm, mà ở khả năng giải thích: dữ liệu nào có thể bỏ, state nào phải đúng, lúc chưa rõ thì nói gì và cách phục hồi có giới hạn ra sao.

## Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu khi biên soạn. Thuật toán, nhà kính, số liệu 2/6/5, lịch giao và các bài tập là ví dụ học tập tự xây dựng. Tài liệu engine phải khớp phiên bản dự án; đường `stable` có thể thay đổi.

1. [IETF RFC 9293 — Transmission Control Protocol, mục 2.2](https://datatracker.ietf.org/doc/html/rfc9293#section-2.2): byte-stream tin cậy có thứ tự, phân biệt hợp đồng transport với message ứng dụng.
2. [IETF RFC 8085 — UDP Usage Guidelines](https://datatracker.ietf.org/doc/html/rfc8085): độ tin cậy/thứ tự/trùng lặp, kiểm soát tắc nghẽn và trách nhiệm của ứng dụng dùng datagram.
3. [IETF RFC 9000 — QUIC, Streams](https://datatracker.ietf.org/doc/html/rfc9000#section-2): stream, thứ tự trong stream và việc không có thứ tự giao giữa các stream.
4. [IETF RFC 9221 — An Unreliable Datagram Extension to QUIC](https://datatracker.ietf.org/doc/html/rfc9221): ví dụ về reliable streams và unreliable datagrams trong cùng một họ transport.
5. [Godot — High-level multiplayer, transfer modes và channels](https://docs.godotengine.org/en/stable/tutorials/networking/high_level_multiplayer.html#channels): đối chiếu mode/channel, không suy mọi mode có cùng ngữ nghĩa giữa các backend.
6. [Unity Netcode for GameObjects 2.7 — Reliability](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.7/manual/advanced-topics/message-system/reliability.html): reliable/unreliable RPC và phạm vi thứ tự theo `NetworkObject`.
