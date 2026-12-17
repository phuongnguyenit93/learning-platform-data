# Tổ chức AnimGraph, cached pose và pha trộn từng vùng cơ thể

Trong **Unreal Engine**, Animation Blueprint (AnimBP) biến trạng thái gameplay thành **pose** cuối cùng của một Skeletal Mesh. Khi nhân vật vừa chạy vừa nạp đạn, chuyển động chân cần tiếp tục theo locomotion trong khi tay và thân trên thực hiện hoạt ảnh nạp đạn. Nếu cho hoạt ảnh nạp đạn thay toàn bộ pose, nhân vật có thể ngừng chạy hoặc trượt chân; nếu tái tạo locomotion ở nhiều nhánh, AnimGraph khó bảo trì và có thể đánh giá trùng công việc.

Bài này thuộc chương **Hoạt ảnh nhân vật** trong lộ trình phát triển và phát hành trò chơi bằng Unreal Engine với **Blueprint và C++**. Trọng tâm là thiết kế AnimGraph dễ đọc, sử dụng **Save Cached Pose / Use Cached Pose** và kết hợp **Layered Blend per Bone** với Animation Montage. Các ví dụ áp dụng cho quy trình Unreal Engine 5; tên bone, asset và một số nhãn giao diện có thể khác giữa các bộ Skeleton và phiên bản Engine.

## 1. Mục tiêu và bài toán

Sau khi hoàn thành, người học có thể:

- Phân biệt vai trò của **Event Graph**, **State Machine**, **AnimGraph**, **Slot** và **Output Pose**.
- Chia AnimGraph thành nhánh locomotion nền và các lớp hoạt ảnh tình huống, đặt tên rõ ràng cho cached pose.
- Dùng một kết quả locomotion ở nhiều đầu vào thông qua **Save Cached Pose** và **Use Cached Pose**.
- Cấu hình **Layered Blend per Bone** theo **Branch Filter** hoặc **Blend Mask**, kiểm soát bone được tác động và trọng số pha trộn.
- Kiểm thử nhân vật đứng, đi, chạy trong khi nạp đạn; nhận biết lỗi pose bị ghi đè toàn thân, lệch vùng xương hoặc chuyển tiếp giật.

**Tình huống xuyên suốt:** Một nhân vật góc nhìn thứ ba có trạng thái Idle/Walk/Run, một Animation Montage nạp đạn và bộ Skeleton có chuỗi xương cột sống, vai, cánh tay. Yêu cầu là chân vẫn chạy theo locomotion khi Montage làm việc trên thân trên. Tên ví dụ:

| Thành phần | Tên minh họa | Vai trò |
| --- | --- | --- |
| Animation Blueprint | **ABP_Explorer** | Chứa logic cập nhật biến và AnimGraph |
| State Machine | **SM_Locomotion** | Chuyển Idle, Walk, Run (hoặc dùng Blend Space) |
| Cached Pose | **CP_Locomotion** | Kết quả locomotion dùng chung |
| Montage | **AM_Reload** | Hoạt ảnh nạp đạn một lần |
| Slot | **UpperBody** | Điểm nhận Montage trong AnimGraph |
| Blend node | **Layered Blend per Bone** | Chỉ áp dụng Reload lên phần xương mong muốn |

Đây là tên minh họa, không phải asset có sẵn trong mọi project. Ví dụ giả định các hoạt ảnh tương thích với cùng Skeleton/retarget đã được xử lý và hoạt ảnh nạp đạn được tạo sao cho không cần thay thế chuyển động chân.

## 2. Hiểu luồng dữ liệu của AnimGraph

**Event Graph** hoặc các hàm cập nhật thread-safe thích hợp cung cấp dữ liệu như tốc độ, trạng thái đang rơi, hướng ngắm và yêu cầu tương tác. **AnimGraph** nhận dữ liệu đó để kết hợp các pose. **State Machine** quyết định pose locomotion dựa trên trạng thái và transition; **Blend Space** có thể pha giữa các chu trình theo tốc độ/hướng; **Slot** nhận hoạt ảnh từ Montage; **Output Pose** là kết quả cuối cùng gửi cho Skeletal Mesh.

Một tư duy thiết kế hữu ích là tổ chức từ **chuyển động nền → lớp hành động → hiệu chỉnh cuối**:

~~~mermaid
flowchart TD
    L["SM_Locomotion / Blend Space"] --> S["Save Cached Pose: CP_Locomotion"]
    S -. "Tham chiếu cùng cache" .-> B["Use Cached Pose: CP_Locomotion (nền)"]
    S -. "Tham chiếu cùng cache" .-> U["Use Cached Pose: CP_Locomotion (nguồn Slot)"]
    U --> T["Slot: UpperBody"]
    B --> P["Layered Blend per Bone: Base Pose"]
    T --> Q["Layered Blend per Bone: Blend Pose 0"]
    P --> R["Pose đã pha theo bone"]
    Q --> R
    R --> I["Hiệu chỉnh IK / Control Rig nếu cần"]
    I --> O["Output Pose"]
~~~

Các đường nét đứt thể hiện **tham chiếu đến cache theo tên**, không phải dây nối trực tiếp từ đầu ra Save Cached Pose sang các node Use Cached Pose. Một AnimGraph thực tế có thể có thêm lớp Aim Offset, additive lean, hit reaction và các nút chuyển đổi pose space. Chỉ thêm từng lớp sau khi xác định vùng xương và thứ tự đánh giá của nó.

**Quy tắc đọc graph:** bắt đầu ở **Output Pose**, đi ngược theo từng đầu vào pose để tìm được nguồn sinh dữ liệu. Mỗi nhánh nên trả lời rõ một câu hỏi: pose nền lấy từ đâu, lớp hành động được chèn ở đâu, lớp nào được quyền ghi đè bone nào.

## 3. Tạo dữ liệu điều khiển từ gameplay

Trong **ABP_Explorer**, chuẩn bị tối thiểu biến **GroundSpeed** (float) và **bIsInAir** (bool); thêm các biến như **AimYaw**, **AimPitch** hoặc **bIsAiming** khi mở rộng. Trong Blueprint, một sơ đồ cập nhật thường là:

~~~text
Event Blueprint Update Animation
  -> Try Get Pawn Owner
  -> Is Valid?
       -> Get Velocity -> Vector Length XY -> GroundSpeed
       -> lấy Character Movement -> Is Falling -> bIsInAir

AnimGraph
  -> SM_Locomotion đọc GroundSpeed, bIsInAir
~~~

Ví dụ này là **pseudocode Blueprint**, không phải đoạn mã có thể dán vào Editor. Trong project dùng multi-threaded animation update, ưu tiên cách đọc dữ liệu qua **Property Access** hoặc các hàm **Blueprint Thread Safe Update Animation** phù hợp thay vì truy cập Actor không an toàn trên worker thread. Dữ liệu gameplay dùng để chọn pose; tránh nhét logic thay đổi gameplay trực tiếp vào AnimGraph.

Với Montage nạp đạn, gameplay có thể gọi **Montage Play** trên Anim Instance khi hành động hợp lệ. Trong C++, ở một lớp kế thừa **ACharacter** có tham chiếu **ReloadMontage** hợp lệ, phần thân hàm minh họa:

~~~cpp
void AExplorerCharacter::PlayReloadAnimation()
{
    if (!ReloadMontage || !GetMesh())
    {
        return;
    }

    if (UAnimInstance* AnimInstance = GetMesh()->GetAnimInstance())
    {
        AnimInstance->Montage_Play(ReloadMontage);
    }
}
~~~

Đoạn C++ minh họa điểm gọi Montage, giả định đã khai báo lớp/hàm và các include liên quan; nó không tự xử lý quy tắc nạp đạn, quyền điều khiển hay đồng bộ mạng. Trên Blueprint có thể dùng **Play Anim Montage** từ Character hoặc **Montage Play** từ Anim Instance. Điều kiện quan trọng là Montage sử dụng đúng Slot có mặt trong AnimGraph.

## 4. Thiết kế locomotion thành một nguồn pose chung

Tạo **SM_Locomotion** với các state, ví dụ:

1. **Idle/Move** sử dụng Blend Space, đầu vào **GroundSpeed** hoặc vector tốc độ; animation nhân vật đang rơi có thể là state riêng.
2. Các transition dựa trên trạng thái có tên rõ nghĩa; nếu có Walk/Run riêng, chúng phải chuyển mượt và giữ nhịp chân.
3. Đưa output của State Machine sang **Save Cached Pose** và đặt tên **CP_Locomotion**.
4. Mỗi vị trí cần locomotion trong AnimGraph lấy dữ liệu qua **Use Cached Pose 'CP_Locomotion'**.

**Save Cached Pose** lưu kết quả của một nhánh pose để những lần **Use Cached Pose** cùng tên có thể dùng chung kết quả khi graph được cập nhật/đánh giá. Điều này đặc biệt hữu ích khi cùng locomotion xuất hiện ở **Base Pose** và ở đầu vào nguồn của **Slot**. Cache phục vụ **quá trình đánh giá animation**, không phải một bản pose bất biến lưu để phát lại ở các thời điểm tương lai.

Phân biệt các khái niệm thường gặp:

| Công cụ | Dùng để làm gì? | Không nên nhầm với |
| --- | --- | --- |
| **Save/Use Cached Pose** | Dùng lại kết quả nhánh AnimGraph khi các nhánh cần chung pose | **Pose Snapshot** ghi lại một pose tại thời điểm được yêu cầu |
| **Pose Snapshot** | Giữ pose runtime, ví dụ chuyển từ ragdoll trở lại animation | Cache đánh giá locomotion hằng frame |
| **Animation Sequence** | Asset chứa hoạt ảnh có timeline | Cached Pose node |
| **Animation Montage + Slot** | Kích hoạt và đưa hành động có thời lượng vào graph | Bộ chọn bone; Slot tự nó không giới hạn vùng cơ thể |

**Đặt cache đúng chỗ:** lưu ngay sau logic locomotion chung, trước khi chèn Montage hoặc hiệu ứng chỉ dành cho một nhánh. Nếu cache sau node nạp đạn rồi lấy cache đó làm nguồn của Slot nạp đạn, graph sẽ khó hiểu và có nguy cơ trộn pose đã bị tác động. Tên cache phản ánh nội dung, như **CP_Locomotion** hoặc **CP_LocomotionWithLean**, thay vì **CachedPose1**. Không tạo cache chỉ vì mỗi nhánh có một node: nó có chi phí quản lý và hữu ích nhất khi thực sự có nhiều nơi tiêu thụ cùng kết quả.

## 5. Tạo Slot cho hoạt ảnh thân trên

**Animation Montage** được phát tại một **Slot** có tên khớp giữa Montage và node Slot trong AnimGraph.

1. Mở **Anim Slot Manager** từ Animation Blueprint/Skeleton Editor; tạo Slot tên **UpperBody** trong Slot Group phù hợp với cách tổ chức các Montage của project.
2. Mở **AM_Reload**; đặt track phát hoạt ảnh vào Slot **UpperBody** và cấu hình thời gian blend in/out theo nhịp hành động.
3. Trong AnimGraph, tạo node **Slot**; tại Details đặt **Slot Name = UpperBody**.
4. Kết nối **Use Cached Pose 'CP_Locomotion'** vào **Source** của Slot, rồi đưa output Slot sang **Blend Pose 0** của **Layered Blend per Bone**.
5. Tạo một **Use Cached Pose 'CP_Locomotion'** khác đưa vào **Base Pose** của Layered Blend per Bone.

Khi không có animation phát qua Slot, node Slot thông thường chuyển tiếp **Source Pose**; khi Montage hoạt động, Slot pha/chèn pose Montage vào nhánh đó. Tùy trường hợp, thuộc tính **Always Update Source Pose** có thể cần được bật để nguồn tiếp tục được cập nhật ngay cả khi Montage đang ghi đè nguồn ở Slot. Hãy kiểm tra nhu cầu đó bằng trạng thái locomotion và notify thực tế, vì duy trì cập nhật nguồn cũng tốn chi phí.

**Slot không tự phân vùng cơ thể.** Nếu nối Slot trực tiếp vào Output Pose, Montage có thể làm thay đổi toàn bộ cơ thể. Việc tách phần thân trên được quyết định ở bước **Layered Blend per Bone** tiếp theo.

## 6. Layered Blend per Bone: ghép đúng bone

Node **Layered Blend per Bone** có một **Base Pose**, một hoặc nhiều **Blend Poses** và trọng số tương ứng. Có thể hiểu theo từng bone: phần không chịu ảnh hưởng của layer giữ chuyển động từ Base Pose; phần có trọng số cao nhận nhiều chuyển động hơn từ Blend Pose.

- **Base Pose:** **Use Cached Pose 'CP_Locomotion'** (đứng/đi/chạy).
- **Blend Pose 0:** output của **Slot 'UpperBody'** (khi Montage không phát thì gần như trùng locomotion).
- **Blend Weight 0:** ban đầu dùng **1.0** để áp đầy đủ layer ở các bone đã chọn; có thể điều khiển bằng biến từ **0.0** đến **1.0** nếu gameplay cần thay đổi mức ảnh hưởng của layer.
- **Blend Mode:** chọn **Branch Filter** hoặc **Blend Mask**, tùy độ phức tạp Skeleton và nhu cầu tái sử dụng vùng pha trộn.

Trọng số **0.0** nghĩa là layer không tác động; **1.0** nghĩa là áp lớp hoạt ảnh ở mức tối đa **trên các bone mà bộ lọc/mask cho phép**. Đây không phải công tắc biến toàn bộ bộ xương thành animation nạp đạn.

### 6.1. Branch Filter: chọn nhánh xương

Trong Details của **Layered Blend per Bone**, đặt **Blend Mode = Branch Filter**. Mở **Layer Setup** của **Blend Pose 0**, thêm **Branch Filter**:

| Trường | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Bone Name** | **spine_01** | Bắt đầu lấy hoạt ảnh từ vùng cột sống |
| **Blend Depth** | **0** | Áp đầy đủ trọng số tại bone được chọn và các bone con |
| **Blend Weight 0** | **1.0** | Cho phép layer hoạt động ở vùng đã chọn |

Tên **spine_01** chỉ là ví dụ thường gặp; dùng **Skeleton Tree** để xác minh bone hiện có. Nếu chọn **pelvis/root**, khả năng cao phần chân cũng bị tác động. Nếu chỉ muốn cánh tay phải, có thể dùng **clavicle_r** (nếu bộ Skeleton có bone này) để giới hạn ở nhánh vai phải và các bone con.

**Blend Depth** điều khiển cách trọng số lan theo cây xương: **0** là ảnh hưởng đầy đủ từ bone gốc của filter; giá trị dương có thể tạo vùng chuyển dần theo độ sâu nhánh xương. Cần kiểm tra trực quan với Skeleton cụ thể, không xem Blend Depth là khoảng cách theo centimet hay thời gian blend. Nếu ranh giới tại eo quá gắt, thử bộ lọc ở bone cột sống thích hợp hoặc dùng **Blend Mask** có trọng số chuyển tiếp chi tiết hơn.

### 6.2. Blend Mask: kiểm soát từng bone và tái sử dụng

Nếu nhiều lớp hoạt ảnh đều dùng chung vùng pha trộn, tạo **Blend Mask** trên Skeleton rồi gán cho node.

1. Mở Skeleton/Skeleton Tree và tạo một **Blend Mask** (ví dụ **BM_UpperBody**).
2. Đặt trọng số **0** cho pelvis, chân và các bone phải giữ chuyển động nền.
3. Đặt trọng số **1** cho cánh tay, phần thân trên cần thực hiện hành động.
4. Chọn các mức trung gian hợp lý cho những bone cột sống nằm gần ranh giới chuyển tiếp nếu cần blend mềm.
5. Trong **Layered Blend per Bone**, chuyển **Blend Mode = Blend Mask**, chọn **BM_UpperBody** ở **Blend Masks** của layer tương ứng.

| Tiêu chí | Branch Filter | Blend Mask |
| --- | --- | --- |
| Cách chọn bone | Bone gốc, con cháu và độ sâu nhánh | Trọng số cụ thể trên các bone |
| Thiết lập | Nhanh cho vùng đơn giản | Công phu hơn ở Skeleton Editor |
| Kiểm soát ranh giới | Theo cấu trúc nhánh và Blend Depth | Tinh chỉnh từng bone |
| Tái sử dụng | Có thể lặp cấu hình ở nhiều node | Tái sử dụng cùng mask trên các node dùng Skeleton tương thích |
| Ví dụ hợp lý | Chỉ cánh tay phải, thân trên đơn giản | Nạp đạn và ngắm có chuyển tiếp mềm từ thắt lưng lên ngực |

**Cảnh báo khi thêm nhiều Blend Poses:** các layer có thể tác động chồng nhau. Nếu layer sau ghi đè cùng các bone của layer trước, kết quả phụ thuộc thứ tự layer và trọng số. Hãy phác sơ đồ sở hữu bone cho mỗi lớp (ví dụ tay phải: bắn; thân trên: nạp đạn; toàn thân: bị hạ gục) để không có hai lớp vô tình giành quyền điều khiển cùng vùng.

### 6.3. Các tùy chọn cần xét theo trường hợp

- **Mesh Space Rotation Blend:** cân nhắc bật khi lớp thân trên quay mạnh và pha trộn rotation ở local space gây xoắn hoặc chuyển tiếp xấu; so sánh trực tiếp trên nhân vật trước khi chọn.
- **Mesh Space Scale Blend:** thường chỉ cần khi layer có thay đổi scale đáng kể; không bật theo thói quen.
- **Curve Blend Options:** quyết định cách các animation curves (chẳng hạn đường cong điều khiển hiệu ứng, mặt hoặc thông số animation) được kết hợp. Các curve có thể cần quy tắc khác với bone transforms.
- **Blend Root Motion Based on Root Bone:** cần kiểm tra nếu animation sử dụng Root Motion; layer thân trên thông thường nên giữ locomotion/root movement do hệ thống di chuyển nền quyết định.

Nếu Montage được author dưới dạng **additive**, cách áp dụng khác với pose ghi đè thông thường: cần đúng thiết lập additive và node kết hợp như **Apply Additive** trong kiến trúc phù hợp. Không nên coi mọi clip nạp đạn đều là additive rồi đưa vào pose input mà không kiểm tra loại asset.

## 7. Triển khai từng bước trên Animation Blueprint

Quy trình thực hành gọn nhất là tạo graph trước với một layer, sau đó mới mở rộng:

**Bước 1 — Chuẩn hóa asset.** Mở Skeleton, ghi lại tên bone cột sống/đùi/vai. Xác minh **SM_Locomotion** chạy được một mình, nhân vật chuyển Idle/Walk/Run bình thường. Trong **AM_Reload**, bảo đảm animation có tư thế phù hợp với locomotion (khác biệt tư thế quá lớn có thể gây đứt khớp tại eo).

**Bước 2 — Cache locomotion.** Tại AnimGraph, nối output **SM_Locomotion** vào **Save Cached Pose** và đổi tên **CP_Locomotion**. Đặt một **Use Cached Pose** làm Base Pose. Tạo Use Cached Pose thứ hai làm nguồn cho Slot.

**Bước 3 — Chèn hành động.** Tạo Slot **UpperBody** trong AnimGraph và chọn đúng Slot này trong **AM_Reload**. Nối Use Cached Pose thứ hai vào Source Slot; output Slot sang **Blend Pose 0** của Layered Blend per Bone.

**Bước 4 — Giới hạn vùng xương.** Đặt Branch Filter với **Bone Name = spine_01**, **Blend Depth = 0** để có bản chạy đầu tiên. Nối output Layered Blend per Bone tới **Output Pose**; để **Blend Weight 0 = 1.0**.

**Bước 5 — Chạy trong game.** Từ Character Blueprint gọi phát **AM_Reload** khi bấm nút nạp đạn (hoặc gọi từ C++ như ví dụ). Trong lúc Montage phát, đổi từ đứng sang chạy rồi dừng; quan sát chân và thân trên độc lập.

**Bước 6 — Tinh chỉnh.** Nếu thân trên bị giật ở eo, điều chỉnh vị trí filter, chiều sâu hoặc chuyển sang **BM_UpperBody**. Nếu thêm Aim Offset, xác định nó tác động trước/sau layer nạp đạn và giới hạn bone hợp lý; tránh áp một Aim Offset toàn thân vào chân một cách ngoài ý muốn.

Sơ đồ kết nối để tự đối chiếu trong Editor:

~~~text
SM_Locomotion --> Save Cached Pose [CP_Locomotion]

Use Cached Pose [CP_Locomotion] -------------------> Base Pose
                                                      |
Use Cached Pose [CP_Locomotion] -> Slot [UpperBody] -> Blend Pose 0
                                                      |
                           Layered Blend per Bone [spine_01, depth 0]
                                                      |
                                      (IK nếu cần) -> Output Pose
~~~

Trong sơ đồ chữ, hai nhánh **Use Cached Pose** đều tham chiếu một cache được đặt tên trong AnimGraph. Chúng không biểu thị hai State Machine độc lập.

## 8. Thứ tự các lớp và những quyết định thiết kế

Khi dự án tăng số lượng animation, nên tách các nhóm sau theo chức năng:

| Nhóm | Ví dụ | Vị trí/điều kiện điển hình |
| --- | --- | --- |
| **Locomotion nền** | Idle, Walk, Run, Jump | Nhánh chung được cache |
| **Hành động trên cơ thể** | Reload, Attack, Wave | Slot + Layered Blend per Bone, khi gameplay yêu cầu |
| **Điều chỉnh tư thế** | Aim Offset, recoil, lean | Có thể là additive; phân vùng rõ và chọn thứ tự phù hợp |
| **Hiệu chỉnh tiếp xúc** | Foot IK, hand IK, Control Rig | Thường ở gần cuối chuỗi để hiệu chỉnh pose đã ghép |
| **Hành động toàn thân** | Ragdoll transition, knockdown, emote toàn thân | Có quyền thay toàn bộ pose khi gameplay quyết định |

Một cách tổ chức mở rộng là cache **CP_Locomotion**, pha layer hành động tạo pose **CombatBody**, rồi bổ sung các hiệu chỉnh cuối. Không có thứ tự duy nhất đúng cho mọi game: IK của tay cầm vũ khí có thể cần chạy sau reload, trong khi IK chân phải lấy kết quả locomotion và xử lý tiếp xúc đất. Chọn thứ tự bằng cách kiểm tra nơi mỗi node cần đọc pose và bone nào nó sẽ ghi.

Khi dùng nhiều kiểu di chuyển có chu trình khác nhau, **Sync Groups** hoặc **Sync Markers** có thể hỗ trợ đồng bộ chân giữa Walk/Run để giảm trượt. Chúng giải quyết vấn đề nhịp thời gian hoạt ảnh; **Cached Pose** và **Layered Blend per Bone** giải quyết cấu trúc đánh giá và phân vùng cơ thể. Ba công cụ phục vụ ba nhu cầu khác nhau.

## 9. Kiểm thử và gỡ lỗi

Mở **Animation Blueprint Debugger**, chọn đúng nhân vật đang chạy trong Preview/PIE và bật **Pose Watch** ở đầu ra **SM_Locomotion**, **Slot UpperBody** và **Layered Blend per Bone**. So sánh pose từng điểm để xác định lỗi xảy ra trước hay sau lớp pha trộn.

| Trường hợp | Kết quả mong đợi | Nếu sai, kiểm tra |
| --- | --- | --- |
| Idle, không nạp đạn | Pose Idle bình thường | Source của Slot, đường tới Output Pose |
| Walk/Run, không nạp đạn | Chu trình chân giữ nhịp và chuyển state được | Biến tốc độ, transition, locomotion |
| Idle + Reload | Tay/thân trên nạp đạn, chân vẫn theo Idle | Montage/Slot, filter/mask |
| Run + Reload | Chân tiếp tục chạy, tay vẫn nạp đạn | Base Pose có lấy đúng CP_Locomotion? |
| Chuyển Run → Idle khi Reload | Lower body chuyển mượt; reload không bị ngắt trái ý định | State Machine, Slot Source/Update, Montage state |
| Montage blend in/out hoặc bị hủy | Không có bước nhảy pose lớn ở eo/tay | Montage blend times, Skeleton pose, ranh giới mask |
| Đổi hướng/ngắm khi Reload | Bone không bị xoắn, lớp aim không phá tư thế nạp đạn | Thứ tự layers, rotation blend, quyền điều khiển bone |
| Thay Skeletal Mesh/LOD/retarget | Không gãy hình hoặc mất vùng mask | Skeleton, bone name, retarget, mức LOD |

**Một số lỗi thường gặp và cách khoanh vùng:**

1. **Montage không phát:** kiểm tra Montage đang dùng Slot **UpperBody** và AnimGraph có node Slot cùng tên; xác minh đoạn gameplay thực sự gọi phát Montage, Anim Class của Mesh đúng và Montage không bị chặn/ngắt.
2. **Cả cơ thể bị hoạt ảnh nạp đạn ghi đè:** thường là nối Slot thẳng ra Output Pose, chọn nhầm bone như root/pelvis hoặc cấu hình mask có trọng số ở chân. Dùng Pose Watch tại Base Pose và đầu ra blend.
3. **Tay không chuyển động:** kiểm tra **Blend Weight 0** có lớn hơn 0, Skeleton có bone đã nhập, lớp đúng Blend Pose, Montage đúng Slot và animation chứa chuyển động của bone đó.
4. **Eo/vai giật hoặc gãy tư thế:** điều chỉnh vùng chuyển tiếp, độ tương thích của hai animation và cân nhắc **Mesh Space Rotation Blend**. Đừng mặc định tăng Blend Depth là đủ để sửa animation có pose nguồn khác biệt lớn.
5. **Nhịp đi/chạy hoặc notify bất thường:** kiểm tra Sync Groups cho chu trình di chuyển; kiểm tra liệu Slot đang ngừng cập nhật Source Pose khi Montage override và hành vi notify có phù hợp không.
6. **Graph nặng, khó đọc:** loại bớt nhánh lặp, chỉ cache những pose được dùng ở nhiều nơi, kiểm tra profiler/Unreal Insights trước và sau khi tối ưu. Cache không thay thế việc đo hiệu năng.

Trong multiplayer, phát Montage cục bộ trên một Anim Instance không mặc nhiên bảo đảm tất cả client thấy cùng hành động. Cần đồng bộ **quyết định gameplay và sự kiện phát hoạt ảnh** theo kiến trúc mạng của project, rồi kiểm thử trên server và client. Không dùng việc thấy animation chạy trong một PIE viewport làm bằng chứng đã đồng bộ mạng.

## 10. Bài thực hành tự đối chiếu

**Đề bài:** Dùng một nhân vật có locomotion Idle/Walk/Run, tạo Montage làm động tác vẫy tay hoặc nạp đạn trên thân trên, trong khi chân duy trì locomotion. Bắt buộc sử dụng **Save Cached Pose**, ít nhất **hai Use Cached Pose**, **một Slot** và **Layered Blend per Bone**. Lần đầu dùng Branch Filter; sau đó thử Blend Mask cho ranh giới mềm hơn.

**Sản phẩm cần tạo:** một AnimGraph có chú thích nhóm node; một Montage dùng đúng Slot; bảng ngắn ghi tên bone bắt đầu pha và lý do chọn; video hoặc chuỗi ảnh minh họa Idle+Action và Run+Action.

**Tiêu chí đạt:**

- Một nguồn locomotion được tham chiếu bởi hai nhánh mà không dựng lặp hai State Machine.
- Chân không bị Montage thân trên thay đổi một cách ngoài chủ đích, kể cả khi chạy và đổi tốc độ.
- Khi Montage kết thúc, nhân vật trở về pose locomotion đang có, không bị đứng khựng ở tư thế cũ.
- Có thể chỉ ra chính xác node gây khác biệt giữa pose Base, pose sau Slot và pose sau Layered Blend per Bone.
- Cấu hình Branch Filter/Blend Mask phản ánh Skeleton thực tế của nhân vật.

**Gợi ý nâng cao:** thêm lớp **Aim Offset** hoặc **Additive Recoil** cho vũ khí, rồi xác định ranh giới bone để recoil tác động cánh tay/ngực nhưng không phá bước chân. Dùng Pose Watch so sánh kết quả khi thay đổi thứ tự các node, và lưu lại nguyên nhân lựa chọn cuối cùng.

## 11. Tài liệu tham khảo

- Epic Games, [Animation Blueprints](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-blueprints-in-unreal-engine): vai trò AnimGraph, Animation Blueprint và luồng pose.
- Epic Games, [Blend Nodes](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-blueprint-blend-nodes-in-unreal-engine): Layered Blend per Bone, Branch Filter, Blend Mask, Mesh Space Rotation Blend.
- Epic Games, [Blend Masks and Blend Profiles](https://dev.epicgames.com/documentation/en-us/unreal-engine/blend-masks-and-blend-profiles-in-unreal-engine): tạo và tái sử dụng Blend Mask.
- Epic Games, [Animation Slots](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-slots-in-unreal-engine): Slot, Montage và Always Update Source Pose.
- Epic Games, [Using Layered Animations](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-layered-animations?application_version=4.27): ví dụ Save/Use Cached Pose kết hợp Montage; giao diện minh họa ở UE 4.27, đối chiếu khi dùng UE5.
- Epic Games, [Animation Sync Groups](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-sync-groups-in-unreal-engine): đồng bộ nhịp Walk/Run.
- Epic Games, [Animation Blueprint Nodes](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-blueprint-nodes-in-unreal-engine): Pose Watch và công cụ quan sát pose.
