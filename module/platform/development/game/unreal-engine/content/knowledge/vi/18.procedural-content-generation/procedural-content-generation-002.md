# Lọc theo độ dốc, độ cao và khoảng cách tới đường đi trước khi đặt cây

> **Trọng tâm:** Một điểm nằm trên Landscape chưa chắc là nơi nên đặt cây trang trí. Bài này xây một khu vườn bảo tàng ảo, giữ riêng ba quyết định: mặt đất có đủ thoải, cao độ có nằm trong miền thiết kế và tán cây có chừa hành lang đi bộ hay không.
>
> **Nguyên tắc cốt lõi:** Lọc dữ kiện địa hình trước khi đổi hướng hoặc kích thước điểm. Giữ nhánh bị loại và lý do; một cây nhìn đúng chỗ không thay được bằng chứng toàn bộ tập điểm đã đi qua đúng chính sách.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Diễn đạt ngưỡng dốc, khoảng cao độ và khoảng lùi đường đi bằng đơn vị cùng quy tắc biên rõ ràng.
- Đọc normal từ hướng của điểm sau lấy mẫu bề mặt, trước khi xoay cây về phương thẳng đứng.
- Dựng PCG Graph có ba bộ lọc nối tiếp, giữ được các tập bị loại để đối chiếu.
- Tính khoảng lùi cho cả footprint mesh, không chỉ cho tâm điểm.
- Tách proof bằng dữ liệu dựng khỏi quan sát trên Landscape thật trong Editor.
- Dựng công cụ Blueprint đọc instance có giới hạn, không tự sửa graph hoặc nhận thay quyền sinh nội dung.
- Bàn giao cấu hình, tập điểm, inventory và những điều chưa được kiểm mà không tự nhận đã chạy Unreal.

Bài thuộc chương **Sinh môi trường với PCG** của module Unreal Engine với Blueprint và C++. Ví dụ chỉ tạo cây đồ họa trong một bảo tàng thực vật ảo; không mô hình hóa sinh học hay thiết kế cảnh quan ngoài đời. Artifact dùng PCG CPU trong Editor, không chạy runtime generation, không World Partition và không dùng cây làm collision gameplay.

**Giới hạn xác nhận:** Đây là đặc tả có thể dựng lại, chưa tạo project, import heightmap, generate PCG, biên dịch Blueprint, chạy PIE hoặc đo hiệu năng. Các con số cấu hình và bảng oracle là thiết kế bài học. Mọi hàng thực nghiệm khởi đầu **NOT RUN**; khả năng đi bộ/đọc biển của người dùng là **NOT TESTED**, chi phí là **NOT MEASURED**. Tài liệu tham chiếu Editor UE 5.6 và một số API UE 5.5; engine thực tế của người học cần được ghi trong manifest.

## 1. Từ yêu cầu mỹ thuật tới ba cổng

Người phụ trách muốn cây ở hai bên tuyến tham quan, không trong rãnh thấp, trên vách dốc hay lấn tán vào lối đi. Cần chốt normal theo hướng nào, cao độ lấy mốc gì và khoảng cách tới tâm hay mép đường. Không trộn pivot với toàn bộ tán.

Ví dụ tâm cây tại Y=180 cách tâm đường 1,8 m, nhưng đường rộng 3 m làm nó chỉ cách mép 30 cm. Tán bán kính 120 cm sẽ lấn 90 cm. Giảm density chỉ làm vi phạm ít gặp hơn, không làm điều kiện đúng. Tương tự, xoay cây đứng thẳng trước khi đọc Up.Z làm mất thông tin mặt đất, dù graph vẫn sinh được hình đẹp.

## 2. Chính sách hình học và quy tắc biên

### 2.1. Độ dốc từ normal hướng lên

Gọi n là normal đơn vị, u=(0,0,1). Với mặt đất hướng lên, q=n·u bằng n.Z và θ=acos(q). Không cần tính acos cho từng điểm nếu mục đích chỉ là so ngưỡng.

Chính sách của bài:

- θ không vượt 25 độ.
- Tương đương q nằm trong [cos(25°), 1].
- cos(25°) xấp xỉ 0,906307787.
- Không dùng trị tuyệt đối của q: normal hướng xuống không được biến thành mặt thoải hợp lệ.
- Dữ liệu không hữu hạn hoặc normal không đúng hợp đồng phải được điều tra, không ép về 0 hoặc 1 để tiếp tục.

Surface Sampler cung cấp hướng điểm theo bề mặt trong workflow này. Chọn thuộc tính `$Rotation.Up.Z` tại bộ lọc; trước đó không có node sửa rotation. Việc dùng selector để lấy thành phần thuộc tính là cơ chế được trình bày trong [PCG Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-overview?application_version=5.6). Phiếu kiểm phải giữ ảnh selector và hàng dữ liệu của một mặt phẳng cùng một mặt nghiêng; không chỉ ghi tên node.

25 độ là ngưỡng mỹ thuật của fixture, không phải tiêu chuẩn an toàn đi bộ, điều kiện cây thật sống được hoặc giới hạn engine. Nếu đổi θMax, phải đổi cả qMin và revision, không chỉ đổi chữ trên comment.

### 2.2. Cao độ có mốc và đơn vị

Giữ world Z trong [0,500] cm, có tính cả hai đầu. Mốc world Z=0 được chốt cùng vị trí Landscape. Cùng một hình đất mà nâng Actor lên 300 cm có thể đổi kết quả lọc. Đó là hành vi theo hợp đồng world Z, không tự động là lỗi PCG.

Nếu sản phẩm cần “0 tới 5 m so với chân khu vườn”, nên tạo HeightAboveGarden=WorldZ-GardenDatumZ, ghi mốc và lọc thuộc tính đó. Bài không âm thầm thay hợp đồng giữa chừng. Mọi cột Z của oracle dưới đây đều là world Z.

### 2.3. Khoảng cách tới đường thẳng trong fixture

Đường tâm là đoạn từ (-7000,0) tới (7000,0) trên mặt phẳng XY. Mọi điểm được xét có X trong [-6000,6000], nên hình chiếu vuông góc của nó nằm trong đoạn. Vì vậy khoảng cách ngang tới đoạn tâm chính xác bằng:

```text
dXY = abs(WorldY)
PathHalfWidth = 150 cm
MeshRadiusAtMaxScale = 120 cm
AdditionalMargin = 30 cm
CenterExclusion = 150 + 120 + 30 = 300 cm
KeepPath = WorldY < -300 OR WorldY > 300
```

Miền [-300,300] bị loại, có tính biên. Một điểm ở Y=300 cũng bị loại. Đây là lựa chọn bảo thủ, giúp không dùng sai số sát biên để báo đủ lùi. Cao độ không tham gia dXY: đoạn đường có thể lên xuống theo địa hình mà vùng bảo vệ nhìn từ trên vẫn giữ đúng.

Không gọi |Y| là khoảng cách tới bất kỳ đường cong nào. Khi tuyến đổi thành cong, logic này hết hiệu lực. Cần thay phép khoảng cách bằng một biểu diễn khác và giữ lại proof, không chỉ uốn mesh đường trong viewport. Bài cố tình dùng đường thẳng để tách ba bộ lọc khỏi sai số rời rạc của spline.

### 2.4. Footprint mesh phải có trước ngưỡng lùi

SM_TreeProxy được biên soạn quanh pivot gốc ở chân cây. Tất cả đỉnh khi nhìn theo XY nằm trong đường tròn bán kính 100 cm quanh pivot. Scale đồng nhất nằm trong [0,8;1,2]; chỉ yaw quanh world Z. Khi đó footprint sau scale/yaw nằm trong bán kính 120 cm. Ngưỡng 300 vì vậy bảo vệ mép tán cách mép đường hơn 30 cm trong phép chiếu ngang.

Nếu mesh lệch pivot, có cành vượt bán kính, scale không đồng nhất hoặc pitch/roll khác 0, chứng minh trên không còn đủ. Không lấy bounds của điểm debug thay cho mesh. Không suy collision tốt từ render tốt; cây trong artifact có No Collision, còn walking test thuộc vòng nghiệm thu khác.

## 3. Luồng đầu-cuối và những loại bằng chứng

```mermaid
flowchart TD
    A[Yêu cầu khu vườn] --> B[Chốt ngưỡng và mesh]
    B --> C[Tạo terrain và đường thẳng]
    C --> D[Audit nguồn và revision]
    D --> E{Nguồn đúng?}
    E -->|Không| F[Dừng trước generate]
    E -->|Có| G[Surface Sampler]
    G --> H[Lọc dốc từ hướng điểm]
    H --> I[Giữ nhánh RejectSlope]
    H --> J[Lọc world Z]
    J --> K[Giữ nhánh RejectHeight]
    J --> L[Loại dải Y của đường]
    L --> M[Giữ nhánh RejectPath]
    L --> N[Accepted trước biến đổi]
    N --> O[Upright yaw và scale]
    O --> P[Spawn một mesh]
    P --> Q[Đọc inventory và ground]
    Q --> R{Có bằng chứng thật?}
    R -->|Chưa| S[Giữ NOT RUN]
    R -->|Có| T[Đối chiếu từng cổng]
```

Proof dùng điểm nhập để kiểm chính sách; production dùng Landscape. Proof không xác nhận import/normal/mesh thực. Inventory và ground trace cũng không thay dữ liệu trước Transform. Bàn giao cần các lớp cùng revision. Lỗi selector phải dừng tại đó; tập rỗng chỉ hợp lệ khi nguồn/counts/reject đã được chứng minh.

## 4. Sản phẩm mẫu: Museum Garden Filter Lab

### 4.1. Danh mục và trách nhiệm

| Asset | Vai trò |
|---|---|
| L_GardenFilterLab | World không partition, một Landscape/một Volume production |
| H_FilterTerrain.r16 | Nguồn cao độ có công thức |
| Landscape_FilterGround | Ground duy nhất; không có sàn phủ làm trace đổi nguồn |
| M_GardenGround | Tô dải đường theo world Y; không displacement/collision |
| SM_TreeProxy | Pivot chân cây, footprint đã audit |
| PG_FilterProof | Mười hai điểm dựng, không spawn |
| PG_GardenFilter | Sampler→ba filter→biến đổi→một spawner |
| PCG_GardenProduction | Component/owner output production |
| BP_GardenPlacementAudit | Call In Editor chỉ đọc instance/ground |

Dùng project thử và revision GFL-R01, không sửa asset của cảnh khác. Tên hàm Blueprint dưới đây là hàm tự dựng theo đặc tả, không phải plugin đã có.

### 4.2. Terrain có nguồn tái tạo được

Dùng Landscape 127×127 đỉnh: 2×2 component, mỗi component một section 63×63 quad. Scale X=Y=100 cm, Z=100. Kích thước mặt bằng là 126×100=12.600 cm mỗi chiều; 127 đỉnh không phải 127 quad. World XY của miền nguồn cần là [-6300,6300] trên cả hai trục.

Heightmap chỉ thay theo X để người học dễ tìm vùng đối chiếu. Nó có bãi thấp, dốc thoải, bãi trung bình, dốc gắt và sân cao. Không dùng nhiễu ở vòng đầu vì nhiễu làm khó lần ngược lý do một điểm bị loại.

Công thức h(X), đơn vị cm:

| Miền X | h(X) |
|---|---|
| X < -4000 | -100 |
| -4000 ≤ X < -3000 | -100 + 0,3×(X+4000) |
| -3000 ≤ X < 0 | 200 |
| 0 ≤ X < 600 | 200 + 0,8×X |
| 600 ≤ X < 2000 | 680 |
| 2000 ≤ X < 2800 | 680 - 0,6×(X-2000) |
| X ≥ 2800 | 200 |

Các đoạn nối liên tục về độ cao, nhưng có chỗ đổi đạo hàm. Normal đọc gần mép nối có thể được tính từ lưới/interpolation, không được ép theo đạo hàm của riêng một đoạn. Kiểm slope ở vùng nội thất cách mép ít nhất hai bước lưới trước khi dùng làm ví dụ điển hình.

Mã nguồn dưới chưa được chạy kèm bài; người học dùng thư mục thử riêng. Nó từ chối ghi đè:

```python
from pathlib import Path
import struct

out = Path("H_FilterTerrain.r16")
if out.exists():
    raise FileExistsError("Chon thu muc moi; khong ghi de nguon cu")

def height_cm(x):
    if x < -4000:
        return -100.0
    if x < -3000:
        return -100.0 + 0.3 * (x + 4000.0)
    if x < 0:
        return 200.0
    if x < 600:
        return 200.0 + 0.8 * x
    if x < 2000:
        return 680.0
    if x < 2800:
        return 680.0 - 0.6 * (x - 2000.0)
    return 200.0

n = 127
z_scale = 100.0
values = []
for j in range(n):
    for i in range(n):
        world_x = -6300.0 + 100.0 * i
        raw = round(32768.0 + height_cm(world_x) * 128.0 / z_scale)
        if not 0 <= raw <= 65535:
            raise ValueError("Height outside uint16")
        values.append(raw)

payload = struct.pack("<" + "H" * len(values), *values)
assert len(payload) == 127 * 127 * 2
out.write_bytes(payload)
print(out.name, len(payload), "bytes; source only, not Unreal evidence")
```

Công thức lượng tử hóa dùng mức 16-bit với scale Landscape đã chốt. Sai số làm tròn trong nguồn ở ZScale=100 không vượt khoảng 0,391 cm; đó chưa tính cách lấy mẫu hoặc collision mip. [Landscape Technical Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.6) giải thích quan hệ section/quad và thang Z; cần đối chiếu khi import, không tự chọn Fit To Data rồi giữ nhãn 127×127.

Import RAW 16-bit little-endian .r16 vào Landscape, chọn đúng resolution và layout trên. Đặt world location để đỉnh góc dưới trái ứng với (-6300,-6300), base Z=0, không rotation. Ở workflow import thông thường, đặt X=Y=-6300 khi local vertex đầu là (0,0); vẫn phải đọc bounds/world positions sau import thay vì suy từ một ô Location. Vì h không phụ thuộc Y, lật thứ tự hàng không đổi profile cao độ theo X; đảo X thì có, nên kiểm bãi thấp nằm phía X âm.

Đặt Collision Mip Level=0 và Simple Collision Mip Level=0 cho fixture đầu. Không coi hai số này là khuyến nghị production. Giữ Landscape visibility/collision bật, không hole, không sculpt thêm, không edit layer khác làm lệch nguồn. Nếu phải sửa để import đúng, tăng TerrainRevision và tạo bộ bằng chứng mới.

### 4.3. Đường đi và miền sinh điểm

PCG Volume production có world bounds X[-6000,6000], Y[-5000,5000], Z[-500,1500]. Miền này nằm trong terrain, cách mép nguồn đủ để không dùng vùng ngoài Landscape làm ví dụ dốc. Kiểm bounds thật của Volume bằng Details/viewport; không suy scale=giá trị này nghĩa là kích thước này nếu brush nguồn khác.

M_GardenGround dùng Absolute World Position.Y, lấy Abs, so ≤150 để tô dải đường màu sáng. Phần còn lại màu đất trung tính. Không đổi displacement, World Position Offset hoặc collision. Vạch mép đường nếu thêm phải không có collision và không che ground trace. Đường chỉ là biểu diễn của dải |Y|≤150, không phải dữ liệu cấp cho filter.

Đặt bốn biển nhỏ bên ngoài Volume: “Dải đi”, “Bãi thấp”, “Sân cao”, “Vùng dốc”. Biển giúp đối chiếu nhưng không phải ground. Không đặt vật trang trí trong vùng trace trong vòng nghiệm thu đầu.

### 4.4. Mesh và cấu hình spawner

Tạo SM_TreeProxy đơn giản bằng mô hình cây cách điệu không animation. Có thể dùng thân nhỏ với tán cầu/đa diện; bake về một Static Mesh duy nhất. Đặt chân thân tại pivot (0,0,0), Z của mọi đỉnh ≥0, mọi đỉnh XY cách pivot ≤100. Chiều cao đề xuất 500 cm chỉ là dữ kiện mỹ thuật.

Bật hiển thị bounds trong Static Mesh Editor để audit, nhưng kiểm cả pivot: sphere bounds quanh một tâm khác không tự là bán kính quanh pivot. Ghi phép đo max footprint trong phiếu MeshRevision. Nếu chưa chứng minh được, dùng một proxy đối xứng nhỏ hơn có kích thước biết rõ thay vì đoán theo ảnh.

Static Mesh Spawner có đúng một entry, trọng số 1, mesh SM_TreeProxy. Instance descriptor dùng No Collision, không physics, không World Position Offset. Không merge thêm mesh khác. Tắt mọi logic tự đổi scale sau spawn. Foliage đặt tay, Grass Output hoặc PCG Volume thứ hai không tồn tại trong fixture.

### 4.5. Lý do thiết kế và ngoại lệ

- **Terrain đổi theo X, đường bảo vệ theo Y:** tách biến để tìm phản ví dụ; đổi lại cảnh ít tự nhiên.
- **Đường thẳng dài hơn miền sinh:** chứng minh được d=|Y|, nhưng chưa hỗ trợ đường cong.
- **Một mesh/radius chốt:** margin có cơ sở, chưa giải nhiều loài cây.
- **Giữ rotation nguồn tới hết slope:** bảo toàn normal; Transform Points phải nằm sau filter.
- **Ba reject output:** kiểm cổng đầu tiên và counts, đổi lại cần giữ nhánh rõ.
- **Inspector chỉ đọc:** phép nghiệm thu không tự sửa kết quả; editing/generation phải dừng khi Capture.

Bàn giao gồm terrain/mesh, hai graph, manifest, các stage và report. Source mất không được gọi là “lọc sạch hợp lệ”; output cũ không được ghép counts của lần mới.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–8 triển khai cùng một Museum Garden Filter Lab: biên soạn terrain/mesh → dựng proof → lấy mẫu production → ba filter → transform/spawn → inventory và ground cross-check → kết luận. Đầu vào là GFL-R01, ba ngưỡng và footprint đã chốt; đầu ra bàn giao là hai graph, nguồn, manifest và hồ sơ từng cổng, không chỉ ảnh cây ở hai bên đường.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Heightmap/transform, normal nội thất, Volume và footprint cùng revision | Dừng trước diễn giải lọc; sửa nguồn rồi tạo bộ hồ sơ mới |
| Chính sách | Selector, constant/inclusive, pin và đủ 12 ID proof | Counts đúng chưa bù ID sai; giữ nhánh lỗi, không nới ngưỡng để khớp ảnh |
| Generation | S0..S3 và ba reject của cùng component/lần sinh, đủ mọi data set | Không ghép một tập cũ với count mới; giữ empty và missing khác nhau |
| Placement | Transform cuối, mesh/scale/pivot và descriptor khớp manifest | Chưa ký footprint khi chỉ điểm trước transform đạt; audit lại nguồn thực |
| Capture | Owner, count, bool getters, hai lượt đọc và row flags cùng serial | Lỗi kỹ thuật không commit; row vi phạm được giữ trong report có nhãn phù hợp |
| Chuyển giao | Hồ sơ ca, giới hạn kết luận và cleanup đúng phạm vi | Giữ NOT RUN/NOT TESTED/NOT MEASURED đúng loại; không lấy ảnh thay dữ liệu còn thiếu |

Sáu lựa chọn ở mục 4.5 cần có dấu vết cụ thể: terrain theo X và đường theo Y ở source; đường thẳng ở phép chiếu; footprint ở audit mesh; rotation được giữ ở S0; ba reject ở hợp tập; inspector chỉ đọc ở các node được phép gọi. Người nhận phải giải thích được lý do và giới hạn của từng lựa chọn trên cùng artifact.

**Ngoại lệ cần giữ nguyên:** proof qua đủ ID nhưng production S0 không có dữ liệu. Đây chưa phải khu vườn “không cần cây”. Bàn giao lỗi nguồn/bounds và không có một lượt production được xác nhận; không dùng năm điểm Accepted của proof để thay N3. Chỉ tiếp tục sau khi xác định đúng nguồn và tạo bằng chứng mới.

## 5. Dựng ba bộ lọc và proof độc lập

### 5.1. Cấu hình cốt lõi

Dùng **Attribute Filter Range**. Với mỗi threshold chọn hằng số số thực, không nhận spatial input phụ; bật Inclusive cho cả Min và Max. Đừng dựa vào default vì các node gần tên có thể có preset khác. [API range filter, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/UPCGAttributeFilteringRangeSetti-?application_version=5.5) là nơi đối chiếu TargetAttribute/MinThreshold/MaxThreshold.

| Node label tự đặt | Selector | Min, Max, inclusive | Pin đi tiếp |
|---|---|---|---|
| F_Slope | $Rotation.Up.Z | 0,906307787 tới 1, cả hai bật | Inside Filter |
| F_Height | $Position.Z | 0 tới 500, cả hai bật | Inside Filter |
| F_PathBand | $Position.Y | -300 tới 300, cả hai bật | Outside Filter |

Nhánh Outside của F_Slope là RejectSlope. Outside của F_Height là RejectHeight. Inside của F_PathBand là RejectPath. Không đảo pin cuối chỉ vì tên “Inside” trông như nơi đúng. Ở cổng đường, ta đang định nghĩa vùng cấm.

Phiếu hằng số ghi cả độ và qMin. Khi triển khai có thể nhập cos(25°) với độ chính xác UI hỗ trợ rồi ghi lại giá trị thực đã lưu. Đừng thêm epsilon âm để cứu một điểm sát ngưỡng mà không đổi hợp đồng. Với ca đúng biên lý tưởng, hãy tách kiểm toán học khỏi giá trị quaternion thực được lưu; ca proof chính chọn góc 20 thay vì 25 để không giấu lỗi dây bằng tranh luận làm tròn.

### 5.2. PG_FilterProof: mười hai điểm không phải terrain

Gán tạm PG_FilterProof vào chính Volume trước vòng production. Tạo Create Points world-space, tắt Cull Points Outside Volume, nhập đủ 12 điểm tĩnh. Không nối Volume/terrain, không spawner. Mỗi điểm có scale (1,1,1), density=1, bounds nhỏ như nhau; rotation chỉ Pitch=θ, Yaw=Roll=0. Seed nhập từ 101 tới 112 để nhận dạng hàng trong tập proof; không node nào được đổi seed trong graph này.

| Nhãn | Seed | X | Y | Z | Pitch θ | Cổng đầu tiên dự kiến |
|---|---:|---:|---:|---:|---:|---|
| F01 | 101 | -2000 | 1000 | 200 | 0° | Accepted |
| F02 | 102 | -1800 | 800 | 200 | 20° | Accepted |
| F03 | 103 | -1600 | 1200 | 200 | 40° | RejectSlope |
| F04 | 104 | -1400 | 1400 | -10 | 0° | RejectHeight |
| F05 | 105 | -1200 | 1600 | 510 | 0° | RejectHeight |
| F06 | 106 | -1000 | 0 | 200 | 0° | RejectPath |
| F07 | 107 | -800 | 300 | 200 | 0° | RejectPath |
| F08 | 108 | -600 | -300 | 200 | 0° | RejectPath |
| F09 | 109 | -400 | 301 | 200 | 0° | Accepted |
| F10 | 110 | -200 | -301 | 200 | 0° | Accepted |
| F11 | 111 | 0 | 1000 | 500 | 0° | Accepted |
| F12 | 112 | 200 | 0 | -10 | 40° | RejectSlope |

Nối ba filter theo bảng 5.1. Output node thêm bốn pin dữ liệu point tên Accepted, RejectSlope, RejectHeight, RejectPath; nối đúng nhánh. Nếu UI yêu cầu khai báo allowed type, chọn Point cho từng pin. Không đặt bốn spawner: reject output là dữ liệu để đọc, không phải một loài cây khác.

Inspect Create Points, Inside của F_Slope, Inside của F_Height và Outside của F_PathBand. Với fixture đúng, oracle là 12 → 10 → 8 → 5. Hai điểm bị dốc loại là 103/112; cao độ loại 104/105; dải đường loại 106/107/108; accepted là 101/102/109/110/111.

Bảng là **Expected**, chưa chạy. F12 có ba điều kiện sai nhưng chỉ thuộc RejectSlope theo first-failure, không đếm thêm ở hai reject khác.

### 5.3. Đọc proof có lý do

Chọn đúng component trong Debug Tree, giữ selector/threshold/pin và seed khi Inspect. F07 lọt qua thì kiểm inclusive/pin của dải đường; F03 lọt qua thì kiểm rotation nguồn; F11 bị loại thì kiểm MaxHeight/inclusive, không sửa500 thành499 để bảng xanh.

Raw phải bằng hợp rời của bốn tập output theo seed. ID lặp, thiếu hoặc không thuộc nguồn đều là lỗi, ngay cả khi tổng số đúng.

## 6. Dựng graph production mà không mất dữ kiện nguồn

### 6.1. Nguồn sampler và miền giới hạn

Bật plugin Procedural Content Generation Framework trong project thử. Tạo PCG Volume theo bounds mục 4, gán PG_GardenFilter, để non-partitioned và chỉ generate trong Editor theo thao tác chủ động. Không bật runtime generation, không dùng hierarchical generation hoặc GPU ở phiên bản đầu.

Trong graph:

1. Thêm Get Landscape Data. Fixture có đúng một Landscape, nên không cần truy bắt theo tên gần đúng hoặc union nhiều nguồn.
2. Thêm Surface Sampler, nối surface từ Get Landscape Data.
3. Nối spatial input của component/Volume vào Bounding Shape của sampler; Unbounded phải tắt. Nếu phiên bản tự dùng bounds component khi pin bỏ trống, vẫn chọn cách nối tường minh và chụp bằng chứng nguồn.
4. Đặt Point Extents=(150,150,150), Looseness=0, Points Per Square Meter=0,01, Seed=153. Đây là cấu hình học tập, không phải lời hứa đúng 120 điểm.
5. Để Apply Density To Points tắt cho fixture, không thêm Select Points hoặc Density Filter. Inspect thực tế để xác định density/rotation/position, không suy số lượng cuối từ diện tích nhân mật độ.
6. Chưa nối spawner. Generate phần lấy mẫu, Inspect miền world XYZ và hướng Up.

[PCG node reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6) mô tả vai trò sampler, filter và spawner. Ở đây việc giới hạn miền, chọn seed và bảo toàn các tập là quyết định của artifact, không phải một cấu hình mặc định lấy từ tài liệu.

Đặt nhãn S0_Raw cho dữ liệu sau sampler. Nếu không có dữ liệu, kiểm nguồn và bounds trước. Nếu có nhiều bộ point data do nguồn bị chia, ghi số bộ; fixture đầu cần giải thích được mọi bộ, không âm thầm chỉ đọc bộ index 0 rồi gọi đó là toàn vùng.

### 6.2. Ba cổng và output kiểm toán

Nhân bản ba filter đã qua proof sang production, đối chiếu từng selector, loại hằng số, inclusive và pin. Không chỉ nhìn comment vì comment không ràng buộc settings.

Đường chính:

```text
Get Landscape Data ──surface──> Surface Sampler
Component spatial input ─────> Surface Sampler.Bounding Shape

S0_Raw -> F_Slope.Inside -> S1_Slope
S1_Slope -> F_Height.Inside -> S2_Height
S2_Height -> F_PathBand.Outside -> S3_Accepted

F_Slope.Outside    -> Output.RejectSlope
F_Height.Outside   -> Output.RejectHeight
F_PathBand.Inside -> Output.RejectPath
S3_Accepted        -> Output.Accepted
S3_Accepted        -> Transform Points -> Static Mesh Spawner -> Output.Spawned
```

Các nhánh Reject kết thúc bằng dữ liệu, không có spawner. Tại Output khai báo pin đủ loại tương ứng với dữ liệu đang nối. Nếu một node/pin có tên khác ở bản engine đang dùng, tìm theo chức năng và xác minh bằng proof trước; không đổi dây để “hết đỏ” mà bỏ mất output cần kiểm.

Phiếu mỗi lần generation có N0, N1, N2, N3 cùng số phần tử của ba reject. Kiểm:

- N0 = RejectSlope + N1.
- N1 = RejectHeight + N2.
- N2 = RejectPath + N3.
- Các điểm S3 không có trong bất kỳ reject nào.
- Hợp bốn output theo nội dung điểm khớp S0 trong phạm vi fixture.
- Nếu nhiều data set, tổng trên mọi set, không lấy số lượng entry metadata hoặc số hàng đang hiển thị sau search thay số point.

Không bắt buộc production có counts giống proof. Chỉ proof có nguồn 12 điểm đã biết. Thay sampler seed có thể đổi tập ứng viên; nếu counts khác, vẫn phải giữ tính bảo toàn trong chính lần đó.

### 6.3. Dựng cây sau khi đã lọc

Transform Points đặt sau S3:

| Thuộc tính | Giá trị fixture |
|---|---|
| Offset Min/Max | (0,0,0), không dịch pivot |
| Rotation Min | Pitch=0, Yaw=0, Roll=0 |
| Rotation Max | Pitch=0, Yaw=360, Roll=0 |
| Absolute Rotation | Bật |
| Scale Min/Max | 0,8 và 1,2 theo scale đồng nhất |
| Uniform Scale | Bật |
| Absolute Scale | Bật để giá trị cuối không nhân scale nguồn bất ngờ |
| Recompute Seed | Tắt trong vòng đối chiếu đầu |
| Seed node | 154, giữ nguyên giữa các ca cùng cấu hình |

UI vector rotation của PCG có thể bày theo X/Y/Z; đối chiếu nhãn trục với yaw quanh world Z, không gán 360 vào Pitch vì thứ tự hiển thị quen ở một cửa sổ khác. Inspect Up của output phải là world up trong sai số số học.

[Transform Points settings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGTransformPointsSettings?application_version=5.5) cho phép đặt rotation/scale tuyệt đối. Ta dùng lựa chọn này để footprint có chứng minh đơn giản. Không đưa Offset ngẫu nhiên vào sau filter: chỉ 50 cm dịch ngang cũng có thể phá điều kiện lùi mà mọi point trước transform vẫn đúng.

Nối Static Mesh Spawner như mục 4.4. Generate, đợi thao tác xong theo trạng thái UI engine rồi mới đọc. Không xem nút đã bấm là completion. Giữ source graph, seed, component settings, MeshRevision và TerrainRevision trong cùng manifest.

## 7. Công cụ đọc instance: kiểm output mà không chỉnh output

Phần này tạo BP_GardenPlacementAudit từ Actor, có SceneRoot, không Tick, không collision, không BeginPlay tạo cây. Hai nút Call In Editor là CapturePlacement và ClearAudit. Công cụ chỉ gọi getters và line trace trong Editor; không gọi Generate/Cleanup PCG, không spawn/destroy cây, không Update Instance Transform.

### 7.1. Schema và hợp đồng

Các biến Instance Editable:

| Biến | Kiểu | Hợp đồng |
|---|---|---|
| GeneratedOwner | Actor reference | Chính PCG Volume production, không tự tìm Actor đầu tiên |
| GroundRef | Landscape Actor reference | Ground đơn của level không partition |
| ExpectedMesh | Static Mesh | SM_TreeProxy đã audit |
| FixtureRevision | String | GFL-R01 hoặc revision mới |
| EvidenceLabel | String | Không rỗng, mã lần generation đã chốt |
| ExpectedAcceptedCount | Integer | N3 đọc từ Inspect cùng lần; là khai báo cần đối chiếu |
| bSourceManifestChecked | Boolean | Người dựng xác nhận đã khóa editing/nguồn; không phải bằng chứng engine |
| MaxInstances | Integer | 512 cố định trong fixture |
| MaxComponents | Integer | 8 cố định |
| BaseMeshRadius | Float | 100 cm, chỉ có ý nghĩa với mesh đúng revision |

Biến không cho bên ngoài sửa: bBusy, CaptureSerial, LastAttemptStatus, LastAttemptReason, LastCommittedReport và bHasReport. Không dùng biến Report vừa làm candidate vừa hiển thị kết quả đã chấp nhận.

ST_PlacementRow gồm ComponentOrdinal, InstanceIndex, WorldTransform, GroundHitActorName, bGroundRead, GroundZ, GroundUpZ, GapZ, dXY, RadiusAtScale, MarginToPath, RuleFlags. Giữ Reference component chỉ trong biến local của Capture; report lưu ordinal/text thuần để không giữ tài nguyên output sống hộ phép kiểm.

ST_PlacementReport gồm serial/revisions/label, DeclaredN3, ComponentCount, InstanceCount, Rows, ViolationCount, CaptureStatus, Unknowns và EvidenceKind. EvidenceKind luôn ghi “Editor instance inventory plus collision cross-check”, không đổi thành “PCG source-point proof”.

Bảng RuleFlags có thể là mảng String duy nhất các mã, tránh một Boolean khó diễn giải:

- POSITION_OUTSIDE_VOLUME.
- NON_UNIFORM_OR_SCALE_OUTSIDE.
- INSTANCE_NOT_UPRIGHT.
- PATH_CLEARANCE_FAIL.
- NO_GROUND hoặc FOREIGN_GROUND.
- GROUND_POSITION_MISMATCH.
- GROUND_SLOPE_NEEDS_REVIEW.
- GROUND_HEIGHT_NEEDS_REVIEW.

Các lỗi đọc dữ liệu không hợp lệ như transform không hữu hạn, Get Instance Transform=false hoặc count đổi giữa lượt là lỗi kỹ thuật toàn Capture. Không tạo row chứa số 0 giả rồi tiếp tục.

### 7.2. CapturePlacement: preflight và hàng rào ghi

Sự kiện Call In Editor gọi hàm CapturePlacement. Hàm không có Delay, timer hay node latent. Bắt đầu:

1. Nếu bBusy=true, LastAttemptStatus=REJECT và reason=BUSY; không đổi report đã commit, không tăng serial.
2. Kiểm GeneratedOwner/GroundRef/ExpectedMesh hợp lệ, cùng world Editor, chưa PIE; nếu đang Play thì từ chối vì artifact không định nghĩa capture khi thế giới đang chạy.
3. Kiểm FixtureRevision/EvidenceLabel không rỗng, bSourceManifestChecked=true, MaxInstances=512, MaxComponents=8, BaseMeshRadius=100 và ExpectedAcceptedCount trong [0,512]. DeclaredN3 trong Candidate/report là bản sao giá trị ExpectedAcceptedCount đã qua cổng này, không phải một biến cấu hình thứ hai.
4. Đọc component tree của GeneratedOwner bằng Get Components By Class với InstancedStaticMeshComponent. HISM là lớp dẫn xuất; không truy global mọi instance trong level.
5. Với mỗi component hợp lệ, đọc mesh/count. Mesh khác mà có instance là UNEXPECTED_MESH_COMPONENT, dừng; component rỗng có mesh khác có thể ghi chẩn đoán riêng nhưng không tính cây.
6. Giới hạn số component có mesh mục tiêu không vượt 8, tổng count không vượt 512. Tổng phải khớp ExpectedAcceptedCount. Count=0 chỉ được chấp nhận có điều kiện nếu N3 đã được đọc thật bằng 0; nó không chứng minh nguồn graph còn.
7. Nếu đạt, bBusy=true, tăng CaptureSerial, tạo Candidate local mới. Xóa mảng local, không xóa LastCommittedReport.

Không quét Actor theo label “PCG*”. Trong cấu hình partitioned, engine có thể đặt output lên owner khác; lúc đó artifact này phải từ chối/thiếu dữ liệu và được mở rộng có kiểm soát, không nới tìm kiếm để gom nhầm cây của graph khác. Đây là lý do giữ non-partitioned và một owner ở bài đầu.

Actor dùng Is Valid; mesh dùng validity/equality. Không resolve được world Editor thì dừng, không dùng world mặc định để thay.

### 7.3. Đọc transform theo world space

Với từng component đã chốt và index 0..Count-1:

- Gọi Get Instance Transform với World Space=true.
- Kiểm bool trả về trước Break Transform.
- Đọc Location, Rotation, Scale3D từ cùng giá trị transform đó.
- Kiểm số hữu hạn, scale dương; không dùng Abs(scale) để hợp thức hóa mirror.
- Lưu component/index như địa chỉ tạm của lần capture, không coi index là ID cây bền vững giữa regenerate.
- Tính dXY=abs(Location.Y).
- Kiểm position XY nằm trong bounds Volume đã chốt; allowance đọc số 0,1 cm chỉ để nhận sai khác số học trong report, không mở rộng policy trồng.
- Kiểm scale đồng nhất trong 0,0001 và mỗi trục thuộc [0,8;1,2] trong cùng dung sai đọc số.
- Tính InstanceUp từ rotation, kiểm Dot với world up ≥0,9999; nếu không, footprint của chính sách cần xem lại.
- RadiusAtScale=100×max(scale.X,scale.Y).
- MarginToPath=dXY-150-RadiusAtScale.

Với graph đúng và manifest mesh thật, phải có dXY>300 và MarginToPath>30 theo các giá trị thực, không chỉ tâm nằm ngoài dải đường render. Cờ PATH_CLEARANCE_FAIL bật nếu dXY≤300 hoặc MarginToPath≤30. Không làm tròn 300,004 thành 300 rồi đưa số đã làm tròn vào điều kiện; chỉ format khi hiển thị.

[GetInstanceTransform, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5) ghi rõ lựa chọn world space. Artifact dùng transform world để so với world Y và world height. Nếu bỏ cờ này, một Volume bị dịch có thể cho số local đẹp nhưng sai đường thật.

### 7.4. Cross-check ground mà không giả làm dữ liệu sampler

Mỗi instance dùng một Line Trace By Channel trên Visibility:

```text
Start = (InstanceX, InstanceY, 2000)
End   = (InstanceX, InstanceY, -1000)
TraceComplex = false
ActorsToIgnore = [AuditActor, GeneratedOwner]
IgnoreSelf = true

if no blocking hit:
    Row.bGroundRead = false
    add NO_GROUND
else if HitActor != GroundRef:
    Row.bGroundRead = false
    add FOREIGN_GROUND
else:
    Row.bGroundRead = true
    GroundZ = ImpactPoint.Z
    GroundUpZ = Dot(Normalize(ImpactNormal), WorldUp)
    GapZ = InstanceZ - GroundZ
```

Line trace phải kiểm đúng Actor ground. Tên ground lưu trong row để đọc, equality dùng reference thật lúc capture, không dùng string. Cây No Collision và không có sàn phủ nên ignore GeneratedOwner không được dùng làm cách che một output collision sai; collision descriptor vẫn phải được audit riêng.

Terrain thiết kế nằm trong [-100,680], do đó đoạn trace trên bao phủ fixture. Không tự tăng lên vô hạn vì thấy no hit; kiểm channel/source/hole trước. Trace trả bStartPenetrating hoặc normal không hữu hạn/không dùng được thì ghi GROUND_READ_INVALID và từ chối Capture kỹ thuật, không normalize vector zero.

GroundZ/collision normal không nhất thiết trùng từng bit với position/normal mà PCG sampler dùng. Bài đặt các ngưỡng **chẩn đoán**, không thay chính sách generation:

- |GapZ|>2 cm → GROUND_POSITION_MISMATCH.
- GroundUpZ<qMin-0,01 → GROUND_SLOPE_NEEDS_REVIEW.
- GroundZ ngoài [-2,502] → GROUND_HEIGHT_NEEDS_REVIEW.

Dung sai này giúp gọi đúng loại điều tra: collision mip, vị trí nguồn, normal hoặc graph. Không được nói điểm có dốc 25,8 độ “đạt policy 25” vì inspector cho tolerance. Muốn xác nhận policy tại nguồn phải trở lại S0/S1 của cùng lần generation. Đừng lấy normal của cây đã dựng thẳng thay GroundUpZ.

### 7.5. Đọc lại, commit và trạng thái có giới hạn

Sau vòng đọc, lặp lại component list/count và Get Instance Transform cho từng địa chỉ tạm. So reference component, mesh, count và transform với đầu lượt; dùng tolerance 0,0001 cm cho vị trí/scale quy đổi và quaternion tương đương qua hướng quay, không so dấu quaternion trực tiếp. Nếu có drift, Candidate bị loại, LastAttemptStatus=INVALID và reason=OUTPUT_CHANGED_DURING_CAPTURE.

Hai lượt đọc không khóa engine hoặc bảo đảm snapshot nguyên tử; người dựng phải ngừng editing/generation khi Capture.

Mọi đường thoát sau khi bBusy=true đi qua FinishAttempt(Status,Reason):

1. Ghi status/reason cùng serial.
2. Nếu lỗi kỹ thuật, không ghi Candidate vào LastCommittedReport; giữ report trước với nhãn lịch sử và bHasReport cũ.
3. Nếu đọc hoàn chỉnh, Candidate.InstanceCount bằng tổng thật, rows đủ, ViolationCount là số row có ít nhất một cờ; không đếm số cờ thành số cây.
4. CaptureStatus=CAPTURED_NO_LISTED_VIOLATION khi không có cờ; ngược lại CAPTURED_WITH_VIOLATIONS. Không dùng tên ALL_PCG_CORRECT.
5. Commit Candidate một lần vào LastCommittedReport, bHasReport=true.
6. bBusy=false trên mọi nhánh; Print String bật Print To Log một summary có EvidenceLabel/serial/status/count/reason.

ClearAudit chỉ khi !bBusy: xóa report/bHasReport và đặt status=CLEARED; không reset CaptureSerial, không xóa output PCG hoặc terrain. Actor không có Tick hay timer để dọn. Khi xóa công cụ, các instance do PCG quản lý vẫn thuộc PCG; công cụ không được Destroy GeneratedOwner trong EndPlay.

## 8. Dựng lại một lượt và đọc report đúng nghĩa

### 8.1. Thứ tự triển khai

1. Tạo map không World Partition, import heightmap và chốt vị trí ground. Audit ba vị trí nội thất: bãi thấp X=-5000, bãi trung X=-2000, sân cao X=1200; ghi world Z quan sát khi thực sự triển khai.
2. Tạo mesh proxy, chốt footprint/pivot và descriptor No Collision.
3. Tạo proof graph, nhập 12 hàng. Chỉ mở bước sau khi các tập ID và counts khớp oracle hoặc đã ghi rõ lỗi chưa giải quyết.
4. Tạo production graph không spawner trước. Inspect S0, tìm normal/height ở các vùng nội thất và kiểm bounds.
5. Thêm ba filter, nối output kiểm toán, đối chiếu cấu hình với proof. Ghi N0..N3 và reject cùng generation.
6. Thêm Transform Points và spawner. Kiểm không offset, absolute rotation/scale, uniform scale và một mesh.
7. Đợi generation thực kết thúc theo UI, chốt EvidenceLabel và không chỉnh nguồn khi kiểm.
8. Đặt BP_GardenPlacementAudit bên ngoài Volume, gán chính xác owner/ground/mesh. Nhập ExpectedAcceptedCount từ Inspect, chạy Capture.
9. Đối chiếu report với S3, ảnh world và collision settings. Tách lỗi đọc kỹ thuật khỏi row vi phạm.
10. Chạy các ca âm độc lập; phục hồi nguồn baseline trước ca kế. Không tích lũy lỗi để kiểm nhanh nhiều thứ một lúc.

Compile lỗi phải giữ thông báo/node/pin thực; không dùng tính tay điền kết quả runtime.

### 8.2. Hồ sơ cần giữ

```text
Fixture/Terrain/Mesh/GraphRevision, EngineVersion, MapName
PCGMode=EditorCPU_NonPartitioned
LandscapeTransform/Resolution/CollisionMip, VolumeWorldBounds
SamplerSettings/Seed, three selectors/ranges/inclusive flags
TransformSettings, SpawnerEntry/CollisionDescriptor
EvidenceLabel, GenerationObservedState
N0/N1/N2/N3, RejectSlope/RejectHeight/RejectPath
CaptureSerial/Status/Reason
RuntimeStatus=NOT RUN; Experience=NOT TESTED; Cost=NOT MEASURED
```

Giữ ảnh settings và dữ liệu có nhận dạng component/node/generation. SOURCE/EXPECTED tách khỏi OBSERVED. Công cụ không thu dữ liệu cá nhân; vòng thử với người dùng nếu có là nhiệm vụ riêng có đồng ý phù hợp.

### 8.3. Giới hạn kết luận

Proof đúng, counts bảo toàn và inventory khớp hỗ trợ chính cấu hình đã kiểm; chưa chứng minh mesh đẹp, walking tốt, packaged tương thích hay đạt ngân sách. Normal trace khác sampler cần điều tra nguồn/mip, không nới slope để hết cờ. Nếu đường đổi rộng400 cm, margin30 và radius 120 giữ nguyên thì ngưỡng tâm phải350 cm; đổi màu đường mà giữ filter300 là lỗi đồng bộ yêu cầu.

## 9. Nghiệm thu độc lập và kế hoạch so sánh

Mỗi ca dùng GFL-R01 baseline mới trừ khi setup ghi chuỗi. Với ca cố ý sửa graph/mesh, sao manifest trước, ghi revision thử và phục hồi baseline sau ca. Tất cả Observed dưới đây hiện là **NOT RUN**.

| Mã | Setup/thao tác độc lập | Expected cần đối chiếu |
|---|---|---|
| T01 | Import nguồn theo mục 4, kiểm layout/bounds | 127² đỉnh, 126 m mỗi cạnh, vùng thấp/trung/cao đúng phía |
| T02 | Chạy PG_FilterProof | Counts 12→10→8→5 và bốn tập seed khớp toàn bộ bảng |
| T03 | Proof đổi F_PathBand pin đi tiếp thành Inside | Ca phải phát hiện tập được giữ sai, không nghiệm thu bằng tổng cây |
| T04 | Proof tắt inclusive ở MaxHeight | F11 tại Z=500 đổi nhánh, phiếu biên phát hiện khác policy |
| T05 | Production chỉ sampler, Inspect các vùng nội thất | Có dữ liệu nguồn, vị trí/hướng phù hợp ground thực; chưa sinh cây |
| T06 | Production đầy đủ, cùng generation | Ba đẳng thức counts và hợp tập giữ/loại đúng |
| T07 | Dời Transform Points lên trước slope và bật upright | Ca phải phát hiện slope đang đọc hướng đã bị thay; không giữ cấu hình này |
| T08 | Baseline generate xong rồi Capture | Count khớp N3, row đủ, world transform và source ground được đọc |
| T09 | Sau filter thêm offset Y=-100 cm vào một bản graph thử | Kiểm path clearance/position trước–sau phát hiện nguy cơ, không gọi filter nguồn là đủ |
| T10 | Thay mesh bằng bản tán radius=160 nhưng giữ label cũ | Audit nguồn mesh phải chặn manifest; inspector không tự biết hình thật chỉ từ biến100 |
| T11 | Dịch Volume trong bản thử rồi đọc local thay world | Ca phải phân biệt hai hệ, bản world-space của inspector giữ hợp đồng |
| T12 | Đặt cube Block Visibility phía trên một pivot | Row FOREIGN_GROUND, không dùng Z của cube làm cao độ Landscape |
| T13 | Đổi ExpectedAcceptedCount sai một đơn vị | Preflight REJECT, report cũ còn nhãn lịch sử, không có candidate commit |
| T14 | Gán owner không có output và N3>0 | Count mismatch; không chụp ảnh cây ở owner khác để bù |
| T15 | Fixture thật có N3=0 sau policy thử có chủ ý | Chỉ nhận inventory rỗng có điều kiện khi nguồn/counts đã chứng minh, không báo nguồn đúng từ zero |
| T16 | MaxInstances bị đổi hoặc số output vượt 512 | Preflight REJECT, không đọc nửa tập rồi báo đạt |
| T17 | Giữ nguồn, seed, settings; cleanup/generate lại | Ghi và so tập theo dữ liệu; không dùng index instance làm ID bền vững |
| T18 | ClearAudit sau một Capture | Report công cụ bị xóa, cây/ground/PCG vẫn giữ; serial không lùi |
| T19 | Path màu đổi halfwidth200, filter vẫn300 | Review manifest phát hiện ngưỡng phải350; không nghiệm thu chỉ vì không thấy thân trên màu đường |
| T20 | Cùng output, thử trace collision mip khác trong revision riêng | Giữ mọi khác biệt cross-check; không sửa accepted source-point history theo normal mới |

PASS chỉ áp cho tiêu chí đã có bằng chứng. FAIL là quan sát trái hợp đồng. INCONCLUSIVE là đã có dữ liệu nhưng chưa phân biệt được nguyên nhân hoặc thiếu correspondence. NOT RUN là chưa chạy, không phải cách viết khác của PASS theo suy luận.

T17 cần so vị trí/rotation/scale theo nội dung và tolerance đã chốt, không index. Counts bằng nhau không chứng minh tập bằng nhau. Nếu lượng tử hóa vị trí làm key, phải phát hiện hai cây đụng key thay vì âm thầm gộp.

### 9.1. Cổng bàn giao theo loại kết luận

| Kết luận muốn nói | Bằng chứng tối thiểu | Không đủ thì nói gì |
|---|---|---|
| Policy được nối đúng | Proof ID/cổng và settings thật | “Đặc tả xong, proof chưa qua/chưa chạy” |
| Terrain được lấy mẫu đúng nguồn | Import manifest, S0 và ground/normal nội thất | “Nguồn hoặc phép đọc cần xác minh” |
| Điểm cuối đạt policy | S3/Reject từ cùng generation, không biến đổi trước lọc | “Chưa đủ correspondence giữa các stage” |
| Mesh không lấn dải bảo vệ theo mô hình | Footprint audit, scale/yaw, position sau Transform | “Chưa chứng minh footprint hoặc có vi phạm” |
| Inventory đọc hoàn chỉnh | Owner, component/count, getter bool, drift check và report | “Capture invalid hoặc chưa đọc hết” |
| Người dùng đi thoải mái | Vòng kiểm Character/trải nghiệm riêng | “Chưa kiểm trải nghiệm” |
| Đạt ngân sách | Đo thiết bị/build/cảnh cụ thể | “Chưa đo chi phí” |

Nếu chỉ bàn giao graph và oracle, hãy nói đúng như vậy. Không đổi status học liệu hoặc đánh dấu bản kiểm kỹ thuật thành chứng nhận chất lượng trải nghiệm của trò chơi.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể đối chiếu |
|---|---|---|
| Cây lên mọi sườn dù ngưỡng 25° | Rotation đã upright trước F_Slope, nên q không còn là normal nguồn và sườn bị nhận sai thành mặt thoải | Dời Transform Points sau ba filter; đọc cùng điểm ở S0/S1 và giữ proof |
| Không có cây nhưng báo lọc tốt | Sampler mất source/bounds hoặc graph còn lỗi, zero bị nhầm thành đạt | Kiểm S0/data sets và log trước; chỉ chấp nhận empty với bằng chứng nguồn và reject |
| Cây lọt vào lối đi | Nối Inside của F_PathBand vào spawner hoặc chỉ kiểm pivot so mép, khiến dải cấm bị giữ hoặc tán xâm lấn | Kiểm pin cuối và ngưỡng 300 từ width+radius+margin; dùng F06–F10 |
| Dời Landscape làm tập đổi khó hiểu | Policy dùng world Z nhưng người dựng nghĩ height local, nên cùng hình đất bị phân loại khác mà không giải thích được | Giữ mốc world hoặc đổi sang thuộc tính relative có revision; không vá từng vị trí |
| Cây đứng đúng nhưng cành lấn đường | Radius khai báo không bao mesh thật, pivot lệch hoặc scale đổi sau lọc làm chứng minh margin mất hiệu lực | Audit mesh/transform, tính lại CenterExclusion; không giảm density để che |
| Điểm sát biên đổi nhánh | Inclusive khác manifest hoặc số hiển thị đã làm tròn khiến quyết định biên không còn đúng policy | Kiểm flags và giá trị lưu, tách proof biên khỏi số format; không thêm epsilon ngầm |
| Counts khớp nhưng thiếu một loại lỗi | Chỉ kiểm tổng cuối, hai nhánh sai vô tình bù nhau nên tập cây sai vẫn được ký đạt | Đối chiếu ID/tập và từng đẳng thức; giữ first-failure classification rõ |
| Trace đọc mặt trang trí thay terrain | Vật khác Block Visibility nằm trên ray, source equality không được kiểm nên số mặt trang trí bị gán thành cao độ đất | Giữ FOREIGN_GROUND rồi sửa scene/channel theo revision; không dùng mặt ấy làm ground |
| Inspector báo no output dù viewport đầy cây | Owner sai hoặc partition/output ownership khác giả định làm inspector đọc một phạm vi không đại diện sản phẩm | Xác định chính component/owner thực, giữ phạm vi fixture; không quét mọi Actor để gom đủ |
| Capture có hàng0 giả nhưng tổng đúng | Bỏ qua bool Get Instance Transform hoặc trace invalid khiến số mặc định bị công bố như quan sát thật | Chặn lỗi kỹ thuật, không commit candidate; giữ report cũ có nhãn lịch sử |
| Chỉnh graph mà dùng report trước | Dữ liệu không có revision/generation chung, kết luận ghép hai thời điểm | Tạo EvidenceLabel mới, generate và capture lại; không sửa nhãn log cũ |
| Đường cong nhưng filter vẫn dùng trị tuyệt đối Y | Biểu diễn hình đổi mà hợp đồng khoảng cách chưa đổi, cây có thể lấn nhánh cong | Dừng nghiệm thu phần path; thiết kế phép khoảng cách mới và proof tương ứng |

Ảnh không phân biệt được height filter đúng, source thiếu hay output cũ đã cleanup; kiểm S0/reject trước khi gán nguyên nhân.

## 11. Chi phí và giới hạn mở rộng

Capture giới hạn 512 instance, hai lượt getter và tối đa 512 trace; đó là trần công việc, không cam kết Editor không khựng. Tăng mật độ, nhiều mesh, runtime generation hoặc partition đều cần vòng đo và ownership mới.

Nhiều mesh cần radius lớn nhất cho policy chung hoặc filter riêng từng nhóm; không lọc cho cây nhỏ rồi đổi thành cây lớn. Nếu dùng slope để biến đổi mỹ thuật, giữ điều kiện bắt buộc riêng, không biến nó thành xác suất.

Đường cong cần phép khoảng cách khác. Khoảng cách tới sampled points không tự bằng khoảng cách tới spline liên tục; phải giữ sai số và margin. Nhiều tầng đất/WP proxy cũng vượt giả định một GroundRef và một owner. Những nhánh ấy chưa được hỗ trợ chỉ vì Blueprint không báo lỗi.

## 12. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng, không cộng dồn thay đổi. Nộp phép tính/bảng quyết định trước khi mở lời giải. Các con số row dưới là dữ liệu dựng để luyện đọc, không phải log engine. Bài 1–2 đọc luật và biên; bài 3–4 phân loại sai khác; bài 5 tổng hợp quyết định bàn giao. Mỗi kết luận cần chỉ ra dữ kiện nào hỗ trợ nó và điều gì vẫn chưa được chứng minh.

### Bài 1 — Điểm nào qua đủ ba cổng?

Policy baseline. Ba row có (q, Z, Y):
- A=(0,95;200;450).
- B=(0,90;200;900).
- C=(0,99;600;900).

Với scale1,2 và radius gốc100, chỉ rõ cổng đầu tiên của mỗi row, dXY và margin của row được giữ. Không dùng việc B xa đường để bù thiếu slope.

### Bài 2 — Mở rộng đường mà giữ footprint

Đường đổi thành rộng400 cm, bán kính mesh gốc125 cm, scale tối đa1,2, margin muốn giữ40 cm. Tính dải tâm phải loại theo cùng lựa chọn biên đóng. Row Y=390 có được giữ không? Nếu màu đường đã đổi nhưng F_PathBand chưa đổi, ghi một nguy cơ và một bằng chứng cần thu.

### Bài 3 — Counts hợp lệ nhưng tập sai

Proof trả counts12→10→8→5 đúng. Tuy nhiên Accepted là {101,102,107,110,111}, RejectPath chứa109 thay cho107. Bạn có cho qua không? Nêu hai setting/pin cần kiểm và lý do tổng số không phát hiện lỗi.

### Bài 4 — Một report có hai loại vấn đề

S3 của generation G7 có N3=40. Capture A dùng ExpectedAcceptedCount=41. Sau đó sửa về 40 và Capture B đọc đủ 40 row, trong đó một row FOREIGN_GROUND do cube nằm phía trên ground. Mô tả status hợp lý của A/B, report nào được commit, dữ liệu nào phải giữ để không trộn lỗi kỹ thuật với vi phạm row.

### Bài 5 — Có đủ bằng chứng chốt khu vườn chưa?

Đội nhận có proof đúng, S3/settings cùng G8 và inventory không có cờ. MeshRevision trong phiếu là M01 nhưng viewport đã đổi tán sang M02 lớn hơn; chưa audit footprint M02, chưa thử đi hoặc đo frame. Viết quyết định bàn giao theo ba cột: kết luận còn được hỗ trợ, kết luận phải hoãn, bước tiếp theo ít thay đổi nhất. Với mỗi hàng, nêu evidence/revision cần nối lại; thêm thứ tự hai cổng hồi quy phải qua trước khi mở vòng quan sát người dùng. Không đề nghị sửa số radius khai báo chỉ để report xanh.

<details>
<summary>Đáp án và giải thích bài thực hành</summary>

**Bài 1.** A qua slope, height và path; d=450, radius=120 nên margin=450-150-120=180 cm. B bị RejectSlope vì0,90<0,906307787, dù height/path tốt. C qua slope nhưng RejectHeight vì600>500; Y không cứu được cao độ. Trong classification đầu tiên, C không được đếm thêm vào reject khác.

**Bài 2.** Halfwidth200, radius max125×1,2=150, margin40 nên CenterExclusion=390. Loại [-390,390], giữ bên ngoài nghiêm ngặt; Y=390 bị loại. Nếu vẫn dùng300, row Y=350 có thể được giữ dù footprint không còn margin cần thiết. Cần settings filter và dữ liệu sau transform cùng revision, không chỉ ảnh màu đường.

**Bài 3.** Không cho qua.107 ở đúng biên Y=300 phải bị loại,109 tại 301 phải giữ; counts đúng nhưng phân loại sai. Kiểm Inclusive/giá trị ngưỡng ở F_PathBand, pin Inside/Outside và dữ liệu row nguồn có bị sửa/đọc nhầm không. Trước khi quy lỗi engine, đối chiếu seed cùng position thật của đúng component proof.

**Bài 4.** A bị REJECT ở preflight COUNT_MISMATCH, không commit candidate hoặc tăng serial như một capture đã đọc. B có thể là CAPTURED_WITH_VIOLATIONS nếu mọi getter/drift check hoàn chỉnh; row ghi FOREIGN_GROUND, không điền Z của cube thành GroundZ. Commit B với nhãn G7 và report scope rõ, giữ attempt A riêng. B không xác nhận placement từ source-point tới ground đã đạt mọi cổng.

**Bài 5.** Proof/settings và correspondence point của G8 còn là bằng chứng cho chính cấu hình đã kiểm, nhưng footprint của M02 chưa được hỗ trợ; inventory dựa radius M01 không chứng minh tán mới. Hoãn kết luận không lấn đường, trải nghiệm và ngân sách. Đóng băng thay đổi, audit M02 rồi tính lại policy hoặc phục hồi M01; generate/capture lại theo manifest nhất quán. Sau đó tổ chức riêng walking/measurement nếu cần. Không sửa history G8 thành M02 và không tự điền NOT TESTED thành PASS. Một bảng đạt yêu cầu tách ít nhất ba hàng: policy/proof còn truy nguyên G8; footprint/placement M02 chưa đủ vì thiếu audit cùng revision; trải nghiệm/chi phí chưa được thực hiện. Hai cổng hồi quy đầu là nguồn mesh–policy có cận nhất quán, rồi generation–inventory cùng manifest; chỉ khi có bằng chứng phù hợp mới mở vòng Character/người dùng riêng. Phục hồi M01 là thay đổi ít nhất để kiểm lại baseline, không phải lý do xóa sự tồn tại của lần thử M02.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao lọc slope sau Absolute Rotation thường trả lời sai câu hỏi về đất?
2. world Z khác HeightAboveGarden ở đâu khi dịch Landscape?
3. Vì sao |Y| chỉ đúng với đường trong fixture, không phải mọi spline?
4. Một điểm Y=301 có chứng minh cây thật không lấn đường không?
5. Counts bằng nhau qua hai generation có chứng minh tập điểm giống nhau không?
6. Vì sao normal từ ground trace không thay được dữ liệu điểm trước Transform?
7. Capture hoàn chỉnh có row vi phạm khác Capture bị lỗi getter như thế nào?
8. Chưa chạy Unreal thì những phần nào được bàn giao, những phần nào phải giữ chưa xác nhận?

<details>
<summary>Đáp án tự kiểm tra có lý do</summary>

1. Rotation sau biến đổi mô tả hướng cây đã chọn; Up.Z không còn bảo toàn normal của sampler. Đặt filter trước, giữ bằng chứng stage nguồn.
2. world Z dịch cùng Actor; độ cao relative trừ một mốc cũng dịch cùng có thể giữ nguyên. Phải chọn hợp đồng trước và ghi mốc, không đổi cách hiểu khi thấy kết quả bất ngờ.
3. Mọi X nguồn nằm trong đoạn thẳng dài theo X ở Y=0, nên hình chiếu vuông góc hợp lệ và d=|Y|. Uốn đường hoặc điểm nằm ngoài đầu đoạn phá giả định đó.
4. Chỉ khi mesh/pivot/scale/yaw đúng giới hạn footprint và không dịch điểm sau lọc. Một con số tâm không tự kiểm hình tán thật hoặc animation.
5. Không. Có thể cùng số điểm nhưng khác vị trí, normal hay scale. Cần so tập theo nội dung với tolerance có lý do, không dựa index bền vững giả định.
6. Chúng có thể khác nguồn biểu diễn/mip/interpolation. Trace là cross-check collision, còn policy graph đọc dữ kiện point của generation. Khác biệt cần được điều tra chứ không tự ghi đè history.
7. Row vi phạm vẫn có thể được đọc đầy đủ, nên report được commit với trạng thái có vi phạm. Lỗi getter/drift khiến candidate kỹ thuật không tin cậy và không commit; report cũ phải mang nhãn lịch sử.
8. Có thể bàn giao đặc tả, mã tạo nguồn, graph recipe, oracle tính tay, manifest dự kiến và kế hoạch nghiệm thu. Import/generate/Blueprint/trace thực giữ NOT RUN; walking/readability NOT TESTED, hiệu năng NOT MEASURED.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi đúng ba điều kiện trước placement.
- [ ] Policy slope có hướng, qMin và ngưỡng độ tương ứng; không dùng abs normal.
- [ ] Cao độ có đơn vị cm, mốc world Z và inclusive rõ.
- [ ] Tuyến thẳng và miền X bảo vệ được phép dXY=|Y|.
- [ ] CenterExclusion có halfwidth, mesh radius sau max scale và margin.
- [ ] Heightmap/layout/transform/collision mip có revision và được audit thực khi triển khai.
- [ ] Proof giữ đủ 12 seed, counts và bốn tập hợp rời; không chỉ đếm accepted.
- [ ] Production không đổi rotation trước slope hoặc offset vị trí sau filter.
- [ ] Các output reject không nối vào spawner.
- [ ] Absolute rotation/scale, uniform scale và descriptor một mesh khớp manifest.
- [ ] N0..N3/reject thuộc cùng generation, đủ mọi point data set.
- [ ] Inspector đọc đúng owner/world space, kiểm bool/count/capacity và drift.
- [ ] Ground source equality và diagnostic tolerance không bị dùng để nới policy.
- [ ] Candidate/report cũ, attempt bị từ chối và kết quả có vi phạm được ghi khác nhau.
- [ ] Cleanup công cụ không xóa hoặc tái tạo output do PCG sở hữu.
- [ ] Mỗi cổng bàn giao nối đúng revision, generation và serial; không dùng proof thay nguồn production bị thiếu.
- [ ] BaseMeshRadius hiệu lực đúng 100 và DeclaredN3 chỉ sao từ ExpectedAcceptedCount đã kiểm.
- [ ] Các phần chưa chạy/quan sát/đo giữ đúng NOT RUN/NOT TESTED/NOT MEASURED.

## 15. Tài liệu tham khảo

- [PCG Overview, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-overview?application_version=5.6): point/selector, sampler và Inspect.
- [PCG Node Reference, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6): sampler/filter/spawner.
- [Attribute Filter Range, UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/UPCGAttributeFilteringRangeSetti-?application_version=5.5): selector và threshold.
- [Threshold Settings, UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGAttributeFilterThresholdSettings?application_version=5.5): inclusive/hằng số; không yêu cầu chạy Python API.
- [Transform Points, UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGTransformPointsSettings?application_version=5.5): absolute rotation/scale.
- [Landscape Technical Guide, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/landscape-technical-guide-in-unreal-engine?application_version=5.6): quad/heightmap/thang Z.
- [GetInstanceTransform, UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5): bool và world space.

Tài liệu Epic không phải bằng chứng artifact đã chạy. Engine khác phiên bản cần kiểm node/pin/type bằng proof và manifest mới; không sửa nhãn phiên bản trên hồ sơ cũ để tuyên bố tương thích.
