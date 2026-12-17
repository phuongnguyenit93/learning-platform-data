# Phân quyền sở hữu đối tượng và nguồn quyết định trạng thái

> **Trọng tâm bài học:** Tách chủ sở hữu theo luật chơi, bên điều khiển tạm thời và nguồn chốt trạng thái để bàn giao quyền mà không áp nhầm thao tác từ vòng đời cũ. **Nguyên tắc cốt lõi:** Mỗi trường chuẩn phải có đường ghi rõ ràng; chỉ áp dụng lệnh sau khi đối chiếu đúng kết nối, đời đối tượng, lease, thứ tự và điều kiện luật, không xem bản sao hay việc đã xếp hàng là bằng chứng thành công.

## Mục tiêu học tập

1. Phân biệt người chơi, kết nối, đối tượng mạng, chủ sở hữu theo luật chơi, bên điều khiển và nguồn trạng thái có thẩm quyền.
2. Lập bảng ai được đề nghị, ai được ghi từng trường; không lấy quyền hiển thị hoặc vai trò engine làm bằng chứng cho toàn bộ luật chơi.
3. Mô tả một lần bàn giao quyền điều khiển tại ranh giới tick, với thời hạn và chính sách xử lý thao tác đang chờ.
4. Dùng các thế hệ vòng đời để từ chối dữ liệu cũ sau khi chuyển quyền, kết nối lại, tái sử dụng ID hoặc đổi cảnh.
5. Kiểm tra lệnh rời rạc có số thứ tự, phân biệt đã nhận vào hàng đợi với đã áp dụng hiệu ứng.
6. Viết kiểm thử xác định cho trường hợp trùng, thiếu thứ tự, hết hạn, chuyển nhóm và đọc bản chụp trạng thái.

## 1. Một luống cây có thể thuộc Ada nhưng do Bình điều khiển

Trong trò chơi khu vườn hợp tác, Ada có luống cây A. Khi Ada mở bảng hướng dẫn, Bình nhận thao tác tưới giúp trong một khoảng thời gian. Tên người nhận thành quả trên luống vẫn là Ada, thiết bị gửi thao tác là của Bình, còn lượng nước thực sự tăng bao nhiêu do máy chủ quyết định. Ba quan hệ này không mâu thuẫn:

- **Sở hữu trong luật chơi:** Ada được ghi nhận là người sở hữu luống cây.
- **Quyền điều khiển tạm thời:** kết nối đang hoạt động của Bình được phép đề nghị thao tác tưới trên luống.
- **Quyền quyết định trạng thái:** tiến trình mô phỏng có thẩm quyền kiểm tra đề nghị và ghi lượng nước, bồn nước, thời điểm, phiên bản trạng thái.

Nếu gộp tất cả thành một biến `ownerId` rồi dùng nó ở mọi tầng, trò chơi dễ xuất hiện lỗi khó hiểu: quyền chuyển rồi nhưng thao tác cũ vẫn chạy; người kết nối lại nhận được thao tác từ phiên trước; giao diện hiện Bình là chủ luống chỉ vì Bình đang cầm quyền điều khiển. Bài này tách từng quan hệ và xây một mô hình thuần bộ nhớ có thể kiểm thử từng ranh giới đó.

Mục tiêu là **thiết kế phòng vệ, làm rõ hợp đồng trạng thái**, không phải xây hệ thống xác thực hay triển khai một giao thức mạng hoàn chỉnh. Các ví dụ chỉ mô phỏng chăm sóc cây, chạy trên một tiến trình, không kết nối đến dịch vụ hay máy của người khác.

### Kiến thức cần có

Bạn nên biết vòng lặp cập nhật cố định, sự khác nhau giữa lệnh đầu vào và trạng thái, `Map`, hàm, đối tượng JavaScript, kiểm thử bằng assertion. Bài không đòi hỏi đã dùng một engine mạng. Nếu quen RPC, hãy hiểu các hàm `connect`, `plan` trong ví dụ là API nội bộ của bộ kiểm thử, **không phải RPC được mở cho client**.

## 2. Từ vựng: tách tên gọi trước khi tách mã

| Khái niệm | Câu hỏi nó trả lời | Ví dụ trong vườn | Không tự động có nghĩa là |
|---|---|---|---|
| Người tham gia theo luật chơi | Thành quả, quyền trong trò chơi gắn với ai? | `ada`, `binh` | Một socket đang kết nối |
| Peer | Đầu mối vận chuyển được gọi thế nào? | `peer-a` | Danh tính người dùng đã xác thực |
| Thế hệ kết nối | Đây là lần sống nào của peer đó? | `peer-b`, thế hệ 2 | Quyền sở hữu mọi đối tượng |
| Đối tượng mạng | Đang nói về thực thể nào? | `bed-a` | Một thực thể tồn tại mãi |
| Đời đối tượng, incarnation | Đây là lần tạo thứ mấy của ID ấy? | `bed-a`, đời 2 | Cùng luống cũ chỉ vì cùng tên |
| Chủ sở hữu theo luật chơi | Luật ghi nhận đối tượng thuộc ai? | `owner = ada` | Người được ghi trực tiếp lượng nước |
| Bên điều khiển | Kết nối nào được đề nghị thao tác hiện tại? | `controller = peer-b` | Chủ sở hữu thành quả |
| Lease điều khiển | Đợt cấp quyền nào, còn hiệu lực đến đâu? | `lease = 2`, `until = 20` | Mật khẩu hay token bí mật |
| Nguồn có thẩm quyền | Tiến trình nào chốt trạng thái chuẩn? | `garden-server` | Máy đang hiển thị hoạt ảnh |
| Bản sao, replica | Ai giữ bản đọc để trình bày/dự đoán? | Màn hình của Ada | Một nguồn ghi chuẩn thứ hai |
| Quyền quan sát | Ai được nhận thông tin nào? | Cả hai cùng thấy luống | Quyền sửa thông tin đó |

Từ “sở hữu” trong engine thường có nghĩa kỹ thuật riêng. Chẳng hạn, `Node.owner` của Godot phục vụ quan hệ scene, không phải quyền multiplayer. Godot có API multiplayer authority riêng. Không đổi tên trường nghiệp vụ theo một thuộc tính engine chỉ vì cùng chữ “owner”. Xem [Node trong Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_node.html#class-node-method-set-multiplayer-authority).

**Nguyên tắc dùng từ trong đội:** luôn thêm miền nghĩa: “owner theo luật chơi”, “connection đang điều khiển”, “authority của bản ghi”. Trong log, tên `owner` không được đứng một mình nếu nó có thể chỉ hai quan hệ khác nhau.

### 2.1. Tách bảng quyền theo trường trạng thái

Đừng bắt đầu bằng câu hỏi “ai sở hữu toàn bộ object?”. Hãy bắt đầu bằng “trường này có ý nghĩa gì và ai được quyết định nó?”.

| Trường hoặc hành vi | Nguồn đề nghị | Nơi ghi chuẩn | Bản sao phía client được làm gì? |
|---|---|---|---|
| Nút tưới đang được nhấn | Thiết bị người chơi | Bộ đọc input cục bộ | Hiển thị nút đang nhấn |
| Yêu cầu tưới một lần | Controller có lease | Hàng đợi vào máy chủ sau kiểm tra | Hiện biểu tượng đang chờ |
| Nước trong luống | Luật mô phỏng | Máy chủ | Đọc bản đã xác nhận |
| Nước còn trong bồn chung | Luật mô phỏng | Máy chủ | Hiển thị, không tự trừ vĩnh viễn |
| Owner theo luật chơi | Chính sách vườn | Máy chủ qua giao dịch hợp lệ | Hiện nhãn chủ luống |
| Controller hiện tại | Chính sách bàn giao | Máy chủ tại ranh giới xác định | Bật/tắt khả năng gửi đề nghị |
| Con trỏ, viền chọn cục bộ | Thiết bị hiện tại | Lớp trình bày cục bộ | Thay đổi ngay, không đổi luật |
| Âm thanh chờ/xác nhận | Phản hồi giao diện | Lớp trình bày cục bộ | Chạy hiệu ứng phù hợp kết quả |

Một client có thể phản hồi nút bấm ngay mà không tự công bố “đã tưới thành công”. Đây là tách **độ nhanh của phản hồi** khỏi **quyền chốt kết quả**, không phải bắt giao diện chờ im lặng.

Ví dụ này chọn máy chủ có thẩm quyền cho toàn bộ luật tưới. Một kiến trúc khác có thể phân quyền mô phỏng từng nhóm đối tượng, nhưng khi hai nhóm cùng tranh một bồn nước thì phải có một quy tắc chốt chung rõ ràng. Đổi người điều khiển không tự giải quyết bài toán tài nguyên chung.

## 3. Hợp đồng kiến trúc: yêu cầu đi vào, kết quả đi ra

```mermaid
flowchart LR
    IA["Input cục bộ của Ada"] --> AA["Adapter kết nối A"]
    IB["Input cục bộ của Bình"] --> AB["Adapter kết nối B"]
    AA --> Q["Hàng đợi đề nghị có dấu vòng đời"]
    AB --> Q
    P["Chính sách vườn nội bộ"] --> T["Kế hoạch bàn giao tại tick"]
    T --> S["Nguồn chuẩn: garden-server"]
    Q --> S
    S --> V["Bản chụp đã xác nhận"]
    V --> RA["Giao diện Ada"]
    V --> RB["Giao diện Bình"]
```

Adapter đóng gói danh tính kết nối mà tầng vận chuyển đã cung cấp. Nội dung lệnh không được tự quyết định mình đến từ ai. Sau đó mô phỏng kiểm tra đối tượng, đời đối tượng, lease, số thứ tự và điều kiện trò chơi. Giao diện chỉ sử dụng kết quả đã được chốt cho các thông tin có ý nghĩa luật chơi.

Có hai cổng khác nhau:

1. **Cổng đề nghị từ controller:** chỉ nhận thao tác tưới theo một schema hẹp.
2. **Cổng chính sách nội bộ:** tạo, xóa, cấp hoặc thu hồi quyền, chuyển owner. Nó chỉ được gọi bởi bộ điều phối đáng tin trong ví dụ.

Nếu đem `plan(changes)` mở thành RPC công khai rồi để client truyền `controller`, bạn đã thay đổi toàn bộ giả định của bài. Một sản phẩm thật cần chính sách cấp quyền đã kiểm tra: ai được yêu cầu bàn giao, ai phê duyệt, phạm vi nào, trường hợp nào bị từ chối. Bộ kiểm thử ở đây **giả định quyết định chính sách đó đã được thực hiện**, chỉ khảo sát cách áp dụng nó an toàn và xác định trong mô phỏng.

### 3.1. Các bất biến trước khi viết hàm

- **Một nguồn ghi chuẩn:** lượng nước và bồn nước chỉ thay đổi trong đường mô phỏng đã kiểm tra.
- **Một controller hiệu lực cho mỗi luống:** hoặc một cặp peer/thế hệ kết nối, hoặc không ai.
- **Owner độc lập với controller:** giúp tưới không làm đổi người sở hữu.
- **Một đơn vị nước cho một thao tác hợp lệ có hiệu ứng:** client không chọn lượng tăng.
- **Không có nước âm:** chỉ trừ nếu bồn còn nước; lượng nước mỗi luống không vượt 4.
- **Quyền có vòng đời:** lệnh phải khớp cảnh, đời đối tượng, kết nối và lease đang hiệu lực.
- **Bàn giao nhóm không áp dụng một nửa:** toàn bộ mục tiêu trong một kế hoạch phải còn khớp điều kiện.
- **Bản chụp không là tay cầm sửa trạng thái:** trả bản sao chỉ đọc, không trả tham chiếu sống vào mô hình.
- **Nhận vào hàng đợi chưa phải thành công:** phải có kết quả ở tick xử lý.
- **Tài nguyên bộ nhớ có giới hạn:** hàng đợi, số thực thể, kích thước nhóm bàn giao đều hữu hạn.

Đây là hợp đồng kiểm thử được. Những khẩu hiệu như “server authoritative nên chắc chắn đúng” không thay thế các bất biến cụ thể.

## 4. Danh tính ổn định và danh tính theo vòng đời

Một ID dễ đọc hữu ích để tìm đối tượng nhưng chưa đủ để áp dụng thao tác chậm. Hãy tưởng tượng `bed-a` bị xóa rồi tạo lại. Lệnh tưới của luống cũ không được “rơi” sang luống mới.

Mô hình sử dụng các chiều danh tính sau:

| Chiều | Khi nào tăng/thay đổi? | Chặn nhầm lẫn gì? |
|---|---|---|
| `epoch` của cảnh | Khi reset sang cảnh mới | Thao tác còn sót từ thế giới trước |
| `incarnation` của đối tượng | Khi cùng ID được tạo lại | Lệnh cũ áp lên đời đối tượng mới |
| `generation` của kết nối | Khi cùng peer kết nối lại | Callback hoặc hàng đợi của lần kết nối cũ |
| `lease` điều khiển | Khi cấp, chuyển, hết hạn hoặc thu hồi | Lệnh của đợt điều khiển trước |
| `seq` trong lease | Mỗi thao tác rời rạc mới | Trùng lệnh hoặc thiếu thứ tự trong cùng đợt |

Hai nhóm phải khớp cùng nhau:

- **Phong bì từ adapter:** `(peer, connectionGeneration)`.
- **Nội dung lệnh:** `(epoch, entityId, incarnation, lease, seq, op)`.

Các con số này là **dấu phân biệt vòng đời**, không phải bí mật, không thay thế xác thực, không chứng minh người gửi là người dùng nào. Đừng dùng “biết được lease hiện tại” làm điều kiện duy nhất để cấp quyền. Quyền còn phụ thuộc phong bì kết nối và chính sách đã cấp controller.

### 4.1. Chụp danh tính khi nhận, không hỏi lại khi thực thi

Sai lầm điển hình là callback lưu mỗi `peerId` rồi vài tick sau mới tra “peer hiện tại” để gán thế hệ. Nếu peer đã kết nối lại, callback cũ bỗng mang đời mới.

Trong ví dụ, handle kết nối giữ `generation` trong closure ngay khi tạo. Khi nhận một lệnh, hàng đợi sao chép cả phong bì lẫn nội dung. Đổi một biến đối tượng sau khi gọi `input` không sửa ngược được lệnh đã nhận.

Tương tự, một kế hoạch bàn giao giữ `expectedLease` và `incarnation` tại thời điểm lập. Nó không được tự cập nhật theo trạng thái mới chỉ để ép kế hoạch cũ thành hợp lệ.

### 4.2. Vì sao không chỉ tăng một “version” duy nhất?

Có thể thiết kế một số phiên bản tổng, nhưng sẽ khó biết cần làm mất hiệu lực điều gì. Kết nối lại không nhất thiết xóa owner theo luật chơi; chuyển controller không cần tạo lại luống; bản chụp mới không có nghĩa mọi lệnh đang chờ hết hiệu lực.

Tách chiều giúp giải thích lý do từ chối và phạm vi thay đổi. Đổi lại, số trường và bài kiểm thử nhiều hơn. Chỉ giữ những chiều có vòng đời thật sự khác nhau; không sao chép bảng này máy móc cho mọi sản phẩm.

## 5. Lease điều khiển và ranh giới thời gian

Lease ở đây là một **đợt cho phép đề nghị thao tác**, có số thế hệ và một mốc hết hạn theo tick của nguồn chuẩn. Nó không phải khóa phân tán, chứng thư hay giao thức đồng thuận.

Ví dụ: một grant được chốt ở tick 1, `until = 3`. Khoảng hiệu lực là **[1, 3)**. Lệnh được xử lý ở tick 2 có thể hợp lệ; lệnh được xử lý đúng tick 3 đã muộn. Thời điểm máy người chơi bấm nút không kéo dài lease.

Máy chủ không dùng giờ trên thiết bị người chơi để chốt. Tất cả mốc trong mô phỏng này là tick nguyên, được tăng bởi `step()`.

### 5.1. Thứ tự xử lý một tick

1. Tăng tick.
2. Thu hồi các lease đã chạm `until`, tăng số lease và xóa controller.
3. Kiểm tra toàn bộ kế hoạch bàn giao được hẹn cho tick này.
4. Nếu tất cả điều kiện còn đúng, áp dụng cả nhóm; nếu một điều kiện sai, từ chối cả nhóm.
5. Tách hàng đợi hữu hạn ra thành một batch và sắp thứ tự xử lý.
6. Kiểm tra từng lệnh rồi áp dụng hoặc trả mã từ chối.
7. Công bố bản chụp với phiên bản trạng thái mới.

Thứ tự này là **một lựa chọn thiết kế được công bố**, không phải quy luật chung cho mọi game. Nó chọn ranh giới dễ giải thích: ở tick bàn giao, lệnh của lease cũ không được ghi trạng thái, kể cả được xếp hàng trước đó.

```mermaid
sequenceDiagram
    participant A as Controller cũ
    participant D as Chính sách nội bộ
    participant S as Mô phỏng chuẩn
    participant B as Controller mới
    participant U as Giao diện quan sát
    A->>S: Đề nghị với lease 1 đang chờ
    D->>S: Lập kế hoạch cấp lease kế tiếp cho B
    Note over S: Tick 3: hết hạn, kiểm tra kế hoạch, chốt bàn giao
    S-->>A: old-lease cho đề nghị còn chờ
    S-->>B: Bản chụp controller B, lease 2
    B->>S: Đề nghị mới, lease 2, seq 1
    Note over S: Tick 4: kiểm tra rồi tưới một đơn vị
    S-->>B: watered và bản chụp xác nhận
    S-->>U: Bản chụp đã xác nhận để trình bày
    Note over U: Quan sát không tạo thêm writer chuẩn
```

### 5.2. Một lần chuyển cần giữ điều gì?

Một mục tiêu trong kế hoạch chứa:

- ID và đời thực thể cần thay đổi.
- `expectedLease` mà chính sách đã dựa vào khi lập kế hoạch.
- Owner theo luật chơi sau chuyển.
- Controller mới cùng thế hệ kết nối, hoặc `null` để không ai điều khiển.
- Tick hết hạn của grant mới.

Trước khi ghi bất kỳ mục tiêu nào, mô phỏng kiểm tra tất cả mục tiêu còn tồn tại, đúng đời, đúng lease dự kiến, kết nối mới còn sống và hạn mới còn ở tương lai. Chỉ sau đó nó mới sửa state trong một đoạn không gọi ra renderer, transport hay callback bên ngoài.

“Tính nguyên tử” ở đây có phạm vi rõ: **những thay đổi của cùng một batch bàn giao trong một tiến trình không bị áp dụng một phần**. Nó không có nghĩa hai máy lập tức nhìn thấy cùng bản chụp; cũng không hoàn tác các đợt hết hạn vốn đã xảy ra trước bước kiểm tra batch.

Nếu một lease hết hạn đúng tick kế hoạch dự định thực thi, bước hết hạn làm tăng lease trước. `expectedLease` cũ không còn đúng, batch bị từ chối. Chính sách phải đọc lại trạng thái rồi lập kế hoạch mới; không âm thầm bỏ điều kiện so khớp để “chuyển cho bằng được”.

### 5.3. Chuyển controller không phải chuyển authority

Trong toàn bộ ví dụ, `authority = "garden-server"` không đổi. Có thể chuyển Ada → Bình → Ada nhiều lần mà nguồn ghi chuẩn vẫn là một tiến trình. Chuyển người quyết định trạng thái sang tiến trình khác là **migration thẩm quyền**, cần xử lý lưu trạng thái, thứ tự, phục hồi và nguồn ghi duy nhất qua quá trình chuyển. Bài này không triển khai migration đó.

## 6. Lệnh tưới: đúng người, đúng đời, đúng thứ tự, đúng luật

Body được chấp nhận chỉ gồm sáu trường:

```json
{
  "epoch": 1,
  "id": "bed-a",
  "incarnation": 1,
  "lease": 1,
  "seq": 1,
  "op": "water"
}
```

Không có `owner`, `sender`, `waterAmount` hay `newState` do client tự khai. Với bài toán này, một thao tác tưới chỉ có một nghĩa: đề nghị tăng nước ở luống thêm 1 và trừ bồn chung 1 nếu luật cho phép.

| Mã kết quả | Ý nghĩa | Có tăng `lastSeq`? | Có thêm nước? |
|---|---|---:|---:|
| `schema` | Body không đúng hợp đồng hẹp | Không | Không |
| `old-scene` | Sai epoch | Không | Không |
| `old-connection` | Phong bì thuộc kết nối cũ | Không | Không |
| `old-entity` | Không có thực thể hoặc sai đời | Không | Không |
| `old-lease` | Không phải controller/lease hiệu lực | Không | Không |
| `duplicate` | `seq <= lastSeq` | Không | Không |
| `gap` | `seq > lastSeq + 1` | Không | Không |
| `plot-full` | Đúng lệnh tiếp theo nhưng luống đã đủ 4 | Có | Không |
| `tank-empty` | Đúng lệnh tiếp theo nhưng bồn đã hết | Có | Không |
| `watered` | Đúng lệnh tiếp theo và đủ điều kiện | Có | Có, đúng 1 |

Quyết định “đã đủ nước nhưng vẫn tiêu thụ số thứ tự” rất quan trọng. Lệnh đã được xét dứt điểm trong luật chơi không tự sống lại khi bồn được bổ sung hoặc luống thay đổi về sau. Người chơi muốn thử lại phải tạo thao tác mới với số tiếp theo.

Ngược lại, `gap` không tiêu thụ số thứ tự: mô phỏng chưa có thao tác liền trước. Tầng client có thể giữ bản chờ và giải quyết thiếu số theo chính sách riêng. Bài không viết bộ truyền lại, timeout hay bộ đệm chờ lấp khoảng trống.

### 6.1. Sắp xếp không tự tạo “mạng xác định”

Trong cùng một tick, mô hình sắp theo ID ASCII của luống rồi theo `seq`. Vì ID bị giới hạn ở chữ ASCII đơn giản, nó dùng so sánh chuỗi trực tiếp, không phụ thuộc thứ tự theo locale.

Hai tập lệnh hợp lệ giống nhau, cùng rơi vào một tick, sẽ được xét theo một thứ tự đã biết. Tuy nhiên:

- Lệnh rơi vào hai tick khác nhau có thể gặp điều kiện khác nhau.
- Tranh chấp tài nguyên được ưu tiên theo ID trong ví dụ, không được chứng minh là công bằng.
- Thứ tự log giữa các bản ghi sai schema có thể không có ý nghĩa luật chơi.
- Không có bảo đảm tái hiện chéo engine, chéo kiến trúc CPU hoặc mô phỏng vật lý dấu phẩy động.

Nếu sản phẩm cần công bằng khi bồn chỉ còn một đơn vị, hãy chọn chính sách riêng như luân phiên ưu tiên theo tick. Đừng coi thứ tự ID dùng để kiểm thử là một thiết kế kinh tế hoàn chỉnh.

## 7. Ví dụ hoàn chỉnh: bàn giao luống cây tại ranh giới tick

Ban đầu bồn có 12 đơn vị. Hai luống `bed-a`, `bed-b` đều có nước 0. Tick 1 cấp quyền A cho `peer-a` và B cho `peer-b`, cùng hạn 20. Mỗi luống có lease 1.

| Tick xử lý | Sự kiện chính | Kết quả ở luống A | Nước A | Bồn |
|---:|---|---|---:|---:|
| 1 | Cấp controller cho hai luống | Owner Ada, controller A, lease 1 | 0 | 12 |
| 2 | A và B mỗi bên tưới luống mình một lần | Cả hai lệnh được áp dụng | 1 | 10 |
| 3 | A đã gửi seq 2; chính sách bàn giao A cho B | Bàn giao chốt trước; lệnh A bị `old-lease` | 1 | 10 |
| 4 | B gửi seq 1 hai lần cho A, lease mới | Một `watered`, một `duplicate` | 2 | 9 |

Ở tick 3, chủ sở hữu luống A vẫn là Ada. Không cần sửa dữ liệu người nhận thành quả chỉ để người khác giúp thao tác.

**Sản phẩm đầu ra:** một tệp CommonJS chạy độc lập ở mục 8, tự tạo dữ liệu đầu vào trên, thực thi các tick và in trace để đối chiếu bảng. Điểm nghiệm thu cuối là bồn 9, nước luống A bằng 2, owner vẫn Ada và controller là `peer-b`; thao tác mang lease cũ không được tăng nước, bản gửi trùng không được trừ bồn lần thứ hai. Ngoại lệ hết hạn đúng tick, kết nối lại và tạo lại cùng ID cũng được kiểm tra, không giả định mọi đề nghị đều thành công.

Sáu quyết định quan trọng và cái giá của chúng:

1. **Một writer chuẩn cho bồn và luống:** dễ giữ không âm và không tăng đôi, nhưng đường xác nhận có độ trễ; UI cần biểu diễn chờ.
2. **Hết hạn trước, chuyển trước, xử lý input sau:** rõ ranh giới quyền, nhưng một nút bấm sát lúc bàn giao có thể bị từ chối. UI phải giải thích chứ không tự phát lại dưới lease mới.
3. **So khớp kế hoạch trước khi áp dụng cả nhóm:** tránh nửa nhóm đã chuyển, nửa nhóm chưa; đổi lại một mục tiêu stale khiến cả batch phải lập lại.
4. **Copy và freeze dữ liệu qua ranh giới:** giảm lỗi do chia sẻ tham chiếu; đổi lại tốn thêm sao chép. Đo bằng workload thật trước khi tối ưu, không xóa ranh giới an toàn chỉ vì đoán tốn.
5. **Giới hạn hàng đợi 64:** có điểm từ chối rõ khi quá tải; tầng trên cần báo/chặn thao tác mới thay vì giả vờ mọi lệnh đã nhận.
6. **Giữ owner khi mất kết nối:** bảo toàn quan hệ luật chơi; việc người khác có được tiếp quản hay không thuộc chính sách riêng.

## 8. Chương trình chạy độc lập

Đây là **một tệp CommonJS**, không cần thư viện ngoài. Có thể lưu khối JavaScript sau thành `garden-authority.cjs` rồi chạy:

```sh
node garden-authority.cjs
```

Chương trình dùng `structuredClone` và `node:assert/strict`; yêu cầu Node.js 18 trở lên. Mã của bài đã được chạy bằng Node.js **24.24.0**. Nó tự chạy kịch bản và các assertion trước khi in kết quả. Số assertion không phải số tình huống độc lập hay bằng chứng hệ thống mạng thật đã an toàn.

Toàn bộ API trả ra từ `makeGarden` là API của bộ điều phối nội bộ trong test. Một adapter sản phẩm thật còn phải giới hạn kích thước trước giải mã, xác thực phiên và gắn phong bì kết nối từ tầng vận chuyển. Các bước đó không được giả lập thành “đã xong” trong mã này.

```js
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function check(value, message) { checks++; assert.ok(value, message); }
function equal(actual, expected, message) {
  checks++; assert.deepEqual(actual, expected, message);
}
const clone = value => structuredClone(value);
function freeze(value) {
  if (value && typeof value === "object") {
    for (const child of Object.values(value)) freeze(child);
    Object.freeze(value);
  }
  return value;
}
const integer = n => Number.isSafeInteger(n) && n >= 0;
const key = id => typeof id === "string" && /^[a-z][a-z0-9-]{0,23}$/.test(id);
function need(ok, message) { if (!ok) throw new Error(message); }

// All public methods below are local test-harness APIs, NOT network RPCs.
function makeGarden() {
  let tick = 0, epoch = 1, revision = 0, tank = 12;
  let queue = [], pending = null;
  const peers = new Map(), generations = new Map();
  const incarnations = new Map(), entities = new Map();
  const MAX_QUEUE = 64, MAX_ENTITIES = 16, MAX_PENDING = 16;
  const participants = new Set(["ada", "binh"]);
  const result = (ok, code, extra = {}) => ({ok, code, ...extra});
  function state() {
    return freeze({
      epoch, tick, revision, tank, authority: "garden-server",
      entities: [...entities.values()].sort((a,b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0)
        .map(clone)
    });
  }
  function active(peer, generation) {
    const p = peers.get(peer);
    return !!p && p.generation === generation;
  }
  function connected(peer) {
    const p = peers.get(peer);
    need(!!p, "peer not connected");
    return p;
  }
  function edit() { revision++; }
  function bumpLease(e) {
    need(e.lease < Number.MAX_SAFE_INTEGER, "lease exhausted");
    e.lease++;
    e.controller = null;
    e.connection = null;
    e.until = null;
    e.lastSeq = 0;
  }
  function ownerOK(owner) { return owner === null || participants.has(owner); }
  const director = {
    connect(peer) {
      need(key(peer) && !peers.has(peer), "invalid/duplicate connection");
      const generation = (generations.get(peer) || 0) + 1;
      need(Number.isSafeInteger(generation), "connection generation exhausted");
      generations.set(peer, generation);
      peers.set(peer, {generation});
      // Capture generation in the handle, not when the queued call executes.
      return Object.freeze({
        peer, generation,
        input(command) {
          if (!active(peer, generation)) return result(false, "old-connection");
          if (queue.length >= MAX_QUEUE) return result(false, "queue-full");
          // In a real adapter: bounded schema decoding precedes this point.
          const copy = clone(command);
          queue.push(freeze({peer, connection:generation, command:copy}));
          return result(true, "queued");
        }
      });
    },
    disconnect(peer, generation) {
      if (!active(peer, generation)) return result(false, "old-connection");
      peers.delete(peer);
      for (const e of entities.values()) {
        if (e.controller === peer && e.connection === generation) bumpLease(e);
      }
      // Pending transfers contain an exact connection generation and will fail.
      edit();
      return result(true, "disconnected");
    },
    spawn(id, owner) {
      need(key(id) && ownerOK(owner) && !entities.has(id), "bad spawn");
      need(entities.size < MAX_ENTITIES, "entity capacity");
      const incarnation = (incarnations.get(id) || 0) + 1;
      need(Number.isSafeInteger(incarnation), "incarnation exhausted");
      incarnations.set(id, incarnation);
      entities.set(id, {
        id, incarnation, owner, controller:null, connection:null,
        lease:0, until:null, lastSeq:0, water:0
      });
      edit();
    },
    despawn(id) {
      need(entities.has(id), "unknown entity");
      entities.delete(id); edit();
    },
    // Trusted game policy only. This is NOT a client ownership setter.
    plan(changes) {
      need(!pending, "one transfer batch at a time");
      need(Array.isArray(changes) && changes.length > 0 &&
        changes.length <= MAX_PENDING, "bad transfer batch");
      const seen = new Set();
      const staged = changes.map(c => {
        need(c && key(c.id) && !seen.has(c.id), "duplicate/bad target");
        seen.add(c.id);
        need(integer(c.incarnation) && integer(c.expectedLease), "bad identity");
        need(ownerOK(c.owner), "bad gameplay owner");
        need(c.controller === null || key(c.controller), "bad controller");
        need(c.controller === null ||
          (integer(c.connection) && integer(c.until)), "bad lease fields");
        // Snapshot all intended values; caller cannot rewrite them later.
        return clone(c);
      });
      pending = freeze({epoch, at:tick + 1, changes:staged});
      return clone(pending);
    },
    step() {
      need(tick < Number.MAX_SAFE_INTEGER - 1, "tick exhausted");
      tick++;
      // Boundary order: expire existing leases, validate whole transfer batch,
      // publish it once, then evaluate a finite batch of captured inputs.
      for (const e of entities.values()) {
        if (e.controller !== null && tick >= e.until) {
          bumpLease(e); edit();
        }
      }
      let transfer = result(true, "no-transfer");
      if (pending) {
        const p = pending; pending = null;
        const valid = p.epoch === epoch && p.at === tick &&
          p.changes.every(c => {
            const e = entities.get(c.id);
            return e && e.incarnation === c.incarnation &&
              e.lease === c.expectedLease &&
              e.lease < Number.MAX_SAFE_INTEGER &&
              (c.controller === null ||
                (c.until > tick && active(c.controller,c.connection)));
          });
        if (!valid) transfer = result(false, "stale-transfer");
        else {
          // No calls out to renderer, callbacks, transport or user code here.
          for (const c of p.changes) {
            const e = entities.get(c.id);
            bumpLease(e);
            e.owner = c.owner;
            if (c.controller !== null) {
              e.controller = c.controller; e.connection = c.connection;
              e.until = c.until;
            }
          }
          edit(); transfer = result(true, "transfer-committed");
        }
      }
      const batch = queue; queue = [];
      // ASCII IDs are constrained; simple comparisons avoid locale contracts.
      batch.sort((a,b) => {
        const x = a.command, y = b.command;
        const ax = x && typeof x.id === "string" ? x.id : "";
        const by = y && typeof y.id === "string" ? y.id : "";
        if (ax !== by) return ax < by ? -1 : 1;
        const as = x && integer(x.seq) ? x.seq : -1;
        const bs = y && integer(y.seq) ? y.seq : -1;
        return as - bs;
      });
      function schema(c) {
        return c && Object.getPrototypeOf(c) === Object.prototype &&
          Object.keys(c).sort().join(",") ===
          "epoch,id,incarnation,lease,op,seq" &&
          integer(c.epoch) && key(c.id) && integer(c.incarnation) &&
          integer(c.lease) && Number.isSafeInteger(c.seq) && c.seq > 0 &&
          c.op === "water";
      }
      const outcomes = [];
      for (const x of batch) {
        const c = x.command;
        let code;
        if (!schema(c)) code = "schema";
        else if (c.epoch !== epoch) code = "old-scene";
        else if (!active(x.peer,x.connection)) code = "old-connection";
        else {
          const e = entities.get(c.id);
          if (!e || e.incarnation !== c.incarnation) code = "old-entity";
          else if (e.controller !== x.peer || e.connection !== x.connection ||
            e.lease !== c.lease || tick >= e.until) code = "old-lease";
          else if (c.seq <= e.lastSeq) code = "duplicate";
          else if (c.seq !== e.lastSeq + 1) code = "gap";
          else {
            // A well-formed, authorized operation consumes its sequence even
            // if the resource precondition refuses the economic effect.
            e.lastSeq = c.seq;
            if (e.water >= 4) code = "plot-full";
            else if (tank === 0) code = "tank-empty";
            else { tank--; e.water++; code = "watered"; }
            edit();
          }
        }
        outcomes.push(code);
      }
      edit(); // Time is part of the authoritative snapshot, even with no input.
      return freeze({tick, transfer, outcomes, snapshot:state()});
    },
    resetScene() {
      need(epoch < Number.MAX_SAFE_INTEGER, "epoch exhausted");
      epoch++; tick = 0; tank = 12; pending = null;
      entities.clear();
      // Do not reset incarnation or connection generations. Queued messages
      // stay in this finite queue so the next step tests rejection explicitly.
      edit();
    },
    snapshot: state
  };
  return Object.freeze(director);
}
function entity(s,id) { return s.entities.find(e => e.id === id); }
function change(g,id,owner,handle,until) {
  const e = entity(g.snapshot(),id);
  return {
    id, incarnation:e.incarnation, expectedLease:e.lease, owner,
    controller:handle ? handle.peer : null,
    connection:handle ? handle.generation : null, until:handle ? until : null
  };
}
function input(g,id,seq) {
  const s = g.snapshot(), e = entity(s,id);
  return {epoch:s.epoch,id,incarnation:e.incarnation,lease:e.lease,seq,op:"water"};
}
function setup() {
  const g = makeGarden(), a = g.connect("peer-a"), b = g.connect("peer-b");
  g.spawn("bed-a","ada"); g.spawn("bed-b","binh");
  g.plan([change(g,"bed-a","ada",a,20), change(g,"bed-b","binh",b,20)]);
  equal(g.step().transfer.code,"transfer-committed");
  return {g,a,b};
}
const {g,a,b} = setup();
a.input(input(g,"bed-a",1)); b.input(input(g,"bed-b",1));
const at2 = g.step();
equal(at2.outcomes,["watered","watered"]);
const delayed = input(g,"bed-a",2);
a.input(delayed);
g.plan([change(g,"bed-a","ada",b,20)]);
const at3 = g.step();
equal(at3.transfer.code,"transfer-committed");
equal(at3.outcomes,["old-lease"]);
equal(entity(g.snapshot(),"bed-a").owner,"ada");
equal(entity(g.snapshot(),"bed-a").controller,"peer-b");
b.input(input(g,"bed-a",1)); b.input(input(g,"bed-a",1));
const at4 = g.step();
equal(at4.outcomes,["watered","duplicate"]);
equal(entity(g.snapshot(),"bed-a").water,2);
equal(g.snapshot().tank,9);

// A new connection may reuse the same readable ID, not its lifetime.
b.input(input(g,"bed-a",2));
equal(g.disconnect(b.peer,b.generation).code,"disconnected");
const b2 = g.connect("peer-b");
equal(b.input(input(g,"bed-a",2)).code,"old-connection");
g.plan([change(g,"bed-a","ada",b2,20)]);
const at5 = g.step();
equal(at5.outcomes,["old-connection"]);
b2.input(input(g,"bed-a",1));
equal(g.step().outcomes,["watered"]);
equal(entity(g.snapshot(),"bed-a").water,3);

// Whole transfer batch is refused when one target is stale; no partial owner.
const before = g.snapshot();
const valid = change(g,"bed-a","binh",a,20);
const invalid = change(g,"bed-b","ada",a,20); invalid.expectedLease--;
g.plan([valid,invalid]);
equal(g.step().transfer.code,"stale-transfer");
equal(entity(g.snapshot(),"bed-a").owner,entity(before,"bed-a").owner);
equal(entity(g.snapshot(),"bed-a").lease,entity(before,"bed-a").lease);

// Lease [start, until) expires before inputs at exactly until.
{
  const x = makeGarden(), h = x.connect("peer-a");
  x.spawn("bed-a","ada");
  x.plan([change(x,"bed-a","ada",h,3)]); x.step();
  h.input(input(x,"bed-a",1)); equal(x.step().outcomes,["watered"]);
  h.input(input(x,"bed-a",2)); equal(x.step().outcomes,["old-lease"]);
  equal(entity(x.snapshot(),"bed-a").controller,null);
}
// Reused entity label is a new incarnation.
{
  const {g:x,a:h} = setup();
  h.input(input(x,"bed-a",1));
  x.despawn("bed-a"); x.spawn("bed-a","ada");
  x.plan([change(x,"bed-a","ada",h,20)]);
  equal(x.step().outcomes,["old-entity"]);
}
// Schema/gap refusal does not spend a valid next operation.
{
  const {g:x,a:h} = setup();
  const c = input(x,"bed-a",1);
  h.input({...c,water:100});
  h.input({...c,seq:2});
  equal(x.step().outcomes,["schema","gap"]);
  equal(entity(x.snapshot(),"bed-a").lastSeq,0);
  h.input(c); h.input({...c,seq:2});
  equal(x.step().outcomes,["watered","watered"]);
}
// A resource refusal consumes seq but does not mutate water or tank.
{
  const x = makeGarden(), h = x.connect("peer-a");
  const ids = ["bed-a","bed-b","bed-c","bed-d"];
  for (const id of ids) x.spawn(id,"ada");
  x.plan(ids.map(id => change(x,id,"ada",h,20))); x.step();
  for (const id of ids.slice(0,3)) {
    for (let seq=1;seq<=4;seq++) h.input(input(x,id,seq));
  }
  h.input(input(x,"bed-d",1));
  const r=x.step();
  equal(r.outcomes.filter(c=>c==="watered").length,12);
  equal(r.outcomes.at(-1),"tank-empty");
  equal(entity(x.snapshot(),"bed-d").lastSeq,1);
  equal(entity(x.snapshot(),"bed-d").water,0);
  equal(x.snapshot().tank,0);
  h.input(input(x,"bed-d",1));
  equal(x.step().outcomes,["duplicate"]);
}
// Input is copied at enqueue; transfer plans are copied before publication.
{
  const {g:x,a:h,b:j} = setup();
  const c = input(x,"bed-a",1); h.input(c); c.id = "bed-b";
  equal(x.step().outcomes,["watered"]);
  const p = change(x,"bed-a","ada",j,20); x.plan([p]);
  p.owner = "binh"; p.controller = h.peer;
  x.step(); equal(entity(x.snapshot(),"bed-a").owner,"ada");
  equal(entity(x.snapshot(),"bed-a").controller,j.peer);
  check(Object.isFrozen(x.snapshot().entities[0]));
}
// Queue is bounded and never silently drops an accepted discrete operation.
{
  const {g:x,a:h} = setup();
  for (let n=1;n<=64;n++) equal(h.input(input(x,"bed-a",n)).code,"queued");
  equal(h.input(input(x,"bed-a",65)).code,"queue-full");
  const r=x.step();
  equal(r.outcomes.filter(c=>c==="watered").length,4);
  equal(entity(x.snapshot(),"bed-a").lastSeq,64);
  equal(x.snapshot().tank,8);
}
// Scene epoch also protects delayed work when labels are reused.
{
  const {g:x,a:h} = setup(); h.input(input(x,"bed-a",1));
  x.resetScene(); x.spawn("bed-a","ada");
  x.plan([change(x,"bed-a","ada",h,20)]);
  equal(x.step().outcomes,["old-scene"]);
}
// Two legal entities sharing tank: deterministic ID order, not callback order.
function run(order) {
  const {g:x,a:h,b:j} = setup();
  for (let n=1;n<=4;n++) {
    const commands = [
      () => h.input(input(x,"bed-a",n)),
      () => j.input(input(x,"bed-b",n))
    ];
    for (const k of order) commands[k]();
    x.step();
  }
  return x.snapshot();
}
equal(run([0,1]),run([1,0]));
// Repeated control transfers: old lease rejected, one new unit max per step.
for (let trial=0;trial<128;trial++) {
  const {g:x,a:h,b:j} = setup();
  let current=h, other=j;
  for (let round=0;round<10;round++) {
    const stale=input(x,"bed-a",1); current.input(stale);
    x.plan([change(x,"bed-a","ada",other,100)]);
    const r=x.step();
    equal(r.outcomes,["old-lease"]);
    equal(entity(r.snapshot,"bed-a").water,0);
    equal(entity(r.snapshot,"bed-a").owner,"ada");
    [current,other]=[other,current];
  }
}
console.log(JSON.stringify({
  checks,
  trace:[
    {tick:at2.tick, tank:at2.snapshot.tank,
      waterA:entity(at2.snapshot,"bed-a").water,
      owner:entity(at2.snapshot,"bed-a").owner,
      controller:entity(at2.snapshot,"bed-a").controller},
    {tick:at3.tick, transfer:at3.transfer.code, outcomes:at3.outcomes,
      owner:entity(at3.snapshot,"bed-a").owner,
      controller:entity(at3.snapshot,"bed-a").controller},
    {tick:at4.tick, outcomes:at4.outcomes,tank:at4.snapshot.tank,
      waterA:entity(at4.snapshot,"bed-a").water}
  ]
},null,2));

```

### 8.1. Kết quả đã chạy

```json
{
  "checks": 4079,
  "trace": [
    {
      "tick": 2,
      "tank": 10,
      "waterA": 1,
      "owner": "ada",
      "controller": "peer-a"
    },
    {
      "tick": 3,
      "transfer": "transfer-committed",
      "outcomes": ["old-lease"],
      "owner": "ada",
      "controller": "peer-b"
    },
    {
      "tick": 4,
      "outcomes": ["watered", "duplicate"],
      "tank": 9,
      "waterA": 2
    }
  ]
}
```

Dấu cách và cách xuống dòng của các mảng trong đầu ra thực tế có thể khác cách trình bày rút gọn ở trên; các giá trị là kết quả chạy thật. `checks = 4079` là số lần gọi hàm assertion `check/equal` trong chương trình, bao gồm assertion nằm trong helper `setup`. Không diễn giải nó thành 4.079 kịch bản độc lập.

### 8.2. Đọc mã theo ranh giới trách nhiệm

**`makeGarden`** đóng kín state chuẩn trong closure. Không nơi nào bên ngoài được giữ `Map` đang sống hoặc tham chiếu đối tượng luống đang sống. `snapshot()` tạo bản sao sâu rồi đóng băng để code giao diện không vô tình ghi vào mô phỏng.

**`connect`** tạo handle cho một đời kết nối. Handle không phải bằng chứng xác thực dùng qua mạng; đây là khả năng gọi trong bộ kiểm thử nội bộ. Phong bì được chụp vào thời điểm `input` được gọi, không lấy danh tính từ body và không tra lại đời mới để hợp thức hóa callback cũ.

**`plan`** chỉ đóng gói quyết định của chính sách đáng tin. Nó sao chép dữ liệu, nhưng chưa sửa owner/controller. Kết quả “đã lập kế hoạch” không được UI trình bày là “đã chuyển xong”.

**`step`** là nơi thực thi hợp đồng ranh giới. Nó hết hạn quyền cũ, so khớp cả batch, công bố quyền mới, rồi mới xử lý lệnh. Đoạn commit không gọi mã bên ngoài, nên không có callback quan sát state ở giữa hai mục tiêu của batch.

**`bumpLease`** không thay owner hay lượng nước. Nó đổi đời quyền, xóa controller và đưa `lastSeq` về 0. Nhờ vậy controller mới bắt đầu seq 1; controller cũ được cấp lại sau này vẫn phải dùng lease mới.

**`resetScene`** tăng epoch, xóa thực thể và kế hoạch đang chờ nhưng vẫn giữ thế hệ kết nối và bộ đếm đời thực thể. Nó cố ý giữ hàng đợi đã bị giới hạn để lần `step` kế tiếp chứng minh `old-scene` bị từ chối, không chỉ làm bài kiểm thử “đúng” nhờ xóa dấu vết.

### 8.3. Những gì bộ kiểm thử thực sự chứng minh

| Nhóm kiểm thử có trong mã | Bằng chứng được quan sát | Không nên suy diễn thành |
|---|---|---|
| Ca tick 2–4 | Chủ luống giữ nguyên; quyền điều khiển chuyển; thao tác cũ không tăng nước | Đồng bộ mạng thực tế đã chạy |
| Kết nối lại cùng peer | Handle cũ và phong bì cũ bị từ chối | Đã xác thực người dùng |
| Tạo lại cùng ID | Đời đối tượng cũ không áp sang đời mới | Đã lưu trạng thái qua khởi động lại máy |
| Batch có một mục tiêu stale | Mục tiêu hợp lệ còn lại không bị chuyển riêng | Giao dịch phân tán nhiều tiến trình |
| Đúng tick hết hạn | Lệnh bị từ chối theo khoảng nửa mở đã chọn | Đã đồng bộ đồng hồ thiết bị |
| Body dư trường hoặc thiếu seq | Không ghi nước và không tiêu thụ seq hợp lệ kế tiếp | Parser mạng đã chịu được mọi đầu vào |
| Bồn hết | Từ chối hiệu ứng nhưng tiêu thụ seq; gửi lại bị duplicate | Duplicate luôn có nghĩa lần đầu thành công |
| Đầu vào/kế hoạch bị sửa sau enqueue | Kết quả dựa trên bản đã chụp | Sao chép là miễn phí ở mọi workload |
| Hàng đợi 64 | Lệnh thứ 65 không được nhận; 64 lệnh đã nhận được xử lý hữu hạn | Có cơ chế chống quá tải hoàn chỉnh |
| Đảo thứ tự callback hợp lệ trong tick | Hai lần chạy cho snapshot bằng nhau | Mọi độ trễ mạng đều cho cùng kết quả |
| 128 lần thử, mỗi lần 10 bàn giao | Lệnh lease cũ không thêm nước; owner không đổi qua các vòng | Đã chứng minh hình thức cho mọi trạng thái |

Assertion được lặp lại có ích để tìm lỗi state bị giữ quên giữa các lượt, nhưng không thay cho một tập ca biên đa dạng. Chương trình cố tình thêm cả ca tài nguyên, vòng đời, batch, hàng đợi và thứ tự chứ không chỉ chạy một đường thành công nhiều lần.

## 9. Từ mô hình đến engine: giữ nghĩa, không chép tên API

Các liên hệ dưới đây giúp đọc tài liệu engine đúng miền nghĩa. Chúng **không phải mã tích hợp đã chạy trong editor**. Trước khi dùng vào dự án, chốt phiên bản engine/package, chế độ topology và đường gửi RPC đang dùng.

### 9.1. Godot 4.5

Godot cho phép đặt multiplayer authority theo node. Tài liệu `Node.set_multiplayer_authority` lưu ý việc đổi authority không tự được sao chép cho các peer khác; ứng dụng phải chịu trách nhiệm truyền thay đổi. Việc đặt đệ quy còn có phạm vi với các node hiện có, không tự bảo đảm mọi node được thêm về sau kế thừa lựa chọn đó. Đây là lý do kế hoạch cấp quyền, vòng đời thực thể và sự kiện tạo con phải được thiết kế cùng nhau, không chỉ gọi một setter. Xem [API Node 4.5](https://docs.godotengine.org/en/4.5/classes/class_node.html#class-node-method-set-multiplayer-authority).

`MultiplayerAPI.get_remote_sender_id()` lấy sender của RPC đang thực thi và trả 0 khi không có ngữ cảnh tương ứng. Tài liệu cảnh báo ngữ cảnh có thể mất khi trì hoãn như qua `await`. Khi đưa yêu cầu vào hàng đợi riêng, hãy chụp định danh từ callback hợp lệ trước khi rời ngữ cảnh, rồi gắn với vòng đời kết nối mà hệ thống của bạn quản lý. Không đọc lại sender ở một hàm chạy muộn rồi coi đó là danh tính ban đầu. Xem [MultiplayerAPI 4.5](https://docs.godotengine.org/en/4.5/classes/class_multiplayerapi.html#class-multiplayerapi-method-get-remote-sender-id).

Chế độ RPC như authority hoặc any-peer quyết định đường gọi ở tầng engine, không tự kiểm tra “bồn còn đủ nước”, “đúng lease trò chơi” hay “người này được đổi chủ luống”. Dùng [hướng dẫn high-level multiplayer 4.5](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html) để nắm ngữ nghĩa route, sau đó giữ các kiểm tra luật trong một đường mô phỏng có thể test riêng.

### 9.2. Unity Netcode for GameObjects

Unity có khái niệm network object và ownership ở tầng package. Trong mô hình client-server, ownership của object và việc nguồn nào được quyết định trạng thái không nên được đánh đồng với owner theo luật chơi. Chuyển ownership kỹ thuật có thể ảnh hưởng cách gửi/nhận theo cấu hình; nó không tự chuyển mọi quan hệ nghiệp vụ của khu vườn.

Tài liệu chính thức được dùng ở đây là bản lưu trữ **Netcode for GameObjects 2.3.2**, không phải lời khẳng định về phiên bản mới nhất. Trang phân biệt mô hình client-server và distributed authority, đồng thời mô tả network identity và ownership của `NetworkObject`. Xem [NetworkObject 2.3.2](https://mp-docs.dl.it.unity3d.com/netcode/2.3.2/basics/networkobject/). Khi làm dự án thật, đối chiếu đúng package đang cài trước khi chọn API hoặc giả định về quyền ghi.

Cách ánh xạ có chủ đích: giữ một `GameplayOwnerId` riêng trong model; để adapter engine ánh xạ quyền gửi/nhận; giữ xác nhận lượng nước trong nguồn chuẩn đã chọn. Không để việc một object “is owner” ở client vô tình mở cả hàm thay owner theo luật chơi.

### 9.3. Unreal Engine 5.6

Unreal mô tả Actor owner và owning connection để xác định các hành vi như RPC, relevancy và điều kiện replication. Đây là quan hệ kỹ thuật cần hiểu, không đồng nghĩa với “người này sở hữu phần thưởng của luống cây”. Tách nhãn gameplay khỏi actor ownership nếu hai vòng đời khác nhau. Xem [Actor Owner and Owning Connection, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-owner-and-owning-connection-in-unreal-engine?application_version=5.6).

Actor role cũng là một chiều khác với ownership. Tài liệu role lưu ý một actor không replicate tồn tại cục bộ ở client có thể có vai trò authority trong ngữ cảnh của nó. Vì vậy một kiểm tra authority không tự chứng minh có quyền quyết định mọi bản ghi chung của phiên chơi. Trước tiên xác định actor nào, thế giới nào, có replicate không và nguồn state mà luật đang sử dụng. Xem [Actor Role and Remote Role, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-role-and-remote-role-in-unreal-engine?application_version=5.6).

### 9.4. Một adapter tốt cần giữ những gì?

1. Danh tính phiên đã được xác thực và ánh xạ từ transport, không lấy người gửi từ body.
2. Dấu vòng đời kết nối gắn với callback lúc tiếp nhận.
3. Schema, giới hạn kích thước và định mức xử lý trước khi vào mô phỏng.
4. Lệnh có nghĩa nghiệp vụ, không cho client gửi trạng thái chuẩn tùy ý.
5. Kết quả phân biệt `queued`, `committed`, `rejected` và nguyên nhân.
6. Cách công bố bản chụp hoặc thay đổi với phiên bản để client không lùi trạng thái.
7. Quy tắc tạo/xóa object, đăng ký callback và hủy callback theo cùng vòng đời.
8. Bộ test model không phụ thuộc editor, cộng test tích hợp engine riêng.

Đây là danh sách thiết kế cần bổ sung, **không phải danh sách đã được chương trình mẫu triển khai đầy đủ**.

## 10. Giao diện, bản sao và khả năng giải thích

### 10.1. Hiện quyền theo hai nhãn thay vì một

Trên luống A có thể hiện:

- “Chủ luống: Ada”
- “Đang điều khiển: Bình”
- “Đề nghị tưới: đang chờ xác nhận”

Khi lệnh bị `old-lease`, bỏ trạng thái chờ của chính lệnh đó và hiển thị thông tin quyền đã thay đổi. Không chuyển lệnh cũ sang lease mới rồi gửi lại tự động: đó sẽ là một hành động mới, chưa chắc còn là ý định hiện tại của người chơi.

Có thể phát hiệu ứng nhấn nút cục bộ ngay. Nếu có dự đoán nước trên giao diện, phải phân biệt nước dự đoán với số chuẩn và có đường hòa giải khi bị từ chối. Mẫu bài này chỉ giữ số chuẩn, không triển khai dự đoán hoặc rollback hiển thị.

### 10.2. Nhận bản chụp muộn

Một replica cần phân biệt phiên/cảnh trước khi so phiên bản. Trong cùng một luồng bản chụp của cùng epoch, chỉ nhận revision mới hơn revision đã áp dụng. Bản chụp epoch cũ không được thay thế cảnh mới. Khi bắt đầu phiên hoàn toàn mới, bộ nhận cần một định danh phiên riêng, không chỉ số epoch khởi tạo lại từ 1.

Đó là hợp đồng phía nhận nên thiết kế thêm; mã trên chỉ tạo snapshot, không xây receiver truyền qua mạng. Không dùng `tick` đơn lẻ làm thứ tự toàn cục vì tick quay về 0 sau `resetScene`; revision của mô hình này vẫn tăng.

Nếu một gói acknowledgement bị mất, việc nhận `duplicate` khi gửi lại không cho biết lần đầu `watered` hay `plot-full`. UI có thể đọc lại snapshot đã xác nhận; nếu cần trả đúng kết quả cũ theo từng lệnh, sản phẩm phải giữ một bộ nhớ kết quả có giới hạn và chính sách hết hạn. Mẫu không tuyên bố “exactly-once bền vững”.

### 10.3. Log đủ nghĩa, không ghi quá mức

Một dòng log chẩn đoán nên có: epoch, tick xử lý, entity/đời, peer/đời kết nối, lease trong lệnh, lease hiện tại, seq và mã kết quả. Ghi reason bằng mã ổn định để đếm được.

Không đưa dữ liệu định danh cá nhân hay thông tin phiên nhạy cảm vào log chỉ vì dễ debug. Ví dụ sử dụng tên giả và bộ đếm không bí mật. Trong sản phẩm thật, định danh log và thời gian lưu cần theo chính sách dữ liệu của sản phẩm.

Một bộ đếm `old-lease` tăng quanh các đợt bàn giao có thể phản ánh độ trễ bình thường. Đừng kết luận lỗi nghiêm trọng từ một mã từ chối đơn lẻ. Hãy đối chiếu tick cấp quyền, tick nhận và vòng đời connection.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Hệ quả nếu bỏ qua | Cách sửa hoặc kiểm tra |
|---|---|---|---|
| Nhờ bạn tưới mà nhãn chủ luống đổi luôn | Gộp gameplay owner với controller | Quan hệ nhận thành quả bị đổi sai dù chỉ định nhờ thao tác | Tách trường; test bàn giao giữ nguyên owner |
| Luống tăng nước sau khi quyền đã chuyển | Xét lệnh trước ranh giới chuyển hoặc không kiểm lease | Input thuộc quyền cũ làm sai nước và bồn của quyền mới | Chốt thứ tự tick; test lệnh đã xếp hàng trước chuyển |
| Người kết nối lại nhận hiệu ứng từ phiên trước | Chỉ so peer ID, bỏ generation | Phiên mới bị áp dụng ý định không còn thuộc đời kết nối hiện tại | Chụp generation ở ingress; test callback disconnect cũ |
| Tạo lại luống thì lệnh cũ vẫn tưới được | Chỉ so entity ID | Thực thể mới nhận hiệu ứng dành cho thực thể đã bị xóa | So incarnation; đừng reset bộ đếm đời khi tái dùng tên |
| Scene mới nhận thao tác cũ | Không gắn epoch hoặc reset dấu sai chỗ | Trạng thái cảnh mới bị thay đổi bởi ý định của cảnh trước | Test queue còn chờ qua reset cảnh |
| Một batch chuyển hai luống chỉ chuyển được một | Vừa kiểm vừa sửa từng mục tiêu | Nhóm đối tượng rơi vào trạng thái quyền nửa cũ nửa mới | Validate tất cả trước commit không callback |
| Hết hạn cùng tick bàn giao cho kết quả lúc được lúc không | Thứ tự hết hạn/chuyển không được quy định | Cùng một đầu vào có thể nhận hai kết quả quyền khác nhau | Chọn thứ tự cố định; test đúng mốc, không chỉ trước/sau |
| Bồn bị trừ hai lần khi nhấn/gửi lại | Không có định danh thao tác trong lease | Tài nguyên chung bị tiêu thụ lặp cho một thao tác | Seq liền kề, duplicate không áp hiệu ứng |
| Lệnh bị từ chối lúc đầy nhưng sống lại về sau | Không chốt kết quả từ chối theo luật | Ý định đã có kết quả lại gây hiệu ứng không được người chơi yêu cầu mới | Tiêu thụ seq hợp lệ đã xét; yêu cầu thao tác mới |
| Seq bị kẹt sau chuyển | Mang lastSeq từ lease cũ sang | Controller mới không gửi được thao tác đầu tiên đúng hợp đồng | Reset lastSeq trong đường bump lease; lease mới bắt đầu 1 |
| Không hiểu tại sao thiếu seq | Tự bỏ lệnh khi hàng đợi đầy | UI tưởng lệnh đang chờ nhưng mô phỏng chưa hề nhận nó | Trả queue-full rõ; phía gửi chỉ coi queued là được nhận |
| UI tự đổi model chuẩn | Snapshot giữ tham chiếu sống | Lớp trình bày trở thành đường ghi chuẩn ngoài kiểm tra | Copy, freeze hoặc ranh giới dữ liệu bất biến tương đương |
| Engine báo owner đúng nhưng luật tưới sai | Dùng flag engine thay kiểm tra nghiệp vụ | Route RPC hợp lệ nhưng lượng nước hoặc quan hệ gameplay vẫn sai | Test policy/lease/tài nguyên riêng với route RPC |
| Tối ưu xong lại có ghi kép | Client prediction dùng chung kho state chuẩn | Dự đoán cục bộ cộng hiệu ứng cùng lúc với nguồn chuẩn | Tách state trình bày/dự đoán/đã xác nhận; có đường hòa giải |

Nếu sửa lỗi cần nới một điều kiện, trước hết hỏi: “điều kiện này đang bảo vệ vòng đời nào?”. Chẳng hạn bỏ `expectedLease` có thể làm một ca bàn giao thành công, nhưng cũng làm mất khả năng từ chối kế hoạch đã cũ. Sửa chính sách lập lại kế hoạch thường đúng hơn sửa bằng cách bỏ so khớp.

## Bài thực hành

Mỗi bài bắt đầu từ trạng thái được ghi riêng, không dùng trạng thái còn dư từ bài trước. Các bài đòi hỏi dự đoán và giải thích chứ không chỉ chạy chương trình thấy không báo lỗi. Ký hiệu controller A/B chỉ `peer-a`/`peer-b`; owner Ada/Bình là quan hệ gameplay.

### Bài 1. Lập bảng quyền cho vườn hợp tác

**Đề:** Ada sở hữu luống A, Bình đang được cấp quyền tưới đến tick 20. Cả hai đều nhìn thấy luống. Máy chủ giữ bồn nước chuẩn. Với sáu việc dưới đây, chỉ ra bên đề nghị, bên chốt và trường có thay đổi:

1. Bình bấm tưới.
2. Ada di chuột chọn luống.
3. Máy chủ chấp nhận một đơn vị tưới.
4. Bình mất kết nối.
5. Chính sách cho Ada nhận lại quyền điều khiển.
6. Chính sách thật sự chuyển quyền sở hữu gameplay từ Ada sang Bình.

**Đầu ra:** bảng sáu dòng và hai bất biến phải giữ. Không dùng “owner được làm hết” làm lời giải.

<details>
<summary>Lời giải và cách đối chiếu</summary>

| Việc | Đề nghị/nguồn sự kiện | Bên chốt | Thay đổi |
|---|---|---|---|
| Bấm tưới | Input của kết nối Bình đang có lease | Máy chủ sau kiểm tra | Enqueue trước; chỉ khi hợp lệ mới nước/bồn/lastSeq đổi |
| Di chuột chọn | Thiết bị Ada | UI cục bộ | Viền chọn cục bộ, không đổi owner/controller/nước |
| Chấp nhận tưới | Bộ mô phỏng | Máy chủ | Nước luống +1, bồn −1, lastSeq tăng |
| Mất kết nối | Adapter kết nối | Bộ điều phối tin cậy | Thu hồi controller đúng đời kết nối, tăng lease; owner/nước giữ nguyên |
| Ada nhận lại điều khiển | Chính sách nội bộ | Máy chủ tại tick chốt | Controller, connection, lease, until, lastSeq; owner có thể giữ Ada |
| Đổi chủ gameplay | Chính sách đã được phê duyệt | Máy chủ qua kế hoạch | Owner đổi thành Bình; controller chỉ đổi nếu kế hoạch yêu cầu |

Bất biến 1: chỉ đường mô phỏng chuẩn được ghi lượng nước/bồn. Bất biến 2: chuyển controller không mặc nhiên đổi gameplay owner. “Cả hai nhìn thấy” chỉ là quyền quan sát, không phải quyền thao tác.

</details>

### Bài 2. Chọn đúng tick hết hạn

**Đề:** vườn mới có bồn 12, luống A nước 0. Tick 1 chốt grant đầu tiên cho A, lease 1, `until = 4`. Trước tick 2 gửi seq 1; trước tick 3 gửi seq 2; trước tick 4 gửi seq 3. Không có bàn giao hay mất kết nối.

**Đầu ra:** với mỗi tick 2, 3, 4, ghi mã kết quả, nước luống, bồn, lease, controller và lastSeq. Vì sao chỉ nói “gửi trước tick 4” chưa đủ để cứu lệnh thứ ba?

<details>
<summary>Lời giải và vết trạng thái</summary>

| Tick | Kết quả | Nước | Bồn | Lease | Controller | LastSeq |
|---:|---|---:|---:|---:|---|---:|
| 2 | watered | 1 | 11 | 1 | A | 1 |
| 3 | watered | 2 | 10 | 1 | A | 2 |
| 4 | old-lease | 2 | 10 | 2 | null | 0 |

Đầu tick 4, lease cũ hết hiệu lực trước khi xét input. `bumpLease` tăng lease lên 2 và xóa controller/lastSeq. Lệnh seq 3 vẫn mang lease 1 nên bị từ chối. Hạn áp theo tick xử lý chuẩn trong khoảng [1,4), không theo đồng hồ hoặc thời điểm bấm trên client.

Nếu muốn hỗ trợ một khoảng ân hạn, phải định nghĩa thành chính sách khác và kiểm thử riêng. Không âm thầm thêm ngoại lệ trong một nhánh code vì một lệnh đến sát mốc.

</details>

### Bài 3. Cùng tên peer và luống, khác vòng đời

**Đề:** dùng vườn của `setup()` ngay sau tick 1, cả hai luống nước 0. Lưu body seq 1 của luống A rồi xếp nó vào hàng đợi bằng handle A cũ. Tiếp theo:

1. Ngắt đúng kết nối A cũ, rồi kết nối lại cùng tên `peer-a`.
2. Xóa `bed-a`, tạo lại cùng ID và owner Ada.
3. Lập kế hoạch grant luống mới cho handle A mới, hạn 20; chạy tick 2.
4. Dùng handle A mới gửi body cũ đã lưu; chạy tick 3.
5. Dùng handle A mới gửi body mới từ snapshot với seq 1; chạy tick 4.

**Đầu ra:** ba mã kết quả xử lý ở tick 2, 3, 4; nước cuối; và lý do một bộ đếm vòng đời không thay được bộ đếm còn lại. Theo đúng thứ tự kiểm tra của mã mẫu.

<details>
<summary>Lời giải và thứ tự từ chối</summary>

- Tick 2: `old-connection`. Phong bì trong hàng đợi vẫn là thế hệ kết nối A cũ. Điều kiện này được xét trước đời thực thể. Grant cho luống mới có thể chốt thành công nhưng không làm phong bì cũ trở thành mới.
- Tick 3: `old-entity`. Lần này phong bì từ handle A mới hợp lệ, nhưng body cũ trỏ đến incarnation của luống đã xóa.
- Tick 4: `watered`. Body mới khớp epoch, incarnation mới, lease mới; seq 1 là thao tác đầu tiên của grant hiện tại.

Nước cuối ở luống A là 1, bồn là 11. Owner vẫn Ada. Đời kết nối ngăn callback cũ đi qua một kết nối mới; incarnation ngăn body cũ trỏ vào thực thể mới. Chỉ tăng lease không mô tả rõ cả hai vòng đời, và không được dùng để hợp thức hóa nhầm phong bì đã cũ.

</details>

### Bài 4. Bàn giao một nhóm và kế hoạch stale

**Đề:** vườn `setup()` sau tick 1: A thuộc Ada/controller A/lease 1, B thuộc Bình/controller B/lease 1, cả hai hạn 20. Lập một batch hai mục tiêu:

- A đổi owner thành Bình, controller B, `expectedLease = 1`.
- B đổi owner thành Ada, controller A, nhưng nhầm `expectedLease = 0`.

Chạy tick 2. Sau đó đọc lại trạng thái, lập batch cùng ý định với expectedLease chính xác và chạy tick 3. Không có input hay sự kiện khác.

**Đầu ra:** trạng thái owner/controller/lease của hai luống sau mỗi tick; phân biệt “không áp một phần batch” với “không có bất kỳ thay đổi thời gian nào”.

<details>
<summary>Lời giải và giao dịch có phạm vi</summary>

Tick 2 trả `stale-transfer`. A vẫn owner Ada/controller A/lease 1; B vẫn owner Bình/controller B/lease 1. Mục tiêu A đúng không được commit riêng. Tick và revision vẫn tiến; đó không phải thay đổi owner/lease của batch.

Kế hoạch lập lại dùng trạng thái thật: cả hai expectedLease là 1. Tick 3 trả `transfer-committed`. A thành owner Bình/controller B/lease 2; B thành owner Ada/controller A/lease 2. LastSeq của hai grant đều về 0.

Nếu ở tick 2 có một lease độc lập vừa hết hạn, việc hết hạn vẫn diễn ra trước kiểm tra batch và không được hoàn tác. Trong đề này hạn là 20 nên không có yếu tố đó. “Nguyên tử batch” chỉ nói các thay đổi dự kiến của batch không bị chia nửa.

</details>

### Bài 5. Seq thiếu, thứ tự đến đảo và luống đầy

**Đề:** vườn mới chỉ có luống A và controller A, grant tick 1, lease 1, hạn 20; nước 0, bồn 12.

1. Chỉ gửi seq 2 rồi chạy tick 2.
2. Gửi các seq 5, 4, 3, 2, 1 theo đúng thứ tự gọi này rồi chạy tick 3.
3. Gửi lại seq 5 rồi chạy tick 4.

**Đầu ra:** dãy kết quả mỗi tick, nước/bồn/lastSeq cuối; giải thích vì sao seq 5 tiêu thụ thứ tự dù không tăng nước. Nếu thêm `water: 100` vào body của seq 6 thì sao?

<details>
<summary>Lời giải và phân biệt từ chối schema với từ chối luật</summary>

- Tick 2: `["gap"]`; nước 0, bồn 12, lastSeq 0.
- Tick 3: batch được sắp theo seq thành 1,2,3,4,5. Kết quả là bốn `watered` rồi một `plot-full`. Nước 4, bồn 8, lastSeq 5.
- Tick 4: `["duplicate"]`; nước 4, bồn 8, lastSeq 5.

Seq 5 là thao tác hợp lệ tiếp theo, đúng quyền nhưng luật từ chối vì luống đầy. Nó đã có kết quả dứt điểm, nên được tiêu thụ để không sống lại về sau.

Body seq 6 có thêm `water: 100` bị `schema` vì tập khóa không đúng; lastSeq vẫn 5. Một body seq 6 đúng schema có thể được xét sau đó và nhận `plot-full`, lúc đó lastSeq lên 6. Số nước chuẩn không bao giờ lấy từ trường tự thêm.

</details>

### Bài 6. Hết bồn, duplicate và thông báo trên UI

**Đề:** vườn mới có bốn luống A/B/C/D, mỗi luống nước 0, đều do controller A điều khiển, grant tick 1, lease 1, hạn 20. Bồn có 12. Trước tick 2, gửi seq 1–4 cho từng luống A/B/C và seq 1 cho D. Xử lý theo quy tắc ID của bài. Giao diện D mất thông báo kết quả tick 2, nên gửi lại đúng body seq 1 trước tick 3.

**Đầu ra:** kết quả của lệnh D ở hai tick, nước D, bồn, lastSeq của D và một câu UI đúng nghĩa. Vì sao `duplicate` không đủ để UI hiện “đã tưới thành công”?

<details>
<summary>Lời giải và phương án phản hồi</summary>

A/B/C nhận tổng cộng 12 đơn vị theo 12 lệnh `watered`. Đến D, bồn bằng 0 nên lệnh D seq 1 nhận `tank-empty`. Nó đúng quyền và đúng thứ tự nên lastSeq của D trở thành 1, dù nước D vẫn 0.

Tick 3 gửi lại cùng seq 1 nhận `duplicate`. Bồn vẫn 0, nước D vẫn 0, lastSeq vẫn 1. Duplicate chỉ cho biết seq không vượt quá lastSeq trong lease hiện tại; với hợp đồng xử lý liền kề của mẫu, thao tác đó đã được xét, nhưng không khẳng định hiệu ứng lần trước là thành công.

Một câu UI phù hợp sau khi đọc snapshot xác nhận là: “Bồn đã hết nước; luống D chưa được tưới.” Nếu cần phân biệt chính xác từng kết quả cũ khi mất ack, bổ sung cache kết quả có giới hạn ở nguồn chuẩn và hợp đồng tra cứu. Không tự cộng nước vì thấy duplicate, và không biến thao tác cũ thành một thao tác mới chỉ để đổi mã kết quả.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn rồi đối chiếu:

1. Hai client cùng giữ snapshot có trở thành hai writer chuẩn không?
2. Tại sao `owner = ada` không tự cho handle A quyền tưới?
3. Lease mới cấp lại cho cùng peer có dùng lại seq cũ được không?
4. Một bản chụp cho thấy controller B có chứng minh client B đã nhận bản chụp đó không?
5. Vì sao kiểm tra batch xong không được gọi callback bên ngoài trước khi sửa xong?
6. Nếu queue trả `queue-full`, có được xem lệnh đó là đang chờ thực thi không?
7. Một `HasAuthority`/flag tương đương trong engine có thay được điều kiện bồn còn nước không?
8. Bộ thử 128 × 10 lượt có phải chứng minh hệ thống đúng với mọi độ trễ mạng không?

<details>
<summary>Đáp án ngắn</summary>

1. Không. Bản sao là dữ liệu đọc; quyền ghi chuẩn do kiến trúc quyết định.
2. Owner gameplay không phải controller; còn phải khớp kết nối, thế hệ, lease, đời đối tượng và điều kiện luật.
3. Grant mới bắt đầu seq 1 theo mô hình này, nhưng lease mới khác. Không trộn seq giữa hai lease.
4. Không. State máy chủ đã chốt không đồng nghĩa delivery đã hoàn tất.
5. Callback có thể tái nhập hoặc quan sát trạng thái nửa chừng; vùng commit phải có phạm vi kín.
6. Không. Nó chưa được nhận. Tầng trên cần phản hồi và chính sách thử lại có giới hạn.
7. Không. Vai trò engine không tự kiểm tra toàn bộ luật nghiệp vụ.
8. Không. Đó là kiểm thử hữu hạn của mô hình một tiến trình với thứ tự đã định nghĩa, không phải mạng thật hay chứng minh hình thức.

</details>

## Checklist nghiệm thu

- [ ] Đã viết rõ gameplay owner khác gì với controller và authority của từng trường.
- [ ] Chỉ có một đường ghi chuẩn cho tài nguyên chung, hoặc một giao thức phân quyền ghi được mô tả rõ.
- [ ] Danh tính kết nối đến từ adapter đáng tin; body không tự nhận là người khác.
- [ ] Quyền yêu cầu bàn giao được kiểm tra bởi policy, không chỉ bởi setter engine.
- [ ] ID đối tượng, đời đối tượng, phiên/cảnh và đời kết nối có phạm vi xác định.
- [ ] Hợp đồng lease ghi rõ mốc [bắt đầu, kết thúc), đơn vị thời gian và thứ tự trong tick.
- [ ] Lệnh đang chờ khi bàn giao có cách xử lý công bố được và test được.
- [ ] Nhóm thay đổi được validate đầy đủ trước commit, không gọi callback giữa chừng.
- [ ] Duplicate, gap, schema sai và từ chối luật được phân biệt rõ.
- [ ] UI không biến queued thành success và không biến duplicate thành hiệu ứng thành công.
- [ ] Hàng đợi, payload, thực thể và bộ nhớ kết quả có giới hạn phù hợp sản phẩm.
- [ ] Đã test đúng tick hết hạn, kết nối lại, tạo lại cùng ID và đổi cảnh.
- [ ] Đã định nghĩa receiver xử lý snapshot muộn/cũ và phạm vi revision.
- [ ] Có test model, test adapter/transport và test tích hợp engine tách biệt.
- [ ] Có kế hoạch cho rollover/giới hạn bộ đếm và phục hồi phiên; không giả định số tăng mãi.
- [ ] Không tuyên bố đã có xác thực, mã hóa, persistence hay migration nếu chưa triển khai và kiểm thử.

### Phạm vi dừng của ví dụ

Bài đã chạy mô hình tưới cây thuần bộ nhớ, kiểm tra ranh giới quyền và các bất biến đã ghi. Nó chưa triển khai socket, mã hóa, xác thực, persistence, khôi phục sau crash, đồng thuận, chuyển host/authority, đồng bộ đồng hồ, prediction/reconciliation thực tế, điều phối tài nguyên công bằng, render hay editor engine. Không dùng kết quả mô hình để tuyên bố các phần ấy đã được kiểm chứng.

Trong một tính năng nhỏ, tách đúng ba câu hỏi thường tiết kiệm nhiều giờ debug: **Ai sở hữu theo luật? Ai được đề nghị lúc này? Ai chốt trạng thái?** Khi câu trả lời khác nhau, dữ liệu và vòng đời cũng phải tách theo.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để đối chiếu ngữ nghĩa engine; mô hình vườn và mã kiểm thử trong bài là ví dụ độc lập. Không xem các phiên bản ghim dưới đây là khẳng định “mới nhất”.

1. [Godot 4.5 — Node, set_multiplayer_authority](https://docs.godotengine.org/en/4.5/classes/class_node.html#class-node-method-set-multiplayer-authority): phạm vi authority, trách nhiệm truyền thay đổi, phân biệt với scene owner.
2. [Godot 4.5 — MultiplayerAPI, get_remote_sender_id](https://docs.godotengine.org/en/4.5/classes/class_multiplayerapi.html#class-multiplayerapi-method-get-remote-sender-id): ngữ cảnh sender RPC, giá trị ngoài ngữ cảnh và lưu ý khi trì hoãn.
3. [Godot 4.5 — High-level multiplayer](https://docs.godotengine.org/en/4.5/tutorials/networking/high_level_multiplayer.html): authority và cấu hình RPC ở tầng engine.
4. [Unity NGO 2.3.2 — NetworkObject, bản tài liệu lưu trữ](https://mp-docs.dl.it.unity3d.com/netcode/2.3.2/basics/networkobject/): network identity, ownership và ngữ cảnh client-server/distributed authority của bản package này.
5. [Unreal Engine 5.6 — Actor Owner and Owning Connection](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-owner-and-owning-connection-in-unreal-engine?application_version=5.6): quan hệ owner/connection với replication và RPC.
6. [Unreal Engine 5.6 — Actor Role and Remote Role](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-role-and-remote-role-in-unreal-engine?application_version=5.6): vai trò actor và sự khác nhau với ownership.
