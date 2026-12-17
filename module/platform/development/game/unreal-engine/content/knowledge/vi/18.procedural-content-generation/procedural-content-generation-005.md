# Kiểm tra cây mọc chồng khi sinh lại nội dung ở ranh giới hai vùng streaming

> **Trọng tâm:** Hai vùng có thể nhìn đẹp khi mở riêng nhưng sinh hai cây vào cùng một vị trí khi cùng hiện diện. Một lần Generate không làm số Actor tăng cũng chưa chứng minh ranh giới đúng: vùng còn lại có thể đang bị ẩn, bộ đếm có thể đọc nhầm world hoặc dữ liệu cũ chưa được loại khỏi báo cáo.
>
> **Nguyên tắc cốt lõi:** Chốt quyền sở hữu không gian và danh tính mẫu trước khi so kết quả. Kiểm riêng đầu ra sinh mới, tài nguyên đang hiện diện và bản ghi lịch sử; không dùng việc cây biến mất khỏi ảnh làm bằng chứng Cleanup hay unload đã hoàn tất.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tách ranh giới thiết kế, phạm vi PCG, quyền sở hữu Actor và trạng thái streaming.
- Dựng hai vùng vườn ảo có miền tâm cây không chồng nhau và có cận khoảng cách tính được.
- Kiểm tập đầu ra theo ô chuẩn, phát hiện ô trùng, cây ngoài hợp đồng và cặp vi phạm khoảng hở.
- Sinh lại riêng từng vùng, giữ vùng kia làm đối chứng và so theo danh tính ô thay vì thứ tự Actor.
- Thử các trạng thái nạp A, B, cả hai và không vùng nào mà không mang reference cây qua một lần unload.
- Bàn giao bằng chứng có nguồn, revision, thao tác, số đếm và giới hạn xác nhận rõ ràng.

Bài thuộc **Sinh môi trường với PCG** trong module Unreal Engine với Blueprint và C++. Ví dụ là vườn cây đồ chơi trang trí của bảo tàng ảo, không mô phỏng sinh học hoặc thiết kế cây thật. Chọn Blueprint và graph PCG để tập trung vào hợp đồng dữ liệu; các tên hàm Museum trong bài là hàm người học tự dựng theo recipe.

**Giới hạn xác nhận:** đây là đặc tả để triển khai, chưa tạo project, biên dịch Blueprint, sinh cây trong Editor, chạy PIE/Standalone, cook hoặc đo hiệu năng. Tất cả hàng thực nghiệm bắt đầu **NOT RUN**. Các số lượng và khoảng cách tính dưới đây là oracle từ dữ kiện, không phải kết quả đã quan sát.

## 1. Bối cảnh và phạm vi: vì sao lỗi hay nằm ở mép?

Nhóm nội dung chia một vườn thành phần A ở phía tây và phần B ở phía đông. Hai người có thể chỉnh hai phần riêng. Khi cần nhìn toàn khu, cả A và B cùng được nạp. Nếu mỗi graph lấy cả một dải quanh X=0, mỗi người đều thấy “mình có đủ cây”, nhưng tập hợp có thể chứa hai bản sao hoặc hai tán cây đan vào nhau.

Có ít nhất bốn kiểu sai khác:

1. **Hai graph cùng nhận một vị trí:** mỗi graph đúng theo vùng riêng của mình nhưng quy tắc phân chia không loại trừ nhau.
2. **Tài nguyên cũ và mới cùng tồn tại:** một nguồn sinh hai thế hệ do đường quản lý đầu ra hoặc thao tác không đúng.
3. **Chỉ báo cáo bị cộng dồn:** thế giới đúng nhưng inspector append dữ liệu của nhiều lần đọc vào một tập “hiện tại”.
4. **Đang nhìn một tập không đầy đủ:** A hiện, B ẩn hoặc chưa nạp; không thấy chồng chỉ vì nửa dữ liệu chưa tham gia.

Không sửa cả bốn bằng một nút Self Pruning. Cắt giao nhau trong từng nhánh không tự kiểm được quan hệ giữa hai tập độc lập; xóa cây tay có thể làm ảnh tạm đẹp nhưng phá nguồn tái sinh; chỉ giảm density có thể giảm xác suất thấy lỗi mà không sửa quyền sở hữu.

### 1.1. Chọn hai sublevel để cô lập vấn đề

Sản phẩm dùng **hai sublevel streaming tường minh**, không bật World Partition. Mỗi sublevel có một PCG Volume không partitioned, một graph sinh cây trong Editor và đầu ra Actor có thể kiểm kê. Hai vùng này thực sự được nạp/gỡ khi chạy, nhưng không được gọi là hai cell World Partition.

Có hai vòng thử, với mục tiêu khác nhau:

- **Editor:** Generate, force Generate và Cleanup riêng A/B; luôn nạp và hiện cả hai sublevel khi kiểm ranh giới. Đây là vòng kiểm sinh lại.
- **Runtime:** nạp/gỡ các đầu ra đã sinh và lưu; không gọi PCG Generate ở runtime. Đây là vòng kiểm đầu ra qua streaming và cách công cụ đọc lại tập hiện tại.

Cách tách này cố ý giảm biến số. Nó không nghiệm thu Runtime Generation Scheduler, hierarchical PCG, HLOD hoặc chiến lược cache của World Partition. Nếu dự án dùng các hệ đó, cần thêm ma trận tại chính cấu hình ấy, không đổi nhãn kết quả của fixture này.

Theo [Level Streaming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine?application_version=5.6), sublevel loại Blueprint có thể được điều khiển nạp/gỡ tường minh. Bài dùng cơ chế ấy để định nghĩa đúng hai đơn vị hiện diện có tên.

## 2. Mô hình tư duy: năm lớp cần giữ riêng

### 2.1. Miền thiết kế và miền tâm

Miền thiết kế là hình chữ nhật chia trách nhiệm giữa người biên soạn. Miền tâm là tập vị trí được phép đặt gốc cây. Tán có bề rộng, nên tâm nằm phía A chưa đủ bảo đảm tán không tràn hoặc chạm cây của B.

Bài chọn lưới tâm lùi khỏi mép, cộng jitter hữu hạn. Nhờ đó kiểm được cận xấu nhất mà không dựa vào một seed trông thuận mắt. Đó là một cách dựng fixture, không phải yêu cầu mọi rừng trong game phải dùng lưới.

### 2.2. Điểm PCG và Actor được sinh

Một point có transform, seed và các thuộc tính. Một Actor là đối tượng của world, thuộc một Level và có quan hệ attachment. Không đồng nhất point seed với GUID bất biến của Actor, không suy count Actor từ số dấu debug nếu chưa kiểm spawner.

Để inspector đơn giản, bài dùng **Spawn Actor / No Merging / Attached** thay cho ISM. Đây là lựa chọn dạy học với 80 cây đồ chơi, không phải khuyến nghị hiệu năng cho số lượng lớn. Node có những chế độ gộp khác nhau; xem [UPCGSpawnActorSettings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGSpawnActorSettings?application_version=5.5).

### 2.3. Cây trùng, cây gần nhau và giao tán

Ba phép kiểm trả lời ba câu khác nhau:

- **Ô bị nhận nhiều lần:** cùng GlobalCellId có nhiều Actor. Dù hai tán chưa chạm, hợp đồng “một cây mỗi ô” đã sai.
- **Tâm gần như trùng:** hai tâm cách nhau không quá 0,5 cm theo XY. Đây là ứng viên trùng vị trí, không tự chứng minh chúng được sinh bởi cùng một lần Generate.
- **Khoảng hở không đạt:** khoảng cách tâm nhỏ hơn tổng bán kính footprint cộng khoảng hở yêu cầu. Đây là vi phạm cận bảo thủ của fixture, không phải phép đo chính xác giao bề mặt mesh.

Bán kính bao có thể báo cặp cần kiểm dù mesh thật chưa chạm. Ngược lại, bán kính nhập thấp hơn asset thực có thể bỏ sót. Vì vậy oracle mesh và contract scale là đầu vào cần audit.

### 2.4. Vòng đời đầu ra và vòng đời báo cáo

Actor được hủy hoặc vùng bị gỡ không khiến một row Struct tự biến mất. Báo cáo trước vẫn hữu ích nếu được ghi nhãn lịch sử. Sai là dùng row ấy trong tập “đang hiện diện” hoặc giữ Actor reference rồi dereference sau unload.

Bài chỉ lưu giá trị: Region, ô, transform, bán kính và nhãn chẩn đoán. Object ref chỉ tồn tại trong một hàm capture đồng bộ, không qua Delay/Timer. Mỗi lần capture dựng mảng candidate mới từ world, không append vào capture trước.

### 2.5. Sự lặp lại có điều kiện

Cùng seed chỉ có ý nghĩa khi giữ nguyên graph/node settings, nguồn, transform, thứ tự/cấu trúc sinh điểm và phiên bản. Hai graph khác nhau có cùng số seed không phải cùng thí nghiệm.

Mục tiêu baseline: cùng cấu hình và cùng vùng được sinh lại phải giữ tập ô; transform được so với dung sai đã chốt. Khi đổi seed, vẫn giữ coverage và khoảng hở, nhưng **không bắt buộc mọi cây đổi**. Một số kết quả ngẫu nhiên có thể trùng hợp; không tuyên bố seed “hỏng” chỉ vì một row giống trước.

## 3. Quy trình có cổng kiểm

```mermaid
flowchart TD
    A[Chốt revision và hai miền sở hữu] --> B[Audit cây và cận footprint]
    B --> C[Dựng graph A và B độc lập]
    C --> D[Inspect điểm trước spawner]
    D --> E[Generate A rồi B trong Editor]
    E --> F[Capture mới từ world]
    F --> G{Nguồn và membership hợp lệ?}
    G -->|Không| H[Giữ CaptureInvalid cùng lý do]
    G -->|Có| I[Kiểm ô và khoảng hở toàn tập]
    I --> J[Lưu baseline chỉ giá trị]
    J --> K[Sinh lại riêng một vùng]
    K --> L[Capture và so theo GlobalCellId]
    L --> M[Lưu lại rồi đóng mở nguồn]
    M --> N[Thử None A Both B Both]
    N --> O[Đọc flags và capture mới]
    O --> P{Đủ bằng chứng từng cổng?}
    P -->|Chưa| Q[NOT RUN hoặc chưa kết luận]
    P -->|Đủ| R[Bàn giao kết quả cùng giới hạn]
```

Đường sai không tự nối lại vào PASS. CaptureInvalid vẫn có count thô và lý do để điều tra, nhưng không đủ tư cách baseline hoặc bằng chứng “không chồng”. Nếu người dựng sửa nguồn, quay lại audit và tạo revision mới.

## 4. Sản phẩm mẫu: Museum Garden Seam Lab

### 4.1. Danh mục asset và nơi sở hữu

| Asset / instance | Nơi đặt | Vai trò |
|---|---|---|
| L_SeamHost | Persistent | Sàn, ánh sáng, observer, Manager, PC |
| L_GardenA | Sublevel A | PCGVolume_A và đầu ra A |
| L_GardenB | Sublevel B | PCGVolume_B và đầu ra B |
| PCG_Seam_A / PCG_Seam_B | Content | Hai graph cùng cấu trúc, khác class/seed vùng |
| BP_SeamTreeBase | Content | Cây đồ chơi không Tick, không state runtime |
| BP_SeamTreeA / BP_SeamTreeB | Con của Base | Nhận diện vùng bằng class, nhãn A/B |
| BP_SeamAuditBase | Content | Hàm capture và compare chỉ đọc |
| BP_SeamEditorAudit | Host, Editor | Call In Editor để capture hai snapshot |
| BP_SeamRuntimeManager | Host | Single-flight streaming và capture theo mask |
| BP_SeamObserver / BP_SeamPC / WBP_SeamStatus | Host | Góc nhìn, input, báo trạng thái |

Dùng project có plugin PCG được bật; khởi động lại Editor nếu được yêu cầu. Không trộn PCG GPU, hierarchical generation, partitioned volumes hoặc runtime PCG trong fixture. Ghi EngineVersion và tên backend/graph đang dùng vào manifest.

### 4.2. Hình học và đơn vị

Dùng cm, trục Z lên, mọi Level transform identity, không origin rebasing.

| Thành phần | Tâm | Kích thước / cấu hình |
|---|---|---|
| Floor persistent | (0,0,-20) | (5200,2000,40), mặt trên Z=0 |
| Miền A | X từ -2400 tới 0 | Y từ -750 tới 750 |
| Miền B | X từ 0 tới 2400 | Y từ -750 tới 750 |
| PCGVolume_A | (-1200,0,0) | Bounds đầy đủ (2400,1500,400) |
| PCGVolume_B | (1200,0,0) | Bounds đầy đủ (2400,1500,400) |
| Đường vạch mép | X=0 | Chỉ một mesh mỏng không collision |
| Observer | (0,-2400,1600) | Nhìn về (0,0,100), không điều khiển chuyển động |

Bounds Z của hai volume chứa cây và các điểm trên sàn; không coi kích thước brush là Scale của Actor. Actor scale đều (1,1,1), rotation (0,0,0). Mặt bằng vườn là dữ kiện phần mềm, không phải tiêu chuẩn khoảng cách ngoài đời.

L_GardenA và L_GardenB được thêm vào Host qua Levels window, streaming method **Blueprint**, ban đầu không tự loaded/visible trong game. Không gán Level Streaming Volume, không Always Loaded. Khi biên soạn, có thể mở cả hai để audit; trạng thái mở trong Editor không thay cấu hình runtime.

### 4.3. Cây đồ chơi và bán kính bao

BP_SeamTreeBase có SceneRoot, hai StaticMeshComponent:

| Component | Mesh nguồn đã kiểm bounds | Relative location | Scale |
|---|---|---|---|
| Trunk | Cube 100 cm mỗi chiều | (0,0,60) | (0,2;0,2;1,2) |
| Crown | Sphere đường kính 100 cm | (0,0,130) | (1,1,1) |

Các số thập phân trong Details nhập theo định dạng máy; bảng dùng dấu phẩy trong diễn giải. Với Trunk, kích thước cuối là 20×20×120 cm; Crown có footprint tròn bán kính 50 cm trước scale Actor. Root không dịch tương đối, mesh không animation/WPO; collision No Collision, mobility Static, không simulate, Tick off, không Construction Script tự sinh component.

Hai child Blueprint chỉ đổi material và TextRender nhãn A hoặc B nằm trong footprint đã audit. Nếu TextRender kéo dài hơn footprint thị giác, không dùng nó trong phép kiểm tán; ghi riêng đây là nhãn chẩn đoán. Không thêm PCGComponent vào cây để tránh sinh đệ quy.

Uniform Actor scale cho phép 0,9–1,1, nên radius bảo thủ của tán là **55 cm**. Nếu mesh thật khác, kiểm bounds nguồn rồi sửa manifest/radius và oracle trước khi chạy; không sửa radius thấp xuống để bảng xanh.

### 4.4. Tập ô chuẩn

Mỗi vùng có 8 cột × 5 hàng, tổng 40 cây. Chỉ số i=0..7, j=0..4.

```text
A: BaseX = -2400
B: BaseX = 0
CenterX = BaseX + 150 + 300*i
CenterY = -600 + 300*j
CenterZ = 0
ActualX = CenterX + JitterX, JitterX trong [-20,20]
ActualY = CenterY + JitterY, JitterY trong [-20,20]
GlobalColumn = i nếu A, 8+i nếu B
GlobalCellId = 5*GlobalColumn + j       // 0..79
```

GlobalCellId do inspector tính từ vị trí và class vùng, không phải Actor name hoặc index từ Get All Actors. Giữ Region và i/j bên cạnh mã số để đọc hồ sơ.

Lưới chuẩn chưa jitter có cột cuối A tại -150, cột đầu B tại +150. Sau jitter, hai tâm đối diện vẫn cách theo X ít nhất 260 cm. Cùng vùng, hai ô kề theo X hoặc Y cũng cách ít nhất 260 cm. Với tổng hai radius tối đa 110 cm, khoảng hở bảo thủ tối thiểu là **150 cm**.

Bài đặt ClearanceRequired=100 cm. Cận 150 lớn hơn yêu cầu, còn 50 cm dự phòng số học; không diễn giải thành dung sai cho phép nguồn sai 50 cm. Dung sai kiểm biến đổi vẫn rất nhỏ như mục 6.

Vùng kiểm mép dùng |X|≤400 và -750≤Y≤750. Baseline có đúng 10 tâm trong dải ấy: năm A cột i=7 và năm B cột i=0. Dải này phục vụ báo cáo riêng; phép kiểm khoảng hở vẫn chạy **toàn bộ 80 cây**, không bỏ cặp ngoài dải.

### 4.5. Vì sao chọn các giới hạn này?

| Quyết định | Lý do | Điều đánh đổi |
|---|---|---|
| Hai sublevel tường minh | Cố định đơn vị nạp/gỡ và thứ tự thử | Chưa đại diện WP scheduler |
| Cây Actor nhỏ, không gộp | Đọc được class/parent/level từng cây | Không dùng để ước lượng chi phí ISM |
| Ô chuẩn + jitter hữu hạn | Có identity và cận xấu nhất tính tay | Mẫu mang tính fixture, chưa tự nhiên như rừng lớn |
| Không Self Pruning trong baseline | Không để node cắt điểm che lỗi quyền sở hữu | Phải giữ miền sinh đúng từ đầu |
| Sinh trong Editor, stream đầu ra đã lưu | Tách lỗi regeneration khỏi lịch sinh runtime | Cần protocol mới cho runtime generation |
| Snapshot chỉ giá trị | Không giữ Actor vùng cũ sống trong báo cáo | Mỗi capture phải resolve lại |
| Đếm đủ tập trước khi so ảnh | Tập rỗng/thiếu không thể tự thành PASS | Nhiều cổng hơn một nút đếm nhanh |

Đầu ra bàn giao là cả bộ graph/class/map, inspector Editor, runtime Manager, manifest và hồ sơ từng ca. Một ảnh hai hàng cây không thay những phần còn lại. Các phần 5–11 dưới đây là recipe của cùng sản phẩm.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–9 triển khai cùng một Museum Garden Seam Lab: nguồn có quyền sở hữu → điểm và Actor → capture đủ tập → sinh lại một vùng → lưu/mở lại → stream đầu ra → capture mới và kết luận. Đầu vào bàn giao là SG-R01, hai graph/seed, membership và cận footprint; đầu ra gồm asset/graph hoàn chỉnh, hai inspector, manifest và hồ sơ từng bước. Không lấy một ảnh Both thay cho cả chuỗi.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Hai miền, mesh/radius, volume/component và Level cùng revision | Sửa nguồn trước lượt mới; không giảm radius hoặc đổi mask để hợp thức hóa đầu ra |
| Sinh trong Editor | Debug Object/node đúng vùng, thao tác Generate/Cleanup có dấu vết và capture trước–sau | Giữ thao tác chưa được xác nhận; hai capture giống nhau không tự chứng minh đã regeneration |
| Tập đầy đủ | SourceMask/TreeMask, membership, transform, coverage và mọi cặp thuộc cùng CaptureSerial | Giữ Invalid/vi phạm/biên đúng loại; không dùng count tổng bù ô thiếu hoặc tập thiếu bù paircheck |
| Lưu và mở lại | SavedGenerationRevision, trạng thái map và inventory sau reopen khi chưa Generate thêm | Dừng trước runtime; không bật tự sinh để che output chưa được lưu đúng |
| Streaming | OpSerial, sent/ack, L/V/P và hai capture giá trị ở các thời điểm tăng | Giữ chờ/Fault/vi phạm cùng reason; không dùng Completed hoặc ảnh thay tập cây đúng membership |
| Chuyển giao | Report/so sánh cùng revision, terminal và cleanup đúng owner, Unknowns rõ | Chưa chạy giữ NOT RUN; chưa đo giữ NOT MEASURED, không suy transient hoặc memory từ hai mẫu |

Bảy lựa chọn ở mục 4.5 có dấu vết cần bảo vệ: sublevel qua membership; Actor qua class/parent; ô và jitter qua residual/cận; không pruning qua coverage; tách Editor/runtime qua manifest thao tác; giá trị thuần qua schema; đủ tập qua MissingIds và toàn bộ paircheck. Đây là những đánh đổi của fixture nhỏ, không phải lý do bắt mọi cảnh lớn dùng cùng kiến trúc.

**Ngoại lệ cần bàn giao rõ:** Both có đủ 80 row, không có tâm gần trùng nhưng ô 17 lặp và ô 18 thiếu. Capture là CompleteWithViolations, chưa làm baseline; giữ danh sách ô cùng toàn bộ row, không xóa một cây rồi báo “sinh lại đã sạch”. Ngược lại, capture Runtime đạt tại hai mẫu chỉ xác nhận đầu ra đang đọc; câu hỏi regeneration vẫn cần hồ sơ Editor độc lập. Người nhận phải lần theo được cùng revision qua hai vòng, không ghép lịch sử từ trí nhớ.

## 5. Dựng graph và nguồn: quyền sở hữu trước ngẫu nhiên

### 5.1. Chuẩn bị cây, sublevel và volume

Tạo Base cùng hai child trước khi chọn Template Actor Class trong graph. Đặt một cây thử trong map nháp để kiểm kích thước, sau đó xóa cây thử trước khi capture. Không đặt cây cùng class bằng tay trong Host: inspector coi mọi BP_SeamTreeBase hiện diện là đầu ra cần giải thích.

Mở Host, tạo hai sublevel đúng tên. Đặt Current Level=A rồi thêm PCGVolume_A; làm tương tự với B. Trong Outliner/Levels, kiểm membership thật, không chỉ tên. Gán Actor Tags duy nhất Lab156_A hoặc Lab156_B cho volume; không dùng PCG data tag thay Actor Tag.

Đặt PCG component:

- Is Partitioned=false; không dùng PCG Partition Actor trong bản này.
- Generation Trigger=Generate On Demand; không tự sinh khi nạp hoặc theo nguồn runtime.
- Graph tương ứng A/B; seed component A=15601, B=15602.
- Không Clear PCG Link; giữ quan hệ quản lý tài nguyên để thử regeneration/Cleanup.
- Không có script khác gọi Generate, Spawn Actor hoặc chuyển transform cây.

### 5.2. Graph A và B

Mỗi graph gồm Grid_Source → Vary_Seeded → Spawn_RegionTree → Output. Input spatial không được dùng để ngẫu nhiên lại topology. Hai graph khác nhau duy nhất ở class cây A/B; seed component đã khai báo riêng.

| Node | Thiết lập baseline |
|---|---|
| Create Points Grid | Grid Extents=(1200,750,0), Cell Size=(300,300,300), Point Position=Cell Center |
| Coordinate Space | Original Component; volume không partitioned, transform identity ngoài translation |
| Cull Points Outside Volume | false; quyền sở hữu được kiểm từ tập ô, không dùng cull ngầm |
| Set Points Bounds | false, không dùng point bounds làm bán kính tán |
| Transform Points | Offset Min=(-20,-20,0), Max=(20,20,0); Absolute Offset=true |
| Rotation | Min=(0,0,0), Max=(0,0,360) theo trường Roll/Pitch/Yaw của UI; chỉ Yaw đổi |
| Scale | Min=(0.9,0.9,0.9), Max=(1.1,1.1,1.1), Uniform Scale=true, Absolute Scale=true |
| Transform seed | 77, không đổi trong baseline; Recompute Seed=false |
| Spawn Actor | No Merging, Attached, class đúng child vùng; không spawn by attribute |
| Spawn child PCG | Cây không có PCGComponent; không có nội dung con để sinh tiếp |

Khi UI Rotator hiện Pitch/Yaw/Roll theo thứ tự khác, gán bằng tên pin: Pitch=0, Roll=0, Yaw trong [0,360]. Đừng chép tuple theo vị trí trường mà không đọc tên.

Grid Extents là nửa kích thước vùng sinh; Cell Center phải tạo 8×5=40 điểm. API [UPCGCreatePointsGridSettings, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/UPCGCreatePointsGridSettings?application_version=5.5) phân biệt space, vị trí điểm và cờ cull. Inspector không coi bảng trên là bằng chứng engine đã tạo đúng tập.

Ở Debug Object chọn chính component A hoặc B. Inspect Grid_Source: world X/Y phải bằng công thức mục 4.4, scale=1 và Z=0. Inspect Vary_Seeded: cùng 40 ô, không đổi Z, không có negative/nonuniform scale. Nếu thấy lưới của B quanh gốc thế giới, sửa Coordinate Space trước spawner; không kéo từng cây để bù.

[UPCGTransformPointsSettings, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGTransformPointsSettings?application_version=5.5) cho biết các cờ offset/rotation/scale tuyệt đối và uniform scale. Recipe chốt chúng để cách hiểu transform không phụ thuộc mặc định phiên bản.

### 5.3. Attachment và Level phải được đọc lại

Sau Generate A, chọn một Actor kết quả. Kiểm:

1. Class đúng BP_SeamTreeA.
2. Get Attach Parent Actor của cây trả về đúng PCGVolume_A.
3. Get Level của cây bằng Get Level của volume và bằng Loaded Level của slot A.
4. Root world transform khớp một ô/jitter/scale trong hợp đồng.
5. Không có Actor tương tự bị bỏ lại trong persistent level hoặc không attach.

Lặp với B, rồi để inspector kiểm toàn bộ thay vì chỉ spot-check. **Attached** không được dùng thay Get Level. Attachment, Owner và membership là các quan hệ khác nhau; bài không giả định một checkbox sẽ chứng minh tất cả.

### 5.4. Persist/reopen là một cổng riêng

Sinh A rồi B, đợi tác vụ PCG kết thúc trong Editor, lưu Host và hai sublevel. Đóng map, mở lại Host, nạp và hiện cả A/B. Capture phải thấy đủ nguồn và 80 cây đúng membership mà không bấm Generate thêm.

Mục tiêu là biết thứ sẽ được stream khi chạy. Nếu sau reopen thiếu cây, không đi tiếp rồi lấy một lần runtime tự sinh để bù. Kiểm Editing Mode/save behavior của phiên bản, package dirty, source/child membership và graph quản lý đầu ra. Sửa workflow, tạo lại baseline và ghi rõ thay đổi.

Không bật Bake/Clear PCG Link hoặc chuyển toàn bộ sang Actor thủ công để vượt cổng. Làm vậy thay cơ chế quản lý đầu ra đang cần thử. Bản sinh thủ công có thể là một phương án khác, nhưng không còn trả lời cùng câu hỏi regeneration.

## 6. Schema và thuật toán kiểm không lệ thuộc thứ tự Actor

### 6.1. Dữ liệu chỉ giá trị

Tạo Enum E_SeamMask với None, A, B, Both. Tạo các Struct Blueprint:

| Struct | Field chính |
|---|---|
| ST_SeamTreeRow | Region, i, j, GlobalCellId, WorldLocation, Yaw, UniformScale, Radius, DiagnosticName |
| ST_SeamCounts | RawTrees, ACount, BCount, SeamCount, DuplicateCellExtra, CoincidentPairs, ClearancePairs, ForeignCount |
| ST_SeamCapture | CaptureSerial, Context, ExpectedSourceMask, ExpectedTreeMask, Revision, EngineVersion, Rows, Counts, ReadStatus, Reason |
| ST_SeamCompare | BeforeSerial, AfterSerial, ScopeRegion, Comparable, AddedIds, RemovedIds, ChangedIds, Verdict |
| ST_SeamRuntimeReport | OpSerial, TargetMask, Sent/Ack flags, samples, last capture, Outcome, Reason, CleanupRequested |

DiagnosticName chỉ để người dựng tìm Actor ở thời điểm capture; không làm khóa và không dereference từ tên về sau. Context là Editor hoặc Runtime, không do người dùng nhập tự do để vượt guard.

ST_SeamCapture không có Actor, Component, Level hoặc PCGComponent reference. Samples runtime chỉ lưu các cờ L/V/P, count và ID/transform giá trị. Không gắn snapshot vào Actor cây hay thêm biến báo cáo vào source graph.

Dung sai baseline:

| Kiểm | Giá trị |
|---|---|
| Vị trí so hai capture cùng ô | 0,1 cm từng trục |
| Yaw so cùng ô | 0,01 độ theo chênh góc ngắn nhất |
| Scale uniform/so hai capture | 0,0001 |
| Vị trí Z tâm | abs(Z)≤0,1 cm |
| Jitter so tâm ô | abs(dx),abs(dy)≤20,1 cm |
| Tâm gần trùng | Distance2D≤0,5 cm |
| Cận khoảng hở yêu cầu | 100 cm, với margin phân loại 0,1 cm |

Với margin, Gap<99,9 là vi phạm rõ; Gap trong [99,9;100,1] là biên chưa đủ kết luận; Gap>100,1 qua cổng khoảng hở. Baseline tính tay cách biên xa, không nên có hàng mơ hồ. Không dùng margin để bỏ qua cây ngoài ô.

### 6.2. CaptureCore: resolve nguồn trước

Trong BP_SeamAuditBase tạo hàm CaptureCore với input ExpectedSourceMask, ExpectedTreeMask, Context; output Capture. Hàm đồng bộ, không Delay/Timer, không sửa world. Bắt đầu bằng Make ST_SeamCapture mới; mọi mảng/count trống, ReadStatus=Invalid, Reason=NOT_COLLECTED.

Nếu expected tree có vùng không nằm trong expected source, trả BAD_MASK. Editor có thể ExpectedSourceMask=Both, ExpectedTreeMask=B khi vừa Cleanup A. Runtime bình thường hai mask bằng nhau; không dùng mask Editor để chấp nhận source thiếu.

Resolve slot streaming A/B bằng Get Streaming Level theo đúng tên cấu hình. Object phải tồn tại, khác nhau; không nhận None hoặc hai tên resolve cùng slot. Lấy Loaded Level cục bộ. L/V/P lần lượt là Is Level Loaded, Is Level Visible và Is Streaming State Pending; gọi Get Loaded Level để so membership. Đối chiếu [ULevelStreaming, UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/ULevelStreaming?application_version=5.5). Tìm tất cả PCGVolume có Actor Tag Lab156_A/B; yêu cầu đúng số theo ExpectedSourceMask, không cùng volume giữ cả hai tag.

Với nguồn cần hiện diện:

- Level đang loaded và visible, không pending.
- Có đúng một volume của vùng.
- Volume.GetLevel bằng Loaded Level tương ứng.
- Volume location/rotation/scale và brush bounds đúng manifest.
- Component đúng graph, mode không partitioned và không auto/runtime generation; ghi các setting đã audit trong manifest thay vì bịa getter nếu Blueprint không expose.

Với nguồn không cần hiện diện runtime, Loaded=false, Visible=false, Pending=false và không thấy volume của vùng. Nếu còn source thì chưa được xác nhận trạng thái vắng. Không giữ SourceA/SourceB hoặc LoadedLevel thành biến member; chúng chỉ là local trong CaptureCore.

Đối chiếu [AActor API, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5) cho GetLevel và các getter transform. Không xác định Level bằng cách cắt prefix UEDPIE khỏi tên Actor.

### 6.3. Thu mảng cây mới và kiểm từng row

Gọi Get All Actors Of Class với BP_SeamTreeBase, lấy cả hai child. Đây là scan hữu hạn của fixture nhỏ; không đặt trên Tick ở thế giới lớn. Nếu RawTrees>160 thì trả CAPACITY_EXCEEDED, giữ số thô và không cắt lấy 160 cây đầu.

Duyệt mảng local bằng For Each Loop With Break. Với mỗi Actor:

1. Is Valid và không Is Actor Being Destroyed; nếu không, trả ACTOR_CHANGED_DURING_CAPTURE.
2. Class phải đúng A hoặc B, không chỉ IsA(Base). Class A/B xác định Region; biến String tự khai trên Actor không thay class.
3. Vùng ấy phải nằm trong ExpectedTreeMask; cây của vùng bị Cleanup/unload là UNEXPECTED_REGION_OUTPUT.
4. Get Attach Parent Actor bằng source vừa resolve của chính vùng.
5. Actor.GetLevel bằng Source.GetLevel và Loaded Level vùng.
6. Đọc world location/rotation/scale một lần vào local; mọi số hữu hạn, scale ba trục dương và uniform, Pitch/Roll gần zero.
7. Tính i/j từ tâm chuẩn gần nhất rồi kiểm residual, Z và footprint.
8. Append row giá trị vào CandidateRows; tuyệt đối không append vào capture đã lưu.

Dùng các bước số học sau, với Round là làm tròn về integer gần nhất:

```text
BaseX = Region==A ? -2400 : 0
i = Round((P.X - (BaseX+150))/300)
j = Round((P.Y + 600)/300)
if i ngoài [0,7] hoặc j ngoài [0,4]: OUTSIDE_CELL_DOMAIN
Cx = BaseX+150+300*i; Cy=-600+300*j
if abs(P.X-Cx)>20.1 hoặc abs(P.Y-Cy)>20.1: CELL_RESIDUAL_MISMATCH
if abs(P.Z)>0.1: Z_MISMATCH
if Scale ngoài [0.8999,1.1001]: SCALE_MISMATCH
Radius = 50*Scale
GlobalCellId = 5*((Region==A ? 0 : 8)+i)+j
```

Footprint radius ở đây tính từ **scale đã đọc**, không luôn gán 55 cho mọi row. Cận 55 dùng khi chứng minh xấu nhất; số đọc giúp chẩn đoán từng cặp. Kiểm asset nguồn theo manifest vẫn bắt buộc: transform đúng nhưng Crown bị sửa 2× trong child class làm radius này hết hiệu lực.

Nếu bất kỳ row không thu được đúng hợp đồng nguồn/transform, Capture.Invalid với reason đầu tiên và DiagnosticName; count thô vẫn giữ. Không bỏ cây “không tiện đọc” rồi báo số còn lại đúng. Inspector có thể xuất log từng vi phạm thêm, nhưng việc lỗi log không được biến capture thành Valid.

Sau vòng lặp, đọc lại source ref Is Valid, level flags và source transform. Nếu khác đầu hàm, trả SOURCE_CHANGED_DURING_CAPTURE. Ở world đồng bộ nhỏ, không có latent trong hàm, rủi ro thấp nhưng hợp đồng vẫn phải có tên. Không tuyên bố đây là snapshot thread-safe cho mọi hệ async.

### 6.4. Coverage, duplicate và pair checks

Sau khi mọi row hợp lệ về nguồn/transform, tạo Int Array CountsById dài 80 khởi tạo zero. Với mỗi row tăng CountsById[Id]. Tính ExpectedIds từ ExpectedTreeMask; mỗi vùng đầy đủ có 40 mã.

- MissingIds: expected ID có count=0.
- DuplicateCellExtra: tổng max(count-1,0) trên toàn 80 mã.
- UnexpectedIds: mã không thuộc ExpectedTreeMask nhưng count>0, nếu có.
- SeamCount: số row có |X|≤400 và Y trong [-750,750].

Coverage đạt khi mọi expected ID có count đúng1, mọi ID ngoài mask có count0. RawTrees phải bằng 40×số vùng trong expected tree mask. Count tổng đúng nhưng một ô thiếu và một ô có hai cây vẫn FAIL coverage.

Duyệt cặp a=0..N-2, b=a+1..N-1. Không so Actor với chính nó, không đếm cặp đảo hai lần:

```text
D = Distance2D(Rows[a].P, Rows[b].P)
Gap = D - Rows[a].Radius - Rows[b].Radius
if D <= 0.5: CoincidentPairs += 1
if Gap < 99.9: ClearancePairs += 1
else if Gap <= 100.1: AmbiguousGapPairs += 1
MinGap = min(MinGap, Gap)
```

N=0 hoặc1 không có MinGap quan sát: lưu bHasPair=false, không ghi 0 hoặc vô cực như một khoảng hở. Với Both baseline, có 80×79/2=3160 cặp; đây là số phép so của thuật toán, không phải benchmark.

Nếu coverage sai hoặc có cặp vi phạm, ReadStatus=CompleteWithViolations, không cho làm baseline. Nếu có AmbiguousGapPairs và không vi phạm rõ, ReadStatus=InconclusiveBoundary. Chỉ khi nguồn/transform đã đọc đầy đủ, coverage đúng và mọi cổng qua mới là CompleteContractPass.

Trong báo cáo, giữ cả CoincidentPairs và DuplicateCellExtra. Hai cây cùng ô nhưng jitter khác có thể không “tâm gần trùng”; chỉ dùng một phép đo sẽ bỏ một lớp lỗi. Ngược lại, hai cây hai ô khác nhau có thể ở quá gần nếu miền jitter hoặc scale bị nới; pair check không bị bỏ chỉ vì ID duy nhất.

### 6.5. Canonical ordering và CompareCaptures

Để compare không phụ thuộc thứ tự quét, tạo RowsById thành array80 kèm HasId. Chỉ làm bước này với capture CompleteContractPass, khi mỗi ID có nhiều nhất một row. Không “last wins” khi gặp duplicate.

Hàm CompareCaptures nhận Before/After chỉ giá trị, RegionScope và RequireUnchanged. Kiểm:

- Cùng Context, mask, EngineVersion, MapRevision, graph/node/asset revisions và seed manifest.
- Cả hai đủ tư cách so; CaptureSerial khác, không phải cùng một biến được copy hai lần rồi gọi là hai lần đọc.
- Scope phải là A, B hoặc Both; không tự suy từ count.
- So HasId và transform bằng dung sai; Yaw dùng normalized delta, không lấy |359.999-0|.

Trả Comparable=false và reason khi metadata khác; không trả ChangedIds rỗng rồi để UI viết “giống nhau”. Khi đổi seed để thử biến thể, không dùng phép so bất biến baseline; chỉ so coverage/clearance và lưu transform khác như quan sát, không yêu cầu mọi row khác.

So A trước/sau regeneration A, đồng thời so B trước/sau với RequireUnchanged=true. Cùng lúc thấy A khác và B khác không đủ kết luận “PCG đã làm hỏng B”: kiểm lại manifest, source transform, thao tác và Snapshot identity trước.

Không so Actor pointers, GUID, object path có suffix sinh tự động hoặc index Get All Actors. Những danh tính ấy có thể đổi qua tái tạo dù nội dung hợp đồng không đổi.

## 7. Inspector Editor: kiểm regeneration mà không sửa hộ đầu ra

BP_SeamEditorAudit kế thừa AuditBase, đặt đúng một instance trong Host. Thêm hai biến SnapshotBefore/After và bool bBeforeUsable/bAfterUsable, RevisionManifest, hai Enum SourceMask/TreeMask. Các nút Call In Editor chỉ gọi capture/compare; không tự Generate, Cleanup hoặc xóa cây.

### 7.1. Bốn nút nhỏ, không một nút làm mọi việc

| Nút | Hành vi |
|---|---|
| CaptureBefore | Đánh bBeforeUsable=false trước; capture vào local; chỉ commit Before khi CompleteContractPass |
| CaptureAfter | Tương tự với After, không append/merge với Before |
| Compare | Gọi CompareCaptures, xuất Comparable/verdict và danh sách Id thay đổi |
| ClearSnapshots | Xóa row/report do inspector sở hữu; không gọi Cleanup PCG, không sửa Actor |

Mỗi capture tăng CaptureSerial một lần sau guard input hợp lệ, ghi rõ Slot, SourceMask và TreeMask. Một capture thất bại có thể giữ bản Before cũ để xem lịch sử nhưng bBeforeUsable phải false. Không để UI hiển thị màu PASS từ dữ liệu cũ cạnh count của lần mới.

### 7.2. Bộ lần thử tối thiểu

Mọi ca khởi đầu từ SG-R01 được mô tả ở mục 4–5. Đặt SourceMask=Both trừ khi ghi khác. Hai graph seed giữ nguyên cho các ca bất biến.

1. **E01 nền:** Cleanup A và B từ đúng PCG component. Chờ hoàn tất, capture với TreeMask=None: hai source vẫn hiện, không còn cây lab. Sau đó Generate A rồi Generate B, TreeMask=Both, capture Before.
2. **E02 sinh lại A:** Force Generate A một lần theo công cụ của phiên bản. Chờ kết thúc, capture After. Coverage Both đúng; Compare A và B đều không có Added/Removed/Changed trong dung sai.
3. **E03 sinh lại B:** Khôi phục baseline, chụp Before mới, Force Generate B, capture/compare tương tự.
4. **E04 đổi thứ tự:** Cleanup cả hai, Generate B rồi A; capture Both mới. So với baseline cùng cấu hình. Không dùng thứ tự trong Outliner làm oracle.
5. **E05 Cleanup một vùng:** từ Both, Cleanup A. Capture với SourceMask=Both, TreeMask=B, đúng40 cây B/5 cây dải mép. Giữ Before riêng của B; Generate lại A, capture Both và kiểm B không thay đổi.
6. **E06 vòng lặp hữu hạn:** lập ba lượt A→B regeneration, mỗi bước một capture; kết thúc mỗi lượt vẫn80/coverage đúng. Không chạy vòng vô hạn để “đợi lỗi”.

Hướng dẫn PCG hiện có các lệnh Generate/Cleanup và các công cụ Inspect; xem [PCG Overview](https://dev.epicgames.com/documentation/unreal-engine/procedural-content-generation-overview-for-unreal-engine?lang=pt-BR). Trang không ghim này đang ở nhánh tài liệu 5.9 khi đối chiếu; recipe cần so với Editor thực, không coi nhánh website là engine của project.

### 7.3. Ca âm có thể kiểm tra công cụ

Sau mỗi ca âm, phục hồi SG-R01 và tạo capture nền mới. Không sửa node trên graph chung rồi quên cả A/B đều dùng class nguồn đã đổi.

- Đặt một BP_SeamTreeA bằng tay, attach đúng source A tại vị trí một cây A đã có và chuyển đúng Level A. Capture phải thấy41 cây A và một ô bị lặp; không được chọn “cây đầu” rồi bỏ cây sau.
- Dời source B 30 cm trên X. Preflight source transform phải từ chối, không đợi PairCheck và kết luận khoảng hở vẫn tốt.
- Trong bản copy graph ca âm, cho B dùng tọa độ A. Cây vẫn class B nhưng residual miền B không khớp, capture Invalid. Không cần đổi class theo vị trí để làm hết lỗi.
- Dùng scale2 cho một cây bản test. Capture SCALE_MISMATCH trước kết luận clearance, không tính radius từ giá trị max1,1 cũ.
- Chạy CaptureAfter hai lần không regeneration. Hai capture có thể giống nhưng hồ sơ không được gán Operation=RegenerateA. Công cụ đo không tự chứng minh thao tác đã diễn ra.

Ca chèn cây bằng tay phục vụ kiểm detector, không phải cách “mô phỏng đúng nội bộ PCG”. Ghi Producer=MANUAL_TEST và không để cây ấy trong map chuẩn khi lưu bộ runtime. Cây test vẫn bị đếm: đó chính là mục đích kiểm toàn tập đầu ra cần giải thích.

## 8. Runtime: stream đầu ra đã lưu và luôn capture mới

### 8.1. Hạ tầng luôn tồn tại

Host chứa một BP_SeamRuntimeManager, một BP_SeamObserver và PC dùng riêng. Observer là Pawn có SceneRoot/Camera, không CharacterMovement, không input đi lại, không PCGComponent. Camera giữ góc ở mục 4.2; mọi ánh sáng/sàn/Widget ở persistent level.

BP_SeamPC giữ reference Manager và Widget của chính mình. BeginPlay PC gọi Initialize của Manager với self và Pawn; Manager kiểm PC.GetPawn==Observer và Observer.GetController==PC. Không dựa vào BeginPlay của Actor khác để ngầm gán nguồn A/B. Nếu Manager chưa sẵn, PC giữ nút disabled và dùng retry bind hữu hạn tối đa20 lần/0,1 giây; hết hạn báo BIND_TIMEOUT.

Sau bind đúng, PC tạo một Widget, Add To Viewport và nhận snapshot giá trị. Widget không giữ tree/source ref. Các nút None/A/B/Both gửi ý định đến PC; PC chuyển tới Manager với CallerPC. Q gửi Close. Không có nút Generate runtime và không có nút “sửa trùng” tự xóa cây.

Manager giữ PC/Observer do mình đã bind, các LevelName cấu hình và struct report. Không giữ SourceA, SourceB, TreeArray hoặc ULevel member; resolve trong hàm đọc rồi bỏ local. PC không giữ Inspector Editor. Bỏ hoặc đánh Editor Only cho BP_SeamEditorAudit để không có hai bộ UI/log cùng gắn vào phiên.

### 8.2. Schema trạng thái

Enum E_SeamStage: Binding, BootWaiting, Ready, Switching, Fault, Closed.

Biến chính:

- Stage, OwnerPC, Observer, bSessionBound.
- OpSerial integer ban đầu0; bOpActive=false; bTerminalWritten=false.
- TargetMask, ConfirmedMask; ConfirmedMask chỉ là lần được xác nhận gần nhất.
- bSentA/bSentB, bAckA/bAckB, bNoChangeA/bNoChangeB.
- OpStartGameTime, LastPulseGameTime, PulseCount, StableCount.
- TimerHandle cho Pulse0,25 giây; MaxOperationSeconds=15, MaxGap=1,0, MaxSamples=64.
- CurrentReport, PreviousCandidate chỉ giá trị; bPreviousCandidate=false.

Các ngưỡng phục vụ fixture, không phải thời gian load được engine bảo đảm. Mười lăm giây không đủ ở máy cụ thể thì giữ timeout như dữ kiện; đo và tạo protocol revision mới thay vì xóa hàng thất bại.

### 8.3. Boot không được đoán hai vùng đang vắng

Sau bind, tạo timer Pulse thuộc Manager, Stage=BootWaiting, StartTime=Get Game Time In Seconds. Không send lệnh trong Boot. Poll hai streaming object; nguồn chuẩn phải initial off.

Tại mỗi pulse hợp lệ, cả A/B phải L=false, V=false, Pending=false; CaptureCore với SourceMask=None, TreeMask=None phải CompleteContractPass. Hai pulse có thời gian tăng và cùng kết quả mới cho Ready, ConfirmedMask=None. Nếu flags chưa off, giữ BootWaiting tới deadline10 giây; quá hạn BOOT_NOT_ABSENT→Fault, không sửa cấu hình level trong runtime để che nguồn.

Trong BootWaiting, nút Select bị từ chối NOT_READY, không tăng OpSerial. Nếu thấy nhiều Manager hoặc sai source LevelName, setup lỗi trước timer; không gọi Get All Actors rồi tự chọn instance gần camera nhất.

### 8.4. RequestMask: kiểm mới, rồi send đúng một lần

Hàm RequestMask(CallerPC, RequestedMask) trả Accepted=false/Reason mặc định. Kiểm owner hai chiều, Stage=Ready, mask hợp lệ, không pending A/B. Đọc trạng thái hiện tại và gọi CaptureCore theo ConfirmedMask. Nếu ConfirmedMask không còn đúng, chuyển Fault=EXTERNAL_DRIFT và clear view; không coi ConfirmedMask là ảnh hiện tại vô điều kiện.

RequestedMask==ConfirmedMask trả ALREADY_CONFIRMED cùng snapshot mới, không tạo operation. Không tự refresh lịch hoặc reset capture baseline để biến nút bấm lặp thành vòng thử mới.

Khi ACCEPT:

1. Tăng OpSerial, chốt TargetMask, clear samples; bOpActive=true, bTerminalWritten=false, StableCount=0, bPreviousCandidate=false.
2. Lưu OpStartGameTime/LastPulseGameTime; Stage=Switching trước bất kỳ lời gọi latent nào.
3. Đặt Ack=false/Sent=false từng slot; nếu slot đã đúng đích L/V/P thì NoChange=true và Ack=true.
4. Với slot cần đổi, đặt Sent=true rồi gọi event LoadA/UnloadA hoặc LoadB/UnloadB đúng một lần. Không có hàng đợi.
5. Trả Accepted=true sau khi đường khởi tạo hoàn tất. UI ghi “đã nhận yêu cầu”, không ghi “đã có80 cây”.

Bốn custom event chứa **bốn node latent riêng**. LoadA dùng LevelNameA, Make Visible After Load=true, Should Block On Load=false; UnloadA cùng tên, block=false. B tương tự. Không đặt hai vùng qua cùng một node latent trong ForEach Loop.

Completed của LoadA/UnloadA chỉ được sửa bAckA khi Stage=Switching, bOpActive và đường đang chờ đúng actionA. B tương tự. Nếu Timeout/Close đã xảy ra, chỉ ghi late acknowledgement chẩn đoán rồi return, không commit/capture tiếp.

Không nhận operation mới từ Fault hoặc Closed, kể cả engine hoàn thành muộn. Muốn thử lại sau timeout dùng world mới. Đây là rào ngăn completion của request cũ vô tình xác nhận request mới; không tuyên bố TimerClear đã hủy latent engine.

API [LoadStreamLevel, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/LoadStreamLevel?application_version=5.5) và [UnloadStreamLevel, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/UnloadStreamLevel?application_version=5.5) là lời gọi theo tên Level. Completed, getter trạng thái và dữ liệu cây là các cổng khác nhau; recipe giữ đủ cả ba.

### 8.5. Pulse: đợi flags rồi mới nghiệm thu tập cây

Pulse return ngay nếu Closed/Fault hoặc không có phiên hợp lệ. Trong Switching, đọc Now một lần:

- Now phải tăng; Gap>1,0 giây → Fault=OBSERVATION_GAP.
- Nếu Now-Start>15 giây → Fault=SWITCH_TIMEOUT.
- Nếu Samples đã64 → Fault=BUFFER_LIMIT; không xóa sample đầu để giả đủ hồ sơ.
- Ghi cờ loaded/visible/pending và ack hiện tại vào row mới; tăng PulseCount.

Đích on cần L=true,V=true,Pending=false; đích off cần L=false,V=false,Pending=false. Chưa khớp hoặc ack chưa đủ: StableCount=0, bPreviousCandidate=false, lưu row chờ rồi return. Không chạy pair-check trên tập thiếu rồi báo “không chồng”.

Khi flags và ack cùng khớp, gọi CaptureCore(TargetMask,TargetMask,Runtime). Mọi reference cây/source local được giải phóng trước khi Pulse kết thúc. Nếu nguồn chưa thấy đúng dù flags đã on, row ghi OUTPUT_NOT_READY và tiếp tục đợi tới deadline; duplicate/transform/membership sai rõ thì Fault với reason cụ thể, không đợi ngẫu nhiên hết lỗi.

Capture CompleteWithViolations kết thúc operation bằng CompleteViolation: báo count/vi phạm và khóa phiên Fault để giữ dữ liệu. Không tự Cleanup hoặc xóa cây. Capture InconclusiveBoundary cũng không được commit “đạt”; trả Inconclusive và khóa lần thử.

Với CompleteContractPass, so candidate với PreviousCandidate theo canonical ID/transform, bỏ DiagnosticName. Nếu chưa có candidate trước, lưu và StableCount=1. Nếu trùng ở pulse có Now tăng, StableCount=2; nếu khác, thay candidate và trở về1. Không tự lặp hai lần trong cùng hàm để đủ “hai mẫu”.

Đủ hai mẫu: đặt bOpActive=false trước, bTerminalWritten=true, ConfirmedMask=TargetMask, Stage=Ready, lưu CurrentReport.Outcome=CONFIRMED_AT_SAMPLES và phát đúng một SUMMARY. Timer có thể vẫn tồn tại để phục vụ operation tiếp nhưng Ready không tự quét liên tục; chỉ đọc khi có Request mới. HUD luôn nói “xác nhận ở mẫu cuối”, không diễn đạt camera luôn có nội dung đúng.

Hai mẫu khớp chỉ là bằng chứng hữu hạn ở hai thời điểm. Nó không chứng minh không có Actor thoáng sinh rồi mất giữa chúng, không chứng nhận renderer đã vẽ đúng mọi pixel và không đo memory. Muốn điều tra transient duplication cần thêm trace/lifecycle instrumentation và protocol riêng.

### 8.6. Fault, Close và EndPlay

Hàm FinishFailure(Reason) kiểm bTerminalWritten trước. Đóng bOpActive, Stage=Fault, Clear Timer by Handle, clear placeholder UI, lưu Target/Confirmed/last flags/capture riêng; report một SUMMARY lỗi. Không đổi ConfirmedMask thành Target chỉ vì đang chờ nó.

CloseSession được route **trước** guard chỉ nhận Ready, nên Fault vẫn đóng được. Chỉ CallerPC đúng owner hoặc EndPlay nội bộ mới đi vào Close. Lần đầu đặt Stage=Closed/bOpActive=false, clear timer/bindings Widget, PC remove Widget do mình tạo, bỏ OwnerPC/Observer refs. Nếu operation đang chờ, report outcome CANCELLED_OBSERVATION và nhãn EngineRequestMayStillComplete=true.

Không unload A/B tự động khi Q: đó sẽ là một yêu cầu mới sau khi công cụ đã bỏ quan sát. Khi cần thử maskNone, người dùng chọn None và đợi xác nhận trước Close. Đóng công cụ chỉ thu hồi quyền công bố, không cam kết cây bị xóa hoặc bộ nhớ được thu hồi.

EndPlay gọi cùng cleanup idempotent, không gọi lại event latent để “chắc chắn”. Callback Completed muộn kiểm Closed rồi return, không truy cập Widget đã remove. Widget OnClicked đi qua PC đang bound; UI disabled chỉ là tiện ích, guard Manager vẫn phải kiểm lời gọi trực tiếp.

## 9. Thử streaming và nối với bộ regeneration

### 9.1. Trước PIE

Hoàn tất E01–E06 trong Editor, phục hồi baseline sạch, lưu source và Host, đóng/mở kiểm lại. Ghi SavedGenerationRevision=SG-R01 cùng hash hoặc nhãn revision do dự án quản lý. Không chép một string “R01” vào report thay lịch sử sửa thật.

Mở PIE mới. Boot xác nhận None. Nếu số cây sai ngay lần nạp đầu, dừng ở persist/membership/generation mode, không gọi regenruntime. Runtime graph chỉ đọc đầu ra, không có quyền phục hồi cây thiếu.

### 9.2. Chuỗi chuẩn hữu hạn

| Bước | Request | Tập kỳ vọng khi được xác nhận |
|---|---|---|
| S00 | Boot | 0 source,0 cây |
| S01 | A | 1 sourceA,40 câyA,5 tâm dải mép |
| S02 | Both | 2 source,80 cây,10 tâm dải mép |
| S03 | B | 1 sourceB,40 câyB,5 tâm dải mép |
| S04 | Both | 2 source,80 cây,10 tâm dải mép |
| S05 | None | 0 source,0 cây |
| S06 | Both | 2 source,80 cây,10 tâm dải mép |

Mỗi bước đợi SUMMARY rồi mới gửi bước tiếp theo. So canonical transform S02/S04/S06 với cùng saved source. Không so Actor name vì instance có thể được tạo lại hoặc được engine phục hồi theo vòng đời nội bộ.

Lặp nguyên chuỗi một lần ở world mới để kiểm điều kiện khởi tạo, không trộn sample của hai thế giới. Sự thay đổi kết quả là tín hiệu điều tra; chưa có dữ kiện thì không quy lỗi cho random seed hoặc GC.

### 9.3. Sau một thay đổi Editor

Đóng PIE, trong Editor force regenerate riêng A, capture E02 mới, xác nhận B không đổi, lưu và reopen. Chạy lại chuỗi S00–S06 với SourceRevision mới. Kết luận regeneration phải có cả hồ sơ Editor trước/sau và hồ sơ streaming đầu ra đã lưu.

Nếu chỉ thấy80 cây sau reload, bạn mới biết tập đang đọc đạt hợp đồng; chưa chứng minh đã forceGenerate hoặc tài nguyên cũ được quản lý đúng. Nếu chỉ có capture Editor đủ80 nhưng runtime BOnly còn câyA, đầu ra sinh đúng chưa bù membership/lifecycle sai.

### 9.4. Nhãn báo cáo không nhập nhằng

Một SUMMARY tối thiểu ghi: engine/build/world, SG revision, CaptureSerial/OpSerial, Context, TargetMask, sent/ack/nochange, flags cuối, row count, coverage, duplicate-cell-extra, coincident/clearance/ambiguous pairs, MinGap có cờ, outcome/reason, EvidenceRef và Unknowns.

Bàn giao screenshot source/graph, capture giá trị và log vận hành có cùng revision. Không kèm private account data hay đường dẫn máy người dùng trong bài; EvidenceRef là nơi người triển khai tự lưu. Đây là kiểm dữ liệu nội dung và lifecycle, chưa phải QA học thuật hay chứng nhận hiệu năng.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả có thể có | Cách sửa / kiểm lại |
|---|---|---|
| Mỗi vùng riêng đẹp, Both chồng | Miền sinh giao nhau; kiểm riêng bỏ mất cặp liên vùng nên có thể ký nhầm tập hợp không đạt | Audit miền tâm/cận jitter, capture đủ Both và kiểm mọi cặp; giữ riêng số vi phạm liên vùng để điều tra |
| Đủ80 cây nhưng thiếu một chỗ | Một ô có hai cây bù số tổng; coverage sai bị che | Đếm theo GlobalCellId, giữ MissingIds và DuplicateCellExtra |
| Generate lại là count tăng | Đầu ra cũ/nguồn thứ hai cùng tồn tại, hoặc inspector append; một số tổng không chỉ ra bên gây dư | Capture mới không append, đối chiếu inventory/parent/Level/component trước Cleanup; giữ snapshot và thao tác để không xóa mất bằng chứng |
| Cleanup A làm B mất | Dùng chung nguồn hoặc thao tác nhầm component làm đối chứng hỏng | Kiểm graph/source identity, ghi thao tác; phục hồi baseline rồi chỉ Cleanup A |
| Actor name đổi nên báo cây đổi | Khóa object bị nhầm thành identity nội dung, tạo sai khác giả dù cùng hợp đồng vị trí | So GlobalCellId và transform theo dung sai; chỉ giữ tên làm chẩn đoán của đúng capture |
| None vẫn báo 80 | Report cũ được dùng như tập hiện tại, khiến trạng thái vắng bị che bởi lịch sử | Clear candidate trước mỗi capture, không cache tree refs; hiển thị serial/mask mới và gắn nhãn bản trước là lịch sử |
| BOnly còn câyA | Membership hoặc vòng đời đầu ra sai; ảnh thiếu không phát hiện | Đọc GetLevel/parent của từng cây; không ẩn cây tay để vượt ca |
| PairCheck báo tốt với scale2 | Radius cũ thấp hơn tán thật, tạo âm tính giả | Chặn scale/asset sai trước paircheck, sửa nguồn và revision |
| Nhấn Both liên tục làm log lẫn | Nhiều latent requests/callback sửa cùng state | Single-flight, bốn node riêng, reject BUSY và không mở lại sau Fault |
| Timeout rồi báo PASS muộn | Ack muộn được coi là operation mới nên terminal cũ bị viết lại, mất dấu lần thất bại | Đóng active trước report, guard Closed/Fault; giữ late acknowledgement riêng và thử lại bằng world mới |
| Màu debug thưa nên nghĩ thiếu cây | Inspect sai node/component hoặc debug không phải output Actor | Chọn Debug Object đúng, đối chiếu điểm và inventory ở hai cổng riêng |
| Count ổn nên nói hết leak | Cardinality bị nhầm memory/GC; quyết định chi phí thiếu bằng chứng | Giữ Cost=NOT MEASURED, dùng protocol profiling riêng khi cần |

## 11. Bài thực hành

Mỗi đề dùng dữ kiện riêng, không cộng dồn ca. Nộp phép tính hoặc bảng quyết định trước khi mở đáp án; bài 1 kiểm cận, bài 2–4 xử lý dữ liệu/ngoại lệ, bài 5 tổng hợp bằng chứng.

1. Hai cây đối diện mép có jitterX A=+20, B=-20, scale đều1,1. Tính khoảng cách tâm theo X và cận Gap; so yêu cầu100 cm.
2. CaptureBoth có80 row; ô17 count2, ô18 count0, các ô khác đúng1. Có được báo đạt vì CoincidentPairs=0 không? Nêu output cần giữ.
3. Sau Cleanup A, inspector append40 câyB vào80 row cũ, báo120. Thiết kế hai bước phân biệt lỗi báo cáo với tài nguyên dư.
4. Op12 Timeout; Completed LoadB tới muộn khi Fault. Người dùng bấm Both. Lập thứ tự guard và kết quả; không tạo operation mới.
5. Sau thao tác được gọi là regeneration A, RuntimeBoth có 80 cây nhưng không có capture Editor trước thao tác và source revision mơ hồ. Nộp bảng ba hàng: kết luận về tập runtime, bất biến khi sinh lại A, và B không bị ảnh hưởng. Với mỗi hàng ghi đủ/chưa đủ, bằng chứng còn thiếu và cách kiểm lại mà không tự dựng lịch sử.

<details>
<summary>Đáp án bài thực hành</summary>

1. Tâm gần nhất là A=-130, B=130 nên cách260cm. Hai radius55 cho Gap=150cm, vượt100 cm. Đây là cận tính từ fixture, chưa là số đo engine.
2. Không. Coverage thiếu18 và lặp17, DuplicateCellExtra=1. Giữ80 row, MissingIds=[18] và lý do; tâm cùng ô có thể khác nên CoincidentPairs=0 không cứu được.
3. Capture mới clear candidate rồi quét world đúng Context/Level; đối chiếu inventory40 B với120 row report cũ. Nếu thế giới thật có120 mới điều tra parent/nguồn; không Cleanup trước khi giữ bằng chứng.
4. Timeout đóng active và ghi một report. Ack muộn chỉ chẩn đoán, không commit. Select từ Fault trả NOT_READY/FAULT_REQUIRES_NEW_WORLD; Close vẫn được nhận. World mới tạo bối cảnh thử riêng.
5. Count 80 chỉ xác nhận số thô; nếu chưa có membership/coverage/transform/paircheck thì cả hàng “tập runtime đạt” còn thiếu. Khi đủ các cổng ấy, chỉ kết luận tập đang đọc đạt tại mẫu đó. Hàng bất biến A và hàng B không đổi đều chưa đủ vì thiếu capture trước–sau cùng cấu hình/Scope. Bổ sung manifest/revision và dấu vết thao tác, rồi dựng baseline mới đã audit, capture trước, regeneration riêng A, capture sau và so A/B độc lập. Giữ lượt cũ là thiếu bằng chứng; lần kiểm mới không được lấp ngược lịch sử cũ.
</details>

## 12. Câu hỏi tự kiểm tra

1. Hai vùng streaming của fixture có phải hai cell World Partition không?
2. Vì sao không chọn Actor name hoặc mảng index làm khóa?
3. SourceMask và TreeMask khác nhau hợp lệ ở ca nào?
4. Vì sao phải kiểm tập đầy đủ trước “không có cặp trùng”?
5. ClearSnapshots, Cleanup PCG và unload khác nhau thế nào?
6. Hai sample giống nhau chứng minh được điều gì, chưa chứng minh gì?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Chúng là hai sublevel Blueprint; bài chưa thử WP/runtime PCG scheduler.
2. Chúng có thể đổi qua tái tạo/thứ tự scan. Ô chuẩn nối vị trí với hợp đồng nguồn.
3. Editor vừa Cleanup A: hai source còn nhưng chỉ câyB; runtime chuẩn hai mask bằng nhau.
4. Tập rỗng hoặc thiếu vùng cũng có0 cặp. Coverage/count/membership bảo vệ ý nghĩa của phép so.
5. ClearSnapshots xóa báo cáo; Cleanup quản lý đầu ra PCG; unload đổi hiện diện Level. Không lệnh nào tự chứng minh memory đã thu hồi.
6. Chỉ xác nhận tập giá trị khớp ở hai mốc hợp lệ. Chưa chứng minh không có transient giữa mẫu, ảnh đã đúng, chi phí đạt hoặc mọi phiên bản đều lặp lại.
</details>

## 13. Checklist nghiệm thu / rà soát

- [ ] H1, module và phạm vi hai sublevel đúng đề.
- [ ] Không nhập WP cell với PCG volume hoặc miền tâm.
- [ ] Mesh/scale/radius và nguồn lưới được audit.
- [ ] Hai graph có manifest seed/setting/revision.
- [ ] Parent và GetLevel được kiểm, không suy từ tên.
- [ ] Capture mới, chỉ giá trị, không append lịch sử.
- [ ] Coverage đủ trước phép so khoảng hở.
- [ ] Compare dùng ID ô, có guard metadata.
- [ ] Regeneration riêng vùng có đối chứng vùng kia.
- [ ] Persist/reopen qua cổng trước runtime.
- [ ] Streaming có ack, flags và inventory riêng.
- [ ] Timeout/Close không giả hủy request engine.
- [ ] Ca chưa chạy giữ NOT RUN; cost chưa đo giữ NOT MEASURED.
- [ ] Bàn giao cả sai khác, Unknowns và phạm vi chưa nghiệm thu.
- [ ] Từng cổng bàn giao trỏ được tới nguồn, capture hoặc report của cùng revision/serial.
- [ ] Count, coverage, paircheck và kết luận regeneration được ký riêng; không dùng một cổng đạt để bù cổng thiếu.

## 14. Tài liệu tham khảo

- [PCG Node Reference — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6): node/đường dữ liệu và chế độ spawner.
- [CreatePointsGrid — UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/PCG/Elements/UPCGCreatePointsGridSettings?application_version=5.5): extent, space, điểm giữa ô và cull.
- [TransformPoints — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGTransformPointsSettings?application_version=5.5): transform tuyệt đối và uniform scale.
- [SpawnActor settings — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/Elements/UPCGSpawnActorSettings?application_version=5.5): options, attachment và tài nguyên sinh.
- [Level Streaming — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-streaming-overview-in-unreal-engine?application_version=5.6): tổ chức persistent/sublevel và điều khiển Blueprint.
- [LoadStreamLevel — UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/LoadStreamLevel?application_version=5.5), [UnloadStreamLevel — UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/UnloadStreamLevel?application_version=5.5): hợp đồng lời gọi latent theo tên.
- [AActor — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5): Level, attachment và transform để đọc nguồn thật.

