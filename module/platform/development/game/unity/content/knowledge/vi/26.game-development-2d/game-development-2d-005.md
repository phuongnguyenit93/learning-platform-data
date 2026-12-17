# Thiết kế animation theo sprite hoặc bộ xương 2D

Một nhân vật 2D trong Unity có thể chuyển động bằng **chuỗi ảnh sprite** (*frame-by-frame animation*) hoặc bằng **bộ xương 2D** (*2D skeletal animation/rigging*) điều khiển các phần hình được gắn với xương. Cả hai cách đều có thể sử dụng `Animator`, `AnimationClip`, `GameObject` và C#, nhưng khác đáng kể về cách làm asset, khả năng tái sử dụng, biến dạng hình và chi phí CPU/GPU/bộ nhớ.

Ví dụ, một nhân vật pixel-art với 8 tư thế chạy thường phù hợp sprite theo frame; một nhân vật hoạt hình HD cần xoay tay, thay trang phục và tái sử dụng nhiều chuyển động có thể hưởng lợi từ rig 2D. Không có kỹ thuật nào mặc nhiên đẹp hơn hoặc nhanh hơn. Bài học thuộc phần **Phát triển 2D** của module GAME_UNITY, tập trung vào quyết định thiết kế, quy trình trong Editor, điều khiển bằng `MonoBehaviour` và kiểm chứng trên thiết bị đích.

## 1. Hiểu hai mô hình animation

### 1.1. Animation theo sprite (flipbook)

Mỗi tư thế được vẽ hoặc xuất thành một **Sprite**; `AnimationClip` thay `SpriteRenderer.sprite` theo thời gian:

```text
Idle_00 → Idle_01 → Idle_02 → Idle_03 → lặp
Run_00  → Run_01  → ... → Run_07 → lặp
Hit_00  → Hit_01  → Hit_02 → dừng
```

Đây là cách phổ biến với pixel art, hoạt hình vẽ tay hoặc VFX cần biến đổi hình dạng nhiều. Những frame có thể nằm trên một **sprite sheet**, được Unity cắt (*slice*) thành nhiều sprite riêng. `Animator` chọn clip `Idle`, `Run`, `Jump`, `Hit`, `Death` theo trạng thái gameplay.

Ưu điểm: dễ kiểm soát đường nét và silhouette của từng tư thế, không phụ thuộc mesh deformation và giữ được phong cách vẽ tay/pixel art. Đổi lại, muốn thêm một hành động hoặc một hướng nhìn mới có thể phải vẽ và xuất thêm nhiều frame. Thay áo/đổi vũ khí cũng có thể cần bộ frame tương ứng nếu các lớp hình không được tách.

### 1.2. Animation theo bộ xương 2D

Nghệ sĩ chia nhân vật thành các phần hình (đầu, thân, tay, chân...) rồi dựng **hierarchy xương**. Đỉnh của sprite mesh được gán **trọng số ảnh hưởng (skin weights)** với các xương. Khi `Animator` thay đổi `Transform` của xương, cơ chế `Sprite Skin` cập nhật mesh được vẽ:

```text
CharacterRoot
└── Skeleton
    └── Hips
        ├── Spine ─ Head
        │        ├── UpperArm_L ─ LowerArm_L
        │        └── UpperArm_R ─ LowerArm_R
        ├── UpperLeg_L ─ LowerLeg_L
        └── UpperLeg_R ─ LowerLeg_R
```

Rig không chỉ “xoay một ảnh nguyên khối”: sprite phải có geometry và trọng số đúng nếu cần uốn cong. Một số nhân vật dạng giấy cắt (*cutout*) dùng các mảnh hình rời, chủ yếu xoay/di chuyển từng phần, có thể cần ít biến dạng hơn.

**Lưu ý:** bone 2D ở đây thuộc hệ thống animation/skin, không phải `Rigidbody2D` hay `HingeJoint2D`. Xương điều khiển hình ảnh; vật lý và va chạm gameplay phải được thiết kế riêng.

### 1.3. So sánh theo nhu cầu

| Tiêu chí | Sprite theo frame | Bộ xương 2D |
| --- | --- | --- |
| Tài nguyên gốc | Nhiều hình/tư thế riêng | Các lớp hình + skeleton, mesh và weights |
| Chất lượng chuyển động | Nghệ sĩ kiểm soát từng frame | Nội suy transform/xương giữa keyframe |
| Biến dạng đặc biệt | Rất linh hoạt: squash, smear, hiệu ứng vẽ tay | Cần geometry/weights tốt; biến dạng mạnh có thể méo |
| Đổi skin/trang phục | Có thể cần nhiều frame biến thể | Có thể tái sử dụng rig với hình/skin tương thích |
| Điều chỉnh dáng tay/chân runtime | Hạn chế nếu chỉ đổi sprite | Thuận tiện hơn với bone/IK khi có hỗ trợ |
| Pixel art sắc nét | Phù hợp tự nhiên | Mesh deformation dễ làm méo pixel nếu không kiểm soát |
| Chi phí bộ nhớ | Có thể lớn khi nhiều frame độ phân giải cao | Có thể giảm số hình nhưng thêm mesh/bone/deformation |
| Chi phí xử lý | Thường đơn giản với một SpriteRenderer | Có thêm biến đổi xương, skinning, nhiều mảnh vẽ |
| Độ khó pipeline | Phụ thuộc số frame được vẽ | Đòi hỏi chia lớp, rig, weights và xử lý lỗi biến dạng |

Đôi khi **kết hợp cả hai** là lựa chọn tốt: thân/tay chân theo rig, hiệu ứng đánh kiếm hoặc một nét mặt đặc biệt theo sprite frame. Việc kết hợp cần một quy tắc rõ về thứ tự vẽ và nguồn sở hữu `Animator`, tránh hai animation đồng thời điều khiển cùng property ngoài dự kiến.

## 2. Chọn kỹ thuật trước khi sản xuất asset

Đừng chọn skeletal animation chỉ vì muốn giảm số file PNG, hay chọn sprite chỉ vì rig ban đầu phức tạp. Hãy đánh giá:

1. **Phong cách:** pixel art có khung hình cố ý “giật”, vẽ tay có squash/stretch hay hoạt hình HD mượt?
2. **Số hành động và hướng:** idle/run/jump/attack ở 4–8 hướng sẽ tăng số frame phải vẽ đến mức nào?
3. **Tái sử dụng:** có nhiều nhân vật chung skeleton, trang phục/vũ khí cần thay hoặc động tác giống nhau không?
4. **Mức tương tác:** có phải đưa tay tới vật, nhìn theo con trỏ, điều chỉnh IK lúc chạy không?
5. **Nguồn lực đội:** người vẽ frame giỏi hay có pipeline rig, skinning, kiểm tra weights?
6. **Ngân sách thiết bị:** texture memory, draw call, CPU animation và chi phí làm nhiều nhân vật cùng lúc là bao nhiêu?
7. **Rủi ro thay đổi:** thay tỷ lệ đầu, cánh tay hoặc áo giáp liệu buộc sửa hàng trăm frame hay chỉ một số sprite/bone?

**Gợi ý lựa chọn:** nhân vật pixel-art nhỏ và hành động ít → ưu tiên sprite theo frame; nhân vật nhiều skin/hướng xoay tay hoặc NPC hoạt hình HD → cân nhắc skeletal; boss có đòn đánh cần silhouette rất đặc thù → có thể dùng frame cho đòn đặc biệt dù cơ thể dùng rig.

Các tiêu chí trên nên được thử bằng **một prototype đại diện** trước khi áp dụng hàng loạt. Asset đẹp trong cửa sổ Editor chưa chắc đẹp khi chạy ở camera và tỷ lệ màn hình đích.

## 3. Quy trình tạo animation sprite trong Unity

### 3.1. Chuẩn bị và nhập sprite sheet

Ví dụ nhân vật 2D có chuỗi `Idle` 4 frame và `Run` 8 frame, mỗi frame 64×64 pixel:

1. Xuất ảnh PNG có kênh alpha. Giữ nhân vật đứng trên cùng mặt đất và **pivot nhất quán** giữa các frame; đặc biệt chú ý vị trí chân.
2. Trong Import Settings của texture, đặt **Texture Type = Sprite (2D and UI)**, **Sprite Mode = Multiple** nếu là sprite sheet.
3. Mở **Sprite Editor** rồi dùng Slice (theo kích thước ô hoặc quy tắc phù hợp) để tách sprite. Kiểm tra thứ tự frame, khoảng trống và tên của từng Sprite; chọn **Apply**.
4. Đặt **Pixels Per Unit (PPU)** nhất quán với kích thước thế giới và hệ thống `Tilemap`/camera. Ví dụ 64 PPU nghĩa là sprite cao 64 pixel tương ứng khoảng 1 unit trước khi scale.
5. Nếu làm **pixel art**, thường chọn Filter Mode = Point, nén/độ phân giải phù hợp và cân nhắc Pixel Perfect Camera theo phiên bản/package. Nếu làm art mượt, có thể chọn lọc và nén khác.
6. Kiểm tra alpha, atlas/padding và viền ảnh; các frame cần cùng cách căn pivot để tránh nhân vật “nhảy vị trí” khi đổi sprite.

**PPU không phải FPS.** PPU quy định tỷ lệ pixel so với world unit, còn sample rate của `AnimationClip` quy định tốc độ phát keyframe.

### 3.2. Tạo AnimationClip

- Tạo GameObject `HeroVisual` có `SpriteRenderer` và `Animator`.
- Mở **Window → Animation → Animation**; chọn object rồi tạo clip `Hero_Idle.anim`.
- Thêm các sprite `Idle_00` đến `Idle_03` vào timeline theo thứ tự. Unity tạo track thay đổi **`SpriteRenderer.Sprite`**.
- Tạo clip `Hero_Run.anim` với 8 sprite, chỉnh **Samples** theo nhịp mong muốn (ví dụ 8 hoặc 12 samples/giây), và kiểm tra chính xác độ dài clip sau khi đặt keyframe.
- Bật **Loop Time** cho `Idle`/`Run` nếu muốn lặp; tắt cho `Hit`/`Death` nếu muốn phát một lần.
- Gán các clip vào **Animator Controller** và thử xem trong Game view, không chỉ trong preview của Animation Window.

Ví dụ 8 frame khác nhau, mỗi frame hiển thị trong 1/12 giây thì một vòng chạy kéo dài `8 / 12 ≈ 0,667 giây`. Trong thực tế, thời điểm và thời lượng keyframe trong clip mới là nguồn xác định tốc độ; đổi Samples có thể cần chỉnh keyframe/độ dài cho phù hợp.

**Tránh keyframe hóa nhầm** `Transform.position` của GameObject player trong clip sprite: visual chỉ nên thay ảnh, còn vị trí nhân vật thuộc hệ thống di chuyển/vật lý, trừ khi thiết kế chủ đích có root motion riêng.

### 3.3. Giữ chuyển động rõ và nhất quán

- **Pivot:** nếu chân nhân vật dịch ngang/dọc giữa các frame, animation rung ngay cả khi GameObject đứng yên. Sửa pivot, canvas alignment hoặc dữ liệu frame.
- **Silhouette:** ở kích thước hiển thị thật, người chơi cần nhận ra đang chạy, nhảy, trúng đòn hay chết. Tăng frame không cứu được một tư thế khó đọc.
- **Nhịp:** chuyển động 2D không nhất thiết cần 60 ảnh/giây. Pixel art có thể chủ đích dùng 8–12 thay đổi hình/giây trong khi game render 60 FPS.
- **Layer/Sorting:** nếu nhân vật gồm vũ khí và nhiều SpriteRenderer, chọn thứ tự Sorting Layer/Order in Layer rõ ràng; có thể dùng `SortingGroup` khi cần quản lý nhóm.
- **Tái sử dụng:** prefab chứa `Animator` và `SpriteRenderer` giúp instance mới dùng cùng clip/controller, nhưng runtime state của từng nhân vật vẫn riêng.

## 4. Quy trình rig và animate bộ xương 2D

Hệ thống 2D Animation của Unity thường được cung cấp qua **package 2D Animation**; một số pipeline PSD lớp ảnh sử dụng thêm **2D PSD Importer**. Vị trí menu, công cụ Skinning Editor, chức năng IK và cách tạo rig có thể khác theo Unity/package version. Cần xác nhận bản package tương thích trước khi xây dựng workflow.

### 4.1. Chuẩn bị artwork có lớp

Tách nhân vật thành đầu, thân, tay trên/tay dưới, đùi/cẳng chân và phụ kiện theo nhu cầu chuyển động. Ở vị trí khớp, các phần hình cần có **vùng chồng phù hợp** để khi xoay tay không lộ khe hở. Đặt tên ổn định, ví dụ `Arm_Upper_L`, `Arm_Lower_L`, `Torso`.

Có thể nhập ảnh từng phần riêng hoặc dùng PSD/PSB phân lớp với importer hỗ trợ. Không có yêu cầu mọi rig phải bắt đầu từ PSD: mục tiêu là có sprite parts, geometry và bone structure dễ bảo trì.

### 4.2. Tạo bones, geometry và weights

Quy trình khái quát:

1. Trong **Sprite Editor → Skinning Editor** của bộ công cụ tương ứng, tạo hệ thống xương tại các khớp thực tế: vai → khuỷu → cổ tay, hông → gối → cổ chân.
2. Thiết lập mesh/geometry cho các sprite cần biến dạng; mesh quá thưa có thể gãy khúc, quá dày tăng công việc deform không cần thiết.
3. Gán bone influences/weights cho các đỉnh; vùng khớp nên chuyển trọng số mượt nhưng không làm cả thân bị kéo theo cổ tay.
4. Tạo/thiết lập rig hoặc skeleton trong scene và thành phần **`Sprite Skin`** để sprite biến dạng theo bone transforms.
5. Dùng thao tác preview xoay các xương đến **tư thế cực trị**, không chỉ thử pose trung tính.
6. Tạo clip trong Animation Window bằng cách keyframe các **bone Transform** (position/rotation/scale theo nhu cầu), rồi gắn Animator Controller.

Đối với cutout animation ít biến dạng, có thể dùng chuyển động của những SpriteRenderer con; với skinning thật, phải kiểm tra đúng **binding root bone và bones** trong `Sprite Skin`. Thêm xương mà không gán weights hoặc quên bind sẽ không tạo hiệu ứng như mong muốn.

### 4.3. IK và thay skin

**Inverse Kinematics (IK)** cho phép xác định mục tiêu vị trí, ví dụ bàn tay phải nắm một vật hoặc bàn chân phải chạm mặt đất; solver ước tính góc các xương theo các ràng buộc. Công cụ IK 2D có mức tích hợp và API phụ thuộc phiên bản/package; không nên mặc định mọi project đã có sẵn cùng một component.

Có thể tái sử dụng một rig cho nhiều bộ trang phục hoặc biểu cảm nếu các sprite mới **tương thích về bone binding/skin weights/geometry**. Tính năng như Sprite Library/Sprite Resolver hỗ trợ một số kiểu thay hình theo danh mục ở phiên bản phù hợp, nhưng không phải cứ đổi ảnh cùng tên là mesh và trọng số tự trở nên hợp lệ.

**Rủi ro kỹ thuật:** skinning không “sáng tạo” thêm tranh vẽ. Nếu phần tay đổi góc quá lớn, các đỉnh có thể kéo méo đường viền, đặc biệt với pixel art hoặc trang phục cứng. Khi cần biến dạng phức tạp, dùng sprite bổ sung, chia lại part hoặc đổi sang frame đặc biệt thay vì cố ép một bộ xương làm tất cả.

## 5. Thiết kế Animator Controller dùng được với cả hai kỹ thuật

Dù dùng sprite frame hay rig, `Animator Controller` vẫn có thể mô tả **state machine** của nhân vật:

```text
                MoveSpeed
 Idle/Run <----------------------> Idle/Run (Blend Tree)
    │                               
    ├── Grounded == false ──► Jump/Fall
    │                              │
    ◄──────── Grounded == true ─────┘

 Any State -- Hit (Trigger) --> Hurt --> Locomotion
 Any State -- Dead (Bool) ----> Death (giữ trạng thái)
```

Một cấu hình tham khảo:

| Animator parameter | Kiểu | Được cập nhật từ đâu? |
| --- | --- | --- |
| `MoveSpeed` | Float | Tốc độ chạy ngang của motor/physics, theo đơn vị quy ước |
| `Grounded` | Bool | Logic kiểm tra tiếp đất trong gameplay |
| `Hit` | Trigger | Hệ thống máu báo nhận sát thương hợp lệ |
| `Dead` | Bool | Hệ thống máu báo tử vong; không tự reset nếu nhân vật chưa respawn |

Dùng **Blend Tree 1D** cho `Idle`/`Run` nếu hoạt ảnh phù hợp nội suy; ví dụ threshold 0 cho Idle và 3 cho Run khi `MoveSpeed` tính bằng đơn vị/giây. Với **sprite frame**, blend giữa các clip không tự tạo một hình trung gian được vẽ mới: kết quả property `SpriteRenderer.sprite` vẫn là các sprite rời rạc. Với rig, nội suy bone transform thường thể hiện chuyển tiếp mượt hơn.

Các chuyển trạng thái cần kiểm tra:

- `Jump`: khi `Grounded == false`; quay về locomotion khi tiếp đất, tùy thiết kế có state `Fall` riêng.
- `Hit`: sự kiện một lần; dùng Trigger và clip ngắn, xác định có được ngắt bởi Death không.
- `Death`: ưu tiên cao, **không quay về Idle chỉ vì clip kết thúc**; disable tương tác gameplay theo trạng thái nhân vật.
- **Has Exit Time / Transition Duration:** phải tương ứng với hành vi. Chuyển `Run` → `Jump` thường cần phản hồi ngay; đòn đánh có thể cần khoảng không được interrupt tùy gameplay.
- **Any State:** chỉ dùng khi thực sự cần ưu tiên toàn cục; tránh chuyển lặp vào chính state hoặc để Hit liên tục ngắt Death.

Trong game, **logic sát thương và collision không nên phụ thuộc tuyệt đối vào hình ảnh clip**. `Animation Event` có thể phát âm thanh, VFX hoặc đặt mốc animation; nếu dùng để kích hoạt hitbox, phải xác định rõ trách nhiệm và đường dự phòng khi clip bị ngắt/chuyển state. Game cần có một nguồn chân lý về trạng thái sống/chết độc lập với `Animator`.

## 6. Ví dụ C#: điều khiển animation không gắn chặt với nguồn hình

Tạo `Character2DAnimationDriver.cs` trên GameObject chứa `Animator`; có thể đặt `SpriteRenderer` trên chính object hoặc một object con. Hệ thống di chuyển của game gọi `SetMotion` với tốc độ thật và cờ tiếp đất. Ví dụ không đọc `Input` trực tiếp để dùng được với Input System, AI hoặc replay:

```csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class Character2DAnimationDriver : MonoBehaviour
{
    private static readonly int MoveSpeedId =
        Animator.StringToHash("MoveSpeed");
    private static readonly int GroundedId =
        Animator.StringToHash("Grounded");
    private static readonly int HitId =
        Animator.StringToHash("Hit");
    private static readonly int DeadId =
        Animator.StringToHash("Dead");

    [SerializeField] private Animator animator;

    // Chỉ gán cho nhân vật frame-based muốn dùng flipX.
    // Nhân vật skeletal nên có cách đổi hướng theo thiết kế rig.
    [SerializeField] private SpriteRenderer frameSprite;

    [SerializeField, Min(0f)] private float facingThreshold = 0.05f;

    private bool dead;

    private void Reset()
    {
        animator = GetComponent<Animator>();
    }

    private void Awake()
    {
        if (animator == null)
            animator = GetComponent<Animator>();

        if (animator == null)
        {
            Debug.LogError("Thiếu Animator.", this);
            enabled = false;
        }
    }

    // horizontalVelocity do motor cung cấp, đơn vị world units/s.
    public void SetMotion(float horizontalVelocity, bool grounded)
    {
        if (dead || animator == null || !isActiveAndEnabled)
            return;

        animator.SetFloat(MoveSpeedId, Mathf.Abs(horizontalVelocity));
        animator.SetBool(GroundedId, grounded);

        if (frameSprite != null &&
            Mathf.Abs(horizontalVelocity) > facingThreshold)
        {
            frameSprite.flipX = horizontalVelocity < 0f;
        }
    }

    public void PlayHit()
    {
        if (!dead && animator != null)
            animator.SetTrigger(HitId);
    }

    public void PlayDeath()
    {
        if (dead || animator == null)
            return;

        dead = true;
        animator.ResetTrigger(HitId);
        animator.SetBool(DeadId, true);
    }
}
```

Cách nối vào gameplay:

- Script vận động/physics cập nhật `SetMotion(velocityX, isGrounded)` mỗi frame thích hợp; nếu dùng `Rigidbody2D`, đọc vận tốc theo API của phiên bản Unity đang dùng (`velocity` ở một số phiên bản, `linearVelocity` ở phiên bản mới), tránh làm animation tự trở thành nguồn quyết định vật lý.
- Hệ thống sức khỏe gọi `PlayHit()` sau khi xác nhận đã trừ máu; nếu HP về 0 thì gọi `PlayDeath()` và xử lý va chạm/điều khiển theo quy tắc gameplay.
- `Animator Controller` phải chứa đúng bốn parameter `MoveSpeed`, `Grounded`, `Hit`, `Dead` với đúng kiểu; khác chữ hoa/chữ thường sẽ khiến behavior không như mong đợi.
- Với **sprite frame**, gán `frameSprite` để quay hướng bằng `flipX` nếu bộ frame là ảnh nhìn một phía; đừng keyframe `flipX` cùng lúc trong clip nếu code cũng điều khiển nó.
- Với **skeletal rig**, để `frameSprite` trống và dùng cơ chế facing riêng: rig đối xứng, bộ clip cho hai hướng hoặc hệ thống mirror đã kiểm chứng. Đảo `localScale.x` cả hierarchy xương một cách tùy tiện có thể ảnh hưởng IK, sorting và collider.
- Driver không tự phát hiện nhân vật đã hồi sinh; khi respawn, thường tạo instance mới hoặc thêm một phương thức reset toàn bộ trạng thái `dead`/`Dead` theo kiến trúc hồi sinh của dự án.

**Vì sao tách driver?** `Animator` là thành phần trình bày; input, motor, sức khỏe và trạng thái game có nguồn dữ liệu riêng. Khi chuyển từ sprite sheet sang skeletal rig, nhiều logic gameplay có thể giữ nguyên, chủ yếu đổi clip, controller, object hình và cách đổi hướng.

## 7. Vị trí, vật lý và thứ tự vẽ trong game 2D

**Visual root và physics root nên có trách nhiệm khác nhau.** Ví dụ:

```text
Player (Rigidbody2D, Collider2D, Motor)
└── Visual (Animator, SpriteRenderer hoặc rig + Sprite Skin)
```

Ở cách này, `Player` được motor/`Rigidbody2D` di chuyển, còn `Visual` phát clip và có thể thay đổi hình, squash hoặc offset mà không làm collider tự động bị kéo theo mọi keyframe. Nếu animation cần thay hitbox/collider theo tư thế, hãy thiết kế rõ animation-driven collider hoặc điều chỉnh trong hệ thống combat; đừng vô tình keyframe `Rigidbody2D` transform rồi đồng thời dùng physics để điều khiển.

Cần kiểm tra:

- `Sorting Layer`, `Order in Layer`, `SortingGroup` và quy tắc phần tay/vũ khí nằm trước hay sau thân.
- Pivot và điểm neo tay/vũ khí khi đổi frame hoặc thay sprite skin.
- Camera orthographic, Pixel Perfect Camera (nếu dùng pixel art), PPU và scale. Một nhân vật crisp trong Sprite Editor có thể nhòe khi camera render không theo pixel-grid.
- `Animator.cullingMode` và việc object nằm ngoài camera: culling có thể giảm chi phí nhưng phải kiểm tra hệ quả với các gameplay callback phụ thuộc animation.
- Các animation gameplay quan trọng khi pause: thời gian theo `Time.timeScale` hay thời gian unscaled là quyết định riêng; UI animation thường có nhu cầu khác character animation.

## 8. Hiệu năng: đo phần hình, mesh và Animator

### 8.1. Ví dụ tính chi phí hình ảnh

Giả sử một clip frame có **24 ảnh, mỗi ảnh 128×128 pixel**, định dạng RGBA32 chưa nén, không mipmap. Kích thước dữ liệu texel lý thuyết:

```text
24 × 128 × 128 × 4 byte
= 1.572.864 byte ≈ 1,50 MiB
```

Nếu một nhân vật skeletal dùng **một texture 256×256 RGBA32** thì phần texel chưa nén tương ứng:

```text
256 × 256 × 4 byte
= 262.144 byte = 0,25 MiB
```

Đây **không phải so sánh hai hệ animation có chất lượng tương đương**: nhân vật skeletal còn có các lớp ảnh, mesh/bones/weights và chi phí deform; nhân vật frame-based có thể đóng gói sprite vào atlas, chia sẻ texture với nhiều instance và dùng định dạng nén. Mipmaps, compression, alpha, padding/atlas, cách tải asset và dữ liệu GPU cũng làm số liệu thực tế thay đổi.

### 8.2. Những thứ cần đo

| Thành phần | Sprite frame | Skeletal |
| --- | --- | --- |
| Texture memory | Số frame, kích thước sprite sheet/atlas, nén nền tảng | Kích thước texture parts/atlas, skin variants |
| CPU | `Animator` chọn clip, cập nhật SpriteRenderer và gameplay driver | `Animator` + cập nhật bone hierarchy, skinning/deformation theo pipeline |
| GPU/draw calls | SpriteRenderer, material, atlas và sorting | Nhiều sprite parts, material, sorting, skin mesh |
| Khởi tạo | Tải clip/texture/prefab | Tải rig, bones, skin data, sprite parts |
| Runtime scale | Cùng clip có thể chia sẻ asset cho nhiều nhân vật | Số lượng rig hoạt động, xương/vertices và skinning ảnh hưởng chi phí |

Dùng **Unity Profiler** để xem CPU, `Animator`, rendering và GC Alloc; dùng Frame Debugger/Rendering Profiler để hiểu draw call; dùng Memory Profiler và thông tin texture import trên build để xác định tài nguyên đang giữ. Đặc biệt kiểm tra **đỉnh bộ nhớ và frame time khi nhiều nhân vật cùng xuất hiện** trên thiết bị đích.

Tối ưu theo dữ liệu: nếu GPU bị giới hạn bởi texture/batching, thay đổi atlas/nén/sorting có thể quan trọng hơn giảm một vài keyframe; nếu CPU tốn thời gian skinning, giảm số xương/đỉnh hoặc culling có thể giúp hơn giảm kích thước PNG. Đừng giả định rig chắc chắn rẻ hơn sprite vì dùng ít frame.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Nhân vật rung khi phát clip sprite | Pivot/khung vẽ giữa frame không nhất quán | So lại pivot, vị trí chân và crop của sprite |
| Pixel art mờ/viền nhiễu | Filter/compression/PPU/scale hoặc atlas bleeding | Kiểm tra Point filter, pixel-perfect setup, padding và import setting trên nền tảng đích |
| Animation không chạy | Thiếu Animator Controller, sai default state, clip hoặc component bị disable | Kiểm tra Animator window/parameters và Console |
| Jump chỉ nhảy hình một frame | Transition/Has Exit Time, `Grounded` hoặc clip length sai | Quan sát state machine trong Play Mode, thử từng condition |
| Hit bị gọi lặp | Trigger từ logic damage gọi nhiều lần hoặc Any State cho tự chuyển lặp | Kiểm tra nguồn event, transition priority và interruption |
| Chết xong quay lại Idle | Death có đường exit/loop transition không chủ ý | Bỏ transition ngược hoặc chỉ reset qua logic respawn |
| Tay/chân rig bị rách hoặc méo | Mesh thiếu đỉnh, weights sai, sprite parts thiếu vùng chồng | Kiểm tra Skinning Editor ở pose cực trị |
| Sprite Skin không biến dạng | Bone references/root bone/weights chưa gắn đúng | Kiểm tra Sprite Skin, rig binding và package |
| Vũ khí nằm sau thân sai lúc xoay | Sorting layer/order hoặc hierarchy không đúng | Kiểm tra SortingGroup và order của sprite parts |
| Flip hướng phá IK/collider | Đảo scale toàn rig/physics object không kiểm soát | Tách visual root, dùng cách mirror rig được kiểm chứng |
| Rớt FPS khi nhiều NPC | Nhiều Animator/Sprite Skin, atlas/draw calls, công việc script | Profile trên thiết bị, tách CPU/GPU/memory trước khi tối ưu |

## 10. Bài thực hành: chọn phương án và dựng animation cho hai nhân vật

### 10.1. Dữ kiện

Game Unity 2D chạy ở mục tiêu **60 FPS** có hai kiểu nhân vật:

- **Nhân vật A:** hiệp sĩ pixel-art 64×64, cần Idle (4 frame), Run (8 frame), Jump (3 frame), Hit (3 frame), Death (6 frame); không thay trang phục trong runtime.
- **Nhân vật B:** boss hoạt hình HD có đầu, thân, hai cánh tay và hai chân phân lớp; cần chỉ tay theo mục tiêu, thay vũ khí và tái sử dụng động tác với hai biến thể trang phục.
- Để tính toán minh họa riêng, một clip animation có **24 sprite RGBA32 kích thước 128×128**, chưa nén, không mipmap.
- Cả hai nhân vật dùng logic di chuyển và HP riêng; clip không trực tiếp quyết định sát thương thật.

### 10.2. Yêu cầu

1. Chọn animation theo sprite frame, skeletal hoặc kết hợp cho A và B; nêu tối thiểu hai lý do cho từng lựa chọn.
2. Liệt kê các bước từ **ảnh nguồn** đến `AnimationClip` và `Animator Controller` cho A. Làm thế nào để tránh hiện tượng chân rung khi chuyển frame?
3. Với B, liệt kê bước chia lớp, tạo bones, geometry, skin weights và kiểm tra pose cực trị. Khi nào nên thêm IK, và tại sao không nên tự động mirror cả physics root?
4. Thiết kế bốn Animator parameters `MoveSpeed`, `Grounded`, `Hit`, `Dead`; mô tả chuyển Idle/Run, Jump, Hurt và Death sao cho Death có ưu tiên phù hợp.
5. Tính kích thước texel chưa nén của 24 sprite 128×128 RGBA32 theo **byte và MiB**, rồi giải thích vì sao không thể lấy kết quả đó để kết luận rig luôn tiết kiệm bộ nhớ.
6. Nêu ít nhất bốn bước kiểm thử trên build đích, gồm hiển thị pixel art, thứ tự vẽ, hủy/respawn và chi phí khi nhiều nhân vật hoạt động.

### 10.3. Tự đối chiếu

**Câu 1.** A thường phù hợp **sprite frame** vì pixel art cần kiểm soát từng tư thế, số clip hữu hạn và không cần đổi trang phục. B phù hợp **skeletal** vì nhiều bộ phận chuyển động/IK, thay vũ khí và tái sử dụng pose/rig giữa các bộ trang phục; một đòn đánh có biến dạng rất đặc thù vẫn có thể dùng sprite frame bổ sung. Phương án cuối phải dựa trên prototype và chất lượng đạt được.

**Câu 2.** A: nhập sprite sheet → đặt Sprite Mode Multiple, PPU/Point filter phù hợp → Slice → kiểm tra tên/pivot → tạo clip Idle/Run/Jump/Hit/Death bằng Animation Window → gán Animator Controller/parameters → xem trong Game view. Chân rung thường giải quyết bằng khung vẽ và pivot nhất quán, không phải thêm transition.

**Câu 3.** B: chia các sprite parts có vùng chồng tại khớp → tạo bones → geometry → weights → bind Sprite Skin → keyframe bone transforms, thử vai/khuỷu/gối ở các góc lớn. IK hữu ích khi tay cần tới đúng mục tiêu; không nên đảo scale cả root có Rigidbody2D/Collider2D vì ảnh hưởng hướng và quan hệ physics, sorting hoặc rig.

**Câu 4.** `MoveSpeed` float chọn Idle/Run, `Grounded` bool chuyển Jump/Fall, `Hit` trigger phát Hurt khi còn sống, `Dead` bool dẫn vào Death không có đường tự quay lại Idle. Logic máu quyết định khi nào gọi trigger/bool, còn Animator trình bày kết quả.

**Câu 5.** `24 × 128 × 128 × 4 = 1.572.864 byte ≈ 1,50 MiB`. Đây chỉ là texel RGBA32 chưa nén của bộ ảnh theo giả định. Atlas, texture compression, mipmaps, skin mesh/bones và CPU/GPU work của rig phải được đo riêng trước khi so sánh.

**Câu 6.** Kiểm tra: (a) camera/PPU/filter ở độ phân giải thiết bị để pixel không mờ; (b) vũ khí/sprite parts không đảo sorting sai khi quay; (c) Jump/Hit/Death/respawn không kẹt state; (d) nhiều NPC/boss cùng xuất hiện và Profiler ghi CPU/GPU/GC/memory; (e) flip hướng không làm sai hitbox; (f) unload scene/reload prefab không giữ tham chiếu Animator đã hủy.

### 10.4. Tiêu chí hoàn thành

- Phân biệt đúng **thay frame sprite** và **biến đổi xương + Sprite Skin**, kể cả chi phí tài nguyên của mỗi loại.
- Tự nhập sprite sheet, tạo clip, cấu hình rig cơ bản và kiểm tra pose trên Unity phiên bản đang sử dụng.
- Điều khiển Animator từ **gameplay state** thay vì để clip làm nguồn chân lý của vật lý, sát thương và HP.
- Giữ pivot, PPU, sorting, visual root và collider đúng trong game 2D.
- Có khả năng đo texture memory, chi phí Animator/skinning và tốc độ khung hình trên thiết bị đích.

**Kết quả cần đạt:** người học biết lựa chọn giữa sprite frame và bộ xương 2D theo phong cách, mức tái sử dụng và hiệu năng; triển khai quy trình asset–clip–Animator trong Unity, điều khiển trạng thái bằng C# và kiểm thử chất lượng hình ảnh, chuyển động, va chạm cùng chi phí tài nguyên của nhân vật 2D.
