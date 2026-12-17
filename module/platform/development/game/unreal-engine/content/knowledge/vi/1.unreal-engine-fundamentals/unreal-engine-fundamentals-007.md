# Chọn Blueprint, C++ hoặc kết hợp hai cách xây dựng gameplay

> **Trọng tâm bài học:** Chọn Blueprint, C++ hoặc mô hình kết hợp bằng ràng buộc của tính năng và người bảo trì, không bằng thứ hạng ngôn ngữ. **Nguyên tắc cốt lõi:** Chỉ một nơi được xác nhận và cập nhật trạng thái; phía trình bày nhận dữ liệu qua API rõ ràng và mọi quyết định tối ưu cần bằng chứng đo.

## Mục tiêu học tập

- Phân biệt lựa chọn ngôn ngữ với cách chia trách nhiệm của hệ thống gameplay.
- Chọn Blueprint, C++ hoặc mô hình kết hợp dựa trên yêu cầu và năng lực nhóm.
- Thiết kế một API nhỏ cho phép Blueprint sử dụng logic C++ mà không sửa trực tiếp trạng thái quan trọng.
- Mô tả cách kiểm chứng hành vi và hiệu năng trước khi chuyển logic giữa hai phía.

Trong Unreal Engine, chọn Blueprint hay C++ không phải là chọn giữa “làm thật” và “làm thử”. Cả hai đều có thể tham gia vào sản phẩm phát hành. Điều cần quyết định là phần nào của gameplay cần thay đổi nhanh, phần nào cần một hợp đồng ổn định, ai sẽ bảo trì chúng và bằng chứng nào cho thấy cần tối ưu.

Bài học thuộc phần **Nền tảng Unreal Engine** của module **GAME_UNREAL_ENGINE**. Ta dùng một trạm thu thập hiện vật trong trò chơi khám phá bảo tàng để so sánh ba cách triển khai. Tình huống chỉ có một người chơi; không bàn đến mạng, lưu game hay hệ thống vật phẩm hoàn chỉnh. Đầu ra là một quyết định kiến trúc nhỏ có thể giải thích được, kèm ví dụ ranh giới C++ và Blueprint.

Các ví dụ hướng đến Unreal Engine 5. Tên nút và vị trí một số mục trong Editor có thể khác theo phiên bản. Khi thực hành, chọn đúng phiên bản tài liệu Epic tương ứng với dự án, dùng toolchain phù hợp với phiên bản đó và không coi đoạn mã trong bài là một dự án đã được build sẵn.

## 1. Hai cách diễn đạt logic, không phải hai thế giới tách biệt

**Blueprint** diễn đạt logic bằng graph: sự kiện, lời gọi hàm, nhánh điều kiện, dữ liệu đầu vào và dữ liệu đầu ra. **C++** diễn đạt logic bằng mã nguồn văn bản. Một node Blueprint có thể gọi một hàm native của engine; một hàm C++ cũng có thể phát một sự kiện để Blueprint phản hồi.

Epic nêu ưu thế của Blueprint ở tốc độ thử ý tưởng và khả năng tiếp cận trực quan; C++ thuận lợi khi cần xây hệ thống, truy cập sâu hơn hoặc kiểm soát thuật toán. Không có một tỷ lệ chia cố định cho mọi dự án. Xem [Coding in Unreal Engine: Blueprint vs. C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus).

Ví dụ, thao tác “nộp một hiện vật” chứa ít nhất ba trách nhiệm:

1. Quyết định hiện vật có được chấp nhận hay không.
2. Cập nhật số lượng đã nhận và xác định đã đủ mục tiêu chưa.
3. Hiển thị ánh sáng, âm thanh hoặc dòng chữ chúc mừng.

Nếu gộp cả ba thành một graph lớn rồi hỏi có nên viết lại bằng C++ không, bạn đang quyết định ở mức quá thô. Ta có thể giữ bước 3 trong Blueprint, đưa bước 1 và 2 vào C++, hoặc triển khai cả ba bằng Blueprint nếu quy mô và nhân lực phù hợp.

Điểm quan trọng hơn ngôn ngữ là **nguồn sự thật duy nhất**: tại một thời điểm, chỉ một nơi chịu trách nhiệm xác nhận và cập nhật số lượng. Blueprint không nên giữ một bộ đếm cạnh tranh với bộ đếm C++.

## 2. Bắt đầu từ các câu hỏi quyết định

Trước khi tạo class, viết một mô tả ngắn cho tính năng:

- Nó có thường xuyên thay đổi theo thiết kế màn chơi không?
- Nó được dùng lại ở một nơi hay nhiều nơi?
- Ai cần chỉnh sửa hằng ngày? Người đó đọc được C++, Blueprint hay cả hai?
- Có dữ liệu hoặc quy tắc nào phải luôn nhất quán?
- Tính năng có cần API hiện không được đưa ra Blueprint không?
- Có vấn đề hiệu năng đã đo được hay mới chỉ là phỏng đoán?
- Nhóm có đủ khả năng build, debug và duy trì toolchain C++ không?

Bảng sau là **gợi ý quyết định cho bài học**, không phải hạn chế của engine:

| Tình huống trong dự án | Điểm xuất phát hợp lý | Điều kiện xem xét lại |
| --- | --- | --- |
| Thử một tương tác trong một buổi học | Blueprint Class | Graph phình to, lặp lại hoặc khó diễn đạt quy tắc |
| Designer cần thay mesh, âm thanh và màu thông báo thường xuyên | Blueprint hoặc lớp Blueprint con | Những thay đổi bắt đầu sửa cả quy tắc cốt lõi |
| Thuật toán dùng lại với nhiều dữ liệu và cần review mã chi tiết | C++ | API quá xa nhu cầu nội dung, khiến sửa nhỏ cũng phải chờ programmer |
| Có logic nền ổn định nhưng nhiều biến thể trình bày | C++ làm nền, Blueprint làm biến thể | Ranh giới khiến hai phía phải biết quá nhiều chi tiết của nhau |
| Một tính năng bị nghi ngờ làm giảm FPS | Đo trước, chưa quyết định viết lại | Trace chứng minh đoạn xử lý cụ thể vượt ngân sách |
| Cả nhóm chưa duy trì được C++ | Blueprint với phạm vi có kiểm soát | Có nhu cầu kỹ thuật rõ ràng và người chịu trách nhiệm C++ |

Không dùng bảng như thang xếp hạng. Một Blueprint Class nhỏ, rõ trách nhiệm có thể dễ bảo trì hơn một class C++ gom mọi thứ. Ngược lại, chuyển một graph rối thành vài hàm C++ nhưng vẫn giữ ranh giới dữ liệu sai không giải quyết được vấn đề thiết kế.

### Ví dụ quyết định bằng một câu

- “Dùng Blueprint cho thử nghiệm này vì cần đổi liên tục và chỉ có một người chỉnh.”
- “Dùng C++ cho quy tắc chấp nhận dữ liệu vì nhiều loại trạm phải tuân thủ cùng một hợp đồng.”
- “Dùng kết hợp vì programmer sở hữu trạng thái, còn designer cần đổi phản hồi trình bày mà không thay luật.”

Một câu có chủ thể, lý do và phạm vi như vậy hữu ích hơn câu “C++ chuyên nghiệp hơn”.

## 3. Khi chọn Blueprint làm cách triển khai chính

### 3.1. Trạm hiện vật chỉ bằng Blueprint

Tạo một Blueprint Class kế thừa Actor, đặt tên minh họa là `BP_CollectionStation`. Giữ trạng thái trong chính class này:

| Thành phần | Ý nghĩa |
| --- | --- |
| `RequiredCount` | Số lượng mục tiêu, chẳng hạn 3 |
| `CollectedCount` | Số lượng hiện tại, ban đầu 0 |
| `TryAcceptItem(Amount)` | Yêu cầu tăng số lượng, trả kết quả có thay đổi hay không |
| `HasReachedGoal()` | Truy vấn đã đủ mục tiêu chưa |
| `RefreshPresentation` | Cập nhật phần nhìn và thông báo |

Logic của `TryAcceptItem` có thể mô tả như sau:

```text
Required = Max(RequiredCount, 1)

Nếu Amount <= 0:
    Trả false

Nếu CollectedCount >= Required:
    Trả false

Remaining = Required - CollectedCount
Accepted = Min(Amount, Remaining)
CollectedCount = CollectedCount + Accepted
Gọi RefreshPresentation
Trả true
```

Ở cách này, Blueprint sở hữu cả luật và phần nhìn. Hãy đưa phép tính vào một function có tên rõ nghĩa, không rải phép tăng biến khắp Event Graph. Mỗi nơi nộp hiện vật phải đi qua function đó.

Blueprint Class thích hợp hơn việc chép logic này vào Level Blueprint của từng bản đồ, vì hành vi cần được dùng lại trên nhiều trạm. Epic phân biệt rõ phạm vi theo level của Level Blueprint và tính tái sử dụng của Blueprint Class trong [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine).

### 3.2. Giữ graph dễ đọc

Một graph dễ đọc cần thể hiện ý định, không chỉ có các dây được căn thẳng:

- Tên function diễn đạt hành vi: `TryAcceptItem` thay vì `DoLogic`.
- Các nhánh lỗi xuất hiện trước phép cập nhật trạng thái.
- Biến trung gian chỉ dùng trong function nên để ở phạm vi cục bộ.
- Phản hồi trình bày được gom thành một điểm gọi.
- Không có một nhánh thứ hai tự tăng `CollectedCount` để “sửa nhanh”.

Đây là các quy ước cho ví dụ. Chúng giúp người review lần theo một yêu cầu từ đầu đến cuối mà không cần nhớ vị trí của hàng chục node.

Blueprint không làm mất nhu cầu thiết kế thuật toán, kiểm tra dữ liệu, quản lý phụ thuộc hoặc kiểm thử. Nó thay cách biểu diễn logic, không tự loại bỏ lỗi nghiệp vụ.

## 4. Khi chọn C++ làm cách triển khai chính

C++ là lựa chọn hợp lý khi bạn cần đặt một hợp đồng dùng chung, muốn review logic bằng diff văn bản hoặc phải dùng chức năng native mà API Blueprint hiện tại không đáp ứng.

Trong ví dụ bảo tàng, một triển khai thiên về C++ có thể đặt logic trạm, component hiển thị và phản hồi trong class native. Tuy nhiên, điều đó cũng có nghĩa các thay đổi trình bày phải được thiết kế thành dữ liệu hoặc phải sửa mã. Không nên ghi cứng mọi mesh, màu sắc và thông điệp vào cùng một thuật toán chỉ vì đang dùng C++.

Phân biệt hai loại thay đổi:

| Thay đổi | Có thay luật không? | Nơi phù hợp trong thiết kế ví dụ |
| --- | --- | --- |
| Đổi mục tiêu từ 3 sang 5 hiện vật | Đổi cấu hình, không đổi thuật toán | Giá trị mặc định của loại trạm |
| Không nhận số lượng âm | Có, là quy tắc hợp lệ | Hàm chịu trách nhiệm cập nhật |
| Đổi thông báo hoàn thành | Không | Dữ liệu hoặc lớp trình bày |
| Thêm âm thanh cho trạm thuộc khu mới | Không | Blueprint biến thể |
| Cho phép nộp vượt mục tiêu để nhận thưởng | Có, thay hợp đồng | Thiết kế lại logic và ca kiểm tra |

Nếu chọn C++, bạn cần tính cả thời gian compile, cấu hình IDE, xử lý lỗi build và người bảo trì. Đó là chi phí của lựa chọn, không phải bằng chứng rằng C++ không phù hợp.

Đừng biến “C++ làm nền” thành “mọi class phải có một cặp C++ và Blueprint”. Một lớp chỉ chứa dữ liệu hay một hành vi nhỏ có thể không cần thêm tầng kế thừa.

## 5. Mô hình kết hợp: quy tắc ổn định bên dưới, phản hồi linh hoạt bên trên

Với trạm bảo tàng, ta chọn mô hình sau:

```mermaid
flowchart LR
    Request["Yêu cầu nộp hiện vật"] --> API["TryAcceptItem"]
    API --> Validate["C++ kiểm tra đầu vào"]
    Validate --> Reject["Từ chối: trạng thái không đổi"]
    Validate --> Update["C++ cập nhật bộ đếm"]
    Update --> Event["OnCollectionChanged"]
    Event --> BP["Blueprint chọn phản hồi"]
    BP --> View["Chữ, màu, âm thanh"]
```

Sơ đồ biểu diễn trách nhiệm, không phải danh sách node cần nối nguyên xi. Hai đường đi từ `Validate` tương ứng trường hợp không hợp lệ và trường hợp được chấp nhận.

### 5.1. Hợp đồng trước khi viết code

Đặt hợp đồng rõ ràng:

- Mục tiêu có hiệu lực ít nhất là 1.
- Bộ đếm bắt đầu ở 0 và không vượt mục tiêu.
- `Amount <= 0` bị từ chối.
- Một yêu cầu vượt phần còn thiếu chỉ được tính đến mục tiêu.
- `TryAcceptItem` trả `true` nếu bộ đếm thực sự tăng.
- Khi đã hoàn thành, mọi yêu cầu tiếp theo trả `false`.
- Mỗi lần tăng hợp lệ phát đúng một thông báo thay đổi.
- Blueprint được phản hồi thông báo, không tự đặt bộ đếm.

Với `RequiredCount = 3`, yêu cầu nộp 10 khi bộ đếm đang bằng 2 sẽ đưa bộ đếm thành 3, không thành 12. Giá trị trả về `true` nghĩa là “có cập nhật”, không có nghĩa toàn bộ 10 đơn vị đều được nhận. Nếu hệ thống kho cần biết số lượng thực nhận, hợp đồng nên trả thêm `AcceptedAmount`; ví dụ nhỏ này cố ý chưa có kho.

### 5.2. API nào đi qua ranh giới?

Trong Unreal, `UFUNCTION(BlueprintCallable)` cho phép Blueprint gọi function; `BlueprintPure` phù hợp cho truy vấn không làm đổi trạng thái; `BlueprintImplementableEvent` khai báo điểm để Blueprint cung cấp phản hồi. Nếu cần hành vi mặc định ở C++ và cho Blueprint ghi đè, có thể xem `BlueprintNativeEvent` cùng hàm `_Implementation`. Chi tiết tại [UFunctions](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine).

Trong bài này ta chỉ cần:

| API | Hướng gọi | Vai trò |
| --- | --- | --- |
| `TryAcceptItem` | Blueprint hoặc C++ → C++ | Thay đổi trạng thái qua một cổng duy nhất |
| `GetCollectedCount` | Blueprint hoặc C++ → C++ | Đọc bộ đếm |
| `GetRequiredCount` | Blueprint hoặc C++ → C++ | Đọc mục tiêu có hiệu lực |
| `HasReachedGoal` | Blueprint hoặc C++ → C++ | Đọc kết quả điều kiện |
| `OnCollectionChanged` | C++ → Blueprint | Thông báo để cập nhật phần nhìn |

Không cần công khai mọi biến. Một API nhỏ giúp giữ lời hứa của class dễ hơn một danh sách trường `BlueprintReadWrite` dài.

## 6. Sản phẩm mẫu: trạm hiện vật dùng C++ nền và Blueprint con

### 6.1. Chuẩn bị và giới hạn ví dụ

Tạo một C++ class kế thừa Actor bằng công cụ tạo class của phiên bản Editor đang dùng, đặt tên `CollectionStation`. Hai file bên dưới minh họa class đó.

Tên module trong ví dụ là **SampleGame**, vì vậy macro export là `SAMPLEGAME_API`. Đây là tên minh họa, không phải tên module của bạn. Khi đưa vào dự án, giữ macro export mà công cụ tạo class đã sinh cho module thực tế; đừng thay bằng `GAME_UNREAL_ENGINE` chỉ vì đó là mã định danh khóa học. Header `CollectionStation.generated.h` phải khớp tên file và nằm sau các include thông thường.

Ví dụ không tạo mesh, collision, input hay widget. Blueprint con sẽ bổ sung phần nhìn; yêu cầu nộp được gọi theo cách xác định trong phần thực hành. Không có xác nhận rằng mã này đã được build hoặc chạy trong môi trường của người học.

### 6.2. Header: khai báo hợp đồng

```cpp
// CollectionStation.h
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CollectionStation.generated.h"

UCLASS(Blueprintable)
class SAMPLEGAME_API ACollectionStation : public AActor
{
    GENERATED_BODY()

public:
    ACollectionStation();

    UFUNCTION(BlueprintCallable, Category = "Collection")
    bool TryAcceptItem(int32 Amount);

    UFUNCTION(BlueprintPure, Category = "Collection")
    int32 GetCollectedCount() const;

    UFUNCTION(BlueprintPure, Category = "Collection")
    int32 GetRequiredCount() const;

    UFUNCTION(BlueprintPure, Category = "Collection")
    bool HasReachedGoal() const;

protected:
    UFUNCTION(BlueprintImplementableEvent, Category = "Collection")
    void OnCollectionChanged(
        int32 CurrentCount,
        int32 RequiredCount,
        bool bCompleted);

private:
    UPROPERTY(
        EditDefaultsOnly,
        Category = "Collection",
        meta = (ClampMin = "1"))
    int32 RequiredCount = 3;

    UPROPERTY(VisibleInstanceOnly, Category = "Collection")
    int32 CollectedCount = 0;
};
```

`EditDefaultsOnly` dành cho cấu hình mặc định của class; `VisibleInstanceOnly` cho phép quan sát giá trị trên instance mà không mở quyền chỉnh bằng property editor. Khả năng chỉnh trong Details và khả năng truy cập từ Blueprint graph là hai chuyện khác nhau. Ở đây graph đọc thông qua các getter, không qua `BlueprintReadWrite`. Xem [Unreal Engine UProperties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties).

`ClampMin` hỗ trợ nhập liệu trong Editor, nhưng không thay việc bảo vệ logic lúc chạy. `GetRequiredCount` bên dưới vẫn bảo đảm mục tiêu có hiệu lực ít nhất là 1.

### 6.3. Source: một nơi cập nhật trạng thái

```cpp
// CollectionStation.cpp
#include "CollectionStation.h"

ACollectionStation::ACollectionStation()
{
    PrimaryActorTick.bCanEverTick = false;
}

int32 ACollectionStation::GetCollectedCount() const
{
    return CollectedCount;
}

int32 ACollectionStation::GetRequiredCount() const
{
    return FMath::Max(RequiredCount, 1);
}

bool ACollectionStation::HasReachedGoal() const
{
    return CollectedCount >= GetRequiredCount();
}

bool ACollectionStation::TryAcceptItem(int32 Amount)
{
    const int32 EffectiveRequiredCount = GetRequiredCount();

    if (Amount <= 0 || CollectedCount >= EffectiveRequiredCount)
    {
        return false;
    }

    const int32 Remaining = EffectiveRequiredCount - CollectedCount;
    const int32 AcceptedAmount = FMath::Min(Amount, Remaining);

    CollectedCount += AcceptedAmount;

    OnCollectionChanged(
        CollectedCount,
        EffectiveRequiredCount,
        HasReachedGoal());

    return true;
}
```

Thiết kế không cần `Tick`: trạng thái chỉ đổi khi có yêu cầu nộp. Phép cộng bị chặn bằng phần còn thiếu thay vì cộng trước rồi sửa lại. Với trạng thái do class này quản lý từ 0, phép cộng không vượt mục tiêu kiểu `int32`.

Không viết thân C++ cho `OnCollectionChanged` như một function thông thường trong ví dụ này: nó là `BlueprintImplementableEvent`. Việc đổi sang `BlueprintNativeEvent` là một thiết kế khác, cần triển khai phần mặc định đúng quy ước `_Implementation`.

### 6.4. Blueprint con chịu trách nhiệm phần nhìn

Sau khi build thành công trong dự án thực tế:

1. Tạo Blueprint con từ `CollectionStation`, đặt tên `BP_MuseumStation`.
2. Thêm Scene Component làm gốc nếu cần, rồi thêm một mesh và một Text Render Component để nhìn thấy trạm. Đặt tên text minh họa là `ProgressText`.
3. Trong Class Defaults, đặt `RequiredCount = 3`.
4. Cài đặt event `OnCollectionChanged` trong Blueprint con.
5. Từ các tham số event, tạo nội dung `CurrentCount / RequiredCount` bằng `Format Text`, sau đó gọi `Set Text` trên `ProgressText`.
6. Dùng `bCompleted` để chọn màu hoàn thành hoặc màu đang thu thập. Nếu thêm âm thanh hay Niagara, giữ chúng ở phần phản hồi này.
7. Trong `BeginPlay`, chủ động cập nhật text ban đầu bằng các getter. Event thay đổi không tự chạy khi bộ đếm chưa đổi.

Cách khởi tạo phần nhìn có thể dùng một function Blueprint riêng nhận ba giá trị và được gọi từ cả `BeginPlay` lẫn `OnCollectionChanged`. Không tăng bộ đếm trong function trình bày đó.

Một Actor C++ cơ sở và Blueprint con không phải hai trạm độc lập. Instance `BP_MuseumStation` vừa có trạng thái nền C++ vừa có phản hồi được cài trong Blueprint. Không cần tạo thêm một instance C++ ở cạnh nó để “liên kết hai phía”.

Epic cung cấp các ví dụ tạo class bằng ba cách trong [Class Creation Basics](https://dev.epicgames.com/documentation/en-us/unreal-engine/class-creation-basics-in-unreal-engine).

### 6.5. Đầu ra bàn giao và lý do thiết kế

Đầu vào của sản phẩm mẫu là mục tiêu mặc định 3, bộ đếm khởi tạo 0 và các yêu cầu có `Amount` kiểu `int32`. Bản bàn giao gồm `CollectionStation.h`, `CollectionStation.cpp`, Blueprint con `BP_MuseumStation` có mesh và text, cùng một level thử đặt instance của Blueprint con. Header/source ở trên là phần logic đầy đủ trong phạm vi đã nêu; graph ở mục 6.4 là phần trình bày và mục 7 quy định cách kiểm chứng đầu-cuối. Tạo một biến thể có mục tiêu 5 để kiểm tra khả năng thay nội dung mà không sửa thuật toán.

Ba quyết định cần ghi cùng sản phẩm:

1. **C++ sở hữu bộ đếm; Blueprint đọc qua getter.** Nhờ vậy, đổi màu hoặc text không mở thêm một đường tăng số lượng. Nếu cần luật mới, sửa hợp đồng tại `TryAcceptItem` rồi cập nhật các ca kiểm tra, thay vì đặt một nhánh sửa tạm trong widget.
2. **Dùng `BlueprintImplementableEvent` cho phản hồi, không dùng thêm một bộ đếm Blueprint.** Luật cập nhật xong mới gửi trạng thái sang phần nhìn; designer có thể đổi cách biểu diễn mà không viết lại phép tính. `BeginPlay` vẫn phải khởi tạo phần nhìn vì chưa có thay đổi để phát event.
3. **Mục tiêu là mặc định của loại trạm, không phải cấu hình tùy ý trên mỗi instance.** `EditDefaultsOnly` phù hợp khi mỗi Blueprint con định nghĩa một loại nội dung. Nếu thật sự cần từng instance có mục tiêu khác, phải đổi thiết kế cấu hình có chủ ý và kiểm tra lại, không bỏ qua hạn chế bằng một biến sao chép.

**Nhánh biên:** Khi mục tiêu là 3 và bộ đếm là 1, yêu cầu `Amount=10` chỉ nhận thêm 2, trả `true` và phát một thông báo; yêu cầu tiếp theo bị từ chối. Đây không phải hợp đồng của kho đồ: nếu caller cần trừ đúng số hiện vật đã nhận, `bool` chưa đủ thông tin. Hãy mở rộng API trả lượng thực nhận và bổ sung ca kiểm tra trước khi nối kho, không trừ toàn bộ 10 từ việc đọc `true`. Với `Amount=0` hoặc âm, không cập nhật và không phát thông báo. Không có dữ liệu thực thi trong bản minh họa này; các giá trị là kết quả mong đợi suy ra từ code.

## 7. Kiểm chứng tính năng từ đầu đến cuối

### 7.1. Bài chạy xác định, chưa cần input

Đặt một instance `BP_MuseumStation` vào level thử nghiệm. Để kiểm tra logic trước khi làm hệ thống tương tác, tạm gọi tuần tự các yêu cầu sau từ `BeginPlay` của chính Blueprint đó. Ghi lại giá trị trả về của từng lời gọi, bộ đếm và số lần event thay đổi chạy.

| Thứ tự | Lời gọi | Trả về dự kiến | Bộ đếm sau lời gọi | Tổng lần thông báo |
| --- | --- | --- | --- | --- |
| Ban đầu | Chưa gọi | Không áp dụng | 0 | 0 |
| 1 | `TryAcceptItem(-1)` | `false` | 0 | 0 |
| 2 | `TryAcceptItem(0)` | `false` | 0 | 0 |
| 3 | `TryAcceptItem(1)` | `true` | 1 | 1 |
| 4 | `TryAcceptItem(10)` | `true` | 3 | 2 |
| 5 | `TryAcceptItem(1)` | `false` | 3 | 2 |

Bảng là kết quả suy ra từ hợp đồng và mã minh họa, không phải log thực thi. Người học cần chạy dự án của mình để xác nhận.

Trong test tạm này, các lời gọi liên tiếp xảy ra trong cùng luồng thực thi; đừng kỳ vọng nhìn thấy từng trạng thái trung gian trên màn hình. Dùng breakpoint hoặc ghi log giá trị ở từng bước. Muốn quan sát bằng mắt, thêm một cơ chế gọi thủ công riêng; không thay quy tắc chỉ để kéo dài thời gian hiển thị.

### 7.2. Tiêu chí chấp nhận cho sản phẩm nhỏ

Trạm đạt yêu cầu bài thực hành khi:

- Một Blueprint con hiển thị trạng thái ban đầu `0 / 3`.
- Các yêu cầu không hợp lệ không làm đổi bộ đếm.
- Yêu cầu vượt phần còn thiếu đưa số lượng lên đúng mục tiêu.
- Sau khi hoàn thành, yêu cầu tiếp theo không làm phát lại phản hồi hoàn thành.
- Có thể tạo một Blueprint con khác với mục tiêu mặc định 5 và phần nhìn khác mà không sửa thuật toán C++.
- Hai instance đặt trong level có bộ đếm độc lập.
- Sau khi bỏ graph gọi thử, không còn cơ chế tự nộp hiện vật khi bắt đầu màn chơi.

Các tiêu chí này giúp phân biệt “graph compile được” với “tính năng tuân thủ hợp đồng”. Với sản phẩm thực tế, cần bổ sung kiểm thử đóng gói, vòng đời, quyền gọi và dữ liệu tương tác theo phạm vi của hệ thống.

### 7.3. Vì sao mô hình này đáng dùng?

Trong tình huống đã chọn, thay đổi màu, text, âm thanh hoặc hiệu ứng không yêu cầu sửa hàm cập nhật số lượng. Thay đổi luật nhận hiện vật lại có một nơi rõ ràng để sửa và kiểm tra.

Mô hình cũng có giá phải trả: programmer phải giữ API dễ dùng; designer phải hiểu lúc nào event được phát; nhóm phải duy trì toolchain C++. Nếu chỉ có một trạm thử nghiệm trong một buổi, chi phí đó có thể chưa đáng. Vì vậy, mô hình kết hợp là lời giải cho các ràng buộc cụ thể, không phải đáp án luôn đúng.

## 8. Hiệu năng: đo đoạn việc, không phán xét bằng tên ngôn ngữ

C++ không tự làm một hệ thống nhanh nếu hệ thống vẫn tìm toàn bộ Actor mỗi frame, tạo dữ liệu thừa hoặc tải tài nguyên sai lúc. Cũng không có một hệ số “Blueprint chậm hơn C++ bao nhiêu lần” áp dụng cho mọi graph.

Đối với trạm hiện vật, một yêu cầu chỉ xuất hiện khi người chơi nộp đồ. Trước khi tối ưu vài phép so sánh, hãy xác định số trạm, tần suất gọi và vấn đề quan sát được. Đừng thêm `Tick` để liên tục hỏi đã đủ số lượng chưa khi bạn đã biết chính xác điểm thay đổi.

Nếu có vấn đề, dùng một quy trình đo do nhóm thống nhất:

1. Chốt tình huống tái hiện, số lượng trạm và nền tảng đích.
2. Dùng cùng mức chất lượng, cùng bản build và dữ liệu đầu vào cho hai lần đo.
3. Thu trace, xem đoạn thời gian bị chậm và xác định phần việc liên quan.
4. Thay đổi một yếu tố, chẳng hạn gom các phép xử lý lặp vào một hàm native.
5. Đo lại, so cả thời gian và hành vi; giữ thay đổi chỉ khi có lợi ích phù hợp.

Unreal Insights có các công cụ phân tích trace; Timing Insights giúp xem và phân tích thời gian xử lý trong phiên ghi. Tham khảo [Timing Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/timing-insights-in-unreal-engine).

Đây là kế hoạch kiểm chứng, không phải kết quả benchmark. Nếu chưa thu được số liệu, ghi “chưa đo”, không ghi “đã tối ưu”.

## 9. Khi cần chuyển từ Blueprint sang mô hình kết hợp

Không cần viết lại cả dự án. Bắt đầu bằng một phần có ranh giới đủ rõ:

1. Chụp lại hành vi hiện tại bằng một bảng đầu vào và đầu ra.
2. Chọn một function có trách nhiệm cụ thể, ví dụ kiểm tra và cập nhật số lượng.
3. Thiết kế chữ ký API, cách báo lỗi và nơi sở hữu trạng thái.
4. Chuyển phần tính toán đó vào C++, giữ phản hồi trình bày ở Blueprint.
5. Thay graph cũ bằng một lời gọi API mới.
6. Xóa đường cập nhật cũ sau khi đã kiểm tra tương đương.
7. Kiểm tra lại các Blueprint con và các tham chiếu có liên quan.
8. Chạy lại bài kiểm tra trên bản build phù hợp với nền tảng đích.

Đừng giữ hai đường xử lý đều hoạt động rồi chỉ tắt một nhánh bằng một biến tạm khó nhìn thấy. Khi một yêu cầu vô tình gọi cả đường cũ và đường mới, bộ đếm có thể tăng hai lần dù từng function riêng lẻ đều có vẻ đúng.

Blueprint Header View có thể giúp tạo phần khai báo C++ từ một Blueprint, nhưng không tự chuyển đầy đủ thân logic thành C++. Khi dùng công cụ chuyển đổi, vẫn phải kiểm tra hành vi và tham chiếu; không coi nó là nút bấm hoàn thành việc tái thiết kế. Xem phần chuyển đổi trong [Coding in Unreal Engine: Blueprint vs. C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus).

### Một bản ghi quyết định ngắn

```text
Tính năng:
Trạm thu thập hiện vật cho nhiều khu bảo tàng.

Ràng buộc:
Programmer bảo trì quy tắc.
Designer thay mục tiêu mặc định và phản hồi trình bày.
Một người chơi, chưa có kho hoặc lưu game.

Quyết định:
C++ giữ bộ đếm, điều kiện hợp lệ và thao tác cập nhật.
Blueprint con chọn thành phần hiển thị và xử lý event thay đổi.

Không chọn:
Cả hai phía cùng ghi bộ đếm.
Một class C++ khác nhau cho mỗi kiểu màu hoặc âm thanh.

Bằng chứng cần có:
Bảng đầu vào/đầu ra đúng.
Hai biến thể không cần sửa thuật toán.
Chưa có kết luận hiệu năng khi chưa đo.

Xem xét lại khi:
Có kho cần trả số lượng nhận thực tế, có mạng hoặc có lưu game.
```

Ghi rõ điều chưa hỗ trợ giúp quyết định không bị dùng sai ngoài phạm vi.

## 10. Lỗi thường gặp và cách sửa

| Cách làm sai | Biểu hiện | Nguyên nhân hoặc hệ quả thực tế | Cách sửa và điểm kiểm chứng |
| --- | --- | --- | --- |
| Chọn C++ chỉ vì muốn “nâng cấp” | Sửa màu cũng phải đổi mã | Phần trình bày bị ghi cứng cùng luật; vòng thử nội dung phải chờ compile | Giữ luật ổn định trong C++, đưa màu/text ra dữ liệu hoặc Blueprint con; đổi màu thử và xác nhận không sửa `TryAcceptItem` |
| Cho Blueprint ghi trực tiếp mọi trạng thái | Bộ đếm có giá trị ngoài hợp đồng | Một setter không kiểm tra đầu vào có thể bỏ qua giới hạn và thông báo | Sai: graph tự `Set CollectedCount`. Đúng: gọi `TryAcceptItem`, đọc bằng getter; thử yêu cầu âm và vượt mục tiêu |
| Trộn trạng thái và trình bày | Đổi text vô tình tăng số lượng | Refresh giao diện bị dùng như thao tác nộp; gọi lại UI cũng đổi luật | `RefreshPresentation` chỉ nhận/đọc trạng thái; gọi refresh hai lần và xác nhận bộ đếm không đổi |
| Dùng Level Blueprint cho mọi trạm | Bản đồ mới phải chép graph | Nhiều bản logic riêng dễ sửa lệch nhau | Đưa hành vi dùng lại vào class; đặt hai instance hoặc dùng hai level và kiểm tra cùng hợp đồng |
| Dùng `BlueprintPure` cho thao tác cập nhật | Truy vấn làm thay trạng thái bất ngờ | Caller tưởng đang đọc; số lần đánh giá truy vấn không nên quyết định số hiện vật | Đánh dấu truy vấn thuần cho getter, lệnh cập nhật dùng `BlueprintCallable`; lần theo dây thực thi của một lần nộp |
| Gắn mọi việc vào `Tick` | Hằng frame vẫn hỏi một giá trị không đổi | Công việc lặp thừa tăng theo số instance; dễ phát phản hồi hoàn thành nhiều lần | Chỉ gửi thông báo ở điểm cập nhật thành công; đếm event ở trạng thái hoàn thành khi không có yêu cầu mới |
| Hiểu `BlueprintCallable` là quyền mạng | Tưởng gọi từ client đã tự cập nhật server | Specifier cho phép gọi từ graph, không tự tạo RPC hay xác nhận phía server | Giữ ví dụ này một người chơi; khi thêm mạng phải thiết kế authority/RPC riêng, không tuyên bố API hiện tại đã xử lý mạng |
| Quên trạng thái hiển thị ban đầu | Trạm trống text đến lần nộp đầu | Event chỉ phát khi trạng thái tăng, không tự khởi tạo UI | Gọi cùng function trình bày từ `BeginPlay` bằng các getter; kiểm tra `0 / 3` trước yêu cầu đầu tiên |
| Hai đường cũ và mới cùng hoạt động | Một lần tương tác tăng hai lần | Migration giữ cả graph cũ và API mới trên cùng đường gọi | Theo dõi caller, bỏ đường cập nhật cũ sau kiểm tra tương đương; một yêu cầu hợp lệ chỉ có một lần tăng và một event |
| Báo nhanh hơn nhưng không có trace | Chỉ thấy graph ngắn hơn | Nhầm độ ngắn biểu diễn với chi phí thực thi; không biết nút thắt thật | Ghi “chưa đo” hoặc so trace cùng cảnh/build/cấu hình trước và sau; không cam kết tăng FPS từ tên ngôn ngữ |
Các lỗi trong bảng là điểm cần kiểm tra, không phải khẳng định chúng chắc chắn xảy ra trong dự án của bạn.

## 11. Bài thực hành

Làm độc lập từng bài. Ghi giả định khi dữ kiện chưa đủ; không biến kết quả suy luận từ code thành log đã chạy.

### Bài 1: chọn cách bắt đầu

Một người học muốn trong hai giờ thử ba cách hiển thị kết quả khi nhấn vào một bảng thông tin. Chưa có quy tắc phức tạp, chưa cần thư viện ngoài và chỉ người đó chỉnh sửa.

Hãy chọn Blueprint, C++ hoặc kết hợp. Đầu ra là hai câu: vì sao chọn và điều kiện cụ thể nào khiến bạn xem xét lại. Không được dùng “chuyên nghiệp hơn” làm lý do.

### Bài 2: đọc hợp đồng trước khi nhìn graph

Trạm có mục tiêu 5, bộ đếm bắt đầu ở 0. Lần lượt gọi `TryAcceptItem(2)`, `TryAcceptItem(-3)`, `TryAcceptItem(9)` và `TryAcceptItem(1)`.

Nộp bảng bốn dòng gồm giá trị trả về, bộ đếm sau mỗi bước và tổng số thông báo tính đến bước đó. Giải thích riêng việc chỉ nhận một phần ở bước 3 và việc không phát thông báo ở bước 4.

### Bài 3: thiết kế biến thể không đổi luật

Tạo hai loại trạm: một loại mục tiêu 3 dùng text xanh khi hoàn thành, loại khác mục tiêu 5 dùng text vàng. Giữ nguyên `TryAcceptItem` và `EditDefaultsOnly` trong header mẫu.

Đầu ra gồm tên hai Blueprint con, nơi đặt mục tiêu, graph hoặc mô tả luồng khởi tạo/cập nhật text và bảng dự kiến sau khi mỗi trạm nhận lần lượt 2 rồi 2 hiện vật. Nêu bước kiểm tra để chứng minh hai instance không chia sẻ bộ đếm. Không sửa mục tiêu trực tiếp trên instance qua Details để thay cho cấu hình class.

### Bài 4: bảo vệ quyết định chuyển đổi

Một teammate đề nghị đổi toàn bộ graph sang C++ vì mức FPS giảm khi tăng số trạm. Hiện chưa có trace chứng minh chi phí đến từ thuật toán nhận hiện vật.

Viết lại đề nghị thành một công việc có thể kiểm chứng. Nộp một phiếu gồm: tình huống tái hiện, yếu tố giữ cố định, dữ liệu cần thu, tiêu chí chọn phần chuyển đổi, bài kiểm tra tương đương hành vi và điều kiện giữ hoặc bỏ thay đổi. Ghi rõ điều chưa được kết luận nếu chưa đo.

## 12. Câu hỏi tự kiểm tra

1. Một instance Blueprint con của `ACollectionStation` có cần một Actor C++ khác ở bên cạnh để giữ bộ đếm không? Vì sao?
2. `BlueprintCallable` và `BlueprintImplementableEvent` khác nhau về hướng sử dụng trong ví dụ này thế nào?
3. `EditDefaultsOnly` có đồng nghĩa với “mọi Blueprint graph được ghi trực tiếp biến” không? Hai loại quyền nào cần phân biệt?
4. Tại sao một lần gọi `TryAcceptItem(10)` trả `true` chưa đủ để caller trừ 10 hiện vật khỏi kho?
5. Vì sao text ban đầu vẫn phải được khởi tạo dù đã có `OnCollectionChanged`?
6. Khi chuyển một Blueprint sang C++, Blueprint Header View đã chuyển luôn thân thuật toán và bảo đảm mọi tham chiếu còn đúng chưa?

## 13. Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Blueprint là điểm xuất phát hợp lý vì ràng buộc chính là vòng thử nhanh và phạm vi nhỏ. Nếu sau đó nhiều loại bảng dùng cùng thuật toán khó bảo trì hoặc cần API native, mới xem xét đưa phần phù hợp sang C++. Không cần thêm C++ chỉ để có đủ hai công nghệ; mô hình kết hợp chưa có lợi ích rõ trong dữ kiện ban đầu.

**Bài 2.**

| Bước | Yêu cầu | Giá trị trả về | Bộ đếm | Tổng thông báo |
| --- | --- | --- | --- | --- |
| 1 | `TryAcceptItem(2)` | `true` | 2 | 1 |
| 2 | `TryAcceptItem(-3)` | `false` | 2 | 1 |
| 3 | `TryAcceptItem(9)` | `true` | 5 | 2 |
| 4 | `TryAcceptItem(1)` | `false` | 5 | 2 |

Bước 2 bị chặn trước khi cập nhật vì số lượng âm. Bước 3 chỉ còn thiếu 3 nên nhận 3, không nhận cả 9; `true` báo có tăng trạng thái. Bước 4 bị chặn vì đã hoàn thành, do đó không phát thêm event. Nếu thiết kế của bạn cho ra kết quả khác, cần xác định bạn đang dùng hợp đồng khác hay có lỗi cập nhật; đây là bảng suy luận, chưa phải bằng chứng đã chạy.

**Bài 3.** Có thể dùng `BP_StationGreen3` và `BP_StationGold5`, cùng kế thừa `ACollectionStation`. Đặt mục tiêu 3 và 5 ở Class Defaults của từng Blueprint con; `EditDefaultsOnly` không cho sửa riêng property này trên từng instance trong Details. Function trình bày nhận ba giá trị trạng thái, chọn màu hoàn thành tương ứng, được gọi từ cả `BeginPlay` và `OnCollectionChanged`; function này không tăng bộ đếm.

| Trạm | Ban đầu | Sau yêu cầu 2 thứ nhất | Sau yêu cầu 2 thứ hai |
| --- | --- | --- | --- |
| Xanh, mục tiêu 3 | `0 / 3` | `2 / 3` | `3 / 3`, hoàn thành xanh |
| Vàng, mục tiêu 5 | `0 / 5` | `2 / 5` | `4 / 5`, chưa hoàn thành |

Để chứng minh độc lập, khởi động lại level thử, chỉ gọi trạm xanh một lần với `Amount=2`, rồi đọc cả hai getter: xanh là 2, vàng vẫn 0. Việc hai class dùng cùng thuật toán không có nghĩa hai instance dùng chung bộ đếm.

**Bài 4.** Phiếu hợp lý có thể là:

- **Tái hiện:** Dùng một level, tuyến tương tác và dãy số lượng trạm cố định; ghi phiên bản engine, nền tảng và loại build.
- **Giữ cố định:** Cảnh, asset, cấu hình chất lượng, thiết bị, đầu vào và phạm vi thời gian so sánh; không đổi cả mesh lẫn thuật toán trong cùng phép so.
- **Thu dữ liệu:** Trace cho thấy phần việc tốn thời gian khi thêm trạm; phân biệt logic, phần nhìn và tải tài nguyên. Ghi số liệu thực tế hoặc “chưa đo”.
- **Chọn phần chuyển:** Chỉ đề xuất chuyển đoạn logic lặp được trace xác nhận là nút thắt, có API và một chủ sở hữu trạng thái rõ; không chọn cả dự án chỉ vì FPS giảm.
- **Tương đương hành vi:** Chạy lại bảng từ chối đầu vào âm/0, nhận đủ, nhận vượt, đã hoàn thành; đối chiếu cả bộ đếm lẫn số event trước và sau.
- **Quyết định:** Giữ thay đổi khi hành vi đúng và lợi ích đo được đáp ứng ngân sách nhóm đã chốt; nếu không, bỏ hoặc điều tra tiếp. Chưa có trace thì chưa kết luận đổi ngôn ngữ sẽ tăng FPS.

Như vậy đề nghị trở thành công việc có đầu vào, bằng chứng và điều kiện dừng, thay vì một cuộc viết lại không có tiêu chí nghiệm thu.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Instance Blueprint con đã kế thừa trạng thái và logic C++ của class nền. Tạo thêm một Actor C++ độc lập sẽ tạo thêm một đối tượng, không tự “nối” trạng thái giữa hai phía.
2. **`BlueprintCallable` mở một function cho graph gọi; `BlueprintImplementableEvent` mở điểm phản hồi để Blueprint triển khai.** Trong ví dụ, graph yêu cầu cập nhật qua `TryAcceptItem`, còn C++ sau khi cập nhật gọi `OnCollectionChanged` để phần nhìn phản ứng. Hai specifier không thay thế cùng một trách nhiệm.
3. **Không.** `EditDefaultsOnly` kiểm soát việc chỉnh property trong property editor ở cấp mặc định; `BlueprintReadOnly` hoặc `BlueprintReadWrite` liên quan khả năng đọc/ghi trong graph. Bài dùng getter và không mở một setter tùy ý cho bộ đếm, nhờ đó giữ hợp đồng cập nhật.
4. **Vì `true` chỉ xác nhận có tăng, không báo đã nhận trọn yêu cầu.** Khi còn thiếu 2, yêu cầu 10 chỉ tăng 2. Caller của kho cần lượng thực nhận hoặc một kết quả giàu thông tin hơn để tránh trừ thừa.
5. **Vì event chỉ chạy khi có cập nhật được chấp nhận.** Ban đầu bộ đếm là 0 nhưng chưa có lần tăng nào; `BeginPlay` phải dùng getter để hiển thị trạng thái ban đầu mà không giả lập một lần nộp.
6. **Chưa.** Blueprint Header View hỗ trợ tạo khai báo header; thân xử lý phải được chuyển vào C++ và tham chiếu có thể phải cập nhật. Vẫn cần kiểm tra logic, Blueprint con và hành vi sau chuyển đổi, không coi công cụ là bằng chứng hoàn tất migration.

</details>

## 14. Checklist nghiệm thu

- [ ] Viết được một quyết định chọn Blueprint, C++ hoặc kết hợp kèm ràng buộc và điều kiện xem xét lại.
- [ ] Xác định được class/instance duy nhất sở hữu bộ đếm; graph trình bày không có đường tự tăng hoặc đặt lại bộ đếm.
- [ ] Giữ macro export đúng module dự án và `CollectionStation.generated.h` đúng tên, sau các include thông thường.
- [ ] Phân biệt được lệnh `TryAcceptItem`, các getter và event phản hồi; không dùng truy vấn thuần để cập nhật trạng thái.
- [ ] Đặt mục tiêu ở Class Defaults phù hợp `EditDefaultsOnly`; không nhầm quyền chỉnh trong Details với quyền ghi trong graph.
- [ ] Ghi kết quả kiểm tra đầu vào âm và 0: bộ đếm không đổi, trả `false`, số event không tăng.
- [ ] Kiểm tra yêu cầu vượt phần còn thiếu và yêu cầu sau hoàn thành: không vượt mục tiêu, không phát lại event khi từ chối.
- [ ] Xác nhận phần nhìn có trạng thái ban đầu và hai Blueprint con thay màu/mục tiêu mà không sửa thuật toán; hai instance có bộ đếm riêng.
- [ ] Loại bỏ graph gọi thử và đường cập nhật cũ trước khi bàn giao tương tác; chỉ còn một đường cập nhật chủ động.
- [ ] Ghi riêng bảng suy luận, kết quả chạy thực tế và trace; không báo đã build, đã đạt hay đã tối ưu khi chưa có bằng chứng tương ứng.

## 15. Kết luận

Chọn Blueprint khi nó giúp người chịu trách nhiệm thay đổi gameplay nhanh và rõ ràng. Chọn C++ khi có lý do cụ thể về API, hợp đồng dùng chung, thuật toán hoặc công cụ bảo trì. Chọn kết hợp khi hai nhóm thay đổi khác nhau cần một ranh giới ổn định.

Trong trạm bảo tàng, lựa chọn kết hợp có ý nghĩa vì C++ giữ một nguồn sự thật và Blueprint nhận dữ liệu để trình bày. Nếu thay đổi ràng buộc, lựa chọn cũng có thể thay đổi. Điều cần giữ là hợp đồng có thể kiểm tra, quyền sửa trạng thái rõ ràng và kết luận hiệu năng dựa trên số liệu.

## Tài liệu tham khảo

- [Coding in Unreal Engine: Blueprint vs. C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus): so sánh và các cách kết hợp.
- [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine): tổ chức Blueprint, phạm vi và tái sử dụng.
- [UFunctions](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine): các specifier ở ranh giới C++ và Blueprint.
- [Unreal Engine UProperties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties): cấu hình property trong Editor và khả năng truy cập.
- [Class Creation Basics](https://dev.epicgames.com/documentation/en-us/unreal-engine/class-creation-basics-in-unreal-engine): ví dụ ba cách tạo class.
- [Timing Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/timing-insights-in-unreal-engine): phân tích thời gian từ trace.
