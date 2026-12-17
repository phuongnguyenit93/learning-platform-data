# Thiết kế State Machine cùng điều kiện chuyển hoạt ảnh

Trong Unreal Engine, nhân vật thường có nhiều hoạt ảnh cho cùng một hệ thống di chuyển: đứng yên, đi bộ, chạy, bắt đầu nhảy, đang ở trên không và tiếp đất. Nếu chỉ phát từng Animation Sequence theo lệnh riêng lẻ, nhân vật dễ đổi tư thế đột ngột, phát sai hoạt ảnh khi trạng thái vật lý thay đổi hoặc mắc kẹt ở cuối một đoạn animation. **Animation State Machine** trong **Animation Blueprint (AnimBP)** giúp xác định tư thế nào được phát và thời điểm chuyển từ tư thế này sang tư thế khác bằng các **Transition Rule**.

Bài học thuộc chương **Hoạt ảnh nhân vật** của lộ trình phát triển trò chơi bằng **Unreal Engine với Blueprint và C++**. Ví dụ xuyên suốt là nhân vật góc nhìn thứ ba có khả năng đi, chạy, nhảy và rơi khỏi mép nền. Ta sẽ thiết kế một State Machine vận hành được, giải thích các điều kiện chuyển, rồi kiểm tra những tình huống dễ phát sinh lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **State**, **Transition**, **Transition Rule**, **Blend Space** và **Animation Blueprint**, cũng như vai trò của chúng trong Gameplay Framework.
2. Thu thập tốc độ di chuyển và trạng thái đang rơi/nhảy của **Character** để điều khiển AnimBP.
3. Dựng State Machine cho **Grounded → JumpStart → InAir → Land → Grounded**, kèm đường xử lý khi nhân vật bước khỏi mép nền.
4. Thiết lập điều kiện chuyển dựa trên biến trạng thái, vận tốc và thời gian còn lại của animation; chọn thời gian blend hợp lý.
5. Gỡ lỗi khi điều kiện chuyển không kích hoạt, chuyển quá sớm/quá muộn, hoạt ảnh bị lặp hoặc chuyển trạng thái liên tục.

## 2. State Machine nằm ở đâu trong hệ thống animation?

Một đường đi dữ liệu điển hình:

~~~text
Input / Gameplay (đi, chạy, nhảy)
            │
            ▼
Character + CharacterMovementComponent
   Velocity, MovementMode, IsFalling
            │
            ▼
Animation Blueprint: cập nhật biến
   GroundSpeed, VerticalSpeed, bIsFalling
            │
            ▼
AnimGraph → SM_Locomotion
   State + Transition Rule + Blend
            │
            ▼
Final Animation Pose → Skeletal Mesh
~~~

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Character/CharacterMovementComponent** | Quyết định chuyển động và trạng thái vật lý thực tế. | Vận tốc ngang, tốc độ rơi, chế độ di chuyển. |
| **Animation Blueprint** | Đọc dữ liệu nhân vật, tính biến animation và sinh pose cuối cùng. | Cập nhật **GroundSpeed** và **bIsFalling**. |
| **State** | Chứa nguồn pose đang phát: Sequence Player, Blend Space Player hoặc một nhánh pose phức tạp. | **Grounded**, **JumpStart**, **InAir**, **Land**. |
| **Transition** | Liên kết hai state và điều khiển sự pha trộn pose khi đổi state. | **InAir → Land**. |
| **Transition Rule** | Biểu thức Boolean quyết định có được phép bắt đầu transition hay không. | **NOT bIsFalling**. |
| **Blend Space** | Trộn nhiều animation liên tục theo tham số, thường nằm **bên trong một state**. | Nội suy **Idle/Walk/Run** theo tốc độ. |

**Phân biệt hai kiểu blend:** Blend Space liên tục chọn tỷ trọng các hoạt ảnh theo tốc độ *bên trong* **Grounded**; **Transition Blend** làm mượt pose *khi chuyển giữa* **Grounded** và **JumpStart**, hoặc giữa các state khác. Tăng thời gian transition không sửa được mọi lỗi chọn sai animation trong Blend Space.

State Machine là **logic trình bày hoạt ảnh**, không thay thế trạng thái gameplay. Ví dụ, việc nhân vật thực sự chạm đất do CharacterMovement quyết định; rule trong AnimBP chỉ quan sát kết quả đó để phát hoạt ảnh tiếp đất. Không nên lấy animation đã chạy đến đâu làm nguồn duy nhất quyết định nhân vật có được nhảy hay không.

## 3. Chuẩn bị tài nguyên và kiến trúc state

Giả sử nhân vật **BP_ThirdPersonCharacter** dùng một **Skeletal Mesh** và bộ animation tương thích cùng Skeleton (hoặc đã retarget đúng):

| Tài nguyên minh họa | Kiểu | Thiết lập |
|---|---|---|
| **A_Idle**, **A_Walk**, **A_Run** | Animation Sequence | Chuyển động mặt đất, thường lặp. |
| **A_JumpStart** | Animation Sequence | Đoạn bật khỏi mặt đất, **không lặp**. |
| **A_JumpLoop** | Animation Sequence | Pose/chu trình trên không, có thể lặp. |
| **A_Land** | Animation Sequence | Đoạn chạm đất, **không lặp**. |
| **BS_GroundMove** | Blend Space 1D | Trộn Idle/Walk/Run theo **GroundSpeed**. |
| **ABP_Character** | Animation Blueprint | Chứa State Machine **SM_Locomotion**. |

Các tên trên chỉ là tên minh họa; đổi theo quy ước của dự án. Với **Blend Space 1D**, bạn có thể đặt trục **Speed** từ **0 đến 450 cm/s**, mẫu **Idle = 0**, **Walk = 180**, **Run = 450**. Đây là số liệu *ví dụ*, cần điều chỉnh theo tốc độ thực tế của **CharacterMovement** và nhịp chuyển động của clip. Unreal dùng xấp xỉ **centimet** làm đơn vị chiều dài mặc định, vì vậy vận tốc có đơn vị cm/s.

Tại **Content Browser**, tạo **Animation Blueprint** cho Skeleton của nhân vật; trong **AnimGraph**, tạo **State Machine** tên **SM_Locomotion** và nối output của máy trạng thái vào **Output Pose**. Trong state **Grounded**, dùng **Blend Space Player** phát **BS_GroundMove** với đầu vào **GroundSpeed**. Trong ba state còn lại, dùng **Sequence Player** tương ứng.

### Sơ đồ đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> Grounded
    Grounded --> JumpStart: Đang trên không và tốc độ Z > 0
    Grounded --> InAir: Đang trên không và tốc độ Z <= 0
    JumpStart --> InAir: Vẫn trên không và JumpStart gần hết
    JumpStart --> Land: Đã chạm đất
    InAir --> Land: Đã chạm đất
    Land --> Grounded: Land gần hết và vẫn ở mặt đất
~~~

**Grounded** duy trì Idle/Walk/Run bằng Blend Space, vì vậy không cần tạo ba state riêng với nhiều đường chuyển Idle ↔ Walk ↔ Run. **JumpStart** và **Land** là hoạt ảnh một lần; **InAir** duy trì pose trên không. Đường **Grounded → InAir** xử lý tình huống nhân vật *bước hụt khỏi mép nền* và không thực hiện động tác bật nhảy.

Đây là cấu trúc cơ sở để học cơ chế State Machine. Khi phát triển game có double jump, trượt, leo, bơi, bị hất văng hoặc tấn công trên không, cần bổ sung state hoặc tách các hệ thống bằng State Machine, Animation Layer, Slot/Montage thích hợp.

## 4. Cập nhật dữ liệu điều khiển trong Animation Blueprint

Tạo ba biến trong **ABP_Character**:

| Biến | Kiểu | Cách tính | Ý nghĩa |
|---|---|---|---|
| **GroundSpeed** | Float | Độ dài thành phần XY của **Velocity** | Tốc độ di chuyển ngang, dùng cho Blend Space. |
| **VerticalSpeed** | Float | Thành phần **Z** của **Velocity** | Dương khi đi lên, âm khi đi xuống; giúp nhận biết pha bật nhảy. |
| **bIsFalling** | Boolean | **CharacterMovement → Is Falling** | **True** khi đang ở movement mode Falling, thường bao gồm nhảy và rơi. |

### Cách làm bằng Blueprint

1. Trong **Event Blueprint Update Animation** của AnimBP, lấy **Try Get Pawn Owner**. Đảm bảo kết quả hợp lệ trước khi sử dụng; khi xem trước animation trong editor, owner có thể chưa tồn tại.
2. Lấy **Get Velocity** của Pawn/Character, đưa vào **Vector Length XY** để gán **GroundSpeed**, và tách thành phần **Z** để gán **VerticalSpeed**.
3. Nếu owner là **Character**, lấy **Character Movement** rồi gọi **Is Falling**, gán **bIsFalling**.
4. Trong **AnimGraph**, kết nối **GroundSpeed** tới tham số của **BS_GroundMove**; trong mỗi **Transition Rule**, đọc các biến phù hợp.

Có thể cache Character reference sau **Blueprint Initialize Animation** và kiểm tra lại tính hợp lệ khi cập nhật. Với AnimBP của UE5 có tối ưu cập nhật animation đa luồng, hãy dùng **Property Access** và cách cập nhật thread-safe được phiên bản engine hỗ trợ khi đưa dữ liệu vào đường đánh giá song song; không tùy tiện gọi hàm đọc/sửa Actor từ bất kỳ thread animation nào. Phiên bản UE, parent class và cách cấu hình AnimBP có thể khiến tên node hoặc vị trí menu hơi khác nhau.

**Không thay GroundSpeed bằng độ lớn toàn bộ Velocity**: khi rơi thẳng đứng, vận tốc Z lớn sẽ khiến Blend Space mặt đất hiểu nhầm rằng nhân vật đang chạy nhanh. Cũng không nên đặt **bIsFalling = VerticalSpeed < 0**: ở đầu cú nhảy, Z thường dương dù nhân vật đã rời đất.

### Cách làm tương đương bằng C++ (tùy chọn)

Khi cần dùng chung dữ liệu giữa nhiều Animation Blueprint hoặc giảm logic lặp trong Event Graph, có thể tạo lớp **UAnimInstance** riêng. Ví dụ sau minh họa việc đọc dữ liệu ở **NativeUpdateAnimation**; thay **YOURPROJECT_API** bằng macro export của module C++ thực tế và đặt đúng tên file:

~~~cpp
// CharacterLocomotionAnimInstance.h
#pragma once

#include "Animation/AnimInstance.h"
#include "CharacterLocomotionAnimInstance.generated.h"

UCLASS()
class YOURPROJECT_API UCharacterLocomotionAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
    float GroundSpeed = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
    float VerticalSpeed = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
    bool bIsFalling = false;

protected:
    virtual void NativeUpdateAnimation(float DeltaSeconds) override;
};
~~~

~~~cpp
// CharacterLocomotionAnimInstance.cpp
#include "CharacterLocomotionAnimInstance.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

void UCharacterLocomotionAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
    Super::NativeUpdateAnimation(DeltaSeconds);

    const ACharacter* Character = Cast<ACharacter>(TryGetPawnOwner());
    if (!IsValid(Character))
    {
        GroundSpeed = 0.0f;
        VerticalSpeed = 0.0f;
        bIsFalling = false;
        return;
    }

    const FVector Velocity = Character->GetVelocity();
    GroundSpeed = Velocity.Size2D();
    VerticalSpeed = Velocity.Z;

    const UCharacterMovementComponent* Movement = Character->GetCharacterMovement();
    bIsFalling = Movement && Movement->IsFalling();
}
~~~

Sau khi biên dịch, đặt parent class của AnimBP thành **UCharacterLocomotionAnimInstance** (hoặc tạo AnimBP từ class này), rồi dùng ba biến được lộ cho Blueprint trong State Machine. Đoạn mẫu dùng **NativeUpdateAnimation** trên đường cập nhật thông thường; nếu chuyển sang **NativeThreadSafeUpdateAnimation**, phải thiết kế lại việc truy cập dữ liệu Actor sao cho hợp lệ với thread. Mẫu này không tự xử lý replication, root motion hoặc các mode như bơi/leo.

## 5. Viết điều kiện chuyển hoạt ảnh

Mở **SM_Locomotion**, kéo dây giữa hai state theo sơ đồ và **nhấp đúp mũi tên transition** để mở **Transition Rule**. Trong graph của rule, ghép biểu thức Boolean rồi nối vào **Can Enter Transition** (kết quả rule). Mỗi lần máy trạng thái đánh giá, rule trả về **true** nghĩa là đường chuyển đó có thể bắt đầu.

Giả sử **JumpStartNearEnd** và **LandNearEnd** là cách viết ngắn cho điều kiện **Time Remaining (ratio)** của animation một lần nhỏ hơn hoặc bằng **0,15** (còn tối đa 15% thời lượng). Trong editor, dùng node thời gian còn lại của sequence liên quan hoặc tùy chọn **Automatic Rule Based on Sequence Player in State** nếu cấu trúc state phù hợp; tên node và khả năng truy cập tùy ngữ cảnh graph/phiên bản UE.

| Transition | Rule minh họa | Vì sao cần |
|---|---|---|
| **Grounded → JumpStart** | **bIsFalling AND VerticalSpeed > 0** | Vừa rời đất theo hướng đi lên, phát động tác bật nhảy. |
| **Grounded → InAir** | **bIsFalling AND VerticalSpeed <= 0** | Rơi khỏi nền hoặc đi xuống, bỏ qua clip bật nhảy. |
| **JumpStart → InAir** | **bIsFalling AND JumpStartNearEnd** | Hoàn thành gần hết đoạn bật nhảy rồi duy trì pose trên không. |
| **JumpStart → Land** | **NOT bIsFalling** | Chạm đất sớm trước khi JumpStart phát hết; tránh giữ pose nhảy. |
| **InAir → Land** | **NOT bIsFalling** | CharacterMovement xác nhận đã chạm đất. |
| **Land → Grounded** | **NOT bIsFalling AND LandNearEnd** | Phát gần hết đoạn tiếp đất rồi quay lại Idle/Walk/Run. |

Ví dụ **A_JumpStart** dài **0,24 giây** và thời gian còn lại là **0,02 giây** thì tỉ lệ còn lại là **0,02 / 0,24 ≈ 0,083**. Điều kiện **Time Remaining (ratio) <= 0,15** đạt; nếu nhân vật vẫn ở trên không, rule **JumpStart → InAir** được phép chạy. Các ngưỡng **0,15**, **0** và tốc độ mẫu trong bài chỉ là điểm xuất phát để chỉnh theo asset thực tế, không phải hằng số bắt buộc cho mọi trò chơi.

### Chú ý khi nhiều transition có thể đúng

Trong ví dụ này, hai đường từ **Grounded** loại trừ nhau theo dấu của **VerticalSpeed**, còn hai đường ra khỏi **JumpStart** loại trừ nhau theo **bIsFalling**. Thiết kế điều kiện rõ ràng như vậy tránh phụ thuộc vào thứ tự ưu tiên transition khi nhiều rule đồng thời trả về **true**.

Với dự án phức tạp hơn, hãy bổ sung điều kiện cho các lối đi bị thiếu. Chẳng hạn, nếu cho phép nhân vật **nhảy ngay trong animation Land**, cần đường **Land → JumpStart** hoặc **Land → InAir** theo trạng thái nhảy thực tế. Nếu game có **launch/knockback** làm vận tốc Z dương, điều kiện **VerticalSpeed > 0** không còn tương đương với “người chơi chủ động nhảy”: khi đó dùng tín hiệu nhảy riêng từ gameplay (chẳng hạn sự kiện **OnJumped** được quản lý thành một cờ/ngữ cảnh cập nhật đúng vòng đời) và xử lý cả trường hợp rơi khỏi mép.

Không nên làm các phép ghi trạng thái hoặc kích hoạt gameplay có side effect trong Transition Rule. Rule có thể được đánh giá nhiều lần; chúng nên là các biểu thức đọc dữ liệu tương đối đơn giản và có thể lặp lại an toàn.

## 6. Điều chỉnh blend, loop và nhịp chuyển động

**Thiết lập loop:** bật loop cho animation nền tảng như **A_Idle**, **A_Walk**, **A_Run** và thường cả **A_JumpLoop**; tắt loop với **A_JumpStart** và **A_Land**. Nếu A_Land lặp, animation có thể phát lặp lại cho đến khi rule được thỏa, tạo cảm giác nhân vật tiếp đất nhiều lần.

**Transition Blend Duration:** thử khoảng **0,08–0,15 giây** cho nhiều chuyển động nhanh trong ví dụ, sau đó chỉnh theo tốc độ nhân vật, chiều dài clip và cảm giác điều khiển. Đây là giá trị tham khảo, không phải cấu hình bắt buộc. Blend quá ngắn dễ giật tư thế; blend quá dài có thể làm động tác bật nhảy hoặc chạm đất mất độ rõ nét. Đường **InAir → Land** thường cần phản hồi ngay lúc CharacterMovement báo tiếp đất, còn **Land → Grounded** cần cân nhắc để không cắt mất pha hấp thụ lực.

**Thời gian còn lại và blending:** rule dựa trên thời gian còn lại thường được đặt ở cuối clip một lần. Nếu transition cần khoảng **0,10 giây** để pha pose, đừng tự động hiểu điều kiện **Time Remaining = 0** là lựa chọn tốt nhất: quá muộn có thể khiến pose cuối bị giữ đột ngột. Cần xem đồng thời thời điểm bắt đầu transition và độ dài blend trên chính animation đang dùng.

**Độ mượt locomotion:** khi Blend Space có mẫu Idle tại **0**, Walk tại **180**, Run tại **450 cm/s**, ở **320 cm/s** vị trí nằm giữa Walk và Run, khoảng **52%** quãng trục từ Walk tới Run: **(320 − 180) / (450 − 180) ≈ 0,52**. Đây chỉ là vị trí nội suy trên trục, chưa phản ánh đầy đủ hiệu ứng smoothing, rate scaling hoặc thiết lập blend của asset. Hãy dùng khả năng preview của Blend Space để kiểm tra bước chân; nếu chân trượt, xem lại nhịp clip, tốc độ CharacterMovement và các kỹ thuật đồng bộ animation.

**Root motion:** nếu animation trực tiếp di chuyển nhân vật bằng root motion, vận tốc và nhịp tiếp đất có thể khác cách vận hành của clip *in-place* dùng CharacterMovement. Cần thống nhất nguồn điều khiển di chuyển, cấu hình root motion của asset/AnimBP và transition phù hợp. Bài thực hành dưới đây giả định dùng clip **in-place** cho locomotion.

## 7. Thực hành: dựng và kiểm tra một vòng nhảy hoàn chỉnh

**Bối cảnh:** nhân vật dùng Blend Space mặt đất, có nút nhảy, một bục cao đủ để rơi xuống và các clip Idle, Walk, Run, JumpStart, JumpLoop, Land đã tương thích Skeleton.

1. **Tạo Blend Space mặt đất.** Đặt ba animation tại các mốc tốc độ; preview khi kéo tham số từ 0 lên tốc độ chạy. Kiểm tra nhân vật không đứng khựng ở giữa dải tốc độ.
2. **Tạo AnimBP và biến điều khiển.** Gán AnimBP cho Skeletal Mesh của Character. Khi chạy PIE, mở AnimBP và chọn **Debug Filter / Debug Object** là instance nhân vật đang điều khiển để quan sát biến; kiểm tra **GroundSpeed ≈ 0** khi đứng yên, tăng khi chạy.
3. **Dựng bốn state.** Grounded phát BS_GroundMove; JumpStart, InAir và Land phát ba Sequence Player. Đánh dấu loop đúng như phần 6.
4. **Tạo sáu transition.** Nhập các rule trong bảng phần 5. Ở transition dùng thời gian còn lại, chọn đúng **Sequence Player** của state nguồn; một số node thời gian chỉ xuất hiện khi đang chỉnh đúng transition graph.
5. **Chỉnh blend và chạy thử.** Bắt đầu với blend khoảng 0,1 giây, thử nhảy từ đứng yên, nhảy khi chạy và bước khỏi bục. Quan sát state đang hoạt động, thời điểm chuyển và ảnh hưởng lên pose cuối.
6. **Đối chiếu trạng thái vật lý.** Khi JumpStart hoặc InAir đang phát, **bIsFalling** phải phản ánh MovementMode tương ứng. Khi chạm đất, state cần đi qua **Land** rồi về **Grounded**.

### Tình huống kiểm thử và kỳ vọng

| Tình huống | Dữ liệu nổi bật | Chuỗi state kỳ vọng |
|---|---|---|
| Đứng yên rồi đi/chạy | GroundSpeed: 0 → tăng; bIsFalling = false | Ở **Grounded**, Blend Space chuyển Idle → Walk → Run. |
| Nhảy từ mặt đất | bIsFalling = true, VerticalSpeed > 0 | **Grounded → JumpStart → InAir**. |
| Rơi khỏi mép bục | bIsFalling = true, VerticalSpeed <= 0 | **Grounded → InAir**, không phát JumpStart. |
| Rơi xuống và chạm đất | bIsFalling: true → false | **InAir → Land → Grounded**. |
| Nhảy rất thấp, chạm đất sớm | bIsFalling = false khi JumpStart chưa hết | **JumpStart → Land**, không mắc ở JumpStart. |
| Di chuyển ngay sau tiếp đất | GroundSpeed > 0, bIsFalling = false | Sau **Land**, **Grounded** phát tư thế đi/chạy tương ứng. |

Nếu muốn kiểm tra điều kiện bằng số, hãy đặt breakpoint trong Blueprint hoặc xem giá trị khi debug AnimBP. Ví dụ tại thời điểm nhảy, **GroundSpeed = 190 cm/s**, **VerticalSpeed = +420 cm/s**, **bIsFalling = true**: Grounded chuyển sang JumpStart. Khi đạt ngưỡng gần hết JumpStart và vẫn trên không, chuyển sang InAir; khi **bIsFalling = false**, chuyển sang Land. Nếu nhân vật đi bộ trong Grounded ở **190 cm/s**, Blend Space phải phát gần vùng mẫu Walk.

### Những lỗi thường gặp và cách tìm nguyên nhân

| Hiện tượng | Nguyên nhân nên kiểm tra | Cách xử lý |
|---|---|---|
| AnimBP luôn ở Idle hoặc T-pose | AnimBP chưa gán cho mesh, Skeleton không khớp, GroundSpeed không cập nhật, pose output chưa nối. | Xem Animation Mode/Anim Class trên mesh, kiểm tra Skeleton, AnimGraph output và Debug Object. |
| Nhân vật chạy trên không | Dùng tổng độ lớn Velocity cho Blend Space hoặc không có đường vào InAir. | Dùng **Size2D**; kiểm tra **bIsFalling** và các rule ra khỏi Grounded. |
| Nhảy nhưng phát pose rơi ngay | VerticalSpeed không còn dương khi animation đọc được, hoặc rule nhận biết JumpStart không phù hợp với gameplay. | Xem giá trị tại frame chuyển; dùng cờ/sự kiện nhảy được đồng bộ đúng nếu cần phân biệt nhảy chủ động với rơi. |
| Mắc ở JumpStart hoặc Land | Clip một lần đang loop, rule dựa thời gian không lấy đúng Sequence Player, hoặc transition không có lối thoát. | Tắt loop, kiểm tra Time Remaining và đường chuyển khi chạm đất sớm. |
| Liên tục rung giữa hai state | Các rule chồng lấn, dữ liệu dao động sát ngưỡng, hoặc thời gian blend không phù hợp. | Làm điều kiện loại trừ nhau, thêm hysteresis/cooldown nếu có ngưỡng tốc độ, kiểm tra thứ tự transition. |
| Chân trượt, pose giật khi vào chạy | Tốc độ Blend Space không khớp CharacterMovement, asset không đồng bộ nhịp chân, blend quá ngắn/dài. | Hiệu chỉnh trục speed, preview blend, cân nhắc **Sync Groups/Sync Markers** cho các chu trình bước chân. |
| Client mạng khác thấy animation sai | Biến chỉ được gán từ sự kiện local, hoặc trạng thái gameplay phụ thuộc dữ liệu chưa có trên client. | Ưu tiên suy ra locomotion từ movement đã đồng bộ; replicate các tín hiệu gameplay riêng khi thực sự cần. |

Để gỡ lỗi, mở **Anim Blueprint Editor** trong lúc **Play In Editor (PIE)**, chọn đúng instance qua **Debug Filter**, theo dõi **Active State**, các rule và biến nguồn. Có thể dùng các công cụ debug animation của phiên bản UE đang dùng để ghi lại thời điểm thay đổi state. Nếu nhìn thấy biến cập nhật đúng nhưng state không chuyển, hãy khoanh vùng vào rule, transition graph, cài đặt loop và đường nối state.

## 8. Quy tắc thiết kế khi mở rộng

**Giữ điều kiện gần với trạng thái gameplay có thể quan sát.** **IsFalling** thể hiện trạng thái vật lý, trong khi **VerticalSpeed** hỗ trợ suy đoán hướng chuyển động; chúng không đồng nghĩa với “đã nhấn nút nhảy”. Nếu cần phân biệt jump, double jump và knockback, nhận tín hiệu rõ ràng từ Character/ability system và quản lý vòng đời của tín hiệu đó.

**Đảm bảo các tình huống bị ngắt có đường thoát.** Animation một lần có thể bị gián đoạn bởi chạm đất sớm, bị đẩy khỏi nền, teleport hoặc đổi MovementMode. Với cơ chế cho phép nhảy lại ngay sau tiếp đất, thêm transition từ Land nếu gameplay thực sự cho phép. Khi sử dụng **Conduit**, dùng nó để gom điều kiện ra nhiều nhánh có ý nghĩa, tránh tạo đồ thị đường nối rối.

**Tách locomotion khỏi hành động không cùng nhiệm vụ.** Di chuyển thường hợp với State Machine và Blend Space; tấn công, reload, tương tác một lần có thể phù hợp với **Animation Montage** và Slot, sau đó kết hợp bằng Animation Layer/pose blending tùy hệ thống. Không cần thêm một state cho mọi clip nếu điều đó làm tăng số transition khó bảo trì.

**Quan tâm hiệu năng.** Cập nhật những biến thực sự cần cho animation và ưu tiên dữ liệu có sẵn thay vì cast, tìm Actor hoặc tính toán nặng lặp lại trong nhiều rule. Xem xét Property Access, Animation Fast Path, cập nhật thread-safe và Animation Budget/Update Rate Optimization tùy cấu trúc dự án và phiên bản UE; luôn đo bằng profiler trước khi tối ưu phức tạp.

## 9. Bài tập tự làm và đáp án đối chiếu

**Bài tập A — Thêm hai nhịp locomotion.** Thay **Grounded** bằng ba state **Idle**, **Walk**, **Run**, giữ hệ thống nhảy. Đặt điều kiện đi/chạy dùng ngưỡng tốc độ có khoảng đệm, ví dụ:

- **Idle → Walk:** GroundSpeed > 15 cm/s.
- **Walk → Idle:** GroundSpeed < 8 cm/s.
- **Walk → Run:** GroundSpeed > 300 cm/s.
- **Run → Walk:** GroundSpeed < 270 cm/s.

Tạo đường chuyển vào animation trên không từ mọi state mặt đất có thể rời nền. Sau đó so sánh số đường nối và độ dễ bảo trì với phương án **một Grounded + Blend Space**. Ngưỡng trên chỉ minh họa kỹ thuật **hysteresis**: ngưỡng vào và ra khác nhau để giảm rung khi tốc độ dao động.

**Bài tập B — Chặn phát nhảy khi bước khỏi mép.** Cho nhân vật chạy khỏi một bục rồi rơi xuống. Giải thích vì sao chỉ dùng **bIsFalling** cho đường **Grounded → JumpStart** sẽ làm nó phát nhầm động tác nhảy. Thử bộ điều kiện có **VerticalSpeed**, sau đó nêu trường hợp vẫn sai nếu gameplay có launch/knockback hướng lên.

**Bài tập C — Tiếp đất rồi nhảy ngay.** Bổ sung đường từ **Land** sang state trên không khi CharacterMovement cho phép nhân vật rời mặt đất trước khi clip Land kết thúc. Kiểm tra không xảy ra xung đột đồng thời với rule **Land → Grounded**, và quan sát xem transition blend có cắt động tác bất thường không.

**Tự đối chiếu:** A minh họa việc tách từng gait khiến nhiều transition hơn; khoảng đệm 15/8 và 300/270 hạn chế dao động. B yêu cầu phân biệt *đang Falling* với *chủ động bắt đầu nhảy*; vận tốc Z chỉ là tín hiệu gần đúng nên hệ thống phức tạp cần sự kiện/cờ gameplay riêng. C đòi hỏi rule ra khỏi Land có tính loại trừ hoặc ưu tiên rõ, dựa trên trạng thái vật lý hiện tại thay vì bắt người chơi đợi clip kết thúc.

## 10. Checklist hoàn thành

- [ ] AnimBP được gán đúng Skeletal Mesh và nối **SM_Locomotion** vào **Final Animation Pose**.
- [ ] **GroundSpeed** lấy từ vận tốc **XY**, **bIsFalling** lấy từ CharacterMovement; debug cho thấy cập nhật đúng.
- [ ] **Grounded** blend Idle/Walk/Run theo tốc độ thật; JumpStart/Land không loop.
- [ ] Đường nhảy, bước khỏi mép nền, chạm đất sớm và tiếp đất bình thường đều có transition hợp lệ.
- [ ] Transition Rule đọc dữ liệu mà không gây side effect; các đường có thể cùng xuất phát không xung đột ngoài ý muốn.
- [ ] Thời điểm **Time Remaining** và **Blend Duration** đã được chạy thử cùng clip thực tế.
- [ ] Không có state kẹt, chuyển liên tục hoặc animation sai khi nhảy trong lúc chạy.

Khi các kiểm thử trên đạt, State Machine đã có nền tảng để mở rộng sang chạy nước rút, crouch, double jump, montage chiến đấu hoặc hệ thống animation theo lớp mà vẫn giữ đường đi dữ liệu và điều kiện chuyển rõ ràng.
