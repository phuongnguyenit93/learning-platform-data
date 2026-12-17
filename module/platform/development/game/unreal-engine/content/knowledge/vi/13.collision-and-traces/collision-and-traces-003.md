# Chọn simple collision hoặc complex collision theo loại truy vấn

> **Trọng tâm bài học:** Một ô trống nhìn thấy trên tác phẩm điêu khắc chưa chắc là ô trống của dữ liệu va chạm. Hãy chọn biểu diễn theo câu hỏi cần trả lời: một lối đi cho hình có kích thước, một phép chọn nhãn bằng đoạn thẳng và một vật thể cần mô phỏng không có cùng hợp đồng.
> **Nguyên tắc cốt lõi:** Đọc yêu cầu simple/complex của caller cùng cờ ánh xạ trên asset, rồi kiểm hình thực và bộ lọc của component. Một query hợp lệ không tự chứng minh Character qua được, body mô phỏng ổn định hoặc phương án nhanh hơn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt hình để vẽ, hình va chạm đơn giản và dữ liệu tam giác dùng cho truy vấn phức tạp.
2. Dự đoán kết quả từ cặp **yêu cầu của truy vấn + Collision Complexity của asset**, thay vì xem Trace Complex là nút “chính xác hơn”.
3. Tạo một bộ simple collision nhiều khối để giữ khoảng mở của một tác phẩm mà không chuyển mọi phép kiểm tra sang tam giác.
4. Dựng hai phép line trace cùng đường đi, chỉ đổi yêu cầu simple/complex, rồi phân loại đúng vật thể đầu tiên chặn mỗi phép.
5. Tách bằng chứng chọn nhãn, bằng chứng khoảng trống cho capsule và bằng chứng mô phỏng rigid body.
6. Ghi giới hạn về hình học, cấu hình, phiên bản và hiệu năng mà không biến một kết quả dự đoán thành kết quả đã chạy.

## 1. Phạm vi và cách đọc bằng chứng

Sản phẩm thực hành trong chương **Va chạm và truy vấn** là **GalleryShapeLab**: một khung điêu khắc có khoảng mở và một bảng nhãn đặt phía sau. Phép chọn nhãn dùng đoạn thẳng; phép kiểm khoảng trống dùng capsule; mô phỏng vật thể là cổng khác.

Mốc thiết kế là Unreal Engine 5.6, Blueprint, Standalone một người. Chữ ký node dẫn API 5.5 được ghi rõ. Khi engine khác bản, đối chiếu pin và tài liệu tương ứng trước khi áp dụng.

**Chưa tạo asset, compile Blueprint, chạy PIE/Standalone/packaged hoặc đo hiệu năng của fixture này.** Các bảng “kỳ vọng” là oracle để thu bằng chứng; trạng thái ban đầu là **NOT RUN**. Line pass không chứng minh CharacterMovement, camera hoặc physics pass.

Điều kiện nền: một World, không streaming/mạng; hình học đứng yên trong mỗi ca; khung non-Nanite, scale một, rotation zero. Không thay Complexity runtime hoặc đổi channel để làm kết quả khớp bảng. Driver chỉ chạy theo lệnh, không query mỗi Tick và không gọi công cụ editor từ graph gameplay.

## 2. Ba biểu diễn và hai bước lựa chọn

### 2.1. Hình nhìn thấy không phải câu trả lời duy nhất

Một khung hình chữ Π có thể được vẽ bởi nhiều tam giác nhưng được bọc bằng một box duy nhất cho va chạm đơn giản. Đối với box ấy, phần giữa không hề rỗng. Đó chưa phải lỗi engine: dữ liệu được cung cấp đang biểu đạt một thể tích kín.

Epic mô tả simple bằng các hình cơ bản hoặc khối lồi, còn complex dựa trên lưới tam giác. Trang hướng dẫn cũng phân biệt các cờ chọn biểu diễn và lưu ý riêng về khả năng mô phỏng của asset dùng complex làm simple. [Simple versus Complex Collision — Epic UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?application_version=5.6)

Không dùng material trong suốt để tạo “lỗ va chạm”. Trong GalleryShapeLab, khoảng mở phải có trong hình học tam giác: đoạn thẳng qua giữa không được gặp một mặt phẳng kín chỉ được che bằng alpha. Hình vẽ và collision có thể khác nhau, nhưng phải biết đang khác ở đâu.

### 2.2. Câu hỏi thứ nhất: truy vấn yêu cầu gì?

Với node **Line Trace By Channel**, pin Trace Complex biểu đạt loại kiểm tra mà caller yêu cầu. Node trả về vật cản đầu tiên theo channel đã chọn, không trả “hiện vật người chơi muốn chọn” và cũng không xác nhận quyền nghiệp vụ. [LineTraceSingle — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceSingle?application_version=5.5)

Đặt Trace Complex=true không tự bỏ qua khung nếu khung có tam giác chắn đường. Nó cũng không làm một component NoCollision xuất hiện lại trong query.

### 2.3. Câu hỏi thứ hai: asset chuyển yêu cầu sang hình nào?

Cần đọc Collision Complexity trong **Static Mesh asset**, không chỉ Collision Preset của component.

| Cờ của asset | Caller yêu cầu simple | Caller yêu cầu complex | Ý nghĩa cần kiểm tra |
|---|---|---|---|
| Project Default | Theo cấu hình dự án | Theo cấu hình dự án | Không là một đáp án cố định nếu chưa biết default |
| Simple And Complex | Hình simple đã biên soạn | Hình complex của asset | Thuận tiện để đối chiếu hai đường |
| Use Simple Collision As Complex | Hình simple | Vẫn dùng hình simple | Complex request không còn bảo đảm dùng tam giác |
| Use Complex Collision As Simple | Hình complex | Hình complex | Không là lựa chọn chung cho vật tự mô phỏng |

Các tên enum và mô tả tương ứng cũng có trong tài liệu CollisionTraceFlag. Đây là ánh xạ biểu diễn, không phải một bảng priority của trace channel. [CollisionTraceFlag — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/CollisionTraceFlag?application_version=5.6)

Bảng trên không hứa mọi loại component trong engine đều dùng Static Mesh BodySetup như ca này. Không suy từ nó sang Skeletal Mesh Physics Asset, Landscape, procedural mesh hoặc collision tùy biến mà chưa có thiết kế riêng.

### 2.4. Vì sao không ghi “complex luôn tốt hơn”?

Tách ba câu hỏi: hình có đúng yêu cầu không; hành vi chuyển động/mô phỏng có được hỗ trợ không; chi phí có trong ngân sách không? Một lựa chọn có thể hợp câu đầu nhưng không hợp hai câu sau.

Box đơn gọn nhưng sai nếu sản phẩm cần giữ khoảng mở. Khi ấy cần đổi cách biên soạn chứ không chỉ bật cờ. Số triangles/hulls, số instance, phân bố và tần suất query đều ảnh hưởng workload; không suy tỷ lệ nhanh/chậm từ tên representation.

## Sản phẩm mẫu

**Đầu vào:** bộ khung điêu khắc Π ảo có lỗ thật, bốn biến thể giữ cùng hình render, bảng nhãn phía sau và các tọa độ cố định ở mục 3. **Đầu ra cần dựng:** level L_GalleryShapeLab, bốn Static Mesh asset đã audit, Probe cùng Controller Blueprint theo mục 6, bảng kết quả từng query theo mục 9.3 và bằng chứng gắn Revision. Đây là đặc tả sản phẩm hoàn chỉnh để người học dựng, không phải file Blueprint nhị phân đã được cung cấp hoặc chạy.

Đường nghiệm thu đầu-cuối: biên soạn ba phần của khung → audit biểu diễn từng asset → bind chính xác tám instance → preflight → chạy từng cặp line và capsule riêng → phân loại hit → đối chiếu oracle → lưu quan sát cùng sai khác. Mỗi cặp line có hai hàng dữ liệu, nên ma trận 16 ca sinh 32 hàng line nếu thực hiện đầy đủ; bốn ca capsule là bốn hàng khác, không cộng chúng thành 36 lần bấm F. Trước khi thực chạy, tất cả hàng vẫn là NOT RUN.

Ba quyết định thiết kế cần bảo vệ khi bàn giao:

1. **Giữ render giống nhau, thay collision có kiểm soát:** giảm yếu tố gây nhiễu để giải thích vì sao một box bọc che lỗ còn ba box giữ lỗ. Đánh đổi là tốn công audit bốn asset; chỉ so ảnh render không đủ.
2. **Bảng nhãn sau khung và exact component identity:** phân biệt hit đúng đích với miss hoặc vật trang trí chặn trước. Đánh đổi là cần binding rõ ràng, thay vì tiện tay tìm Actor đầu tiên theo tên.
3. **Tách line, capsule, physics và phép đo:** line trả lời chọn nhãn, capsule trả lời khoảng trống cho shape đã định, còn movement/mô phỏng/hiệu năng cần hồ sơ riêng. Điều này tránh kết luận rộng hơn bằng chứng, dù phải duy trì nhiều cổng nghiệm thu.

Ngoại lệ phải đi tới một kết quả rõ ràng: binding thiếu thì dừng trước query và trả invalid; vật lạ block thì giữ quan sát Foreign và FAIL đối chiếu oracle; asset sửa sau audit thì thu hồi hiệu lực bằng chứng của Revision cũ. Không đổi ignore list, complexity hay nhãn kết quả chỉ để bảng xanh. Các mục 3–9 dưới đây cung cấp đầy đủ dữ kiện, recipe graph, oracle và hồ sơ cho sản phẩm này.

## 3. Hợp đồng sản phẩm GalleryShapeLab

### 3.1. Hình điêu khắc cố định

Dùng hệ tọa độ local của khung:

- X là chiều sâu; mặt trước ở phía X âm.
- Y là chiều ngang.
- Z hướng lên.
- Đơn vị là centimet.

Khung được tạo từ ba hộp chữ nhật, không có mặt nào lấp khoảng mở:

| Phần nhìn thấy | Tâm local | Kích thước đầy đủ X/Y/Z | Miền đáng chú ý |
|---|---|---|---|
| Chân trái | (0,-100,100) | (20,40,200) | Y từ -120 tới -80 |
| Chân phải | (0,100,100) | (20,40,200) | Y từ 80 tới 120 |
| Thanh ngang | (0,0,220) | (20,240,40) | Z từ 200 tới 240 |

Khoảng mở lý tưởng có Y trong (-80,80), Z trong (0,200), xuyên qua chiều sâu của khung. Các đường mẫu tránh biên để không dùng tiếp xúc sát mép làm oracle nền.

Đây là hình ba phần ghép thành một Static Mesh asset. Không dùng ba component rời làm biến thể so sánh cuối: nếu làm vậy, không còn một asset khung với hai lựa chọn representation để khảo sát.

### 3.2. Bốn biến thể cùng hình nhìn thấy

Tạo bốn bản sao render giống nhau:

| Mã lane | Asset | Simple đã biên soạn | Collision Complexity |
|---|---|---|---|
| COARSE_SC | SM_Frame_CoarseSC | Một box bọc cả khung | Simple And Complex |
| FRAME_SC | SM_Frame_FrameSC | Ba box theo ba phần | Simple And Complex |
| SIMPLE_BOTH | SM_Frame_SimpleBoth | Một box bọc cả khung | Use Simple Collision As Complex |
| COMPLEX_BOTH | SM_Frame_ComplexBoth | Không dùng simple cho ca query này | Use Complex Collision As Simple |

COARSE_SC và FRAME_SC chứng minh chất lượng simple có thể được sửa bằng cách biên soạn đúng hình, không cần đổi mọi query sang complex. SIMPLE_BOTH chứng minh yêu cầu complex chưa nói hết đường được dùng. COMPLEX_BOTH là ca đối chứng về ánh xạ; nó không là đề xuất cho mọi asset của game.

### 3.3. Bảng nhãn phía sau

Mỗi lane có một bảng nhãn là cube đơn:

- Tâm local (160,0,100).
- Kích thước đầy đủ (10,120,120).
- Mặt trước local X=155.
- Asset cube có simple box và complex hình hộp.
- Simple And Complex.
- Không có animation, physics hoặc material masked.

Bảng đặt sau khung để một trace qua khoảng mở có vật khác để trả về. Một kết quả miss không bị nhầm thành “đã chọn đúng bảng”.

Khung và bảng đều WorldStatic, Query Only, Visibility=Block trong phần line trace. Những channel không dùng trong ca để Ignore. Generate Overlap Events tắt; không có logic overlap hoặc Event Hit trong đường nghiệm thu này.

### 3.4. Bốn lane không chồng nhau

Đặt các gốc lane:

| Index | Mã | Gốc World |
|---|---|---|
| 0 | COARSE_SC | (0,0,0) |
| 1 | FRAME_SC | (0,600,0) |
| 2 | SIMPLE_BOTH | (0,1200,0) |
| 3 | COMPLEX_BOTH | (0,1800,0) |

Actor khung có transform bằng gốc lane, rotation zero, scale một. Actor bảng có location bằng gốc cộng (160,0,100), rotation zero, scale (0.1,1.2,1.2) nếu dùng cube 100 cm.

Không đặt lane trong một level đang có tường, Blocking Volume hay collision trang trí không được ghi nhận. Vật lạ chặn đầu tiên là một kết quả cần báo, không được tự ignore chỉ để khớp dự đoán.

### 3.5. Bốn đường thẳng và một phép sweep

| Mã đường | Start local | End local | Mục đích |
|---|---|---|---|
| OPENING | (-150,0,100) | (250,0,100) | Đi qua khoảng mở nhìn thấy |
| POST | (-150,100,100) | (250,100,100) | Đi qua chân phải |
| BEAM | (-150,0,220) | (250,0,220) | Đi qua thanh ngang |
| OUTSIDE | (-150,160,100) | (250,160,100) | Không cắt khung hoặc bảng |

Mỗi lần chạy line case thực hiện hai query có cùng Start/End, cùng channel và cùng ignore list; chỉ khác Trace Complex. Driver không lấy vị trí camera làm input. Đây là ca có oracle hình học, chưa phải hệ chọn theo con trỏ màn hình.

Phép sweep riêng dùng capsule thẳng đứng radius=34, half height=88, từ (-150,0,100) tới (80,0,100), Trace Complex=false. Ignore bảng nhãn để giới hạn câu hỏi vào khung. Nó chỉ kiểm khoảng trống theo shape/cấu hình của query; không chạy CharacterMovement.

### 3.6. Luồng trách nhiệm

```mermaid
flowchart TD
    A["Người thử chọn lane và mã đường"] --> B{"Preflight runtime đạt"}
    B -->|Không| C["Trả report không hợp lệ và diagnostic"]
    B -->|Có| D["Tính endpoints từ dữ kiện cố định"]
    D --> E["Line trace yêu cầu simple"]
    E --> F["Line trace yêu cầu complex"]
    F --> G["Phân loại None Frame Plate Foreign"]
    G --> H{"Postflight cùng lane và references"}
    H -->|Không| C
    H -->|Có| I["Cấp sequence và công bố report"]
    I --> J["View chỉ đọc report của lần hiện tại"]
    J --> K["Đối chiếu oracle và lưu observed"]
    A --> L["Sweep capsule là ca riêng"]
    L --> M["Đọc shape clearance, không nhận Character pass"]
    A --> N["Audit asset ở editor là cổng riêng"]
    N --> K
```

## 4. Biên soạn asset trước khi viết query

### 4.1. Tạo hình nhìn thấy bằng dữ kiện có thể kiểm lại

Trong một level dựng tạm, thêm ba Static Mesh Actor dùng cube chuẩn 100 cm. Đặt transform theo bảng sau, không kéo bằng mắt:

| Actor dựng | Location | Rotation | Scale |
|---|---|---|---|
| Build_Left | (0,-100,100) | (0,0,0) | (0.2,0.4,2) |
| Build_Right | (0,100,100) | (0,0,0) | (0.2,0.4,2) |
| Build_Top | (0,0,220) | (0,0,0) | (0.2,2.4,0.4) |

Mở asset cube nguồn để xác nhận kích thước thực là 100 cm và có một box simple. Nếu project dùng asset khác, bảng scale này không còn là công thức hợp lệ. Tạo bản cube chuẩn hoặc quy đổi từ kích thước thật rồi ghi vào hồ sơ; không tự đổi tọa độ oracle.

Chọn đúng ba Actor dựng. Dùng **Actor > Merge Actors > Merge Actor Settings**, chọn phương thức **Merge**, không chọn Simplify hoặc Batch. Cấu hình mục tiêu:

- Pivot Point at Zero bật.
- Merge Physics Data bật.
- Chọn một LOD cụ thể, index 0.
- Merge Materials tắt.
- Không culling theo Landscape.
- Không sinh mesh Nanite.
- Lưu kết quả thành một asset mới trong thư mục GalleryShapeLab.

Epic phân biệt các phương thức merge và có các tùy chọn về pivot, collision primitives và LOD. Ở đây ta dùng chúng để chuẩn hóa fixture, không kết luận merge đã tạo đúng collision nếu chưa mở lại asset. [Merging Actors — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/merging-actors-in-unreal-engine?application_version=5.6)

Kiểm tra kết quả có pivot tại (0,0,0) theo tọa độ dựng, bounds X từ -10 tới 10, Y từ -120 tới 120, Z từ 0 tới 240. Xem wireframe để chắc không có mặt nào nối kín khoảng mở. Kết quả không đúng thì sửa asset dựng rồi merge lại, không bù bằng một offset bí mật trong Blueprint.

Giữ level dựng để chỉnh asset, nhưng không mang ba cube nguồn vào level nghiệm thu. Tắt visibility của cube không đồng nghĩa tắt collision; nếu chúng vẫn nằm trước bảng nhãn, query có thể đụng chúng.

### 4.2. Làm simple gồm ba box cho FRAME_SC

Lưu bản ba phần thành **SM_Frame_FrameSC**. Trong Static Mesh Editor, bật xem simple collision. Kết quả mong muốn đúng ba box theo ba phần đã nêu, không có hộp bọc cả khoảng mở.

Nếu merge không giữ đúng ba primitive, xóa collision chưa đúng và biên soạn lại đúng ba box. Dùng các lệnh thêm box, chọn và biến đổi từng shape trong editor; đặt tâm và kích thước theo hình gốc. Ghi cả ba primitive vào biên bản asset audit. Epic cho phép thêm nhiều hình simple và biến đổi chúng riêng trong editor. [Add Simple Collision to a Static Mesh — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/add-simple-collision-to-a-static-mesh-in-unreal-engine?application_version=5.6)

Đặt Collision Complexity của FRAME_SC thành Simple And Complex; Save. Bật riêng từng lớp hiển thị collision để phân biệt đường viền simple và tam giác. Một ảnh chỉ có mesh render không chứng minh đã có bộ ba box.

Với pipeline DCC, cũng có thể xuất từng bộ phận collision lồi khép kín với tên UCX tương ứng render mesh. Không gộp phần lõm của cả khung thành một khối lồi duy nhất. Quy tắc tên, shape và ghép dữ liệu import cần theo đúng pipeline của bản engine. [FBX Static Mesh Pipeline — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.6)

### 4.3. Tạo ba bản đối chứng mà không sửa render

Nhân bản FRAME_SC thành COARSE_SC. Trong COARSE_SC, xóa simple collision cũ, thêm đúng một box bọc bounds toàn khung:

- Tâm (0,0,120).
- Kích thước đầy đủ (20,240,240).
- Không rotation.
- Collision Complexity=Simple And Complex.

Box bọc gồm cả vùng Z 0..240 ở Y=0. Vì vậy đường OPENING nằm bên trong tiết diện box dù không gặp tam giác render nào ở khung. Đây là khác biệt có chủ ý của fixture, không được đánh dấu như bug ở bước dựng.

Nhân bản COARSE_SC thành SIMPLE_BOTH rồi chỉ đổi Complexity sang Use Simple Collision As Complex. Nhân bản COARSE_SC thành COMPLEX_BOTH rồi chỉ đổi Complexity sang Use Complex Collision As Simple. Giữ cùng render LOD 0, cùng kích thước, không thêm Custom Complex Collision Mesh khác. Save từng asset và đóng/mở lại để đọc đúng dữ liệu đã lưu.

### 4.4. Cổng asset audit

Ghi một hàng cho mỗi asset:

| Mục cần ghi | Ví dụ dữ kiện mục tiêu | Dữ kiện quan sát |
|---|---|---|
| Đường dẫn asset | Tên đầy đủ trong project thử | NOT RUN |
| Hình render và bounds | Ba phần, bounds như mục 4.1 | NOT RUN |
| Simple shapes | Một box hoặc ba box đúng biến thể | NOT RUN |
| Collision Complexity | Đúng cột mục 3.2 | NOT RUN |
| Complex mesh riêng | Không gán asset thay thế | NOT RUN |
| Nanite và LOD | Tắt Nanite, fixture LOD 0 | NOT RUN |
| Save và mở lại | Cấu hình còn nguyên | NOT RUN |

Asset audit là cổng editor. Sửa asset thì tăng Revision và chạy lại ma trận; report cũ không chứng minh Revision mới.

## 5. Dựng level và cấu hình lọc

### 5.1. Level nghiệm thu độc lập

Tạo level **L_GalleryShapeLab**, đặt bốn khung và bốn bảng theo các gốc lane. Không thêm sàn có collision vào đường sweep; nếu cần một mặt nền để nhìn, đặt NoCollision và ghi rõ. Không đặt Blocking Volume quanh hiện vật.

Một Actor **BP_GalleryShapeProbe** chứa logic query. Một Player Controller thử nghiệm chứa lệnh chạy. Chúng không có component collision. Camera cố định chỉ để nhìn; không lấy camera collision làm kết quả của bài.

Gán front/rear của từng lane bằng reference instance cụ thể trong Details của Probe. Không dùng Get All Actors of Class rồi lấy phần tử đầu, không chọn theo label chứa chuỗi “Frame”. Tên giúp người thử đọc log; reference instance và component mới quyết định phân loại.

### 5.2. Phân biệt Collision Enabled và response

Đặt cả khung và bảng:

| Thuộc tính component | Giá trị fixture line |
|---|---|
| Mobility | Static |
| Simulate Physics | false |
| Collision Enabled | Query Only |
| Object Type | WorldStatic |
| Visibility | Block |
| Các channel khác chưa dùng | Ignore |
| Generate Overlap Events | false |

Query Only được dùng có chủ ý: cảnh vẫn trả lời spatial queries nhưng không là ca rigid-body physics. Epic tách Query Only, Physics Only, Query And Physics và No Collision trong mô tả collision properties. [Collision Response Reference — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6)

Visibility trong bài là channel được chọn cho fixture, không là mệnh lệnh “chỉ trace mesh đang nhìn thấy”. Ẩn render không bảo đảm loại component khỏi query. Nếu dùng project có convention channel khác, tạo bản thử riêng và cập nhật hợp đồng rõ ràng; không tự đổi channel giữa hai nửa của cặp trace.

Cài đặt query, response và complexity là ba trục. Đổi complexity không khiến Ignore thành Block. Đổi Query Only sang NoCollision không là một cách lựa chọn simple/complex.

### 5.3. Kiểm tra transform trước khi bind

Trước Play, chọn từng Actor:

1. Front của lane i ở đúng Origin[i], rotation zero, scale (1,1,1).
2. Mesh asset đúng tên mục 3.2, không chỉ material giống nhau.
3. Rear ở Origin[i]+(160,0,100), scale cube (0.1,1.2,1.2).
4. Không có parent Actor làm transform cuối khác bảng.
5. Không có Construction Script tự thay mesh hoặc preset.
6. Không có physics tự chuyển Actor sau BeginPlay.

Trong runtime validator, so sánh **world transform** với mốc, không chỉ Relative Location. Một parent có scale khác một khiến Relative Location nhìn đúng mà kích thước thế giới sai.

Dùng sai số kiểm tra transform nhỏ, chẳng hạn 0.01 cm cho vị trí và 0.01 độ cho góc. Đó là tolerance của dữ kiện setup; không đem nó làm tolerance tiếp xúc của solver.

### 5.4. Không dùng camera làm bằng chứng

Camera PIE gắn pawn và camera SIE không gắn pawn có vai trò khác nhau. Bay camera qua khung không xác nhận Character qua được. [Collision Overview — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6)

## 6. Artifact Blueprint: từ thao tác đến report

Đây là đặc tả dựng graph, chưa là Blueprint đã compile. Khối `text` ghi exec/data pin, không phải C++ hay console command.

### 6.1. Các kiểu dữ liệu

Tạo enum **E_GalleryPath** gồm OPENING, POST, BEAM, OUTSIDE. Tạo enum **E_GalleryHitRole** gồm NotRun, None, Frame, Plate, Foreign.

Tạo struct **ST_GalleryTraceSample**:

| Field | Kiểu | Giá trị khởi tạo |
|---|---|---|
| RequestedComplex | Boolean | false |
| WasExecuted | Boolean | false |
| HasBlockingHit | Boolean | false |
| InitialOverlap | Boolean | false |
| Role | E_GalleryHitRole | NotRun |
| HitActor | Actor reference | None |
| HitComponent | Primitive Component reference | None |
| HasHitGeometry | Boolean | false |
| ImpactPoint | Vector | zero |
| ImpactNormal | Vector | zero |
| Distance | Float | 0 |

Không dùng Distance=0 để biểu đạt không hit. Cờ HasBlockingHit và HasHitGeometry phân biệt dữ liệu tồn tại với giá trị số bằng zero. Không đọc ImpactPoint của một sample chưa thực hiện.

Tạo struct **ST_GalleryLineReport**:

- Valid: Boolean, mặc định false.
- Diagnostic: String, mặc định “Not executed”.
- Revision: String, hằng của lần dựng, ví dụ “GSL-01”.
- Sequence: Integer, mặc định 0.
- LaneIndex: Integer, mặc định -1.
- Path: E_GalleryPath, mặc định OPENING.
- Start và End: Vector.
- SimpleSample và ComplexSample: ST_GalleryTraceSample.
- CanSelectPlate: Boolean, mặc định false.
- HasExpectedRolePair: Boolean, mặc định false.

Valid ở đây nghĩa là hợp đồng thực hiện được giữ, **không** nghĩa là kết quả khớp oracle. Một cặp hợp lệ nhưng gặp Foreign cần có HasExpectedRolePair=false. Không biến “kỳ vọng không đúng” thành “không chạy” để giấu dữ kiện.

### 6.2. Dữ liệu của Probe

Tạo **BP_GalleryShapeProbe**, parent Actor:

- Tắt Actor Tick.
- Không thêm primitive có collision.
- Tạo bốn mảng Instance Editable: FrontActors, RearActors, ExpectedFrontMeshes, LaneOrigins.
- FrontActors và RearActors là Static Mesh Actor reference; ExpectedFrontMeshes là Static Mesh asset reference; LaneOrigins là Vector.
- Mỗi mảng đúng bốn phần tử; gán thứ tự index như mục 3.4.
- Tạo biến Busy=false, NextSequence=1 và LastSuccessfulReport.
- Không cho UI sửa các mảng khi đang chạy.
- Tạo hằng Revision, MaxSequence=2147483647, PositionTolerance=0.01, AngleTolerance=0.01.
- ExpectedFrontMeshes phải được gán cả bốn asset, không lấy từ FrontActor rồi coi là expected.

Mảng origins là dữ liệu chuẩn cố định, không phải cache location hiện tại. Nếu mỗi lần preflight lấy location hiện tại làm chuẩn, một khung bị di chuyển sẽ tự chứng nhận chính nó.

### 6.3. Function ValidateLane

Đầu vào: LaneIndex. Đầu ra: Passed Boolean, Error String. Đây là function impure để thứ tự kiểm tra và diagnostic rõ ràng.

Nối các nhánh theo thứ tự; gặp lỗi thì Return ngay, không truy cập tiếp một reference chưa hợp lệ:

```text
Passed = false
Error = ""
Nếu số phần tử của bất kỳ mảng nào không bằng 4:
    Error = "Binding array must contain exactly four lanes"; return
Nếu LaneIndex < 0 hoặc LaneIndex >= 4:
    Error = "Lane index out of range"; return
Lấy FrontActors[LaneIndex], RearActors[LaneIndex]
Is Valid cả hai, và FrontActor != RearActor
Lấy Static Mesh Component của từng Static Mesh Actor
Is Valid cả hai component, hai component không trùng nhau
Kiểm tra FrontComponent.GetStaticMesh == ExpectedFrontMeshes[LaneIndex]
Kiểm tra RearComponent.GetStaticMesh == cube chuẩn đã audit
Kiểm tra location/rotation/scale thế giới của front và rear theo mục 3
Kiểm tra Collision Enabled == Query Only cho cả hai
Kiểm tra Object Type == WorldStatic cho cả hai
Kiểm tra response Visibility == Block cho cả hai
Kiểm tra Is Simulating Physics == false cho cả hai
Passed = true
```

Thêm biến **ExpectedRearMesh** để giữ asset cube đã audit. Đây là input cố định của Probe và cũng phải Is Valid. Không kiểm hình bảng chỉ bằng scale mà bỏ qua asset nguồn.

Kiểm tra không dùng trùng một FrontActor hoặc RearActor ở hai lane: sau khi xác nhận độ dài mảng, dùng hai For Loop index i và j>i để so sánh references. Kiểm cả FrontActors[i] với RearActors[j]. Có bất kỳ trùng nào thì trả lỗi “Duplicate fixture binding”. Tối đa tám actors của bộ fixture, vòng này không được biến thành quét toàn World mỗi Tick.

Về transform, dùng Get Actor Transform hoặc Get Component Transform phù hợp với thành phần đã bind; do fixture không có parent biến dạng, hai kiểm tra phải nhất quán. So sánh Vector bằng khoảng cách trong tolerance, rotation bằng sai khác góc đã chuẩn hóa, scale từng thành phần với mốc. Không so float bằng `==` cho transform.

Đúng reference không chứng minh nội dung asset còn nguyên hoặc có đúng ba box. Phải giữ cổng asset audit và Revision.

### 6.4. Function MakeCaseSegment

Đầu vào LaneIndex đã hợp lệ và Path. Đầu ra Passed, Start, End, Error.

Dùng Switch on E_GalleryPath và bốn cặp vector local ở mục 3.5. Mọi nhánh đặt đầy đủ cả Start lẫn End. Cộng LaneOrigins[LaneIndex] vào cả hai vector. Default hoặc dữ liệu enum không hợp lệ trả false, reset hai vector zero và diagnostic; không âm thầm dùng OPENING.

Không nhân thêm Actor scale, vì hợp đồng đã quy định frame scale một và endpoints được cho trong world axes của lane không quay. Nếu muốn quay lane, phải đổi hợp đồng sang biến đổi tọa độ rõ ràng và xây oracle mới; đừng sửa mỗi một đầu của đoạn thẳng.

### 6.5. Function ClassifySample

Đầu vào gồm RequestedComplex, ReturnValue và OutHit vừa nhận từ node trace, cùng đúng FrontActor/FrontComponent/RearActor/RearComponent của lane. Đầu ra là ST_GalleryTraceSample mới.

```text
Tạo Sample sạch từ Make ST_GalleryTraceSample
Sample.RequestedComplex = input
Sample.WasExecuted = true
Nếu ReturnValue == false:
    Sample.HasBlockingHit = false
    Sample.Role = None
    Sample.HasHitGeometry = false
    Trả Sample; không đọc hit actor cũ
Nếu ReturnValue == true:
    Break Hit Result
    Sample.HasBlockingHit = Blocking Hit
    Sample.InitialOverlap = Initial Overlap
    Ghi Hit Actor, Hit Component, Impact Point, Impact Normal, Distance
    Sample.HasHitGeometry = Blocking Hit
    Nếu Blocking Hit == false:
        Sample.Role = Foreign; trả sample để diagnostic báo bất nhất
    Nếu Hit Actor == FrontActor và Hit Component == FrontComponent:
        Sample.Role = Frame
    Ngược lại, nếu Hit Actor == RearActor và Hit Component == RearComponent:
        Sample.Role = Plate
    Ngược lại:
        Sample.Role = Foreign
    Trả Sample
```

Role của valid no-hit phải là None, không phải NotRun. NotRun chỉ là giá trị chưa thực hiện. Actor đúng nhưng component khác vẫn là Foreign; một Actor có nhiều component không được tự coi mọi hit là bề mặt đã audit.

Fixture gọi single trace nên không lọc một danh sách rồi chọn bảng phía sau khung đang block. Quy tắc “first blocking hit” là một phần của sản phẩm: khi simple bắt vào box bọc, báo Frame, không tiếp tục trace xuyên qua cho tới khi gặp bảng.

### 6.6. Function RunLinePair

Đầu vào LaneIndex và Path. Đầu ra OutReport và Error. Không dùng Delay, async task hoặc Tick giữa hai query.

```text
OutReport = Make ST_GalleryLineReport mặc định
Error = ""
Nếu Busy: Error = "Probe busy"; return
Nếu NextSequence >= MaxSequence:
    Error = "Sequence exhausted; start a new run"; return

ValidateLane -> nếu false: Error = diagnostic; return
MakeCaseSegment -> nếu false: Error = diagnostic; return
Busy = true

Chụp references và transform của front/rear thành biến local
Tạo IgnoreActors chỉ chứa Probe và driver actor không collision nếu đã truyền
Line Trace By Channel:
    Start = case Start, End = case End
    Trace Channel = Visibility
    Trace Complex = false
    Actors to Ignore = IgnoreActors
    Ignore Self = true
    Draw Debug Type = None
ReturnValue + OutHit -> ClassifySample(false) -> local SimpleSample

Line Trace By Channel:
    Mọi pin giống trên, trừ Trace Complex = true
ReturnValue + OutHit -> ClassifySample(true) -> local ComplexSample

ValidateLane lại và so references/transform với snapshot trước query
Nếu thất bại:
    Busy = false
    Error = "Fixture changed during query pair"
    return với OutReport vẫn là mặc định invalid

Tạo Report mới bằng dữ kiện case và hai local samples
Report.Valid = true
Report.Diagnostic = "Executed"
Report.Sequence = NextSequence
Report.Revision = Revision
Report.CanSelectPlate = ComplexSample.Role == Plate
Report.HasExpectedRolePair = kết quả đối chiếu bảng oracle của lane/path
NextSequence = NextSequence + 1
LastSuccessfulReport = Report
OutReport = Report
Busy = false
Return
```

Nhánh lỗi sau khi Busy=true đều phải về một vùng dọn trạng thái chung đặt Busy=false trước Return. Trong fixture đồng bộ này, postflight vẫn hữu ích như một hợp đồng để người học không bỏ quên snapshot nếu sau đó thêm callback hoặc thay graph.

CanSelectPlate dùng cột complex như chính sách minh họa cho phép chọn nhãn. Nó không là một thuật toán tự thích nghi: ở SIMPLE_BOTH, caller yêu cầu complex nhưng asset vẫn dùng box bọc, vì vậy không chọn được nhãn ở OPENING. Sửa dữ liệu asset hoặc chọn cấu hình phù hợp, không ép CanSelectPlate=true theo mã đường.

Trên lỗi setup, LastSuccessfulReport được giữ để người thử có thể xem lịch sử, nhưng OutReport của lần hiện tại invalid và view hiện tại phải hiển thị lỗi. Tuyệt đối không đưa LastSuccessfulReport ra thay OutReport khiến người dùng tưởng query lỗi vừa chọn được bảng.

### 6.7. Driver, view và cách khởi chạy

Tạo **BP_GalleryLabController**, parent Player Controller:

1. Tắt Tick nếu không cần.
2. Tạo ProbeReference kiểu BP_GalleryShapeProbe, SelectedLane=0, SelectedPath=OPENING, InputReady=false.
3. Function Initialize nhận Probe; Is Valid rồi lưu reference, đặt InputReady=true.
4. Các phím 1,2,3,4 khi Released đặt SelectedLane=0,1,2,3.
5. Q,W,E,R khi Released đặt OPENING, POST, BEAM, OUTSIDE.
6. F Released chỉ gọi một RunLinePair khi InputReady và Probe hợp lệ.
7. C Released gọi một RunCapsuleCase ở mục 8.
8. Không Enable Input cho nhiều Probe; Controller là nơi nhận lệnh duy nhất.
9. Không chạy query trong binding text, Construct widget hoặc hàm format.

Trong GameMode thử, chọn Player Controller Class này, không spawn pawn có collision vào giữa fixture. Đặt một Camera Actor không collision. Level Blueprint BeginPlay lấy Player Controller 0, cast sang BP_GalleryLabController, truyền **reference của Probe đã đặt trong level** vào Initialize và Set View Target tới camera. Không tìm Probe bằng thứ tự actor.

Set Input Mode Game Only cho driver, bảo đảm cửa sổ PIE có focus khi thử phím. Nếu muốn nút UI, nút chỉ gọi cùng function một lần và phải vô hiệu lặp do giữ phím; không vừa bind phím vừa bind click tự sinh hai lần chạy.

View tối thiểu có thể là Print String với Print to Log bật. Chỉ dựng chuỗi sau khi RunLinePair trả về:

```text
Nếu OutReport.Valid == false:
    "INVALID | " + Error
Ngược lại:
    "Revision=... Seq=... Lane=... Path=..."
    "Simple request: Role=... HasHit=... Distance=... cm"
    "Complex request: Role=... HasHit=... Distance=... cm"
    "SelectPlate=... OracleRolePair=..."
```

Chỉ in Distance, ImpactPoint khi HasHitGeometry=true; còn lại in “N/A”. Không in zero thay cho một phép đo không tồn tại. Hiện thêm tên Actor/component để đọc log được, nhưng không dùng chuỗi tên này cho phép so sánh role.

Nếu thêm widget, nó chỉ trình bày report hiện tại; lỗi thì xóa trạng thái chọn, không tự query hoặc sửa collision.

## 7. Oracle của line trace và tiêu chí nghiệm thu

### 7.1. Tự suy ra trước khi bấm chạy

Đoạn OPENING bắt đầu X=-150. Với box bọc, mặt đầu ở X=-10, nên khoảng cách hình học lý tưởng là 140 cm. Với đường đi qua lỗ render, bảng phía sau bắt đầu X=155, nên khoảng cách tới mặt bảng là 305 cm.

Đây là số suy từ tọa độ, chưa đo trong engine; chỉ áp dụng với setup đúng và không có vật lạ chặn trước.

POST ở Y=100 đi qua chân phải, còn BEAM ở Z=220 đi qua thanh ngang. Cả hai có mặt trước khung X=-10. OUTSIDE ở Y=160 nằm ngoài cả khung có bề rộng Y±120 và bảng có bề rộng Y±60.

### 7.2. Bảng kỳ vọng đầy đủ

Mỗi hàng là một lần F, tạo hai query; không gộp hai hàng độc lập thành một phép trace.

| Lane | Path | Simple request | Complex request | Chọn nhãn theo cột complex |
|---|---|---|---|---|
| COARSE_SC | OPENING | Frame, khoảng 140 cm | Plate, khoảng 305 cm | Có |
| COARSE_SC | POST | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| COARSE_SC | BEAM | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| COARSE_SC | OUTSIDE | None | None | Không |
| FRAME_SC | OPENING | Plate, khoảng 305 cm | Plate, khoảng 305 cm | Có |
| FRAME_SC | POST | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| FRAME_SC | BEAM | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| FRAME_SC | OUTSIDE | None | None | Không |
| SIMPLE_BOTH | OPENING | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| SIMPLE_BOTH | POST | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| SIMPLE_BOTH | BEAM | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| SIMPLE_BOTH | OUTSIDE | None | None | Không |
| COMPLEX_BOTH | OPENING | Plate, khoảng 305 cm | Plate, khoảng 305 cm | Có |
| COMPLEX_BOTH | POST | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| COMPLEX_BOTH | BEAM | Frame, khoảng 140 cm | Frame, khoảng 140 cm | Không |
| COMPLEX_BOTH | OUTSIDE | None | None | Không |

Với các hit giữa mặt, dùng tolerance khởi đầu 1 cm cho Distance và local X của ImpactPoint; so role và reference phải đúng tuyệt đối. Tolerance không được dùng để bỏ qua hit Foreign, sai lane, sai mesh hoặc InitialOverlap=true. Nếu sai số lớn hơn, lưu số thật và điều tra trước khi nới ngưỡng.

Không đặt yêu cầu “mọi normal/FaceIndex đều giống hệt giữa hai representation”. Các mặt được biểu diễn khác nhau và dữ liệu phụ không phải tiêu chí của chức năng chọn nhãn này.

### 7.3. Điều kiện để một lần thử đạt

Một hàng line được ghi PASS khi:

- Asset audit của Revision đã có bằng chứng.
- Preflight và postflight đạt.
- Hai sample đều WasExecuted=true.
- Không có initial overlap ở ca nền.
- Role và exact references đúng bảng oracle.
- Dữ kiện hit giữa mặt nằm trong tolerance đã công bố.
- No-hit không mang geometry cũ.
- CanSelectPlate đúng chính sách minh họa.
- Log cho biết lane, path, revision và sequence của chính lần hiện tại.

Report.Valid=true chỉ là một điều kiện trong danh sách này. Không để UI tô xanh toàn bộ lần thử chỉ vì function đã chạy tới cuối.

### 7.4. Ca lỗi có chủ ý, độc lập với oracle nền

Chạy từng ca riêng, khôi phục fixture trước khi chuyển ca:

| Mã | Thay đổi để thử | Kết quả hợp đồng cần thấy |
|---|---|---|
| N01 | Xóa binding rear của lane đang chọn | Invalid trước query, không chọn nhãn |
| N02 | Gán rear trùng front | Invalid với diagnostic binding |
| N03 | Di chuyển frame 5 cm | Invalid vì transform không đúng mốc |
| N04 | Đổi Visibility của rear thành Ignore | Invalid vì response không đúng fixture |
| N05 | Chọn LaneIndex=4 bằng nút thử riêng | Invalid, không truy cập mảng vượt phạm vi |
| N06 | Đặt vật block lạ ở X=-80 qua OPENING | Valid query, role Foreign, oracle không đạt |
| N07 | Gọi OUTSIDE ngay sau OPENING đã chọn bảng | Valid no-hit; không giữ Plate hay Distance cũ |
| N08 | Lưu rồi mở lại level trong phiên mới | Bindings và Revision phải được kiểm lại |

N06 không được tự thêm vật lạ vào ignore list. Hãy ghi Actor/component đã chặn, tháo vật thử bằng thao tác editor có chủ ý rồi chạy lại ca nền. Không viết logic “thấy Foreign thì trace tiếp” vì nó thay đổi hợp đồng single first-blocking hit.

N04 bị preflight chặn là đúng ở fixture nghiệm thu. Muốn nghiên cứu response Ignore, tạo một ca nghiên cứu có hợp đồng khác; không vô hiệu validator của ca nền rồi báo ca nền PASS.

## 8. Capsule: khoảng trống cho shape, không phải Character pass

### 8.1. Đủ rộng chưa có nghĩa đủ cao

Capsule trong bài có radius 34 cm, half height 88 cm. Half height của node tính từ tâm tới đỉnh ngoài cùng của bán cầu, không phải chỉ nửa đoạn trụ. Node Capsule Trace By Channel thực hiện sweep và trả blocking hit đầu tiên. [CapsuleTraceSingle — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/CapsuleTraceSingle?application_version=5.5)

Tâm Z=100 tạo miền Z từ 12 tới 188, còn Y từ -34 tới 34. Với lỗ lý tưởng Y(-80,80), Z(0,200):

- Dư ngang mỗi bên là 80-34=46 cm.
- Dư phía trên là 200-188=12 cm.
- Đáy capsule ở Z=12, không cắt mặt Z=0.
- Không có sàn collision trong ca này.

Đây là phép kiểm hình học của shape không quay ở vị trí đã cho. Nó không tính camera, bước chân, animation root motion, độ dốc, step-up hay chiều cao Character khác.

### 8.2. Function RunCapsuleCase

Tạo struct **ST_GalleryCapsuleReport** riêng, gồm Valid, Diagnostic, Revision, Sequence, LaneIndex, Start, End, Radius, HalfHeight và Sample. Không ghi đè LastSuccessfulReport của line bằng một capsule report khác kiểu.

Function nhận LaneIndex và trả OutCapsuleReport/Error:

1. Reset output invalid trước mọi nhánh.
2. Kiểm Busy, giới hạn sequence và ValidateLane giống line.
3. Đặt Start=Origin+(-150,0,100), End=Origin+(80,0,100).
4. Chụp references/transform; Busy=true.
5. Gọi đúng một **Capsule Trace By Channel**, Visibility, Trace Complex=false, radius 34, half height 88, Ignore Self=true, Draw Debug=None.
6. Actors to Ignore gồm Probe, rear của lane và driver nếu có. Không ignore front.
7. Phân loại bằng cùng exact actor/component logic; rear bị ignore nên Plate là bất thường cần báo.
8. Postflight lại như line; mọi đường thoát sau bước Busy đều clear Busy.
9. Tạo report Valid=true, cấp sequence, ghi Sample và publish riêng.
10. Driver chỉ trình bày capsule report của lần C hiện tại.

Phân biệt **Location** và **Impact Point** khi đọc sweep. Location mô tả vị trí shape tại thời điểm hit, còn Impact Point là điểm tiếp xúc trên bề mặt. Không dùng X của tâm capsule như X của mặt trước khung. Struct Sample ở trên lưu ImpactPoint; nếu cần phân tích tâm, thêm field HitLocation và ghi nhãn rõ, không đổi nghĩa field cũ.

### 8.3. Kỳ vọng sweep ở OPENING

| Lane | Kỳ vọng query với capsule simple request | Giải thích từ fixture |
|---|---|---|
| COARSE_SC | Frame chặn | Một box phủ khoảng mở |
| FRAME_SC | Không blocking hit | Ba box để đủ khoảng trống cho capsule đã cho |
| SIMPLE_BOTH | Frame chặn | Simple request vẫn đi vào box bọc |
| COMPLEX_BOTH | Không blocking hit | Yêu cầu được ánh xạ sang hình tam giác của khung |

Ở box bọc, tâm capsule lý tưởng chạm khi X gần -44 vì mặt trước ở -10 và radius 34. Không dùng con số này như kết quả solver đã đo, cũng không đòi tiếp xúc sweep trùng tuyệt đối với công thức mặt phẳng: hãy lưu Location/ImpactPoint/Distance và kiểm margin của bản engine khi thực sự chạy.

Một line đơn không có bán kính. Nếu giảm bề rộng lỗ xuống nhỏ hơn đường kính capsule, line ở tâm vẫn có thể đi qua trong khi capsule bị chặn. Vì vậy “complex line thấy bảng” không đủ làm điều kiện mở một tuyến đi cho nhân vật.

### 8.4. Cổng chuyển động và cổng physics

Để quyết định cho người chơi đi qua, cần thêm thử nghiệm của Character thật: kích thước capsule, response của hai phía, movement mode, sàn, độ dốc, bước lên và camera. Không dùng kết quả “camera editor bay qua” thay thế. Bộ GalleryShapeLab hiện tại chỉ có bằng chứng query nếu người học thực sự chạy.

Để một vật thể tự mô phỏng, cần dữ liệu collision phù hợp với body và cấu hình physics, không chỉ một complex query trúng. Với asset Use Complex Collision As Simple, không bật Simulate Physics cho chính asset ấy rồi kỳ vọng nó là body động thông thường. Nguồn Epic ghi hạn chế này; cảnh tĩnh vẫn có thể tương tác với một body khác dùng simple collision. [Giới hạn mô phỏng trong Simple versus Complex — Epic UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?application_version=5.6)

Nếu tác phẩm phải rơi, xoay hoặc được di chuyển bằng mô phỏng, lựa chọn đầu tiên để thử ở ví dụ này là bộ ba box/convex phù hợp và một ca physics riêng. Đừng chuyển từ một trace ở Query Only sang tuyên bố “vật rơi ổn định”. Bản thiết kế chưa thu bằng chứng rơi, tiếp xúc lặp, ổn định hay hiệu năng solver.

Bệ trưng bày là ví dụ tương tự: bệ tĩnh có mặt lõm cần truy vấn chính xác và bệ là vật động cần shape ổn định là hai yêu cầu khác nhau. Chọn một biểu diễn không làm biến mất nghĩa vụ kiểm thử yêu cầu còn lại.

## 9. Quyết định kỹ thuật và bằng chứng hiệu năng

### 9.1. Chọn theo sản phẩm, không theo một checkbox

Với sản phẩm GalleryShapeLab, đề xuất ban đầu là **FRAME_SC**:

- Simple gồm ba box giữ khoảng mở cho shape query.
- Complex vẫn có sẵn cho thao tác chọn bề mặt cần theo render.
- Hai trách nhiệm có thể được kiểm riêng.
- Không cần dùng một mesh tam giác làm body động chỉ để sửa box bọc sai.

Đây là lựa chọn thiết kế cho hình ba phần có thể biên soạn gọn. Một tác phẩm chi tiết hơn có thể cần số hull khác hoặc collision mesh riêng; quyết định đó cần nhìn yêu cầu cụ thể và đo lại.

COARSE_SC vẫn hữu ích nếu sản phẩm cố ý coi toàn khung là vùng không đi vào, trong khi cho chọn nhãn theo bề mặt. Khi ấy khác biệt hai đường query không là lỗi, nhưng tài liệu cần nói rõ vùng không đi vào được thiết kế như vậy.

SIMPLE_BOTH chỉ hợp nếu approximation đơn giản đáp ứng luôn các query được gọi là complex trong sản phẩm. COMPLEX_BOTH có thể hữu ích cho hình tĩnh theo yêu cầu riêng, không là cách lười biên soạn simple cho mọi đồ vật.

### 9.2. Không suy thời gian từ tên biểu diễn

Mười sáu line case xác minh chức năng, không là benchmark. Kế hoạch đo riêng phải ghi engine/platform/build; Revision và số triangles/hulls/instances; loại query, tỷ lệ hit/miss, phân bố endpoints, tần suất; chế độ Editor/Standalone/packaged; warm-up, số mẫu, profiler và vùng đo. Tắt debug draw, tách UI/log; xét cooking, memory hoặc simulation nếu thuộc yêu cầu.

Không so hai workload khác nhau rồi quy mọi chênh lệch cho simple/complex. Đo tổng graph Blueprint thì gọi là chi phí graph, không gọi riêng chi phí collision. Chưa đo thì không công bố tỷ lệ hoặc số microsecond.

### 9.3. Dạng hồ sơ để không đánh tráo expected thành observed

Mỗi lần nghiệm thu tạo một hàng:

```text
RunId,Engine,Build,Revision,Lane,Path,QueryKind,RequestedComplex,
ExpectedRole,ObservedRole,ObservedActor,ObservedComponent,
HasBlockingHit,InitialOverlap,DistanceCm,ImpactLocalX,Result,Notes
```

Hai query trong cặp line có hai hàng cùng RunId và cùng sequence, khác RequestedComplex. Capsule có QueryKind=Capsule và thông số shape ghi trong Notes hoặc cột riêng. Dùng N/A cho giá trị không tồn tại; giữ Result=NOT RUN cho hàng chưa thực hiện.

Lưu cùng hồ sơ:

- Ảnh audit asset với simple và complex xem riêng.
- Ảnh Details của component về Enabled và response.
- Graph driver đủ thấy các pin khác biệt.
- Log hoặc capture của từng ca thực hiện.
- Sai khác, điều tra và Revision sau sửa.
- Tách trạng thái line, capsule, Character và physics.

### 9.4. Cổng bàn giao và giới hạn xác nhận

| Cổng | Điều kiện chấp nhận | Không được suy rộng |
|---|---|---|
| Asset | Ảnh/simple shapes, complexity, bounds và Revision khớp asset đã lưu | Reference đúng không chứng minh nội dung asset chưa đổi |
| Line | Từng hàng của mục 7 đạt đủ điều kiện, không chỉ Report.Valid | Không có bán kính nên không chứng minh lối đi |
| Capsule | Đúng radius/half height, ignore list và oracle mục 8 | Không thay thử nghiệm CharacterMovement hoặc camera |
| Rigid body | Có một ca mô phỏng riêng, cấu hình hỗ trợ và quan sát tiếp xúc | Query Only của fixture không chứng minh simulation pass |
| Hiệu năng | Có workload tương đương, profiler, cấu hình đích và số mẫu công bố | Không lấy số hàng PASS hoặc số primitive để bịa thời gian |

Người nhận phải thấy cả kết quả chưa đạt và chưa chạy. Chẳng hạn, line đã có log nhưng chưa dựng capsule thì ghi line theo bằng chứng thực tế, capsule=NOT RUN; không ghi toàn sản phẩm PASS. Khi đổi collision representation, tạo Revision mới và chạy lại các cổng chịu ảnh hưởng; lưu lịch sử cũ dưới Revision cũ để tái lập được quyết định.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao kết luận bị lệch | Cách sửa có thể kiểm lại |
|---|---|---|
| Chỉ nhìn ảnh render rồi quyết định collision đúng | Vùng rỗng của ảnh chưa nói simple có rỗng không | Xem từng lớp collision và ghi cấu hình asset |
| Dùng một convex hull cho cả khung lõm | Khối lồi bọc qua khoảng mở | Biên soạn nhiều khối theo phần hoặc chứng minh thiết kế cố ý phủ lỗ |
| Đổi cả channel lẫn Trace Complex trong cùng so sánh | Không biết yếu tố nào làm đổi kết quả | Giữ nguyên mọi pin trừ yêu cầu biểu diễn |
| Quên SIMPLE_BOTH ánh xạ request | Caller complex vẫn có thể dùng simple | Đọc Complexity cùng sample RequestedComplex |
| Dùng preset để tìm Complexity | Preset của component khác thuộc tính asset | Audit Static Mesh và component ở hai cổng riêng |
| Lấy Actor label để cấp quyền chọn bảng | Trùng tên, đổi tên hoặc sai component vẫn có thể được chấp nhận | So exact Actor và Primitive Component đã bind |
| Hiển thị hit của lần trước khi no-hit | Cache không được reset | Tạo sample mới và chỉ đọc geometry khi có cờ |
| Trace xuyên tiếp sau first block cho tới bảng | Đổi nghĩa truy vấn và giấu vật chắn | Báo Frame/Foreign đúng hit đầu |
| Chỉ thử line ở tâm rồi cho nhân vật qua | Đoạn thẳng không có bán kính, chiều cao | Thêm shape query và cổng Character riêng |
| Bật Simulate Physics để làm query “thật” | Trộn hai loại nhiệm vụ, có thể thay đổi scene | Giữ Query Only cho fixture, lập ca physics riêng |
| Tuyên bố complex chậm theo một lần F | Không đủ số mẫu và không tách debug | Lập workload/profiling riêng, công bố phạm vi |
| Đổi asset cùng tên nhưng giữ report cũ | Reference đúng không bảo đảm nội dung còn như cũ | Tăng Revision, audit và chạy lại oracle |

Điều tra theo thứ tự: **đường đi → lọc → identity → representation → hình cụ thể → bằng chứng phụ**.

## Bài thực hành

Chưa mở đáp án. Mỗi bài cần nêu dự đoán, căn cứ từ fixture và bằng chứng còn thiếu; không ghi PASS nếu chưa chạy.

### Bài 1 — Chọn hình cho hai trách nhiệm

Một hiện vật dùng COARSE_SC. Sản phẩm yêu cầu capsule của mục 8 đi qua khoảng mở và người xem chọn bảng nhãn qua cùng khoảng mở. Chọn cấu hình ban đầu từ bốn lane và giải thích vì sao chỉ bật Trace Complex cho line chưa đủ.

### Bài 2 — Truy vết ánh xạ

Giữ SIMPLE_BOTH và chạy OPENING. Caller đặt Trace Complex=true. Dự đoán role đầu tiên và khoảng cách hình học; giải thích vì sao kết quả đó không chứng minh node bỏ qua pin.

### Bài 3 — Thay đổi kích thước shape

Giữ FRAME_SC, nhưng capsule có radius=82 và half height=88, tâm vẫn (0,0,100). So với lỗ gốc, nêu điều kiện ngang nào không đạt. Không cần chạy solver để khẳng định một khoảng cách tiếp xúc chính xác.

### Bài 4 — Lỗi dữ liệu hay lỗi thực hiện?

Ở COARSE_SC/OPENING, log nói simple=Frame và complex=Foreign. Người thử cho biết đã thêm một cube đặc ở local X=-80, cắt đoạn OPENING, Query Only, Visibility=Block và Simple And Complex với cả hai biểu diễn kín. Coi đây là log cần điều tra, không mặc định nó nhất quán với mô tả setup. Người học đề nghị thêm cube vào ignore list tự động rồi báo PASS. Đánh giá đề nghị, chỉ ra điểm bất nhất và nêu dữ liệu cần lưu trước khi sửa scene.

### Bài 5 — Cache và UI

Một lần OPENING có complex=Plate. Ngay sau đó chạy OUTSIDE và cả hai trace trả false. Viết bộ field quan trọng của sample mới và trạng thái chọn nhãn. Vì sao dùng lại Distance=305 là lỗi dù chuỗi tên Actor đã được xóa?

### Bài 6 — Bằng chứng để chọn bệ động

Nhóm định đổi một bệ trưng bày từ tĩnh sang vật thể tự mô phỏng. Họ có kết quả line trace complex đúng ở mọi mặt nhìn thấy. Nêu quyết định nào chưa được chứng minh, một hướng collision cần thử và tối thiểu ba nhóm bằng chứng mới.

### Bài 7 — Sửa setup có kiểm soát

Bạn thấy mọi POST đều miss dù asset audit đúng. Chọn ba cổng cần kiểm trước khi chỉnh collision asset. Sau khi sửa một response sai, cần làm gì với các hàng NOT RUN hoặc FAIL cũ?

<details>
<summary>Đáp án đối chiếu bài tập</summary>

**Bài 1.** FRAME_SC là điểm bắt đầu hợp lý: ba box giữ khoảng mở cho capsule theo dữ kiện đã cho, complex còn phục vụ chọn theo hình. Complex line trên COARSE_SC có thể thấy bảng nhưng simple capsule vẫn gặp box bọc. Cần thực chạy hai loại query và cổng Character nếu yêu cầu là nhân vật thật.

**Bài 2.** Kỳ vọng Frame ở khoảng 140 cm. Use Simple Collision As Complex chuyển complex request sang box bọc. Hãy kiểm asset audit và role/identity; không coi tên pin là bằng chứng đã dùng tam giác.

**Bài 3.** Đường kính 164 cm lớn hơn lỗ rộng 160 cm; radius 82 vượt nửa lỗ 80 mỗi phía. Clearance ngang là -2 cm, không còn đủ. Line ở tâm vẫn có thể qua; một thời điểm hay điểm tiếp xúc cụ thể phải được đo bằng sweep hợp lệ.

**Bài 4.** Không tự ignore. Theo setup cube đặc đã mô tả, nó ở trước khung và block cả hai yêu cầu, nên kỳ vọng cả simple lẫn complex đều là Foreign. Cặp Frame/Foreign chưa nhất quán: cần kiểm hai endpoints, pin/filter/ignore list, cấu hình thực của cube, sequence và khả năng ghép log khác lần; chưa đủ bằng chứng để kết luận nguyên nhân cụ thể. Lưu identity component, transform, channel, cấu hình cả hai biểu diễn, Revision và report trước khi sửa. Tháo vật thử hoặc thay thiết kế một cách có chủ ý rồi chạy lại ca nền; hàng cũ vẫn là sai khác quan sát được, không viết lại thành PASS.

**Bài 5.** WasExecuted=true, HasBlockingHit=false, Role=None, HasHitGeometry=false, references rỗng, geometry mặc định không được trình bày, CanSelectPlate=false. Distance cũ là phép đo của lần khác; dù xóa tên Actor, nó vẫn khiến report bịa có hình học hit.

**Bài 6.** Chưa chứng minh một body động có collision hỗ trợ và mô phỏng ổn định. Thử simple nhiều khối/convex phù hợp. Cần audit body/configuration, thử chuyển động và tiếp xúc có kiểm soát, kiểm ổn định qua nhiều lần, và đo workload trên nền tảng đích nếu có ngân sách hiệu năng. Không bật mô phỏng cho chính asset ComplexAsSimple rồi suy từ trace.

**Bài 7.** Kiểm endpoints/origin, Collision Enabled và response Visibility, bindings/mesh/component thực trong level. Nếu đổi cấu hình, ghi nguyên nhân và Revision, giữ lịch sử các hàng cũ, chạy lại hàng bị ảnh hưởng; không chỉ thay nhãn FAIL thành PASS vì đã chỉnh một ô.

</details>

## Câu hỏi tự kiểm tra

1. Simple có bắt buộc chỉ có một box không?
2. Vì sao Trace Complex=true chưa đủ để biết tam giác đã được dùng?
3. Query Only có đồng nghĩa NoCollision không?
4. Vì sao plate phía sau giúp fixture mạnh hơn một phép miss?
5. Tại sao một hit đúng Actor nhưng khác component là Foreign?
6. OUTSIDE không hit có phải RunLinePair thất bại không?
7. Half height 88 có làm chiều cao đầy đủ của capsule là 88 không?
8. Capsule pass có chứng minh CharacterMovement và camera pass không?
9. Report.Valid và HasExpectedRolePair khác nhau ở đâu?
10. Một bảng line PASS có đủ để công bố tỷ lệ hiệu năng không?

<details>
<summary>Gợi ý tự kiểm</summary>

1. Không. Simple có thể gồm nhiều primitive hoặc khối lồi; FRAME_SC dùng ba box để không bọc kín phần lõm của khung.
2. Trace Complex là yêu cầu của caller, còn asset có cờ ánh xạ yêu cầu. Với SimpleAsComplex, caller yêu cầu complex nhưng vẫn kiểm simple; phải đọc cả hai dữ kiện.
3. Không. Query Only vẫn tham gia spatial queries nên line/capsule có thể gặp nó, nhưng cấu hình đó không đưa body vào mô phỏng physics.
4. Plate là đích cụ thể có reference và vị trí đã biết. Hit đúng plate chứng minh đường đi tới đích trong ca này; miss chỉ nói query không tìm được blocking hit, không tự là thao tác chọn thành công.
5. Actor có thể có component ngoài dự kiến. Hợp đồng chỉ audit một component, nên nhận cả Actor sẽ chấp nhận bề mặt chưa kiểm hoặc sai dữ liệu.
6. Không. Nếu preflight/postflight đạt và trace thực sự chạy, OUTSIDE tạo report hợp lệ với hai sample None; đây là oracle no-hit có chủ ý, không phải NotRun.
7. Không. Half height đã gồm bán cầu; chiều cao ngoài cùng là 2 × 88 = 176 cm. Dùng 88 làm chiều cao đầy đủ sẽ đánh giá sai clearance trên/dưới.
8. Không. Shape query chỉ kiểm capsule, tuyến và filter đã cho. CharacterMovement, sàn, step-up, camera và animation cần ca riêng trước khi kết luận trải nghiệm đi qua.
9. Valid xác nhận giữ hợp đồng thực hiện; HasExpectedRolePair đối chiếu cặp role với oracle. Vật lạ có thể cho Valid=true nhưng role pair=false, và PASS đầy đủ còn cần asset audit cùng các điều kiện mục 7.3.
10. Không. Bảng line PASS chỉ là bằng chứng chức năng cho 16 ca. Cần workload đo riêng, bản build/nền tảng, profiler và phạm vi báo cáo để nói về chi phí hoặc tỷ lệ hiệu năng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi đúng bài lựa chọn simple/complex.
- [ ] Hình Π có khoảng mở thật trong hình học, không chỉ alpha.
- [ ] Asset cube nguồn được kiểm kích thước và simple shape.
- [ ] Bốn asset giữ cùng render nhưng có cấu hình khác đúng bảng.
- [ ] FRAME_SC có ba simple box đúng chỗ, không có box bọc dư.
- [ ] Pivot, bounds, scale và rotation đúng mốc fixture.
- [ ] Có asset audit sau Save/mở lại và ghi Revision.
- [ ] Bốn lane và bảng phía sau không chồng nhau.
- [ ] Query Only, WorldStatic và Visibility Block đúng component.
- [ ] Driver bind exact references, không dựa vào thứ tự tìm Actor.
- [ ] Hai line query chỉ khác RequestedComplex.
- [ ] Mọi output được reset trước nhánh lỗi và no-hit.
- [ ] Có phân biệt NotRun, None, Frame, Plate và Foreign.
- [ ] Chạy hoặc ghi NOT RUN cho từng hàng oracle.
- [ ] Capsule dùng shape/ignore list riêng và không được ghi như Character pass.
- [ ] Không bật mô phỏng cho asset ComplexAsSimple trong fixture.
- [ ] Không lấy debug draw hoặc tên representation làm bằng chứng hiệu năng.
- [ ] Có hồ sơ lỗi, khôi phục scene và chạy lại sau thay Revision.

**Kết luận:** kiểm filter, ánh xạ asset và hình thực theo câu hỏi sản phẩm. Ba khối simple có thể giữ lỗ mà một box bọc che kín; complex có trách nhiệm riêng.

## Tài liệu tham khảo

Các trang chính thức Epic dưới đây đã được đối chiếu cho nghĩa của cờ và pin. Fixture thiết kế theo UE 5.6; hai trang API giữ rõ mốc 5.5, vì vậy cần đối chiếu node thực của bản engine đang dùng.

- [Simple versus Complex Collision, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?application_version=5.6) — Tra hai loại shape, cờ Collision Complexity và giới hạn không tự mô phỏng của asset dùng complex làm simple.
- [CollisionTraceFlag, Unreal Python API 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/CollisionTraceFlag?application_version=5.6) — Tra enum ánh xạ scene query và DefaultShapeComplexity; đọc làm tài liệu tham chiếu, không cần chạy Python trong Blueprint.
- [LineTraceSingle, C++ API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/LineTraceSingle?application_version=5.5) — Đối chiếu Line Trace By Channel, các pin và nghĩa first blocking hit.
- [CapsuleTraceSingle, C++ API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/CapsuleTraceSingle?application_version=5.5) — Đối chiếu capsule sweep, radius và half height tính tới đầu bán cầu; không nhầm với chiều dài phần trụ.

Tài liệu API xác định hợp đồng node, không chứng minh fixture đã chạy. Hồ sơ runtime và phép đo hiệu năng của GalleryShapeLab vẫn cần được thu riêng; không có kết quả chạy mới nào được tạo trong lần biên tập này.
