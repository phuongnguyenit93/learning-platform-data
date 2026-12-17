Câu 1: Cách tải scene nào giữ scene cũ đồng thời nạp thêm scene mới trong Unity?
A. LoadSceneMode.Single
B. LoadSceneMode.Additive
C. SceneManager.SetActiveScene
D. SceneManager.UnloadSceneAsync
Đáp án đúng: B

Câu 2: Object chứa nhạc nền cần tồn tại sau khi chuyển scene. API nào phù hợp?
A. SceneManager.LoadScene
B. GameObject.Instantiate
C. SceneManager.SetActiveScene
D. Object.DontDestroyOnLoad
Đáp án đúng: D

Câu 3: Scene tải được trong Editor nhưng không có trong build. Thiết lập nào cần rà soát?
A. Danh sách prefab trong cửa sổ Project
B. Danh sách Collision Layers trong Physics
C. Danh sách Scenes trong Build Profiles
D. Danh sách Component trên Camera chính
Đáp án đúng: C

Câu 4: Object cha di chuyển, con có localPosition không đổi. Thuộc tính nào phản ánh vị trí thế giới mới?
A. Transform.position
B. Transform.localScale
C. Transform.localPosition
D. Transform.localRotation
Đáp án đúng: A

Câu 5: Muốn sinh một viên đạn từ prefab trong runtime, thao tác nào phù hợp?
A. Apply một prefab override
B. Unpack một prefab instance
C. Instantiate một prefab
D. Save một prefab asset
Đáp án đúng: C

Câu 6: Sửa speed ở instance prefab nhưng chưa Apply lên asset nguồn. Thay đổi được giữ ở đâu?
A. Asset prefab nguồn trong Project
B. Mọi instance khác trong scene
C. Override trên instance đang dùng
D. Prefab Variant của toàn bộ scene
Đáp án đúng: C

Câu 7: Nhiều loại kẻ địch chia sẻ prefab gốc nhưng có thông số riêng. Kiểu asset nào phù hợp?
A. Prefab Instance
B. Prefab Stage
C. Prefab Unpack
D. Prefab Variant
Đáp án đúng: D

Câu 8: Game tạo và hủy hàng trăm viên đạn mỗi giây, gây giật do cấp phát. Cách tổ chức nào phù hợp?
A. Scene Reload
B. Object Pool
C. Prefab Unpack
D. Sprite Atlas
Đáp án đúng: B

Câu 9: Với các object đang active khi scene khởi tạo, callback nào chạy trước Start?
A. MonoBehaviour.OnGUI
B. MonoBehaviour.Update
C. MonoBehaviour.Awake
D. MonoBehaviour.LateUpdate
Đáp án đúng: C

Câu 10: Component bị tắt rồi bật lại trong scene. Callback nào phù hợp để nhận sự kiện bật lại?
A. MonoBehaviour.OnDisable
B. MonoBehaviour.OnDestroy
C. MonoBehaviour.OnEnable
D. MonoBehaviour.OnValidate
Đáp án đúng: C

Câu 11: Trong Update, nhân vận tốc theo giây với biến nào để dịch chuyển theo thời gian thực?
A. Time.fixedDeltaTime
B. Time.deltaTime
C. Time.frameCount
D. Time.timeScale
Đáp án đúng: B

Câu 12: Rigidbody động cần nhận lực theo nhịp vật lý ổn định, không theo FPS. Callback nào phù hợp?
A. Nhịp LateUpdate của camera
B. Nhịp OnGUI của giao diện
C. Nhịp FixedUpdate của vật lý
D. Nhịp Update theo khung render
Đáp án đúng: C

Câu 13: Camera bám nhân vật sau khi script của nhân vật đã Update. Callback nào thường phù hợp?
A. MonoBehaviour.FixedUpdate
B. MonoBehaviour.OnEnable
C. MonoBehaviour.LateUpdate
D. MonoBehaviour.OnDestroy
Đáp án đúng: C

Câu 14: Một trường private cần chỉnh trong Inspector mà không đổi thành public. Attribute nào cần dùng?
A. SerializeField
B. NonSerialized
C. HideInInspector
D. ContextMenu
Đáp án đúng: A

Câu 15: Dữ liệu cấu hình được chia sẻ bởi nhiều prefab và lưu thành asset. Loại Unity nào phù hợp?
A. MonoBehaviour Instance
B. Animator Controller
C. Rigidbody Component
D. ScriptableObject Asset
Đáp án đúng: D

Câu 16: GetComponent không tìm thấy Collider trên GameObject. Kết quả thông thường nào đúng?
A. Tạo một Collider mới
B. Tìm Collider của scene
C. Tạo một Prefab mới
D. Trả về giá trị null
Đáp án đúng: D

Câu 17: Rigidbody2D va chạm với Collider2D và cần callback tiếp xúc. Callback nào phù hợp?
A. OnCollisionEnter()
B. OnCollisionEnter2D()
C. OnTriggerEnter2D()
D. OnTriggerEnter()
Đáp án đúng: B

Câu 18: Vùng nhặt đồ có Collider Is Trigger trong vật lý 3D. Callback nào nhận lúc bắt đầu đi vào?
A. OnTriggerEnter()
B. OnCollisionEnter()
C. OnTriggerStay()
D. OnCollisionExit()
Đáp án đúng: A

Câu 19: Hai Collider 3D không phải trigger bắt đầu chạm nhau. Callback nào phù hợp?
A. OnCollisionExit()
B. OnTriggerEnter()
C. OnCollisionEnter()
D. OnTriggerExit()
Đáp án đúng: C

Câu 20: Raycast của súng cần bỏ qua layer trang trí và chỉ xét kẻ địch. Tham số nào phù hợp?
A. Sorting Layer của Renderer
B. Culling Mask của Camera
C. Order in Layer của Sprite
D. LayerMask của truy vấn Physics
Đáp án đúng: D

Câu 21: Hai nhóm vật thể cần hiện trên màn nhưng không va chạm với nhau. Thiết lập nào phù hợp?
A. Physics Layer Collision Matrix
B. Sprite Sorting Layer Override
C. Canvas UI Sorting Order
D. Camera Depth Texture Mode
Đáp án đúng: A

Câu 22: Rigidbody bị giật hình khi render nhanh hơn bước vật lý. Thuộc tính nào thường hỗ trợ?
A. Rigidbody.constraints
B. Rigidbody.isKinematic
C. Rigidbody.angularDrag
D. Rigidbody.interpolation
Đáp án đúng: D

Câu 23: Rigidbody động vẫn tương tác vật lý nhưng không bị trọng trường kéo. Thuộc tính nào cần xem?
A. Rigidbody.isKinematic
B. Rigidbody.useGravity
C. Rigidbody.mass
D. Rigidbody.drag
Đáp án đúng: B

Câu 24: Bóng 3D nảy hoặc trượt sai trên mặt sàn. Asset nào cần xem trong hệ vật lý?
A. Material màu của MeshRenderer
B. Physic Material trên Collider
C. Animator Controller của bóng
D. Sprite Atlas trên Renderer
Đáp án đúng: B

Câu 25: Hai sprite cùng độ sâu nhưng cần xếp thứ tự hiển thị riêng. Thuộc tính nào dùng?
A. SpriteRenderer.sortingOrder
B. SpriteRenderer.flipX
C. SpriteRenderer.color
D. SpriteRenderer.sprite
Đáp án đúng: A

Câu 26: HUD phải vẽ phủ màn hình không phụ thuộc camera thế giới. Canvas Mode nào phù hợp?
A. Screen Space - Camera
B. Screen Space - Overlay
C. World Space - Canvas
D. Camera Target Texture
Đáp án đúng: B

Câu 27: Nút UI cần bám mép phải khi thay độ phân giải màn hình. Thuộc tính nào quan trọng?
A. RectTransform Pivot
B. RectTransform Rotation
C. RectTransform Anchors
D. RectTransform Scale
Đáp án đúng: C

Câu 28: HUD cần co giãn từ độ phân giải thiết kế tới nhiều màn hình. Thiết lập nào phù hợp?
A. Canvas - Override Sorting Enabled
B. Canvas Scaler - Scale With Screen Size
C. RectTransform - Child Alignment
D. Camera - Orthographic Projection
Đáp án đúng: B

Câu 29: Nhiều sprite cùng dùng được gom vào một texture để giảm đổi texture khi render. Asset nào phù hợp?
A. Render Texture Asset
B. Texture Array Asset
C. Sprite Atlas Asset
D. Animation Clip Asset
Đáp án đúng: C

Câu 30: Animator chuyển Idle sang Run khi speed đạt ngưỡng. Điều kiện thường dùng dữ liệu nào?
A. Animator Parameter
B. Animator Avatar Mask
C. Animator Layer Index
D. Animator Controller Tag
Đáp án đúng: A

Câu 31: Clip đi bộ đã chứa thông tin dịch chuyển của nhân vật. Tính năng nào áp chuyển động này?
A. Animator Culling Mode
B. Animator Update Mode
C. Animator Write Defaults
D. Animator Root Motion
Đáp án đúng: D

Câu 32: Component nào phát AudioClip từ vị trí nguồn trong thế giới Unity?
A. AudioListener Component
B. AudioMixer Group Asset
C. AudioReverbZone Component
D. AudioSource Component
Đáp án đúng: D

Câu 33: Tiếng bước chân cần suy giảm âm theo khoảng cách trong không gian 3D. Thuộc tính nào liên quan?
A. AudioSource Spatial Blend
B. AudioSource Bypass Effects
C. AudioSource Play On Awake
D. AudioSource Ignore Listener Pause
Đáp án đúng: A

Câu 34: Muốn chỉnh riêng âm lượng nhóm nhạc và nhóm hiệu ứng trong menu. Cấu trúc nào phù hợp?
A. AudioMixer Groups
B. AudioSource Priorities
C. AudioClip Load Types
D. AudioListener Volumes
Đáp án đúng: A

Câu 35: Unity cảnh báo có nhiều bộ nghe âm thanh hoạt động cùng lúc. Cấu hình nào phù hợp?
A. Một AudioListener cho mỗi AudioSource
B. Hai AudioListener cho mỗi Camera
C. Một AudioListener cho mỗi AudioClip
D. Một AudioListener active cùng lúc
Đáp án đúng: D

Câu 36: Asset tải với Addressables.LoadAssetAsync không còn dùng sau màn chơi. API nào phù hợp?
A. Addressables.Release
B. Addressables.InstantiateAsync
C. Addressables.LoadAssetAsync
D. Addressables.LoadSceneAsync
Đáp án đúng: A

Câu 37: Scene lớn cần tải bất đồng bộ và theo dõi tiến độ tải. API nào phù hợp?
A. SceneManager.GetActiveScene
B. SceneManager.LoadSceneAsync
C. SceneManager.SetActiveScene
D. SceneManager.UnloadSceneAsync
Đáp án đúng: B

Câu 38: Texture lớn trên thiết bị di động làm GPU memory tăng cao. Hạng mục nào nên tối ưu?
A. Thứ tự callback trong MonoBehaviour
B. Mức ưu tiên Physics Layer của scene
C. Kích thước và định dạng nén texture
D. Tần số FixedUpdate của Rigidbody
Đáp án đúng: C

Câu 39: Truy cập Renderer.material trên nhiều vật thể làm tăng số material instance. Nguyên nhân nào phù hợp?
A. Material có thể tạo bản sao riêng
B. Material tự bật static batching
C. Material tự thêm collider mới
D. Material tự gộp nhiều texture
Đáp án đúng: A

Câu 40: UI có nhiều panel trong suốt xếp chồng, GPU mất nhiều thời gian tô pixel. Hiện tượng nào phù hợp?
A. Collision của những panel UI
B. Overdraw của các lớp trong suốt
C. Occlusion Culling của camera 3D
D. Audio Clipping của nguồn âm
Đáp án đúng: B

Câu 41: Nhiều script AI khiến CPU bận còn GPU vẫn rảnh. Nên xem phần nào trong Unity Profiler?
A. GPU Usage theo từng draw call
B. Audio Usage của các AudioClip
C. Physics 2D Queries của Collider
D. CPU Usage theo từng khung hình
Đáp án đúng: D

Câu 42: Script liên tục tạo list mới trong Update gây giật theo chu kỳ. Dấu hiệu nào cần xem?
A. GC Alloc và Garbage Collection
B. Physics Layer và Collision Matrix
C. Sprite Order và Sorting Layer
D. Audio Mixer và Output Sample Rate
Đáp án đúng: A

Câu 43: Mục tiêu ổn định 60 FPS có ngân sách thời gian mỗi khung khoảng bao nhiêu?
A. 33,3 mili giây mỗi khung hình
B. 60,0 mili giây mỗi khung hình
C. 100 mili giây mỗi khung hình
D. 16,7 mili giây mỗi khung hình
Đáp án đúng: D

Câu 44: Game mượt trong Editor nhưng giật trên thiết bị Android cụ thể. Cách đo nào phù hợp?
A. Profile Editor Game View trên máy dev
B. Profile Development Build trên máy thật
C. Profile Scene View với Gizmos bật
D. Profile Asset Import khi mở Project
Đáp án đúng: B
