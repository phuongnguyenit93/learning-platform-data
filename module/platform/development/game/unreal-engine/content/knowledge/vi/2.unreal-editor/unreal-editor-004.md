# Căn chỉnh đối tượng bằng snapping, pivot và hệ tọa độ cục bộ

> **Trọng tâm bài học:** Căn chỉnh có thể lặp lại khi bạn chọn đúng điểm bám, hệ trục thao tác và loại snapping thay vì chỉ dựa vào ảnh phối cảnh. **Nguyên tắc cốt lõi:** Đọc kích thước, pivot và quan hệ parent trước khi sửa transform; editor pivot offset không thay thế cấu trúc bản lề hoạt động trong game.

## Mục tiêu học tập

- Phân biệt grid, vertex và surface snapping để chọn ràng buộc cho từng thao tác dựng cảnh.
- Tính vị trí tâm và phạm vi hình học của module từ kích thước gốc, Scale và Location.
- Dự đoán một phép dịch Local X trên thanh đã xoay, rồi đối chiếu với World X.
- Chọn đúng phạm vi chỉnh pivot: lượt thao tác, Actor trong Editor, asset dùng chung hoặc component hierarchy.
- Nghiệm thu một góc thử nghiệm bằng bảng transform, góc nhìn kiểm tra và phép gây lỗi có kiểm soát.

Một bức tường có thể nhìn thẳng từ góc máy hiện tại nhưng vẫn lệch vài centimet; một cánh cửa có thể nằm đúng vị trí nhưng xoay quanh tâm thay vì bản lề. Hai lỗi này không được giải quyết chỉ bằng việc kéo chuột cẩn thận hơn. Cần xác định đúng điểm dùng để căn, đúng hệ trục và đúng ràng buộc chuyển động.

Trong bài này, ta làm việc với Actor và Static Mesh trong Unreal Editor. Nội dung phục vụ dựng màn chơi cho trò chơi Unreal Engine, đồng thời tạo nền tảng để hiểu transform trong Blueprint và C++. Ta chưa xây dựng hệ thống cửa tương tác hay công cụ tự động hóa.

Các số liệu thực hành dưới đây là dữ liệu minh họa được thiết kế cho bài học, không phải thông số bắt buộc của một bộ asset thương mại. Các kết quả hình học là kết quả kỳ vọng để người học kiểm chứng trong Editor, không phải báo cáo đã chạy một dự án Unreal.

## 1. Bắt đầu bằng ba câu hỏi

Trước khi di chuyển một đối tượng, hãy trả lời:

1. **Căn điểm nào?** Tâm hình học, chân cột, đầu thanh hay bản lề?
2. **Đi theo hướng nào?** Trục của toàn màn chơi hay trục đang nghiêng theo đối tượng?
3. **Dừng theo quy tắc nào?** Theo khoảng cách đều, theo đỉnh mesh hay theo một bề mặt?

Ba công cụ tương ứng là:

| Vấn đề | Công cụ chính | Điều công cụ không tự giải quyết |
|---|---|---|
| Cần bước di chuyển hoặc góc quay đều | Grid snapping | Mesh có kích thước phù hợp hay không |
| Cần đặt đúng một góc vào một góc khác | Vertex snapping và pivot | Hai cạnh đã cùng hướng hay chưa |
| Cần đặt đồ vật lên sàn hoặc mặt dốc | Surface snapping | Hình dáng tiếp xúc có thực sự phù hợp hay không |
| Cần xoay quanh một điểm xác định | Pivot hoặc cấu trúc component | Logic chuyển động trong game |
| Cần trượt theo chiều dài thanh đã xoay | Local coordinate space | Tọa độ trong Details có đang tương đối với parent hay không |

Một quy trình tốt không bật tất cả các kiểu snapping cùng lúc. Ta chọn một ràng buộc chính, thực hiện, rồi đọc lại transform và kiểm tra hình học.

Sơ đồ dưới đây là quy trình chọn công cụ và quay lại đúng giả định khi kết quả không khớp, không phải quy tắc bật lần lượt mọi nút snap:

```mermaid
flowchart TD
    A["Đọc kích thước asset và transform ban đầu"] --> B["Chọn điểm bám và phạm vi chỉnh pivot"]
    B --> C["Kiểm tra parent và không gian tọa độ của Details"]
    C --> D["Chọn World hoặc Local theo hướng cần dịch"]
    D --> E{"Ràng buộc của lượt thao tác là gì?"}
    E -->|"Bước đều"| F["Grid snapping với bước đã ghi"]
    E -->|"Khớp điểm"| G["Pivot nguồn và vertex snapping"]
    E -->|"Đặt lên mặt"| H["Surface snapping và offset có chủ đích"]
    F --> I["Đọc transform và quan sát ít nhất hai hướng"]
    G --> I
    H --> I
    I --> J{"Hình học khớp dự đoán?"}
    J -->|"Chưa"| K["Undo lượt thử và xác định một giả định sai"]
    K --> A
    J -->|"Đạt"| L["Lưu mốc và bằng chứng bàn giao"]
```

Ví dụ, nếu hai tường có đỉnh chung nhưng vẫn lệch cạnh, nhánh khớp điểm đã hoàn thành; cần kiểm tra Rotation hoặc kích thước trước khi tiếp tục dịch. Nhánh quay lại chỉ thay một nguyên nhân mỗi lần để không che mất lỗi gốc.

## 2. Transform là số liệu, không phải chỉ là gizmo

Transform gồm Location, Rotation và Scale. Có thể chỉnh bằng gizmo trong Viewport hoặc nhập giá trị trong mục Transform của Details. Gizmo giúp thao tác trực quan; nhập số giúp thiết lập mốc và kiểm chứng kết quả. Khi chọn nhiều Actor, nhập cùng một Location cho chúng có thể làm các Actor chồng lên nhau. Vì vậy, trong các phép đo dưới đây, chỉ chọn một Actor mỗi lần. [Transforming Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine)

Khoảng cách mặc định của Unreal dùng centimet, góc dùng độ. Trong bài, mọi giá trị Location và kích thước đều tính bằng cm; Scale là hệ số không có đơn vị. Không đổi đơn vị dự án giữa chừng để “sửa” một mesh nhập sai kích thước. [Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine)

### 2.1. Kích thước khác Scale

Giả sử một mesh khối hộp có kích thước gốc:

```text
X = 100 cm
Y = 100 cm
Z = 100 cm
Pivot = tâm khối
```

Khi đặt Scale = (4, 0.2, 3), kích thước hiển thị của khối chưa xoay sẽ là:

```text
Dài   = 100 × 4   = 400 cm
Dày   = 100 × 0.2 = 20 cm
Cao   = 100 × 3   = 300 cm
```

Location Z = 150 không có nghĩa đáy khối ở độ cao 150. Với pivot ở tâm, khối cao 300 chiếm khoảng Z từ 0 đến 300.

Nếu chuyển sang một asset có kích thước gốc khác, cùng Scale không tạo cùng kích thước. Hãy kiểm tra kích thước mesh nguồn trước khi dùng các bảng transform trong bài. Khi dùng khối Cube cơ bản của Engine, cũng cần xác nhận khối đang dùng đúng kích thước 100 cm và pivot giữa khối, không phải một asset trùng tên do dự án cung cấp.

### 2.2. Tạo mốc trước, tinh chỉnh sau

Một mốc tốt có Location rõ ràng, Rotation rõ ràng và không mang các offset chưa giải thích được. Ví dụ:

```text
Actor: Wall_A
Location: X=200, Y=-10, Z=150
Rotation: Roll=0, Pitch=0, Yaw=0
Scale: X=4, Y=0.2, Z=3
```

Với giả định khối gốc 100 cm, ta suy ra:

- Mặt trái ở X = 0, mặt phải ở X = 400.
- Hai mặt theo chiều dày ở Y = -20 và Y = 0.
- Đáy ở Z = 0, đỉnh ở Z = 300.

Đây là cách kiểm tra không phụ thuộc cảm giác phối cảnh. Nếu hình nhìn không khớp với dự đoán, kiểm tra asset, pivot và hierarchy trước khi kết luận công thức sai.

## 3. World và Local: cùng một đối tượng, khác hướng thao tác

Unreal dùng hệ trục Z hướng lên; các trục X, Y, Z lần lượt có màu đỏ, xanh lá và xanh dương. World là hệ quy chiếu chung của level. Local là hệ trục của đối tượng được chọn, nên hướng gizmo thay đổi khi đối tượng xoay. [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine)

### 3.1. Khi nào dùng World?

Dùng World khi muốn:

- Đưa mọi chân cột về cùng cao độ.
- Dịch một nhóm chi tiết theo trục chính của màn chơi.
- Đặt một vật vào vị trí đã có tọa độ thiết kế.
- Kiểm tra khoảng cách theo lưới chung của khu vực.

Ví dụ một thanh đang xoay Yaw 45°. Kéo mũi tên X trong World vẫn di chuyển theo X của level, không theo chiều dài đang nghiêng của thanh.

### 3.2. Khi nào dùng Local?

Dùng Local khi muốn:

- Đẩy thanh dọc theo chính chiều dài của nó.
- Dịch bảng biển theo mặt bên của bảng sau khi bảng đã xoay.
- Điều chỉnh một chi tiết nghiêng mà không phải suy nghĩ bằng hai trục world.
- Xoay thêm quanh trục riêng của đối tượng.

Đổi World sang Local không tự di chuyển, xoay hay attach Actor. Đó là đổi cách thao tác, không phải đổi nội dung cảnh.

### 3.3. Thí nghiệm 100 cm theo hai hệ trục

Tạo một thanh với kích thước dài theo X. Đặt:

```text
Location world ban đầu = (400, 400, 200)
Rotation = Roll 0, Pitch 0, Yaw 45
Scale = (4, 0.2, 0.2)
Không có parent; không dùng editor pivot offset
```

Thực hiện hai phép thử độc lập, luôn trở về transform ban đầu trước phép thử tiếp theo:

| Phép thử | Dịch chuyển mong muốn | Location world kỳ vọng |
|---|---|---|
| A | +100 theo World X | (500, 400, 200) |
| B | +100 dọc Local X của thanh | Xấp xỉ (470.7107, 470.7107, 200) |

Lý do của B là hình chiếu của đoạn dài 100 ở góc 45°:

```text
Delta X world = 100 × cos(45°) ≈ 70.7107
Delta Y world = 100 × sin(45°) ≈ 70.7107
Delta Z world = 0
```

Bảng là kết quả tính toán cho đúng giả định đã nêu. Khi kéo gizmo để kiểm chứng, không cần đòi chuột tạo chính xác bốn chữ số thập phân. Có thể đo khoảng dịch chuyển, quan sát hướng và dùng nhập số để đối chiếu.

Điểm quan trọng: một bước Local X hợp lệ có thể tạo Location world chứa phần thập phân. Điều này không nhất thiết là lỗi lệch lưới. Nếu yêu cầu sản phẩm là mọi module nằm trên lưới world, cần giữ hướng và mốc của bộ module phù hợp với lưới đó.

### 3.4. Local gizmo không đồng nghĩa Relative Location

Có hai câu hỏi độc lập:

- Gizmo đang hướng theo World hay Local?
- Giá trị trong Details đang được đọc theo world hay tương đối với parent?

Ví dụ parent ở X = 1000, không xoay, Scale = 1; child có Relative Location X = 200. Child nằm ở world X = 1200. Bật Local gizmo không khiến số 200 tự biến thành 1200, và không xóa quan hệ parent-child.

Khi thấy một Actor ở vị trí hợp lý nhưng Details hiển thị số bất ngờ, hãy kiểm tra attachment và chế độ hiển thị của từng thuộc tính. Đừng sửa số dựa vào giả định rằng mọi Location đều là world. Đây cũng là lý do nên bắt đầu các thí nghiệm bằng Actor không có parent.

## 4. Tìm đúng điều khiển trong phiên bản đang dùng

Trong Level Viewport, xác định ba nhóm điều khiển: Move/Rotate/Scale, coordinate space và snapping. Phím mặc định thường dùng là W để Move, E để Rotate, R để Scale. Toolbar Unreal 5.6 trở đi có cách bố trí mới so với các phiên bản cũ; một số mục có thể nằm trong menu thu gọn. Tìm theo tên tính năng và tooltip, không theo một vị trí pixel cố định. [Viewport Toolbar](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-toolbar)

Trước một lượt căn chỉnh, ghi lại:

```text
Selection: đúng một Actor
Tool: Move hoặc Rotate
Coordinate space: World hoặc Local
Translation snap: bật/tắt, bước bao nhiêu cm
Rotation snap: bật/tắt, bước bao nhiêu độ
Scale snap: bật/tắt, chế độ nào
Surface snap: bật/tắt
Pivot: mặc định hay đã có offset
```

Nếu phím tắt không giống bài học, dùng nút/menu tương ứng và kiểm tra cấu hình phím trong Editor. Không thay thiết lập dự án chỉ để một phím tắt hoạt động.

## 5. Grid snapping: xây bằng các bước có chủ đích

Unreal có bước snap riêng cho tịnh tiến, xoay và scale. Bước của một loại không điều khiển hai loại còn lại. Vertex snapping dùng phím V khi thao tác tịnh tiến; Surface Snapping có tùy chọn xoay theo pháp tuyến và khoảng cách offset. Các cơ chế này được mô tả trong tài liệu [Actor Snapping](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-snapping-in-unreal-engine).

### 5.1. Chọn bước dựa trên kích thước module

Giả sử bộ tường dùng chiều dài 400, chiều dày 20 và chiều cao 300:

- Bước 100 phù hợp dựng bố cục thô.
- Bước 10 phù hợp xử lý chiều dày và chân tường.
- Bước 1 dành cho chi tiết có yêu cầu thực sự nhỏ hơn.
- Không dùng bước cực nhỏ để bù một pivot sai hoặc mesh dài 397 thay vì 400.

Những giá trị trên là quy ước của ca thực hành. Một dự án dùng module 256 có thể chọn hệ lưới khác. Quan trọng là kích thước, pivot và lưới cùng tuân theo một thỏa thuận.

Bật snap không phải lời bảo đảm rằng mọi Actor đang lệch sẽ tự trở về tọa độ chuẩn. Actor ở X = 3 cần được kiểm tra và thiết lập lại mốc khi yêu cầu là X phải là bội của 10, chẳng hạn 0, 10 hoặc 20. Không dùng việc bật nút snap thay cho đọc transform.

### 5.2. Lập một hàng tường không tích lũy sai số

Với Wall_A ở (200, -10, 150), tạo Wall_B cùng kích thước và đặt X = 600. Tâm hai khối cách 400, đúng bằng chiều dài mỗi khối.

```text
Wall_A: tâm X = 200; phạm vi X = [0, 400]
Wall_B: tâm X = 600; phạm vi X = [400, 800]
Đường tiếp giáp kỳ vọng: X = 400
```

Có thể duplicate bằng lệnh Duplicate hoặc Alt-kéo Move gizmo rồi kiểm tra lại tọa độ. Bước snap giúp thao tác đều; bảng tọa độ mới là cơ sở xác nhận hàng tường.

Nếu tâm Wall_B là 610, khe hở rộng 10. Nếu tâm là 590, hai khối chồng 10. Không nên scale Wall_B để lấp khe hở trước khi kiểm tra khoảng cách tâm.

### 5.3. Rotation snapping cần một hướng chuẩn

Chọn góc dựa trên ý định thiết kế:

| Góc bước minh họa | Mục đích |
|---|---|
| 90° | Đổi hướng module vuông góc |
| 45° | Hành lang chéo hoặc bố cục bát giác |
| 15° | Tinh chỉnh có kiểm soát |
| Tắt snap | Bố trí hữu cơ, sau đó vẫn kiểm tra số |

Khi bài yêu cầu hướng đúng 90°, nhập mốc Rotation rõ ràng hoặc xuất phát từ hướng chuẩn đã kiểm tra. Không giả định Actor vốn lệch 7° sẽ tự trở thành 90° chỉ vì vừa bật bước 15°.

Trong Details, phân biệt Roll, Pitch và Yaw. Với ví dụ xoay trên mặt bằng ngang, đổi Yaw; không vô tình xoay Pitch làm tường nghiêng ra khỏi phương đứng.

### 5.4. Scale snapping không phải “snap chiều dài theo centimet”

Trong chế độ scale cộng, bước 0.25 làm hệ số thay đổi theo bước đó; với mesh gốc dài 100 cm, chênh Scale X từ 1 đến 1.25 tạo chênh chiều dài 25 cm. Cùng bước đó với mesh gốc dài 400 cm lại tạo chênh 100 cm.

Nếu dự án dùng scale theo phần trăm, cần nhận biết chế độ trước khi áp dụng phép tính. Với bộ module tái sử dụng, nên có kích thước asset đúng từ đầu và tránh scale tùy tiện từng instance.

Scale không đồng đều có ích cho khối blockout trong bài, nhưng không phải giải pháp mặc định cho mesh hoàn thiện có vật liệu, collision hoặc chi tiết trang trí. Khi đổi kích thước, hãy kiểm tra riêng hình ảnh và vùng va chạm.

## 6. Pivot: xác định điểm bám và tâm xoay

Pivot không nhất thiết nằm ở tâm hình học. Một chân đèn thích hợp với pivot ở đáy; một đoạn tường có thể dùng pivot ở góc; một cánh cửa cần trục bản lề. Chọn điểm theo thao tác muốn thực hiện, không theo thói quen luôn đặt ở giữa.

### 6.1. Ba thứ thường bị gọi chung là pivot

| Loại | Phạm vi | Dùng cho |
|---|---|---|
| Pivot thao tác tạm thời trong Editor | Lượt thao tác/selection hiện tại | Xoay hoặc căn một lần |
| Pivot offset được lưu cho Actor | Actor instance trong Editor | Duy trì điểm thao tác khi dựng cảnh |
| Gốc của mesh hoặc component trong hierarchy | Dữ liệu asset/cấu trúc Actor | Quy ước tái sử dụng và chuyển động trong game |

Có thể di chuyển pivot tạm bằng chuột giữa tại tâm gizmo hoặc dùng Alt + chuột giữa trên vị trí muốn đặt; menu ngữ cảnh có Pivot > Set as Pivot Offset để lưu offset cho Actor. Thao tác cụ thể có thể thay đổi theo cấu hình Editor. [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine)

**Không dùng editor pivot offset như một bản lề gameplay.** Thuộc tính PivotOffset của AActor được Epic mô tả là chỉ dùng trong Editor. Di chuyển gizmo đến mép cánh cửa không tự thay đổi gốc của mesh hoặc làm một lệnh xoay component trong game sử dụng điểm đó. [AActor API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5)

### 6.2. Thử pivot tạm trên một thanh

1. Tạo bản sao của một thanh, đặt trong khu vực thử nghiệm trống.
2. Chọn Move để nhìn rõ tâm gizmo.
3. Dời pivot thao tác tới một đầu thanh.
4. Đổi sang Rotate và xoay một góc nhỏ.
5. Quan sát đầu thanh gần pivot và đầu ở xa.
6. Undo phép xoay; sau đó bỏ chọn rồi chọn lại để kiểm tra tính tạm thời của pivot.

Nếu pivot nằm ở đầu thanh, đầu đó là điểm neo hình học của phép xoay; đầu còn lại đi theo cung tròn. Nếu thanh quay “văng” khỏi vị trí mong muốn, kiểm tra có đang dùng pivot bên ngoài hình học hay không.

Không cần lưu pivot offset cho thí nghiệm một lần. Nếu đã lưu, dùng tùy chọn Reset Pivot Offset khi muốn trở về quy ước mặc định rồi kiểm tra lại, tránh để một offset ẩn ảnh hưởng các thao tác sau.

### 6.3. Sửa pivot asset là quyết định có phạm vi rộng hơn

Modeling Mode có công cụ Edit Pivot. Khi Accept, thay đổi được bake vào Static Mesh asset và tác động tới các instance dùng asset đó. Nếu chỉ muốn thử nghiệm, hãy tạo bản sao asset độc lập, kiểm tra các instance liên quan và cân nhắc tùy chọn áp dụng cho LOD. Đừng sửa trực tiếp một mesh dùng chung mà chưa kiểm tra phạm vi ảnh hưởng. [Edit Pivot](https://dev.epicgames.com/documentation/en-us/unreal-engine/edit-pivot-tool-in-unreal-engine)

Một bản sao Actor trong level vẫn có thể dùng cùng Static Mesh asset. Vì vậy, chỉ duplicate Actor không đồng nghĩa đã cô lập dữ liệu mesh.

Chọn cách sửa dựa trên mục tiêu:

- Chỉ cần dựng một instance thuận tiện: cân nhắc editor pivot offset.
- Cần mọi module nhập vào có cùng điểm bám: thống nhất origin của asset trong quy trình tạo nội dung.
- Cần cánh cửa xoay trong game: thiết kế hierarchy với component bản lề hoặc asset có gốc phù hợp.
- Cần thử một thay đổi phá vỡ quy ước cũ: tạo bản sao asset và kiểm tra trước khi thay thế.

## 7. Vertex snapping: khớp điểm trước, kiểm tra cạnh sau

Grid snapping trả lời “di chuyển theo bước bao nhiêu”. Vertex snapping trả lời “đưa điểm bám này tới đúng đỉnh nào”. Nó hữu ích khi lắp đầu ống, góc sàn hoặc đoạn lan can có điểm nối rõ.

Một quy trình thực hành:

1. Chọn một mesh nguồn đơn giản, dễ nhận ra các đỉnh.
2. Xác định đỉnh nguồn cần dùng làm điểm bám.
3. Điều chỉnh pivot thao tác tới điểm nguồn; khi kết hợp bắt đỉnh, xác nhận gizmo nằm đúng đỉnh chứ không chỉ gần nó.
4. Dùng Move, giữ V và đưa điểm bám tới đỉnh đích trên mesh còn lại.
5. Thả thao tác rồi quan sát từ ít nhất hai hướng.
6. Nếu chỉ là pivot tạm, bỏ chọn và kiểm tra lại transform cùng vị trí hình học.

Dùng hai khối hộp trước khi thử mesh có hàng nghìn đỉnh. Một góc đang thấy ở màn hình có thể thuộc mặt trước, trong khi đỉnh bị bắt lại nằm phía sau.

### Một điểm trùng chưa đủ kết luận hai module khớp

Hai thanh có thể cùng đặt đầu tại (0, 0, 0), nhưng một thanh quay 5° so với thanh kia. Điểm nối trùng, cạnh và mặt vẫn không liên tục. Do đó, kiểm tra theo thứ tự:

```text
Điểm bám đúng?
    -> Hướng trục đúng?
    -> Kích thước đúng?
    -> Mặt tiếp xúc đúng?
```

Nếu đầu một đoạn tường đã khớp mà đầu còn lại hở, đừng tiếp tục kéo điểm nối. Kiểm tra chiều dài và Rotation của đoạn đó. Dịch chuyển tịnh tiến không thể sửa sai số về góc.

## 8. Surface snapping: tiếp xúc là một ràng buộc khác

Đặt đồ lên mặt dốc khác với lắp module theo lưới. Surface snapping cho phép căn Actor theo bề mặt; tùy chọn Rotate to Surface Normal quyết định có xoay theo pháp tuyến hay không, còn Surface Offset tạo khoảng cách có chủ đích. Phím End có thể đưa Actor được chọn tới bề mặt gần theo cơ chế snap của Editor. [Actor Snapping](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-snapping-in-unreal-engine)

Thử với một mặt phẳng nghiêng và một khối hộp nhỏ:

- Lượt 1: không xoay theo pháp tuyến, để vật giữ tư thế ban đầu.
- Lượt 2: bật xoay theo pháp tuyến, so sánh hướng các trục của vật với mặt nghiêng.
- Lượt 3: thêm một offset nhỏ đã biết, ví dụ 5 cm, rồi kiểm tra khoảng hở.

Đừng dùng kết quả nhìn từ trên làm bằng chứng vật đã tiếp xúc đúng. Hãy quan sát cạnh bên; mesh có đáy không phẳng hoặc origin đặt khác dự kiến có thể cho cảm giác nổi hay chìm.

Đây là thao tác dựng cảnh, không phải lệnh “bật vật lý cho vật tự rơi xuống”. Sau khi căn, mô phỏng vật lý hoặc logic di chuyển trong game vẫn có thể làm vật đổi vị trí.

Khi kết quả khó giải thích:

1. Tắt Surface Snapping tạm thời để loại bỏ một ràng buộc.
2. Kiểm tra pivot, hướng mặt và offset.
3. Kiểm tra bề mặt mà Editor thực sự đang bắt, đặc biệt khi có nhiều lớp hình học.
4. Xem collision riêng nếu mục tiêu còn bao gồm va chạm của người chơi.
5. Chỉ bật lại cơ chế cần cho thao tác tiếp theo.

Không coi việc bề mặt hiển thị chạm nhau là bằng chứng collision cũng khớp. Hai việc phải được kiểm tra riêng.

## 9. Sản phẩm mẫu: góc thử nghiệm căn chỉnh

Ta tạo một level thử nhỏ gồm sàn 800 × 800 cm, hai đoạn tường và một thanh kiểm tra Local. Mục tiêu là có một cảnh mà người khác mở lại vẫn hiểu tại sao các vật nằm ở đó.

### 9.1. Dữ kiện và chuẩn bị

Dùng khối hộp gốc 100 × 100 × 100 cm, pivot ở tâm. Không dùng parent, editor pivot offset hoặc Rotation không được liệt kê trong bảng.

Sàn gồm bốn khối, mỗi khối 400 × 400 × 20 cm. Mặt sàn cần ở Z = 0, nên tâm khối ở Z = -10.

| Actor | Location X, Y, Z | Roll, Pitch, Yaw | Scale X, Y, Z |
|---|---|---|---|
| Floor_00 | 200, 200, -10 | 0, 0, 0 | 4, 4, 0.2 |
| Floor_10 | 600, 200, -10 | 0, 0, 0 | 4, 4, 0.2 |
| Floor_01 | 200, 600, -10 | 0, 0, 0 | 4, 4, 0.2 |
| Floor_11 | 600, 600, -10 | 0, 0, 0 | 4, 4, 0.2 |
| Wall_A | 200, -10, 150 | 0, 0, 0 | 4, 0.2, 3 |
| Wall_B | 600, -10, 150 | 0, 0, 0 | 4, 0.2, 3 |
| LocalProbe | 400, 400, 200 | 0, 0, 45 | 4, 0.2, 0.2 |

Bảng là định nghĩa cảnh mục tiêu, không cần kéo chuột để đoán lại những số đã biết.

### 9.2. Trình tự dựng

1. Tạo level thử và lưu với tên dễ phân biệt, ví dụ L_AlignmentLab.
2. Tạo Floor_00 bằng số liệu bảng.
3. Bật translation snap phù hợp, duplicate để tạo ba ô còn lại.
4. Đọc lại từng Location thay vì chỉ xem tổng thể.
5. Tạo Wall_A rồi duplicate thành Wall_B, bảo đảm chênh X đúng 400.
6. Tạo LocalProbe và nhập Yaw = 45.
7. Thực hiện hai phép dịch 100 cm ở mục 3.3, Undo về mốc sau mỗi phép.
8. Tạo một bản sao Wall_B ở khu vực trống để thử pivot và vertex snapping, không làm hỏng hàng tường chuẩn.
9. Lưu level sau khi đưa LocalProbe về transform ban đầu.

Có thể đổi vật liệu màu cho hai đoạn tường để đường nối dễ quan sát. Không cần dùng ánh sáng hay hiệu ứng phức tạp: bài kiểm tra vị trí, không phải chất lượng render.

### 9.3. Cách đọc kết quả

Bốn ô sàn phải phủ X từ 0 đến 800 và Y từ 0 đến 800. Đường nối theo X là 400, đường nối theo Y là 400; tất cả mặt trên ở Z = 0.

Hai tường phủ X từ 0 đến 800. Mặt trong của tường ở Y = 0, đáy ở Z = 0, đường nối tại X = 400. Sàn và tường chạm theo hình học đã định; không cần đẩy một vật bằng mắt để “chắc là đã chạm”.

Dùng góc nhìn Top để kiểm tra mặt bằng, góc nhìn bên để kiểm tra đáy và góc phối cảnh để phát hiện chồng lấn. Một góc nhìn duy nhất có thể che lỗi.

### 9.4. Gây lỗi có kiểm soát để học chẩn đoán

Chỉ thay một biến mỗi lần:

| Thay đổi | Hiện tượng dự đoán | Cách sửa theo nguyên nhân |
|---|---|---|
| Wall_B X = 610 | Hở 10 cm tại đường nối | Đưa X về 600 |
| Wall_B X = 590 | Chồng 10 cm | Đưa X về 600 |
| Wall_B Z = 160 | Đáy cao hơn sàn 10 cm | Đưa Z về 150 |
| Wall_B Yaw = 2 | Một đầu có thể gần khớp, đầu kia lệch | Đưa hướng về mốc trước khi dịch |
| Wall_B Scale X = 3.9 | Tường ngắn hơn 10 cm | Sửa kích thước, không chỉ kéo tâm |
| Floor_11 Z = -9 | Mặt trên cao hơn các ô khác 1 cm | Sửa cao độ tâm |

Mỗi lượt ghi ba dòng: thay đổi gì, dự đoán gì, quan sát thấy gì. Nếu quan sát khác dự đoán, đừng thay thêm ba biến nữa. Kiểm tra lại giả định về asset, pivot và attachment.

### 9.5. Đầu ra bàn giao và tiêu chí chấp nhận

Sản phẩm của ca này là level L_AlignmentLab có đúng bảy Actor theo bảng mốc, kèm một bản ghi kiểm tra. Bản sao dùng thử pivot hoặc gây lỗi phải được xóa khỏi level chuẩn hoặc đưa vào level thử riêng trước khi bàn giao. Không để một bản sao nằm chồng tường làm người nhận hiểu nhầm kết quả.

Mẫu bản ghi dưới đây điền sẵn phần thiết kế; cột quan sát phải được người thực hành bổ sung bằng số và ảnh thực tế. Đây chưa phải biên bản đã chạy đạt.

```text
Level: L_AlignmentLab
Đơn vị: cm; khối nguồn: 100 x 100 x 100; pivot: tâm
Mốc: bốn Floor, hai Wall, một LocalProbe theo bảng 9.1
Không có parent; không có editor pivot offset; không bật physics cho ca hình học
Lượt World: LocalProbe (400,400,200) -> (500,400,200), rồi Undo
Lượt Local: từ mốc -> xấp xỉ (470.7107,470.7107,200), rồi Undo
Lượt lỗi: chỉ Wall_B X=610; dự đoán khe 10; sửa X=600
Bằng chứng cần đính kèm: Top, góc bên, Details của Wall_B và LocalProbe
Quan sát, phiên bản Engine và tên ảnh: ghi sau khi thực hành
Trạng thái nghiệm thu: chưa xác minh cho đến khi điền đủ bằng chứng
```

| Có sẵn | Khi kiểm tra | Điều kiện đạt kỳ vọng |
|---|---|---|
| Bốn Floor đúng asset, không xoay | Đọc transform và nhìn Top/góc bên | Phủ 0–800 theo X/Y, mặt trên cùng Z = 0, không ô chồng |
| Hai Wall cao 300 và dài 400 | Kiểm tra đường nối cùng đáy | Nối tại X = 400, đáy Z = 0, mặt trong Y = 0 |
| LocalProbe ở mốc, Yaw = 45° | Thử World rồi Local từ cùng mốc | Hai hướng dịch khác nhau như bảng 3.3; trở về mốc sau mỗi lượt |
| Wall_B vừa bị đưa tới X = 610 | Ghi lỗi rồi chỉ sửa Location X | Phát hiện khe 10 cm; X = 600 khôi phục tiếp giáp mà Scale không đổi |
| Level chuẩn đã được lưu | Mở lại và đọc bảy transform | Không còn lỗi gây thử, Actor thử hoặc offset chưa giải thích |

Khi so sánh số thập phân của phép thử Local, ghi sai số thực tế thay vì chỉ đánh dấu “trông đúng”. Có thể dùng sai số vị trí không quá 0.1 cm làm ngưỡng riêng của bài thử này nếu thao tác và số đọc cho phép; đây không phải độ chính xác được Engine cam kết cho mọi cảnh. Những mốc tọa độ nhập nguyên trong bảng 9.1 cần được đọc lại đúng số đã đặt.

### 9.6. Ba quyết định thiết kế cần giải thích khi bàn giao

1. **Khối nguồn 100 cm và pivot giữa:** cho phép suy ra phạm vi từ nửa kích thước, như tâm Z = -10 tạo sàn dày 20 có mặt trên Z = 0. Nếu dùng asset khác, phải đo lại trước, không sao chép Scale một cách máy móc.
2. **Actor không parent, không offset ẩn:** cô lập hình học cơ bản khỏi transform kế thừa. Sau khi ca đạt mới thử hierarchy riêng; như vậy một số bất ngờ trong Details không bị quy nhầm cho snapping.
3. **Mốc số liệu kết hợp nhiều góc nhìn:** bảng transform chứng minh ý định, còn Top/góc bên giúp phát hiện sai asset, xoay và chồng lấn. Chỉ dùng một trong hai sẽ bỏ sót một nhóm lỗi.
4. **Hai phép dịch có Undo về cùng mốc:** phép Local không cộng dồn lên kết quả World. Đây là điều kiện để so sánh hướng, không phải hai bước liên tiếp của một quỹ đạo.

### 9.7. Ngoại lệ: asset không đáp ứng giả định

Nếu mesh đang chọn dài 98 cm thay vì 100, Scale X = 4 chỉ cho chiều dài 392; đặt tâm Wall_A ở 200 và Wall_B ở 600 sẽ không cho tiếp giáp như ca mẫu. Không kéo hai tâm lại gần rồi vẫn báo đạt bảng gốc. Dừng lượt kiểm tra, ghi kích thước sai, đổi sang khối nguồn đúng 100 cm hoặc xây một bộ mốc mới có ghi rõ giả định thay thế. Bản bàn giao của bài này chỉ được nghiệm thu theo bảng 9.1 khi khối nguồn thật sự đáp ứng giả định.

Nếu Actor đã có parent hoặc editor pivot offset từ thao tác trước, trước hết ghi lại trạng thái đó và dùng một Actor thử độc lập ở mốc sạch; không reset hàng loạt tài sản đang dùng trong màn chơi thật để ép nó khớp bài tập.

## 10. Nối kiến thức Editor với một bản lề thật trong hierarchy

Một cấu trúc component có thể tạo điểm xoay tái sử dụng mà không sửa Static Mesh asset. Scene Component có transform và có thể làm cha của component khác; transform của Root Component xác định transform Actor. [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine)

Ví dụ độc lập: một cánh cửa rộng 200 theo Y, dày 20 theo X, cao 240 theo Z. Dùng Blueprint Actor thử nghiệm, không cần Event Graph:

```text
BP_AlignmentDoor
└── Root (Scene Component, Scale 1)
    └── Hinge (Scene Component, Scale 1)
        └── DoorMesh (Static Mesh Component)
```

Cấu hình trong Blueprint:

| Component | Relative Location | Relative Rotation | Relative Scale |
|---|---|---|---|
| Hinge | 0, 0, 0 | 0, 0, 0 | 1, 1, 1 |
| DoorMesh, khối gốc 100 cm | 0, 100, 120 | 0, 0, 0 | 0.2, 2, 2.4 |

Giả định Actor đặt tại world origin, không xoay, Scale = 1. Khi Hinge chưa xoay:

```text
DoorMesh phủ:
X từ -10 đến 10
Y từ 0 đến 200
Z từ 0 đến 240

Trục bản lề nằm trên đường X=0, Y=0.
```

Chọn Hinge trong Blueprint Viewport và đổi Relative Yaw từ 0 sang 90. Cánh cửa phải đi theo Hinge vì DoorMesh là con của nó. Tâm DoorMesh đi từ (0, 100, 120) tới xấp xỉ (-100, 0, 120), trong khi trục Hinge không tịnh tiến.

Đây là phép thử cấu trúc bằng transform trong Editor, không phải một hệ thống cửa chơi được. Muốn cửa hoạt động trong game cần logic điều khiển xoay Hinge, trạng thái mở/đóng và các kiểm tra va chạm phù hợp.

Nếu chỉ đổi editor pivot offset của Actor rồi xoay DoorMesh bằng logic khác, đừng kỳ vọng có cùng kết quả. Phải xác định component nào thực sự nhận Rotation và gốc của component đó nằm ở đâu.

Đặt Scale không đồng đều ở DoorMesh thay vì Hinge trong ca này để trục bản lề giữ quy ước đơn giản. Khi hierarchy có parent scale hoặc nhiều cấp xoay phức tạp, cần kiểm tra transform theo từng cấp, không tiếp tục áp dụng công thức không-parent của mục 3.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đã bật snap nhưng hai tường vẫn hở | Kích thước gốc, Scale hoặc pivot không đúng quy ước; hai tâm cách 400 vẫn hở nếu mesh thực tế dài 398. Bước lưới không sửa hình học asset. | Đọc kích thước nguồn và phạm vi hai khối trước; chuẩn hóa mesh hoặc bảng mốc, rồi đặt đúng tâm. Không dùng scale tùy tiện để vá khe. |
| Kéo theo X mà thanh đi chéo mặt bằng | Local X đang xoay theo thanh; sửa Rotation để ép đường đi thẳng có thể phá hướng đã thiết kế. | Nhìn nhãn hệ trục; dùng World X nếu cần dịch theo level, giữ Local X nếu cần đi dọc thanh. Đổi hệ thao tác trước khi sửa Rotation. |
| Đã đặt pivot ở cạnh nhưng vào game cửa vẫn xoay ở tâm | Editor pivot offset chỉ đổi điểm thao tác trong Editor, không đổi gốc component đang nhận Rotation; chỉnh thêm offset không sửa được hierarchy runtime. | Xác định Blueprint/C++ đang xoay component nào; đặt Hinge làm cha của DoorMesh với offset mesh rõ ràng, hoặc dùng asset có origin phù hợp. |
| Duplicate Actor rồi Edit Pivot khiến nhiều vật cùng thay đổi | Các Actor vẫn dùng chung Static Mesh asset; Accept trong công cụ sửa asset ảnh hưởng các instance dùng nó. | Dừng sửa, Undo nếu phù hợp và kiểm tra tham chiếu; tạo bản mesh độc lập trước khi thử. Phân biệt duplicate Actor với tạo asset riêng. |
| Hai đỉnh đã khớp nhưng mặt vẫn chồng hoặc đầu xa vẫn hở | Một điểm trùng không ràng buộc góc quay, độ dày hay chiều dài; dịch thêm có thể phá điểm vừa căn. | Kiểm tra Rotation, kích thước và mặt cần tiếp giáp từ ít nhất hai hướng; sửa nguyên nhân góc/kích thước thay vì tiếp tục kéo điểm nối. |
| Nhập Location làm nhiều vật dồn vào nhau | Selection có nhiều Actor với Multiple Values; nhập cùng số ghi đè thuộc tính đó của tất cả, làm mất khoảng cách nội bộ. | Undo và kiểm tra selection; nhập mốc cho từng Actor, hoặc dùng gizmo dịch nhóm theo một delta khi muốn giữ bố cục. |
| Vật đã căn đúng nhưng đổi vị trí khi Play | Physics hoặc logic transform thay đổi điều kiện ban đầu; dựng cảnh không vô hiệu hóa mô phỏng hay mã chạy. | Tách ca hình học trong Editor khỏi ca runtime; kiểm tra physics, component nhận transform và logic di chuyển. Không tiếp tục bù Location ban đầu khi chưa biết nguồn thay đổi. |

## 12. Bài thực hành

### Bài 1 (A): tính tâm thay vì kéo thử

Một đoạn lan can dài 300 cm, pivot ở tâm, nằm dọc X. Đoạn đầu có tâm X = 150. Hãy xác định tâm của hai đoạn tiếp theo để ba đoạn ghép liên tục từ X = 0, không hở và không chồng.

Sau đó đổi pivot giả định sang đầu trái của mỗi đoạn. Những Location X nào sẽ phù hợp với cùng hình học? Nộp hai hàng tọa độ cho ba đoạn và khoảng X mỗi đoạn phủ, ghi rõ không có parent, không xoay và không scale thêm.

### Bài 2 (B): chọn hệ trục đúng

Một thanh có Roll = Pitch = 0, Yaw = 30°, Scale = 1, không có parent và không có editor pivot offset, bắt đầu ở world (0, 0, 100). Bạn muốn đẩy dọc chiều dài Local X thêm 200 cm. Nộp phép tính và một hàng Location cuối làm tròn 0.01 cm:

1. Dự đoán Delta X world và Delta Y world.
2. Dự đoán Location cuối.
3. Giải thích tại sao nhập thêm 200 vào Location X world không tương đương.

### Bài 3 (C): tìm lỗi bằng một biến

Hai tường dùng khối nguồn 100 cm, pivot tâm, không parent và không xoay. Cả hai có Scale = (4, 0.2, 3); Wall_A ở (200, -10, 150), Wall_B ở (600, -10, 155). Sàn có mặt trên Z = 0. Nộp bảng phạm vi Z của hai tường, độ hở đáy Wall_B với sàn và đúng một trường cần sửa. Không thay Scale để giải bài này; giải thích vì sao tịnh tiến theo X không chữa lỗi đó.

### Bài 4 (D): chọn đúng loại pivot

Bạn có ba yêu cầu:

- Xoay một chiếc ghế quanh một góc bàn để bố trí cảnh một lần.
- Tạo cánh cửa dùng lại ở nhiều level và xoay khi người chơi tương tác.
- Chuẩn hóa điểm bám ở chân của mọi cột trong một bộ mesh.

Giả định các ghế và cột hiện dùng asset chung, còn cửa cần giữ asset nguồn nguyên vẹn. Nộp bảng ba hàng, mỗi hàng có giải pháp, phạm vi bị ảnh hưởng, một phép kiểm tra và một rủi ro nếu chọn sai. Với cửa, phác thảo hierarchy tối thiểu; không cần viết logic tương tác.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1 (A):** Với pivot tâm, ba tâm X là 150, 450, 750; phạm vi lần lượt [0, 300], [300, 600], [600, 900]. Với pivot tại đầu trái, origin X là 0, 300, 600 và phạm vi hình học không đổi. Hai bộ Location khác vì cùng hình học được đo từ hai loại điểm gốc, không phải vì đoạn lan can đổi chiều dài.
2. **Bài 2 (B):** Delta world = (200 cos 30°, 200 sin 30°, 0), xấp xỉ (173.2051, 100, 0). Location cuối làm tròn là (173.21, 100, 100). Nhập thêm 200 vào World X tạo delta (200, 0, 0), nên lệch hướng Local X đã nghiêng 30°; Z giữ nguyên vì không có Pitch/Roll hay parent làm đổi giả định.
3. **Bài 3 (C):** Hai tường cao 300; Wall_A phủ Z từ 0 tới 300, Wall_B từ 5 tới 305. Wall_B hở sàn 5 cm; sửa duy nhất Location Z từ 155 về 150. Tịnh tiến X không đổi đáy Z, còn giảm Scale sẽ thay cả chiều cao và phá quy ước module.
4. **Bài 4 (D):** Ghế dùng pivot thao tác tạm ở góc bàn, kiểm tra cung xoay rồi bỏ chọn để không để offset ẩn; không cần sửa asset chung. Cửa dùng Root → Hinge → DoorMesh, đặt DoorMesh lệch từ Hinge và thử xoay Hinge để chứng minh trục đứng yên; editor pivot offset không tạo cấu trúc runtime này. Bộ cột cần origin thống nhất ở asset nguồn hoặc bản sao được quản lý có chủ đích; kiểm tra các instance đang tham chiếu trước khi Accept. Rủi ro tương ứng là lưu nhầm offset cho thao tác một lần, cửa xoay ở tâm và các cột cũ đổi vị trí do sửa asset dùng chung.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bật translation snap 10 cm chưa chứng minh được một tường có kích thước phù hợp với bộ module 400 cm?
2. Đổi World sang Local gizmo có tự thay đổi quan hệ parent-child hoặc giá trị world của Actor không?
3. Một điểm nối vertex đã trùng nhưng hai mặt còn lệch. Những loại sai số nào vẫn có thể tồn tại?
4. Khi nào cần phân biệt editor PivotOffset với origin của component nhận lệnh xoay?
5. Tại sao tăng Surface Offset có thể làm vật nổi lên dù đã bật Rotate to Surface Normal?
6. Vì sao cần nghiệm thu collision riêng, ngay cả khi hình ảnh sàn và tường đã tiếp xúc đúng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Snap điều khiển bước/ràng buộc transform, không thay kích thước mesh. Phải đọc kích thước nguồn nhân Scale và tính phạm vi hai tường; mesh dài 398 vẫn không thành 400 chỉ vì bật lưới.
2. Không. Gizmo đổi hướng thao tác cho lượt tiếp theo; Actor không tự di chuyển, bỏ parent hoặc chuyển đổi giá trị Details chỉ do đổi chế độ. Hệ hiển thị thuộc tính relative/world vẫn cần được kiểm tra riêng.
3. Rotation, chiều dài, độ dày và lựa chọn mặt tiếp giáp vẫn có thể sai. Một điểm trùng chỉ đáp ứng ràng buộc vị trí tại điểm đó, không chứng minh hai vật cùng hướng hay toàn bộ mặt khớp.
4. Khi kết quả xoay trong game phải đi quanh một bản lề cụ thể. PivotOffset là tiện ích Editor; component thực sự nhận Rotation và cấu trúc cha-con mới quyết định điểm xoay runtime trong ví dụ cửa.
5. Xoay theo pháp tuyến điều khiển hướng, còn Surface Offset đặt khoảng cách có chủ đích giữa Actor và mặt bắt. Hai tùy chọn giải quyết hai điều khác nhau; phải đọc offset và quan sát cạnh bên trước khi kết luận snap bị lỗi.
6. Bề mặt render và hình học collision không nhất thiết trùng nhau. Cảnh có thể nhìn khít nhưng người chơi mắc ở đường nối hoặc đi xuyên; ca căn chỉnh chỉ chứng minh hình học hiển thị theo giả định, không thay lượt kiểm tra va chạm.

</details>

## Checklist nghiệm thu

- [ ] Ghi phiên bản Engine và tên level thử; không mô tả phép thử chưa chạy là đã đạt.
- [ ] Xác nhận khối nguồn đúng 100 cm, pivot tâm và Scale được đọc theo từng trục.
- [ ] Đọc lại bảy transform của level chuẩn, không còn Actor thử chồng lên sản phẩm.
- [ ] Kiểm tra bốn mặt sàn cùng Z = 0 và phủ liên tục X/Y từ 0 đến 800.
- [ ] Kiểm tra đáy hai Wall tại Z = 0, đường nối X = 400, mặt trong Y = 0 bằng ít nhất hai hướng.
- [ ] Thử World và Local từ cùng mốc, ghi kết quả rồi Undo; không cộng dồn hai delta.
- [ ] Ghi bước snap, loại snap và hệ trục đang dùng, không để surface offset không rõ mục đích.
- [ ] Gây lỗi Wall_B X = 610 trên bản thử, nhận diện khe 10 cm và phục hồi chỉ bằng đúng trường.
- [ ] Phân biệt pivot tạm, editor pivot offset và asset/hierarchy; kiểm tra tham chiếu trước khi sửa asset chung.
- [ ] Lưu rồi mở lại level; đối chiếu bằng chứng với bảng mốc và đánh dấu riêng phần collision/runtime chưa kiểm chứng.

## 13. Mang quy ước căn chỉnh vào công việc hằng ngày

Trước khi dựng một cụm module, ghi ngắn gọn chiều dài chuẩn, điểm bám, trục chạy dọc và bước snap. Khi bàn giao, người tiếp theo cần biết “đoạn này dài 400, pivot giữa, đáy ở Z = 0 khi tâm Z = 150”, thay vì chỉ thấy một ảnh màn hình đẹp.

Khi cảnh phức tạp hơn, kiểm tra theo thứ tự: asset và kích thước, pivot, hierarchy, hệ trục thao tác, rồi đến snap. Thứ tự này giúp tránh sửa nhầm hậu quả bằng một loạt offset khó truy vết.

Bài học cốt lõi là: **snapping đặt ra bước hoặc mục tiêu căn, pivot xác định điểm thao tác, còn coordinate space quyết định hướng biến đổi**. Chỉ khi cả ba cùng phù hợp với hình học và ý định thiết kế, căn chỉnh mới chính xác và có thể lặp lại.

## Tài liệu tham khảo

Các trang dưới đây là tài liệu Epic; hãy chọn đúng phiên bản Engine của dự án nếu giao diện hoặc lựa chọn trong menu khác hình minh họa.

- [Actor Snapping](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-snapping-in-unreal-engine): các cơ chế snap và thiết lập liên quan.
- [Transforming Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine): chỉnh transform bằng số, gizmo và pivot.
- [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine): hệ trục và không gian tọa độ.
- [Viewport Toolbar](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-toolbar): vị trí tính năng theo thế hệ toolbar.
- [Edit Pivot](https://dev.epicgames.com/documentation/en-us/unreal-engine/edit-pivot-tool-in-unreal-engine): tác động của chỉnh pivot trên Static Mesh asset.
- [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine): transform và cấu trúc Scene Component.
- [Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine): quy ước đơn vị.
- [AActor API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5): phân biệt PivotOffset dùng trong Editor.
