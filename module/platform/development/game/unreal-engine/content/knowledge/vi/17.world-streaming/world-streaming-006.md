# Dùng công cụ sinh nội dung thủ tục để phân bố môi trường với quy tắc có thể kiểm tra

> **Trọng tâm:** Một vườn trang trí có nhiều hoa không tự trở thành một hệ sinh nội dung tốt. Ta cần biết điểm được tạo từ đâu, biến thiên nào được phép, phần không gian nào phải giữ trống và dữ liệu nào chứng minh lần sinh tiếp theo vẫn tuân thủ hợp đồng.
>
> **Nguyên tắc cốt lõi:** Dùng ngẫu nhiên để tạo biến thể bên trong một miền hợp lệ, không dùng ngẫu nhiên thay cho điều kiện hợp lệ. Tách nguồn, điểm, instance và hình quan sát; một seed giống nhau hoặc một ảnh đẹp không thay được việc đối chiếu đầu ra.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển yêu cầu phân bố hoa và đá trang trí thành miền tọa độ, khoảng biến thiên, giới hạn kích thước và tiêu chí chấp nhận.
- Dựng PCG Graph nhỏ có nguồn điểm, dịch miền, biến thiên có seed và hai đường sinh Static Mesh riêng.
- Giải thích vì sao điểm, bounds của điểm, mesh, collision và hình render là những đối tượng khác nhau.
- Giữ lối đi bằng các ràng buộc có thể tính và kiểm lại, thay vì chỉ xóa thủ công vài mesh sau lần sinh.
- Thu ảnh chụp dữ liệu instance có giới hạn, đối chiếu theo ô nguồn thay vì thứ tự component hoặc chỉ số instance.
- Lập bộ ca cùng seed, đổi seed, sai nguồn và cleanup; phân biệt bằng chứng hình học với cảm nhận và hiệu năng.
- Bàn giao graph, manifest, ảnh chụp dữ liệu và giới hạn xác nhận để người khác tái tạo phép kiểm.

Bài thuộc chương **Thế giới và streaming** của module Unreal Engine với Blueprint và C++. Ví dụ chỉ dùng PCG trong Editor cho một vườn bảo tàng ảo phẳng. Không triển khai runtime generation, World Partition, terrain thích nghi, mạng hoặc hệ sinh vô hạn. Một tiện ích Blueprint chỉ đọc instance được dùng để kiểm kết quả; nó không gọi Generate, không sửa điểm và không tự “chữa” đầu ra.

**Giới hạn xác nhận:** đây là đặc tả để người học dựng lại. Chưa tạo project, biên dịch Blueprint, sinh cảnh trong Unreal, chạy PIE, đóng gói, đo frame hoặc quan sát người dùng. Mọi ô thực nghiệm bắt đầu là **NOT RUN**; các con số tính bên dưới là oracle từ dữ kiện thiết kế, không phải kết quả chạy. Tên hàm tự tạo được mô tả rõ, không giả làm node có sẵn.

## 1. Bối cảnh: vườn nhỏ nhưng quy tắc phải rõ

Bảo tàng muốn hai bồn trang trí nằm hai bên một lối đi thẳng. Bồn trái dùng một mẫu hoa cách điệu; bồn phải dùng một mẫu đá màu mềm. Khi thay seed, bố cục nhỏ, góc quay và kích thước thay đổi, nhưng không vật nào lấn lối đi hay ra ngoài khu trưng bày. Người dựng phải có cách phát hiện thiếu ô, trùng ô hoặc mesh sai mà không cần đếm bằng mắt.

Một lời giao việc như “rải tự nhiên, chừa đường” chưa đủ để dựng graph. Nó bỏ ngỏ lối đi được đo bằng tâm hay bằng toàn bộ footprint, “tự nhiên” có nghĩa số lượng thay đổi hay chỉ có jitter, và một lần sinh trông khác có được xem là hỏng hay không. Trong sản phẩm này, ta chốt **mỗi ô nguồn đúng một instance** và chỉ tạo biến thiên nhỏ. Đây là lựa chọn dạy học để hệ dễ kiểm toán, không phải công thức tạo mọi khu vườn.

Đầu ra cần bàn giao gồm map, hai Static Mesh nguồn, một graph với hai nhánh, một PCG Volume duy nhất, một Blueprint kiểm đọc, manifest của từng ca và bảng kết quả. Trạng thái “đủ 120 instance” chỉ là một tiêu chí trong số đó. Một graph nhân đôi một nửa số ô vẫn có thể trả 120, nên số lượng không thay được kiểm danh tính ô.

Không gian mang đơn vị centimeter của fixture. Những kích thước lối đi ở đây phục vụ phép kiểm trong game, không phải tiêu chuẩn thiết kế công trình hoặc chứng nhận khả năng tiếp cận ngoài đời. Người dùng vẫn cần được quan sát riêng nếu sản phẩm muốn kết luận về cảm giác đi hoặc mức dễ hiểu của cảnh.

## 2. Mô hình tư duy: năm lớp không được nhập làm một

### 2.1. Nguồn và graph

Nguồn gồm phiên bản engine/plugin, map, transform của PCG Volume, graph và mesh. Seed là một phần cấu hình, không phải toàn bộ cấu hình. Thay pivot mesh hoặc đổi scale tối đa có thể làm vật lấn đường dù vị trí điểm không đổi.

Theo [PCG Overview, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-overview?application_version=5.6), PCG xử lý dữ liệu qua graph và có công cụ xem điểm trung gian. Bài dùng khả năng đó để kiểm từng cổng, không đợi tới khi mesh đã che phần lớn màn hình mới tìm lỗi.

### 2.2. Điểm và miền ảnh hưởng

Điểm có transform và những thuộc tính phục vụ graph. Bounds của điểm có thể được một node khác sử dụng nhưng không mặc nhiên trùng với hình học của mesh được sinh. Không lấy kích thước ô debug làm bán kính thật của cụm hoa.

Ta dùng một lưới hai chiều, sau đó dịch sang trái hoặc phải và thêm jitter. Miền điểm trước jitter đơn giản hơn miền hình cuối; điều kiện chừa đường phải tính cả jitter lẫn footprint lớn nhất sau scale.

### 2.3. Instance và nguồn gốc

Static Mesh Spawner biến điểm thành các instance. Một component có thể giữ nhiều instance; số Actor trong Outliner không phải số cây hoặc số đá. Cách engine gom component còn phụ thuộc descriptor và phiên bản, nên công cụ kiểm không đòi đúng hai tên component được sinh.

### 2.4. Hình học và hình render

Một điểm nằm ngoài lối đi vẫn có thể mang mesh lớn vươn vào đường. Material có World Position Offset cũng có thể đưa phần nhìn thấy ra ngoài bounds đã audit. Vì vậy mesh nguồn của bài không có biến dạng vertex, billboard hướng camera hoặc animation.

Các phần trang trí không collision, không giữ vai trò luật chơi. Bài bảo đảm miền footprint theo dữ kiện đã khóa; nó không thay việc thử camera, readability, culling hoặc đường đi của Character thật.

### 2.5. Kết quả lặp lại có điều kiện

Ta hỏi: trong cùng môi trường, cùng nguồn và cùng seed, hai lần Generate độc lập có cho cùng ánh xạ ô → transform không? Đây khác với lời khẳng định mọi engine, nền tảng và revision sẽ tạo file byte giống nhau.

## 3. Từ yêu cầu tới quy trình có cổng kiểm

```mermaid
flowchart TD
    A[Chốt yêu cầu và revision] --> B[Audit mesh và mặt bằng]
    B --> C{Nguồn đủ hợp đồng?}
    C -->|Không| D[Dừng và sửa nguồn]
    C -->|Có| E[Tạo lưới gốc]
    E --> F[Inspect tọa độ và số ô]
    F --> G{Lưới đúng oracle?}
    G -->|Không| D
    G -->|Có| H[Dịch hai bồn và thêm jitter]
    H --> I[Inspect điểm cuối]
    I --> J[Sinh mesh theo từng nhánh]
    J --> K[Chờ graph xong và khóa chỉnh sửa]
    K --> L[Capture dữ liệu instance]
    L --> M{Đủ ô và qua ràng buộc?}
    M -->|Không| N[Giữ sai khác cùng ca]
    M -->|Có| O[Generate độc lập và capture tiếp]
    O --> P[So theo mã ô với dung sai]
    P --> Q[Tách hình học, hình ảnh và chi phí]
    N --> R[Bàn giao hồ sơ và giới hạn]
    Q --> R
```

## 4. Sản phẩm mẫu: Museum Garden Rule Lab

### 4.1. Danh mục asset và vai trò

| Asset / đối tượng | Vai trò | Quyền thay đổi trong một ca |
|---|---|---|
| L_GardenRuleLab | Map phẳng, không World Partition | Khóa sau audit |
| SM_GardenFlower | Một cụm hoa cách điệu, pivot đáy | Không sửa khi so cùng revision |
| SM_GardenPebble | Một đá màu trang trí, pivot đáy | Không sửa khi so cùng revision |
| PCG_GardenRules | Graph gồm hai nhánh tường minh | Khóa topology, node seed và cấu hình |
| GardenVolume | Một PCG Volume mang graph | Chỉ đổi Component Seed ở ca cho phép |
| BP_GardenRuleAudit | Actor đọc dữ liệu instance | Không sửa TargetVolume hoặc graph |
| M_GardenPlain | Material tĩnh cho hai mesh | Không WPO, không logic theo thời gian |
| Phiếu GRL-R01 | Manifest nguồn và các ca | Ghi thêm kết quả, không ghi đè dữ kiện cũ |

Plugin **Procedural Content Generation Framework** phải được bật. Khởi động lại Editor nếu thao tác bật plugin yêu cầu. Bài không cần Geometry Script Interop vì không lấy mẫu bề mặt Static Mesh; không bật một bộ plugin lớn chỉ vì nhìn thấy trong demo khác.

Tạo floor bằng cube có tâm (0,0,-20), kích thước đầy đủ (3600,2400,40), nên mặt trên là Z=0. Nó bao phủ X từ -1800 tới 1800 và Y từ -1200 tới 1200. Lối đi trung tâm là dải |X|≤300, cùng miền Y; dùng material khác để nhìn rõ, không nâng một tấm sàn tạo bậc. Hai bồn có miền footprint cho phép:

| Bồn | Miền X của toàn footprint | Miền Y của toàn footprint |
|---|---|---|
| Hoa trái | -1800 đến -400 | -1200 đến 1200 |
| Đá phải | 400 đến 1800 | -1200 đến 1200 |

Khoảng từ |X|=300 tới |X|=400 là buffer trang trí 100 cm. Nó không phải lớp collision vô hình. Nếu sau này thêm biển hoặc ghế vào buffer, phải kiểm lớp đó riêng; graph này chỉ quản hai mesh đã nêu.

Giữ GardenVolume tại location (0,0,0), rotation (0,0,0), scale (1,1,1). Khóa transform trong manifest. Bounds của Volume đủ bao toàn vườn, chẳng hạn tâm (0,0,100), kích thước đầy đủ (4000,2800,400) bằng chỉnh brush ở bên trong, không scale Actor. Lưới của bài không dựa vào culling theo Volume nên brush không phải bộ lọc cuối. Việc giữ bounds bao đầy đủ vẫn giúp quan sát và tránh hiểu nhầm khi mở ca khác.

Không đặt thêm PCG Volume trùng, không có một graph nền tự sinh cùng loại mesh. Ánh sáng đơn giản, camera top view dùng để audit hình học; hình đẹp và chi phí render chưa phải mục tiêu nghiệm thu ở lượt này.

### 4.2. Hợp đồng của hai mesh nguồn

Dựng hoặc chọn mesh với pivot tại tâm đáy. Tại scale 1, mọi vertex có bán kính XY quanh pivot không quá 50 cm; Z thấp nhất bằng 0 và Z cao nhất không quá 100 cm. Với một bounding box có nửa bề rộng a,b và tâm XY đúng pivot, điều kiện đủ là sqrt(a²+b²)≤50. Không chỉ kiểm a≤50 và b≤50, vì góc hộp (50,50) đã cách tâm hơn 70 cm.

Đọc mesh bounds trong Static Mesh Editor hoặc công cụ modeling đã dùng; ghi cách audit, ảnh và asset revision. Nếu pivot lệch, phải dùng góc xa nhất tính từ pivot, không dùng bán kính của hộp đã tự dời tâm. Nên bắt đầu bằng hình proxy dễ kiểm, sau đó mới thay mỹ thuật dưới cùng hợp đồng.

Hai mesh dùng cùng một material tĩnh; không vertex displacement, không animation, không mesh con vô hình. Collision của instance là No Collision và không ảnh hưởng navigation. Quy tắc không đụng nhau trong bài là phép kiểm hình học footprint, không phải kết luận collision response. Các setting này phải được đọc lại ở descriptor của spawner, không chỉ ở mesh asset.

Scale hoa nằm từ 0.8 tới 1.2, scale đá từ 0.7 tới 1.1, đồng đều cả ba trục. Pitch và Roll bằng 0, chỉ random Yaw. Bán kính XY cực đại của cả hai nhánh không quá 60 cm. Rotation quanh Z không làm tăng bán kính tròn đã audit; đó là lý do chọn phép bao tròn thay vì so width của một góc nhìn.

Mọi thay đổi material WPO, pivot, mesh, transform nguồn hoặc scale tối đa đều làm GRL-R01 không còn áp dụng nguyên xi. Không giữ một checkbox “mesh đã audit” qua nhiều revision khác nhau.

### 4.3. Lưới và mã ô

Một lưới gốc có sáu cột X và mười hàng Y:

```text
i = 0..5
j = 0..9
BaseX(i) = -500 + 200*i
BaseY(j) = -900 + 200*j
BaseZ = 0

Flower center before jitter = (-1000 + BaseX, BaseY, 0)
Pebble center before jitter = ( 1000 + BaseX, BaseY, 0)

CellId = Kind + ":" + i + ":" + j
Kind = Flower hoặc Pebble
```

Có 60 ô mỗi nhánh và 120 ô toàn vườn. Mỗi ô đúng một instance; không có bước thinning hay Self Pruning trong revision nền. Bài cố tình không biến mật độ thành xác suất tồn tại để số lượng và danh tính ô có oracle rõ ràng.

Jitter XY mỗi trục từ -35 đến +35 cm, Z=0. Khoảng này nhỏ hơn nửa cell 100 cm nên vị trí sau jitter có thể truy về một ô duy nhất. Không coi gần một ô nhất là đủ: công cụ còn kiểm offset thực sự nằm trong [-35,35] và khóa ô chưa được dùng.

Mỗi loại chỉ có một mesh entry với weight 1. Không dùng tỷ lệ 50/50 ở đây, vì ta muốn kiểm ánh xạ bồn → loại trước. Biến thể nhiều mesh sẽ cần thêm hợp đồng và bộ ca riêng.

### 4.4. Tính trước các giới hạn

Điểm gần đường nhất có |X|=500 trước jitter. Trường hợp xấu nhất đưa nó vào gần đường thêm 35 cm và footprint vươn thêm 60 cm: mép trong còn |X|=405. Nó ở ngoài biên bồn 400 với dư 5 cm và ngoài lối đi 300 với dư 105 cm. Đây là biên tính từ dữ kiện, không phải dữ liệu lấy từ Unreal.

Mép ngoài xa nhất là 1500+35+60=1595, vẫn nhỏ hơn 1800. Theo Y, 900+35+60=995, vẫn nhỏ hơn 1200. Với hai ô kề theo một trục, khoảng tâm nhỏ nhất là 200-35-35=130; tổng hai bán kính lớn nhất 120, nên còn ít nhất 10 cm theo trường hợp bất lợi cùng hàng hoặc cột. Đường chéo có khoảng cách lớn hơn trường hợp kề một trục này.

Các kết luận trên phụ thuộc jitter, scale và mesh bound đã khóa. Nếu tăng jitter lên 50, khoảng tâm có thể còn 100<120, đồng thời mép trong có thể xuống 390, vào buffer ngoài miền cho phép. Không dùng “chỉ tăng 15 cm” để xem đó là thay đổi mỹ thuật vô hại.

Ta không dùng phép tính này để chứng nhận không có overdraw, không có mesh floating hoặc mọi người đi đều thoải mái. Z pivot/mặt phẳng, material và sự hiện diện thực phải được kiểm riêng.

### 4.5. Lý do chọn thiết kế

| Quyết định | Lý do trong bài này | Đánh đổi |
|---|---|---|
| Lưới hữu hạn rồi jitter nhỏ | Mỗi phần tử có mã ô, dễ thấy thiếu/trùng | Chưa phải phân bố tự nhiên hoàn toàn |
| Hai nhánh và một mesh mỗi nhánh | Tách sai miền khỏi sai lựa chọn asset | Graph dài hơn một spawner trộn chung |
| Miền bồn đã co trước | Có chứng minh biên kể cả footprint | Không tự thích nghi khi đường thay hình |
| Owner identity | Loại nhập nhằng local/world ở bài đầu | Di chuyển cả vườn cần revision mới |
| Không partition, không runtime | Cô lập quy tắc và lần sinh | Chưa đánh giá streaming hay lịch sinh |
| Kiểm theo CellId | Không phụ thuộc index của component | Chỉ dùng được khi jitter còn đủ nhỏ |
| Công cụ chỉ đọc | Lỗi còn nguyên để điều tra | Người dựng phải sửa graph có chủ đích |

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–11 triển khai cùng một Museum Garden Rule Lab: chốt nguồn → inspect lưới và hai miền → sinh instance → capture có kiểm → Generate độc lập → compare → cleanup có phạm vi. Đầu vào là GRL-R01, hai mesh đã audit và cấu hình seed có phiếu; đầu ra là graph cùng tiện ích, hai snapshot được chấp nhận và hồ sơ giữ cả sai khác. Một ảnh đẹp hoặc một hàng CompareMatch không thay toàn bộ chuỗi.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Map/graph/mesh revision, seed, transform và cận footprint cùng manifest | Sửa nguồn trước ca mới; không lấy bSourceAudited thay ảnh/phiếu audit |
| Điểm | Grid/Move/Vary của đúng Debug Object với số ô và tọa độ dự kiến | Dừng trước diễn giải instance; không đổi ExpectedCount để khớp đầu ra |
| Instance | Inventory đúng TargetVolume, loại mesh và các row có dấu vết đọc | Giữ COUNT_MISMATCH/READ_FAILED; không quét cả world hoặc bỏ mesh lạ cho đủ số |
| Chấp nhận capture | Coverage, footprint, gap và lượt đọc lại đều đạt trước commit slot | Giữ CaptureInvalid và slot unusable; không công bố candidate dở như snapshot |
| Đối chứng | Hai CaptureSerial cùng cấu hình có nguồn, ánh xạ canonical và dung sai rõ | Giữ CompareRejected hoặc sai khác thực; không so slot archived với cảnh hiện tại |
| Kết thúc và chuyển giao | Cleanup/Clear đúng phạm vi, report và phần chưa xác nhận có nhãn | Chưa chạy giữ NOT RUN; inventory empty không chứng minh memory đã được thu hồi |

Bảy quyết định ở mục 4.5 có dấu vết cụ thể: lưới hữu hạn qua coverage; hai nhánh qua mesh/bồn; miền co trước qua cận footprint; identity qua preflight; Editor-only qua phạm vi ca; CellId qua P16; công cụ chỉ đọc qua P18. Khi bàn giao, người nhận phải chỉ được row hoặc graph tương ứng, không chỉ lặp lại tên quyết định.

**Ngoại lệ cần giữ nguyên:** CaptureB mới thất bại tại instance cuối sau khi B cũ từng hợp lệ. B cũ vẫn là dữ kiện lịch sử nhưng không còn usable; Compare ngay sau đó phải bị từ chối. Bàn giao lỗi với ActionSerial mới, dấu vết row và trạng thái slot; không sao chép A vào B hoặc nới epsilon để tạo một cặp “khớp”.

## 5. Dựng graph từ lưới tới điểm cuối

### 5.1. Khởi tạo PCG Volume

Tạo PCG_GardenRules trong Content Browser và gán vào component PCG của GardenVolume. Tắt Is Partitioned và dùng đường sinh trong Editor, không Generate At Runtime. Không thêm runtime generation source. Chỉ giữ một component PCG trên TargetVolume và không dùng Target Actor riêng cho spawner của bài.

Đặt Component Seed=9101 cho ca nền. Trong lượt so, khóa graph, mesh, Volume, material và plugin. Chụp Details thể hiện graph được gán, seed, partition và chế độ sinh. Dữ kiện source audit cần do người dựng thực hiện; tiện ích đọc instance phía sau không đọc lại toàn bộ PCG Graph settings.

### 5.2. Node lưới gốc

Đặt Create Points Grid và đổi nhãn hiển thị thành Grid_Source để dễ tìm. Nhãn không thay class của node. Cấu hình:

| Trường | Giá trị của fixture |
|---|---|
| Grid Extents | (600,1000,0) |
| Cell Size | (200,200,100) |
| Point Position | Cell Center |
| Coordinate Space | Local |
| Cull Points Outside Volume | false |
| Set Points Bounds | false |

Các trường của [UPCGCreatePointsGridSettings, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/UPCGCreatePointsGridSettings?application_version=5.5) và enum [EPCGPointPosition](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/EPCGPointPosition?application_version=5.5) giúp đối chiếu đúng loại lưới. Z extent bằng 0 thể hiện bài toán phẳng; Cell Size Z vẫn dương. Không dùng số 0 làm kích thước cell.

Inspect Grid_Source trước khi nối spawner. Oracle của fixture là tích Descartes sáu X và mười Y ở mục 4.3, tổng 60, Z=0. Cần kiểm min/max, bước và vài ô trong, không chỉ số 60. Nếu phiên bản đang dùng hoặc cấu hình lưới cho kết quả khác, dừng tại cổng nguồn; ghi điểm thực và kiểm Point Position, extents, coordinate space. Không đổi ExpectedCount theo đầu ra để phép kiểm tự xanh.

Đây là yêu cầu tái dựng của fixture, không phải khẳng định mọi tùy chọn grid đều có cùng công thức đếm. Cách xử lý đầu mút và số chiều phải được kiểm ở node thật trước khi dùng oracle phía sau. Việc tắt cull tránh một sai bounds của Volume làm lưới có vẻ thiếu ngẫu nhiên.

### 5.3. Hai node dịch miền hằng

Tách output của Grid_Source thành hai nhánh. Nhánh Flower qua Transform Points nhãn Move_Flower; nhánh Pebble qua Move_Pebble. Không nối hai output trở lại chung một đường rồi cố đoán loại ở cuối.

Ở Move_Flower, Offset Min và Max đều (-1000,0,0). Move_Pebble dùng (1000,0,0). Rotation Min/Max=(0,0,0), Scale Min/Max=(1,1,1). Không Apply To Attribute, để thao tác vào transform của điểm; đặt Absolute Offset=false, Absolute Rotation/Scale=false và Recompute Seed=false. Với Actor identity của fixture, offset local tạo đúng hai miền đã tính. Giữ World/Local flag cùng một lựa chọn có ghi trong audit; không đổi sau khi sinh.

Inspect hai output này. Mỗi nhánh vẫn 60 điểm. X hoa là -1500,-1300,-1100,-900,-700,-500; X đá là 500,700,900,1100,1300,1500. Cùng Y=-900,-700,...,900. Nếu hai nhánh chồng lên gốc, lỗi nằm trước random hoặc ở transform, không phải do seed “không may”.

### 5.4. Biến thiên có giới hạn

Nối Move_Flower tới Transform Points nhãn Vary_Flower, Move_Pebble tới Vary_Pebble. Giữ Apply To Attribute=false, Absolute Offset=false, Recompute Seed=false; lần biến thiên này không thêm thuộc tính tùy ý.

| Tham số | Vary_Flower | Vary_Pebble |
|---|---|---|
| Node Seed | 17 | 29 |
| Offset Min | (-35,-35,0) | (-35,-35,0) |
| Offset Max | (35,35,0) | (35,35,0) |
| Rotation | Pitch=0, Roll=0, Yaw từ -180 tới 180 | Như hoa |
| Uniform Scale | true | true |
| Scale Min | (0.8,0.8,0.8) | (0.7,0.7,0.7) |
| Scale Max | (1.2,1.2,1.2) | (1.1,1.1,1.1) |
| Absolute Scale | true | true |
| Absolute Rotation | true | true |

Trong Details, Rotator có các tên trục riêng; nhập theo **Pitch/Roll/Yaw**, không đoán thứ tự số XYZ của một vector. Khi Uniform Scale bật, đọc tooltip để xác nhận trục dùng làm khoảng scalar; các thành phần min/max đều được điền đồng nhất để phiếu không gây mơ hồ.

[UPCGTransformPointsSettings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGTransformPointsSettings?application_version=5.5) mô tả các cờ scale/rotation và seed của phép biến đổi. Các khoảng trong bảng là quyết định của bài. Hai Node Seed khác nhau giúp tách cấu hình hai nhánh, không phải bằng chứng thống kê rằng chúng là hai nguồn ngẫu nhiên độc lập.

Inspect điểm cuối từng nhánh. Kiểm số điểm không đổi, Z vẫn 0, mỗi điểm còn quanh đúng ô, scale đồng đều, Pitch/Roll bằng 0. Khi đổi Component Seed, những trường có biến thiên có thể thay; quy tắc miền và số ô không được thay. Không yêu cầu tất cả điểm bắt buộc khác, và cũng không xem hai seed vô tình giống một phần là lỗi.

## 6. Từ điểm tới mesh: kiểm thứ thật sự được sinh

### 6.1. Hai Static Mesh Spawner

Mỗi nhánh có một Static Mesh Spawner riêng, dùng lựa chọn theo weighted entries nhưng chỉ có một entry:

- Nhánh Flower: SM_GardenFlower, weight 1.
- Nhánh Pebble: SM_GardenPebble, weight 1.

Không để entry mặc định rỗng. Descriptor không material override ngoài M_GardenPlain, không collision và không ảnh hưởng navigation. Không có tùy chọn cho phép spawn Actor với logic riêng. Nối output các nhánh tới Output của graph; giữ đường phụ thuộc rõ ràng, không để spawner tách rời khỏi luồng cuối.

Dùng [PCG Node Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6) để tra chức năng spawner và công cụ debug, không lấy preset từ một graph demo khác. Mục tiêu là có một instance cho mỗi điểm của nhánh tương ứng, chưa trộn thêm mesh selection hay thủ tục dọn giao nhau.

Generate khi nguồn đã chốt và đợi Editor hoàn tất. Nếu có lỗi graph hoặc asset, giữ log và không capture như một ca thành công. Một progress bar biến mất chỉ cho phép bắt đầu kiểm dữ liệu; nó không ký thay các tiêu chí miền, số ô và mesh.

### 6.2. Không sửa đầu ra bằng tay

Không xóa một đá đang ở sai chỗ, kéo một instance vào bồn hoặc thêm hoa bù. Những thao tác ấy làm graph và cảnh không còn quan hệ mà bài đang kiểm. Cần sửa nguồn node/asset, tăng revision khi thay hợp đồng, Cleanup và Generate lại bằng quy trình có ghi.

Để kiểm Cleanup, dùng nút Cleanup của đúng PCG component trong Editor, chờ hoàn tất rồi đọc số instance còn lại. Không Clear PCG Link vì thao tác ấy thay quan hệ quản lý nội dung, không tương đương một lượt cleanup thông thường. Không xóa component bằng tay cho tới khi công cụ báo 0.

### 6.3. Bảng kiểm trung gian

| Cổng | Tập cần xem | Tiêu chí của GRL-R01 |
|---|---|---|
| Grid_Source | Point Data | Đúng tích 6×10, Z=0 |
| Move_Flower | Point Data | Dịch -1000 theo X, không đổi số ô |
| Move_Pebble | Point Data | Dịch +1000 theo X, không đổi số ô |
| Vary hai nhánh | Point Data | Jitter, yaw và uniform scale đúng khoảng |
| Spawner | Component/instance | Đúng mesh, đủ ô, không có loại lạ |
| Hình cuối | Viewport | Không nổi/chìm ngoài hợp đồng pivot; chưa kết luận UX |
| Cleanup | Instance inventory | Không còn instance của fixture sau thao tác đã hoàn tất |

## 7. Seed, revision và bộ ca tái lập

Chốt hai giá trị Component Seed là 9101 và 9102. Các Node Seed 17/29 cùng toàn bộ cấu hình khác không đổi. Tạo phiếu trước khi thao tác:

| Ca | Nguồn | Thao tác | Câu hỏi |
|---|---|---|---|
| G01 | GRL-R01, seed 9101 | Cleanup, Generate, capture A | Một đầu ra có đúng hợp đồng? |
| G02 | Cùng nguồn/seed G01 | Cleanup, Generate độc lập, capture B | Hai ánh xạ ô có khớp trong dung sai? |
| G03 | GRL-R01, seed 9102 | Cleanup, Generate, capture A mới | Đổi seed có giữ bất biến? |
| G04 | Cùng nguồn/seed G03 | Cleanup, Generate, capture B mới | Tính lặp lại của seed thứ hai? |
| G05 | Bản lỗi jitter của ca âm | Chỉ thay một khoảng theo mục 12 | Bộ kiểm phát hiện đúng lớp lỗi? |
| G06 | Nguồn nền đã phục hồi | Cleanup, kiểm empty inventory | Cleanup có để lại instance? |

“Độc lập” ở đây là hai chu kỳ thao tác có ghi lại sau Cleanup; không phải hai kết quả copy từ cùng lần inspect. Nếu dùng force generation của bản Editor đang có, ghi cách gọi và bằng chứng. Bài không khẳng định một checkbox hoặc bấm phím bảo đảm mọi lớp cache đã bị xóa; đó là thuộc tính của workflow cần đối chiếu theo engine.

Mỗi phiếu có EngineVersion, PluginVersion nếu được hiển thị, MapRevision, GraphRevision, MeshRevision, ConfigKey, DeclaredComponentSeed, NodeSeedList, TargetName và EvidenceId. DeclaredComponentSeed là số do người dựng đối chiếu Details, không được tiện ích bên dưới tự biến thành “engine seed đã xác nhận”.

Hai ca khác seed có thể có một số transform giống nhau. Tiêu chí cứng là 120 ô và các ràng buộc, không phải “mọi cây phải đổi”. Để minh họa tác dụng seed, có thể báo số ô thực sự khác vượt dung sai giữa G01 và G03, nhưng phải ghi đây là kết quả quan sát của bộ cấu hình đó. Nếu không thấy ô nào khác, kiểm nguồn seed, graph đang gán và tình trạng regenerate trước khi suy engine hỏng.

## 8. Tiện ích Blueprint chỉ đọc: định nghĩa trước khi nối node

### 8.1. Phạm vi kiểm và điều kiện tĩnh

Tạo Actor Blueprint BP_GardenRuleAudit, không Tick, không Construction Script tác động nguồn, không timer. Đặt một instance trong L_GardenRuleLab. Thêm các hàm không có input, bật Call In Editor để chúng hiện thành nút trong Details: CaptureA, CaptureB, CompareSameConfig, CaptureCleanup và ClearSnapshots.

Tiện ích chỉ đọc component và instance của TargetVolume. Nó được phép cập nhật biến báo cáo của chính mình. Nó không Add/Remove Instance, không gọi Generate/Cleanup, không sửa collision, seed hoặc graph. Không dùng Get All Actors để lấy phần tử đầu tiên trông giống một PCG Volume; gán TargetVolume bằng picker trong Details.

Để capture có nghĩa, graph phải xong, không đang auto-regenerate và người dựng không sửa nguồn trong suốt thao tác. Hai lượt đọc inventory không tạo khóa giao dịch với Editor; chúng chỉ phát hiện một số drift rõ ràng. Nếu có người hoặc công cụ khác thay nguồn đồng thời, bộ ca không đủ điều kiện và phải làm lại từ revision đã chốt.

### 8.2. Biến cấp Actor

| Biến | Kiểu / mặc định | Mục đích |
|---|---|---|
| TargetVolume | Actor reference, Instance Editable | Chính GardenVolume được audit |
| FlowerMesh, PebbleMesh | Static Mesh references | Hai asset mong đợi |
| SourceRevision | String, GRL-R01 | Nhãn nguồn đã audit |
| ConfigKey | String, GRL-R01-S9101 | Bộ cấu hình được người dựng đối chiếu |
| DeclaredSeed | Integer, 9101 | Khai báo tách khỏi số đọc tự động |
| SourceEvidenceId | String | Mã phiếu/ảnh audit thực, không tên người |
| bSourceAudited | Boolean, false | Cổng thủ công; không phải bằng chứng tự thân |
| bActionBusy | Boolean, false | Ngăn gọi lồng trong tiện ích |
| ActionSerial | Integer, 0 | Tăng ở mỗi thao tác capture/compare được nhận |
| SnapshotA, SnapshotB | ST_GardenSnapshot | Giá trị đã lưu; không giữ component ref |
| bAUsable, bBUsable | Boolean, false | Có đủ điều kiện so sánh không |
| LastAction | ST_GardenAuditResult | Kết quả của lần bấm gần nhất |
| MaxComponents | Integer, 32 | Giới hạn inventory |
| MaxInstances | Integer, 256 | Chặn nguồn bất thường trước khi đọc từng instance |
| PositionEpsilon | Float, 0.01 cm | Dung sai số cho kiểm/so vị trí |
| AngleEpsilon | Float, 0.01 độ | So góc bằng hiệu góc chuẩn hóa |
| ScaleEpsilon | Float, 0.0001 | So scale, không phải sai số render |

Không cấp nút “bỏ qua lỗi” hay “accept current as baseline”. Capture đầu tiên phải tự qua hợp đồng trước khi được dùng làm A.

### 8.3. Struct giá trị

ST_GardenInstanceRow gồm Kind, I, J, CellId, Position, Yaw, UniformScale, MeshPath, MeasuredRadiusBound và SourceComponentLabel/SourceIndex. Hai trường cuối chỉ để chẩn đoán trong capture đó; **không là khóa so sánh**.

ST_GardenSnapshot gồm bValid, CaptureSerial, TargetLabel, SourceRevision, ConfigKey, DeclaredSeed, SourceEvidenceId, Rows, TotalInstances, FlowerCount, PebbleCount và Status. Không chứa ref tới ISM hoặc một array instance mutable của engine. Ghi giá trị bản sao vào Rows, không để Blueprint vô tình sửa cùng struct đang được so.

ST_GardenAuditResult gồm ActionSerial, ActionName, Status, Reason, FirstBadCell, ObservedCount, ComparedCaptureA, ComparedCaptureB và Message. Dùng các tên trạng thái rõ: CaptureAccepted, CaptureInvalid, CleanupEmpty, CleanupNotEmpty, CompareMatch, CompareDifferent, CompareRejected hoặc ActionRejected. Không dùng một bool PASS để trộn mọi câu hỏi.

Các dòng nguồn đọc không được coi là snapshot đã chấp nhận cho tới khi toàn bộ capture qua kiểm. Một lỗi ở instance cuối không được để SnapshotA có 119 dòng “gần xong” nhưng bValid=true.

## 9. Capture instance: đọc đủ, phân loại đúng, không tự vá

### 9.1. Trình tự CaptureA / CaptureB

Hai hàm chỉ gọi chung TryCapture với Slot=A hoặc B. TryCapture là hàm do người học tạo. Không có latent node; mọi vòng lặp có giới hạn. Cấu trúc như sau:

```text
TryCapture(Slot)
  if bActionBusy: LastAction = ActionRejected(BUSY); return
  bActionBusy = true
  ActionSerial += 1
  invalidate Usable flag of chosen Slot; keep old value labelled archived
  create empty local Candidate and local Failure
  ValidateInputs -> read inventory -> read instances
  validate every row -> coverage -> pairwise gap -> second inventory check
  if any failure:
      LastAction = CaptureInvalid(reason, first offending identity)
      clear temporary component references
      bActionBusy = false; return
  Candidate.bValid = true
  Candidate.CaptureSerial = ActionSerial
  commit entire Candidate to chosen Slot; set its Usable flag true
  LastAction = CaptureAccepted(chosen Slot, ActionSerial)
  clear temporary component references
  bActionBusy = false
```

Một thao tác capture được nhận sẽ làm slot đích không còn dùng để compare cho tới khi thành công. Giá trị cũ có thể giữ để tra lịch sử nhưng phải có nhãn archived, không được UI hoặc report trình bày như kết quả lần bấm mới. Slot còn lại không bị sửa.

ClearSnapshots kiểm Busy, tăng serial rồi xóa A/B, tắt hai cờ Usable và ghi Cleared. Nó không chạm TargetVolume. Compare không gọi capture ngầm; người dùng phải biết chính xác hai CaptureSerial được đem so.

### 9.2. ValidateInputs

TargetVolume, FlowerMesh và PebbleMesh phải Is Valid; hai mesh refs khác nhau. SourceRevision, ConfigKey và SourceEvidenceId không rỗng; bSourceAudited phải true, nhưng report vẫn ghi đó là khai báo thủ công. Đọc transform thực của TargetVolume: location/rotation bằng identity trong epsilon, scale mỗi trục gần 1. Sai thì trả TARGET_TRANSFORM_CHANGED trước khi đọc instance.

Dùng Get Components by Class với lớp PCGComponent trên chính TargetVolume, yêu cầu đúng một component; việc graph/settings thực có đúng manifest vẫn được người dựng audit trong Editor. Nếu phiên bản Blueprint không cung cấp lớp này cho picker, dùng lớp PCG Component được expose bởi plugin sau khi bật, không thay bằng đếm Actor toàn world.

Tiếp theo Get Components by Class với InstancedStaticMeshComponent. HISM kế thừa lớp này có thể đi qua cùng cách đọc; cast từng phần tử về kiểu tương ứng trước khi gọi instance API. Không đòi tên component ổn định. Nếu số component lớn hơn 32, dừng COMPONENT_LIMIT, không bỏ qua phần dư.

Tập component chỉ được lấy từ TargetVolume, không dùng cả level. Nếu spawner được sửa để tạo output lên Target Actor hoặc partition actors khác, fixture không còn đúng; audit nguồn phải bắt thay đổi ấy. Không tự quét rộng ra world để “tìm đủ 120” vì làm thế sẽ che sai ownership.

### 9.3. Hai bước inventory

Bước một ghi mỗi ref component hợp lệ, Static Mesh ref và Get Instance Count vào mảng tạm. Cộng tổng và dừng nếu vượt 256. Component có count 0 được ghi nhận nhưng không tạo row; component có count>0 phải dùng đúng một trong hai mesh đã chỉ định. Một mesh lạ là UNEXPECTED_MESH, không bị bỏ qua vì nó không phải hoa hay đá mong đợi.

Nguồn Generated phải tổng 120 trước khi đi sâu. Nếu tổng khác, ghi COUNT_MISMATCH với số quan sát và danh sách count từng component. Không đi vòng tới 119 vì một mesh “khó lấy”.

Sau khi tạo và kiểm rows, đọc inventory lần hai. Yêu cầu cùng tập ref component, cùng mesh và count như đầu; đối chiếu bằng ref trong vòng capture, không theo thứ tự mảng trả về. Với mỗi row, đọc lại transform tại ref/index gốc và so với giá trị đầu trong epsilon. Nếu ref mất, index không còn hoặc transform đổi, trả SOURCE_CHANGED_DURING_CAPTURE.

### 9.4. Đọc transform và kiểm loại

[GetInstanceCount](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent?application_version=5.5) cung cấp số instance theo component. Với index từ 0 tới Count-1, gọi [GetInstanceTransform, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5), bật World Space=true và kiểm Boolean trả về. Nếu false thì READ_FAILED; không dùng Transform mặc định ở gốc làm dữ liệu thật.

Do TargetVolume identity đã được kiểm, transform world cũng là hệ lab. Không trừ một offset bằng tay sau đó lại inverse transform lần nữa. Nếu muốn vườn có transform tùy ý, cần thiết kế phép đổi hệ đầy đủ và bộ ca khác, không thêm một phép trừ vội để cứu ca nền.

Trước mọi phép Round, kiểm từng thành phần Location/Rotation nằm trong [-100000,100000] và từng thành phần Scale nằm trong [-10,10], bằng biểu thức `(v >= Min) AND (v <= Max)` rồi yêu cầu kết quả true. Đây là cổng miền hữu hạn của fixture, không phải một node đo chất lượng số. NaN không thỏa hai phép so và vô cực cũng ngoài miền; không chỉ viết nhánh “nếu lớn hơn Max thì lỗi”, vì cách ấy có thể bỏ lọt NaN. Dữ liệu không qua cổng là INVALID_NUMBER_OR_RANGE, không có giá trị 0 thay thế.

Scale X/Y/Z phải dương và gần nhau trong ScaleEpsilon. Dùng S=X sau cổng uniform; hoa 0.8≤S≤1.2, đá 0.7≤S≤1.1, xét epsilon chỉ để dung sai số. Pitch/Roll có hiệu góc chuẩn hóa tới 0 không quá AngleEpsilon; Yaw có thể ở biểu diễn tương đương -180 hoặc 180. Z của pivot gần 0 trong PositionEpsilon.

MeshPath được đọc từ đúng mesh ref đã phân loại. MeasuredRadiusBound=50*S là **cận từ mesh nguồn đã audit**, không phải phép đọc vertex runtime. Không gắn nhãn “bán kính mesh đo tự động”.

### 9.5. Truy về ô nguồn và kiểm toàn footprint

Từ Kind suy OffsetX=-1000 với hoa hoặc +1000 với đá. Tính chỉ số gần nhất sau khi số đã qua cổng miền:

```text
i = RoundToInt((X - OffsetX + 500) / 200)
j = RoundToInt((Y + 900) / 200)

require 0 <= i <= 5 and 0 <= j <= 9
ExpectedX = OffsetX - 500 + 200*i
ExpectedY = -900 + 200*j
require abs(X - ExpectedX) <= 35 + PositionEpsilon
require abs(Y - ExpectedY) <= 35 + PositionEpsilon

RadiusBound = 50 * S
require abs(X) - RadiusBound >= 400 - PositionEpsilon
require abs(X) + RadiusBound <= 1800 + PositionEpsilon
require abs(Y) + RadiusBound <= 1200 + PositionEpsilon
```

Bước Round chỉ tìm ứng viên ô, không tự cho phép offset rộng tới 100. Một điểm ở X=580 trong bồn phải gần ô X=500 nhưng lệch 80; phải fail JITTER_OUT_OF_RANGE. Không co vị trí nó về 535 để tiếp tục.

Lưu Candidate.Rows thành mảng đúng 120 phần tử và Seen thành 120 Boolean false. Ánh xạ CanonicalIndex=10*i+j với hoa, =60+10*i+j với đá. Nếu Seen[index] đã true thì DUPLICATE_CELL; giữ cả index nguồn đã có và index gây trùng trong chẩn đoán. Nếu chưa, Set Array Elem vào đúng index, không bật Size to Fit để che chỉ số sai.

Kết thúc phải có FlowerCount=60, PebbleCount=60 và toàn bộ Seen=true. Số lượng đúng nhưng thiếu ô phải không thể qua cổng coverage. CellId là chữ dễ đọc cho report; CanonicalIndex mới là vị trí lưu đã định nghĩa, không phải thứ tự engine trả về.

Mọi cận footprint đều dùng RadiusBound. Không chỉ yêu cầu |X|>300 ở pivot. Hai phép kiểm miền bồn và bounds ngoài giữ ý nghĩa riêng, dù với source đúng chúng đều được chứng minh bằng công thức trước đó.

### 9.6. Khoảng cách cặp và commit

Sau coverage, số row đã chốt đúng 120. Dùng hai For Loop với a=0..118, b=a+1..119; có 7140 cặp, không phải vòng lặp tới khi tình cờ tìm hết hàng. Tính dXY bằng khoảng cách hai vị trí bỏ Z; GapBound=dXY-RadiusA-RadiusB. Yêu cầu GapBound≥10-2*PositionEpsilon. Lưu MinimumGapBound cùng CellId cặp nhỏ nhất.

Phép kiểm này là cận bảo thủ theo hình tròn. Nó không nói hình mesh thật chạm ở đúng nơi đó hoặc đã chạy narrow-phase collision. Với fixture đúng, gap đủ do lưới/jitter, nên bước này giúp phát hiện một lỗi triển khai phép đọc hoặc một thay đổi không được nhận diện. Không tăng dung sai lên 20 cm để qua lỗi.

Khi mọi cổng và lượt đọc lại đều hợp lệ, điền metadata giá trị và commit Candidate một lần. Print String bật Print to Log xuất CaptureSerial, slot, ConfigKey, counts và min gap. Không in “graph deterministic” chỉ từ một capture. Trường trạng thái chỉ nói dữ liệu vừa đọc đáp ứng hợp đồng hình học.

## 10. So hai capture mà không nối nhầm instance

CompareSameConfig kiểm Busy, tăng ActionSerial và yêu cầu bAUsable/bBUsable cùng SnapshotA.bValid/B.bValid true. Nếu thiếu một slot thì CompareRejected(MISSING_CAPTURE), không lấy cảnh hiện tại làm slot thiếu.

Yêu cầu SourceRevision, ConfigKey, DeclaredSeed, TargetLabel và tổng số row của hai snapshot phù hợp. SourceEvidenceId phải hiện trong report để người đọc kiểm hai phiếu nguồn; nó có thể khác vì mỗi lần chụp có ảnh riêng. Hai chuỗi ConfigKey giống nhau chưa chứng minh mọi setting giống nhau: đó là điều kiện của phép thử do audit nguồn bảo vệ, không phải suy luận tự động của tiện ích.

Duyệt index canonical 0..119. So Kind/I/J/CellId/MeshPath; vị trí từng trục sai không quá PositionEpsilon, scale sai không quá ScaleEpsilon, yaw bằng hiệu góc chuẩn hóa không quá AngleEpsilon. Dùng Normalize Axis hoặc Normalized Delta Rotator cho góc; 179.999 và -180.001 có thể biểu diễn cùng hướng, không so trực tiếp bằng phép trừ thô gần vòng nối.

Không so SourceComponentLabel, SourceIndex hoặc CaptureSerial như dữ liệu nội dung: chúng có vai trò dấu vết, được phép khác. Không so ảnh bằng cảm giác. Lưu ChangedCells và FirstDifferenceReason; tối đa 120 hàng sai khác, không lưu log vô hạn.

```text
CompareSameConfig
  require usable A and B
  require declared config/source metadata compatible
  Differences = empty; capacity = 120
  for k = 0..119:
      compare canonical identity, mesh and numeric fields
      if mismatch: append one difference row for k with all relevant deltas
  if Differences empty:
      report CompareMatch(A.CaptureSerial, B.CaptureSerial, tolerances)
  else:
      report CompareDifferent(A.CaptureSerial, B.CaptureSerial, Differences)
  never modify either capture; release busy on every terminal path
```

CompareMatch nghĩa hai bản dữ liệu đã đọc khớp trong dung sai với khai báo nguồn đó. Nó không chứng minh bitwise equality, shader giống ảnh, chi phí bằng nhau hoặc tính lặp lại sau nâng cấp engine. Không dùng con số ChangedCells=0 để bỏ bước kiểm số lượng và ràng buộc trước đó.

## 11. Cleanup, bằng chứng và đường khôi phục

CaptureCleanup không gọi Cleanup của PCG. Người dựng thực hiện thao tác đó trên GardenVolume trong Editor và đợi xong, sau đó mới bấm kiểm. Hàm kiểm target/source identity, đọc cùng loại component inventory hai lần và yêu cầu tổng instance bằng 0. Component rỗng còn tồn tại không bị coi là một cây còn sống.

Nếu còn 12 instance, report CleanupNotEmpty(12). Không xóa chúng từ tiện ích hoặc báo “0 của loại mong đợi” trong khi còn mesh lạ. Đọc count của tất cả ISM trên TargetVolume, kể cả mesh ngoài danh mục; còn instance tức chưa empty theo phạm vi kiểm.

Khi chọn capture cleanup, hai cờ Usable của A/B không cần tự tắt vì đây không ghi lại hai snapshot; report phải nêu các snapshot là giá trị của cảnh cũ. Khi ClearSnapshots được dùng, nó chỉ hủy dữ liệu kiểm trong tiện ích, không dọn nội dung PCG. Hai nút không được có cùng tên “Reset” vì sẽ tạo kỳ vọng sai.

Nếu một ca Generated lỗi, phục hồi đúng GRL-R01, kiểm transform và mesh, Cleanup, Generate mới rồi capture vào slot đã bị vô hiệu. Không dùng Undo nhiều lần rồi đoán đang ở revision nào. Nếu phải khôi phục từ bản map đã lưu, ghi phiên mới và kiểm source audit lại.

Một hồ sơ ca tối thiểu có:

| Trường | Nguồn bằng chứng |
|---|---|
| CaseId, SourceRevision, ConfigKey | Phiếu cấu hình chốt trước thao tác |
| Engine/plugin/graph/mesh revision | Editor và manifest của người dựng |
| Volume transform, declared seed/node seeds | Details/ảnh audit thực |
| Grid/Move/Vary inspection | Point data của đúng Debug Object |
| CaptureSerial, counts, rows, min gap | Tiện ích đọc instance thực |
| Kết quả compare | Hai CaptureSerial và dung sai đã dùng |
| Hình cuối | Viewport của đúng ca, không thay row dữ liệu |
| Unknowns và NOT RUN | Phần chưa thực hiện, không điền bằng số dự kiến |

## 12. Bộ ca nghiệm thu: thay một yếu tố và giữ cả sai khác

Mỗi ca nền dùng nguồn GRL-R01 đã audit, không cộng dồn biến thể lỗi. Trước khi chạy ca âm tiếp theo, phục hồi nguồn rồi kiểm lại. Tất cả Observed trong bảng hiện là **NOT RUN**.

| Mã | Thiết lập / thao tác | Tiêu chí phải đối chiếu |
|---|---|---|
| P01 | Inspect Grid_Source trước spawn | 60 ô với đúng X/Y/Z và cell center |
| P02 | Generate seed 9101, CaptureA | 120 ô duy nhất, đúng mesh/bồn, mọi cận hợp lệ |
| P03 | Cleanup và Generate cùng nguồn/seed, CaptureB | CompareSameConfig ghi đúng A/B, không có sai khác vượt dung sai |
| P04 | Đổi chỉ Component Seed=9102 | Capture vẫn qua tất cả bất biến; không bắt mọi điểm phải đổi |
| P05 | Lặp lại độc lập seed 9102 | Phép so cùng config khớp hoặc giữ danh sách sai khác thật |
| P06 | Di chuyển TargetVolume 10 cm sau audit | CaptureInvalid trước đọc sâu vì identity không còn đúng |
| P07 | Thay một mesh bằng mesh ngoài refs | CaptureInvalid UNEXPECTED_MESH hoặc source audit dừng trước Generate |
| P08 | Bản ca âm tạo trùng một ô và mất ô khác | Tổng 120 không che DUPLICATE_CELL / coverage failure |
| P09 | Một vị trí lệch ô 80 cm theo X | JITTER_OUT_OF_RANGE, không được snap về ô |
| P10 | Tăng scale đủ làm footprint vào miền | Cổng scale hoặc footprint phát hiện, không chỉ xét pivot |
| P11 | GetInstanceTransform thất bại qua dữ liệu kiểm giả | READ_FAILED và slot unusable; ghi logic-only, không gọi là lỗi engine tái hiện |
| P12 | Capture chưa có SourceEvidenceId | Invalid cổng nguồn, không lấy label trống làm bằng chứng |
| P13 | Capture đang sửa/generate nguồn | Ca không đủ điều kiện; nếu phát hiện drift thì SOURCE_CHANGED_DURING_CAPTURE |
| P14 | CaptureB lỗi sau khi B cũ từng đúng | B cũ archived, Usable=false; Compare bị từ chối |
| P15 | Hai slot khác ConfigKey hoặc seed | CompareRejected, không âm thầm so như cùng nguồn |
| P16 | Hoán đổi thứ tự enumerate component/instance nhưng cùng tập transform | Ánh xạ canonical giữ kết quả, index chỉ dùng chẩn đoán |
| P17 | Cleanup đúng component và đọc empty | Tổng instance 0; component rỗng không thành CleanupNotEmpty |
| P18 | ClearSnapshots khi cảnh còn được sinh | A/B bị xóa, cảnh giữ nguyên; không tuyên bố đã Cleanup |
| P19 | Đưa hơn 256 instance vào nguồn ca âm | Dừng giới hạn trước vòng đọc từng instance, không cắt ở phần vừa |
| P20 | Hai giá trị yaw khác biểu diễn nhưng cùng hướng | So góc chuẩn hóa, không tạo sai khác giả qua ±180 |

P08/P09/P11/P16/P20 có thể được kiểm logic bằng một hàm EvaluateRows nhận mảng giá trị dựng, tách khỏi Capture engine. Hàm ấy gọi cùng ValidateRow/Coverage/Compare; report phải ghi SyntheticInput=true. Nó không được commit vào SnapshotA/B của ca Generated như thể đã đọc PCG. Tạo dữ liệu giả để kiểm guard là hữu ích, nhưng không chứng minh engine đã tạo tình huống đó.

P10 có hai loại: sửa source scale max vượt 1.2 phải bị source audit và scale guard phát hiện; thay mesh radius vượt hợp đồng có thể không bị transform reader biết, nên cần audit mesh. Không quảng cáo tiện ích như bộ kiểm đầy đủ mọi loại thay đổi asset.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả có thể có | Cách sửa / bằng chứng cần giữ |
|---|---|---|
| Lưới có số điểm lạ | Cell Corners, sai extent hoặc cull theo Volume làm mất oracle, nên thiếu điểm trước khi random | Inspect Grid_Source theo số ô/tọa độ; phục hồi đúng bảng rồi mới nối bước sau |
| Hai bồn ở giữa đường | Chưa dịch miền hoặc đọc nhầm output khiến một nguồn đúng số lượng vẫn đặt sai khu | Inspect Move_Flower/Move_Pebble theo tọa độ ở mục 5.3, chưa đổi seed để che lỗi dịch |
| Pivot ngoài đường nhưng cánh hoa lấn | Chỉ kiểm tâm, bỏ footprint sau scale nên guard cho qua một bố cục vi phạm miền | Audit bán kính từ pivot và kiểm cả mép trong; dùng ca thay scale để đối chiếu guard |
| Mesh bị nghiêng hoặc chìm | Pitch/Roll hoặc pivot đáy sai, nên Z điểm đúng vẫn trình bày sai asset | Khóa rotation, kiểm mesh/pivot rồi tạo revision mới; không nâng Z tay từng instance |
| Cùng seed nhưng cảnh khác | Nguồn/settings/generation khác khiến hai capture không còn đối chứng cùng điều kiện | Giữ manifest và tìm node đầu khác; thiếu revision thì dừng kết luận, không tăng epsilon |
| Compare báo khác hàng loạt | Ghép bằng instance index thay CellId tạo sai khác giả khi engine đổi thứ tự | Dùng canonical index và ca P16; giữ index engine chỉ làm dấu vết |
| Đủ 120 nhưng thiếu một góc | Ô trùng bù ô thiếu làm count tổng cho cảm giác đầy đủ giả | Seen và coverage phải qua trước compare; giữ cả ô trùng lẫn ô thiếu, không vá mảng |
| Capture lỗi mà UI vẫn báo A mới đúng | Reuse cờ valid cũ công bố lịch sử như kết quả thao tác vừa hỏng | Vô hiệu slot ngay khi capture được nhận, in CaptureSerial/reason mới; kiểm P14 |
| Cleanup xong vẫn thấy hoa | Sai target, debug point hoặc output khác chưa được kiểm khiến hình và inventory nói về hai tập | Tách debug/mesh và đọc toàn bộ ISM của đúng TargetVolume; ghi phạm vi thay vì ép report empty |
| ClearSnapshots làm người dùng tưởng dọn cảnh | Tên “Reset” mơ hồ khiến người dùng bỏ qua nội dung vẫn còn trong world | Hai nút có tên/phạm vi riêng; ca P18 đối chiếu dữ liệu A/B và cảnh trước–sau độc lập |
| Mesh đẹp nhưng đi qua cỏ khó chịu | Lấy hợp đồng trang trí thay kiểm camera/UX có thể chốt một cảnh khó sử dụng | Tạo câu hỏi quan sát riêng, ghi NOT TESTED nếu chưa thử; không gọi bounds check là playtest |
| 120 instance nên báo rẻ | Count bỏ qua shader, shadow, platform và frame cost khiến quyết định ngân sách thiếu chứng cứ | Giữ NOT MEASURED; lập phép đo có câu hỏi/điều kiện riêng trước khi chọn chất lượng |

## 14. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng; không cộng dồn thay đổi. Thứ tự đi từ tính một cận tới kiểm dữ liệu, xử lý vòng đời rồi quyết định bàn giao. Nộp phép tính hoặc bảng dữ kiện → quyết định → lý do/giới hạn trước khi mở lời giải; bài 4 thêm trạng thái theo thứ tự thao tác.

**Bài 1 — Cận mép trong.** Giữ tâm gần đường 500, jitter 35 và radius nguồn 50. Đổi scale max thành 1.3. Tính mép trong xấu nhất và xét miền footprint |X|≥400. Đủ đạt cận có nghĩa đã nghiệm thu mọi phần của revision cũ chưa?

**Bài 2 — Số lượng đánh lừa.** Một capture có 120 dòng, 60 hoa,60 đá; Cell Flower:2:4 xuất hiện hai lần và Flower:2:5 không có. Nêu trạng thái, dữ liệu giữ lại và việc có được dùng nó làm baseline không.

**Bài 3 — So theo ô.** A và B có cùng tập ô/transform nhưng B đảo thứ tự component và index. Một yaw của A là 180 độ, B là -180 độ. Nêu các trường phải so, trường không làm khóa và kết quả có điều kiện.

**Bài 4 — Capture thất bại.** B cũ từng hợp lệ. Lần bấm CaptureB mới gặp READ_FAILED ở row cuối. Người dựng bấm Compare ngay. Viết thứ tự trạng thái và nội dung report, không xóa bằng chứng B cũ.

**Bài 5 — Quyết định bàn giao.** Có ảnh cảnh đẹp, một capture đúng, hai seed được khai báo giống nhau nhưng phiếu thứ hai thiếu graph revision, và không có phép đo thiết bị. Lập ba hàng hình học, lặp lại và chi phí; mỗi hàng nêu “được kết luận / chưa được kết luận / bước tiếp” cùng bằng chứng tối thiểu cần bổ sung. Có được ký một PASS tổng cho cả ba không?

<details>
<summary>Lời giải bài thực hành</summary>

1. Radius max=65, mép trong=500-35-65=400, vừa đạt cận hình học lý tưởng. Nhưng scale 1.3 vượt hợp đồng 1.2 của GRL-R01 và giảm gap cặp: 130-65-65=0, không còn gap 10. Cần revision/bộ ca mới; không chọn một cận vừa đạt để bỏ các điều kiện khác.

2. DUPLICATE_CELL và coverage không đầy đủ; giữ hai dấu vết component/index và ô thiếu. CaptureInvalid, slot không usable. Không xóa dòng trùng hay copy ô hàng xóm rồi làm baseline, vì sẽ tạo dữ liệu không có từ nguồn.

3. So theo Kind/I/J và mesh, vị trí, scale, hiệu yaw chuẩn hóa trong dung sai. Component label/index không làm khóa; 180 và -180 cùng hướng. Nếu nguồn tương thích và mọi tiêu chí khác đạt thì CompareMatch, không suy bitwise equality hay engine khác cũng giống.

4. Khi thao tác mới được nhận, B usable=false. Candidate đọc thất bại không commit; B cũ có thể còn giá trị archived nhưng không được so. LastAction ghi CaptureInvalid với serial/reason của lần mới; Compare sau đó là CompareRejected. B cũ không trở thành kết quả capture vừa hỏng.

5. Bảng có thể viết như sau; không ký PASS tổng vì ba câu hỏi cần ba loại bằng chứng:

| Câu hỏi | Được kết luận | Chưa được kết luận | Bước tiếp và chứng cứ tối thiểu |
|---|---|---|---|
| Hình học | Capture đã nhận hỗ trợ các guard của đúng lần đọc/nguồn ấy | Ảnh không chứng minh cảm nhận hoặc mọi revision đều giữ đường | Giữ CaptureSerial, row/cận và manifest; quan sát riêng nếu cần kết luận UX |
| Lặp lại | Hai seed khai báo giống nhau | Chưa có đối chứng đủ nguồn khi thiếu graph revision | Bổ sung phiếu audit thực nếu còn truy nguyên được; nếu không, làm lại hai chu kỳ cùng nguồn và giữ cả hai serial |
| Chi phí | Chưa có số đo thiết bị | Không biết ngân sách render/CPU/bộ nhớ có đạt | Giữ NOT MEASURED; lập phép đo đúng platform, build và điều kiện trước quyết định |

Một bảng ghi rõ phần thiếu là đầu ra hợp lệ. Việc bổ sung chứng cứ không được biến thành chép Expected vào Observed hoặc đặt tên phiếu mới cho nguồn đã mất dấu.
</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao PCG point bounds không tự chứng minh footprint của mesh?
2. Vì sao fixture không thêm Self Pruning sau khi jitter?
3. Một cờ bSourceAudited=true xác nhận được điều gì?
4. Đọc inventory hai lần có làm capture nguyên tử với Editor không?
5. CleanupEmpty của tiện ích có bảo đảm RAM/GPU memory đã về 0 không?
6. Chưa chạy Unreal thì có thể bàn giao gì và phải giữ gì là NOT RUN?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Chúng là hai lớp dữ liệu; mesh, pivot, rotation, scale và material còn quyết định hình cuối. Cần audit source và dùng cận tương ứng.
2. Bài cần một instance mỗi ô. Pruning sẽ đổi hợp đồng và có thể làm seed ảnh hưởng coverage; khoảng cách đã được bảo vệ bằng kích thước cell/jitter.
3. Đó là khai báo của người dựng. Chỉ có giá trị khi nối tới phiếu/ảnh audit đúng revision; tiện ích không đọc được mọi setting từ cờ ấy.
4. Không. Nó bắt một số thay đổi quan sát được; nguồn tĩnh vẫn là tiền điều kiện. Không thấy drift không chứng minh không có drift.
5. Không. Nó chỉ nói không còn instance trong inventory/phạm vi đã đọc. Resource residency và bộ nhớ cần công cụ, mốc thời gian và câu hỏi đo riêng.
6. Có thể bàn giao đặc tả, graph dự kiến, phép tính, oracle và kế hoạch. Generate, capture engine, compare thực, cleanup thực, render/UX và hiệu năng chưa thực hiện không được đổi thành kết quả đã xác nhận.
</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] Đúng plugin, graph, map và revision, không có Volume trùng.
- [ ] TargetVolume identity; nguồn tĩnh trong lúc capture.
- [ ] Mesh radius/pivot/material và descriptor được audit thực.
- [ ] Grid/Move/Vary có bằng chứng inspect riêng.
- [ ] Đúng 60 ô mỗi nhánh và 120 ô duy nhất.
- [ ] Jitter, rotation, scale và toàn footprint qua cổng.
- [ ] Capture lỗi không để slot cũ tiếp tục usable.
- [ ] Compare giữ đúng hai CaptureSerial và dung sai.
- [ ] Không ghép nội dung bằng component/index của engine.
- [ ] Cleanup và ClearSnapshots không bị nhầm phạm vi.
- [ ] Synthetic input tách khỏi kết quả engine.
- [ ] Mọi phần chưa làm giữ NOT RUN/NOT TESTED/NOT MEASURED.
- [ ] Mỗi cổng bàn giao nối được graph/row với cùng revision và CaptureSerial.
- [ ] Không ký PASS chung khi capture, đối chứng hoặc bằng chứng chi phí còn thiếu.

## 17. Tài liệu tham khảo

- [PCG Overview, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-overview?application_version=5.6): thiết lập plugin, graph và inspection.
- [PCG Node Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6): tra các node đang dùng, không chép thêm workflow khác.
- [Create Points Grid Settings, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/UPCGCreatePointsGridSettings?application_version=5.5): đối chiếu trường cấu hình lưới.
- [Point Position, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/EPCGPointPosition?application_version=5.5): phân biệt CellCenter và CellCorners.
- [Transform Points Settings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGTransformPointsSettings?application_version=5.5): tra offset, rotation, uniform scale và seed.
- [Instanced Static Mesh Component, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent?application_version=5.5): tra component và số instance.
- [Get Instance Transform, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5): kiểm Boolean và World Space khi đọc instance.

Các link được đối chiếu ở phiên bản ghi trong nhãn. Engine của người học chưa được xác định; nếu node hoặc UI khác, kiểm đúng nhánh tài liệu và ghi version vào hồ sơ. Số cấu hình, dung sai và acceptance trong bài là hợp đồng của fixture, không phải giá trị mặc định Epic cam kết hay kết quả đã chạy.
