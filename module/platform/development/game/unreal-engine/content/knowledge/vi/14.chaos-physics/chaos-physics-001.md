# Thiết lập mô phỏng vật lý, khối lượng và trọng tâm cho vật thể

> **Trọng tâm:** Một vật thể nhìn thấy trong màn chơi chưa chắc đã có một body được Chaos mô phỏng. Bài này giúp bạn đi từ Static Mesh, cấu hình collision và component đến một vật thể có khối lượng, trọng tâm và trạng thái mô phỏng có thể đọc lại.
>
> **Nguyên tắc cốt lõi:** Phân biệt giá trị muốn đặt, giá trị engine báo lại và chuyển động thực sự quan sát được. Không dùng việc vật thể “có vẻ nặng” để xác nhận khối lượng, và không dùng vị trí pivot để suy ra trọng tâm.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Chỉ đúng nơi lưu hình học collision của asset, nơi đặt cấu hình theo component và nơi đọc trạng thái mô phỏng đang chạy.
2. Thiết lập một Static Mesh Component có mobility, collision và simulation tương thích, không nhầm việc phát hiện va chạm với việc phát sự kiện.
3. Chọn giữa khối lượng tự tính và khối lượng override; đọc `Get Mass` để kiểm tra thay vì chép nguyên con số nhập vào.
4. Giải thích Center Of Mass Offset khác pivot, transform và vị trí world của trọng tâm như thế nào.
5. Dựng một Blueprint bàn trưng bày có bốn hồ sơ cố định, bản ghi đo và cổng kiểm tra độc lập với hình ảnh chuyển động.
6. Chạy các ca thay đổi đúng một yếu tố, ghi Expected/Observed rõ ràng và kết luận vừa đủ theo bằng chứng thu được.

## 1. Bối cảnh và phạm vi

Tình huống là **bàn trưng bày khối màu ảo trong bảo tàng tương tác**. Chỉ nghiên cứu một StaticMeshComponent với một body đơn, không weld, skeletal mesh, constraints hoặc mạng. Đây là dữ liệu phần mềm, không phải thiết kế vật thể ngoài đời.

Quy trình dùng Blueprint với bảng ánh xạ API C++, không phải chương trình đã biên dịch. **Chưa chạy Unreal Editor/PIE/SIE hay packaged**: Expected là tiêu chí, Observed còn NOT RUN. Engine của người học chưa được biết; phải đối chiếu phiên bản tài liệu với bản đang cài.

Cần biết Actor Blueprint, biến Enum, Branch, Function, Custom Event và Output Log. Phân biệt điểm world với độ dời local.

Đầu ra: map riêng, Blueprint khối, Enum bốn hồ sơ, bảng cấu hình và bốn bản ghi thử có log mass/simulation, marker COM, Expected/Observed cùng nhận xét giới hạn bằng chứng.

## 2. Mô hình tư duy: asset, component và body

`StaticMesh` là asset chứa dữ liệu hình hiển thị và collision; `StaticMeshComponent` là một lần sử dụng asset trong Actor, có transform và cấu hình riêng. Hai Actor dùng chung `SM_MuseumCube` vẫn có thể override mass khác nhau. Màu material không tự tạo ra mật độ.

Body vật lý dùng hình đại diện phục vụ solver, không đồng nhất với mọi tam giác nhìn thấy. [Physics Bodies, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-bodies-in-unreal-engine?application_version=5.6) mô tả các proxy như box và convex. Vì vậy, hãy **xem collision trước, chỉnh mass sau**: một collision quá rộng không được sửa bằng cách đổi 2 kg thành 5 kg.

Khi nói “đã sửa cube”, chỉ rõ cấp dữ liệu: sửa collision của asset có thể ảnh hưởng mọi instance; sửa override của một component có phạm vi khác. Tên asset có chữ Cube không chứng minh bounds, pivot hoặc collision đúng.

Actor sử dụng root component để biểu diễn transform. Nếu mesh con mô phỏng còn root đứng yên, đọc ActorLocation có thể không theo vật đang thấy. Fixture chọn `BodyMesh` làm root; mọi setter/getter cùng target component này. Đây là cách giảm biến phụ, không phải quy tắc bắt buộc cho mọi kiến trúc Actor.

| Thông tin | Nơi kiểm tra | Bằng chứng |
|---|---|---|
| Hình hiển thị và simple collision | Static Mesh Editor của asset | Tên asset, ảnh collision, bounds |
| Asset được dùng | BodyMesh của Blueprint/instance | Tham chiếu mesh thật |
| Mobility, collision mode/response | Details của component/instance | Giá trị thực, không chỉ tên preset |
| Mass override và COM offset | Component hoặc graph | Hồ sơ và giá trị yêu cầu |
| Body đang mô phỏng | Runtime trên BodyMesh | Is Simulating Physics |
| Mass và COM được báo | Runtime trên cùng body hợp lệ | Getter cùng snapshot |
| Tiếp xúc/ổn định | Quan sát riêng | Không suy từ mass |

## 3. Các thiết lập cần hiểu trước khi bật simulation

### 3.1. Mobility, simulation và gravity

Mobility hỏi component có được di chuyển phù hợp trong cảnh; Simulate Physics chọn body do hệ mô phỏng cập nhật; Enable Gravity chọn trọng lực cho body mô phỏng. Timeline làm mesh di chuyển không chứng minh simulation đang bật.

Fixture đặt BodyMesh Movable, Enable Gravity=true, Simulate Physics=false ở defaults; graph cấu hình hồ sơ rồi bật simulation đúng một lần. Không có Tick/Timeline/Movement Component đặt transform. Muốn đổi hồ sơ thì dừng PIE/SIE và chạy phiên mới, không giả làm reset runtime bằng hai lệnh bật/tắt.

### 3.2. Collision mode và response

Cả khối và desk dùng `Collision Enabled (Query and Physics)`. Khối là PhysicsBody, desk là WorldStatic; hai phía Block loại tương ứng. Query Only không cung cấp chế độ cho rigid-body simulation; ô Simulate Physics không thay cấu hình collision. Xem [Collision Response Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6).

Không cần OnComponentHit/Overlap trong bài. Không có Hit event không chứng minh không block; có overlap cũng không chứng minh khối được đỡ. Tách event, trạng thái body và quan sát tiếp xúc.

### 3.3. Simple collision

Khối mô phỏng dùng simple box khớp hình. `Use Complex Collision As Simple` không cho chính đối tượng đó simulate, dù nó có thể làm bề mặt cho body đơn giản khác va vào. Đây là ranh giới cấu hình, không phải lỗi mass. [Simple versus Complex Collision](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?lang=en-US).

Kiểm tra Collision Complexity trên bản sao asset thuộc bài, không đổi global defaults hoặc sửa engine content dùng chung để thử. Hình collision sai không được chữa bằng COM.

### 3.4. Mass tự tính và override

**Auto** dùng dữ liệu body/asset cùng thiết lập liên quan để engine tính mass; chưa kiểm tra asset/physical material thì không đoán số. **Override** yêu cầu kg cụ thể rồi đọc lại để xác nhận.

`Set Mass Override in Kg` có cờ Override Mass: false trở về tự tính, không phải nhập mass 0. API còn có phạm vi group khi body ghép, nên fixture không weld. [SetMassOverrideInKg, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetMassOverrideInKg?application_version=5.5).

2 và 5 kg là dữ liệu thử, không là số đo đồ vật thật. Không nhập số âm/zero hoặc tăng mass quá lớn để ép vật đứng yên. Mass hợp lệ không sửa collision hay bảo đảm cân bằng.

Ghi riêng giá trị nhập với số `Get Mass` báo bằng kg khi chạy, cùng target BodyMesh. Không dùng số Details trước chạy thay runtime. [GetMass, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetMass?application_version=5.5).

### 3.5. Trọng tâm, offset và tọa độ world

| Tên | Ý nghĩa |
|---|---|
| `MeshOriginWorld` | Vị trí gốc component trong world |
| `RequestedCOMOffset` | Độ dời cấu hình so với COM tự tính |
| `MeasuredCOMWorld` | COM do engine báo tại thời điểm lấy mẫu hợp lệ |
| `COMMarker` | Dấu hiển thị theo số đo, không điều khiển body |

Offset zero nghĩa là không thêm độ dời, **không buộc COM world bằng zero**. Offset không tự di chuyển vertex, pivot hay collision. Không dùng `ActorLocation + RequestedCOMOffset` như công thức tổng quát vì còn COM tự tính, rotation, scale và cấp component.

`Set Center Of Mass` nhận offset từ vị trí được tính, không phải điểm world đích; với body ghép, phạm vi có thể là group. Fixture chỉ có một body. [SetCenterOfMass, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetCenterOfMass?application_version=5.5) còn có chữ mô tả di sản; không dùng chúng để suy ra solver đang chạy trong UE5.

### 3.6. Getter phải đi cùng điều kiện

Theo [GetCenterOfMass, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetCenterOfMass?application_version=5.5), đối tượng không mô phỏng có thể trả zero; body weld trả COM của nhóm. Vector zero đơn lẻ không chứng minh COM thật nằm ở world origin.

Trước khi xuất bản mẫu: xác nhận đúng BodyMesh → kiểm tra `Is Simulating Physics` → chỉ khi true mới đọc mass/COM vào snapshot → gắn RunLabel và SampleNumber. Nếu false, không vẽ marker bằng zero.

`Is Simulating Physics` không đồng nghĩa đang chuyển động: body ngủ vẫn có thể thuộc simulation. Xem [node Blueprint của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Physics/IsSimulatingPhysics).

## 4. Luồng dữ liệu và các cổng chấp nhận

```mermaid
flowchart TD
    A["Chọn hồ sơ trước phiên chạy"] --> B["Kiểm tra asset, collision và root"]
    B --> C{"Điều kiện đầu vào đạt?"}
    C -- "Không" --> X["Dừng: ghi SETUP_REJECTED"]
    C -- "Có" --> D["BeginPlay: cấu hình mass và COM offset"]
    D --> E["Bật simulation trên BodyMesh"]
    E --> F{"Is Simulating Physics?"}
    F -- "Không" --> Y["Dừng: ghi BODY_NOT_SIMULATING"]
    F -- "Có" --> G["Đợi một nhịp lấy mẫu rồi đọc snapshot"]
    G --> H["Get Mass và Get Center Of Mass"]
    H --> I["Ghi số đo và cập nhật marker world"]
    I --> J{"Mass có đạt oracle của hồ sơ?"}
    J -- "Không" --> Z["Ghi CONFIG_MISMATCH, giữ bằng chứng"]
    J -- "Có hoặc Auto" --> K["Ghi CONFIG_OBSERVED"]
    K --> L["Quan sát riêng tiếp xúc với mặt bàn"]
    L --> M["Dừng phiên, lưu bảng Expected và Observed"]
```

Sơ đồ là quy trình của bài, không mô tả solver nội bộ. Nhịp lấy mẫu tách log khởi tạo, không hứa đồng bộ tuyệt đối với Chaos.

Đặt tên kết quả vừa đủ:

- `SETUP_REJECTED`: đầu vào không đáp ứng fixture, chưa đủ điều kiện thử.
- `BODY_NOT_SIMULATING`: yêu cầu bật mô phỏng chưa được xác nhận.
- `CONFIG_MISMATCH`: đọc được nhưng khác oracle về cấu hình.
- `CONFIG_OBSERVED`: các getter đã cho số đo phù hợp cổng cấu hình.
- `CONTACT_OBSERVED`: người kiểm tra đã ghi riêng hình ảnh hoặc mô tả tiếp xúc.
- `NOT RUN`: chưa chạy; không thay nó bằng PASS từ suy luận.

Một lượt có `CONFIG_OBSERVED` vẫn có thể chưa được chấp nhận về bố trí scene. Ví dụ khối đang rơi ngoài mặt bàn nhưng mass đọc đúng. Ngược lại, khối trông nằm yên trên bàn nhưng getter không chứng minh override 5 kg thì chưa đạt mục tiêu khối lượng.

## 5. Sản phẩm mẫu: Museum Mass Desk

### 5.1. Phạm vi và cấu trúc tài sản

Tạo nội dung trong một thư mục thực hành riêng, chẳng hạn:

```text
Content/MuseumMassDesk/
    Maps/L_MuseumMassDesk
    Meshes/SM_MuseumCube
    Materials/M_BlockLabel
    Blueprints/E_MuseumMassPreset
    Blueprints/BP_MuseumMassBlock
    Reports/  (tên quy ước cho tài liệu bên ngoài Editor, không bắt buộc là asset)
```

Reports là tài liệu bên ngoài Editor, không bắt buộc là asset. Dùng cube đã xác nhận bounds `100 × 100 × 100` theo đơn vị mặc định UE, pivot ở tâm, simple box khớp hình. Nếu khác, chuẩn hóa bản sao thuộc bài hoặc tính lại toàn bộ scene trước chạy; không mặc định mọi cube giống nhau.

Màu chỉ làm nhãn. Mọi hồ sơ giữ cùng asset và physical material; một tham số màu không được lén đổi tính chất vật lý.

### 5.2. Bố trí scene cố định

| Đối tượng | Vị trí world | Rotation | Scale | Điều kiện |
|---|---|---|---|---|
| `Desk`, cube chuẩn 100 | `(0,0,-10)` | `(0,0,0)` | `(6,6,0.2)` | Mặt trên dự kiến tại Z = 0 |
| `BP_MuseumMassBlock` | `(0,0,65)` | `(0,0,0)` | `(1,1,1)` | Đáy hình dự kiến tại Z = 15 |
| Camera quan sát | Chọn góc nhìn rõ bàn và khối | Không chi phối test | Không liên quan | Không có collision tương tác với khối |
| Nhãn tĩnh | Bên ngoài vùng đặt khối | Tùy mỹ thuật | Tùy mỹ thuật | No Collision |

Hai giá trị Z được suy ra từ bounds và scale đã chỉ định: chiều dày desk là 20, tâm tại -10 nên mặt trên tại 0; nửa cạnh khối là 50, tâm tại 65 nên đáy tại 15. **Đây là phép tính bố trí**, không phải báo cáo engine đã trả về contact tại đúng những tọa độ đó. Contact offset, số bước mô phỏng và asset thật có thể làm số đo khác.

`Desk` không bật simulation, Mobility = Static, có simple box và block `PhysicsBody`. Trong map này không đặt thêm sàn trùng mặt desk vì sẽ che mất một số lỗi collision. Không đặt khối khác chồng lên nhau. Một khối, một bàn, một body mô phỏng là đủ để học cách thiết lập.

Để tránh Pawn đụng vào fixture khi xem thử, dùng góc quan sát không tương tác, hoặc đặt camera/player bên ngoài khu vực và kiểm tra rằng không có component nào của người chơi tiếp xúc với khối. Nếu template mang sẵn logic tác động vào vật thể thì không dùng logic đó cho bài này.

### 5.3. Bốn hồ sơ dữ liệu

Tạo Enum `E_MuseumMassPreset`:

| Giá trị | bOverrideMass | RequestedMassKg | RequestedCOMOffset | Câu hỏi cần trả lời |
|---|---:|---:|---|---|
| `AutoBaseline` | false | 2.0, không phải oracle | `(0,0,0)` | Asset hiện cho mass tự tính nào? |
| `Mass2` | true | 2.0 | `(0,0,0)` | Getter có phản ánh 2 kg? |
| `Mass5` | true | 5.0 | `(0,0,0)` | Đổi riêng override có được đọc lại? |
| `Mass2LowCOM` | true | 2.0 | `(0,0,-10)` | Offset được yêu cầu khác gì điểm world đo được? |

Trong `AutoBaseline`, giá trị số nối vào pin Mass có thể vẫn là 2.0, nhưng `Override Mass=false` mới là ý nghĩa của hồ sơ. Đặt tên bảng như vậy để học viên không nhầm pin số luôn là khối lượng có hiệu lực.

So sánh `Mass2` với `Mass5` chỉ đổi mass override. So sánh `Mass2` với `Mass2LowCOM` chỉ đổi COM offset. `AutoBaseline` dùng để khám phá cấu hình thật, không dùng để “chứng minh auto luôn bằng một số mặc định”.

### 5.4. Tiêu chí nghiệm thu

Sản phẩm đạt yêu cầu bài học khi:

1. Một lần chạy chỉ có một instance khối thực hành, đúng asset, không weld và không parent bên ngoài.
2. Mọi node thao tác/đọc vật lý đều target `BodyMesh`, root của Actor.
3. Bốn hồ sơ được chọn trước phiên chạy và có log ghi rõ hồ sơ thực tế.
4. Hồ sơ override đọc được mass trong sai số bài đặt ra là `0.01 kg` so với yêu cầu; đây là ngưỡng kiểm tra cấu hình của fixture, không là cam kết chung cho mọi loại body.
5. Mẫu COM chỉ được công bố khi cổng simulation đạt; vector world có nhãn đơn vị và không bị diễn giải là offset cấu hình.
6. Marker được đặt theo snapshot world, không tính bằng phép cộng thiếu hệ tọa độ.
7. Có ít nhất một cặp log `Mass2/Mass5` và một cặp `Mass2/Mass2LowCOM`; mỗi log ghi điều kiện scene.
8. Quan sát desk và khối được ghi riêng, không thay thế cho các cổng getter.
9. Thay đổi hồ sơ bằng cách dừng và bắt đầu phiên mới; không giả làm một bộ reset runtime hoàn chỉnh.
10. Chưa chạy thì kết quả vẫn là `NOT RUN`; không công bố kết quả build, PIE hay package chưa thực hiện.

### 5.5. Hợp đồng đầu-cuối của sản phẩm

**Đầu vào hữu hạn** là asset cube đã audit, desk theo bảng 5.2, một instance BodyMesh và đúng một hồ sơ Enum được chọn trước phiên. **Đầu ra bàn giao** không chỉ là khối nhìn thấy: đó là map cùng Blueprint/Enum, bảng cấu hình thực, hai snapshot cho mỗi lượt trong bốn lượt chính và hồ sơ Expected/Observed của mục 10. Sản phẩm chỉ mô tả phép thử phần mềm trên bàn trưng bày ảo.

Người dựng đi theo chuỗi: audit asset và scene → tạo component/biến → dựng DecodePreset và BeginPlay → dựng CaptureSnapshot → chạy từng hồ sơ ở phiên riêng → đối chiếu cổng cấu hình → ghi quan sát tiếp xúc độc lập → lưu hồ sơ. Các mục 6–8 là recipe đầy đủ cho graph, mục 9 là driver bằng thao tác phiên chạy, mục 10 là oracle và mẫu bằng chứng. Nếu chưa thực hiện bước nào thì ghi đúng phần đó chưa chạy, không biến recipe thành log.

| Quyết định trong sản phẩm | Vì sao chọn | Bằng chứng cần giữ khi bàn giao |
|---|---|---|
| Một body, BodyMesh làm root và cùng target cho mọi node | Giảm nhập nhằng transform, bone và phạm vi group của mass/COM | Component tree và đường dây target của setters/getters |
| Requested và Measured có biến khác nhau | Chặn phép so biến yêu cầu với chính nó rồi tự báo đạt | Graph từ getter tới biến snapshot và hàng log có cả hai nhãn |
| Auto không dùng pin 2.0 làm oracle | Tôn trọng mass tính từ asset thật thay vì bịa baseline | Hồ sơ bOverrideMass=false cùng mass đọc thực, revision asset/material |
| Dừng phiên trước khi đổi hồ sơ | Không đưa reset thiếu attachment/vận tốc/timer vào bài thiết lập cơ bản | RunLabel riêng, scene đầu vào được kiểm tra lại và không có log ghép lượt |

Nhánh ngoại lệ phải kết thúc rõ ràng. Thiếu mesh hoặc preflight sai dẫn đến SETUP_REJECTED trước nghiệm thu; simulation chưa được báo true dẫn đến BODY_NOT_SIMULATING và không xuất COM giả; override đọc lệch ngưỡng dẫn đến CONFIG_MISMATCH cùng số đo thật. Có CONFIG_OBSERVED nhưng thiếu quan sát bàn/khối thì chỉ cổng cấu hình được xác nhận. Không biến một cổng đạt thành trạng thái đạt toàn sản phẩm.

### 5.6. Tiêu chí bàn giao có thể rà lại

1. Người khác xác định được asset, phiên bản engine, component và profile từ hồ sơ mà không phải đoán theo màu khối.
2. Mỗi lượt có hai hàng snapshot mang cùng RunLabel và SampleNumber phân biệt; trường chưa thu được giữ NOT CAPTURED, lượt chưa chạy giữ NOT RUN.
3. Cặp Mass2/Mass5 chỉ thay override; cặp Mass2/Mass2LowCOM chỉ thay offset. Nếu collision, material hoặc project physics settings đổi, phải tạo baseline và hồ sơ mới.
4. Người rà tách được ba kết luận: graph đã được dựng, cổng cấu hình đã được quan sát và tiếp xúc đã được quan sát. Chỉ đánh dấu phần có bằng chứng, không lấy sự tồn tại của node thay kết quả chạy.
5. Bằng chứng thiếu, sai profile hoặc khác môi trường được trả về bổ sung đúng lượt. Không điền số yêu cầu vào ô số đo và không xóa một hàng mismatch để bảng trông hoàn chỉnh.

## 6. Dựng Blueprint và dữ liệu đo

### 6.1. Component tree

Tạo Actor Blueprint `BP_MuseumMassBlock`. Thêm Static Mesh Component, đổi tên `BodyMesh` và đưa nó thành root. Gán `SM_MuseumCube`. Nếu còn `DefaultSceneRoot` trung gian, sửa cây component trước khi viết graph.

Component tree tối thiểu:

```text
BP_MuseumMassBlock
└── BodyMesh (StaticMeshComponent, Root)
```

Không thêm mesh con có collision, không attach một block khác và không sử dụng Auto Weld. Dấu COM trong bản tối thiểu được vẽ bằng debug sphere, không phải một mesh có body riêng. Nhờ đó nó không thay đổi collision hoặc mass đang đo.

Ở `BodyMesh`, đặt:

| Nhóm | Giá trị fixture |
|---|---|
| Static Mesh | `SM_MuseumCube` đã kiểm tra |
| Mobility | Movable |
| Simulate Physics | false ở defaults, graph sẽ bật |
| Enable Gravity | true |
| Collision Enabled | Query and Physics |
| Object Type | PhysicsBody |
| WorldStatic response | Block |
| Các vật thể không dùng trong fixture | Không được phép có tương tác ngoài dự kiến |
| Mass Scale | 1.0 |
| Center Of Mass Offset ở defaults | `(0,0,0)` |
| Physical Material Override | Cùng giá trị cho mọi hồ sơ, ghi rõ None hay asset cụ thể |
| Linear/Angular Damping | Giữ một bộ giá trị cố định, ghi trong báo cáo |
| Constraints/axis locks | Không khóa trục |
| Start Awake | true |

Không cần tăng solver iterations, đổi substepping hay bật tính năng vật lý bổ sung cho bài này. Nếu project đã có tùy chỉnh, ghi lại chúng thay vì coi đó là mặc định. Các trường advanced có thể nằm dưới mũi tên mở rộng hoặc có nhãn hơi khác giữa bản engine.

### 6.2. Biến

Tạo các biến sau. Biến chỉ dùng nội bộ không bật Instance Editable.

| Biến | Kiểu | Giá trị/ý nghĩa |
|---|---|---|
| `Preset` | E_MuseumMassPreset | Instance Editable, mặc định Mass2 |
| `RunLabel` | String | Instance Editable, ví dụ RUN-M2-A |
| `bUseOverride` | Boolean | Kết quả DecodePreset |
| `RequestedMassKg` | Float/Real | Kết quả DecodePreset |
| `RequestedCOMOffset` | Vector | Kết quả DecodePreset |
| `MeasuredMassKg` | Float/Real | Getter, không gán từ RequestedMassKg |
| `MeasuredCOMWorld` | Vector | Getter của snapshot hợp lệ |
| `MeasuredOriginWorld` | Vector | World location của BodyMesh cùng snapshot |
| `bHasValidSample` | Boolean | false cho tới khi cổng lấy mẫu đạt |
| `SampleNumber` | Integer | Khởi tạo 0, tăng khi ghi mẫu hợp lệ |
| `MassToleranceKg` | Float/Real | 0.01 |
| `LatestResult` | String | BOOT, SETUP_REJECTED hoặc kết quả cổng |

Không đặt tên hai biến khác ý nghĩa cùng là `Mass`. Đặc biệt, không để widget đọc RequestedMassKg rồi gắn nhãn “Measured”. Một bài kiểm tra tử tế phải có hai đường dữ liệu riêng trước khi so sánh.

Bản tối thiểu dùng log một lần cho mỗi mẫu và debug sphere tồn tại ngắn. Không cần dựng UMG. Nếu thêm UI, UI chỉ tiêu thụ biến snapshot và trạng thái hợp lệ; không tự gọi lại getter ở nhiều thời điểm để ghép thành một hàng có vẻ đồng thời.

### 6.3. Function DecodePreset

Tạo Function `DecodePreset` không có input, không có latent node. Dùng `Switch on E_MuseumMassPreset` từ biến `Preset`. Mỗi nhánh gán đủ cả ba biến:

```text
AutoBaseline:
    bUseOverride = false
    RequestedMassKg = 2.0
    RequestedCOMOffset = (0,0,0)

Mass2:
    bUseOverride = true
    RequestedMassKg = 2.0
    RequestedCOMOffset = (0,0,0)

Mass5:
    bUseOverride = true
    RequestedMassKg = 5.0
    RequestedCOMOffset = (0,0,0)

Mass2LowCOM:
    bUseOverride = true
    RequestedMassKg = 2.0
    RequestedCOMOffset = (0,0,-10)
```

Mỗi nhánh gán đủ ba biến rồi kết thúc function, không phụ thuộc giá trị cũ. Sau khi sửa Enum, người học Compile và kiểm tra mọi nhánh; bài chưa xác nhận compile ở project thật.

## 7. BeginPlay: cấu hình có thứ tự và dừng khi sai đầu vào

### 7.1. Kiểm tra biên tập trước phiên

Một số điều kiện dễ kiểm tra nhất ở Editor, không cần giả tạo một node “Validate Everything”:

1. Mở asset, hiện Simple Collision, xác nhận đúng một box phù hợp và Collision Complexity hỗ trợ fixture.
2. Mở Blueprint, xác nhận root là BodyMesh; không có component/body phụ.
3. Chọn instance trong level, xác nhận transform khối `(0,0,65)`, rotation zero, scale một.
4. Xác nhận desk ở đúng transform và block PhysicsBody.
5. Xác nhận không có Pawn hay logic khác dịch chuyển/tác động vào khối.
6. Kiểm tra gravity, damping, mass scale và physical material nhất quán.
7. Ghi engine version đầy đủ, map, asset và hồ sơ vào bảng đầu vào.

Nếu một điều kiện không đạt, ghi `SETUP_REJECTED` và sửa đầu vào, không thử bù bằng COM hoặc mass. Đây là kiểm tra người thực hiện, không phải code đã tự động phát hiện mọi lỗi.

### 7.2. Chuỗi Event BeginPlay chính xác

Trên Event Graph, dùng chuỗi sau:

```text
Event BeginPlay
  -> Set bHasValidSample = false
  -> Set SampleNumber = 0
  -> Set LatestResult = "BOOT"
  -> Is Valid (BodyMesh reference)
       Is Not Valid:
         LatestResult = "SETUP_REJECTED: NO_BODY_COMPONENT"
         Print String, Print to Log = true
         kết thúc nhánh
       Is Valid:
         Get Static Mesh (BodyMesh) -> Is Valid
           Is Not Valid:
             LatestResult = "SETUP_REJECTED: NO_MESH_ASSET"
             Print String, Print to Log = true
             kết thúc nhánh
           Is Valid:
             DecodePreset
             -> Branch: nếu bUseOverride thì RequestedMassKg > 0
                         nếu không override thì cho qua
             -> False: ghi SETUP_REJECTED: BAD_MASS, kết thúc
             -> True: ApplyPresetAndStart
```

Do dữ liệu chỉ đến từ Enum cố định, các nhánh trên không phải bộ kiểm tra dữ liệu bên ngoài hoàn chỉnh. Nếu sau này mass nhập từ file hay giao diện tự do, phải bổ sung kiểm tra hữu hạn, miền giá trị và lỗi parse **trước** khi gọi API; không gắn nhãn “an toàn dữ liệu bất kỳ” cho graph hiện tại.

Có thể tạo Function `ApplyPresetAndStart` riêng để graph dễ đọc. Function không chứa `Delay`. Phần đợi và lấy mẫu nằm ở Event Graph trong Custom Event, như mục tiếp theo.

### 7.3. Function ApplyPresetAndStart

Thứ tự thực thi:

```text
ApplyPresetAndStart
  -> Set Simulate Physics
       Target = BodyMesh
       Simulate = false
  -> Set Mass Override in Kg
       Target = BodyMesh
       Bone Name = None
       Mass in Kg = RequestedMassKg
       Override Mass = bUseOverride
  -> Set Center Of Mass
       Target = BodyMesh
       Center Of Mass Offset = RequestedCOMOffset
       Bone Name = None
  -> Print String: RunLabel + Preset + requested configuration
       Print to Log = true
  -> Set Simulate Physics
       Target = BodyMesh
       Simulate = true
  -> Return
```

`None` ở Bone Name có nghĩa dùng root body cho trường hợp này; không gõ tên Actor vào pin bone. Nếu node Blueprint che pin có giá trị mặc định, mở pin nâng cao và kiểm tra trước khi kết luận graph đang dùng đúng target.

Lệnh tắt simulation ở đầu là biện pháp làm ý định rõ trong lần khởi tạo, **không** phải thuật toán reset mọi trạng thái. BeginPlay vẫn được thiết kế chạy từ scene đã chuẩn bị, với Simulate Physics mặc định false. Không gọi lại function này để đổi cấu hình giữa phiên rồi xem nó như tạo một lượt thử mới tương đương.

Nếu thuộc tính không cập nhật, kiểm tra lifecycle và API/header đúng bản; không dùng Tick ghi setter để che lỗi.

### 7.4. Lấy mẫu sau khởi tạo

Sau khi `ApplyPresetAndStart` trả về trong nhánh BeginPlay thành công, gọi Custom Event `SampleAfterStart`.

```text
Custom Event SampleAfterStart
  -> Delay 0.1 seconds
  -> CaptureSnapshot
  -> Delay 0.9 seconds
  -> CaptureSnapshot
```

Delay là latent node, đặt trong Event Graph, không trong Function thông thường. Hai mẫu tách thời điểm quan sát; 0.1/1.0 giây không là chuẩn đồng bộ solver, nhất là khi pause hoặc frame advance.

Không đổi hồ sơ trong khoảng chờ. Không nối Event Tick vào ApplyPresetAndStart hoặc CaptureSnapshot. Mỗi phiên chỉ có hai lần lấy mẫu theo graph trên. Nếu cần thêm, thêm một sự kiện lấy mẫu có kiểm soát và ghi SampleNumber mới; tránh log dày làm khó đọc chính bằng chứng của mình.

### 7.5. Không dùng Construction Script làm bằng chứng runtime

Construction Script có thể chạy lại khi biên tập, trước physics state của phiên chơi. Không dùng getter có cảnh báo UnsafeDuringActorConstruction để nghiệm thu ở đó. Fixture để Construction Script trống; mọi số đo đi qua CaptureSnapshot sau BeginPlay, không lấy screenshot Details thay log runtime.

## 8. CaptureSnapshot: đọc một lần, gắn nhãn đúng và vẽ marker

### 8.1. Function và điều kiện xuất bản mẫu

Tạo Function `CaptureSnapshot` không có latent node. Đầu function gán `bHasValidSample=false`, sau đó kiểm tra `Is Simulating Physics` trên `BodyMesh`, Bone Name = None.

Nhánh false:

```text
LatestResult = "BODY_NOT_SIMULATING"
Print String:
  RunLabel, Preset, LatestResult, SampleNumber
Print to Log = true
Return, không cập nhật marker bằng một COM giả
```

Nhánh true:

```text
Get Mass (BodyMesh)
  -> Set MeasuredMassKg

Get Center Of Mass (BodyMesh, Bone Name None)
  -> Set MeasuredCOMWorld

Get World Location (BodyMesh)
  -> Set MeasuredOriginWorld

SampleNumber = SampleNumber + 1
bHasValidSample = true
```

Các node getter là pure nên nếu nối một node trực tiếp vào nhiều chỗ, nó có thể được đánh giá lại theo các đường cần giá trị. Set vào biến theo thứ tự rồi dùng biến cho log/marker làm ý định snapshot rõ ràng. Đây là snapshot ở cấp graph game thread của bài, không phải lời hứa một giao dịch đọc solver nguyên tử.

Đừng dùng `MeasuredCOMWorld == (0,0,0)` làm điều kiện duy nhất để bác bỏ mẫu. Gốc world có thể là vị trí hợp lệ trong một scene khác. Fixture đặt khối gần Z=65 để giảm nhập nhằng trực quan, nhưng điều đó không thay thế cổng simulation.

### 8.2. Cổng mass của hồ sơ

Nếu bUseOverride=true, tính `Abs(MeasuredMassKg - RequestedMassKg)` và so với `MassToleranceKg=0.01`. Đạt thì CONFIG_OBSERVED, không đạt thì CONFIG_MISMATCH và giữ số đo để điều tra. Nếu Auto, không so pin 2.0; ghi AUTO_RECORDED và kiểm tra mass dương phù hợp body thực.

Ngưỡng 0.01 kg thuộc fixture single body này, không là cam kết mọi body. Không nới ngưỡng chỉ để PASS; kiểm tra target, welding, đường ghi khác và phiên bản. Baseline Auto gắn với asset/material hiện tại, phải đo lại khi các đầu vào ấy đổi. Getter đạt không tự xác nhận khối đã ổn định.

### 8.3. Chuỗi log không gây hiểu nhầm

Dùng `Format Text` hoặc ghép String có nhãn. Mẫu dưới đây là **schema**, không phải log đã chạy:

```text
MuseumMassDesk
Run=<RunLabel>
Preset=<PresetName>
Sample=<SampleNumber>
Simulating=<true/false>
OverrideRequested=<true/false>
RequestedMassKg=<number or not-an-oracle>
MeasuredMassKg=<actual getter result>
RequestedCOMOffset_Component=<x,y,z>
MeasuredCOMWorld=<x,y,z>
MeasuredOriginWorld=<x,y,z>
Result=<CONFIG_OBSERVED / CONFIG_MISMATCH / AUTO_RECORDED>
Evidence=<identifier entered by tester>
```

Giá trị RequestedCOMOffset giữ nhãn “Component” để nhắc rằng nó không phải world point. Fixture dùng scale một; nếu mở rộng sang scale khác, phải xác nhận quy ước offset của bản engine và dùng cách chuyển hệ tọa độ đúng. Không suy rộng từ trường hợp zero rotation thành công thức tổng quát.

`Print String` bật Print to Log để có thể tìm lại khi chữ trên màn hình biến mất. Kiểm tra log đúng phiên hiện tại, không lấy một hàng xanh từ lượt `Mass2` để minh họa cho lượt `Mass5`. Với `AutoBaseline`, nên xuất thêm chữ `AUTO` ở phần RequestedMassKg thay vì in 2.0 không giải thích.

### 8.4. Marker world tối thiểu

Sau mẫu hợp lệ, gọi `Draw Debug Sphere`:

```text
Center = MeasuredCOMWorld
Radius = 3.0
Segments = 12
Line Color = màu tương phản
Duration = 0.8
Thickness = 1.0
```

Marker không có body và không tác động mass. Đây là công cụ debug Editor/Development, không cam kết có trong mọi packaged configuration. Marker tồn tại ngắn là **dấu thời điểm lấy mẫu**, có thể không còn nằm trong khối khi khối đã di chuyển. Ghép ảnh/log theo SampleNumber; đừng chỉnh COM để sửa một dấu vết cũ.

Có thể vẽ origin cùng snapshot bằng màu khác: trắng = origin component, vàng = COM. Hai điểm trùng ở một ca không biến hai khái niệm thành một. Muốn marker bám liên tục trong sản phẩm cần cơ chế hiển thị riêng; không dùng Tick gọi setter vật lý.

### 8.5. Phân tích chênh lệch COM

Muốn so sánh trong hệ component, dùng `Inverse Transform Location` với transform BodyMesh của cùng snapshot để đổi `MeasuredCOMWorld`. Không trừ hai COM world lấy lúc body ở hai vị trí/rotation khác nhau rồi quy hết chênh lệch cho offset.

Để làm rõ yêu cầu “cùng snapshot”, khi thực sự triển khai phép chuyển hệ này, thêm biến Transform `MeasuredBodyTransform` và đọc Get World Transform của BodyMesh trong CaptureSnapshot, cạnh các getter đang lưu. Dùng đúng biến đó làm input của Inverse Transform Location, ghi kết quả thành `MeasuredCOMLocal` rồi mới tạo báo cáo. Đây là bước bổ sung đường đo ở cấp graph; không được lấy transform hiện tại khi mở báo cáo sau đó để chuyển một COM lịch sử.

Khi đối chiếu Mass2 với Mass2LowCOM, giữ nguyên asset, scale một và các thuộc tính ngoài offset, nhưng vẫn lưu transform riêng của từng mẫu vì body có thể đã chuyển động. Chỉ so các COM sau khi đưa về cùng quy ước component; không trừ hai world point ở hai lượt khác tư thế. Nếu thiếu transform đồng thời của một lượt, giữ kết luận chuyển hệ là chưa đủ dữ kiện; mass gate của lượt ấy có thể vẫn đọc được độc lập. Sự khác biệt local cần được giải thích theo cấu hình/body và API đúng phiên bản, không biến nó thành bằng chứng về độ ổn định hay quỹ đạo.

Tiêu chí COM không yêu cầu một góc nghiêng hay tọa độ dừng cố định. Bài kiểm tra đường dữ liệu và marker đúng hệ; chuyển động tiếp xúc còn phụ thuộc collision, inertia, damping và solver.

## 9. Kế hoạch chạy bốn lượt

### 9.1. Quy trình chung

Trước mỗi lượt: dừng PIE/SIE cũ; xác nhận transform biên tập chuẩn; chọn hồ sơ và RunLabel mới; kiểm tra không có tương tác ngoài fixture; bắt đầu cùng chế độ chạy; đợi hai snapshot; ghi quan sát rồi dừng phiên. Không sửa Expected để khớp Observed.

“Lặp lại” nghĩa là giữ cùng đầu vào và quy trình. Bài **không** hứa trajectory bitwise giống nhau giữa các máy hoặc chế độ chạy. Nếu cần determinism ở mức hệ thống, phải có bài kiểm chứng riêng theo nền tảng và engine cụ thể.

### 9.2. Bốn lượt chính

| Lượt | Preset/RunLabel | Oracle cấu hình | Nhận xét cần có |
|---|---|---|---|
| A | AutoBaseline / RUN-AUTO-A | Simulation true; ghi mass dương từ getter, không so với pin 2.0 | Baseline thuộc chính asset, material và cấu hình hiện tại |
| B | Mass2 / RUN-M2-A | Simulation true; Abs(MeasuredMassKg - 2.0) <= 0.01 | Ghi origin và COM world từng mẫu; quan sát tiếp xúc riêng |
| C | Mass5 / RUN-M5-A | Simulation true; Abs(MeasuredMassKg - 5.0) <= 0.01 | Chỉ đổi mass so với B, giữ scene, damping, collision |
| D | Mass2LowCOM / RUN-M2LOW-A | Mass vẫn 2 kg cùng ngưỡng; offset yêu cầu (0,0,-10) | Chỉ đổi COM so với B, không bắt buộc góc nghiêng cụ thể |

Ở lượt A, không điền trước một con số lấy từ video khác. Ở lượt B, khối chưa ngủ sau một giây không tự làm cổng mass thất bại. Ở lượt C, không dùng kỳ vọng “nặng hơn rơi nhanh hơn” để xác nhận kg; tăng mass không là công tắc tăng gia tốc trọng trường.

Ở lượt D, khối trên mặt phẳng rộng có thể không cho khác biệt trực quan rõ. Không vì thế kết luận offset vô tác dụng. So sánh đường cấu hình và getter trong điều kiện đã ghi; khi cần, đổi COM world về hệ component như mục 8.5. Không trộn cặp B/C với B/D hoặc thay màu kèm physical material khác.

## 10. Bảng bằng chứng, oracle và các ca âm

### 10.1. Ma trận Expected/Observed ban đầu

| Gate | Hồ sơ/điều kiện | Expected | Observed | Kết luận hiện tại |
|---|---|---|---|---|
| G1 | Asset fixture | Cube đúng bounds, simple box, hỗ trợ simulation | NOT RUN | Chưa xác minh |
| G2 | Root/ownership | BodyMesh là root, một body, không weld | NOT RUN | Chưa xác minh |
| G3 | Khởi động mọi hồ sơ | Is Simulating Physics = true | NOT RUN | Chưa xác minh |
| G4 | AutoBaseline | Mass dương được ghi, không so pin 2.0 | NOT RUN | Chưa xác minh |
| G5 | Mass2 | Sai số mass không quá 0.01 kg | NOT RUN | Chưa xác minh |
| G6 | Mass5 | Sai số mass không quá 0.01 kg | NOT RUN | Chưa xác minh |
| G7 | Mass2LowCOM | Mass vẫn 2 kg theo cùng ngưỡng | NOT RUN | Chưa xác minh |
| G8 | Mọi mẫu COM | Getter chỉ được công bố khi G3 đạt | NOT RUN | Chưa xác minh |
| G9 | Marker | Tâm debug sphere bằng MeasuredCOMWorld của mẫu | NOT RUN | Chưa xác minh |
| G10 | Bố trí scene | Không bắt đầu xuyên bàn, không tương tác ngoài fixture | NOT RUN | Chưa xác minh |
| G11 | Quan sát tiếp xúc | Mô tả riêng, không suy từ mass | NOT RUN | Chưa xác minh |
| G12 | Khả năng lặp lại | Dừng phiên trước khi đổi hồ sơ | NOT RUN | Chưa xác minh |

Một hàng Gate không trở thành PASS chỉ vì có code tương ứng trong Blueprint. Phải có bằng chứng thực tế từ lượt chạy đã nhận diện. Ví dụ, graph có node `Set Simulate Physics` chứng minh ý định của tác giả; getter true chứng minh trạng thái được báo ở thời điểm mẫu.

### 10.2. Biểu mẫu số đo mỗi bài thử

Dùng một bản ghi cho một hồ sơ:

```text
Test ID:
Date/time:
Engine version:
Run mode: PIE / SIE / standalone / packaged
Map:
Blueprint:
Static mesh asset:
Asset bounds and simple collision verified by:
Physical material:
Mass scale:
Damping:
Project physics settings differing from defaults:
Preset:
Initial BodyMesh world transform:

Sample 1:
  Simulation reported:
  Requested mass mode:
  Requested mass, if override:
  Measured mass kg:
  Requested COM offset:
  Measured COM world:
  Measured component origin world:
  Mass gate:
  Screenshot/log identifier:

Sample 2:
  Simulation reported:
  Measured mass kg:
  Measured COM world:
  Measured component origin world:
  Mass gate:
  Screenshot/log identifier:

Visual contact observation:
Unexpected interaction:
Final result:
What this evidence does not establish:
```

Nếu một getter chưa được gọi hoặc dữ liệu bị mất, ghi `NOT CAPTURED` thay vì điền giá trị từ hồ sơ vào ô số đo. Nếu chưa thực hiện cả lượt, ghi `NOT RUN` ở cấp lượt. Hai trạng thái này giúp người khác phân biệt công việc chưa chạy với công việc chạy nhưng thiếu bằng chứng.

### 10.3. Bốn ca âm độc lập

Chỉ làm trên bản sao thực hành hoặc lượt riêng có mã, khôi phục/Compile trước các lượt chính.

| Ca | Thay đổi để kiểm tra | Expected và cách xử lý |
|---|---|---|
| N1 | Ngắt lệnh bật simulation, defaults vẫn false | Cổng simulation không đạt; không công bố COM hay marker từ zero |
| N2 | Log Measured tạm nối RequestedMassKg | Review graph bác bỏ vì không có đường getter độc lập; nối lại MeasuredMassKg |
| N3 | Đặt khối Query Only trước lượt | Preflight bác bỏ SETUP_REJECTED; không cần đoán runtime warning cụ thể |
| N4 | Viết phép so MeasuredCOMWorld == RequestedCOMOffset | Phân tích bác bỏ vì khác hệ/ý nghĩa dữ liệu; diễn giải riêng hoặc đổi hệ đúng |

N2/N4 là phép kiểm tra graph và tư duy dữ liệu, không phải báo cáo kết quả Chaos. N3 xác nhận quy trình kiểm tra đầu vào, không hứa engine phiên bản nào cũng phát cùng warning.

## 11. Lý do thiết kế và ngoại lệ

**Một body, một owner transform.** Root BodyMesh giúp mọi setter/getter cùng đích, tránh nhập nhằng attachment. Với nhiều body, skeletal mesh hoặc welding, phải đặc tả body/bone và phạm vi mass/COM riêng, không áp kết quả fixture cho từng chi tiết của group.

**Override để kiểm tra, Auto để quan sát.** Mass2/Mass5 có oracle rõ; AutoBaseline buộc người học tôn trọng asset thật. Trong sản phẩm dùng mass tự tính, cần quản lý collision, physical material và baseline theo revision, không chỉ tắt override rồi coi dữ liệu đã đúng.

**Tách cấu hình khỏi chuyển động.** Một khối nằm yên có thể do body ngủ, simulation tắt, khóa trục hoặc scene pause. Getter kiểm tra cấu hình; gate quan sát kiểm tra scene. Không nâng CONFIG_OBSERVED thành “sản phẩm hoàn thiện” khi chưa có UX hay thử nghiệm tương tác.

**Không reset runtime trong bài đầu.** Dừng phiên tạo ranh giới lượt rõ ràng. Với single body đang attach, bật simulation có thể tách component; tắt simulation không tự gắn lại. Xem [SetSimulatePhysics, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetSimulatePhysics?application_version=5.5). Reset thật phải quản lý transform, vận tốc, attachment, timer và marker, nên không giả làm đủ bằng hai lệnh bool.

Tất cả dữ liệu chỉ mô tả phần mềm trong bảo tàng ảo. Bài không cung cấp thông số chế tạo, chịu tải hay an toàn thiết bị ngoài đời.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Hệ quả nếu bỏ qua | Cách sửa trong fixture |
|---|---|---|---|
| Ô Simulate Physics không khả dụng | Asset/collision hoặc loại component không phù hợp | Chỉnh mass mãi mà không có body đúng | Kiểm tra đúng StaticMeshComponent và simple collision, rồi xem cấu hình asset |
| Có query/overlap nhưng khối không được đỡ | Query Only, response một phía sai, desk không có collision đúng | Nhầm event là tiếp xúc rigid body | Đọc mode và response cả khối lẫn desk, trở về ma trận fixture |
| Mass log luôn bằng số nhập dù đổi graph | Ô measured nối vào requested | Báo cáo tự xác nhận chính yêu cầu | Theo dây từ Get Mass đến biến snapshot, không copy biến cấu hình |
| Mass override không đúng cổng | Sai target, override false, graph khác ghi lại, phạm vi group | Kết luận sai rằng setter không hoạt động | Ghi tên component, profile, kiểm tra một body và một đường ghi |
| COM getter trả zero trước chạy | Đọc khi body chưa mô phỏng hoặc ở Construction Script | Đặt marker sai ở world origin | Lấy mẫu sau BeginPlay qua cổng simulation, không công bố mẫu invalid |
| Marker không nằm trong mesh sau một lúc | Marker là snapshot cũ hoặc dùng sai không gian | Chỉnh offset để sửa một lỗi hiển thị | Ghép SampleNumber, Duration ngắn, dùng COM world trực tiếp |
| Actor location không khớp vật đang thấy | Mesh là child mô phỏng, root không cùng owner transform | Phân tích sai chuyển động/COM | Dùng BodyMesh làm root như đặc tả hoặc đọc đúng component trong thiết kế khác |
| Đổi COM làm hình không dịch chuyển | Nhầm mass property với vertex/pivot | Tưởng node hỏng vì mesh không đổi hình | Giữ hình và collision, đọc COM riêng; không yêu cầu mesh phải tịnh tiến |
| Mass2 và Mass5 “trông giống nhau” | Oracle chọn sai, chỉ nhìn chuyển động | Bỏ qua yêu cầu đọc mass | Dùng getter và sai số cấu hình, ghi hình ảnh như quan sát phụ |
| Khối rung hoặc nảy ngay khi bắt đầu | Đầu vào xuyên collision, sàn chồng nhau, scale/bounds sai | Dùng damping/mass che lỗi scene | Kiểm tra transform và simple collision trước, loại tương tác ngoài fixture |
| Chạy lại có kết quả lẫn lượt cũ | Đổi profile trong phiên, log/marker chưa phân biệt | So sánh sai dữ liệu | Dừng phiên, RunLabel mới, ghi từng SampleNumber |
| Khối không rơi nhưng simulation true | Gravity tắt, sleeping, axis lock hoặc scene pause | Suy ra mass quá lớn không có cơ sở | Kiểm tra các trạng thái độc lập, không thay mass trước khi biết nguyên nhân |
| Đổi màu làm mass Auto khác | Màu kéo theo physical material hoặc asset khác | Phá nguyên tắc đổi một yếu tố | Giữ cùng asset/physical material, chỉ đổi nhãn hoặc tham số màu |
| Gọi setters liên tục trong Tick | Dùng ghi đè mỗi frame để che lifecycle | Khó tái hiện và khó biết giá trị đến từ đâu | Chỉ apply một lần ở đầu phiên, getter có lịch rõ |
| Blueprint báo compile lỗi ở Delay trong Function | Đặt latent flow sai nơi | Không có lượt chạy hợp lệ để đọc | Chuyển Delay sang Custom Event ở Event Graph, function chỉ xử lý tức thời |
| Lấy log PIE để khẳng định bản đóng gói đạt | Trộn môi trường chứng cứ | Bỏ sót điều kiện phân phối thực tế | Ghi chế độ chạy trên từng bản ghi, thử packaged bằng một gate riêng |

Lưu đầu vào/bằng chứng rồi sửa một yếu tố. Hỏi lần lượt: đúng component chưa, body báo simulation chưa, getter độc lập khớp oracle chưa? Sau đó mới phân tích hình ảnh; bảng không khẳng định mỗi triệu chứng chỉ có một nguyên nhân.

## Ranh giới kỹ thuật và mở rộng

Damping, sleep, inertia khác mass/COM. Tăng damping không chứng minh collision đúng; đổi inertia không thay việc chỉ đúng body. Cố định các mục này để phép so sánh có ý nghĩa. [Physics Bodies Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-bodies-reference-for-unreal-engine?application_version=5.6) là nơi tra nghĩa thuộc tính, không phải preset tối ưu chung.

Không công bố tăng FPS từ việc đổi mass. Kết luận hiệu năng cần đo theo build, phần cứng, số body và tình huống cụ thể. Debug sphere/Print String chỉ phục vụ học tập; chưa có cam kết hiển thị trong Shipping.

Nếu kiểm tra packaged, ghi platform/configuration, xác nhận map/asset được đưa vào build, có kênh bằng chứng phù hợp và chạy lại gate trên binary đó. Chưa chạy thì packaged vẫn NOT RUN, không sao chép PASS từ PIE.

| Blueprint | API C++ để đối chiếu |
|---|---|
| Set Simulate Physics | `UPrimitiveComponent::SetSimulatePhysics(bool)` |
| Set Mass Override in Kg | `SetMassOverrideInKg(FName, float, bool)` |
| Set Center Of Mass | `SetCenterOfMass(FVector, FName)` |
| Get Mass | `GetMass() const` |
| Get Center Of Mass | `GetCenterOfMass(FName) const` |
| Is Simulating Physics | `IsSimulatingPhysics(FName) const` |

Đây là bảng ánh xạ, không phải file C++ đã build. Khi chuyển sang code cần class/module, include, component reference, lifecycle và header đúng engine đang cài.

Tách thành bài khác nếu cần nhiều body, weld, skeletal mesh, constraints, mạng, đổi mass liên tục, nhập profile từ file hoặc automation test trong engine. Các yêu cầu ấy thay đổi giả định của fixture một body.

## Bài thực hành

Không xem đáp án trước khi viết nhận xét. Sáu bài là sáu tình huống độc lập, không cộng dồn sửa graph hoặc thay asset từ bài trước. Bài 1–3 luyện phạm vi dữ liệu và đọc số; bài 4–5 xử lý bằng chứng sai hoặc ngoại lệ; bài 6 tổng hợp hợp đồng mở rộng. Đầu ra có thể là bảng, phép tính hoặc chuỗi node có giải thích, không cần chạy Unreal để trả lời phần phân tích.

### Bài tập 1 — Kiểm tra cấu hình ba cấp

Bạn có một Static Mesh asset `SM_DisplayBlock` dùng chung cho hai Actor A và B. A override mass 2 kg, B override mass 5 kg. Một người sửa simple collision trực tiếp trong asset rồi nói “tôi chỉ sửa Actor A”.

Hãy nêu ít nhất ba mục cần kiểm tra để xác định phạm vi ảnh hưởng. Chỉ rõ thông tin nào thuộc asset, thông tin nào thuộc instance và số đo nào cần chạy lại. Không được kết luận trước mass Auto sẽ đổi thành bao nhiêu.

### Bài tập 2 — Đọc bảng mass

Dữ liệu giả lập để luyện đọc báo cáo, **không phải kết quả thực chạy**:

| Lượt | bOverrideMass | RequestedMassKg | MeasuredMassKg | Simulation |
|---|---:|---:|---:|---:|
| T1 | true | 2.0 | 2.006 | true |
| T2 | true | 5.0 | 4.970 | true |
| T3 | false | 2.0 | 8.400 | true |
| T4 | true | 2.0 | NOT CAPTURED | false |

Dùng ngưỡng 0.01 kg của fixture. Phân loại từng lượt, ghi phép tính nếu có. Với T3, giải thích tại sao không được báo sai số 6.4 kg rồi đánh FAIL override.

### Bài tập 3 — COM và hệ tọa độ

Một mẫu có `RequestedCOMOffset=(0,0,-10)`, `MeasuredOriginWorld=(200,50,60)` và `MeasuredCOMWorld=(200,50,50)`. Điều kiện bổ sung cho bài tính: transform không xoay, scale một, COM tự tính local của asset đối xứng ở zero.

Hãy tính COM local từ dữ kiện này, rồi giải thích điều gì sẽ khiến cách trừ tọa độ đơn giản không còn đủ ở một scene khác. Không suy ra góc nghiêng hay độ ổn định từ ba vector trên.

### Bài tập 4 — Thiết kế đường ghi log

Một graph dùng `RequestedMassKg` cho cả dòng Requested và dòng Measured; node Get Mass tồn tại nhưng không nối vào đâu. Hãy chỉ ra vì sao hai dòng bằng nhau không xác nhận setter. Viết lại chuỗi node ở mức tên biến để có một đường số đo độc lập và một điều kiện kiểm tra mass.

### Bài tập 5 — Gỡ lỗi bằng một thay đổi

Trong lượt Mass2, simulation getter true và mass getter 2.0 kg, nhưng khối bắt đầu rung gần mặt bàn. Người thực hiện đề xuất tăng mass lên 1000 và kéo COM xuống rất xa để “ổn định”.

Hãy bác bỏ cách chữa này bằng mục tiêu của bài và đưa ra bốn kiểm tra đầu vào cần làm trước. Nêu phần nào của kết quả hiện tại vẫn có giá trị và phần nào chưa được xác nhận.

### Bài tập 6 — Viết kế hoạch mở rộng đúng phạm vi

Bạn được yêu cầu thêm nút đổi hồ sơ lúc đang chơi. Không cần triển khai. Hãy liệt kê tối thiểu năm trạng thái hoặc dữ liệu một tính năng reset thật phải quản lý, và viết hai tiêu chí nghiệm thu để không trộn bằng chứng của lượt cũ với lượt mới. Giải thích tại sao chỉ gọi Set Simulate Physics(false) rồi true chưa đủ mô tả yêu cầu.

## Câu hỏi tự kiểm tra

1. Một asset mesh có simple collision đúng có tự làm mọi component sử dụng nó được simulate không?
2. `Movable`, `Simulate Physics` và `Enable Gravity` trả lời ba câu hỏi nào khác nhau?
3. Vì sao `Query Only` không phù hợp với fixture khối được Chaos mô phỏng?
4. Trong AutoBaseline, pin Mass in Kg vẫn nối 2.0 nhưng Override Mass=false. Có được gọi 2.0 là mass thực không?
5. Vì sao một body nằm yên chưa đủ để kết luận nó không mô phỏng?
6. Offset COM zero có buộc COM world bằng zero không?
7. Nên làm gì khi Get Center Of Mass trả zero nhưng Is Simulating Physics=false?
8. Tại sao marker phải lấy `MeasuredCOMWorld` chứ không lấy trực tiếp `RequestedCOMOffset`?
9. Nếu mass override đúng nhưng khối rơi ngoài desk, lượt đã đạt tất cả tiêu chí chưa?
10. Có được dùng kết quả PIE để ghi PASS cho bản Shipping chưa chạy không?

## Đáp án ẩn và giải thích

<details>
<summary>Đáp án và hướng phân tích 6 bài tập</summary>

**Bài tập 1.** Kiểm tra asset reference thật của A/B, bản collision sau sửa và các override trên từng instance. Simple collision nằm ở dữ liệu asset dùng chung nên không chỉ A có thể bị ảnh hưởng. Mass override là thông tin theo component/instance trong tình huống đã cho; cần đọc lại mass và quan sát collision của cả A/B, không đoán rằng override vẫn đúng chỉ vì số trong Details còn nguyên. Nếu có ca Auto, baseline của asset sửa phải được đo lại. Đồng thời kiểm tra Blueprint defaults và instance override để biết cấp nào đang có hiệu lực.

**Bài tập 2.** T1 có sai số `Abs(2.006-2.0)=0.006 kg`, đạt cổng mass. T2 có sai số `Abs(4.970-5.0)=0.030 kg`, không đạt ngưỡng 0.01 kg; giữ log để điều tra. T3 là Auto, 8.400 kg là số đo cần ghi theo asset thực; pin 2.0 không là oracle khi override false. Không đủ dữ kiện để tuyên bố Auto đúng về mọi mặt, nhưng không được gọi đó là mismatch của override. T4 không có mẫu mass hợp lệ và simulation false, nên bị chặn ở cổng body; không điền 2.0 thay cho getter còn thiếu.

**Bài tập 3.** Với giả định riêng của đề, COM local bằng `(200,50,50)-(200,50,60)=(0,0,-10)`. Đó là một điểm trong hệ component sau phép chuyển phù hợp với không rotation/scale một. Trong scene có rotation, phải dùng inverse transform để đổi world point; nếu COM tự tính không ở zero, offset không bằng toàn bộ COM local; với scale khác một hoặc body/group khác phải xác nhận quy ước liên quan. Ba vector chỉ giải thích dữ liệu tọa độ, không đo inertia, tiếp xúc hoặc sự ổn định.

**Bài tập 4.** Dòng Measured dùng lại dữ liệu yêu cầu chỉ tạo một phép so sánh biến với chính nó. Chuỗi đúng: target BodyMesh → kiểm tra simulation → Get Mass → Set MeasuredMassKg → tính Abs(MeasuredMassKg-RequestedMassKg) khi override true → so với 0.01 → ghi result. Log in cả hai biến có nhãn riêng. Sự tồn tại của node Get Mass không nối không cung cấp bằng chứng rằng getter đã tham gia dòng dữ liệu.

**Bài tập 5.** Tăng mass/COM như đề xuất làm phá hồ sơ Mass2, đổi nhiều yếu tố cùng lúc và che một lỗi scene chưa biết nguyên nhân. Kiểm tra: bounds/pivot và scale; vị trí đáy khối so với desk; simple collision cả hai phía; sàn/collider trùng hoặc Actor khác tương tác. Có thể kiểm tra thêm khóa trục, damping và graph đặt transform. Simulation true và mass 2 kg vẫn là bằng chứng cổng cấu hình ở thời điểm mẫu, nhưng chất lượng bố trí/tiếp xúc chưa đạt. Không đổi nhận xét ấy thành kết luận “Chaos sai mass”.

**Bài tập 6.** Tối thiểu phải quản lý hồ sơ đang yêu cầu, trạng thái khởi tạo/chạy/reset, transform chuẩn, vận tốc tồn dư, attachment, lịch timer/snapshot, marker/UI và mã lượt. Tiêu chí ví dụ: mỗi reset sinh RunLabel/generation mới, sample cũ không cập nhật UI của lượt mới; trước bật lại, body trở về trạng thái đầu vào đã đặc tả và log ghi rõ hồ sơ mới. API bật/tắt simulation không tự đặc tả việc tái attach hay xóa lịch lấy mẫu, do đó hai lệnh bool chưa phải hợp đồng reset hoàn chỉnh.

</details>

<details>
<summary>Đáp án và giải thích 10 câu tự kiểm tra</summary>

1. **Không.** Asset có dữ liệu collision chỉ là một điều kiện. Component/instance vẫn cần mobility, collision mode, simulation và lifecycle phù hợp.
2. **Mobility** nói về khả năng/loại di chuyển của component trong cảnh; **Simulate Physics** chọn việc body được mô phỏng; **Enable Gravity** chọn trọng lực cho body mô phỏng. Chúng không thể thay nhau làm bằng chứng.
3. **Query Only không là chế độ collision cho rigid-body simulation.** Fixture cần Query and Physics cùng response block hai phía, không chỉ một event query.
4. **Không.** Cờ override false quyết định dùng chế độ tự tính. Phải đọc mass từ getter và ghi theo cấu hình asset hiện tại.
5. **Body có thể ngủ hoặc được đỡ mà vẫn thuộc simulation.** Đọc Is Simulating Physics để trả lời trạng thái; không dùng vận tốc nhìn thấy làm từ đồng nghĩa.
6. **Không.** Offset zero là không thêm độ dời từ COM tự tính. Vị trí world còn phụ thuộc asset và transform của body.
7. **Không công bố mẫu COM hợp lệ và không vẽ marker từ zero.** Ghi trạng thái body chưa mô phỏng, kiểm tra đầu vào/target/lifecycle rồi thử lại ở phiên đúng.
8. **Marker cần điểm world để hiển thị trong world.** RequestedCOMOffset là cấu hình độ dời, không phải kết quả phép đo hoặc tọa độ đích world.
9. **Chưa.** Cổng mass có thể đạt nhưng cổng scene/quan sát tiếp xúc không đạt. Giữ hai kết luận độc lập để biết lỗi thuộc lớp nào.
10. **Không.** Bằng chứng có phạm vi môi trường đã chạy. Shipping chưa chạy phải giữ NOT RUN và có kế hoạch kiểm tra riêng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Tôi đã ghi phiên bản engine, chế độ chạy, map và tên asset thật.
- [ ] Tôi đã kiểm tra bounds, pivot và simple collision của asset thay vì chỉ nhìn hình render.
- [ ] BodyMesh là root, chỉ có một body thực hành, không weld và không attach bên ngoài.
- [ ] Mobility, collision mode và response cả khối lẫn desk đúng đặc tả.
- [ ] Không có Actor, Pawn, Timeline hoặc Tick ngoài ý muốn điều khiển khối.
- [ ] Bốn nhánh Enum đều gán đầy đủ cờ override, mass và COM offset.
- [ ] Tất cả setter/getter cùng target BodyMesh và dùng Bone Name phù hợp.
- [ ] Getter runtime không được sử dụng như số đo hợp lệ trong Construction Script.
- [ ] MeasuredMassKg đến từ Get Mass, không đến từ biến RequestedMassKg.
- [ ] Mẫu COM đi qua cổng simulation và marker dùng điểm world của cùng mẫu.
- [ ] AutoBaseline được ghi như baseline đo tại project, không được gán số dự đoán tùy ý.
- [ ] Cặp Mass2/Mass5 và Mass2/Mass2LowCOM chỉ đổi yếu tố đang nghiên cứu.
- [ ] Mỗi lượt có RunLabel mới, hai snapshot và bảng Expected/Observed.
- [ ] Tôi phân biệt cấu hình đạt, quan sát tiếp xúc và bằng chứng packaged.
- [ ] Tôi đã làm bài tập/tự kiểm tra trước khi mở đáp án.
- [ ] Mọi bước chưa chạy còn ghi NOT RUN; không có tuyên bố build hay runtime chưa được thực hiện.

## Tài liệu tham khảo

Hướng dẫn được ghim UE 5.6, API UE 5.5; phải đối chiếu engine đang cài. Các API GetMass, SetSimulatePhysics và node Is Simulating Physics đã được liên kết tại phần sử dụng ở trên.

- [Physics Bodies Reference — 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-bodies-reference-for-unreal-engine?application_version=5.6): tra mass, COM offset, mass scale, gravity, damping và start awake để phân biệt các thuộc tính của body.
- [Collision Response Reference — 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): tra Query Only so với Physics/Query and Physics, object types và vai trò response của cả hai body.
- [SetMassOverrideInKg — 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetMassOverrideInKg?application_version=5.5): đối chiếu mass theo kg, cờ trở về tự tính và phạm vi group khi nhiều body ghép.
- [SetCenterOfMass — 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetCenterOfMass?application_version=5.5): đối chiếu offset so với COM được tính, tham số BoneName và cảnh báo không dùng trong Construction Script.
- [GetCenterOfMass — 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/GetCenterOfMass?application_version=5.5): tra điều kiện body mô phỏng, trường hợp zero và phạm vi COM của body weld; không dùng kết quả thiếu điều kiện như một phép đo hợp lệ.

Trang Simple versus Complex Collision không ghim phiên bản được mở ở nhánh 5.9; node Is Simulating Physics ở nhánh 5.8. Không dùng nhánh mặc định website để suy engine của project. Nếu hành vi khác bài, ghi version/component/fixture rồi kiểm tra API/header tương ứng; không biến log một scene thành cam kết mọi dự án.
