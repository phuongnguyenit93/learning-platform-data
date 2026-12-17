# Lựa chọn nén, streaming và chế độ tải clip theo nền tảng trong Unity

Một game có 50 tiếng bước chân, 10 hiệu ứng súng, vài trăm câu thoại và nhạc nền dài ba phút. Nếu để mọi `AudioClip` được giải nén sẵn, game có thể tốn RAM không cần thiết; nếu ép mọi clip thành **Streaming**, ổ đĩa phải phục vụ nhiều luồng đọc nhỏ và hiệu ứng cần phát tức thời có thể bị trễ. Nếu chọn dạng nén quá nặng, CPU giải mã và chất lượng âm thanh cũng có thể trở thành vấn đề trên thiết bị yếu.

Bài thuộc chương **Âm thanh** của module **GAME_UNITY** – phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, viết hành vi C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **đưa ra quyết định theo từng nhóm clip và nền tảng**, không chọn một cấu hình import duy nhất cho toàn dự án.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dung lượng file**, **bộ nhớ audio khi chạy**, **chi phí giải mã** và **I/O streaming**.
2. Chọn ba `Load Type`: **Decompress On Load**, **Compressed In Memory** và **Streaming**.
3. Đánh giá `Compression Format` như **PCM**, **ADPCM** và **Vorbis**, cùng các codec khác nếu nền tảng/phiên bản hỗ trợ.
4. Dùng `Preload Audio Data`, `Load In Background`, `AudioClip.LoadAudioData()` và `AudioClip.loadState` đúng vòng đời.
5. Phân biệt **Unity AudioClip Streaming từ bộ nhớ lưu trữ** với tải nội dung qua mạng/Addressables.
6. Tạo **platform overrides** có cơ sở cho desktop, mobile và các build target được hỗ trợ.
7. Giữ và giải phóng AudioClip/Addressables handle khi chuyển scene hoặc phát nhạc.
8. Xác minh lựa chọn bằng **Audio Profiler, Memory Profiler, CPU, thời gian bắt đầu phát và bộ nhớ trên Player build**.

## 2. Bốn ngân sách cần tối ưu đồng thời

Một lựa chọn import tốt phải đáp ứng **chất lượng nghe được**, thời gian bắt đầu phát và những ngân sách kỹ thuật sau:

| Ngân sách | Tài nguyên bị tiêu thụ | Dấu hiệu gặp vấn đề |
| --- | --- | --- |
| **Kích thước build/download** | File audio sau encode, asset bundle, gói cập nhật | Game/DLC quá lớn, tải nội dung chậm |
| **RAM runtime** | Clip đã giải nén hoặc dữ liệu nén đang cư trú, buffer | Memory peak cao, ứng dụng bị hệ điều hành đóng |
| **CPU decode/mix** | Giải mã codec, trộn nhiều voices, DSP/effects | Audio thread quá tải, dropout/crackle |
| **Disk I/O và thời gian khởi động** | Đọc file/buffer streaming, tải lần đầu, seek | Âm thanh phát muộn, giật khi chuyển scene |

~~~mermaid
flowchart TD
    A[Phân loại clip: độ dài, số lượng, tần suất] --> B[Chọn Compression Format]
    B --> C[Chọn Load Type]
    C --> D[Chọn Preload/Background]
    D --> E[Platform Override]
    E --> F[Build trên thiết bị đích]
    F --> G[Đo Audio CPU, RAM, I/O, latency, chất lượng]
    G --> H{Đạt ngân sách?}
    H -- Chưa --> B
    H -- Đạt --> I[Chốt cấu hình và ghi lại lý do]
~~~

Ví dụ tiếng nút UI cần **phát ngay** nhưng dài chưa đến một giây, còn nhạc nền dài ba phút có thể chấp nhận đọc theo buffer. Hai clip này không nên có cùng chính sách chỉ vì đều xuất hiện trong một scene.

## 3. Ba Load Type của AudioClip Importer

Trong **Inspector của asset âm thanh**, mục **Load Type** quyết định cách Unity giữ và cung cấp dữ liệu cho hệ audio. Tên vị trí trong Inspector có thể khác giữa phiên bản Unity và khi bật override theo platform.

| Load Type | Cách xử lý khái quát | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **Decompress On Load** | Giải nén dữ liệu âm thanh khi clip được load, giữ dữ liệu sẵn để phát | Chi phí decode lúc playback thấp, phản hồi tốt cho SFX ngắn | RAM có thể lớn, nhất là clip dài |
| **Compressed In Memory** | Giữ dữ liệu ở dạng nén trong RAM, giải mã khi phát | Tiết kiệm RAM so với giải nén toàn clip | Tăng CPU giải mã/mixing khi nhiều voices |
| **Streaming** | Đọc dữ liệu audio dần từ bộ nhớ lưu trữ qua buffer khi phát | Không cần giữ toàn bộ nội dung dài trong RAM | I/O, stream buffer, khởi động/seek và quản lý nhiều stream |

**Cả ba đều có thể đi cùng một định dạng nén phù hợp**, nhưng chi phí thực tế phụ thuộc codec, loại clip, nền tảng và Unity version. `Streaming` ở đây thường là **đọc từng phần của nội dung clip từ storage/cached bundle**, **không đồng nghĩa phát trực tiếp từ HTTP**.

### Decompress On Load

Phù hợp với âm thanh ngắn, được phát bất ngờ hoặc lặp nhiều lần: click UI, tiếng bước chân, tiếng bắn. Dữ liệu đã giải mã chiếm RAM, nhưng playback không phải giải mã nén nặng mỗi lần.

**Bẫy:** 200 câu thoại dài đều `Decompress On Load` có thể chiếm rất nhiều RAM ngay khi preload. Đừng chọn vì nhận xét “phát nhanh nhất” mà bỏ qua dung lượng.

### Compressed In Memory

Phù hợp các clip dài vừa phải, nhiều lựa chọn nhưng tại mỗi thời điểm chỉ một phần nhỏ được phát. Có thể tiết kiệm RAM, đổi lại CPU decode khi nhiều AudioSource/voices cùng phát.

**Bẫy:** một codec nén mạnh giúp giảm memory nhưng có thể tăng Audio CPU vào lúc chiến đấu có hàng chục SFX đồng thời.

### Streaming

Phù hợp với **nhạc nền dài**, ambient loop dài, voice line rất dài hoặc cutscene audio, nhất là khi chỉ có một vài stream đồng thời. Mỗi clip streaming vẫn có **overhead và buffer riêng**; không nên biến 50 tiếng bước chân thành 50 stream ngắn.

**Bẫy:** Streaming không loại bỏ hoàn toàn memory cost, không làm clip miễn phí CPU và không chắc loại bỏ thời gian chờ khi storage chậm. Lựa chọn này phải được thử trên máy có tốc độ I/O và chính sách lưu trữ tương đương thiết bị phát hành.

## 4. Compression Format: PCM, ADPCM, Vorbis và codec theo nền tảng

**Compression Format** quyết định cách dữ liệu được lưu; **Load Type** quyết định thời điểm/đường dữ liệu được giữ và phát. Đây là **hai trục khác nhau**.

| Format | Đặc tính điển hình | Khi cân nhắc |
| --- | --- | --- |
| **PCM** | Dữ liệu mẫu không nén hoặc gần dạng thô; phát ít tốn decode, dung lượng lớn | SFX rất ngắn cần latency thấp, âm thanh có budget RAM đủ |
| **ADPCM** | Nén có mất mát ở mức vừa phải, decode tương đối nhẹ | Bước chân, súng, impact nhiều lần khi chất lượng chấp nhận được |
| **Vorbis** | Nén có mất mát với tỉ lệ tốt, quality điều chỉnh được; cần CPU giải mã | Nhạc dài, thoại, ambient cần giảm kích thước |
| **Codec khác theo target** | Unity có thể cung cấp các format tùy platform/version | Chỉ chọn nếu Importer và Player build đúng target xác nhận hỗ trợ |

### ADPCM cho hiệu ứng ngắn

ADPCM thường là một phương án cân bằng giữa dung lượng và giải mã cho hiệu ứng như bước chân/súng, nhưng **không mặc định luôn cho âm thanh hay nhất**. Với ambience mềm hoặc giọng nói, cần nghe xem artefact có nhận thấy không; với tiếng va chạm gắt, méo có thể ít nổi bật hơn.

### Vorbis cho dữ liệu dài

Vorbis thường giảm build/download size đáng kể đối với nhạc và thoại. `Quality` cao hơn thường giúp giữ chi tiết âm thanh tốt hơn nhưng tăng kích thước và đôi khi ảnh hưởng chi phí decode. Không coi quality value trong Importer là đơn vị dB hay bitrate chính xác giống nhau cho mọi codec.

### PCM cho độ trễ thấp

PCM có lợi cho một số SFX nhỏ vì giảm nhu cầu giải mã tại lúc playback. Nhưng nếu clone một clip PCM dài thành nhiều instance hay preload cả bộ nhạc, memory dễ vượt ngân sách.

**Quy tắc:** không có bảng “Vorbis chỉ cho PC, ADPCM chỉ cho mobile” bất biến. Unity có thể dùng định dạng và đường giải mã khác nhau tùy phiên bản/graphics/audio platform; hãy đọc các lựa chọn **hiện có ở Platform Override** và nghe/đo bản build thật.

## 5. Tính nhanh bộ nhớ PCM để thấy rủi ro

Với PCM tuyến tính không nén, công thức ước lượng dữ liệu thô:

\[
\text{bytes} = \text{thời gian (giây)} \times
\text{sample rate (Hz)} \times
\text{số kênh} \times \text{bytes/mẫu/kênh}.
\]

Giả sử PCM **16-bit**, stereo, 48 kHz:

\[
1\ \text{giây} = 48\,000 \times 2 \times 2
= 192\,000\ \text{bytes} \approx 187.5\ \text{KiB}.
\]

| Clip giả định | Kênh/rate | PCM 16-bit xấp xỉ |
| --- | --- | ---: |
| Click 0,2 giây | Mono, 48 kHz | 19.200 bytes |
| SFX 1 giây | Mono, 48 kHz | 96.000 bytes |
| Thoại 10 giây | Mono, 48 kHz | 960.000 bytes |
| Nhạc 60 giây | Stereo, 48 kHz | 11,52 MB |
| Nhạc 180 giây | Stereo, 48 kHz | 34,56 MB |

**Đây là mô hình tính toán**, không phải báo cáo Unity runtime. Unity có thể dùng format nội bộ, buffer, metadata hoặc dữ liệu resampled với kích thước khác. Khi định cấu hình thật, hãy xem **Memory Profiler và Audio Profiler**.

### Force To Mono và Sample Rate

- **Force To Mono:** giảm số kênh có thể giúp giảm dung lượng và tránh stereo không cần thiết cho nhiều **3D SFX** có vị trí trong thế giới. Nhưng downmix có thể làm mất không gian stereo hoặc tạo vấn đề pha; phải nghe thử.
- **Sample Rate Setting:** giữ, tối ưu hoặc override sample rate theo tùy chọn Importer/version. Giảm sample rate có thể tiết kiệm dữ liệu nhưng giảm dải tần tái tạo; không ép toàn bộ audio về cùng giá trị thấp.
- Với voice đơn, mono thường là lựa chọn hợp lý; với nhạc stereo và ambience không gian, giữ stereo nếu mục tiêu nghệ thuật cần.
- **Normalize** khi Force To Mono, nếu Importer có tùy chọn này, ảnh hưởng loudness; phải kiểm tra headroom và AudioMixer.

**Không chỉ tối ưu theo megabyte.** Thay stereo → mono trên một bài nhạc giàu hiệu ứng không gian có thể làm mất chất lượng nhiều hơn lợi ích RAM.

## 6. Ma trận lựa chọn theo loại âm thanh

Bảng sau là **điểm xuất phát để đo**, không phải cấu hình tối ưu cho mọi game:

| Nhóm clip | Đặc tính | Format bắt đầu thử | Load Type bắt đầu thử |
| --- | --- | --- | --- |
| UI click/confirm | Rất ngắn, phát bất ngờ, phải phản hồi nhanh | PCM hoặc ADPCM | **Decompress On Load** |
| Footstep/impact | Ngắn, nhiều bản và dễ trùng nhau | ADPCM | **Decompress On Load**, cân nhắc budget RAM |
| Súng/nổ ngắn | Burst dày, nhiều voice | ADPCM hoặc PCM theo chất lượng | **Decompress On Load** với nhóm quan trọng |
| SFX môi trường vài giây | Không phát quá nhiều clip cùng lúc | ADPCM/Vorbis nghe thử | **Compressed In Memory** hoặc Decompress |
| Thoại ngắn | Mono, nhiều câu theo nhiệm vụ | Vorbis/ADPCM theo budget | **Compressed In Memory**, load theo đoạn |
| Thoại/cutscene dài | Ít clip cùng phát, thời gian dài | Vorbis | **Streaming** nếu phù hợp |
| Nhạc nền dài | 1–2 tracks hoạt động, stereo | Vorbis | **Streaming** |
| Ambient loop dài | Liên tục theo zone, đôi khi nhiều lớp | Vorbis hoặc định dạng phù hợp | **Streaming** hoặc Compressed In Memory, đo I/O |
| Warning cue quan trọng | Ngắn, phải phát ngay | PCM/ADPCM | Preload/Decompress để tránh trễ |

Nếu game mobile yếu có CPU audio quá tải khi 20 câu thoại ngắn phát cùng lúc, cần **giảm số voices đồng thời hoặc thay cấu hình**, không chỉ chuyển sang một codec khác. Nếu memory là nút thắt, Compressed In Memory/Streaming giúp theo cách khác nhau và vẫn phải đo.

## 7. Platform Overrides: không dùng một cấu hình cho mọi build

Trong AudioClip Inspector, bật **Override for [Platform]** ở các target bạn cần kiểm thử. Tùy Unity version và target, phần override có thể cung cấp Compression Format, Quality, Load Type, Sample Rate Setting và các tùy chọn liên quan. **Không tự suy rằng tất cả field đều override được ở mọi nền tảng.**

### Ví dụ chính sách cho một dự án

| Nhóm | Desktop PC | Mobile Android/iOS | Lý do |
| --- | --- | --- | --- |
| Click UI 0,1 s | PCM, Decompress | PCM/ADPCM, Decompress | Cần độ trễ thấp |
| 40 footsteps | ADPCM, Decompress | ADPCM, Decompress nếu RAM đủ | Tần suất phát cao |
| Thoại nhiệm vụ | Vorbis, Compressed In Memory | Vorbis/format supported, Compressed In Memory | Giảm RAM cho nhiều lựa chọn |
| Nhạc nền 3 phút | Vorbis, Streaming | Vorbis/format supported, Streaming | Tránh giữ cả track trong RAM |
| Loop ambience dài | Streaming hoặc Compressed | Streaming sau khi đo I/O hoặc Compressed nếu quá nhiều stream | Tùy concurrent streams và thiết bị |

**Đây là dữ liệu khởi đầu của bài tập, không phải tuyên bố codec hỗ trợ chắc chắn ở mọi Player.** Chọn các format thật sự có trong Inspector của target, build và kiểm tra bằng Profiler. Với console/XR/WebGL hoặc khi dùng nền tảng audio middleware, lập bảng riêng theo SDK/version.

### Hai điều cần tránh

1. Chọn cấu hình desktop tốt rồi mặc định mobile cũng có đủ CPU/RAM, đặc biệt khi thiết bị nóng lên.
2. Chọn “file càng nhỏ càng tốt” mà không đánh giá **độ trễ bắt đầu phát, chất lượng và CPU decode**.

Ghi lại Unity Editor version, audio import overrides, audio output configuration và target OS/device khi so benchmark.

## 8. Preload Audio Data và Load In Background

**Load Type** chưa trả lời hết câu hỏi **khi nào** clip được chuẩn bị sẵn. AudioClip Import Settings còn có:

| Tùy chọn | Ý nghĩa trong workflow | Lưu ý |
| --- | --- | --- |
| **Preload Audio Data** | Chuẩn bị dữ liệu khi asset được load, thay vì đợi yêu cầu thủ công | Không nên preload mọi clip dài nếu chỉ dùng cuối level |
| **Load In Background** | Cho phép loading không chặn toàn bộ luồng chính theo cơ chế Unity; kiểm tra `loadState` | Không bảo đảm âm thanh phát tức thì ngay sau `Load` |
| `AudioClip.LoadAudioData()` | Yêu cầu tải dữ liệu của clip khi ứng dụng quản lý thủ công | Phù hợp nhất với clip **không Streaming** cần warmup |
| `AudioClip.UnloadAudioData()` | Yêu cầu bỏ dữ liệu clip khỏi bộ nhớ khi không còn dùng | Chỉ gọi khi chắc **không owner nào khác đang cần** |
| `AudioClip.loadState` | Trạng thái Unloaded/Loading/Loaded/Failed | Dùng làm điều kiện sẵn sàng thay vì chờ số frame cố định |

### Phân biệt object và data

Một reference đến `AudioClip` có thể đã tồn tại nhưng **audio data chưa Loaded** nếu `Preload Audio Data` tắt. Vì vậy:

~~~text
AudioClip asset/reference đã có
        |
        +-- Preload Audio Data = true: chuẩn bị data theo import/lifecycle
        |
        +-- Preload Audio Data = false:
             LoadAudioData() khi cần
             chờ loadState = Loaded
             phát AudioSource
             UnloadAudioData() khi owner kết thúc
~~~

Với **Streaming**, hệ thống đọc buffer khi phát, không áp dụng chính sách “load toàn bộ clip vào RAM” như Decompress On Load. Hãy tránh viết vòng chờ “đã load hết bài nhạc streaming” trước khi Play, vì ý nghĩa của Streaming là không giữ toàn bộ dữ liệu cùng lúc.

**Đừng dùng một lệnh `UnloadAudioData()` để dọn clip đang được AudioSource khác phát.** Nếu cùng asset được nhiều nơi dùng, thiết kế owner/references trước khi thêm unload thủ công.

## 9. Ví dụ C#: nạp một câu thoại không Streaming theo yêu cầu

Tình huống: clip thoại dùng một lần trong hội thoại. Trong AudioClip Importer, chọn `Preload Audio Data = false`, Load Type **Compressed In Memory** hoặc **Decompress On Load** và tùy chọn Load In Background theo nhu cầu.

Mẫu `OnDemandVoicePlayer` sau phát **một câu tại một thời điểm**. Component giả định có quyền sở hữu riêng với dữ liệu clip này; không script nào khác tự động unload cùng asset.

~~~csharp
using System.Collections;
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class OnDemandVoicePlayer : MonoBehaviour
{
    [SerializeField] private AudioClip voiceClip;

    private AudioSource source;
    private bool loading;
    private bool loadedByThisOwner;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
    }

    public void PlayVoice()
    {
        if (loading || voiceClip == null)
            return;

        StartCoroutine(PrepareAndPlay());
    }

    private IEnumerator PrepareAndPlay()
    {
        loading = true;

        if (voiceClip.loadType != AudioClipLoadType.Streaming)
        {
            if (voiceClip.loadState == AudioDataLoadState.Unloaded)
            {
                bool requestAccepted = voiceClip.LoadAudioData();

                if (!requestAccepted)
                {
                    Debug.LogError(
                        "Không thể yêu cầu tải dữ liệu thoại.", this);
                    loading = false;
                    yield break;
                }

                loadedByThisOwner = true;
            }

            while (voiceClip.loadState == AudioDataLoadState.Loading)
                yield return null;

            if (voiceClip.loadState != AudioDataLoadState.Loaded)
            {
                Debug.LogError("AudioClip không Loaded.", this);
                loading = false;
                yield break;
            }
        }

        source.Stop();
        source.clip = voiceClip;
        source.Play();
        loading = false;
    }

    private void OnDisable()
    {
        StopAllCoroutines();
        loading = false;

        if (source != null)
        {
            source.Stop();
            source.clip = null;
        }

        // Giữ dữ liệu nếu object có thể enable lại.
    }

    private void OnDestroy()
    {
        if (source != null)
        {
            source.Stop();
            source.clip = null;
        }

        if (loadedByThisOwner && voiceClip != null &&
            voiceClip.loadState == AudioDataLoadState.Loaded)
        {
            voiceClip.UnloadAudioData();
        }
    }
}
~~~

### Cần hiểu giới hạn của ví dụ

- `LoadAudioData()` là **yêu cầu chuẩn bị dữ liệu**, không phải bảo đảm dữ liệu đã sẵn sàng đồng bộ. Code đợi `loadState` hoàn tất trước khi `Play()`.
- Code **không tải dữ liệu nguyên bài** cho Streaming. Nếu muốn phát một clip streaming bằng script này, `Play` cần dựa vào buffering của audio system và thời gian khởi động phải được test.
- `loadedByThisOwner` chỉ ghi rằng script đã yêu cầu load khi data đang Unloaded. Đây không phải hệ thống **reference count**: nếu có nhiều owner, cần quản lý tập trung và **không gọi UnloadAudioData tùy ý**.
- Trường hợp object bị Destroy **trong lúc dữ liệu còn Loading** cần policy cleanup rõ hơn ở manager bền vững; mẫu trên chỉ gọi unload khi đã Loaded. Với sản phẩm dùng nhiều clip async, nên để một **AudioBank owner tồn tại đến khi operation hoàn tất**, hoặc dùng cơ chế quản lý tài nguyên cấp session.
- `OnDisable` dừng phát và hủy coroutine; không unload vì component có thể bật lại. Nếu cần giảm memory ngay khi đóng menu/hội thoại, chuyển ownership sang một service biết lúc nào clip không còn được dùng.
- Để tránh độ trễ ở câu thoại đầu, warmup trong màn loading hoặc vài giây trước lúc có thoại; đừng đợi người chơi vừa bấm nút quan trọng mới bắt đầu đọc dữ liệu từ storage.

### Vì sao không dùng `PlayOneShot` trong ví dụ thoại?

`PlayOneShot` cho phép một AudioSource phát thêm clip mà không cần thay `source.clip`; hữu ích cho SFX ngắn. Với thoại cần tránh **hai câu nói chồng nhau**, `Stop()` rồi `source.clip = voiceClip` và `Play()` rõ ràng hơn. Nếu game yêu cầu voice queue, nên quản lý hàng đợi thoại ở hệ riêng.

## 10. Quản lý nhạc Streaming bằng Addressables

Một dự án nhiều scene có thể đóng nhạc dài dưới dạng **Addressable AudioClip** để tránh tham chiếu trực tiếp vào mọi scene. Khi đó có **hai vòng đời khác nhau**:

1. **Addressables handle**: quyền sở hữu asset và dependency bundle.
2. **AudioSource/stream playback**: trạng thái đang phát, buffer và nguồn âm thanh.

### Chuỗi load hợp lý

~~~mermaid
flowchart TD
    A[MusicOwner sống theo level] --> B[Addressables.LoadAssetAsync AudioClip]
    B --> C[Đợi operation thành công]
    C --> D[AudioSource.clip / Play]
    D --> E[Level kết thúc]
    E --> F[AudioSource.Stop + clip = null]
    F --> G[Addressables.Release(handle)]
~~~

Ví dụ `AddressableMusicOwner.cs` giả định package **Addressables** đã được cài và music key trỏ tới một AudioClip được đánh dấu Addressable.

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

[RequireComponent(typeof(AudioSource))]
public sealed class AddressableMusicOwner : MonoBehaviour
{
    [SerializeField] private string musicAddress =
        "music/level-forest";

    private AudioSource source;
    private AsyncOperationHandle<AudioClip> clipHandle;
    private bool ownsHandle;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
    }

    private IEnumerator Start()
    {
        if (string.IsNullOrWhiteSpace(musicAddress))
            yield break;

        clipHandle = Addressables.LoadAssetAsync<AudioClip>(
            musicAddress);
        ownsHandle = true;

        yield return clipHandle;

        if (!ownsHandle || !clipHandle.IsValid())
            yield break;

        if (clipHandle.Status == AsyncOperationStatus.Succeeded &&
            isActiveAndEnabled)
        {
            source.clip = clipHandle.Result;
            source.loop = true;
            source.Play();
        }
        else if (clipHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogError(
                $"Không tải được nhạc: {musicAddress}", this);
        }
    }

    private void OnDisable()
    {
        if (source != null)
            source.Stop();
    }

    private void OnDestroy()
    {
        if (source != null)
        {
            source.Stop();
            source.clip = null;
        }

        if (ownsHandle && clipHandle.IsValid())
            Addressables.Release(clipHandle);

        ownsHandle = false;
    }
}
~~~

**Phạm vi thiết kế:** đặt component trên **LevelRoot được Destroy khi rời Level**, không chỉ disable để kỳ vọng clip được release. Nếu level chỉ bị SetActive(false), handle vẫn được giữ để sử dụng lại; đó là một policy có chủ đích.

**Streaming không phải HTTP streaming:** nếu Addressables bundle nằm remote, Unity phải lấy nội dung cần thiết theo quy trình Addressables/catalog/cache trước khi clip có thể được sử dụng theo cách đã import. `AudioClip.loadType = Streaming` không có nghĩa `AudioSource.Play` tự tải từng byte trực tiếp từ CDN qua HTTP như một dịch vụ radio. Nếu cần media **phát trực tiếp qua mạng**, đó là một bài toán khác (network download/decode, buffering, error/retry, bản quyền và hỗ trợ platform).

**Lưu ý khi async:** release operation đang chạy không bảo đảm hủy mạng tức thì. Với trình quản lý nhạc chuyển track liên tục, cần pending-handle ownership và generation ID để không phát nhạc của scene cũ khi request đến muộn. Ví dụ trên chỉ quản lý một clip/owner, không tự chuyển track.

## 11. Số lượng voices, AudioSource và AudioMixer cũng quan trọng

Việc chọn đúng nén và Load Type sẽ không đủ nếu game phát 100 SFX trong cùng frame.

### Audio voices và giới hạn

- Một `AudioSource.PlayOneShot` có thể cho nhiều tiếng chồng lên; nhiều voices khiến CPU mixing, DSP và decode tăng.
- Unity Audio settings có các tham số như **Max Real Voices/Max Virtual Voices** tùy phiên bản, platform và project configuration.
- Khi vượt giới hạn, một số sources có thể bị virtualized hoặc không phát nghe được như dự kiến; đó không phải lỗi Compression Format.
- Dùng **priority và voice budget**: UI feedback/đòn nguy hiểm quan trọng ưu tiên hơn tiếng bước chân của kẻ địch ở rất xa.
- Với 3D SFX, bật **spatialBlend** phù hợp, kiểm tra rolloff/min/max distance và culling âm thanh xa. Mono source thường thuận lợi cho một nguồn vị trí cụ thể.
- Đừng tạo một AudioSource GameObject mới mỗi lần footstep nếu có thể dùng pool hoặc AudioSource có vòng đời rõ.

### AudioMixer xử lý sau decoding

`AudioMixer` giúp điều chỉnh Master/Music/SFX/Voice, thêm ducking/DSP/effects. Nhưng thay AudioMixer group không làm một file nén Vorbis tự trở thành PCM trong RAM. **Import format/load policy, decoder, playback voices và mix/effects là những chi phí khác nhau**.

### Khi phát đồng thời nhiều nhạc nền

Nếu cần crossfade hai bài nhạc streaming, trong một giai đoạn sẽ có **hai streams và hai AudioSources** hoạt động. Đo peak I/O và CPU thời điểm chuyển bài; có thể cần prefetch và dùng `AudioSettings.dspTime`/`PlayScheduled` khi yêu cầu đồng bộ nhịp hoặc chuyển không bị gap. Không mặc định loop streaming luôn seamless: encoder padding/clip import có thể gây khoảng hở nghe được; phải thử đúng bản build.

## 12. Khi nào preload, cache, stream hoặc bỏ clip khỏi bộ nhớ?

Một chiến lược tốt đi theo **vòng đời sử dụng**:

| Phạm vi | Nội dung | Khởi tạo | Kết thúc |
| --- | --- | --- | --- |
| Bootstrap/UI | Click, confirm, error alert | Preload sớm | Khi thoát ứng dụng hoặc bỏ UI hoàn toàn |
| Gameplay shared | Steps, shots, hit reactions | Tải trước gameplay | Khi rời gameplay session |
| Level-specific | Kẻ địch/ambience riêng level | Trong loading screen | Sau khi scene/owner kết thúc |
| Cutscene | Thoại dài, hiệu ứng đặc biệt | Preload vài giây trước cutscene | Sau cutscene, không còn nguồn phát |
| Music track | Nhạc theo level/zone | Prefetch theo chuyển cảnh | Stop và release khi thay track |
| Optional voice packs | Gói ngôn ngữ ít dùng | Khi người chơi chọn locale | Khi đổi locale và không còn playback |

**Preload Audio Data** không thay thế cơ chế quản lý bundle/scene. Nếu clip được Addressables load, việc `Addressables.Release(handle)` là trách nhiệm của owner. Nếu clip được load thủ công với `LoadAudioData()`, cần chính sách cho `UnloadAudioData()`. Đừng vừa release AssetBundle sớm vừa giữ một AudioSource trỏ vào clip chưa còn bảo đảm sở hữu.

### Dọn đúng thứ tự

1. Dừng playback đang dùng clip.
2. Bỏ `AudioSource.clip` khi thực sự rời owner.
3. Đảm bảo không có hệ khác giữ hoặc phát clip.
4. Release handle/UnloadAudioData do owner sở hữu.
5. Nếu dùng pool, quyết định rõ pool còn giữ hay đã kết thúc; SetActive(false) không tương đương unload.

Giải phóng một handle không nhất thiết làm RAM giảm ngay trong cùng frame vì cache/buffer, asset references và cơ chế unload của Unity còn ảnh hưởng.

## 13. Quy trình đo trên từng nền tảng

### Chuẩn bị hai bộ clip đại diện

Tạo **bộ SFX ngắn** (footstep/weapon/UI, ít nhất 30 clip) và **bộ clip dài** (hai bản nhạc 2–3 phút, một câu thoại dài). Với mỗi nhóm, giữ nội dung nguồn và số voices giống nhau, chỉ thay Import Settings giữa các lượt benchmark.

### Ma trận thử nghiệm

| Biến | Mức cần thử | Chỉ số cần ghi |
| --- | --- | --- |
| Load Type | Decompress / Compressed / Streaming | Audio memory, CPU, thời gian bắt đầu |
| Compression Format | PCM / ADPCM / Vorbis nếu được hỗ trợ | Build size, artefact, CPU |
| Preload | Bật / tắt (clip non-streaming) | Loading time, RAM đầu level, delay first play |
| Load In Background | Bật / tắt theo import/version | Main-thread stall, trạng thái Loading |
| Channels | Mono / Stereo | Memory, spatial perception |
| Quality/Sample Rate | 2–3 profile có thể chấp nhận | Chất lượng nghe, kích thước, CPU |
| Platform | Desktop và mobile target | Audio thread, thermal, I/O, cache |

### Các bước đo

1. Ghi **Unity Editor version, platform target, Audio Importer overrides, Audio settings và thiết bị**.
2. Build Player, ghi kích thước build/download và asset size.
3. Chạy màn đầu level, ghi **peak memory** và thời gian load lần đầu.
4. Phát 30 tiếng bước chân liên tiếp; đo CPU, số voices, GC và lỗi dropout.
5. Phát 10–20 hiệu ứng đồng thời (đúng số voices ở mọi lượt) để đánh giá CPU decode.
6. Chuyển giữa hai nhạc nền streaming, đo độ trễ start/seek/loop và I/O.
7. Chuyển scene rồi quay lại; kiểm tra memory có tăng do handles/AudioSources không được release.
8. Chạy trên thiết bị di động yếu nhất cần hỗ trợ, cả khi thiết bị đã nóng/làm việc lâu.
9. Ghi **chất lượng cảm nhận** trên tai nghe/loa đại diện, không chỉ kích thước file.
10. Chốt chính sách khác nhau giữa Desktop/Mobile chỉ khi có số đo hỗ trợ.

### Công cụ

| Công cụ | Dùng để |
| --- | --- |
| **Unity Profiler – Audio module** | Voices, audio memory, DSP CPU, streaming CPU, sources |
| **Profiler Timeline/CPU** | Asset loading/main thread spikes khi preload hoặc khởi tạo AudioSource |
| **Memory Profiler** | Clip assets, Native Audio memory, dấu hiệu giữ references |
| **Build size report / artifact size** | So dung lượng content theo compression settings |
| **Log/timer của game** | Thời gian từ yêu cầu Play đến khi thực sự nghe được, cần đo/suy luận thận trọng |
| **Thiết bị đích + tai nghe** | Crackle, dropout, độ méo, cảm nhận và nhiệt/điện năng |

**FPS ổn định không chứng minh audio tốt.** Audio có buffer/thread riêng; dropouts có thể xảy ra trong khi frame time nhìn vẫn bình thường. Cần quan sát Audio Profiler và nghe thử thực tế.

## 14. Cách đọc kết quả giả định

Giả sử một máy mobile có kết quả **minh họa, không phải benchmark Unity**:

| Cấu hình | Audio data memory | Audio CPU trong trận | First-play delay | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| 40 SFX ngắn, PCM + Decompress | 12 MB | 2,1 ms | Rất nhỏ sau preload | RAM cao hơn |
| 40 SFX, ADPCM + Decompress | 12 MB | 2,1 ms | Rất nhỏ sau preload | Giảm disk size, RAM giải nén gần tương đương |
| 40 SFX, Vorbis + Compressed | 3 MB | 4,7 ms | Có thể có decode cost | Tiết kiệm RAM, CPU tăng |
| Nhạc 3 phút, Vorbis + Streaming | Buffer nhỏ hơn toàn clip | Tùy streaming/decode | Có thể cần prefetch | Hợp lý cho track dài |

Các con số hoàn toàn **giả định để luyện phân tích**; RAM khi Decompress phụ thuộc dữ liệu PCM sau giải nén, nên **chọn ADPCM thay PCM không nhất thiết giảm RAM khi Load Type vẫn Decompress On Load**. Tính đúng này thường bị bỏ sót nếu chỉ nhìn kích thước file nén.

Nếu CPU Audio cao và memory còn dư, thử Decompress On Load cho **những SFX được phát thường xuyên**, thay vì bỏ streaming của nhạc dài. Nếu RAM cao nhưng CPU còn dư, chuyển các thoại ít dùng sang Compressed In Memory hoặc Streaming tùy thời lượng/concurrency.

## 15. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Nhạc dài làm RAM tăng mạnh | Decompress On Load cho clip nhiều phút | Thử Streaming, đo Audio/Native memory |
| SFX click phát trễ ở lần đầu | Preload tắt, load/decode chỉ khi cần | Warmup clip trước khi mở menu |
| Audio thread quá tải khi combat | Nhiều voices + Vorbis decode/DSP | Giảm concurrency, thử ADPCM/Decompress |
| Streaming music bị giật | I/O và buffer, nhiều streaming clips cùng lúc | Profile Streaming CPU/I/O, giảm số stream |
| Clip nhỏ vẫn tốn memory | Mỗi stream có overhead/buffer riêng | Không dùng Streaming cho mọi SFX nhỏ |
| Build nhỏ nhưng RAM không giảm | Format nén đổi, Load Type vẫn Decompress | Đo decoded memory, không chỉ build bytes |
| Tiếng thoại bị méo | Compression Quality thấp/mono downmix không hợp | AB listen test, tăng quality hoặc đổi format |
| SFX vị trí trong game nghe khó định hướng | Stereo clip / 3D settings chưa phù hợp | Test mono, spatialBlend, rolloff |
| AudioMixer volume không đúng | AudioSource route sai group hoặc fader bị chỉnh nơi khác | Kiểm tra routing và owner |
| Clip không Play khi preload off | Audio data đang Unloaded/Loading | Gọi LoadAudioData và đợi loadState |
| Unload clip làm âm thanh khác ngắt | Shared AudioClip bị UnloadAudioData sớm | Quản lý reference owner tập trung |
| Scene chuyển mà nhạc cũ còn | Persistent AudioSource/Addressables handle | Stop, clip=null, Release đúng owner |
| Remote music chưa thể phát offline | Bundle Addressables remote chưa download/cache | Preload, fallback local, xử lý lỗi mạng |
| Desktop tốt, mobile crackle | CPU audio/I/O khác, platform override chưa hợp lý | Thử trên mobile Player và Audio Profiler |
| Dùng Streaming mà nghĩ là radio HTTP | Nhầm AudioClip stream với network stream | Kiểm tra nguồn dữ liệu, cache/CDN và playback path |
| Loop nhạc có tiếng ngắt | Padding/encode/seek/clip setup | Kiểm tra loop points, codec, streaming buffer |

**Trình tự debug:** audio clip có được load không → `loadState` thế nào → AudioSource có đang Play/đúng clip không → route vào AudioMixer đúng không → voices/buffer/CPU có quá tải không → platform override có thực sự được áp dụng trong Player build không.

## 16. Bài thực hành: tối ưu 40 SFX và một bản nhạc 3 phút

**Bối cảnh:** game Unity có Main Menu, Gameplay và Level02. Trong gameplay có 40 clip footstep/impact/gun SFX, một bài nhạc 3 phút, hai câu thoại dài và một AudioMixer chia Master/Music/SFX/Voice. Dự án cần một **desktop build** và một **mobile build** (hoặc target thiết bị yếu nhất bạn có).

### Dữ kiện

| Nội dung | Số lượng/độ dài | Đặc tính |
| --- | --- | --- |
| Footsteps | 20 × 0,25 s | Phát rất thường xuyên, 3D |
| Weapon/Impact | 20 × 0,8 s | Burst nhiều voices |
| Main Music | 1 × 180 s | Stereo, loop |
| Dialogue | 2 × 45 s | Mono, phát theo cutscene |
| Concurrent SFX thử tải | 12 voices | Cùng điều kiện ở các cấu hình |
| Bản build | Desktop và Mobile | Ghi Unity/package/OS/device |
| Chỉ tiêu | Không delay UI/hit feedback rõ, không dropout; memory trong ngân sách | Đo chứ không phỏng đoán |

### Bước 1: tạo nhóm import

- **SFX A:** PCM + Decompress On Load + Preload bật.
- **SFX B:** ADPCM + Decompress On Load + Preload bật.
- **SFX C:** Vorbis + Compressed In Memory + Preload bật nếu codec/target hỗ trợ.
- **Music:** Vorbis + Streaming.
- **Dialogue:** Vorbis + Compressed In Memory hoặc Streaming, dựa trên chi phí đo và tần suất.

Những cấu hình này dùng để so sánh **với cùng audio source files**, không bắt buộc mọi nền tảng có đầy đủ tùy chọn giống nhau.

### Bước 2: test vòng đời

1. Đưa SFX shared vào GameplaySession owner, không chỉ vào một enemy prefab.
2. Dùng một `AudioSource` hoặc pool có giới hạn cho các SFX ngắn, tránh tạo/destroy AudioSource liên tục.
3. Chuẩn bị Music trước khi chuyển Level02; nếu Addressable, giữ handle cho tới lúc ngừng phát và release.
4. Thử `OnDemandVoicePlayer` với một clip thoại non-streaming có `Preload Audio Data` tắt. Xác nhận code chờ loadState = Loaded.
5. Thử đóng thoại/chuyển scene ngay khi clip còn loading; ghi rõ chính sách cleanup.
6. Trở về Main Menu, xác minh không giữ nhạc/clip đặc thù Level02 nếu không còn cần.

### Bước 3: đo và so sánh

| Thử nghiệm | Build size/clip | RAM peak | Audio CPU peak | First play delay | Nghe được? |
| --- | --- | --- | --- | --- | --- |
| SFX PCM + Decompress | … | … | … | … | … |
| SFX ADPCM + Decompress | … | … | … | … | … |
| SFX Vorbis + Compressed | … | … | … | … | … |
| Music Vorbis + Streaming | … | … | … | … | … |
| Dialogue On-demand | … | … | … | … | … |

### Điều kiện nghiệm thu

- Mọi hiệu ứng gameplay quan trọng phát đúng nhịp trong giới hạn có thể nghe chấp nhận.
- Menu/UI không bị trễ tiếng click ở lần dùng đầu.
- Không có crackle/dropout khi phát 12 voices trong scene thử.
- RAM/Audio CPU không vượt ngân sách thiết bị đã định.
- Đã đo rõ sự khác nhau giữa **disk/download size** và **decoded memory**.
- Nhạc Streaming không tạo quá nhiều I/O hoặc delay không phù hợp.
- Tắt/đổi scene không còn clip/Addressables handle mồ côi.
- Có bảng **Desktop vs Mobile**, giải thích khi nào override khác nhau.
- Các lựa chọn được xác nhận trong **Player build**, không chỉ Inspector/Editor.

## 17. Câu hỏi ôn tập

1. `Compression Format` và `Load Type` khác nhau ở điểm nào?
2. Vì sao PCM có thể giảm CPU decode nhưng tăng RAM/build size?
3. Tại sao đổi PCM → ADPCM mà vẫn dùng Decompress On Load có thể **không giảm nhiều RAM runtime**?
4. Khi nào Compressed In Memory đáng thử hơn Decompress On Load?
5. Vì sao Streaming không phù hợp cho hàng chục click/footstep ngắn?
6. AudioClip Streaming của Unity có đồng nghĩa stream trực tiếp từ HTTP/CDN không?
7. `Preload Audio Data` khác `Load In Background` như thế nào?
8. `AudioClip.loadState` giúp tránh lỗi nào khi gọi `LoadAudioData()`?
9. Vì sao phải có một owner khi muốn `UnloadAudioData()`?
10. Vì sao Mono thường hợp lý cho tiếng bước chân 3D nhưng chưa chắc phù hợp nhạc nền?
11. Kích thước PCM stereo 16-bit 48 kHz một phút xấp xỉ bao nhiêu MB?
12. Vì sao phải tạo Platform Overrides và thử nghiệm trên thiết bị đích?
13. Nếu Audio CPU cao khi combat, bạn sẽ kiểm tra import format hay số voices trước? Vì sao?
14. AudioSource, AudioMixer, decoder và clip data đóng vai trò khác nhau như thế nào?
15. Tại sao release Addressables handle không hoàn toàn giống dừng AudioSource?
16. Khi phát hai bài nhạc cùng lúc để crossfade, cần tính thêm chi phí gì?
17. Những công cụ và chỉ số nào chứng minh một cấu hình nén/tải tốt hơn trên mobile?

**Kết luận:** Chọn nén và tải AudioClip là quyết định kết hợp **thời lượng, số voices, tần suất phát, chất lượng, RAM, CPU, I/O và nền tảng**. SFX ngắn thường được lợi khi sẵn dữ liệu giải mã, clip dài có thể phù hợp với Streaming, còn Compressed In Memory là lựa chọn cân bằng khi memory quan trọng hơn một phần CPU decode. Hãy phân biệt dữ liệu clip với Addressables/network delivery, quản lý vòng đời theo scene/session và chốt cấu hình bằng **Audio Profiler, Memory Profiler cùng thử nghiệm trên Player build thiết bị đích**.

