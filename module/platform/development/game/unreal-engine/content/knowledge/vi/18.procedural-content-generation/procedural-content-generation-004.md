# Chọn mẫu cây và biến đổi kích thước theo trọng số với seed có thể tái hiện

> **Trọng tâm:** Một khu vườn ảo có ba mẫu cây không nên được đánh giá chỉ bằng ảnh “trông đủ ngẫu nhiên”. Cần giải thích mẫu nào được phép xuất hiện, trọng số có nghĩa gì, kích thước được biến đổi ở đâu và điều kiện nào phải giữ nguyên để có thể đối chiếu hai lần Generate.
>
> **Nguyên tắc cốt lõi:** Tách luật lựa chọn, chuỗi giả ngẫu nhiên, biến đổi hình học và bằng chứng đầu ra. Trọng số là thiên hướng chọn chứ không phải hạn ngạch; seed là một phần cấu hình tái hiện chứ không phải bản sao toàn bộ thế giới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển yêu cầu mỹ thuật thành danh mục mesh, trọng số và miền scale có thể kiểm kê.
- Tính tỷ lệ lựa chọn từ trọng số mà không biến số kỳ vọng thành số lượng bắt buộc của một lượt.
- Dựng PCG Graph với một tập điểm cố định, một bước biến đổi và một Static Mesh Spawner dùng weighted selector.
- Giữ cây thẳng, thay yaw và scale đồng đều mà không kéo gốc cây khỏi vị trí đã chốt.
- Lập manifest gồm seed, graph, phiên bản, thứ tự entry và nguồn mesh để so hai lần sinh.
- Dựng công cụ Blueprint đọc instance có giới hạn, ánh xạ theo ô thay vì dựa vào thứ tự component.
- Phân biệt kiểm tái hiện cùng cấu hình với quan sát tần suất qua nhiều cấu hình seed.

Bài thuộc chương **Sinh môi trường với PCG** trong module Unreal Engine với Blueprint và C++. Sản phẩm là cây trang trí cách điệu trong khu vườn bảo tàng ảo, không phải mô phỏng sinh trưởng hay chỉ dẫn bố trí cây ngoài đời. Chọn Editor PCG chạy CPU để quan sát rõ các bước; không dùng GPU, hierarchical generation, mạng hay streaming trong fixture.

**Giới hạn xác nhận:** Nội dung cung cấp đặc tả để dựng lại. Chưa tạo project, sinh instance trong Unreal, biên dịch Blueprint, chạy PIE, đóng gói hoặc đo chi phí. Tất cả hàng thực nghiệm ban đầu là **NOT RUN**. Phép tính dưới đây là oracle từ dữ kiện được thiết kế, không phải log của engine.

## 1. Bối cảnh: “cây thấp nhiều hơn” cần được viết thành luật

Người phụ trách muốn nhiều cây tròn thấp, một ít cây tán hẹp và hiếm hơn là cây tán rộng. Chúng không có collision với người dùng và không giữ vai trò trong luật tương tác. Người dựng cần thử các tỷ lệ nhưng vẫn quay về được cấu hình đã chọn.

Có bốn câu hỏi: trong một vị trí hợp lệ mesh nào được chọn; mesh được quay/phóng theo quy tắc nào; tổng vị trí có đổi khi đổi tỷ lệ không; và hai ảnh khác nhau vì thay đổi được yêu cầu hay vì sai khác chưa giải thích được?

Bài khóa vị trí trên lưới để không nhập việc phân bố điểm vào việc chọn mesh. Một khu vườn production có thể cần địa hình, spline và exclusion; chúng là đầu vào riêng cần kiểm trước khi tích hợp. Không thêm Surface Sampler giữa quá trình đối chứng rồi vẫn gọi hai lượt là cùng cấu hình.

**Đầu ra bàn giao:** level thử, ba Static Mesh nguồn, PCG Graph, PCG Volume, Actor Blueprint đọc inventory, hai snapshot cùng cấu hình so theo CellId, hồ sơ các ca đổi một yếu tố và giới hạn về hình ảnh/tần suất/chi phí.

## 2. Mô hình tư duy: điểm, mesh, transform và seed

### 2.1. Điểm không phải cây

PCG Point giữ dữ liệu cho node xử lý; nó chưa phải Actor cây. Graph có thể tạo 120 điểm nhưng không đủ instance vì nguồn thiếu hoặc nhánh không chạy. Ngược lại, instance cũ chưa dọn làm ảnh dày dù tập điểm mới vẫn chỉ có 120 phần tử.

| Lớp | Câu hỏi | Bằng chứng |
|---|---|---|
| Point Data | Những vị trí và transform nào trước spawner? | Inspect đúng node và Debug Object |
| Lựa chọn | Mesh nào được phép, theo entry nào? | Mesh Entries và manifest |
| Instance | Những bản sao nào thực sự có ở đầu ra? | Inventory cùng snapshot |

Không suy số cây từ số dòng component: một mesh có thể được gom thành nhiều ISM theo descriptor. Cần cộng instance trong phạm vi khai báo, không áp “ba mesh thì đúng ba component”.

### 2.2. Trọng số không phải phần trăm nhập trực tiếp

Ba entry trọng số dương 6, 3, 1 có tổng 10, tỷ lệ danh nghĩa 0,6; 0,3; 0,1. Với 120 lựa chọn theo luật ấy, số kỳ vọng là 72; 36; 12.

“Có kỳ vọng 72” khác “phải đúng 72”. Một lượt có 75,31,14 không tự chứng minh selector sai. Cần biết tập điểm, bộ lọc, instance thiếu và cấu hình thực. Không sửa weight nhiều lần tới khi seed 17 cho đúng 72/36/12 rồi gọi đó là kiểm xác suất.

Nếu sản phẩm cần đúng 72 ô A,36 ô B,12 ô C, dùng phân bổ hạn ngạch với danh sách ô rõ ràng. Weighted selector trong bài không được dùng để hứa yêu cầu ấy. Cũng không dùng tỷ lệ màu nhìn bằng mắt để chứng minh tỷ lệ chọn: tán C lớn có thể chiếm nhiều pixel dù ít instance.

### 2.3. Transform là hợp đồng hình học

Mesh có hệ local; point có transform; instance có transform trong world. Scale có thể đến từ nguồn chưa bake, Actor, component và point. Nếu mọi nơi cùng “chỉnh nhẹ”, số 1,2 không còn nói rõ đang nhân với gì.

Fixture yêu cầu mesh pivot ở đáy giữa thân, kích thước bake vào nguồn; Volume/component identity; point nằm đúng ô; chỉ Vary áp yaw/scale; descriptor không áp biến đổi phụ. Đây là cách cô lập câu hỏi, không phải quy định mọi PCG phải ở world origin.

### 2.4. Seed không phải lời hứa xuyên phiên bản

Cùng seed nhưng graph đổi, thứ tự entry đổi, nguồn mesh đổi, phiên bản plugin đổi hoặc tập điểm khác thì không còn cùng phép thử. Có seed ở component, ở node và trong dữ liệu điểm. Ghi tất cả giá trị có hiệu lực, không chỉ chụp một ô Seed.

## 3. Quy trình: khóa cấu hình trước, đọc kết quả sau

```mermaid
flowchart TD
    A[Chốt câu hỏi] --> B[Audit mesh nguồn]
    B --> C[Khóa lưới 120 ô]
    C --> D[Kiểm transform và seed]
    D --> E[Kiểm entry và trọng số]
    E --> F[Generate Editor]
    F --> G[Inspect Point Data]
    G --> H[Capture inventory hữu hạn]
    H --> I{Đủ ô và đúng hình học?}
    I -->|Không| J[Giữ CaptureInvalid]
    I -->|Có| K[Commit snapshot theo CellId]
    K --> L{Câu hỏi đối chiếu?}
    L -->|Cùng cấu hình| M[Cleanup Generate độc lập]
    M --> N[Capture thứ hai]
    N --> O[So từng ô và transform]
    L -->|Đổi đầu vào| P[Manifest và ca mới]
    P --> Q[Đọc sai khác mô tả]
    O --> R[Bàn giao và giới hạn]
    Q --> R
    J --> R
```

Cổng hình học đi trước nhận xét tần suất. Chỉ đọc được 119 instance thì tỷ lệ A/B/C không thay việc tìm ô thiếu. Giữ cả ca không hợp lệ, không bỏ âm thầm vì làm tỷ lệ xấu.

Dùng NOT RUN khi chưa thực hiện; PASS khi có bằng chứng đúng tiêu chí; FAIL khi quan sát trái hợp đồng; INCONCLUSIVE khi dữ liệu chưa phân biệt được giả thuyết. 

## 4. Sản phẩm mẫu: Museum Weighted Grove Lab

### 4.1. Danh mục nguồn và trách nhiệm

| Asset / đối tượng | Vai trò |
|---|---|
| L_WeightedGroveLab | Level riêng, một fixture, không PCG khác |
| SM_TreeRound | A: thấp, tán tròn |
| SM_TreeSlim | B: tán hẹp, cao vừa |
| SM_TreeWide | C: tán rộng |
| PCG_WeightedGrove | Grid, Vary, weighted spawner |
| PCGV_WeightedGrove | Volume duy nhất |
| BP_GroveInventory | Đọc ISM thuộc đúng Volume |
| M_GroveProxy | Material không WPO |
| Floor_Grove | Sàn phẳng không làm đầu vào sampler |

### 4.2. Nguồn mesh có thể kiểm kê

Dùng Modeling Mode hoặc DCC tạo proxy thân/tán đơn giản rồi lưu ba Static Mesh riêng. Sau bake, audit:

| ID | Asset | Chiều cao | Cận bán kính XY quanh pivot | Ý đồ |
|---|---|---:|---:|---|
| A | SM_TreeRound | 180 cm | 60 cm | Nhiều, thấp |
| B | SM_TreeSlim | 240 cm | 90 cm | Trung gian |
| C | SM_TreeWide | 280 cm | 100 cm | Ít, rộng |

Bán kính phải bao mọi vertex theo XY, không phải radius collision hoặc chỉ nửa một cạnh AABB. Nguồn min Z=0, pivot XY=(0,0). Không dựng được đúng cận thì sửa mesh hoặc manifest, không sửa con số sau khi thấy output.

Mỗi mesh một material, không animation/WPO/gió. Tắt Nanite trong fixture để giảm cơ chế thay hình, không suy Nanite không phù hợp cho cây. Cây No Collision và không ảnh hưởng navigation; đây là đồ trang trí. Nếu thêm người dùng, kiểm sàn/lối đi riêng.

### 4.3. Không gian, lưới và lối quan sát

Đơn vị cm, origin tâm vườn. Sàn X±2600, Y±2200, mặt Z=0. Volume vị trí/rotation=(0,0,0), scale=(1,1,1), bounds đủ X±2600, Y±2200, Z±600.

Grid Extents=(2400,2000,0), Cell Size=(400,400,400), Point Position=Cell Centers, coordinate local của component identity. Lưới hai chiều dự kiến 12 cột/10 hàng:

```text
i = 0..11; j = 0..9
X(i) = -2200 + 400*i
Y(j) = -1800 + 400*j
Z = 0
CellId = j*12 + i
```

Inspect Grid_Source trước khi nối spawner. Chỉ tiếp tục khi count, bốn góc và bước lưới đúng. Nếu engine hiện tại đặt extents/plane khác, dừng, đối chiếu schema đúng bản và ghi cấu hình hiệu lực; inspector không được tự đổi ExpectedCount theo output.

Dải quan sát ở Y từ -2200 tới -2000. Scale tối đa 1,2, cận radius lớn nhất 100 cho footprint radius ≤120. Hàng gần đường có Y=-1800 nên mép thấp nhất -1920, cách đường ít nhất 80 cm. Đây là số học fixture, không chứng nhận tiếp cận ngoài đời.

Tâm kề cách 400; tổng hai radius lớn nhất 240 nên hở ít nhất 160 cm. Không dùng Self Pruning vì sẽ đổi tập 120 ô. Nếu thêm nó, đó là cấu hình khác.

### 4.4. Profile, seed và miền transform

| Trường | Baseline WG-R01 |
|---|---|
| ProfileName | RoundHeavy |
| Entry order | A, B, C |
| Weights | 6,3,1 |
| Component Seed | 17 |
| Grid node seed nếu UI có | 11, ghi rõ có hiệu lực hay không |
| Vary Seed | 101 |
| Spawner Seed | 202 |
| Offset min/max | (0,0,0) |
| Rotation min/max | Pitch0, Roll0, Yaw -180..180 độ |
| Absolute Rotation | true |
| Scale min/max | (0.8,0.8,0.8)..(1.2,1.2,1.2) |
| Absolute Scale / Uniform Scale | true / true |
| Apply to Attribute | false, sửa point transform |
| Recompute Seed ở Vary | false |
| Partition/GPU/runtime generation | Không dùng |

Property Seed có mặt nhưng node không dùng thì không được nói nó điều khiển output. Ghi giá trị và vai trò, kiểm settings/API đúng bản.

Profile phụ WideHeavy giữ A/B/C với weights2,3,5. OnlyA chỉ có một entry A, weight1. Baseline không có entry trùng asset; không dùng weight âm hoặc tổngzero để “tắt”. Muốn tắt vườn thì Cleanup, không đưa selector vào đầu vào bài chưa hỗ trợ.

### 4.5. Vì sao chọn thiết kế này?

| Quyết định | Lý do | Đánh đổi |
|---|---|---|
| Lưới cố định | Đổi mesh không lẫn đổi vị trí | Không phải bố cục thiên nhiên production |
| Mesh có cận footprint | Kiểm scale và đường bằng tính toán | Phải audit nguồn |
| Một Vary trước spawner | Một nơi áp yaw/scale | Mọi family cùng miền scale |
| Một entry/một mesh | Count family có nghĩa rõ | Chưa dạy category/material variants |
| Manifest seed và nguồn | Có đường tái hiện | Cần giữ revision |
| So theo CellId | Không dựa thứ tự component | Chỉ dùng trên lưới này |
| Inspector chỉ đọc | Không sửa mẫu để làm đạt | Phải sửa nguồn rồi sinh lại |

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–10 triển khai cùng một Museum Weighted Grove Lab: audit nguồn → khóa grid/Vary/entries → Generate → Inspect → Capture → Generate độc lập → Compare → đọc tần suất có giới hạn. Đầu vào bàn giao là ba mesh đã kiểm cận, WG-R01, một manifest có cấu hình hiệu lực và đúng target; đầu ra là graph hoàn chỉnh, inspector chỉ đọc, snapshot/report cùng hồ sơ từng ca. Một ảnh vườn chưa thay được đường dựng ấy.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Ba asset/revision, pivot, radius và target identity cùng manifest | Sửa nguồn trước ca mới; path cũ không chứng nhận nội dung mesh chưa đổi |
| Điểm và luật | Đúng Debug Object, grid đủ ô, Vary đúng flags, entries/weights/seed hiệu lực | Dừng trước diễn giải histogram; không đổi ExpectedCells để khớp output |
| Sinh và đọc | Một Generate đã được người dựng kiểm trạng thái, capture đúng owner và hai pass có provenance | Giữ CaptureInvalid khi getter/coverage/drift lỗi; không bỏ phần dư hay điền transform default |
| Chấp nhận snapshot | Candidate đủ 120 ô, đúng family/footprint, slot chỉ usable sau commit | Giữ dữ kiện cũ là lịch sử unusable khi capture mới lỗi; không lấy count bù ô thiếu |
| Đối chứng | CaptureSerial khác, manifest bằng theo luật và hai lần sinh độc lập cho GenerateRepeat | Tách CONFIG_DIFFERENT khỏi sai khác cùng hợp đồng; hai lần đọc tại chỗ chưa kiểm sinh lặp |
| Kết luận và chuyển giao | Report/ca/revision, limits và cleanup được giữ cùng loại bằng chứng | Chưa chạy giữ NOT RUN; hình ảnh, tần suất và chi phí không ký thay nhau |

Bảy quyết định ở mục 4.5 cần dấu vết cụ thể: lưới qua coverage; cận mesh qua audit; một Vary qua transform trung gian; entry qua mapping family; manifest qua SameConfiguration; CellId qua tập sai khác; và inspector chỉ đọc qua đường không có setter. Đánh đổi được chấp nhận cho fixture nhỏ, không tự thành chuẩn cho mọi vườn production.

**Ngoại lệ cần bàn giao rõ:** CaptureB mới có 119 row hợp lệ rồi getter cuối thất bại. SlotB cũ không được quay lại usable; giữ serial mới, component/index và reason, CompareRejected cho tới capture mới đạt. Nếu hồ sơ chỉ có ảnh histogram cũ thì chưa xác nhận ý định đối chứng vừa yêu cầu. Người nhận cần lần theo được từng kết luận từ nguồn tới report, không tự sửa count hoặc đổi seed để làm bảng đẹp.

## 5. Dựng graph: mọi nguồn ngẫu nhiên đều có tên

### 5.1. Môi trường trước khi thêm node

Tạo level riêng theo manifest, bật plugin PCG rồi khởi động lại nếu Editor yêu cầu. Ghi phiên bản engine đầy đủ và plugin tương ứng. Không suy phiên bản từ trang tài liệu mặc định; bài đối chiếu schema PCG 5.6 và các getter Blueprint 5.5, còn máy người học có thể khác.

Đặt đúng một PCG Volume, gán PCG_WeightedGrove. Dùng graph CPU, không partitioned, không tự Generate lúc chạy. Không thêm Create Target Actor và không đặt PCG khác trong level. Mục đích là output ISM thuộc một owner có thể kiểm kê. Nếu bản engine đặt output trên owner khác, giữ OWNERSHIP_UNSUPPORTED và điều chỉnh manifest/quy trình có chủ đích; không cho công cụ quét toàn world để tìm đủ 120 cây.

Trước lần Generate đầu, lưu level, graph và ba mesh. Chụp cấu hình Volume, component seed và transform. Ghi GraphRevision=WG-G01, MeshRevision=WG-M01, FixtureRevision=WG-R01. Đây là nhãn do người dựng quản lý, không phải hash tự động chứng minh file không đổi.

Trên Volume không đặt cây tay, ISM thử hoặc instance trang trí khác. Floor, Camera quan sát và BP_GroveInventory là Actor riêng. Cảnh nhỏ, tĩnh giúp biết “tất cả instance thuộc Volume” là tập nào; một inspector như vậy chưa đủ tổng quát cho world có nhiều hệ sinh.

### 5.2. Grid_Source: khóa tập địa chỉ

Thêm Create Points Grid, đổi tên node Grid_Source. Nhập extents/cell/space theo mục 4.3, đặt Point Position là Cell Centers. Tắt cull ngoài Volume trong fixture vì bounds đã khai báo đủ rộng; ghi giá trị ấy vào manifest. Không dùng Cell Corners, vì đó là một tập tọa độ khác.

Set Points Bounds chọnfalse cho miền điểm nhỏ mặc định của node; bài không dùng bounds ấy để chứng minh khoảng cách mesh. Không thêm density filter, culling ngẫu nhiên hoặc pruning. Chọn đúng PCG component ở Debug Object, Generate rồi Inspect output:

- Count=120 là oracle của grid đã chốt.
- X có12 giá trị từ -2200 tới2200, Y có10 giá trị từ -1800 tới1800.
- Z=0 trong dung sai nguồn.
- Scale đầu vào=(1,1,1).
- Không có hai điểm trùng vị trí.

Điểm hiển thị bằng debug cube có thể có kích thước riêng. Không đo “cây cao” bằng debug cube. Muốn audit footprint của mesh, trở về nguồn mục 4.2 và transform instance.

Tài liệu [PCGCreatePointsGridSettings, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGCreatePointsGridSettings?application_version=5.6) giúp tra tên trường coordinate space, cell size, grid extents và point position. Bài dùng schema làm tham chiếu; không yêu cầu chạy Python hay tự ghi dữ liệu bằng script.

### 5.3. Vary: biến đổi ở một nơi

Nối Grid_Source vào Transform Points, đặt tên Vary. Cấu hình theo mục 4.4. Giữ OffsetMin=OffsetMax=zero. Bài không đổi vị trí, vì CellId cần được khôi phục bằng tọa độ.

Rotation đặt tuyệt đối để cây thẳng: Pitch và Roll đềuzero, Yaw biến thiên -180..180. Đọc nhãn từng field, đừng dựa vào thứ tự vector hiển thị nếu phiên bản biểu diễn Rotator khác. Chỉ quay quanh trục đứng. Nguồn mesh cũng phải có hướng đứng đúng để rotation này có ý nghĩa.

Scale đặt tuyệt đối và Uniform Scale=true, min 0,8/max 1,2. Điền ba thành phần min/max giống nhau để bảng dễ đọc, đồng thời biết schema nêu Uniform Scale dùng thành phầnX làm miền chung. Nếu X/Y/Z có giá trị mâu thuẫn, sửa nguồn thay vì giải thích bằng mắt.

Apply to Attribute=false vì cần thay transform của point. Nếu bật và nhập một attribute khác, output point transform có thể không thay như dự kiến. Không thêm attribute biến đổi phụ mà spawner không đọc.

Recompute Seed=false trong baseline. Lựa chọn này giữ tách biệt việc thay rotation/scale khỏi một yêu cầu chủ động tính seed theo vị trí mới. Nó không có nghĩa spawner không dùng seed; cũng không bảo đảm mesh selection và scale độc lập thống kê. Bài không suy tương quan giữa hai kết quả từ tên hai seed.

Dùng [PCGTransformPointsSettings, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGTransformPointsSettings?application_version=5.6) để đối chiếu Absolute Rotation/Scale, Uniform Scale và Recompute Seed. Nếu phiên bản thêm GPU hoặc chế độ mới, giữ chúng ngoài baseline. Không để một setting chưa ghi hiệu lực vì “mặc định chắc giống”.

Inspect sau Vary và kiểm trước khi spawn: số điểm giữ120; vị trí vẫn khớp lưới; scale đồng đều và trong miền; vector Up vẫn gần(0,0,1). Một transform tốt ở một ô không thay kiểm đủ tập nếu định kết luận toàn bộ cây đạt.

### 5.4. SpawnWeighted: ba entry, một bảng luật

Thêm Static Mesh Spawner tên SpawnWeighted, nối output Vary vào input của nó. Chọn Mesh Selector Type tương ứng PCG Mesh Selector Weighted, không chọn By Attribute hoặc Weighted By Category. Thêm ba Mesh Entries theo thứ tựA, B, C; trong Descriptor của từng entry gán đúng mesh.

Nhập Weight6,3,1. Weight là số nguyên trong fixture; mọi giá trị phải dương và tổng không quá1.000.000 để công cụ kiểm không gặp đầu vào quá lớn không cần thiết. Ràng buộc tổng này của bài, không phải giới hạn được khẳng định của engine.

Descriptor giữ cùng material nguồn, No Collision, không override theo attribute, không tạo mesh thay thế hoặc custom component class. Không bật tùy chọn có thể đổi loại output mà chưa cập nhật inspector. Nối output SpawnWeighted tới Output để có đường dữ liệu rõ; giữ node Grid_Source và Vary để inspect trung gian.

```text
Grid_Source -> Vary -> SpawnWeighted -> Output
                 |
                 +--- Inspect transform trước khi chọn mesh
```

Tài liệu [PCGMeshSelectorWeighted, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGMeshSelectorWeighted?application_version=5.6) và [PCGMeshSelectorWeightedEntry, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGMeshSelectorWeightedEntry?application_version=5.6) xác định selector có mảng entry và entry giữ descriptor/weight. Spawner có thể gom các instance cùng descriptor. Vì vậy entry index không phải instance index, component index cũng không phải số ngẫu nhiên. Chỉ dùng CellId để so logic sản phẩm sau khi inventory qua cổng.

### 5.5. Generate, Cleanup và ảnh chụp không có thời gian ngầm

Nhấn Generate thủ công trong Editor, chờ tác vụ của graph kết thúc và xem lỗi/cảnh báo. Không dùng Delay cố định rồi coi hết hai giây nghĩa là chắc xong. Capture chỉ chạy khi người dựng đã xác nhận graph không đang sinh hoặc cleanup. Thêm bGenerationQuiescent trong manifest là lời xác nhận nguồn của người vận hành, không phải getter bí mật đã chứng minh mọi tác vụ.

Khi kiểm tái hiện, cần một lần Cleanup và Generate độc lập với cùng cấu hình, không chỉ Capture hai lần trên output chưa đổi. Hai lần đọc cùng component chỉ kiểm ổn định đọc tại chỗ, không kiểm tác vụ sinh lặp.

Cleanup do nút PCG của Volume thực hiện, không phải inspector. Sau Cleanup, inventory có thể rỗng nhưng điều đó không chứng minh bộ nhớ asset/GPU đã được giải phóng. Chưa có profiling thì MemoryStatus=NOT MEASURED.

## 6. Manifest và schema của công cụ đọc

### 6.1. Manifest trước mỗi lần Capture

Tạo Struct ST_GroveManifest chứa các trường dữ liệu thuần:

| Nhóm | Trường |
|---|---|
| Môi trường | EngineVersion, PlatformLabel, MapRevision, PluginRevision |
| Nguồn | FixtureRevision, GraphRevision, MeshRevision |
| Chính sách | ProfileName, EntryIds theo thứ tự, Weights theo thứ tự |
| Seed | ComponentSeed, GridSeedLabel, VarySeed, SpawnerSeed |
| Transform | ScaleMin, ScaleMax, bUniform, bAbsoluteRotation, bAbsoluteScale, bRecomputeSeed |
| Phạm vi | TargetActorPath, TargetTransformExpected, ExpectedCells=120 |
| Chứng cứ | ConfigEvidenceId, bSourceAudited, bGenerationQuiescent |

Không lưu ParticipantId, camera người thật hoặc dữ liệu ngoài project. Nhãn EngineVersion phải lấy từ môi trường người dựng. Các String về revision cần phiếu/ảnh/diff nguồn hỗ trợ; inspector không giả đọc nội dung graph chỉ từ String.

BP_GroveInventory giữ TargetVolume là Actor reference gán trong Editor và ba ExpectedMesh là Static Mesh reference. Đây là reference vào nguồn phục vụ đọc; không giữ component sinh ra trong snapshot lâu dài.

Preflight manifest kiểm danh mục không rỗng; ba asset khác nhau; EntryIds khác nhau; trọng số đúng profile và dương; seed nằm trong kiểu Int của engine; scale min>0, min≤max≤1,2; giới hạn 120/capacity được chốt. Ngoài profile chuẩn phải có ManifestRevision mới, không tự suy ratio từ ảnh.

Nếu muốn thử OnlyA, schema vẫn giữ danh mục ba asset biết trước nhưng EntryIds active chỉ [A], Weights [1]. Policy validation biết profile ấy chỉ được sinh A; hai asset B, C không bị xóa khỏi nguồn để tạo cảm giác “chắc chắn không có”.

### 6.2. Các Struct cần tạo

ST_GroveRow lưu CellId, FamilyId, MeshPath, LocationWorld, RotationWorld, ScaleWorld, RadiusBound. Nó không lưu ComponentReference hoặc InstanceIndex như định danh ổn định. ComponentPath và Index chỉ có thể nằm trong phần provenance tạm của lần đọc để truy lỗi.

ST_GroveComponentRead lưu ComponentRef tạm, PathBefore, MeshBefore, CountBefore, ComponentTransformBefore. Chỉ dùng trong hàm ReadCandidate. Khi hàm kết thúc, không copy array này vào SlotA/SlotB.

ST_GroveSnapshot gồm bUsable, CaptureSerial, Manifest, RowsByCell, CountA/B/C, MinScale/MaxScale, MaxUniformError, MaxUprightError, ReadStatus, Reason, CaptureEvidenceId. RowsByCell là mảng 120 phần tử, truy cập bằng CellId và có mảng Seen tương ứng để không nhầm phần tử default với dữ liệu.

ST_GroveCompare có CompareSerial, Outcome, Reason, ChangedFamilyCells, ChangedTransformCells, MaxPositionDelta, MaxScaleDelta, MaxUpDelta, MaxForwardDelta, HistogramA, HistogramB. Kết quả không gộp “nhìn đẹp” và “same configuration”; các trường VisualReview, CostStatus giữ nhãn riêng.

### 6.3. State của Actor đọc

BP_GroveInventory chỉ cần SceneRoot, không Tick/collision và không sinh dữ liệu trong BeginPlay. Đường BeginPlay chỉ đặt bClosed=true để vô hiệu nút nghiệm thu trong phiên Play; công cụ của bài được dùng ở Editor world, không khi PIE/SIE đang chạy. Tạo biến bBusy=false, bClosed=false, CaptureSerial=0, CompareSerial=0, SlotA/SlotB, LastAttemptStatus và LastCompare.

Các function không input được bật Call in Editor: CaptureA, CaptureB, CompareSameConfig, ClearSnapshots, CloseInspector. Vì nút Details không hiện cho function có input, wrapper A/B gọi CaptureSlot nội bộ với Enum Slot=A/B. Dùng Actor Blueprint bình thường đặt vào level, không dựa vào một Editor Utility class không có nút như mong muốn.

Đây là cách sử dụng được mô tả trong [Calling Blueprints in the Editor, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/calling-blueprints-in-the-unreal-editor?application_version=5.6). Công cụ không thao tác Content Browser và không cần quyền ghi asset. Một nút hiển thị không có nghĩa logic đã được dựng đúng hoặc đã được kiểm thử.

ClearSnapshots từ chối khi Busy/Closed; nếu được nhận, đặt cả hai slot unusable, clear Rows và LastCompare, giữ counters để serial không bị tái sử dụng. Nó không đọc hoặc sửa target.

CloseInspector là đóng phiên đọc: đặt bClosed=true, clear snapshot/ref nguồn do nó giữ, ngăn các lần capture tiếp theo. Muốn mở lại, tạo instance inspector mới hoặc dựng ResetInspector có hợp đồng riêng; bài không tự hồi sinh nguồn. Không gọi DestroyActor lên TargetVolume, không Cleanup từ đường Close.

### 6.4. Cổng trạng thái và báo lỗi

| Status | Nghĩa |
|---|---|
| CaptureAccepted | Một yêu cầu qua preflight, đang đọc candidate |
| CaptureValid | Đủ điều kiện commit snapshot |
| CaptureInvalid | Đã bắt đầu nhưng dữ kiện không đạt |
| CaptureRejected | Chưa bắt đầu vì Busy/Closed/config thiếu |
| CompareRejected | Hai snapshot không đủ điều kiện đối chiếu |
| EqualWithinContract | Cùng cấu hình và mọi ô đạt dung sai |
| DifferentWithinContract | Có sai khác theo hợp đồng, cần điều tra |
| Closed | Không đọc hay so thêm |

CaptureRejected không tăng serial hoặc sửa slot. CaptureAccepted tăng đúng một CaptureSerial rồi **đánh slot đích unusable ngay trước đọc**; nếu đọc thất bại, snapshot cũ có thể giữ Rows như lịch sử nhưng không được Compare. Cách này tránh CaptureB mới thất bại mà Compare vẫn lén dùng B của lần trước.

## 7. ReadCandidate: đọc đủ, không tự chữa đầu ra

### 7.1. Kiểm owner và giới hạn trước vòng lặp

CaptureSlot bắt đầu Branch bClosed/bBusy. Nếu một guard thất bại, ghi LastAttemptStatus=CaptureRejected và Reason, return không sửa slot. Sau đó kiểm TargetVolume hợp lệ, cùng world với inspector, target transform identity trong dung sai nguồn, đúng class/asset refs của manifest và bSourceAudited/bGenerationQuiescent.

Khi mọi preflight đạt, set bBusy=true, tăng CaptureSerial, đánh slot đích unusable, tạo Candidate mới với mảng Seen gồm 120 false. Gọi TargetVolume.GetComponentsByClass với InstancedStaticMeshComponent, giữ kết quả array tạm rồi cast từng phần tử. HISM là loại con có thể đọc bằng giao diện ISM; không yêu cầu đếm số component bằng số family.

Giới hạn MaxComponents=16, MaxTotalInstances=120, MaxRows=120. Số component zero không bị biến thành count 120; đó là CaptureInvalid/NO_GENERATED_COMPONENTS. Hơn 16 hoặc tổng lớn 120 dừng với COMPONENT_CAPACITY hoặc TOO_MANY_INSTANCES, giữ số đã thấy trong LastAttempt, không cắt bớt phần dư.

GetOwner của từng component phải đúng TargetVolume. Mesh getter phải là một trong ExpectedMeshA/B/C, descriptor nguồn đã audit. Không bỏ qua mesh lạ để đủ count; UNKNOWN_MESH làm candidate invalid. Một component rỗng có mesh hợp lệ được ghi count 0; không dùng việc nó tồn tại để khẳng định family ấy được chọn.

### 7.2. Đọc transform với bool kết quả

Với mỗi component, lưu CountBefore, MeshBefore, ComponentTransformBefore. Loop index từ 0 tới CountBefore-1; trường hợp CountBefore=0 thì skip, không tạo vòng với LastIndex=-1 khi chưa guard.

Gọi Get Instance Transform với World Space=true. Kiểm Return Value trước khi dùng OutTransform. False không phải transform zero; ghi READ_INSTANCE_FAILED kèm component/index và kết thúc candidate invalid. API được tra tại [GetInstanceTransform, UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5).

Get Instance Count chỉ trả số trong component; nó không bảo đảm các lần đọc sau dùng cùng dữ liệu. [GetInstanceCount, UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceCount?application_version=5.5) là cơ sở cho giới hạn loop, không phải bằng chứng về số Actor hoặc lượng memory.

Break Transform; reject NaN/Infinity của mọi float cần dùng. Dựng helper ScalarAllowed: x==x và abs(x)≤1.000.000.000 phải cùng đúng; dùng AND của các phép so. Giới hạn hữu hạn này đủ rộng cho fixture nhưng loại NaN/Infinity, không dựa vào việc OutTransform được khởi tạo. Không chép OutTransform default khi getter false.

Miền dự kiến: Z gần 0; X/Y gần lưới; scale ba trục dương trong [0,8;1,2]; uniform theo dung sai; rotation không nghiêng. Giữ kiểm số học này tách audit hình học mesh: transform tốt nhưng nguồn mesh vượt radius vẫn không đủ hợp đồng footprint.

### 7.3. Ánh xạ ô và kiểm coverage

Dùng LocationWorld trực tiếp vì target identity:

```text
qX = (X + 2200) / 400
qY = (Y + 1800) / 400
i = Round(qX)
j = Round(qY)
ExpectedX = -2200 + 400*i
ExpectedY = -1800 + 400*j
CellId = j*12 + i
```

Điều kiện: 0≤i≤11,0≤j≤9; abs(X-ExpectedX)≤0,1 cm; abs(Y-ExpectedY)≤0,1 cm; abs(Z)≤0,1 cm. Không clamp i/j để “đưa cây về trong vườn”. Điểm lệch 41 cm khỏi ô không trở thành cùng một ô chỉ vì Round tìm ra một index.

Nếu Seen[CellId] đã true thì DUPLICATE_CELL dù tổng count có thể đúng 120. Ngược lại, 120 count không bảo đảm coverage nếu có ô trùng/ô thiếu. Set Seen chỉ sau khi row qua tất cả guard. Family được map bằng asset ref/path và không suy từ vật liệu hoặc kích thước.

Scale uniform error=max(abs(Sx-Sy), abs(Sx-Sz), abs(Sy-Sz))≤0,0001. Từng scale trong [0,8-0,0001;1,2+0,0001]. Chỉ dung sai so, không dùng giá trị vượt chuẩn đó làm cận footprint mới. Để kiểm footprint bảo thủ thêm sai số, dùng radius=SourceRadius*max(Sx, Sy) và epsilon 0,1 cm ở bước miền ngoài.

Tính RadiusBound từ family và scale đã đọc. Kiểm abs(X)+RadiusBound≤2400,1 cm và abs(Y)+RadiusBound≤2000,1 cm; đây là miền mép vườn có dung sai, không chỉ kiểm tâm. Lưới đã khóa cùng cận radius bảo vệ khoảng hở giữa hai cây theo mục 4.3.

Lấy UpVector từ Rotation, phải cách worldUp không quá 0,0001 theo độ dài vector. Không so yaw Euler theo số tuyệt đối vì -180 và 180 biểu diễn cùng hướng. Nhánh so hai snapshot dùng Forward/Up thay yaw raw. Scale âm bị loại trước, tránh dùng sự đảo trục như một cách “cây vẫn thẳng”.

### 7.4. Kiểm lại lần đọc và chốt candidate

Sau loop mỗi component, gọi lại count/mesh/component transform. Phải khớp bản đầu. Thu lại tập component từ đúng target và so identity như một tập, không dựa thứ tự array. Nếu có thêm/bớt, mark SOURCE_DRIFT. Dù count giống nhau vẫn có thể dữ liệu thay; vì vậy đọc lại toàn bộ 120 transform và family qua cùng ánh xạ, so candidate lần hai trong dung sai đối chiếu.

ReadCandidate không gọi Generate/Cleanup hoặc setter instance. Tối đa 16 component, mỗi lần ≤120 instance và hai pass có giới hạn rõ. Không nâng capacity tự động nếu ca sai sinh 10.000 cây; dừng và báo lý do. Kiểm hai pass không phải snapshot transaction engine nhưng giúp phát hiện thay đổi trong lúc đọc; bGenerationQuiescent và thao tác thủ công vẫn là điều kiện nguồn.

Kết thúc phải có Seen có 120 true, Rows có 120 phần tử, CountA+CountB+CountC=120. Profile OnlyA còn yêu cầu CountA=120, B=C=0. Profile RoundHeavy/WideHeavy không yêu cầu count bằng kỳ vọng. Ghi minh bạch snapshot chỉ xác nhận output đọc được của cấu hình đã khai báo, không tự chứng minh graph đúng khi manifest bị khai sai.

Khi candidate valid, CopyManifest giá trị vào Candidate, copy RowsByCell và các thống kê, set bUsable=true, gán toàn bộ Candidate vào Slot đích một lần, rồi bBusy=false. Thất bại thì slot vẫn unusable, LastAttempt có Reason cùng serial, bBusy=false và return. Không thay status của slot kia hoặc sửa target.

## 8. So hai snapshot: identity theo ô, không theo index engine

### 8.1. CompareSameConfig có cổng riêng

Nút Compare không đọc scene hiện tại và không tự Capture. Nó chỉ so hai snapshot đã commit. Điều kiện đầu: inspector chưa Closed/Busy; SlotA và SlotB đều usable; hai CaptureSerial khác nhau; manifest cùng cấu hình hiệu lực.

Dựng SameConfiguration so từng trường: engine/plugin, map/fixture/graph/mesh revision, target path/transform, profile, entry order, weights, các seed có hiệu lực, miền/flags transform và grid. CaptureEvidenceId được phép khác vì là chứng cứ của hai lượt. CaptureSerial, thời điểm ghi chú và tên slot không phải luật sinh.

Cấu hình khác thì CompareRejected/CONFIG_DIFFERENT, không trả DifferentWithinContract. Hai câu hỏi khác nhau là “cùng điều kiện có khác không?” và “đổi chính sách làm đầu ra đổi ra sao?”. Câu thứ hai dùng worksheet riêng, không đổi tên lời đáp của hàm so tái hiện.

Không dùng snapshot sau khi CaptureAccepted mới đã khiến nó unusable. Nếu CaptureB thất bại, cần phục hồi và CaptureB thành công; không dùng B cũ chỉ vì nó còn 120 dòng.

### 8.2. So hình học mà không mắc bẫy rotation

Với CellId từ 0 tới 119, so row A/B:

- FamilyId và MeshPath bằng nhau.
- PositionDelta=Length(LocationA-LocationB) không quá 0,1 cm.
- Từng thành phần scale lệch không quá 0,0001.
- UpDelta=Length(UpA-UpB) không quá 0,0001.
- ForwardDelta=Length(ForwardA-ForwardB) không quá 0,0001.

Hai vector hướng xác định đủ định hướng trong fixture đã loại scale âm. Không so Yaw thẳng bằng số, vì -180 và 180 có thể cùng hướng. Nếu dùng quaternion phải xử lý q và -q cùng rotation; bài chọn vector để dễ dựng Blueprint.

Mỗi ô có bFamilyChanged và bTransformChanged riêng. Histogram bằng nhau không làm ChangedFamilyCells thành zero: A/B đổi chỗ ở hai ô giữ tổng nhưng đã khác theo địa chỉ.

EqualWithinContract nghĩa mọi ô đúng family và mọi delta trong dung sai, không phải mọi byte tài nguyên giống nhau. DifferentWithinContract giữ CellId sai và max delta; không sửa B theo A.

```text
CompareSameConfig:
  Reject nếu Closed, Busy hoặc snapshot unusable
  Reject nếu SameConfiguration=false
  CompareSerial += 1
  For CellId 0..119:
    so Family/Mesh và transform theo ngưỡng
    cập nhật ChangedFamilyCells, ChangedTransformCells và MaxDelta
  mọi ô đạt -> EqualWithinContract
  có ô không đạt -> DifferentWithinContract
  công bố đúng một LastCompare
```

Bật bBusy trước loop và tắt trên mọi đường ra. Report lưu CaptureSerial A/B thật; nhãn slot có thể bị thay trong lần capture sau.

### 8.3. Kiểm Generate độc lập

Quy trình baseline:

1. Audit nguồn, manifest RoundHeavy/seed 17; Generate.
2. Chờ graph kết thúc, Inspect Grid/Vary rồi CaptureA.
3. Ghi bằng chứng A usable và nguồn được đọc.
4. Cleanup đúng Volume, kiểm phạm vi output đã dọn.
5. Không đổi nguồn; Generate lại và chờ hoàn tất.
6. CaptureB rồi CompareSameConfig.
7. Lưu outcome, sai khác và giới hạn; chưa làm thì NOT RUN.

Capture hai lần liên tiếp không qua bước 4–5 chỉ kiểm ổn định đọc, chưa kiểm Generate lặp. Tách CaptureReadRepeat và GenerateRepeat. Mở lại Editor hoặc đổi máy là mức tái hiện khác cần metadata riêng; không tự cam kết bitwise giống xuyên mọi môi trường.

### 8.4. Đổi seed, weight và scale là ba ca khác

**Seed 17→29:** giữ profile/settings khác. Vị trí vẫn trên lưới vì offset zero; family/yaw/scale có thể đổi. Không đặt luật “ít nhất 30 ô phải khác” hoặc “mọi ô khác”. Nếu giống, kiểm seed có hiệu lực và nguồn; một đoạn giống không tự là lỗi.

**RoundHeavy→WideHeavy:** giữ seed và thứ tự A/B/C; weights đổi 6:3:1 thành 2:3:5. Tỷ lệ danh nghĩa thay đổi nhưng count một lượt là dữ kiện quan sát. SameConfiguration phải reject; worksheet chính sách vẫn kiểm coverage trước đọc tần suất.

**Scale max 1,2→1,0:** đổi TransformRevision và miền scale, giữ weight/seed. Không suy family bắt buộc giữ nguyên nếu chưa xác nhận đường dùng seed của bản engine. Muốn nói “chỉ scale đổi”, phải so cả family từng ô và ghi kết quả thật.

## 9. Tần suất: mô tả đúng điều dữ liệu cho phép

### 9.1. Một lượt trả lời gì?

Một capture hợp lệ cho count A/B/C, scale và footprint của lượt ấy. Nó trả lời “đã chọn gì”, không chứng minh tỷ lệ dài hạn trên mọi seed/graph.

Ví dụ **tổng hợp do bài đặt**, không phải kết quả Unreal:

| Family | Weight | Tỷ lệ danh nghĩa | Kỳ vọng khi N=120 | Count giả định |
|---|---:|---:|---:|---:|
| A | 6 | 0,6 | 72 | 75 |
| B | 3 | 0,3 | 36 | 31 |
| C | 1 | 0,1 | 12 | 14 |

Count cộng 120 nhưng không đúng kỳ vọng từng family. Đó chưa là FAIL selector, cũng chưa là PASS xác suất chỉ vì “khá gần”. Giữ NumericalValidity, PresetAudit và DistributionReview riêng.

OnlyA cho A=120 là ca chức năng rõ để kiểm mapping, không phải kiểm chất lượng chuỗi ngẫu nhiên hoặc hình ảnh ba mesh.

### 9.2. Nhiều seed không tự thành mẫu độc lập

Chọn trước seed 17,29,41,53,67,79,83,97,109,127 để khảo sát. Đây là danh sách thực hành hữu hạn; không gọi chúng là mẫu độc lập thống kê được bảo đảm. Mỗi seed giữ graph/profile/entry order và Generate riêng; mỗi capture hợp lệ có 120 ô.

Bảng lưu Seed, CountA/B/C, N, SnapshotEvidence và Validity. Lượt invalid vẫn có hàng/lý do, không đi vào mẫu số như thể đủ dữ liệu. Có 8 lượt valid thì N=960, không phải 1200; hai lượt thiếu không được điền bằng kỳ vọng.

Tính fA=TotalA/Nvalid, tương tự B/C; báo cả dải count từng seed và số lượt không hợp lệ. Không tự tính p-value hay khoảng tin cậy từ giả định i.i.d. mà bài chưa xác nhận. Nghiên cứu PRNG cần thiết kế riêng; chọn vườn trang trí không đòi hỏi kết luận ấy.

### 9.3. Khi count khác mong muốn

Trước sửa weight, kiểm đúng Volume/assets, coverage, filter/cull, entry trùng, descriptor override, profile/version và cách chọn seed. Hỏi rõ đang đếm instance hay diện tích tán/pixel. Cây C lớn có thể chiếm nhiều ảnh dù ít instance.

Nếu brief yêu cầu đúng 12 cây C, hoặc mỗi cụm có đúng một C, weighted toàn vườn không đủ. Dùng phân bổ hạn ngạch và xáo vị trí có seed với hợp đồng khác; không Generate lặp tới khi đủ rồi giấu các lượt không đạt.

## 10. Nghiệm thu từ nguồn tới dữ liệu

### 10.1. Bộ ca độc lập

Phục hồi WG-R01 trước mỗi ca, trừ chuỗi ghi rõ. Mọi Observed hiện NOT RUN. Dữ liệu dựng chỉ kiểm logic inspector, phải ghi LogicOnly; nó không thay bằng chứng engine.

| ID | Điều kiện / thao tác | Expected cần đối chiếu |
|---|---|---|
| W01 | Inspect Grid_Source | Đủ 120 vị trí, mỗi CellId một điểm |
| W02 | Inspect sau Vary | Vị trí giữ, scale uniform trong miền, Up thẳng |
| W03 | RoundHeavy/17, Generate rồi CaptureA | Inventory valid 120 ô; không buộc 72/36/12 |
| W04 | CaptureB ngay, không Generate lại | Chỉ là kiểm đọc tại chỗ |
| W05 | Cleanup/Generate độc lập cùng manifest | CaptureB và so đủ 120 ô |
| W06 | OnlyA một entry | A=120, B=C=0 và scale đúng |
| W07 | Đổi component seed 29 | Manifest khác; so tái hiện reject |
| W08 | WideHeavy/17 | Tỷ lệ danh nghĩa 2:3:5, count thực được giữ |
| W09 | Đảo entry order, giữ weight theo family | Ratio giữ; không hứa từng ô giống |
| W10 | Tắt Uniform, đặt miền X/Y khác | Source audit không đạt baseline; đọc nonuniform nếu có |
| W11 | Mesh C vượt cận radius | Nguồn không đạt trước kết luận khoảng hở |
| W12 | Target None hoặc khác world | CaptureRejected, serial/slot giữ nguyên |
| W13 | Thêm ISM mesh lạ trên target | UNKNOWN_MESH, không bỏ qua phần dư |
| W14 | 120 row dựng nhưng trùng ô 8, thiếu ô 9 | Không commit vì duplicate/coverage |
| W15 | Getter false ở index cuối | READ_INSTANCE_FAILED, slot unusable |
| W16 | Count/transform đổi giữa hai pass | SOURCE_DRIFT, candidate không usable |
| W17 | CaptureB mới lỗi sau B cũ valid | CompareRejected, không dùng lại B cũ |
| W18 | Histogram bằng, A/B đổi chỗ ở hai ô | ChangedFamilyCells=2, không Equal |
| W19 | Yaw -180 và 180 cùng dữ kiện còn lại | So vector không báo khác chỉ vì biểu diễn |
| W20 | Close rồi Capture/Compare | RejectClosed, không đọc nguồn |

W10 không PASS chỉ vì checkbox đã đổi. Cần tách source audit khỏi kết quả scale quan sát. W16 chưa tái hiện được drift thì ghi NOT REPRODUCED, không điền log dự kiến thành log thật.

### 10.2. Hồ sơ và cổng bàn giao

Mỗi ca có version, nguồn revision, seed, entry/weight, target, bằng chứng settings, chuỗi thao tác, CaptureSerial, Validity/Reason và outcome. Count không manifest không tái hiện được.

Bàn giao sáu nhóm: nguồn mesh/graph/Volume; Inspect điểm đúng object; capture kể cả invalid; compare có delta/dung sai; lý do thiết kế cùng unknowns; và phạm vi cleanup. Một người khác phải nối được câu hỏi với cấu hình, dữ kiện và kết luận. Một ca PASS không bù ca thiếu.

Coverage đúng nhưng scale sai thì sửa transform trước đánh mỹ thuật. Tái hiện khác thì kiểm trường nguồn/version/entry/seed và Inspect trung gian, không đổi seed để “giống ảnh”. Tái hiện đúng nhưng ảnh xấu thì lập revision mỹ thuật có luật rõ rồi đọc lại.

Nếu thêm filter xóa bớt C, phân phối cuối đã đổi; ghi lý do, hợp đồng và ca mới. Không giữ manifest cũ rồi nói weight đã tự cho tỷ lệ tốt hơn.

Chi phí CPU/GPU, memory, draw calls và culling không được chứng minh bởi 120 instance hoặc ít component. Cần profiling riêng cùng camera, resolution, build và hardware; CostStatus hiện NOT MEASURED.

## 11. Lỗi thường gặp và cách sửa

Mỗi hàng là hướng khoanh vùng, không khẳng định đã đo được nguyên nhân. Giữ input và đổi một biến để biết điều gì thực sự giải thích sai khác.

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cứ ép count thành 72/36/12 | Nhầm kỳ vọng với quota làm người dựng chọn seed theo kết quả và che luật thật | Giữ mọi lượt; nếu cần quota hãy đổi thuật toán/hợp đồng, không sửa count |
| Cùng seed nhưng hai ảnh khác | Graph, entry order, nguồn hoặc phiên bản thay mà manifest không đổi; không còn cùng phép thử | So manifest và diff nguồn trước; Capture lại sau khi khóa revision |
| Cây bị kéo dẹt | Uniform Scale tắt hoặc nguồn/Actor có scale phụ, làm miền chiều cao và footprint sai | Audit nguồn bake, target identity, flags Vary và scale từng instance |
| Cây bị nằm ngang | Hiểu nhầm thứ tự Rotator hoặc cộng rotation lên nguồn đã nghiêng khiến trục đứng cuối không còn đúng hợp đồng | Ghi Pitch/Roll/Yaw theo tên; kiểm Up ở Vary và instance, không chỉ yaw |
| Màu/mesh nhìn “toàn C” | Tán C lớn hoặc material khác làm ảnh đánh lừa tỷ lệ count, dẫn tới sửa weight cho một vấn đề thị giác | Đếm family bằng asset identity; đọc ảnh ở cổng mỹ thuật riêng |
| Count đúng 120 nhưng có ô trống | Trùng ô khác bù tổng, index list bị coi là địa chỉ nên histogram hợp lệ vẫn che vùng bị thiếu cây | Dùng Seen theo CellId, reject duplicate và thiếu coverage |
| Đổi vị trí Actor làm so sánh lỗi | Coordinate space và transform world/local không còn khớp oracle khiến cùng một cây bị gán sai ô hoặc bị loại | Giữ baseline identity; muốn dịch cả vườn thì thêm mapping/hợp đồng mới |
| Getter false nhưng row vẫn ở gốc | OutTransform default bị dùng như dữ liệu, tạo ô hoặc height giả | Guard bool trước Break Transform, dừng candidate với provenance index |
| Chỉ có 118 cây nên đổi expected thành 118 | Lỗi graph, cleanup hay scope bị biến thành luật sau quan sát | Giữ expected từ nguồn, tìm giai đoạn count đổi; không tự chuẩn hóa |
| Seed đổi nhưng thấy vài ô giống | Hiểu seed như phép bảo đảm output khác mọi nơi, nên một đoạn trùng bị báo lỗi mà chưa có tiêu chí phù hợp | Kiểm seed hiệu lực và manifest, Inspect từng giai đoạn; không bắt buộc số ô khác tùy ý |
| Compare báo Equal với B cũ | Capture mới lỗi nhưng snapshot cũ vẫn usable, làm sai ý định người dùng | Vô hiệu slot ngay khi CaptureAccepted và chỉ commit lại sau đủ guard |
| Xóa instance tay để làm ảnh đẹp | Kết quả không còn do graph/manifest đã khai báo; lần sinh sau khác khó hiểu | Phục hồi bằng Cleanup/Generate, tạo revision luật nếu cần bố cục mới |
| Ba mesh mà xuất nhiều component | Nhầm cơ chế gom descriptor với family, dẫn tới bỏ sót dữ liệu | Duyệt tập ISM đúng owner, map từng mesh rồi cộng instance có giới hạn; kiểm W13 và coverage thay vì ép số component |
| Cleanup xong nên báo đã giải phóng RAM | Inventory không còn khác với memory được thu hồi; người nhận dự toán sai | Ghi phạm vi dọn; giữ MemoryStatus=NOT MEASURED tới phép đo phù hợp |

## 12. Bài thực hành

Giải từng bài từ dữ kiện riêng; không cộng dồn thay đổi của bài trước. Nộp bảng dữ kiện → quyết định → lý do/giới hạn trước khi mở đáp án. Thứ tự đi từ tỷ lệ, cấu hình, lỗi đọc và hình học tới thiết kế đối chứng; không cần sửa output thật để giải.

### Bài 1 — Tỷ lệ, kỳ vọng và yêu cầu sản phẩm

Một biến thể có weights A:B:C=4:2:2, tập điểm hợp lệ N=80. Một lượt tổng hợp cho counts 44,18,18. Tính tỷ lệ danh nghĩa và số kỳ vọng. Có được đánh FAIL chỉ vì count A không bằng kỳ vọng không? Nếu brief yêu cầu đúng 20 cây C, đề xuất thay đổi ở mức hợp đồng, không cần dựng graph mới.

### Bài 2 — Những manifest không cùng một phép thử

Hai snapshot có seed component 17, Vary 101, Spawner 202, cùng path mesh và graph. A dùng engine E1, entry order A/B/C; B dùng engine E1 nhưng order C/A/B với weight vẫn gắn đúng family. Mesh C cũng được sửa vertex và vẫn giữ path cũ. Hãy chỉ ra điều gì cần ghi và CompareSameConfig phải trả gì. Có thể dùng ảnh giống nhau để bỏ qua các thay đổi không?

### Bài 3 — Capture thất bại ở phần tử cuối

SlotB cũ usable, CaptureSerial=8. Người dùng bắt đầu CaptureB mới với manifest hợp lệ. 119 row qua guard, getter của row cuối trả false; OutTransform còn giá trị default. Hãy viết thứ tự cập nhật serial/usable/candidate, kết quả Compare ngay sau đó và dữ liệu chẩn đoán được giữ. Không dùng câu “thử lại tới khi đúng”.

### Bài 4 — Bounds và scale không phải tùy chọn mỹ thuật

Trong ca riêng, nguồn C có radius XY=110 cm. Scale tối đa đang là 1,3. Khoảng cách tâm lưới vẫn 400 cm, hàng gần đường vẫn Y=-1800, mép đường Y=-2000. Tính cận radius, khoảng hở hai cây lớn nhất và khoảng cách tới đường. Những con số dương ấy có đủ để chấp nhận ca theo baseline không? Cần đổi nguồn và cổng nào nếu quyết định dùng ca mới?

### Bài 5 — Tái hiện và histogram

Hai capture đều hợp lệ 120 ô, cùng manifest và cùng histogram A=72, B=36, C=12. Tại CellId 4, A dùng family A còn B dùng B; tại CellId 9 xảy ra ngược lại. Mọi transform khác nhau không quá dung sai. Lập output tối thiểu của Compare và kết luận được/không được nói. Sau đó thiết kế một ca riêng để kiểm GenerateRepeat thay vì chỉ đọc hai lần output chưa đổi. Nộp bảng ít nhất bốn bước có điều kiện đầu, bằng chứng cần giữ và nhánh khi CaptureB thất bại; tách validity, tái hiện, phân phối và hình ảnh thành bốn nhận xét.

<details>
<summary>Đáp án tham khảo và lý do cho bài thực hành</summary>

**Bài 1.** Tổng weight=8 nên tỷ lệ là 1/2,1/4,1/4; kỳ vọng cho 80 là 40,20,20. Count 44,18,18 cộng đủ 80 và không tự làm selector FAIL. Cần audit luật/output và tách câu hỏi phân phối khỏi validity. Brief đúng 20 cây C là hạn ngạch; phải định nghĩa cách chọn đúng 20 địa chỉ rồi phân bổ phần còn lại, hoặc một cơ chế quota khác có oracle rõ. Không hứa weighted tự đạt đúng số ấy.

**Bài 2.** Entry order thay là cấu hình khác, dù tỷ lệ theo family còn tương đương. Mesh C đổi nội dung cần MeshRevision mới và audit bounds; path không đủ nhận diện nguồn. Ghi manifest/diff cho cả hai. CompareSameConfig phải CONFIG_DIFFERENT, không Equal hay DifferentWithinContract theo nghĩa tái hiện. Ảnh giống chỉ hỗ trợ một nhận xét thị giác giới hạn, không làm hai nguồn trở thành cùng cấu hình.

**Bài 3.** CaptureAccepted tăng serial thành 9, đánh B unusable trước đọc, tạo candidate mới. Khi getter false, ghi CaptureInvalid/READ_INSTANCE_FAILED với component/index và số row đã chấp nhận; không dùng OutTransform. B cũ có thể còn dữ liệu lịch sử nhưng unusable. Candidate không commit và bBusy phải về false. Compare sau đó bị reject vì B không hợp lệ, không lén dùng serial 8. Muốn so lại cần một CaptureB mới thành công với điều kiện nguồn được kiểm.

**Bài 4.** Cận radius=110×1,3=143 cm. Khoảng hở hai cây lớn nhất theo cận là 400-286=114 cm. Mép cây gần đường là -1800-143=-1943, còn 57 cm trước Y=-2000. Số học dương chưa làm baseline đạt vì mesh radius và scale max đã vượt hợp đồng 100/1,2. Nếu dùng ca mới, đổi Mesh/Transform/FixtureRevision, audit nguồn, sửa manifest và ngưỡng inspector, rồi kiểm lại hình học/ảnh. Không giữ nhãn baseline và chỉ nói “vẫn còn hở”.

**Bài 5.** ChangedFamilyCells=2, ChangedTransformCells=0 nếu mọi delta thật trong ngưỡng. Outcome=DifferentWithinContract, giữ hai CellId và mapping trước/sau; histogram bằng không bù identity khác. Có thể nói tổng family giống và transform trong dung sai, không nói Generate tái hiện theo ô. Ca GenerateRepeat cần Cleanup output A, giữ nguồn/seed/manifest, Generate độc lập, chờ hoàn tất rồi CaptureB và so. Chỉ Capture hai lần trên cùng output kiểm đường đọc, không kiểm tác vụ sinh lặp. Bảng có thể là audit/khóa manifest → Generate/CaptureA → Cleanup/Generate độc lập/CaptureB → Compare và lưu giới hạn; mỗi bước gắn serial/revision và bằng chứng thật. B mới lỗi thì unusable và CompareRejected, không cứu bằng B cũ. Validity nói đủ ô/hình học; tái hiện nói identity/delta cùng luật; histogram chỉ mô tả count; hình ảnh cần góc nhìn và quan sát riêng. Bốn nhận xét không bù cho nhau.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao weight bằng 6 không có nghĩa chính xác 60 cây A?
2. Uniform Scale bảo vệ điều gì và không tự bảo vệ điều gì?
3. Cùng component seed nhưng graph khác có đủ để gọi là cùng cấu hình không?
4. Vì sao snapshot không nên giữ InstanceIndex làm identity lâu dài?
5. Hai pass đọc nhất quán có chứng minh không có thay đổi ngoài cửa sổ đọc không?
6. Có thể suy memory đã được giải phóng khi inventory sau Cleanup bằng zero không?
7. Chưa chạy Unreal thì có thể bàn giao gì và phải giữ những nhãn nào?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Weight là tỷ lệ tương đối trong tổng các weight đang có; còn số điểm N và cách chọn quyết định count một lượt. Kỳ vọng không phải quota, cũng không xác định diện tích ảnh mà A chiếm.
2. Nó giữ tỉ lệ các trục trong bước biến đổi đã cấu hình, nên nguồn không bị kéo lệch trục bởi riêng bước ấy. Nó không sửa mesh nguồn sai, Actor scale phụ, pivot lệch hoặc footprint chưa audit. Vẫn phải đọc transform cuối và kiểm nguồn; checkbox Uniform không thay những cổng đó.
3. Không. Graph, input, node settings/seed, entry order, assets, version và transform đều thuộc manifest. Cùng một số không định danh toàn bộ quy trình.
4. Engine có thể sắp xếp/gom lại component và instance. Index chỉ có nghĩa trong component tại thời điểm đọc; bài dùng CellId khôi phục từ lưới rồi kiểm coverage.
5. Không. Hai pass là kiểm drift hữu hạn, không phải transaction khóa Editor. Điều kiện quiescent và không sửa nguồn trong lúc đọc vẫn phải được người dựng giữ.
6. Không. Đó là bằng chứng không còn instance trong phạm vi đọc; asset, cache và tài nguyên khác có vòng đời riêng. Cần phép đo memory thích hợp trước kết luận.
7. Có thể bàn giao đặc tả, phép tính oracle, graph recipe, schema, ca kiểm, câu hỏi còn mở và tài liệu tham khảo. Build/Generate/capture thực giữ NOT RUN, hình ảnh/kinh nghiệm người dùng chưa quan sát giữ NOT TESTED, chi phí chưa đo giữ NOT MEASURED. Dữ liệu dựng không được gọi là log engine.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi đúng bài: chọn mesh, transform và seed trong PCG.
- [ ] Ba mesh nguồn có pivot, kích thước và cận radius đã audit theo revision.
- [ ] Volume/component identity; lưới đủ 120 ô và đúng bốn góc.
- [ ] Chỉ Vary áp yaw/scale; vị trí và Up đúng hợp đồng.
- [ ] Uniform/Absolute/ApplyToAttribute/RecomputeSeed được ghi rõ.
- [ ] Weighted selector đúng loại, entry order và weight dương đúng profile.
- [ ] Component/node seeds cùng version/nguồn nằm trong manifest.
- [ ] Inspector chỉ đọc đúng target, có giới hạn component/instance/row.
- [ ] Getter false, mesh lạ, duplicate, thiếu ô và drift đều có nhánh lỗi.
- [ ] CaptureAccepted vô hiệu slot đích; chỉ candidate valid mới commit.
- [ ] SameConfiguration và so theo CellId hoạt động độc lập với histogram.
- [ ] GenerateRepeat có Cleanup/Generate độc lập, không chỉ capture lặp.
- [ ] Phân biệt kỳ vọng, count thực, diện tích ảnh và yêu cầu quota.
- [ ] Mọi ca có Expected/Observed và giới hạn, không bỏ lượt invalid.
- [ ] Cleanup không bị mô tả thành chứng nhận đã giải phóng memory.
- [ ] Chưa có engine evidence thì giữ NOT RUN/NOT TESTED/NOT MEASURED.
- [ ] Mỗi kết luận nối được manifest, CaptureSerial, loại ca đọc/sinh và report cùng revision.
- [ ] Histogram, tái hiện theo ô và nhận xét hình ảnh có tiêu chí riêng, không dùng kết quả này ký thay kết quả kia.

**Kết luận:** Khóa nguồn, đọc từng lớp bằng chứng, giữ sai khác và chỉ kết luận tới mức dữ liệu thực sự cho phép.

## 15. Tài liệu tham khảo

Các nguồn ghim phiên bản đã được đối chiếu khi soạn; schema không thay kết quả chạy của project. Nếu dùng phiên bản khác, ghi sai khác trước khi nghiệm thu.

- [PCG Node Reference — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6): vai trò node và weighted spawner.
- [PCGCreatePointsGridSettings — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGCreatePointsGridSettings?application_version=5.6): extents, cell, space và point position.
- [PCGTransformPointsSettings — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGTransformPointsSettings?application_version=5.6): absolute, uniform và seed.
- [Weighted Entry — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGMeshSelectorWeightedEntry?application_version=5.6): descriptor và weight.
- [Call in Editor — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/calling-blueprints-in-the-unreal-editor?application_version=5.6): nút không input trên Actor Blueprint.
- [GetInstanceTransform — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5): bool kết quả, local/world.
- [GetInstanceCount — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceCount?application_version=5.5): count trong component.
- [ISM Component — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-static-mesh-component-in-unreal-engine?application_version=5.6): mesh, component và instance.
