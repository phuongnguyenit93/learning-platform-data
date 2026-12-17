# Phân biệt Skeleton, Skeletal Mesh và Animation Sequence

Trong Unreal Engine, nhân vật có thể chạy, nhảy, né đòn hoặc tương tác với môi trường nhờ sự phối hợp giữa **Skeleton**, **Skeletal Mesh** và **Animation Sequence**. Ba loại asset này thường xuất hiện cạnh nhau trong Content Browser, nhưng mỗi loại giải quyết một vấn đề khác nhau: **xương nào chuyển động**, **bề mặt nào biến dạng theo xương** và **xương chuyển động thế nào theo thời gian**.

Bài học thuộc chương **Hoạt ảnh nhân vật** của **GAME_UNREAL_ENGINE**, trong phạm vi phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Kiến thức này là nền tảng để gắn hoạt ảnh cho Character/Actor, tổ chức Animation Blueprint, tái sử dụng hoạt ảnh giữa nhân vật và xử lý lỗi khi nhập tài nguyên.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

- Nhận biết đúng chức năng và dữ liệu của từng asset: **USkeleton**, **USkeletalMesh** và **UAnimSequence**.
- Giải thích vì sao một Animation Sequence có thể dùng cho nhiều Skeletal Mesh tương thích và vì sao các nhân vật có bộ xương khác nhau thường phải **retarget**.
- Lần theo đường đi của dữ liệu từ nhân vật được rig trong phần mềm 3D đến hình ảnh nhân vật chuyển động trong một màn chơi Unreal Engine.
- Kiểm tra asset, chọn cách phát một Animation Sequence trong Blueprint hoặc C++ và chẩn đoán các lỗi thường gặp.

## 2. So sánh nhanh ba loại asset

| Asset | Câu hỏi nó trả lời | Dữ liệu tiêu biểu | Điều nó **không** tự cung cấp |
| --- | --- | --- | --- |
| **Skeleton** (**USkeleton**) | *Có những bone nào và chúng liên hệ ra sao?* | Danh sách bone, quan hệ cha–con, dữ liệu/cấu hình dùng chung cho rig như socket, virtual bone và thông tin phục vụ animation | Hình học hiển thị của nhân vật và một chuỗi cử động hoàn chỉnh |
| **Skeletal Mesh** (**USkeletalMesh**) | *Nhân vật trông ra sao và các đỉnh bám vào xương như thế nào?* | Mesh gồm đỉnh và tam giác, skin weights, UV, material slots, bộ xương tham chiếu và reference pose của mesh | Một kịch bản chuyển động theo thời gian |
| **Animation Sequence** (**UAnimSequence**) | *Tư thế của các bone thay đổi thế nào theo thời gian?* | Các track biến đổi của bone, độ dài/tốc độ lấy mẫu, animation curves, và có thể có notify hoặc sync marker | Mesh để hiển thị hay luật chuyển trạng thái giữa đi, chạy và nhảy |

Có thể hình dung **Skeleton là khung khớp**, **Skeletal Mesh là cơ thể được gắn lên khung**, còn **Animation Sequence là bản ghi các tư thế liên tiếp của khung**. Đây là phép so sánh để ghi nhớ; trong Unreal Engine, Skeletal Mesh cũng giữ dữ liệu xương tham chiếu và tư thế gốc phục vụ skinning.

~~~mermaid
flowchart LR
    S["Skeleton asset<br/>USkeleton"]
    M["Skeletal Mesh asset<br/>USkeletalMesh"]
    A["Animation Sequence asset<br/>UAnimSequence"]
    P["Animation Blueprint hoặc<br/>Animation Player"]
    C["SkeletalMeshComponent<br/>trong Actor / Character"]
    S -. "cấu trúc bone tương thích" .-> M
    S -. "Skeleton đích của animation" .-> A
    M -->|"chọn mesh hiển thị"| C
    A -->|"cung cấp chuyển động"| P
    P -->|"cập nhật pose"| C
~~~

**Phân biệt asset và component:** ba đối tượng trong bảng là tài nguyên lưu trong dự án; **USkeletalMeshComponent** là thành phần trong Actor/Character được đặt trong thế giới game để hiển thị mesh và áp dụng pose động ở runtime. Skeleton và Animation Sequence không tự trở thành nhân vật nhìn thấy trên màn chơi.

## 3. Skeleton: cấu trúc khớp dùng chung

**Skeleton asset** biểu diễn danh sách bone và quan hệ phân cấp của rig. Mỗi bone có tên và vị trí trong cây xương: ví dụ **root → pelvis → spine → neck → head**, hoặc nhánh **thigh_l → calf_l → foot_l** từ phần hông. Khi xoay bone đùi, các bone con thường nhận biến đổi tương ứng theo cấu trúc cha–con. Cách đặt tên, cây phân cấp và quy ước không gian tọa độ ảnh hưởng trực tiếp đến khả năng dùng chung hoạt ảnh.

Trong Unreal, Skeleton asset còn là nơi quản lý nhiều dữ liệu gắn với hoạt ảnh, tùy phiên bản và cấu hình dự án, chẳng hạn:

- **Skeleton Tree:** quan sát các bone và thứ tự cha–con.
- **Skeleton Socket:** định nghĩa vị trí gắn đối tượng như kiếm hoặc balô theo một bone; socket không phải geometry của nhân vật.
- **Virtual Bone:** bone phụ được suy ra từ các bone khác, hữu ích khi thiết lập IK hoặc điều khiển hoạt ảnh.
- **Dữ liệu liên quan đến animation:** các thông tin dùng chung như curve names và thiết lập tương thích/retarget có thể được quản lý quanh Skeleton asset.

Một Skeleton có thể phục vụ **nhiều Skeletal Mesh** nếu cấu trúc bone của chúng tương thích. Ví dụ, hai nhân vật mặc trang phục khác nhau dùng chung rig humanoid có thể cùng tham chiếu một Skeleton, qua đó chia sẻ các Animation Sequence phù hợp.

**Lưu ý về reference pose:** pose tham chiếu (thường là T-pose hoặc A-pose) có ý nghĩa đặc biệt khi skinning và retargeting. Dữ liệu reference skeleton/reference pose cũng tồn tại ở Skeletal Mesh; không nên hiểu Skeleton asset là nơi duy nhất chứa toàn bộ thông tin pose gốc của mọi mesh.

## 4. Skeletal Mesh: hình thể được skin vào bone

**Skeletal Mesh** chứa hình học của nhân vật, gồm các đỉnh (vertices), mặt (triangles), UV, material slots và các **skin weights**. Skin weight xác định một đỉnh chịu ảnh hưởng của những bone nào và với mức độ bao nhiêu. Khi xương cánh tay xoay, các đỉnh ở vùng tay được biến đổi để tạo ra hình ảnh tay đang cử động.

Ví dụ, một nhân vật có cùng Skeleton nhưng mặc áo giáp và một nhân vật mặc áo thường có thể có mesh, vật liệu và phân bố đỉnh khác nhau. Nếu cả hai có rig tương thích và skin weights được thiết kế tốt, chúng có thể dùng chung Animation Sequence mà hình dáng vẫn khác nhau.

Khi mở Skeletal Mesh Editor, cần phân biệt:

1. **Mesh và vật liệu** quyết định hình thể được vẽ.
2. **Bone/reference pose** cung cấp cơ sở để skinning và tính toán pose.
3. **Skeleton asset liên kết** giúp tìm và dùng các animation phù hợp.
4. **Preview Animation** chỉ là hoạt ảnh đang được chọn để xem thử trong editor, không có nghĩa chuyển động đó được lưu bên trong Skeletal Mesh.

**Static Mesh** và **Skeletal Mesh** không tương đương. Static Mesh thông thường không mang skinning theo nhiều bone để tạo biến dạng nhân vật như Skeletal Mesh; việc xoay cả Static Mesh bằng transform của Actor không thay thế được chuyển động xương của cánh tay, chân hoặc ngón tay.

## 5. Animation Sequence: cử động theo thời gian

**Animation Sequence** lưu một đoạn hoạt ảnh, thường được nhập từ phần mềm 3D hoặc tạo/chỉnh trong Unreal Engine. Sequence có thể mô tả động tác đứng thở, đi, chạy, ra đòn hoặc ngã. Nó chứa các **bone tracks** quy định translation, rotation và scale theo thời gian; còn có thể chứa animation curves, animation notifies và sync markers tùy tài nguyên.

Ví dụ, một sequence **AS_Walk** dài 1 giây có thể mô tả chu kỳ bước chân. Tại từng thời điểm, hệ thống animation lấy mẫu các track để tạo **pose**. Pose đó được áp dụng lên Skeletal Mesh thông qua SkeletalMeshComponent. Tốc độ lấy mẫu, nội suy và nén dữ liệu ảnh hưởng đến cách pose được tính, nhưng bản thân sequence không quyết định phải chuyển từ *Idle* sang *Walk* khi tốc độ nhân vật vượt ngưỡng nào.

Trong Animation Sequence Editor, bạn có thể:

- Kéo thanh thời gian để xem một pose ở thời điểm cụ thể.
- Chọn **Preview Mesh** để nhìn hoạt ảnh trên một nhân vật phù hợp. Preview Mesh không trở thành phần hình học của Animation Sequence.
- Kiểm tra bone tracks, curves và các notify, ví dụ đánh dấu thời điểm chân chạm đất để phát tiếng bước chân.
- Kiểm tra chuyển động bone gốc (**root bone**) và thiết lập liên quan đến **root motion** nếu sequence có chuyển động tịnh tiến của root.

**Animation Sequence khác Animation Blueprint.** Sequence là dữ liệu của **một đoạn chuyển động**; **Animation Blueprint** chứa logic cập nhật và phối trộn pose, chẳng hạn state machine chọn Idle/Walk/Run, blend space dùng tốc độ và hướng di chuyển, hoặc xử lý IK. **Animation Montage** là công cụ khác để tổ chức/phát các đoạn animation theo section, slot, notify… thường dùng cho hành động như tấn công. Những cơ chế này có thể sử dụng Animation Sequence làm nguồn.

## 6. Ba asset kết hợp với nhau thế nào?

Giả sử dự án có:

| Tên minh họa | Loại asset | Vai trò |
| --- | --- | --- |
| **SKEL_Humanoid** | Skeleton | Định nghĩa rig humanoid được nhiều nhân vật dùng chung |
| **SK_Hero** | Skeletal Mesh | Lưới nhân vật chính, được skin theo rig tương thích với SKEL_Humanoid |
| **SK_Guard** | Skeletal Mesh | Lưới lính gác khác ngoại hình nhưng dùng chung rig tương thích |
| **AS_Walk** | Animation Sequence | Một chu kỳ đi bộ, gắn với SKEL_Humanoid |
| **ABP_Humanoid** | Animation Blueprint | Điều khiển khi nào phát và phối trộn Idle/Walk/Run trên component |

Trong một Character:

1. **SkeletalMeshComponent** nhận **SK_Hero** làm Skeletal Mesh.
2. Component dùng **ABP_Humanoid** (hoặc trình phát animation đơn) để tính pose theo từng frame.
3. Animation Blueprint chọn/lấy mẫu **AS_Walk** dựa vào trạng thái và tốc độ nhân vật.
4. Hệ thống áp pose lên những bone tương ứng và **skin** các đỉnh của SK_Hero, rồi render nhân vật đang bước đi.

Nếu đổi Skeletal Mesh thành **SK_Guard**, cùng **SKEL_Humanoid** và các hoạt ảnh phù hợp, nhân vật lính gác cũng có thể đi bộ bằng **AS_Walk**. Sự khác biệt về tỷ lệ chi, reference pose hoặc skin weights có thể làm kết quả trông khác nhau và đôi khi cần điều chỉnh.

Nếu nhập một nhân vật quái vật với cấu trúc bone khác hẳn, ví dụ đổi tên xương hoặc phân cấp chân/tay không tương thích, **không thể mặc định áp trực tiếp AS_Walk và mong kết quả đúng**. Với Unreal Engine 5, quy trình phổ biến là dùng **IK Rig** và **IK Retargeter** để ánh xạ chuyển động giữa rig nguồn và rig đích, kiểm tra retarget pose, rồi tạo hoặc dùng dữ liệu animation đã retarget phù hợp. Không nên chỉ đổi tham chiếu Skeleton một cách tùy tiện.

### Khi nào có thể chia sẻ animation?

Hai Skeletal Mesh dùng chung Skeleton thường cần **các bone chung có tên và quan hệ cha–con tương thích**. Không nhất thiết mọi mesh phải có số bone giống hệt nhau: những bone phụ có thể được chấp nhận tùy vị trí trong cây xương và quy tắc tương thích của phiên bản Unreal. Tuy nhiên, tên giống nhau mà trục xương, tỷ lệ cơ thể hoặc reference pose khác lớn vẫn có thể tạo biến dạng xấu. Hãy kiểm tra animation thực tế trên từng mesh.

## 7. Thực hành trong Unreal Editor

### Bước 1 — Nhập Skeletal Mesh và quan sát Skeleton

Trong **Content Browser**, nhập tài nguyên nhân vật đã được rig và skin từ Blender, Maya hoặc một nguồn tương thích. Khi import kiểu Skeletal Mesh, Unreal cho phép tạo Skeleton mới hoặc chọn Skeleton hiện có khi cấu trúc rig phù hợp. Giữ tên minh họa **SK_Hero** cho mesh và **SKEL_Humanoid** cho Skeleton.

Mở **SKEL_Humanoid** và quan sát **Skeleton Tree**. Tìm các bone như root, pelvis, spine, upperarm_l hoặc thigh_r (tên thực tế phụ thuộc rig). Xác định ít nhất một chuỗi cha–con từ hông xuống bàn chân. Nếu Skeleton Editor hiển thị hình nhân vật, đó thường là **preview mesh** được gắn để quan sát rig, không có nghĩa Skeleton asset chứa geometry.

### Bước 2 — Kiểm tra Skeletal Mesh

Mở **SK_Hero**. Kiểm tra vật liệu, hình dạng khi ở reference pose và Skeleton đang liên kết. Bật hiển thị bone khi cần; xoay thử bone trong công cụ xem trước để quan sát vùng mesh bị biến dạng. Nếu khuỷu tay bị bóp méo bất thường, vấn đề có thể đến từ skin weights hoặc cấu trúc/pose rig, chứ không đơn thuần do thiếu một Animation Sequence.

### Bước 3 — Nhập hoặc chọn Animation Sequence

Chọn một đoạn đi bộ **AS_Walk** được import/gắn đúng Skeleton. Mở Sequence Editor và kéo timeline từ đầu đến cuối. Kiểm tra rằng chân và tay thay đổi pose theo thời gian. Thử đổi **Preview Mesh** từ SK_Hero sang một mesh tương thích khác, nếu có, để thấy **cùng dữ liệu animation** tạo chuyển động trên **hai hình thể khác nhau**.

Khi nhập animation từ FBX vào một Skeleton có sẵn, hãy chọn đúng Skeleton đích và kiểm tra bone mapping, trục, đơn vị, reference pose. Việc animation không xuất hiện trong danh sách lựa chọn hoặc chuyển động bị méo là dấu hiệu cần kiểm tra liên kết Skeleton/tương thích rig, không phải lý do để gộp nhầm ba loại asset.

### Bước 4 — Phát hoạt ảnh trong level bằng Blueprint

Đặt một Actor/Character có **SkeletalMeshComponent** vào level, gán **SK_Hero**. Để kiểm tra nhanh một sequence, trong Details có thể chọn **Animation Mode = Use Animation Asset** rồi chọn **AS_Walk**, bật lặp nếu cần. Trong Blueprint, node **Play Animation** trên SkeletalMeshComponent cũng có thể phát một Animation Sequence khi chạy game.

Với gameplay thực tế có đi/chạy/nhảy, dùng **Animation Mode = Use Animation Blueprint** và chỉ định **Anim Class** phù hợp, chẳng hạn **ABP_Humanoid**. Animation Blueprint sẽ đọc trạng thái chuyển động, lấy mẫu sequence thích hợp và chuyển tiếp mượt giữa các pose. Không dùng đồng thời cơ chế phát trực tiếp và logic Anim Blueprint mà không hiểu cách chúng thay nhau điều khiển component.

### Bước 5 — Tự đối chiếu

Hoàn thành các phép thử và đối chiếu kết quả:

| Phép thử | Kết quả cần quan sát |
| --- | --- |
| Mở SKEL_Humanoid | Có cây bone, không có geometry thuộc chính asset Skeleton |
| Mở SK_Hero ở reference pose | Có hình thể, vật liệu, skin weights và bone/reference pose của mesh |
| Scrub AS_Walk | Pose thay đổi theo thời gian; hình minh họa đến từ Preview Mesh |
| Phát AS_Walk trên SK_Hero | SkeletalMeshComponent hiển thị nhân vật bước đi |
| Đổi sang SK_Guard tương thích | Dùng lại sequence được, nhưng hình thể và chất lượng biến dạng phụ thuộc mesh/rig |
| Dùng mesh có rig khác biệt | Có thể cần retarget; không kết luận mọi animation đều dùng trực tiếp được |

## 8. Ví dụ C++ tối giản

Với lớp nhân vật kế thừa **ACharacter**, thuộc tính **IdleSequence** có thể được gán một Animation Sequence từ editor. Ví dụ dưới đây gồm phần khai báo trong header và phần định nghĩa trong file C++; khi gọi **PreviewIdle**, nhân vật phát lặp sequence trên SkeletalMeshComponent:

~~~cpp
// AnimationDemoCharacter.h
#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "AnimationDemoCharacter.generated.h"

class UAnimSequence;

UCLASS()
class AAnimationDemoCharacter : public ACharacter
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Animation")
    TObjectPtr<UAnimSequence> IdleSequence = nullptr;

    UFUNCTION(BlueprintCallable, Category = "Animation")
    void PreviewIdle();
};
~~~

~~~cpp
// AnimationDemoCharacter.cpp
#include "AnimationDemoCharacter.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"

void AAnimationDemoCharacter::PreviewIdle()
{
    if (USkeletalMeshComponent* MeshComp = GetMesh())
    {
        if (IdleSequence)
        {
            MeshComp->PlayAnimation(IdleSequence, true); // true = lặp
        }
    }
}
~~~

Ví dụ minh họa cơ chế phát **một asset UAnimSequence** qua **USkeletalMeshComponent**. Hàm **PlayAnimation** đặt component vào cách phát animation đơn, có thể thay thế **Animation Blueprint** đang điều khiển component. Vì thế cách này phù hợp cho kiểm thử hoặc hành vi đơn giản; nhân vật gameplay có nhiều trạng thái thường nên dùng Animation Blueprint, state machine và montage khi thích hợp.

## 9. Những nhầm lẫn và cách tìm nguyên nhân

| Triệu chứng hoặc nhận định sai | Giải thích và hướng kiểm tra |
| --- | --- |
| “Skeleton là nhân vật 3D.” | Skeleton chủ yếu là cấu trúc xương và dữ liệu dùng chung; muốn có hình nhân vật, cần Skeletal Mesh. Hình trong Skeleton Editor có thể chỉ là Preview Mesh. |
| “Skeletal Mesh đã có đầy đủ chuyển động.” | Mesh cung cấp hình và skinning; cần nguồn pose từ Animation Sequence, Animation Blueprint hoặc cơ chế animation khác. |
| “Animation Sequence chứa luôn lưới nhân vật.” | Sequence lưu dữ liệu hoạt ảnh; hình nhân vật đang thấy khi preview đến từ mesh dùng để xem thử. |
| Animation không hiện để chọn hoặc không chạy đúng | Kiểm tra Skeleton liên kết, tên/phân cấp bone, mesh tương thích và animation mode của component; retarget nếu khác rig. |
| Nhân vật đứng T-pose/A-pose trong level | Kiểm tra component đã gán mesh chưa, Animation Mode, Anim Class/Animation Asset và trạng thái logic. Reference pose không đồng nghĩa sequence đang phát. |
| Tay chân xoắn, vai bị gãy, bàn chân lún | Kiểm tra reference pose, bone orientation, skin weights, tỷ lệ và retarget pose/chains; chọn đúng Skeleton chưa đủ để đảm bảo chất lượng. |
| Có bước đi nhưng Actor không di chuyển theo hướng mong muốn | Phân biệt **in-place animation** và **root motion**; việc áp root motion lên Actor/Character còn phụ thuộc cấu hình extraction và animation/gameplay, không chỉ sự tồn tại của Skeleton. |
| Gọi Play Animation nhưng state machine ngừng chạy | Play Animation có thể thay chế độ animation của component; quay lại **Use Animation Blueprint** nếu muốn Anim Blueprint tiếp tục điều khiển. |

## 10. Ghi nhớ

**Skeleton** tổ chức và định danh **bone**; **Skeletal Mesh** chứa **hình học được skin** theo bone; **Animation Sequence** lưu **chuyển động của bone theo thời gian**. Ba asset phối hợp qua **SkeletalMeshComponent** và hệ thống animation khi game chạy.

Khi gặp lỗi hoạt ảnh, hãy xác định đúng lớp dữ liệu trước: **sai cây bone hoặc liên kết rig → xem Skeleton**; **hình nhân vật biến dạng xấu → xem Skeletal Mesh, skin weights và reference pose**; **chuyển động/timeline chưa đúng → xem Animation Sequence**; **chọn động tác sai hoặc không chuyển trạng thái → xem Animation Blueprint và cấu hình component**. Cách tách bạch này giúp làm việc hiệu quả hơn khi phát triển trò chơi Unreal Engine bằng Blueprint và C++.
