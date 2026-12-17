# Đánh giá bộ nhớ, nhiệt độ, pin và hiệu năng duy trì

> **Chương:** Thiết bị và nền tảng  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một trò chơi chạy 60 FPS ngay sau khi mở trên điện thoại, nhưng sau 15 phút chiến đấu còn khoảng 38 FPS. Trong khi đó, một mẫu máy khác giữ gần 60 FPS nhưng nóng lên nhanh và hao pin khiến người chơi phải giảm độ sáng màn hình. Nếu chỉ chụp Unity Profiler trong 20 giây đầu, nhóm phát triển có thể kết luận sai rằng cả hai thiết bị đều đáp ứng yêu cầu.

**Hiệu năng duy trì (sustained performance)** là khả năng duy trì trải nghiệm đủ ổn định trong một **phiên chơi dài**, khi bộ nhớ, công việc CPU/GPU, nhiệt, cơ chế điều tiết hiệu năng của hệ điều hành và mức năng lượng tương tác với nhau. Cần đo cùng lúc bốn câu hỏi:

1. **Bộ nhớ:** dung lượng nào đang được dùng, phần nào tăng dần, có vượt giới hạn thiết bị không?
2. **Nhiệt:** thiết bị có bị giới hạn tần số CPU/GPU hoặc giảm tốc để bảo vệ phần cứng không?
3. **Pin và năng lượng:** trải nghiệm có tiêu hao năng lượng quá mức trên thiết bị mục tiêu không?
4. **Hiệu năng theo thời gian:** frame time, p95/p99, số lần giật và phản hồi có xấu đi sau nhiều phút không?

Bài này xây một quy trình đo thực địa cho **Unity player trên Android, iOS hoặc desktop/laptop**, kèm một script C# thu dữ liệu frame time, Unity memory counters, pin và sự kiện low-memory theo từng cửa sổ 30 giây. Các chỉ số ngoài Unity như **nhiệt độ, tần số CPU/GPU, năng lượng thiết bị và RAM tiến trình theo OS** phải lấy từ công cụ nền tảng hoặc provider được thiết bị hỗ trợ. Không suy chúng từ một con số FPS duy nhất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **peak FPS** và **sustained FPS/frame time** trong một phiên dài.
2. Phân biệt **managed heap**, native allocations do Unity quản lý, graphics memory, reserved memory và RAM tiến trình theo hệ điều hành.
3. Nhận biết **memory pressure**, rò rỉ tham chiếu, peak lúc chuyển scene và giới hạn của callback `Application.lowMemory`.
4. Phân biệt nhiệt độ cảm nhận, **thermal status/headroom** do hệ điều hành cung cấp và **thermal throttling** đã được chứng minh bằng trace.
5. Giải thích vì sao `SystemInfo.batteryLevel` là mức pin thô, không phải cảm biến công suất theo watt.
6. Thiết kế bài chạy dài với cùng scene, camera path, chất lượng, refresh rate, device, nhiệt ban đầu và trạng thái sạc.
7. Đo p50/p95/p99 frame time theo từng cửa sổ, tỷ lệ frame vượt ngưỡng và so giai đoạn đầu/cuối.
8. Tạo script xuất CSV để đối chiếu với Unity Profiler, Memory Profiler và công cụ Android/iOS.
9. Tổ chức thử nghiệm A/B giữa preset chất lượng hoặc thay đổi mã với điều kiện đo lặp lại được.
10. Đánh giá trade-off **FPS — nhiệt — pin — RAM — chất lượng hình ảnh**, đồng thời biết khi nào chưa đủ bằng chứng để kết luận.

## 2. Đo đúng đại lượng: bốn thứ không thay thế nhau

| Chỉ số | Đơn vị | Nguồn dữ liệu | Không thể tự suy ra |
| --- | --- | --- | --- |
| **Frame time** | ms/frame | Unity Profiler, frame timestamps, platform tracing | Công suất watt hoặc nhiệt độ chip. |
| **Unity allocated/reserved memory** | byte/MB | Unity Profiler API/Memory module | Tổng RSS/PSS của tiến trình hoặc toàn bộ VRAM. |
| **OS process memory** | MB, tùy metric | Android Studio/Perfetto/meminfo, Xcode Instruments, OS tools | Phân bổ chi tiết theo từng texture của Unity nếu không có snapshot bổ sung. |
| **Thermal state/CPU/GPU clocks** | trạng thái/tần số, tùy API | OS/device/provider profiler | Độ C chính xác của toàn SoC từ một trạng thái thermal. |
| **Battery level** | % | `SystemInfo.batteryLevel` nếu hỗ trợ | Dòng điện, joule/watt, công suất của riêng game. |
| **Energy/power** | J, mWh, W (theo tool) | OS energy diagnostics, power profiler, thiết bị đo ngoài | Không tự suy đáng tin từ 1–2% pin thay đổi. |

Một trò chơi có thể **FPS ổn định nhưng hao pin cao** vì CPU/GPU luôn chạy hết tải và máy giữ tần số cao. Ngược lại, máy có thể duy trì mức FPS thấp hơn theo frame cap mà **mát và ổn định hơn** trong 20 phút. Đây không phải mâu thuẫn: chúng tối ưu cho **các mục tiêu trải nghiệm khác nhau**.

### 2.1. Frame budget

\[
\text{Ngân sách mỗi frame (ms)}=\frac{1000}{\text{FPS mục tiêu}}
\]

| Mục tiêu | Ngân sách |
| --- | ---: |
| 30 FPS | 33,33 ms |
| 45 FPS | 22,22 ms |
| 60 FPS | 16,67 ms |
| 90 FPS | 11,11 ms |
| 120 FPS | 8,33 ms |

**Frame p95 = 24 ms** nghĩa là khoảng 95% frame trong tập mẫu có thời gian **không vượt 24 ms** theo phương pháp tính percentile đã chọn. Nó không có nghĩa “FPS p95 = 1000 / 24” cho mọi tình huống; khi báo cáo cần nói rõ đang dùng **frame time p95** hay **FPS percentile**.

Một frame 40 ms trong game 60 FPS là một spike đáng chú ý dù **FPS trung bình 60** có thể vẫn gần đúng. Với trò chơi điều khiển thời gian thực, độ ổn định của đuôi phân phối (p95/p99) nhiều khi quan trọng hơn một con số FPS đẹp.

## 3. Hiệu năng duy trì khác bài benchmark ngắn ra sao?

### 3.1. Bốn giai đoạn cần theo dõi

```mermaid
flowchart LR
    A["Cold/Warm launch"] --> B["Warm-up asset và shader"]
    B --> C["Đầu phiên: 1–3 phút"]
    C --> D["Giữa phiên: 5–10 phút"]
    D --> E["Cuối phiên: 15–20 phút"]
    E --> F["Kiểm tra recovery/cooldown"]
```

Đây là **kịch bản thực hành 20 phút**, không phải chuẩn bắt buộc. Với game có phiên trận 45 phút, bài chạy dài phải đại diện được 45 phút. Nếu vấn đề xuất hiện sau 30 phút hoặc lúc thiết bị nóng sẵn từ ứng dụng khác, cần bổ sung kịch bản tương ứng.

- **Warm-up:** nạp scene, cache shader/texture, khởi tạo AI và UI; cần đo riêng nếu quan trọng với startup.
- **Đầu phiên:** đo khung hình điển hình trước khi thiết bị tích nhiều nhiệt.
- **Giữa/cuối phiên:** phát hiện throttling, tăng memory footprint, rác managed, fragmentation hoặc resource leak.
- **Recovery:** nghỉ vài phút rồi chạy lại giúp phân biệt phần ảnh hưởng bởi nhiệt với thay đổi dữ liệu game, nhưng không thay thế trace xác nhận thermal throttling.

### 3.2. Khác nhau giữa lag tức thời và suy giảm kéo dài

| Hiện tượng | Ứng viên nguyên nhân | Cần đo tiếp |
| --- | --- | --- |
| Một spike lúc spawn boss | Instantiate, shader first-use, asset load, GC | CPU Timeline, GPU frame, Loading, GC.Alloc. |
| Frame time tăng từ phút 10 dù scene/camera không đổi | Throttling, tải nền, memory pressure | Thermal status/clocks, CPU/GPU workload, OS trace. |
| RAM tăng sau mỗi lượt chuyển scene | Addressables handles, event subscriptions, static refs, texture pools | Memory Profiler snapshots trước/sau, số instance/handle. |
| Battery giảm nhanh dù FPS ổn | GPU/CPU hoạt động cao liên tục, màn hình/độ sáng, network/audio | Energy diagnostics, power draw và điều kiện màn hình/mạng. |
| FPS giữ đúng 30 nhưng máy vẫn nóng | Frame cap thấp không nhất thiết giảm toàn bộ work, có thể game đang full CPU/GPU hoặc task nền | CPU/GPU utilization, power, thermal state. |
| Chỉ một lần chạy có p95 xấu | Notification, download nền, thermal trạng thái khác, shader cache | Log môi trường và lặp lại ít nhất ba lượt. |

Không kết luận “chắc chắn throttling” chỉ vì FPS giảm theo thời gian. Để chứng minh, cần thấy **trạng thái nhiệt / tần số hoặc giới hạn hiệu năng từ OS/provider** thay đổi cùng lúc, và phải loại trừ thay đổi workload của game.

## 4. Chọn ma trận thiết bị và cấu hình đo

### 4.1. Tối thiểu ba nhóm thiết bị khi sản phẩm hỗ trợ rộng

| Nhóm | Vai trò |
| --- | --- |
| **Thiết bị cấu hình thấp được hỗ trợ** | Đánh giá giới hạn RAM, GPU, CPU và độ ổn định nóng máy. |
| **Thiết bị mục tiêu phổ biến** | Đánh giá trải nghiệm chính mà đội dự định giao. |
| **Thiết bị cao cấp/tần số cao** | Kiểm tra 90/120 Hz, tiêu hao năng lượng và khác biệt frame pacing. |

Không lấy kết quả trên một flagship mới để hứa sẽ chạy mượt trên toàn bộ Android. Với iOS, chọn mẫu máy/OS đại diện cho phiên bản thấp nhất còn hỗ trợ. Desktop cũng có tình huống iGPU/dGPU, laptop dùng pin và chế độ tiết kiệm điện khác nhau.

### 4.2. Metadata bắt buộc cho mỗi lượt

- Model và OS version; loại CPU/GPU nếu biết, RAM tổng và bộ nhớ còn trống khi bắt đầu;
- Unity Editor version, scripting backend (Mono/IL2CPP), Graphics API, URP/Built-in/HDRP;
- build `Development` hay release, bật/tắt Autoconnect Profiler/Deep Profiling;
- Scene/map, số NPC/VFX, camera path, object count, tình trạng streaming/download;
- màn hình Hz, `Application.targetFrameRate`, VSync, độ phân giải, render scale, Quality level;
- độ sáng màn hình cố định, âm lượng, mạng Wi-Fi/cellular, chế độ máy bay khi phù hợp kịch bản;
- trạng thái sạc, pin ban đầu, chế độ tiết kiệm pin, nhiệt ban đầu, ốp lưng/quạt/điều kiện phòng;
- thời điểm bắt đầu và kết thúc, warm-up, tổng phút đo, mã commit/build, kết quả pass/fail.

**Điều kiện ban đầu ảnh hưởng lớn:** nếu lượt A bắt đầu khi máy mát, còn lượt B bắt đầu ngay sau 20 phút tải nặng, B có thể bị thermal throttling từ phút đầu. Nên cho thiết bị trở về điều kiện nhiệt tương đối tương đồng, ghi lại trạng thái trước mỗi lượt và luân phiên thứ tự A/B khi có nhiều lần thử.

### 4.3. Hai kiểu workload để tránh kết luận méo

1. **Deterministic benchmark scene:** camera replay cố định, số enemy/particle ổn định, cùng tương tác lặp được. Phù hợp so performance và nhiệt.
2. **Gameplay thực tế:** người thử chơi theo kịch bản có checkpoint, combat, chuyển scene và UI. Phù hợp xem rò rỉ tham chiếu và tiêu thụ pin trong đời thực.

Một scene đứng yên 20 phút không đại diện cho game thường xuyên thay scene/spawn. Ngược lại, một lượt chơi tự do hoàn toàn khác nhau giữa A/B không chứng minh hiệu quả một thay đổi render cụ thể. Nên có **cả bài đo lặp lại được lẫn bài kiểm tra thực tế**.

## 5. Quy trình thu profile và số đo theo thời gian

### 5.1. Mục tiêu tham khảo của bài thực hành

Chọn thiết bị Android hoặc iOS đang hỗ trợ, một scene có nhân vật, môi trường, ánh sáng, UI và ít nhất một đợt VFX. Đặt mục tiêu **60 FPS** cho ví dụ; tùy game, sản phẩm có thể đặt 30 FPS.

Quy trình đề xuất:

1. Build **Development Build** cùng Quality, render scale và các feature đang dùng; tắt **Deep Profiling** khi đo baseline.
2. Chạy player trên **thiết bị thật** và xác nhận Unity Profiler đang attach đúng Player, không phải Editor.
3. Chạy warm-up **30–60 giây** để tách loading/first-use khỏi đoạn steady-state.
4. Thực hiện kịch bản trong **20 phút**, cùng camera path hoặc chu kỳ gameplay đã ghi; không tùy tiện pause/đổi ứng dụng.
5. Ghi **mỗi 30 giây**: frame p50, p95, p99, tỷ lệ frame vượt ngân sách, memory counters, battery level nếu có.
6. Ghi **thermal state/clocks** hoặc power từ công cụ OS/provider trong cùng khoảng, nếu thiết bị hỗ trợ.
7. Tại những mốc 2/10/18 phút, đánh dấu scene state và CPU/GPU profile ngắn để phân tích đường xử lý.
8. Kết thúc, lưu Unity Profiler capture, CSV, log và metadata, bảo đảm kết quả còn mở lại được.
9. Lặp ít nhất **ba lượt** cho baseline, và ba lượt cho phương án cải thiện theo điều kiện tương đương.
10. Xác minh cuối bằng **release build**: Development Build và profiler connection có overhead khác phiên bản phát hành.

**Lưu ý:** Unity Profiler/Memory Profiler tự tạo overhead. Không mở Deep Profile hoặc chụp snapshot nặng trong suốt bài chạy pin/thermal chính nếu nó làm thay đổi công việc của CPU/GPU. Dùng **các lượt chuyên biệt** để chụp snapshot và truy nguyên.

### 5.2. Chọn percentile và cách tổng hợp

Một cửa sổ 30 giây có \(N\) frame durations. Sắp tăng dần và lấy phần tử có hạng:

\[
k_p=\lceil pN\rceil-1
\]

trong đó \(p=0{,}50\), \(0{,}95\) hoặc \(0{,}99\), giới hạn chỉ số về \([0,N-1]\). Đây là cách **nearest-rank** dễ kiểm tra, không phải phương pháp nội suy duy nhất.

Nên giữ **p50/p95/p99 theo từng cửa sổ** và các sự kiện bất thường; không lấy trung bình các p95 cửa sổ rồi gọi đó là “p95 toàn phiên”. Muốn p95 toàn phiên chính xác, cần tổng hợp **mẫu frame gốc** hoặc phương pháp thống kê được định nghĩa rõ.

### 5.3. Phân biệt CPU/GPU và frame wall time

- **Thời gian giữa hai lần `Update`** phản ánh nhịp frame quan sát ở script, thường có cả chờ VSync/frame cap và tác động scheduler/OS.
- **CPU Usage Profiler:** xem Main Thread/Render Thread, Jobs, GC và các marker gameplay.
- **GPU Usage/platform GPU profiling:** xem GPU time khi API/counter được hỗ trợ.
- **OS tracer:** xem GPU/CPU frequency, thread scheduling, memory pressure và trạng thái thermal khi công cụ cung cấp.

Nếu `WaitForTargetFPS` lớn vì game bị cap 30 FPS, đó có thể là **chờ có chủ đích**. Nếu GPU time lên 28 ms ở mục tiêu 60 FPS, GPU có thể là bottleneck, nhưng vẫn cần phân biệt thermal/driver/frame pacing với thay đổi scene.

## 6. Bộ nhớ: Unity memory không phải toàn bộ RAM máy

### 6.1. Các lớp bộ nhớ cần phân biệt

```mermaid
flowchart TD
    A["Tiến trình game theo OS"] --> B["Managed heap / GC"]
    A --> C["Unity native allocators và engine objects"]
    A --> D["Driver / graphics resources / other native"]
    A --> E["Libraries, stacks, plugin, mappings"]
    C --> F["Textures, meshes, audio, buffers tùy quyền sở hữu"]
    B --> G["Managed strings, arrays, collections"]
```

| Đại lượng | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| **Managed heap used** | Bộ nhớ đang dùng của các object managed được GC quản lý. | Tưởng toàn bộ memory game chỉ là C# heap. |
| **Unity Total Allocated** | Dung lượng đang được Unity allocator thống kê theo API/Profiler. | Tưởng bằng RAM thật của process. |
| **Unity Total Reserved** | Dung lượng allocator đã dự trữ, gồm phần chưa dùng. | Cộng Reserved với Allocated thành tổng. |
| **Graphics/texture memory** | GPU resources, render targets, texture/mesh; cách thống kê phụ thuộc backend. | Cộng mọi counter Unity/GPU/OS mà không kiểm tra trùng lặp. |
| **RSS/PSS/footprint theo OS** | Dấu chân bộ nhớ tiến trình, theo cách OS tính pages/shared mappings. | So một counter Android PSS với iOS physical footprint như cùng metric. |

`Profiler.GetTotalAllocatedMemoryLong()` và `Profiler.GetTotalReservedMemoryLong()` hữu ích để theo dõi **xu hướng trong Unity**, nhưng không được gọi là **OS resident memory**. Dữ liệu trên player/profile/platform có thể thiếu hoặc khác mức chi tiết; nếu counter không khả dụng, ghi rõ **N/A** thay vì số 0 tự suy.

### 6.2. Rò rỉ, giữ cache và high-water mark

Ví dụ sau mỗi lần vào/ra scene, Unity allocated tăng từ 450 → 490 → 530 MB. Đây là **tín hiệu cần điều tra**, chưa đủ để khẳng định memory leak:

- Có thể là **pool/cache có chủ đích** giữ tài nguyên để lần sau tải nhanh;
- có thể là Addressables handle chưa release;
- có thể là static event/subscription giữ tham chiếu GameObject;
- có thể là NativeArray/RenderTexture chưa Dispose/Release;
- có thể là GC chưa thu gom hoặc allocator giữ reserved pages để tái sử dụng.

Để kết luận, tạo **chuỗi lặp cùng scene**, chụp Memory Profiler snapshot tại các mốc tương đương và kiểm tra **đối tượng nào còn reference**. Nếu tăng vài vòng rồi ổn định ở một plateau, hành vi khác với tăng liên tục không giới hạn qua 20 vòng.

### 6.3. Peak lúc chuyển scene quan trọng hơn memory ổn định

Trong quá trình chuyển scene, có thể cùng tồn tại:

- tài nguyên của scene cũ chưa được dọn;
- các asset và dependency của scene mới đang được tải;
- texture upload/buffer tạm;
- shader/material/AudioClip được prewarm;
- managed/native objects và pool dự trữ.

Do đó **peak memory** có thể cao hơn nhiều so với số đo khi đã vào scene ổn định. Trên điện thoại RAM thấp, app có thể bị hệ điều hành kết thúc ngay lúc chuyển scene dù gameplay bình thường chỉ dùng một lượng RAM vừa phải.

Nên đo các mốc **trước load → đang load → sau load → sau unload/cleanup**, đồng thời nhìn OS process footprint. Không chỉ chụp snapshot sau khi scene đã ổn.

### 6.4. Callback `Application.lowMemory`

Unity cung cấp `Application.lowMemory` để thông báo khi nền tảng/Unity phát tín hiệu áp lực bộ nhớ theo cơ chế hỗ trợ. Có thể dùng để **giảm cache tùy chọn, hoãn preload hoặc thu nhỏ pool** theo policy.

Nhưng:

- Không bảo đảm callback đến **trước mọi lần** app bị OS kill vì memory pressure.
- Không dùng callback làm thước đo “RAM còn bao nhiêu MB”.
- Tránh gọi đồng bộ các công việc rất nặng ngay trong callback khiến frame giật hơn.
- Cần thiết kế giải phóng asset đúng ownership (ví dụ Addressables Release khi không còn instance dùng), không xóa bừa tài nguyên gameplay đang tham chiếu.

**Một lần đo không có low-memory callback không chứng minh ứng dụng không gặp áp lực RAM.**

## 7. Nhiệt độ và throttling: cần bằng chứng từ nền tảng

### 7.1. Cơ chế khái niệm

Khi game giữ CPU/GPU hoạt động mạnh trong nhiều phút, nhiệt tích lũy. Hệ điều hành và phần cứng có thể hạ giới hạn công suất hoặc tần số, giảm tốc độ để bảo vệ thiết bị và người dùng.

```mermaid
flowchart LR
    A["Workload CPU/GPU liên tục"] --> B["Công suất và nhiệt tích lũy"]
    B --> C["Thermal policy của OS"]
    C --> D["Giảm frequency / power budget khi cần"]
    D --> E["CPU/GPU frame time có thể tăng"]
    E --> F["Giảm FPS, p95 xấu / frame pacing biến đổi"]
```

**Không phải cứ máy ấm là throttling.** Nhiệt độ vỏ máy cảm thấy bằng tay không đại diện trực tiếp cho cảm biến SoC. Trái lại, một thiết bị có thể chủ động điều tiết trước khi người chơi cảm nhận máy quá nóng.

### 7.2. Nguồn dữ liệu khả dụng

| Nền tảng | Cách kiểm tra | Giới hạn |
| --- | --- | --- |
| **Android** | Công cụ Android Studio/Perfetto, GPU/vendor profiler, `PowerManager` thermal status/headroom trên API/thiết bị hỗ trợ; Unity Adaptive Performance với provider phù hợp. | Không phải máy nào cũng công khai nhiệt độ chip, clocks hoặc cùng thang thermal. |
| **iOS** | Xcode Instruments/Energy diagnostics; `ProcessInfo.thermalState` qua native integration khi cần; Metal tools cho GPU. | Thermal state là phân loại, không phải con số °C SoC phổ quát. |
| **Windows/macOS/Linux** | OS performance counters, GPU driver/vendor utility, power/thermal monitoring phù hợp phần cứng. | Laptop dùng pin/adapter, iGPU/dGPU và firmware policy ảnh hưởng lớn. |

**Unity không có một API C# tiêu chuẩn dùng chung để đọc “CPU temperature chính xác” trên mọi Android/iOS.** `SystemInfo.batteryLevel` cũng không phải cảm biến nhiệt. Nếu cần feedback nhiệt trong game, cân nhắc **Adaptive Performance** và provider phù hợp với thiết bị/phiên bản, hoặc native plugin có hỗ trợ, quyền và kiểm thử nền tảng rõ ràng.

### 7.3. Dấu hiệu cần kiểm chứng

Một ví dụ đáng nghi:

- cùng camera/scene, số NPC và frame cap không đổi;
- GPU frame time tăng dần 15 → 21 → 28 ms;
- OS/provider đồng thời báo thermal state nghiêm trọng hơn hoặc GPU clocks bị giới hạn;
- nghỉ cho máy nguội và chạy lại trong cùng điều kiện thì hiệu năng đầu phiên phục hồi.

Đó là bằng chứng **gợi ý thermal throttling mạnh**, nhất là khi workload ổn định. Tuy nhiên vẫn phải kiểm tra driver changes, task nền, network, memory pressure và render resolution không đổi.

### 7.4. Giảm tải khi nhiệt tăng

Một chính sách chất lượng thích ứng có thể:

1. Giảm render scale một mức nhỏ;
2. giảm shadow distance/soft shadow hoặc số đèn có bóng;
3. hạn chế số particle transparent có diện tích màn hình lớn;
4. hạ target FPS từ 60 xuống 45/30 khi trải nghiệm cho phép;
5. trì hoãn non-critical background tasks hoặc preload;
6. theo dõi phản hồi trước khi hạ thêm.

**Đừng đổi tất cả tham số mỗi frame** theo thermal state gây dao động: thấp → mát → tăng quality → nóng → thấp. Dùng **hysteresis, thời gian giữ tối thiểu và mức khôi phục chậm hơn**. Khi giảm FPS phải kiểm tra input, animation và gameplay timers; không được làm cơ chế sát thương phụ thuộc số frame thay đổi.

## 8. Pin: mức pin khác công suất và năng lượng

### 8.1. `SystemInfo.batteryLevel` cung cấp gì?

Unity có:

```csharp
float level = SystemInfo.batteryLevel;   // Thường 0..1 hoặc -1 khi không biết.
BatteryStatus status = SystemInfo.batteryStatus;
```

- `level = 0.73f` thường có thể hiển thị **73%**, nếu nền tảng cung cấp số liệu.
- `level < 0` nghĩa là **không biết/không khả dụng**, không được hiển thị “-100% pin”.
- `batteryStatus` giúp nhận biết Charging/Discharging/Full/Unknown khi được báo.
- Giá trị phần trăm thường **được làm tròn, cập nhật không liên tục** và có mô hình ước lượng riêng của OS.

**Pin giảm 1% sau 3 phút không có nghĩa công suất của game bằng một giá trị watt xác định.** Pin có dung lượng, điện áp, trạng thái sức khỏe và load của màn hình/radio/hệ thống; không thể quy toàn bộ hao hụt cho game chỉ bằng hai lần đọc %.

### 8.2. Muốn so năng lượng thì đo như thế nào?

- Trên Android, dùng công cụ năng lượng/trace phù hợp (ví dụ Android Studio Power/Perfetto, công cụ nhà sản xuất hoặc đo ngoài khi có) và ghi rõ **nguồn/định nghĩa metric**.
- Trên iOS, dùng **Xcode Energy diagnostics/Instruments** theo khả năng của phiên bản hệ thống.
- Với nghiên cứu chính xác điện năng, có thể cần **power monitor ngoài**, kiểm soát sạc/battery bypass, màn hình và network.
- Khi chỉ có battery percentage, báo cáo nó như **chỉ báo thô trên phiên đủ dài**, tránh “Watt của game” hoặc kết luận từ biến thiên 0–1%.

**Không so A khi đang cắm sạc với B khi xả pin.** Charging có thể ảnh hưởng nhiệt, giới hạn hiệu năng và báo cáo battery. Trong phép đo năng lượng trên pin, cố định độ sáng, âm lượng, mạng, chế độ power saver và khoảng pin ban đầu; ghi rõ điều kiện thay vì cố loại bỏ mọi tác động OS.

### 8.3. Một game đạt FPS mục tiêu nhưng rất hao pin

FPS ổn định ở 60 có thể đến từ GPU hoạt động gần 100% và tỏa nhiệt liên tục. Có thể thử preset **Energy Saver**:

- target 45/30 FPS nếu thiết kế cho phép;
- giảm render scale/transparent effects/shadow cost;
- giảm polling/network tần suất không cần thiết;
- giới hạn hoạt động khi menu/background theo lifecycle;
- giữ UI/animation/gameplay time delta đúng.

Không đánh đổi an toàn trải nghiệm để “tiết kiệm pin” bằng cách hạ bất ngờ quality đến mức khó đọc enemy/hit telegraph hoặc gây input lag không chấp nhận được.

## 9. Thực hành: script thu CSV theo cửa sổ 30 giây

### 9.1. Mục đích và giới hạn

Tạo file `Assets/Scripts/SustainedPerformanceProbe.cs` rồi gắn vào một GameObject sống suốt phiên đo. Script:

- bỏ **30 giây warm-up** đầu;
- lấy khoảng cách thời gian giữa hai lần `Update()`;
- tạo cửa sổ **30 giây**, tính p50/p95/p99 và tỷ lệ frame quá ngưỡng mục tiêu;
- ghi số liệu **Unity Total Allocated/Reserved**, battery level/status và số lần `lowMemory`;
- lưu CSV vào `Application.persistentDataPath` khi hết phiên hoặc bị pause/mất focus;
- **không** giả định đang đọc nhiệt độ chip, GPU time hoặc RAM tiến trình.

Script dùng mảng cố định để không tạo List/array mới **mỗi frame**. Chức năng này là **instrumentation bổ trợ**, không thay thế Unity Profiler hay công cụ OS. Việc sort/cấp chuỗi khi kết thúc một cửa sổ và ghi CSV lúc kết thúc vẫn có overhead; nếu cần đo frame p99 chính xác tuyệt đối, dùng capture/profiler chuyên dụng.

### 9.2. `SustainedPerformanceProbe.cs`

```csharp
using System;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.Profiling;

public sealed class SustainedPerformanceProbe : MonoBehaviour
{
    [Header("Test protocol")]
    [SerializeField, Min(0f)]
    private float warmupSeconds = 30f;

    [SerializeField, Range(5f, 120f)]
    private float windowSeconds = 30f;

    [SerializeField, Min(1f)]
    private float totalMinutes = 20f;

    [SerializeField, Range(15, 120)]
    private int targetFps = 60;

    // 16.384 samples chứa hơn 30 giây ở 240 Hz.
    private const int Capacity = 16384;
    private readonly float[] frameMs = new float[Capacity];
    private readonly float[] sorted = new float[Capacity];

    private int count;
    private bool overflow;
    private int slowFrames;
    private int lowMemoryEvents;
    private int previousGen0Collections;

    private double runStart;
    private double lastUpdate;
    private double windowStart;

    private bool started;
    private bool finished;
    private string outputPath;
    private StringBuilder csv;

    private void OnEnable()
    {
        Application.lowMemory += OnLowMemory;
    }

    private void Start()
    {
        runStart = Time.realtimeSinceStartupAsDouble;
        lastUpdate = -1d;
        windowStart = runStart + warmupSeconds;
        previousGen0Collections = GC.CollectionCount(0);

        outputPath = Path.Combine(
            Application.persistentDataPath,
            "sustained_" +
            DateTime.UtcNow.ToString(
                "yyyyMMdd_HHmmss", CultureInfo.InvariantCulture)
            + ".csv"
        );

        csv = new StringBuilder(4096);
        csv.AppendLine(
            "elapsed_s,frames,avg_fps,p50_ms,p95_ms,p99_ms," +
            "max_ms,slow_frames_pct,unity_alloc_mb," +
            "unity_reserved_mb,battery_pct,battery_status," +
            "low_memory_events,gc0_delta,validity"
        );

        started = true;
        Debug.Log("Sustained log path: " + outputPath, this);
    }

    private void OnLowMemory()
    {
        // Chỉ đếm signal; cleanup nặng thuộc system riêng.
        lowMemoryEvents++;
    }

    private void Update()
    {
        if (!started || finished)
            return;

        double now = Time.realtimeSinceStartupAsDouble;

        if (now - runStart >= totalMinutes * 60d)
        {
            EndRun("completed");
            return;
        }

        // Warm-up không đưa vào phân phối frame ổn định.
        if (now - runStart < warmupSeconds)
        {
            lastUpdate = -1d;
            return;
        }

        if (lastUpdate < 0d)
        {
            lastUpdate = now;
            windowStart = now;
            return;
        }

        double dt = now - lastUpdate;
        lastUpdate = now;

        if (dt > 0d)
        {
            float milliseconds = (float)(dt * 1000d);

            if (count < Capacity)
                frameMs[count++] = milliseconds;
            else
                overflow = true;

            if (milliseconds > 1000f / targetFps)
                slowFrames++;
        }

        if (now - windowStart >= windowSeconds)
        {
            AppendWindow(now);
            ResetWindow(now);
        }
    }

    private void AppendWindow(double now)
    {
        if (count == 0)
            return;

        Array.Copy(frameMs, sorted, count);
        Array.Sort(sorted, 0, count);

        float p50 = AtPercentile(0.50f);
        float p95 = AtPercentile(0.95f);
        float p99 = AtPercentile(0.99f);
        float max = sorted[count - 1];

        double duration = now - windowStart;
        double avgFps = duration > 0d
            ? count / duration : 0d;

        float slowPercent = 100f * slowFrames / count;

        // Counters Unity: không phải OS RSS/VRAM tổng.
        double allocatedMb =
            Profiler.GetTotalAllocatedMemoryLong() /
            (1024d * 1024d);

        double reservedMb =
            Profiler.GetTotalReservedMemoryLong() /
            (1024d * 1024d);

        float level = SystemInfo.batteryLevel;
        double batteryPercent =
            level < 0f ? -1d : level * 100d;

        int currentGen0 = GC.CollectionCount(0);
        int gcDelta = currentGen0 - previousGen0Collections;
        previousGen0Collections = currentGen0;

        csv.AppendFormat(CultureInfo.InvariantCulture,
            "{0:F1},{1},{2:F2},{3:F2},{4:F2},{5:F2}," +
            "{6:F2},{7:F2},{8:F1},{9:F1},{10:F1}," +
            "{11},{12},{13},{14}\n",
            now - runStart,
            count,
            avgFps,
            p50, p95, p99, max, slowPercent,
            allocatedMb, reservedMb, batteryPercent,
            SystemInfo.batteryStatus,
            lowMemoryEvents,
            gcDelta,
            overflow ? "OVERFLOW" : "OK"
        );
    }

    private float AtPercentile(float fraction)
    {
        int rank = Mathf.Clamp(
            Mathf.CeilToInt(fraction * count) - 1,
            0, count - 1
        );

        return sorted[rank];
    }

    private void ResetWindow(double now)
    {
        count = 0;
        slowFrames = 0;
        overflow = false;
        windowStart = now;
    }

    private void EndRun(string reason)
    {
        if (!started || finished)
            return;

        finished = true;

        // Chỉ lưu các cửa sổ đã hoàn thành đầy đủ.
        // Một cửa sổ dở không so trực tiếp với cửa sổ 30 s.
        try
        {
            File.WriteAllText(
                outputPath, csv.ToString(), Encoding.UTF8
            );

            Debug.Log(
                "Sustained run " + reason +
                " -> " + outputPath,
                this
            );
        }
        catch (Exception exception)
        {
            Debug.LogError(
                "Không lưu được sustained CSV: " +
                exception.GetType().Name,
                this
            );
        }
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused)
            EndRun("interrupted_by_pause");
    }

    private void OnApplicationFocus(bool hasFocus)
    {
        if (!hasFocus)
            EndRun("interrupted_by_focus_loss");
    }

    private void OnApplicationQuit()
    {
        EndRun("quit");
    }

    private void OnDestroy()
    {
        EndRun("destroyed");
    }

    private void OnDisable()
    {
        Application.lowMemory -= OnLowMemory;
    }
}
```

### 9.3. Hướng dẫn dùng đúng

1. Tạo GameObject `PerformanceProbe` tại scene đầu hoặc root persistent. Chỉ có **một instance** trong phiên đo, tránh ghi hai bộ số liệu.
2. Đặt `Warmup Seconds = 30`, `Window Seconds = 30`, `Total Minutes = 20` và `Target FPS = 60`.
3. Bảo đảm `Application.targetFrameRate`/VSync, Quality và display refresh đúng metadata; **đặt Target FPS của probe bằng mục tiêu thật**, script không tự đặt FPS cap.
4. Chạy **player build trên thiết bị đích**, không suy từ Editor Play Mode. Tránh phát triển thêm code thay workload trong lúc đo.
5. Giữ ứng dụng foreground suốt phiên; nếu mất focus, script **kết thúc phiên với dữ liệu đã có**. Không coi phần còn lại là phiên hợp lệ.
6. Lấy file CSV theo đường dẫn được log từ `Application.persistentDataPath`. Cách truy xuất file sandbox khác giữa Android, iOS và desktop; dùng debugger/device file tools/chức năng export của app theo platform.
7. Đối chiếu CSV với bản ghi camera/scene và OS thermal/energy trace cùng thời gian.
8. Thu lại ít nhất ba lượt. Với lượt nào bắt đầu nóng sẵn hoặc có phone call, đánh dấu **invalid/interrupted**.

**Cảnh báo đo:** script dùng `Time.realtimeSinceStartupAsDouble` và hai lần `Update()` để lấy **wall-clock frame pacing**, không phải GPU timestamp. `Array.Sort` mỗi 30 giây và ghi log có overhead; spike quanh biên cửa sổ có thể do instrumentation. Để xác nhận một spike hiếm hoặc tổng năng lượng chính xác, dùng capture chuyên dụng ở một lượt khác.

### 9.4. Đọc CSV

Ví dụ **giả định** một dòng output:

```text
elapsed_s,frames,avg_fps,p50_ms,p95_ms,p99_ms,max_ms,slow_frames_pct,unity_alloc_mb,unity_reserved_mb,battery_pct,battery_status,low_memory_events,gc0_delta,validity
120.2,1800,60.00,16.67,17.90,25.10,42.30,12.3,620.0,740.0,82.0,Discharging,0,1,OK
```

Đây **không phải dữ liệu đo thật**. `unity_alloc_mb=620` không thể suy rằng điện thoại đang dùng chính xác 620 MB RAM vật lý cho game; OS footprint có thể khác. `battery_pct=82` là đọc mức pin thô tại cuối cửa sổ, không phải năng lượng tiêu thụ trong 30 giây.

Nếu `validity=OVERFLOW` do số sample vượt Capacity, **không dùng percentile dòng đó**. Nếu app bị gián đoạn, file sẽ chỉ có những cửa sổ hoàn chỉnh trước thời điểm ngắt; ghi lý do vào metadata. Không ghép hai đoạn trước/sau pause thành một phiên liên tục mà không nêu rõ.

## 10. Phân tích xu hướng memory, nhiệt và frame time

### 10.1. Bảng A/B minh họa, không phải phép đo thật

Giả định hai quality preset của cùng game chạy trên **cùng một điện thoại**, cùng camera path, màn hình 60 Hz, không sạc, độ sáng cố định. Mỗi số là **ví dụ để tập phân tích**:

| Chỉ số | Preset A (đầu phiên) | Preset A (phút 18) | Preset B (đầu phiên) | Preset B (phút 18) |
| --- | ---: | ---: | ---: | ---: |
| Frame p50 (ms) | 16,7 | 24,6 | 16,7 | 16,7 |
| Frame p95 (ms) | 19,0 | 31,4 | 18,1 | 20,2 |
| GPU time p50 (ms) | 14,5 | 22,8 | 11,6 | 14,0 |
| Unity allocated (MB) | 590 | 608 | 575 | 592 |
| Battery level (%) | 85 | 79 | 85 | 81 |
| Thermal status | Bình thường | Nặng hơn | Bình thường | Nhẹ hơn |

Giải thích đúng:

- A mất khả năng duy trì ngân sách 60 FPS: **p50 24,6 ms**, p95 31,4 ms cuối phiên.
- B giữ p50 khoảng 16,7 ms nhưng p95 20,2 ms còn spike; **không** hứa mọi frame đều đạt 60 FPS.
- GPU time của A tăng trong khi scene ổn định và thermal status xấu đi → có **bằng chứng nghi ngờ thermal throttling**, cần xem clocks/power/CPU và lặp lại.
- Unity allocated tăng 18 MB ở A và 17 MB ở B → chưa đủ kết luận rò rỉ bộ nhớ; phải lặp load/unload và chụp snapshots.
- B có mức pin báo cáo giảm ít hơn trong ví dụ, nhưng **chênh 2% pin** ở một lượt đo không chứng minh năng lượng giảm đúng 2% hoặc quy ra watt.

### 10.2. Khi hai số đo trái chiều

Ví dụ preset B cải thiện p95 cuối phiên nhưng peak memory tăng 200 MB vì preload nhiều texture. Với điện thoại RAM thấp, B có thể bị OS kill dù FPS tốt. Ngược lại, giảm resolution giúp GPU mát hơn nhưng khiến UI khó đọc.

Tiêu chí lựa chọn cần có **ngưỡng tối đa memory**, **ngưỡng khung hình**, **độ đúng gameplay/khả năng đọc hình**, và **mục tiêu năng lượng**. Không tối ưu một cột mà bỏ các cột còn lại.

### 10.3. Kiểm tra memory leak bằng vòng lặp

Với scene `Hub` ↔ `Battle`:

1. Bắt đầu ở Hub, chụp Memory Profiler snapshot A trong một **lượt chẩn đoán riêng**.
2. Load Battle, spawn/cast VFX, trở lại Hub và release resources theo ownership.
3. Lặp lại **5–10 chu kỳ** giống nhau.
4. Chụp snapshot tại Hub sau các vòng 1/5/10 và so **object counts, references, native/managed allocations**.
5. Kiểm tra Addressables handles, subscriptions, static lists, RenderTextures, NativeArrays, AudioClips và pools còn giữ.
6. Phân biệt memory **plateau hợp lý** với đường tăng đều qua mỗi vòng.
7. Kiểm tra OS process footprint, không chỉ Profiler allocated.

Chụp snapshot có thể **đóng băng player và tăng bộ nhớ tạm**, nên không đưa frame time từ thời điểm snapshot vào bài benchmark duy trì chính.

## 11. Thử nghiệm A/B và ra quyết định

### 11.1. Chỉ thay một biến mỗi lần

Một số biến thể hợp lý:

| Thử nghiệm | Thay đổi | Điều cần giữ nguyên |
| --- | --- | --- |
| **A → B1** | Shadow Distance 60 → 35 world units | Render scale, đèn, camera, scene, FPS cap. |
| **A → B2** | Render Scale 1,0 → 0,85 | Shadows, post, camera, scene, FPS cap. |
| **A → B3** | Chuyển VFX lặp sang object pool | Số VFX nhìn thấy, thời gian kích hoạt, camera. |
| **A → B4** | Hạ FPS cap 60 → 45 hoặc 30 | Gameplay loop, scene, quality, nhiệt khởi đầu. |

Không gộp B1+B2+B3 rồi nói “Shadow Distance giúp tiết kiệm pin 20%”; sự thay đổi không còn được cô lập.

**FPS cap là một biến quan trọng:** 60 → 30 FPS giảm số frame phải render/giây trong nhiều trường hợp và có thể giảm công suất, nhưng mức giảm không bảo đảm tuyến tính. Một số công việc background, network, physics và audio vẫn chạy; kiểm thử gameplay timers, camera, input và UI theo frame cap mới.

### 11.2. Thiết kế lặp và thứ tự phép thử

- Chạy **A1 → B1 → B2 → A2** hoặc thứ tự cân bằng để tránh A luôn chạy khi máy mát, B luôn khi máy đã nóng.
- Cho thiết bị đạt điều kiện ban đầu tương đương giữa các lượt; không hứa một thời gian cooldown cố định phù hợp mọi máy.
- Mỗi cấu hình tối thiểu vài lượt, cùng môi trường mạng/ánh sáng/độ sáng/sạc.
- Không mở profiler, overlay ghi hình, log spam hoặc download nền ở một cấu hình mà cấu hình khác không có.
- Báo cáo **mọi lượt**, số lượt bị loại và lý do; không chỉ chọn kết quả tốt nhất.
- Kiểm chứng release build sau khi chọn candidate, vì Development Build và công cụ đo có overhead.

### 11.3. Chỉ tiêu quyết định mẫu

Một tiêu chí nghiệm thu ví dụ cho game target 60 FPS, chạy 20 phút trên điện thoại phổ thông:

- p50 frame time trong các cửa sổ ổn định gần ngân sách 16,67 ms;
- p95 không vượt **ngưỡng chấp nhận riêng của sản phẩm** trong quá nhiều cửa sổ;
- không có crash/OS kill/low-memory spike do dự án gây ra;
- không có giảm quality đột ngột phá gameplay hoặc UI;
- nhiệt và mức năng lượng đáp ứng trải nghiệm mục tiêu qua các lượt được đo đúng công cụ;
- không tăng memory không kiểm soát sau vòng load/unload.

Không coi những ngưỡng này là chuẩn công nghiệp chung: game chiến thuật 30 FPS, game VR 90 FPS và game rhythm 120 FPS phải chọn tiêu chí khác nhau.

## 12. Nền tảng cụ thể: Android, iOS, desktop

### 12.1. Android

Quy trình:

1. Chọn Android Build Support/SDK/NDK tương thích, dùng **Development Build** và attach Unity Profiler vào đúng Android Player.
2. Kiểm tra thiết bị đã authorize USB debugging nếu dùng ADB; không đo bằng emulator để thay thiết bị thật.
3. Thu **CPU Usage/Memory/Rendering/GPU** khi phiên bản/graphics API hỗ trợ.
4. Dùng **Android Studio Profiler, Perfetto/System Trace** và các công cụ GPU/vendor tương ứng để xem tiến trình, thermal, clocks, energy khi khả dụng.
5. Kiểm tra battery level/charging, brightness/refresh, battery saver và tác động USB charging.
6. Thử app background/resume riêng, không gộp vào bài benchmark foreground ổn định.

**Giới hạn:** số liệu “PSS”, “RSS”, Java heap, native heap hoặc graphics allocation có định nghĩa riêng. Android không bảo đảm mọi device công khai nhiệt độ SoC hay điện năng trực tiếp; không tự dựng số °C từ một trạng thái thermal.

### 12.2. iOS

Quy trình:

1. Build/export từ Unity với iOS Build Support và Xcode, signing hợp lệ, chạy trên **iPhone/iPad thật**.
2. Dùng Unity Profiler (nếu kết nối hỗ trợ) cùng **Xcode Instruments** để xem time profiling, memory footprint/allocations và năng lượng.
3. Khi cần thermal state, dùng API iOS phù hợp như `ProcessInfo.thermalState` thông qua native bridge đã kiểm thử, không đọc giả lập một số °C của chip.
4. Dùng Metal GPU tools khi Unity GPU module không báo timing đầy đủ.
5. Kiểm tra screen brightness, Low Power Mode, network và app foreground; iOS có chính sách background/termination riêng.
6. So release/TestFlight-like cấu hình tương đương để xác nhận cảm giác người chơi ngoài Development Build.

**Giới hạn:** iOS Simulator không thay được nhiệt, GPU, pin và memory pressure của điện thoại thật. Mỗi phiên bản iOS/mẫu máy có cơ chế điều tiết khác nhau; không so thermal state raw giữa hai thiết bị như một thang đo Celsius chung.

### 12.3. Desktop và laptop

- Ghi rõ máy chạy qua **adapter hay pin**; power profile của OS có thể đổi CPU/GPU frequency.
- Với laptop có **iGPU/dGPU**, xác minh Unity player dùng GPU nào khi đo.
- Ghi màn hình/refresh, fullscreen/windowed, resolution và trình điều khiển đồ họa.
- Dùng Unity Profiler kết hợp OS Task Manager/Activity Monitor/performance counters và công cụ GPU hãng để kiểm tra memory, clocks và power nếu hỗ trợ.
- Desktop pin percentage cũng không phải power draw chính xác; nên có công cụ đo năng lượng phù hợp.
- Một desktop chạy mát nhờ quạt mạnh không bảo đảm điện thoại không throttle ở cùng scene.

## 13. Chiến lược giảm nhiệt/bộ nhớ mà không làm sai gameplay

### 13.1. Ưu tiên từ đúng bottleneck

```mermaid
flowchart TD
    A["p95 xấu dần theo phút"] --> B{"Workload scene có thay đổi?"}
    B -- "Có" --> C["Đo lại theo scene/state cố định"]
    B -- "Không" --> D["Kiểm tra OS thermal/clocks và RAM"]
    D --> E{"Thermal limit có bằng chứng?"}
    E -- "Có" --> F["Giảm sustained GPU/CPU power; test quality"]
    E -- "Chưa rõ" --> G["Profiler CPU/GPU/GC/Loading + OS trace"]
    G --> H{"Memory tiếp tục tăng?"}
    H -- "Có" --> I["Snapshot so reference và lifecycle"]
    H -- "Không" --> J["Xem task nền, network, frame cap"]
    F --> K["Đo lại 20 phút và release build"]
    I --> K
    J --> K
```

Tối ưu có tác động ở nhiều nguồn:

- **GPU-bound:** giảm pixel/overdraw, shadows, post processing và số draw effects theo thứ tự có bằng chứng.
- **CPU-bound:** bớt polling mọi frame, giảm callback nặng, tối ưu physics/contact, batching/Jobs khi phù hợp.
- **Memory pressure:** release Addressables đúng ownership, giảm duplicated textures, unload scene cũ, dùng pool có budget.
- **Energy/network:** tránh request/polling không cần và giải mã/tải asset khi ứng dụng đã background.

Không làm mất **telegraph của đòn đánh**, bóng cần cho platforming, âm thanh cảnh báo hoặc độ chính xác physics chỉ vì chỉ số nhiệt đẹp hơn.

### 13.2. Điều chỉnh quality thích ứng cần hysteresis

Ví dụ policy khái niệm:

```text
Thermal = nominal trong đủ 2 phút:
  giữ preset hiện tại; không tăng quality tức thì.

Thermal = serious liên tục theo nguồn OS/provider tin cậy:
  giảm một nấc render scale hoặc shadow quality.

Thermal cải thiện bền vững sau khoảng cooldown:
  có thể tăng từng nấc nếu frame p95 và battery policy cho phép.

Không nhận thermal API / status unknown:
  không bịa thermal; dùng frame time + preset của người chơi,
  và tránh đổi quality quá nhạy theo một frame.
```

Các khoảng thời gian trên chỉ là **gợi ý thiết kế**, cần test theo platform. Không dùng `SystemInfo.batteryLevel` để suy nhiệt độ hoặc ép giảm đồ họa do “pin giảm 1% trong 30 giây”; dữ liệu battery quá thô cho quyết định đó.

### 13.3. Lifecycle khi ứng dụng nền

- Khi `OnApplicationPause(true)`, giảm/dừng công việc không cần thiết theo khả năng platform; lưu trạng thái quan trọng.
- Quay lại foreground, xác minh session/network, tải lại asset cần thiết và **warm-up hợp lý** trước khi chấm performance.
- Với multiplayer, app background có thể bị server timeout; xử lý reconnect theo session/grace policy chứ không chỉ tiếp tục tính input từ frame cũ.
- Khi OS low-memory, dọn cache tùy chọn theo ownership; không giả định Unity chắc chắn sẽ gửi callback trước khi app bị kill.

## 14. Lỗi đo phổ biến và cách xử lý

| Triệu chứng hoặc kết luận | Vì sao có thể sai | Cách kiểm tra |
| --- | --- | --- |
| “60 FPS ở phút đầu nghĩa là game đạt chuẩn.” | Nhiệt và memory pressure tích lũy sau vài phút. | Chạy đủ thời lượng phiên, so p50/p95 theo cửa sổ. |
| “Unity Allocated = tổng RAM app.” | Chỉ là counter trong Unity allocator. | Đối chiếu OS footprint/PSS/RSS và Memory Profiler. |
| “Reserved - Allocated chắc chắn là memory leak.” | Allocator có thể giữ vùng dự trữ để tái sử dụng. | So snapshots, xu hướng và reference sau unload. |
| “Không có lowMemory event nên RAM an toàn.” | Event không bảo đảm trước mọi OS kill. | Theo dõi OS memory pressure/crash/kill và peak. |
| “FPS giảm sau 10 phút chắc chắn do nóng.” | Workload/AI/network/GC có thể tăng. | Giữ scene cố định, kiểm tra thermal/clocks cùng thời điểm. |
| “Mức pin giảm 1% → game tiêu thụ đúng X watt.” | Pin % thô, không có current/voltage/energy riêng game. | Energy diagnostics hoặc thiết bị đo điện. |
| “Cắm sạc giúp đo pin ổn định.” | Sạc làm sai phép đo xả và ảnh hưởng nhiệt. | Ghi charging và đo xả pin theo protocol. |
| “GPU time từ Editor PC đại diện mobile.” | Phần cứng/API/thermal khác. | Profile player trên thiết bị đích. |
| “Deep Profiling 20 phút là số đo sản phẩm.” | Instrumentation thay workload và tạo overhead. | Baseline không Deep, capture chuyên biệt ngắn. |
| “BatteryStatus Unknown nghĩa là pin 0%.” | API thiếu dữ liệu/thiết bị không có pin. | Báo N/A, không điền zero. |
| “Tăng quality lại ngay khi máy vừa mát.” | Policy sẽ dao động qua lại. | Hysteresis và cooldown đủ dài. |
| “p95 trung bình của 40 cửa sổ là p95 toàn phiên.” | Percentile không tuyến tính như mean. | Giữ raw samples hoặc báo rõ p95 per-window. |
| “Một lần đo B nhanh hơn 5% là đủ.” | Nhiễu thermal, background jobs, cache và random. | Nhiều lượt, cân bằng A/B, metadata đầy đủ. |
| “Chụp Memory Profiler ngay giữa benchmark không ảnh hưởng FPS.” | Snapshot có thể dừng game/tăng allocations. | Thu snapshot trong lượt chẩn đoán riêng. |
| “Giảm FPS cap từ 60 về 30 tự giảm pin 50%.” | Background tasks, render workload và OS policy không tuyến tính. | Đo lại energy/thermal và kiểm tra gameplay. |
| “CSV đã lưu tức kết quả hoàn chỉnh.” | Có thể bị pause hoặc overflow; không phải lúc nào đủ 20 phút. | Kiểm tra số cửa sổ, validity, thời lượng và lý do ngắt. |
| “Tắt Wi-Fi giúp đo công bằng mọi game.” | Game online cần network thật; thay workload/gameplay. | Giữ network cùng điều kiện đúng kịch bản. |

## 15. Bài tập tự luyện

### Bài 1 — Phân biệt số đo bộ nhớ

Profiler báo `TotalAllocated = 620 MB` và `TotalReserved = 760 MB`; Android báo PSS của tiến trình là **840 MB**. Có thể cộng 620 + 760 để kết luận app dùng 1.380 MB không? Vì sao PSS khác Unity allocated?

### Bài 2 — Frame budget và suy giảm theo thời gian

Game đặt mục tiêu **60 FPS**, cùng scene trên một máy có p95 frame time tại phút 2 là **18,5 ms**, phút 18 là **29,0 ms**. Tính mức vượt ngân sách 16,67 ms ở hai mốc. Nêu hai loại dữ liệu cần thu thêm trước khi gọi đó là thermal throttling.

### Bài 3 — Pin và power

Một người đọc `SystemInfo.batteryLevel` thấy 80% khi bắt đầu và 78% sau 5 phút, đang kết nối USB sạc. Họ khẳng định “game ăn 24% pin/giờ và có công suất X watt”. Có bao nhiêu vấn đề trong cách suy luận này? Đề xuất protocol đúng hơn.

### Bài 4 — Snapshot và tham chiếu còn sống

Sau mười lần Hub → Battle → Hub, Unity allocated tăng **480 → 670 MB**, số GameObject Enemy trong Hierarchy trở lại 0. Đã đủ chứng minh memory leak do Enemy chưa được Destroy chưa? Nêu ít nhất bốn nhóm tài nguyên/tham chiếu cần kiểm tra.

### Bài 5 — Quyết định A/B

Bản A chạy 60 FPS trong 3 phút đầu, cuối phút 20 có p95 **36 ms**. Bản B ổn định ở target 45 FPS với p95 **25 ms**, pin và nhiệt có xu hướng tốt hơn, nhưng B làm các cảnh báo đòn đánh quá mờ. Bạn có thể chọn B ngay không? Làm thế nào giữ ý nghĩa gameplay mà vẫn giảm tải?

### Gợi ý tự đối chiếu

**Bài 1:** Không. **Reserved** thường đã bao gồm phần **Allocated** trong cùng hệ allocator; các counters có thể chồng lấp. OS PSS có native libraries, driver mappings, plugin và cách tính shared pages khác Unity. Cần xem định nghĩa metric và snapshot/reference, không cộng mù quáng.

**Bài 2:** ngân sách là \(1000/60 \approx 16{,}67\) ms. Phút 2 vượt **1,83 ms**, phút 18 vượt **12,33 ms**. Cần log OS thermal status/CPU-GPU clocks nếu hỗ trợ và xác minh scene/workload/Quality/background tasks không đổi; sau đó đối chiếu CPU/GPU profile.

**Bài 3:** phần trăm pin thô, thời gian quá ngắn, việc đang sạc, độ chính xác của OS và không có voltage/current/energy riêng game đều gây sai lệch. Cần đo lâu hơn, cố định brightness/network, tránh lẫn sạc/xả, thu Energy diagnostics hoặc thiết bị đo ngoài; không tự quy ra watt.

**Bài 4:** Chưa. Enemy GameObject biến mất không chứng minh texture/prefab/Addressables handle đã giải phóng. Kiểm tra **Addressables references**, static events/lists, RenderTextures/NativeArrays, AudioClips/texture caches, native objects, Managed heap và OS footprint tại các snapshot tương ứng.

**Bài 5:** Chưa, vì gameplay readability là điều kiện bắt buộc. Giữ cảnh báo đòn đánh bằng emissive/contrast/UI shape/VFX chi phí thấp hơn; giảm shadow, overdraw hoặc render scale ở các phần ít ảnh hưởng. Đo lại 20 phút và kiểm tra Player có nhận diện telegraph đúng, không chỉ so FPS.

## 16. Checklist hoàn thành

- [ ] Đã xác định target device/OS/GPU class và mục tiêu FPS/ngân sách frame theo sản phẩm.
- [ ] Có kịch bản **20 phút hoặc bằng phiên thực tế**, với warm-up, checkpoint và workload có thể lặp.
- [ ] Đã phân biệt **peak**, p50/p95/p99 theo cửa sổ và frame spikes.
- [ ] Có metadata Unity version, render pipeline, scripting backend, resolution, quality, frame cap/VSync.
- [ ] Đã ghi tình trạng pin/sạc, độ sáng, mạng, power saver và trạng thái nhiệt ban đầu.
- [ ] Baseline đo trên **player thiết bị thật**, không chỉ Unity Editor hoặc simulator.
- [ ] Đã phân biệt Unity allocated/reserved, managed heap, memory snapshot và OS process footprint.
- [ ] Có phép thử lặp chuyển scene để phân biệt cache plateau với memory tăng không giới hạn.
- [ ] Không dùng mỗi `Application.lowMemory` như bằng chứng đủ về memory pressure.
- [ ] Có nguồn thermal/clocks tin cậy hoặc ghi rõ **không hỗ trợ**, không tự đoán °C.
- [ ] Không suy công suất watt từ `SystemInfo.batteryLevel` hoặc vài phần trăm pin thay đổi.
- [ ] Có dữ liệu frame time/CPU/GPU theo các mốc đầu, giữa và cuối phiên.
- [ ] CSV có thời lượng đầy đủ, cửa sổ hợp lệ, không pause/overflow hoặc được đánh dấu rõ.
- [ ] Các lượt A/B thay **một biến**, có điều kiện đầu tương đương và lặp nhiều lần.
- [ ] Memory Profiler snapshots được thu ở lượt chẩn đoán riêng, không vô tình bóp méo benchmark chính.
- [ ] Quality adaptation có hysteresis, không gây nhấp nháy preset khi thermal state dao động.
- [ ] Đã kiểm tra VFX cảnh báo, bóng quan trọng, âm thanh, input và physics vẫn đúng sau tối ưu.
- [ ] Có kết quả từ **release build** xác nhận cải thiện ngoài Development Build.
- [ ] Đã báo cáo giới hạn đo: metric nào là trực tiếp, chỉ báo thô hay **không khả dụng**.

**Kết luận:** đánh giá **bộ nhớ, nhiệt độ, pin và hiệu năng duy trì** yêu cầu quan sát game trong **một phiên đủ dài trên thiết bị đích**, không chỉ nhìn FPS ở vài frame đầu. Unity Profiler và script thống kê giúp phát hiện xu hướng frame/memory; công cụ nền tảng giúp kiểm chứng thermal state, RAM tiến trình và năng lượng. Khi giữ phép đo A/B công bằng, đọc đúng giới hạn của từng counter và bảo vệ khả năng chơi được ở preset tối ưu, GAME_UNITY mới có cơ sở chọn cấu hình vừa ổn định, vừa tiết kiệm tài nguyên mà không đánh đổi sai trải nghiệm.
