# Phân biệt âm thanh 2D, 3D và suy giảm theo khoảng cách trong Unity

Một tiếng **bấm nút Pause** phải nghe rõ dù nhân vật đang ở đâu; tiếng **nổ phía sau bức tường** nên có cảm giác phát ra từ vị trí đó và nhỏ dần khi người chơi đi xa; còn nhạc nền thường không được nhỏ đi chỉ vì camera dịch chuyển. Nếu gán tất cả AudioSource cùng một kiểu phát, người chơi có thể nghe tiếng nổ to như nhau trên toàn bản đồ hoặc thấy nhạc nền thay đổi âm lượng bất thường khi camera di chuyển.

Bài thuộc chương **Âm thanh** của **GAME_UNITY** — phát triển và phát hành trò chơi với Scene, GameObject/prefab, C# và MonoBehaviour, tích hợp hình ảnh, vật lý, âm thanh và đo hiệu năng trên thiết bị đích. Ta tập trung vào **AudioSource 2D/3D, AudioListener, suy giảm âm lượng theo khoảng cách (distance attenuation/rolloff)**, cách tạo prefab phát âm thanh trong thế giới và kiểm thử. Các phần về AudioMixer, vật cản, Doppler và tối ưu được trình bày đúng mức để tránh nhầm chúng với chức năng suy giảm khoảng cách.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **âm thanh 2D** không phụ thuộc vị trí thế giới với **âm thanh 3D** được định vị tương đối với AudioListener.
2. Hiểu ý nghĩa của `AudioSource.spatialBlend`, `volume`, `minDistance`, `maxDistance` và `rolloffMode`.
3. So sánh **Logarithmic**, **Linear** và **Custom Rolloff**, nhận biết khi nào Max Distance không có nghĩa là cắt âm hoàn toàn.
4. Tổ chức AudioListener, camera, prefab emitter và AudioMixer để âm thanh đúng vị trí và có mức âm lượng cân đối.
5. Phân biệt **giảm âm theo khoảng cách**, **che khuất bởi tường**, **hướng phát âm**, **Doppler** và **xử lý spatializer bên ngoài**.
6. Viết script C# cấu hình nguồn phát, phát hiệu ứng 3D tại tọa độ va chạm và tùy chọn kiểm tra vật cản bằng Physics.Raycast.
7. Tính một mô hình suy giảm tuyến tính đơn giản, kiểm thử EditMode và xác minh nghe thử trong PlayMode/build trên thiết bị thật.

## 2. Âm thanh 2D và 3D khác nhau ở đâu?

| Tiêu chí | Âm thanh 2D | Âm thanh 3D |
| --- | --- | --- |
| `AudioSource.spatialBlend` | `0`: hoàn toàn 2D | `1`: hoàn toàn 3D |
| Ảnh hưởng của khoảng cách đến listener | Không áp dụng suy giảm khoảng cách kiểu 3D | Có thể giảm âm theo Distance Rolloff |
| Vị trí nguồn phát trong world | Không dùng để tính khoảng cách 3D | Quan trọng: trái/phải/trước/sau và gần/xa tương đối với listener |
| Ví dụ thường gặp | Menu click, thông báo HUD, phần lớn nhạc nền | Tiếng bước chân NPC, tiếng nổ, tiếng máy móc trong Scene |
| Dùng AudioMixer để điều chỉnh | Có | Có |
| Có thể áp hiệu ứng/filter khác | Có, tùy thiết lập | Có, tùy thiết lập |

`spatialBlend` nhận giá trị **0 đến 1**. Những giá trị ở giữa trộn hai cách xử lý 2D/3D theo cơ chế Unity; không nên coi `0.5` đơn giản là “bán kính nghe bằng một nửa”. Với âm thanh cần định vị rõ, thường bắt đầu thử ở **1**; với UI không có vị trí không gian, thử ở **0**.

~~~text
                     AudioListener (camera/player)
                               👂
                               |
         Enemy_A  🔊 ---- gần --+--------- xa ---- 🔊 Enemy_B
                               |
                           UI Click  ♪
                     (âm 2D, không gắn vị trí)

Âm thanh 3D: độ lớn/vị trí nghe thay đổi khi listener di chuyển.
Âm thanh 2D: không suy giảm theo khoảng cách world đến listener.
~~~

**2D không đồng nghĩa “phát bằng hai loa”** và 3D không bắt buộc có hệ loa vòm: đây là **chế độ không gian hóa trong Unity**, không phải số kênh của file âm thanh. Một AudioClip mono có thể phát ở chế độ 2D; một clip stereo có thể gán AudioSource 3D nhưng cần kiểm tra mức định vị và `spread`.

### 2.1. Những câu hỏi nên hỏi trước khi gắn AudioSource

- Âm thanh thuộc **giao diện** hay một **vật thể cụ thể trong thế giới**?
- Người chơi cần **xác định hướng** của nguồn phát để phản ứng gameplay không?
- Có cần nghe từ xa không, hoặc chỉ trong một vùng bán kính?
- Nguồn phát đứng yên, di chuyển cùng Enemy, hay chỉ xuất hiện một lần tại điểm va chạm?
- Khi camera thay đổi vị trí nhưng Player không đổi, âm thanh cần thay đổi theo **camera** hay theo **tai của nhân vật**?

Câu cuối là quyết định kiến trúc: AudioListener nằm trên camera hay player sẽ làm khoảng cách và hướng nghe khác nhau, đặc biệt trong game góc nhìn thứ ba có camera cách nhân vật nhiều mét.

## 3. AudioListener: một điểm nghe trong không gian

`AudioListener` đại diện vị trí và hướng nghe. Với game thông thường, cần **một AudioListener đang active**. Khi tạo Scene mới, Main Camera thường có sẵn component này; nếu Player prefab cũng có AudioListener, bạn có thể gặp cảnh báo **“There are 2 audio listeners in the scene”**.

| Cách đặt listener | Điểm mạnh | Điều cần kiểm |
| --- | --- | --- |
| Trên Main Camera | Hướng trái/phải tương ứng góc nhìn; tiện cho nhiều game 3D. | Camera follow xa Player khiến tiếng gần Player nghe như ở xa. |
| Trên Player hoặc child tại đầu | Khoảng cách sát nhân vật hơn. | Hướng nghe có thể không trùng hướng camera; camera xoay mà listener không xoay tạo panning khó hiểu. |
| Trên AudioListener rig riêng | Có thể theo vị trí Player và xoay cùng camera theo yêu cầu. | Cần cập nhật rig nhất quán; không tạo thêm listener đang active. |

Đối với third-person, một phương án có chủ đích là **lấy vị trí nghe theo Player** và **hướng nghe theo camera**, nhưng phải test với toàn bộ hệ camera/cutscene. Không nên làm việc này bằng cách tạo **hai AudioListener**.

Với split-screen, nhiều camera không có nghĩa mặc nhiên được dùng nhiều AudioListener cùng lúc. Kiến trúc nghe cho multiplayer cục bộ phải chọn listener/mix phù hợp hoặc dùng hệ âm thanh chuyên biệt; ví dụ một người chơi không giải quyết vấn đề nhiều listener.

### 3.1. Vị trí, hướng và đơn vị thế giới

Unity tính khoảng cách từ vị trí AudioSource tới AudioListener theo **đơn vị world**. Team thường quy ước **1 unit ≈ 1 mét**, nhưng engine không tự xác minh tỷ lệ nội dung 3D đã tuân thủ quy ước đó. Nếu level được xây với nhân vật cao 15 units thay vì 1,8 units, `maxDistance = 15` có thể rất gần so với kích thước level.

Khi thiết lập rolloff, hãy lấy số liệu từ **khoảng cách gameplay thật**: khoảng cách giữa Player và cửa, hành lang, bán kính tiếng súng, vùng cảnh báo AI… thay vì sao chép một con số không phù hợp với scale của Scene.

## 4. AudioSource: cấu hình nền tảng cho 2D và 3D

Chọn GameObject chứa `AudioSource`. Các thuộc tính quan trọng:

| Thuộc tính | Vai trò | Cảnh báo |
| --- | --- | --- |
| `AudioClip` | Dữ liệu âm thanh cần phát. | Import settings quyết định nén/load type; không phải spatialBlend. |
| `Volume` | Hệ số âm lượng tuyến tính ở nguồn phát, thường `0–1`. | Không phải dB. |
| `Spatial Blend` | 0 = 2D, 1 = 3D, giữa hai giá trị là trộn. | Không tự thực hiện raycast xuyên tường. |
| `Min Distance` | Khoảng gần nơi âm 3D giữ mức đầy đủ theo các rolloff thông dụng. | Không phải “khoảng cách bắt đầu nghe”. |
| `Max Distance` | Tham số giới hạn/thang của rolloff. | Với **Logarithmic**, không mặc nhiên cắt âm ngay tại max. |
| `Volume Rolloff` | Logarithmic, Linear hoặc Custom. | Tác động khi phần 3D được sử dụng. |
| `Doppler Level` | Điều chỉnh hiệu ứng cao độ do chuyển động tương đối. | Khác với suy giảm volume theo khoảng cách. |
| `Spread` | Mở rộng góc stereo/multichannel trong xử lý không gian. | Có ý nghĩa tùy clip/output/spatialization. |
| `Spatialize` | Yêu cầu spatializer plugin nếu có cấu hình tương ứng. | Bật checkbox không tự tạo HRTF khi chưa có plugin phù hợp. |
| `Output` | Đưa AudioSource vào nhóm AudioMixer. | Có thể thêm gain/effects/snapshots sau bước suy giảm nguồn. |
| `Play On Awake / Loop` | Phát ngay khi bật / lặp clip. | SFX một lần thường không loop; ambience có thể loop. |

### 4.1. Bộ cấu hình thực tế ban đầu

**Tiếng click UI:** một AudioSource trong UI service, `spatialBlend = 0`, `playOnAwake = false`, `loop = false`. Định tuyến vào Mixer group `UI` nếu dự án có AudioMixer.

**Nhạc nền:** AudioSource `spatialBlend = 0`, `loop = true` (nếu đoạn nhạc thiết kế lặp), dùng Mixer group `Music` và quy tắc fade khi đổi Scene/menu. Nhạc có thể được quản lý bởi một service sống qua Scene, nhưng không nên tạo nhiều nguồn nhạc cùng phát ngoài ý muốn.

**Tiếng nổ tại vị trí va chạm:** tạo emitter AudioSource `spatialBlend = 1` tại **tọa độ va chạm**, đặt Min/Max Distance và Rolloff hợp lý, phát một lần rồi thu hồi đối tượng hoặc trả về pool.

**Tiếng máy móc trong nhà:** đặt AudioSource ở GameObject máy, `spatialBlend = 1`, `loop = true`, điều chỉnh rolloff theo kích thước phòng; bật/tắt khi máy đang hoạt động.

Với nguồn phát cần được cảm nhận là **một điểm xác định**, dùng **clip mono** thường dễ cho cảm giác định vị hơn. Stereo/multichannel có thể hữu ích cho ambience rộng, nhưng nên nghe thử vì sự khác biệt giữa stereo spread, 3D panning và các spatializer plugin.

## 5. Suy giảm theo khoảng cách: Min, Max và Rolloff

Trong môi trường game, âm thanh 3D thường giảm mức nghe khi listener đi xa. Unity cung cấp ba kiểu **Volume Rolloff**:

| Rolloff | Hành vi trực giác | Khi phù hợp |
| --- | --- | --- |
| **Logarithmic** | Ban đầu giảm tương đối nhanh, rồi tiếp tục giảm ở khoảng xa; phụ thuộc khoảng min/max. | Điểm xuất phát tự nhiên cho nhiều âm 3D. |
| **Linear** | Giảm đều từ Min Distance tới Max Distance, về rất nhỏ/0 theo mô hình tuyến tính. | Vùng nghe xác định, dễ ước lượng và test. |
| **Custom** | Dùng đường cong do tác giả đặt. | Âm cảnh báo, ambience và thiết kế gameplay cần mức nghe đặc biệt. |

**Cần nhớ:** với Unity **Logarithmic Rolloff**, `Max Distance` không phải một công tắc “vượt ranh giới là câm hoàn toàn”. Nó ảnh hưởng việc tính rolloff và giới hạn cách suy giảm, nhưng không nhất thiết đưa gain về 0 ngay tại max. Nếu game yêu cầu *cắt cứng ở 15 đơn vị*, hãy thiết kế điều kiện/curve rõ ràng và kiểm thử, thay vì chỉ nhập Max Distance rồi suy đoán.

### 5.1. Thí nghiệm bằng cách kéo listener

Giả sử một AudioSource tại `(0,0,0)`; listener di chuyển dọc trục X từ `x = 1` đến `x = 20`. Cài đặt:

~~~text
Spatial Blend = 1
Volume Rolloff = Linear
Min Distance = 2
Max Distance = 12
Volume = 1
~~~

Mô hình tuyến tính đơn giản cho gain do khoảng cách là:

\[
A(d) =
\begin{cases}
1, & d \leq d_{\min} \\
\dfrac{d_{\max}-d}{d_{\max}-d_{\min}}, &
d_{\min} < d < d_{\max} \\
0, & d \geq d_{\max}
\end{cases}
\]

Với `d_min = 2` và `d_max = 12`:

| Khoảng cách `d` | Gain tuyến tính minh họa | Diễn giải |
| ---: | ---: | --- |
| 1 | 1,00 | Còn ở vùng gần, chưa suy giảm. |
| 2 | 1,00 | Tại Min Distance. |
| 4 | 0,80 | Giảm còn khoảng 80% biên độ gốc. |
| 7 | 0,50 | Nửa biên độ theo mô hình tuyến tính. |
| 10 | 0,20 | Chỉ còn khoảng 20% biên độ. |
| 12 | 0,00 | Đạt điểm kết thúc đường tuyến tính. |
| 20 | 0,00 | Ngoài khoảng nghe theo mô hình Linear. |

Đây là **mô hình học tập cho Linear Rolloff**, không phải mã thay thế hoàn toàn pipeline trộn âm của Unity. Kết quả nghe thực chịu ảnh hưởng của `AudioSource.volume`, Mixer, độ lớn/normalization của AudioClip, hướng/kênh âm thanh và hệ xuất âm. Không lấy bảng này để suy ra âm lượng của **Logarithmic** hoặc **Custom**.

### 5.2. 3D không mặc nhiên che âm qua tường

Hai người chơi cùng cách nguồn nổ 5 units nhưng một người đứng **sau tường**: rolloff theo khoảng cách cho ra độ lớn cơ sở tương tự nếu khoảng cách bằng nhau. **Tường không tự giảm âm chỉ vì có Collider3D**.

Muốn âm bị che khuất, cần thêm cơ chế **occlusion**: Physics.Raycast/Linecast xác định vật cản, sau đó giảm gain hoặc áp low-pass filter. Đây là **lớp xử lý bổ sung**, không phải đặc tính tự động của `AudioSource.spatialBlend = 1`.

## 6. Hệ số âm lượng, dB và AudioMixer: đừng nhầm đơn vị

`AudioSource.volume` là **hệ số tuyến tính**. AudioMixer thường điều khiển mức gain bằng **decibel (dB)**.

Quan hệ gần đúng giữa gain biên độ `a` và decibel:

\[
\mathrm{dB} = 20\log_{10}(a),\qquad
a = 10^{\mathrm{dB}/20}
\]

| Gain biên độ | Mức dB xấp xỉ |
| ---: | ---: |
| 1,0 | 0 dB |
| 0,5 | -6,02 dB |
| 0,25 | -12,04 dB |
| 0,1 | -20 dB |

Giảm gain **từ 1 xuống 0,5 không tương đương “-50 dB”**. Ngược lại, `-6 dB` trong Mixer gần tương ứng **nửa biên độ**, nhưng cảm giác lớn nhỏ còn phụ thuộc tần số, âm gốc, loudness và thiết bị nghe.

Về mặt tư duy, âm phát ra có thể chịu nhiều tầng gain:

~~~text
AudioClip
    |
AudioSource.volume
    |
3D distance attenuation / spatialization
    |
AudioMixer group (SFX, Music, UI, Master)
    |
Device output, OS volume, loa/tai nghe
~~~

Không coi biểu đồ trên là thứ tự thực thi chi tiết của mọi phiên bản audio engine hay spatializer; nó là mô hình giúp phân biệt **các nơi có thể làm âm nhỏ đi**.

Với một Mixer có các group **Music, SFX, UI**, người chơi có thể chỉnh mức nhạc mà không phải đổi `AudioSource.volume` của tất cả AudioSource đang phát. Đồng thời, đừng đặt Master/SFX âm quá lớn để bù cho một rolloff sai — như vậy dễ gây clipping hoặc mất cân bằng.

## 7. C#: thử chuyển nguồn từ 2D sang 3D

Tạo file **`AudioSpatialModeDemo.cs`** và gắn vào GameObject có AudioSource. Gán clip phát thử trong Inspector. Có thể nối hai nút UI tới `Use2D()` và `Use3D()`, hoặc gọi bằng Context Menu trong Editor.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class AudioSpatialModeDemo : MonoBehaviour
{
    [SerializeField, Min(0.01f)]
    private float minDistance = 2f;

    [SerializeField, Min(0.1f)]
    private float maxDistance = 12f;

    private AudioSource source;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
        source.playOnAwake = false;
        source.loop = false;
    }

    [ContextMenu("Audio Test/Use 2D")]
    public void Use2D()
    {
        if (source == null) source = GetComponent<AudioSource>();
        source.spatialBlend = 0f;
        source.panStereo = 0f;
    }

    [ContextMenu("Audio Test/Use 3D Linear")]
    public void Use3D()
    {
        if (source == null) source = GetComponent<AudioSource>();

        source.spatialBlend = 1f;
        source.rolloffMode = AudioRolloffMode.Linear;
        source.minDistance = Mathf.Max(0.01f, minDistance);
        source.maxDistance = Mathf.Max(
            source.minDistance + 0.01f, maxDistance);
        source.dopplerLevel = 0f; // Tắt Doppler để nghe riêng rolloff.
    }

    [ContextMenu("Audio Test/Play")]
    public void Play()
    {
        if (source == null) source = GetComponent<AudioSource>();

        if (source.clip == null)
        {
            Debug.LogWarning("Chưa gán AudioClip thử nghiệm.", this);
            return;
        }

        source.Play();
    }
}
~~~

### Thử nghiệm có kiểm soát

1. Đặt AudioSource tại world `(0,0,0)`, AudioListener trên camera. Chọn `Use2D()` rồi `Play()`, đưa camera ra xa nhưng **không chỉnh OS/Mixer volume**.
2. Chọn `Use3D()`, `Play()` lại, đưa listener tới khoảng 2, 7 và 12 đơn vị; nghe sự thay đổi.
3. Xoay camera quanh emitter để cảm nhận vị trí trái/phải. Nếu chơi trên loa mono, cảm giác hướng có thể yếu hơn; thử tai nghe stereo.
4. Đổi Rolloff trong Inspector sang Logarithmic/Custom, nghe lại và ghi cảm nhận; đừng dùng bảng tuyến tính để dự đoán chính xác các chế độ khác.

`source.Play()` có thể bắt đầu lại clip nguồn của AudioSource; nếu bạn muốn nhiều tiếng phát **chồng lên nhau**, dùng `PlayOneShot` hoặc nhiều emitter với chính sách voice phù hợp. Một AudioSource đứng yên và PlayOneShot liên tục vẫn phát các tiếng **tại vị trí hiện tại của AudioSource** — đó chưa phải cách tạo nhiều tiếng nổ đồng thời ở các tọa độ khác nhau.

## 8. C#: phát âm thanh 3D đúng tọa độ gameplay

Với tiếng nổ, tiếng trúng đòn hay tiếng rơi đồ, hãy tạo **emitter tại điểm phát sinh sự kiện** thay vì phát mọi clip từ Player hoặc Main Camera.

Tạo prefab `OneShotAudioEmitter` chỉ gồm GameObject + AudioSource, cấu hình `Play On Awake = false`, `Loop = false`, output mixer group `SFX` và clip trống (hoặc clip chỉ dùng để test). Script dưới đây gắn vào một GameObject điều phối Scene.

~~~csharp
using UnityEngine;

public sealed class WorldSfxSpawner : MonoBehaviour
{
    [SerializeField] private AudioSource emitterPrefab;
    [SerializeField] private AudioClip explosionClip;

    [SerializeField, Min(0.01f)] private float minDistance = 2f;
    [SerializeField, Min(0.1f)] private float maxDistance = 20f;

    public void PlayExplosionAt(Vector3 worldPosition)
    {
        if (emitterPrefab == null || explosionClip == null)
        {
            Debug.LogWarning(
                "Thiếu emitter prefab hoặc explosion clip.", this);
            return;
        }

        AudioSource emitter = Instantiate(
            emitterPrefab, worldPosition, Quaternion.identity);

        emitter.playOnAwake = false;
        emitter.loop = false;
        emitter.spatialBlend = 1f;
        emitter.rolloffMode = AudioRolloffMode.Logarithmic;
        emitter.minDistance = Mathf.Max(0.01f, minDistance);
        emitter.maxDistance = Mathf.Max(
            emitter.minDistance + 0.01f, maxDistance);

        // Đảm bảo thời lượng gần như clip gốc trong ví dụ này.
        emitter.pitch = 1f;
        emitter.PlayOneShot(explosionClip);

        // Ví dụ prototype: giữ thêm thời gian ngắn sau khi phát.
        Destroy(emitter.gameObject, explosionClip.length + 0.5f);
    }
}
~~~

**Ví dụ gọi khi có va chạm/boss bị đánh bại:**

~~~csharp
// Trong logic gameplay đã xác định vị trí của vụ nổ:
worldSfxSpawner.PlayExplosionAt(hitPoint);
~~~

Điểm đáng chú ý:

- `PlayOneShot(clip)` dùng cấu hình không gian và vị trí của **emitter**, không “dịch” âm tới vị trí của Player.
- Nếu hai vụ nổ xảy ra ở hai nơi khác nhau, **hai instance AudioSource** giúp mỗi tiếng có vị trí riêng. Chỉ dùng một AudioSource rồi teleport nó giữa hai vụ nổ có thể làm tiếng đang phát đổi hướng/vị trí ngoài ý muốn.
- Mẫu dùng `Destroy` có thời gian để dễ học; khi có hàng trăm SFX ngắn, hãy dùng **pool emitter** và trả về pool sau khi âm thanh thực sự kết thúc, tránh `Instantiate/Destroy` liên tục.
- `clip.length + 0.5f` là **khoảng dọn minh họa**, không bảo đảm phù hợp khi đổi pitch, có reverb tail, pause/time scale hoặc delay playback. Production pool phải theo dõi trạng thái phát và chính sách effect-tail đúng.
- Nên dùng **mono clip** cho điểm phát định vị rõ; thử chất lượng thực với nội dung stereo và thiết bị đầu ra trước khi phát hành.

Không dùng `AudioSource.PlayClipAtPoint` như giải pháp mặc định cho mọi trường hợp cần Mixer/rolloff/pooling chuyên biệt: API này thuận tiện cho hiệu ứng đơn giản, nhưng prefab emitter có cấu hình rõ ràng giúp kiểm soát spatialBlend, output, cự ly và vòng đời tốt hơn.

## 9. Phân biệt occlusion, Doppler, spread và spatializer

| Hiệu ứng | Phụ thuộc vào | Có được tự động xử lý chỉ nhờ spatialBlend = 1 không? |
| --- | --- | --- |
| **Distance attenuation** | Khoảng cách source–listener và Rolloff. | **Có**, theo cấu hình 3D. |
| **Left/right spatial panning** | Hướng source so với listener, kênh/loa. | Có xử lý không gian cơ bản, tùy nội dung/output. |
| **Occlusion bởi tường** | Hình học, lớp vật cản, luật game. | **Không**; cần logic raycast/filter/audio middleware riêng. |
| **Doppler** | Vận tốc tương đối, Doppler Level và audio engine. | Có thể xuất hiện khi cấu hình cho phép; không phải rolloff volume. |
| **Spread** | Clip stereo/multichannel và cấu hình source. | Phụ thuộc cấu hình; không phải âm lượng giảm theo khoảng cách. |
| **HRTF/spatializer plugin** | Plugin, output mode và cấu hình AudioSource/Project. | **Không** tự có chỉ vì bật 3D. |
| **Reverb** | Audio Reverb Zones, Mixer effects hoặc hệ xử lý khác. | Không tự mô phỏng hình học phòng chỉ vì 3D. |

Một tiếng xe cứu thương chạy qua có thể **vừa nhỏ dần vì xa**, **vừa đổi pitch do Doppler**, **vừa bị tường làm âm trầm hơn**. Ba thay đổi đó xuất phát từ **các cơ chế khác nhau**. Khi học rolloff, nên tắt Doppler và occlusion để cô lập biến số.

### 9.1. Occlusion thử nghiệm bằng Physics.Raycast

Đây là ví dụ **tùy chọn** cho Scene 3D. Chỉ những Collider thuộc `obstacleLayers` được coi là vật cản giữa AudioListener và emitter; trigger bị bỏ qua. Script làm mượt gain để không bật/tắt đột ngột khi tia ray đi sát mép tường.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class SimpleAudioOcclusion3D : MonoBehaviour
{
    [SerializeField] private Transform listenerPosition;
    [SerializeField] private LayerMask obstacleLayers;
    [SerializeField, Range(0f, 1f)]
    private float blockedMultiplier = 0.35f;

    [SerializeField, Min(0.02f)]
    private float checkIntervalSeconds = 0.1f;

    [SerializeField, Min(0.01f)]
    private float smoothingSpeed = 8f;

    private AudioSource source;
    private float authoredVolume;
    private float currentMultiplier = 1f;
    private float targetMultiplier = 1f;
    private float nextCheckTime;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
        authoredVolume = source.volume;
    }

    private void Update()
    {
        if (listenerPosition == null)
            return;

        if (Time.unscaledTime >= nextCheckTime)
        {
            nextCheckTime = Time.unscaledTime + checkIntervalSeconds;

            Vector3 delta =
                transform.position - listenerPosition.position;
            float distance = delta.magnitude;

            bool blocked = distance > 0.0001f &&
                Physics.Raycast(
                    listenerPosition.position,
                    delta / distance,
                    distance,
                    obstacleLayers,
                    QueryTriggerInteraction.Ignore);

            targetMultiplier = blocked
                ? blockedMultiplier : 1f;
        }

        float alpha =
            1f - Mathf.Exp(-smoothingSpeed * Time.unscaledDeltaTime);

        currentMultiplier = Mathf.Lerp(
            currentMultiplier, targetMultiplier, alpha);

        // Độc lập với suy giảm khoảng cách 3D của Unity.
        source.volume = authoredVolume * currentMultiplier;
    }
}
~~~

**Giới hạn bắt buộc hiểu:**

- `Physics.Raycast` chỉ làm việc với **Collider 3D**. Trong game 2D dùng `Physics2D.Linecast`/`Raycast` và `Collider2D`; không coi raycast 3D là kiểm tra tường 2D.
- `listenerPosition` phải trỏ đến **Transform có vị trí nghe mong muốn**. Nếu listener di chuyển sang camera khác mà script giữ reference cũ, occlusion sai.
- `obstacleLayers` chỉ nên chứa layer tường/vật cản âm; nếu chứa Player, NPC hoặc chính emitter, tia có thể báo chặn sai. Trường hợp nhiều nguồn âm cần ngân sách raycast rõ ràng.
- Ví dụ chỉ **giảm volume**. Để nghe như bị che bởi tường thật, có thể thêm `AudioLowPassFilter` hoặc AudioMixer filter; nhưng tránh thay cutoff quá gắt gây cảm giác giả.
- `authoredVolume` được chụp ở `Awake`; **không để script khác đồng thời chỉnh source.volume mà không phối hợp owner**. Trong hệ lớn, dùng một AudioMixer/group hoặc mô hình kết hợp các hệ số gain.
- Kiểm tra theo chu kỳ, không raycast mọi frame cho hàng trăm emitter. Dùng khoảng cách, ưu tiên và hạn mức query để tiết kiệm CPU.

## 10. Công thức kiểm thử mô hình suy giảm tuyến tính

Để kiểm tra bằng Unit Test mà không cần Scene, tách mô hình `Linear Rolloff` minh họa thành hàm C# thuần.

Tạo **`AudioAttenuationMath.cs`**:

~~~csharp
using System;

public static class AudioAttenuationMath
{
    // Gain tuyến tính lý thuyết cho khoảng [min, max].
    // Đây không phải AudioSource internal DSP implementation.
    public static float LinearGain(
        float distance,
        float minDistance,
        float maxDistance)
    {
        if (!IsFinite(distance) ||
            !IsFinite(minDistance) ||
            !IsFinite(maxDistance) ||
            distance < 0f ||
            minDistance < 0f ||
            maxDistance <= minDistance)
        {
            throw new ArgumentOutOfRangeException(
                nameof(distance), "Cự ly không hợp lệ.");
        }

        if (distance <= minDistance) return 1f;
        if (distance >= maxDistance) return 0f;

        return (maxDistance - distance) /
            (maxDistance - minDistance);
    }

    public static double GainToDecibels(double gain)
    {
        if (double.IsNaN(gain) ||
            double.IsInfinity(gain) ||
            gain <= 0d)
        {
            throw new ArgumentOutOfRangeException(nameof(gain));
        }

        return 20d * Math.Log10(gain);
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) &&
               !float.IsInfinity(value);
    }
}
~~~

Tạo **`AudioAttenuationMathTests.cs`** trong Test Assembly EditMode sử dụng Unity Test Framework/NUnit:

~~~csharp
using System;
using NUnit.Framework;

public sealed class AudioAttenuationMathTests
{
    [Test]
    public void NearDistance_KeepsFullGain()
    {
        Assert.AreEqual(
            1f, AudioAttenuationMath.LinearGain(1f, 2f, 12f));
        Assert.AreEqual(
            1f, AudioAttenuationMath.LinearGain(2f, 2f, 12f));
    }

    [Test]
    public void HalfwayBetweenMinAndMax_GivesHalfGain()
    {
        Assert.That(
            AudioAttenuationMath.LinearGain(7f, 2f, 12f),
            Is.EqualTo(0.5f).Within(0.0001f));
    }

    [Test]
    public void BeyondLinearMax_GivesZero()
    {
        Assert.AreEqual(
            0f, AudioAttenuationMath.LinearGain(12f, 2f, 12f));
        Assert.AreEqual(
            0f, AudioAttenuationMath.LinearGain(20f, 2f, 12f));
    }

    [Test]
    public void HalfAmplitude_IsAboutMinusSixDecibels()
    {
        Assert.That(
            AudioAttenuationMath.GainToDecibels(0.5),
            Is.EqualTo(-6.0206).Within(0.001));
    }

    [Test]
    public void InvalidDistanceOrRange_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            AudioAttenuationMath.LinearGain(-1f, 2f, 12f));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            AudioAttenuationMath.LinearGain(3f, 12f, 2f));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            AudioAttenuationMath.LinearGain(float.NaN, 2f, 12f));
    }
}
~~~

**Điểm quan trọng:** unit test xác nhận **toán học của mô hình đã định nghĩa**, không chứng minh âm lượng mixer đo được khớp chính xác từng giá trị. Kết quả âm nghe thực phải kiểm tra trên Unity Player, với AudioMixer, loại AudioClip và thiết bị cụ thể.

## 11. Nghe thử và đo trên bản build

### 11.1. Ma trận PlayMode cần kiểm tra

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Click UI 2D ở bất kỳ vị trí camera nào | Âm lượng không đổi theo khoảng cách world tới UI GameObject. |
| Nhạc nền 2D khi camera rời xa Player | Không tự mất âm do rolloff 3D. |
| SFX 3D tại Min Distance | Mức 3D cơ sở gần tối đa theo rolloff. |
| SFX 3D di chuyển từ gần đến xa | Âm lượng biến đổi có thể nghe được theo curve. |
| Linear Rolloff vượt Max Distance | Âm rất nhỏ/không còn theo cấu hình tuyến tính. |
| Logarithmic Rolloff vượt Max Distance | Không mặc định kết luận âm bị cắt về 0 tại max. |
| Xoay listener tại chỗ | Cảm giác trái/phải/trước/sau thay đổi theo hỗ trợ output. |
| Hai vụ nổ xảy ra đồng thời ở hai vị trí | Mỗi emitter giữ vị trí riêng, không bị teleport nguồn đang phát. |
| Có/không có tường chắn | Rolloff riêng không che âm; script occlusion tùy chọn giảm gain khi raycast thấy vật cản. |
| Đổi thiết bị loa/tai nghe | Mức lớn và khả năng định vị có thể khác; phải kiểm tra output thật. |
| Nạp lại Scene | Không còn emitter bị giữ ngoài ý muốn, không xuất hiện AudioListener thứ hai. |

### 11.2. Phân biệt lỗi cảm nhận với lỗi kỹ thuật

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| SFX 3D nghe to như nhau ở mọi nơi | `spatialBlend = 0`, listener không di chuyển, min quá lớn hoặc curve gần phẳng. | Log vị trí source/listener, đổi Linear và khoảng min/max dễ quan sát. |
| SFX nghe quá nhỏ dù đứng gần | Source/Mixer volume thấp, clip gốc nhỏ, gain occlusion hoặc min/max sai. | Tắt occlusion, kiểm tra Mixer và nghe clip ở 2D. |
| Âm lệch trái/phải không giống camera | Listener ở Player, hướng không theo camera hoặc clip/output không hỗ trợ định vị rõ. | Kiểm tra AudioListener Transform; thử mono clip/tai nghe. |
| Âm tiếng súng phát ở Player thay vì NPC | Dùng một AudioSource tập trung ở Player/AudioManager. | Spawn emitter tại vị trí NPC hoặc điểm va chạm. |
| Có tiếng vọng/trộn âm bất thường | Hai AudioListener/AudioSource cùng phát, reverb hoặc Mixer effect. | Kiểm tra Hierarchy, Audio Profiler và số voice. |
| Âm bị giật khi nhiều vụ nổ | Instantiate/Destroy dày, AudioClip decode hoặc quá nhiều voice. | Pool emitter, kiểm tra Audio Import Settings và Audio Profiler. |
| Tiếng bị cắt trước khi kết thúc | Emitter bị Destroy/trả pool quá sớm hoặc Voice Limit. | Theo dõi `isPlaying`, pitch/tail và danh sách voice. |
| Tường không làm giảm âm | Không có occlusion; rolloff không biết tường. | Thêm raycast/filter phù hợp nếu gameplay cần. |
| Âm 3D nhỏ nhưng vẫn nghe ngoài Max Distance | Đang dùng Logarithmic hoặc Custom curve. | Kiểm tra loại rolloff; test Linear hoặc curve chủ đích. |
| Doppler làm giọng/hiệu ứng đổi pitch mạnh | Nguồn và listener chuyển động, Doppler Level cao. | Tạm đặt Doppler Level = 0 để phân biệt với distance attenuation. |
| Android/iOS khác Editor | Codec/load type, mixer, speaker, driver và voice budget khác. | Profile và nghe trên bản build thiết bị đích. |

### 11.3. Công cụ và giới hạn hiệu năng

Trong **Unity Profiler**, xem các module liên quan tới Audio và CPU; kiểm tra số **voices đang phát**, chi phí trộn/giải mã và memory khi nội dung hoặc phiên bản Unity hỗ trợ thông tin đó. Kết hợp với **Audio Import Settings**:

- Clip UI ngắn dùng thường xuyên có thể phù hợp **Decompress On Load** sau khi đo RAM/độ trễ.
- Nhạc dài có thể phù hợp **Streaming**; chi phí buffer và I/O phải được tính, không coi streaming là miễn phí.
- **Compressed In Memory** giúp giữ dữ liệu nén trong RAM nhưng có thể tăng chi phí decode khi phát.
- Nhiều AudioSource có thể cạnh tranh **voice limit**; khi cần âm quan trọng luôn nghe, thiết kế priority/group/voice policy rõ.

Không dùng số FPS trong Editor để đo hiệu năng audio mobile. Hãy **build cho Android/iOS hoặc desktop mục tiêu**, thử trên loa và tai nghe, đo lúc có nhiều SFX đồng thời, khi chuyển Scene và trong khoảng tải tài nguyên.

## 12. Bài thực hành: UI click, nhạc nền và ba vụ nổ

### Dữ liệu tình huống

Tạo Scene `SoundTestArena` gồm Player/Camera có **một AudioListener**, một AudioSource phát `ui_click`, một AudioSource `music_loop` và prefab `OneShotAudioEmitter` để phát `explosion`. Giả định:

| Nguồn | Spatial Blend | Rolloff và cự ly |
| --- | ---: | --- |
| `ui_click` | 0 (2D) | Không áp dụng suy giảm khoảng cách 3D. |
| `music_loop` | 0 (2D) | Lặp theo thiết kế nhạc nền. |
| `explosion` | 1 (3D) | Linear, Min = **2**, Max = **12** units trong vòng kiểm thử đầu. |

Đặt ba điểm nổ minh họa trên trục X tại **0**, **7** và **15** units. Đặt listener tại `x = 0` để kiểm tra các khoảng cách 0, 7, 15; sau đó di chuyển listener qua vùng.

### Các bước

1. Gắn AudioListener chỉ trên **một** GameObject có vai trò nghe. Kiểm tra không có cảnh báo nhiều listeners.
2. Tạo AudioMixer (nếu muốn) với group `Master/SFX/Music/UI` và định tuyến AudioSources rõ ràng.
3. Tạo nguồn UI và Music với `spatialBlend = 0`. Dùng các nút trên Canvas để phát click và phát/dừng nhạc; thử kéo camera ra xa.
4. Tạo emitter 3D với `spatialBlend = 1`, thử `Linear Rolloff` với `minDistance = 2`, `maxDistance = 12` và AudioClip mono.
5. Dùng `WorldSfxSpawner` hoặc ba AudioSource đặt sẵn tại ba điểm nổ, phát lần lượt rồi phát gần đồng thời. Quan sát điều gì xảy ra khi nhiều nguồn phát độc lập.
6. Xoay listener/camera tại chỗ để nghe thay đổi hướng. So sánh tai nghe stereo với loa thiết bị.
7. Đổi Rolloff sang **Logarithmic**, giữ nguyên vị trí và volume, nghe lại ở khoảng 7 và 15 units. Ghi nhận khác biệt và tránh coi Max Distance là ranh giới cắt cứng.
8. Nếu Scene có tường với Collider 3D, gắn `SimpleAudioOcclusion3D` vào emitter thử, cấu hình `obstacleLayers` chỉ gồm tường và gán listener Transform; nghe trước/sau khi tường cản.
9. Chạy `AudioAttenuationMathTests` và đối chiếu bảng tính linear. Dùng Audio Profiler kiểm tra số voice/CPU khi phát nhiều tiếng nổ.
10. Build trên thiết bị mục tiêu; ghi lại cảm nhận âm lượng, định vị, clipping, stutter và thông tin import/voice count.

### Đáp án tự đối chiếu

| Câu hỏi | Kết quả |
| --- | --- |
| UI click vẫn nghe khi camera cách xa 100 units? | Có thể vẫn nghe vì **2D không rolloff theo world distance** (giả sử volume/Mixer và audio output hợp lệ). |
| Nguồn 3D ở khoảng 0 hoặc 2 units, Linear Min = 2? | Gain mô hình bằng **1**. |
| Nguồn 3D ở khoảng 7 units, Min = 2, Max = 12? | `(12-7)/(12-2) = 0.5`. |
| Nguồn 3D ở khoảng 15 units, Linear Max = 12? | Gain mô hình bằng **0**. |
| Vượt Max Distance với Logarithmic có chắc im lặng? | **Không**; Max không mặc định là hard cutoff cho Logarithmic. |
| Có tường và raycast thấy collider thì mặc định AudioSource 3D đã giảm âm chưa? | **Chưa**; cần script occlusion/audio middleware hoặc cơ chế riêng. |
| Hai tiếng nổ ở hai chỗ nhưng phát qua cùng một AudioSource trên Player? | Cả hai dùng **vị trí của AudioSource đó**; không giữ được hai vị trí độc lập. |
| 0,5 biên độ bằng bao nhiêu dB? | Khoảng **-6,02 dB**. |
| AudioListener đặt ở Camera hay Player? | Tùy góc nhìn/thiết kế, nhưng cần chọn **một điểm nghe nhất quán** và thử thực tế. |

### Tình huống mở rộng

Game dùng **camera góc nhìn thứ ba** cách nhân vật 8 units và âm báo chân NPC cách nhân vật 2 units. Người chơi phàn nàn tiếng chân NPC nghe quá nhỏ. Có nên chỉ tăng `AudioSource.volume` lên 1 hoặc tăng `maxDistance` thật lớn?

**Gợi ý:** trước tiên xác định **AudioListener đang ở camera hay player**, khoảng cách emitter–listener thực, rolloff và Mixer. Nếu vị trí nghe đặt ở camera tạo sai cảm giác so với thiết kế “tai của nhân vật”, hãy điều chỉnh **listener rig** có chủ đích. Tăng volume/maxDistance toàn cục có thể làm các âm khác quá lớn khi camera ở gần NPC.

## 13. Quy tắc thiết kế âm thanh cho GAME_UNITY

- **Phân loại theo vai trò:** UI/nhạc nền thường thử 2D; âm của thế giới có vị trí cụ thể thường thử 3D.
- **Quy định một listener đang active:** chọn vị trí/hướng theo thiết kế camera, không tạo một listener trên từng prefab.
- **Bắt đầu từ scale và khoảng cách gameplay:** Min/Max Distance là đơn vị thế giới; kiểm tra ngay trong Scene với khoảng cách gần/xa thật.
- **Dùng rolloff có mục đích:** Logarithmic cho suy giảm tự nhiên hơn trong nhiều trường hợp; Linear/Custom khi cần vùng nghe được kiểm soát.
- **Tách nguyên nhân âm nhỏ:** AudioSource volume, distance attenuation, occlusion, Mixer, import codec/load type và thiết bị output là các yếu tố khác nhau.
- **Một vị trí nổ, một emitter có vị trí:** đối với SFX nhiều điểm phát, dùng prefab/pool và quản lý vòng đời tránh cắt âm giữa chừng.
- **Profile trên thiết bị:** kiểm tra Audio Profiler, số voice, CPU/memory, thiết bị loa/tai nghe và build target, không chỉ Play Mode Editor.

## Ghi nhớ

**Âm thanh 2D không tự giảm theo khoảng cách world; âm thanh 3D dùng vị trí AudioSource–AudioListener và Rolloff để tạo cảm giác gần xa.** `spatialBlend` quyết định mức trộn không gian, `minDistance`/`maxDistance` và Logarithmic/Linear/Custom quyết định cách suy giảm, còn **AudioMixer, Doppler, occlusion và spatializer** là các lớp xử lý khác. Hãy đặt emitter đúng vị trí gameplay, giữ một listener có chủ đích, phân biệt gain tuyến tính với dB và kiểm tra kết quả bằng **nghe thử, Unit Test, Audio Profiler và Player build trên thiết bị phát hành**.
