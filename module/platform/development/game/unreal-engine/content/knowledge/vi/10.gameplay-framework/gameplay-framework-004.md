# Pawn, Character và lựa chọn đại diện cho người chơi

> **Trọng tâm bài học:** Chọn lớp đại diện từ cách người chơi hiện diện và tương tác trong thế giới, không từ hình dáng của mesh. **Nguyên tắc cốt lõi:** Tách hợp đồng vận động, quyền điều khiển và điểm nhìn: hướng dẫn viên đi bộ cần hợp đồng khác trạm quan sát đứng yên, dù cả hai lần lượt được cùng một PlayerController điều khiển.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Actor, Pawn, Character và Controller bằng trách nhiệm, không chỉ bằng cây kế thừa.
2. Chọn Character khi cần vận động dựa trên capsule đứng và CharacterMovement, hoặc chọn Pawn khi cần một đại diện có hợp đồng khác.
3. Tách nhận ý định, thay đổi camera và di chuyển thân đại diện thành ba đường xử lý riêng.
4. Tích hợp một ca có Character đi bộ và Pawn quan sát cố định, rồi chuyển possession mà không tạo lại đại diện.
5. Giải thích vì sao AddMovementInput không tự làm một Pawn cơ sở di chuyển, và vì sao chuyển camera chưa phải chuyển quyền điều khiển.
6. Lập tiêu chí kiểm chứng lớp, component, possession và vị trí; không dùng một ảnh nhìn giống đúng để thay cho các tiêu chí ấy.

## 1. Đặt bài toán trước khi chọn lớp

Trong chương **Gameplay Framework**, ta xây một phòng triển lãm ảo có hai cách trải nghiệm: hướng dẫn viên đi trên sàn, chạm tường, rơi/nhảy; và trạm quan sát có thân cố định, chỉ điều chỉnh camera. Cùng một người chơi lần lượt điều khiển hai đại diện; chuyển chế độ không hủy hoặc tạo lại chúng.

Mục tiêu là chọn đúng hợp đồng, không chứng minh Pawn nhanh hoặc ít bộ nhớ hơn Character. Không có phép đo hiệu năng trong bài.

Hướng dẫn khái niệm dùng Epic UE 5.6; một số API ghim 5.5 được ghi rõ. Bộ mã dành cho project C++ `AvatarLab`, **chưa được build, chạy PIE, thử mạng hay đóng gói ở đây**. Kết quả dưới đây là kỳ vọng cần kiểm chứng.

Ca giới hạn một người, Standalone, game thread; không có AI, save/load, streaming, đổi map hoặc respawn. Các giới hạn giúp tách nguyên nhân, không phải giới hạn khả năng chung của engine.

## 2. Bốn câu hỏi để đọc Gameplay Framework

### 2.1. Actor: thứ gì tham gia World?

Một biển chỉ dẫn chỉ được người chơi nhìn hoặc tương tác thường bắt đầu bằng Actor. Có mesh hoặc camera không tự tạo yêu cầu được possess. Nếu trạm chỉ là cảnh trí để guide đi ngang qua, Actor có thể đủ; trong bài, trạm là một **chế độ đại diện được điều khiển**, nên chọn Pawn.

### 2.2. Pawn: đại diện nào được điều khiển?

Pawn là nền cho đại diện có thể được Controller possess; nó không ép hình thể hay thuật toán locomotion. Đại diện không nhất thiết có mesh nhìn thấy. [Pawn — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/pawn-in-unreal-engine?application_version=5.6)

Trạm cần possession và góc nhìn riêng, nhưng không cần tìm sàn, rơi, nhảy hay gia tốc đi bộ. APawn cho phép định nghĩa đúng hợp đồng đó. Pawn vẫn có thể di chuyển nếu được thiết kế thêm cơ chế thích hợp; gọi input lên Pawn cơ sở chưa tự tạo ra cơ chế ấy.

### 2.3. Character: cần hợp đồng đi bộ nào?

Character kế thừa Pawn, thêm capsule, thành phần skeletal mesh và CharacterMovementComponent. Mô hình vận động này phù hợp đại diện đứng theo trục dọc. [Characters — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/characters-in-unreal-engine?application_version=5.6)

Guide cần đi trên sàn, chạm tường, rơi và nhảy, nên chọn Character. Hộp trực quan vẫn có thể dùng hợp đồng này; mô hình người ngồi cố định chưa chắc cần nó. Thành phần skeletal mesh không tự có asset, animation hoặc dáng đi đúng.

### 2.4. Controller: ý định ở đâu?

PlayerController điều phối ý định người chơi; AIController dành cho AI. Quan hệ mặc định là một Controller điều khiển một Pawn tại một thời điểm. [Controllers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/controllers-in-unreal-engine?application_version=5.6)

Driver đặt trong Controller để phím chọn đại diện vẫn tồn tại sau bàn giao, và chỉ gửi WASD tới thân hiện hành. Không bật hai input driver trong hai Pawn. Đây là quyết định của ca có chuyển đại diện, không phải quy tắc mọi game phải đặt toàn bộ input ở Controller.

## 3. Ma trận lựa chọn theo yêu cầu

| Nhu cầu | Điểm bắt đầu | Điều phải thiết kế |
| --- | --- | --- |
| Biển cố định không được possess | Actor | Tương tác/hiển thị |
| Đi bộ, rơi, nhảy với capsule đứng | Character | Cấu hình CharacterMovement và collision |
| Trạm cố định được possess | Pawn | Góc nhìn và cách diễn giải input |
| Đại diện có locomotion khác | Pawn và cơ chế vận động phù hợp | Thuật toán, collision và kiểm chứng riêng |
| Xem camera tạm nhưng vẫn điều khiển thân cũ | Actor/camera và view target | Chính sách camera, không nhất thiết Pawn mới |

Nếu trạm chỉ còn là vật tương tác mà người chơi đi bộ quanh nó, yêu cầu possession đã đổi; xem lại mô hình trước khi thêm Pawn.

### 3.1. Hai điều không tương đương

**Camera và điều khiển:** nhìn từ station không chứng minh đang possess station. Nếu GetPawn vẫn là guide, WASD có thể vẫn đi vào guide.

**Input và dịch vị trí:** AddMovementInput đóng góp ý định. Pawn cơ sở không tự biến nó thành vận động; cần phần xử lý thích hợp. [AddMovementInput — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn/AddMovementInput?application_version=5.5)

Trong ca, không thêm Tick để làm trạm chạy: nó phải đứng yên. Nếu cần trạm di chuyển, đó là yêu cầu mới, không phải sửa một lỗi mặc định của Pawn.

## 4. Hợp đồng của phòng triển lãm thử nghiệm

### 4.1. Đối tượng và quyền tạo

Ca có ba lớp native chính và một GameMode nhỏ:

| Lớp | Lớp nền | Vai trò |
| --- | --- | --- |
| AWalkingGalleryGuide | ACharacter | Thân đi bộ được GameMode tạo tại PlayerStart |
| AFixedGalleryStation | APawn | Thân trạm được đặt đúng một instance trong Level |
| AExhibitAvatarController | APlayerController | Nhận phím, chọn đại diện và gửi lệnh |
| AGalleryAvatarGameMode | AGameModeBase | Chọn lớp Controller và lớp Pawn mặc định của ca |

Không đặt thêm một hướng dẫn viên vào Level. GameMode chịu trách nhiệm tạo nó. Nếu đồng thời đặt một Character và cho GameMode tạo một Character khác, việc “lúc thì điều khiển cái này, lúc thì cái kia” là lỗi cấu hình, không phải Pawn và Character cùng loại.

Mã chọn đại diện yêu cầu đúng một hướng dẫn viên và đúng một trạm trong World thử nghiệm. Có hai instance cùng lớp thì lệnh đổi bị từ chối, không chọn phần tử đầu tiên tùy ý.

### 4.2. Phím và cách hiểu

| Phím | Khi đang ở hướng dẫn viên | Khi đang ở trạm |
| --- | --- | --- |
| W / S | Đi theo trục world +X / −X | Thay pitch của camera trong giới hạn |
| D / A | Đi theo trục world +Y / −Y | Thay yaw tương đối của camera |
| Space | Bắt đầu nhảy; thả phím dừng yêu cầu giữ nhảy | Không gọi Jump |
| 1 | Lấy lại hướng dẫn viên | Chuyển sang đúng hướng dẫn viên cũ |
| 2 | Chuyển sang trạm | Giữ nguyên trạm, không tạo instance |
| R | Không làm gì | Đưa góc camera về −20° pitch, 0° yaw |

Bài cố định hai trục đi bộ theo World để loại một biến gây nhiễu: “W” không đổi hướng chỉ vì camera đã xoay trong chế độ khác. Đây không phải bộ điều khiển third-person hoàn chỉnh. Muốn camera-relative movement, phải thiết kế thêm cách dựng hướng từ ControlRotation và kiểm thử chuyển chế độ.

Driver đọc trạng thái phím trực tiếp để ca không phụ thuộc bộ asset Enhanced Input của một template. Nó không phải khuyến nghị bỏ Enhanced Input trong sản phẩm có remapping, nhiều thiết bị hoặc accessibility. Chọn driver thử nghiệm đơn giản không thay đổi quyết định Character/Pawn.

### 4.3. Bất biến cần đối chiếu

- Một Controller không được đồng thời điều khiển cả hai đại diện.
- Hướng dẫn viên dùng CharacterMovement, không dùng Tick để SetActorLocation.
- Trạm không có MovementComponent do bài bổ sung, không có gravity và không đổi Actor transform khi xoay góc nhìn.
- Chỉ đại diện đang được possess nhận lệnh WASD từ driver.
- Khi rời hướng dẫn viên, dừng vận tốc và ý định nhảy trước khi bàn giao.
- Việc unpossess không được diễn giải thành đã hủy Actor.
- Lệnh chọn sai môi trường, thiếu hoặc dư instance phải có nhánh từ chối rõ.
- Không khẳng định multiplayer hoạt động chỉ vì Character có hỗ trợ mạng nền tảng.

### 4.4. Luồng điều phối

```mermaid
flowchart TD
    A["Người chơi nhấn 1 hoặc 2"] --> B{"Standalone và controller cục bộ"}
    B -->|Không| C["Từ chối trong ca học tập"]
    B -->|Có| D["Đếm guide và station trong World"]
    D --> E{"Mỗi lớp đúng một instance"}
    E -->|Không| F["Giữ điều khiển hiện tại và báo cấu hình"]
    E -->|Có| G{"Đích đang bị controller khác giữ"}
    G -->|Có| H["Từ chối tranh quyền"]
    G -->|Không| I["Dừng guide cũ nếu có"]
    I --> J["Possess đích"]
    J --> K{"GetPawn đúng đích"}
    K -->|Không| L["Báo thất bại và ghi trạng thái thực"]
    K -->|Có| M["Đặt view target về đích"]
    M --> N["Tick đọc WASD"]
    N --> O{"Lớp đang điều khiển"}
    O -->|Guide| P["AddMovementInput qua Character"]
    O -->|Station| Q["Đổi rotation của camera boom"]
```

Luồng không có thao tác spawn trong lệnh 1/2. GameMode tạo guide một lần ở đầu lượt; station là instance có sẵn. Việc đếm ở lệnh chuyển là chính sách fixture nhỏ, không phải thuật toán tìm đại diện cho World lớn.

## 5. Sản phẩm mẫu: guide đi bộ và trạm quan sát cố định

Tạo project Games C++ Blank tên `AvatarLab`. Mã dùng macro `AVATARLAB_API`; nếu module tên khác, thay đồng bộ macro bằng macro của module thực tế. Không đổi tên lớp hoặc tên header từng chỗ rời rạc.

Các dependency cần cho ví dụ là Core, CoreUObject, Engine và InputCore. Trong Build.cs của module hiện có, kiểm tra tập dependency có chứa:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine", "InputCore" });
```

Đây là phần cần có trong Build.cs đang được Unreal tạo, không phải toàn bộ một file thay thế. Không xóa các dependency mà project đang cần cho phần khác.

Cấu trúc tám tệp của ca:

```text
Source/AvatarLab/
  WalkingGalleryGuide.h
  WalkingGalleryGuide.cpp
  FixedGalleryStation.h
  FixedGalleryStation.cpp
  ExhibitAvatarController.h
  ExhibitAvatarController.cpp
  GalleryAvatarGameMode.h
  GalleryAvatarGameMode.cpp
```

Các header đặt generated include cuối danh sách include. Source không cần mesh bên ngoài để thể hiện hợp đồng; phần dựng Level sẽ gán một Basic Shape để dễ nhận diện. Không có animation asset, dữ liệu mạng hoặc input mapping asset được mã âm thầm giả định.

## 6. Character đi bộ: dùng vận động có sẵn, không tranh quyền ghi vị trí

### 6.1. WalkingGalleryGuide.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "WalkingGalleryGuide.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UStaticMeshComponent;

UCLASS()
class AVATARLAB_API AWalkingGalleryGuide : public ACharacter
{
    GENERATED_BODY()

public:
    AWalkingGalleryGuide();

    void MoveOnWorldAxes(const FVector2D& Axes);
    void StopForHandoff();

private:
    UPROPERTY(VisibleAnywhere, Category = "Gallery|View")
    TObjectPtr<USpringArmComponent> CameraBoom;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|View")
    TObjectPtr<UCameraComponent> ViewCamera;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Visual")
    TObjectPtr<UStaticMeshComponent> BodyMarker;
};
```

MoveOnWorldAxes là API native của fixture, không cần BlueprintCallable vì driver native gọi trực tiếp. Nếu mở cho Blueprint sau này, việc thêm exposure phải đi cùng rà lại hợp đồng đầu vào; không chỉ gắn macro rồi kết luận API đã an toàn cho mọi caller.

### 6.2. WalkingGalleryGuide.cpp

```cpp
#include "WalkingGalleryGuide.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"

AWalkingGalleryGuide::AWalkingGalleryGuide()
{
    GetCapsuleComponent()->InitCapsuleSize(42.0f, 88.0f);

    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;

    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->MaxWalkSpeed = 240.0f;
    Movement->JumpZVelocity = 420.0f;
    Movement->AirControl = 0.15f;
    Movement->bOrientRotationToMovement = false;

    BodyMarker = CreateDefaultSubobject<UStaticMeshComponent>(
        TEXT("BodyMarker"));
    BodyMarker->SetupAttachment(GetCapsuleComponent());
    BodyMarker->SetRelativeLocation(FVector(0.0f, 0.0f, -20.0f));
    BodyMarker->SetRelativeScale3D(FVector(0.5f, 0.5f, 1.0f));
    BodyMarker->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    CameraBoom = CreateDefaultSubobject<USpringArmComponent>(
        TEXT("CameraBoom"));
    CameraBoom->SetupAttachment(GetCapsuleComponent());
    CameraBoom->TargetArmLength = 350.0f;
    CameraBoom->SetRelativeLocation(FVector(0.0f, 0.0f, 70.0f));
    CameraBoom->SetRelativeRotation(FRotator(-20.0f, 0.0f, 0.0f));
    CameraBoom->bUsePawnControlRotation = false;
    CameraBoom->bDoCollisionTest = true;

    ViewCamera = CreateDefaultSubobject<UCameraComponent>(
        TEXT("ViewCamera"));
    ViewCamera->SetupAttachment(
        CameraBoom, USpringArmComponent::SocketName);
    ViewCamera->bUsePawnControlRotation = false;

    AutoPossessPlayer = EAutoReceiveInput::Disabled;
    AutoPossessAI = EAutoPossessAI::Disabled;
}

void AWalkingGalleryGuide::MoveOnWorldAxes(const FVector2D& Axes)
{
    if (!IsPlayerControlled()
        || !FMath::IsFinite(Axes.X)
        || !FMath::IsFinite(Axes.Y))
    {
        return;
    }

    const FVector2D SafeAxes = Axes.GetClampedToMaxSize(1.0);
    AddMovementInput(FVector::ForwardVector, SafeAxes.X);
    AddMovementInput(FVector::RightVector, SafeAxes.Y);
}

void AWalkingGalleryGuide::StopForHandoff()
{
    StopJumping();
    ConsumeMovementInputVector();
    GetCharacterMovement()->StopMovementImmediately();
}
```

### 6.3. Những dòng không được “cải tiến” theo cảm tính

**Không nhân Axes với DeltaSeconds trước AddMovementInput.** Đây là cường độ ý định. CharacterMovement chịu trách nhiệm tích phân vận động; nhân thêm thời gian ở driver có thể làm điều khiển phụ thuộc tốc độ khung hình theo cách sai.

**Không thêm SetActorLocation trong Tick để “nhanh hơn”.** Làm vậy tạo một đường ghi transform khác cạnh tranh với CharacterMovement và có thể bỏ qua ý nghĩa của vận tốc, tìm sàn hoặc collision.

**Không bật Simulate Physics cho capsule để có gravity.** Gravity của CharacterMovement không đồng nghĩa mô phỏng rigid body cho capsule. Thay đổi mô hình này cần một thiết kế khác, không phải một checkbox sửa lỗi.

**Không đòi body phải là skeletal mesh.** BodyMarker chỉ giúp mắt thường thấy hướng dẫn viên trong Level. Capsule và CharacterMovement mới là những thành phần cần đối chiếu ở bài này. Mesh gốc của Character được giữ nhưng không gán asset hoạt ảnh.

StopForHandoff bỏ input còn chờ, kết thúc yêu cầu giữ nhảy và đưa vận tốc về không. Nó không teleport về PlayerStart. Nếu rời guide khi đang trên không, ca thử được xem là ngoài baseline; các bài kiểm chứng bàn giao bên dưới bắt đầu khi guide đứng yên trên sàn. Việc xử lý một Character không được điều khiển nhưng đang rơi cần được thiết kế và kiểm thử riêng.

## 7. Pawn trạm: giữ thân đứng yên, chỉ đổi góc nhìn

### 7.1. FixedGalleryStation.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "FixedGalleryStation.generated.h"

class UCameraComponent;
class USceneComponent;
class USpringArmComponent;
class UStaticMeshComponent;

UCLASS()
class AVATARLAB_API AFixedGalleryStation : public APawn
{
    GENERATED_BODY()

public:
    AFixedGalleryStation();

    void AdjustView(float YawInput, float PitchInput, float DeltaSeconds);
    void ResetView();

    UFUNCTION(BlueprintPure, Category = "Gallery|View")
    FRotator GetRelativeViewAngles() const;

protected:
    virtual void BeginPlay() override;

private:
    void ApplyViewAngles();

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Structure")
    TObjectPtr<USceneComponent> StationRoot;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Visual")
    TObjectPtr<UStaticMeshComponent> PedestalMarker;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|View")
    TObjectPtr<USpringArmComponent> CameraBoom;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|View")
    TObjectPtr<UCameraComponent> ViewCamera;

    float ViewYaw = 0.0f;
    float ViewPitch = -20.0f;
};
```

### 7.2. FixedGalleryStation.cpp

```cpp
#include "FixedGalleryStation.h"

#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/SpringArmComponent.h"

AFixedGalleryStation::AFixedGalleryStation()
{
    PrimaryActorTick.bCanEverTick = false;

    StationRoot = CreateDefaultSubobject<USceneComponent>(
        TEXT("StationRoot"));
    SetRootComponent(StationRoot);

    PedestalMarker = CreateDefaultSubobject<UStaticMeshComponent>(
        TEXT("PedestalMarker"));
    PedestalMarker->SetupAttachment(StationRoot);
    PedestalMarker->SetRelativeLocation(FVector(0.0f, 0.0f, 50.0f));
    PedestalMarker->SetRelativeScale3D(FVector(0.5f, 0.5f, 1.0f));
    PedestalMarker->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    CameraBoom = CreateDefaultSubobject<USpringArmComponent>(
        TEXT("CameraBoom"));
    CameraBoom->SetupAttachment(StationRoot);
    CameraBoom->SetRelativeLocation(FVector(0.0f, 0.0f, 110.0f));
    CameraBoom->TargetArmLength = 300.0f;
    CameraBoom->bUsePawnControlRotation = false;
    CameraBoom->bDoCollisionTest = true;

    ViewCamera = CreateDefaultSubobject<UCameraComponent>(
        TEXT("ViewCamera"));
    ViewCamera->SetupAttachment(
        CameraBoom, USpringArmComponent::SocketName);
    ViewCamera->bUsePawnControlRotation = false;

    AutoPossessPlayer = EAutoReceiveInput::Disabled;
    AutoPossessAI = EAutoPossessAI::Disabled;

    ApplyViewAngles();
}

void AFixedGalleryStation::BeginPlay()
{
    Super::BeginPlay();
    ResetView();
}

void AFixedGalleryStation::AdjustView(
    float YawInput,
    float PitchInput,
    float DeltaSeconds)
{
    if (!IsPlayerControlled()
        || !FMath::IsFinite(YawInput)
        || !FMath::IsFinite(PitchInput)
        || !FMath::IsFinite(DeltaSeconds)
        || DeltaSeconds <= 0.0f)
    {
        return;
    }

    const float SafeDt = FMath::Min(DeltaSeconds, 0.1f);
    const float SafeYaw = FMath::Clamp(YawInput, -1.0f, 1.0f);
    const float SafePitch = FMath::Clamp(PitchInput, -1.0f, 1.0f);

    ViewYaw = FMath::Clamp(
        ViewYaw + SafeYaw * 45.0f * SafeDt, -70.0f, 70.0f);
    ViewPitch = FMath::Clamp(
        ViewPitch + SafePitch * 30.0f * SafeDt, -50.0f, -5.0f);

    ApplyViewAngles();
}

void AFixedGalleryStation::ResetView()
{
    ViewYaw = 0.0f;
    ViewPitch = -20.0f;
    ApplyViewAngles();
}

FRotator AFixedGalleryStation::GetRelativeViewAngles() const
{
    return FRotator(ViewPitch, ViewYaw, 0.0f);
}

void AFixedGalleryStation::ApplyViewAngles()
{
    CameraBoom->SetRelativeRotation(
        FRotator(ViewPitch, ViewYaw, 0.0f));
}
```

### 7.3. Đứng yên là một phần của đặc tả

Không có lệnh ghi Actor location hoặc Actor rotation trong AdjustView. Thành phần được xoay là CameraBoom. Vì vậy có ba thứ phải đo riêng:

1. Transform của Actor trạm.
2. Rotation tương đối của CameraBoom.
3. Điểm nhìn cuối do camera và SpringArm quyết định.

Khi có vật cản camera, SpringArm có thể thay độ dài hiệu dụng để tránh xuyên vật. Điều đó không làm thân trạm “di chuyển”. Ngược lại, chỉ thấy camera không dịch chuyển nhiều cũng chưa chứng minh Actor transform không đổi.

Ca không chặn mọi script bên ngoài ghi transform của trạm. “Trạm không di chuyển” là bất biến của bộ mã và cấu hình thử nghiệm này, không phải một cơ chế chống can thiệp toàn engine. Nếu thêm Timeline dịch trạm hoặc physics cho một component khác, phải nghiệm thu lại hợp đồng.

SafeDt giới hạn phần thay góc của một frame quá dài. Nó là chính sách giao diện: một frame 0,5 giây chỉ được tính tối đa 0,1 giây cho thao tác xoay. Không áp dụng giới hạn này vào CharacterMovement và không dùng nó để báo chuyển động vật lý đúng ở mọi frame rate.

## 8. Controller và GameMode: kết nối hai đại diện thành một ca hoàn chỉnh

### 8.1. ExhibitAvatarController.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "ExhibitAvatarController.generated.h"

class AWalkingGalleryGuide;
class AFixedGalleryStation;

UCLASS()
class AVATARLAB_API AExhibitAvatarController : public APlayerController
{
    GENERATED_BODY()

public:
    AExhibitAvatarController();

protected:
    virtual void SetupInputComponent() override;
    virtual void PlayerTick(float DeltaTime) override;

private:
    bool CanDriveLab() const;

    bool ResolveUniqueTargets(
        AWalkingGalleryGuide*& OutGuide,
        AFixedGalleryStation*& OutStation) const;

    void SelectAvatar(bool bUseStation);
    void UseGuide();
    void UseStation();
    void JumpPressed();
    void JumpReleased();
    void ResetStationView();
};
```

### 8.2. ExhibitAvatarController.cpp

```cpp
#include "ExhibitAvatarController.h"

#include "FixedGalleryStation.h"
#include "WalkingGalleryGuide.h"

#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "InputCoreTypes.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryAvatar, Log, All);

AExhibitAvatarController::AExhibitAvatarController()
{
    PrimaryActorTick.bCanEverTick = true;
    bShowMouseCursor = false;
}

void AExhibitAvatarController::SetupInputComponent()
{
    Super::SetupInputComponent();

    if (!InputComponent)
    {
        UE_LOG(LogGalleryAvatar, Error,
            TEXT("No InputComponent: lab bindings unavailable"));
        return;
    }

    InputComponent->BindKey(
        EKeys::One, IE_Pressed,
        this, &AExhibitAvatarController::UseGuide);

    InputComponent->BindKey(
        EKeys::Two, IE_Pressed,
        this, &AExhibitAvatarController::UseStation);

    InputComponent->BindKey(
        EKeys::SpaceBar, IE_Pressed,
        this, &AExhibitAvatarController::JumpPressed);

    InputComponent->BindKey(
        EKeys::SpaceBar, IE_Released,
        this, &AExhibitAvatarController::JumpReleased);

    InputComponent->BindKey(
        EKeys::R, IE_Pressed,
        this, &AExhibitAvatarController::ResetStationView);
}

bool AExhibitAvatarController::CanDriveLab() const
{
    const UWorld* World = GetWorld();

    return World
        && World->GetNetMode() == NM_Standalone
        && IsLocalController()
        && HasAuthority();
}

bool AExhibitAvatarController::ResolveUniqueTargets(
    AWalkingGalleryGuide*& OutGuide,
    AFixedGalleryStation*& OutStation) const
{
    OutGuide = nullptr;
    OutStation = nullptr;

    int32 GuideCount = 0;
    int32 StationCount = 0;

    for (TActorIterator<AWalkingGalleryGuide> It(GetWorld()); It; ++It)
    {
        if (IsValid(*It))
        {
            ++GuideCount;
            OutGuide = *It;
        }
    }

    for (TActorIterator<AFixedGalleryStation> It(GetWorld()); It; ++It)
    {
        if (IsValid(*It))
        {
            ++StationCount;
            OutStation = *It;
        }
    }

    if (GuideCount != 1 || StationCount != 1)
    {
        UE_LOG(LogGalleryAvatar, Warning,
            TEXT("Selection rejected: Guides=%d Stations=%d; expected 1/1"),
            GuideCount, StationCount);

        OutGuide = nullptr;
        OutStation = nullptr;
        return false;
    }

    return true;
}

void AExhibitAvatarController::SelectAvatar(bool bUseStation)
{
    if (!CanDriveLab())
    {
        UE_LOG(LogGalleryAvatar, Warning,
            TEXT("Selection rejected: Standalone local authority required"));
        return;
    }

    AWalkingGalleryGuide* Guide = nullptr;
    AFixedGalleryStation* Station = nullptr;

    if (!ResolveUniqueTargets(Guide, Station))
    {
        return;
    }

    APawn* Target = bUseStation
        ? static_cast<APawn*>(Station)
        : static_cast<APawn*>(Guide);

    if (!IsValid(Target)
        || (Target->GetController() && Target->GetController() != this))
    {
        UE_LOG(LogGalleryAvatar, Warning,
            TEXT("Selection rejected: target unavailable or controlled elsewhere"));
        return;
    }

    if (GetPawn() == Target)
    {
        SetViewTargetWithBlend(Target, 0.0f);
        UE_LOG(LogGalleryAvatar, Display,
            TEXT("Selection unchanged: %s"), *GetNameSafe(Target));
        return;
    }

    const FString BeforeName = GetNameSafe(GetPawn());
    const FString TargetName = GetNameSafe(Target);

    if (AWalkingGalleryGuide* OldGuide =
        Cast<AWalkingGalleryGuide>(GetPawn()))
    {
        OldGuide->StopForHandoff();
    }

    Possess(Target);

    if (!IsValid(Target) || GetPawn() != Target)
    {
        UE_LOG(LogGalleryAvatar, Error,
            TEXT("Possession not confirmed; requested=%s current=%s"),
            *TargetName, *GetNameSafe(GetPawn()));
        return;
    }

    SetViewTargetWithBlend(Target, 0.0f);

    UE_LOG(LogGalleryAvatar, Display,
        TEXT("Selection confirmed: %s -> %s"),
        *BeforeName, *TargetName);
}

void AExhibitAvatarController::UseGuide()
{
    SelectAvatar(false);
}

void AExhibitAvatarController::UseStation()
{
    SelectAvatar(true);
}

void AExhibitAvatarController::JumpPressed()
{
    if (!CanDriveLab() || IsMoveInputIgnored())
    {
        return;
    }

    if (AWalkingGalleryGuide* Guide =
        Cast<AWalkingGalleryGuide>(GetPawn()))
    {
        Guide->Jump();
    }
}

void AExhibitAvatarController::JumpReleased()
{
    if (!CanDriveLab())
    {
        return;
    }

    if (AWalkingGalleryGuide* Guide =
        Cast<AWalkingGalleryGuide>(GetPawn()))
    {
        Guide->StopJumping();
    }
}

void AExhibitAvatarController::ResetStationView()
{
    if (!CanDriveLab() || IsLookInputIgnored())
    {
        return;
    }

    if (AFixedGalleryStation* Station =
        Cast<AFixedGalleryStation>(GetPawn()))
    {
        Station->ResetView();
    }
}

void AExhibitAvatarController::PlayerTick(float DeltaTime)
{
    Super::PlayerTick(DeltaTime);

    if (!CanDriveLab())
    {
        return;
    }

    const float Forward =
        (IsInputKeyDown(EKeys::W) ? 1.0f : 0.0f)
        - (IsInputKeyDown(EKeys::S) ? 1.0f : 0.0f);

    const float Right =
        (IsInputKeyDown(EKeys::D) ? 1.0f : 0.0f)
        - (IsInputKeyDown(EKeys::A) ? 1.0f : 0.0f);

    if (AWalkingGalleryGuide* Guide =
        Cast<AWalkingGalleryGuide>(GetPawn()))
    {
        if (!IsMoveInputIgnored())
        {
            Guide->MoveOnWorldAxes(FVector2D(Forward, Right));
        }
        return;
    }

    if (AFixedGalleryStation* Station =
        Cast<AFixedGalleryStation>(GetPawn()))
    {
        if (!IsLookInputIgnored())
        {
            Station->AdjustView(Right, Forward, DeltaTime);
        }
    }
}
```

### 8.3. GalleryAvatarGameMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GalleryAvatarGameMode.generated.h"

UCLASS()
class AVATARLAB_API AGalleryAvatarGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryAvatarGameMode();
};
```

### 8.4. GalleryAvatarGameMode.cpp

```cpp
#include "GalleryAvatarGameMode.h"

#include "ExhibitAvatarController.h"
#include "WalkingGalleryGuide.h"

AGalleryAvatarGameMode::AGalleryAvatarGameMode()
{
    PlayerControllerClass = AExhibitAvatarController::StaticClass();
    DefaultPawnClass = AWalkingGalleryGuide::StaticClass();
}
```

### 8.5. Ranh giới của đường bàn giao

- **Possess, không gán SetPawn:** dùng quy trình engine, không giả quan hệ bằng gán tham chiếu. API Epic chỉ cho Possess hoạt động phía authority; bài giới hạn Standalone. [Possess — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/Possess?application_version=5.5)
- **Camera không phải possession:** driver xác nhận GetPawn trước khi đặt view target. [SetViewTargetWithBlend — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5)
- **Không hứa rollback:** nếu thêm callback làm đổi/hủy đích trong Possess, driver báo current thực; guide có thể đã dừng. Không gọi hàm rồi mặc định thành công.
- **Không giữ trục cũ:** mỗi frame đọc trạng thái phím mới. StopForHandoff kết thúc yêu cầu nhảy trước khi rời guide, kể cả Space chưa thả.
- **Không chia sẻ góc trạm với guide:** CameraBoom của station tự giữ góc; không lấy pitch trạm để dựng vector đi bộ.

ResolveUniqueTargets chỉ quét World ở lệnh 1/2, nhằm phát hiện thiếu/dư instance trong fixture nhỏ. Sản phẩm lớn nên dùng đăng ký/ID có vòng đời rõ; đổi cơ chế tìm đích không thay câu hỏi chọn Pawn hay Character.

### 8.6. Bàn giao sản phẩm và một vòng sử dụng hoàn chỉnh

Bộ sản phẩm của ca gồm tám tệp ở mục 5–8, dependency trong module hiện có, ba Blueprint và map `L_AvatarChoiceLab` theo mục 9.1. Guide do GameMode tạo, còn station được đặt tại (600,0,0) cm; không có caller hay input driver thứ hai. Đầu ra cần bàn giao là các artifact cùng hồ sơ đối chiếu lớp, possession, identity và transform, không chỉ video camera đổi góc.

Một vòng sử dụng baseline bắt đầu bằng ca mới có count 1/1: xác nhận guide hiện hành, dùng W trên sàn trống, rồi thả phím và đợi guide đứng yên trên sàn trước khi nhấn 2. Khi bàn giao được xác nhận, giữ D ở station để quan sát yaw tiến tới giới hạn +70°, nhấn R để về yaw 0°/pitch −20°, sau đó nhấn 1 về đúng guide cũ. Không dùng thao tác nhấn 2 giữa lúc đang rơi làm bằng chứng của baseline trên sàn. Không suy độ trễ hay tốc độ khung hình đạt chuẩn chỉ từ vòng sử dụng này.

| Điểm cần đối chiếu trong vòng baseline | Bằng chứng đúng loại | Không được thay bằng |
| --- | --- | --- |
| Đã chuyển đại diện | GetPawn đúng instance station/guide và count vẫn 1/1 | Chỉ ảnh từ camera đích |
| Guide không tiếp tục nhận WASD khi ở trạm | Đường gửi input chỉ chọn station; log/vị trí guide trong điều kiện sàn đã ghi | Suy luận rằng mọi Tick, AI hoặc physics toàn World đã dừng |
| Trạm chỉ đổi góc nhìn | Actor transform trước/sau giữ nguyên; boom rotation đổi rồi reset | Vị trí camera cuối phải bất biến, vì SpringArm có xử lý vật cản |
| Đã trở lại đại diện cũ | Identity guide trước và sau trùng trong cùng phiên, không có spawn mới | So tên lớp hoặc so vị trí gần giống |

Đường từ chối cấu hình là một sản phẩm quan sát riêng: với hai station, nhấn 2 phải ghi count không đạt và giữ possession hiện tại; không sửa thành chọn phần tử đầu. Đường Possess không được xác nhận lại khác: nó xảy ra sau khi guide có thể đã được dừng, nên báo `current` thực và dừng ca thay vì ghi “đã rollback”. Các giới hạn và lý do chọn thiết kế ở mục 10 vẫn áp dụng. Toàn bộ vòng trên là đặc tả cần chạy, **chưa có bằng chứng runtime**.

## 9. Dựng Level và tạo bằng chứng tích hợp

### 9.1. Tích hợp theo thứ tự

1. Thêm đủ tám tệp, kiểm tra macro/dependency và build project. UHT/compiler lỗi thì dừng, giữ lỗi đầu tiên; chưa nghiệm thu runtime.
2. Tạo `BP_WalkingGalleryGuide` từ AWalkingGalleryGuide, gán BasicShapes/Cube cho BodyMarker. Marker giữ NoCollision và physics tắt.
3. Tạo `BP_FixedGalleryStation` từ AFixedGalleryStation, gán Cube cho PedestalMarker, cùng giới hạn trực quan như trên.
4. Tạo `BP_GalleryAvatarMode` từ AGalleryAvatarGameMode. Default Pawn Class chọn BP_WalkingGalleryGuide; Player Controller Class giữ AExhibitAvatarController.
5. Tạo `L_AvatarChoiceLab` có sàn blocking tại Z=0, tường thử và ánh sáng. PlayerStart ví dụ (0,0,100) cm, đủ khoảng trống cho capsule.
6. Đặt đúng một BP_FixedGalleryStation tại (600,0,0), rotation 0, scale 1. Auto Possess Player/AI giữ Disabled. **Không đặt guide:** GameMode tạo nó.
7. World Settings của Level chọn GameMode Override=BP_GalleryAvatarMode. Lưu và đọc lại giá trị, không chỉ nhìn Project Settings.
8. Chạy Play với một người, Net Mode Standalone; không dùng Simulate để nghiệm thu possession. Click viewport rồi nhấn 1 xác nhận count 1/1.

Đường cấu hình Level → GameMode → Pawn/Controller phải được kiểm chứng ở runtime. Tên asset không chứng minh đúng lớp đã chạy. [Setting Up a Character — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-character-in-unreal-engine?application_version=5.6)

### 9.2. Đọc cây component và identity

Guide phải có CapsuleComponent, CharacterMovement, skeletal Mesh kế thừa, BodyMarker và CameraBoom → ViewCamera. Station có StationRoot, PedestalMarker và CameraBoom → ViewCamera; không có CharacterMovement do bài tạo.

CameraBoom trạm không phải root. Nếu xoay root, bạn đổi thân chứ không chỉ góc nhìn. Marker NoCollision cũng có nghĩa guide có thể đi xuyên hình trang trí; đừng coi đó là lỗi locomotion.

Trong PIE, xem đúng **runtime instance**. Ghi Controller class/instance, GetPawn class/instance, guide transform/velocity, station Actor transform, boom relative rotation và count hai lớp. Debug chỉ đọc, không thêm SetActorLocation hoặc Possess ở Level Blueprint. Tên instance chỉ theo dõi trong một lượt, không là ID bền qua reload.

### 9.3. Ma trận nghiệm thu

Mỗi hàng dùng điều kiện đầu riêng, không cộng dồn những giả định độc lập.

| Mã | Điều kiện và thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| A01 | Lượt mới đúng mode, nhấn 1 | Count 1/1, GetPawn là guide do GameMode tạo |
| A02 | Guide trên sàn trống, W | Dịch theo +X, CharacterMovement có vận tốc |
| A03 | Guide trên sàn trống, W+D | Vector input được giới hạn, không nhân đôi driver |
| A04 | Guide đi tới tường blocking | Không xuyên tường theo cấu hình collision |
| A05 | Guide trên sàn, nhấn/thả Space | Đi qua nhảy/rơi rồi về sàn |
| A06 | Guide dừng trên sàn, ghi identity/vị trí, nhấn 2 | Possess station; guide cũ còn, vận tốc đã dừng |
| A07 | Station hiện hành, giữ D | Boom yaw tới tối đa +70°; Actor transform không đổi |
| A08 | Station hiện hành, giữ W | Boom pitch tới tối đa −5°; không đi theo +X |
| A09 | Station hiện hành, R | Pitch −20°, yaw 0°; không teleport Actor |
| A10 | Station hiện hành, Space | Không Jump, thân không nhảy |
| A11 | Sau bàn giao, nhấn 1 | Trở lại đúng guide cũ, count không tăng |
| A12 | Guide hiện hành, nhấn 1 lại | Không spawn; log unchanged |
| A13 | Lượt riêng có hai station, nhấn 2 | Từ chối count, không chọn first actor |
| A14 | Lượt riêng không có station, nhấn 2 | Từ chối, không tạo thay thế |
| A15 | Net Mode khác Standalone | Driver không điều khiển ca |

A03 kiểm tra thuật toán input, chưa xác nhận tốc độ ổn định đo được: acceleration, friction, frame và cửa sổ đo cần mô tả riêng. A04 phụ thuộc collision thật của tường. A05 không có độ cao nhảy được chứng nhận chỉ từ JumpZVelocity.

### 9.4. Phiếu chứng cứ chưa chạy

| Cổng | Chứng cứ cần lưu | Hiện có |
| --- | --- | --- |
| UHT/build | Engine patch/build, target, tám tệp, lỗi đầu tiên nếu có | NOT RUN |
| Lớp/component | Mode, Controller, GetPawn, cây hai đại diện, count | NOT RUN |
| Guide | Ca A02–A05, input, vị trí/vận tốc và môi trường collision | NOT RUN |
| Station | Transform trước/sau, góc boom, ca A07–A10 | NOT RUN |
| Bàn giao | Identity và GetPawn trước/sau A06/A11/A12 | NOT RUN |
| Ca từ chối | Setup riêng A13/A14, count và possession thực | NOT RUN |

Build lỗi thì giữ các cổng runtime ở NOT RUN. Chỉ điền kết quả quan sát của đúng lượt; không chép expected thành observed, không báo PASS từ việc đã đọc mã.

### 9.5. Cổng dừng và cách phân loại kết quả

Giữ từng cổng trong mục 9.4 là **NOT RUN** cho tới khi có quan sát của đúng cấu hình. Nếu UHT/build lỗi, lưu lỗi đầu tiên và dừng trước các cổng runtime. Nếu class/count không đúng, chưa có phép thử hợp lệ cho việc chọn Pawn/Character: sửa cấu hình, lưu và mở phiên mới, không sửa expected để hợp thức hóa artifact khác.

Mỗi ca từ chối phải bắt đầu bằng setup được ghi riêng. A13 có hai station không chứng minh A14 thiếu station; A15 chỉ chứng minh guard từ chối môi trường ngoài phạm vi, không đánh giá chất lượng networking của Character. Nếu một bước baseline lệch, giữ FAIL cùng đầu vào và trạng thái thực ở bước đầu lệch; không thêm teleport, Tick khóa vị trí hoặc nguồn input thứ hai để làm ảnh cuối giống kỳ vọng.

## 10. Phân tích lựa chọn thiết kế và nhánh ngoại lệ

| Lựa chọn | Lý do | Đánh đổi |
| --- | --- | --- |
| Guide là Character | Khớp yêu cầu capsule đứng, sàn, rơi, nhảy | Không tự phù hợp mọi kiểu hình học/vận động |
| Station là Pawn | Là đích possession nhưng không cần locomotion | Phải tự định nghĩa góc nhìn và giới hạn |
| Input ở Controller | Chính sách chọn tồn tại qua bàn giao | Khi đổi thiết bị, phải thay driver chứ không thêm nguồn kép |
| Chỉ boom trạm nhận rotation | Không cần Tick kéo thân về gốc để che xung đột | Nguồn ghi transform bên ngoài phải được review riêng |
| Guide không bị hủy khi đổi | Giữ đúng identity/vị trí cũ | Actor vẫn tồn tại; sản phẩm lớn cần chính sách vòng đời |
| Xác nhận GetPawn rồi chọn camera | Tách đúng điều khiển khỏi hình ảnh | Chưa là giao dịch rollback cho callback tùy biến |

API hai thân có ý nghĩa khác nhau: guide nhận cường độ vận động, station nhận tốc độ đổi góc theo thời gian. Không ép cả hai thành một Move chung chỉ để đồng nhất tên. Interface chỉ nên thể hiện khả năng chung thật, không bắt station có Jump giả.

**Nhánh thiếu/dư:** bị chặn trước StopForHandoff, nên lệnh chọn không đổi possession. Guide đang đi vẫn có thể tiếp tục; không hứa cả World đứng yên.

**Đích có Controller khác:** từ chối tranh quyền. Không tự UnPossess bên khác.

**Possess không được xác nhận:** báo current thực, không spawn thay thế hay công bố rollback. Guide có thể đã dừng.

**Lifetime và tái nhập:** nếu thêm delegate/async, kiểm tra đầu hàm không bảo đảm đối tượng còn dùng được sau mọi callback. Phải rà ranh giới mới.

**Build/setup lỗi:** dừng ở cổng lỗi, giữ chứng cứ. Có if xử lý ngoại lệ không chứng minh nhánh ấy từng được chạy.

## 11. Mở rộng đúng chỗ

Enhanced Input có thể thay polling WASD bằng action/context mà vẫn giữ lựa chọn lớp. Gỡ driver cũ trước khi thêm nguồn mới, xác định khi nào context cũ mất hiệu lực; không giả tên IA_Move tồn tại trong mọi project.

Camera có thể đổi mà possession cố ý không đổi trong một trải nghiệm khác. Ca hiện tại yêu cầu guide không nhận lệnh khi ở trạm, nên possession phải đổi. Mô tả trải nghiệm trước, không áp một quy tắc “mọi camera đều phải là Pawn”.

Multiplayer cần thêm quyền chuyển, chọn station theo người, replication góc, cập nhật possession/camera và ca mất kết nối. Xóa guard Standalone không tạo các cơ chế ấy; Character có nền vận động mạng không chứng minh demo này đã đúng qua mạng.

Dữ liệu người chơi/phiên có vòng đời khác thân đang điều khiển. Đừng cất mọi tiến độ vào guide rồi coi station không thấy dữ liệu là lỗi Pawn. Bài không triển khai PlayerState/persistence; chỉ yêu cầu chọn nơi lưu theo vòng đời thật khi mở rộng.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Hệ quả | Cách sửa cụ thể |
| --- | --- | --- | --- |
| Station không đi khi gọi AddMovementInput | APawn cơ sở không có đường tiêu thụ input thành vận động trong ca | Người viết thêm Tick tùy tiện để chữa một hành vi vốn không cần | Giữ station cố định; nếu yêu cầu mới thật sự cần di chuyển, thiết kế MovementComponent phù hợp |
| Camera đã ở station nhưng W vẫn đẩy guide | Chỉ thay view target hoặc có hai input driver | Hình ảnh và quyền điều khiển không khớp | Kiểm tra GetPawn; dùng một đường SelectAvatar và bỏ binding trùng |
| Nhấn 2 lúc được lúc sang trạm khác | Có nhiều station, chọn first actor | Kết quả phụ thuộc thứ tự duyệt | Dùng chính sách exact-one của fixture hoặc registry có ID rõ; không chọn ngẫu nhiên |
| Có hai guide đầu lượt | Vừa đặt Character vào Level vừa để GameMode spawn default | Sai đối tượng được kiểm tra hoặc camera | Bỏ guide đặt sẵn trong fixture; kiểm tra count và class thực |
| Guide xuyên tường | Tường/capsule collision sai hoặc có script teleport | Kiểm tra thị giác không còn phản ánh CharacterMovement | Rà profile, response và mọi nguồn ghi transform; không đổ lỗi ngay cho Character |
| Guide đi rất chậm tùy frame rate | Nhân DeltaSeconds trước AddMovementInput | Cường độ ý định bị giảm thêm một lần | Truyền input chuẩn hóa; để movement tích phân thời gian |
| Đi chéo nhanh hơn chủ đích | Đầu vào hai trục không được kiểm soát hoặc có driver kép | Hợp đồng tốc độ bị phá | Giới hạn vector, gỡ nguồn input trùng; đo ổn định thay vì nhìn một frame |
| Trạm bị xoay cả thân | Xoay Actor/root thay vì CameraBoom | Bất biến vị trí/hướng thân thay đổi | Đối chiếu component hierarchy và chỉ ghi relative rotation của boom |
| Marker rung hoặc rơi khỏi capsule | Bật physics/collision độc lập cho phần trực quan | Hai mô hình vật lý không còn cùng hợp đồng | Giữ marker NoCollision, physics tắt trong ca; thay đổi mô hình phải thiết kế riêng |
| Trở lại guide là nhảy tiếp ngoài ý muốn | Yêu cầu nhảy cũ không được kết thúc lúc bàn giao | Input của chế độ trước rò sang chế độ sau | Giữ StopJumping trong StopForHandoff; kiểm tra cả press/release và phím đang giữ |
| Phím hoàn toàn không phản ứng | Sai PlayerController, chưa focus viewport hoặc đang Simulate | Chẩn đoán sai lớp nền | Xác minh mode chơi, class controller, InputComponent rồi mới xem Pawn |
| Đổi Blueprint nhưng runtime vẫn là lớp cũ | GameMode Override hoặc Default Pawn Class không như tưởng | Đang đo artifact khác | Ghi class runtime và cấu hình World thực, không chỉ đọc tên asset |
| Unpossess bị hiểu thành Destroy | Trộn quan hệ điều khiển với vòng đời Actor | Làm mất vị trí hoặc sinh lại đối tượng không cần | Theo dõi count/identity; chỉ hủy khi có yêu cầu vòng đời rõ |
| Một demo Standalone được ghi “network-ready” | Suy rộng từ cơ chế nền sang sản phẩm hoàn chỉnh | Bỏ qua quyền chuyển, replication và thời điểm cập nhật | Giữ phạm vi chứng cứ; thiết kế và chạy bộ test mạng riêng |

Trong điều tra lỗi, đổi một biến tại một thời điểm. Ví dụ, nếu vừa đổi GameMode, thêm Enhanced Input và sửa collision rồi kết quả khác đi, bạn không biết thay đổi nào đã sửa nguyên nhân. Khôi phục baseline nhỏ, ghi lớp và đầu vào, rồi thử lại điều kiện đầu tiên lệch.

## 13. Bài thực hành độc lập

Không cần thay bộ mã mẫu để giải toàn bộ bài. Mỗi bài là một tình huống riêng; không cộng dữ kiện của bài trước vào bài sau.

### Bài 1. Chọn lớp từ hợp đồng, không từ mesh

Một trải nghiệm triển lãm có ba đối tượng:

- P: mô hình người ngồi cố định, chỉ phát lời thuyết minh khi tương tác; không bao giờ được Controller possess.
- Q: khối hộp thử nghiệm cần đi trên sàn, rơi và nhảy qua một bậc thấp.
- R: điểm quan sát được người chơi chuyển quyền điều khiển tới, thân đứng yên, chỉ điều chỉnh camera.

Chọn điểm bắt đầu Actor/Pawn/Character cho từng đối tượng. Giải thích bằng yêu cầu, và nêu một thay đổi yêu cầu có thể khiến lựa chọn của R phải xem lại.

### Bài 2. Phân biệt ba bằng chứng

Sau khi nhấn 2, một báo cáo ghi:

- Hình ảnh đang lấy từ ViewCamera của station.
- GetPawn vẫn là BP_WalkingGalleryGuide.
- Vị trí guide tiếp tục tăng khi giữ W.

Người viết nói “đã chuyển sang Pawn nhưng Pawn bị lỗi movement”. Chỉ ra kết luận sai, giả thuyết phù hợp hơn và hai đại lượng cần đối chiếu để xác nhận sửa đúng.

### Bài 3. Tính góc và nhận biết giới hạn

Một ca độc lập bắt đầu với yaw 0°, pitch −20°, station đang được possess. Bỏ qua thay đổi do input khác; mọi frame đều có DeltaSeconds=0,05 giây.

1. Giữ D trong 2 giây, không nhấn phím khác. Yaw cuối theo mã là bao nhiêu?
2. Sau đó giữ W thêm 1 giây. Pitch cuối theo mã là bao nhiêu?
3. Nhấn R. Góc và Actor location cần thay đổi thế nào?
4. Nếu chỉ có một frame DeltaSeconds=0,5 giây ở trạng thái yaw 0° khi D đang giữ, yaw tăng bao nhiêu theo SafeDt?

Đây là bài tính trên thuật toán, không phải lời xác nhận engine đã chạy được đúng lịch frame ấy.

### Bài 4. Một phòng có hai nguồn tạo guide

Người học đặt một BP_WalkingGalleryGuide trong Level và giữ Default Pawn Class của GameMode là cùng Blueprint ấy. Station đúng một instance. Ở runtime, count guide là 2.

1. Theo driver, nhấn 2 có đổi possession không?
2. Việc sửa thành “chọn guide đầu tiên trong danh sách” có giải quyết nguyên nhân không?
3. Đề xuất cách đưa ca về đúng hợp đồng mà không thay logic chọn lớp.

### Bài 5. Rà một đề xuất refactor

Một đồng đội đề nghị:

- Đổi station sang Character cho “đồng nhất mọi thứ”.
- Tắt gravity và xóa mesh.
- Trong Tick gọi SetActorLocation về vị trí gốc.
- Cho cả guide và station cùng bật input WASD.
- Khi vào trạm chỉ đổi view target, không đổi possession.

Nêu ít nhất bốn vấn đề cần phản biện. Sau đó đề xuất phiên bản đơn giản hơn phù hợp yêu cầu thân station đứng yên và guide không nhận lệnh khi ở trạm.

### Bài 6. Thiết kế bằng chứng trước khi mở rộng

Bạn được yêu cầu thêm gamepad và cho hai người có thể dùng hai trạm khác nhau. Chỉ viết kế hoạch, không triển khai mạng.

1. Phần nào của kết luận Pawn/Character có thể vẫn giữ?
2. Những hợp đồng nào của fixture đã thay đổi?
3. Cần thu ít nhất bốn loại bằng chứng mới nào?
4. Vì sao xóa guard NM_Standalone không đủ để nghiệm thu yêu cầu mới?

## 14. Câu hỏi tự kiểm tra

1. Mọi Pawn có bắt buộc mang một mesh nhìn thấy được không?
2. Character có phải một loại Pawn không, và quyết định đó có làm nó phù hợp mọi kiểu đại diện không?
3. AddMovementInput trên APawn cơ sở có phải cam kết vị trí sẽ đổi trong frame hiện tại không?
4. Vì sao guide không nhân DeltaSeconds vào cường độ AddMovementInput nhưng station lại dùng DeltaSeconds khi đổi góc?
5. Một Controller nhìn từ station có đủ để kết luận nó đang possess station không?
6. Khi unpossess guide, bộ mã có hủy guide hoặc teleport về PlayerStart không?
7. Tại sao không dùng việc gán mesh hình người làm tiêu chí duy nhất để chọn Character?
8. Guide không còn được possess có tự động là bằng chứng mọi chuyển động/logic của nó đã dừng không?
9. Trong ca mẫu, lỗi count 2/1 được xử lý trước hay sau StopForHandoff? Điều gì được giữ nguyên và điều gì không được hứa?
10. Tại sao có CharacterMovement không đồng nghĩa demo chuyển đại diện đã đúng ở multiplayer?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** P chọn Actor vì không có possession; Q chọn Character vì cần đi bộ/rơi/nhảy, dù hình ảnh là hộp; R chọn Pawn vì là đích điều khiển nhưng không cần locomotion. Nếu R chỉ còn một camera xem tạm trong khi guide vẫn nhận lệnh, có thể dùng Actor/camera thay Pawn. Đổi về vai trò điều khiển mới là lý do, không phải số polygon.

**Bài 2.** Chưa đổi possession: GetPawn vẫn là guide. Giả thuyết phù hợp là chỉ view target đổi. Sửa xong phải thấy GetPawn đúng station và WASD không tiếp tục điều khiển guide. Đối chiếu thêm station transform để tránh chuyển nhầm input sang dịch thân; ảnh camera không đủ.

**Bài 3.**
1. Yaw dự kiến tăng 45×2=90° nhưng clamp ở +70°.
2. Pitch dự kiến −20+30×1=+10° nhưng clamp ở −5°.
3. R trả pitch −20°, yaw 0°; Actor location không bị đổi.
4. SafeDt=min(0,5;0,1)=0,1 giây nên yaw tăng 4,5°, không phải 22,5°.

Các phép tính giả định station hiện hành, không bị ignore look input, không có nguồn ghi góc khác. Đây không phải kết quả engine đã chạy.

**Bài 4.** Nhấn 2 bị từ chối với count 2/1 trước bàn giao. Chọn first actor chỉ che hai nguồn tạo và phụ thuộc thứ tự duyệt. Bỏ guide đặt sẵn, để GameMode tạo một guide tại PlayerStart, mở lượt mới và kiểm tra count 1/1. Lệnh thất bại không đổi possession; không hứa World hoặc guide đang đi tự dừng.

**Bài 5.** Cần phản biện: station không cần locomotion; Character rồi tắt hàng loạt hành vi làm hợp đồng khó hiểu; Tick khóa vị trí che nguồn ghi cạnh tranh; hai input driver có thể nhận cùng lệnh; view target không thay possession. Phương án đúng yêu cầu: Pawn trạm với boom xoay; Controller nhận input duy nhất; dừng guide, Possess station và xác nhận GetPawn; quay lại đúng guide cũ. Nếu chỉ cần xem camera, phải đổi đặc tả rõ thay vì giả đã chuyển đại diện.

**Bài 6.** Guide vẫn có thể là Character và station vẫn có thể là Pawn nếu hợp đồng vận động/điều khiển không đổi. Nhưng nhận dạng người, chọn trạm, input và quyền chuyển đã thay đổi. Cần bằng chứng mapping gamepad không nhân đôi input; chọn station theo người/ID; authority/quyền chuyển; đồng bộ possession/camera/góc; tranh quyền và mất kết nối. Xóa guard không tự tạo replication hay kiểm chứng hai client. Kế hoạch phải ghi phần chưa thực hiện.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Pawn có thể đại diện bằng vị trí/trạng thái mà không có mesh nhìn thấy.
2. Có, Character là Pawn chuyên biệt; hợp đồng thêm vào không phù hợp mọi đại diện.
3. Không. Cần một đường tiêu thụ input thành vận động; APawn cơ sở không tự bảo đảm điều đó.
4. Guide gửi cường độ cho CharacterMovement tích phân; station tự tích phân tốc độ góc nên nhân thời gian.
5. Không. Kiểm tra GetPawn/Controller riêng với view target.
6. Không. Mẫu chỉ dừng vận tốc/yêu cầu nhảy/input chờ, không Destroy hoặc teleport.
7. Mesh là hình ảnh; yêu cầu locomotion mới quyết định cần Character hay không.
8. Không. Mẫu chủ động StopForHandoff trên sàn; AI/physics/script khác cần chính sách riêng.
9. Trước. Possession không đổi và chưa gọi StopForHandoff; không hứa guide/World ngừng Tick.
10. Còn quyền chuyển, state, thời điểm cập nhật, nhiều người và ca biên; ca chỉ nghiệm thu Standalone khi thật sự được chạy.

</details>

## 16. Checklist nghiệm thu

- [ ] Nêu được yêu cầu khiến guide là Character và station là Pawn.
- [ ] Chỉ ra một ví dụ trong Level chỉ cần Actor, không cần possession.
- [ ] Xác minh runtime dùng đúng GameMode và AExhibitAvatarController.
- [ ] Kiểm tra GameMode tạo đúng một guide, Level có đúng một station.
- [ ] Không có input driver hoặc Auto Possess khác cạnh tranh với fixture.
- [ ] Chỉ ra capsule và CharacterMovement của guide; không lấy BodyMarker thay cho collision vận động.
- [ ] Xác nhận guide đi qua AddMovementInput, không có Tick tự ghi location.
- [ ] Chỉ ra CameraBoom của station là thành phần nhận rotation, không phải root.
- [ ] Đối chiếu Actor transform station trước/sau khi xoay và reset view.
- [ ] Đối chiếu GetPawn cùng identity của guide qua vòng guide → station → guide.
- [ ] Kiểm tra thiếu/dư station bị từ chối mà không chọn phần tử đầu tiên.
- [ ] Ghi engine patch/build, map, Net Mode và trạng thái thực của từng cổng.
- [ ] Giữ NOT RUN cho các tiêu chí chưa có bằng chứng; không dùng code review làm log runtime.
- [ ] Không suy rộng sang animation hoàn chỉnh, multiplayer, respawn hoặc hiệu năng chưa đo.

**Điểm mang theo:** Chọn Character khi hợp đồng vận động của nó khớp yêu cầu; chọn Pawn cho đại diện khác và thiết kế phần còn thiếu; chọn Actor khi không cần một đại diện được possess.

## 17. Tài liệu tham khảo chính thức

Nguồn đối chiếu khái niệm/API, không chứng nhận mã đã build. Trang 5.5 được ghi rõ; kiểm tra header đúng bản engine trước tích hợp.

1. [Pawn — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/pawn-in-unreal-engine?application_version=5.6): đại diện và possession.
2. [Characters — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/characters-in-unreal-engine?application_version=5.6): thành phần và hợp đồng vận động.
3. [Controllers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/controllers-in-unreal-engine?application_version=5.6): quan hệ điều khiển.
4. [Setting Up a Character — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-character-in-unreal-engine?application_version=5.6): cấu hình lớp.
5. [AddMovementInput — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn/AddMovementInput?application_version=5.5): input và movement.
6. [Possess — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/Possess?application_version=5.5): authority và bàn giao.
7. [SetViewTargetWithBlend — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5): camera.
8. [PlayerTick — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/PlayerTick?application_version=5.5): vòng đọc input.
9. [BindKey — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInputComponent/BindKey?application_version=5.5): driver phím của fixture.
