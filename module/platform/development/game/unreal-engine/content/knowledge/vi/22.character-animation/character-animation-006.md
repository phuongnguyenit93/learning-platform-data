# Dùng Animation Montage cho chuỗi tương tác có điểm bắt đầu và kết thúc

## 1. Mục tiêu và tình huống sử dụng

Trong Unreal Engine, một nhân vật thường có hoạt ảnh liên tục như đứng, đi, chạy, rơi hoặc quay người. Những hoạt động này thích hợp với **Animation Blueprint** và **State Machine** vì chúng chuyển đổi theo trạng thái vận động. Ngược lại, nhặt vật phẩm, mở cửa, nạp đạn, tấn công cận chiến, kéo cần gạt hoặc thực hiện một động tác kết liễu đều là **tương tác hữu hạn**: người chơi yêu cầu bắt đầu, một hoặc nhiều hành động diễn ra tại thời điểm xác định, rồi tương tác kết thúc hoặc bị hủy.

**Animation Montage** giúp phát một chuỗi hoạt ảnh có kiểm soát, đánh dấu thời điểm xảy ra hành động bằng Notify, chia chuỗi thành Section, hòa trộn với hoạt ảnh nền qua Slot, và nhận biết khi chuỗi hoàn tất hoặc bị ngắt. Đây là cầu nối giữa hệ thống hoạt ảnh và logic gameplay của **Actor**, **Character**, **Component** trong Unreal Engine, dùng được từ Blueprint lẫn C++.

Sau bài này, người học có thể:

- Quyết định khi nào nên dùng Montage thay cho State Machine hoặc phát Animation Sequence trực tiếp.
- Tạo Montage có điểm vào, điểm thực hiện hành động và điểm ra; đưa Slot phù hợp vào AnimGraph.
- Phát, chuyển Section, dừng Montage và xử lý các nhánh kết thúc một cách nhất quán.
- Gắn tác động gameplay vào đúng thời điểm Notify, chống gọi lặp và xử lý ngắt giữa chừng.
- Kiểm tra lỗi thường gặp, chi phí hoạt ảnh và sự khác biệt giữa hiệu ứng nhìn thấy với trạng thái có thẩm quyền trong trò chơi mạng.

## 2. Montage khác gì Animation Sequence và State Machine?

| Thành phần | Vai trò chính | Ví dụ | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Animation Sequence** | Chứa dữ liệu chuyển động theo thời gian của một Skeleton. | Cử động cúi xuống nhặt đồ. | Bản thân Sequence không định nghĩa hợp đồng bắt đầu, kết thúc và các nhánh hủy của gameplay. |
| **State Machine** trong AnimBlueprint | Chọn pose liên tục theo trạng thái và điều kiện chuyển tiếp. | Idle ↔ Walk ↔ Run ↔ Jump. | Khó quản lý các hành động ngắn có mốc tác động hoặc phải phát theo lệnh tức thời nếu chỉ dùng chuyển state. |
| **Animation Montage** | Điều khiển một hành động có chủ đích qua Slot, Section, Notify và Blend. | Nhặt vật phẩm, combo đánh, nạp đạn. | Vẫn cần AnimGraph hợp lệ và logic gameplay để khóa, xác nhận và dọn trạng thái. |

Montage **không thay thế** State Machine. Một cách tổ chức phổ biến là để State Machine tạo pose di chuyển thường xuyên, sau đó ghép thêm Montage qua Slot. Với hành động toàn thân, Montage có thể tạm thời chiếm pose của nhân vật; với hành động phần thân trên, chân vẫn tiếp tục chạy nhờ **Layered Blend per Bone**.

## 3. Các bộ phận cần hiểu của một Animation Montage

| Khái niệm | Ý nghĩa trong luồng tương tác |
| --- | --- |
| **Slot** | Đường để pose Montage đi vào AnimGraph, ví dụ **DefaultGroup.DefaultSlot** hoặc một Slot tự tạo mang tên **FullBody**. Tên Slot trên Montage phải khớp Slot node trong AnimGraph. |
| **Montage Track / Segment** | Dải Animation Sequence được sắp trên timeline để tạo động tác cần phát. |
| **Section** | Mốc đặt tên trong timeline, ví dụ **Reach**, **Grab**, **Recover**. Có thể đặt quan hệ Next Section hoặc nhảy Section bằng lệnh. |
| **Anim Notify / Montage Notify** | Tín hiệu tại một thời điểm, ví dụ chạm vào vật phẩm, phát âm thanh, bật hiệu ứng Niagara. |
| **Notify State / Montage Notify Window** | Tín hiệu có khoảng bắt đầu–kết thúc, ví dụ khoảng gây sát thương của kiếm hoặc cửa sổ có thể hủy combo. |
| **Blend In / Blend Out** | Khoảng hòa trộn vào pose Montage và rời khỏi pose Montage; tránh giật khi chuyển tư thế. |
| **Montage Group** | Nhóm dùng quản lý Montage cạnh tranh trên các Slot; khi phát Montage khác trong cùng Group, Montage đang phát có thể bị ngắt. |
| **Root Motion** | Chuyển động từ root bone được trích xuất để ảnh hưởng đến di chuyển nhân vật khi asset và AnimBlueprint/CharacterMovement được cấu hình phù hợp. |

**Phân biệt ba loại thời điểm:** bắt đầu **phát Montage** chưa có nghĩa đã thực hiện gameplay; đi tới **Notify** mới là cơ hội thực hiện tác động; và **kết thúc Montage** có nghĩa phát xong hoặc bị ngắt, cần trả nhân vật về trạng thái sẵn sàng. Nếu bỏ qua một trong ba, trò chơi dễ xuất hiện lỗi như vật phẩm biến mất khi tay còn chưa chạm, nhân vật mắc kẹt trong trạng thái bận hoặc người chơi nhận cùng một vật phẩm hai lần.

## 4. Thiết kế một tương tác hữu hạn: nhặt vật phẩm

Giả sử nhân vật đứng gần một Actor vật phẩm có thể nhặt. Khi nhấn phím tương tác, nhân vật cúi xuống, chạm tay vào món đồ, chuyển món đồ vào túi và đứng dậy. Dữ kiện mẫu để luyện tập:

| Mốc trên Montage dài 1,20 giây | Hành vi |
| --- | --- |
| **0,00–0,45 s: Reach** | Bắt đầu cúi và đưa tay tới món đồ. Đã khóa việc khởi động tương tác mới. |
| **0,45–0,75 s: Grab** | Chuyển động nắm vật phẩm. Đặt Montage Notify **CommitPickup** tại khoảng **0,58 s**. |
| **0,75–1,20 s: Recover** | Đưa tay về và trở lại pose nền. |
| **Blend In 0,10 s; Blend Out 0,20 s** | Giá trị khởi đầu để thử nghiệm; cần chỉnh theo pose thực và tốc độ phát. |

Các mốc là ví dụ cho một asset giả định, không phải thời lượng bắt buộc của Unreal Engine. Khi đổi **Play Rate** hoặc thay Sequence, thời điểm thực tế của Notify thay đổi tương ứng. Không dùng **Delay(0.58)** để mô phỏng CommitPickup; Notify gắn với chuyển động trên timeline sẽ bền hơn trước các thay đổi này.

Luồng gameplay mong muốn:

~~~mermaid
flowchart TD
    A["Người chơi yêu cầu nhặt"] --> B{"Vật phẩm hợp lệ, trong tầm, nhân vật rảnh?"}
    B -- "Không" --> X["Từ chối; giữ trạng thái bình thường"]
    B -- "Có" --> C["Lưu vật phẩm chờ nhặt, bắt đầu Montage, đánh dấu Busy"]
    C --> D{"Đến Notify CommitPickup?"}
    D -- "Có" --> E{"Kiểm tra lại điều kiện và chưa Commit?"}
    E -- "Có" --> F["Chuyển vật phẩm vào inventory một lần; đánh dấu Committed"]
    E -- "Không" --> G["Bỏ qua Notify"]
    D -- "Bị ngắt trước Notify" --> H["Không chuyển vật phẩm"]
    F --> I["Montage tiếp tục tới Recover"]
    G --> I
    I --> J["Completed hoặc Interrupted"]
    H --> J
    J --> K["Giải phóng Busy và tham chiếu vật phẩm chờ nhặt"]
~~~

Ở đây có hai trạng thái cần tách biệt:

- **bInteractionActive/Busy**: đang thực hiện chuỗi hoạt ảnh, dùng để chặn khởi động chồng một tương tác khác.
- **bPickupCommitted**: tác động gameplay đã xảy ra, dùng để chống Notify bị xử lý trùng. Nếu Montage bị ngắt **sau** mốc CommitPickup, không tự động hoàn tác vật phẩm nếu thiết kế gameplay không yêu cầu hoàn tác.

Đặt điều kiện kết thúc rõ ràng: tương tác có thể **Completed** (Montage chạy đến hết) hoặc **Interrupted** (bị dừng/ghi đè). **Cả hai nhánh đều phải dọn khóa tương tác**. Thành công của hoạt ảnh và thành công của việc thêm vật phẩm vào túi cũng là hai kết quả riêng; ví dụ túi đầy khiến CommitPickup thất bại dù Montage vẫn chạy hết.

## 5. Tạo Montage và nối vào Animation Blueprint

### Bước 1 — Chuẩn bị asset

1. Chuẩn bị một **Skeletal Mesh**, **Skeleton** và Animation Sequence chuyển động nhặt đồ. Nếu nguồn hoạt ảnh dùng Skeleton khác, retarget trước khi tạo Montage.
2. Trong Content Browser, tạo **Animation Montage** cho Skeleton tương ứng (có thể tạo từ Animation Sequence). Đặt tên dễ hiểu như **AM_Pickup**.
3. Mở Montage, thêm Sequence lên Montage Track; đặt các Section **Reach**, **Grab**, **Recover** trên timeline. Kiểm tra thứ tự Next Section để chuỗi chạy đến điểm kết thúc, không vô tình lặp lại Section cũ.
4. Chọn Slot cho track. Có thể thử **DefaultSlot** trước; dự án lớn nên đặt Slot theo mục đích, ví dụ **FullBody** và **UpperBody**, rồi quản lý Group rõ ràng.
5. Đặt Montage Notify **CommitPickup** đúng frame tay nắm vật phẩm. Nếu cần hiệu ứng tay chạm, âm thanh hoặc bụi, thêm Notify khác nhưng giữ tác động inventory tại một nơi.
6. Chỉnh Blend In/Out và xem Preview khi phát. Kiểm tra phần đầu, điểm nắm và kết thúc có khớp với pose locomotion thường dùng.

### Bước 2 — Đưa Slot vào AnimGraph

**Montage có thể được phát thành công ở AnimInstance nhưng hoàn toàn không xuất hiện trên màn hình nếu AnimGraph không sử dụng đúng Slot.** Với hành động toàn thân:

~~~text
State Machine (Locomotion)
          |
          v
Slot node: FullBody (Slot Name trùng Montage)
          |
          v
Output Pose
~~~

Với hành động chỉ dùng tay hoặc thân trên:

~~~text
                     +-------------------------------+
Locomotion Pose -----+ Base Pose                     |
                     |     Layered Blend per Bone    +---> Output Pose
Locomotion Pose --> Slot UpperBody --> Blend Pose 0  |
                     +-------------------------------+
                           Branch Filter: spine_01
~~~

Đây là sơ đồ ý tưởng; trong editor thường dùng **Save Cached Pose** và **Use Cached Pose** để không tính lại locomotion nhiều lần. Chọn xương bắt đầu trộn, ví dụ spine phù hợp với rig thực tế, và kiểm tra rotation blending của vai/cánh tay. Dùng Slot toàn thân khi chuyển động phải kiểm soát cả chân hoặc root; dùng Slot phần thân trên khi muốn người chơi vẫn chạy trong lúc nạp đạn.

### Bước 3 — Liên hệ Gameplay Framework

Lệnh phát thường bắt đầu từ Character, Controller hoặc một **Interaction Component** sau khi đã kiểm tra quyền tương tác. **Skeletal Mesh Component** cung cấp AnimInstance đang chạy AnimBlueprint; Montage phải tương thích với Skeleton của Mesh và AnimInstance đó. Hãy để Component/Character chịu trách nhiệm điều kiện và kết quả tương tác; AnimBlueprint chịu trách nhiệm pose, Slot và tín hiệu hoạt ảnh. Cách phân tách này giúp kiểm thử và thay asset mà không trói logic inventory vào AnimGraph.

## 6. Triển khai bằng Blueprint: bắt đầu, Commit, kết thúc

Một luồng Blueprint dễ kiểm soát có thể tổ chức như sau:

1. **Input Action Interact** gọi **TryPickup(Item)**. Kiểm tra **Is Valid(Item)**, tầm tương tác, nhân vật còn sống, có thể cầm đồ và **bInteractionActive == false**.
2. Kiểm tra Mesh/AnimInstance và **AM_Pickup** hợp lệ. Lưu **PendingItem** và khởi động node **Play Montage** với Skeletal Mesh Component, Montage và Play Rate; chuyển **bInteractionActive** sang true sau khi xác nhận có thể khởi động. Nếu không thể phát, dọn PendingItem ngay.
3. Trong event **On Notify Begin** của node **Play Montage**, chỉ xử lý khi tên Notify là **CommitPickup**. Dùng **Montage Notify** phù hợp nếu muốn nhận callback từ node proxy này; một **Anim Notify** thông thường có thể cần được xử lý trong AnimBlueprint theo đường sự kiện riêng.
4. Tại CommitPickup, kiểm tra lại PendingItem, khoảng cách hoặc quyền theo luật chơi và **bPickupCommitted == false**. Nếu thêm vào inventory thành công, đặt **bPickupCommitted = true**. Thao tác chuyển vật phẩm/Destroy Actor phải có quy tắc chống xử lý lặp.
5. Trong **On Completed**, dọn Busy và PendingItem. Trong **On Interrupted**, cũng dọn những giá trị đó. **On Blend Out** báo thời điểm bắt đầu hòa trộn ra, có thể tới ngay cả trong trường hợp kết thúc bình thường; không dùng nó một mình để xác nhận gameplay đã thành công.
6. Nếu game cho phép hủy, ví dụ bị choáng hoặc né, gọi **Montage Stop** với một Blend Out Time thích hợp, sau đó để nhánh Interrupted xử lý dọn dẹp. Tạo một hàm **FinishInteraction** dùng chung, an toàn khi gọi lại, để tránh bỏ sót nhánh lỗi.

Ví dụ sơ đồ event:

~~~text
Input Interact
    -> Validate Item & Busy
    -> Play Montage (AM_Pickup)
         | On Notify Begin (CommitPickup) -> Validate + Commit một lần
         | On Completed                  -> FinishInteraction
         | On Interrupted                -> FinishInteraction
         | On Blend Out                  -> Chỉ dùng nếu cần mở điều khiển sớm
~~~

**Không điều khiển trạng thái bằng Delay cố định.** Delay có thể hết trước Montage khi Play Rate giảm, hoặc hết muộn khi Montage bị ngắt; callback và Notify phản ánh sự kiện hoạt ảnh tốt hơn. Khi nối nhiều lệnh, tránh **Play Montage** mỗi Tick: chỉ phát tại sự kiện bắt đầu.

## 7. Triển khai bằng C++: điều khiển phát và bắt callback

Đoạn mã sau minh họa một **AInteractCharacter** đã có Mesh và hệ thống inventory riêng. Phần kiểm tra điều kiện gameplay và hàm **TryAddItemToInventory** là logic của dự án, cần hiện thực theo loại item/inventory thực tế. Ví dụ tập trung vào vòng đời Montage.

Trong header của Character, thêm các thành viên và phương thức:

~~~cpp
// AInteractCharacter.h - bên trong class AInteractCharacter
UPROPERTY(EditDefaultsOnly, Category = "Interaction|Animation")
TObjectPtr<UAnimMontage> PickupMontage;

TWeakObjectPtr<AActor> PendingItem;
bool bInteractionActive = false;
bool bPickupCommitted = false;

void TryStartPickup(AActor* Item);
void CommitPendingPickup();
void HandlePickupMontageEnded(UAnimMontage* Montage, bool bInterrupted);

// Hàm gameplay của dự án:
bool CanPickup(AActor* Item) const;
bool TryAddItemToInventory(AActor* Item);
~~~

Trong phần cài đặt, dùng AnimInstance của chính Mesh nhân vật:

~~~cpp
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Components/SkeletalMeshComponent.h"

void AInteractCharacter::TryStartPickup(AActor* Item)
{
    if (bInteractionActive || !IsValid(Item) || !PickupMontage ||
        !CanPickup(Item))
    {
        return;
    }

    UAnimInstance* Anim = GetMesh() ? GetMesh()->GetAnimInstance() : nullptr;
    if (!Anim)
    {
        return;
    }

    const float PlayedLength = Anim->Montage_Play(PickupMontage);
    if (PlayedLength <= 0.0f)
    {
        return; // Không khóa tương tác nếu Montage không phát được.
    }

    PendingItem = Item;
    bInteractionActive = true;
    bPickupCommitted = false;

    FOnMontageEnded EndDelegate;
    EndDelegate.BindUObject(
        this, &AInteractCharacter::HandlePickupMontageEnded);
    Anim->Montage_SetEndDelegate(EndDelegate, PickupMontage);
}

void AInteractCharacter::CommitPendingPickup()
{
    AActor* Item = PendingItem.Get();
    if (!bInteractionActive || bPickupCommitted ||
        !IsValid(Item) || !CanPickup(Item))
    {
        return;
    }

    // Với trò chơi mạng, chuyển inventory trên server có thẩm quyền.
    if (!HasAuthority())
    {
        return;
    }

    if (TryAddItemToInventory(Item))
    {
        bPickupCommitted = true;
        // Việc ẩn/hủy Actor tùy cách quản lý inventory của dự án.
    }
}

void AInteractCharacter::HandlePickupMontageEnded(
    UAnimMontage* Montage, bool bInterrupted)
{
    if (Montage != PickupMontage.Get())
    {
        return;
    }

    // bInterrupted cho biết kết thúc do bị ngắt hay chạy tự nhiên.
    // Nếu chưa Commit thì món đồ vẫn ở thế giới; sau Commit không cấp lại.
    bInteractionActive = false;
    bPickupCommitted = false;
    PendingItem.Reset();
}
~~~

Cần khai báo và include đầy đủ kiểu Unreal tương ứng trong class thực tế, đồng thời nối sự kiện Notify **CommitPickup** tới **CommitPendingPickup** qua AnimBlueprint hoặc lớp AnimNotify riêng. Đó là sự kiện gameplay cần định tuyến rõ ràng, không tự xuất hiện khi chỉ đặt Notify trên timeline. Nếu muốn giữ một con trỏ item để sửa trạng thái sau khi Montage kết thúc, quản lý vòng đời item khác với **PendingItem** vì ví dụ đã giải phóng tham chiếu này khi dọn tương tác.

Hai API quan trọng khác:

- **Montage_Stop(BlendOutTime, Montage)**: dừng Montage đang chạy khi bị hủy; callback kết thúc nhận trạng thái bị ngắt.
- **Montage_JumpToSection(SectionName, Montage)** hoặc **Montage_SetNextSection(Current, Next, Montage)**: điều khiển nhánh trong cùng Montage. Việc nhảy Section không tự đồng nghĩa với ngắt Montage; các Notify ở đoạn bị bỏ qua sẽ không được chạy.

**Lưu ý về thời điểm bind delegate:** ví dụ chỉ bind khi **Montage_Play** trả về thời lượng lớn hơn 0. Nếu dự án cho phép phát chồng các tương tác, cần quản lý token/request ID hoặc kiểm tra chính xác Montage đang kết thúc, tránh callback của hành động cũ xóa trạng thái hành động mới. Nên bắt đầu với quy tắc một tương tác độc quyền tại một thời điểm.

## 8. Sections, combo và nhánh hủy

Section cho phép một Montage chứa nhiều pha hoặc nhánh. Ví dụ với kéo cần gạt:

~~~text
Approach --> Pull --> Release --> End
                |
                +--> Abort --> End
~~~

Có thể đặt **Next Section** để phát theo thứ tự bình thường; khi người chơi hủy ở pha cho phép, chuyển sang **Abort** để trả tay về pose ban đầu. Nếu vẫn chạy Section Abort đến hết, hệ thống có thể phát callback Completed vì Montage hoàn tất tự nhiên. Vì vậy, nếu gameplay cần ghi nhận **canceled** khác **completed**, hãy lưu trạng thái hủy trong logic gameplay, đừng suy ra chỉ từ callback Montage.

Đối với combo đánh cận chiến, một **Montage Notify Window** có thể mở cửa sổ nhập đòn tiếp theo. Khi nhận input đúng lúc, dùng **Montage_SetNextSection** để phát đòn nối; hết thời hạn mà không có input thì rẽ về Recover. Không tự động Commit sát thương khi chỉ chuyển Section: thời điểm kích hoạt hitbox/damage nên có Notify hoặc cửa sổ riêng, và từng mục tiêu phải có cơ chế chống gây sát thương trùng trong cùng một nhát đánh.

Đặc biệt:

- Không nối Next Section quay lại chính nó trừ khi chủ đích tạo đoạn lặp có điều kiện thoát.
- Một lệnh **JumpToSection** bỏ qua đoạn timeline ở giữa; những Notify bị bỏ qua không được xem là đã thực thi.
- Nếu hủy làm bỏ qua Notify dọn trạng thái (ví dụ tắt hitbox), cần có **cleanup** độc lập trong nhánh kết thúc/ngắt để hitbox không kẹt ở trạng thái bật.

## 9. Chọn thời điểm Commit, phối hợp Root Motion và hiệu ứng

**Commit tại Notify** phù hợp khi tác động phải khớp trực quan với điểm tay chạm, chân đá trúng hay băng đạn vào súng. Tuy nhiên, không đặt toàn bộ quy tắc nghiệp vụ chỉ trong AnimNotify: hãy xem nó là yêu cầu thực hiện tác động. Hàm gameplay vẫn xác minh mục tiêu hợp lệ, đủ tầm, chưa xử lý, đủ tài nguyên và đúng quyền máy chủ. Với vật phẩm quan trọng, nếu Notify bị bỏ qua do ngắt, chuyển Section hoặc blend weight, hệ thống phải có quy định rõ là không Commit hay cần khôi phục theo logic gameplay.

**Montage Notify** và **Montage Notify Window** thuận tiện khi dùng callback **On Notify Begin/End** trên node Blueprint **Play Montage**. **Anim Notify** thường được nhận qua AnimBlueprint hoặc đối tượng AnimNotify. Với thao tác nhạy thời điểm, cần hiểu chế độ đánh giá Notify (**Queued** hoặc **Branching Point**, tùy loại Notify/thiết lập): Branching Point giúp xử lý tại mốc Montage chính xác hơn nhưng tốn xử lý hơn; chọn theo nhu cầu thực sự.

**Root Motion** cần cân nhắc riêng:

- Khi animation cúi nhặt chỉ đổi pose, thường để **CharacterMovement** giữ vị trí nhân vật; tránh root translation không chủ ý.
- Khi hành động lao, lướt hoặc đẩy nhân vật đi, có thể dùng Root Motion nếu Sequence chứa chuyển động root, cấu hình trích xuất Root Motion của asset/AnimBlueprint phù hợp và thử với va chạm CharacterMovement.
- Với multiplayer, kiểm tra server authority và cấu hình Root Motion hỗ trợ Montage thay vì giả định rằng phát cùng Montage ở hai máy bảo đảm vị trí trùng khớp.

Âm thanh, VFX Niagara, camera shake hay rung tay cầm có thể được phát qua Notify gần mốc tác động. Các hiệu ứng chỉ để hiển thị nên tách khỏi logic inventory/damage; tránh gọi Spawn Niagara hoặc trace nặng nhiều lần mỗi frame trong Notify Window nếu không cần.

## 10. Đa người chơi: ai quyết định kết quả?

**Montage chạy trên client không tự khiến inventory được cập nhật trên server.** Một mô hình an toàn cho tương tác có hiệu lực gameplay:

1. Client gửi yêu cầu tương tác tới server (RPC) cùng mục tiêu cần nhặt, hoặc để server nhận tương tác qua cơ chế đã có.
2. Server kiểm tra khoảng cách, trạng thái, quyền sở hữu, kho đồ và việc mục tiêu còn tồn tại; server quyết định bắt đầu hay từ chối.
3. Máy liên quan phát Montage để hiển thị (ví dụ qua replicated interaction state, RPC multicast phù hợp, hoặc cơ chế animation replication của dự án). Cần thiết kế đường phát riêng; gọi **Montage_Play** trên server không có nghĩa mọi client đều tự phát Montage.
4. Khi tới mốc Commit theo cơ chế server lựa chọn, **server** kiểm tra điều kiện lần cuối và chuyển vật phẩm vào inventory đúng một lần; kết quả gameplay được replicate theo hệ thống item/inventory.
5. Khi Montage hoàn tất hoặc bị hủy, đồng bộ trạng thái Busy nếu trạng thái đó ảnh hưởng tới quyền điều khiển/gameplay.

Các client có thể hiển thị động tác sớm để giảm cảm giác trễ nhưng không được tự xác nhận quyền sở hữu item. Với thao tác quan trọng, **không tin thời điểm Notify ở client là chứng cứ đủ để cấp thưởng/gây sát thương**; latency, phát lại montage, thay Play Rate hoặc mất đồng bộ có thể làm Notify đến khác thời điểm. Nếu hỗ trợ prediction, cần có quy trình xác nhận và điều chỉnh lại khi server từ chối.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân đáng kiểm tra | Cách xử lý |
| --- | --- | --- |
| **Montage_Play** trả về thời lượng nhưng nhân vật không cử động. | Slot node không nằm trên đường pose tới Output, tên Slot không khớp, AnimInstance/Mesh khác, layer che toàn bộ pose. | Kiểm tra Slot track và AnimGraph, dùng debugger AnimBlueprint để xem Montage đang hoạt động và pose được trộn. |
| Chân trượt hoặc nhân vật đứng yên khi đáng lẽ lao tới. | Asset có Root Motion nhưng chưa bật/cấu hình đúng; CharacterMovement và animation khác hướng. | Kiểm tra root bone, chế độ Root Motion, collision và movement. |
| Animation xong nhưng không thể tương tác lần nữa. | Không xóa Busy trong nhánh Interrupted hoặc có một đường thoát lỗi bỏ qua cleanup. | Dùng một hàm cleanup chung cho Completed, Interrupted và phát Montage thất bại. |
| Vật phẩm bị nhặt hai lần. | Notify được xử lý lặp, input được bấm nhiều lần, client và server cùng Commit không kiểm soát. | Dùng cờ Committed/request ID, validate trên server, thao tác inventory có tính idempotent. |
| Notify không chạy. | Đã ngắt/nhảy qua frame Notify; dùng sai loại Notify so với đường callback; ngưỡng blend weight; play rate/section thay đổi. | Quan sát timeline, loại Notify, route event và điều kiện phát thực tế. |
| Chuỗi không bao giờ kết thúc. | Section nối vòng, không có điều kiện thoát, Montage bị phát lại liên tục. | Kiểm tra quan hệ Next Section và mọi vị trí gọi Play Montage. |
| Montage bị ngắt đột ngột khi bắt đầu đòn khác. | Montage cạnh tranh trong cùng Group/Slot hoặc lệnh stop/montage mới có chủ ý ghi đè. | Thiết kế chính sách ưu tiên, không phát chồng không kiểm soát; quyết định khi nào cho interrupt. |
| Gãy pose ở vai, thân trên hoặc khi chuyển sang chạy. | Branch Filter chọn sai bone, blend-in/out quá ngắn, hai pose khác quá xa. | Chọn lại bone mask, kiểm tra cache pose, tăng blend time hợp lý và xem preview khi đang locomotion. |

Khi debug, theo dõi tối thiểu: **Montage hiện tại**, **Section hiện tại**, **bInteractionActive**, **bPickupCommitted**, **PendingItem**, Notify vừa phát, callback kết thúc và giá trị **bInterrupted**. Ghi log các sự kiện quan trọng một lần tại điểm bắt đầu/Commit/kết thúc; không spam log mỗi Tick.

## 12. Kiểm thử chức năng và hiệu năng

Thực hiện các ca sau ở **Play In Editor (PIE)**; nếu có game mạng, chạy thêm PIE với server và nhiều client:

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Nhấn tương tác một lần với item hợp lệ. | Montage phát đúng Slot, Commit xảy ra gần frame chạm, item vào inventory tối đa một lần, Busy được giải phóng khi kết thúc. |
| Nhấn liên tiếp trước khi Montage kết thúc. | Không phát chồng và không cấp trùng item; hành vi khớp chính sách Busy. |
| Hủy ở **0,30 s**, trước Notify. | Chưa Commit; vật phẩm còn nguyên; pose blend out và nhân vật có thể tương tác tiếp. |
| Hủy ở **0,80 s**, sau Notify. | Không cấp lần hai; kết quả đã Commit được giữ nếu thiết kế không yêu cầu rollback. |
| Xóa/di chuyển item khỏi tầm trước **0,58 s**. | Validate lúc Commit phát hiện item không còn hợp lệ, không truy cập tham chiếu hỏng. |
| Asset Montage thiếu, sai Skeleton hoặc Slot không khớp. | Thao tác từ chối hoặc log rõ lỗi; không khóa Busy vô hạn. |
| Đổi Play Rate, Blend Out, hoặc nhảy Section. | Notify/callback vận hành theo Montage thực, không dựa trên Delay cố định. |
| Client tương tác cùng một item trong phiên mạng. | Server chỉ chấp nhận một kết quả hợp lệ; trạng thái inventory và item đồng bộ. |

Về hiệu năng, một Montage ngắn thường không phải nút thắt lớn; chi phí đến từ **AnimGraph quá phức tạp**, **trace/effect được gọi liên tục** hoặc tạo lượng lớn Montage/event không cần thiết. Dùng **Unreal Insights**, **Animation Insights** và các công cụ profiling của Unreal khi thấy frame time tăng. Kiểm tra cả bản Development/packaged build của nền tảng đích vì cấu hình editor có thể khác bản phát hành.

## 13. Bài thực hành: thiết kế tương tác kéo cần gạt

Tạo một Actor có thể tương tác và một Montage **AM_PullLever** gồm ba Section **Reach → Pull → Return**. Đặt Notify **CommitLever** tại frame tay thực sự kéo cần. Blueprint Character kiểm tra khoảng cách và Busy trước khi phát; Actor cần gạt chỉ đổi trạng thái **Off → On** một lần tại Commit. Khi bị hủy trước Notify, cần gạt giữ **Off**; khi bị hủy sau Notify, cần gạt giữ **On**. Cuối mọi đường chạy, nhân vật phải rời Busy.

Để tự đối chiếu, người học cần trả lời và chứng minh bằng PIE:

1. Nếu Montage phát nhưng không thấy tay chuyển động, cần kiểm tra Slot ở những vị trí nào?
2. Nếu **Return** được nối lại **Pull**, điều gì khiến chuỗi không tới điểm kết thúc?
3. Nếu nhân vật bị choáng ngay trước **CommitLever**, trạng thái Actor và Busy phải thế nào?
4. Nếu client gửi hai RPC nhặt cùng một item, tầng nào phải chống xử lý trùng?
5. Nếu muốn nhân vật vừa chạy vừa thao tác phần thân trên, cần chỉnh AnimGraph ra sao và Root Motion có còn phù hợp không?

**Tiêu chí hoàn thành:** tương tác có điểm bắt đầu quan sát được; tác động gameplay chỉ xảy ra tại mốc hợp lệ và tối đa một lần; hoàn tất/hủy đều phục hồi điều khiển; Montage không giật pose nghiêm trọng; và hành vi vẫn đúng khi thử spam input, thay Play Rate, mất mục tiêu hoặc mạng có độ trễ.

## 14. Ghi nhớ khi áp dụng vào dự án

Hãy mô hình hóa một tương tác Montage bằng ba câu hỏi: **Ai được phép bắt đầu? Khi nào gameplay thực sự thay đổi? Mọi đường kết thúc được dọn như thế nào?** Montage giải quyết phần trình diễn và cung cấp các mốc sự kiện; Character, Actor hoặc Component giải quyết quyền tương tác và thay đổi trạng thái; server xác nhận kết quả trong trò chơi mạng. Tách ba trách nhiệm đó là nền tảng để mở rộng từ nhặt đồ sang nạp đạn, tương tác màn chơi, hoạt ảnh chiến đấu và những chuỗi hành động có thể ngắt.
