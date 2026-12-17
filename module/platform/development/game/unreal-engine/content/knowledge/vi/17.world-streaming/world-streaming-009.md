# Kiểm thử dịch chuyển nhanh, tải nền và giới hạn bộ nhớ của thế giới lớn

Trong một trò chơi Unreal Engine có bản đồ rộng, việc người chơi đến được tọa độ đích mới chỉ là một phần của dịch chuyển nhanh (*fast travel*). Hệ thống còn phải nạp đủ khu vực cần thiết, giữ va chạm và đối tượng gameplay ở trạng thái hợp lệ, tiếp tục duy trì tốc độ khung hình và giải phóng dữ liệu không còn dùng đến. Một lần dịch chuyển có thể “thành công” về mặt tọa độ nhưng vẫn thất bại khi nhân vật rơi qua nền, công trình xuất hiện muộn, hình ảnh đứng trong vài giây hoặc bộ nhớ tăng dần sau nhiều lượt di chuyển.

Bài học này tập trung vào **thiết kế và thực hiện kiểm thử** cho thế giới lớn bằng Unreal Engine, nơi có thể kết hợp **World Partition, Actor, Component, Gameplay Framework, HLOD, Data Layers, texture streaming** và hệ thống hiệu ứng/hoạt ảnh. Các nguyên tắc cũng áp dụng cho bản đồ dùng Level Streaming truyền thống, nhưng cách xác định vùng đang tải và cơ chế kích hoạt sẽ khác nhau.

## 1. Mục tiêu học tập và tình huống

Sau bài học, bạn có thể:

1. Phân biệt tải ô thế giới, tải tài nguyên và trạng thái khu vực đã **sẵn sàng cho gameplay**.
2. Xây dựng luồng fast travel có giai đoạn tải trước, kiểm tra điều kiện sẵn sàng, giới hạn thời gian chờ và phục hồi khi lỗi.
3. Thiết kế ma trận thử nghiệm cho các vị trí xa/gần, lần đến đầu/đến lại, ranh giới ô, tầng cao và các vòng di chuyển lặp.
4. Đo thời gian chuyển vùng, độ giật khung hình, mức sử dụng RAM/VRAM và dấu hiệu bộ nhớ không được thu hồi.
5. Đọc kết quả kiểm thử để phân biệt lỗi streaming, tải đồng bộ, khối lượng Actor, texture pool và lỗi vòng đời tham chiếu.

**Tình huống xuyên suốt (dữ liệu giả định cho bài tập):**

Một đội phát triển trò chơi phiêu lưu thế giới mở có bản đồ **16 × 16 km**, dùng World Partition và HLOD. Người chơi có thể chạy xe trong thế giới, dịch chuyển từ trạm trung tâm đến thành phố, khu rừng và hầm ngầm. Bản đồ chứa Landscape, các Actor tương tác, Niagara, hoạt ảnh nhân vật, texture độ phân giải cao và một số Data Layer điều khiển trạng thái nhiệm vụ. Mục tiêu phát hành đang xét là **PC cấu hình chuẩn thử nghiệm** với 16 GiB RAM, GPU có 8 GiB VRAM và ổ SSD; đội còn phải kiểm tra riêng trên mọi cấu hình/nền tảng đích khác.

Đội đưa ra **ngân sách thử nghiệm minh họa** sau; đây là tiêu chí do dự án đặt ra, **không phải giới hạn mặc định của Unreal Engine**:

| Chỉ số | Ngưỡng minh họa | Cách hiểu |
|---|---:|---|
| Thời gian fast travel, p95 | ≤ 4,0 giây | Từ lệnh xác nhận đến lúc người chơi được điều khiển ở đích, đo tối thiểu 20 lượt cho mỗi nhóm tình huống |
| Thời gian khung hình p95 khi đang điều khiển | ≤ 22 ms | Đo trong cửa sổ 10 giây sau khi trả quyền điều khiển |
| Hitch lớn khi đang điều khiển | Không có frame > 100 ms | Ghi lại cả thời điểm và nguyên nhân, không chỉ FPS trung bình |
| RAM tiến trình khi ổn định | ≤ 5,0 GiB | Lấy sau 30 giây đứng tại vùng đích, theo cùng một phép đo cho mọi lượt |
| RAM tiến trình đỉnh khi chuyển vùng | ≤ 5,8 GiB | Ghi đỉnh trong toàn bộ chu trình, bao gồm thời gian hai vùng cùng tồn tại |
| Bộ nhớ GPU chuyên dụng do tiến trình dùng | ≤ 6,5 GiB | Đối chiếu công cụ đo của hệ điều hành/GPU; cách báo cáo tùy nền tảng |
| Texture streaming pool | Trong ngân sách 1,5 GiB đã cấu hình | Không đồng nghĩa với tổng VRAM |
| Tính đúng của khu vực đích | 100% bài kiểm tra đạt | Nhân vật không rơi xuyên nền; va chạm và thành phần gameplay bắt buộc sẵn sàng |

Các ngưỡng cần được hiệu chỉnh bằng thiết bị đích, đồ họa mục tiêu và mục tiêu FPS thực tế. RAM tiến trình, tổng cấp phát của Unreal, bộ nhớ texture và VRAM là **những đại lượng khác nhau**; không cộng trực tiếp chúng với nhau.

## 2. Hiểu đúng những gì đang được streaming

### 2.1. World Partition và các tầng dữ liệu

Trong một thế giới World Partition, bản đồ được tổ chức thành các vùng/cell phục vụ streaming. **Streaming Source** (ví dụ nguồn gắn với người chơi hoặc một `WorldPartitionStreamingSourceComponent` tại đích) góp phần quyết định nội dung không gian nào được yêu cầu nạp. **Runtime Grid** quy định cách các vùng được quản lý theo cấu hình dự án; kích thước cell và phạm vi nạp ảnh hưởng đến lượng Actor, độ trễ I/O và bộ nhớ.

- **Actor/Component:** Actor có thể được nạp nhưng các Component, tài nguyên liên quan, khởi tạo gameplay hoặc va chạm vẫn cần thêm công việc. Hãy xác minh thực tế tại đích.
- **HLOD:** Biểu diễn gộp hoặc giảm chi tiết cho nội dung xa. Lỗi chuyển tiếp HLOD có thể tạo ra vật thể “bật lên”, hình học trùng hoặc khoảng trống khi thay đổi khoảng cách.
- **Data Layers:** Có thể thay đổi tập Actor được kích hoạt theo nhiệm vụ, thời gian hoặc trạng thái thế giới. Một khu vực đạt yêu cầu ở một trạng thái Data Layer chưa chắc đạt ở trạng thái khác.
- **Texture streaming:** Điều khiển mức mip được cư trú trong texture pool. `stat streaming` hỗ trợ theo dõi luồng này nhưng **không thể thay thế** việc đo toàn bộ World Partition hay tổng bộ nhớ GPU.
- **Tài nguyên không gian và phi không gian:** Các Actor được đặt luôn tải hoặc các đối tượng bị tham chiếu lâu dài có thể làm dữ liệu ở vùng cũ tiếp tục tồn tại ngay cả khi người chơi đã rời đi.

Trạng thái “cell đã được yêu cầu”, “cell đã nạp”, “Actor đã khởi tạo”, “texture đã đạt chất lượng tối thiểu” và “người chơi có thể điều khiển an toàn” **không giống nhau**. Thiết kế kiểm thử phải tách các mốc đó.

### 2.2. Khi nào có thể coi đích đã sẵn sàng?

Đối với điểm dịch chuyển cạnh một công trình có nền và NPC, định nghĩa *ready* tối thiểu có thể gồm:

1. Vùng gần tọa độ đích đã được yêu cầu nạp bằng streaming source tại đích và báo hoàn thành theo API/cơ chế streaming được cấu hình.
2. Bề mặt đặt nhân vật có va chạm hợp lệ; kiểm tra bằng truy vấn va chạm hoặc điểm spawn do designer xác nhận.
3. Những Actor gameplay bắt buộc (chẳng hạn cửa tương tác, checkpoint hoặc NPC thiết yếu) đã hiện diện và khởi tạo.
4. Data Layer phải bật cho trạng thái nhiệm vụ hiện tại đã ở trạng thái phù hợp.
5. Khung hình, texture và HLOD đủ ổn định để trả quyền điều khiển mà không có hiện tượng hình học thiếu rõ rệt.

Không nên đợi **mọi texture trong cả bản đồ đạt mip tối đa** hoặc mọi vùng trên thế giới nạp xong; điều đó làm mất ý nghĩa streaming. Hãy định nghĩa chất lượng tối thiểu của **vùng người chơi sắp nhìn thấy**. Tên node Blueprint/API cung cấp tín hiệu hoàn tất streaming có thể khác giữa phiên bản Unreal Engine và cách đội cấu hình World Partition; cần kiểm tra theo bản engine đang sử dụng.

### 2.3. Phân biệt hai kiểu chuyển cảnh

**Dịch chuyển trong cùng World:** Thay đổi vị trí Pawn/Character trong bản đồ World Partition đang chạy. Cần chuẩn bị streaming source ở vị trí mới để dữ liệu đích không đến quá muộn.

**Chuyển sang World/Map khác:** Có thể dùng luồng `OpenLevel`, travel của Gameplay Framework hoặc một cơ chế loading screen riêng. Đây là quá trình tạo/chuyển World khác, có vòng đời tải và ngân sách khác. Không dùng số liệu của `OpenLevel` để kết luận một tuyến fast travel trong cùng World Partition đã đạt yêu cầu.

## 3. Thiết kế luồng dịch chuyển có thể kiểm thử

Một fast travel vững chắc nên có **trạng thái rõ ràng**, quan sát được, và cách xử lý khi chờ quá lâu:

```mermaid
flowchart TD
    A[Người chơi chọn điểm đích] --> B[Khóa thao tác và bắt đầu che màn hình]
    B --> C[Tạo hoặc di chuyển Streaming Source tới đích]
    C --> D{Vùng đích và gameplay đã sẵn sàng?}
    D -->|Chưa, còn trong timeout| D
    D -->|Có| E[Kiểm tra vị trí đặt nhân vật và dịch chuyển]
    E --> F[Kiểm tra va chạm, camera, trạng thái nhân vật]
    F --> G[Bỏ che màn hình và trả quyền điều khiển]
    D -->|Hết thời gian hoặc lỗi| H[Hủy hoặc khôi phục an toàn, ghi log]
    G --> I[Thu hồi nguồn tải tạm và đo hồi phục bộ nhớ]
    H --> I
```

**Các quyết định quan trọng trong triển khai:**

- Khi người chơi còn ở điểm A, tạo **nguồn streaming tạm ở điểm B** để yêu cầu nội dung đích; giữ A hợp lệ đến khi chuyển thành công.
- Che chuyển cảnh bằng UI/fade, nhưng vẫn ghi thời gian chờ; fade không làm tải chậm biến mất.
- Kiểm tra điều kiện tải hoàn tất và điều kiện gameplay **bằng tín hiệu/trạng thái**. Tránh một `Delay(2.0)` cố định vì hai giây có thể quá lâu trên máy mạnh và quá ngắn trên máy yếu.
- Dùng **timeout có xử lý lỗi**: nếu đích không sẵn sàng, thông báo phù hợp, giữ/khôi phục vị trí an toàn và dọn streaming source tạm. Nếu người chơi hủy hoặc chọn điểm khác, hủy yêu cầu cũ.
- Chỉ trả quyền điều khiển sau khi vị trí, va chạm, camera và trạng thái Pawn hợp lệ. Nếu có network multiplayer, xác nhận vị trí trên **server** và xử lý đồng bộ client theo kiến trúc dự án.
- Khi đã dịch chuyển, dọn nguồn tạm đúng thời điểm; nguồn của người chơi sẽ giữ khu vực mới. Nếu quên dọn, các vùng không còn cần thiết có thể tiếp tục được giữ trong bộ nhớ.

**Phác thảo Blueprint (mô tả logic, không coi là tên node chính xác cho mọi phiên bản):**

```text
Event RequestFastTravel(Target)
  -> nếu đang Travel: từ chối hoặc hủy yêu cầu trước theo quy tắc game
  -> ghi mốc TravelBegin; disable input; fade out
  -> đặt StreamingSource tạm tại Target, bật nguồn
  -> Timer kiểm tra:
       StreamingReady(Target) AND RequiredGameplayReady(Target)
       -> validate safe spawn
       -> teleport Pawn trên authority phù hợp
       -> validate collision/camera
       -> fade in; enable input; ghi TravelEnd
       -> tắt/thu hồi StreamingSource tạm
       -> đo trạng thái sau 10 s và 30 s
     Timeout / Cancel / Error
       -> phục hồi vị trí và trạng thái điều khiển an toàn
       -> tắt/thu hồi StreamingSource tạm; ghi TravelFail
```

Nếu triển khai trong C++, có thể đặt log thời gian độc lập với cơ chế quyết định *ready*. Đoạn sau là **phần đo đạc bên trong một lớp quản lý do dự án tự định nghĩa**, không phải một lớp Unreal hoàn chỉnh:

```cpp
// Trong lớp theo dõi do dự án định nghĩa.
// CurrentTarget và StartedAtSeconds là thành viên của lớp.
void UFastTravelProbe::BeginTravel(const FName TargetId)
{
    CurrentTarget = TargetId;
    StartedAtSeconds = FPlatformTime::Seconds();

    UE_LOG(LogTemp, Display, TEXT("FT_BEGIN Target=%s"),
        *CurrentTarget.ToString());
}

void UFastTravelProbe::MarkPlayable()
{
    const double ElapsedMs =
        (FPlatformTime::Seconds() - StartedAtSeconds) * 1000.0;

    UE_LOG(LogTemp, Display, TEXT("FT_PLAYABLE Target=%s ElapsedMs=%.1f"),
        *CurrentTarget.ToString(), ElapsedMs);
}
```

Trong phiên bản thực tế, log thêm `runId`, build, cấu hình, vị trí nguồn/đích, loại tuyến, thời gian timeout và lý do thất bại. Chỉ gọi `MarkPlayable` khi **đã trả quyền điều khiển và thỏa điều kiện sẵn sàng**; gọi sớm khi hết fade nhưng thiếu va chạm sẽ làm kết quả đẹp giả tạo.

## 4. Đặt phép đo và môi trường đúng trước khi chạy

### 4.1. Cố định điều kiện đo

Ưu tiên bản **packaged Development** cho các vòng profiling vì hành vi editor/PIE có thể bao gồm chi phí của editor, cache và cấu hình không giống sản phẩm. Sau khi xử lý lỗi, chạy kiểm chứng thêm trên build phát hành và các nền tảng đích. Một số lệnh debug/profiler không khả dụng trong Shipping; chuẩn bị cơ chế telemetry tương ứng.

Mỗi báo cáo phải ghi:

| Nhóm | Cần cố định hoặc ghi nhận |
|---|---|
| Phần mềm | Phiên bản Unreal Engine; commit/build; cấu hình đồ họa và scalability; tính năng World Partition/HLOD/Data Layer đã bật |
| Thiết bị | CPU, RAM, GPU/VRAM, loại ổ đĩa, độ phân giải, chế độ nguồn, nhiệt độ/throttling nếu có |
| Kịch bản | Vị trí đầu/đích; phương thức di chuyển; trạng thái Data Layer; mật độ Actor; số lần đã thăm vùng |
| Trạng thái tải | Lượt đầu sau khởi chạy tiến trình hoặc lượt quay lại; thời gian ổn định trước thử nghiệm; công việc nền khác |
| Dữ liệu thu | Dấu mốc bắt đầu/kết thúc, frame-time trace, peak/steady RAM, texture pool, GPU memory, kết quả đúng/sai |

**“Lượt đầu sau khởi động tiến trình” không đồng nghĩa I/O lạnh tuyệt đối**: hệ điều hành có thể còn file cache. Nếu muốn so sánh lạnh/ấm, mô tả cách chuẩn bị và giữ phương pháp giống nhau; tránh tuyên bố đã xóa OS cache khi chưa thực hiện được.

### 4.2. Bộ công cụ quan sát

Trong quá trình đo, có thể sử dụng các công cụ sau tùy phiên bản engine, nền tảng và cấu hình trace:

| Công cụ/lệnh | Đo hoặc kiểm tra được | Giới hạn cần nhớ |
|---|---|---|
| `stat unit`, `stat fps` | Frame time game/render/GPU và FPS | FPS trung bình dễ che các frame bị giật; cần phân bố frame time |
| **Unreal Insights** | Dòng thời gian CPU, frame, tải asset/file I/O và các vùng xử lý khi có trace phù hợp | Phải bật kênh trace cần thiết; overhead/cấu hình thay đổi theo phiên bản |
| **Memory Insights**, LLM khi cấu hình | Phân loại cấp phát CPU và biến động bộ nhớ theo thời gian/tag | Không mặc nhiên là toàn bộ VRAM hoặc Working Set của hệ điều hành |
| `stat memory`, `memreport -full` | Snapshot và báo cáo nhóm bộ nhớ/cấp phát | Nội dung phụ thuộc platform/build; cần so nhiều mốc |
| `stat streaming` | Áp lực texture streaming, pool và mip | Không phải thống kê tổng World Partition |
| `stat rhi` | Một số thống kê tài nguyên đồ họa/RHI | Không phải phép đo tổng VRAM đáng tin trên mọi hệ |
| Hiển thị debug World Partition / Runtime Hash | Xem nguồn streaming và trạng thái vùng theo tính năng debug của phiên bản đang dùng | Tên console command và hình thức trực quan có thể thay đổi |
| Bộ đếm tiến trình của OS/GPU | RAM cư trú, bộ nhớ commit, GPU memory theo tiến trình | Phải ghi rõ đại lượng; không đánh đồng các bộ đếm |

Cần đặc biệt phân biệt:

- **Working Set/RSS:** bộ nhớ vật lý tiến trình đang cư trú theo cách báo cáo của OS.
- **Private Bytes/Committed memory:** phần cấp phát/commit riêng; không nhất thiết bằng RAM vật lý đang cư trú.
- **Peak:** mức cao nhất trong cả quá trình, kể cả giai đoạn A và B cùng được giữ.
- **Steady state:** mức sau một khoảng đủ để các tải nền và giải phóng không còn làm số liệu biến động lớn.
- **Texture pool:** một phần ngân sách cấp cho texture streaming, không đại diện cho mọi tài nguyên đồ họa.

Có thể dùng marker ghi log hoặc bookmark trace ở các mốc để đối chiếu CPU/I/O với tăng bộ nhớ. Không ép chạy garbage collection hoặc flush streaming giữa các bước đo nếu gameplay thật không làm vậy; các lệnh ấy thay đổi hiện tượng cần khảo sát.

### 4.3. Các mốc cần chụp trong một lượt

| Mốc | Khi nào | Ghi gì |
|---|---|---|
| T0 | Đứng yên tại A trong 20–30 giây | RAM/GPU nền, trạng thái nguồn streaming, frame time |
| T1 | Xác nhận fast travel | Timestamp; tên A/B; Data Layer; runId |
| T2 | Streaming của B và yêu cầu gameplay đạt *ready* | Thời gian tải, tài nguyên còn thiếu, tình trạng source |
| T3 | Pawn ở B và trả quyền điều khiển | Tổng thời gian travel, lỗi collision/camera, ảnh chụp |
| T4 | Đứng/chạy thử ở B trong 10 giây | p95/p99 frame time, hitch, streaming texture |
| T5 | B ổn định sau 30 giây | RAM/VRAM ổn định, trạng thái vùng A còn giữ hay không |
| T6 | Quay lại A hoặc đến C, rồi lặp | Độ trôi bộ nhớ, thời gian và tính đúng qua chu trình |

Không chốt kết quả chỉ ở T3. Nhiều lỗi xuất hiện sau vài giây: texture mờ rồi đổi mip, animation/AI khởi chạy muộn, vùng cũ không được giải phóng hoặc frame-time spike ngay khi trả quyền điều khiển.

## 5. Ma trận kiểm thử bao phủ các tình huống nguy hiểm

Mỗi trường hợp dưới đây nên chạy nhiều lượt và ghi cả **trải nghiệm quan sát được** lẫn số đo. Những tọa độ cụ thể do nhóm thiết kế level cung cấp để bảo đảm có điểm spawn hợp lệ.

| ID | Tình huống | Vấn đề muốn phát hiện | Tiêu chí quan sát |
|---|---|---|---|
| FT-01 | Di chuyển trong phạm vi gần, khi cả hai vùng đã nạp | Quá trình chờ thừa, lỗi điều khiển/camera | Chuyển vị trí đúng, không treo input |
| FT-02 | Từ trung tâm đến thành phố rất xa, lần đầu đến | I/O, nạp Actor/Component và texture chậm | Đích có va chạm và gameplay sẵn sàng trước T3 |
| FT-03 | Lặp lại tuyến FT-02 sau khi đã thăm | Khác biệt cache và nội dung bị giữ lại | So sánh thời gian, bộ nhớ với FT-02 |
| FT-04 | A ↔ B liên tiếp 20–30 vòng | Bộ nhớ tăng dần, source tạm không được dọn | RAM ổn định theo vòng; không tăng số vùng giữ vô lý |
| FT-05 | Điểm đích sát ranh giới cell/runtime grid | Nạp thiếu hàng xóm, lộ mép HLOD, mất va chạm | Đi và xoay camera qua ranh giới an toàn |
| FT-06 | Điểm đích giữa đô thị nhiều Actor, Niagara và Skeletal Mesh | Spike ở BeginPlay, khởi tạo vật lý/VFX/animation | Không hitch vượt ngưỡng khi mở điều khiển |
| FT-07 | Khu vực đổi Data Layer theo nhiệm vụ | Actor trạng thái sai, vùng bị giữ sau đổi layer | Đúng phiên bản thế giới và giải phóng layer cũ |
| FT-08 | Đích hầm ngầm hoặc nhiều tầng theo trục Z | Đặt nhân vật sai độ cao, trace va chạm chọn nhầm mặt | Spawn đúng tầng, không rơi/kẹt |
| FT-09 | Hạn chế tài nguyên thử nghiệm hoặc ổ đĩa chậm hơn | Timeout, texture pool vượt mức, tải bất ổn | Có phục hồi lỗi, không để Pawn trong vùng trống |
| FT-10 | Hủy/đổi điểm đích khi đang tải | Hai request chồng nhau, rò nguồn streaming | Request cũ được hủy/đánh dấu hết hiệu lực |
| FT-11 | Di chuyển bằng xe tốc độ cao qua vùng chưa được ghé | Tải nền không kịp camera/va chạm | Không xuất hiện vùng trống, vật cản nạp quá muộn |
| FT-12 | Quay camera 180°, bay cao rồi trở xuống gần ranh giới | HLOD/texture chuyển trạng thái bất thường | Không có hình học mất, chồng, hoặc mip tụt kéo dài |

Nếu trò chơi có **multiplayer**, bổ sung ca riêng: server xác nhận dịch chuyển; client xa điểm đích ở điều kiện mạng có độ trễ; kiểm tra quyền sở hữu Pawn, replication, streaming phía client và khả năng tương tác sau khi đến. Trò chơi single-player không cần giả lập một kiến trúc mạng không tồn tại.

Nên chạy FT-02, FT-04, FT-05, FT-06, FT-07 và FT-11 trong cảnh có tải nặng thực tế. Chỉ thử trên khu vực trống cho ra kết quả đẹp nhưng không đại diện cho bản đồ sẽ phát hành.

## 6. Tải nền: tìm hiện tượng giật trước khi người chơi nhận ra

Fast travel là trường hợp cực đoan, nhưng **streaming lúc di chuyển bình thường** mới lặp lại nhiều nhất. Dùng một tuyến xe chạy qua đồng bằng, thành phố và rừng, hoặc tuyến bay/di chuyển nhanh đúng với khả năng gameplay.

Các điểm cần đánh dấu trên Unreal Insights:

1. Lúc nguồn streaming bắt đầu yêu cầu vùng mới.
2. Lúc công việc I/O và giải nén tăng; lúc nhiều Actor/Component khởi tạo.
3. Lúc game thread hoặc render thread có frame-time spike.
4. Lúc HLOD chuyển sang hình học chi tiết, texture mip tăng, collision và navigation trở nên hữu dụng.
5. Lúc vùng sau lưng người chơi giảm tải; so tốc độ thu hồi bộ nhớ với tốc độ nạp vùng phía trước.

Ví dụ: một frame mất **145 ms** khi xe vào thành phố. Trace cho thấy game thread đang thực hiện hàng loạt thao tác khởi tạo Actor trong khi texture pool vẫn dưới ngân sách. Việc tăng texture pool khó có thể giải quyết gốc vấn đề; hướng phân tích ưu tiên là khối lượng Actor, chuỗi `BeginPlay`, tham chiếu dẫn đến tải đồng bộ và phân bố công việc giữa các frame.

Ngược lại, nếu hình học đã xuất hiện ổn định nhưng vật liệu rất mờ trong nhiều giây và `stat streaming` cho thấy pool chịu áp lực lớn, hãy xem texture budget, độ phân giải/mip yêu cầu, mật độ texture và khoảng cách quan sát. Không mặc định cứ tăng `r.Streaming.PoolSize` là đúng: giới hạn VRAM của máy mục tiêu có thể khiến việc tăng pool gây giật hoặc áp lực bộ nhớ lớn hơn.

### Tác nhân làm sai kết quả

- **Editor/PIE:** cache và tài nguyên editor có thể khiến thời gian/định mức khác packaged build.
- **Shader/PSO compilation:** lần đầu dùng vật liệu hoặc hiệu ứng có thể giật vì pipeline chưa được chuẩn bị; cần nhận diện riêng với I/O World Partition.
- **Chạy công cụ ghi trace:** trace và số liệu chi tiết cũng có overhead; dùng cùng cấu hình cho nhóm đối chứng.
- **Định vị không hợp lệ:** dịch chuyển xuyên vào địa hình hoặc sang tầng khác là lỗi spawn/logic, không mặc định là streaming.
- **Flush/đợi vô hạn:** ép nạp toàn bộ hoặc chờ “mọi thứ” có thể làm hình ảnh trông đúng nhưng thời gian chờ và sử dụng bộ nhớ vượt ngân sách.

## 7. Kiểm thử giới hạn bộ nhớ và chu kỳ giải phóng

### 7.1. Đo ba giai đoạn bộ nhớ, không chỉ một con số

Khi A đang ở RAM, tải thêm B có thể khiến bộ nhớ **tạm tăng**. Đây không đương nhiên là rò rỉ. Để hiểu đúng:

- **Trước khi đi (T0):** số liệu nền của A.
- **Trong chuyển vùng (T1–T3):** đỉnh bộ nhớ, thời gian A/B cùng tồn tại, hạng mục phát sinh cấp phát.
- **Sau khi ổn định (T5):** xem A đã được phép unload chưa, streaming source tạm đã tắt chưa, bộ nhớ có tiến về mức hợp lý của B hay không.

Sau đó chạy vòng `A → B → A` nhiều lần. Ở các mốc tương đương (cùng vị trí, camera, Data Layer và sau cùng thời gian ổn định), so **xu hướng** thay vì đòi số byte khớp tuyệt đối: cache, allocator, pooling và cách OS giữ trang có thể khiến đường biểu diễn không trở lại đúng giá trị đầu.

Ví dụ bảng số liệu **giả định** với ngân sách RAM ổn định 5,0 GiB:

| Thời điểm đo tại A (sau 30 giây) | RAM tiến trình |
|---|---:|
| Trước vòng 1 | 3,75 GiB |
| Sau vòng 5 | 3,83 GiB |
| Sau vòng 10 | 3,96 GiB |
| Sau vòng 20 | 4,31 GiB |
| Sau vòng 30 | 4,62 GiB |

Độ tăng **0,87 GiB** sau 30 vòng là dấu hiệu cần điều tra, dù chưa vượt 5,0 GiB. Nó **chưa đủ để kết luận có memory leak**: phải đối chiếu số vùng còn active, trace allocation, tham chiếu Actor, tài nguyên VFX, allocator/cache và cách đo của hệ điều hành. Nếu mỗi vòng tăng thêm một tập Actor/vùng có tham chiếu không bao giờ giải phóng, bằng chứng về giữ tài nguyên sai sẽ mạnh hơn nhiều.

### 7.2. Nhóm nguyên nhân và phép xác nhận

| Hiện tượng | Giả thuyết cần kiểm tra | Bước điều tra hữu ích |
|---|---|---|
| RAM tăng mỗi lượt A ↔ B | Streaming source tạm tồn tại; Actor/asset bị giữ bởi tham chiếu; Data Layer không hạ | Kiểm tra nguồn và vùng active; so allocation/tag và danh sách đối tượng theo từng mốc |
| Chỉ peak tăng khi sang B, sau đó hạ | Hai vùng cùng nạp, bình thường nhưng vượt peak budget | Xem phạm vi nạp, thời điểm release, HLOD và mức trùng tạm |
| Texture mờ hoặc thay mip liên tục | Texture pool thrashing, yêu cầu mip lớn, quá nhiều vật liệu độ phân giải cao | `stat streaming`, vị trí camera, texture budget và độ nét theo thời gian |
| GPU memory tăng qua mỗi lượt | Tài nguyên render, render target, Niagara, virtual texture hoặc streaming chưa giải phóng | Đối chiếu GPU capture/công cụ nền tảng, Memory Insights và vòng đời asset |
| FPS tụt khi bước vào vùng mới | Nạp đồng bộ, khởi tạo Actor/Component, physics, animation, Niagara, PSO | Xem CPU/GPU/file I/O trace tại frame lỗi |
| Spawn rơi xuyên nền | Sai điều kiện ready, collision chưa nạp, sai tầng Z hoặc điểm spawn | Trace bề mặt, log trạng thái collision và World Partition tại T2/T3 |
| HLOD “bật” hoặc trùng hình | Transition/HLOD được xây chưa phù hợp hoặc vùng chi tiết nạp muộn | Kiểm tra HLOD build, phạm vi nạp và vị trí chuyển LOD |

Với nghi vấn rò rỉ, ưu tiên một test **lặp đủ lâu và có thể tái hiện**. Không chủ động gọi garbage collection sau mỗi lần di chuyển chỉ để làm đường RAM đẹp hơn. Có thể chạy **một thí nghiệm đối chứng có ghi rõ GC thủ công** sau khi thu xong dữ liệu gameplay thực, để phân biệt tài nguyên có thể thu hồi với tài nguyên đang được giữ bởi tham chiếu.

## 8. Phân tích một lượt thất bại mẫu

Giả sử đội chạy **FT-02** 20 lần từ trạm trung tâm sang thành phố trên máy chuẩn. Các giá trị dưới đây **đều là số liệu minh họa**, không phải benchmark Unreal Engine:

| Chỉ số | Kết quả | So với tiêu chí |
|---|---:|---|
| Thời gian travel p95 | 5,7 giây | **Không đạt** (≤ 4,0 s) |
| RAM peak | 5,4 GiB | Đạt (≤ 5,8 GiB) |
| RAM ổn định tại B | 4,6 GiB | Đạt (≤ 5,0 GiB) |
| Frame time p95 sau T3 | 21 ms | Đạt (≤ 22 ms) |
| Frame lớn nhất sau T3 | 132 ms | **Không đạt** (≤ 100 ms) |
| Tính đúng | 2/20 lần chạm nền trước khi collision sẵn sàng | **Không đạt** (yêu cầu 100%) |

Trace cho thấy mốc T2 của hệ thống hiện tại chỉ đánh dấu “streaming request đã hoàn tất”, còn va chạm ở một Actor nền đặc biệt được chuẩn bị muộn. Ngoài ra, frame 132 ms trùng lúc khởi tạo một nhóm Actor tương tác. Thứ tự xử lý hợp lý:

1. **Sửa điều kiện ready và spawn an toàn trước:** yêu cầu collision hợp lệ và Actor gameplay tối thiểu trước T3. Đây là lỗi tính đúng, có thể làm nhân vật rơi.
2. **Đo lại để định vị 5,7 giây:** phân tách thời gian tải cell/asset, khởi tạo Actor, kiểm tra va chạm và chờ UI. Tránh giảm thời gian bằng cách bỏ kiểm tra an toàn.
3. **Định vị frame 132 ms:** dùng trace xác định hàm/nhóm Actor gây tải, rồi giảm hoặc chia nhỏ công việc khởi tạo cần thiết.
4. **Kiểm tra hồi quy FT-04, FT-05 và FT-07:** nguồn tải trước và trạng thái Data Layer có thể ảnh hưởng đến bộ nhớ và ranh giới cell khi sửa luồng.

Kết luận của ca này là **FAIL**, mặc dù cả RAM peak lẫn RAM ổn định đều nằm trong ngân sách. Các tiêu chí thời gian, bộ nhớ và tính đúng là các cổng chất lượng **độc lập**.

## 9. Quy trình kiểm thử có thể lặp lại trong dự án

### Giai đoạn A — Thiết lập chuẩn

1. Chốt một build và một cấu hình phần cứng; ghi ngưỡng theo platform.
2. Đánh dấu A/B/C, điểm spawn và các vùng có rủi ro cao bằng dữ liệu test của dự án.
3. Bổ sung log/timestamp cho request, streaming ready, gameplay ready, teleport, input restored, failure và cleanup.
4. Xác nhận bản đồ đã có các HLOD, Data Layer và nội dung phục vụ bài đo như trong build phát hành.

### Giai đoạn B — Chạy kiểm thử chức năng và hiệu năng

1. Chạy mỗi trường hợp trong ma trận với cùng điều kiện chuẩn bị; lưu riêng lần đầu và lần lặp.
2. Thu trace cho các tuyến quan trọng, ghi số liệu tại T0–T6; đánh dấu mọi lỗi hình ảnh, va chạm, âm thanh, AI hoặc animation.
3. Với bất kỳ lượt thất bại nào, lưu build, seed/trạng thái gameplay, điểm đi/đến, log, trace, ảnh hoặc video và bước tái hiện.
4. Tính phân vị thời gian dựa trên **các giá trị từng lượt**; không lấy p95 từ FPS trung bình của mỗi màn chơi.

### Giai đoạn C — Điều tra, sửa và xác nhận

1. Xác định lỗi thuộc logic dịch chuyển, World Partition/HLOD, Data Layer, tải asset, khởi tạo Actor hay bộ nhớ.
2. Thay một nhóm nguyên nhân tại một thời điểm; ví dụ giảm tham chiếu đồng bộ, tối ưu khối lượng Actor, điều chỉnh phạm vi streaming hoặc sửa cleanup.
3. Chạy lại ca lỗi và ca hồi quy liên quan, đặc biệt khi sửa streaming source, timeout, collision hoặc cách bật/tắt Data Layer.
4. Kiểm tra trên cấu hình yếu và build phát hành tương ứng; không phê duyệt chỉ nhờ kết quả trong editor.

### Mẫu phiếu ghi kết quả

```text
Case ID        : FT-02
Build / UE     : <commit-build> / <version>
Platform       : <CPU, RAM, GPU, SSD, resolution, scalability>
Route          : A=(x,y,z) -> B=(x,y,z)
World State    : <Data Layers, quest state, first-visit/revisit>
Run ID         : <unique-id>
T1 request     : ...
T2 content ready / T3 playable : ...
Travel duration: ... ms
Post-travel frame p95 / max    : ... / ... ms
RAM T0 / peak / T5             : ... / ... / ... GiB
GPU memory / texture pool      : ... / ... GiB
Collision / HLOD / gameplay    : PASS | FAIL
Outcome                       : PASS | FAIL | INVALID MEASUREMENT
Evidence                      : <trace, log, screenshot/video>
Notes / suspected cause        : ...
```

Một lượt thiếu timestamp hoặc sai cấu hình benchmark nên được đánh dấu **INVALID MEASUREMENT** và chạy lại, không tự động ghi PASS hoặc FAIL về hiệu năng. Lượt có lỗi gameplay rõ ràng vẫn phải được lưu như một lỗi chức năng.

## 10. Bài thực hành và câu hỏi tự đối chiếu

**Bài thực hành:** Từ thế giới giả định 16 × 16 km, xây dựng kế hoạch kiểm thử cho tuyến **Trạm trung tâm → Thành phố → Hầm ngầm → Trạm trung tâm**. Chọn ít nhất sáu ca từ ma trận FT-01 đến FT-12, gồm một ca đi lần đầu, một ca ranh giới cell, một ca vòng lặp và một ca Data Layer. Với từng ca, ghi:

- Điểm bắt đầu, điểm đích, trạng thái world và điều kiện chuẩn bị.
- Điều kiện nội dung phải sẵn sàng trước khi trả quyền điều khiển.
- Các mốc T0–T6 sẽ thu và ngưỡng nào quyết định PASS/FAIL.
- Bằng chứng cần lưu để có thể tái hiện lỗi.

**Tự đối chiếu:**

1. Nếu `stat streaming` cho thấy texture pool ổn định, có thể kết luận World Partition không có vấn đề bộ nhớ không? **Không**: các Actor, mesh, animation, physics, VFX và vùng được giữ bởi tham chiếu nằm ngoài bức tranh của riêng texture pool.
2. Nếu fast travel chỉ mất 2 giây nhưng Pawn rơi qua nền ở một lượt, kết quả có đạt không? **Không**: tính đúng của gameplay là điều kiện độc lập với thời gian.
3. RAM peak 5,6 GiB rồi trở về 4,4 GiB, trong khi 30 vòng A ↔ B luôn ổn định quanh 4,4 GiB. Có thể gọi đây là leak không? **Chưa có cơ sở**: peak nằm trong ngân sách minh họa và mức ổn định không có xu hướng tăng. Vẫn kiểm tra các lỗi khác.
4. Vì sao không dùng `Delay(2.0)` làm dấu hiệu đích đã nạp? **Vì thời gian tải thay đổi** theo máy, I/O, cache, mật độ tài nguyên và trạng thái Data Layer; cần kiểm tra điều kiện sẵn sàng thực tế và timeout.
5. Vì sao phải đo cả khi xe chạy xuyên thế giới, ngoài fast travel? **Vì streaming nền khi người chơi vẫn điều khiển** dễ tạo hitch, pop-in hoặc thiếu collision mà một màn che fast travel có thể che khuất.

**Tiêu chí hoàn thành bài:** Bạn có một luồng travel có trạng thái/timeout, một ma trận tái hiện được, trace hoặc log theo mốc, báo cáo phân biệt RAM peak với RAM ổn định và một quyết định PASS/FAIL dựa đồng thời trên thời gian, khung hình, bộ nhớ và tính đúng. Đây là nền tảng để đưa thế giới lớn Unreal Engine qua kiểm thử và tối ưu trước khi đóng gói cho từng nền tảng đích.
