# Tạo LOD và lựa chọn Nanite theo loại hình học cùng nền tảng đích

> **Trọng tâm:** Bật Nanite hoặc giảm triangle count chưa chứng minh hình đạt và chạy rẻ hơn. Bài dựng một vòng trưng bày ảo, so ba biểu diễn cùng nguồn rồi bàn giao quyết định có điều kiện.
>
> **Nguyên tắc cốt lõi:** Tách nguồn, cấu hình yêu cầu, render được quan sát và chi phí thực. Chỉ so ở cùng view và môi trường; ảnh đẹp không thay trace, checkbox không thay qualification.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt LOD truyền thống, giảm hình học lúc biên soạn, Nanite và fallback của asset Nanite.
- Tạo chuỗi LOD có ngưỡng screen size được ghi rõ, giữ pivot, slot vật liệu và hình dạng quan trọng.
- Nhận ra loại hình học, kiểu vật liệu và cách biến dạng khiến một phép thử Nanite không còn tương đương với trường hợp cơ bản.
- Lập hồ sơ engine, RHI, shader model, renderer và thiết bị thay vì suy hỗ trợ từ tên hệ điều hành.
- Dựng bộ quan sát Blueprint cố định view, chọn đúng một biểu diễn và đọc lại đầu vào trước khi cấp quyền thu ảnh.
- Tách kiểm ảnh tĩnh, kiểm chuyển tiếp, profiling và kiểm bản đóng gói thành các cổng độc lập.
- Bàn giao lựa chọn LOD hoặc Nanite với phạm vi áp dụng, phương án dự phòng và câu hỏi còn mở.

Bài thuộc chương **Nhập tài nguyên** của module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Phần chính dùng Static Mesh và Blueprint; không yêu cầu viết renderer, không triển khai skeletal Nanite, foliage, WPO, phá vỡ hay nội dung chiến đấu.

**Giới hạn xác nhận:** chưa thực hiện DCC/import/build, chạy Unreal, cook hoặc đo fixture. Runtime giữ **NOT RUN**, cost **NOT MEASURED**. Hình học/ngưỡng/dung sai là dữ kiện thiết kế; phép tính tay không phải số đo engine.

## 1. Chọn bài toán trước khi chọn kỹ thuật

Bảo tàng ảo có một tác phẩm dạng vòng đứng. Khách có thể nhìn gần miệng lỗ, lùi tới cuối phòng rồi chuyển sang màn hình nhỏ hơn. Người thiết kế muốn giữ đường bao, không làm lỗ biến dạng rõ khi đổi mức chi tiết và không trả chi phí không cần thiết cho các phần không thể thấy.

Trước tối ưu, chốt screen coverage, view gần nhất, số instance, material và renderer. Chi tiết trên đường bao cần phép kiểm khác với chi tiết chỉ thấy dưới ánh sáng xiên.

### 1.1. Phiếu quyết định trước khi biên soạn

Tạo phiếu bằng văn bản, chưa điền số đo:

| Trường | Giá trị ban đầu |
|---|---|
| FixtureRevision | LNC-R01 |
| Vật thể | Vòng đứng, Opaque, không chuyển động/luật collision |
| Biểu diễn | REF, TRAD_AUTO, NANITE_CANDIDATE |
| Quyết định | DEFERRED_UNTIL_EVIDENCE |
| Runtime/Cost | NOT RUN / NOT MEASURED |

### 1.2. Điều kiện loại trừ có ích hơn danh sách mẹo

Nếu yêu cầu cốt lõi là nhìn xuyên một lớp kính, đừng thay kính thành Opaque chỉ để được dùng Nanite rồi coi chất lượng tương đương. Nếu cần biến dạng, hãy đọc hỗ trợ của đúng phiên bản và loại tài nguyên trước khi đưa vào phép so. Bài cơ bản cố ý chọn mesh tĩnh đặc để giảm số yếu tố thay đổi; không dùng kết quả này quyết định cho tóc, lá, vải hay nhân vật.

## 2. Mô hình tư duy: bốn biểu diễn, nhiều loại bằng chứng

### 2.1. LOD truyền thống là một tập mesh được chọn theo điều kiện nhìn

Chuỗi LOD thường giữ một hình chi tiết cao và các hình đơn giản dần. Chỉ số bắt đầu từ LOD0. Asset giữ các mức; component và cấu hình nền tảng có thể ảnh hưởng mức thực dùng. Tài liệu [Creating and Using LODs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-lods-in-unreal-engine?application_version=5.6) nhấn mạnh screen size, không phải một bán kính cố định tính bằng mét.

Vì vậy D=1200 cm trong bài chỉ là điểm đặt camera để lặp lại. Không gọi nó “khoảng cách LOD2”. Muốn biết mức nào đang được chọn, đọc thông tin/visualization tương ứng trong đúng view; một report vị trí camera không có quyền tự suy chỉ số render.

### 2.2. Nanite không phải một nút tạo thêm bốn LOD thủ công

Nanite dùng một biểu diễn hình học khác cho việc render chi tiết thích ứng. Bài không gán “Nanite LOD3” theo khoảng cách. Chỉ kiểm rằng asset được biên soạn đúng, môi trường đã được thẩm định và bằng chứng render phù hợp. Không so một số Nanite visualization trực tiếp với triangle count của LOD asset rồi kết luận thời gian GPU.

Đọc [Nanite UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-virtualized-geometry-in-unreal-engine?application_version=5.6) khi kiểm hỗ trợ. Fixture chỉ dùng Static Mesh Opaque không biến dạng; nhánh khác cần qualification riêng.

### 2.3. Fallback không phải bản sao chắc chắn của nguồn

Mesh fallback là dữ liệu cần kiểm riêng khi đường Nanite không được dùng hoặc khi một hệ khác cần hình học tương ứng. Một fallback tạo tự động quá thô có thể làm lỗ nhỏ đi; việc ảnh Nanite ở máy tác giả đẹp không bù lỗi ấy. Bài có cổng fallback độc lập, không đợi tới cuối dự án mới kiểm.

### 2.4. Các loại số không có cùng mẫu số

| Dữ liệu | Trả lời điều gì | Không chứng minh |
|---|---|---|
| Triangle count từng LOD | Độ lớn hình học đã biên soạn | Tam giác thực của mọi frame |
| Threshold trong asset | Chính sách yêu cầu | Điểm chuyển đã quan sát ở máy đích |
| Cờ Nanite | Asset có yêu cầu hỗ trợ | Render path đang hoạt động |
| Is Visible của component | Trạng thái component trong ngữ cảnh | Pixel đã xuất hiện trên ảnh |
| Ảnh cùng view | Sai khác nhìn thấy ở view đó | Chi phí hoặc hành vi giữa hai ảnh |
| Frame time/trace | Chi phí trong protocol đã ghi | Mọi phần cứng hoặc mọi cảnh |
| Asset size/cook report | Dung lượng của cấu hình đó | Bộ nhớ GPU resident của một frame |

## 3. Quy trình: từ nguồn tới quyết định có điều kiện

```mermaid
flowchart TD
    A[Chốt vật thể và nền tảng] --> B[Biên soạn nguồn và audit]
    B --> C{Nguồn đạt hợp đồng?}
    C -->|Không| D[Sửa nguồn tạo revision mới]
    D --> B
    C -->|Có| E[Tạo REF và chuỗi TRAD]
    E --> F[Kiểm từng mức và screen size]
    F --> G[Biên soạn ứng viên Nanite]
    G --> H{Môi trường đủ điều kiện?}
    H -->|Chưa| I[Giữ nhánh Nanite chưa xác nhận]
    H -->|Có| J[Đọc bằng chứng render]
    I --> K[Kiểm fallback và đích truyền thống]
    J --> K
    K --> L[Cùng view cùng điều kiện]
    L --> M[Kiểm ảnh tĩnh]
    M --> N[Kiểm chuyển tiếp riêng]
    N --> O[Profiling theo protocol]
    O --> P{Đủ bằng chứng chất lượng và cost?}
    P -->|Không| Q[Hoãn hoặc yêu cầu dữ liệu]
    P -->|Có| R[Chọn có phạm vi và lưu Unknowns]
```

## 4. Sản phẩm mẫu: Museum Ring Representation Lab

Sản phẩm bàn giao gồm một bộ nguồn vòng trang trí, ba Static Mesh, một map đối chiếu, Camera Actor, PlayerController và Lab Manager. Lab chỉ quản lý biểu diễn và view; người dựng dùng công cụ Editor để xác nhận LOD/Nanite, tự thu ảnh và trace thật. Không có hàm Blueprint tự ký “ảnh đạt”.

### 4.1. Danh mục asset và phạm vi sở hữu

| Tên đề xuất | Loại | Vai trò |
|---|---|---|
| RingSource-R01 | Nguồn DCC của người học | Nguồn hình học có thông số |
| SM_Ring_REF | Static Mesh | Một LOD chi tiết cao, Nanite tắt |
| SM_Ring_TRAD | Static Mesh | Chuỗi bốn LOD truyền thống |
| SM_Ring_NAN | Static Mesh | Ứng viên Nanite cùng nguồn |
| M_RingUnlit | Material | Ảnh đường bao cơ bản, Opaque/Unlit |
| M_RingShaded | Material | Nhánh shading riêng, không dùng lẫn với cơ bản |
| BP_RingRig | Actor | Giữ ba mesh component cùng transform |
| BP_RingView | Actor + Camera | View chính thức của lượt |
| BP_RingLab | Actor | Quyền nhận lệnh, serial, timer và report |
| BP_RingPC | PlayerController | Route phím, không tự sửa component |
| GM_RingLab | GameModeBase | Chọn PC, không sinh Character di chuyển |
| L_RingLab | Level | Cảnh nhỏ tĩnh, không World Partition/streaming trong bài |

### 4.2. Nguồn vòng có thể dựng lại

Tạo một torus trong DCC. Thông số dưới đây mô tả **hình học cuối trong hệ Unreal theo cm**:

- Tâm vòng C=(0,0,60), mặt phẳng lớn XZ.
- Bán kính từ tâm tới tâm ống R=50; bán kính ống r=10.
- Lỗ giữa có bán kính 40, đường kính ngoài 120.
- Local pivot ở (0,0,0), sát mặt sàn bên dưới vòng.
- Số đoạn vòng lớn M=256; số đoạn quanh tiết diện N=128.
- Một material slot, mặt liên tục, không WPO, không alpha card.
- Normal hướng ra ngoài, smoothing nhất quán; UV không phải công cụ tạo thêm lỗ.

Có thể dựng bằng Torus của DCC rồi quay, dời vertex và apply transform đúng thứ tự. Đừng chỉ dời origin mà để toàn bộ mesh còn ở tâm cũ. Khi export, ghi đơn vị, trục, transform, lựa chọn object và exporter version. Nếu DCC dùng mét, R=0,5 m và r=0,1 m trước bước chuyển đơn vị.

Công thức sau là oracle của thiết kế, không phải script bắt buộc chạy. Với u=2πi/M và v=2πj/N:

```text
x = (50 + 10*cos(v))*cos(u)
y = 10*sin(v)
z = 60 + (50 + 10*cos(v))*sin(u)
i = 0..255, j = 0..127; nối vòng ở cả hai chiều
```

Tạo quad giữa (i,j), (i+1,j), (i+1,j+1), (i,j+1), index quay modulo; triangulate không thêm vertex hình học. Kiểm hướng normal của exporter thay vì chấp nhận winding suy từ một ảnh. M×N quad tương ứng 65.536 triangle sau chia đôi, trước bất kỳ reduction nào. Render vertex count có thể khác số vị trí nguồn do seam/normal/UV; không báo lỗi chỉ vì hai loại count không bằng nhau.

Miền nguồn mong muốn là X[-60,60], Y[-10,10], Z[0,120]. Đây là min/max của dữ kiện thiết kế, không phải cam kết import đã giữ đúng. Trong Editor, đọc bounds local và xem pivot trước khi đặt instance. Cho dung sai nhập ±0,1 cm ở mỗi mặt cho fixture; sai 100 lần hoặc trục Y/Z đảo không được “sửa” bằng Scale Actor.

### 4.3. Map và view có tọa độ rõ

Đặt Rig tại origin với Actor scale=(1,1,1). Ba component REF/TRAD/NAN đều relative location/rotation zero, scale one. Không đặt ba bản cạnh nhau để chụp cùng lúc, vì mỗi bản sẽ có vị trí màn hình, ánh sáng và góc nhìn khác. Lab bật đúng một component; đối chứng thay qua lại tại cùng vị trí.

Camera dùng Perspective, FOV=60 độ, không post-process động, không camera shake, không input look/move. Cố định cửa sổ 1920×1080 cho nhóm ảnh đầu tiên và ghi Screen Percentage/AA/scalability thực. Nếu độ phân giải khác, mở nhóm hồ sơ mới; không resize viewport giữa REF và TRAD rồi so mép như cùng điều kiện.

| StationId | Location camera (cm) | Rotation (Pitch,Yaw,Roll) | Mục đích |
|---|---|---|---|
| F_NEAR | (0,-180,60) | (0,90,0) | Mép ngoài/lỗ chính diện |
| F_MID | (0,-600,60) | (0,90,0) | Đổi LOD khi vật nhỏ hơn |
| F_FAR | (0,-1800,60) | (0,90,0) | Kiểm mất lỗ/đường bao |
| S_NEAR | (180,-180,60) | (0,135,0) | Độ dày và bề mặt xiên |
| S_MID | (600,-600,60) | (0,135,0) | Cùng ý đồ nhìn, vật nhỏ hơn |

Trục forward của Camera trong Unreal là +X; yaw=90 hướng +Y. Từ S_NEAR tới tâm C có vector (-180,180,0), nên yaw=135. Không nhập nhầm yaw=-45 và dùng ảnh không thấy vòng để đánh giá LOD.

### 4.4. Hai material profile không được trộn

Profile SHAPE dùng M_RingUnlit, Blend Mode=Opaque, Shading Model=Unlit, Emissive Color=(0,65;0,65;0,65) theo RGB tuyến tính. Không texture, normal map, opacity hay WPO. Nó giúp nhìn hình bao nhưng không kiểm normal/shading.

Chốt material trước world mới. SURFACE dùng Opaque/Default Lit, xám, Metallic=0/Roughness=0,8, không normal/WPO. Một Directional Light Movable rotation=(-35,-40,0), intensity khởi đầu 3 lux và Sky Light có cấu hình lưu. Nếu chỉnh ánh sáng/exposure, tăng LightingRevision cho cả ba phương án; đây không là tiêu chuẩn chiếu sáng thực.

### 4.5. Năm quyết định thiết kế và ngoại lệ

| Quyết định | Lý do | Đánh đổi và cách kiểm |
|---|---|---|
| Ba asset cùng nguồn | Tách phạm vi chỉnh reduction/Nanite | Đòi manifest; REF import sai thì cả phép so vô nghĩa |
| Ba component cùng pose, một visible | Giữ cùng view và vị trí | Asset vẫn loaded; không dùng để đo package/memory đơn phương án |
| Station cố định | Lặp được góc nhìn | Không kiểm toàn bộ chuyển động; cần protocol chuyển tiếp riêng |
| Lab không tự suy render LOD | Tránh biến ý định thành “số đo” | Người dựng phải lưu visualization và view thật |
| Quality và cost tách nhóm | Không lấy hình đẹp ký performance | Bàn giao nhiều trạng thái thay một checkbox tổng |

Ngoại lệ: môi trường chưa xác nhận thì REF/TRAD vẫn được thử nếu nguồn đạt; Request NAN trả PATH_NOT_QUALIFIED, không tăng serial. Tiếp tục phần không bị chặn, không tự gán qualification từ ảnh object xuất hiện.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–8 triển khai cùng một Museum Ring Representation Lab: nguồn có oracle → ba asset → chọn một biểu diễn và view → đọc lại cấu hình → thu bằng chứng render → so chất lượng và chi phí → quyết định có phạm vi. Đầu vào là LNC-R01, bộ station/profile và manifest nguồn; đầu ra không chỉ là ảnh vòng, mà là asset/graph cùng hồ sơ phân biệt điều đã kiểm với điều chưa biết.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Topology, miền local, pivot, slot và revision đúng cho cả ba asset | Sửa nguồn rồi audit lại; không dùng scale của Rig để hợp thức hóa import sai |
| Biên soạn | Bốn mức TRAD/count thực/screen size, build NAN và fallback cùng AssetRevision | Giữ lỗi từng biểu diễn; tỷ lệ reduction hoặc checkbox không thay output đã đọc |
| Nhận và đặt | Một ACCEPT/serial, đúng owner, Variant/Station và một component visible | REJECT giữ dữ liệu; sai binding phải dừng, không chọn component gần giống |
| View | Ba snapshot hợp lệ sau warmup, đúng camera/viewport và fresh readback khi P | Giữ row lỗi/timeout; ViewConfirmed chưa xác nhận pixel, render path hay streaming settle |
| Render và chất lượng | Qualification, visualization, ảnh sạch/rubric và protocol static/transition riêng | Giữ PATH_NOT_QUALIFIED hoặc NOT OBSERVED đúng phần; ảnh tĩnh không bù chuyển tiếp |
| Quyết định và chuyển giao | Nhóm cost cùng hợp đồng, report, raw evidence, Unknowns và cleanup đúng owner | Chưa đo giữ NOT MEASURED; không lấy budget đạt bù lỗ biến dạng hoặc target chưa thử |

Năm lựa chọn ở mục 4.5 có dấu vết riêng: nguồn chung ở manifest, cùng pose ở transform, station ở snapshot, giới hạn của Lab ở schema và quality/cost ở hai bộ hồ sơ. Người nhận cần lần theo được một RequestSerial tới đúng ảnh/trace; chỉ có tên station hoặc ảnh không revision thì chưa đủ nối bằng chứng.

**Ngoại lệ cần bàn giao rõ:** TRAD ở S_NEAR có ViewConfirmed và đủ ảnh nhưng lỗ không đạt rubric; nhóm timing giả sử vẫn đạt budget. Đây là một lượt quan sát có thể dùng để tìm lỗi, không phải phương án giao hàng đã đạt. Giữ ảnh sai, count/settings, raw metric và lý do hoãn; thử sửa hình hoặc ngưỡng trong revision mới rồi hồi quy đúng view, không bỏ S_NEAR khỏi hợp đồng để cứu con số.

## 5. Biên soạn REF, TRAD và ứng viên Nanite

### 5.1. Import và audit nguồn trước khi nhân bản

Import nguồn một lần vào thư mục thử riêng. Chọn importer cụ thể của engine thực và ghi cấu hình, không trộn preset từ phiên bản khác. Tắt Nanite trên nguồn REF, chỉ một LOD. Không tự sinh collision hoặc lightmap dữ liệu không cần cho phép kiểm này rồi giả định nó không ảnh hưởng build/dung lượng.

Mở Static Mesh Editor, kiểm min/max local, pivot, normal, một slot, material profile và tam giác thực. Bật wireframe hoặc chọn từng vùng khi cần để tìm mặt đảo, không chỉ nhìn ảnh material. Lưu ImportId, SourceRevision, file xuất và setting có thể lặp. Nếu source count khác 65.536, điều tra topology/export; không thay oracle bằng count mới mà không lý do.

### 5.2. Tạo bốn mức truyền thống

Trong TRAD, dùng công cụ Static Mesh Automatic LOD Generation của Editor. [Hướng dẫn UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-mesh-automatic-lod-generation-in-unreal-engine?application_version=5.6) mô tả reduction và LOD Group. Bài dùng cấu hình riêng để nhìn rõ các yếu tố; production có thể chuẩn hóa nhóm sau khi biết yêu cầu.

Đặt Number of LODs=4, Apply Changes. Khai báo mỗi mức giảm từ LOD0 nếu công cụ cho chọn Base LOD; kiểm UI/version thực trước khi điền. Không vô tình lấy 12,5% của LOD1 rồi gọi là 12,5% nguồn. Nếu workflow của engine dùng nguồn kế thừa khác, ghi nó và lập lại cận kỳ vọng.

| Mức | Tỷ lệ yêu cầu so LOD0 | Screen Size khởi đầu | Mục đích |
|---|---|---|---|
| LOD0 | 100% | 1,0 | Đối chứng chi tiết |
| LOD1 | 50% | 0,40 | Giữ cong tương đối gần |
| LOD2 | 12,5% | 0,18 | Giảm rõ ở kích thước nhỏ |
| LOD3 | 3,125% | 0,06 | Phương án xa để kiểm giới hạn |

Tắt Auto Compute LOD Distances cho bài kiểm ngưỡng thủ công, ghi screenshot của bốn giá trị. Các tỷ lệ là đầu vào reduction, không bắt buộc output chính xác 32.768/8.192/2.048 triangle. Ghi count thực và shape; giới hạn thuật toán, topology và cấu hình có thể làm output khác con số chia tay.

Ở Static Mesh Editor, ép preview lần lượt từng LOD, giữ góc và zoom. Kiểm lỗ thông, đường bao và vùng đỉnh/đáy. Bản tự chọn Auto chỉ được dùng sau khi từng mức đủ điều kiện. Đừng đổi material khác màu cho mỗi LOD trong ảnh chất lượng; nó có thể giúp debug nhưng sẽ che phép so shading thực.

### 5.3. Force LOD là công cụ chẩn đoán, không phải bằng chứng Auto

Trong component, Forced LOD Model=0 nghĩa Auto; giá trị dương n ép mức n-1 theo [UStaticMeshComponent, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5). Bài để cả REF/TRAD ở 0 trong Lab; REF chỉ có một mức.

Một ca âm riêng có thể set TRAD Forced LOD Model=3 để thấy mức LOD2 ở gần, rồi khôi phục 0. Không quên khôi phục và báo “Auto không chịu lên LOD0”. Ghi rõ forced preview, request trên component và quan sát render là ba thông tin. Số đang force không phải getter chứng minh Nanite đã chọn mức tương ứng.

### 5.4. Biên soạn NAN không phá nguồn đối chứng

Mở NAN và bật Enable Nanite Support, Apply/Save theo UI thực. Giữ source đầy đủ cho vòng đầu, chưa thử trim. Ghi BuildId/asset revision và settings vào manifest. Chỉ sau build được kiểm lỗi mới dùng asset cho nhánh Nanite; hộp checkbox đã bật chưa đủ.

Bài chọn fallback khởi đầu với chính sách giữ khoảng một nửa số triangle nguồn, error mục tiêu được ghi rõ theo UI. Không đưa một “số mặc định chung” vào mọi engine. Có thể đọc schema [MeshNaniteSettings UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MeshNaniteSettings?application_version=5.6) để đối chiếu field, không yêu cầu chạy Python. Lưu giá trị hiển thị và đơn vị: 50% trên UI khác 0,5 của một API dùng fraction.

Dùng preview fallback trong Static Mesh Editor để kiểm riêng hình bao và lỗ ở các góc quy định. Nếu thất bại, tăng chất lượng fallback hoặc quyết định nhánh target truyền thống dùng TRAD riêng. Không đặt Keep Triangle Percent=0 theo một mẹo trên mạng khi chưa đọc ngữ cảnh custom fallback của đúng engine.

### 5.5. Hồ sơ biên soạn phải đọc được ngoài máy tác giả

Manifest mỗi asset có SourceRevision/path, NaniteEnabled, LODCount/base/reduction, screen sizes/MinLOD, component ForcedLOD, fallback/material/build và ActualCounts. Giữ ước lượng tách output thực.

## 6. Blueprint quan sát: đặt đúng đầu vào trước khi thu bằng chứng

Lab này là một công cụ **điều khiển và đọc lại cấu hình view**, không phải profiler hoặc bộ truy cập dữ liệu renderer. Nó không trả render LOD hiện hành, số cluster Nanite hay GPU memory. Trường nào chưa có công cụ đo phải giữ NOT INSTRUMENTED.

### 6.1. Rig và Camera Actor

BP_RingRig có SceneRoot và đúng ba StaticMeshComponent đặt tên RefMesh, TradMesh, NanMesh. Mỗi component dùng đúng asset trong bảng 4.1, transform relative identity, mobility Movable để có thể thay visibility trong phiên. Cả ba No Collision, không physics, không navigation, không shadow trong profile SHAPE; Hidden in Game=false và không gắn thêm child.

BP_RingView có SceneRoot làm root, CameraComponent relative identity, FOV=60, Perspective. Không Tick, không auto-activate camera khác, không dùng Pawn camera control rotation. Lab là bên duy nhất gọi SetActorLocationAndRotation lên View. Actor scale one trong cả source và runtime.

L_RingLab có một Rig, một View, một Lab; không cần Pawn di chuyển. GM_RingLab chọn BP_RingPC và Default Pawn Class=None. Trong BP_RingPC tắt Auto Manage Active Camera Target theo cấu hình class. Nếu engine/template vẫn sinh đối tượng khác, audit nó và bảo đảm view target là View của bài; không giả định None ở một ô đủ loại mọi ảnh hưởng.

### 6.2. Enum, struct và state

Tạo các Enum:

- E_RingVariant: REF, TRAD_AUTO, NANITE_CANDIDATE.
- E_RingStation: F_NEAR, F_MID, F_FAR, S_NEAR, S_MID.
- E_RingStage: Unbound, Ready, Settling, Review, Fault, Closed.
- E_RingOutcome: None, ViewConfirmed, Invalid, Cancelled.

Tạo ST_RingViewSample: RequestSerial và SampleSeq integer; GameNow/Elapsed double hoặc real của Blueprint; RequestedVariant, Station; ObservedViewTarget string; CameraLocation Vector; CameraRotation Rotator; CameraFOV real; ViewportX/Y integer; VisibleRef/Trad/Nan bool; MeshRefsMatch, MaterialRefsMatch, RigPoseMatches, CameraMatches bool; Reason string.

ST_RingReport giữ RequestSerial, Variant, Station, SourceRevision, AssetRevision, MaterialProfile, PlatformEvidenceId, FirstSample, LastSample, SampleCount, Outcome, Reason và EvidenceStatus. Nó chỉ chứa giá trị và nhãn, không lưu component hoặc Actor trong report. Reference vận hành nằm trong Lab và được dọn khi Close.

Biến của BP_RingLab:

| Biến | Giá trị/hợp đồng |
|---|---|
| RigRef, ViewRef | Instance Editable, assign đúng Actor trong level |
| ExpectedREF/TRAD/NAN | Ba Static Mesh khác path, không null |
| ExpectedMaterial | Một material profile chốt trước Play |
| OwnerPC | Chỉ được bind một lần, đúng BP_RingPC |
| Stage | Unbound ban đầu |
| bNanitePathQualified | false ban đầu; chỉ sửa sau audit môi trường có hồ sơ |
| PlatformEvidenceId | String, mô tả cấu hình đã đối chiếu; không phải kết quả tự đo |
| SourceRevision/AssetRevision | Không rỗng, dùng đúng manifest |
| RequestSerial | 0, chỉ tăng khi ACCEPT |
| bRequestActive/bTerminalWritten | false/false |
| Rows | Array ST_RingViewSample, tối đa 64 |
| PollHandle | TimerHandle do Lab sở hữu |
| StartedGameTime/PreviousGameTime | Chỉ có nghĩa khi request active |
| StableCount | 0 cho mỗi request |
| CurrentVariant/CurrentStation | Lựa chọn đã chốt cho request |
| ExpectedWidth/ExpectedHeight | 1920/1080 cho nhóm đầu; không sửa trong session |
| LastReport | Giá trị cuối; REJECT không tự xóa |

Giữ một ExpectedRigTransform từ nguồn R01 là identity. Không lấy transform đang sai lúc BeginPlay rồi gọi nó “expected”. Camera expected lấy từ DecodeStation, không từ vị trí vừa set. Hai đường có nguồn độc lập mới có ý nghĩa đối chiếu.

### 6.3. Helpers có hợp đồng đủ cụ thể

**DecodeStation** nhận Enum, trả Found, ExpectedLocation, ExpectedRotation. Dùng Switch on E_RingStation và các số bảng 4.3. Mọi giá trị không thuộc năm nhánh trả Found=false; không trả tọa độ zero như một station ngầm.

**SelectComponent** nhận Variant, trả đúng một trong ba component của Rig. Kiểm Is Valid RigRef trước Get component. Không tìm component bằng tên String của người dùng. Enum không hợp lệ trả false và không thay state.

**NearlySameRotation** lấy Normalized Delta Rotator của hai Rotator, rồi kiểm abs từng Pitch/Yaw/Roll ≤0,05 độ. Không lấy yaw 359,99 trừ 0 thành sai khác gần 360 độ. Đây là dung sai của fixture, không phải sai số renderer.

**ValidateBinding** kiểm OwnerPC, RigRef, ViewRef và Camera hợp lệ; OwnerPC.LabRef==self; ba mesh asset refs khớp; cả ba relative transform identity trong dung sai 0,01 cm/0,01 độ/0,0001 scale; Rig world identity. Kiểm ExpectedMaterial không null và Get Material(0) của cả ba đúng reference. Không gọi chức năng này là audit mọi geometry: nó không đọc nguồn FBX hay giảm LOD.

**SetOnlyVariant** trước hết gọi Set Visibility(false,false) trên cả ba. Sau đó chọn component hợp lệ và gọi Set Visibility(true,false). Không Toggle Visibility vì request lặp sẽ tạo kết quả khác. Hàm không gọi SetStaticMesh hoặc đổi material. Khi không chọn được component, để cả ba false, trả failure và đi Fault.

**HideAll** là ba setter false ở trên, idempotent; nó không unload asset hoặc thu hồi memory. Không đổi Hidden in Game/Actor hidden trong runtime của bài. Các cờ khác phải được audit trước khi Play, còn readback visibility vẫn được lưu như bằng chứng hạn chế.

### 6.4. PC bind một Lab và route input

BP_RingPC BeginPlay gọi Get All Actors of Class BP_RingLab **một lần**, require Length==1 rồi cast/store LabRef. Không Tick để tìm Lab. Gọi Lab.BindOwner(self). Nếu false, clear LabRef và Print String SETUP_REJECTED cùng reason; không cho phím chạy qua đường khác.

BindOwner chỉ nhận khi Stage=Unbound, Caller đúng BP_RingPC hợp lệ và Caller.LabRef==self. Nó lưu OwnerPC; gọi Get All Actors of Class cho BP_RingRig/BP_RingView một lần, require mỗi mảng đúng một phần tử chính là RigRef/ViewRef. Sau đó gọi ValidateBinding, kiểm các metadata không rỗng và profile hợp lệ. Nếu thất bại, Stage=Fault, HideAll, không mở quyền request. Nếu đạt, lưu PreviousViewTarget=OwnerPC.GetViewTarget, đặt view bằng Set View Target with Blend tới ViewRef với BlendTime=0, rồi Stage=Ready. Chưa cấp ViewConfirmed vì camera manager có thể cập nhật sau đường gọi.

[SetViewTargetWithBlend UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5) là thao tác đổi view target, không là lời hứa pixel đã được render tại thời điểm node trả về. Settling sẽ đọc camera thực.

Trong PC tạo DesiredVariant=REF và DesiredStation=F_NEAR. Các key event Pressed:

- 1/2/3 chỉ đổi DesiredVariant lần lượt REF/TRAD_AUTO/NANITE_CANDIDATE rồi gọi SubmitCurrent.
- F1/F2/F3/F4/F5 đổi DesiredStation theo thứ tự bảng rồi SubmitCurrent.
- R gọi lại SubmitCurrent để lặp cùng lựa chọn với serial mới.
- P gọi Lab.PrintObservationLabel(self), không chụp file ảnh.
- C gọi Lab.CloseSession(self).

SubmitCurrent kiểm Is Valid LabRef, gọi Lab.RequestView(self,DesiredVariant,DesiredStation), Print result Accepted/Reason. Desired là ý định UI; nếu BUSY, nó có thể giữ giá trị người dùng muốn nhưng không đổi Current của request đang chạy. Không tự xếp hàng khi request đang Settling. Sau BUSY người dùng bấm R nếu còn muốn gửi lựa chọn đó.

## 7. RequestView, settling và terminal hữu hạn

### 7.1. Nhận lệnh trước khi sửa cảnh

RequestView có output Accepted=false và Reason mặc định. Thứ tự guard:

1. Caller phải bằng OwnerPC và Caller.LabRef==self; mọi ref cần dùng phải valid.
2. Stage=Ready hoặc Review; Settling trả BUSY, Closed trả CLOSED, Fault trả FAULTED. Không tự reset Fault bằng một lựa chọn mới.
3. DecodeStation thành công; Variant nằm trong ba giá trị.
4. ValidateBinding đạt tại thời điểm action, không chỉ ở BeginPlay.
5. Nếu Variant=NANITE_CANDIDATE thì bNanitePathQualified=true và PlatformEvidenceId không rỗng. Chưa đủ trả PATH_NOT_QUALIFIED.
6. Viewport của OwnerPC có X/Y dương; phiên đang dùng đúng kích thước/profile đã audit.
7. Không có timer request khác đang active theo handle do Lab giữ.

Mọi REJECT ở đây không tăng RequestSerial, không HideAll, không dời Camera, không xóa LastReport hoặc Rows của request trước. Khi muốn từ Fault dọn tài nguyên, C/Close có đường riêng đi trước guard Fault.

Sau đủ guard mới ACCEPT: tăng RequestSerial, CurrentVariant/Station=đầu vào, Rows.Clear, StableCount=0, bTerminalWritten=false, bRequestActive=true, LastReport=new empty value. Lưu StartedGameTime=Get Game Time in Seconds và PreviousGameTime cùng giá trị. Set Stage=Settling trước mọi thao tác có thể cần báo lỗi.

Gọi SetOnlyVariant. Nếu thất bại, FinishRequest(Invalid,VARIANT_APPLY_FAILED). Nếu đạt, Set Actor Location and Rotation của ViewRef theo DecodeStation, Sweep=false, không physics; đặt Camera FOV=60. Lưu bool nếu node có output, nhưng không dùng bool setter thay getter sau đó. Gọi SetViewTargetWithBlend tới ViewRef/0 lần nữa để giữ ý định rõ.

Tạo looping timer qua Set Timer by Event, Time=0,1 giây, Event gọi PollView; store handle vào PollHandle. Không dùng Tick của PC hoặc Level Blueprint làm poll phụ. Dù setter trả ngay, request vẫn ở Settling tới cổng quan sát đủ.

### 7.2. CaptureView đọc một snapshot, không đọc lặp tùy nhánh

CaptureView nhận elapsed, trả sample và bTechnicallyValid. Đầu hàm kiểm binding và các ref trước dereference; nếu thiếu, trả Reason=MISSING_BINDING, không tạo CameraLocation=(0,0,0) giả. Sample vẫn ghi serial/seq/thời gian và lý do nếu có thể; field chưa đọc phải mang cờ validity hoặc giữ nhãn NOT AVAILABLE.

Đọc một lần và lưu local: PC.GetViewTarget; PlayerCameraManager.GetCameraLocation/GetCameraRotation/GetFOVAngle; GetViewportSize; ba Is Visible; GetStaticMesh và GetMaterial(0); Rig transform và ba component transforms. Không gọi lại getter ở phần quyết định rồi ghép hai mốc thành một sample.

CameraMatches khi view target đúng ViewRef, location cách Expected ≤0,1 cm, rotation qua NearlySameRotation, FOV lệch ≤0,01. Viewport phải bằng ExpectedWidth/Height đã khai báo trước session. Mỗi real phải bằng chính nó và abs≤10.000.000 trước so số; helper tự tạo này loại NaN và vô cực trong miền fixture, không tự bịa node engine.

VisibilityMatches khi chỉ component CurrentVariant có Is Visible=true và hai component kia false. Theo [USceneComponent UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5), đây là getter trạng thái theo ngữ cảnh; bài vẫn cần ảnh thật. Không có field PixelsVisible=true do code tự suy.

MeshRefsMatch/MaterialRefsMatch kiểm reference đúng của cả ba; RigPoseMatches kiểm nguồn identity và relative poses không đổi. Chúng chỉ xác nhận các giá trị runtime đọc được, không đọc build product bên trong asset. bSourceAudited trong manifest vẫn là tuyên bố cần hồ sơ bên ngoài.

bTechnicallyValid=true khi binding, pose, material, refs, camera, viewport và visibility cùng khớp. Reason đầu tiên có tên, ví dụ CAMERA_MISMATCH, VIEWPORT_CHANGED hoặc MULTIPLE_VISIBLE. Hãy lưu cả các bool để người nhận thấy cổng nào không đạt, không chỉ một mã tổng.

### 7.3. PollView không thể chạy vô hạn

PollView return ngay nếu !bRequestActive hoặc Stage!=Settling hoặc bTerminalWritten. Kiểm OwnerPC/refs trước thao tác. Lấy Now=Get Game Time in Seconds, Dt=Now-PreviousGameTime, Elapsed=Now-StartedGameTime rồi PreviousGameTime=Now.

Nếu Dt≤0 hoặc Dt>0,35 giây, FinishRequest(Invalid,SAMPLE_GAP). Nếu Elapsed>5,0 giây, FinishRequest(Invalid,VIEW_TIMEOUT). Đây là deadline theo **game time** của fixture, không phải thời gian thật ngoài hệ điều hành. Pause game không được dùng để suy độ trễ streaming hoặc responsiveness ngoài wall clock.

Trước append kiểm Rows.Length<64; đầy thì FinishRequest(Invalid,BUFFER_FULL), không drop dòng đầu. SampleSeq=Rows.Length+1, gọi CaptureView, append row với flags. Nếu bTechnicallyValid=false, StableCount=0. Không kết thúc ngay vì camera manager có thể chưa theo kịp ở sample đầu; cứ giữ row sai và chỉ đợi trong giới hạn 5 giây.

Từ Elapsed≥0,75, nếu row hợp lệ thì StableCount++, nếu không thì reset0. StableCount≥3 dẫn FinishRequest(ViewConfirmed,CONFIG_VIEW_CONFIRMED). Ba sample liên tiếp không chứng minh mọi frame giữa chúng hoặc Nanite streaming đã settle; nó chỉ cấp quyền bắt đầu protocol ảnh ở đầu vào ổn định đã quan sát.

Nếu một ref nguồn biến mất giữa request, Capture không còn kỹ thuật hợp lệ; có thể đóng ngay Invalid/MISSING_BINDING thay vì đợi đủ deadline. Phân biệt lỗi không thể phục hồi này với CAMERA_MISMATCH tạm thời. Không tạo Actor thay thế để giữ vẻ ngoài của request cũ.

### 7.4. FinishRequest và Close

FinishRequest return nếu !bRequestActive hoặc bTerminalWritten. Đầu tiên đặt bRequestActive=false, bTerminalWritten=true, Clear and Invalidate Timer by Handle. Sau đó tạo LastReport từ Current/metadata và Rows, First/Last nếu mảng có row; không Get index0 khi empty. Outcome/Reason lấy từ nhánh thực.

Nếu ViewConfirmed, Stage=Review, giữ đúng một component để quan sát. Nếu Invalid, Stage=Fault, HideAll và giữ report lỗi. Cancelled đặt Stage=Closed rồi để CloseSession dọn phần còn lại. Print String bật Print to Log với một SUMMARY, gồm serial, lựa chọn, Source/Asset/Platform evidence IDs, sample count và reason. Không in “Nanite hoạt động tốt” từ Outcome ViewConfirmed.

PrintObservationLabel chỉ nhận đúng OwnerPC khi Stage=Review. Nó gọi CaptureView mới, nếu không khớp thì ghi OBSERVATION_REJECTED và chuyển Fault/HideAll; không dùng LastSample cũ để cấp quyền ảnh mới. Nếu khớp, in serial/variant/station/profile/revision và EvidenceStatus=OPERATOR_CAPTURE_REQUIRED. Người dựng tự chụp ảnh đúng cửa sổ và liên kết file với nhãn. Hàm này không khẳng định file đã được lưu.

CloseSession có đường độc lập: kiểm caller khi gọi từ PC, nếu Closed trả ALREADY_CLOSED; nếu đang active, FinishRequest(Cancelled,USER_CLOSE) trước khi đóng. Sau đó Stage=Closed, bRequestActive=false, clear timer, HideAll. Nếu OwnerPC còn valid và ViewTarget vẫn là ViewRef, phục hồi PreviousViewTarget chỉ khi nó valid; nếu không, giữ nhãn VIEW_RESTORE_UNCONFIRMED và không tự chọn Actor lạ.

PC EndPlay gọi Close chỉ khi LabRef valid và còn bind; Lab EndPlay tự clear timer/HideAll/thu hồi OwnerPC, không gọi ngược PC đã bị hủy. Close không sửa asset, không tắt Nanite toàn project và không xóa file ảnh/trace. Report giá trị có thể copy ra hồ sơ trước khi world kết thúc; không tạo một tệp lưu kết quả giả.

```text
Một đường hợp lệ:
PC key -> RequestView guards -> ACCEPT serial
-> SetOnlyVariant + Set View Target/pose
-> PollView rows hữu hạn -> ba row hợp lệ sau warmup
-> SUMMARY ViewConfirmed -> P đọc lại mới
-> người dựng thu ảnh/visualization -> ghi đánh giá riêng
-> C hoặc EndPlay -> timer/input/ref đúng owner được dọn
```

## 8. Kiểm nền tảng, ảnh và chi phí bằng ba protocol riêng

### 8.1. Platform qualification không phải bật một cờ cho cả dự án

Trước khi bNanitePathQualified được phép true, phiếu PlatformEvidenceId phải ghi EngineVersion/build, OS, GPU/driver, RHI, shader model, renderer, độ phân giải, AA, scalability và loại build. Đối chiếu tài liệu của phiên bản thật; tài liệu mẫu ở bài được đọc tại nhánh UE 5.6, API Blueprint đối chiếu 5.5. Không lấy website mặc định mới hơn làm chứng nhận engine người học.

P_DESKTOP là môi trường ứng viên đã audit, P_BASELINE là nhóm cần đường truyền thống. Chưa có thiết bị đích thì TargetQualification=UNKNOWN; tên nhóm không chứng minh hỗ trợ.

### 8.2. Bộ ảnh tĩnh cùng điều kiện

Với SHAPE, chạy từng cặp REF/TRAD tại cả năm station. Khi SUMMARY ViewConfirmed, bấm P, kiểm nhãn, rồi chụp cửa sổ đúng kích thước. Bản ảnh sạch không có overlay dùng cho so hình; ảnh bằng chứng có nhãn/visualization được giữ riêng. Không crop mỗi phương án khác nhau rồi so bằng mắt như cùng screen coverage.

Lặp NAN khi đã đủ qualification. Ở ảnh chứng cứ, dùng visualization Nanite của Editor đúng nhánh/phiên; lưu cả ảnh thường. Không lấy màu visualization làm rubric thẩm mỹ, và không dùng ảnh thường đẹp để tự suy Nanite đang hoạt động.

Đánh giá từng vùng: ngoài cùng, trong lỗ, mép trên/dưới và bề dày ở view xiên. Bài dùng rubric ba mức: no visible discrepancy ở điều kiện xem đã ghi; visible but acceptable theo tiêu chí chốt trước; unacceptable. Không đổi tiêu chí “chấp nhận được” sau khi biết phương án nào nhanh hơn.

### 8.3. Auto, forced preview và chuyển tiếp

Một bộ ảnh F_NEAR/F_MID/F_FAR chỉ kiểm ba điểm. Nó không chứng minh giữa chúng không có pop. Forced preview kiểm shape từng mức; Auto kiểm chính sách chọn mức; transition kiểm diễn biến theo thời gian. Cần ba cột bằng chứng, không đổi nhãn của cùng một ảnh.

Protocol transition riêng dùng camera do đúng một hệ sở hữu đi theo đường thẳng từ F_NEAR tới F_FAR rồi trở lại, giữ FOV/profile/resolution. Ghi path, tốc độ yêu cầu, pose/time thực và clip của cùng revision. Nếu dùng Sequencer, tắt quyền dời camera của Lab hoặc dùng map/phiên riêng; không cho hai hệ cùng điều khiển rồi báo jitter do LOD.

### 8.4. Fallback và target truyền thống

Xem fallback trong Static Mesh Editor là một cổng shape. Kiểm đường runtime không Nanite là cổng khác. Nếu thử tắt Nanite để chẩn đoán, ghi rõ console setting, proxy rendering policy và tạo phiên riêng; đừng để nó lưu lẫn trong bộ qualification Nanite.

Không gọi thử toggle trên máy PC là thay thế toàn bộ kiểm đích. Cần cook/build/chạy trên target thực, đúng content path và budgets. Nếu deliverable cuối chọn TRAD riêng cho target baseline, kiểm MinLOD, Screen Size/profile và nội dung cook của đúng asset TRAD. Đừng dùng fallback NAN vô tình vì tên component giống nhau.

### 8.5. Profiling chỉ sau khi xác nhận cùng đầu ra

Lab có ba asset cùng loaded, nên chỉ dùng nó hỏi về biểu diễn được hiển thị trong scene nhỏ. Muốn so size/cook/memory của phương án giao hàng, tạo build config chỉ giữ nội dung cần dùng và kiểm dependency; kết quả không được lấy từ Content Browser size của một asset rồi gọi GPU memory.

[Unreal Insights UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine?application_version=5.6) cung cấp capture/phân tích trace. Trong bài, người dựng chốt câu hỏi trước: frame GPU, game thread, render thread hay thời gian build. Không cộng các thread duration chồng nhau rồi gọi tổng frame.

Với mỗi nhóm cost, cố định station, resolution/profile, instance count, build, cache/warmup và instrumentation. Thu các lần lặp độc lập theo thứ tự cân bằng; giữ attempt lỗi. Không so REF cold với NAN warm rồi gán toàn bộ chênh lệch cho geometry. Tắt debug overlay/Print khi protocol yêu cầu và ghi khác biệt instrumentation.

Bảng cost gồm Variant, Station, QualityStatus, PlatformEvidenceId, InstrumentationId, RunId, Window, MetricDefinition, RawEvidence, Result và Unknowns. Khi quality chưa đạt, số timing vẫn có thể lưu nhưng không dùng chốt “tối ưu cùng chất lượng”. Khi chưa đo, ghi NOT MEASURED, không điền 0.

## 9. Bộ ca nghiệm thu độc lập và hồ sơ bàn giao

Phục hồi LNC-R01 trước mỗi ca, trừ hàng ghi chuỗi rõ. Mọi Observed ban đầu **NOT RUN**. PASS chỉ thuộc tiêu chí của hàng có bằng chứng; không dùng ca cấu hình đúng bù ca ảnh/đích chưa làm.

| Ca | Điều kiện/thao tác | Điều cần đối chiếu |
|---|---|---|
| A01 | Import nguồn cơ bản | Pivot/bounds/slot và topology khớp manifest, chưa dùng scale bù |
| A02 | Preview từng LOD TRAD | Đủ bốn mức, count thực được ghi, lỗ và mép được kiểm riêng |
| A03 | Đọc Screen Size | Giá trị giảm đúng thứ tự; nguồn reduction và Auto Compute rõ |
| A04 | Force TRAD=3 rồi về 0 | Nhận biết forced LOD2, phục hồi Auto trước nhóm runtime |
| A05 | NAN build/preview | BuildId và settings thật; fallback có hồ sơ riêng |
| A06 | bNanitePathQualified=false, gửi NAN | PATH_NOT_QUALIFIED, không tăng serial hoặc đổi view |
| A07 | Bind đúng một Lab/Rig/View | Ready, chưa có ViewConfirmed hay dữ liệu render giả |
| A08 | REF/F_NEAR hợp lệ | Một serial, một visible, ba row ổn định sau warmup |
| A09 | Đang Settling, bấm 2/F3 | BUSY, Current và rows đang chạy không bị thay |
| A10 | Yêu cầu Enum/station sai bằng ca logic | REJECT trước mutation; không dùng default pose zero |
| A11 | Đổi viewport giữa request | Row VIEWPORT_CHANGED hoặc timeout có tên, không ký ảnh |
| A12 | Bật hai mesh từ công cụ debug | Visibility mismatch; không báo cùng đầu vào |
| A13 | Dời Rig hoặc đổi material | Binding/readback không đạt; giữ metadata nguồn cũ là lỗi |
| A14 | Hủy View trong request | Missing binding/Fault, timer đóng, không dereference ref chết |
| A15 | Frame gap lớn hoặc buffer quá nhỏ | Invalid đúng lý do; không bỏ row cho vừa mảng |
| A16 | ViewConfirmed rồi dời camera, bấm P | Fresh readback từ chối; không cấp nhãn từ LastSample cũ |
| A17 | Close khi đang chạy, rồi Close lặp | Một terminal Cancelled, timer được dọn; lần sau ALREADY_CLOSED |
| A18 | EndPlay trong Review/Settling | Không còn công việc do Lab sở hữu hoặc summary lặp |
| A19 | Thu ảnh static, fallback và transition | Ba loại trạng thái riêng, không gọi static pass là transition pass |
| A20 | Target/cost chưa thực hiện | Giữ UNKNOWN/NOT MEASURED, quyết định chưa được xuất bản như kết quả |

Ca cố ý can thiệp bằng debug chỉ là phép nghiệm thu công cụ, không thuộc ảnh chất lượng. Ca logic không thay bằng chứng render/engine. Với A15, nếu chưa tái hiện được frame gap thực, giữ NOT RUN cho nhánh đó; mô phỏng số Dt chỉ kiểm Branch.

Hồ sơ bàn giao có source/export/import manifest; bảng REF/TRAD/NAN; graph PC/Rig/View/Lab; map revision; cấu hình platform/profile; SUMMARY và row; ảnh sạch cùng ảnh chứng cứ; rubric từng view; protocol transition và trace nếu có; danh sách FAIL/Unknowns. Đừng chỉ giao screenshot đẹp nhất.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa và kiểm lại |
|---|---|---|
| Vật ở 10 m luôn phải LOD2 | Gán khoảng cách thành quy tắc screen size, nên FOV/scale đổi làm kết luận sai | Đọc screen size/visualization và khóa view; giữ distance chỉ là dữ kiện station |
| LOD thấp có đúng count nên ký chất lượng | Chỉ kiểm lượng hình học, bỏ đường bao/lỗ nên một asset đúng count vẫn có thể mất hình quan trọng | Preview từng mức với rubric; giữ count thực và ảnh sai cùng nhau |
| Auto luôn thô ngay khi đứng gần | Component còn forced model hoặc MinLOD không như manifest, khiến phép thử không còn kiểm chính sách Auto đã khai báo | Đọc lại component/asset/platform override; khôi phục Auto có hồ sơ |
| Bật Nanite nhưng vẫn “không khác” | Cờ asset bị nhầm bằng chứng render; có thể đang thấy fallback nên kết luận về đường Nanite chưa có căn cứ | Kiểm môi trường và visualization, giữ PATH_NOT_QUALIFIED nếu thiếu |
| Fallback làm mất lỗ | Chất lượng dự phòng chưa được kiểm, gây hỏng hình ở đường khác | Audit fallback riêng, sửa settings hoặc dùng TRAD target riêng rồi thử lại |
| NAN có material lạ | Material/profile không đáp ứng hợp đồng hoặc reference sai, làm phép so hình và qualification mất cùng đầu vào | Kiểm warnings và slot/profile; không đổi vật liệu âm thầm để ảnh đẹp |
| So ba bản đặt cạnh nhau | Góc nhìn và vùng ảnh khác, khiến phép so không còn cùng điều kiện | Một vị trí, một visible, cùng station và ảnh có metadata |
| Ẩn hai component nên báo memory giảm | Visibility bị nhầm unload, dẫn tới ước lượng budget sai | Giữ câu hỏi rendered work riêng; đo resident/dependency bằng protocol phù hợp |
| ViewConfirmed nên tự báo hình đã đạt | Readback cấu hình bị biến thành kết quả perception, khiến lỗi hình hoặc fallback chưa được quan sát cũng bị ký đạt | Ghi CONFIG_VIEW_CONFIRMED, yêu cầu ảnh/rubric riêng |
| Tắt Nanite xong quên khôi phục | Global setting rò sang phiên sau, label không khớp render path | Phiên riêng có manifest, kiểm lại trước qualification mới |
| FPS bằng nhau nên hai cách tốn như nhau | Cap/VSync hoặc nút thắt khác che chênh lệch, làm quyết định budget dựa vào đại lượng không phân biệt được công việc đang hỏi | Chốt metric, đọc trace cùng điều kiện; không suy từ một số FPS |
| Build thành công nên ký mọi target | Compile/cook bị nhầm chạy thật và chất lượng thực, nên một đích chưa thử bị nhận nhầm là đã được thẩm định | Kiểm đúng thiết bị/build, giữ target chưa thử là UNKNOWN |

## 11. Bài thực hành

Mỗi bài bắt đầu từ dữ kiện riêng; không cộng dồn các ca âm. Nộp lời giải và bảng quyết định trước khi mở phần tự đối chiếu. Không cần tạo project lỗi hoặc giả mạo log để giải.

### Bài 1 — Gọi đúng tên mức và loại số

SM_Ring_TRAD có bốn LOD. Component đang có Forced LOD Model=3. Người dựng đứng tại F_NEAR, thấy hình thô rồi kết luận: “Screen Size=0,40 không hoạt động, chắc Auto đã chọn sai.” Nguồn có 65.536 triangle; bảng reduction ghi LOD1=50% so LOD0.

Hãy nêu mức đang **được yêu cầu ép**, thao tác phục hồi phép kiểm Auto và ba dữ kiện cần giữ trong báo cáo. Tính con số tham khảo từ tỷ lệ 50%, đồng thời giải thích vì sao không dùng nó làm ActualTriangleCount của output chưa đọc.

### Bài 2 — Asset có cờ, môi trường chưa có hồ sơ

REF và TRAD đã import đúng. NAN có Enable Nanite Support, nhưng PlatformEvidenceId chưa được lập; người dựng chỉ nói máy là Windows. Trong ảnh thường, vòng vẫn hiện. Họ muốn đặt bNanitePathQualified=true vì “không thấy lỗi” và dùng ảnh đó làm bằng chứng Nanite.

Lập bảng ba dòng: điều đã biết, điều chưa biết và hành động được tiếp tục. Thêm điều kiện tối thiểu để mở lại Request NAN mà không biến một chuỗi metadata thành chứng nhận. Nêu vì sao fallback và quality/cost vẫn có cổng riêng.

### Bài 3 — Khi nào một request đủ cổng view?

Một request có serial=12, toàn bộ refs hợp lệ, timer không gap, Elapsed và kết quả Capture như sau:

| Elapsed | Kết quả |
|---|---|
| 0,80 | Valid |
| 0,90 | Valid |
| 1,00 | Invalid: VIEWPORT_CHANGED |
| 1,10 | Valid |
| 1,20 | Valid |
| 1,30 | Valid |

Đây là dữ liệu dựng để kiểm logic, không phải log Unreal. Viewport đã được người thử phục hồi trước sample1,10; fixture đang trong một ca âm, không phải nhóm ảnh nghiệm thu. Hãy tính StableCount sau từng row và thời điểm sớm nhất có thể Finish ViewConfirmed. Giải thích quyền hạn của kết quả đó. Nếu người dùng bấm đổi variant lúc 0,95, LastReport hoặc Current có được thay không?

### Bài 4 — Budget không được xóa yêu cầu chất lượng

Bảng dưới là **số giả định cho bài tập**, không là benchmark:

| Variant | Ba giá trị Metric M của cùng nhóm | QualityStatus |
|---|---|---|
| REF | 11, 12, 13 | Đạt các view đã khai báo |
| TRAD | 9, 10, 11 | Không đạt lỗ ở S_NEAR |
| NAN | 8, 9, 10 | Chưa có qualification đường render |

Giả sử Metric M đã được định nghĩa là một đại lượng thời gian có thể so, cùng đơn vị, cửa sổ và instrumentation; budget của M là ≤10. Tính median của từng hàng. Có phương án nào đủ để chọn giao hàng chỉ từ bảng này không? Viết một quyết định ngắn với hai việc cần làm tiếp theo, không xóa những dòng bất lợi.

### Bài 5 — Thiết kế vòng kiểm cho đích mới

Bản đầu chỉ có ảnh tĩnh SHAPE của một PC. Nhóm muốn dùng cùng tác phẩm cho một đích mới có renderer/resolution khác, đồng thời khách được đi gần hơn góc S_NEAR. Họ đề nghị giữ nhãn “đã tối ưu” vì source không đổi.

Thiết kế một bảng bàn giao tối thiểu gồm: yếu tố phải chốt lại, bằng chứng cần thu, tiêu chí dừng và điều được phép kế thừa. Giữ yêu cầu rằng không có số đo/ảnh hoặc target thực thì kết luận tương ứng vẫn chưa xác nhận. Phân biệt sửa asset LOD với sửa ngưỡng chọn mức; không tự mở tính năng chưa thẩm định. Nộp ít nhất bốn hàng cho nguồn, view mới, đường render/fallback và cost; mỗi hàng có quyết định tiếp tục/hoãn cùng lý do, không chỉ danh sách công cụ.

<details>
<summary>Gợi ý đối chiếu và lời giải bài thực hành</summary>

**Bài 1.** Giá trị3 ép LOD2, không phải LOD3; đây là yêu cầu component, không là đo trực tiếp mọi frame. Khôi phục Forced LOD Model=0, kiểm MinLOD/platform override rồi dùng Auto trong view đã khóa. Báo cáo ít nhất có asset/revision, forced/auto settings và view/visualization thực. 65.536×0,50=32.768 là con số tham khảo của đầu vào reduction. Công cụ có thể không tạo đúng count đó; Actual phải đọc output. Sửa Screen Size trước khi bỏ forced sẽ thay sai lớp và làm ca khó giải thích hơn.

**Bài 2.** Đã biết import được mô tả và cờ NAN đã bật. Chưa biết build data, môi trường RHI/shader/renderer/GPU-driver, render path thực và chất lượng/cost. Tiếp tục audit nguồn, REF/TRAD, preview và protocol; giữ PATH_NOT_QUALIFIED cho NAN tới khi có hồ sơ môi trường, build và visualization đúng phiên. ID phải dẫn tới bằng chứng có thể mở kiểm, không chỉ một String. Cấu hình hợp lệ vẫn cần quality/cost; fallback phải kiểm riêng.

**Bài 3.** StableCount lần lượt 1,2,0,1,2,3. Sớm nhất kết thúc ở1,30 trong dữ kiện logic đã cho. Row VIEWPORT_CHANGED không bị xóa; report vẫn giữ ca âm và giới hạn của nó. ViewConfirmed chỉ xác nhận ba snapshot đầu vào view ổn định sau warmup; không ký chất lượng, render path, streaming settle hay every-frame stability. Request mới tại0,95 nhận BUSY, không tăng serial, không đổi Current/rows/LastReport đang thuộc request12. Desired của PC có thể thay nhưng chỉ được áp khi gửi lại hợp lệ. Với nhóm ảnh thật, thay viewport cần phân nhóm metadata và thường chạy lại baseline sạch.

**Bài 4.** Median REF=12, TRAD=10, NAN=9. Chưa hàng nào đủ quyết định giao hàng: REF không đạt budget đã nêu; TRAD đạt M nhưng không đạt quality; NAN thiếu qualification nên không biết đang so đúng đường hay chưa. Một quyết định phù hợp là DEFERRED_UNTIL_EVIDENCE. Việc tiếp theo: sửa/kiểm lại LOD gây lỗi hoặc ngưỡng nếu view sử dụng cho phép, rồi xác nhận môi trường/render và thu lại nhóm NAN có cùng hợp đồng. Giữ cả raw rows, status và lý do loại; đừng chọn NAN chỉ vì con số nhỏ nhất hay bỏ S_NEAR để cứu TRAD. Bảng không có thông tin memory/package nên không kết luận các đại lượng ấy.

**Bài 5.** Chốt target/build/RHI/renderer, resolution/AA/profile, view mới và khoảng tới gần. Chỉ kế thừa source/oracle khi file thật không đổi; không kế thừa quality/performance chưa đo. Thu qualification, preview/fallback, ảnh cũ+mới cùng điều kiện, transition và cost đúng đích. Thiếu dữ kiện thì hoãn. LOD tự méo cần sửa hình; mức bị chọn quá sớm có thể thử threshold và hồi quy. Source không đổi không giữ nguyên kết luận khi renderer/view đổi. Một bảng đạt yêu cầu phải nối từng hàng với cổng riêng: nguồn không đổi thì kế thừa oracle có audit; view mới cần ảnh/rubric mới; render/fallback thiếu qualification thì hoãn nhánh ấy; cost thiếu trace đúng nhóm thì NOT MEASURED. Không cấp một dấu PASS tổng để che hàng còn thiếu.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao hai instance cùng mesh, cùng khoảng cách có thể không chọn cùng LOD khi scale hoặc FOV khác?
2. Vì sao ba ảnh thường của REF/TRAD/NAN không đủ xác nhận Nanite đang hoạt động?
3. Khi Is Visible=true và CameraMatches=true, có thể tự điền QualityStatus=PASS không?
4. Tại sao scene của Lab không đủ để so package size hoặc resident memory của một phương án giao hàng?
5. Chất lượng forced preview, Auto và transition khác nhau ở câu hỏi nào?
6. Khi chưa tạo/chạy project, bài có thể bàn giao điều gì và phải giữ nhãn nào?

<details>
<summary>Đáp án tự kiểm tra có giải thích</summary>

1. Screen coverage còn phụ thuộc scale/FOV và overrides. Khoảng cách chỉ là một dữ kiện, không thay hợp đồng view.
2. Ảnh thường không định danh pipeline. Cần asset/build, môi trường và visualization cùng phiên; fallback cũng có thể hiển thị vòng.
3. Không. Readback cấu hình chưa chứng minh pixel hoặc chất lượng. Cần ảnh và rubric riêng của cùng serial/revision; một component visible có thể vẫn đang dùng đường render chưa được xác nhận.
4. Hai component ẩn vẫn có thể giữ asset loaded. Package/dependency và memory cần protocol riêng.
5. Forced kiểm shape từng mức, Auto kiểm chính sách chọn trong view, transition kiểm diễn biến thời gian; không cổng nào bù cổng chưa kiểm.
6. Bàn giao đặc tả, oracle, graph, rubric và kế hoạch. Chưa import/build/runtime giữ NOT RUN; cost NOT MEASURED; target UNKNOWN; không có benchmark/playtest để tuyên bố.

</details>

## 13. Checklist nghiệm thu / rà soát

- [ ] Nguồn vòng, trục, pivot, scale và miền local có manifest.
- [ ] Ba asset cùng nguồn, setting riêng rõ.
- [ ] Triangle count thực tách tỷ lệ yêu cầu.
- [ ] Bốn LOD và screen size được kiểm riêng; forced đã về Auto.
- [ ] Build/fallback/target có cổng riêng.
- [ ] Material/renderer/version đã audit.
- [ ] Lab/Rig/View/PC có owner duy nhất.
- [ ] Một serial/terminal, timer hữu hạn.
- [ ] P dùng fresh readback; BUSY/REJECT không sửa request đang chạy.
- [ ] Ảnh có station/profile/resolution/revision và rubric từng vùng.
- [ ] Static/transition/platform/cost tách trạng thái.
- [ ] Đã phân biệt visibility với render/memory/package.
- [ ] Close/EndPlay dọn đúng tài nguyên sở hữu, không sửa asset hộ.
- [ ] Mỗi cổng nguồn, asset, view, render, chất lượng và cost có bằng chứng cùng revision; không lấy cổng đạt bù cổng thiếu.
- [ ] Target/view mới có quyết định kế thừa hoặc thu lại bằng chứng kèm lý do, không giữ nhãn tối ưu chỉ vì source không đổi.
- [ ] Phần chưa làm giữ NOT RUN/UNKNOWN/NOT MEASURED.

## 14. Tài liệu tham khảo

Nguồn đã đối chiếu khi soạn: guide UE 5.6, API 5.5. Kiểm lại phiên bản engine thật; tài liệu không thay bằng chứng chạy fixture.

- [Creating and Using LODs — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-lods-in-unreal-engine?application_version=5.6): chỉ số LOD, import và quan hệ screen size; không dùng ví dụ UI cũ như preset bắt buộc.
- [Static Mesh Automatic LOD Generation — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-mesh-automatic-lod-generation-in-unreal-engine?application_version=5.6): công cụ reduction và cách tổ chức LOD Group.
- [Nanite Virtualized Geometry — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-virtualized-geometry-in-unreal-engine?application_version=5.6): phạm vi hỗ trợ, fallback, visualization và điều kiện cần kiểm.
- [MeshNaniteSettings — API Python UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MeshNaniteSettings?application_version=5.6): đối chiếu field build/fallback; bài không yêu cầu chạy Python.
- [UStaticMeshComponent — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5): ForcedLodModel và chức năng component.
- [USceneComponent — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5): SetVisibility và ý nghĩa readback theo ngữ cảnh.
- [SetViewTargetWithBlend — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5): quyền chọn view của PlayerController.
- [Unreal Insights — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine?application_version=5.6): capture và phân tích trace với phạm vi metric rõ.
