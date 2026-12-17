# Khôi phục trạng thái nhân vật, thế giới và vật phẩm

> **Trọng tâm bài học:** Khôi phục nhân vật, thế giới và vật phẩm thành cùng một thế hệ trạng thái có ID, quan hệ sở hữu và checkpoint nhất quán trước khi cho gameplay sử dụng. **Nguyên tắc cốt lõi:** Dựng và kiểm tra trong vùng tạm, chỉ công bố trọn bộ khi yêu cầu còn hiện hành; bản C có chìa hợp lệ phải được phân biệt với nhánh quay về lối vào dự phòng được cho phép rõ ràng.

## Mục tiêu học tập

- Phân biệt dữ liệu được lưu, đối tượng runtime cần dựng lại và thông tin suy ra từ dữ liệu.
- Dùng ID ổn định để nối nhân vật, túi đồ, vật phẩm, cửa và container mà không phụ thuộc thứ tự mảng.
- Tách khôi phục thành đọc/kiểm tra, dựng tạm, nối quan hệ, kiểm tra toàn cục và công bố.
- Chỉ ra vì sao kiểm tra từng đối tượng riêng lẻ chưa đủ bảo đảm checkpoint tiếp tục được.
- Giữ nguyên thế giới đang chạy nếu dữ liệu hoặc giai đoạn dựng tạm thất bại.
- Vô hiệu hóa kết quả tải cũ và ngăn phím còn giữ phát sinh tương tác ngay sau khi tải.

Một bản lưu đọc được chưa chắc tạo ra một ván chơi tiếp tục được. Robot có thể đứng đúng checkpoint nhưng thiếu chìa khóa; túi đồ có thể hiển thị bình tưới trong khi thế giới cũng sinh một bản sao; cửa có thể mở trên hình ảnh nhưng collider vẫn chặn. Khôi phục đúng là tái lập **một trạng thái có quan hệ nhất quán**, rồi mới cho vòng lặp trò chơi sử dụng trạng thái đó.

Trong bài này, ta xây một bộ khôi phục cho trò chơi nhà kính không có bạo lực. Ví dụ chạy bằng JavaScript trong bộ nhớ, không phụ thuộc engine. Nó minh họa việc dựng đối tượng theo thứ tự phụ thuộc, nối lại tham chiếu bằng ID, kiểm tra checkpoint và công bố toàn bộ trạng thái ở một ranh giới rõ ràng. Nó không đọc tài khoản thật, không ghi ổ đĩa và không chứng minh khả năng chịu mất điện của một hệ thống lưu.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Người học nên biết biến, mảng, đối tượng, hàm, vòng lặp cập nhật và khái niệm snapshot. Ví dụ dùng Node.js với CommonJS và thư viện chuẩn; không cần cài package. Những khái niệm như `Map`, trường riêng bắt đầu bằng `#` và so sánh sâu được giải thích theo vai trò trong quy trình, không yêu cầu biết một engine cụ thể.

Câu hỏi định hướng không phải “đã gán đủ biến chưa?” mà là:

> Tại khoảnh khắc input và mô phỏng được mở lại, mọi hệ thống có đang nhìn cùng một thế hệ trạng thái hợp lệ không?

Đây là một yêu cầu về mô hình trò chơi. Dữ liệu hợp lệ không đồng nghĩa dữ liệu được một máy chủ tin cậy ký, được lưu bền hay phản ánh một lịch sử chơi trung thực. Các vấn đề đó cần lớp trách nhiệm riêng.

## 2. Ba lớp không nên trộn vào một thao tác tải

### 2.1. Dữ liệu chuyển giao không phải scene đang sống

Snapshot là một cấu trúc dữ liệu để trao đổi và kiểm tra, thường gọi là DTO. Trong ví dụ, nó chỉ chứa chuỗi, số nguyên, boolean, mảng và đối tượng thường.

Snapshot lưu:

- Nhân vật nào, ở nút bản đồ nào, còn bao nhiêu năng lượng.
- Checkpoint đã chọn và lượng hồi chiêu còn lại theo tick mô phỏng.
- Trạng thái mở khóa cửa, công tắc bơm và thùng.
- Mỗi vật phẩm thuộc ai, mang ID gì và có số lượng bao nhiêu.
- Danh sách vật phẩm trong túi và ID vật phẩm đang trang bị.

Snapshot không giữ con trỏ đến node, collider, audio voice, delegate, observer, socket hay đối tượng UI. Các đối tượng runtime được tạo mới từ dữ liệu đã kiểm tra.

Một `NodePath` hoặc đường dẫn trong cây scene có thể hữu ích trong một hợp đồng engine cụ thể, nhưng không tự nhiên là ID tiến trình bền vững. Nếu nhà thiết kế đổi tên hoặc chuyển node, đường dẫn có thể đổi dù đó vẫn là cùng một chiếc thùng trong nội dung. Hãy chọn chính sách ID có chủ đích, rồi kiểm tra tính duy nhất khi build và khi tải.

### 2.2. Trạng thái có thẩm quyền và trình bày

Trong trò chơi cục bộ của bài, model đã công bố là nguồn cho các quyết định:

- Có được dùng bình tưới không?
- Chìa đã được nhặt chưa?
- Cửa cho phép đi qua chưa?
- Checkpoint có đưa robot vào đường cụt không?

UI và hình ảnh đọc model để thể hiện. Không tải riêng số vật phẩm vào HUD rồi để một mảng túi đồ khác quyết định gameplay. Không coi animation “cửa mở” là xác nhận rằng trạng thái cửa đã mở.

Trong engine thật, adapter phải đồng bộ cả renderer lẫn collider với trạng thái đó. Nếu một thành phần quan trọng chưa sẵn sàng, chưa được mở mô phỏng. “Model đã đúng” và “scene vật lý đã áp dụng xong” là hai mốc khác nhau.

### 2.3. Khôi phục runtime và lưu bền

Bài này bắt đầu từ một chuỗi JSON đã có trong bộ nhớ. Tầng lấy byte từ tệp, kiểm tra bản sao dự phòng, giải nén, di chuyển lược đồ hay đồng bộ cloud nằm ngoài chương trình minh họa.

Vì vậy:

| Khẳng định | Chương trình trong bài có kiểm tra? |
|---|---|
| JSON hợp cú pháp và đúng cấu trúc bài cho phép | Có |
| ID, chủ sở hữu, túi đồ và checkpoint khớp nhau trong mô hình | Có |
| Giai đoạn dựng tạm lỗi không đổi model đang công bố | Có |
| Callback của lượt cũ không công bố lên lượt mới | Có trong bộ điều phối đồng bộ của ví dụ |
| Scene Godot/Unity đã tải, collider đã cập nhật | Không |
| Byte đã được ghi bền sau khi mất điện | Không |
| Người chơi nhận biết đúng thông báo khôi phục | Không |
| Dữ liệu do người gửi có quyền tạo | Không; không có xác thực tài khoản |

Giữ ranh giới này giúp kết quả kiểm thử hữu ích mà không biến một ví dụ nhỏ thành lời hứa về toàn bộ sản phẩm.

## 3. Hợp đồng của nhà kính mẫu

### 3.1. Bản đồ và ý nghĩa checkpoint

Nhà kính có sáu nơi, biểu diễn bằng ID thay vì tọa độ engine:

- `S`: lối vào.
- `F`: ngã rẽ.
- `K`: chỗ đặt chìa nhà kính.
- `C`: checkpoint sau một đoạn đi một chiều.
- `G`: sau cửa cần chìa.
- `E`: lối ra.

Liên kết là `S ↔ F`, `F ↔ K`, `F → C`, `C → G` và `G → E`. Đi từ C sang G được phép khi cửa đã mở khóa hoặc robot đang cầm chìa để thực hiện tương tác mở cửa. Trong mô hình tìm đường, hai bước “dùng chìa” và “đi qua cửa” được gộp vào một chuyển tiếp; không phải mô phỏng animation hay collider.

Chìa là vật phẩm duy nhất, **không bị tiêu hao và không được thả sau khi nhặt**. Vào K đồng nghĩa đã nhặt chìa trong một bước mô phỏng hoàn chỉnh. Do đó, snapshot nói robot đứng tại K nhưng chìa vẫn nằm ở K là snapshot nửa giao dịch và bị từ chối.

Có hai ID checkpoint:

| Checkpoint | Điểm khôi phục | Chính sách |
|---|---|---|
| `entry` | S | Bản khởi đầu có chìa tại K, robot có thể quay lại lấy |
| `C` | C | Cần bảo đảm túi và thế giới đi kèm không khóa robot tại C |

Checkpoint đang chọn và vị trí đang lưu là hai field khác nhau. Một bản lưu thủ công có thể ở S nhưng giữ checkpoint C. Phải kiểm tra cả vị trí hiện tại lẫn điểm sẽ dùng cho lần thử lại. Nếu robot đang ở S, chưa có chìa, và checkpoint C được chọn với cùng trạng thái đồ đạc, vị trí hiện tại còn đường thắng nhưng checkpoint đó không an toàn.

Đây là kiểm tra trên đồ thị sáu nơi với luật chìa đã khai báo. Nó không chứng minh robot trong một scene 3D có đủ khoảng hở để đi, không rơi khỏi sàn hoặc không bị vật thể động chặn.

### 3.2. Danh mục nội dung và instance

Danh mục của bản nội dung `greenhouse-v1` biết trước:

- Một robot `robot-1`.
- Một cửa `gate-east`.
- Một bơm `pump-1`.
- Một thùng `crate-1`.
- Ba instance vật phẩm: `key-garden`, `watering-can`, `seed-bag`.

Mỗi instance có `uid` ổn định và một `def` chỉ đến định nghĩa. `seed-bag` là instance, `seedBag` là định nghĩa chung. Khi một trò chơi có nhiều túi hạt giống, chúng cần các instance ID riêng, dù cùng định nghĩa.

Bài cố ý yêu cầu đúng ba instance này để phát hiện cả mất và nhân đôi vật phẩm. Trò chơi có vật phẩm sinh động hoặc tiêu hao phải mở rộng hợp đồng, chẳng hạn lưu tập instance hiện hữu cùng tập đã tiêu hao hoặc các giao dịch hợp lệ. Không thể mang nguyên quy tắc “đúng ba vật phẩm” sang một game có loot động.

### 3.3. Chủ sở hữu là quan hệ có thể kiểm tra

Các dạng `owner` được cho phép:

- `player:robot-1`.
- `crate:crate-1`.
- `world:S`, `world:F`, …, `world:E`.

Trong mô hình, một vật phẩm có đúng một owner. Một bình tưới không thể vừa thuộc robot vừa nằm trong thùng. Các node bản đồ và container được dựng trước, vật phẩm mới nối vào những owner đó.

Túi robot chứa các UID. Ta giữ danh sách này trong snapshot để minh họa kiểm tra chéo:

`tập UID trong player.inventory = tập UID có owner là player:robot-1`.

Có thể chọn không lưu danh sách túi mà suy hoàn toàn từ owner. Cách đó giảm dữ liệu dư thừa; đổi lại, format và các hệ thống sử dụng phải thống nhất một nguồn duy nhất. Nếu đã lưu dư thừa để tiện kiểm tra hoặc phục vụ format cũ, bắt buộc so khớp, không tùy tiện tin field nào xuất hiện sau.

### 3.4. Trạng thái gốc và trường suy ra

Một số dữ liệu không cần lấy từ bản lưu:

| Dữ liệu | Cách xử lý khi khôi phục |
|---|---|
| Tổng trọng lượng túi | Tính từ số lượng và định nghĩa vật phẩm |
| “Có chìa nhà kính” | Suy từ owner của `key-garden` |
| Số icon trong HUD | Suy từ model đã công bố |
| Tham chiếu vật phẩm đang cầm | Tra registry bằng UID đã kiểm tra |
| Vận tốc tạm thời | Đặt 0 theo chính sách của bài |
| Hành động đang dở | Đặt `idle`; không phát lại tương tác |
| Trạng thái phím còn giữ | Không tải; yêu cầu input trung tính |
| Kết nối signal/observer | Tạo lại có kiểm soát, không deserialize |
| Hồi chiêu | Khôi phục lượng tick còn lại, không dùng deadline của lượt cũ |

Nếu sản phẩm cần tiếp tục một hành động đang dở, phải lưu đủ phase, thời gian, bằng chứng commit và chính sách tái thực hiện. Không thể chỉ lưu tên animation rồi suy rằng giao dịch đã hoặc chưa xảy ra.

## 4. ID ổn định và thứ tự phụ thuộc

### 4.1. Vì sao chỉ đổi thứ tự mảng đã gây lỗi?

Giả sử hai vật phẩm được lưu là `[key, can]`. Một phiên bản code khác sắp xếp lại thành `[can, key]`. Nếu field “đang trang bị” lưu số 1, robot bỗng cầm chìa thay vì bình tưới. Nếu lưu UID `watering-can`, thứ tự mảng không ảnh hưởng ý nghĩa.

Tương tự, đừng lưu index 7 của mảng entity làm owner của một vật phẩm. Index là cách tổ chức trong một lần chạy, không phải quan hệ nghiệp vụ.

Registry là bảng `ID → instance mới`. Nó được dựng lại mỗi lượt khôi phục. Không dùng instance ID tạm do engine cấp như một bằng chứng rằng instance trong lần chạy trước còn tồn tại.

### 4.2. Hai lượt dựng thay cho “gặp đâu tạo đó”

Một quy trình dễ kiểm soát:

1. Kiểm tra danh mục nội dung, level và lược đồ.
2. Tạo vỏ cho world, container, nhân vật.
3. Tạo instance vật phẩm với dữ liệu thuần.
4. Nối owner, túi đồ, trang bị và quan hệ chéo qua registry.
5. Kiểm tra các bất biến toàn cục.
6. Chuẩn bị adapter cần thiết.
7. Công bố thế hệ trạng thái.
8. Đồng bộ trình bày và chỉ mở input khi mọi điều kiện sẵn sàng.

Nếu một nhân vật tham chiếu vật phẩm chưa được tạo, ở lượt tạo vỏ chỉ giữ UID, chưa tìm node tức thời. Lượt nối quan hệ mới giải UID thành tham chiếu. Nhờ vậy, thứ tự serialize không quyết định thành công.

Các quan hệ vòng không nhất thiết làm dữ liệu bất khả thi: player giữ item, item giữ owner là player. Ta chỉ cần không serialize nguyên vòng tham chiếu runtime. Snapshot vẫn là cây dữ liệu với chuỗi ID; vòng được tạo lại trong registry riêng.

### 4.3. Thứ tự kỹ thuật khác thứ tự sự kiện gameplay

Dựng một bình tưới vào túi không phải là “robot vừa nhặt bình tưới”. Nếu phát lại sự kiện `ItemPickedUp`, hệ thống nhiệm vụ có thể cộng thưởng lần nữa. Bộ khôi phục nên phát một thông báo cấp cao như `Restored(generation)`, rồi UI đọc snapshot.

Nếu có một nhật ký giao dịch và thiết kế chủ động replay sự kiện để dựng model, đó là kiến trúc khác. Cần replay idempotent và tách side effect trình bày. Trong bài này ta khôi phục snapshot, không replay một lịch sử event.

## 5. Một hàng rào công bố thay cho chuỗi gán biến

### 5.1. Cách làm có thể để lại nửa thế giới

Một triển khai ngây thơ:

1. Đặt robot sang C.
2. Xóa vật phẩm cũ.
3. Tạo đồ từ bản lưu.
4. Tra bình tưới thất bại.
5. Hiện thông báo lỗi.

Robot đã di chuyển và đồ cũ đã mất dù thao tác tải báo thất bại. Nếu người chơi bấm thử lại, chương trình không còn biết đâu là trạng thái trước khi tải.

Một vấn đề khác là mô phỏng chạy giữa các bước: cửa đọc flag mới nhưng túi đồ còn cũ; bơm phát event vào observer của scene cũ; autosave ghi lại hỗn hợp đó. Việc “chạy nhanh trong vài frame” không loại bỏ được lỗi.

### 5.2. Dựng tạm, rồi thay nguồn đang dùng

Trong bài, `prepare` không đổi model đang công bố. Nó tạo một bundle tạm có registry riêng. `commit` đổi một tham chiếu riêng `active` sau khi bundle hoàn chỉnh.

Trong JavaScript đồng bộ một luồng của ví dụ:

- Không có `await`, callback của người dùng hay lời gọi engine trong ranh giới thay `active`.
- Các field điều phối liên quan được cập nhật trong cùng đoạn đồng bộ.
- Observer chỉ được gọi sau khi state đã công bố.
- Lỗi observer được đếm riêng, không biến một commit đã xảy ra thành “chưa xảy ra”.

Đây không phải giao dịch phân tán hoặc bảo đảm atomic cho mọi engine. Nếu adapter có thể thất bại sau khi đã bật collider, hủy scene cũ hoặc phát âm thanh, một phép đổi con trỏ model không tự rollback các side effect đó. Thiết kế adapter phải làm bước chuẩn bị có thể hủy và bước kích hoạt cuối nhỏ, có hợp đồng thất bại rõ ràng.

### 5.3. Dòng khôi phục

```mermaid
flowchart TD
  A["Nhận yêu cầu và tạo ticket mới"] --> B["Đọc JSON có giới hạn kích thước"]
  B --> C["Kiểm tra schema, scope và danh mục"]
  C --> D["Dựng vỏ đối tượng trong vùng tạm"]
  D --> E["Nối owner, túi và trang bị bằng ID"]
  E --> F["Kiểm tra quan hệ và checkpoint"]
  F --> G["Chuẩn bị adapter, chưa mở mô phỏng"]
  G --> H{"Ticket vẫn còn hiện hành?"}
  H -- "Có" --> I["Công bố một thế hệ trạng thái"]
  I --> J["Thông báo Restored, dựng lại UI"]
  J --> K["Chờ input trung tính rồi tiếp tục"]
  B -- "Lỗi" --> L["Giữ nguyên trạng thái cũ, báo lý do"]
  C -- "Lỗi" --> L
  F -- "Lỗi" --> L
  H -- "Không" --> M["Bỏ bundle tạm, không công bố"]
  L --> N{"Cho phép khôi phục về bản dự phòng?"}
  N -- "Có, rõ ràng" --> B
  N -- "Không" --> O["Giữ màn phục hồi hoặc hủy tải"]
```

Mũi tên thử bản dự phòng vẫn phải đi qua cùng các cổng kiểm tra. Không có nhánh “fallback thì tin luôn”.

## 6. Bất biến liên hệ nhân vật, thế giới và vật phẩm

### 6.1. Kiểm tra kiểu mới là cửa đầu tiên

Một số ràng buộc của ví dụ:

- Năng lượng robot là số nguyên từ 1 đến 100.
- Hồi chiêu còn lại là số nguyên từ 0 đến 600 tick.
- Số lượng vật phẩm nằm trong giới hạn định nghĩa.
- ID checkpoint thuộc danh mục.
- Không có field lạ trong DTO.
- Nội dung, profile và level phải khớp scope của bộ khôi phục.

Không tự clamp một giá trị 99999 về 100 rồi coi file hợp lệ. Clamp thích hợp cho một thao tác gameplay được cho phép, nhưng trong loader nó có thể che một lỗi format, version hoặc ghi nửa chừng. Ví dụ chọn báo lý do và giữ bản gốc để người dùng có thể thử một nguồn khác.

Cũng không được coi `JSON.parse` thành kiểm tra toàn bộ: parse chỉ cho biết text có thể thành một giá trị JavaScript. `null`, một mảng hoặc `{"schema":999}` vẫn có thể hợp cú pháp nhưng không phải snapshot của game.

### 6.2. Kiểm tra tham chiếu

Mỗi UID phải xuất hiện đúng một lần. Định nghĩa đi kèm phải đúng danh mục. Owner phải tồn tại hoặc là một vị trí world cho phép. Trang bị phải:

1. Tồn tại.
2. Thuộc túi robot.
3. Có định nghĩa cho phép trang bị.

Nếu một snapshot ghi “đang cầm `seed-bag`” nhưng định nghĩa này không phải trang bị, loader từ chối thay vì tự chọn bình tưới. Một sản phẩm có thể chọn chính sách bỏ trang bị về trống, nhưng đó phải là một nhánh phục hồi được đặt tên, có thông báo phù hợp và kiểm thử độc lập.

Giới hạn túi có cả số slot và tổng trọng lượng. Trong ví dụ, giới hạn là 4 UID và 20 đơn vị trọng lượng; chìa nặng 1, bình tưới nặng 4, mỗi đơn vị túi hạt nặng 2. Nếu robot giữ đủ ba instance với 8 đơn vị hạt, tổng là `1 + 4 + 8 × 2 = 21`, nên bị từ chối dù có ba UID.

### 6.3. Kiểm tra luật thế giới

Cửa mở khóa đòi hỏi chìa đã được robot giữ trong hợp đồng nội dung này. Vì chìa không tiêu hao và không thả được, việc cửa mở nhưng chìa còn nằm ở K là một mâu thuẫn.

Các vị trí G và E nằm sau cửa. Snapshot tại đó mà cửa vẫn khóa bị xem là không khớp điểm khôi phục của nội dung mẫu. Đây là chính sách cụ thể của ví dụ, không phải một quy tắc phổ quát cho mọi game: một game có dịch chuyển hoặc cửa một chiều khác có thể cho phép trạng thái tương tự.

Cửa chưa mở với robot tại C và chìa trong túi là hợp lệ. Robot có thể tương tác mở cửa sau khi input được mở lại; không cần tự chạy một animation mở cửa trong loader.

### 6.4. Kiểm tra khả năng tiếp tục

`canFinish` duyệt trạng thái gồm vị trí và việc có chìa. Nó xét cả khả năng nhặt chìa khi đi đến K.

Hai ca quan trọng:

- `C + có chìa`: có thể tới G rồi E.
- `C + không có chìa`: không có cạnh quay lại F, không qua G được, nên mắc kẹt.

Một bản lưu ở S không có chìa vẫn hợp lệ vì có đường S–F–K. Không được đơn giản bắt mọi snapshot phải có chìa.

Bộ kiểm tra chạy hai lần: từ vị trí đang lưu và từ vị trí của checkpoint đã chọn với cùng world/inventory. Nhờ vậy, nó phát hiện cả checkpoint tương lai không khôi phục được dù vị trí hiện tại còn an toàn.

Mô hình này hữu hạn, tối đa có 12 cặp vị trí–có chìa. Với nội dung lớn hơn, cần giới hạn work và phân biệt “không hoàn thành được” với “chưa tìm xong”. Không sửa kết quả chưa rõ thành thành công để tránh chặn màn tải.

## 7. Ví dụ hoàn chỉnh: khôi phục một nhà kính trong bộ nhớ

### 7.1. Đầu vào, đầu ra và chính sách

Chạy toàn bộ khối dưới bằng `node restore-greenhouse.cjs` sau khi sao chép vào một tệp của riêng bạn. Chương trình chỉ dùng `node:assert/strict`, `Buffer` và JavaScript thông thường. Không đọc hay ghi tệp; `restore-greenhouse.cjs` chỉ là tên gợi ý khi người học tự thử.

Đầu vào là text JSON từ `baseSnapshot(true)`, hoặc một biến thể lỗi được tạo trong test. Kết quả là một status có tên rõ ràng cùng model đã công bố, không phải một scene đang vẽ.

Các quyết định trong chương trình:

1. **Đọc text và kiểm tra trước khi dựng runtime.** Điều này tạo một ranh giới dễ kiểm tra, đồng thời từ chối field ngoài format.
2. **Danh mục ID cố định cho bài nhỏ.** Ta ưu tiên thấy rõ mất/nhân đôi và lỗi quan hệ, không xây hệ loot tổng quát.
3. **Registry riêng và DTO đóng băng.** Vòng owner–item chỉ tồn tại trong runtime nội bộ; người gọi lấy bản sao DTO.
4. **Ticket theo yêu cầu và context.** Một kết quả thuộc lượt cũ không thể thay thế yêu cầu mới.
5. **Fallback phải được cho phép.** Quay về lối vào là thay đổi tiến trình rõ ràng, không phải sửa lén vài field.
6. **Observer nằm sau commit.** Một HUD lỗi không làm loader ghi nhận sai rằng world chưa được công bố.

Lưu ý `Object.freeze` chỉ tự áp dụng cho một object. Hàm `deepFreeze` trong bài đi qua cây DTO để đóng băng các object con. Không suy rằng `Object.freeze(new Map())` làm các entry của Map bất biến; vì thế registry Map không được trả ra ngoài.

```javascript
"use strict";
const assert = require("node:assert/strict");
const MAX_BYTES = 20000;
const CONTENT = "greenhouse-v1";
const SCOPE = Object.freeze({profile: "toy-profile", level: "greenhouse-1"});
const NODES = Object.freeze(["S", "F", "K", "C", "G", "E"]);
const CHECKPOINTS = Object.freeze({entry: "S", C: "C"});
const EXPECTED_ITEMS = Object.freeze({
  "key-garden": "gateKey", "watering-can": "can", "seed-bag": "seedBag"
});
const DEFS = Object.freeze({
  gateKey: Object.freeze({max: 1, weight: 1, equip: false}),
  can: Object.freeze({max: 1, weight: 4, equip: true}),
  seedBag: Object.freeze({max: 8, weight: 2, equip: false})
});
const copy = x => JSON.parse(JSON.stringify(x));
function fail(code) { throw new Error(code); }
function record(x, fields, code) {
  if (!x || typeof x !== "object" || Array.isArray(x)) fail(code);
  const keys = Object.keys(x).sort();
  if (JSON.stringify(keys) !== JSON.stringify([...fields].sort())) fail(code);
}
function integer(x, lo, hi, code) {
  if (!Number.isSafeInteger(x) || x < lo || x > hi) fail(code);
}
function list(x, max, code) {
  if (!Array.isArray(x) || x.length > max) fail(code);
}
function unique(values, code) {
  if (new Set(values).size !== values.length) fail(code);
}
function deepFreeze(x) {
  if (x && typeof x === "object" && !Object.isFrozen(x)) {
    for (const v of Object.values(x)) deepFreeze(v);
    Object.freeze(x);
  }
  return x;
}
function canFinish(start, haveKey, unlocked) {
  const queue = [[start, haveKey || start === "K"]];
  const seen = new Set();
  for (let i = 0; i < queue.length; i++) {
    const [at, key] = queue[i], id = at + ":" + key;
    if (seen.has(id)) continue;
    seen.add(id);
    if (at === "E") return true;
    const next = {
      S: ["F"], F: ["S", "K", "C"], K: ["F"],
      C: unlocked || key ? ["G"] : [], G: ["E"], E: []
    }[at];
    for (const to of next) queue.push([to, key || to === "K"]);
  }
  return false;
}
function baseSnapshot(haveKey = true) {
  return {
    schema: 1, content: CONTENT, ...SCOPE,
    checkpoint: haveKey ? "C" : "entry", savedTick: haveKey ? 120 : 0,
    world: {
      doors: [{id: "gate-east", unlocked: false}],
      switches: [{id: "pump-1", on: haveKey}],
      containers: [{id: "crate-1", opened: haveKey}]
    },
    player: {
      id: "robot-1", at: haveKey ? "C" : "S", energy: haveKey ? 75 : 100,
      cooldownLeft: haveKey ? 12 : 0,
      inventory: haveKey ? ["key-garden", "watering-can"] : ["watering-can"],
      equipped: "watering-can"
    },
    items: [
      {uid: "key-garden", def: "gateKey", count: 1,
       owner: haveKey ? "player:robot-1" : "world:K"},
      {uid: "watering-can", def: "can", count: 1, owner: "player:robot-1"},
      {uid: "seed-bag", def: "seedBag", count: 3, owner: "crate:crate-1"}
    ]
  };
}
function decode(text, scope = SCOPE) {
  if (typeof text !== "string") fail("TEXT_REQUIRED");
  if (Buffer.byteLength(text, "utf8") > MAX_BYTES) fail("TEXT_TOO_LARGE");
  let s;
  try { s = JSON.parse(text); } catch { fail("BAD_JSON"); }
  record(s, ["schema","content","profile","level","checkpoint",
             "savedTick","world","player","items"], "ROOT_SHAPE");
  if (s.schema !== 1) fail("SCHEMA_UNSUPPORTED");
  if (s.content !== CONTENT) fail("CONTENT_MISMATCH");
  if (s.profile !== scope.profile || s.level !== scope.level) fail("SCOPE_MISMATCH");
  if (!Object.hasOwn(CHECKPOINTS, s.checkpoint)) fail("CHECKPOINT_UNKNOWN");
  integer(s.savedTick, 0, 1000000000, "SAVED_TICK");
  record(s.world, ["doors","switches","containers"], "WORLD_SHAPE");
  for (const [name, id, field] of [
    ["doors","gate-east","unlocked"],
    ["switches","pump-1","on"],
    ["containers","crate-1","opened"]
  ]) {
    list(s.world[name], 1, "WORLD_LIST");
    if (s.world[name].length !== 1) fail("WORLD_SET");
    record(s.world[name][0], ["id",field], "ENTITY_SHAPE");
    if (s.world[name][0].id !== id) fail("ENTITY_UNKNOWN");
    if (typeof s.world[name][0][field] !== "boolean") fail("ENTITY_VALUE");
  }
  const p = s.player;
  record(p, ["id","at","energy","cooldownLeft","inventory","equipped"], "PLAYER_SHAPE");
  if (p.id !== "robot-1") fail("PLAYER_ID");
  if (!NODES.includes(p.at)) fail("PLAYER_POSITION");
  integer(p.energy, 1, 100, "PLAYER_ENERGY");
  integer(p.cooldownLeft, 0, 600, "PLAYER_COOLDOWN");
  list(p.inventory, 4, "BAG_SHAPE");
  if (p.inventory.some(x => typeof x !== "string")) fail("BAG_ID");
  unique(p.inventory, "BAG_DUPLICATE");
  list(s.items, 3, "ITEMS_SHAPE");
  if (s.items.length !== 3) fail("ITEM_SET");
  const byId = new Map();
  for (const item of s.items) {
    record(item, ["uid","def","count","owner"], "ITEM_SHAPE");
    if (!Object.hasOwn(EXPECTED_ITEMS, item.uid) ||
        EXPECTED_ITEMS[item.uid] !== item.def) fail("ITEM_DEFINITION");
    if (byId.has(item.uid)) fail("ITEM_DUPLICATE");
    integer(item.count, 1, DEFS[item.def].max, "ITEM_COUNT");
    if (!["player:robot-1","crate:crate-1",...NODES.map(n=>"world:"+n)]
        .includes(item.owner)) fail("OWNER_UNKNOWN");
    byId.set(item.uid, item);
  }
  const actualBag = s.items.filter(i => i.owner === "player:robot-1")
    .map(i => i.uid).sort();
  if (JSON.stringify([...p.inventory].sort()) !== JSON.stringify(actualBag))
    fail("OWNER_BAG_MISMATCH");
  if (!byId.has(p.equipped) || !p.inventory.includes(p.equipped) ||
      !DEFS[byId.get(p.equipped).def].equip) fail("EQUIPMENT_INVALID");
  const weight = actualBag.reduce((n, id) => n + byId.get(id).count *
    DEFS[byId.get(id).def].weight, 0);
  if (weight > 20) fail("BAG_WEIGHT");
  const key = byId.get("key-garden");
  const haveKey = key.owner === "player:robot-1";
  if (!haveKey && key.owner !== "world:K") fail("KEY_LOCATION");
  if (p.at === "K" && !haveKey) fail("KEY_PICKUP_INCOMPLETE");
  const unlocked = s.world.doors[0].unlocked;
  if (unlocked && !haveKey) fail("GATE_KEY_MISMATCH");
  if (["G","E"].includes(p.at) && !unlocked) fail("GATE_POSITION_MISMATCH");
  if (!canFinish(p.at, haveKey, unlocked)) fail("CURRENT_SOFTLOCK");
  if (!canFinish(CHECKPOINTS[s.checkpoint], haveKey, unlocked))
    fail("CHECKPOINT_SOFTLOCK");
  // Build a fresh plain DTO, never keep the parsed input by reference.
  const dto = {
    schema:s.schema, content:s.content, profile:s.profile, level:s.level,
    checkpoint:s.checkpoint, savedTick:s.savedTick,
    world:copy(s.world),
    player:{...copy(p), inventory:actualBag},
    items:[...s.items].sort((a,b) => a.uid < b.uid ? -1 : a.uid > b.uid ? 1 : 0)
      .map(copy)
  };
  return deepFreeze(dto);
}
function buildStage(dto, faultAt = "") {
  if (faultAt === "before-shells") fail("STAGE_BEFORE_SHELLS");
  const registry = new Map();
  for (const id of ["robot-1","gate-east","pump-1","crate-1"])
    registry.set(id, {id, items:[]});
  for (const n of NODES) registry.set("world:"+n, {id:"world:"+n, items:[]});
  if (faultAt === "after-shells") fail("STAGE_AFTER_SHELLS");
  const items = new Map();
  for (const row of dto.items) {
    const ownerId = row.owner.startsWith("world:") ? row.owner : row.owner.split(":")[1];
    const owner = registry.get(ownerId);
    if (!owner) fail("LINK_OWNER_MISSING");
    const instance = {uid:row.uid, def:row.def, count:row.count, owner};
    owner.items.push(instance);
    items.set(row.uid, instance);
  }
  const player = registry.get("robot-1");
  player.at = dto.player.at;
  player.energy = dto.player.energy;
  player.velocity = 0;             // transient; deliberately not loaded
  player.action = "idle";          // no replay of a half-finished action
  player.cooldownLeft = dto.player.cooldownLeft;
  player.equipped = items.get(dto.player.equipped);
  if (faultAt === "after-links") fail("STAGE_AFTER_LINKS");
  if (player.items.some(i => i.owner !== player)) fail("LINK_INVARIANT");
  // registry and cyclic instances remain private; only the plain DTO is exposed.
  return {dto, registry, items, player, objectCount:registry.size + items.size};
}
class Restorer {
  #scope; #context = 1; #nextOp = 0; #generation = 0;
  #pending = null; #stage = null; #active = null;
  #neutral = false; #listeners = new Set(); #observerErrors = 0;
  constructor(scope = SCOPE) { this.#scope = {...scope}; }
  #same(t) {
    return !!t && t === this.#pending &&
      t.context === this.#context && t.op === this.#pending.op &&
      t.context === this.#pending.context;
  }
  begin() {
    if (this.#nextOp === Number.MAX_SAFE_INTEGER) fail("OP_EXHAUSTED");
    this.#stage = null;
    this.#neutral = false;
    this.#pending = Object.freeze({context:this.#context, op:++this.#nextOp});
    return this.#pending;
  }
  prepare(ticket, text, faultAt = "") {
    if (!this.#same(ticket)) return {status:"STALE"};
    this.#stage = null;
    try {
      const dto = decode(text, this.#scope);
      const stage = buildStage(dto, faultAt);
      this.#stage = stage;
      return {status:"PREPARED"};
    } catch (error) {
      return {status:"REJECTED", reason:error.message};
    }
  }
  commit(ticket, backendReady = true) {
    if (!this.#same(ticket)) return {status:"STALE"};
    if (!this.#stage) return {status:"NO_STAGE"};
    if (backendReady !== true) return {status:"BACKEND_REFUSED"};
    if (this.#generation === Number.MAX_SAFE_INTEGER) fail("GENERATION_EXHAUSTED");
    const receipt = Object.freeze({
      status:"RESTORED", generation:this.#generation + 1, op:ticket.op
    });
    const published = {generation:receipt.generation, stage:this.#stage};
    // No await, engine call, or user callback in this publication boundary.
    this.#active = published;
    this.#generation = receipt.generation;
    this.#pending = null;
    this.#stage = null;
    this.#neutral = false;
    // Observers are after commit; failure cannot undo a committed state.
    for (const fn of [...this.#listeners]) {
      try { fn(receipt); } catch { this.#observerErrors++; }
    }
    return receipt;
  }
  restoreWithFallback(ticket, primary, fallback, allowFallback = false) {
    const first = this.prepare(ticket, primary);
    if (first.status === "PREPARED") return this.commit(ticket);
    if (first.status !== "REJECTED" || !allowFallback) return first;
    const second = this.prepare(ticket, fallback);
    if (second.status !== "PREPARED")
      return {...second, primaryReason:first.reason};
    const receipt = this.commit(ticket);
    return receipt.status === "RESTORED"
      ? {...receipt, status:"RESTORED_FALLBACK", primaryReason:first.reason}
      : receipt;
  }
  cancel(ticket) {
    if (!this.#same(ticket)) return {status:"STALE"};
    this.#pending = null; this.#stage = null; this.#neutral = false;
    return {status:"CANCELLED"};
  }
  invalidateContext() {
    if (this.#context === Number.MAX_SAFE_INTEGER) fail("CONTEXT_EXHAUSTED");
    this.#context++; this.#pending = null; this.#stage = null;
    this.#active = null; this.#neutral = false;
  }
  rearm(move, interactHeld) {
    if (!this.#active || this.#pending || move !== 0 || interactHeld !== false)
      return false;
    this.#neutral = true;
    return true;
  }
  onRestored(fn) {
    if (typeof fn !== "function") fail("LISTENER_REQUIRED");
    this.#listeners.add(fn);
    return () => this.#listeners.delete(fn);
  }
  snapshot() { return this.#active ? copy(this.#active.stage.dto) : null; }
  stats() {
    return {
      generation:this.#generation, context:this.#context,
      pending:!!this.#pending, staged:!!this.#stage,
      inputEnabled:!!this.#active && !this.#pending && this.#neutral,
      activeObjects:this.#active?.stage.objectCount ?? 0,
      stagedObjects:this.#stage?.objectCount ?? 0,
      observerErrors:this.#observerErrors
    };
  }
}
let checks = 0;
function eq(a,b) { assert.deepStrictEqual(a,b); checks++; }
function ok(a) { assert.ok(a); checks++; }
const textOf = x => JSON.stringify(x);
const valid = baseSnapshot(true), fallback = baseSnapshot(false);
const r = new Restorer();
const first = r.begin();
eq(r.prepare(first,textOf(valid)), {status:"PREPARED"});
eq(r.snapshot(),null);
eq(r.stats().activeObjects,0);
eq(r.stats().stagedObjects,13);
eq(r.commit(first),{status:"RESTORED",generation:1,op:1});
eq(r.snapshot().player.at,"C");
eq(r.snapshot().player.inventory,["key-garden","watering-can"]);
eq(r.stats().inputEnabled,false);
eq(r.rearm(0,true),false);
eq(r.rearm(1,false),false);
eq(r.rearm(0,false),true);
eq(r.stats().inputEnabled,true);
const detached = r.snapshot();
detached.player.energy = 1;
eq(r.snapshot().player.energy,75);
const old = r.snapshot();
for (const fault of ["before-shells","after-shells","after-links"]) {
  const t = r.begin();
  eq(r.prepare(t,textOf(valid),fault).status,"REJECTED");
  eq(r.snapshot(),old); eq(r.stats().stagedObjects,0);
  eq(r.cancel(t),{status:"CANCELLED"});
}
const corruptions = [
  [s=>{s.schema=2;},"SCHEMA_UNSUPPORTED"],
  [s=>{s.content="greenhouse-v2";},"CONTENT_MISMATCH"],
  [s=>{s.profile="other";},"SCOPE_MISMATCH"],
  [s=>{s.player.at="missing";},"PLAYER_POSITION"],
  [s=>{s.player.energy=0;},"PLAYER_ENERGY"],
  [s=>{s.player.cooldownLeft=601;},"PLAYER_COOLDOWN"],
  [s=>{s.player.inventory.push("key-garden");},"BAG_DUPLICATE"],
  [s=>{s.items[1].uid="key-garden";s.items[1].def="gateKey";},"ITEM_DUPLICATE"],
  [s=>{s.items[0].owner="crate:missing";},"OWNER_UNKNOWN"],
  [s=>{s.player.inventory=["watering-can"];},"OWNER_BAG_MISMATCH"],
  [s=>{s.player.equipped="seed-bag";},"EQUIPMENT_INVALID"],
  [s=>{s.items[2].count=9;},"ITEM_COUNT"],
  [s=>{s.world.doors[0].id="gate-renamed";},"ENTITY_UNKNOWN"],
  [s=>{s.player.extra=1;},"PLAYER_SHAPE"],
  [s=>{s.items.pop();},"ITEM_SET"],
  [s=>{s.checkpoint="unlisted";},"CHECKPOINT_UNKNOWN"]
];
for (const [mutate, reason] of corruptions) {
  const s=copy(valid); mutate(s);
  const t=r.begin();
  eq(r.prepare(t,textOf(s)),{status:"REJECTED",reason});
  eq(r.snapshot(),old); eq(r.commit(t),{status:"NO_STAGE"});
  eq(r.cancel(t),{status:"CANCELLED"});
}
for (const [raw,reason] of [
  ["{","BAD_JSON"],["null","ROOT_SHAPE"],
  [" ".repeat(MAX_BYTES+1),"TEXT_TOO_LARGE"]
]) {
  const t=r.begin();
  eq(r.prepare(t,raw),{status:"REJECTED",reason});
  eq(r.snapshot(),old); r.cancel(t);
}
const badC=baseSnapshot(false);
badC.player.at="C"; badC.checkpoint="C";
eq(r.restoreWithFallback(r.begin(),textOf(badC),textOf(fallback)),
   {status:"REJECTED",reason:"CURRENT_SOFTLOCK"});
const refusedTicket=r.begin();
eq(r.prepare(refusedTicket,textOf(valid)),{status:"PREPARED"});
eq(r.commit(refusedTicket,false),{status:"BACKEND_REFUSED"});
eq(r.snapshot(),old);
r.cancel(refusedTicket);
const recovery=r.restoreWithFallback(r.begin(),textOf(badC),textOf(fallback),true);
eq(recovery.status,"RESTORED_FALLBACK");
eq(recovery.primaryReason,"CURRENT_SOFTLOCK");
eq(r.snapshot().player.at,"S");
eq(r.snapshot().player.inventory,["watering-can"]);
eq(r.snapshot().items.find(i=>i.uid==="key-garden").owner,"world:K");
const savedBeforeFailure=r.snapshot();
const bothBad=r.restoreWithFallback(r.begin(),"{}","{}",true);
eq(bothBad.status,"REJECTED"); eq(r.snapshot(),savedBeforeFailure);
const a=r.begin(), b=r.begin();
eq(r.prepare(a,textOf(valid)),{status:"STALE"});
eq(r.prepare(b,textOf(valid)),{status:"PREPARED"});
const c=r.begin();
eq(r.commit(b),{status:"STALE"});
eq(r.stats().staged,false);
eq(r.prepare(c,textOf(valid)),{status:"PREPARED"});
eq(r.commit(c).status,"RESTORED");
const t=r.begin(); eq(r.prepare(t,textOf(valid)),{status:"PREPARED"});
r.invalidateContext();
eq(r.commit(t),{status:"STALE"}); eq(r.snapshot(),null);
const audit=new Restorer();
let notifications=0;
audit.onRestored(()=>{notifications++;});
audit.onRestored(()=>{throw new Error("observer-failure");});
for (let i=0;i<200;i++) {
  const s=baseSnapshot(i%2===0), t=audit.begin();
  s.player.energy=1+(i%100); s.player.cooldownLeft=i%601;
  s.items.reverse(); s.player.inventory.reverse();
  eq(audit.prepare(t,textOf(s)),{status:"PREPARED"});
  eq(audit.stats().stagedObjects,13);
  eq(audit.commit(t).status,"RESTORED");
  eq(audit.commit(t),{status:"STALE"});
  eq(audit.stats().activeObjects,13);
  eq(audit.stats().stagedObjects,0);
  eq(audit.stats().inputEnabled,false);
  eq(audit.rearm(0,false),true);
  eq(audit.snapshot(),copy(decode(textOf(s))));
}
eq(notifications,200); eq(audit.stats().observerErrors,200);
const checkpointOnly=baseSnapshot(false);
checkpointOnly.checkpoint="C";
eq(new Restorer().prepare(new Restorer().begin(),"{}").status,"STALE");
const finalRestorer=new Restorer(), ft=finalRestorer.begin();
eq(finalRestorer.prepare(ft,textOf(checkpointOnly)),
   {status:"REJECTED",reason:"CHECKPOINT_SOFTLOCK"});
const noKeyGate=baseSnapshot(false);
noKeyGate.world.doors[0].unlocked=true;
const ng=new Restorer(), ngt=ng.begin();
eq(ng.prepare(ngt,textOf(noKeyGate)),{status:"REJECTED",reason:"GATE_KEY_MISMATCH"});
const overweight=baseSnapshot(true);
overweight.items[2].owner="player:robot-1"; overweight.items[2].count=8;
overweight.player.inventory.push("seed-bag");
const ow=new Restorer(), owt=ow.begin();
eq(ow.prepare(owt,textOf(overweight)),{status:"REJECTED",reason:"BAG_WEIGHT"});
for (const at of NODES) {
  const s=baseSnapshot(true); s.player.at=at;
  s.world.doors[0].unlocked=["G","E"].includes(at);
  const cr=new Restorer(), ct=cr.begin();
  eq(cr.prepare(ct,textOf(s)),{status:"PREPARED"});
  eq(cr.commit(ct).status,"RESTORED");
}
const frozenDto=decode(textOf(valid));
assert.throws(()=>{frozenDto.player.energy=1;},TypeError); checks++;
const changedInput=baseSnapshot(true);
const isolated=new Restorer(), it=isolated.begin();
eq(isolated.prepare(it,textOf(changedInput)),{status:"PREPARED"});
changedInput.player.energy=2;
eq(isolated.commit(it).status,"RESTORED");
eq(isolated.snapshot().player.energy,75);
console.log(JSON.stringify({
  checks, afterContextReset:r.snapshot(),
  repeated:{commits:notifications,objects:audit.stats().activeObjects,
    observerErrors:audit.stats().observerErrors},
  checkpointRecovery:{status:recovery.status,
    primaryReason:recovery.primaryReason,at:"S",keyOwner:"world:K"}
},null,2));
```

### 7.2. Kết quả chuẩn của chương trình

Một lượt chạy hoàn tất in:

```json
{
  "checks": 1937,
  "afterContextReset": null,
  "repeated": {
    "commits": 200,
    "objects": 13,
    "observerErrors": 200
  },
  "checkpointRecovery": {
    "status": "RESTORED_FALLBACK",
    "primaryReason": "CURRENT_SOFTLOCK",
    "at": "S",
    "keyOwner": "world:K"
  }
}
```

`afterContextReset: null` là kết quả có chủ đích: bài kiểm thử đã gọi `invalidateContext()`, bỏ model của context cũ rồi thử commit ticket cũ. Nó không phải lỗi tải đầu tiên.

`observerErrors: 200` cũng là lỗi được chủ động gây trong test. Một observer luôn ném exception để chứng minh commit vẫn được ghi nhận, observer còn lại vẫn nhận thông báo và lỗi không bị biến thành một lần tải chưa xảy ra.

Số `objects: 13` là số đối tượng theo sổ sách của mô hình: 4 vỏ entity, 6 owner vị trí world và 3 vật phẩm. Đây không phải phép đo heap, GPU memory hoặc số node của một engine. Test cho thấy các tham chiếu active/stage của bộ điều phối có kích thước giới hạn trong 200 vòng, không chứng minh không còn mọi dạng rò rỉ bộ nhớ trong sản phẩm.

### 7.3. Những gì đã được chạy và những gì chưa

Chương trình có 1.937 kiểm tra được thực thi trong ví dụ. Chúng bao gồm:

- Nối đúng UID và owner.
- Đảo thứ tự mảng nhưng vẫn khôi phục cùng DTO chuẩn hóa.
- Thất bại ở ba điểm dựng tạm mà không đổi active state.
- Chặn dữ liệu sai lược đồ, scope, ID, số lượng hoặc quan hệ.
- Từ chối checkpoint C không chìa và checkpoint không an toàn dù robot đang ở S.
- Từ chối backend chưa sẵn sàng trước công bố.
- Chặn ticket cũ sau khi có yêu cầu mới hoặc đổi context.
- Không cộng thêm thông báo khi commit lại cùng ticket.
- Giữ nguồn snapshot riêng, yêu cầu input trung tính và lặp khôi phục có giới hạn.

Không có asset loading thật, vật lý thật, network, UI rendering hoặc thao tác ổ đĩa. `backendReady` chỉ là một cổng boolean để biểu diễn điều kiện cuối, không phải adapter engine. Kiểm thử một cổng boolean không thay thế kiểm thử sự cố của một backend thực.

## 8. Đọc từng bước của ca C có chìa

### 8.1. Trước công bố

Với `baseSnapshot(true)`:

- Robot ở C, năng lượng 75.
- Checkpoint là C, hồi chiêu còn 12 tick.
- Chìa và bình tưới thuộc robot.
- Ba đơn vị `seed-bag` còn trong thùng.
- Bơm bật, thùng đã mở, cửa chưa mở khóa.

`prepare` kiểm tra rồi tạo registry:

1. Tạo `robot-1`, `gate-east`, `pump-1`, `crate-1`.
2. Tạo các owner vị trí `world:S` đến `world:E`.
3. Tạo ba instance vật phẩm.
4. Nối chìa và bình tưới vào cùng object player trong registry.
5. Nối túi hạt vào đúng object thùng.
6. Tra trang bị `watering-can` thành đúng instance đã tạo, không tạo bản thứ hai.
7. Đặt các trường runtime tạm như action và vận tốc về chính sách khởi tạo.

Trong toàn bộ giai đoạn này, `snapshot()` vẫn trả model cũ, hoặc `null` nếu chưa có model nào. Nếu có autosave hoặc HUD trong một sản phẩm, chúng không được quan sát registry đang dựng dở.

### 8.2. Sau công bố

Một receipt `RESTORED` chứa generation của lần công bố. Model mới đã là nguồn dữ liệu active trước khi observer chạy.

Tuy nhiên, `inputEnabled` vẫn false cho đến khi `rearm(0, false)` xác nhận trục di chuyển trung tính và nút tương tác không còn giữ. Đây là chính sách chống “bấm nút Tải rồi nút đó mở luôn cửa”.

Trong engine, có thể cần một phase trung gian “đã công bố model, đang mount scene”. Không nên gọi đó là “đang chơi” chỉ vì parse xong. Bộ điều phối đơn giản của bài gộp điều kiện backend thành cổng cuối trước commit và chỉ mô tả một adapter đã chuẩn bị xong.

### 8.3. Không cần phát lại lịch sử cũ

Sau load, UI hiển thị chìa vì snapshot nói robot đang sở hữu nó. Không phát âm thanh nhặt chìa, không thêm một chìa mới và không đánh dấu nhiệm vụ lần nữa. Một thông báo “Đã khôi phục tại nhà kính” là sự kiện trình bày riêng, không thay thế receipt của model.

Nếu người chơi tải cùng checkpoint 20 lần, số UID có thể giữ nguyên. Không nối thêm vật phẩm vào một danh sách cũ mà không xóa instance cũ; bài dựng một bundle mới hoàn toàn. Trong hệ thống streaming cần khôi phục từng vùng, phải có phiên bản và quyền sở hữu của từng vùng để đạt tính nhất quán tương đương, không thể chỉ áp dụng lặp các mảng độc lập.

## 9. Đồng hồ, input và sự kiện trong lúc khôi phục

### 9.1. Đừng dùng deadline của lượt chạy trước

Giả sử bản lưu có `savedTick = 120` và một deadline 132. Lượng còn lại là 12 tick. Sau load, vòng mô phỏng có thể bắt đầu ở tick 0 hoặc ở một đồng hồ toàn cục khác.

Trong bài, loader giữ `cooldownLeft = 12`. Tầng gameplay sau khi load chọn deadline mới từ đồng hồ mô phỏng hiện hành. Không lấy giá trị 132 làm deadline của lượt mới.

Nếu trò chơi cho phép cây lớn lên theo thời gian thực khi ứng dụng đóng, cần hợp đồng khác về timestamp, đồng hồ tin cậy, sai lệch và giới hạn bù. Code ở đây không tính thời gian offline và không truy vấn đồng hồ hệ điều hành.

### 9.2. Pause khi tải không phải xóa trạng thái cũ

`begin()` giữ model cũ nhưng khóa input. Điều này mô tả một màn tải che lên thế giới cũ đang được giữ yên. Nếu người dùng hủy, có thể quay về model đó rồi yêu cầu input trung tính.

Nếu sản phẩm cho thế giới cũ tiếp tục chạy trong khi tải, snapshot generation của active model có thể thay đổi. Khi đó cần so sánh phiên bản ở ranh giới commit hoặc có một chính sách rõ rằng tải sẽ thay thế toàn bộ tiến trình vừa phát sinh. Không dùng ngầm giả định “world đứng yên” cho một game nhiều người vẫn đang vận hành.

### 9.3. Callback muộn cần cùng một định danh điều phối

Hai yêu cầu A rồi B có thể hoàn tất theo thứ tự B rồi A. Ticket phải giúp nhận biết **kết quả thuộc yêu cầu nào**, không chỉ là “load đã xong”.

Trong ví dụ, ticket là đúng object do `begin()` tạo, gắn `op` và `context`. Nó được so bằng danh tính object và thông tin context, không dùng làm mã xác thực người dùng. Một object có cùng hai con số nhưng do Restorer khác tạo vẫn bị từ chối.

Khi tích hợp bất đồng bộ:

1. Chụp ticket trước khi bắt đầu yêu cầu asset.
2. Sau mỗi `await`, kiểm tra ticket còn hiện hành trước khi nhận quyền sở hữu tài nguyên.
3. Nếu ticket cũ, giải phóng tài nguyên vừa nhận theo hợp đồng adapter.
4. Kiểm tra lại trước khi công bố.
5. Không để một callback cũ tự bật input hoặc ghi đè UI của lượt mới.

Nếu dự án muốn dùng ticket có thể serialize qua worker, không thể so object identity qua ranh giới đó. Cần registry request riêng ở phía nhận, kiểm tra số context/op và scope, cùng hợp đồng không giả mạo trong chính kiến trúc ứng dụng. Đừng gọi một mã đếm cục bộ là cơ chế bảo mật.

### 9.4. “Hủy” khác “chưa biết đã xong chưa”

Bộ điều phối trong bài chỉ có commit đồng bộ nên sau `cancel` có thể biết chưa có commit từ ticket đó. Một backend cloud hoặc ghi tệp không hủy được có thể đang ở trạng thái chưa biết.

Trong trường hợp đó, đừng tự phát một phần thưởng, khôi phục bản khác hoặc ghi tiếp chỉ dựa vào việc hết thời gian chờ. Phải truy vấn hoặc đối chiếu generation/receipt của backend. Phần code này không minh họa giao dịch mạng và không đưa ra bảo đảm đúng-một-lần cho một dịch vụ bên ngoài.

## 10. Đưa mô hình vào engine mà không mất hàng rào

### 10.1. Danh mục được phép tạo

Một ID định nghĩa trong bản lưu nên được ánh xạ qua danh mục mà trò chơi kiểm soát, chẳng hạn `can` trỏ đến prefab bình tưới đã biết. Không để một chuỗi tùy ý trong snapshot lựa chọn script hoặc tài nguyên để thực thi.

Bài dùng `EXPECTED_ITEMS` và `DEFS` để minh họa nguyên tắc allowlist. Đây là kiểm tra dữ liệu phòng thủ, không phải một sandbox tổng quát. Nó cũng không bảo đảm một asset được chọn trong danh mục tự nó không có bug.

Khi đổi nội dung từ `greenhouse-v1` sang bản khác, loader từ chối `CONTENT_MISMATCH`. Một bước di chuyển dữ liệu có thể ánh xạ ID cũ sang mới, nhưng phải chạy như một bước có phiên bản và kiểm tra lại toàn bộ sau di chuyển. Không “bỏ qua ID lạ” nếu vật phẩm đó là chìa bắt buộc.

### 10.2. Vòng đời node và khởi tạo hai giai đoạn

Trong Godot, việc đưa node vào SceneTree kích hoạt vòng đời node; các callback vào cây và sẵn sàng có thứ tự riêng. Vì vậy, dựng một scene rồi `add_child` ngay có thể chạy logic trước khi loader nối owner hay điền state.

Một cách tích hợp có chủ đích:

- Dựng object/scene tạm ngoài cây khi có thể.
- Truyền dữ liệu định danh và cờ `restoring` trước khi logic gameplay được phép hoạt động.
- Tách “object được tạo” khỏi “vòng chơi được bắt đầu”.
- Nối tham chiếu, đăng ký collider/render adapter và xác nhận các phần cần thiết.
- Kiểm tra trạng thái runtime cuối.
- Chỉ sau đó mở mô phỏng, input, cue và autosave.

Không nên giả định mọi engine đều cho mount một cây scene nguyên khối mà không phát callback. Nếu `_ready()` của lớp do dự án viết luôn bắt đầu hành động hoặc phát signal, sửa hợp đồng khởi tạo của lớp đó. Chỉ tắt vẽ không tự tắt vật lý, input hoặc audio.

Tài liệu Godot về `PackedScene` và `Node` giúp xác định API/lifecycle cụ thể. Quy trình staged restore ở bài là thiết kế ứng dụng minh họa, không phải một tính năng giao dịch có sẵn của Godot.

### 10.3. Tham chiếu parent và thứ tự không gian

Đối tượng nằm trong một container hoặc node chuyển động có thể lưu transform local hoặc global. Phải ghi rõ:

- Tọa độ thuộc không gian nào.
- Parent ID nào được dùng.
- Parent có tồn tại và đã được khôi phục transform chưa.
- Khi parent bị thay hoặc mất, nhánh phục hồi nào được phép.

Trong bài, vị trí chỉ là một node bản đồ nên không có transform matrix. Trong scene thực, nếu parent đã ở vị trí cũ rồi child nhận vị trí global mới nhưng bị diễn giải là local, vật phẩm có thể lệch xa dù số lưu không sai.

Với đồ gắn vào xương, thường cần khôi phục entity/skeleton trước, rồi socket và attachment; trạng thái pose có thể được tính lại từ animation. Không xem một vector position là toàn bộ quan hệ trang bị.

### 10.4. Xóa vật thể mặc định và tombstone

Một scene có thể tự sinh bình tưới mặc định khi bắt đầu. Nếu loader cũng sinh bình tưới từ save, ta có hai instance.

Chọn một chính sách rõ:

- Snapshot thay toàn bộ nhóm đối tượng bền của scene, hoặc
- Scene có base state và snapshot là delta với ID/tombstone được xác định.

Trong chính sách delta, “không thấy chiếc bình trong file” có thể nghĩa là dùng mặc định, đã nhặt, đã tiêu hao hoặc file thiếu. Cần phân biệt các nghĩa đó trong format. Bài dùng full snapshot với tập instance cố định để tránh nhập nhằng; không tự suy sự vắng mặt là “hãy spawn mặc định”.

### 10.5. Collider, navigation và vị trí an toàn

Một ID node bản đồ hợp lệ không bảo đảm vị trí thực không nằm trong collider. Adapter thực phải kiểm tra bằng dữ liệu của scene đã sẵn sàng:

- Điểm đứng có sàn và đúng vùng không?
- Capsule có chồng hình học không?
- Đồ trang bị/đồ rơi có bị nhét vào tường không?
- Cửa, cầu và đối tượng động có đúng thế hệ trạng thái không?

Nếu không thể đặt robot, có thể chọn một điểm dự phòng được thiết kế trước, nhưng phải giữ toàn bộ world–inventory tương ứng hoặc xác nhận một phép chuyển đổi an toàn. Không dịch bừa robot sang vị trí gần nhất mà làm mất chìa, vượt cửa hoặc bỏ qua mục tiêu bắt buộc.

Phép kiểm tra `canFinish` chỉ bổ sung cho các bước này; không thay thế chúng.

## 11. Từ chối, hủy và khôi phục dự phòng

### 11.1. Các kết quả cần phân biệt

| Kết quả | Ý nghĩa | Trạng thái cũ | Bước tiếp theo |
|---|---|---|---|
| `REJECTED` | Snapshot hoặc dựng tạm không hợp lệ | Giữ nguyên | Thử nguồn khác nếu chính sách cho phép hoặc hủy |
| `STALE` | Ticket không còn sở hữu yêu cầu hiện hành | Không đổi vì kết quả cũ | Bỏ kết quả, dọn staging của chính lượt đó |
| `RESTORED` | Bundle hợp lệ đã được công bố | Được thay thế | Dựng lại trình bày, chờ điều kiện tiếp tục |
| `BACKEND_REFUSED` | Chưa cho phép bước công bố | Giữ nguyên | Đối chiếu điều kiện backend, không giả vờ đã tải |
| `RESTORED_FALLBACK` | Đã công bố bản dự phòng sau khi nguồn chính bị từ chối | Thay cả bundle | Báo rõ đang tiếp tục từ bản dự phòng |

Trong chương trình, một lần prepare bị từ chối vẫn để yêu cầu pending. Đây là lựa chọn để có thể thử fallback trong cùng lượt. Người gọi phải kết thúc bằng một commit hợp lệ, một yêu cầu mới hoặc `cancel`; nếu bỏ quên, input tiếp tục bị khóa. Đó là trạng thái phục hồi, không phải trạng thái đang chơi.

### 11.2. Fallback không phải ghép các phần “trông có vẻ tốt”

Giả sử nguồn chính có robot tại C nhưng chìa vẫn ở K. Ta không lấy vị trí từ nguồn chính, lấy chìa từ active cũ và lấy bơm từ một bản khác. Một tổ hợp như vậy có thể vượt qua vài kiểm tra số học nhưng không còn đại diện cho một snapshot có chính sách nhất quán.

Fallback trong bài là `baseSnapshot(false)` hoàn chỉnh:

- Checkpoint `entry`, robot tại S.
- Năng lượng 100, hồi chiêu 0.
- Bơm tắt, thùng chưa mở.
- Chìa ở K.
- Robot giữ bình tưới, túi hạt vẫn ở thùng.

Bản này được kiểm tra giống bản chính. Nó có thể làm người chơi phải thực hiện lại một phần tiến trình; đó là một kết quả cần được diễn đạt rõ, không che dưới thông báo “Tải thành công”.

Với game thật, thông báo có thể là “Không khôi phục được checkpoint mới nhất. Đã trở về lối vào của màn.” Nếu chưa được người dùng hoặc thiết kế cho phép mất phần tiến trình đó, giữ màn lựa chọn phục hồi thay vì tự áp dụng.

### 11.3. Không sửa hay xóa nguồn bị từ chối trong loader

Ví dụ không ghi tệp. Ở tầng lưu thật, đừng ghi đè bản bị lỗi bằng một cấu hình mặc định ngay khi parse thất bại. Việc đó có thể xóa mất dữ liệu còn khả năng phục hồi.

Nên có mã lỗi, slot/version và bước thất bại, tránh ghi nguyên thông tin riêng tư của người chơi vào log. Có thể giữ bản gốc theo chính sách dung lượng và quyền riêng tư; việc backup, retention và atomic file replacement thuộc một hợp đồng riêng.

Một kết quả `CONTENT_MISMATCH` không nhất thiết là “tệp hỏng”. Nó có thể là save của một phiên bản mới hơn đang được mở bằng game cũ. Thông báo lỗi nên đủ phân biệt để người chơi không vô tình xóa nhầm save.

## 12. Kiểm thử theo bất biến, không chỉ theo “load xong”

### 12.1. Kiểm thử tương đương và round-trip

Một test có giá trị:

1. Tạo snapshot hợp lệ.
2. Đảo thứ tự các mảng không có ý nghĩa thứ tự.
3. Khôi phục.
4. So sánh DTO chuẩn hóa.

Kết quả phải giống nhau. Nếu không, loader có thể đang dựa vào vị trí mảng thay cho ID.

Một test round-trip khác là khôi phục, lấy DTO, serialize rồi khôi phục vào một Restorer mới. Nhưng round-trip không tự chứng minh đúng: hai lỗi đối xứng trong serialize và deserialize vẫn có thể triệt tiêu nhau. Cần thêm các expected value cụ thể, như chìa chỉ có một owner và checkpoint C có đường ra.

### 12.2. Chèn lỗi trước và sau ranh giới

Hãy kiểm thử ít nhất ba nhóm:

- **Trước dựng tạm:** JSON sai, version lạ, vượt giới hạn, ID không biết.
- **Trong dựng tạm:** thiếu owner, nối trang bị thất bại, asset quan trọng từ chối.
- **Tại ranh giới:** ticket bị thay, context bị đổi, backend chưa sẵn sàng.

Mỗi lỗi trước commit phải giữ nguyên snapshot cũ và generation cũ. Sau commit, exception của HUD phải được báo như lỗi trình bày sau commit; không tự chạy lại toàn bộ restore như thể chưa có gì xảy ra.

Chương trình có fault injection bằng `faultAt` tại ba điểm. Vì staging chỉ dùng bộ nhớ JavaScript, đối tượng tạo cục bộ bị bỏ tham chiếu khi throw. Trong engine thật cần test cleanup từng tài nguyên đã nhận, đặc biệt listener, handle tải và instance chưa mount. Bộ đếm object trong ví dụ không chứng minh engine đã giải phóng GPU hay file handle.

### 12.3. Giới hạn và những test nên bổ sung khi mở rộng

| Mở rộng sản phẩm | Bất biến cần bổ sung | Ví dụ hồi quy |
|---|---|---|
| Nhiều nhân vật | Owner ID tồn tại, không chia sẻ instance ngoài chính sách | Cùng UID xuất hiện ở hai túi |
| Vật phẩm tiêu hao | Số lượng/tombstone khớp giao dịch | Chìa tiêu hao nhưng cửa vẫn khóa |
| Thế giới streaming | Vùng và liên kết cùng revision | Container thuộc vùng chưa mount |
| Parent transform | Local/global và parent được resolve đúng | Đổi thứ tự parent/child trong file |
| Bản nội dung mới | Di chuyển ID, kiểm tra lại quy tắc sau chuyển đổi | Checkpoint cũ bị dỡ trong level mới |
| Lưu bất đồng bộ | ACK gắn snapshot/generation, không làm sạch bản mới hơn | Lưu A xong sau lưu B |
| Nhiều người | Quyền khôi phục và authority theo phiên | Client tự tải state không được server chấp thuận |
| Audio/UI | Khôi phục không replay side effect cũ | Tải 10 lần không phát 10 phần thưởng |

Không nên thêm test bằng cách truy cập dữ liệu người chơi thật khi chỉ đang học model. Fixture nhỏ, có ID giả và expected output rõ thường giúp tìm lỗi nhanh hơn, đồng thời không làm lộ thông tin ngoài phạm vi.

## 13. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân khả dĩ | Hướng sửa và ca kiểm chứng |
|---|---|---|
| Tải lại tạo hai bình tưới | Spawn mặc định và spawn từ save cùng sở hữu một UID | Quy định full snapshot hoặc delta; tải lặp và đếm đúng một instance |
| Đồ trang bị thay đổi khi sort túi | Lưu index thay UID | Dùng stable instance ID; đảo thứ tự mảng rồi kiểm tra cùng trang bị |
| Tệp parse được nhưng robot không qua cửa | Chỉ kiểm tra cú pháp, không kiểm tra world–inventory | Kiểm tra owner/túi và đường từ checkpoint; chạy C không chìa |
| Lỗi giữa lượt tải làm mất đồ cũ | Xóa active trước khi stage sẵn sàng | Dựng riêng; chèn lỗi sau tạo vỏ và sau nối quan hệ, active phải không đổi |
| HUD nói đã tải nhưng world chưa mount | Gộp parse-ready và gameplay-ready | Tách các mốc model/assets/scene/input; chỉ xác nhận đúng mốc |
| Yêu cầu cũ thắng yêu cầu mới | Callback không kiểm tra ticket/context | Tải A rồi B; cho A hoàn tất muộn, chỉ B được công bố |
| Nhấn Tải xong robot tương tác ngay | Mang trạng thái phím giữ sang scene mới | Neutral barrier; test nút còn giữ không mở cửa cho đến khi nhả |
| Hồi chiêu mất hoặc kéo dài bất thường | Dùng deadline tick của lượt trước | Lưu lượng còn lại; quy đổi vào đồng hồ mới có chủ đích |
| Nhiệm vụ được thưởng thêm sau load | Restore phát lại `ItemPickedUp` như gameplay | UI đọc snapshot; thông báo `Restored` riêng, không gọi hàm thưởng |
| Loader báo thất bại dù state đã đổi | Exception của observer được coi là lỗi commit | Gọi observer sau commit, cô lập lỗi và ghi receipt trước thông báo |
| Vị trí hợp lệ nhưng collider chặn | Dữ liệu/đồ thị không phản ánh scene vật lý cuối | Kiểm tra adapter sau mount; chưa mở mô phỏng khi collider chưa khớp |
| Trở lại checkpoint làm mất chìa | World và inventory lấy từ hai thời điểm | Snapshot có ranh giới chung; kiểm tra phục hồi cả bộ và đường tiếp tục |
| Không biết nên tạo lại vật thể vắng mặt | Format trộn default với “đã tiêu hao” | Dùng tombstone/delta rõ hoặc full snapshot; không đoán từ sự vắng mặt |
| Fallback cũng khiến mắc kẹt | Bản dự phòng không qua validator | Validate fallback như nguồn chính; lỗi thì giữ màn phục hồi, không xuất state |
| Tải khác profile nhưng dữ liệu trông đúng | Không kiểm tra scope của bản lưu | Ràng profile/level/variant trước dựng tạm; test ID hợp lệ nhưng sai scope |
| “Không rò rỉ” chỉ dựa vào số node ổn định | Đếm object logic thay vì theo dõi tài nguyên thực | Đo listener/handle/heap theo engine, không suy quá mức từ sổ sách model |

## 14. Bài thực hành

Mỗi bài dưới độc lập, trừ khi đề nói khác. `baseSnapshot(true)` và `baseSnapshot(false)` là các hàm trong khối mã mục 7; mọi dữ liệu đều giả trong trò chơi. Có thể thêm kiểm thử ở cuối cùng tệp JavaScript, nơi các hàm và lớp vẫn ở cùng phạm vi.

### Bài 1. Nối lại đúng dù thứ tự thay đổi

Tạo `s = baseSnapshot(true)`, đảo `s.items` và đảo `s.player.inventory`. Tạo Restorer mới, gọi `begin`, `prepare` rồi `commit`.

Hãy ghi:

- Danh sách inventory chuẩn hóa.
- UID của trang bị.
- Vị trí, năng lượng và hồi chiêu.
- Số active object.
- Trạng thái input ngay sau commit và sau khi gọi `rearm(0, false)`.

Giải thích vì sao không cần tạo một bình tưới khác để “gắn vào tay”.

### Bài 2. Ba biến thể hỏng khác nhau

Mỗi biến thể bắt đầu từ bản mới của `baseSnapshot(true)` và Restorer đang có một active snapshot hợp lệ.

- A: chỉ xóa `key-garden` khỏi `player.inventory`, không sửa owner.
- B: xóa chìa khỏi inventory, đồng thời đổi owner của chìa thành `world:K`; robot và checkpoint vẫn C.
- C: bắt đầu từ `baseSnapshot(false)`, giữ robot tại S nhưng đặt checkpoint thành C.

Dự đoán mã lỗi chính xác. Trong mỗi trường hợp, generation và active snapshot có thay đổi không? Có nên tự chạy một lần nhặt chìa để sửa lỗi B không?

### Bài 3. Lượt cũ và backend từ chối

Tạo Restorer mới và commit một `baseSnapshot(true)`, nên generation hiện tại là 1. Sau đó:

1. `a = begin()`, prepare bản `baseSnapshot(false)`.
2. `b = begin()`.
3. `commit(a)`.
4. Prepare `baseSnapshot(true)` bằng ticket b.
5. `commit(b, false)`.
6. `commit(b, true)`.
7. `rearm(0, true)`, rồi `rearm(0, false)`.

Ghi status ở bước 3, 5, 6, generation sau từng commit và hai giá trị rearm. Vì sao `BACKEND_REFUSED` không có nghĩa đã quay về lối vào?

### Bài 4. Sức chứa và tính hợp lệ trang bị

Tạo `baseSnapshot(true)`, đổi owner của `seed-bag` sang `player:robot-1` và thêm UID đó vào inventory.

- A: đặt count túi hạt là 7.
- B: đặt count là 8.
- C: dùng count 7 nhưng đổi `equipped` thành `seed-bag`.

Ba ca độc lập. Tính trọng lượng và dự đoán prepare thành công hay mã lỗi. Sau đó giải thích vì sao count 0 không phải cách biểu diễn “đã dùng hết” trong format hiện tại.

### Bài 5. Phục hồi rõ ràng thay vì vá ngầm

Tạo một active snapshot hợp lệ từ `baseSnapshot(true)`. Tạo nguồn chính bằng `baseSnapshot(false)`, đổi `player.at` thành C và checkpoint thành C. Nguồn dự phòng là `baseSnapshot(false)` nguyên vẹn.

- A: gọi `restoreWithFallback` mà không truyền `allowFallback=true`.
- B: dùng ticket mới, gọi với `allowFallback=true`.
- C: lặp ở Restorer mới đang active hợp lệ, gọi với `allowFallback=true`; nguồn chính như trên nhưng nguồn dự phòng đã bị xóa một item trong mảng.

Dự đoán status, lý do và vị trí/năng lượng/key owner sau mỗi ca. Nêu thông báo phù hợp cho ca B, không hứa giữ được checkpoint lỗi.

### Bài 6. Thông báo sau commit và ranh giới hủy

Tạo Restorer mới, tải `baseSnapshot(true)` thành active. Sau đó mới đăng ký hai observer:

- Observer 1 tăng một biến `notices`.
- Observer 2 luôn ném exception.

Tạo ticket x, prepare fallback hợp lệ, rồi cancel x và thử commit x. Sau đó tạo ticket y, prepare cùng fallback và commit y một lần; gọi commit y lần nữa.

Ghi số notices, observerErrors, generation, vị trí cuối và inputEnabled. Cuối cùng, đề xuất một kiểm thử riêng cho observer tự gọi `begin()` trong lúc nhận receipt; receipt vừa nhận còn nói được điều gì, và không nên suy ra điều gì?

<details>
<summary>Đối chiếu bài tập</summary>

**Bài 1.** Inventory là `["key-garden", "watering-can"]`; equipped là `watering-can`; robot tại C, năng lượng 75, hồi chiêu còn 12 tick. Có 13 active object theo sổ sách model. Input false ngay sau commit, rồi true khi rearm nhận trục 0 và nút tương tác false. Trang bị phải trỏ đến cùng instance đã nằm trong túi, không tạo một bản sao để biểu diễn sở hữu; phần hình ảnh cầm trên tay do adapter tạo theo cùng UID.

**Bài 2.**

| Ca | Mã lỗi | Lý do |
|---|---|---|
| A | `OWNER_BAG_MISMATCH` | Owner còn nói chìa thuộc robot, danh sách túi không còn nói vậy |
| B | `CURRENT_SOFTLOCK` | Hai biểu diễn sở hữu đã khớp nhưng C không có đường lấy lại chìa |
| C | `CHECKPOINT_SOFTLOCK` | Vị trí S còn đi lấy chìa được, nhưng checkpoint C với cùng bộ đồ không thể tiếp tục |

Các ca đều không đổi active hoặc generation. Yêu cầu còn pending sau từ chối nên người gọi cần hủy hoặc chọn nhánh phục hồi. Không tự phát sự kiện nhặt chìa: làm vậy có thể thêm thưởng và giả mạo tiến trình. Nếu thiết kế cho phép di chuyển về điểm an toàn, hãy đặt tên chính sách đó và kiểm tra cả bộ state, không ngụy trang thành khôi phục nguyên trạng.

**Bài 3.** Bước 3 trả `STALE`, generation vẫn 1. Bước 5 trả `BACKEND_REFUSED`, generation vẫn 1 và active vẫn C có chìa. Bước 6 trả `RESTORED`, generation thành 2; nguồn đã chuẩn bị cho b là bản C có chìa, không phải fallback mà a từng chuẩn bị. Hai lệnh rearm lần lượt false và true. Bắt đầu b đã bỏ staging của a; backend từ chối không tự commit hay tự chuyển sang nguồn khác.

**Bài 4.** Ca A nặng `1 + 4 + 7 × 2 = 19`, có ba UID nên prepare được. Ca B nặng 21, trả `BAG_WEIGHT`. Ca C nặng 19 nhưng định nghĩa `seedBag` không cho trang bị, trả `EQUIPMENT_INVALID`. Count 0 vi phạm miền 1–8 của item; format này yêu cầu ba instance luôn tồn tại. Muốn biểu diễn vật phẩm đã hết, phải đổi hợp đồng hiện hữu/tombstone hoặc quy tắc số lượng có phiên bản, không lén dùng giá trị ngoài miền.

**Bài 5.**

- A trả `REJECTED` với `CURRENT_SOFTLOCK`; active cũ vẫn ở C, năng lượng 75, chìa thuộc robot.
- B trả `RESTORED_FALLBACK` kèm `primaryReason: CURRENT_SOFTLOCK`. Active mới ở S, năng lượng 100, hồi chiêu 0, chìa có owner `world:K`, bơm tắt và thùng chưa mở. Thông báo phù hợp là “Checkpoint mới nhất không khôi phục được; đang tiếp tục từ lối vào của màn”.
- C trả `REJECTED` với `reason: ITEM_SET` và `primaryReason: CURRENT_SOFTLOCK`. Active hợp lệ trước đó được giữ nguyên; không công bố một phần fallback. Nếu cần tiếp tục ván cũ, hủy yêu cầu rồi qua neutral barrier.

Bài không yêu cầu hoặc thực hiện xóa/ghi đè bất kỳ tệp nguồn nào.

**Bài 6.** Cancel x xong thì commit x trả `STALE`, không thông báo. Commit y thành công một lần, lần thứ hai `STALE`. Kết quả là `notices=1`, `observerErrors=1`, generation 2, robot ở S và inputEnabled false vì chưa rearm. Exception observer xảy ra sau công bố và không rollback model.

Với test reentrant, cho observer gọi `begin()` một lần khi nhận receipt của y. Receipt y vẫn xác nhận generation đó đã được công bố. Nhưng sau khi observer chạy, bộ điều phối có thể đã pending yêu cầu mới, nên không được suy rằng hiện tại input đang bật hay ứng dụng còn ở màn vừa công bố. Dùng trạng thái hiện hành để quyết định UI, không biến receipt lịch sử thành một ảnh chụp vĩnh viễn của phase hiện tại.

</details>

## 15. Câu hỏi tự kiểm tra

Hãy tự trả lời, không nhìn xuống phần gợi ý trước:

1. Tại sao JSON hợp cú pháp vẫn có thể tạo một checkpoint không tiếp tục được?
2. `definition ID`, `instance UID` và con trỏ runtime khác nhau ở đâu?
3. Tại sao cần dựng vỏ rồi mới nối tham chiếu, thay vì đòi mảng phải đúng thứ tự?
4. Sau restore, vì sao không nên phát lại mọi sự kiện nhặt đồ?
5. Trường hợp nào active snapshot không đổi nhưng input vẫn đang khóa?
6. Một observer ném exception sau commit có nên khiến loader tự tải lại không?
7. Vì sao `savedTick=120` không đủ để dùng lại deadline 132 trong lượt mới?
8. Test “13 object sau 200 lần load” chứng minh được gì và không chứng minh được gì?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Cú pháp không biết luật sở hữu, quan hệ cửa–chìa hoặc đồ thị đường đi. Phải kiểm tra kiểu, tham chiếu và quy tắc toàn cục, gồm vị trí hiện tại lẫn checkpoint.
2. Definition ID chọn loại và quy tắc chung; UID chọn một instance tiến trình; con trỏ chỉ trỏ đến object của lần chạy hiện tại. Loader resolve UID thành con trỏ mới.
3. Owner hoặc trang bị có thể xuất hiện ở cuối dữ liệu, và các quan hệ có thể có vòng. Hai lượt cho phép kiểm tra trùng ID trước và nối chéo sau.
4. Snapshot nói sự thật hiện tại, không nói người chơi vừa thực hiện một hành động mới. Replay event nhặt có thể lặp phần thưởng, cue và nhiệm vụ.
5. Trong lúc pending, sau prepare bị từ chối hoặc sau cancel chưa rearm, model cũ có thể vẫn nguyên. Khôi phục data và quyền nhận input là hai điều kiện khác nhau.
6. Không. Commit đã xảy ra; cần cô lập lỗi trình bày và cho observer đọc lại snapshot. Tự tải lại có thể nhân đôi side effect.
7. Đồng hồ lượt mới có gốc khác. Bài lưu lượng còn lại 12 tick rồi giao cho clock mô phỏng mới; không hỗ trợ thời gian offline.
8. Nó xác nhận số tham chiếu model đang được bộ điều phối giữ có giới hạn theo thiết kế và không cộng dồn instance logic qua các lượt đó. Nó không đo heap, handle, listener bên ngoài, tài nguyên GPU hoặc tính ổn định của một engine thật.

</details>

## 16. Checklist nghiệm thu

Trước khi coi phần tích hợp của riêng mình là sẵn sàng, đối chiếu từng điều kiện với fixture và bằng chứng tương ứng:

- [ ] Lập bảng chỉ rõ dữ liệu giữ lại, dữ liệu đặt lại và trường suy ra; snapshot không chứa handle hay observer runtime.
- [ ] Đảo thứ tự mảng rồi khôi phục; UID vẫn duy nhất và trang bị không đổi instance.
- [ ] Kiểm tra đối chiếu owner/túi/trang bị; fixture thiếu hoặc trùng UID bị từ chối mà không đổi active.
- [ ] Khôi phục world và inventory từ cùng snapshot; không ghép chìa của lượt này với cửa của lượt khác.
- [ ] Chạy riêng ca C có chìa, C không chìa và S không chìa với checkpoint C; kết quả phân biệt đúng trạng thái hợp lệ, CURRENT_SOFTLOCK và CHECKPOINT_SOFTLOCK.
- [ ] Xác nhận staging chưa kích hoạt input, nhiệm vụ, thưởng hay autosave trước công bố.
- [ ] Chèn lỗi trước vỏ, sau vỏ và sau nối quan hệ; active và generation cũ giữ nguyên, staging được bỏ.
- [ ] Cho yêu cầu A hoàn tất sau B và đổi context trước callback; ticket cũ không lấy lại quyền công bố hoặc bật input.
- [ ] Xác định và kiểm thử mốc adapter thật sẵn sàng, bao gồm collider/asset cần thiết, thay vì lấy parse-ready làm gameplay-ready.
- [ ] Tải lặp cùng snapshot; không replay thưởng hay sự kiện nhặt, và phải nhả input trước khi tiếp tục.
- [ ] Kiểm tra cả fallback; chỉ áp dụng khi được cho phép rõ ràng, báo mất tiến trình đúng mức và giữ state cũ nếu fallback cũng lỗi.
- [ ] Ghi riêng kết quả model và bằng chứng engine, lưu bền, tài nguyên thực, thiết bị và người chơi; chưa thử thì đánh dấu chưa xác minh.

## 17. Tài liệu tham khảo

Các nguồn dưới đây được mở đối chiếu khi biên soạn. Chương trình nhà kính, schema, giới hạn và bài tập là ví dụ tự xây dựng. Khóa phiên bản engine/runtime của dự án trước khi áp dụng API; đường `stable` có thể đổi theo thời gian.

1. [Godot — Saving games](https://docs.godotengine.org/en/stable/tutorials/io/saving_games.html): ví dụ xác định đối tượng bền, serialize và khôi phục. Bài này dùng stable UID và staging riêng; không xem tutorial là bảo đảm giao dịch hoặc chống mất điện.
2. [Godot — Node](https://docs.godotengine.org/en/stable/classes/class_node.html): thứ tự vòng đời vào cây/sẵn sàng và xử lý node. Dùng để thiết kế hàng rào khởi tạo trong lớp của ứng dụng, không giả định tắt hiển thị sẽ tắt mọi side effect.
3. [Godot — PackedScene](https://docs.godotengine.org/en/stable/classes/class_packedscene.html): tạo instance và vai trò ownership khi pack scene. Snapshot domain của bài không phải bản sao nguyên scene hay một minh chứng đã chạy `PackedScene`.
4. [Godot — Using SceneTree](https://docs.godotengine.org/en/stable/tutorials/scripting/scene_tree.html): bối cảnh scene trở thành active trong cây. Hợp đồng prepare/commit của bài nằm ở tầng ứng dụng.
5. [ECMAScript — JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse): ngữ nghĩa parse JSON. Kiểm tra schema, scope, ID và khả năng tiếp tục là logic bổ sung của ví dụ, không do parser cung cấp.
6. [ECMAScript — Object.freeze](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.freeze): ngữ nghĩa đóng băng object. Hàm đóng băng sâu ở ví dụ chỉ dùng với cây DTO đã kiểm tra; không biến mọi cấu trúc JavaScript thành immutable collection.
7. [Node.js — Assert](https://nodejs.org/api/assert.html): API assertion dùng để kiểm tra expected value và bất biến. Số kiểm tra thành công không thay thế kiểm thử engine, thiết bị, crash recovery hoặc người chơi.
