# Thiết lập Camera Component, Spring Arm và tránh camera xuyên môi trường

> **Trọng tâm bài học:** Camera nhìn xuyên một vách trong phòng triển lãm chưa chắc là lỗi của mesh, cũng chưa chắc được sửa bằng cách tăng bán kính probe. **Nguyên tắc cốt lõi:** Tách nơi tạo góc nhìn, nơi giải quyết khoảng cách camera và dữ liệu va chạm mà truy vấn thật sự nhìn thấy; sau đó kiểm tra đúng rig đang làm view target.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lắp một Camera Component vào socket cuối Spring Arm và chỉ ra bên chịu trách nhiệm ghi vị trí của camera.
2. Phân biệt chiều dài tự nhiên của arm, vị trí mong muốn chưa sửa collision và vị trí camera thực tế.
3. Kiểm tra query collision, trace channel, response và hình học va chạm trước khi điều chỉnh thông số cảm giác.
4. Đặt offset đúng nơi, phân tích tác động của góc xoay và không dùng relative transform của camera để lách probe.
5. Thiết kế ca kiểm chứng cho tường, góc phòng, trần thấp, vật mỏng và camera lag mà không hứa một thiết lập ngăn mọi trường hợp xuyên.
6. Ghi riêng kết quả đọc code, kết quả build và quan sát trong engine, thay vì chép bảng kỳ vọng thành bằng chứng đã chạy.

Bài thuộc chương **Input và camera** trong module Unreal Engine với Blueprint và C++. Sản phẩm học tập là **GalleryBoomLab**: một đại diện khách tham quan đứng tại các điểm đánh dấu trong hành lang triển lãm, được nhìn từ camera thứ ba. Ta chuyển đại diện giữa các trạm cố định để cô lập bài toán camera. Mẫu không triển khai CharacterMovement, không dùng thân Pawn để chứng minh chống xuyên khi đi bộ, không làm camera chiến đấu hay mô phỏng thiết bị ngoài đời.

**Mốc kỹ thuật:** quy trình editor hướng tới UE 5.6. Một số trang API của Epic trong bài được ghim UE 5.5 và được ghi rõ ở liên kết; cần đối chiếu header của engine cài đặt trước khi build. Mã và cấu hình dưới đây là thiết kế để người học tích hợp. **Chưa có phiên Unreal thực tế build, chạy PIE, đo frame time hoặc kiểm chứng hình ảnh cho fixture này.** 

## 1. Ba trách nhiệm khác nhau

Camera Component mang góc nhìn, projection/FOV; nó không tự là rigid body đẩy khỏi tường. Kiểm tra camera **thực sự làm view target**, không chỉ biểu tượng trong editor. [UCameraComponent — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/UCameraComponent?application_version=5.5)

Spring Arm quản lý điểm gắn con, có thể rút lại khi bị cản. Epic cũng nêu nó không loại bỏ mọi tình huống xuyên. Vì thế mục tiêu là thiết lập và nghiệm thu đúng phạm vi, không hứa một checkbox giải quyết mọi hình học. [Using Spring Arm Components — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-spring-arm-components-in-unreal-engine?application_version=5.6)

Phân biệt cấu hình natural length, điểm unfixed chưa sửa collision và vị trí camera thực. Camera rút không có nghĩa TargetArmLength tự đổi. Mesh nhìn kín cũng không chứng minh query thấy nó; volume vô hình lại có thể cản. [Collision Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6)

## 2. Dự đoán hình học và ranh giới của probe

Baseline dùng cm, root cao 90, arm cao thêm 60, pitch/yaw/roll0, length300, TargetOffset/SocketOffset0, camera local0 và lag tắt. Ở Open root(600,0,90), pivot(600,0,150), điểm camera chưa cản là(300,0,150). Ở Wall, pivot(0,0,150), unfixed(−300,0,150).

Vách tâm X=−180, dày 20 có mặt gần X=−170. Với radius 12, mô hình hộp lý tưởng cho tâm camera xấp xỉ −158. Đây là dự đoán hình học, **không phải assertion bit-exact**; giữ dung sai và dữ liệu engine thực.

SocketOffset=(0,40,0) là ca khác. Phân biệt offset cuối arm với TargetOffset đầu arm trong world space; dùng SocketOffset thay việc dời camera con nếu muốn query tính cả dạt vai. [USpringArmComponent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent?application_version=5.5)

Probe cầu không bao toàn view frustum. FOV/aspect/near plane có thể làm ảnh cần đánh giá riêng dù tâm ngoài vách. Radius nhỏ thiếu đệm; radius lớn có thể rút sớm ở khe hẹp. Không radius nào sửa query Ignore hay view target sai; 12 chỉ là dữ kiện của ca.

## 3. Query phải thấy đúng hình học

Vách baseline dùng simple box collision, Static, Simulate Physics=false, Custom preset, WorldStatic, **Query Only**, Camera=Block. Physics Only/NoCollision không cung cấp đúng vai trò spatial query. Không cần overlap/hit event cho oracle arm. [Collision Response Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6)

Kiểm tra theo thứ tự: view target→attachment→collision test→ProbeChannel→query của vách→Camera response→geometry→offset/lag. Response Pawn không thay Camera. Mỗi ca đổi một biến; đừng đổi channel, tăng radius và kéo camera cùng lúc rồi mất nguyên nhân.

Tủ kính trong suốt không tự có nghĩa camera nên xuyên. Proxy volume nếu cần phải là artifact có đặc tả và ca riêng, không là khối vô hình đặt tùy tiện.

## 4. Sản phẩm mẫu: camera hành lang triển lãm GalleryBoomLab

### 4.1. Cây component

```text
AGalleryBoomRig (APawn)
└── RigRoot
    ├── VisitorBody (chỉ hiển thị, NoCollision)
    └── CameraBoom (local Z=60)
        └── FollowCamera (socket cuối arm, local transform 0)
```

Không có movement component. Chuyển trạm là teleport chẩn đoán, không là thuật toán đi bộ. Muốn thay bằng Character thật cần ca riêng cho capsule, vận động, animation và mạng.

### 4.2. Trạm và giá trị đầu

| Trạm | Root world cm | Mục đích | Góc arm ban đầu |
| --- | --- | --- | --- |
| Open | (600,0,90) | Không có cản trong hành lang probe | (0,0,0) |
| Wall | (0,0,90) | Lùi camera vào vách sau | (0,0,0) |
| Corner | (0,600,90) | Giao hai vách khi xoay yaw 45° | (0,0,0), đổi riêng sau |
| Ceiling | (600,600,90) | Hướng camera sau lên gần trần thấp | (0,0,0), đổi pitch −15° sau |

Baseline cho mọi lượt sạch là length=300, radius=12, SocketOffset=0, collision test bật, lag tắt, FOV=80. API ConfigureBoom có tham số bEnableCollision; driver ở mục 7.3 gán O/P cho ca đối chứng tắt/bật. Chỉ dùng đường ấy trong ca có tên và ghi flag thực trong sample; nó không phải nút “sửa chống xuyên”. Ca độc lập vẫn phải Reset rồi chọn lại trạm, còn C03→C04 cố ý giữ cùng trạm để đối chiếu.

### 4.3. API điều khiển có phạm vi

Các lệnh gồm SelectStation, SetOrbitDegrees, ConfigureBoom, SetLocationLag, ResetCameraBaseline và ReadCameraSample. Chúng chỉ đổi rig theo miền đã định hoặc trả snapshot. ConfigureBoom có flag tắt query **chỉ để đối chứng**, không là giải pháp sản phẩm. API không đổi collision của vách, tự chọn map hoặc tạo camera thay thế khi setup sai.

### 4.4. Revision của lệnh khác sequence của mẫu

CommandRevision tăng khi nhận thay đổi; SampleSequence tăng khi chụp mẫu. Hai sample cùng revision có thể khác khi lag hội tụ. Command mới bỏ sample cũ và đợi hai Tick rig, đọc trạng thái arm đã hoàn tất trước Tick lấy mẫu. Đây không là lời hứa lag ổn định sau hai frame; pause hoặc tắt Tick cũng có thể khiến chưa có sample mới.

### 4.5. Luồng giải quyết và quan sát

```mermaid
flowchart TD
    A["Lệnh debug từ Controller local"] --> B{"Rig sẵn sàng và Standalone"}
    B -->|Không| X["Trả lỗi, không sửa cấu hình"]
    B -->|Có| C{"Giá trị nằm trong miền"}
    C -->|Không| X
    C -->|Có| D["Áp cấu hình hoặc chọn trạm"]
    D --> E["Tăng revision, bỏ sample cũ"]
    E --> F["Spring Arm cập nhật điểm mong muốn"]
    F --> G{"Query gặp cản phù hợp"}
    G -->|Có| H["Áp phần rút camera"]
    G -->|Không| I["Giữ điểm theo thiết kế"]
    H --> J["Camera con theo socket"]
    I --> J
    J --> K["Rig Tick đọc lượt arm trước sau hàng rào lấy mẫu"]
    K --> L["Công bố snapshot quan sát"]
    L --> M["Controller in dữ liệu và đối chiếu case"]
```

Đường lỗi dừng trước tác động không đồng nghĩa mọi lỗi trên đời có rollback. Blueprint ngoài tự đổi attachment hoặc phá component giữa các lần kiểm tra nằm ngoài hợp đồng; khi validation phát hiện, fixture ngừng công bố sample và người học phải sửa setup.

### 4.6. Bàn giao một vòng sử dụng và các nhánh từ chối

Bộ sản phẩm đầu-cuối gồm bốn tệp native ở mục 5–7, ba Blueprint Rig/Controller/Mode, map L_GalleryBoomLab với hình học mục 8 và hồ sơ từng C01–C15. Người học vẫn phải dựng asset, build và chạy đúng ca; các khối source không phải binary đã được nghiệm thu. Baseline nhận root Open (600,0,90), arm local Z=60, length300/radius12, yaw/pitch0, không offset/lag và query Camera=Block trên vách.

Một vòng đối chiếu có thể đi C01 → C02 → C03 → C04: ghi mẫu Open, Reset/chọn Wall, lấy mẫu mới, tắt collision trên chính Wall rồi bật lại. C01 kỳ vọng unfixed gần (300,0,150); C02 kiểm tra camera rút so với unfixed; C03 là đối chứng query=false, C04 phải mang revision mới và trở lại cấu hình query=true. Đây là oracle cần thu, không phải log đã quan sát. Không dùng vị trí Open làm expected của Wall, không nhận một ảnh C03 xuyên vách như bằng chứng baseline thất bại.

Năm lựa chọn của sản phẩm:

1. **Pawn trạm thay vì Character đi bộ:** giảm nguyên nhân cạnh tranh, đổi lại chưa chứng minh body collision.
2. **Camera con có transform cục bộ bằng không:** dễ đối chiếu socket với camera, đổi lại mọi dạt vai phải đi qua cấu hình arm đã ghi.
3. **Lệnh có miền và revision:** ca sai bị chặn trước sửa, đổi lại công cụ không là editor camera tổng quát.
4. **Snapshot sau cập nhật:** người học không đọc lẫn cấu hình mới với endpoint cũ, đổi lại phải chấp nhận trạng thái WAITING.
5. **Geometry cube có thể tích:** oracle có thể dự đoán, đổi lại cần ca riêng cho asset và vận động phức tạp.

**Ngoại lệ trước và sau thay đổi:** Radius2/yaw200 bị chặn trước InvalidateForAcceptedCommand, nên không cấp revision mới. Ngược lại, SelectStation đã cấp revision và yêu cầu đổi transform trước khi kiểm tra hậu điều kiện; nếu không đạt thì bReady=false, không còn sample được phép dùng và không có lời hứa quay về trạm cũ. Dừng ca, giữ lỗi STATION_POSTCONDITION_FAILED cùng trạng thái thực; không lặp teleport hoặc bỏ validator để có ảnh cuối giống oracle.

**Biên của quyền quan sát:** VIEW_TARGET_NOT_RIG do driver báo và WAITING_FOR_BOOM_SAMPLE do rig báo không cùng nguyên nhân. Trường hợp đầu chưa cho phép đánh giá ảnh bằng số của rig; trường hợp sau chưa có mẫu được công bố cho lệnh mới. Chỉ tiêu thụ OutSample khi Read trả true, giữ revision/sequence của đúng lần đọc. Sample sau hàng rào vẫn là trạng thái arm đã hoàn tất trước Tick lấy mẫu, không là camera render cuối cùng của cùng frame và không chứng minh lag hội tụ.

## 5. Chuẩn bị module và điều kiện tích hợp

Tạo project C++ thử nghiệm với module GalleryBoomLab. Bốn tệp là GalleryBoomRig.h/.cpp và GalleryBoomMode.h/.cpp trong Source/GalleryBoomLab. Dùng dependency Core, CoreUObject, Engine ở Build.cs hiện có; không thay cả tệp hoặc xóa cấu hình target.

Macro GALLERYBOOMLAB_API phải khớp module thực; tên .generated.h khớp header và là include cuối của header. VisitorBody dùng cube cơ bản của engine, không cần nội dung tải ngoài. Build bằng toolchain của engine rồi giữ log đầu tiên; bài chưa có chứng cứ build.

## 6. Mã Pawn: một chủ ghi cấu hình, một nơi chụp mẫu

### 6.1. GalleryBoomRig.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "GalleryBoomRig.generated.h"

class UCameraComponent;
class USceneComponent;
class USpringArmComponent;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class EGalleryCameraStation : uint8
{
    Open, Wall, Corner, Ceiling
};

USTRUCT(BlueprintType)
struct FGalleryCameraSample
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    int32 CommandRevision = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 SampleSequence = 0;

    UPROPERTY(BlueprintReadOnly)
    EGalleryCameraStation Station = EGalleryCameraStation::Open;

    UPROPERTY(BlueprintReadOnly)
    FVector RootWorld = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector PivotWorld = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector UnfixedWorld = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector SocketWorld = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector CameraWorld = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FRotator TargetRotation = FRotator::ZeroRotator;

    UPROPERTY(BlueprintReadOnly)
    float NaturalLength = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float ProbeRadius = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    FVector SocketOffset = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    float CameraToUnfixed = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float CameraToSocket = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    bool bCollisionTestEnabled = false;

    UPROPERTY(BlueprintReadOnly)
    bool bCollisionFixApplied = false;

    UPROPERTY(BlueprintReadOnly)
    bool bLocationLagEnabled = false;
};

UCLASS()
class GALLERYBOOMLAB_API AGalleryBoomRig : public APawn
{
    GENERATED_BODY()

public:
    AGalleryBoomRig();

    virtual void Tick(float DeltaSeconds) override;

    UFUNCTION(BlueprintCallable, Category = "Gallery Camera Lab")
    bool SelectStation( EGalleryCameraStation NewStation, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery Camera Lab")
    bool SetOrbitDegrees( float PitchDegrees, float YawDegrees, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery Camera Lab")
    bool ConfigureBoom( float LengthCm, float RadiusCm, FVector NewSocketOffset, bool bEnableCollision,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery Camera Lab")
    bool SetLocationLag( bool bEnabled, float Speed, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery Camera Lab")
    bool ResetCameraBaseline(FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery Camera Lab")
    bool ReadCameraSample( FGalleryCameraSample& OutSample, FString& OutError) const;

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay( const EEndPlayReason::Type EndPlayReason) override;

private:
    bool CanOperate(FString& OutError) const;
    bool CanAcceptCommand(FString& OutError) const;
    bool HasExpectedAttachment(FString& OutError) const;
    void InvalidateForAcceptedCommand();
    void CaptureCameraSample();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gallery Camera Lab",
        meta = (AllowPrivateAccess = "true"))
    TObjectPtr<USceneComponent> RigRoot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gallery Camera Lab",
        meta = (AllowPrivateAccess = "true"))
    TObjectPtr<UStaticMeshComponent> VisitorBody;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gallery Camera Lab",
        meta = (AllowPrivateAccess = "true"))
    TObjectPtr<USpringArmComponent> CameraBoom;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Gallery Camera Lab",
        meta = (AllowPrivateAccess = "true"))
    TObjectPtr<UCameraComponent> FollowCamera;

    bool bReady = false;
    bool bHasSample = false;

    int32 CommandRevision = 0;
    int32 SampleSequence = 0;
    int32 QuietTicksRemaining = 0;

    EGalleryCameraStation CurrentStation = EGalleryCameraStation::Open;

    FGalleryCameraSample LastSample;
    FString LastSampleError = TEXT("NOT_READY");
};
```

### 6.2. Constructor và kiểm tra cấu trúc

```cpp
#include "GalleryBoomRig.h"

#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/SpringArmComponent.h"

AGalleryBoomRig::AGalleryBoomRig()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PrePhysics;

    bReplicates = false;
    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;
    AutoPossessPlayer = EAutoReceiveInput::Disabled;

    RigRoot = CreateDefaultSubobject<USceneComponent>(TEXT("RigRoot"));
    SetRootComponent(RigRoot);

    VisitorBody = CreateDefaultSubobject<UStaticMeshComponent>( TEXT("VisitorBody"));
    VisitorBody->SetupAttachment(RigRoot);
    VisitorBody->SetCollisionEnabled( ECollisionEnabled::NoCollision);
    VisitorBody->SetGenerateOverlapEvents(false);
    VisitorBody->SetRelativeScale3D( FVector(0.6f, 0.6f, 1.8f));

    CameraBoom = CreateDefaultSubobject<USpringArmComponent>( TEXT("CameraBoom"));
    CameraBoom->SetupAttachment(RigRoot);
    CameraBoom->SetRelativeLocation( FVector(0.0f, 0.0f, 60.0f));
    CameraBoom->SetRelativeRotation( FRotator::ZeroRotator);

    CameraBoom->TargetArmLength = 300.0f;
    CameraBoom->TargetOffset = FVector::ZeroVector;
    CameraBoom->SocketOffset = FVector::ZeroVector;
    CameraBoom->ProbeChannel = ECC_Camera;
    CameraBoom->ProbeSize = 12.0f;
    CameraBoom->bDoCollisionTest = true;

    CameraBoom->bUsePawnControlRotation = false;
    CameraBoom->bInheritPitch = true;
    CameraBoom->bInheritYaw = true;
    CameraBoom->bInheritRoll = false;

    CameraBoom->bEnableCameraLag = false;
    CameraBoom->bEnableCameraRotationLag = false;
    CameraBoom->CameraLagSpeed = 10.0f;
    CameraBoom->CameraLagMaxDistance = 40.0f;
    CameraBoom->bUseCameraLagSubstepping = true;
    CameraBoom->PrimaryComponentTick.TickGroup = TG_PostPhysics;

    FollowCamera = CreateDefaultSubobject<UCameraComponent>( TEXT("FollowCamera"));
    FollowCamera->SetupAttachment( CameraBoom, USpringArmComponent::SocketName);
    FollowCamera->SetRelativeLocation( FVector::ZeroVector);
    FollowCamera->SetRelativeRotation( FRotator::ZeroRotator);
    FollowCamera->SetRelativeScale3D(FVector::OneVector);
    FollowCamera->bUsePawnControlRotation = false;
    FollowCamera->SetFieldOfView(80.0f);

    CameraBoom->AddTickPrerequisiteActor(this);
}

bool AGalleryBoomRig::HasExpectedAttachment( FString& OutError) const
{
    OutError.Reset();

    if (!IsValid(RigRoot.Get())
        || !IsValid(VisitorBody.Get())
        || !IsValid(CameraBoom.Get())
        || !IsValid(FollowCamera.Get()))
    {
        OutError = TEXT("MISSING_COMPONENT");
        return false;
    }

    TArray<UCameraComponent*> Cameras;
    GetComponents<UCameraComponent>(Cameras);

    if (Cameras.Num() != 1
        || Cameras[0] != FollowCamera.Get())
    {
        OutError = TEXT("EXPECTED_ONE_CAMERA");
        return false;
    }

    if (CameraBoom->GetAttachParent() != RigRoot.Get()
        || FollowCamera->GetAttachParent()
            != CameraBoom.Get()
        || FollowCamera->GetAttachSocketName()
            != USpringArmComponent::SocketName)
    {
        OutError = TEXT("WRONG_CAMERA_ATTACHMENT");
        return false;
    }

    if (!GetActorScale3D().Equals( FVector::OneVector, 0.001f)
        || !CameraBoom->GetRelativeScale3D().Equals( FVector::OneVector, 0.001f)
        || !FollowCamera->GetRelativeScale3D().Equals( FVector::OneVector, 0.001f))
    {
        OutError = TEXT("UNSUPPORTED_RIG_SCALE");
        return false;
    }

    if (!CameraBoom->GetRelativeLocation().Equals( FVector(0.0f, 0.0f, 60.0f), 0.01f)
        || !CameraBoom->TargetOffset.IsNearlyZero(0.01f)
        || !FollowCamera->GetRelativeLocation()
            .IsNearlyZero(0.01f)
        || !FollowCamera->GetRelativeRotation()
            .IsNearlyZero(0.01f))
    {
        OutError = TEXT("UNSUPPORTED_LOCAL_OFFSET");
        return false;
    }

    if (CameraBoom->bUsePawnControlRotation
        || FollowCamera->bUsePawnControlRotation
        || CameraBoom->bEnableCameraRotationLag
        || CameraBoom->ProbeChannel != ECC_Camera)
    {
        OutError = TEXT("UNSUPPORTED_ROTATION_OR_CHANNEL");
        return false;
    }

    if (!CameraBoom->IsActive()
        || !FollowCamera->IsActive()
        || !CameraBoom->PrimaryComponentTick
            .IsTickFunctionEnabled())
    {
        OutError = TEXT("CAMERA_COMPONENT_NOT_UPDATING");
        return false;
    }

    return true;
}

bool AGalleryBoomRig::CanOperate( FString& OutError) const
{
    OutError.Reset();

    if (!IsInGameThread())
    {
        OutError = TEXT("GAME_THREAD_REQUIRED");
        return false;
    }

    const UWorld* World = GetWorld();

    if (!bReady || !IsValid(World)
        || !World->IsGameWorld()
        || World->GetNetMode() != NM_Standalone)
    {
        OutError = TEXT("STANDALONE_READY_WORLD_REQUIRED");
        return false;
    }

    return HasExpectedAttachment(OutError);
}

bool AGalleryBoomRig::CanAcceptCommand( FString& OutError) const
{
    if (!CanOperate(OutError))
    {
        return false;
    }

    if (CommandRevision == MAX_int32)
    {
        OutError = TEXT("COMMAND_REVISION_EXHAUSTED");
        return false;
    }

    return true;
}

void AGalleryBoomRig::InvalidateForAcceptedCommand()
{
    ++CommandRevision;
    bHasSample = false;
    LastSample = FGalleryCameraSample();
    LastSampleError = TEXT("WAITING_FOR_BOOM_SAMPLE");
    QuietTicksRemaining = 2;
}
```

Hai đoạn implementation trong mục 6.2–6.4 nối vào **cùng tệp GalleryBoomRig.cpp** theo thứ tự, không tạo ba bản định nghĩa lớp hoặc thêm ba tệp .cpp cùng tên lớp. Header và code không tự gán mesh: Blueprint chỉ định cube cho VisitorBody.

Bộ kiểm tra cố ý chặn camera con bị dời khỏi socket hoặc rig bị scale. Nó không sửa tự động một setup khác yêu cầu. Nếu muốn camera có relative offset thật, đó là một hợp đồng mới cần sửa validator và oracle, không chỉ xóa dòng kiểm tra vì nó bất tiện.

### 6.3. Các lệnh thay đổi rig

```cpp
void AGalleryBoomRig::BeginPlay()
{
    Super::BeginPlay();

    bReady = true;

    FString Error;
    if (!ResetCameraBaseline(Error))
    {
        bReady = false;
        LastSampleError = Error;
        UE_LOG(LogTemp, Warning, TEXT("[GalleryBoom] setup rejected: %s"), *Error);
        return;
    }

    if (!SelectStation( EGalleryCameraStation::Open, Error))
    {
        bReady = false;
        LastSampleError = Error;
        UE_LOG(LogTemp, Warning, TEXT("[GalleryBoom] initial station rejected: %s"), *Error);
    }
}

bool AGalleryBoomRig::SelectStation( EGalleryCameraStation NewStation, FString& OutError)
{
    if (!CanAcceptCommand(OutError))
    {
        return false;
    }

    FVector Destination;

    switch (NewStation)
    {
    case EGalleryCameraStation::Open:
        Destination = FVector(600.0f, 0.0f, 90.0f);
        break;

    case EGalleryCameraStation::Wall:
        Destination = FVector(0.0f, 0.0f, 90.0f);
        break;

    case EGalleryCameraStation::Corner:
        Destination = FVector(0.0f, 600.0f, 90.0f);
        break;

    case EGalleryCameraStation::Ceiling:
        Destination = FVector(600.0f, 600.0f, 90.0f);
        break;

    default:
        OutError = TEXT("UNKNOWN_STATION");
        return false;
    }

    InvalidateForAcceptedCommand();

    SetActorLocationAndRotation( Destination, FRotator::ZeroRotator, false, nullptr,
        ETeleportType::TeleportPhysics);

    CameraBoom->SetRelativeRotation( FRotator::ZeroRotator);

    if (!GetActorLocation().Equals(Destination, 0.01f))
    {
        bReady = false;
        LastSampleError = TEXT("STATION_POSTCONDITION_FAILED");
        OutError = LastSampleError;
        return false;
    }

    CurrentStation = NewStation;
    return true;
}

bool AGalleryBoomRig::SetOrbitDegrees( float PitchDegrees, float YawDegrees, FString& OutError)
{
    if (!CanAcceptCommand(OutError))
    {
        return false;
    }

    if (!FMath::IsFinite(PitchDegrees)
        || !FMath::IsFinite(YawDegrees)
        || PitchDegrees < -45.0f
        || PitchDegrees > 25.0f
        || YawDegrees < -180.0f
        || YawDegrees > 180.0f)
    {
        OutError = TEXT("ORBIT_OUT_OF_RANGE");
        return false;
    }

    InvalidateForAcceptedCommand();

    CameraBoom->SetRelativeRotation( FRotator(PitchDegrees, YawDegrees, 0.0f));

    return true;
}

bool AGalleryBoomRig::ConfigureBoom( float LengthCm, float RadiusCm, FVector NewSocketOffset,
    bool bEnableCollision, FString& OutError)
{
    if (!CanAcceptCommand(OutError))
    {
        return false;
    }

    if (!FMath::IsFinite(LengthCm)
        || !FMath::IsFinite(RadiusCm)
        || NewSocketOffset.ContainsNaN()
        || LengthCm < 180.0f
        || LengthCm > 500.0f
        || RadiusCm < 4.0f
        || RadiusCm > 24.0f
        || FMath::Abs(NewSocketOffset.X) > 0.01f
        || FMath::Abs(NewSocketOffset.Y) > 60.0f
        || NewSocketOffset.Z < -20.0f
        || NewSocketOffset.Z > 40.0f)
    {
        OutError = TEXT("BOOM_CONFIG_OUT_OF_RANGE");
        return false;
    }

    InvalidateForAcceptedCommand();

    CameraBoom->TargetArmLength = LengthCm;
    CameraBoom->ProbeSize = RadiusCm;
    CameraBoom->SocketOffset = NewSocketOffset;
    CameraBoom->bDoCollisionTest = bEnableCollision;

    return true;
}

bool AGalleryBoomRig::SetLocationLag( bool bEnabled, float Speed, FString& OutError)
{
    if (!CanAcceptCommand(OutError))
    {
        return false;
    }

    if (!FMath::IsFinite(Speed)
        || Speed < 1.0f
        || Speed > 30.0f)
    {
        OutError = TEXT("LAG_SPEED_OUT_OF_RANGE");
        return false;
    }

    InvalidateForAcceptedCommand();

    CameraBoom->bEnableCameraLag = bEnabled;
    CameraBoom->CameraLagSpeed = Speed;
    CameraBoom->CameraLagMaxDistance = 40.0f;
    CameraBoom->bUseCameraLagSubstepping = true;

    return true;
}

bool AGalleryBoomRig::ResetCameraBaseline( FString& OutError)
{
    if (!CanAcceptCommand(OutError))
    {
        return false;
    }

    InvalidateForAcceptedCommand();

    CameraBoom->TargetArmLength = 300.0f;
    CameraBoom->ProbeSize = 12.0f;
    CameraBoom->SocketOffset = FVector::ZeroVector;
    CameraBoom->bDoCollisionTest = true;
    CameraBoom->SetRelativeRotation( FRotator::ZeroRotator);

    CameraBoom->bEnableCameraLag = false;
    CameraBoom->CameraLagSpeed = 10.0f;
    CameraBoom->CameraLagMaxDistance = 40.0f;
    CameraBoom->bUseCameraLagSubstepping = true;
    FollowCamera->SetFieldOfView(80.0f);

    return true;
}
```

Cấu hình `bEnableCollision=false` chỉ phục vụ ca đối chứng có tên, không là bản sửa camera cho sản phẩm. Nó được ghi trong sample để người đọc không đem vị trí của ca tắt probe so với oracle bật probe. Reset trả flag về true; SelectStation **không reset** length/radius/lag nên ca độc lập phải Reset trước rồi mới chọn trạm.

Các lệnh kiểm tra toàn bộ miền trước thay đổi. Sai radius 2 hoặc yaw 200 trả false và không tăng revision. Nhưng lỗi hậu điều kiện chọn trạm xảy ra sau khi đã yêu cầu đổi transform: rig đi vào trạng thái không sẵn sàng, không hứa đã quay về trạm trước. Trường hợp ấy phải dừng ca và sửa setup, không bấm lại tới khi ảnh trông đúng.

### 6.4. Lấy mẫu có độ trễ chủ đích và kết thúc

```cpp
void AGalleryBoomRig::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    FString Error;
    if (!CanOperate(Error))
    {
        bHasSample = false;
        LastSampleError = Error;
        return;
    }

    if (QuietTicksRemaining > 0)
    {
        --QuietTicksRemaining;

        if (QuietTicksRemaining > 0)
        {
            return;
        }
    }

    CaptureCameraSample();
}

void AGalleryBoomRig::CaptureCameraSample()
{
    if (SampleSequence == MAX_int32)
    {
        bHasSample = false;
        LastSampleError = TEXT("SAMPLE_SEQUENCE_EXHAUSTED");
        return;
    }

    FGalleryCameraSample Sample;

    Sample.CommandRevision = CommandRevision;
    Sample.SampleSequence = ++SampleSequence;
    Sample.Station = CurrentStation;
    Sample.RootWorld = GetActorLocation();
    Sample.PivotWorld = CameraBoom->GetComponentLocation();

    Sample.UnfixedWorld = CameraBoom->GetUnfixedCameraPosition();

    Sample.SocketWorld = CameraBoom->GetSocketTransform( USpringArmComponent::SocketName,
            RTS_World).GetLocation();

    Sample.CameraWorld = FollowCamera->GetComponentLocation();

    Sample.TargetRotation = CameraBoom->GetTargetRotation();

    Sample.NaturalLength = CameraBoom->TargetArmLength;

    Sample.ProbeRadius = CameraBoom->ProbeSize;
    Sample.SocketOffset = CameraBoom->SocketOffset;

    Sample.CameraToUnfixed = FVector::Dist( Sample.CameraWorld, Sample.UnfixedWorld);

    Sample.CameraToSocket = FVector::Dist( Sample.CameraWorld, Sample.SocketWorld);

    Sample.bCollisionTestEnabled = CameraBoom->bDoCollisionTest;

    Sample.bCollisionFixApplied = CameraBoom->IsCollisionFixApplied();

    Sample.bLocationLagEnabled = CameraBoom->bEnableCameraLag;

    LastSample = Sample;
    LastSampleError.Reset();
    bHasSample = true;
}

bool AGalleryBoomRig::ReadCameraSample( FGalleryCameraSample& OutSample, FString& OutError) const
{
    OutSample = FGalleryCameraSample();

    if (!CanOperate(OutError))
    {
        return false;
    }

    if (!bHasSample)
    {
        OutError = LastSampleError;
        return false;
    }

    OutSample = LastSample;
    OutError.Reset();
    return true;
}

void AGalleryBoomRig::EndPlay( const EEndPlayReason::Type EndPlayReason)
{
    bReady = false;
    bHasSample = false;
    QuietTicksRemaining = 0;
    LastSample = FGalleryCameraSample();
    LastSampleError = TEXT("RIG_ENDED");

    Super::EndPlay(EndPlayReason);
}
```

`GetUnfixedCameraPosition` trả vị trí chưa áp phần dịch của collision test; nó không đồng nghĩa “vị trí camera khi tắt tất cả lag”. Vì vậy CameraToUnfixed ở đây đo độ lệch giữa camera component và điểm chưa sửa collision của cùng cấu hình đã cập nhật, không đo trực tiếp độ trễ cảm giác. [GetUnfixedCameraPosition — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent/GetUnfixedCameraPosition?application_version=5.5)

`IsCollisionFixApplied` cung cấp cờ cho phần collision displacement. Không dùng cờ false để khẳng định mọi pixel đều không bị xuyên hoặc mọi vật đều đã được probe. [IsCollisionFixApplied — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent/IsCollisionFixApplied?application_version=5.5)

Lấy socket bằng tên socket công bố của arm và world transform, không dùng một child index tùy tiện. Dữ liệu CameraToSocket là phép rà attachment của riêng fixture, không phải phép đo vật cản. [GetSocketTransform — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent/GetSocketTransform?application_version=5.5)

### 6.5. Đọc cam kết của sampler chính xác

Pawn Tick ở PrePhysics, arm ở PostPhysics và phụ thuộc Pawn. Không tạo dependency ngược từ Pawn vào component của chính nó. Sampler đọc **trạng thái component từ lượt arm đã hoàn tất trước đó**, không hứa quan sát camera cuối cùng của cùng frame. Hai Tick sau command tạo khoảng đợi bảo thủ để cấu hình có cơ hội đi qua arm trước khi công bố mẫu.

Cách bố trí này phù hợp hình học tĩnh và lệnh chẩn đoán rời rạc. Với lag, sample là chuỗi có độ trễ quan sát, không phải số đo latency của màn hình. Không có snapshot atomic toàn World, không có phép tự nhận “lag đã ổn định”. Nếu Blueprint ngoài đổi component sau lưng API, dữ liệu không còn thuộc hợp đồng của fixture.

Sau EndPlay không được gọi Rig cũ. Sample nói về component, còn driver xác nhận view target. `GetTargetRotation` cung cấp hướng arm đang lấy theo parent/flag, không thay bằng góc mesh. [GetTargetRotation — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent/GetTargetRotation?application_version=5.5)

## 7. GameMode và Blueprint điều khiển tối thiểu

### 7.1. GalleryBoomMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GalleryBoomMode.generated.h"

UCLASS()
class GALLERYBOOMLAB_API AGalleryBoomMode
    : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryBoomMode();
};
```

### 7.2. GalleryBoomMode.cpp

```cpp
#include "GalleryBoomMode.h"
#include "GalleryBoomRig.h"

AGalleryBoomMode::AGalleryBoomMode()
{
    DefaultPawnClass = AGalleryBoomRig::StaticClass();
}
```

Tạo `BP_GalleryBoomRig` kế thừa AGalleryBoomRig. Chọn VisitorBody, gán cube cơ bản cạnh gốc 100 cm, giữ relative location 0, rotation 0 và scale `(0.6,0.6,1.8)`. Không thêm camera thứ hai hoặc đặt camera con lệch socket.

Tạo `BP_GalleryBoomController` kế thừa PlayerController:

1. Ở BeginPlay, lấy `Get Pawn` của chính Controller và cast sang AGalleryBoomRig.
2. Nếu cast chưa có, không tạo Pawn thay thế; dùng một timer kiểm tra giới hạn tối đa 20 lần, mỗi 0,1 giây game.
3. Khi cast thành công, lưu tham chiếu Rig, clear timer setup và gọi `Set View Target with Blend` tới Rig với blend time 0.
4. Trước mỗi command, kiểm tra Rig hợp lệ và `Get View Target == Rig`. Nếu khác, báo VIEW_TARGET_NOT_RIG và chưa chạy case.
5. Không dùng SetViewTarget trên mỗi Tick; điều đó che một hệ thống khác đang giành camera.
6. Khi hết 20 lần chưa resolve, dừng setup và ghi NO_RIG. Không tiếp tục Poll vô hạn.
7. Clear timer setup khi EndPlay; không giữ instance giữa hai lượt PIE.

Timer setup ở đây chỉ là cơ chế chờ spawn có giới hạn của driver, không là cách chờ camera lag ổn định.

Tạo `BP_GalleryBoomMode` kế thừa AGalleryBoomMode, đặt:

- Default Pawn Class = BP_GalleryBoomRig.
- Player Controller Class = BP_GalleryBoomController.
- Các lớp khác giữ mặc định phù hợp project thử, không thêm camera director.

Trong World Settings của map thử, GameMode Override = BP_GalleryBoomMode. Không đặt thêm một Pawn cùng lớp trong Level; để GameMode tạo đúng một instance. PlayerStart nằm ngoài vách, nhưng fixture sẽ chọn Open ở BeginPlay theo dữ kiện của bài. Điều này là hành vi chẩn đoán có chủ đích, không là mẫu spawn cho sản phẩm.

### 7.3. Graph input và logger

Dùng key event **Pressed** ở Controller thử nghiệm, không nhánh giữ/lặp:

| Phím | Lệnh |
| --- | --- |
| 1/2/3/4 | ResetCameraBaseline; sau true chọn Open/Wall/Corner/Ceiling |
| Q/E/T | SetOrbitDegrees lần lượt (0,45)/(0,0)/(−15,0) |
| L/K | SetLocationLag true/false, speed 10 |
| O/P | ConfigureBoom(300,12,(0,0,0),false/true), O chỉ đối chứng |
| V | ConfigureBoom(300,12,(0,40,0),true) |
| B | ConfigureBoom(300,24,(0,0,0),true) |
| R | Đọc và in sample |

Mỗi command in tên/bool/Error. Với R: kiểm tra ViewTarget, gọi ReadCameraSample; false chỉ in lỗi, không diễn giải OutSample mặc định. True thì Break struct và Format Text các trường dưới trong **cùng một bản ghi**, không trộn sample:

```text
case=<driver ghi>
revision=<CommandRevision> sample=<SampleSequence> station=<Station>
root=<RootWorld> pivot=<PivotWorld>
unfixed=<UnfixedWorld> socket=<SocketWorld> camera=<CameraWorld>
rotation=<TargetRotation> length=<NaturalLength> radius=<ProbeRadius>
offset=<SocketOffset> query=<bCollisionTestEnabled>
fix=<bCollisionFixApplied> lag=<bLocationLagEnabled>
camera_to_unfixed=<CameraToUnfixed> camera_to_socket=<CameraToSocket>
```

Đây là format dự kiến, không là log thật. Nhấn R sau các Tick cần thiết; WAITING là chưa có mẫu mới, không đổi expected. Lưu output cùng case, cấu hình vách và ảnh đúng view.

## 8. Dựng hành lang thử bằng hình học có thể kiểm tra

### 8.1. Bốn vùng, không một map bí ẩn

Tạo map `L_GalleryBoomLab`. Dùng cube cơ bản có cạnh gốc 100 cm, rotation 0, scale theo **kích thước/100**. Ghi lại kích thước world thực sau scale; đừng nhập bảng kích thước cm vào ô scale.

| Actor | Tâm world cm | Kích thước world cm |
| --- | --- | --- |
| Floor | (250,300,−10) | (2000,1400,20) |
| WallBack | (−180,0,150) | (20,360,300) |
| CornerBack | (−180,600,150) | (20,400,300) |
| CornerSide | (−100,420,150) | (400,20,300) |
| CeilingSlab | (600,600,210) | (500,400,20) |

Mỗi vách và trần có simple box collision, Query Only, Camera=Block như mục 3. Floor cũng phải có query collision rõ ràng; ở baseline pivot/camera cao hơn mặt sàn nên không dự kiến cản arm ngang.

Giữ đường Open từ (600,0,150) tới (300,0,150) trống. Ghi mọi proxy vô hình và xác nhận collision thực nếu đổi asset, không giữ oracle chỉ theo tên actor.

### 8.2. Tách góc quay khỏi di chuyển thân

Ở Wall, yaw 0 đưa camera về phía −X và vào vách sau. Quay yaw 180 sẽ đưa camera sang phía +X, không còn là cùng đường query. Vì vậy muốn so sánh bật/tắt collision phải giữ yaw 0.

Ở Corner, nhấn Q đưa yaw tới 45°. Camera mong muốn nằm chéo phía −X/−Y, gặp vùng giao của hai vách. mục tiêu là không giải thích một lần rút camera hợp lệ thành lỗi đổi TargetArmLength.

Ở Ceiling, nhấn T cho pitch −15°. Với camera ở phía sau, đầu cuối có xu hướng cao hơn pivot; đó là ca khảo sát trần. Pitch +15 làm ca khác, không chứng minh query sai.

### 8.3. Xem collision, không chỉ xem material

Trước PIE, mở chế độ hiển thị collision thích hợp của editor hoặc kiểm tra simple collision của asset. Ghi ít nhất:

- Tên actor/component của vách.
- Bounds/kích thước và transform.
- Collision Enabled.
- Response với Camera.
- Có hình học query tại bề mặt dự kiến hay không.
- Có actor/volume khác cùng chắn đường không.

Nếu sử dụng viewport tự do hoặc Simulate mà chưa possess, không dùng khả năng camera editor bay xuyên làm bằng chứng của rig. Epic phân biệt ngữ cảnh camera PIE và camera SIE chưa possess trong phần collision. [Collision Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6)

## 9. Ma trận nghiệm thu: cấu hình, vị trí và hình ảnh là ba cổng

Các ca độc lập phải dùng Reset rồi chọn trạm tương ứng. Trừ ca lag, giữ lag tắt. Trừ ca SocketOffset, giữ offset 0. Trừ ca đối chứng, collision test bật.

| ID | Setup/hành động | Oracle cần đối chiếu |
| --- | --- | --- |
| C01 | Open baseline, chờ sample mới | Unfixed xấp xỉ (300,0,150); camera gần socket và unfixed; length vẫn 300 |
| C02 | Wall baseline | Camera rút về phía pivot so với unfixed; fix true trong cấu hình vách đúng; không ép vị trí bit-exact |
| C03 | Wall, ConfigureBoom với collision=false | Sample ghi query=false; không dùng ảnh xuyên của ca này báo baseline hỏng |
| C04 | Từ C03 bật lại collision, không đổi trạm | Revision mới; sau cập nhật camera trở lại nhánh có cản |
| C05 | Open, SocketOffset=(0,40,0) | Camera vẫn theo socket, không giữ oracle vị trí của C01 |
| C06 | Wall, radius 24 thay vì 12 | Ghi mức rút khác và ảnh; không suy “lớn hơn luôn đẹp hơn” |
| C07 | Corner rồi yaw45 | Đối chiếu cả hai vách; ghi camera/unfixed/fix và độ che chủ thể |
| C08 | Ceiling rồi pitch−15 | Kiểm tra trần đã được query và hướng nâng camera đúng cấu hình |
| C09 | Open, length180 và length500 trong hai lượt | NaturalLength đúng từng cấu hình; không cản ở đường đã xác nhận trống |
| C10 | Configure radius2 hoặc yaw200 | False, lỗi miền tương ứng, revision và cấu hình trước không bị đổi |
| C11 | Bật lag10, chuyển Open→Wall, lấy chuỗi sample | Cùng revision sau chuyển nhưng nhiều sequence; chưa coi sample đầu là hội tụ |
| C12 | Vách bản sao Camera=Ignore, giữ các thứ khác | Ghi ca cấu hình query khác; chứng minh Block Pawn không thay Camera |
| C13 | Blueprint camera con lệch local 30 | Setup/validation bị từ chối; không công bố sample hợp lệ |
| C14 | Driver đổi sang CameraActor khác | VIEW_TARGET_NOT_RIG; chưa nghiệm thu ảnh với số của rig |
| C15 | Kết thúc PIE rồi mở phiên mới | Dùng instance mới, không gọi qua Rig cũ; các sample ID chỉ thuộc phiên của chúng |

C02 có thể suy một vị trí tâm gần X=−158 với hộp lý tưởng ở mục 2, nhưng hồ sơ phải ghi vị trí engine thật. C06 không dùng cùng vị trí kỳ vọng ấy: bán kính đã đổi. Nếu C02 không rút, dừng ở kiểm tra query thay vì chạy tiếp tới C07 rồi phán góc tường “quá phức tạp”.

Một mẫu hồ sơ chưa chạy:

| Cổng | Bằng chứng cần lưu | Hiện có |
| --- | --- | --- |
| Native | Engine patch/build, target, UHT/compiler của bốn tệp | NOT RUN |
| Asset/map | Cây component, mode/controller, kích thước và query của vách | NOT RUN |
| Cấu hình | Bool/error, revision, các tham số của đúng ca | NOT RUN |
| Cập nhật | Sample sequence, camera/socket/unfixed cùng bản ghi | NOT RUN |
| Hình ảnh | Đúng view target, aspect/FOV đã ghi, vùng màn hình cần đánh giá | NOT RUN |
| Biên và kết thúc | Ca sai giá trị, offset, view target, instance mới | NOT RUN |

Nếu build chưa đạt, giữ các cổng runtime ở NOT RUN. Nếu không có sample vì setup chưa resolve hoặc component không cập nhật, đó chưa là kết quả camera collision. Muốn nhận một ca PASS cần cả điều kiện đầu và quan sát đúng loại, không chỉ một screenshot đẹp.

### 9.1. Cổng dừng và cách đọc hồ sơ chưa chạy

Mỗi hồ sơ ghi engine patch/build đầy đủ, target/configuration, NetMode, map, lớp runtime, tên ca và cấu hình đầu. Giữ sáu cổng ở trên là NOT RUN cho tới khi có chứng cứ của chính cổng ấy. Nếu UHT/compiler lỗi, lưu lỗi đầu tiên và dừng các cổng runtime; không chạy binary cũ rồi gắn ảnh cho source mới.

Khi có log Read=true, đối chiếu revision/sequence và cấu hình của cùng bản ghi trước khi đo CameraToUnfixed. Thêm một command để sửa setup làm ca có revision khác; snapshot cũ không trở thành bằng chứng của cấu hình mới. Nếu thiếu mẫu vì Tick bị pause/tắt hoặc component chưa cập nhật, không dùng output mặc định làm tọa độ và không đặt timeout tùy ý để kết luận probe thất bại.

C13 phải giữ lỗi cấu trúc và việc không công bố sample, không xóa validator. C14 phải giữ ViewTarget thực, không đổi camera mỗi Tick để che nơi giành quyền. Với C11, lưu chuỗi mẫu và ảnh theo mốc riêng; hai Tick chỉ là chính sách chờ của sampler, không cung cấp tiêu chí hội tụ hoặc phép đo độ trễ màn hình. Ca vật động, thay FOV/aspect và chuyển động Character thật cần setup/oracle riêng trước khi nhận đạt.

## 10. Lag và các trường hợp khó cần hợp đồng riêng

### 10.1. Làm mượt không phải sửa collision data

CameraLagSpeed điều khiển tốc độ camera tiến về mục tiêu khi location lag bật; số thấp và số cao tạo mức theo khác nhau. Fixture chấp nhận speed 1–30, không dùng 0 làm một chế độ mơ hồ. [CameraLagSpeed — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent/CameraLagSpeed?application_version=5.5)

CameraLagMaxDistance=40 giới hạn phần lag vị trí của mẫu, không là khoảng đệm bắt buộc tới mọi bức tường. API mô tả đây là giới hạn khoảng cách lag; đặt 0 mang ý nghĩa không áp giới hạn, không phải “lag bằng 0”. [CameraLagMaxDistance — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent/CameraLagMaxDistance?application_version=5.5)

C11 cố ý có teleport nên không đại diện cho cảm giác đi bộ liên tục. Nếu muốn nghiệm thu chuyển động thật, thêm đường di chuyển được ghi rõ, tốc độ, frame pacing và ca riêng. Không dùng teleport trạm rồi kết luận camera sẽ mượt trên mọi thiết bị.

### 10.2. Thứ tự cập nhật không thay chứng cứ

Epic mô tả tick group và prerequisite để điều phối cập nhật. Fixture đặt Pawn sớm, arm muộn và đọc kết quả đã có ở Tick sau; không tạo vòng phụ thuộc ngược. [Actor Ticking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6)

Một sample component chưa chứng minh camera manager không thêm view transform hoặc hệ khác không đổi camera. Driver phải xác nhận ViewTarget, còn sản phẩm mở rộng phải xác định ai sở hữu góc nhìn cuối.

### 10.3. Pivot, vật mỏng và vật động cần ca riêng

Pivot khởi tạo trong volume đặc không bảo đảm tự tìm được góc nhìn đẹp. Baseline chọn điểm neo ngoài vách; spawn sai phải sửa placement hoặc thiết kế fallback có điều kiện vào/ra rõ ràng, không giảm near clip để gọi đó là sửa query.

Với vật mỏng/một mặt, kiểm tra collision authoring và hướng tiếp cận. Với cửa động, giữ trace vị trí theo thời gian; C02 vách tĩnh không chứng minh cửa đóng nhanh. Khi lag, vật động và chuyển động thân cùng xuất hiện, tách biến để biết nguyên nhân.

FOV/aspect mới cũng cần ca hình ảnh riêng. Cùng tâm camera không đồng nhất vùng ảnh gần vách; không dùng một ProbeSize thay mọi tiêu chí thẩm mỹ.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân/hệ quả có thể kiểm tra | Cách xử lý trong fixture |
| --- | --- | --- |
| Camera xuyên vách dù có mesh | Vách thiếu query hoặc Ignore Camera; render bị nhầm với collision | Kiểm tra vách và C12 trước tăng radius |
| Bật Block Pawn nhưng camera vẫn không rút | Chọn sai response cho probe | Giữ ProbeChannel Camera và rà response Camera |
| Camera rút nhưng length vẫn 300 | Nhầm cấu hình tự nhiên với endpoint | So camera/unfixed và fix thay vì sửa length |
| Offset vai làm ảnh xuyên ở một phía | Camera con bị dời khỏi socket hoặc oracle cũ | Dùng SocketOffset và lập ca mới |
| Thân hình biến mất sát tường | Camera bị rút gần; yêu cầu đọc chủ thể chưa đủ | Ghi ảnh, không gọi việc rút hợp lệ là lỗi GC hay input |
| Probe24 rút sớm ở góc | Khoảng đệm lớn hơn thay hình học query | So C06/C07 theo cùng dữ kiện, chọn bằng tiêu chí |
| Cờ fixfalse nhưng ảnh vẫn sai | Sai view target, query không thấy vật hoặc vấn đề frustum | Kiểm tra cả driver, query và ảnh; cờ không là chứng nhận toàn cảnh |
| R ngay sau command báo WAITING | Sampler chưa qua hàng rào Tick | Chờ mẫu mới, không in output mặc định |
| Lag bật mà sample đầu chưa tới đích | Đang quan sát chuỗi hội tụ | Ghi nhiều sequence; không đặt hạn hai frame cho lag |
| Cùng một phím tạo nhiều command | Binding lặp hoặc dùng Held thay Pressed | Chỉ một Controller và nhánh Pressed của driver |
| Camera rung dù vách tĩnh | Nhiều nguồn ghi hoặc lag/rotation ngoài baseline | Tắt nguồn ngoài, trở về ca sạch trước tuning |
| Blueprint thêm camera thứ hai | Chọn component không còn đơn nghĩa | Sửa cấu trúc, không bỏ validator để đi tiếp |
| Sau PIE gọi Rig cũ | Nhầm instance phiên trước với hiện hành | Resolve lại Pawn của Controller mới |
| Tắt collision làm ảnh hết giật rồi nhận “đã sửa” | Đã bỏ yêu cầu tránh vách, không sửa nguyên nhân | Ghi đúng ca đối chứng và phục hồi probe |

## 12. Bài thực hành độc lập

Không dùng các snapshot ở ví dụ làm câu trả lời cho dữ kiện mới. Trình bày phép tính, điều kiện hoặc ca kiểm chứng của riêng từng bài.

### Bài 1. Ba vị trí và một tham số

Một mẫu ghi NaturalLength=300, Unfixed=(−300,0,150), Camera=(−158,0,150), Socket=(−158,0,150), fix=true. Tính CameraToUnfixed và CameraToSocket. Có được nói TargetArmLength đã tự đổi thành158 không?

### Bài 2. Vách nhìn kín

Vách opaque có Query Only, Pawn=Block, Camera=Ignore. Probe dùng Camera, lag tắt. Nêu thứ cần sửa nếu đặc tả yêu cầu vách cản camera; giải thích vì sao tăng radius chưa giải quyết nguyên nhân.

### Bài 3. Lệnh sai và mẫu cũ

Rig có revision12, sample88. ConfigureBoom với radius2 bị từ chối. Sau đó một lệnh yaw45 hợp lệ được nhận. Mô tả revision, khả năng đọc mẫu ngay và điều mà hai Tick tiếp theo không chứng minh khi lag bật.

### Bài 4. Chọn đúng offset

Một đề xuất đẩy FollowCamera local Y=50, giữ SocketOffset=0 rồi xóa validator để hết lỗi. Hãy phản biện và nêu một bản sửa phù hợp hợp đồng dạt vai của mẫu.

### Bài 5. Probe và ảnh

Hai cấu hình có cùng tâm camera ngoài vách, một cấu hình FOV80 và một cấu hình FOV110. Có được dùng kết quả tọa độ của cấu hình đầu nhận cấu hình sau không? Lập ít nhất ba dữ kiện cần lưu để kiểm tra ảnh.

### Bài 6. Đánh giá báo cáo

Một báo cáo chỉ có ảnh SIE bay xuyên vách, không có view target, sample hay collision data; kết luận “Spring Arm không hoạt động, cần tắt probe và giảm near clip”. Chỉ ra ít nhất bốn thiếu sót và thứ tự kiểm tra đầu tiên.

## 13. Câu hỏi tự kiểm tra

1. Camera Component và Spring Arm có cùng nhiệm vụ không?
2. NaturalLength có phải khoảng cách camera thực luôn đạt không?
3. Response Pawn có thay được response Camera không?
4. Vì sao camera con của fixture phải ở socket với transform bằng không?
5. TargetOffset và SocketOffset có được thay cho nhau mà giữ oracle không?
6. GetUnfixedCameraPosition có nghĩa đã tắt mọi lag không?
7. IsCollisionFixApplied=false có chứng minh toàn ảnh không xuyên không?
8. WAITING_FOR_BOOM_SAMPLE có phải một kết quả collision thất bại không?
9. Vì sao C11 không chứng minh camera mượt khi Character đi bộ?
10. Build thành công có đủ nhận mọi ca runtime PASS không?

## 14. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** CameraToUnfixed=142 cm, CameraToSocket=0. NaturalLength vẫn 300; hai khoảng cách đọc từ mẫu mô tả endpoint và phần chênh, không thay cấu hình. Mẫu chỉ hợp lệ khi các tọa độ đến từ cùng revision/sequence.

**Bài 2.** Đổi response Camera thành Block trong ca có chủ đích và giữ query geometry đúng. Radius không khiến một đối tượng đang bị channel bỏ qua tự trở thành blocker. Pawn=Block giải thích một tương tác khác.

**Bài 3.** Lệnh sai giữ revision12 và sample88 còn có thể đọc nếu không có thay đổi khác. Yaw hợp lệ tăng revision13, vô hiệu sample cũ và làm lần đọc ngay trả WAITING. Qua hàng rào có thể có sample mới, nhưng chưa chứng minh lag đã hội tụ, hình ảnh đẹp hoặc tất cả vật cản đã được kiểm tra.

**Bài 4.** Việc xóa validator che sai hợp đồng attachment. Trả camera local về0, dùng ConfigureBoom với SocketOffset=(0,50,0), giữ collision bật, rồi lập oracle mới. Đồng thời kiểm tra ảnh tại vách/góc, không nhận từ vị trí của baseline 0.

**Bài 5.** Không. Cần lưu FOV, aspect/viewport, near-clip/projection có liên quan, transform/sample cùng frame quan sát, hình học vách và ảnh đúng view target. Cùng tâm không đồng nhất vùng ảnh gần bề mặt; phải có ca hình ảnh cho cấu hình 110.

**Bài 6.** Thiếu chứng cứ đang dùng rig, thiếu component attachment, thiếu query/channel/geometry, thiếu cấu hình probe/lag và không có log build/sample. Bắt đầu từ đúng phiên PIE/Standalone và view target, sau đó cấu trúc rig, collision test, query/response của vách rồi offset/lag. Camera SIE tự do không thay phép thử Pawn. Tắt probe đổi yêu cầu, near clip không sửa query.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Camera cung cấp góc nhìn; arm quản lý điểm gắn theo cấu hình và cản trở trong hợp đồng của nó.
2. Không. Có collision, offset hoặc lag thì vị trí thực cần đọc riêng.
3. Không. Probe dùng channel nào phải kiểm tra response của channel đó.
4. Để camera thực khớp endpoint được arm giải quyết và phép đối chiếu không bị một offset ngoài luồng làm sai.
5. Không. Chúng tác động ở vị trí/hệ tọa độ khác; phải tính và kiểm chứng lại.
6. Không. API nói về việc chưa áp collision displacement, không là công tắc mọi dạng damping.
7. Không. Nó không kiểm chứng view target, toàn frustum hay mọi query geometry.
8. Không. Chưa có mẫu của command mới, nên chưa đủ dữ kiện kết luận.
9. Fixture teleport giữa trạm và không có CharacterMovement; một chuỗi ấy không đại diện đường đi liên tục.
10. Không. Build chỉ qua cổng tích hợp native; map/query/hình ảnh/biên cần bằng chứng riêng.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi engine patch/build, target và module/macro thực của bốn tệp.
- [ ] Chỉ có một Pawn được tạo bởi mode và một camera trên rig.
- [ ] Camera gắn đúng socket, local transform đúng baseline.
- [ ] Driver xác nhận view target, không tranh ghi camera mỗi Tick.
- [ ] Đã lưu transform và query collision của từng vách/trần.
- [ ] Phân biệt NaturalLength, UnfixedWorld và CameraWorld trong cùng mẫu.
- [ ] Giữ từng ca độc lập đúng reset, trạm, góc, radius và lag.
- [ ] Không đọc output mặc định của một lần Read thất bại như vị trí thật.
- [ ] Không nhận hai Tick là bằng chứng lag ổn định.
- [ ] Có cả case cấu hình sai và đối chứng collision tắt được ghi tên.
- [ ] Đánh giá hình ảnh riêng cho FOV/aspect và geometry được hỗ trợ.
- [ ] Kết thúc dùng instance cũ sau EndPlay, bắt đầu phiên mới sạch.
- [ ] Giữ NOT RUN cho ca chưa có engine thực thi và lưu lỗi đầu tiên.

## 16. Tài liệu tham khảo chính thức

Các nguồn là tài liệu Epic dùng để tra hợp đồng, không chứng nhận fixture riêng đã build. Liên kết 5.5 cần đối chiếu header khi tích hợp trên 5.6; source, map, số đo dự đoán và bài tập của GalleryBoomLab là thiết kế học tập của bài.

1. [Using Spring Arm Components — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-spring-arm-components-in-unreal-engine?application_version=5.6): vai trò camera boom và giới hạn tránh xuyên.
2. [USpringArmComponent — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/USpringArmComponent?application_version=5.5): thuộc tính arm, offset và query.
3. [UCameraComponent — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/UCameraComponent?application_version=5.5): component góc nhìn.
4. [Collision Response Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): query và trace response.
5. [Collision Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6): tương tác collision và ngữ cảnh kiểm tra.
6. [Actor Ticking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): tick group và dependency.

Các API đo unfixed/socket/fix, hướng mục tiêu và hai thuộc tính lag đã được dẫn ngay tại phần sử dụng, đều ghim UE 5.5. Chúng không thay log build hay số đo của project.
