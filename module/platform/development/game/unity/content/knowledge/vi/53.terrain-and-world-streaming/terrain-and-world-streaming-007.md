# Đo khung hình chậm nhất và bộ nhớ khi đi qua nhiều vùng rồi trở lại điểm xuất phát

## 1. Bài toán: đi qua bốn vùng thì mượt, quay về điểm đầu lại giật

Một game Unity có bản đồ ngoài trời được chia thành nhiều vùng. Người chơi xuất phát ở trại **A**, đi qua rừng **B**, đèo núi **C**, hồ **D**, rồi quay về **A**. Mỗi vùng có Terrain, GameObject/Prefab, cây cối, vật liệu, bóng đổ, vật lý, âm thanh môi trường và nội dung được nạp theo khoảng cách. Game cần tải những gì sắp xuất hiện và dỡ những gì không còn cần thiết, không buộc toàn bộ bản đồ nằm trong RAM.

Trong một lượt thử, FPS trung bình là 57 nhưng người chơi thấy hai lần khựng rõ khi đến C và khi quay lại A. Dung lượng RAM lúc rời A là 540 MB, lúc quay về A là 710 MB. **Đó có phải rò rỉ bộ nhớ không?** Không thể trả lời chỉ từ hai số này: một phần chênh lệch có thể đến từ cache có chủ đích, allocator reserved, shader warm-up hoặc các Scene chưa dỡ. Tuy nhiên nó là **tín hiệu phải điều tra bằng quy trình lặp lại được**.

Bài thuộc chương **Địa hình và tải vùng chơi** của module `GAME_UNITY`: xây game bằng Scene, GameObject và Prefab; lập trình C#/MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên; và đo hiệu năng trên thiết bị đích. Trọng tâm của bài là **đo khung hình chậm nhất (worst frame) và tình trạng bộ nhớ trong cả hành trình khứ hồi nhiều vùng**, chứ không chỉ kiểm FPS trung bình tại một điểm đứng yên.

### Sau bài này, bạn sẽ có thể

1. Thiết kế tuyến đo **A → B → C → D → A** với camera, vận tốc, seed, chất lượng hình ảnh và thiết bị được khóa.
2. Phân biệt **max frame time, P50/P95/P99, tỷ lệ vượt ngân sách, CPU/GPU frame time** và thời gian tải Scene.
3. Ghi **khung hình chậm nhất kèm mốc vùng, giai đoạn, timestamp**, không chỉ một con số vô danh.
4. So **bộ nhớ tại cùng điểm A trước và sau một vòng đi**, sau khi hoàn tất dỡ vùng và giữ một quãng ổn định.
5. Tách **Unity allocated/reserved, managed heap, graphics memory, OS process footprint** và dung lượng AssetBundle/cache trên đĩa.
6. Dùng Unity Profiler, Memory Profiler, Frame Debugger và các công cụ trên thiết bị để tìm nguyên nhân gây hitch.
7. Tích hợp ghi marker vào một hệ **Scene additive** hoặc **Addressables** streaming có quản lý vòng đời đúng.
8. Đặt release gate cho cả worst-frame spikes, P95, peak memory và memory return drift qua nhiều vòng.
9. Phân tích bài tập có số liệu giả định, đưa ra quyết định chặn hay cho phép phát hành bằng bằng chứng rõ.

**Lưu ý:** tên menu/Profiler marker và khả năng lấy CPU/GPU frame timing có thể khác theo Unity version, Render Pipeline (Built-in/URP/HDRP), backend và thiết bị. Các ví dụ C# là mã minh họa để điều chỉnh theo project, **chưa được biên dịch hoặc chạy thử trên Player cụ thể** trong bước soạn bài.

## 2. Khung hình chậm nhất là gì? Vì sao FPS trung bình che giấu lỗi?

Nếu một frame mất `t` mili giây, FPS tức thời gần đúng là `1000/t`. Với mục tiêu 60 FPS, ngân sách bình quân là khoảng **16,67 ms/frame**; với 30 FPS là **33,33 ms/frame**. Nhưng **một frame 180 ms** gây cảm giác khựng rõ ngay cả khi phần lớn 10.000 frame khác chỉ mất 15 ms.

| Thước đo | Trả lời câu hỏi | Điều chưa nói |
| --- | --- | --- |
| **Mean frame time** | Chi phí trung bình của cửa sổ đo | Che một số frame cực chậm nếu mẫu dài. |
| **Average FPS** | Số khung/trung bình thời gian | Không thể hiện đầy đủ frame pacing/hitch. |
| **Max frame time / worst frame** | Frame tệ nhất trong tập mẫu là bao nhiêu ms? | Rất nhạy với ngoại lệ, pause, OS scheduling hoặc khác biệt cửa sổ. |
| **P95 / P99 frame interval** | Phần đuôi phân phối frame có thường xuyên chậm không? | Có thể bỏ qua một hitch hiếm nhưng nặng. |
| **% frame over budget** | Tỷ lệ frame vượt ngưỡng 16,67 hoặc 33,33 ms | Phụ thuộc target FPS, VSync/refresh và quy ước lấy mẫu. |
| **Count hitches >50/100 ms** | Có bao nhiêu lần giật rõ trong hành trình? | Cần ghi tần suất, vị trí và sự kiện kèm theo. |
| **Load scene duration** | Nạp vùng mất bao lâu từ request đến ready/activated? | 3 giây tải bất đồng bộ không đồng nghĩa 3 giây khung hình bị chặn. |

### Ví dụ vì sao trung bình không đủ

```text
9.999 frame x 16 ms + 1 frame x 250 ms
N = 10.000 frames

Mean frame time = (9.999 × 16 + 250) / 10.000
                = 16,0234 ms

Worst frame = 250 ms
P99 có thể vẫn gần 16 ms
```

Một phép đo chỉ báo mean hoặc P99 có thể không bắt **một hitch 250 ms**, nhưng người chơi sẽ cảm nhận rõ. Vì vậy với **streaming khứ hồi**, báo cáo phải bao gồm **max frame và danh sách các frame vượt ngưỡng lớn**, ngoài percentile và loading duration.

### Percentile và max có quan hệ gì?

Với dãy frame time đã sắp tăng dần, **P95** là mức mà khoảng 95% mẫu không vượt quá theo phương pháp tính đã chọn; **max** chính là mẫu lớn nhất. Dạng nearest-rank dùng cho bài tập:

```text
P95 = sorted[ceil(0,95 × N) − 1]
P99 = sorted[ceil(0,99 × N) − 1]
Max = sorted[N − 1]
```

Tại cửa sổ nhỏ, phương pháp nội suy percentile khác nhau có thể cho kết quả khác. Trong CI, **khóa thuật toán** và lưu raw samples/bins nếu cần tái tính. Không gọi max là P100 nếu công cụ dùng định nghĩa percentile khác mà không nói rõ.

## 3. Phân biệt hitch do tải vùng với frame dài vì sự kiện bên ngoài

Một frame dài có thể bắt nguồn từ:

| Nhóm nguyên nhân | Ví dụ trong Terrain/streaming | Chỉ dấu cần thu |
| --- | --- | --- |
| **Main thread stall** | Đồng bộ instantiate nhiều prefab, deserialization, scene activation, `Resources.UnloadUnusedAssets` tại thời điểm xấu | Unity Profiler Timeline, `PlayerLoop`, call stacks khi có. |
| **GC/managed allocation** | Tạo danh sách spawn, LINQ trong Update, nhiều events/temporary strings khi chuyển vùng | GC Alloc, GC collections, managed heap trend. |
| **Physics setup** | Enable hàng trăm colliders, terrain collider, broadphase rebuild, physics overlap | Physics Profiler/timing, collider count, activation phase. |
| **GPU/graphics** | Upload textures/meshes, tạo buffers, shader/pipeline state warm-up, bóng đổ/LOD | GPU Profiler/graphics tools, render thread/present markers. |
| **Asset I/O/decompression** | Load AssetBundle, texture streaming, disk read/decompress chunk | Async operation timeline, I/O, AssetBundle diagnostics, CDN nếu remote. |
| **Scene lifecycle** | `Awake`/`OnEnable`/`Start` trên nhiều MonoBehaviour khi Scene active | User markers quanh bootstrap scripts; count object created. |
| **OS/device** | Background task, app pause/resume, thermal state, memory pressure | Device logs, OS metrics và nhãn invalid window. |
| **Logging/Profiler overhead** | `Debug.Log` liên tục hoặc Deep Profiling trong vòng đo | So Development profiling với Release-like. |

**Không quy ngay cho nhiệt khi P95 phút 20 tăng.** Phải có nhiệt do thiết bị báo hoặc các chỉ dấu bổ sung, và phải loại trừ thay đổi số NPC, particle, texture residency, asset caching, memory growth và cảnh khác nhau.

**Không quy cho `LoadSceneAsync` chỉ vì frame chậm trùng lúc đang tải:** bản thân thao tác load bất đồng bộ có các công đoạn main-thread activation, asset integration và GPU upload. Cần xem **đúng frame/chunk event** cùng Timeline thay vì đo tổng thời gian tải rồi gán nguyên nhân.

## 4. Mô hình vùng: Player, vùng cài sẵn, vùng tải theo nhu cầu

Giả sử Scene điều phối tồn tại trong suốt chuyến đi:

```text
WorldBootstrap (luôn load)
  Player + CameraRig
  GameState / Quest / Save
  TerrainStreamController
  StreamingLoadingOverlay
  RouteTraversalProbe

Zone_A_Camp (Terrain + nhà + NPC + audio)
Zone_B_Forest (Terrain + cây + colliders + ambient)
Zone_C_Mountain (Terrain + mesh + particle + LOD)
Zone_D_Lake (Terrain + water material + reflection + audio)
```

```mermaid
flowchart LR
    A1[A: xuất phát] --> B[B: rừng]
    B --> C[C: núi]
    C --> D[D: hồ]
    D --> A2[A: quay lại]
    A1 -. preload .-> B
    B -. release khi đủ xa .-> A1
    C -. prefetch .-> D
    D -. unload nếu không cần .-> C
```

**Hai cách tổ chức thông dụng**:

1. **Scene additive qua `SceneManager.LoadSceneAsync`**: Scene có trong Build Profile/Build Settings, nạp không thay Scene bootstrap; unload khi không cần. Phù hợp với content cài sẵn và thực hành giải thích sự kiện tải/dỡ.
2. **Addressables Scene/AssetBundles**: key/AssetReference ánh xạ tới bundles local hoặc remote, tải theo catalog/cache rồi mở Scene; giữ `AsyncOperationHandle<SceneInstance>` và unload bằng API Addressables. Phù hợp với nội dung chia gói và cập nhật nội dung; thêm chi phí catalog/dependency/cache.

**Không trộn quyền sở hữu của hai kiểu**: Scene load qua Addressables cần unload qua Addressables handle đúng cách, không mặc định `SceneManager.UnloadSceneAsync` sẽ cập nhật reference counts của AssetBundles. Cả hai đều cần đo Player đúng nền tảng.

## 5. Chuẩn hóa tuyến thử để số đo có thể so sánh

Một benchmark có ý nghĩa khi mọi lượt chạy đi **cùng đường và cùng tải gameplay**. Đề xuất:

| Thuộc tính | Giá trị minh họa | Vì sao phải khóa? |
| --- | --- | --- |
| **Route ID** | `ROUTE-A-B-C-D-A` | Không trộn kết quả các đường khác nhau. |
| **Start state** | Player ở cổng trại A, quest/NPC reset | Tránh tăng số enemy/items sau một lượt. |
| **Travel path** | Các waypoint A0, B1, C2, D3, A4 | Không đi tắt hoặc đổi góc camera. |
| **Movement speed** | 6 m/s, theo một script replay có cùng delta policy | Tốc độ khác làm thay thời điểm tải và CPU load. |
| **Camera** | Camera follow cố định; cùng FOV, clipping, zoom | Culling/LOD/overdraw khác nếu camera khác. |
| **Seed** | Spawn/ambient scripts cùng seed khi có thể | Random NPC/VFX có thể làm lệch workload. |
| **Quality** | URP render scale 1,0; shadow/texture/LOD fixed | Không giả “tối ưu tốt” bằng cách giảm chất lượng. |
| **Frame policy** | 30 FPS hoặc 60 FPS, VSync/refresh ghi rõ | Budget và frame pacing phụ thuộc cap. |
| **Device** | Mã máy, OS, CPU/GPU/driver khi có | Khác thiết bị không so trực tiếp. |
| **Build** | Player release-like, backend, Build ID/hash | Editor Play Mode và Development Player có overhead khác. |
| **Streaming** | Chunk size, prefetch radius, unload hysteresis, max concurrent loads | Chính sách preload làm thay peak RAM và hitch. |
| **Network/cache** | Local/offline hoặc remote cache-cold/warm được định nghĩa | Thời gian CDN và AssetBundle cache ảnh hưởng kết quả. |

### Kịch bản chuẩn có bốn đoạn

1. **Ổn định ở A:** load Player/bootstrap và vùng A, chờ đúng điều kiện settle; ghi mốc `A_start`.
2. **Đi A→B→C→D:** đi qua cùng các waypoint. Mỗi khi vùng được yêu cầu tải, sẵn sàng, active hoặc unload, ghi marker; không dừng đồng hồ chỉ vì đang loading trừ khi protocol yêu cầu một pha riêng.
3. **Đi D→A:** có thể quay theo tuyến D→C→B→A hoặc theo đường tắt D→A; **phải chốt một route cụ thể**. Trong bài, chọn **D→C→B→A**, tức *tuyến khứ hồi A→B→C→D→C→B→A*. Nếu muốn bài đơn giản kiểu A→B→C→D→A trực tiếp, đó là route khác và không so cùng baseline.
4. **Ổn định lại ở A:** đã unload các vùng ngoài tập cần giữ, chờ quãng settle tương tự lúc bắt đầu, ghi mốc `A_return`. Lặp thêm vòng thứ hai để tìm retention tăng dần.

**Quy ước trong bài:** để tránh nhầm lẫn giữa sơ đồ khái niệm và đường di chuyển, từ đây mọi số liệu mẫu áp dụng **`A→B→C→D→C→B→A`**, nhưng có thể rút gọn nhãn là **A–B–C–D–A** khi ghi hành trình tổng quát. Nếu dùng đường khép kín khác thực sự đi D→A, phải xây baseline riêng.

## 6. Định nghĩa thời điểm bắt đầu, kết thúc và vùng đo

```text
t0       : bootstrap/Zone_A ready và settle xong
t1       : bắt đầu di chuyển từ A
t2       : yêu cầu preload B
t3       : B active
t4       : A được yêu cầu unload theo streaming policy
t5       : C active
t6       : D active
t7       : quay đầu tại D, đi C/B về A
t8       : A active trở lại
t9       : các vùng ngoài retention đã unload, settle 5 giây
          -> chốt A_return memory
```

**Các timestamp trong thực tế phải được thu từ sự kiện, không tự ước lượng theo vị trí**. Khi load Scene, thao tác `AsyncOperation.isDone` đánh dấu completion theo API, nhưng **first interactive frame** và GPU resource residency có thể đến sau. Để đo đúng trải nghiệm, tạo mốc riêng cho “load requested”, “scene activated”, “gameplay ready” và “first frame after ready”.

### Những cửa sổ cần báo cáo riêng

| Cửa sổ | Bắt đầu/kết thúc | Các chỉ số |
| --- | --- | --- |
| **Cold startup** | Process launch đến A interactive | Startup delay, memory peak, hitches trong khởi tạo. |
| **Outbound** | A_start → D first arrival | Max frame, P95/P99, load/activate spikes, peak memory. |
| **Return** | D turn → A_return | Max frame, P95/P99, unload/reload spikes, peak memory. |
| **Settlement at A** | A_return active → sau unload + wait được xác minh | Memory allocated/reserved/OS footprint sau quãng ổn định. |
| **Second loop** | A_return → D → A lần hai | Kiểm memory drift/cached assets/thiếu Release. |

Không so max outbound trong một lượt với max toàn tuyến trong lượt khác. Một sample được gắn **segment, loaded zone set và phase** mới có ý nghĩa khi điều tra.

## 7. Khung hình chậm nhất phải được gắn nhãn sự kiện

Chỉ lưu `worstFrameMs=184.3` không giúp biết frame đó xảy ra ở đâu. Mẫu report có thể có:

```text
build: R17-android-release
device: Device-B
route: A-B-C-D-C-B-A
phase: RETURN
zone: B
frameIndex: 13942
elapsedSeconds: 289.4
frameIntervalMs: 184.3
streamOperation: UnloadScene Zone_C  (log marker gần nhất)
activeSceneCount: 3
UnityAllocatedMiB: sampled metric, not necessarily this exact frame
OSProcessPeakMiB: from device tool, separate source
```

**Cảnh báo mốc thời gian:** `Time.unscaledDeltaTime` trong `Update` đại diện khoảng thời gian tính cho frame hiện tại/đã trôi giữa cập nhật theo Unity, trong khi marker `ZoneChanged` có thể được phát giữa các callbacks. Khi gắn một frame chậm với load/unload, đừng tự kết luận **marker gần nhất chính là nguyên nhân**; kiểm Timeline/trace tương ứng.

### Khi nào coi một worst frame là không hợp lệ?

- Benchmark bị **pause, màn hình khóa, app background, alt-tab** ngoài protocol: lưu sự kiện đó và đánh dấu run invalid, không xóa frame rồi giữ phần còn lại là PASS.
- Player đang bật **Deep Profiling** hoặc không cùng build variant với baseline: kết quả diagnostic, không so KPI Release-like.
- Đi sai route hoặc camera đổi/ứng dụng tải content chưa chuẩn bị theo protocol: rerun/ghi caveat.
- Nếu worst frame là loading spike **do chính gameplay của route**, **phải giữ nó** — không loại chỉ vì “outlier”.
- Nếu OS gây một spike không thể tái hiện, có thể chạy lại và thu dấu OS; vẫn giữ raw evidence và nêu quy tắc loại mẫu đã thống nhất trước, không xóa theo ý muốn để đạt gate.

## 8. Bộ nhớ: có nhiều “đồng hồ” khác nhau

Một game tải Terrain/Texture/Collider tạo nhiều dạng bộ nhớ:

| Metric | Nguồn thường dùng | Nên diễn giải thế nào |
| --- | --- | --- |
| **Unity Total Allocated** | `Profiler.GetTotalAllocatedMemoryLong()` | Bộ nhớ Unity allocator đang cấp theo phạm vi API, **không** bằng OS process RSS. |
| **Unity Total Reserved** | `Profiler.GetTotalReservedMemoryLong()` | Bộ nhớ Unity giữ/reserve, có thể không giảm ngay khi dỡ Scene. |
| **Managed heap/GC** | Unity Profiler Memory, GC stats, Memory Profiler | Có thể giữ heap capacity ngay cả khi object đã giải phóng; cần xem retained refs. |
| **Native asset memory** | Unity Memory Profiler snapshots | Texture, Mesh, TerrainData, AudioClip, RenderTexture, NativeObject, allocations tùy profiler. |
| **GPU graphics memory** | Graphics/OS profiling nếu hỗ trợ | VRAM/unified memory và GPU allocator không luôn hiện trong cùng một số Unity. |
| **OS process footprint/PSS/RSS/working set** | Android/iOS/PC OS tools | Metric và unit khác nhau theo OS; dùng một định nghĩa nhất quán trong cùng gate. |
| **AssetBundle/Addressables cache disk** | Cache/OS storage/network stats | Dung lượng trên đĩa **không phải RAM**; cache giữ file chưa chắc asset còn resident. |

**Không lấy `GetTotalReservedMemoryLong()` làm “peak RAM tiến trình”**, và không coi reserve chưa trả lại OS là memory leak. Ngược lại, nếu `Unity Allocated`/OS footprint và số live assets **tăng đều qua mỗi vòng** khi world trở về cùng trạng thái, đó là dấu hiệu đáng điều tra.

### Hai so sánh bộ nhớ đều cần

1. **Peak trong hành trình:** có thể xảy ra ở giao biên giữa B và C khi cả hai vùng cùng active, nhiều textures/physics objects chưa dỡ.
2. **Memory return tại A:** tại cùng điểm, cùng Scene-set, cùng điều kiện settle và cùng loại cache, so `A_start` vs `A_return`; kiểm tiếp vòng 2/3 để phân biệt cache warm-up hữu hạn với retention không giới hạn.

Một game có memory peak thấp nhưng cứ mỗi vòng quay lại A lại giữ thêm 20 MB asset bị orphan vẫn có vấn đề. Một game có A_return > A_start một lần vì cache phục vụ lượt sau có thể hợp lệ nếu **độ tăng chững lại, nằm trong budget và ownership được giải thích**.

## 9. Định nghĩa “đã dỡ vùng và ổn định” trước khi so RAM

“Đã rời C” **không** đồng nghĩa bộ nhớ của C đã được giải phóng:

- `SceneManager.UnloadSceneAsync` là operation bất đồng bộ; phải chờ kết thúc.
- GameObject bị Destroy có thể còn được tham chiếu ở list tĩnh, singleton, event subscriber hoặc closure.
- Addressables có thể vẫn giữ AssetBundle dependencies vì **AsyncOperationHandle chưa Release**.
- Audio/particle/Animator/terrain textures có lifetime riêng; shaders/graphics drivers có cache.
- `Resources.UnloadUnusedAssets` có thể giải phóng unused assets nhưng tốn thời gian, không nên gọi bừa mỗi khi qua ranh giới.
- `GC.Collect` không sửa được reference còn sống và có thể tạo hitch; không dùng để “làm đẹp” chỉ số release.
- Pool có chủ đích có thể giữ prefab/texture hoặc chunks nhàn rỗi để lần quay lại nhanh; phải tính vào retention budget.

### Quy tắc settle của bài

```text
Điểm A_start và A_return chỉ được so khi:
  - cùng bootstrap + Zone_A và cùng bộ vùng neighbor được giữ;
  - không còn load/unload operation cần thiết đang pending;
  - cùng số NPC/collider/particles theo test script;
  - đã chờ thêm 5 giây hoạt động bình thường tại A;
  - đã ghi cache/profile/quality/OS trạng thái;
  - không ép GC/UnloadUnusedAssets riêng ở candidate
    nếu baseline không làm tương tự.
```

**5 giây chỉ là quy ước test**, không bảo đảm Unity/OS đã trả mọi reserved memory. Nếu model của game dùng asset unloading theo chu kỳ dài hơn, điều chỉnh protocol **trước khi so sánh mốc**; không chọn thời gian chờ sau khi đã xem số để biến FAIL thành PASS.

## 10. Chính sách tải vùng làm thay đổi cả hitch và peak memory

Một controller thường có ba ngưỡng:

| Ngưỡng | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| **Prefetch distance** | Bắt đầu nạp B khi người chơi còn cách biên 120 m | Ít nguy cơ load chặn ngay khi tới B, nhưng có thể giữ nhiều vùng trong RAM. |
| **Activation threshold** | B có thể active khi cách biên 30 m | Gameplay ready đúng thời điểm; activation có thể gây spike. |
| **Unload distance/hysteresis** | Chỉ unload A khi đã cách A 180 m | Tránh load/unload liên tục khi đứng sát biên, đổi lại peak RAM lớn hơn. |

**Hysteresis** giúp tránh “ping-pong” giữa hai vùng khi người chơi đứng sát ranh giới. Ví dụ prefetch khi cách 120 m và unload khi đi xa hơn 180 m (đo cùng tham chiếu/logic), nhưng thiết kế thật thường dựa vào tập vùng cần giữ theo vị trí, không chỉ một khoảng cách độc lập.

### Cân bằng giữa hai kết quả

- Prefetch sớm: **worst frame có thể giảm** nhưng peak memory và I/O đồng thời tăng.
- Unload muộn: quay đầu nhanh, ít loading mới nhưng memory tại A có thể còn nhiều vùng tạm giữ.
- Unload sớm: giảm memory nhưng dễ phải load lại, tạo CPU/GPU hitch khi đổi hướng.
- Load quá nhiều vùng song song: tăng concurrency và tải CPU/IO/GPU, có thể gây spike ngay khi người chơi nhìn vào vùng.

Khi tìm policy tối ưu, **đo cặp** worst-frame/peak-memory và kiểm chất lượng (object pop-in, collider chưa sẵn, audio mất), không tối ưu một chỉ số rồi bỏ qua chỉ số còn lại.

## 11. Chuẩn bị các Scene/Prefab theo từng vùng

Trong project mẫu có **WorldBootstrap** luôn sống và các Scene `Zone_A`, `Zone_B`, `Zone_C`, `Zone_D` chứa Terrain + nội dung:

| Loại tài nguyên | Nên thuộc đâu? | Rủi ro khi chia vùng sai |
| --- | --- | --- |
| Player, CameraRig, SaveState/QuestState | Bootstrap/persistent owner | Unload Scene vùng làm mất nhân vật hoặc save state. |
| TerrainData, TerrainCollider, vegetation prototypes | Scene vùng/streaming handle được quản lý | Collider active nhiều cùng lúc, giant texture memory. |
| Shared materials/textures/AudioMixer | Shared dependency owner có lifetime rõ | Duplicate assets giữa bundles hoặc giữ vô hạn do static reference. |
| NPC/AI NavMesh components | Scene vùng, spawn/despawn policy riêng | OnEnable/Awake spikes, agent registration/unregistration. |
| VFX/AudioSource pool | Scene vùng hoặc service shared có budget | Pool giữ prefab/texture của vùng cũ sau unload. |
| Lighting probes/reflections/occlusion data | Theo bake/Scene loading plan | Stale probes, runtime setup spike, shader warm-up. |
| Remote AssetBundles/Addressables keys | Catalog/group sở hữu rõ | Không Release handle → memory không về mức cũ. |

### Đừng đo sai vì nội dung bị nhân đôi

Một Scene có thể được đưa cả vào **Build Settings** và **Addressables**, hoặc các Prefab local/remote vô tình kéo chung texture vào nhiều bundles. Nếu `Zone_C` lớn hơn mong đợi và A_return memory vẫn cao, kiểm **Build Layout/Analyze, scene dependencies và references từ bootstrap**, không chỉ xem tên folder có `Zone_C`.

## 12. Dòng thời gian streaming: marker nào cần ghi?

```mermaid
sequenceDiagram
    participant P as Player / Route
    participant S as StreamController
    participant U as Unity Scene/Addressables
    participant Q as TraversalProbe
    P->>S: Đến vùng preload B
    S->>Q: Mark LOAD_REQUEST B
    S->>U: LoadSceneAsync B (Additive)
    U-->>S: Operation isDone
    S->>Q: Mark LOAD_DONE B
    P->>S: B active + gameplay ready
    S->>Q: Mark ZONE_READY B
    P->>S: Ra khỏi khoảng giữ A
    S->>Q: Mark UNLOAD_REQUEST A
    S->>U: UnloadSceneAsync A
    U-->>S: Operation isDone
    S->>Q: Mark UNLOAD_DONE A
    P->>Q: Trở lại A và settle
    Q->>Q: Snapshot A_return / End route
```

**Tách `LOAD_DONE` và `ZONE_READY`**: operation báo hoàn tất có thể không trùng frame đầu người chơi tương tác được. Nếu phải chờ navmesh/AI/scripts/lighting ổn định, ghi một marker `READY` riêng, không trì hoãn marker load cho tới khi mọi thứ xong rồi làm mất khả năng chẩn đoán.

### Sự kiện “vào vùng” khác “Scene đã có”

Người chơi có thể bước vào B khi Scene đã nạp từ trước. Khi đó `ZONE_ENTER B` là một marker gameplay, còn `LOAD_REQUEST B` xảy ra trước đó. Nếu code chỉ ghi tên vùng theo camera, worst frame có thể bị gán vào B dù nguyên nhân đang unload A. Vì thế log **event type + zone + timestamp**, không dùng một nhãn “Zone B” chung cho mọi operation.

## 13. Công cụ đo: Unity Editor, Development Profiler và Release-like Player

| Công cụ | Hỏi được điều gì? | Giới hạn |
| --- | --- | --- |
| **Unity Profiler CPU Timeline/Hierarchy** | Frame nào bị chặn, `PlayerLoop`, scripts, GC, physics/scene integration | Development/attached profiling có overhead, không thay KPI Player Release. |
| **Profiler GPU Module / platform graphics tools** | GPU render workload, upload, present stalls theo khả năng thiết bị | Không phải mọi API/device hỗ trợ timestamp tương đương. |
| **Unity Memory Profiler snapshots** | Object types/AssetRefs/retained paths, diff trước/sau route | Snapshot có overhead và làm thay đổi trạng thái tạm, không lấy trong chính cửa sổ worst-frame KPI. |
| **Frame Debugger** | Draw calls/materials/render passes ở frame trạng thái cụ thể | Chủ yếu điều tra render; không đo CPU/GPU timing thực như profiler thiết bị. |
| **OS memory/thermal tools** | Process footprint/pressure, thermal state trên device | Định nghĩa số liệu thay OS; cần ghi nguồn và đơn vị. |
| **Addressables Event Viewer/Diagnostics** | Handle/ref-count/bundle lifecycle khi dùng Addressables | API/debug tools tùy package; không bao quát mọi native leak. |
| **Telemetry nhẹ trong Player** | Worst frame, percentile, checkpoint thời điểm và số frame over budget | `Time.unscaledDeltaTime` không thay GPU/CPU profiler; recorder có overhead. |

**Phân tầng phép đo:** dùng Development Player để **tìm nguyên nhân**, rồi xác nhận các ngưỡng trên **Release-like Player** chạy cùng thiết bị/Scene/quality. Không kết luận từ Editor `Game` tab FPS hay một lần Deep Profiling.

## 14. C# — đo worst frame và các checkpoint bộ nhớ trong Player

Ta xây một `WorldTraversalProbe` dùng trong Player. Nó không tự load Scene, mà nhận sự kiện từ hệ streaming/route. Thiết kế chính:

- **Không gọi `Debug.Log` hoặc sort mảng mỗi frame**; chỉ ghi thời gian khung vào buffer được cấp phát trước.
- Trong một route, giữ **worst frame cùng vị trí, phase, last stream event** và bộ đếm hitch >50/>100 ms.
- Chỉ lấy các thước đo Unity memory **theo chu kỳ**, không giả vờ là OS process peak.
- Khi tới các waypoint/scene lifecycle events, lưu timestamp và snapshot Unity allocated/reserved.
- Đến `A_return` sau settle, kết thúc route và xuất JSON sau khi cửa sổ frame đã đóng.

### `WorldTraversalProbe.cs`

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.Profiling;

[DisallowMultipleComponent]
public sealed class WorldTraversalProbe : MonoBehaviour
{
    [Header("Thiết lập theo build và kịch bản")]
    [SerializeField] private string routeId =
        "ROUTE-A-B-C-D-C-B-A";
    [SerializeField] private string buildId = "SET_FROM_CI";
    [SerializeField] private string deviceCode = "SET_FROM_LAB";
    [SerializeField, Min(1f)] private float budgetMs = 33.3f;

    // 240k mẫu ~20 phút ở 200 fps; không đủ sẽ báo
    // truncated thay vì âm thầm coi đó là full run.
    private const int MaxSamples = 240000;
    private const int MemorySampleStride = 30;

    private readonly float[] frameSamples =
        new float[MaxSamples];
    private readonly List<RouteCheckpoint> checkpoints =
        new List<RouteCheckpoint>(32);
    private readonly List<StreamEventRecord> events =
        new List<StreamEventRecord>(128);

    private int frameCount;
    private int overBudget;
    private int over50Ms;
    private int over100Ms;
    private int worstFrameIndex;
    private float worstFrameMs;
    private float worstElapsedSeconds;
    private string worstZone;
    private string worstPhase;
    private string nearestEvent;
    private string currentZone = "A";
    private string currentPhase = "IDLE";
    private string lastStreamEvent = "NONE";
    private float routeStartTime;
    private bool running;
    private bool skipFirstUpdate;
    private bool invalidatedByPause;
    private bool truncated;

    private long sampledPeakUnityAllocated;
    private long sampledPeakUnityReserved;

    [Serializable]
    private sealed class RouteCheckpoint
    {
        public string label;
        public string zone;
        public string phase;
        public float elapsedSeconds;
        public long unityAllocatedBytes;
        public long unityReservedBytes;
    }

    [Serializable]
    private sealed class StreamEventRecord
    {
        public string eventName;
        public string zoneOrScene;
        public float elapsedSeconds;
    }

    [Serializable]
    private sealed class RouteSummary
    {
        public string routeId;
        public string buildId;
        public string deviceCode;
        public string unityVersion;
        public string appVersion;
        public string deviceModel;
        public string operatingSystem;
        public int frameCount;
        public float frameBudgetMs;
        public float worstFrameMs;
        public int worstFrameIndex;
        public float worstElapsedSeconds;
        public string worstZone;
        public string worstPhase;
        public string nearestStreamEvent;
        public float p95FrameMs;
        public float p99FrameMs;
        public int overBudgetFrames;
        public int over50MsFrames;
        public int over100MsFrames;
        public long sampledPeakUnityAllocatedBytes;
        public long sampledPeakUnityReservedBytes;
        public bool invalidatedByPause;
        public bool truncated;
        public RouteCheckpoint[] checkpoints;
        public StreamEventRecord[] streamingEvents;
    }

    // QA gọi sau khi A đã sẵn sàng/ổn định.
    public void BeginRoute()
    {
        if (running)
            return;

        frameCount = 0;
        overBudget = 0;
        over50Ms = 0;
        over100Ms = 0;
        worstFrameMs = 0f;
        worstFrameIndex = -1;
        worstElapsedSeconds = 0f;
        worstZone = "A";
        worstPhase = "OUTBOUND";
        nearestEvent = "NONE";
        currentZone = "A";
        currentPhase = "OUTBOUND";
        lastStreamEvent = "NONE";
        sampledPeakUnityAllocated = 0;
        sampledPeakUnityReserved = 0;
        invalidatedByPause = false;
        truncated = false;
        skipFirstUpdate = true;
        routeStartTime = Time.realtimeSinceStartup;

        checkpoints.Clear();
        events.Clear();
        running = true;
        RecordCheckpoint("A_start");
    }

    public void SetLocation(string zone, string phase)
    {
        if (!running)
            return;

        currentZone = string.IsNullOrEmpty(zone) ?
            currentZone : zone;
        currentPhase = string.IsNullOrEmpty(phase) ?
            currentPhase : phase;
    }

    public void MarkStreamEvent(
        string eventName, string zoneOrScene)
    {
        if (!running)
            return;

        lastStreamEvent =
            eventName + ":" + zoneOrScene;

        events.Add(new StreamEventRecord
        {
            eventName = eventName,
            zoneOrScene = zoneOrScene,
            elapsedSeconds = Elapsed
        });
    }

    public void RecordCheckpoint(string label)
    {
        if (!running)
            return;

        checkpoints.Add(new RouteCheckpoint
        {
            label = label,
            zone = currentZone,
            phase = currentPhase,
            elapsedSeconds = Elapsed,
            unityAllocatedBytes =
                Profiler.GetTotalAllocatedMemoryLong(),
            unityReservedBytes =
                Profiler.GetTotalReservedMemoryLong()
        });
    }

    private float Elapsed =>
        Time.realtimeSinceStartup - routeStartTime;

    private void Update()
    {
        if (!running || invalidatedByPause || truncated)
            return;

        // Không gán frame trước khi BeginRoute vào cửa sổ mới.
        if (skipFirstUpdate)
        {
            skipFirstUpdate = false;
            return;
        }

        if (frameCount >= frameSamples.Length)
        {
            truncated = true;
            return;
        }

        float frameMs = Time.unscaledDeltaTime * 1000f;
        frameSamples[frameCount] = frameMs;
        frameCount++;

        if (frameMs > budgetMs) overBudget++;
        if (frameMs > 50f) over50Ms++;
        if (frameMs > 100f) over100Ms++;

        if (frameMs > worstFrameMs)
        {
            worstFrameMs = frameMs;
            worstFrameIndex = frameCount - 1;
            worstElapsedSeconds = Elapsed;
            worstZone = currentZone;
            worstPhase = currentPhase;
            nearestEvent = lastStreamEvent;
        }

        // Đây là sample thưa, không phải peak OS/RAM thật.
        if ((frameCount % MemorySampleStride) == 0)
        {
            long allocated =
                Profiler.GetTotalAllocatedMemoryLong();
            long reserved =
                Profiler.GetTotalReservedMemoryLong();
            if (allocated > sampledPeakUnityAllocated)
                sampledPeakUnityAllocated = allocated;
            if (reserved > sampledPeakUnityReserved)
                sampledPeakUnityReserved = reserved;
        }
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused && running)
            invalidatedByPause = true;
    }

    // Chỉ gọi sau khi các vùng thừa đã unload và
    // quãng settle A_return đã đủ theo protocol.
    public void EndRouteAtA()
    {
        if (!running)
            return;

        SetLocation("A", "SETTLED_RETURN");
        RecordCheckpoint("A_return");
        running = false;

        // Chỉ sort sau khi đã ngừng đo.
        Array.Sort(frameSamples, 0, frameCount);

        var result = new RouteSummary
        {
            routeId = routeId,
            buildId = buildId,
            deviceCode = deviceCode,
            unityVersion = Application.unityVersion,
            appVersion = Application.version,
            deviceModel = SystemInfo.deviceModel,
            operatingSystem = SystemInfo.operatingSystem,
            frameCount = frameCount,
            frameBudgetMs = budgetMs,
            worstFrameMs = worstFrameMs,
            worstFrameIndex = worstFrameIndex,
            worstElapsedSeconds = worstElapsedSeconds,
            worstZone = worstZone,
            worstPhase = worstPhase,
            nearestStreamEvent = nearestEvent,
            p95FrameMs = Percentile(0.95f),
            p99FrameMs = Percentile(0.99f),
            overBudgetFrames = overBudget,
            over50MsFrames = over50Ms,
            over100MsFrames = over100Ms,
            sampledPeakUnityAllocatedBytes =
                sampledPeakUnityAllocated,
            sampledPeakUnityReservedBytes =
                sampledPeakUnityReserved,
            invalidatedByPause = invalidatedByPause,
            truncated = truncated,
            checkpoints = checkpoints.ToArray(),
            streamingEvents = events.ToArray()
        };

        string fileName = "world-traversal-" +
            DateTime.UtcNow.ToString("yyyyMMddTHHmmssZ") +
            ".json";
        string path = Path.Combine(
            Application.persistentDataPath, fileName);

        try
        {
            File.WriteAllText(
                path, JsonUtility.ToJson(result, true));
            Debug.Log(
                $"[WORLD-ROUTE] worst={worstFrameMs:F1} ms; " +
                $"p95={result.p95FrameMs:F1} ms; " +
                $"frames={frameCount}; file={path}", this);
        }
        catch (Exception error)
        {
            Debug.LogError(
                "[WORLD-ROUTE] Report write failed: " +
                error.Message, this);
        }
    }

    private float Percentile(float fraction)
    {
        if (frameCount == 0)
            return 0f;

        int index = Mathf.Clamp(
            Mathf.CeilToInt(fraction * frameCount) - 1,
            0, frameCount - 1);
        return frameSamples[index];
    }
}
```

### Cách sử dụng trong kịch bản đo

1. Gắn component vào một GameObject của **WorldBootstrap**, không đặt trong Scene vùng sẽ unload giữa đường.
2. Khi A đã active, tất cả preload đang chờ hoàn tất và đã settle, gọi `BeginRoute()`; nó tạo checkpoint `A_start`.
3. Tại các trigger/waypoint, gọi `SetLocation("B", "OUTBOUND")` và `RecordCheckpoint("B_enter")` (tương tự C/D, trên đường về dùng `RETURN`).
4. Khi `LoadSceneAsync` hoặc `UnloadSceneAsync` được yêu cầu/hoàn thành, gọi `MarkStreamEvent("LOAD_REQUEST","Zone_B")`/`MarkStreamEvent("LOAD_DONE","Zone_B")`.
5. Khi tới A, **đợi dỡ xong các vùng không còn cần** và settle đúng thời lượng, rồi gọi `EndRouteAtA()`.
6. Gắn JSON với **Player artifact hash, scene version, OS process memory trace**, không coi file này đủ cho mọi release gate.

### Giới hạn kỹ thuật của recorder

- `Time.unscaledDeltaTime` đo **frame interval** ở Unity Update, không đo tách CPU Main Thread/GPU execution. Khi một frame bị pause/suspend, đó không phải streaming hitch và run phải được phân loại.
- `frameSamples` được cấp phát sẵn để hạn chế phân bổ trong vòng đo. Mẫu có **240.000 frame** tối đa; nếu vượt giới hạn, `truncated=true` và **không dùng như một phép đo đầy đủ**.
- `Array.Sort` xảy ra sau `running=false` nên không làm sai worst-frame/P95 trong route vừa thu, nhưng có thể tạo spike ở frame UI sau báo cáo. Không đặt phép phân tích này vào gameplay benchmark tiếp theo mà không settle.
- Mỗi `MarkStreamEvent` tạo một object nhỏ và nối string **chỉ khi có sự kiện**, không mỗi frame. Nếu test chuyển vùng hàng nghìn lần, dùng ring buffer hoặc fixed event arrays.
- `lastStreamEvent` có thể là sự kiện cũ nhất gần đó, **không chứng minh** nó gây worst frame. Khi cần nguyên nhân, mở Development Profiler Timeline của run tương đương.
- Các số `unityAllocatedBytes`/`unityReservedBytes` là Unity allocator metrics; không phải OS footprint/VRAM. Sample mỗi 30 frames còn có thể bỏ qua memory peak ngắn.
- Nếu `EndRouteAtA` được gọi trước khi Scene unload xong, JSON vẫn được tạo nhưng **protocol không hợp lệ**. Cần route harness/QA bảo đảm pending count = 0 và cùng loaded-zone set trước khi kết luận.
- Nếu app bị background, `invalidatedByPause=true`; recorder vẫn cho phép xuất summary để chẩn đoán, nhưng **không được PASS** trong CI. Nếu Player chết trước khi xuất file, hệ QA phải ghi run bị mất, không thay bằng số cũ.
- `buildId`/`deviceCode` nhập thủ công trong Inspector chỉ để học. CI/device lab nên ghi giá trị tin cậy và đảm bảo JSON trùng artifact đang chạy.

## 15. C# — điều phối tải Scene additive và đánh dấu lifecycle

Ví dụ `AdditiveZoneStream.cs` dưới đây chỉ xử lý **các Scene cài sẵn** có đường dẫn được bật trong Player Build Profiles/Build Settings. Nó **không tự đi bộ theo tuyến**, không dùng Addressables, không quản lý NavMesh/AI ready, không tự thiết kế policy prefetch. Một hệ vị trí/waypoint riêng sẽ gọi `RequestLoadZone` và `RequestUnloadZone` khi thỏa khoảng cách.

### `AdditiveZoneStream.cs`

```csharp
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class AdditiveZoneStream : MonoBehaviour
{
    [SerializeField] private WorldTraversalProbe probe;

    // Gán đường Scene chính xác, ví dụ:
    // Assets/World/Zone_B.unity
    [SerializeField] private string[] allowedScenePaths;

    private readonly HashSet<string> inFlight =
        new HashSet<string>();

    public int PendingOperations => inFlight.Count;

    private bool IsAllowed(string scenePath)
    {
        return !string.IsNullOrEmpty(scenePath) &&
               allowedScenePaths != null &&
               Array.IndexOf(allowedScenePaths, scenePath) >= 0;
    }

    public void RequestLoadZone(string scenePath)
    {
        if (!IsAllowed(scenePath))
        {
            Debug.LogError(
                "[ZONE] Scene path not allowlisted: " + scenePath);
            return;
        }

        Scene scene = SceneManager.GetSceneByPath(scenePath);
        if (scene.isLoaded || inFlight.Contains(scenePath))
            return;

        StartCoroutine(LoadZoneRoutine(scenePath));
    }

    private IEnumerator LoadZoneRoutine(string scenePath)
    {
        inFlight.Add(scenePath);
        probe?.MarkStreamEvent("LOAD_REQUEST", scenePath);

        AsyncOperation operation = SceneManager.LoadSceneAsync(
            scenePath, LoadSceneMode.Additive);

        if (operation == null)
        {
            probe?.MarkStreamEvent("LOAD_FAILED", scenePath);
            inFlight.Remove(scenePath);
            yield break;
        }

        yield return operation;

        Scene scene = SceneManager.GetSceneByPath(scenePath);
        probe?.MarkStreamEvent(
            scene.isLoaded ? "LOAD_DONE" : "LOAD_FAILED",
            scenePath);
        inFlight.Remove(scenePath);
    }

    public void RequestUnloadZone(string scenePath)
    {
        if (!IsAllowed(scenePath) ||
            inFlight.Contains(scenePath))
            return;

        Scene scene = SceneManager.GetSceneByPath(scenePath);
        if (!scene.IsValid() || !scene.isLoaded)
            return;

        StartCoroutine(UnloadZoneRoutine(scenePath));
    }

    private IEnumerator UnloadZoneRoutine(string scenePath)
    {
        Scene scene = SceneManager.GetSceneByPath(scenePath);
        if (!scene.IsValid() || !scene.isLoaded)
            yield break;

        inFlight.Add(scenePath);
        probe?.MarkStreamEvent("UNLOAD_REQUEST", scenePath);

        AsyncOperation operation =
            SceneManager.UnloadSceneAsync(scene);
        if (operation == null)
        {
            probe?.MarkStreamEvent("UNLOAD_FAILED", scenePath);
            inFlight.Remove(scenePath);
            yield break;
        }

        yield return operation;

        Scene after = SceneManager.GetSceneByPath(scenePath);
        probe?.MarkStreamEvent(
            !after.isLoaded ? "UNLOAD_DONE" : "UNLOAD_FAILED",
            scenePath);
        inFlight.Remove(scenePath);
    }
}
```

### Cần bổ sung gì khi đưa vào game thật?

- **Đảm bảo bootstrap và Player không thuộc Scene bị unload**; mọi shared manager có owner rõ. Một Scene đã load qua `SceneManager` không tự quản lý AssetBundle dependencies như Addressables.
- `allowedScenePaths` là allowlist cơ bản; **không ngăn** một hệ khác nạp cùng Scene, không giải quyết nhiều request đến cùng lúc từ các nguồn khác nếu không dùng một controller duy nhất.
- Khi đang load B mà vị trí player đổi ngược nhanh, hàm `RequestUnloadZone` trả sớm vì B `inFlight`. Một controller production cần **desired zone set** và **reconcile sau khi operation hoàn tất**, không để B nằm lại vô hạn. Có thể lưu ý định unload pending và thực hiện sau `LOAD_DONE`.
- `AsyncOperation.isDone`/`yield return operation` chỉ nói operation kết thúc theo API. **Gameplay ready** (NPC initialized, collider data, navmesh bindings, shader warm-up) có thể cần sự kiện riêng.
- Một số tải/unload operations không thể hủy trực tiếp sau khi đã phát lệnh; phải có workflow recovery/cancel-intent. Không được gọi load/unload liên tiếp trên cùng scene mà không quản lý state.
- Gọi từ **Unity main thread**; không điều phối `SceneManager` trực tiếp từ background task hoặc network callback.
- Khi Scene unload, **native/managed assets có thể còn resident** nếu object khác giữ reference; không suy “operation done nghĩa là OS RAM sẽ giảm ngay”.
- Nếu `AdditiveZoneStream` bị Destroy giữa operation, coroutine có thể dừng nhưng Unity operation hoặc state vẫn cần quản lý. Owner persistent nên sống tới khi hoàn tất hoặc có shutdown policy riêng.

### Phần nào phải chỉnh nếu chuyển sang Addressables?

Một Scene tải bằng Addressables có **`AsyncOperationHandle<SceneInstance>`**. Khi unload, dùng `Addressables.UnloadSceneAsync` với handle mà hệ thống sở hữu, và chỉ Release/clear handle theo contract của API/version. Cần theo dõi **catalog, dependencies, local/remote AssetBundles và cache**. Không thay mỗi dòng `LoadSceneAsync` bằng `Addressables.LoadSceneAsync` rồi giữ nguyên logic unload `SceneManager`.

## 16. Gắn sự kiện route vào trigger/waypoint mà không phá kịch bản

Trong bài test, đường đi là **A→B→C→D→C→B→A**. Một trigger `RouteWaypointMarker` đơn giản có thể gọi `probe.SetLocation` và `RecordCheckpoint` khi Player đi qua. Nhưng **một trigger Unity không tự biết người chơi đang đi outbound hay return**, và có thể bị kích hoạt nhiều lần do collider con hoặc người chơi đứng ngay mép.

### `RouteWaypointMarker.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class RouteWaypointMarker : MonoBehaviour
{
    [SerializeField] private WorldTraversalProbe probe;
    [SerializeField] private string zone = "B";
    [SerializeField] private string phase = "OUTBOUND";
    [SerializeField] private string checkpointId = "B_enter";
    [SerializeField] private int requiredOrder = 1;

    // Harness quản lý thứ tự, chia sẻ cho nhiều marker.
    [SerializeField] private RouteWaypointSequence sequence;

    private void OnTriggerEnter(Collider other)
    {
        if (probe == null || sequence == null ||
            !other.CompareTag("Player"))
            return;

        if (!sequence.TryConsume(requiredOrder))
            return;

        probe.SetLocation(zone, phase);
        probe.RecordCheckpoint(checkpointId);
    }
}

public sealed class RouteWaypointSequence : MonoBehaviour
{
    private int nextOrder;

    public void ResetSequence() => nextOrder = 0;

    public bool TryConsume(int order)
    {
        if (order != nextOrder)
            return false;

        nextOrder++;
        return true;
    }
}
```

### Ví dụ đặt marker

| `requiredOrder` | Waypoint | Phase/label |
| ---: | --- | --- |
| 0 | A start (nếu dùng trigger) | `OUTBOUND / A_depart` |
| 1 | B outbound | `OUTBOUND / B_enter` |
| 2 | C outbound | `OUTBOUND / C_enter` |
| 3 | D turn | `TURN / D_turn` |
| 4 | C return | `RETURN / C_return` |
| 5 | B return | `RETURN / B_return` |
| 6 | A return | `RETURN / A_enter` |

**Kết thúc đúng:** `A_enter` chỉ đánh dấu **đã đến A**; **không** gọi `EndRouteAtA()` ngay. Streaming controller phải hoàn tất các unload cần thiết, QA xác minh loaded-zone set rồi chờ settle 5 giây; sau đó mới xuất `A_return`.

### Những lỗi thiết kế cần tránh

- Trigger có Collider con của Player không được tag `Player` → marker bị bỏ qua; cần chọn root identity/`GetComponentInParent` theo cấu trúc Player nếu thực tế dùng collider con.
- RouteWaypointSequence phải **ResetSequence trước lượt mới** và được tạo một lần ở bootstrap. Nếu test chạy vòng 2 nhưng không reset, mọi marker sẽ bị bỏ.
- Game có loading teleport/move Player bằng Transform có thể **không phát OnTriggerEnter** như đường đi vật lý; replay/harness cần event trực tiếp hoặc xác minh physics trigger activity.
- Không log mỗi lần `OnTriggerStay` hoặc per-frame zone polling; chỉ ghi khi state/waypoint thay đổi.
- Một phần đo của world streaming cần **real movement + camera/visibility**, không chỉ gọi load tất cả Scene trong một coroutine rồi tuyên bố đã đo hành trình.

## 17. Đo ảnh hưởng của Prefab spawn, physics và Terrain activation

Khi kích hoạt vùng C chứa 600 cây, 100 Collider và 30 NPC, những hoạt động này có thể tạo hitch dù AssetBundles đã tải sẵn:

| Hoạt động | Nơi có thể xuất hiện spike | Cách giảm sau khi đo đúng |
| --- | --- | --- |
| Kích hoạt nhiều GameObjects | `Awake`/`OnEnable`/`Start`, register components | Phân pha activation, chia prefab spawn theo frame budget. |
| Instantiating NPCs | Instantiate + animator/navigation init | Spawn trước ở pool hoặc rải theo khoảng thời gian, không tạo tất cả cùng frame. |
| TerrainCollider | Cook/build physics data và broadphase | Phân chia collider tiles, giảm complexity, preload vùng an toàn. |
| Vegetation/detail/trees | CPU culling/batching + GPU overdraw, wind/LOD | Chỉnh density/distance/LOD có kiểm soát và so chất lượng. |
| Terrain textures/splatmaps | Upload lên GPU, texture residency/mipmap streaming | Kiểm texture import/compression, budget, load/warm-up. |
| Reflection probes/light probes | Apply baked data, render reflection hoặc shader variants | Baked/cached strategy và graphics pipeline profiling. |
| Audio ambient theo vùng | Load AudioClip, decode/stream, voice switching | Crossfade nguồn sẵn có, load type thích hợp và audio memory policy. |

**ObjectPool có thể giảm tạo Prefab lặp**, nhưng không làm giảm số collider/particle/AI đang active nếu gameplay giữ nguyên. Tương tự, gọi `LoadSceneAsync` không làm `OnEnable` của 500 MonoBehaviours “miễn phí”. Đo từng giai đoạn, tối ưu đúng hotspot.

### Terrain phân tile và seam

Một khu vực lớn có thể dùng nhiều Terrain tiles để cho streaming riêng. Khi load/unload tiles, cần kiểm **seam ở biên địa hình, Terrain SetNeighbors/LOD transition** theo cách project áp dụng, collision và camera culling. Nếu một tile chỉ render được sau nhiều frame, kịch bản QA cần phát hiện **pop-in**. Tối ưu worst frame bằng cách defer collider thêm 2 giây có thể làm nhân vật rơi xuyên đất — **không đạt chức năng** dù số ms đẹp.

## 18. GPU spike khác CPU spike và memory spike

Vì world streaming có tài nguyên lớn, một khung chậm có thể do:

```text
CPU main thread:
  Awake / Deserialize / Physics initialization

CPU render thread:
  Prepare draw calls / resource integration / waiting

GPU:
  Texture upload / large draws / shader/pipeline setup
  + render work khi camera nhìn vào vùng mới

Memory:
  old zone + new zone cùng resident trong lúc chuyển giao
```

**Không cộng thời gian CPU Main + GPU để tính frame interval**, bởi chúng có thể chạy pipeline. Một frame có CPU Main 11 ms, GPU 22 ms và frame interval 24 ms không có nghĩa “33 ms” chỉ vì phép cộng. Cần quan sát Timeline/Frame Timing Manager nếu version/target hỗ trợ, và các mốc tải tài nguyên.

### Nếu GPU-bound

- Kiểm LOD transitions, shadow cascades, terrain detail density, alpha overdraw của cây, shader variants và render targets.
- Kiểm textures/meshes được upload vào GPU đúng thời điểm; load từ disk xong chưa chắc render ngay không tốn thời gian.
- Thử prewarm shader/material theo khả năng Render Pipeline, nhưng **đo startup delay** và memory tăng do warm-up.
- Không đổi render scale/shadows giữa baseline và candidate rồi suy ra streaming code đã tốt hơn.

### Nếu CPU-bound

- Xem Profiler markers quanh create/activate/unload, GC, physics registration, AI awaken và scripts.
- Gom data precomputation vào jobs/background tasks khi API cho phép; phần tương tác Unity objects phải ở main thread theo contract.
- Hạn chế logging per NPC, tránh `GetComponent`/`Find`/LINQ lặp trong các vòng nóng.
- Với Scene activation có thể chia prefabs thành batches và cập nhật theo một ngân sách ms mỗi frame; phải giữ tính đúng của gameplay readiness.

## 19. Addressables: dỡ Scene nhưng quên handle vẫn có thể giữ asset

Một hệ tải vùng dùng Addressables có các giai đoạn khác nhau:

```text
Addressables.LoadSceneAsync(key, Additive)
   -> resolve catalog/dependencies
   -> download bundle nếu chưa ở local/cache
   -> load/decode/activate Scene
   -> giữ AsyncOperationHandle<SceneInstance> đang active

Khi không cần Scene:
   -> Addressables.UnloadSceneAsync(handle, ...)
   -> theo dõi operation status và reference-count lifecycle
   -> chỉ sau đó dọn handle/reference còn lại theo API/version
```

**Không chỉ gọi `SceneManager.UnloadSceneAsync`** cho một Scene do Addressables sở hữu rồi nghĩ đã giảm reference count AssetBundle đúng cách. Chính cơ chế Addressables cần được thông báo theo contract của package/version.

| Tài nguyên | Có thể bị giữ bởi | Cách xác minh |
| --- | --- | --- |
| Remote Scene | `AsyncOperationHandle<SceneInstance>`, manager giữ Scene references | Kiểm handle đang active, unload operation/status, scene list. |
| Texture/Material bundle | Prefab/Renderer còn sống, cache/Addressables handle khác | Diff loaded Unity assets và references trong Memory Profiler. |
| Shared bundle B/C | Còn một asset ở D hoặc bootstrap dùng chung | Xem dependency graph; đừng xóa shared asset đang được dùng. |
| AudioClip môi trường | AudioSource persistent/music manager còn reference | Kiểm AudioSource clip, cache/handle, Audio Profiler. |
| Prefab pool | Global Pool/`DontDestroyOnLoad` object | Đếm active/inactive, đặt retention budget hoặc dọn khi rời vùng. |
| GameObject đã Destroy | Static list/event subscriber, coroutine, native handle | Memory snapshot/reference chains, owner lifecycle review. |

### Disk cache không phải RAM

Sau khi tải remote bundle một lần, dữ liệu có thể nằm trong **cache trên đĩa** để lượt sau không cần mạng. Điều đó **không bắt buộc** toàn bộ texture, mesh và prefab vẫn resident trong CPU/GPU RAM. Ngược lại, một asset còn được tham chiếu trong RAM có thể tồn tại sau khi nguồn bundle file đã được dọn khỏi cache.

Vì vậy kiểm bộ nhớ phải có ít nhất ba nhóm: **runtime OS/Unity memory**, **loaded resource references**, và **download/disk cache footprint** nếu game dùng remote content. Không thể cộng cache MB vào RAM budget như cùng đơn vị vật lý.

### Đường về A làm lộ vấn đề owner

Khi đi từ A tới D, việc “cần nhiều RAM hơn” là dự kiến. Nhưng sau khi trở lại A và đã dỡ B/C/D theo policy, **một AudioManager global vẫn giữ AudioClip Zone_D** sẽ làm A_return cao hơn. Nếu chạy vòng thứ hai, mỗi lần tạo một AudioSource mới mà không Release, memory có thể tiếp tục tăng. Muốn biết đó có phải nguyên nhân, cần trace references và số object counts ở từng checkpoint; **không chỉ nhìn số reserved memory**.

## 20. Chụp Memory Profiler hai lần mà không làm nhiễu worst-frame benchmark

Một snapshot Memory Profiler có thể tạm dừng hoặc ảnh hưởng mạnh tới game. Vì vậy dùng **hai lượt test có mục tiêu khác nhau**:

1. **KPI run:** Release-like Player, recorder nhẹ, đi đủ tuyến, ghi worst-frame/P95/OS process peak và bộ nhớ sample. **Không chụp snapshot nặng giữa route**.
2. **Diagnostic run:** Development/Profiling Player cùng Scene/route, chụp snapshot tại `A_start` và `A_return` (và các mốc nếu cần) rồi phân tích retained objects/dependencies. Không đưa worst-frame từ lượt snapshot vào gate của lượt KPI.

### Quy trình so snapshots

| Bước | Cần làm | Câu hỏi |
| --- | --- | --- |
| 1 | Chuẩn bị Player/device, load A rồi settle, chụp `Snapshot-A0` | Có những Scene, TerrainData, Texture2D, Mesh, AudioClip, RenderTexture, GameObject nào resident? |
| 2 | Đi tuyến A→B→C→D→C→B→A, dỡ vùng đúng policy | Có pending unload/handles hoặc async tasks không? |
| 3 | Tới A, settle cùng điều kiện, chụp `Snapshot-A1` | Loại object nào tăng? References đến Zone_C/Zone_D còn không? |
| 4 | Chạy vòng thứ hai, chụp `Snapshot-A2` | Tăng trưởng có tiếp tục hay chững lại? |
| 5 | Diff snapshots, mở retained/reference paths | Ai còn giữ object? Shared content hợp lệ hay leak? |
| 6 | Sửa owner/cleanup, lặp lại cả diagnostic và KPI runs | Worst-frame và memory về budget chưa, có phá gameplay không? |

**Không “ép GC rồi nói memory tốt” một cách tùy tiện**. Nếu phải dùng `GC.Collect` hoặc `Resources.UnloadUnusedAssets` để điều tra, ghi rõ đó là **diagnostic intervention**, chụp thêm snapshot sau cleanup nhưng giữ bản trước cleanup. Runtime Player theo đường phát hành có thể không gọi các API này ở đúng thời điểm.

### Không xem mọi diff là leak

- Unity allocator **reserved** có thể tăng lúc tải vùng nhưng giữ vùng nhớ để lần sau dùng, trong khi active allocations/objects trở về mức ổn định.
- Texture/font/shader caches được giữ có chủ ý có thể làm A1 > A0 một lần nhưng A2 ≈ A1 và nằm trong budget.
- Một World Streaming Manager có thể giữ gần các vùng hàng xóm theo hysteresis, vì thế A_return cần **cùng loaded set** với A_start theo protocol; nếu hai tập khác nhau thì chưa thể so memory apples-to-apples.
- Nếu loaded objects **tăng tuyến tính sau mỗi lượt**, đặc biệt những prefab/AudioClip/Texture2D của vùng đã unload còn có references từ static manager, đó là nghi vấn retention/leak mạnh cần tìm root.

## 21. Cold, warm, cache và việc đo lại vùng cũ

Lượt đi **đầu tiên** và lượt đi **thứ hai** không giống nhau nếu Unity/OS đã cache I/O, shader hoặc AssetBundles. Cần ghi rõ:

| Điều kiện | Định nghĩa test | Dùng để đánh giá |
| --- | --- | --- |
| **Cold install** | Player mới cài theo protocol, remote cache/dữ liệu tải thêm chưa có | Startup, first-travel download/load, memory peak đầu tiên. |
| **Cold process, warm disk cache** | App khởi động lại nhưng content cache đã có | Thời gian load từ disk/asset cache mà không cần lại network. |
| **Warm same-session return** | A→D→A trong cùng session | Hitch khi unload và **reload A**, memory return/drift. |
| **Second full loop** | A→D→A lần nữa, không restart | Retention tích lũy và cache/warm-up stabilization. |

### Hai lỗi đánh giá thường gặp

**Lỗi 1:** lấy candidate ở warm run và baseline ở cold run rồi kết luận candidate tốt hơn 80 ms. Có thể chỉ do cache.

**Lỗi 2:** sau khi quay về A, thấy tốc độ load tốt hơn nên giả định Scene C/D đã unload và không leak. Có thể thực ra **mọi asset vẫn nằm trong RAM**, làm reload nhanh nhưng memory vượt ngân sách.

Do đó phải đo cả **frame time + loaded-zone set + memory**. Cache có thể là một lựa chọn đúng, nhưng phải khai báo **retention policy** và chi phí bộ nhớ.

## 22. Cách theo dõi loaded-zone set và hoạt động còn dang dở

Trước khi chụp `A_return`, báo cáo QA nên trả lời:

```text
Expected after settle:
  Loaded additive scenes:
    WorldBootstrap, Zone_A
    (+ neighbor nếu baseline có cùng neighbor)
  Pending loads/unloads: 0
  Active world NPCs/physics colliders: same baseline contract
  Streaming handles: only content intentionally retained
  Loading overlay: hidden
  Gameplay responsive: true
```

Không dựa duy nhất vào `SceneManager.sceneCount`: hai Scenes khác nhau có thể cho cùng count. Hãy ghi **tên/path của từng loaded Scene**, addressable handles (nếu dùng), async loading operations và các resource owners đang giữ references.

Một báo cáo mốc có thể thêm:

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| `zoneSet` | `WorldBootstrap, Zone_A` | Xác định cùng trạng thái khi so A_start và A_return. |
| `pendingSceneOps` | 0 | Không đo quá sớm trong lúc unload. |
| `activeNpcCount` | 18 | Không so khi candidate spawn gấp đôi NPC. |
| `pooledZoneInstances` | 24, budgeted | Giải thích memory giữ theo chính sách. |
| `addressableHandleCount` | 6, managed by service | Tìm reference leak; số chỉ là ví dụ. |
| `runtimeContentVersion` | `content-R17` | Tránh cache/catalog khác bản. |
| `renderScale/shadowQuality` | 1,0 / Medium | Bảo đảm phép đo GPU cùng tải. |

### Hysteresis và retention là một hợp đồng sản phẩm

Nếu policy cố ý giữ vùng B đã đi qua để tránh hitch khi người chơi quay đầu, **A_return không nhất thiết chỉ có A**. Điều đúng là định nghĩa **cùng zone set yêu cầu** ở A_start và A_return. Nếu B chỉ được giữ **sau khi đã tới D** nhưng A_start không giữ B, khi so phải ghi đây là policy warm-cache khác và không gọi chênh memory “leak” theo một định nghĩa baseline sai.

## 23. Bộ ngưỡng release gate minh họa

Giả sử game nhắm **30 FPS** trên thiết bị Android tier B, với chính sách **minh họa dành riêng cho workshop**:

| Gate | Giới hạn | Ý nghĩa |
| --- | --- | --- |
| **Worst frame toàn tuyến** | ≤**200 ms** | Một hitch lớn trong A→B→C→D→C→B→A sẽ khiến gate FAIL. |
| **P95 frame interval** | ≤**33,3 ms** | Phần lớn khung hình vẫn đạt khoảng 30 FPS. |
| **Peak OS process memory** | ≤**800 MB** | Dùng số footprint theo đúng OS tool đã thống nhất. |
| **Memory return drift vòng 1** | `A_return1 − A_start ≤40 MB` | Sau khi settle và đúng loaded-zone set. |
| **Additional drift vòng 2** | `A_return2 − A_return1 ≤20 MB` | Cảnh báo tăng bộ nhớ qua các vòng lặp. |
| **Correctness** | PASS | Không mất collider, NPC/quest state, audio, texture, terrain hoặc save data. |
| **Completeness** | ≥3 lượt hợp lệ/thiết bị/kịch bản | Có raw traces, không pause/đi sai route, đủ metadata. |

**Không phải tiêu chuẩn Unity:** ngưỡng thực phụ thuộc thiết bị đích, độ rộng vùng, UX, frame target và chính sách sản phẩm. Một bản game 60 FPS cần budget P95 khác 30 FPS. Với max-frame gate, cần định nghĩa **cửa sổ/cấp độ invalidation** rõ vì max đặc biệt nhạy với sự kiện OS.

### Ba kết quả quan trọng

- **PASS:** mọi gate bắt buộc đạt, đủ bằng chứng.
- **FAIL:** ít nhất một điều kiện bắt buộc đã được đo hợp lệ và vượt giới hạn, hoặc lỗi gameplay nghiêm trọng.
- **UNVERIFIED:** thiếu lượt thử, thiếu OS memory metric, route bị pause/không đúng zone set, Player hash sai... Không đổi thiếu bằng chứng thành PASS. Có thể tồn tại **FAIL đã thấy** đồng thời **UNVERIFIED** ở các phép thử chưa chạy; ghi riêng cả hai.

**Không tự sửa baseline hoặc ngưỡng** sau khi xem candidate FAIL. Một ngoại lệ (waiver) cần owner, phạm vi, số đo, lý do, thời hạn và phê duyệt rõ ràng; không dùng waiver để che lỗi mất gameplay/corruption.

## 24. Số liệu giả định: Baseline R16 và Candidate R17

Tất cả con số sau **giả lập để học cách ra quyết định**, không phải benchmark thật của Unity. Hai bản chạy **cùng Android B, cùng Player release-like profile, Scene route, graphics API, render scale, số NPC, camera và điều kiện đo**. Số memory tính theo **MB thập phân theo cùng OS process memory tool**.

| Mốc | R16 Baseline (MB) | R17 Candidate (MB) |
| --- | ---: | ---: |
| `A_start` sau settle | 520 | 530 |
| Khi đi qua B, peak cục bộ | 640 | 675 |
| Khi đi qua C, peak cục bộ | 735 | 825 |
| Khi đi qua D, peak cục bộ | 780 | 870 |
| `A_return1` sau unload/settle | 545 | 720 |
| `A_return2` sau vòng thứ hai | 550 | 790 |

| Metric toàn tuyến | R16 Baseline | R17 Candidate |
| --- | ---: | ---: |
| **Worst frame** | 175 ms | 248 ms |
| **P95 frame interval** | 27,9 ms | 32,5 ms |
| **Frames >100 ms** | 2 | 8 |
| **OS memory peak** | 780 MB | 870 MB |
| **Kết quả gameplay minh họa** | PASS | PASS tại các checkpoint đã kiểm |

Giả sử cả hai đã có **ba lượt đo hợp lệ** và max/P95 hiển thị là kết quả được nhóm quy ước chọn từ những lượt đó (ví dụ worst observed across valid runs và median P95; cần ghi policy thật). Kết quả này không có mẫu thiếu dữ liệu. Nếu trong dự án thật còn thiếu test upgrade/Scene correctness, phải đánh thêm **UNVERIFIED** dù các số hiệu năng đã có.

### R16: đạt những gate nào?

```text
Worst frame headroom = 200 - 175 = 25 ms
P95 headroom         = 33,3 - 27,9 = 5,4 ms
OS peak headroom     = 800 - 780 = 20 MB

Return drift 1       = 545 - 520 = +25 MB (≤40)
Additional drift 2   = 550 - 545 = +5 MB  (≤20)
```

R16 **đạt các ngưỡng minh họa**, với điều kiện correctness và tính đầy đủ đúng như giả định. `+25 MB` ở vòng đầu **không chứng minh leak**; có thể là cache warm-up hoặc một số tài nguyên được giữ hợp lệ trong budget.

### R17: đạt P95 nhưng vẫn không thể phát hành

```text
Worst frame overrun  = 248 - 200 = 48 ms  -> FAIL
P95 headroom         = 33,3 - 32,5 = 0,8 ms -> PASS
OS peak overrun      = 870 - 800 = 70 MB -> FAIL

Return drift 1       = 720 - 530 = +190 MB -> FAIL (>40)
Additional drift 2   = 790 - 720 = +70 MB  -> FAIL (>20)

C peak = 825 MB, vượt 25 MB
D peak = 870 MB, vượt 70 MB
```

R17 **chưa đạt release gate**: worst frame, OS process peak và cả hai gate memory drift đều vượt ngưỡng, dù P95 còn đạt. Cảnh ở D chạm peak 870 MB và các mốc A_return tăng mạnh qua hai vòng là dấu hiệu cần điều tra ownership/retention. Tuy nhiên, **chỉ từ bảng này chưa thể khẳng định leak**; cần so loaded-zone sets, Memory Profiler snapshots và reference paths.

### Tìm vùng nghi vấn

Giả sử JSON event report cho worst frame 248 ms có:

```text
currentZone: C
phase: OUTBOUND
nearestStreamEvent: LOAD_DONE:Zone_C
worstElapsedSeconds: 138,6
```

Điều này giúp ưu tiên xem **Scene C activation**, TerrainCollider, vegetation, Awake/OnEnable, texture upload và render thread trong Profiler. Nhưng marker gần nhất **không chứng minh** đó chính là nguyên nhân. Đồng thời, Memory Profiler nên xem vì sao asset từ B/C/D vẫn resident tại `A_return1`/`A_return2`.

## 25. Khi số đo tăng: kế hoạch điều tra theo giả thuyết

| Quan sát | Giả thuyết | Bằng chứng để phân biệt |
| --- | --- | --- |
| Worst spike đúng khi C active | Nhiều MonoBehaviour Awake, TerrainCollider cook, texture upload | Profiler Timeline markers/calls, collider count và GPU upload events. |
| P95 ổn nhưng max 248 ms | Một event activation hiếm và đắt | Worst frame timestamp + stream markers + deep diagnostic run. |
| OS peak cao ở D | Giữ đồng thời C/D, prefetch quá nhiều, duplicate textures | Active zone set, memory snapshots at D, bundle deps. |
| A_return1 +190 MB | Asset handle không Release, pool global, static refs hoặc cache allocation | Diff A_start/A_return, retained reference graph. |
| A_return2 tăng thêm 70 MB | Per-loop listeners, AudioSources, RenderTextures, terrain objects không dọn | So object counts A0/A1/A2; memory trend thêm vòng ba. |
| Reserved tăng nhưng allocated/live assets đứng yên | Unity allocator retained capacity | So Unity allocated/reserved và OS footprint, theo dõi convergence. |
| Reload A ít hitch nhưng RAM cao | Vùng A/neighbor được giữ cache thay vì unload | Kiểm policy/zone set, xác minh đây là retention có chủ đích. |
| Spike chỉ ở lượt đầu, không ở lượt thứ hai | Disk I/O/shader or texture warm-up/cache | Cold vs warm comparison, same build/device. |
| Spike xảy ra sau đổi chất lượng URP | Thay shadow, render scale/LOD/batching | So profile/settings manifests; không quy cho stream controller khi config khác. |
| Chậm hơn ở phút 20 | Thermal hoặc workload/memory tăng | OS thermal if available, memory/count timeline, route repeat conditions. |

### Thứ tự khắc phục đúng hướng

1. **Xác nhận phép đo hợp lệ**: đúng build, route, device, camera, content version, cache state, frame cap.
2. **Thu frame trace đúng mốc**: bật Development Profiler trong lượt tái hiện riêng để tìm nguyên nhân, không đo chính KPI trong Deep Profiling.
3. **Thu memory diff**: A0/A1/A2 với loaded-zone set giống nhau; xác định owner của textures/AudioClip/RenderTexture/Prefab/handles.
4. **Sửa một nguyên nhân**: ví dụ Release Addressables handle sau Unload, chia batch Prefab spawn hoặc giảm prefetch concurrency.
5. **Giữ correctness**: vẫn có collision, audio và NPC được kích hoạt khi Player tới.
6. **Chạy lại Release-like**: worst frame, P95/P99, process peak, memory return drift và các ca QA khác.

Đừng “vá” bằng cách tắt physics collider trong 1 giây để làm đẹp worst frame. Nếu người chơi có thể đi xuyên Terrain, đó là **regression chức năng** nghiêm trọng hơn một hitch đã được xác định.

## 26. Ma trận QA cho hành trình qua nhiều vùng và quay về A

| Mã | Kịch bản | Tiêu chí PASS |
| --- | --- | --- |
| W01 | Cài mới Player, chạy cold start ở A | Có bootstrap/terrain/player, khởi động đúng; cold-start metric riêng với route. |
| W02 | `A_start` và `A_return` sau settle | Cùng loaded-zone set và cùng số gameplay objects theo protocol. |
| W03 | Đi đúng A→B→C→D→C→B→A | Waypoints đủ thứ tự, camera/speed/seed/route ID không đổi. |
| W04 | Ở biên A–B và quay đầu liên tục | Streaming hysteresis không load/unload “ping-pong”. |
| W05 | Prefetch B trước khi thấy B | Không thiếu Terrain/Collider/Texture; thời điểm gameplay ready rõ. |
| W06 | C activation có 100 Collider và nhiều Prefab | Worst frame có timestamp, event marker và profiler evidence nếu vượt ngưỡng. |
| W07 | Dùng `SceneManager.LoadSceneAsync` additive | Không tự unload bootstrap; Scene A/B/C/D theo policy. |
| W08 | Scene unload khi người chơi đi xa | Async operation hoàn tất, zone set cập nhật đúng. |
| W09 | Load đang dở thì người chơi đổi hướng | Desired-state reconciliation xử lý load hoàn tất rồi unload không cần, không giữ vô hạn. |
| W10 | Nhiều request load cùng một vùng | Controller không tạo duplicate Scenes/operations trái phép. |
| W11 | Remote Addressables Scene | Unload bằng đúng Addressables handle, dependencies còn sống theo reference counts hợp lệ. |
| W12 | Shared asset giữa B/C/D | Không duplicate không chủ ý, không Release shared asset khi vùng khác còn cần. |
| W13 | Terrain tile seam và LOD transitions | Không hở địa hình, không pop-in vượt policy, collider sẵn khi Player tới. |
| W14 | Water/vegetation/reflections ở D | Không tăng GPU frame ngoài budget, đúng render quality. |
| W15 | Spawn/despawn NPC qua vùng | NPC/AI/audio/physics số lượng đúng, không event subscriptions còn treo. |
| W16 | Audio crossfade theo biên vùng | Không mất/sót AudioClip hoặc giữ source D sau khi quay về A nếu không có chủ đích. |
| W17 | VFX/Prefab pool theo vùng | Retention/pool size đúng ngân sách, không pin asset C/D trong A sau settle trái policy. |
| W18 | Worst frame >100 ms | Recorder giữ frame ms/zone/phase/elapsed/event, không chỉ FPS trung bình. |
| W19 | P95/P99 và max cùng một sample window | Percentile algorithm xác định, sample count đủ, không nhầm max với P95. |
| W20 | Pause/background/alt-tab trong benchmark | Báo invalid, không loại frame lẻ rồi coi run PASS. |
| W21 | Mảng recorder vượt `MaxSamples` | `truncated=true`, không coi route kết quả đầy đủ. |
| W22 | QA chụp Memory Profiler Snapshot khi đang đo | Gắn nhãn diagnostic, không dùng frame time bị snapshot làm KPI release. |
| W23 | Unity allocated/reserved vs OS footprint | Ghi ba số theo đúng nguồn/đơn vị, không đổi reserved thành process RAM. |
| W24 | Memory peak tại biên C–D | Bắt được peak OS trên timeline, xem có hai vùng cùng resident hay không. |
| W25 | A_return1 bộ nhớ cao | So loaded-zone set, pending ops và retained references A0→A1. |
| W26 | A_return2 tăng tiếp | So A1→A2, phân biệt cache hữu hạn và growth không giới hạn. |
| W27 | `Resources.UnloadUnusedAssets` hoặc GC được gọi theo code | Ghi rõ thời điểm/hitch, test cùng policy cho baseline và candidate. |
| W28 | Cache cold vs warm trong cùng thiết bị | Hai testcase riêng, không so candidate warm với baseline cold. |
| W29 | Remote bundle CDN mất mạng | UI báo lỗi và fallback; route benchmark có nhãn/điều kiện network tương ứng. |
| W30 | Thiếu dung lượng tải/cache | Download fail không crash hoặc làm mất tiến trình; memory/route report không giả PASS. |
| W31 | Editor vs Development vs Release-like | Dùng Developer Profiler tìm nguyên nhân, Release-like Player cho KPI. |
| W32 | Android B và iOS C/PC khác tier | Mỗi tier có baseline/budget riêng, không lấy một máy thay cho máy khác. |
| W33 | 20 phút lặp lại tuyến trên mobile | Có cửa sổ phút đầu/phút 20, thermal state nếu OS cung cấp, memory trend. |
| W34 | R16/R17 theo dữ liệu giả định | R16 đạt gate, R17 FAIL max/OS peak/drift; P95 riêng R17 PASS. |
| W35 | Final Player signed/distributed | Build/hash/quality/stream profile trùng artifact đã QA, không phát Development thay Release. |
| W36 | Một lượt thiếu số OS process peak | Evidence completeness UNVERIFIED, không điền Unity reserved vào ô còn thiếu. |

### Hồ sơ cần ghi cho mỗi kết quả

Không nên chỉ lưu một ảnh Profiler. Với một test `WORLD-ROUTE-01`, record tối thiểu:

```text
testId / routeId / routeRevision
baselineBuildId / candidateBuildId / artifactHashes
UnityEditor / RenderPipeline / scriptingBackend
platform / deviceCode / OS / graphicsAPI
buildVariant / renderScale / quality / targetFPS / VSync
terrainTileVersion / streamingPolicy / contentCatalogVersion
firstRunOrWarm / networkAndCacheState
cameraPath / movementSpeed / spawnSeed / NPCCount
waypointOrder + streamLifecycleEvents + activeZoneSet
frameSampleCount / worstFrameMs / worstFrameTimestamp / zone / phase
P50 / P95 / P99 / >budget frames / >50ms / >100ms
OSProcessPeak + memorySource + MB_or_MiB
A_start / A_return1 / A_return2 memory + settleProtocol
UnityAllocated / UnityReserved sample metrics
ProfilerTrace / MemorySnapshots / DeviceLogs
thermalState: OS value OR not available
PASS / FAIL / UNVERIFIED + owner + issue link
```

**Bảo vệ dữ liệu:** log vị trí waypoint trong Scene game giả lập, không cần tọa độ GPS thiết bị hay định danh người chơi. Không đưa token CDN, private signing keys hoặc thông tin tài khoản thật vào artifact phát hành.

## 27. Bài tập: kết luận có chấp nhận bản R17 không?

### Bối cảnh

Một nhóm Unity phát triển world-streaming cho game có bốn vùng: **A (trại), B (rừng), C (núi), D (hồ)**. Người chơi đi tuyến **A→B→C→D→C→B→A**, cùng camera và tốc độ **6 m/s** trên Android B. WorldBootstrap giữ Player/Camera/Save, mỗi vùng là một additive Scene. Nhóm lưu cả memory ở các checkpoint và event tải/dỡ, không chụp snapshot nặng trong cửa sổ worst-frame KPI.

**Ngân sách do bài quy định:**

- Worst frame của toàn tuyến **≤200 ms**.
- P95 frame interval **≤33,3 ms** (game nhắm 30 FPS).
- Peak OS process memory **≤800 MB**.
- `A_return1−A_start ≤40 MB` sau đúng protocol settle.
- `A_return2−A_return1 ≤20 MB` khi chạy vòng thứ hai.
- Scene-set ở `A_start`/`A_return` phải tương đương, gameplay/collider/AI không lỗi và **ít nhất 3 lượt hợp lệ**.

**Số liệu mô phỏng**, đều cùng OS memory source/MB:

| Điểm/metric | R16 (baseline) | R17 (candidate) |
| --- | ---: | ---: |
| A_start | 520 MB | 530 MB |
| Peak ở B | 640 MB | 675 MB |
| Peak ở C | 735 MB | 825 MB |
| Peak ở D | 780 MB | 870 MB |
| A_return1 | 545 MB | 720 MB |
| A_return2 | 550 MB | 790 MB |
| Worst frame toàn tuyến | 175 ms | 248 ms |
| P95 frame interval | 27,9 ms | 32,5 ms |
| Frames >100 ms | 2 | 8 |

Giả sử hai bản **đều có đủ 3 lượt hợp lệ**, không pause và đúng loaded-zone set khi settle. Trong một lần chẩn đoán khác (không phải KPI run), worst frame candidate xảy ra ở khu vực C, gần marker `LOAD_DONE:Zone_C`. Một kỹ sư nói “P95 vẫn dưới 33,3 nên R17 đủ nhanh”; một kỹ sư khác khẳng định “A_return tăng 190 MB chắc chắn bị leak”. Bạn phải đánh giá hai nhận định trên bằng dữ liệu.

### Câu hỏi

1. Tính ngân sách frame cho game 30 FPS và giải thích tại sao worst frame có thể xấu dù FPS trung bình đẹp.
2. So **worst frame** R16 và R17 với ngưỡng 200 ms; bản nào FAIL và vượt bao nhiêu?
3. So **P95** hai bản với 33,3 ms; tại sao R17 P95 PASS **không đủ** cho kết luận phát hành?
4. Tính OS memory peak của hai bản và mức vượt/dư ngân sách 800 MB; peak xảy ra ở vùng nào?
5. Tính drift `A_return1−A_start` và drift tăng thêm ở vòng hai cho từng bản; so giới hạn 40/20 MB.
6. Số `+190 MB` khi trở về A **đã chứng minh memory leak chưa**? Liệt kê ít nhất bốn phép kiểm cần làm trước khi kết luận.
7. Worst frame 248 ms xuất hiện gần `LOAD_DONE:Zone_C`. Có thể kết luận `LoadSceneAsync` gây ra không? Cần loại profiler/marker nào?
8. Nếu nhóm chủ động giữ AssetBundle/texture của C trong cache trên đĩa, điều đó có làm `A_return` process RAM tăng đúng bằng dung lượng bundle không? Nêu khác nhau giữa disk cache, Unity reserved và OS process footprint.
9. Giả sử người chơi quay ngược khi `LoadSceneAsync` cho D đang chờ. Vì sao một controller chỉ bỏ qua `RequestUnloadZone` lúc `inFlight` sẽ có nguy cơ giữ D không cần thiết? Hãy đề xuất cách reconcile desired-state.
10. Viết ít nhất sáu ca QA: cảnh A offline/local, biên B–C, waypoint route, worst-frame event tracing, memory A0/A1/A2 và Scene unload/Addressables handle.
11. Nếu một run thứ ba trên Android B bị background giữa đường, còn hai run hợp lệ, mức **completeness** phải là PASS, FAIL hay UNVERIFIED?
12. Đưa ra **quyết định release cho R17**, ít nhất ba việc cần làm trước khi thử mở rộng phát hành.

### Gợi ý làm bài

Sử dụng công thức:

```text
frameBudgetMs = 1000 / targetFPS
worstOverrun = observedWorstMs - allowedWorstMs
memoryHeadroom = allowedPeakMB - observedPeakMB

firstReturnDrift = A_return1 - A_start
additionalDrift = A_return2 - A_return1
```

Không đánh đồng “allocated giảm” với “OS footprint đã giảm”; kết luận phải ghi **nguồn memory và tình trạng loaded-zone set**. Khi chuyển từ tuyến R16 sang R17, route/device/quality phải giống nhau.

## 28. Tự đối chiếu bài tập

### 28.1. Khung hình và mức vượt

```text
30 FPS -> 1000 / 30 ≈ 33,33 ms/frame
Policy sử dụng P95 33,3 ms.

R16 worst: 175 ms
  còn 200 - 175 = 25 ms trước giới hạn => PASS

R17 worst: 248 ms
  vượt 248 - 200 = 48 ms => FAIL

R16 P95: 27,9 ms
  còn 33,3 - 27,9 = 5,4 ms => PASS

R17 P95: 32,5 ms
  còn 33,3 - 32,5 = 0,8 ms => PASS
```

**Kết luận:** R17 **có P95 PASS nhưng worst frame FAIL**. Nếu chỉ xem P95 hoặc FPS trung bình, nhóm sẽ bỏ qua một hitch nghiêm trọng khi tải/vào vùng.

### 28.2. Bộ nhớ peak

```text
R16 peak = 780 MB ở D
  còn 800 - 780 = 20 MB => PASS

R17 peak = 870 MB ở D
  vượt 870 - 800 = 70 MB => FAIL

Tại C candidate đã là 825 MB:
  vượt 825 - 800 = 25 MB
```

### 28.3. Return drift theo hai vòng

| Đại lượng | R16 | R17 | Gate |
| --- | ---: | ---: | --- |
| `A_return1−A_start` | 545−520 = **+25 MB** | 720−530 = **+190 MB** | ≤40 MB |
| `A_return2−A_return1` | 550−545 = **+5 MB** | 790−720 = **+70 MB** | ≤20 MB |

R16 đạt hai ngưỡng return drift; R17 vượt cả hai. **Hai vòng tăng dần là tín hiệu retention đáng điều tra**, nhưng chưa đủ để gọi một leak nếu không biết loaded-zone set, cache policy, references và allocator behavior. Có thể có retention **có chủ đích nhưng vượt ngân sách**, khi đó vẫn phải sửa policy hoặc tăng budget bằng quyết định được review.

### 28.4. Chẩn đoán và hành động

- **Check 1:** so đúng `WorldBootstrap + Zone_A (+ neighbor)` ở A0/A1/A2 và pending Scene operations = 0.
- **Check 2:** Memory Profiler diff `Texture2D`, `TerrainData`, `Mesh`, `AudioClip`, `RenderTexture`, GameObjects, NativeObjects; mở retained references.
- **Check 3:** kiểm Addressables scene/asset handles, pooled prefabs, static singletons và event subscribers còn giữ C/D.
- **Check 4:** so Unity allocated, reserved và OS process footprint trên cùng thiết bị/đơn vị, không dùng một số thay số khác.
- **Check 5:** chạy vòng 3; xem memory plateau hay tiếp tục tăng, giữ cùng route/Scene correctness.
- **Worst event:** marker gần `LOAD_DONE:Zone_C` chỉ là gợi ý. Dùng Unity Profiler Timeline, GPU tool/CPU markers, physics/collider/MonoBehaviour activation và loaded asset traces để tìm nguyên nhân.
- **Disk cache:** một bundle 100 MiB nằm trên đĩa không có nghĩa RAM tăng 100 MiB; texture/mesh decompression, references và GPU residency có thể khác.
- **Controller:** khi D load đang in-flight mà người chơi quay đầu, lưu **desired-set hiện tại**; sau khi `LOAD_DONE D`, nếu D không còn cần thì request unload, thay vì bỏ rồi giữ Scene mãi.
- **Completeness:** nếu còn hai lượt hợp lệ do background, đó là **UNVERIFIED**, không thay bằng số của Editor hoặc chọn một run thuận lợi.

### 28.5. Quyết định phát hành

**R16 đạt các gate số liệu minh họa; R17 chưa đạt và phải tạm dừng rollout.** Việc ưu tiên:

1. Tái hiện frame 248 ms, lấy Timeline/CPU/GPU markers quanh C activation và xác nhận root cause bằng test đối chứng.
2. Điều tra OS peak 870 MB ở D và A_return retention +190/+70 MB bằng Memory Profiler A0/A1/A2, handles và loaded-zone set.
3. Sửa streaming/asset ownership/prefetch policy mà không gây pop-in/collider/quest regression.
4. Chạy lại ít nhất ba lượt **Release-like Player** trên cùng Android B, kiểm cả worst frame, P95, OS memory peak, drift và correctness.

Không “cho qua” R17 chỉ vì P95 còn trong ngưỡng; khi có nhiều gate bắt buộc, **một gate FAIL đã đủ chặn release** theo chính sách này.

## 29. Các hiểu nhầm nguy hiểm trong bài đo streaming

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “FPS trung bình 57 thì không có frame nào giật.” | Một frame 248 ms vẫn có thể xuất hiện dù average FPS cao. |
| “P95 đạt thì worst frame không quan trọng.” | P95 và max trả lời hai câu hỏi khác; streaming hitch hiếm cần max/event count. |
| “Worst frame cao luôn là do LoadSceneAsync.” | Phải xem Timeline/CPU/GPU/OS, load marker chỉ gợi ý thời điểm. |
| “Max của hai cửa sổ có độ dài khác nhau so trực tiếp được.” | Max nhạy với số mẫu; khóa route/window, lưu sample counts và rerun protocol. |
| “`Time.unscaledDeltaTime` bằng GPU kernel time.” | Đó là frame interval, không tách CPU/GPU execution. |
| “Scene operation xong là texture/RAM đã giải phóng.” | Còn references, handles, GPU residency, Unity allocators và cache. |
| “`GetTotalReservedMemoryLong` là peak RAM process.” | Unity reserved khác OS footprint và graphics memory. |
| “A_return cao hơn A_start chắc chắn là leak.” | Có thể cache/allocator/retention policy; cần loaded-zone set và snapshots. |
| “A_return không tăng ở vòng 1 thì không có leak.” | Một số leak chỉ xuất hiện qua nhiều vòng hoặc tải asset cụ thể. |
| “Cache AssetBundle trên đĩa bằng RAM đang dùng.” | Cache disk và loaded asset memory là hai metric khác. |
| “Chạy `GC.Collect` trước khi chụp là quy trình chuẩn.” | Ép GC có thể đổi performance; cần protocol và lưu trước/sau khi can thiệp. |
| “Cứ unload sát biên thì RAM sẽ thấp nhất mà không hại gameplay.” | Có thể gây thrashing/reload hitches, collider/pop-in và download lặp. |
| “Prefetch sớm luôn tốt hơn.” | Có thể giảm hitch nhưng đẩy peak memory và IO concurrency vượt budget. |
| “Addressables Scene unload bằng SceneManager là đủ.” | Phải quản lý Addressables operation handles/ref-count theo contract. |
| “CPU P95 + GPU P95 bằng frame P95.” | Pipeline và percentiles khác frame; không cộng đơn giản. |
| “Mở Memory Profiler giữa run mà worst frame không đổi.” | Snapshot có overhead; cần diagnostic run riêng. |
| “Đứng yên ở A đo FPS đủ cho world streaming.” | Cần di chuyển, preload, activate, unload và quay về trong cùng session. |
| “Quay về A rồi xuất report ngay đã là settle.” | Chỉ đo sau pending operations = 0 và loaded-zone set đúng, settle theo protocol. |
| “Một thiết bị PASS nghĩa cả Android/iOS PASS.” | Cần baseline/device tiers/OS riêng theo phạm vi hỗ trợ. |
| “Thiếu test device lab có thể điền số Editor.” | Thiếu bằng chứng là UNVERIFIED; không thay KPI Player bằng Editor. |

## 30. Checklist trước khi bàn giao bản đồ streaming

| Hạng mục | Điều kiện hoàn thành |
| --- | --- |
| **Tuyến test** | A→B→C→D→C→B→A rõ waypoint/order, camera/speed/seed đúng. |
| **Mốc đo** | A_start, load/unload request/done, zone-ready, D turn, A_return có timestamp. |
| **Frame budget** | Target FPS/VSync, max/P95/P99, hitch counts và sample window nhất quán. |
| **Worst frame context** | Có frame index, time, zone/phase và marker gần nhất; profiler dùng để tìm nguyên nhân. |
| **Build equivalence** | Baseline/candidate cùng Unity/RenderPipeline/quality/graphics API/backend hoặc có giải thích. |
| **Device equivalence** | Mã máy/OS/refresh/resolution/thermal status khi có, không so chéo tùy tiện. |
| **Cold/warm** | Ghi trạng thái cache và phân riêng cold startup, first-load, same-session return. |
| **Scene/Addressables lifecycle** | Load/Unload đúng API, kiểm handle ownership và pending operations. |
| **Loaded-zone set** | A_start/A_return tương đương theo retention contract. |
| **Memory metrics** | OS process peak, Unity allocated/reserved, managed/native/GPU/cache không bị đánh đồng. |
| **Return drift** | A0/A1/A2 sau settle cùng điều kiện, có ngưỡng và nguồn đo rõ. |
| **Leak diagnosis** | Có snapshot diff và reference path trước khi khẳng định nguyên nhân. |
| **Terrain correctness** | Collider, seams, LOD, vegetation, shadows, audio, NPC không missing/pop-in. |
| **Performance bottleneck** | CPU/GPU/physics/IO/GC được xác nhận bằng diagnostic trace, không chỉ suy từ marker. |
| **Streaming policy** | Prefetch, unload hysteresis, concurrency, retry/cancel-intent được chốt và đo. |
| **Phép đo không bị nhiễu** | Không Deep Profile trong KPI run, không log/sort mỗi frame. |
| **Bộ nhớ kiểm theo nhiều vòng** | Không kết luận từ một snapshot đơn lẻ; có kiểm plateau/growth. |
| **Bằng chứng release** | Ít nhất ba runs hợp lệ, OS memory source, Player artifact/hash và QA logs. |
| **Điều kiện phát hành** | Worst-frame, P95, memory peak, drift và correctness đều đạt; thiếu = UNVERIFIED. |

**Ghi nhớ:** khi chơi game Unity có Terrain và world streaming, **khung hình chậm nhất** thường xuất hiện trong một sự kiện hiếm như kích hoạt Scene, khởi tạo physics hoặc upload tài nguyên — rất dễ bị che bởi FPS trung bình và P95. Cần đo trên **Player thiết bị đích** trong một tuyến có thể lặp lại, ghi max frame với timestamp/zone/event, rồi đo **OS peak memory** suốt đường đi và **memory return drift tại A sau khi dỡ vùng, settle**. Đừng gọi mọi bộ nhớ chưa giảm là leak: hãy so loaded-zone set, Unity allocated/reserved, Memory Profiler snapshots và owner của Addressables/Prefab/Audio. Một bản chỉ thực sự sẵn sàng phát hành khi **cả worst hitch, peak memory, memory retention và tính đúng của gameplay** đều vượt qua các cổng kiểm chứng đã đặt ra.
