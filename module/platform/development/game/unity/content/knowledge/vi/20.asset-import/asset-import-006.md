# Import âm thanh với chế độ tải và định dạng theo nhu cầu

Trong game Unity, tiếng bấm nút UI dài 0,1 giây cần phát **ngay khi người chơi thao tác**, còn nhạc nền dài vài phút cần phát **liên tục mà không chiếm quá nhiều RAM**. Nếu dùng cùng một cấu hình import cho cả hai, game có thể tốn bộ nhớ do giải nén cả bài nhạc, bị trễ tiếng khi lần đầu mở menu hoặc tăng CPU khi hàng chục hiệu ứng âm thanh phát cùng lúc.

Bài thuộc chương **Import tài nguyên** của **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity với Scene, GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là chọn **Load Type**, **Compression Format**, **sample rate**, **mono/stereo**, **preload** và **platform override** theo mục đích của từng AudioClip; sau đó kiểm tra hiệu quả bằng Audio Profiler và một Scene thực hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **tệp âm thanh nguồn**, **dữ liệu được Unity import** và **AudioClip được nạp khi chạy game**.
- Chọn đúng giữa `Decompress On Load`, `Compressed In Memory` và `Streaming` theo kích thước, tần suất phát, độ trễ và ngân sách RAM/CPU/I/O.
- So sánh các định dạng nén **PCM**, **ADPCM**, **Vorbis/MP3** và nhận biết codec có thể phụ thuộc nền tảng.
- Thiết lập **Force To Mono**, **Normalize**, **Sample Rate Setting**, **Quality**, **Preload Audio Data** và **Load In Background**.
- Hiểu các thuộc tính runtime `AudioClip.loadType`, `loadState` và API `LoadAudioData()`; tránh phát clip chưa sẵn sàng ở thời điểm gameplay quan trọng.
- Cấu hình override phù hợp cho Android, iOS và desktop mà không đánh đổi chất lượng âm thanh một cách mù quáng.
- Dựng một Scene có tiếng click, tiếng bước chân và nhạc nền; so sánh bộ nhớ, CPU giải mã, độ trễ lần phát đầu và chất lượng nghe.
- Chẩn đoán các lỗi import thường gặp và lập checklist trước khi build lên thiết bị đích.

## 2. Audio pipeline: cùng một tệp nguồn nhưng không nhất thiết cùng dữ liệu runtime

```mermaid
flowchart LR
    S["Tệp nguồn<br/>WAV, AIFF, OGG, MP3"]
    I["Unity Audio Importer<br/>Force Mono / Sample Rate"]
    P["Platform Settings<br/>Load Type / Compression"]
    C["AudioClip trong build<br/>định dạng cho nền tảng"]
    L["Nạp/giải mã khi chạy<br/>RAM, CPU, streaming I/O"]
    O["AudioSource → AudioMixer<br/>AudioListener → thiết bị"]
    S --> I --> P --> C --> L --> O
```

Khi bạn kéo một tệp `.wav` hoặc `.ogg` vào thư mục `Assets/Audio`, Unity tạo **AudioClip Asset** và tệp `.meta` chứa thông tin importer/GUID. **Đuôi tệp nguồn không quyết định duy nhất định dạng dữ liệu trong build.** Unity có thể tái mã hóa âm thanh theo **Compression Format** và override của nền tảng đang build.

Ví dụ:

- Tệp nguồn: `UI_Click.wav`, mono 44,1 kHz.
- Import Settings: `Decompress On Load` và `PCM`.
- Khi chạy: dữ liệu phù hợp cho phát hiệu ứng ngắn, giảm nhu cầu giải mã codec trong lúc bấm nút.

Ngược lại:

- Tệp nguồn: `Explore.ogg`, stereo 48 kHz, dài 90 giây.
- Import Settings: `Streaming` và codec nén được nền tảng hỗ trợ.
- Khi chạy: Unity đọc/giải mã âm thanh theo luồng, thay vì phải giữ toàn bộ dữ liệu PCM của 90 giây trong RAM.

**Hai khái niệm dễ nhầm:** **Compression Format** xác định cách dữ liệu được mã hóa/lưu; **Load Type** xác định cách dữ liệu đó được đưa vào bộ nhớ và giải mã khi chạy. Không nên gọi “OGG là Streaming” hoặc “WAV là Decompress On Load” nếu chưa xem Inspector.

## 3. Các nhóm âm thanh thường gặp trong một trò chơi

| Nhóm | Đặc điểm | Yêu cầu ưu tiên |
| --- | --- | --- |
| **UI click/confirm** | Rất ngắn, lặp theo thao tác, cần phản hồi tức thì. | Độ trễ thấp, không mất tiếng ở lần đầu. |
| **Footstep/weapon/impact** | Ngắn; có thể phát nhiều lần và nhiều nguồn cùng lúc. | CPU giải mã thấp, hạn chế voice/GC; có thể chấp nhận nén nhẹ. |
| **Voice ngắn** | Vài giây đến vài chục giây, thường phát lần lượt. | Chất lượng rõ lời, RAM vừa phải, chuẩn bị trước đoạn hội thoại. |
| **Nhạc nền (BGM)** | Thường dài một đến nhiều phút, lặp liên tục. | Tiết kiệm RAM, đọc/giải mã ổn định, chuyển track đúng lúc. |
| **Ambience loop** | Loop dài hoặc nhiều track môi trường. | Cân bằng RAM, số nguồn cùng phát, CPU và độ mượt vòng lặp. |
| **Cinematic voice/music** | Có mốc thời gian hoặc chuyển cảnh rõ ràng. | Chuẩn bị trước, kiểm soát thời điểm phát và chất lượng. |

Đây là **nhóm nhu cầu**, không phải bộ preset bắt buộc. Một tiếng click dài 0,1 giây phát cực ít vẫn có ưu tiên khác một bộ 300 clip bước chân phát dày đặc. Luôn đo theo **mức đồng thời và thiết bị đích**, không chỉ nhìn độ dài một clip.

## 4. Ba Load Type và đánh đổi tài nguyên

Chọn AudioClip trong **Project** để mở **Audio Clip Import Settings** trong Inspector, sau đó tìm **Load Type**. Các tên chính thường là:

| Load Type | Cách hoạt động | Ưu điểm | Đánh đổi | Ví dụ ban đầu |
| --- | --- | --- | --- | --- |
| **Decompress On Load** | Khi dữ liệu audio được nạp, clip được **giải nén** và giữ dạng phù hợp cho phát với chi phí giải mã thấp. | Phù hợp cho hiệu ứng ngắn cần phản hồi nhanh hoặc nhiều lượt phát. | **RAM tăng mạnh** với clip dài, đặc biệt nếu nguồn nén cao. | Click UI, footstep, impact ngắn. |
| **Compressed In Memory** | Giữ dữ liệu **đã nén trong RAM**, giải mã khi phát. | Giảm RAM so với dữ liệu giải nén; hữu ích với clip dài vừa phải. | Dùng thêm **CPU/DSP** trong khi phát, nhất là codec nén mạnh và nhiều voice. | Lời thoại, hiệu ứng trung bình, một số loop. |
| **Streaming** | Đọc dữ liệu âm thanh theo luồng từ bộ nhớ lưu trữ, dùng buffer và giải mã dần. | Thường tiết kiệm RAM nhất với clip dài. | Có **chi phí I/O, CPU streaming**, buffer riêng và cần chuẩn bị phát. | Nhạc nền, ambience/voice dài. |

**Không có Load Type tối ưu cho mọi clip.** Lựa chọn dựa trên bốn câu hỏi:

1. Clip dài bao nhiêu và khi giải nén sẽ cần bao nhiêu bộ nhớ?
2. Có bao nhiêu **instance AudioSource** phát đồng thời?
3. Lần phát đầu có cần **gần như tức thì** không?
4. Thiết bị đích chịu tải CPU/DSP, bộ nhớ và I/O đến mức nào?

### 4.1. `Decompress On Load`: phản hồi nhanh nhưng tốn RAM

Một clip đã giải nén thường nhẹ hơn về CPU lúc phát, đặc biệt với hiệu ứng ngắn liên tục. Tuy nhiên, dữ liệu PCM của **một bài nhạc vài phút** có thể lớn hơn tệp nén rất nhiều. Nếu đặt tất cả BGM thành `Decompress On Load`, game có thể tăng đột biến mức dùng RAM khi chuyển Scene hoặc preload nhiều track.

Lưu ý `Decompress On Load` không đồng nghĩa **tất cả clip đã được load khi khởi động ứng dụng**: thời điểm nạp còn phụ thuộc tham chiếu Asset, `Preload Audio Data`, `Load In Background` và quá trình quản lý tài nguyên.

### 4.2. `Compressed In Memory`: tiết kiệm RAM, tăng CPU giải mã

Âm thanh được giữ ở dạng nén; khi phát, CPU phải giải mã. Nếu 20 NPC phát voice nén mạnh cùng một lúc, chi phí có thể đáng kể dù kích thước Asset nhỏ. Kiểm tra **DSP CPU** và số voices đang chạy thay vì chỉ so “Build Size”.

Với một đoạn lời thoại 5–15 giây, `Compressed In Memory` có thể là phương án tốt nếu ngân sách RAM hạn chế, nhưng cần thử **độ trễ bắt đầu phát và mức dùng CPU** trên nền tảng mục tiêu.

### 4.3. `Streaming`: không đồng nghĩa phát qua Internet

`Streaming` trong AudioClip Import Settings chủ yếu có nghĩa Unity **đọc dữ liệu theo luồng từ dữ liệu âm thanh có sẵn ở runtime**. Nó **không tự thực hiện HTTP streaming**, tải nhạc từ server hoặc quản lý cache mạng.

Một streaming clip vẫn cần:

- **Buffer** và bộ nhớ quản lý cho mỗi clip/stream.
- **I/O** đọc dữ liệu lưu trữ.
- **CPU** giải mã theo luồng.

Do có overhead trên từng stream, **không nên cho hàng trăm tiếng bước chân 0,2 giây chạy Streaming** chỉ để nhìn con số clip size nhỏ hơn. Với BGM dài, streaming thường hợp lý hơn.

### 4.4. Ma trận chọn nhanh

```mermaid
flowchart TD
    A["AudioClip cần import"]
    B{"Clip dài, chiếm RAM lớn<br/>nếu giải nén toàn bộ?"}
    C{"Phát nhiều lần / nhiều voice<br/>và cần độ trễ thấp?"}
    D["Thử Decompress On Load"]
    E["Thử Compressed In Memory"]
    F{"Dữ liệu dài, phát tuần tự<br/>và có I/O ổn định?"}
    G["Thử Streaming"]
    H["Đo lại theo Profiler<br/>và kiểm thử nghe trên thiết bị đích"]
    A --> B
    B -->|"Không"| C
    C -->|"Có"| D
    C -->|"Không"| E
    B -->|"Có"| F
    F -->|"Có"| G
    F -->|"Không"| E
    D --> H
    E --> H
    G --> H
```

Sơ đồ chỉ tạo **điểm bắt đầu**. Nếu BGM cần chuyển đúng một nhịp, phải chuẩn bị track/buffer trước. Nếu nhiều ambience stream song song gây I/O cao, một vài clip có thể phù hợp hơn với `Compressed In Memory`.

## 5. Compression Format: PCM, ADPCM và codec nén

Trong Audio Clip Inspector, **Compression Format** phụ thuộc vào **nền tảng và phiên bản Unity**. Những lựa chọn phổ biến:

| Định dạng | Đặc điểm | Phù hợp ban đầu | Điều cần nghe/đo |
| --- | --- | --- | --- |
| **PCM** | Không nén kiểu mất mát; dữ liệu lớn nhưng giải mã nhẹ. | SFX rất ngắn, âm thanh quan trọng cần phản hồi nhanh. | RAM/build size và mức đồng thời. |
| **ADPCM** | Nén kiểu dự đoán sai khác, nhẹ CPU hơn codec nén mạnh trong nhiều trường hợp. | Footstep, impact, tiếng súng ngắn phát nhiều. | Nhiễu/artifact trên giọng nói, giai điệu mượt hoặc âm thanh có cao độ rõ. |
| **Vorbis** | Nén mất mát linh hoạt theo mức Quality, thường cho kích thước nhỏ. | Lời thoại, ambience hoặc nhạc dài. | Chất lượng ở tần số cao, stereo, CPU giải mã. |
| **MP3 / AAC / codec platform-specific** | Khả dụng tùy target và bộ giải mã được Unity/hệ điều hành hỗ trợ. | Trường hợp target cho phép và đã thử chất lượng/chi phí. | Kiểm tra hỗ trợ format và dữ liệu build thật; không ép cùng codec mọi platform. |

Đôi khi Inspector hiển thị nhóm **Vorbis/MP3** hoặc một tên format cụ thể khác theo Build Target. Đừng dựa vào một ảnh chụp của phiên bản Unity khác để suy rằng Android, iOS và Standalone có cùng mọi lựa chọn.

### 5.1. `Quality` không phải nút tăng âm lượng

Khi format hỗ trợ nén mất mát, **Quality** điều chỉnh mức đánh đổi kích thước/chất lượng mã hóa. Nó **không** điều khiển âm lượng AudioSource hay AudioMixer. Một số định dạng như PCM/ADPCM không có cùng ý nghĩa cho slider Quality.

Quy trình nghe thử:

1. Nghe bản nguồn qua thiết bị phù hợp.
2. Chọn format và đặt Quality ở mức trung bình để thử.
3. Nghe tiếng xì, sibilance của lời thoại, tiếng cymbal/hi-hat, âm vang và đoạn loop.
4. Điều chỉnh Quality, reimport rồi nghe lại **trong build**.
5. Đo kích thước Asset trong build và CPU khi phát, không chỉ kết luận “Quality 100 tốt nhất”.

Với âm thanh nhiều noise ngắn, ADPCM có thể đáng cân nhắc; với tiếng đàn/giọng nói tinh tế, hãy ưu tiên kiểm thử để tránh artifact dễ nhận thấy.

## 6. Sample rate, channel và ước tính dung lượng

### 6.1. Sample rate và tần số có thể tái tạo

Sample rate `44,1 kHz` hay `48 kHz` cho biết số mẫu trên mỗi giây của mỗi channel. Theo định lý lấy mẫu, mức tần số âm thanh có thể biểu diễn phụ thuộc sample rate; **giảm sample rate có thể làm mất nội dung tần số cao**. Vì vậy:

- **Preserve Sample Rate**: giữ sample rate nguồn sau import.
- **Optimize Sample Rate**: để Unity phân tích và chọn sample rate phù hợp với nội dung.
- **Override Sample Rate**: đặt sample rate mong muốn khi có lý do kỹ thuật rõ ràng.

Lựa chọn thực tế còn phụ thuộc codec và phiên bản package/Editor. Đừng tự chuyển mọi tệp xuống 22,05 kHz: một tiếng click có thể vẫn nghe ổn, nhưng giọng nói hoặc nhạc có thể mất độ sáng.

### 6.2. Mono và stereo

**Force To Mono** chuyển clip nhiều channel thành mono trong quá trình import. Đây là lựa chọn thường đáng thử cho **SFX đặt tại một vị trí 3D**: AudioSource với `spatialBlend = 1` có thể định vị một nguồn mono rõ ràng trong không gian.

Tuy nhiên, không nên ép **nhạc nền stereo**, ambience có hiệu ứng không gian hoặc audio ambisonic thành mono nếu sự phân bố channel là một phần của thiết kế. Downmix có thể làm đổi mức tín hiệu, phase và âm sắc; **Normalize** (nếu Inspector hỗ trợ trong cấu hình mono) có thể thay đổi mức đỉnh sau downmix. Phải nghe thử, không chỉ nhìn tổng kích thước.

| Nhu cầu | Channel gợi ý ban đầu | Vì sao? |
| --- | --- | --- |
| Footstep/impact 3D gắn vào vị trí trong Scene | Mono | Dễ xử lý vị trí 3D; ít dữ liệu hơn stereo. |
| Tiếng click UI ở giữa màn hình | Mono hoặc stereo ngắn | Mono thường đủ; stereo nếu thiết kế có chuyển động kênh. |
| Nhạc nền | Stereo | Giữ phối khí trái/phải. |
| Ambience không gian chuyên biệt | Stereo/đa kênh theo pipeline | Không bỏ channel nếu chưa đánh giá hệ Audio/Spatializer. |

### 6.3. Công thức ước tính PCM thô

Dung lượng dữ liệu PCM chưa nén (chưa tính header/buffer/overhead) có thể ước tính:

\[
\text{Bytes}
= \text{sample rate}
\times \text{số channel}
\times \frac{\text{bit depth}}{8}
\times \text{số giây}.
\]

Ví dụ một track **60 giây, 44.100 Hz, stereo, 16-bit**:

\[
44.100\times 2\times 2\times 60
= 10.584.000\text{ bytes}
\approx 10{,}1\text{ MiB}.
\]

Nếu chuyển cùng track thành **mono 16-bit**, dung lượng PCM thô giảm khoảng một nửa; nếu tăng độ dài lên **180 giây**, dung lượng PCM thô gấp ba lần.

**Cảnh báo về con số:** công thức chỉ ước tính **dữ liệu PCM ở bit depth giả định**. Bộ nhớ thực tế do Unity dùng còn tùy định dạng nội bộ sau giải mã (có thể dùng số thực 32-bit), bộ đệm, codec, streaming, platform và số bản dữ liệu được giữ. Vì vậy đừng xem 10,1 MiB là kết quả RAM chính xác của `AudioClip` trong mọi build.

## 7. Thời điểm nạp: `Preload Audio Data` và `Load In Background`

**Load Type** trả lời “nạp/giải mã theo cách nào?”. Hai tùy chọn dưới đây trả lời thêm “khi nào và trên luồng nào?”:

| Thiết lập | Khi bật | Khi tắt hoặc trì hoãn |
| --- | --- | --- |
| **Preload Audio Data** | Unity chủ động nạp dữ liệu audio khi Asset/Scene liên quan được nạp theo quy trình của nó. | Có thể nạp lúc lần đầu Play hoặc chủ động `AudioClip.LoadAudioData()`; giảm dữ liệu phải nạp sẵn nhưng có nguy cơ trễ lúc cần dùng. |
| **Load In Background** | Quá trình nạp dữ liệu âm thanh có thể diễn ra nền để giảm chặn main thread. | Nạp có thể chặn ở thời điểm truy cập, tùy clip và cấu hình. |

**Load In Background không có nghĩa “AudioClip lập tức sẵn sàng”**. Nếu phát khi dữ liệu đang tải nền, Unity có thể **trì hoãn yêu cầu phát** cho tới lúc đủ dữ liệu. Khi UI cần phản hồi chính xác tại cú bấm, hãy preload clip sớm thay vì cố dùng background loading ngay ở khoảnh khắc thao tác.

### 7.1. Vòng đời một AudioClip

`AudioClip.loadState` có thể cho biết:

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `Unloaded` | Dữ liệu âm thanh chưa được nạp sẵn. |
| `Loading` | Đang nạp; nếu load nền cần kiểm tra lại ở frame sau. |
| `Loaded` | Dữ liệu sẵn sàng theo quy tắc của clip. |
| `Failed` | Có lỗi nạp dữ liệu; cần cảnh báo hoặc fallback. |

`AudioClip.LoadAudioData()` yêu cầu nạp dữ liệu. `AudioClip.UnloadAudioData()` cho phép giải phóng dữ liệu trong trường hợp phù hợp; **không nên gọi UnloadAudioData khi còn AudioSource khác đang dùng cùng AudioClip Asset**. Nhiều nguồn có thể cùng tham chiếu một clip.

Ví dụ hiện trạng clip:

```csharp
AudioClip clip = assignedClip; // assignedClip đã được gán.

Debug.Log(
    $"Clip: {clip.name}, LoadType={clip.loadType}, " +
    $"State={clip.loadState}, Duration={clip.length:F2}s");
```

Đây chỉ là đoạn minh họa bên trong một method có biến `assignedClip` hợp lệ. Ở mục 9 có script đầy đủ để hiển thị thông tin này.

### 7.2. Khi nào chủ động nạp?

- **UI click quan trọng:** thường bật preload; tránh bắt đầu nạp tại thời điểm người chơi nhấn.
- **Voice cho hội thoại sắp mở:** có thể preload khi chuẩn bị cảnh/hội thoại, phát sau khi clip ở trạng thái sẵn sàng.
- **Music streaming ở cảnh tiếp theo:** chuẩn bị AudioSource/clip trước chuyển cảnh và cân nhắc fade/crossfade; tránh chuyển track đúng lúc hệ thống mới bắt đầu I/O.
- **Âm thanh hiếm gặp:** cân nhắc nạp khi vào khu vực hoặc theo yêu cầu, nhưng phải quản lý độ trễ và vòng đời.

Với game sử dụng **Addressables/AssetBundles**, việc nạp **Asset reference** và nạp **audio data** là hai việc liên quan nhưng không hoàn toàn giống nhau. Quyền sở hữu/release Asset vẫn phải được quản lý theo hệ thống tải tài nguyên đó.

## 8. Cấu hình import theo nhóm sử dụng: preset ban đầu

Các lựa chọn dưới đây là **giả thuyết khởi đầu**, không phải tiêu chuẩn cố định:

| Clip giả định | Load Type để thử đầu tiên | Compression | Channel | Preload / background | Tiêu chí cần đo |
| --- | --- | --- | --- | --- | --- |
| **UI_Click**, 0,12 s | Decompress On Load | PCM | Mono | Preload bật | Lần phát đầu không trễ, bộ nhớ nhỏ. |
| **Footstep**, 0,45 s, nhiều nguồn | Decompress On Load | ADPCM hoặc PCM | Mono | Preload bật nếu dùng thường xuyên | DSP CPU, số tiếng đồng thời, artifact. |
| **EnemyVoice**, 8 s | Compressed In Memory | Vorbis/codec phù hợp | Mono nếu thoại một nguồn | Preload tùy hội thoại; cân nhắc background | RAM/CPU và thời điểm bắt đầu câu thoại. |
| **AmbientLoop**, 35 s | Compressed In Memory hoặc Streaming | Vorbis/codec phù hợp | Theo nội dung âm thanh | Chuẩn bị trước khi vào vùng | Số loop đồng thời, I/O, chuyển vùng. |
| **ExploreMusic**, 90 s | Streaming | Vorbis/codec phù hợp | Stereo | Nạp/chuẩn bị theo cảnh | RAM, Streaming CPU, độ mượt khi loop và chuyển track. |

**Không nên chọn Streaming cho mọi clip dài hơn X giây** bằng một điều kiện máy móc. Độ dài chỉ là một biến; độ nén, RAM khả dụng, I/O trên thiết bị, số nguồn cùng phát và tần suất truy cập đều ảnh hưởng lựa chọn.

## 9. Thực hành: ba AudioClip trong một Scene

Mục tiêu là quan sát sự khác nhau giữa một tiếng UI rất ngắn, hiệu ứng bước chân và nhạc nền dài. Bài thực hành không yêu cầu tự tạo nhạc mới; hãy dùng các tệp audio **có quyền sử dụng hợp lệ** trong dự án.

### 9.1. Chuẩn bị tài nguyên

Tạo cấu trúc trong Project:

```text
Assets/
└── Audio/
    ├── SFX/
    │   ├── UI_Click.wav       (ví dụ 0,12 s, mono)
    │   └── Footstep.wav       (ví dụ 0,45 s, mono)
    └── Music/
        └── ExploreMusic.ogg   (ví dụ 90 s, stereo)
```

**Độ dài và tên file chỉ là ví dụ.** Nếu audio mẫu bạn có dài/ngắn hơn, hãy ghi rõ dữ liệu thật để so sánh không lệch. Không tái sử dụng nhạc có bản quyền nếu bạn không có quyền phù hợp cho game.

### 9.2. Cấu hình trong Inspector

1. Chọn `UI_Click.wav`, để **Force To Mono** nếu nguồn có nhiều channel mà không cần stereo, chọn **Decompress On Load**, **PCM**, **Preload Audio Data** bật. Nhấn **Apply** nếu Inspector hiện nút này.
2. Chọn `Footstep.wav`, thử **Decompress On Load** và **ADPCM**, Force To Mono nếu phù hợp. Phát thử để nghe hiện tượng nhiễu trước khi chốt.
3. Chọn `ExploreMusic.ogg`, giữ **stereo**, thử **Streaming**, chọn codec nén được hỗ trợ trên Build Target; giảm/tăng Quality dựa trên nghe thử và kích thước.
4. Với từng clip, ghi lại **kích thước sau import** và sample rate/channel hiển thị; tên trường trong Inspector có thể khác theo phiên bản Unity.
5. Nếu muốn đánh giá **Android/iOS**, chuyển đúng Build Target và xem **Platform-specific override** trên Audio Import Settings. Không suy dữ liệu desktop sang mobile.

### 9.3. Tạo GameObject phát âm

Trong Scene:

```text
AudioImportLab
├── SfxSource     (AudioSource)
└── MusicSource   (AudioSource)

Main Camera       (AudioListener thường có sẵn)
```

- Cả hai AudioSource: **Play On Awake = false**.
- `SfxSource.spatialBlend = 0` cho âm thanh UI trong demo.
- `MusicSource.spatialBlend = 0`, chọn Loop theo code/Inspector.
- Đảm bảo Scene chỉ có số **AudioListener** đúng thiết kế (thường một AudioListener cho một lượt nghe thông thường).
- Không cần Rigidbody, Collider hay Animator cho phần thử nghiệm âm thanh này.

### 9.4. Script đầy đủ `AudioImportLab.cs`

Tạo `Assets/Scripts/AudioImportLab.cs`:

```csharp
using UnityEngine;

public sealed class AudioImportLab : MonoBehaviour
{
    [Header("AudioSource")]
    [SerializeField] private AudioSource sfxSource;
    [SerializeField] private AudioSource musicSource;

    [Header("Imported AudioClip")]
    [SerializeField] private AudioClip uiClick;
    [SerializeField] private AudioClip footstep;
    [SerializeField] private AudioClip music;

    private void Start()
    {
        if (musicSource != null)
        {
            musicSource.playOnAwake = false;
            musicSource.loop = true;
            musicSource.spatialBlend = 0f;
        }

        if (sfxSource != null)
        {
            sfxSource.playOnAwake = false;
            sfxSource.spatialBlend = 0f;
        }
    }

    private void PlayEffect(AudioClip clip)
    {
        if (sfxSource == null || clip == null)
        {
            Debug.LogWarning("SFX Source/Clip chưa được gán.", this);
            return;
        }

        sfxSource.PlayOneShot(clip);
    }

    private void ToggleMusic()
    {
        if (musicSource == null || music == null)
        {
            Debug.LogWarning("Music Source/Clip chưa được gán.", this);
            return;
        }

        if (musicSource.isPlaying)
        {
            musicSource.Stop();
            return;
        }

        musicSource.clip = music;
        musicSource.Play();
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12f, 12f, 480f, 310f), GUI.skin.box);

        GUILayout.Label("AUDIO IMPORT LAB");

        if (GUILayout.Button("Play UI click"))
            PlayEffect(uiClick);

        if (GUILayout.Button("Play footstep"))
            PlayEffect(footstep);

        if (GUILayout.Button("Start / Stop music"))
            ToggleMusic();

        DrawClipInfo("UI click", uiClick);
        DrawClipInfo("Footstep", footstep);
        DrawClipInfo("Music", music);

        GUILayout.Label(
            "Music isPlaying: " +
            (musicSource != null && musicSource.isPlaying));

        GUILayout.EndArea();
    }

    private static void DrawClipInfo(string label, AudioClip clip)
    {
        if (clip == null)
        {
            GUILayout.Label(label + ": chưa gán");
            return;
        }

        GUILayout.Label(
            $"{label}: {clip.length:F1}s, " +
            $"{clip.channels} ch, {clip.frequency} Hz");
        GUILayout.Label(
            $"  LoadType={clip.loadType}, LoadState={clip.loadState}");
    }

    private void OnDisable()
    {
        if (sfxSource != null)
            sfxSource.Stop();

        if (musicSource != null)
            musicSource.Stop();
    }
}
```

Gắn `AudioImportLab` lên GameObject `AudioImportLab`, kéo đúng hai AudioSource và ba AudioClip vào Inspector. Nhấn Play; lần lượt bấm các nút trên HUD.

**Giới hạn có chủ ý của script:** `PlayOneShot` cho phép nhiều SFX chồng nhau. Demo chưa có voice pool/giới hạn số hiệu ứng cùng lúc; nếu bấm “Play footstep” liên tục, có thể nghe tiếng chồng hoặc thấy số voices tăng. Bản phát hành cần chính sách giới hạn theo loại âm thanh và mức ưu tiên.

### 9.5. Kịch bản kiểm thử

| Tình huống | Quan sát cần ghi |
| --- | --- |
| Bấm UI Click một lần ngay khi Play. | Có trễ/mất âm lần đầu không? `loadState` đã Loaded chưa? |
| Bấm UI Click 20 lần liên tiếp. | Có tiếng chồng, méo tổng âm lượng hoặc tăng Audio Voices không? |
| Bấm Footstep nhiều lần. | Âm thanh ADPCM có artifact không? DSP CPU tăng thế nào so với PCM? |
| Bật nhạc nền rồi chờ hết một vòng loop. | Có tiếng gián đoạn/nhảy ở điểm nối không? Streaming CPU/I/O ổn định không? |
| Đổi Music từ Streaming sang Decompress On Load. | Mức Audio Memory thay đổi bao nhiêu? Có chênh độ trễ hoặc tải đầu Scene không? |
| Đổi Music sang Compressed In Memory. | RAM và DSP CPU đổi thế nào khi phát so với Streaming? |
| Tắt Preload của một clip và bật Load In Background. | Kiểm tra thời điểm `loadState` chuyển và hành vi lần phát đầu. |

**Chỉ đổi một biến mỗi lần thử**. Với mỗi cấu hình, ghi lại kết quả trong build, không so hai tình huống có FPS, số AudioSource và trạng thái Scene khác nhau rồi quy kết do format.

## 10. Cần chủ động nạp thoại? Ví dụ `AudioClip.LoadAudioData()`

Với thoại không được preload, gameplay có thể yêu cầu chuẩn bị trước clip rồi chỉ phát khi dữ liệu thực sự sẵn sàng. Tạo script **riêng biệt**, không cần gắn vào demo mục 9:

```csharp
using System.Collections;
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class DialogueAudioPreloader : MonoBehaviour
{
    [SerializeField] private AudioClip dialogueClip;
    [SerializeField, Min(0.5f)] private float timeoutSeconds = 8f;

    private AudioSource source;
    private Coroutine pending;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
        source.playOnAwake = false;
    }

    public void PlayDialogueWhenReady()
    {
        if (!isActiveAndEnabled || dialogueClip == null)
            return;

        if (pending != null)
            StopCoroutine(pending);

        pending = StartCoroutine(LoadThenPlay());
    }

    private IEnumerator LoadThenPlay()
    {
        if (dialogueClip.loadState == AudioDataLoadState.Unloaded)
        {
            // Nếu Inspector bật Load In Background,
            // dữ liệu có thể tiếp tục tải bất đồng bộ.
            dialogueClip.LoadAudioData();
        }

        float deadline = Time.realtimeSinceStartup + timeoutSeconds;

        while (dialogueClip.loadState != AudioDataLoadState.Loaded &&
               dialogueClip.loadState != AudioDataLoadState.Failed &&
               Time.realtimeSinceStartup < deadline)
        {
            yield return null;
        }

        if (dialogueClip.loadState == AudioDataLoadState.Loaded)
        {
            source.clip = dialogueClip;
            source.Play();
        }
        else
        {
            Debug.LogWarning(
                "Voice chưa sẵn sàng hoặc nạp thất bại.", this);
        }

        pending = null;
    }

    private void OnDisable()
    {
        if (pending != null)
            StopCoroutine(pending);

        pending = null;
        if (source != null)
            source.Stop();
    }
}
```

**Thử đúng bối cảnh:** dùng một clip thoại import kiểu `Compressed In Memory`, tắt **Preload Audio Data** và bật **Load In Background**, sau đó gọi `PlayDialogueWhenReady` từ nút UI/cơ chế hội thoại đã có. `AudioClip.loadState` cho biết tiến độ nạp; trong khi `LoadAudioData()` yêu cầu nạp, không nên đồng nhất lệnh gọi thành “đã sẵn sàng phát ngay” nếu load nền.

**Không tự ý gọi `UnloadAudioData()` sau mỗi câu thoại** nếu nhiều AudioSource, hệ hội thoại khác hoặc Asset Manager còn chia sẻ clip. Khi muốn giải phóng bộ nhớ, cần quy định **quyền sở hữu clip**, số nơi đang dùng và mốc release an toàn. Code trên không có thao tác unload để tránh xung đột tài nguyên trong demo.

## 11. Platform override: desktop khác mobile

Ở Audio Clip Inspector, chọn phần **Platform-specific settings** tương ứng `Default`, `Standalone`, `Android`, `iOS` hoặc target mà dự án hỗ trợ. Bật **Override** khi muốn khác default.

Ví dụ chiến lược:

| Hạng mục | Desktop để thử | Mobile để thử | Rủi ro cần đo |
| --- | --- | --- | --- |
| UI click | Decompress On Load, PCM | Decompress On Load, PCM/ADPCM | Độ trễ đầu tiên và số clip preload. |
| Footstep 3D | Decompress On Load, PCM/ADPCM | Decompress On Load, ADPCM | DSP CPU và artifact ở thiết bị yếu. |
| Voice dài vừa | Compressed In Memory, Vorbis/codec phù hợp | Compressed In Memory hoặc Streaming | RAM, CPU decode, I/O theo số voice. |
| Nhạc nền dài | Streaming, codec nén | Streaming, codec được platform hỗ trợ | Streaming CPU/I/O và độ mượt loop. |
| Ambience nhiều lớp | Compressed In Memory hoặc Streaming | Giảm số lớp hoặc chọn cách nạp khác | Số stream đồng thời, Audio Memory, voices. |

Không nên gán cứng “Android luôn hỗ trợ codec X với chất lượng Y giống iOS”. Các nền tảng có codec phần mềm/phần cứng và cách Unity xử lý khác nhau. Hãy kiểm tra **Build Target, version Unity, thiết bị thật** và các lựa chọn thực tế trong Inspector.

### 11.1. Vì sao không chỉ nhìn kích thước file nguồn?

Một `.ogg` nguồn 3 MB có thể được Unity **tái mã hóa** thành định dạng khác ở build Android. Một `.wav` nguồn lớn nhưng nhập thành nén có thể cho kích thước đóng gói nhỏ hơn. Số liệu quan trọng là:

1. **Kích thước dữ liệu sau import/build** của đúng target.
2. **Runtime Audio Memory** khi clip được load/phát.
3. **DSP CPU / Streaming CPU** và độ ổn định phát.
4. **Chất lượng thực tế** qua tai nghe/loa đích.

Quy trình so sánh Desktop với Android cần build riêng cho hai target; không suy kết quả mobile từ Audio Preview trong Editor trên máy phát triển.

### 11.2. Source Control và `.meta`

Unity lưu nhiều thiết lập import cùng thông tin tham chiếu Asset trong tệp `.meta`. Vì vậy:

- Commit tệp audio nguồn **và `.meta` tương ứng**.
- Không xóa rồi tạo lại `.meta` nếu không có lý do; thay GUID có thể làm đứt tham chiếu AudioClip trong Prefab/Scene/ScriptableObject.
- Khi đổi Compression Format/Load Type hoặc platform override, review diff importer và thực hiện reimport/build phù hợp.
- Đừng commit dữ liệu cache `Library` như một phương tiện phân phối import settings giữa các thành viên.

## 12. Đọc cấu hình import hàng loạt bằng Editor (read-only)

Khi dự án có hàng trăm AudioClip, kiểm tra từng Asset bằng tay dễ bỏ sót. Có thể dùng **Editor-only script** chỉ đọc những clip đang chọn, in các cấu hình default để review, không tự thay đổi import.

Tạo `Assets/Editor/AudioImportAudit.cs`:

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public static class AudioImportAudit
{
    [MenuItem("Tools/Audio/Audit Selected Clips")]
    private static void AuditSelection()
    {
        foreach (Object selected in Selection.objects)
        {
            string path = AssetDatabase.GetAssetPath(selected);
            AudioImporter importer =
                AssetImporter.GetAtPath(path) as AudioImporter;

            if (importer == null)
                continue;

            AudioImporterSampleSettings settings =
                importer.defaultSampleSettings;

            Debug.Log(
                $"{path} | Load={settings.loadType}, " +
                $"Format={settings.compressionFormat}, " +
                $"Quality={settings.quality:F2}, " +
                $"SampleRateMode={settings.sampleRateSetting}, " +
                $"Mono={importer.forceToMono}, " +
                $"Preload={settings.preloadAudioData}, " +
                $"Background={importer.loadInBackground}");

            if (importer.ContainsSampleSettingsOverride(
                    BuildTargetGroup.Android))
            {
                AudioImporterSampleSettings android =
                    importer.GetOverrideSampleSettings(
                        BuildTargetGroup.Android);

                Debug.Log(
                    $"  Android override: " +
                    $"{android.loadType} / " +
                    $"{android.compressionFormat} / " +
                    $"Quality {android.quality:F2}");
            }
        }
    }
}
#endif
```

Chọn vài AudioClip trong Project rồi bấm **Tools > Audio > Audit Selected Clips**. Console in cấu hình **Default** và Android override (nếu có). Các dòng này là **thông tin importer**, không phải số RAM/CPU khi phát. Nếu muốn báo cáo cho iOS hoặc các nền tảng khác, thay BuildTargetGroup theo môi trường Editor, nhưng nhớ phân biệt **không có override** với một cấu hình override thực sự.

Vì script dùng `UnityEditor`, nó thuộc thư mục **Editor** và không tham gia runtime build; không đưa `UnityEditor.AudioImporter` vào MonoBehaviour được đóng gói cho game.

## 13. Đo đúng chỗ với Profiler

Trong Unity Editor, mở **Window > Analysis > Profiler**, xem **Audio** và **Memory** (tên module/trường có thể đổi theo phiên bản). Những con số đáng quan tâm:

| Đại lượng | Điều nó giúp trả lời |
| --- | --- |
| **Audio Memory / bộ nhớ AudioClip** | Tổng bộ nhớ audio đang dùng có vượt ngân sách RAM không? |
| **DSP CPU** | Mixer, effects và giải mã đang tiêu tốn CPU đến mức nào? |
| **Streaming CPU** | Chi phí riêng của đường streaming/giải mã theo luồng có đáng kể không? |
| **Audio Voices / số nguồn phát** | Có quá nhiều âm thanh cùng phát, bị virtualize/cắt tiếng không? |
| **Main Thread/Loading** | Có frame hitch khi load clip/Scene, đặc biệt lúc mở menu hay vào vùng mới không? |
| **Build size / asset statistics** | Format nào tiết kiệm dữ liệu cài đặt/tải về trên target? |

### 13.1. Quy trình A/B tối thiểu

Với cùng một clip `ExploreMusic`:

1. Ghi lại **phiên bản Unity, target, thiết bị, sample rate, channel, quality, AudioSource setup**.
2. Build **A: Streaming**. Phát track một lần, để chạy qua cùng đoạn 30–60 giây và ghi RAM/Streaming CPU/độ mượt.
3. Build **B: Compressed In Memory**, giữ các thiết lập khác giống nhau. Ghi RAM/DSP CPU/độ trễ lần phát đầu.
4. Build **C: Decompress On Load** chỉ khi RAM cho phép. Ghi thời điểm load, bộ nhớ và CPU phát.
5. Nghe chuyển track, bắt đầu phát, đoạn im lặng và điểm loop trên **thiết bị thật**.
6. Chốt theo **ngân sách RAM/CPU/I/O** của game, không chốt theo duy nhất con số nhỏ nhất.

Nếu đồng thời đổi Sample Rate, Quality và Load Type, bạn sẽ không biết yếu tố nào thực sự làm RAM giảm hoặc âm thanh bị rè. Phép thử đúng cần giữ **các biến khác cố định**.

### 13.2. Kích thước Asset, memory và voice không cùng một đơn vị

- **File/Build Size** phản ánh dữ liệu cần phân phối hoặc lưu trữ.
- **Runtime Memory** phản ánh dữ liệu được nạp, buffer và đối tượng runtime.
- **DSP CPU / Streaming CPU** phản ánh chi phí xử lý âm thanh.
- **Voices** phản ánh số luồng phát và ưu tiên xử lý cùng lúc.

Một clip có file nén nhỏ nhưng CPU giải mã cao khi phát nhiều lần; một clip PCM file lớn có thể phát rẻ CPU; một clip streaming có RAM thấp nhưng nhiều stream cùng lúc có thể tăng I/O. Đây là các **đánh đổi độc lập** cần cân bằng theo thiết kế trò chơi.

## 14. Troubleshooting: hiện tượng và nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| Lần đầu bấm UI không có tiếng hoặc tiếng đến muộn. | `Preload Audio Data` tắt; clip đang load nền hoặc nạp khi Play. | Preload SFX quan trọng; kiểm tra `loadState` và thời điểm cấp Asset. |
| FPS khựng khi mở hội thoại. | Nạp/giải nén nhiều AudioClip trên main thread. | Thử `Load In Background`, chuẩn bị trước clip, đo main thread. |
| Build dùng quá nhiều RAM dù audio file khá nhỏ. | Nhiều clip dài `Decompress On Load`; preload quá nhiều track. | Đổi BGM/voice dài sang Compressed/Streaming và đo RAM. |
| Audio DSP CPU cao lúc nhiều NPC bắn. | Nhiều clip nén giải mã cùng lúc; số voice lớn. | Thử PCM/ADPCM cho SFX ngắn, giới hạn đồng thời, kiểm soát AudioSource. |
| Music streaming giật/đứt đoạn. | I/O hoặc Streaming CPU quá tải; nhiều stream cùng chạy. | Chuẩn bị buffer, giảm số stream, thay codec/load type thử nghiệm. |
| Nhạc mất độ sáng, tiếng “lạo xạo”. | Quality thấp hoặc sample rate bị giảm quá mức. | Tăng chất lượng, Preserve/Optimize sample rate, nghe A/B. |
| SFX 3D nghe không đúng hướng. | Dữ liệu stereo bị xử lý spatial không như mong đợi, hoặc AudioSource spatialBlend/rolloff sai. | Kiểm tra Force To Mono, position và AudioSource 3D settings. |
| Nhạc nền mất không gian trái/phải. | `Force To Mono` đã bật. | Tắt mono cho track cần stereo, reimport và nghe lại. |
| Bấm liên tục làm tiếng chồng lớn, méo. | `PlayOneShot` phát nhiều voice; không giới hạn. | Có hạn mức per category, cooldown/voice priority/mixer. |
| Tệp WAV vẫn bị nén trong build. | Unity tái mã hóa theo Compression Format của target. | Xem Import Settings/Platform Override, không suy theo đuôi tệp. |
| Desktop nghe ổn, Android nghe khác. | Codec/override/sample rate/hardware audio khác. | Kiểm tra Build Target và đo trực tiếp thiết bị. |
| Đổi AudioClip làm Prefab báo Missing Reference. | Mất/đổi GUID trong `.meta` khi move/recreate Asset. | Di chuyển Asset trong Unity/Git đúng cách, giữ `.meta`. |
| AudioClip `loadState = Failed`. | Dữ liệu không thể nạp/asset lỗi hoặc tình huống runtime không hợp lệ. | Xem Console, nguồn/import settings, fallback clip. |
| Profiler báo stream nhưng âm thanh không nghe. | AudioSource chưa Play, mute, volume/mixer, Listener hoặc 3D distance. | Kiểm tra source, mixer, listener, virtual voices và vị trí. |

### 14.1. Trình tự chẩn đoán

1. **Nguồn audio** có phát đúng ngoài Unity không? Có quyền sử dụng không?
2. **AudioClip Inspector** đang dùng Load Type/Compression/Channel/Sample Rate nào?
3. **Target override** có đang thay cấu hình mặc định không?
4. **AudioClip.loadState** đã sẵn sàng tại thời điểm dùng chưa?
5. **AudioSource** có Play, Volume, Spatial Blend, Output Mixer và AudioListener hợp lệ không?
6. **Profiler** chỉ ra bottleneck RAM, DSP CPU, Streaming CPU hay loading?
7. **Build trên thiết bị đích** có tái hiện vấn đề không?

Thứ tự này giúp tránh chỉnh ngẫu nhiên Quality khi nguyên nhân thật sự là AudioSource bị mute hoặc đang nằm ngoài khoảng nghe 3D.

## 15. Bài tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu. Các tình huống độc lập, không cộng dồn kết quả giữa bài.

### Bài 1 — Chọn Load Type

Một tiếng bấm nút dài 0,08 giây cần phát gần như ngay lập tức, được dùng ở mọi menu. Một track nhạc dài 150 giây chỉ có một nguồn phát. Hãy chọn Load Type **để thử đầu tiên** cho từng clip và giải thích hai đánh đổi chính.

### Bài 2 — Phân biệt định dạng nguồn và định dạng build

Một người nói: “Tôi đã import `footstep.wav` nên dữ liệu trong build chắc chắn là PCM, không cần nhìn Inspector”. Câu này đúng không? Nêu nơi kiểm tra cấu hình cuối.

### Bài 3 — Sample rate và mono

Bạn có tiếng bước chân stereo nhưng chỉ cần một nguồn 3D tại chân nhân vật, và một bản nhạc nền stereo có phối khí hai kênh. Clip nào nên thử **Force To Mono**, clip nào nên giữ stereo? Vì sao không giảm sample rate hàng loạt?

### Bài 4 — Tính dung lượng PCM

Một clip mono dài **10 giây**, sample rate **22.050 Hz**, giả định dữ liệu **16-bit PCM**. Tính kích thước PCM thô bằng byte và xấp xỉ KiB. Có thể xem kết quả này là RAM Unity luôn sử dụng không?

### Bài 5 — Preload và background loading

Một clip voice 20 giây tắt Preload, bật Load In Background. Người chơi mở hội thoại và script gọi `LoadAudioData()` rồi `Play()` ngay lập tức. Rủi ro gì? Cách nào giúp chuẩn bị clip có kiểm soát?

### Bài 6 — Streaming và network

Một developer chọn `Streaming` trong AudioClip Inspector và cho rằng bài nhạc sẽ được tải dần từ URL khi chơi. Sai ở đâu? Nếu cần tải nhạc từ server, hệ thống nào khác cần có?

### Bài 7 — Platform override

Một `.ogg` nguồn 3 MB được import với settings khác nhau giữa Standalone và Android. Vì sao Build Size, chất lượng và DSP CPU có thể không giống nhau? Cần đo ở đâu trước khi chốt?

### Bài 8 — Nhiều voices

20 NPC cùng phát tiếng súng Vorbis dạng `Compressed In Memory`, Audio CPU tăng. Đề xuất **ba** điều chỉnh có thể thử mà không làm thay đổi logic bắn trong game.

### Tự đối chiếu

1. **Bài 1:** UI click: thử `Decompress On Load` (thường kèm PCM và preload) để tránh decode lúc bấm. BGM dài: thử `Streaming` để giảm RAM, nhưng phải đo I/O, Streaming CPU và độ trễ đầu track.
2. **Bài 2:** Không. Unity có thể tái mã hóa theo `Compression Format` và platform override. Xem AudioClip Import Settings của **đúng Build Target** và kiểm tra build.
3. **Bài 3:** Footstep là ứng viên Force To Mono; nhạc nền thường giữ stereo. Giảm sample rate có thể mất tần số cao và chất lượng, nên dùng Preserve/Optimize/Override theo nội dung và nghe thử.
4. **Bài 4:** `22.050 × 1 × 2 × 10 = 441.000 bytes ≈ 430,7 KiB`. Không; RAM runtime còn tùy biểu diễn dữ liệu, load type, buffer và nền tảng.
5. **Bài 5:** Dữ liệu có thể vẫn Loading nên yêu cầu phát có thể bị trì hoãn. Chuẩn bị trước khi mở UI, kiểm tra `AudioClip.loadState` và chỉ dùng clip khi Loaded theo chính sách gameplay; có fallback/timeout.
6. **Bài 6:** Streaming của AudioClip là đọc theo luồng từ dữ liệu runtime, không tự tạo HTTP downloader. Cần hệ tải nguồn từ mạng (ví dụ `UnityWebRequestMultimedia.GetAudioClip` khi phù hợp), cache và quản lý vòng đời riêng.
7. **Bài 7:** Format/codec nén, quality và khả năng giải mã khác giữa target. Build riêng và đo trên **Android thật** so với Standalone, kiểm RAM, DSP/Streaming CPU, chất lượng, độ trễ.
8. **Bài 8:** Thử PCM/ADPCM cho tiếng súng ngắn, giới hạn số voice/chống chồng, gộp/throttle âm xa theo ưu tiên; thêm profiling để xác minh CPU và RAM.

## 16. Checklist trước khi phát hành

- [ ] Mỗi nhóm âm thanh có **mục đích sử dụng** và **ngân sách RAM/CPU/độ trễ** rõ ràng.
- [ ] Không xem đuôi nguồn WAV/OGG/MP3 là kết luận về runtime Compression Format.
- [ ] SFX ngắn, phát thường xuyên được thử với Decompress On Load; clip dài được thử Compressed In Memory/Streaming.
- [ ] Kiểm tra **PCM, ADPCM, Vorbis/codec nền tảng** bằng nghe và đo, không chọn Quality tối đa theo quán tính.
- [ ] Force To Mono chỉ dùng khi channel stereo không có ý nghĩa; âm thanh không gian/nhạc được kiểm thử kỹ.
- [ ] Sample Rate Setting phù hợp, không giảm tần số hàng loạt làm mất chi tiết không mong muốn.
- [ ] Preload và Load In Background phản ánh thời điểm cần phát; clip quan trọng được chuẩn bị trước.
- [ ] Có xử lý `loadState`, lỗi nạp và quyền sở hữu/release AudioClip khi tải theo yêu cầu.
- [ ] Số voice đồng thời, AudioSource priority/mixer và âm lượng tổng không gây méo/giật.
- [ ] Platform override đã kiểm tra cho từng Build Target thực tế, không chỉ Editor.
- [ ] AudioClip Asset và tệp `.meta` được version control; không đứt tham chiếu trong Scene/Prefab.
- [ ] Profiler cho thấy bộ nhớ audio, DSP CPU, Streaming CPU/I/O trong ngân sách mục tiêu.
- [ ] Đã nghe bản build trên thiết bị đích, nhất là lần phát đầu, vòng lặp nhạc và chuyển cảnh.
- [ ] Quyền sử dụng tài nguyên âm thanh đã được xác nhận trước khi phân phối game.

## 17. Tài liệu tham khảo và ghi nhớ

Các trang tài liệu Unity về đặc tính import và vòng đời AudioClip:

- [Unity Manual — Audio file compression in Unity](https://docs.unity3d.com/ja/current/Manual/AudioFiles-compression.html).
- [Unity Manual — Audio Clip Import Settings (2023.2)](https://docs.unity3d.com/cn/2023.2/Manual/class-AudioClip.html).
- [Unity Scripting API — AudioClipLoadType](https://docs.unity3d.com/ja/current/ScriptReference/AudioClipLoadType.html).
- [Unity Scripting API — AudioClip.LoadAudioData](https://docs.unity3d.com/jp/current/ScriptReference/AudioClip.LoadAudioData.html).
- [Unity Scripting API — AudioImporterSampleSettings (Unity 6)](https://docs.unity3d.com/cn/6000.0/ScriptReference/AudioImporterSampleSettings.html).

Tên field/format có thể khác theo Unity Editor và Build Target; hãy xem **tài liệu đúng phiên bản dự án** khi giao diện hoặc API khác ví dụ.

**Ghi nhớ:** `Decompress On Load` ưu tiên **phát nhẹ CPU, đổi lại RAM**; `Compressed In Memory` ưu tiên **giữ dữ liệu nén trong RAM, đổi lại CPU giải mã**; `Streaming` ưu tiên **không giữ toàn bộ clip dài trong RAM, đổi lại I/O và CPU streaming**. **Compression Format** quyết định cách mã hóa, còn **Sample Rate/Channel**, **Preload**, **Background Loading** và **platform override** quyết định thêm chất lượng và chi phí trong từng bối cảnh.

Với trò chơi Unity, lựa chọn tốt không đến từ một preset cố định mà từ **phân loại AudioClip theo nhu cầu**, **cấu hình import có chủ đích**, **kiểm thử lần phát đầu** và **đo Audio Profiler trên thiết bị đích**. Cách làm đó giữ tiếng thao tác phản hồi nhanh, nhạc nền ổn định và ngân sách RAM/CPU phù hợp khi Scene, GameObject và Prefab chứa ngày càng nhiều tài nguyên âm thanh.
