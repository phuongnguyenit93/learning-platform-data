# Thiết kế mô phỏng vải hoặc vật thể phá vỡ theo ngân sách nền tảng

> **Trọng tâm:** Một dải cờ trang trí chỉ cần tạo cảm giác mềm, không cần giữ vai trò trong luật chơi. Hãy xác định khi nào cần mô phỏng, bao nhiêu phần tử được phép chạy và hình thay thế nào vẫn truyền đạt đủ thông tin. Sau đó mới điều chỉnh chất lượng và đo trên nền tảng đích.
>
> **Nguyên tắc cốt lõi:** Ngân sách là hợp đồng có bằng chứng, không phải tên một mức chất lượng. Số đỉnh ít hơn hoặc số Actor ít hơn chỉ mô tả đầu vào; chúng chưa chứng minh thời gian frame, bộ nhớ hay trải nghiệm đạt yêu cầu.

Bài chọn nhánh **vải** trong đề bài. Sản phẩm là tám dải cờ chữ nhật mềm treo trong bảo tàng ảo. Chúng chỉ trang trí, không có collision với người dùng, không quyết định tương tác hay che thông tin bắt buộc. Không triển khai vật thể phá vỡ hoặc các hiệu ứng tác động.

Recipe dùng Skeletal Mesh Clothing Tool và Blueprint, không trộn Panel Cloth. Đối chiếu Editor UE 5.6, chưa biết engine người học. Chưa build/chạy Unreal hay đo trace; mọi hàng thực nghiệm khởi đầu **NOT RUN**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một yêu cầu mỹ thuật thành tiêu chí chuyển động, số instance và hình thay thế rõ ràng.
- Phân biệt render mesh, miền mô phỏng vải, vùng ghim, collision và số instance hoạt động.
- Tạo hai biến thể cloth cùng kích thước, đặt vùng ghim và kiểm kê cấu hình trước khi đo.
- Dựng Blueprint chỉ sinh đúng một representation cho mỗi vị trí, không giấu component còn mô phỏng phía sau bản tĩnh.
- Lập phép so sánh có baseline phù hợp, tách thời gian frame khỏi suy đoán chi phí riêng của cloth.
- Ra quyết định giữ, hạ hoặc tắt hiệu ứng từ bằng chứng hình ảnh và hiệu năng trên thiết bị đích.
- Bàn giao mức giảm chất lượng có giới hạn và ghi rõ các trường hợp chưa đủ bằng chứng.

Cần biết Skeletal Mesh, Blueprint Enum/Struct/Array và Spawn Actor. Công cụ tạo nguồn cần hỗ trợ skeleton/skin; bài không giả định asset của bên thứ ba.

## 1. Đặt câu hỏi đúng trước khi chọn solver

Một yêu cầu như “cho dây cờ đẹp hơn” chưa nói phải trả bao nhiêu cho mỗi frame. Cần hỏi người xem nhìn ở đâu, thấy bao nhiêu dải, điều gì không được biến mất và thiết bị nào phải chạy được. Nếu trả lời sau khi đã tô cloth, đội làm nội dung dễ giữ một hiệu ứng không phù hợp chỉ vì đã đầu tư công sức.

Tám dải không chứa chữ bắt buộc, hitbox hay luật chơi; camera không đi xuyên chúng. Bản tĩnh là kết quả hợp lệ, còn bảng đọc nội dung luôn độc lập.

Hợp đồng mỹ thuật ban đầu:

| Yêu cầu | Cách kiểm chứng |
|---|---|
| Nhận ra tám dải cờ ở mọi mức | Cùng camera thấy đủ tám hình, vị trí và màu ổn định |
| Điểm treo không rời thanh | Đối chiếu cạnh trên với dấu mốc trong ảnh gần |
| Chuyển động nhẹ, không phủ bảng đọc | Quan sát cả chu kỳ ở camera cố định |
| Mức thấp không làm phòng trống | Các vị trí không chạy cloth dùng bản tĩnh cùng màu |
| Không làm thay đổi thao tác đọc nội dung | Query và UI hoạt động độc lập với trang trí |
| Không hứa chuyển động giống hệt từng frame | So tiêu chí nhìn và phạm vi, không so hash pose |

Hai mục tiêu giả định là 60 FPS ≈ 16,67 ms/frame và 30 FPS ≈ 33,33 ms/frame. Đây là yêu cầu nhóm đặt, không phải bảo đảm của engine.

Bài dùng hai nhãn ngân sách giả định:

- **D60:** mục tiêu toàn cảnh 16,67 ms, tạm dành tối đa 1,20 ms tăng thêm ở p95 của cặp chạy so sánh đã kiểm soát.
- **M30:** mục tiêu toàn cảnh 33,33 ms, tạm dành tối đa 0,70 ms tăng thêm ở p95 của cặp chạy tương ứng.

Hai khoản tăng thêm là ngưỡng nhóm tự đặt để tập ra quyết định, không phải benchmark của desktop hay điện thoại. Chúng không đại diện thời gian CPU riêng của solver; cách đọc đúng nằm ở mục 10. Chưa có tên thiết bị, build và trace thì chưa thể gán PASS cho D60 hoặc M30.

## 2. Mô hình chi phí: những con số phải giữ riêng

### 2.1. Render mesh không đồng nghĩa miền mô phỏng

Render mesh phục vụ vẽ. Miền mô phỏng có các điểm và ràng buộc dùng để tính biến dạng. Một workflow có thể dùng mesh mô phỏng đơn giản để dẫn mesh hiển thị chi tiết hơn; bài này không dựng ánh xạ nhiều tầng đó. Mỗi biến thể dùng section của chính Skeletal Mesh để tạo cloth, nhằm giữ mối quan hệ dễ kiểm kê.

Số vertex đọc từ file nguồn chưa chắc bằng số particle hiệu lực. Nhập asset có thể tách vertex vì UV, normal hoặc section; đường tạo cloth có thể xử lý topology. Vì vậy bảng công thức của bài là **kiểm kê nguồn**, còn số liệu Editor/profiler là **kiểm kê nhập và chạy**. Giữ cả hai, không đổi tên số vertex nguồn thành “số particle đo được”.

### 2.2. Một instance tốt không suy ra một phòng tốt

Chi phí phụ thuộc số instance, topology, chất lượng solver, collision, self-collision, cập nhật skinning, vật liệu và môi trường chạy. Hai dải cùng số tam giác nhưng một dải có nhiều tiếp xúc có thể tạo kết quả khác. Tắt collision với môi trường không đồng nghĩa tắt cập nhật pose hoặc tắt vẽ.

Trong recipe nền, không dùng collision của cloth với cảnh và không bật self-collision. Các dải có khoảng trống, chuyển động nhỏ và chỉ trang trí. Đây là lựa chọn thu hẹp bài toán, không phải khẳng định các tính năng ấy luôn không cần thiết.

### 2.3. Chất lượng có nhiều trục độc lập

| Trục quyết định | Thay đổi điều gì? | Không được tự suy ra |
|---|---|---|
| Topology H/L | Độ chia bề mặt của asset | Tỉ lệ giảm ms bằng tỉ lệ vertex |
| Số slot mô phỏng | Số cloth representation được tạo | Solver có cùng chi phí mỗi instance |
| Số vòng/chất lượng solver | Công tính cho cấu hình hiện tại | Đã đạt nhìn chỉ vì tăng số vòng |
| Collision và self-collision | Bài toán tiếp xúc | Render mesh có vai trò collision |
| Bản tĩnh thay thế | Không còn cloth tại slot đó | Không còn chi phí vẽ hay Actor |
| Chính sách tick/visibility | Khi nào dữ liệu được cập nhật | Hidden In Game là bảo đảm không tốn solver |

Ghi nguyên solver settings thực của phiên bản đang dùng vào revision và giữ chúng cố định trong cặp so sánh. Bài không đưa preset đúng cho mọi máy.

## 3. Luồng quyết định và giới hạn kết luận

```mermaid
flowchart TD
    A[Yêu cầu trang trí] --> B[Chọn tiêu chí nhìn và nền tảng]
    B --> C[Kiểm kê asset H L và bản tĩnh]
    C --> D{Đầu vào đủ và cùng revision?}
    D -->|Không| E[Dừng với SetupRejected]
    D -->|Có| F[Chọn profile và biến thể chạy]
    F --> G[Sinh đúng một representation mỗi slot]
    G --> H[Kiểm số lượng và camera]
    H --> I{Kiểm cấu hình đạt?}
    I -->|Không| E
    I -->|Có| J[Warmup rồi thu cửa sổ đo]
    J --> K[Lưu trace cùng hồ sơ hình ảnh]
    K --> L{Bằng chứng đủ và có thể so?}
    L -->|Không| M[Giữ Inconclusive hoặc NotRun]
    L -->|Có| N[Đối chiếu ngưỡng và chất lượng]
    N --> O{Có đạt cả hai?}
    O -->|Có| P[Chấp nhận cho cấu hình đã thử]
    O -->|Không| Q[Hạ số cloth hoặc chọn fallback]
    Q --> F
```

Có ba cổng không được nhập thành một:

1. **Đúng cấu hình:** tám slot tồn tại, đúng loại asset, cloth không bị tạo trùng, trạng thái chạy không bị đổi giữa chừng.
2. **Đúng nhìn:** ghim, silhouette, biên chuyển động và bảng đọc đều đạt tiêu chí.
3. **Đúng ngân sách:** dữ liệu trên thiết bị đích đủ điều kiện so sánh và nằm trong giới hạn nhóm chấp nhận.

Một ảnh đẹp chỉ hỗ trợ cổng hai. Một bảng số lượng đúng hỗ trợ cổng một. Một trace không có metadata hay không biết camera chưa đủ cho cổng ba. Người nghiệm thu được phép kết luận một cổng PASS trong khi cổng khác NOT RUN; không được dùng cổng đã qua để điền hộ các cổng còn lại.

## 4. Sản phẩm mẫu: Gallery Bunting Budget Lab

### 4.1. Không gian và asset cần tạo

Map riêng có tường nền đơn sắc, một thanh trang trí và một bảng nội dung không chồng lên cờ. Đơn vị dự án giả định 1 uu = 1 cm. Mọi Actor có rotation bằng không và scale (1,1,1). Không có gió, người dùng di chuyển, hiệu ứng nền hoặc đồ trang trí có mô phỏng khác.

Tám điểm treo nằm trên trục X:

```text
SlotIndex:       0    1    2    3    4    5    6    7
Anchor X cm: -420 -300 -180  -60   60  180  300  420
Anchor Y cm:    0    0    0    0    0    0    0    0
Anchor Z cm:  240  240  240  240  240  240  240  240
```

Một dải rộng 80 cm, cao 60 cm. Mặt phẳng nguồn là XZ, y=0, cạnh trên z=0 và cạnh dưới z=-60; pivot cùng bone gốc tại trung điểm cạnh trên. Khoảng cách tâm 120 cm để có khoảng trống 40 cm giữa hai dải theo chiều ngang. Chuyển động nền chỉ dời điểm treo theo Y trong ±2 cm, không đổi X hoặc Z.

Camera cố định ở khoảng (0,-900,300), nhìn về giữa dãy cờ. Chọn góc và FOV khi dựng để thấy đủ tám dải, rồi lưu đúng transform/FOV trong hồ sơ. Không coi tọa độ gợi ý tự chứng minh tất cả đều trong khung: aspect ratio và thiết lập camera có thể làm khác. Bảng đọc đặt thấp hơn dãy, ngoài vùng silhouette dự kiến của cờ.

Các asset:

| Tên | Vai trò |
|---|---|
| SK_Bunting_H | Skeletal Mesh lưới H, một section và một bone |
| SK_Bunting_L | Skeletal Mesh lưới L, cùng kích thước và UV quy ước |
| SM_Bunting_H | Bản tĩnh từ lưới H, không có cloth |
| SM_Bunting_L | Bản tĩnh từ lưới L, không có cloth |
| M_BuntingOpaque | Vật liệu đơn giản, opaque, hai mặt, không WPO |
| BP_BuntingBase | Actor cha chứa ID và hàm lấy loại representation |
| BP_BuntingClothH / ClothL | Actor con dùng SK tương ứng |
| BP_BuntingStaticH / StaticL | Actor con dùng SM tương ứng |
| BP_BuntingBudgetLab | Quản lý slot, thời gian và bản ghi |
| E_BuntingProfile | Rich, Lean, Off |
| E_BuntingVariant | Live, PairedStatic |
| E_BuntingRep | ClothH, ClothL, StaticH, StaticL |
| E_BuntingRunState | Setup, Warmup, Capture, Complete, Error |
| ST_BuntingSlotRecord | Dữ liệu một slot sau khi spawn |

Tất cả tên là tài sản cần người học tạo theo recipe, không ngụ ý chúng đã tồn tại trong project.

### 4.2. Hợp đồng topology nguồn

Tạo hai lưới chữ nhật có ô đều, không có mặt sau riêng chồng khít. Mặt sau được xử lý bởi vật liệu hai mặt, không nhân đôi hình học để “tạo độ dày”. Không gộp thanh treo vào cùng section cloth.

```text
H: 17 điểm theo X, 13 điểm theo Z
x(i) = -40 + 5*i, i = 0..16
z(j) = -5*j,      j = 0..12
index(i,j) = j*17+i
Số điểm nguồn = 17*13 = 221
Số quad = 16*12 = 192
Mỗi quad chia cùng hướng thành 2 tam giác: 384 tam giác

L: 9 điểm theo X, 7 điểm theo Z
x(i) = -40 + 10*i, i = 0..8
z(j) = -10*j,      j = 0..6
index(i,j) = j*9+i
Số điểm nguồn = 9*7 = 63
Số quad = 8*6 = 48
Số tam giác = 96

Cả hai: y=0; UV=(i/(Nx-1), j/(Nz-1)); một material section.
```

Trong công cụ tạo asset, giữ hướng mặt nhất quán, không có tam giác diện tích bằng không, không điểm rời và không hai lớp mặt trùng. Tạo một bone BuntingRoot tại pivot, weight 1,0 cho mọi điểm. Export Skeletal Mesh với bone đó; không cần chuỗi bone hay animation. Kiểm tra kích thước và chiều mặt sau khi import, không tự chữa sai đơn vị bằng non-uniform scale trong level.

Tạo static H/L từ đúng hình học, pivot, UV và material tương ứng. Audit silhouette bằng cách bật lần lượt; không để hai bản chồng trong map đo.

### 4.3. Ba profile và cặp baseline

Quy tắc chọn slot được cố định bằng thứ tự, không phụ thuộc khoảng cách hay FPS runtime:

| Profile | Slot live cloth | Representation các slot còn lại | Tổng slot |
|---|---|---|---:|
| Rich | 0–3 dùng ClothH | 4–7 dùng StaticH | 8 |
| Lean | 0–1 dùng ClothL | 2–7 dùng StaticL | 8 |
| Off | Không có | 0–7 dùng StaticL | 8 |

Variant PairedStatic thay **chỉ những slot cloth** của profile bằng bản static cùng topology. Rich/PairedStatic có tám StaticH; Lean/PairedStatic có tám StaticL. Off/Live và Off/PairedStatic đều có tám StaticL, là ca đối chứng không có cloth.

Cặp Rich/Live và Rich/PairedStatic vẫn khác loại component, skinning và biến dạng, nên chênh lệch đo được là **chi phí tăng thêm của representation trong cảnh này**, không tự động là “thời gian solver thuần”. Đây là so sánh sản phẩm hữu ích nhưng cần trace để tìm nguyên nhân.

Rich so với Lean thay cả topology và số slot cloth, do đó là so sánh hai gói chất lượng, không phải phép tách riêng tác động của một yếu tố. Muốn nghiên cứu từng yếu tố, tạo một revision thí nghiệm khác và giữ các yếu tố còn lại; không âm thầm sửa bảng profile của baseline đã ghi.

### 4.4. Hợp đồng đầu-cuối và các cổng bàn giao

**Đầu vào đã chốt** gồm bốn mesh cùng revision, tám vị trí treo, một camera đo, bảng Profile/Variant và bộ ngưỡng giả định D60/M30. **Đầu ra hoàn chỉnh** không chỉ là video cờ: đó là asset đã audit, bốn lớp representation, Manager theo mục 6–8, bộ ca F01–F14 và hồ sơ đối chiếu ở mục 10–11. Các phần này tạo thành một sản phẩm, không phải những snippet cho các scene khác nhau.

| Cổng | Dấu hiệu cần có trong gói bàn giao | Khi thiếu hoặc không đạt |
|---|---|---|
| Asset | Revision H/L, section assignment, hàng ghim, bảng topology và ảnh mask | Dừng trước kết luận simulation; sửa rồi audit lại đúng revision |
| Lắp sản phẩm | Tám index duy nhất, đúng loại theo từng Profile/Variant, cùng camera và không component cloth trong lớp static | Giữ SETUP_REJECTED hoặc INVALID; không gọi tổng tám là đủ |
| Vòng đời | RunLabel mới, hai cấu hình chốt, đủ mốc warmup/capture và cleanup có chủ sở hữu | Lưu lỗi cùng dữ liệu đã có; không ghép phần còn lại từ phiên khác |
| Hình ảnh | Quan sát cùng lượt chứng minh tiêu chí cạnh ghim, silhouette và bảng đọc | Không lấy trace nhanh để bù cho chất lượng nhìn chưa đạt |
| Ngân sách | Thiết bị/build rõ, đủ cặp Live–PairedStatic, trace và cửa sổ chọn được ghi lại | Giữ NOT RUN hoặc INCONCLUSIVE cho quyết định nền tảng |
| Quyết định | Tách cấu hình, hình và ngân sách; chỉ chấp nhận đúng phạm vi đã có bằng chứng | Đề xuất profile khác rồi đo lại, không đổi nhãn của lượt cũ |

Ví dụ ngoại lệ: Lean/PairedStatic sinh đủ tám Actor nhưng còn hai ClothL. Sản phẩm vẫn có thể hiển thị một phòng đẹp, song cổng lắp sai nên trace ấy không phải baseline. Giữ hồ sơ và RunLabel như một ca lỗi, kiểm ResolveRep/class tree rồi mở phiên mới. Không xóa hai Actor ngay giữa Capture và dùng nửa sau của trace để “cứu” lượt. Năm lý do thiết kế tại mục 11.2 giải thích vì sao các cổng này cần được giữ tách biệt.

## 5. Tạo và kiểm kê cloth asset trước khi viết logic mức chất lượng

### 5.1. Giữ một workflow nhất quán

Theo [Clothing Tool, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/clothing-tool-in-unreal-engine?application_version=5.6), tạo clothing data từ section rồi gán lại section. Không trộn asset Panel Cloth vào đường này.

Mở SK_Bunting_H và kiểm:

1. Kích thước 80 × 60 cm, pivot cạnh trên, một root bone.
2. Chỉ một render section dành cho dải cờ; material đúng.
3. Chỉ LOD0 trong fixture ban đầu, không có quy tắc chuyển LOD ẩn.
4. Các điểm ở cạnh trên có cùng z=0; không có đoạn bị quay hoặc lệch scale.
5. Không có Animation Blueprint, post-process animation hay animation asset làm đổi pose nền.
6. Không có Physics Asset dùng để simulate rigid body trong fixture; cloth là mô phỏng đang xét.

Từ section đó tạo clothing data tên CA_Bunting_H, không xóa render section đang dùng vì đây là trường hợp miền mô phỏng gắn với chính mesh hiển thị. Gán data vào đúng section và kiểm lại quan hệ trong Editor. Làm riêng cho L; không coi việc H đã gán thành công là bằng chứng cho L.

Nếu build engine đang dùng yêu cầu một bước khởi tạo hoặc property khác, dừng ở kiểm cấu hình, đọc tài liệu đúng phiên bản và ghi khác biệt. Không dùng tên menu gần giống ở một plugin khác để “hoàn tất” checklist.

### 5.2. Tô vùng ghim bằng khoảng cách, không bằng màu đoán

Ở mask Max Distance, giá trị 0 được dùng cho cạnh trên giữ theo pose skinning. Phần dưới có độ tự do tăng dần. Bảng sau là yêu cầu của lab, không phải preset vật liệu vải của Epic:

| Vị trí nguồn | Max Distance mong muốn |
|---|---:|
| Cạnh trên z=0 | 0 cm |
| Hàng ở z=-10 cm | 2 cm |
| Nửa chiều cao z=-30 | 6 cm |
| Cạnh dưới z=-60 | 12 cm |

Các hàng giữa nội suy tuyến tính theo chiều cao: H dùng d(j)=j cm cho j=0..12; L dùng d(j)=2j cm cho j=0..6. Hai trường có cùng envelope nhưng khác lấy mẫu, nên không hứa hai pose trùng nhau.

Max Distance giới hạn độ rời điểm khỏi vị trí animated, không phải chiều cao, khối lượng hay culling. Đối chiếu target mask trong [Properties Reference](https://dev.epicgames.com/documentation/unreal-engine/clothing-tool-in-unreal-engine---properties-reference?application_version=5.6).

Kiểm vùng ghim khi chưa Play:

- Chọn đúng clothing asset và Max Distance target.
- Dùng giá trị số hoặc công cụ kiểm giá trị khả dụng trong bản Editor để rà cạnh trên.
- Không chỉ nhìn màu; ảnh thang màu phải ghi min/max và revision.
- Rà toàn bộ hàng trên, kể cả hai góc. Một điểm chưa ghim đủ tạo kết quả khác.
- Rà section assignment sau khi lưu và mở lại asset.

Không dùng Smooth tràn qua cạnh ghim rồi tin nó vẫn bằng 0. Nếu có làm mềm gradient, khóa lại cạnh trên và kiểm lại dữ liệu. Ảnh wireframe/topology cùng ảnh mask là đầu ra của bước asset audit, không phải chứng nhận đã chạy cloth.

### 5.3. Cấu hình nền cần được ghi nguyên

Giữ gravity, damping, vật liệu, cấu hình solver và wind giống nhau trong một profile/cặp chạy. Tắt self-collision và tương tác cloth với collision cảnh cho fixture này. Không tạo capsule, world collision hay thay đổi collision thickness để giải một vấn đề mà cảnh không yêu cầu.

Mỗi asset có bảng revision ngắn:

Một revision ghi: AssetRevision, EngineVersion, Workflow, SourceGrid/SourceTriangles, ImportedVertices, ClothParticles (nếu đọc được), LOD/section, PinnedBoundary, MaxDistanceField, collision flags, ảnh SolverSettings và PreviewStatus=NOT RUN.

Ghi tương tự L. Không chép số ImportedVertices của H sang L; không điền “221 particles” chỉ vì lưới nguồn có 221 điểm. Trường không đọc được ghi NOT AVAILABLE kèm công cụ đã kiểm, không dùng 0 để thay cho chưa biết.

Chỉ sau khi asset audit đủ mới tạo Blueprint representation. Mọi sửa mask, topology hoặc solver settings sau đó làm đổi revision; các trace trước sửa không còn đại diện chính xác cho bản mới.

## 6. Blueprint representation: một slot chỉ giữ một lựa chọn

### 6.1. Actor cha và dữ liệu spawn

BP_BuntingBase có SceneRoot, Actor Tick tắt, không có render component ở lớp cha. Tạo ba biến Instance Editable và Expose on Spawn:

| Biến | Kiểu | Ý nghĩa |
|---|---|---|
| SlotIndex | Integer | Danh tính vị trí 0..7 |
| Generation | Integer | Phiên dựng, không dùng thay revision asset |
| RunLabel | String | Mã lượt đang tạo |

Thêm hai hàm:

- **GetRepKind**, pure, trả E_BuntingRep. Mỗi lớp con override và trả hằng đúng loại.
- **ValidateRep**, trả Valid cùng ErrorText. Mỗi lớp con kiểm render component và asset của chính nó; không tự sửa cấu hình sai.

Không đặt cả SkeletalMesh và StaticMesh trong lớp cha rồi chỉ Set Visibility khi đổi mức. Sự tồn tại của một component ẩn không trả lời nó có còn cập nhật hay không. Thiết kế một lớp chỉ có một representation làm số lượng dễ audit hơn và giảm đường trạng thái cần xử lý.

### 6.2. Hai lớp cloth

BP_BuntingClothH có một SkeletalMeshComponent tên BannerMesh gắn SceneRoot, relative location/rotation bằng không, scale bằng một. Asset là SK_Bunting_H, material M_BuntingOpaque. BP_BuntingClothL tương tự dùng SK_Bunting_L.

Class defaults:

- Actor Tick tắt nhưng component cần quyền cập nhật cho cloth; không tắt component tick để “tối ưu”.
- Component không simulate rigid-body physics, không collision với gameplay.
- Không animation asset, không Anim Blueprint và không cloth wind của môi trường trong fixture.
- Không ẩn component, không dùng owner visibility khác nhau giữa hai lượt.
- Visibility Based Anim Tick Option đặt Always Tick Pose And Refresh Bones cho lab kiểm soát này.
- Không dùng update-rate optimization tự thay tần suất giữa các lượt.
- Chỉ LOD0; không có automatic reduction đang thay topology trong lúc đo.

[EVisibilityBasedAnimTickOption, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/EVisibilityBasedAnimTickOption?application_version=5.5) mô tả cập nhật pose/bone, không chứng nhận cloth task đã chạy. Luôn cập nhật ngoài màn hình là lựa chọn kiểm soát của lab, cần đánh giá lại cho sản phẩm.

ValidateRep của ClothH kiểm:

```text
Nếu BannerMesh không valid: false / MissingMeshComponent
Nếu Skeletal Mesh Asset không phải SK_Bunting_H: false / WrongMeshAsset
Nếu GetRepKind không phải ClothH: false / WrongRepKind
Nếu relative transform khác identity theo tolerance lab: false / BadLocalTransform
Nếu component bị Hidden In Game: false / UnexpectedHiddenRep
Ngược lại: true / cấu hình runtime cơ bản hợp lệ
```

Tolerance lab là 0,01 cm cho location, 0,01 độ cho rotation và 0,001 cho từng scale. Các ngưỡng này chỉ kiểm việc lắp fixture, không phải mức chính xác solver. ValidateRep không được trả “cloth đã mô phỏng đúng”: hàm chưa quan sát particle hoặc trace và không thay được audit assignment/mask trong Editor.

Sau khi spawn, Manager gọi Add Tick Prerequisite Actor trên BannerMesh với Manager làm prerequisite để component cập nhật sau lệnh dịch điểm treo của Manager. Đây là ràng buộc thứ tự tick component; không phải hàng rào đọc kết quả particle từ mọi task song song. Bài không đọc trực tiếp cloth vertex trên game thread.

### 6.3. Hai lớp static

BP_BuntingStaticH có một StaticMeshComponent tên BannerStatic, gắn SceneRoot và dùng SM_Bunting_H. StaticL dùng SM_Bunting_L. Mobility Movable vì Manager dời root nhẹ; collision No Collision; không simulate physics, không WPO, không Actor Tick. Cùng material và thiết lập shadow giữa Live và PairedStatic của cùng profile.

ValidateRep kiểm đúng asset, loại representation, visibility và local transform. Nó không cần gọi node cloth vì không có SkeletalMeshComponent. Audit class tree phải xác nhận không có cloth component do copy nhầm từ một Blueprint khác.

Trong PairedStatic, đây là **vải đứng hình theo hình nguồn**, không phải pose cloth đã bake từ lượt trước. Fallback vẫn giữ kích thước, màu và nhịp dời điểm treo nhưng không có biến dạng nội bộ. Vì vậy khi so ngân sách, ghi cả sai khác chất lượng; không dùng số frame đẹp để che việc hình ảnh không đạt yêu cầu.

## 7. Manager: cấu hình, dựng slot và xử lý lỗi

### 7.1. Biến và Struct

BP_BuntingBudgetLab đặt tại world origin, rotation=0, scale=1, có SceneRoot, CameraComponent gắn cố định và Tick Group Pre Physics. Đặt camera theo mục 4, dùng Find Look At Rotation tới (0,0,210). BeginPlay kiểm local PlayerController valid rồi Set View Target With Blend về Manager, blend time=0; thiếu controller thì từ chối setup. Không dùng camera gameplay đang được người dùng di chuyển trong lúc đo.

Biến cấu hình Instance Editable:

```text
Profile: E_BuntingProfile = Lean
Variant: E_BuntingVariant = Live
RunLabel: String = "đặt mã riêng trước khi chạy"
AssetRevisionH: String = "BUNTING_H_R01"
AssetRevisionL: String = "BUNTING_L_R01"
DeviceLabel: String = "UNSPECIFIED"
BuildLabel: String = "UNSPECIFIED"
Repetition: Integer = 1
WarmupSeconds: Float = 5
CaptureSeconds: Float = 20
MotionAmplitudeCm: Float = 2
MotionPeriodSeconds: Float = 4
SampleCapacity: Integer = 5000
ClassClothH, ClassClothL, ClassStaticH, ClassStaticL:
    class reference của các lớp BP_BuntingBase tương ứng
```

Trạng thái nội bộ: State, Generation=0, RunElapsed=0, CaptureElapsed=0, SlotRecords array, FrameDeltas array, SampleOverflow=false, ErrorText rỗng, Started=false. ST_BuntingSlotRecord có Index, RepKind, ActorRef, BaseLocation, AssetRevision và SpawnGeneration. Không dùng ActorRef không kiểm valid trong Tick hoặc cleanup.

DeviceLabel/BuildLabel không được để UNSPECIFIED ở lượt định kết luận ngân sách. Trong Editor, có thể giữ nhãn chưa biết để thử graph, nhưng report phải mang MeasurementEligibility=CONFIG_ONLY. Một blueprint không tự biết tên model thiết bị chỉ vì Profile mang tên Lean.

### 7.2. ResolveRep: quy tắc thuần và có thể kiểm tay

Tạo function ResolveRep nhận Profile, Variant, Index, trả RepKind và ClassRef. Index ngoài 0..7 trả lỗi, không Clamp về một slot khác.

```text
Nếu Profile=Rich:
    Nếu Variant=Live và Index<4: ClothH
    Ngược lại: StaticH
Nếu Profile=Lean:
    Nếu Variant=Live và Index<2: ClothL
    Ngược lại: StaticL
Nếu Profile=Off:
    StaticL
Chọn ClassRef bằng Select hoặc Switch trên RepKind.
ClassRef không valid => lỗi MissingClass; không tự chọn class dự phòng.
```

Hàm này không spawn, không sửa array và không đọc FPS. Với cùng đầu vào, nó phải trả cùng lựa chọn. Điều đó cho phép lập bảng tám kết quả trước khi dựng Actor và đối chiếu với audit runtime. Một profile bị thiếu class là cấu hình sai, không phải lý do bí mật rơi về Off rồi vẫn in Lean.

### 7.3. BeginPlay và SetupLab

BeginPlay chạy một lần, đặt Started=false rồi gọi SetupLab:

1. State=Setup; Generation tăng một; xóa ErrorText. Sau preflight chốt ActiveProfile/ActiveVariant từ cấu hình, dùng hai bản chốt trong ResolveRep/Audit.
2. Kiểm RunLabel không rỗng, Repetition trong 1..3, các thời lượng dương và SampleCapacity ít nhất 100.
3. Kiểm MotionPeriodSeconds lớn hơn 0; amplitude không âm và không vượt 2 cm của fixture nền. Muốn đổi biên phải tạo revision thí nghiệm.
4. Kiểm đã có đúng một Manager trong level và chưa có representation đặt tay. Dùng Actor Tags riêng BuntingLabRep (đặt ở Class Defaults của cả bốn lớp con) để phát hiện các Actor nền sai; không xóa đồ vật khác.
5. SlotRecords phải rỗng trước setup; không gọi setup lần thứ hai trên cùng instance.
6. For Loop Index=0..7, gọi ResolveRep, tính BaseLocation theo bảng anchor.
7. Spawn Actor From Class tại BaseLocation, rotation=0, scale=1; truyền ID, Generation, RunLabel.
8. Kiểm Spawn return valid, GetRepKind khớp ResolveRep, ValidateRep=true. Nếu là cloth, thêm tick prerequisite nêu ở mục 6.
9. Thêm một SlotRecord sau khi validation qua. Với actor vừa spawn mà validation lỗi, Destroy Actor đó rồi đi đường Abort.
10. AuditPopulation; nếu đạt thì RunElapsed=0, CaptureElapsed=0, FrameDeltas rỗng, State=Warmup, Started=true.

Actor vừa spawn có thể có component bắt đầu cập nhật trước lúc cửa sổ đo mở. Không thu thời gian dựng slot vào cửa sổ steady-state. Năm giây warmup chỉ là thiết kế lab để tách phần chuẩn bị; nó không chứng minh hết shader compilation, streaming hoặc trạng thái nhiệt. Phải kiểm các điều kiện ấy riêng trên thiết bị thật.

### 7.4. AuditPopulation và Abort

AuditPopulation phải xác nhận:

- SlotRecords.Num=8, Index duy nhất phủ đủ 0..7.
- Tất cả ActorRef valid và có SlotIndex/Generation/RunLabel khớp record.
- Mỗi GetRepKind đúng ResolveRep tại slot đó.
- Với Rich/Live: ClothH=4 và StaticH=4, các loại khác bằng 0.
- Với Lean/Live: ClothL=2 và StaticL=6.
- Với Rich/PairedStatic: StaticH=8.
- Với Lean/PairedStatic hoặc Off: StaticL=8.
- Số Actor gắn tag riêng của lab bằng số record, không có bản thừa ngoài array.

Tag chỉ hỗ trợ kiểm kê, không phải bằng chứng source class không có component ẩn. Kiểm class tree ở bước asset/Blueprint audit vẫn cần thiết. Không dùng Get All Actors Of Class mỗi frame; AuditPopulation chỉ chạy ở setup và cuối lượt.

Abort(Error) chuyển State=Error, Started=false và lưu lỗi đầu tiên. Duyệt các Actor trong SlotRecords, IsValid rồi Destroy Actor; xóa array. Actor spawn lỗi chưa được thêm vào record được hủy ngay tại nhánh đó. Ghi một dòng SETUP_REJECTED kèm RunLabel và lỗi; không tạo một bảng kết quả toàn 0 vì có thể bị hiểu thành “không tốn chi phí”.

Nếu không hủy được sạch hoặc xuất hiện Actor ngoài quyền sở hữu, dừng phiên và sửa setup. Không xóa cả level, không quét và hủy mọi SkeletalMeshActor trong project để làm số đếm về tám.

## 8. Tick hữu hạn, cửa sổ đo và bản ghi

### 8.1. Chuyển động điểm treo

Tick chỉ xử lý khi Started=true và State là Warmup hoặc Capture. Kiểm Delta Seconds hữu hạn và lớn hơn 0; gặp đầu vào không hợp lệ thì Abort. Dùng Delta Seconds của world bình thường, không time dilation, pause, fixed delta hoặc tốc độ phát lại trong fixture nền.

RunElapsed tăng đúng Delta Seconds. Góc pha theo giây, dùng node Sin Radians, không dùng Sin Degrees:

```text
Phase = 2 * PI * RunElapsed / MotionPeriodSeconds
OffsetY = MotionAmplitudeCm * SinRadians(Phase)
Cho từng SlotRecord:
    Nếu ActorRef không valid: Abort / LostRepresentation
    TargetLocation = BaseLocation + Vector(0, OffsetY, 0)
    Set Actor Location(TargetLocation, Sweep=false, Teleport=false)
```

Manager không bù chuyển động bằng cộng offset vào vị trí hiện tại, vì làm vậy tích lũy sai lệch. BaseLocation luôn là vị trí dựng ban đầu. Không gọi Set Simulate Physics cho component vải, không Add Force vào cloth bằng node rigid-body rồi cho rằng đã kích thích đúng solver.

Sự dời root nhẹ là đầu vào nền giống nhau cho Live và PairedStatic, không phải mô phỏng gió thật. Bài không cam kết điểm cloth sẽ đi theo một phương trình hình học cụ thể. Chuyển động phần tự do do cloth quyết định; tiêu chí chất lượng được quan sát độc lập.

### 8.2. Warmup và Capture

Ở Warmup, sau khi cập nhật vị trí, nếu RunElapsed đạt 5 giây thì đặt State=Capture, CaptureElapsed=0 và ghi một dòng CAPTURE_BEGIN. Frame chuyển trạng thái không được thêm vào FrameDeltas. Cửa sổ dữ liệu bắt đầu từ Tick kế tiếp.

Ở Capture:

1. CaptureElapsed tăng Delta Seconds.
2. Nếu FrameDeltas.Num nhỏ hơn SampleCapacity, thêm DeltaSeconds × 1000 vào array.
3. Nếu array đã đầy, đặt SampleOverflow=true, chuyển State=Error và ghi SAMPLE_CAPACITY_EXCEEDED. Không bỏ mẫu cũ để che tràn.
4. Khi CaptureElapsed đạt 20 giây, chuyển Complete, Started=false và AuditPopulation lần cuối.
5. Chỉ khi audit cuối đạt mới ghi CAPTURE_END; nếu audit sai, kết quả lượt là INVALID.

Các mốc 5 và 20 giây ở trên là giá trị nền của WarmupSeconds và CaptureSeconds. Khi dựng graph, so với hai biến cấu hình đã chốt cho lượt, không giữ literal 5/20 trong khi report ghi thời lượng tùy chỉnh. Nếu đổi thời lượng cho ca âm, lưu cả giá trị yêu cầu lẫn thời lượng thực; không dùng lượt đó làm baseline nền.

Nhánh SAMPLE_CAPACITY_EXCEEDED phải đặt Started=false, giữ SampleOverflow=true cùng RunLabel và số mẫu đã lưu, ghi ERROR rồi dừng logic thu. Không chạy tiếp đường Complete hay CAPTURE_END của lượt thành công. Component trang trí có thể vẫn tồn tại tới EndPlay, giống giới hạn đã nêu cho Complete; dừng phiên sau khi giữ hồ sơ lỗi và để cleanup hủy đúng representation thuộc Manager. Không gọi một array bị cắt là một capture hợp lệ.

Mẫu cuối là một frame đầy đủ cắt qua biên 20 giây nên CaptureElapsed có thể lớn hơn 20. Ghi thời lượng thực và số mẫu, không cắt bớt phần Delta Seconds để tạo một frame giả. So các cửa sổ có cùng quy tắc chọn mẫu và ghi frame biên trong hồ sơ trace.

Array Delta Seconds chỉ là chẩn đoán **nhịp Tick theo thời gian world**. Nó không phải phép đo thời gian CPU của Blueprint hay cloth. Engine, VSync hoặc giới hạn tốc độ có thể làm nhịp này khác ý nghĩa người đọc đang tìm. Dùng dữ liệu trace để báo frame/CPU/GPU trong kết luận ngân sách; không đổi tên FrameDeltas thành SolverMilliseconds.

### 8.3. Log và vòng đời

Chỉ Print String hoặc log ở SETUP, CAPTURE_BEGIN, CAPTURE_END và ERROR; không in từng frame hay từng slot trong Capture. Hiển thị UI cập nhật liên tục cũng có thể làm phép so sánh khác đi, nên chỉ giữ nhãn trạng thái ngắn hoặc tắt overlay giống nhau ở cả cặp.

```text
SETUP Run=<id> Profile=<p> Variant=<v> Rep=<n>
      ClothH=<n> ClothL=<n> StaticH=<n> StaticL=<n>
CAPTURE_BEGIN Run=<id> WarmupElapsed=<s>
CAPTURE_END Run=<id> Samples=<n> Duration=<s>
      PopulationAudit=<pass/fail> Eligibility=<label>
ERROR Run=<id> Reason=<text>
```

Hàm EndPlay đặt Started=false, không schedule thêm thao tác, hủy representation còn valid mà Manager sở hữu rồi xóa array. Complete chỉ dừng driver/thu mẫu, không tắt cloth còn sống; dừng phiên sau khi lưu hồ sơ. Khi cần chạy lại, dừng hẳn phiên/map và bắt đầu một lượt mới; không bấm một nút reset nửa trạng thái trong lúc cloth còn task của lượt trước.

Profile và Variant là cấu hình chốt tại BeginPlay. Sao chép chúng vào ActiveProfile/ActiveVariant sau preflight và chỉ dùng bản chốt. Nếu muốn kiểm biến có bị đổi qua debug UI, so với bản chốt và đánh INVALID thay vì hot-swap. Không chuyển từ Rich sang Lean giữa cửa sổ Capture rồi dùng tên Rich cho toàn bộ trace.

## 9. Chạy bộ ca: cấu hình trước, ngân sách sau

### 9.1. Hai lượt thử kỹ thuật đầu tiên

Trước khi đo, chạy Lean/Live để kiểm graph trong môi trường phát triển. Xác nhận đúng hai cloth và sáu static, camera đúng, log không tăng mỗi frame và lượt đi từ Warmup sang Capture rồi Complete. Kiểm một chu kỳ nhìn ở gần để phát hiện cạnh ghim trượt, vùng tự do không chuyển động hoặc asset chưa gán cloth.

Sau đó dừng phiên, chạy Lean/PairedStatic. Cả tám slot phải là StaticL. Nếu vẫn có SkeletalMeshComponent của lab trong world, baseline sai dù hình nhìn đứng. Một pose cloth bị đóng băng không phải baseline static đã thiết kế. Sửa class mapping hoặc Blueprint tree trước khi đo.

Kiểm thêm việc tắt rigid-body collision của Skeletal Mesh không bị dùng thay cho cấu hình collision của cloth. Đó là các lớp dữ liệu khác nhau. Không có gameplay collision giúp trang trí không cản thao tác, nhưng tự nó không chứng minh self-collision hoặc collision data trong cloth asset đã đúng theo revision.

### 9.2. Ma trận nghiệm thu chức năng

Mỗi ca chạy độc lập từ cấu hình nền được nêu. Khôi phục revision trước ca tiếp theo; không cộng dồn sửa lỗi từ một ca âm sang ca khác.

| Mã | Đầu vào | Kỳ vọng cần kiểm | Trạng thái ban đầu |
|---|---|---|---|
| F01 | Rich/Live | 4 ClothH + 4 StaticH, tám index duy nhất | NOT RUN |
| F02 | Rich/PairedStatic | 8 StaticH, không cloth của lab | NOT RUN |
| F03 | Lean/Live | 2 ClothL + 6 StaticL | NOT RUN |
| F04 | Lean/PairedStatic | 8 StaticL | NOT RUN |
| F05 | Off ở từng variant | 8 StaticL, cùng mapping | NOT RUN |
| F06 | ClassClothL để trống | SetupRejected, không có Capture hợp lệ | NOT RUN |
| F07 | StaticL con bị gán nhầm SK hoặc có component thừa | Audit class/ValidateRep phát hiện, sửa trước đo | NOT RUN |
| F08 | Đặt representation tay có tag riêng trong map | SetupRejected vì có đồ nền không thuộc phiên | NOT RUN |
| F09 | Hủy một ActorRef lúc Warmup | Error LostRepresentation, không báo kết quả ngân sách | NOT RUN |
| F10 | SampleCapacity=100 cho ca âm | Nếu đầy trước hết capture thì lỗi, không cắt bỏ im lặng | NOT RUN |
| F11 | Chạy nguyên một chu kỳ ở camera gần | Cạnh ghim giữ đúng, không mất phần vải do culling | NOT RUN |
| F12 | Thay Profile sau BeginPlay bằng công cụ debug | Đánh INVALID nếu phát hiện; không hot-swap | NOT RUN |
| F13 | Kết thúc phiên giữa Warmup | Không còn representation/tác vụ của phiên cũ | NOT RUN |
| F14 | RunLabel rỗng hoặc sai thời lượng | SetupRejected trước khi đo | NOT RUN |

F07 cần audit class tree: ValidateRep nền chỉ kiểm asset/transform/visibility, chưa đếm component thừa. Không tuyên bố hàm bắt mọi component ẩn khi graph chưa có phép kiểm ấy.

Ca tràn mẫu F10 có điều kiện: ở frame rate quá thấp chưa đạt 100 mẫu trong 20 giây, nó có thể hoàn tất mà không tràn. Muốn kiểm nhánh lỗi chắc chắn, chọn thời lượng đủ tạo hơn 100 Tick hoặc dùng harness kiểm hàm thêm mẫu hữu hạn; ghi thay đổi của ca âm, không lấy thời lượng ấy làm baseline hiệu năng.

### 9.3. Chất lượng nhìn là một bảng độc lập

Lưu bốn loại ảnh hoặc đoạn quan sát ngắn cùng RunLabel:

- Toàn phòng tại camera đo: tám vị trí đủ, bảng nội dung không bị che.
- Cận cảnh cạnh ghim: cả hai góc và phần giữa vẫn theo thanh.
- Giữa chu kỳ: xem chuyển động mềm, không lật mặt hoặc biến thành một tấm rời.
- Chế độ static: silhouette vẫn đủ nhận diện và màu không biến mất.

Các ảnh cần phân biệt source wireframe, mask Editor và hình runtime. Ảnh mask không thay ảnh chạy; video khác RunLabel không chứng minh lượt trace hiện tại nhìn đúng. Không dùng màn hình có simulation preview của asset làm bằng chứng rằng packaged build đang chạy cùng asset.

Nếu phần vải biến mất ở rìa màn hình, kiểm bounds/culling và trạng thái cập nhật trước khi tăng số vòng solver. Envelope chuyển động phải được bao bởi bounds hợp lệ trong fixture. Không tắt mọi tối ưu toàn project chỉ để làm một clip đẹp rồi quên phục hồi trong phép đo.

## 10. Đo trên thiết bị đích và đọc số liệu vừa đủ

### 10.1. Metadata tối thiểu

Một report có thể được mở lại bởi người khác cần:

```text
RunLabel, Repetition, Profile, Variant, ActiveGeneration
EngineVersion, BuildConfiguration, ProjectRevision
AssetRevisionH, AssetRevisionL, MapRevision
DeviceModel, CPU, GPU, RAM, OS/driver
Resolution, ScreenPercentage, Scalability, RHI
VSync, FrameLimit, DynamicResolution, PowerMode
CameraTransform, FOV, AspectRatio
WarmupDurationActual, CaptureDurationActual, SampleCount
TraceFile, SelectedFrameRange, PopulationAudit
VisualEvidence, MeasurementEligibility, Decision
```

Không phải nền tảng nào cũng cho đọc đầy đủ GPU/driver hoặc trace cùng loại. Trường chưa có được ghi rõ thay vì bịa. Nếu thiếu trường làm hai lượt không còn so sánh được, Decision=INCONCLUSIVE cho kết luận đó.

Chạy trên máy thật ở cấu hình build phù hợp với profiler; không lấy performance trong Editor làm kết quả của điện thoại. Development build thuận tiện cho vòng chẩn đoán, nhưng vẫn phải ghi rõ nó không đồng nhất Shipping. Xem [Build Configurations Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine) để kiểm công cụ còn trong build định dùng. Không hứa mọi lệnh console đều có mặt ở Shipping.

Giữ cùng chế độ nguồn, điều kiện nền và độ nóng ban đầu ở mức có thể kiểm soát. Nếu thiết bị hạ xung hoặc có ứng dụng nền làm gián đoạn, đánh dấu lượt bị ảnh hưởng. Không xóa một spike chỉ vì nó khiến kết quả xấu; phân loại nguyên nhân và công bố tiêu chí loại lượt trước khi xem số.

### 10.2. Cửa sổ thu và thứ tự chạy

Với mỗi profile Rich và Lean, chạy Live cùng PairedStatic ba lần, mỗi lần ở phiên mới. Một thứ tự nhỏ giúp tránh việc luôn đo baseline khi máy còn mát:

| Cặp | Lượt trước | Lượt sau |
|---|---|---|
| 1 | Live | PairedStatic |
| 2 | PairedStatic | Live |
| 3 | Live | PairedStatic |

Thứ tự này không triệt tiêu mọi biến môi trường. Nếu ứng dụng phải tải dữ liệu khác nhau giữa các lượt, cần thiết kế warmup/điều kiện tải thích hợp rồi ghi rõ. Off/Live và Off/PairedStatic là ca đối chứng mapping; sự khác biệt lớn giữa chúng gợi ý nhiễu hoặc setup chưa giống, không phải cloth bí mật có chi phí âm.

Dùng Unreal Insights để capture session và chọn cùng loại khoảng thời gian được đánh dấu bằng hồ sơ lượt. [Unreal Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine) hỗ trợ thu và xem trace; cách khởi chạy cụ thể tùy build/hệ điều hành. Bài không ép một dòng command-line giống nhau cho mọi nền tảng và không bịa tên timer cloth có ở mọi phiên bản.

Người thực hiện phải kiểm trace thật có frame track/timing cần dùng. Nếu chỉ có ảnh stat unit, có thể ghi chẩn đoán tức thời nhưng chưa tính được p95 của một cửa sổ đầy đủ. Một con số trên overlay không phải phân phối frame.

### 10.3. p95 và khoản tăng thêm không phải phép tách solver

Trong phạm vi bài, p95 dùng phương pháp nearest-rank: với n frame hợp lệ đã chọn, sắp xếp thời gian tăng dần và lấy phần tử ở vị trí ceil(0,95n), đếm từ 1. Nêu phương pháp trong report vì công cụ khác có thể nội suy khác. Với n=100, vị trí lấy là 95; với n=1.200, là 1.140. Đây là ví dụ chỉ số thống kê, không phải dữ liệu đo của lab.

Tính cho từng lượt riêng:

```text
p95Live = p95 của cửa sổ Live
p95Static = p95 của cửa sổ PairedStatic tương ứng
DeltaP95 = p95Live - p95Static
```

DeltaP95 mô tả chênh lệch hai thống kê ở hai lượt. Nó không phải p95 của chênh lệch từng frame và không cho phép cộng các p95 của nhiều hệ thống thành một frame budget. Không ghép frame thứ 100 của hai session thành một cặp nhân quả chỉ vì cùng số thứ tự.

Khi đánh giá D60, yêu cầu từng lượt đủ điều kiện của profile đạt p95 toàn cảnh không vượt 16,67 ms và DeltaP95 không vượt 1,20 ms; đồng thời chất lượng nhìn phải đạt. M30 dùng 33,33 ms và 0,70 ms tương ứng. Lưu cả ba cặp và khoảng dao động, không chỉ đưa lượt đẹp nhất. Nếu baseline đã vượt mục tiêu toàn cảnh thì profile Live không được nhận PASS chỉ vì DeltaP95 nhỏ.

Có thể một lượt Live có p95 thấp hơn baseline. Không vội gọi đó là “cloth làm nhanh hơn”. Kiểm biến môi trường, khoảng chọn trace, tải render và thứ tự chạy; báo khoảng dao động. Chỉ khi thiết kế thí nghiệm phù hợp và bằng chứng lặp đủ mới nói thêm về nguyên nhân.

### 10.4. Phân tích frame chậm

[Timing Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/timing-insights-in-unreal-engine) cho xem các track xử lý theo thời gian. Khi gặp frame chậm, chọn đúng frame/khoảng trong trace và kiểm các nhánh công việc liên quan. Không thấy tên cloth trên game thread không chứng minh không có cloth: việc có thể nằm ở task khác hoặc instrumentation chưa đủ.

Giữ riêng:

- Thời gian frame tổng thể phục vụ đánh giá trải nghiệm.
- Công CPU của các task và đường chờ, cần hiểu song song/critical path.
- Công render/GPU bị ảnh hưởng bởi geometry, material, shadow và biến dạng.
- Cấp phát/tải dữ liệu nếu đang trộn khởi tạo vào steady-state.

Không cộng duration của các task song song rồi so trực tiếp với budget frame. Không quy toàn bộ chênh lệch GPU cho solver CPU. [Stat Commands](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine) hữu ích để định hướng Frame/Game/Draw/GPU, nhưng report cuối cần gắn đúng trace và cửa sổ, không lấy một ảnh overlay làm bằng chứng đầy đủ.

## 11. Quyết định chất lượng, fallback và bàn giao

### 11.1. Bảng quyết định

| Cấu hình đúng | Nhìn đạt | Ngân sách đủ bằng chứng | Quyết định |
|---|---|---|---|
| Không | Bất kỳ | Bất kỳ | REJECT SETUP; sửa trước đo |
| Có | Không | Đạt hoặc chưa đo | Không chấp nhận hình, xem lại asset/fallback |
| Có | Có | Chưa đủ | INCONCLUSIVE; không gán nền tảng |
| Có | Có | Không đạt | Hạ gói chất lượng, đo lại revision |
| Có | Có | Đạt | Chấp nhận đúng phạm vi thiết bị/build đã thử |

Hạ chất lượng không nhất thiết là tăng damping cho mọi dải. Có thể giảm số slot cloth, giảm topology hoặc chọn Off; mỗi thay đổi phải giữ thông tin của phòng. Không giảm tần suất cập nhật bằng cách tùy tiện bỏ Tick mà chưa đánh giá chuyển động và reset khi xuất hiện lại.

Lab không hot-swap. Tích hợp device profile hoặc tự đổi chất lượng cần chính sách chuyển mức/vòng đời riêng, ngoài recipe này.

### 11.2. Năm lý do thiết kế cần bảo vệ

1. **Trang trí không mang luật chơi:** bản static/Off vẫn giữ hoạt động đọc nội dung. Người dùng máy yếu không mất thông tin để đổi lấy frame time.
2. **Một representation trên một slot:** tránh baseline còn component ẩn, giúp kiểm kê số lượng có nghĩa.
3. **Profile chốt từ đầu phiên:** giảm trạng thái chuyển tiếp và không ghép hai workload vào một tên lượt.
4. **Baseline cùng topology theo profile:** giảm một số khác biệt render không cần thiết; vẫn công bố giới hạn không tách solver thuần.
5. **Không đọc particle vào Blueprint mỗi frame:** không thêm đường đồng bộ/thu dữ liệu mà hiệu ứng mỹ thuật không cần; dùng quan sát và công cụ chuyên dụng đúng câu hỏi.

Đánh đổi là bài phải chạy nhiều phiên và chưa có hot-swap tức thời. Đó là lựa chọn để phép đo đầu tiên dễ kiểm toán, không phải lời khuyên bắt mọi game phải reload map khi đổi setting.

### 11.3. Gói bàn giao tối thiểu

Gói hoàn chỉnh gồm hai asset cloth và hai static đã audit, bốn lớp representation, Manager, map, bảng mapping profile, ảnh mask và hồ sơ ít nhất một cặp chạy đủ điều kiện trên thiết bị đích. Nếu chưa có thiết bị, bàn giao là “recipe/cấu hình đã dựng, ngân sách chưa xác nhận”, không ghi “tối ưu mobile”.

Mỗi quyết định giữ profile phải dẫn được tới:

- Revision asset và map đang dùng.
- Số lượng representation đúng.
- Tiêu chí hình đạt/không đạt cùng evidence.
- Ba cặp kết quả và điều kiện đo.
- Các giới hạn chưa kiểm, như thermal lâu dài hoặc cảnh đông hơn.

Sửa material, shadow, số instance hoặc cảnh làm thay đổi phạm vi nghiệm thu. Tám slot không chứng minh khả năng mở rộng tùy ý.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Bản PairedStatic vẫn có công cloth | Chỉ ẩn skeletal component, nên workload không đúng baseline | Dùng lớp static không có cloth component; kiểm class tree và population |
| Cả dải rơi khỏi thanh | Cạnh trên chưa ghim hoặc sai mask/assignment; tiêu chí treo mất | Kiểm tất cả điểm hàng trên, target Max Distance và section; lưu lại audit |
| Dải cứng hoàn toàn | Tất cả điểm bằng 0 hoặc clothing data chưa áp dụng; không đủ bằng chứng có chuyển động mềm | Kiểm mask dưới cạnh ghim, assignment và preview/runtime riêng, không tăng solver trước |
| Giật hoặc biến mất gần mép camera | Bounds, culling hay chính sách tick có thể không phù hợp; không chắc solver mất ổn định | Kiểm envelope, visibility và camera trong cùng lượt trước khi đổi chất lượng solver |
| Báo solver 2 ms từ Delta Seconds | Nhầm nhịp world giữa Tick với công xử lý cloth, khiến quyết định ngân sách dựa trên sai đại lượng | Giữ FrameDeltas là chẩn đoán nhịp Tick; mở trace đúng frame/track để xét công và thời gian frame |
| So Rich với Lean rồi quy lợi ích cho vertex | Đổi cả số instance và topology; kết luận nguyên nhân không được cô lập | Gọi đó là hai gói chất lượng hoặc tạo thí nghiệm riêng giữ một yếu tố |
| Capture vẫn có Print String từng frame | Công log nằm trong workload và có thể khác theo số slot, làm hai lượt không còn chỉ khác representation đã công bố | Giữ log ở SETUP/BEGIN/END/ERROR giống nhau cho cả cặp; tạo RunLabel mới và chạy lại, không trừ một số ms tự ước lượng |
| FrameDeltas đầy nhưng vẫn Complete | Dữ liệu bị cắt/trộn khiến thống kê không đại diện cửa sổ | Đánh lỗi tràn rõ, tăng capacity hợp lý rồi chạy phiên mới |
| Chọn Off làm mất luôn tám dải | Hiểu Off là xóa trang trí thay vì thay static | Sửa ResolveRep Off thành tám StaticL; nghiệm thu số lượng và hình |
| Tăng vòng lặp solver cho mọi lỗi | Sai ghim/assignment hoặc baseline vẫn tồn tại, trong khi công tính tăng và nguyên nhân bị che | Đối chiếu mask/section/population trước; chỉ nghiên cứu solver khi đầu vào đúng, thay một yếu tố rồi lưu revision và bằng chứng mới |

Bảng nêu hướng điều tra, không phải chẩn đoán đã đo. Giữ evidence trước/sau và thay một yếu tố mỗi lần.


## 13. Bài thực hành

Mỗi bài dùng đúng dữ kiện riêng, không cộng dồn thay đổi. Viết kết quả trước khi mở đáp án. Bài 1–2 tập kiểm cấu hình và tính đúng đại lượng; bài 3–4 xét giới hạn của phép so sánh; bài 5 tổng hợp quyết định bàn giao. Nộp bảng hoặc lập luận có đầu vào, kết luận và bằng chứng còn thiếu, không chỉ ghi PASS/FAIL.

### Bài 1 — Đọc population

Lượt Lean/PairedStatic báo ClothL=2, StaticL=6, tổng tám. Người dựng nói “đủ tám nên baseline đạt”. Chỉ ra trường sai, kết quả đúng và hai nơi cần kiểm trong Blueprint.

### Bài 2 — Ra quyết định từ số giả định

Đây là dữ liệu giả để luyện tính, không phải benchmark: trong một cặp D60 đủ điều kiện, p95 Live=17,10 ms, p95 PairedStatic=16,20 ms. Hình đạt. Tính DeltaP95 và quyết định theo hai ngưỡng D60. Nếu nhóm chỉ trình bày DeltaP95, họ đã bỏ sót điều gì?

### Bài 3 — Một mức chất lượng chưa nói nguyên nhân

Rich/Live và Lean/Live có chênh lệch p95, nhưng hai profile thay cả topology và số cloth. Thiết kế hai thí nghiệm bổ sung để nghiên cứu từng trục, nêu biến giữ nguyên và vì sao vẫn không gọi kết quả là thời gian solver thuần.

### Bài 4 — Thiếu bằng chứng thiết bị

Một báo cáo có ảnh mask, clip preview asset, log đúng tám slot và ảnh stat unit trong Editor. Không có model máy đích, trace hoặc cửa sổ đo. Phân loại từng evidence, nêu cổng nào chưa thể chấp nhận và đề xuất bước bổ sung cụ thể.

### Bài 5 — Kế hoạch fallback

Máy đích không đạt ngân sách với Lean/Live, nhưng Off vẫn nhìn đủ tám dải. Báo cáo hiện chỉ có ảnh Off và log population, chưa có trace Off trên máy đích. Lập bảng ba hàng “cấu hình — chất lượng nhìn — ngân sách”, phân biệt phần có thể rà ngay với phần cần bằng chứng bổ sung. Thiết kế quyết định bàn giao không làm thay đổi thao tác đọc nội dung; nêu ba điều cần kiểm lại và cách ghi giới hạn.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1.** Lean/PairedStatic phải có tám StaticL, không ClothL. Tổng đúng không chứng minh loại đúng. Kiểm nhánh Variant trong ResolveRep và ClassRef trả về; tiếp đó kiểm lớp StaticL có component/asset đúng, không giữ skeletal ẩn. Lượt hiện tại không dùng làm baseline.

**Bài 2.** DeltaP95=0,90 ms, nằm dưới khoản tăng thêm 1,20 ms. Tuy nhiên Live vượt mục tiêu toàn cảnh 16,67 ms, nên chưa chấp nhận D60. Khoản tăng thêm đạt không bù được toàn cảnh không đạt. Vẫn cần đủ ba cặp và evidence nhìn cho quyết định đầy đủ.

**Bài 3.** Thử topology H/L với cùng số cloth và các thiết lập còn lại; thử số cloth với cùng topology. Mỗi cấu hình cần baseline static phù hợp, cùng camera/material/build và revision. Cấu hình component, biến dạng và vẽ vẫn khác baseline, nên chỉ gọi là chênh lệch representation trừ khi trace/phân tích đủ để tách công cụ thể.

**Bài 4.** Mask hỗ trợ audit asset; clip preview hỗ trợ xem asset trong Editor; population log hỗ trợ kiểm mapping; ảnh overlay là chẩn đoán tức thời. Chưa xác nhận ngân sách thiết bị hoặc hình packaged. Cần build xác định, máy đích cụ thể, chạy cặp đúng recipe, lưu trace/cửa sổ cùng ảnh runtime và metadata.

**Bài 5.** Đề xuất Off như ứng viên fallback, không gọi Lean đạt và chưa gọi Off đạt ngân sách. Bảng ba hàng có thể ghi: cấu hình—đối chiếu mapping tám StaticL/không cloth thừa với revision; hình—ảnh hỗ trợ thấy tám dải nhưng vẫn cần kiểm silhouette, màu và bảng đọc theo camera/lượt; ngân sách—NOT RUN vì chưa có trace Off trên máy đích. Ba việc cần làm là audit representation, nghiệm thu hình và thao tác đọc độc lập với trang trí, rồi đo Off trong build/thiết bị xác định. Chỉ bàn giao phần đã kiểm với nhãn rõ; ghi revision, cảnh và điều kiện chạy, không cam kết mọi cảnh, nhiệt độ hoặc thiết bị cùng họ. Không có cloth không có nghĩa chi phí toàn cảnh bằng 0.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao 221 điểm nguồn không đủ để ghi “221 particle thực chạy”?
2. Tại sao Max Distance=12 không có nghĩa dải cao 12 cm hoặc bị cull sau 12 cm?
3. Complete của Manager có đồng nghĩa đã tắt mọi cloth task?
4. Hai session có cùng FPS giới hạn có chắc cùng headroom không?
5. Vì sao p95 Live trừ p95 baseline không phải p95 của chênh lệch từng frame?
6. Nếu cấu hình đúng và hình đẹp nhưng chưa có trace trên thiết bị, trạng thái bàn giao nên là gì?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Nhập asset và tạo miền mô phỏng có thể thay cách biểu diễn do UV, normal, section hoặc xử lý topology. Vì vậy 221 chỉ kiểm kê lưới nguồn H. Giữ số nguồn riêng, đọc số Editor/profiler thực nếu có; trường chưa biết ghi NOT AVAILABLE thay vì đổi nhãn số nguồn thành particle runtime.
2. Đó là giới hạn độ rời khỏi vị trí animated của điểm tương ứng. Kích thước nguồn và chính sách visibility/culling là dữ liệu khác.
3. Không. Complete chỉ xác nhận driver/thu mẫu đã dừng theo state của Manager; component cloth còn sống tới EndPlay và có vòng cập nhật riêng. Không dùng trạng thái ứng dụng thay chứng cứ solver đã tắt; lưu hồ sơ rồi kết thúc phiên, kiểm cleanup theo F13.
4. Không. Frame cap có thể làm hai workload cùng nhịp dù thời gian công và khoảng dư khác. Cần dữ liệu timing phù hợp và điều kiện đo.
5. Hai quantile không có tính tuyến tính; các frame còn thuộc session khác. Chênh lệch là thống kê mô tả cặp chạy, không là phép ghép từng frame.
6. Có thể bàn giao phần cấu hình/hình đã kiểm với phạm vi rõ, nhưng ngân sách thiết bị là NOT RUN hoặc INCONCLUSIVE; không gọi đã tối ưu cho nền tảng đó.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Xác nhận chỉ dùng nhánh cloth cho trang trí, không mang luật chơi.
- [ ] Ghi đúng phiên bản engine và workflow Skeletal Mesh Clothing Tool.
- [ ] Kiểm hình học, đơn vị, pivot, section và revision H/L.
- [ ] Kiểm cả hàng ghim và mask dưới cạnh ghim.
- [ ] Tách số nguồn với số Editor/profiler.
- [ ] Có bốn lớp representation, mỗi slot chỉ một lựa chọn.
- [ ] Đối chiếu Rich, Lean, Off và PairedStatic bằng bảng số lượng.
- [ ] Giữ Profile/Variant chốt suốt lượt và cleanup đúng quyền sở hữu.
- [ ] Không báo thời gian cloth từ Delta Seconds của Blueprint.
- [ ] Lưu thiết bị, build, camera, điều kiện và cửa sổ trace.
- [ ] Lưu đủ các lượt và RunLabel, kể cả lỗi/tràn; lượt lỗi không đi qua CAPTURE_END thành công.
- [ ] Kiểm chất lượng nhìn riêng với ngân sách.
- [ ] Quyết định fallback vẫn giữ thông tin và thao tác người dùng.
- [ ] Tách kết luận cấu hình, hình và ngân sách; giữ NOT RUN ở hàng chưa có quan sát thật.

## 16. Tài liệu tham khảo

- [Clothing Tool — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/clothing-tool-in-unreal-engine?application_version=5.6): đường tạo/gán cloth trong Skeletal Mesh Editor.
- [Clothing Tool Properties Reference — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/clothing-tool-in-unreal-engine---properties-reference?application_version=5.6): phân biệt target của mask và các thuộc tính authoring.
- [UActorComponent — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent?application_version=5.5): đối chiếu AddTickPrerequisiteActor trên component.
- [EVisibilityBasedAnimTickOption — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/EVisibilityBasedAnimTickOption?application_version=5.5): ý nghĩa chính sách cập nhật pose/bone.
- [Unreal Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-insights-in-unreal-engine): capture và xem session trace.
- [Timing Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/timing-insights-in-unreal-engine): xem frame và timeline CPU/GPU.
- [Stat Commands](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine): đọc các thống kê chẩn đoán.
- [Build Configurations Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/build-configurations-reference-for-unreal-engine): phân biệt cấu hình build và công cụ còn trong build.

Các trang không ghim version được website trả về ở nhánh 5.9 trong lần đối chiếu, không phải xác nhận project dùng 5.9. Tên UI, tùy chọn và instrumentation cần được kiểm trên engine đang dựng. Bài không có số đo hiệu năng thật; các ngưỡng, lưới và profile là thiết kế lab để thực hiện và kiểm chứng.
