# Tạo lớp Actor và phân biệt lớp với instance đặt trong màn chơi

> **Trọng tâm bài học:** Tạo một Actor class rồi phân biệt nguồn Blueprint với những instance cụ thể đặt trong Level. **Nguyên tắc cốt lõi:** Xác định phạm vi lớp, instance, Component hoặc asset dùng chung trước khi chỉnh; dùng một đối tượng đối chứng và dữ liệu sau mở lại để chứng minh thay đổi đúng phạm vi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tạo Blueprint Class có parent là Actor và xác nhận đúng asset trước khi đặt vào Level.
2. Phân biệt Blueprint asset, lớp mà asset định nghĩa, Actor instance và Component bên trong instance.
3. Chọn nơi sửa giữa Class Defaults và Details của một Actor bằng yêu cầu cụ thể.
4. Tạo hai instance cùng lớp nhưng khác dữ liệu, chứng minh sự độc lập bằng bảng trước/sau.
5. Lưu, mở lại và đối chiếu cả Blueprint lẫn dữ liệu đặt trong map, không chỉ nhìn ảnh của phiên đang mở.

## 1. Một lớp không phải một vật đã đặt trong cảnh

Giả sử một khu trưng bày cần nhiều bệ có cùng cấu trúc nhưng khác chiều cao. Nếu mỗi bệ được dựng thủ công bằng một nhóm khối rời, người làm nội dung phải nhớ cách căn đáy, quy ước kích thước và những thuộc tính nào được thay đổi. Khi cách dựng thay đổi, các nhóm dễ lệch nhau.

Một lớp Actor cho phép mô tả cấu trúc và cách khởi tạo ở một nơi. Những bệ đặt trong map là các instance sử dụng định nghĩa ấy. Chúng có thể giữ dữ liệu riêng trong phạm vi lớp cho phép, chẳng hạn chiều cao của từng bệ.

Trong Unreal Engine, có thể tạo lớp gameplay bằng C++ hoặc Blueprint. Bài này dùng Blueprint Class với parent Actor để nhìn trực tiếp mối quan hệ lớp–instance, chưa cần thiết lập trình biên dịch C++.

Một Actor không bắt buộc phải có hình dạng nhìn thấy. Phần hiển thị thường do Component đảm nhiệm. Một Blueprint mới chưa có mesh có thể tồn tại hợp lệ nhưng không hiện thành một khối trong viewport. Đó là khác biệt giữa định nghĩa Actor và việc thêm khả năng hiển thị, không phải bằng chứng việc tạo lớp đã thất bại. Xem [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6).

### 1.1. Bốn thứ cần gọi đúng tên

| Thứ đang nói tới | Ví dụ trong bài | Nó trả lời câu hỏi nào? |
|---|---|---|
| Blueprint asset | `/Game/ActorClassLab/Blueprints/BP_DisplayPlinth` | Mở định nghĩa và chỉnh cấu trúc/logic ở đâu? |
| Lớp Actor do Blueprint định nghĩa | Loại `BP_DisplayPlinth` | Những đối tượng này có chung cấu trúc và quy tắc nào? |
| Actor instance | `Plinth_A` hoặc `Plinth_B` trong map | Đối tượng cụ thể nào đang được chọn và có dữ liệu gì? |
| Component của instance | `BodyMesh` bên trong `Plinth_A` | Phần nào chịu trách nhiệm vẽ khối và có transform tương đối? |

Blueprint asset là một nội dung được quản lý trong Content Browser; lớp là ý nghĩa về kiểu và hành vi mà Blueprint đó định nghĩa. Hai khái niệm liên quan chặt chẽ nhưng không nên đồng nhất chúng với một instance trong Level. Tài liệu [Blueprint Class](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-class-assets-in-unreal-engine?application_version=5.6) mô tả rõ việc tạo một loại Actor rồi đặt các instance của loại đó.

### 1.2. Ba nhận xét đúng cùng một lúc

- `Plinth_A` và `Plinth_B` cùng lớp.
- `Plinth_A` và `Plinth_B` là hai đối tượng riêng.
- Hai đối tượng có thể cùng tham chiếu một Static Mesh asset.

Vì vậy, “khác instance” không có nghĩa “mọi tài nguyên đã được sao chép thành hai file”. Ngược lại, “cùng mesh” không có nghĩa “sửa mọi thuộc tính của A đều sửa B”.

Đổi Location của A là sửa trạng thái đặt của A. Đổi định nghĩa graph của lớp có phạm vi khác. Mở mesh asset dùng chung và chỉnh hình học nguồn lại là phạm vi khác nữa. Bài thực hành cố ý giữ mesh nguồn nguyên vẹn để ba phạm vi không bị trộn.

## 2. Chuẩn bị một bàn thử có thể đối chiếu

Ví dụ được thiết kế theo giao diện và khái niệm Unreal Engine 5.6. Tên nút, cách nhóm menu hoặc cách hiển thị biến có thể khác ở bản cài đang dùng. Khi khác, tìm theo loại asset, tên thuộc tính và đối tượng đích; không đổi nhiều thiết lập toàn dự án để làm giao diện giống ảnh minh họa.

Đây là hướng dẫn thực hành, không phải báo cáo rằng Unreal đã được chạy. Các con số trong bảng là kết quả mong đợi được suy ra từ dữ kiện. Chỉ ghi PASS sau khi bạn tự quan sát được bằng chứng tương ứng.

### 2.1. Điều kiện đầu vào

- Dùng dự án học tập hoặc bản sao riêng có quyền ghi.
- Tạo một Basic Level không dùng World Partition cho lượt đầu, lưu thành `/Game/ActorClassLab/Maps/L_TwinPlinth`.
- Dùng tọa độ và kích thước theo centimet, trục Z hướng lên.
- Dùng một vùng trống cho bàn thử; tạo một Cube tham chiếu tên `GroundRef`, Location `(0, 0, -10)`, Rotation bằng 0, Scale `(8, 6, 0.2)` với cùng nguồn Cube 100 cm. Mặt trên của khối này ở Z = 0, là mốc sàn của bài. Nếu nền sẵn có che khu vực, dùng một map thử trống khác rồi ghi lại điều kiện; không xóa nội dung khác để lấy chỗ.
- Không chạy Play hoặc Simulate trong các lượt chỉnh và ghi mốc của bài.
- Không attach hai bệ vào nhau hoặc vào một Actor khác.
- Giữ Scale của hai Actor bằng `(1, 1, 1)` và Rotation bằng `(0, 0, 0)`.
- Không có graph khác, Level Blueprint hay công cụ Editor tự ghi lại dữ liệu các bệ.
- Không bật Simulate Physics cho mesh của bệ.

Lưu riêng asset và map theo đường dẫn trên để người nhận bằng chứng biết bạn đang chỉnh đúng đầu vào. Nếu dự án bắt buộc dùng World Partition hoặc One File Per Actor, hãy ghi điều đó trong báo cáo và kiểm tra các package Actor liên quan; không mặc định mọi dữ liệu instance đều nằm trong đúng một file map. Lượt nền tảng này chọn map đơn giản để giảm biến số.

### 2.2. Dữ kiện hình học

Bài dùng một Cube có kích thước gốc `100 × 100 × 100 cm`, pivot tại tâm. Có thể chọn Cube tiêu chuẩn từ Engine Basic Shapes cho Static Mesh Component. Không chỉnh hoặc ghi đè asset Engine.

Trước khi dùng công thức:

1. Xác nhận asset được chọn là Cube dự kiến, không phải mesh có tên gần giống từ một gói khác.
2. Mở mesh để đọc kích thước/bounds khi cần; chỉ kiểm tra, không sửa nguồn.
3. Xác nhận chiều cao gốc 100 cm và pivot giữa.
4. Nếu khác, dừng ở đây và chọn đúng nguồn cho bàn thử, hoặc lập lại toàn bộ phép tính theo nguồn thực tế.

Không dùng ảnh phối cảnh làm phép đo kích thước. Nếu asset có pivot lệch hoặc scale nguồn khác, những con số phía dưới không còn đủ điều kiện áp dụng.

### 2.3. Bộ đầu ra nhỏ

Sau lượt chính, bạn cần có:

```text
/Game/ActorClassLab/
├── Blueprints/
│   └── BP_DisplayPlinth
└── Maps/
    └── L_TwinPlinth

L_TwinPlinth:
├── Plinth_A          [BP_DisplayPlinth]
└── Plinth_Right      [BP_DisplayPlinth]
```

Cây trên chỉ liệt kê hai Actor thuộc phạm vi bài; map có thể còn ánh sáng, bầu trời và các thành phần nền của Basic Level. Không xóa các Actor khác chỉ để Outliner giống danh sách rút gọn.

Bàn giao thêm bảng giá trị, ảnh Details của từng đối tượng và bản ghi kiểm tra sau mở lại. Một ảnh hai khối đứng cạnh nhau chưa chứng minh chúng cùng lớp hoặc override được lưu đúng.

## 3. Tạo lớp trước, đặt instance sau

Trong Content Browser, tạo folder `ActorClassLab/Blueprints`. Dùng lệnh tạo Blueprint Class và chọn parent `Actor`. Đặt tên asset `BP_DisplayPlinth`, rồi mở nó.

Đây là phương pháp tạo lớp từ đầu. Unreal còn có cách chuyển một lựa chọn trong Level thành Blueprint, nhưng lượt này không dùng để tránh vô tình mang theo transform hay thành phần ngoài dự kiến. Các phương thức tạo nằm trong [Creating Blueprint Classes](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-blueprint-classes-in-unreal-engine?application_version=5.6).

### 3.1. Xác nhận parent và lưu định nghĩa

Trong Blueprint Editor:

1. Xác nhận tên asset và parent Actor ở vùng thông tin lớp/Class Settings của phiên bản đang dùng.
2. Quan sát Components, My Blueprint, Viewport và các graph.
3. Compile để kiểm tra cấu trúc Blueprint hiện tại, đọc lỗi nếu có.
4. Save asset; xác nhận không còn cảnh báo lưu thất bại.

Không tạo Character hoặc Pawn chỉ vì chúng cũng đặt được vào Level. Bệ trưng bày trong bài chưa cần khả năng được Controller điều khiển. Parent phải phù hợp nhiệm vụ, không phải loại có nhiều tính năng nhất.

Sau bước này, Content Browser có một Blueprint Class nhưng chưa nhất thiết có bệ nào trong map. Việc mở tab Blueprint không tự đặt một instance vào Level.

### 3.2. Cấu trúc Component có chủ đích

Giữ `DefaultSceneRoot` làm root. Thêm Static Mesh Component và đổi tên thành `BodyMesh`. Đảm bảo `BodyMesh` là con trực tiếp của root, không thay root bằng mesh trong lượt này.

```text
BP_DisplayPlinth
└── DefaultSceneRoot
    └── BodyMesh : StaticMeshComponent
```

Chọn Cube đã xác nhận cho ô Static Mesh của `BodyMesh`. Giữ Relative Rotation bằng 0, không thêm parent có scale. Có thể dùng material mặc định đủ nhìn rõ cạnh, không cần tạo material riêng.

Root là mốc ở đáy bệ; mesh sẽ được đẩy lên một nửa chiều cao để đáy khối chạm mốc. Tách root khỏi mesh giúp thay chiều cao mà không đổi nơi đặt Actor.

Theo mô hình Actor của Epic, transform của Actor dựa vào Root Component nếu có; Component con có transform tương đối trong hierarchy. Trong bàn thử này, root đặt ở mặt đất và chỉ Component con nhận chiều cao. Không hiểu việc thay Relative Location của `BodyMesh` là dịch cả Actor.

### 3.3. Component riêng, asset nguồn chung

Khi hai instance được đặt, mỗi instance có `BodyMesh` của nó. Nhưng cả hai Component có thể trỏ tới cùng Cube asset. Tính chất Component được instanced được mô tả trong [Basic Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/basic-components-in-unreal-engine?application_version=5.6).

Đó là cơ sở của phép kiểm sau:

- Thay chiều cao bệ A qua dữ liệu của A sẽ làm graph đặt lại transform cho `BodyMesh` của A.
- Nó không sửa hình học của Cube asset.
- Nó không phải một lệnh duyệt mọi bệ trong Level.
- B cùng lớp vẫn có Component và dữ liệu riêng.

Đừng thêm logic tìm toàn bộ Actor rồi cập nhật chúng trong Construction Script. Điều đó sẽ phá đúng tính độc lập mà bài đang kiểm chứng.

## 4. Công khai ít dữ liệu nhưng đặt nghĩa rõ ràng

Tạo hai biến trong My Blueprint:

| Biến | Kiểu | Default ban đầu | Instance Editable | Vai trò |
|---|---|---:|---|---|
| `HeightCm` | Float | 120 | Có | Dữ liệu yêu cầu chiều cao bệ tính bằng cm |
| `ExhibitKey` | Name | `COMMON` | Có | Mã dữ liệu minh họa đọc trong Details, chưa dùng tra cứu gameplay |

Đặt category cho hai biến là `Plinth Setup` và thêm tooltip.

Tooltip đề xuất cho `HeightCm`: “Chiều cao yêu cầu theo cm; bàn thử hiển thị trong khoảng 80–220 cm. Graph chỉ dùng giá trị để dựng BodyMesh.”

Tooltip đề xuất cho `ExhibitKey`: “Nhãn dữ liệu của instance trong bàn thử; bài chưa triển khai kiểm tra duy nhất.”

Compile rồi xác nhận Class Defaults hiển thị hai biến. Tài liệu [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) giải thích cách mở biến cho việc chỉnh trên instance trong Level Editor.

### 4.1. Instance Editable không có nghĩa “mọi thay đổi đều toàn cục”

Instance Editable cho phép người đặt Actor nhập giá trị riêng ở Details của instance. Nó không biến biến thành bộ nhớ dùng chung giữa mọi Actor.

Tương tự, đặt một giá trị ở Class Defaults không phải lời hứa rằng graph khác sẽ không ghi đè biến khi chạy. Bàn thử cố ý không có đường ghi biến khác để phạm vi quan sát rõ ràng.

Không bật Expose on Spawn, SaveGame, replication hoặc những tùy chọn không cần cho ca này. Đó là các cơ chế khác, không phải điều kiện để có hai instance độc lập trong map.

### 4.2. ExhibitKey không phải Actor label

`ExhibitKey` là một property do lớp của bài định nghĩa. `Plinth_A` là tên thân thiện của Actor trong Editor. Hai giá trị có thể khác nhau và không tự đồng bộ.

Trong bàn thử, bạn có thể đổi tên hiển thị của bệ B mà không đổi `ExhibitKey = B-02`. Việc này chứng minh danh tính nghiệp vụ, cách tìm đối tượng trong Editor và định nghĩa lớp là ba trách nhiệm khác nhau.

Bài không dùng Actor label làm khóa lưu game, khóa mạng hoặc điều kiện cấp quyền. Cũng không có cơ chế tự đảm bảo mọi `ExhibitKey` duy nhất; nếu dự án cần điều đó phải thiết kế và kiểm chứng riêng.

### 4.3. Class Defaults là mốc của lớp

Ở Class Defaults, đặt `HeightCm = 120` và `ExhibitKey = COMMON`. Đừng nhầm ô giá trị mặc định của biến với một Actor đang được chọn trong Level.

[Blueprint Editor Defaults Tab](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-editor-defaults-tab?application_version=5.6) mô tả khu vực này cùng yêu cầu compile để các biến xuất hiện. Class Defaults là nơi đọc mốc chung, không phải lịch sử Undo của từng instance.

## 5. Dùng một graph dựng hình từ dữ liệu instance

Graph của bài không làm gameplay. Nó chỉ biến `HeightCm` của instance hiện tại thành kích thước và độ cao tương đối của `BodyMesh`.

### 5.1. Hợp đồng nhỏ trước khi nối node

Đầu vào:

- `HeightCm` của instance.
- Cube nguồn cao 100 cm, pivot giữa.
- Root và Actor Scale đều theo điều kiện của bàn thử.

Đầu ra:

- `EffectiveHeight = Clamp(HeightCm, 80, 220)`.
- `BodyMesh.RelativeScale3D = (1, 1, EffectiveHeight / 100)`.
- `BodyMesh.RelativeLocation = (0, 0, EffectiveHeight / 2)`.
- `HeightCm` và `ExhibitKey` không bị graph gán lại.

Giới hạn 80–220 là quy tắc của ví dụ học tập, không phải giới hạn của Unreal Engine.

Với chiều cao hợp lệ H, mesh cao H và tâm ở Z = H/2 nên đáy của nó ở Z = H/2 − H/2 = 0 so với root. Khi root của Actor có World Z = 0, đáy nằm ở mặt đất theo giả định của bài.

### 5.2. Sơ đồ logic độc lập với vị trí node

```mermaid
flowchart TD
    A["Chọn lớp BP_DisplayPlinth"] --> B["Tạo một instance trong Level"]
    B --> C["Instance có root và BodyMesh riêng"]
    C --> D["Đọc HeightCm của instance"]
    D --> E["Clamp trong khoảng 80–220"]
    E --> F["Tính Scale Z = H / 100"]
    E --> G["Tính Relative Z = H / 2"]
    F --> H["Đặt scale của BodyMesh instance này"]
    G --> I["Đặt vị trí BodyMesh instance này"]
    H --> I
    I --> J["Đọc lại dữ liệu và hình học"]
    J --> K{"Đúng mốc và phạm vi?"}
    K -->|Có| L["Lưu và kiểm tra sau mở lại"]
    K -->|Không| M["Kiểm đối tượng, graph, root và asset nguồn"]
    M --> D
```

Sơ đồ mô tả luồng suy nghĩ và dữ liệu. Nó không phải file graph có thể dán vào Unreal, cũng không thay cho dây execution thật.

### 5.3. Nối Construction Script

Trong Construction Script của `BP_DisplayPlinth`:

1. Lấy `HeightCm` bằng node Get.
2. Dùng Clamp cho Float, Min = 80, Max = 220.
3. Từ kết quả Clamp, chia 100 để lấy Scale Z và chia 2 để lấy Relative Location Z.
4. Tạo hai Make Vector theo hợp đồng.
5. Kéo tham chiếu `BodyMesh` từ Components vào graph.
6. Từ tham chiếu đó tạo `Set Relative Scale 3D`, nối vector scale vào đầu vào New Scale 3D.
7. Tạo `Set Relative Location` cho cùng `BodyMesh`, nối vector vị trí; giữ Sweep tắt cho phép dựng hình không va chạm này.
8. Nối dây execution từ Construction Script → Set Relative Scale 3D → Set Relative Location.
9. Compile, đọc lỗi, Save.

Biểu diễn chữ để so dây:

```text
Construction Script
  └─ exec → Set Relative Scale 3D
               Target = BodyMesh của self
               New Scale 3D = MakeVector(1, 1, H / 100)
            └─ exec → Set Relative Location
                         Target = cùng BodyMesh của self
                         New Location = MakeVector(0, 0, H / 2)
                         Sweep = false

H = Clamp(Get HeightCm, 80, 220)
```

Các phép tính thuần cung cấp dữ liệu; dây trắng nối các node có execution quy định việc cập nhật Component. Đừng chỉ nối vector rồi bỏ dây execution.

Tài liệu [Construction Script](https://dev.epicgames.com/documentation/en-us/unreal-engine/construction-script-in-unreal-engine?application_version=5.6) mô tả việc khởi tạo sau danh sách Component. Trong Editor, việc chỉnh thuộc tính có thể làm quá trình dựng lại diễn ra; [Blueprints Visual Scripting Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-blueprints-visual-scripting-in-unreal-engine?application_version=5.6) có ví dụ về chu trình này. Không dùng số lần Construction Script chạy làm bộ đếm gameplay.

API chính thức hiện hành mô tả [Set Relative Scale 3D](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeScale3D) và [Set Relative Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeLocation) với Target là Scene Component. Các trang API này có thể mở ở bản tài liệu mới hơn 5.6; hãy đối chiếu pin trên bản cài. Điểm bắt buộc của bàn thử là cập nhật Component `BodyMesh`, không dùng nhầm node đặt transform của cả Actor.

### 5.4. Vì sao không Set HeightCm trong graph?

Nếu graph luôn thực hiện `Set HeightCm = 120` trước khi dựng mesh, mọi giá trị người dùng nhập có thể bị thay lại. Khi ấy, hiện tượng “override không hoạt động” là hậu quả của chính graph.

Bản của bài chỉ đọc `HeightCm`. Clamp tạo một giá trị hữu hiệu để dựng hình nhưng không sửa đầu vào.

Ví dụ, nhập `HeightCm = 300` sẽ tạo H = 220 cho phần hình. Details vẫn có thể ghi đầu vào 300. Đó là hành vi đã thiết kế, không phải lý do kết luận có bệ cao 300 cm. Nếu sản phẩm cần từ chối đầu vào ngoài miền hoặc hiển thị cảnh báo, phải bổ sung cơ chế rõ ràng; không ngầm thay nghĩa của property.

## 6. Sản phẩm mẫu TwinPlinth: hai bệ, một lớp

Mục đích là làm được chuỗi “tạo lớp → đặt hai instance → thay một instance → thay default → kiểm override → đổi label → lưu/mở lại”, trong khi vẫn chỉ có một Blueprint Class nguồn.

### 6.1. Đặt hai instance từ cùng asset

Trở lại `L_TwinPlinth`. Từ Content Browser, kéo đúng `BP_DisplayPlinth` vào Level hai lần. Mỗi lượt là một instance; cách đặt Actor được mô tả trong [Placing Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/placing-actors-in-unreal-engine?application_version=5.6).

Đặt label và transform:

| Actor label ban đầu | Location | Rotation | Scale |
|---|---|---|---|
| `Plinth_A` | `(-200, 0, 0)` | `(0, 0, 0)` | `(1, 1, 1)` |
| `Plinth_B` | `(200, 0, 0)` | `(0, 0, 0)` | `(1, 1, 1)` |

Chọn từng Actor riêng để nhập số. Không chọn cả hai rồi nhập X = 200; thao tác đó có thể đưa cả hai về cùng X. Giao diện transform và cảnh báo chọn nhiều có trong [Transforming Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine?application_version=5.6).

Đọc lại class của từng Actor bằng thông tin Blueprint/Edit Blueprint phù hợp trên Details. Mở asset nguồn từ một Actor rồi xác nhận package path. Không suy ra “cùng class” chỉ vì cả hai có chữ Plinth trong label.

### 6.2. Mốc S0: cả hai kế thừa default

Chưa sửa hai biến trên bất kỳ instance nào. Ghi bảng dự đoán:

| Phạm vi | HeightCm | ExhibitKey | Body scale Z | Body relative Z |
|---|---:|---|---:|---:|
| Class Defaults | 120 | COMMON | Không dùng cột này để đo instance | Không dùng cột này để đo instance |
| Plinth_A | 120 | COMMON | 1.2 | 60 |
| Plinth_B | 120 | COMMON | 1.2 | 60 |

Hai bệ cao 120 cm, đáy ở Z = 0 theo điều kiện bàn thử. Cube nguồn vẫn là cùng asset; Actor Scale của hai bệ vẫn bằng 1.

Chụp một ảnh tổng quan và hai ảnh Details. Ảnh phải cho thấy nhãn đối tượng đang chọn hoặc đủ ngữ cảnh để ghép với bảng dữ liệu.

### 6.3. Mốc S1: chỉ B có dữ liệu riêng

Chọn duy nhất `Plinth_B` ở Level Editor. Trong category `Plinth Setup`:

- Đặt `HeightCm = 160`.
- Đặt `ExhibitKey = B-02`.

Không mở Class Defaults để làm bước này. Chờ Editor cập nhật, rồi chọn A và kiểm tra đối chứng.

| Mục | Giá trị yêu cầu sau S1 |
|---|---|
| Class Defaults HeightCm / ExhibitKey | 120 / COMMON |
| Plinth_A HeightCm / ExhibitKey | 120 / COMMON |
| Plinth_B HeightCm / ExhibitKey | 160 / B-02 |
| BodyMesh A scale Z / relative Z | 1.2 / 60 |
| BodyMesh B scale Z / relative Z | 1.6 / 80 |
| Actor A và B Location | Không đổi so với S0 |

Đây là phép thử độc lập theo đối tượng: A phải giữ mốc trong khi B đổi. Nếu cả hai đổi, dừng và kiểm scope trước khi sửa graph.

Có thể xem chỉ báo khác default bên cạnh property trên B. Giao diện chỉ báo và reset được giải thích trong [Level Editor Details Panel](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-editor-details-panel-in-unreal-engine?application_version=5.6).

### 6.4. Mốc S2: thay default của lớp

Mở đúng Blueprint nguồn. Trong Class Defaults, đổi `HeightCm` từ 120 thành 140; giữ `ExhibitKey = COMMON`. Compile và Save.

Trở lại Level, đọc cả hai instance, không nhập lại bằng tay:

| Mục | S1 | Kỳ vọng S2 |
|---|---:|---:|
| Default HeightCm | 120 | 140 |
| A HeightCm, chưa có sửa riêng | 120 | 140 |
| B HeightCm, đã sửa riêng | 160 | 160 |
| A BodyMesh relative Z | 60 | 70 |
| B BodyMesh relative Z | 80 | 80 |
| A BodyMesh scale Z | 1.2 | 1.4 |
| B BodyMesh scale Z | 1.6 | 1.6 |

Giá trị mặc định và phần sửa trên instance là hai tầng dữ liệu. Kỳ vọng trên giả định property vẫn tồn tại cùng kiểu, không có graph khác ghi đè và A chưa mang override ngoài ý muốn. Không mở rộng kết quả thành cam kết rằng mọi thay đổi phức tạp của Blueprint sẽ giữ nguyên dữ liệu.

Hướng dẫn kỹ thuật do Epic Staff viết về [điều tra Blueprint data loss](https://dev.epicgames.com/community/learning/tutorials/oEn6/investigating-blueprint-data-loss-issues-in-unreal-engine) giải thích defaults, giá trị instance và quá trình dựng lại khi compile. Trang đó ghi phạm vi phiên bản tới UE 5.5; dùng để hiểu mô hình, còn hành vi của dự án 5.6 phải được đối chiếu tại các mốc của bài.

Nếu A không đổi hoặc B mất 160, chưa đánh dấu đạt. Ghi phiên bản, giá trị trước/sau compile, đường dẫn class và những chỗ ghi property. Không “sửa cho giống bảng” rồi coi đó là bằng chứng propagation đúng.

### 6.5. Mốc S3: reset một property rồi phục hồi lựa chọn riêng

Bước này chỉ thực hiện trên bản thử đã ghi đủ S2.

1. Chọn B và tìm đúng `HeightCm`.
2. Xem giá trị mà lệnh Reset to Default sẽ trả về; với mốc S2 của bài, đó phải là 140.
3. Reset riêng property này, không reset toàn Actor hay toàn Component.
4. Đọc B = 140, Body scale Z = 1.4, relative Z = 70.
5. Xác nhận A vẫn 140 và default vẫn 140.
6. Nhập lại `HeightCm = 160` cho B để hoàn tất cấu hình cuối.
7. Xác nhận `ExhibitKey = B-02` chưa bị reset theo.

Reset ở đây là trở về mốc mặc định hiện tại, không phải quay về giá trị đã từng có ở S0. Nếu muốn hoàn tác thao tác vừa làm, Undo là câu hỏi khác; không dùng hai khái niệm thay cho nhau.

Kết thúc S3, A và B trở lại kết quả S2 về chiều cao, nhưng bạn đã chứng minh được phạm vi của thao tác reset.

### 6.6. Mốc S4: đổi Actor label, không đổi lớp

Đổi label của B từ `Plinth_B` thành `Plinth_Right` bằng ô tên Actor trên Details hoặc thao tác đổi tên phù hợp trong Outliner.

Kiểm ngay sau đổi:

- Outliner tìm thấy `Plinth_Right`.
- Actor đó vẫn thuộc `BP_DisplayPlinth`.
- `HeightCm = 160` và `ExhibitKey = B-02`.
- Location vẫn là `(200, 0, 0)`.
- Blueprint asset vẫn ở `/Game/ActorClassLab/Blueprints/BP_DisplayPlinth`.
- A không bị đổi label, giá trị hay vị trí.

Không dùng lệnh Rename trên asset trong Content Browser cho phép thử này. [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6) mô tả đường dẫn asset và các thao tác quản lý có phạm vi khác. Ở đây bạn chỉ đổi tên thân thiện của một Actor để tìm trong Editor.

### 6.7. Mốc S5: lưu và mở lại

Lưu Blueprint nguồn và map, đọc lỗi nếu có. Đóng map sang một map khác rồi mở lại `L_TwinPlinth`. Nếu muốn kiểm tra qua một phiên Editor mới, lưu công việc liên quan và mở lại dự án bình thường; không cần gây crash hay tắt cưỡng bức.

Bảng trạng thái cuối:

| Đối tượng | Class/path nguồn | HeightCm | ExhibitKey | Location | Body relative Z / scale Z |
|---|---|---:|---|---|---|
| Default lớp | BP_DisplayPlinth | 140 | COMMON | Không áp dụng | Không dùng để nghiệm thu vị trí instance |
| Plinth_A | BP_DisplayPlinth | 140 | COMMON | (-200, 0, 0) | 70 / 1.4 |
| Plinth_Right | BP_DisplayPlinth | 160 | B-02 | (200, 0, 0) | 80 / 1.6 |

Map mở được chỉ là bước đầu. Chỉ khi đủ các giá trị cùng đúng sau mở lại mới có bằng chứng rằng nội dung của lượt thử đã được lưu theo yêu cầu.

Nếu project dùng package Actor riêng, lựa chọn Save có thể liên quan nhiều package. Đọc danh sách và lỗi thực tế; không suy rằng bấm một nút luôn ghi mọi thứ thành công.

### 6.8. Vì sao thiết kế bàn thử như vậy?

1. **Chỉ một Blueprint nguồn:** bỏ khả năng hai khối giống nhau nhưng thuộc hai lớp đã duplicate. Hai instance cùng nguồn làm rõ phạm vi Class Defaults.
2. **Root ở đáy, BodyMesh là con:** thay chiều cao qua transform của Component mà không kéo Actor khỏi mốc mặt đất. Bảng tọa độ giúp kiểm tra công thức độc lập với cảm giác nhìn.
3. **A làm đối chứng, B có override:** không chỉ nhìn kết quả của một đối tượng. Khi default thay đổi, hai đường dữ liệu phải được phân biệt.
4. **Đổi label ở cuối:** tách việc nhận diện trong Outliner khỏi cấu trúc lớp và dữ liệu cấu hình; tránh dùng tên thân thiện như một cam kết gameplay.
5. **Lưu và mở lại sau các mốc:** phân biệt trạng thái đang thấy trong bộ nhớ với dữ liệu đã được ghi. Không dùng ảnh chụp trước Save làm bằng chứng cuối cùng.

### 6.9. Nhánh ngoại lệ: dữ kiện không còn đúng

Nếu Cube nguồn cao 200 cm thay vì 100 cm, không tiếp tục dùng `H / 100`. Với cùng pivot tâm và các giả định khác giữ nguyên, Scale Z đúng là `H / 200`; Relative Z vẫn H/2. Tuy nhiên, báo cáo phải ghi rõ bạn đã rẽ khỏi fixture 100 cm hoặc chọn lại nguồn để quay về bài chuẩn.

Nếu Actor Scale Z là 2, chiều cao world bị nhân thêm 2. Chỉnh `HeightCm` cho tới khi trông giống dự kiến sẽ che nguyên nhân. Trả Actor Scale về 1 trong bản thử, đọc lại graph và ghi điều kiện đã sửa.

Nếu bệ có parent, Relative Location và world location có thể khác. Dừng phép kiểm tọa độ của bài, xác nhận hierarchy; không báo sai lớp chỉ vì một mốc transform đã bị thay.

## 7. Đọc bằng chứng ở đúng phạm vi

Một báo cáo tốt không cần nhiều ảnh giống nhau. Nó cần trả lời được câu hỏi “thay đổi này nằm ở đâu và ảnh hưởng cái gì?”.

### 7.1. Ma trận kiểm chứng

| Mã | Điều kiện và hành động | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| TC-01 | Mở Blueprint nguồn | Parent Actor; DefaultSceneRoot → BodyMesh | Ảnh class và hierarchy |
| TC-02 | Đặt A/B từ cùng asset, chưa sửa biến | Cùng lớp, dữ liệu 120 / COMMON, vị trí khác nhau | Hai ảnh Details + path nguồn |
| TC-03 | Chỉ sửa B thành 160 / B-02 | A và Class Defaults giữ mốc 120 / COMMON | Bảng S0 → S1 |
| TC-04 | Đổi default HeightCm thành 140, Compile | A 140; B giữ 160, mesh đúng công thức | Bảng S1 → S2 |
| TC-05 | Reset riêng HeightCm của B rồi nhập lại 160 | B từng về 140 rồi về 160; ExhibitKey vẫn B-02 | Ảnh trước/sau hoặc bảng ghi |
| TC-06 | Đổi label B thành Plinth_Right | Class, property và transform không đổi | Path class + ảnh Details |
| TC-07 | Save và mở lại map | Hai instance giữ trạng thái cuối S5 | Ảnh sau mở lại, ghi map/version |
| TC-08 | Đối chiếu graph | Không Set HeightCm, không tìm/chỉnh bệ khác | Ảnh graph đầy đủ target và dây exec |

Bảng là tiêu chí, chưa phải kết quả chạy. Ghi observed và trạng thái riêng cho mỗi dòng.

### 7.2. Phiếu ghi nhận trung thực

```json
{
  "fixture": "TwinPlinth",
  "engineVersion": null,
  "documentationBaseline": "UE 5.6",
  "map": "/Game/ActorClassLab/Maps/L_TwinPlinth",
  "blueprint": "/Game/ActorClassLab/Blueprints/BP_DisplayPlinth",
  "scope": "editor class-instance exercise",
  "executionStatus": "NOT RUN",
  "expectedFinal": {
    "classDefaultHeightCm": 140,
    "actors": [
      {
        "label": "Plinth_A",
        "heightCm": 140,
        "exhibitKey": "COMMON",
        "location": [-200, 0, 0],
        "bodyRelativeZ": 70,
        "bodyScaleZ": 1.4
      },
      {
        "label": "Plinth_Right",
        "heightCm": 160,
        "exhibitKey": "B-02",
        "location": [200, 0, 0],
        "bodyRelativeZ": 80,
        "bodyScaleZ": 1.6
      }
    ]
  },
  "observedAfterReopen": null,
  "checks": {
    "TC-01": "NOT RUN",
    "TC-02": "NOT RUN",
    "TC-03": "NOT RUN",
    "TC-04": "NOT RUN",
    "TC-05": "NOT RUN",
    "TC-06": "NOT RUN",
    "TC-07": "NOT RUN",
    "TC-08": "NOT RUN"
  }
}
```

Khi thực hành, điền version đang là null bằng thông tin thật, ghi observed và liên kết ảnh/tệp bằng chứng thực tế. Không chỉ sửa mọi trạng thái thành PASS vì dữ liệu mong đợi đã có sẵn.

Nếu Save thất bại, đánh dấu TC-07 là BLOCKED và giữ lỗi. Không tiếp tục ghi “đã mở lại đúng” trên cơ sở một phiên chưa hề đóng/mở lại.

### 7.3. Ba tầng kết luận

- **Kiểu:** A và B cùng class, căn cứ từ thông tin nguồn.
- **Trạng thái:** A và B có dữ liệu/transform theo bảng, căn cứ từ từng instance.
- **Lưu trữ:** trạng thái vẫn đúng sau mở lại, căn cứ từ lượt S5.

Đạt ba tầng này vẫn chưa chứng minh networking, input, hiệu năng, collision gameplay, khả năng lưu game hoặc bản đóng gói. Đó là các mục tiêu khác.

### 7.4. Hợp đồng bàn giao đầu-cuối và nhánh chặn

Bộ bàn giao TwinPlinth gồm Blueprint nguồn, map đã lưu, bảng S0–S5, phiếu JSON ở trên và bằng chứng ghép được với từng TC. Bảng dưới đây là sản phẩm tham chiếu để người khác nghiệm thu cùng lượt, không phải một báo cáo chạy sẵn. Cột quan sát khởi đầu giữ **NOT RUN**; khi thực hành, ghi giá trị thật cùng ảnh/path thay vì chỉ đổi nhãn trạng thái.

| Mã | Given — đầu vào đã xác nhận | When — thao tác duy nhất | Then — điều kiện chấp nhận | Quan sát hiện tại |
|---|---|---|---|---|
| TP-01 | Đúng map và hai Actor vừa đặt từ Blueprint nguồn | Đọc nguồn lớp, selection và dữ liệu S0 của từng Actor | Cùng `BP_DisplayPlinth`; A/B có Location khác nhau, HeightCm cùng 120 và ExhibitKey cùng COMMON; không dùng label làm bằng chứng cùng lớp | NOT RUN |
| TP-02 | S0 hợp lệ, chỉ B được chọn | Nhập B = 160 / B-02 | Default và A giữ 120 / COMMON; B có Body relative Z = 80, scale Z = 1.6; Location hai Actor không đổi | NOT RUN |
| TP-03 | S1 hợp lệ và không có đường ghi HeightCm khác | Đổi default thành 140 rồi Compile | A nhận 140 với Body relative Z = 70, scale Z = 1.4; B giữ 160 / B-02 với 80 / 1.6; không nhập tay để làm khớp bảng | NOT RUN |
| TP-04 | Đã thử reset riêng HeightCm và trả B về 160 | Đổi label B thành Plinth_Right | Source class, ExhibitKey B-02, HeightCm 160 và Location (200, 0, 0) không đổi; A vẫn 140 / COMMON | NOT RUN |
| TP-05 | S4 đúng và Save không báo lỗi cho nội dung liên quan | Mở lại L_TwinPlinth theo lượt S5 | A vẫn 140 / COMMON, bên phải vẫn 160 / B-02; Body và Location khớp expectedFinal; kèm bằng chứng của phiên sau mở lại | NOT RUN |

Muốn chốt kết luận **“cùng lớp, khác dữ liệu instance, đã lưu”**, phải đối chiếu cả ba tầng ở mục 7.3: nguồn lớp, trạng thái từng đối tượng và dữ liệu sau mở lại. TC-08 còn phải xác nhận graph chỉ đọc đầu vào và cập nhật `BodyMesh` của self; hai ảnh hình học giống dự kiến không thay thế kiểm tra đó.

**Nhánh chặn:** nếu TC-04 cho thấy B mất 160 sau Compile, ghi **FAIL** kèm dữ liệu trước/sau nếu đã thu được, giữ bản thử để điều tra và chưa công nhận chuỗi chính đạt. Nếu chưa thể thực hiện TC-07 do lỗi Save, ghi **BLOCKED** cùng lỗi và giữ `observedAfterReopen = null`; không thay nó bằng trạng thái còn trong bộ nhớ. Nếu không có dữ liệu trước sự cố, nói rõ thiếu bằng chứng, không dựng lại lịch sử từ expected. Việc sửa hoặc dựng lại trên bản sao là một lượt mới có mốc mới, không xóa thất bại của lượt trước.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Điều cần kiểm tra | Hệ quả nếu bỏ qua | Cách sửa và điểm kiểm chứng |
|---|---|---|---|
| Mở Blueprint nhưng không thấy bệ trong Level | Đã đặt instance chưa? | Nhầm định nghĩa thành vật thể trong map | Đặt từ đúng asset rồi xác nhận dòng Actor mới trong Outliner |
| Có Actor nhưng viewport không thấy khối | BodyMesh có mesh, hiển thị và vị trí đúng không? | Tạo lại lớp không giải quyết thiếu khả năng render | Kiểm hierarchy, mesh nguồn và focus đúng Actor; không đổi parent tùy tiện |
| Sửa chiều cao B nhưng A cũng đổi | Có đang chọn nhiều hoặc sửa Class Defaults? | Thay đổi vượt phạm vi một instance | Undo thao tác sai nếu còn phù hợp, chọn riêng B và đọc tiêu đề Details trước khi nhập |
| Sửa A không ảnh hưởng B nhưng đổi mesh nguồn làm cả hai đổi | Tham chiếu cùng asset có đúng không? | Tưởng Component không độc lập | Phân biệt instance Component và shared mesh asset; không sửa Cube nguồn trong bài |
| Default đã là 140 nhưng A vẫn 120 | A có sửa riêng, graph ghi lại hoặc class khác? | Kết luận sai rằng mọi default đều không truyền | Ghi giá trị/override, đối chiếu đúng class và graph trước khi reset có chủ ý |
| B mất 160 sau Compile | Property/kiểu/class có đổi hoặc đường ghi khác không? | Mất dữ liệu nhưng báo đạt vì hình vẫn gần giống | Dừng, lưu bằng chứng và tối giản repro trên bản sao; không nhập lại rồi xóa dấu vết lỗi |
| HeightCm đổi trong Details nhưng hình không đổi | Dây exec, target BodyMesh, Compile và construction graph | Dữ liệu đúng nhưng output chưa cập nhật | Kiểm node lấy biến, cả hai setter và lỗi compile; không thay Actor Scale để che lỗi |
| Chiều cao world gấp đôi | Actor/parent Scale hoặc nguồn Cube khác | Sai phép đo được gán cho default/override | Trả điều kiện bàn thử về chuẩn rồi tính lại |
| Đổi label mà tưởng đã tạo loại mới | Class path của Actor trước/sau | Hai tên bị hiểu thành hai lớp | Đọc path nguồn; muốn loại mới phải thiết kế class/variant riêng, không suy từ label |
| Duplicate B rồi gọi đó là instance mặc định mới | B có override 160 / B-02 | Bản sao có thể mang theo dữ liệu riêng | Nếu cần kiểm default mới, đặt từ asset nguồn trên bản thử riêng và ghi dữ kiện; không dùng bản duplicate làm chứng cứ |
| Reset B về 120 dù default hiện là 140 | Có đang nhớ giá trị lịch sử thay vì đọc mốc hiện tại? | Nhầm Reset to Default với Undo | Đọc giá trị trong lệnh reset ở đúng property; kỳ vọng là mốc hiện tại của class trong ca này |
| Ảnh cuối đúng nhưng mở lại sai | Blueprint và map/package đã được lưu hợp lệ chưa? | Chỉ kiểm bộ nhớ, bỏ sót lỗi bàn giao | Ghi lỗi Save, lưu đúng phạm vi rồi chạy lại S5 với observed riêng |
| Đặt HeightCm = 300 nhưng mesh chỉ cao 220 | Quy tắc Clamp của graph | Tưởng giá trị gốc được tự sửa hoặc render bị lỗi | Đọc cả input và H hữu hiệu; đúng thiết kế này là input 300, hình 220 |
| Dùng label làm khóa gameplay bền vững | Label thuộc workflow Editor nào? | Đổi tên phục vụ tìm kiếm có thể phá logic thiết kế sai | Dùng dữ liệu/định danh nghiệp vụ được thiết kế riêng; bài không dùng label để cấp quyền hay lưu tiến trình |

Chẩn đoán theo một biến mỗi lượt. Nếu vừa đổi parent, sửa mesh, chuyển folder và thay nhiều graph, bạn đã làm mất khả năng phân biệt nguyên nhân. Quay về bản thử có mốc rõ thay vì tiếp tục sửa ngẫu nhiên.

## 9. Khi nào sửa instance, khi nào sửa lớp?

Dùng những câu hỏi sau trước khi bấm vào một ô giá trị.

### 9.1. Chỉ vị trí hoặc cấu hình của một lần đặt khác đi

Ví dụ: bệ bên phải phải cao 160 cm để khớp bố cục riêng của căn phòng.

Sửa property của instance B và giữ A làm đối chứng. Không duplicate Blueprint chỉ để có một con số khác nếu đó chính là dạng dữ liệu lớp đã chủ ý cho phép chỉnh riêng.

### 9.2. Quy tắc dựng bệ thay đổi cho mọi instance

Ví dụ: công thức dựng bệ cần bổ sung một tấm chân có cùng cấu trúc, hoặc phải sửa lỗi nhầm target Component.

Sửa cấu trúc/graph của lớp. Trước khi chấp nhận thay đổi, kiểm ít nhất một instance kế thừa default và một instance có cấu hình riêng. Sửa một nguồn tái sử dụng làm tăng phạm vi ảnh hưởng, nên cần bằng chứng tương ứng.

### 9.3. Một loại nội dung cần default ổn định khác

Ví dụ: nhiều map dùng một loại bệ “cao dành cho tượng”, thường bắt đầu từ 180 cm và có cách trình bày thống nhất. Khi đó có thể cân nhắc Blueprint con hoặc cấu hình dữ liệu riêng, thay vì lặp cùng override hàng chục lần.

Đây là một lựa chọn thiết kế tiếp theo, không phải yêu cầu của TwinPlinth. Child class vẫn là lớp; nó không phải việc attach B dưới A trong Outliner. Kế thừa kiểu và parent transform không cùng nghĩa.

### 9.4. Nguồn tài nguyên chung thực sự cần đổi

Ví dụ: Cube thử được thay bằng một mesh bệ riêng có kích thước và pivot khác.

Đánh giá tất cả nơi dùng mesh và cập nhật hợp đồng dựng hình. Không coi việc chọn mesh mới là thay đổi thẩm mỹ vô hại nếu công thức đang dựa vào bounds 100 cm. Ghi dữ kiện nguồn và nghiệm thu lại.

## 10. Bài thực hành

Làm trên map hoặc bản sao bài tập riêng. Các dữ kiện dưới đây đủ để tự giải; không cần giữ kết quả của bài trước làm đầu vào cho bài sau.

### Bài 1. Phân loại bốn thao tác

Một dự án có class `BP_InfoStand`, hai instance `Stand_North` và `Stand_South` cùng dùng mesh `SM_Stand`. Class có biến `PanelHeightCm` cho chỉnh từng instance.

Chọn đúng nơi thao tác cho từng yêu cầu:

1. Chỉ `Stand_South` chuyển sang X = 700.
2. Mọi instance chưa sửa riêng phải bắt đầu với `PanelHeightCm = 150`.
3. Chỉ `Stand_North` có `PanelHeightCm = 180`.
4. Thay đổi hình học thật của `SM_Stand` dùng chung.

Với mỗi yêu cầu, nêu một bằng chứng đối chứng cho thấy không sửa nhầm phạm vi.

### Bài 2. Theo dõi default và override

Class `BP_LabPillar` có biến `HeightCm`, không có graph ghi lại biến. Mốc đầu:

- Default = 100.
- Instance A chưa sửa riêng, đang là 100.
- Instance B đã sửa riêng thành 150.

Thực hiện:

1. Đổi Class Defaults thành 120, Compile.
2. Reset riêng HeightCm của B về default hiện tại.
3. Đặt HeightCm của A thành 170.
4. Đổi Class Defaults thành 130, Compile.

Điền A/B/default sau từng bước. Giải thích vì sao không thể dùng một quy tắc “đổi default thì mọi instance bằng nhau” cho toàn chuỗi.

### Bài 3. Đổi nguồn hình học

Một Actor có root ở mặt đất, Actor Scale = 1, không parent. Mesh cao gốc 200 cm, pivot giữa. Graph muốn hiển thị chiều cao 150 cm và giữ đáy ở Z = 0 so với root.

1. Tính Scale Z và Relative Location Z của mesh.
2. Một người vẫn dùng `H / 100`, kết quả chiều cao là bao nhiêu?
3. Nếu người đó đưa Actor lên Z = -75 để che phần sai, cách làm đó có khôi phục đúng hợp đồng root ở đáy không? Giải thích.

### Bài 4. Truy tìm việc sửa bị ghi lại

Class `BP_TestPlinth` có property editable `HeightCm`, default 100. Trong Construction Script, graph thực hiện:

```text
Construction Script
  → Set HeightCm = 100
  → H = Clamp(HeightCm, 80, 220)
  → cập nhật BodyMesh theo H
```

Bạn chọn riêng một instance, nhập HeightCm = 180 nhưng sau cập nhật thấy lại 100.

1. Nêu nguyên nhân có bằng chứng từ graph.
2. Đề xuất sửa tối thiểu nếu yêu cầu là cho phép mỗi instance cao riêng.
3. Viết một phép thử hai instance để xác minh, gồm giá trị default và đầu vào riêng.
4. Vì sao thêm một Set HeightCm = 180 trong BeginPlay không phải lời giải đúng cho yêu cầu chỉnh trong Editor?

### Bài 5. Đánh giá báo cáo “cùng lớp, khác instance”

Nhóm bàn giao hai ảnh khối có tên `Pillar_Left` và `Pillar_Right`. Báo cáo ghi “hai instance độc lập, đã lưu” nhưng thiếu path class, không có bảng trước/sau và không nêu đã mở lại map.

Dữ kiện thêm: có hai asset `BP_Pillar` và `BP_Pillar_Copy` trong cùng folder; cả hai dùng cùng mesh. Bạn chưa biết mỗi khối được đặt từ asset nào.

1. Liệt kê tối thiểu năm thông tin/bằng chứng cần bổ sung.
2. Nêu một phép thử chỉ thay một property trên một instance.
3. Nêu một phép thử liên quan Class Defaults để phân biệt hai khối cùng nguồn với hai lớp duplicate.
4. Trạng thái báo cáo hiện tại nên là gì đối với các kết luận chưa có bằng chứng?

## 11. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1.**

1. Chọn riêng Stand_South ở Level Editor, sửa Location X của instance. Đọc lại Stand_North vẫn giữ vị trí cũ.
2. Mở đúng BP_InfoStand, sửa Class Defaults của PanelHeightCm. Kiểm class path và một instance chưa override; không suy rằng instance đã sửa riêng bắt buộc đổi theo.
3. Chọn riêng Stand_North, sửa property PanelHeightCm của instance. Default và Stand_South là hai đối chứng.
4. Chỉnh asset SM_Stand trong workflow quản lý mesh phù hợp, sau khi đánh giá nơi tham chiếu và có bản thử. Hai Actor cùng dùng nguồn nên có thể cùng nhận hình học thay đổi; đây không phải sửa transform của một instance.

**Bài 2.**

| Mốc | Default | A | B |
|---|---:|---:|---:|
| Đầu vào | 100 | 100 | 150 |
| Sau đổi default thành 120 | 120 | 120 | 150 |
| Sau reset riêng B | 120 | 120 | 120 |
| Sau đặt A thành 170 | 120 | 170 | 120 |
| Sau đổi default thành 130 | 130 | 170 | 130 |

A giữ 170 ở cuối vì đã có sửa riêng. B sau reset được đưa về mốc mặc định rồi nhận mốc mới theo điều kiện của bài. Các kết quả là kỳ vọng của ca property đơn giản đã mô tả; nếu quan sát khác phải giữ dấu vết và kiểm tra trạng thái sửa riêng/graph, không nhập lại để làm giả một phép kiểm thành công.

**Bài 3.**

Scale Z = 150 / 200 = 0.75. Relative Z = 150 / 2 = 75. Phạm vi hình học theo root là [0, 150].

Dùng H/100 cho mesh gốc 200 tạo Scale Z = 1.5, nên cao thực tế 300 cm. Nếu tâm vẫn được đặt ở 75, đáy ở -75 và đỉnh ở 225 so với root.

Dịch Actor xuống -75 không sửa công thức hoặc đưa root về đáy. Trong cấu hình sai đó còn làm đáy world xuống thấp hơn; kể cả chọn một độ dời khác để che hình, bạn vẫn phá ý nghĩa mốc root. Phải sửa Scale theo kích thước nguồn, giữ vị trí Actor theo hợp đồng.

**Bài 4.**

Nguyên nhân nằm ở lệnh Set HeightCm = 100 trong Construction Script. Nó ghi lại chính property người dùng nhập trước khi tính H.

Sửa tối thiểu là bỏ lệnh ghi mặc định cưỡng bức; chỉ Get HeightCm để tính giá trị hữu hiệu và cập nhật BodyMesh. Class Defaults vẫn đặt 100.

Đặt hai instance A/B, A giữ 100, B nhập 180; kiểm A và default vẫn 100, B giữ property 180 và mesh đúng chiều cao. Compile, lưu và mở lại để kiểm dữ liệu bền qua phiên.

Set 180 trong BeginPlay là một thay đổi runtime, không đáp ứng cấu hình riêng của từng instance trong Editor và vẫn tạo một giá trị cưỡng bức khác. Nó còn khiến mọi instance chạy đường đó có cùng đầu vào thay vì tôn trọng dữ liệu của chúng.

**Bài 5.**

Cần bổ sung: map và phiên bản; class/package path của từng Actor; Actor label và transform; property cụ thể của từng instance cùng default; graph nào ghi property; bảng trước/sau một thay đổi có kiểm soát; lỗi/trạng thái Save; dữ liệu sau mở lại cùng ảnh ghép được với Actor đã chọn. Năm mục bất kỳ trong danh sách chưa đủ nếu vẫn bỏ sót đúng kết luận cần chứng minh.

Phép thử instance: chọn riêng Left, đổi một biến editable từ 100 sang 160, kiểm Right và Class Defaults không đổi. Ghi ngữ cảnh lựa chọn để loại chọn nhiều.

Phép thử lớp: trước hết xác nhận path nguồn. Với hai instance chưa override của cùng class, đổi một default có chủ ý và kiểm cả hai theo mốc. Nếu chúng thuộc BP_Pillar và BP_Pillar_Copy, sửa default của một lớp không phải phép thử đồng bộ default giữa hai instance cùng nguồn. Không dùng hình giống nhau thay bằng chứng class path.

Kết luận chưa được kiểm phải ghi NOT RUN hoặc chưa đủ bằng chứng; nếu có lỗi quyền ghi/ngăn cản thì ghi BLOCKED kèm nguyên nhân. Không gọi PASS cho cùng class, độc lập hoặc đã lưu chỉ từ hai ảnh cuối.

</details>

## 12. Câu hỏi tự kiểm tra

1. Có Blueprint Class trong Content Browser nhưng chưa có instance trong map có mâu thuẫn không?
2. Hai Actor cùng lớp và cùng mesh có bắt buộc có cùng HeightCm không? Điều kiện nào cho phép khác?
3. Vì sao thay Relative Scale của BodyMesh một instance không tương đương sửa hình học của mesh asset?
4. Đổi label của Actor có tự tạo class mới hoặc đổi ExhibitKey không?
5. Vì sao default mới 140 không đồng nghĩa reset về giá trị lịch sử 120?
6. Vì sao chỉ nhìn hình sau Compile chưa đủ chứng minh dữ liệu đã được lưu?
7. Nếu biến HeightCm = 300 nhưng graph dùng Clamp 80–220, cần ghi những giá trị nào để báo cáo không mâu thuẫn?

<details>
<summary>Đáp án gợi ý cho 7 câu tự kiểm tra</summary>

1. Không mâu thuẫn. Asset định nghĩa loại Actor; việc đặt vào map là thao tác tạo một instance cụ thể. Một lớp có thể tồn tại mà chưa được dùng trong map đang mở.
2. Không bắt buộc. Biến được thiết kế cho chỉnh trên instance có thể mang sửa riêng; cùng class nghĩa là chung định nghĩa chứ không phải mọi property luôn giống nhau.
3. BodyMesh là Component thuộc instance đang xét; Relative Scale thay cách Component đó sử dụng hình học. Mesh asset là nguồn có thể được nhiều Component tham chiếu. Sửa nguồn và sửa cách dùng nguồn có phạm vi khác.
4. Không. Label phục vụ nhận diện thân thiện trong Editor. ExhibitKey là property độc lập của ví dụ; class được xác định bởi nguồn Blueprint, không bằng việc label có giống tên asset hay không.
5. Reset to Default dùng mốc hiện tại của đúng property/ngữ cảnh, không duyệt lịch sử chỉnh sửa. Trong ca đã nêu, mốc hiện tại là 140; quay lại thao tác trước thuộc câu hỏi Undo hoặc phục hồi dữ liệu.
6. Hình có thể đang phản ánh dữ liệu trong bộ nhớ và output dựng lại của graph. Cần Save hợp lệ và đọc lại sau mở map/phiên tương ứng mới có bằng chứng cho phần lưu trữ.
7. Ghi input HeightCm = 300, EffectiveHeight = 220, hình học được tính theo H = 220 và điều kiện scale/source đang áp dụng. Không báo property tự thành 220 nếu graph không ghi lại nó.

</details>

## 13. Checklist nghiệm thu

- [ ] Xác nhận Blueprint source đúng path và parent Actor.
- [ ] Đọc hierarchy DefaultSceneRoot → BodyMesh, không vô tình đổi root hoặc thêm parent có scale.
- [ ] Xác nhận Cube nguồn 100 cm và pivot tâm, không sửa asset Engine.
- [ ] Kiểm HeightCm và ExhibitKey được chỉnh riêng trên instance theo thiết kế.
- [ ] Lần theo graph từ dữ liệu instance đến đúng BodyMesh và kiểm đủ dây execution.
- [ ] Chứng minh A và B có cùng class bằng path, không bằng label hoặc hình dạng.
- [ ] Ghi S0/S1 để chỉ ra một override của B không làm đổi A hoặc default.
- [ ] Ghi S2 để phân biệt A kế thừa mốc 140 và B giữ 160 theo điều kiện bàn thử.
- [ ] Reset đúng một property trên B, đọc mốc hiện tại rồi phục hồi cấu hình cuối có chủ ý.
- [ ] Đổi label B thành Plinth_Right và xác nhận class, ExhibitKey, transform không đổi.
- [ ] Lưu đúng asset/map/package liên quan, giữ mọi lỗi Save thay vì bỏ qua.
- [ ] Mở lại và ghi observed riêng cho trạng thái cuối, không sao chép expected thành kết quả chạy.
- [ ] Tách rõ phần đã kiểm trong Editor với gameplay, packaged build và lưu game chưa được kiểm.
- [ ] Giữ bản ghi điều kiện/phiên bản để người khác tái hiện cùng bàn thử.

## 14. Tổng kết

Một Actor class định nghĩa cấu trúc và hành vi có thể dùng lại. Những Actor đặt trong Level là các instance cụ thể, có Component và dữ liệu riêng nhưng có thể cùng sử dụng tài nguyên nguồn. Chỉnh đúng phạm vi đòi hỏi đọc class path, lựa chọn hiện tại, giá trị default và phần sửa trên instance trước khi đánh giá kết quả.

TwinPlinth không cần nhiều tính năng để làm rõ điều đó: một Blueprint nguồn, hai bệ, một biến chiều cao và các mốc trước/sau đủ tạo ra phép kiểm có thể đối chiếu. Chỉ hoàn tất lượt học khi bạn giải thích được vì sao một thay đổi thuộc lớp hoặc thuộc instance, rồi chứng minh dữ liệu đúng sau lưu và mở lại.

## Tài liệu tham khảo

- [Blueprint Class, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-class-assets-in-unreal-engine?application_version=5.6): định nghĩa lớp và quan hệ với instance.
- [Creating Blueprint Classes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-blueprint-classes-in-unreal-engine?application_version=5.6): chọn parent và tạo Blueprint asset.
- [Blueprint Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): property và khả năng chỉnh trên instance.
- [Blueprint Editor Defaults Tab, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-editor-defaults-tab?application_version=5.6): giá trị mặc định của lớp.
- [Actors, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6): root và Component của Actor.
- [Basic Components, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/basic-components-in-unreal-engine?application_version=5.6): Component instancing.
- [Construction Script, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/construction-script-in-unreal-engine?application_version=5.6): khởi tạo instance.
- [Blueprints Visual Scripting Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-blueprints-visual-scripting-in-unreal-engine?application_version=5.6): liên hệ Component, graph, compile và biến instance.
- [Placing Actors, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/placing-actors-in-unreal-engine?application_version=5.6): đặt Actor vào Level.
- [Transforming Actors, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/transforming-actors-in-unreal-engine?application_version=5.6): nhập transform và phạm vi chọn nhiều.
- [Level Editor Details Panel, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-editor-details-panel-in-unreal-engine?application_version=5.6): lựa chọn, label và chỉ báo/reset default.
- [Working with Assets, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6): path và quản lý asset trong Editor.
- [Set Relative Scale 3D](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeScale3D), [Set Relative Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeLocation): API hiện hành; kiểm pin theo phiên bản cài đặt.
- [Investigating Blueprint data loss issues, Epic Staff](https://dev.epicgames.com/community/learning/tutorials/oEn6/investigating-blueprint-data-loss-issues-in-unreal-engine): mô hình defaults/instance và điều tra khác biệt qua compile/load; phạm vi phiên bản của bài nguồn không phải chứng nhận cho project của bạn.
