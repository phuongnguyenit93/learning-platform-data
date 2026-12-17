# Chọn phiên bản tương thích của gói ML-Agents trong Unity và bộ huấn luyện Python

> **Chương:** Huấn luyện với ML-Agents  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject, prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Unity ML-Agents package** trong Editor/runtime với **Python trainers** chạy bên ngoài Unity, biết vai trò của `mlagents`, `mlagents-envs`, PyTorch và các phụ thuộc.
2. Chọn **một bộ phiên bản đã được phát hành và kiểm chứng cùng nhau** dựa trên release/tag, yêu cầu Unity Editor, Python và hệ điều hành; không tự suy rằng các số phiên bản phải giống nhau.
3. Cố định phiên bản trong Unity Package Manager, môi trường Python và hồ sơ chạy thử để đồng đội có thể tái hiện.
4. Tạo một Agent tối giản với **vector observations**, **continuous actions**, reward/episode, ghép tên `Behavior Parameters` với cấu hình huấn luyện PPO.
5. Phân biệt kiểm tra **cài đặt thành công**, **handshake trainer–Unity thành công**, **training chạy thật** và **model inference hoạt động**.
6. Chẩn đoán lỗi thường gặp về Python packages/protobuf, communicator, observation/action shape, package API, GPU/CPU, scene và file cấu hình.
7. Lập ma trận thử nghiệm và quyết định nâng phiên bản có thể rollback, không làm hỏng project hoặc làm mất checkpoint.

## 1. Vì sao lựa chọn phiên bản là bước đầu tiên của ML-Agents?

Trong Unity, bạn có thể tạo một NPC học tránh vật cản, tới vị trí mục tiêu hoặc lựa chọn hành vi dựa trên cảm biến thay vì viết tất cả luật bằng FSM. **Unity ML-Agents** là một hệ thống kết nối môi trường mô phỏng Unity với một bộ huấn luyện machine learning thường chạy bằng Python.

Vấn đề: **một project Unity mở được không có nghĩa trainer Python sẽ nói chuyện được với nó**. Unity package có API `Agent`, `BehaviorParameters` và lớp giao tiếp environment/trainer. Python packages có phiên bản protocol, môi trường học, cấu hình trainer, dependency ML và giới hạn Python interpreter. Cập nhật chỉ một phía có thể làm mất khả năng kết nối hoặc lỗi import trước khi huấn luyện.

```mermaid
flowchart LR
    U[Unity Editor / Unity Player] --> A[ML-Agents Unity package]
    A <-->|Communicator: observations, actions, rewards| E[Python mlagents-envs]
    E <--> T[Python mlagents trainers]
    T --> P[PyTorch + phụ thuộc tương thích]
    T --> R[Checkpoints + model export]
    R --> I[Unity inference trên thiết bị]
```

Điều kiện **tương thích** là nhiều lớp cùng đạt, không chỉ một cặp số:

| Lớp | Ví dụ thành phần | Nếu sai thường gặp gì? |
| --- | --- | --- |
| **Unity Editor** | Editor version, scripting backend/API compatibility, target platform | Package không import/compile, khác API hoặc lỗi trong player build. |
| **Unity ML-Agents package** | `com.unity.ml-agents`, `com.unity.ml-agents.extensions` nếu dùng | Không có class/attribute, thay đổi sensor, behavior hoặc communicator. |
| **Giao tiếp giữa Unity và Python** | Protocol/communicator của bản release | Python chờ mãi, không kết nối được hoặc báo incompatible versions. |
| **Python trainer** | `mlagents` | CLI `mlagents-learn` thiếu, config bị từ chối, trainer import lỗi. |
| **Python environment API** | `mlagents-envs` | Sai giao thức, xung đột dependency hoặc import module. |
| **Machine learning runtime** | Python interpreter, PyTorch, NumPy, protobuf, grpc… | `pip` không resolve, lỗi ABI/import, thiếu wheel cho OS/Python đang dùng. |
| **Model inference** | Exported `.onnx`, Unity inference backend đi cùng package/engine | Model không load, action shape sai hoặc kết quả hành vi khác mong đợi. |

**Một quy tắc quan trọng:** không mặc định `com.unity.ml-agents` và `mlagents` có **cùng số semantic version**. Số gói Unity và số gói Python có thể sử dụng **nhịp phát hành khác nhau**. Nên chọn **theo release family/tag và bảng tương thích của chính bản phát hành**, sau đó xác minh bản thực được cài.

### Ba kiểu “chạy được” cần phân biệt

- **Editor compile PASS:** project không báo compile errors; chưa chứng minh Python kết nối được.
- **Communicator handshake PASS:** trainer nhận environment/behavior specs từ Unity; chưa chứng minh reward hợp lý hoặc training tiến bộ.
- **Inference PASS:** game chạy model đã export và hành động đúng trên player; chưa chứng minh model tốt trên mọi seed, scene, thiết bị hoặc điều kiện phân phối.

## 2. Nguồn quyết định: bắt đầu từ một release tag đã kiểm chứng

Trong một lần thiết lập, hãy chọn **một bản ML-Agents cụ thể** có tài liệu/phần release notes phù hợp, **không lấy ngẫu nhiên Unity package mới nhất rồi ghép với Python wheel mới nhất**.

### Bước chọn bộ phiên bản

1. **Chốt Unity Editor** mà project thực sự dùng và OS chạy trainer; ghi phiên bản đầy đủ, không chỉ “Unity 6” hoặc “LTS”. Nếu định train trên Linux headless và dựng môi trường trên Windows/macOS, ghi rõ hai nền tảng.
2. Xem **ML-Agents releases/tags** và phần yêu cầu/tương thích của release đó: phiên bản tối thiểu của Unity, package Unity, Python trainer package, Python interpreter, dependency và thay đổi giao thức.
3. Xác định package nào **thực sự cần**: runtime ML-Agents (`com.unity.ml-agents`) và chỉ thêm **Extensions** khi cần sensors/actuators/training examples do bản đó cung cấp. Không thêm package phụ vì “thường ai cũng cài”.
4. Chọn cặp `mlagents`/`mlagents-envs` được bản release công bố và version Python có wheels/phụ thuộc phù hợp. Nếu trainer release giới hạn protobuf/PyTorch/NumPy, **để resolver tuân giới hạn**, tránh ép phiên bản trái yêu cầu.
5. Ghi **bằng chứng nguồn:** release tag, link tài liệu đã tham khảo, ngày kiểm tra, Unity/package/Python versions, platform và người phê duyệt.
6. Tạo một **project mẫu ít phụ thuộc**, thực hiện handshake/training smoke test trước khi đưa thay đổi vào game lớn.

> Bài này **không gán một bộ số phiên bản “mới nhất” cố định** vì Unity, package ML-Agents, Python và PyTorch thay đổi độc lập. Các chữ `UNITY_VERSION`, `PACKAGE_VERSION`, `TRAINER_VERSION` ở dưới là chỗ **điền từ release được kiểm chứng**, không phải phiên bản mặc định.

### Mẫu bảng tương thích của chính dự án

| Trường phải chốt | Bộ đang dùng (baseline) | Bộ nâng thử (candidate) | Cần kiểm tra |
| --- | --- | --- | --- |
| Unity Editor | Ghi version đầy đủ | Ghi version đầy đủ | Yêu cầu tối thiểu/max được hỗ trợ, API và platform. |
| Unity ML-Agents | `com.unity.ml-agents` + số thật | Số theo release candidate | Agent/BehaviorParameters/communicator. |
| Extensions (nếu dùng) | Package version hoặc `NONE` | Version theo tag hoặc `NONE` | Cảm biến, prefab và dependencies. |
| Python interpreter | Major.minor.patch | Major.minor.patch | Compatibility và wheel của gói ML. |
| `mlagents` | Pin version thật | Pin theo release | CLI, YAML trainer settings. |
| `mlagents-envs` | Pin version thật | Pin theo release | Handshake/protocol. |
| `torch`, `numpy`, `protobuf` | Versions từ lock file | Versions đã resolver | Không gây incompatibility/import error. |
| OS/training device | OS, CPU/GPU driver | OS, CPU/GPU driver | Có wheel và backend chạy được. |
| Model inference backend | Backend/runtime của player | Backend/runtime candidate | ONNX import, action shape trên device. |

Không cộng dòng “candidate” với dòng “baseline” để tạo một bộ hỗn hợp. Mỗi cột phải đại diện **một môi trường có thể chạy riêng**.

### Các bằng chứng có thể chấp nhận

| Tín hiệu | Tin được điều gì? | **Chưa** đủ kết luận điều gì? |
| --- | --- | --- |
| Release notes nói Unity package X đi cùng trainer Y | Có một cặp được công bố cho release. | Project với mọi plugin/OS riêng sẽ hoạt động. |
| Unity Package Manager cho thấy X đã import | Package có mặt trong project. | Python interpreter và communicator tương thích. |
| `python -m pip check` báo không có conflict | Dependency metadata của venv tương đối nhất quán. | ML-Agents handshake và CUDA runtime đã hoạt động. |
| `mlagents-learn --help` chạy | Entry point của trainer có thể khởi động. | Unity Agent và trainer đã kết nối. |
| Một training run xuất model | Trainer tiến đến bước export. | Model chạy đúng trong player và các seed mới. |

## 3. Khóa Unity packages trước khi huấn luyện

Trong **Window > Package Manager**, xem phiên bản `ML Agents`/`com.unity.ml-agents` được cài. Tùy release, có thể cài từ **Unity registry**, **Git URL có tag/revision** hoặc **source package** theo hướng dẫn chính thức của bản đó. Những phương pháp này khác nhau về cách Unity resolve dependencies.

### Cách quản lý đúng

1. Làm việc trên một branch riêng; giữ bản sao project và checkpoint đang chạy tốt.
2. Ghi Unity Editor version, ML-Agents package version cùng **source** (registry/git/local), package version của `com.unity.ml-agents.extensions` nếu có.
3. Khi dùng Git tag/commit, chỉ vào **revision bất biến**. Đừng dựa vào `main`/`develop` đang thay đổi cho một thí nghiệm cần tái hiện.
4. Xem **Package Manager resolve/log** và compile errors trước khi mở Python. Nếu `Agent`, `ActionBuffers`, `VectorSensor` báo thiếu namespace, kiểm tra *package version + assembly definitions* và breaking changes trước khi sửa code ngẫu nhiên.
5. Ghi manifest/lock của Unity trong source control theo quy trình dự án; không đổi phiên bản package giữa hai lần đo mà vẫn dùng cùng nhãn training run.

### Minh họa manifest (chỉ là mảnh nội dung, không phải manifest có thể chạy ngay)

```json
{
  "dependencies": {
    "com.unity.ml-agents": "PACKAGE_VERSION_FROM_VERIFIED_RELEASE"
  }
}
```

**Không dán nguyên ví dụ này lên `Packages/manifest.json`**: file thật có nhiều dependencies khác và phiên bản phải là giá trị hợp lệ từ package registry/source đã chọn. Một số tag ML-Agents yêu cầu URL Git package path khác nhau. Trong bài học chỉ so bản ghi phiên bản, **không sửa package file của project hiện có**.

### Với `com.unity.ml-agents.extensions`

Extensions cung cấp chức năng phụ tùy release; có bản API/namespace và dependency riêng. Khi dự án **không dùng** extensions, đừng coi thiếu package đó là lỗi. Khi có dùng, kiểm tra version extensions **cùng release family**, khả năng compile và cách dùng cảm biến/actuator trong scene; không ghép Extensions từ nhánh khác chỉ vì tên gần giống.

## 4. Môi trường huấn luyện Python phải tách khỏi Python toàn máy

ML-Agents dùng Python để điều phối mô phỏng và tối ưu chính sách. **Không nên cài `mlagents` vào Python system/global của một máy vốn phục vụ dự án khác**. Các trainer release có thể yêu cầu các phiên bản không giống nhau của `protobuf`, `numpy` hoặc `torch`; môi trường tách biệt giúp truy dấu xung đột và phục hồi được.

### Ba kiểu phiên bản Python thường gây nhầm lẫn

- **Interpreter:** ví dụ Python major/minor và kiến trúc hệ điều hành, quyết định wheel nào có thể cài. Python mới nhất **không mặc định** được trainer release cũ hỗ trợ.
- **Package `mlagents`:** CLI và training algorithms; có metadata giới hạn dependency.
- **Package `mlagents-envs`:** API giao tiếp Unity environment, thường là phần quan trọng trong giao thức; không tự cài bản mới nhất khác release.

Khi chọn interpreter, xem **danh sách hỗ trợ của release** và khả năng cài PyTorch wheel trên OS/CPU/GPU. Lỗi `No matching distribution found` có thể do **Python/architecture** chứ không phải thiếu Internet. Nếu có GPU/CUDA, compatibility còn phụ thuộc driver, runtime, package PyTorch và cách trainer chọn device; không phải cứ Unity dùng GPU rendering thì Python chắc chắn train trên GPU.

### Quy trình tạo venv (PowerShell trên máy huấn luyện Windows)

Các lệnh dưới đây là **khuôn thao tác**, chưa được chạy. Trước tiên chọn đúng interpreter theo release, sau đó kiểm tra version. Tên `.venv` chỉ là ví dụ; không lưu virtual environment lớn vào Git.

```powershell
# Chạy trong thư mục thí nghiệm riêng.
# python ở đây phải trỏ tới interpreter đã xác minh tương thích.
python --version
python -m venv .venv

# Dùng python.exe bên trong venv để không phụ thuộc Activate.ps1.
.\.venv\Scripts\python.exe -m pip --version

# Thay mỗi <...> bằng cặp version thực từ cùng release đã chọn.
# Đây là template; KHÔNG copy chạy khi còn placeholder.
.\.venv\Scripts\python.exe -m pip install `
  "mlagents==<TRAINER_VERSION>" `
  "mlagents-envs==<ENVS_VERSION>"

# Kiểm tra metadata dependency và các gói đã giải quyết.
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip show mlagents mlagents-envs torch numpy protobuf
.\.venv\Scripts\mlagents-learn.exe --help
```

Nếu package/trainer release chỉ hỗ trợ cài từ **source checkout theo tag**, theo đúng hướng dẫn cài đặt của tag đó thay vì tự ép một wheel không có trên index. Dùng cùng tag/commit cho các module cùng repository; xem đúng lệnh build/install có được công bố. Lưu kết quả của `pip check`, `pip show` và `mlagents-learn --help` vào hồ sơ thí nghiệm (không đưa credentials trong log).

### Khi `pip install` thất bại

| Thông báo hoặc dấu hiệu | Khả năng cần kiểm tra | Không nên làm |
| --- | --- | --- |
| Không có distribution/wheel tương ứng | Interpreter version/OS/CPU architecture chưa được package hỗ trợ. | Vội sửa dependency thủ công trong `site-packages`. |
| Resolver không giải được yêu cầu `protobuf`, `numpy` hoặc PyTorch | Hai gói bị ghép khác release hoặc pin phụ thuộc xung đột. | Chạy `--no-deps` để “cài cho xong” rồi coi là tương thích. |
| Import được nhưng `mlagents-learn` không có trên PATH | Dùng nhầm Python khác venv hoặc script entry point không ở thư mục được gọi. | Đổi ngẫu nhiên Unity package trước khi xác định executable Python. |
| Lỗi thư viện GPU/CUDA khi khởi động | Phiên bản torch/runtime/driver và device configuration không khớp. | Khẳng định Unity Editor bị lỗi mạng. |
| Sau khi `pip install --upgrade` project cũ không chạy | Một dependency bị nâng không theo lock của experiment trước. | Đè lên environment đang dùng để train checkpoint quan trọng. |
| Log trainer báo protocol/communicator mismatch | Package Unity và Python không thuộc cặp tương thích. | Chỉ tăng `timeScale` hoặc mở thêm port để che mismatch. |

### Khóa môi trường để người khác tái hiện

Sau khi cài **và smoke test thành công**, lưu versions chính xác của dependencies do resolver chọn. Ví dụ một nhóm có thể lưu output của `python -m pip freeze` làm **snapshot**, kèm interpreter, OS, platform, trainer release tag và hash/tag packages; cần kiểm tra lại package source trong snapshot.

```text
trainRunId=reach-r01
unityEditor=<full-editor-version>
unityMlAgents=<package-id-and-version>
unityExtensions=NONE
trainerReleaseTag=<verified-tag>
python=<interpreter-and-architecture>
mlagents=<resolved-version>
mlagents-envs=<resolved-version>
torch=<resolved-version>
numpy=<resolved-version>
protobuf=<resolved-version>
os=<os-version>
packageLock=<artifact-identifier>
```

Không đặt chuỗi `pip freeze` làm **thay thế** tài liệu release: nó biết packages Python nhưng không ghi Unity package, scene observations/action specs hoặc tính đúng của communicator. Giữ **môi trường baseline** và tạo **venv mới** cho candidate, so sánh hai run riêng.

## 5. Chạy smoke test trước khi tối ưu hyperparameters

Một dự án có thể có nhiều Agent trong cùng scene; để cô lập vấn đề phiên bản, hãy bắt đầu bằng **một Agent đơn giản, một behavior và observation/action space cố định**. Test đầu tiên chỉ cần chứng minh:

1. Unity Editor chạy scene không compile error, Agent tạo observation hợp lệ.
2. Python CLI khởi động với configuration đúng schema của version đã cài.
3. Python và Unity **kết nối**; trainer thấy đúng **behavior name**, observation và action specs.
4. `OnActionReceived` nhận actions với đúng chiều; log cho thấy số episodes/steps tăng, có reward.
5. Trainer ghi checkpoint theo cấu hình; nếu export model, kiểm tra model trong Unity inference riêng.

### Hai cách điều khiển Unity environment

| Cách | Trình tự | Điểm cần nhớ |
| --- | --- | --- |
| **Huấn luyện trong Editor** | Chạy `mlagents-learn` ở terminal trước; đợi trạng thái lắng nghe; **nhấn Play** trong Unity. | Editor cần mở, tốc độ phụ thuộc editor/render; tốt để nhìn hành vi và debug. |
| **Huấn luyện với player build** | Build environment chạy được, sau đó `mlagents-learn` với đường dẫn `--env` phù hợp release. | Kiểm tra standalone player build/OS, chạy không render nếu gói/scene/config cho phép; không chỉ build game production rồi giả định chế độ train đã bật. |

Lúc đầu nên dùng **một environment** để phân loại lỗi. Sau khi chạy ổn mới tăng số environment song song và tốc độ simulation. Không thay Python, Unity package, trainer YAML và physics settings cùng lúc khi đang tìm nguyên nhân handshake thất bại.

### Dòng đời một lần train

```mermaid
flowchart TD
    P[Chọn release + pin Python/Unity versions] --> U[Editor compile + Agent scene]
    U --> C[Trainer YAML đúng schema]
    C --> L[mlagents-learn khởi động]
    L --> H{Unity ↔ Python handshake?}
    H -->|Không| D[So protocol/package/log/process]
    H -->|Có| O[Kiểm tra behavior, observation, action]
    O --> T[Run episodes, reward, checkpoint]
    T --> V[Validation trên seed/scene độc lập]
    V --> I[Import ONNX / inference player]
```

**Một hành vi học tốt trong Editor chưa bảo đảm đáp ứng latency/frame budget của game**. Sau khi huấn luyện, model inference còn phụ thuộc CPU/GPU backend của player, platform, số agents chạy đồng thời và quan sát/sensor tại runtime.

## 6. Tạo một Unity Agent tối giản để kiểm tra cặp phiên bản

Ta dựng một môi trường trên mặt phẳng **XZ**: agent ở giữa, mục tiêu ở vị trí ngẫu nhiên; mỗi bước agent chọn vector di chuyển hai chiều. Không dùng Rigidbody/va chạm trong bản đầu để tách lỗi giao tiếp ML-Agents khỏi bài toán mô phỏng vật lý.

### Scene và components

1. Tạo một scene `ReachTargetTraining`, gốc `TrainingArea` có scale `(1,1,1)`; bên dưới là hai GameObject `Learner` và `Target`. Dùng hai prefab/cube hoặc sprite làm dấu vị trí, không cần asset remote.
2. Gắn script `ReachTargetAgent` (ở dưới) và **Behavior Parameters** vào `Learner`. Trong Behavior Parameters, đặt **Behavior Name = `ReachTarget`**.
3. Chọn **Vector Observation, Space Size = 2, Stacked Vectors = 1** (không gắn sensor khác trong demo), **Continuous Actions = 2**, **Discrete Branches = 0**. Nếu package có cách hiển thị khác, giữ đúng **tổng observation count và action specification** theo API thực.
4. Thêm **Decision Requester** để tự yêu cầu quyết định mỗi bước; đặt **Decision Period = 1** trong bản thử đầu. Đặt `Max Step` của Agent thành **200** để episode có giới hạn và không mắc kẹt vô hạn.
5. Gán tham chiếu `Target` vào trường `target` của Agent. Tạm dùng `Behavior Type = Heuristic Only` để xem hành vi mẫu, rồi đổi sang **Default** khi kết nối Python trainer. Không gắn model ONNX vào lúc bắt đầu train nếu bạn chưa có model phù hợp.

### Ví dụ C# `ReachTargetAgent.cs`

Code sử dụng namespace `Unity.MLAgents`, `Unity.MLAgents.Actuators` và `Unity.MLAgents.Sensors` thuộc **họ API hiện đại**; cần kiểm tra thay đổi signature của release thực được chọn. Nếu biên dịch lỗi vì package dùng API khác, **không sửa bằng cách ghép một file DLL từ release khác**.

```csharp
using UnityEngine;
using Unity.MLAgents;
using Unity.MLAgents.Actuators;
using Unity.MLAgents.Sensors;

public sealed class ReachTargetAgent : Agent
{
    [SerializeField] private Transform target;
    [SerializeField, Min(2f)] private float arenaHalfSize = 5f;
    [SerializeField, Min(0.1f)] private float moveSpeed = 3f;
    [SerializeField, Range(0.1f, 1f)]
    private float successRadius = 0.45f;

    private void Awake()
    {
        if (target == null)
            Debug.LogError("ReachTargetAgent: thiếu Target.");
    }

    public override void OnEpisodeBegin()
    {
        if (target == null)
            return;

        transform.localPosition = Vector3.zero;

        // Target và Learner phải chung hệ tọa độ parent.
        // Sinh bán kính tối thiểu > successRadius,
        // tránh vòng lặp random kéo dài không giới hạn.
        float angle = Random.Range(0f, Mathf.PI * 2f);
        float radius = Random.Range(
            arenaHalfSize * 0.3f, arenaHalfSize * 0.8f);
        Vector2 spawn = new Vector2(
            Mathf.Cos(angle), Mathf.Sin(angle)) * radius;

        target.localPosition =
            new Vector3(spawn.x, 0f, spawn.y);
    }

    public override void CollectObservations(
        VectorSensor sensor)
    {
        Vector3 relative =
            target.localPosition - transform.localPosition;

        // Đúng 2 float: hướng lệch X và Z được chuẩn hóa.
        sensor.AddObservation(relative.x / arenaHalfSize);
        sensor.AddObservation(relative.z / arenaHalfSize);
    }

    public override void OnActionReceived(
        ActionBuffers actions)
    {
        ActionSegment<float> a = actions.ContinuousActions;

        Vector2 input = new Vector2(
            Mathf.Clamp(a[0], -1f, 1f),
            Mathf.Clamp(a[1], -1f, 1f));
        input = Vector2.ClampMagnitude(input, 1f);

        float step = moveSpeed * Time.fixedDeltaTime;
        Vector3 pos = transform.localPosition +
            new Vector3(input.x, 0f, input.y) * step;
        pos.x = Mathf.Clamp(
            pos.x, -arenaHalfSize, arenaHalfSize);
        pos.z = Mathf.Clamp(
            pos.z, -arenaHalfSize, arenaHalfSize);
        pos.y = 0f;
        transform.localPosition = pos;

        AddReward(-0.001f); // Phạt nhẹ mỗi bước.

        Vector3 delta =
            target.localPosition - transform.localPosition;
        if (new Vector2(delta.x, delta.z).magnitude <
            successRadius)
        {
            AddReward(1f);
            EndEpisode();
        }
    }

    public override void Heuristic(
        in ActionBuffers actionsOut)
    {
        ActionSegment<float> a =
            actionsOut.ContinuousActions;

        Vector3 delta =
            target.localPosition - transform.localPosition;
        Vector2 dir = new Vector2(delta.x, delta.z);
        dir = dir.sqrMagnitude > 0.0001f
            ? dir.normalized : Vector2.zero;

        a[0] = dir.x;
        a[1] = dir.y;
    }
}
```

### Vì sao ví dụ này phù hợp làm smoke test?

- **Observation shape cố định:** hai số thực (delta X/Z đã chuẩn hóa), không cần camera, RayPerception hay sensor extension. Behavior Parameters phải khai báo **2** chứ không phải 3/4.
- **Action space cố định:** hai continuous actions, không có discrete branches. Nếu trainer báo action spec mismatch, kiểm tra Behavior Parameters và code trước khi đổi version Python.
- **Reward có thể quan sát:** khi vào gần đích được +1, mỗi step bị trừ 0,001; sau 200 bước không tới đích, tổng phạt có thể tới khoảng -0,2. `Max Step` kết thúc episode dù không thành công.
- **Heuristic là bộ kiểm tra cơ chế:** hướng về target chứng minh environment có thể di chuyển và nhận reward; không chứng minh PPO sẽ học tối ưu.
- **Mỗi episode ngẫu nhiên hóa target:** dùng nhiều seed/khởi tạo để không học thuộc một vị trí cố định; khi cần tái lập nghiêm ngặt phải kiểm soát seed ở cấp environment/trainer theo API phiên bản đang dùng.

**Giới hạn cố ý:** `transform.localPosition` thích hợp cho bài toán điều khiển giả lập không va chạm. Với game thực dùng Rigidbody/CharacterController, cần chuyển cơ chế di chuyển phù hợp physics tick, quản lý collision, giới hạn hành động và bảo đảm behavior tương đồng giữa training và player. Script yêu cầu `Target` được gán; thiếu tham chiếu sẽ là **lỗi cấu hình scene**, không được chữa bằng cách tăng batch size hay nâng Python.

### Một vòng chạy có kiểm soát

Trong Editor, dùng **Heuristic Only** trước: nếu nhân vật không đến mục tiêu, hãy kiểm tra parent coordinates, tốc độ, ActionSpec, DecisionPeriod và prefab. Khi chạy được, chuyển sang **Default** để trainer bên ngoài quyết định action; đừng để chế độ Heuristic Only rồi kết luận Python đang huấn luyện. Khi xuất model, chuyển sang **Inference Only** cùng model đã train và so hành vi trên scene test.

## 7. YAML trainer PPO và lệnh kết nối đầu tiên

Tạo file cấu hình thí nghiệm theo convention mà **version trainer thực sự hỗ trợ**; ví dụ tên `reach_target.yaml`. Các trường dưới đây là minh họa của **PPO config dạng `behaviors` trong một số release ML-Agents hiện đại**. Nếu release đang dùng quy định tên field hoặc dải giá trị khác, đối chiếu template/config samples đi cùng **chính tag đó** trước khi chạy.

```yaml
behaviors:
  ReachTarget:
    trainer_type: ppo
    hyperparameters:
      batch_size: 64
      buffer_size: 2048
      learning_rate: 3.0e-4
      beta: 5.0e-3
      epsilon: 0.2
      lambd: 0.95
      num_epoch: 3
    network_settings:
      normalize: false
      hidden_units: 128
      num_layers: 2
    reward_signals:
      extrinsic:
        gamma: 0.99
        strength: 1.0
    keep_checkpoints: 5
    max_steps: 100000
    time_horizon: 64
    summary_freq: 1000
```

`ReachTarget` **phải trùng chính xác** Behavior Name trong Unity (kể cả chữ hoa/thường). `max_steps: 100000` là **tổng số bước huấn luyện dùng làm ngân sách ví dụ**, không phải số bước tối đa mỗi episode; `Max Step = 200` trong Inspector mới giới hạn episode. Các hyperparameters chỉ giúp chạy baseline, **không phải bộ tối ưu cho mọi task**.

### Chạy từ Editor (Windows, PowerShell)

Giả định bạn **đã tạo venv đúng phiên bản**, đặt file cấu hình tại đường dẫn đã kiểm tra:

```powershell
# Terminal 1: khởi động trainer và chờ Unity kết nối.
.\.venv\Scripts\mlagents-learn.exe `
  .\configs\reach_target.yaml --run-id reach-r01

# Sau khi trainer báo chờ environment, trở về Unity:
# chọn scene ReachTargetTraining -> Play.
```

Bạn cần thấy trainer nhận **behavior `ReachTarget`**, Agent có **hai observations và hai continuous actions**, episodes/steps tăng theo thời gian và không có exception. Một số phiên bản ghi log chi tiết khác nhau; **đọc output thực** thay vì chỉ tìm đúng một câu cố định.

### Chạy với standalone training player

Build một player phù hợp **chế độ train**, cùng Unity ML-Agents package/scenes và platform đã chọn. Khi trainer release hỗ trợ tham số `--env`, đường lệnh thường có dạng:

```powershell
.\.venv\Scripts\mlagents-learn.exe `
  .\configs\reach_target.yaml --run-id reach-build-r01 `
  --env ".\build\ReachTarget.exe"
```

Đường dẫn `.exe` chỉ minh họa cho Windows. Với Linux/macOS, dùng executable tương ứng và cách gọi của release/OS. Các tùy chọn như **số environments chạy song song, no-graphics/headless, time scale, CPU/GPU inference** có hỗ trợ/giới hạn khác nhau theo môi trường và package; không đưa thêm cho đến khi một environment chạy ổn định.

### Theo dõi run mà không tự đánh lừa

| Tín hiệu | Điều cần xem |
| --- | --- |
| CLI kết nối thành công | Không có communicator mismatch, behavior được công bố đúng. |
| `step`/episodes tăng | Agent có quyết định và kết thúc episode, không đứng yên vì DecisionRequester/MaxStep. |
| Reward trung bình | Có xu hướng tốt hơn **so với random baseline** qua các run/seed; không chỉ một episode may mắn. |
| Checkpoints/results | Có output thật, gắn `run-id`, version và config snapshot; không ghi đè run cũ. |
| Inference | `.onnx` được import, model phù hợp behavior spec, chạy trên build đích. |
| Tốc độ huấn luyện | Simulation steps/s, CPU/GPU usage và memory; tránh nhầm tốc độ với chất lượng policy. |

**Không dùng `--force` để vượt cảnh báo trùng run ID khi chưa sao lưu**: tùy phiên bản, thao tác này có thể ghi đè dữ liệu run trước. `--resume` chỉ thích hợp khi checkpoint và trainer/config/model schema tương thích theo hướng dẫn release; không tự resume checkpoint tạo từ package/protocol khác rồi coi là một lần nâng cấp an toàn.

## 8. Chẩn đoán theo tầng: phiên bản, cài đặt, giao tiếp, hành vi

Khi trainer và Unity không hoạt động, hãy đặt câu hỏi: **lỗi xảy ra trước handshake, trong handshake, sau handshake hay ở inference?** Cách phân nhóm này thường tiết kiệm thời gian hơn việc thử nâng/hạ tất cả dependency cùng lúc.

### Tầng 1 — Unity không compile

**Dấu hiệu:** `Agent`, `BehaviorParameters`, `VectorSensor`, `ActionBuffers` không nhận diện, namespace sai hoặc assembly definition không tham chiếu được. Hãy kiểm tra:

- ML-Agents Unity package có thực sự được Package Manager resolve không? Source là registry, Git commit hay local path nào?
- Script demo dùng API phù hợp **tag** đó không? Một bản sample từ branch mới hơn có thể dùng method/field chưa tồn tại ở bản cũ.
- `.asmdef` của gameplay có tham chiếu đúng assembly chứa ML-Agents, nếu project tổ chức assembly riêng?
- Unity Editor có đáp ứng yêu cầu của package không? Dependency Unity/Editor console có cảnh báo cụ thể không?

**Hành động:** đưa project về package version được hỗ trợ, sửa assembly references hoặc chọn example code cùng release. **Không sửa Python** để chữa compile error C#.

### Tầng 2 — Python không import hoặc không chạy CLI

**Dấu hiệu:** `ModuleNotFoundError`, lỗi wheel/resolver, `ImportError` liên quan `protobuf`/`numpy`/`torch`, hoặc CLI không ở PATH.

1. Chạy `python --version` với interpreter được định dùng và lệnh `.\.venv\Scripts\python.exe -m pip show ...`; kiểm tra executable path, không tin duy nhất prompt shell.
2. Đối chiếu version từ `pip show` với release matrix đã chốt. Nếu `pip check` báo xung đột, sửa trong **venv candidate mới**.
3. Nếu Python quá mới/kiến trúc không có PyTorch wheel, chọn interpreter được release hỗ trợ; không tự ép wheel không cùng ABI.
4. Nếu dùng CUDA, tách lỗi import/driver của PyTorch khỏi lỗi communicator Unity. Smoke test trên CPU được hỗ trợ có thể giúp phân biệt dependency, nhưng không thay kết quả hiệu năng GPU.

**Hành động:** sửa venv/package locks, chạy `mlagents-learn --help` thành công **trước** khi thử Editor Play.

### Tầng 3 — Trainer chờ nhưng Unity không bắt tay

**Dấu hiệu:** CLI chờ environment, Unity chạy nhưng trainer không thấy behavior; hoặc báo protocol incompatible.

| Kiểm tra | Vì sao |
| --- | --- |
| Đã khởi động đúng trainer venv trước khi bấm Play chưa? | Editor cần biết phía Python đang lắng nghe theo cách release hỗ trợ. |
| Unity package và `mlagents`/`mlagents-envs` lấy từ **cùng release**? | Đây là nguyên nhân điển hình của communicator mismatch. |
| `Behavior Type` đang là **Default**? | `Heuristic Only` không phải chế độ huấn luyện qua Python. |
| Có nhiều Unity Editor/player hoặc trainer processes đồng thời? | Có thể chiếm port/không đúng instance; không mở thêm để “thử vận may”. |
| Firewall/localhost/network policy có chặn giao tiếp hợp lệ? | Giao thức/địa chỉ thực phụ thuộc API phiên bản và mode train. |
| Trainer YAML có behavior tên đúng `ReachTarget` và config được parse không? | Sai Behavior Name hoặc schema làm huấn luyện không tiến hành. |
| Editor log có exception ngay khi Play/OnEpisodeBegin? | C# exception/scene loading có thể ngăn episode dù protocol đúng. |

Nếu có **version mismatch message**, đừng sửa port trước khi so release matrix. Nếu chỉ là connection timeout, xem **cả log trainer và Unity** theo thời điểm; không suy nguyên nhân chỉ từ một cửa sổ CLI.

### Tầng 4 — Kết nối được nhưng hành vi không tiến bộ

**Dấu hiệu:** trainer nhận behavior và số bước tăng, nhưng agent không đến target, rewards gần như cố định hoặc action luôn 0.

- Xác nhận **observation size 2, continuous actions 2** khớp đúng cấu hình. Một phần sensor tạo observation rỗng/NaN hoặc số chiều lệch sẽ gây lỗi riêng.
- Kiểm tra `DecisionRequester`: nếu không yêu cầu action theo lịch, `OnActionReceived` có thể không chạy đều; không nhầm lỗi này với bản Python sai.
- Chạy `Heuristic Only` để xác minh cơ chế di chuyển và reward. Nếu heuristic cũng thất bại, xử lý logic Unity trước khi tinh chỉnh PPO.
- Kiểm tra reward scale, terminal condition, `Max Step`, tốc độ di chuyển, kích thước sân. Reward quá thưa hoặc always-on penalty quá lớn có thể dẫn đến chính sách đứng im.
- Xem số bước simulation, số episodes, **reward trend trên nhiều seeds**, không dùng một hình ảnh agent đi đúng một lần làm bằng chứng training thành công.
- Nếu `Time.timeScale`, `Time.fixedDeltaTime` hoặc decision interval thay đổi giữa các thí nghiệm, kết quả reward/learning speed có thể đổi; phải ghi cấu hình đó trong log.

### Tầng 5 — Model có nhưng inference khác training

**Dấu hiệu:** `.onnx` được export nhưng import vào Unity báo lỗi, hoặc agent dùng model mà không hành động đúng:

- Kiểm tra **model format và backend inference** được bản ML-Agents/Unity hỗ trợ. Không dùng model từ candidate release với baseline Unity runtime nếu chưa thử.
- Giữ đúng **Behavior Parameters, observation ordering/normalization và action spec** khi chuyển từ training sang inference.
- Đặt đúng **Inference Only** (hoặc chế độ tương đương của release) và gán model asset thật. Nếu không có model, không báo inference PASS.
- Kiểm tra `OnEpisodeBegin`, target prefab, physics/input/timing trên **player build đích**, không chỉ Editor; đo CPU/GPU frame time khi nhiều NPC suy luận cùng lúc.
- Đánh giá trên **scene/seed chưa dùng train**; tách lỗi version/model load khỏi vấn đề chính sách chưa tổng quát hóa.

### Sổ ghi lỗi cần lưu

```text
issueId=MLA-COMM-001
runId=reach-r01
unityVersion=<thực tế>
unityMlAgentsPackage=<thực tế>
pythonInterpreter=<thực tế>
mlagents=<thực tế>
mlagentsEnvs=<thực tế>
torch=<thực tế>
releaseTag=<đã xác minh>
behaviorName=ReachTarget
observationShape=vector2
actionSpec=continuous2
errorStage=editor-compile|python-import|handshake|training|inference
errorMessage=<dòng log đã loại dữ liệu nhạy cảm>
resolution=<cách sửa và run mới>
```

**Không log API tokens, thông tin người dùng, đường dẫn có credentials hoặc dữ liệu riêng tư** khi đính kèm log. Nếu một lần sửa đòi đổi Python và Unity version, tạo **run ID khác**, giữ baseline để so và nêu rõ thay đổi ở cả hai lớp.

## 9. Từ checkpoint đến `.onnx`: khả năng inference là cổng riêng

Thông thường trainer lưu checkpoint trong thư mục kết quả của run (vị trí/định dạng tùy phiên bản), và có thể xuất model ở định dạng `.onnx` dành cho Unity inference. **Cần xác minh output chính xác của release đang dùng**, không cố gắng import một file checkpoint PyTorch bất kỳ như ONNX.

### Quy trình nghiệm thu model

1. Chốt checkpoint/model ID và config hash của run; không ghi đè model đang được game sử dụng trước khi smoke test.
2. Import model theo hướng dẫn package đang dùng, gán vào đúng **Behavior Parameters / Model** của prefab Agent và dùng **Inference Only** cho ca test.
3. Chạy trên **cùng scene với observation/action schema đã train**; kiểm tra model được load và không có exception, rồi thử nhiều vị trí target.
4. Kiểm tra **khác biệt train vs inference**: thời gian vật lý, scale target, clamp action, camera/sensor, number of agents. Chỉ đổi những yếu tố đã được dự định.
5. Test build desktop trước, rồi **thiết bị đích** (Android/iOS nếu dự án phát hành). Đo thời gian inference, peak memory và ảnh hưởng tới frame budget; script Agent chạy được ở Editor **không chứng minh** model đạt 60 FPS trên điện thoại.
6. Nếu model mới không phù hợp, giữ lại model/binary hiện hành và trả về kết quả test FAIL; không âm thầm đổi sang một model khác rồi vẫn gọi đó là run đã kiểm tra.

### Bảng nghiệm thu theo tầng

| Cổng | Pass khi nào? | Ví dụ FAIL |
| --- | --- | --- |
| **A — Versions** | Release matrix có nguồn, Unity/Python packages resolve đúng. | Gói Unity ngoài tag hoặc Python wheel không hợp interpreter. |
| **B — Compile/CLI** | Editor compile, `mlagents-learn --help`, `pip check` không lỗi cần xử lý. | Missing namespace hoặc protobuf import error. |
| **C — Handshake** | Trainer nhận behavior, specs và môi trường. | Incompatible communicator, no behavior, sai port/instance. |
| **D — Training** | Steps/episodes tiến, reward và checkpoint có dữ liệu thật. | Observation mismatch, không có decisions hoặc episode không kết thúc. |
| **E — Inference** | Model import, đúng action/observation schema, chạy trên player. | ONNX không load hoặc NPC không hành động. |
| **F — Quality/performance** | Evaluation qua nhiều seeds/scene, performance thiết bị đạt mục tiêu dự án. | Chỉ học thuộc một target hay inference quá nặng. |

Không có quy tắc “PASS A suy ra PASS F”. Mỗi cổng cần bằng chứng và một người chịu trách nhiệm kiểm tra.

## 10. Bài thực hành: chọn và xác minh một bộ ML-Agents tương thích

### Tình huống

Nhóm game Unity có một NPC đi tới mục tiêu trong scene `ReachTargetTraining`. Một máy dùng **Unity Editor cố định theo project**, máy khác dùng Python trainer để đào tạo. Nhóm muốn nâng ML-Agents vì cần sửa lỗi/khả năng mới, nhưng vẫn phải mở lại được checkpoint và không làm bản game trên thiết bị mất inference.

Trước khi thực hành, gọi:

- **Baseline R-A:** một release/tag ML-Agents đã được nhóm xác nhận, có Unity package **U-A**, Python trainer **T-A**, Python environment API **E-A**, interpreter **P-A** và các dependencies đi kèm **D-A**.
- **Candidate R-B:** release/tag khác được kiểm chứng chính thức, với **U-B/T-B/E-B/P-B/D-B**. Một số phiên bản giữa hai release **có thể trùng nhau**, nhưng chỉ chấp nhận khi nguồn release thực tế cho phép.

Các ký hiệu **A/B là định danh bộ thí nghiệm**, **không phải tên release hoặc số phiên bản thật**. Học viên phải điền phiên bản từ tài liệu/tag phù hợp project mình, không tự suy T-A và U-A có cùng số.

### Phần A — Lập ma trận và xác minh cài đặt

1. Ghi Unity Editor **full version**, OS và platform training/game target. Từ release/tag chính thức phù hợp, xác định package Unity, có cần extensions không, Python interpreter và Python wheel tương thích.
2. Ở **baseline**, ghi version/resolved source của `com.unity.ml-agents`, extensions nếu có, `mlagents`, `mlagents-envs`, PyTorch, NumPy và protobuf. Đánh dấu trường không biết là **UNVERIFIED**, không điền bằng cách đoán.
3. Tạo **venv riêng cho candidate R-B**, cài Python packages theo release B, xem `pip check` và `pip show`. Đừng nâng global Python rồi làm hỏng baseline.
4. Ở Unity, tạo branch/copy project dùng **U-B** và extensions cùng release khi cần; xác nhận compile. Chưa thay YAML training, scene movement và reward cùng lúc.
5. Ghi quyết định **PASS/BLOCKED** của compatibility matrix. Nếu release notes không nói U-B nói chuyện với T-A, **không** gọi cặp này là tương thích.

### Phần B — Cài Agent, kiểm thử handshake và huấn luyện

1. Dựng scene và script `ReachTargetAgent` ở mục 6; khai báo đúng **2 vector observations**, **2 continuous actions**, Behavior Name **`ReachTarget`**, DecisionPeriod **1** và Agent Max Step **200**.
2. Chạy **Heuristic Only** để xác minh target spawn, movement và reward/episode. Nếu không tới đích, sửa scene trước khi bật PPO.
3. Chuyển Behavior Type sang **Default**, tạo trainer config theo mục 7 và kiểm tra các field với **sample config của R-B**.
4. Khởi động `mlagents-learn` trong venv R-B, sau đó bấm Play trong Unity candidate. Ghi evidence về handshake, behavior name, observation/action specification, step/episode tiến và lỗi nếu có.
5. Chạy một baseline training ngắn có checkpoint, lưu **run ID + release tag + config + seed + Unity version**. Đánh giá hành vi trên nhiều target mới; đừng lấy một episode thành công để kết luận policy tối ưu.
6. Khi đã export model phù hợp, gán vào Unity **Inference Only** rồi chạy trên player test. Ghi runtime log, observation/action schema và frame/memory nếu dự án có thiết bị đích cụ thể.

### Phần C — Các ca chọn phiên bản **độc lập**

| Ca | Thay đổi từ bộ chuẩn | Hỏi cần làm gì? |
| --- | --- | --- |
| **V1 — bộ đầy đủ** | Chọn U-B/T-B/E-B/P-B/D-B **theo cùng release B**; Unity compile, `pip check` sạch, trainer handshake đúng. | Đã được phép tuyên bố inference/model chất lượng đạt chưa? |
| **V2 — ghép chéo** | U-B trong Unity nhưng trainer vẫn là T-A/E-A; không có bảng chứng minh giao thức tương thích. | Có nên bấm Play rồi coi đó là bộ chính thức? |
| **V3 — Python mới ngoài phạm vi** | Release B chỉ nêu các phiên bản Python nhất định; máy train dùng một Python major/minor **ngoài phạm vi** và `pip` thiếu wheel. | Ưu tiên sửa gì? |
| **V4 — extensions nhầm release** | U-B nhưng Extensions lấy từ một tag cũ không được B hỗ trợ; Editor báo missing method. | Lỗi thuộc Unity hay Python? |
| **V5 — handshake đạt nhưng reward đứng im** | U-B/T-B/E-B kết nối, step tăng, nhưng Agent không di chuyển; `Behavior Parameters` khai báo **Continuous Actions = 1** thay vì 2. | Cần kiểm tra trường nào trước khi đổi package? |
| **V6 — checkpoint cũ** | Model được train bởi R-A; nhóm import vào Unity R-B mà chưa thử action/observation schema. | Có thể cho phát hành ngay không? |

### Kết quả tự đối chiếu

| Ca | Đáp án đúng |
| --- | --- |
| **V1** | **Đạt cổng Versions/Compile/Handshake** theo dữ kiện, nhưng **chưa tự động đạt** chất lượng training, inference hoặc performance; còn phải train/evaluate/import và thử player. |
| **V2** | **BLOCKED / UNVERIFIED**: tra compatibility matrix của release; chọn T-B/E-B hoặc cặp được tài liệu hỗ trợ, tạo run mới. Không tự khẳng định số phiên bản khác là lỗi hoặc là thành công. |
| **V3** | Dùng **Python interpreter được release B hỗ trợ** trong venv riêng, xác minh wheel PyTorch/OS. Không ép dependency trái metadata. |
| **V4** | Đây là lỗi **Unity package/extensions/API**, không sửa bằng cách upgrade `protobuf` ở Python. Chọn Extensions đúng release hoặc gỡ nếu project không dùng. |
| **V5** | Kiểm tra **action spec**, sửa Continuous Actions về **2** theo code và trainer; kiểm tra DecisionRequester/behavior/reward trước khi kết luận version không tương thích. |
| **V6** | **Không phát hành** chỉ vì có model cũ; kiểm tra định dạng ONNX/backend, observation order/action specs, inference trong Editor **và player đích**, performance và nhiều seed. |

**Các ca không cộng dồn lỗi của nhau.** V3 không nói rằng mọi bản Python mới sẽ thiếu wheel; V5 là lỗi cấu hình action của **một scene** dù handshake đã qua. V1 đạt handshake không chứng minh mô hình học được hành vi hợp lý.

### Mẫu biên bản bàn giao thí nghiệm

| Trường | Giá trị cần điền |
| --- | --- |
| ML-Agents release tag + nguồn | Tag/commit và URL tài liệu được kiểm chứng. |
| Unity Editor | Full version, platform, graphics/input/physics settings liên quan. |
| Unity packages | `com.unity.ml-agents`, Extensions nếu có, source/version. |
| Python | Version, OS/architecture, `mlagents`, `mlagents-envs`, `torch`, `numpy`, `protobuf`. |
| Resolver/CLI | `pip check`: PASS/FAIL, `mlagents-learn --help`: PASS/FAIL. |
| Behavior | `ReachTarget`, vector obs=2, continuous actions=2, Agent Max Step=200. |
| Training | Config filename/hash, run ID, steps, reward trend, checkpoint/model ID. |
| Inference | ONNX load PASS/FAIL, test seed/scene, player platform, frame/memory observations. |
| Vấn đề và quyết định | Tầng lỗi, log đã loại dữ liệu nhạy cảm, owner, retest result. |

## 11. Checklist nâng phiên bản không phá kết quả đang chạy

Khi một game đã có checkpoint/model và NPC inference trong sản phẩm, **nâng ML-Agents là thay đổi công cụ và runtime**, không chỉ nâng thư viện Python.

### Trước thay đổi

- [ ] Baseline ML-Agents release tag, Unity Editor, Python interpreter và package/dependency versions đã được **khóa và lưu**.
- [ ] Model ONNX/checkpoints, trainer YAML, reward design, environment scene/prefab, Unity `Packages` state và log trước đó có bản sao.
- [ ] Chọn candidate với nguồn compatibility chính thức, không ghép tùy hứng từ các trang có bản cũ.
- [ ] Branch Unity riêng và **venv Python riêng**; không đè lên baseline đang dùng đào tạo.
- [ ] Xác định có dùng Extensions, custom sensors, imitation learning, self-play hay multi-agent không, vì chúng tăng khả năng thay đổi API/config.

### Trong thay đổi

- [ ] Unity compile không lỗi với Agent/BehaviorParameters; scene Heuristic Only còn hoạt động.
- [ ] Python cài không conflict metadata, CLI chạy bằng đúng interpreter.
- [ ] Handshake nhận cùng behavior specs; test một environment trước khi scale.
- [ ] Episodes/steps/rewards tiến, có checkpoint và output được gắn với **run ID mới**.
- [ ] Cấu hình C#/YAML được cập nhật theo changelog của release và **được review**, không chỉ copy code mẫu từ `main`.

### Trước khi đưa vào game

- [ ] Model export tương thích inference backend/Unity package của bản player.
- [ ] Observation ordering/normalization, action spec, physics timestep và behavior names giữ đúng hợp đồng.
- [ ] Kiểm tra nhiều seeds/scene khác nhau, xem reward lẫn hành vi thực; không báo PASS chỉ vì trainer không crash.
- [ ] Đo CPU/GPU frame time, bộ nhớ và số Agent inference trên **thiết bị đích**, ghi build variant/OS.
- [ ] Có phương án trở lại **bộ Unity/package/Python/model baseline** nếu candidate lỗi, không trông chờ checkpoint cũ tự tương thích.

### Phương án quay lại

Nếu candidate thất bại:

1. Dừng thí nghiệm candidate; **giữ log/checkpoint lỗi** để chẩn đoán.
2. Checkout branch/package lock của baseline và dùng lại **venv baseline**; không pip downgrade từng package ngẫu nhiên trong venv candidate.
3. Dùng model/checkpoint tương ứng baseline, kiểm tra Editor/handshake/inference và so cùng test scene.
4. Ghi chênh lệch môi trường và nguyên nhân đã xác minh. Nếu chưa rõ, báo **UNVERIFIED** thay vì tuyên bố lỗi do một phiên bản cụ thể.

## 12. Câu hỏi tự kiểm tra

1. Vì sao Unity package `com.unity.ml-agents` và Python `mlagents` không bắt buộc có cùng số phiên bản?
2. Vai trò của `mlagents-envs` khác `mlagents` trainer ở đâu?
3. Cần xem những nguồn nào để chọn Unity Editor/Python interpreter/ML-Agents release tương thích?
4. `pip check` không lỗi có chứng minh Unity handshake đã đạt không?
5. Vì sao Python mới nhất có thể không cài được trainer release cũ?
6. Khi nào cần `com.unity.ml-agents.extensions`? Có cần cài mọi project không?
7. Nếu `Agent` không compile vì namespace/API, phải điều tra Unity hay Python trước?
8. Trong ví dụ ReachTarget, có bao nhiêu vector observations và continuous actions? Vì sao `Behavior Name` phải khớp YAML?
9. `Max Step = 200` khác `max_steps: 100000` ở đâu?
10. Vì sao nên chạy Heuristic Only trước khi train?
11. Nếu `mlagents-learn --help` chạy nhưng Python không kết nối Unity, có thể kết luận trainer phiên bản đã đúng không?
12. Nếu Agent không di chuyển dù handshake thành công, ít nhất ba điều kiện cấu hình cần kiểm tra là gì?
13. Khi đổi bản Unity ML-Agents, có an toàn để `--resume` checkpoint cũ mà không xét model/schema không?
14. `.onnx` inference hoạt động trong Editor có chứng minh hiệu năng trên mobile không?
15. Vì sao phải dùng run ID, configuration snapshot, seed và release tag khi so kết quả hai đợt training?
16. Khi candidate thất bại, phương án rollback nào giảm nguy cơ phá baseline nhất?

**Gợi ý đáp án:** (1) Hai gói có vòng phát hành/đánh số riêng; đối chiếu theo release/tag. (2) `mlagents-envs` cung cấp lớp giao tiếp environment, `mlagents` chứa trainer/CLI. (3) Release notes/tài liệu chính thức của **tag đang chọn**, cùng yêu cầu interpreter/OS/dependencies. (4) Không, chỉ kiểm tra metadata dependencies Python. (5) Giới hạn interpreter/ABI/wheels của PyTorch hoặc packages. (6) Khi dùng tính năng extensions và release hỗ trợ; không phải bắt buộc. (7) Unity/package/asmdef/API trước. (8) **2 observations, 2 continuous actions**, YAML chọn behavior theo tên. (9) Giới hạn một episode với tổng bước huấn luyện. (10) Tách lỗi environment/reward khỏi lỗi training. (11) Không; cần handshake thật. (12) Action Spec, Behavior Type/Name, DecisionRequester và scene/Target; sau đó reward. (13) Không, cần xác minh compatibility checkpoint/algorithm/model. (14) Không, cần player test/Profiler. (15) Đảm bảo có thể tái hiện và tránh gán thay đổi chất lượng cho nhầm phiên bản. (16) Giữ branch, Unity package lock, venv và model/checkpoint baseline riêng.

## Kết luận

**Chọn phiên bản ML-Agents tương thích** phải dựa trên **một release/tag có bằng chứng**, chứ không dựa vào việc cài `com.unity.ml-agents` và `mlagents` cùng một số hay chọn mọi package mới nhất. Hãy khóa **Unity Editor, package trong Unity, Python interpreter, `mlagents`, `mlagents-envs` và dependencies**; dùng venv riêng, ghi ma trận và thử Agent đơn giản để lần lượt xác minh **Editor compile → Python CLI → communicator handshake → training → model inference**. Khi đã chạy được, đánh giá hành vi qua nhiều seeds và đo inference trên thiết bị đích của trò chơi. Nếu nâng cấp thất bại, quay về **baseline đầy đủ** thay vì sửa chắp vá từng dependency. Quy trình này giúp nhóm Unity huấn luyện NPC một cách **tái lập được, dễ chẩn đoán và không đánh đổi sự ổn định của bản game đang phát hành**.




