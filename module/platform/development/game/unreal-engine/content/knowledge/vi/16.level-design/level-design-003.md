# Hướng dẫn người chơi bằng bố cục, ánh sáng và tín hiệu môi trường

> **Trọng tâm:** Người chơi có thể nhìn thấy một ngã rẽ mà vẫn không biết nên đi đâu, hoặc nhìn thấy một vùng sáng mà không hiểu nó có liên quan tới mục tiêu. Bài này dựng một bảo tàng ảo nhỏ để phân biệt việc thu hút chú ý, truyền đạt ý nghĩa và xác nhận đã tới đúng nơi.
>
> **Nguyên tắc cốt lõi:** Một tín hiệu chỉ có ích khi nó xuất hiện ở đúng điểm cần quyết định, mang ý nghĩa nhất quán và có cách đối chiếu. Kết hợp hình học, chữ, hình dạng và ánh sáng; không để một màu hoặc một hiệu ứng sáng duy nhất giữ toàn bộ thông tin bắt buộc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển mục tiêu tìm phòng trưng bày thành một chuỗi quyết định và bằng chứng cần có ở từng điểm.
- Dựng blockout có tỷ lệ, vùng quan sát, đường đi và điểm xác nhận rõ ràng trước khi thêm mỹ thuật.
- Dùng đường dẫn thị giác, landmark và khung nhìn mà không tạo lời hứa sai về nơi có thể đi.
- Phân biệt độ sáng của nguồn đèn, độ sáng ảnh sau exposure và mức dễ đọc mà người dùng thực sự trải nghiệm.
- Tạo ngôn ngữ tín hiệu có chữ và hình dạng dự phòng, đồng thời chỉ ra giới hạn tiếp cận của bản mẫu.
- Dựng Blueprint quản lý một lượt khảo sát hữu hạn, ghi sự kiện có danh tính và không suy việc “đã đi qua” thành “đã nhìn hiểu”.
- Thiết kế nghiệm thu kỹ thuật và quan sát người chơi thành hai loại công việc riêng.

Bài thuộc chương Thiết kế màn chơi của module Unreal Engine với Blueprint và C++. Sản phẩm dùng Blueprint để tập trung vào bố cục và luồng thông tin. Các hàm có tên như ValidateFixture, ReadPosition hoặc PublishView là hàm tự tạo theo recipe, không phải tất cả đều là node sẵn có của Unreal.

**Giới hạn xác nhận:** đây là đặc tả triển khai, không kèm project đã biên dịch, lượt chạy Unreal hay phiên quan sát người chơi. Toàn bộ hàng runtime và playtest bắt đầu là **NOT RUN**. Các tọa độ, thời lượng, màu và ngưỡng trong bài là dữ kiện thiết kế của fixture, không phải chuẩn chung hoặc kết quả Epic bảo đảm.

## 1. Từ “đẹp” tới một hợp đồng chỉ đường

Người tham quan nhận mục tiêu “Tìm phòng Gốm và xác nhận tại bàn giới thiệu”. Không phạt khi vào phòng Dệt hoặc khóa đường quay lại. Cửa sổ thu quan sát tối đa 180 giây chỉ giữ dữ liệu hữu hạn; hết cửa sổ không có nghĩa người chơi thất bại.

| Câu hỏi | Nơi cần trả lời | Tín hiệu |
|---|---|---|
| Tôi cần làm gì? | Điểm bắt đầu | HUD có mục tiêu và thao tác |
| Có những lối nào? | Trước ngã ba | Lối mở, cửa có tên, không bị đồ trang trí chặn |
| Gốm ở phía nào? | Trước quyết định rẽ | Biển chữ/hình, đường dẫn, landmark |
| Đã đúng nhánh chưa? | Sau khi rẽ | Tên phòng và mã hình lặp |
| Đã tới nơi chưa? | Bàn giới thiệu | Nhãn bàn, yêu cầu E và phản hồi |
| Nếu vào Dệt thì sao? | Nhánh còn lại | Thông tin trung tính, đường quay lại |

Tách bốn lớp: **đi được** do hình học/collision; **thấy được** do góc nhìn/ảnh; **hiểu được** do ý nghĩa nhất quán; **xác nhận được** do thao tác/phản hồi. Mỗi lớp có thể hỏng độc lập. Một đèn rọi làm vật nổi bật chưa nói được nó là lối tới mục tiêu; một mũi tên chỉ hướng chưa chứng minh bàn có hành động đọc.

Không có quy tắc người chơi luôn đi về phía sáng nhất. Họ có thể đọc chữ, tránh chói hoặc chủ động khám phá. Người vào Dệt dù biết Gốm ở đâu khác người tưởng Dệt chính là Gốm. Log EnterEast chỉ ghi vị trí, không ghi hướng mắt hoặc nguyên nhân lựa chọn. Sau lượt cần hỏi lại bằng câu không dẫn dắt.

## 2. Bố cục, ánh sáng và tín hiệu có nhiệm vụ khác nhau

### 2.1. Bố cục giảm số câu hỏi mở

Blockout xác định lối đi, thời điểm thấy ngã rẽ và thông tin nhìn được trước quyết định. [Project Setup and Level Blockout, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine?application_version=5.6) là nguồn đối chiếu về tỷ lệ, sightline, contrast và guiding lines; fixture dưới đây là thiết kế riêng.

Landmark giữ danh tính/vị trí ổn định, không nhất thiết lớn nhất cảnh. Guiding line hướng sự chú ý nhưng không tự mang ý nghĩa; dải dẫn tới cửa và dải dẫn tới vách kín không nên giống nhau. Framing tạo khung cho vùng thông tin; kiểm từ camera người chơi cả chiều đi và chiều về, không chỉ camera bay Editor.

### 2.2. Ánh sáng tạo phân cấp, không giữ luật

Giữ nền đủ nhận ra bờ tường và nhãn; đèn nhấn bổ sung ưu tiên đọc, không làm nhánh còn lại tối khó chịu. Vật liệu phát sáng không đảm bảo chiếu sáng cảnh như nhau ở mọi renderer. [Spot Lights, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/spot-lights-in-unreal-engine?application_version=5.6) mô tả cone, attenuation và mobility; flag đèn không phải phép đo mức dễ đọc.

[Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6) giải thích điều chỉnh phơi sáng. Giữ exposure hiệu lực giống nhau khi so profile; không vừa đổi đèn vừa đổi exposure rồi gọi đó là tác dụng riêng của đèn.

### 2.3. Từ vựng và ngữ pháp của cue

| Yếu tố | Nghĩa gán trong fixture |
|---|---|
| GỐM + ba vòng trắng | Danh tính phòng đích |
| DỆT + ba thanh dọc | Phòng còn lại, không phải nơi bị cấm |
| Biển nhánh + dải sàn | Hỗ trợ quyết định tại ngã ba |
| E trên bảng bàn | Hành động có hiệu lực khi ở gần |

Cùng tên và mã hình phải xuất hiện ở biển, cửa, bàn. Không dùng cùng mã làm trang trí hoặc báo lỗi. Màu chỉ phụ trợ cho chữ/hình; ba vòng không có nghĩa “đích” trong mọi trò chơi. Bản mẫu không dựa vào âm thanh bắt buộc hay phát hiện âm thanh ngoài đời.

## 3. Sản phẩm mẫu: Museum Wayfinding Lab

### 3.1. Đầu vào, đầu ra và hai biến thể

Một layout tĩnh, một người chơi, profile chọn trước BeginPlay:

- **LabelsOnly:** nhãn danh tính tại cửa/bàn và ánh sáng nền giữ nguyên, không có cue tăng cường.
- **Layered:** thêm biển ngã ba, mã hình lặp, dải sàn và đèn nhấn Gốm.

Luật/mục tiêu như nhau. LabelsOnly vẫn cần tên phòng, nếu không chỉ còn đoán. Layered đổi nhiều yếu tố nên so hai bản không tách tác dụng riêng của đèn hay chữ.

Bàn giao map/Blueprint/bảng cue, cấu hình render-input, report mỗi lượt và kế hoạch quan sát. Mã lượt R01/R02 đủ; không cần thông tin cá nhân, ghi âm hoặc video.

### 3.2. Luồng đầy đủ

```mermaid
flowchart TD
    A[Đọc mục tiêu và thao tác] --> B[Audit layout và cue]
    B --> C{Cấu hình hợp lệ?}
    C -->|Không| D[SetupRejected và chưa mở lượt]
    C -->|Có| E[Chốt profile và tạo HUD]
    E --> F[Chờ tại vùng bắt đầu]
    F --> G{Nhấn Start hợp lệ?}
    G -->|Không| F
    G -->|Có| H[Mở RunId và ghi mẫu đầu]
    H --> I[Đi tới ngã ba và chọn nhánh]
    I --> J[Đọc vị trí và sự kiện hữu hạn]
    J --> K{E gần bàn nào?}
    K -->|Không có| L[Thông báo chưa ở bàn]
    K -->|Dệt| M[Đọc nhãn Dệt và tiếp tục]
    K -->|Gốm| N[Đọc nhãn Gốm và kết thúc]
    L --> J
    M --> J
    J --> O{Đóng lượt hoặc lỗi?}
    O -->|Có| P[Đóng state và dọn timer]
    O -->|Không| J
    N --> P
    P --> Q[Report tách Observed khỏi diễn giải]
    Q --> R[Rà kỹ thuật và quan sát người chơi riêng]
```

### 3.3. Hình học nguồn có thể dựng lại

Đơn vị là cm; Z=0 là mặt sàn. X dương sang đông, Y dương lên bắc trong sơ đồ thiết kế. Đây là quy ước bản đồ của bài, không phải la bàn tự có của mọi project. Dùng Engine Basic Cube cạnh 100 cm; size trong bảng là kích thước đầy đủ, scale của mesh cube bằng size chia 100. Các Actor có rotation bằng 0 trừ chỗ ghi khác.

Mặt bằng đi được là chữ T tạo bởi hai hình chữ nhật. Hành lang nam có X từ -300 tới 300, Y từ -1800 tới -300. Thanh ngang có X từ -1800 tới 1800, Y từ -300 tới 500. Chúng nối ở Y=-300, không đặt tường ngang ở đoạn nối.

| Mesh nguồn | Tâm (X,Y,Z) | Kích thước đầy đủ (X,Y,Z) |
|---|---|---|
| FloorSouth | (0,-1050,-20) | (600,1500,40) |
| FloorCross | (0,100,-20) | (3600,800,40) |
| WallSouth | (0,-1810,200) | (640,20,400) |
| WallSouthWest | (-310,-1050,200) | (20,1500,400) |
| WallSouthEast | (310,-1050,200) | (20,1500,400) |
| WallNorth | (0,510,200) | (3640,20,400) |
| WallFarWest | (-1810,100,200) | (20,840,400) |
| WallFarEast | (1810,100,200) | (20,840,400) |
| WallLowerWest | (-1060,-310,200) | (1520,20,400) |
| WallLowerEast | (1060,-310,200) | (1520,20,400) |

Hai WallLower chạy từ mép ngoài tới X=-300 hoặc X=300, không bít cổ hành lang. Mặt trên floor là Z=0, mặt trong tường ngoài tiếp đúng mép walkable. Dùng collision BlockAll cho sàn/tường, không simulate physics. Không thêm Blocking Volume giữa một cửa nhìn mở; nếu người dùng thấy lối đi thì thử đi phải có phản hồi phù hợp.

Không đặt trần trong fixture đầu để audit dễ hơn. Các đèn nền dùng Point Light Movable, nên không lấy ánh sáng sky không kiểm soát làm nguồn duy nhất. Nếu thêm trần sau, đó là revision mới vì ảnh cuối, phản xạ và khung nhìn thay đổi.

| Mốc | Vị trí sàn / hướng | Vai trò |
|---|---|---|
| Start | (0,-1550,0), nhìn +Y | Vùng bắt đầu trước khi thấy rõ hai nhánh |
| Decision | (0,-150,0), nhìn +Y rồi hai bên | Điểm kiểm biển trước quyết định |
| Gốm | (1500,100,0) | Điểm đứng xác nhận phía đông |
| Dệt | (-1500,100,0) | Điểm đọc thông tin phía tây |
| ReturnView | (600,100,0), nhìn -X | Kiểm tín hiệu khi quay về ngã ba |

Dùng Character không vũ khí, capsule radius=34, half height=88, Max Walk Speed=300; đặt Camera ở cao 160 cm so mặt sàn, FOV=90, không camera shake. Spawn center ở Z=90 để capsule có khoảng khởi tạo nhỏ trên sàn. Yaw=90 nhìn +Y. Không sprint, crouch hoặc jump trong bài; người dựng bỏ binding tương ứng. Controller vẫn có look, MoveForward/Right và các phím khảo sát. Các giá trị này là điều kiện fixture, không cam kết cảm giác hay tiêu chuẩn kiến trúc thực.

Từ Start tới bàn Gốm theo đường gấp khúc qua (0,100,0) dài 1650+1500=3150 cm nếu lấy hai điểm đúng đường tâm. Thời gian 10,5 giây ở tốc độ không đổi 300 cm/s chỉ là phép chia tham khảo; không bao gồm tăng tốc, quay, đọc, thao tác hoặc lối cắt. Không dùng nó làm hạn hoàn thành của người chơi.

## 4. Dựng bộ tín hiệu mà không thay luật đi

### 4.1. Phân nhóm Essential và Enhanced

Tạo BP_WayfindingCues từ Actor, có SceneRoot. Component không tham gia collision và không tick. Hai nhóm trong cùng Blueprint được giữ bằng hai mảng SceneComponent: EssentialComponents và EnhancedComponents. Điền component thật vào mảng trong PrepareComponentLists bằng Make Array; không dựa vào việc tên bắt đầu bằng một tiền tố.

Essential gồm hai bảng cửa, hai bảng tại bàn và nền nhãn; đèn nền ngoài Cues luôn giữ nguyên. Enhanced gồm biển chỉ ngã ba, mã hình bổ sung, dải sàn và Spotlight nhấn. Những Actor sàn/tường và hai bàn không thuộc mảng nào: profile không được thay collision hoặc hình học đi.

Hàm ApplyProfile nhận E_CueProfile với đúng hai giá trị LabelsOnly, Layered. Với từng component Essential, gọi Set Visibility(true, Propagate to Children=true). Với Enhanced gọi Set Visibility(Profile==Layered, true). Spotlight được giữ là component riêng của Cues, đi qua cùng đường visibility. Sau đó lưu AppliedProfile và bProfileApplied=true. Không ẩn cả Cues vì sẽ mất Essential.

Đèn nền có thể đặt thành Actor bên ngoài Cues nhưng không được ẩn theo profile. Trong fixture này có đúng năm Point Light Movable ở (0,-1300,300), (0,-500,300), (-1000,100,300), (0,100,300), (1000,100,300). Chọn Intensity Units=Lumens, Intensity=1200, Attenuation Radius=1200, màu trắng, không animation. Đây là điểm khởi đầu để dựng; cần audit ảnh cuối. Nếu không đủ đọc, điều chỉnh cả hai profile và tăng LightingRevision, không chỉ cứu bản Layered.

### 4.2. Cửa và bàn truyền đạt danh tính

Hai cổng hình học đánh dấu đầu gallery, không có cánh cửa:

| Thành phần | Gallery Gốm | Gallery Dệt | Kích thước |
|---|---|---|---|
| Trụ dưới | (600,-250,150) | (-600,-250,150) | (40,60,300) |
| Trụ trên | (600,450,150) | (-600,450,150) | (40,60,300) |
| Lanh tô | (600,100,320) | (-600,100,320) | (40,760,40) |
| Mặt chữ cửa | (575,100,265), mặt hướng -X | (-575,100,265), mặt hướng +X | Chữ GỐM / DỆT |
| Bàn nền | (1700,100,65) | (-1700,100,65) | (100,240,130) |
| Mặt bảng bàn | (1640,100,170), hướng -X | (-1640,100,170), hướng +X | Tên + dòng thao tác |

Cổng vẫn cho đi giữa hai trụ, không nhầm size với extent. Hai bảng cửa và bảng bàn có ở cả hai profile. Bàn không chắn vùng đứng tại X=1500/-1500. Mặt chữ bàn đặt phía người đọc, không xuyên mesh bàn; thử từ cả hai phía để phát hiện chữ quay ngược.

Dùng TextRender với căn giữa, World Size ban đầu 42 cho tên cửa, 28 cho thao tác tại bàn. Dòng bàn Gốm: “GỐM — E để đọc và xác nhận”; Dệt: “DỆT — E để đọc thông tin”. Dùng font có đủ G, Ố, Ệ, mũi tên và ký tự mã hình. Không coi dấu ô vuông thiếu glyph là biểu tượng thiết kế.

Mỗi chữ có một mặt nền màu tối mờ, không bóng, nằm sau mặt chữ 2 cm. Chọn chữ sáng, không dựa vào màu nền đơn độc. Tên file asset font chưa được áp đặt: người dựng chọn font đã có quyền dùng và ghi FontAsset vào hồ sơ. Xem kiểm Unicode trên cả TextRender lẫn UMG; hai đường render chữ có thể dùng material/font khác nhau.

### 4.3. Biển ở điểm quyết định

Biển Enhanced tại (0,460,230), mặt -Y, nền (520,10,150), NoCollision. Hai dòng cỡ chữ bằng nhau:

```text
DỆT  | | |     ←
GỐM  ○ ○ ○     →
```

Từ hành lang nam nhìn +Y, đông ở bên phải. Biển không tự xoay theo camera; mặt sau không mang mũi tên đảo tùy tiện. Thêm bảng quay về tại (520,460,190), mặt -X: “Sảnh bắt đầu: quay lại hành lang giữa”. Nếu nó che biển đích từ Start, sửa revision và chụp lại.

Lặp vòng ở cửa/bàn Gốm, thanh ở Dệt. Kiểm glyph render thật; thiếu vòng thì thay bằng mesh ký hiệu đã audit đồng nhất, không để cửa một kiểu/bàn một kiểu. Mã hình không tự trở thành thông báo screen reader.

### 4.4. Dải sàn và đèn nhấn

Dải sàn Enhanced là các box mỏng NoCollision, mặt trên Z=0.8 cm, vật liệu matte. Không dùng Decal nếu chưa kiểm nó trên renderer đích. Ba đoạn nối thành một chữ L ngắn:

| Đoạn | Tâm | Kích thước đầy đủ |
|---|---|---|
| LeadA | (0,-400,0.4) | (30,800,0.8) |
| LeadB | (300,0,0.4) | (630,30,0.8) |
| LeadC | (610,50,0.4) | (30,130,0.8) |

LeadA đi tới vùng ngã ba, LeadB dẫn sang phải, LeadC kết thúc ngay sau cổng Gốm. Theo bảng, LeadA có Y từ -800 tới 0; LeadB có Y từ -15 tới 15; LeadC có Y từ -15 tới 115. Các đoạn nối có phần giao nhau và không cắt WallLowerEast hoặc hai trụ cổng theo tọa độ nguồn. Đây là kiểm số học của fixture, chưa chứng minh ảnh dễ hiểu. Đầu dải không kết thúc ở vật không tương tác như một vết nứt bí ẩn, cũng không kéo dài mãi dưới bàn. Kiểm điểm nối bằng top view và góc camera sàn để tránh hở mép hoặc z-fighting.

Màu dải đề xuất là xanh nhạt trầm, nhưng bản sao thang xám vẫn phải phân biệt nó bằng giá trị sáng và bề rộng. Không hứa dải này phù hợp với mọi dạng thị giác. Hình không có chữ vẫn có thể bị hiểu như đồ trang trí; bảng chỉ nhánh giữ vai trò định danh.

Spotlight Enhanced đặt (900,100,320), hướng xuống một điểm ở gần bảng bàn Gốm bằng Find Look At Rotation từ LightLocation tới (1550,100,120). Nhớ Spotlight chiếu theo hướng forward của component, kiểm cone trong Editor. Mobility=Movable, units=Lumens, Intensity ban đầu 700, Attenuation Radius=1000, Inner Cone=22 độ, Outer Cone=38 độ, Cast Shadows=false trong fixture này. Nó nhấn cả vùng đọc thay vì tạo chấm chói đúng trên chữ.

Không coi 700 lumen là mức đúng cho mọi cảnh. Nếu cần đổi, ghi giá trị mới, renderer, exposure và lý do. Đèn ở vị trí thấp hơn camera hoặc chiếu thẳng vào mắt tạo khó chịu khác với việc tín hiệu không nổi. Không thêm flicker, nhấp nháy, chuyển màu hay âm báo để “chắc chắn được chú ý”.

### 4.5. Giữ exposure và kiểm ảnh

Một Post Process Volume Unbound: Exposure Metering Mode=Manual, Apply Physical Camera Exposure=false, Exposure Compensation=0 làm baseline. Bật override cần thiết; camera/volume khác không được cạnh tranh. Ghi Local Exposure, Bloom, renderer, quality và resolution. Manual giúp giữ biến, không phải lựa chọn production bắt buộc.

Nếu quá sáng/tối, audit nguồn rồi chọn baseline mới cho cả hai profile. Không tắt tonemapper chỉ trong ảnh kiểm. Tại Start/Decision/trước hai cửa, kiểm chữ đủ dấu/cỡ, không crop/chói/phản chiếu, đèn không cháy chữ, cue không bị đồ trang trí che. Ảnh từ mốc là bằng chứng ảnh, không phải bằng chứng người mới đã đọc. Flag Visible không thay bước này.

## 5. Cấu trúc Blueprint và dữ liệu cần sở hữu

### 5.1. Các asset

| Asset | Trách nhiệm |
|---|---|
| L_MuseumWayfinding | Layout, các mốc và một instance manager/cues |
| BP_WayfindingCharacter | Character đi bộ an toàn, camera cố định cấu hình |
| BP_WayfindingPC | Nhận input, tạo đúng một HUD, chuyển ý định tới manager |
| BP_WayfindingManager | Chốt fixture, mở/đóng lượt, đọc vị trí, report |
| BP_WayfindingCues | Bật/tắt Enhanced và xác nhận profile đã áp dụng |
| WBP_Wayfinding | Chỉ nhận snapshot text, không sửa trial hoặc Actor |
| E_CueProfile | LabelsOnly, Layered |
| E_RunState | Uninitialized, Ready, Running, Closed, Error |
| E_Region | South, Junction, East, West, Outside |

Tất cả trong một level Standalone, không replication, không streaming, không save game. Cần biết tạo Blueprint Function, Custom Event, Struct, Enum, Array, Branch, ForEachLoop và TimerHandle. Không cần AI hoặc camera tự chuyển hướng.

Tạo Struct S_WayfindingSample:

```text
RunId: Integer
Sequence: Integer
Elapsed: Float
Position: Vector
Region: E_Region
Segment2D: Float
SampledLength2D: Float
Kind: Name
```

Sequence tăng cho từng sample đã lưu, không phải số frame hoặc số lần người chơi quyết định. Position là GetActorLocation của Character center; XY được dùng cho vùng và khoảng cách. Giới hạn Z xác nhận center còn trong biên scene, không suy góc nhìn từ nó.

Manager có các biến:

```text
CuesRef: BP_WayfindingCues reference, Instance Editable
StartRef, GoalRef, OtherRef: Actor reference, Instance Editable
PCRef: BP_WayfindingPC reference
WalkerRef: BP_WayfindingCharacter reference
Profile: E_CueProfile, Instance Editable
AppliedProfile: E_CueProfile
SceneRevision: String = "WF-R01"
LightingRevision: String = "LIGHT-R01"
RunLabel: String, Instance Editable
State: E_RunState = Uninitialized
RunId: Integer = 0
Samples: Array<S_WayfindingSample>
SampleCapacity: Integer = 1000
SamplePeriod: Float = 0.2
MaxSampleGap: Float = 0.6
CaptureWindow: Float = 180.0
SampleTimer: TimerHandle
StartTime, LastSampleTime: Float
LastPosition: Vector
Sequence: Integer
SampledLength2D: Float
LastRegion: E_Region
FirstSide: Name = None
bUsedHelp: Boolean = false
HelpCount: Integer = 0
WrongDeskReads: Integer = 0
bFinalized: Boolean = false
TerminalReason: Name = None
ViewSerial: Integer = 0
```

Đặt ba Actor mốc SceneComponent-only tại Start/Goal/Other đúng bảng, rotation/scale không dùng làm bán kính. Không dùng Get All Actors of Class lặp trên Tick. PC được đăng ký vào Manager bằng reference rõ ràng, Manager chỉ giữ một PC và một Walker đã xác nhận sở hữu hai chiều.

### 5.2. Quyền sở hữu và giới hạn thay đổi

Manager không sở hữu Character do GameMode spawn, không destroy Cues hoặc mốc level. PC sở hữu HUD; khi PC kết thúc phải Remove From Parent HUD của nó, không xóa mọi widget trong viewport. Manager chỉ clear timer do nó tạo và bỏ reference đăng ký, không disable input toàn ứng dụng.

RequestProfileChange chỉ nhận khi State=Uninitialized và chưa bProfileApplied; lúc khác trả PROFILE_LOCKED, không đổi biến hoặc component. Profile chốt trước Ready. Trong Running không hot-swap profile, ánh sáng hoặc font. Nếu người dựng muốn một ca âm đổi profile, gọi hàm RequestProfileChange nhận giá trị mới để xác minh guard từ chối. Sửa trực tiếp biến qua debugger vượt hợp đồng của fixture; phát hiện AppliedProfile lệch thì đóng Error, không tự sửa lại rồi bỏ qua dữ liệu bẩn.

### 5.3. Bất biến

1. Một instance Manager, một PC, một Walker, một Cues.
2. Mỗi phiên chạy chỉ mở một Run; Closed không tự trở lại Ready.
3. Samples chưa đầy mới được Add; không ghi đè hàng cũ để giữ bảng trông đủ.
4. Mọi mẫu được chụp ở Now thật, không chèn hàng giả cho các mốc timer bị bỏ lỡ.
5. FirstSide chỉ ghi lần đầu vị trí vào East hoặc West; không sửa khi người chơi quay lại.
6. GoalAccepted chỉ từ một lần E hợp lệ tại GoalRef, không từ timer hoặc overlap cũ.
7. Report không suy thời gian nhìn, nguyên nhân chọn nhánh hoặc mức hiểu của người chơi.
8. Không giữ hướng dẫn H đã bật như một lượt “không trợ giúp”.

Những bất biến này làm hồ sơ giải thích được. Chúng không biến một thử nghiệm nhỏ thành nghiên cứu có kết luận tổng quát.

## 6. Khởi tạo để lỗi nguồn không thành lỗi người chơi

### 6.1. Character, GameMode và input

Tạo GameMode Blueprint GM_Wayfinding, Default Pawn Class=BP_WayfindingCharacter, Player Controller Class=BP_WayfindingPC; đặt override đó trong World Settings của map. Đây là cách tránh chạy nhầm Pawn từ map mẫu. Chỉ dùng Character đi bộ và camera, không mang asset hay hành vi khác từ template.

BP_WayfindingCharacter có Capsule làm root và Camera gắn với capsule; camera local Z=72 khi capsule half height=88, nên tâm nhìn xấp xỉ 160 cm trên sàn sau khi đứng ổn định. Camera Use Pawn Control Rotation=true, Character Use Controller Rotation Yaw=true. Character Movement Orient Rotation to Movement=false để hướng nhìn không tự quay theo vận tốc.

Nếu project dùng input legacy cho bài thử riêng, tạo Axis Mapping MoveForward=W(+1)/S(-1), MoveRight=D(+1)/A(-1), LookYaw=MouseX(+1), LookPitch=MouseY(-1). Trong Character:

```text
InputAxis MoveForward:
    Add Movement Input(Get Control Rotation -> chỉ lấy Yaw
                       -> Get Forward Vector, AxisValue)

InputAxis MoveRight:
    Add Movement Input(Get Control Rotation -> chỉ lấy Yaw
                       -> Get Right Vector, AxisValue)

InputAxis LookYaw: Add Controller Yaw Input(AxisValue)
InputAxis LookPitch: Add Controller Pitch Input(AxisValue)
```

Không nối trùng cùng phím ở cả legacy và Enhanced Input. Với project đã dùng Enhanced Input, tạo bốn Input Action tương đương trong Mapping Context riêng rồi kiểm lại cùng quy ước; không bật thêm legacy để “chắc chắn nhận”. Mục tiêu của artifact là bốn ý định tương đương, không phụ thuộc một template cụ thể.

BP_WayfindingPC nhận Pressed, không xử lý Held lặp cho Enter/E/H/R. Input Mode Game Only, Show Mouse Cursor=false. HUD chỉ hiện text nên không giành focus phím. Enter gọi RequestStart, E gọi RequestRead, H gọi RequestHelpToggle, R gọi RequestStop. Không lấy Space làm Start vì Character có thể còn binding Jump chưa gỡ.

### 6.2. TrySetup của PC

PC có bPCBegun=false, bSetupAttempted=false, ManagerRef, HUDRef. BeginPlay đặt bPCBegun=true, gọi TrySetup. OnPossess gọi TrySetup khi đã BeginPlay; nếu đã setup và Pawn đổi thì báo ContextLost, không tự mở phiên mới.

TrySetup return nếu chưa BeginPlay/đã thử. Cast GetPawn sang Character; nếu chưa có thì chờ OnPossess gọi lại, không timer chờ vô hạn. Có Pawn mới đặt bSetupAttempted=true, Create Widget WBP_Wayfinding OwningPlayer=self, lưu HUDRef. Null thì log SETUP_HUD_FAILED và return.

Add To Viewport đúng một HUD, InputMode GameOnly. Get All Actors Of Class Manager một lần: Length phải bằng 1, sai thì HUD báo cảnh chưa sẵn sàng, không chọn phần tử đầu. Lưu ManagerRef rồi RegisterContext(self,Pawn); render snapshot hoặc reason từ chối. HUD có trước Register nên nhận được phản hồi.

Không dựa vào thứ tự BeginPlay giữa Actor; Manager và Cues chỉ khởi tạo qua các hàm explicit dưới đây. GameMode sai/không Pawn là lỗi setup, không là người chơi hết giờ.

### 6.3. ValidateFixture và RegisterContext

RegisterContext nhận CandidatePC/Walker, chỉ chạy khi State=Uninitialized. Kiểm refs valid, PC local và sở hữu hai chiều: PC.GetPawn==Walker, Walker.GetController==PC. SceneRevision/LightingRevision/RunLabel không rỗng.

Register gọi Cues.PrepareComponentLists trước ValidateFixture, không chờ BeginPlay của Cues. ValidateFixture trả OutValid/OutReason bằng Branch rồi Return sớm, không ghi đè lý do:

- Cues và ba mốc valid, cùng world, mốc khác nhau và đúng vị trí bảng với Distance≤1 cm; không tự snap.
- Hai mảng Essential/Enhanced không null/trùng, không chứa geometry/capsule; enum profile hợp lệ.
- bSourceAuditConfirmed=true gắn với hồ sơ revision. Getter không chứng minh font, geometry hay ảnh đã audit.
- SamplePeriod=0.2, MaxSampleGap=0.6, CaptureWindow=180, SampleCapacity=1000; sai thì từ chối, không clamp để che ca âm.
- Audit Character/camera/input/map đúng baseline trước so sánh; thay cấu hình cần revision mới.

Gọi Cues.ApplyProfile(Profile), đọc bProfileApplied/AppliedProfile và visibility từng component. Không khớp trả PROFILE_APPLY_FAILED; khớp chỉ chứng minh flag, không chứng minh ảnh. Thành công lưu PCRef/WalkerRef/AppliedProfile, State=Ready, TerminalReason=None, clear Samples và handle timer riêng nếu còn; PublishView “Về ô bắt đầu, Enter để mở lượt”.

Thất bại đặt Error với reason, không timer. Không sửa input toàn cục hoặc geometry. Người dựng sửa nguồn và mở phiên mới. Manager/Cues không reset cấu hình trong BeginPlay; Register là đường khởi tạo duy nhất.

### 6.4. Kiểm vị trí chung

ReadPosition kiểm IsValid Walker/PC và đúng hai chiều sở hữu; trả Position=Walker.GetActorLocation một lần. Trước khi dùng số, kiểm không NaN, không vô hạn bằng Is Finite cho X/Y/Z, và center Z trong [70,130]. Range Z là giới hạn fixture đứng sàn, không phải phát hiện sinh học hay tư thế người dùng.

IsInPlayArea xét hợp hai hình chữ nhật South và Cross theo bảng, có biên inclusive. Nếu center đi ngoài chúng quá 5 cm, đóng Error OUTSIDE_FIXTURE. Dung sai 5 cm chỉ cho kiểm số; collision vẫn chịu trách nhiệm giữ đường đi. Không dùng vùng telemetry vô hình để giật nhân vật về vị trí trong lúc khảo sát.

ClassifyRegion cho các điểm trong play area theo thứ tự:

```text
if Y < -300: South
else if X > 600: East
else if X < -600: West
else: Junction
```

Vì nhánh đầu đã lọc South, điểm (700,-500) không trở thành East hợp lệ: IsInPlayArea đã từ chối nó. Các đường X=600/-600 thuộc Junction, Y=-300 thuộc thanh ngang. Dùng quy tắc này đồng nhất ở sample và báo cáo, tránh một điểm biên có hai danh tính.

## 7. Mở lượt, lấy mẫu hữu hạn và giữ danh tính

### 7.1. GuardCaller

Mọi Request từ PC gọi GuardCaller trước: CandidatePC==PCRef, IsValid refs, đúng possession hai chiều. Sai caller chỉ bị từ chối và log REQUEST_REJECTED; không được dọn trial của người khác. Nếu chính context đã đăng ký bị mất, gọi CloseRun với ContextLost theo trạng thái, không cố lấy Pawn đầu tiên khác để tiếp tục.

Không truyền RunId từ HUD để HUD chọn sửa lượt. Manager tự tạo RunId. Snapshot UI chỉ chứa text, profile, state và số liệu cho phép; widget không nắm reference mốc hoặc quyền ApplyProfile.

### 7.2. RequestStart

Chỉ nhận khi State=Ready và caller đúng. Đọc Position mới, kiểm IsInPlayArea, Z và khoảng cách XY tới StartRef≤150 cm. Kiểm Yaw sai khác nhỏ nhất với 90 độ ≤15 độ và Pitch sai khác với 0 ≤15 độ qua Get Control Rotation. Nếu không đạt, giữ Ready và nêu “Đứng trong ô bắt đầu, nhìn về hành lang”. Ngưỡng này chỉ chuẩn hóa hướng đầu lượt, không đo ánh mắt.

Khi nhận Start:

```text
RunId += 1
State = Running
bFinalized = false
TerminalReason = None
Samples.Clear
Sequence = 0
SampledLength2D = 0
FirstSide = None
bUsedHelp = false
HelpCount = 0
WrongDeskReads = 0
StartTime = Get Game Time in Seconds
LastSampleTime = StartTime
LastPosition = Position đã đọc
LastRegion = ClassifyRegion(Position)
AppendInitialSample(RunId, Sequence=1, Elapsed=0,
                    Position, LastRegion, Segment2D=0, Kind=Start)
Set Timer by Event: SampleNow, Time=0.2, Looping=true
lưu ReturnValue vào SampleTimer
PublishView
```

AppendInitialSample chỉ thêm đúng một hàng và đặt Sequence=1. Một lần Enter thứ hai trong Running trả ALREADY_RUNNING, không reset thời gian hoặc mẫu. Một lần Enter khi Closed trả RUN_CLOSED_USE_NEW_SESSION. Dùng phiên mới để so profile thay vì reset tại chỗ rồi bỏ qua ảnh hưởng đã học đường.

Timer dùng [Set Timer by Event, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_SetTimerDelegate?application_version=5.5). Nếu node có Max Once Per Frame, bật true. Không giả định timer chính xác 0,2 giây; dùng Now đọc thực và kiểm khoảng cách thời gian. Không tăng Elapsed bằng hằng số 0,2 mỗi callback.

### 7.3. SampleNow và CaptureAt

Tạo custom event SampleNow không tham số. Nó return ngay nếu State khác Running hoặc bFinalized=true. Lấy Now từ Get Game Time in Seconds rồi gọi CaptureAt(Now, Kind=Periodic).

CaptureAt là function có OutValid/OutReason. Nó không tự gọi CloseRun để tránh vòng gọi đệ quy; caller quyết định đóng khi function trả lỗi. Các bước:

1. Xác minh context, CuesRef và AppliedProfile còn khớp Profile đã chốt; không áp lại profile trong lúc lấy mẫu.
2. Đọc Position mới và kiểm finite, Z, play area.
3. Tính Gap=Now-LastSampleTime. Nếu Gap<0 thì invalid CLOCK_REVERSED; nếu Gap>0.6 thì invalid SAMPLE_GAP. Trường hợp Gap=0 được phép cho sample sự kiện cùng frame.
4. Nếu Samples.Length≥1000, trả BUFFER_FULL trước Add, không xóa hàng đầu.
5. Tính Segment2D=VectorLengthXY(Position-LastPosition); nếu Gap>0 và Segment2D/Gap>600 cm/s thì trả POSITION_DISCONTINUITY. Đây là guard dataset cho fixture không teleport, không phải công cụ đo tốc độ tối đa của Character nói chung.
6. ClassifyRegion. Sequence+=1; SampledLength2D+=Segment2D; Make Struct với Elapsed=Now-StartTime rồi Add.
7. Nếu FirstSide=None và Region là East/West, lưu FirstSide cùng Elapsed tại sample này; log FIRST_SIDE. Nếu Region khác LastRegion, log REGION_CHANGE.
8. Cập nhật LastPosition, LastSampleTime, LastRegion. Trả valid.

SampleNow nhận invalid thì CloseRun(Reason, StateTarget=Error, bTakeFinalSample=false). Nếu valid và Now-StartTime≥180 thì CloseRun(CAPTURE_WINDOW_ENDED, Closed, false); đó là hết cửa sổ, không thông báo thất bại mục tiêu. Nếu chưa hết, PublishView.

Không có vòng For để “bù” các mẫu 0,2 giây đã lỡ. Một callback sau 0,7 giây không được tạo ba dòng cùng Position rồi gọi đó là quỹ đạo thật. Số đoạn thẳng lấy mẫu thường thấp hơn quãng đường thật khi đường đi uốn, nên trường báo cáo tên **SampledLength2D**, không ActualDistance.

### 7.4. Sự kiện cùng frame và report

E/H/R dùng CaptureAt(Now,Kind) giữa các callback timer. Gap=0 cho phép sample cùng vị trí; nếu Position đổi quá 1 cm khi Gap=0 thì invalid POSITION_DISCONTINUITY, không chia cho 0. Với Gap>0 dùng guard tốc độ ở trên. Now/LastSampleTime cùng loại số và cùng Game Time.

FormatSample dùng Format Text, Print String với Print to Log=true, không spam màn hình. Luôn có RunId, Sequence, Elapsed thật, Position, Region, Segment2D, SampledLength2D và Kind. Terminal có Profile/Reason/Elapsed/FirstSide/HelpUsed. Đây là schema, không có log engine đã chạy; trường chưa quan sát in NOT OBSERVED. Không ghép số ví dụ thành kết quả.

## 8. Đọc bàn, trợ giúp và đóng phiên

### 8.1. RequestRead

Chỉ nhận ở Running và caller đúng. Đọc Now, nếu cửa sổ đã hết thì CloseRun(CAPTURE_WINDOW_ENDED, Closed, true) rồi return; không cho E sau hạn biến lượt đã hết thành GoalConfirmed. Gọi CaptureAt(Now, Read); invalid dẫn Error và return.

Từ Position của sample vừa thêm, tính khoảng cách XY tới GoalRef và OtherRef, yêu cầu center Z hợp lệ như trước. Một bàn được coi là gần khi Distance≤180 cm. Tạo hai bool NearGoal/NearOther:

- Cả hai false: PublishView với “Chưa ở bàn giới thiệu; hãy tới gần bảng E”, giữ Running.
- Cả hai true: CloseRun(AMBIGUOUS_DESKS, Error, false); nguồn đã trái khoảng cách fixture, không ưu tiên bàn đích để che lỗi.
- Chỉ Other: WrongDeskReads+=1, log READ_OTHER và hiện “Đây là phòng Dệt. Bạn có thể quay lại ngã ba để tới Gốm”, giữ Running. Không trừ điểm, không teleport hoặc khóa cửa.
- Chỉ Goal: log READ_GOAL; CloseRun(GOAL_CONFIRMED, Closed, false).

E không cần raycast vào chữ trong bản mẫu; đứng gần đúng bàn là hợp đồng đã nêu. Vì không kiểm hướng nhìn tại bàn, không được tuyên bố người chơi đã đọc tấm bảng. Phản hồi UI chỉ xác nhận họ gửi E gần bàn Gốm.

### 8.2. RequestHelpToggle

H là hỗ trợ do người chơi chủ động, không chờ họ “thất bại”. Trong Running, guard caller, kiểm thời hạn và CaptureAt(Now, Help) như RequestRead. Toggle bHelpVisible; khi từ false sang true, HelpCount+=1 và bUsedHelp=true vĩnh viễn cho lượt. Tắt H không xóa dấu đã dùng trợ giúp.

Help text: “Gốm ở nhánh đông. Từ hành lang bắt đầu đi tới ngã ba, rẽ phải; tìm tên GỐM và ba vòng. Bạn có thể quay lại bất kỳ lúc nào.” Không dùng chỉ “đi theo màu xanh”. Khi đã quay camera, phải đọc câu theo hệ quy chiếu đã nói là từ hành lang bắt đầu, không giả định “phải” luôn là phía phải hiện tại.

HUD luôn giữ dòng “H: hướng dẫn bằng chữ”, không tự ẩn cho bản LabelsOnly. H là một yếu tố trợ giúp làm khác mức thông tin; hồ sơ có bUsedHelp/HelpCount để không gộp lượt có H với lượt không H. Bản mẫu vẫn chưa có hướng dẫn phi thị giác hoàn chỉnh.

### 8.3. CloseRun và terminal duy nhất

CloseRun nhận Reason, TargetState (Closed hoặc Error), bTakeFinalSample. Nếu State không Running hoặc bFinalized=true thì return, không in terminal lần hai. Nếu cần final sample, gọi CaptureAt một lần; nếu function invalid thì dùng lý do kỹ thuật ấy, TargetState=Error, không gọi lại CloseRun từ CaptureAt.

Sau đó theo thứ tự:

```text
bFinalized = true
State = TargetState
TerminalReason = Reason
Clear and Invalidate Timer by Handle(SampleTimer)
bHelpVisible = false
tính TerminalElapsed từ Now hợp lệ của lần đóng
PrintTerminal đúng một lần
PublishView một snapshot terminal
```

Đóng state trước khi dọn timer giúp callback khác trong cùng luồng game thread thấy lượt đã đóng. Không bảo đảm thứ tự input/timer giữa mọi frame giống nhau, vì vậy các guard đều kiểm state chứ không dựa vào thứ tự mong muốn.

RequestStop từ R chỉ đóng Running với USER_STOPPED, Closed, final sample=true. Ở Ready, R chỉ hiện “Lượt chưa mở”; không tạo terminal cho một lượt không tồn tại. Error setup không có RunId hợp lệ và được log SETUP_REJECTED riêng.

ContextLost từ PC OnUnPossess hoặc reference invalid đóng Error khi Running, không lấy sample nếu không còn Walker hợp lệ. Manager EndPlay clear timer, đặt state Closed nếu còn Running và ghi ENDPLAY_INTERRUPTED một lần bằng dữ liệu cuối đã có; không gọi widget đã bị destroy. PC EndPlay bỏ reference manager và Remove From Parent riêng HUDRef. Không khôi phục hay phá cấu hình scene bên ngoài quyền sở hữu.

## 9. HUD, hồ sơ và tích hợp đầu-cuối

### 9.1. WBP_Wayfinding chỉ nhận snapshot

Canvas có Border tối mờ góc trên trái margin 32, VerticalBox chứa GoalText/StateText/HelpText/ControlsText. GoalText nêu nhiệm vụ; ControlsText luôn có Enter/E/H/R/WASD. Không che tâm nhìn/biển. Font size UI khởi đầu 24 ở 1920×1080, wrap text; thử 1280×720 và scale chữ lớn. WorldSize và UI font size là hai đơn vị khác, không tự suy đọc được.

RenderSnapshot nhận bốn Text/State/ViewSerial; bỏ serial cũ hơn LastViewSerial, Set Text đủ mọi field, xóa HelpText khi tắt. Không binding Actor/khoảng cách trong widget. PC.DeliverView chỉ render trên HUDRef valid; Manager.PublishView tăng ViewSerial và dựng toàn bộ snapshot. Closed phân biệt đích/Stop/hết cửa sổ; Error nói phiên không hợp lệ, không đổ lỗi người chơi.

Bổ sung manager bHelpVisible=false, FirstSideElapsed=-1, TerminalElapsed=-1, bSourceAuditConfirmed=false. Thời gian sentinel -1 format thành NOT OBSERVED. Audit bool cần hồ sơ thực, không bật chỉ để bỏ thông báo.

### 9.2. Thiết kế và tích hợp

| Quyết định | Lý do / đánh đổi |
|---|---|
| Cùng geometry và luật | Giữ đường đi chung; gói Layered không tách riêng từng cue |
| Nhãn bắt buộc luôn có | LabelsOnly vẫn có thông tin định danh |
| Một Run mỗi phiên | Dễ tách dataset, nhưng không xóa việc con người đã học map |
| Manager quyết định, PC input, HUD render | Một nguồn state/terminal; cần guard khi mất context |
| Timestamp thật và buffer hữu hạn | Không giả quỹ đạo liên tục; gap lớn đóng lỗi |
| H tự nguyện, ghi lịch sử | Không giữ người dùng mắc kẹt; phải tách lượt có hỗ trợ |

Đường bàn giao: audit nguồn → ApplyProfile → Register → Ready → Start → sample/action → terminal → hồ sơ. Thiếu reference dừng trước Ready; profile lệch Error; callback sau Closed không tạo terminal mới. Phải lần theo được graph và report, không chỉ ảnh map.

Tích hợp theo thứ tự: dựng geometry/collision/cổng/bàn; tạo Cues và kiểm mảng/profile; đặt ba mốc/gán manager/revision; tạo enum/struct/Character/PC/HUD; compile từng Blueprint và ghi lỗi node/pin nếu có. World Settings dùng đúng GM, một PlayerStart/manager/cues. Kiểm view đầu rồi chụp các mốc với exposure/resolution/profile. Chạy ma trận kỹ thuật trước, phục hồi sau ca âm; sau đó mới quan sát người mới có đồng ý.

Mọi bước có chữ “chạy” là việc phải thực hiện, không phải xác nhận đã làm. Hiện không có log runtime hoặc playtest.

### 9.3. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 4–9 triển khai cùng một Museum Wayfinding Lab: nguồn và cue → áp profile → đăng ký context → mở lượt → lấy mẫu/nhận action → đóng → báo cáo. Người nhận cần dựng được cả đường ấy từ bảng tọa độ, component và graph, không chỉ một ảnh đẹp tại Decision. Sáu lựa chọn ở mục 9.2 phải có dấu vết tương ứng: geometry chung trong revision, nhãn bắt buộc trong mảng Essential, một RunId trong phiên, đúng owner của snapshot, timestamp thực và lịch sử H không bị xóa.

| Cổng | Bằng chứng cần đối chiếu | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Layout/collision, mốc, bộ từ vựng cue, font và revision đúng bảng | Sửa nguồn trước mở phiên; không lấy visibility flag thay audit ảnh |
| Profile và context | Essential/Enhanced đúng nhóm, ApplyProfile đọc lại khớp; PC–Walker–Manager sở hữu đúng | Giữ SetupRejected/Error và reason; không chọn một Actor bất kỳ để tiếp tục |
| Mở lượt | Start được nhận đúng vị trí/hướng, một RunId và mẫu đầu cùng StartTime | REJECT không là một lượt mới; không nhập số đo mặc định cho lượt chưa mở |
| Quan sát | Các sample cùng RunId, thời gian/gap/buffer hợp lệ; action dùng Position mới | Giữ lỗi dataset cùng dữ liệu đã có; không bù mẫu hoặc suy gaze từ vùng |
| Kết thúc | Một terminal, Reason/Elapsed/HelpUsed còn nghĩa gốc và timer sở hữu được dọn | Phân biệt Stop, hết cửa sổ, lỗi và xác nhận bàn; chưa chạy thì NOT RUN |
| Chuyển giao | Graph, ảnh kiểm, report và ghi chú cùng revision/profile; Unknowns còn rõ | Tách cổng kỹ thuật, ảnh và mức hiểu; thiếu bằng chứng thì chưa kết luận phần ấy |

**Ngoại lệ điển hình:** W09 đọc lại đúng mọi flag nhưng ảnh tại Decision bị chói và dấu tiếng Việt bị cắt. Chỉ cổng áp profile đã có bằng chứng; cổng ảnh chưa đạt, không gán lỗi cho người chọn nhánh khác hoặc tự tăng Spotlight riêng ở Layered. Giữ ảnh cùng metadata, sửa font/nền hoặc baseline ánh sáng cho cả hai profile theo giả thuyết đã chọn, tăng revision và audit lại.

Một hàng FirstSide=East cũng không thay cổng hiểu thông tin. Chỉ sau quan sát tự nguyện và câu hỏi không dẫn dắt mới có thêm dữ kiện về lý do lựa chọn; ngay cả khi ấy, một vài lời giải thích vẫn không chứng minh tác dụng riêng của từng cue hay hỗ trợ mọi nhu cầu tiếp cận. Không có phiên quan sát thực tế nào được thực hiện trong bài.

## 10. Nghiệm thu kỹ thuật và quan sát người chơi

### 10.1. Ma trận kỹ thuật

Mỗi ca dùng phiên mới trừ khi ghi rõ chuỗi. Mọi kết quả thực nghiệm bên dưới là **NOT RUN**. Expected là tiêu chí để kiểm, không phải Observed.

| Mã | Thiết lập / thao tác | Expected |
|---|---|---|
| W01 | Baseline Layered, chưa Enter | Ready; HUD/mục tiêu đúng; timer chưa chạy |
| W02 | Enter đúng Start/hướng | Một RunId, sample Start, Running |
| W03 | Enter lặp khi Running | ALREADY_RUNNING; thời gian/mẫu không reset |
| W04 | Enter từ ngã ba | Từ chối, Ready; không tăng RunId |
| W05 | Đi qua Junction sang East | FirstSide=East chỉ một lần; không tự hoàn thành |
| W06 | E cách Goal đúng 180 cm rồi 180,1 cm | Ca đầu nhận, ca sau chưa ở bàn; đo từ vị trí đọc thật |
| W07 | E gần Dệt rồi tới Gốm | READ_OTHER trung tính, tiếp tục; sau đó một terminal đích |
| W08 | Bật H rồi tắt H | HelpCount tăng một; bUsedHelp vẫn true |
| W09 | LabelsOnly | Essential visible; Enhanced tắt; bàn/collision/luật không đổi |
| W10 | Thiếu GoalRef trước Register | SetupRejected; không Ready, không timer |
| W11 | Hai manager trong map | PC từ chối count, không chọn instance đầu |
| W12 | Sample gap vượt 0,6 giây bằng ca kỹ thuật | Error SAMPLE_GAP; không bù mẫu giả |
| W13 | Buffer nhỏ hơn điều kiện hợp đồng | SetupRejected; không mở lượt để ghi tràn |
| W14 | Context mất khi Running | Error một lần, timer dọn, không mượn Pawn khác |
| W15 | R rồi chờ callback timer / Enter / E | Một terminal USER_STOPPED; không mở lại |
| W16 | Cửa sổ hết trước E | Closed do giới hạn, không đổi thành GoalConfirmed |
| W17 | Đổi Profile qua request trong Running | Từ chối; AppliedProfile và scene không đổi |
| W18 | Kết thúc PIE giữa lượt | ENDPLAY_INTERRUPTED nếu còn context log; tài nguyên sở hữu dọn |

W06 dùng dữ kiện vị trí kiểm soát trong lượt kỹ thuật riêng; không teleport giữa phiên quan sát người mới. W12 chỉ kiểm bảo vệ dataset, không cố làm máy người dùng đứng hình để tạo lỗi. Có thể kiểm nhánh bằng đưa input mô phỏng vào function kiểm Gap; đó là kiểm logic, không phải bằng chứng runtime có stall.

Hàng ảnh có bộ ca riêng: đủ dấu tiếng Việt ở hai renderer chữ; không chữ bị clip ở hai resolution; tên cửa đọc được từ bốn mốc; profile không che lối; ảnh thang xám vẫn có chữ và hình giúp phân biệt. Chỉ ghi PASS khi có ảnh/quan sát tương ứng, không dùng W09 visibility flags thay nghiệm thu ảnh.

### 10.2. Bản ghi tối thiểu

```text
RunLabel / RunId / EngineVersion / BuildMode / Map / SceneRevision
Profile / LightingRevision / FontAsset / InputMappingRevision
Resolution / FOV / ViewHeight / Exposure / Renderer / Quality
TechnicalStatus / TerminalReason / TerminalElapsed
FirstSide / FirstSideElapsed / SampledLength2D / SampleCount
HelpUsed / HelpCount / WrongDeskReads
ObservedDescription / ParticipantExplanation / Unknowns / EvidenceRef
```

Nếu chưa chạy, giữ TechnicalStatus=NOT RUN, các trường quan sát NOT OBSERVED. Không mặc định FirstSide=East vì đó là nhánh đích. Report thiếu metadata không được ghép vào bảng so profile như thể cùng điều kiện.

Không thu video/giọng nói hoặc đặc điểm cá nhân để bài chạy được. Nếu nghiên cứu tiếp cần ghi hình, người triển khai phải xin phép riêng và xác định lưu ở đâu; nó không tự được bao hàm trong việc kiểm Blueprint.

### 10.3. Quan sát mà không nhắc đáp án

Cho người tham gia đã đồng ý làm quen đi/nhìn/Enter/E/H/R ở nơi không lộ ngã rẽ, rồi đọc cùng một câu mục tiêu. Không nhắc “để ý đèn bên phải”. Cho phép dừng hoặc dùng H bất kỳ lúc nào. Ghi hành vi thấy được, không ghi nguyên nhân suy đoán.

Sau lượt hỏi “Bạn dựa vào đâu để chọn nhánh?”, “Có chỗ nào tưởng đi được nhưng không đi được?”, “Bạn nghĩ E vừa xác nhận điều gì?”. Không hỏi theo kiểu buộc khen biển hoặc chê ánh sáng. Một người đi lần hai đã học map; nhanh hơn chưa chứng minh profile tốt hơn. Ghi thứ tự/kinh nghiệm và giới hạn, không công bố phần trăm cải thiện tổng quát từ vài lượt.

### 10.4. Giới hạn tiếp cận

Bản mẫu có chữ/hình/màu phụ, H và không nhấp nháy, nhưng chưa hỗ trợ mọi nhu cầu. [Blind Accessibility Features Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blind-accessibility-features-overview-in-unreal-engine?application_version=5.6) giới thiệu TTS/screen reader và giới hạn theo tài liệu. Fixture chưa tích hợp hoặc kiểm đường phi thị giác. TextBlock tiếng Việt không chứng minh phát âm, focus hoặc khám phá không gian đã phù hợp.

Kiểm chữ ở khoảng cách/resolution thật, tăng cỡ chữ hoặc hỗ trợ HUD khi cần; không cứu bằng Bloom. Nếu cần trải nghiệm phi thị giác, thiết kế cả nhiệm vụ/định hướng/trạng thái/input và kiểm với nhu cầu thật; ghi giới hạn hiện tại thay vì tự dán nhãn “accessible”.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa / đối chiếu |
|---|---|---|
| Người chơi tới ngã ba mới thấy biển sau lưng | Đặt cue sau quyết định, khiến họ phải quay để có thông tin | Kiểm từ Start tới trước Junction, chuyển cue tới trước lựa chọn và chụp lại |
| Nhìn sáng nhưng chữ không đọc được | Exposure, Bloom hoặc nền bóng làm mất nét, nổi bật không đồng nghĩa dễ đọc | Audit ảnh cuối, giảm chói/sửa nền/font, giữ exposure giữa profile |
| Mọi cửa đều có ba vòng | Mã hình bị dùng như trang trí, mất danh tính và gây nhầm phòng | Dành riêng mã, audit cửa/biển/bàn cùng bảng từ vựng |
| Dải sàn dẫn thẳng vào vách | Đường thị giác hứa lối đi nhưng collision khác, khiến tín hiệu chỉ đường dẫn tới nơi không thể qua | Đối chiếu khoảng XY với mặt trong tường/trụ, sửa bố cục hoặc hướng dải rồi kiểm từ camera thật; không thêm tường vô hình để ép luật |
| LabelsOnly thành cảnh không thể biết Gốm ở đâu | Ẩn Essential cùng Enhanced, làm phép so mất ý nghĩa | Tách mảng, giữ tên phòng và mục tiêu ở cả hai profile |
| H tắt rồi báo lượt không trợ giúp | Gán bUsedHelp theo visibility hiện tại làm xóa lịch sử, khiến lượt có thêm thông tin bị gộp sai với lượt không H | Latch bUsedHelp=true sau lần bật đầu; W08 kiểm cả lúc tắt và đối chiếu terminal |
| Report gọi EnterEast là “đã nhìn biển” | Dùng vị trí thay nhận thức, kết luận vượt bằng chứng | Đổi tên field và thu giải thích sau lượt riêng |
| SampledLength trông ngắn bất thường | Đo các dây cung thưa, thiếu đoạn hoặc có gap, không phải quãng đường liên tục | Kiểm timestamp/Gap, giữ tên sampled và Error khi vượt hợp đồng |
| Hai terminal sau khi bấm R gần lúc hết giờ | State vẫn Running ở đường xử lý khác nên cùng RunId có thể nhận hai kết luận cuối mâu thuẫn | Đặt bFinalized/State trước cleanup; kiểm W15/W16 và callback sau đóng, chỉ một terminal cho RunId |
| Tiếng Việt thành ô vuông hoặc dấu bị cắt | Font/glyph/material hoặc wrap khác giữa UI và world làm mất danh tính cue dù dữ liệu text đúng | Kiểm chuỗi đầy đủ ở kích thước/resolution thật, thay font hợp lệ và thử cả hai renderer, giữ ảnh trước/sau |
| Hướng dẫn “rẽ phải” sai sau khi quay về | Không nêu hệ quy chiếu, câu chữ phụ thuộc góc đầu | Ghi từ hành lang bắt đầu/nhánh đông, dùng landmark và tên |
| Hệ thống báo setup đúng nhưng ảnh sai | Validation chỉ kiểm reference/flag, người dựng dùng nó thay audit render | Giữ cổng ảnh riêng với metadata và bằng chứng thực |

Mỗi dòng là hướng điều tra, không khẳng định đã xác định nguyên nhân ở một project cụ thể. Thay một yếu tố mỗi revision, phục hồi baseline trước ca kế tiếp và giữ cả dữ kiện trái giả thuyết.

## 12. Bài thực hành

Các đề độc lập, không cộng dồn thay đổi. Nộp bảng dữ kiện → quyết định → lý do/giới hạn trước khi mở đáp án.

### Bài 1 — Biển đúng chữ nhưng sai chỗ

Biển Gốm chỉ đọc được sau khi qua cổng. Người mới rẽ tây trước, quay lại rồi nói không biết phía nào có Gốm. Đề xuất hai thay đổi khác loại, một phép kiểm kỹ thuật và một câu hỏi quan sát không dẫn dắt. Không trả lời “tăng mọi đèn”.

### Bài 2 — Sửa cách ghi kết quả

Report: FirstSide=East, TerminalReason=USER_STOPPED, HelpUsed=true. Người dựng viết “người chơi tự tìm phòng và đọc hết biển”. Chỉ ra điều chưa có căn cứ, viết kết luận vừa đủ và nêu hai dữ kiện bổ sung để xét mức hiểu.

### Bài 3 — Dữ liệu lấy mẫu

Ba mẫu XY là (0,0), (300,0), (300,400), thời gian 0;1;2 giây. Tính SampledLength2D. Nếu đường thật có vòng cong, đó có là quãng đường thật không? Gap tối đa 0,6 giây có cho phép dùng bộ này làm report hợp lệ không?

### Bài 4 — Một màu biến mất

Ảnh thang xám mất khác biệt màu. Cue gồm tên phòng, vòng/thanh, mũi tên, dải sàn và đèn nhấn. Lập bảng thứ gì còn nghĩa, thứ gì cần kiểm ảnh và một giới hạn tiếp cận chưa giải quyết.

### Bài 5 — Hai bản, một người

Designer đi LabelsOnly 70 giây rồi Layered 24 giây, cùng map. Họ muốn công bố đèn giúp nhanh hơn 65,7%. Phân biệt phép tính với nguyên nhân, viết cách báo cáo trung thực và đề xuất đợt thử tiếp. Nộp bảng ba hàng: điều đã quan sát trong đề, điều chưa được tách khỏi nguyên nhân và thay đổi/điều kiện giữ nguyên cho đợt kiểm riêng tác dụng đèn. Nêu cách giữ thông tin về H và kinh nghiệm map; không tự điền kết quả hoặc số người bảo đảm kết luận.

<details>
<summary>Đáp án bài thực hành và giải thích</summary>

**Bài 1.** Đưa biển chữ tới trước Junction, hướng về đường vào; thêm mã hình lặp ở cửa/bàn hoặc dải ngắn tới đúng cổng. Một thay đổi sửa thời điểm có ý nghĩa, thay đổi kia tạo lớp xác nhận. Kiểm từ Start/Decision bằng camera/resolution thật, không camera bay. Hỏi “Bạn dựa vào đâu để chọn nhánh đầu?” thay vì “Bạn thấy biển sai chứ?”.

**Bài 2.** East chỉ là nhánh đầu; USER_STOPPED không chứng minh tới bàn; HelpUsed=true không phải không trợ giúp. Không có dữ liệu đọc hiểu. Viết: “Lượt có trợ giúp, nhánh đầu East, người chơi tự dừng; chưa xác nhận bàn đích.” Bổ sung lời giải thích sau lượt về cue và thao tác/bằng chứng phù hợp mục tiêu, không đồng nhất camera với hiểu chữ.

**Bài 3.** Tổng dây cung 300+400=700 cm, không phải quãng đường thật nếu có đường cong giữa mẫu. Gap 1 giây vượt 0,6: dữ liệu không qua hợp đồng, ghi SAMPLE_GAP thay vì đánh giá người chơi từ nó. 700 vẫn là phép tính tay có nhãn, không là runtime hợp lệ.

**Bài 4.** Chữ và hình vòng/thanh có thể còn nghĩa nếu render rõ; mũi tên còn hướng trong quy chiếu bảng. Dải/đèn cần kiểm tương phản sáng ở ảnh cuối, không suy từ tên màu. Tất cả còn phụ thuộc vị trí và cỡ đọc. Luồng phi thị giác/screen reader tiếng Việt chưa được tích hợp, nên không thể công bố tiếp cận đầy đủ.

**Bài 5.** (70-24)/70≈65,7% đúng cho hai số, không tách tác dụng đèn: có học map và gói cue nhiều yếu tố. Bảng phù hợp: (1) hai lượt walkthrough của cùng designer có thời gian 70/24, chưa mô tả cách đo hoặc HelpUsed; (2) kinh nghiệm map, gói cue và điều kiện chạy chưa được cô lập nên chưa xác định nguyên nhân; (3) revision kiểm đèn chỉ bật/tắt đèn nhấn, giữ geometry/chữ/hình/dải/exposure và nhiệm vụ, có audit ảnh trước khi quan sát. Ghi metadata và giới hạn, không gọi cặp hiện tại là bằng chứng riêng cho đèn. Đợt sau chỉ là kế hoạch dùng người mới đã đồng ý, lưu mức quen map, thứ tự và H; không gộp lượt có H với không H như cùng điều kiện. Không hứa một số người tùy ý đủ cho ý nghĩa thống kê, không tự điền dữ liệu.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao một cửa đi qua được chưa đủ để nói cửa đó dễ tìm?
2. Hai component có Visibility=true có chứng minh chữ đọc được trong ảnh cuối không?
3. Tại sao LabelsOnly vẫn giữ nhãn tên phòng?
4. Khi H tắt, có được đổi HelpUsed về false không?
5. Một timer 0,2 giây có cung cấp mẫu đúng mỗi 0,2 giây không, và phải xử lý gap thế nào?
6. Nếu chưa chạy Unreal hoặc quan sát người mới, có thể bàn giao những gì và phải giữ điều gì là NOT RUN?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Đi qua là hợp đồng hình học/collision; tìm được còn cần thấy, hiểu và liên hệ với mục tiêu. Kiểm từng lớp bằng dữ kiện phù hợp.
2. Không. Flag không kiểm occlusion, font, mặt chữ, exposure, độ phân giải hoặc nhu cầu người xem. Cần audit ảnh và quan sát riêng.
3. Để người dùng có thông tin định danh tối thiểu và phép so tập trung vào lớp hỗ trợ thêm, không biến một bản thành đoán tên phòng.
4. Không. Visibility là trạng thái hiện tại, HelpUsed là lịch sử trong lượt. Xóa lịch sử làm hồ sơ sai điều kiện.
5. Không bảo đảm. Lấy Now thực, không bù mẫu giả; gap vượt hợp đồng đóng lỗi dataset, không diễn giải nó thành hành vi người chơi.
6. Có thể bàn giao đặc tả, graph dự kiến, dữ kiện, oracle tính tay và kế hoạch kiểm. Compile/runtime/render/playtest chưa thực hiện phải giữ NOT RUN/NOT OBSERVED; không điền expected thành observed.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] H1, mục tiêu và artifact đều thuộc hướng dẫn bằng bố cục/ánh sáng/cue của bảo tàng ảo.
- [ ] Layout, kích thước đầy đủ, collision, camera và input có revision rõ.
- [ ] Nhãn bắt buộc không biến mất ở LabelsOnly.
- [ ] Bộ cue có từ vựng nhất quán trước ngã ba, sau khi rẽ và tại bàn.
- [ ] Tên/mã hình đủ dấu và đọc được bằng font đã chọn ở hai renderer.
- [ ] Ánh sáng nền/exposure không đổi ngầm khi so profile.
- [ ] Một RunId, một timer sở hữu, một terminal và cleanup có guard.
- [ ] RequestRead dùng vị trí mới, phân biệt gần bàn với đã hiểu thông tin.
- [ ] HelpUsed được giữ sau khi tắt trợ giúp.
- [ ] SampledLength, FirstSide và timestamp không bị đổi nghĩa thành gaze hoặc đường thật.
- [ ] Ma trận kỹ thuật có bằng chứng từng hàng; dữ kiện giả không gọi là log engine.
- [ ] Cổng áp profile, audit ảnh và mức hiểu được ghi riêng; một cổng đạt không bù cổng thiếu.
- [ ] Dải sàn nối liên tục theo tọa độ và không hứa đường xuyên tường hoặc trụ; kiểm lại từ camera thật.
- [ ] Quan sát người chơi có đồng ý, không dẫn dắt hoặc thu dữ liệu không cần thiết.
- [ ] Giới hạn tiếp cận được ghi rõ, không suy hỗ trợ đầy đủ từ màu/chữ dư thừa.
- [ ] Mọi runtime/playtest chưa thực hiện vẫn NOT RUN, giữ cả sai khác và Unknowns.

## 15. Tài liệu tham khảo

- [Project Setup and Level Blockout — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/designer-01-project-setup-and-level-blockout-in-unreal-engine?application_version=5.6): blockout, tỷ lệ, sightline và guiding lines.
- [Spot Lights — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/spot-lights-in-unreal-engine?application_version=5.6): cone, attenuation, mobility và Visibility.
- [Auto Exposure — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6): chế độ exposure và ảnh cuối.
- [UMG UI Designer Quick Start — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/umg-ui-designer-quick-start-guide-in-unreal-engine?application_version=5.6): Widget, Text, reference và Add to Viewport; chỉ dùng phần UI.
- [Blind Accessibility Features Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blind-accessibility-features-overview-in-unreal-engine?application_version=5.6): phạm vi công cụ và giới hạn ngôn ngữ/nền tảng.
- [Set Timer by Event — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_SetTimerDelegate?application_version=5.5): delegate, looping, handle và MaxOncePerFrame.

Nguồn đã kiểm ở nhánh ghi trong link, engine người học chưa được biết. Nếu node/render khác, ghi version và kiểm lại. Thông số không thay việc chạy graph, kiểm ảnh hoặc quan sát người dùng.
