# Vai trò của Unreal Build Tool, Unreal Header Tool và tệp generated.h

> **Trọng tâm bài học:** Phân biệt UBT điều phối bản dựng, UHT sinh mã hỗ trợ reflection, compiler dịch C++ và linker kết nối các ký hiệu. **Nguyên tắc cốt lõi:** Khi gặp lỗi liên quan đến `generated.h`, truy nguyên công đoạn thất bại từ đúng source và target; sửa khai báo hoặc cấu hình có bằng chứng, không tự viết tệp sinh mã để làm hết gạch đỏ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích trách nhiệm khác nhau của Unreal Build Tool (UBT), Unreal Header Tool (UHT), compiler và linker.
- Đặt đúng `*.generated.h` trong header của một lớp phản chiếu, đồng thời phân biệt quy tắc này với quy tắc include trong `.cpp`.
- Tạo một Actor C++ nhỏ có dữ liệu được phản chiếu, một hàm gọi được từ Blueprint và một biến nội bộ thuần C++.
- Phân loại lỗi build bằng bằng chứng của đúng công đoạn, không suy từ dòng cuối cùng hoặc màu của IDE.
- Lập một ca kiểm thử có đầu vào, kết quả dự kiến, bằng chứng thực tế và cách khôi phục rõ ràng.

## 1. Phạm vi và cách đọc bằng chứng

Bài dùng một dự án thực hành riêng tên **UHTGallery**, với module C++ chính cũng tên **UHTGallery**. Mốc tài liệu là **Unreal Engine 5.6**. Ca build minh họa chọn **Development Editor, Win64**, trên một máy có toolchain được phiên bản Engine đó hỗ trợ. Tên cấu hình trong IDE có thể trình bày khác nhau; hãy ghi cả target, platform và configuration thay vì chỉ ghi “Development”.

Đây là bài giải thích và thiết kế thực hành. **Các đoạn mã trong bài chưa được build hoặc chạy bằng Unreal Engine trong quá trình biên soạn.** Những bảng hành vi đều là kết quả dự kiến suy ra từ mã. Không có thời gian build, ảnh Editor hay log thành công thực đo để đính kèm. Khi tự làm, bạn phải ghi kết quả quan sát vào cột riêng; không đổi nhãn “dự kiến” thành “đã đạt” chỉ vì mã có vẻ hợp lý.

Điều kiện bắt đầu:

1. Có một dự án C++ thử nghiệm độc lập, không chứa tài sản quan trọng.
2. Dự án mẫu chưa sửa đã build được bằng workflow Unreal thông thường.
3. Biết tạo một Actor C++, tạo Blueprint con và đặt Actor vào Level.
4. Có cách lưu lại diff nguồn và log của từng lần thử.
5. Không dùng dự án đang phát triển để cố tình gây lỗi trong các thí nghiệm phía sau.

Bài không hướng dẫn cài toolchain, viết extension cho UHT, sửa Engine, tối ưu build farm hay kiểm chứng bản đóng gói. Một bản build Editor thành công không tự chứng minh target Game hoặc gói phát hành cũng thành công.

**Đầu ra cần bàn giao:** hai tệp C++ của Actor, cấu hình module liên quan, mô tả Level thử, bảng kết quả cho hai instance và hồ sơ phân loại lỗi. Không đưa nội dung tự viết vào `*.generated.h`.

## 2. Bốn vai trò trong một đường build

Khi bấm Build trong một IDE đã tích hợp với dự án Unreal, bạn không chỉ yêu cầu “dịch một tệp C++”. Với các target Unreal thông thường, UBT điều phối quy trình dựa trên target và các quy tắc module. UHT xử lý phần khai báo phục vụ hệ thống UObject/reflection; compiler dịch C++ đầu vào hợp lệ; linker kết nối các phần đã biên dịch thành sản phẩm nhị phân.

| Thành phần | Câu hỏi chính nó giải quyết | Đầu vào tiêu biểu | Không nên giao nhầm cho nó |
| --- | --- | --- | --- |
| UBT | Phải build target nào, gồm module nào và với phụ thuộc nào? | Target, platform, configuration, quy tắc module | Tự viết thân hàm gameplay đúng nghiệp vụ |
| UHT | Phần khai báo phản chiếu cần mã hỗ trợ nào? | Các header được lựa chọn cho bước reflection | Chấp nhận mọi mẫu cú pháp C++ trong khai báo phản chiếu |
| Compiler | Mã C++ sau tiền xử lý có hợp lệ và dịch được không? | Nguồn C++, các header, mã hỗ trợ được sinh | Chứng minh trò chơi vận hành đúng ý thiết kế |
| Linker | Các ký hiệu cần dùng có định nghĩa phù hợp trong đầu vào liên kết không? | Kết quả biên dịch và thư viện/module liên quan | Tự tạo định nghĩa cho một hàm bạn mới khai báo |

Epic mô tả UBT là công cụ quản lý việc build theo cấu hình và module; solution của IDE không phải nguồn quyết định độc lập cho bản dựng Unreal. Vì vậy, thêm một mục vào cây hiển thị của IDE chưa đủ để khai báo một dependency module. [Unreal Build Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine?application_version=5.6)

Luồng khái niệm:

```mermaid
flowchart TD
    A["Chọn project và target"] --> B["UBT đọc quy tắc build"]
    B --> C{"Quy tắc và dependency hợp lệ?"}
    C -- Không --> X["Giữ log lỗi cấu hình"]
    C -- Có --> D["Xác định công việc cần thực hiện"]
    D --> E{"Cần xử lý reflection?"}
    E -- Có --> F["UHT phân tích khai báo"]
    F --> G{"Khai báo hợp lệ?"}
    G -- Không --> Y["Sửa nguồn khai báo"]
    G -- Có --> H["Sinh hoặc cập nhật mã hỗ trợ"]
    E -- Không hoặc đã cập nhật --> I["Biên dịch phần cần thiết"]
    H --> I
    I --> J{"Biên dịch thành công?"}
    J -- Không --> Z["Sửa lỗi C++ có bằng chứng"]
    J -- Có --> K["Liên kết sản phẩm target"]
    K --> L{"Liên kết thành công?"}
    L -- Không --> M["Kiểm tra định nghĩa và liên kết"]
    L -- Có --> N["Kiểm thử sản phẩm đúng target"]
```

Sơ đồ thể hiện quan hệ trách nhiệm, không phải lời hứa rằng mọi lần bấm Build đều chạy đầy đủ từng công đoạn. Incremental build có thể bỏ qua công việc đã cập nhật; công việc độc lập cũng có thể chạy song song. Không dùng thứ tự các dòng log xen kẽ để suy ra rằng linker luôn chờ mọi dòng thông báo khác xuất hiện.

UHT nằm trong quy trình build do UBT gọi, trước bước dịch C++ cần mã reflection. Với phát triển gameplay thông thường, bạn không cần tự chạy UHT hay tạo manifest thủ công. [Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6)

### 2.1. Ba phát biểu phải tránh

- “UHT chính là compiler C++ của Unreal”: sai về vai trò. Hợp lệ với parser reflection không đồng nghĩa dịch và liên kết C++ thành công.
- “Có `generated.h` là build đã xong”: sai về bằng chứng. Tệp trung gian có thể tồn tại từ lần trước; compiler hoặc linker vẫn có thể thất bại.
- “Build xanh thì Blueprint và gameplay chắc chắn đúng”: sai về tiêu chí. Node có thể không được gọi, instance có thể tham chiếu nhầm, hoặc điều kiện nghiệp vụ vẫn sai.

## 3. Nguồn nào do bạn sở hữu, nguồn nào do công cụ tạo?

Trong dự án thực hành, cây tệp liên quan có dạng:

```text
UHTGallery/
  UHTGallery.uproject
  Source/
    UHTGallery.Target.cs
    UHTGalleryEditor.Target.cs
    UHTGallery/
      UHTGallery.Build.cs
      UHTGallery.cpp
      Public/
        BuildPlaqueActor.h
      Private/
        BuildPlaqueActor.cpp
```

Cây này chỉ tập trung vào phần dùng trong bài, không phải danh sách đầy đủ của một dự án. Tệp đăng ký module chính và các Target có sẵn từ dự án mẫu được giữ nguyên. Nếu công cụ tạo lớp đặt header và source ở vị trí khác, trước hết đối chiếu module và include tương ứng; không di chuyển hàng loạt tệp chỉ để làm cây giống hình minh họa.

| Nhóm | Bạn chủ động chỉnh sửa? | Vai trò trong bài |
| --- | --- | --- |
| `BuildPlaqueActor.h` | Có | Khai báo lớp, hàm, thuộc tính và hợp đồng reflection |
| `BuildPlaqueActor.cpp` | Có | Thân hàm, điều kiện thay đổi trạng thái, tạo component |
| `UHTGallery.Build.cs` | Có, có kiểm soát | Quy tắc module và dependency |
| Các `*.Target.cs` hiện có | Không cần sửa cho ca này | Giữ lựa chọn target sẵn có của dự án mẫu |
| `BuildPlaqueActor.generated.h` | Không viết tay | Đầu ra hỗ trợ reflection được công cụ quản lý |
| Mã hỗ trợ khác do bước sinh mã tạo | Không viết tay | Tham gia chuỗi build theo Engine |
| Sản phẩm trung gian, nhị phân | Không sửa để “vá” nguồn | Dùng làm bằng chứng khi cần điều tra |

Đường dẫn và tổ chức đầu ra sinh mã tùy phiên bản/target; không lấy số lượng tệp làm tiêu chí đúng. Nếu đọc generated header, coi đó là **quan sát đầu ra**, không phải điểm mở rộng. Một thay đổi viết tay ở đó có thể bị lần sinh mã tiếp theo thay thế, đồng thời khiến lỗi thật ở nguồn bị che khuất.

### 3.1. Module, API macro và quyền truy cập

Dependency trong `.Build.cs`, API macro, quyền `public/private` của C++ và quyền Blueprint là các trục khác nhau. API macro không tự thêm dependency; thư mục `Public` không biến thành viên `private` thành `public`.

Phân biệt dependency cần cho header công khai với dependency chỉ dùng trong phần triển khai. Đọc đúng rules thay vì thêm include path tùy ý. [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6)

`UHTGALLERY_API` tham gia xuất/nhập ký hiệu trong build modular; ở build monolithic ý nghĩa tiền xử lý khác. Dùng macro đúng module thực hành, không mong UHT sửa tên thay bạn. [Module API Specifiers](https://dev.epicgames.com/documentation/en-us/unreal-engine/module-api-specifiers-in-unreal-engine?application_version=5.6)

## 4. Quy tắc quan trọng nhất của generated.h

Header có khai báo reflected class trong bài phải có:

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/ObjectPtr.h"
#include "BuildPlaqueActor.generated.h"

class USceneComponent;
```

Dòng `#include "BuildPlaqueActor.generated.h"` là **dòng include cuối cùng trong header này**. Nó không có nghĩa “dòng cuối cùng của cả tệp”. Forward declaration và khai báo lớp vẫn nằm phía sau. Có thể đối chiếu bố trí header và lưu ý generated include trong [Components and Collision](https://dev.epicgames.com/documentation/en-us/unreal-engine/quick-start-guide-to-components-and-collision-in-unreal-engine-cpp?application_version=5.6); không áp quy tắc cuối nhóm include của header sang `.cpp`.

Tên generated header khớp với tên header nguồn `BuildPlaqueActor.h`, không khớp theo tên lớp có tiền tố `A`. Khi đổi tên tệp nguồn, phải rà soát cả include này, các include tham chiếu tới tệp và các vị trí dùng liên quan.

Quy tắc bố trí generated header cùng các macro lớp là một phần của cấu trúc UObject được Epic mô tả. `GENERATED_BODY()` cung cấp điểm tích hợp cho mã do công cụ tạo; không phải chỗ bạn thay bằng một bản chép từ lần build trước. [Objects](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6)

### 4.1. Hai thứ tự include không được nhầm

Trong **header**:

```cpp
#include "GameFramework/Actor.h"
#include "BuildPlaqueActor.generated.h"
// Không đặt thêm #include ở phía dưới.
```

Trong **source triển khai**:

```cpp
#include "BuildPlaqueActor.h"
#include "Components/SceneComponent.h"
```

Không include riêng `BuildPlaqueActor.generated.h` vào `.cpp`. Source include header của chính nó, và header đó đã sở hữu hợp đồng reflection của lớp. Quy tắc include header tương ứng trước trong `.cpp` giúp phát hiện header thiếu phụ thuộc trực tiếp, thay vì tình cờ được một include khác che đỡ. [Include What You Use](https://dev.epicgames.com/documentation/en-us/unreal-engine/include-what-you-use-iwyu-for-unreal-engine-programming?application_version=5.6)

### 4.2. Vì sao forward declaration nằm sau generated include vẫn hợp lệ?

Forward declaration `class USceneComponent;` không phải một chỉ thị include. Trong header, ta chỉ cần khai báo tên kiểu để dùng con trỏ tới component. Phần `.cpp` mới include định nghĩa component trước khi gọi API tạo và gắn component.

## 5. Sản phẩm mẫu: bảng số BuildPlaque từ nguồn đến hồ sơ kiểm chứng

Ca mẫu kéo dài xuyên suốt mục 5–10: chốt dữ kiện và bất biến ở mục 5, ghép đủ module/header/source ở mục 6, build và thiết lập Level/graph ở mục 7, thử ngoại lệ độc lập ở mục 8–9, rồi bàn giao expected–observed cùng tiêu chí nghiệm thu ở mục 10. Đây là một sản phẩm đầu-cuối, không phải sáu ví dụ không liên quan.

Sản phẩm là một Actor “bảng số” không có logic Tick. Actor có một số ô từ **1 đến 9**, một bộ đếm thay đổi được chấp nhận và một bộ đếm yêu cầu thuần C++.

### 5.1. Dữ liệu và bất biến

| Tên | Ban đầu trên instance mới | Ý nghĩa |
| --- | --- | --- |
| `SlotNumber` | `1` | Số ô đang được chọn |
| `AcceptedChanges` | `0` | Số yêu cầu thực sự làm đổi số ô |
| `NativeRequestCount` | `0` | Số lần gọi `TrySetSlot`, kể cả yêu cầu bị từ chối |
| `SceneRoot` | Component được constructor tạo | Root có transform để đặt instance trong Level |

Quy tắc của `TrySetSlot(NewSlot)`:

1. Tăng bộ đếm yêu cầu đúng một lần.
2. Nếu `NewSlot` ngoài đoạn đóng `[1, 9]`, trả `false` và giữ nguyên số ô.
3. Nếu `NewSlot` bằng số hiện tại, trả `false` và không tăng bộ đếm thay đổi.
4. Trường hợp còn lại, gán số mới, tăng bộ đếm thay đổi và trả `true`.

Ca này chỉ dùng vài lời gọi hữu hạn trên game thread, không có gọi đồng thời, không replication, không lưu game và không yêu cầu xử lý tràn bộ đếm lâu dài. Đây là fixture học công cụ build, không phải dịch vụ đánh số có tính bền vững.

### 5.2. Điều cần nhìn thấy qua Blueprint

- Có node gọi `Try Set Slot` hoặc tên hiển thị tương đương do Editor trình bày.
- Có cách đọc `SlotNumber` và `AcceptedChanges`.
- Có node getter `Get Native Request Count`.
- Không có thuộc tính phản chiếu độc lập tên `NativeRequestCount` từ trường C++ riêng đó.

Điểm cuối không mâu thuẫn với getter: Blueprint gọi một hàm đã được phản chiếu và nhận kết quả số. Nó không cần nhìn thấy trực tiếp trường mà thân hàm dùng để tính kết quả.

## 6. Mã nguồn hoàn chỉnh của fixture

Các đoạn dưới dành cho **module thực hành UHTGallery mới**, không phải chỉ dẫn ghi đè cấu hình của một module đang có nghiệp vụ. Nếu dùng tên module khác, đổi tên/macro một cách nhất quán và ghi rõ biến thể trong hồ sơ.

### 6.1. Quy tắc module tối thiểu liên quan

Tệp `Source/UHTGallery/UHTGallery.Build.cs`:

```csharp
using UnrealBuildTool;

public class UHTGallery : ModuleRules
{
    public UHTGallery(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine"
            }
        );
    }
}
```

Giữ các thiết lập đặc thù mà dự án mẫu cần nếu chúng tồn tại. Không chép đoạn tối thiểu này đè lên module thật rồi xóa các dependency khác để “đồng nhất bài”.

Trong fixture, header công khai kế thừa `AActor` và công khai kiểu UObject/component liên quan, nên những dependency nền tảng được khai báo ở phía public. Nếu cấu trúc dự án đổi, phải đánh giá lại bề mặt header chứ không máy móc đưa mọi dependency vào public.

### 6.2. Header BuildPlaqueActor.h

Tệp `Source/UHTGallery/Public/BuildPlaqueActor.h`:

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/ObjectPtr.h"
#include "BuildPlaqueActor.generated.h"

class USceneComponent;

UCLASS(Blueprintable)
class UHTGALLERY_API ABuildPlaqueActor : public AActor
{
    GENERATED_BODY()

public:
    ABuildPlaqueActor();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Plaque")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Plaque")
    int32 SlotNumber = 1;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Plaque")
    int32 AcceptedChanges = 0;

    UFUNCTION(BlueprintCallable, Category = "Plaque")
    bool TrySetSlot(int32 NewSlot);

    UFUNCTION(BlueprintPure, Category = "Plaque")
    int32 GetNativeRequestCount() const;

private:
    int32 NativeRequestCount = 0;
};
```

Bảng đọc header:

| Dòng/nhóm khai báo | Vai trò trong fixture | Điều không được suy thêm |
| --- | --- | --- |
| `UCLASS(Blueprintable)` | Khai báo reflected class và ý định tạo Blueprint con | Không thay thân constructor |
| `GENERATED_BODY()` | Điểm tích hợp mã hỗ trợ lớp | Không sinh thuật toán chọn số |
| `UPROPERTY` | Đưa các trường được đánh dấu vào hệ thống thuộc tính tương ứng | Không phản chiếu tất cả các trường lân cận |
| `BlueprintReadOnly` | Cho phép đọc qua Blueprint theo hợp đồng thuộc tính | Không biến biến C++ thành hằng bất biến |
| `BlueprintCallable` | Mở hàm cho lời gọi Blueprint | Không tự gọi hàm ở BeginPlay |
| `BlueprintPure` | Getter không cần luồng thực thi riêng khi dùng trong graph | Không phải nơi cài tác dụng phụ đếm lượt |
| `private: NativeRequestCount` | Trạng thái nội bộ được thân hàm C++ quản lý | Không có node thuộc tính riêng từ khai báo này |

Các lựa chọn `VisibleInstanceOnly` và `BlueprintReadOnly` giải quyết hai khía cạnh khác nhau: bề mặt thuộc tính trong Editor và quyền thao tác ở Blueprint. Không đọc nhầm một specifier thành quyền sửa ở mọi nơi. [Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6)

### 6.3. Source BuildPlaqueActor.cpp

Tệp `Source/UHTGallery/Private/BuildPlaqueActor.cpp`:

```cpp
#include "BuildPlaqueActor.h"
#include "Components/SceneComponent.h"

ABuildPlaqueActor::ABuildPlaqueActor()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot.Get());
}

bool ABuildPlaqueActor::TrySetSlot(int32 NewSlot)
{
    ++NativeRequestCount;

    if (NewSlot < 1 || NewSlot > 9 || NewSlot == SlotNumber)
    {
        return false;
    }

    SlotNumber = NewSlot;
    ++AcceptedChanges;
    return true;
}

int32 ABuildPlaqueActor::GetNativeRequestCount() const
{
    return NativeRequestCount;
}
```

Hàm getter không làm tăng bộ đếm. Nhờ vậy, việc Blueprint đánh giá getter để in kết quả không làm thay đổi ca thử. Bộ đếm yêu cầu tăng ở đúng một nơi: đầu hàm `TrySetSlot`.

Constructor chỉ thiết lập đặc điểm mặc định và component của Actor, không tìm instance khác trong Level. Do đó, ca thử không phụ thuộc “Actor A phải BeginPlay trước Actor B” để có bộ đếm ban đầu.

Hàm được đánh dấu `UFUNCTION` vẫn cần định nghĩa C++ phù hợp trong thiết kế này. Đánh dấu reflection không có nghĩa công cụ suy ra và điền thân hàm còn thiếu. Đây là một hàm native callable thông thường, không phải một khai báo sự kiện dùng hợp đồng triển khai khác. [UFunctions](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6)

### 6.4. Giữ baseline dự án

Nếu fixture của bạn chưa có một module C++ build được, hãy quay lại baseline dự án trước. Đừng dùng đoạn Actor này để che một lỗi thiết lập dự án đã tồn tại từ trước.

## 7. Từ bản build đến một phép thử nhìn thấy được

### 7.1. Lưu dấu baseline trước khi thêm Actor

Ghi lại các trường sau trước lần thay đổi đầu tiên:

```text
Engine: 5.6.x, ghi rõ bản thực tế
Project: UHTGallery
Module: UHTGallery
Target: UHTGalleryEditor
Platform: Win64
Configuration: Development
Editor state during baseline build: closed
Source revision or saved diff: điền giá trị thực tế
Baseline build result: NOT RUN
Evidence location: chưa có
```

Nếu baseline không thành công, dừng việc thêm lỗi có chủ ý. Một ca thí nghiệm không thể phân loại chính xác lỗi mới khi lỗi cũ chưa được cô lập.

Build cho Editor và build cho Game là các lựa chọn target khác nhau. Trong bài này, sản phẩm cần được Editor nạp để thử graph, nên chọn Editor target. Khi kiểm tra một sản phẩm khác, ghi lại lựa chọn thật thay vì suy từ tên solution. [Compiling Game Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/compiling-game-projects-in-unreal-engine-using-cplusplus?application_version=5.6)

### 7.2. Build thay đổi cấu trúc theo một đường dễ quan sát

1. Lưu nguồn và diff.
2. Đóng Editor cho lần baseline thông thường của bài.
3. Chọn đúng project, Editor target, platform và configuration.
4. Build bằng workflow Unreal của dự án, không biên dịch riêng một `.cpp` như chương trình C++ độc lập.
5. Đọc phần output chi tiết; lưu cả kết quả cuối và lỗi nhân quả đầu tiên nếu có.
6. Chỉ mở lại Editor sau khi bản build cần dùng đã thành công.
7. Kiểm tra lớp và graph đang dùng đúng kiểu, không phải asset cũ trùng tên.

Đóng Editor ở đây là lựa chọn **kiểm soát thí nghiệm**, không phải phát biểu rằng Unreal không hỗ trợ sửa mã lúc Editor mở. Live Coding có cơ chế rebuild và patch mã khi ứng dụng chạy; thay đổi cấu trúc còn liên quan object reinstancing. Bài tách lần build baseline khỏi cơ chế đó để giảm số biến cần giải thích. [Live Coding](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.6)

### 7.3. Tạo Level và hai instance

Sau khi chính bạn xác nhận bản build thành công:

1. Tạo một Level thử riêng, ví dụ `L_HeaderGallery`.
2. Tạo Blueprint con từ `ABuildPlaqueActor`, đặt tên `BP_BuildPlaque`.
3. Không thêm script làm thay đổi bộ đếm trong Construction Script hoặc BeginPlay của Blueprint con.
4. Đặt hai instance trong Level, đổi label thành `Plaque_A` và `Plaque_B`.
5. Dùng hai vị trí khác nhau để dễ chọn, nhưng không lấy vị trí làm khóa nhận diện logic.
6. Tạo tham chiếu trực tiếp tới hai instance trong Level Blueprint.
7. Trước chuỗi gọi, kiểm tra hai tham chiếu hợp lệ và không trỏ cùng một instance.
8. Giữ graph đồng bộ, không Delay, không Timer và không gọi mỗi frame.

Actor chỉ có SceneRoot nên không có mesh để nhìn thấy như một bảng hiệu. Việc này là cố ý: bài cần quan sát số và đường build, không cần tài sản hiển thị. Dùng Outliner, Details và output của graph để xác minh. Nếu muốn thêm mesh sau, xem đó là một thay đổi riêng, không trộn vào kết quả gốc.

Nếu không thấy lớp hoặc node, đừng lập tức kết luận “thiếu generated.h”. Trước hết kiểm tra target đã build, lớp cha của Blueprint, tham chiếu đang chọn và trạng thái biên dịch graph. Mỗi điều kiện có bằng chứng khác nhau.

### 7.4. Graph gọi thử có thứ tự

Trên một lượt Play mới, chuỗi thử gồm bốn lời gọi **chỉ vào Plaque_A**:

```text
BeginPlay của Level Blueprint
  -> kiểm tra tham chiếu A và B hợp lệ, A khác B
  -> ghi Snapshot_0 của A và B
  -> A.TrySetSlot(4), lưu bool R1
  -> ghi Snapshot_1 của A
  -> A.TrySetSlot(4), lưu bool R2
  -> ghi Snapshot_2 của A
  -> A.TrySetSlot(0), lưu bool R3
  -> ghi Snapshot_3 của A
  -> A.TrySetSlot(8), lưu bool R4
  -> ghi Snapshot_4 của A
  -> ghi Snapshot_B_Final của B
```

Một snapshot chứa label/định danh instance, số thứ tự bước, bool của lời gọi vừa xong nếu có, `SlotNumber`, `AcceptedChanges` và kết quả `GetNativeRequestCount()`.

Khi dựng graph, nối luồng thực thi của từng lần gọi và thao tác ghi snapshot theo đúng thứ tự. Chỉ nhìn các node đặt từ trái sang phải chưa chứng minh thứ tự chạy. Các getter thuần được đọc khi thao tác ghi snapshot cần dữ liệu; không đặt tác dụng phụ vào getter để “đánh dấu đã chạy”.

Không nối cả bốn đầu vào vào cùng một nhánh song song rồi so với bảng tuần tự. Cũng không gọi thêm `TrySetSlot` để kiểm tra một giá trị trong phần format log: chính lời gọi đó sẽ làm tăng bộ đếm.

### 7.5. Bảng dự kiến của ca chuẩn

**Bảng này là suy luận từ mã, chưa phải kết quả chạy Unreal.**

| Bước | Instance | Đầu vào | Bool dự kiến | SlotNumber sau bước | AcceptedChanges | NativeRequestCount |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | A mới | Chưa gọi | Không áp dụng | 1 | 0 | 0 |
| 1 | A | 4 | true | 4 | 1 | 1 |
| 2 | A | 4 | false | 4 | 1 | 2 |
| 3 | A | 0 | false | 4 | 1 | 3 |
| 4 | A | 8 | true | 8 | 2 | 4 |
| Cuối | B mới | Không có lời gọi | Không áp dụng | 1 | 0 | 0 |

Giải thích chỗ dễ nhầm:

- Bước 2 bị từ chối vì số 4 đã là số hiện tại, nhưng vẫn là một yêu cầu nên bộ đếm yêu cầu tăng.
- Bước 3 bị từ chối vì 0 ngoài miền, không phải do “UHT không hỗ trợ số 0”.
- Instance B không đổi vì cả hai bộ đếm là trạng thái instance, và graph không gọi hàm đổi trạng thái trên B.
- Việc getter đọc được số 4 ở bước cuối không chứng minh `NativeRequestCount` là một thuộc tính phản chiếu. Nó chứng minh hàm getter trả đúng trường nội bộ theo mã.
- Đọc một instance đã sống qua lần thử trước có thể cho giá trị khác. Luôn ghi rõ “instance mới” hoặc có quy trình reset tương đương được kiểm chứng.

Bảng thu thập thực tế giữ kỳ vọng tách khỏi quan sát. Kết quả phía dưới **chưa được thực thi**:

| Ca | Kết quả kỳ vọng | Bằng chứng cần lưu | Quan sát thực tế hiện có | Kết luận hiện có |
| --- | --- | --- | --- | --- |
| Build Editor của fixture | Đúng `UHTGalleryEditor / Win64 / Development`, build thành công | Context, revision/diff, output build đầy đủ | Chưa có | NOT RUN |
| Node Blueprint | Blueprint kế thừa đúng lớp, có callable/getter; trường native không tự thành thuộc tính | Lớp cha, graph và các node thật | Chưa có | NOT RUN |
| Chuỗi A gồm 4 lời gọi | Bool `true, false, false, true`; trạng thái từng bước khớp bảng, cuối `(8, 2, 4)` | Định danh A và Snapshot_0 đến Snapshot_4 | Chưa có | NOT RUN |
| B độc lập | Instance khác A, đầu và cuối cùng `(1, 0, 0)`, không nhận lời gọi đổi trạng thái | Định danh B, phép đối chiếu A khác B, snapshot B đầu/cuối | Chưa có | NOT RUN |

## 8. Sáu thí nghiệm lỗi có kiểm soát

Mục tiêu không phải tạo càng nhiều lỗi càng tốt. Mục tiêu là dùng một thay đổi nhỏ để học ranh giới trách nhiệm.

**Quy tắc chung cho mọi thí nghiệm:**

1. Bắt đầu từ bản baseline mà bạn đã xác nhận build được.
2. Lưu một bản diff hoặc commit để khôi phục.
3. Chỉ đưa vào **một** thay đổi được nêu cho ca đó.
4. Build và thu log; không thêm một lỗi khác trong lúc lần build đang chạy.
5. Ghi công cụ phát hiện, tệp/dòng liên quan và giải thích nguyên nhân.
6. Khôi phục thay đổi, rồi xác nhận baseline lại trước ca tiếp theo.

Các mô tả lỗi phía dưới là **dự đoán có điều kiện**, không phải trích log đã thu được. Câu chữ chẩn đoán, mã lỗi và thứ tự dòng có thể khác giữa toolchain.

### 8.1. HG-01: đặt include sau generated header

Thay riêng đoạn include trong header thành bố trí cố ý sai:

```cpp
#include "CoreMinimal.h"
#include "BuildPlaqueActor.generated.h"
#include "GameFramework/Actor.h"
#include "UObject/ObjectPtr.h"
```

Giữ phần còn lại như baseline.

- **Vi phạm cần chứng minh:** có các chỉ thị include đứng sau generated include trong header reflected.
- **Dự kiến:** quy trình xử lý header/build không chấp nhận bố trí đó; xác nhận công đoạn và dòng cụ thể từ log thật.
- **Không được làm:** tạo một generated header rỗng, sửa công cụ kiểm tra hoặc bỏ macro lớp để làm lỗi biến mất.
- **Sửa đúng:** đưa toàn bộ include thông thường cần thiết lên trước, giữ generated include cuối cùng trong nhóm include.
- **Bằng chứng phục hồi:** diff chỉ còn bản đúng và baseline build thành công trở lại.

Đừng dùng tệp đã cache từ build trước để kết luận một bố trí sai là được hỗ trợ. Hãy kiểm tra đúng nguồn, đúng target và kết quả lần build đang đánh giá.

### 8.2. HG-02: viết sai specifier của hàm

Đổi đúng một token ở header:

```cpp
UFUNCTION(BlueprintCallabl, Category = "Plaque")
bool TrySetSlot(int32 NewSlot);
```

Token `BlueprintCallabl` cố ý thiếu chữ cuối, không phải một lựa chọn hợp lệ được bài đề xuất.

- **Dự kiến:** bước phân tích khai báo reflection phát hiện specifier không hợp lệ.
- **Cần đọc:** thông báo gắn với macro/hàm ở header; không chỉ dòng “build failed” cuối cùng.
- **Sửa đúng:** khôi phục `BlueprintCallable`, build lại và kiểm tra giao diện Blueprint tương ứng.
- **Bài học:** compiler C++ thông thường không phải nơi duy nhất có thể từ chối một header của Unreal.

Không giải quyết bằng cách tắt xử lý warning/error của công cụ. Mục đích là trả khai báo về đúng hợp đồng, không làm bộ kiểm tra bớt nghiêm để nhận một đầu vào sai.

### 8.3. HG-03: lỗi cú pháp trong thân hàm C++

Từ baseline đã phục hồi, bỏ dấu chấm phẩy ở câu lệnh này trong `.cpp`:

```cpp
SlotNumber = NewSlot
```

Đoạn trên là **đoạn cố ý sai**, không thay toàn bộ thân hàm chuẩn.

- **Dự kiến:** compiler báo lỗi cú pháp trong hoặc gần khu vực thân hàm.
- **Không suy thêm:** UHT đã “chạy lại và thành công” nếu log không chứng minh nó vừa chạy; incremental build có thể dùng đầu ra hiện có.
- **Sửa đúng:** trả dấu chấm phẩy, xác nhận build rồi thử lại ca chuẩn nếu cần.
- **Bài học:** reflected class vẫn có C++ do bạn viết và do compiler kiểm tra.

### 8.4. HG-04: có khai báo nhưng thiếu định nghĩa native

Giữ khai báo `TrySetSlot` trong header. Trong bản thí nghiệm, tạm bỏ riêng **toàn bộ định nghĩa** `ABuildPlaqueActor::TrySetSlot` khỏi `.cpp`; không để lại ngoặc thừa.

- **Dự kiến khi các công đoạn trước hợp lệ:** phát sinh lỗi liên kết do thiếu định nghĩa hàm cần dùng.
- **Cần đối chiếu:** tên ký hiệu, chữ ký và module đang được liên kết; chưa có log thì chưa kết luận mã lỗi cụ thể.
- **Sửa đúng:** phục hồi định nghĩa với đúng scope lớp, tham số và kiểu trả về như baseline.
- **Bài học:** UFUNCTION không tự điền thuật toán native.

### 8.5. HG-05: quy tắc module tham chiếu tên không tồn tại

Chỉ trong bản sao thí nghiệm, thêm tên giả sau vào danh sách dependency:

```csharp
"GalleryDependencyThatDoesNotExist"
```

Đảm bảo tên giả không trùng module có thật của dự án thử.

- **Dự kiến:** quá trình thiết lập/build module không thể giải quyết dependency đó, trước khi có một bản build gameplay hợp lệ.
- **Cần lưu:** thông báo nói tới dependency/rules/module nào, cùng diff đã thêm tên.
- **Sửa đúng:** gỡ đúng dòng thí nghiệm, không gỡ các dependency nền tảng hợp lệ.
- **Bài học:** một lỗi xuất hiện trước reflection không chữa được bằng cách viết `generated.h`.

Đây là lỗi UBT/module có chủ ý, không phải hướng dẫn thêm dependency thật. Nếu baseline của bạn đã có module với tên đó, chọn một tên giả khác và ghi lại; thí nghiệm cần một giả thiết kiểm chứng được.

### 8.6. HG-06: build có thể xanh nhưng điều kiện nghiệp vụ sai

Từ baseline chuẩn, đổi duy nhất giới hạn trên:

```cpp
if (NewSlot < 1 || NewSlot > 8 || NewSlot == SlotNumber)
```

Khởi đầu bằng **instance mới**, gọi `TrySetSlot(9)` đúng một lần.

| Phiên bản | Bool suy ra | SlotNumber | AcceptedChanges | NativeRequestCount |
| --- | --- | --- | --- | --- |
| Hợp đồng đúng, giới hạn 9 | true | 9 | 1 | 1 |
| Bản cố ý sai, giới hạn 8 | false | 1 | 0 | 1 |

Cả hai điều kiện đều là biểu thức C++ có ý nghĩa về cú pháp. Không có lý do để trông chờ UHT tự biết miền nghiệp vụ phải là 1 đến 9. Nếu các yếu tố khác hợp lệ, công cụ build không có trách nhiệm báo rằng số 9 đang bị loại sai.

Đây là ca quan trọng nhất để phân biệt **build correctness** với **behavior correctness**. Kết quả khác biệt phải được ghi bằng một lần chạy thật nếu bạn muốn đánh dấu ca đã kiểm chứng; bảng trên chỉ là dự đoán.

### 8.7. Ma trận bằng chứng cho các ca

| Ca | Chỉ thay đổi | Lớp lỗi cần điều tra | Quan sát hiện có | Phục hồi mong muốn |
| --- | --- | --- | --- | --- |
| HG-01 | Thứ tự include | Hợp đồng header/sinh mã | Chưa chạy | Generated include cuối nhóm |
| HG-02 | Tên specifier | Phân tích reflection | Chưa chạy | Specifier chuẩn |
| HG-03 | Một dấu chấm phẩy | Cú pháp C++ | Chưa chạy | Thân hàm hợp lệ |
| HG-04 | Một định nghĩa hàm | Liên kết ký hiệu | Chưa chạy | Định nghĩa khớp khai báo |
| HG-05 | Một dependency giả | Quy tắc/module của build | Chưa chạy | Chỉ còn dependency thật |
| HG-06 | Một hằng giới hạn | Hành vi sau build | Chưa chạy | Chấp nhận số 9 theo hợp đồng |

Một trường hợp có thể sinh nhiều thông báo. Bảng không yêu cầu mọi toolchain dùng cùng nhãn lỗi; nó yêu cầu bạn chỉ ra bằng chứng nhân quả và không đánh đồng các công đoạn.

## 9. Chẩn đoán generated.h mà không phá trạng thái dự án

### 9.1. Đọc lỗi từ nguyên nhân tới hậu quả

Tình huống: IDE gạch đỏ dòng include generated header, và lần build cũng báo thất bại.

Quy trình điều tra:

1. Xác định đó là cảnh báo của bộ lập chỉ mục IDE, kết quả build thật, hay cả hai.
2. Kiểm tra project, target và Engine mà lần build đang dùng.
3. Tìm lỗi nhân quả sớm nhất trong output, không bắt đầu từ tổng số lỗi.
4. Nếu rules/dependency đã lỗi, giải quyết lớp đó trước.
5. Nếu log UHT chỉ ra khai báo sai, sửa header nguồn tương ứng.
6. Nếu compiler lỗi, đọc ngữ cảnh nguồn cùng include cần thiết.
7. Nếu linker lỗi, đối chiếu khai báo, định nghĩa và module liên quan.
8. Chỉ đánh giá Editor/Blueprint sau khi có bản build đúng mục tiêu.
9. Ghi lại thay đổi tối thiểu và kết quả xác nhận.

Ví dụ suy luận: một specifier sai làm bước sinh mã không hoàn tất; sau đó bạn còn nhìn thấy thông báo thiếu đầu ra. Trong trường hợp ấy, “thiếu tệp” là hậu quả, còn token sai mới là điểm sửa. Đây là một giả thuyết cần log xác nhận, không phải quy tắc rằng mọi lỗi thiếu generated header đều do specifier.

### 9.2. Khi build đúng nhưng IDE vẫn báo đỏ

Nếu bản build Unreal đúng target đã thành công, nhưng IDE riêng vẫn đánh dấu không tìm thấy generated include:

- Lưu bằng chứng của bản build thành công trước.
- Kiểm tra IDE đang mở đúng project/solution và đúng Engine.
- Xem tình trạng lập chỉ mục, cấu hình code model và cách tích hợp của IDE.
- Khi phù hợp với workflow của dự án, cập nhật lại tệp project/solution rồi để công cụ lập chỉ mục hoàn tất.
- Không thêm đường dẫn tuyệt đối tới một thư mục generated của máy hiện tại chỉ để gạch đỏ biến mất.

Tệp project của IDE và quy tắc build là hai lớp khác nhau. Cập nhật solution có thể giúp môi trường biên tập hiểu dự án; nó không thay thế sửa một lỗi C++ hoặc dependency đã được build thật báo.

### 9.3. Không dọn rộng để thay cho chẩn đoán

Bài này không có bước xóa hàng loạt `Intermediate`, `Binaries`, `Saved`, cache hoặc dự án. Dọn rộng có thể làm mất bằng chứng, xóa nhầm dữ liệu và không sửa lỗi nguồn. Bảo trì đầu ra, nếu thật sự cần trong một quy trình khác, phải có giả thuyết, phạm vi và phương án giữ dữ liệu rõ ràng.

Không chép generated header từ dự án khác: cùng tên không có nghĩa tương thích với nguồn, module và Engine hiện tại.

## 10. Hồ sơ bàn giao để người khác tái kiểm chứng

Một hồ sơ tốt phải giúp người nhận phân biệt “tôi đã thiết kế ca này” với “tôi đã chạy ca này trên máy này”. Đừng gửi mỗi ảnh thông báo màu xanh, vì ảnh đó không cho biết Actor có nhận đúng bốn đầu vào hay không.

### 10.1. Manifest mẫu

Đây là **mẫu hồ sơ chưa chạy**, không phải đầu ra của Unreal. `preconditions` mô tả điều kiện phải kiểm tra, không xác nhận chúng đã đúng trên máy thật. Các trường quan sát để `null` hoặc mảng rỗng cho tới khi người thực hành có bằng chứng; mảng rỗng nghĩa là chưa thu thập, không có nghĩa không phát sinh lỗi.

```json
{
  "caseId": "UHTGallery-Standard-A",
  "referenceEngine": "5.6",
  "actualEngine": null,
  "project": "UHTGallery",
  "module": "UHTGallery",
  "target": "UHTGalleryEditor",
  "platform": "Win64",
  "configuration": "Development",
  "executionStatus": "NOT RUN",
  "sourceRevision": null,
  "buildEvidence": null,
  "runtimeEvidence": null,
  "preconditions": {
    "freshInstances": true,
    "actorReferencesAreDifferent": true,
    "singleThreadedSequence": true,
    "extraTrySetSlotCalls": 0
  },
  "expected": {
    "inputSequenceForA": [4, 4, 0, 8],
    "returnSequenceForA": [true, false, false, true],
    "finalA": {
      "slotNumber": 8,
      "acceptedChanges": 2,
      "nativeRequestCount": 4
    },
    "finalB": {
      "slotNumber": 1,
      "acceptedChanges": 0,
      "nativeRequestCount": 0
    },
    "snapshotsA": [
      {"step": 0, "input": null, "returned": null, "slotNumber": 1, "acceptedChanges": 0, "nativeRequestCount": 0},
      {"step": 1, "input": 4, "returned": true, "slotNumber": 4, "acceptedChanges": 1, "nativeRequestCount": 1},
      {"step": 2, "input": 4, "returned": false, "slotNumber": 4, "acceptedChanges": 1, "nativeRequestCount": 2},
      {"step": 3, "input": 0, "returned": false, "slotNumber": 4, "acceptedChanges": 1, "nativeRequestCount": 3},
      {"step": 4, "input": 8, "returned": true, "slotNumber": 8, "acceptedChanges": 2, "nativeRequestCount": 4}
    ],
    "initialB": {
      "slotNumber": 1,
      "acceptedChanges": 0,
      "nativeRequestCount": 0
    }
  },
  "observed": {
    "preconditions": null,
    "actorIdentities": null,
    "snapshotsA": [],
    "initialB": null,
    "finalB": null,
    "faultCases": []
  },
  "verdict": "UNVERIFIED",
  "verification": {
    "baselineBuild": "NOT RUN",
    "fixtureBuild": "NOT RUN",
    "blueprintSetup": "NOT RUN",
    "standardRuntime": "NOT RUN",
    "controlledFaults": "NOT RUN",
    "restoration": "NOT RUN"
  }
}
```

Khi chạy thật, giữ nguyên phần `expected` và điền `observed` riêng: điều kiện ban đầu đã kiểm, định danh A/B thực, từng snapshot A và trạng thái B đầu/cuối. Mỗi phần `verification` chỉ đổi sang `PASS` khi có bằng chứng tương ứng; phần chưa thực hiện giữ `NOT RUN`. Nếu kết quả không khớp, ghi `FAIL` kèm bằng chứng; không sửa kỳ vọng để hợp thức hóa lỗi. Nếu Engine, tên module hay graph khác thiết kế, ghi biến thể và tác động trước khi so sánh.

Giữ context, diff nguồn, output build và snapshot theo từng lần thử. Mỗi phần tử `observed.faultCases` dành cho một HG-01 đến HG-06 phải ghi mã ca, đúng một thay đổi, kết quả kỳ vọng của mục 8, công đoạn/triệu chứng quan sát, tham chiếu log hoặc snapshot, kết luận và bằng chứng phục hồi. Không ghi đè log giữa các ca. Ca không khởi chạy vì baseline hỏng ghi `BLOCKED` và nguyên nhân, không ghi `PASS`; ca chưa thử giữ `NOT RUN`. HG-06 phải có quan sát hành vi số 9, không chỉ log build. Kiểm tra thông tin riêng trước khi chia sẻ log.

### 10.2. Tiêu chí nghiệm thu

| Mã | Given: điều kiện đầu vào | When: thao tác | Then: điều kiện đạt | Bằng chứng cần có |
| --- | --- | --- | --- | --- |
| AC-01 | Một lần build cụ thể | Lập context của lần đó | Có Engine thực, project/module, target, platform, configuration và revision/diff | Context khớp log và nguồn đang dùng |
| AC-02 | Dự án thử chưa thêm lỗi có chủ ý | Build baseline của dự án | Thành công trước khi chuyển sang fault case | Output build baseline thật |
| AC-03 | Header `BuildPlaqueActor.h` của fixture | Rà nhóm include | `BuildPlaqueActor.generated.h` đúng tên, là include cuối; khai báo lớp ở sau | Header và diff nguồn |
| AC-04 | Nguồn của fixture và diff thay đổi | Rà tệp generated được thêm/sửa bằng tay | Không có bản viết tay hoặc sao chép thay cho đầu ra công cụ | Diff và nguồn đã kiểm |
| AC-05 | Module `UHTGallery` hiện có | Đối chiếu header, source, rules | Lớp dùng `UHTGALLERY_API`, dependency phù hợp; không xóa thiết lập thật ngoài ca | Cặp C++ và rules tương ứng |
| AC-06 | Fixture ở baseline đúng | Build Editor target đã khai báo | Bản build fixture thành công, không lấy output của revision cũ | Output thật kèm context/revision |
| AC-07 | Editor đã nạp bản build cần thử | Tạo Blueprint/Level và lấy tham chiếu | Blueprint kế thừa `ABuildPlaqueActor`; A/B hợp lệ, khác instance, không có lệnh đổi trạng thái phụ | Lớp cha, graph và định danh A/B |
| AC-08 | A mới ở `(1, 0, 0)` | Gọi tuần tự `4, 4, 0, 8` đúng một lần mỗi bước | Bool `true, false, false, true` đúng thứ tự | Bool được lưu tại Snapshot_1 đến Snapshot_4 |
| AC-09 | Cùng chuỗi chuẩn của AC-08 | Đọc ba trạng thái sau từng bước | A lần lượt `(4,1,1), (4,1,2), (4,1,3), (8,2,4)`; getter không tăng đếm | Snapshot_0 đến Snapshot_4 của đúng A |
| AC-10 | B mới, không phải A | Chạy chuỗi chỉ gọi A | B đầu và cuối đều `(1,0,0)` | Định danh và hai snapshot B |
| AC-11 | Baseline đã phục hồi, chỉ một fault case | Chạy HG-01 đến HG-06 độc lập | Một diff mỗi ca; phân loại theo bằng chứng; HG-06 phân biệt hành vi tại số 9 | Diff, context và log/snapshot riêng từng HG |
| AC-12 | Một fault case đã kết thúc hoặc bị dừng | Hoàn nguyên đúng thay đổi thí nghiệm | Nguồn về baseline, build xác nhận; thử lại ca chuẩn nếu thay đổi ảnh hưởng hành vi | Diff phục hồi, output build và snapshot cần thiết |

Đây là tiêu chí nghiệm thu, **không phải bảng kết quả đã đạt**. Hiện AC-01 đến AC-12 chưa có lần chạy thực để nghiệm thu sản phẩm. AC-03 có thể được kiểm tra bằng đọc nguồn, nhưng không vì thế mà đánh dấu AC-06 đã đạt. Tương tự, ảnh thấy node không thay được snapshot hành vi ở AC-08. Chỉ kết luận tổng thể đã kiểm chứng khi các tiêu chí liên quan có bằng chứng khớp; không lấy một `PASS` của build thay cho mọi tiêu chí.

### 10.3. Vì sao thiết kế như vậy?

1. **Chỉ có SceneRoot, không mesh:** giảm phụ thuộc asset để tập trung vào lớp C++ và build. Đổi lại, Actor không có bảng hiệu nhìn thấy; quan sát qua Outliner và snapshot. Chỉ thêm hiển thị ở biến thể riêng.
2. **Một trường native đọc qua getter:** đối chiếu được trường phản chiếu với giá trị trả qua hàm phản chiếu. Đổi lại, không chỉnh trực tiếp trường đó trong Details. Nhu cầu cấu hình/lưu dữ liệu thật có thể đòi hợp đồng khác.
3. **Hai instance:** phát hiện tham chiếu sai hoặc hiểu nhầm trạng thái dùng chung. Đổi lại, phải xác minh A và B khác nhau; phép thử chỉ nghiên cứu UHT không nhất thiết cần hai instance.
4. **Baseline khi Editor đóng:** giảm biến liên quan patch/reinstancing. Đổi lại, vòng lặp chậm hơn Live Coding có kiểm soát; không phải khuyến nghị bỏ Live Coding.
5. **Một lỗi mỗi lần:** giữ quan hệ nhân quả rõ, đổi lại tốn thêm hồ sơ và công phục hồi. Lỗi thật nhiều thay đổi cần chia nhỏ diff trước khi kết luận.

## 11. Lỗi thường gặp và cách sửa

| Hiểu nhầm hoặc triệu chứng | Hậu quả | Cách xử lý có mục tiêu |
| --- | --- | --- |
| Đặt thêm include dưới generated include | Vi phạm cấu trúc header reflected | Chuyển include thông thường lên trên |
| Hiểu “generated cuối” là dòng cuối tệp | Không biết đặt khai báo lớp ở đâu | Phân biệt cuối nhóm include với cuối tệp |
| Đổi tên header nhưng quên tên generated include | Tham chiếu đầu ra sai tên | Rà soát tên tệp và các include liên quan |
| Tự tạo generated header rỗng | Che nguyên nhân hoặc gây lỗi khó hiểu hơn | Bỏ bản viết tay, sửa nguồn và build theo Unreal |
| Chép generated header từ máy khác | Mất tương ứng với nguồn/target hiện tại | Để quy trình build sinh đầu ra phù hợp |
| Include generated header trực tiếp trong cpp | Nhầm ranh giới sở hữu header | Include header lớp của chính source |
| Chỉ nhìn gạch đỏ trong IDE | Nhầm code model với kết quả build | So sánh với log build đúng target |
| Chỉ đọc dòng cuối “failed” | Bỏ qua lỗi rules hoặc reflection trước đó | Tìm lỗi nhân quả đầu tiên có ngữ cảnh |
| Có UFUNCTION nên bỏ thân hàm | Thiếu định nghĩa native khi liên kết | Viết định nghĩa khớp hợp đồng đã chọn |
| Cho rằng mọi trường C++ tự vào Blueprint | Tìm node không tồn tại | Đọc đúng macro của từng trường/hàm |
| Cho rằng API macro tự thêm module | Dependency vẫn thiếu hoặc sai | Kiểm tra Build.cs cùng bề mặt header |
| Xóa tất cả dependency để thử lại | Tạo thêm lỗi không liên quan | Hoàn nguyên đúng diff gây lỗi |
| Dùng instance cũ cho bảng “ban đầu” | Bộ đếm không khớp kỳ vọng | Bắt đầu lượt Play/instance mới có kiểm chứng |
| A và B thật ra cùng tham chiếu | Kết luận sai về trạng thái dùng chung | Xác nhận định danh instance trước khi gọi |
| Getter tăng bộ đếm để dễ debug | Chỉ đọc giá trị cũng đổi trạng thái | Getter chỉ đọc, tăng đếm trong TrySetSlot |
| Tự thêm lời gọi vào phần in kết quả | NativeRequestCount lớn hơn bốn | Tách gọi thay đổi trạng thái khỏi snapshot |
| Dùng build xanh để nghiệm thu miền 1..9 | Bỏ sót lỗi logic giới hạn 8 | Có ca biên 9 riêng sau build |
| Thử nhiều lỗi rồi dọn cả dự án | Không biết thay đổi nào tạo kết quả | Một diff, một lần thử, một hồ sơ phục hồi |

## 12. Bài thực hành

Làm từng bài trên giấy hoặc bản sao fixture theo yêu cầu. Bài không ghi rõ cần chạy thì không được tự biến suy luận thành kết quả thực nghiệm.

### Bài 1: phân loại bốn báo cáo

Bạn nhận bốn mô tả độc lập:

- A: một dependency vừa thêm trong rules không được tìm thấy.
- B: một specifier trong UFUNCTION bị viết sai.
- C: thiếu dấu chấm phẩy trong thân hàm C++.
- D: header khai báo hàm native, nhưng không có định nghĩa cần dùng.

**Yêu cầu:** với mỗi báo cáo, nêu công đoạn cần điều tra trước, một bằng chứng muốn đọc và một hành động không nên làm. Không cần đoán mã lỗi số của toolchain.

**Đầu ra:** bốn dòng, mỗi dòng có ba ý trên. Chưa có log thì dùng từ “cần kiểm tra”, không viết “đã xác nhận”.

### Bài 2: sửa bố trí header

Header bị sắp như sau:

```cpp
#pragma once
#include "CoreMinimal.h"
#include "BuildPlaqueActor.generated.h"
class USceneComponent;
#include "GameFramework/Actor.h"
#include "UObject/ObjectPtr.h"
```

**Yêu cầu:** viết lại phần đầu header đúng quy tắc, vẫn giữ forward declaration. Giải thích vì sao forward declaration ở sau generated include không vi phạm quy tắc đang học.

**Đầu ra:** một đoạn code và hai câu giải thích. Không tạo nội dung generated header.

### Bài 3: tính trạng thái từ đầu vào mới

Bắt đầu bằng một instance mới đúng mã baseline. Chỉ gọi theo thứ tự:

```text
TrySetSlot(1)
TrySetSlot(9)
TrySetSlot(10)
TrySetSlot(2)
```

**Yêu cầu:** ghi bool, SlotNumber, AcceptedChanges và NativeRequestCount sau từng lời gọi. Đây là bài suy luận, không yêu cầu chạy Engine.

**Đầu ra:** bảng bốn dòng; giải thích tại sao yêu cầu đầu tiên không tăng AcceptedChanges.

### Bài 4: review lời đề nghị “sửa nhanh”

Một đồng đội nói: “IDE không tìm thấy generated header, cứ tạo một tệp cùng tên trong Public, thêm nội dung rỗng, rồi xóa hết Intermediate nếu vẫn đỏ.”

**Yêu cầu:** chỉ ra hai rủi ro cụ thể và đề xuất chuỗi kiểm tra tối thiểu để phân biệt lỗi build thật với lỗi lập chỉ mục. Giữ lại bằng chứng trước khi sửa.

**Đầu ra:** một nhận xét review ngắn và danh sách tối đa sáu bước. Không thực hiện đề nghị đó.

### Bài 5: thiết kế phép thử chứng minh build chưa đủ

Bạn chỉ được thay một hằng trong điều kiện của TrySetSlot và chỉ được gọi một lần trên instance mới.

**Yêu cầu:** tạo biến thể sai mà C++ vẫn có biểu thức hợp lệ, chọn đầu vào phân biệt baseline với biến thể, dự đoán đầy đủ bốn giá trị sau lời gọi. Nêu log build cần có trước khi thử hành vi.

**Đầu ra:** diff một dòng, một dòng đầu vào, hai dòng trạng thái dự kiến và điều kiện kiểm chứng thật.

### Bài 6: hoàn thiện hồ sơ, không điền thành tích giả

Bạn đã đọc source và thấy include đúng vị trí. Bạn chưa có Unreal trên máy thử và chưa chạy build. Một biểu mẫu yêu cầu ghi các mục:

```text
Header layout:
Build result:
Blueprint node availability:
A final state:
Overall verdict:
```

**Yêu cầu:** điền biểu mẫu trung thực, phân biệt kết quả đọc mã với kết quả chạy. Nêu điều còn thiếu để đổi kết luận tổng thể sang “đã kiểm chứng”.

**Đầu ra:** năm mục đã điền và ba loại bằng chứng cần bổ sung.

## 13. Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở sau khi đã làm sáu bài thực hành</summary>

### Đáp án bài 1

- **A:** kiểm tra UBT/rules và dependency. Đọc tên module bị thiếu, rules liên quan và target đang build. Không viết generated header để chữa.
- **B:** kiểm tra phân tích reflection/UHT. Đọc token specifier ở khai báo và thông báo công cụ tương ứng. Không tắt cơ chế báo lỗi để ép chấp nhận token.
- **C:** kiểm tra compiler và ngữ cảnh thân hàm. Đọc dòng lỗi cùng vài dòng trước đó. Không đổi UCLASS khi nguồn sai là dấu chấm phẩy ở cpp.
- **D:** khi các bước trước đã hợp lệ, kiểm tra linker và ký hiệu cần định nghĩa. Đối chiếu chữ ký header/source. Không suy rằng UFUNCTION sẽ sinh thuật toán native còn thiếu.

Đây là hướng điều tra từ mô tả. Log thật vẫn cần để xác nhận công đoạn thất bại của lần build cụ thể.

### Đáp án bài 2

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/ObjectPtr.h"
#include "BuildPlaqueActor.generated.h"

class USceneComponent;
```

Generated include là chỉ thị include cuối trong header. Forward declaration chỉ khai báo tên kiểu, không phải một include nên có thể nằm sau nó.

### Đáp án bài 3

| Lời gọi | Bool | SlotNumber | AcceptedChanges | NativeRequestCount |
| --- | --- | --- | --- | --- |
| TrySetSlot(1) | false | 1 | 0 | 1 |
| TrySetSlot(9) | true | 9 | 1 | 2 |
| TrySetSlot(10) | false | 9 | 1 | 3 |
| TrySetSlot(2) | true | 2 | 2 | 4 |

Lời gọi đầu không đổi số vì instance bắt đầu ở 1. Nó vẫn là một yêu cầu nên NativeRequestCount tăng. Tất cả giá trị trong bảng là suy luận từ mã đã cho.

### Đáp án bài 4

Nhận xét review mẫu: “Không nên tạo generated header viết tay. Cách đó có thể che lỗi khai báo hoặc tạo đầu ra không tương ứng với nguồn; xóa rộng còn làm mất bằng chứng mà chưa xử lý nguyên nhân.”

Chuỗi kiểm tra:

1. Lưu output hiện tại và diff nguồn.
2. Xác nhận đúng project/Engine/target.
3. Build bằng workflow Unreal đúng mục tiêu.
4. Nếu build lỗi, sửa nguyên nhân đầu tiên có bằng chứng trong rules, reflection, compiler hoặc linker.
5. Nếu build thành công nhưng IDE đỏ, kiểm tra project model và trạng thái lập chỉ mục.
6. Cập nhật tệp project bằng workflow phù hợp nếu cần, rồi xác nhận lại tình trạng IDE.

Không có bước dọn hàng loạt hoặc chép generated header.

### Đáp án bài 5

Một lời giải là đổi `NewSlot > 9` thành `NewSlot > 8`, rồi gọi `TrySetSlot(9)` trên instance mới. Diff chỉ thay một dòng của điều kiện:

```diff
-    if (NewSlot < 1 || NewSlot > 9 || NewSlot == SlotNumber)
+    if (NewSlot < 1 || NewSlot > 8 || NewSlot == SlotNumber)
```

- Baseline dự kiến: `true, SlotNumber=9, AcceptedChanges=1, NativeRequestCount=1`.
- Biến thể sai dự kiến: `false, SlotNumber=1, AcceptedChanges=0, NativeRequestCount=1`.

Trước khi đánh giá gameplay, cần log bản build đúng target của biến thể đang chạy. Sau đó cần snapshot thật để kết luận hành vi; việc nhìn biểu thức hợp lệ chưa phải build thành công thực đo.

### Đáp án bài 6

Một cách điền:

```text
Header layout: đã đối chiếu bằng đọc mã, include cuối nhóm đúng.
Build result: NOT RUN, chưa có log Unreal.
Blueprint node availability: chưa kiểm chứng trong Editor.
A final state: dự kiến 8 / 2 / 4 cho chuỗi chuẩn, chưa quan sát.
Overall verdict: UNVERIFIED.
```

Cần bổ sung: log build có context đúng target; bằng chứng graph/lớp và tham chiếu; snapshot từng bước của A cùng kiểm tra B độc lập. Chỉ đọc nguồn không đủ đổi toàn bộ hồ sơ thành “đã chạy đạt”.

</details>

## 14. Câu hỏi tự kiểm tra

Trả lời bằng lời của bạn, không chỉ đọc lại tên công cụ.

1. Vì sao UHT xử lý khai báo hợp lệ chưa chứng minh linker sẽ thành công?
2. “Generated include phải ở cuối” nghĩa là cuối phần nào?
3. Vì sao không include generated header riêng trong cpp của Actor?
4. Một biến không có UPROPERTY có thể ảnh hưởng kết quả Blueprint nhìn thấy bằng cách nào trong fixture?
5. Tại sao hai lần gọi cùng số 4 làm NativeRequestCount tăng hai lần nhưng AcceptedChanges chỉ tăng một?
6. Nếu IDE đỏ còn build đúng target thành công, bạn đã biết gì và chưa biết gì?
7. Tại sao cần phục hồi baseline giữa HG-02 và HG-03?
8. Điều kiện nào cho phép ghi “đã kiểm chứng” thay vì “dự kiến”?

<details>
<summary>Đối chiếu tám câu tự kiểm tra</summary>

1. UHT không cung cấp mọi định nghĩa native và không thay linker; một hàm cần dùng có thể vẫn thiếu định nghĩa hoặc không được liên kết phù hợp.
2. Cuối nhóm chỉ thị include trong header đó, không phải cuối toàn bộ tệp; phần khai báo lớp vẫn ở sau.
3. Header của lớp sở hữu khai báo và tích hợp generated include. Source include header lớp tương ứng, tránh tách rời hợp đồng đó.
4. Thân getter UFUNCTION đọc trường native và trả số. Blueprint nhận giá trị qua hàm, không cần trường đó có node thuộc tính riêng.
5. Bộ đếm yêu cầu tăng ở đầu mỗi lần gọi. Lần 4 thứ hai không thay trạng thái vì số hiện tại đã là 4.
6. Đã có bằng chứng build thành công cho đúng context được lưu. Chưa có bằng chứng code model IDE chính xác hoặc gameplay đúng; phải điều tra các lớp đó riêng.
7. Nếu để cả token sai và lỗi cú pháp, ca sau không còn độc lập và có thể bị chặn ở lỗi trước. Phục hồi giúp gắn kết quả với đúng một thay đổi.
8. Phải có lần thực thi thật đúng nguồn, target và điều kiện, cùng bằng chứng đối chiếu tiêu chí. Các bảng suy luận và nhãn “NOT RUN” không đáp ứng điều kiện này.

</details>

## 15. Checklist nghiệm thu

- [ ] Tôi giải thích được UBT, UHT, compiler và linker bằng bốn trách nhiệm khác nhau.
- [ ] Tôi ghi rõ Engine thực tế, project, module, target, platform và configuration.
- [ ] Tôi có baseline build được trước khi chèn lỗi có chủ ý.
- [ ] Header reflected có generated include đúng tên và cuối nhóm include.
- [ ] Source include header tương ứng trước, không include generated header riêng.
- [ ] Tôi không tạo, sửa hoặc chép nội dung generated header.
- [ ] Tôi phân biệt API macro, dependency module, quyền C++ và quyền Blueprint.
- [ ] Tôi biết trường native riêng được getter đọc, không nhầm nó với UPROPERTY.
- [ ] Graph thử gọi đúng bốn lần, đúng thứ tự và chỉ vào A.
- [ ] Tham chiếu A và B hợp lệ, khác nhau, dùng trạng thái khởi đầu được kiểm soát.
- [ ] Tôi lưu bool và ba số trạng thái sau từng lời gọi, không chỉ trạng thái cuối.
- [ ] Mỗi ca lỗi có diff, log, chẩn đoán và kết quả phục hồi riêng.
- [ ] Tôi không dùng việc xóa rộng thư mục để thay cho chẩn đoán nguồn.
- [ ] Tôi giữ expected tách khỏi observed và ghi NOT RUN cho phần chưa chạy.
- [ ] Tôi không suy từ bản build Editor sang việc gói phát hành đã đạt.

**Kết luận:** `generated.h` là đầu ra trong một hợp đồng sinh mã, không phải tệp còn thiếu để bạn viết bù. Điểm sửa thường nằm ở nguồn khai báo, quy tắc module hoặc phần triển khai C++ có bằng chứng liên quan. Hiểu đúng đường build giúp bạn chọn đúng lớp lỗi; muốn khẳng định sản phẩm đúng, vẫn phải kiểm thử hành vi bằng dữ liệu và context cụ thể.

## Tài liệu tham khảo

Các liên kết dưới chọn tài liệu Unreal Engine 5.6. Khi dùng Engine khác, kiểm tra lại phiên bản trang và toolchain của chính dự án.

- [Unreal Build Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine?application_version=5.6): Tra vai trò điều phối bản dựng, quy tắc module và quan hệ với tệp project của IDE.
- [Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6): Tra bước phân tích metadata/sinh mã UObject và việc UBT gọi UHT trong workflow thông thường.
- [Objects](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6): Tra UCLASS, metadata phản chiếu và sự khác nhau giữa thành viên native-only với thành viên được đánh dấu.
- [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6): Tra cấu trúc module, Build.cs và dependency public/private theo bề mặt header.
- [Module API Specifiers](https://dev.epicgames.com/documentation/en-us/unreal-engine/module-api-specifiers-in-unreal-engine?application_version=5.6): Tra macro xuất/nhập ký hiệu của module và giới hạn ý nghĩa theo kiểu build.
- [Compiling Game Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/compiling-game-projects-in-unreal-engine-using-cplusplus?application_version=5.6): Tra cặp configuration/target, nhất là Development cùng Editor target.
- [Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): Tra VisibleInstanceOnly, VisibleAnywhere và BlueprintReadOnly thay vì gộp quyền Editor với quyền Blueprint.
- [UFunctions](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6): Tra BlueprintCallable/BlueprintPure và hợp đồng của hàm phản chiếu.
- [Include What You Use](https://dev.epicgames.com/documentation/en-us/unreal-engine/include-what-you-use-iwyu-for-unreal-engine-programming?application_version=5.6): Tra phụ thuộc include trực tiếp và quy tắc cpp include header tương ứng trước.
- [Live Coding](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.6): Tra patch mã khi ứng dụng chạy cùng object reinstancing; phân biệt với baseline đóng Editor của bài.
- [Components and Collision](https://dev.epicgames.com/documentation/en-us/unreal-engine/quick-start-guide-to-components-and-collision-in-unreal-engine-cpp?application_version=5.6): Đối chiếu mẫu header và lưu ý include kết thúc bằng generated.h ở cuối nhóm include; không sao chép toàn bộ Pawn vào fixture Actor của bài.
