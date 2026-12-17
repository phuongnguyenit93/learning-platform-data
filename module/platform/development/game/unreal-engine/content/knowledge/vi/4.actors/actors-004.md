# Phân biệt constructor, Construction Script và logic khi trò chơi chạy

> **Trọng tâm bài học:** phân biệt cấu trúc mặc định trong constructor, cấu hình có thể dựng lại từ Construction Script và hành vi của một phiên gameplay. **Nguyên tắc cốt lõi:** cấu hình phải hội tụ từ cùng đầu vào, còn timer và bộ đếm chỉ thay đổi qua chủ sở hữu runtime có điều kiện bắt đầu, dừng và bằng chứng của từng instance.

## Mục tiêu học tập

Sau bài này, bạn cần làm được các việc sau:

1. Giải thích vì sao C++ constructor của Actor không phải nơi bắt đầu một lượt chơi.
2. Chọn đúng nơi cho default subobject, preview theo thuộc tính và timer runtime.
3. Viết Construction Script có thể được thực hiện lại mà không tích lũy sai lệch.
4. Tách thông số thiết kế được lưu khỏi trạng thái chỉ có ý nghĩa trong phiên chơi.
5. So sánh Actor đặt sẵn với Actor spawn mà không suy diễn một chuỗi log chung cho mọi trường hợp.
6. Kiểm tra việc bắt đầu, dừng và khởi động lại hành vi bằng dữ liệu của từng instance.

Một bảng trưng bày cần cho người dựng cảnh xem trước tên, chiều cao và vị trí chữ ngay trong Editor. Khi bắt đầu chơi, bảng lại phải đếm số lần cập nhật của riêng lượt chơi. Hai nhu cầu cùng tác động lên một Text Render Component, nhưng không nên dùng chung thời điểm khởi tạo hoặc cùng sửa một bộ đếm.

Bài học dùng tình huống **ExhibitClock** để tách ba trách nhiệm: cấu trúc mặc định của class, cấu hình hình thức từ dữ liệu và hành vi của một phiên gameplay. Toàn bộ số liệu bên dưới là đầu vào và kết quả mong đợi của bài thực hành, không phải báo cáo đã chạy Unreal. Cần thay trạng thái `NOT RUN` bằng bằng chứng của chính bạn sau khi thực hiện.

## 1. Bối cảnh và điều kiện thực hành

**Điều kiện của bàn thử:**

- Một dự án thử riêng trên Unreal Engine 5.6; nếu dùng phiên bản khác, ghi rõ phiên bản trước khi so sánh giao diện hoặc API.
- Một Level thường dành cho bài này, không World Partition, không multiplayer và không logic streaming chủ động.
- Biết tạo Blueprint Class, thêm Component, nối execution pin và chỉnh biến Instance Editable.
- Có thể đọc bảng Transform và xác nhận asset đang dùng.
- Nếu thực hành nhánh C++, dự án phải có toolchain C++ phù hợp; nếu chưa có, chọn nhánh Blueprint tương đương ở mục 7. Không cần chuyển dự án công việc sang C++ chỉ để làm bài.
- Không sửa Engine Content, không cài plugin ngoài và không dùng tài nguyên có giấy phép chưa xác nhận.

Không dùng bài thử này để kết luận về thứ tự BeginPlay giữa các Actor, replication, hiệu năng bản phát hành hoặc tính đúng đắn của hệ thống save game. Các giới hạn ấy giúp mỗi bằng chứng chỉ trả lời một câu hỏi.

## 2. Ba thời điểm, ba loại trách nhiệm

### 2.1. Constructor C++ đặt nền cho đối tượng

Constructor của class Unreal thường khai báo giá trị mặc định và tạo default subobject. Hãy hình dung nó như nơi mô tả Actor có những bộ phận nền nào, không phải nơi người chơi vừa bước vào màn.

Unreal có **Class Default Object**, viết tắt CDO, làm đối tượng mẫu cho class. Constructor liên quan cả việc hình thành mặc định ấy, không chỉ những instance bạn nhìn thấy trong Level. Vì vậy, thấy log từ constructor không chứng minh có một Actor gameplay mới đang chạy.

Giữ constructor nhẹ. Không giả định PlayerController, GameMode, Actor hàng xóm hoặc một phiên World gameplay đã sẵn sàng. Việc truy một người chơi để lấy điểm rồi bắt timer tại đây trộn dữ liệu của phiên chơi với công việc dựng đối tượng. Đây là lý do thiết kế, không phải lỗi có thể chữa bằng cách thêm một khoảng Delay.

Đối với Actor runtime, dùng cơ chế spawn của World; không tự `new AActor`. Default subobject được tạo bằng API phù hợp trong constructor. Thêm object động về sau là nhu cầu khác, có vòng đời và cơ chế đăng ký riêng.

Xem nền tảng về CDO và phạm vi constructor trong [Objects của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6).

### 2.2. Construction Script biến dữ liệu cấu hình thành hình thức

Construction Script thuộc Blueprint Class. Nó hữu ích khi một thay đổi như `StandHeightCm = 180` cần lập tức được thể hiện thành chiều cao bệ và vị trí nhãn. Level Blueprint không có Construction Script tương đương.

Cách nhìn thực dụng là:

```text
Dữ liệu thiết kế hiện tại
    → tính hình thức mong muốn
    → đặt lại thuộc tính các Component của chính instance
```

Chọn **đặt về giá trị tính được**, không chọn “thêm một chút vào giá trị đang có”. Một lần dựng lại cần hội tụ về cùng kết quả nếu đầu vào không đổi.

Construction Script không đồng nghĩa với C++ constructor. Trong C++, bạn còn có hook như `OnConstruction` liên quan tới giai đoạn construction của Actor; nó cũng không phải tên khác của constructor. Nếu kết hợp class native và Blueprint con, phải xác định phần nào sở hữu cấu trúc và phần nào sở hữu phép cấu hình. Không tự nhân đôi một thao tác chỉ vì nó có thể được viết ở hai phía.

Phạm vi cơ bản của graph được mô tả trong [Construction Script của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/construction-script-in-unreal-engine?application_version=5.6).

### 2.3. Gameplay bắt đầu theo vòng đời của World

`BeginPlay` là một điểm vào cho hành vi của Actor khi nó bắt đầu tham gia gameplay. Timer, đăng ký nhận sự kiện và bộ đếm của phiên thuộc lớp trách nhiệm này hoặc một cơ chế khởi tạo runtime rõ ràng được gọi từ đây.

Một Event Graph không tự chạy tất cả các node chỉ vì graph tồn tại. Cần sự kiện hoặc lời gọi đưa luồng thực thi tới chúng. Tương tự, một function tên `Initialize` không tự được Unreal gọi vì tên nghe hợp lý.

`EndPlay` là nơi xử lý việc rời gameplay, không chỉ trường hợp người lập trình gọi Destroy. Đóng phiên PIE, đổi Level và một số tuyến gỡ Actor khỏi World cũng liên quan. Tách dọn timer khỏi thời điểm bộ nhớ thật sự bị thu hồi giúp tránh dùng destructor như nơi chờ chặn hành vi gameplay.

Đọc điểm vào và sự kiện Blueprint trong [Events của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/events-in-unreal-engine?application_version=5.6).

### 2.4. Bảng phân loại trước khi viết

| Việc cần làm | Nơi phù hợp trong bàn thử | Vì sao |
|---|---|---|
| Tạo Scene Root, mesh và nhãn cố định của class native | Constructor, với default subobject | Đây là cấu trúc có tên ổn định |
| Tắt Actor Tick khi bài không dùng Tick | Mặc định class hoặc constructor | Không cần một luồng cập nhật mỗi frame |
| Đổi Scale bệ từ chiều cao do designer nhập | Construction Script gọi ApplyPreview | Phụ thuộc dữ liệu cấu hình của instance |
| Hiện tên và thông số preview | ApplyPreview từ Construction Script | Có ích trước khi chơi, không cần trạng thái phiên |
| Đặt bộ đếm về 0 khi mở một phiên hiển thị | StartDisplay từ BeginPlay | Là luật bắt đầu phiên runtime |
| Tăng bộ đếm sau từng callback đã được timer gọi | AdvanceDisplay | Là hành vi theo thời gian khi chơi |
| Dừng timer khi kết thúc hành vi hoặc rời gameplay | StopDisplay, được EndPlay gọi | Ngăn công việc cũ tiếp tục theo phiên không còn hợp lệ |
| Trả thưởng, ghi save hay gửi yêu cầu ra dịch vụ | Không có trong bàn thử | Không được trộn side effect nghiệp vụ vào preview |

“Phù hợp” ở đây là hợp đồng của một thiết kế cụ thể, không phải danh sách mọi hook có thể dùng trong toàn bộ engine.

## 3. Vì sao không đếm số lần constructor hoặc Construction Script để đo gameplay?

### 3.1. Actor đặt sẵn, Actor trong PIE và Actor spawn khác tuyến đầu vào

Có ba bối cảnh phải tách:

- Actor được lưu cùng map có dữ liệu đã được thiết lập và serialize.
- PIE có tuyến tạo World chơi từ nội dung Editor.
- Spawn runtime tạo Actor mới, đi qua giai đoạn construction và khởi tạo gameplay tương ứng.

Vì vậy, không viết tiêu chí “bất kỳ Actor đặt sẵn nào cũng phải chạy Construction Script đúng một lần ngay trước BeginPlay khi mở game”. Cách nội dung đặt sẵn được xử lý, lưu và nạp không giống một lệnh SpawnActor mới. Cooked build cũng không nên được mô tả bằng cách chỉ đếm log trong Editor.

Điểm cần giữ là: dữ liệu cấu hình phải tạo ra trạng thái hợp lệ ở đúng tuyến sử dụng; gameplay không được phụ thuộc vào một side effect không được đảm bảo từ số lần preview.

Tuyến load, PIE và spawn được tách trong [Actor Lifecycle của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6).

### 3.2. “Chỉ chạy trong Editor” cũng là một kết luận quá rộng

Construction Script thường được dùng để tạo preview trong Editor, nhưng không nên suy ra nó không liên quan tới Actor được tạo khi trò chơi đang chạy. Tài liệu tổng quan Blueprint mô tả cả ngữ cảnh đặt Actor và spawn gameplay.

Trong thiết kế an toàn, construction không được thực hiện một hành động không thể lặp như cộng tiền chỉ vì người viết mong graph chỉ chạy lúc dựng cảnh. Tách trách nhiệm vẫn cần ngay cả khi bạn chủ yếu dùng nó cho preview.

Mặt khác, “có thể tham gia construction runtime” không làm nó thành nơi thích hợp cho timer hoặc logic theo từng frame. Nó dựng trạng thái ban đầu từ dữ liệu; hành vi tiếp diễn cần điểm vào runtime riêng.

Tham khảo sự phân biệt graph thiết kế và graph sự kiện trong [Blueprints Visual Scripting Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-blueprints-visual-scripting-in-unreal-engine?application_version=5.6).

## 4. Thiết kế cấu hình có thể thực hiện lại

### 4.1. Đầu vào và đầu ra tách rời

ExhibitClock có ba thông số thiết kế:

| Tên | Kiểu | Mặc định bài thử | Ý nghĩa |
|---|---|---:|---|
| ExhibitName | Text | Exhibit | Tên người đọc nhìn thấy |
| StandHeightCm | Float | 120 | Chiều cao yêu cầu của bệ |
| RunIntervalSeconds | Float | 1 | Khoảng timer mong muốn của phiên |

Đầu ra preview:

- Scale và Relative Location của `StandMesh`.
- Relative Location của `Label`.
- Text trên `Label`.

Trạng thái runtime:

| Tên | Kiểu | Giá trị đầu phiên | Ý nghĩa |
|---|---|---:|---|
| RuntimeCount | Integer | 0 | Số callback AdvanceDisplay đã được chấp nhận trong phiên |
| bRuntimeStarted | Boolean | false trước StartDisplay | Có một phiên được thiết kế đang hoạt động hay chưa |
| DisplayTimer | Timer Handle | Không có timer đang hoạt động | Định danh timer để dừng đúng công việc |
| EffectiveRunInterval | Float | Tính khi StartDisplay | Thông số đã được chặn biên dùng cho phiên đó |

Không bật Instance Editable cho ba biến trạng thái đầu tiên. Designer sửa chiều cao và tên, không sửa bộ đếm phiên trong bản đồ để “bắt đầu ở số đẹp”.

### 4.2. Bất biến cần bảo vệ

1. ApplyPreview không tăng RuntimeCount.
2. ApplyRuntimeDisplay không tăng RuntimeCount.
3. Chỉ AdvanceDisplay tăng RuntimeCount trong bàn thử.
4. StartDisplay đặt 0 chỉ khi thật sự mở một phiên mới theo hợp đồng.
5. Gọi StartDisplay khi đã chạy không đặt lại bộ đếm và không tạo timer thứ hai.
6. StopDisplay có thể được gọi lại khi đã dừng mà không tạo hành vi mới.
7. Hai instance cùng class có bộ đếm, handle và thông số của riêng mình.
8. Việc dựng lại preview không ghi file save, không gọi dịch vụ và không tạo Actor hàng xóm.

Các bất biến ấy là những mệnh đề cần kiểm tra bằng graph và trace, không phải thuộc tính Unreal tự cung cấp chỉ vì đặt đúng tên function.

### 4.3. Gán tuyệt đối thay cho cộng dồn

Giả định Cube nguồn của bài có kích thước 100 × 100 × 100 cm và pivot tại tâm, Rotation bằng 0. Đặt:

```text
EffectiveHeight = Max(StandHeightCm, 20)

StandMesh.RelativeScale3D = (0.4, 0.4, EffectiveHeight / 100)
StandMesh.RelativeLocation = (0, 0, EffectiveHeight / 2)

Label.RelativeLocation = (0, 0, EffectiveHeight + 20)
```

Với `StandHeightCm = 120`, bệ cao 120 cm, tâm ở Z = 60 và mặt trên ở Z = 120. Nhãn ở Z = 140.

Thực hiện lại cùng phép gán vẫn được tâm Z = 60. Nếu thay bằng “Add Local Offset Z = 60”, mỗi lượt sẽ kéo bệ lên thêm. Đây là khác biệt quan sát được giữa cấu hình từ dữ liệu và tích lũy một thao tác.

Không âm thầm sửa đầu vào StandHeightCm thành 20 trong preview. Bài giữ giá trị đã nhập để có thể chẩn đoán; EffectiveHeight là giá trị được phép dùng. Nếu muốn từ chối cấu hình thay vì clamp, đó phải là một quyết định giao diện khác có thông báo rõ.

## 5. Nhánh C++: cấu trúc nền, không có phiên chơi trong constructor

Có thể bỏ qua việc biên dịch mục này nếu chọn nhánh Blueprint ở mục 7. Mục đích của mã là làm rõ constructor chịu trách nhiệm gì. **Không thực hiện cả hai cách tạo cùng một bộ Component trong cùng class.**

Ví dụ tên class là `AExhibitClockShell`. Macro `YOURMODULE_API` phải được thay bằng macro export do module dự án thực tế sinh ra. Header và source phải được tạo trong module game phù hợp bằng công cụ class C++ của dự án.

### 5.1. Header

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ExhibitClockShell.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class UTextRenderComponent;

UCLASS()
class YOURMODULE_API AExhibitClockShell : public AActor
{
    GENERATED_BODY()

public:
    AExhibitClockShell();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Clock|Components")
    TObjectPtr<USceneComponent> ClockRoot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Clock|Components")
    TObjectPtr<UStaticMeshComponent> StandMesh;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Clock|Components")
    TObjectPtr<UTextRenderComponent> Label;
};
```

### 5.2. Source

```cpp
#include "ExhibitClockShell.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"

AExhibitClockShell::AExhibitClockShell()
{
    PrimaryActorTick.bCanEverTick = false;

    ClockRoot = CreateDefaultSubobject<USceneComponent>(TEXT("ClockRoot"));
    SetRootComponent(ClockRoot);

    StandMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StandMesh"));
    StandMesh->SetupAttachment(ClockRoot);
    StandMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    StandMesh->SetGenerateOverlapEvents(false);
    StandMesh->SetSimulatePhysics(false);

    Label = CreateDefaultSubobject<UTextRenderComponent>(TEXT("Label"));
    Label->SetupAttachment(ClockRoot);
    Label->SetWorldSize(25.0f);
}
```

Mã này không chọn một đường dẫn mesh cứng. Blueprint con sẽ gán mesh từ nguồn đã biết. Nó cũng không tìm người chơi, tạo timer, ghi điểm hoặc tự đoán GameMode.

Tên default subobject là danh tính ổn định của các bộ phận trong thiết kế. Không đổi tên hàng loạt để thử một vấn đề hiển thị nhỏ, vì việc thay cấu trúc class đã có asset con cần được quản lý riêng.

Trong Blueprint con, không thêm một Static Mesh và một Text Render khác chỉ vì các Component kế thừa trông khác nhóm Component do Blueprint tạo. Xác nhận `StandMesh` và `Label` đang được lấy từ parent trước khi nối graph.

### 5.3. Constructor mặc định không xóa mọi override đã lưu

Thay một giá trị mặc định trong class không tương đương với ghi đè tất cả instance trong map. Một instance có thể đã lưu giá trị riêng. Nếu đổi mặc định mà một Actor cũ không đổi như dự đoán, phải đọc giá trị instance và dấu hiệu override trước khi kết luận constructor không chạy.

Ngược lại, cũng không dựa vào việc vô tình giữ một override để định nghĩa luật. Ghi rõ thông số nào kế thừa mặc định và thông số nào đã được chỉnh riêng.

Quan hệ giữa serialization, CDO và giá trị riêng được giải thích trong [Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6).

## 6. Runtime: một điểm mở phiên, một điểm tăng, một điểm dừng

### 6.1. ApplyRuntimeDisplay chỉ biểu diễn

Tạo function `ApplyRuntimeDisplay` không có đầu vào:

```text
Format Text: "{Name} | Run {Count}"
    Name  ← ExhibitName
    Count ← RuntimeCount

Label → Set Text bằng kết quả Format Text
```

Không đặt `RuntimeCount + 1` trong function này. Khi một giao diện được yêu cầu refresh hai lần, dữ liệu nghiệp vụ không được tự đổi hai lần.

Runtime vẫn dùng vị trí và hình học được xác định từ cấu hình. Nếu cho phép thay chiều cao khi chơi, cần một API cập nhật cấu hình rõ ràng; bàn thử không lấy việc Construction Script tự chạy lại làm cơ chế runtime.

### 6.2. StartDisplay mở một phiên có bảo vệ

Tạo Custom Event `StartDisplay` trong Event Graph:

```text
StartDisplay
    → Branch bRuntimeStarted

    True:
        ghi trace "START_IGNORED", RuntimeCount hiện tại
        kết thúc nhánh

    False:
        Set bRuntimeStarted = true
        Clear and Invalidate Timer by Handle(DisplayTimer)
        Set RuntimeCount = 0
        Set EffectiveRunInterval = Max(RunIntervalSeconds, 0.1)
        ApplyRuntimeDisplay
        Set Timer by Event
            Event = AdvanceDisplay
            Time = EffectiveRunInterval
            Looping = true
        lưu Return Value vào DisplayTimer
        ghi trace "START", tên, RuntimeCount, EffectiveRunInterval
```

Dùng execution pin theo thứ tự mô tả. Trong nhánh False, lời gọi clear nhằm làm sạch handle còn sót theo hợp đồng của chính bàn thử; không phải lý do để bỏ qua nhánh guard.

Không đưa một node Delay vào ApplyRuntimeDisplay. Một function trình bày nên trả về sau khi đặt nội dung. Timer được đăng ký riêng để biết ai sở hữu công việc theo thời gian và ai có quyền hủy.

Giữ interval dương. Mốc 0.1 giây là quyết định giới hạn đầu vào của bài, không phải một khuyến nghị hiệu năng chung.

### 6.3. AdvanceDisplay chỉ chấp nhận khi phiên đang hoạt động

Tạo Custom Event `AdvanceDisplay`, nối delegate của Set Timer by Event tới event này:

```text
AdvanceDisplay
    → Branch bRuntimeStarted

    False:
        kết thúc, không tăng bộ đếm

    True:
        Set RuntimeCount = RuntimeCount + 1
        ApplyRuntimeDisplay
        ghi trace "ADVANCE", tên, RuntimeCount
```

RuntimeCount đếm callback được chấp nhận, không phải đồng hồ thực đã trôi. Khi phiên bị pause, hitch, thay đổi time dilation hoặc chạy chậm, không được đổi nhãn của nó thành “số giây thực” rồi xem kết quả là đúng.

Với interval 1 giây, một quan sát ngắn có thể cho các lần gọi cách nhau xấp xỉ một giây theo thời gian của World. Không đặt tiêu chí “đúng 5 callback tại đúng thời điểm wall clock 5.000 giây” cho bài này.

### 6.4. StopDisplay có thể được gọi lại

Tạo Custom Event `StopDisplay`:

```text
StopDisplay
    → Set bRuntimeStarted = false
    → Clear and Invalidate Timer by Handle(DisplayTimer)
    → ghi trace "STOP", RuntimeCount cuối
```

Không reset RuntimeCount trong StopDisplay. Bài giữ lại số cuối để chẩn đoán; StartDisplay của phiên mới mới đặt lại 0. Nhờ đó, có thể phân biệt “đã dừng nhưng còn số cuối” với “vừa mở một phiên mới”.

Lần gọi StopDisplay thứ hai không mở timer và không tăng số. Ghi hai dòng STOP là một chuyện khác với có hai phiên; trace cần được đọc theo ý nghĩa, không chỉ số dòng.

### 6.5. Nối các sự kiện vòng đời

- Event BeginPlay gọi StartDisplay.
- Event EndPlay gọi StopDisplay.
- Không có Event Tick trong logic của bài.
- Không đặt Set Timer trong Construction Script.
- Không có lời gọi StartDisplay tự động trong constructor.

Nếu class có parent gameplay tùy chỉnh, giữ lời gọi parent event khi hợp đồng parent yêu cầu. Không bỏ Call to Parent Function chỉ để dập một triệu chứng lặp chưa được chẩn đoán.

Timer handle dùng để kiểm soát đúng timer đã tạo. Cơ chế tự hủy timer khi đối tượng bị hủy không thay cho việc thiết kế StopDisplay rõ ràng, nhất là khi dừng hành vi mà Actor vẫn còn trong World. Xem [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6).

### 6.6. Sơ đồ trách nhiệm của bài

```mermaid
flowchart TD
    A[Cấu trúc class và mặc định] --> B[Tạo instance theo tuyến phù hợp]
    B --> C[Dữ liệu thiết kế hiện tại]
    C --> D[ApplyPreview từ Construction Script]
    D --> E[Đặt hình thức tuyệt đối]
    E --> F[Bắt đầu gameplay của instance]
    F --> G[BeginPlay gọi StartDisplay]
    G --> H{Phiên đã chạy?}
    H -- Có --> I[Giữ phiên và không thêm timer]
    H -- Chưa --> J[Reset bộ đếm và tạo một timer]
    J --> K[AdvanceDisplay được gọi]
    K --> L{Phiên còn hoạt động?}
    L -- Có --> M[Tăng một lần rồi cập nhật nhãn]
    M --> K
    L -- Không --> N[Không tăng]
    J --> O[EndPlay hoặc yêu cầu dừng]
    O --> P[StopDisplay và hủy timer]
```

Đây là sơ đồ trách nhiệm của ExhibitClock, không phải bản sao toàn bộ vòng đời nội bộ của Actor. Đặc biệt, cạnh nối preview tới gameplay không khẳng định Construction Script luôn được gọi lại ngay trước BeginPlay của mọi Actor đặt sẵn.

## 7. Sản phẩm mẫu: ExhibitClock với hai instance

### 7.1. Bộ tài nguyên và hai nhánh dựng class

Tạo folder thử `/Game/ExhibitClock`, Level `L_ExhibitClock` và Blueprint `BP_ExhibitClock`.

Chọn đúng một trong hai nhánh:

**Nhánh A, có C++:** tạo class ở mục 5, build theo toolchain dự án, tạo Blueprint con của ExhibitClockShell. Dùng ba Component kế thừa.

**Nhánh B, Blueprint thuần:** tạo Blueprint Class từ Actor. Thêm một Scene Component đặt tên ClockRoot và làm root; thêm Static Mesh Component StandMesh và Text Render Component Label làm con của ClockRoot. Tắt Actor Tick của class, physics và collision của StandMesh. Đặt World Size của Label là 25.

Hai nhánh hội tụ về hierarchy:

```text
ClockRoot
├── StandMesh
└── Label
```

Không thêm một Actor thứ hai để “chứa constructor”. Constructor là hành vi tạo đối tượng của class native, không phải một đối tượng bạn phải đặt cạnh Blueprint.

Gán Cube nguồn vào StandMesh. Xác nhận đó là Cube 100 cm có pivot tâm. Nếu nguồn khác giả định, dừng ở phần hình học và tính lại công thức; không kéo thủ công cho gần giống rồi vẫn dùng bảng nghiệm thu 100 cm.

### 7.2. Khai báo biến và function

Tạo ba biến thiết kế ở mục 4, bật Instance Editable. Với thử spawn ở mục 8, bật thêm Expose on Spawn cho chúng rồi Compile để node SpawnActor có các pin tương ứng.

Tạo RuntimeCount, bRuntimeStarted, DisplayTimer và EffectiveRunInterval theo bảng runtime. Không cần cho chúng nhập từ Level.

Tạo:

- Function ApplyPreview.
- Function ApplyRuntimeDisplay.
- Custom Events StartDisplay, AdvanceDisplay, StopDisplay.
- Event BeginPlay và EndPlay nối như mục 6.

Trong ApplyPreview, dùng EffectiveHeight tính cục bộ. Thực hiện ba setter Transform theo mục 4.3. Format Text cho preview:

```text
"{Name} | Preview {Height} cm"
```

Name lấy ExhibitName, Height lấy EffectiveHeight. Nối kết quả tới Set Text của đúng Label. Construction Script chỉ gọi ApplyPreview.

Label có thể không dễ đọc từ camera đang dùng vì hướng mặt chữ, kích thước viewport hoặc occlusion. Có thể xoay camera hoặc xoay Relative Rotation của Label về hướng quan sát phù hợp trong Blueprint. Ghi lại lựa chọn đó, giữ nguyên cho cả A và B; không dùng một chữ bị quay lưng làm bằng chứng timer không chạy.

### 7.3. Đặt hai instance và khóa mốc

Đặt hai BP_ExhibitClock vào L_ExhibitClock, không attach hai Actor với nhau.

| Instance | Actor Location | Actor Rotation | Actor Scale | ExhibitName | StandHeightCm | RunIntervalSeconds |
|---|---|---|---|---|---:|---:|
| Clock_A | (0, 0, 0) | (0, 0, 0) | (1, 1, 1) | Aster | 120 | 1 |
| Clock_B | (300, 0, 0) | (0, 0, 0) | (1, 1, 1) | Birch | 180 | 1 |

Expected preview, tính từ dữ liệu:

| Instance | StandMesh Relative Scale | StandMesh Relative Location | Label Relative Z | Nội dung theo cấu hình |
|---|---|---|---:|---|
| Clock_A | (0.4, 0.4, 1.2) | (0, 0, 60) | 140 | Aster, Preview, 120 cm |
| Clock_B | (0.4, 0.4, 1.8) | (0, 0, 90) | 200 | Birch, Preview, 180 cm |

Chữ số có thể chịu định dạng locale của Text, nên không dùng dấu phân cách thập phân làm tiêu chí duy nhất. Kiểm cả giá trị trong Details lẫn ý nghĩa nội dung.

Lưu Blueprint và Level ở mốc này. Không Play trong khi đang thay cấu hình mốc, để tránh nhầm Details của bản runtime với bản Editor.

### 7.4. Lượt P1: kiểm preview có hội tụ

1. Ghi cấu hình A và B trước thay đổi.
2. Đổi StandHeightCm của A từ 120 sang 160.
3. Kiểm Scale Z của A là 1.6, tâm Z là 80 và Label Z là 180.
4. Đổi A trở lại 120.
5. Kiểm ba giá trị trở lại 1.2, 60 và 140.
6. Compile Blueprint rồi đối chiếu lại cả A và B.
7. Lưu, đóng và mở lại đúng Level, kiểm giá trị đã lưu.

Kết quả quan trọng là hình thức cuối đúng với đầu vào, không phải số lần Construction Script đã được engine gọi giữa hai ảnh chụp.

Trong toàn bộ lượt Editor này, không có timer do graph preview tạo và không có tăng RuntimeCount theo logic của bài. Nếu thấy nhãn “Run” trong lúc chỉ sửa chiều cao, kiểm tra có vô tình gọi ApplyRuntimeDisplay từ Construction Script hay không.

### 7.5. Lượt P2: runtime tách khỏi preview

Tên lượt P2 ở đây là **mã phép thử trong bài**, không phải Phase 2 của quy trình soạn tài liệu.

Chạy PIE single-player từ cùng Level đã lưu:

1. Xác nhận runtime instance A và B, không chỉ nhìn hai dòng Editor trong Outliner.
2. Quan sát trace START của từng instance và nhãn ban đầu Run 0.
3. Quan sát vài callback ADVANCE; mỗi callback được chấp nhận tăng đúng một đơn vị.
4. Đối chiếu A và B có tên đúng, hình thức khác chiều cao nhưng bộ đếm riêng.
5. Dừng PIE.
6. Trở về Editor và đọc lại thông số thiết kế; không dùng Keep Simulation Changes trong phép thử này.
7. Chạy một phiên PIE mới và kiểm bộ đếm của phiên mới bắt đầu từ 0.

Không yêu cầu A và B xuất hiện theo một thứ tự log cố định. Nếu Actor A ghi START trước Actor B trong một lần chạy, điều đó chưa thành hợp đồng cho gameplay phụ thuộc A phải có dữ liệu trước B.

Nội dung kỳ vọng của trace, không phải log engine nguyên văn:

```text
session=S01 object=<runtime A path> phase=START name=Aster count=0 interval=1
session=S01 object=<runtime B path> phase=START name=Birch count=0 interval=1
session=S01 object=<runtime A path> phase=ADVANCE name=Aster count=1
session=S01 object=<runtime B path> phase=ADVANCE name=Birch count=1
session=S01 object=<runtime A path> phase=STOP name=Aster count=<last accepted>
session=S01 object=<runtime B path> phase=STOP name=Birch count=<last accepted>
```

Thứ tự xen kẽ giữa hai object và thời điểm cụ thể phải được ghi từ lượt thực tế. `<runtime A path>` là chỗ phải điền danh tính quan sát được, không phải tên mà Unreal đảm bảo sinh.

### 7.6. Lượt R1: gọi StartDisplay lần hai khi đang chạy

Để kiểm guard mà không tạo một hệ input mới, dùng Level Blueprint của Level thử:

1. Tạo reference tới Clock_A đã đặt bằng cách chọn đúng Actor rồi dùng thao tác tạo reference trong Level Blueprint.
2. Từ Event BeginPlay của Level Blueprint, dùng Delay 2.25 giây.
3. Sau Delay, gọi StartDisplay trên reference A hợp lệ.
4. Không thêm một timer khác trong Level Blueprint.
5. Quan sát START_IGNORED kèm RuntimeCount hiện tại.
6. Quan sát những ADVANCE tiếp theo; không có lần reset về 0 do lời gọi đã bị từ chối.

Khoảng Delay chỉ tạo một thời điểm yêu cầu trong phép thử, không dùng làm chứng cứ A đã có chính xác hai callback. Đọc count thực tế trong trace. Nếu chưa mở phiên, phải điều tra tuyến BeginPlay và danh tính reference, không ép sửa đáp án thành “đúng hai”.

Sau lượt này, bỏ nhánh test hoặc tách nó bằng một cờ thử mặc định false trước khi bàn giao class dùng lại. Reference A trong Level Blueprint không phải phần phụ thuộc của BP_ExhibitClock.

### 7.7. Lượt R2: dừng và mở phiên mới có chủ đích

Trên Level thử, thay nhánh sau Delay bằng chuỗi:

```text
A.StopDisplay
    → A.StopDisplay
    → A.StartDisplay
```

Kỳ vọng theo hợp đồng:

- Hai lời gọi stop không làm số tăng.
- Không còn callback được chấp nhận của phiên cũ sau khi dừng.
- StartDisplay sau stop thật sự mở phiên mới và đặt count về 0.
- Sau đó chỉ một timer thuộc phiên mới làm tăng count.

Vì trace có thể đứng gần các mốc timer, không kết luận từ một ảnh chụp duy nhất. Ghi cả nhánh STOP, START và các ADVANCE quanh nó theo danh tính A. Có thể thêm SessionIndex chỉ tăng khi mở phiên mới để phân biệt trace trong cùng Actor.

B không nhận StopDisplay trong lượt này nên tiếp tục phiên riêng. Đối chứng đó giúp phát hiện một handle hoặc biến dùng chung sai thiết kế.

## 8. Actor spawn: cấu hình trước khi hành vi cần nó

### 8.1. Tạo một tuyến spawn không phụ thuộc vị trí camera

Lưu bản Level thử riêng nếu cần giữ các lượt ở mục 7. Trong nhánh Level Blueprint dành cho spawn:

- BeginPlay gọi SpawnActor from Class với class cố định BP_ExhibitClock.
- Transform: Location (600, 0, 0), Rotation (0, 0, 0), Scale (1, 1, 1).
- Pin ExhibitName = Cedar.
- Pin StandHeightCm = 160.
- Pin RunIntervalSeconds = 0.5.
- Kiểm Return Value hợp lệ trước khi dùng; ghi nếu spawn thất bại.
- Không tự gọi StartDisplay lần nữa sau Return Value vì BeginPlay của Actor đã là tuyến mở phiên.

Chỉ bật một nhánh thử spawn trong Level; không để một Level Blueprint cũ cũng spawn cùng class. Không dùng Event Tick để spawn.

Nếu node không có pin cấu hình, kiểm biến Expose on Spawn và Compile Blueprint, sau đó refresh hoặc tạo lại node đúng class theo giao diện phiên bản. Không thay giải pháp bằng Set ExhibitName trên Return Value rồi cho rằng tên mới đã có sẵn trong construction và BeginPlay.

### 8.2. Vì sao Set sau SpawnActor có thể quá muộn?

Với tuyến spawn bình thường vào World đang chơi, việc construction và khởi tạo gameplay diễn ra trong quá trình spawn. Code sau node SpawnActor không phải một chốt chặn để Actor chờ bạn điền mọi dữ liệu.

Ví dụ sai về hợp đồng:

```text
SpawnActor BP_ExhibitClock
    → Return Value
    → Set ExhibitName = Cedar
```

Tại thời điểm Set, graph mở phiên có thể đã đọc tên mặc định. Đổi text về sau có thể làm bề ngoài trông đúng nhưng trace START vẫn sai, hoặc một phần thiết lập khác đã dùng dữ liệu cũ.

Trong Blueprint của bàn thử, Expose on Spawn là lựa chọn gọn để truyền cấu hình. Với C++ cần chuẩn bị đối tượng trước construction, deferred spawn là cơ chế riêng có bước hoàn tất; nó không có nghĩa bỏ FinishSpawning hoặc dùng Actor chưa hoàn tất như thể đã đầy đủ. Đây là kiến thức định hướng, không yêu cầu thêm một tuyến spawn thứ hai vào sản phẩm.

### 8.3. Bảng expected cho Cedar

| Thuộc tính | Kết quả suy ra |
|---|---|
| StandMesh Scale Z | 1.6 |
| StandMesh Relative Z | 80 |
| Label Relative Z | 180 |
| Tên trong dữ liệu mở phiên | Cedar |
| RuntimeCount lúc mở phiên | 0 |
| EffectiveRunInterval | 0.5 giây |
| Cách đếm | Một đơn vị cho một callback được chấp nhận, không phải một đơn vị mỗi giây thực |

Không so count của Cedar với count A/B tại cùng thời điểm rồi kết luận instance phụ thuộc nhau. Chúng có thể bắt đầu khác thời điểm và dùng interval khác. Bằng chứng độc lập là từng trace có danh tính, thông số và chuỗi tăng của riêng nó.

### 8.4. Trường hợp đầu vào ngoài giới hạn

Trên bản thử độc lập, nhập StandHeightCm = -10 và RunIntervalSeconds = 0:

- Đầu vào thiết kế vẫn được ghi là -10 và 0.
- EffectiveHeight dùng cho hình thức là 20.
- EffectiveRunInterval dùng khi mở phiên là 0.1.
- RuntimeCount vẫn bắt đầu từ 0.
- Hồ sơ phải đánh dấu đã clamp, không mô tả cấu hình gốc là hợp lệ.

Nếu tiêu chí sản phẩm thật yêu cầu từ chối thay vì clamp, thay hợp đồng cùng thông báo và ca test. Không tự áp mốc 20 cm hoặc 0.1 giây cho mọi Actor trong dự án.

## 9. Bằng chứng đủ dùng để nghiệm thu

### 9.1. Ba nhóm dữ liệu không được trộn

| Nhóm | Nội dung cần có | Không được suy ra |
|---|---|---|
| Cấu hình đã lưu | Class, map, tên instance, thông số, Transform | Timer đã chạy đúng |
| Preview | Hình học và nhãn suy ra từ cấu hình, sau sửa và mở lại | BeginPlay đã xảy ra |
| Runtime | Danh tính World/object, phiên, sự kiện, count, interval, lệnh dừng | Bản đóng gói đã đạt hoặc dữ liệu đã được save |

Đừng dùng screenshot Preview 120 cm để nghiệm thu bộ đếm; cũng đừng dùng log count tăng để chứng minh asset đã lưu đúng.

### 9.2. Ma trận ca kiểm tra

| Mã | Thao tác chính | Điều kiện chấp nhận | Trạng thái ban đầu |
|---|---|---|---|
| EC-01 | Dựng class theo đúng một nhánh | Có đúng ba Component theo hierarchy, không thêm bộ trùng | NOT RUN |
| EC-02 | A: 120 → 160 → 120 | Scale Z: 1.2 → 1.6 → 1.2; tâm Z: 60 → 80 → 60 | NOT RUN |
| EC-03 | Compile, lưu và mở lại | A/B vẫn đúng đầu vào và hình thức đích, không có offset tích lũy | NOT RUN |
| EC-04 | Mở PIE mới | Mỗi runtime instance mở phiên count 0 với tên riêng | NOT RUN |
| EC-05 | Quan sát ADVANCE | Chỉ sự kiện được chấp nhận tăng count đúng một | NOT RUN |
| EC-06 | Gọi Start khi đang chạy | START_IGNORED, không reset, không thêm timer | NOT RUN |
| EC-07 | Stop hai lần rồi Start | Dừng có thể lặp, phiên mới reset và có một timer | NOT RUN |
| EC-08 | Spawn Cedar qua pin | Construction/runtime nhận dữ liệu Cedar đúng, Return Value được kiểm | NOT RUN |
| EC-09 | H = -10, interval = 0 trên lượt riêng | Clamp được ghi nhận, không che đầu vào gốc | NOT RUN |
| EC-10 | Dừng PIE, chạy mới | Không giữ count của phiên cũ làm giá trị khởi đầu mới | NOT RUN |

Chỉ đổi một hàng sang PASS khi có bằng chứng cho chính hàng đó. Nếu C++ chưa build được nhưng nhánh Blueprint đã làm đúng, ghi rõ nhánh nào được thực hiện; không đánh PASS cho cả hai.

### 9.3. Lý do các lựa chọn thiết kế

1. **Bộ Component cố định:** không tạo thêm bộ phận mỗi lần preview. Nhờ vậy, lỗi số lượng đối tượng không bị trộn với lỗi tính hình học.
2. **Gán tuyệt đối từ cấu hình:** có thể kiểm bằng số và phục hồi về cùng mốc, thay vì dựa vào lịch sử kéo hoặc số lần graph được gọi.
3. **Một nơi tăng bộ đếm:** refresh text và construction không thay RuntimeCount; mọi lần tăng đều có tên sự kiện để đối chiếu.
4. **Một timer handle cho từng instance:** StopDisplay nhắm đúng công việc, còn A và B đóng vai trò đối chứng cho việc chia sẻ trạng thái ngoài ý muốn.
5. **Tên và chiều cao truyền trước construction ở lượt spawn:** kiểm được lỗi “bề ngoài sửa lại sau nhưng dữ liệu mở phiên đã sai”, không chỉ chụp ảnh cuối.
6. **NOT RUN là trạng thái hợp lệ:** tránh biến một recipe và phép tính trên giấy thành bằng chứng thử nghiệm engine.

### 9.4. Phiếu bàn giao mẫu và cổng chốt kết quả

Bộ đầu ra gồm Blueprint hoặc class nền đã chọn, Level đã lưu, bảng cấu hình A/B, bằng chứng cho EC-01 tới EC-10 và trace theo World/object/phiên. Phiếu dưới đây **đã điền kết quả đích tính từ đề**, không phải log hay kết quả đo; nhánh tham chiếu là Blueprint thuần. Nếu thực hành nhánh C++, ghi class cha và kết quả build thực tế riêng, không đổi nhãn phiếu để nhận là đã thử cả hai.

```json
{
  "case": "ExhibitClock",
  "referenceBranch": "BlueprintOnly",
  "levelPackage": "/Game/ExhibitClock/L_ExhibitClock",
  "blueprintPackage": "/Game/ExhibitClock/BP_ExhibitClock",
  "expected": {
    "previewA": {"heightCm": 120, "meshScaleZ": 1.2, "meshRelativeZ": 60, "labelRelativeZ": 140},
    "previewB": {"heightCm": 180, "meshScaleZ": 1.8, "meshRelativeZ": 90, "labelRelativeZ": 200},
    "spawnCedar": {"heightCm": 160, "meshScaleZ": 1.6, "meshRelativeZ": 80, "labelRelativeZ": 180, "intervalSeconds": 0.5},
    "independentClamp": {"inputHeightCm": -10, "inputIntervalSeconds": 0, "effectiveHeightCm": 20, "effectiveIntervalSeconds": 0.1},
    "acceptedStartCount": 0,
    "rejectedStartResetsCount": false
  },
  "observed": null,
  "executionStatus": "NOT RUN",
  "releaseDecision": "WAIT_FOR_EVIDENCE"
}
```

Đối chiếu phiếu bằng các cổng sau; mỗi cổng tham chiếu các hàng EC có sẵn, không mở thêm một chuỗi thử cộng dồn:

| Given: mốc trước lượt | When: tác vụ cần kiểm | Then: đầu ra để chốt |
|---|---|---|
| Đúng một nhánh class và mốc A/B đã lưu | Dựng class, đổi A 120 → 160 → 120 rồi Compile, lưu và mở lại | EC-01 tới EC-03 xác nhận ba Component, A trở lại 1.2/60/140, B vẫn 1.8/90/200; không lấy số lần constructor hay construction làm điều kiện đạt |
| PIE mới từ cùng Level, trace có danh tính riêng | Bắt đầu phiên và quan sát callback | EC-04/05 có START count 0 và mỗi ADVANCE được chấp nhận tăng một; không đòi thứ tự A/B cố định hoặc quy đổi count sang giây thực |
| A đang chạy, B làm đối chứng, các lượt R1/R2 tách riêng | Gọi Start lặp ở R1; Stop hai lần rồi Start ở R2 | EC-06/07 cho thấy nhánh từ chối không reset, stop không tăng, start mới reset về 0; B không bị gọi dừng theo A |
| Lượt spawn độc lập có các pin Cedar đã nối | Spawn và đọc Return Value, cấu hình cùng START của đúng object | EC-08 đối chiếu tên Cedar, hình học 1.6/80/180, interval 0.5 và count đầu 0; tên sửa sau spawn không thay chứng cứ khởi tạo |
| Lượt clamp độc lập và lần PIE mới được ghi tách | Dùng -10/0 theo mục 8.4; dừng rồi mở phiên mới theo EC-10 | EC-09 giữ cả đầu vào và giá trị hiệu lực 20/0.1; EC-10 không dùng count cũ làm đầu phiên; không suy ra kết quả bản đóng gói |

Nếu mesh không đúng kích thước/pivot giả định, class có Component trùng, Return Value không hợp lệ hoặc thiếu trace danh tính, dừng ở cổng tương ứng. Ghi **FAIL** khi đầu ra thực tế trái điều kiện; ghi **BLOCKED** khi chưa thể kiểm do điều kiện môi trường hoặc đầu vào; giữ **NOT RUN** khi chưa chạy. Không đổi expected để khớp ảnh, không bấm giữ thay đổi mô phỏng để che mốc sai và không đánh PASS chỉ từ JSON này. Sau khi sửa một nguyên nhân, quay lại đúng mốc của lượt đó rồi lấy bằng chứng mới.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả có thể có | Cách sửa và kiểm lại |
|---|---|---|
| Tìm PlayerController trong constructor để lấy dữ liệu phiên | Đang tạo mặc định hoặc chưa có ngữ cảnh gameplay cần thiết; logic phụ thuộc một đối tượng chưa sẵn sàng | Giữ constructor ở cấu trúc/default, chuyển phụ thuộc runtime sang điểm khởi tạo rõ ràng; xác minh điều kiện sẵn sàng riêng |
| Kéo Actor làm bệ cao dần hoặc nhãn trôi xa | Construction dùng Add Offset từ trạng thái cũ; kết quả tích lũy theo số lần dựng lại | Tính giá trị đích từ đầu vào, dùng Set Relative Transform phù hợp; thử 120 → 160 → 120 |
| Compile Blueprint tạo nhiều bản mesh | Đang tạo thêm Component hoặc Actor thay vì cấu hình bộ phận có sẵn | Dùng đúng hierarchy cố định; kiểm danh sách Component/Actor trước và sau Compile, không chỉ nhìn ảnh chồng lên nhau |
| Nhãn Run tăng trong lúc chỉ sửa preview | Construction chạm timer hoặc bộ đếm phiên | Tách ApplyPreview khỏi Start/Advance; tìm toàn bộ nơi Set RuntimeCount và Set Timer |
| Chạy PIE bị tăng quá nhanh sau mỗi lần gọi Start | Nhiều đường mở timer hoặc nhiều handle không được kiểm soát | Đọc guard, Return Value và owner của timer; một lời gọi Start khi đã chạy phải bị từ chối |
| Refresh giao diện hai lần làm count tăng hai | Function hiển thị có thao tác cập nhật trạng thái | Chuyển phép tăng về AdvanceDisplay, giữ ApplyRuntimeDisplay chỉ đọc count và đặt text |
| Actor spawn hiện tên mặc định lúc START rồi mới đổi | Set tên sau Return Value, trong khi khởi tạo đã đọc giá trị cũ | Truyền pin Expose on Spawn hoặc thiết kế deferred spawn đúng hoàn tất; xem trace START chứ không chỉ ảnh cuối |
| Đổi mặc định class nhưng một Actor cũ vẫn khác | Instance có override đã lưu hoặc đang xem sai đối tượng | Đối chiếu class default, instance và mốc đã lưu; không reset tất cả dữ liệu dự án để chữa một giá trị |
| Không có callback sau khi đặt interval 0 | Đầu vào không đáp ứng hợp đồng timer hoặc nối sai delegate/handle | Kiểm EffectiveRunInterval dương, dây event và handle; không coi giá trị 0 là “mỗi frame” |
| Dừng rồi vẫn thấy một đường khác tăng count | Một luồng chưa bị hủy, event bị gọi trực tiếp hoặc đang đọc log instance khác | Tìm tất cả caller của AdvanceDisplay và đọc object identity; Stop cần đặt cờ trước khi hủy |
| A dừng thì B cũng ngừng hoặc reset | Dùng nhầm reference, biến chung hay handle của bên khác | Kiểm ref A ở Level Blueprint, biến member của từng Actor và trace cả hai bên |
| Cho rằng thứ tự BeginPlay giữa A/B là cố định | Kết quả một lượt bị nâng thành quy tắc toàn dự án | Thiết kế phụ thuộc bằng giao thức sẵn sàng hoặc tham chiếu hợp lệ; không nối luật vào thứ tự quan sát tình cờ |
| Một giây wall clock không luôn tương ứng một count | Count là callback trong World, không phải đồng hồ thực, có pause/hitch | Giữ đúng ý nghĩa bộ đếm; nếu cần elapsed time, chọn cơ chế thời gian cùng kiểm thử riêng |
| Dừng PIE xong Preview còn sai | Đang giữ thay đổi mô phỏng, sửa sai bản Editor hoặc dữ liệu cấu hình chưa lưu | Không dùng Keep Simulation Changes trong ca này; kiểm lại mốc và mở đúng Level trên bản thử |
| Hình học sai dù Scale đúng bảng | Mesh nguồn không 100 cm, pivot lệch hoặc Actor Scale/attachment khác giả định | Đo mesh, kiểm parent và Actor Transform; tính lại thay vì kéo sửa tay để hợp ảnh |
| Mất toàn bộ chữ nhưng trace vẫn đúng | Nhìn mặt sau Text Render, chữ bị che hoặc chưa gán đúng Component | Kiểm Label reference, vị trí, hướng và kích thước; tách lỗi hiển thị khỏi lỗi vòng đời |

Không dùng Clear All Timers của nhiều đối tượng hoặc xóa node hàng loạt trước khi xác định owner. Biện pháp rộng dễ che triệu chứng bằng cách làm hỏng cả đối chứng.

## 11. Bài thực hành

Các bài dưới đây có dữ kiện riêng, không cộng dồn trạng thái từ bài trước. Không cần chạy engine để giải phần tính và phân loại; nếu thực hiện, ghi riêng kết quả chạy thật.

### Bài 1. Đặt sáu trách nhiệm vào đúng nơi

Một bảng bảo tàng có các yêu cầu:

- Tạo hai Component có tên ổn định là PanelRoot và Label.
- Đổi chiều cao nhãn từ biến HeightCm do designer nhập.
- Mở một timer nhấp nháy trong phiên chơi.
- Cập nhật text từ Count nhưng không đổi Count.
- Tăng Count khi timer callback được chấp nhận.
- Dừng timer khi Actor rời gameplay.

Phân mỗi yêu cầu vào constructor/default structure, construction/configuration hoặc runtime. Chỉ ra function nào có thể được cả preview lẫn runtime gọi chung nếu không lẫn trạng thái, và một việc tuyệt đối không nên đem vào Construction Script của thiết kế này.

### Bài 2. Tìm lỗi tích lũy bằng số

Mesh nguồn là Cube 100 cm, pivot tâm, không parent, Actor Scale bằng 1. HeightCm = 200. Graph cũ mỗi lần construction:

```text
Set Relative Scale Z = HeightCm / 100
Add Local Offset Z = HeightCm / 2
```

Relative Z của mesh ban đầu bằng 0. Sau ba lượt graph cùng đầu vào, Relative Z và đáy mesh là bao nhiêu? Viết công thức sửa để sau bao nhiêu lượt cũng có đáy Z = 0.

### Bài 3. Đọc trace và giới hạn kết luận

Dữ kiện giả lập của cùng một runtime object A:

```text
START count=0
ADVANCE count=1
ADVANCE count=2
START_IGNORED count=2
ADVANCE count=3
STOP count=3
STOP count=3
START count=0
ADVANCE count=1
```

Trả lời:

1. Có bao nhiêu phiên được chấp nhận mở theo hợp đồng?
2. Lời gọi Start bị từ chối có reset không?
3. Hai dòng STOP có đủ chứng minh có hai timer không?
4. Trace này có chứng minh chính xác bao nhiêu giây wall clock đã trôi không?
5. Cần thêm bằng chứng gì để kết luận instance B không bị ảnh hưởng?

### Bài 4. Chọn dữ liệu spawn và tính hình thức

Blueprint dùng công thức của ExhibitClock, Cube 100 cm, Actor không parent, Scale 1. Cần spawn tên Elm, HeightCm = 150, RunIntervalSeconds = 0.75 trong World đang chơi.

Một người đề xuất SpawnActor trước, rồi Set ba biến trên Return Value. Hãy sửa tuyến truyền cấu hình của bàn thử, tính Scale Z, Relative Z của StandMesh và Relative Z của Label. Nêu hai bằng chứng cần đọc ngoài ảnh nhãn cuối.

### Bài 5. Chẩn đoán hai instance bằng một thay đổi

A có interval 1; B có interval 2. Cả hai bắt đầu count 0. Bạn gọi StopDisplay trên A, nhưng log sau đó cho thấy B dừng và A vẫn ADVANCE. Bạn chưa biết caller dùng reference gì.

Đề xuất một trình tự tối đa sáu bước để tìm lỗi mà không thay cả timer và construction cùng lúc. Ghi một giả thuyết mạnh từ triệu chứng, một giả thuyết chưa đủ bằng chứng và điều kiện để đánh PASS sau sửa.

### Bài 6. Tách preview khỏi một nghiệp vụ không thể lặp tùy ý

Một Blueprint trưng bày đang có Construction Script:

```text
ApplyPreview
    → Create item in persistent inventory
    → Save game
```

Người viết nói “tôi chỉ đặt bảng một lần nên không sao”. Hãy giải thích hai rủi ro, nêu ranh giới đúng giữa hiển thị và nghiệp vụ, rồi viết một tiêu chí kiểm tra việc sửa mà không yêu cầu thực hiện tạo vật phẩm hoặc ghi save thật trên dữ liệu người chơi.

## 12. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho sáu bài tập</summary>

**Bài 1.**

- PanelRoot và Label là cấu trúc mặc định: tạo bằng default subobject ở constructor native hoặc Components list của Blueprint, chọn một nơi sở hữu.
- Đặt vị trí nhãn từ HeightCm thuộc configuration để preview được dựng lại.
- Mở timer, tăng Count và dừng timer thuộc runtime.
- Function đặt text có thể tái sử dụng nếu nó nhận rõ dữ liệu cần hiển thị và không tự bắt đầu timer hoặc tăng bộ đếm. Trong ExhibitClock, tách hai function giúp người mới nhìn thấy nguồn dữ liệu khác nhau; không bắt buộc phải copy cùng phép format ở mọi hệ thống.
- Ghi save hoặc tạo vật phẩm nghiệp vụ không thuộc Construction Script. Số lần thao tác preview không phải lệnh của người chơi.

**Bài 2.**

Scale Z = 2, chiều cao = 200 và nửa chiều cao = 100. Ba lần Add tạo Relative Z lần lượt 100, 200, 300. Sau lượt thứ ba, đáy = 300 − 100 = 200 cm, không còn nằm trên mặt Z = 0.

Sửa bằng Set Relative Location Z = HeightCm / 2 = 100, giữ X/Y theo hợp đồng đã định. Sau mỗi lượt tâm vẫn 100, đáy 0. Cần kiểm cả Actor/parent transform vì công thức chỉ dùng trong giả định bài.

**Bài 3.**

1. Hai phiên được chấp nhận: hai dòng START không phải START_IGNORED.
2. Không; trace từ count 2 đi tiếp tới 3.
3. Không. Stop là thao tác có thể gọi lại; số lần log STOP không tự bằng số timer. Cần xem handle/caller và chuỗi callback.
4. Không. Không có timestamp, pause hoặc dữ liệu thời gian đủ để suy ra số giây thực.
5. Cần trace danh tính B trước/sau, thông số riêng và hành vi sau khi A dừng; không lấy sự im lặng do filter log làm bằng chứng B đã ngừng.

**Bài 4.**

Bật Instance Editable và Expose on Spawn cho các cấu hình phù hợp của Blueprint, Compile, truyền Elm/150/0.75 vào node SpawnActor đúng class. Kiểm Return Value, không dùng Set sau node để giả định các giá trị đã có trong construction.

Scale Z = 1.5. Tâm mesh Relative Z = 75. Label Relative Z = 170. Hai bằng chứng ngoài ảnh: dữ liệu trong START của đúng runtime object và bộ thông số/transform sau tạo. Có thể kiểm thêm EffectiveRunInterval, callback riêng và sự không có timer thứ hai.

**Bài 5.**

Một trình tự hợp lý:

1. Giữ mốc class/config và lấy trace có object path của cả A/B.
2. Xác nhận reference tại caller StopDisplay bằng danh tính cụ thể, không chỉ nhãn một biến tên A.
3. Theo dõi StopDisplay đã chạy trên object nào và handle thuộc member nào.
4. Tìm tất cả caller của AdvanceDisplay và StartDisplay để loại đường cập nhật thứ hai.
5. Sửa một lỗi đã có bằng chứng, chạy lại từ cùng mốc.
6. Xác nhận A không nhận callback được chấp nhận sau stop, B vẫn chạy theo phiên của B và restart A tạo đúng một phiên mới.

Giả thuyết mạnh là caller hoặc reference đang nhắm B. Chưa đủ bằng chứng để kết luận engine chia sẻ timer handle cho các instance. PASS cần cả phía dừng đúng và đối chứng không bị tác động, không chỉ một dòng STOP đẹp.

**Bài 6.**

Rủi ro thứ nhất là dựng lại preview có thể lặp side effect, nên tạo thêm vật phẩm ngoài ý định. Rủi ro thứ hai là việc sửa cảnh/Compile có thể ghi trạng thái bền vững không thuộc một phiên chơi được xác nhận; Undo hình thức không đồng nghĩa rollback dữ liệu ngoài nó.

Construction chỉ cấu hình hình thức từ dữ liệu. Nghiệp vụ cần một lệnh runtime có danh tính, điều kiện chấp nhận và cơ chế bảo vệ riêng, không nối từ preview. Bài này không thiết kế dịch vụ kho đồ.

Tiêu chí kiểm tra an toàn: trên bản thử không nối kho/save thật, thay điểm gọi nghiệp vụ bằng stub chỉ ghi “would request”. Thực hiện nhiều lần preview/Compile và xác nhận stub không hề được gọi; chỉ một lệnh thử runtime có chủ đích mới tới stub. Sau đó việc tích hợp dữ liệu thật cần kiểm thử riêng, không đánh PASS từ stub cho toàn bộ nghiệp vụ.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao log constructor không đủ để đếm số Actor gameplay đang hoạt động?
2. Một Construction Script có thể tham gia ngữ cảnh tạo Actor runtime hay không, và điều đó có biến nó thành nơi chạy timer không?
3. Gán transform từ đầu vào khác Add Offset như thế nào khi graph được thực hiện lại?
4. RuntimeCount của bài đo elapsed time hay đo callback được chấp nhận?
5. Vì sao Set biến sau Return Value của SpawnActor không tương đương với cấu hình sẵn trước construction?
6. Vì sao StopDisplay còn cần thiết khi timer gắn với Actor có cơ chế tự hủy trong một số tình huống?
7. Một instance cũ không nhận giá trị default mới có đủ chứng minh constructor sai không?
8. Sau khi thử PIE, bằng chứng nào còn thiếu trước khi nói bản đóng gói đã đúng?

<details>
<summary>Gợi ý cho tám câu tự kiểm tra</summary>

1. Constructor liên quan mặc định/CDO và nhiều ngữ cảnh tạo đối tượng. Cần World, danh tính instance và trạng thái runtime, không cộng mọi dòng log trong tiến trình.
2. Có ngữ cảnh construction cho Actor spawn trong gameplay. Trách nhiệm vẫn là thiết lập từ dữ liệu; timer và cập nhật theo thời gian cần chủ sở hữu runtime riêng.
3. Gán về một giá trị đích giữ kết quả hội tụ với cùng đầu vào. Add dùng trạng thái cũ nên có thể làm sai lệch tích lũy sau mỗi lần.
4. Nó đếm callback AdvanceDisplay đi qua guard. Muốn đo thời gian phải định nghĩa nguồn thời gian, pause và quy tắc cập nhật riêng.
5. Spawn bình thường có thể đã thực hiện construction và BeginPlay trước khi caller tiếp tục. Muốn dữ liệu được dùng ở những bước ấy phải truyền ở thời điểm phù hợp.
6. Có lúc chỉ dừng hành vi nhưng Actor vẫn sống; một handle rõ và cờ trạng thái giúp dừng có thể lặp, kiểm được owner và không đợi tới GC.
7. Không. Có thể là override đã lưu hoặc đang xem sai instance. Đọc class, instance và dữ liệu đã serialize trước khi kết luận.
8. Chưa có bằng chứng cook/map inclusion, chạy đúng target/config và hành vi ở môi trường đóng gói. PIE chỉ là một nhóm bằng chứng trong phạm vi của nó.

</details>

## 14. Checklist nghiệm thu

- [ ] Chọn đúng một nhánh tạo bộ Component, không có mesh hoặc nhãn trùng.
- [ ] Constructor native chỉ đặt default và cấu trúc, không truy dữ liệu người chơi hoặc mở timer phiên.
- [ ] Construction Script chỉ gọi cấu hình từ dữ liệu; không tạo phần thưởng, ghi save hoặc đăng ký hành vi lặp.
- [ ] ApplyPreview đặt transform tuyệt đối và trả lại đúng mốc sau 120 → 160 → 120.
- [ ] Xác nhận giả định kích thước mesh, pivot, Actor Scale và quan hệ parent trước khi dùng công thức.
- [ ] RuntimeCount chỉ được tăng ở AdvanceDisplay trong bàn thử.
- [ ] ApplyRuntimeDisplay chỉ biểu diễn, gọi lại không thay count.
- [ ] StartDisplay khi đã chạy không reset và không thêm timer.
- [ ] StopDisplay hủy đúng handle của instance, có thể được gọi lại mà không mở công việc mới.
- [ ] Hai instance có trace riêng; dừng A không làm B mất phiên.
- [ ] Spawn truyền cấu hình trước khi nơi khởi tạo cần nó và kiểm Return Value.
- [ ] Lưu/mở lại, preview, PIE và packaged verification được ghi thành các nhóm bằng chứng riêng.
- [ ] Phiếu kết quả giữ FAIL/BLOCKED/NOT RUN đúng thực tế, không tự nâng recipe thành kết quả đã chạy.

## 15. Kết luận

Constructor trả lời “class này có nền mặc định và cấu trúc gì”. Construction Script trả lời “với cấu hình hiện tại, instance nên có hình thức ban đầu thế nào”. Runtime trả lời “khi phiên đã bắt đầu, sự kiện nào được phép đổi trạng thái và ai dừng chúng”.

ExhibitClock dùng một bệ, một nhãn và một timer để làm ranh giới ấy nhìn thấy được. Giá trị của thiết kế không nằm ở việc nhớ một thứ tự log tuyệt đối, mà ở khả năng dựng lại preview không tích lũy, mở một phiên không nhân timer và kết thúc hành vi mà không chờ đối tượng biến mất khỏi bộ nhớ.

## Tài liệu tham khảo

Các đường dẫn chính bên dưới chọn Unreal Engine 5.6. Kiểm lại phiên bản hiển thị khi tra cứu, đặc biệt nếu dự án dùng engine khác. Các recipe, tên asset, phép tính và mã kiểm tra ExhibitClock là ví dụ học tập của bài, không phải fixture do Epic cung cấp.

- [Objects](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6): CDO, constructor, default subobject và phạm vi khởi tạo.
- [Construction Script](https://dev.epicgames.com/documentation/en-us/unreal-engine/construction-script-in-unreal-engine?application_version=5.6): graph cấu hình của Blueprint Class.
- [Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): các tuyến load, PIE, spawn, deferred spawn và kết thúc gameplay.
- [Blueprints Visual Scripting Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-blueprints-visual-scripting-in-unreal-engine?application_version=5.6): class, instance, graph thiết kế và graph sự kiện.
- [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): thuộc tính, chỉnh theo instance và đầu vào khi spawn.
- [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): timer manager, handle, thiết lập và hủy timer.
- [Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/events-in-unreal-engine?application_version=5.6): sự kiện và tuyến thực thi trong Blueprint.
- [Actor Ticking](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): cập nhật Actor và lựa chọn không dùng Tick.
- [Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): mặc định, serialization và giá trị riêng của instance.
