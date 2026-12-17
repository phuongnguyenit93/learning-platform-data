# Xử lý overlap, hit và điều kiện phát sinh sự kiện

> **Trọng tâm bài học:** Một vùng nhận được BeginOverlap chưa có nghĩa người xem được phép đọc bảng, và một vật thể đã chạm sàn chưa có nghĩa ứng dụng đã nhận Hit. **Nguyên tắc cốt lõi:** Tách điều kiện hình học, điều kiện phát thông báo và điều kiện nhận thao tác; mỗi tầng cần bằng chứng riêng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thông báo bắt đầu/kết thúc overlap với thông báo va chạm chặn.
2. Kiểm tra cặp component, collision enabled, response và cờ phát sự kiện trước khi sửa graph.
3. Lọc sự kiện theo đúng Actor và component đã đăng ký, không dùng tên hiển thị hoặc một cast quá rộng.
4. Làm cho nhiều callback không trở thành nhiều lần ghi nhận nghiệp vụ.
5. Thiết kế Close và EndPlay không phụ thuộc vào việc sẽ nhận được một EndOverlap cuối cùng.
6. Ghi rõ điều đã quan sát, điều chỉ được dự đoán và điều chưa chạy trong Unreal.

## 1. Phạm vi và sản phẩm của bài

Bài thuộc chương **Va chạm và truy vấn** của module Unreal Engine với Blueprint và C++. Sản phẩm MuseumEventLab là bảo tàng ảo: một sphere đại diện khách đi qua vùng đọc bảng; một sphere mô hình riêng được thả lên sàn để quan sát Hit. Không có chiến đấu, giá trị thật hoặc hệ thống mạng.

Mốc thiết kế **UE 5.6**, project C++ sandbox, logic Blueprint và helper native ở mục 4.5. API 5.5 được dẫn đúng phiên bản để tra hợp đồng. Cần đối chiếu node/header trên bản thực hiện nếu có khác biệt.

**Tình trạng:** chỉ có recipe, source helper, cấu hình và expected controls. Chưa dựng asset, UHT/build, compile graph, chạy PIE/Chaos hay packaged. Tất cả ca hiện là **NOT RUN**, không có log thực nghiệm.

Sản phẩm gồm Visitor, Zone, Display, Floor, Controller, GameMode, Camera và map. Visitor là Actor nhận lệnh di chuyển cố định, không phải Character; bài không kiểm chứng CharacterMovement hoặc network prediction.

| Tầng | Bằng chứng cần ghi |
|---|---|
| Hình học/collision | transform, shape, enabled mode, responses |
| Thông báo | callback counter và exact component identity |
| Nghiệp vụ | gate, cache, Bool/Error và accepted counter |

Callback không đồng nghĩa accepted entry/read/contact. Cùng một quan hệ có thể có nhiều thông báo nhưng chỉ một chuyển trạng thái nghiệp vụ.

## 2. Hợp đồng engine

Cả hai component cần Generate Overlap Events để nhận overlap notification. Begin/End biểu thị bắt đầu/kết thúc quan hệ overlap. Fixture chỉ có một Box và một Sphere tham gia, nên dùng Boolean cache; nhiều collider/body cần quản lý tập cặp khác. [Epic BeginOverlap 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentBeginOverlap?application_version=5.5), [Epic EndOverlap 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentEndOverlap?application_version=5.5).

Hit có thể từ Character movement, swept movement hoặc simulation. Với body mô phỏng, listener cần Simulation Generates Hit Events. NormalImpulse bằng zero ở swept blocking collision nên không được dùng zero để phủ nhận Hit. Bài chỉ thử nguồn simulation trên Display. [Epic OnComponentHit 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentHit?application_version=5.5).

Mode, response và event flag là ba lớp khác nhau. QueryOnly phục vụ query; PhysicsOnly phục vụ simulation; QueryAndPhysics cả hai. Bật notification không sửa NoCollision/Ignore thành va chạm hợp lệ. [Epic Collision Response Reference 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6).

Rigid-body callbacks có thể lặp khi resting; không dùng mỗi Hit làm một thao tác nghiệp vụ. Chạy Play với driver, không lấy camera Simulate chưa possess làm khách. [Epic Collision Overview 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6).

**QueryInside là nhãn log của fixture:** kết quả IsOverlappingComponent lúc đọc, tức quan hệ overlap engine đang theo dõi. Nó **không tự chạy phép kiểm tra hình học độc lập mới**. EventInside là cache nghiệp vụ riêng. So hai giá trị giúp phát hiện bất nhất, không chứng minh mọi transform tùy ý đã cập nhật vào physics scene. Baseline dùng SetActorLocation có sweep rồi quan sát sau engine xử lý. Scene query độc lập là bài toán khác.

EndPlay là mốc Actor bị gỡ khỏi level, không phải chứng nhận đã GC; quyền phải thu bằng gate, không chờ EndOverlap cuối cùng. [Epic EndPlay 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5).

## 3. Sản phẩm mẫu: hợp đồng MuseumEventLab

### 3.1. Hình học và đầu ra của fixture

Đơn vị cm; scale 1 trừ ô ghi khác. Không có vật cản khác trong baseline.

| Chủ thể | Vị trí/hình học |
|---|---|
| Visitor OutsideA | (-250,0,90), sphere radius 25 |
| Inside | (0,0,90) |
| OutsideB | (250,0,90) |
| ZoneBox | tâm (0,0,90), extent (100,100,90) |
| DisplaySphere | (700,0,250), BasicSphere đường kính 100, scale 0,5 |
| Floor | tâm (350,0,-10), BasicCube 100, scale (16,8,0,2), mặt trên Z=0 |
| Camera | (250,-1500,1000), rotation (-30,90,0), FOV 70 |

Visitor không chạm sàn trên đường đi. Display ở xa Box. Kiểm tra simple collision thật của mesh; hình render không chứng minh physics body.

Quyền đọc chỉ có khi Zone Open, đúng RegisteredVisitor/Sphere còn sống/cùng World/cấu hình đúng, EventInside=true và IsOverlappingComponent=true. Thành công tăng ReadCount, trả **“Bản đồ triển lãm: ba chất liệu”**; không đổi EntryCount hay transform.

Display Initialize với đúng Floor khi chưa simulation. Release một lần mỗi phiên, đặt bReleased trước SetSimulatePhysics. Chỉ Hit blocking đúng FloorActor/FloorMesh khi gate mở mới latch FirstFloorContacts=1; callback sau không tăng nữa. Đây là contact đầu lượt, không phải thuật toán đếm mọi lần nảy.

CloseZone thu quyền/xóa cache ngay, không giả End hoặc tăng ExitCount. StopDisplay khóa nhận contact rồi tắt simulation của chính mesh, giữ counters. Cả hai lặp an toàn, không reopen/reset. Muốn ca sạch phải mở phiên Play mới.

```mermaid
flowchart TD
    A["Callback component"] --> B{"Lifecycle còn dùng"}
    B -->|Không| Z["Không ghi nghiệp vụ"]
    B -->|Có| C["Ghi raw counter có giới hạn"]
    C --> D{"Zone hay Display"}
    D -->|Zone| E{"Đúng visitor và sphere"}
    E -->|Không| Z
    E -->|Có| F{"Open và gate đạt"}
    F -->|Không| Z
    F -->|Có| G["Chuyển cache vào hoặc ra"]
    D -->|Display| H{"Released và đúng floor"}
    H -->|Không| Z
    H -->|Có| I{"Blocking và chưa latch"}
    I -->|Không| Z
    I -->|Có| J["Contact đầu một lần"]
    G --> K["Snapshot"]
    J --> K
    L["Yêu cầu đọc bảng"] --> M{"Lifecycle, cache và overlap đạt"}
    M -->|Có| N["ReadCount và caption"]
    M -->|Không| O["False và caption rỗng"]
    N --> K
    O --> K
```

Driver gửi từng lệnh, đợi bằng chứng của precondition rồi đi bước tiếp; sơ đồ không bảo đảm thứ tự event/UI trong cùng frame.

### 3.2. Phân tích lựa chọn thiết kế

Đây là thiết kế riêng của MuseumEventLab, không phải bảo đảm mặc định của engine. Các mục 4–8 là bộ artifact phải dựng cùng nhau; mục 9 là hợp đồng đầu ra để đối chiếu, không là log đã chạy.

| Lựa chọn | Vì sao chọn | Đổi lại / giới hạn phải giữ |
|---|---|---|
| VisitorSphere là root duy nhất, visual NoCollision | Lệnh sweep và bộ lọc event cùng nói về một collider; mesh trang trí không tạo entry thứ hai | Không thêm collider/body rồi tiếp tục dùng Boolean như thể vẫn chỉ có một cặp |
| Giữ EventInside, trạng thái Zone và quan hệ overlap hiện hành thành ba điều kiện riêng | Begin được chấp nhận lưu lịch sử vào; Close thu quyền ngay; TryReadLabel từ chối khi quan hệ đang theo dõi không còn phù hợp | Đây là gate tương tác local, không phải hệ thống phân quyền mạng; query này không là phép kiểm tra hình học mới |
| Đăng ký exact Actor/component, kiểm validity và cùng World | Một sphere mô hình không được nhận vai khách; ref từ lượt Play khác không được dùng để hoàn thiện ca hiện tại | Chỉ nhận một visitor và một floor cố định; không thay endpoint âm thầm giữa phiên |
| Tách raw counter khỏi accepted counter, latch contact đầu | Chẩn đoán vẫn thấy callback lặp nhưng kết quả sản phẩm không phụ thuộc số notification khi resting | FirstFloorContacts không là tổng số lần nảy; LastNormalImpulseLength không là mẫu contact đầu |
| Close/Stop đặt gate trước rồi giữ lịch sử | Callback tới sau không khôi phục quyền hoặc xóa bằng chứng đã nhận; lệnh lặp có kết quả rõ ràng | Muốn reset phải mở ca mới; false sau một side effect không có nghĩa toàn bộ cảnh chưa thay đổi |

### 3.3. Tuyến dựng đầu-cuối và nhánh ngoại lệ

**Đầu vào:** đúng tọa độ mục 3.1, collision table mục 4, project C++ UE 5.6, một người chơi Standalone và các reference đặt sẵn trong map. Không có scheduler tự động, caller thứ hai hoặc collider ngoài danh mục.

**Tuyến hoàn chỉnh:** build helper mục 4.5 trước; dựng Visitor, Zone, Display theo các graph mục 5–7; nối Floor, Controller, GameMode và map ở mục 8. Sau khi toolchain và asset đã qua kiểm tra, người thử mới chạy phiên O: V → E → 2 → E → E → 3 → E → 2 → C → E → C → 3, chờ snapshot của từng mốc đạt precondition thay vì gửi dồn phím. Đầu ra dự kiến cuối tuyến là Entry/Exit/Read/Close=2/1/2/1, Zone Closed, EventInside=false và caption hiện hành rỗng; bảng O0–O7 giải thích từng chuyển trạng thái. Một phiên mới riêng cho ca H dùng V → P, quan sát contact đúng sàn rồi K; không nối số đếm hai phiên thành một kết quả.

**Bộ đầu ra phải bàn giao:** helper header/source, sáu Blueprint và map trong danh mục, bảng defaults/response đã đối chiếu, wiring năm reference, snapshot đúng schema DumpLab, cùng phiếu expected/observed cho từng phiên. Chỉ có văn bản graph chưa tương đương asset đã compile, và asset compile chưa tương đương event đã quan sát.

| Ngoại lệ / biên độc lập | Xử lý trong recipe | Điều không được kết luận |
|---|---|---|
| Endpoint chưa BeginPlay hoặc preflight không đạt | Giữ Bool/Error; chỉ bấm V lại khi readiness/config đã được kiểm tra, không reset counter để lấp lỗi | Chưa cấu hình không có nghĩa đã thử engine event ở cấu hình ấy |
| Zone đã Initialize nhưng Display Initialize thất bại | CloseZone, ghi SETUP_PARTIALLY_APPLIED, khóa driver và bắt đầu phiên sạch | Không gọi là rollback nguyên tử vì Zone đã nhận rồi bị đóng |
| Visitor không còn hợp lệ sau O2 | Driver có thể chặn sớm; nếu gọi trực tiếp Zone còn sống thì TryReadLabel xử lý nhánh ref mất hiệu lực | Không hứa cache đã repair khi driver chưa hề gọi Zone, không bịa một EndOverlap |
| CounterSaturated=true hoặc ca H chưa thấy contact hợp lệ | Dừng nhận kết luận exact count; mở phiên mới sau khi lưu dữ kiện, hoặc giữ H là chưa đạt/chưa có bằng chứng | Không dùng counter đã chặn trần hay thời gian chờ làm chứng nhận thành công |

## 4. Tạo project, asset và bảng collision

### 4.1. Danh mục asset

Tạo trong project thử:

```text
/Game/MuseumEventLab/
  BP_EventVisitor
  BP_EventZone
  BP_EventDisplay
  BP_EventFloor
  BP_EventController
  BP_EventMode
  L_MuseumEventLab
```

Thêm một CameraActor của engine trong map. Không cần plugin ngoài. Dùng game module của project C++; mục 4.5 cung cấp helper native, còn các khối text là đặc tả graph phải dựng thành Blueprint. Cả source helper lẫn graph đều chưa được compile hay chạy ở đây.

Tạo custom **Object Channel** tên MuseumVisitor, default response Ignore trong Project Settings → Collision. Đây là object type cho Sphere khách, không phải một trace channel hay tên class. Đừng dùng index channel từ project khác.

### 4.2. Bảng component

| Component | Enabled | Object Type | Overlap Events | Simulate Physics | Sim Hit Events |
| --- | --- | --- | --- | --- | --- |
| VisitorSphere root | Query Only | MuseumVisitor | true | false | false |
| VisitorVisual | No Collision | Không dùng để lọc | false | false | false |
| ZoneBox | Query Only | WorldDynamic | true | false | false |
| ZoneVisual | No Collision | Không dùng để lọc | false | false | false |
| DisplayMesh root | Query and Physics | PhysicsBody | false | false ban đầu | true |
| FloorMesh root | Query and Physics | WorldStatic | false | false | false |

Chỉ DisplayMesh có handler Hit trong baseline. Không gắn thêm handler Hit trên FloorMesh để tăng cùng một counter ở Controller. Cờ của sàn không cần giống cờ của quả cầu chỉ để listener quả cầu nhận thông báo.

### 4.3. Response tường minh

Với mỗi component, đặt mọi channel không liệt kê là Ignore trong sandbox. Bảng sau là response đối với object type của đối phương:

| Component | MuseumVisitor | WorldDynamic | WorldStatic | PhysicsBody |
| --- | --- | --- | --- | --- |
| VisitorSphere | Ignore | Overlap | Block | Ignore |
| ZoneBox | Overlap | Ignore | Ignore | Ignore |
| DisplayMesh | Ignore | Ignore | Block | Ignore |
| FloorMesh | Block | Ignore | Ignore | Block |

Floor–Visitor có Block hai phía nhưng đường đi baseline không chạm sàn. Zone–Visitor có Overlap hai phía. Display–Floor có Block hai phía. Display không được coi là visitor chỉ vì cùng có hình cầu.

### 4.4. Những gì CheckConfig có thể và không thể chứng minh

Các hàm kiểm tra của recipe đọc Get Collision Enabled, Get Collision Object Type, Get Collision Response To Channel, Get Generate Overlap Events và Is Simulating Physics ở component thích hợp. Registered/cùng World/Standalone dùng helper native mục 4.5, không giả định tồn tại node Blueprint mang đúng tên C++. Chúng không dựng lại physics scene bằng toán riêng và không chứng minh material/render đúng.

Simulation Generates Hit Events được đặt rõ trên DisplayMesh trong Details và bằng Set Notify Rigid Body Collision(true) ở InitializeDisplay. Kiểm tra node đúng target là DisplayMesh. Không tự bịa một getter Blueprint không có trong engine đang dùng chỉ để graph có đủ ô xanh.


### 4.5. Helper native cho registered, World và NetMode

Không phải mọi public method C++ là node Blueprint. Tạo BlueprintFunctionLibrary tên MuseumEventChecks trong **game module của sandbox**. Dùng project C++ được cài toolchain theo engine; nếu project Blueprint-only thì phải thêm lớp C++ và chuẩn bị toolchain trước. Đây là dependency bắt buộc.

Đặt hai file cùng thư mục source game module, giữ generated include cuối nhóm include trong header. Không dán code này vào Event Graph. Các thư viện Core, CoreUObject, Engine phải có trong dependencies của module theo template game. Lớp dưới dùng trong chính module đó, không cần module API macro; nếu wizard sinh macro của game thì có thể giữ đúng macro ấy.

MuseumEventChecks.h:

```cpp
#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MuseumEventChecks.generated.h"

class UActorComponent;

UCLASS()
class UMuseumEventChecks : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintPure, Category="Museum|Checks")
    static bool IsLiveRegisteredComponent(const UActorComponent* Component);

    UFUNCTION(BlueprintPure, Category="Museum|Checks")
    static bool SameLiveGameWorld(const UObject* A, const UObject* B);

    UFUNCTION(BlueprintPure, Category="Museum|Checks")
    static bool IsStandaloneGameWorld(const UObject* Context);
};
```

MuseumEventChecks.cpp:

```cpp
#include "MuseumEventChecks.h"
#include "Components/ActorComponent.h"
#include "Engine/World.h"

bool UMuseumEventChecks::IsLiveRegisteredComponent(
    const UActorComponent* Component)
{
    return IsValid(Component) && Component->IsRegistered();
}

bool UMuseumEventChecks::SameLiveGameWorld(
    const UObject* A, const UObject* B)
{
    if (!IsValid(A) || !IsValid(B))
    {
        return false;
    }
    const UWorld* WA = A->GetWorld();
    const UWorld* WB = B->GetWorld();
    return IsValid(WA) && WA == WB && WA->IsGameWorld();
}

bool UMuseumEventChecks::IsStandaloneGameWorld(const UObject* Context)
{
    if (!IsValid(Context))
    {
        return false;
    }
    const UWorld* W = Context->GetWorld();
    return IsValid(W) && W->IsGameWorld()
        && W->GetNetMode() == NM_Standalone;
}
```

Mọi ký hiệu “Component.IsRegistered” phía dưới ánh xạ thành IsLiveRegisteredComponent(Component). Mọi điều kiện “cùng World” dùng SameLiveGameWorld(Self,OtherActor), không dùng global World hay tên level. NetMode Standalone là một kiểm tra runtime riêng; không hứa nó chứng minh chỉ có một Controller. Map và số player vẫn phải theo cấu hình mục 8.

Dùng node Is Valid dạng nhánh thực thi trước mọi getter trên ref có thể mất hiệu lực. Không dựa vào And thuần Blueprint để short-circuit một getter không an toàn. C++ helper ở trên có short-circuit bằng toán tử && của C++; graph Blueprint không được suy tính chất ấy từ tên operator.

Đối chiếu [Epic UActorComponent 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent?application_version=5.5) và [Epic UWorld 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UWorld?application_version=5.5) cho API native. Code này chưa được UHT/build; chỉ sau build thành công mới dựng các graph phụ thuộc nó.

## 5. BP_EventVisitor: một collider, mesh không có quyền tạo event

### 5.1. Cây component và defaults

Parent class là Actor.

```text
VisitorSphere (Sphere Collision, Root)
  VisitorVisual (Static Mesh)
```

VisitorSphere radius 25, scale 1, mobility Movable; đặt profile theo mục 4. VisitorVisual có thể dùng BasicShapes/Sphere với scale 0,5 để nhìn gần khớp collider, nhưng NoCollision và GenerateOverlapEvents=false. Không thêm Sphere thứ hai để “cho dễ thấy”.

Biến:

| Biến | Kiểu | Mặc định |
| --- | --- | --- |
| bLifecycleReady | Boolean | false |
| bEnded | Boolean | false |
| LastMoveResult | String | NOT_REQUESTED |
| AcceptedMoves | Integer | 0 |
| LastRequestedPoint | Vector | zero |
| LastReachedPoint | Vector | zero |

Event BeginPlay chỉ đặt bLifecycleReady=true, bEnded=false, LastReachedPoint=GetActorLocation. Không tự di chuyển vào vùng. Actor đặt trong map ở OutsideA.

### 5.2. Hàm CanUseVisitor

Đầu ra Bool và Error:

```text
Error = None
nếu bEnded hoặc !bLifecycleReady: false / VISITOR_NOT_READY
nếu !IsValid(VisitorSphere): false / VISITOR_SPHERE_MISSING
nếu VisitorSphere != GetRootComponent: false / VISITOR_ROOT_CHANGED
nếu !VisitorSphere.IsRegistered: false / VISITOR_NOT_REGISTERED
nếu VisitorSphere.IsSimulatingPhysics: false / VISITOR_SIMULATING
nếu GetActorScale3D không gần (1,1,1) trong 0,001: false / VISITOR_SCALE
nếu CollisionEnabled != QueryOnly: false / VISITOR_QUERY_MODE
nếu ObjectType != MuseumVisitor: false / VISITOR_OBJECT_TYPE
nếu !GenerateOverlapEvents: false / VISITOR_EVENT_FLAG
nếu response WorldDynamic != Overlap: false / VISITOR_ZONE_RESPONSE
nếu response WorldStatic != Block: false / VISITOR_FLOOR_RESPONSE
nếu VisitorVisual.CollisionEnabled != NoCollision: false / VISUAL_HAS_COLLISION
ngược lại true
```

### 5.3. Hàm MoveVisitor

Input PointId là enum EVisitorPoint {OutsideA, Inside, OutsideB}; đầu ra Bool/Error.

1. Đặt Error=None; gọi CanUseVisitor.
2. Switch enum ra đúng ba vector mục 3.1. Giá trị không được hỗ trợ trả UNKNOWN_POINT trước side effect.
3. Nếu AcceptedMoves đã bằng 1.000.000, từ chối MOVE_COUNTER_LIMIT.
4. Ghi LastRequestedPoint là vector đã chọn.
5. Gọi SetActorLocation với Sweep=true, Teleport=false; giữ SweepHitResult để chẩn đoán.
6. Đọc GetActorLocation thành LastReachedPoint.
7. Nếu khoảng cách tới đích lớn hơn 1 cm, ghi LastMoveResult=MOVE_NOT_REACHED, trả false. Không tự teleport nốt đoạn.
8. Nếu đạt, tăng AcceptedMoves một, ghi REACHED và trả true.

SetActorLocation trả kết quả của thao tác vị trí, không là kết quả “Zone đã chấp nhận entry”. Khi có vật chặn, root có thể đã đi một phần trước khi trả false. Vì vậy false của MoveVisitor không hứa Actor giữ nguyên transform đầu; chỉ lỗi validation trước bước 5 mới có lời hứa chưa gửi movement.

### 5.4. EndPlay

Đặt bLifecycleReady=false và bEnded=true trước khi kết thúc graph. Không gọi Zone.Close từ Visitor.EndPlay, vì Visitor không sở hữu vòng đời vùng hoặc mọi observer khác. Zone phải tự từ chối requester không còn dùng được.

Không chạy driver qua reference Visitor cũ sau khi Actor bị Destroy. Ca teardown ghi snapshot ở chủ còn sống hoặc giữ dữ kiện giá trị trước khi kết thúc; không dùng một lần dereference không hợp lệ để “xác nhận đã chết”.

## 6. BP_EventZone: callback không tự cấp quyền đọc

### 6.1. Cây component và state

Parent class Actor:

```text
ZoneRoot (Scene Component, Root)
  ZoneBox (Box Collision)
  ZoneVisual (Static Mesh, NoCollision)
```

ZoneBox đặt relative location zero, box extent (100,100,90), scale 1. Đặt Actor ở (0,0,90). ZoneRoot không tạo collision. ZoneVisual chỉ là khung mờ; không dùng Visibility của nó để suy trạng thái query.

Tạo enum EZonePhase {Unconfigured, Open, Closed, Ended}. Tạo struct FZoneView gồm các field sau; dùng String/Name cho nhãn chẩn đoán, không trả component reference trong view:

| Field | Kiểu | Giá trị đầu |
| --- | --- | --- |
| Phase | EZonePhase | Unconfigured |
| EventInside | Boolean | false |
| QueryInside | Boolean | false |
| QueryAvailable | Boolean | false |
| EntryCount, ExitCount, ReadCount, CloseCount | Integer | 0 |
| BeginCallbacks, EndCallbacks, IgnoredCallbacks | Integer | 0 |
| CounterSaturated | Boolean | false |
| LastDiagnostic | String | NOT_INITIALIZED |
| RegisteredVisitorLabel | String | rỗng |

Biến nội bộ của Actor: bLifecycleReady=false, bEnded=false, Phase=Unconfigured, RegisteredVisitor là BP_EventVisitor Object Reference, RegisteredSphere là SphereCollision Object Reference. Các counters như struct. EventInside là cache do chính handler quản lý.

**Zone.Event BeginPlay** đặt bEnded=false, bLifecycleReady=true sau khi kiểm tra ZoneBox và ZoneVisual hợp lệ. Không Initialize, không đặt Phase=Open và không dịch chuyển khách tại BeginPlay. Nếu component thiếu thì giữ bLifecycleReady=false và ghi ZONE_COMPONENT_MISSING. Đây là gate mà Controller có thể gặp trước khi người thử bấm V.

### 6.2. Hai helper có mục đích khác nhau

**CanUseZoneBase** kiểm tra:

- bLifecycleReady=true, bEnded=false.
- World hợp lệ; nếu graph có nhu cầu so requester, các Actor phải cùng World.
- ZoneBox còn hợp lệ và registered.
- ZoneBox.CollisionEnabled=QueryOnly; ObjectType=WorldDynamic.
- GenerateOverlapEvents=true.
- Response MuseumVisitor=Overlap.
- Scale Actor=(1,1,1), ZoneBox relative scale=(1,1,1).
- ZoneVisual NoCollision.
- IsStandaloneGameWorld(Self) từ mục 4.5 phải true; không dùng HasAuthority thay cho bằng chứng NetMode.

Lỗi trả Bool=false và một diagnostic cụ thể, không sửa cấu hình để giúp ca qua.

**MatchesRegisteredPair** nhận OtherActor, OtherComp, trả true khi:

```text
IsValid(RegisteredVisitor)
và IsValid(RegisteredSphere)
và OtherActor == RegisteredVisitor
và OtherComp == RegisteredSphere
và RegisteredSphere.GetOwner == RegisteredVisitor
và RegisteredSphere == RegisteredVisitor.VisitorSphere
```

### 6.3. Hàm PreflightZone

Input CandidateVisitor; Bool/Error. Hàm thuần kiểm tra, chưa nhận ownership:

1. CanUseZoneBase phải đạt.
2. Phase phải Unconfigured hoặc, ở lần kiểm tra cấu hình đã nhận, theo đúng nhánh riêng của Controller. Preflight để Initialize yêu cầu Unconfigured.
3. CandidateVisitor hợp lệ, CanUseVisitor đạt, cùng World.
4. Lấy CandidateSphere từ đúng field VisitorSphere, không tìm “component đầu tiên”.
5. CandidateSphere thuộc CandidateVisitor và là root.
6. Kiểm tra ZoneBox.IsOverlappingComponent(CandidateSphere). Nếu true, trả STARTS_INSIDE.
7. Khoảng cách CandidateVisitor tới OutsideA không quá 1 cm, nếu không trả VISITOR_START_POINT.
8. Các response/flags cần cho cặp phải khớp bảng.

### 6.4. Hàm InitializeZone

Input CandidateVisitor; Bool/Error:

```text
Error=None
PreflightZone(CandidateVisitor) thất bại -> trả false, chưa đổi registration
RegisteredVisitor = CandidateVisitor
RegisteredSphere = CandidateVisitor.VisitorSphere
RegisteredVisitorLabel = CandidateVisitor.GetPathName
EventInside = false
Phase = Open
LastDiagnostic = ZONE_OPEN
trả true
```

Không reset BeginCallbacks hoặc EndCallbacks trong Initialize. Chúng mô tả các handler đã chạy từ khi endpoint bắt đầu nhận log, kể cả trước cấu hình. Driver phải lưu snapshot O0 rồi xem delta, không coi counter raw bắt đầu từ zero là precondition engine.

Entry/Exit/Read/Close vẫn zero vì chưa có một phiên vùng được nhận trước đó. Không hỗ trợ reinitialize cùng Actor. Bấm V sau cấu hình thành công đi nhánh NO_CHANGE của Controller, không gọi lại InitializeZone.

### 6.5. Counter có giới hạn

Tạo helper BumpCounter nhận một counter nội bộ theo reference trong function Blueprint, hoặc trả giá trị mới rồi gán lại đúng field:

- Nếu giá trị nhỏ hơn 1.000.000, tăng một.
- Nếu đã bằng giới hạn, giữ nguyên và đặt CounterSaturated=true.
- Không wrap về số âm.
- Khi saturated, cổng nghiệm thu count không còn đủ độ phân giải. Dừng ca và mở phiên mới; không nhận exact event total từ con số đã bị chặn.

### 6.6. Event OnComponentBeginOverlap của ZoneBox

Tạo event bằng cách chọn **ZoneBox → Add Event → On Component Begin Overlap**. Không dùng ActorBeginOverlap thay thế. Các pin cần ghi nhận khi đang debug: OverlappedComponent, OtherActor, OtherComp, OtherBodyIndex, bFromSweep, SweepResult.

Graph theo thứ tự:

```text
nếu bEnded hoặc !bLifecycleReady: Return
Bump BeginCallbacks
nếu OverlappedComponent != ZoneBox:
    Bump IgnoredCallbacks
    LastDiagnostic=WRONG_ZONE_COMPONENT
    Return
nếu Phase != Open:
    Bump IgnoredCallbacks
    LastDiagnostic=ZONE_NOT_OPEN
    Return
nếu !MatchesRegisteredPair(OtherActor,OtherComp):
    Bump IgnoredCallbacks
    LastDiagnostic=OTHER_PAIR
    Return
nếu !CanUseZoneBase hoặc !RegisteredVisitor.CanUseVisitor:
    Bump IgnoredCallbacks
    LastDiagnostic=CONFIG_UNAVAILABLE
    Return
nếu !ZoneBox.IsOverlappingComponent(RegisteredSphere):
    Bump IgnoredCallbacks
    LastDiagnostic=BEGIN_QUERY_DISAGREES
    Return
nếu EventInside:
    LastDiagnostic=BEGIN_ALREADY_INSIDE
    Return
EventInside=true
Bump EntryCount
LastDiagnostic=ENTRY_ACCEPTED
```

Việc đọc lại overlap ở đây là kiểm tra điều kiện của **handler hiện hành**, không là phép raycast tùy ý. Nếu event/query lệch trong cấu hình đã mở rộng, giữ diagnostic để xem lại thời điểm và component; không ép EventInside=true chỉ vì ảnh mesh nằm trong vùng.

### 6.7. Event OnComponentEndOverlap của ZoneBox

Chọn event trên **cùng ZoneBox**. Hợp đồng:

```text
nếu bEnded hoặc !bLifecycleReady: Return
Bump EndCallbacks
nếu OverlappedComponent != ZoneBox hoặc Phase != Open:
    Bump IgnoredCallbacks
    LastDiagnostic=END_NOT_APPLICABLE
    Return
nếu !MatchesRegisteredPair(OtherActor,OtherComp):
    Bump IgnoredCallbacks
    LastDiagnostic=END_OTHER_PAIR
    Return
nếu !EventInside:
    LastDiagnostic=END_ALREADY_OUTSIDE
    Return
EventInside=false
Bump ExitCount
LastDiagnostic=EXIT_ACCEPTED
```

Không yêu cầu query phải false ngay tại handler End để xóa quyền cache; đó là đường thu quyền bảo thủ. Trong mô hình đơn Sphere, một End hợp lệ làm cache ngoài. Nếu về sau có nhiều pair/body, End của một pair không được làm mất quyền của pair khác; đó là lý do giới hạn cấu trúc collider được ghi thành precondition.

Close đã xóa cache và đổi Phase thì End tới sau chỉ có thể là raw/ignored, không bù ExitCount. Một bảng có Entry=1, Exit=0, Close=1 có thể hoàn toàn đúng: phiên đã đóng khi khách còn trong vùng.

### 6.8. Hàm TryReadLabel

Inputs: Requester là BP_EventVisitor Object Reference. Outputs Bool, Caption (Text), Error (String).

**Đầu mỗi lời gọi**, đặt Caption rỗng và Error=None. Các giá trị đầu ra lỗi không được giữ caption của lần đọc thành công trước đó.

1. Nếu bEnded hoặc !bLifecycleReady: false / ZONE_ENDED.
2. Nếu Phase khác Open: false / ZONE_NOT_OPEN.
3. CanUseZoneBase thất bại: false với diagnostic tương ứng.
4. Nếu RegisteredVisitor/RegisteredSphere không còn hợp lệ: EventInside=false; false / VISITOR_UNAVAILABLE. Chỉ sau nhánh IsValid mới đọc field hoặc gọi method.
5. Nếu RegisteredVisitor.CanUseVisitor không đạt hoặc Sphere không còn đúng identity/owner: EventInside=false; false / VISITOR_UNAVAILABLE. Nếu Requester không hợp lệ hoặc không chính RegisteredVisitor, false / WRONG_REQUESTER; lỗi requester khác không tự sửa cache của khách đã đăng ký.
6. Nếu EventInside=false: false / NO_ACCEPTED_ENTRY.
7. Nếu ZoneBox.IsOverlappingComponent(RegisteredSphere)=false: EventInside=false; false / NOT_OVERLAPPING_NOW.
8. Nếu ReadCount chạm giới hạn: false / READ_COUNTER_LIMIT.
9. Tăng ReadCount một, Caption là văn bản cố định, Error=None; trả true.

Nhánh 7 có thể sửa cache dù trả false. Nó không tăng ExitCount vì đó không phải End event đã được chấp nhận. Vì vậy câu “false thì mọi trạng thái giữ nguyên” là sai; báo cáo cần ghi trường nào và tại tầng nào.

### 6.9. ReadZoneView

Đầu ra FZoneView:

- Copy Phase, EventInside và counters.
- QueryAvailable=false, QueryInside=false mặc định.
- Chỉ khi endpoint chưa Ended và registered refs vẫn dùng được, gọi IsOverlappingComponent để điền QueryInside và đặt QueryAvailable=true.
- Copy LastDiagnostic và nhãn đã lưu; không đọc tên Actor đã hết validity để hoàn thiện log.
- Không tăng ReadCount hoặc tự repair EventInside.

ReadZoneView là helper chẩn đoán **có đọc query**, không phải getter có cam kết không phụ thuộc World. Khi QueryAvailable=false, QueryInside=false chỉ là giá trị mặc định, không là chứng cứ khách đang ở ngoài.

### 6.10. CloseZone và EndPlay

**CloseZone**:

```text
nếu bEnded hoặc !bLifecycleReady: false / ZONE_ENDED
nếu Phase==Unconfigured: false / ZONE_NOT_INITIALIZED
nếu Phase==Closed: true / NO_CHANGE
nếu Phase==Open:
    Phase=Closed
    EventInside=false
    Bump CloseCount
    LastDiagnostic=ZONE_CLOSED
    true
```

Gate bị thu trước mọi việc quan sát tiếp. Không đổi collision mode, không teleport khách và không đợi End event. ReadCount, EntryCount, ExitCount giữ lại làm lịch sử của phiên.

**Event EndPlay**:

1. Đặt bEnded=true, bLifecycleReady=false, Phase=Ended và EventInside=false.
2. Xóa RegisteredSphere, RegisteredVisitor.
3. Giữ counters để debugger của ca còn sống có thể đã copy trước đó; không gọi lại qua endpoint cũ.
4. Không gọi Controller để giành lại input, không mở Widget, không gửi một Read mới.

Event component của recipe là các event cố định do Blueprint của chính Actor khai báo. Không có Bind Event mỗi lần khách vào và không có subscription trên publisher bên ngoài. Nếu sau này thêm delegate ngoài, phải lưu/gỡ đúng đăng ký theo hợp đồng mới; việc có EndPlay không tự chứng minh đã dọn mọi nguồn phát.

## 7. BP_EventDisplay: một lần nhận contact không phải một callback

### 7.1. Cấu trúc và dữ liệu

Parent Actor, DisplayMesh là StaticMeshComponent root, mobility Movable. Mesh BasicShapes/Sphere, Actor scale 0,5, location (700,0,250). Không có component visual thứ hai chặn sàn.

Biến nội bộ:

| Biến | Kiểu | Mặc định |
| --- | --- | --- |
| bLifecycleReady, bEnded | Boolean | false |
| bInitialized, bReleased, bStopped, bFaulted | Boolean | false |
| bImpactAccepted | Boolean | false |
| RegisteredFloor | BP_EventFloor reference | None |
| RegisteredFloorMesh | StaticMeshComponent reference | None |
| HitCallbacks, IgnoredHitCallbacks | Integer | 0 |
| FirstFloorContacts | Integer | 0 |
| LastNormalImpulseLength | Float | 0 |
| LastBlockingHit | Boolean | false |
| LastOtherActorLabel, LastOtherComponentLabel | String | rỗng |
| LastDiagnostic | String | NOT_INITIALIZED |
| CounterSaturated | Boolean | false |

bLifecycleReady=true ở BeginPlay sau khi xác nhận DisplayMesh hợp lệ. Không bật physics ở BeginPlay. Để ca nền bắt đầu khi được lệnh, body phải đứng ở mốc và chưa mô phỏng trong suốt setup.

### 7.2. PreflightDisplay

Input FloorActor và FloorMesh; Bool/Error:

1. Endpoint đã BeginPlay, chưa Ended và chưa initialized.
2. FloorActor/FloorMesh hợp lệ, cùng World.
3. FloorMesh đúng field của FloorActor, owner chính FloorActor, registered.
4. FloorMesh object type WorldStatic, CollisionEnabled QueryAndPhysics, response PhysicsBody=Block.
5. DisplayMesh root, registered, object type PhysicsBody, CollisionEnabled QueryAndPhysics, response WorldStatic=Block.
6. DisplayMesh.GenerateOverlapEvents=false.
7. DisplayMesh.IsSimulatingPhysics=false.
8. DisplayMesh có static mesh không rỗng; Actor scale gần (0,5;0,5;0,5), location gần mốc đầu trong 1 cm.
9. FloorMesh đầu vào không là DisplayMesh và các Actor không trùng nhau.
10. Không có Attach Parent làm DisplayMesh bị ràng buộc ngoài thiết kế.

Kiểm tra asset simple collision và khả năng simulation trong editor là cổng riêng; “Get Static Mesh khác None” chưa chứng minh body đúng. Nếu engine ghi warning khi bật simulation, giữ warning và dừng ca thay vì chuyển sang Complex As Simple chỉ để tắt lỗi.

### 7.3. InitializeDisplay và ReleaseDisplay

InitializeDisplay gọi Preflight, sau đó:

- Gán RegisteredFloor/RegisteredFloorMesh.
- Gọi Set Notify Rigid Body Collision(true) trên DisplayMesh.
- Enable Gravity=true.
- bInitialized=true; bReleased=false; bStopped=false; bFaulted=false.
- bImpactAccepted=false; FirstFloorContacts=0.
- LastDiagnostic=DISPLAY_ARMED; trả true.

**ReleaseDisplay**:

```text
nếu endpoint Ended/not ready -> false / DISPLAY_ENDED
nếu !bInitialized -> false / DISPLAY_NOT_INITIALIZED
nếu bStopped hoặc bFaulted -> false / DISPLAY_CLOSED
nếu bReleased -> false / ALREADY_RELEASED
kiểm tra refs/config sàn và mesh hiện hành theo phần cần giữ
bReleased=true
bImpactAccepted=false
LastDiagnostic=RELEASE_REQUESTED
DisplayMesh.SetSimulatePhysics(true)
nếu !DisplayMesh.IsSimulatingPhysics:
    bFaulted=true
    LastDiagnostic=SIMULATION_NOT_ENABLED
    trả false
LastDiagnostic=DISPLAY_RELEASED
trả true
```

Không đặt bReleased sau SetSimulatePhysics; gate phải có trước side effect có thể làm hệ thống bắt đầu công việc. Nếu hậu kiểm không đạt, đây không là một transaction hoàn tác; bReleased có thể đã true và body/config có thể đã thay đổi. Driver khóa ca, ghi lỗi và tạo phiên sạch để thử lại.

Release true chỉ nhận rằng bước bật simulation đã được chấp nhận và hậu kiểm cục bộ đạt. Nó không xác nhận body đã chạm sàn, đã có callback hoặc đã nằm yên.

### 7.4. Handler OnComponentHit của DisplayMesh

Chọn **DisplayMesh → Add Event → On Component Hit**. Không dùng Actor Hit đồng thời để tăng cùng counters. Các pin là HitComponent, OtherActor, OtherComp, NormalImpulse, Hit.

```text
nếu bEnded hoặc !bLifecycleReady: Return
Bump HitCallbacks
LastNormalImpulseLength=VectorLength(NormalImpulse)
LastBlockingHit=BreakHitResult(Hit).BlockingHit
lưu nhãn OtherActor/OtherComp chỉ khi IsValid
nếu HitComponent != DisplayMesh:
    Bump IgnoredHitCallbacks
    LastDiagnostic=OTHER_HIT_COMPONENT
    Return
nếu !bInitialized hoặc !bReleased hoặc bStopped hoặc bFaulted:
    Bump IgnoredHitCallbacks
    LastDiagnostic=DISPLAY_NOT_ACCEPTING
    Return
nếu OtherActor != RegisteredFloor hoặc OtherComp != RegisteredFloorMesh:
    Bump IgnoredHitCallbacks
    LastDiagnostic=OTHER_SURFACE
    Return
nếu !IsValid(RegisteredFloor) hoặc !IsValid(RegisteredFloorMesh):
    Bump IgnoredHitCallbacks
    LastDiagnostic=FLOOR_UNAVAILABLE
    Return
nếu !LastBlockingHit:
    Bump IgnoredHitCallbacks
    LastDiagnostic=NOT_BLOCKING_CONTACT
    Return
nếu bImpactAccepted:
    LastDiagnostic=FLOOR_CONTACT_ALREADY_ACCEPTED
    Return
bImpactAccepted=true
FirstFloorContacts=1
LastDiagnostic=FIRST_FLOOR_CONTACT
```

LastNormalImpulseLength là **giá trị của callback gần nhất**, không luôn thuộc callback đã được latch. Nếu muốn giữ mẫu đầu tiên, thêm một struct FirstAcceptedHit và chỉ ghi ở nhánh cuối; không gắn nhãn “first” cho biến last. Baseline chỉ yêu cầu FirstFloorContacts=1 sau khi đã có một callback hợp lệ, không yêu cầu NormalImpulseLength bằng một số được tính sẵn.

### 7.5. ReadDisplayView và StopDisplay

Struct FDisplayView copy tất cả cờ/counters/diagnostics cần đọc. Thêm:

- MeshAvailable Boolean.
- Simulating Boolean chỉ có nghĩa khi MeshAvailable=true.
- CenterWorld và Velocity giá trị nếu component còn hợp lệ.
- Readable Boolean của chính endpoint.

Không expose RegisteredFloorMesh qua widget. Không gọi ReadDisplayView từ một object đã EndPlay.

StopDisplay:

1. Nếu Ended, trả false / DISPLAY_ENDED.
2. Nếu chưa initialized, trả false / DISPLAY_NOT_INITIALIZED.
3. Nếu đã stopped, true / NO_CHANGE.
4. **bStopped=true trước** khi SetSimulatePhysics(false).
5. Nếu DisplayMesh còn hợp lệ, gọi SetSimulatePhysics(false); không đặt lại vị trí.
6. Giữ FirstFloorContacts, bReleased, counters và bản ghi last.
7. Trả true / DISPLAY_STOPPED, cùng hậu kiểm Simulating nếu có.

Khi Stop sau contact, FirstFloorContacts vẫn 1. Khi Stop trước release, Release về sau bị từ chối. Stop không giả một lần contact và không reset kết quả của ca.

EndPlay đặt bEnded=true, bLifecycleReady=false, bStopped=true trước khi bỏ references. Trong quá trình teardown engine, không cần điều khiển body ngoài World để “đạt ảnh dừng”; không đọc endpoint cũ hay khởi tạo lại sàn để lấp ref mất.

## 8. Sàn, Controller và cấu hình map

### 8.1. BP_EventFloor

Parent Actor với FloorMesh root, dùng cube kích thước gốc 100; đặt Actor center/scale theo mục 3.1. Set mobility Static, SimulatePhysics=false, Collision QueryAndPhysics, ObjectType WorldStatic, response PhysicsBody và MuseumVisitor Block, các channel không dùng Ignore.

Không viết OnComponentHit trên sàn cho baseline. Nếu một ca riêng gắn logger ở cả sàn và cầu, ghi rõ **hai nguồn listener khác nhau**, không cộng tổng ấy thành “số lần quả cầu chạm” rồi so với latch của Display.

### 8.2. BP_EventController và BP_EventMode

BP_EventController kế thừa PlayerController:

- Auto Manage Active Camera Target=false.
- Không tự spawn Pawn.
- Dùng các **Keyboard Event** trực tiếp trong graph thử; không cần Enhanced Input cho fixture này.
- Input Mode Game Only và cursor hidden tại setup do chính controller thực hiện.
- Không thêm Keyboard Event giống nhau trong Visitor/Zone/Level để cùng gửi lệnh.

BP_EventMode kế thừa GameModeBase:

- PlayerControllerClass=BP_EventController.
- DefaultPawnClass=None.
- Không đổi GameState/PlayerState cho bài này.

L_MuseumEventLab chọn BP_EventMode ở World Settings. Đặt đúng một instance của Visitor/Zone/Display/Floor và một CameraActor. Dùng map trống để không có collider từ template; thêm DirectionalLight/SkyLight đủ nhìn hoặc material Unlit cho visual. Lighting không là bằng chứng collision. Camera chỉ để quan sát, không phải collider khách.

### 8.3. Dữ liệu Controller

Biến:

```text
VisitorRef : BP_EventVisitor
ZoneRef : BP_EventZone
DisplayRef : BP_EventDisplay
FloorRef : BP_EventFloor
CameraRef : CameraActor
bReferencesSupplied : bool = false
bConfigured : bool = false
bDriverFaulted : bool = false
bIssuingCommand : bool = false
LastCommand : string = NONE
LastCommandResult : bool = false
LastCommandError : string = NONE
```

Hàm SupplyReferences nhận năm reference từ Level Blueprint. Kiểm tra không None, identity không trùng giữa bốn Actor công việc, cùng World với Controller. Gán một lần khi bReferencesSupplied=false. Gọi lại với đúng năm instance thì true/NO_CHANGE; khác instance sau khi đã supplied thì false/REFERENCES_ALREADY_SUPPLIED. Không lặng lẽ chuyển endpoint giữa phiên.

Level Blueprint chỉ làm wiring:

1. BeginPlay → Get Player Controller(0) → cast BP_EventController.
2. Kéo chính năm Actor đã đặt từ World Outliner làm literal references.
3. SupplyReferences(...), Print result.
4. Gọi TryConfigureLab một lần; nếu SETUP_NOT_READY, giữ kết quả. Không Delay tùy ý rồi giả thứ tự đã đúng.

Phím V của Controller cho người thử **chủ động** gọi TryConfigureLab sau khi các endpoint đã BeginPlay. Đó là cách thử setup, không là một vòng polling vô hạn. Nếu muốn tự động hóa cần timeout và phân loại readiness riêng; recipe hiện tại cố ý không thêm scheduler.

### 8.4. TryConfigureLab có preflight và hậu kiểm

Đầu ra Bool/Error:

1. Nếu bDriverFaulted=true, false / DRIVER_FAULTED; mở ca mới.
2. Nếu bConfigured=true, chỉ ValidateCurrentReferences và trả true/NO_CHANGE khi đúng; không reset counters hay Initialize lần hai.
3. Nếu refs chưa supplied, false / REFERENCES_MISSING.
4. Nếu bIssuingCommand, false / REENTRANT_COMMAND.
5. Xác nhận runtime Controller đúng, local, cùng World; launch mode Standalone một người.
6. Visitor.CanUseVisitor; Zone.PreflightZone(Visitor); Display.PreflightDisplay(Floor,Floor.FloorMesh) đều đạt.
7. Camera hợp lệ, cùng World.
8. Đặt bIssuingCommand=true.
9. Zone.InitializeZone(Visitor); nếu false, hạ guard và trả lỗi cụ thể.
10. Display.InitializeDisplay(Floor,Floor.FloorMesh).
11. Nếu bước 10 false: gọi Zone.CloseZone để thu quyền vùng đã nhận, đặt bDriverFaulted=true, hạ guard, trả SETUP_PARTIALLY_APPLIED. Không gọi đây là rollback toàn cảnh.
12. SetViewTargetWithBlend(CameraRef,0); gửi InputMode Game Only; chỉ controller này nhận raw key.
13. bConfigured=true; bIssuingCommand=false; ghi LAB_CONFIGURED; DumpLab.

Preflight không biến hai Initialize và camera/input setters thành giao dịch engine nguyên tử. Nhánh nửa áp dụng được ghi rõ để người học không báo “false nên chưa có gì thay đổi”. Trong sandbox baseline, cấu hình cố định phải khiến các precondition đạt; chưa có bằng chứng runtime rằng nhánh hậu kiểm đã được thử.

**ValidateCurrentReferences** chỉ kiểm tra không None/IsValid của năm ref, SameLiveGameWorld giữa Self và từng Actor, exact root/owner/component còn đúng field đã đăng ký, IsStandaloneGameWorld(Self), và IsLocalController. Nó không gọi các Preflight yêu cầu Unconfigured hoặc chưa simulation; nếu dùng chúng sau P thì sẽ từ chối một phiên hợp lệ. Khi một ref mất hiệu lực, trả false/ENDPOINT_UNAVAILABLE, không dereference để dựng thông báo. DumpLab vẫn có thể in các endpoint còn sống; đánh dấu unavailable cho phần không đọc được.

### 8.5. Định tuyến phím

Mỗi Keyboard Event dùng nhánh **Pressed**, không dùng Repeat của hệ điều hành để gửi nhiều Read ngoài ý muốn:

| Phím | Lệnh |
| --- | --- |
| V | TryConfigureLab, in Bool/Error |
| 1 | Visitor.MoveVisitor(OutsideA) |
| 2 | Visitor.MoveVisitor(Inside) |
| 3 | Visitor.MoveVisitor(OutsideB) |
| E | Zone.TryReadLabel(VisitorRef) |
| C | Zone.CloseZone |
| P | Display.ReleaseDisplay |
| K | Display.StopDisplay |
| I | DumpLab, chỉ quan sát |

Với mọi lệnh trừ V và I, driver kiểm tra bConfigured, !bDriverFaulted, !bIssuingCommand và reference endpoint hiện hành hợp lệ. Guard chỉ ngăn tái nhập của driver; nó không làm property public thành an toàn khi có caller khác. Trong sandbox, không có caller khác.

Lệnh được gửi theo thứ tự độc lập: đặt bIssuingCommand=true, gọi endpoint, ghi Bool/Error, hạ guard, rồi DumpLab. Không gọi DumpLab trong một external callback làm thay đổi chính state đang kiểm tra.

E luôn xóa caption local trước lời gọi. Khi Bool=false, in Error và chữ “Không có caption hiện hành”; không in lại caption cũ từ lần E trước. Driver có thể giữ caption lịch sử nhưng phải đặt tên khác, không dùng nó làm bằng chứng read mới thành công.

### 8.6. DumpLab có nhãn đúng loại

Print một bản ghi nhiều dòng hoặc ghi Output Log với SessionLabel do người thử đặt; không hứa GUID tự sinh là ID bền:

```text
LAB session=<nhãn lượt thử> command=<tên>
commandBool=<true/false> error=<chuỗi>
Visitor requested=<vector> reached=<vector> moveResult=<chuỗi>
Zone phase=<...> eventInside=<...> queryAvailable=<...> queryInside=<...>
Zone entry=<...> exit=<...> read=<...> close=<...>
Zone callbacks begin=<...> end=<...> ignored=<...>
Display released=<...> stopped=<...> faulted=<...>
Display firstFloorContacts=<...> hitCallbacks=<...> ignored=<...>
Display simAvailable=<...> simulating=<...> lastImpulseLength=<...>
```

Các giá trị này **chưa có trong bài dưới dạng observed**. Khối trên là format log, không phải log đã thực thi. Lưu identity/path ở O0 để biết mọi snapshot đang nói về cùng phiên.

### 8.7. Cấu hình Blueprint trước Play

Compile từng Blueprint và giữ lỗi đầu tiên nếu có. Với event graph, kiểm tra chính component được chọn đã tạo đúng event, không có custom event tự đặt trùng tên.

Lưu tất cả asset/map. Mở đúng L_MuseumEventLab, Play Standalone một người theo điều kiện đã ghi. Nếu không dùng Standalone window mà PIE thì phải ghi rõ loại launch; chưa được lấy một ca PIE làm chứng nhận packaged, dedicated hoặc local multiplayer.

## 9. Ma trận nghiệm thu: expected, không phải kết quả đã chạy

Mỗi ca độc lập bắt đầu bằng một phiên Play mới. Chụp O0 sau V thành công, không nhấn lệnh di chuyển khi setup chưa xong. “Đợi ổn định” nghĩa là quan sát snapshot sau engine xử lý, không đặt một số mili giây làm bảo đảm.

| Mốc | Lệnh sau mốc trước | Expected Entry/Exit/Read/Close | Điều kiện đi kèm |
|---|---|---|---|
| O0 | V | 0/0/0/0 | Open; cache=false; queryAvailable=true, queryInside=false |
| O1 | E | 0/0/0/0 | false, caption rỗng |
| O2 | 2 | 1/0/0/0 | cache=true, queryInside=true; đã nhận Begin hợp lệ |
| O3 | E hai lần | 1/0/2/0 | mỗi lần true, đúng caption cố định |
| O4 | 3 rồi E | 1/1/2/0 | ra ngoài, false, caption rỗng |
| O5 | 2 | 2/1/2/0 | vào lại, cache và query cùng true |
| O6 | C, E, C | 2/1/2/1 | Closed; E false; C lần hai NO_CHANGE |
| O7 | 3 | 2/1/2/1 | có thể có raw End; vùng đóng không tăng Exit |

Không đòi raw Begin/End bằng đúng Entry/Exit. Nếu O2 không xảy ra, giữ snapshot lỗi và kiểm tra cấu hình, không cộng counter bằng tay.

Ca H: phiên mới, V rồi P đúng một lần. Expected bReleased=true và mô hình mô phỏng. Chỉ sau contact đúng sàn mới kỳ vọng FirstFloorContacts=1; chụp raw Hit và identity để chứng minh handler đã nhận. Chờ thêm rồi I: FirstFloorContacts vẫn 1 dù raw Hit có thể tăng. P lần hai không thả lại. K chặn xử lý tiếp và ngừng mô phỏng, không xóa bằng chứng. Không đặt ngưỡng NormalImpulse hoặc số raw callback cố định làm oracle. Không thấy contact thì ca H chưa đạt, không coi thời gian đã trôi là chứng cứ.

Ca kiểm soát lỗi:
- Tắt Generate Overlap Events ở VisitorSphere trước Play: V phải từ chối preflight; đây là kiểm tra cấu hình, **không** chứng minh engine đã thử callback và bỏ nó.
- Đổi response Floor–PhysicsBody thành Ignore: preflight từ chối, không Release. Khôi phục defaults rồi chạy phiên mới.
- Gán nhầm Visual thay collider trong một bản sao thiết kế: kiểm tra exact component phải loại, không sửa bằng cast Actor rộng hơn.
- Close khi đang trong vùng: quyền đọc mất ngay, không tăng Exit giả.
- Hủy Visitor sau O2 trong bản sao kiểm thử có lệnh DestroyActor được ghi rõ: lần E sau trả false, rỗng, không truy cập component cũ.
- Nếu cần so sánh sim-hit notification bật/tắt, dùng map chẩn đoán riêng chỉ đếm raw Hit và ghi mọi khác biệt. InitializeDisplay của fixture này chủ động bật flag, nên sửa checkbox thành false rồi chạy fixture **không phải** đối chứng false hợp lệ.

Bảng ghi thực nghiệm cần có: ca, engine version, launch mode, snapshot trước/sau, expected, observed, pass/fail, lỗi đầu tiên. Hiện observed của mọi ca là **CHƯA CHẠY**.

### 9.1. Phiếu bàn giao và cổng dừng

Mỗi hàng dưới là yêu cầu chứng cứ, không phải kết quả quan sát. Khi thực hiện, dùng một SessionLabel khác cho O, H và mỗi ca lỗi; ghi engine/launch mode cùng identity Actor/component ở đầu phiên. Nếu một precondition không đạt, giữ lỗi đầu tiên và ngừng suy diễn các mốc sau; chỉ ca đã quan sát đầy đủ mới có thể được người thử đánh dấu PASS.

| Hạng mục | Expected / bằng chứng cần thu | Observed hiện tại | Quyết định hiện tại |
|---|---|---|---|
| Helper và asset | UHT/build sạch; graph compile sạch; defaults, simple collision và map đúng mục 4–8 | NOT RUN | Chưa được chứng nhận chạy |
| Tuyến O | O0–O7 cùng phiên; cuối 2/1/2/1, Closed; E false trả caption rỗng | NOT RUN | Chưa có nghiệm thu event |
| Tuyến H | Phiên riêng; đúng listener/cặp sàn; latch giữ 1 sau callback hợp lệ; K không xóa lịch sử | NOT RUN | Chưa có nghiệm thu simulation |
| Ca lỗi | Mỗi lần chỉ đổi dữ kiện đã nêu; lưu snapshot trước/sau, Bool/Error và tầng từ chối | NOT RUN | Không suy ra hành vi engine khi preflight đã chặn |
| Phạm vi ngoài sandbox | Packaged, multiplayer, nhiều body/visitor hoặc đối chứng notification độc lập cần kế hoạch khác | NOT RUN | Không thuộc kết luận của bài |

Tên field trong khối DumpLab là schema cần điền bằng giá trị quan sát, không phải lời mời tự tạo log. Nếu QueryAvailable=false hoặc MeshAvailable=false, ghi trạng thái không đọc được; không biến giá trị false mặc định thành một phép đo hợp lệ.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân cần kiểm tra | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| Không có Begin dù mesh đi qua khung | Một phía tắt Generate Overlap Events hoặc response không đúng bảng | Không có entry được chấp nhận; E không cấp caption | Kiểm VisitorSphere và ZoneBox, bật đúng hai cờ và response; chạy phiên mới, lưu snapshot thay vì tự tăng Entry |
| Có overlap nhưng E thất bại | Actor đúng class nhưng khác RegisteredVisitor hoặc OtherComp khác RegisteredSphere | Bộ lọc từ chối đúng hợp đồng; nới cast sẽ nhận sai khách | So exact identity/owner/field đã đăng ký; sửa wiring, không bỏ filter |
| Entry tăng hai lần cho một lần ở trong vùng | Thêm collider hoặc bỏ nhánh EventInside | Thống kê accepted không còn biểu thị chuyển ngoài→trong của một sphere | Giữ một collider như fixture, kiểm latch trước Bump Entry; trường hợp nhiều pair cần thiết kế tập riêng |
| Mesh khách trông ở trong nhưng QueryInside=false | Chỉ di chuyển mesh con hoặc bỏ qua kết quả sweep | Render và root collision khác nhau; lệnh có thể chưa tới đích | Di chuyển Actor có VisitorSphere root; so LastRequestedPoint/LastReachedPoint và MOVE_NOT_REACHED |
| Destroy khách mà vẫn chờ Exit | Dựa duy nhất một EndOverlap cuối cùng | Caption/cache cũ dễ bị dùng như quyền hiện hành | Gate validity trước dereference; TryReadLabel còn sống thu cache theo nhánh lỗi, không cộng Exit giả |
| Closed vẫn trả caption | Coi EventInside là điều kiện duy nhất hoặc giữ caption output cũ | Lệnh bị từ chối vẫn hiển thị nội dung như vừa đọc thành công | Kiểm Phase trước cấp quyền, xóa Caption đầu lời gọi; E cũng xóa output local trước call |
| Vật mô phỏng không có Hit ở listener Display | Mode, response, notification target hoặc simple body sai | Bật simulation không chứng minh đã có callback đúng sàn | Kiểm từng lớp mục 4/7; dùng Set Notify Rigid Body Collision trên DisplayMesh, giữ warning đầu tiên; không thêm Tick để giả Hit |
| Bỏ mọi Hit có NormalImpulse=0 | Nhầm impulse với tiêu chí blocking chung | Loại sai trường hợp sweep; giải thích sai nguồn notification | Giữ BlockingHit, exact pair và state gates; dùng impulse làm dữ kiện chẩn đoán, không làm điều kiện loại zero chung |
| Contact tăng liên tục khi mô hình nằm trên sàn | Dùng mỗi raw Hit như một lần nhận contact | Kết quả lệ thuộc tần suất callback, không phải contact đầu lượt | bImpactAccepted khóa nhánh tăng; giữ HitCallbacks riêng và FirstFloorContacts tối đa 1 |
| K làm mất thống kê cũ | Trộn Stop với Reset | Không còn bằng chứng để so trước/sau | Đặt bStopped trước setter, chỉ dừng simulation; giữ counter/last record và dùng phiên mới để reset |
| V lần hai xóa tiến độ hoặc bị từ chối sau P | Gọi lại Initialize/Preflight dành cho lúc chưa cấu hình | Counter bị đặt lại hoặc phiên hợp lệ bị coi sai vì đã simulation | Khi bConfigured dùng ValidateCurrentReferences, NO_CHANGE nếu hợp lệ; không chạy lại preflight khởi tạo |
| Sau EndPlay vẫn gọi endpoint để đọc tên | Giữ reference cũ rồi dereference trước IsValid | Log chẩn đoán tự tạo truy cập không hợp lệ | Đóng gate trước, clear refs và lưu nhãn dạng giá trị khi còn sống; chụp ở endpoint còn hợp lệ |

Exact reference làm fixture dễ kiểm toán nhưng không phù hợp một bảo tàng có hàng nghìn khách. Một production registry cần hợp đồng đăng ký/hủy, khóa định danh và nhiều cặp component riêng; chưa được suy diễn Boolean của bài thành lời giải đó. Hai nhánh overlap và hit cố ý không nối quyền với nhau: mô hình chạm sàn không cấp quyền đọc, khách vào vùng không thả mô hình.

## 11. Bài thực hành

Mỗi bài là ca độc lập, bắt đầu từ dữ kiện ghi riêng; không cộng số đếm giữa các bài. Có thể giải bằng trace trên giấy. Nếu dựng lại trong Unreal, bổ sung observed và môi trường thực hiện; đáp án không thay cho log thực nghiệm.

1. **Trace tuyến đọc.** Từ O0 hợp lệ với accepted counters đều 0, chạy 2, E, 3, E, 2, C, E. Giả định mỗi movement đạt đích và event hợp lệ của nó đã được xử lý trước lệnh kế. Lập bảng Entry/Exit/Read/Close sau từng lệnh; kết luận Phase, EventInside và Bool/caption của E cuối.
2. **Callback trùng.** Zone Open, đúng cặp đã đăng ký, mọi gate khác đạt, EventInside=false và Entry=0. Handler nhận 5 Begin hợp lệ liên tiếp, quan hệ overlap đang theo dõi luôn true, không có End. Tính delta BeginCallbacks, Entry cuối và EventInside; chỉ rõ nhánh chặn lần 2–5.
3. **Ref mất hiệu lực.** Bắt đầu từ O2: Entry/Exit/Read/Close=1/0/0/0, cache=true, Zone còn sống và cấu hình Zone đạt. Sau đó RegisteredVisitor mất validity. So hai cách gọi độc lập: trực tiếp TryReadLabel của Zone; hoặc E qua driver có ValidateCurrentReferences chặn sớm. Nộp Bool/caption, thay đổi cache có thể khẳng định và accepted counters cho mỗi cách; không dereference khách cũ để giải.
4. **Phân loại Hit zero.** Endpoint Display ready, chưa EndPlay; phân tích một lần handler nhận blocking Hit đúng FloorActor/FloorMesh, refs hợp lệ, bInitialized=true, bReleased=true, bStopped=false, bFaulted=false, bImpactAccepted=false; NormalImpulse=(0,0,0). Cho biết raw/accepted thay đổi thế nào và vì sao zero không tự loại event. Nêu điều còn thiếu để dùng dữ kiện ấy nghiệm thu ca simulation H thay vì chỉ suy luận handler.
5. **Đối chứng cấu hình.** Phiên mới có ZoneBox tắt Generate Overlap Events, các dữ kiện khác đúng baseline. V bị preflight từ chối. Viết phiếu 3 dòng: tầng đã kiểm tra, điều chưa kiểm chứng, cách chuẩn bị lượt baseline kế tiếp. Không tự sửa flag ở Initialize rồi gọi đó là đối chứng tắt.
6. **Close khác Exit.** Zone đang Open, Entry/Exit/Read/Close=1/0/0/0, cache=true, endpoint còn ready. Gọi Close hai lần, sau đó có một End với OverlappedComponent=ZoneBox và đúng cặp. Tính accepted counters cuối, delta EndCallbacks và IgnoredCallbacks của riêng End; giải thích vì sao không tạo Exit để cân Entry.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–6 và giải thích</summary>

1. Sau 2: **1/0/0/0**; E: **1/0/1/0**; 3: **1/1/1/0**; E ngoài vùng: **1/1/1/0**; 2 lần nữa: **2/1/1/0**; C: **2/1/1/1**; E cuối: **2/1/1/1**. Cuối là Closed, cache=false, E false / ZONE_NOT_OPEN và Caption rỗng. Chỉ lần E đầu có đủ gate; Close không phải End nên không tăng Exit.
2. Delta BeginCallbacks=5, Entry=1, EventInside=true. Lần đầu chuyển cache false→true; lần 2–5 gặp BEGIN_ALREADY_INSIDE nên không Bump Entry. Với đúng các giả định của đề, chúng không đi nhánh Bump IgnoredCallbacks; callback lặp không đồng nghĩa cặp sai.
3. Gọi trực tiếp: false / VISITOR_UNAVAILABLE, Caption rỗng và EventInside=false vì nhánh RegisteredVisitor không hợp lệ thu cache; accepted vẫn **1/0/0/0**. Qua driver chặn sớm: false / ENDPOINT_UNAVAILABLE, caption local rỗng; Zone chưa được gọi nên không khẳng định cache đã repair, có thể vẫn true. Accepted vẫn **1/0/0/0**; cả hai cách đều không bịa thêm Exit/Read và không cấp caption.
4. HitCallbacks tăng một; LastNormalImpulseLength=0 và LastBlockingHit=true; nhánh cuối đặt bImpactAccepted=true, FirstFloorContacts=1. Filter không có điều kiện impulse khác zero. Đây chỉ là suy luận đầu vào của handler; nghiệm thu H còn cần actual runtime snapshot/identity cho simulation, flag và contact đúng sàn, cùng môi trường chạy. Không dùng trace giả định này làm bằng chứng body đã thực sự tạo notification.
5. **Đã kiểm tra:** preflight từ chối cấu hình Zone không đạt. **Chưa kiểm chứng:** engine có phát Begin hay không khi flag tắt, vì fixture chưa đi qua setup để thử event ở trạng thái đó. **Lượt kế:** lưu lỗi đầu tiên, khôi phục flag theo defaults, mở phiên sạch rồi V và thu O0 trước movement. Một đối chứng engine riêng phải ghi thiết kế độc lập, không thay tên ca preflight thành ca callback.
6. Sau Close thứ nhất **1/0/0/1**, cache=false, Phase=Closed; Close thứ hai true/NO_CHANGE, không đổi counter. End sau đó làm delta EndCallbacks=1 và IgnoredCallbacks=1 vì Phase không Open, accepted cuối vẫn **1/0/0/1**. Giữ lịch sử này vì Close thu quyền theo lệnh riêng, không phải chuyển ra ngoài đã nhận từ End.

</details>

## 12. Câu hỏi tự kiểm tra

1. Cần mấy phía bật overlap event?
2. QueryOnly có đồng nghĩa simulate physics?
3. Một Hit luôn từ rigid-body simulation?
4. Cast đúng Actor đã đủ xác nhận component?
5. Raw callback có bằng số lần cấp quyền?
6. Caption cũ có được giữ ở output false?
7. EndPlay có đồng nghĩa đã hoàn tất garbage collection?
8. Có thể gọi Stop là Reset không?
9. Vì sao phải ghi QueryAvailable?
10. Bài đã chứng minh chạy thành công trong Unreal chưa?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–10</summary>

1. Cả hai component của cặp phải bật Generate Overlap Events; một checkbox ở Zone không thay điều kiện phía Visitor. Cần kiểm cả mode và response, vì notification flag không biến Ignore thành Overlap.
2. Không. QueryOnly cho vai trò query, không cung cấp rigid-body simulation; Visitor di chuyển bằng lệnh còn Display là nhánh simulation riêng.
3. Không. Hit còn có thể đến từ movement/sweep. Vì thế phải ghi nguồn ca, không suy “có Hit” thành “đã kiểm Chaos simulation”.
4. Chưa. Actor có thể chứa mesh visual hoặc nhiều collider; exact OtherComp/owner/field đăng ký mới xác nhận đúng cặp mà hợp đồng nhận.
5. Không. Raw chỉ cho biết handler đã nhận notification; filter, Phase và cache/latch quyết định accepted. Đếm raw làm quyền sẽ biến notification lặp thành kết quả nghiệp vụ lặp.
6. Không. Output của lời gọi hiện hành phải rỗng khi false, và driver cũng xóa caption local trước call; nội dung lịch sử nếu cần phải có nhãn riêng để không giả một lần đọc mới.
7. Không. EndPlay là mốc Actor bị gỡ khỏi level; không hứa bộ nhớ đã bị thu hồi. Gate phải đóng theo lifecycle, không đợi GC hoặc EndOverlap cuối.
8. Không. Stop khóa nhận contact và tắt simulation nhưng giữ counters; Reset là vòng đời khác, ở fixture này thực hiện bằng phiên Play mới.
9. Vì QueryInside=false có thể chỉ là giá trị mặc định khi không đọc được. Chỉ khi QueryAvailable=true mới dùng nó như kết quả đọc quan hệ overlap đang theo dõi, không gọi đó là fresh geometry query.
10. Chưa. Bài có recipe và expected oracle, không có asset/build/runtime evidence. Chỉ sau khi người thực hiện thu observed mới đánh giá ca tương ứng, và không mở rộng kết luận sang packaged hoặc multiplayer chưa thử.

</details>

## 13. Checklist nghiệm thu

- [ ] Ghi rõ engine và launch mode.
- [ ] Đúng map, GameMode và Controller.
- [ ] Một visitor collider; visual NoCollision.
- [ ] Cả hai overlap flag đúng.
- [ ] Object type và response hai phía đúng bảng.
- [ ] Physics body của sphere và floor được kiểm tra.
- [ ] Preflight chạy trước side effect.
- [ ] Event gắn đúng component, exact reference filter.
- [ ] Cache không tự là quyền; current query và lifecycle có gate.
- [ ] Raw và accepted không lẫn nhau.
- [ ] Close/Stop lặp không reset counter.
- [ ] False trả caption rỗng; EndPlay chặn truy cập cũ.
- [ ] Có snapshot O0–O7 và ca H thực tế trước khi đánh dấu pass.
- [ ] Không ghi “đã chạy” nếu chỉ compile graph hoặc đọc tài liệu.

## 14. Tài liệu tham khảo

Các API dưới đây dùng nhánh 5.5 để tra chữ ký; trang overview/reference là 5.6. Khi thực hiện trên phiên bản khác, đối chiếu node và chi tiết tại chính version đó.

- [Epic: Collision Overview 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6): quan hệ response và event.
- [Epic: Collision Response Reference 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): collision mode, object type.
- [Epic: OnComponentBeginOverlap 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentBeginOverlap?application_version=5.5): điều kiện overlap notification.
- [Epic: OnComponentEndOverlap 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentEndOverlap?application_version=5.5): kết thúc overlap.
- [Epic: OnComponentHit 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/OnComponentHit?application_version=5.5): simulation flag và impulse của sweep.
- [Epic: UPrimitiveComponent 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5): tra component API.
- [Epic: AActor::EndPlay 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5): mốc Actor rời level.
