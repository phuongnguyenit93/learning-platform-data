# Đặt, chọn và biến đổi Actor bằng công cụ trong Editor

> **Trọng tâm bài học:** Đặt đúng Actor chỉ là bước đầu; cần xác nhận đúng instance, mốc biến đổi và kết quả hình học sau mỗi lần sửa. **Nguyên tắc cốt lõi:** chọn đúng → kiểm tra hệ trục và pivot → thao tác → đọc lại số → đối chiếu từ góc khác, không nghiệm thu chỉ vì một ảnh phối cảnh trông hợp lý.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tài nguyên trong Content Browser với một Actor đã đặt trong Level.
- Chọn đúng một hoặc nhiều Actor, kiểm tra selection trước khi sửa.
- Sử dụng Move, Rotate, Scale kết hợp nhập số để bố trí đối tượng có kiểm soát.
- Phân biệt World/Local của gizmo với World/Relative của trường Transform.
- Dựng một bố cục theo bảng tọa độ, tự phát hiện lỗi sai trục, sai pivot hoặc chọn nhầm.

## 1. Bối cảnh và điều kiện thực hành

Một màn chơi bắt đầu từ những thao tác rất nhỏ: kéo một khối vào cảnh, chọn đúng khối đó, đặt nó xuống sàn và xoay nó theo lối đi. Tuy nhiên, kéo chuột cho đến khi “trông có vẻ đúng” không phải một quy trình có thể lặp lại. Khi cảnh có hàng trăm đối tượng, bạn cần biết đang sửa **Actor nào**, biến đổi theo **hệ trục nào**, lấy **điểm nào** làm mốc và dùng **số liệu gì** để xác nhận kết quả.

Bài này hướng dẫn thao tác trong Level Editor của Unreal Engine, từ đặt một Actor đến dựng một khu trưng bày nhỏ bằng các khối đơn giản. Mục đích là hình thành nền tảng để sau này bố trí Blueprint Actor, hiệu ứng Niagara, nhân vật hoặc các đối tượng phục vụ Gameplay Framework. Bài không yêu cầu lập trình C++, không chỉnh sửa mesh nguồn và không triển khai logic gameplay.

**Điều kiện:** có một dự án mở được trong Unreal Editor, một Level thử nghiệm được phép sửa và chuột có nút giữa nếu muốn thử thao tác pivot. Không cần Starter Content, plugin hoặc gói tài nguyên bên ngoài.

Các tên công cụ và phím mặc định trong bài được đối chiếu với tài liệu **Unreal Engine 5.6**. Đây là mốc tham chiếu, không phải tuyên bố về phiên bản mới nhất. Nếu giao diện hoặc phím đã được tùy chỉnh, hãy tìm công cụ theo tên và tooltip thay vì cố bấm đúng vị trí trong ảnh hướng dẫn cũ. Phím tắt chỉ được thử khi Viewport đang có focus và bạn không nhập văn bản trong một ô dữ liệu. [Viewport Controls](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-controls-in-unreal-engine?application_version=5.6)

> Các tọa độ và kết quả dưới đây là **đề bài minh họa và kết quả dự kiến**, không phải nhật ký một phiên Unreal Editor đã chạy. Người học cần tự quan sát, lưu Level và xác nhận lại trên dự án của mình.

## 2. Hiểu đối tượng trước khi kéo chuột

### 2.1. Asset, Actor instance và Component không phải một thứ

Hãy hình dung một mẫu khối gỗ và các khối gỗ được đặt trong phòng:

| Khái niệm | Vai trò trong bài | Câu hỏi để nhận diện |
| --- | --- | --- |
| Asset | Tài nguyên dùng làm đầu vào, ví dụ một Static Mesh | Tôi đang chọn tài nguyên trong Content Browser hay một vật thể trong cảnh? |
| Actor instance | Một đối tượng cụ thể trong Level | Tôi muốn di chuyển bản đặt nào? |
| Component | Một phần cấu thành Actor, ví dụ thành phần chứa mesh | Tôi đang sửa Transform của cả Actor hay của thành phần bên trong? |
| Camera của Editor | Góc nhìn phục vụ biên tập | Tôi vừa di chuyển vật thể hay chỉ thay đổi cách nhìn? |

Một Actor có thể đặt trong Level; với Actor có Root Component dạng Scene Component, Transform của Actor được lấy từ Root Component. Các Scene Component con có thể có Transform tương đối riêng. Vì vậy, mesh nhìn thấy lệch khỏi gốc chưa chắc do Location của Actor sai. [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6)

Trong bài này, chỉ dùng các Static Mesh Actor đơn giản và thao tác ở **cấp Actor trong Level Editor**. Nếu vô tình mở Blueprint Editor rồi chọn một Component, hãy quay lại Level Editor trước khi thực hiện bảng tọa độ.

**Ví dụ:** hai Actor cùng tham chiếu một mesh Cube vẫn có thể có Location khác nhau. Di chuyển Actor thứ nhất trong Level không có nghĩa bạn đã thay đổi vị trí của mọi Actor dùng mesh đó. Ngược lại, sửa chính tài nguyên mesh là một loại thay đổi khác, không thuộc thao tác bố trí đang học.

### 2.2. Bốn nơi cần nhìn trong mỗi lượt sửa

Không cần giữ mọi panel mở, nhưng cần hiểu trách nhiệm của chúng:

1. **Place Actors hoặc Content Browser:** nơi lấy đối tượng để đặt.
2. **Viewport:** nơi quan sát hình học và dùng gizmo.
3. **Outliner:** nơi xác định đúng instance bằng tên.
4. **Details:** nơi đọc và nhập giá trị.

Một vòng sửa tốt có dạng:

```mermaid
flowchart TD
    A["Chọn Actor bằng nhãn hoặc hình"] --> B{"Đúng instance và đúng cấp Actor?"}
    B -->|Chưa đúng| A
    B -->|Đúng| C["Đọc trạng thái đầu và chọn mốc World hoặc Local"]
    C --> D["Chọn Move, Rotate hoặc Scale và bước snap"]
    D --> E["Thực hiện một thay đổi có giới hạn"]
    E --> F["Đọc lại Location, Rotation và Scale"]
    F --> G["Quan sát từ góc nhìn thứ hai"]
    G --> H{"Số liệu và hình học cùng đạt?"}
    H -->|Không| I["Undo hoặc phục hồi số gốc rồi khoanh vùng"]
    I --> C
    H -->|Có| J["Giữ thay đổi, lưu và xác nhận lại"]
```

Đây là thói quen làm việc đề xuất cho bài học, không phải một lệnh tự động của Unreal. Đặc biệt, “nhìn từ góc khác” giúp phân biệt một vật đặt trên mặt sàn với một vật chỉ tình cờ trùng sàn trên ảnh phối cảnh.

## 3. Đặt Actor: tạo đúng instance, rồi mới tinh chỉnh

### 3.1. Đặt từ Place Actors

Mở **Place Actors** từ menu Window nếu panel chưa hiện. Tìm hình **Cube** trong nhóm Shapes, kéo vào Level Viewport rồi thả. Sau đó, chọn Actor mới trong Outliner và kiểm tra Details. Các loại Actor từ panel này có thể được đặt bằng kéo-thả. [Placing Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/placing-actors-in-unreal-engine?application_version=5.6)

Ngay sau khi thả, thực hiện ba việc:

- Đổi Actor Label thành tên có ý nghĩa, chẳng hạn `EXH_Floor`.
- Kiểm tra mesh và Transform đang được hiển thị đúng.
- Nhập giá trị khởi đầu rõ ràng thay vì coi vị trí chuột thả là vị trí cuối.

Trong bài, tiền tố `EXH_` chỉ là quy ước đặt tên để dễ lọc khu trưng bày. Nó không tạo một kiểu Actor mới và không thay thế cấu trúc quản lý nội dung của dự án.

### 3.2. Đặt từ Content Browser

Nếu đã có Static Mesh hoặc Blueprint phù hợp, kéo tài nguyên từ Content Browser vào Viewport. Với Static Mesh, thao tác này tạo một StaticMeshActor; với Blueprint có thể đặt trong Level, nó đặt một instance của Blueprint. Không phải mọi loại asset đều là một vật thể có thể kéo vào cảnh theo cùng cách. [Placing Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/placing-actors-in-unreal-engine?application_version=5.6)

Trong bài tập khối hộp, hãy dùng **cùng một loại Cube chuẩn đã xác nhận kích thước**, thay vì trộn nhiều mesh có tỷ lệ nhập khác nhau. Nếu không, cùng Scale `1,1,1` có thể cho những kích thước hình học khác nhau và làm hỏng bảng tính.

### 3.3. Nhân bản có chủ đích

Sau khi có một cột mẫu đúng, bạn không cần kéo thêm một Cube mới rồi cấu hình lại từ đầu. Có thể giữ `Alt` và kéo mũi tên Move để tạo bản sao đồng thời di chuyển nó. Tài liệu cũng liệt kê `Ctrl+W` là phím nhân bản tại cùng tọa độ. [Transforming Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine?application_version=5.6)

Với bản sao chồng lên nguồn, hình ảnh có thể trông như chưa có gì xảy ra. Hãy xác nhận trong Outliner, đổi nhãn ngay và nhập vị trí đích. Không nhân bản liên tục để “thử lại” khi chưa kiểm tra selection; bạn có thể tạo nhiều đối tượng chồng khít mà không nhận ra.

## 4. Chọn Actor: làm cho selection trở thành thứ có thể kiểm chứng

### 4.1. Chọn trực tiếp và chọn theo tên

Nhấp chuột trái vào Actor trong Viewport để chọn. Giữ `Ctrl` khi nhấp một Actor chưa chọn để thêm, hoặc nhấp một Actor đã chọn để bỏ khỏi selection. Trong Outliner, `Ctrl` giúp chọn các dòng rời nhau, còn `Shift` chọn một khoảng dòng. Selection ở Outliner và Viewport tương ứng với nhau. [Selecting Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/selecting-actors-in-unreal-engine?application_version=5.6)

Khuyến nghị thực hành:

- **Vật rõ ràng, ít che khuất:** chọn trong Viewport.
- **Vật mảnh hoặc nằm sau vật khác:** chọn bằng nhãn trong Outliner.
- **Nhiều vật cùng tiền tố:** lọc danh sách rồi chọn có kiểm tra.
- **Cần hình dung một vùng:** thử marquee selection trong góc nhìn trực giao.

Không coi một lần click gần đúng là bằng chứng đã chọn đúng. Trước khi nhập Transform, đọc nhãn ở selection/Details và nhìn viền chọn. Nếu cần sửa một cột mà cả sàn sáng viền, dừng lại trước khi nhập số.

### 4.2. Marquee không giống nhau ở mọi góc nhìn

Ở góc nhìn trực giao như Top, kéo chuột trái có thể tạo khung chọn nhiều đối tượng; ở Perspective, thao tác kéo còn liên quan đến điều khiển camera. Vì vậy, khi mới học, hãy chuyển sang Top và dùng Outliner để đối chiếu kết quả, thay vì áp dụng mù quáng cùng cử chỉ ở mọi chế độ. [Viewport Controls](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-controls-in-unreal-engine?application_version=5.6)

Khung bao trên màn hình không phải bản mô tả đầy đủ những gì bạn muốn sửa. Ví dụ, sàn và bốn cột có thể cùng nằm trong một vùng Top; chọn theo vùng có thể kéo theo sàn. Khi yêu cầu là “chỉ bốn cột”, việc lọc đúng bốn nhãn rõ ràng thường dễ kiểm chứng hơn.

### 4.3. Camera không phải Actor đang chọn

Thử nghiệm đơn giản:

1. Chọn `EXH_Floor`, ghi lại Location.
2. Di chuyển camera Editor để nhìn sàn từ phía đối diện.
3. Đọc lại Location.

Nếu bạn chỉ điều hướng góc nhìn, số liệu của sàn không đổi. Kích thước trên màn hình và tọa độ của đối tượng là hai thông tin khác nhau. Đây cũng là lý do không nên kết luận vật đã “lớn lên” chỉ vì camera tiến gần.

## 5. Transform: ba nhóm giá trị, hai kiểu thao tác

### 5.1. Đơn vị và hệ trục dùng trong bài

Unreal Engine mặc định dùng centimet cho khoảng cách, độ cho góc. Scale là hệ số tỷ lệ, không phải một số centimet. Trong bài này, giả định dự án dùng quy ước mặc định đó. [Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.6)

Unreal dùng hệ trục Z-up, thuận tay trái; gizmo gán màu **X đỏ, Y xanh lá, Z xanh dương**. World Space là mốc chung của Level; Local Space của công cụ bám theo hướng đối tượng. [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6)

Trong đề minh họa, ta quy ước khu trưng bày kéo dài theo X và rộng theo Y. “Bên trái màn hình” không được dùng làm hướng kỹ thuật vì nó thay đổi theo camera.

| Nhóm | Câu hỏi nó trả lời | Giá trị minh họa |
| --- | --- | --- |
| Location | Gốc của Actor ở đâu? | `X=100, Y=0, Z=50` cm |
| Rotation | Actor đang hướng thế nào? | `Roll=0, Pitch=0, Yaw=45` độ |
| Scale | Mỗi trục của hình gốc được nhân bao nhiêu? | `X=2, Y=1, Z=0.5` |

Với các Actor không quay nghiêng trong ví dụ, chỉ thay đổi **Yaw**, tức quay quanh trục Z. Khi nhập, đọc đúng tên trường; không lấy thứ tự cột trong một bảng tài liệu khác để đoán trường Roll/Pitch/Yaw.

### 5.2. Gizmo để thao tác, Details để chốt số

Ba công cụ thường dùng là **Move (`W`), Rotate (`E`), Scale (`R`)**. Gizmo cho phép kéo theo trục; Details cho phép nhập Location, Rotation và Scale. Khi nhiều Actor có giá trị khác nhau, một trường có thể hiện `Multiple Values`; nhập một số vào trường ấy đặt cùng số cho các đối tượng được chọn, không tự hiểu đó là độ dời. [Transforming Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine?application_version=5.6)

Cách phối hợp đề xuất:

- Dùng Move để đưa vật từ xa về gần khu làm việc.
- Dùng Details để xác nhận tọa độ chính xác.
- Dùng Rotate quan sát hướng, sau đó nhập góc cuối.
- Dùng Scale dựng kích thước khối hộp, rồi đọc lại ba hệ số.

Không cần chọn một trong hai cách cho mọi tình huống. Sai lầm thường gặp là kéo gần đúng rồi không bao giờ quay lại đọc số, hoặc nhập số rất chính xác nhưng trên một selection không đúng.

### 5.3. Tuyệt đối và độ dời

Giả sử một cột đang ở `X=-280`:

```text
Đặt X = 100      → tọa độ X cuối là 100
Dời theo X +100  → tọa độ X cuối là -180
```

Hai yêu cầu khác nhau `280` cm. Để tránh nhầm, trong bài này mọi bảng ghi **tọa độ cuối**, còn những thử nghiệm ghi rõ **độ dời** và trạng thái đầu.

Trước thao tác nhiều Actor, hãy tự nói đầy đủ: “Tôi muốn đặt mọi cột về cùng độ cao”, hoặc “Tôi muốn dịch cả cụm và giữ khoảng cách”. Nếu câu thứ hai mà bạn định nhập một Location X duy nhất cho tất cả, hãy dừng để chọn lại phương pháp.

## 6. World, Local, Relative và pivot

### 6.1. Hai lựa chọn không nên nhập làm một

| Lựa chọn | Nó chi phối điều gì? | Cách đọc đúng |
| --- | --- | --- |
| World/Local của gizmo | Hướng trục dùng khi kéo công cụ | Mũi tên kéo đi theo trục chung hay theo hướng Actor? |
| World/Relative của trường Transform | Mốc tham chiếu của giá trị số | Số đang mô tả vị trí so với thế giới hay so với parent? |

Với trường hợp Actor có parent, Relative là tương đối với parent; tài liệu cho phép chuyển cách hiển thị theo World ở nhãn thuộc tính Transform. Đây không phải nút đổi World/Local của gizmo. [Transforming Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine?application_version=5.6)

Để giảm số biến trong thực hành, các khối của khu trưng bày **không attach vào nhau**. Bạn có thể tập trung vào hướng kéo và tọa độ cuối, chưa cần xử lý chuỗi parent có xoay hoặc scale.

Một phép thử có ý nghĩa: xoay một khối dài `45°` quanh Z, chuyển qua lại World và Local, quan sát hướng mũi tên đỏ. Nếu khối chưa xoay, hai bộ trục có thể trùng nhau, nên phép thử đó không giúp phân biệt hai chế độ.

### 6.2. Pivot là mốc thao tác, không phải lời cam kết về hình học

Pivot hiện ở điểm giao của các trục gizmo. Bạn có thể dịch pivot tạm bằng nút chuột giữa trên tâm công cụ Move; pivot lệch làm quỹ đạo xoay thay đổi. [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6)

Đối với bài dựng bố cục đầu tiên:

- Giữ pivot Cube ở tâm hình học.
- Không dùng công cụ Modeling để thay pivot của mesh nguồn.
- Nếu gizmo xuất hiện lệch bất thường, kiểm tra pivot trước khi chữa bằng tọa độ.
- Sau một thử nghiệm pivot, hoàn tác thao tác hoặc dùng chức năng reset pivot offset phù hợp rồi xác nhận lại.

Vật cao `160` cm có pivot ở tâm phải đặt tâm ở `Z=80` để đáy chạm mặt phẳng `Z=0`. Vật cùng chiều cao nhưng có gốc ở đáy không dùng cùng công thức. Tên “cột cao 160” chưa đủ để biết Location Z phải là bao nhiêu.

> Trong bài này, mọi phép tính vị trí đáy dựa trên khối hộp có pivot ở tâm, không nghiêng và không có scale từ parent. Khi một trong các giả định thay đổi, hãy tính hoặc đo lại thay vì tái sử dụng công thức máy móc.

## 7. Snapping: chọn quy tắc theo việc cần làm

Unreal có snapping theo lưới, bề mặt và đỉnh. Lưới dịch chuyển, xoay, scale được bật và đặt bước riêng; bước scale mặc định theo kiểu cộng, với lựa chọn phần trăm trong preferences. Surface snapping có tùy chọn xoay theo pháp tuyến và khoảng lệch mặt. Giữ `V` khi dùng Move hỗ trợ vertex snapping; hiệu quả phụ thuộc vị trí pivot. [Actor Snapping](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-snapping-in-unreal-engine?application_version=5.6)

Không bật mọi chế độ cùng lúc rồi đoán cái nào đang chi phối kết quả. Đối với khối hộp trong bài:

| Công việc | Lựa chọn đề xuất | Cách xác nhận |
| --- | --- | --- |
| Xếp cột theo bố cục vuông | Move snap `10` cm | Đọc tọa độ cuối |
| Quay khối mẫu theo góc cố định | Rotation snap `15°` | Xác nhận Yaw cuối |
| Nhập hệ số `0.2` cho cột | Nhập trực tiếp trong Details | Đọc từng trục Scale |
| Thử đặt vật trang trí lên mặt nghiêng | Surface snapping trên bản thử | Xem offset và hướng sau thả |
| Khớp hai đầu mesh tùy biến | Vertex snapping sau khi hiểu pivot | Soi mối nối bằng góc nhìn khác |

Bước lưới `10` là một lựa chọn thực hành, không phải kích thước bắt buộc cho mọi dự án. Với khoảng cách cần `25` cm, thay bước hoặc nhập tọa độ phù hợp. Đừng thay kích thước thiết kế chỉ vì đang bật một bước snap không thích hợp.

Snapping không tự chứng minh bố cục đúng. Một Actor có pivot lệch vẫn có thể snap gốc vào lưới trong khi cạnh hình học lệch. Sau cùng, bảng số và hình học thực tế phải khớp nhau.

## 8. Sản phẩm mẫu: dựng một khu trưng bày bằng sáu khối hộp

Đây là tình huống minh họa riêng của bài, không phải dữ liệu thực tế của một dự án. Ta dựng **một sàn, bốn cột và một bệ trưng bày**, tổng cộng **sáu Static Mesh Actor thuộc bố cục**. Các Actor ánh sáng, camera hoặc nền có sẵn trong template không tính vào con số sáu này.

### 8.1. Đặc tả đầu vào

- Sàn dài `600` cm theo X, rộng `400` cm theo Y, dày `20` cm.
- Mặt trên sàn là mặt phẳng `Z=0`.
- Bốn cột cao `160` cm, tiết diện `20 × 20` cm.
- Tâm mỗi cột cách mép ngoài sàn `20` cm trên cả X và Y.
- Bệ giữa khu có kích thước `160 × 80 × 60` cm, đáy chạm mặt sàn.
- Tất cả khối chưa xoay; pivot ở tâm; không attach; không dùng scale âm.
- Mesh Cube tham chiếu cho bảng Scale có kích thước gốc `100 × 100 × 100` cm ở Scale `1,1,1`.

**Điểm kiểm tra bắt buộc:** xác nhận kích thước gốc của Cube bạn dùng bằng thông tin mesh hoặc công cụ đo thích hợp. Kích thước `100` cm ở trên là giả định công khai của ca minh họa, không áp dụng cho mọi mesh tên “Cube”. Nếu mesh của bạn khác, dùng công thức bên dưới hoặc chọn lại khối chuẩn. Đừng sửa số đo dự kiến của khu trưng bày để che sai đầu vào.

```text
Scale theo một trục = kích thước đích theo trục / kích thước gốc theo trục

Với khối hộp nằm ngang, pivot tâm:
Z đáy = Z tâm - chiều cao / 2
Z đỉnh = Z tâm + chiều cao / 2
```

Nếu dùng một mesh có kích thước gốc `200` cm theo X để dựng sàn dài `600` cm, Scale X phải là `3`, không phải `6`. Bảng tiếp theo chỉ dùng khối gốc `100` cm.

### 8.2. Bảng kết quả đích

Mọi Location trong bảng là tọa độ cuối theo thế giới; Rotation của cả sáu Actor là `Roll=0, Pitch=0, Yaw=0`.

| Actor Label | Location X, Y, Z (cm) | Scale X, Y, Z | Kích thước sau scale (cm) |
| --- | --- | --- | --- |
| `EXH_Floor` | `0, 0, -10` | `6, 4, 0.2` | `600 × 400 × 20` |
| `EXH_Post_A` | `-280, -180, 80` | `0.2, 0.2, 1.6` | `20 × 20 × 160` |
| `EXH_Post_B` | `280, -180, 80` | `0.2, 0.2, 1.6` | `20 × 20 × 160` |
| `EXH_Post_C` | `-280, 180, 80` | `0.2, 0.2, 1.6` | `20 × 20 × 160` |
| `EXH_Post_D` | `280, 180, 80` | `0.2, 0.2, 1.6` | `20 × 20 × 160` |
| `EXH_Display` | `0, 0, 30` | `1.6, 0.8, 0.6` | `160 × 80 × 60` |

**Kiểm tra bằng tính toán:**

- Sàn có đỉnh tại `-10 + 20/2 = 0`.
- Mỗi cột có đáy tại `80 - 160/2 = 0` và đỉnh tại `160`.
- Mép sàn theo X ở `-300` và `300`; tâm cột ở `-280` hoặc `280` nên cách mép tương ứng `20` cm.
- Cột rộng `20` nên mép ngoài cột còn cách mép sàn `10` cm. Đề nói **tâm** cách mép `20`, không phải mép cột cách mép `20`.
- Bệ có đáy `30 - 60/2 = 0`, đỉnh `60`.

Các phép tính này độc lập với góc camera. Nếu ảnh phối cảnh có vẻ hợp lý nhưng Location cột là `Z=0`, nửa cột sẽ nằm dưới mặt sàn theo giả định của đề.

### 8.3. Bước A: tạo và chốt sàn

1. Mở Level thực hành riêng, lưu bằng tên rõ ràng như `L_ActorPlacement_Practice`.
2. Đặt một Cube, đổi nhãn `EXH_Floor`.
3. Xác nhận bạn đang chọn đúng Actor trong Outliner.
4. Đặt Rotation về `0,0,0`.
5. Mở khóa scale đồng đều nếu đang khóa, rồi nhập Scale `6,4,0.2`.
6. Nhập Location `0,0,-10`.
7. Quan sát ở Perspective và một góc nhìn bên để kiểm tra mặt trên sàn.

**Kết quả dự kiến:** một tấm sàn mỏng, tâm hình học dưới mặt phẳng `Z=0`, không phải một khối cao đặt chồng lên gốc.

**Vì sao không scale đồng đều?** Từ Cube cạnh `100` cm, sàn cần ba kích thước khác nhau. Khóa scale đồng đều sẽ không phù hợp với yêu cầu `600 × 400 × 20`. Đây là lý do dựa trên thiết kế, không phải một khuyến nghị luôn tắt khóa scale cho mọi mesh.

### 8.4. Bước B: tạo cột chuẩn

1. Đặt Cube thứ hai và đổi nhãn `EXH_Post_A`.
2. Nhập Scale `0.2,0.2,1.6`, Rotation `0,0,0`.
3. Nhập Location `-280,-180,80`.
4. Chọn sàn rồi chọn lại cột bằng Outliner để tập nhận diện đúng instance.
5. Kiểm tra chân cột nằm trên mặt sàn bằng góc nhìn bên.

Đừng giảm Location Z để “giấu” một phần cột nếu bạn nhập nhầm Scale Z thành `16`. Hãy sửa nguyên nhân: với Cube gốc `100` cm, Scale Z `16` tạo chiều cao `1600` cm, gấp mười lần yêu cầu.

### 8.5. Bước C: nhân bản ba cột còn lại

Dùng nhân bản để giữ mesh và hệ số đã đúng, sau đó chốt nhãn và Location từng bản theo bảng:

1. Từ A tạo B, đặt `X=280, Y=-180, Z=80`.
2. Từ một cột mẫu tạo C, đặt `X=-280, Y=180, Z=80`.
3. Tạo D, đặt `X=280, Y=180, Z=80`.
4. Lọc `EXH_Post_` trong Outliner và kiểm tra đủ A, B, C, D.
5. Chọn lần lượt mỗi dòng để đối chiếu tọa độ.

Không cần kéo đúng khoảng cách bằng mắt. Nếu bạn kéo bản B gần vị trí đích rồi nhập `X=280`, đó là thao tác hợp lệ và dễ kiểm chứng.

**Thử selection nhiều đối tượng:** chọn đúng bốn cột rồi đặt chung Location Z thành `80`. Điều này có chủ đích vì mọi cột cần cùng cao độ tâm. Sau đó chọn từng cột và xác nhận X/Y vẫn theo bảng. Không nhập chung Location X hoặc Y cho cả bốn cột.

### 8.6. Bước D: tạo bệ trưng bày

1. Đặt Cube thứ sáu, nhãn `EXH_Display`.
2. Nhập Scale `1.6,0.8,0.6`.
3. Đặt Location `0,0,30` và Rotation `0,0,0`.
4. Quan sát từ Top: bệ ở giữa bốn cột.
5. Quan sát từ bên: đáy bệ ở mặt sàn, đỉnh cao `60` cm.

Khu trưng bày này là **blockout hình học**. Chưa có tương tác, không có yêu cầu mô phỏng vật lý, không có kết luận đã chơi được hoặc đã tối ưu hiệu năng. Nó là một đầu ra đủ nhỏ để kiểm tra thao tác Editor trước khi dùng tài nguyên và Blueprint phức tạp hơn.

### 8.7. Bước E: nghiệm thu bố cục

| Tiêu chí | Cách kiểm tra | Điều kiện đạt |
| --- | --- | --- |
| Đúng instance | Lọc tiền tố `EXH_` | Sáu khối theo đặc tả, không có bản trùng vô tình |
| Đúng số liệu | Chọn từng Actor, đọc Details | Location, Rotation, Scale khớp bảng |
| Đúng chiều cao | Dùng phép tính đáy/đỉnh và góc nhìn bên | Không chôn cột, không đặt bệ lơ lửng |
| Đúng khoảng cách | So sánh X/Y cột với nửa kích thước sàn | Tâm cách mép tương ứng `20` cm |
| Không nhầm lựa chọn | Chọn lại từng nhãn | Không kéo theo Actor ngoài ý muốn |
| Lưu được bố cục | Lưu rồi mở lại Level thực hành | Các giá trị đã chốt vẫn được giữ |

Nếu dự án có nền template trùng khu vực `Z=0`, nó có thể gây khó nhìn hoặc che sàn minh họa. Hãy thực hành trong Level riêng, hoặc quản lý rõ nền có sẵn; không xóa hàng loạt Actor của dự án chính chỉ để làm hình minh họa giống bài.

### 8.8. Đầu ra bàn giao, lựa chọn thiết kế và nhánh ngoại lệ

**Bộ đầu ra hoàn chỉnh** gồm Level `L_ActorPlacement_Practice` chứa sáu khối theo bảng 8.2, ảnh Perspective cùng một góc nhìn bên, và bản đối chiếu sáu dòng Actor Label–Location–Rotation–Scale. Bảng 8.2 là mẫu thông số đích, bảng 8.7 là bộ tiêu chí nghiệm thu; người học phải điền kết quả quan sát thực tế trước khi kết luận đạt. Không dùng việc đã lưu Level thay cho bước mở lại để xác nhận.

Ba quyết định làm cho sản phẩm có thể kiểm chứng:

1. **Một Cube gốc, nhiều instance:** dùng cùng hình gốc và pivot tâm giúp kiểm tra Scale bằng cùng phép chia; nếu dùng nhiều nguồn chưa đo, sai kích thước nguồn sẽ bị nhầm thành lỗi kéo công cụ. Mỗi instance vẫn có nhãn và Transform riêng để sửa độc lập.
2. **Không attach trong bản chuẩn:** loại quan hệ parent khỏi ca đầu tiên để bảng tọa độ thế giới không bị lẫn với một chuỗi Relative Transform. Đây là giới hạn sư phạm của sản phẩm, không phải kết luận rằng attachment luôn không nên dùng.
3. **Dùng cả số và ảnh:** Details cho số chính xác, góc nhìn bên cho bằng chứng tiếp xúc, còn nhãn trong Outliner xác định đúng đối tượng đang kiểm tra. Một ảnh Perspective duy nhất không thay thế được cả ba loại bằng chứng đó.

**Nhánh ngoại lệ — nguồn không khớp giả định:** nếu Cube đo được cạnh `200` cm thay vì `100`, không nhập bảng Scale cũ rồi hạ Z để giấu sai lệch. Hoặc chọn lại Cube đúng giả định, hoặc tính lại đầy đủ Scale: sàn `3,2,0.1`, mỗi cột `0.1,0.1,0.8`, bệ `0.8,0.4,0.3`. Location và kích thước đích vẫn theo bảng 8.2 vì pivot vẫn ở tâm và các khối không nghiêng. Ghi rõ nguồn mới trong bản đối chiếu và chạy lại toàn bộ tiêu chí 8.7. Nếu pivot hoặc quan hệ parent cũng khác, dừng dùng phép quy đổi này cho tới khi xác định lại mốc.

Ví dụ bản ghi bàn giao dưới đây là **mẫu dự kiến**, không phải báo cáo đã chạy:

```text
Level: L_ActorPlacement_Practice
Phạm vi: EXH_Floor, EXH_Post_A, EXH_Post_B, EXH_Post_C, EXH_Post_D, EXH_Display
Chuẩn đầu vào: Cube cạnh 100 cm; pivot tâm; không attach; Rotation đều bằng 0
Thông số đích: bảng 8.2
Bằng chứng cần nộp: đối chiếu sáu Transform + ảnh Perspective + ảnh nhìn bên
Chốt nghiệm thu: đủ sáu Actor; tiếp xúc tại Z=0; thông số còn đúng sau mở lại
Kết quả thực tế: người học ghi Đạt/Không đạt cho từng tiêu chí 8.7 sau khi tự kiểm tra
```

## 9. Ba thử nghiệm để hiểu công cụ, không chỉ chép bảng

Lưu bố cục chuẩn trước khi thử. Sau mỗi phép thử, dùng Undo hoặc nhập lại giá trị gốc và **xác nhận**, không giả định đã phục hồi chỉ vì hình trông quen.

### 9.1. Thử nghiệm World và Local với bệ xoay

- Chọn riêng `EXH_Display`, giữ Location `0,0,30`.
- Đặt Yaw `45°`, không đổi Roll/Pitch hoặc Scale.
- Chuyển gizmo giữa World và Local, quan sát hướng X.
- Khi ở World, thử dịch bệ dọc X thế giới một đoạn `100` cm.
- Trở về vị trí gốc; khi ở Local, thử dịch theo X cục bộ một đoạn `100` cm.

**Dự đoán hình học:** với khối chỉ yaw `45°` và không có parent, độ dời Local X `100` tương ứng độ dời thế giới xấp xỉ `70.71` theo X và `70.71` theo Y. Z không đổi. Đây là suy luận từ phép quay phẳng, không phải số đọc của một lượt kéo thực tế. Nếu kéo tay chưa đủ chính xác, tập trung vào hướng mũi tên và đọc Location thay vì đòi số phải khớp hai chữ số thập phân.

Để kết thúc, đặt lại Location `0,0,30` và Yaw `0` theo bố cục chuẩn. Đổi World/Local chỉ chọn hướng công cụ; nó không có nghĩa “hủy góc quay của Actor”.

### 9.2. Thử nghiệm “dịch cả cụm” và “đặt chung tọa độ”

Lấy hai cột A và B làm ví dụ lý thuyết:

```text
Ban đầu:
A = (-280, -180, 80)
B = ( 280, -180, 80)
Khoảng cách theo X = 560 cm

Cùng dịch World X thêm 100:
A = (-180, -180, 80)
B = ( 380, -180, 80)
Khoảng cách theo X vẫn = 560 cm

Đặt Location X của cả hai thành 100:
A = (100, -180, 80)
B = (100, -180, 80)
Hai cột trùng nhau
```

Nếu muốn thử trong Editor, chỉ thao tác trên Level thực hành. Dùng một phép dịch chung bằng gizmo cho selection, đối chiếu độ dời của từng cột, rồi phục hồi. Không dùng trường hiện `Multiple Values` như thể đó là trường “Delta”.

Kết luận cần giữ: **giá trị chung** và **độ dời chung** giải quyết hai bài toán khác nhau.

### 9.3. Thử nghiệm Scale và mặt tiếp xúc

Bắt đầu từ bệ chuẩn cao `60` cm, tâm `Z=30`. Đổi Scale Z từ `0.6` lên `1.0` trên Cube gốc `100` cm, không thay Location.

Tính lại:

```text
Chiều cao mới = 100 × 1.0 = 100 cm
Đáy mới = 30 - 100/2 = -20 cm
Đỉnh mới = 30 + 100/2 = 80 cm
```

Bệ cao hơn nhưng bị chôn `20` cm dưới mặt sàn. Để đáy trở lại `Z=0` mà giữ chiều cao `100`, tâm phải lên `Z=50`.

Bài thử này không đòi hỏi thay pivot hoặc bật vật lý. Nó cho thấy thay kích thước không tự bảo toàn mặt tiếp xúc bạn muốn. Kết thúc bằng cách phục hồi Scale `1.6,0.8,0.6` và Location `0,0,30`.

## 10. Nhiều Actor: tổ chức không đồng nghĩa với quan hệ biến đổi

Sau khi bố cục chuẩn đã đúng, có thể thử Group trên một bản Level riêng. Unreal hỗ trợ group để thao tác nhiều Actor như một đơn vị biên tập, có trạng thái lock/unlock. `Ctrl+G` là phím group mặc định; `Shift+G` ungroup, và `Allow Group Selection` ảnh hưởng cách chọn nhóm. [Grouping Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/grouping-actors-in-unreal-engine?application_version=5.6)

Phân biệt mục đích:

- **Chọn nhiều:** selection tạm cho một lượt sửa.
- **Folder Outliner:** tổ chức danh sách cho người biên tập, không nên được hiểu là cơ chế parent Transform.
- **Group:** thuận tiện biên tập một cụm.
- **Attach:** tạo quan hệ parent/child, phải xét Relative Transform và hành vi của quan hệ đó.

Bài này không yêu cầu attach hay tạo Blueprint chứa cả khu. Không dùng Group để tuyên bố đã xây dựng một prefab gameplay, cũng không kéo Actor lên một Actor khác trong Outliner chỉ để “xếp gọn” nếu bạn chưa định tạo quan hệ attachment.

Một dấu hiệu cần dừng: bạn chọn một cột nhưng cả cụm sáng viền và di chuyển. Hãy kiểm tra group hoặc selection trước; đừng sửa từng tọa độ để chống lại một cơ chế bạn chưa nhận diện.

## 11. Lỗi thường gặp và cách sửa

Bảng sau tập trung vào ca sáu khối. Hãy kiểm tra theo thứ tự **selection → công cụ → hệ trục → số liệu → hình học**; sửa một nguyên nhân mỗi lượt.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa có giới hạn |
| --- | --- | --- |
| Kéo mà chỉ góc nhìn thay đổi | Kéo camera thay vì gizmo: Actor vẫn ở vị trí cũ dù ảnh đã đổi | Chọn lại Actor, bật Move, thử một thay đổi nhỏ rồi đọc Location |
| Bấm W nhưng không đổi công cụ | Focus còn ở ô nhập/tìm kiếm: phím không chuyển công cụ hoặc nhập ký tự ngoài ý muốn | Kết thúc nhập, click Viewport, dùng nút công cụ nếu cần |
| Bốn cột dồn về một chỗ | Nhập một Location X/Y cho selection nhiều giá trị: mất khoảng cách của bố cục | Undo ngay, xác nhận từng cột, dùng độ dời chung nếu đó mới là ý định |
| Cột rất cao | Nhập `16` thay `1.6`, hoặc Cube gốc khác giả định: kích thước không còn đúng đặc tả | Kiểm tra Scale và kích thước gốc trước khi đổi Location |
| Chân cột chìm dưới sàn | Nhầm pivot tâm với pivot đáy: bố cục chỉ có vẻ chạm mặt khi nhìn từ trên | Tính lại đáy từ chiều cao và Z tâm; kiểm tra bằng góc nhìn bên |
| Bệ đi chéo dù chỉ kéo trục X | Gizmo đang ở Local của bệ đã yaw: độ dời không theo X thế giới dự kiến | Đọc World/Local và hướng mũi tên, chọn lại mốc rồi phục hồi hoặc làm lại độ dời |
| Vật quá mảnh sau Scale | Chỉ một trục được thay, hoặc khóa đồng đều không như dự định: tỷ lệ hình học bị sai | Đọc đủ ba hệ số và kích thước đích trước khi nhập lại |
| Bản nhân đôi “không xuất hiện” | Bản sao nằm trùng nguồn: tiếp tục nhân bản sẽ tích lũy khối chồng nhau | Xem Outliner, chọn bản mới bằng nhãn rồi đặt vị trí; đối chiếu số lượng |
| Cạnh không khớp dù gốc snap đúng | Pivot hoặc kích thước mesh không phù hợp lưới: gốc đúng nhưng đường nối hình học vẫn hở | Kiểm tra nguồn và mốc, không chỉ giảm bước snap |
| Một cột kéo theo nhiều cột | Selection nhiều hoặc group đang hoạt động: sửa ngoài phạm vi mong muốn | Đọc nhãn/viền chọn, kiểm tra cơ chế nhóm trước khi chỉnh riêng |
| Chỉnh số nhưng mesh vẫn lệch khó hiểu | Chọn Component thay Actor, hoặc có offset trong Blueprint: sửa nhầm cấp nên bảng Actor không giải thích được hình | Trở về Level Editor, xác định đúng cấp đang sửa; bài này chỉ nhập ở cấp Actor |
| Mở lại không đúng bố cục vừa dựng | Chưa lưu đúng Level hoặc đang nhìn Level khác: thay đổi chưa được bàn giao như dự kiến | Đọc tên Level và các tọa độ, lưu đúng nơi rồi mở lại, không chỉ dựa vào ảnh |

Không chữa lỗi bố trí bằng cách bật mô phỏng vật lý cho đối tượng “tự rơi xuống”. Đó là một bài toán khác, thêm collision và trạng thái mô phỏng vào ca vốn chỉ cần thao tác Editor có thể làm mất nguyên nhân ban đầu.

Với tài nguyên nhập từ phần mềm khác, đừng kết luận Unreal sai đơn vị chỉ vì một mesh quá lớn. So sánh kích thước gốc, hệ số nhập và Scale instance trước. Bài này không thực hiện quy trình sửa asset import.

## 12. Bài thực hành

Đọc đề và tự tính trước khi mở phần gợi ý. Mỗi bài độc lập, không cộng dồn các thay đổi vào bố cục chuẩn.

### Bài 1: đổi độ dày sàn nhưng giữ mặt trên

Vẫn dùng Cube gốc cạnh `100` cm, pivot tâm. Sàn cần dài `600`, rộng `400` nhưng dày `30` cm; mặt trên vẫn ở `Z=0`. Hãy cho Scale mới và Location Z mới. Giải thích vì sao chỉ đổi Scale Z là chưa đủ.

<details>
<summary>Gợi ý đối chiếu bài 1</summary>

Scale là `6,4,0.3`. Tâm sàn phải ở `Z=-15` để đỉnh là `-15+30/2=0`. Nếu giữ tâm `Z=-10`, mặt trên thành `Z=5`, không còn đúng đặc tả. Không cần dịch các cột nếu bạn đã giữ đúng mặt sàn tại `Z=0`.

</details>

### Bài 2: đặt cột theo khoảng hở mép

Cột vẫn rộng `20` cm nhưng yêu cầu mới là **mép ngoài cột cách mép sàn `20` cm**, không phải tâm cột cách mép `20` cm. Giữ sàn `600 × 400` cm. Hãy tính bốn cặp X/Y của tâm cột và chỉ rõ chúng khác bảng mẫu ở đâu.

<details>
<summary>Gợi ý đối chiếu bài 2</summary>

Nửa sàn là `300` theo X, `200` theo Y; nửa cột là `10`. Khoảng cách tâm đến gốc theo X là `300-20-10=270`, theo Y là `200-20-10=170`. Bốn tâm là `(-270,-170)`, `(270,-170)`, `(-270,170)` và `(270,170)`. Z vẫn `80`. Đề mới khác mốc đo, không chỉ khác một con số.

</details>

### Bài 3: dịch toàn bộ khu mà không làm biến dạng bố cục

Cần dịch cả sáu khối theo vector thế giới `(1000,200,0)` cm. Tính tọa độ mới của sàn, cột A và bệ. Nêu cách kiểm tra khoảng cách tương đối được giữ nguyên, và giải thích vì sao không đặt Location của tất cả Actor thành `(1000,200,0)`.

<details>
<summary>Gợi ý đối chiếu bài 3</summary>

Cộng vector vào từng tọa độ:

- Sàn: `(1000,200,-10)`.
- Cột A: `(720,20,80)`.
- Bệ: `(1000,200,30)`.

Hiệu tọa độ giữa hai Actor bất kỳ không đổi khi cùng cộng một vector. Ví dụ A so với sàn vẫn là `(-280,-180,90)`. Đặt tất cả về cùng một Location là làm trùng các gốc, không phải dịch cả khu. Trong Editor có thể chọn đúng sáu khối rồi dùng dịch chuyển chung, sau đó đọc lại từng tọa độ; đừng kéo theo nền hoặc ánh sáng của Level.

</details>

### Bài 4: phát hiện lỗi từ ảnh và số

Một bạn gửi ảnh bệ có vẻ chạm sàn. Details ghi Scale `1.6,0.8,0.6`, Location `0,0,0`, Rotation `0,0,0`. Biết Cube gốc cạnh `100` cm, pivot tâm và mặt sàn `Z=0`. Bạn chấp nhận ảnh hay yêu cầu chỉnh gì? Nếu bạn ấy nói “tôi đã dùng Local”, điều đó có giải quyết lỗi không? Sau khi chẩn đoán, đề xuất ba điểm kiểm tra cho một quy trình bàn giao để lỗi này không lặp lại; đầu ra là kết luận có phép tính và quy trình ba điểm kiểm tra.

<details>
<summary>Gợi ý đối chiếu bài 4</summary>

Bệ cao `60` cm, tâm `Z=0` nên đáy ở `-30` và đỉnh ở `30`. Bệ đang chìm một nửa theo giả định đề bài; đặt Location Z thành `30`. World/Local của gizmo không sửa được kết quả hình học đang sai. Cần kiểm tra số liệu và góc nhìn bên, không nghiệm thu chỉ bằng một ảnh phối cảnh.

Một quy trình ba điểm kiểm tra phù hợp: (1) xác nhận đúng nhãn Actor, nguồn Cube và pivot trước khi tính; (2) đối chiếu Scale, Z tâm và phép tính đáy với bảng đích, rồi xem từ bên; (3) lưu và mở lại đúng Level để đọc lại Transform. Ba điểm này lần lượt ngăn sai đầu vào, sai kết quả hình học và sai trạng thái bàn giao, thay vì chỉ thêm nhiều ảnh giống nhau.

</details>

## 13. Câu hỏi tự kiểm tra

Hãy tự trả lời ngắn, sau đó đối chiếu:

1. Một mesh asset được kéo hai lần vào Level có nhất thiết cho hai Actor cùng Location không?
2. Vì sao bệ cao `60` cm có pivot tâm không đặt tâm ở `Z=0` khi đáy phải chạm sàn?
3. Khi hai cột có Location X khác nhau, nhập `X=100` cho cả selection có phải dời chúng thêm `100` không?
4. Một khối chưa xoay có đủ tốt để thử sự khác nhau giữa World và Local không?
5. Nếu muốn tổ chức Outliner, vì sao không attach tùy tiện chỉ để danh sách gọn hơn?
6. Cần thêm thông tin nào trước khi dùng Scale để suy ra kích thước một mesh nhập?

<details>
<summary>Câu trả lời đối chiếu</summary>

1. Không. Mỗi instance có bố trí riêng; vị trí thả và các thao tác sau đó có thể khác nhau.
2. Location mô tả gốc, không tự mô tả đáy. Với pivot tâm, cần `Z=60/2=30`.
3. Không. Đó là đặt cùng tọa độ X; độ dời của từng cột có thể khác nhau.
4. Không lý tưởng. Hãy xoay một khối có hình dáng dài rõ ràng để nhìn thấy hướng trục cục bộ khác hướng thế giới.
5. Attachment tạo quan hệ biến đổi, không chỉ một cách sắp danh sách; cần hiểu parent/relative trước.
6. Kích thước gốc theo từng trục, pivot, scale/rotation từ parent nếu có và cách mesh được định hướng.

</details>

## 14. Checklist nghiệm thu

- [ ] Tôi thực hành trong Level riêng và biết mình đang lưu Level nào.
- [ ] Tôi chọn lại một nhãn EXH_ trong Outliner và xác nhận Details đang hiển thị đúng Actor instance, không phải asset hoặc Component.
- [ ] Tôi có đúng sáu khối minh họa, nhãn rõ ràng, không có bản sao vô tình chồng nguồn.
- [ ] Tôi đã kiểm tra kích thước Cube gốc trước khi dùng bảng Scale.
- [ ] Tôi đọc đúng Location, Rotation và Scale ở cấp Actor.
- [ ] Tôi đối chiếu mốc World/Relative của số liệu với quan hệ parent và kiểm tra hướng gizmo World/Local trước khi kéo bệ đã xoay.
- [ ] Tôi tính lại được đỉnh sàn bằng 0, đáy cột bằng 0 và đáy bệ bằng 0 từ các tâm `Z=-10`, `80`, `30` cùng kích thước đích.
- [ ] Tôi đã xem bố cục từ ít nhất một góc nhìn bên, không chỉ Perspective.
- [ ] Tôi đã phục hồi các thử nghiệm về bảng chuẩn, lưu rồi mở lại đúng Level và đọc lại sáu Transform trước khi bàn giao.
- [ ] Tôi không coi blockout này là bằng chứng đã kiểm thử gameplay, hiệu năng hay đóng gói.

## 15. Tổng kết

Đặt Actor là tạo một instance để bố trí; chọn Actor là xác định đúng đối tượng bị tác động; biến đổi Actor là thay vị trí, hướng hoặc tỷ lệ theo một mốc rõ ràng. Quy trình bền vững là **chọn đúng → kiểm tra mốc → thao tác → đọc lại số → đối chiếu hình học**.

Khi chuyển sang Blueprint và C++, những quyết định về Actor, Component và hệ tọa độ sẽ tiếp tục xuất hiện. Thành thạo công cụ Editor trước giúp bạn tách được lỗi bố trí khỏi lỗi logic, thay vì sửa mã để bù cho một Actor đang đặt sai.

## Tài liệu tham khảo

Tài liệu chính thức Epic Games được dùng để đối chiếu khái niệm và thao tác, ghim UE 5.6:

- [Placing Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/placing-actors-in-unreal-engine?application_version=5.6): các cách đặt instance vào Level.
- [Selecting Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/selecting-actors-in-unreal-engine?application_version=5.6): chọn trực tiếp, nhiều Actor và Outliner.
- [Transforming Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine?application_version=5.6): gizmo, Details và thao tác Transform.
- [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6): trục, màu trục và không gian tọa độ.
- [Units of Measurement](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.6): đơn vị đo.
- [Actor Snapping](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-snapping-in-unreal-engine?application_version=5.6): lưới, bề mặt và vertex snapping.
- [Grouping Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/grouping-actors-in-unreal-engine?application_version=5.6): nhóm phục vụ biên tập.
- [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6): Actor và Root Component.
- [Viewport Controls](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-controls-in-unreal-engine?application_version=5.6): điều khiển Viewport và phím có thể tùy chỉnh.
