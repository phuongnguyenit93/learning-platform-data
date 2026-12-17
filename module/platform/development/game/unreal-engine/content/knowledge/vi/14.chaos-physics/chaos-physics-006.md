# Đánh giá bước mô phỏng, substepping và giới hạn ổn định khi tốc độ thay đổi

> **Trọng tâm:** Khi nhịp khung hình thay đổi, cùng một khối đồ chơi ảo có thể chuyển động khác. Muốn đánh giá phải tách gameplay Tick, bước mô phỏng và hình ảnh trình bày. Bài dùng một khối trượt chậm trên bàn bảo tàng, không chọn settings từ cảm giác mượt.
>
> **Nguyên tắc cốt lõi:** Bước nhỏ hơn không phải lời bảo đảm. Chấp nhận cấu hình từ đầu vào, nhịp thật, chất lượng và chi phí; không gọi số liệu game-thread là dữ kiện từng bước solver.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt khoảng thời gian giữa hai lần Tick, thời gian game, thời gian thực và thời gian mà mô phỏng vật lý thực sự đã xử lý.
- Giải thích vai trò của Substepping, Max Substep Delta Time, Max Substeps và Max Physics Delta Time mà không coi một ô cấu hình là bằng chứng nó đã được thực thi như dự đoán.
- Tạo một phép so sánh đầu-cuối bằng Blueprint, giữ nguyên khối đồ chơi và chỉ thay hồ sơ mô phỏng cùng giới hạn nhịp khung.
- Đọc một bảng quan sát theo Post Physics, nhận ra mẫu thiếu, nhịp chạy ngoài kế hoạch và giới hạn của các chỉ số suy ra.
- Tách lỗi cấu hình, logic phụ thuộc số lần Tick, quá ngân sách xử lý và giới hạn quan sát trước khi đề nghị tăng substeps.
- Bàn giao kết luận có điều kiện, kèm các hàng PASS, FAIL, INCONCLUSIVE hoặc NOT RUN thay vì tuyên bố tính xác định tuyệt đối.

## 1. Bối cảnh, sản phẩm và phạm vi

Phòng bảo tàng có một bàn phẳng và một khối màu nhỏ. Sau khi ổn định, người dùng bấm Space một lần để khối bắt đầu trượt rất chậm. Ứng dụng ghi vị trí, vận tốc và khoảng cách thời gian giữa các lần cập nhật trong một cửa sổ ngắn. Người dựng lặp lại với các nhịp mục tiêu khác nhau và hai hồ sơ Substepping.

Bài thuộc chương Vật lý Chaos của module phát triển trò chơi Unreal Engine với Blueprint/C++. Chỉ có hiện vật ảo chuyển động chậm, không mô hình vật thể ngoài đời.

**Đầu ra cần dựng:**

1. Map riêng `L_MuseumStepDesk`, cube có simple collision và một mặt bàn cố định.
2. Actor `BP_StepDesk` sở hữu khối cùng bộ điều khiển Pre Physics.
3. Actor Component `BPC_StepReadout` đọc kết quả ở Post Physics.
4. Enum trạng thái, hai Struct dữ liệu và báo cáo một lượt theo mẫu trong bài.
5. Hồ sơ cấu hình đã kiểm bằng tay, 18 lượt so sánh chính và các ca âm độc lập.
6. Một quyết định có lý do: giữ cấu hình, thay đổi có điều kiện hoặc chưa đủ bằng chứng.

Đây là **đặc tả Blueprint chưa được chạy** trong Editor/PIE/Standalone/packaged. Mọi kết quả thực nghiệm là **NOT RUN**; các ví dụ tính tay không phải Observed.

Phạm vi: một world, một rigid body root đơn, không weld/animation/mạng/async physics, không time dilation. Hồ sơ không đổi giữa lượt; dự án khác cần kiểm hợp đồng riêng.

## 2. Bốn loại thời gian cần ghi đúng tên

### 2.1. Khung hình không đồng nghĩa một bước vật lý

Game-thread Tick, bước solver và hình trình bày có nhịp khác nhau. Bật Substepping không làm Event Tick Blueprint tự gọi một lần cho từng bước con.

Theo [Physics Sub-Stepping, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-sub-stepping-in-unreal-engine?application_version=5.6), cách chia nhỏ này có thể cải thiện độ ổn định nhưng làm tăng công xử lý. Số phần chia có giới hạn, và thông báo va chạm có thể được chuyển về sau khi xử lý nội bộ. Vì vậy, bài không dùng số callback hay số Tick làm bộ đếm substeps.

Các chú thích APEX/nền tảng trên trang có lịch sử riêng. Không suy hỗ trợ toàn bộ Chaos từ chúng; ghi engine, đường mô phỏng và build thật.

### 2.2. Tên trường phải cho biết đồng hồ

| Tên trong fixture | Cách lấy / ý nghĩa | Không chứng minh điều gì |
|---|---|---|
| `PreGameDeltaSec` | Delta Seconds của Tick điều khiển | Không phải bước con thực tế |
| `PreRealDeltaSec` | Hiệu hai Get Real Time Seconds liên tiếp ở Pre Physics | Không phải thời gian CPU của Tick |
| `RealAgeSec` | Đồng hồ thực ở Post trừ mốc phát lệnh | Không phải solver đã tiến đúng bấy nhiêu |
| `GameAgeSec` | Đồng hồ game ở Post trừ mốc game của lệnh | Không phải số giây GPU render |
| `DemandEstimate` | Tính từ Delta game và cấu hình đã khai báo | Không phải số substeps đo được |
| `ObservedTickHz` | Số khoảng Pre hợp lệ chia tổng thời gian các khoảng ấy | Không phải tần số màn hình |

[GetRealTimeSeconds, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetRealTimeSeconds?application_version=5.5) trả đồng hồ không dừng theo pause và không chịu time dilation/clamp. Nó hữu ích để nhận ra khoảng gián đoạn của phép đo. Tuy nhiên Actor thường không Tick khi pause; có đồng hồ vẫn tăng không có nghĩa đã lấy mẫu liên tục.

[Get Game Time in Seconds, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/GetGameTimeinSeconds?application_version=5.6) dừng theo pause và chịu thay đổi tốc độ game; không phải số Tick chia FPS yêu cầu hay đồng hồ solver.

### 2.3. Khi nào đọc?

[Actor Ticking, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6) phân biệt Pre Physics, During Physics và Post Physics. Fixture gửi yêu cầu ở Pre, đọc kết quả khung ở Post; không đặt phần đọc tại During rồi đoán dữ liệu thuộc phía nào.

Thứ tự trên áp dụng cho đường đồng bộ đã chọn, không cho biết từng substep và không tự chuyển được sang async.

## 3. Cấu hình bước và ngân sách: hiểu trước khi nhập số

Đối chiếu tên trường với [UPhysicsSettings, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/PhysicsEngine/UPhysicsSettings?application_version=5.5). Bốn trường cần kiểm là bật/tắt chia bước, giới hạn thời gian một bước con, số bước con tối đa và giới hạn delta vật lý. Tick Physics Async và Async Fixed Time Step Size thuộc đường chạy khác; không nhập nhằng chúng với hồ sơ đồng bộ của bài.

Một mô hình tính tay hữu ích, **không phải bản sao thuật toán engine**, là:

```text
D = khoảng game-frame giả định, tính bằng giây
h = giới hạn bước con được khai báo
N = số bước con tối đa được khai báo

NeedEstimate = ceil(D / h)
NominalCoverage = h * N
BudgetPressure = NeedEstimate > N
```

Đây là mô hình **nhu cầu**, không phải instrument. Clamp, smoothing, đường solver và phiên bản có thể làm khoảng thực khác D giả định.

Ví dụ tự tính với `h=1/120 s`, `N=8`:

| D giả định | Nhu cầu danh nghĩa | So với N=8 | Cách nói đúng |
|---|---:|---|---|
| 1/60 s | 2 | Còn trong ngân sách | Dữ kiện thiết kế hợp lý để thử |
| 1/30 s | 4 | Còn trong ngân sách | Chưa phải số bước đã quan sát |
| 1/20 s | 6 | Còn trong ngân sách | Vẫn phải đo nhịp thật |
| 0,100 s | 12 | Vượt ngân sách | Cần đọc chính sách giới hạn và dữ liệu |
| 0,250 s | 30 | Vượt xa ngân sách | Ngoài kế hoạch fixture, không cố che bằng h nhỏ |

Tích danh nghĩa là 8/120≈0,06667 s. Khi D lớn hơn, mô hình không thể vừa giữ h, giữ N, vừa xử lý toàn bộ D; phải xem dữ kiện engine.

Ở tốc độ chuyển động chậm v, tích `v*h` giúp hình dung độ dời trong một bước giả định. Với v=20 cm/s và h=1/120 s, tích là khoảng 0,167 cm. Đây không phải chứng minh tiếp xúc chính xác, không phải ngưỡng collision phổ quát và không phải đề nghị tăng tốc vật thể.

### 3.1. Vì sao không giảm h đến mức nhỏ nhất?

Tăng công mô phỏng có thể làm khung sau dài hơn. Bớt rung nhưng vượt ngân sách thời gian chưa phải cấu hình dùng được.

Nếu OFF và S120 không khác biệt hữu ích, giữ kết quả đó; không tăng tốc hoặc làm scene phức tạp để buộc S120 thắng.

### 3.2. Bước khác số vòng giải

Substeps chia thời gian; solver iterations là chiều khác. Giữ số vòng giải và các settings khác không đổi.

Shape sai, scale lạ hoặc body chồng nhau cần sửa ở đầu vào, không che bằng tăng lượng xử lý.

## 4. Sản phẩm mẫu: Museum Step Desk

### 4.1. Dữ kiện hình học và body

Đơn vị chiều dài là cm, tương ứng mặc định Unreal Unit trong fixture. Mọi tọa độ dưới đây là world. Desk và BP_StepDesk là hai Actor độc lập; đặt BP_StepDesk tại tọa độ ToyBody vì body là root. Giữ rotation bằng 0 và scale bằng 1, không đổi World To Meters.

| Thành phần | Cấu hình cụ thể |
|---|---|
| `Desk` | StaticMesh có box collision; tâm (0,0,90), kích thước đầy đủ (400,240,20), mặt trên Z=100 |
| `ToyBody` | Cube cạnh 20; tâm ban đầu (-80,0,110,2), simple box vừa khít hình; scale component (1,1,1) |
| Body động | Movable; Simulate Physics=true; Enable Gravity=true; root của BP_StepDesk |
| Collision khối | Query and Physics; Object Type PhysicsBody; Block WorldStatic |
| Collision bàn | Query and Physics; WorldStatic; Block PhysicsBody |
| Physical Material | Cả hai dùng cùng `PM_StepDesk`: friction 0,02, restitution 0; hai combine mode Average, override rõ |
| Khối lượng | Override 1 kg, ghi cả yêu cầu và Get Mass; chỉ một body, không weld |
| Damping | Linear=0, Angular=0; không thay giữa các lượt |
| Quay | Khóa rotation X/Y/Z trên body cho bài quan sát tịnh tiến đơn giản |
| CCD | Giữ tắt cho fixture chuyển động chậm; không đổi đồng thời với Substepping |
| Thành phần khác | Mesh trang trí, chữ và camera không collision; không có body động thứ hai |

Dấu phẩy trong tọa độ Z=110,2 nghĩa là 110.2 khi nhập ô dùng dấu chấm thập phân. Đáy cube bắt đầu cao hơn mặt bàn 0,2 cm. Body sẽ ổn định trong warmup, không lấy trạng thái còn đang rơi làm baseline trượt. Không ép Z theo mặt bàn ở mỗi Tick; làm vậy sẽ thay mô phỏng bằng điều khiển transform.

Dùng asset cube kích thước 20 cm để body có scale một. Audit bounds và simple shape của cả cube/desk, không suy kích thước từ tên asset.

Camera nhìn nghiêng xuống bàn, không tham gia số liệu. Không có pawn chạm bàn hoặc script kéo khối.

### 4.2. Hai hồ sơ vật lý và ba nhịp chính

Đặt Project Settings trước phiên, dừng rồi chạy lại sau thay đổi. Nếu Editor yêu cầu restart, làm trước khi audit lại. Không sửa settings lúc đo.

| Trường | OFF | S120 |
|---|---:|---:|
| Substepping | false | true |
| Max Substep Delta Time | 0.008333333 s | 0.008333333 s |
| Max Substeps | 8 | 8 |
| Max Physics Delta Time | 0.100 s | 0.100 s |
| Tick Physics Async | false | false |
| Substepping Async | false | false |
| Use Fixed Frame Rate | false | false |
| Global Time Dilation / Custom Time Dilation | 1 / 1 | 1 / 1 |

Ghi h/N cả ở OFF nhưng không coi chúng có hiệu lực khi tính năng tắt. Đây là giá trị thí nghiệm, không phải mặc định Epic.

Ba nhịp chính là giới hạn 60, 30 và 20 FPS. Có thể đặt bằng console của phiên phát triển: `t.MaxFPS 60`, `t.MaxFPS 30`, `t.MaxFPS 20`. [Console Variables Reference của Epic](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-console-variables-reference) mô tả t.MaxFPS là giới hạn trên; nó không hứa máy sẽ đạt đúng số yêu cầu. Ghi giá trị trước thử để khôi phục sau thử, không mặc định trước đó luôn là 0.

Không dùng t.OverrideFPS, fixed frame rate hoặc time dilation để thay cap. Ghi và giữ VSync, smooth frame rate, foreground, giới hạn driver nhất quán.

Bộ chính có 2 hồ sơ×3 nhịp×3 lần lặp=**18 lượt**, mỗi lượt một world mới và một lần trượt. Ví dụ S120-C30-R2 chưa chứa kết quả PASS.

### 4.3. Đầu vào, đầu ra và cổng bàn giao

Đầu vào là fixture/settings đã audit và Space mới; đầu ra là Samples có serial, Summary, nghiệm thu và giới hạn kết luận.

Đường thực hiện là:

```mermaid
flowchart TD
    A[Audit asset và settings] --> B{Đủ bằng chứng đầu vào}
    B -->|Không| C[Giữ NOT RUN hoặc từ chối setup]
    B -->|Có| D[Tạo world và warmup]
    D --> E{Body hợp lệ và đã ổn định}
    E -->|Không| F[Rejected với lý do cụ thể]
    E -->|Có| G[Ready chờ Space mới]
    G --> H[Pre Physics phát lệnh một lần]
    H --> I[Chaos xử lý theo cấu hình]
    I --> J[Post Physics chụp một mẫu]
    J --> K{Đạt cửa sổ hoặc lỗi}
    K -->|Chưa| H2[Pre chỉ cập nhật serial]
    H2 --> I
    K -->|Lỗi| L[Giữ mẫu và báo lượt không hợp lệ]
    K -->|Hết cửa sổ| M[Complete và tổng kết]
    M --> N{Nhịp và hồ sơ đủ so sánh}
    N -->|Chưa| O[INCONCLUSIVE kèm dữ kiện]
    N -->|Đủ| P[So quality cùng chi phí]
    P --> Q[Quyết định có điều kiện]
```

Sau khung bắt đầu, Pre chỉ cấp serial, không phát lại lệnh; KickCount giữ bằng 1.

| Quyết định thiết kế | Lý do | Điều phải bảo vệ |
|---|---|---|
| Một khối chậm, mặt bàn phẳng, khóa quay | Tách vấn đề nhịp thời gian khỏi nhiều bậc tự do | Không suy kết quả sang toàn bộ nội dung vật lý của game |
| Một lệnh bắt đầu, không lực liên tục | Không làm số Tick trở thành số lần thúc chuyển động | KickCount=1; không nhân lệnh theo substeps ước lượng |
| Mỗi lượt một world mới | Tránh vận tốc, body state và bộ đếm còn từ lượt cũ | Rời phiên trước khi đổi hồ sơ hoặc lặp lại |
| Readout Post Physics, cùng serial với Pre | Gắn dữ kiện với một lần cập nhật của fixture | Không ghép vận tốc mới với vị trí lưu ở khung cũ |
| Thu mẫu trong mảng có trần | Giảm Print String làm thay nhịp đang đánh giá | Lỗi đầy mảng phải lộ, không âm thầm rơi mẫu |
| Ghi settings bằng chứng ngoài nhãn hồ sơ | Tránh ghi S120 trong UI nhưng project vẫn OFF | Có ảnh hoặc bản ghi cấu hình được người kiểm xác nhận |
| Chỉ số chất lượng và thời gian được tách | Không lấy “mượt mắt” làm đồng nghĩa “đủ nhanh” | Có lượt quality và lượt profiling phù hợp riêng |

Thiếu body, warmup hỏng, gián đoạn thời gian hoặc đầy mảng dẫn tới Rejected có lý do. Đó là lượt đo không hợp lệ, không tự thành quality FAIL của S120.

### 4.4. Cổng bàn giao của sản phẩm đầu-cuối

Sản phẩm không kết thúc khi khối đã trượt. Người nhận phải đi được từ asset và settings đến một quyết định có thể rà lại: dựng mục 4–5 → nối graph mục 6–7 → chạy kế hoạch mục 8 → xét điều kiện trước quality ở mục 9 → lưu hồ sơ mục 10. Đường ấy giữ ba loại bằng chứng riêng: đầu vào được audit, dữ liệu quan sát được và kết luận được phép rút ra.

| Cổng | Bằng chứng tối thiểu | Nếu chưa đạt |
|---|---|---|
| Nguồn | Cùng revision của cube/desk/material, đúng root và một readout; hồ sơ settings có version | Không dùng ảnh khối trượt để bỏ qua audit; sửa nguồn trước world mới |
| Sẵn sàng | Readout đã đăng ký, body mô phỏng và warmup đạt chuỗi ổn định | Giữ lý do setup/warmup; không phát lệnh sớm để lấy đủ 18 hàng |
| Thu mẫu | Một KickCount, StartSeq được chụp, serial tăng, cửa sổ và buffer còn hợp lệ | Giữ mẫu tới lỗi và trạng thái Rejected; không biến phần còn lại thành số 0 |
| So sánh | Cặp cùng điều kiện, từng lượt qua đủ ComparisonEligibility | Lưu attempt bị loại như dữ kiện phụ, không đưa vào median của nhóm chuẩn |
| Chất lượng | Q01–Q06 được xét trên mẫu đúng revision, với giới hạn quan sát đã nêu | Chỉ ra tiêu chí FAIL hoặc chưa đủ dữ kiện, không gộp thành “vật lý hỏng” |
| Quyết định | Quality và câu hỏi chi phí có bằng chứng riêng, Unknowns được ghi rõ | Chưa đo thì Cost=NOT MEASURED; chưa đủ thì hoãn kết luận mở rộng |

Ba lựa chọn thiết kế có thể đối chiếu ngay: **một lệnh và world mới** giữ điều kiện đầu độc lập với số Tick; **Pre/Post chung serial** làm rõ lệnh nào đi với bộ số liệu nào; **điều kiện đủ trước tiêu chí chất lượng** ngăn dữ liệu ngoài kế hoạch bị dùng để chọn cấu hình. Mảng hữu hạn còn buộc lỗi mất mẫu lộ ra, thay vì trình bày một đường cong đã bị cắt như toàn bộ lượt.

Ngoại lệ điển hình: lượt có Stage=Complete và đủ tail, nhưng người nhận chỉ tìm được ảnh settings OFF trong khi nhãn là S120. Không suy ra graph đã tự sửa settings, cũng không sửa nhãn sau khi nhìn kết quả. Giữ lượt cùng SETTINGS_UNVERIFIED, kiểm cấu hình thật rồi tạo world mới và Attempt khác. Nếu đã so sánh chất lượng mà chưa có profiling phù hợp, bàn giao phần quality như kết quả có giới hạn, không gắn thêm kết luận chi phí.

## 5. Tạo asset, trạng thái và hợp đồng dữ liệu

### 5.1. Component tree

```text
BP_StepDesk  [Actor, Tick Group = Pre Physics, Tick Interval = 0]
  ToyBody    [StaticMeshComponent, Root, cấu hình body theo mục 4]
  StepReadout [BPC_StepReadout, Tick Group = Post Physics, Interval = 0]

Level:
  Desk       [Actor tĩnh, chỉ mặt bàn có collision]
  BP_StepDesk [đúng một instance]
  Camera     [không collision]
  Ánh sáng và chữ hướng dẫn
```

ToyBody làm root nhưng không chứa Desk; readout không tạo body hoặc điều khiển vị trí.

Bật Start with Tick Enabled và Auto Receive Input=Player 0 cho Actor. Space chỉ có một binding tại đây, không lặp trong Level Blueprint.

### 5.2. Enum và Struct

Tạo `E_StepDeskStage`: `Warming`, `Ready`, `Running`, `Complete`, `Rejected`.

Tạo Struct `S_StepDeskSample`:

| Field | Kiểu Blueprint | Ý nghĩa |
|---|---|---|
| RunLabel | String | Tên phiên đã khai báo |
| Seq | Integer | Serial Pre đã ghép mẫu |
| PreGameDeltaSec | Real | Delta game của Pre cùng serial |
| PreRealDeltaSec | Real | Khoảng thực giữa hai Pre |
| RealAgeSec, GameAgeSec | Real | Tuổi tại Post kể từ mốc lệnh |
| PositionCm | Vector | Vị trí world của ToyBody tại Post |
| VelocityCmSec | Vector | Vận tốc body tại Post |
| BottomGapCm | Real | Position.Z - 10 - 100, proxy hình học |
| DemandEstimate | Integer | Nhu cầu danh nghĩa khi S120 được khai báo |
| bDemandAvailable | Boolean | Có được phép diễn giải estimate không |
| bOverNominalBudget | Boolean | Estimate > 8 trong hồ sơ S120 |
| bGameDeltaAboveMax | Boolean | Delta game của Pre > 0.100 s |
| KickCount | Integer | Số lệnh bắt đầu được gọi |
| bSimulating | Boolean | Kết quả Is Simulating Physics lúc đọc |

Không tạo ActualSubsteps/PhysicsElapsed/SolverCostMs từ công thức; recipe này chưa đo các đại lượng ấy.

Tạo Struct `S_StepDeskResult`: RunLabel, Stage, RejectReason, SampleCount, KickCount, CaptureDurationRealSec, CaptureDurationGameSec, ValidIntervalCount, SumIntervalRealSec, ObservedTickHz, MinIntervalRealSec, MaxIntervalRealSec, DeltaXFinalCm, TailSampleCount, TailZRangeCm, MinBottomGapCm, MaxSpeedCmSec, TailMaxSpeed, PressureSampleCount, GameDeltaAboveMaxSamples và `ComparisonEligibility` dạng String. Các field chưa có dữ liệu cần cờ hợp lệ riêng hoặc hiển thị NOT CAPTURED, không dùng 0 thay “chưa biết”.

### 5.3. Biến của bộ điều khiển

Biến cấu hình editable trước Play:

- `RunLabel`: chuỗi không rỗng, ví dụ OFF-C60-R1.
- `ProfileDeclared`: Enum OFF hoặc S120; đây là lời khai, không phải getter settings.
- `CapRequested`: 60, 30 hoặc 20 trong phép thử chính.
- `SettingsEvidenceId`: mô tả bằng chứng cấu hình, không rỗng.
- `bSettingsAudited`: false mặc định; người dựng chỉ bật sau khi audit phiên bản và hồ sơ thực.
- `WarmupMinSec=2.0`, `WarmupMaxSec=30.0`, `CaptureMinSec=3.0`.
- `MaxAcceptedGapSec=0.25`, `MaxSamples=512`, `StableNeed=10`.
- `StartVelocityDelta=(20,0,0)`, dùng như velocity change trong lệnh bắt đầu.

Biến runtime:

```text
Stage = Warming
PendingStart = false
Seq = 0
LastCapturedSeq = -1
KickCount = 0
WarmupStableCount = 0
bHavePreviousPre = false
bCapturePending = false
BeginReal = 0
PreviousPreReal = 0
CurrentPreRealDelta = 0
CurrentPreGameDelta = 0
KickReal = 0
KickGame = 0
StartPosition = (0,0,0)
Samples = mảng S_StepDeskSample rỗng
RejectReason = ""
```

Không dùng GameInstance/SaveGame giữ body state hoặc bộ đếm giữa các world; lưu hồ sơ ở ngoài phiên.

BPC_StepReadout giữ một biến `DeskOwner` kiểu BP_StepDesk reference. BeginPlay lấy Get Owner → Cast to BP_StepDesk, kiểm Is Valid và gọi `RegisterReadout(Self)`. Nếu đăng ký hai lần, BP_StepDesk từ chối setup. Bằng cách này bộ điều khiển biết phần đọc tồn tại trước khi cho Ready.

### 5.4. Cái gì phải kiểm bằng tay?

ProfileDeclared không phải getter Project Settings. Audit trang Physics, thời gian cố định/async/cap và component; bằng chứng ghi engine, revision, thời điểm.

bSettingsAudited chỉ chống quên. Không có chứng cứ cấu hình đã kiểm thì SETTINGS_UNVERIFIED dù graph thu xong.


## 6. Recipe Blueprint: khởi tạo và warmup

Các block text mô tả nối node, không thể dán thành Blueprint. Tạo Function/pin theo Struct, nhánh lỗi rõ; không Delay/Timer trên đường cấp serial/chụp mẫu.

### 6.1. RegisterReadout và BeginPlay

`RegisterReadout(ReadoutRef)` chỉ nhận component đã được cast về đúng lớp, Get Owner bằng Self. Nếu đã đăng ký một reference khác hoặc đăng ký lần hai, gọi RejectRun với `READOUT_REGISTRATION_INVALID`. Chỉ một component đọc được phép gọi đường chụp mẫu.

Đăng ký mặc định false. Actor BeginPlay không reset nó vì component có thể đã BeginPlay trước, và không ghi đè Stage=Rejected. Không thêm Delay để che thứ tự này.

```text
BP_StepDesk.BeginPlay:
  nếu Stage == Rejected: return
  kiểm ToyBody tồn tại và là RootComponent
  kiểm Readout component đúng lớp tồn tại duy nhất trong Blueprint
  kiểm RunLabel, SettingsEvidenceId không rỗng
  kiểm bSettingsAudited == true
  kiểm CapRequested thuộc {60,30,20}
  kiểm ProfileDeclared thuộc {OFF,S120}
  kiểm MaxSamples == 512, StableNeed == 10
  kiểm StartVelocityDelta == (20,0,0)
  nếu một kiểm tra sai:
    RejectRun("SETUP_FIELDS_INVALID"); return

  Stage = Warming
  BeginReal = Get Real Time Seconds
  PreviousPreReal = BeginReal
  bHavePreviousPre = false
  Samples.Clear
  Seq = 0; LastCapturedSeq = -1
  KickCount = 0; PendingStart = false
  bCapturePending = false; WarmupStableCount = 0
  RejectReason = ""
```

Runtime preflight chỉ kiểm phần có reference/getter. Kích thước, material, settings và script khác vẫn cần audit ngoài graph.

### 6.2. Pre Physics mỗi khung

PrepareFrame(DeltaSeconds) chỉ được gọi một lần từ Actor Event Tick. Lưu thời gian vào biến trước khi dùng nhiều nhánh.

```text
PrepareFrame(DeltaSeconds):
  nếu Stage thuộc {Complete,Rejected}: return
  nếu ToyBody không hợp lệ:
    RejectRun("BODY_MISSING"); return
  nếu không Is Simulating Physics(ToyBody, None):
    RejectRun("BODY_NOT_SIMULATING"); return
  nếu DeltaSeconds <= 0:
    RejectRun("GAME_DELTA_INVALID"); return

  NowReal = Get Real Time Seconds
  nếu bHavePreviousPre:
    DReal = NowReal - PreviousPreReal
    nếu DReal <= 0:
      RejectRun("REAL_CLOCK_INVALID"); return
    nếu Stage == Running và DReal > MaxAcceptedGapSec:
      RejectRun("TIMING_GAP"); return
  nếu chưa có PreviousPre:
    DReal = 0
    bHavePreviousPre = true

  PreviousPreReal = NowReal
  CurrentPreGameDelta = DeltaSeconds
  CurrentPreRealDelta = DReal
  Seq = Seq + 1
  bCapturePending = false

  nếu Stage == Ready và PendingStart:
    StartOnce(NowReal)
    nếu Stage != Running: return

  nếu Stage == Running:
    bCapturePending = true
```

DReal=0 lần đầu chưa phải khoảng đo. Warmup mất chuỗi ổn định nếu khoảng lớn; Running gặp khoảng >0,25 s thì bị loại, không bù mẫu.

Không lặp AddImpulse theo DemandEstimate và không nhân StartVelocityDelta với DeltaSeconds; cả hai làm sai điều kiện đầu.

### 6.3. Warmup ở Post Physics

BPC_StepReadout.Event Tick gọi `ReadFrame` một lần. Trong Stage Warming hoặc Ready, nó đọc cùng một bộ giá trị vị trí và vận tốc để kiểm tra trạng thái nền, không ghi Samples chính.

```text
ReadFrame trong warmup:
  kiểm DeskOwner hợp lệ và đã đăng ký component hiện tại
  đọc một lần Pos = ToyBody.GetWorldLocation
  đọc một lần Vel = ToyBody.GetPhysicsLinearVelocity(None)
  đọc một lần NowReal = Get Real Time Seconds

  StableNow =
    CurrentPreRealDelta > 0
    và CurrentPreRealDelta <= 0.12
    và Length(Vel) <= 1.0 cm/s
    và Abs(Pos.Y) <= 0.5 cm
    và Abs(Pos.Z - 110.0) <= 0.5 cm
    và ToyBody vẫn Simulating

  nếu StableNow:
    WarmupStableCount += 1
  ngược lại:
    WarmupStableCount = 0
    nếu Stage == Ready:
      Stage = Warming
      PendingStart = false

  nếu Stage == Warming:
    nếu NowReal - BeginReal >= WarmupMaxSec:
      RejectRun("WARMUP_TIMEOUT"); return
    nếu NowReal - BeginReal >= WarmupMinSec
       và WarmupStableCount >= StableNeed
       và readout đã đăng ký:
      Stage = Ready
      thông báo Ready một lần, không log từng khung
```

Mốc Z=110 dựa vào cube không xoay/scale. Biên ±0,5 cm là tiêu chí bài; sai mốc phải kiểm scene/collision, không tự mở biên.

WarmupMaxSec=30 s để người dùng đóng console. Quá hạn chưa Ready thì từ chối; sau Ready vẫn kiểm ổn định, mất ổn định thì hủy PendingStart.

Đóng console trước thu mẫu. Đổi cap sau Space là ca riêng ngoài bộ so sánh chính.

### 6.4. Space và StartOnce

Space chỉ đặt PendingStart từ Ready và chưa pending; không phát lệnh/reset trong Running/Complete/Rejected. Không Print String liên tục khi đo.

[AddImpulse, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/AddImpulse?application_version=5.5) có cờ Vel Change. Recipe đặt true để vector đầu vào là thay đổi vận tốc, không phụ thuộc mass. Đây là lựa chọn tạo điều kiện đầu cho khối đồ chơi chậm, không phải lực liên tục.

```text
StartOnce(NowReal):
  PendingStart = false
  nếu Stage != Ready hoặc KickCount != 0:
    RejectRun("START_STATE_INVALID"); return

  kiểm ToyBody hợp lệ, Simulating, readout đã đăng ký
  đọc PreVelocity và PrePosition
  nếu Length(PreVelocity) > 1.0:
    RejectRun("START_BODY_NOT_STILL"); return
  nếu CurrentPreRealDelta <= 0 hoặc > 0.12:
    RejectRun("START_TIMING_UNSTABLE"); return

  KickReal = NowReal
  KickGame = Get Game Time in Seconds
  StartPosition = PrePosition
  StartSeq = Seq
  Stage = Running
  KickCount = 1
  ToyBody.AddImpulse(
    Impulse = StartVelocityDelta,
    BoneName = None,
    VelChange = true)
```

Giữ Get Mass trong hồ sơ body. Đổi cờ Vel Change tạo revision điều kiện đầu mới.

Không set transform/vận tốc trong Running. Reset bằng dừng phiên và mở world mới.

## 7. Chụp mẫu Post Physics và kết thúc hữu hạn

### 7.1. Một serial, một snapshot

Ở Running, ReadFrame gọi `CapturePostFrame`. Function kiểm bCapturePending, Seq và identity của readout. Thiếu pending nghĩa là chưa có Pre tương ứng; không tự lấy lại mẫu cũ.

[GetPhysicsLinearVelocity, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetPhysicsLinearVelocity?application_version=5.5) đọc vận tốc của body được chỉ định. Fixture có một StaticMeshComponent, BoneName=None. Không thay bằng Get Actor Location cũ từ input hoặc vận tốc của camera.

```text
CapturePostFrame:
  nếu Stage != Running: return
  nếu chưa bCapturePending:
    RejectRun("POST_WITHOUT_PRE"); return
  nếu LastCapturedSeq == Seq:
    RejectRun("DUPLICATE_POST_SAMPLE"); return
  nếu Samples.Length >= MaxSamples:
    RejectRun("SAMPLE_BUFFER_FULL"); return

  kiểm ToyBody hợp lệ và đang Simulating
  NowReal = Get Real Time Seconds
  NowGame = Get Game Time in Seconds
  Pos = Get World Location(ToyBody)
  Vel = Get Physics Linear Velocity(ToyBody, None)
  bSim = Is Simulating Physics(ToyBody, None)

  RealAge = NowReal - KickReal
  GameAge = NowGame - KickGame
  nếu RealAge < 0 hoặc GameAge < 0:
    RejectRun("AGE_INVALID"); return

  Gap = Pos.Z - 10.0 - 100.0
  nếu Abs(Pos.X - StartPosition.X) > 80.0
     hoặc Abs(Pos.Y) > 5.0
     hoặc Abs(Pos.Z - 110.0) > 10.0
     hoặc Length(Vel) > 40.0:
    RejectRun("FIXTURE_ENVELOPE_EXCEEDED"); return

  nếu ProfileDeclared == S120:
    bDemandAvailable = true
    Demand = Ceil(CurrentPreGameDelta / (1.0/120.0))
    Pressure = Demand > 8
  nếu ProfileDeclared == OFF:
    bDemandAvailable = false
    Demand = 0
    Pressure = false

  tạo Sample bằng các biến vừa lưu và dữ liệu Pre cùng Seq
  thêm Sample vào Samples
  LastCapturedSeq = Seq
  bCapturePending = false

  nếu RealAge >= CaptureMinSec:
    Stage = Complete
    BuildSummary
```

OFF: Demand=0 chỉ là lưu kỹ thuật với cờ false, không là “0 substeps”. S120: Ceil có thể nhảy ở ranh giới làm tròn; Estimate/Pressure không phải số bước thực.

Envelope chỉ phát hiện ra ngoài phạm vi; dừng và báo lỗi, không kéo khối về để tiếp tục.

### 7.2. Vì sao snapshot không được đọc rải rác?

Lưu các Pure getter vào biến trong cùng CapturePostFrame. Đây là snapshot game-thread, không phải giao dịch nguyên tử của mọi dữ kiện solver.

Summary dùng Samples đã chụp, không gọi getter mới rồi gắn Seq cũ.

### 7.3. BuildSummary

BuildSummary là Function không latent sau Complete, duyệt mảng một lần bằng For Each, không sửa mảng hoặc lấy mẫu body mới. Khởi tạo các count/sum bằng 0; min/max interval lấy từ khoảng hợp lệ đầu, min gap/max speed lấy từ Sample đầu; tail min/max lấy từ mẫu tail đầu. Có cờ cho từng nhóm để không lấy 0 làm min giả. Đếm riêng các mẫu PreGameDelta>0,100 s vào GameDeltaAboveMaxSamples.

```text
BuildSummary:
  nếu Samples.Length < 2 hoặc KickCount != 1:
    ComparisonEligibility = "INSUFFICIENT_DATA"; return

  với mỗi Sample:
    nếu RunLabel sai hoặc Seq không tăng nghiêm ngặt:
      ComparisonEligibility = "SEQUENCE_INVALID"; return
    nếu Seq > StartSeq:
      ValidIntervalCount += 1
      SumIntervalRealSec += PreRealDeltaSec
      cập nhật Min/Max interval từ PreRealDeltaSec
    cập nhật MinBottomGap và MaxSpeed
    nếu bDemandAvailable và bOverNominalBudget:
      PressureSampleCount += 1
    nếu RealAgeSec >= 2.0:
      TailSampleCount += 1
      cập nhật TailMinZ, TailMaxZ, TailMaxSpeed

  nếu ValidIntervalCount <= 0 hoặc SumIntervalRealSec <= 0:
    ComparisonEligibility = "INTERVALS_INVALID"; return

  ObservedTickHz = ValidIntervalCount / SumIntervalRealSec
  Last = Samples.Last
  CaptureDurationRealSec = Last.RealAgeSec
  CaptureDurationGameSec = Last.GameAgeSec
  DeltaXFinalCm = Last.PositionCm.X - StartPosition.X
  TailZRangeCm = TailMaxZ - TailMinZ nếu TailSampleCount >= 2
  kiểm tính đủ của tail, nhịp mục tiêu và hồ sơ
  tạo Result
```

Bỏ khoảng Pre của StartSeq khỏi thống kê vì nó bắt đầu trước lệnh. Pre interval và tuổi tại Post là hai mốc khác, không ép bằng nhau.

ObservedTickHz dùng số khoảng/tổng thời gian, không trung bình 1/Delta. Bài tập 3 cho một ví dụ tính tay.

### 7.4. Trần và đầu ra

Dừng ở Post đầu tiên có tuổi≥3 s; ghi tuổi cuối thật, không giả nhãn đúng 3,000 s.

Giữ kiểm đầy mảng dù cap có vẻ đúng; không xóa vòng tròn rồi báo đã giữ đủ cửa sổ.

Sau Complete mới dump header/Result/Samples bằng Print String, Print to Screen=false, Print to Log=true. Dừng world trước lượt tiếp theo.

```text
STEPDESK_HEADER run=S120-C30-R2 profileDeclared=S120 capRequested=30
settingsEvidence=Settings-Revision-A sourceOfActualSubsteps=NOT_INSTRUMENTED
STEPDESK_SAMPLE seq=... realAge=... gameAge=... preRealDt=...
preGameDt=... x=... y=... z=... vx=... vy=... vz=...
gapProxy=... needEstimate=... needAvailable=... pressure=... kickCount=...
STEPDESK_RESULT durationReal=... durationGame=... sampleCount=...
tickHzObserved=... deltaX=... tailZRange=... minGapProxy=...
eligibility=... quality=... cost=NOT_MEASURED
```

Dấu ... là chỗ định dạng dữ liệu, không phải giá trị hợp lệ. Chưa chạy chỉ có biểu mẫu NOT RUN.

### 7.5. RejectRun và EndPlay

`RejectRun(Reason)` là Function dùng chung: nếu Stage đã Complete/Rejected thì không ghi đè nguyên nhân đầu; nếu chưa, đặt Stage=Rejected, RejectReason=Reason, PendingStart=false và bCapturePending=false. Giữ Samples đã có, tạo header ghi số mẫu đã giữ; không gọi BuildSummary như lượt đủ dữ kiện.

EndPlay hủy pending và bỏ reference readout; không tự chuyển phiên chưa đủ cửa sổ sang Complete. Ghi ABORTED ngoài phiên nếu thoát sớm.


## 8. Chạy bộ so sánh và kiểm tính đủ của dữ liệu

### 8.1. Trước lượt đầu

1. Lưu một revision cho fixture và chụp component/collision/material. Xác nhận chỉ có một BP_StepDesk, một readout và một mặt bàn collision.
2. Chọn hồ sơ OFF hoặc S120 trong Project Settings. Kiểm lại async, fixed frame rate, time dilation và mọi lựa chọn đã cam kết giữ cố định.
3. Ghi engine đầy đủ, loại phiên, độ phân giải, trạng thái VSync, cấu hình máy và SettingsEvidenceId. Kiểm nhãn ProfileDeclared khớp hồ sơ thật.
4. Đặt cap yêu cầu, đóng console và giữ cửa sổ chạy ở foreground. Không mở asset, compile shader hay thay tab trong cửa sổ đo.
5. Chạy world mới, chờ Ready. Nếu warmup bị từ chối, ghi lý do và sửa nguyên nhân, không tắt các cổng.
6. Bấm Space một lần. Chờ Complete, lấy log và bảng nghiệm thu; sau đó dừng phiên.

Khi kiểm cấu hình thực, đọc Get Mass cho đúng ToyBody và ghi `RuntimeMassKg`. Yêu cầu của fixture là 1 kg; dùng dung sai đọc 0,01 kg cho cổng này. Nếu không có cách đọc đúng body hoặc dữ liệu khác xa yêu cầu, để setup chưa xác nhận, không thay cột Measured bằng số 1 đã nhập.

Không trộn PIE nặng Editor với packaged nhẹ rồi gán khác biệt cho Substepping.

### 8.2. Thứ tự 18 lượt

| Nhóm | Ba lần lặp độc lập | Dữ kiện giữ nguyên |
|---|---|---|
| OFF-C60 | R1, R2, R3 | OFF, cùng fixture |
| S120-C60 | R1, R2, R3 | S120, cùng fixture |
| OFF-C30 | R1, R2, R3 | Chỉ cap khác nhóm OFF-C60 |
| S120-C30 | R1, R2, R3 | Chỉ cap khác nhóm S120-C60 |
| OFF-C20 | R1, R2, R3 | Chỉ cap khác nhóm OFF-C60 |
| S120-C20 | R1, R2, R3 | Chỉ cap khác nhóm S120-C60 |

Có thể đảo thứ tự nhóm, nhưng phải ghi thứ tự thật. Giữ lượt bị loại; đổi fixture thì tạo revision và chạy lại cặp liên quan.

Mỗi nhãn dùng một lượt. Lượt lỗi chạy lại có Attempt2, giữ lý do cũ. Ba lần lặp không bảo đảm mọi phần cứng.

### 8.3. Cổng ComparisonEligibility

Sau Complete, tách “đã thu xong” với “được phép đưa vào bảng so sánh”.

| Cổng | Điều kiện của fixture | Không đạt thì |
|---|---|---|
| Settings | Bằng chứng đã kiểm khớp ProfileDeclared/CapRequested | SETTINGS_UNVERIFIED |
| Body | Đúng shape, material, mass, không script khác | FIXTURE_UNVERIFIED |
| Lệnh | KickCount=1, StartSeq có mẫu, serial tăng không trùng | COMMAND_OR_SEQUENCE_INVALID |
| Cửa sổ | DurationReal từ 3,0 đến 3,25 s; không Reject | WINDOW_INVALID |
| Mẫu | Có ≥2 mẫu, ≥1 khoảng đo; mọi khoảng dùng thống kê >0 | INTERVALS_INVALID |
| Tail | Có ít nhất 8 mẫu ở RealAge≥2 s | TAIL_INSUFFICIENT |
| Nhịp | ObservedTickHz nằm từ 0,8×Cap đến 1,25×Cap | RATE_OUTSIDE_PLAN |
| Thời gian | Không pause/đổi time dilation/fixed-time trong lượt | CLOCK_CONTEXT_INVALID |
| Ngân sách danh nghĩa | Không dùng lượt có khoảng lớn ngoài kế hoạch như ca bình thường | TIMING_OUTSIDE_PLAN |

Biên nhịp là chính sách bài: cap 30 nhưng đo 21 Hz không phải ca 30 đạt; giữ dữ liệu phụ và ghi lại kế hoạch nếu đổi.

Đối với cổng ngân sách của phép so sánh chính, ghi lại mọi PreGameDelta>0,06667 s và mọi PreGameDelta>0,100 s. Có một khoảng lớn như vậy thì gắn `TIMING_OUTSIDE_PLAN` cho so sánh chuẩn, kể cả hồ sơ OFF, để hai bên có cùng điều kiện loại. Không dùng Pressure của OFF=false để bỏ sót khoảng xấu, vì OFF không có DemandEstimate có ý nghĩa.

Ghi min/max khoảng; average đạt không che được frame dài và không biến cap thành fixed timestep.

## 9. Đọc chất lượng, giới hạn và chi phí

### 9.1. Chỉ số nào đang được đánh giá?

DeltaXFinal đo X cuối trừ X trước lệnh. Nếu cuối cửa sổ còn trượt, phải xét Duration thật thay vì coi hai lượt cùng thời điểm.

TailZRange là biên Z của **mẫu Post** sau 2 s, có thể bỏ lỡ dao động giữa mẫu. Bằng 0 không chứng minh đứng yên tuyệt đối.

BottomGap=Z-10-100 chỉ là proxy hình học của cube khóa quay, không phải penetration depth contact solver. Mở khóa quay làm mất giả định.

Giữ cả vận tốc và vị trí; không chọn riêng cột ủng hộ kết luận.

### 9.2. Tiêu chí quality cho sản phẩm minh họa

Chỉ áp dụng sau khi ComparisonEligibility=ELIGIBLE:

| Mã | Mục tiêu do bài đặt | Cách kết luận |
|---|---|---|
| Q01 | Dịch X cuối không âm quá 0,2 cm và không vượt 40 cm | Ngoài biên: FAIL điều kiện sản phẩm, điều tra graph/fixture |
| Q02 | Mọi mẫu có Abs(Y)≤0,5 cm | Lệch ngang cần giải thích, không tự sửa transform |
| Q03 | MinBottomGap≥-0,5 cm | Proxy vượt biên: cần xem shape, lấy mẫu và contact |
| Q04 | TailZRange≤0,2 cm và TailMaxSpeed≤1 cm/s | Chỉ đạt chỉ báo hậu kỳ theo cách lấy mẫu này |
| Q05 | Ba lần lặp cùng nhóm đủ điều kiện, không giấu lượt loại | Thiếu một lượt: chưa hoàn tất nhóm |
| Q06 | Median DeltaX của cap 30/20 lệch không quá 1 cm so với cap 60 cùng hồ sơ | Mức chấp nhận cho ứng dụng này, không định luật vật lý |

Các ngưỡng là yêu cầu sản phẩm, không bảo đảm Epic. Đổi ngưỡng sau khi xem số phải tạo revision và đánh lại tập liên quan.

Cả hai đạt thì chưa có lợi ích quality buộc dùng S120. Chỉ S120 đạt thì giới hạn kết luận trong điều kiện đã ghi; cả hai fail thì kiểm baseline.

### 9.3. Giới hạn danh nghĩa không phải lỗi do thiết bị

Ví dụ tính tay D=0,09 s cho NeedEstimate=11>8. Chưa instrument thì không biết engine đã clamp, kéo dài bước hay xử lý theo đường khác.

Max Physics Delta Time và GameAge≈RealAge không chứng minh solver đã tích phân đủ thời gian thực; đây không phải đồng hồ solver.

Không cố gây treo main thread. Gián đoạn tự nhiên được giữ như lượt ngoài kế hoạch; phân tích delta dài trên giấy.

### 9.4. Hiệu năng phải đo theo câu hỏi

[Stat Commands, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6) cung cấp `stat unit`, `stat fps` và các nhóm thống kê. Dùng chúng để định hướng xem thời gian khung nằm ở đâu; một số Frame không tự nói toàn bộ CPU đang tốn cho Chaos.

18 lượt là quality runs có recorder/cap, không phải benchmark. Profiling dùng cặp riêng cùng revision/build/thiết bị và câu hỏi rõ; không đo dump log làm chi phí bước.

Khi cap=20, thời gian khung gần 50 ms có thể bao gồm chờ để giữ cap. Nó không đồng nghĩa CPU vật lý đã dùng 50 ms. Không trừ hai con số FPS đã bị cap rồi gọi là chênh chi phí solver.

Đặt AllowedPhysicsCostMs trước phép đo. Chưa có ngân sách hoặc phép đo phù hợp thì Cost=NOT MEASURED, quyết định mở rộng=INCONCLUSIVE.

### 9.5. Async, timer và tính xác định

Async đổi hợp đồng thời gian; không chỉ bật checkbox rồi giữ cách ghép Pre/Post, cũng không tùy ý thao tác Widget từ async callback.

Timer 1/120 s trên game thread không tương đương lấy mẫu từng substep; recipe không dùng nó làm bộ đếm solver.

Fixed timestep không tự bảo đảm tái diễn bit-for-bit giữa mọi máy/build. Bài chỉ đánh giá sai khác quan sát có giới hạn.

## 10. Ma trận nghiệm thu và hồ sơ bàn giao

Các hàng T01–T12 là **ca độc lập**, khôi phục fixture nền và world mới trước ca cần chạy. Không cộng dồn một cấu hình lỗi của T04 vào T05. Ban đầu mỗi ô Observed để NOT RUN.

| Mã | Điều kiện / thao tác | Kết quả cần kiểm |
|---|---|---|
| T01 | Nền đúng, cap và hồ sơ được audit, chờ Ready | Đúng body/readout, ổn định ≥10 mẫu, không lệnh sớm |
| T02 | Bấm Space một lần từ Ready | KickCount=1, có StartSeq, thu tới Complete |
| T03 | Bấm Space thêm trong Running | Không phát lại lệnh, không reset Samples |
| T04 | Cố ý chưa audit settings trước phiên | SetupRejected; không có dữ liệu quality giả |
| T05 | Bỏ readout khỏi Blueprint bản sao thử nghiệm | Không Ready; lỗi setup có lý do |
| T06 | Tắt Simulate Physics trước Play | BODY_NOT_SIMULATING hoặc cổng setup tương đương |
| T07 | Khởi tạo lệch body khỏi bàn | Warmup không được nhận là baseline ổn định hợp lệ |
| T08 | Chọn cap không thuộc ba nhịp chính | Setup từ chối, không tự đổi về 60 |
| T09 | Cùng nhóm chạy ba world mới | Ba hồ sơ độc lập, không dùng lại vận tốc hoặc log |
| T10 | Dữ liệu có khoảng dài tự nhiên >0,25 s | TIMING_GAP, giữ mẫu trước lỗi và không báo ELIGIBLE |
| T11 | Mô phỏng trên giấy tình huống 512 mẫu đã đầy | Nhánh BufferRejected, không xóa vòng tròn âm thầm |
| T12 | Thoát phiên trước đủ cửa sổ | Hồ sơ ABORTED/NOT COMPLETE, không suy từ ảnh cuối |

T10 chỉ chạy khi có gián đoạn tự nhiên; T11 là đọc graph/harness riêng. Rà tĩnh không phải runtime PASS, không gây treo hoặc chạy vô hạn.

Hồ sơ bàn giao tối thiểu:

```text
FixtureRevision:
EngineVersion / BuildType / RunMode:
Device / Resolution / Foreground / VSync:
ProfileDeclared / SettingsEvidenceId:
SettingsActuallyChecked:
CapRequested / CapEvidence:
RunLabel / Attempt / Order:
Stage / RejectReason:
SampleCount / KickCount / StartSeq:
RealDuration / GameDuration:
ObservedTickHz / MinInterval / MaxInterval:
DeltaXFinal / TailCount / TailZRange / TailMaxSpeed / MinGapProxy:
PressureSamples / GameDeltaAboveMaxSamples:
ComparisonEligibility:
Q01..Q06:
CostQuestion / Tool / AllowedBudget / MeasuredCost:
Conclusion / Unknowns / NextControlledChange:
```

Conclusion phải truy về hàng mẫu/settings đúng revision; ảnh đẹp hoặc log thiếu ngữ cảnh không thay thế hồ sơ.


## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả có thể có | Cách sửa / kiểm lại |
|---|---|---|
| Khối đi xa hơn khi FPS cao | AddImpulse nằm trên Tick làm số lần khởi tạo tăng theo nhịp, nên không còn cùng điều kiện đầu | Đưa lệnh về StartOnce, kiểm KickCount=1 và T03 trước khi so displacement |
| Có 180 dòng nên báo 180 substeps | Đếm mẫu game-thread thành bước solver làm kết luận sai tầng và che phần chưa instrument | Giữ tên SampleCount và ActualSubsteps=NOT INSTRUMENTED; truy lại nguồn của từng cột |
| S120 trong header nhưng kết quả lạ | Enum khai báo khác Project Settings khiến các hàng bị gom sai nhóm | Đối chiếu SettingsEvidenceId, version và cấu hình sau restart; tạo Attempt mới, không sửa nhãn theo kết quả |
| Cap 30 nhưng nhịp thực chỉ 18 | Cap là giới hạn trên, không nâng năng lực máy; coi lượt này là 30 sẽ so điều kiện khác nhau | Đánh RATE_OUTSIDE_PLAN, giữ dữ kiện và kiểm foreground/tải nền; chỉ chạy lại khi điều kiện phù hợp |
| Đọc vận tốc cũ hoặc không nhất quán | During Physics hoặc getter từ lượt khác có thể ghép hai mốc thành một sample, làm thống kê mất nghĩa | Dùng readout Post và lưu các getter vào biến cùng Seq; đối chiếu StartSeq/LastCapturedSeq ở T02 |
| Khối được kéo về đều mỗi Tick | Script ép transform tranh quyền với Chaos, nên chuyển động không còn do riêng mô phỏng quyết định | Bỏ đường ép transform trong Running, audit graph/revision và khởi tạo world mới |
| Rung không giảm dù h nhỏ | Shape, scale, body chồng nhau hay tiếp xúc sai có thể chi phối; tăng xử lý chưa sửa đầu vào | Audit baseline từng yếu tố rồi thử lại cặp cùng revision; không tăng N để che lỗi nguồn |
| Log mượt, hình lại khác | Post lấy mẫu thưa hoặc hình trình bày theo lịch khác, nên dao động giữa mẫu có thể bị bỏ qua | Ghi giới hạn TailZRange và metadata quan sát; không gọi khoảng mẫu là biên rung nội bộ solver |
| Đạt FPS cap nên báo không tốn thêm CPU | Thời gian chờ giữ cap có thể che chênh công xử lý, khiến quyết định ngân sách thiếu chứng cứ | Lập cặp profiling riêng, cùng điều kiện và câu hỏi chi phí; chưa đo giữ NOT MEASURED |
| Đổi async rồi giữ nguyên số liệu so sánh | Hợp đồng thời gian thay đổi làm cách ghép Pre/Post không còn đủ, nên hai tập không cùng thiết kế đo | Tạo thiết kế đo/revision mới và xác minh đường dữ liệu; không ghép vào bộ 18 lượt đồng bộ |
| Các lượt sau lệch dần | Dùng lại body hoặc bỏ lượt xấu giữ ảnh hưởng lịch sử và làm tập dữ liệu thiên lệch | World mới với RunLabel/Attempt riêng, giữ lý do mọi lượt loại và báo đủ ba lượt hợp lệ mỗi nhóm |
| TailZRange=0 nên tắt simulation | Body có thể ngủ hoặc mẫu không thấy dao động; tắt simulation thay hành vi khi cảnh đổi sau đó | Không đổi simulation từ chỉ số này; đánh riêng yêu cầu ứng dụng và giữ giới hạn quan sát |

Đây là hướng điều tra, chưa phải nguyên nhân đã đo. Giữ bằng chứng, thay một yếu tố và chạy lại cặp phù hợp.

## 12. Bài thực hành

Các đề bắt đầu từ fixture nền, không cộng dồn thay đổi. Làm trước khi mở đáp án. Trình tự đi từ tính toán và kiểm cổng đến chẩn đoán graph rồi quyết định tổng hợp. Mỗi lời giải cần ghi dữ kiện → kết luận → lý do/giới hạn; bài 1 nộp bảng, bài 2–3 nộp phép đối chiếu cổng, bài 4 nộp phiếu quyết định và bài 5 nộp đường lệnh đã sửa. Không cần chạy Unreal để trả lời các dữ kiện đã cho.

### Bài 1 — Tính ngân sách, không bịa số bước

Với h=1/120 s, N=8, xét D giả định lần lượt 0,025 s, 0,050 s và 0,090 s. Lập bảng NeedEstimate, áp lực ngân sách và một câu kết luận được phép nói. Một bạn đề nghị ghi cả ba vào cột ActualSubsteps; hãy phản biện.

### Bài 2 — Chọn lượt đủ điều kiện

Một lượt S120-C30-R1 đã Complete: KickCount=1, có 94 mẫu, đủ tail, DurationReal=3,04 s. ObservedTickHz=21,1; các khoảng không vượt 0,1 s. Header ghi S120 nhưng chỉ có ảnh cấu hình OFF từ revision trước. Hãy chỉ ra ít nhất hai cổng chưa đạt và đề nghị lượt tiếp theo, không sửa số đo.

### Bài 3 — Đọc thống kê và giới hạn lấy mẫu

Hai khoảng Pre hợp lệ dài 0,02 s và 0,06 s. Tính ObservedTickHz theo recipe. Tail có bốn mẫu Z đều 110,0 cm; bạn kết luận toàn bộ dao động nội bộ bằng 0. Tách phép tính đúng khỏi kết luận chưa đủ căn cứ và kiểm thêm một cổng của fixture.

### Bài 4 — Quyết định mà không ép S120 thắng

Ba lượt mỗi nhóm đều ELIGIBLE, cùng build/thiết bị/revision. OFF và S120 cùng đạt Q01–Q06; số liệu quality khác nhau ít hơn biến thiên giữa các lần lặp. Chưa có profiling hoặc ngân sách chi phí. Viết phiếu quyết định bốn trường: phạm vi dữ liệu, điều đã biết, điều chưa biết và một việc tiếp theo có kiểm soát. Nêu điều kiện nào mới cho phép đổi quyết định; không đề nghị tăng độ khó scene để buộc một cấu hình thất bại.

### Bài 5 — Tìm lỗi graph phụ thuộc FPS

Người dựng đặt AddImpulse trong Event Tick khi Stage=Running, rồi chia vector đầu vào cho DemandEstimate vì nghĩ engine cần “chia đều”. OFF lưu Demand=0 với bDemandAvailable=false. Chỉ ra ba lỗi khác nhau và vẽ lại đường phát lệnh bằng pseudocode ngắn.

<details>
<summary>Đáp án và lập luận cho bài thực hành</summary>

**Bài 1.** Nhu cầu danh nghĩa là 3, 6 và 11. Hai hàng đầu không vượt 8 trong mô hình; hàng cuối vượt. Có thể nói D=0,09 s tạo áp lực so với tích danh nghĩa 0,06667 s. Không thể nói solver đã chạy 11 bước vì N chỉ là giới hạn cấu hình, D là đầu vào giả định, chưa instrument đường xử lý thật. Cột phải mang tên Estimate; ActualSubsteps vẫn chưa đo.

**Bài 2.** Ngưỡng nhịp cho cap 30 là 24–37,5 Hz, nên 21,1 nằm ngoài kế hoạch. Bằng chứng settings không khớp revision và hồ sơ nên cũng chưa đủ. Complete chỉ chứng minh đã qua cửa sổ thu mẫu của graph. Giữ lượt hiện tại với lý do RATE_OUTSIDE_PLAN và SETTINGS_UNVERIFIED; kiểm settings thật, điều kiện giới hạn nhịp, foreground và tải nền, rồi chạy world mới có nhãn attempt khác. Không sửa 21,1 thành 30 hoặc thay ảnh cũ bằng lời khai.

**Bài 3.** Hai khoảng dùng tổng thời gian 0,08 s: 2/0,08=25 Hz. Trung bình 50 Hz và khoảng 16,67 Hz cho 33,33 Hz là cách tính sai cho chỉ số đã định nghĩa. Bốn mẫu Z giống nhau chỉ cho TailZRange quan sát bằng 0 tại bốn thời điểm. Chưa loại được chuyển động giữa mẫu, và TailSampleCount=4 còn thấp hơn cổng 8 nên chưa đủ điều kiện quality theo fixture.

**Bài 4.** Phạm vi là fixture đồng bộ, các nhịp chính, build/thiết bị/revision và các lượt đủ điều kiện đã nêu. Điều đã biết: cả hai đáp ứng chất lượng quan sát, chưa có lợi ích quality phân biệt được của S120 trong tập này. Điều chưa biết: chi phí xử lý phù hợp câu hỏi, cùng khả năng áp dụng cho cảnh hay thiết bị khác. Việc tiếp theo là đặt trước câu hỏi/ngân sách chi phí rồi đo cặp profiling cùng điều kiện, không dùng frame cap làm CPU cost. Chỉ thay quyết định khi có dữ liệu phù hợp phạm vi và tiêu chí mới được xác lập trước; giữ hồ sơ cũ thay vì sửa kết luận cho hợp cấu hình mong muốn. Có thể giữ baseline trong phạm vi đã thử; không khẳng định OFF luôn tốt hơn hoặc S120 vô ích ở mọi scene.

**Bài 5.** Lỗi thứ nhất là phát lệnh lặp làm điều kiện đầu phụ thuộc số Tick. Lỗi thứ hai là tự chia một lệnh one-shot theo số ước lượng không đại diện cách engine thực thi. Lỗi thứ ba là dùng Demand khi bDemandAvailable=false, còn có thể chia cho 0. Đường đúng: Space hợp lệ → PendingStart; Pre tiếp theo kiểm Ready/KickCount=0 → ghi mốc và StartPosition → KickCount=1 → AddImpulse một lần; các Pre sau chỉ cấp serial. Post chỉ đọc và tổng kết, không phát lại lệnh.

</details>

## 13. Câu hỏi tự kiểm tra

1. Tại sao 60 dòng Sample không đủ để kết luận solver chạy 60 bước?
2. Bài dùng Get Real Time Seconds để phát hiện gì, và vì sao nó không phải đồng hồ CPU vật lý?
3. h=1/120 s, N=8 có bao phủ danh nghĩa D=0,1 s không?
4. Vì sao phải giữ cờ bDemandAvailable thay vì chỉ lưu số Demand?
5. Thời gian frame bị cap gần 50 ms có chứng minh vật lý tốn 50 ms không?
6. Post Physics trong recipe giúp điều gì và chưa cung cấp điều gì?
7. Nếu vừa giảm h vừa đổi material rồi thấy tốt hơn, kết luận nhân quả nào bị mất?
8. Chưa chạy Unreal thì có thể đánh PASS những mục nào của tài liệu?

<details>
<summary>Gợi ý trả lời và lý do</summary>

1. Đó là số lần readout game-thread chụp mẫu; substeps thuộc nội bộ mô phỏng và chưa được instrument ở đây.
2. Nó đo hiệu thời gian thực để nhận ra khoảng trống/tuổi lượt, không đo lượng CPU đã thực thi hay số giây solver đã tích phân.
3. Không theo mô hình danh nghĩa: 0,1/(1/120)=12>8. Cần dữ kiện đường xử lý thật trước khi kết luận hành vi engine.
4. OFF không có estimate mang ý nghĩa trong bài; số 0 chỉ là giá trị lưu. Cờ false ngăn người đọc diễn giải nó thành 0 bước thật.
5. Không. Có thể có chờ giới hạn nhịp, render hoặc công việc khác; cần phép profiling phù hợp với câu hỏi.
6. Nó đặt việc đọc sau mô phỏng khung trên đường đồng bộ đã chọn; không tạo một callback cho từng substep hoặc xác nhận tính nguyên tử của mọi dữ kiện solver.
7. Không biết phần cải thiện do bước thời gian, tiếp xúc hay tương tác giữa hai thay đổi. Cần tách cặp cùng baseline.
8. Có thể báo đã rà tĩnh graph, phép tính giấy hoặc cấu trúc hồ sơ nếu đã làm thật. Tất cả hành vi runtime và benchmark vẫn NOT RUN; không chuyển chúng thành PASS vì recipe đã đủ dài.

</details>

## 14. Checklist nghiệm thu / rà soát

- [ ] H1, goals và ví dụ cùng nói về bước mô phỏng của hiện vật ảo chuyển động chậm.
- [ ] Đã ghi engine/build, revision và phạm vi đường đồng bộ, không suy mặc định từ website.
- [ ] Shape, scale, mass, material, khóa quay và mặt bàn đã được audit riêng.
- [ ] Nhãn OFF/S120 có bằng chứng settings tương ứng; bSettingsAudited không thay chứng cứ.
- [ ] Pre phát lệnh duy nhất; KickCount=1 và readout không điều khiển body.
- [ ] Post chụp snapshot cùng Seq; mảng hữu hạn và nhánh Reject giữ lý do.
- [ ] Các tên Delta, Age, Estimate, proxy và tick rate không giả làm instrument solver.
- [ ] Mỗi lượt có world mới; attempt bị loại không bị xóa khỏi hồ sơ.
- [ ] Đã kiểm tính đủ của nhịp, tail, cửa sổ và settings trước quality.
- [ ] Q01–Q06 và dung sai là yêu cầu bài, không tuyên bố đảm bảo của engine.
- [ ] Chưa đo chi phí thì giữ NOT MEASURED; không dùng frame cap làm CPU cost.
- [ ] Stage=Complete chỉ xác nhận thu xong; đủ mọi cổng ComparisonEligibility mới được so Q01–Q06.
- [ ] Hồ sơ bàn giao phân biệt audit nguồn, số liệu quan sát và quyết định; mọi Unknown có lý do hoặc hướng bổ sung.
- [ ] Bài tập và self-check có đáp án riêng; runtime chưa chạy giữ NOT RUN.
- [ ] Khi kết thúc đã khôi phục cap và settings thử nghiệm về giá trị trước thử có ghi nhận.

**Kết luận:** Một mô phỏng dùng được phải có cả hợp đồng thời gian và bằng chứng ứng dụng. Trên bàn trưng bày này, mục tiêu không phải đạt nhiều bước nhất mà là tìm cấu hình đủ cho chất lượng cần có, biết khi phép đo không còn hợp lệ và không tiêu hết ngân sách để sửa một lỗi thuộc lớp khác.

## 15. Tài liệu tham khảo

- [Physics Sub-Stepping — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-sub-stepping-in-unreal-engine?application_version=5.6): mô hình chia bước, chi phí và lưu ý callback. Không suy hỗ trợ Chaos toàn nền tảng từ các chú thích lịch sử.
- [UPhysicsSettings — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/PhysicsEngine/UPhysicsSettings?application_version=5.5): đối chiếu tên trường và đơn vị, phân biệt cấu hình đồng bộ/async.
- [Actor Ticking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): thứ tự tick groups và phụ thuộc cập nhật.
- [GetRealTimeSeconds — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetRealTimeSeconds?application_version=5.5): ý nghĩa đồng hồ thực dùng trong recorder.
- [Get Game Time in Seconds — Blueprint UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/GetGameTimeinSeconds?application_version=5.6): đồng hồ game chịu pause/slomo, tách khỏi đồng hồ thực.
- [AddImpulse — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/AddImpulse?application_version=5.5): lệnh một lần và cờ Vel Change.
- [GetPhysicsLinearVelocity — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetPhysicsLinearVelocity?application_version=5.5): đọc vận tốc body đúng target.
- [Stat Commands — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6): công cụ định hướng profiling, không thay phép đo solver chuyên biệt.
- [Console Variables Reference — nhánh hiện hành](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-console-variables-reference): t.MaxFPS là cap. Trang mở ở nhánh 5.9; kiểm biến và hành vi trên engine thật trước thử.

Các trang Editor 5.6 và API 5.5 được dùng để tra cứu, không chứng minh project của người học đang dùng hai phiên bản đó. Nếu API, tên node hoặc đường xử lý khác bản cài, ghi khác biệt và đối chiếu bản tương ứng trước khi kết luận.
