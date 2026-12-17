# Đặt tên asset và tổ chức thư mục theo tính năng hoặc miền nội dung

> **Trọng tâm bài học:** đặt tên theo loại và trách nhiệm, tổ chức folder theo miền sở hữu rồi kiểm chứng các nguồn sử dụng sau mỗi lượt đổi đường dẫn. **Nguyên tắc cốt lõi:** tên và folder hỗ trợ tìm đúng asset nhưng không tự bảo đảm kiểu dữ liệu, quyền sửa hay tính đúng đắn; chỉ gọi lượt tổ chức hoàn tất khi manifest và cả hai map đã được đối chiếu sau lưu.

## Mục tiêu học tập

Sau khi làm bài, bạn cần có khả năng:

1. Đọc tên và đường dẫn để nêu được loại asset, vai trò nội dung và miền sở hữu.
2. Viết một quy ước đặt tên ngắn, chỉ rõ phần tham khảo Epic và phần do nhóm tự chọn.
3. Phân loại nội dung theo tính năng, miền dùng chung và nguồn chưa được duyệt mà không nhân bản tùy tiện.
4. Lập bảng đường dẫn cũ → mới trước khi đổi tên hoặc chuyển asset.
5. Kiểm tra lại nguồn sử dụng, dữ liệu đã lưu và giới hạn của phép kiểm sau khi tổ chức nội dung.

Một dự án Unreal có thể trông gọn khi chỉ có một màn chơi nhưng trở nên khó sửa ngay lúc tính năng thứ hai cần dùng lại tài nguyên. Người làm màn vườn gọi một Material là `Green`; người làm phòng lưu trữ nhìn thấy nó, tạo thêm `Green2`, rồi không biết bản nào đang được sử dụng. Chỉ đổi thumbnail hoặc xếp lại folder chưa giải quyết được câu hỏi về nguồn dùng chung.

Bài này xây dựng một quy ước đủ nhỏ để áp dụng ngay: tên cho biết loại và ý nghĩa của asset; đường dẫn cho biết miền chịu trách nhiệm; việc chuyển nguồn dùng chung phải giữ nguyên quan hệ sử dụng. Bạn sẽ tự dựng một bộ nội dung tám asset, lập phương án đổi tên và chuyển folder, rồi kiểm tra hai màn sau khi mở lại.

**Phạm vi thực hành:** Unreal Engine 5.6, một dự án thử riêng, nội dung tự tạo trong `/Game/LanternWalk`. Các cây thư mục, bảng ánh xạ và tiêu chí dưới đây là thiết kế minh họa của bài, không phải cấu trúc mà engine bắt mọi dự án tuân theo. Bài không yêu cầu C++, plugin, mạng hay đóng gói. Những kết quả được ghi là “mong đợi” phải được thay bằng bằng chứng chạy trên máy của bạn; tài liệu này không phải nhật ký đã thao tác Unreal.

## 1. Bối cảnh và cách đọc quy ước

Ba lớp quy định cần được phân biệt:

| Lớp | Ví dụ | Cách áp dụng |
|---|---|---|
| Ràng buộc và cơ chế công cụ | Asset có đường dẫn; thay tên hoặc vị trí có thể ảnh hưởng tham chiếu | Phải hiểu trước khi thao tác |
| Khuyến nghị từ nhà sản xuất | Dùng tiền tố giúp nhận biết loại asset | Có thể làm nền cho quy ước |
| Quyết định của dự án | Dùng `Features/Garden`, viết tên tiếng Anh ASCII, có folder `Shared` | Nhóm chọn, ghi rõ phạm vi và xem xét lại khi cần |

Epic trình bày quy ước đặt tên như một đề xuất, có thể điều chỉnh theo nhu cầu dự án. Trong bài, các tiền tố `BP_`, `SM_`, `M_`, `MI_`, `T_` và `WBP_` bám theo nhóm loại trong tài liệu đó. Quy ước `L_` cho Level và cây `Features/Shared` là lựa chọn riêng của ca học. [Nguồn Epic về đặt tên](https://dev.epicgames.com/documentation/en-us/unreal-engine/recommended-asset-naming-conventions-in-unreal-engine-projects?application_version=5.6).

Điều cần bảo vệ là khả năng tìm đúng và sửa đúng tài nguyên, không phải số folder hay độ dài của một bảng tiền tố.

## 2. Danh tính asset: nhìn cả tên, loại và đường dẫn

### 2.1. Một tên ngắn chưa đủ định danh

Giả sử bạn gặp hai mục sau:

```text
/Game/LanternWalk/Features/Garden/Materials/MI_Accent
/Game/LanternWalk/Features/Archive/Materials/MI_Accent
```

Hai package có tên lá giống nhau nhưng đường dẫn khác nhau. Nếu báo lỗi chỉ ghi “MI_Accent sai màu”, người nhận chưa biết cần mở nguồn nào.

Trong bài, cách báo rõ hơn là:

```text
Feature: Garden
Asset type: Material Instance
Package: /Game/LanternWalk/Features/Garden/Materials/MI_GardenLantern_Green
Consumer: BP_GardenLantern, component DisplayMesh, material slot 0
Observed: ghi kết quả kiểm tra thực tế
```

Khi đọc bản ghi, bạn biết phải kiểm tra material override của component nào, thay vì đoán từ tên của một Actor trong màn.

### 2.2. Đường dẫn trong Editor và file trên đĩa

Với nội dung dự án thông thường:

```text
Đường dẫn package:
  /Game/LanternWalk/Shared/Materials/M_DisplayColor

Đường dẫn object của Material:
  /Game/LanternWalk/Shared/Materials/M_DisplayColor.M_DisplayColor

Vị trí package trong dự án:
  Content/LanternWalk/Shared/Materials/M_DisplayColor.uasset
```

Không tự nối hậu tố hay viết lại các chuỗi này trong dữ liệu dự án để thực hiện việc đổi tên. Khi cần ghi bằng chứng, ưu tiên chức năng Copy Reference/Copy Path phù hợp trong Editor, rồi giữ nguyên kết quả và ghi rõ loại đường dẫn.

Epic mô tả package path và object path trong tài liệu Working with Assets. Bài dùng ví dụ Material một asset chính để giải thích; không suy rộng rằng mọi package đều có cùng cấu trúc nội bộ. [Nguồn về asset và đường dẫn](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6).

### 2.3. Nhãn Actor và tên asset thuộc hai phạm vi

Một Blueprint `BP_GardenLantern` có thể được đặt hai lần với nhãn:

- `GardenLantern_A`;
- `GardenLantern_B`.

Đổi nhãn instance giúp tìm đối tượng trong Outliner. Nó không thay tên Blueprint nguồn, cũng không thay đường dẫn Material Instance đang dùng.

Một phiếu sửa nội dung tốt ghi cả hai:

| Câu hỏi | Thông tin cần ghi |
|---|---|
| Nguồn thiết kế nào? | Package của Blueprint |
| Bản đặt nào trong màn? | Map và nhãn Actor |
| Component nào đang dùng nguồn? | Tên component và slot |
| Tài nguyên hình ảnh nào? | Package của mesh và material |

Nhờ đó, yêu cầu “đổi một đèn sang màu xanh dương” không vô tình trở thành “đổi mặc định của mọi đèn”.

## 3. Thiết kế tên để tìm kiếm và đọc danh sách

### 3.1. Bốn câu hỏi khi đặt tên

Một tên tốt cho bài này trả lời lần lượt:

1. Đây là loại gì?
2. Nó biểu diễn đối tượng hoặc trách nhiệm nào?
3. Có đặc tính cần phân biệt ngay trong tên không?
4. Biến thể đó có ý nghĩa nội dung hay chỉ là lịch sử sửa?

Ví dụ:

| Tên | Cách hiểu trong quy ước của bài |
|---|---|
| `SM_DisplayBlock` | Static Mesh hình khối trưng bày |
| `M_DisplayColor` | Material nền điều khiển màu của khối trưng bày |
| `MI_GardenLantern_Green` | Material Instance cho đèn vườn, biến thể xanh lá |
| `MI_ArchiveMarker_Blue` | Material Instance cho mốc phòng lưu trữ, biến thể xanh dương |
| `BP_GardenLantern` | Blueprint Actor của tính năng Garden |
| `BP_ArchiveMarker` | Blueprint Actor của tính năng Archive |
| `WBP_ArchiveIndex` | Widget Blueprint phục vụ chỉ mục Archive, ví dụ mở rộng |

Không tự đổi prefix để làm một loại trông giống loại khác. Đổi `MI_GardenLantern_Green` thành `M_GardenLantern_Green` không biến asset thành Material nền. Loại thật phải được kiểm tra trong Editor.

### 3.2. Quy ước ngắn được chọn cho LanternWalk

Đây là thỏa thuận của nhóm giả lập:

```text
Scope: /Game/LanternWalk
Name: <TypePrefix><Concept>[_<MeaningfulVariant>]

Rules:
- Dùng chữ Latin không dấu cho tên kỹ thuật; tài liệu hiển thị có thể dùng tiếng Việt.
- Dùng PascalCase trong Concept; dấu "_" chia phần loại và biến thể.
- Concept diễn đạt nội dung hoặc trách nhiệm, không dùng tên người tạo.
- Chỉ thêm biến thể khi cần phân biệt hai tài nguyên có chủ đích.
- Không dùng final, final2, new hoặc copy làm trạng thái duyệt.
- L_ dành cho Level trong dự án thử này.
- Phạm vi dùng chung phải có owner và điều kiện thay đổi được ghi lại.
```

ASCII là lựa chọn nhằm thống nhất trao đổi giữa nhóm công cụ trong bài, không phải tuyên bố rằng Unreal chỉ cho dùng tên tiếng Anh. Tương tự, `Shared` là tên folder do nhóm chọn.

Với asset không có trong bảng tiền tố, ghi loại, vai trò và đề xuất vào quy ước trước khi tạo hàng loạt. Không dành phần lớn thời gian tìm một prefix “hoàn hảo” cho một loại chỉ mới dùng thử.

### 3.3. Biến thể có ý nghĩa khác bản sao do dự phòng

So sánh:

- `MI_GardenLantern_Green` và `MI_GardenLantern_Amber`: hai lựa chọn nội dung được dùng có chủ đích.
- `MI_GardenLantern_Final` và `MI_GardenLantern_Final2`: tên chưa cho biết khác biệt.
- `SM_DisplayBlock_Low`: chỉ hợp lý khi “Low” được định nghĩa và thực sự cần một asset riêng; không thay tên chỉ vì đã giảm một thông số.
- `BP_GardenLantern_Test`: chỉ nên tồn tại trong phạm vi thử nghiệm được ghi rõ, không lẫn nguồn chuẩn chỉ vì cần một chỗ để thử.

Khi cần quay lại phiên bản trước, dùng lịch sử hoặc mốc phục hồi đã chọn cho dự án. Không biến danh sách asset thành kho “cứ giữ thêm một bản cho chắc” mà không biết bản nào là nguồn chuẩn.

## 4. Chọn tổ chức theo tính năng, theo loại hay kết hợp

### 4.1. Theo loại

Ví dụ:

```text
LanternWalk/
  Blueprints/
  Materials/
  Meshes/
  Maps/
```

Cấu trúc này dễ hiểu ở quy mô nhỏ. Tuy nhiên, khi sửa một tính năng, người làm có thể phải đi qua bốn cây lớn. Việc bàn giao riêng Garden sẽ cần danh sách lọc bổ sung.

### 4.2. Theo tính năng hoặc miền nội dung

Ví dụ:

```text
LanternWalk/
  Features/
    Garden/
    Archive/
  Shared/
```

Garden chứa nội dung mà người phụ trách Garden quyết định cách dùng. Archive chứa miền khác. Shared chỉ dành cho những nguồn đã có thỏa thuận dùng chung.

Tên miền nên ổn định hơn danh sách công việc trong tuần. `Garden` diễn đạt một khu hoặc tính năng của trò chơi; `Task17` chỉ diễn đạt lịch sử của một phiếu công việc.

### 4.3. Kết hợp ở mức vừa đủ

Trong LanternWalk, mỗi feature tách loại ở bên trong:

```text
LanternWalk/
  Features/
    Garden/
      Actors/
      Maps/
      Materials/
    Archive/
      Actors/
      Maps/
      Materials/
  Shared/
    Geometry/
    Materials/
```

Lý do của lựa chọn:

- Người sửa một feature thấy phần lớn nội dung liên quan cạnh nhau.
- Hai nguồn dùng chung không bị gắn nhầm với một nhóm tiêu thụ.
- Folder loại chỉ xuất hiện nơi cần; không tạo sẵn nhiều nhánh trống.
- Đường dẫn đủ ngắn để đọc trong báo cáo thay đổi.

Đây là tổ chức quyền sở hữu nội dung, không phải cơ chế phân quyền tự động. Đặt asset vào Shared không ngăn designer khác sửa nó, và cũng không tạo quan hệ phụ thuộc giữa các asset.

### 4.4. Folder vật lý và bộ nhìn theo tác vụ

Một bộ rà soát màu có thể cần xem Material Instance của cả Garden lẫn Archive. Không cần chuyển tất cả về một folder chỉ để phục vụ lượt rà soát đó.

Filter thu hẹp kết quả nhìn thấy; Collection tập hợp tham chiếu đến những asset đã chọn. Cả hai phục vụ cách nhìn nội dung mà không yêu cầu đổi vị trí nguồn. Khi báo “không tìm thấy”, ghi folder gốc, chuỗi tìm và filter/Collection đang bật. [Nguồn về Filters and Collections](https://dev.epicgames.com/documentation/en-us/unreal-engine/filters-and-collections-in-unreal-engine?application_version=5.6).

## 5. Quyết định nguồn dùng chung bằng hợp đồng nhỏ

### 5.1. Giữ nội dung trong feature khi nó còn chuyên biệt

Một nguồn mới nên có nơi chịu trách nhiệm rõ ràng. `MI_GardenLantern_Green` thể hiện lựa chọn của Garden, nên vẫn ở Garden dù có người ở Archive mở xem để học cách làm.

Tương tự, không đưa `BP_GardenLantern` vào Shared chỉ vì hai màn cùng dùng một Cube. Tương đồng hình học chưa chứng minh hai Actor có cùng trách nhiệm.

### 5.2. Điều kiện promote trong ca này

Nhóm giả lập chỉ chuyển một nguồn vào Shared khi trả lời đủ bốn câu:

1. Có những nơi sử dụng cụ thể nào, được ghi bằng đường dẫn?
2. Hành vi hoặc dữ liệu chung nào phải giữ ổn định?
3. Ai xem xét yêu cầu thay đổi nguồn?
4. Những consumer nào phải kiểm tra lại sau thay đổi?

Đối với `M_DisplayColor`, hợp đồng là:

```text
Purpose: màu phẳng cho khối trưng bày trong bài thử
Parameter: Tint
Consumer classes: MI_GardenLantern_Green, MI_ArchiveMarker_Blue
Must preserve: tên và ý nghĩa tham số Tint; cơ chế màu phẳng đang dùng
Owner role: người duy trì tài nguyên nền của LanternWalk
Review rule: thay đổi hợp đồng cần kiểm tra lại cả Garden và Archive
Out of scope: hiệu ứng phát sáng vật lý, vật liệu kim loại, hiệu năng trên mobile
```

Vai trò owner là trách nhiệm của nhóm, không phải một cờ trên asset. Tiêu chí hai consumer ở đây là dữ kiện của ca, không phải định luật rằng mọi dự án phải chờ đúng hai nơi dùng mới tạo Shared.

### 5.3. Cho phép biến thể nhưng không sao chép nguồn nền vô lý

Garden cần màu xanh lá, Archive cần màu xanh dương. Một Material nền có tham số màu và hai Material Instance diễn đạt hai lựa chọn khác nhau mà vẫn dùng chung hợp đồng.

Epic giải thích Material Instance kế thừa từ parent và chỉ cho chỉnh những giá trị parent đã parameterize. Vì vậy, việc đặt tên bắt đầu bằng `MI_` không bảo đảm có ô Tint để sửa; phải kiểm tra graph của parent. [Nguồn về Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6).

Nếu Archive sau này cần một mô hình hiển thị khác hẳn, đừng thêm các nhánh đặc thù vô hạn vào nguồn chung chỉ để giữ đúng một Material. Hãy ghi thay đổi trách nhiệm, cân nhắc nguồn chuyên biệt và kiểm tra lại những consumer bị tác động.

## 6. Tổ chức lại nội dung là thay đổi có kiểm soát

### 6.1. Đổi một biến, kiểm tra một ranh giới

Tách hai loại thao tác:

- **Rename:** tên lá thay đổi.
- **Move:** nơi chứa thay đổi.

Với ca nhỏ này, làm từng asset và ghi kết quả sau mỗi lượt. Không đồng thời đổi graph, màu, vị trí Actor và folder, vì khi hình ảnh khác đi bạn sẽ không biết biến nào gây ra.

Unreal hỗ trợ Rename và Move/Copy trong Content Browser. Hãy thực hiện thay đổi asset bằng Editor, không dùng thao tác rename/move trực tiếp file `.uasset` trong Explorer. Đọc hộp thoại và xác nhận đích trước khi chọn lệnh. [Nguồn về thao tác asset](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6).

Một vòng quyết định cho ca thử:

```mermaid
flowchart TD
    A["Xác định đúng một nguồn"] --> B["Đọc loại, đường dẫn và consumer"]
    B --> C["Ghi tên mới, owner và đích"]
    C --> D{"Checkpoint và quyền ghi đã đủ?"}
    D -- "Chưa" --> E["Giữ nguyên nguồn; ghi blocker"]
    D -- "Đủ" --> F["Rename rồi Move trong Editor"]
    F --> G["Đọc lại nguồn đích và consumer"]
    G --> H{"Có lỗi hoặc xung đột?"}
    H -- "Có" --> E
    H -- "Không" --> I["Xem phần chuyển tiếp đúng phạm vi"]
    I --> J["Lưu, mở lại cả hai map"]
    J --> K["Ghi bằng chứng và giới hạn kết luận"]
```

### 6.2. Đặt tên theo danh tính tương lai, không theo nơi tạm

Asset `Flat` sau khi được xác nhận là nguồn màu chung sẽ mang tên `M_DisplayColor`, không mang tên `M_Incoming_Flat`. Incoming là tình trạng đang chờ phân loại, không phải trách nhiệm lâu dài.

Đừng đổi mọi asset có chuỗi “Green” chỉ bằng một phép thay tên hàng loạt. Có thể trong danh sách đó tồn tại texture, Blueprint và Material Instance khác nhau. Bảng ánh xạ phải đi cùng loại thực.

### 6.3. Redirector cần được quan sát, không bị xóa để folder trông sạch

Sau khi asset được đổi tên hoặc di chuyển, redirector tại vị trí cũ giúp tham chiếu cũ tìm tới đích mới. Fixup cố ghi lại các package liên quan; chỉ khi việc cập nhật đó thành công mới có thể loại redirector tương ứng. Bật bộ nhìn redirector và kiểm tra đúng phạm vi của lượt thay đổi. [Nguồn về Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6).

Nếu một package liên quan không ghi được, ghi lại tên package và dừng kết luận “hoàn tất”. Không dùng Force Delete, không xóa redirector ngoài Editor, không gọi việc folder cũ biến mất là bằng chứng tham chiếu đã đúng.

Không tái tạo ngay một asset có tên cũ chỉ để “giữ chỗ”. Trong bài, vị trí cũ được giữ cho việc theo dõi chuyển đổi cho tới khi xác minh xong.

### 6.4. Làm việc nhóm trước khi thay đường dẫn

Khi có source control, trước lượt rename/move cần biết ai đang chỉnh consumer và quyền ghi của các package liên quan. Chọn checkpoint đủ để phục hồi toàn bộ thay đổi, không chỉ một asset riêng lẻ.

Công cụ source control trong Editor hiển thị trạng thái và cung cấp thao tác theo provider. Không suy rằng biểu tượng giống nhau trên mọi cấu hình, hoặc tự gỡ trạng thái read-only để vượt quyền của người khác. [Nguồn về Source Control trong Unreal Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6).

Dự án thử cá nhân có thể dùng một bản sao toàn bộ đã kiểm tra thay cho hệ thống cộng tác. Điều kiện của bài là có điểm quay về rõ, không bắt buộc người mới cấu hình ngay một máy chủ.

## 7. Sản phẩm mẫu: tổ chức bộ nội dung LanternWalk

### 7.1. Đầu vào, giả định và đầu ra

Bạn sẽ dựng hai map nhìn hai cặp khối màu. Mỗi feature có Blueprint và Material Instance riêng; mesh và Material nền được xác nhận dùng chung.

Điều kiện:

- Dùng dự án thử riêng, ghi engine version thực tế; hướng dẫn giao diện tham chiếu UE 5.6.
- Không thay đổi asset Engine/StarterContent tại nguồn.
- Nội dung tự tạo của fixture gồm đúng tám asset chính theo bảng dưới.
- Hai Level tối giản dùng làm màn kiểm tra. Không cần World Partition, external actor workflow hay template tạo thêm nội dung ngoài danh mục.
- Nếu template tự sinh asset khác, giữ nguyên và ghi riêng; không xóa để ép tổng asset toàn dự án bằng tám.
- Kiểm tra màu bằng chế độ Unlit của Level viewport khi cần; không đánh giá ánh sáng hay chất lượng phát hành.

Các asset fixture ban đầu:

| ID | Loại thật | Package ban đầu, sau `/Game/LanternWalk/` | Vai trò |
|---|---|---|---|
| A01 | Level | `Features/Garden/Maps/L_Garden` | Consumer map của Garden |
| A02 | Level | `Features/Archive/Maps/L_Archive` | Consumer map của Archive |
| A03 | Static Mesh | `Shared/Geometry/SM_DisplayBlock` | Hình khối dùng chung, đã đặt đúng tên |
| A04 | Material | `Incoming/Flat` | Nguồn màu ban đầu do Garden chuẩn bị |
| A05 | Material Instance | `Incoming/Green` | Biến thể của Garden |
| A06 | Material Instance | `Incoming/Blue` | Biến thể của Archive |
| A07 | Blueprint Actor | `Incoming/Lamp` | Actor của Garden |
| A08 | Blueprint Actor | `Incoming/Marker` | Actor của Archive |

Incoming là vùng được chủ động tạo để học chuyển đổi. Tên ngắn ban đầu là dữ liệu của bài thử, không phải mẫu khuyến nghị mang sang dự án thật.

Đầu ra:

1. Tám nguồn chính giữ nguyên vai trò, chỉ năm nguồn A04–A08 thay tên và vị trí.
2. Bốn instance trong hai map vẫn dùng đúng Blueprint và màu.
3. Bảng đường dẫn cũ–mới và bằng chứng reopen cho cả hai map.
4. Kết quả xử lý redirector hoặc blocker được ghi trung thực.
5. Quy ước và hợp đồng nguồn chung đủ để người khác tiếp tục.

### 7.2. Tạo fixture trước khi tổ chức lại

Thực hiện trong dự án thử, lưu mốc trước khi bắt đầu rename/move:

1. Tạo các folder ban đầu được dùng trong bảng.
2. Tìm Cube dựng sẵn của engine trong Content Browser, kéo tới `Shared/Geometry` thuộc dự án rồi chọn Copy Here, không chọn Move. Đổi tên bản thuộc dự án thành `SM_DisplayBlock`. Kiểm tra type là Static Mesh và đường dẫn thuộc `/Game/LanternWalk`; giữ nguồn engine nguyên vẹn. Nếu không có Cube đó trong phiên bản đang dùng, dùng một Static Mesh hộp do bạn sở hữu và ghi khác biệt nguồn.
3. Tạo Material `Flat` tại Incoming. Đặt Shading Model là Unlit. Dùng một Vector Parameter tên chính xác `Tint`, mặc định trắng, nối vào Emissive Color. Apply rồi Save. Đây chỉ là màu phẳng để loại biến ánh sáng khỏi ca tổ chức asset.
4. Tạo hai Material Instance từ Flat tại Incoming, tên ban đầu Green và Blue.
5. Trong Green, bật override Tint và nhập RGBA = `(0.05, 0.8, 0.1, 1)`. Trong Blue, dùng `(0.05, 0.2, 0.9, 1)`. Đây là giá trị dữ liệu của fixture; không đánh giá chúng bằng ảnh chụp khác thiết lập hiển thị.
6. Tạo Blueprint Actor Lamp với một Static Mesh Component tên `DisplayMesh`. Gán A03 vào mesh và Green vào material slot 0.
7. Tạo Blueprint Actor Marker cùng cấu trúc, dùng A03 và Blue. Không thêm logic Tick hay BeginPlay. Compile và Save từng Blueprint.
8. Tạo hai Level tối giản, lưu đúng A01 và A02. Chỉ tính tám asset theo danh mục fixture; môi trường của template, nếu có, nằm ngoài danh mục.
9. Trong L_Garden, đặt hai instance Lamp, nhãn GardenLantern_A/B. Trong L_Archive, đặt hai instance Marker, nhãn ArchiveMarker_A/B.
10. Đặt hai instance mỗi map ở X = -150 và X = 150, Y = 0, Z = 50; Rotation bằng 0 và Scale bằng 1. Không override material riêng trên instance.
11. Lưu map và các nguồn. Đóng rồi mở lại từng map, kiểm tra bằng chứng ban đầu trước khi thay đường dẫn.

Không cần Play để chứng minh các trường tham chiếu đã được lưu. Nếu bạn thử Play thêm, ghi nó là kiểm tra bổ sung; việc người chơi di chuyển được không thay thế việc đối chiếu đường dẫn.

Material dùng Unlit Shading Model và nối màu vào Emissive Color theo cơ chế được Epic mô tả; lựa chọn này chỉ giúp ca kiểm tra đọc màu trực tiếp, không phải một bài chứng minh chiếu sáng. Phân biệt nó với nút Unlit của viewport: một bên là cấu hình asset, một bên là chế độ quan sát. [Nguồn về Shading Models](https://dev.epicgames.com/documentation/en-us/unreal-engine/shading-models-in-unreal-engine?application_version=5.6).

Nếu không thấy Tint trong MI, quay lại kiểm tra parameter parent trước. Nếu khối không có màu đúng, kiểm tra parent, slot và instance override rồi mới bắt đầu rename/move. Không đưa lỗi nội dung đang có sẵn vào cùng lượt tổ chức.

### 7.3. Quan hệ nguồn ban đầu cần ghi

Cấu trúc dự định:

```text
L_Garden
  → hai instance Lamp
  → DisplayMesh dùng SM_DisplayBlock
  → material slot 0 dùng Green
Green
  → parent Flat
Flat
  → parameter Tint, màu phẳng Unlit

L_Archive
  → hai instance Marker
  → DisplayMesh dùng SM_DisplayBlock
  → material slot 0 dùng Blue
Blue
  → parent Flat
```

Đây là sơ đồ đọc theo consumer, không phải tuyên bố rằng map, Actor instance, component và package đều là cùng loại node trong mọi công cụ.

Mở Reference Viewer ở nguồn cần khảo sát để xem quan hệ package, rồi đối chiếu ô thực trong Blueprint/Material Instance. Chiều tham chiếu là từ bên sử dụng tới bên được sử dụng; depth, breadth và filter có thể giới hạn graph. Không coi phần graph chưa hiện là bằng chứng không có consumer khác. [Nguồn về Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6).

Tối thiểu chụp hoặc ghi lại:

- parent của Green và Blue;
- mesh và material slot 0 trong Lamp và Marker;
- nhãn, nguồn Blueprint và Transform của bốn instance;
- package path của tám asset;
- các giới hạn graph đang dùng nếu lấy graph làm bằng chứng.

### 7.4. Bảng ánh xạ trước khi chạm asset

Mỗi hàng biểu diễn một nguồn, không phải một file sao chép mới:

| ID | Package cũ, sau `/Game/LanternWalk/` | Tên mới | Folder đích | Lý do |
|---|---|---|---|---|
| A04 | `Incoming/Flat` | `M_DisplayColor` | `Shared/Materials` | Hai MI cùng cần hợp đồng Tint trung tính |
| A05 | `Incoming/Green` | `MI_GardenLantern_Green` | `Features/Garden/Materials` | Lựa chọn màu thuộc Garden |
| A06 | `Incoming/Blue` | `MI_ArchiveMarker_Blue` | `Features/Archive/Materials` | Lựa chọn màu thuộc Archive |
| A07 | `Incoming/Lamp` | `BP_GardenLantern` | `Features/Garden/Actors` | Nguồn Actor do Garden duy trì |
| A08 | `Incoming/Marker` | `BP_ArchiveMarker` | `Features/Archive/Actors` | Nguồn Actor do Archive duy trì |

A01, A02 và A03 không nằm trong phạm vi rename/move. Nếu chúng tự dưng thay đường dẫn, dừng và xem lại thao tác.

Bảng này cũng ngăn một sai lệch thường gặp: chuyển MI vào Shared vì parent ở Shared. Quan hệ parent không buộc hai nguồn ở cùng folder, và trách nhiệm màu của mỗi feature vẫn khác nhau.

### 7.5. Lượt thay đổi có giới hạn

Tạo checkpoint `BeforeAssetOrganization` trên bản thử. Không thực hành trên project đang có công việc chưa được bảo toàn.

Làm theo thứ tự A04, A05, A06, A07, A08. Với mỗi hàng:

1. Chọn đúng asset từ đường dẫn cũ, đối chiếu type và ID trong manifest.
2. Rename sang tên mới ngay tại folder hiện tại; đọc lại tên, type và lưu thành công.
3. Move sang folder đích đã chuẩn bị trong Content Browser; chọn đúng hành động di chuyển, không tạo thêm bản Copy.
4. Đọc lại package path ở đích. Nếu có asset trùng đích hoặc hộp thoại ngoài dự kiến, dừng hàng này; không đồng ý ghi đè để “đi tiếp”.
5. Mở consumer trực tiếp của nguồn vừa thay và kiểm tra trường tham chiếu. Với A04, xem cả hai MI. Với A05/A06, xem Blueprint tương ứng. Với A07/A08, xem các instance trong map.
6. Ghi hàng đã xác minh và phần còn phải kiểm tra. Không đánh dấu cả batch hoàn tất vì hàng đầu thành công.

Vì mỗi asset được rename rồi move, bạn có thể quan sát nhiều vị trí trung gian trong dấu vết chuyển đổi. Đừng tự tạo asset bù vào vị trí trung gian hoặc sửa graph trong lúc đang đối chiếu.

Lần này chỉ năm asset đã chốt trong manifest. Không sử dụng lệnh tự động quét và sửa toàn dự án.

### 7.6. Xử lý phần chuyển tiếp và quyền ghi

Sau khi năm hàng đã có đường dẫn đích đúng:

- Kiểm tra bộ nhìn redirector cho phạm vi Incoming và các vị trí liên quan của chính lượt này.
- Thực hiện Fixup đúng phạm vi sau khi biết các package cần ghi có thể ghi được.
- Nếu công cụ báo lỗi, giữ log và tên package; phân biệt asset đích đúng với việc cập nhật mọi tham chiếu chưa hoàn tất.
- Chưa xóa folder cũ để làm đẹp danh sách. Trước hết xác định còn asset thật, redirector hay nội dung khác không thuộc lượt này.
- Sau bước xử lý, mở lại các consumer theo bảng kiểm tiếp theo.

Không xem icon checkout hay dấu chưa lưu là vật trang trí. Nó có thể cho biết phần dữ liệu chưa được đưa vào trạng thái bền vững. Nếu đang dùng provider cộng tác, phối hợp trước khi thay đổi nguồn mà người khác đang sửa.

### 7.7. Cây đích của tám nguồn

```text
/Game/LanternWalk/
├── Features/
│   ├── Garden/
│   │   ├── Actors/
│   │   │   └── BP_GardenLantern
│   │   ├── Maps/
│   │   │   └── L_Garden
│   │   └── Materials/
│   │       └── MI_GardenLantern_Green
│   └── Archive/
│       ├── Actors/
│       │   └── BP_ArchiveMarker
│       ├── Maps/
│       │   └── L_Archive
│       └── Materials/
│           └── MI_ArchiveMarker_Blue
└── Shared/
    ├── Geometry/
    │   └── SM_DisplayBlock
    └── Materials/
        └── M_DisplayColor
```

Cây đích mô tả tám nguồn chính. Redirector chuyển tiếp, asset engine và asset khác do template tạo không được cộng thành “bản sao mới” của fixture chỉ dựa vào số item trong một bộ lọc.

### 7.8. Đối chiếu sau lưu và mở lại

Thực hiện cho từng map một, không chỉ màn đang mở lúc Move:

| Điểm kiểm | L_Garden | L_Archive |
|---|---|---|
| Blueprint nguồn | BP_GardenLantern ở Garden/Actors | BP_ArchiveMarker ở Archive/Actors |
| Số instance fixture | 2 | 2 |
| Nhãn | GardenLantern_A/B | ArchiveMarker_A/B |
| Mesh DisplayMesh | SM_DisplayBlock thuộc Shared/Geometry | Cùng nguồn |
| Slot 0 ở Blueprint | MI_GardenLantern_Green | MI_ArchiveMarker_Blue |
| Parent của MI | M_DisplayColor thuộc Shared/Materials | Cùng nguồn |
| Tint | (0.05, 0.8, 0.1, 1) | (0.05, 0.2, 0.9, 1) |
| Transform cặp khối | X = -150 và 150; Y = 0; Z = 50; R = 0; S = 1 | Cùng dữ kiện |
| Instance override material | Không có override ngoài cấu hình Blueprint | Không có override ngoài cấu hình Blueprint |
| Reopen | Ghi kết quả thực | Ghi kết quả thực |

Một ảnh màu đúng chưa chứng minh toàn bộ chuỗi đã chuyển sang nguồn mới. Có thể bạn đã vô tình Copy và map vẫn trỏ tới bản cũ. Đọc trường tham chiếu và đường dẫn mới giải thích được vì sao màu đúng.

Ngược lại, một ảnh khác màu chưa tự chứng minh Move làm hỏng nội dung. Có thể viewport đang khác chế độ hoặc đang chọn sai instance. Đối chiếu dữ liệu parent, Tint và slot trước khi kết luận.

### 7.9. Tiêu chí chấp nhận của ca

Bộ nội dung đạt mục tiêu bài khi:

1. Tám nguồn chính có danh tính và đường dẫn đúng cây đích.
2. Không phát sinh bản sao nội dung do nhầm Move với Copy.
3. Hai Blueprint vẫn dùng cùng SM và đúng MI riêng của feature.
4. Hai MI giữ đúng parent chung và giá trị Tint độc lập.
5. Bốn instance giữ số lượng, nguồn và Transform đã chốt.
6. Cả hai map được mở lại sau lưu và đối chiếu.
7. Phần redirector đã xử lý trong phạm vi, hoặc được ghi là blocker cụ thể chưa hoàn tất.
8. Quy ước, owner nguồn chung và bảng đường dẫn cũ–mới đã được bàn giao.

Nếu mục 7 chưa đạt, hãy ghi “nội dung đích đã kiểm tra, chuyển đổi tham chiếu còn bị chặn”, không ghi hoàn tất toàn bộ.

Việc đạt ca này chỉ chứng minh khả năng tổ chức và kiểm tra fixture. Nó chưa chứng minh build đóng gói, tải động ở mọi nhánh, hiệu năng hay khả năng phát hành.

## 8. Bản ghi quyết định và bàn giao

### 8.1. Ghi lý do để người sau không tái tạo đống Incoming

Bản ghi tham chiếu:

```text
Decision: LW-ORG-01
Scope: 8 fixture assets under /Game/LanternWalk
Change set: Rename + Move A04..A08 only
Structure: Features/Garden, Features/Archive, Shared
Shared ownership:
  M_DisplayColor and SM_DisplayBlock use a neutral display role
Feature ownership:
  Blueprint and color instance remain with their feature
Preserved:
  same parent, Tint values, mesh, placements and consumer count
Not included:
  gameplay, packaged build, performance and arbitrary string-based loaders
```

Ba lựa chọn quan trọng:

- **Theo feature ở cấp cao:** giảm số nơi phải tìm khi sửa một khu; không gom mọi Blueprint toàn dự án vào một danh sách.
- **Nguồn nền chung, biến thể riêng:** thay hợp đồng Tint là thay đổi có phạm vi rộng, còn chọn màu Garden thuộc feature đó.
- **Tách dữ liệu đích khỏi bằng chứng đã chạy:** người nhận biết phần nào là thiết kế và phần nào đã được kiểm tra.

Những lý do này vẫn hữu ích khi quy mô tăng. Tên folder đơn lẻ không giữ được ý định thiết kế.

### 8.2. Phiếu kiểm tra chưa chạy và phiếu sau thực hành

Khởi tạo phiếu trung thực trước khi làm:

```json
{
  "case": "LW-ORG-01",
  "engineReference": "5.6",
  "executedEngineVersion": null,
  "executionStatus": "NOT RUN",
  "scopeRoot": "/Game/LanternWalk/",
  "expectedSourceAssets": 8,
  "plannedRenameMoveAssets": 5,
  "expectedPlacedInstances": 4,
  "expectedDestinations": {
    "A04": "/Game/LanternWalk/Shared/Materials/M_DisplayColor",
    "A05": "/Game/LanternWalk/Features/Garden/Materials/MI_GardenLantern_Green",
    "A06": "/Game/LanternWalk/Features/Archive/Materials/MI_ArchiveMarker_Blue",
    "A07": "/Game/LanternWalk/Features/Garden/Actors/BP_GardenLantern",
    "A08": "/Game/LanternWalk/Features/Archive/Actors/BP_ArchiveMarker"
  },
  "unchangedAssetIds": ["A01", "A02", "A03"],
  "expectedConsumers": {
    "L_Garden": ["GardenLantern_A", "GardenLantern_B"],
    "L_Archive": ["ArchiveMarker_A", "ArchiveMarker_B"]
  },
  "baselineReopen": "NOT RUN",
  "destinationPaths": "NOT RUN",
  "gardenReopen": "NOT RUN",
  "archiveReopen": "NOT RUN",
  "redirectorReview": "NOT RUN",
  "result": "NOT RUN"
}
```

Các trường `expectedDestinations`, `unchangedAssetIds` và `expectedConsumers` là đặc tả đầu ra, không phải dữ liệu quan sát đã xác nhận. Khi thực hành, điền phiên bản thật vào `executedEngineVersion`; với mỗi trường kiểm tra, ghi PASS, FAIL hoặc BLOCKED kèm bằng chứng và phần chênh lệch. Không đổi toàn bộ thành PASS chỉ vì tên cuối đã đúng.

Bộ bàn giao gồm phiếu trên, manifest tám nguồn ở 7.1 và năm ánh xạ ở 7.4, cùng ảnh hoặc bản ghi trường tham chiếu sau reopen ở 7.8. Đối chiếu theo các cổng sau trước khi quyết định `result`:

| Cổng | Dữ kiện và thao tác | Đầu ra chấp nhận được |
|---|---|---|
| LW-01 | Đọc tám nguồn trước và sau Rename/Move A04–A08 | Năm đích khớp phiếu; A01–A03 giữ nguyên; không lẫn bản Copy vào nguồn chuẩn |
| LW-02 | Lưu rồi mở lại L_Garden và L_Archive | Mỗi map có đúng hai instance theo danh sách; Blueprint, mesh, MI, parent, Tint và Transform khớp 7.8 |
| LW-03 | Xem redirector của lượt thử và kết quả ghi package | Không còn bước chuyển tiếp chưa giải thích; nếu package bị chặn thì giữ bằng chứng, ghi BLOCKED và không kết luận toàn batch PASS |
| LW-04 | Phát hiện consumer ngoài hai map, asset trùng đích hoặc đường dẫn do chuỗi tạo | Dừng hàng liên quan, mở rộng manifest/phép kiểm có chủ ý trước khi tiếp tục; không ghi đè hoặc xóa nguồn để làm ca “đạt” |

Các cổng là tiêu chí mong đợi; bài không khẳng định đã chạy chúng. Một cổng chưa chạy vẫn là NOT RUN, ngay cả khi phép suy luận từ bảng dữ kiện có vẻ đúng.

Ví dụ một kết luận có giới hạn:

> Garden mở lại đúng; Archive chưa kiểm tra vì map đang có thay đổi của người khác. Đã giữ nguyên checkpoint và ghi danh sách package cần phối hợp. Batch chưa hoàn tất.

Đây là kết luận hữu ích hơn “đã dọn xong folder”, vì người tiếp nhận biết chỗ nào còn phải làm.

### 8.3. Phục hồi theo cả phạm vi thay đổi

Nếu muốn bỏ lượt thử, ưu tiên quay về checkpoint của toàn bộ lượt thử trong bản sao riêng, theo cơ chế đã chuẩn bị. Không tự ghép năm asset đích với hai map từ một thời điểm cũ khác.

Khi một consumer biến mất khỏi bảng kiểm, dừng bổ sung thao tác mới và so manifest với trạng thái hiện tại. Phục hồi dựa trên dữ liệu đã bảo toàn; không đổi tên qua lại nhiều vòng để hy vọng engine tự làm sạch mọi dấu vết.

Đối với dự án thực có nhiều người, quyết định phục hồi cần phối hợp với người sở hữu thay đổi liên quan, tránh ghi đè công việc mới của họ.

## 9. Các trường hợp biên khi quy mô tăng

### 9.1. Tài nguyên nhập ngoài hoặc do plugin cung cấp

Một gói có thể đã có quy ước, plugin content mount và điều kiện cập nhật riêng. Không đưa nó vào batch đổi tên chỉ vì prefix không khớp LanternWalk.

Ghi rõ bên cung cấp, quyền sửa và bản đang dùng. Nội dung wrapper/adapter của dự án có thể đặt theo quy ước dự án, nhưng không tự đổi tên mọi nguồn của nhà cung cấp để làm cây đồng nhất.

Tài liệu Directory Structure phân biệt Content của game, Content của engine và khả năng plugin có nội dung riêng. Cây `/Game/LanternWalk` trong bài chỉ bao phủ phần dự án thử đã chủ động sở hữu. [Nguồn về cấu trúc thư mục](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6).

### 9.2. Đường dẫn được ghi trong chuỗi hoặc dữ liệu ngoài

Một hệ thống tự tạo đường dẫn bằng chuỗi có thể không được chứng minh an toàn chỉ bằng việc mở map. Trước khi chuyển asset thật, hỏi dữ liệu nào chứa đường dẫn, loại tham chiếu nào đang dùng và có phép thử tải phù hợp không.

Ca LanternWalk cố ý không chứa loader tự viết hoặc dữ liệu ngoài. Vì vậy, bài không cam kết Rename/Move tự sửa mọi chuỗi ở mọi nơi. Khi phát hiện dạng đầu vào ngoài phạm vi này, bổ sung nó vào manifest và thiết kế phép kiểm riêng thay vì bỏ qua.

### 9.3. Consumer thứ ba muốn dùng khác hợp đồng

Một feature Festival muốn dùng M_DisplayColor nhưng yêu cầu hiệu ứng theo nhịp, trong khi hai feature cũ chỉ cần màu phẳng. Hãy hỏi:

- Thay đổi đó có giữ nguyên hành vi cũ khi không bật tùy chọn mới không?
- Nguồn chung đang chịu bao nhiêu trách nhiệm?
- Chi phí kiểm tra lại Garden và Archive có chấp nhận được không?
- Tạo nguồn chuyên biệt có làm rõ quyền sở hữu hơn không?

Không có đáp án mặc định “cứ shared là tốt”. Shared là cam kết duy trì cho nhiều nơi dùng.

### 9.4. Chuyển giữa hai project

Move trong ca là đổi chỗ bên trong cùng project. Nếu phải chuyển nguồn sang project khác, dùng quy trình Migrate có xem báo cáo dependency và xung đột tại đích; không coi sao chép một file trên đĩa là tương đương.

Epic mô tả Migrate là sao chép asset cùng dependency sang Content của project đích. Bài không thực hiện migration giữa hai project, cũng không tự chấp nhận ghi đè khi đích có cùng tên. [Nguồn về Migrating Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/migrating-assets-in-unreal-engine?application_version=5.6).

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Hệ quả cần nhận ra | Cách sửa và kiểm tra |
|---|---|---|
| Đặt tên Flat, Flat2, Final cho mọi loại | Khó biết loại và vai trò trong danh sách | Mở đúng asset, kiểm tra type rồi ghi tên đề xuất vào manifest trước khi rename |
| Prefix không khớp loại thật | Người khác mở nhầm công cụ hoặc hiểu sai quan hệ | Sửa quy ước/tên cho đúng loại; không coi rename là chuyển loại |
| Đưa mọi nguồn vào Shared | Bất kỳ sửa nhỏ nào cũng có thể cần phối hợp rộng | Ghi consumer và hợp đồng; giữ nguồn đặc thù trong feature |
| Copy sang folder đích rồi tưởng đã Move | Cây đẹp nhưng consumer vẫn trỏ nguồn cũ, tạo hai nơi sửa | Đọc path trong consumer; không xóa bản cũ để che sự nhầm lẫn |
| Chuyển cả bộ rồi sửa màu ngay | Khi có lỗi không biết do tổ chức hay nội dung | Phục hồi checkpoint thử, tách rename/move khỏi chỉnh graph và tham số |
| Đổi tên file uasset bằng Explorer | Có thể làm đứt quan hệ package/tham chiếu | Dừng thao tác đĩa, quay về bản bảo toàn và thực hiện bằng Editor |
| Xóa redirector vì nhìn như asset dư | Consumer cũ có thể mất đường tới nguồn đích | Khôi phục từ mốc an toàn; dùng quy trình fixup và readback đúng phạm vi |
| Chỉ kiểm tra map đang mở | Map chưa nạp có thể chưa được đối chiếu | Dùng danh sách consumer ban đầu, mở lại cả Garden và Archive |
| Màu đúng nên không đọc đường dẫn | Có thể đang xem một bản Copy hoặc override còn sót | Browse từ trường thật, ghi package và kiểm tra override |
| Gọi không tìm thấy là bị xóa | Search/filter/folder có thể che mục | Đọc breadcrumb và trạng thái bộ nhìn rồi tìm lại, không tạo bản sao ngay |
| Ghi PASS dù package không lưu được | Kết quả chưa bền vững, reopen có thể khác | Ghi BLOCKED, package và thông báo; không vượt quyền hoặc Force Delete |
| Tên có chữ Green nên cứ đổi màu cả parent | Biến thể khác có thể bị tác động ngoài ý muốn | Xác định Tint thuộc MI hay parent; thử trên đúng biến thể và kiểm tra consumer đối chứng |

Muốn khoanh vùng nhanh, bắt đầu bằng một hàng manifest và một consumer đã biết. Không dùng một ảnh chụp cây folder làm thay cho toàn bộ kiểm chứng.

## 11. Bài thực hành

Mỗi bài dưới đây cung cấp đủ dữ kiện riêng, không cần lấy trạng thái đã bị sửa ở bài khác.

### Bài 1. Viết tên và phân nơi sở hữu

Bạn có một dự án MuseumTrail với:

- Một Static Mesh bệ hình lục giác dùng trong Gallery và Lobby.
- Material nền chỉ có tham số Tint, được hai feature cùng chấp thuận.
- Material Instance màu vàng dành riêng cho dấu chỉ đường ở Lobby.
- Blueprint Actor dấu chỉ đường ở Lobby.
- Widget Blueprint danh mục hiện vật chỉ dùng trong Gallery.

Hãy đề xuất tên, đường dẫn và owner role cho năm nguồn. Viết hai điều mà tên hoặc folder không thể tự bảo đảm về quyền sửa và kiểm thử.

### Bài 2. Chọn Move hay bộ nhìn theo tác vụ

Một lượt rà soát cần xem 12 Material Instance của ba feature cùng lúc. Hiện tại mỗi feature có folder Materials riêng; các nguồn đều đang được dùng đúng.

Đề xuất cách tập hợp danh sách mà không đổi đường dẫn. Nêu dữ kiện phải ghi nếu một người báo chỉ nhìn thấy tám mục. Khi nào mới cần đề xuất tổ chức lại folder thật?

### Bài 3. Đọc bản ghi thay đổi bị thiếu bằng chứng

Fixture độc lập có hai map A và B cùng dùng `MI_Status_Green`; MI này có parent `M_StatusColor`.

Người thực hiện nói:

```text
Đã Copy MI_Status_Green sang Shared/Materials.
Đã đổi tên bản mới thành MI_Status_Ready.
Map A nhìn vẫn xanh.
Folder cũ chưa đụng tới.
Kết luận: mọi nơi đã dùng tên mới.
```

Hãy chỉ ra ít nhất bốn lỗ hổng của kết luận. Viết một bản ghi trạng thái trung thực và ba phép kiểm tiếp theo. Không đề xuất xóa bản cũ để ép consumer dùng bản mới.

### Bài 4. Promote hay giữ riêng

Feature Meadow có Material `M_MeadowFlag` dùng màu phẳng và in riêng một biểu tượng của Meadow. Feature Workshop muốn mượn nó nhưng thay biểu tượng và cần quy tắc hiển thị khác.

Một đề xuất là đổi tên ngay thành `M_SharedEverything`, chuyển vào Shared và yêu cầu cả hai team dùng.

Hãy đánh giá đề xuất. Nêu hợp đồng cần tách, một phương án có trách nhiệm rõ hơn và các consumer phải được kiểm tra nếu thay đổi nguồn nền. Không cần tự viết graph hay phát minh yêu cầu kỹ thuật chưa có.

### Bài 5. Kiểm tra batch có blocker

Một batch đã có manifest:

| Asset | Thay đổi | Consumer |
|---|---|---|
| M_PanelColor | Chuyển từ Incoming sang Shared/Materials | MI_HallBlue và MI_DeskAmber |
| MI_HallBlue | Đổi tên thành MI_HallPanel_Blue | BP_HallPanel trong L_Hall |
| MI_DeskAmber | Giữ nguyên | BP_DeskPanel trong L_Desk |

Sau thao tác, L_Hall reopen đúng. Công cụ báo một package của L_Desk không ghi được; redirector ở nguồn cũ vẫn còn. Không có quyền ghi package đó trong lượt thử.

Hãy viết trạng thái của batch, điều có thể và chưa thể khẳng định, dữ liệu phải giữ để phối hợp, và điều kiện để bắt đầu lại việc xác minh. Nêu một cách giữ an toàn thành quả thử mà không vượt quyền.

## 12. Đáp án gợi ý cho Bài thực hành

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1.** Một phương án:

| Nguồn | Tên và đường dẫn sau /Game/MuseumTrail/ | Owner role |
|---|---|---|
| Bệ | Shared/Geometry/SM_DisplayPedestalHex | Người duy trì hình học chung |
| Material nền | Shared/Materials/M_DisplayTint | Người duy trì hợp đồng màu chung |
| MI vàng | Features/Lobby/Materials/MI_LobbySign_Yellow | Người phụ trách Lobby |
| Actor dấu chỉ | Features/Lobby/Actors/BP_LobbySign | Người phụ trách Lobby |
| Danh mục | Features/Gallery/UI/WBP_GalleryCatalog | Người phụ trách Gallery |

Tên khác vẫn đạt nếu type và vai trò rõ, đường dẫn/owner không mâu thuẫn. Folder Shared không tự khóa quyền sửa; tên có prefix đúng không chứng minh nguồn đã được kiểm thử. Hai ràng buộc đó cần quy trình nhóm và bằng chứng riêng.

**Bài 2.** Dùng Collection cho danh sách được chọn hoặc filter/tìm kiếm ở phạm vi bao quát phù hợp. Người báo chỉ thấy tám phải ghi folder gốc, Collection đang xem, chuỗi tìm, filter và danh sách mong đợi. Có thể họ đang tìm trong một feature thay vì cả ba. Chỉ đề xuất đổi folder thật khi quyền sở hữu/trách nhiệm đã khác hoặc chi phí tìm và bàn giao đã được xác nhận, không vì một lượt rà soát tạm thời.

**Bài 3.** Các lỗ hổng: Copy không chứng minh consumer đã chuyển; màu của A không xác nhận path; B chưa reopen; parent của bản mới chưa được ghi; số nguồn tăng nhưng chưa có quyết định nguồn chuẩn; không có manifest hay xử lý phần chuyển tiếp. Trạng thái trung thực là “đã tạo bản sao tên mới, chưa chứng minh consumer chuyển sang nguồn mới”. Ba phép kiểm đầu: đọc MI đang gán trong từng consumer; xác nhận parent của nguồn thực; lưu rồi reopen cả A và B để đối chiếu đường dẫn. Chưa xóa nguồn cũ.

**Bài 4.** Có hai nhu cầu riêng về biểu tượng và hành vi; chưa có bằng chứng cùng một hợp đồng. Cần phân biệt phần hiển thị nền trung tính với dữ liệu/logic đặc thù của mỗi feature. Có thể giữ hai nguồn chuyên biệt hoặc tách một nền nhỏ dùng chung và hai biến thể, sau khi đã xác định phần thật sự chung. Không cần ép chọn một phương án khi dữ kiện chưa đủ. Nếu đổi nguồn nền đang phục vụ Meadow, phải kiểm tra consumer của Meadow; nếu Workshop đã tham chiếu thử thì đưa cả consumer đó vào danh sách. Tên SharedEverything chỉ che việc chưa phân trách nhiệm.

**Bài 5.** Batch còn BLOCKED; mới có bằng chứng L_Hall reopen đúng, chưa đủ cho L_Desk và toàn bộ chuyển đổi tham chiếu. Giữ manifest, checkpoint trước đổi, đường dẫn đích, thông báo lỗi, package không ghi được và tình trạng redirector. Không xóa redirector, gỡ quyền hay chép đè package đang bị chặn. Có thể giữ nguyên bản thử cùng báo cáo và phối hợp với owner của L_Desk. Sau khi được phép ghi hoặc nhận bản hợp lệ để thử, xác nhận không có thay đổi khác chen vào rồi tiếp tục readback/fixup/reopen đúng phạm vi.

</details>

## 13. Câu hỏi tự kiểm tra

1. Prefix `MI_` và tên folder Materials có tự bảo đảm asset thật là Material Instance không?
2. Hai asset có cùng tên lá nhưng khác package path nên được phân biệt trong báo lỗi thế nào?
3. Vì sao MI của một feature không buộc phải nằm cạnh Material parent ở Shared?
4. Khi kiểm tra hai map, vì sao một ảnh đúng màu chưa đủ để chứng minh đổi đường dẫn thành công?
5. Một graph không hiện consumer có đủ để kết luận có thể xóa nguồn không? Cần giới hạn kết luận ra sao?
6. Quy ước feature folder của LanternWalk có phải cơ chế phân quyền hoặc yêu cầu bắt buộc của Unreal không?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Không. Phải xem loại thật trong Editor; tên có thể được đặt sai. Tên là thông tin hỗ trợ người đọc, không biến đổi kiểu tài nguyên.
2. Ghi full package hoặc object path phù hợp, loại thật và consumer liên quan. Chỉ ghi tên lá khiến người nhận không xác định được nguồn.
3. MI thể hiện lựa chọn riêng; parent cung cấp hợp đồng chung. Quan hệ tham chiếu không đòi hỏi cùng folder, nên cách đặt phản ánh quyền sở hữu nội dung.
4. Có thể consumer còn dùng bản cũ, bản Copy cùng màu hoặc instance override. Cần đọc trường tham chiếu và reopen dữ liệu đã lưu.
5. Chưa đủ. Ghi tool, filter, depth và phạm vi đã xem; xem đó là bằng chứng có giới hạn. Không suy mọi loader/dữ liệu ngoài đều đã được bao phủ.
6. Không. Đây là thỏa thuận tổ chức của ca; quyền sửa và tiêu chí nghiệm thu cần quy trình riêng. Engine không tự thực thi owner role chỉ từ tên folder.

</details>

## 14. Checklist nghiệm thu lượt tổ chức

- [ ] Đã ghi quy ước, phần nào tham khảo Epic và phần nào do dự án chọn.
- [ ] Mỗi nguồn trong manifest có loại thật, vai trò, owner và đường dẫn cũ–mới.
- [ ] Tên mô tả nội dung; không dùng final/copy/new để thay cho trạng thái duyệt.
- [ ] Nguồn Shared có consumer và hợp đồng, không chỉ có folder đẹp.
- [ ] Có checkpoint và không lẫn thay đổi graph/màu với rename/move.
- [ ] Chỉ năm nguồn đã chốt được đổi tên/chuyển trong fixture tám nguồn.
- [ ] Đã kiểm tra parent, mesh, material slot và instance override ở consumer thật.
- [ ] Đã lưu và mở lại cả hai map, không chỉ nhìn phiên đang mở.
- [ ] Đã ghi rõ kết quả redirector và mọi package còn bị chặn.
- [ ] Báo cáo phân biệt dữ kiện mong đợi với PASS/FAIL/BLOCKED/NOT RUN thực tế.
- [ ] Không sửa asset engine, không move file uasset ngoài Editor, không Force Delete.
- [ ] Không suy kết quả ca tổ chức thành kiểm thử đóng gói, hiệu năng hoặc phát hành.

## 15. Kết luận

Một quy ước hữu ích làm giảm số câu hỏi phải đoán khi mở dự án: loại nào, nguồn nào, ai chịu trách nhiệm và nơi nào cần kiểm tra lại. Cấu trúc folder chỉ có giá trị khi đi cùng danh tính rõ, manifest thay đổi và bằng chứng các consumer vẫn đúng sau lưu.

Trong LanternWalk, kết quả mong muốn là tám nguồn dễ tìm và năm nguồn chuyển đổi có kiểm soát; hai map cùng dùng nguồn nền nhưng giữ biến thể riêng. Khi quy mô tăng, tiếp tục dùng cùng cách quyết định theo quyền sở hữu và hợp đồng, thay vì mở rộng Shared vô hạn hoặc đổi tên hàng loạt theo cảm giác.

## Tài liệu tham khảo

Tài liệu tham khảo dưới đây là nguồn Epic chính thức, chọn phiên bản 5.6 khi có bộ chọn. Giao diện ở bản khác có thể khác vị trí; xác nhận chức năng trên bản đang dùng trước khi làm dự án thật.

- [Recommended Asset Naming Conventions](https://dev.epicgames.com/documentation/en-us/unreal-engine/recommended-asset-naming-conventions-in-unreal-engine-projects?application_version=5.6): tiền tố và tính chất khuyến nghị.
- [Working with Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-assets-in-unreal-engine?application_version=5.6): đường dẫn, tham chiếu và thao tác trong Editor.
- [Asset Redirectors](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-redirectors-in-unreal-engine?application_version=5.6): cơ chế chuyển tiếp và fixup.
- [Reference Viewer](https://dev.epicgames.com/documentation/en-us/unreal-engine/reference-viewer-in-unreal-engine?application_version=5.6): chiều quan hệ và phạm vi graph.
- [Filters and Collections](https://dev.epicgames.com/documentation/en-us/unreal-engine/filters-and-collections-in-unreal-engine?application_version=5.6): tổ chức bộ nhìn theo công việc.
- [Content Browser Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/content-browser-interface-in-unreal-engine?application_version=5.6): breadcrumb, nguồn và tìm kiếm.
- [Shading Models](https://dev.epicgames.com/documentation/en-us/unreal-engine/shading-models-in-unreal-engine?application_version=5.6): đầu vào màu của Unlit Shading Model.
- [Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6): parent và tham số cho biến thể.
- [Source Control Inside Unreal Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6): trạng thái cộng tác và thao tác asset có phối hợp.
- [Directory Structure](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6): phân biệt nội dung game, engine và plugin.
- [Migrating Assets](https://dev.epicgames.com/documentation/en-us/unreal-engine/migrating-assets-in-unreal-engine?application_version=5.6): quy trình riêng khi chuyển giữa project.
