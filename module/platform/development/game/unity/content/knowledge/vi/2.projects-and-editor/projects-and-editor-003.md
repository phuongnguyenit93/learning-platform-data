# Điều hướng khung nhìn và thao tác chọn, di chuyển, xoay, đổi tỉ lệ trong Unity Editor

Khi xây dựng một trò chơi bằng **Unity**, phần lớn thao tác bố trí màn chơi diễn ra trong **Scene view**: quan sát không gian, chọn đúng **GameObject**, rồi điều chỉnh **Transform** để đặt vật thể vào vị trí, hướng và kích thước mong muốn. Thành thạo các thao tác này giúp thiết kế level, sắp xếp prefab, kiểm tra va chạm và chuẩn bị cảnh trước khi lập trình hành vi bằng C# và MonoBehaviour.

Bài học thuộc chương **Dự án và Editor**, tập trung vào điều khiển khung nhìn và chỉnh sửa đối tượng trực tiếp trong Unity Editor. Bạn sẽ thực hành trên một Scene 3D, đồng thời nhận biết điểm khác biệt khi thao tác trên Scene 2D hoặc giao diện UI.

## 1. Nhận diện các khu vực cần dùng

| Khu vực | Vai trò khi chỉnh sửa Scene |
| --- | --- |
| **Scene view** | Quan sát và thao tác trực tiếp với GameObject bằng chuột và các tay nắm (gizmo). |
| **Hierarchy** | Hiển thị các GameObject trong Scene, bao gồm quan hệ cha – con; dùng để chọn đối tượng theo tên hoặc theo cấu trúc. |
| **Inspector** | Hiển thị các component của đối tượng được chọn, đặc biệt là **Transform** với Position, Rotation, Scale. |
| **Toolbar/Tools overlay** | Chọn công cụ xem, di chuyển, xoay, đổi tỉ lệ và các công cụ chỉnh sửa khác. |
| **Game view** | Xem hình ảnh qua camera của trò chơi khi chạy hoặc xem trước; không thay thế Scene view để bố trí đối tượng. |

**Phân biệt hai loại camera:** camera dùng để quan sát trong **Scene view** là camera làm việc của Editor; di chuyển góc nhìn này không làm thay đổi Transform của GameObject hoặc camera trong trò chơi. Ngược lại, thay đổi vị trí của **Main Camera** trong Hierarchy sẽ ảnh hưởng tới những gì Game view hiển thị.

Trong Scene 3D mặc định, Unity dùng ba trục với màu dễ nhận biết:

- **X — đỏ**: một phương ngang trong không gian.
- **Y — xanh lá**: phương thẳng đứng trong Scene 3D thông thường.
- **Z — xanh dương**: phương chiều sâu.

Các trục thuộc **hệ tọa độ 3D**, vì vậy không nên đồng nhất X với “trái/phải trên màn hình” hoặc Z với “hướng xa màn hình” ở mọi góc nhìn. Khi xoay Scene view, hướng các trục trên màn hình cũng thay đổi.

## 2. Điều hướng Scene view

Trước khi dùng phím tắt, hãy đưa con trỏ vào **Scene view** và nhấp vào vùng này để khung nhìn nhận thao tác bàn phím. Bảng sau mô tả cách điều hướng phổ biến trên máy tính Windows có chuột ba nút; các phím có thể được tùy biến trong **Shortcuts** của Unity.

| Mục đích | Thao tác | Kết quả |
| --- | --- | --- |
| Tập trung vào đối tượng | Chọn GameObject rồi nhấn **F** | Khung nhìn hướng tới và đóng khung đối tượng đang chọn. |
| Xoay góc quan sát (orbit) | Giữ **Alt + chuột trái**, kéo chuột | Quan sát đối tượng từ các hướng khác nhau mà không xoay đối tượng. |
| Tịnh tiến khung nhìn (pan) | Giữ **nút chuột giữa**, kéo chuột | Dời toàn bộ khung nhìn sang phía khác. |
| Phóng to/thu nhỏ (zoom) | Lăn **con lăn chuột** | Tiến gần hoặc lùi xa nội dung đang quan sát. |
| Zoom theo thao tác kéo | Giữ **Alt + chuột phải**, kéo chuột | Điều chỉnh khoảng cách quan sát. |
| Điều khiển tự do kiểu bay (flythrough) | Trong Scene 3D phối cảnh, giữ **chuột phải** và dùng **W/A/S/D**; **Q/E** để đi xuống/lên | Di chuyển góc nhìn trong không gian; giữ **Shift** để tăng tốc. |

### Scene Gizmo, chế độ 2D và chế độ chiếu

Ở góc Scene view có **Scene Gizmo**, thường thể hiện các trục X, Y, Z. Nhấp một hướng trên gizmo để nhìn Scene từ phía tương ứng, chẳng hạn **Top** để xem từ trên xuống hoặc **Front** để xem trực diện. Unity cũng cho phép chuyển giữa góc nhìn **Perspective** (phối cảnh) và **Orthographic** (trực giao) từ điều khiển của Scene Gizmo.

- **Perspective:** đối tượng ở xa trông nhỏ hơn, thích hợp quan sát chiều sâu và bố cục 3D.
- **Orthographic:** kích thước hiển thị không giảm theo khoảng cách theo cùng cách như phối cảnh, thích hợp căn chỉnh theo mặt phẳng.
- **2D:** bật nút **2D** trong Scene view khi làm game 2D để làm việc thuận tiện trên mặt phẳng X–Y. Khi đang ở 2D, thao tác orbit hoặc bay 3D không còn phù hợp.

**Cách khôi phục khi “lạc” trong Scene:** chọn đối tượng trong Hierarchy, nhấn **F**, sau đó zoom vừa đủ để nhìn được toàn bộ. Đây thường là cách nhanh nhất khi vô tình pan hoặc zoom quá xa.

## 3. Chọn chính xác GameObject

Một GameObject có thể được chọn theo hai cách chính:

1. **Trong Hierarchy:** nhấp tên đối tượng để chọn. Cách này hữu ích khi các vật thể chồng lên nhau, đối tượng quá nhỏ, hoặc cần chọn đối tượng cha không có hình dạng hiển thị trong Scene.
2. **Trong Scene view:** nhấp trực tiếp vào hình ảnh hoặc biểu tượng đại diện của đối tượng có thể chọn. Đường viền chọn và các tay nắm Transform giúp xác nhận mục tiêu.

Trên Windows, có thể dùng **Ctrl + nhấp** để thêm/bớt từng đối tượng trong một tập chọn và **Shift + nhấp** trong Hierarchy để chọn một dải đối tượng. Nhấp vào vùng trống để bỏ chọn khi cần.

Hãy xem **tên GameObject ở đầu Inspector** trước khi sửa giá trị, nhất là khi trong Scene có nhiều Cube, Sprite hoặc prefab giống nhau. Chọn một **đối tượng cha** và sửa Transform của nó có thể làm thay đổi cách hiển thị của toàn bộ các đối tượng con. Nếu đối tượng khó chọn trong Scene, chọn nó trong Hierarchy thay vì liên tục nhấp vào hình ảnh đang bị che.

### Các công cụ thao tác thường dùng

| Phím mặc định | Công cụ | Chức năng |
| --- | --- | --- |
| **Q** | **View/Hand Tool** | Điều hướng khung nhìn; không trực tiếp thay đổi Transform của đối tượng. |
| **W** | **Move Tool** | Di chuyển đối tượng theo trục hoặc mặt phẳng. |
| **E** | **Rotate Tool** | Xoay đối tượng bằng các vòng điều khiển. |
| **R** | **Scale Tool** | Đổi tỉ lệ kích thước đối tượng. |
| **T** | **Rect Tool** | Chỉnh vị trí và kích thước qua khung chữ nhật; hữu ích cho Sprite 2D và đối tượng UI. |
| **Y** | **Transform Tool** | Hiển thị các tay nắm kết hợp cho di chuyển, xoay và đổi tỉ lệ trong các phiên bản Unity hỗ trợ. |

Bạn cũng có thể chọn các công cụ bằng biểu tượng trên thanh công cụ. Nếu phím tắt không hoạt động như bảng, kiểm tra **Edit > Shortcuts** (hoặc Shortcuts Manager trong phiên bản Unity đang dùng) vì cấu hình phím có thể đã thay đổi.

## 4. Đọc Transform và hệ tọa độ

Mỗi GameObject thông thường có component **Transform**; các đối tượng UI thường dùng **RectTransform**. Ba nhóm thuộc tính cơ bản trong Inspector là:

| Thuộc tính | Giá trị ban đầu thường gặp | Ý nghĩa |
| --- | --- | --- |
| **Position (X, Y, Z)** | (0, 0, 0) | Vị trí tương đối với Transform của đối tượng cha; nếu không có cha, tương ứng vị trí trong thế giới. |
| **Rotation (X, Y, Z)** | (0, 0, 0) | Hướng quay thể hiện qua các góc Euler, đơn vị **độ**, theo quan hệ với cha. |
| **Scale (X, Y, Z)** | (1, 1, 1) | Tỉ lệ kích thước theo các trục cục bộ; **1** là giữ nguyên theo trục đó. |

Trên thanh điều khiển của Scene view có hai lựa chọn dễ gây nhầm lẫn:

**Global / Local** quyết định **hướng hiển thị của các trục thao tác**:

- **Global:** tay nắm hướng theo các trục thế giới, thuận tiện khi muốn di chuyển theo X/Y/Z cố định của Scene.
- **Local:** tay nắm hướng theo trục của đối tượng đã xoay, thuận tiện khi muốn đẩy vật thể theo hướng của chính nó.

Chuyển Global/Local **không tự sửa** các giá trị Transform. Các trường Position/Rotation trong Inspector của GameObject có cha vẫn biểu diễn giá trị tương đối với cha.

**Pivot / Center** quyết định **vị trí đặt tay nắm**:

- **Pivot:** tại điểm gốc/pivot của đối tượng.
- **Center:** tại tâm vùng bao của đối tượng hoặc tập đối tượng đang chọn; hữu ích khi chọn nhiều vật thể.

Ví dụ, một GameObject cha ở Position (10, 0, 0) và một GameObject con có **local Position (1, 0, 0)** sẽ có **world Position (11, 0, 0)** nếu cha không bị xoay và có Scale (1, 1, 1). Khi cha xoay hoặc đổi tỉ lệ, vị trí thế giới của con còn chịu tác động của các phép biến đổi đó.

## 5. Di chuyển: Move Tool (W)

1. Chọn GameObject trong Scene view hoặc Hierarchy.
2. Nhấn **W** để bật Move Tool.
3. Kéo **mũi tên màu đỏ, xanh lá hoặc xanh dương** để di chuyển dọc một trục X, Y hoặc Z.
4. Kéo **ô vuông mặt phẳng** giữa hai trục để di chuyển đồng thời trên hai trục của mặt phẳng đó.
5. Muốn vị trí chính xác, nhập trực tiếp các giá trị vào **Transform > Position** trong Inspector.

**Ví dụ:** một Cube nguyên thủy của Unity có chiều cao mặc định bằng 1 đơn vị. Nếu đặt một Plane nằm ở Y = 0, nhập Position của Cube là **(0, 0.5, 0)** giúp đáy Cube nằm trên mặt phẳng, với điều kiện Cube có Scale Y = 1 và không nghiêng quanh X/Z.

Nếu bật **Local**, mũi tên có thể nghiêng theo hướng Cube đã quay. Nếu muốn nâng Cube thẳng lên theo Y của thế giới, chuyển sang **Global** rồi kéo trục Y, hoặc nhập giá trị phù hợp trong Inspector.

## 6. Xoay: Rotate Tool (E)

1. Chọn đối tượng và nhấn **E**.
2. Kéo vòng điều khiển tương ứng trục cần xoay.
3. Quan sát thay đổi hình dạng và hướng của đối tượng trong Scene view.
4. Để có góc chính xác, sửa **Transform > Rotation** trong Inspector, chẳng hạn **(0, 45, 0)** để xoay 45 độ quanh trục Y trong hệ tọa độ của cha.

Trong Scene 3D, xoay một vật thể quanh Y thường dùng để đổi hướng quay trái/phải trên mặt đất; xoay quanh X hoặc Z có thể khiến vật thể nghiêng. Góc hiển thị trong Inspector là cách Unity biểu diễn hướng quay để chỉnh sửa; trong C#, thuộc tính **Transform.rotation** sử dụng kiểu **Quaternion**, không phải một Vector3 góc Euler.

Khi xoay **đối tượng cha**, các đối tượng con cũng đổi vị trí/hướng nhìn trong thế giới theo quan hệ với cha. Hãy chọn đúng cấp trong Hierarchy trước khi kéo vòng xoay.

## 7. Đổi tỉ lệ: Scale Tool (R)

1. Chọn GameObject và nhấn **R**.
2. Kéo tay nắm dọc **một trục** để thay đổi tỉ lệ riêng theo X, Y hoặc Z.
3. Kéo tay nắm **ở giữa** để thay đổi kích thước đồng đều hơn theo các trục.
4. Nhập giá trị cụ thể trong **Transform > Scale**, ví dụ **(2, 1, 1)** để làm vật thể dài gấp đôi theo trục X cục bộ.

Cần phân biệt **Scale** với kích thước hình học gốc. Cube mặc định có kích thước cơ sở 1 × 1 × 1; Scale (2, 1, 1) thường khiến nó trông như khối hộp 2 × 1 × 1 khi không chịu biến đổi từ cha. Tỉ lệ của cha có thể tiếp tục ảnh hưởng đến kích thước và hình dạng thế giới của con.

**Lưu ý thực hành:**

- Scale **(0, 1, 1)** làm đối tượng bị ép phẳng theo một trục; Scale âm có thể lật hình học hoặc hướng bề mặt. Chỉ dùng khi hiểu rõ hiệu ứng cần tạo.
- Scale không đồng đều trên đối tượng có cấu trúc cha – con, collider hoặc vật lý phức tạp có thể làm kết quả khó dự đoán. Khi cần chỉnh hình dạng chính xác, hãy xem xét kích thước của mesh/collider và cấu trúc Hierarchy.
- Đối với UI, dùng **Rect Tool (T)** và các trường kích thước, anchor, pivot của **RectTransform** thay vì coi Scale là cách chính để điều chỉnh chiều rộng/chiều cao giao diện.

## 8. Căn chỉnh chính xác và thao tác an toàn

**Nhập số trong Inspector** là lựa chọn đáng tin cậy khi một vật thể phải nằm tại tọa độ hoặc góc xác định. Dùng tay nắm khi cần bố trí nhanh và nhìn trực quan. Khi xếp nhiều đối tượng theo lưới, có thể dùng các tùy chọn **Grid and Snap** của Unity để thiết lập bước di chuyển, góc xoay hoặc tỉ lệ theo khoảng tăng cố định. Trong các cấu hình phím tắt mặc định trên Windows, giữ **Ctrl** khi thao tác Transform thường kích hoạt **increment snapping**; hãy kiểm tra thiết lập snap của phiên bản đang dùng.

Unity còn hỗ trợ **vertex snapping** để căn theo đỉnh hình học: thông thường, giữ **V** khi dùng công cụ di chuyển và kéo từ một đỉnh của mesh về đỉnh đích. Tính năng này phụ thuộc kiểu đối tượng và khả năng chọn đỉnh thích hợp trong Scene view.

Nếu kéo nhầm, dùng **Ctrl + Z** để hoàn tác. Trước khi thao tác nhiều lần, hãy kiểm tra **đối tượng đang chọn**, **công cụ hiện hành**, **Global/Local**, và **Pivot/Center**. Nhớ lưu Scene bằng **Ctrl + S** sau khi bố trí xong.

**Đừng dùng Play Mode để lưu bố cục lâu dài:** những thay đổi Transform thực hiện trong lúc Play thường được Unity khôi phục khi thoát Play. Hãy dừng chạy trò chơi rồi chỉnh Scene ở chế độ biên tập, hoặc ghi lại giá trị cần áp dụng.

## 9. Bài thực hành: bố trí một khối hộp trên nền

**Mục tiêu:** dùng thành thạo chọn đối tượng, Focus, orbit, pan, zoom, Move, Rotate, Scale và nhập số trong Inspector.

### Chuẩn bị

Mở một Scene thử nghiệm 3D trong Unity Editor. Tạo một **Plane** và một **Cube** qua **GameObject > 3D Object**. Đặt Transform của Plane tại Position (0, 0, 0), Rotation (0, 0, 0), Scale (1, 1, 1). Đổi tên Cube thành **KhoiMau** trong Hierarchy.

### Thực hiện

1. Trong **Hierarchy**, chọn **KhoiMau**; nhấn **F** để đưa Cube vào vùng nhìn chính. Lăn chuột để quan sát gần/xa, giữ **Alt + chuột trái** kéo để quan sát các mặt của khối, và dùng **nút chuột giữa** để pan.
2. Nhấn **W**. Thử kéo mũi tên Y lên/xuống, sau đó đặt chính xác **Position = (0, 0.5, 0)** trong Inspector.
3. Nhấn **E**. Thử xoay bằng vòng màu tương ứng, sau đó đặt **Rotation = (0, 45, 0)**.
4. Nhấn **R**. Kéo một tay nắm trục để thay đổi hình dạng, sau đó đặt **Scale = (2, 1, 1)**.
5. Chuyển **Global** và **Local**, quan sát hướng tay nắm khi Cube đang xoay 45 độ. Chuyển **Pivot** và **Center**, quan sát vị trí tay nắm.
6. Chọn góc nhìn **Top** từ Scene Gizmo, rồi trở lại góc nhìn 3D để kiểm tra khối đã nằm trên Plane. Dùng **F** nếu mất dấu đối tượng.
7. Chọn Plane và Cube luân phiên từ **Hierarchy** để xác nhận Inspector đang hiển thị đúng GameObject. Lưu Scene bằng **Ctrl + S**.

### Tự đối chiếu

| Nội dung kiểm tra | Kết quả mong đợi |
| --- | --- |
| GameObject được chọn | **KhoiMau**, không phải Plane. |
| Position của KhoiMau | **X = 0, Y = 0.5, Z = 0**. |
| Rotation của KhoiMau | **X = 0°, Y = 45°, Z = 0°**. |
| Scale của KhoiMau | **X = 2, Y = 1, Z = 1**. |
| Quan sát Scene | Khối hộp dài theo X cục bộ, xoay chéo trên Plane và đáy không xuyên qua Plane (với các Transform đã nêu). |
| Đổi góc nhìn | Orbit/pan/zoom chỉ đổi khung nhìn Scene; các số Transform vẫn giữ nguyên. |

**Thử thách mở rộng:** tạo một GameObject rỗng tên **NhomVatThe** tại Position (0, 0, 0), Rotation (0, 0, 0), Scale (1, 1, 1). Kéo **KhoiMau** vào làm con, sau đó di chuyển NhomVatThe đến Position (3, 0, 0). Với cấu hình cha không xoay và không đổi Scale, Cube sẽ dịch theo cha; kiểm tra sự khác biệt giữa **Position của con trong Inspector** và **vị trí thế giới** mà bạn nhìn thấy. Nếu vị trí cục bộ của con thay đổi khi chuyển cha, đặt lại local Position của con thành (0, 0.5, 0) trước khi đối chiếu.

## 10. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể gặp | Cách xử lý |
| --- | --- | --- |
| Không nhìn thấy đối tượng | Scene view quá xa hoặc đang nhìn lệch hướng | Chọn đối tượng trong Hierarchy, nhấn **F**. |
| Kéo tay nắm nhưng đối tượng đi “chéo” | Đang dùng **Local** trên vật thể đã xoay | Chuyển **Global** nếu muốn đi theo trục thế giới. |
| Nhiều vật thể cùng đổi vị trí | Đã chọn nhiều đối tượng hoặc đang chỉnh Transform của cha | Kiểm tra tập chọn và quan hệ cha – con trong Hierarchy. |
| Không thể thao tác đối tượng trong Scene | Đang ở Game view, dùng sai công cụ hoặc chưa chọn đúng GameObject | Chuyển sang Scene view, chọn lại đối tượng, nhấn **W/E/R**. |
| Đổi kích thước UI làm bố cục sai | Chỉnh Scale của RectTransform thay vì kích thước/anchor | Dùng **Rect Tool** và kiểm tra RectTransform. |
| Transform quay về giá trị cũ | Đã chỉnh trong Play Mode rồi dừng | Chỉnh và lưu Scene ở Edit Mode. |

## Ghi nhớ

**F** đưa đối tượng vào trung tâm quan sát; **Alt + chuột trái**, chuột giữa và con lăn giúp orbit, pan, zoom. **W/E/R** lần lượt **di chuyển/xoay/đổi tỉ lệ**; Inspector cho phép nhập giá trị chính xác. **Global/Local** điều khiển hướng tay nắm; **Pivot/Center** điều khiển vị trí tay nắm. Luôn kiểm tra đối tượng trong **Hierarchy**, các giá trị **Transform** trong **Inspector** và trạng thái **Play Mode** trước khi sửa bố cục Scene.
