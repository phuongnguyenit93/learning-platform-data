# Thu thập telemetry để phân tích trải nghiệm và lỗi trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, đội ngũ tạo và phát hành trò chơi bằng Unity: tổ chức scene, GameObject, prefab, viết C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Sau khi game được đưa tới người chơi, một câu hỏi khó xuất hiện: **tại sao người chơi rời bỏ màn hướng dẫn, tại sao tải scene chậm trên một nhóm thiết bị, hoặc lỗi nào xảy ra nhiều nhất trong bản phát hành mới?**

Không thể trả lời những câu hỏi này chỉ bằng `Debug.Log` trong Unity Editor. Ta cần **telemetry**: những quan sát có cấu trúc về hành vi của ứng dụng và trải nghiệm người chơi, được thu thập có mục đích, giới hạn, bảo vệ và phân tích. Telemetry giúp xác định **vấn đề ở đâu**; nó không tự chứng minh **nguyên nhân** và càng không phải giấy phép thu tất cả dữ liệu người chơi.

Bài thuộc chương **Dịch vụ và tích hợp**, đi từ kế hoạch đo, thiết kế sự kiện, thu thập an toàn trong Unity, truyền/lưu dữ liệu, đến đọc funnel và nhóm lỗi. Ví dụ minh họa dùng một trò chơi có ba scene: `Menu`, `Tutorial` và `Arena`.

Sau bài, bạn có thể:

1. Phân biệt **analytics events**, logs, metrics, traces, exception reports và crash reports.
2. Thiết kế sự kiện trả lời một câu hỏi sản phẩm cụ thể, với **schema, version, đơn vị, điều kiện phát sinh và quyền sở hữu**.
3. Đo funnel hướng dẫn, tỷ lệ hoàn thành level, thời gian tải, FPS/frame time và lỗi mà không nhầm các mẫu số.
4. Giới hạn dữ liệu thu thập; quản lý **consent, quyền riêng tư, retention và việc ngừng thu thập**.
5. Viết C# tạo event có cấu trúc, hàng đợi giới hạn và ghi nhận loại lỗi bằng callback không vi phạm thread-safety.
6. Hiểu cơ chế gửi **batch qua HTTPS**, retry, trùng event, offline queue và lifecycle.
7. Phân biệt **managed exception log** với **native crash, ANR, OS kill và hard termination**.
8. Dựng phép tính dung lượng và các metric kiểm định, rồi đọc số liệu có lưu ý thiên lệch.
9. Xây ma trận QA để telemetry **không làm chậm game, không phát lộ bí mật và không tự tạo lỗi mới**.

**Giới hạn:** ví dụ C# là mã minh họa để học và thử trong dự án Unity có API phù hợp. Một pipeline production còn phải có backend, bảo mật, chính sách dữ liệu và cơ chế chẩn đoán riêng cho từng nền tảng. Bài không tuyên bố các API/cloud dashboard của một nhà cung cấp bất kỳ luôn giữ nguyên giữa các phiên bản.

## 1. Telemetry là gì và không phải gì?

Telemetry là tập hợp các **tín hiệu có định dạng và thời điểm**, được hệ thống phát ra để giúp đội ngũ hiểu hoạt động của game. Một sự kiện có thể mô tả “người chơi bắt đầu level 3”, một số đo có thể mô tả “thời gian tải scene 1.200 ms”, còn một báo cáo lỗi có thể mô tả “loại exception X xuất hiện ở bản build Y”.

### Sáu nguồn dữ liệu thường gặp

| Nguồn | Dùng để trả lời | Ví dụ |
| --- | --- | --- |
| **Gameplay event** | Người chơi thực hiện hoặc hoàn tất bước nào? | `tutorial_started`, `level_completed` |
| **Product analytics** | Funnel, tỷ lệ quay lại, mức sử dụng tính năng ra sao? | Hoàn thành tutorial theo bản build |
| **Performance metric** | Frame time, tải scene, memory, CPU/GPU ra sao? | `scene_load_duration_ms`, p95 frame time |
| **Structured log** | Điều gì xảy ra trong một tiến trình có ngữ cảnh? | Scene load failure code, asset group |
| **Exception/error report** | Đoạn code nào gây exception hoặc lỗi được bắt? | Loại lỗi, bản build, fingerprint |
| **Crash/ANR report** | Process bị dừng, treo hay OS kết thúc trong điều kiện nào? | Native crash, app not responding |

**Phân biệt quan trọng:** callback log/exception trong Unity **không có khả năng bảo đảm ghi nhận mọi crash**. Một native crash, lỗi GPU driver, OS memory kill hoặc ứng dụng bị kill có thể xảy ra trước khi mã managed kịp gửi dữ liệu. Muốn theo dõi đầy đủ hơn phải kết hợp giải pháp crash reporting/OS diagnostics được hỗ trợ, đồng thời thừa nhận vẫn có các trường hợp không quan sát được.

### Analytics khác debug logging

Một câu log:

```text
[PlayerController] Alice failed at room 3, hp=0,
position=(125.1, 0, 48.9), device=..., token=...
```

không phải một event analytics tốt. Nó vừa thiếu schema ổn định, vừa có thể chứa **thông tin định danh hoặc bí mật không cần thiết**.

Một event phù hợp hơn:

```json
{
  "event_name": "level_failed",
  "schema_version": 1,
  "level_id": 3,
  "failure_reason": "enemy_hit",
  "elapsed_ms": 78320,
  "build_version": "1.4.2"
}
```

Các giá trị là ví dụ. Production cần session context, consent, nguồn phát, validation và kiểm soát dữ liệu ở các tầng khác.

## 2. Bắt đầu bằng câu hỏi sản phẩm, không bắt đầu bằng SDK

Một kế hoạch telemetry tốt bắt đầu với **quyết định đội ngũ định đưa ra**.

| Câu hỏi | Sự kiện/số đo cần có | Quyết định có thể rút ra |
| --- | --- | --- |
| Người chơi bỏ ở bước nào trong tutorial? | `tutorial_started`, `tutorial_step_completed`, `tutorial_completed` | Thiết kế lại bước có drop-off |
| Level nào quá khó? | `level_started`, `level_failed`, `level_completed`, `failure_reason` | Đánh giá độ khó và checkpoint |
| Scene nào tải chậm ở thiết bị thấp? | `scene_load_started`/`completed`, duration, device tier | Tối ưu asset loading |
| Bản build mới có tạo lỗi? | Error fingerprints, build version, affected sessions | Rollback, hotfix, phân loại ưu tiên |
| Mobile có giật sau 15 phút? | Sample frame time, thermal/device tier và thời điểm | Đo throttling, hiệu năng theo phiên |
| Một nút mới có ai dùng không? | `feature_shown`, `feature_used` | Điều chỉnh vị trí hoặc lời hướng dẫn |

Không cần đo mọi lần `Transform.position` thay đổi. Các event phải **có giá trị diễn giải** và không tạo quá nhiều dữ liệu.

### Một “measurement brief” tối thiểu

Trước khi viết instrumentation cho một tính năng, ghi rõ:

1. **Giả thuyết:** ví dụ “tutorial bước 4 gây rời bỏ”.
2. **Đối tượng:** người chơi/phiên/level attempts nào?
3. **Sự kiện:** khi nào chính xác phát ra, một lần hay nhiều lần?
4. **Thuộc tính:** ID có nghĩa, enum lý do, thời lượng, phiên bản; trường nào tuyệt đối không gửi?
5. **Định nghĩa chỉ số:** mẫu số và cửa sổ thời gian.
6. **Biện pháp chống nhiễu:** phân biệt lỗi, retry, offline và duplicated events.
7. **Tiêu chí hành động:** khi nào điều tra sâu, khi nào thay gameplay?
8. **Privacy/retention:** được thu theo cơ sở/quy trình nào, giữ bao lâu, ai được xem?

**Một dashboard nhiều biểu đồ không thay thế measurement brief.** Nếu không định nghĩa sự kiện, hai nhóm có thể hiểu “tutorial_completed” khác nhau và kết luận trái ngược.

## 3. Thiết kế event taxonomy và tên ổn định

Dùng tên event **dễ hiểu, nhất quán và có khả năng mở rộng**. Một bộ ban đầu cho game `Menu → Tutorial → Arena` có thể như sau:

| Tên event | Phát khi | Thuộc tính hợp lệ ví dụ |
| --- | --- | --- |
| `session_started` | Session gameplay được khởi tạo thành công | Build, platform tier, anonymous session ID |
| `tutorial_started` | Người chơi thật sự vào tutorial | Tutorial version |
| `tutorial_step_completed` | Xác nhận hoàn tất một bước | Step ID trong allowlist |
| `tutorial_completed` | Tất cả yêu cầu tutorial được xác nhận | Duration ms, tutorial version |
| `level_started` | Authority/gameplay xác nhận bắt đầu attempt | Level ID, difficulty code |
| `level_failed` | Attempt kết thúc không thành công | Level ID, reason code, elapsed ms |
| `level_completed` | Attempt kết thúc thành công | Level ID, elapsed ms |
| `scene_load_completed` | Scene đã đạt điểm sẵn sàng được định nghĩa | Scene code, duration ms |
| `performance_sampled` | Đúng mốc sample định trước | Frame time p95, sample count, device tier |
| `error_observed` | Hệ quan sát thấy loại lỗi được phép ghi nhận | Error category, build, scene |
| `session_ended` | Kết thúc có thể quan sát được | Duration, end reason code |

### Không để event name thay đổi tùy dữ liệu

Không tạo `level_completed_1`, `level_completed_2` hay `error_ArgumentException_42` như các tên sự kiện vô hạn. Dùng **tên cố định + thuộc tính đã giới hạn**, vì các tên có cardinality cao làm query và kiểm soát dữ liệu khó khăn.

Nên có **schema registry hoặc tài liệu hợp đồng**: một event được định nghĩa một lần, nhiều đội sử dụng thống nhất.

### Khi nào phát event?

- `level_started`: khi level **sẵn sàng cho người chơi hành động**, không phải cứ gọi `LoadSceneAsync` là đã bắt đầu.
- `level_completed`: khi trạng thái thắng đã được **commit theo luật gameplay**, không phải lúc phát VFX chiến thắng.
- `level_failed`: khi attempt đã kết thúc; không phát lại mỗi frame sau khi HP về 0.
- `scene_load_completed`: chọn rõ mốc “scene activation” hay “asset/warm-up sẵn sàng”.
- `tutorial_completed`: theo state xác nhận hoàn tất, không đồng nhất với việc người chơi đã đóng popup cuối.

Nếu một màn hình có thể mở lại nhiều lần, event có thể mang `attempt_id` hoặc `step_attempt` để phân tích retry thay vì đếm trùng như người dùng mới.

## 4. Schema: mỗi trường cần hợp đồng rõ ràng

Một event envelope có thể gồm:

```json
{
  "schema_version": 1,
  "event_id": "ephemeral-unique-id",
  "event_name": "level_failed",
  "session_id": "random-per-session",
  "utc_time": "2026-12-15T08:00:00Z",
  "app_version": "1.4.2",
  "platform": "Android",
  "scene_code": "arena",
  "level_id": 3,
  "duration_ms": 78320,
  "failure_reason": "enemy_hit"
}
```

Đây là **ví dụ định dạng**, không phải cấu trúc bắt buộc của Unity Analytics hay một dịch vụ cụ thể.

| Trường | Định nghĩa cần ghi | Lưu ý |
| --- | --- | --- |
| `schema_version` | Phiên bản hợp đồng dữ liệu | Tăng khi có breaking change |
| `event_id` | ID ngẫu nhiên cho một event phát sinh | Dùng de-duplicate khi retry |
| `event_name` | Tên trong danh sách kiểm soát | Không chứa username hoặc text tự do |
| `session_id` | ID tạm thời của một phiên | Không mặc định biến thành ID người dùng lâu dài |
| `utc_time` | Thời điểm theo đồng hồ client | Có thể sai; không làm bằng chứng server-authoritative |
| `received_at` | Thời điểm server nhận | Hữu ích kiểm tra upload trễ/offline |
| `app_version` | Phiên bản game | Kèm build ID/revision nếu cần phân biệt hotfix |
| `scene_code` | ID scene hoặc enum đã quy ước | Tránh free-text có cardinality không kiểm soát |
| `level_id` | ID level số nguyên trong phạm vi hợp lệ | Không nhận giá trị tùy ý |
| `duration_ms` | Mili giây, từ mốc bắt đầu/kết thúc đã định nghĩa | Tránh lẫn seconds/milliseconds |
| `reason_code` | Enum lý do thất bại/lỗi | Không mặc định gửi raw exception message |

### Vì sao cần cả event time và received time?

Một điện thoại mất mạng có thể phát event lúc 10:00 nhưng chỉ gửi được lúc 10:20. Nếu server dùng **thời điểm nhận** làm thời điểm chơi, thứ tự funnel và phân tích theo giờ bị méo. Ngược lại, thời gian client có thể sai vì đồng hồ hệ thống hoặc hành vi giả mạo.

Nên lưu cả hai, định nghĩa **cửa sổ chấp nhận độ trễ**, và coi client timestamp là **dữ liệu quan sát không đáng tin cho phần thưởng/xếp hạng**.

### Phiên bản schema không thay thế phiên bản ứng dụng

Một bản build mới có thể vẫn phát event schema version 1. Ngược lại, cùng app version có thể phát hai schema trong thời kỳ di chuyển dữ liệu. Query cần phân biệt hai khái niệm này và không silently trộn đơn vị.

## 5. Session, identity và quyền riêng tư

Không phải mọi telemetry cần biết **người chơi là ai**.

### Ba cấp định danh

- **Event ID:** định danh một lần phát sinh để xử lý retry/trùng.
- **Session ID ngẫu nhiên:** nhóm các event trong một phiên hoạt động. Có thể reset mỗi lần app chạy hoặc theo định nghĩa session.
- **Account/User ID:** định danh dài hạn, có thể cần cho một số metric nhưng **tăng đáng kể yêu cầu privacy/security**.

Với bài lab chỉ đo funnel, hiệu năng và lỗi, **session ID tạm thời** thường đã đủ để minh họa. Không thu tên, email, chat, vị trí GPS, địa chỉ nhà, số điện thoại, advertising ID hoặc một bộ nhận diện thiết bị ổn định chỉ để tính tỷ lệ hoàn thành tutorial.

### Event ID không đồng nghĩa bảo mật

Một `Guid.NewGuid()` giúp giảm xác suất trùng ID, nhưng không chứng minh người gửi là tài khoản hợp lệ và không chống giả mạo một mình. Nếu telemetry liên quan phần thưởng/tiền tệ, backend phải lấy dữ liệu từ **authoritative game state**, không coi bất cứ event client nào là bằng chứng đã thắng trận.

### Không log dữ liệu ngoài mục đích

| Không nên thu mặc định | Thay thế phục vụ phân tích |
| --- | --- |
| Raw player name/chat | Event code, thống kê tổng hợp nếu cần |
| Full access/refresh token | Auth failure category, correlation ID không bí mật |
| Chính xác tọa độ/player path | Khu vực hoặc zone ID có giới hạn nếu cần |
| Địa chỉ IP trong client analytics | Region/device tier nếu cần và hợp lệ |
| Toàn bộ exception text/stack chưa kiểm duyệt | Fingerprint/category được lọc, crash SDK có data policy |
| Raw save file/inventory chi tiết | Level/state codes, thống kê không nhạy cảm |
| Hardware serial/định danh ổn định | Nhóm hiệu năng thiết bị rộng |

**Dữ liệu đã “ẩn danh” theo tên gọi không chắc là không thể nhận diện**: session ID, dấu thời gian hiếm và nhiều thuộc tính kết hợp có thể tái nhận diện. Tối thiểu hóa ngay từ nguồn là tốt hơn chỉ ẩn tên ở dashboard.

## 6. Consent, minh bạch, retention và quyền từ chối

Chính sách thu thập phụ thuộc loại dữ liệu, thị trường, độ tuổi người dùng, nền tảng phân phối và quy định áp dụng. Không giả định mọi game được phép gửi analytics ngay từ lần mở đầu hoặc mọi dữ liệu chẩn đoán luôn cần cùng một biểu mẫu.

Một thiết kế thận trọng nên:

1. Phân loại telemetry: **thiết yếu cho vận hành/bảo mật** và **phân tích tùy chọn** theo cơ sở phù hợp.
2. Hiển thị thông tin rõ về **mục đích, loại dữ liệu, đơn vị nhận, lưu giữ và cách thay đổi lựa chọn**.
3. Với loại thu thập cần consent, **mặc định chưa gửi trước khi có lựa chọn hợp lệ**.
4. Khi người dùng tắt phân tích, **dừng thu**, xóa buffer chưa gửi và hủy request đang có thể hủy.
5. Nêu rõ: **gói đã đến server trước lúc tắt không thể “thu hồi khỏi mạng”**; backend cần chính sách xóa/retention phù hợp.
6. Không ghi telemetry nhạy cảm vào `PlayerPrefs` hoặc local log như một cách tránh consent.
7. Xác định người/nhóm được quyền truy cập, thời hạn lưu, aggregate, xóa và audit.
8. Với sản phẩm cho trẻ em hoặc dữ liệu đặc biệt, sử dụng quy trình pháp lý/chính sách sản phẩm phù hợp; không suy từ ví dụ code.

### Consent phải là trạng thái runtime thực

Một checkbox trong Unity UI không có giá trị nếu client vẫn tải SDK và tự động gửi mọi event trước khi xử lý lựa chọn. Cần kiểm tra **thứ tự khởi tạo và các collection mặc định của SDK được dùng**, nhất là khi framework có automatic collection hoặc automatic crash reporting.

**SDK không thể thay thế privacy policy.** Nếu dùng một dịch vụ phân tích được quản lý, hãy kiểm tra version, vùng lưu dữ liệu, loại định danh, chế độ privacy và khả năng tắt collection/xóa theo điều khoản thực của sản phẩm.

## 7. Instrumentation architecture trong Unity

Các scene, component và hệ gameplay không nên tự mở HTTP request mỗi khi có một thao tác. Tốt hơn là có **một lớp collector** với interface ổn định.

```mermaid
flowchart LR
    A["Gameplay/Scene/UI"] --> B["Telemetry API: event có kiểu"]
    C["Error observer"] --> B
    D["Performance sampler"] --> B
    B --> E["Consent + validation + bounded queue"]
    E --> F["Batching / retry / backoff"]
    F --> G["HTTPS ingress được kiểm soát"]
    G --> H["Validate schema + deduplicate"]
    H --> I["Storage / aggregate / dashboards"]
```

### Quyền sở hữu của mỗi lớp

| Lớp | Nhiệm vụ |
| --- | --- |
| **Gameplay** | Phát event ở trạng thái có ý nghĩa: started/failed/completed |
| **Collector** | Gắn session/schema/build, giới hạn thuộc tính, không ghi PII |
| **Consent gate** | Quyết định có được thu/giữ/gửi không |
| **Queue** | Chịu mất mạng hoặc thời điểm upload chưa hợp lý, có giới hạn bộ nhớ |
| **Sender** | HTTPS, timeout, batching, retry, xử lý shutdown |
| **Backend ingress** | Xác thực/giới hạn payload, schema và event ID, chống abuse |
| **Warehouse/dashboard** | Aggregate, query, retention, quyền truy cập và phân tích |

**Không đồng nhất record với upload.** `RecordLevelCompleted` nên cập nhật một hàng đợi nhẹ, không chặn gameplay để đợi mạng. Việc gửi có thể được xử lý theo batch sau đó.

### Đừng gắn collector vào mọi prefab

Nếu mỗi enemy prefab giữ một collector riêng, 1.000 NPC có thể tạo 1.000 session IDs, hàng đợi và timers vô ích. Dùng **một owner theo phiên** hoặc một service do bootstrap quản lý. Với `DontDestroyOnLoad`, bảo đảm không sinh bản sao khi scene mới load.

## 8. C# lab: hàng đợi sự kiện có giới hạn và observer lỗi đa luồng

Đây là ví dụ **không gửi dữ liệu lên mạng**. Nó minh họa cách:

- Thu các event có kiểu cố định, không nhận raw player text.
- Chỉ thu sau khi người chơi **đồng ý**.
- Có **session ID ngẫu nhiên** trong bộ nhớ.
- Giới hạn **256 records**, bỏ event mới khi đầy và tăng bộ đếm.
- Ghi nhận `LogType.Error`/`Exception`/`Assert` từ `Application.logMessageReceivedThreaded` bằng một **thread-safe bounded buffer**, không gọi Unity Object API trong callback.
- Cung cấp batch JSON cho sender sau đó, chỉ xóa khỏi queue sau khi backend xác nhận thành công.

Cách thử: tạo file `GameTelemetryCollector.cs` trong project Unity. API sử dụng có trên nhiều bản Unity hiện đại; nếu dùng bản cũ, kiểm tra tương thích của `JsonUtility`, `Application.logMessageReceivedThreaded` và .NET API trước khi áp dụng.

```csharp
using System;
using System.Collections.Generic;
using System.Globalization;
using UnityEngine;
using UnityEngine.SceneManagement;

public enum TelemetryCode
{
    LevelStarted,
    LevelCompleted,
    LevelFailed,
    ErrorObserved
}

public enum LevelFailureReason
{
    Unknown,
    EnemyHit,
    OutOfTime,
    PlayerQuit
}

[Serializable]
public sealed class TelemetryRecord
{
    public int schemaVersion = 1;
    public string eventId;
    public string eventName;
    public string sessionId;
    public string eventTimeUtc;
    public string appVersion;
    public string sceneCode;
    public int levelId;
    public int durationMs;
    public string reasonCode;
}

[Serializable]
public sealed class TelemetryBatch
{
    public TelemetryRecord[] events;
}

public sealed class GameTelemetryCollector : MonoBehaviour
{
    private const int MaxPendingRecords = 256;
    private const int MaxThreadedErrors = 32;
    private const int MaxErrorsPerFrame = 8;

    // Chỉ được thao tác với _records trên Unity main thread.
    private readonly Queue<TelemetryRecord> _records =
        new Queue<TelemetryRecord>();

    // Callback log có thể chạy ở worker: lock bảo vệ queue này.
    private readonly object _errorGate = new object();
    private readonly Queue<LogType> _threadErrors =
        new Queue<LogType>();

    private bool _consented;
    private string _sessionId;
    private int _droppedRecords;

    public int DroppedRecords => _droppedRecords;
    public int PendingCount => _records.Count;

    public bool HasConsent
    {
        get
        {
            lock (_errorGate)
                return _consented;
        }
    }

    private void Awake()
    {
        // Chỉ tồn tại trong phiên; không lấy identifier máy.
        _sessionId = Guid.NewGuid().ToString("N");
    }

    private void OnEnable()
    {
        Application.logMessageReceivedThreaded +=
            OnLogReceivedFromAnyThread;
    }

    private void OnDisable()
    {
        Application.logMessageReceivedThreaded -=
            OnLogReceivedFromAnyThread;
    }

    // Chỉ gọi qua UI/Privacy service trên MAIN thread.
    public void SetConsent(bool allowed)
    {
        lock (_errorGate)
        {
            _consented = allowed;

            if (!allowed)
                _threadErrors.Clear();
        }

        if (!allowed)
        {
            // Không giữ dữ liệu chưa gửi sau khi từ chối.
            _records.Clear();

            // Tránh nối phiên mới với session cũ.
            _sessionId = Guid.NewGuid().ToString("N");
        }
    }

    // Callback có thể chạy từ worker:
    // KHÔNG gọi Transform, SceneManager hay Debug.Log ở đây.
    private void OnLogReceivedFromAnyThread(
        string condition, string stackTrace, LogType type)
    {
        if (type != LogType.Error &&
            type != LogType.Exception &&
            type != LogType.Assert)
            return;

        lock (_errorGate)
        {
            if (!_consented ||
                _threadErrors.Count >= MaxThreadedErrors)
                return;

            // Không lưu condition/stackTrace chưa lọc:
            // có thể chứa token hoặc dữ liệu người chơi.
            _threadErrors.Enqueue(type);
        }
    }

    private void Update()
    {
        // Drain có giới hạn, chạy trên main thread.
        for (int i = 0; i < MaxErrorsPerFrame; i++)
        {
            LogType type;

            lock (_errorGate)
            {
                if (_threadErrors.Count == 0)
                    break;

                type = _threadErrors.Dequeue();
            }

            Record(
                TelemetryCode.ErrorObserved,
                0,
                0,
                type.ToString());
        }
    }

    public void RecordLevelStarted(int levelId)
    {
        Record(TelemetryCode.LevelStarted,
            levelId, 0, "none");
    }

    public void RecordLevelCompleted(
        int levelId, int elapsedMilliseconds)
    {
        Record(TelemetryCode.LevelCompleted,
            levelId, elapsedMilliseconds, "none");
    }

    public void RecordLevelFailed(
        int levelId, int elapsedMilliseconds,
        LevelFailureReason reason)
    {
        Record(TelemetryCode.LevelFailed,
            levelId, elapsedMilliseconds,
            reason.ToString());
    }

    private void Record(
        TelemetryCode code, int levelId,
        int elapsedMilliseconds, string reason)
    {
        // Contract: các lời gọi gameplay chỉ đến từ main.
        if (!HasConsent)
            return;

        if (levelId < 0 || levelId > 9999 ||
            elapsedMilliseconds < 0 ||
            elapsedMilliseconds > 86400000)
            return;

        if (_records.Count >= MaxPendingRecords)
        {
            // Bỏ event mới để không thay đổi
            // phần đầu batch đang đợi backend ACK.
            _droppedRecords++;
            return;
        }

        _records.Enqueue(new TelemetryRecord
        {
            eventId = Guid.NewGuid().ToString("N"),
            eventName = ToWireName(code),
            sessionId = _sessionId,
            eventTimeUtc = DateTime.UtcNow.ToString(
                "O", CultureInfo.InvariantCulture),
            appVersion = Application.version,
            sceneCode =
                SceneManager.GetActiveScene().name,
            levelId = levelId,
            durationMs = elapsedMilliseconds,
            reasonCode = reason
        });
    }

    private static string ToWireName(TelemetryCode code)
    {
        switch (code)
        {
            case TelemetryCode.LevelStarted:
                return "level_started";
            case TelemetryCode.LevelCompleted:
                return "level_completed";
            case TelemetryCode.LevelFailed:
                return "level_failed";
            default:
                return "error_observed";
        }
    }

    // Tất cả API batch/ACK chỉ gọi từ main thread.
    public bool TryCreateBatch(
        int requestedCount,
        out string json,
        out string lastEventId,
        out int itemCount)
    {
        json = null;
        lastEventId = null;
        itemCount = 0;

        if (!HasConsent || _records.Count == 0)
            return false;

        int limit = Math.Min(
            Math.Max(1, requestedCount), 32);

        var batch = new List<TelemetryRecord>();

        foreach (TelemetryRecord item in _records)
        {
            if (batch.Count == limit)
                break;

            batch.Add(item);
            lastEventId = item.eventId;
        }

        itemCount = batch.Count;
        json = JsonUtility.ToJson(
            new TelemetryBatch
            {
                events = batch.ToArray()
            });

        return itemCount > 0;
    }

    // Gọi sau khi backend đã CHẤP NHẬN toàn batch.
    // Không ACK khi timeout hoặc status thất bại.
    public bool ConfirmBatchDelivered(
        string lastEventId, int itemCount)
    {
        if (!HasConsent ||
            itemCount <= 0 ||
            itemCount > _records.Count)
            return false;

        int index = 0;
        string actualLastId = null;

        foreach (TelemetryRecord item in _records)
        {
            index++;

            if (index == itemCount)
            {
                actualLastId = item.eventId;
                break;
            }
        }

        if (!string.Equals(
                actualLastId, lastEventId,
                StringComparison.Ordinal))
            return false;

        for (int i = 0; i < itemCount; i++)
            _records.Dequeue();

        return true;
    }
}
```

### Cách dùng từ gameplay

Gắn collector vào một GameObject sống xuyên phiên, chỉ tạo **một instance**. Ví dụ khi tutorial/level báo kết quả:

```csharp
// MAIN THREAD, tại nơi gameplay thật sự commit trạng thái.
// Biến telemetry là reference đã gán trong Inspector.
telemetry.RecordLevelStarted(levelId);

// Khi level được xác nhận hoàn tất:
telemetry.RecordLevelCompleted(
    levelId, elapsedMilliseconds);

// Khi game xác nhận thất bại:
telemetry.RecordLevelFailed(
    levelId, elapsedMilliseconds,
    LevelFailureReason.EnemyHit);
```

UI riêng cho Privacy/Analytics gọi `telemetry.SetConsent(true)` **chỉ sau khi lựa chọn phù hợp đã được ghi nhận**. Gọi `SetConsent(false)` khi người chơi tắt tùy chọn, và bảo đảm sender cũng nhận sự kiện này để hủy request đang thực hiện nếu có.

### Giới hạn của lab

- Collector **chưa bền vững qua app kill/crash**: queue chỉ ở memory, mất nếu process bị kết thúc. Đây là lựa chọn có chủ đích cho lab nhằm không lưu PII/telemetry không kiểm soát vào đĩa.
- Không capture raw stack trace nên **không đủ để phân nhóm chính xác từng exception**. Muốn crash/exception grouping cần giải pháp phù hợp có lọc dữ liệu, symbolication và chính sách privacy.
- `LogType.Error` có thể phát từ các hệ khác; telemetry này chỉ ghi **loại lỗi**, không khẳng định đó là exception thực hay crash.
- Trong log callback, **chỉ dùng lock + enqueue enum**; không truy cập GameObject/SceneManager hoặc gọi thêm `Debug.Log` làm phát sinh vòng phản hồi.
- Buffer tối đa 256 event: khi offline lâu sẽ **drop new events**, có bộ đếm `DroppedRecords` để quan sát trong QA. Không có cơ chế tự bảo toàn 100% event.
- `ConfirmBatchDelivered` chỉ phù hợp khi **một sender đang xử lý một batch tại một thời điểm**. Nếu gửi nhiều batch cùng lúc hoặc nhiều collector, cần giao thức ACK/idempotency tinh vi hơn.
- Giá trị scene name lấy từ Unity khi Record trên main; nếu scene có tên nhạy cảm/tự sinh theo người dùng, thay bằng **scene code trong allowlist** trước khi production.
- `levelId=0` được dành cho các event không thuộc level; server cần validate tương ứng. Giá trị thời gian đến 86.400.000 ms (24 giờ) là giới hạn minh họa, không áp dụng chung.
- Không dùng event client như bằng chứng **thắng trận, phần thưởng hoặc thanh toán**.

## 9. C# lab: gửi batch qua HTTPS khi đã được cho phép

Sender dưới đây sử dụng **UnityWebRequest** qua HTTPS. Nó gửi từng batch khi đến kỳ, **không ghi credential bí mật trong Player build**, kiểm tra HTTP status rồi mới ACK events. Đây là **transport lab**, không phải hệ production có durable storage, exponential backoff, ký request và kiểm soát backend đầy đủ.

Tạo `TelemetryBatchSender.cs`:

```csharp
using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

public sealed class TelemetryBatchSender : MonoBehaviour
{
    [SerializeField]
    private GameTelemetryCollector collector;

    // Thay bằng endpoint QA thuộc quyền quản lý
    // của bạn. .invalid không phải dịch vụ thật.
    [SerializeField]
    private string endpointUrl =
        "https://telemetry.example.invalid/v1/batch";

    [SerializeField, Min(5f)]
    private float intervalSeconds = 20f;

    [SerializeField, Range(1, 32)]
    private int maxBatchSize = 20;

    private Coroutine loop;
    private UnityWebRequest activeRequest;
    private bool sending;

    private void OnEnable()
    {
        loop = StartCoroutine(SendLoop());
    }

    private IEnumerator SendLoop()
    {
        while (true)
        {
            yield return new WaitForSecondsRealtime(
                intervalSeconds);

            if (sending ||
                collector == null ||
                !collector.HasConsent)
                continue;

            yield return SendOnce();
        }
    }

    private IEnumerator SendOnce()
    {
        if (collector == null ||
            !collector.HasConsent)
            yield break;

        // Không gửi tới endpoint HTTP hoặc URL sai.
        if (!Uri.TryCreate(
                endpointUrl, UriKind.Absolute,
                out Uri endpoint) ||
            endpoint.Scheme != Uri.UriSchemeHttps)
            yield break;

        if (!collector.TryCreateBatch(
                maxBatchSize,
                out string json,
                out string lastId,
                out int count))
            yield break;

        sending = true;

        byte[] body = Encoding.UTF8.GetBytes(json);

        UnityWebRequest request =
            new UnityWebRequest(
                endpointUrl,
                UnityWebRequest.kHttpVerbPOST);

        request.uploadHandler =
            new UploadHandlerRaw(body);

        request.downloadHandler =
            new DownloadHandlerBuffer();

        request.SetRequestHeader(
            "Content-Type", "application/json");

        request.timeout = 10;
        activeRequest = request;

        yield return request.SendWebRequest();

        bool accepted =
            request.result ==
                UnityWebRequest.Result.Success &&
            request.responseCode >= 200 &&
            request.responseCode < 300;

        activeRequest = null;
        request.Dispose();

        // Không xóa queue nếu server không xác nhận.
        // Backend phải deduplicate theo eventId vì ACK
        // có thể mất sau khi đã nhận dữ liệu.
        if (accepted && collector.HasConsent)
            collector.ConfirmBatchDelivered(
                lastId, count);

        sending = false;
    }

    // Gọi cùng UI privacy. Vừa xử lý collector,
    // vừa hủy request đang gửi khi tắt consent.
    public void SetAnalyticsConsent(bool allowed)
    {
        if (collector != null)
            collector.SetConsent(allowed);

        if (!allowed && activeRequest != null)
            activeRequest.Abort();
    }

    private void OnDisable()
    {
        // Tránh giữ HTTP request sau khi sender mất owner.
        if (activeRequest != null)
        {
            activeRequest.Abort();
            activeRequest.Dispose();
            activeRequest = null;
        }

        if (loop != null)
        {
            StopCoroutine(loop);
            loop = null;
        }

        sending = false;
    }
}
```

### Thiết lập thử nghiệm

1. Gắn `GameTelemetryCollector` và `TelemetryBatchSender` vào một bootstrap GameObject duy nhất.
2. Gán reference Collector trong Inspector.
3. Dùng **endpoint HTTPS QA do đội ngũ kiểm soát**; tên miền `example.invalid` chỉ để minh họa và sẽ không gửi được.
4. Bảo đảm backend trả **2xx chỉ khi đã chấp nhận toàn bộ batch**; nếu backend trả partial success hoặc async acceptance, phải mở rộng giao thức ACK theo kết quả thực.
5. Chưa consent: phát LevelStarted nhưng queue không tăng, không có request.
6. Cho consent: phát vài event, chờ batch interval; kiểm tra request body trên backend QA.
7. Trả HTTP 500/timeout: queue không được ACK; thử lại ở vòng sau.
8. Trả HTTP 2xx: queue giảm đúng số item của batch.
9. Tắt consent khi request đang gửi: sender abort, collector xóa queue; xác nhận sau đó **không gửi batch tiếp**.
10. Disable GameObject khi upload đang chạy: request và coroutine phải được dừng/dọn theo lifecycle.

### Giới hạn quan trọng của sender

- Không có **retry exponential backoff/jitter**; interval cố định có thể tạo tải đồng loạt lúc backend lỗi. Production nên thêm backoff có trần, jitter, tôn trọng `Retry-After` nếu hợp đồng hỗ trợ và circuit breaker.
- Không có **local durable queue**; nếu app bị kill, các event chưa gửi mất. Nếu cần lưu offline, phải có quota/dung lượng, TTL, mã hóa khi phù hợp, cleanup khi opt-out và kiểm tra quyền riêng tư.
- Không chứng minh request luôn đến trước `OnApplicationQuit`; tránh block main thread chờ flush khi thoát.
- Backend ingress phải **validate schema, size, rate và authentication policy**, vì dữ liệu client có thể bị giả. HTTPS bảo vệ đường truyền nhưng không xác nhận sự kiện gameplay là thật.
- Một HTTP 2xx từ backend không tự chứng minh dashboard/warehouse đã xử lý vĩnh viễn: cần định nghĩa **ACK semantics** rõ theo hệ thống.
- Đã gọi `Abort` không có nghĩa bytes chưa đến server; xử lý tắt consent/xóa dữ liệu cần có cả **backend policy**.
- Endpoint chỉ kiểm tra HTTPS scheme; production cần cấu hình domain allowlist/certificate/TLS theo SDK, environment separation và bảo vệ remote config khỏi redirect trái phép.
- Không in body/response chứa token hoặc người dùng vào log.
- Không thực hiện HTTP request trong mỗi frame hoặc mỗi enemy update. Batching là một phần của ngân sách hiệu năng.

## 10. Thread-safety, lỗi callback và Unity lifecycle

Telemetry phải **ít tác động nhất có thể** đến đường chơi chính. Một event phát ra khi NPC trúng đạn không được làm chậm frame vì gọi mạng đồng bộ hoặc serialize cả object graph.

### Thread-safe logging khác truy cập Unity Objects

`Application.logMessageReceivedThreaded` có thể gọi callback **từ nhiều thread**. Trong callback, không gọi `SceneManager.GetActiveScene()`, `transform.position`, `GetComponent` hay UI. Ví dụ collector chỉ:

- Kiểm tra `LogType`.
- Lock rất ngắn.
- Đưa enum vào bounded queue.
- Trả về ngay.

Sau đó `Update` ở **main thread** mới tạo TelemetryRecord chứa `Application.version` và scene code. Thao tác này cũng tránh việc gọi `Debug.Log` bên trong callback khiến telemetry tự tạo thêm log và lặp vô hạn.

### Nếu dùng Jobs/Burst

Không tạo event từ hàng nghìn `IJobParallelFor.Execute`. Job nên xuất **dữ liệu tổng hợp/native results** qua interface phù hợp; main thread sau `JobHandle.Complete()` mới phát một event có ý nghĩa. Không mang `GameObject` hoặc `MonoBehaviour` vào job để gửi telemetry.

### Vòng đời scene

Nếu collector thuộc scene `Menu` và bị Destroy khi chuyển `Arena`, hàng đợi có thể mất. Chọn một trong hai policy:

- **Persistent bootstrap service:** sống xuyên scene, có đúng một instance, cleanup khi app thoát/đổi profile/consent.
- **Scene-scoped telemetry:** sự kiện được chuyển cho một service owner lâu dài trước khi scene unload.

Không tạo một collector mỗi lần scene load nếu gameplay mong muốn **một session duy nhất**. Với additive scene hoặc domain reload settings trong Editor, kiểm tra đăng ký/hủy callback để tránh xử lý một log nhiều lần.

### Khi ứng dụng pause và resume

Mobile có thể bị OS suspend bất ngờ. Không giả định có thể hoàn tất mọi network request khi `OnApplicationPause(true)`. Có thể thử gửi batch nhỏ khi được phép, nhưng **không block frame** và không hứa giao hàng 100%. Khi resume, đối chiếu session policy, thời điểm và các event có thể bị trễ.

## 11. Crash, exception và error grouping

**Không phải mọi error đều là crash**, và không phải mọi crash tạo ra một dòng error telemetry.

### Ba cấp quan sát

| Loại | Ví dụ | Cách thu phù hợp |
| --- | --- | --- |
| **Gameplay-handled error** | Asset không tải, HTTP timeout, prefab thiếu | Event code do code tự phát tại nơi xử lý |
| **Managed exception/log** | `NullReferenceException` được Unity log | Callback lỗi, crash/exception SDK hoặc công cụ tương thích |
| **Process/native crash/ANR/OS kill** | Native crash, driver fail, Android ANR, iOS termination | Crash SDK/OS diagnostics/symbolication, có giới hạn quan sát |

Một sự cố `Application.Quit`, OS kill hoặc app bị force close có thể không phát `session_ended`. **Thiếu session_ended không đủ kết luận crash** vì có thể do offline, mất queue, bị kill hoặc collection tắt.

### Group lỗi theo fingerprint hợp lý

Để phân nhóm lỗi có ý nghĩa, một hệ chẩn đoán chuyên dụng có thể dùng:

- Error type và stack trace đã lọc/sanitized trong backend được kiểm soát.
- Symbolicated stack frames và build ID tương ứng.
- Source revision, platform, scene code và feature flag.
- Fingerprint từ **vị trí mã tương đối ổn định**, thay vì raw message chứa tên người dùng hoặc dữ liệu động.
- Tần suất trên **affected sessions/users**, không chỉ số log lines.

**Không hash raw stack trace rồi khẳng định đã ẩn danh tuyệt đối**: một fingerprint có thể vẫn có khả năng liên kết, và raw stack có thể chứa dữ liệu nhạy cảm nếu gửi thẳng. Chính sách privacy/sampling/retention vẫn phải áp dụng.

### Vì sao “100 lỗi” không đủ để xếp ưu tiên?

Một vòng lặp lỗi mỗi frame có thể sinh **10.000 log lines trên một máy**, còn một crash nghiêm trọng có thể sinh **một báo cáo trên hàng nghìn người chơi**. Thường cần so:

- Số phiên bị ảnh hưởng.
- Số người dùng bị ảnh hưởng (nếu có cơ sở thu/định danh hợp lệ).
- Tỷ lệ theo **số phiên tương ứng bản build/platform**.
- Mức độ nghiêm trọng, mất tiến trình, có workaround không.
- Xu hướng sau phiên bản, lần đầu xuất hiện, reproducibility.
- Tác động đến funnel hoặc tính năng quan trọng.

Không lấy “top exception by raw count” làm danh sách ưu tiên duy nhất.

## 12. Performance telemetry: đo vừa đủ, đúng đơn vị

Unity Profiler rất phù hợp cho điều tra sâu trong Editor/Development Build. Telemetry trên người chơi thật thường cần **số đo tổng hợp ở mức thấp**, không ghi mỗi frame.

### Chỉ số hữu ích

| Chỉ số | Đơn vị | Cách đo/diễn giải |
| --- | --- | --- |
| `frame_time_p50_ms` | ms | Median frame time trong cửa sổ |
| `frame_time_p95_ms` | ms | 95th percentile, xem tail latency |
| `frame_time_p99_ms` | ms | Cực trị thường gặp ở 1% frame chậm nhất |
| `scene_load_duration_ms` | ms | Từ mốc bắt đầu đến mốc sẵn sàng đã định nghĩa |
| `memory_peak_mb` | MiB hoặc MB, phải ghi rõ | Chỉ số và nguồn đo đúng platform |
| `network_rtt_p95_ms` | ms | Nếu game multiplayer và đo hợp pháp |
| `error_count_window` | số sự kiện | Trong một cửa sổ có interval và size xác định |
| `sample_count` | số quan sát | Đánh giá độ tin cậy thống kê |

**FPS trung bình không tương đương frame time p95.** Một game có FPS trung bình cao nhưng vài frame spike lớn vẫn giật khi load scene hoặc spawn VFX.

### Lấy mẫu thế nào?

- Thu dữ liệu frame time vào buffer nhỏ trong bộ nhớ; không gửi từng frame.
- Cuối cửa sổ, tính p50/p95 hoặc histogram bins rồi phát **một performance_sampled event**.
- Chỉ lấy mẫu **một tỷ lệ phiên hoặc một số khoảng thời gian** nếu ngân sách hạn chế, theo chính sách.
- Không gửi tọa độ/player action liên tục chỉ để nghiên cứu FPS.
- Gắn scene code, device performance tier và build ID cho phép so theo nhóm.
- Đánh dấu các khoảng loading/pause nếu cần; không trộn với gameplay frame time.

### Đo p95 đúng ý nghĩa

Nếu có 100 frame time đã được sắp từ nhỏ đến lớn, p95 theo một định nghĩa nearest-rank là giá trị tại hạng:

\[
r=\lceil0{,}95\times100\rceil=95
\]

Có nhiều phương pháp percentile khác; thống nhất một phương pháp trong pipeline. Với chỉ vài frame, p95 dao động rất mạnh và không đủ đại diện.

Nếu frame time p95 là **25 ms**, tương đương tốc độ tức thời `1000/25 = 40 FPS` tại mức thời gian đó, **không có nghĩa toàn game chạy đúng 40 FPS**. Tương tự, không lấy trung bình của các p95 cửa sổ nhỏ làm p95 toàn bộ dữ liệu nếu chưa có histogram/raw samples thích hợp.

## 13. Ngân sách telemetry: CPU, mạng và dung lượng

Telemetry có thể là một nguyên nhân gây lag nếu implementation thiếu kiểm soát.

### Bài toán traffic minh họa

Giả sử game có **20.000 phiên chơi/ngày**, mỗi phiên phát trung bình **40 events**, payload trung bình **300 byte/event**, chưa tính HTTP/TLS/packet headers và compression.

Tổng sự kiện:

\[
E=20\,000\times40=800\,000\text{ events/ngày}
\]

Payload:

\[
B=800\,000\times300
=240\,000\,000\text{ byte/ngày}
\]

Tức **240 MB/ngày** (decimal), khoảng:

\[
240\,000\,000/1\,048\,576\approx228{,}88\text{ MiB/ngày}
\]

Nếu batch **20 events/request**, lý thuyết có:

\[
R=800\,000/20=40\,000\text{ requests/ngày}
\]

**Điều kiện:** mọi phiên tạo đúng số trung bình; mọi batch đầy 20 item; dữ liệu gửi thành công và không retry. Trong thực tế, partial batch, timeout, duplicated retries, headers, compression, CDN/edge charges và dữ liệu lưu có thể thay đổi đáng kể chi phí.

### Nếu sampling 25% phiên?

Giả sử chọn **ngẫu nhiên và nhất quán ở cấp phiên**, và mỗi phiên trong sample vẫn ghi 40 events:

\[
E_{25\%}=800\,000\times0{,}25
=200\,000\text{ events/ngày}
\]

\[
B_{25\%}=200\,000\times300
=60\,000\,000\text{ byte/ngày}=60\text{ MB/ngày}
\]

Khoảng giảm payload theory là **75%**. Nhưng sampling có thể tạo **thiên lệch** nếu chọn theo platform, chỉ chọn phiên online, không bao gồm phiên crash hoặc người không consent. Khi tính metric trên mẫu, cần lưu cách chọn và so đúng population.

### Giới hạn cần triển khai

- **Per-session event quota** và queue count/byte quota.
- **Batch interval** và max events/bytes per batch.
- **Timeout, backoff, jitter, retries** có giới hạn.
- **Offline TTL**, không lưu vĩnh viễn raw event.
- **Network policy** nếu game muốn tránh gửi lúc mạng đắt/roaming theo lựa chọn người dùng.
- **Tránh main-thread blocking** vì serialize/truyền tải.
- **Metrics nội bộ** cho dropped events, send failures, queue age và backlog.
- **Server-side rate/size limits** vì client có thể gửi dữ liệu giả.

## 14. Đọc funnel tutorial và tỷ lệ rời bỏ

Giả sử sau khi đã kiểm tra schema và loại trùng, đội phân tích có dữ liệu các **phiên hợp lệ trong cùng cohort**, cùng bản build và cùng khoảng thời gian:

| Bước | Số phiên có event |
| --- | ---: |
| `tutorial_started` | 1.200 |
| `tutorial_step_1_completed` | 1.140 |
| `tutorial_step_2_completed` | 1.050 |
| `tutorial_step_3_completed` | 930 |
| `tutorial_completed` | 870 |

### Tỷ lệ hoàn tất toàn tutorial

\[
CompletionRate=
\frac{870}{1\,200}\times100\%
=72{,}5\%
\]

Tức **27,5% phiên bắt đầu không có event hoàn tất được quan sát** trong định nghĩa/cửa sổ này. **Không được kết luận ngay 27,5% người chơi đã bỏ game vì tutorial**: có thể có offline delivery loss, chưa đủ thời gian hoàn tất, chuyển thiết bị, không consent hoặc lỗi instrumentation.

### Conversion theo bước

Từ bước 2 hoàn tất (1.050) sang bước 3 hoàn tất (930):

\[
Conversion_{2\to3}=
930/1050\times100\%\approx88{,}57\%
\]

Tỷ lệ không chuyển tiếp được quan sát là:

\[
Drop_{2\to3}=1-930/1050
\approx11{,}43\%
\]

So với bước 1 → bước 2:

\[
1-1050/1140\approx7{,}89\%
\]

Bước 2 → 3 có **tỷ lệ không chuyển tiếp cao hơn** theo dữ liệu giả định, nên là nơi nên điều tra video playtests, difficulty, crash hoặc hướng dẫn không rõ.

### Chú ý mẫu số

Nếu một người chơi thử tutorial **3 lần**, số events có thể khác số **distinct sessions**. Khi xem funnel, quyết định một trong các đơn vị:

- **User-level**: một người được tính một lần theo cửa sổ, cần identity/cơ sở thu thập phù hợp.
- **Session-level**: mỗi session chỉ tính sự kiện theo quy tắc.
- **Attempt-level**: mỗi attempt với ID/generation khác nhau.

Không chia số attempts hoàn tất cho số unique users bắt đầu; kết quả có thể vượt 100% và vô nghĩa.

## 15. Tỷ lệ quay lại, crash-free sessions và bias

### Retention cần định nghĩa rõ

Ví dụ **D1 retention**: trong nhóm người dùng lần đầu hoạt động ở ngày D0, bao nhiêu người quay lại theo điều kiện hoạt động đã định nghĩa ở D1? Để tính chính xác cần cách nối người dùng qua ngày, time zone/cửa sổ và một **định danh được phép sử dụng**. Không thể dùng session ID mới mỗi lần chạy để xác định chắc chắn một người quay lại.

Nếu sản phẩm không muốn/không được thu identity dài hạn, có thể ưu tiên metric **session-level** hoặc aggregate khác và chấp nhận **không tính D1 user retention** bằng dữ liệu lab.

### Crash-free sessions

Giả sử hệ crash reporting quan sát **10.000 phiên có thể đánh giá**, trong đó **200 phiên được ghi nhận có ít nhất một crash**:

\[
CrashFreeSessions=
\frac{10\,000-200}{10\,000}\times100\%
=98\%
\]

Đây là một chỉ số theo **số phiên**, không phải `98% users không crash`. Nó cũng chỉ chính xác trong phạm vi **các phiên và crash mà hệ ghi nhận được**. Offline/crash trước initialization, người tắt telemetry hoặc OS kill có thể tạo missingness không ngẫu nhiên.

### Những thiên lệch cần cảnh giác

- **Survivorship bias:** phiên bị crash sớm có thể không gửi được `session_started` hoặc kết quả.
- **Consent bias:** nhóm đồng ý telemetry có thể không đại diện toàn bộ người chơi.
- **Device bias:** thiết bị yếu dễ crash nhưng ít hoàn tất upload.
- **Version selection:** một bản build chỉ được phát cho một nhóm khu vực/thiết bị.
- **Time-window bias:** người bắt đầu tutorial cuối kỳ chưa kịp hoàn thành.
- **Instrument changes:** đổi thời điểm phát event làm số liệu thay đổi dù gameplay không đổi.
- **Duplicate retries:** một event đã nhận nhưng ACK bị mất có thể được gửi lại.
- **Out-of-order arrival:** batch offline đến muộn làm funnel thiếu tạm thời.

Cần ghi **độ bao phủ dữ liệu, định nghĩa cohort và bất định** bên cạnh các biểu đồ tỷ lệ.

## 16. So sánh phiên bản và tránh kết luận nhân quả vội

Giả sử sau khi sửa bước 3 của tutorial, nhóm ghi được:

- **Build A:** 1.200 session started, 870 completed → **72,5%**.
- **Build B:** 1.000 session started, 810 completed → **81,0%**.

Chênh lệch tuyệt đối:

\[
81{,}0\%-72{,}5\%=8{,}5
\text{ điểm phần trăm}
\]

Tăng tương đối:

\[
(81{,}0-72{,}5)/72{,}5\times100\%
\approx11{,}72\%
\]

**Không được nói “bản sửa khiến conversion tăng 11,72%” như một khẳng định nhân quả chỉ từ hai con số.** Các bản build có thể khác nhau về platform, khu vực, marketing source, thời gian, người chơi mới/cũ hoặc lỗi instrumentation.

### Để phân tích chắc hơn

1. Kiểm tra **cùng schema và event-definition** giữa hai build.
2. So theo device tier, platform và nguồn người chơi với mức dữ liệu được phép.
3. Đảm bảo mỗi cohort có đủ thời gian hoàn tất tutorial.
4. Đối chiếu lỗi/scene load ở bước tương ứng.
5. Nếu chạy A/B test, thiết kế **randomization, assignment persistence, metric guardrails và tiêu chí dừng** trước thí nghiệm.
6. Ghi cả số quan sát, confidence intervals/uncertainty khi có phương pháp thống kê thích hợp.
7. Phân biệt thay đổi sau phát hành với bằng chứng thực nghiệm có nhóm đối chứng.

Telemetry tốt giúp **tìm nơi đặt câu hỏi**, sau đó kết hợp test người dùng, bug repro, profiler và thử nghiệm có kiểm soát để quyết định cách sửa.

## 17. Backend phải xem telemetry client là dữ liệu không đáng tin

Telemetry đến từ Unity Player chạy trên máy người chơi. Bất cứ ai có thể gửi hoặc giả lập HTTP requests nếu biết giao thức hoặc endpoint. **Không dùng client analytics như một nguồn authoritative** cho rank, achievements, thanh toán, phần thưởng hoặc chống gian lận.

### Ingestion checks

| Kiểm tra | Mục đích |
| --- | --- |
| HTTPS/TLS và endpoint allowlist | Bảo vệ đường truyền và định tuyến |
| Payload max bytes/event count | Không để client gửi body vô hạn |
| JSON schema + version allowlist | Không nhận trường/loại event không định nghĩa |
| Property type/range | Loại NaN, số âm, duration bất hợp lý, chuỗi quá dài |
| Event name allowlist | Tránh dynamic cardinality |
| Event ID dedupe + TTL | Chống đếm hai lần khi retry |
| Rate limit per relevant principal/connection | Hạn chế abuse, có chính sách NAT công bằng |
| Authentication policy khi cần | Liên hệ với session hợp lệ mà không nhúng server secret vào game |
| Received timestamp | Phân tích queue delay và clock skew |
| Rejected-event counters | Quan sát lỗi schema/abuse mà không log raw payload |
| Privacy scrubbing | Xóa/drop trường không được thu |
| Access control/retention | Chỉ người có quyền xem dữ liệu, xóa theo policy |

**Không nhúng private API signing key hoặc service credential vào Unity build.** Những bí mật đó có thể bị trích xuất khỏi binary/memory. Nếu cần xác thực client telemetry ingestion, thiết kế token ngắn hạn/scope hạn chế được server cấp và quota phía ingress, không coi token client là chứng cứ gameplay.

### Backend de-duplicate theo event ID

Một sender gửi batch gồm event `e1`, `e2`, `e3`. Backend đã lưu cả ba nhưng HTTP response bị mất. Client sẽ retry. Nếu backend chấp nhận lại như event mới, funnel/volume tăng gấp đôi.

Cần một chính sách **idempotent ingestion**: trong khoảng retention phù hợp, nhận cùng `event_id`/scope đã xử lý thì không tạo dòng sự kiện mới, và trả ACK theo giao thức. Event ID/namespace phải được quản lý nhất quán và giới hạn để tránh collisions/malicious IDs.

### Schema migration

Khi đổi `duration_seconds` sang `duration_ms`:

- Không tự đổi nghĩa cùng một trường mà không version/migration.
- Chấp nhận song song version cũ/mới trong cửa sổ có kiểm soát.
- Đổi query/dashboard theo field/units đúng.
- Chặn dữ liệu hỗn hợp hoặc normalize ở ingestion.
- Gắn test với build versions để tránh dashboard bị “cải thiện” giả.

## 18. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân cần xem | Hướng xử lý |
| --- | --- | --- |
| Dashboard không có event | Không consent, sai endpoint, offline, schema reject | Kiểm tra từng tầng từ Record đến ingress |
| Event xuất hiện hai lần | Retry sau mất ACK, hai collector, callback trùng | Event ID dedupe, chỉ một owner, lifecycle cleanup |
| Số `level_completed` vượt `level_started` | Trộn user/session/attempt hoặc event thiếu | Chuẩn hóa funnel unit/window |
| Funnel giảm sau hotfix | Event phát ở điểm khác, schema đổi | So event contract trước khi kết luận gameplay |
| `Debug.Log` làm FPS giảm | Logging mỗi NPC/frame hoặc raw stack khổng lồ | Event aggregate, bounded logs, QA-only output |
| Ứng dụng treo khi gửi telemetry | HTTP sync/blocking, serialize nặng trên main | Async sender, batch nhỏ, timeout |
| Bộ nhớ tăng khi offline | Queue không giới hạn, disk store vô hạn | Count/byte/TTL quota, drop policy |
| Crash không hiện trên dashboard | Process chết trước flush, thiếu native crash integration | Crash/OS tooling theo platform |
| “Tắt telemetry” mà vẫn gửi | SDK auto collection hoặc pending request | Kiểm tra init, consent gate, abort, backend policy |
| Log chứa access token | Lưu raw error/HTTP body | Redact, ngừng thu raw, rotate exposed credentials |
| Error count tăng 100× | Một loop báo lỗi mỗi frame | Deduplicate/sampling, so affected sessions |
| Thời gian tải âm hoặc cực lớn | Clock wall-time thay đổi, mốc không nhất quán | Dùng monotonic elapsed time cho duration |
| p95 FPS sai | Tính p95 trực tiếp trên FPS hoặc trung bình các p95 | Xác định chỉ số frame time và phép thống kê |
| Số phiên crash-free quá cao | Crash trước initialization không được ghi | So phạm vi crash reporting và telemetry coverage |
| Chỉ thiết bị cao cấp có số liệu | Network/consent/device sampling bias | Ghi coverage/tier, kiểm tra cohort |
| Retry flood backend sau outage | Interval cố định, không backoff | Exponential backoff/jitter, rate control |
| Request tới HTTP không mã hóa | Config endpoint sai | HTTPS allowlist, backend/transport validation |
| Dashboard lộ session/account IDs | Quyền truy cập rộng, retention quá dài | Mask/minimize, RBAC, xóa theo policy |
| Log callback gây deadlock | Gọi Unity API/Debug.Log trong threaded callback | Chỉ enqueue bounded plain data |
| Player build lỗi mà Editor ổn | Stripping, backend, network permissions, lifecycle | QA trên target, verify SDK compatibility |

**Thứ tự kiểm tra:** source instrumentation → consent → queue → sender → HTTPS transport → backend validation/ACK → storage → query/dashboard. Tránh sửa dashboard khi lỗi thực ra là event không được tạo.

## 19. Ma trận kiểm thử TEL-01 đến TEL-22

Tạo scene `TelemetryLab` với các nút mô phỏng Level Started, Completed, Failed; một tùy chọn consent; và một endpoint QA có thể trả lỗi/timeout/ACK. Dùng dữ liệu giả, không nhập thông tin thật của người dùng.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **TEL-01** | Consent chưa được cấp | Không thu/gửi event tùy chọn |
| **TEL-02** | Người chơi chọn đồng ý hợp lệ | Bắt đầu thu theo policy, session ID tạm |
| **TEL-03** | LevelStarted phát một lần khi level sẵn sàng | Một event có name/level/schema đúng |
| **TEL-04** | LevelCompleted với elapsed ms hợp lệ | Đơn vị không nhầm seconds |
| **TEL-05** | LevelFailed có enum lý do | Không gửi raw free-text |
| **TEL-06** | Input level/duration ngoài phạm vi | Bị bỏ/ghi chẩn đoán QA phù hợp |
| **TEL-07** | Tạo 300 events khi queue cap 256 | Queue không vượt cap, dropped count tăng |
| **TEL-08** | Callback lỗi đến từ worker | Không gọi Unity Object API trong callback |
| **TEL-09** | Spamming 100 error logs | Bounded error buffer, không deadlock |
| **TEL-10** | Server trả HTTP 2xx | Chỉ ACK đúng batch được chấp nhận |
| **TEL-11** | Server trả HTTP 500 | Không ACK, retry theo sender policy |
| **TEL-12** | Server đã lưu nhưng response bị mất | Backend dedupe event ID khi retry |
| **TEL-13** | Mất mạng trong lúc chơi | Gameplay không block, backlog có giới hạn |
| **TEL-14** | Tắt consent khi request đang gửi | Abort nếu còn kịp, clear chưa gửi, không gửi tiếp |
| **TEL-15** | Scene load/unload nhiều lần | Một collector; không duplicate callback |
| **TEL-16** | App pause/resume/kill | Không crash vì telemetry; ghi rõ event loss có thể xảy ra |
| **TEL-17** | Build cũ/new cùng schema, rồi đổi schema | Ingestion và query xử lý version đúng |
| **TEL-18** | Event chứa chuỗi không được phép/PII | Schema rejects/field redaction |
| **TEL-19** | Tính funnel trên distinct sessions | Mẫu số và time window nhất quán |
| **TEL-20** | Frame time p95 từ cửa sổ kiểm thử | Đúng percentile method, sample count |
| **TEL-21** | Gửi batch ở mobile mạng chậm | CPU/network overhead, pin/memory phù hợp |
| **TEL-22** | Crash/ANR/native fault trên target QA | Không nhầm Unity log event với native crash report |

**Không đánh dấu PASS** cho TEL-12/14/16/21/22 khi chưa có backend, mạng hoặc thiết bị thật. Unity Editor logging không thay thế crash reporting trên Android/iOS/desktop target.

### Hồ sơ bằng chứng

- Build ID, Unity/SDK version, platform và thiết bị.
- Event schema/version và các consent states được test.
- Queue size, dropped count, retry count, status codes đã được xử lý.
- Request ID hoặc test correlation ID **không bí mật**.
- Backend accepted/rejected/duplicate counts; query sample sizes.
- CPU/frame time, memory và network bytes của telemetry khi bật/tắt.
- PASS/FAIL/BLOCKED/NOT RUN dựa trên test thực, không suy từ code.

## 20. Bài tập tổng hợp và đáp án tự đối chiếu

### Bối cảnh

Game Unity trong **GAME_UNITY** có hai thay đổi ở một bản cập nhật:

- Nhóm gameplay sửa tutorial bước 3 vì nghi người chơi bỏ nhiều tại đây.
- Nhóm kỹ thuật thêm telemetry lỗi/tải scene, chỉ thu theo consent và gửi batch.

Thông số bài tập:

1. Trong build A, **1.200 phiên** phát `tutorial_started`, **1.050** hoàn tất bước 2, **930** hoàn tất bước 3, **870** hoàn tất tutorial.
2. Trong build B, **1.000 phiên** bắt đầu tutorial, **810** hoàn tất.
3. Hệ nhận **20.000 phiên/ngày**, mỗi phiên **40 events**, payload trung bình **300 byte/event**.
4. Batch capacity là **20 events/request**, giả định đầy batch và không retry khi tính lưu lượng cơ sở.
5. Một thiết kế chỉ sampling **25% các phiên** theo cách nhất quán.
6. Một hệ crash reporting ghi nhận **10.000 phiên đủ điều kiện quan sát**, với **200 phiên có crash được ghi nhận**.
7. Collector trong lab có buffer tối đa **256 event** và không ghi ra đĩa.
8. Performance sample gồm **100 frame times** và dùng percentile nearest-rank; viewport không nhất thiết chạy tại FPS cố định.

### Yêu cầu thực hành

1. Viết định nghĩa chính xác `tutorial_started` và `tutorial_completed`: ai phát, khi nào, đơn vị đếm là session hay attempt?
2. Tính completion rate cho build A và B; nêu chênh lệch bằng **điểm phần trăm** và mức tăng tương đối.
3. Tính tỷ lệ không chuyển tiếp từ bước 2 sang bước 3 ở build A.
4. Giải thích vì sao hai con số A/B **không tự chứng minh** thay đổi tutorial làm tăng completion.
5. Tính tổng events/ngày và payload MB/ngày ở mức 100% và 25% sampling.
6. Tính số requests/ngày theo giả định batch luôn đầy 20 events.
7. Tính tỷ lệ crash-free sessions; nêu ít nhất hai nguồn missingness.
8. Với 100 frame times, nearest-rank p95 lấy giá trị ở vị trí nào?
9. Tạo `GameTelemetryCollector` trong scene lab, gọi LevelStarted/Completed và kiểm tra JSON batch chỉ chứa những trường có hợp đồng.
10. Dùng `TelemetryBatchSender` với HTTPS QA endpoint; xác minh không ACK khi HTTP 500 và có ACK khi 2xx.
11. Thử enqueue hơn 256 events; giải thích lựa chọn **drop new** có tác dụng gì cho batch đang chờ ACK.
12. Mô phỏng ngắt mạng; thiết kế thêm backoff/jitter và TTL nếu đưa sản phẩm vào production.
13. Dùng `Application.logMessageReceivedThreaded` theo mẫu; vì sao không được gọi `Debug.Log` hoặc `GetComponent` ngay trong callback?
14. Tắt analytics theo UI khi request đang chạy; mô tả những gì phải làm ở client và những gì phụ thuộc backend.
15. Phân biệt exception log, managed crash, native crash và OS kill; chọn công cụ đo thích hợp theo target.
16. Thực hiện TEL-01–TEL-22, ghi **BLOCKED/NOT RUN** cho trường hợp thiếu môi trường.

### Đáp án tự đối chiếu

**A. Completion rate build A và B**

\[
A=\frac{870}{1200}\times100\%=72{,}5\%
\]

\[
B=\frac{810}{1000}\times100\%=81{,}0\%
\]

Chênh lệch **8,5 điểm phần trăm**; mức tăng tương đối:

\[
\frac{81-72{,}5}{72{,}5}\times100\%
\approx11{,}72\%
\]

Không gọi đó là hiệu ứng nhân quả đã được chứng minh nếu thiếu thiết kế nghiên cứu.

**B. Không chuyển tiếp từ bước 2 sang bước 3**

\[
1-\frac{930}{1050}
\approx0{,}1143=11{,}43\%
\]

Chỉ áp dụng với **cùng cohort và đơn vị đếm** như giả định.

**C. Dung lượng payload cơ sở mỗi ngày**

\[
20\,000\times40=800\,000\text{ events}
\]

\[
800\,000\times300
=240\,000\,000\text{ byte}=240\text{ MB}
\]

Ở sampling 25% phiên và các giả định tương đương:

\[
240\times0{,}25=60\text{ MB/ngày}
\]

Đây không phải hóa đơn lưu trữ/mạng thực vì chưa tính headers, retries, compression và index/processing costs.

**D. Số requests lý thuyết**

\[
800\,000/20=40\,000\text{ requests/ngày}
\]

Với 25% sampled sessions:

\[
200\,000/20=10\,000\text{ requests/ngày}
\]

Trong thực tế, partial batches và retry làm khác kết quả.

**E. Crash-free sessions**

\[
\frac{10\,000-200}{10\,000}\times100\%=98\%
\]

Không bảo đảm 98% **người dùng** không crash; offline, app bị kill trước khi report, thiếu consent hoặc native crash không quan sát được có thể làm lệch kết quả.

**F. Vị trí p95 với 100 mẫu nearest-rank**

\[
\lceil0{,}95\times100\rceil=95
\]

Chọn frame time **đứng thứ 95 trong danh sách đã sắp tăng dần**; ghi rõ phương pháp percentile.

**G. Vì sao không ACK ngay khi gửi?**

Vì request có thể fail hoặc response mất. Chỉ ACK sau khi backend xác nhận chấp nhận batch theo hợp đồng, và backend phải de-duplicate event ID khi client retry. Mẫu lab giữ phần đầu queue ổn định bằng cách **bỏ event mới khi đầy**, tránh một batch đang bay bị thay thế phần đầu.

**H. Consent off khi đang gửi**

Client ngừng tạo event tùy chọn, xóa buffer chưa gửi, abort request nếu còn khả năng và không schedule request mới. **Dữ liệu đã tới server không tự biến mất**: backend cần privacy/retention/deletion policy phù hợp.

**I. Vì sao không dùng telemetry client để cấp phần thưởng?**

Vì bất kỳ request nào từ Player build đều có thể bị sửa/giả. Phần thưởng và kết quả trận phải từ nguồn server-authoritative hoặc backend có quy tắc xác thực, không từ event `level_completed` client tự khai báo.

## 21. Ghi nhớ

- **Telemetry là dữ liệu quan sát có cấu trúc**, không phải dump log vô hạn. Bắt đầu từ câu hỏi và quyết định sản phẩm.
- **Event cần hợp đồng:** tên, schema version, thời điểm phát, mẫu số, ID, đơn vị và thuộc tính được phép.
- **Đếm theo đúng cấp:** users, sessions, attempts và events không thể tự thay thế nhau.
- **Consent/privacy là một phần kiến trúc:** không thu trước khi được phép, không giữ PII/token không cần và phải có quyền từ chối.
- **Unity main thread không được chờ mạng**; collector nên nhẹ, bounded và gửi theo batch với timeout/backoff.
- **Callback log đa luồng chỉ xử lý dữ liệu thuần tối thiểu**, tránh gọi Unity API hoặc log lặp trong callback.
- **HTTP 2xx/ACK và idempotency** quyết định khi nào có thể xóa event khỏi queue; offline data có thể mất hoặc đến trễ.
- **Crash reporting khác log capture:** native crash, ANR và OS kill cần công cụ/platform riêng, không thể bảo đảm quan sát đầy đủ.
- **Funnel và crash rates cần mẫu số/độ bao phủ**, không lấy dữ liệu thiếu/trùng để kết luận nguyên nhân.
- **Đo cả overhead của telemetry**, nhất là trên mobile và thiết bị đích RAM thấp.
- **Client telemetry không đáng tin cho nghiệp vụ:** server phải validate, giới hạn và không dùng event làm căn cứ thưởng/xếp hạng.
- **Nghiệm thu trên Player build**, kết hợp Network/CPU/Memory Profiler, backend metrics và kiểm thử mất mạng.

Câu hỏi quan trọng nhất trước khi thêm một telemetry event vào **GAME_UNITY** là: **“Sự kiện này giúp chúng ta đưa ra quyết định gì, có được phép thu không, định nghĩa đủ rõ để so sánh hay chưa và khi quá trình ghi/gửi lỗi thì gameplay có tiếp tục bình thường không?”** Một hệ telemetry chỉ có giá trị khi vừa **đáng tin về ý nghĩa**, vừa **giới hạn chi phí và dữ liệu**, đồng thời hỗ trợ phân tích trải nghiệm/lỗi mà không làm giảm độ ổn định của trò chơi trên thiết bị đích.
