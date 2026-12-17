# Làm việc với scene, prefab hoặc mẫu đối tượng tương đương

> **Trọng tâm bài học:** phân biệt nguồn mẫu, giá trị ghi đè và trạng thái riêng của từng bản thể để tái sử dụng nội dung có thể kiểm chứng. **Nguyên tắc cốt lõi:** sửa đúng cấp định nghĩa, chốt cấu hình theo vòng đời và để luật xác nhận kết quả; cây hình ảnh hoặc một callback cũ không được tự quyết định lại điểm của phiên.

Một màn có mười gói hạt không nên được xây bằng mười lần ráp lại hình ảnh, vùng tương tác và hành vi nhặt. Tuy vậy, dùng chung một mẫu cũng không có nghĩa mười gói phải dùng chung biến `collected`. Kỹ năng làm việc với scene và prefab nằm ở việc xác định **phần được tái sử dụng, phần được ghi đè có chủ đích và phần chỉ tồn tại trong một lần chạy**.

Bài học dùng một màn thu thập nhỏ để nối thao tác trong trình biên tập với hợp đồng của mã. Các quyết định về giới hạn tương tác và điểm thưởng là giả định riêng phục vụ học tập, không phải khuyến nghị cân bằng cho mọi game. Mục tiêu là tạo được mẫu có thể đặt ở nhiều màn, kiểm tra sự lan truyền của thay đổi và tránh làm hỏng các bản thể đang chơi.

## Mục tiêu học tập

- Phân biệt tài nguyên mẫu, bản thể trong bố cục, bản thể lúc chạy và trạng thái lưu của một ván.
- Chọn ranh giới scene hoặc prefab theo chức năng, quyền sở hữu và cách kiểm tra độc lập.
- Giải thích thứ tự ưu tiên giữa mặc định của mẫu, biến thể và ghi đè của một bản đặt.
- Tổ chức mẫu lồng nhau mà không buộc nó tìm các đối tượng bên ngoài bằng đường dẫn cố định.
- Kiểm chứng một thay đổi ở mẫu bằng nhiều bản thể, ca ghi đè và một lần chạy mới.

## 1. Bốn lớp dễ bị gọi chung là “đối tượng”

### 1.1. Tài nguyên mẫu và bản thể không phải cùng một thứ

Hãy coi một mẫu là **định nghĩa có thể tái sử dụng**. Định nghĩa mô tả thành phần và giá trị khởi đầu cần để tạo một nhóm đối tượng. Bản thể là một lần sử dụng định nghĩa đó, có vị trí và trạng thái riêng trong bối cảnh cụ thể.

| Lớp | Ví dụ trong màn thu thập | Ai thường sửa? | Điều không được suy ra |
| --- | --- | --- | --- |
| Tài nguyên mẫu | `SeedPacket` gồm hình, vùng nhặt, gợi ý và hành vi | Người phụ trách mẫu | Sửa nó không đồng nghĩa đã sửa một bản game được phát hành |
| Bố cục đã lưu | Đặt `SeedPacket` tại A, B; đặt biến thể xanh tại C | Người dựng màn | Tên hiển thị của node không mặc nhiên là ID lưu ván bền vững |
| Bản thể lúc chạy | Gói tại A đang hiện, gói tại B đã nhặt | Mã của phiên chơi | Thay đổi lúc chạy không tự trở thành thay đổi của tài nguyên mẫu |
| Dữ liệu lưu ván | Phiên 12 đã nhận các ID A và B | Hệ thống lưu/khôi phục | Không nên lưu địa chỉ bộ nhớ của node để nhận diện vật phẩm |

Từ “scene” còn phụ thuộc công cụ. Một scene trong Godot là một cây node đã lưu và cũng có thể trở thành bộ phận của scene khác. Trong Unity, scene dùng để tổ chức nội dung, còn prefab là tài nguyên mẫu cho một hệ GameObject. Vì vậy, không thể dịch mọi chỗ có chữ scene thành “màn chơi”. Một thanh máu hoặc cánh cửa cũng có thể được tổ chức thành scene tái sử dụng trong Godot. [Godot: Nodes and Scenes](https://docs.godotengine.org/en/stable/getting_started/step_by_step/nodes_and_scenes.html), [Unity 6.0: Prefabs](https://docs.unity3d.com/6000.0/Documentation/Manual/Prefabs.html).

### 1.2. Bản thể độc lập vẫn có thể tham chiếu tài nguyên chung

Hai gói hạt có thể có hai biến `collected` độc lập, nhưng cùng dùng một texture. Điều này có lợi vì ảnh không cần được nhân bản chỉ để đặt thêm một gói. Vấn đề xuất hiện khi mã coi một tài nguyên dùng chung có thể sửa đổi như dữ liệu riêng của từng bản thể.

Quy tắc thiết kế cho ví dụ này:

- Hình nguồn và định nghĩa kiểu gói là dữ liệu dùng chung, chỉ đọc khi ván đang chạy.
- Vị trí, đã nhặt hay chưa và ID của bản đặt thuộc từng bản thể.
- Điểm tổng thuộc phiên hoặc màn, không thuộc texture và không nằm trong biến dùng chung của mẫu.
- Nếu cần thay đổi một tài nguyên riêng cho một bản thể, phải chọn rõ cơ chế tạo bản riêng của công cụ; không mặc định mọi cấp dữ liệu đều đã được sao chép.

Trong Godot, việc tạo các node từ một scene không làm mọi resource mà chúng tham chiếu tự trở thành bản riêng. Hãy kiểm tra cơ chế chia sẻ, tạo bản riêng và phạm vi của resource theo loại dữ liệu thực tế. Không dùng một lần đổi màu thành công để kết luận mọi vật liệu, hình hoặc cấu hình khác cũng có cùng cách sở hữu. [Godot: Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html).

## 2. Chọn ranh giới mẫu trước khi kéo thả

### 2.1. Một gói hạt là một trách nhiệm có thể nghiệm thu

Một cấu trúc dự kiến cho game 2D:

```text
Level
├── Player
├── Pickups
│   ├── PacketA : SeedPacket
│   ├── PacketB : SeedPacket
│   └── PacketC : BlueSeedPacket
└── HUD

SeedPacket (mẫu tái sử dụng)
├── Visual
├── InteractionArea
└── Hint : InteractionHint (mẫu lồng)
```

`SeedPacket` chịu trách nhiệm mô tả đối tượng nhặt và phát ra kết quả tương tác theo hợp đồng. `Level` biết cách cộng điểm vào phiên. `HUD` trình bày điểm đã được phiên xác nhận. Gói hạt không cần biết nó nằm dưới `Level/Pickups` hay trong một căn phòng kiểm tra.

Các câu hỏi giúp chọn ranh giới:

1. Nhóm thành phần này có cùng mục đích nhìn từ phía người chơi không?
2. Có thể đặt một bản vào màn kiểm tra tối giản rồi quan sát hành vi không?
3. Ai tạo và ai hủy nó? Khi root bị gỡ, phần nào phải đi theo?
4. Đâu là dữ liệu bên ngoài cần được cung cấp khi khởi tạo?
5. Một người sửa mẫu có thể mô tả phạm vi ảnh hưởng của thay đổi không?

Không nhất thiết tạo một prefab riêng cho mọi node chỉ vì có thể. Một nhánh chỉ có ý nghĩa bên trong gói hạt có thể để nguyên trong gói. Ngược lại, `InteractionHint` đáng tách nếu nhiều loại đối tượng cần cùng quy ước chữ, phím nhắc và trạng thái hiển thị.

### 2.2. Quan hệ chứa khác với quan hệ nghiệp vụ

Cây cha–con có thể điều khiển biến đổi, hoạt động hoặc vòng đời tùy engine và loại node. Nó không tự quyết định ai là nguồn sự thật của điểm. Một `HUD` là con của màn không có nghĩa `HUD` được tự cấp phần thưởng.

Trong mô hình của bài:

- Hủy một gói khiến gợi ý bên trong không còn tồn tại.
- Hủy một gói không hủy texture chung mà gói khác vẫn cần.
- Nhặt một gói là thay đổi nghiệp vụ trước; hiệu ứng biến mất phản ánh kết quả đó.
- Chuyển màn kết thúc quyền nhận tương tác của phiên cũ, kể cả khi một callback hình ảnh còn đến muộn.

Các chính sách này phải được chuyển thành mã hoặc cấu hình. Không chỉ vẽ cây rồi cho rằng chúng đã được thực thi.

### 2.3. Mẫu nên phụ thuộc vào một giao diện nhỏ

Một gói nhặt dùng đường dẫn kiểu `../../HUD/ScoreLabel` có thể hoạt động trong màn đầu nhưng hỏng ngay khi thêm một node `Rooms`. Đây là phụ thuộc vào cách bố trí bên ngoài, không phải nhu cầu nội tại của gói.

Thay vào đó, thiết kế một kết quả hoặc tín hiệu như:

```text
Collected {
  instance_id: "packet-a",
  amount: 1
}
```

Bối cảnh bên ngoài tiếp nhận kết quả rồi cập nhật phần nó sở hữu. Nếu gói phải gọi một dịch vụ, bối cảnh cung cấp đúng giao diện đó qua bước cấu hình. Việc phát tín hiệu không tự bảo đảm chống xử lý trùng; quyền nhận thưởng vẫn phải được bảo vệ bởi trạng thái của luật. Tài liệu tổ chức scene của Godot cũng nhấn mạnh tránh buộc scene con biết chi tiết môi trường sử dụng. [Godot: Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html).

## 3. Hiểu mẫu gốc, biến thể và ghi đè

### 3.1. Ba lý do khác nhau để thay một giá trị

Giả sử mẫu gốc có `value = 1`, `radius = 0.75`.

| Nhu cầu | Nơi sửa phù hợp trong ví dụ | Lý do |
| --- | --- | --- |
| Mọi gói tiêu chuẩn cần vùng tương tác lớn hơn | Mẫu gốc | Đây là mặc định chung |
| Mọi gói xanh đều cho 2 điểm | Một biến thể hoặc cấu hình kiểu xanh | Khác biệt có tên, lặp lại ở nhiều nơi |
| Một gói duy nhất ở góc hẹp cần `radius = 0.4` | Ghi đè trên bản đặt đó | Ngoại lệ thuộc bố cục cụ thể |
| Người chơi vừa nhặt gói A | Trạng thái của A trong phiên | Không phải chỉnh thiết kế mẫu |
| Gói B có vị trí khác gói A | Dữ liệu đặt trong màn | Không cần một mẫu mới chỉ vì vị trí khác |

Một biến thể có ích khi nó biểu đạt một loại nội dung được nhóm công nhận. Một ghi đè đơn lẻ có ích khi nó ghi lại một ngoại lệ cục bộ. Sao chép cả mẫu rồi sửa vài số có thể làm mất quan hệ cập nhật giữa các bản. Ngược lại, tạo chuỗi biến thể quá sâu khiến người đọc phải lần nhiều lớp để giải thích một giá trị.

Unity có hệ Prefab Variant kế thừa từ mẫu cơ sở, với ghi đè của biến thể được ưu tiên hơn giá trị cơ sở. Cần phân biệt tài nguyên biến thể đó với một instance chỉ có vài thay đổi trong một scene. [Unity 6.0: Prefab Variants](https://docs.unity3d.com/6000.0/Documentation/Manual/PrefabVariants.html).

### 3.2. Giá trị có hiệu lực khác với giá trị nhìn thấy ở mẫu gốc

Trong mô hình giảng dạy của bài:

```text
Giá trị có hiệu lực = mặc định gốc
                    → thay bằng giá trị của biến thể nếu có
                    → thay bằng ghi đè bản đặt nếu có
```

Ví dụ trước và sau khi đổi mẫu gốc:

| Bản đặt | Nguồn | Ghi đè riêng | Trước: value/radius | Sau khi gốc thành value=3, radius=1.25 |
| --- | --- | --- | --- | --- |
| A | Gốc | Không | 1 / 0.75 | 3 / 1.25 |
| B | Gốc | Không | 1 / 0.75 | 3 / 1.25 |
| C | Xanh | Không | 2 / 0.75 | 2 / 1.25 |
| D | Gốc | radius=0.4 | 1 / 0.4 | 3 / 0.4 |

Nếu D không tăng radius, điều đầu tiên cần kiểm tra là ghi đè của D, không phải kết luận cơ chế mẫu đã hỏng. Cũng không nên xóa mọi ghi đè để “sửa nhanh”: vị trí và ngoại lệ đã được thiết kế có thể bị mất.

Trong Unity, thao tác sửa một instance có thể tạo ghi đè ở thuộc tính hoặc cấu trúc thành phần. Trước khi đưa thay đổi về nguồn, hãy xem đúng giá trị, đúng đối tượng và đúng cấp nguồn nhận thay đổi. Không dùng thao tác áp dụng tất cả chỉ để chốt một vị trí thử tạm. [Unity 6.0: Prefab Instance Overrides](https://docs.unity3d.com/6000.0/Documentation/Manual/PrefabInstanceOverrides.html).

### 3.3. Phân biệt ba thao tác khi nghiệm thu

- **Sửa nguồn:** thay đổi mặc định hoặc cấu trúc được chia sẻ theo quan hệ nguồn của công cụ.
- **Giữ ghi đè:** chấp nhận rằng bản đặt này khác nguồn ở một tập thuộc tính đã biết.
- **Bỏ ghi đè:** đưa bản đặt trở lại theo giá trị của nguồn tương ứng.

Khi một thay đổi ban đầu được thử trên instance, việc đưa nó về nguồn là một quyết định phạm vi. Câu hỏi không phải “đã chạy được chưa?” mà là “giá trị này có đúng cho toàn bộ người dùng của nguồn đó không?”.

Các engine không có cùng tên nút, cùng loại ghi đè hoặc cùng chính sách đồng bộ. Quy tắc hợp nhất trong chương trình Node bên dưới là do bài học định nghĩa, không phải bộ thực thi định dạng prefab của Unity hay `.tscn` của Godot.

## 4. Quy trình thao tác và kiểm tra trong trình biên tập

### 4.1. Thử mẫu trong bối cảnh tối giản

Với Godot, có thể bắt đầu bằng một scene gói nhặt có root phù hợp mục đích tương tác, nhánh hình ảnh và nhánh nhắc. Lưu scene đó, đặt ít nhất hai instance trong một scene kiểm tra, rồi thử sửa mặc định ở scene nguồn và sửa một thuộc tính trên riêng một instance. Ghi lại bản nào phải thay đổi và bản nào phải giữ ngoại lệ. Tài liệu chính thức mô tả rõ sự khác nhau giữa sửa nguồn và ghi đè thuộc tính của instance. [Godot: Creating instances](https://docs.godotengine.org/en/stable/getting_started/step_by_step/instancing.html).

Với Unity, thực hiện phép thử tương đương bằng một prefab tài nguyên và các instance của nó trong scene. Chọn đúng tài nguyên hoặc đúng instance trước khi sửa. Nếu dự án cần một loại gói xanh dùng lặp lại, đánh giá biến thể thay vì để hàng chục ngoại lệ giống nhau nằm rải rác.

Một chuỗi thao tác độc lập với tên menu:

1. Ghi phiên bản engine, dự án kiểm tra và nguồn mẫu đang dùng.
2. Ráp một đối tượng có hành vi tối thiểu, đặt tên nội bộ dễ nhận biết.
3. Lưu hoặc tạo tài nguyên mẫu theo cơ chế của engine.
4. Đặt hai bản trong màn kiểm tra, không chỉ nhân đôi hình trang trí.
5. Thay trạng thái một bản khi chạy; kiểm tra bản kia không bị đổi theo.
6. Thử một thay đổi nguồn và một ghi đè cục bộ, sau đó kiểm tra cả hai.
7. Đóng phiên, mở lại và xác nhận những giá trị thiết kế đã được lưu đúng nơi.
8. Chạy từ điểm bắt đầu của dự án, không chỉ từ màn kiểm tra đang mở.

Bước cuối bắt lỗi thiếu dịch vụ khởi tạo, thiếu kết nối sự kiện hoặc chạy nhầm scene. Mẫu chạy được trong màn tích hợp nhưng không chạy được ở màn tối giản cũng cần giải thích: nó có một phụ thuộc hợp lệ đã khai báo, hay có một phụ thuộc ẩn chưa được cung cấp?

### 4.2. Cấu hình trước thời điểm bắt đầu hành vi

Khi tạo bản thể bằng mã, hãy xác định thứ tự:

```mermaid
flowchart TD
    A["Đọc định nghĩa mẫu"] --> B["Giải nguồn và biến thể"]
    B --> C["Áp ghi đè bản đặt"]
    C --> D["Kiểm tra cấu hình và phụ thuộc"]
    D --> E["Tạo trạng thái riêng cho từng bản thể"]
    E --> F["Gắn vào bối cảnh và bắt đầu hoạt động"]
    F --> G["Nhận tương tác và xác nhận kết quả"]
    G --> H["Trình bày rồi kết thúc vòng đời"]
    D --> I["Báo lỗi trước khi kích hoạt nếu cấu hình sai"]
```

Sơ đồ là hợp đồng của ví dụ, không quy định mọi engine gọi callback cùng thứ tự. Chẳng hạn, khi dùng Godot, việc tạo một cây từ `PackedScene` và việc thêm cây đó vào cây scene đang chạy là hai bước cần phân biệt; callback vào cây và sẵn sàng có thứ tự được API quy định. Nếu `_ready()` cần ID hoặc dịch vụ, đừng gán những dữ liệu đó sau một thao tác đã khiến `_ready()` chạy. [Godot: PackedScene](https://docs.godotengine.org/en/stable/classes/class_packedscene.html), [Godot: Node](https://docs.godotengine.org/en/stable/classes/class_node.html).

Thứ tự phù hợp còn tùy API: một thao tác tạo có thể đồng thời kích hoạt đối tượng, còn một thao tác khác cho phép cấu hình trước. Hãy xác minh trên công cụ của dự án, thay vì chép máy móc thứ tự của ví dụ trung lập.

### 4.3. Mẫu lồng nhau cần hợp đồng ở điểm nối

Một `InteractionHint` lồng trong `SeedPacket` có thể chứa chữ và cách trình bày riêng, trong khi gói nhặt chỉ yêu cầu “hiện nhắc” hoặc “ẩn nhắc”. Mẫu cha không nên tự sửa mọi thành phần nội bộ của mẫu con ở nhiều chỗ.

Unity hỗ trợ nested prefab mà mẫu lồng vẫn giữ liên kết tới tài nguyên nguồn riêng. Vì vậy, sửa nhánh con trong ngữ cảnh mẫu cha cần kiểm tra đúng cấp ghi đè, không mặc định đó là sửa nguồn con cho toàn dự án. [Unity 6.0: Nested Prefabs](https://docs.unity3d.com/6000.0/Documentation/Manual/NestedPrefabs.html).

Trong thiết kế của bài, đồ thị phụ thuộc mẫu phải không có chu trình. `Gói → Gợi ý` là hợp lệ. `Gói → Gợi ý → Gói` không thể mở rộng thành một cây hữu hạn. Không nhầm chu trình này với hai đối tượng đang chạy gửi sự kiện qua lại; đó là một loại quan hệ khác với việc chứa định nghĩa mẫu.

## 5. Ví dụ hoàn chỉnh: thư viện mẫu cho màn “Vườn gói hạt”

### 5.1. Đặc tả đầu vào và giới hạn minh họa

Sản phẩm dưới đây là một chương trình Node.js tự chứa. Nó mô phỏng **giải mẫu, tạo cây, ghi đè và trạng thái độc lập**, không tải prefab thật, không mở editor và không thực thi vật lý của engine. Mục đích là biến các quyết định vốn khó nhìn trong Inspector thành dữ kiện và kiểm tra tự động.

Màn có bốn gói:

- A và B dùng mẫu tiêu chuẩn: mỗi gói cho 1 điểm, bán kính nhặt 0.75 đơn vị.
- C dùng biến thể xanh: cho 2 điểm và kế thừa bán kính gốc.
- D dùng mẫu tiêu chuẩn nhưng ghi đè bán kính thành 0.4.
- Mỗi gói có một instance riêng của mẫu gợi ý, cùng khởi đầu với chữ “Nhặt”.
- Khoảng cách được tính giữa vị trí người chơi và tâm gói trong cùng không gian 2D. Mỗi tọa độ nằm trong đoạn từ −1000 đến 1000. Chạm biên bán kính được nhận; mẫu dùng thêm dung sai `1e-9` đơn vị để xử lý sai số số thực ở biên trong miền nhỏ này. Đây là chính sách của bài, không phải hằng số phù hợp cho mọi kích thước thế giới.
- Một gói chỉ cấp điểm một lần trong một phiên. Gửi lại tương tác không cấp thêm điểm.
- Cấu hình được chốt lúc tạo World. Thư viện mẫu thay đổi không tự cập nhật World đang chạy; tạo World mới để kiểm tra cấu hình mới.
- Các thuộc tính mẫu là dữ liệu cấu hình, không bao gồm `collected`. ID của bản đặt do bố cục cung cấp, không sinh từ chỉ số mảng.

Biểu diễn nguồn:

```text
hint
  kind=label, text="Nhặt"
packet
  kind=pickup, value=1, radius=0.75
  child slot=hint → hint
blue
  base=packet, value=2, label="Gói xanh"

layout
  a → packet tại (0, 0)
  b → packet tại (2, 0)
  c → blue   tại (4, 0)
  d → packet tại (6, 0), override radius=0.4
```

Chương trình dùng hợp nhất thuộc tính một cấp với tập khóa được kiểm tra theo `kind`. Nó **không** tự hợp nhất sâu vật liệu, không mô phỏng áp dụng ghi đè ngược về nguồn, không hỗ trợ xóa component của engine. Khi một biến thể khai báo `children`, danh sách đó thay toàn bộ danh sách con kế thừa; đây là quy ước riêng của mô hình, không phải quy tắc nested prefab nói chung.

### 5.2. Chương trình chạy được

Lưu nguyên khối thành `scene-lab.mjs`, dùng Node.js có `structuredClone`, rồi chạy `node scene-lab.mjs`. Mọi phép thử dùng dữ liệu trong bộ nhớ; không cần ảnh thật, gói ngoài hoặc kết nối mạng.

```javascript
import assert from "node:assert/strict";

const copy = value => structuredClone(value);
const own = (obj, key) => Object.hasOwn(obj, key);
const plain = value => value !== null &&
  typeof value === "object" && !Array.isArray(value);
const fail = message => { throw new Error(message); };
const idOK = id => typeof id === "string" && /^[a-z][a-z0-9-]*$/.test(id);
const nonempty = value => typeof value === "string" && value.trim().length > 0;
const WORLD_LIMIT = 1000;
const RANGE_EPSILON = 1e-9;
const pointOK = p => plain(p) && Number.isFinite(p.x) && Number.isFinite(p.y) &&
  Math.abs(p.x) <= WORLD_LIMIT && Math.abs(p.y) <= WORLD_LIMIT;

function freezeTree(value) {
  if (value && typeof value === "object") {
    for (const child of Object.values(value)) freezeTree(child);
    Object.freeze(value);
  }
  return value;
}

function checkProps(kind, props) {
  const schemas = {
    pickup: {
      value: n => Number.isSafeInteger(n) && n > 0 && n <= 100,
      radius: n => Number.isFinite(n) && n > 0 && n <= 10,
      label: nonempty,
      icon: nonempty
    },
    label: { text: nonempty }
  };
  const schema = own(schemas, kind) ? schemas[kind] : null;
  if (!schema || !plain(props)) fail("Invalid kind or props");
  const keys = Object.keys(props);
  if (keys.length !== Object.keys(schema).length) fail("Wrong prop set");
  for (const key of keys) {
    if (!own(schema, key) || !schema[key](props[key])) fail(`Invalid prop: ${key}`);
  }
}

class Library {
  #items = new Map();

  put(id, raw) {
    if (!idOK(id) || !plain(raw)) fail("Invalid template");
    if (Object.keys(raw).some(k => !["base", "kind", "props", "children"].includes(k))) {
      fail("Unknown template field");
    }
    if (own(raw, "base") && !idOK(raw.base)) fail("Invalid base id");
    if (own(raw, "props") && !plain(raw.props)) fail("Invalid template props");
    if (own(raw, "children") && !Array.isArray(raw.children)) fail("Invalid children");
    this.#items.set(id, freezeTree(copy(raw)));
    return this;
  }

  resolve(id, trail = []) {
    if (trail.includes(id)) fail("Inheritance cycle");
    const raw = this.#items.get(id);
    if (!raw) fail(`Missing template: ${id}`);
    const parent = raw.base
      ? this.resolve(raw.base, [...trail, id])
      : { kind: null, props: {}, children: [], lineage: [] };
    if (raw.kind && parent.kind && raw.kind !== parent.kind) fail("Kind mismatch");
    return {
      kind: raw.kind ?? parent.kind,
      props: { ...copy(parent.props), ...copy(raw.props ?? {}) },
      children: copy(own(raw, "children") ? raw.children : parent.children),
      lineage: [...parent.lineage, id]
    };
  }

  instantiate(template, id, overrides = {}, path = []) {
    if (path.includes(template)) fail("Nested template cycle");
    if (!plain(overrides)) fail("Invalid overrides");
    const resolved = this.resolve(template);
    const props = { ...resolved.props, ...copy(overrides) };
    checkProps(resolved.kind, props);
    const slots = new Set();
    const children = resolved.children.map(child => {
      if (!plain(child) || !idOK(child.slot) || !idOK(child.template)) {
        fail("Invalid child descriptor");
      }
      if (Object.keys(child).some(k => !["slot", "template", "override"].includes(k))) {
        fail("Unknown child field");
      }
      if (slots.has(child.slot)) fail("Duplicate child slot");
      slots.add(child.slot);
      return this.instantiate(
        child.template,
        `${id}/${child.slot}`,
        child.override ?? {},
        [...path, template]
      );
    });
    return {
      id,
      template,
      lineage: resolved.lineage,
      kind: resolved.kind,
      props: freezeTree(props),
      state: { collected: false, visible: true },
      children
    };
  }
}

class World {
  #roots;
  #score = 0;
  #closed = false;
  #sequence = 0;

  constructor(library, placements) {
    if (!Array.isArray(placements)) fail("Invalid layout");
    const staging = new Map();
    for (const p of placements) {
      if (!plain(p) || !idOK(p.id) || !pointOK(p.position)) fail("Invalid placement");
      if (Object.keys(p).some(k => !["id", "template", "position", "override"].includes(k))) {
        fail("Unknown placement field");
      }
      if (staging.has(p.id)) fail("Duplicate placement id");
      const root = library.instantiate(p.template, p.id, p.override ?? {});
      root.position = freezeTree(copy(p.position));
      staging.set(p.id, root);
    }
    // Không đưa một nửa bố cục lỗi vào World đang dùng.
    this.#roots = staging;
  }

  get score() { return this.#score; }

  inspect(id) {
    const root = this.#roots.get(id);
    return root ? copy(root) : null;
  }

  attempt(id, playerPosition) {
    if (this.#closed) return { ok: false, reason: "WORLD_CLOSED" };
    const root = this.#roots.get(id);
    if (!root) return { ok: false, reason: "MISSING_INSTANCE" };
    if (root.kind !== "pickup") return { ok: false, reason: "NOT_A_PICKUP" };
    if (!pointOK(playerPosition)) return { ok: false, reason: "BAD_POSITION" };
    if (root.state.collected) return { ok: false, reason: "ALREADY_COLLECTED" };
    const distance = Math.hypot(
      playerPosition.x - root.position.x,
      playerPosition.y - root.position.y
    );
    if (distance > root.props.radius + RANGE_EPSILON) {
      return { ok: false, reason: "OUT_OF_RANGE" };
    }
    const nextScore = this.#score + root.props.value;
    if (!Number.isSafeInteger(nextScore)) fail("Score overflow");
    // Cùng một đường luật chốt trạng thái vật phẩm và điểm phiên.
    root.state.collected = true;
    root.state.visible = false;
    for (const child of root.children) child.state.visible = false;
    this.#score = nextScore;
    this.#sequence += 1;
    return freezeTree({
      ok: true,
      event: "Collected",
      sequence: this.#sequence,
      id: root.id,
      amount: root.props.value,
      score: this.#score
    });
  }

  close() {
    this.#closed = true;
    this.#roots.clear();
  }
}

const basePacket = {
  kind: "pickup",
  props: { value: 1, radius: 0.75, label: "Gói hạt", icon: "art/seed.svg" },
  children: [{ slot: "hint", template: "hint" }]
};
const library = new Library()
  .put("hint", { kind: "label", props: { text: "Nhặt" } })
  .put("packet", basePacket)
  .put("blue", { base: "packet", props: { value: 2, label: "Gói xanh" } });
const layout = [
  { id: "a", template: "packet", position: { x: 0, y: 0 } },
  { id: "b", template: "packet", position: { x: 2, y: 0 } },
  { id: "c", template: "blue", position: { x: 4, y: 0 } },
  { id: "d", template: "packet", position: { x: 6, y: 0 }, override: { radius: 0.4 } }
];
const world = new World(library, layout);
assert.equal(world.inspect("a").children[0].id, "a/hint");
assert.equal(world.inspect("b").children[0].id, "b/hint");
assert.deepEqual(world.inspect("c").lineage, ["packet", "blue"]);
assert.equal(world.attempt("a", { x: 0.75, y: 0 }).ok, true);
assert.equal(world.inspect("a").children[0].state.visible, false);
assert.equal(world.inspect("b").state.collected, false);
assert.equal(world.inspect("b").children[0].state.visible, true);
assert.equal(world.attempt("a", { x: 0, y: 0 }).reason, "ALREADY_COLLECTED");
assert.equal(world.attempt("b", { x: 3, y: 0 }).reason, "OUT_OF_RANGE");
assert.equal(world.attempt("c", { x: 4, y: 0 }).amount, 2);
assert.equal(world.attempt("d", { x: 6.5, y: 0 }).reason, "OUT_OF_RANGE");
assert.equal(world.score, 3);

// Bản xem của người gọi không phải tham chiếu tới cấu hình đang dùng.
const view = world.inspect("b");
view.props.value = 99;
assert.equal(world.inspect("b").props.value, 1);

// Sửa nguồn rồi tạo một World mới; phiên cũ giữ snapshot cấu hình.
library.put("packet", {
  ...basePacket,
  props: { ...basePacket.props, value: 3, radius: 1.25 }
});
const fresh = new World(library, layout);
assert.equal(world.inspect("b").props.value, 1);
assert.equal(world.inspect("b").props.radius, 0.75);
assert.equal(fresh.inspect("a").props.value, 3);
assert.equal(fresh.inspect("c").props.value, 2);
assert.equal(fresh.inspect("c").props.radius, 1.25);
assert.equal(fresh.inspect("d").props.radius, 0.4);
assert.equal(fresh.inspect("a").state.collected, false);
assert.equal(fresh.attempt("b", { x: 3, y: 0 }).amount, 3);
assert.equal(fresh.score, 3);

assert.throws(() => new World(library, [layout[0], layout[0]]), /Duplicate/);
assert.throws(() => new World(library, [
  { ...layout[0], override: { collected: true } }
]), /prop/);
assert.throws(() => new World(library, [
  { ...layout[0], template: "missing" }
]), /Missing template/);
const cyclic = new Library()
  .put("loop", {
    kind: "label", props: { text: "Không hợp lệ" },
    children: [{ slot: "again", template: "loop" }]
  });
assert.throws(() => new World(cyclic, [
  { id: "x", template: "loop", position: { x: 0, y: 0 } }
]), /Nested template cycle/);
world.close();
assert.equal(world.attempt("b", { x: 2, y: 0 }).reason, "WORLD_CLOSED");
assert.equal(world.inspect("b"), null);
console.log("PASS: nguồn, biến thể, ghi đè, trạng thái riêng và đóng phiên");
console.table(["a", "b", "c", "d"].map(id => ({
  id,
  template: fresh.inspect(id).template,
  value: fresh.inspect(id).props.value,
  radius: fresh.inspect(id).props.radius,
  collected: fresh.inspect(id).state.collected
})));
```

### 5.3. Cách đọc kết quả và lý do chọn thiết kế

Dòng `PASS` chỉ xuất hiện khi mọi assertion phía trước đạt. Bảng cuối của World mới phải cho kết quả:

| ID | Nguồn yêu cầu | value | radius | collected |
| --- | --- | ---: | ---: | --- |
| a | packet | 3 | 1.25 | false |
| b | packet | 3 | 1.25 | true |
| c | blue | 2 | 1.25 | false |
| d | packet | 3 | 0.4 | false |

World mới có điểm bằng 3 vì chỉ B được nhặt trong World đó. Không cộng 3 điểm của World cũ vào World mới. Nếu muốn giữ điểm xuyên màn, đó phải là một hợp đồng lưu tiến trình khác, không phải tác dụng phụ của việc dùng chung mẫu.

Năm lựa chọn thiết kế cần giải thích được:

1. **Nguồn không chứa trạng thái đã nhặt.** `state` được tạo ở mỗi lần `instantiate`; việc nhặt A không thể vô tình đánh dấu B chỉ vì hai bản cùng nguồn.
2. **Biến thể lưu phần khác biệt có tên.** `blue` giữ giá trị 2 nhưng vẫn nhận bán kính mới từ `packet`, nên không cần sao chép lại toàn bộ cây gói.
3. **Ghi đè của D được thể hiện trong bố cục.** Người kiểm tra có thể tìm nguyên nhân D khác bán kính mà không đọc nhánh luật “nếu ID là d”.
4. **World sở hữu điểm và quyền chốt tương tác.** Gợi ý là nhánh trình bày, không phải nơi cấp phần thưởng. Kết quả gửi lại bị nhận diện trước khi cộng điểm.
5. **Tạo phiên là một ranh giới cấu hình.** Sửa nguồn sau khi World đã tạo không thay luật giữa ván. Muốn kiểm tra nguồn mới thì tạo phiên mới và đọc lại giá trị có hiệu lực.

Hai cây gói có nhãn con cùng tên `hint`, nhưng ID đầy đủ là `a/hint`, `b/hint`. Không cần biến mọi tên node thành tên toàn cục. Đồng thời, đường ID này chỉ là định danh theo quy ước của mô hình; nó chưa đủ cho một hệ thống save game cần chịu được việc đổi cấu trúc cây.

### 5.4. Các nhánh biên không nên bỏ qua

- **Gói đã nhặt:** kết quả lần sau là `ALREADY_COLLECTED`; điểm không đổi.
- **Đúng biên khoảng cách:** A ở tâm 0 và người chơi tại 0.75 được nhặt. Mã dùng `distance <= radius + RANGE_EPSILON`; D tại 6 cũng phải nhận vị trí 6.4 mặc dù phép trừ số thực có thể không ra đúng 0.4. Điểm nằm xa hơn bán kính nhưng trong dung sai cũng được nhận theo chính sách đã công bố.
- **Ghi đè sai miền hoặc sai tên:** `radius = 0` hay `collected = true` trong cấu hình phải bị chặn, không âm thầm thêm một biến điều khiển luật.
- **Thiếu mẫu:** không tạo một node rỗng rồi báo mọi thứ đã sẵn sàng; báo lỗi ở bước dựng.
- **Trùng ID bản đặt:** không để bản sau âm thầm ghi đè bản trước trong `Map`.
- **Chu trình định nghĩa:** dừng mở rộng cây và chỉ rõ kiểu lỗi, không đệ quy tới khi hết bộ nhớ.
- **Phiên đã đóng:** mọi tương tác mới bị từ chối; không còn tra được bản thể cũ qua `inspect`.

Chương trình chưa chứng minh collider, chữ và hình khớp nhau trên màn hình. Nó cũng không đo chi phí instantiate hoặc bộ nhớ trong engine. Khi chuyển sang project thật, phải kiểm tra thêm những phần này bằng đúng bản dựng và thiết bị mục tiêu.

## 6. Đưa hợp đồng vào project có scene hoặc prefab thật

### 6.1. Đổi mô hình trung lập thành bản dựng kiểm tra được

Làm việc trong một project thử riêng của người học, không ghi đè project sản phẩm chỉ để làm bài. Một gói bàn giao tối thiểu gồm:

- Mẫu nguồn và mẫu biến thể hoặc dữ liệu cấu hình được chọn.
- Một scene kiểm tra có A, B, C, D với thông số đã công bố.
- Một điểm vào để chạy scene đó mà không cần sắp xếp thủ công dịch vụ mỗi lần.
- Mã gắn ID, nhận tương tác, cập nhật trạng thái và báo kết quả.
- Một bảng kiểm thử nguồn/ghi đè và ảnh hoặc log cho đúng bản dựng đã thử.

Nếu dùng Godot, chú ý sự khác nhau giữa cây runtime và những node được lưu khi đóng gói scene bằng mã. Việc chỉ gắn node làm con không đủ để kết luận một công cụ editor tự viết sẽ lưu đầy đủ chúng; cần kiểm tra `owner` và hợp đồng đóng gói. Đây là vấn đề lưu định nghĩa, khác với việc ai sở hữu điểm nghiệp vụ. [Godot: PackedScene](https://docs.godotengine.org/en/stable/classes/class_packedscene.html).

Nếu dùng Unity, giữ nguyên liên kết tài nguyên và dữ liệu nhận diện mà công cụ dùng khi đổi tên hoặc di chuyển tài nguyên trong project. Sau thao tác, mở lại scene kiểm tra và xem các tham chiếu còn hợp lệ không. Không thay thế một phép thử import/bản dựng bằng việc chỉ nhìn tệp prefab có mặt trong thư mục.

### 6.2. Cấu trúc nội bộ là một giao diện cần quản lý

Nếu mã luôn tìm `Visual/Icon`, việc đổi tên nhánh thành `Graphics/Image` là thay đổi có thể phá người dùng của cấu trúc cũ. Có thể giảm tác động bằng tham chiếu được gán rõ trong editor, một API nhỏ trên root hoặc cơ chế truy cập phù hợp của engine. Dù chọn cách nào, cần nghiệm thu các instance và biến thể đang dùng mẫu đó.

Khi đổi cấu trúc, hãy lập bảng:

| Thay đổi | Điều cần kiểm tra lại |
| --- | --- |
| Đổi tên hoặc di chuyển node con | Đường dẫn, tham chiếu, kết nối và animation track có trỏ vào nó |
| Thay loại vùng tương tác | Callback va chạm, lớp/mặt nạ và cách đo khoảng cách |
| Đổi trục hoặc pivot của hình | Vị trí hiển thị so với collider và nhãn |
| Thay chữ nhắc bằng mẫu UI khác | Ai cập nhật chữ, thời điểm hiện/ẩn và khả năng đọc |
| Tách một nhánh thành mẫu lồng | Phụ thuộc bên ngoài và cấp nguồn nhận ghi đè |
| Đổi tên trường cấu hình | Ghi đè đã lưu, giá trị mặc định và dữ liệu nhập cũ |

### 6.3. Nhân bản không tự giải quyết hiệu năng

Một nguồn dùng được cho hàng nghìn bản thể không có nghĩa mọi cách tạo, cập nhật và vẽ chúng đều rẻ. Cơ chế instance ở cấp nội dung khác với kỹ thuật vẽ nhiều bản bằng một cơ chế tối ưu của renderer. Pool cũng không tự xuất hiện chỉ vì dùng prefab.

Đối với nguyên mẫu, trước hết giữ rõ khởi tạo và hủy. Sau đó đo trên cảnh đại diện: mất bao lâu khi tạo thêm đối tượng, có khựng ở nhịp nào, tồn bao nhiêu bản đang hoạt động và tài nguyên còn bị giữ bởi ai. Nếu cần pool, phải thiết kế lại reset ID, trạng thái nhặt, kết nối và hiệu ứng; không chỉ ẩn hình rồi coi như đã khởi tạo mới.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Hệ quả trong màn thu thập | Cách kiểm tra và sửa |
| --- | --- | --- |
| Sửa một instance rồi tưởng đã sửa nguồn | Chỉ A thay bán kính, các màn khác không nhận sửa | Xem nguồn đang chọn và danh sách ghi đè; quyết định phạm vi trước khi đưa về nguồn |
| Đặt `collected` trong một cấu hình dùng chung có thể sửa | Nhặt A làm B biến mất hoặc cấp sai điểm | Giữ cấu hình chỉ đọc; tạo trạng thái riêng ở mỗi lần tạo bản thể |
| Áp dụng mọi ghi đè thử nghiệm về nguồn | Vị trí, kích thước hoặc giá trị tạm lan sang nhiều màn | Đọc từng thay đổi và đúng cấp đích; tách ngoại lệ bố cục khỏi mặc định chung |
| Sao chép nguyên mẫu để tạo mỗi màu | Sửa lỗi collider ở một bản nhưng quên những bản còn lại | Dùng mẫu cơ sở và phần khác biệt có tên khi cơ chế của công cụ phù hợp |
| Mẫu con tự tìm HUD bằng đường dẫn ra ngoài | Đổi cây màn làm mẫu hỏng ở nơi tái sử dụng | Cho bối cảnh nối kết quả với HUD hoặc cung cấp dịch vụ qua giao diện rõ ràng |
| Sửa resource chung như thể nó thuộc riêng một gói | Nhiều vật cùng đổi vật liệu hoặc cấu hình ngoài ý muốn | Kiểm tra phạm vi chia sẻ; chỉ tạo bản riêng cho dữ liệu cần độc lập |
| Chỉ chạy scene hiện tại trong editor | Vào từ menu thật bị thiếu khởi tạo hoặc kết nối | Kiểm tra cả scene tối giản và đường đi từ điểm bắt đầu dự án |
| Gỡ khỏi cây nhưng để callback cũ tiếp tục cấp điểm | Chuyển màn rồi vẫn nhận kết quả của phiên trước | Hủy kết nối/tác vụ theo vòng đời và xác minh quyền phiên trước khi nhận kết quả |

Bảng này không yêu cầu mọi project dùng cùng một kiến trúc. Điều phải giữ là khả năng giải thích **nguồn của giá trị**, **nơi giữ trạng thái** và **thời điểm một đối tượng còn quyền hoạt động**.

## Bài thực hành

### Bài 1. Lập bảng giá trị có hiệu lực

Dùng mô hình của chương trình, không giả định thêm cơ chế hợp nhất sâu:

- `packet` có `value = 1`, `radius = 0.75`, `label = "Gói hạt"`.
- `blue` kế thừa `packet`, ghi đè `value = 2`, `label = "Gói xanh"`.
- A dùng `packet`; C dùng `blue`; D dùng `packet` và ghi đè `radius = 0.4`.
- Nguồn `packet` sau đó đổi thành `value = 3`, `radius = 1.25`, `label = "Hạt giống"`.
- Tất cả các bản đều được tạo mới sau thay đổi nguồn.

Lập bảng `value/radius/label` của A, C, D. Sau đó bỏ riêng ghi đè bán kính của D, tạo một World mới nữa và ghi giá trị bán kính của D. Giải thích vì sao sửa mẫu gốc không bắt C dùng nhãn “Hạt giống”.

### Bài 2. Truy vết hai phiên và kết quả gửi lại

Dùng thư viện ban đầu trước khi sửa nguồn. Xét hai World mới W1 và W2 được tạo từ cùng bố cục. Mỗi dòng dưới là một lời gọi theo thứ tự:

| Bước | World | Tương tác |
| --- | --- | --- |
| 1 | W1 | Nhặt A ở `(0, 0)` |
| 2 | W1 | Gửi lại nhặt A ở `(0, 0)` |
| 3 | W2 | Nhặt A ở `(0, 0)` |
| 4 | W1 | Nhặt D ở `(6.5, 0)` |
| 5 | W1 | Đóng W1 |
| 6 | W1 | Nhặt C ở `(4, 0)` |

Ghi `ok` hoặc `reason`, điểm W1 và W2 sau từng bước. Nêu đâu là bằng chứng hai bản thể có trạng thái riêng, đâu là bằng chứng một phiên đóng không còn nhận tương tác. Không cộng điểm của W1 và W2 để tạo một “tổng toàn cục” chưa được đặc tả.

### Bài 3. Thiết kế lại điểm nối của một mẫu cửa

Một mẫu `Door` dùng được trong phòng M1 nhưng hỏng trong M2 vì script gọi `../../HUD/QuestText`. Khi mở, animation của cửa tự cộng một nhiệm vụ hoàn tất. M2 có hai cửa cùng loại và một HUD đặt ở cấp khác.

Nộp một hợp đồng mới gồm:

1. Đầu vào cần cung cấp cho mỗi bản thể và dữ liệu thuộc riêng bản thể đó.
2. Kết quả mà cửa báo ra ngoài sau khi luật cho phép mở.
3. Nơi được quyền cập nhật nhiệm vụ, và cách không cộng hai lần cho cùng kết quả.
4. Bốn ca kiểm tra: đặt ở M1, đặt ở M2, gửi lại yêu cầu mở và hủy phòng khi animation chưa xong.

Không cần viết một engine mới hoặc đổi cả hệ thống nhiệm vụ. Giới hạn đề bài là ranh giới scene và trách nhiệm ở điểm nối.

### Bài 4. Đối chiếu mẫu lồng và snapshot qua hai phiên

Dùng đúng quy tắc hợp nhất một cấp và chốt cấu hình lúc tạo World của chương trình. Bắt đầu bằng một thư viện mới, chưa có hành động nhặt:

| Mẫu | Định nghĩa ban đầu |
| --- | --- |
| `hint` | `kind = label`, `props = { text: "Nhặt" }`, không có con |
| `packet` | `kind = pickup`, `props = { value: 1, radius: 0.75, label: "Gói hạt", icon: "art/seed.svg" }`; một con `{ slot: "hint", template: "hint" }` |
| `gold` | `base = packet`, `props = { value: 4, label: "Gói vàng" }`; một con `{ slot: "hint", template: "hint", override: { text: "Nhặt gói vàng" } }` |

Bố cục có E: ID `e`, dùng `gold` tại `(0, 0)`; F: ID `f`, dùng `packet` tại `(2, 0)`, ghi đè `radius = 0.4`. Tạo W0 từ thư viện và bố cục đó. Sau đó sửa nguồn `packet` thành `value = 3`, `radius = 1.25`, giữ các thuộc tính khác; sửa `hint.text` thành “Thu thập”, rồi tạo W1 từ cùng bố cục. Không thay định nghĩa `gold`.

1. Lập bảng `value`, `radius`, chữ của node con `hint` cho E và F trong W0 và W1. Giải thích vì sao E nhận hoặc không nhận mỗi thay đổi nguồn.
2. Theo thứ tự, gọi W0 nhặt E tại `(0.9, 0)`; W1 nhặt E tại `(0.9, 0)`; W0 nhặt F tại `(2.4, 0)`; W1 nhặt F tại `(2.4, 0)`; đóng W0; gửi lại nhặt F cho W0; gửi lại nhặt F cho W1. Ghi kết quả và điểm của cả hai phiên sau từng dòng. Dùng vị trí `(2.4, 0)` cho hai lần gửi lại.
3. Cuối cùng, sửa riêng `gold.children` thành `[]` rồi tạo W2. E trong W2 còn nhãn con không? F trong W2 có bị mất nhãn theo không? Nêu một ca nghiệm thu cần thực hiện trong editor nếu sửa mẫu tương tự ở project thật.

Đầu ra là hai bảng dữ kiện, một kết luận về danh sách con và một ca nghiệm thu có điều kiện đạt. Không sửa trạng thái của W0 hay W1 để làm chúng giống W2.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.**

| Bản | value | radius | label |
| --- | ---: | ---: | --- |
| A | 3 | 1.25 | Hạt giống |
| C | 2 | 1.25 | Gói xanh |
| D | 3 | 0.4 | Hạt giống |

Sau khi bỏ ghi đè bán kính của D và tạo lại, D có `radius = 1.25`. C giữ giá trị và nhãn của biến thể vì lớp đó đã khai báo hai khác biệt này. Không thể kết luận C “mất liên kết” chỉ vì hai giá trị không giống nguồn gốc.

**Bài 2.**

| Bước | Kết quả | Điểm W1 | Điểm W2 |
| --- | --- | ---: | ---: |
| 1 | `ok = true`, amount 1 | 1 | 0 |
| 2 | `ALREADY_COLLECTED` | 1 | 0 |
| 3 | `ok = true`, amount 1 | 1 | 1 |
| 4 | `OUT_OF_RANGE` vì 0.5 > 0.4 | 1 | 1 |
| 5 | Đóng phiên, gỡ các root; không cấp điểm | 1 | 1 |
| 6 | `WORLD_CLOSED` | 1 | 1 |

Việc bước 3 vẫn thành công dù A của W1 đã nhặt chứng minh trạng thái không dùng chung giữa hai World trong mô hình. Bước 2 kiểm tra gửi lại cùng quyền trong một phiên. Bước 6 kiểm tra chặn tương tác sau đóng; chỉ cho rằng hình cửa sổ đã biến mất không đủ chứng minh điều này.

**Bài 3.** Mỗi cửa nhận ID bản đặt, cấu hình khóa và giao diện hoặc dữ liệu kiểm tra quyền cần thiết. Trạng thái `closed/open` thuộc bản thể trong phiên. Khi mở được, luật chốt chuyển trạng thái rồi báo kết quả như `DoorOpened { room_session, door_id, transition_id }`; animation chỉ trình bày. Bộ điều phối nhiệm vụ của phòng nhận kết quả, đối chiếu quyền và lưu dấu đã xử lý theo hợp đồng nhiệm vụ. Nếu nhiệm vụ là mở bất kỳ một cửa, nó phải chốt nhiệm vụ một lần, không cộng tiếp chỉ vì cửa thứ hai mở.

Ca M1 và M2 phải có cùng kết quả luật dù HUD ở vị trí khác. Gửi lại yêu cầu trên cửa đã mở không tạo chuyển mới và không cấp thêm tiến độ. Khi phòng bị hủy, ngắt kết nối và đánh dấu phiên không còn hiệu lực; callback animation cũ không được tự cập nhật nhiệm vụ của phòng mới. Đây là một phương án hợp lệ vì nó loại phụ thuộc đường dẫn bên ngoài và đặt việc chống cấp trùng tại nơi sở hữu nghiệp vụ.

**Bài 4.** Giá trị có hiệu lực được chốt lúc tạo từng World:

| Phiên / bản | value | radius | Chữ của node con `hint` |
| --- | ---: | ---: | --- |
| W0 / E | 4 | 0.75 | Nhặt gói vàng |
| W0 / F | 1 | 0.4 | Nhặt |
| W1 / E | 4 | 1.25 | Nhặt gói vàng |
| W1 / F | 3 | 0.4 | Thu thập |

E giữ giá trị 4 vì `gold` đã ghi đè `value`, nhận bán kính 1.25 ở phiên mới vì biến thể không ghi đè bán kính, nhưng giữ chữ riêng do mô tả con của `gold` ghi đè `text`. F giữ bán kính 0.4 từ bố cục. W0 không nhận thay đổi nguồn sau khởi tạo vì cấu hình trong World này đã được chốt; thay thư viện không phải lệnh sửa ván đang chạy.

| Dòng | Kết quả | Điểm W0 | Điểm W1 |
| --- | --- | ---: | ---: |
| W0 nhặt E tại `(0.9, 0)` | `OUT_OF_RANGE`: 0.9 vượt 0.75 và dung sai | 0 | 0 |
| W1 nhặt E tại `(0.9, 0)` | `ok = true`, amount 4 | 0 | 4 |
| W0 nhặt F tại `(2.4, 0)` | `ok = true`, amount 1; chạm biên được nhận | 1 | 4 |
| W1 nhặt F tại `(2.4, 0)` | `ok = true`, amount 3 | 1 | 7 |
| Đóng W0 | Gỡ các root, không cấp điểm | 1 | 7 |
| W0 nhận lại nhặt F | `WORLD_CLOSED`, không phải quyền nhặt mới | 1 | 7 |
| W1 nhận lại nhặt F | `ALREADY_COLLECTED`, không cộng thêm 3 | 1 | 7 |

Khi tạo W2, E không có nhãn con vì `children: []` thay **toàn bộ** danh sách con kế thừa theo hợp đồng mô hình. F vẫn có nhãn “Thu thập” từ `packet → hint`; sửa `gold` không sửa ngược `packet`. W1 vẫn giữ nhãn con đã tạo. Ca nghiệm thu editor phù hợp: mở mẫu biến thể trong đúng phiên bản engine, kiểm tra cấp ghi đè cấu trúc, rồi tạo scene thử mới với một instance cơ sở và một instance biến thể. Điều kiện đạt là cơ sở còn nhãn, biến thể có cây đúng ý định và không còn đường dẫn hoặc animation track trỏ vào nhánh đã bỏ. Không suy từ quy tắc mảng của mô hình Node rằng mọi engine cho phép xóa node kế thừa theo đúng thao tác đó.

</details>

## Câu hỏi tự kiểm tra

1. Một prefab hoặc scene nguồn đã được lưu có đồng nghĩa trạng thái `collected` của phiên vừa chạy cũng được lưu vào nguồn không? Cần phân biệt những lớp nào?
2. Hai instance có trạng thái riêng nhưng cùng dùng một material có thể đổi màu cùng lúc không? Điều gì cần kiểm tra trước khi sửa material của riêng một gói?
3. Nếu mẫu gốc tăng bán kính nhưng một instance không đổi, vì sao chưa thể kết luận liên kết mẫu đã hỏng?
4. Trong mẫu lồng, vì sao sửa một node con ở ngữ cảnh mẫu cha chưa đủ để biết những nơi nào khác sẽ nhận thay đổi?
5. Nếu callback sẵn sàng cần ID phiên, việc gán ID sau thao tác thêm cây vào bối cảnh đang chạy có rủi ro gì? Nên xác minh hợp đồng nào?
6. Trong Godot, `owner` khi đóng gói scene có thay thế quyền sở hữu điểm và việc chống cấp thưởng trùng của luật chơi không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Không tự động. Nguồn là định nghĩa thiết kế; bố cục là các bản đặt và ghi đè đã lưu; runtime giữ trạng thái của ván; save game là một hợp đồng lưu riêng. Cần kiểm tra đúng cơ chế lưu thay vì ghi `collected` về cấu hình dùng chung.
2. Có thể, nếu hai instance cùng tham chiếu một tài nguyên material có thể sửa. Phải kiểm tra phạm vi chia sẻ và cơ chế tạo bản riêng của engine; tạo node mới không tự bảo đảm mọi tài nguyên tham chiếu đã được nhân bản.
3. Instance có thể giữ ghi đè bán kính hợp lệ, hoặc đang thuộc một phiên dùng snapshot cũ. Cần xem nguồn thực, biến thể, ghi đè và thời điểm tạo bản thể. Xóa hàng loạt ghi đè sẽ làm mất ngoại lệ đúng mà chưa xác định nguyên nhân.
4. Node con có thể thuộc nguồn lồng riêng hoặc giữ ghi đè tại một cấp khác. Phải xác định nguồn đích và phạm vi thao tác áp dụng hoặc bỏ ghi đè, rồi kiểm tra người dùng của nguồn đó; vị trí đang chọn trong editor không tự chứng minh phạm vi cập nhật.
5. Callback có thể đã chạy trước khi ID hoặc dịch vụ được cung cấp, dẫn đến khởi tạo với dữ liệu thiếu hoặc quyền sai. Xác minh thao tác nào kích hoạt đối tượng và thứ tự callback của engine; chọn điểm cấu hình trước kích hoạt hoặc một giao thức khởi tạo tường minh phù hợp API.
6. Không. `owner` tham gia quyết định node nào được lưu khi đóng gói cây, còn quyền cập nhật điểm và nhận kết quả thuộc hợp đồng nghiệp vụ của phiên. Lưu đủ node không ngăn một callback cấp thưởng hai lần; luật vẫn cần chốt trạng thái, nhận diện kết quả và kiểm tra phiên còn hiệu lực.

</details>

## Checklist nghiệm thu scene và mẫu tái sử dụng

- [ ] Chỉ rõ tài nguyên nguồn, bản đặt đã lưu, runtime và dữ liệu lưu ván trong hồ sơ thử.
- [ ] Ghi đúng phiên bản engine và đường khởi động dùng cho phép kiểm tra.
- [ ] Mẫu tạo được trong bối cảnh tối giản với các phụ thuộc bên ngoài đã khai báo.
- [ ] Hai instance cùng nguồn giữ ID và trạng thái nhặt độc lập.
- [ ] Sửa nguồn được đối chiếu trên bản tiêu chuẩn, biến thể và bản có ghi đè cục bộ.
- [ ] Bỏ một ghi đè chỉ khôi phục thuộc tính hoặc cấu trúc được chọn, không mất ngoại lệ khác.
- [ ] Mẫu lồng có điểm nối rõ; thay nhánh con không để lại tham chiếu hoặc animation track hỏng.
- [ ] Tài nguyên dùng chung và dữ liệu cần bản riêng được phân biệt bằng kiểm tra thực tế.
- [ ] Cấu hình và dịch vụ sẵn sàng ở đúng thời điểm callback bắt đầu sử dụng chúng.
- [ ] Gửi lại tương tác, chạm biên khoảng cách và callback sau đóng phiên không cấp sai điểm.
- [ ] Đóng rồi tạo lại phiên và chạy từ điểm vào dự án cho kết quả đúng, với log nêu rõ phần chỉ được kiểm tra bằng mô hình.

## Ghi nhớ khi bàn giao một mẫu tái sử dụng

Trước khi gọi một scene hoặc prefab là “dùng lại được”, hãy thử đặt nó ở một bối cảnh thứ hai. Người nhận cần chỉ ra được nguồn, các ghi đè được cho phép, dữ liệu runtime riêng, tài nguyên chia sẻ và cách chấm dứt vòng đời. Một mẫu chỉ hoạt động ở đúng một đường dẫn cây vẫn có thể đang chứa phụ thuộc ẩn.

Đừng đánh giá liên kết nguồn bằng việc mọi giá trị trông giống nhau. Một bản thể có ngoại lệ đúng là kết quả mong muốn. Cũng đừng đánh giá trạng thái độc lập chỉ bằng cách nhân đôi hình: hãy thực hiện hành động trên một bản và kiểm tra bản kia, sau đó đóng và mở một phiên mới.

Mẫu tốt giảm công sức lắp ráp nhưng không xóa nhu cầu kiểm thử. Khi sửa nguồn, kiểm tra cả bản tiêu chuẩn, biến thể, ghi đè cục bộ, mẫu lồng và đường khởi động thật. Khi chuyển từ mô hình của bài sang một engine cụ thể, giữ lại hợp đồng và phép thử, nhưng dùng đúng cơ chế serialization, khởi tạo và quản lý tài nguyên của engine đó.

## Tài liệu tham khảo

- [Godot Engine — Nodes and Scenes](https://docs.godotengine.org/en/stable/getting_started/step_by_step/nodes_and_scenes.html): tra ý nghĩa node, scene, root và sự khác nhau giữa chạy scene hiện tại với điểm bắt đầu của dự án.
- [Godot Engine — Creating instances](https://docs.godotengine.org/en/stable/getting_started/step_by_step/instancing.html): tra quan hệ scene nguồn, các instance và ghi đè thuộc tính trong trình biên tập.
- [Godot Engine — Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html): đối chiếu cách giảm phụ thuộc của scene con vào môi trường chứa nó và cách nối giao tiếp qua bối cảnh.
- [Godot Engine — Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html): tra chia sẻ tài nguyên dữ liệu giữa các node/scene instance; không nhầm tạo node mới với sao chép mọi tài nguyên.
- [Godot Engine — PackedScene](https://docs.godotengine.org/en/stable/classes/class_packedscene.html): tra `instantiate`, đóng gói scene và vai trò `owner` trong việc lưu cây bằng mã.
- [Godot Engine — Node](https://docs.godotengine.org/en/stable/classes/class_node.html): tra vòng đời vào cây/sẵn sàng/hủy và quan hệ cha–con. Đọc theo phiên bản dùng trong dự án trước khi đặt thứ tự khởi tạo.
- [Unity 6.0 Manual — Prefabs](https://docs.unity3d.com/6000.0/Documentation/Manual/Prefabs.html): tra tài nguyên prefab và các nhóm thao tác tạo, chỉnh sửa, lồng và tạo bản thể.
- [Unity 6.0 Manual — Prefab Instance Overrides](https://docs.unity3d.com/6000.0/Documentation/Manual/PrefabInstanceOverrides.html): tra những thay đổi trên instance được ghi nhận là ghi đè và phạm vi khi xử lý chúng.
- [Unity 6.0 Manual — Prefab Variants](https://docs.unity3d.com/6000.0/Documentation/Manual/PrefabVariants.html): tra quan hệ biến thể với mẫu cơ sở, tránh nhầm một tài nguyên biến thể với ngoại lệ của một bản đặt.
- [Unity 6.0 Manual — Nested Prefabs](https://docs.unity3d.com/6000.0/Documentation/Manual/NestedPrefabs.html): tra liên kết nguồn của prefab nằm bên trong prefab khác và ngữ cảnh ghi đè ở điểm lồng.

Các trang Godot theo nhánh `stable` có thể thay đổi theo thời gian. Các liên kết Unity trong bài được chọn ở nhánh 6.0; không coi thông tin phiên bản khác trên thanh chọn tài liệu là phiên bản đã được thử. Chương trình Node là mô hình riêng của bài, không phải một bản triển khai hay bản kiểm thử đầy đủ các tính năng của hai engine.
