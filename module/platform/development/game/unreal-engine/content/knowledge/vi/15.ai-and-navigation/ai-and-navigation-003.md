# Điều chỉnh tác nhân, chi phí vùng và liên kết điều hướng đặc biệt

> **Trọng tâm:** NavMesh biểu diễn nơi có thể lập đường; Area Class mô tả vùng; Query Filter diễn giải chi phí; Navigation Link bổ sung kết nối. Tác nhân và chính sách khác nhau có thể dẫn tới đường khác nhau.
>
> **Nguyên tắc cốt lõi:** So đường phải biết đúng data, tác nhân và filter. Có đường chưa chứng minh đi được; tới đích chưa chứng minh chính sách chi phí đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách kích thước capsule, thông số tác nhân điều hướng và thiết lập sinh Navigation Data.
- Dùng Navigation Area và Query Filter để tạo hai cách ưu tiên lối đi trong cùng một bảo tàng ảo.
- Phân biệt tăng chi phí với loại bỏ một vùng khỏi truy vấn.
- Đặt một Simple Link có hai đầu, hướng và Area Class rõ ràng; không nhầm đường nối với hành vi nhảy hoặc dịch chuyển.
- Dựng một artifact Blueprint đầu-cuối có truy vấn xem trước, lệnh di chuyển cùng bộ lọc, ghi nhận kết quả và dọn vòng đời.
- Đánh giá kết quả bằng đầu vào, trạng thái path và chuyển động quan sát được, giữ NOT RUN khi chưa chạy Unreal.

## 1. Bối cảnh và phạm vi

Một hướng dẫn viên NPC trong bảo tàng ảo đi từ sảnh đầu tới bảng giới thiệu ở sảnh cuối. Giữa hai sảnh là một cụm trưng bày dài. Hai hành lang hai bên đều có sàn vật lý liên tục: phía bắc là lối tham quan, phía nam là lối yên tĩnh. Ta muốn thay đổi ưu tiên mà không dời đích hoặc sửa tốc độ NPC.

Trong biến thể thứ hai, một dải trang trí trên lối bắc cố ý không có polygon điều hướng. Sàn bên dưới vẫn bằng phẳng, không có hố, bậc hay chuyển động nguy hiểm. Một Simple Link nối hai mép điều hướng qua dải này. Nó giúp nghiên cứu quan hệ kết nối trong dữ liệu, không phải bài tạo động tác đặc biệt.

Sản phẩm là **GalleryRouteLab**: level tĩnh, ba Area Class, ba filter nền cùng filter đối chứng, một NPC/controller mới cho mỗi phiên. Không Behavior Tree, Crowd, mạng hay streaming; không truy đuổi, chiến đấu, theo dõi người hoặc điều khiển thiết bị thật.

Đây là đặc tả thực hành Blueprint để người học dựng trong Unreal Editor. Chưa có project được biên dịch hoặc level được chạy kèm bài; mọi kết quả thực nghiệm ban đầu là **NOT RUN**. Giá trị trong bảng là dữ kiện thiết kế, không phải mặc định Epic cam kết cho mọi project.

Cần biết Character, AIController, capsule collision, biến Blueprint, Branch, mảng, Event Dispatcher và cách hiển thị Navigation trong Editor. Bài không yêu cầu C++; mục cuối cung cấp tên API để tra cứu khi Blueprint khác theo phiên bản.

## 2. Bốn lớp quyết định một đường đi

### 2.1. Tác nhân hình học: “ai đang hỏi?”

Capsule là hình dùng cho chuyển động và va chạm của Character. Thông số Nav Agent mô tả tác nhân đối với hệ điều hướng. Dữ liệu NavMesh lại được xây dựng theo một cấu hình tác nhân. Ba thứ phải tương thích, nhưng không phải ba tên khác nhau của cùng một object.

Hãy xét một khe có bề ngang nhìn thấy 100 cm. Một capsule bán kính 34 cm có đường kính 68 cm; phép trừ hình học để lại 32 cm. Điều đó không đủ chứng nhận có polygon đi qua: quá trình rời rạc hóa, khoảng cách tới tường, chiều cao và cấu hình build còn tham gia. Ngược lại, một đường trên mesh được dựng cho tác nhân nhỏ không chứng minh một capsule lớn hơn sẽ lọt.

Vì vậy, thao tác tăng bán kính capsule tại runtime không tự tạo một Navigation Data mới phù hợp. Cũng không nên giảm Agent Radius trong Recast chỉ để một vùng tô xanh xuất hiện rồi coi va chạm đã được giải quyết.

Bài chọn một Supported Agent duy nhất, tên GalleryGuide. Khi thử kích thước khác, tạo revision riêng, rebuild và chạy lại từ đầu. Không đặt hai NPC kích thước khác vào cùng dữ liệu rồi suy rằng bộ lọc chi phí sẽ sửa được vấn đề hình học.

### 2.2. Vùng: “đoạn không gian có ý nghĩa gì?”

Navigation Area là nhãn và thuộc tính gắn vào phần dữ liệu điều hướng. Trong bài có lối tham quan, lối yên tĩnh và đoạn nối trang trí. Màu vẽ giúp đọc bố cục, không phải điều kiện cho gameplay.

Một Nav Modifier Volume tác động lên dữ liệu điều hướng trong phạm vi nó bao. Nó không thay collision của sàn bằng màu đỏ hay màu xanh. Đặt vùng chi phí cao lên một hành lang không làm một bức tường vật lý mọc lên.

### 2.3. Bộ lọc: “người hỏi ưu tiên như thế nào?”

Bộ lọc chứa các quy tắc áp dụng trong một truy vấn. Hai truy vấn trên cùng NavMesh có thể chọn hai hành lang khác nhau vì chúng đánh giá cùng Area theo hai bảng chi phí khác nhau.

Travel Cost là yếu tố tác động theo phần đường đi trong vùng. Entering Cost là khoản gắn với việc đi vào vùng. Không lấy tổng chiều dài đường render nhân với một hệ số duy nhất để tuyên bố đó là toàn bộ chi phí do engine tính.

Một mô hình tư duy đơn giản là:

```text
C_ước_lượng = tổng(độ_dài_trong_vùng_i × hệ_số_i)
           + tổng(khoản_vào_vùng_j)

Đây là mô hình giải thích xu hướng.
Không phải bản sao số học đầy đủ của Recast cho một path bất kỳ.
```

Trong bài để Entering Cost bằng 0, dùng các hệ số ít và rõ. Mục tiêu là nhận ra filter đã được truyền vào đúng lần truy vấn, không tối ưu một hàm đánh giá phức tạp.

Chi phí cao vẫn là một lựa chọn có thể được dùng nếu nó là lối phù hợp còn lại. Nếu một chính sách thực sự không cho phép một Area, dùng quy tắc Excluded trong filter và kiểm tra trường hợp không còn đường đầy đủ. Không diễn đạt cost=6 thành “cấm”.

### 2.4. Liên kết: “hai phần của đồ thị có nối nhau không?”

Navigation Link thêm quan hệ giữa hai đầu của dữ liệu điều hướng. Một mũi tên được thấy trong viewport chưa xác nhận hai endpoint đã gắn với polygon đúng tác nhân. Chỉ đổi màu Area không thể nối hai đảo dữ liệu đang tách rời.

Simple Link thích hợp cho liên kết tĩnh mà cơ chế di chuyển sẵn có có thể đi qua. Smart Link có cơ chế callback để ứng dụng thực hiện một đoạn chuyển tiếp riêng. Theo [ANavLinkProxy, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/Navigation/ANavLinkProxy?application_version=5.5), Simple và Smart là hai phần có thể cùng hiện diện; một proxy có thể có nhiều Simple Link nhưng tối đa một Smart Link.

Lab chỉ bật một Simple Link. Không để Smart Link đồng thời mở một đường thứ hai, vì lúc đó thay đổi Direction ở Point Links có thể không tạo ra kết quả người học đang dự đoán. Không dùng teleport để che việc cấu hình link chưa đúng.

## 3. Luồng thực hiện và loại bằng chứng

```mermaid
flowchart TD
    A[Chọn revision level và CaseId] --> B[Audit capsule và Nav Agent]
    B --> C[Build và kiểm Navigation Data]
    C --> D[Audit Area Filter Link]
    D --> E[Tạo Pawn cùng Controller mới]
    E --> F[Kiểm reference và vị trí nền]
    F --> G[Truy vấn path với Pawn context]
    G --> H{Path hợp lệ và đầy đủ?}
    H -->|Không| I[Ghi NO_FULL_PATH hoặc lỗi đầu vào]
    H -->|Có| J[Lưu các điểm xem trước]
    J --> K[Move To Location cùng Filter Class]
    K --> L{Yêu cầu được nhận?}
    L -->|Không| M[Ghi trạng thái trả ngay]
    L -->|Có| N[Chờ hoàn thành hoặc hết thời hạn]
    N --> O[Đọc vị trí và trạng thái kết thúc]
    O --> P[Đối chiếu chính sách và chuyển động]
    I --> Q[Bàn giao bằng chứng đúng revision]
    M --> Q
    P --> Q
```

Ba loại bằng chứng phải có nhãn riêng:

| Loại | Ví dụ | Điều chưa chứng minh |
|---|---|---|
| Cấu hình đã audit | Capsule 34/90, filter F_Exhibit, link Both Ways | Chưa chứng minh query đã dùng đúng chúng |
| Truy vấn tại thời điểm chuẩn bị | Path đầy đủ, chuỗi điểm ở lối bắc | Chưa chứng minh movement sẽ hoàn tất |
| Di chuyển thực tế | Callback Success, vị trí cuối, hành lang đã đi | Chưa tự chứng minh mọi Area/cost đúng |

Một bản ghi thiếu kết quả không được điền bằng số 0 hoặc đường dự đoán. Khi chưa triển khai hoặc chạy, giữ NOT RUN. Khi đã chạy nhưng bằng chứng không phân biệt được hai giả thuyết, ghi INCONCLUSIVE và nêu chính xác dữ kiện còn thiếu.

## 4. Sản phẩm mẫu: GalleryRouteLab

### 4.1. Danh mục asset và trách nhiệm

| Tên | Loại | Vai trò |
|---|---|---|
| L_GalleryRoute_Base | Level | Hai lối liên tục để so filter |
| L_GalleryRoute_Strip | Level | Cùng hình học, thêm dải NavArea_Null và Simple Link |
| L_GalleryRoute_OneWay | Level | Bản Strip với Direction Right to Left |
| L_GalleryRoute_NoLink | Level | Bản Strip không có proxy, đã rebuild |
| BP_GalleryGuide | Character | Capsule và CharacterMovement của một tác nhân |
| BP_GalleryRouteAI | AIController | Chuẩn bị query, nhận duy nhất một lệnh move |
| BP_GalleryRouteLab | Actor | Giữ dữ kiện ca, spawn một cặp và in report |
| BP_Area_Exhibit | NavArea | Nhãn lối bắc |
| BP_Area_Quiet | NavArea | Nhãn lối nam |
| BP_Area_DecorLink | NavArea | Nhãn riêng cho link |
| BP_Filter_Exhibit | NavigationQueryFilter | Ưu tiên lối bắc |
| BP_Filter_Quiet | NavigationQueryFilter | Ưu tiên lối nam |
| BP_Filter_NoQuiet | NavigationQueryFilter | Không dùng lối nam |
| TP_Start / TP_Goal | TargetPoint | Điểm chân ở hai sảnh, không di chuyển |

Mỗi phiên chỉ mở một level biến thể, một Lab, không NPC đặt sẵn hoặc lệnh move từ Level Blueprint/GameMode.

Thay geometry/link phải tăng RevisionLabel, build navigation và lưu; tên map không thay audit.

### 4.2. Hình học nền có thể dựng lại

Dùng world scale 1; 1 uu ứng với 1 cm trong fixture. Tất cả kích thước dưới đây là kích thước đầy đủ, không phải Box Extent. Mesh sàn và tường dùng collision đơn giản đã kiểm tra. Không cần model bên ngoài.

| Thành phần | Phạm vi hoặc tọa độ | Ý nghĩa |
|---|---|---|
| Sàn | X từ -300 tới 2700, Y từ -600 tới 600; mặt trên Z=0 | Cùng mặt phẳng cho cả phòng |
| Cụm giữa | X từ 400 tới 2000, Y từ -180 tới 180; cao 220 | Ngăn đi xuyên giữa hai sảnh |
| Biên bắc/nam | Mặt trong Y=500 và Y=-500; cao 220 | Giữ các hành lang hữu hạn |
| Biên tây/đông | Mặt trong X=-200 và X=2600 | Đóng phòng, không sát hai đích |
| TP_Start | (0,0,0) | Điểm chân đầu |
| TP_Goal | (2400,0,0) | Điểm chân cuối |
| Trục lối bắc | Y khoảng +340 | Không dùng làm đường ray ép NPC |
| Trục lối nam | Y khoảng -340 | Không dùng làm đường ray ép NPC |

Tường biên có thể dày 40 cm hướng ra ngoài phạm vi mặt trong. Đặt cụm giữa như một khối kín; các mép X=400 và X=2000 để lại hai sảnh nối bắc/nam. Không thêm vật trang trí có collision bên trong hành lang khi chưa ghi revision.

NavMeshBoundsVolume phải bao sàn và đủ khoảng Z. Xem đúng data của GalleryGuide sau build; đảo trên nóc tường không phải tuyến thử, endpoint phải thuộc mặt sàn.

Công tắc Can Ever Affect Navigation của sàn/tường cần phù hợp để dữ liệu thấy chướng ngại. Mesh trang trí của Guide không nên trở thành chướng ngại làm chính nó sửa lối đi. Capsule vẫn collision với thế giới để CharacterMovement làm việc.

### 4.3. Một tác nhân được khai báo rõ

Trong BP_GalleryGuide:

| Thuộc tính | Giá trị thiết kế |
|---|---|
| Capsule Radius | 34 cm |
| Capsule Half Height | 90 cm, tổng chiều cao 180 cm |
| Actor Scale | (1,1,1) |
| Max Walk Speed | 160 cm/s |
| Movement Mode nền | Walking |
| Auto Possess Player | Disabled |
| Auto Possess AI | Disabled; Lab tạo controller rồi Possess |
| Behavior Tree và tác vụ move khác | Không có |
| Tick thay transform | Không có |

Đặt Nav Agent Radius=34, Nav Agent Height=180 trong CharacterMovement. Nếu dùng Update Nav Agent with Owner's Collision, phải biết nó có thể ghi đè giá trị khai báo từ collision. Để ít biến hơn, bài tắt cập nhật tự động đó và audit hai số cùng capsule. Không tắt collision để “chữa” đoạn bị kẹt.

Trong Supported Agents của Navigation System, chỉ dùng GalleryGuide với radius/height tương ứng. Kiểm Navigation Data được tạo cho cấu hình này, không chỉ đổi tên một Recast Actor cũ. Các thông số voxel, slope và step giữ cùng revision giữa các ca; ghi số thực đang dùng trong hồ sơ thay vì giả định chúng là mặc định của mọi bản engine.

### 4.4. Area và bảng filter

Tạo ba Blueprint con NavArea. Đặt Default Cost=1, Fixed Area Entering Cost=0; chọn màu đọc được và khác nhau cho ba asset. Không dùng màu làm ID trong logic.

Tạo Nav Modifier Volume bắc bao X=400..2000, Y=180..500 và cắt qua mặt sàn; Area Class=BP_Area_Exhibit. Volume nam tương tự Y=-500..-180, Area Class=BP_Area_Quiet. Hai sảnh giữ vùng nền. Tránh volume cùng lớp chồng lấn không chủ ý ở cửa sảnh.

Trong từng NavigationQueryFilter, thêm một override cho mỗi Area Class ở bảng sau. Bật cờ override travel cost khi có số; giá trị Entering Cost vẫn 0. Với hàng Excluded, bật cờ loại vùng; không thay bằng số cực lớn.

| Filter | Exhibit | Quiet | DecorLink |
|---|---:|---:|---:|
| BP_Filter_Exhibit | 1 | 6 | 1 |
| BP_Filter_Quiet | 6 | 1 | 6 |
| BP_Filter_NoQuiet | 1 | Excluded | 1 |

Vùng nền mặc định giữ cost=1. Không để một override NavArea_Default vô tình đè chính sách này. Không cho cost âm hoặc 0 trong fixture; các hệ số đều dương và dễ giải thích.

Chênh lệch cost 1/6 tạo ưu tiên rõ hơn sai khác nhỏ ở góc; không dùng tổng cost tính tay hoặc số waypoint cố định làm oracle.

### 4.5. Dải trang trí và Simple Link

Trong bản Strip, thêm một Nav Modifier Volume dùng NavArea_Null ở X=1160..1240, Y=180..500, cắt qua mặt sàn lối bắc. Mục tiêu là cắt toàn bộ bề ngang dữ liệu ở hành lang đó. Sàn collision không thay đổi, hình trang trí không có collision, không hạ sàn hay tạo hố.

Vì volume Null chồng lên vùng Exhibit, phải kiểm kết quả build: dải thực sự không còn polygon đi bộ và không còn đường lách quanh mép tường hoặc mép volume. Nếu chưa đạt, sửa phạm vi và ghi revision trước khi thử link. Không suy ưu tiên modifier từ thứ tự đặt Actor.

Đặt một NavLinkProxy tại (1200,340,0), rotation 0 và scale 1. Chỉ giữ PointLinks[0]:

```text
Proxy world transform:
    Location=(1200,340,0), Rotation=(0,0,0), Scale=(1,1,1)

PointLinks[0], tọa độ local của proxy:
    Left=(-120,0,0)
    Right=(120,0,0)
    Direction=Both Ways
    Area Class=BP_Area_DecorLink
    Supported Agents=GalleryGuide được bật

Suy ra endpoint world:
    Left=(1080,340,0)
    Right=(1320,340,0)

Smart Link Is Relevant=false
Không có PointLink thứ hai hoặc link tự sinh qua cùng dải.
```

Hai endpoint phải nằm đủ sâu trên polygon hai phía sau erosion, không nằm ngay mép dải Null. Bật debug links và kiểm đường nối thuộc đúng data. Không giữ tọa độ local rồi lại cộng vị trí proxy hai lần.

Bản OneWay chỉ đổi Direction thành Right to Left, build lại và lưu revision khác. Với Start bên trái, link không cung cấp cạnh đi trái sang phải. Lối nam vẫn tồn tại trừ khi filter loại nó. Bản NoLink xóa proxy trong Editor rồi build lại; chỉ ẩn Actor trong game không được coi là đã xóa quan hệ điều hướng.

### 4.6. Vì sao chọn thiết kế này?

- **Đối xứng hình học, khác filter:** giảm khả năng hiểu nhầm tuyến thay đổi chỉ vì đích hoặc một hành lang bị sửa. Đổi lại phải audit vùng hai bên thật sự cùng phạm vi.
- **Một tác nhân, một request, một phiên:** giữ ngữ cảnh và callback dễ theo dõi. Đổi lại tốn thao tác restart; bài chưa tối ưu pooling hoặc nhiều khách tham quan.
- **Dải Null nhưng sàn phẳng:** kiểm một cạnh đồ thị mà không phải cài custom locomotion. Đổi lại không đại diện mọi link lên cao hoặc chuyển động hoạt họa.
- **Filter truyền tường minh hai lần:** query xem trước và move không phụ thuộc một mặc định khó thấy. Đổi lại phải giữ một biến SelectedFilter duy nhất.
- **Đích cố định, không tự thử đích khác:** thất bại còn nguyên ý nghĩa. Nếu tự chuyển sang bảng giới thiệu khác thì câu hỏi ban đầu đã bị thay đổi.

Đầu ra bàn giao gồm level revision đã build, asset cấu hình, ba Blueprint logic ở phần sau và một hồ sơ mỗi ca. Nhánh lỗi phải cho biết dừng ở cấu hình, query, submit hay movement; không chỉ in “AI không đi”.

### 4.7. Cổng bàn giao của sản phẩm đầu-cuối

Các recipe ở mục 5–7 triển khai cùng một GalleryRouteLab, không phải snippet để ghép tùy ý vào các cảnh khác nhau. Đầu vào cần bàn giao là revision hình học/data đã audit, đúng CaseId, cặp endpoint raw, cấu hình agent và một FilterClass được chốt trước phiên. Đầu ra gồm asset/graph đúng revision và hồ sơ cho từng ca ở mục 9; đường preview chỉ là một phần hồ sơ, không thay kết quả movement.

| Cổng | Bằng chứng cần đối chiếu | Khi thiếu hoặc không khớp |
|---|---|---|
| Chuẩn bị nguồn | Map/revision, capsule, agent/data, Area và link đúng bảng; ca thuận/đảo có endpoint rõ | Dừng trước so chi phí, sửa nguồn rồi build và tạo revision mới |
| Tạo phiên | Một Pawn/controller do Lab sở hữu, hai chiều Possess khớp và Configure được nhận | Giữ lỗi spawn/possession/config, dọn đúng cặp; không thử lấy NPC khác thay vào |
| Tạo preview | Projection trong giới hạn, đúng context/filter, path valid và không partial trước khi submit | Lưu nhánh query cùng reason; không dùng vị trí hoặc cost từ lần trước |
| Gửi yêu cầu | Move dùng cùng SelectedFilter và các pin đã khai báo; lưu request result riêng | Request bị từ chối không trở thành một lượt movement đã hoàn tất |
| Quan sát kết thúc | Completion, Foot cuối, thời gian và crossing samples cùng SessionLabel | Giữ phần thiếu là NOT OBSERVED hoặc lỗi lấy mẫu; không suy actual lane từ preview |
| Đóng và chuyển giao | Một terminal report, timer/handler được dọn, Expected tách Observed | Giữ hồ sơ sai khác; hàng chưa chạy là NOT RUN, không lấy ca khác bù vào |

**Ngoại lệ cần đọc đúng:** C05 không có full path theo chính sách đã chọn. Nếu setup được audit và cổng từ chối thực sự xảy ra, đó là bằng chứng cho nhánh không submit; không phải bằng chứng NPC đã đi một tuyến khác. C06 chỉ là đối chứng khi khôi phục Both Ways trong đúng biến thể có các dữ kiện còn lại tương đương. Nếu đối chứng cũng thất bại, chưa cô lập được hướng link và chưa đủ lý do đổi filter hoặc nới ngưỡng.

Người nhận cần lần theo được một CaseId từ DecodeCase tới report, rồi chỉ ra từng kết luận dựa vào cấu hình, query hay movement. Việc đọc graph xác nhận cách nối theo đặc tả; chỉ log/quan sát của lần chạy thật mới hỗ trợ các cổng runtime. Bài không kèm bằng chứng chạy và không dùng các bảng kỳ vọng để thay thế bằng chứng ấy.

## 5. Dữ liệu Blueprint và hợp đồng vòng đời

### 5.1. Dữ liệu ca trong BP_GalleryRouteLab

Tạo Enum EGalleryRouteCase cho các ca ở mục 9. Tạo Struct FGalleryRouteCaseData có CaseId, RevisionLabel, FilterClass, bReverse, bExpectFullPath và ExpectedLane. FilterClass là Class Reference tới NavigationQueryFilter, không phải Object Reference của một asset không liên quan.

Lab có các reference Instance Editable: TP_Start, TP_Goal, NavDataRef và hai Class Reference GuideClass/ControllerClass. NavDataRef là đúng Recast Navigation Data của GalleryGuide trong level này, chọn trong Editor. Chỉ một data được dùng; đừng để một reference được lấy ngẫu nhiên bằng Get Actor of Class khi có nhiều Supported Agents.

Các trường audit là dữ liệu người dựng xác nhận sau kiểm Editor: bGeometryAudited, bNavBuiltAudited, bAreasAudited, bLinkAudited và RevisionLabel. Chúng không tự kiểm hình học. Bài yêu cầu kèm bảng audit, không cho phép bật tất cả thành true rồi nói engine đã chứng nhận fixture.

Dùng một Function DecodeCase trả bKnown cùng struct; Switch on Enum gán từng field, không dùng giá trị lọt xuống từ một lần chọn trước. Ca không thuộc danh sách trả CASE_UNKNOWN trước spawn. Khi đã bắt đầu phiên, CaseId không đổi.

Lab giữ:

| Biến | Kiểu / giá trị đầu | Ý nghĩa |
|---|---|---|
| SpawnedGuide | BP_GalleryGuide Reference / None | Pawn duy nhất |
| SpawnedController | BP_GalleryRouteAI Reference / None | Controller duy nhất |
| bStarted | bool / false | Không phát ca thứ hai trong cùng phiên |
| bClosing | bool / false | Chặn callback khi teardown |
| ReadyTimer | TimerHandle | Chờ Possess, có thời hạn |
| ReadyStartedAt | float | Mốc game time |
| PendingCase | FGalleryRouteCaseData | Snapshot đầu vào |
| SessionLabel | String khai báo trước Play | Ví dụ S01, không tái dùng trong hồ sơ |

Một phiên chỉ thử một ca. Dừng Play, chọn ca/revision, build nếu cần rồi Play lại; không đổi filter giữa lượt.

### 5.2. Trạng thái controller

Tạo Enum EGalleryRouteState: Unconfigured, Prepared, Querying, Submitting, Running, Finished, Closing. Mỗi controller chỉ nhận Configure một lần và Submit một lần. Không quay từ Finished về Prepared.

Controller có các biến:

```text
State=Unconfigured
GuideRef=None
LabRef=None
NavDataRef=None
CaseData
SelectedFilter=None
RawStart=(0,0,0)
RawGoal=(0,0,0)
ProjectedStart=(0,0,0)
ProjectedGoal=(0,0,0)
PreviewPoints=[]; PreviewCost=0; PreviewLength=0
bHasPreview=false
bHasSubmitted=false
bCompletionBuffered=false
BufferedResult
bReportSent=false
bClosing=false
StartTime=0; Deadline=60.0
SampleTimer; PreviousFoot; PreviousSampleTime
ActualCrossingYs=[]
Report dispatcher OnRouteReport
```

PreviewCost=0 chưa phải số đo hợp lệ khi bHasPreview=false. Log phải in NOT CAPTURED thay vì đưa số 0 vào cột cost. Bản ghi kết quả giữ tên enum và reason, không chỉ bool thành công.

Một completion có thể tới trong lúc node submit đang thực thi. Vì vậy State=Submitting được đặt trước lời gọi; handler lưu một completion nếu cần, phần sau return mới xử lý. Không giả định callback luôn xảy ra sau khi Blueprint đã gán State=Running.

Một controller mới chỉ nhận một request, không nguồn move khác. RequestID từ delegate có thể ghi để điều tra; mở rộng nhiều request phải thiết kế ID/cancel riêng.

### 5.3. Function GetFootPosition

Trên GuideRef, đọc Get Actor Location và Get Scaled Capsule Half Height. Với capsule thẳng đứng và scale 1 của fixture:

```text
Foot = ActorLocation - Vector(0,0,ScaledCapsuleHalfHeight)
```

Function này cũng dùng ở cuối lượt và khi lấy mẫu, để phép so đầu/cuối cùng một quy ước. Hình vẽ path có thể nâng Z lên một ít cho dễ nhìn nhưng số dùng tính khoảng cách không cộng độ nâng hiển thị.

## 6. Dựng graph đầu-cuối

Các block dưới đây là recipe node Blueprint: mỗi tên function riêng là phần người học tạo, không phải node engine được giả định có sẵn. Chúng chỉ rõ thứ tự, guard và đầu ra; không phải mã C++ hoặc bằng chứng compile.

### 6.1. Lab BeginPlay và tạo đúng một cặp

Dựng event BeginPlay của Lab theo thứ tự:

```text
BeginPlay:
  nếu bStarted hoặc bClosing: return
  DecodeCase(CaseId) -> bKnown, PendingCase
  nếu !bKnown: Print REJECT CASE_UNKNOWN; return
  nếu reference thiếu hoặc audit thiếu hoặc RevisionLabel rỗng:
      Print REJECT CONFIG_INCOMPLETE; return
  xác nhận TP_Start và TP_Goal khác nhau
  bStarted=true
  nếu bReverse=false:
      RawStart=TP_Start.Location; RawGoal=TP_Goal.Location
  nếu bReverse=true:
      RawStart=TP_Goal.Location; RawGoal=TP_Start.Location

  SpawnActor BP_GalleryGuide tại RawStart+(0,0,90), rotation 0
      Collision Handling=Don't Spawn If Colliding
  nếu Spawn thất bại: Print REJECT SPAWN_BLOCKED; return
  lưu SpawnedGuide

  SpawnActor BP_GalleryRouteAI
  nếu thất bại:
      Destroy SpawnedGuide; Print REJECT CONTROLLER_SPAWN_FAILED; return
  lưu SpawnedController
  Bind Event to OnRouteReport trên controller, đúng một lần
  SpawnedController.Possess(SpawnedGuide)

  ReadyStartedAt=GetGameTimeInSeconds
  SetTimerByEvent PollReady, 0.05s, Looping=true
```

Không bật Auto Possess AI trên Guide trong khi vẫn spawn controller thủ công. Nếu có controller ngoài dự kiến, dừng và sửa setup; không lấy controller đầu tiên tìm được làm của lab.

PollReady kiểm bClosing trước. Nếu đã hơn 2 giây mà cặp Possess chưa khớp, clear timer, báo POSSESSION_TIMEOUT, CleanupOwnedPair và kết thúc phiên. Nếu GetPawn trên SpawnedController đúng SpawnedGuide và GetController trên Guide đúng controller, clear ReadyTimer, gọi Configure; chỉ khi bConfigured=true mới StartCase, nếu không thì CleanupOwnedPair. Hai kiểm tra cùng cần có.

Hai giây là hạn chờ do fixture chọn, không phải thời gian chuẩn cho mọi project. Timeout nói lab chưa chuẩn bị xong trong hợp đồng của nó, không chứng minh engine không hỗ trợ AIController.

### 6.2. Configure kiểm đầu vào

Configure trả bConfigured=false ở mọi nhánh lỗi, true sau khi vào Prepared. Nó chỉ chạy khi State=Unconfigured, controller đang sở hữu đúng Guide và các reference hợp lệ. Lưu bản sao dữ liệu ca, FilterClass, NavDataRef và các vị trí. Kiểm capsule radius/half height bằng các getter, ActorScale gần (1,1,1) với tolerance 0.001.

Các số của Nav Agent và NavData còn phải đối chiếu bằng audit Editor, vì không nên bịa node Blueprint “Get tất cả config Recast” nếu phiên bản đang dùng không có. Report ghi rõ PhysCapsuleReadback và NavConfigAudit là hai nguồn khác nhau.

Gắn handler tự nhận ReceiveMoveCompleted một lần trên controller. Delegate này được khai báo BlueprintAssignable trong [AAIController, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/AAIController?application_version=5.5). Đặt State=Prepared sau khi mọi guard qua. Configure thất bại phát một report CONFIG_REJECTED; nó không gọi MoveToLocation.

### 6.3. StartCase: chiếu điểm có giới hạn và truy vấn xem trước

Chỉ Prepared mới nhận StartCase. Từ trạng thái khác, in REQUEST_REJECTED với reason STATE_NOT_PREPARED; không xóa report cũ và không tạo request thứ hai.

Đọc FootStart thực từ GuideRef. Nó phải cách RawStart trong XY không quá 5 cm và Z không quá 5 cm ở nền. Nếu spawn bị điều chỉnh hoặc nằm trên vật khác, báo START_MISMATCH, không tự thay RawStart cho phù hợp.

Dùng Project Point to Navigation cho hai điểm chân. Truyền NavDataRef tường minh, SelectedFilter và Query Extent=(60,60,100). Lưu bool cùng vị trí kết quả. Extent là phạm vi tìm kiếm quanh điểm chứ không phải kích thước capsule.

Chỉ chấp nhận khi hai bool thành công, sai lệch XY từ raw tới projected không quá 10 cm và sai lệch Z không quá 10 cm. Nếu chưa có giá trị thì không đọc nó như projected=(0,0,0). Điểm lỗi không được “chữa” bằng extent 5000 vì có thể chiếu qua tường sang vùng khác.

Sau đó thực hiện đúng một query:

```text
State=Querying
PreviewPath = Find Path to Location Synchronously
    Path Start=ProjectedStart
    Path End=ProjectedGoal
    Pathfinding Context=GuideRef
    Filter Class=SelectedFilter

nếu UObject IsValid(PreviewPath)=false:
    Finish QUERY_NO_OBJECT; không move; return

nếu PreviewPath.IsValid()=false:
    Finish QUERY_INVALID; không move; return

nếu PreviewPath.IsPartial()=true:
    lưu trạng thái partial và các điểm có sẵn để điều tra
    Finish NO_FULL_PATH; không move; return

Copy PreviewPath.PathPoints vào PreviewPoints
nếu số điểm <2 hoặc có vector không hữu hạn:
    Finish QUERY_POINTS_INVALID; không move; return

PreviewLength=PreviewPath.GetPathLength()
PreviewCost=PreviewPath.GetPathCost()
nếu length/cost không hữu hạn hoặc <0:
    Finish QUERY_METRIC_INVALID; không move; return

bHasPreview=true
lưu snapshot points/length/cost và nhãn context/filter/revision
vẽ preview có lifetime hữu hạn nếu muốn
SubmitMove()
```

UObject IsValid và phương thức IsValid của NavigationPath là hai lớp kiểm khác nhau. Có wrapper UObject không chứng minh underlying path hợp lệ; path hợp lệ cũng có thể partial.

Tra [NavigationPath, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/NavigationSystem/UNavigationPath?application_version=5.5) cho validity, partial và metric. Query dùng GuideRef để giữ ngữ cảnh tác nhân.

Query đồng bộ là lựa chọn cho một lab nhỏ, không phải lời khuyên gọi tìm đường mỗi Tick cho hàng trăm NPC. Bài không đo thời gian CPU và không cam kết ngân sách của query.

### 6.4. SubmitMove dùng cùng filter, không dùng nhầm node

Trên BP_GalleryRouteAI, gọi node **Move To Location** của AIController, không thay bằng node async **AI MoveTo** thiếu pin Filter Class tương đương trong workflow này. Mở Advanced pins để thấy đầy đủ cấu hình.

```text
SubmitMove:
  yêu cầu State=Querying, bHasPreview=true, bHasSubmitted=false
  bHasSubmitted=true
  State=Submitting
  bCompletionBuffered=false
  StartTime=GetGameTimeInSeconds

  RequestResult = Move To Location
      Target=self
      Dest=ProjectedGoal
      Acceptance Radius=20
      Stop On Overlap=false
      Use Pathfinding=true
      Project Destination To Navigation=false
      Can Strafe=false
      Filter Class=SelectedFilter
      Allow Partial Path=false

  lưu RequestResult

  nếu RequestResult=Failed:
      Finish MOVE_REQUEST_FAILED
  nếu RequestResult=AlreadyAtGoal:
      Finish ALREADY_AT_GOAL, kiểm riêng vị trí cuối
  nếu RequestResult=RequestSuccessful:
      State=Running
      PreviousFoot=GetFootPosition()
      PreviousSampleTime=GetGameTimeInSeconds
      SetTimerByEvent SampleMovement, 0.10s, Looping=true
      nếu bCompletionBuffered: ConsumeCompletion(BufferedResult)
```

Hai enum request result và completion result không cùng ý nghĩa. RequestSuccessful chỉ nói request được tiếp nhận, không nói đã đến đích. AlreadyAtGoal cũng không chứng minh NPC đã đi qua hành lang dự kiến.

Ở đây đích đã được chiếu và kiểm trước nên tắt việc project ngầm lần nữa. Stop On Overlap=false tránh cộng radius vào ngưỡng đích mà người học không ghi nhận. Allow Partial Path=false giữ yêu cầu “tới bảng giới thiệu”, không âm thầm đổi thành “đi gần nhất có thể”.

[MoveToLocation, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/AAIController/MoveToLocation?application_version=5.5) xác định các pin trên. Controller suy tác nhân từ Pawn đang sở hữu, nên Configure phải kiểm cặp này.

Preview và move là hai lần lập đường riêng. Cùng filter và scene tĩnh giúp chúng có cùng hợp đồng, nhưng bài không cam kết chúng chia sẻ một path object hoặc mọi waypoint phải trùng từng bit. Đừng dùng ảnh preview làm ảnh “đường movement thực đã dùng”.

### 6.5. ReceiveMoveCompleted và kết thúc đúng một lần

Handler nhận Result cùng RequestID theo delegate của bản engine. Trong fixture chỉ một controller mới, một request, không nguồn move khác. Nếu State=Submitting, lưu Result vào BufferedResult và đặt bCompletionBuffered=true; chưa chốt report vì node chưa trả RequestResult.

Nếu State=Running, ConsumeCompletion ngay. State khác thì ghi EVENT_IGNORED để điều tra, không hồi sinh một lượt đã Finished. Không dùng event tới muộn để đổi TIMEOUT thành Success.

ConsumeCompletion đọc Foot cuối một lần, lưu completion enum, elapsed game time và khoảng cách XY/Z đến ProjectedGoal. Chỉ đánh “đã đến vùng đích theo fixture” khi Result=Success, XY<=30 cm và |Z|<=15 cm. Ngưỡng 30 có khoảng trống cho cấu hình acceptance của bài; nó không dùng để thay đổi ngược request Acceptance Radius=20.

Nếu Success nhưng vị trí không khớp, giữ MOVEMENT_EVIDENCE_MISMATCH. Nếu Blocked, Aborted, OffPath hoặc kết quả khác, lưu enum thực và không suy nguyên nhân từ một mình nó. Gọi Finish để tạo FGalleryRouteReport từ snapshot, clear timer rồi phát OnRouteReport đúng một lần; Lab định dạng và in report.

Function Finish luôn kiểm bReportSent. Nó đặt bReportSent=true và State=Finished trước khi gọi Stop Movement ở những nhánh cần hủy. Callback do hủy vì thế không thể tạo report thứ hai. Với completion bình thường, không phát thêm request và không teleport tới đích để làm đẹp kết quả.

## 7. Lấy mẫu, report và dọn vòng đời

### 7.1. SampleMovement có giới hạn

Timer không đảm bảo gọi đúng mỗi 0.10 giây ngoài thực tế. Mỗi lần gọi đọc game time, không tăng elapsed bằng hằng 0.10. Không dùng số lượng samples nhân khoảng timer để đo thời gian hoàn tất.

```text
SampleMovement:
  nếu bClosing hoặc State!=Running: return
  nếu GuideRef không hợp lệ:
      Finish PAWN_LOST; return
  Now=GetGameTimeInSeconds
  nếu Now-StartTime >60:
      lưu sample cuối nếu hợp lệ
      Finish TIMEOUT; return

  Foot=GetFootPosition()
  Dt=Now-PreviousSampleTime
  nếu Dt<=0 hoặc Dt>0.50:
      Finish SAMPLE_INTERVAL_INVALID; return
  nếu Foot không hữu hạn:
      Finish SAMPLE_POSITION_INVALID; return

  xét đoạn PreviousFoot -> Foot với mặt phẳng X=1200
  nếu có giao hợp lệ:
      thêm Y giao vào ActualCrossingYs nếu chưa trùng trong 1 cm
  lưu SampleIndex, Now, Foot và State
  nếu số samples >=650:
      Finish SAMPLE_LIMIT_REACHED; return
  PreviousFoot=Foot
  PreviousSampleTime=Now
```

Hạn 60 giây và 650 mẫu là guard của bài, không phải chứng nhận hành vi luôn hoàn tất trong khoảng đó. Khi timer bị trễ lớn, report là dữ liệu quan sát không đủ theo hợp đồng, không tự kết luận filter đã hỏng.

Để xét giao một đoạn P0 tới P1 với X=1200: nếu |P1.X-P0.X| nhỏ hơn 0.001 thì không nội suy; nếu cả đoạn nằm sát mặt phẳng, đánh dấu bCrossingAmbiguous. Trường hợp còn lại, t=(1200-P0.X)/(P1.X-P0.X); chỉ nhận t trong [0,1], lấy Y=P0.Y+t×(P1.Y-P0.Y).

Dùng cùng phép xét cho từng cặp điểm preview. Các Y giao trong khoảng cách 1 cm được gộp chỉ để tránh đếm đôi tại waypoint. Nếu không có giao, đi qua cả bắc lẫn nam, hoặc có đoạn mơ hồ, Lane=UNKNOWN/MIXED thay vì chọn phần tử đầu tiên.

Tất cả Y giao >=200 được gọi NORTH; tất cả <=-200 được gọi SOUTH. Dữ kiện hình học cụm giữa giải thích hai ngưỡng này. Đây là cách phân loại tuyến của fixture, không phải thuật toán khôi phục mọi polygon Area từ PathPoints.

Nếu controller nhận completion trước timer đầu tiên, ConsumeCompletion phải xét thêm đoạn PreviousFoot tới Foot cuối khi PreviousFoot đã được khởi tạo; không đọc biến mặc định. Nếu chưa hề có Running, classification movement giữ NOT OBSERVED. AlreadyAtGoal không được gán Lane từ preview.

### 7.2. Report mẫu không bịa dữ liệu

Tạo Struct FGalleryRouteReport gồm các nhóm dưới đây. Có thể in bằng Format Text nối Print String trong Development build; không yêu cầu tạo file bằng API tùy ý.

| Nhóm | Trường |
|---|---|
| Định danh | SessionLabel, CaseId, RevisionLabel, level, engine/build ghi trong hồ sơ |
| Tác nhân | CapsuleRadiusRead, HalfHeightRead, NavAgentAudit, NavDataRefName |
| Chính sách | SelectedFilterName, DirectionAudit, PointLinkCountAudit |
| Đầu vào | RawStart/Goal, ProjectedStart/Goal, projection bool và sai lệch |
| Preview | bHasPreview, PathValid, Partial, PointCount, Length, Cost, PreviewLane |
| Submit | bHasSubmitted, RequestResult |
| Kết thúc | CompletionReceived, CompletionResult, Reason, Elapsed, Foot cuối |
| Quan sát | SampleCount, ActualLane, bCrossingAmbiguous, XYDistance, ZDifference |
| Giới hạn | SceneChanged, evidence status, chú thích chưa quan sát được |

Ví dụ dưới đây là **template**, không phải log của một lần chạy:

```text
Session=S01 Case=C01 Revision=Base_R01
Agent=GalleryGuide Filter=BP_Filter_Exhibit
CapsuleReadback=NOT CAPTURED NavConfigAudit=NOT CHECKED
ProjectionStart=NOT RUN ProjectionGoal=NOT RUN
PreviewValid=NOT RUN Partial=NOT RUN PointCount=NOT CAPTURED
PreviewLength=NOT CAPTURED PreviewCost=NOT CAPTURED
PreviewLane=NOT OBSERVED RequestResult=NOT RUN
CompletionResult=NOT RUN ActualLane=NOT OBSERVED
FinalFoot=NOT CAPTURED Elapsed=NOT CAPTURED
Verdict=NOT RUN
```

Không điền trước “North” vào ActualLane chỉ vì Case C01 có kỳ vọng đó. Không in RequestSuccessful vào cột CompletionResult. Một script đọc log về sau phải phân biệt trường không có dữ liệu với dữ liệu thật mang giá trị 0.

Lab chỉ nhận report của controller nó tạo. Report thứ hai là lỗi tích hợp, không lấy bản mới đè bản cũ.

### 7.3. Teardown và khôi phục

Trong Controller EndPlay, đặt bClosing=true và State=Closing trước, clear SampleTimer, unbind handler tự gắn vào ReceiveMoveCompleted, rồi Stop Movement nếu controller còn khả dụng. Không phát report “Success” trong EndPlay. Nếu cần ghi bị ngắt, ghi CANCELLED_BY_TEARDOWN riêng trước khi dọn.

Trong Lab EndPlay, đặt bClosing=true, clear ReadyTimer, unbind OnRouteReport khỏi đúng SpawnedController, yêu cầu controller đóng nhận lệnh, Stop Movement và Destroy hai Actor được Lab tạo nếu chúng còn hợp lệ. Không Destroy bất kỳ Actor nào khác tìm theo class.

Các nhánh lỗi spawn/possess cũng dùng một Function CleanupOwnedPair với cùng quy tắc: không còn timer chờ, không còn sở hữu chéo, không giữ một Guide vô chủ trong phiên. Khi bStarted đã true, không thử spawn vô hạn để che lỗi.

Reset bằng phiên Play mới, không kéo Guide về đầu khi request còn sống.

## 8. Đọc kết quả theo từng lớp

### 8.1. Hai filter không cần hai NavMesh

C01/C02 chỉ khác SelectedFilter trên cùng Base/data/agent. Đối chiếu tên filter thực, preview và actual lane để kiểm chính sách.

Nếu cùng đi nam, kiểm Area bắc, compile/save filter, pin class và revision trước. Đừng đổi radius/Goal trong phép so chi phí.

Không yêu cầu waypoint trùng từng bit; kiểm hành lang và hợp đồng đúng.

### 8.2. Chi phí cao khác không được dùng

Trong NoLink, lối bắc bị cắt dữ liệu nhưng lối nam vẫn liên tục. BP_Filter_Exhibit vẫn có thể tạo path qua lối nam dù cost ở đó bằng 6. Đó không tự động là lỗi.

Thay sang BP_Filter_NoQuiet và giữ link không cho đi hướng đang cần: không còn tuyến đầy đủ trong fixture đã audit. Query có thể trả wrapper không hợp lệ, path invalid hoặc path partial tùy tình huống/version; lưu quan sát thật. Không rút kết luận chính sách đúng chỉ từ một object null, vì lỗi cấu hình cũng tạo bề ngoài tương tự.

Để có bằng chứng nhân quả, dùng ca đối chứng phục hồi Both Ways với cùng endpoint, data và filter. Nếu ca đối chứng vẫn không ra full path thì chưa cô lập được Direction; phải kiểm setup trước.

### 8.3. Link là cạnh, không là hình động

Nếu preview bắc có đường qua dải nhưng movement bị kẹt ở endpoint, trước hết tách hai câu hỏi: cạnh có trong query không và CharacterMovement có đi được đoạn vật lý không? Kiểm sàn phẳng, collision ngoài ý muốn, endpoint, actor transform và chiều cao. Đừng lập tức tăng Acceptance Radius đến mức NPC có thể báo tới đích trước dải.

ActualLane=NORTH trong bản Strip chứng minh sample đường vật lý đã cắt mặt phẳng phía bắc. Nó không phải readback ID nội bộ của link. Kết hợp với audit dải Null, duy nhất một link và preview để giải thích tuyến; nếu cần chứng minh ID của cạnh đã sử dụng thì phải bổ sung instrumentation chuyên biệt, không suy từ màu đường.

Bài không cài Smart Link. Bật relevance không tự hoàn tất một hành vi chuyển tiếp; nhánh mở rộng cần guard, kết thúc/thất bại và trả điều khiển path following.

### 8.4. Agent phù hợp không chỉ là phép so tên

Tên GalleryGuide không thay số radius/height và dữ liệu build đã audit.

Sửa capsule radius=60 trên data radius=34 làm phép so filter mất đối chứng. Tạo revision/data phù hợp rồi kiểm projection và chuyển động lại.

Với nhiều Supported Agents phải xem đúng data và dùng đúng Pawn context; màu xanh của agent nhỏ không đủ nghiệm thu agent lớn.

## 9. Các ca độc lập và nghiệm thu

Mỗi ca bắt đầu từ phiên Play mới với đúng map. Các hàng mô tả kỳ vọng, toàn bộ Observed ban đầu là NOT RUN. Không cộng dồn thay đổi của C04 vào C05 trừ các dữ kiện được hàng C05 nêu rõ.

| Ca | Map / filter / hướng thử | Kỳ vọng cần kiểm |
|---|---|---|
| C01 | Base, Exhibit, Start tới Goal | Full preview và movement lối bắc |
| C02 | Base, Quiet, Start tới Goal | Full preview và movement lối nam |
| C03 | Strip Both Ways, Exhibit, thuận | Full preview bắc qua đoạn nối; movement được quan sát riêng |
| C04 | OneWay Right to Left, Exhibit, thuận | Lối bắc không có cạnh thuận; còn tuyến nam chi phí cao |
| C05 | OneWay Right to Left, NoQuiet, thuận | Không có full path; không phát move |
| C06 | Strip Both Ways, NoQuiet, thuận | Phục hồi full path bắc; đối chứng cho C05 |
| C07 | OneWay Right to Left, NoQuiet, đảo Start/Goal | Full path bắc theo hướng phải sang trái |
| C08 | NoLink, Exhibit, thuận | Có thể dùng lối nam dù cost cao |
| C09 | Base, filter như C01 nhưng Goal raw ngoài sàn xa hơn extent | Projection bị từ chối; không move |
| C10 | Base, như C01; gọi StartCase lần hai khi Running | Request thứ hai bị REJECT, không thay request đang chạy |
| C11 | Base, capsule sửa không khớp cấu hình audit | CONFIG_REJECTED, không dùng để phán chi phí |
| C12 | Base, filter đối chứng có cả hai cost=1 | Hai lối hợp lệ có thể hòa; không buộc bắc hay nam |

Filter đối chứng C12 là một bản sao phục vụ ca đó với Exhibit/Quiet/DecorLink đều 1 và Entering Cost=0, không sửa đè ba filter nền. Ghi asset cùng revision của nó; nếu chưa tạo thì C12 chưa có dữ kiện để chạy.

C09 dùng Goal raw=(3400,0,0), nằm ngoài biên đông; TP_Goal của ca được đặt ở đó trong một revision kiểm lỗi riêng. Không thay Goal của bản Base đang dùng C01/C02 rồi gọi chúng còn cùng đầu vào. Ca lỗi chỉ đánh PASS cho nhánh từ chối khi projection thực sự không đạt và bHasSubmitted=false.

Bảng tiêu chí chấp nhận dùng chung:

| ID | Tiêu chí | Bằng chứng cần có |
|---|---|---|
| A01 | Đúng capsule, Nav Agent, data và scale | Getter capsule + audit config cùng revision |
| A02 | Vùng có đúng nhãn trên data đã build | Ảnh/record overlay Area, volume và filter |
| A03 | Điểm chiếu gần raw theo giới hạn | Hai bool và sai lệch XY/Z |
| A04 | Query dùng GuideRef và SelectedFilter | Graph pin, tên snapshot, path status |
| A05 | Full path mới được submit | bHasPreview, validity/partial và submit count |
| A06 | Move dùng cùng filter, không partial, không project ngầm | Graph đầy đủ advanced pins |
| A07 | Tuyến preview phù hợp ca | Các crossing Y, lane và points |
| A08 | Kết thúc movement được kiểm riêng | RequestResult, CompletionResult, vị trí cuối |
| A09 | Mẫu không bị ghép giữa phiên | SessionLabel, controller identity và sample time |
| A10 | Link đúng endpoints/hướng, không Smart Link song song | Audit proxy, data link debug và ca thuận/đảo |
| A11 | Request lặp/teardown không tạo report thứ hai | REJECT hoặc cancel log, terminal count=1 |
| A12 | Phần chưa chạy giữ NOT RUN | Hồ sơ tách expected khỏi observed |

Một ca query bị từ chối theo dự kiến có thể đạt tiêu chí cổng từ chối mà không có movement. Đừng yêu cầu ActualLane=NORTH ở C05 rồi sửa chương trình để tạo chuyển động bất chấp chính sách.

Mỗi ca cần cấu hình, preview nếu có, terminal report và nhận xét giới hạn. Callback không thay bằng chứng hành lang thực.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Capsule chạm tường dù path được vẽ | Data được build cho agent khác, nên đường không phản ánh hình thực | Đối chiếu capsule, Nav Agent và data; tạo revision/rebuild phù hợp, không tắt collision |
| Sửa cost nhưng đường không đổi | Filter chưa được dùng hoặc volume không phủ polygon; ảnh edit bị hiểu là dữ liệu runtime | Kiểm class pin ở cả query/move, compile/save, overlay vùng đúng data |
| Preview bắc nhưng movement nam | Hai lần lập đường dùng khác filter/context hoặc scene đã đổi | Ghi hai cấu hình cùng revision, xóa nguồn move khác, giữ scene tĩnh rồi chạy lại |
| Hành lang cost cao vẫn được chọn | Cost bị hiểu thành lệnh cấm; kết luận sai về hệ thống | Dùng ca còn duy nhất tuyến đó để kiểm; muốn loại vùng thì dùng Excluded và đối chứng |
| Query trả object nên lập tức move | Wrapper tồn tại nhưng path invalid/partial; ứng dụng chưa có tuyến tới Goal | Kiểm UObject, IsValid và IsPartial riêng, không bật Allow Partial Path cho qua cổng |
| Link vẽ được nhưng không tạo tuyến | Endpoint không gắn polygon, sai Supported Agents hoặc sai hướng nên ảnh proxy bị nhầm là kết nối đã dùng được | Kiểm world/local transform, data đúng, endpoint đủ sâu; dùng Both Ways làm đối chứng, lưu path status thay vì chỉ chụp mũi tên |
| OneWay vẫn đi cả hai chiều | Smart Link hoặc link thứ hai vô tình còn mở, làm phép thử Direction không còn chỉ thay một cạnh | Kiểm PointLinks count, bSmartLinkIsRelevant và link tự sinh; loại kết nối ngoài fixture, rebuild revision rõ ràng và thử thuận/đảo lại |
| Ẩn proxy mà đường vẫn còn | Visibility không xóa quan hệ trong dữ liệu, nên bản thử vẫn có thể dùng cạnh mà người dựng tưởng đã bỏ | Bản NoLink phải xóa proxy trong Editor và build lại, giữ bản cũ để so; đối chiếu dữ liệu sau build chứ không chỉ trạng thái ẩn |
| Đổi Goal lỗi thành điểm gần nhất rồi báo đạt | Query extent/project ngầm che vị trí yêu cầu sai | Giới hạn projection, lưu raw/projected; không tăng extent để che lỗi ca C09 |
| NPC đứng ở đầu đã báo Success | Acceptance hoặc overlap không rõ, hoặc request result bị gắn nhãn completion khiến chưa đi vẫn bị công bố đã tới đích | Phân biệt AlreadyAtGoal/RequestSuccessful/completion, kiểm vị trí chân và ngưỡng thực; không gán actual lane khi chưa quan sát movement |

Giữ dữ kiện trước chỉnh sửa; các hàng là hướng khoanh vùng, không phải chẩn đoán đã đo.

## 11. Bài thực hành

Giải từng bài từ dữ kiện riêng. Không cộng dồn thay đổi giữa các đề. Bài 1–3 tập phân biệt hợp đồng và tính dữ kiện; bài 4–5 yêu cầu lập kế hoạch bằng chứng/đối chứng; bài 6 tổng hợp vòng đời bất đồng bộ. Nộp bảng dữ kiện → quyết định → lý do trước khi mở đáp án; bài 6 bổ sung pseudocode thứ tự guard và trường nào được giữ nguyên.

### Bài 1 — Hai đường không cùng hợp đồng

Một report xem trước ghi Context=Guide_A, Filter=BP_Filter_Exhibit, PreviewLane=NORTH. Graph movement lại để Filter Class=None trên controller có DefaultNavigationFilterClass=BP_Filter_Quiet. NPC tới đích qua SOUTH. Nêu kết luận được phép rút ra, sửa một chỗ cấu hình và chỉ ra bằng chứng cần thu lại. Không sửa cost hay hình học.

### Bài 2 — Cao không có nghĩa bị loại

Trong NoLink đã audit, lối bắc không có full path, lối nam liên tục. Filter đặt Quiet=20 nhưng không Excluded. Query đầy đủ qua SOUTH. Một bạn đề nghị đổi Quiet thành 100000 để bảo đảm không dùng. Hãy phản biện và thiết kế một cặp ca đối chứng cho chính sách không dùng Quiet.

### Bài 3 — Tọa độ và hướng của link

Proxy ở world (1200,340,0), rotation 0, scale 1. Left local=(-120,0,0), Right local=(120,0,0), Direction=Right to Left. Tính hai endpoint world. Với NoQuiet, dự đoán khả năng có full path thuận và đảo sau khi hai endpoint đã được xác nhận gắn đúng data. Nêu một lý do khiến ảnh mũi tên chưa đủ chứng minh dự đoán.

### Bài 4 — Số liệu nhìn hợp lệ nhưng chưa đủ

Một hồ sơ có RequestResult=RequestSuccessful, PreviewLane=NORTH và ảnh NPC ở gần Goal. Không có CompletionResult, sample time hoặc vị trí chân cuối. Người thử ghi “filter, link và chuyển động đều PASS”. Hãy tách ít nhất ba tiêu chí còn thiếu và đề nghị dữ liệu tối thiểu cần bổ sung. Không tự điền Success từ ảnh.

### Bài 5 — Tác nhân bị thay giữa hai ca

C01 dùng capsule 34/90, dữ liệu GalleryGuide tương ứng. C02 đổi capsule radius thành 60 nhưng chỉ đổi filter, không rebuild; NPC bị kẹt góc. Có thể dùng cặp này để so chính sách chi phí không? Đề xuất cách làm lại phép so và một phép thử riêng nếu muốn nghiên cứu tác nhân lớn.

### Bài 6 — Kết quả kết thúc tới sau timeout

Controller đang Running. Timer phát hiện quá 60 giây, gọi Finish TIMEOUT rồi Stop Movement. Sau đó delegate nhận Aborted. Viết thứ tự guard để chỉ có một terminal report và giải thích vì sao không nên đổi TIMEOUT thành Aborted. Giả sử không có request khác trong controller.

<details>
<summary>Đáp án và lập luận cho sáu bài thực hành</summary>

**Bài 1.** Hai lần lập đường dùng khác filter nên kết quả chưa kiểm được yêu cầu “cùng chính sách”. Nó không chứng minh thuật toán chi phí hỏng. Nối cùng SelectedFilter vào Move To Location, giữ data/agent/Goal không đổi rồi thu lại tên filter thực, preview, completion, vị trí và actual lane. Không dùng report cũ làm số đo sau sửa.

**Bài 2.** Số dương lớn vẫn là chi phí, không là lệnh loại bỏ. Trong tình huống chỉ còn tuyến nam, nó vẫn có thể là lựa chọn. Dùng filter có Quiet Excluded trên NoLink để kiểm không có full path, đối chứng bằng bản Strip Both Ways cùng filter để phục hồi tuyến bắc. Hai ca cần cùng data/agent và endpoint đúng; một query lỗi cấu hình không tự chứng minh chính sách loại vùng.

**Bài 3.** Left world=(1080,340,0), Right world=(1320,340,0). Thuận từ sảnh trái sang phải không dùng được cạnh Right to Left; khi Quiet bị loại, fixture không có full path. Đảo chiều có cạnh phù hợp để đi bắc. Mũi tên chỉ là hiển thị: endpoint có thể không gắn polygon đúng agent hoặc còn một link khác chưa audit.

**Bài 4.** Thiếu kết thúc movement thật và vị trí chân theo ngưỡng; thiếu sample/crossing để xác nhận tuyến thực; thiếu audit cùng revision để liên hệ link với đường. Cần completion enum, Foot/XY/Z cuối, sample có thời gian, data/filter/context và audit link/dải Null. Ảnh gần Goal không thay hợp đồng completion hay chứng minh link ID nội bộ.

**Bài 5.** Không, vì agent và khả năng vật lý đã đổi cùng filter. Làm lại C01/C02 với cùng capsule/data, chỉ đổi SelectedFilter. Thử tác nhân lớn bằng revision và data phù hợp, kiểm bề ngang sau build, projection và chuyển động riêng; không lấy lần kẹt của cấu hình không tương thích làm bằng chứng Quiet đắt hơn.

**Bài 6.** Finish kiểm bReportSent, đặt nó true và State=Finished, lưu Reason=TIMEOUT, clear timer rồi mới Stop Movement. Delegate thấy không còn Submitting/Running nên bỏ qua cho quyết định terminal, có thể ghi sự kiện phụ. Aborted là hệ quả hủy do ứng dụng đã quyết định timeout, không phải nguyên nhân thay thế của thời hạn bị vượt.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao radius của capsule và Agent Radius trong dữ liệu điều hướng không thể sửa thay cho nhau?
2. Area Class và Query Filter nằm ở hai lớp nào trong một lần tìm đường?
3. Khi nào một vùng cost cao vẫn xuất hiện trong đường hợp lệ?
4. Vì sao một NavigationPath UObject tồn tại chưa đủ cho phép SubmitMove?
5. Simple Link Both Ways có tự cài động tác nhảy hoặc teleport không?
6. Hai lần tìm đường cùng filter có bắt buộc dùng cùng một path object và số waypoint không?
7. RequestSuccessful khác Success của completion ở đâu?
8. Những dữ kiện nào phải đi kèm một ảnh path để người khác đối chiếu lại?

<details>
<summary>Tự đối chiếu tám câu hỏi</summary>

1. Capsule liên quan thân va chạm/chuyển động, còn cấu hình build quyết định dữ liệu dành cho tác nhân. Sửa một phía không tự tạo hoặc kiểm chứng phía kia; cần tương thích và readback/audit riêng.
2. Area mô tả phần dữ liệu; filter quy định cách truy vấn sử dụng nhãn/chi phí ấy. Cùng dữ liệu có thể được đọc theo chính sách khác nhau.
3. Khi chính sách chưa loại vùng và nó thuộc một tuyến có chi phí tốt nhất còn khả dụng. Chi phí là ưu tiên tương đối, không phải quyền truy cập tuyệt đối. C08 giữ lối nam làm tuyến còn lại để minh họa; muốn kiểm loại vùng phải dùng Excluded cùng đối chứng phù hợp, không chỉ tăng số cost.
4. Còn phải kiểm underlying path hợp lệ, không partial, điểm và metric hợp lệ cùng đúng context/filter. Một wrapper không thay các cổng đó.
5. Không. Nó bổ sung quan hệ kết nối; cơ chế movement phải thực hiện được đoạn vật lý. Lab dùng sàn phẳng liên tục để giảm yếu tố này, nhưng query thành công vẫn không thay quan sát movement. Chuyển tiếp đặc biệt cần thiết kế riêng, không có sẵn chỉ vì chọn Both Ways.
6. Không. Preview và move có thể lập đường riêng; so đúng hợp đồng/tuyến và điều kiện thay vì đòi mọi bit waypoint giống nhau.
7. RequestSuccessful là được nhận xử lý. Completion Success nói request kết thúc theo tiêu chí path following; bài vẫn đối chiếu vị trí và bằng chứng tuyến. Tách hai cột giúp không công bố tới đích ngay lúc submit và không đánh mất reason ban đầu khi một callback tới sau timeout.
8. Case/session/revision, data/agent/filter, raw/projected endpoints, path status và thời điểm; nếu nói về movement còn cần completion và dữ liệu quan sát tương ứng. Chúng cho biết ảnh đang giải thích đúng ca nào, còn hiệu lực với dữ liệu nào và phần nào vẫn chưa được chứng minh; ảnh không có nhãn không nối được với một report bất kỳ.

</details>

## 13. Checklist nghiệm thu / rà soát

- [ ] H1, phạm vi và artifact chỉ nói về NPC trong bảo tàng ảo.
- [ ] Capsule, Nav Agent và dữ liệu build có cùng hồ sơ cấu hình.
- [ ] Hai hành lang, vùng và endpoint có tọa độ/audit rõ ràng.
- [ ] Query và move dùng cùng SelectedFilter, không dựa vào None ngầm.
- [ ] Mỗi projection có bool, sai lệch và giới hạn tìm kiếm hữu hạn.
- [ ] Full path được kiểm riêng với wrapper UObject.
- [ ] Link chỉ có một PointLink, đúng hướng và không Smart Link song song.
- [ ] RequestResult tách khỏi CompletionResult.
- [ ] Timer dùng thời gian thực đọc lại, có guard mất mẫu và thời hạn.
- [ ] Finish/teardown không tạo report terminal thứ hai.
- [ ] Các ca bắt đầu từ baseline riêng và giữ expected/observed tách biệt.
- [ ] Bài tập tự làm trước đáp án; phần runtime chưa chạy giữ NOT RUN.
- [ ] C05 và đối chứng C06 giữ các dữ kiện tương đương ngoài thay đổi hướng; nhánh không submit không bị gọi là movement thành công.
- [ ] Hồ sơ bàn giao nối được từng CaseId tới graph/asset revision, preview, terminal report và giới hạn quan sát của chính ca đó.

## 14. Tài liệu tham khảo

- [Custom Navigation Areas and Query Filters — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/custom-navigation-areas-and-query-filters-quick-start-in-unreal-engine?application_version=5.6): cách khai báo Area, Modifier Volume và filter ở Editor.
- [Navigation Mesh settings — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/navigation-mesh-settings-in-the-unreal-engine-project-settings?application_version=5.6): ý nghĩa cấu hình sinh và các lớp debug.
- [UNavigationQueryFilter — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/NavigationSystem/NavFilters/UNavigationQueryFilter?application_version=5.5): cấu trúc định nghĩa override/flags.
- [ANavLinkProxy — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/Navigation/ANavLinkProxy?application_version=5.5): phân biệt PointLinks và Smart Link.
- [FindPathToLocationSynchronously — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/NavigationSystem/UNavigationSystemV1/FindPathToLocationSynchronously?application_version=5.5): tham số context và filter của query.
- [UNavigationPath — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/NavigationSystem/UNavigationPath?application_version=5.5): validity, partial, điểm và metric của path.
- [AAIController::MoveToLocation — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/AAIController/MoveToLocation?application_version=5.5): các pin filter, projection, overlap và partial path.
- [Modifying the Navigation Mesh](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-how-to-modify-the-navigation-mesh-in-unreal-engine): liên kết và modifier trong level.

Dùng Editor 5.6 và API 5.5 làm điểm đối chiếu, không suy phiên bản project. Guide cuối không ghim version, mở ở 5.9 khi soạn. Kiểm node/tooltip trên engine thực và giữ NOT RUN khi chưa chạy.
