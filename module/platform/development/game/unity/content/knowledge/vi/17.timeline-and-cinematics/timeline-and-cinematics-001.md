# Tổ chức Timeline, track, clip và binding

> **Chương:** Timeline và điện ảnh  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Timeline Asset**, **PlayableDirector**, **track**, **Timeline clip**, **marker** và **binding**.
2. Tổ chức track theo nhân vật, âm thanh, hiệu ứng, camera và sự kiện; sử dụng Group Track để giữ cảnh dễ quản lý.
3. Sắp xếp, cắt ngắn, lặp và blend clip; hiểu sự khác nhau giữa clip đặt trên Timeline và asset animation/audio nguồn.
4. Gán track output tới đúng GameObject/component của scene hoặc prefab instance, kể cả khi nhân vật được tạo bằng `Instantiate`.
5. Phát, dừng, phát lại và kiểm soát thời gian bằng `PlayableDirector`; tránh xung đột với motor gameplay hoặc Animator Controller.
6. Tạo một cutscene thử có animation, voice, activation và signal; kiểm tra kết thúc, skip và hiệu năng trên thiết bị đích.

## 1. Timeline giải quyết bài toán gì?

Một cảnh giới thiệu kéo dài vài giây có thể yêu cầu nhân vật bước tới cửa, camera chuyển góc, phát một câu thoại, cửa hiện ra và UI thông báo nhiệm vụ. Nếu triển khai tất cả bằng các coroutine `WaitForSeconds` riêng lẻ, người thiết kế khó thấy tổng thể và thay đổi thời điểm khi clip animation hoặc âm thanh được cập nhật.

**Unity Timeline** là công cụ sắp xếp các nội dung theo trục thời gian, còn **PlayableDirector** trong scene chịu trách nhiệm phát Timeline và liên kết những nội dung đó với đối tượng thực tế.

```mermaid
flowchart TD
    A[Timeline Asset: OpeningCutscene] --> B[Animation Track]
    A --> C[Audio Track]
    A --> D[Activation / Signal / Control Track]
    P[PlayableDirector trong scene] --> A
    P -->|Track binding| H[Animator Hero]
    P -->|Track binding| V[AudioSource Voice]
    P -->|Track binding| E[GameObject / SignalReceiver]
```

Timeline đặc biệt hữu ích cho **cutscene**, hoạt cảnh giới thiệu màn chơi, đoạn hội thoại có dàn dựng và khoảnh khắc nhiều hệ thống cần đồng bộ. Timeline **không thay thế** AI, state machine gameplay hay cơ chế va chạm vật lý; các hệ đó vẫn cần logic riêng.

### Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Phạm vi lưu trữ |
| --- | --- | --- |
| **Timeline Asset** | Định nghĩa các track, clip, thời điểm và marker. | Asset trong **Project**, thường đuôi `.playable`. |
| **PlayableDirector** | Chọn Timeline Asset, phát/dừng, quản lý đồng hồ và binding. | Component trên GameObject trong **scene/prefab**. |
| **Track** | Luồng nội dung cùng chức năng như Animation, Audio, Signal. | Bên trong Timeline Asset. |
| **Timeline clip** | Đoạn thời gian trên track, tham chiếu nội dung có thể phát. | Bên trong Timeline Asset. |
| **Marker** | Mốc ở một thời điểm, ví dụ Signal Emitter. | Bên trong Timeline Asset/track. |
| **Binding** | Liên kết output của track với Animator, AudioSource, GameObject hoặc receiver. | Thường ở **PlayableDirector instance**. |

**Một Timeline Asset có thể dùng lại trên nhiều nhân vật**, bởi asset chủ yếu giữ diễn biến, còn Director chọn **ai** sẽ nhận các diễn biến ấy. Clip nguồn và object instance không đồng nghĩa với nhau.

## 2. Tạo Timeline Asset và PlayableDirector

Đầu tiên, kiểm tra package **Timeline** (`com.unity.timeline`) trong **Window > Package Manager**. Cách mở cửa sổ và tên menu có thể thay đổi giữa các phiên bản Unity Editor và Timeline package.

1. Tạo scene `CutsceneDemo`. Tạo GameObject `CutsceneRoot` rồi gắn `PlayableDirector`.
2. Tạo `Hero` với `Animator` và một số Animation Clip như Idle, Walk, Reaction; nhân vật có thể là model đã import hoặc một object thử đơn giản với clip hợp lệ.
3. Tạo `VoiceOutput` với `AudioSource`; tạo `Door` (GameObject cần hiển thị) và `SceneEvents` để nhận tín hiệu.
4. Chọn `CutsceneRoot`, mở cửa sổ Timeline (đường dẫn thường là **Window > Sequencing > Timeline**).
5. Tạo Timeline Asset mới, ví dụ `Assets/Timelines/OpeningCutscene.playable`. Xác nhận asset được gán vào trường **Playable Asset/Playable** của PlayableDirector.
6. Tắt **Play On Awake** nếu cần khởi tạo binding bằng mã trước khi bắt đầu phát; khi chỉ thử một scene đã bind đủ đối tượng, có thể bật để quan sát nhanh.

**Chú ý:** chọn Timeline Asset trong Project là đang sửa **nội dung dùng chung**. Chọn GameObject có PlayableDirector trong Hierarchy là đang làm việc với **director/binding của một instance**. Không nên sửa asset chung chỉ để thay nhân vật được phát ở một scene.

## 3. Tổ chức track theo đối tượng và trách nhiệm

Một cutscene mở đầu có thể chia:

```text
OpeningCutscene
├─ Characters (Group Track)
│  └─ Hero Animation (Animation Track)
├─ Sound (Group Track)
│  ├─ Voice (Audio Track)
│  └─ Ambience (Audio Track)
├─ World (Group Track)
│  ├─ Door Visibility (Activation Track)
│  └─ Effects (Control Track, nếu dùng)
├─ Events (Signal Track)
└─ Camera (track camera khi có tích hợp tương ứng)
```

**Group Track** giúp thu gọn và sắp xếp track, không tự tạo chuyển động. Một track có thể chứa nhiều clip theo thời gian. Tách track theo trách nhiệm giúp designer thay voice mà không làm lệch cấu trúc animation hoặc thay vị trí một marker gameplay.

| Track | Nội dung thường dùng | Binding hay điều kiện cần |
| --- | --- | --- |
| **Animation Track** | Các clip animation, thay đổi tư thế/chuyển động. | `Animator` của đối tượng, đúng rig và animation binding. |
| **Audio Track** | AudioClip thoại, hiệu ứng và nhạc. | `AudioSource` phù hợp; kiểm tra AudioMixer và mức âm. |
| **Activation Track** | Bật/tắt đối tượng trong một đoạn. | GameObject đích; xét trạng thái sau khi Director dừng. |
| **Control Track** | Điều khiển ParticleSystem, PlayableDirector lồng hoặc object được hỗ trợ. | Cấu hình nguồn của từng Control Clip; tránh vòng lặp điều khiển. |
| **Signal Track** | Marker/Signal Emitter phát yêu cầu tại mốc thời gian. | `SignalReceiver` hoặc đối tượng nhận đúng tín hiệu. |
| **Camera track tích hợp** | Chuyển camera shot, blend giữa máy quay. | Camera rig/package như Cinemachine phiên bản tương thích. |

Một cảnh có **hai nhân vật** thường cần **hai Animation Track và hai binding**. Nếu lời thoại phải điều chỉnh độc lập với nhạc nền, dùng Audio Track riêng sẽ dễ mix và chẩn đoán hơn một track chứa mọi âm thanh.

**Cinemachine có package và phiên bản riêng.** Tên track, kiểu camera và cách bind có thể khác giữa các bản phát hành; không nên mặc định bất kỳ Unity project nào cũng có Cinemachine Track ngay khi cài Timeline.

## 4. Hiểu clip trên Timeline: thời gian, trim và blend

**Timeline clip** xác định một đoạn trên trục thời gian, có thời điểm bắt đầu, thời lượng và thiết lập phát. **Animation Clip/AudioClip nguồn** chứa dữ liệu chuyển động/âm thanh. Ví dụ một AudioClip dài 5 giây có thể chỉ được sử dụng trong Timeline từ giây 2 đến giây 4; kéo ngắn Timeline clip **không cắt dữ liệu audio gốc**.

| Thao tác | Ý nghĩa | Kiểm tra |
| --- | --- | --- |
| Kéo clip sang trái/phải | Đổi **Start** trên Timeline. | Đồng bộ thoại với animation và camera. |
| Trim đầu/cuối | Dùng một đoạn của nguồn theo thiết lập. | Không bỏ lỡ keyframe/hành động quan trọng. |
| Điều chỉnh Speed/Time Scale, khi clip hỗ trợ | Phát nội dung nhanh/chậm. | Khẩu hình, bước chân, âm thanh. |
| Chồng hai clip | Tạo vùng blend với loại track hỗ trợ. | Tư thế, root offset và trọng số chuyển tiếp. |
| Loop/Extrapolation | Điều khiển cách nội dung có thể lặp hoặc ảnh hưởng ngoài đoạn. | Đối tượng có giữ trạng thái mong muốn không? |

**Không phải mọi track đều blend giống Animation Track.** Signal marker là một mốc, không phải clip có độ dài; Activation/Control Track có quy tắc riêng. Khi có nghi ngờ, chọn **clip cụ thể** và xem Inspector/Preview trên phiên bản Unity đang dùng.

### Vùng blend và animation offset

Hai clip animation có thể được chồng lên nhau để chuyển tư thế mượt. Nhưng nếu Walk bắt đầu tại tọa độ root không phù hợp với kết thúc Idle, nhân vật vẫn có thể **nhảy vị trí** dù trọng số blend mượt. Hãy kiểm tra:

- Tư thế đầu/cuối và sự tương thích rig/Avatar.
- Animation track offset và vị trí gốc prefab.
- Root motion có được sử dụng hay nhân vật đang do gameplay motor điều khiển.
- Có script/Animator Controller khác cùng ghi Transform hoặc thuộc tính animation trong thời gian cutscene hay không.

Trong cutscene, cần xác định **một cơ chế sở hữu chuyển động** tại mỗi thời điểm và một cách trao quyền lại cho gameplay.

## 5. Binding: từ track tới scene object

Trong cửa sổ Timeline khi đã chọn Director, gán từng track vào **đúng kiểu đối tượng** ở vùng binding:

- `Hero Animation` → component **Animator** của Hero.
- `Voice` → component **AudioSource** của VoiceOutput.
- `Door Visibility` → **GameObject** Door.
- `Events` → **SignalReceiver** trên SceneEvents, nếu dùng Signal Track/receiver.

| Loại tham chiếu | Gắn ở đâu? | Ví dụ |
| --- | --- | --- |
| Clip nguồn | Bên trong Timeline Asset. | AnimationClip Walk và AudioClip Voice. |
| **Track output binding** | Trên PlayableDirector của scene/prefab instance. | Animation Track tới Animator Hero. |
| **Clip-level exposed reference** | Trong cấu hình clip/Playable Asset, được Director giải quyết khi loại clip dùng tham chiếu scene. | Source Game Object của một Control Clip. |
| Logic nhiệm vụ hoặc kết thúc | Trong gameplay coordinator hoặc script nhận signal. | Đánh dấu cửa đã mở, cho phép điều khiển Player. |

**Binding cả track khác với Exposed Reference của clip.** Một Control Clip yêu cầu **Source Game Object** cụ thể không tự nhận nguồn chỉ vì bạn đã bind một Animation Track. Cần gán đúng loại tham chiếu mà clip ấy yêu cầu.

### Dùng Timeline chung qua nhiều scene

Nếu Director trong scene A bind tới Actor A, mang Timeline Asset đó sang scene B **không tự tạo binding tới Actor B**. Đặc biệt với scene additive hoặc prefab được tạo bằng `Instantiate`, đối tượng có thể xuất hiện **sau** Director. Hệ thống khởi tạo phải chờ đối tượng được tạo, sau đó gán binding rồi mới phát.

Khi một scene bị dỡ, object thuộc scene đó có thể bị hủy; binding tới object ấy không còn hợp lệ. Thiết kế rõ trách nhiệm **Bind/Unbind** và vòng đời PlayableDirector.

## 6. C# thực hành: gán binding rồi phát cutscene

Tạo `CutscenePlaybackController.cs` và gắn vào GameObject có `PlayableDirector`. Ví dụ tìm track bằng **loại + tên** trong Timeline Asset rồi gán bằng `SetGenericBinding`. Cách này hữu ích khi Animator là **instance được tạo trong runtime**.

```csharp
using UnityEngine;
using UnityEngine.Playables;
using UnityEngine.Timeline;

[RequireComponent(typeof(PlayableDirector))]
public sealed class CutscenePlaybackController : MonoBehaviour
{
    [SerializeField] private TimelineAsset timelineAsset;
    [SerializeField] private Animator actorAnimator;
    [SerializeField] private AudioSource voiceAudioSource;
    [SerializeField] private string actorTrackName = "Hero Animation";
    [SerializeField] private string voiceTrackName = "Voice";

    private PlayableDirector director;

    private void Awake()
    {
        director = GetComponent<PlayableDirector>();
    }

    private void OnEnable()
    {
        director.stopped += HandleStopped;
    }

    private void OnDisable()
    {
        director.stopped -= HandleStopped;
    }

    [ContextMenu("Play Cutscene (Play Mode)")]
    public void PlayCutscene()
    {
        if (!Application.isPlaying) return;

        if (timelineAsset == null || actorAnimator == null
            || voiceAudioSource == null)
        {
            Debug.LogError("Thiếu Timeline, Animator hoặc AudioSource.", this);
            return;
        }

        AnimationTrack actorTrack = null;
        AudioTrack voiceTrack = null;

        foreach (TrackAsset track in timelineAsset.GetOutputTracks())
        {
            if (track is AnimationTrack a && track.name == actorTrackName)
                actorTrack = a;

            if (track is AudioTrack b && track.name == voiceTrackName)
                voiceTrack = b;
        }

        if (actorTrack == null || voiceTrack == null)
        {
            Debug.LogError("Không tìm thấy track đúng loại/tên.", this);
            return;
        }

        director.playableAsset = timelineAsset;
        director.SetGenericBinding(actorTrack, actorAnimator);
        director.SetGenericBinding(voiceTrack, voiceAudioSource);

        director.extrapolationMode = DirectorWrapMode.None;
        director.time = 0;
        director.Play();
    }

    private void HandleStopped(PlayableDirector stoppedDirector)
    {
        if (stoppedDirector != director) return;

        Debug.Log("PlayableDirector đã dừng.", this);
        // Điều phối trả quyền input/camera về gameplay tại đây
        // khi component này thật sự sở hữu việc khóa chúng.
    }
}
```

**Thiết lập:** trong Timeline, tạo Animation Track có tên chính xác `Hero Animation` và Audio Track tên `Voice`. Gắn Timeline Asset, Animator Hero và AudioSource VoiceOutput vào các field của script. **Tắt Play On Awake**, vào Play Mode rồi chọn **Play Cutscene (Play Mode)** trên component.

Đổi tên track mà không đổi chuỗi cấu hình khiến mã không tìm thấy track; đó là lý do ví dụ báo lỗi trước khi phát. Ở dự án lớn, có thể cấu hình tham chiếu `TrackAsset` trực tiếp và xác minh nó thuộc đúng Timeline Asset, thay vì phụ thuộc vào tên track.

**Lưu ý sự kiện:** `director.stopped` có thể được gọi khi Timeline kết thúc theo cách phát hiện tại phiên bản sử dụng, và cũng xảy ra khi có lệnh Stop; không suy ra mọi lần stopped đều có nghĩa nhiệm vụ/câu chuyện đã hoàn tất. Trạng thái **completed / skipped / interrupted** nên được quản lý riêng nếu gameplay phụ thuộc vào kết quả cutscene.

Khi binding đã gán qua Inspector, một script đơn giản chỉ cần `director.Play()`/`Pause()`/`Resume()`/`Stop()` theo thao tác người chơi; không bắt buộc tìm track ở mỗi lần phát.

## 7. Đồng hồ phát, pause và trạng thái sau khi kết thúc

| Cấu hình / API | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| **Play On Awake** | Tự phát theo vòng đời Director. | Binding runtime đã sẵn sàng chưa? |
| **Wrap Mode** / `extrapolationMode` | Hành vi sau điểm cuối, thường có **Hold**, **Loop**, **None**. | Có giữ nguyên trạng thái cuối hoặc lặp ngoài ý muốn không? |
| **Update Method** / `timeUpdateMode` | Nguồn thời gian: Game Time, Unscaled Game Time, DSP Clock, Manual theo khả năng API/phiên bản. | Cutscene có cần tiếp tục khi `timeScale = 0` không? |
| `director.time` và `Evaluate()` | Chọn thời điểm và đánh giá đồ thị Timeline theo thời điểm đó. | Tua/preview bằng mã có cần cập nhật trạng thái ngay không? |
| `director.stopped` | Sự kiện khi Director dừng. | Phân biệt dừng tự nhiên và skip/interrupt. |

**TimeScale không chỉ ảnh hưởng gameplay.** Nếu cutscene dùng Game Time, đặt `Time.timeScale = 0` có thể khiến Timeline dừng; nếu cutscene/UI phải tiếp tục trong lúc gameplay pause, cần cân nhắc Unscaled Game Time, đồng thời kiểm tra âm thanh, animation và input trong phiên bản đang sử dụng.

Khi cutscene bắt đầu và kết thúc, bộ điều phối cần xác định: có khóa input Player không, camera nào được quyền điều khiển, có cần dừng motor/AI không, xử lý âm thanh chồng thế nào, và những trạng thái nào phải được **phục hồi** khi dừng giữa chừng.

Nếu người chơi **skip**, không nên phụ thuộc hoàn toàn vào signal ở giây cuối để đánh dấu một nhiệm vụ hoàn tất. Hãy định nghĩa API như `CompleteCutscene(bool skipped)` trong lớp điều phối nếu gameplay có yêu cầu đó; Signal phát yêu cầu, còn bộ điều phối quản lý trạng thái và tránh lặp.

## 8. Signal, Activation và Control Track

### Signal: marker kích hoạt sự kiện

Một luồng phổ biến:

1. Tạo **Signal Track** và một **Signal Asset** có ý nghĩa, ví dụ `DoorOpenedSignal`.
2. Đặt **Signal Emitter** tại mốc muốn kích hoạt (ví dụ giây 5).
3. Thêm **SignalReceiver** trên `SceneEvents`, bind đúng receiver vào Signal Track.
4. Trong receiver, nối Signal Asset với phản ứng công khai của script (ví dụ phương thức mở cửa hoặc log).
5. Phát, tua, phát lại và skip để quan sát số lần phản ứng thật.

Marker có thể kích hoạt callback tùy các tùy chọn emitter như retroactive/emit once trong phiên bản Timeline đang dùng. **Signal không phải hệ lưu trạng thái gameplay**; nếu phát lại hoặc tua, mã nhận phải bảo đảm hiệu ứng có thể lặp hoặc được chặn theo quy tắc.

### Activation: bật/tắt object trong một đoạn

Activation Track thay đổi trạng thái active của object đã bind theo clip. Hãy kiểm tra **Post-playback State** hoặc cấu hình phục hồi trạng thái tương ứng: một hiệu ứng nên biến mất sau cutscene, còn cửa đã mở trong gameplay có thể cần giữ trạng thái riêng. Dùng Activation để **hiện/ẩn** không thay thế mã quản lý nhiệm vụ, save hay collider logic.

### Control: điều khiển hệ khác

Control Track có thể điều khiển ParticleSystem, Timeline lồng hoặc những object được clip hỗ trợ. Với Control Clip, kiểm tra nguồn `Source Game Object` và exposed references của clip. Nếu lồng nhiều Director, xác định Director nào sở hữu việc phát/dừng, tránh vòng lặp điều khiển và các phụ thuộc khó gỡ khi scene bị unload.

## 9. Phối hợp camera, animation, audio và vật lý

**Camera:** nếu dùng Cinemachine, cần package đúng phiên bản, Cinemachine Brain/camera rig và track tích hợp tương ứng. Với camera thông thường, có thể điều phối bằng Animation Track hoặc script camera; không để Timeline và camera-follow script cùng ghi Transform mà không có chính sách ưu tiên.

**Animation:** Animator Controller có thể điều khiển nhân vật trong gameplay, còn Timeline điều khiển trong cutscene. Khi kết thúc, cần kiểm tra tư thế cuối, root motion và animation trở lại state di chuyển. Đừng mặc định Animation Clip ở giây cuối sẽ tự reset mọi giá trị gameplay.

**Âm thanh:** tách Voice, Ambience, Music thành những output rõ ràng để chỉnh AudioSource/AudioMixer. Đồng bộ thoại với khẩu hình và xem âm lượng trên thiết bị đích; nhiều Audio Track cùng trỏ một AudioSource có thể cần quy tắc pha âm phù hợp.

**Vật lý:** Timeline animate Transform của Rigidbody dynamic có thể xung đột với motor vật lý. Nếu cutscene cần đưa Player tới vị trí, thống nhất việc tạm dừng motor, lựa chọn body mode và cách trao quyền điều khiển sau cảnh; không coi animation vị trí là một hệ va chạm hoàn chỉnh.

## 10. Bài thực hành: cutscene mở cửa dài 7 giây

**Tình huống:** dựng đoạn giới thiệu dài **7 giây**. Hero đứng chờ, bước tới cửa, phản ứng với tín hiệu và phát voice-over. Có thể sử dụng GameObject hình học đơn giản và clip tự tạo; mục tiêu là hiểu **asset, track, clip và binding**, không cần dựng một phim điện ảnh hoàn chỉnh.

### Dữ kiện Timeline

| Track | Clip/marker | Thời điểm | Binding |
| --- | --- | --- | --- |
| `Hero Animation` | Idle | `0–2 giây` | Animator của Hero. |
| `Hero Animation` | Walk | `2–5 giây` | Cùng Animator. |
| `Hero Animation` | Reaction | `5–7 giây` | Cùng Animator. |
| `Voice` | Hội thoại | `3–5 giây` | AudioSource của VoiceOutput. |
| `Door Visibility` | Activation clip | `4–6 giây` | GameObject Door hoặc hiệu ứng minh họa. |
| `Events` | `DoorOpenedSignal` | **Tại giây 5** | SignalReceiver SceneEvents. |

Các khoảng thuộc **cùng Timeline 7 giây**, không phải các đoạn phải cộng nối theo dòng của bảng. Nếu clip nguồn có độ dài khác, phải trim hoặc điều chỉnh nội dung có chủ đích.

### Các bước thực hành

1. Tạo Timeline Asset `OpeningCutscene` và PlayableDirector trên `CutsceneRoot`.
2. Tạo Group Track `Characters` và `Sound`; đặt Animation Track `Hero Animation` và Audio Track `Voice` đúng nhóm.
3. Đặt Idle, Walk, Reaction vào các khoảng tương ứng. Kiểm tra blend/offset để tránh thay đổi vị trí root bất ngờ.
4. Bind `Hero Animation` tới Animator của Hero; bind `Voice` tới AudioSource của VoiceOutput. Dùng Play Mode nghe xem voice bắt đầu ở giây 3.
5. Tạo Activation Track `Door Visibility` và bind tới Door. Thử dừng giữa giây 4–6 và quan sát trạng thái Door sau khi stop.
6. Tạo Signal Asset/Emitter ở giây 5; SignalReceiver nhận sự kiện và log một thông báo. Thử replay để xem phản ứng có bị gọi lặp không.
7. Nếu dự án đã dùng Cinemachine, thêm track camera tương thích phiên bản và tạo hai shot; nếu chưa có package này, bỏ qua camera mà vẫn hoàn thành bài chính.
8. Dùng binding Inspector hoặc code `CutscenePlaybackController`. Với code gán binding trước phát, bảo đảm **Play On Awake** không gây phát sớm.
9. Đổi Animator binding sang một **Hero instance khác** có rig tương thích. Xác minh Timeline Asset không cần chỉnh sửa để phát trên đối tượng mới.
10. Thử dừng sớm, phát lại và skip. Ghi rõ ai trả quyền input/camera cho Player và trạng thái nhiệm vụ khi signal cuối không được phát.

### Tự đối chiếu

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Đổi Animator binding sang Hero khác | Timeline Asset không đổi, nhân vật nhận clip thay đổi nếu rig tương thích. |
| Clip có trên track nhưng Hero không chuyển động | Kiểm tra Animator binding, clip/rig, PlayableDirector và xung đột motor. |
| Voice không phát | Kiểm tra AudioSource binding, clip nguồn, mute/AudioMixer và playback time. |
| Signal không kích hoạt | Kiểm tra emitter, Signal Asset, receiver, phản ứng và thời điểm. |
| Dừng sớm ở giây 4 | Không tự suy ra nhiệm vụ đã hoàn tất; cleanup theo chính sách gameplay. |
| Phát ở scene thứ hai | Binding scene phải được gán lại hoặc khởi tạo bằng mã. |

### Câu hỏi tự kiểm tra

1. Timeline Asset khác PlayableDirector ở nhiệm vụ nào?
2. Tại sao cùng Timeline có thể dùng lại trên hai NPC nhưng vẫn phải bind Animator riêng?
3. Track binding khác exposed reference ở cấp clip ra sao?
4. Vì sao trim Timeline clip không đồng nghĩa sửa AnimationClip/AudioClip nguồn?
5. Vì sao Animation Track có clip vẫn có thể không phát chuyển động trên Hero?
6. Khi nào tách voice và ambience thành hai Audio Track là hợp lý?
7. Vì sao hai clip animation blend vẫn có thể làm nhân vật nhảy vị trí?
8. Sự kiện `PlayableDirector.stopped` có đủ để khẳng định cutscene kết thúc tự nhiên không?
9. Signal ở giây 5 sẽ thế nào khi người chơi skip ở giây 4; ai quyết định hoàn tất nhiệm vụ?
10. Khi Camera hoặc Transform đang do Timeline điều khiển, script nào cần tạm dừng hoặc thay đổi ưu tiên?

**Đáp án định hướng:** (1) Asset tổ chức thời gian; Director phát và nối tới scene. (2) Binding gắn instance, không nằm cứng trong asset. (3) Một cái chọn output cả track; cái khác là tham chiếu riêng cho clip khi loại clip yêu cầu. (4) Chỉ thay cách sử dụng nguồn. (5) Thiếu binding/Animator/rig/Controller hoặc xung đột điều khiển. (6) Khi cần điều khiển mix/âm lượng và thời điểm độc lập. (7) Offset, pose, root motion không đồng bộ. (8) Không; Stop chủ động cũng có thể kích hoạt. (9) Có thể không được phát; gameplay coordinator xử lý skip theo quy tắc. (10) Camera-follow, motor nhân vật hoặc cơ chế viết cùng thuộc tính.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Mở Timeline nhưng không thấy nội dung cần sửa. | Chọn sai GameObject hoặc Director chưa gán Timeline Asset. | Kiểm tra PlayableDirector và lựa chọn trong Hierarchy. |
| Animation Clip có trên track nhưng nhân vật đứng yên. | Animation binding rỗng, rig không phù hợp, Animator bị tắt. | Kiểm tra track output, clip, Avatar và Animator. |
| Cảnh chạy khi actor chưa được tạo. | Play On Awake phát sớm, binding runtime chưa hoàn tất. | Tắt Play On Awake, bind sau khi Instantiate. |
| Cảnh mất binding sau khi unload scene. | Object bị dỡ và tham chiếu không còn. | Điều phối lại binding theo vòng đời scene. |
| Nhân vật nhảy vị trí ở ranh giới clip. | Root offset, clip không khớp hoặc motor đang điều khiển. | Kiểm tra animation root và phân quyền di chuyển. |
| Không nghe tiếng thoại. | AudioSource binding, AudioMixer, mute, clip rỗng hoặc sai thời điểm. | Kiểm tra đường audio và playback time. |
| Signal không gọi phản ứng. | Emitter/asset/receiver/reaction không khớp. | Kiểm tra từng mắt xích và cách emitter phát lại. |
| Cửa trở về trạng thái cũ ngoài ý muốn. | Activation Post-playback State và logic gameplay khác nhau. | Phân biệt trạng thái hiển thị với trạng thái nhiệm vụ. |
| Không thể resume gameplay sau skip. | Chưa trả quyền input/camera hoặc giữ motor bị khóa. | Có đường cleanup cho cả end/skip/interrupt. |
| Camera track không hiện. | Chưa có package/tích hợp Cinemachine phù hợp. | Kiểm tra phiên bản, Brain và track camera. |
| FPS giảm khi phát cảnh đông đối tượng. | Nhiều Animator, AudioSource, hiệu ứng, camera và asset. | Dùng Profiler và tối ưu trên build thiết bị đích. |

## 12. Quy trình nhóm, tái sử dụng và kiểm thử

- Đặt tên track theo chức năng như `Hero Animation`, `Voice`, `Events`, thay vì `Track 1`. Tạo Group Track khi nhiều đối tượng để timeline dễ đọc.
- Quy ước **ai sở hữu binding** của từng cutscene. Khi scene nạp additively hoặc spawn prefab, chỉ phát sau khi các đối tượng bắt buộc đã được gán.
- Dùng **signal để truyền yêu cầu**, không đặt toàn bộ logic lưu trạng thái/cập nhật nhiệm vụ vào một marker không được xử lý khi skip.
- Kiểm thử **phát từ đầu, stop giữa chừng, replay, skip, chuyển scene, timeScale=0**, cùng kết quả sau khi trở về gameplay.
- Khi thay clip nguồn, reimport rig hoặc đổi tên track, kiểm tra cả Timeline Asset, binding của scene instance và những script tìm track theo tên.
- Đo **frame time, CPU animation, bộ nhớ âm thanh, hiệu ứng và chi phí camera** bằng Unity Profiler trên thiết bị đích. Một cutscene đẹp trong Editor chưa chắc có chất lượng phát hành ổn định trên thiết bị yếu.

## Kết luận

Trong Unity, **Timeline Asset tổ chức diễn biến**, **track phân chia trách nhiệm**, **clip định vị nội dung theo thời gian**, còn **PlayableDirector thực thi Timeline và bind output với GameObject/component đang tồn tại**. Hiểu ranh giới này cho phép cùng một cảnh dùng lại qua nhiều scene và prefab mà không gắn cứng nhân vật hoặc AudioSource. Để cutscene đáng tin cậy, cần phối hợp animation, audio, signal, activation và camera với quyền điều khiển gameplay; kiểm tra end/skip/interrupt, quản lý binding theo vòng đời và đo hiệu năng trên bản build đích.
