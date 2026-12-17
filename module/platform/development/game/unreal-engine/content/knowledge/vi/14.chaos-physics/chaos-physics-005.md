# Dùng Physics Asset cho va chạm cơ thể và trạng thái ragdoll

> **Trọng tâm:** Physics Asset không phải lớp vỏ bám theo từng tam giác của Skeletal Mesh. Nó là mô hình gồm các body đơn giản và constraint, dùng để xác định phần nào có thể tham gia mô phỏng và các phần ấy được nối với nhau ra sao. Bài này dựng một con rối bảng gỗ cách điệu trong bảo tàng ảo: chuyển từ tư thế trưng bày sang mô phỏng nhẹ, rồi đặt lại bằng một instance mới.
>
> **Nguyên tắc cốt lõi:** Tách dữ liệu asset, trạng thái body, chính sách collision và trạng thái ứng dụng. Một nút đã được gọi không chứng minh mọi body đã mô phỏng; một vật đã ngủ cũng không có nghĩa mô phỏng đã tắt.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích quan hệ giữa Skeleton, Skeletal Mesh, Physics Asset, body, shape và constraint bằng một ví dụ không phải nhân vật người.
- Tạo và rà soát Physics Asset đủ nhỏ để hiểu được từng body, thay vì chấp nhận toàn bộ kết quả sinh tự động.
- Cấu hình collision giữa các phần của con rối và giữa con rối với bục, phân biệt collision nội bộ với response theo channel.
- Dựng luồng Blueprint có kiểm tra đầu vào cho hai thao tác “Thả mô phỏng” và “Đặt lại”, không phát lệnh vật lý liên tục trên Tick.
- Ghi bằng chứng theo từng body và từng generation của instance, phân biệt lỗi cấu hình, lỗi yêu cầu và kết quả quan sát.
- Nhận ra giới hạn của reset bằng tạo mới, mô phỏng một nhánh và việc pha trộn pose; không coi chúng là các tên gọi khác nhau của cùng một thao tác.

## 1. Bối cảnh, đầu ra và giới hạn

Con rối bảng gỗ cách điệu gồm phần giữa và hai cánh trang trí, không phải mô hình sinh học. Hai nút UI cho phép thả mô phỏng nhẹ lên một bục gần bên dưới và đặt lại bằng instance mới. Ragdoll là tập body khớp nối, không nhất thiết giống người; xem [Physics Asset Editor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-asset-editor-in-unreal-engine?application_version=5.6).

Bài không dùng lực đẩy, chuyển động nhanh, mạng, cloth, Character hay phục hồi tư thế tại chỗ.

| Nội dung cần tạo | Vai trò |
|---|---|
| SK_PuppetBoard | Mesh rig ba bone của đồ chơi |
| PA_PuppetBoard | Ba body, hai constraint |
| BP_PuppetPiece | Sở hữu Skeletal Mesh Component và hàm kiểm tra |
| BP_PuppetExhibit | Bục, Home, instance hiện hành và state machine |
| WBP_PuppetControls | Hai nút gọi đúng Exhibit |
| E_PuppetExhibitState | Booting, Ready, Simulating, Resetting, Error, Ending |
| GM_PuppetGallery, L_PuppetGallery | Controller cục bộ và cảnh một Exhibit |
| Hồ sơ P01–P12 | Cấu hình, quan sát và kết quả từng ca |

Các tên là hợp đồng ví dụ, không phải asset mặc định của engine. Cần một mesh đã rig đúng ba bone và được phép sử dụng; nếu thiếu, dừng tại chuẩn bị. Static Mesh đổi tên không trở thành Skeletal Mesh.

**Giới hạn xác nhận:** Graph là đặc tả triển khai, bảng là tiêu chí nghiệm thu. Không có kết quả build hay chạy Unreal kèm theo. Runtime mặc định **NOT RUN**; chỉ đổi PASS/FAIL từ bằng chứng thực tế.

## 2. Phân biệt bone, body, shape và constraint

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Bone | Nút trong cây pose | flap_l là con của core |
| Body | Phần cứng có trạng thái vật lý riêng | Body gắn với flap_l |
| Shape | Hình collision của một body | Một box bao cánh trái |
| Constraint | Giới hạn chuyển động tương đối giữa hai body | Khớp cánh trái–core |
| Physics Asset | Tập body và constraint | PA_PuppetBoard |
| Skeletal Mesh Component | Instance trong world dùng mô hình ấy | PuppetMesh của một Piece |
| State ứng dụng | Quyền nhận yêu cầu hiện tại | Resetting từ chối Release |

Một body có thể có nhiều shape. Một bone có thể không có body; bone dùng để biến dạng hoặc trang trí không nhất thiết cần mô phỏng riêng. Ba bone đều có body trong fixture chỉ là quyết định giúp dễ kiểm kê.

Kiểm tên bone thuộc mesh không chứng minh asset có body đó. Cần vừa rà cấu trúc trong Editor, vừa đọc trạng thái từng body sau yêu cầu. Đừng tăng damping để che shape gắn sai bone, hay kéo mesh để khớp một box đặt sai.

Physics Asset là tài nguyên dùng chung; trạng thái Ready và Generation thuộc vòng chạy. Sửa asset có thể ảnh hưởng nhiều instance. Component cũng có thể dùng Physics Asset override, nên bài so `Get Physics Asset` hiệu lực với `ExpectedPhysicsAsset`, không chỉ nhìn tên asset trong Content Browser. So danh tính không thay việc rà nội dung.

## 3. Fixture con rối và hệ tọa độ

### 3.1. Hợp đồng mesh và bone

Dùng đơn vị centimet trong cảnh, scale component và Actor đều là `(1,1,1)`. Con rối giống bảng trang trí phẳng trong mặt phẳng XZ; chiều dày theo Y. Các bone có rotation và scale tham chiếu nhất quán:

```text
core                 // root bone, gốc mesh
├── flap_l            // pivot tại (-11, 0, 0) trong mesh reference pose
└── flap_r            // pivot tại ( 11, 0, 0) trong mesh reference pose
```

Đây là hierarchy bắt buộc của fixture. Không thêm một bone `root` không có body rồi vẫn dùng `core` như thể nó là root của mesh. Nếu dự án có hierarchy khác, cần viết lại hợp đồng tên và đường đi của body, không thay tên tùy tiện ở một graph.

| Phần | Tâm hình trong mesh reference pose | Kích thước đầy đủ đề xuất |
|---|---|---|
| Phần giữa | `(0,0,0)` | X=20, Y=6, Z=28 cm |
| Cánh trái | `(-20,0,0)` | X=16, Y=4, Z=20 cm |
| Cánh phải | `(20,0,0)` | X=16, Y=4, Z=20 cm |

Các kích thước là dữ kiện cho đồ chơi ảo, không phải thông số vật liệu hay cơ cấu thật. Mỗi phần được skin cứng vào bone tương ứng để người học nhìn rõ body đang điều khiển phần nào. Trang trí nhỏ có thể nằm trong cùng phần, nhưng không cần một body riêng cho từng chi tiết.

Điểm khó thường gặp: tâm body được nhập theo không gian của bone, còn bảng trên mô tả vị trí trong reference pose của mesh. Vì pivot `flap_l` ở X=-11, tâm box cánh trái trong không gian bone là X=-9, không phải X=-20. Hai số ấy chỉ trùng khi bone nằm ngay ở gốc mesh.

### 3.2. Bục và vị trí trưng bày

Đặt `BP_PuppetExhibit` tại world origin, rotation bằng không, scale một. Bục dùng cube có cạnh gốc 100 cm, scale `(1.6,1.6,0.1)`, tâm ở `(0,0,75)`. Khi đó:

- Kích thước bục là 160 × 160 × 10 cm.
- Mặt trên bục ở Z=80 cm.
- `Home` là Scene Component tại vị trí tương đối `(0,0,100)`, rotation không, scale một.
- Piece mới sinh tại world transform của Home.
- Tại reference pose, đáy phần giữa là Z=100−14=86 cm, cao hơn mặt bục 6 cm.

Khoảng cách nhỏ giúp tập trung vào chuyển quyền điều khiển pose và các body khớp nối. Không cần làm con rối văng ra khỏi bục để chứng minh ragdoll. Kết quả đúng cũng không buộc hai cánh phải đạt một góc cuối cụ thể.

Fixture không có PhysicsBody khác, không có Actor di động đi qua, không có animation scale và không có Actor kéo parent trong khi mô phỏng. Nếu có khác biệt, ghi nó thành biến thử nghiệm mới.

### 3.3. Tư thế trưng bày tối giản

Phiên bản nền tảng dùng reference pose, không yêu cầu Animation Blueprint hay Animation Sequence. Đặt Animation Mode của `PuppetMesh` là **Use Animation Asset**, để Anim to Play trống và không có Post Process Anim Blueprint tác động pose. Khi chưa mô phỏng, mesh hiển thị tư thế tham chiếu.

“Trở về pose” trong bài nghĩa là Piece mới dùng lại cấu hình mặc định ấy. Đây không phải hệ blend về một clip đang chạy. Nếu cần animation về sau, phải bổ sung rõ nguồn pose, skeleton tương thích, chính sách dừng/tiếp tục và thời điểm lấy pose ban đầu; không được bật ngẫu nhiên một clip rồi coi mọi bước kiểm tra còn nguyên.

## 4. Tạo Physics Asset có thể kiểm kê

Tạo Physics Asset từ menu của Skeletal Mesh hoặc bật tùy chọn tạo lúc import; đặt tên PA_PuppetBoard rồi mở bằng Physics Asset Editor. Epic mô tả hai hướng tạo trong [Physics Asset Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-asset-editor-in-unreal-engine?application_version=5.6).

Min Bone Size có thể khiến bone nhỏ bị bỏ qua; Primitive Type quyết định hình khởi tạo; Create Joints ảnh hưởng constraint sinh ra. Tra [Tools and Profiles](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-asset-editor-in-unreal-engine---tools-and-profiles?application_version=5.6) khi chọn tùy chọn. Kết quả tự sinh chỉ là đầu vào để rà soát, không phải nghiệm thu.

Với fixture: chọn ba bone, tạo một box cho mỗi body và hai constraint từ cánh tới core. Bỏ phần tử thừa; nhìn trước, trên và bên; lưu rồi mở lại. Lập bảng có đúng ba body và hai liên kết. Nếu thử regenerate sau khi đã tinh chỉnh, dùng bản sao rõ revision vì thao tác có thể thay dữ liệu đã sửa.

## 5. Chỉnh body và shape theo dữ kiện

| Bone gắn body | Tâm box theo bone | Half extent X,Y,Z | Physics Type |
|---|---|---|---|
| core | (0,0,0) | (10,3,14) cm | Default |
| flap_l | (-9,0,0) | (8,2,10) cm | Default |
| flap_r | (9,0,0) | (8,2,10) cm | Default |

Rotation box bằng không. Half extent là nửa kích thước đầy đủ; nếu panel hiển thị size thay vì extent, đổi theo đúng nhãn. Chọn từng body và xem overlay cùng mesh để xác nhận cả bone gắn, tâm lẫn kích thước.

Bộ giá trị khởi đầu: mass override core=1.0 kg, mỗi cánh=0.25 kg; gravity bật; Linear Damping=0.2; Angular Damping=2.0. Đây là tham số đồ chơi ảo, không xác nhận vật liệu thật hay bảo đảm ổn định cho mọi mesh. Kiểm shape/frame trước khi chỉnh damping; không dùng mass cực lớn để tạo một neo giả.

Physics Type Default cho phép hành vi theo component, khác lựa chọn Kinematic hay Simulated của body; tham khảo [Physics Bodies Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-bodies-reference-for-unreal-engine?application_version=5.6). Fixture không bí mật giữ một body cố định.

Hồ sơ asset ghi: tên bone/body, số shape, tâm/kích thước/orientation, Physics Type, mass/damping, scale và asset path. Gán revision nội bộ như PuppetBoard_R01. Sau khi sửa asset phải cập nhật revision và kiểm lại ca liên quan; ảnh của bản cũ không chứng nhận bản mới.

## 6. Nối các body bằng constraint có chủ đích

| Liên kết trong hồ sơ | Hai body | Pivot trong mesh reference pose |
|---|---|---|
| J_Core_Left | core — flap_l | (-11,0,0) |
| J_Core_Right | core — flap_r | (11,0,0) |

Tên constraint hiển thị có thể khác; phải kiểm đúng cặp body. Không thêm neo world: toàn bộ hệ được thả lên bục.

Tại reference pose, hai frame của mỗi khớp phải trùng vị trí. Đặt trục X đỏ của frame theo chiều Y mesh, vuông góc mặt bảng, để dùng twist như một bản lề trong XZ. Xem trục và giới hạn, không suy orientation từ chiều dài render mesh. Tra quy trình trong [Editing Physics Asset Constraints](https://dev.epicgames.com/documentation/en-us/unreal-engine/editing-physics-asset-constraints-in-unreal-engine?application_version=5.6).

Cả hai khớp: Linear X/Y/Z Locked; Swing 1/2 Locked; Twist Limited 35 độ; drive và breakable tắt. Giới hạn không ép cánh phải đạt 35 độ. Không sửa frame sai bằng cách khóa mọi trục hoặc tăng drive.

| Cặp body | Self-collision |
|---|---|
| core — flap_l | Disabled |
| core — flap_r | Disabled |
| flap_l — flap_r | Enabled |

Tắt collision cặp kề tránh contact chống lại liên kết. Ở pose đầu, các box vẫn không chồng nhau. Cặp không kề giữ khả năng contact; giới hạn khớp và shape phải được kiểm cùng nhau. Bảng cặp trong asset không điều khiển contact với Pad; đó là nhiệm vụ của response ở level.

## 7. Collision trong level: kiểm cả hai phía

Pad dùng cube có simple collision, Mobility=Static. PuppetMesh là Movable. Dùng Custom preset để cấu hình không bị che bởi một tên preset dự án:

| Thuộc tính | Pad | PuppetMesh |
|---|---|---|
| Object Type | WorldStatic | PhysicsBody |
| Collision Enabled mặc định | Query and Physics | No Collision |
| WorldStatic response | Ignore | Block |
| PhysicsBody response | Block | Block |
| Response khác, kể cả trace | Ignore | Ignore |
| Simulate Physics mặc định | false | false |
| Gravity | không dùng | true |

PuppetMesh không cần Generate Overlap Events hay Simulation Generates Hit Events vì UI không lấy đầu vào từ contact. Khi thả, graph đổi nó sang Query and Physics. Pad là nguồn mặt đỡ duy nhất; trang trí khác không có collision trong vùng fixture.

[Collision Response Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6) giải thích chế độ collision và tương tác response hai phía. Không dùng preset Ragdoll rồi mặc định mọi dự án giống nhau.

Kiểm riêng bốn câu hỏi: có body không; body báo mô phỏng không; collision vật lý có bật không; hai phía có response phù hợp không. Ba cờ body=true không chứng minh Pad sẽ đỡ vật nếu Pad Ignore PhysicsBody. Ảnh vật nằm trên một mesh cũng không chứng minh đúng collider đang đỡ.

## 8. Sản phẩm mẫu: con rối bảng trưng bày đầu-cuối

**Kịch bản bàn giao:** người phụ trách dựng một Exhibit duy nhất trong L_PuppetGallery. Đầu vào cố định là SK_PuppetBoard ba bone, PA_PuppetBoard revision R01 với ba body/hai constraint, bảng cặp self-collision ở mục 6, Pad/Home của mục 3 và camera chỉ quan sát cảnh ảo. Đầu ra là bộ Piece–Exhibit–Widget dưới đây cùng graph ở mục 9–10, cảnh tích hợp ở mục 11 và hồ sơ P01–P12 ở mục 12. Đây là một sản phẩm xuyên suốt, không phải ba snippet có thể ghép tùy ý.

Một vòng hợp lệ đi từ audit asset/cảnh → sinh Candidate → kiểm đúng asset và cờ ban đầu → Ready → yêu cầu thả → đọc ba cờ → Simulating → quan sát → rút instance → sinh generation mới. Mỗi cổng có dữ liệu đọc lại và nhánh dừng; không lấy giao diện đẹp thay cho các cổng ấy.

### 8.1. Phân tích lựa chọn thiết kế

| Quyết định | Vì sao chọn | Đổi lại và dấu hiệu cần đối chiếu |
|---|---|---|
| Ba body với tên bone cố định | Người học kiểm được từng shape, từng liên kết và từng cờ thay vì một nhãn “ragdoll=true” | Fixture không tổng quát cho skeleton bất kỳ; đối chiếu ba tên và ba hàng readback trong cùng generation |
| Tách asset audit khỏi ValidateConfiguration | Getter xác nhận đầu vào hiệu lực nhưng không chứng minh skin weight, frame và cặp collision bên trong đúng | Cờ audit cần hồ sơ revision thực, không được bật chỉ để qua Branch; sửa asset làm bằng chứng cũ hết hiệu lực |
| Hai node All Bodies với vai trò tách biệt | Trạng thái body và trọng số pose là hai lớp, UI cần biết đúng điều đã được yêu cầu | Ba cờ true chỉ cho qua cổng trạng thái; P03 vẫn cần quan sát contact/liên kết đúng fixture |
| Exhibit giữ vòng đời, Widget chỉ gửi ý định | Reset không để UI tiếp tục thao tác trên Piece cũ; caller khác vẫn đi qua cùng state guard | Cần report rõ State và Generation; kiểm P04/P07 bằng caller trực tiếp thay vì nút đã disable |
| Thay instance thay vì reset pose tại chỗ | Có ranh giới khởi tạo lại rõ ràng, không cần suy ngược pose đang mô phỏng về reference pose | Đổi object identity và có khoảng chờ; hệ ngoài phải lấy Piece hiện hành, không giữ reference cũ |
| Timer một lần kèm Ending guard | Công việc hẹn lịch có chủ sở hữu và điểm hủy khi level kết thúc | Thời gian 0.05 giây không chứng minh solver hoặc hủy object đã hoàn tất; nghiệm thu P11 theo vòng đời, không theo số frame |

**Nhánh ngoại lệ:** asset không khớp hoặc chưa audit thì Candidate bị từ chối trước Ready; thiếu một cờ sau lệnh thả thì Retire và Error, không chấp nhận “hai phần trông đã chạy”; Reset thất bại giữ ActivePiece=None và không tăng Generation. Các nhánh này có thể cho ra một hồ sơ từ chối đúng dù chưa có ca mô phỏng thành công. Chúng không cho phép chuyển P03 từ NOT RUN sang PASS.

### 8.2. Thành phần và state machine

```text
BP_PuppetExhibit
├── SceneRoot
├── Pad                  // mặt đỡ không mô phỏng
└── Home                 // mốc sinh, không phải parent của Piece

BP_PuppetPiece           // Actor sinh độc lập, không attach vào Home
└── SceneRoot
    └── PuppetMesh       // SK_PuppetBoard, PA_PuppetBoard

WBP_PuppetControls
├── Button_Release
├── Button_Reset
└── Text_Status
```

Piece nhận world transform từ Home nhưng không attach vào đó. Không kéo Actor về Home trên Tick; vị trí Actor không đại diện vị trí từng body. SceneRoot riêng cũng không làm cả ragdoll thành một khối cứng.

| State | Release | Reset | Ý nghĩa |
|---|---|---|---|
| Booting | Từ chối | Từ chối | Khởi tạo |
| Ready | Cho phép | Cho phép | Instance mới, cấu hình cơ bản đạt |
| Simulating | Từ chối lặp | Cho phép | Readback đủ ba body=true |
| Resetting | Từ chối | Từ chối | Đã rút instance cũ, chờ tạo mới |
| Error | Từ chối | Cho thử lại | Cổng kiểm tra thất bại |
| Ending | Từ chối | Từ chối | Đang kết thúc |

Ready không chứng minh runtime đã đạt mọi ca. Simulating không có nghĩa vật đã ổn định hay đã ngủ.

```mermaid
flowchart TD
    A[BeginPlay] --> B[Kiểm fixture và Controller]
    B -->|Lỗi| E[Error]
    B -->|Đạt| C[SpawnFresh]
    C --> D[Kiểm asset và bone]
    D -->|Lỗi| E
    D -->|Đạt| F[Ready]
    F -->|Release| G[Bật collision và body]
    G --> H[Đọc cờ từng body]
    H -->|Thiếu| E
    H -->|Đủ| I[Simulating]
    F -->|Reset| J[Resetting]
    I -->|Reset| J
    E -->|Reset| J
    J --> K[Retire và hủy Piece]
    K --> L[Timer một lần]
    L --> C
    F -->|EndPlay| M[Ending]
    I -->|EndPlay| M
    J -->|EndPlay| M
    E -->|EndPlay| M
```

**Vì sao thay instance?** Cách này khôi phục cấu hình mặc định rõ ràng, không phải suy root transform từ pose đang mô phỏng và có ranh giới generation để bỏ tham chiếu cũ. Đổi lại, object identity thay đổi và có khoảng trống ngắn khi reset.

Tắt physics không tự giải hết pose/transform. Phục hồi tại chỗ cần thiết kế riêng; không gọi thay instance là “blend mượt”. Hệ có dữ liệu cần giữ nên lưu chúng tại Exhibit hoặc một đối tượng nghiệp vụ ổn định, không gắn UI chặt vào Piece tạm thời.

## 9. Triển khai BP_PuppetPiece

### 9.1. Biến và dữ liệu

Gán Skeletal Mesh Asset=SK_PuppetBoard và Physics Asset Override=PA_PuppetBoard trên PuppetMesh; không chỉ gán ExpectedPhysicsAsset. Hai ô phục vụ hai vai trò khác nhau.

Tạo Actor Blueprint với hierarchy ở mục 8, Tick của Actor tắt. Các biến:

| Biến | Kiểu | Giá trị |
|---|---|---|
| ExpectedPhysicsAsset | Physics Asset Object Reference | PA_PuppetBoard |
| RequiredBones | Array of Name | core, flap_l, flap_r |
| bAssetAuditApproved | Boolean, class default | false trước khi rà soát; true sau khi bảng body/constraint được ký nhận |
| bRetired | Boolean | false |
| bStarted | Boolean | false |

### 9.2. Hàm ValidateConfiguration

Hàm Blueprint đồng bộ, đầu ra `Success: bool`, `Reason: string`. Nối các Branch theo thứ tự, lỗi nào gặp trước thì trả lý do tương ứng:

```text
ValidateConfiguration:
  if bRetired:
      return false, "PIECE_RETIRED"
  if PuppetMesh không hợp lệ:
      return false, "MESH_COMPONENT_MISSING"
  if Get Skeletal Mesh Asset(PuppetMesh) không hợp lệ:
      return false, "SKELETAL_MESH_MISSING"
  if ExpectedPhysicsAsset không hợp lệ:
      return false, "EXPECTED_ASSET_MISSING"
  if Get Physics Asset(PuppetMesh) != ExpectedPhysicsAsset:
      return false, "EFFECTIVE_ASSET_MISMATCH"
  if bAssetAuditApproved == false:
      return false, "ASSET_AUDIT_REQUIRED"
  BoneNames = Get Bone Names(PuppetMesh)
  for Bone in RequiredBones:
      if BoneNames không chứa Bone:
          return false, "BONE_MISSING:" + Bone
  return true, "CONFIG_BASIC_OK"
```

`Get Bone Names` lấy danh sách bone của component; dùng `For Each Loop with Break` hoặc một hàm phụ để tạo nhánh trả lỗi. Khi dựng Blueprint, không nối nhầm chân Completed thành Success=true sau một lần đã phát hiện lỗi: giữ biến local `bAllFound` mặc định true, đổi false ở nhánh thiếu, rồi chỉ trả một lần ở cuối vòng lặp.

Danh sách RequiredBones là class default cố định đúng ba tên trong fixture. Không để danh sách rỗng vô tình khiến vòng lặp hoàn tất và chấp nhận asset. Thêm guard `Length == 3` và kiểm so sánh từng tên với cấu hình đã định nếu bạn mở biến này cho người khác sửa.

### 9.3. Hàm ReadSimulationFlags

Đầu ra `bAllSimulating`, `bNoneSimulating`, `FlagSummary`. Dùng cùng ba tên cố định:

```text
ReadSimulationFlags:
  CoreSim  = Is Simulating Physics(PuppetMesh, Bone Name = core)
  LeftSim  = Is Simulating Physics(PuppetMesh, Bone Name = flap_l)
  RightSim = Is Simulating Physics(PuppetMesh, Bone Name = flap_r)
  bAllSimulating  = CoreSim AND LeftSim AND RightSim
  bNoneSimulating = NOT(CoreSim OR LeftSim OR RightSim)
  FlagSummary = "core=" + CoreSim
              + ";flap_l=" + LeftSim
              + ";flap_r=" + RightSim
```

Không để Bone Name trống rồi suy kết quả đó đại diện cả asset. API cho phép hỏi body được chỉ định; xem [Is Simulating Physics](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Physics/IsSimulatingPhysics). Một false có thể do body không mô phỏng hoặc không có body phù hợp; nó không tự giải thích nguyên nhân.

Hàm này chỉ được gọi sau khi xác nhận Piece và component còn hợp lệ. Ghi cả ba cờ trong report giúp tìm được trường hợp một cánh khác hai phần còn lại; một phép OR gộp thành “đang ragdoll” sẽ che lỗi ấy.

### 9.4. Hàm BeginSoftSimulation

Đầu ra giống ValidateConfiguration và thêm `FlagSummary`. Các lệnh dưới đây là node Blueprint trên đúng `PuppetMesh`, không phải trên Pad hay SceneRoot:

```text
BeginSoftSimulation:
  FlagSummary = "NOT_READ"
  ValidateConfiguration
  nếu thất bại -> trả false, Reason

  nếu bStarted -> trả false, "ALREADY_STARTED"

  Set Collision Enabled(PuppetMesh, Query and Physics)
  Set All Bodies Simulate Physics(PuppetMesh, New Simulate = true)
  Set All Bodies Physics Blend Weight(
      PuppetMesh, Physics Blend Weight = 1.0,
      Skip Custom Physics Type = false)
  Wake All Rigid Bodies(PuppetMesh)

  ReadSimulationFlags
  nếu bAllSimulating:
      bStarted = true
      trả true, "SIM_FLAGS_CONFIRMED", FlagSummary
  ngược lại:
      trả false, "SIM_FLAGS_INCOMPLETE", FlagSummary
```

Hai node “All Bodies” có nhiệm vụ khác nhau: một node yêu cầu trạng thái mô phỏng ở body, node còn lại đặt trọng số pose vật lý. Bài dùng trọng số 1.0, không tạo một dải blend liên tục. Theo tài liệu, [Set All Bodies Simulate Physics](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Physics/SetAllBodiesSimulatePhysics) không đổi cờ mô phỏng của component. Vì vậy không đọc một cờ tổng rồi phủ nhận kết quả từng body.

Không thêm `Set Simulate Physics`, `Set Physics Blend Weight` và các node tương tự ở nơi khác chỉ vì tên gần giống. Một API tổng khác có thể kèm quy tắc tự bật/tắt mô phỏng và tôn trọng Physics Type riêng. Hợp đồng của bài là hai lệnh “All Bodies” ở một nơi, với asset đã rà soát.

Readback cờ chỉ xác nhận trạng thái các body tại lúc đọc, không chứng minh solver đã tiến một bước hay hình đã ổn định. Không đủ cờ thì báo lỗi và Retire, không chờ vô hạn để tự đổi thành thành công.

### 9.5. Hàm Retire

Hàm không có latent node và gọi được nhiều lần an toàn:

```text
Retire:
  nếu bRetired -> return
  bRetired = true
  nếu PuppetMesh hợp lệ:
      Set Collision Enabled(PuppetMesh, No Collision)
      Set All Bodies Simulate Physics(PuppetMesh, false)
      Set All Bodies Physics Blend Weight(PuppetMesh, 0.0, false)
  Set Actor Hidden In Game(self, true)
```

Retire không tự Destroy Actor; Exhibit làm bước ấy để giữ một nơi quản lý vòng đời. Nó cũng không hứa đưa con rối về Home. Tác dụng của nó là rút một instance khỏi tương tác trước khi hủy, tránh hai instance đang hoạt động chồng lên nhau trong quá trình reset.

## 10. Triển khai BP_PuppetExhibit và Widget

### 10.1. Biến của Exhibit

Đặt SceneRoot, Pad và Home của Exhibit là Static; Piece là Actor độc lập có mesh Movable. Không di chuyển Exhibit khi chạy. Tạo các biến:

| Biến | Kiểu | Giá trị đầu |
|---|---|---|
| State | E_PuppetExhibitState | Booting |
| ActivePiece | BP_PuppetPiece Object Reference | None |
| Controls | WBP_PuppetControls Object Reference | None |
| LocalController | Player Controller Object Reference | None |
| ViewCamera | Camera Actor Object Reference, Instance Editable | Camera đặt trong level |
| SavedHomeTransform | Transform | Ghi ở BeginPlay sau kiểm tra |
| Generation | Integer | 0 |
| ReportSerial | Integer | 0 |
| ResetHandle | Timer Handle | Invalid |
| bFixtureApproved | Boolean, Instance Editable | false cho đến khi rà soát cảnh |
| LastMessage | String | BOOTING |

Enum và các Blueprint có thể cần được tạo rỗng rồi Compile trước khi chọn kiểu tham chiếu lẫn nhau. `ActivePiece` chỉ trỏ tới một instance hiện hành; không tìm bằng “Actor đầu tiên trong level”. Không dùng Get All Actors of Class mỗi lần bấm nút.

`bFixtureApproved` xác nhận một người đã kiểm đúng bục, Home, asset, không gian trống và không có nguồn thay pose/collision ngoài hợp đồng. Nó không phải chức năng phát hiện vật cản. Nếu đổi level hoặc thêm đối tượng vào fixture, hạ cờ và rà lại.

### 10.2. Hàm CheckFixtureBasics

Trả `Success` và `Reason`, kiểm theo thứ tự:

1. Pad và Home hợp lệ.
2. bFixtureApproved=true.
3. Scale Actor và world scale của Home gần `(1,1,1)`, sai số mỗi trục không quá 0.001.
4. Actor ở origin, rotation không; Home ở world `(0,0,100)`, rotation không, sai số vị trí 0.01 cm và góc 0.01 độ.
5. Pad không mô phỏng và vẫn là WorldStatic, Query and Physics, Block đối với PhysicsBody.
6. Khi đang chạy một vòng reset, Home vẫn khớp SavedHomeTransform trong các sai số trên.

Dùng các node Get Transform/Get World Transform, Break Transform, so sánh vector/góc theo sai số và các getter collision tương ứng. Không dùng phép so sánh chuỗi hiển thị của transform. Trả mã như `FIXTURE_NOT_APPROVED`, `HOME_TRANSFORM_CHANGED` hoặc `PAD_FILTER_MISMATCH` theo lỗi đầu tiên.

Các kiểm tra này không quét toàn level, không biết bên trong asset có bao nhiêu constraint và không kiểm skin weight. Bảng rà soát thủ công vẫn là đầu vào bắt buộc. Tính rõ ràng của giới hạn kiểm tra quan trọng hơn một hàm đặt tên “ValidateEverything”.

### 10.3. Hàm PublishStatus

Đầu vào `Message` và `Flags` là string. Hàm không đổi State:

```text
PublishStatus(Message, Flags):
  ReportSerial += 1
  LastMessage = Message
  nếu ActivePiece hợp lệ:
      PieceLabel = Get Display Name(ActivePiece)
  ngược lại:
      PieceLabel = "<none>"

  Text = "report=" + ReportSerial
       + " | generation=" + Generation
       + " | state=" + State
       + " | piece=" + PieceLabel
       + " | result=" + Message
       + " | flags=" + Flags

  Print String(Text, Print to Log=true)
  nếu Controls hợp lệ:
      Controls.RefreshControls(State, Text)
```

Generation chỉ tăng khi một Piece mới được tạo và chấp nhận; ReportSerial tăng với mọi report, kể cả từ chối lệnh. Vì vậy hai lần log cùng generation không đồng nghĩa có hai Piece, và một report mới không tự chứng minh có một bước mô phỏng mới.

### 10.4. BeginPlay và SpawnFresh

Trong BeginPlay:

1. State=Booting; lấy Get Player Controller với index 0 vào LocalController.
2. Nếu Controller hoặc ViewCamera không hợp lệ, State=Error, PublishStatus với lý do tương ứng rồi dừng.
3. Chạy CheckFixtureBasics; thất bại thì báo Error và dừng.
4. Lưu Home world transform vào SavedHomeTransform.
5. Create Widget với class WBP_PuppetControls, Owning Player=LocalController, Exhibit=self trên chân Expose on Spawn.
6. Nếu Widget không hợp lệ, báo `WIDGET_CREATE_FAILED` qua log; không sinh Piece.
7. Add to Viewport; Show Mouse Cursor=true; Set Input Mode Game and UI với focus tới Controls.
8. Set View Target with Blend trên Controller tới ViewCamera, Blend Time=0.
9. Gọi SpawnFresh.

`SpawnFresh` là hàm đồng bộ không có Delay:

```text
SpawnFresh:
  nếu State không phải Booting và không phải Resetting:
      PublishStatus("SPAWN_REJECTED_STATE", "-")
      return

  CheckFixtureBasics
  nếu thất bại:
      State = Error
      PublishStatus(Reason, "-")
      return

  nếu ActivePiece hợp lệ:
      State = Error
      PublishStatus("ACTIVE_PIECE_STILL_PRESENT", "-")
      return

  Candidate = Spawn Actor from Class(
      BP_PuppetPiece,
      Spawn Transform = SavedHomeTransform,
      Collision Handling Override = Always Spawn,
      Owner = self)

  nếu Candidate không hợp lệ:
      State = Error
      PublishStatus("SPAWN_FAILED", "-")
      return

  Candidate.ValidateConfiguration
  Candidate.ReadSimulationFlags nếu cấu hình cơ bản đạt
  nếu cấu hình không đạt hoặc bNoneSimulating == false:
      chụp Reason và Flags phù hợp
      Candidate.Retire
      Destroy Actor(Candidate)
      State = Error
      PublishStatus("NEW_PIECE_REJECTED:" + Reason, Flags)
      return

  ActivePiece = Candidate
  Generation += 1
  State = Ready
  PublishStatus("NEW_PIECE_READY", FlagSummary)
```

Nếu cấu hình cơ bản đạt nhưng có cờ mô phỏng true ngay lúc mới sinh, đặt Reason=`NEW_PIECE_ALREADY_SIMULATING`. Không sử dụng một biến Reason còn giữ “CONFIG_BASIC_OK” để mô tả nhánh lỗi này. Nếu cấu hình không đạt, Flags có thể ghi `NOT_READ_CONFIG_INVALID`.

Always Spawn được chọn vì fixture đã dành riêng vùng sinh và Piece mặc định No Collision. Nó không tự chứng nhận vùng đó trống. Tuyệt đối không lấy lựa chọn này làm cách bỏ qua kiểm tra cảnh cho một hệ tương tác có môi trường bất kỳ.

### 10.5. RequestRelease

Tạo hàm public không có tham số để Widget gọi:

```text
RequestRelease:
  nếu State != Ready:
      PublishStatus("RELEASE_REJECTED_STATE", "-")
      return

  nếu ActivePiece không hợp lệ:
      State = Error
      PublishStatus("ACTIVE_PIECE_MISSING", "-")
      return

  CheckFixtureBasics
  nếu thất bại:
      State = Error
      ActivePiece.Retire
      PublishStatus(Reason, "-")
      return

  ActivePiece.BeginSoftSimulation
  nếu Success:
      State = Simulating
      PublishStatus("SIM_FLAGS_CONFIRMED", FlagSummary)
  ngược lại:
      ActivePiece.Retire
      State = Error
      PublishStatus(Reason, FlagSummary)
```

Nhánh lỗi không để một hệ chỉ có hai trong ba body mô phỏng tiếp tục như bình thường. Piece vẫn có thể còn tồn tại nhưng đã bị Retire, ẩn và No Collision; nút Reset sẽ hủy nó rồi tạo mới. Trong state Error, không “thử gọi thêm lần nữa” trên một phần của instance cũ.

### 10.6. RequestReset và callback hữu hạn

Reset được phép từ Ready, Simulating hoặc Error. Hạ state trước mọi thao tác dọn:

```text
RequestReset:
  nếu State không thuộc {Ready, Simulating, Error}:
      PublishStatus("RESET_REJECTED_STATE", "-")
      return

  State = Resetting
  Clear and Invalidate Timer by Handle(ResetHandle)

  nếu ActivePiece hợp lệ:
      ActivePiece.Retire
      Destroy Actor(ActivePiece)
  ActivePiece = None

  PublishStatus("RESET_PENDING", "-")
  Set Timer by Event(
      Event = FinishReset,
      Time = 0.05,
      Looping = false,
      Return Value -> ResetHandle)

FinishReset:                 // Custom Event của Exhibit
  Clear and Invalidate Timer by Handle(ResetHandle)
  nếu State != Resetting:
      return
  SpawnFresh
```

Khoảng 0.05 giây chỉ là khoảng hẹn lịch hữu hạn trước khi dựng thế hệ mới; không phải bằng chứng đã có đúng một frame, solver đã hội tụ hay mọi máy đều dọn object ở cùng thời điểm. Bảo đảm chức năng nằm ở việc instance cũ đã bị Retire và không còn được ActivePiece trỏ tới.

Trong thời gian chờ, cả hai nút bị vô hiệu hóa và nhãn nói “Đang đặt lại”. State guard vẫn tồn tại trong hàm để bảo vệ các caller khác, không chỉ dựa vào giao diện.

Nếu spawn mới thất bại, giữ Error và ActivePiece=None. Không tự hồi sinh instance cũ đã bị hủy, không tăng Generation giả và không tiếp tục báo Ready từ status text của vòng trước.

### 10.7. EndPlay

Trong Event EndPlay:

1. State=Ending trước.
2. Clear and Invalidate Timer by Handle(ResetHandle).
3. Nếu ActivePiece hợp lệ, gọi Retire rồi Destroy Actor.
4. ActivePiece=None.
5. Nếu Controls hợp lệ, Remove from Parent rồi gán None.
6. Nếu LocalController còn hợp lệ, trả Input Mode về Game Only và ẩn mouse cursor cho fixture một gian trưng bày này.

Không gọi RequestReset từ EndPlay. Callback FinishReset cũng kiểm state nên không có lý do tạo thêm Piece sau khi Exhibit kết thúc. Quy tắc input cuối cùng chỉ phù hợp cảnh đơn này; ở ứng dụng nhiều màn UI, quyền sở hữu cursor/input phải được một UI coordinator quản lý thay vì Exhibit tùy ý giành lại.

### 10.8. Widget không sở hữu trạng thái vật lý

Đặt mặc định hai Button disabled và Text_Status=BOOTING, tránh nút hoạt động trước report đầu tiên.

Trong WBP_PuppetControls, tạo biến `Exhibit` kiểu BP_PuppetExhibit Object Reference, bật Instance Editable và Expose on Spawn.

- OnClicked Button_Release: nếu Exhibit hợp lệ, gọi RequestRelease; nếu không, đặt Text_Status=`EXHIBIT_MISSING` và tắt cả hai nút.
- OnClicked Button_Reset: cùng kiểm tra rồi gọi RequestReset.
- Không lưu tham chiếu ActivePiece trong widget.
- Không trực tiếp gọi node physics từ widget.
- Không dùng binding trên Tick để quyết định body có đang mô phỏng.

Hàm RefreshControls nhận State và chuỗi Text:

| State nhận vào | Release enabled | Reset enabled | Text hiển thị |
|---|---|---|---|
| Ready | true | true | Report đầy đủ |
| Simulating | false | true | Report đầy đủ |
| Error | false | true | Lý do lỗi, cho phép thử reset |
| Booting, Resetting, Ending | false | false | Report hoặc trạng thái chuyển tiếp |

Dùng Set Is Enabled của từng Button và Set Text của Text_Status. Tránh một hàm RefreshControls lại gọi RequestReset, gây vòng lặp ngầm giữa UI và state machine.

## 11. Lắp level và lần theo một vòng sử dụng

Tạo GM_PuppetGallery từ GameModeBase, Default Pawn Class=None, giữ Player Controller mặc định; chọn làm GameMode Override của L_PuppetGallery. Như vậy có Controller cho UI mà không sinh Pawn có collider vào fixture.

Đặt Camera Actor tại ví dụ (240,-320,200), nhìn về (0,0,95). Gán nó cho ViewCamera của Exhibit tại origin. Camera chỉ quan sát cảnh ảo. Trang trí khác không có collision trong vùng Pad. Rà asset và cảnh trước khi bật các cờ audit.

Compile Blueprint và xử lý lỗi trước khi Play. Chưa chạy được thì giữ NOT RUN.

| Bước | State | Bằng chứng cần có |
|---|---|---|
| BeginPlay hoàn tất | Ready | generation=1, một Piece, ba cờ false |
| Release | Simulating | Cùng generation/Piece, ba cờ true |
| Quan sát | Simulating | Khớp giữ liên kết, contact phù hợp với Pad |
| Reset | Resetting | ActivePiece=None, instance cũ Retire |
| Callback thành công | Ready | generation tăng một, Piece mới, ba cờ false |
| Release tiếp | Simulating | Dữ liệu của generation mới |

Không đòi các vòng trùng góc hoặc từng pixel. Fixture kiểm trạng thái, liên kết và cảnh, không phải replay vật lý quyết định tuyệt đối.

Mẫu report dưới đây **không phải log đã chạy**:

```text
report=<n> | generation=<g> | state=Ready
piece=<instance hiện hành> | result=NEW_PIECE_READY
flags=core=false;flap_l=false;flap_r=false

report=<n+1> | generation=<g> | state=Simulating
piece=<cùng instance> | result=SIM_FLAGS_CONFIRMED
flags=core=true;flap_l=true;flap_r=true

report=<n+2> | generation=<g> | state=Resetting
piece=<none> | result=RESET_PENDING | flags=-

report=<n+3> | generation=<g+1> | state=Ready
piece=<instance mới> | result=NEW_PIECE_READY
flags=core=false;flap_l=false;flap_r=false
```

Ghi engine/build/map, revision asset và sai khác cùng bằng chứng thật; không chép mẫu để điền PASS.

## 12. Ma trận nghiệm thu và các cổng ngoại lệ

Mỗi hàng đánh giá độc lập từ điều kiện nền được nêu. Trước khi thực hiện một biến thể, phục hồi đúng fixture và revision cần kiểm. Cột kết quả bắt đầu là NOT RUN.

| Mã | Điều kiện / thao tác | Kết quả cần đối chiếu |
|---|---|---|
| P01 | Bắt đầu level nền đã audit | Một Piece Ready, generation=1, ba cờ false; UI đúng |
| P02 | Từ P01, bấm Release một lần | Cùng Piece, ba cờ true, state Simulating |
| P03 | Sau P02, quan sát với overlay phù hợp | Ba phần không tách rời khớp; không xuyên qua Pad; ghi hình và cấu hình |
| P04 | Khi Simulating, gửi RequestRelease lần nữa | Không gọi physics lần nữa; state/generation giữ nguyên; caller trực tiếp nhận report từ chối |
| P05 | Reset từ Simulating | Piece cũ Retire; chờ hữu hạn; Piece mới Ready, generation tăng một, ba cờ false |
| P06 | Reset ngay từ Ready | Tạo thế hệ mới đúng một lần; không tạo hai Piece sử dụng được |
| P07 | Gọi RequestReset hai lần liên tiếp trong cùng graph thử | Lần đầu Resetting; lần sau bị state guard từ chối; chỉ một callback có hiệu lực |
| P08 | Bản kiểm cấu hình đặt bAssetAuditApproved=false | Candidate bị từ chối, không Ready, lý do ASSET_AUDIT_REQUIRED |
| P09 | Bản kiểm cấu hình gán ExpectedPhysicsAsset khác asset hiệu lực | Error với EFFECTIVE_ASSET_MISMATCH, không bật mô phỏng |
| P10 | Khi Ready, hủy Piece thủ công bằng thao tác debug rồi gửi Release | Error ACTIVE_PIECE_MISSING; Reset hợp lệ có thể tạo lại |
| P11 | Gửi Reset rồi kết thúc level trước callback | Timer bị dọn; không tạo generation mới sau EndPlay |
| P12 | Sau vòng bình thường, đọc cờ khi vật đã nằm yên | Có thể vẫn true; không tự đổi state Ready vì hình đã yên |

P04 và P07 cần một caller thử trực tiếp vì button bị disable có thể không phát OnClicked. Trong bản kiểm phát triển, tạo một Custom Event riêng nối Sequence tới hai lời gọi cùng hàm; gọi nó qua luồng debug được bạn chủ động thêm, rồi loại luồng thử khỏi bản giao diện chính. Không coi việc bấm một nút đã disable là bằng chứng state guard trong hàm đã chạy.

Với P08/P09, dùng bản sao fixture phục vụ kiểm cấu hình, giữ tên variant trong hồ sơ và không sửa âm thầm asset nền. Những ca này kiểm cổng từ chối, không kiểm động lực học. Không “sửa cho xanh” bằng cách tự đổi ExpectedPhysicsAsset hoặc bỏ guard trong hàm.

Đối với P03, ảnh render một mình chưa đủ. Cần biết asset/body nào đang dùng, cảnh có đúng một Pad và overlay tương ứng với cùng lần chạy. Không có một kết quả cờ hay ảnh duy nhất chứng minh mọi mặt của hệ.

### Cổng bàn giao

Bộ bàn giao gồm:

- Danh sách asset cùng revision và ba bảng body, constraint, self-collision.
- Đặc tả graph Piece, Exhibit và Widget đã được đối chiếu với bản triển khai.
- Hồ sơ từng ca, có PASS/FAIL/NOT RUN và bằng chứng tương ứng.
- Các điểm chưa xác nhận như phiên bản target khác, animation bổ sung hoặc khác biệt đóng gói.
- Cam kết phạm vi: một player cục bộ, một Exhibit, không physics actor ngoài fixture.

Một lỗi FAIL không bị bù bằng việc những ca khác PASS. Nếu chỉ hoàn tất rà soát tĩnh graph, hãy bàn giao là “đã dựng/đã đọc graph, runtime NOT RUN”, không đổi thành “ragdoll đã kiểm thử hoàn chỉnh”.

## 13. Mô phỏng một nhánh và phục hồi pose

“All Bodies Below” nói tới cây bone, không phải vùng thấp hơn trong world. flap_l và flap_r là hai nhánh ngang hàng: chọn nhánh trái không tự chọn nhánh phải. Một hệ chỉ mô phỏng cánh cần định nghĩa bone bắt đầu, Include Self, body tồn tại, phần còn kinematic và nguồn pose. Tra chữ ký trong [SkeletalMeshComponent API 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/SkeletalMeshComponent?application_version=5.6); bài không chạy Python.

Trọng số pose không phải mức collision hay gravity. Phục hồi tại chỗ cần đồng bộ transform Actor/component, pose bone, trạng thái mô phỏng và thời điểm cập nhật. Chỉ Set Actor Transform về Home không chứa đủ thông tin ấy. Fixture chọn thay instance, không giả vờ đã giải blend về animation. Physical Animation profile và cloth simulation cũng không tự xuất hiện khi đổi tên state.

## 14. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa trong phạm vi fixture |
|---|---|---|
| Một cánh không đi theo đúng phần hiển thị | Shape/body gắn nhầm bone hoặc skin weight sai; hình và collision mất liên hệ | Chọn từng bone, body và phần mesh trong reference pose; sửa đúng lớp dữ liệu trước khi thử lại |
| Tên bone có đủ nhưng một cờ luôn false | Có bone nhưng thiếu body hoặc yêu cầu chưa tác động body ấy; đếm bone có thể cho Ready giả và che một phần không mô phỏng | Đối chiếu ba body trong asset hiệu lực với ba tên cố định; giữ audit=false khi thiếu và đọc lại cờ sau khi sửa đúng asset, không chỉ chạy Get Bone Names |
| Mới bật là hệ chuyển động bất thường | Shape xuyên nhau hoặc frame constraint không khớp có thể tạo yêu cầu contact trái với liên kết; tăng damping ngay sẽ che gốc sai | Trở về reference pose, xem overlay từng cặp kề và hai frame, sửa đúng một biến rồi tạo lượt mới; không kết luận nguyên nhân chỉ từ hình chuyển động |
| Vật nằm trên bục nhưng rung nhỏ kéo dài | Contact/constraint hoặc cấu hình body nhỏ có thể chưa phù hợp; hình yên chưa đủ để suy đã ngủ | Ghi cấu hình, kiểm shape và frame, rồi mới thử damping vừa phải; không chốt nguyên nhân chỉ từ hình |
| Body báo true nhưng đi qua Pad | Chế độ collision/response một phía sai hoặc Pad thiếu collider; cờ mô phỏng không bảo đảm có contact nên report có thể bị hiểu là P03 đã đạt | Đối chiếu Query and Physics, hai response PhysicsBody–WorldStatic và simple geometry thật của Pad; lưu cấu hình sửa rồi chạy lại P03, không chỉ đổi chữ PASS |
| Không thấy thay đổi pose dù đã gửi lệnh | Gọi nhầm target, thiếu body, trọng số pose sai hoặc nguồn animation ghi đè có thể làm hình không đại diện yêu cầu; lặp node sẽ trộn thêm yếu tố | Ghi target/asset và ba cờ, rà node blend weight cùng Post Process/nguồn pose, khôi phục fixture nền trước; không phát lệnh physics trên Tick để che vấn đề |
| UI báo Ready nhưng vật còn là instance cũ | Reset chỉ sửa text hoặc Generation mà không thay ActivePiece; lần thả sau có thể tiếp tục một object không còn đúng cấu hình khởi tạo | So PieceLabel trước/sau, ActivePiece=None ở Resetting và ba cờ false khi Ready mới; nối lại đúng chuỗi Retire/Destroy/Spawn, không tăng Generation bằng nút UI |
| Hai con rối xuất hiện sau reset | Nhiều Exhibit hoặc callback/lệnh sinh không qua guard có thể tạo hai body đang contact và hai chủ sở hữu; chỉ ẩn render sẽ giữ sai trạng thái | Đếm Exhibit và instance được sử dụng, kiểm timer một lần/guard ActivePiece; rút đúng instance cũ rồi dựng lại lượt nền, không dùng render-only để giấu bản dư |
| Hủy level rồi vẫn có luồng đặt lại | Callback chưa dọn hoặc EndPlay gọi lại reset làm công việc cũ đi qua ranh giới vòng đời; generation mới có thể xuất hiện ngoài quyền sử dụng | Đặt Ending trước, clear/invalidate handle, để callback kiểm State và tuyệt đối không gọi RequestReset từ EndPlay; đối chiếu P11 với report của cùng lượt |
| Gán một preset quen tên nhưng kết quả khác dự án khác | Preset/channel tùy dự án có thể khác; tên quen làm người dựng bỏ qua response và suy sai nguyên nhân mất contact | Mở bảng response hai phía, so từng mode/object type/response với mục 7 và lưu vào hồ sơ; không sửa hàng loạt preset toàn dự án chỉ để fixture đạt |
| Reset “giật” về tư thế mới | Fixture thay instance chứ không blend liên tục; diễn giải nó là lỗi pose sẽ dẫn tới lời hứa khôi phục tại chỗ chưa được thiết kế | Ghi rõ đặc tính thay object và khoảng chờ trên UI/hồ sơ; nếu cần chuyển mượt, đặt hợp đồng nguồn pose/vòng đời riêng thay vì thay một node trong graph này |
| Vật đã nằm yên nhưng UI vẫn Simulating | Ngủ chỉ là trạng thái solver, không đồng nghĩa tắt mô phỏng; nhìn hình yên rồi tự chuyển Ready có thể cho phép Release lặp trên instance cũ | Đọc đủ ba cờ cùng thời điểm quan sát, giữ state ứng dụng theo hợp đồng và dùng Reset tạo generation mới; không suy cờ false từ ảnh tĩnh |

Epic gợi ý kiểm xuyên lấn và liên kết khi xử lý chuyển động mất ổn định, đồng thời xem lại damping cho rung nhỏ trong [Troubleshooting Common Physics Asset Errors](https://dev.epicgames.com/documentation/en-us/unreal-engine/troubleshooting-common-physics-asset-errors-in-unreal-engine?application_version=5.6). Các dấu hiệu trong bảng là hướng điều tra, không phải chẩn đoán chắc chắn của mọi project.

Không bắt đầu bằng đổi solver toàn dự án, bật nhiều tùy chọn nâng cao hoặc tăng substepping chỉ để một fixture ba body trông ổn. Giữ quy mô nhỏ giúp kiểm được từng giả thuyết và không ảnh hưởng những hệ khác.

## 15. Chi phí và giới hạn vận hành

Fixture giữ ba body, không phát yêu cầu trên Tick, UI chỉ cập nhật khi report và reset dùng một timer một lần. Những lựa chọn này giúp giải thích và kiểm kê hệ, không phải kết quả benchmark.

Chi phí còn phụ thuộc số shape, constraint, contact, instance và cấu hình chạy. Bài không có số đo frame time. Muốn so sánh cần build, phần cứng và điều kiện đo cụ thể. Pooling thay spawn/destroy bằng việc khôi phục object đã dùng nên phải có hợp đồng reset riêng, không phải bật một tùy chọn là xong.

## 16. Bài thực hành

Mỗi bài dưới đây bắt đầu từ fixture nền R01 trừ khi đề nói khác. Không cộng dồn các thay đổi của bài trước vào bài sau. Viết lời giải và bằng chứng cần thu trước khi mở đáp án. Bài 1–2 tách dữ liệu hình học/collision, bài 3–4 xử lý đầu vào và lệnh lặp, bài 5–6 yêu cầu thiết kế hợp đồng và lập hồ sơ tổng hợp. Bài có suy luận số học không yêu cầu chạy Unreal để tính; kết quả ấy không tự chứng nhận các hàng runtime.

### Bài 1 — Tâm shape theo hai không gian

Một người nhập tâm box cánh trái là `(-20,0,0)` trực tiếp trong không gian bone `flap_l`, trong khi bone ấy có pivot mesh-space tại `(-11,0,0)`. Bỏ qua rotation và scale vì đều đơn vị/không. Hãy tính tâm box thu được trong mesh reference pose, chỉ ra sai lệch so với hợp đồng và đề xuất cách kiểm bằng overlay.

### Bài 2 — Tách collision khỏi cờ mô phỏng

Report sau Release ghi `core=true;flap_l=true;flap_r=true`. Khi rà lại Pad, bạn thấy Object Type=WorldStatic nhưng response với PhysicsBody là Ignore. Nêu điều report đã xác nhận, điều chưa xác nhận và thay đổi tối thiểu để phục hồi fixture. Có được chỉ đổi text từ FAIL sang PASS sau khi chỉnh Details không?

### Bài 3 — Một bone không có body

Mesh vẫn có đủ ba bone nhưng một bản Physics Asset thử nghiệm chỉ có body core và flap_r. ExpectedPhysicsAsset được gán đúng bản thử ấy. Người dựng chưa cập nhật bảng rà soát. Hãy giải thích tại sao Get Bone Names không phát hiện thiếu body, cổng nào phải ngăn dùng asset này và readback nào có thể cho thấy yêu cầu không đạt. Không đề nghị bỏ guard hoặc bật cờ audit không có bằng chứng.

### Bài 4 — Chuỗi yêu cầu lặp

Bắt đầu Ready, Generation=7. Một caller thử trực tiếp gửi RequestReset hai lần liên tiếp trước callback; callback duy nhất sau đó thành công. Liệt kê state sau mỗi bước, số Piece mới được chấp nhận và Generation cuối. Phân biệt số report với số generation.

### Bài 5 — Yêu cầu “giữ nguyên object”

Một nhóm muốn khi bấm Reset, object vẫn giữ nguyên danh tính vì một hệ khác đang lưu reference tới nó. Họ đề nghị giữ mọi graph của bài nhưng thay Destroy Actor bằng Set Actor Transform về Home. Nêu vì sao đó không đáp ứng đủ hợp đồng mới, dữ liệu nào cần thiết kế thêm và một phương án phân chia trách nhiệm để không khóa UI vào Piece cũ.

### Bài 6 — Hồ sơ trước khi kết luận

Bạn nhận ba mẩu bằng chứng: ảnh render con rối nằm yên, report ba cờ true thuộc generation=3, ảnh overlay asset không ghi revision. Hãy lập một danh sách tối thiểu để xác nhận P03 và P12 mà không ghép dữ liệu từ các lần chạy khác nhau. Nêu ít nhất một kết luận phải để NOT RUN khi chưa bổ sung bằng chứng.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1.** Trong điều kiện đề bài, tâm mesh-space bằng vị trí pivot cộng tâm bone-space: `-11 + (-20) = -31` cm theo X. Hợp đồng cần X=-20, nên box lệch thêm 11 cm về trái. Tâm local đúng là X=-9. Chọn đúng body flap_l, nhìn overlay cùng mesh từ trước và trên, đối chiếu cả tâm lẫn kích thước; không kéo render mesh để khớp box sai.

**Bài 2.** Report xác nhận ba body được hỏi đang báo mô phỏng tại lúc đọc; nó không xác nhận contact với Pad. Phục hồi response Pad với PhysicsBody thành Block và rà phía PuppetMesh cùng geometry Pad theo bảng. Lưu revision/configuration mới rồi chạy lại ca liên quan; không lấy thao tác chỉnh Details làm bằng chứng runtime PASS.

**Bài 3.** Danh sách bone thuộc mesh, không phải danh sách body asset. Bảng audit phải phát hiện thiếu flap_l trước khi cho Ready; giữ bAssetAuditApproved=false nên Candidate bị từ chối. Nếu một cấu hình sai lọt qua do quy trình audit không đúng, Is Simulating Physics với flap_l có thể trả false và làm SIM_FLAGS_INCOMPLETE. Đó là lớp phòng vệ bổ sung, không phải lý do bỏ rà soát asset.

**Bài 4.** Lần đầu đổi Ready thành Resetting, Retire/hủy Piece cũ và đặt một timer. Lần thứ hai thấy Resetting nên từ chối, không tạo timer thứ hai. Callback tạo đúng một Piece được chấp nhận, State=Ready và Generation=8. Có report cho reset chờ, từ chối và Ready mới nên ReportSerial tăng nhiều lần, nhưng Generation chỉ tăng một. Nếu callback thất bại thì đề không còn đúng giả định thành công và Generation vẫn 7.

**Bài 5.** Transform Actor không chứa đầy đủ pose và trạng thái của mọi body. Hợp đồng giữ object cần xác định nguồn pose khôi phục, transform component/root, cách dừng physics, dọn vận tốc, trọng số blend, attachment, thời điểm cập nhật và phục hồi dữ liệu ứng dụng. Phương án ít ràng buộc hơn là hệ ngoài lưu một ID nghiệp vụ tại Exhibit, lấy Piece hiện hành khi cần; nếu bắt buộc giữ object thật thì phải thiết kế reset tại chỗ riêng và nghiệm thu lại, không thay một node rồi giữ nguyên lời hứa.

**Bài 6.** Cần engine/build/map, asset hiệu lực và revision, generation cùng danh tính Piece, thời điểm hoặc report serial, cấu hình Pad/self-collision, overlay thuộc đúng cảnh và quan sát runtime tương ứng. P03 chưa được PASS từ ảnh render đơn lẻ và overlay không revision. P12 cần đọc cờ lúc vật quan sát nằm yên trong cùng generation; report cũ không gắn thời điểm ấy chưa đủ. Giữ những hàng chưa ghép được bằng chứng là NOT RUN.

</details>

## 17. Câu hỏi tự kiểm tra

1. Một body có thể có nhiều shape không, và điều đó có làm nó thành nhiều body mô phỏng độc lập?
2. Vì sao bài kiểm asset hiệu lực của component thay vì chỉ nhìn Physics Asset trong Content Browser?
3. Query Only có đáp ứng yêu cầu contact vật lý với Pad không?
4. Một instance không attach vào Home vẫn có thể được sinh đúng vị trí Home bằng cách nào?
5. Tại sao không dùng cờ tổng của component để thay toàn bộ ba phép đọc body trong fixture?
6. Thay instance và blend về animation có cùng ý nghĩa đối với tham chiếu object không?
7. Tại sao EndPlay phải dọn timer dù callback đã kiểm State?
8. Khi chưa chạy Unreal, phần nào của ma trận có thể được mô tả và phần nào không được tự đánh PASS?

<details>
<summary>Đáp án tự kiểm tra và lý do</summary>

1. Có thể có nhiều shape cùng một body. Chúng mô tả hình collision của cùng phần cứng; không tạo các phần độc lập có constraint riêng chỉ vì thêm một shape.
2. Component có thể dùng override hoặc đang được gán khác dự kiến. Kiểm danh tính hiệu lực loại một nhầm lẫn đầu vào; vẫn phải rà nội dung asset ấy.
3. Không. Query Only phục vụ truy vấn, không phải chế độ collision vật lý cần cho fixture. Còn phải kiểm response hai phía và body/geometry phù hợp.
4. Lấy world transform của Home làm Spawn Transform. Việc khởi tạo ở cùng transform không đòi quan hệ attachment về sau.
5. Luồng dùng Set All Bodies Simulate Physics không đổi cờ component theo tài liệu; ba body có thể khác trạng thái. Đọc đúng tên giúp kiểm chính điều đã yêu cầu.
6. Không. Thay instance đổi object identity; blend pose nói về sự đóng góp vào pose và có thể vẫn dùng cùng object. Hệ lưu reference phải hiểu lựa chọn thiết kế.
7. Dọn timer giảm callback không cần thiết và làm quyền sở hữu rõ ràng; state guard là lớp phòng vệ thêm, không phải lý do giữ công việc đã hết hạn.
8. Có thể mô tả graph, dữ kiện và kết quả kỳ vọng, đồng thời ghi rà soát tĩnh nếu đã làm thật. Các hàng runtime phải giữ NOT RUN tới khi có lần thực hiện và bằng chứng tương ứng.

</details>

## 18. Checklist nghiệm thu / rà soát

- [ ] Đúng mesh đồ chơi ba phần, đúng hierarchy và scale một.
- [ ] Có ba body đúng bone, shape được fit theo không gian bone.
- [ ] Bảng constraint có đúng hai liên kết, frame và trục đã được đối chiếu.
- [ ] Bảng self-collision phân biệt cặp kề với contact cùng WorldStatic.
- [ ] Pad có collider và response phù hợp; không có nguồn mặt đỡ giấu trong cảnh.
- [ ] Asset hiệu lực của component được so với ExpectedPhysicsAsset.
- [ ] Cờ audit chỉ bật sau rà soát, không được dùng để che lỗi.
- [ ] Release dùng đúng target và đọc đủ ba cờ body, không phát yêu cầu theo Tick.
- [ ] Reset rút instance cũ khỏi sử dụng trước khi tạo thế hệ mới.
- [ ] Widget gọi Exhibit, không giữ Piece cũ và không điều khiển physics trực tiếp.
- [ ] Timer một lần được dọn khi kết thúc; không spawn từ EndPlay.
- [ ] Report phân biệt serial, generation, danh tính Piece và snapshot cờ.
- [ ] Không gọi reset bằng tạo mới là blend mượt hoặc giữ nguyên object.
- [ ] Mỗi ca có PASS/FAIL/NOT RUN đúng bằng chứng; không tuyên bố build/runtime khi chưa thực hiện.

**Kết luận:** Hệ đơn giản nhưng giải thích được từng body, shape, constraint và cổng trạng thái có ích hơn một ragdoll phức tạp không kiểm kê được. Chỉ kết luận tới mức bằng chứng thực tế cho phép.

## 19. Tài liệu tham khảo

Editor được đối chiếu theo UE 5.6; trang API Blueprint không ghim phiên bản đang mở ở UE 5.9. Đây là kiểm tra tài liệu, không phải xác nhận engine của dự án hay kết quả chạy. So chữ ký node và hành vi với bản đang dùng trước khi triển khai.

- [Physics Asset Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-asset-editor-in-unreal-engine?application_version=5.6): tra vai trò body/constraint trong Skeletal Mesh, hai đường tạo Physics Asset và cách mở Editor; dùng để kiểm đúng loại tài nguyên của fixture.
- [Tools and Profiles](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-asset-editor-in-unreal-engine---tools-and-profiles?application_version=5.6): tra Min Bone Size, Primitive Type và Create Joints trước khi sinh hoặc tái sinh; đối chiếu kết quả thay vì coi generation tự động là audit.
- [Physics Bodies Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-bodies-reference-for-unreal-engine?application_version=5.6): tra Physics Type, mass, gravity và damping; phân biệt giá trị cấu hình body với cờ mô phỏng đọc lúc chạy.
- [Editing Constraints](https://dev.epicgames.com/documentation/en-us/unreal-engine/editing-physics-asset-constraints-in-unreal-engine?application_version=5.6): tra chọn, dịch, xoay và hiển thị giới hạn constraint trong Physics Asset Editor; đối chiếu frame thay vì suy trục từ render mesh.
- [Collision Response Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): tra collision mode, object type và response; dùng để đọc cấu hình PuppetMesh–Pad mà không phụ thuộc tên preset dự án.
- [Set All Bodies Simulate Physics](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Physics/SetAllBodiesSimulatePhysics): tra target Skeletal Mesh Component và phạm vi bật cờ của các bone body; lưu ý node không đổi cờ bSimulatePhysics của component.
- [SkeletalMeshComponent API](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/SkeletalMeshComponent?application_version=5.6): tra nhóm All Bodies, phạm vi theo bone và trọng số physics blend ở UE 5.6; dùng làm tài liệu đối chiếu API, bài không chạy Python.
- [Troubleshooting Physics Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/troubleshooting-common-physics-asset-errors-in-unreal-engine?application_version=5.6): tra dấu hiệu xuyên lấn và rung nhỏ, vai trò rà shape/frame trước khi chỉnh damping; các gợi ý không thay bằng chứng nguyên nhân của lượt đang kiểm.
