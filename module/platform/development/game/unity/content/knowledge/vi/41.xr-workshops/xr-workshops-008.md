# Gắn nội dung vào AR anchor và xử lý cập nhật pose, mất tracking cùng giới hạn duy trì anchor theo nền tảng

## 1. Tình huống thực hành: đặt mô hình bảo tàng AR trên bàn

Trong ứng dụng **MiniRunner AR Museum**, khách tham quan hướng điện thoại vào một chiếc bàn, chọn vị trí rồi đặt mô hình thành cổ 3D. Khi họ bước quanh bàn, mô hình cần **đứng tương đối ổn định với mặt bàn** chứ không đi theo camera. Khi thiết bị mất tracking trong căn phòng tối, mô hình không được nhảy lung tung hoặc dẫn người dùng tin rằng vị trí đang chính xác. Khi khách xoá mô hình, app phải giải phóng anchor và nội dung đúng vòng đời; khi đóng rồi mở ứng dụng, **không được hứa vị trí tự khôi phục** nếu provider không hỗ trợ lưu/tải anchor.

Đây là chủ đề của chương **Thực hành XR**, nằm trong module **GAME_UNITY** — phát triển game và ứng dụng Unity từ scene, GameObject/prefab, C#/MonoBehaviour đến vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. XR bổ sung mối quan hệ quan trọng giữa **tọa độ Unity** và **không gian vật lý** do camera/cảm biến nhận diện.

Sau khi học, bạn sẽ:

- Phân biệt **pose**, **XR Origin**, **plane hit**, **AR anchor** và **GameObject con của anchor**.
- Tạo anchor bằng `ARAnchorManager.TryAddAnchorAsync(Pose)` trong **AR Foundation 6**, sau đó gắn prefab nội dung đúng thứ bậc Transform.
- Hiểu vì sao **anchor tự cập nhật pose**, không tự di chuyển `anchor.transform` trong `Update`.
- Xử lý `TrackingState.Tracking`, `Limited`, `None`, anchor `pending`, anchor bị `removed` và trạng thái `ARSession`.
- Giải quyết **async request hoàn tất muộn**, dọn anchor khi người dùng thay vị trí hoặc rời màn, không tạo trùng.
- Phân biệt **anchor trong phiên hiện tại**, **persistent anchor** được provider hỗ trợ, **Cloud Anchor** và **ARWorldMap**.
- Kiểm thử trên thiết bị ARCore/ARKit thật, đánh giá độ ổn định, mất tracking và ảnh hưởng tới frame time.

**Phạm vi phiên bản:** Unity 6 và **AR Foundation 6.x**. Mã chính dùng API `TryAddAnchorAsync`, `trackablesChanged` và `ARTrackablesChangedEventArgs<ARAnchor>`. Không dùng `anchorsChanged` kiểu cũ đã deprecated từ AR Foundation 6. Các API tuỳ chọn về persistent anchor phải được kiểm tra theo **package/provider/version thực tế**, không suy luận từ tên Android/iOS.

## 2. Ba lớp tọa độ: pose đặt nội dung nằm ở đâu?

Trong AR Foundation, provider (ví dụ ARCore trên Android, ARKit trên iOS) theo dõi vị trí thiết bị và các điểm/plane vật lý. `XR Origin` ánh xạ giữa **session space** của provider với **Unity world space**. Một `Pose` biểu diễn **vị trí + hướng quay**, không chứa scale.

```text
Physical room (bàn thật, tường thật)
          │ camera/cảm biến quan sát
          ▼
AR subsystem / session space
          │    mapping bởi XR Origin
          ▼
Unity world space
          │
          ├─ AR Camera                       (di chuyển cùng thiết bị)
          └─ ARAnchor Transform              (pose do AR provider cập nhật)
                  │
                  └─ MuseumModel GameObject  (local offset cố định)
                       ├─ MeshRenderer
                       ├─ Collider tương tác
                       └─ VFX trang trí
```

**Định nghĩa:**

| Khái niệm | Mục đích | Điều không được nhầm |
| --- | --- | --- |
| `XR Origin` | Chuyển tọa độ session ↔ Unity world, chứa Camera Offset/AR Camera | Không phải anchor của từng vật |
| `ARRaycastHit.pose` | Pose thế giới ước lượng từ tia chạm lên plane/feature | Chỉ là **đầu vào để đặt**, không được provider tự duy trì như một anchor |
| `ARPlane` | Trackable mặt phẳng có boundary, center, extent được tinh chỉnh | Plane có thể đổi hình và vị trí; không luôn là parent ổn định |
| `ARAnchor` | Trackable pose mà provider cố duy trì tương ứng không gian vật lý | Không phải GameObject tĩnh “đóng đinh tuyệt đối” |
| `trackingState` | Mức độ tin cậy/khả năng tracking của một trackable | Không phải cùng nghĩa với `ARSession.state` |
| `TrackableId` | Định danh trackable trong vòng đời subsystem/session | **Không** phải khóa lưu qua mọi phiên |
| Persistent anchor GUID | ID do API lưu anchor trả về **nếu hỗ trợ** | Không phải mọi platform/provider đều tạo được |

### 2.1. Một đơn vị Unity và tỷ lệ thế giới

Đối với trải nghiệm handheld AR, thường thiết kế **1 Unity unit tương đương khoảng 1 mét** trong bố cục AR khi XR Origin có scale phù hợp. Mô hình đặt trên bàn cao 0,75 m không nên được scale vô tội vạ bằng XR Origin để “thu nhỏ cả thế giới”: thao tác này có thể gây sai kỳ vọng về cự ly, input, gravity và tương tác.

Hãy giữ `XR Origin` theo cấu hình AR template và đặt **kích thước mô hình ở prefab con**. Ví dụ mô hình muốn cao 0,3 m có thể cấu hình trực tiếp scale trên mesh/prefab tương ứng, không dịch chuyển anchor sau khi provider đã tạo.

### 2.2. Pose của anchor có thể thay đổi khi nền tảng hiểu môi trường tốt hơn

Giả sử anchor ban đầu ở Unity world `(1,00; 0,75; 2,00)`, sau khi thiết bị quan sát thêm chi tiết provider cập nhật pose tới `(1,03; 0,75; 1,96)`. Độ dịch chuyển tọa độ theo phép trừ đơn giản:

\[
\sqrt{(1{,}03-1{,}00)^2+(1{,}96-2{,}00)^2}
= 0{,}05\text{ m} = 5\text{ cm}.
\]

Điều này **không tự chứng minh nội dung đã trôi 5 cm so với bàn thật**, vì XR Origin/session mapping cũng có thể đổi. Để đánh giá độ bám vật lý, so mô hình với **mốc vật thật** bằng quan sát/camera và kịch bản đo nhất quán; log chênh lệch World Transform chỉ là một dấu hiệu kỹ thuật.

**Quy tắc:** Khi provider cập nhật `ARAnchor.transform`, **mọi GameObject con tự đi theo**. Hãy giữ local offset của mô hình ổn định; không viết thêm script mỗi frame gán lại vị trí anchor theo raycast cũ.

## 3. Cấu trúc scene và package tối thiểu

### 3.1. Package

Trong **Window → Package Manager**, cài:

- **AR Foundation 6.x** tương thích Unity 6.
- **Google ARCore XR Plug-in** cho thiết bị Android đủ điều kiện hoặc **Apple ARKit XR Plug-in** cho iOS đủ điều kiện.
- **XR Plug-in Management** và **XR Core Utilities** theo dependency; có thể dùng **XR Simulation** cho phép thử Editor.
- **uGUI hoặc UI Toolkit** nếu cần nút đặt/xóa và hướng dẫn tracking. Ví dụ dùng nút UI gọi phương thức public, không phụ thuộc cụ thể vào Input System.

Vào **Project Settings → XR Plug-in Management**, chọn provider cho **đúng target**; thiết lập permission camera, Minimum OS version, architecture, signing và AR-required/optional theo hướng dẫn provider. AR Foundation là lớp API chung; **không có XR provider thì không có tracking AR thực**.

### 3.2. Hierarchy trong scene `ARMuseumAnchorLab`

```text
ARMuseumAnchorLab
├── AR Session                       (ARSession)
├── XR Origin (AR)
│   ├── AR Origin / Camera Offset
│   │   └── Main Camera             (ARCameraManager,
│   │                                ARCameraBackground)
│   ├── ARPlaneManager
│   ├── ARRaycastManager
│   └── ARAnchorManager
├── ARPlacementController           (MonoBehaviour của bài)
└── Canvas (Screen Space - Overlay)
    ├── Button_PlaceCenter
    ├── Button_Remove
    ├── TrackingHint                 (UI báo quét lại môi trường)
    └── EventSystem

Project Assets/Prefabs:
└── PFB_MuseumCastle                 (mesh, material, collider...)
```

**Không gắn `ARAnchor` lên prefab nội dung `PFB_MuseumCastle`.** Mô hình sẽ được instantiate làm **con của anchor GameObject** do `ARAnchorManager` tạo. `ARAnchorManager.anchorPrefab` chủ yếu là prefab để **mở rộng/hiển thị anchor debug**, không nên dùng thay cho prefab nội dung vì dễ sinh trùng.

### 3.3. Kiểm tra thiết bị trước khi thử

1. Cài và chạy build trên **điện thoại hỗ trợ ARCore/ARKit**; cấp quyền camera nếu được yêu cầu.
2. Đợi `ARSession.state == ARSessionState.SessionTracking`, nhìn một vùng có ánh sáng vừa đủ và chi tiết bề mặt.
3. Bật nhận diện **plane horizontal** phù hợp; đảm bảo đã có bề mặt bàn/sàn được detect.
4. Đảm bảo camera và nút Place/Remove không nằm cùng GameObject sẽ bị disable khi tracking mất.
5. Dùng **XR Simulation** để xác minh giao diện, việc tạo nội dung và một phần luồng AR; **không** coi nó tương đương đo drift/relocalization trên thiết bị thật.

## 4. Tại sao nên dùng anchor thay vì giữ một Pose cố định?

Một đoạn mã đặt mô hình trực tiếp vào Unity world position sau lần raycast có thể trông đúng trong điều kiện tracking tốt:

```csharp
// Không phù hợp cho nội dung phải bám chắc vị trí vật lý lâu dài:
// Instantiate(museumPrefab, hit.pose.position,
//             hit.pose.rotation);
```

Nếu thiết bị mất tracking rồi relocalize, provider có thể thay đổi ánh xạ session → world. GameObject độc lập có thể trông như **nhảy khỏi vị trí thật**. Cách phù hợp hơn là:

1. Raycast để có **pose gợi ý** nơi người dùng muốn đặt.
2. Gọi `ARAnchorManager.TryAddAnchorAsync(hit.pose)`; **chờ kết quả thành công**.
3. Instantiate mô hình **làm con của `anchor.transform`**.
4. Đặt `localPosition`/`localRotation` của mô hình theo offset thiết kế, không viết lại world position của anchor.
5. Khi tracking yếu, **giảm mức tin cậy UI hoặc ẩn nội dung**, chờ hồi phục hoặc cho phép người dùng đặt lại.

Với nội dung chỉ xuất hiện lúc camera nhìn thấy image marker và không cần tồn tại sau đó, có thể parent vào `ARTrackedImage`; với nội dung cần ở lại khi image rời khung hình, một anchor có thể phù hợp hơn. Với plane còn đang update boundary/pose, đính nội dung vào plane trực tiếp có thể khiến nội dung dao động theo plane. Chọn **anchor attach vào plane nếu provider hỗ trợ** hoặc anchor độc lập.

## 5. Code 1 — đặt prefab lên anchor tại điểm giữa màn hình

**Thiết kế:** Hai nút UI gọi `PlaceAtScreenCenter()` và `RemoveCurrent()`. Mỗi lần chỉ sở hữu **một anchor và một prefab mô hình**. Nếu người dùng bấm Remove trong lúc `TryAddAnchorAsync` chưa xong, kết quả đến muộn phải bị dọn; không được tạo “đồ vật ma” sau khi rời màn.

Tạo `ARAnchorPlacementController.cs`:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace MiniRunner.XRWorkshops
{
    public sealed class ARAnchorPlacementController : MonoBehaviour
    {
        [Header("AR scene references")]
        [SerializeField] private ARRaycastManager _raycastManager;
        [SerializeField] private ARAnchorManager _anchorManager;
        [SerializeField] private Camera _arCamera;

        [Header("Presentation")]
        [SerializeField] private GameObject _museumPrefab;
        [SerializeField] private GameObject _trackingHint;
        [SerializeField] private Vector3 _contentLocalOffset =
            new Vector3(0f, 0.02f, 0f);

        private static readonly List<ARRaycastHit> Hits =
            new List<ARRaycastHit>(8);

        private ARAnchor _activeAnchor;
        private GameObject _content;
        private TrackableId _activeId;
        private bool _hasActiveId;
        private bool _busy;
        private int _requestGeneration;
        private bool _lastVisible;

        public ARAnchor CurrentAnchor => _activeAnchor;

        private void OnEnable()
        {
            if (_anchorManager != null)
                _anchorManager.trackablesChanged.AddListener(
                    OnAnchorsChanged);
            UpdateVisibility();
        }

        // Button UI -> OnClick. Không phải một Update raycast loop.
        public async void PlaceAtScreenCenter()
        {
            if (_busy || !isActiveAndEnabled ||
                _raycastManager == null ||
                _anchorManager == null ||
                !_anchorManager.isActiveAndEnabled ||
                _arCamera == null || _museumPrefab == null)
                return;

            if (ARSession.state != ARSessionState.SessionTracking)
            {
                Debug.LogWarning("AR chưa tracking đủ để đặt.");
                return;
            }

            Vector2 point = new Vector2(
                Screen.width * 0.5f,
                Screen.height * 0.5f);

            Hits.Clear();
            if (!_raycastManager.Raycast(
                point, Hits, TrackableType.PlaneWithinPolygon) ||
                Hits.Count == 0)
            {
                Debug.LogWarning("Chưa tìm thấy mặt phẳng tại tâm.");
                return;
            }

            Pose desiredPose = Hits[0].pose;
            int ticket = ++_requestGeneration;
            _busy = true;

            try
            {
                var result =
                    await _anchorManager.TryAddAnchorAsync(desiredPose);

                if (!result.TryGetResult(out ARAnchor created) ||
                    created == null)
                {
                    if (this != null)
                        Debug.LogWarning("Provider không tạo được anchor.");
                    return;
                }

                // View có thể đã đóng trong lúc provider đang tạo.
                if (this == null || !isActiveAndEnabled ||
                    ticket != _requestGeneration)
                {
                    UnityEngine.Object.Destroy(created.gameObject);
                    return;
                }

                ReleaseCurrentInternal();
                _activeAnchor = created;
                _activeId = created.trackableId;
                _hasActiveId = true;

                _content = Instantiate(
                    _museumPrefab, created.transform);
                _content.transform.localPosition =
                    _contentLocalOffset;
                _content.transform.localRotation =
                    Quaternion.identity;
                // Giữ scale do prefab nội dung quy định.

                UpdateVisibility();
            }
            catch (Exception error)
            {
                if (this != null)
                    Debug.LogWarning(
                        "Không thể đặt anchor: " +
                        error.GetType().Name, this);
            }
            finally
            {
                if (this != null)
                    _busy = false;
            }
        }

        // Button UI -> OnClick.
        public void RemoveCurrent()
        {
            // Vô hiệu hóa kết quả async của yêu cầu cũ.
            _requestGeneration++;
            ReleaseCurrentInternal();
            UpdateVisibility();
        }

        private void ReleaseCurrentInternal()
        {
            if (_content != null)
                Destroy(_content);
            _content = null;

            if (_activeAnchor != null)
                Destroy(_activeAnchor.gameObject);
            _activeAnchor = null;
            _hasActiveId = false;
        }

        private void OnAnchorsChanged(
            ARTrackablesChangedEventArgs<ARAnchor> changes)
        {
            // Removed là (TrackableId, ARAnchor). Value có thể null.
            foreach (var item in changes.removed)
            {
                if (!_hasActiveId || item.Key != _activeId)
                    continue;

                _requestGeneration++;
                if (_content != null)
                    Destroy(_content);
                _content = null;
                _activeAnchor = null;
                _hasActiveId = false;
                Debug.LogWarning(
                    "Anchor bị provider/remove; cần đặt lại.");
            }

            // Manager tự sửa Transform của anchor khi pose cập nhật.
            // Chỉ cần điều khiển trạng thái hiển thị của content.
            UpdateVisibility();
        }

        private void Update()
        {
            // Session state có thể đổi mà không có anchor update.
            UpdateVisibility();
        }

        private void UpdateVisibility()
        {
            bool tracked = _activeAnchor != null &&
                !_activeAnchor.pending &&
                _activeAnchor.trackingState ==
                    TrackingState.Tracking &&
                ARSession.state == ARSessionState.SessionTracking;

            if (_content != null &&
                _content.activeSelf != tracked)
                _content.SetActive(tracked);

            if (_trackingHint != null &&
                _trackingHint.activeSelf == tracked)
                _trackingHint.SetActive(!tracked);

            // Debug chỉ khi trạng thái đổi, không spam mỗi frame.
            if (tracked != _lastVisible)
            {
                _lastVisible = tracked;
                Debug.Log(tracked
                    ? "Anchor tracking: nội dung hiện."
                    : "Anchor chưa tracking: ẩn nội dung.");
            }
        }

        private void OnDisable()
        {
            if (_anchorManager != null)
                _anchorManager.trackablesChanged.RemoveListener(
                    OnAnchorsChanged);

            _requestGeneration++;
            ReleaseCurrentInternal();
        }
    }
}
```

### 5.1. Vì sao code không gán lại vị trí anchor mỗi frame?

`ARAnchorManager` tự cập nhật `Transform` của `ARAnchor` theo dữ liệu trackable. Với mô hình có `localPosition=(0;0,02;0)` và `localRotation=identity`:

\[
\mathbf{p}_{\text{content,world}}
= \mathbf{p}_{\text{anchor}}
+ \mathbf{R}_{\text{anchor}}\,
\mathbf{p}_{\text{offset}}
\]

trong ví dụ **không scale cha**. Khi provider sửa vị trí/hướng anchor, mô hình tự di chuyển tương ứng nhờ Transform parenting. Camera và người dùng thấy mô hình bám vị trí vật lý tốt hơn so với GameObject đặt độc lập.

**Không thực hiện:** `_activeAnchor.transform.position = desiredPose.position` sau mỗi `Update`; điều này giành quyền điều khiển với provider, tạo jitter và có thể phá kết quả relocalization.

### 5.2. Những lựa chọn lifecycle trong ví dụ

- `_busy` chặn double-click tạo nhiều request cùng lúc.
- `_requestGeneration` bảo đảm **request hoàn thành muộn** không hồi sinh nội dung khi view đã đóng/xóa. Nó **không phải CancellationToken của provider**, không hứa dừng tác vụ native đang chạy.
- Script chỉ giữ **một anchor đang active**. Sau khi anchor mới tạo thành công, nội dung cũ mới bị dọn, tránh phá mô hình đang dùng chỉ vì request thay vị trí thất bại.
- `OnDisable` được quy định là **đóng hẳn scope** của demo; nó dọn anchor. Trong game thật, một UI panel ẩn tạm thời **không nên disable controller này** nếu bạn muốn anchor tồn tại qua lúc panel ẩn.
- `Destroy(anchor.gameObject)` hủy anchor do script sở hữu và content child; `trackablesChanged.removed` có thể đến ở frame sau. Khi provider tự xóa anchor, code dùng **TrackableId** để dọn state, kể cả khi `item.Value` đã null.
- `_trackingHint` là một overlay ngoài anchor, báo người dùng chậm tay, tăng ánh sáng và quét lại; tránh hiển thị mô hình ở pose không đáng tin.

**Giới hạn thực hành:** Code dùng một center-screen plane raycast; nó không tự xử lý người dùng tap lên UI hay chọn nhiều object, cũng không kiểm soát tải Addressables cho prefab. Nếu prefab tải động, owner phải giữ handle đến khi anchor/content không dùng nữa và release riêng, không chỉ Destroy GameObject.

## 6. Theo dõi cập nhật pose: Added, Updated, Removed và pending

Anchor là **trackable**, không phải vật cố định bất biến. `ARAnchorManager.trackablesChanged` thông báo các trạng thái added/updated/removed; platform có thể sửa pose để duy trì liên kết với phòng thật.

| Tín hiệu | Ý nghĩa | Phản ứng đúng |
| --- | --- | --- |
| `TryAddAnchorAsync` trả thất bại | Provider không tạo được anchor tại pose hiện tại | Giữ nội dung cũ nếu có, hiển thị hướng dẫn thử lại |
| Anchor `pending == true` | Manager chưa báo added hoàn chỉnh | Chưa coi vị trí ổn định, chờ tracking |
| `changes.added` | Manager đã ghi nhận anchor mới | Kết nối state/trackable ID, kiểm tra tracking |
| `changes.updated` | Pose và/hoặc tracking state đổi | Đọc tracking state; **không ghi đè Transform của anchor** |
| `TrackingState.Tracking` | Trackable hiện được theo dõi bình thường | Hiển thị nội dung nếu session cũng Tracking |
| `TrackingState.Limited` | Chỉ có thông tin pose hạn chế/chất lượng yếu | Ẩn, giảm độ tin cậy hoặc cảnh báo theo thiết kế |
| `TrackingState.None` | Không theo dõi pose | Không khẳng định nội dung đang đúng vị trí |
| `changes.removed` | Anchor bị xóa hoặc provider loại vì không còn hợp lệ | Dọn view, cập nhật registry/ID, cho phép tạo lại |

**Quan trọng với AR Foundation 6:** `removed` chứa cặp **`KeyValuePair<TrackableId, ARAnchor>`**, không chỉ có `ARAnchor`. Khi script đã Destroy một anchor component, **Value có thể là null**, nhưng **Key** vẫn cho biết anchor nào bị xóa. Code dùng `item.Key` để so với `_activeId`. Dùng ví dụ AR Foundation 4/5 xử lý `anchorsChanged` cũ có thể làm sai luồng và bỏ sót removed.

### 6.1. Không phải mỗi frame đều có event updated

Anchor manager thường kiểm tra thay đổi mỗi frame, nhưng **không có bảo đảm một updated event xuất hiện trong mọi frame**. Nếu bạn cần cập nhật UI theo trạng thái tổng thể của ARSession, hãy đọc `ARSession.state` hoặc lắng nghe sự kiện session tương ứng. Ví dụ ở mục 5 polling nhẹ một cờ hiển thị trong `Update` để phản ánh trạng thái session ngay cả khi anchor chưa gửi update.

**Không ghi log hoặc tạo GC allocations theo mỗi pose event**. Chỉ ghi khi trạng thái đổi và thu mẫu có giới hạn khi profiling. Việc log pose liên tục có thể làm frame time xấu hơn, đặc biệt trên điện thoại.

### 6.2. Nâng cao: hiệu chỉnh chuyển đổi pose

Nếu người dùng muốn dịch mô hình **tương đối với anchor**, hãy chỉnh `content.transform.localPosition/localRotation`, không chỉnh anchor. Nếu muốn **dịch anchor vật lý sang vị trí khác**, hãy raycast pose mới, tạo anchor mới và chuyển nội dung khi anchor mới sẵn sàng; sau đó dọn anchor cũ.

Trong game có nhiều vật trang trí gần nhau (chẳng hạn ba tấm biển trên cùng bàn), có thể cho **một anchor với ba GameObject con** có offset riêng. Không tạo anchor cho mỗi chi tiết nhỏ chỉ vì nó có Transform khác nhau.

## 7. Mất tracking và relocalization: thông báo sao cho an toàn

Có **hai lớp trạng thái** cần kết hợp:

1. **`ARSession.state`:** toàn hệ AR có đang khởi tạo/tracking không?
2. **`ARAnchor.trackingState`:** anchor cụ thể có đang được theo dõi tốt không?

| Session | Anchor | Quyết định hiển thị đề xuất |
| --- | --- | --- |
| `SessionTracking` | `Tracking`, không pending | Hiển thị bình thường |
| `SessionTracking` | `Limited` | Ẩn nội dung/ghost với cảnh báo tùy sản phẩm |
| `SessionTracking` | `None` | Ẩn nội dung, hướng dẫn quét lại hoặc đặt lại |
| `SessionInitializing` | Bất kỳ | Hiện thông báo “Đang xác định không gian”, tránh đặt mới |
| `Unsupported` | Không có subsystem | Tắt workflow AR, hiển thị thông báo thiết bị không hỗ trợ |
| `SessionTracking` | Anchor đã `removed` | Xóa registry, đưa UI về trạng thái chưa đặt |

**Ví dụ mất tracking trong thực tế:**

- Người dùng xoay máy quá nhanh → tracking của session/anchor có thể giảm chất lượng.
- Camera bị che hoặc vào góc phòng ít chi tiết → không đủ feature points.
- Ánh sáng yếu/phản chiếu/lặp hoa văn → nhận diện không gian kém.
- Người dùng ra khỏi phòng rồi quay lại → provider có thể mất hoặc loại anchor.
- App vào nền rồi mở lại → camera/tracking cần tái khởi tạo và relocalize.

**Policy demo:** khi không đồng thời `SessionTracking` và `Tracking`, ẩn mesh con nhưng **không tự xóa anchor ngay**, cho provider cơ hội phục hồi. Khi anchor bị removed thật, mới dọn. Trong ứng dụng dạy học, UI nên hiển thị **“Di chuyển chậm, hướng camera vào vùng đã quét; đặt lại nếu vẫn không khôi phục”**, thay vì “mô hình ở đây chắc chắn” khi pose không đáng tin.

### 7.1. “Freeze at last pose” có thể gây hiểu lầm

Đóng băng mô hình ở world pose cuối cùng và vẫn cho nó hiện rõ khi tracking mất có thể khiến nội dung **trôi so với bàn thật** vì session/world mapping đã thay đổi. Với trò chơi giải trí, bạn có thể chọn một “ghost preview” để giữ liên tục thị giác, nhưng cần:

- Phân biệt **preview không đáng tin** với vật đã bám đúng anchor.
- Không dùng preview để xác nhận lựa chọn có rủi ro hoặc gây va chạm thực.
- Tránh snap/teleport bất ngờ; có thể fade sau khi tracking phục hồi nếu phù hợp với UX.
- Kiểm thử trên camera/thiết bị thật, không chỉ XR Simulation.

### 7.2. Reposition và timeout thuộc sản phẩm, không phải tính chất ARAnchor

Giả sử hiển thị hướng dẫn sau **2 giây** tracking Limited, và đề xuất nút **Đặt lại** sau **10 giây**: đây là **ngưỡng UX minh họa của ứng dụng**, **không phải giới hạn ARCore/ARKit**. Mỗi sản phẩm phải đo tần suất mất tracking và khung thời gian relocalization thực; không tự xoá anchor sau 1 giây Limited vì có thể gây hiện tượng “nhấp nháy đặt/xóa” liên tục.

## 8. Anchor đính vào plane hay anchor độc lập?

AR Foundation hỗ trợ hai cách phổ biến:

- **`TryAddAnchorAsync(Pose)`:** cố tạo một anchor tại pose world; cách tổng quát, phổ biến trên provider hỗ trợ anchor.
- **`AttachAnchor(ARPlane, Pose)`:** tạo anchor gắn với plane nếu provider hỗ trợ **trackable attachments**, cần kiểm tra `descriptor.supportsTrackableAttachments`.

Code dưới đây minh họa **nhánh lựa chọn** khi đã có `ARRaycastHit hit` và `ARPlaneManager planeManager`; nó **không được chạy đồng thời** với `TryAddAnchorAsync` của cùng lần Place:

```csharp
// Đoạn rời minh họa cho AR Foundation 6:
ARPlane plane = planeManager.GetPlane(hit.trackableId);
ARAnchor attached = null;

if (plane != null &&
    anchorManager.descriptor != null &&
    anchorManager.descriptor.supportsTrackableAttachments)
{
    attached = anchorManager.AttachAnchor(plane, hit.pose);
}

if (attached != null)
{
    // Theo dõi pending / trackingState rồi đặt content làm con.
    // Đừng lại tạo thêm một anchor qua TryAddAnchorAsync.
}
else
{
    // Fallback: gọi TryAddAnchorAsync(hit.pose) và kiểm tra result.
}
```

| Tình huống | Hướng hợp lý | Lý do |
| --- | --- | --- |
| Nội dung trên bàn, vẫn đang bật plane detection | Attach anchor vào plane nếu provider hỗ trợ | Plane tiếp tục được refine; anchor hỗ trợ duy trì pose |
| Không có plane mà chỉ có pose từ feature point | `TryAddAnchorAsync` tại pose | Không có `ARPlane` để Attach |
| Nội dung chỉ cần nằm trên plane đã khóa, plane detection không tiếp tục | Có thể parent trực tiếp vào plane nếu workflow cho phép | Tránh anchor không cần thiết, cần kiểm chứng stability |
| Hệ thống muốn duy trì vật khi marker ảnh rời camera | Tạo anchor từ pose của marker lúc tracking tốt | Không để nội dung phụ thuộc mãi vào image đang mất tracking |
| Nhiều vật gần nhau trên cùng bàn | Một anchor và nhiều child transforms | Giảm số anchor phải theo dõi |

**Không được phụ thuộc mù quáng vào attachment:** Một provider có thể không có plane attachment, hoặc tạo thất bại tại pose đã chọn. Vì thế cần fallback và UI lỗi. Khi plane bị removed, anchor attach có thể chịu quy tắc tracking riêng của provider; phải lắng nghe trạng thái **anchor**, không chỉ trạng thái plane.

## 9. Code 2 — thăm dò năng lực persistent anchor theo provider

Một **anchor trong phiên** không mặc định tồn tại sau khi đóng app hoặc gọi `ARSession.Reset()`. AR Foundation 6 có các API **lưu, tải, xóa và liệt kê persistent anchors** nhưng là **optional provider features**; chức năng nào có thật phải được xác nhận từ `ARAnchorManager.descriptor` và kiểm thử runtime.

Tạo `AnchorPersistenceProbe.cs` để in năng lực provider và **thử lưu anchor hiện tại chỉ khi được hỗ trợ**. Script không tự ghi ID ra ổ đĩa hoặc cloud, không tự tải lại sau restart.

```csharp
using System;
using UnityEngine;
using UnityEngine.XR.ARFoundation;
using UnityEngine.XR.ARSubsystems;

namespace MiniRunner.XRWorkshops
{
    public sealed class AnchorPersistenceProbe : MonoBehaviour
    {
        [SerializeField] private ARAnchorManager _anchorManager;
        [SerializeField] private ARAnchorPlacementController _placement;

        private SerializableGuid _lastSavedGuid;
        private bool _hasSavedGuid;
        private bool _saving;

        public void PrintCapabilities()
        {
            if (_anchorManager == null ||
                !_anchorManager.isActiveAndEnabled ||
                _anchorManager.descriptor == null)
            {
                Debug.LogWarning("Anchor subsystem chưa sẵn sàng.");
                return;
            }

            var d = _anchorManager.descriptor;
            Debug.Log(
                "[AR CAP] attach=" + d.supportsTrackableAttachments +
                " save=" + d.supportsSaveAnchor +
                " load=" + d.supportsLoadAnchor +
                " erase=" + d.supportsEraseAnchor +
                " list=" + d.supportsGetSavedAnchorIds +
                " cancel=" + d.supportsAsyncCancellation);
        }

        public async void TrySaveCurrent()
        {
            if (_saving || !isActiveAndEnabled ||
                _anchorManager == null || _placement == null ||
                _anchorManager.descriptor == null ||
                !_anchorManager.descriptor.supportsSaveAnchor)
            {
                Debug.LogWarning("Provider không hỗ trợ save hoặc chưa sẵn.");
                return;
            }

            ARAnchor anchor = _placement.CurrentAnchor;
            if (anchor == null || anchor.pending ||
                anchor.trackingState != TrackingState.Tracking)
            {
                Debug.LogWarning("Chỉ save anchor đang tracking.");
                return;
            }

            _saving = true;
            try
            {
                var result =
                    await _anchorManager.TrySaveAnchorAsync(anchor);

                if (this == null || !isActiveAndEnabled)
                    return;

                if (result.TryGetResult(out SerializableGuid guid))
                {
                    _lastSavedGuid = guid;
                    _hasSavedGuid = true;
                    Debug.Log(
                        "[AR] Saved anchor GUID in memory; " +
                        "chưa chứng minh load qua phiên.");
                }
                else
                {
                    Debug.LogWarning("Provider từ chối save anchor.");
                }
            }
            catch (Exception error)
            {
                if (this != null)
                    Debug.LogWarning(
                        "Save anchor error: " +
                        error.GetType().Name);
            }
            finally
            {
                if (this != null)
                    _saving = false;
            }
        }

        public void CheckLocalSavedState()
        {
            Debug.Log(_hasSavedGuid
                ? "Có GUID trong RAM session này, chưa lưu bền vững."
                : "Chưa có persistent GUID.");
        }
    }
}
```

### 9.1. Quy trình persistence thật sự nếu dự án cần

1. Runtime kiểm tra `supportsSaveAnchor` **và** `supportsLoadAnchor`. Một provider có thể hỗ trợ **save mà không hỗ trợ các thao tác quản lý khác**, hoặc chưa được plugin cung cấp.
2. Tạo anchor, đợi tracking tốt, gọi `TrySaveAnchorAsync(anchor)`; kiểm tra kết quả.
3. Lưu **`SerializableGuid` persistent** trả về trong một kho dữ liệu an toàn, cùng **content ID**, phiên bản dữ liệu và provider/platform. Đừng dùng `ARAnchor.trackableId` làm khóa qua phiên.
4. Trong phiên sau, mở đúng environment và session/provider, gọi `TryLoadAnchorAsync(guid)` nếu hỗ trợ; đợi kết quả và trạng thái tracking đáng tin cậy, sau đó mới instantiate nội dung vào anchor mới trả về.
5. Nếu load không thành công/relocalization chưa tốt: chỉ cho xem preview và **đặt lại**; không hiển thị nội dung ở một world pose cũ cố định rồi gọi đó là khôi phục.
6. Nếu cần xóa dữ liệu lưu, kiểm tra `supportsEraseAnchor` và gọi `TryEraseAnchorAsync(guid)` khi hỗ trợ. **Erase persistent storage** khác **remove anchor đang tracking trong session**; thường cần hai hành động riêng.
7. Khi content ID hết hạn, dọn cả **UI/prefab, anchor runtime, persistent record** theo policy bảo mật. Không giữ vị trí vật lý nhạy cảm không giới hạn.

Trong ví dụ code, `_lastSavedGuid` chỉ nằm trong RAM, **mất khi app tắt**. Lưu một GUID **không tương đương** với lưu trạng thái mô hình/quest hoặc bảo đảm map vật lý còn relocalize được. Cần thêm serialize/load GUID, version migration, error handling và tests theo provider. Không log persistent GUID hoặc dữ liệu bản đồ không gian vào telemetry người dùng khi chưa có quyền/nhu cầu.

## 10. Khác biệt nền tảng và giới hạn duy trì anchor

### 10.1. Tạo anchor trong một phiên là khả năng phổ biến; persistence thì không

| Nền tảng/provider | Anchor trong phiên | Có thể attach vào plane? | Lưu/tải qua phiên |
| --- | --- | --- | --- |
| **Android — ARCore XR Plug-in** | Có trên thiết bị hỗ trợ ARCore | Được hỗ trợ trong các phiên bản thông dụng | Phụ thuộc **phiên bản plugin**; bảng AR Foundation 6.1 và 6.6 có khác nhau |
| **iOS — ARKit XR Plug-in** | Có trên thiết bị ARKit được hỗ trợ | Được hỗ trợ trong các phiên bản thông dụng | Không mặc định có `TrySave/LoadAnchorAsync` trong bảng provider; ARKit `ARWorldMap` là workflow riêng |
| **Meta OpenXR** | Có theo plugin/thiết bị | Không mặc định hỗ trợ plane attachment | Một số phiên bản hỗ trợ persistent anchor theo provider |
| **Android XR / visionOS / HoloLens** | Phụ thuộc đúng provider và target | Phụ thuộc provider | Kiểm tra descriptor và release notes; không suy từ OS |
| **XR Simulation** | Dùng được để kiểm tra logic trong Editor theo gói hỗ trợ | Có thể mô phỏng một số tính năng | Không dùng chứng minh persistence/relocalization đời thực |

**Điểm dễ lỗi khi đọc tài liệu:** Bảng **AR Foundation 6.1** liệt kê **Meta OpenXR** có tính năng Save/Load, trong khi ARCore/ARKit không được đánh dấu ở API common provider thời điểm ấy. Bảng **AR Foundation 6.6 prerelease** liệt kê thêm Save/Load cho **ARCore** và một số provider mới. Vì vậy, câu “ARCore luôn có persistence” hoặc “ARCore không bao giờ có persistence” đều không chính xác cho mọi phiên bản. **Kiểm tra `descriptor.supportsSaveAnchor/LoadAnchor` trực tiếp trong build và lưu version package vào báo cáo.**

### 10.2. Local anchor, persistent anchor, cloud anchor và world map

| Loại | Tồn tại trong bao lâu? | Có chia sẻ sang thiết bị khác không? | Điều kiện |
| --- | --- | --- | --- |
| **Session/local anchor** | Trong phiên tracking, có thể bị platform remove | Không tự động | Thường không cần mạng sau khi AR session khởi tạo |
| **Persistent anchor qua API provider** | Có thể khôi phục ở phiên sau nếu provider hỗ trợ và relocalize được | **Không mặc định cross-platform** | Capability, storage, mapping môi trường, GUID |
| **ARCore Cloud Anchors** | Theo dịch vụ/TTL/quota cấu hình của Google | Có workflow chia sẻ trên thiết bị đủ điều kiện | ARCore Extensions, cloud service, mạng, auth/consent và chính sách riêng |
| **ARKit ARWorldMap** | Bản đồ không gian được lưu/khôi phục bằng ARKit workflow | Có khả năng chia sẻ theo API ARKit nhưng không chung định dạng ARCore | iOS/ARKit, lưu map, relocalization đủ chất lượng |

**Quan trọng:** `ARCore Extensions Cloud Anchors` là **dịch vụ/API ngoài** luồng `ARAnchorManager.TrySaveAnchorAsync` cơ bản; không thay thế hai API cho nhau mà không kiểm tra SDK, quyền truy cập, chi phí, giới hạn thời gian và dữ liệu không gian gửi lên mạng. `ARWorldMap` của ARKit cũng không phải một `SerializableGuid` có thể dùng trực tiếp trên ARCore.

Không đưa số **TTL, quota, số anchors tối đa** cố định vào yêu cầu sản phẩm nếu chưa đọc tài liệu nhà cung cấp của **phiên bản dịch vụ đang dùng**. Những con số này có thể thay đổi theo tài khoản, phiên bản SDK và chính sách cloud.

### 10.3. “Duy trì” không có nghĩa “bất biến mãi mãi”

Ngay cả khi anchor được provider theo dõi thành công:

- Pose có thể được **tinh chỉnh** theo môi trường.
- Tracking có thể xuống `Limited`/`None` khi mất feature hoặc ánh sáng.
- Platform có thể **remove** anchor đã mất hiệu lực, đặc biệt khi người dùng rời xa vùng tracking.
- `ARSession.Reset()`/đóng session/thoát ứng dụng có thể làm mất anchor đang sống; chỉ **persistent workflow thành công** mới có cơ hội khôi phục.
- Camera permission, OS lifecycle, thermal, tài nguyên hoặc phiên bản provider thay đổi có thể ảnh hưởng khả năng relocalize.

Do đó **không dùng anchor như một “tọa độ GPS trong nhà chính xác tuyệt đối”**. Với hệ thống đa người dùng hoặc ứng dụng cần chính xác cao, phải có workflow spatial localization và đánh giá độ chính xác bằng mốc vật lý riêng.

## 11. Giữ số lượng anchor vừa đủ và dọn đúng lúc

AR anchor tracking tiêu tốn tài nguyên cảm biến/tracking, đặc biệt khi có nhiều anchor gần nhau. Unity khuyến nghị **tránh tạo nhiều anchor trong phạm vi vài mét nếu một hierarchy chung đáp ứng được**, và **remove anchor khi không còn dùng**.

### 11.1. Ví dụ ngân sách để thử nghiệm

Trong Museum demo:

| Nhóm nội dung | Số GameObject hiển thị | Số anchor thiết kế | Lý do |
| --- | ---: | ---: | --- |
| Thành cổ trên bàn | 1 root + 12 chi tiết con | 1 | Cùng một không gian tương đối |
| 3 nhãn giải thích quanh thành cổ | 3 | **0 mới** | Dùng anchor thành cổ làm parent |
| 1 cổng ảo tại cửa cách xa bàn | 1 root | 1 | Vị trí vật lý khác |
| 20 spark VFX trang trí | Nhiều pooled effects | **0 mới** | Không tạo anchor per particle |
| **Tổng mô hình thử** | Nhiều GameObject | **2 anchors** | Ngân sách do app đặt, không phải giới hạn platform |

Nếu gắn **một anchor cho từng nhãn/VFX**, 23–35 anchors có thể tạo thêm công việc không có lợi. Đặt **app-side cap** (chẳng hạn tối đa 4 anchor trong lab) là một **quy tắc hiệu năng của dự án**, không phải giới hạn cứng của ARKit/ARCore. Số tối ưu cần đo trên thiết bị mục tiêu.

### 11.2. Vòng đời owner

```text
User chọn điểm đặt
   └── TryAddAnchorAsync
       ├── Failed: không tạo child, giữ UI rõ lỗi
       └── Success: owner giữ ARAnchor
           └── Instantiate content parented to anchor
               ├── Tracking: hiện
               ├── Limited/None: ẩn/cảnh báo
               ├── Updated pose: content tự theo Transform
               └── Removed/Remove button:
                   ├── dọn content/physics/audio/VFX
                   ├── Destroy anchor GameObject / TryRemoveAnchor
                   └── cập nhật registry và UI
```

**Khi content dùng Addressables:** `Destroy(content)` không tự `Release` mọi handle prefab/bundle mà owner đã nắm; phải kết thúc **hợp đồng tải và ownership** theo đúng API. Pool inactive có thể vẫn giữ textures/materials. Không dùng `OnDisable` của một mesh child để tự remove anchor nếu child chỉ bị tắt tạm do Limited.

### 11.3. Di chuyển nội dung đang được anchor

Nếu người dùng kéo mô hình từ bàn A sang bàn B:

1. Đọc pose mới bằng raycast.
2. Tạo **anchor mới** tại vị trí mới; giữ nội dung cũ trong lúc đang tạo.
3. Khi anchor mới theo dõi hợp lệ, **reparent hoặc instantiate model mới làm con anchor mới**, đặt local transform đúng.
4. Hủy anchor cũ sau khi chuyển nội dung thành công.
5. Nếu tạo anchor mới thất bại, **không tự phá bản đang đúng** và không tái tạo liên tục ở mỗi frame.

Đối với đối tượng thay đổi vị trí **mỗi frame** (ví dụ viên đạn, joystick marker hoặc icon HUD), thường không cần anchor riêng. Chỉ anchor những nội dung cần bám **một vị trí vật lý tương đối ổn định**.

## 12. Quan sát, đo pose và hiệu năng trên thiết bị XR thật

### 12.1. Ba loại bằng chứng

| Công cụ/bằng chứng | Cho biết | Không chứng minh |
| --- | --- | --- |
| **AR Foundation trackablesChanged + trackingState** | Anchor added/updated/removed, chất lượng tracking được provider báo | Sai số vị trí vật lý tuyệt đối bằng cm |
| **Video thiết bị với mốc bàn thật** | Nội dung có bám ổn khi đi quanh, mất tracking/khôi phục | Độ chính xác chuẩn nếu camera không được hiệu chuẩn |
| **Unity Profiler + frame timing/Memory Profiler** | CPU/GPU cost, GC, memory và các spike | Tính bền vững của anchor qua session nếu chưa kiểm tra save/load |

Ghi **Build ID, Unity/AR Foundation/provider version, model/OS/GPU, AR session state, TrackingState, số anchor sống, số content children, điều kiện ánh sáng và khoảng cách camera**. Đừng ghi video phòng riêng hoặc bản đồ không gian người dùng thật lên cloud khi chưa được phép.

### 12.2. Chênh lệch pose và sai lệch vật lý

Một phép thử đơn giản:

1. Đánh dấu bằng giấy một vị trí trên bàn và đặt mô hình đúng giữa mốc.
2. Đi vòng quanh bàn ở các góc khác nhau, mỗi lần giữ camera đứng yên vài giây.
3. Ghi video và **quan sát vị trí mô hình so với dấu giấy**, không chỉ đọc `transform.position`.
4. Tạm hướng camera khỏi bàn rồi quay lại, chờ tracking hồi phục.
5. Ghi có/không hiện tượng jump, thời gian Limited/None và có cần đặt lại.

Nếu muốn đo **sai số cm**, cần một mốc hiệu chuẩn và quy trình đo ảnh/3D đáng tin cậy. Một toạ độ Unity thay đổi 5 cm không tương đương sai số vật lý 5 cm; provider có thể tái định nghĩa origin.

### 12.3. Thời gian khung hình

Mục tiêu trải nghiệm XR thường cần frame pacing ổn định để giảm khó chịu thị giác, nhưng **ngưỡng FPS phụ thuộc thiết bị/ứng dụng**. Ví dụ giả định thiết bị target 60 FPS:

\[
T_{\text{budget}} = 1000/60 \approx 16{,}67\text{ ms/frame}.
\]

Nếu GPU frame time tăng từ **12,0 ms** lên **18,5 ms** khi số anchor từ 2 tăng lên 30, đây là **một tương quan cần điều tra**, không chứng minh riêng anchor gây ra GPU cost. Tăng số child mesh/shadow/particles cũng có thể làm GPU chậm. Thử **thay số anchor trong khi giữ nguyên số model/draw calls** để tách tác động tracking/subsystem.

### 12.4. Không log pose mọi frame

Để thu trạng thái, chỉ log khi chuyển `Tracking → Limited → Tracking` hoặc anchor removed; nếu cần sample pose, thu trong ring buffer có giới hạn và chỉ xuất sau lúc đo. Log mỗi frame qua `Debug.Log` có thể tạo GC, ảnh hưởng timing, và làm “mất lỗi” hoặc tạo lỗi mới trong Development Build.

## 13. Lab MiniRunner AR Museum: một anchor, ba mô hình con

**Đề bài:** Người dùng quét bàn, đặt một mô hình thành cổ với **3 nhãn thông tin** và một hiệu ứng glow trang trí. Khi đi vòng quanh hoặc quay camera ra xa, nội dung phải bám vị trí và phản ứng rõ ràng với `TrackingState`. Khi nhấn Remove, mọi nội dung biến mất và anchor được dọn. Nếu device không hỗ trợ persistent anchor, app phải có fallback minh bạch.

**Thông số thực hành (không phải giới hạn platform):**

| Thuộc tính | Giá trị lab | Mục đích |
| --- | --- | --- |
| Mô hình thành cổ | cao ~0,30 m | Đủ nhỏ để đặt trên bàn |
| Local offset mô hình | (0; 0,02; 0) m | Tránh mesh cắt vào mặt bàn |
| Nhãn bên trái/phải/trước | offset theo prefab | Cùng cha anchor |
| Số anchor cho mô hình + 3 nhãn | 1 | Không tạo anchor per child |
| App-side anchor cap | 4 | Giới hạn chủ động của bài thử |
| Thời gian quan sát tracking yếu | 10 s | Một chuỗi kiểm thử, không tự remove sau 10 s |
| Số vòng đặt/xóa | 10 | Tìm leak/trạng thái stale |

### 13.1. Quy trình thực hành

1. Cài AR Foundation và provider cho Android/iOS, tạo `AR Session` + `XR Origin (AR)`, bật plane detection và raycast.
2. Tạo prefab mô hình chứa **thành cổ + 3 nhãn** làm children, **không có ARAnchor**; nếu dùng audio/VFX, chúng cũng thuộc prefab hoặc owner trình bày.
3. Gắn `ARAnchorPlacementController` vào GameObject controller, gán ARRaycastManager, ARAnchorManager, AR Camera, prefab mô hình và TrackingHint ngoài anchor.
4. Nối nút `Place` tới `PlaceAtScreenCenter()`, nút `Remove` tới `RemoveCurrent()`.
5. Chạy build trên thiết bị, chờ `ARSessionState.SessionTracking`, đưa tâm màn hình lên mặt bàn đã nhận diện rồi bấm Place.
6. Xác minh **một** anchor GameObject mới và prefab child dưới anchor; không có thêm ARAnchor cho ba nhãn.
7. Di chuyển quanh bàn, che camera/hướng sang tường ít texture rồi quay lại. Ghi timeline `Tracking/Limited/None` và việc mô hình ẩn/hiện.
8. Bấm Place hai lần nhanh, bấm Remove trong lúc request còn pending; xác minh không có mô hình trễ xuất hiện.
9. Nhấn Remove sau khi đã đặt, lặp **10 vòng**, đo số anchor sống, memory và CPU frame time.
10. Chạy `AnchorPersistenceProbe.PrintCapabilities()`; chỉ thử Save khi `supportsSaveAnchor` và tracking tốt. Ghi kết quả nhưng **không tuyên bố đã persistent** cho tới khi có phép thử đóng/mở app + TryLoadAnchorAsync.

### 13.2. Ma trận 18 ca kiểm thử

| Ca | Điều kiện | Kết quả cần xác minh |
| --- | --- | --- |
| A | ARSession chưa `SessionTracking`, nhấn Place | Bị từ chối an toàn, UI hướng dẫn quét môi trường |
| B | Không có plane tại tâm màn | Không tạo anchor tại pose ngẫu nhiên |
| C | Raycast có plane, provider trả thành công | Tạo đúng 1 ARAnchor, model là child |
| D | Provider báo tạo anchor thất bại | Không còn ghost content; có lỗi rõ ràng |
| E | Bấm Place hai lần liên tiếp | Không đồng thời 2 request tạo anchor ngoài policy |
| F | Bấm Remove khi `TryAddAnchorAsync` chưa xong | Kết quả muộn được dọn, không tự hồi sinh |
| G | Đi vòng quanh bàn khi tracking tốt | Child đi theo pose anchor, không update anchor bằng script |
| H | Provider refine pose/rotation | Nội dung giữ local offset, không tách khỏi anchor |
| I | Anchor `pending` | Không coi là tracking sẵn sàng |
| J | Anchor chuyển `Tracking → Limited` | Ẩn/cảnh báo, không tự xoá và tạo lại liên tục |
| K | Session chuyển `SessionTracking → SessionInitializing` | Nội dung không được trình bày như pose còn chính xác |
| L | Tracking trở lại tốt | Nội dung hiện lại ở pose do provider quyết định |
| M | Provider `removed` anchor, Value null | Dọn theo `TrackableId`, không NullReferenceException |
| N | Người dùng nhấn Remove sau khi đặt | Hủy content và anchor, registry về trống |
| O | Ba nhãn + mô hình chung parent | Chỉ 1 anchor, offsets đúng |
| P | Platform không hỗ trợ plane attachment | Fallback `TryAddAnchorAsync` thay vì gọi Attach vô điều kiện |
| Q | Platform `supportsSaveAnchor=false` | Nút Save disabled/hiển thị không hỗ trợ |
| R | Đóng/restart app rồi thử khôi phục | Chỉ đạt nếu provider lưu/tải thực sự hỗ trợ và relocalize thành công |

### 13.3. Tiêu chí hoàn thành

- Một thao tác Place thành công có **đúng một anchor đang sở hữu nội dung** theo policy lab.
- Model và các nhãn **không bị tách khỏi parent** khi pose được cập nhật.
- Limited/None/session loss không làm app crash hoặc tự hiển thị vật ở vị trí sai với mức tin cậy cao.
- Đặt/Xóa 10 lần không còn content/anchor của những vòng trước.
- Không có double click/race khiến kết quả async của một view đã đóng được hiển thị.
- Capability probe và báo cáo **không khẳng định persistent** nếu chưa có quy trình save/load qua session trên đúng provider.
- Test trên **thiết bị thật**, ghi những hạn chế của XR Simulation và build platform.

## 14. Bài tập định lượng và xử lý tình huống

### Đề bài

1. Một anchor có **1 mô hình chính và 3 nhãn**. Nếu mỗi nhãn đều tạo anchor riêng, tổng sẽ là bao nhiêu? Thiết kế nào nên ưu tiên khi mọi thứ nằm trong cùng một bố cục bàn?
2. Anchor đổi world position từ `(1,00;0,75;2,00)` sang `(1,03;0,75;1,96)`. Tính độ lớn dịch chuyển theo hiệu tọa độ. Có được kết luận model lệch đúng bằng khoảng cách này trên bàn thật không?
3. Một content child có local offset `(0;0,02;0)` m, không scale cha, anchor quay một góc bất kỳ. Offset world tính theo phép toán nào? Vì sao không nên đơn giản cộng local offset mà bỏ qua rotation?
4. Một app có **2 anchors**, **30 child meshes**; bản thử sau có **30 anchors**, vẫn **30 meshes**. Bạn cần cố định những gì để đánh giá chi phí anchor tracking?
5. `ARSession` đang `SessionTracking` nhưng một anchor riêng có `TrackingState.Limited`. Nội dung gắn anchor có nên hiển thị như chắc chắn chính xác không? Tại sao?
6. Người dùng bấm Place rồi nhấn Remove trước khi `TryAddAnchorAsync` trả về. Vì sao cờ `_busy` chưa đủ và cần **generation token**?
7. Hai phiên app trên cùng thiết bị có `ARAnchor.trackableId` khác nhau. Bạn có thể dùng trackableId cũ làm khóa khôi phục không? Cần dùng gì nếu provider hỗ trợ?
8. Tài liệu AR Foundation 6.1 ghi provider X không hỗ trợ Save/Load, nhưng plugin 6.6 có thể hỗ trợ thêm. Ứng dụng nên chọn logic dựa vào tên nền tảng hay `descriptor.supportsSaveAnchor/supportsLoadAnchor`?
9. Mục tiêu **60 FPS** có frame budget bao nhiêu ms? Một frame **22 ms** vượt budget bao nhiêu? Vì sao không thể quy toàn bộ phần vượt cho anchor nếu GPU có hiệu ứng glow?

### Tự đối chiếu

- **1:** Nếu mỗi child có anchor riêng sẽ là **4 anchors** (mô hình + 3 nhãn), trong khi một bố cục chung thường nên dùng **1 anchor + 4 GameObject nội dung** làm con/nhánh.
- **2:** `sqrt(0,03²+(-0,04)²)=0,05 m = 5 cm`. **Không** được xem đây là sai số bám bàn thật, vì session mapping/XR Origin có thể đổi.
- **3:** `p_world = p_anchor + R_anchor × p_local` khi cha không scale. Rotation đổi hướng local offset, nên cộng thẳng vector chỉ đúng trong trường hợp rotation phù hợp.
- **4:** Giữ cùng thiết bị, camera, environment, content meshes/materials, lighting, quality, độ phân giải, thao tác và AR provider version; so CPU/GPU frame time, memory và tracking reliability.
- **5:** **Không.** Session tốt không đảm bảo mọi anchor riêng tracking tốt. Có thể ẩn/ghost với cảnh báo và chờ hồi phục.
- **6:** `_busy` chỉ chặn request thứ hai, nhưng không phân biệt **result của request cũ** đã hết quyền dùng. `_requestGeneration` đánh dấu phiên logic hiện tại và dọn anchor kết quả muộn.
- **7:** **Không.** `TrackableId` chỉ thuộc lifetime/session hiện tại. Khi API provider hỗ trợ, dùng **persistent `SerializableGuid`** trả về từ Save và TryLoad trong session sau; còn phải relocalize thành công.
- **8:** Dùng **descriptor runtime + tài liệu đúng phiên bản/plugin**, đồng thời có fallback nếu không được hỗ trợ hoặc runtime API thất bại.
- **9:** `1000/60 ≈ 16,67 ms`. Frame `22 ms` vượt khoảng **5,33 ms**. CPU tracking, rendering, VFX và công việc khác cùng đóng góp; cần Profiler xác định bottleneck.

## 15. Lỗi thường gặp, checklist và tài liệu chính thức

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
| --- | --- | --- |
| Mô hình đứng yên trong Unity world, không bám bàn | Instantiate trực tiếp từ hit pose, không parent vào trackable/anchor | Tạo anchor thành công rồi parent content |
| Cập nhật Transform anchor liên tục gây jitter | Script cạnh tranh với provider | Để `ARAnchorManager` cập nhật pose |
| Gắn prefab rồi anchor tạo thất bại | Gắn content trước khi request thành công | Chờ `TryAddAnchorAsync` result và kiểm tra trạng thái |
| Model lớn/nhỏ bất thường | Scale XR Origin/mesh/prefab sai | Giữ tỷ lệ không gian đúng và scale prefab nội dung |
| Nội dung nhảy sau khi mất tracking | Giữ world pose cố định hoặc hiển thị ở trạng thái Limited | Parent vào anchor và đưa UX báo chất lượng tracking |
| Anchor Limited nhưng UI vẫn báo “ổn” | Chỉ kiểm tra `ARSession.state` | Kết hợp cả anchor trackingState và pending |
| Mất nội dung khi quay camera ra khỏi bàn | Anchor bị removed hoặc policy tự xoá quá sớm | Log trackablesChanged, phân biệt Limited với Removed |
| `removed.Value` null gây exception | Dựa vào GameObject đã Destroy | So `removed.Key` với `TrackableId` đã cache |
| Bấm 2 lần đặt tạo hai mô hình | Không khóa request async | Cờ `_busy`, generation, giới hạn anchor count |
| Bấm Remove rồi mô hình xuất hiện lại | Kết quả tạo anchor tới muộn | Vô hiệu hóa generation và dọn kết quả |
| Bật AttachAnchor rồi Android/iOS nào đó không chạy | Không kiểm tra `supportsTrackableAttachments` | Guard capability + fallback |
| Đóng app mất anchor | Session anchor không tự persistent | Dùng provider persistence nếu hỗ trợ, xử lý relocalize |
| Có GUID save nhưng restart không load | Chưa persist GUID, provider không hỗ trợ load hoặc môi trường không match | Lưu ID/metadata, test TryLoadAnchorAsync đúng session |
| ARCore Cloud Anchor bị nhầm với local Save | Trộn ARCore Extensions và AR Foundation API | Xác định SDK/dịch vụ, auth/TTL/quota riêng |
| Có 30 anchors nhưng không nhanh hơn 2 anchors | Anchor tracking tạo overhead, test chưa công bằng | Group objects, đo profiler và giữ workload tương đương |
| Editor XR Simulation ổn, device drift | Simulation không mô phỏng đầy đủ camera/độ sáng/relocalization | Test ARCore/ARKit trên thiết bị thật |

**Checklist trước khi bàn giao workshop:** Có bản build chạy trên thiết bị thật; XR Origin/AR Session/providers thiết lập đúng; pose lấy từ raycast hợp lệ; mô hình là child của anchor; không viết world pose của anchor từ gameplay; tracking state và removed được xử lý; request async muộn được dọn; số anchor có giới hạn; quyền riêng tư của thông tin không gian được bảo vệ; capability persistent được kiểm tra theo **provider/phiên bản**; và kết quả có video/log/profiler đủ tái hiện.

### Tài liệu chính thức để đối chiếu

- [Unity AR Foundation 6 — Introduction to anchors](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/manual/features/anchors/introduction.html)
- [Unity AR Foundation 6 — AR Anchor Manager component](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/manual/features/anchors/aranchormanager.html)
- [Unity AR Foundation 6 — ARAnchor life cycle và trackingState](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/manual/features/anchors/aranchor.html)
- [Unity AR Foundation 6 — ARAnchorManager scripting API](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/api/UnityEngine.XR.ARFoundation.ARAnchorManager.html)
- [Unity AR Foundation 6 — ARTrackablesChangedEventArgs](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/api/UnityEngine.XR.ARFoundation.ARTrackablesChangedEventArgs-1.html)
- [Unity AR Foundation 6 — Anchor platform support (6.1)](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/manual/features/anchors/platform-support.html)
- [Unity AR Foundation — Anchor platform support (6.6, phiên bản preview)](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.6/manual/features/anchors/platform-support.html)
- [Unity AR Foundation 6 — Persistent anchors](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/manual/features/anchors/persistent-anchors.html)
- [Unity AR Foundation 6 — ARSessionState](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/api/UnityEngine.XR.ARFoundation.ARSessionState.html)
- [Unity AR Foundation 6 — Install providers](https://docs.unity.cn/Packages/com.unity.xr.arfoundation@6.1/manual/project-setup/install-arfoundation.html)
- [Apple ARKit — Saving and loading world data](https://developer.apple.com/documentation/arkit/saving-and-loading-world-data)
