# Phân biệt World, Level, Actor, Component và asset

> **Trọng tâm bài học:** Phân biệt ngữ cảnh World, nội dung Level, Actor instance, Component và asset bằng quan hệ chứa, attachment và tham chiếu, thay vì chỉ nhìn hình dáng trong Viewport. **Nguyên tắc cốt lõi:** Trước mỗi thay đổi, xác định đang sửa instance, class hay tài nguyên dùng chung để dự đoán đúng phạm vi tác động và nơi cần lưu dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn cần làm được:

- Giải thích World khác Level ở trách nhiệm và ngữ cảnh hoạt động.
- Nhìn một vật trong Viewport và xác định Actor, các Component cùng asset mà chúng sử dụng.
- Phân biệt Blueprint Class, Actor instance và dữ liệu mặc định với thay đổi riêng từng instance.
- Dự đoán việc đổi transform, thay mesh, xóa Actor hoặc sửa asset sẽ tác động đến đâu.
- Tự kiểm chứng mô hình bằng một cảnh có nhiều instance dùng chung tài nguyên.

## 1. Bối cảnh và điều kiện bắt đầu

Một chiếc đèn trong màn chơi có thể đồng thời liên quan đến một Blueprint asset, một Actor instance, một Static Mesh Component và một Static Mesh asset. Các tên này không phải năm cách gọi của cùng một thứ. Nhầm chúng khiến ta sửa sai đối tượng, lưu thiếu dữ liệu hoặc tìm logic ở sai nơi.

Bài học thuộc nền tảng Unreal Engine, tập trung vào cách phân loại và nối đúng các khái niệm trước khi đi sâu vào Gameplay Framework, xây dựng màn chơi hay tối ưu. Ví dụ xuyên suốt là một phòng trưng bày nhỏ có ba đèn bàn. Người học có thể thực hiện hoàn toàn bằng Blueprint; phần C++ dùng để đối chiếu mô hình dữ liệu.

Chỉ cần biết mở dự án, dùng Viewport, chọn đối tượng và tìm tài nguyên trong Content Browser. Tên bảng hoặc vị trí nút có thể khác giữa phiên bản UE5 và bố cục Editor. Khi thao tác, hãy tìm đúng loại đối tượng thay vì dựa hoàn toàn vào một ảnh giao diện.

## 2. Bản đồ khái niệm: chứa, sở hữu, tham chiếu và kế thừa

Trước hết, dùng năm câu hỏi khác nhau:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ trong phòng trưng bày |
|---|---|---|
| World | Các Level và hoạt động của cảnh đang chạy thuộc ngữ cảnh thế giới nào? | World của phiên Play In Editor hiện tại |
| Level | Tập Actor nào tạo thành một phần nội dung màn chơi? | Map phòng trưng bày và các Actor đặt trong đó |
| Actor | Thực thể nào được đặt hoặc sinh ra trong thế giới? | Đèn bàn thứ nhất, thứ hai và thứ ba |
| Component | Thực thể đó được ghép từ khả năng hoặc bộ phận nào? | Component hiển thị chân đèn, bóng đèn và nguồn sáng |
| Asset | Nội dung nào được tạo, lưu và tái sử dụng? | Mesh thân đèn, Material kim loại, Blueprint đèn bàn |

World, Level, Actor và Component có quan hệ tổ chức trong cảnh; asset chủ yếu là góc nhìn về **nội dung được quản lý và tái sử dụng**. Không nên xếp asset thành một cấp con cố định dưới Component. Chẳng hạn Blueprint Class là asset mô tả một loại Actor, còn map cũng là nội dung có thể chọn mở trong Content Browser. [Assets and Content Packs](https://dev.epicgames.com/documentation/unreal-engine/assets-and-content-packs-in-unreal-engine?lang=en-US), [Working with Levels](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-levels-in-unreal-engine).

Sơ đồ sau biểu diễn một trường hợp đơn giản. Nhãn trên mũi tên quan trọng hơn vị trí của hộp:

```mermaid
flowchart TD
    W["World đang chơi"] -->|"có Level đã nạp"| L["Level phòng trưng bày"]
    L -->|"chứa instance"| A["Actor: Lamp_A"]
    L -->|"chứa instance"| B["Actor: Lamp_B"]
    A -->|"có component"| CA["StaticMeshComponent của A"]
    B -->|"có component"| CB["StaticMeshComponent của B"]
    CA -->|"tham chiếu"| M["Asset: SM_LampBody"]
    CB -->|"tham chiếu cùng tài nguyên"| M
    BP["Asset: BP_DeskLamp"] -.->|"class tạo instance"| A
    BP -.->|"class tạo instance"| B
    M -->|"cấu hình material"| MAT["Asset: M_LampMetal"]
```

Đọc sơ đồ bằng câu đầy đủ: “Lamp_A là Actor trong Level; StaticMeshComponent của Lamp_A sử dụng SM_LampBody”. Không đọc thành “SM_LampBody là Actor con của Lamp_A”.

Ngoài sơ đồ này còn có **quan hệ kế thừa kiểu**, chẳng hạn StaticMeshComponent là một loại PrimitiveComponent. Kế thừa, Actor chứa Component, SceneComponent gắn vào nhau và Component tham chiếu asset là những quan hệ khác nhau.

## 3. World: ngữ cảnh vận hành của cảnh

World, được biểu diễn chủ yếu bởi `UWorld` trong C++, quản lý ngữ cảnh thế giới, các Level của nó và những hoạt động như sinh Actor hoặc streaming nội dung. Hãy hình dung đây là “phiên bản thế giới đang được vận hành”, không chỉ là một thư mục chứa tài nguyên. [UWorld API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UWorld?application_version=5.5).

Trong ví dụ, cùng map phòng trưng bày có thể được mở để biên tập và được chạy thử bằng Play In Editor, viết tắt PIE. Không nên giả định mọi đối tượng đang thấy trong Editor đều thuộc cùng World với phiên chơi. Engine có các world context để làm việc với những World khác nhau; PIE cũng có ngữ cảnh riêng. [FWorldContext](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FWorldContext).

Hệ quả khi lập trình:

- Lấy World từ một đối tượng đang có ngữ cảnh phù hợp, ví dụ Actor đang hoạt động, thay vì tự chọn một “World toàn cục” theo suy đoán.
- Trong hàm khởi tạo hoặc với đối tượng chưa thuộc cảnh đang hoạt động, không mặc định `GetWorld()` luôn hợp lệ.
- Khi log kết quả khác dự kiến, cần kiểm tra bạn đang quan sát phiên Editor hay phiên PIE nào.

API của Actor mô tả `GetWorld()` có thể trả về null khi Actor chưa thực sự được sinh trong Level. Vì thế đoạn mã chẩn đoán ở phần sau dùng `BeginPlay` và vẫn xử lý tên đối tượng an toàn. [AActor API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5).

**Không đồng nhất World với toàn bộ dự án.** Dự án có thể chứa nhiều map và rất nhiều asset chưa được nạp hoặc chưa tham gia cảnh hiện tại. Có một asset trong Content Browser không có nghĩa nó đã trở thành Actor trong World.

## 4. Level: nội dung màn chơi, không phải “cấp độ nhân vật”

### 4.1 Level trong bài này nghĩa là gì?

Level là đơn vị nội dung cảnh chứa Actor được bố trí để tạo nên một khu vực chơi. Map thường được lưu dưới dạng `.umap`. Từ “level” trong ngữ cảnh này không nói về cấp nhân vật hay độ khó. [Unreal Engine Terminology](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-terminology).

Một phòng trưng bày đơn giản có thể đủ nhỏ để nằm trong một Level. Ta đặt sàn, camera, ba đèn và các Actor hỗ trợ vào đó. Khi kéo một Actor sang vị trí khác rồi lưu map, thay đổi bố trí là dữ liệu của cảnh, không phải bằng chứng bạn đã sửa hình học của mesh asset.

### 4.2 World không bị giới hạn ở một Level

Trong cách tổ chức level streaming truyền thống, một World có persistent Level và có thể phối hợp các streaming Level. Streaming cho phép nạp, dỡ nội dung và điều khiển khả năng hiển thị của từng phần thay vì nạp cả không gian lớn cùng lúc. [Level Streaming Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine).

Ví dụ mở rộng độc lập với bài thực hành:

```text
World của bảo tàng đang chạy
├── Persistent Level: tổ chức cảnh chính
├── Level sảnh: quầy hướng dẫn và đèn sảnh
└── Level triển lãm: các gian trưng bày và hiện vật
```

Hai Actor nhìn như đứng sát nhau trong Viewport vẫn có thể thuộc các Level khác nhau. Hãy kiểm tra thông tin Level thực tế, không suy ra từ vị trí không gian hoặc folder trong Outliner.

### 4.3 World Partition và One File Per Actor không xóa bỏ khái niệm Level

World Partition là hệ thống quản lý dữ liệu và streaming theo không gian. Nó tổ chức thế giới trên một persistent Level và chia nội dung thành các cell để hỗ trợ streaming. Không cần bật World Partition chỉ để hoàn thành cảnh nhỏ của bài này. [World Partition](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine).

One File Per Actor, viết tắt OFPA, cho phép lưu dữ liệu Actor instance trong các tệp ngoài khi biên tập. Điều này giúp giảm việc nhiều người cùng sửa một tệp Level. Vì vậy không nên kết luận “mọi dữ liệu Actor lúc nào cũng nằm vật lý trong đúng một file .umap”. OFPA thay đổi cách đóng gói dữ liệu biên tập, không biến Actor thành một Static Mesh asset hay xóa quan hệ của nó với Level. [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine).

Ở bài nền tảng, chỉ cần nhớ hai tầng: **tổ chức đối tượng trong cảnh** và **cách dữ liệu được lưu trên đĩa**. Chúng liên quan nhưng không đồng nhất.

## 5. Actor: thực thể có mặt trong thế giới

Actor là nền tảng cho các đối tượng có thể được đặt vào Level hoặc được sinh ra khi chơi. Camera, đèn, điểm bắt đầu người chơi và đối tượng tương tác đều có thể là Actor. Actor không bắt buộc phải là nhân vật và cũng không bắt buộc phải có hình ảnh hiển thị. `AActor` là lớp cơ sở trong C++. [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine).

Trong phòng trưng bày, ba đèn là ba Actor instance riêng:

```text
BP_DeskLamp               → Blueprint Class asset
Lamp_A : BP_DeskLamp      → instance ở bàn bên trái
Lamp_B : BP_DeskLamp      → instance ở bàn giữa
Lamp_C : BP_DeskLamp      → instance ở bàn bên phải
```

Ký hiệu `instance : class` chỉ nhằm giải thích; đây không phải cú pháp nhập vào Unreal Editor.

### 5.1 Class khác instance

Class mô tả cấu trúc, thuộc tính mặc định và hành vi của một loại đối tượng. Instance là một đối tượng cụ thể được tạo từ class đó. Unreal hỗ trợ class viết bằng C++ hoặc Blueprint. [Blueprint Class](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-class-assets-in-unreal-engine).

Một phép kiểm tra tư duy:

- Mở `BP_DeskLamp` trong Blueprint Editor: bạn đang sửa thiết kế của loại đèn.
- Chọn `Lamp_B` trong Level: bạn đang quan sát một đèn cụ thể.
- Di chuyển `Lamp_B`: đó không phải lệnh di chuyển mọi instance cùng class.
- Sửa một giá trị mặc định của class: các instance không có override liên quan có thể nhận giá trị mới; đừng giả định giá trị đã chỉnh riêng sẽ luôn bị ghi đè.

Trong thực hành, cần ghi rõ đang sửa **Class Defaults**, cấu hình Component trong Blueprint hay một thuộc tính trên **instance**. Cùng một tên thuộc tính xuất hiện ở nhiều nơi không có nghĩa phạm vi tác động giống nhau.

### 5.2 Transform và root

Khi nói “tọa độ của Actor”, Unreal sử dụng transform của Root Component nếu Actor có root phù hợp. Actor không tự lưu một transform độc lập tách khỏi root. Các SceneComponent khác có thể gắn theo cây và sử dụng transform tương đối với component cha. [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine).

Với đèn bàn:

```text
DeskLamp Actor
└── Root: SceneComponent
    ├── Body: StaticMeshComponent
    ├── Shade: StaticMeshComponent
    └── BulbLight: PointLightComponent
```

Di chuyển root giúp cả cụm đi theo. Di chuyển riêng Shade chỉ điều chỉnh bộ phận chụp đèn theo cây attachment. Nếu mesh bị lệch khỏi gốc, hãy xem transform tương đối của component trước khi kết luận Actor đặt sai tọa độ.

Folder trong World Outliner chủ yếu hỗ trợ tổ chức danh sách. Đặt hai Actor vào cùng folder không phải thao tác tạo một cây SceneComponent hay gắn vật lý chúng vào nhau.

## 6. Component: khả năng được ghép vào Actor

Đừng mặc định một Component luôn là “vật thể nhỏ nhìn thấy được”. Có Component thiên về hành vi, có Component có vị trí trong không gian, có Component cung cấp hình học hoặc va chạm. Có thể đối chiếu ba nhóm cơ bản qua [UActorComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent?application_version=5.5), [USceneComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5) và [UPrimitiveComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5).

| Nhóm | Có transform không? | Vai trò điển hình | Ví dụ |
|---|---|---|---|
| ActorComponent | Không có transform riêng của nhóm cơ sở | Tách khả năng hoặc dữ liệu hành vi | Component quản lý trạng thái bật/tắt do dự án tự xây dựng |
| SceneComponent | Có | Điểm gốc, vị trí gắn hoặc chức năng theo vị trí | Root của đèn, vị trí gắn nhãn |
| PrimitiveComponent | Có, kế thừa SceneComponent | Biểu diễn hình học cho hiển thị hoặc va chạm | StaticMeshComponent, BoxComponent |

Bảng phân biệt nhóm cơ sở; một subclass có thể bổ sung dữ liệu khác. PrimitiveComponent không đồng nghĩa “luôn nhìn thấy”: BoxComponent có thể chỉ tạo hình học va chạm. Component có hình học cũng không đồng nghĩa mọi cấu hình vật lý đều đã được bật. [UPrimitiveComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5).

### 6.1 Ownership khác attachment

Một Component thuộc Actor chứa nó; với SceneComponent, ta còn có thể nói nó gắn vào SceneComponent cha nào. Hai câu hỏi khác nhau:

1. **Component của Actor nào?** Trách nhiệm và quan hệ chứa.
2. **Component gắn theo node nào?** Quan hệ không gian và transform.

SceneComponent có thể gắn thành cây; chỉ SceneComponent và các lớp con mới có quan hệ attachment theo transform này. Gắn Actor này vào Actor khác cũng dựa trên việc gắn các SceneComponent liên quan, không biến hai Actor thành một instance. [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine).

Không nhầm “Actor chứa Component” với thuộc tính `Owner` giữa các Actor trong gameplay. Từ “owner” cần được đọc theo đúng kiểu đối tượng và API đang dùng.

### 6.2 Chọn Actor riêng hay Component?

Dùng một Actor đèn chứa nhiều Component khi các bộ phận cùng tạo nên một thực thể và có vòng đời liên kết. Cân nhắc Actor riêng nếu một vật cần được sinh, xóa, tương tác và quản lý độc lập.

Ví dụ thiết kế:

- Chụp đèn chỉ cần đi cùng đèn: một StaticMeshComponent thường đủ.
- Một vật trưng bày có thể được lấy ra khỏi bàn và mang đi: có thể hợp lý hơn khi làm một Actor độc lập.
- Khả năng thống kê số lần bật của nhiều loại đèn: có thể tách thành ActorComponent để tái sử dụng.

Đây là lựa chọn thiết kế của ví dụ, không phải quy tắc “mỗi bộ phận phải là Component” hay “mọi đồ vật phải có Actor riêng”.

## 7. Asset: nội dung dùng chung, không phải bản sao của mỗi Actor

Static Mesh, Material, Texture và Blueprint là những loại asset quen thuộc. Asset được tạo, nhập và quản lý trong Content Browser; nhiều loại lưu ở định dạng `.uasset`, trong khi map thường dùng `.umap`. Một đường dẫn asset kiểu `/Game/Showroom/Meshes/SM_LampBody` là đường dẫn nội dung Unreal, không phải trực tiếp một đường dẫn Windows. [Working with Assets](https://dev.epicgames.com/documentation/unreal-engine/working-with-assets-in-unreal-engine).

### 7.1 Cùng mesh asset nhưng khác component instance

Giả sử Lamp_A và Lamp_B đều dùng SM_LampBody:

| Đối tượng | Của riêng A/B hay dùng chung? | Ví dụ thay đổi |
|---|---|---|
| Actor Lamp_A, Lamp_B | Hai instance riêng | Vị trí mỗi đèn |
| Body component của từng Actor | Hai component instance riêng | Transform tương đối, tham chiếu mesh |
| SM_LampBody | Cùng một asset được hai nơi tham chiếu | Dữ liệu mesh được biên tập trong asset |
| Material asset tham chiếu | Có thể dùng chung | Dữ liệu material nền |

Từ đó có ba thao tác rất khác:

- **Dịch Lamp_B:** thay bố trí của một Actor.
- **Gán SM_LampBody_Variant cho Body của Lamp_B:** thay tham chiếu của một component instance.
- **Sửa dữ liệu SM_LampBody:** thay tài nguyên dùng chung; những nơi đang sử dụng nó cần được kiểm tra ảnh hưởng.

Một instance có thể override material trên component. Đổi override đó không tương đương mở Material asset nền rồi sửa nội dung của nó. Cũng không nên lấy ví dụ material để suy ra mọi asset đều có cơ chế override giống nhau.

### 7.2 Blueprint asset không phải Actor đang chạy

Tạo asset `BP_DeskLamp` chỉ tạo thiết kế. Để có đèn trong cảnh, bạn đặt hoặc spawn instance của Actor class đó. Tương tự, một Static Mesh asset không tự có “vị trí trong phòng” khi chỉ nằm trong Content Browser.

Kéo Static Mesh từ Content Browser vào Level là một thao tác Editor tạo Actor thích hợp có component tham chiếu mesh. Nó không làm cho chính asset mesh đổi kiểu thành Actor.

### 7.3 Xóa instance khác xóa tài nguyên

Xóa Lamp_B khỏi Level không phải xóa BP_DeskLamp hoặc SM_LampBody trong Content Browser. Ngược lại, xóa asset đang được tham chiếu có thể ảnh hưởng nhiều đối tượng hoặc màn chơi. Khi quản lý tài nguyên, kiểm tra references và sử dụng công cụ Editor thay vì tự xóa tệp rời khỏi ổ đĩa. [Working with Assets](https://dev.epicgames.com/documentation/unreal-engine/working-with-assets-in-unreal-engine).

## 8. Sản phẩm mẫu: ba đèn bàn, một thiết kế

### 8.1 Sản phẩm và dữ kiện

Tạo một cảnh học tập nhỏ tên `L_ShowroomBasics`, với ba Actor đèn: Lamp_A, Lamp_B, Lamp_C. Dùng khối hình đơn giản thay cho tài nguyên tải ngoài. Không cần Niagara, animation, mạng nhiều người chơi hoặc một bộ Gameplay Framework tùy biến cho bài này.

Mỗi đèn có:

- Một SceneComponent làm root.
- Một StaticMeshComponent tên Body.
- Một StaticMeshComponent tên Shade.
- Một PointLightComponent tên BulbLight.
- Body của ba đèn ban đầu dùng cùng một mesh asset.

Tên `SM_LampBody` là tên minh họa cho một Static Mesh asset bạn đã có. Nếu dự án chỉ có mesh Cube, dùng đúng Cube đang có và ghi lại đường dẫn thật. Không cần đổi tên hoặc sửa asset do engine cung cấp.

### 8.2 Bước 1: tạo và lưu cảnh

1. Tạo một Level nhỏ từ lựa chọn phù hợp trong phiên bản đang dùng; có thể dùng cảnh có sẵn ánh sáng.
2. Lưu map dưới tên L_ShowroomBasics trong nội dung dự án.
3. Thêm sàn và camera quan sát hoặc dùng một template có người chơi sẵn.
4. Ghi vào bảng kiểm chứng tên map và chế độ đang xem: Editor hay PIE.

Việc chọn cảnh nhỏ nhằm tập trung vào phân loại đối tượng, không nhằm chứng minh một cách tổ chức World Partition cụ thể.

### 8.3 Bước 2: tạo Blueprint Class của đèn

1. Tạo Blueprint Class kế thừa Actor, đặt tên BP_DeskLamp.
2. Trong cây Components, giữ hoặc tạo một SceneComponent gốc.
3. Thêm Body và Shade là hai StaticMeshComponent, gắn dưới root.
4. Gán các mesh đơn giản và chỉnh transform tương đối để phân biệt thân với chụp.
5. Thêm BulbLight, đặt gần phần chụp, dùng cường độ vừa đủ quan sát.
6. Compile và Save Blueprint.

Đến đây bạn có một Blueprint asset. Nếu chưa đặt instance vào Level, đừng ghi rằng phòng đã có ba đèn.

### 8.4 Bước 3: đặt ba instance và tạo khác biệt có kiểm soát

1. Kéo BP_DeskLamp vào Level ba lần.
2. Đặt nhãn Lamp_A, Lamp_B, Lamp_C để dễ quan sát; nhãn chỉ hỗ trợ nhận diện trong Editor.
3. Đặt ba Actor cách nhau.
4. Chọn Lamp_B và dịch chuyển riêng Actor này.
5. Chọn Lamp_C và thay mesh tham chiếu của Body bằng một mesh khác ở cấp instance.
6. Chưa sửa dữ liệu của mesh asset dùng chung.

Khi kiểm chứng, dùng cả Outliner, Details và Content Browser. Chỉ nhìn hình dáng trong Viewport không đủ xác định bạn đang chỉnh instance hay asset.

### 8.5 Bước 4: lập bảng bằng chứng

Điền bảng bằng dữ liệu bạn thực sự quan sát:

| Phép thử | Đích thao tác | Kết quả dự đoán | Bằng chứng cần ghi |
|---|---|---|---|
| Dịch Lamp_B | Actor instance | Bố trí B đổi, A và C không bị dịch theo nếu không có attachment giữa Actor | Ảnh hoặc giá trị transform trước/sau |
| Dịch Shade của Lamp_A ở cấp instance | SceneComponent instance | Chụp A đổi vị trí tương đối, root A giữ nguyên | Transform Actor và component |
| Đổi mesh của Body trên Lamp_C | Tham chiếu asset của component | C dùng mesh khác, mesh asset cũ không bị chỉnh hình học | Tên mesh ở Details |
| Xóa Lamp_B | Actor instance | B biến mất khỏi Level, Blueprint asset vẫn có thể tìm được | Outliner và Content Browser |
| Kéo BP_DeskLamp vào lần nữa | Tạo Actor instance | Có đèn mới theo cấu hình class hiện tại | Instance mới và cây Components |

Đây là **kết quả dự đoán**, không phải kết quả thử nghiệm đã chạy sẵn. Nếu thực tế khác, kiểm tra attachment, override, phạm vi lựa chọn và đối tượng đang mở trước khi sửa nhiều thứ cùng lúc.

### 8.6 Tiêu chí hoàn thành

- Tìm được map đã lưu trong Content Browser.
- Chỉ ra được Blueprint Class asset và ít nhất hai Actor instance độc lập.
- Chỉ ra Body component của từng Actor và mesh asset nó tham chiếu.
- Chứng minh ít nhất một thay đổi riêng instance không sửa tài nguyên mesh dùng chung.
- Sau khi lưu và mở lại cảnh, giải thích được dữ liệu nào đã lưu ở mức map/instance và dữ liệu nào thuộc Blueprint/asset.

Không cần sửa asset gốc để đáp ứng tiêu chí cuối. Bài này kiểm tra khả năng xác định phạm vi, không yêu cầu gây thay đổi hàng loạt lên tài nguyên chung.

### 8.7 Cấu hình bàn giao và phân tích thiết kế

Bộ sản phẩm hoàn chỉnh gồm map đã lưu, BP_DeskLamp đã Compile/Save và bảng bằng chứng ở mục 8.5. Không cần Event Graph cho một đèn trang trí không có hành vi tương tác. Để tái lập bố trí, có thể dùng cấu hình mẫu dưới đây; các giá trị là dữ kiện thiết kế của bài, không phải số đo hiệu năng.

| Phần cấu hình | Giá trị mẫu cần có |
|---|---|
| Root của BP_DeskLamp | SceneComponent; không gắn các Actor đèn vào nhau |
| Body | StaticMeshComponent con của root; mesh Cube đang có; relative location (0, 0, 30), scale (0.2, 0.2, 0.6) |
| Shade | StaticMeshComponent con của root; cùng mesh Cube; relative location (0, 0, 70), scale (0.6, 0.6, 0.1) |
| BulbLight | PointLightComponent con của root; relative location (0, 0, 65); chỉnh sáng để quan sát, không dùng độ sáng để xác nhận quan hệ object |
| Ba Actor trong map | Lamp_A ở (0, 0, 0), Lamp_B ở (300, 0, 0), Lamp_C ở (600, 0, 0); rotation (0, 0, 0), scale (1, 1, 1) |
| Phép thử riêng C | Chỉ Body của Lamp_C đổi sang mesh khác có sẵn, chẳng hạn Sphere; A/B vẫn tham chiếu Cube ban đầu |

Các vector location dùng hệ đơn vị mặc định của dự án; chọn sàn và góc nhìn không che khuất đèn. Body và Shade có relative rotation (0, 0, 0); không bật mô phỏng vật lý trong ví dụ này. Ghi đường dẫn mesh thật từ Content Browser vào bảng bằng chứng, không coi tên minh họa là asset đã được tạo sẵn. Sau phép thử xóa Lamp_B, đặt lại một instance và khôi phục vị trí B để bàn giao đủ ba đèn.

Ba quyết định thiết kế:

1. **Một Blueprint Class, ba Actor instance:** giữ cấu trúc đèn dùng chung nhưng cho phép bố trí từng đèn độc lập; không cần nhân ba thiết kế chỉ để có ba vị trí.
2. **Một root với các SceneComponent con:** thân, chụp và nguồn sáng có offset riêng nhưng cùng đi theo đèn khi đổi transform của root; không dùng folder để giả lập attachment. Cơ sở transform và attachment được mô tả trong [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine).
3. **Tham chiếu mesh dùng chung, override ở instance C:** tách thay hình của một đèn khỏi sửa hình học tài nguyên; giảm nguy cơ làm các đèn khác đổi theo. Dùng [Working with Assets](https://dev.epicgames.com/documentation/unreal-engine/working-with-assets-in-unreal-engine) để kiểm tra đường dẫn và references.

Nhánh biên: nếu Body của Lamp_C chưa gán mesh, Actor và component vẫn có thể tồn tại nhưng thân đèn không có hình để nhìn. Chọn C trong Outliner, chọn Body trong Details, gán lại một mesh hợp lệ rồi kiểm tra A/B; không xóa Blueprint hoặc sửa asset gốc để chữa một tham chiếu đang rỗng.

Tiêu chí nghiệm thu theo tình huống:

| Given | When | Then cần kiểm chứng |
|---|---|---|
| Ba Actor không attachment vào nhau | Dịch root của B thêm 100 theo X | Root B đổi; root A/C giữ nguyên; Body và Shade B giữ relative transform |
| A/B/C ban đầu cùng tham chiếu mesh ở Body | Đổi riêng trường Static Mesh của Body C | Chỉ tham chiếu của C đổi; A/B và dữ liệu mesh cũ không bị biên tập |
| Map và Blueprint đều đã lưu sau khi khôi phục đủ ba đèn | Đóng rồi mở lại map | Ba Actor còn đúng bố trí, C giữ override; Blueprint và các mesh vẫn tìm được trong Content Browser |

Đây là đặc tả đầu ra để người học thực hiện và ghi nhận, không phải biên bản đã chạy Unreal Editor. Nếu phép thử không đạt, dùng quy trình chẩn đoán ở mục 10 trước khi kết luận mô hình khái niệm sai.

## 9. Đối chiếu bằng C++: ghi nhận Actor, World, Level và mesh

Phần này là lựa chọn bổ sung cho dự án C++. Mẫu hướng đến UE5, dùng một Actor quan sát đơn giản trong game module có các dependency thông thường Core, CoreUObject và Engine. Đây là mã minh họa cần build và kiểm tra trong dự án thực tế; bài học không cung cấp kết quả biên dịch hay log đã chạy.

Tạo class Actor tên `SceneProbeActor` bằng công cụ tạo C++ class của dự án. Giữ API export macro mà công cụ sinh cho module nếu có. Phần khai báo dưới bỏ macro đó để không gắn với một tên dự án cụ thể.

### SceneProbeActor.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SceneProbeActor.generated.h"

class UStaticMeshComponent;

UCLASS()
class ASceneProbeActor : public AActor
{
    GENERATED_BODY()

public:
    ASceneProbeActor();

protected:
    virtual void BeginPlay() override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Probe")
    TObjectPtr<UStaticMeshComponent> Visual;
};
```

### SceneProbeActor.cpp

```cpp
#include "SceneProbeActor.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/Level.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"

ASceneProbeActor::ASceneProbeActor()
{
    PrimaryActorTick.bCanEverTick = false;

    Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
    SetRootComponent(Visual);
}

void ASceneProbeActor::BeginPlay()
{
    Super::BeginPlay();

    UE_LOG(
        LogTemp,
        Display,
        TEXT("Actor=%s | World=%s | Level=%s | MeshAsset=%s"),
        *GetName(),
        *GetNameSafe(GetWorld()),
        *GetNameSafe(GetLevel()),
        *GetNameSafe(Visual->GetStaticMesh())
    );
}
```

Cách dùng để kiểm chứng:

1. Build theo quy trình C++ của dự án và xử lý lỗi thật nếu phát sinh; không bỏ qua lỗi chỉ vì mã là ví dụ.
2. Đặt hai instance của SceneProbeActor vào map.
3. Ở Visual component, gán cùng một Static Mesh asset cho cả hai.
4. Chạy PIE và xem Output Log.
5. So sánh tên Actor, World, Level và MeshAsset của hai dòng.

Dự đoán: hai instance có tên đối tượng khác nhau; nếu cùng cảnh và cùng Level, các tên World/Level tương ứng giống nhau; tên mesh có thể giống nhau do tham chiếu cùng tài nguyên. Nếu chưa gán mesh, MeshAsset không có tên asset hợp lệ và Actor có thể không có hình hiển thị dù vẫn tồn tại.

Ví dụ dùng `GetName()`, không dùng nhãn do bạn đặt trong Outliner làm định danh dữ liệu lâu dài. Tên World/Level trong PIE cũng không phải cam kết về chuỗi tên cố định giữa mọi lần chạy.

Phân loại từng dòng quan trọng:

- `ASceneProbeActor`: Actor class.
- Hai đối tượng đặt vào Level: Actor instances.
- `Visual`: component instance của mỗi Actor.
- `Visual->GetStaticMesh()`: lấy tài nguyên mesh mà component đang sử dụng.
- `GetLevel()`: Level của Actor, không phải mesh asset.
- `GetWorld()`: World của Actor, không phải toàn bộ thư mục Content.

Cách tạo component trong constructor và sử dụng nó như bộ phận của Actor phù hợp với mô hình được trình bày trong tài liệu Epic. Mẫu không sinh component động khi đang chơi, nên không minh họa quy trình đăng ký component động. [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine), [AActor API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5).

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| “Đã import mesh nhưng không thấy vật trong phòng” | Asset chưa được dùng bởi Actor/component trong Level | Mất thời gian chỉnh ánh sáng dù chưa có đối tượng hiển thị | Tìm Actor trong Outliner; nếu chưa có, đặt một Actor phù hợp vào Level và gán mesh cho component |
| “Đổi một đèn mà cả ba cùng đổi thiết kế” | Sửa Blueprint Class hoặc asset chung thay vì instance | Thay đổi lan sang các nơi dùng cấu hình chung | Xác định thay đổi vừa làm ở cửa sổ nào; hoàn tác thay đổi ngoài ý muốn, rồi chọn riêng Actor và component cần override trong Level |
| “Actor đúng vị trí nhưng mesh nằm lệch” | Relative transform của component khác dự kiến | Chỉnh root để bù lệch làm cả cụm sai vị trí | So sánh transform root với Body/Visual; sửa relative transform của component sai, không bù bằng cách dịch mọi bộ phận |
| “BoxComponent không nhìn thấy lúc chơi, chắc bị xóa” | Nhầm hình học va chạm với hình ảnh hiển thị | Thêm mesh hoặc collision trùng khi component vẫn tồn tại | Kiểm tra BoxComponent trong cây Components và cấu hình collision; nếu cần hình nhìn thấy, thêm component hiển thị riêng |
| “Hai Actor cùng folder nên phải đi cùng nhau” | Nhầm folder Outliner với attachment | Dịch một Actor nhưng nhóm không đi theo như mong đợi | Kiểm tra parent của root/component; chỉ tạo attachment có chủ đích nếu cần quan hệ không gian, không đổi folder để chữa |
| “Mesh và StaticMeshComponent là cùng một object” | Nhầm tài nguyên với component instance | Sửa asset chung trong khi chỉ muốn đổi một vật | Chọn component trong Details và đổi trường Static Mesh; mở asset trong Content Browser chỉ khi thực sự muốn biên tập tài nguyên |
| “Map hiện tại là tất cả tài nguyên của game” | Nhầm World/Level với dự án | Xóa nhầm tài nguyên chưa xuất hiện trong cảnh hiện tại | Tìm asset trong Content Browser và xem references bằng công cụ Editor trước khi cân nhắc xóa; không suy ra không dùng chỉ từ Viewport |
| “Đã lưu Blueprint nên bố trí Level cũng chắc chắn lưu” | Nhầm dữ liệu class với dữ liệu cảnh | Mở lại map có thể mất thay đổi bố trí chưa lưu | Kiểm tra và lưu map cùng các asset đã đổi; mở lại để đối chiếu bố trí và override thay vì chỉ nhìn thông báo Compile |

Quy trình chẩn đoán ngắn:

1. Gọi đúng tên object và loại object đang kiểm tra.
2. Xác định đang xem Editor hay PIE.
3. Xác định instance, class defaults hay asset.
4. Kiểm tra quan hệ chứa, attachment và tham chiếu riêng từng loại.
5. Chỉ thay đổi một yếu tố, quan sát lại rồi mới kết luận.

Một vật không nhìn thấy không đủ chứng minh Actor không tồn tại. Component không có mesh, bị ẩn, đặt lệch, thiếu ánh sáng hoặc ngoài góc nhìn đều cần được phân biệt bằng bằng chứng.

## 11. Bài thực hành

### Bài 1: phân loại một cảnh

Một map có hai Actor đèn cùng class BP_DeskLamp. Mỗi Actor có một StaticMeshComponent dùng SM_LampBody và một PointLightComponent.

Hãy lập danh sách: map/Level, Actor instances, component instances và asset dùng chung. Cho biết số StaticMeshComponent là bao nhiêu. Không tự cộng thêm Actor của template vào dữ kiện.

### Bài 2: thay đổi đúng phạm vi

Yêu cầu mỹ thuật: chỉ đèn bên trái dùng một mesh khác, đèn bên phải giữ nguyên. Không tạo một class đèn mới.

Nêu đối tượng cần chọn, thuộc tính cần đổi và hai thứ cần kiểm tra để chắc rằng không sửa mesh asset gốc hoặc cấu hình class chung.

### Bài 3: diễn giải vòng đời

Trong PIE, bạn xóa một Actor bằng logic gameplay rồi dừng PIE và mở lại map đã lưu trước đó. Có thể kết luận Blueprint asset đã bị xóa không? Tách rõ việc Actor bị hủy trong phiên chơi, dữ liệu map đã lưu và asset trong Content Browser.

### Bài 4: đánh giá một sơ đồ sai

Một bạn vẽ:

```text
Content Browser
└── World
    └── Asset SM_LampBody
        └── Actor Lamp_A
```

Viết lại bằng các mũi tên có nhãn để phân biệt Level chứa Actor, Actor chứa Component và Component tham chiếu mesh asset. Giải thích vì sao Content Browser không phải World đang chơi.

### Bài 5: lựa chọn thiết kế

Một đèn trang trí có chụp đi cùng thân. Một hộp trưng bày bên cạnh có thể được người chơi lấy ra và mang đi.

Đề xuất cách tách Actor/Component cho hai trường hợp. Nêu lý do dựa trên tính độc lập của hành vi và vòng đời, không dựa vào số polygon hoặc kích thước vật.

## 12. Đáp án gợi ý bài thực hành

<details>
<summary>Gợi ý bài 1</summary>

Trong phạm vi dữ kiện có một map, hai Actor đèn, hai StaticMeshComponent và hai PointLightComponent. Nếu thiết kế còn root SceneComponent riêng thì root cần được thống kê bổ sung theo cấu trúc thật; đề không yêu cầu đoán. BP_DeskLamp là Blueprint Class asset, SM_LampBody là mesh asset dùng chung. Không có hai mesh asset chỉ vì có hai component tham chiếu cùng tài nguyên.

</details>

<details>
<summary>Gợi ý bài 2</summary>

Chọn Actor đèn trái trong Level, chọn StaticMeshComponent của instance đó và thay trường Static Mesh bằng asset khác. Kiểm tra đang ở Details của instance, không sửa component của Blueprint Class; đồng thời không mở và biên tập dữ liệu mesh asset gốc. Quan sát đèn phải giữ mesh cũ và lưu thay đổi của cảnh.

</details>

<details>
<summary>Gợi ý bài 3</summary>

Không thể kết luận asset bị xóa. Hủy Actor trong phiên chạy là thay đổi đối tượng runtime, khác thao tác xóa Blueprint asset trong Content Browser. Cần kiểm tra dữ liệu map đã lưu, cơ chế lưu trạng thái mà game tự xây dựng nếu có và những thay đổi thực sự được giữ lại. Không mặc định trạng thái gameplay tự được ghi ngược vào map.

</details>

<details>
<summary>Gợi ý bài 4</summary>

Sơ đồ hợp lý là World → có Level; Level → chứa Lamp_A; Lamp_A → có StaticMeshComponent; StaticMeshComponent → tham chiếu SM_LampBody. Content Browser là nơi quản lý nội dung dự án; nó có thể hiển thị cả map và mesh nhưng không vì vậy trở thành một World gameplay.

</details>

<details>
<summary>Gợi ý bài 5</summary>

Chụp đèn có thể là component của Actor đèn để cùng di chuyển và cùng vòng đời. Hộp có thể là Actor riêng nếu cần được lấy, thả và quản lý độc lập. Đây là một thiết kế hợp lý cho dữ kiện, không loại trừ giải pháp khác nếu giải thích rõ chi phí và trách nhiệm.

</details>

## 13. Câu hỏi tự kiểm tra

1. Một Static Mesh asset trong Content Browser đã đủ để có Actor trong Level chưa?
2. Hai Actor dùng cùng mesh có chia sẻ cùng một StaticMeshComponent instance không?
3. Muốn dịch cả cụm đèn, bạn thay transform ở root/Actor hay chỉ ở chụp?
4. ActorComponent cơ sở khác SceneComponent ở điểm nào?
5. Persistent Level có nghĩa là mọi Actor tự động sống mãi và được lưu trạng thái qua mọi lần chơi không?
6. Khi sửa một thứ rồi thấy nhiều nơi thay đổi, bạn kiểm tra asset chung, class defaults hay override của instance theo thứ tự nào?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra 1–6</summary>

1. **Chưa đủ.** Asset là nội dung được quản lý; cần một Actor trong Level với component dùng mesh để có đối tượng trong cảnh. Việc kéo asset vào cảnh là thao tác tạo đối tượng thích hợp, không biến asset thành instance.
2. **Không.** Mỗi Actor có component instance riêng; hai component có thể cùng tham chiếu một mesh asset. Bởi vậy đổi relative transform của một component không đồng nghĩa sửa component của Actor còn lại.
3. **Đổi transform của root/Actor.** Các SceneComponent con đi theo attachment; chỉ đổi chụp sẽ thay offset của chụp so với cha, không đưa cả đèn sang vị trí mới.
4. **SceneComponent bổ sung transform và attachment theo không gian.** ActorComponent cơ sở phù hợp khả năng trừu tượng không có transform riêng; SceneComponent không bắt buộc phải có hình học hiển thị. Xem phân loại trong [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine).
5. **Không.** “Persistent” mô tả vai trò Level trong tổ chức/streaming, không cung cấp cơ chế lưu trạng thái game qua các phiên hay bảo đảm Actor không bị hủy. Nếu game cần giữ trạng thái, dự án phải thiết kế cơ chế đó riêng.
6. **Không có một thứ tự cứng cho mọi lỗi.** Bắt đầu từ đối tượng/cửa sổ vừa chỉnh: nếu đang mở asset thì xét references; nếu sửa Blueprint thì xét defaults và override; nếu chọn instance thì xét thuộc tính instance và tài nguyên nó tham chiếu. Ghi phạm vi, thay một yếu tố và so sánh A/B để kết luận bằng bằng chứng thay vì đoán.

</details>

## 14. Checklist nghiệm thu

- [ ] Chỉ ra World đang quan sát là Editor hay phiên PIE nào, không trộn kết luận giữa các ngữ cảnh.
- [ ] Chỉ ra Level chứa từng Actor kiểm tra; không suy Level từ folder hay vị trí nhìn thấy.
- [ ] Tìm được BP_DeskLamp asset và ba Actor instance riêng trong map.
- [ ] Phân loại đúng root, Body, Shade, BulbLight và mesh asset mà component tham chiếu.
- [ ] Kiểm tra cây attachment; dịch root B làm các component B đi theo nhưng không kéo A/C.
- [ ] Đổi riêng mesh của Body C và chứng minh A/B giữ tham chiếu cũ, mesh asset gốc không bị sửa.
- [ ] Thử nhánh Body không có mesh và khôi phục tham chiếu hợp lệ mà không xóa Actor/Blueprint.
- [ ] Phân biệt xóa Actor instance với xóa asset; kiểm tra references trước mọi thay đổi tài nguyên chung.
- [ ] Lưu map và Blueprint/asset đã đổi, mở lại map để đối chiếu bố trí và override dự kiến.
- [ ] Hoàn thành năm bài thực hành và sáu câu tự kiểm tra trước khi mở đáp án; ghi rõ phép thử nào đã làm, không báo dự đoán thành kết quả đã chạy.

## 15. Tài liệu tham khảo

- [Unreal Engine Terminology](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-terminology): từ vựng cơ sở và phân biệt class, Actor, Level, World.
- [Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine): root transform, cấu trúc Actor và Component.
- [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine): ActorComponent, SceneComponent, PrimitiveComponent và attachment.
- [Working with Assets](https://dev.epicgames.com/documentation/unreal-engine/working-with-assets-in-unreal-engine): quản lý asset và đường dẫn nội dung.
- [Level Streaming Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine): persistent Level và các phần nội dung được streaming.
- [World Partition](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine), [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine): phân biệt tổ chức cảnh với lưu trữ dữ liệu biên tập.

Khi đọc API hoặc làm lại ví dụ, chọn đúng phiên bản engine của dự án. Bài học này cung cấp mô hình nền tảng và các phép kiểm chứng; không khẳng định đã mở Unreal Editor, biên dịch C++ hay chạy PIE thay cho người học.
