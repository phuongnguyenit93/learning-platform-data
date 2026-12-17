# Nhập Skeletal Mesh và kiểm tra skeleton, skinning cùng dữ liệu hoạt ảnh

> **Trọng tâm:** Một con rối trưng bày nhìn đúng ở tư thế đứng yên vẫn có thể dùng nhầm Skeleton, có đỉnh chịu sai bone hoặc chứa clip không đúng khoảng thời gian. Bài này đưa một mô hình bảng cánh cách điệu từ DCC vào Unreal Engine, kiểm từng lớp rồi mới cho chạy chuyển động trang trí nhẹ.
>
> **Nguyên tắc cốt lõi:** Giữ riêng hình học, bộ khung tham chiếu, trọng số skin, dữ liệu clip và thành phần đang phát. Một lớp đúng không bù cho lớp khác chưa được kiểm; không sửa Scale của Actor hoặc đổi reference pose để che lỗi xuất–nhập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Skeletal Mesh, Skeleton Asset, reference pose, skin weights và Animation Sequence.
- Chuẩn bị một mô hình phi nhân dạng có hierarchy, origin, đơn vị và miền biến dạng kiểm kê được.
- Tách lượt nhập mesh khỏi lượt nhập animation, chọn Skeleton có chủ đích và giữ lại cấu hình hiệu lực.
- Kiểm tên/quan hệ bone, tư thế tham chiếu, biến dạng từng phần và sự liên kết giữa clip với mesh.
- Đọc sample rate, khoảng thời gian, tracks và playback mà không nhầm frame hiển thị với số mẫu.
- Dựng sản phẩm Blueprint nhỏ có nguồn phát duy nhất, giới hạn quan sát và đường dọn dẹp rõ ràng.
- Thiết kế ca reimport cùng hồi quy, chỉ công bố tới mức bằng chứng thực tế hỗ trợ.

Bài thuộc chương **Nhập tài nguyên** của module Unreal Engine với Blueprint và C++. Artifact chọn Blueprint để người học tập trung vào hợp đồng tài nguyên. Ví dụ là một bảng trưng bày gỗ cách điệu có hai cánh, không phải cơ thể người, không mô phỏng sinh học hoặc cơ cấu ngoài đời. Cánh chỉ xoay nhẹ bằng dữ liệu hoạt ảnh; không dùng ragdoll, lực, va đập hay cloth solver.

**Giới hạn xác nhận:** đây là đặc tả để dựng lại. Chưa tạo tệp DCC, xuất FBX, import Unreal, biên dịch Blueprint, chạy PIE hoặc đóng gói fixture. Mọi ô thực nghiệm khởi đầu **NOT RUN**; các phép tính là oracle từ thiết kế, không phải số đo engine. Đối chiếu hướng dẫn Editor UE 5.6 và API UE 5.5; ghi rõ bản đang cài trước khi triển khai.

## 1. Mô hình tư duy: năm lớp không được nhập làm một

### 1.1. Hình học không phải bộ khung

Skeletal Mesh chứa hình học cùng dữ liệu cần để biến dạng theo bone. Skeleton Asset biểu diễn hierarchy và là nơi liên kết dữ liệu animation. Hai tài nguyên có thể được tạo cùng một lượt import nhưng không vì vậy trở thành một tệp hoặc có cùng vòng đời thay đổi.

[FBX Skeletal Mesh Pipeline, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-skeletal-mesh-pipeline-in-unreal-engine?application_version=5.6) giải thích việc chuyển mesh đã skin và hierarchy qua FBX. Trong bài, quy tắc nguồn cố ý nhỏ để có thể lần từng quan hệ, không phải cấu hình tối ưu cho mọi sản phẩm.

### 1.2. Ba loại pose cần giữ tên

- **Reference pose:** cấu hình khung/mesh dùng làm mốc của tài nguyên.
- **Pose tại một thời điểm của clip:** kết quả khi đánh giá dữ liệu hoạt ảnh.
- **Pose đang được component trình bày:** còn phụ thuộc tài nguyên gán, chế độ animation, thời gian và những hệ điều khiển khác.

### 1.3. Skinning là quan hệ đỉnh–bone

Mỗi đỉnh nhận ảnh hưởng từ các bone với trọng số. Với mô hình cứng của bài, chính sách rất đơn giản: mỗi đảo hình học chỉ chịu đúng một bone, trọng số 1.0. Đây là lựa chọn nghệ thuật của bảng cánh, không phải lời khuyên rằng nhân vật mềm cũng nên gắn cứng.

Tổng trọng số bằng một chưa đủ đúng. Một đỉnh gắn 0.5 vào cánh trái và 0.5 vào thân có tổng hợp lệ nhưng sai hợp đồng của bài. Cần kiểm cả **bone nào**, **bao nhiêu** và **kết quả biến dạng**.

### 1.4. Clip không phải lệnh di chuyển Actor

Animation Sequence mô tả thay đổi theo thời gian trên bộ khung. Đặt Actor ở một vị trí và phát clip là hai thao tác khác nhau. Fixture giữ root không dịch, mọi scale bone bằng một; vì vậy một Actor trôi trong level là dấu hiệu cần khoanh vùng, không phải chuyển động được yêu cầu.

Không có root motion, montage, Animation Blueprint, retargeting, post-process animation hay leader-pose component trong baseline. Những hệ đó có thể hữu ích, nhưng thêm chúng lúc nhập tài nguyên sẽ làm tăng số nguồn có thể giải thích sai khác.

### 1.5. Bằng chứng theo lớp

| Câu hỏi | Bằng chứng phù hợp | Không thay thế được bằng |
|---|---|---|
| Đã xuất đúng nguồn? | selection, hierarchy, profile, revision, tệp FBX xác định | tên tệp có chữ final |
| Mesh đúng tỷ lệ? | kích thước ở reference pose, transform và đơn vị có nhãn | Actor được scale cho vừa bàn |
| Hierarchy đúng? | bảng bone và parent của đúng mesh | hình cây nhìn gần giống |
| Skin đúng? | audit nhóm đỉnh và các pose cô lập có đối chiếu | tổng số bone đúng |
| Clip đúng? | Skeleton, khoảng thời gian, track và các mốc pose | nút Play sáng |
| Runtime đúng? | component/asset/mode, log và quan sát cùng lượt | clip chạy trong cửa sổ preview khác |

## 2. Chọn pipeline trước khi nhập

Bài dùng FBX với **hai nguồn nhập riêng**: một tệp mesh/reference skeleton, một tệp clip. Không trộn với Interchange trong cùng bộ số liệu. Nếu Unreal mở giao diện Interchange thay cho FBX Import Options được mô tả, ghi ImporterRoute rồi dừng bước áp preset; đối chiếu workflow của bản đang cài hoặc tạo lượt thử riêng. Không giả định hai checkbox trùng tên có toàn bộ tác dụng giống nhau.

Epic ghi FBX pipeline sử dụng FBX 2020.2. Trình xuất của một DCC khác có thể dùng biến thể khác; cần ghi định dạng thực và qualification, không gắn nhãn tương thích chỉ vì đuôi .fbx. Với Blender, tên và cách hiện lựa chọn có thể khác Maya. Profile trong bài là **ứng viên cần kiểm**, không phải preset bảo đảm mọi phiên bản.

### 2.1. Phạm vi baseline

| Thuộc tính | Quyết định của fixture |
|---|---|
| Loại mô hình | Bảng trưng bày phi nhân dạng, ba đảo hình học cứng |
| Bộ khung nguồn | Một root, hai con trực tiếp; không control/helper bone |
| Hoạt ảnh | Một clip duy nhất, 2 giây, không lặp trong runtime test |
| Skin | Một bone/đỉnh, trọng số 1, không envelope |
| Đồ họa | Một vật liệu đơn giản; không texture, morph, LOD hoặc Nanite |
| Vật lý | Không Physics Asset, No Collision, không simulate |
| Kiểm runtime | Một SkeletalMeshComponent, Single Node, một owner |
| Đơn vị đích | Centimeter, Actor/component scale một |
| Phạm vi xác nhận | Import và playback; không đánh giá hiệu năng hay chuyển động người |

### 2.2. Luồng đầu-cuối

```mermaid
flowchart TD
    A[Chốt source và manifest] --> B[Audit mesh và hierarchy]
    B --> C{Weight đúng từng đảo}
    C -->|Không| D[Sửa nguồn rồi revision mới]
    C -->|Có| E[Kiểm pose và clip trong DCC]
    E --> F[Xuất mesh và clip riêng]
    F --> G[Import mesh vào thư mục mới]
    G --> H{Reference pose và Skeleton đúng}
    H -->|Không| I[Giữ lỗi import và dừng]
    H -->|Có| J[Import clip vào Skeleton đã chọn]
    J --> K[Kiểm mốc thời gian và biến dạng]
    K --> L{Có bằng chứng đầy đủ}
    L -->|Chưa| M[Giữ NOT RUN hoặc INCONCLUSIVE]
    L -->|Có| N[Dựng component phát đơn]
    N --> O[Thu report có giới hạn]
    O --> P[Reimport một thay đổi và hồi quy]
    P --> Q[Bàn giao giới hạn cùng bằng chứng]
```

## 3. Sản phẩm mẫu: Museum Folding Board Import Lab

### 3.1. Đầu vào và đầu ra

Người phụ trách muốn đặt một bảng có hai cánh nhỏ trong phòng trưng bày ảo. Hai cánh mở nhẹ rồi về vị trí ban đầu, thân giữ nguyên. Người khác phải nhập lại từ nguồn mà không scale Actor, đổi pose hoặc chọn ngẫu nhiên một Skeleton có sẵn.

Đầu ra bàn giao gồm:

1. Một nguồn DCC có mesh, armature ba bone và một action đã chốt.
2. Hai FBX: bản mesh không animation và bản animation đúng clip.
3. Một Skeletal Mesh, một Skeleton mới và một Animation Sequence gắn đúng.
4. Bộ ảnh/reference audit, bảng trọng số nguồn và phiếu clip.
5. Level có một BP_FoldingBoardAudit phát đúng một lần theo lệnh.
6. Report hữu hạn, ca độc lập, hồ sơ reimport và danh sách điều chưa xác nhận.

Tên logic đề nghị là SK_Board, SKEL_Board, AS_BoardGentle. Tên do importer tự sinh có thể khác; đổi tên có kiểm soát rồi ghi asset path thực. Đừng kiểm bằng cách chỉ so display name.

### 3.2. Hệ tọa độ thiết kế

Bảng thiết kế dùng X là hướng ra mặt trước, Y là chiều ngang, Z hướng lên. Dữ kiện sau tính bằng centimeter ở **không gian mẫu thiết kế**, chưa phải lời cam kết rằng Euler của DCC sẽ giữ nguyên khi nhập.

Blender có thể dựng bằng meter: chia mỗi tọa độ cho 100, Metric Unit Scale=1 và ghi giá trị hiệu lực. Bộ số học dưới đây vẫn là hợp đồng đích: bề ngang 160 cm, miền Z của mesh 30..130 cm (cao hình học 100 cm), độ dày 10 cm.

Không xoay mesh trong Edit Mode rồi quên đổi bảng. Nếu DCC dùng hướng trước khác, viết rõ phép ánh xạ của ExportProfile và kiểm bằng dấu nhận dạng bất đối xứng.

| Đảo hình học | Min thiết kế (X,Y,Z) cm | Max thiết kế cm | Bone duy nhất |
|---|---|---|---|
| BoardBody | (-5,-30,30) | (5,30,130) | museum_root |
| BoardLeft | (-5,-80,80) | (5,-40,120) | flap_l |
| BoardRight | (-5,40,80) | (5,80,120) | flap_r |

Ba hộp không nối đỉnh với nhau. Dựng mỗi hộp với tám đỉnh góc và sáu mặt quad, rồi triangulate có kiểm soát trước bind; không thêm bevel/subdivision trong baseline. Tổng nguồn trước các tách do shading/import là 24 đỉnh và 36 tam giác. Số render vertex sau nhập có thể lớn hơn do normal/UV/material splitting; không tự kết luận sai topology chỉ vì bộ đếm render khác 24.

Dùng một vật liệu màu gỗ trung tính. Để nhận trái/phải mà không tăng geometry, gán màu chẩn đoán ở DCC trong lượt audit hoặc chụp nhãn/overlay bên ngoài; bản xuất baseline vẫn một slot. Mặt trước được xác định bằng normal +X và một ảnh có trục, không chỉ bằng camera “đang nhìn thuận”.

### 3.3. Hierarchy chuẩn

```text
museum_root
├── flap_l
└── flap_r

Root thiết kế:     head=(0,0,0),      tail=(0,0,30)
Cánh trái:         head=(0,-40,100),  tail=(0,-40,130)
Cánh phải:         head=(0,40,100),   tail=(0,40,130)
Đơn vị của bảng: cm; cả hai cánh parent trực tiếp museum_root.
```

Trong Blender, các tail hướng +Z của thiết kế; bone local Y dọc chiều dài bone. Hai cánh dùng Keep Offset, không Connected, không dịch head về tail của root. Ghi bone roll và local axis overlay trong hồ sơ. Không suy từ hình bone của Unreal rằng roll đã sai: cách vẽ bone giữa phần mềm khác nhau; so hierarchy và biến đổi có ý nghĩa thay vì chỉ so hình kim tự tháp.

Chỉ ba bone trên được phép trong reference hierarchy của fixture. Nếu importer thêm root phụ mang tên object Armature hoặc exporter thêm leaf bones, đánh sai khác, ghi nguyên cây thật và sửa profile/nguồn trong lượt riêng. Không xóa bone hậu nhập chỉ để con số bằng ba rồi nhận là pipeline đạt.

### 3.4. Vì sao chọn thiết kế này?

| Quyết định | Lý do | Đánh đổi cần hiểu |
|---|---|---|
| Ba đảo cứng | Cô lập trọng số sai, dễ xem phần nào bị kéo | Không đại diện skin mềm của vải hay người |
| Ba bone, root tại gốc | Kiểm được toàn bộ parent, dễ thấy root phụ | Không chứa control rig sản xuất |
| Hai tệp nhập | Phân biệt lỗi mesh với lỗi clip | Phải giữ skeleton/setting đồng nhất |
| Một clip 2 giây | Có mốc thời gian và đầu–cuối trùng | Chưa kiểm blend/retarget/chuyển trạng thái |
| Không physics | Không để solver giải thích biến dạng | Không kết luận ragdoll/collision |
| Một component phát | Giữ một nguồn animation | Không thay cho tích hợp Animation Blueprint thật |
| Reimport một biến | Quy trách nhiệm sai khác tới đúng lớp | Cần lưu baseline đủ để quay lại |

### 3.5. Manifest trước khi thao tác

Tạo phiếu MFB-R01 trong tài liệu bàn giao, không phải bool tự chứng nhận:

```text
SourceRevision=MFB-R01
DCCVersion / ExporterVersion / FBXFormat
SourceMeshName / ArmatureObjectName / ActionName
DesignUnits=cm; DCCUnits=...; SourceFPS=30
Bones=[museum_root, flap_l, flap_r]; Parents=[None, museum_root, museum_root]
MeshFile / ClipFile / FileHash hoặc định danh bản xuất
ExportMeshProfile / ExportClipProfile / ImportMeshProfile / ImportClipProfile
UEVersion / ImporterRoute / SourceFrameRange / RequestedSampleRate
ActualMeshPath / ActualSkeletonPath / ActualSequencePath
ReferenceAudit / WeightAudit / ClipAudit / RuntimeEvidence
Unknowns / Warnings / PersonOrProcessThatPerformedCheck
```

### 3.6. Cổng bàn giao của sản phẩm đầu-cuối

Người nhận cần tái lập được đường đi từ nguồn tới báo cáo, không chỉ mở được một asset có tên gần giống. Điền các trường trống của manifest bằng giá trị thật khi thực hiện; dấu chấm trong trường đơn vị chỉ là vị trí chờ nhập dữ kiện, không phải giá trị mặc định. Chưa thao tác thì giữ trạng thái NOT RUN thay vì điền kết quả dự kiến vào cột quan sát.

| Cổng | Đầu vào cần đối chiếu | Đầu ra bàn giao và điều kiện được đi tiếp | Khi thiếu hoặc lệch |
|---|---|---|---|
| G1: nguồn và bind | Revision nguồn, ba đảo, ba bone, bảng nhóm đỉnh | Phiếu kích thước/rest và bảng đủ 24 đỉnh; mỗi đảo chỉ có bone được chỉ định với weight 1 | Dừng tại DCC; không dùng ảnh rest đẹp để bỏ qua bảng weight |
| G2: cặp tệp xuất | Cùng nguồn, hai profile và action đã chốt | Định danh riêng mesh FBX và clip FBX, kèm range/FPS; hierarchy, rest và unit không đổi giữa hai tệp | Sửa một profile hoặc lựa chọn nguồn rồi xuất lại lượt có revision; không ghép ngẫu nhiên hai bản |
| G3: mesh tham chiếu | Tệp mesh và cấu hình import thực tế | Đường dẫn SK/SKEL, cây bone và kích thước ở transform không bù khớp manifest | Chưa nhập clip để “thử xem có hết”; giữ warning và kiểm lớp xuất–nhập |
| G4: clip và biến dạng | Tệp clip, Skeleton đã qua G3, mesh preview đúng | Length/rate/range, root đứng yên, năm mốc và hai pose cô lập có kết quả riêng | Tách lỗi timing, liên kết và skin; lớp nào chưa quan sát thì ghi INCONCLUSIVE hoặc NOT RUN phù hợp |
| G5: lượt phát giới hạn | Cặp asset đã audit và một component đúng owner | RunSerial nối được tới asset paths, ACCEPT, Rows, một SUMMARY và bằng chứng hình của đúng lượt nếu đã thu | Log state không thay cho quan sát biến dạng; thiếu hình không được nâng thành skin PASS |
| G6: reimport và phục hồi | Bản R01 xác định, R02 chỉ đổi biên độ, phiếu trước–sau | Đối chiếu thay đổi dự kiến với time/root/rest/schema/weights phải giữ; có tệp phục hồi và lần kiểm lại riêng | Bất kỳ bất biến nào đổi thì chưa nhận R02 tổng thể; không phục hồi bằng đổi tên asset |

**Ngoại lệ cần xử lý tường minh:** mesh, hierarchy và các ảnh cánh của R02 đều đúng nhưng sequence dài 1 giây. G3 có thể giữ kết quả đã xác minh cho đúng revision không đổi; G4 của R02 vẫn FAIL về thời gian, nên chưa cho sản phẩm R02 qua cổng bàn giao cuối. Lưu bản lỗi và phiếu timing, sửa range/FPS hoặc cấu hình resample có bằng chứng, rồi làm lại các kiểm phụ thuộc clip ở world mới. Không chạy chậm component để che length sai vì như vậy đã đổi thêm một biến ngoài phép thử reimport.

Một báo cáo hoàn chỉnh có cả **Expected**, **Observed**, trạng thái và nguồn bằng chứng cho từng cổng. Expected lấy từ hợp đồng của bài; Observed chỉ chứa điều người thực hiện đã đọc hoặc nhìn thấy. Bảng này là kế hoạch bàn giao, không phải sáu kết quả đã được chạy.

## 4. DCC: dựng mesh, bind và kiểm từng nhóm đỉnh

### 4.1. Thứ tự dựng để không mất nguồn gốc

1. Tạo scene mới, chốt FPS=30 và miền frame 1..61.
2. Dựng ba hộp theo bảng; dùng tên object/đảo rõ ràng.
3. Kiểm kích thước trong đơn vị nguồn, hướng mặt, vị trí so với gốc.
4. Chốt geometry trước: triangulate, normal hướng ngoài, không mặt trùng.
5. Apply rotation/scale của **mesh object trước bind**, sau khi đã kiểm thứ muốn bake; đưa scale về (1,1,1).
6. Tạo armature ở origin, object transform identity; dựng ba bone đúng bảng.
7. Kiểm rest hierarchy/head/tail/roll rồi mới bind.
8. Gộp ba đảo vào một mesh object, không Merge by Distance giữa chúng.
9. Bind mesh vào armature bằng nhóm rỗng, gán trọng số tường minh.
10. Tạo action và kiểm độc lập từng cánh trước khi xuất.

Apply Transform không phải nút chữa mọi pipeline. Áp transform sau khi đã keyframe/skin có thể thay quan hệ cần bảo toàn; nếu chưa hiểu hậu quả, quay về nguồn trước bind, không thử liên tục trên bản duy nhất.

### 4.2. Gán nhóm rỗng thay cho Automatic Weights

Trong Blender, chọn mesh rồi chọn armature cuối cùng, dùng Armature Deform với Empty Groups. Theo [Armature Deform Parent, Blender 4.5](https://docs.blender.org/UATEST/manual/en/4.5/animation/armatures/skinning/parenting.html), cách này tạo nhóm nhưng chưa gán đỉnh; người dựng phải đặt ảnh hưởng có chủ đích.

Với fixture:

- Chọn toàn bộ đỉnh BoardBody, xóa ảnh hưởng nhóm khác, gán museum_root=1.
- Chọn BoardLeft, xóa ảnh hưởng khác, gán flap_l=1.
- Chọn BoardRight, xóa ảnh hưởng khác, gán flap_r=1.
- Đảm bảo mỗi đỉnh có đúng một nhóm bone với trọng số 1.
- Armature Modifier chỉ tới đúng armature, dùng Vertex Groups; Bone Envelopes tắt.
- Không thêm modifier biến dạng thứ hai hoặc driver ẩn.

Đây là một audit đủ tập cho 24 đỉnh nguồn. Có thể kiểm từng đảo bằng Select Linked và từng nhóm, nhưng phải lưu trạng thái đã bỏ chọn trước khi chọn nhóm kế. Ảnh có tám đỉnh sáng không chứng minh chỉ tám đỉnh đó có trọng số nếu các đỉnh khuất chưa được xem.

| Nhóm | Tập được gán | Tập tuyệt đối không được gán |
|---|---|---|
| museum_root | tám đỉnh thân | mọi đỉnh hai cánh |
| flap_l | tám đỉnh cánh trái | thân và cánh phải |
| flap_r | tám đỉnh cánh phải | thân và cánh trái |

### 4.3. Kiểm rest và pose độc lập

Trước khi tạo clip chính, tạm pose flap_l quanh local Y khoảng +10 độ, không key. Chỉ cánh trái phải đổi. Khôi phục toàn bộ pose, rồi làm tương tự flap_r. Cuối cùng pose root tạm xoay nhỏ để kiểm cả ba đảo cùng đi theo hierarchy, sau đó **clear pose và không giữ key thử**.

Phép thử root giúp tìm đỉnh bỏ weight hoặc sai modifier; nó không có trong clip bàn giao. Nếu cánh trái không đi trong thử cô lập nhưng đi trong clip, có thể bone khác đang kéo hộ. Không lấy kết quả tổng hợp che quan hệ sai.

Dữ kiện để tự đối chiếu:

- Khoảng cách giữa hai đỉnh của cùng hộp phải giữ nguyên khi cánh quay cứng.
- Hai mặt của cánh không được xé hoặc kéo thành nêm.
- Thân không đổi khi chỉ flap_l hoặc flap_r đổi.
- Chuyển root phải mang cả ba đảo; không có đỉnh nằm lại ở origin.
- Sau Clear Pose, hình trở về đúng bảng min/max, không cần move object.

Tại góc 10 độ, một điểm cách trục 35 cm có độ dịch theo phương vuông góc xấp xỉ 35×sin(10°)=6.08 cm. Đây là phép tính hình học minh họa, không phải số đọc từ skin engine; hướng dấu phụ thuộc local frame đã ghi. Không dùng nó để áp một Euler world chưa được xác định.

### 4.4. Vì sao không chọn Automatic Weights cho bài này?

Với tấm cứng cách rời, Automatic Weights có thể tạo ảnh hưởng từ nhiều bone gần nhau. Khi thân và cánh đứng gần, ảnh reference vẫn đẹp nhưng giữa clip có thể bẹt hoặc kéo. Đổi sang weight tường minh làm oracle rõ hơn.

## 5. Clip: thời gian, track và pose có thể đối chiếu

### 5.1. Một action duy nhất

Tạo action ACT_BoardGentle_R01, 30 frame/giây, frame 1..61. Thời gian tương đối lấy frame 1 làm t=0:

| Frame nguồn | t (giây) | flap_l local Y | flap_r local Y | Root |
|---|---:|---:|---:|---|
| 1 | 0.0 | 0° | 0° | không đổi |
| 16 | 0.5 | +10° | -10° | không đổi |
| 31 | 1.0 | 0° | 0° | không đổi |
| 46 | 1.5 | -10° | +10° | không đổi |
| 61 | 2.0 | 0° | 0° | không đổi |

Hai cánh dùng Euler mode cố định trong nguồn, chỉ key rotation; location bằng rest và scale bằng một trong toàn clip. Root có key location/rotation/scale hằng tại đầu/cuối để dữ liệu nguồn thể hiện chủ ý, nhưng việc compression bỏ track hằng sau import không tự là lỗi.

Chọn Linear interpolation cho các key trong action fixture. Cách này có đổi vận tốc ở mốc, nhưng không có overshoot khó kiểm. Không gọi đó là chuyển động tự nhiên hay sản phẩm mỹ thuật cuối. Chuyển động chỉ dùng để phân biệt dữ liệu vào đúng hệ.

Đặt extrapolation Constant, không Cycles modifier, không NLA strip đang đồng thời tác động, không action thứ hai tự được xuất. Nếu dùng Blender Action Slots của phiên bản mới, xác nhận đúng action/slot đang gán cho armature; tên action có tồn tại chưa chứng minh nó đang điều khiển rig.

### 5.2. Hai giây không có nghĩa 60 ảnh lấy mẫu

Khoảng 61−1=60 frame intervals ở 30 fps là 2 giây. Số key hoặc sampled frames tùy quy tắc lấy mẫu/endpoint/import compression; phải đọc trường thực tế và giải thích. Không ghi “60 frame nên 2 giây” rồi bỏ qua frame đầu/cuối có được tính hay không.

Ở Unreal, cần kiểm:

- Animation Sequence đúng Skeleton dự kiến.
- Play Length khoảng 2.0 giây theo nguồn đã chốt.
- Target/Sample Frame Rate hiệu lực, số sampled keys/frames.
- Rate Scale của asset=1 và rate runtime=1 trong baseline.
- Không clip rỗng, không chỉ có rest pose, không root trôi.
- Các mốc 0, 0.5, 1, 1.5, 2 giây có hình và chiều chuyển động đúng.

[Animation Sequence Editor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-sequence-editor-in-unreal-engine?application_version=5.6) mô tả các trường rate, sampled frames và dữ liệu track. Bảng mốc của bài là yêu cầu riêng; không phải số mặc định của engine.

### 5.3. Gói bằng chứng DCC trước xuất

Chụp reference ở orthographic trước và cạnh, có trục/đơn vị. Chụp hierarchy, bảng nhóm đỉnh, và năm mốc của action. Với từng ảnh ghi SourceRevision, ActionName, frame, pose/rest mode.

## 6. Xuất FBX: giữ riêng mesh và animation

### 6.1. Profile ứng viên cho mesh

Tệp MFB_Mesh_R01.fbx chứa đúng mesh đã skin và armature. Trước xuất:

1. Clear pose, armature ở rest pose; action vẫn lưu nhưng Bake Animation tắt cho tệp này.
2. Chỉ chọn mesh và armature, không camera, light, helper hoặc nguồn ẩn.
3. Mesh/armature object transform identity; không scale âm.
4. Export Selected Objects với kiểu Mesh và Armature.
5. Không thêm leaf bones; không tùy tiện xuất chỉ một bone con.
6. Không xuất morph, LOD hoặc custom properties không cần thiết.
7. Ghi axis mapping, scale/global scale, apply unit/apply transforms và bone axis thực của exporter.
8. Lưu export log, file path/revision và định danh nội dung tệp.

Blender có các tùy chọn ảnh hưởng armature và bake trong [FBX exporter](https://docs.blender.org/UATEST/manual/en/4.5/addons/import_export/scene_fbx.html). Với nguồn Blender meter, có thể bắt đầu qualification bằng Scale=1, Apply Unit bật, Forward=-Y, Up=Z, Primary Bone Axis=Y, Secondary=X, Add Leaf Bones tắt. Đây chỉ là P0 để kiểm trên phiên bản cụ thể. Không suy từ nhãn trục rằng imported +X/front chắc chắn đúng.

### 6.2. Profile clip riêng

Tệp MFB_Gentle_R01.fbx có armature và action đã chốt. Có thể chọn cả mesh+armature để giữ selection rõ, nhưng lúc nhập clip sẽ tắt Import Mesh; không để importer tạo Skeletal Mesh bản thứ hai ngoài ý muốn.

- Restore đúng action/slot, miền 1..61, FPS=30.
- Bake Animation bật, bước sample 1 frame cho profile fixture.
- Chỉ action hiện tại: All Actions và NLA Strips tắt khi exporter có những lựa chọn ấy.
- Force Start/End keying theo profile đã lưu; không tự trim khoảng.
- Simplify=0 cho lượt qualification để không thêm biến từ giản lược đường cong.
- Các tùy chọn unit/axis/bone hierarchy giống mesh profile đã đạt.
- Đảm bảo cả ba bone trong selection export; root không bị bỏ vì “không thấy chuyển động”.

[FBX Animation Pipeline, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-animation-pipeline-in-unreal-engine?application_version=5.6) nêu khả năng nhập animation riêng vào Skeleton đã có. Bài chọn một clip/tệp để đường nguồn–asset rõ, không thử đóng gói nhiều action trong cùng FBX.

### 6.3. Bốn bất biến giữa hai tệp

```text
Cùng SourceRevision và rest hierarchy.
Cùng tên bone, quan hệ parent và gốc thiết kế.
Cùng profile chuyển đơn vị/trục đã qualification.
Khác duy nhất nội dung animation và mục đích import.
```

Nếu mesh dùng root R01 còn clip xuất sau khi dời head/roll của R02, việc tên bone trùng không đủ. Đó là một bộ nguồn không đồng nhất. Không bật Update Skeleton Reference Pose trong lúc nhập clip để “cho khớp”.

## 7. Import: mesh trước, animation sau

### 7.1. Lượt mesh ở thư mục thử sạch

Tạo thư mục /Game/Museum/FoldingBoard/R01 trong dự án thực hành. Bài không yêu cầu mở hoặc sửa tài nguyên dự án khác. Ghi danh sách asset trước nhập; sau nhập đối chiếu tập được tạo thêm.

Trong FBX Import Options theo route đã chốt:

| Mục | Giá trị fixture / điều cần ghi |
|---|---|
| Skeletal Mesh | bật, nhập dữ liệu skin |
| Import Mesh | bật |
| Skeleton | None để tạo Skeleton mới cho lượt đầu |
| Import Animations | tắt |
| Import Morph Targets / LOD | tắt trong baseline |
| Update Skeleton Reference Pose | tắt |
| Use T0As Ref Pose | tắt |
| Create Physics Asset | tắt; không gán một Physics Asset khác |
| Import translation/rotation | không dùng để che lỗi nguồn; zero của profile đích |
| Import Uniform Scale | 1 của profile qualification |
| Material/texture auto import | tắt, gán vật liệu chẩn đoán thủ công có tên |
| Normal handling | ghi lựa chọn; fixture dùng normal nguồn đã audit |

Đọc warning/error đầy đủ trước khi bấm tiếp. Nếu tool yêu cầu merge hoặc hỏi thay skeleton không thuộc lượt này, hủy và kiểm selection/destination, không chọn Yes cho nhanh.

Theo [FBX Import Options Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6), để Skeleton trống tạo Skeleton mới, còn các ô reference pose có khả năng thay mốc. Vì thế baseline tắt chúng; không dùng như nút sửa biến dạng.

### 7.2. Cổng reference trước clip

Mở Skeletal Mesh Editor, chuyển đúng reference pose và tắt mọi preview animation. Kiểm:

1. Mesh có ba đảo đúng hình, không nằm ở kích thước mini hoặc khổng lồ.
2. Root tại gốc hợp đồng; chiều dày 10, ngang 160, mesh có Z từ 30 tới 130 cm.
3. Hiển thị tên bone và hierarchy đủ ba, không bone phụ.
4. Parent của hai flap là museum_root, không parent nối tiếp lẫn nhau.
5. Skeletal Mesh tham chiếu Skeleton mới đúng asset path.
6. Chưa có Physics Asset/cloth/post-process ngoài baseline.
7. Transform component/Actor preview không được dùng làm bù.

Một số viewport tự đặt camera theo bounds. Vì vậy mô hình cao 130 hoặc 13000 đều có thể lấp gần hết cửa sổ. Dùng trường/measure và thước có đơn vị, không xem độ lớn ảnh làm chứng nhận scale.

### 7.3. Lượt clip vào Skeleton đã xác nhận

Chỉ sau khi cổng trên đạt mới nhập MFB_Gentle_R01.fbx:

- Import Mesh tắt; Import Animations bật.
- Chọn chính xác SKEL_Board vừa xác nhận bằng asset picker.
- Không tạo Skeleton mới để né warning hierarchy của cùng bộ nguồn.
- Khoảng import theo frame xuất 1..61 của profile; không lấy nhầm action range khác.
- Ghi sample rate hiệu lực; nếu resample yêu cầu 30, kiểm lại output, không chỉ checkbox.
- Không cập nhật reference pose; không dùng T0 thay mốc.
- Giữ cùng unit/axis mapping với lượt mesh.
- Đọc mọi warning và tập asset thực được tạo.

### 7.4. Liên kết có chủ đích

[Skeletons, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletons-in-unreal-engine?application_version=5.6) mô tả vai trò tên/quan hệ bone trong chia sẻ Skeleton. Bài áp hợp đồng chặt hơn cho fixture: cùng ba bone, cùng parent/rest source và cùng Skeleton Asset. Tên SKEL_Board_2 gần giống không được chấp nhận thay SKEL_Board.

Trong Animation Sequence Editor, chọn preview mesh chính xác SK_Board. Ghi ba link thực: mesh→Skeleton, sequence→Skeleton, preview→mesh. Có thể sequence đúng nhưng preview đang hiển thị một mesh thử khác; ảnh đó không nghiệm thu fixture này.

## 8. Kiểm skin và clip ở đúng tư thế

### 8.1. Ma trận kiểm mesh không phát

Ở reference pose, kiểm đường biên mỗi đảo từ trước/cạnh và mặt sau. Giữ camera, grid và vật liệu chẩn đoán. Các hộp không được tự nối nhau; mép cánh không cần áp vào thân vì thiết kế có khe.

Trong DCC, nhóm trọng số đã kiểm toàn bộ 24 đỉnh. Sau import, dùng hiển thị bone/weight nếu phiên bản cung cấp để tìm lỗi, nhưng không coi một overlay màu là bảng trọng số đầy đủ nếu chưa biết công cụ đang hiển thị bone nào. Kiểm biến dạng dưới đây là cổng bắt buộc bổ sung, không phải phép suy ngược chính xác mọi số weight.

### 8.2. Cô lập biến dạng mà không sửa Skeleton đích

Trước xuất chính, các pose thử trái/phải đã được kiểm trong DCC. Đối với Unreal, clip chính có hai cánh đổi cùng lúc, nên cần xem từng phần bằng cách đặt camera gần và bật bone overlay; có thể tạo **hai clip chẩn đoán riêng từ nguồn** trong lượt phụ: chỉ trái, chỉ phải. Chúng không thay AS_BoardGentle và phải dùng cùng reference source.

Không dùng thao tác chỉnh bone tạm trong Skeleton Editor rồi lưu làm reference mới. Nếu tạo clip chẩn đoán, ghi file/action riêng, không chép đè nguồn clip chính hoặc nhập nhầm vào asset chính. Mục tiêu là phân biệt skin, không thay hierarchy.

Cổng kiểm cánh trái:

- Bone flap_l có pose thay đổi, flap_r/root giữ theo clip cô lập.
- Toàn cánh trái quay cứng, không có góc nằm lại.
- Thân và cánh phải không bị kéo.
- Sau trở về zero, hình khớp reference trong dung sai kiểm hình đã chốt.

Một kết quả không đổi có thể do clip cô lập bị xuất rỗng. Kiểm track/pose bone trước khi quy lỗi skin. Ngược lại, bone xoay mà bề mặt không đi mới khoanh vùng tiếp modifier/weights/preview association.

### 8.3. Năm mốc clip chính

Tạm dừng và scrub trong Sequence Editor ở 0, 0.5, 1, 1.5, 2 giây. Dùng cùng preview mesh và camera. Ghi thời gian hiển thị thật, không chỉ vị trí chuột.

| Mốc | Oracle nguồn | Cần ghi khi kiểm |
|---|---|---|
| 0 | ba đảo ở reference | asset/preview và t thực |
| 0.5 | hai cánh lệch đối nhau theo bảng | dấu hướng từ source, thân đứng |
| 1 | về zero | không còn biến dạng lưu từ mốc trước |
| 1.5 | đảo hướng của mốc 0.5 | trái/phải không hoán nhầm |
| 2 | về reference | độ dài clip, không mẫu bị cắt cuối |

Đừng chỉ nhìn mốc đầu/cuối. Một cánh gắn một nửa vào root có thể đúng ở hai mốc zero nhưng sai ở cực đại. Cũng đừng chỉ nhìn silhouette; một số đỉnh mặt sau có thể xé dù mặt trước còn giống.

### 8.4. Ngôn ngữ của kết quả

- **PASS:** đã thực hiện ca có đủ đầu vào và bằng chứng khớp tiêu chí.
- **FAIL:** có quan sát trái tiêu chí; giữ lỗi cụ thể.
- **INCONCLUSIVE:** đã thu dữ liệu nhưng chưa phân biệt được nguyên nhân hoặc loại kết luận.
- **NOT RUN:** chưa thực hiện.
- **NOT AVAILABLE:** trường không được công cụ/phiên bản cung cấp; không thay bằng zero.

## 9. Blueprint phát kiểm: một component, một lượt

Phần này xác nhận tài nguyên được gán và phát trong level theo cấu hình đã audit. Nó **không** tự đo từng vertex, không chứng nhận skin toàn tập hoặc đọc hiểu mỹ thuật. Blueprint giúp phát hiện nguồn phát chồng, hierarchy không như dự kiến và report dùng dữ liệu cũ.

### 9.1. Thành phần có thể dựng lại

Tạo level L_BoardImportAudit, sàn tĩnh, camera cố định nhìn mặt trước với cả bảng trong ảnh. Chỉ có một instance BP_FoldingBoardAudit tại transform identity; không có PlayerController tùy chỉnh. Trong Actor:

- SceneRoot: identity.
- Board: SkeletalMeshComponent con, relative transform identity, gán SK_Board.
- Board No Collision, Simulate Physics=false, không Physics Asset/cloth.
- Animation Mode=Use Animation Asset; không Anim Class hay post-process.
- Tài nguyên animation mặc định để trống, không tự phát ở Details.
- TextLabel tùy chọn là TextRender hiển thị Stage/RunSerial, không có input.
- Enable Input chỉ ở BeginPlay với PlayerController 0 của level một người dùng; EndPlay phải Disable Input của chính Actor.

Không thêm một SkeletalMeshActor thứ hai để làm “bản so” trong cùng phiên đọc. Đối chứng được tạo ở world mới hoặc level tách, có metadata riêng. Nếu không kiểm được đúng một instance, từ chối mở quyền chạy.

Các node animation dùng dưới đây được liệt kê trong [USkeletalMeshComponent API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USkeletalMeshComponent?application_version=5.5). Chúng điều khiển trạng thái phát tạm thời; đặt trong runtime graph, không dựa vào Construction Script để lưu playback.

### 9.2. Biến, struct và trạng thái

```text
E_AuditStage = Boot, Ready, Running, Finished, Fault, Closed

ExpectedMesh: SkeletalMesh       = SK_Board
ExpectedClip: AnimSequence       = AS_BoardGentle
ExpectedBones: Name[]            = [museum_root, flap_l, flap_r]
ExpectedParents: Name[]          = [None, museum_root, museum_root]
bAssetPairAudited: bool          = false cho tới khi có phiếu Editor
AssetEvidenceId: String          = định danh bộ audit thực
RunSerial: int                  = 0
bUsed: bool                     = false
bTerminalWritten: bool          = false
Rows: ST_PlayRow[]               = []
LastSampleTime: float
StartGameTime: float
RequestedRate: float            = 1.0
MaxDuration: float              = 3.0
MaxGap: float                   = 0.10
SampleInterval: float           = 0.05
MaxRows: int                    = 120
NextSampleElapsed: float

ST_PlayRow:
  RunSerial, Seq, GameElapsed, ActualPosition, bPlaying
  ComponentLocation, ComponentRotation, ComponentScale
  BoneSchemaMatches, MeshStillExpected, ModeStillSingleNode

ST_PlayReport:
  RunSerial, AssetEvidenceId, ActualMeshPath, ClipPath
  SchemaRows, PlayRows, Outcome, Reason
  LastObservedPosition, bObservedPlaying, bObservedStopped
  VisualEvidenceReference, RuntimeStatus, Unknowns
```

ActualMeshPath/ClipPath có thể là String hiển thị từ reference đã đối chiếu; không để người dùng nhập một path đẹp rồi coi nó là reference thực. Bảng evidence trước chạy ghi Skeleton associations; bool bAssetPairAudited chỉ là cổng tài liệu, không tự kiểm association hay thay thế phiếu.

Không chứa Actor reference trong report bàn giao. Trong Actor có reference Board là component mình sở hữu; không cache bone index rồi dùng sau khi ai đó thay mesh. Baseline không cho thay mesh/clip trong phiên.

### 9.3. ValidateSchema: tên tồn tại trước khi đọc parent

Gọi trên chính Board hiện tại. Kiểm Get Skeletal Mesh Asset bằng ExpectedMesh, không chỉ tên. Kiểm ba bone theo hai chiều:

1. Đọc Get Num Bones, phải bằng ba cho fixture.
2. Với từng ExpectedBone, gọi Get Bone Index; phải khác -1.
3. Chỉ sau khi bone tồn tại mới gọi Get Parent Bone.
4. So parent với ExpectedParents, giữ hàng BoneName/Index/Parent.
5. Duyệt index thực 0..NumBones-1 bằng Get Bone Name để bảo đảm tập không thừa.
6. Kiểm duplicate/None; tạo candidate schema rồi mới công bố schema valid.

[USkinnedMeshComponent, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USkinnedMeshComponent?application_version=5.5) cung cấp nhóm getter hierarchy. [GetParentBone](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USkinnedMeshComponent/GetParentBone?application_version=5.5) có thể trả None cho root **hoặc tên không tồn tại**. Bởi vậy kiểm parent=None một mình không chứng minh root hợp lệ.

Nếu actual tree có bốn bone do root phụ, report SCHEMA_MISMATCH với cây thực, không bỏ bone đầu rồi ký ba bone còn lại. Nếu local frame/weight sai nhưng schema đúng, cổng schema chỉ PASS phần tên/quan hệ; report không nâng thành ImportPASS.

### 9.4. Boot và nhận lệnh

BeginPlay đặt Stage=Boot, mọi flags false, Rows rỗng, Tick tắt. Kiểm đúng một Actor của class trong level, Board/ExpectedMesh/ExpectedClip valid, component transform identity trong dung sai đã chốt (location 0.01 cm, scale 0.0001), animation mode đúng và schema đạt. Kiểm bAssetPairAudited cùng EvidenceId không rỗng. Nếu không đạt, Stage=Fault, Reason có tên, chưa có RunSerial.

Sau đó Enable Input cho Actor, Stage=Ready. Phím P chỉ gọi RequestPlay, phím X gọi CloseAudit. Không dùng phím để sửa transform hoặc chọn clip khác giữa lượt.

RequestPlay:

1. Nếu Closed trả CLOSED; nếu Running trả BUSY; còn lại bUsed trả SINGLE_USE_SESSION.
2. Kiểm Ready, đúng Board/mesh/clip/mode/schema hiện tại và phiếu còn cùng revision.
3. Guard tham số: MaxDuration=3, MaxGap=0.10, SampleInterval=0.05, MaxRows=120, rate=1 trong fixture; ca âm tham số dùng world riêng.
4. Chỉ sau mọi guard mới tăng RunSerial, đặt bUsed=true, bTerminalWritten=false, Rows rỗng.
5. Chụp StartGameTime=Get Game Time in Seconds, LastSampleTime=StartGameTime, NextSampleElapsed=0.
6. Đặt Stage=Running trước khi phát.
7. Gọi Play Animation trên Board với ExpectedClip, Looping=false; Set Play Rate=1.
8. Bật Actor Tick; không gọi Play Animation lại trong Tick.

Node phát không trả bằng chứng ảnh đã đổi. Giữ Report.RuntimeStatus=NOT CONFIRMED cho tới khi có quan sát theo ca; log ACCEPT chỉ nói nhận yêu cầu. Khi đọc clip trong Editor chưa đủ, không bật audit flag để graph chạy cho đẹp.

### 9.5. Tick hữu hạn: đọc state, không tự nhận pose

Event Tick chỉ làm việc khi Running và serial hiện tại hợp lệ:

- Now phải hữu hạn và không lùi. Gap=Now−LastSampleTime; sau sample đầu nếu Gap>MaxGap thì FinishAudit(Invalid, SAMPLE_GAP).
- Kiểm identity Board/ExpectedMesh/mode và component transform không drift; sai thì FinishAudit(Invalid, SOURCE_CHANGED).
- Elapsed=Now−StartGameTime. Nếu chưa tới NextSampleElapsed và Elapsed<MaxDuration thì return.
- Không bù các sample đã lỡ bằng nhiều row giống nhau trong một frame.
- Đọc Get Position và Is Playing một lần vào biến local, kèm Now và transform cùng sample.
- Kiểm Position hữu hạn, không âm; raw sample ngoài miền dự kiến vẫn được lưu có nhãn trước kết luận.
- Nếu Rows đã đủ MaxRows thì FinishAudit(Invalid, BUFFER_FULL), không lặng cắt đầu/cuối.
- Append đúng một ST_PlayRow; tăng Seq, NextSampleElapsed=Elapsed+SampleInterval, LastSampleTime=Now.

Với root không dịch, component transform phải giữ identity; nó không chứng minh bone/root trong clip không chuyển. Sự khác biệt này nằm trong report. Get Position phản ánh trạng thái phát của Single Node, không phải phép đo độc lập thời điểm pose được render.

Đến Elapsed≥3.0, gọi FinishAudit(ObservationWindowEnded, WINDOW_COMPLETE). Trước đó có thể ghi bObservedPlaying khi từng thấy true, bObservedStopped khi sau một sample playing đã quan sát false. Không dựa vào bool ngừng một mình để ký playback: nó cũng có thể chưa bao giờ chạy.

Không kiểm “chính xác đủ 60 row”. Nhịp frame thực quyết định số sample; chỉ yêu cầu budget/gap/ordering hợp lệ. Với game tạm dừng, GameTime không tăng; fixture ghi rõ không kiểm pause. Không dùng deadline game-time này làm watchdog hệ điều hành.

### 9.6. Kết thúc và Close

FinishAudit chỉ nhận khi Running, bTerminalWritten=false. Đầu tiên đặt bTerminalWritten=true và tắt Tick, sau đó Stop trên Board của mình, ghi report và chuyển Finished hoặc Fault. Giữ LastObservedPosition trước Stop để thao tác cleanup không ghi đè bằng số mới.

Outcome WINDOW_COMPLETE nghĩa quan sát hết cửa sổ, không phải skin/animation mỹ thuật đạt. Có thể cùng report ghi bObservedPlaying=false, visual chưa đủ hoặc schema đã đúng. Cột nghiệm thu riêng sẽ xét chúng.

CloseAudit được phép từ Ready, Running, Finished hoặc Fault. Nếu Running, đóng terminal CANCELLED_BY_USER đúng một lần. Sau đó Stage=Closed, tắt Tick, Stop Board nếu valid, Disable Input, clear reference tạm/label do Actor sở hữu. Giữ report giá trị cuối để người dựng sao chép; không xóa bằng chứng của ca lỗi.

EndPlay làm cleanup idempotent tương tự, không gọi Enable Input hoặc tự spawn Actor thay thế. Nó không phát thêm SUMMARY nếu đã terminal. Nếu chưa có report runtime, không tự tạo kết quả PASS khi kết thúc world.

Không cần timer latent trong artifact. Một nguồn Tick hữu hạn dễ kiểm hơn việc vừa timer vừa Tick cùng append. Nếu mở rộng sang nhiều component, phải thiết kế serial/owner mới; không bỏ guard để dùng lại session một lần.

### 9.7. Nối runtime với kiểm asset

Sau Play, hồ sơ cần ba nhóm:

- **Schema:** mesh đúng reference, ba bone/parent đúng ở các lần kiểm.
- **Playback state:** đã nhận một yêu cầu, thời gian/playing/identity và terminal có bằng chứng.
- **Deformation visual:** ảnh/quan sát cùng RunSerial cho thấy thân và hai cánh đúng clip.

## 10. Reimport: thay đúng một điều, không phá baseline

### 10.1. Hai bài thử khác mục tiêu

**A — reimport cùng nội dung:** xuất lại R01 bằng cùng tool/profile vào tệp mới có định danh, nhập độc lập ở thư mục Qualification_B. Dùng Skeleton mới của lượt B khi kiểm đường tạo mới; sau đó kiểm clip B vào Skeleton B. So geometry/hierarchy/rest/clip với A. Không so object pointer A với B rồi kết luận asset khác là lỗi.

**B — sửa clip có kiểm soát:** tạo R02_ClipOnly từ source đã khóa rest/weights/mesh. Chỉ giảm biên độ cánh từ 10° xuống 8° ở frame16/46; root/scale/time không đổi. Reimport riêng Animation Sequence từ file R02 đã ghi; không reimport Skeletal Mesh để thực hiện thay đổi clip.

### 10.2. Trước và sau mỗi lần

Trước thao tác, lưu manifest/ảnh, cảnh báo asset có thể đang mở preview, source path importer đang nhớ, và tài nguyên nào cùng dùng Skeleton. Không sửa reference pose của Skeleton dùng chung nếu chỉ muốn thay một clip.

Sau reimport:

1. Kiểm source path/revision thực của asset.
2. Kiểm link Skeleton/preview mesh không tự đổi.
3. Kiểm reference pose và schema không bị cập nhật ngoài ý muốn.
4. Kiểm length/rate và năm mốc; biên độ là thay đổi có chủ đích.
5. Chạy lại ca runtime bằng world mới, audit flag/evidence đúng R02.
6. So report theo nhãn môi trường; không append vào một RunSerial cũ.
7. Khôi phục file R01 và reimport lại nếu cần baseline; kiểm lại, không chỉ đổi tên asset.

### 10.3. Điều không làm trong bài

Không merge một skeleton khác để né error, không xóa bone hậu nhập, không dùng retargeter, không bake pose vào mesh để giữ silhouette, không scale Actor. Những việc đó có thể tạo một sản phẩm khác nhưng làm mất phép kiểm pipeline đang học.

Không tự xóa skeleton “thừa” khỏi dự án thật khi chưa kiểm references. Fixture dùng thư mục thực hành riêng; cleanup của Blueprint chỉ tác động instance/runtime mình sở hữu, không xóa asset hoặc tệp DCC.

Nếu reimport hiển thị lỗi, giữ baseline và bản lỗi riêng cho điều tra. Tốc độ khắc phục không quan trọng bằng việc biết tài nguyên nào vẫn dùng được và kết luận nào phải rút lại.

## 11. Ma trận nghiệm thu độc lập

Mỗi ca bắt đầu từ MFB-R01 đã audit và world mới, trừ hàng ghi chuỗi. Ca cố ý làm sai phải dùng bản thử, sau đó phục hồi baseline trước ca kế tiếp. Các cột Observed hiện đều **NOT RUN**. Không cần người chơi thật để kiểm các ca kỹ thuật này.

| ID | Điều kiện / thao tác | Tiêu chí đối chiếu |
|---|---|---|
| S01 | nguồn baseline trước xuất | ba đảo/ba bone, đủ nhóm weight theo bảng |
| S02 | pose cô lập flap_l trong DCC | chỉ trái đổi, thân/phải giữ |
| S03 | pose cô lập flap_r | chỉ phải đổi, không đỉnh nằm lại |
| S04 | Clear Pose rồi xuất mesh | rest đúng, không giữ key thử/root trôi |
| S05 | import mesh mới, Skeleton=None | asset mesh và Skeleton mới liên kết đúng |
| S06 | audit reference pose | kích thước/hướng/root đúng, không Actor-scale bù |
| S07 | thêm leaf bone ở bản nguồn thử | phát hiện schema thừa, không tự bỏ qua |
| S08 | bỏ weight một góc cánh ở bản thử | phát hiện source/biến dạng sai, không ký skin |
| S09 | nhập clip chính vào Skeleton đúng | length/rate/link/mốc đúng bảng |
| S10 | dùng FBX action khác ở bản thử | track/mốc sai được ghi, không chọn clip theo tên |
| S11 | bật T0 ref-pose ở lượt riêng có mốc đầu khác | ghi tác dụng và không dùng thay baseline |
| S12 | Ready→P một lần | một ACCEPT/RunSerial, trạng thái phát có mẫu |
| S13 | bấm P lặp khi Running | từ chối, không phát lại hoặc clear Rows |
| S14 | bấm X giữa lượt | một CANCELLED, Tick/input dọn đúng owner |
| S15 | đổi mesh trong lượt bằng công cụ debug | Invalid SOURCE_CHANGED, không dùng schema cũ |
| S16 | frame gap vượt0.10 giây | Invalid SAMPLE_GAP, không bù row giả |
| S17 | MaxRows nhỏ ở bản thử | BUFFER_FULL rõ, không ký cửa sổ đầy đủ |
| S18 | tắt Actor giữa Running | cleanup không tạo SUMMARY thứ hai |
| S19 | import độc lập cùng R01 | cùng hợp đồng dữ liệu, không yêu cầu pointer bằng |
| S20 | clip-only R02 8° rồi phục hồi R01 | chỉ biên độ đổi, rest/weights/time giữ và kiểm lại |

Mỗi hồ sơ ghi CaseId, environment/revision, input/profile, Expected, Observed, Result, EvidenceReference và Unknowns. PASS của S12 không bù S08 chưa kiểm. Một lượt LogicOnly giả lập input chỉ chứng minh nhánh xử lý, không chứng minh import hay engine event order.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách khoanh vùng / sửa |
|---|---|---|
| Preview vừa cửa sổ nhưng vào level quá nhỏ | Camera auto-fit che sai unit; bù Actor scale sẽ giấu lỗi nguồn | đọc kích thước rest ở scale1, kiểm source/export/import từng lớp |
| Cánh không đi nhưng bone có pose | weight sai/thiếu hoặc preview nhầm mesh; cánh đứng yên làm sản phẩm sai nhưng không đủ để quy lỗi clip | đối chiếu source group, mesh path và clip cô lập |
| Thân bị kéo khi cánh mở | đỉnh thân chịu flap; tổng weight1 vẫn sai và thân mất tính cứng khi phát | kiểm đủ tập theo đảo, gán lại bone đúng trong nguồn |
| Có bone Armature/root phụ | selection/export hierarchy thêm node; clip có thể lệch | lưu cây thật, sửa profile trên lượt riêng rồi nhập mới |
| Có thêm đuôi bone | leaf export bật, schema không còn như manifest; bộ kiểm có thể nhận nhầm một rig khác hợp đồng | tắt ở nguồn/profile phù hợp và kiểm cả mesh/clip |
| Mesh rest đúng, clip méo | hai tệp khác rest/axis hoặc chọn sai Skeleton; pose clip không còn có nghĩa như nguồn đã chốt | kiểm source revision, liên kết và ma trận xuất, không đổi ref pose để bù |
| Clip dài khác2 giây | sai range/FPS/resample; xem nhầm số key thành số khoảng khiến nghiệm thu timing sai | đọc length/rate/sample và năm mốc, phục hồi profile |
| Frame đầu đúng, giữa clip xé | kiểm thiếu cực trị, ảnh zero che skin sai nên nhận nhầm biến dạng không đạt | kiểm0.5/1.5 và pose cô lập, giữ mặt sau trong phạm vi xem |
| Report có Position nên báo pose đúng | state của single-node bị coi là vertex/render evidence, dẫn tới công bố skin PASS không có căn cứ | giữ cổng visual/skin riêng, ghép đúng RunSerial |
| Mỗi Tick cánh lại bắt đầu | Play Animation bị gọi lặp, không còn một request | chỉ phát sau ACCEPT, Tick chỉ đọc, kiểm S13 |
| Reimport clip làm rest của mesh đổi | reference-pose options hoặc nguồn khác rig gây tác động chung | rút kết luận baseline, kiểm links/settings rồi phục hồi có audit |
| Đóng level vẫn thêm kết quả | thiếu terminal/owner guard khiến cleanup thành lượt mới | đóng guard trước Stop, tắt Tick/input và giữ đúng một SUMMARY |
| Có warning nhưng bỏ qua vì ảnh đẹp | importer đã điều chỉnh dữ liệu, kết luận không có nguồn | lưu warning, phân loại ảnh hưởng và thử độc lập trước nhận |
| Root parent=None nên báo schema đúng | tên root không tồn tại cũng có thể trả None, làm schema thiếu bone bị nhận nhầm là đúng | GetBoneIndex trước, rồi so parent và tập thực đầy đủ |

Bảng là hướng điều tra, không khẳng định nguyên nhân đã đo. Giữ đầu vào cố định và thay một yếu tố; không vừa đổi unit, weight, clip và reference pose rồi nhận kết quả mới như lời giải cho lỗi cũ.

## 13. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn thay đổi. Bài 1 kiểm hợp đồng thời gian, bài 2 kiểm weight, bài 3 xử lý ngoại lệ pipeline, bài 4 giới hạn kết luận runtime và bài 5 tổng hợp bàn giao. Nộp bảng dữ kiện→quyết định→lý do trước khi mở đáp án; ghi rõ đầu vào, đầu ra cần kiểm và trạng thái chưa thực hiện.

1. Clip nguồn frame1..61 ở30fps. Một báo cáo nói “61 frame nên dài2.033 giây”. Tính khoảng thời gian của hợp đồng và nêu trường import cần đọc để đối chiếu.
2. Một góc BoardLeft có museum_root=0.25, flap_l=0.75; tổng bằng1. Reference pose đẹp nhưng cánh bị bẹt ở0.5 giây. Chỉ ra vi phạm, phép kiểm và nơi sửa.
3. Bản mesh có root→flap_l/flap_r; clip thử có Armature→root→hai flap. Người dựng đề nghị chọn Skeleton khác rồi bật T0AsRefPose. Viết đường xử lý không làm mất baseline.
4. Runtime có một ACCEPT, Rows tăng đều và WINDOW_COMPLETE; bObservedPlaying=false, không có ảnh. Liệt kê kết luận được phép và bằng chứng còn thiếu.
5. Reimport R02 làm cánh8° đúng ý nhưng asset length thành1 giây. Thiết kế phiếu trước–sau, quyết định nhận/từ chối từng phần và hồi quy tối thiểu để quay về mục tiêu R02.

<details>
<summary>Đáp án tham khảo cho bài thực hành</summary>

**Bài1.** Có60 khoảng tại30fps nên t cuối trừ t đầu=2 giây. Đọc Play Length, rate/sample hiệu lực, range và các mốc; không suy chỉ từ số sampled frames vì quy ước endpoint/cấu hình nhập cần xác nhận.

**Bài2.** Trái phải chỉ chịu flap_l=1 theo hợp đồng cứng, không chỉ tổng1. Kiểm nhóm đủ tám đỉnh và pose cô lập; sửa weight trong nguồn, xuất/import lại có revision. Không đổi bone roll hoặc scale Actor để làm bớt thấy lỗi.

**Bài3.** Giữ baseline, lưu cây/source/profile của clip lỗi, tìm root phụ trong selection/export. Xuất lại clip cùng hierarchy/reference của mesh, nhập thử đúng Skeleton. Không nhận một Skeleton khác hoặc đổi mốc pose như bằng chứng bộ nguồn ban đầu tương thích.

**Bài4.** Có thể xác nhận công cụ nhận một lệnh và thu hết cửa sổ nếu log hợp lệ, chưa xác nhận đã chơi clip đúng hay skin. Cần asset/mode/clip thực, state playing ở sample phù hợp, các mốc/quan sát của cùng lượt và audit trước đó. Không điền hình hoặc thời gian dự đoán vào Observed.

**Bài5.** Ghi hash/path/revision/profile/range/FPS/length trước–sau, link Skeleton và các mốc. Biên độ có thể đúng riêng nhưng R02 tổng thể FAIL vì time ngoài hợp đồng. Kiểm source range/time, xuất lại chỉ thay biên độ; audit length2s, root/rest/schema/weights không đổi, rồi chạy world mới. Nếu cần phục hồi R01, dùng tệp R01 xác định và kiểm lại, không chỉ đổi tên.

Phiếu bài 5 phải có ít nhất hai dòng quyết định riêng: biên độ 8° là mục tiêu thay đổi, còn length 2 giây là bất biến; quan sát length 1 giây bác bỏ nghiệm thu tổng thể dù biên độ đạt. Ghi cả Play Rate dự kiến 1, root đứng yên và cặp asset paths để không sửa lỗi nguồn bằng playback hoặc ghép nhầm report. Hồi quy tối thiểu gồm length/range/rate, năm mốc của clip, schema/rest/link và một lượt phát mới theo hợp đồng; bảng weight giữ nguyên phải truy được về đúng revision nguồn. Nếu chưa chạy, đây là kế hoạch hồi quy NOT RUN, chưa phải kết quả sửa thành công.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Skeletal Mesh và Skeleton Asset không được gọi chung là “bộ xương” khi báo lỗi?
2. Khi nào parent=None không chứng minh bone root hợp lệ?
3. Vì sao hai ảnh đầu/cuối clip không đủ kiểm skin?
4. Tại sao không gọi Play Animation trong Construction Script để làm bằng chứng runtime?
5. Stop và WINDOW_COMPLETE chứng minh những lớp nào, chưa chứng minh những gì?
6. Nếu chưa chạy Unreal, phần nào của bài có thể bàn giao và phần nào phải giữ NOT RUN?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Chúng giữ vai trò dữ liệu khác nhau; lỗi link/hierarchy khác lỗi geometry/weight. Cần nói đúng asset path và lớp được quan sát.
2. Khi tên không tồn tại; phải kiểm index hợp lệ trước rồi kiểm parent/tập bone.
3. Các mốc zero có thể che đỉnh bị chia sai ảnh hưởng; phải xem cực trị, từng phần và mặt khuất.
4. Trạng thái phát tạm không phải bằng chứng đã chạy level và không nên dựa vào construction để lưu nó; dùng cấu hình asset và runtime graph đúng vòng đời.
5. Stop là yêu cầu ngừng trên component; WINDOW_COMPLETE là hết cửa sổ của công cụ. Chưa chứng minh ảnh render, skin toàn tập, GC hoặc hiệu năng.
6. Có thể bàn giao đặc tả, dữ kiện/thuật toán, phép tính và kế hoạch nghiệm thu. Import/playback, ảnh mốc, runtime, reimport thực và mọi chi phí chưa đo giữ nhãn chưa thực hiện.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Source/mesh/clip/profile có revision và định danh đủ ghép bằng chứng.
- [ ] Ba đảo có đúng miền, unit, hướng và transform không bù.
- [ ] Ba bone/parent/rest frame đúng; không root/leaf phụ bị bỏ qua.
- [ ] Mỗi đỉnh nguồn chịu đúng một bone, weight1 theo bảng.
- [ ] Pose cô lập và cực trị đã có kết quả riêng.
- [ ] Mesh import tạo/gán đúng Skeleton; clip trỏ đúng asset ấy.
- [ ] Reference pose không bị T0/update option thay ngoài ý muốn.
- [ ] Clip length/rate/range/mốc và root được kiểm đúng lớp.
- [ ] Preview mesh/mode/component không có nguồn điều khiển chồng.
- [ ] Blueprint một request, sample hữu hạn, một terminal, cleanup đúng owner.
- [ ] State report không bị nâng thành chứng nhận skin hoặc render.
- [ ] Reimport chỉ thay biến đã khai báo, có hồi quy và đường phục hồi.
- [ ] Warning, lỗi, dữ kiện thiếu và Unknowns được giữ nguyên.
- [ ] Mỗi cổng bàn giao nối được revision/tệp xuất/asset paths với bằng chứng của chính lượt đó.
- [ ] Biên độ R02 và các bất biến timing/root/rest có quyết định riêng, không lấy một phần đạt thay cho toàn bộ.
- [ ] Chưa thực hiện thì NOT RUN; chưa đo thì NOT MEASURED.

## 16. Tài liệu tham khảo

- [FBX Skeletal Mesh Pipeline — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-skeletal-mesh-pipeline-in-unreal-engine?application_version=5.6): đối chiếu phạm vi dữ liệu skin/FBX và mốc tương thích định dạng.
- [FBX Import Options Reference — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.6): tra Skeleton và các tùy chọn reference pose trước mỗi lượt nhập.
- [FBX Animation Pipeline — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fbx-animation-pipeline-in-unreal-engine?application_version=5.6): tra nhập animation riêng và việc chọn Skeleton.
- [Animation Sequence Editor — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-sequence-editor-in-unreal-engine?application_version=5.6): đọc length/rate/sample/tracks và preview đúng tài nguyên.
- [Skeletons — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletons-in-unreal-engine?application_version=5.6): phân biệt hierarchy và các điều kiện chia sẻ Skeleton.
- [USkinnedMeshComponent — UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USkinnedMeshComponent?application_version=5.5): tra getter hierarchy; không dùng chúng như bộ đọc trọng số toàn tập.
- [USkeletalMeshComponent — UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USkeletalMeshComponent?application_version=5.5): tra điều khiển Single Node và trạng thái phát.
- [Armature Deform Parent — Blender4.5](https://docs.blender.org/UATEST/manual/en/4.5/animation/armatures/skinning/parenting.html): đối chiếu Empty Groups và thao tác gán ảnh hưởng có chủ đích.
- [FBX — Blender4.5](https://docs.blender.org/UATEST/manual/en/4.5/addons/import_export/scene_fbx.html): tra giới hạn exporter, armature và action/bake theo đúng phiên bản đã ghi.
