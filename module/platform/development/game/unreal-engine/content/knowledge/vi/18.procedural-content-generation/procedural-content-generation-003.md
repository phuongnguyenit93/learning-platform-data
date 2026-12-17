# Dùng spline và vùng loại trừ để giữ lối vào, checkpoint và khu vực tương tác luôn thông thoáng

> **Trọng tâm:** Một dải cây có thể đẹp ở ảnh tổng thể nhưng làm mất khoảng đứng trước bảng thông tin hoặc che lối vào. Bài này dựng một khu vườn bảo tàng ảo, diễn đạt tuyến đi bằng spline và bảo vệ các vùng sử dụng bằng những miền loại trừ có kích thước rõ ràng. Kết quả cần kiểm không chỉ là vị trí gốc cây, mà cả phần hình học của vật thể sau khi đặt.
>
> **Nguyên tắc cốt lõi:** Quyền được đặt cây phải được quyết định trước bước spawn, từ hợp đồng về không gian và kích thước asset. Mật độ, màu debug hay một lần Generate thành công không thay thế kiểm tra tập kết quả, khoảng trống thật và cách người dùng tiếp cận thông tin.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt spline đường tâm, mặt nạ diện tích, vùng tương tác và phần chiếm chỗ của mesh.
- Diễn đạt lối vào, checkpoint và khoảng đọc bảng thành dữ kiện có thể kiểm toán, không chỉ bằng vài Actor đặt theo mắt.
- Dựng graph PCG lấy điểm nguồn, trừ bốn miền bảo vệ rồi mới tạo instance trang trí.
- Giải thích vì sao loại theo tâm cần khoảng bù cho bán kính mesh, độ dịch và sai số.
- Kiểm tra graph từng bước, đồng thời kiểm kê toàn bộ tập instance bằng một công cụ Blueprint chỉ đọc.
- Giữ riêng kết luận hình học, collision, hiển thị và trải nghiệm; xử lý nguồn thiếu, kết quả thiếu hoặc snapshot không còn hợp lệ.
- Thử thay đổi một yếu tố, lưu Expected/Observed và giữ NOT RUN khi chưa thực hiện trong Unreal.

Bài thuộc chương **Sinh môi trường với PCG** của module Unreal Engine với Blueprint và C++. Sản phẩm chọn workflow Editor, một map nhỏ không streaming, graph chạy CPU và các proxy hình khối đơn giản. Không cần download thư viện cây, không dùng plugin bên thứ ba, không xây dựng công cụ tự chạy trên toàn dự án.

**Giới hạn xác nhận:** đây là đặc tả để người học dựng lại. Chưa tạo project, Generate graph, biên dịch Blueprint, chạy PIE, đo hiệu năng hoặc quan sát người dùng. Các con số đếm trong bài là oracle tính từ dữ kiện được công bố; không phải log engine. Tất cả hàng thực nghiệm bắt đầu là **NOT RUN**. Phiên bản engine của người học chưa được biết: đối chiếu các nguồn Epic được ghim ở cuối bài với bản đang dùng trước khi nối node.

## 1. Bối cảnh: khoảng trống là một phần của sản phẩm

Vườn có một tuyến đi gấp khúc, bàn xác nhận checkpoint ở giữa và bảng đọc ở cuối. PCG đặt các khối lá trang trí trên một lưới nhỏ. Mục tiêu mỹ thuật là làm vườn có nhịp điệu; mục tiêu sử dụng là người đi vẫn có chỗ tới cửa, đứng tại bàn và mở bảng.

Sản phẩm bàn giao gồm map nguồn, một spline đường tâm, bốn spline kín làm mask, graph PCG, một proxy mesh, một Blueprint kiểm kê và hồ sơ các ca. Người nhận phải dựng lại được đường dữ liệu từ tọa độ tới tập instance. Một ảnh không có revision hoặc một bảng đếm không xác định actor đang đọc chưa đủ cho việc bàn giao ấy.

## 2. Mô hình tư duy: năm lớp không được nhập làm một

### 2.1. Đường tâm không phải hành lang

Spline mở mô tả thứ tự những vị trí trên tuyến. Một đường không có diện tích cần để nhân vật đi qua. Độ dày nét trong Editor, kích thước mũi tên và màu spline chỉ là cách vẽ, không phải kích thước vùng được bảo vệ.

Fixture dùng các đoạn thẳng vì có thể tính miền bằng hình chữ nhật. Ở dự án thật, đường cong cần cách xây offset, góc nối và đầu mút tương ứng. Không chuyển recipe chữ L này thành một thuật toán offset spline bất kỳ. Đường cong tự giao hoặc bán kính cong nhỏ có thể khiến một đường bao đơn giản không còn mô tả đúng ý đồ.

### 2.2. Mặt nạ là dữ liệu để ra quyết định

Một spline kín có thể làm đường bao của diện tích loại trừ. Nó khác spline mở dùng làm đường tâm. Các điểm điều khiển phải có thứ tự, cùng mặt phẳng, kiểu nội suy rõ và Closed Loop bật. Không nối tắt hai đầu một tuyến mở rồi gọi phần bên trong là hành lang: đường nối có thể cắt chéo khu vườn.

### 2.3. Điểm đại diện cho một lựa chọn, không đại diện toàn bộ cây

Giữ gốc cây ngoài lối đi chưa đủ nếu tán hoặc chậu lấn vào. Hãy định nghĩa bán kính phủ theo XY của asset sau scale và mọi biến đổi được phép. Nếu điểm còn bị dịch sau lọc, cận dịch cũng phải được tính vào khoảng bù.

Bài không dựa vào bounds PCG để tự suy ra kích thước thẩm mỹ. Bounds điểm tại phép lọc được khóa nhỏ, còn khoảng bảo vệ được nới có chủ đích. Hai lựa chọn được ghi riêng để tránh việc đổi kích thước ô lưới vô tình đổi cả miền sử dụng.

### 2.4. Loại ở graph khác sửa instance bằng tay

Bỏ một bụi cây gây vướng bằng tay có thể làm ảnh hiện tại đẹp hơn nhưng không sửa nguồn sinh. Generate tiếp theo có thể đưa nó trở lại. Quy tắc phải nằm trong graph hoặc dữ liệu đầu vào, rồi kết quả mới được kiểm lại.

### 2.5. Bốn loại bằng chứng có giới hạn riêng

| Loại | Có thể hỗ trợ điều gì? | Không tự hỗ trợ điều gì? |
|---|---|---|
| Phiếu nguồn và tính toán | Mask cùng tọa độ, cận mesh và tập ô dự kiến | Graph đã thực sự đọc đúng nguồn |
| Inspect graph | Điểm và density tại một node, đúng Debug Object | Mesh cuối cùng không bị scale/dịch khác |
| Kiểm kê instance | Toàn bộ transform đọc được trong phạm vi đã chọn | Collision nhân vật, ảnh thực hoặc người đọc hiểu |
| Lượt đi/quan sát người dùng | Tình huống sử dụng ở môi trường cụ thể | Mọi nền tảng, mọi revision hoặc tiêu chuẩn tiếp cận |

## 3. Luồng làm việc có cổng và đường dừng

```mermaid
flowchart TD
    A[Yêu cầu về khoảng sử dụng] --> B[Chốt revision và đơn vị]
    B --> C[Audit mesh và cận phủ]
    C --> D[Dựng đường tâm]
    D --> E[Dựng bốn mask kín]
    E --> F[Kiểm nguồn và tag]
    F --> G{Đúng nguồn?}
    G -->|Không| H[Dừng và ghi lỗi nguồn]
    G -->|Có| I[Tạo lưới điểm hữu hạn]
    I --> J[Trừ mask theo thứ tự]
    J --> K[Inspect điểm và density]
    K --> L{Đạt oracle từng bước?}
    L -->|Không| H
    L -->|Có| M[Spawn proxy cố định]
    M --> N[Kiểm kê đầy đủ instance]
    N --> O{Đúng tập và footprint?}
    O -->|Không| P[Giữ sai khác không tự vá]
    O -->|Có| Q[Thử tuyến và đọc bảng]
    Q --> R[Bàn giao giới hạn kết luận]
```

Quy trình cơ sở:

1. Khóa source revision và thông số asset trước khi Generate.
2. Dựng nguồn hình học, kiểm tag và kiểu spline trong Editor.
3. Nối graph không spawner trước, Inspect từng cổng.
4. Chỉ thêm spawner sau khi source và mask đạt oracle.
5. Kiểm kê toàn bộ instance, không lấy một ảnh top view thay tập dữ liệu.
6. Chạy các ca độc lập; khôi phục baseline sau biến thể.
7. Thêm kiểm sử dụng nếu cần; bàn giao phần chưa chạy bằng nhãn rõ ràng.

## 4. Sản phẩm mẫu: Museum Clear Zone Lab

### 4.1. Danh mục nguồn

| Tên tự đặt trong bài | Loại | Vai trò |
|---|---|---|
| L_ClearZoneGarden | Level Basic, không World Partition | Cảnh audit nhỏ |
| PCG_ClearZone_R01 | PCG Graph | Lưới → bốn cổng loại → proxy |
| V_ClearZone | PCG Volume | Owner duy nhất của graph và output |
| BP_ClearRoute | Actor với một Spline Component | Đường tâm mở |
| BP_ClearMask | Actor với một Spline Component | Một đường bao kín trên mỗi instance |
| SM_LeafProxy | Static Mesh cube 100 cm | Proxy trang trí, không collision |
| BP_ClearZoneAudit | Actor Blueprint | Công cụ Call In Editor, chỉ đọc instance |
| M_Path, M_Entry, M_Check, M_Read | Material đơn giản | Phân biệt nền vùng bằng chữ/hình, không phải logic |

Tên hàm, struct, ID và Reason ở các phần sau là API **do người học tạo** theo đặc tả, không phải node có sẵn. Các node engine được ghi bằng tên thông dụng và đường API tham khảo. Không tự tìm một node tên CaptureR01 rồi giả định đã có triển khai.

Tạo project Blueprint trống, bật Procedural Content Generation Framework plugin, khởi động lại nếu Editor yêu cầu. Không bật Geometry Script Interop vì bài không lấy mẫu trên mesh. Map không dùng runtime generation, partitioned PCG, hierarchical generation, GPU PCG hay multiplayer. Chỉ đặt đúng một V_ClearZone và một Audit.

### 4.2. Hệ tọa độ và sân phẳng

Tất cả khoảng cách dưới đây bằng cm/Unreal units mặc định. Mặt sàn Z=0, Actor nguồn có rotation=(0,0,0), scale=(1,1,1). Các bảng ghi kích thước đầy đủ hay extent đều nêu rõ; không trao đổi hai khái niệm ấy.

Dùng cube sàn có tâm (0,0,-20), kích thước đầy đủ (6400,6400,40); mặt trên đúng Z=0. V_ClearZone có tâm (0,0,250), kích thước đầy đủ (6800,6800,1000), chứa toàn bộ miền dùng để sinh. Chỉnh kích thước brush của Volume để Actor scale giữ (1,1,1), rồi đọc bounds world thực. Nếu công cụ Editor dùng extent, nhập nửa kích thước đầy đủ.

Trên sàn, hai dải màu chỉ hướng tuyến có các miền XY:

| Dải sử dụng thật | Miền X | Miền Y | Ghi chú |
|---|---:|---:|---|
| WalkVertical | -300 tới 300 | -2700 tới 1200 | Đoạn nam–bắc |
| WalkHorizontal | 0 tới 2400 | 900 tới 1500 | Đoạn sang đông |
| EntranceUse | -500 tới 500 | -2750 tới -2050 | Khoảng đệm cửa |
| CheckUse | -600 tới 600 | -450 tới 450 | Khoảng đứng bàn checkpoint |
| ReadUse | 1950 tới 2850 | 700 tới 1700 | Khoảng đứng đọc |

### 4.3. Mesh proxy và cận nới mask

SM_LeafProxy là bản sao cube mặc định 100×100×100 cm, pivot ở tâm, không có phần vertex vượt hộp đó. Màu xanh và mặt phẳng đơn giản đủ để phân biệt với nền. Static Mesh asset không có collision dùng trong fixture; component sinh ra cũng No Collision, không simulation và không affect navigation. Không dùng mesh cây lạ chỉ vì tên gần giống.

Spawn scale cố định 0.8 ở cả ba trục, rotation bằng không. Khi đặt tâm Z=40, cube chạm sàn và cao 80 cm. Bán kính phủ XY lớn nhất của hộp là sqrt(40²+40²), khoảng 56.57 cm. Chọn cận bảo thủ **R=60 cm**. Không lấy chiều cao 80 làm bán kính XY.

Giữ thêm khoảng đệm thiết kế **M=50 cm**; vì thế nới mỗi phía của vùng sử dụng thêm **R+M=110 cm**. Khoảng đệm không thay quyền đi của Character: nó là lựa chọn để cây không sát mép và để bài tránh các trường hợp tiếp xúc biên. Nếu chỉ cần không giao hình, phần R là cận tối thiểu theo mô hình; M vẫn là chủ ý khác cần ghi riêng.

Với một điểm nằm ngoài mask đã nới, cả cube thuộc đĩa bán kính 60 quanh điểm; do vậy nó không đi vào vùng sử dụng gốc theo mô hình XY. Bài dùng nới hình chữ nhật theo từng trục nên bảo thủ ở góc: có thể bỏ thêm điểm dù đĩa thật không giao vùng. Đổi lại phép audit đơn giản, không tuyên bố đây là cách tận dụng diện tích tốt nhất.

### 4.4. Đường tâm và bốn mask

BP_ClearRoute có đúng một Spline Component. Actor transform identity; ba điểm local lần lượt (0,-2700,40), (0,1200,40), (2400,1200,40). Mọi point Type=Linear, Closed Loop=false. Gắn Actor Tag riêng CZ_ROUTE, không dùng một trong bốn tag mask. Z=40 chỉ để spline nằm cùng mặt phẳng tính toán với pivot proxy, không có ý nghĩa cầu vượt.

BP_ClearMask cũng chỉ có một Spline Component và SceneRoot; không thêm mesh vào Actor này. Mỗi instance identity, tất cả điểm local Z=40, Type=Linear, Closed Loop=true. Tag được đặt ở **Actor Tags**, không phải Component Tags. Mỗi tag trong bảng dưới chỉ thuộc đúng một Actor của map.

| ID / Actor | Actor Tag | Dữ liệu đường bao |
|---|---|---|
| PATH / Mask_Path | CZ_MASK_PATH | Tám đỉnh chữ L theo danh sách dưới |
| ENTRY / Mask_Entry | CZ_MASK_ENTRY | Hình chữ nhật X[-610,610], Y[-2860,-1940] |
| CHECK / Mask_Check | CZ_MASK_CHECK | Hình chữ nhật X[-710,710], Y[-560,560] |
| READ / Mask_Read | CZ_MASK_READ | Hình chữ nhật X[1840,2960], Y[590,1810] |

Mask_Path theo thứ tự quanh biên, mỗi cặp là XY, Z luôn 40:

```text
(-410,-2810)
( 410,-2810)
( 410,  790)
(2510,  790)
(2510, 1610)
(-110, 1610)
(-110, 1310)
(-410, 1310)
```

Lưu ý góc thứ ba dùng Y=790, không phải 800. PATH là hợp của hai hình chữ nhật đã nới: X[-410,410], Y[-2810,1310] và X[-110,2510], Y[790,1610]. Thứ tự đỉnh trên đi quanh đúng hợp ấy, không đi chéo qua lõm. Mask được nới từ hai dải sử dụng ở mục 4.2 bằng cùng 110 cm.

Ba mask chữ nhật lấy bốn đỉnh theo thứ tự: (Xmin,Ymin), (Xmax,Ymin), (Xmax,Ymax), (Xmin,Ymax). Không thêm lại đỉnh đầu làm một point thứ năm trùng vị trí; Closed Loop đã nối đoạn cuối. Để spline input keys liên tiếp, không dùng tangents cong hoặc scale point bất thường.

Đường tâm chỉ giúp người dựng đối chiếu hướng tuyến. Mask_Path là nguồn diện tích thực. Sửa đường tâm **không tự cập nhật** đường bao trong sản phẩm này. Nếu đổi tuyến, phải sửa các miền sử dụng, tính lại mask nới, cập nhật phiếu và oracle rồi Generate mới. Đây là giới hạn có chủ ý, không là một chức năng còn thiếu bị che bằng tên spline.

### 4.5. Vì sao chọn thiết kế này?

| Quyết định | Lý do | Đánh đổi và dấu hiệu kiểm |
|---|---|---|
| Sân phẳng, đoạn Linear | Cô lập logic loại trừ khỏi projection/slope | Không dùng làm công thức tổng quát cho đường cong hoặc nhiều tầng |
| Đường tâm và mask khác Actor | Không nhầm chiều dài tuyến với diện tích cần bảo vệ | Cần quản lý quan hệ bằng revision, không có cập nhật tự động |
| Bốn tag theo vai trò | Có thể chỉ đúng nguồn tại từng cổng | Tag trùng hoặc thiếu phải dừng trước Generate |
| Nới mask 110 cm | Tính cả footprint và khoảng đệm thiết kế | Bỏ thêm chỗ ở góc; không tối ưu mật độ |
| Lưới hữu hạn, không random | Có tập oracle đầy đủ thay vì chỉ một tỷ lệ | Kết quả ban đầu cứng; mỹ thuật là vòng sau |
| Proxy một mesh/scale | Cận phủ có thể tính và kiểm lại | Không đại diện mọi cây hoặc LOD của dự án |
| Inspector chỉ đọc | Không để phép kiểm tự chữa cảnh rồi báo đạt | Sửa nguồn/Generate vẫn là thao tác riêng có bằng chứng |

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–8 triển khai cùng một Museum Clear Zone Lab: nguồn có cận phủ → bốn miền bảo vệ → lưới và các Keep → proxy → kiểm kê đủ tập → kiểm sử dụng. Người nhận cần dựng được cả đường ấy từ map/graph/mesh cùng CZ-R01, không chỉ ghép một phép Difference vào một cảnh chưa audit. Đầu ra là nguồn có thể sinh lại, report theo AttemptSerial và hồ sơ giới hạn bằng chứng.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Route, bốn tag/ref, spline points và cận mesh cùng revision | Dừng trước Generate; sửa nguồn rồi audit lại, không lấy số lượng đẹp thay mask bị thiếu |
| Graph | Đúng Debug Object, pin Source/Differences, mode và đầu ra bốn Keep | Giữ node/count sai; không đổi oracle hoặc bỏ một cổng để khớp ảnh |
| Spawn | Một mesh/scale và owner, không dịch hay projection sau phép loại | Kiểm cấu hình cuối; tập điểm đúng chưa xác nhận footprint instance |
| Capture | AttemptSerial, source audit, hai lần đọc, unique CellId và coverage | Giữ CaptureRejected/unusable; không cắt hàng lỗi để ký tập còn lại |
| Sử dụng | Collision/camera/input thực và quan sát tuyến Entry–Check–Read cùng revision | Chưa chạy là NOT RUN, chưa quan sát đọc là NOT TESTED; không lấy No Collision làm chứng nhận dễ dùng |
| Chuyển giao | Asset/graph, report và Unknowns còn truy nguyên; Cleanup/Clear có phạm vi rõ | Bảo lưu sai khác; owner rỗng không xác nhận memory hoặc mọi output trên world đã được thu hồi |

Bảy quyết định ở mục 4.5 có dấu vết riêng: sân phẳng và Linear ở schema; đường tâm/mask ở registry; bốn tag ở getter; mức nới ở cận mesh; lưới ở ExpectedIds; proxy ở spawner; inspector chỉ đọc ở graph hàm. Những đánh đổi ấy chỉ có hiệu lực khi cấu hình thật vẫn thuộc hợp đồng, không phải bảy mẹo áp dụng mọi khu vườn.

**Ngoại lệ cần bàn giao rõ:** sau một capture đạt, người dựng thay mesh nhưng quên đổi source revision rồi CaptureR01 bị từ chối. Report cũ vẫn có thể lưu như lịch sử; nó không cho phép công bố cảnh mới đạt. Giao cả audit mesh, reason của lần đọc mới và phần còn thiếu; không sửa ExpectedCount thành RawCount hoặc xóa cây trước khi giữ bằng chứng. Với R02, phải cập nhật model/oracle có tên mới thay vì nới validator R01 tùy lần.

## 5. Điểm nguồn và oracle tính tay

### 5.1. Tập nguồn cố định

Lưới nguồn có 20×20 ô. Mỗi điểm có i,j là Integer từ 0 tới 19:

```text
X(i) = -2850 + 300*i
Y(j) = -2850 + 300*j
Z = 40
CellId = 20*i + j
```

Có 400 CellId khác nhau, 0 tới 399. Bài dùng i cho X, j cho Y; không đổi giữa graph và inspector. Mảng output của engine có thể theo thứ tự khác: CellId là khóa suy ra từ tọa độ, không phải InstanceIndex hoặc hàng đang chọn trong Attributes.

Một điểm thuộc miền cấm nếu nằm trong ít nhất một hình chữ nhật của PATH, ENTRY, CHECK hoặc READ, tính cả biên. Miền cho phép là lưới trừ hợp bốn miền. Không cộng số bị loại của từng mask độc lập vì chúng chồng nhau.

### 5.2. Đếm theo thứ tự cổng

Nếu áp PATH → ENTRY → CHECK → READ, oracle của R01 là:

| Đầu ra được đếm | Điểm bị bỏ mới ở cổng | Điểm còn lại |
|---|---:|---:|
| SourceGrid | — | 400 |
| Keep_Path | 41 | 359 |
| Keep_Entry | 10 | 349 |
| Keep_Check | 8 | 341 |
| Keep_Read | 12 | 329 |

Đây là kết quả phép liệt kê lưới và các miền đã công bố, **không phải kết quả Generate**. Đổi thứ tự có thể đổi các số “bị bỏ mới”, nhưng tập cuối phải giống nếu các phép loại và nguồn không đổi. Đổi source grid, point bounds, transform hoặc hình mask thì không còn dùng bảng này để tự chứng nhận.

### 5.3. Ba lớp điều kiện sau spawn

Một instance được chấp nhận trong capture khi đồng thời:

1. Thuộc đúng owner/mesh và transform đọc thành công.
2. Pivot trùng một ô nguồn trong sai số, CellId chưa xuất hiện.
3. Ô ấy thuộc tập cho phép của R01.
4. Z/rotation/scale đúng hợp đồng.
5. Toàn bộ tập capture đủ 329 ID, không thiếu, không dư và không trùng.

Điều kiện tập không thay điều kiện từng phần tử. Có 329 instance nhưng mất một ô hợp lệ và thêm một ô cấm vẫn FAIL. Một instance bị đọc lỗi không phải phần tử “không quan trọng” được phép bỏ qua.

## 6. Dựng PCG Graph theo đúng nguồn và thứ tự

### 6.1. Chuẩn bị Volume và chọn chế độ biên soạn

Gán PCG_ClearZone_R01 cho PCG Component của V_ClearZone. Giữ Is Partitioned=false, không Hierarchical Generation, không runtime generation; dùng Generate/Cleanup chủ động trong Editor. Không đặt thêm PCG Component trên các mask. Graph chạy CPU; không bật Execute on GPU ở các node đang dùng.

Lưu map trước lần sinh đầu. Tắt các đường auto-regenerate do script riêng; trong fixture không có Construction Script gọi Generate. Khi thử một biến thể, ghi nguồn đã sửa, Cleanup theo owner rồi Generate lại, không trộn kết quả hai lần bằng cách đặt thêm một Volume lên cùng sàn.

[PCG Overview của Epic, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-overview?application_version=5.6) mô tả PCG Component, graph và thao tác Generate/Inspect. Trong sản phẩm này, các thao tác ấy được thực hiện thủ công tại đúng owner để dễ kiểm soát phạm vi; không suy từ ví dụ tổng quát rằng mọi kiểu Actor output đều giống nhau.

### 6.2. Nhánh lưới trước phép loại

Tạo Create Points Grid, đặt tên hiển thị SourceGrid. Cấu hình:

| Thuộc tính | Giá trị R01 |
|---|---|
| Coordinate Space | World |
| Grid Extents | (3000,3000,0) |
| Cell Size | (300,300,300) |
| Point Position | Cell Center |
| Set Points Bounds | false |
| Point Steepness | 1 |
| Cull Points Outside Volume | true |
| Seed | 15401, chốt trong phiếu |

Extents là nửa miền đối xứng, không phải chiều rộng đầy đủ. Z extent bằng 0 chọn một lớp 2D. Kiểm output của phiên bản đang dùng phải có các tâm từ -2850 tới 2850 ở X/Y, Z=0 và 400 hàng. Nếu nó không có tập này, dừng ở source; không chỉnh ExpectedCount bằng số vừa thấy.

Nối SourceGrid tới Transform Points tên RaisePivot. Offset Min=Max=(0,0,40), Rotation Min=Max=(0,0,0), Scale Min=Max=(1,1,1). Không random rotation/scale, không thay density. Với input identity, phép dịch chỉ đưa Z từ 0 lên 40, X/Y giữ nguyên. Kiểm đầu ra RaisePivot và bounds local trước khi nối mask.

Set Points Bounds=false ở lưới dùng bounds nhỏ, theo schema [PCGCreatePointsGridSettings, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGCreatePointsGridSettings?application_version=5.5). Vẫn phải Inspect giá trị hiệu lực ở bản engine cài thực; không lấy cỡ cube debug làm bounds dữ liệu. Không đưa bước scale proxy 0.8 lên trước các phép loại.

### 6.3. Bốn nhánh lấy spline và tạo mặt

Với mỗi tag, tạo một Get Spline Data riêng: GetMask_Path, GetMask_Entry, GetMask_Check, GetMask_Read. Chọn Actor Filter=All World Actors, Actor Selection=By Tag và nhập đúng một tag tương ứng. Không chọn Self vì Self lúc ấy là owner PCG, không phải mask; không dùng tên hiển thị của Actor thay tag.

Chế độ đọc là Parse Actor Components, Include Children=false, không lấy output PCG của Actor khác, Also Output Single Point Data=false. Mỗi mask có đúng một Spline Component, nên tập đọc dự kiến có một spline data, không phải một point cho Actor origin. Bật Ignore PCG Generated Components để output trang trí không trở thành đầu vào ngược.

Nối mỗi getter vào Create Surface From Spline riêng, đặt tên Surface_Path, Surface_Entry, Surface_Check và Surface_Read. Không nối đường tâm mở CZ_ROUTE vào đây. Giữ mọi control point Linear, closed và cùng Z=40. Bài không cần Spline Sampler: ta đã có đường bao polygon đơn giản và không muốn biến khoảng bảo vệ thành một chuỗi “hạt” rời.

Theo [PCGCreateSurfaceFromSplineSettings, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGCreateSurfaceFromSplineSettings?application_version=5.6), node tạo mặt từ phép chiếu top-down của spline kín và có giới hạn xấp xỉ polyline. Vì vậy bài khóa polygon nhỏ, thẳng và kiểm shape; không dùng nó làm bằng chứng về mọi spline cong hay thế giới rất lớn.

### 6.4. Nối bốn phép trừ và cổng density

Mỗi Difference có đúng hai nhánh được dùng:

- Source: tập điểm của bước trước.
- Differences: đúng một Surface theo vai trò hiện tại.

Cấu hình tất cả: Density Function=Binary, Mode=Discrete, Keep Zero Density Points=true, Diff Metadata=false. Sau mỗi Difference, nối Density Filter nhận khoảng density từ 0.5 tới 1.0. Đầu ra của filter được đặt tên Keep_Path, Keep_Entry, Keep_Check, Keep_Read. Không nối nhầm pin Outside Filter của một node khác.

Keep Zero Density Points=true phục vụ Inspect phép trừ: hàng bị loại có thể vẫn hiện với density 0. Filter kế tiếp mới là cổng lấy tập để đi tiếp. Vì vậy bảng 400→359→349→341→329 được đối chiếu ở **đầu ra Density Filter**, không ở Difference khi đang giữ các hàng density 0.

[PCGDifferenceSettings, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGDifferenceSettings?application_version=5.5) nêu riêng chế độ output và việc giữ điểm zero density. Trong fixture, hai thuộc tính ấy được chốt tường minh để tránh hiểu “vẫn thấy point trong bảng” thành “nó vẫn được phép spawn”. Không dùng Minimum với giá trị mềm rồi tự chọn một ngưỡng mới mà vẫn gọi đó là R01.

Đường dây cuối cùng trước spawner:

```text
SourceGrid -> RaisePivot
RaisePivot -> Difference_Path.Source
Surface_Path -> Difference_Path.Differences
Difference_Path -> Keep_Path
Keep_Path -> Difference_Entry.Source
Surface_Entry -> Difference_Entry.Differences
Difference_Entry -> Keep_Entry
Keep_Entry -> Difference_Check.Source
Surface_Check -> Difference_Check.Differences
Difference_Check -> Keep_Check
Keep_Check -> Difference_Read.Source
Surface_Read -> Difference_Read.Differences
Difference_Read -> Keep_Read
```

### 6.5. Thêm proxy mà không làm hỏng khoảng bảo vệ

Sau Keep_Read, thêm Transform Points tên ProxyTransform. Offset Min=Max=(0,0,0), Rotation Min=Max=(0,0,0), Scale Min=Max=(0.8,0.8,0.8), dùng absolute scale để đặt scale cuối 0.8 thay vì nhân vô tình với scale nguồn khác. Không dùng jitter, không thay pivot hoặc gọi projection sau bộ lọc.

Nối ProxyTransform tới Static Mesh Spawner. Chọn Mesh Selector By Attribute không cần thiết ở đây; dùng selector weighted có đúng **một entry**, mesh SM_LeafProxy, weight=1. Không có mesh thay thế, material override hay component class tùy biến. Chọn Target Actor là owner V_ClearZone của PCG Component; output phải là các ISM/HISM component thuộc đúng Actor đó, không là Actor spawn rải trong world.

Trong Instance Descriptor đặt Collision Enabled=No Collision, không simulate, không affect navigation. Audit lại output vì thuộc tính trên asset và trên component có vai trò khác nhau. Nếu phiên bản đang dùng tạo output sang owner khác hoặc class không đọc được bằng InstancedStaticMeshComponent, dừng tích hợp inspector để điều chỉnh có ghi revision, không quét cả world để “tìm đủ 329”.

Nối output của spawner tới Output để graph có đường thực thi hoàn chỉnh. Giữ các nhánh input cần dùng được nối từ đầu tới cuối; node nằm trên canvas nhưng không được tiêu thụ có thể không tham gia kết quả. Debug cube được vẽ từ point không phải SM_LeafProxy đã spawn, nên tắt/bật debug riêng khi chụp ảnh kết quả.

### 6.6. Một vòng Generate có thể đối chiếu

1. Lưu map, graph, mesh; ghi CZ-R01 và các giá trị ở phiếu nguồn.
2. Xác minh đúng một Route và bốn mask tag duy nhất; mọi đường bao đúng table.
3. Cleanup output của V_ClearZone; kiểm inventory trong phạm vi owner rỗng.
4. Generate tại đúng PCG Component; đợi Editor hoàn tất thao tác, không sửa source khi đang sinh.
5. Inspect RaisePivot và bốn Keep theo bảng; nếu sai dừng trước bước diễn giải ảnh.
6. Audit spawner/owner/mesh; gọi CaptureR01 của inspector theo phần 7.
7. Giữ snapshot và sai khác; sau cùng mới xem tuyến đi và các góc đọc bảng.

## 7. Blueprint kiểm kê: đọc toàn bộ tập, không tự sửa cảnh

### 7.1. Quyền và phạm vi

BP_ClearZoneAudit là Actor có SceneRoot, không Tick, không timer, không input runtime. Tạo ba function không input, bật Call In Editor: CaptureR01, ObserveOwnerEmpty, ClearAudit. Chúng là thao tác người dựng chủ động gọi trong Details. Không gắn chúng vào Construction Script, BeginPlay hay phím tắt toàn map.

Inspector chỉ đọc source refs, spline, component và transform instance. Nó không gọi Generate, Cleanup, Add/Remove Instance, Set Instance Transform, xóa Actor hay sửa mask. Sự tách biệt này giúp một ca lỗi còn giữ bằng chứng để điều tra; phép kiểm không làm ảnh đẹp lên trước khi báo.

Các biến Instance Editable bắt buộc: TargetVolume kiểu Actor ref gán V_ClearZone; RouteRef kiểu BP_ClearRoute; PathRef, EntryRef, CheckRef, ReadRef kiểu BP_ClearMask; ExpectedMesh kiểu Static Mesh gán SM_LeafProxy. Thêm SourceRevision String, GraphAuditId String, MeshAuditId String và bEditorSourceAudited Boolean mặc định false.

### 7.2. Schema và bất biến

Tạo Enum E_CZAStatus: Empty, ValidR01, CaptureRejected, ObservedOwnerEmpty. Tạo struct ST_CZARow gồm CellId Integer, Position Vector, Rotation Rotator, Scale Vector. Tạo ST_CZAReport gồm AttemptSerial Integer; Outcome E_CZAStatus; Reason String; SourceRevision, GraphAuditId, MeshAuditId; RawCount, UniqueCount, ExpectedCount, MatchedCount Integers; Rows Array ST_CZARow; Unknowns String.

Biến private của Audit: AttemptSerial=0, bBusy=false, CurrentReport struct, bReportUsable=false. Không giữ array Component ref hoặc Actor sinh ra trong report. Source refs ở trên phục vụ Inspector, còn report chỉ chứa giá trị để copy/đối chiếu mà không dùng lại UObject cũ.

| Bất biến | Ý nghĩa |
|---|---|
| Một Capture đang chạy | Không có lời gọi lồng để cùng sửa candidate |
| Candidate local trước commit | Một lỗi ở instance cuối không công bố 328 hàng như bộ đạt |
| Row khóa bằng CellId | InstanceIndex không có vai trò định danh lâu dài |
| ExpectedIds sinh độc lập | Không lấy tập vừa đọc làm chính oracle của nó |
| Capture không mutation | Sai khác phải còn để sửa nguồn có chủ đích |
| Usable khác lịch sử | Report cũ có thể giữ để xem nhưng không đại diện cảnh hiện tại |
| Không latent | Mọi loop có cận, không Delay để chờ Generate hộ người dựng |

### 7.3. ValidateSource: lỗi đầu vào phải dừng sớm

Tạo function ValidateSource trả bOk và Reason; mặc định bOk=false. Không dùng nhiều Return thiếu lý do. Triển khai theo thứ tự sau; mỗi lỗi kết thúc với một mã riêng:

1. Is Valid mọi ref; năm spline Actor khác nhau và khác TargetVolume/Audit. Nếu sai: INVALID_REFERENCE.
2. Bốn MaskRef đúng BP_ClearMask, RouteRef đúng BP_ClearRoute, không Actor nào đang bị destroy. Không cast tùy tiện ref khác rồi lấy component đầu tiên.
3. Get Actor Transform của Route và bốn mask: location/rotation identity, scale 1 theo sai số 0.01 cm và 0.001; nếu sai SOURCE_TRANSFORM.
4. Với từng tag ở bảng 4.4, gọi Get All Actors With Tag đúng một lần; số phần tử phải bằng 1 và phần tử ấy chính là ref tương ứng. Nếu thiếu/trùng/sai: MASK_REGISTRY_MISMATCH. Không chấp nhận hai mask trùng hình vì union vẫn nhìn đúng.
5. Đọc Spline Component cụ thể của từng BP: Route có 3 point, bClosed=false; Path có 8 point, bClosed=true; ba mask chữ nhật có 4 point, bClosed=true. Nếu sai SPLINE_SCHEMA_MISMATCH.
6. Với từng index, Get Location At Spline Point ở World và so dữ kiện của bảng; đọc Spline Point Type phải Linear. Không chỉ so actor origin. Nếu sai SPLINE_GEOMETRY_MISMATCH.
7. Audit TargetVolume bounds chứa source và tất cả mask; ExpectedMesh đúng source, bEditorSourceAudited=true và ba String audit không rỗng. Nếu sai UNCONFIRMED_SOURCE.
8. Kiểm ExpectedMesh nguồn có pivot/bounds đúng bằng phiếu mesh đã audit. Inspector không giả vờ có một getter xác nhận cây mỹ thuật chưa từng được import.

### 7.4. Tạo tập ExpectedIds độc lập

Tạo function IsInsideRect(X,Y,Xmin,Xmax,Ymin,Ymax): trả X>=Xmin AND X<=Xmax AND Y>=Ymin AND Y<=Ymax. Dùng phép so trực tiếp trên dữ kiện cm; các điểm nguồn không nằm sát biên trong fixture. Không dùng khoảng cách tới Actor origin thay miền.

Tạo function IsProtectedR01(X,Y):

```text
PathV = Rect(X,Y,-410,410,-2810,1310)
PathH = Rect(X,Y,-110,2510,790,1610)
Entry = Rect(X,Y,-610,610,-2860,-1940)
Check = Rect(X,Y,-710,710,-560,560)
Read  = Rect(X,Y,1840,2960,590,1810)
Return PathV OR PathH OR Entry OR Check OR Read
```

Tạo BuildExpectedR01 trả Array Integer. Bắt đầu array rỗng. For Loop i=0..19, trong đó For Loop j=0..19; tính X/Y theo công thức mục 5.1. Nếu NOT IsProtectedR01, Add CellId. Khi xong, Length phải bằng 329; kiểm không trùng bằng Contains trước Add hoặc Set Integer, không dùng Remove để “sửa” số phần tử.

Các điểm nguồn cách biên mask ít nhất 10 cm theo tọa độ đang dùng; bounds lúc lọc là 1 cm mỗi phía, nên fixture không đặt pivot đúng biên.

Cả hai vòng là cận cố định 400 lần kiểm ô, không phụ thuộc nội dung world. Nếu bảng miền đổi mà đếm không còn 329, function phải trả ORACLE_DEFINITION_MISMATCH trước capture. Nó không tự suy số mong đợi bằng RawCount.

Có thể thêm bốn bộ đếm local theo thứ tự để tái lập 41,10,8,12: với mỗi ô, nếu Path thì tăng PathRemoved; else nếu Entry thì tăng EntryRemoved; else nếu Check thì tăng CheckRemoved; else nếu Read thì tăng ReadRemoved; else Add CellId. Các nhánh else bảo đảm mỗi ô bị loại chỉ gán cho cổng đầu tiên.

### 7.5. ReadInventory: đọc transform có giới hạn

ReadInventory nhận TargetVolume và ExpectedIds, trả bOk/Reason/Rows/Count. Mọi output ban đầu reset. Lấy Get Components By Class với InstancedStaticMeshComponent trên đúng TargetVolume; HISM là nhánh component phù hợp khi nó được trả trong tập này. Không gọi Get All Actors Of Class để gom instance từ Volume khác.

Giới hạn ComponentCount <= 8, tổng InstanceCount <= 400. Nếu không có component mà đang CaptureR01: OUTPUT_EMPTY. Nếu có component mesh khác ExpectedMesh kể cả số phần tử nhỏ: FOREIGN_MESH_COMPONENT. Component có InstanceCount=0 có thể còn tồn tại như tài nguyên output và vẫn phải có mesh hợp lệ; không nhầm một component rỗng với việc đã xác nhận toàn bộ 329 instance không còn trên owner.

Với mỗi component, đọc Get Instance Count trước vòng. Cộng total có kiểm cận trước khi duyệt. Dùng For Loop With Break index=0..Count-1 chỉ khi Count>0; không dùng LastIndex=-1 rồi trông chờ engine bỏ qua đúng ý. Mỗi index gọi Get Instance Transform với World Space=true. Boolean false dẫn READ_INSTANCE_FAILED, không dùng OutTransform mặc định.

Theo [GetInstanceTransform, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5), kết quả mặc định có thể là local nếu không bật world space và hàm trả bool thành công. Với mask world, đọc local rồi so trực tiếp sẽ làm sai cả một bộ transform dù tổng số vẫn đúng.

Với transform hợp lệ, thực hiện:

- Tất cả thành phần số hữu hạn; nếu NaN/Infinity: NONFINITE_TRANSFORM.
- Z gần 40 trong 0.1 cm; scale mỗi trục gần 0.8 trong 0.001, không scale âm.
- Rotation tương đương identity trong 0.1 độ. Không chỉ so Yaw rồi bỏ Pitch/Roll.
- i=Round((X+2850)/300), j tương tự với Y; i,j thuộc 0..19.
- Tính lại ExpectedX/ExpectedY từ i,j; sai lệch từng trục<=0.1 cm.
- CellId=20*i+j phải thuộc ExpectedIds và chưa có trong CandidateIds.
- Add Row và CellId, giữ thứ tự đọc chỉ để chẩn đoán, không dùng làm oracle.

Sau mỗi component, đọc lại Get Instance Count và xác nhận không đổi. Sau toàn bộ, lấy lại danh sách component và xác nhận cùng tập instance component đã đọc, cùng mesh/count; nếu drift: INVENTORY_CHANGED. Candidate chứa value row, nhưng danh sách ref local chỉ sống trong function.

Đếm UniqueCount phải bằng 329 và CandidateIds phải khớp ExpectedIds hai chiều: mỗi expected có trong candidate, mỗi candidate đã qua check. Không cần so hàng thứ 17 với hàng thứ 17 vì component/instance order có thể khác. Trả bOk=true chỉ sau các điều kiện tập.

### 7.6. CaptureR01: chấp nhận có thứ tự, thất bại không “vá” kết quả

Triển khai function Call In Editor này bằng các function ở trên. Nó không có latent node; người dựng phải đợi PCG xong trước khi gọi. Dùng local CandidateA/CandidateB và LocalReport, không viết trực tiếp Rows của CurrentReport trong các loop.

```text
CaptureR01:
    if bBusy: return REJECT_BUSY without changing report
    bBusy = true
    AttemptSerial += 1
    bReportUsable = false
    ValidateSource -> fail => Reject(reason)
    BuildExpectedR01 -> fail => Reject(reason)
    ReadInventory -> CandidateA; fail => Reject(reason)
    ReadInventory -> CandidateB; fail => Reject(reason)
    Compare by CellId and transform tolerances
    if different: Reject(INVENTORY_DRIFT)
    LocalReport = complete value-only report of CandidateB
    LocalReport.Outcome = ValidR01
    CurrentReport = LocalReport
    bReportUsable = true
    bBusy = false
```

Reject là function nội bộ tạo CurrentReport mới với AttemptSerial của lần này, Outcome=CaptureRejected, Reason chính xác, Rows rỗng và bReportUsable=false; sau đó bBusy=false. Nó không xóa output PCG. Nếu muốn giữ report đạt cũ để điều tra, copy nó sang History trước lời gọi và gắn Historical=true trong hồ sơ, không để nó vẫn mang nhãn “capture hiện tại”.

So hai candidate bằng CellId, không bằng vị trí hàng; với mỗi ID, so đủ Position/Rotation/Scale theo dung sai đã nêu. Đây là hai readback hữu hạn, không phải snapshot giao dịch được engine bảo đảm.

### 7.7. ObserveOwnerEmpty và ClearAudit

ObserveOwnerEmpty phục vụ bước sau Cleanup thủ công. Nếu bBusy=true thì REJECT_BUSY. Nếu TargetVolume invalid thì từ chối. Tăng AttemptSerial, bReportUsable=false; lấy các ISM component trên đúng owner, cận 8 component/400 instance. Tất cả count phải bằng 0 mới tạo report ObservedOwnerEmpty với RawCount=0. Có component còn instance thì report CaptureRejected/OWNER_NOT_EMPTY.

ClearAudit chỉ clear report/value arrays và bReportUsable, đưa Outcome về Empty khi không bBusy. Không reset AttemptSerial để hai hồ sơ cũ/mới khỏi trùng số; chỉ một instance Audit mới có serial khởi tạo lại. Nó không thay PCG, mask hoặc cây. EndPlay không có timer/dispatcher do Audit tạo cần dọn; nếu về sau thêm async, phải thiết kế vòng đời mới thay vì gọi function này như một giải pháp tổng quát.

## 8. Nghiệm thu trong Editor và giới hạn của lượt đi

### 8.1. Ba cổng cần đi qua độc lập

**Cổng dữ liệu:** source/graph được audit, đúng Debug Object và từng Keep khớp oracle. Bảng phải ghi NodeName, InputRevision, ExpectedCount, ObservedCount, EvidenceRef. Trước Generate, Observed là NOT RUN. Không gõ trước 329 vào cả hai cột rồi dùng ảnh cuối làm thủ tục.

**Cổng instance:** gọi CaptureR01 khi Editor yên, lưu AttemptSerial, Reason, toàn bộ CellId và transform. Một report đạt không có nghĩa source đã tốt ở mọi graph khác; nó chỉ khớp cấu hình R01 trong phạm vi owner đang đọc. Nếu OutputCount ở graph 329 nhưng inspector count 330, điều tra output cũ, component ngoài graph hoặc owner sai; không trừ tay một hàng.

**Cổng sử dụng:** cần một Character và cách điều khiển được chốt riêng. Đối chiếu collision thực của sàn, dải đi, bàn/biển và các proxy; đi từ Entry qua Check tới Read, thử dừng, quay và đọc bảng. Ghi engine/build, capsule/camera/input và Observed. Chưa chạy thì giữ Traversal=NOT RUN, Readability=NOT TESTED. Không suy các trạng thái này từ capture transform.

Nhân vật có thể đi xuyên proxy No Collision dù proxy che hình. Đây là lý do không dùng một lượt không bị chặn làm chứng nhận khoảng trống nhìn. Ngược lại, proxy không lấn vùng XY nhưng bàn checkpoint tự chặn lối thì graph cây không giải thích được lỗi ấy. Tách phạm vi bằng chứng giúp giao đúng phần sửa.

### 8.2. Mẫu hồ sơ bàn giao

```text
FixtureRevision=CZ-R01
EngineVersion=<bản đang dùng>; PluginVersion=<nếu có khác>
Graph/Map/Mask/Mesh revision=<giá trị thật>
CaseId=<mã ca>; AttemptSerial=<mã lần đọc>
SourceAudit=<nguồn kiểm và thời điểm>
NodeCounts: Expected / Observed / Evidence
Inventory: ExpectedIds / ObservedIds / Reason
Traversal=NOT RUN
Readability=NOT TESTED
Cost=NOT MEASURED
Unknowns=<điều chưa được xác nhận>
```

## 9. Bộ ca độc lập và điều kiện phục hồi

Mỗi ca bắt đầu từ CZ-R01 đã lưu, trừ chuỗi được nêu rõ. Ca cố ý làm sai phải khôi phục nguồn trước ca tiếp theo; không mang mask bị hở sang ca scale rồi diễn giải sai khác như tác động riêng của scale. Tất cả Observed hiện là **NOT RUN**.

| ID | Điều kiện / thao tác | Expected và giới hạn |
|---|---|---|
| C01 | Dựng baseline, Inspect SourceGrid/RaisePivot | 400 ô đúng tọa độ; chưa kết luận output mesh |
| C02 | Baseline qua bốn Keep | 359,349,341,329 tại đúng filter, không đếm nhầm Difference zero rows |
| C03 | Baseline Generate rồi CaptureR01 | ValidR01 với 329 ID và transform đúng nếu dữ kiện thực khớp; không tự báo traversal |
| C04 | Bỏ Actor Tag của Mask_Entry | Source validation từ chối MASK_REGISTRY_MISMATCH; không dùng graph có thể vẫn sinh làm kết quả đạt |
| C05 | Tạo bản sao Mask_Check với cùng tag | Từ chối dù hai mask cùng vị trí và tập cuối có thể chưa đổi |
| C06 | Tắt Closed Loop của Mask_Read | SPLINE_SCHEMA_MISMATCH trước diễn giải Generate |
| C07 | Đổi một point PATH sang Curve | Không còn R01; geometry/schema audit từ chối, không coi hình “gần giống” là đủ |
| C08 | Dời RouteRef mà không sửa mask | ValidateSource từ chối; không có cập nhật mask tự động |
| C09 | Nối bypass Keep_Check trong graph | Tập cuối không khớp ExpectedIds; giữ các ô lọt CheckUse/mask để điều tra |
| C10 | Giữ zero rows nhưng bỏ Density Filter trước spawner | Inspect dữ liệu và inventory phải đối chiếu lại; không dựa vào việc point màu đen “chắc không spawn” |
| C11 | Đặt output scale 1 thay 0.8 | Capture từ chối WRONG_HEIGHT_SCALE_ROTATION; cận mesh 60 không còn phù hợp |
| C12 | Dịch một instance hợp lệ sang ô cấm bằng công cụ chỉnh cảnh | Capture từ chối; inspector không kéo nó lại hay xóa hộ |
| C13 | Thay một ô hợp lệ bằng ô hợp lệ khác đã có | DUPLICATE_CELL hoặc thiếu coverage; count 329 không cứu tập sai |
| C14 | Thêm component ISM mesh khác trên V_ClearZone | FOREIGN_MESH_COMPONENT, không lọc bỏ component lạ cho đủ số |
| C15 | ReadInstance trả false ở một row trong kiểm logic giả lập | Reject READ_INSTANCE_FAILED, report không công bố candidate dở; ghi logic-only, không gọi đây là lỗi engine đã tái hiện |
| C16 | Cleanup thủ công rồi ObserveOwnerEmpty | ObservedOwnerEmpty khi count 0; CaptureR01 riêng phải từ chối OUTPUT_EMPTY |
| C17 | ClearAudit sau capture đạt | Chỉ report Empty; cây và mask không đổi |
| C18 | Cleanup và Generate lại cùng nguồn, capture mới | So theo CellId, không theo instance order; report có AttemptSerial mới |

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có cây trên đường dù spline đã vẽ | Đường tâm mở không tạo diện tích loại, nên graph không có hành lang để trừ | Inspect nhánh Surface_Path; dựng mask kín đúng các đỉnh, không chỉ tăng độ dày nét |
| Vườn gần như biến mất | Đảo Source/Differences hoặc đường bao nối chéo khiến miền giữ bị hiểu sai, làm mất các ô vốn được phép | Trace từng pin, xem polygon top view và kiểm các Keep theo thứ tự; tìm cổng sai đầu tiên trước khi đổi mask |
| Có 400 hàng sau Difference nên báo không lọc | Keep Zero Density Points giữ hàng density 0; nhầm bảng trung gian thành tập cho spawn | Xem density, đếm ở Keep filter, giữ nhãn node trong Evidence |
| Tâm ngoài nhưng lá vẫn vào vùng đọc | Scale/mesh hoặc dịch sau filter vượt cận phủ đã dùng, nên tâm hợp lệ vẫn tạo footprint lấn chỗ sử dụng | Audit mesh cuối và transforms, tính lại R+M và cận dịch; không sửa mask bằng mắt rồi giữ revision cũ |
| Chỉ checkpoint không còn bảo vệ | Getter đọc sai tag hoặc source thiếu làm nhánh loại không có dữ liệu, nên graph có thể giữ các ô trước bàn dù các vùng khác đúng | Kiểm cardinality/tag và component đúng ở getter; khôi phục nguồn CHECK rồi đối chiếu Keep_Check, không tăng mật độ để che thiếu mask |
| Dời spline mà cây không tránh | Đường tâm và mask không tự liên kết trong artifact, nên source đã không đồng bộ | Cập nhật hợp đồng/tọa độ/mask/oracle cùng revision rồi sinh lại |
| Inspector báo mọi ô lệch | Đọc local transform như world hoặc đổi Actor transform làm hệ quy chiếu khác | Bật World Space ở getter, khôi phục identity source và kiểm một row trước khi suy toàn bộ |
| Count 329 nhưng vẫn sai bố cục | Thiếu một ô và dư một ô có thể bù số lượng; count mất thông tin tập | Kiểm unique CellId và membership hai chiều, giữ row vi phạm thay vì chỉ summary |
| Đường cong “ăn” khác vùng dự kiến | Đổi interpolation nhưng còn dùng oracle polygon thẳng khiến miền và dữ kiện không còn cùng mô hình | Trở về Linear hoặc thiết kế/test mô hình đường cong mới với revision riêng |
| Generate mới nhưng ảnh không đổi | Output cũ, Debug Object khác hoặc graph không nối tới Output che tác dụng sửa, khiến kết luận bị gắn cho nhầm nguồn hay lần sinh | Audit owner/graph, Cleanup đúng phạm vi rồi Generate, Inspect node đang hoạt động; lưu revision/AttemptSerial thay vì so hai ảnh không nhãn |
| Capture thành công cũ vẫn được dùng sau sửa | Nhầm lịch sử với snapshot hiện tại dẫn tới chứng nhận một cảnh chưa đọc | Đánh report cũ historical, capture mới đầy đủ; thất bại mới phải giữ unusable |
| Đi qua được nên ký dễ đọc/dễ dùng | No Collision và transform không đo được khả năng hiểu biển hoặc điều khiển | Tách traversal/reading protocol, giữ NOT TESTED tới khi có quan sát phù hợp |

## 11. Mở rộng có điều kiện

**Nhiều mesh:** tính cận phủ sau scale/dịch cho từng loại. Có thể dùng cận lớn nhất, hoặc chọn loại trước rồi lọc bằng cận riêng. Cả graph, inspector và oracle phải cùng biết policy; không chọn một cây rộng hơn sau cổng loại mà giữ cận cũ.

**Đường cong hoặc nhiều tầng:** thiết kế lại diện tích offset, góc nối, đầu mút và sai số. Mặt top-down không phân biệt một tuyến trên cầu với tuyến dưới đất cùng XY. Projection sau lọc cũng có thể đổi footprint. Không lấy polygon chữ L làm thuật toán cho mọi spline.

**Runtime:** cần phiên sinh, ownership, completion, stale callback và đóng/hủy có bằng chứng. Inspector đồng bộ trong Editor không thay hợp đồng ấy. Không gọi Generate trên Tick để vá một nguồn chưa được định nghĩa.

**Chi phí:** 400 điểm và 329 proxy là kích thước fixture, không phải benchmark. Chỉ kết luận từ cặp đo cùng môi trường, nguồn và protocol; hiện Cost=NOT MEASURED.

## 12. Bài thực hành

Từng đề dùng dữ kiện riêng, không cộng dồn thay đổi. Viết bảng hoặc phép tính trước khi mở đáp án. Các đề đi từ đọc dữ kiện, kiểm transform tới quyết định mở rộng; không cần chạy Unreal để giải phần logic.

### Bài 1 — Điểm hay vùng?

Một người dựng gắn tag CZ_MASK_PATH lên BP_ClearRoute mở, bật nét debug rộng 600 rồi xóa Mask_Path. Họ nói “vùng đường đã rộng sáu mét”. Chỉ ra ít nhất ba giả định sai; nêu bước kiểm nguồn phải từ chối trước khi nhìn kết quả cây.

### Bài 2 — Kiểm một CellId

Cho i=10,j=10 và i=18,j=13. Tính XY/CellId của từng điểm theo R01, rồi xét chúng được giữ hay bị loại. Ghi tên miền khiến quyết định ấy có hiệu lực; không dựa vào ảnh debug hoặc InstanceIndex.

### Bài 3 — Mesh đổi, mask giữ

Asset mới sau scale có bán kính phủ XY 95 cm, độ dịch ngẫu nhiên sau lọc tối đa 30 cm theo hướng bất kỳ; vẫn muốn khoảng đệm 50 cm. Người dựng muốn giữ mức nới 110. Tính cận nới bảo thủ cần xem xét và mô tả hai thay đổi ngoài việc nhập con số mới.

### Bài 4 — Số lượng đúng nhưng tập sai

Expected có 329 ID. Capture cũng 329 row, nhưng ID 17 xuất hiện hai lần và một expected ID khác không có. Một đồng nghiệp đề nghị bỏ hàng trùng rồi đánh ValidR01 vì “chỉ lệch một cây”. Hãy viết quyết định, Reason phù hợp, dữ liệu cần giữ và cách phục hồi nguồn.

### Bài 5 — Bàn giao một thay đổi tuyến

R02 dời đoạn ngang của đường tâm thêm 300 cm về phía bắc, nhưng nhóm mới chỉ sửa Route spline. Lập bảng việc cần làm cho nguồn/mask, graph/oracle, capture và sử dụng; nêu phần nào hiện có thể kết luận, phần nào phải hoãn. Mỗi hàng nộp gồm thay đổi cần kiểm, bằng chứng phải có và điều kiện dừng. Người nhận còn đề nghị giữ report R01 làm nghiệm thu vì tổng số cây có thể vẫn là 329: hãy quyết định riêng về quyền dùng report ấy. Không tự bịa kết quả Generate hoặc lượt đi.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1.** Nét debug không có diện tích dữ liệu 600; spline mở không phải đường bao kín; Actor tag đúng chữ không biến loại dữ liệu thành một mask phù hợp. Registry/refs phải phát hiện Mask_Path thiếu hoặc trỏ sai class, rồi schema closed/count/geometry phải kiểm đúng BP_ClearMask. Không Generate vườn chưa có nguồn bảo vệ rồi lấy mật độ thấp làm kết quả tạm đạt.

**Bài 2.** i=10,j=10 cho (150,150), CellId 210; nó thuộc PATH dọc và CHECK nên bị loại, PATH là cổng đầu tiên. i=18,j=13 cho (2550,1050), CellId 373; nó ngoài PATH ngang vì X>2510 nhưng nằm trong READ với X 1840..2960 và Y 590..1810, nên bị READ loại. Không có điểm nào được giữ trong hai trường hợp này; việc chúng nằm ngoài một mask riêng chưa đủ.

**Bài 3.** Cận theo mô hình đĩa là 95+30+50=175 cm. Có thể đưa dịch lên trước phép loại hoặc cộng đầy đủ cận dịch vào mask; cần chốt thứ tự. Sau đó cập nhật đường bao/revision, oracle tập, scale/mesh audit và ca biên, Generate/capture lại. Con số 175 không tự xác nhận cây mới có đúng bán kính 95 hoặc được đặt đúng sau graph.

**Bài 4.** Reject DUPLICATE_CELL; capture không đủ coverage dù count khớp. Giữ AttemptSerial/Reason, report hiện tại unusable, bảo lưu candidate lỗi như chẩn đoán riêng nếu có, không công bố một bộ ValidR01 đã cắt hàng. Audit graph/output cũ hoặc mutation, phục hồi nguồn rồi Generate/capture đủ tập. Bỏ hàng trùng sẽ để 328 row, không khôi phục được ID thiếu.

**Bài 5.** Nguồn: chốt R02 và kiểm quan hệ tuyến–vùng sử dụng; tính mask PATH nới lại và xem Check/Read còn ở đúng chức năng không. Graph/oracle: cập nhật nguồn tag/shape nếu cần, lập expected set và các stage count mới trước khi quan sát. Capture: dùng validator R02 thay vì bỏ qua validator R01, đọc đủ tập/footprint. Sử dụng: kiểm lại đường tới bàn/biển, chỗ quay/đọc và tín hiệu chỉ dẫn. Hiện chỉ kết luận nguồn R01 không còn đồng bộ; chưa biết cây sinh hay trải nghiệm của R02. Giữ Generate=NOT RUN, Traversal=NOT RUN, Readability=NOT TESTED cho phần chưa làm. Rubric bàn giao phải tách bốn hàng: tọa độ/mask khớp tuyến R02; expected set và stage count suy độc lập; capture đủ IDs/transforms theo validator R02; điều kiện tới/đứng/đọc được quan sát riêng. Thiếu bằng chứng ở hàng nào dừng kết luận hàng đó. Report R01 chỉ còn là lịch sử của R01, kể cả R02 tình cờ cũng có 329 instance; count bằng nhau không tạo lại quan hệ nguồn–kết quả.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao một điểm đã bị trừ có density 0 còn nằm trong bảng Difference chưa chứng minh bộ lọc thất bại?
2. Vì sao R và M phải được ghi riêng, dù cuối cùng cùng được cộng vào 110 cm?
3. Khi nào phải so tập CellId thay vì hàng tương ứng của hai mảng?
4. Tag trùng nhưng mask trùng hình có thể không đổi tập cuối. Vì sao vẫn phải từ chối?
5. Inspector chỉ đọc hai lần trong một function có tạo snapshot giao dịch tuyệt đối không?
6. Một capture ValidR01 cho phép công bố chính xác những gì, và chưa cho phép công bố điều gì?

<details>
<summary>Tự đối chiếu và giải thích</summary>

1. Keep Zero Density Points có thể giữ hàng để Inspect. Cần xem density và đầu ra Keep; tập được phép spawn được chốt sau Density Filter, không từ sự hiện diện một hàng.
2. R là cận phủ của asset theo biến đổi được phép; M là khoảng đệm thiết kế. Đổi mục tiêu mỹ thuật không xóa yêu cầu không giao hình; đổi mesh cũng không tự thay chủ ý khoảng đứng. Ghi riêng giúp biết phải sửa điều gì.
3. Khi engine chia component hoặc thứ tự instance khác nhau. CellId suy từ tọa độ đã kiểm, unique trong fixture; InstanceIndex chỉ là địa chỉ đọc của thời điểm ấy, không là danh tính bền.
4. Source registry không còn duy nhất, việc sửa một bản có thể không sửa bản kia và provenance mơ hồ. Tập hiện tại giống không chứng minh đầu vào đúng hợp đồng.
5. Không. Nó phát hiện một số drift về tập/transform, còn người dựng vẫn phải chốt thời điểm Editor yên. Thay đổi rồi trở lại giữa lần đọc có thể không được thấy; không gọi đây là bảo đảm đồng bộ engine.
6. Nó xác nhận bộ giá trị đọc trên owner tại thời điểm capture khớp lưới/miền/transform R01 trong dung sai và các cổng nguồn đã khai báo. Chưa xác nhận renderer, traversal, đọc hiểu, mọi mesh tương lai, chi phí hoặc provenance độc lập chỉ bằng transform. Bàn giao report cùng audit/unknowns.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] H1, phạm vi và fixture thống nhất: virtual garden, Editor-only, không runtime regeneration.
- [ ] Đơn vị, full size và extents không bị nhập làm một.
- [ ] Mesh sau scale có cận phủ được kiểm, không chỉ nhìn thumbnail.
- [ ] Route mở khác bốn mask kín, không có mask tự cập nhật chưa được triển khai.
- [ ] Mỗi Actor Tag mask chỉ có một nguồn đúng ref, control points Linear và đúng thứ tự.
- [ ] Lưới source có 400 ô đúng tọa độ; Expected không lấy từ Observed.
- [ ] Đếm tại Keep filter, hiểu rõ Keep Zero Density Points và density.
- [ ] Không có dịch/scale/mesh ngoài hợp đồng sau phép loại.
- [ ] Output thuộc đúng V_ClearZone; component/mesh lạ không bị bỏ qua.
- [ ] Capture đọc World Space, kiểm bool, unique IDs và coverage toàn bộ.
- [ ] Candidate lỗi không trở thành report usable; snapshot cũ có nhãn lịch sử.
- [ ] Cleanup/ObserveOwnerEmpty khác ValidR01 và không chứng minh memory reclaimed.
- [ ] Các ca thay nguồn độc lập, được phục hồi trước ca tiếp theo.
- [ ] Sáu cổng bàn giao có bằng chứng cùng revision; phần thiếu không được bù bằng ảnh hoặc số lượng đúng.
- [ ] Thay tuyến/mesh có model và oracle revision mới; report cũ giữ nhãn lịch sử, không làm kết quả hiện tại.
- [ ] Traversal, đọc hiểu, cost và runtime chưa thực hiện giữ đúng nhãn NOT RUN/NOT TESTED/NOT MEASURED.

## 15. Tài liệu tham khảo

- [PCG Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-overview?application_version=5.6): thao tác graph/component và debug; không thay hồ sơ nguồn riêng của fixture.
- [PCG Node Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6): đối chiếu các loại node/filter/spawner khi dựng dây dữ liệu, không suy ý nghĩa chỉ từ tên hiển thị tự đặt.
- [Spline Component Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-spline-component-property-reference-in-unreal-engine?application_version=5.6): kiểm transform, Closed Loop và Linear; debug width không phải diện tích.
- [PCGGetSplineSettings — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGGetSplineSettings?application_version=5.5): tra selector/chế độ lấy spline. Trang schema chỉ để đối chiếu thuộc tính, không cần chạy Python.
- [PCGCreateSurfaceFromSplineSettings — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGCreateSurfaceFromSplineSettings?application_version=5.6): phạm vi mặt top-down từ spline kín và giới hạn xấp xỉ.
- [PCGDifferenceSettings — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGDifferenceSettings?application_version=5.5): mode và zero density là các thuộc tính riêng, cần ghi rõ ở graph.
- [PCGCreatePointsGridSettings — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGCreatePointsGridSettings?application_version=5.5): kiểm coordinate space, point position và bounds của tập nguồn.
- [GetInstanceTransform — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5): đọc transform có bool thành công và lựa chọn world/local; không dùng output mặc định khi đọc lỗi.

Các dải màu audit là No Collision; một Character đi qua vẫn chưa xác nhận chữ dễ đọc hoặc mọi người dùng đều thao tác tốt.

Các nguồn đã được đối chiếu ở nhánh phiên bản ghi trong liên kết. Recipe là thiết kế của bài, không phải project mẫu đã được Epic hoặc người viết chạy xác nhận. Khi engine cài thực khác, ghi version/node/pin và kiểm lại hành vi trước khi giữ oracle hay tuyên bố tương thích.
