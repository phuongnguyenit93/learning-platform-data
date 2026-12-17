# Dùng Smart Object để phối hợp hành vi với vị trí tương tác trong màn chơi

Trong Unreal Engine, một NPC thường không chỉ cần **đi đến một nơi** mà còn phải biết **có được dùng nơi đó hay không, đứng ở đâu, quay mặt theo hướng nào, thực hiện hành vi gì và khi nào nhường chỗ**. Ví dụ, ba nhân viên AI cùng muốn sửa một bàn máy chỉ có hai vị trí thao tác. Nếu mỗi NPC chỉ chạy `Move To` đến Actor bàn máy, chúng có thể chồng lên nhau hoặc cùng phát hoạt ảnh tại một vị trí.

**Smart Object** giải quyết bài toán phối hợp đó bằng cách mô tả những *vị trí tương tác* (slot) thuộc một đối tượng trong thế giới, điều kiện sử dụng và dữ liệu hành vi gắn với từng vị trí. Đây là một phần của hệ thống AI và điều hướng trong quy trình phát triển trò chơi bằng Unreal Engine với **Blueprint và C++**, có thể kết hợp Gameplay Framework, Behavior Tree hoặc StateTree, hoạt ảnh và kiểm thử khi đóng gói trò chơi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa **Smart Object**, **slot**, việc **claim/đặt chỗ** và hành vi **use/tương tác**.
- Cấu hình một Smart Object có nhiều vị trí tương tác trong màn chơi.
- Xây dựng luồng AI tìm vị trí phù hợp, giữ chỗ an toàn, di chuyển, thực hiện hoạt ảnh rồi giải phóng vị trí.
- Xử lý trường hợp nhiều NPC cạnh tranh cùng một vị trí, đường đi thất bại hoặc tác vụ bị hủy.
- Kiểm thử và tối ưu hệ thống khi số lượng NPC và Smart Object tăng lên.

## 1. Smart Object nằm ở đâu trong kiến trúc AI?

Giả sử màn chơi có ghế ngồi, trạm sửa chữa, quầy giao dịch và cửa tương tác. Mỗi đối tượng có thể có một hoặc nhiều vị trí hợp lệ để nhân vật đứng hoặc ngồi. Các vị trí này thường khác với tọa độ gốc của Actor: ghế cần điểm tiếp cận phía trước; bàn sửa chữa cần vị trí đứng sát mép bàn; quầy giao dịch có thể có nhiều điểm phục vụ.

| Thành phần | Trách nhiệm chính | Điều **không** tự làm thay cho hệ thống khác |
| --- | --- | --- |
| **Smart Object Actor/Component** | Đặt đối tượng có thể tương tác vào màn chơi và liên kết định nghĩa Smart Object. | Không tự ra quyết định cho NPC. |
| **Smart Object Definition** | Mô tả các slot, biến đổi vị trí/hướng tương đối, điều kiện và dữ liệu hành vi. | Không tự tìm đường cho nhân vật. |
| **Slot** | Biểu diễn một chỗ tương tác cụ thể, có trạng thái sẵn sàng hoặc đang được dùng. | Không thay thế hệ thống va chạm và điều hướng. |
| **Smart Object Subsystem** | Tìm kiếm, quản lý đăng ký và trạng thái chiếm dụng các slot trong thế giới. | Không tự chạy animation montage. |
| **NavMesh / AI MoveTo** | Tính đường đi và đưa NPC tới điểm tiếp cận. | Không quản lý quyền sử dụng slot. |
| **Behavior Tree / StateTree / Gameplay Behavior** | Quyết định thời điểm tìm, đến, dùng và rời Smart Object. | Cần có xử lý thất bại và hủy tác vụ phù hợp. |

Smart Object có thể được dùng cho cả AI lẫn tương tác của người chơi. Tuy nhiên, nó không phải hệ thống tương tác hoàn chỉnh: giao diện nhắc nút bấm, điều kiện nhiệm vụ, cấp phát phần thưởng, âm thanh, Niagara và đồng bộ mạng vẫn cần được triển khai ở lớp gameplay thích hợp.

### Các khái niệm cốt lõi

- **Định nghĩa (Definition):** tài nguyên tái sử dụng, ví dụ `SO_RepairBench`. Nhiều bàn sửa chữa trong các level có thể tham chiếu cùng một định nghĩa.
- **Đối tượng trong màn chơi:** Actor, chẳng hạn `BP_RepairBench`, chứa `SmartObjectComponent` tham chiếu định nghĩa. Vị trí thế giới của slot được tính từ biến đổi của Actor/Component và biến đổi tương đối của slot.
- **Slot:** điểm tương tác riêng lẻ, ví dụ `LeftWorker` và `RightWorker`. Mỗi slot có thể yêu cầu tag hoặc chứa loại dữ liệu hành vi riêng.
- **Bộ lọc truy vấn:** giới hạn các vị trí AI được phép chọn theo khu vực, loại hoạt động, điều kiện người sử dụng và trạng thái khả dụng.
- **Claim handle:** kết quả của thao tác giữ chỗ thành công, dùng để xác định slot mà một tác vụ đang sở hữu. Kết quả tìm kiếm chưa phải là quyền sử dụng.
- **Behavior definition:** dữ liệu mà hệ thống thực thi tương tác sử dụng, ví dụ loại hành vi sửa máy. Việc định nghĩa dữ liệu không đồng nghĩa hành vi đó đã được chạy.

Một slot có thể đi qua luồng trạng thái khái niệm sau:

```text
Khả dụng (free)
   │ Tìm được trong truy vấn
   │ [chưa giữ chỗ]
   ▼
Claim thành công (reserved / claimed)
   │ NPC đến vị trí tương tác và bắt đầu dùng
   ▼
Đang sử dụng (occupied)
   │ Kết thúc, thất bại, hủy hoặc NPC biến mất
   ▼
Giải phóng (release) ──────────────► Khả dụng
```

Tên trạng thái và cách chuyển trạng thái trong API có thể khác nhau theo phiên bản Unreal Engine và lớp hành vi được sử dụng. Nguyên tắc quan trọng là **tìm thấy không có nghĩa là đã đặt được chỗ**, và **mọi nhánh kết thúc đều phải xử lý quyền sử dụng còn giữ**.

## 2. Dựng tình huống: ba NPC, hai vị trí sửa máy

Ta tạo một khu xưởng nhỏ với ba NPC `BP_WorkerNPC_A`, `BP_WorkerNPC_B`, `BP_WorkerNPC_C` và một trạm `BP_RepairBench` có đúng hai slot. Khi nhận công việc `Repair`, hai NPC được nhận chỗ sẽ đến hai phía bàn và phát hoạt ảnh sửa chữa. NPC còn lại tìm trạm khác hoặc đợi một khoảng ngắn trước khi thử lại. Không NPC nào được dùng slot đang thuộc về NPC khác.

**Điều kiện ban đầu:**

1. Màn chơi có mặt đất đi được, `NavMeshBoundsVolume` bao trùm khu xưởng và có đường đi hợp lệ tới hai slot. Trong editor có thể bật hiển thị NavMesh bằng phím `P` để kiểm tra vùng đi được.
2. NPC sử dụng `Character`/`Pawn` có AIController và cơ chế di chuyển thích hợp. Chúng có trạng thái công việc `Idle`, `Travel`, `Repair`, `Leave` (có thể lưu trong Behavior Tree, StateTree hoặc component riêng).
3. Project bật plugin **Smart Objects**. Nếu sử dụng luồng tích hợp Gameplay Behavior hoặc StateTree, bật thêm plugin liên quan theo phiên bản engine và khởi động lại editor khi được yêu cầu.
4. Có hoạt ảnh sửa máy, hoặc tạm thời dùng thời gian chờ vài giây để xác nhận luồng giữ chỗ trước khi tích hợp animation.

### Bước 1 — Định nghĩa và đặt các slot

Tạo tài nguyên **Smart Object Definition** tên `SO_RepairBench`, gồm hai slot:

| Slot | Tọa độ tương đối minh họa | Ý nghĩa |
| --- | --- | --- |
| `LeftWorker` | `(0, -70, 0)` cm | NPC đứng bên trái bàn, hướng về vùng thao tác. |
| `RightWorker` | `(0, 70, 0)` cm | NPC đứng bên phải bàn, hướng về vùng thao tác. |

Các tọa độ chỉ là ví dụ, phải điều chỉnh theo kích thước mesh, capsule nhân vật, root motion và vùng NavMesh thực tế. Cấu hình **rotation** cho từng slot để nhân vật nhìn về bề mặt sửa chữa, đồng thời dành đủ khoảng trống cho capsule và animation. Nếu dự án phân biệt vai trò, có thể dùng Gameplay Tags như `Activity.Repair` để mô tả hoạt động, `Role.Mechanic` để lọc NPC đủ điều kiện. Thuộc tính tag ở mức definition, slot hay bộ lọc phụ thuộc loại dữ liệu và phiên bản plugin; cần kiểm tra đúng nơi áp dụng trong editor.

Tạo `BP_RepairBench` với static mesh đại diện bàn và `SmartObjectComponent` tham chiếu `SO_RepairBench`. Đặt Actor vào level. Di chuyển hoặc xoay Actor phải kéo theo điểm tương tác, vì slot được xác định tương đối với đối tượng. Kiểm tra các gizmo/điểm slot bằng công cụ trực quan của Smart Objects nếu phiên bản engine hỗ trợ.

### Bước 2 — Chọn loại hành vi cho slot

Có hai hướng phổ biến:

- **Tích hợp hệ thống hành vi của engine:** gắn loại behavior definition phù hợp với từng slot (ví dụ tích hợp Gameplay Behavior) và sử dụng task có khả năng chạy hành vi đó. Đây là lựa chọn tốt khi dự án đã dùng hệ thống Smart Object/StateTree hoặc Behavior Tree tích hợp.
- **Tự điều phối tương tác:** đặt một dữ liệu phân loại hành vi cho slot, sau đó để task Blueprint/C++ thực hiện `Move To`, xoay nhân vật, phát montage, kích hoạt hiệu ứng và báo kết thúc. Cách này thuận tiện để hiểu rõ vòng đời claim và xử lý lỗi.

Với bài thực hành này, chọn hướng thứ hai. `SO_RepairBench` biểu diễn **địa điểm và điều kiện dùng chỗ**; task `RepairAtBench` chịu trách nhiệm **di chuyển và hành động**. Khi mở rộng sang tích hợp Behavior Definition có sẵn, phải xác định rõ thành phần nào đang sở hữu việc claim/release để tránh giải phóng hai lần.

### Bước 3 — Truy vấn, lọc, rồi claim

Khi NPC nhận việc sửa chữa, nó truy vấn Smart Object Subsystem trong một phạm vi quanh mình. Bộ lọc tìm các slot dành cho `Activity.Repair`, hợp lệ với vai trò của NPC và còn khả dụng. Không nên mặc định chọn kết quả đầu tiên: kiểm tra đường đi thực tế trên NavMesh, cân nhắc khoảng cách theo đường đi và các ràng buộc gameplay khác.

Quy trình đề xuất:

```mermaid
flowchart TD
    A[NPC nhận việc Repair] --> B[Tìm slot Smart Object phù hợp]
    B --> C{Có ứng viên?}
    C -- Không --> W[Đợi / tìm trạm khác]
    C -- Có --> D[Kiểm tra NavMesh và chọn ứng viên]
    D --> E{Claim slot thành công?}
    E -- Không --> D
    E -- Có --> F[Di chuyển tới slot]
    F --> G{Đến được và còn hợp lệ?}
    G -- Có --> H[Quay hướng, chạy hành vi Repair]
    G -- Không --> R[Cleanup và release]
    H --> R
    R --> I[Trả kết quả, chuyển công việc]
    W --> I
```

**Claim phải được thực hiện trước khi NPC cam kết đi tới một slot.** Nếu cả ba NPC cùng thấy hai slot khả dụng, chỉ hai lệnh claim thành công mới được phép tiếp tục. NPC bị từ chối thử ứng viên khác hoặc vào trạng thái chờ; không di chuyển tới một điểm vừa bị NPC khác giữ. Khi hai NPC cùng chọn một ứng viên ở những thời điểm sát nhau, hãy dựa vào **kết quả claim từ subsystem** thay vì chỉ kiểm tra trạng thái đã đọc trước đó.

### Bước 4 — Đến đúng vị trí và thực hiện hành vi

Sau khi claim:

1. Lưu **claim handle** vào ngữ cảnh tác vụ/NPC, cùng thông tin về slot và đối tượng liên quan. Không chỉ lưu tên Actor: một Actor có thể có nhiều slot.
2. Lấy `Transform` của slot tại thời điểm thích hợp. Dùng vị trí đó làm điểm đến của AI MoveTo hoặc một **approach point** trên NavMesh nếu slot nằm sát mesh/ngoài vùng đi được.
3. Nếu `MoveTo` thành công, kiểm tra lại handle, Actor và slot có còn hợp lệ; xoay nhân vật theo hướng slot, chỉnh vị trí cuối nếu cần rồi phát montage sửa máy.
4. Thời lượng công việc được quyết định bằng kết thúc montage, animation notify, Gameplay Task hoặc tín hiệu gameplay. Chỉ đánh dấu công việc hoàn thành khi điều kiện thành công đã xảy ra.
5. Dừng hoạt ảnh/hiệu ứng liên quan và giải phóng claim trong hàm dọn dẹp dùng chung. NPC quay lại lựa chọn công việc tiếp theo.

**Lưu ý:** `AI MoveTo` thường kết thúc trong một *acceptance radius*, không bảo đảm nhân vật khớp chính xác tay/chân với bàn. Dùng vị trí tiếp cận, chiều quay, motion warping/IK hoặc animation alignment nếu cần tương tác có độ chính xác cao. Kiểm tra cả trường hợp root motion làm nhân vật trôi khỏi điểm slot.

## 3. Mô hình Blueprint để không bỏ sót nhánh thất bại

Tên node Smart Object và cách tích hợp trong Blueprint có thể thay đổi giữa các phiên bản UE 5.x. Sơ đồ dưới đây diễn tả **ý nghĩa các bước**; khi triển khai, tìm các node truy vấn/claim/use/release do plugin phiên bản hiện tại cung cấp, hoặc bọc chúng bằng Blueprint Function Library/C++:

```text
Custom Event: BeginRepairJob
  ├─ Nếu đang có claim -> từ chối bắt đầu tác vụ thứ hai
  ├─ Query Smart Objects (vùng tìm kiếm + filter Repair)
  ├─ Lọc các slot có đường đi hợp lệ; sắp xếp ứng viên
  ├─ Với từng ứng viên:
  │    └─ Try Claim -> nếu thất bại, xét ứng viên tiếp theo
  ├─ Nếu không claim được -> trạng thái Waiting, hẹn thời điểm thử lại
  ├─ Lưu claim handle, lấy slot transform
  ├─ AI MoveTo (đích tiếp cận slot)
  │    ├─ Success -> Validate -> Align -> Play Repair Montage
  │    │                ├─ Completed -> FinishRepair(success)
  │    │                └─ Interrupted -> FinishRepair(failed)
  │    └─ Failed / Aborted -> FinishRepair(failed)
  └─ FinishRepair:
       ├─ Dừng tác vụ, montage, timer và hiệu ứng đang chạy
       ├─ Nếu còn giữ handle hợp lệ -> Release
       ├─ Xóa handle và thông tin slot đã lưu
       └─ Phát kết quả cho Behavior Tree / StateTree
```

Tách `FinishRepair` thành một đường dọn dẹp chung có lợi hơn việc rải `Release` ở nhiều nhánh: `MoveTo` thất bại, NPC chết, chuyển nhiệm vụ, ngắt hoạt ảnh, despawn Actor hoặc hủy task đều có thể đi về cùng một điểm. Hàm dọn dẹp nên **có thể gọi nhiều lần mà vẫn an toàn**: sau khi giải phóng thì xóa handle ngay và các lần gọi tiếp theo không giải phóng lại.

Trong dự án Blueprint, có thể lưu handle và trạng thái tác vụ trong `ActorComponent` quản lý tương tác hoặc task riêng. Nếu cần một biến dữ liệu do plugin không hỗ trợ trực tiếp trong Blackboard, lưu tại thành phần quản lý trên NPC/AIController, còn Blackboard chỉ giữ mục tiêu hoặc trạng thái đơn giản. Tránh lưu claim của NPC A vào biến toàn cục dùng chung cho mọi NPC.

## 4. C++: tách việc tìm kiếm khỏi vòng đời tương tác

C++ hữu ích khi cần kiểm soát nhiều NPC, xử lý callback hủy bất đồng bộ và tập trung logic tái sử dụng. Plugin cung cấp các khái niệm như `USmartObjectSubsystem`, `FSmartObjectRequestResult` và `FSmartObjectClaimHandle`. Ví dụ sau là **mã giả theo phong cách C++**, không phải đoạn mã có thể biên dịch nguyên xi: `QueryRepairSlots`, `TryClaim`, `ResolveSlotTransform` và `ReleaseSlot` là các **hàm bọc do dự án tự cài đặt** dựa trên API của phiên bản Unreal Engine đang dùng.

```cpp
// Pseudocode: quản lý một tác vụ Repair cho từng NPC.
class FRepairInteraction
{
public:
    bool Start(AAIController* Controller)
    {
        if (bActive) return false;

        // Subsystem tìm ứng viên trong vùng hợp lệ; lọc theo activity/user tags.
        auto Candidates = QueryRepairSlots(Controller);
        for (const auto& Candidate : SortByNavigationCost(Candidates, Controller))
        {
            if (!HasNavigableApproach(Candidate, Controller)) continue;

            auto NewClaim = TryClaim(Candidate); // thất bại nếu đã bị giữ
            if (!NewClaim.IsValid()) continue;

            ClaimHandle = NewClaim;              // lưu claim trước bước async
            bActive = true;
            StartMoveTo(Controller, ResolveSlotTransform(ClaimHandle));
            return true;
        }
        return false;
    }

    void OnMoveFinished(bool bMoveSucceeded)
    {
        if (!bActive) return;
        if (!bMoveSucceeded || !IsClaimStillValid(ClaimHandle))
        {
            Finish(false);
            return;
        }
        AlignAndPlayRepairAnimation();            // phát tín hiệu khi xong/ngắt
    }

    void OnRepairAnimationEnded(bool bCompleted) { Finish(bCompleted); }
    void OnTaskAborted()                         { Finish(false); }

private:
    void Finish(bool bSucceeded)
    {
        if (!bActive) return;                    // cleanup idempotent
        bActive = false;
        StopCurrentMoveAndAnimation();

        if (ClaimHandle.IsValid())
        {
            ReleaseSlot(ClaimHandle);
            ClaimHandle = {};                   // không release lần thứ hai
        }
        ReportJobResult(bSucceeded);
    }

    FSmartObjectClaimHandle ClaimHandle;
    bool bActive = false;
};
```

Khi hiện thực mã thật, hãy đối chiếu header/API của **đúng phiên bản Unreal Engine**: chữ ký truy vấn, bộ lọc và việc `Use`/`Release` có thể khác theo cách tích hợp. Các callback từ `MoveTo`, montage, timer hoặc Gameplay Task có thể đến sau khi tác vụ đã hủy; kiểm tra trạng thái/đời sống của NPC trước khi xử lý để tránh dùng Actor đã bị destroy. Nếu một task engine đã tự quản lý claim/release, không thêm đường release thủ công chồng chéo.

### Chọn Behavior Tree hay StateTree?

| Cách điều phối | Cách tổ chức ví dụ | Điểm cần chú ý |
| --- | --- | --- |
| **Behavior Tree** | Task tìm/claim → task di chuyển → task dùng slot → task dọn dẹp. Blackboard giữ trạng thái hoặc mục tiêu; task/component giữ claim handle. | `Abort` có thể xảy ra giữa chừng; đảm bảo cleanup trên đường bị ngắt và đường thất bại. |
| **StateTree** | State `FindStation` → `Travel` → `Repair` → `Leave`; transition `Failed` về `WaitOrRetry`. | `OnExit` của state phải kiểm soát việc dọn dẹp khi chuyển state, kể cả chuyển do sự kiện ngoài. |
| **Gameplay Behavior tích hợp** | Task dùng behavior definition gắn với slot để kích hoạt hành vi. | Xác nhận task/framework đang nắm quyền claim và tự giải phóng ở giai đoạn nào. |

Với một NPC chỉ có vài hành vi, Blueprint và StateTree có thể dễ theo dõi. Với AI đã triển khai Behavior Tree, có thể tiếp tục dùng task/service sẵn có hoặc task tùy biến. Không cần chuyển toàn bộ kiến trúc AI chỉ để sử dụng Smart Objects.

## 5. Các ca cạnh tranh và lỗi phải xử lý

| Tình huống | Hành vi đúng | Lỗi thường gặp |
| --- | --- | --- |
| Ba NPC cùng muốn dùng hai slot | Tối đa hai NPC claim thành công; NPC thứ ba đợi hoặc tìm nơi khác. | Cả ba chỉ kiểm tra `available` rồi cùng chạy `MoveTo`. |
| Slot đang rảnh nhưng đường đi bị chặn | Bỏ ứng viên hoặc giải phóng ngay khi di chuyển thất bại. | Giữ slot vĩnh viễn dù NPC không tới được. |
| NPC bị chuyển sang chiến đấu giữa chừng | Abort di chuyển/animation, release, rồi chuyển trạng thái. | Task cũ tiếp tục chạy song song với combat. |
| Smart Object bị phá hoặc level được unload | Hủy tác vụ, bỏ tham chiếu và xử lý claim không còn hợp lệ. | Truy cập Actor/Component đã bị hủy. |
| NPC bị destroy khi đang tương tác | Cleanup trong đường kết thúc vòng đời phù hợp. | Không giải phóng chỗ khiến NPC khác không dùng được. |
| Hai tác vụ trên cùng NPC gọi claim | Tác vụ thứ hai bị từ chối hoặc phải hủy tác vụ cũ một cách có kiểm soát. | Một NPC giữ nhiều slot ngoài ý muốn. |

### Xử lý hàng đợi và thời gian chờ

Smart Object giúp quản lý chiếm dụng nhưng **không mặc nhiên cung cấp quy tắc xếp hàng** cho gameplay. Trạm hai slot không biết ai cần ưu tiên; game phải định nghĩa chính sách. Có thể cho NPC tìm trạm gần nhất khác, đợi ở vùng chờ, hoặc đăng ký vào hàng đợi do gameplay quản lý. Khi không còn slot, dùng retry có khoảng nghỉ hay sự kiện thông báo slot được giải phóng. Tránh truy vấn lại ở mọi frame hoặc cho tất cả NPC retry đồng thời liên tục.

Một cách thiết kế minh họa: mỗi NPC chỉ query khi nhận việc mới, khi slot cũ bị hủy, hoặc sau khoảng chờ có chút ngẫu nhiên (ví dụ 0,5–1,5 giây). Đây là thông số thử nghiệm, cần điều chỉnh theo nhịp gameplay và số lượng AI, không phải hằng số bắt buộc của engine.

### World Partition, đối tượng động và nhiều người chơi

- **Level streaming/World Partition:** một Actor có thể được nạp hoặc dỡ khi NPC đang đi tới. Tìm hiểu cơ chế đăng ký Smart Object runtime/collection của phiên bản project; xác thực đối tượng và handle sau các thay đổi streaming. Không giả định mọi slot luôn tồn tại.
- **Actor sinh động:** nếu bàn được spawn trong runtime, đảm bảo Smart Object Component được đăng ký với subsystem theo cơ chế hiện hành; nếu bàn di chuyển, cập nhật hoặc lấy lại transform phù hợp trước khi tiếp cận.
- **Multiplayer:** để tránh hai client tự tin rằng cùng giữ một slot, tác vụ claim ảnh hưởng gameplay phải được quyết định ở phía có **authority** (thường là server). Đồng bộ kết quả hành vi/animation/hiệu ứng cần thiết tới client theo kiến trúc replication của game. Không coi việc một client thấy slot trống là bảo đảm claim sẽ thành công.

## 6. Gỡ lỗi và đo hiệu năng

Khi NPC đứng yên hoặc chồng chỗ tại bàn, kiểm tra theo thứ tự dưới đây:

1. **Có tìm thấy Smart Object không?** Xác nhận plugin hoạt động, Actor có component tham chiếu đúng definition, đối tượng đã đăng ký trong level và vùng truy vấn bao phủ nó.
2. **Bộ lọc có loại nhầm slot không?** Đối chiếu activity/user tags, điều kiện role, trạng thái enable và loại behavior mà tác vụ đang yêu cầu.
3. **Claim có thật sự thành công không?** Ghi log `NPC ID`, `Smart Object ID`, `slot`, kết quả claim và thời điểm release. Phân biệt *không tìm thấy* với *tìm thấy nhưng bị NPC khác giữ*.
4. **NPC có đến được điểm tương tác không?** Bật NavMesh, quan sát AI Debugger/Visual Logger và kiểm tra vị trí slot, capsule, vật cản, acceptance radius và hướng quay. Nếu slot nằm trong mesh, tạo điểm tiếp cận hợp lệ.
5. **Hành vi có kết thúc không?** Kiểm tra callback montage/timer, đường abort, người sở hữu claim và đường cleanup khi NPC hoặc Actor bị hủy.

Ở màn chơi lớn, thời gian xử lý có thể tăng vì **truy vấn quá thường xuyên**, lọc nhiều ứng viên, tính đường đi tới mọi slot hoặc nhiều NPC cùng cập nhật trong một frame. Cách giảm tải là giới hạn phạm vi truy vấn, dùng bộ lọc trước khi kiểm tra chi phí đường đi, chỉ thử vài ứng viên tốt nhất, phân tán thời điểm retry và cache thông tin tĩnh khi hợp lệ. Không cache trạng thái *free/claimed* như sự thật lâu dài: phải xác nhận lại thông qua claim tại thời điểm cấp quyền.

Sau khi ổn định trong editor, kiểm thử trong **build đóng gói** trên nền tảng đích. Kiểm tra plugin/module được đưa vào build, dữ liệu Smart Object được nạp đúng trong bản packaged, AI đi được tới slot, montage/hiệu ứng phát đúng và các nhánh hủy vẫn giải phóng tài nguyên. Dùng Unreal Insights hoặc công cụ profiling phù hợp để quan sát chi phí AI và điều hướng nếu số lượng NPC lớn.

## 7. Bài thực hành tự kiểm tra

**Yêu cầu:** trong một level, tạo `BP_RepairBench` dùng `SO_RepairBench` với hai slot và sinh ba NPC cùng có nhiệm vụ sửa máy. Mỗi lượt sửa mất khoảng 4 giây sau khi NPC đã đến nơi. NPC chỉ được đánh dấu hoàn thành khi hành vi sửa kết thúc; khi không còn slot thì phải chờ hoặc tìm bàn khác.

**Các bước kiểm chứng:**

| Thử nghiệm | Cách chạy | Kết quả mong đợi |
| --- | --- | --- |
| Hoạt động cơ bản | Cho một NPC nhận việc. | NPC tìm slot, claim, đến đúng hướng, sửa máy, release. |
| Tranh chấp | Cho cả ba NPC nhận việc gần như đồng thời. | Không quá hai NPC sửa ở bàn cùng lúc; không chồng lên cùng slot. |
| Hủy giữa đường | Khi NPC đang `MoveTo`, chuyển sang trạng thái `Combat`. | NPC bỏ việc; slot của nó được trả lại để NPC khác dùng. |
| Bị chặn đường | Chặn lối tới một slot hoặc đặt điểm tiếp cận ngoài NavMesh. | NPC chọn ứng viên khác hoặc thất bại có kiểm soát; không để claim bị kẹt. |
| Hủy đối tượng | Hủy bàn hoặc unload khu vực trong lúc có NPC tương tác. | Tác vụ cũ kết thúc an toàn, không truy cập Actor không hợp lệ. |
| Chạy lâu | Lặp lại nhiều lượt công việc và gián đoạn. | Số slot được giữ quay về 0 khi tất cả NPC đã rời trạm. |

**Câu hỏi tự đối chiếu**

1. Vì sao không được dùng vị trí Actor bàn thay cho vị trí slot? — Vì một bàn có thể có nhiều điểm tương tác với hướng khác nhau; vị trí gốc Actor không biểu diễn chỗ đứng an toàn.
2. Vì sao `Find` thành công chưa đủ để di chuyển? — Vì hai NPC có thể cùng nhìn thấy một slot; chỉ claim thành công mới cấp quyền dùng chỗ.
3. Xử lý gì nếu montage bị ngắt sau khi NPC đã claim? — Dừng hành vi còn chạy, báo thất bại/hủy phù hợp, release handle và xóa tham chiếu.
4. Smart Object có tự quản lý thứ tự xếp hàng không? — Không; game phải định nghĩa chính sách chờ, ưu tiên hoặc chuyển sang trạm khác.
5. Khi dùng hệ thống Gameplay Behavior/StateTree tích hợp, điều cần xác nhận trước khi tự gọi release là gì? — Phải xác định ai sở hữu claim và liệu task/framework đã tự giải phóng slot hay chưa.

## Ghi nhớ

Smart Object là **điểm giao giữa dữ liệu của thế giới và quyết định của AI**: definition mô tả nơi và cách tương tác; subsystem quản lý tìm kiếm và giữ slot; AIController/Behavior Tree/StateTree quyết định hành động; NavMesh đưa NPC tới nơi; animation và gameplay thực thi tương tác. Thiết kế đúng vòng đời **find → claim → move → use → release**, đặc biệt trên đường abort và thất bại, sẽ giúp nhiều NPC sử dụng chung môi trường mà không tranh chấp vị trí hoặc kẹt tài nguyên.
