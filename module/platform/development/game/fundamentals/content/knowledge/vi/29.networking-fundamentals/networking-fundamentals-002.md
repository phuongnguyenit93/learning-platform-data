# Mô hình client-server, ngang hàng và máy chủ làm trọng tài

> **Trọng tâm bài học:** phân biệt đường truyền client-server, ngang hàng với chủ thể được quyền chốt trạng thái và vai trò máy chủ làm trọng tài. **Nguyên tắc cốt lõi:** chỉ thay bản trạng thái đã xác nhận sau một quyết định hợp lệ theo cùng ngữ cảnh, luật và chuỗi revision, không suy quyền từ nhãn kết nối hay thứ tự thông điệp đến.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ riêng sơ đồ đường truyền và sơ đồ quyền quyết định trạng thái.
2. Phân biệt dedicated server, listen server, các cách tổ chức ngang hàng và vai trò trọng tài.
3. Viết hợp đồng giữa **ý định của người chơi** và **kết quả đã được công nhận**.
4. Giải thích vì sao hai bản mô phỏng cùng đầu vào chưa đủ tạo thành một giao thức đồng thuận.
5. Kiểm tra xử lý lặp, thiếu lượt, sai phiên và xung đột mà không âm thầm cộng điểm hai lần.
6. Chọn chính sách khi trọng tài mất kết nối và nêu rõ phần khôi phục nào chưa được triển khai.

Hai người cùng bấm tưới luống rau cuối cùng, nhưng bể chỉ còn một đơn vị nước. Máy nào được quyết định người nhận điểm? Câu hỏi này khác với “hai máy có kết nối trực tiếp không?”. Một kết nối ngang hàng vẫn có thể chuyển yêu cầu đến một trọng tài duy nhất; một trò chơi client-server vẫn có thể cho client dựng trước hoạt ảnh mà chưa công nhận điểm.

Bài học thuộc phần **Nền tảng game mạng**, hướng đến việc chọn kiến trúc cho nguyên mẫu nhiều người: xác định nơi nhận ý định, nơi áp dụng luật, nơi giữ bản sao, cách xác nhận kết quả và cách dừng an toàn khi thiếu dữ kiện. Ví dụ xuyên suốt là một vườn rau theo lượt, chỉ chạy trong bộ nhớ bằng JavaScript. Nó giúp tách luật chơi khỏi cách vận chuyển thông điệp, không phải bộ mã mạng để đưa thẳng lên Internet.

## 1. Bối cảnh và kiến thức cần có

Bạn nên biết hàm thuần, mảng, đối tượng, lớp JavaScript và vòng lặp game. Chưa cần socket, giao thức gói tin hay dịch vụ đám mây. Các từ sau được dùng nhất quán:

| Thuật ngữ | Nghĩa trong bài |
|---|---|
| Client | Đầu cuối người chơi: nhận thao tác, trình bày hình ảnh, có thể giữ bản sao trạng thái |
| Peer | Một nút tham gia có quan hệ giao tiếp ngang hàng ở khía cạnh đang nói tới; không mặc nhiên có mọi quyền |
| Authority | Chủ thể có quyền chấp nhận thay đổi đối với một phần trạng thái |
| Referee, trọng tài | Vai trò thực thi luật và chốt kết quả được phiên chơi công nhận |
| Replica | Bản sao trạng thái đã được chấp nhận; không phải chủ sở hữu luật |
| Intent, ý định | Yêu cầu như “P1 muốn tưới A”, chưa phải sự thật “A đã được tưới” |
| Revision | Số thứ tự phiên bản trạng thái đã chốt |
| Determinism, tính xác định | Cùng trạng thái đầu, luật và bộ đầu vào đã chuẩn hóa thì cho cùng trạng thái kế |

Phân biệt thêm hai loại “chủ”: **người điều khiển nhân vật** không nhất thiết là **máy quyết định kết quả**. Quyền điều khiển camera thường ở client; điểm số cuối trận có thể thuộc trọng tài. Nên đặt câu hỏi “ai quyết định trường nào?” thay vì chỉ hỏi “game có server không?”.

## 2. Bốn trục cần tách trước khi chọn mô hình

Đây là khung phân tích của bài, không phải một bảng phân loại bắt buộc của mọi engine.

| Trục | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Topology, cấu trúc kết nối | Thông điệp có thể đi theo đường nào? | Hình sao qua R; mesh giữa các peer; đi qua relay |
| Authority, quyền quyết định | Ai được chấp nhận thay đổi nào? | R chốt nước và điểm; mỗi peer chỉ gửi ý định của mình |
| Deployment, nơi chạy | Tiến trình đó chạy ở đâu, do ai vận hành? | Máy riêng; máy người chơi; một tiến trình thử nghiệm |
| Synchronization, đồng bộ | Các nút trao đổi và áp dụng dữ liệu gì? | Ý định theo lượt; snapshot; kết quả có số phiên bản |

Tên “P2P” thường bị dùng cho nhiều trục cùng lúc. Trong một bản thiết kế tốt, câu “game dùng P2P” phải được bổ sung: peer trao đổi trực tiếp hay qua trung gian, ai chốt kết quả, dữ liệu nào được gửi, khi bất đồng thì làm gì.

### 2.1. Cùng topology nhưng khác quyền

Xét R nhận thông điệp từ P1 và P2:

- R chỉ chuyển tiếp nguyên văn: R là relay về chức năng này, chưa phải trọng tài.
- R kiểm tra ý định rồi tính nước và điểm: R có vai trò trọng tài.
- R chỉ giúp hai máy tìm thấy nhau rồi không tham gia phiên: đó là chức năng thiết lập phiên, không phải chốt trạng thái game.

Ngược lại, P1 và P2 có thể trao đổi thông điệp ngoài luật chơi trực tiếp với nhau, nhưng mọi kết quả vườn vẫn phải được R công nhận. Kết nối ngang hàng không làm quyền chốt điểm tự động phân tán.

### 2.2. Cùng trạng thái nhưng khác mức tin cậy

Client có thể có ba lớp dữ liệu:

1. **Confirmed:** trạng thái đã được hợp đồng phiên chơi chấp nhận.
2. **Pending:** ý định đã gửi, chưa biết được chấp nhận hay không.
3. **Presentation:** hoạt ảnh hoặc dự đoán giúp phản hồi thao tác.

Không cộng phần thưởng bền vững chỉ vì presentation đã hiện cây xanh. Một nút bấm được tiếp nhận vào hàng đợi cũng chưa đồng nghĩa lượt đã chốt. Trong mã minh họa, `ACCEPTED` thuộc lớp pending, `COMMITTED` thuộc kết quả phía trọng tài và `APPLIED` là bản sao đã nhận kết quả đó.

## 3. Client-server: tập trung quyền không đồng nghĩa một cách triển khai

Trong mô hình client-server có quyền quyết định tập trung, client gửi ý định còn server kiểm tra và chốt trạng thái thuộc thẩm quyền của nó. Server không nhất thiết quyết định mọi chi tiết hình ảnh trên client. Camera, bảng tùy chọn và hiệu ứng có thể chỉ là trạng thái cục bộ.

### 3.1. Dedicated server

Một tiến trình riêng chạy phần phiên chơi có thẩm quyền, không đồng thời phục vụ như máy chơi của P1.

**Lợi thế kiến trúc:** quy tắc của phiên và vòng đời của một người chơi dễ tách nhau hơn; có một nơi tập trung nhật ký kết quả; không phải giao quyền trọng tài cho người đang tranh điểm.

**Đổi lại:** cần vận hành, cấp tài nguyên, quan sát lỗi và xử lý vòng đời phiên. Một server riêng bị lỗi vẫn có thể làm cả phiên chờ. “Dedicated” không tự đảm bảo công bằng, bảo mật, lưu bền hay sẵn sàng cao; đó là các yêu cầu phải thiết kế riêng.

Vườn rau dùng R làm dedicated referee là một lựa chọn dễ giải thích: P1 và P2 chỉ chọn luống, R thực hiện luật nước hữu hạn, cả hai nhận cùng kết quả được đánh số.

### 3.2. Listen server

Máy một người chơi đồng thời giữ vai trò client và server. P1 có giao diện chơi và tiến trình thực thi luật phiên; P2 tham gia từ xa.

Cách này giảm nhu cầu có máy phiên riêng trong một nguyên mẫu nhỏ. Nhưng người giữ host có vị trí khác người còn lại: vòng đời phiên gắn với máy họ, và đường xử lý đầu vào cục bộ có thể khác đường xử lý từ xa. Không nên gọi đó là “công bằng tuyệt đối” chỉ vì cùng chạy một hàm.

Một thiết kế hợp lý vẫn gửi ý định cục bộ qua cùng lớp kiểm tra luật, thay vì cho nút bấm của host sửa trực tiếp điểm số. Khi host rời, phải có chính sách được công bố: kết thúc, tạm chờ, hoặc chuyển chủ bằng một giao thức riêng. Chuyển một biến tên host không đủ thay thế giao thức đó.

### 3.3. Ranh giới trách nhiệm

| Thành phần | Được làm | Không nên tự nhận là kết quả cuối |
|---|---|---|
| Giao diện P1/P2 | Thu thao tác, hiển thị pending, đọc confirmed | Tự tăng điểm đã xác nhận |
| Bộ nhận ý định | Kiểm tra định dạng, phiên, lượt, ràng buộc người gửi | Coi nhãn player trong nội dung là bằng chứng danh tính |
| Bộ luật của trọng tài | Áp luật, chốt revision, phát kết quả | Dùng thứ tự callback tình cờ làm luật chia tài nguyên |
| Replica | Kiểm tra và áp kết quả theo hợp đồng | Bỏ qua khoảng trống revision vì “bản này mới hơn” |

[Tài liệu chính thức của Unity](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/terms-concepts/client-server.html) mô tả client-server và phân biệt dedicated với listen server; các thuật ngữ của engine cần được đọc cùng phiên bản SDK. Phần phân tích trên là quyết định thiết kế cho vườn rau, không phải lời hứa về mọi dự án dùng engine đó.

## 4. Ngang hàng: phải nói rõ ngang hàng ở mặt nào

### 4.1. Peer giao tiếp, một nút chốt luật

Các peer có đường trao đổi trực tiếp hoặc qua relay. Một nút vẫn có thể làm trọng tài cho nước và điểm. Nếu nút đó cũng là máy P1, phần quyền quyết định gần với listen server, dù một số đường liên lạc là ngang hàng.

Đừng suy ra “không có server riêng” thành “không có nơi có quyền hơn”. Khi xem thiết kế, tìm nơi phát ra kết quả được mọi nút chấp nhận, thay vì tìm máy có nhãn server.

### 4.2. Các peer cùng mô phỏng từ đầu vào

Mỗi peer chạy cùng luật từ cùng trạng thái, nhận cùng bộ ý định cho mỗi lượt và áp dụng theo cùng quy tắc thứ tự. Đây là nền tảng để hiểu mô phỏng xác định theo đầu vào.

Điều kiện “cùng bộ ý định” là quan trọng. Hai peer đều có hàm đúng nhưng một peer thiếu ý định P2 vẫn không thể tự biết P2 muốn tưới hay bỏ lượt. Ngẫu nhiên không được đồng bộ, số thực khác biệt, phiên bản luật khác nhau hoặc thời điểm đưa đầu vào vào lượt khác nhau đều có thể làm trạng thái tách ra.

**Bằng nhau trong thử nghiệm không phải đồng thuận.** Bộ mã của bài chỉ giả định các peer trung thực, khởi đầu giống nhau và cuối cùng đều nhận cùng ý định. Nó không giải quyết bầu chủ, chia cắt, các nút phát biểu mâu thuẫn, hay lựa chọn lịch sử khi đã phân nhánh.

### 4.3. Phân tán quyền theo đối tượng

Một số thiết kế giao quyền các đối tượng khác nhau cho các nút khác nhau. Khi hai đối tượng tương tác với tài nguyên chung, cần định nghĩa ai chốt phần giao nhau, cách chuyển quyền và xử lý lúc chuyển dở dang. “Mỗi người sở hữu cây của mình” chưa trả lời được ai phân bổ bể nước chung.

Bài này không triển khai authority phân tán. Trọng tâm là đủ rõ để không vô tình biến một nhãn owner thành quy tắc chốt toàn bộ game.

### 4.4. Đếm đường nối không phải dự báo hiệu năng

Với `n` nút trong mesh đầy đủ vô hướng, số cặp là `n(n−1)/2`. Với một nút trung tâm và `n−1` nút lá, có `n−1` đường trong hình sao lý tưởng.

Bốn nút tổng cộng: mesh có 6 cặp, sao có 3 đường. Bốn người chơi cộng một R riêng là **năm** nút, hình sao có 4 đường. Phải nói rõ đang đếm người chơi hay tiến trình.

Các con số này không cho biết số byte, độ trễ, chi phí máy hay độ tin cậy. Tần suất gửi, kích thước dữ liệu, relay, vị trí mạng và cách mô phỏng còn chưa được xác định.

## 5. Máy chủ làm trọng tài là một vai trò

Trọng tài nhận ý định, xác định chúng có hợp lệ trong trạng thái hiện tại hay không, rồi tạo kết quả được phiên chơi công nhận. Vai trò này có thể chạy trên dedicated server, trên máy host hoặc cùng một tiến trình với bản thử nghiệm.

Không nên gộp tất cả các dịch vụ thành trọng tài:

| Vai trò | Câu hỏi nó giải quyết | Có mặc nhiên chốt luật vườn không? |
|---|---|---|
| Lobby | Ai đang ở phòng, nhóm nào chuẩn bị chơi? | Không |
| Matchmaking | Những người nào được ghép vào phiên? | Không |
| Relay | Thông điệp được chuyển tiếp giữa các đầu cuối ra sao? | Không |
| Session management | Tạo, tham gia, rời và đóng phiên theo dịch vụ | Không nhất thiết |
| Referee | Ý định nào tạo thay đổi hợp lệ, kết quả nào được chốt? | Có, với phần trạng thái được giao |

Một dịch vụ có thể kết hợp nhiều vai trò, nhưng phải kiểm tra hợp đồng thực tế. [Steamworks](https://partner.steamgames.com/doc/features/multiplayer/networking) cung cấp các khả năng kết nối peer và relay; sự hiện diện của lớp truyền đó không tự viết luật điểm số cho game. Tương tự, [tài liệu Multiplayer Services của Unity](https://docs.unity.com/en-us/mps-sdk/connect-players) cung cấp các cách kết nối người chơi, không phải bằng chứng rằng mọi trạng thái ứng dụng đã có cùng mô hình authority.

### 5.1. Trọng tài không chỉ là một nhãn trong đối tượng

Một kết quả đáng tin trong phạm vi thiết kế cần có:

- Đúng **nguồn được phiên chơi cho phép**, được xác định bởi lớp kết nối/danh tính bên ngoài nội dung yêu cầu.
- Đúng **phiên và thế hệ phiên**, tránh lấy dữ liệu cũ áp sang lần chơi mới.
- Đúng **phiên bản luật và cấu trúc dữ liệu**.
- Đúng **trạng thái gốc**, không bỏ qua lượt hoặc kết quả đã chốt.
- Đúng **phép chuyển trạng thái**, bảo toàn tài nguyên và áp thứ tự đã công bố.

Kiểm tra luật và xác định người gửi là hai lớp khác nhau. Một bản kết quả có số điểm hợp lệ về mặt toán học chưa chứng minh người phát ra được quyền chốt nó.

Trong [Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_node.html#class-node-method-set-multiplayer-authority), `set_multiplayer_authority()` là API gán authority cho node. Tài liệu nêu việc đổi này không tự đồng bộ sang các peer khác, và quyền của node cha không tự lan sang các con được thêm sau. Vì vậy, một lời gọi API không tương đương toàn bộ giao thức chuyển trọng tài, di chuyển lịch sử, xử lý ý định đang chờ và phục hồi sau lỗi.

### 5.2. Công bằng nào có thể kiểm tra?

Bài này đặt mục tiêu hẹp: **đảo thứ tự hai ý định đến trong cùng một lượt không đổi kết quả**. Khi khan hiếm nước, quyền ưu tiên đổi luân phiên theo số lượt, không theo tốc độ callback.

Đó không phải chứng minh công bằng toàn trận. Với ba đơn vị nước, không phải mọi diễn biến đều chia đều điểm; người bỏ lượt hoặc chọn luống đầy có thể không nhận điểm. Listen host vẫn có khác biệt về môi trường vận hành. Hãy nêu đúng thuộc tính được kiểm tra, đừng dùng một phép thử để suy rộng sang toàn bộ trải nghiệm cạnh tranh.

## 6. Sản phẩm mẫu: vườn rau hai người

Sản phẩm đầu-cuối là chương trình JavaScript ở mục 8: nhận ý định, chốt theo luật, phát bundle và cập nhật hai bản sao; bảng mục 9 đối chiếu đầu ra. Đầu vào demo bắt đầu với bể 3, A = B = 0, điểm P1 = P2 = 0 và revision 0; ba lượt chọn đích lần lượt là A/A, B/B, null/B. Đầu ra phải kết thúc ở revision 3, bể 0, A = 2, B = 1, điểm P1 = 1 và P2 = 2, kể cả lượt cuối không còn nước. Các mục 6.4 và 6.5 giải thích lựa chọn thiết kế và hợp đồng khi thiếu dữ kiện hoặc gặp ngoại lệ.

### 6.1. Trạng thái và luật

Có hai người P1, P2; hai luống A, B; bể chứa ba đơn vị nước. Ban đầu hai luống và điểm đều bằng 0. Mỗi luống nhận tối đa hai đơn vị trong toàn phiên. Không có cơ chế nạp lại nước.

Mỗi lượt, mỗi người gửi đúng một ý định:

- `"A"`: muốn tưới A;
- `"B"`: muốn tưới B;
- `null`: chủ động bỏ lượt.

Trọng tài **chờ đủ ý định của cả hai** rồi chốt. Lượt đánh số từ 0:

- Lượt chẵn: xét P1 trước P2.
- Lượt lẻ: xét P2 trước P1.
- Nếu ý định có luống đích, bể còn nước và luống chưa đầy, chuyển đúng một đơn vị nước từ bể sang luống, cộng một điểm cho người đó.
- Nếu điều kiện không thỏa, ý định không chuyển nước và không cộng điểm.
- Chốt xong tăng `turn` và `revision` thêm 1, kể cả lượt không chuyển được nước.
- Phiên đóng sau sáu lượt đã chốt.

Bất biến:

```text
tank + plots.A + plots.B = 3
score.P1 + score.P2 = plots.A + plots.B
0 <= plots.A, plots.B <= 2
turn = revision; 0 <= turn <= 6
```

Phạm vi này cố ý nhỏ để kiểm tra được toàn bộ 729 kịch bản đầu vào hợp lệ của ba lượt. Số nguyên, luật không dùng đồng hồ, không dùng số ngẫu nhiên và một thứ tự rõ ràng giúp kết quả dễ tái lập.

### 6.2. Các trường ngữ cảnh

Trạng thái có `schema: 1`, `rules: "garden-v1"`, `session: "garden-1"`, `epoch: 1`. Mã chỉ hỗ trợ đúng bộ này.

| Trường | Vai trò trong nguyên mẫu |
|---|---|
| `session` | Phân biệt phiên chơi ở hợp đồng thông điệp |
| `epoch` | Thế hệ quyền/phiên; ví dụ cố định 1, không triển khai chuyển thế hệ |
| `turn` | Lượt mà ý định áp dụng |
| `baseRevision` | Bản trạng thái mà người chơi dựa vào để tạo ý định |
| `player` | Người chơi mà ý định yêu cầu đại diện; phải đối chiếu binding bên ngoài |
| `target` | A, B hoặc null |

Mỗi người có một **ô ý định** trong mỗi lượt. Gửi lại cùng nội dung là `DUPLICATE`, không tạo ô thứ hai; đổi nội dung sau khi đã nhận là `CONFLICT`, không thay ý định cũ. Nguyên mẫu không có “sửa ý định” và không âm thầm chọn cái đến sau. Muốn cho phép sửa, phải bổ sung quy tắc trước khi triển khai.

Ví dụ ý định P1 ở trạng thái đầu:

```json
{
  "session": "garden-1",
  "epoch": 1,
  "turn": 0,
  "baseRevision": 0,
  "player": "P1",
  "target": "A"
}
```

**Binding** là ánh xạ do môi trường đã tin cậy cung cấp, ví dụ tuyến nội bộ `a` được phép đại diện P1. Mã không tạo danh tính từ xa và không xác thực con người. Đặt một chuỗi `from = "a"` trong ví dụ chỉ là dữ liệu kiểm thử do người gọi đáng tin đưa vào, không phải cơ chế xác thực cho ứng dụng thật.

### 6.3. Kết quả đã chốt

Bundle gồm:

- Ngữ cảnh phiên và cặp `fromRevision → toRevision`.
- `previous`: biểu diễn trạng thái gốc.
- Hai ý định được chuẩn hóa theo thứ tự P1, P2.
- `next`: trạng thái kế tiếp mà trọng tài đề nghị bản sao áp dụng.

`stateKey()` mã hóa một tuple có thứ tự cố định cho đúng schema của vườn. Nó giúp so sánh bằng nhau trong thử nghiệm. Nó **không** phải chữ ký, hàm băm mật mã, định dạng JSON chuẩn hóa tổng quát hay bằng chứng danh tính.

Replica kiểm tra nguồn được phép, hình dạng, phiên, revision liên tiếp, trạng thái gốc và tự tính lại kết quả bằng cùng reducer. Việc tự tính lại bắt được lỗi kết quả khác luật trong ví dụ; nó không làm cho mọi trường hợp tranh chấp ngoài mô hình tự được giải quyết.

### 6.4. Vì sao chọn những giới hạn này?

1. **Luật theo lượt** để vấn đề thiếu đầu vào hiện rõ, không lẫn với tích phân vật lý theo khung hình.
2. **Tài nguyên hữu hạn** tạo tình huống tranh chấp thực sự, thay vì hai người chỉ tăng hai biến độc lập.
3. **Ý định thay vì điểm tự khai** giữ ranh giới giữa mong muốn và quyết định.
4. **Ưu tiên theo lượt** tránh cho thứ tự callback vô tình thành luật.
5. **Bản sao bất biến** ngăn người gọi sửa trực tiếp trạng thái đã công nhận.
6. **Chờ khi thiếu dữ kiện** làm lộ đánh đổi: giữ an toàn trạng thái có thể khiến tiến độ đứng lại.

### 6.5. Hợp đồng thất bại

| Tình huống | Kết quả ví dụ | Trạng thái đã chốt |
|---|---|---|
| Chưa đủ hai ý định | `WAIT` | Giữ nguyên |
| Ý định có target ngoài A/B/null, sai lượt hoặc epoch | `INVALID` | Giữ nguyên |
| Tuyến không gắn với player đã khai | `WRONG_BINDING` | Giữ nguyên |
| Lặp cùng ô, cùng nội dung | `DUPLICATE` | Không thêm tác dụng |
| Lặp cùng ô, khác nội dung | `CONFLICT` | Không thay ý định cũ |
| Nguồn bundle không được phép | `WRONG_ISSUER` | Giữ nguyên |
| Thiếu revision trung gian | `GAP` | Không nhảy tới bản mới |
| Bundle cũ hơn tiến độ hiện tại | `STALE` | Không quay lùi |
| Kết quả khác reducer | `STATE_MISMATCH` | Không áp |
| Hết sáu lượt | `CLOSED` | Không nhận lượt thứ bảy |

Trong replica, chỉ **biên nhận mới nhất** được nhớ để nhận ra `DUPLICATE`. Một bundle cũ hơn lịch sử đang giữ là `STALE`, không phải chứng minh rằng toàn bộ lịch sử đã được kiểm tra. `CONFLICT` ở replica nghĩa là có bundle cùng revision hiện tại nhưng khác biên nhận mới nhất; đó khác với xung đột ô ý định ở trọng tài.

## 7. Sơ đồ đường đi và điểm chốt

Các nhãn dưới đây biểu diễn chức năng, không phải gói tin hay kết nối mạng thật:

```mermaid
flowchart TD
    P1["P1: chọn A, B hoặc bỏ lượt"] --> I1["Ý định của P1"]
    P2["P2: chọn A, B hoặc bỏ lượt"] --> I2["Ý định của P2"]
    I1 --> AD["Adapter: cấp metadata nguồn đáng tin"]
    I2 --> AD
    AD --> V["Kiểm tra binding, ngữ cảnh, hình dạng"]
    V --> SLOT["Mỗi người một ô ý định của lượt"]
    SLOT --> READY{"Đã đủ cả hai?"}
    READY -- "Chưa" --> WAIT["WAIT: không đổi confirmed"]
    READY -- "Đủ" --> RED["Reducer: thứ tự theo số lượt"]
    RED --> INV["Kiểm tra bảo toàn nước và điểm"]
    INV --> COMMIT["Chốt revision tiếp theo"]
    COMMIT --> B["Bundle: previous, commands, next"]
    B --> RV["Replica kiểm tra nguồn và revision"]
    RV --> REPLAY["Tính lại reducer và so sánh next"]
    REPLAY --> VIEW["Cập nhật confirmed, bỏ pending phù hợp"]
    RV -- "GAP hoặc xung đột" --> HOLD["Giữ bản xác nhận cuối; yêu cầu khôi phục"]
```

Sơ đồ thể hiện ý tưởng yêu cầu khôi phục, **không** có nghĩa mã bên dưới đã triển khai truyền lại hay tải snapshot. Điểm commit thuộc `RoundMachine.close()`; điểm bản sao nhận kết quả thuộc `Replica.apply()`. Chúng là hai mốc khác nhau.

Nếu chuyển vị trí chạy `RoundMachine` từ R riêng sang máy P1, bạn đổi nơi triển khai và quan hệ tin cậy, không cần viết lại luật chuyển nước. Nếu chỉ đổi tuyến vận chuyển nhưng vẫn để R chốt, authority không đổi.

## 8. Ví dụ JavaScript chạy độc lập

Lưu riêng đoạn mã trong khung sau thành `garden-models.cjs` trên máy học tập rồi chạy:

```sh
node garden-models.cjs
```

Chỉ cần một bản Node.js hỗ trợ các trường private `#field` và module tích hợp `node:assert/strict`, chẳng hạn Node.js 22 trở lên. Không cài thư viện. Chương trình không tạo socket, không đọc/ghi dữ liệu game ra đĩa và không gửi yêu cầu mạng.

Ba nhãn `dedicated`, `listen`, `mesh-referee` trong hàm chạy chỉ thay **cách bố trí vai trò được mô phỏng** và metadata tuyến trong cùng tiến trình. Chúng không đo khác biệt đường truyền hay thời gian của các kiến trúc thực. Chế độ `runReplicated` tạo hai máy trạng thái trung thực, không phải thuật toán đồng thuận.

```javascript
"use strict";
const assert = require("node:assert/strict");
const PLAYERS = Object.freeze(["P1", "P2"]);
const TARGETS = Object.freeze([null, "A", "B"]);
const LIMIT = 6;
const copy = x => JSON.parse(JSON.stringify(x));
let checks = 0;
function ok(value) { assert.ok(value); checks++; }
function eq(a, b) { assert.deepEqual(a, b); checks++; }
function throws(fn) { assert.throws(fn); checks++; }
function exact(o, keys) {
  if (!o || typeof o !== "object" || Array.isArray(o)) throw Error("SHAPE");
  eqKeys(Object.keys(o).sort(), [...keys].sort());
}
function eqKeys(a, b) {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw Error("KEYS");
}
function integer(x, min, max) {
  if (!Number.isSafeInteger(x) || x < min || x > max) throw Error("INTEGER");
}
function freeze(x) {
  if (x && typeof x === "object") {
    Object.values(x).forEach(freeze);
    Object.freeze(x);
  }
  return x;
}
function initial() {
  return freeze({
    schema: 1, rules: "garden-v1", session: "garden-1", epoch: 1,
    turn: 0, revision: 0, tank: 3,
    plots: { A: 0, B: 0 }, score: { P1: 0, P2: 0 }
  });
}
function validState(s) {
  exact(s, ["schema", "rules", "session", "epoch", "turn",
    "revision", "tank", "plots", "score"]);
  if (s.schema !== 1 || s.rules !== "garden-v1" ||
      s.session !== "garden-1" || s.epoch !== 1) throw Error("VERSION_CONTEXT");
  integer(s.turn, 0, LIMIT);
  integer(s.revision, 0, LIMIT);
  if (s.turn !== s.revision) throw Error("REVISION");
  integer(s.tank, 0, 3);
  exact(s.plots, ["A", "B"]); exact(s.score, PLAYERS);
  for (const k of ["A", "B"]) integer(s.plots[k], 0, 2);
  for (const p of PLAYERS) integer(s.score[p], 0, 3);
  const used = s.plots.A + s.plots.B;
  if (s.tank + used !== 3 || s.score.P1 + s.score.P2 !== used) {
    throw Error("CONSERVATION");
  }
}
function stateKey(s) {
  validState(s);
  // An explicit tuple for this one schema; not JCS or a signature.
  return JSON.stringify([s.schema, s.rules, s.session, s.epoch,
    s.turn, s.revision, s.tank, s.plots.A, s.plots.B,
    s.score.P1, s.score.P2]);
}
function command(s, player, target) {
  return { session: s.session, epoch: s.epoch, turn: s.turn,
    baseRevision: s.revision, player, target };
}
function validCommand(s, c) {
  exact(c, ["session", "epoch", "turn", "baseRevision", "player", "target"]);
  if (c.session !== s.session || c.epoch !== s.epoch ||
      c.turn !== s.turn || c.baseRevision !== s.revision) throw Error("CONTEXT");
  if (!PLAYERS.includes(c.player) || !TARGETS.includes(c.target)) throw Error("ACTION");
}
function commandKey(c) {
  return JSON.stringify([c.session, c.epoch, c.turn,
    c.baseRevision, c.player, c.target]);
}
function canonicalCommands(s, commands) {
  if (!Array.isArray(commands) || commands.length !== 2) throw Error("BUNDLE_SIZE");
  const byPlayer = new Map();
  for (const c of commands) {
    validCommand(s, c);
    if (byPlayer.has(c.player)) throw Error("DUPLICATE_SLOT");
    byPlayer.set(c.player, copy(c));
  }
  return PLAYERS.map(p => {
    if (!byPlayer.has(p)) throw Error("MISSING_SLOT");
    return byPlayer.get(p);
  });
}
function reduce(s, commands) {
  validState(s);
  if (s.turn >= LIMIT) throw Error("ROUND_LIMIT");
  const ordered = canonicalCommands(s, commands);
  const next = copy(s);
  // Rotate scarcity priority each turn, never use callback arrival order.
  const priority = s.turn % 2 === 0 ? ["P1", "P2"] : ["P2", "P1"];
  for (const p of priority) {
    const c = ordered[PLAYERS.indexOf(p)];
    if (c.target !== null && next.tank > 0 && next.plots[c.target] < 2) {
      next.tank--;
      next.plots[c.target]++;
      next.score[p]++;
    }
  }
  next.turn++; next.revision++;
  validState(next);
  return freeze(next);
}
function makeBundle(s, commands) {
  const normalized = canonicalCommands(s, commands);
  return freeze({
    session: s.session, epoch: s.epoch,
    fromRevision: s.revision, toRevision: s.revision + 1,
    previous: stateKey(s), commands: normalized,
    next: copy(reduce(s, normalized))
  });
}
function basicBundle(b) {
  exact(b, ["session", "epoch", "fromRevision", "toRevision", "previous", "commands", "next"]);
  if (b.session !== "garden-1" || b.epoch !== 1) throw Error("BUNDLE_CONTEXT");
  integer(b.fromRevision, 0, LIMIT - 1);
  if (b.toRevision !== b.fromRevision + 1) throw Error("BUNDLE_REVISION");
  if (typeof b.previous !== "string" || b.previous.length > 160) throw Error("PREVIOUS");
  validState(b.next);
  if (b.next.revision !== b.toRevision) throw Error("NEXT_REVISION");
  canonicalCommands({ session: b.session, epoch: b.epoch,
    turn: b.fromRevision, revision: b.fromRevision }, b.commands);
}
function bundleKey(b) {
  basicBundle(b);
  // Normalize command order before comparing the latest receipt.
  const normalized = [...b.commands].sort((a, z) =>
    PLAYERS.indexOf(a.player) - PLAYERS.indexOf(z.player));
  return JSON.stringify([b.session, b.epoch, b.fromRevision,
    b.toRevision, b.previous, normalized.map(commandKey), stateKey(b.next)]);
}
class RoundMachine {
  #state; #inputs; #bindings;
  constructor(bindings) {
    if (Object.keys(bindings).length !== 2 ||
        !PLAYERS.every(p => Object.values(bindings).includes(p))) throw Error("BINDINGS");
    this.#bindings = new Map(Object.entries(bindings));
    this.#state = initial(); this.#inputs = new Map();
  }
  snapshot() { return freeze(copy(this.#state)); }
  submit(from, c) {
    try {
      if (this.#state.turn >= LIMIT) return "CLOSED";
      validCommand(this.#state, c);
      if (this.#bindings.get(from) !== c.player) return "WRONG_BINDING";
      const old = this.#inputs.get(c.player);
      if (old) return commandKey(old) === commandKey(c) ? "DUPLICATE" : "CONFLICT";
      this.#inputs.set(c.player, freeze(copy(c)));
      return "ACCEPTED";
    } catch { return "INVALID"; }
  }
  close() {
    if (this.#state.turn >= LIMIT) return { status: "CLOSED" };
    if (this.#inputs.size !== 2) return { status: "WAIT" };
    const b = makeBundle(this.#state, [...this.#inputs.values()]);
    this.#state = freeze(copy(b.next));
    this.#inputs.clear();
    return { status: "COMMITTED", bundle: b };
  }
}
class Replica {
  #state = initial(); #issuer; #last = null;
  constructor(trustedIssuer) { this.#issuer = trustedIssuer; }
  snapshot() { return freeze(copy(this.#state)); }
  apply(from, b) {
    if (from !== this.#issuer) return "WRONG_ISSUER";
    try {
      basicBundle(b);
      const key = bundleKey(b);
      if (b.toRevision === this.#state.revision) {
        return key === this.#last ? "DUPLICATE" : "CONFLICT";
      }
      if (b.fromRevision < this.#state.revision) return "STALE";
      if (b.fromRevision > this.#state.revision) return "GAP";
      if (b.previous !== stateKey(this.#state)) return "BASE_MISMATCH";
      const next = reduce(this.#state, b.commands);
      if (stateKey(next) !== stateKey(b.next)) return "STATE_MISMATCH";
      this.#state = freeze(copy(next)); this.#last = key;
      return "APPLIED";
    } catch { return "INVALID"; }
  }
}
// Trusted in-memory route metadata below stands in for an authenticated adapter.
// These labels do not create real network links or authenticate a human.
function runAuthority(script, placement, reverse = false) {
  const plans = {
    dedicated: { issuer: "R", routes: ["c1", "c2"] },
    listen: { issuer: "P1-host", routes: ["local-p1", "remote-p2"] },
    "mesh-referee": { issuer: "R", routes: ["peer-p1", "peer-p2"] }
  };
  const plan = plans[placement];
  if (!plan) throw Error("PLACEMENT");
  const machine = new RoundMachine({
    [plan.routes[0]]: "P1", [plan.routes[1]]: "P2"
  });
  const views = [new Replica(plan.issuer), new Replica(plan.issuer)];
  const trace = [], bundles = [];
  for (const targets of script) {
    const s = machine.snapshot();
    const pairs = PLAYERS.map((p, i) => [
      plan.routes[i], command(s, p, targets[i])
    ]);
    for (const [from, c] of reverse ? pairs.reverse() : pairs) {
      eq(machine.submit(from, c), "ACCEPTED");
    }
    const result = machine.close();
    eq(result.status, "COMMITTED");
    for (const view of views) {
      eq(view.apply(plan.issuer, result.bundle), "APPLIED");
      eq(view.apply(plan.issuer, result.bundle), "DUPLICATE");
    }
    eq(stateKey(views[0].snapshot()), stateKey(machine.snapshot()));
    eq(stateKey(views[1].snapshot()), stateKey(machine.snapshot()));
    bundles.push(result.bundle); trace.push(machine.snapshot());
  }
  return { state: machine.snapshot(), trace, bundles };
}
function runReplicated(script) {
  // All peers are honest, start identically, and eventually receive the same inputs.
  // No consensus, election, unreliable transport or disagreement repair is implemented.
  const peers = [new RoundMachine({ a: "P1", b: "P2" }),
    new RoundMachine({ a: "P1", b: "P2" })];
  for (const targets of script) {
    const inputs = PLAYERS.map((p, i) => [
      i === 0 ? "a" : "b", command(peers[0].snapshot(), p, targets[i])
    ]);
    for (const [index, peer] of peers.entries()) {
      for (const [from, c] of index === 0 ? inputs : [...inputs].reverse()) {
        eq(peer.submit(from, c), "ACCEPTED");
      }
    }
    const results = peers.map(p => p.close());
    eq(results[0].status, "COMMITTED"); eq(results[1].status, "COMMITTED");
    eq(bundleKey(results[0].bundle), bundleKey(results[1].bundle));
  }
  return peers[0].snapshot();
}
const demo = [["A", "A"], ["B", "B"], [null, "B"]];
const shown = runAuthority(demo, "dedicated");
eq(shown.trace.map(s => [s.tank, s.plots.A, s.plots.B, s.score.P1, s.score.P2]),
  [[1, 2, 0, 1, 1], [0, 2, 1, 1, 2], [0, 2, 1, 1, 2]]);
for (const mode of ["dedicated", "listen", "mesh-referee"]) {
  eq(stateKey(runAuthority(demo, mode, true).state), stateKey(shown.state));
}
eq(stateKey(runReplicated(demo)), stateKey(shown.state));
// Structural, ownership, liveness and immutability regressions.
const m = new RoundMachine({ a: "P1", b: "P2" });
const s0 = m.snapshot(), p1 = command(s0, "P1", "A");
eq(m.submit("b", p1), "WRONG_BINDING");
eq(m.close().status, "WAIT");
eq(m.submit("a", p1), "ACCEPTED");
eq(m.submit("a", p1), "DUPLICATE");
eq(m.submit("a", command(s0, "P1", "B")), "CONFLICT");
eq(m.close().status, "WAIT");
eq(m.snapshot(), s0);
eq(m.submit("b", command(s0, "P2", null)), "ACCEPTED");
const first = m.close().bundle;
eq(m.submit("a", p1), "INVALID"); // Previous-turn input cannot enter the next turn.
eq(m.snapshot().score, { P1: 1, P2: 0 });
const v = new Replica("R");
const bad = copy(first); bad.next.score = { P1: 0, P2: 1 };
eq(v.apply("other", first), "WRONG_ISSUER");
eq(v.apply("R", bad), "STATE_MISMATCH");
eq(v.snapshot(), s0);
eq(v.apply("R", first), "APPLIED");
eq(v.apply("R", first), "DUPLICATE");
eq(v.apply("R", bad), "CONFLICT");
throws(() => { v.snapshot().tank = 999; });
const gapView = new Replica("R");
eq(gapView.apply("R", shown.bundles[1]), "GAP");
eq(gapView.snapshot(), s0);
const progressView = new Replica("R");
for (const b of shown.bundles) eq(progressView.apply("R", b), "APPLIED");
eq(progressView.apply("R", shown.bundles[0]), "STALE");
const source = command(initial(), "P1", "A");
const own = new RoundMachine({ a: "P1", b: "P2" });
eq(own.submit("a", source), "ACCEPTED"); source.target = "B";
eq(own.submit("b", command(initial(), "P2", null)), "ACCEPTED");
eq(own.close().bundle.next.plots.A, 1);
const invalid = command(initial(), "P1", "A"); invalid.target = "C";
eq(new RoundMachine({ a: "P1", b: "P2" }).submit("a", invalid), "INVALID");
const stale = command(initial(), "P1", "A"); stale.epoch = 2;
eq(new RoundMachine({ a: "P1", b: "P2" }).submit("a", stale), "INVALID");
const limit = new RoundMachine({ a: "P1", b: "P2" });
for (let t = 0; t < LIMIT; t++) {
  const st = limit.snapshot();
  eq(limit.submit("a", command(st, "P1", null)), "ACCEPTED");
  eq(limit.submit("b", command(st, "P2", null)), "ACCEPTED");
  eq(limit.close().status, "COMMITTED");
}
eq(limit.close().status, "CLOSED");
eq(limit.submit("a", command(limit.snapshot(), "P1", "A")), "CLOSED");
// Exhaust all 3^(2*3) = 729 legal target scripts, three turns each.
for (let n = 0; n < 729; n++) {
  let value = n; const script = [];
  for (let t = 0; t < 3; t++) {
    const pair = [];
    for (let p = 0; p < 2; p++) {
      pair.push(TARGETS[value % 3]); value = Math.floor(value / 3);
    }
    script.push(pair);
  }
  const a = runAuthority(script, "dedicated").state;
  eq(stateKey(runAuthority(script, "listen", true).state), stateKey(a));
  eq(stateKey(runReplicated(script)), stateKey(a));
  eq(a.tank + a.plots.A + a.plots.B, 3);
  eq(a.score.P1 + a.score.P2, a.plots.A + a.plots.B);
}
console.log(JSON.stringify({
  checks, scripts: 729,
  demo: shown.trace.map(s => ({
    revision: s.revision, tank: s.tank, plots: s.plots, score: s.score
  }))
}, null, 2));
```

### 8.1. Đọc mã theo các ranh giới

- `validState()` kiểm tra hình dạng và bất biến; `stateKey()` chỉ tạo khóa so sánh cho schema này.
- `canonicalCommands()` kiểm tra đủ đúng một ý định mỗi người và chuẩn hóa biểu diễn. Thứ tự lưu P1/P2 khác với thứ tự ưu tiên tài nguyên được chọn theo lượt trong `reduce()`.
- `reduce()` không sửa đầu vào, không gọi đồng hồ và không dùng nguồn ngẫu nhiên. Nó nhận **trọn bộ ý định đã chọn** của một lượt.
- `RoundMachine.submit()` kiểm tra ngữ cảnh, đối chiếu tuyến với player, rồi giữ bản sao bất biến của ý định.
- `RoundMachine.close()` là nơi chốt; chưa đủ dữ kiện thì trả `WAIT`, không tự biến người vắng mặt thành `null`.
- `Replica.apply()` không tin ngay vào trường `next`. Nó kiểm tra chuỗi revision và chạy lại phép chuyển trước khi thay confirmed.
- `runAuthority()` và `runReplicated()` là giàn thử nghiệm. Các phép `eq()` ở đây làm chương trình dừng nếu giả định bị vi phạm; không phải cách sửa bất đồng giữa hai máy thật.

`freeze()` và sao chép giúp minh họa quyền sở hữu dữ liệu trong JavaScript. Chúng không tạo vùng bảo mật giữa hai tiến trình hay chống được một môi trường chạy không đáng tin. Tương tự, kiểm tra đúng tập khóa và kiểu dữ liệu ở đây áp dụng cho đối tượng nhỏ trong bộ nhớ, chưa phải bộ giải mã dữ liệu từ xa có giới hạn kích thước.

## 9. Tự truy vết kết quả và đọc đúng bằng chứng

Kịch bản demo là ba lượt độc lập nối tiếp trong cùng phiên:

```text
lượt 0: P1 chọn A;    P2 chọn A
lượt 1: P1 chọn B;    P2 chọn B
lượt 2: P1 bỏ lượt;   P2 chọn B
```

| Sau khi chốt | Thứ tự xét | Bể | A | B | Điểm P1 | Điểm P2 | Giải thích |
|---|---|---:|---:|---:|---:|---:|---|
| Ban đầu | Chưa xét | 3 | 0 | 0 | 0 | 0 | Revision 0 |
| Lượt 0 | P1 rồi P2 | 1 | 2 | 0 | 1 | 1 | Hai người đều tưới A thành công |
| Lượt 1 | P2 rồi P1 | 0 | 2 | 1 | 1 | 2 | P2 dùng đơn vị nước còn lại |
| Lượt 2 | P1 rồi P2 | 0 | 2 | 1 | 1 | 2 | P1 bỏ lượt; P2 không còn nước để dùng |

Lượt 2 vẫn nâng revision từ 2 lên 3. “Không đổi nước” không có nghĩa “chưa chốt lượt”. Nếu chỉ so sánh điểm mà bỏ revision, giao diện có thể báo nhầm ý định còn pending.

Khi chạy nguyên khung mã, kết quả có `"checks": 57773`, `"scripts": 729` và ba snapshot tương ứng bảng trên. Số assertion là số lần gọi kiểm tra tường minh của giàn thử; các phép kiểm tra bên trong validator không cộng vào bộ đếm này.

### 9.1. Vì sao có 729?

Mỗi người có ba lựa chọn trong mỗi lượt. Hai người, ba lượt tạo sáu vị trí lựa chọn, nên có `3^6 = 729` chuỗi. Vòng lặp cuối xét hết các chuỗi này:

- Chạy một trọng tài kiểu dedicated.
- Chạy nhãn listen với thứ tự nhận hai ý định đảo lại.
- Chạy hai bản sao mô phỏng trung thực với hai thứ tự nhận khác nhau.
- So trạng thái cuối và hai đẳng thức bảo toàn.

Giàn thử còn kiểm tra riêng nhãn mesh-referee với kịch bản demo, sai binding, thiếu đầu vào, sửa đối tượng sau khi gửi, lặp/xung đột, sai nguồn, khoảng trống revision, trạng thái sai luật, tính bất biến của snapshot và giới hạn sáu lượt.

Đây là kiểm tra hữu ích cho **mô hình nhỏ đã nêu**. Nó chưa bao phủ mọi chuỗi sáu lượt, chưa kiểm tra mọi đối tượng JavaScript có thể hình thành, và không phải chứng minh hình thức cho một sản phẩm mạng.

### 9.2. Những điều không được kết luận

Không suy từ kết quả trên rằng:

- Dedicated và listen có cùng độ trễ hoặc cùng mức công bằng vận hành.
- Một chuỗi `from` do bên ngoài tự gửi là danh tính đã xác thực.
- Kết quả có revision lớn nhất luôn là lịch sử đúng.
- Cùng reducer giúp các peer tự tìm được đầu vào đang thiếu.
- So sánh state key thay thế chữ ký, xác thực hay cơ chế lưu bền.
- Chương trình đã kiểm tra engine, RPC, relay, mất kết nối thật, tiến trình sập hoặc chuyển host.
- Mermaid đã được render trong một giao diện cụ thể.

Thử nghiệm mô hình là một lớp bằng chứng. Adapter mạng, tích hợp engine, môi trường chạy và trải nghiệm người chơi cần có các phép kiểm tra riêng.

## 10. Gắn với nguyên mẫu game mà không làm mờ quyền

Ví dụ vườn có thể đi vào một game engine qua các ranh giới sau. Đây là hướng phân chia trách nhiệm, không phải mã tích hợp RPC.

### 10.1. Từ UI tới ý định

Nút “Tưới A” đọc bản confirmed đang hiển thị, tạo ý định chứa session, epoch, turn và baseRevision tương ứng. UI đánh dấu ý định đang chờ, có thể phát hoạt ảnh nhấn nút, nhưng chưa sửa điểm confirmed.

Nếu kết quả mới đến trong lúc người chơi thao tác, adapter phải đối chiếu ngữ cảnh trước khi gửi. Đừng tự lấy ý định của lượt cũ áp sang lượt mới, vì người chơi đã ra quyết định dựa trên một bể nước khác.

### 10.2. Từ adapter tới trọng tài

Adapter chịu trách nhiệm biến sự kiện từ lớp kết nối thành người gửi đã được hệ thống phiên công nhận, rồi ánh xạ tới quyền điều khiển. Trong mã, bảng binding cố định đã thay thế phần đó để tập trung vào luật.

Một thiết kế thực còn cần giới hạn kích thước dữ liệu, tài nguyên xử lý, vòng đời kết nối và chính sách phiên. Chỉ thêm một trường player vào JSON không giải quyết được các trách nhiệm này. Không đưa trực tiếp một đối tượng từ xa vào `reduce()` trước khi kiểm tra hợp đồng.

### 10.3. Từ trọng tài tới bản sao và hiển thị

Chỉ sau khi commit, trọng tài tạo bundle cho revision kế. Replica kiểm tra trước khi thay confirmed. UI đọc confirmed mới và bỏ trạng thái pending tương ứng với ý định đã được chốt, thay vì tiếp tục cộng dồn hoạt ảnh thành điểm.

Một replica có thể nhận kết quả sau replica khác. “Mọi người cuối cùng có cùng kết quả được chấp nhận” khác với “mọi màn hình đổi trong cùng thời điểm thực”. Ví dụ không mô hình hóa khoảng chênh lệch đó.

### 10.4. Không trộn dữ liệu gameplay với trình bày

Một màu nút bật sáng, âm thanh tưới, hạt nước bay hoặc vị trí camera thường không cần trở thành dữ liệu authority của vườn. Ngược lại, bể, sức chứa luống, điểm, lượt và kết quả đã chốt phải theo cùng hợp đồng.

Giữ reducer nhỏ và độc lập giúp bạn kiểm tra luật trước khi gắn đồ họa, âm thanh và vòng lặp cập nhật. Nó cũng giúp thay vị trí chạy trọng tài mà không vô tình tạo hai phiên bản luật.

## 11. Khi thiếu dữ kiện, mất trọng tài hoặc cần khôi phục

### 11.1. An toàn trạng thái và khả năng tiến tiếp

Với ví dụ này, thiếu P2 thì `close()` trả `WAIT`. Thuộc tính giữ được là không đoán ý định và không chi tài nguyên hai lần; cái phải chấp nhận là lượt chưa tiến.

Nếu muốn tự bỏ lượt cho người vắng, cần quy tắc thời hạn rõ ràng, ai có quyền quyết định hết hạn và cách mọi bên nhận cùng quyết định. Đó là thay đổi luật, không phải tối ưu nhỏ. Mã hiện tại không dùng đồng hồ, không có timeout và không có thao tác kick hay tự chọn hộ.

### 11.2. Gặp GAP không có nghĩa tải tùy ý một bản mới hơn

Replica giữ revision 0 nhưng nhận bundle 1→2 sẽ trả `GAP`. Nó chưa biết kết quả 0→1, nên không được nhận bừa trạng thái kế tiếp.

Một giao thức khôi phục có thể chọn truyền lại lịch sử liên tiếp hoặc tải snapshot đã được kiểm tra theo hợp đồng của phiên. Muốn làm được cần xác định nguồn có thẩm quyền, version, phiên/epoch, điểm cắt lịch sử và cách ghép các kết quả đến trong lúc tải. Các thao tác này **chưa được triển khai** trong ví dụ.

Đừng “sửa” `GAP` bằng cách gán `this.#state = b.next` ở mọi trường hợp. Làm vậy xóa mất điều kiện đã cam kết về chuỗi trạng thái.

### 11.3. Trọng tài mất kết nối

Một chính sách đơn giản cho nguyên mẫu hợp tác nhỏ:

1. Giữ bản confirmed cuối mà từng client đã chấp nhận; không đổi pending thành phần thưởng.
2. Hiển thị phiên đang chờ hoặc kết thúc theo quy tắc sản phẩm.
3. Không tự suy ra trọng tài mới từ người có revision cao nhất.
4. Nếu chưa có giao thức phục hồi, cho phép bắt đầu **một phiên mới được phân biệt rõ**, thay vì giả vờ tiếp tục phiên cũ.

Nếu muốn chuyển host thật, phải giải quyết quyền ai được chuyển, trạng thái nào được chọn, ranh giới commit, ý định đang chờ, phát hiện các kết quả cũ và việc các bên cùng chấp nhận thế hệ mới. Bài này chỉ có trường epoch cố định để minh họa ngữ cảnh; không có thuật toán chuyển thế hệ.

Một snapshot trong RAM không bảo đảm lưu bền sau khi tiến trình sập. Việc xuất hiện một trường revision cũng không tạo nhật ký bền vững.

### 11.4. Hai peer cùng đúng mã vẫn có thể đứng chờ khác nhau

Giả sử cả hai peer đã nhận P1 tưới A, nhưng chỉ peer X nhận ý định P2 bỏ lượt. X có thể chốt, Y phải chờ. Y không thể tự chứng minh P2 bỏ lượt chỉ từ việc X đã tiến.

Trong giàn thử `runReplicated()`, người gọi chủ động cấp đủ cùng bộ ý định rồi so kết quả. Trong hệ thống thật, chính việc thống nhất bộ ý định được chọn và xử lý bất đồng là phần giao thức còn thiếu. Cần nhận diện thiếu sót đó thay vì đặt tên “P2P” rồi xem như đã giải quyết.

## 12. Chọn kiến trúc từ mục tiêu nguyên mẫu

Không có mô hình tốt nhất cho mọi trò chơi. Hãy chọn dựa trên điều bạn cần kiểm chứng trong vòng làm việc hiện tại và điều bạn chưa có khả năng vận hành.

| Bối cảnh | Lựa chọn khởi đầu có thể hợp lý | Điều phải ghi rõ |
|---|---|---|
| Nguyên mẫu vườn, hai bạn chơi cùng, chấp nhận kết thúc khi host rời | Listen server, một nơi chốt luật | Host là ai; lối vào cục bộ vẫn qua kiểm tra; không hứa chuyển host |
| Cần tách phiên khỏi máy của người chơi và có một nơi chốt điểm | Dedicated referee | Chi phí vận hành, giám sát lỗi, đóng phiên và lưu bền nếu cần |
| Muốn học mô phỏng từ đầu vào giữa các peer trung thực | Hai peer cùng reducer, quy tắc lượt rõ | Mới kiểm tra tính xác định; chưa có đồng thuận hay xử lý phân nhánh |
| Các peer giao tiếp trực tiếp nhưng điểm cần một quyết định duy nhất | Đường P2P kết hợp referee | Đường dữ liệu nào đi ngang hàng, dữ liệu nào phải được R chấp nhận |
| Game có nhiều đối tượng và muốn phân phối authority | Đặc tả quyền theo đối tượng trước khi chọn SDK | Tương tác với tài nguyên chung, chuyển quyền, xử lý gián đoạn |

### 12.1. Sáu câu hỏi trước khi viết lớp kết nối

1. Trường nào của game cần một kết quả chung? Trong vườn là nước, điểm, lượt.
2. Ai được đề nghị thay đổi và ai được chấp nhận nó?
3. Một kết quả đã chốt được nhận diện bằng dữ kiện nào?
4. Khi thiếu người chơi hoặc thiếu kết quả, game chờ, bỏ lượt theo luật hay kết thúc?
5. Nếu máy có thẩm quyền rời, mức mất tiến độ nào sản phẩm chấp nhận?
6. Kết luận nào cần đo trên môi trường thực thay vì suy từ sơ đồ?

Với bài tập vườn, tôi chọn **một referee rõ ràng trước**, vì mục tiêu là hiểu luật tranh tài nguyên và ranh giới commit. Sau khi reducer và hợp đồng ổn định, có thể đổi cách bố trí vai trò để so sánh vòng đời phiên. Lựa chọn đó không khẳng định server tập trung luôn tối ưu cho mọi game.

### 12.2. Bản mô tả kiến trúc một trang

Một đặc tả ngắn nhưng dùng được nên có:

```text
Luật được chốt: nước, sức chứa luống, điểm, lượt.
Ý định: một lựa chọn A/B/null mỗi người mỗi lượt.
Quyền: R chốt; P1 và P2 chỉ đề nghị cho ô được gán.
Bố trí: R riêng trong thí nghiệm A; P1-host trong thí nghiệm B.
Đồng bộ: bundle liên tiếp, replica tự kiểm tra trước khi áp.
Khi thiếu đầu vào: WAIT, không mặc định bỏ lượt.
Khi thiếu kết quả: giữ confirmed, không nhảy revision.
Khi R mất: chưa chuyển host; báo chờ/kết thúc theo thiết kế.
Ngoài phạm vi: mạng thật, danh tính thật, lưu bền, đồng thuận.
```

Một đội có thể triển khai khác, nhưng các câu trả lời này phải nhất quán với nhau. Không ghi “không mất tiến độ” trong yêu cầu sản phẩm nếu bản thử nghiệm chỉ giữ trạng thái trong RAM.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Biểu hiện, nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đồng nhất P2P với không có authority | Không ai trả lời được ai chốt bể chung | Vẽ sơ đồ quyền riêng với sơ đồ đường truyền |
| Đồng nhất relay với trọng tài | Dữ liệu được chuyển tiếp nhưng hai máy tự cộng điểm khác nhau | Chỉ rõ thành phần chạy luật, thành phần chỉ chuyển dữ liệu |
| Client gửi số điểm mong muốn | Tầng nhận yêu cầu gán thẳng điểm vào confirmed | Gửi ý định; trọng tài tính thay đổi theo trạng thái hiện tại |
| Tin nhãn player trong nội dung | Mã không đối chiếu quyền điều khiển từ lớp phiên | Binding phải đến từ nguồn có thẩm quyền ngoài nội dung yêu cầu |
| Host sửa trạng thái bằng đường tắt | Cùng nút bấm nhưng code path của host khác người còn lại | Đưa ý định cục bộ qua cùng hợp đồng luật |
| Ưu tiên theo callback | Đảo thứ tự nhận làm đổi người được nước cuối | Chốt đủ đầu vào và dùng thứ tự trò chơi đã công bố |
| Cộng lại khi nhận lặp | Hai lần áp cùng bundle làm tăng điểm hai lần | Định danh kết quả và trả biên nhận lặp, không chạy tác dụng lần nữa |
| Gộp lặp và xung đột | Một ô có hai target nhưng mã im lặng chọn cái sau | Quy định ô bất biến hoặc có quy tắc sửa rõ; bài dùng CONFLICT |
| Lấy bản revision cao nhất vô điều kiện | Replica nhảy từ 0 lên 2 dù thiếu 0→1 | Kiểm tra tính liên tiếp; dùng giao thức khôi phục riêng |
| Chỉ kiểm tra bảo toàn tổng | Tổng nước đúng nhưng điểm ghi cho sai người | Tính lại chuyển trạng thái từ ý định và luật, không chỉ so tổng |
| Dùng đồng hồ địa phương trong reducer | Cùng ý định nhưng kết quả lệch giữa lần chạy | Đưa quyết định thời gian vào hợp đồng có thẩm quyền; ví dụ bỏ đồng hồ |
| Coi khóa so sánh là chữ ký | Không có xác thực nguồn nhưng gọi dữ liệu là đáng tin | Tách so sánh dữ liệu khỏi xác thực và quyền chốt |
| Cho phép sửa snapshot từ bên ngoài | Giao diện đổi tank mà không có commit | Trả bản sao bất biến, giữ trạng thái thuộc đúng lớp sở hữu |
| Đổi host bằng một biến | Hai nút tự nghĩ mình là trọng tài hoặc giữ lịch sử khác | Không hứa migration khi chưa có giao thức; chọn chính sách dừng an toàn |

“Không chấp nhận” không đồng nghĩa “đã sửa lỗi mạng”. Ví dụ `GAP` chỉ phát hiện chưa đủ chuỗi để áp kết quả. Phần tìm nguồn đúng và phục hồi có thể cần hành động tiếp theo, nhưng không nên âm thầm đổi confirmed để làm mất cảnh báo.

## Bài thực hành

Mỗi bài dưới đây bắt đầu lại từ dữ kiện của chính bài đó, không lấy nước hoặc điểm còn dư của bài trước. Tất cả dùng luật vườn ở mục 6, trừ khi đề ghi rõ khác. Hãy tự giải trước khi mở phần đối chiếu.

### Bài 1. Đừng nhầm đường truyền với quyền

Ba người chơi gửi ý định đến R. R chạy luật và phát kết quả có revision. Một dịch vụ T chỉ chuyển tiếp dữ liệu giữa các tiến trình. R chạy trên máy riêng, không phải máy của người chơi.

1. Thành phần nào là trọng tài, thành phần nào là relay?
2. Mô hình chốt trạng thái gần dedicated hay listen?
3. Có thể kết luận độ trễ tốt hơn ngang hàng trực tiếp không?
4. Cần thêm hai thông tin gì để thiết kế khôi phục một replica bị thiếu kết quả?

Bài này mở rộng số người ở phần sơ đồ vai trò, **không** yêu cầu chạy bộ reducer hai người nguyên trạng.

<details>
<summary>Đối chiếu bài 1</summary>

R là trọng tài vì chạy luật và chốt kết quả. T là relay ở chức năng đã nêu; không có dữ kiện cho thấy T quyết định luật.

R trên máy riêng làm phần chốt trạng thái gần dedicated server. Không thể suy độ trễ từ tên mô hình hoặc từ việc có relay.

Để khôi phục, tối thiểu cần biết cách xác định nguồn/trạng thái có thẩm quyền và cách ghép revision còn thiếu, chẳng hạn lịch sử liên tiếp hay snapshot với điểm cắt được chấp nhận. Còn cần kiểm tra phiên, thế hệ, phiên bản luật và xử lý kết quả đến trong lúc phục hồi. Chỉ một số revision mới hơn chưa đủ.

</details>

### Bài 2. Truy vết khan hiếm theo lượt

Bắt đầu từ bể 3, A = B = 0, điểm P1 = P2 = 0, revision 0. Chốt lần lượt:

```text
lượt 0: P1 -> B, P2 -> B
lượt 1: P1 -> A, P2 -> null
lượt 2: P1 -> A, P2 -> A
```

Ghi bể, A, B, điểm và revision sau từng lượt. Khi replica đã áp đủ ba bundle, nếu nhận lại bundle của **lượt 1** thì trả `DUPLICATE` hay `STALE` theo đúng mã bài?

<details>
<summary>Đối chiếu bài 2</summary>

| Sau lượt | Bể | A | B | P1 | P2 | Revision |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 2 | 1 | 1 | 1 |
| 1 | 0 | 1 | 2 | 2 | 1 | 2 |
| 2 | 0 | 1 | 2 | 2 | 1 | 3 |

Lượt 1 xét P2 trước, nhưng P2 bỏ lượt, nên P1 dùng đơn vị còn lại. Lượt 2 không còn nước nhưng vẫn chốt.

Bundle của lượt 1 là chuyển 1→2, cũ hơn revision 3, nên replica trả `STALE`. Replica chỉ giữ biên nhận mới nhất để phân biệt lặp ở revision hiện tại, không giữ toàn bộ sổ biên nhận lịch sử.

</details>

### Bài 3. Tiếp nhận không phải đã chốt

Tạo `RoundMachine({ a: "P1", b: "P2" })` mới ở trạng thái đầu. Giữ nguyên trạng thái đầu làm ngữ cảnh tạo các ý định dưới đây:

1. Tuyến a gửi P1 tưới A.
2. Gọi `close()`.
3. Tuyến a gửi lại chính ý định P1 tưới A.
4. Tuyến a gửi P1 tưới B trong cùng lượt.
5. Tuyến b gửi P2 bỏ lượt.
6. Gọi `close()`.

Ghi mã trả về từng bước và trạng thái cuối. Bước nào làm thay đổi confirmed?

<details>
<summary>Đối chiếu bài 3</summary>

Kết quả lần lượt: `ACCEPTED`, `WAIT`, `DUPLICATE`, `CONFLICT`, `ACCEPTED`, `COMMITTED`.

Confirmed chỉ đổi khi bước 6 chốt đủ hai ô. Ý định tưới B ở bước 4 không thay ý định tưới A đã nhận.

Trạng thái cuối: bể 2, A = 1, B = 0, điểm P1 = 1, P2 = 0, turn = revision = 1. `WAIT` không tiêu nước; `ACCEPTED` không tự cộng điểm.

</details>

### Bài 4. Chuỗi bundle đến không như mong muốn

Lấy ba bundle của kịch bản demo mục 9, gọi lần lượt là b0 (0→1), b1 (1→2), b2 (2→3). Một `Replica("R")` mới nhận theo thứ tự:

```text
nguồn khác R: b0
R: b1
R: b0
R: b0
R: b1
R: b2
R: b0
```

Ghi cặp “kết quả, revision sau lời gọi” cho từng dòng. Không tự thêm bước tải snapshot.

<details>
<summary>Đối chiếu bài 4</summary>

| Lần | Kết quả | Revision sau lời gọi |
|---:|---|---:|
| 1 | WRONG_ISSUER | 0 |
| 2 | GAP | 0 |
| 3 | APPLIED | 1 |
| 4 | DUPLICATE | 1 |
| 5 | APPLIED | 2 |
| 6 | APPLIED | 3 |
| 7 | STALE | 3 |

Lần 2 không làm bản sao nhảy lên 2. Lần 4 không chạy lại tác dụng của lượt 0. Lần 7 không quay lùi và không phải biên nhận mới nhất.

</details>

### Bài 5. Đếm đúng nút

Có bốn tiến trình tổng cộng:

1. Mesh đầy đủ vô hướng có bao nhiêu cặp kết nối?
2. Một trong bốn làm trung tâm hình sao thì có bao nhiêu đường?
3. Nếu yêu cầu là **bốn người chơi và thêm một R riêng**, hình sao có bao nhiêu đường?
4. Từ các số trên, có thể tính dung lượng dữ liệu hoặc kết luận độ trễ không?

<details>
<summary>Đối chiếu bài 5</summary>

1. `4 × 3 / 2 = 6` cặp.
2. `4 − 1 = 3` đường.
3. Tổng là năm tiến trình, nên có `5 − 1 = 4` đường.
4. Không. Cần ít nhất biết thông điệp nào được gửi, tần suất, kích thước và điều kiện thực tế. Đếm đường trong đồ thị không tính được lưu lượng hay thời gian.

Công thức đang đếm đường logic vô hướng trong đồ thị lý tưởng; không đếm socket, luồng dữ liệu một chiều hay phiên relay cụ thể.

</details>

### Bài 6. Peer tiến trước chưa phải bằng chứng thống nhất

Hai `RoundMachine` mới X và Y đều dùng binding a:P1, b:P2. Cả hai nhận P1 tưới A. Chỉ X nhận thêm ý định P2 bỏ lượt. Sau đó cả hai gọi `close()`.

1. Kết quả và trạng thái của X, Y là gì?
2. Có nên cho Y nhận ngay snapshot của X chỉ vì revision X lớn hơn?
3. Nếu phiên chưa có giao thức khôi phục/chuyển host, một cách xử lý sản phẩm trung thực là gì?

<details>
<summary>Đối chiếu bài 6</summary>

X trả `COMMITTED`, revision 1, bể 2, A = 1, B = 0, điểm 1:0. Y trả `WAIT`, vẫn revision 0, bể 3, hai luống và điểm đều 0.

Revision lớn hơn không tự chứng minh X là nguồn được phiên cho phép hoặc lịch sử của X là lịch sử được mọi bên chấp nhận. Việc đồng bộ phải theo hợp đồng quyền, ngữ cảnh và khôi phục, không dựa vào phép so số đơn thuần.

Một chính sách phù hợp với phạm vi bài là giữ confirmed cuối đã chấp nhận, hiển thị chờ/kết thúc theo luật, không trao phần thưởng từ pending. Nếu bắt đầu lại, đó phải là phiên mới được phân biệt rõ, không giả vờ đã khôi phục phiên cũ. Không hứa giữ tiến độ sau sập tiến trình khi chỉ có dữ liệu trong RAM.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời bằng một hoặc hai câu, chưa mở đáp án:

1. Một trò chơi có các peer giao tiếp trực tiếp có thể vẫn có một trọng tài không?
2. Điểm khác nhau giữa dedicated server và listen server nằm ở đâu?
3. Tại sao `ACCEPTED` không đủ để hiển thị điểm confirmed mới?
4. Tại sao chờ đủ đầu vào rồi chuẩn hóa thứ tự chưa tạo thành đồng thuận?
5. `stateKey()` chứng minh được và không chứng minh được điều gì?
6. `GAP` nên làm thay đổi confirmed ra sao trong mã bài?
7. Trường epoch có sẵn có nghĩa chuyển host đã được triển khai chưa?
8. Thuộc tính công bằng hẹp nào được giàn thử kiểm tra?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Có. Đường giao tiếp không tự xác định ai được chốt luật; R vẫn có thể quyết định nước và điểm.
2. Dedicated chạy vai trò server riêng; listen đặt vai trò server cùng máy một người chơi. Cả hai vẫn có thể dùng cùng hợp đồng luật.
3. Nó chỉ cho biết một ô ý định đã được nhận. Cần đủ dữ kiện, commit và việc replica áp kết quả trước khi điểm confirmed ở client đổi.
4. Những bước đó giả định các bên đã có cùng bộ đầu vào được chọn. Chúng chưa giải quyết bất đồng, chia cắt, bầu chủ hay đầu vào còn thiếu.
5. Nó so sánh biểu diễn có thứ tự cho đúng schema vườn. Nó không xác thực nguồn, không phải chữ ký hay bằng chứng một lịch sử là hợp lệ trong mọi bối cảnh.
6. Giữ nguyên. Ví dụ không tự bỏ qua revision trung gian hay tự tải snapshot.
7. Chưa. Epoch cố định 1, không có giao thức chọn, chấp nhận và bảo vệ ranh giới giữa hai thế hệ.
8. Khi có cùng bộ ý định hợp lệ của lượt, đảo thứ tự nhận P1/P2 không đổi kết quả. Không phải công bằng tuyệt đối giữa người chơi hay giữa môi trường vận hành.

</details>

## Checklist trước khi xuất bản

- [ ] Vẽ hai sơ đồ riêng và chỉ ra được nơi chuyển thông điệp, nơi chốt trạng thái.
- [ ] Gán authority cho từng trường tank, plots và score, không chỉ đặt tên máy.
- [ ] Chỉ ra relay/lobby/session không tự thực thi luật hoặc quyết định điểm trong kiến trúc đã chọn.
- [ ] Kiểm tra đường gửi của mọi client, kể cả host, chỉ tạo ý định qua cùng hợp đồng luật.
- [ ] Tách pending, confirmed và hiệu ứng hiển thị; không ghi phần thưởng từ pending.
- [ ] Đảo thứ tự nhận P1/P2 với cùng bộ ý định và đối chiếu kết quả không đổi.
- [ ] Thử sai session, epoch, luật, trạng thái gốc và revision; xác nhận confirmed không đổi khi bị từ chối.
- [ ] Thử lặp cùng nội dung và xung đột khác nội dung; xác nhận không cộng tác dụng hai lần.
- [ ] Đưa bundle 1→2 vào replica revision 0; kiểm tra GAP giữ nguyên trạng thái thay vì chọn revision lớn nhất.
- [ ] Ghi chính sách khi thiếu đầu vào hoặc mất trọng tài và phần khôi phục chưa được triển khai.
- [ ] Mô tả điều kiện các peer trung thực đã nhận cùng đầu vào; không gọi giàn thử đó là đồng thuận hoàn chỉnh.
- [ ] Ghi riêng kết quả kiểm thử luật trong bộ nhớ và những kiểm thử mạng/engine thực còn thiếu.

**Điểm cốt lõi:** chọn kiến trúc bắt đầu từ câu hỏi “ai được quyết định sự thật nào của game?”. Sau đó mới chọn nơi chạy vai trò đó, đường đưa ý định tới nó và cách các bản sao nhận kết quả. Một hợp đồng nhỏ nhưng rõ ràng tốt hơn một nhãn kiến trúc lớn nhưng không trả lời được lúc hai người tranh cùng tài nguyên.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức hoặc bài viết gốc của tác giả kỹ thuật. Phiên bản tài liệu engine được ghi trong liên kết để tránh vô tình trộn API giữa các phiên bản. Luật vườn, bảng so sánh bốn trục và bộ kiểm thử là ví dụ do bài học xây dựng, không phải triển khai được các tài liệu này chứng nhận.

1. [Unity Netcode for GameObjects 2.4: Network topologies](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/terms-concepts/network-topologies.html). Đối chiếu thuật ngữ topology, client-server và authority; không suy một quyền cụ thể chỉ từ hình nối.
2. [Unity Netcode for GameObjects 2.4: Client-server](https://docs.unity3d.com/Packages/com.unity.netcode.gameobjects@2.4/manual/terms-concepts/client-server.html). Đối chiếu dedicated server và listen server cùng vai trò của server trong mô hình.
3. [Godot 4.5: High-level multiplayer](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html). Đọc tiếp về lớp multiplayer của engine, peer, RPC và vòng đời kết nối; bài này chưa tích hợp các API đó.
4. [Godot 4.5: Node.set_multiplayer_authority](https://docs.godotengine.org/en/4.5/classes/class_node.html#class-node-method-set-multiplayer-authority). Kiểm tra giới hạn của việc gán authority: không tự nhân bản thay đổi sang peer khác và không tự áp cho node con được thêm về sau.
5. [Steamworks: Networking overview](https://partner.steamgames.com/doc/features/multiplayer/networking). Đối chiếu khả năng kết nối/relay với trách nhiệm ứng dụng; lớp truyền thông không tự quyết định luật vườn.
6. [Unity Multiplayer Services SDK: Connect players](https://docs.unity.com/en-us/mps-sdk/connect-players). Đọc vai trò các cách kết nối người chơi trong dịch vụ; phân biệt thiết lập kết nối với quyền chốt trạng thái gameplay.
7. [Glenn Fiedler: Deterministic Lockstep](https://gafferongames.com/post/deterministic_lockstep/). Bài viết gốc giải thích mô phỏng từ đầu vào và khó khăn bảo đảm tính xác định, đặc biệt khi có số thực, môi trường biên dịch và nền tảng khác nhau. Vườn dùng số nguyên và quy tắc nhỏ để thu hẹp vấn đề, không giải quyết toàn bộ thách thức đó.
