# Đặt Gameplay Tags và truy vấn nhóm khả năng thay cho chuỗi tên tùy ý

> **Trọng tâm bài học:** Một hiện vật có thể hỗ trợ phụ đề, lời thuyết minh và tương tác chạm cùng lúc; đặt một chuỗi tên như “loại đặc biệt” không diễn đạt được những khả năng độc lập ấy. **Nguyên tắc cốt lõi:** Tách từ điển, dữ kiện gắn trên đúng chủ thể và policy lựa chọn; phép khớp tag chỉ trả lời điều kiện của catalog hiện hành, không tự cấp quyền thao tác hoặc xác nhận media thực đã sẵn sàng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế cây Gameplay Tags theo ý nghĩa ổn định, không theo tên widget hoặc tên một instance trong level.
2. Phân biệt một tag đã đăng ký, một tag được gắn tường minh và một quan hệ khớp qua tag cha.
3. Chọn phép kiểm tra chính xác hoặc phân cấp theo hợp đồng của dữ liệu.
4. Ghép All, Any và No thành một điều kiện chọn hiện vật, đọc được điều kiện đó như biểu thức logic.
5. Xử lý container rỗng, biểu thức không có phần tử và query chưa được tạo mà không mặc định chúng cùng nghĩa.
6. Xây một bộ đánh giá tự chứa, có validation trước commit, output rỗng xác định khi lỗi và bài thử không phụ thuộc widget.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Dữ liệu gameplay**, module Unreal Engine với Blueprint và C++. Phòng triển lãm ảo cần chọn các quầy đang sẵn sàng và có kênh trình bày phù hợp. Caption/audio/touch là dữ liệu minh họa, không phải chứng nhận accessibility.

Mốc tích hợp đề xuất: **UE 5.6**, project C++ Blank `GalleryTagsLab`; API C++ dẫn riêng theo **5.5** khi cần chữ ký. Đối chiếu header engine thực tế trước build.

**Bằng chứng:** Mã và oracle dưới đây **chưa build, chưa chạy Automation, PIE hoặc packaged**. Mọi kết quả là kỳ vọng cần kiểm chứng.

Ca chỉ có tối đa tám hàng trong bộ nhớ và native tags cố định; không có mạng, GAS, SaveGame, Asset Manager hoặc query do người chơi author. Actor adapter chạy game thread/Standalone; model không biết UI. Tags không tự tải media, xác nhận thiết bị hoặc cho phép bỏ qua kiểm tra thao tác thật.

## 2. Chọn tag cho dữ kiện, không thay mọi giá trị bằng nhãn

Chuỗi `AccessibleTouchReady` trộn trạng thái sử dụng, phương thức trình bày và phương thức nhập. Khi có thêm narration, trạng thái bảo trì hoặc tên hiển thị tiếng Việt, các tổ hợp và phép so chuỗi phát triển ngoài kiểm soát. Gameplay Tags giúp tách những trục độc lập ấy.

Không phải mọi string hoặc enum đều sai. ID `GLASS` là FName để định danh hàng; FText dành cho nhãn hiển thị; enum vẫn phù hợp với một state machine đóng. Ca dùng state tags để minh họa validation, không khẳng định mọi state nên đổi sang tag.

| Câu hỏi | Dữ liệu trong ca |
|---|---|
| Hàng nào? | ID GLASS |
| Người xem đọc gì? | FText riêng ở UI |
| Quầy cung cấp gì? | Container capability tags |
| Quầy đang ở đâu trong vòng đời? | Chính xác một state lá |
| Luật chọn đòi gì? | Query có cấu trúc |

Tag không mang phần trăm tiến độ, transform hay GUID của từng khách. Một tag dùng chung biểu diễn ý nghĩa ổn định; một ID nhận diện một thực thể. Đừng tạo hàng nghìn tag theo tên khách để tránh thiết kế dữ liệu.

## 3. Từ điển, container và phân cấp là ba lớp

### 3.1. Từ điển khai báo nhãn được biết

Một FGameplayTag hợp lệ đến từ hệ thống tag của Unreal. Ca dùng các nhãn native cố định, không so chuỗi rồi tự coi đó là tag. Hướng dẫn Epic 5.6 trình bày các nguồn khai báo và dependency GameplayTags. Bài chọn macro trong NativeGameplayTags.h làm nguồn duy nhất cho ca. [Gameplay Tags — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-gameplay-tags-in-unreal-engine?application_version=5.6)

```text
Exhibit
├── Capability
│   ├── Caption.Text
│   ├── Audio.Narration
│   └── Input.Touch
└── State
    ├── Ready
    ├── Closed
    └── Maintenance
```

Capability được khai báo riêng cho bài thử phân cấp, nhưng hàng sản phẩm không được gắn tag cha đó thay các lá. “Có khả năng nào đó” không chứng minh có caption hoặc touch. Dấu chấm trong cây trên vẫn phân chia từng cấp, chẳng hạn Caption là cha của Text.

### 3.2. Container thuộc đúng chủ thể

Container của GLASS mô tả GLASS, không mặc định là container của người chơi hoặc toàn World. Catalog công bố khả năng hiện vật; lựa chọn khách quyết định policy. Gộp hai phía có thể làm tag của người yêu cầu tự thỏa mãn yêu cầu.

Model giữ các giá trị tag, không giữ pointer Actor. Snapshot chỉ trả ID được chọn. Muốn thao tác với quầy thật phải resolve ID tới instance hiện hành và kiểm tra lại state; kết quả lọc cũ không là quyền vĩnh viễn.

### 3.3. Khớp phân cấp có hướng

Có tag lá không có nghĩa mọi phép so chính xác với tag cha đều đúng:

```text
Nguồn có Exhibit.Capability.Caption.Text

HasTag(Exhibit.Capability)      -> kỳ vọng true
HasTagExact(Exhibit.Capability) -> kỳ vọng false
HasTagExact(...Caption.Text)    -> kỳ vọng true
```

Chiều ngược lại không được suy ra. Nguồn chỉ có `Exhibit.Capability` không chứng minh có `...Caption.Text`. API HasTag mô tả phép xét cha; HasTagExact chỉ nhận sự hiện diện tường minh. [HasTag — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasTag?application_version=5.5), [HasTagExact — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasTagExact?application_version=5.5)

Không thay phép tag bằng StartsWith: prefix không xác nhận từ điển hay đúng cấp. Ngược lại, trường cần đúng state lá không nên nhận mọi nhãn thuộc State như đủ hợp lệ.

## 4. Đọc All, Any, No và các nghĩa khác nhau của rỗng

### 4.1. Nhóm yêu cầu khác với nguồn

Nguồn là container hiện vật; nhóm cần kiểm tra là các tag trong điều kiện. Không đảo hai phía.

| Nhóm | Nghĩa | Ví dụ |
|---|---|---|
| All | Mọi yêu cầu được thỏa mãn | Ready và Caption và Touch |
| Any | Ít nhất một yêu cầu thỏa mãn | Caption hoặc Audio |
| No | Không yêu cầu nào thỏa mãn | Không Closed và không Maintenance |

No(Caption,Audio) khác NOT All(Caption,Audio). Nguồn chỉ có Caption cho All=false, Any=true, No=false nhưng NOT All=true. Muốn diễn đạt “không đồng thời hai nhãn”, hãy viết bảng chân trị thay vì chọn node gần văn nói nhất.

API HasAll/HasAny nêu khác biệt khi nhóm yêu cầu rỗng; một true của HasAll(empty) không chứng minh nguồn có dữ liệu. [HasAll — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasAll?application_version=5.5), [HasAny — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasAny?application_version=5.5)

### 4.2. Query lồng biểu thức, không phải chuỗi điều kiện

Một `FGameplayTagQuery` cho phép một gốc kết hợp nhiều nhánh. Sản phẩm dùng hai cây được kiểm soát:

```text
READABLE:
ALL expressions
├── ALL tags: Ready
├── ANY tags: Caption.Text, Audio.Narration
└── NO tags: Closed, Maintenance

TOUCH_CAPTION:
ALL expressions
├── ALL tags: Ready, Caption.Text, Input.Touch
└── NO tags: Closed, Maintenance
```

Cây đầu không yêu cầu touch. Cây sau không chấp nhận audio thay caption vì thao tác được thiết kế có nhãn văn bản đi kèm. Đó là quyết định của ca học tập, không phải định nghĩa phổ quát của tính tiếp cận.

API Query phân biệt nhóm tag và nhóm biểu thức; cấu trúc expression hỗ trợ các phép AddTag và AddExpr. Khi dùng overload nhận tham chiếu expression, bài tạo biến local có tên để tránh phụ thuộc cách binding temporary của compiler. [FGameplayTagQuery — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagQuery?application_version=5.5), [FGameplayTagQueryExpression — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagQueryExpression?application_version=5.5)

### 4.3. Ba nghĩa của rỗng

Phân biệt **nguồn không tag**, **expression có kiểu nhưng không phần tử** và **query mặc định chưa có nội dung**. Wrapper của ca từ chối query mặc định bằng EMPTY_QUERY trước Matches; không dựa vào hành vi mặc định của engine.

| Expression đã tạo | Nguồn rỗng | Nguồn GLASS |
|---|---:|---:|
| AnyTagsMatch không tag | false | false |
| AllTagsMatch không tag | true | true |
| NoTagsMatch không tag | true | true |

AllExprMatch/NoExprMatch không con cũng đúng theo quy tắc rỗng; AnyExprMatch không con không có nhánh thành công. Đây là các phép chẩn đoán, không là policy sản phẩm.

IsEmpty chỉ kiểm tra nội dung query. AllTagsMatch không tag có thể có cấu trúc nhưng quá rộng. Nếu cho designer author query asset, cần review ý nghĩa cùng golden cases; không chỉ kiểm tra IsEmpty. [IsEmpty — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/GameplayTags/FGameplayTagQuery/IsEmpty?application_version=5.5)

## 5. Sản phẩm mẫu: bộ chọn khả năng GalleryTagRoutes

### 5.1. Dữ kiện cố định

Mỗi hàng có ID duy nhất, tập capability lá và chính xác một state lá:

| ID | Capability tường minh | State |
|---|---|---|
| GLASS | Caption.Text, Input.Touch | Ready |
| BELL | Audio.Narration | Ready |
| TEXTILE | Caption.Text, Audio.Narration | Ready |
| KIOSK | Caption.Text, Input.Touch | Maintenance |

Bảng viết tắt; mã dùng tên đầy đủ đã đăng ký.

Policy 0 READABLE và policy 1 TOUCH_CAPTION dùng đúng hai cây ở mục 4.2.

Ba bộ dữ liệu hợp lệ và một bộ sai được tạo bằng mã:

- **Case 0:** đúng bảng trên.
- **Case 1:** như Case 0, riêng BELL chuyển sang Closed.
- **Case 2:** từ Case 0, BELL thêm Caption và Touch, KIOSK chuyển sang Ready.
- **Case 3:** cố ý trùng ID ở hàng cuối; bị từ chối trước commit.

Không cộng dồn Case 1 rồi Case 2. Mỗi case được dựng mới từ dữ kiện cố định. Việc gọi LoadCase(2) sau LoadCase(1) không giữ state Closed của BELL từ Case 1.

### 5.2. Quyền sở hữu và output

Model không biết World hay Widget. Actor giữ catalog cùng Revision. LoadCase hợp lệ thay catalog và tăng Revision; input lỗi giữ catalog/Revision trước đó.

Evaluate trả bool, lỗi kỹ thuật và snapshot gồm Revision, policy, số hàng, ID khớp. True với danh sách rỗng là phép lọc hợp lệ không tìm thấy hàng. False nghĩa không có output để dùng; snapshot reset để không còn ID của lần trước. Không dùng Num()==0 thay bool.

### 5.3. Tiêu chí chấp nhận baseline

Ở một Actor mới, sau LoadCase(0):

1. Revision=1, số hàng=4.
2. Evaluate(0) thành công, IDs theo thứ tự GLASS/BELL/TEXTILE.
3. Evaluate(1) thành công, chỉ có GLASS.
4. Evaluate(99) thất bại, output mặc định, không đổi catalog.
5. LoadCase(3) thất bại, Revision vẫn 1 và hai phép lọc trước vẫn có cùng kết quả.
6. LoadCase(1) thành công, Revision=2, READABLE chỉ GLASS/TEXTILE.
7. LoadCase(2) thành công, Revision=3, READABLE có cả bốn; TOUCH_CAPTION có GLASS/BELL/KIOSK.
8. EndPlay thu quyền dùng adapter; caller không giữ pointer Actor cũ để gọi tiếp.

### 5.4. Luồng thực hiện

```mermaid
flowchart TD
    A["Yêu cầu LoadCase"] --> B{"Đúng context và chỉ số case?"}
    B -->|Không| C["Từ chối, giữ catalog cũ"]
    B -->|Có| D["Dựng mảng candidate mới"]
    D --> E{"Schema hàng hợp lệ?"}
    E -->|Không| C
    E -->|Có| F["Commit mảng và tăng Revision"]
    F --> G["Yêu cầu Evaluate policy"]
    G --> H{"Policy được biết và query không rỗng?"}
    H -->|Không| I["Output mặc định và lỗi"]
    H -->|Có| J{"Catalog hợp lệ?"}
    J -->|Không| I
    J -->|Có| K["Matches từng hàng, giữ thứ tự"]
    K --> L["Trả snapshot ID theo Revision"]
    L --> M["UI chỉ trình bày"]
    M --> N["Thao tác thật phải kiểm tra lại hiện hành"]
```

Sơ đồ không mô tả tải media hoặc bảo mật. Nó chỉ nối validation, commit catalog và phép đọc. Hai bước LoadCase/Evaluate độc lập; nếu caller thay catalog giữa hai lần đọc, caller phải giữ Revision của chính output mới nhất.

### 5.5. Năm lựa chọn và đánh đổi

- **Lá cho dữ kiện, cha cho nhóm:** thêm capability cần rà whitelist/policy/test.
- **Chính xác một state:** từ chối mâu thuẫn; “sẵn sàng một phần” cần schema khác.
- **Factory policy:** dễ kiểm soát, chưa cho designer author tùy ý.
- **Candidate trước commit:** dữ liệu sai giữ catalog cũ nhưng caller phải hiện lỗi rõ.
- **Snapshot ID/Revision:** UI không sửa model; thao tác thật phải resolve lại.

No Closed/Maintenance hiện dư logic khi schema đã buộc một state và All đòi Ready. Nó làm policy rõ ý, **không thay validator** kiểm tra ID, vocabulary và mâu thuẫn. Đừng bỏ schema vì một query đang loại được hàng sai tình cờ.

### 5.6. Bàn giao ca đầu-cuối và nhánh từ chối

Bộ sản phẩm đầu-cuối gồm bảy tệp native ở mục 6–9, dependency của module, BP_TagRouteProbe, map/driver ở mục 10 và hồ sơ P00–P15. Baseline nhận bốn hàng GLASS/BELL/TEXTILE/KIOSK và hai policy cố định; chuỗi P01–P11 đi từ Rev1 qua Case1, Case2 rồi về một catalog baseline mới Rev4. Đầu ra phải bàn giao cả ID đúng thứ tự, bool/error và catalog revision ở từng mốc, không chỉ ảnh ba dòng hoặc count cuối. Đây là source và oracle cần tích hợp; asset, binary và log Unreal vẫn chưa được tạo/chạy trong bài.

Năm lựa chọn ở trên có đánh đổi liên quan nhau. Lá tường minh giữ schema chặt nhưng thêm một kênh cần di trú whitelist; chính xác một state làm dữ kiện dễ kiểm tra nhưng chưa diễn đạt bảo trì từng phần. Factory chỉ nhận hai policy nên không hứa editor tùy biến; candidate-before-commit không thay chính sách hiển thị lỗi của caller. Snapshot tránh trao quyền sửa catalog, nhưng Revision chỉ là mốc của chính probe: không phải ID của hàng, không bền qua World và không khóa dữ kiện cho một thao tác xảy ra sau đó. Hai probe đều Rev1 chưa có nghĩa chúng giữ cùng catalog; phải ghi cả instance và policy.

**Ngoại lệ trước commit:** MakeCase(3) dựng được mảng nhưng ValidateRows từ chối DUPLICATE_ROW_ID; catalog đang dùng và Revision giữ nguyên. Hết miền Revision bị LoadCase chặn trước MakeCase, nên ca vừa hết counter vừa sai chỉ số không có oracle UNKNOWN_CASE. Không tăng counter tới giới hạn bằng vòng lặp lớn để nhận nhánh phòng vệ là đã thử; nếu chưa có harness phù hợp thì giữ chưa thử.

**Ngoại lệ khi đọc:** EvaluatePolicy tạo policy trước khi xét Rows, nên một policy lạ có thể trả UNKNOWN_POLICY ngay cả khi chưa Load; P00 chỉ dùng policy 0 hợp lệ mới đối chiếu ROW_COUNT_OUT_OF_RANGE. Ở model generic, EMPTY_QUERY lại được kiểm tra trước schema nguồn. Mỗi tầng có thứ tự lỗi riêng; không đổi expected cho một tầng theo diagnostic của tầng khác. False reset view mặc định nhưng không reset catalog; true với danh sách rỗng là kết quả hợp lệ, không là chỉ thị tự gắn Caption để làm UI có dòng.

**Kết thúc phạm vi:** EndPlay hạ readiness và xóa Rows; getter Revision không được dùng làm bằng chứng adapter còn hoạt động. Caller dừng dùng endpoint và snapshot cũ, không gọi qua raw pointer của Actor đã hết vòng đời để chứng minh cleanup. Các nhánh trên là hợp đồng phân tích từ source, chưa có chứng cứ runtime của bất kỳ nhánh nào.

## 6. Chuẩn bị module và cấu trúc tệp

Tạo project C++ Blank `GalleryTagsLab`. Trong module game, giữ cấu hình có sẵn và bảo đảm dependency sau hiện diện:

```csharp
PublicDependencyModuleNames.AddRange(new string[]
{
    "Core", "CoreUObject", "Engine", "GameplayTags"
});
```

Không thay cả Build.cs bằng đoạn này nếu project có cấu hình khác. Macro export `GALLERYTAGSLAB_API` trong mã dưới phải khớp tên module thực của bạn. Không thêm module GameplayAbilities chỉ vì thấy chữ “Gameplay”; ca không dùng GAS.

Bảy tệp:

```text
Source/GalleryTagsLab/
├── Public/
│   ├── GalleryCapabilityTags.h
│   ├── GalleryTagRules.h
│   └── GalleryTagRouteProbe.h
└── Private/
    ├── GalleryCapabilityTags.cpp
    ├── GalleryTagRules.cpp
    ├── GalleryTagRouteProbe.cpp
    └── Tests/GalleryTagRulesTest.cpp
```

Ba cặp source và một model test là bảy tệp; không có Widget/World trong test.

### 6.1. GalleryCapabilityTags.h

```cpp
#pragma once

#include "NativeGameplayTags.h"

namespace GalleryCapabilityTags
{
    UE_DECLARE_GAMEPLAY_TAG_EXTERN(CapabilityRoot);
    UE_DECLARE_GAMEPLAY_TAG_EXTERN(CaptionText);
    UE_DECLARE_GAMEPLAY_TAG_EXTERN(AudioNarration);
    UE_DECLARE_GAMEPLAY_TAG_EXTERN(InputTouch);

    UE_DECLARE_GAMEPLAY_TAG_EXTERN(StateReady);
    UE_DECLARE_GAMEPLAY_TAG_EXTERN(StateClosed);
    UE_DECLARE_GAMEPLAY_TAG_EXTERN(StateMaintenance);
}
```

Các biến native dùng cùng module. Tách plugin cần rà export, dependency và thời điểm load.

### 6.2. GalleryCapabilityTags.cpp

```cpp
#include "GalleryCapabilityTags.h"

namespace GalleryCapabilityTags
{
    UE_DEFINE_GAMEPLAY_TAG_COMMENT(
        CapabilityRoot,
        "Exhibit.Capability",
        "Broad capability category for hierarchy checks only.");

    UE_DEFINE_GAMEPLAY_TAG_COMMENT(
        CaptionText,
        "Exhibit.Capability.Caption.Text",
        "The catalog declares a text caption channel.");

    UE_DEFINE_GAMEPLAY_TAG_COMMENT(
        AudioNarration,
        "Exhibit.Capability.Audio.Narration",
        "The catalog declares a narration channel.");

    UE_DEFINE_GAMEPLAY_TAG_COMMENT(
        InputTouch,
        "Exhibit.Capability.Input.Touch",
        "The catalog declares touch interaction.");

    UE_DEFINE_GAMEPLAY_TAG_COMMENT(
        StateReady,
        "Exhibit.State.Ready",
        "Ready for this catalog's selection policy.");

    UE_DEFINE_GAMEPLAY_TAG_COMMENT(
        StateClosed,
        "Exhibit.State.Closed",
        "Closed by the current catalog state.");

    UE_DEFINE_GAMEPLAY_TAG_COMMENT(
        StateMaintenance,
        "Exhibit.State.Maintenance",
        "Unavailable while maintenance is declared.");
}
```

Thêm state cần đổi schema/test, không chỉ thêm nhãn để query thành true.

## 7. Model: schema chặt, query có tên và kết quả theo giá trị

### 7.1. GalleryTagRules.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameplayTagContainer.h"

struct FGalleryCapabilityRow
{
    FName Id = NAME_None;
    FGameplayTagContainer Tags;
};

struct FGalleryTagSelection
{
    int32 InputRows = 0;
    TArray<FName> MatchedIds;
};

namespace GalleryTagRules
{
    GALLERYTAGSLAB_API bool AreVocabularyTagsValid();

    GALLERYTAGSLAB_API bool MakeCase(
        int32 CaseIndex,
        TArray<FGalleryCapabilityRow>& OutRows,
        FString& OutError);

    GALLERYTAGSLAB_API bool ValidateRows(
        const TArray<FGalleryCapabilityRow>& Rows,
        FString& OutError);

    GALLERYTAGSLAB_API bool MakePolicy(
        int32 PolicyIndex,
        FGameplayTagQuery& OutQuery,
        FString& OutError);

    GALLERYTAGSLAB_API bool Evaluate(
        const TArray<FGalleryCapabilityRow>& Rows,
        const FGameplayTagQuery& Query,
        FGalleryTagSelection& OutSelection,
        FString& OutError);
}
```

Đây là các struct C++ native không chứa con trỏ UObject. Chúng không cần reflection chỉ để model đánh giá tag. Phần Actor sẽ chuyển kết quả sang struct được phản ánh cho Blueprint; không mở quyền sửa mảng hàng qua UI.

### 7.2. GalleryTagRules.cpp — từ vựng và dữ liệu cố định

```cpp
#include "GalleryTagRules.h"

#include "GalleryCapabilityTags.h"

namespace
{
    FGalleryCapabilityRow MakeRow(
        FName Id,
        const FGameplayTag& State,
        bool bCaption,
        bool bAudio,
        bool bTouch)
    {
        using namespace GalleryCapabilityTags;

        FGalleryCapabilityRow Row;
        Row.Id = Id;
        Row.Tags.AddTag(State);

        if (bCaption)
        {
            Row.Tags.AddTag(CaptionText);
        }
        if (bAudio)
        {
            Row.Tags.AddTag(AudioNarration);
        }
        if (bTouch)
        {
            Row.Tags.AddTag(InputTouch);
        }
        return Row;
    }

    FGameplayTagContainer MakeAllowedLeaves()
    {
        using namespace GalleryCapabilityTags;

        FGameplayTagContainer Allowed;
        Allowed.AddTag(CaptionText);
        Allowed.AddTag(AudioNarration);
        Allowed.AddTag(InputTouch);
        Allowed.AddTag(StateReady);
        Allowed.AddTag(StateClosed);
        Allowed.AddTag(StateMaintenance);
        return Allowed;
    }

    int32 CountExplicitStates(const FGameplayTagContainer& Tags)
    {
        using namespace GalleryCapabilityTags;

        return (Tags.HasTagExact(StateReady) ? 1 : 0)
            + (Tags.HasTagExact(StateClosed) ? 1 : 0)
            + (Tags.HasTagExact(StateMaintenance) ? 1 : 0);
    }
}

bool GalleryTagRules::AreVocabularyTagsValid()
{
    using namespace GalleryCapabilityTags;

    return FGameplayTag(CapabilityRoot).IsValid()
        && FGameplayTag(CaptionText).IsValid()
        && FGameplayTag(AudioNarration).IsValid()
        && FGameplayTag(InputTouch).IsValid()
        && FGameplayTag(StateReady).IsValid()
        && FGameplayTag(StateClosed).IsValid()
        && FGameplayTag(StateMaintenance).IsValid();
}

bool GalleryTagRules::MakeCase(
    int32 CaseIndex,
    TArray<FGalleryCapabilityRow>& OutRows,
    FString& OutError)
{
    using namespace GalleryCapabilityTags;

    OutRows.Reset();
    OutError.Reset();

    if (!AreVocabularyTagsValid())
    {
        OutError = TEXT("VOCABULARY_UNAVAILABLE");
        return false;
    }
    if (CaseIndex < 0 || CaseIndex > 3)
    {
        OutError = TEXT("UNKNOWN_CASE");
        return false;
    }

    OutRows.Add(MakeRow(
        FName(TEXT("GLASS")), StateReady, true, false, true));
    OutRows.Add(MakeRow(
        FName(TEXT("BELL")), StateReady, false, true, false));
    OutRows.Add(MakeRow(
        FName(TEXT("TEXTILE")), StateReady, true, true, false));
    OutRows.Add(MakeRow(
        FName(TEXT("KIOSK")), StateMaintenance, true, false, true));

    if (CaseIndex == 1)
    {
        OutRows[1].Tags.RemoveTag(StateReady);
        OutRows[1].Tags.AddTag(StateClosed);
    }
    else if (CaseIndex == 2)
    {
        OutRows[1].Tags.AddTag(CaptionText);
        OutRows[1].Tags.AddTag(InputTouch);
        OutRows[3].Tags.RemoveTag(StateMaintenance);
        OutRows[3].Tags.AddTag(StateReady);
    }
    else if (CaseIndex == 3)
    {
        OutRows[3].Id = OutRows[0].Id;
    }

    return true;
}
```

MakeCase(3) cố ý trả một candidate dựng được nhưng **không hợp schema**. Nó không là lỗi của việc cấp phát hay của từ điển. Caller phải gọi ValidateRows trước commit, giống như phân biệt đọc được JSON với dữ liệu JSON hợp lệ cho nghiệp vụ.

### 7.3. GalleryTagRules.cpp — validation và xây hai policy

Nối phần này tiếp vào cùng tệp implementation, không tạo một thư viện thứ hai.

```cpp
bool GalleryTagRules::ValidateRows(
    const TArray<FGalleryCapabilityRow>& Rows,
    FString& OutError)
{
    OutError.Reset();

    if (!AreVocabularyTagsValid())
    {
        OutError = TEXT("VOCABULARY_UNAVAILABLE");
        return false;
    }
    if (Rows.Num() < 1 || Rows.Num() > 8)
    {
        OutError = TEXT("ROW_COUNT_OUT_OF_RANGE");
        return false;
    }

    const FGameplayTagContainer Allowed = MakeAllowedLeaves();
    TSet<FName> SeenIds;

    for (const FGalleryCapabilityRow& Row : Rows)
    {
        if (Row.Id.IsNone())
        {
            OutError = TEXT("EMPTY_ROW_ID");
            return false;
        }
        if (SeenIds.Contains(Row.Id))
        {
            OutError = TEXT("DUPLICATE_ROW_ID");
            return false;
        }
        SeenIds.Add(Row.Id);

        for (const FGameplayTag& Tag : Row.Tags)
        {
            if (!Tag.IsValid() || !Allowed.HasTagExact(Tag))
            {
                OutError = TEXT("UNSUPPORTED_EXPLICIT_TAG");
                return false;
            }
        }

        if (CountExplicitStates(Row.Tags) != 1)
        {
            OutError = TEXT("EXPECTED_ONE_STATE");
            return false;
        }
    }

    return true;
}

bool GalleryTagRules::MakePolicy(
    int32 PolicyIndex,
    FGameplayTagQuery& OutQuery,
    FString& OutError)
{
    using namespace GalleryCapabilityTags;

    OutQuery.Clear();
    OutError.Reset();

    if (!AreVocabularyTagsValid())
    {
        OutError = TEXT("VOCABULARY_UNAVAILABLE");
        return false;
    }
    if (PolicyIndex != 0 && PolicyIndex != 1)
    {
        OutError = TEXT("UNKNOWN_POLICY");
        return false;
    }

    FGameplayTagQueryExpression Required;
    Required.AllTagsMatch().AddTag(StateReady);

    FGameplayTagQueryExpression Blocked;
    Blocked.NoTagsMatch()
        .AddTag(StateClosed)
        .AddTag(StateMaintenance);

    FGameplayTagQueryExpression Root;
    Root.AllExprMatch().AddExpr(Required).AddExpr(Blocked);

    if (PolicyIndex == 0)
    {
        FGameplayTagQueryExpression Presentation;
        Presentation.AnyTagsMatch()
            .AddTag(CaptionText)
            .AddTag(AudioNarration);
        Root.AddExpr(Presentation);
    }
    else
    {
        FGameplayTagQueryExpression Tactile;
        Tactile.AllTagsMatch()
            .AddTag(CaptionText)
            .AddTag(InputTouch);
        Root.AddExpr(Tactile);
    }

    OutQuery.Build(Root, PolicyIndex == 0
        ? TEXT("Gallery.Readable.v1")
        : TEXT("Gallery.TouchCaption.v1"));

    if (OutQuery.IsEmpty())
    {
        OutError = TEXT("POLICY_BUILD_EMPTY");
        return false;
    }
    return true;
}

bool GalleryTagRules::Evaluate(
    const TArray<FGalleryCapabilityRow>& Rows,
    const FGameplayTagQuery& Query,
    FGalleryTagSelection& OutSelection,
    FString& OutError)
{
    OutSelection = FGalleryTagSelection();
    OutError.Reset();

    if (Query.IsEmpty())
    {
        OutError = TEXT("EMPTY_QUERY");
        return false;
    }
    if (!ValidateRows(Rows, OutError))
    {
        return false;
    }

    FGalleryTagSelection Candidate;
    Candidate.InputRows = Rows.Num();

    for (const FGalleryCapabilityRow& Row : Rows)
    {
        if (Query.Matches(Row.Tags))
        {
            Candidate.MatchedIds.Add(Row.Id);
        }
    }

    OutSelection = MoveTemp(Candidate);
    return true;
}
```

Đọc code theo contract: whitelist chỉ nhận lá; hai state bị từ chối; Ready không capability vẫn hợp schema nhưng không khớp policy. Evaluate không sửa hàng, giữ thứ tự input, reset output khi lỗi. Tên mô tả query chỉ để debug.

Generic Evaluate chỉ từ chối query trống, không kiểm tra mọi ý nghĩa của query author tùy ý. Actor giới hạn nó vào hai factory. Container không giữ lịch sử token bị từ chối trước lúc AddTag; importer phải báo lỗi chuyển đổi từng token, không bỏ âm thầm rồi nói toàn bộ dữ liệu đúng.

## 8. Actor adapter và snapshot Blueprint

### 8.1. GalleryTagRouteProbe.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryTagRules.h"
#include "GalleryTagRouteProbe.generated.h"

USTRUCT(BlueprintType)
struct FGalleryTagRouteView
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    int32 Revision = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 PolicyIndex = INDEX_NONE;

    UPROPERTY(BlueprintReadOnly)
    int32 InputRows = 0;

    UPROPERTY(BlueprintReadOnly)
    TArray<FName> MatchedIds;
};

UCLASS()
class GALLERYTAGSLAB_API AGalleryTagRouteProbe : public AActor
{
    GENERATED_BODY()

public:
    AGalleryTagRouteProbe();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Tags")
    bool LoadCase(int32 CaseIndex, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Tags")
    bool EvaluatePolicy(
        int32 PolicyIndex,
        FGalleryTagRouteView& OutView,
        FString& OutError) const;

    UFUNCTION(BlueprintPure, Category = "Gallery|Tags")
    int32 GetCatalogRevision() const { return Revision; }

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    bool CanUse() const;

    bool bReady = false;
    int32 Revision = 0;
    TArray<FGalleryCapabilityRow> Rows;
};
```

Generated header phải là include cuối của header có UCLASS/USTRUCT. Mảng Rows không cần property cho GC vì nó chỉ chứa giá trị FName và tag container, không giữ UObject. Việc private ngăn đường Blueprint tùy ý sửa dữ kiện của probe, không biến nó thành một ranh giới bảo mật của ứng dụng.

### 8.2. GalleryTagRouteProbe.cpp

```cpp
#include "GalleryTagRouteProbe.h"

#include "Engine/World.h"

AGalleryTagRouteProbe::AGalleryTagRouteProbe()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryTagRouteProbe::BeginPlay()
{
    Super::BeginPlay();

    const UWorld* World = GetWorld();
    bReady = IsInGameThread()
        && World != nullptr
        && World->GetNetMode() == NM_Standalone
        && GalleryTagRules::AreVocabularyTagsValid();
}

bool AGalleryTagRouteProbe::CanUse() const
{
    const UWorld* World = GetWorld();
    return IsInGameThread()
        && bReady
        && World != nullptr
        && World->GetNetMode() == NM_Standalone;
}

bool AGalleryTagRouteProbe::LoadCase(
    int32 CaseIndex,
    FString& OutError)
{
    OutError.Reset();

    if (!CanUse())
    {
        OutError = TEXT("PROBE_UNAVAILABLE");
        return false;
    }
    if (Revision == MAX_int32)
    {
        OutError = TEXT("REVISION_EXHAUSTED");
        return false;
    }

    TArray<FGalleryCapabilityRow> Candidate;
    if (!GalleryTagRules::MakeCase(CaseIndex, Candidate, OutError)
        || !GalleryTagRules::ValidateRows(Candidate, OutError))
    {
        return false;
    }

    Rows = MoveTemp(Candidate);
    ++Revision;
    return true;
}

bool AGalleryTagRouteProbe::EvaluatePolicy(
    int32 PolicyIndex,
    FGalleryTagRouteView& OutView,
    FString& OutError) const
{
    OutView = FGalleryTagRouteView();
    OutError.Reset();

    if (!CanUse())
    {
        OutError = TEXT("PROBE_UNAVAILABLE");
        return false;
    }

    FGameplayTagQuery Query;
    if (!GalleryTagRules::MakePolicy(
        PolicyIndex, Query, OutError))
    {
        return false;
    }

    FGalleryTagSelection Selection;
    if (!GalleryTagRules::Evaluate(
        Rows, Query, Selection, OutError))
    {
        return false;
    }

    FGalleryTagRouteView Candidate;
    Candidate.Revision = Revision;
    Candidate.PolicyIndex = PolicyIndex;
    Candidate.InputRows = Selection.InputRows;
    Candidate.MatchedIds = MoveTemp(Selection.MatchedIds);
    OutView = MoveTemp(Candidate);
    return true;
}

void AGalleryTagRouteProbe::EndPlay(
    const EEndPlayReason::Type Reason)
{
    bReady = false;
    Rows.Reset();
    Super::EndPlay(Reason);
}
```

Evaluate trước LoadCase bị ROW_COUNT_OUT_OF_RANGE; wrapper không tự nạp catalog mặc định để che sai setup. Khi false, OutView Rev0/INDEX_NONE/không ID nghĩa không có output hợp lệ, không phải catalog đã reset. Đọc GetCatalogRevision riêng và chỉ trình bày view của lần success.

## 9. Bài test native: kiểm tra đúng model, không làm giả widget

### 9.1. GalleryTagRulesTest.cpp

```cpp
#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"

#include "GalleryCapabilityTags.h"
#include "GalleryTagRules.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryTagRulesTest,
    "GalleryTags.Rules.CapabilitySelection",
    EAutomationTestFlags::EditorContext
        | EAutomationTestFlags::EngineFilter)

bool FGalleryTagRulesTest::RunTest(const FString& Parameters)
{
    using namespace GalleryCapabilityTags;

    if (!GalleryTagRules::AreVocabularyTagsValid())
    {
        AddError(TEXT("Vocabulary is not available."));
        return false;
    }

    FGameplayTagContainer OneLeaf;
    OneLeaf.AddTag(CaptionText);
    TestTrue(TEXT("Leaf supports broad parent"),
        OneLeaf.HasTag(CapabilityRoot));
    TestFalse(TEXT("Parent was not explicitly added"),
        OneLeaf.HasTagExact(CapabilityRoot));
    TestTrue(TEXT("Leaf is explicit"),
        OneLeaf.HasTagExact(CaptionText));

    FGameplayTagContainer ParentOnly;
    ParentOnly.AddTag(CapabilityRoot);
    TestFalse(TEXT("Parent does not prove leaf"),
        ParentOnly.HasTag(CaptionText));

    FGameplayTagContainer EmptyTags;
    TestTrue(TEXT("HasAll with empty requirement"),
        OneLeaf.HasAll(EmptyTags));
    TestFalse(TEXT("HasAny with empty requirement"),
        OneLeaf.HasAny(EmptyTags));

    FGameplayTagQueryExpression AnyZero;
    AnyZero.AnyTagsMatch();
    FGameplayTagQueryExpression AllZero;
    AllZero.AllTagsMatch();
    FGameplayTagQueryExpression NoZero;
    NoZero.NoTagsMatch();

    FGameplayTagQuery QAnyZero;
    QAnyZero.Build(AnyZero, TEXT("Diagnostic.AnyZero"));
    FGameplayTagQuery QAllZero;
    QAllZero.Build(AllZero, TEXT("Diagnostic.AllZero"));
    FGameplayTagQuery QNoZero;
    QNoZero.Build(NoZero, TEXT("Diagnostic.NoZero"));

    TestFalse(TEXT("Typed empty Any expression"),
        QAnyZero.Matches(EmptyTags));
    TestTrue(TEXT("Typed empty All expression"),
        QAllZero.Matches(EmptyTags));
    TestTrue(TEXT("Typed empty No expression"),
        QNoZero.Matches(EmptyTags));

    const int32 ReadableCounts[] = { 3, 2, 4 };
    const int32 TouchCounts[] = { 1, 1, 3 };

    for (int32 CaseIndex = 0; CaseIndex < 3; ++CaseIndex)
    {
        TArray<FGalleryCapabilityRow> Rows;
        FString Error;
        if (!GalleryTagRules::MakeCase(CaseIndex, Rows, Error)
            || !GalleryTagRules::ValidateRows(Rows, Error))
        {
            AddError(FString::Printf(
                TEXT("Setup case %d failed: %s"),
                CaseIndex, *Error));
            return false;
        }

        for (int32 Policy = 0; Policy < 2; ++Policy)
        {
            FGameplayTagQuery Query;
            if (!GalleryTagRules::MakePolicy(Policy, Query, Error))
            {
                AddError(Error);
                return false;
            }

            FGalleryTagSelection Result;
            const bool bOk = GalleryTagRules::Evaluate(
                Rows, Query, Result, Error);
            TestTrue(TEXT("Evaluation succeeds"), bOk);
            TestEqual(TEXT("All input rows counted"),
                Result.InputRows, 4);

            const int32 Expected = Policy == 0
                ? ReadableCounts[CaseIndex]
                : TouchCounts[CaseIndex];
            TestEqual(TEXT("Expected match count"),
                Result.MatchedIds.Num(), Expected);

            if (CaseIndex == 0 && Policy == 1 && bOk
                && Result.MatchedIds.Num() == 1)
            {
                TestEqual(TEXT("GLASS is tactile caption target"),
                    Result.MatchedIds[0], FName(TEXT("GLASS")));
            }
        }

        FGameplayTagQuery DefaultQuery;
        FGalleryTagSelection Reused;
        Reused.InputRows = 99;
        Reused.MatchedIds.Add(FName(TEXT("OLD")));
        TestFalse(TEXT("Reject default query"),
            GalleryTagRules::Evaluate(
                Rows, DefaultQuery, Reused, Error));
        TestEqual(TEXT("Default query diagnostic"),
            Error, FString(TEXT("EMPTY_QUERY")));
        TestEqual(TEXT("No stale output IDs"),
            Reused.MatchedIds.Num(), 0);
        TestEqual(TEXT("No stale output count"),
            Reused.InputRows, 0);
    }

    TArray<FGalleryCapabilityRow> BadRows;
    FString Error;
    if (!GalleryTagRules::MakeCase(3, BadRows, Error))
    {
        AddError(Error);
        return false;
    }
    TestFalse(TEXT("Duplicate ID rejected"),
        GalleryTagRules::ValidateRows(BadRows, Error));
    TestEqual(TEXT("Duplicate ID diagnostic"),
        Error, FString(TEXT("DUPLICATE_ROW_ID")));

    TArray<FGalleryCapabilityRow> TwoStates;
    if (!GalleryTagRules::MakeCase(0, TwoStates, Error))
    {
        AddError(Error);
        return false;
    }
    TwoStates[0].Tags.AddTag(StateClosed);
    TestFalse(TEXT("Two explicit states rejected"),
        GalleryTagRules::ValidateRows(TwoStates, Error));
    TestEqual(TEXT("State diagnostic"),
        Error, FString(TEXT("EXPECTED_ONE_STATE")));

    TArray<FGalleryCapabilityRow> GenericCapability;
    if (!GalleryTagRules::MakeCase(0, GenericCapability, Error))
    {
        AddError(Error);
        return false;
    }
    GenericCapability[0].Tags.AddTag(CapabilityRoot);
    TestFalse(TEXT("Explicit broad category rejected"),
        GalleryTagRules::ValidateRows(GenericCapability, Error));
    TestEqual(TEXT("Broad category diagnostic"),
        Error, FString(TEXT("UNSUPPORTED_EXPLICIT_TAG")));

    FGameplayTagQuery UnknownPolicy;
    TestFalse(TEXT("Unknown policy rejected"),
        GalleryTagRules::MakePolicy(99, UnknownPolicy, Error));
    TestTrue(TEXT("Unknown policy leaves empty output query"),
        UnknownPolicy.IsEmpty());

    return true;
}

#endif
```

### 9.2. Phạm vi của test

Count đúng không thay ID đúng. Test kiểm tra ID baseline TOUCH_CAPTION; quy trình adapter sau kiểm tra đủ sáu danh sách. Khi mở rộng test, so với ID viết từ đặc tả, không dùng lại Query.Matches tính expected.

Guard Num()==1 trước chỉ số 0 tránh lỗi thứ cấp khi count sai. Assertion count vẫn ghi lỗi; guard không biến FAIL thành PASS.

Test phải được đăng ký/chạy trong đúng Unreal configuration; không Widget không đồng nghĩa headless, dedicated hoặc CI. [Write C++ Tests — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

## 10. Tích hợp level và đối chiếu kết quả đầu-cuối

### 10.1. Dựng driver tối thiểu

1. Tích hợp đủ bảy tệp, đổi macro nếu cần, build. UHT/compiler lỗi thì dừng trước runtime.
2. Tạo BP_TagRouteProbe, đặt đúng một instance trong L_GalleryTagRoutes.
3. Controller thử giữ tham chiếu Probe được gán rõ. Không chọn tùy tiện phần tử đầu của GetAllActors.
4. Tạo bốn lệnh LoadCase(0..3); in bool, lỗi và GetCatalogRevision.
5. Tạo lệnh EvaluatePolicy(0), (1), (99). Chỉ khi bool true mới trình bày view; output false được in riêng với catalog revision.
6. Driver không viết lại luật chọn. Widget tùy chọn chỉ đọc snapshot.

Evaluate trước Load là ca lỗi riêng, không là cách khởi tạo catalog ngầm. Phân biệt PROBE_UNAVAILABLE với ROW_COUNT_OUT_OF_RANGE; đừng thêm Delay cố định để che sai instance hoặc sai setup.

Không nhận chuỗi tag tự do từ textbox. Nếu thêm importer, xác nhận từng token, báo lỗi chuyển đổi và validation toàn candidate trước commit. Đó là thay mô hình dữ liệu, không chỉ sửa UI.

### 10.2. Ma trận sản phẩm

Các danh sách bên dưới giữ thứ tự input; không sắp xếp lại trước khi so nếu chưa đổi hợp đồng.

| Ca | Setup / thao tác | Kỳ vọng cần đối chiếu |
|---|---|---|
| P00 | Phiên mới, Evaluate(0) trước Load | false, ROW_COUNT_OUT_OF_RANGE, view mặc định |
| P01 | LoadCase(0) | true, Revision1, bốn hàng |
| P02 | Sau P01, Evaluate(0) | true, GLASS/BELL/TEXTILE, Revision1 |
| P03 | Sau P01, Evaluate(1) | true, GLASS, Revision1 |
| P04 | Sau P01, Evaluate(99) | false, UNKNOWN_POLICY; view mặc định; catalog vẫn Rev1 |
| P05 | Sau P01, LoadCase(3) rồi Evaluate(0) | Load false/DUPLICATE_ROW_ID; filter vẫn như P02 |
| P06 | Sau P01, LoadCase(1), Evaluate(0) | Load true/Rev2; GLASS/TEXTILE |
| P07 | Sau P06, Evaluate(1) | GLASS, Rev2 |
| P08 | Sau P06, LoadCase(2), Evaluate(0) | Load true/Rev3; GLASS/BELL/TEXTILE/KIOSK |
| P09 | Sau P08, Evaluate(1) | GLASS/BELL/KIOSK, Rev3 |
| P10 | Sau P08, LoadCase(88) | false/UNKNOWN_CASE; catalog vẫn Rev3 |
| P11 | LoadCase(0) lần nữa | true, catalog baseline mới, tăng Rev4; không trộn Case2 |
| P12 | Kết thúc PIE rồi mở phiên mới | Instance mới bắt đầu Rev0, chưa có catalog |
| P13 | Chạy setup ngoài Standalone | Adapter từ chối; không nhận đó là thử replication |
| P14 | Hai probe độc lập, chỉ đổi case trên A | Catalog/Revision của B không đổi |
| P15 | Actor/World đã kết thúc | Ngừng gọi instance cũ; không dùng cache UI như dữ liệu hiện hành |

P01–P11 là chuỗi có thứ tự. P12–P15 là các ca độc lập, không lấy Revision của chuỗi trước áp cho instance mới. P14 cần hai tham chiếu A/B được ghi rõ và có baseline riêng; một lần gọi trên A không cung cấp bằng chứng cho B.

### 10.3. Cổng bằng chứng

Các cổng đều **NOT RUN**: UHT/build; model test; adapter load/commit/output reset; dữ liệu ID/state; UI đọc đúng Revision. Media/thiết bị/accessibility thực tế ngoài phạm vi.

Model test đạt chưa chứng minh Blueprint gán đúng probe. UI có ba dòng chưa chứng minh ba ID đúng. Audio tag không chứng minh media phát được.

Mỗi hồ sơ ghi engine patch/build, target/configuration, map, Probe instance, case/policy, bool/error, Revision và ID thực. Không điền observed từ oracle hoặc dùng binary cũ sau khi build mã mới lỗi.

### 10.4. Cổng nghiệm thu không thay thế nhau

Ghi engine patch/build đầy đủ, target/configuration, NetMode, module/macro, map và identity probe của cùng phiên. Các cổng sau đều **NOT RUN**, không phải báo cáo pass. Giữ input, bool/error và output của đúng lần gọi cạnh oracle; không ghép một model test với ảnh adapter của binary cũ.

| Cổng | Bằng chứng phải giữ khi thực hành | Hiện có |
| --- | --- | --- |
| Tích hợp native | UHT/compiler nhận bảy tệp, module GameplayTags và binary tương ứng source | NOT RUN |
| Từ điển và schema | Native tags được biết; kiểm tra lá tường minh, ID trùng và một-state theo đúng diagnostic | NOT RUN |
| Phép khớp và rỗng | Assertion của hierarchy/exact, HasAll/HasAny, typed empty expression và default query được ghi riêng | NOT RUN |
| Hai policy trên ba catalog | Đủ sáu danh sách ID theo thứ tự của P02/P03/P06/P07/P08/P09, không nhận từ count đơn lẻ | NOT RUN |
| Thay candidate và output lỗi | P04/P05/P10 giữ catalog đúng mốc; view lỗi mặc định, không dùng ID cũ | NOT RUN |
| Instance và vòng đời | Hai probe có tham chiếu riêng ở P14; phiên mới và EndPlay không dùng dữ liệu Actor cũ | NOT RUN |

Nếu build lỗi, lưu lỗi đầu tiên và dừng các cổng runtime. Không thấy tên test chỉ cho biết cổng đăng ký chưa đạt; chưa kết luận query sai. Test hiện kiểm count các policy và ID baseline TOUCH_CAPTION, không tự chứng minh mọi ID của sáu danh sách; driver phải thu phần còn thiếu. Đừng viết expected bằng chính Query.Matches rồi gọi đó là oracle độc lập.

Khi một ca lệch, giữ FAIL tại mốc đầu tiên và những ca chưa đủ điều kiện ở NOT RUN. Nếu chưa tạo được điều kiện thiếu từ điển hoặc cạn counter, không đánh đạt chỉ từ việc có guard. Media, thiết bị và chất lượng accessibility thực vẫn ngoài các cổng catalog này; từ chối một hàng sai không chứng minh một clip narration đã tải hoặc phát được.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng / cách làm sai | Nguyên nhân hoặc hệ quả | Cách xử lý cụ thể |
|---|---|---|
| Caption lá không qua phép exact với Capability cha | Nhầm suy luận phân cấp với hiện diện tường minh | Chọn HasTag cho nhóm; giữ HasTagExact cho schema lá |
| Chỉ gắn Capability cha rồi đòi caption | Khái quát không chứng minh một kênh cụ thể | Gắn đúng lá đã xác nhận, không tự mở rộng cha thành mọi con |
| HasAll(empty) được dùng như kiểm tra có dữ liệu | Điều kiện không có yêu cầu nên có thể đúng dù thiếu catalog | Kiểm tra schema/độ dài nguồn riêng |
| No(Caption, Audio) bị dùng cho “không đồng thời” | No cấm từng nhãn, không chỉ cấm tổ hợp | Viết bảng chân trị và chọn phủ định của All nếu đúng requirement |
| Query mặc định được đem dùng như policy đã cấu hình | Mất ranh giới readiness của luật | Từ chối IsEmpty và báo EMPTY_QUERY |
| Query không rỗng nên được coi là có ích | All không tag vẫn có thể quá rộng | Giữ factory được biết hoặc golden cases của query asset |
| Ready và Closed cùng tồn tại nhưng UI vẫn chọn | Chỉ filter mà bỏ schema | Từ chối candidate toàn bộ trước commit |
| Catalog mới sai nhưng UI giữ ID cũ như kết quả mới | Caller không xét bool hoặc view cũ | Reset output ở API và chỉ dùng view của lần success hiện hành |
| Đổi Case2 lại còn Closed từ Case1 | Sửa tại chỗ và quên tháo state cũ | Dựng candidate mới theo đúng case; kiểm tra Rev và tags |
| Gameplay Tag bị nhét vào Actor Tags mặc định | Hai hệ dữ liệu khác nhau bị gộp | Dùng FGameplayTagContainer và API GameplayTags đã chọn |
| Tag Audio được dùng làm bằng chứng thiết bị hoạt động | Nhãn khai báo bị nâng thành kết quả runtime | Tách catalog test khỏi media/hardware test |
| UI tự thêm tag để bật một nút | Lớp trình bày trở thành chủ ghi dữ kiện | Gửi yêu cầu qua hệ sở hữu; đánh giá lại sau commit |
| Đổi tên tag mà không rà asset/query | Dữ liệu phụ thuộc có thể không còn cùng ý nghĩa | Tìm tác động, di trú và chạy ca hồi quy có tên |
| Chọn được quầy rồi dùng nhiều frame sau không kiểm tra | Snapshot cũ bị coi là quyền truy cập hiện hành | Resolve ID và xác nhận trạng thái ở thời điểm thao tác |

Các hướng sửa trên thuộc đúng ca của chúng. Không giải mọi vấn đề bằng thêm tag Ready, không làm mất nhãn lỗi để danh sách trông đủ, và không đổi expected theo một query sai chỉ để test xanh.

## 12. Bài thực hành độc lập

Mỗi bài dùng dữ kiện riêng; ghi rõ phân tích trên giấy hay harness model.

### Bài 1. Chiều của phép khớp

Nguồn A chỉ có `Exhibit.Capability.Caption.Text`; nguồn B chỉ có `Exhibit.Capability`. Lập bốn kết quả:

1. A.HasTag(Capability).
2. A.HasTagExact(Capability).
3. B.HasTag(Caption.Text).
4. A.HasTagExact(Caption.Text).

Giải thích vì sao không dùng so prefix của FString thay bốn phép trên.

### Bài 2. Tính sáu kết quả chọn

Bộ riêng gồm:

- M1: Ready + Caption.
- M2: Ready + Touch.
- M3: Ready + Audio + Touch.
- M4: Closed + Caption + Touch.
- M5: Ready + Caption + Touch.

Tìm danh sách READABLE và TOUCH_CAPTION. Sau đó chỉ đổi M3 từ Ready sang Maintenance, tính lại hai danh sách. Cuối cùng M2 thêm Caption, tính hai danh sách một lần nữa từ trạng thái sau đổi M3. Giữ thứ tự M1..M5.

### Bài 3. Điều kiện rỗng

Một importer đọc được cấu hình `AllTagsMatch` nhưng không có tag, tạo query có kiểu rồi kiểm tra IsEmpty thấy false. Người viết importer kết luận policy đã hợp lệ.

Chỉ ra lỗi lập luận. So sánh với ba trường hợp: container nguồn rỗng, nhóm AnyTagsMatch rỗng và query mặc định. Đề xuất một chính sách kiểm tra cho sản phẩm chỉ cho phép hai factory của bài.

### Bài 4. Validation trước commit

Probe đang giữ Case1 ở Revision7. Caller gọi lần lượt LoadCase(3), Evaluate(1), LoadCase(2), Evaluate(1), Evaluate(99). Ghi:

- Revision đang giữ sau mỗi lời gọi.
- Danh sách ID của mỗi Evaluate thành công.
- Output view của Evaluate thất bại.
- Vì sao không tự xóa catalog khi LoadCase(3) lỗi?

### Bài 5. Tag là dữ kiện hay quyền hành động?

UI giữ snapshot READABLE Revision4 có BELL. Sau đó catalog đổi, BELL Closed, Revision5. UI gửi lệnh mở narration dựa trên snapshot cũ.

Phân chia trách nhiệm giữa Widget, bộ điều phối catalog và hệ thực hiện narration. Đưa ra tối thiểu ba điều kiện mà hệ thao tác phải xác nhận lại. Không triển khai RPC hoặc hệ bảo mật ngoài phạm vi.

### Bài 6. Mở rộng từ vựng có kiểm soát

Designer đề xuất thêm `Exhibit.Capability.Caption.SignLanguage` và thay READABLE thành “Caption.Text hoặc Audio hoặc SignLanguage”. Không giả định tên lá mới tự làm query cũ nhận nó.

Liệt kê những nơi cần đổi và ít nhất bốn ca hồi quy. Chỉ ra vì sao đổi query sang “Has Capability cha” là quá rộng. Nếu media chưa được tạo, catalog nên được nghiệm thu tới mức nào?

## 13. Câu hỏi tự kiểm tra

1. ID GLASS, nhãn FText và Gameplay Tag trả lời ba câu hỏi gì khác nhau?
2. Tag đã đăng ký có tự xuất hiện trên mọi hiện vật không?
3. Có Caption.Text có làm HasTagExact(Capability) thành true không?
4. Vì sao kiểm tra No không đồng nghĩa NOT All?
5. HasAll với nhóm yêu cầu rỗng chứng minh được gì về số tag nguồn?
6. Query không rỗng có đủ để nhận policy hợp nghĩa nghiệp vụ không?
7. Vì sao Case3 được dựng thành công nhưng không được commit?
8. Evaluate true với không ID và Evaluate false khác nhau thế nào?
9. Vì sao nhánh No trong query không thay validator một-state?
10. Model test không có widget đã chứng minh headless hoặc audio phát đúng chưa?

## 14. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** Lần lượt true, false, false, true. Nhãn lá có thể đáp ứng yêu cầu nhóm cha, nhưng nhóm cha không chỉ ra một con cụ thể; exact chỉ xét phần tử tường minh. So chuỗi tự viết không thay từ điển và quy tắc khớp của hệ tag, đồng thời dễ nhận nhầm các tên có prefix gần nhau.

**Bài 2.** Ban đầu READABLE=M1/M3/M5; TOUCH_CAPTION=M5. Sau đổi M3 sang Maintenance: READABLE=M1/M5, TOUCH_CAPTION=M5. Sau thêm Caption cho M2: READABLE=M1/M2/M5, TOUCH_CAPTION=M2/M5. M4 vẫn bị loại do Closed. Touch một mình ở M2 ban đầu không thay caption hoặc audio; Audio+Touch ở M3 không đủ policy yêu cầu Caption. Các bước cuối cộng dồn theo đúng đề, khác quy tắc dựng lại các Case của sản phẩm.

**Bài 3.** IsEmpty kiểm tra cấu trúc query, không đo chất lượng requirement. All không tag là điều kiện không yêu cầu gì, có thể nhận cả nguồn không có capability. Any không tag không có nhánh thỏa mãn; query mặc định bị wrapper từ chối trước Matches. Với hai policy cố định, không nhận cây từ importer làm luật trực tiếp: map một policy ID được biết tới factory, từ chối ID lạ và chạy golden cases. Nếu cho phép author query, cần thêm review/cases tối thiểu chứ không chỉ IsEmpty.

**Bài 4.** LoadCase3 false nên catalog vẫn Rev7. Evaluate1 thành công với GLASS/Rev7. LoadCase2 true tạo Rev8. Evaluate1 tiếp theo trả GLASS/BELL/KIOSK ở Rev8. Evaluate99 false, view mặc định Rev0/INDEX_NONE/không ID, trong khi catalog vẫn Rev8. Tự xóa catalog khi candidate sai làm lỗi nhập phá dữ liệu đã được chấp nhận và thay hợp đồng giữ nguyên trước commit.

**Bài 5.** Widget gửi ý định với ID và mốc snapshot, không tự sửa tags để hợp thức hóa. Catalog resolve lại BELL, xác nhận dữ liệu hiện hành và áp policy thích hợp. Hệ narration kiểm tra đích còn tồn tại/được phép hoạt động, kênh media thực sẵn sàng và ngữ cảnh yêu cầu còn hiện hành trước phát. Có thể cần so Revision hoặc thực hiện lại lookup; Revision khác không tự giải thích mọi thay đổi nhưng bắt caller xử lý kết quả cũ. Không diễn giải snapshot thành quyền vĩnh viễn hoặc thành chứng nhận loa hoạt động.

**Bài 6.** Cần nguồn đăng ký tag mới, schema whitelist/capability lá, dữ liệu hàng thật, policy factory hoặc asset policy, docs và ca thử; các component thực hiện media là hạng mục riêng. Ca hồi quy gồm: Ready+SignLanguage được READABLE nhận theo luật mới; Closed+SignLanguage bị loại; Ready+Touch vẫn không đủ; Caption/Text cũ vẫn đúng; query chưa nạp vẫn bị từ chối; tag mới chưa nằm whitelist không được commit. Has Capability quá rộng vì Touch hay một khả năng tương lai không thuộc kênh trình bày cũng đáp ứng nhóm. Catalog chỉ nghiệm thu dữ kiện/lookup theo hợp đồng đã ghi; media chưa có không được báo kênh đã hoạt động thực tế.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. ID xác định hàng; FText phục vụ người đọc; tag mô tả ý nghĩa/khả năng hoặc state theo schema.
2. Không. Đăng ký chỉ làm nhãn được biết; container của từng chủ thể vẫn phải mang dữ kiện phù hợp.
3. Không, trừ khi Capability cũng được thêm tường minh. Phép HasTag phân cấp và exact trả lời khác nhau.
4. No đòi không yêu cầu nào thỏa mãn; NOT All chỉ cần ít nhất một yêu cầu không thỏa mãn. Nguồn có đúng một trong hai nhãn phân biệt chúng.
5. Không chứng minh có tag nguồn; nó chỉ không tìm thấy một yêu cầu nào bị thiếu trong nhóm không có phần tử.
6. Không. Một expression không có yêu cầu vẫn có thể có cấu trúc nhưng quá rộng; cần contract/cases nghiệp vụ.
7. Factory dựng dữ kiện và validator nhận schema là hai bước. Case3 kiểm tra candidate có ID trùng bị chặn trước commit.
8. True/empty là kết quả lọc hợp lệ; false không có kết quả dùng được và output được reset.
9. Validator kiểm tra thêm ID, vocabulary và mâu thuẫn state. Query chỉ hỏi điều kiện chọn trên dữ kiện đã được chấp nhận.
10. Chưa. Test native cần được chạy trong Unreal; không UI không đồng nghĩa đã dùng headless runner, và phép khớp tag không phát media.

</details>

## 15. Checklist nghiệm thu

- [ ] Chỉ rõ tag dictionary và chủ thể giữ từng container, không trộn nhu cầu người xem với khả năng hiện vật.
- [ ] Dự đoán đúng chiều HasTag và sự hiện diện tường minh của HasTagExact.
- [ ] Phân biệt được ba dạng rỗng và không dùng IsEmpty làm validator toàn bộ ý nghĩa policy.
- [ ] Đối chiếu đủ ID, không chỉ số lượng, cho sáu tổ hợp case/policy hợp lệ.
- [ ] Xác nhận case sai giữ catalog/Revision trước đó và output lỗi không giữ ID cũ.
- [ ] Giữ query factory và whitelist đồng bộ khi mở rộng vocabulary; không mở rộng cha thành mọi capability.
- [ ] Chạy model test và adapter test ở hai cổng riêng, ghi engine/configuration và lỗi đầu tiên.
- [ ] Không lấy tag Audio/Caption làm chứng nhận media hoặc accessibility thực tế.
- [ ] UI chỉ trình bày snapshot và thao tác thật resolve lại dữ kiện hiện hành.
- [ ] Giữ NOT RUN cho cổng chưa có bằng chứng, không điền observed bằng oracle.
- [ ] Ghi instance cùng Revision/policy; không dùng hai số Revision bằng nhau để nhận hai catalog giống nhau.
- [ ] Đối chiếu thứ tự validation của model và adapter, không lấy mã lỗi của một tầng áp cho tầng khác.

## 16. Tài liệu tham khảo chính thức

1. [Gameplay Tags — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-gameplay-tags-in-unreal-engine?application_version=5.6): từ điển, native declaration và mô hình dùng tag.
2. [HasTag — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasTag?application_version=5.5): chiều khớp qua nhãn cha.
3. [HasTagExact — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasTagExact?application_version=5.5): hiện diện tường minh.
4. [HasAll — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasAll?application_version=5.5) và [HasAny — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagContainer/HasAny?application_version=5.5): nhóm yêu cầu, kể cả nhóm rỗng.
5. [FGameplayTagQuery — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagQuery?application_version=5.5): Build, Matches và truy vấn kết hợp.
6. [FGameplayTagQueryExpression — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/GameplayTags/FGameplayTagQueryExpression?application_version=5.5): nhóm tag và nhóm biểu thức.
7. [IsEmpty — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/GameplayTags/FGameplayTagQuery/IsEmpty?application_version=5.5): kiểm tra query chưa có nội dung.
8. [Write C++ Tests — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): Simple Automation Test và tổ chức tệp kiểm thử.

Các nguồn API 5.5 được ghim rõ để kiểm tra hợp đồng đã dùng, không là chứng nhận code đã compile trên 5.6. GalleryTagRoutes, dữ liệu hiện vật, policy, bảng oracle và bài tập là thiết kế giáo dục riêng của bài. Khi chuyển sang một dự án khác, hãy xác nhận contract của dự án trước, rồi mới giữ hoặc đổi cây tag và bộ test tương ứng.
