# Đăng ký, kích hoạt và kết thúc vòng đời Component

> **Trọng tâm bài học:** Phân biệt registration, activation, gameplay và công việc do Component tự sở hữu bằng trạng thái cùng bằng chứng của đúng instance. **Nguyên tắc cốt lõi:** mở chức năng qua một hợp đồng được kiểm tra, đóng cổng trước cleanup rồi đối chiếu dữ liệu sau dừng; Tick tắt hoặc reference còn tồn tại không thay cho bằng chứng timer đã được thu hồi.

## Mục tiêu học tập

Sau bài học, bạn cần làm được sáu việc:

1. Phân biệt một Component đã được tạo, đã đăng ký, đã vào gameplay và đang hoạt động.
2. Giải thích vì sao Active, Tick Enabled và timer riêng không phải một trạng thái duy nhất.
3. Đặt trách nhiệm đúng vào OnRegister, BeginPlay, Deactivate, OnUnregister và EndPlay.
4. Thử ngừng rồi đăng ký lại cùng instance mà không gọi thủ công các hook của engine.
5. Đóng công việc do Component sở hữu theo cách gọi lặp vẫn an toàn.
6. Viết báo cáo có mã instance, World, thao tác và bằng chứng trước/sau thay vì chỉ ghi “đã tắt”.

## 1. Bối cảnh và điều kiện thực hành

Component còn trong cây có thể đã ngừng lấy mẫu; tắt Tick vẫn có thể để timer riêng chạy. Checkbox Active hay số BeginPlay không mô tả đủ trạng thái.

MonitorPulse không đọc thiết bị, gọi mạng hay sửa dữ liệu người chơi. Mẫu hợp lệ tăng số đếm rồi tạo giá trị bằng số đếm nhân 10. Ta kiểm ai cho phép làm việc và đường nào phải đóng trước khi vòng đời kết thúc.

Phần thực hành dùng UE 5.6 làm mốc khái niệm. Một số trang API chính thức được dẫn ở phiên bản 5.5 hoặc đường dẫn hiện hành của Epic; chữ ký và tên điều khiển cần được đối chiếu với bản engine bạn cài. Các bảng dưới đây là kết quả dự kiến từ hợp đồng và mã mẫu, không phải biên bản đã build hoặc chạy Unreal.

Điều kiện cho bàn thử:

- Một dự án C++ UE 5.6 chạy một người chơi, một World gameplay thông thường.
- Một map riêng mang tên L_ComponentLifeLab.
- Hai Actor rỗng làm host, đặt nhãn Monitor_A và Monitor_B.
- Mỗi host có đúng một instance UMonitorPulseComponent do class mẫu tạo ra.
- Không streaming level, không replication, không mô phỏng physics, không bật concurrent/async Tick và không thay class bằng Live Coding giữa một lượt thử. Các lệnh và callback của fixture chạy trên game thread.
- Chạy trong PIE; không bật Tick trong Editor cho Component mẫu.
- Mỗi lượt có điều kiện đầu vào riêng. Lượt R2 không được cộng tiếp kết quả từ R1 trừ khi đề nói rõ.

Bài có một nhánh C++ đầy đủ cho Component và một recipe gọi từ Blueprint. Đây không phải yêu cầu chuyển mọi Component sang C++. Native được dùng vì ta muốn quan sát cả OnRegister và OnUnregister, vốn không nên được giả định là hai event có thể override trực tiếp trong mọi Blueprint Component.

Blueprint thuần có thể thử activation/Tick/timer. Muốn khẳng định đã kiểm hook registration native, cần lớp native hoặc công cụ quan sát xác nhận; Custom Event mang tên OnRegister không tự là hook engine.

## 2. Các trục trạng thái, không phải một công tắc

Đọc riêng từng trục:

| Trục | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Tồn tại | Instance này còn hợp lệ để gọi không? | Reference hợp lệ, đúng owner và danh tính instance |
| Đăng ký | Instance đang được đăng ký với World/hệ thống engine chưa? | IsRegistered |
| Gameplay | Instance đã đi vào phần gameplay cần thiết chưa? | Dấu vết BeginPlay và cổng riêng Playing của fixture |
| Hoạt động | Tính năng đã chấp nhận yêu cầu mở hoạt động chưa? | IsActive cùng hợp đồng của class cụ thể |
| Tick | Tick function của Component có đang được cho phép không? | IsComponentTickEnabled và bộ đếm quan sát |
| Công việc riêng | Timer, subscription hoặc tác vụ do class tự tạo còn tồn tại không? | Handle timer, cổng Open, dấu vết callback |

Đây là các trục đối chiếu, không phải enum loại trừ nhau.

Một Component đã đăng ký nhưng chưa active là trạng thái bình thường. Chẳng hạn, một bộ giám sát sẵn sàng được người điều khiển mở khi bắt đầu một lượt xem hiện vật.

Một Component active nhưng đang tắt Tick cũng có thể hợp lệ. Nó có thể phản ứng bằng event hoặc timer. Trong fixture của bài, ta chủ động cho phép tắt Tick để chứng minh timer riêng không dựa vào TickComponent.

Một Component không còn đăng ký không nhất thiết đã bị hủy. Reference đến cùng instance có thể vẫn tồn tại và được dùng cho nhánh đăng ký lại hợp lệ. Điều này khác với việc cố đăng ký lại một Component đã bị DestroyComponent.

Ngược lại, reference không null không tự chứng minh đối tượng còn dùng được, đã đăng ký hoặc sẵn sàng nhận lệnh nghiệp vụ. Mỗi thao tác cần điều kiện của chính nó.

### 2.1. Active không đồng nghĩa với Visible hay Collision

Activate và Deactivate là giao diện activation của Component. Ý nghĩa cụ thể còn phụ thuộc class native kế thừa và phần xử lý bạn bổ sung.

Đừng suy ra các hệ quả sau chỉ từ tên hàm:

- Deactivate chắc chắn làm mọi mesh biến mất.
- Deactivate chắc chắn tắt toàn bộ collision.
- Deactivate tự tìm và xóa mọi timer do code khác lập.
- Activate bảo đảm một nguồn dữ liệu ngoài đã sẵn sàng.
- Active là quyền sử dụng tính năng đã được server xác nhận.

Muốn một chức năng dừng timer khi deactivate, hãy viết trách nhiệm đó rõ ràng trong class hoặc trong event xử lý được sở hữu rõ. Với một class khác, phải đọc hợp đồng và kiểm tra đúng class đó. Bài không sửa mặc định của Light, Audio, Niagara hay Movement Component.

### 2.2. Tick của Actor không phải Tick của Component

Host Actor và Component có các Tick function riêng. Tắt Actor Tick không phải bằng chứng đã tắt TickComponent; tắt TickComponent cũng không phải bằng chứng timer đã ngừng.

Trong fixture:

- Host không cần Tick để thực hiện các lệnh điều khiển bằng phím.
- Component có thể Tick để tăng TickObservations.
- Timer của Component lấy mẫu theo chu kỳ riêng.
- Lệnh lấy mẫu có kiểm soát có thể được gọi thủ công.
- Cả callback timer và lệnh thủ công phải đi qua cùng một cổng nhận mẫu.

Đó là lý do việc “không thấy số Tick tăng” chưa đủ để nghiệm thu chức năng đã ngừng.

## 3. Giao trách nhiệm cho đúng giai đoạn

Epic mô tả đăng ký là bước đưa Component vào các hệ thống cần thiết của engine. Component tạo dưới dạng subobject thông thường của Actor thường được engine xử lý đăng ký trong đường tạo Actor; instance tạo động cần đúng owner và quy trình đăng ký phù hợp. Không gọi RegisterComponent mỗi frame để “chắc chắn nó còn sống”. Xem [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6).

Cách chia trách nhiệm của bài:

| Điểm vào | Trách nhiệm trong MonitorPulse | Không làm ở đây |
|---|---|---|
| Constructor | Đặt cấu hình mặc định của Tick, auto activate và initialization | Không mở timer, không đọc dữ liệu gameplay |
| OnRegister | Ghi nhận lần vào đăng ký, giữ hook gọn | Không xem đây là bắt đầu một phiên giám sát mới |
| InitializeComponent | Ghi nhận initialization khi engine thực hiện | Không tự gọi BeginPlay |
| BeginPlay | Mở cổng Playing cho instance trong phiên gameplay | Không tự coi mọi hệ thống khác đã sẵn sàng |
| Activate | Kiểm điều kiện rồi mở công việc thuộc sở hữu | Không tạo timer trùng khi đã mở |
| Deactivate | Đóng cổng trước, xóa timer sở hữu và tắt Tick | Không hủy dữ liệu của Component khác |
| OnUnregister | Dừng phần việc đang mở trước khi rời đăng ký | Không hủy instance để thay thế cho unregister |
| EndPlay | Thu hồi quyền gameplay và dừng phần việc còn lại | Không chờ garbage collection làm thay cleanup |
| DestroyComponent | Dùng khi thật sự muốn kết thúc Component đó | Không dùng để “tạm dừng rồi resume” |

API InitializeComponent có điều kiện riêng, trong đó có đăng ký và bWantsInitializeComponent. BeginPlay của Component gắn với đường BeginPlay của owner hoặc đường tạo Component khi owner đã chơi; đừng biến bảng thành thứ tự tuyệt đối giữa mọi Actor trong mọi loại World. Các điểm này được mô tả ở [InitializeComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/InitializeComponent?application_version=5.5) và [BeginPlay](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/BeginPlay?application_version=5.5).

### 3.1. OnRegister có thể gặp lại mà không có phiên mới

Cùng instance có thể được đăng ký lại. Trong Editor, các đường dựng lại trạng thái cũng có thể dẫn đến registration mới. Vì vậy không reset điểm số, khởi động phiên hoặc tạo timer không guard ở OnRegister.

Hook cần gọi Super và làm đúng việc của một lượt đăng ký. Tài nguyên phụ tạo ở đây phải tránh trùng và có cleanup tương ứng. Không gọi hook thủ công.

RegisterEntries là bộ đếm chẩn đoán của đúng instance. So delta trong một lượt có RunId/World; không lấy lịch sử chỉnh sửa Editor làm số phiên gameplay.

### 3.2. EndPlay không phải tên khác của Unregister

Unregister phục vụ việc rời trạng thái đăng ký. EndPlay phục vụ việc kết thúc gameplay của Component đã đi vào gameplay. DestroyComponent là một thao tác khác nữa, có thể làm các bước kết thúc cần thiết và khiến instance không còn là ứng viên resume.

Đừng dựng một chuỗi bắt buộc “Deactivate → EndPlay → OnUnregister” rồi giả định mọi đường đi đều giống nhau. Engine có nhiều đường tạo và kết thúc, và subclass có thể bổ sung hành vi.

Điều ta kiểm soát trong mã mẫu là bất biến: dù dừng qua Deactivate, nhánh unregister của bài hay EndPlay, cổng nhận mẫu phải đóng và timer do MonitorPulse sở hữu phải được thu hồi. Nếu cleanup gặp lại, nó không được mở thêm công việc hoặc tăng StopEntries vô hạn.

## 4. Một hợp đồng dừng có thể gọi lặp

MonitorPulse có hai cổng riêng:

- Playing: engine đã đưa instance vào gameplay và chưa có EndPlay trong fixture.
- Open: ứng dụng đã chấp nhận một lần Activate hợp lệ và chưa dừng phần việc đó.

Điều kiện nhận một mẫu:

```text
AcceptSample =
    Playing
    AND Registered
    AND Active
    AND Open
```

Tick Enabled không nằm trong biểu thức này. Đây là lựa chọn có chủ đích để thử tắt Tick mà vẫn giữ timer hoạt động. Với sản phẩm khác, bạn có thể chọn hợp đồng khác, nhưng phải viết và kiểm chứng nó.

Quy trình dừng:

1. Đặt Open thành false trước mọi thao tác khác.
2. Tắt Tick của chính Component.
3. Dùng handle và World đã giữ để xóa đúng timer thuộc sở hữu.
4. Làm rỗng handle cùng reference World chẩn đoán.
5. Để class nền xử lý phần activation tương ứng.
6. Giữ dữ liệu đếm đã có để việc dừng không xóa bằng chứng.

Nếu một callback đi vào trong lúc chức năng không còn quyền hoạt động, cổng nhận mẫu từ chối. Cổng là lớp bảo vệ về ý nghĩa; việc xóa timer là lớp thu hồi tài nguyên. Hai lớp bổ sung nhau chứ không thay thế nhau.

Không phải mọi loại công việc đều biến mất chỉ vì timer của đối tượng bị xóa. Một tác vụ ngoài đang chạy, một payload đã xếp ở hàng đợi khác hoặc một callback do hệ thống khác sở hữu cần cơ chế hủy/phiên riêng. Fixture không tạo bất đồng bộ, nên không tuyên bố đã giải quyết các trường hợp đó.

```mermaid
flowchart TD
    A["Có reference đúng instance"] --> B{"Registered?"}
    B -- "Không" --> C["Không nhận Activate nghiệp vụ"]
    B -- "Có" --> D{"Playing và World gameplay?"}
    D -- "Không" --> C
    D -- "Có" --> E{"Open đã mở?"}
    E -- "Có" --> F["Giữ một timer, không start trùng"]
    E -- "Không" --> G["Activate hợp lệ"]
    G --> H["Open=true, tạo timer sở hữu"]
    H --> I["Tick và timer là hai đường riêng"]
    I --> J{"Lệnh dừng / unregister / EndPlay?"}
    J -- "Chưa" --> K["Mỗi mẫu kiểm lại cổng"]
    K --> I
    J -- "Có" --> L["Open=false trước"]
    L --> M["Tắt tick, clear đúng handle"]
    M --> N["Đọc snapshot và kiểm thử mẫu bị từ chối"]
```

## 5. Dựng lớp MonitorPulse bằng C++

Phần này là mã mẫu tự chứa cho một Component thử nghiệm. Nó chưa được build trong bài. Tạo dự án tên MonitorLab, tạo ActorComponent C++ mang tên MonitorPulseComponent rồi thay phần class bằng nội dung dưới đây. Nếu module dự án của bạn có tên khác, thay MONITORLAB_API bằng macro export của module đó; không đổi tên generated header một cách tùy ý.

Hai file dành cho dự án thực hành riêng, không sửa repository dữ liệu khóa học hay dự án quan trọng.

### 5.1. Header

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "TimerManager.h"
#include "MonitorPulseComponent.generated.h"

UCLASS(ClassGroup=(Custom), meta=(BlueprintSpawnableComponent))
class MONITORLAB_API UMonitorPulseComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UMonitorPulseComponent();

    virtual void Activate(bool bReset = false) override;
    virtual void Deactivate() override;

    UFUNCTION(BlueprintCallable, Category="MonitorLab")
    bool TakeControlledSample();

    UFUNCTION(BlueprintCallable, Category="MonitorLab")
    bool LabSuspendRegistration();

    UFUNCTION(BlueprintCallable, Category="MonitorLab")
    bool LabResumeRegistration();

    UFUNCTION(BlueprintPure, Category="MonitorLab")
    FString ReadLabState() const;

protected:
    virtual void OnRegister() override;
    virtual void OnUnregister() override;
    virtual void InitializeComponent() override;
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    virtual void TickComponent(
        float DeltaTime,
        ELevelTick TickType,
        FActorComponentTickFunction* ThisTickFunction) override;

private:
    bool CanAcceptSample() const;
    bool RecordSample();
    void TimerPulse();
    void StopOwnedWork();

    bool bPlaying = false;
    bool bOpen = false;

    int32 RegisterEntries = 0;
    int32 UnregisterEntries = 0;
    int32 InitializeEntries = 0;
    int32 BeginEntries = 0;
    int32 EndEntries = 0;
    int32 StartEntries = 0;
    int32 StopEntries = 0;
    int32 Samples = 0;
    int32 LastValue = 0;
    int32 TickObservations = 0;
    int32 TimerCallbacks = 0;
    int32 ManualRequests = 0;
    int32 RejectedSamples = 0;
    int32 RejectedStarts = 0;

    FTimerHandle PulseHandle;
    TWeakObjectPtr<UWorld> TimerWorld;
};
```

Hai hàm LabSuspendRegistration và LabResumeRegistration chỉ phục vụ bàn thử. Trong sản phẩm, hãy mở một giao diện do đúng chủ sở hữu điều khiển và có hợp đồng readiness, thay vì để mọi caller tùy ý đổi registration.

### 5.2. Source

```cpp
#include "MonitorPulseComponent.h"

#include "Engine/World.h"
#include "GameFramework/Actor.h"

UMonitorPulseComponent::UMonitorPulseComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = false;

    bAutoActivate = false;
    bWantsInitializeComponent = true;
}

void UMonitorPulseComponent::OnRegister()
{
    Super::OnRegister();
    ++RegisterEntries;
}

void UMonitorPulseComponent::OnUnregister()
{
    ++UnregisterEntries;
    Deactivate();
    Super::OnUnregister();
}

void UMonitorPulseComponent::InitializeComponent()
{
    Super::InitializeComponent();
    ++InitializeEntries;
}

void UMonitorPulseComponent::BeginPlay()
{
    Super::BeginPlay();
    ++BeginEntries;
    bPlaying = true;

    UE_LOG(LogTemp, Display, TEXT("MONITOR BEGIN %s %s"),
        *GetPathName(), *ReadLabState());
}

void UMonitorPulseComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    ++EndEntries;
    bPlaying = false;
    Deactivate();

    UE_LOG(LogTemp, Display, TEXT("MONITOR END %s Reason=%d %s"),
        *GetPathName(), static_cast<int32>(Reason), *ReadLabState());

    Super::EndPlay(Reason);
}

void UMonitorPulseComponent::Activate(bool bReset)
{
    UWorld* World = GetWorld();

    if (!bPlaying || !IsRegistered() || !World || !World->IsGameWorld())
    {
        ++RejectedStarts;
        return;
    }

    // Quy tac cua class nay: goi lai khi da mo la no-op, ke ca bReset.
    if (bOpen)
    {
        return;
    }

    Super::Activate(bReset);

    if (!IsActive())
    {
        ++RejectedStarts;
        return;
    }

    bOpen = true;
    ++StartEntries;
    TimerWorld = World;

    SetComponentTickEnabled(true);
    World->GetTimerManager().SetTimer(
        PulseHandle,
        this,
        &UMonitorPulseComponent::TimerPulse,
        0.5f,
        true,
        0.5f);
}

void UMonitorPulseComponent::StopOwnedWork()
{
    const bool bHadOwnedWork = bOpen || PulseHandle.IsValid();

    // Dong cong truoc khi thu hoi tai nguyen.
    bOpen = false;
    SetComponentTickEnabled(false);

    if (UWorld* World = TimerWorld.Get())
    {
        World->GetTimerManager().ClearTimer(PulseHandle);
    }

    PulseHandle.Invalidate();
    TimerWorld.Reset();

    if (bHadOwnedWork)
    {
        ++StopEntries;
    }
}

void UMonitorPulseComponent::Deactivate()
{
    StopOwnedWork();
    Super::Deactivate();

    // Hop dong class thu nghiem khong de tick chay sau lenh dung.
    SetComponentTickEnabled(false);
}

bool UMonitorPulseComponent::CanAcceptSample() const
{
    return bPlaying && bOpen && IsRegistered() && IsActive();
}

bool UMonitorPulseComponent::RecordSample()
{
    if (!CanAcceptSample())
    {
        ++RejectedSamples;
        return false;
    }

    ++Samples;
    LastValue = Samples * 10;
    return true;
}

void UMonitorPulseComponent::TimerPulse()
{
    ++TimerCallbacks;
    RecordSample();
}

bool UMonitorPulseComponent::TakeControlledSample()
{
    ++ManualRequests;
    return RecordSample();
}

void UMonitorPulseComponent::TickComponent(
    float DeltaTime,
    ELevelTick TickType,
    FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

    if (CanAcceptSample())
    {
        ++TickObservations;
    }
}

bool UMonitorPulseComponent::LabSuspendRegistration()
{
    if (!bPlaying || !IsRegistered())
    {
        return false;
    }

    UnregisterComponent();
    return !IsRegistered();
}

bool UMonitorPulseComponent::LabResumeRegistration()
{
    if (!bPlaying || IsRegistered() || !IsValid(GetOwner()))
    {
        return false;
    }

    RegisterComponent();
    return IsRegistered();
}

FString UMonitorPulseComponent::ReadLabState() const
{
    bool bTimerActive = false;

    if (UWorld* World = TimerWorld.Get())
    {
        bTimerActive = World->GetTimerManager().IsTimerActive(PulseHandle);
    }

    return FString::Printf(
        TEXT("R=%d A=%d T=%d Playing=%d Open=%d Timer=%d ")
        TEXT("RegIn=%d UnregIn=%d Init=%d Begin=%d End=%d ")
        TEXT("Starts=%d Stops=%d Samples=%d Last=%d ")
        TEXT("TickObs=%d TimerCalls=%d Manual=%d RejectSample=%d RejectStart=%d"),
        IsRegistered() ? 1 : 0,
        IsActive() ? 1 : 0,
        IsComponentTickEnabled() ? 1 : 0,
        bPlaying ? 1 : 0,
        bOpen ? 1 : 0,
        bTimerActive ? 1 : 0,
        RegisterEntries,
        UnregisterEntries,
        InitializeEntries,
        BeginEntries,
        EndEntries,
        StartEntries,
        StopEntries,
        Samples,
        LastValue,
        TickObservations,
        TimerCallbacks,
        ManualRequests,
        RejectedSamples,
        RejectedStarts);
}
```

### 5.3. Những lựa chọn cần đọc trước khi dùng code

Code không định nghĩa activation cho mọi Component trong engine. Nó override giao diện native để tạo hợp đồng riêng:

- Bắt đầu hợp lệ thì mở timer và Tick.
- Gọi Activate lại khi Open đã true không tạo phiên mới và không reset dữ liệu.
- Deactivate luôn thu hồi timer của class này.
- Gọi dừng lặp không làm StopEntries tăng thêm nếu không còn công việc thuộc sở hữu.
- Unregister sử dụng cùng đường dừng trước khi gọi phần unregister của class nền.
- Re-register không tự mở lại dịch vụ; người điều khiển phải đọc trạng thái rồi Activate.

Tham số bReset của giao diện gốc không phải tên gọi chung cho “xóa Samples”. Class mẫu chủ động không mở reset trong lúc đã chạy. Một sản phẩm cần reset dữ liệu nên có lệnh ResetSession riêng với điều kiện chấp nhận và bằng chứng, không mượn ý nghĩa không rõ của một tham số kế thừa. Xem mô tả native của [Activate](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UActorComponent/Activate?application_version=5.5).

Các bộ đếm chỉ để quan sát một lượt, không lưu game/replicated hay bảo đảm hiệu năng. Baseline không gắn handler vào delegate activation của class nền để gọi lồng Activate/Deactivate; các lệnh ở đây được gửi tuần tự từ bộ điều khiển. Nếu mở callback như vậy, phải thiết kế lại giao thức chuyển trạng thái và thử reentrancy, không xem guard bOpen hiện tại là bảo đảm cho mọi lệnh gọi lồng.

Timer không tăng TickObservations; TickComponent không tạo mẫu. Hai đường cố ý độc lập.

## 6. Sản phẩm mẫu: dựng bàn thử MonitorDesk

### 6.1. Tạo hai host không có phụ thuộc chéo

Sau khi biên dịch lớp mẫu trong dự án thực hành:

1. Trong folder `/Game/ComponentLifeLab`, tạo một Blueprint Actor tên BP_MonitorHost.
2. Giữ một Scene Component làm root hoặc dùng DefaultSceneRoot phù hợp.
3. Thêm MonitorPulse Component native, đặt tên MonitorPulse.
4. Trong Details của Component, xác nhận Auto Activate đang tắt, Tick có thể hoạt động nhưng không bắt đầu được bật.
5. Không thêm một ActorComponent Blueprint trùng tên hoặc một bản MonitorPulse thứ hai.
6. Đặt hai BP_MonitorHost vào L_ComponentLifeLab.
7. Đặt nhãn hai instance là Monitor_A và Monitor_B.
8. Lưu map và Blueprint trước khi chạy.

Có thể thêm Cube hoặc Text Render để phân biệt host, nhưng không cho phần nhìn sở hữu timer/tự Activate. Nhãn không thay thế danh tính Component.

### 6.2. Bộ điều khiển Blueprint tối thiểu

Dùng Level Blueprint của map thử. Từ Outliner, tạo reference tới Monitor_A và Monitor_B, rồi lấy đúng MonitorPulse Component của từng host.

Trong Level Blueprint:

- Cho phép nhận input bằng Enable Input với Player Controller 0 trong Event BeginPlay của Level.
- Mỗi phím gọi trực tiếp một lệnh trên reference Component đã biết.
- Mỗi lệnh được nối tiếp bằng Print String của ReadLabState.
- Dùng Print to Log cho báo cáo; không chỉ nhìn một thông báo ngắn trên màn hình.
- Không đặt Activate ở Event BeginPlay của Level. Bắt đầu bằng phím sau khi đã thấy MONITOR BEGIN của instance cần kiểm tra.
- Không dùng Get All Actors of Class mỗi lần bấm phím để chọn một đối tượng theo thứ tự trả về.
- Nếu reference không hợp lệ, in mã BLOCKED và dừng lệnh đó.

Bảng gợi ý phím cho máy thực hành Windows; nếu trùng input của project, chọn phím khác và ghi lại binding thật:

| Phím | Target | Lệnh |
|---|---|---|
| 1 | A | Activate với Reset=false |
| 2 | A | Deactivate |
| 3 | A | Set Component Tick Enabled=false |
| 4 | A | Set Component Tick Enabled=true |
| 5 | A | Take Controlled Sample rồi in bool trả về |
| 6 | A | Lab Suspend Registration rồi in bool |
| 7 | A | Lab Resume Registration rồi in bool |
| 8 | A | Read Lab State |
| 9 | B | Read Lab State |
| 0 | B | Activate với Reset=false |

Đừng giữ phím để phát lặp input. Một dòng trong bảng thử tương ứng một lần gọi lệnh có ghi nhận. Nếu input tự lặp trong cấu hình hiện tại, thay bằng sự kiện nhả phím hoặc một bộ điều khiển thực hiện từng bước có xác nhận.

ReadLabState là một snapshot đơn. Khi Open đang true, timer hoặc Tick có thể tạo thay đổi giữa hai lần bấm. Không dùng hai ảnh cách nhau không rõ thời gian để khẳng định Samples chỉ tăng đúng một đơn vị từ một lệnh thủ công.

### 6.3. Khóa baseline

Khởi động một phiên PIE mới, chờ cả hai Component ghi MONITOR BEGIN rồi đọc A và B.

Baseline nghiệp vụ mong đợi:

```text
R=1 A=0 T=0 Playing=1 Open=0 Timer=0
Starts=0 Stops=0 Samples=0 Last=0
TimerCalls=0 Manual=0 RejectSample=0 RejectStart=0
```

RegisterEntries và InitializeEntries cần được ghi thực tế cùng đường tạo instance. Không ép chúng bằng một giá trị toàn cục nếu Editor hoặc phiên bản đang dùng đã có đường đăng ký riêng.

Bắt đầu mỗi lượt bằng một phiên mới là lựa chọn dễ đối chiếu nhất. Không xóa Samples từ Debugger để làm kết quả có vẻ khớp. Nếu baseline không đúng, ghi BLOCKED và xác định cấu hình class, Auto Activate, số Component hoặc lệnh startup nào đã khác.

## 7. Sáu lượt thử độc lập

Mọi con số dưới đây là dữ kiện kỳ vọng của bài. Phần “quan sát thật” phải do người thực hành điền. Không cộng Samples của R1 vào R2.

### 7.1. R1 — Đăng ký chưa đồng nghĩa với active

Từ baseline mới:

1. Chụp snapshot A và B.
2. Gọi TakeControlledSample trên A một lần.
3. Đọc A ngay sau lệnh.
4. Đọc B làm đối chứng.

Kỳ vọng cho A:

- Bool nhận mẫu là false.
- Samples vẫn 0, LastValue vẫn 0.
- ManualRequests thành 1.
- RejectedSamples thành 1.
- Registered vẫn true, Playing vẫn true nhưng Active và Open đều false.
- B không có ManualRequests hoặc RejectedSamples tăng vì không nhận lệnh.

Đây là một kết quả quan trọng: reference hợp lệ và đã đăng ký không cho phép bỏ qua giao diện mở dịch vụ.

### 7.2. R2 — Tắt Tick không xóa timer riêng

Từ baseline mới:

1. Activate A đúng một lần; đọc snapshot xác nhận Active, Open và Timer đều true.
2. Gọi Set Component Tick Enabled=false trên A.
3. Đọc snapshot chốt S_before, trong đó Tick Enabled=false.
4. Để World tiếp tục chạy cho tới khi TimerCalls có thay đổi hoặc có một lỗi quan sát cần ghi.
5. Đọc S_after, sau đó Deactivate A để kết thúc lượt.
6. Đọc B; B phải còn baseline nghiệp vụ nếu chưa nhận lệnh.

Dữ kiện cần so:

| Đại lượng | Kỳ vọng giữa S_before và S_after |
|---|---|
| T | Giữ 0 |
| A, Open | Giữ 1 |
| Timer | Đang active nếu chưa có lệnh dừng |
| TickObservations | Không tăng trong đoạn đã tắt Tick |
| TimerCallbacks | Có thể tăng khi timer đến lượt trong World đang chạy |
| Samples | Tăng theo callback hợp lệ, không phụ thuộc Tick |
| B | Không được mở hoặc lấy mẫu theo A |

Không chốt “đợi đúng một giây thì chắc chắn có hai mẫu”. Timer phụ thuộc việc World được cập nhật, pause, thời điểm lấy snapshot và cấu hình engine. Điều cần chứng minh là đường timer vẫn có khả năng hoạt động khi TickComponent tắt, với bằng chứng callback của chính instance.

Nếu timer không tiến vì PIE đang pause, chưa bắt đầu World hoặc có lỗi mã, không đổi kết luận bằng cách tự nhập số. Ghi trạng thái và kiểm tra nguồn dừng trước.

### 7.3. R3 — Dừng phải khóa cả đường thủ công

Từ baseline mới:

1. Activate A.
2. Chờ có ít nhất một mẫu hoặc dùng TakeControlledSample hợp lệ.
3. Deactivate A.
4. Ghi snapshot D0.
5. Gọi TakeControlledSample một lần; phải trả false.
6. Deactivate A thêm một lần.
7. Ghi snapshot D1, tiếp tục World rồi ghi D2.

Điều kiện:

- Sau lần dừng đầu tiên, Open=false, Active=false, Tick=false, Timer=false.
- Samples và LastValue không thay đổi do yêu cầu bị từ chối.
- ManualRequests và RejectedSamples tăng thêm 1 từ lệnh ở bước 5.
- StopEntries không tăng thêm vì lần Deactivate lặp ở bước 6.
- TimerCallbacks không tăng thêm từ timer đã được class thu hồi.
- B không thay đổi nghiệp vụ.

Đừng so tổng Sample giữa một thời điểm còn mở và thời điểm bấm dừng mà bỏ qua các callback hợp lệ xen giữa. Mốc D0 đã ở sau dừng là mốc phù hợp để chứng minh ổn định.

### 7.4. R4 — Unregister rồi register lại cùng instance

Từ baseline mới:

1. Activate A.
2. Ghi đường dẫn instance, BeginEntries và Samples trước khi ngừng đăng ký.
3. Gọi LabSuspendRegistration; yêu cầu kết quả true.
4. Đọc U0 và thử TakeControlledSample một lần.
5. Gọi Activate khi A vẫn không đăng ký; kiểm RejectedStarts.
6. Gọi LabResumeRegistration; yêu cầu true và đọc U1.
7. Chưa Activate; kiểm A chưa tự mở dịch vụ.
8. Activate A bằng một yêu cầu mới và lấy một mẫu có kiểm soát.
9. Deactivate A trước khi kết thúc lượt.

Kỳ vọng của đường thử cùng instance trong phiên này:

- Sau Suspend, Registered=false, Open=false, Active=false, Timer=false.
- Cổng mẫu từ chối; không tự tăng Samples từ việc còn giữ reference.
- Activate khi chưa đăng ký bị từ chối.
- Sau Resume, Registered=true; dịch vụ vẫn đóng.
- Danh tính instance và Samples trước đó được giữ, không tạo đối tượng mới.
- RegisterEntries tăng từ một lần register thực sự; UnregisterEntries đã ghi lượt rời đăng ký.
- Không cần và không được gọi BeginPlay thủ công để resume.

Trong đường re-register thông thường của cùng instance đã BeginPlay, không dùng việc quay lại OnRegister để tái lập phiên gameplay. Hãy đọc BeginEntries thật thay vì viết sẵn “BeginPlay chắc chắn chạy lại”. Nếu bản engine hoặc class khác tạo EndPlay và đóng Playing trong một nhánh riêng, LabResumeRegistration của fixture sẽ từ chối; dừng và xem lại đường đời, không lách bằng cách đặt bPlaying=true từ bên ngoài.

Chỉ so các lần tăng từ snapshot của cùng instance. Nếu Live Coding hoặc compile Blueprint đã thay instance giữa lượt, R4 không còn là thử cùng đối tượng.

### 7.5. R5 — Gọi Activate lặp không nhân đôi công việc

Từ baseline mới:

1. Activate A.
2. Đọc Starts, Open và Timer.
3. Gọi Activate A thêm hai lần, trong đó một lần có Reset=true.
4. Đọc lại, giữ bằng chứng mỗi lệnh.
5. Deactivate A rồi đọc trạng thái.

Theo hợp đồng class mẫu, Starts chỉ tăng 1 cho khoảng Open liên tục đó. Hai yêu cầu lặp không tạo timer mới và không reset Samples.

Dữ kiện này không phải bảo đảm của mọi subclass UActorComponent. Nó là kết quả từ nhánh if (bOpen) của MonitorPulse. Nếu bạn bỏ guard để bắt đầu lại phiên, phải viết lại yêu cầu nghiệp vụ và bảng kiểm; không dùng tên bReset để suy đoán.

Thử thêm bật Tick khi inactive: TickComponent có thể được gọi nhưng không tăng TickObservations vì cổng còn đóng. Sau đó Deactivate đưa Tick Enabled về false.

### 7.6. R6 — EndPlay đóng trước khi World rời đi

Từ baseline mới:

1. Activate A.
2. Xác nhận Open và Timer đang mở.
3. Kết thúc PIE theo cách thông thường.
4. Đọc MONITOR END trong Output Log, cùng đường dẫn instance và Reason.
5. Không gọi thêm method trên reference cũ sau khi PIE kết thúc.
6. Chạy một phiên PIE mới để có bộ đếm của instance mới.

Kỳ vọng trong log của Component đã đi vào gameplay:

- EndEntries phản ánh lượt kết thúc của đúng instance.
- Playing và Open đã false trước phần Super EndPlay của mã mẫu.
- Timer do MonitorPulse sở hữu đã được class thu hồi khi còn đường lấy World thích hợp.
- Không lấy việc Editor đã trở về màn hình chỉnh sửa làm bằng chứng cleanup hoàn tất; cần log và phạm vi instance.
- Không kỳ vọng dữ liệu runtime tự được lưu vào asset hoặc map.

R6 kiểm đường kết thúc World/owner, không đo thời điểm thu hồi bộ nhớ. [EndPlay](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/EndPlay?application_version=5.5) và [DestroyComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/DestroyComponent?application_version=5.5) mô tả các trách nhiệm khác nhau; không dùng cả hai như một nút tạm dừng.

## 8. Nhánh tạo động và phạm vi của Blueprint

Baseline dùng Component thêm sẵn để giảm biến. Khi cần thử Component tạo trong lúc owner đã ở gameplay, bạn có thể tạo nhánh riêng bằng C++.

Đây là recipe bổ sung cho một class host do bạn tạo. Nó không thay thế hai file Component, cũng không phải yêu cầu chép vào một file bất kỳ. Khai báo property và method trong đúng header class host, rồi định nghĩa trong source của chính host đó:

```cpp
// Trong header cua host Actor, sau khi da forward declare class.
class UMonitorPulseComponent;

UPROPERTY(Transient)
TObjectPtr<UMonitorPulseComponent> RuntimeMonitor = nullptr;

UFUNCTION(BlueprintCallable, Category="MonitorLab")
UMonitorPulseComponent* CreateRuntimeMonitor();
```

```cpp
// Trong source cua host Actor, include MonitorPulseComponent.h.
UMonitorPulseComponent* AYourHostActor::CreateRuntimeMonitor()
{
    if (IsValid(RuntimeMonitor))
    {
        return RuntimeMonitor;
    }

    if (!HasActorBegunPlay())
    {
        return nullptr;
    }

    UMonitorPulseComponent* Candidate =
        NewObject<UMonitorPulseComponent>(this);

    if (!Candidate)
    {
        return nullptr;
    }

    AddInstanceComponent(Candidate);
    RuntimeMonitor = Candidate;
    Candidate->RegisterComponent();

    return Candidate;
}
```

AYourHostActor là class host thật của người học. Recipe là phần ghép, không phải một Actor class hoàn chỉnh; gọi sau BeginPlay, giữ reference rồi đọc snapshot trước Activate.

Các điểm cần kiểm:

- Outer là owner Actor đúng; không tạo Component với outer tùy tiện rồi kỳ vọng có World phù hợp.
- Giữ reference đúng lifetime và không tạo một instance mới mỗi lần bấm Start.
- RegisterComponent không có nghĩa tự mở dịch vụ giám sát, vì bAutoActivate của class đã tắt.
- Nếu instance đã có BeginPlay, không tự gọi thêm một lần.
- Nếu đăng ký thất bại hoặc snapshot chưa có Playing, ghi BLOCKED; không tự gọi hook để “sửa thứ tự”.
- Nhánh này có output path khác baseline, nên phải ghi một RunId mới.
- Nếu DestroyComponent được dùng để kết thúc hẳn instance động, caller phải bỏ reference nghiệp vụ và không đem instance đó vào nhánh Resume.

Trang [RegisterComponent hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UActorComponent/RegisterComponent) mô tả việc đăng ký cùng tạo các trạng thái liên quan; tài liệu API hiện hành có thể khác đường dẫn của UE 5.6. Đối chiếu header và bản engine thực tế trước khi dùng nhánh tạo động.

### 8.1. Những gì Blueprint làm được trong bàn thử

Với lớp native ở trên, Blueprint gọi các UFUNCTION và các API inherited đã được mở cho Blueprint. Nó không override native hook chỉ bằng cách đặt tên một Custom Event.

Một ActorComponent Blueprint thuần có thể dùng:

- Event BeginPlay và EndPlay phù hợp class.
- On Component Activated/Deactivated để nối hành vi do thiết kế quy định.
- Set Component Tick Enabled cho đúng Target.
- Timer handle cùng Clear and Invalidate Timer by Handle.
- Cổng nghiệp vụ riêng trước mỗi callback.

Nhưng node tạo/thêm Component có thể tự đăng ký tùy API và tùy chọn. Đừng giả định một node Add Component đã để instance trong trạng thái “mới chỉ NewObject, chưa register”. Ghi rõ API/node bạn chọn và đọc snapshot sau từng bước. Khi cần điều khiển registration native có chủ đích, dùng helper giới hạn như trong bài thay vì suy từ thumbnail hoặc cây Components.

## 9. Bằng chứng để chốt sản phẩm nhỏ

Bộ bàn giao tối thiểu:

1. Phiên bản engine, loại World và cấu hình một người chơi.
2. Tên class native, Blueprint host, map và hai instance A/B.
3. Ảnh cho thấy mỗi host có đúng một MonitorPulse.
4. Danh sách binding thật dùng cho từng lệnh.
5. Snapshot trước/sau cho R1 đến R6, mỗi lượt có RunId riêng.
6. Log Begin/End, path instance và Reason của R6.
7. Bảng PASS/FAIL/BLOCKED/NOT RUN cho các điều kiện nghiệm thu.
8. Phần chưa kiểm và lý do, đặc biệt nhánh tạo động hoặc packaged build.

Mẫu bản ghi trung thực trước khi chạy:

```json
{
  "fixture": "MonitorDesk",
  "map": "/Game/ComponentLifeLab/L_ComponentLifeLab",
  "engineBaseline": "UE 5.6",
  "actors": ["Monitor_A", "Monitor_B"],
  "componentClass": "UMonitorPulseComponent",
  "hostBlueprint": "/Game/ComponentLifeLab/BP_MonitorHost",
  "referenceIdentity": {
    "A": {"actorLabel": "Monitor_A", "componentName": "MonitorPulse", "observedPath": null},
    "B": {"actorLabel": "Monitor_B", "componentName": "MonitorPulse", "observedPath": null}
  },
  "expectedBaseline": {
    "Registered": true, "Active": false, "TickEnabled": false,
    "Playing": true, "Open": false, "TimerActive": false,
    "Starts": 0, "Stops": 0, "Samples": 0, "LastValue": 0
  },
  "acceptanceScope": "Independent R1 to R6; dynamic branch reported separately",
  "handoffStatus": "NOT RUN",
  "runs": {
    "R1": "NOT RUN",
    "R2": "NOT RUN",
    "R3": "NOT RUN",
    "R4": "NOT RUN",
    "R5": "NOT RUN",
    "R6": "NOT RUN",
    "DynamicBranch": "NOT RUN"
  },
  "observedSnapshots": [],
  "buildResult": null,
  "limitations": [
    "No Unreal compilation or execution recorded",
    "No replication, streaming or asynchronous work tested",
    "No performance or packaged-build acceptance claimed"
  ]
}
```

Tiêu chí chấp nhận:

| Mã | Given — điều kiện và lượt thử | When — thao tác | Then — điều kiện đạt và bằng chứng |
|---|---|---|---|
| MD-01 | Baseline của R1 đến R6, đúng một instance mỗi host, cùng World/phiên đã ghi | Đợi dấu MONITOR BEGIN rồi đọc A/B, chưa Activate | Registered=true nhưng Active/Open/Timer=false; đối chiếu expectedBaseline và path thực tế, không ép số RegisterEntries |
| MD-02 | R1 mới, A đóng và dữ liệu bằng 0 | Gọi TakeControlledSample đúng một lần trên A | Trả false; Manual/RejectSample tăng 1, Samples/Last giữ 0; B không nhận yêu cầu |
| MD-03 | R2 đã Activate A hợp lệ, World tiếp tục cập nhật | Tắt Tick của A rồi so S_before/S_after | T giữ 0 và TickObs không tăng; có dấu TimerCalls/Samples tăng qua callback hợp lệ. Thiếu callback hoặc World không chạy thì chưa đủ bằng chứng, không ghi PASS |
| MD-04 | R3 đã có dữ liệu, A đang mở | Deactivate rồi lấy D0; thử mẫu thủ công ở trạng thái đóng | Open/Active/Tick/Timer=false; mẫu bị từ chối, Samples/Last không đổi từ D0, dữ liệu đếm không bị xóa để làm đẹp kết quả |
| MD-05 | R3 đã đóng và R5 có một khoảng Open liên tục | Gọi Deactivate thêm; trong lượt R5 độc lập gọi Activate lặp theo đề | StopEntries không tăng vì cleanup rỗng; Starts của khoảng Open chỉ tăng 1. Ghi từng snapshot, không cộng hai lượt |
| MD-06 | R4 giữ đúng cùng instance đã BeginPlay và vẫn thuộc đường đời cho phép | Suspend registration, thử mẫu/Activate, rồi Resume nhưng chưa mở lại | Unregistered thì từ chối công việc; sau Resume Registered=true nhưng Open/Timer=false, dữ liệu được giữ. Nếu Playing đã đóng hoặc identity đổi thì BLOCKED, không ép BeginPlay |
| MD-07 | R5 đang Open với một timer sở hữu | Activate thêm hai lần, gồm một lần Reset=true, sau đó Deactivate | Không nhân start/timer hoặc reset Samples; sau dừng kiểm cổng và timer. Đây là hợp đồng MonitorPulse, không phải luật cho mọi subclass |
| MD-08 | R6 đã mở A, log và danh tính phiên còn được giữ | Kết thúc PIE bình thường, đọc MONITOR END rồi bỏ reference nghiệp vụ cũ | Log ghi Playing/Open=false và trạng thái cleanup của đúng instance; phiên mới có identity mới. Không gọi reference cũ hoặc dùng thời điểm GC để thay phép kiểm |
| MD-09 | B được giữ làm đối chứng trong từng R1 đến R6 | Chỉ gửi các lệnh được chỉ định cho A; riêng R6 kết thúc cả World | B không tăng Starts/Samples/Manual do lệnh của A; ở R6, B vẫn được ghi EndPlay của chính nó khi World kết thúc. So snapshot theo đúng phạm vi, không yêu cầu mọi lifecycle counter của B bất biến |
| MD-10 | Có đủ bản ghi các lượt chính, nhánh động được tách riêng | Tổng hợp MD-01 đến MD-09 cùng log, snapshot và điều kiện môi trường | Mỗi mục có PASS/FAIL/BLOCKED/NOT RUN cùng bằng chứng; chỉ chốt phạm vi chính khi các mục bắt buộc đạt, không suy ra packaged-build hoặc hiệu năng chưa đo |

Bốn lý do thiết kế cần giải thích khi bàn giao:

- Dùng ActorComponent không có hình học để trạng thái render/collision không che câu hỏi về registration và công việc riêng.
- Giữ timer và Tick thành hai đường quan sát độc lập để có phản ví dụ rõ ràng cho cách hiểu “tắt Tick là dừng mọi thứ”.
- Dừng qua một hàm sở hữu chung để Deactivate, OnUnregister và EndPlay có thể gặp lại mà không tạo một quy trình cleanup lệch nhau.
- Không auto activate sau re-register để người điều khiển phải xác nhận trạng thái rồi chủ động mở lại, thay vì âm thầm tiếp tục lấy mẫu.

Nếu một điều kiện bắt buộc FAIL, giữ nguyên snapshot lỗi và dừng kết luận hoàn tất. Không sửa trực tiếp counters trong debugger, đổi class hoặc bỏ nhánh thử rồi ghi tất cả PASS.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả cần kiểm | Cách sửa và bằng chứng |
|---|---|---|
| Component có trong cây nhưng không cập nhật | Tồn tại không chứng minh đã đăng ký hoặc có World đúng; lệnh mở có thể bị từ chối vì chưa sẵn sàng | Đọc Registered, World, Playing; chặn Activate nếu chưa sẵn sàng |
| Active=false nhưng timer cũ vẫn ghi dữ liệu | Class chưa có cleanup riêng hoặc callback bỏ qua cổng | Đóng cổng trước, clear đúng handle, thử gọi mẫu thủ công sau dừng |
| Tick đã tắt nhưng Samples vẫn tăng | Timer riêng còn chạy; kết luận “đã dừng” đang sai | Ghi TimerCallbacks và handle; quyết định dừng timer hay giữ theo hợp đồng |
| Không thấy Tick dù Active=true | Tick chưa thể chạy, chưa được đăng ký hoặc cấu hình tick chưa đúng | Tách bCanEverTick, Tick Enabled và trạng thái registration; không gọi Activate liên tục |
| Sau re-register có timer gấp đôi | Công việc được tạo ở OnRegister hoặc caller start không có guard | Một nơi sở hữu start/stop; so Starts và handle trước/sau |
| Re-register làm Samples về 0 | Reset nghiệp vụ bị đặt trong hook đăng ký | Giữ Samples trong phiên nghiệp vụ; ghi reset thành lệnh riêng có điều kiện |
| Custom Event OnRegister không chạy | Tên event tự đặt không biến thành hook native; báo cáo thiếu bằng chứng của lượt đăng ký thật | Dùng native override hoặc giới hạn báo cáo ở event Blueprint thật |
| Tắt Actor Tick không dừng Component | Đã thao tác sai Tick function; Component có thể tiếp tục cập nhật dù caller nghĩ đã dừng | Đưa đúng Component làm Target, ghi snapshot và TickObservations |
| StopEntries tăng mỗi lần cleanup gặp lại | Dừng không idempotent; log làm nhiều stop giả | Chỉ ghi lượt thu hồi khi còn công việc thuộc sở hữu |
| Stop PIE xong vẫn gọi reference cũ | Caller giữ trạng thái của World đã kết thúc | Xóa lựa chọn phiên cũ; lấy instance mới ở lần PIE mới |
| Unregister bị dùng như Destroy | Trộn tạm rời registration với kết thúc instance | Chọn đúng thao tác; không resume một Component đã destroy |
| Mọi timer của host bị xóa khi dừng A | Cleanup vượt quyền sở hữu, B mất hoạt động | Clear handle của A; thử B đối chứng thay vì clear tất cả của owner |
| Gọi BeginPlay để ép Component hoạt động | Caller lách cổng readiness và làm lặp khởi tạo | Dừng và xác minh owner, registration, đường tạo; không gọi hook thủ công |
| Timer không tiến trong phép thử | World pause/chưa cập nhật hoặc callback không được lập; đoạn quan sát chưa đủ điều kiện chứng minh khả năng chạy timer | Ghi trạng thái thật; kiểm Timer flag, World và log lỗi trước khi đổi giả thuyết |
| So tổng OnRegister giữa hai phiên Editor | Không còn cùng instance, kết luận vòng đời bị sai | Ghi path/World/RunId và chỉ so delta trong đúng phép thử |
| Deactivate của class khác không ẩn mesh | Đã áp hợp đồng MonitorPulse lên một subclass khác | Đọc class cụ thể và kiểm visibility/collision bằng API riêng nếu tính năng yêu cầu |

## 11. Khi đưa thiết kế vào tính năng thật

MonitorPulse chỉ có một timer và không có tác vụ ngoài. Khi mở rộng, ghi rõ ai tạo, ai đóng và bằng chứng dừng của từng nguồn:

- Timer lấy mẫu: Component giữ handle và tự thu hồi; kiểm mẫu sau stop bị từ chối.
- Binding dữ liệu: bên đã bind gỡ đúng handler, không gỡ subscription của bên khác.
- Widget: chủ sở hữu UI quản lý lifetime riêng; không suy từ Active của Component.
- Tác vụ bất đồng bộ: có protocol hủy/phiên và loại kết quả không còn quyền áp dụng.
- Tài nguyên render/physics: theo class và lifecycle tương ứng, không theo cổng boolean của behavior.

Không đặt lưu dữ liệu người chơi hoặc gửi lệnh mạng bắt buộc thành công vào OnUnregister theo giả định hook chỉ chạy một lần lúc thoát. Giữ hook có phạm vi đăng ký, chịu được việc gặp lại; phiên nghiệp vụ có hợp đồng riêng.

Open chỉ đủ cho fixture đồng bộ. Khi kết quả cũ có thể đến sau khi đã mở phiên mới, cần mã phiên/generation và kiểm nó trước khi áp dụng. Bật Open=true không phân biệt được hai phiên.

## 12. Bài thực hành

### Bài 1. Đọc một snapshot

Một Component MonitorPulse có snapshot:

```text
R=1 A=1 T=0 Playing=1 Open=1 Timer=1
Starts=1 Stops=0 Samples=4 Last=40
```

Người kiểm thử kết luận “Component đã dừng hoàn toàn vì T=0”.

Hãy viết:
- Kết luận nào đúng?
- Kết luận nào chưa có căn cứ?
- Hai đại lượng cần so ở snapshot tiếp theo để xác định timer còn làm việc?
- Lệnh nào trong hợp đồng MonitorPulse dùng để dừng phần việc thuộc sở hữu?

### Bài 2. Tính dữ liệu của hai yêu cầu

Trong một nhánh kiểm soát, timer chưa được mở. Đầu vào của bộ xử lý mẫu tương đương RecordSample có Samples=2, LastValue=20.

Thực hiện:
1. Playing=true, Registered=true, Active=true, Open=true; nhận một yêu cầu mẫu.
2. Đóng Open=false; nhận một yêu cầu mẫu nữa.

Giả sử không có callback nào xen giữa. Tính Samples, LastValue và RejectedSamples tăng bao nhiêu. Giải thích vì sao Tick Enabled không quyết định hai kết quả này theo hợp đồng đã cho.

### Bài 3. Chuyển trách nhiệm

Một thiết kế tạo timer trong OnRegister, đặt Samples=0 ở OnRegister, chỉ ClearTimer trong EndPlay. Nó cho phép UnregisterComponent rồi RegisterComponent trên cùng instance để thay cấu hình.

Nêu ít nhất ba rủi ro. Vẽ lại nơi bắt đầu và nơi cleanup, nêu dữ liệu nào cần giữ khi tạm rời đăng ký. Không được dùng DestroyComponent làm cách tạm dừng.

### Bài 4. Sửa bảng thử dừng lặp

Một bảng dự kiến viết:

| Bước | Thao tác | Starts | Stops |
|---|---|---:|---:|
| 0 | Baseline | 0 | 0 |
| 1 | Activate | 1 | 0 |
| 2 | Activate lần nữa khi Open vẫn true | 2 | 0 |
| 3 | Deactivate | 2 | 1 |
| 4 | Deactivate thêm | 2 | 2 |

Sửa bảng theo mã MonitorPulse. Giải thích vì sao việc sửa không phải một quy luật chung cho mọi subclass activation.

### Bài 5. Quyền sở hữu timer

A có timer PulseHandle_A. B có PulseHandle_B. Cả hai đều thuộc cùng host Actor nhưng là hai Component riêng. Một lập trình viên dùng ClearAllTimersForObject trên host rồi cho rằng đã clear timer của A mà không ảnh hưởng B.

Hãy đánh giá kết luận này, dựa vào object nào thật sự được bind trong timer. Đề xuất cách cleanup không phụ thuộc giả định rộng về owner. Nêu phép thử đối chứng B cần làm.

### Bài 6. Chọn đường kết thúc

Có ba yêu cầu:

1. Tắt tính năng giám sát nhưng giữ instance để mở lại.
2. Thử rời registration rồi đăng ký lại cùng instance trong World hiện tại.
3. Kết thúc hẳn một Component tạo động, không cần resume.

Chọn thao tác phù hợp cho từng yêu cầu. Với yêu cầu 2, ghi một điều kiện khiến bạn phải BLOCKED thay vì tự gọi BeginPlay. Với yêu cầu 3, ghi trách nhiệm của caller đang giữ reference.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Chỉ Tick đang tắt là điều đã được snapshot xác nhận.** Registered, Playing, Active, Open và Timer đều đang mở. So TimerCallbacks và Samples ở mốc tiếp theo, đồng thời ghi rõ World vẫn được cập nhật. Deactivate là đường dừng của MonitorPulse vì nó gọi cleanup timer riêng; chỉ tắt Tick không đáp ứng hợp đồng dừng.

2. **Mẫu thứ nhất được nhận, mẫu thứ hai bị từ chối.** Samples từ 2 thành 3 và giữ ở 3; LastValue thành 30 và giữ 30. RejectedSamples tăng 1. Tick không nằm trong biểu thức nhận mẫu, nên cần kiểm cổng nghiệp vụ chứ không đoán từ lịch gọi Tick.

3. **Các rủi ro gồm reset sai dữ liệu, tạo công việc lại từ registration và bỏ lỡ cleanup khi chỉ unregister.** Chuyển mở timer sang Activate được guard; dùng một StopOwnedWork chung qua Deactivate, OnUnregister và EndPlay theo trách nhiệm class. Giữ Samples khi tạm unregister; nếu có yêu cầu reset thật thì mở API reset có điều kiện riêng. Không gọi BeginPlay thủ công.

4. **Bảng đúng là Starts/Stops: 0/0, 1/0, 1/0, 1/1, 1/1.** Nhánh bOpen khiến yêu cầu Activate lặp là no-op; StopOwnedWork chỉ ghi stop khi còn công việc. Class khác có thể chọn reset/restart khi bReset hoặc có activation semantics khác, nên phải đọc hợp đồng của class đó.

5. **Kết luận rộng về owner chưa đủ.** Timer mẫu bind callback vào Component A, không bind vào host chỉ vì host sở hữu A. ClearAllTimersForObject trên một object không phải phép chọn “mọi timer của mọi Component trong cây”. A phải clear handle A đã lưu qua World phù hợp. Thử B vẫn có timer, cổng và dữ liệu riêng tiếp tục đúng sau khi chỉ A dừng; đồng thời kiểm A không còn nhận mẫu.

6. **Lần lượt dùng Deactivate của class, cặp helper unregister/register cho thử nghiệm có kiểm soát, và DestroyComponent cho việc kết thúc instance.** Ở yêu cầu 2, nếu instance đã EndPlay hoặc không còn đúng World/owner thì dừng và xác minh thay vì ép hook. Ở yêu cầu 3, caller bỏ quyền sử dụng/reference nghiệp vụ, không đưa đối tượng đã hủy vào nhánh resume và không chờ một thời điểm GC cố định để quyết định tính hợp lệ.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một Component có trong cây Components chưa chứng minh timer của nó đã được phép chạy?
2. OnRegister nên khác BeginPlay và Activate ở trách nhiệm nào?
3. Tại sao không lấy tổng số OnRegister sau nhiều lần chỉnh Editor làm số phiên gameplay?
4. Trong MonitorPulse, tắt Tick Enabled nhưng giữ Open có thể còn tạo mẫu qua đường nào?
5. Thứ tự đóng Open trước ClearTimer bảo vệ điều gì? Nó có thay thế việc hủy tác vụ ngoài không?
6. Vì sao không gọi BeginPlay thủ công sau mỗi lần RegisterComponent?
7. EndPlay và DestroyComponent khác nhau ở quyết định lifetime nào?
8. Nếu Deactivate trên một class khác không tắt collision, có đủ căn cứ nói engine bị lỗi không?

<details>
<summary>Đáp án gợi ý cho 8 câu tự kiểm tra</summary>

1. **Cây mô tả sự hiện diện/quan hệ của instance, không mô tả đầy đủ readiness và quyền làm việc.** Cần kiểm registration, World, Playing và hợp đồng activation; timer riêng chỉ mở khi class chấp nhận.
2. **OnRegister gắn với một lượt đăng ký, BeginPlay với vào gameplay, Activate với mở chức năng theo hợp đồng của class.** Gộp ba trách nhiệm dễ tạo timer trùng hoặc reset dữ liệu khi registration gặp lại.
3. **Có thể không còn cùng instance và hook có thể gặp lại vì công việc của Editor/engine.** Cần RunId, path, World và delta của đúng instance trong phép thử cụ thể.
4. **Timer đã lập vẫn có thể gọi TimerPulse và qua cổng nhận mẫu.** TickComponent chỉ tăng bộ đếm riêng; nó không sở hữu lịch timer.
5. **Cổng đóng làm yêu cầu không còn quyền đổi dữ liệu kể cả khi một đường gọi vẫn đến.** ClearTimer thu hồi lịch do class sở hữu. Công việc ngoài hoặc kết quả bất đồng bộ cần protocol hủy/phiên riêng.
6. **Caller không sở hữu việc phát hook lifecycle của engine.** Gọi lại có thể lặp khởi tạo và che đường đăng ký sai; cần chờ hoặc xác minh đường đời hợp lệ, không ép trạng thái.
7. **EndPlay kết thúc phần gameplay của instance đã đi vào chơi; DestroyComponent là yêu cầu kết thúc Component, không phải chế độ pause.** Không đem instance đã destroy đi resume hay dùng thời gian GC làm thước đo quyền gọi.
8. **Chưa.** Ý nghĩa activation phụ thuộc class. Visibility, collision và các tài nguyên khác cần hợp đồng/API tương ứng; hành vi MonitorPulse không áp dụng mặc định lên mọi subclass.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi engine, loại World, RunId và đường tạo của instance đang thử.
- [ ] Xác nhận đúng owner và đúng một Component mẫu ở mỗi host.
- [ ] Tách Registered, Active, Tick Enabled, Playing, Open và Timer trong snapshot.
- [ ] Giữ Auto Activate tắt theo baseline, không có lệnh startup bí mật mở dịch vụ.
- [ ] Kiểm yêu cầu mẫu lúc đóng bị từ chối và dữ liệu không đổi.
- [ ] Chứng minh tắt Tick không tự xóa timer riêng.
- [ ] Đóng Open trước cleanup và clear đúng handle thuộc sở hữu.
- [ ] Thử Deactivate lặp, ghi delta Starts/Stops thay vì chỉ nhìn log cuối.
- [ ] Thử unregister/re-register cùng instance, không tạo instance mới để che sai lệch.
- [ ] Không gọi OnRegister, BeginPlay hoặc EndPlay thủ công.
- [ ] Giữ B làm đối chứng cho các lệnh chỉ áp dụng lên A.
- [ ] Thu log EndPlay rồi bỏ quyền dùng reference của phiên PIE đã kết thúc.
- [ ] Tách dữ liệu dự kiến, quan sát thật và phần NOT RUN/BLOCKED.
- [ ] Không suy Active thành visibility/collision hoặc quyền mạng của class khác.
- [ ] Ghi riêng phần chưa kiểm: tạo động, replication, streaming, bất đồng bộ và packaged build.

Đăng ký, mở tính năng và gameplay là ba trách nhiệm riêng; cleanup cần chủ sở hữu và bằng chứng dừng.

## Tài liệu tham khảo

- [Components — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): tổng quan đăng ký, hủy đăng ký và Tick của Component.
- [UActorComponent — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent?application_version=5.5): giao diện activation, delegate và các trạng thái liên quan; kiểm lại phiên bản đang dùng.
- [OnRegister — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/OnRegister?application_version=5.5): hook native của lượt đăng ký.
- [InitializeComponent — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/InitializeComponent?application_version=5.5): điều kiện initialization.
- [BeginPlay — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/BeginPlay?application_version=5.5): quan hệ với đường gameplay của owner.
- [EndPlay — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/EndPlay?application_version=5.5): kết thúc gameplay của Component.
- [Gameplay Timers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): tạo, truy vấn và thu hồi timer theo handle.
- [Actor Ticking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): Tick function của Actor và Component; chọn phiên bản phù hợp trong tài liệu.
- [SetComponentTickEnabled](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UActorComponent/SetComponentTickEnabled): API hiện hành về bật/tắt Tick, có điều kiện registration.
- [DestroyComponent — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/DestroyComponent?application_version=5.5): không nhầm kết thúc instance với tạm rời registration.
