# Điều khiển màu, độ sáng và hiệu ứng bề mặt từ gameplay

> **Trọng tâm:** biến trạng thái của một phòng trưng bày ảo thành màu vật liệu, mức tự phát sáng nhẹ và dải nhấn bề mặt. **Nguyên tắc cốt lõi:** trạng thái do gameplay quyết định; Material chỉ trình bày trạng thái ấy. Mọi thông báo đều có chữ tương ứng, không bắt người xem suy ra ý nghĩa chỉ từ màu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Material gốc, Material Instance Constant và Material Instance Dynamic khi cần thay đổi bề mặt trong lúc chơi.
2. Thiết kế một giao diện tham số nhỏ, có tên, kiểu, miền giá trị và giá trị mặc định rõ ràng.
3. Tạo đúng một MID cho từng bảng trưng bày, giữ tham chiếu và kiểm tra đúng material slot trước khi ghi.
4. Chuyển yêu cầu của giao diện thành trạng thái hợp lệ, rồi ánh xạ trạng thái sang một bộ tham số bề mặt nhất quán.
5. Nội suy có điểm kết thúc, xử lý lệnh lặp, khởi tạo lỗi và đóng phiên mà không để tác vụ cũ tiếp tục ghi.
6. Xây dựng bộ nghiệm thu phân biệt dữ liệu gameplay, giá trị trong MID và hình ảnh thật sự quan sát được.

## 1. Bối cảnh và giới hạn của bài

Đầu vào cần có là một dự án Unreal Engine dùng được Material Editor, Blueprint Actor và UMG. Bạn nên biết biến tham chiếu đối tượng, Branch, Enum, Struct, Array và cách nối execution pin. Không cần mô hình mua ngoài, texture ngoài, Niagara, C++ hay một hệ thống tương tác khác. Phòng mẫu dùng ba hình hộp phẳng với mặt trước hướng về camera cố định. Giao diện màn hình có nút chọn từng hiện vật và đặt trạng thái mở hoặc chưa mở; không dùng chuyển động nhân vật để kích hoạt.

Bài cung cấp thiết kế triển khai và kịch bản kiểm chứng, không phải kết quả chạy sẵn. Các tên asset, cấu trúc dữ liệu, mã giả và ngưỡng số bên dưới là lựa chọn của bài thực hành. Cần dựng, compile và kiểm tra trên phiên bản Unreal thực tế của dự án trước khi coi là nghiệm thu. Không suy ra tốc độ khung hình, khả năng đóng gói hay chất lượng hiển thị từ việc Blueprint có vẻ đúng trên giấy.

## 2. Bài toán: bảng trạng thái trong bảo tàng ảo

Phòng có ba bảng A, B, C. Mỗi bảng giới thiệu một khu vực hiện vật. Có ba trạng thái trình bày:

| Trạng thái | Chữ trên giao diện | Ý nghĩa | Bề mặt mong muốn |
|---|---|---|---|
| Idle | Có thể xem · chưa chọn | Khu vực đang mở, chưa được chọn | Nền trung tính, dải nhấn yếu |
| Focused | Có thể xem · đang chọn | Khu vực đang mở và là lựa chọn hiện tại | Sắc xanh lam dịu, dải nhấn rõ hơn |
| Unavailable | Tạm chưa mở | Khu vực chưa sẵn sàng | Sắc vàng nâu dịu, không nhấp nháy |

Chỉ có tối đa một bảng được chọn. Chọn một bảng chưa mở phải bị từ chối bằng câu chữ, không âm thầm đổi lựa chọn. Khi bảng đang chọn được đặt thành chưa mở, lựa chọn được xóa. Mở lại bảng không tự chọn lại nó. Đây là quy tắc sản phẩm, không phải hệ quả của màu hay độ sáng.

Ví dụ ban đầu: cả ba khu vực đều mở, chưa chọn gì. Chọn B làm B chuyển êm sang Focused; A và C vẫn Idle. Đặt B thành chưa mở sẽ xóa lựa chọn, đưa B về Unavailable và hiển thị lý do. Người dùng vẫn biết điều gì xảy ra nếu ảnh được xem ở thang xám hoặc nếu chênh lệch màu khó nhận biết.

Hiệu ứng chỉ là một lần chuyển có thời hạn giữa hai bộ giá trị, rồi giữ ổn định. Không có sin theo thời gian, vòng lặp bật/tắt, chớp sáng, nhấp nháy, rung camera hay đổi độ sáng lặp vô hạn. Mức phát sáng là số thiết kế có giới hạn, không phải bảo đảm y tế hoặc chứng nhận độ dễ chịu. Quan sát trong bối cảnh chiếu sáng và màn hình thật vẫn là một phần nghiệm thu.

> **Nguyên tắc:** không đọc màu của MID để quyết định khu vực có mở hay không. Hãy đọc dữ liệu gameplay. Đổi màu không làm thay đổi quyền chọn; lỗi trình bày cũng không được biến thành một trạng thái nghiệp vụ khác.

## 3. Mô hình tinh thần: tài sản chung, bản thể riêng

Material gốc là chương trình mô tả cách bề mặt được tính. Những đầu vào muốn điều khiển cần được công khai thành tham số. Một hằng màu nối thẳng vào Base Color không tự biến thành tham số chỉ vì Blueprint biết tên gần giống nó. Material Instance kế thừa từ cha; các giá trị được công khai là giao diện chỉnh sửa, còn cấu trúc đồ thị vẫn do Material cha quy định. Epic phân biệt MIC dùng các giá trị thiết lập trước và MID có thể đổi qua script khi đang chạy. [Tài liệu Instanced Materials của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6).

Trong bài, cả ba bảng dùng chung tài sản `MI_MuseumStatus_Baseline`. Khi mở phiên, mỗi bảng tạo MID riêng từ tài sản ấy. A ghi vào MID của A; B không được giữ cùng tham chiếu MID ấy. Dùng chung Material cha là đúng, dùng chung một MID cho ba trạng thái độc lập là sai với yêu cầu sản phẩm này.

Đừng tạo MID mới mỗi khi nút được bấm, càng không tạo mỗi Tick. Vòng đời ở đây là một MID cho một bảng trong một phiên mở. Khi đổi trạng thái, chỉ cập nhật tham số của MID đã giữ. Khi đóng, trả slot về tài sản trước đó nếu slot vẫn thuộc quyền quản lý của phiên. Phiên sau tạo MID mới sau khi kiểm tra lại điều kiện khởi tạo.

### 3.1. Ba lớp bằng chứng khác nhau

- **Logic:** `SelectedID = B`, `Available[B] = true` và hàm suy trạng thái cho B trả Focused.
- **Dữ liệu trình bày:** bộ đích cho B chứa đúng màu, emission, độ nhám, dải nhấn; MID trong slot B đọc lại khớp bộ đã gửi.
- **Hình ảnh:** bảng B thật sự có dải nhấn đúng vị trí, chữ vẫn đọc được, độ sáng không gây khó chịu trong cảnh kiểm thử.

Getter của MID chỉ góp phần kiểm tra lớp thứ hai. Nó không chứng minh UV đúng, đồ thị nối đúng cổng, exposure thích hợp hay ảnh đến màn hình đúng như mong muốn. Screenshot đơn lẻ cũng không chứng minh logic chọn không sai ở lệnh tiếp theo. Biên bản nghiệm thu phải ghi nhận từng lớp thay vì gộp thành một dấu “OK”.

## 4. Kiến trúc artifact hoàn chỉnh

Tạo thư mục thực hành riêng, chẳng hạn `/Game/Labs/MuseumStatus/`. Danh sách asset đủ để một người khác dựng lại mà không đoán phần còn thiếu:

| Asset | Loại | Trách nhiệm |
|---|---|---|
| `M_MuseumStatus` | Material | Nhận bốn tham số; tạo nền, dải nhấn và emission |
| `MI_MuseumStatus_Baseline` | Material Instance | Bộ mặc định trung tính, tài sản nguồn cho MID |
| `E_MuseumVisualState` | Enum | Idle, Focused, Unavailable |
| `E_MuseumSession` | Enum | Closed, Initializing, Ready, Blending, Fault |
| `ST_MuseumVisual` | Struct | Tint, Emission, Accent, Roughness |
| `ST_MuseumEntry` | Struct | ID, PanelRef, Available, DisplayName |
| `BP_MuseumStatusPanel` | Actor | Giữ Mesh, MID, material ban đầu; ghi và xác minh tham số |
| `BP_MuseumStatusDirector` | Actor | Chủ trạng thái, nhận lệnh, nội suy đồng bộ ba bảng |
| `WBP_MuseumStatus` | User Widget | Nút lệnh rõ nghĩa và thông báo chữ cho cả ba bảng |
| `BP_MuseumStatusController` | PlayerController | Tạo widget, nối Director, đóng phiên khi kết thúc |
| `L_MuseumStatusLab` | Level | Ba Panel A/B/C, một Director, camera cố định, ánh sáng ổn định |

Đồ thị luồng tổng quát:

```mermaid
flowchart TD
  A[Controller mở phòng] --> B[Director kiểm tra ba bảng]
  B -->|Không hợp lệ| F[Fault và thông báo chữ]
  B -->|Hợp lệ| C[Mỗi bảng tạo MID riêng]
  C --> D[Ghi bộ Idle và đọc lại]
  D -->|Khớp| E[Ready và mở nút]
  D -->|Không khớp| F
  E --> G[Nhận lệnh có ID rõ ràng]
  G --> H[Kiểm tra luật và lệnh lặp]
  H -->|Từ chối hoặc không đổi| E
  H -->|Có thay đổi| I[Commit logic và lập bộ đích]
  I --> J[Nội suy có giới hạn hoặc đặt thẳng]
  J --> K[Kiểm tra slot và đọc lại từng bảng]
  K -->|Đạt ở cuối| E
  K -->|Lỗi| F
  E --> Z[Đóng phiên]
  J --> Z
  F --> Z
  Z --> R[Dừng ghi và trả slot còn sở hữu]
```

Chỉ Director có Tick để điều khiển nội suy. Panel không Tick, Widget không binding đánh giá liên tục trạng thái và không ghi Material. Controller không tự suy ra trạng thái Focused. Sự phân quyền này giúp tìm được nơi duy nhất cần đọc khi thấy một bảng đổi sai.

## 5. Hợp đồng dữ liệu và các bất biến

### 5.1. Cấu trúc Visual và bảng preset

`ST_MuseumVisual` có `Tint` kiểu Linear Color, `Emission`, `Accent`, `Roughness` kiểu Float. Alpha của Tint cố định bằng 1, không dùng làm opacity. Các thành phần RGB, Accent, Roughness nằm trong [0, 1]; Emission trong [0, 0.6]. Các con số sau là điểm bắt đầu có chủ ý cho phòng mẫu, không phải thông số quang học:

| Preset | Tint tuyến tính (R,G,B,A) | Emission | Accent | Roughness |
|---|---|---:|---:|---:|
| Idle | (0.18, 0.22, 0.26, 1) | 0.08 | 0.18 | 0.72 |
| Focused | (0.12, 0.32, 0.55, 1) | 0.30 | 0.75 | 0.58 |
| Unavailable | (0.35, 0.24, 0.10, 1) | 0.04 | 0.28 | 0.82 |

Nhập số vào các kênh Linear Color trong dữ liệu, không chép một mã hex sRGB rồi mặc định đó là cùng giá trị tuyến tính. Không tự đổi bảng preset giữa phiên; thay asset hoặc giá trị mặc định khi Closed và mở một phiên mới. Preset duy nhất ở Director tạo bộ đích cho cả logic hiển thị chữ lẫn Material.

### 5.2. Bất biến phải giữ

1. Director có đúng ba entry với ID A, B, C; không trùng PanelRef và không trùng ID.
2. `SelectedID` chỉ là None, A, B hoặc C. Nếu khác None, entry tương ứng phải đang mở.
3. Thứ tự suy trạng thái: chưa mở trước, đang chọn sau, còn lại Idle.
4. Một Panel chỉ có một MID đang sở hữu, và MID đó phải đang gắn vào slot 0 của Mesh ấy trước mỗi lần ghi.
5. Ba MID không cùng một đối tượng. Cùng cha không có nghĩa cùng bản thể.
6. Ready nghĩa là giá trị cuối đã được đọc lại đúng trên cả ba MID; không đồng nghĩa đã kiểm chứng hình ảnh.
7. Khi Blending, logic mới đã được chấp nhận nhưng bề mặt còn đang đi tới đích. UI phải nói rõ điều đó.
8. Không nhận lệnh thay đổi mới trong Initializing, Blending, Fault hoặc Closed. Không có hàng đợi lệnh ẩn.
9. Close luôn chặn lệnh trước khi thu hồi tham chiếu. Close lặp lại không tạo thêm MID, không phục hồi slot lần thứ hai.
10. Một lỗi giữa chừng không được ghi là thành công toàn nhóm. Các giá trị đã ghi có thể khác nhau, nên phải chuyển Fault và nói chưa xác minh trình bày.

## 6. Dựng Material gốc có giao diện ổn định

### 6.1. Thiết lập bề mặt và hình học

Tạo `M_MuseumStatus` với Material Domain = Surface, Blend Mode = Opaque, Shading Model = Default Lit. Bài này cần Base Color và Roughness nên không chọn Unlit. Metallic nối hằng 0; không nối World Position Offset, Opacity hoặc refraction. Không thay đổi hình dạng của bảng để biểu diễn trạng thái.

Trong Panel dùng một Static Mesh dạng Plane có UV0 trải từ 0 tới 1; chỉ mặt hướng camera là đối tượng nghiệm thu. Kiểm tra hướng pháp tuyến trong viewport. Xoay plane đứng trước camera, thay vì bật Two Sided để che giấu việc dựng ngược. Dùng tỷ lệ giống nhau cho cả ba bảng và khoảng cách đủ để nhìn rõ từng bảng. Nếu thay bằng mesh khác, phải kiểm tra UV và slot lại, không mặc định tên asset bảo đảm chúng giống nhau.

Thêm các parameter có tên chính xác:

| Tên parameter | Loại trong Material | Mặc định | Nơi sử dụng |
|---|---|---|---|
| `StatusTint` | Vector Parameter | Idle.Tint | Màu nhấn và màu emission |
| `EmissionLevel` | Scalar Parameter | 0.08 | Cường độ emission của dải |
| `AccentAmount` | Scalar Parameter | 0.18 | Mức pha sắc nhấn vào nền |
| `SurfaceRoughness` | Scalar Parameter | 0.72 | Roughness |

Tên chính xác là hợp đồng của dự án. Đặt bốn biến Name tương ứng trong Panel; không rải các chuỗi gõ tay tại nhiều event. Tên variable Blueprint `ParamEmission` và giá trị Name `EmissionLevel` là hai thứ khác nhau. Đổi một bên mà quên bên kia có thể để đồ thị vẫn compile nhưng không tạo kết quả mong muốn.

### 6.2. Dải nhấn tĩnh từ UV

Ta cần một dải dọc, không cần texture và không cần Time. Tạo `TextureCoordinate`, lấy kênh R làm U. Dùng hai node If với ngưỡng hằng:

1. `InsideLeft`: A = U, B = 0.08; đầu ra A>B và A==B là 1, A<B là 0.
2. `InsideRight`: A = U, B = 0.16; đầu ra A>B và A==B là 0, A<B là 1.
3. Multiply hai đầu ra để có `BandMask`. Với 0.08 ≤ U < 0.16, mask bằng 1; ngoài dải bằng 0.

Giữ giá trị so sánh bằng nhau của If theo thiết lập phù hợp trong editor và kiểm tra đường biên thực tế. Chính xác một pixel ở biên không mang ý nghĩa gameplay. Không dùng kết quả mask để xác định trạng thái khu vực; mask chỉ quyết định vị trí một chi tiết bề mặt. Đường biên đơn giản là đủ cho bài này, không phải một yêu cầu phải có cạnh mượt ở mọi khoảng cách.

Sau đó nối:

```text
NeutralColor = Constant3Vector(0.12, 0.14, 0.16)
SafeTint = Clamp(StatusTint.rgb, 0, 1)
SafeAccent = Clamp(AccentAmount, 0, 1)
SafeEmission = Clamp(EmissionLevel, 0, 0.6)
SafeRoughness = Clamp(SurfaceRoughness, 0, 1)
BlendWeight = Saturate(0.30 + 0.70 * BandMask * SafeAccent)
Base Color = Lerp(NeutralColor, SafeTint, BlendWeight)
Emissive Color = SafeTint * SafeEmission * BandMask
Roughness = SafeRoughness
Metallic = 0
```

Dùng ComponentMask RGB cho vector để không vô tình đưa alpha vào một phép toán không cần nó. Tạo comment cho từng cụm “mask tĩnh”, “nền”, “emission”, “roughness”. Trong preview, thử Accent bằng 0 và 1: cả hai vẫn phải thấy nền; khác biệt tập trung ở dải. Thử Emission bằng 0: không có phần tự phát sáng nhưng Base Color vẫn tồn tại. Thử màu khác rõ ràng trong editor rồi trả về preset Idle.

Emission là đầu vào bề mặt, không phải một Point Light bí mật. Đừng thêm đèn thật để làm ảnh có vẻ đúng trong khi parameter chưa nối đúng. Việc môi trường có nhận ánh sáng từ bề mặt hay không phụ thuộc thiết lập rendering. Bài chỉ yêu cầu dải trông ổn định trong cảnh đã chọn, không yêu cầu chiếu sáng căn phòng. Epic minh họa dùng màu nhân scalar để điều khiển Emissive Color và phân biệt ngữ cảnh Lit/Unlit. [Hướng dẫn Emissive của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-the-emissive-material-input-in-unreal-engine?application_version=5.6).

### 6.3. Material Instance nền và kiểm tra schema

Tạo `MI_MuseumStatus_Baseline` từ Material vừa tạo. Bật override cả bốn tham số, điền đúng preset Idle và lưu. Gắn MIC này vào slot 0 của cả ba Mesh trong level. Không gắn MID lúc chỉnh level. Không nhập một MIC khác chỉ vì nó có màu gần giống.

Trước khi viết Blueprint, mở lại Material cha và MIC để kiểm tra thủ công: đủ bốn tên, đúng scalar/vector, có dây đi tới đầu ra đang dùng, MIC đúng cha. Ghi kết quả này vào hồ sơ bài thực hành. Getter có giá trị 0 không phân biệt chắc chắn một tham số hợp lệ đang bằng 0 với một đường truy cập sai, vì vậy không dùng một lần đọc mặc định làm chứng nhận schema. Bài chọn schema đơn giản không có Material Layer; nếu dự án dùng layer, cần hợp đồng truy cập khác thay vì áp dụng tên thường một cách máy móc.

## 7. Panel: lấy quyền ghi và không làm rò trạng thái

### 7.1. Biến và các hàm công khai

`BP_MuseumStatusPanel` có Root và một StaticMeshComponent tên `StatusMesh`. Tắt Tick của Actor này. Các biến riêng:

- `MID`: Material Instance Dynamic reference, ban đầu None.
- `OriginalMaterial`: Material Interface reference, ban đầu None.
- `OwnsSlot`: Boolean, ban đầu false.
- `LastApplied`: ST_MuseumVisual; chỉ có ý nghĩa khi `HasApplied` là true.
- `HasApplied`: Boolean, ban đầu false.
- `ParamTint`, `ParamEmission`, `ParamAccent`, `ParamRoughness`: Name chứa bốn tên chính xác ở trên.
- `LastPanelIssue`: String dùng cho chẩn đoán, không hiển thị dữ liệu nội bộ không cần thiết cho khách tham quan.

Panel công khai `Acquire(Baseline)`, `CanWrite()`, `WriteVisual(Value)`, `VerifyVisual(Expected)` và `Release()`. Đây là các hàm tự tạo của bài, không phải node Unreal có sẵn. Các hàm trả Boolean và chuỗi lý do do ta định nghĩa. Không đặt latent node, Delay hay async task trong những hàm này.

### 7.2. Acquire một lần trong phiên

Trong `Acquire`, nối execution theo thứ tự:

1. Nếu OwnsSlot hoặc MID còn hợp lệ, trả false với `ALREADY_ACQUIRED`. Không tự thay MID đang dùng.
2. Kiểm tra StatusMesh hợp lệ, Baseline hợp lệ và `Get Num Materials > 0`. Nếu sai, trả false trước khi ghi.
3. Đọc `Get Material` ở Element Index = 0, yêu cầu khác None và đúng bằng Baseline của phòng mẫu. Lưu tham chiếu ấy vào OriginalMaterial.
4. Kéo từ StatusMesh để gọi **Create Dynamic Material Instance của component**, Element Index = 0, Source Material = Baseline. Giữ Return Value vào MID.
5. MID phải hợp lệ. Đọc lại Get Material(0) và so sánh **tham chiếu đối tượng** với MID. Chỉ khi bằng nhau mới đặt OwnsSlot = true.
6. HasApplied vẫn false cho tới khi bộ đầu tiên được ghi và xác minh. Trả true nếu đã sở hữu đúng slot.

Không nhầm node trên với một hàm tạo MID độc lập không nhận Mesh làm Target. Nếu dùng tuyến độc lập, việc tạo và gắn slot là hai bước riêng; bài cố ý không trộn hai tuyến đó. API của component nhận ElementIndex và SourceMaterial; Epic nêu trường hợp index không hợp lệ trả null và giữ material không đổi. Vì vậy một dây execution chạy qua node chưa đủ để xác nhận khởi tạo. [CreateDynamicMaterialInstance của UPrimitiveComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/CreateDynamicMaterialInstance?application_version=5.5).

Nếu bước 4 tạo được đối tượng nhưng bước 5 không xác nhận quyền sở hữu, báo lỗi và không tiếp tục ghi. Director sẽ đóng khởi tạo. Release chỉ phục hồi khi slot thật sự vẫn trỏ tới MID của mình; không được thay một material khác xuất hiện trong lúc xử lý lỗi.

### 7.3. CanWrite và kiểm tra giá trị

`CanWrite` trả true khi OwnsSlot, MID, StatusMesh và OriginalMaterial hợp lệ, số slot vẫn chứa slot 0, và Get Material(0) bằng MID. Việc kiểm tra lại trước mỗi lượt ghi có mục đích phát hiện một hệ thống khác đã thay slot. Không tự giành lại slot bằng Set Material trong Tick.

Tạo helper `IsVisualInRange`. Kiểm tra mọi thành phần bằng các phép so sánh trong miền đã định nghĩa, gồm alpha = 1 trong sai số nhỏ. Ví dụ scalar hợp lệ khi đồng thời `Value >= Min` và `Value <= Max`. Không viết kiểu “nếu Value < Min thì lỗi, nếu Value > Max thì lỗi, còn lại hợp lệ”, vì một giá trị không phải số có thể không đi vào hai nhánh loại ấy. Trong artifact không có nguồn nhập float từ người dùng; preset và nội suy vẫn phải đi qua helper để phát hiện lỗi nối dây.

Không âm thầm clamp dữ liệu gameplay bị sai rồi báo thành công. Material có clamp phòng vệ ở đầu cuối, nhưng kiểm tra Blueprint vẫn trả lỗi cho bộ ngoài miền. Nếu helper thất bại, LastApplied không đổi. Việc một số bị giới hạn ở shader không có nghĩa hợp đồng đầu vào đã đúng.

### 7.4. WriteVisual và VerifyVisual

`WriteVisual` trước hết gọi CanWrite và IsVisualInRange. Nếu một điều kiện false, trả false và không gọi setter. Khi hợp lệ, gọi lần lượt trên chính MID:

```text
Set Vector Parameter Value(ParamTint, Value.Tint)
Set Scalar Parameter Value(ParamEmission, Value.Emission)
Set Scalar Parameter Value(ParamAccent, Value.Accent)
Set Scalar Parameter Value(ParamRoughness, Value.Roughness)
VerifyVisual(Value)
```

Không lấy node setter của Material Parameter Collection và không gọi setter trên Material cha. `SetScalarParameterValue` của MID trả void, không cung cấp Boolean thành công; `SetVectorParameterValue` dùng FLinearColor cũng là thao tác ghi trên MID. Giá trị Boolean trong hàm WriteVisual là kết luận của các kiểm tra do bài dựng thêm, không phải một chân Return Value có sẵn của setter. [API scalar của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Materials/UMaterialInstanceDynamic/SetScalarParameterValue?application_version=5.5), [API vector của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Materials/UMaterialInstanceDynamic/SetVectorParameterValue/1?application_version=5.5).

`VerifyVisual` gọi lại CanWrite, dùng Get Scalar Parameter Value và Get Vector Parameter Value trên MID, so sánh từng scalar và từng kênh với Expected trong sai số tuyệt đối 0.001. Không dùng == tuyệt đối cho float. Nếu tất cả khớp, đặt LastApplied = Expected, HasApplied = true và trả true. Nếu không, trả false với tên tham số không khớp. API MID liệt kê các getter scalar/vector dùng để đọc giá trị hiện tại; nó không biến kiểm tra giá trị thành kiểm tra hình ảnh. [Danh mục UMaterialInstanceDynamic của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Materials/UMaterialInstanceDynamic?application_version=5.5).

Khởi tạo và thử nghiệm schema có thể dùng một bộ probe nằm trong miền, chẳng hạn Tint = (0.23, 0.31, 0.41, 1), Emission = 0.17, Accent = 0.43, Roughness = 0.67. Ghi và đọc lại, rồi ghi Idle trước khi mở UI. Probe không phải chứng minh tuyệt đối tên tham số tồn tại trong đồ thị; kiểm tra graph ở mục 6 vẫn bắt buộc. Nếu thử quan sát probe, làm thủ công trong chế độ kiểm thử, không chạy một vòng đổi màu khi khách mở phòng.

### 7.5. Release không ghi đè chủ sở hữu khác

`Release` đặt HasApplied = false, sau đó kiểm tra StatusMesh và MID. Nếu OwnsSlot và Get Material(0) vẫn đúng MID, gọi Set Material(0, OriginalMaterial). Nếu slot đã khác MID, chỉ ghi chẩn đoán `SLOT_CHANGED_EXTERNALLY`; không phục hồi đè lên người khác. Cuối cùng xóa MID, OriginalMaterial và OwnsSlot. Gọi Release khi chưa Acquire hoặc sau một Release trước đó phải không làm gì nguy hiểm.

## 8. Director: logic trước, bộ tham số sau

### 8.1. Biến cần có

Trong `BP_MuseumStatusDirector`, tạo các biến cấu hình Instance Editable:

- `Entries`: Array của ST_MuseumEntry, đúng ba dòng A, B, C với PanelRef được gán từ level và DisplayName dễ đọc.
- `Baseline`: Material Interface, trỏ tới MIC đã tạo.
- `ReducedMotion`: Boolean, mặc định true cho lần dựng đầu tiên. False mới bật chuyển tiếp ngắn.
- `TransitionDuration`: Float = 0.40 giây, chỉ chấp nhận miền [0.10, 2.00] nếu ReducedMotion là false.

Các biến phiên riêng gồm `Session`, `SelectedID`, `RunEntries`, `AcceptedRevision`, `AppliedRevision`, `FromVisuals`, `TargetVisuals`, `CurrentVisuals`, `Elapsed`, `LastResultText`, `HasVerifiedVisuals`, `WidgetRef`. Các mảng visual có đúng ba phần tử, cùng thứ tự với RunEntries. Không sắp xếp một mảng riêng sau khi khởi tạo. Trong Blueprint, khi sửa field của một struct lấy từ Array, nhớ ghi struct đã sửa trở lại bằng Set Array Elem; sửa một bản sao không nhất thiết sửa được phần tử gốc.

Director có thể Tick nhưng Start with Tick Enabled = false. Chỉ bật Tick khi thật sự vào Blending và tắt khi kết thúc, lỗi hoặc Close. Không cần tick group đặc biệt vì không có dữ liệu vật lý cần đồng bộ trong bài. Epic mô tả cơ chế Tick và khả năng bật/tắt riêng cho Actor; lựa chọn chỉ Tick trong chuyển tiếp là thiết kế của artifact này. [Actor Ticking của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6).

### 8.2. OpenSession phải thành công trọn khâu khởi tạo

`OpenSession(InWidget)` chỉ chấp nhận Session = Closed. Đặt Initializing, tắt nút và báo “Đang chuẩn bị bảng trạng thái”. Sao chép cấu hình Entries sang RunEntries, đặt SelectedID = None, Available của cả ba dòng = true, hai revision = 0 và HasVerifiedVisuals = false cho phiên lab mới. Cấu hình gốc không bị dùng như kho dữ liệu thay đổi khi chơi.

Kiểm tra trước khi Acquire: đủ ba dòng; ID chính xác A/B/C, không trùng; DisplayName không rỗng; PanelRef hợp lệ và đôi một khác nhau; Baseline và WidgetRef hợp lệ; ba Panel chưa OwnsSlot; các preset đúng miền; duration hợp lệ nếu dùng nội suy. Cấu hình sai phải dẫn tới Fault trước khi mở nút. Một array có ba phần tử nhưng hai phần tử đều trỏ vào bảng A vẫn là lỗi.

Sau đó làm tuần tự trên ba Panel: Acquire, kiểm tra MID đôi một khác nhau, WriteVisual(probe), rồi WriteVisual(Idle). Probe là kiểm tra dữ liệu trong bước khởi tạo chứ không phải một hoạt ảnh. Nếu muốn tránh probe xuất hiện ở cảnh, khởi tạo khi Widget đang che vùng phòng hoặc khi camera chưa được đưa vào góc xem. Không hứa các lệnh cùng một frame tạo thành một giao dịch hình ảnh không thể nhìn thấy; cách bố trí camera/UI là phần dựng lab.

Khi cả ba đã đọc lại Idle đúng, đặt CurrentVisuals thành ba bộ Idle, HasVerifiedVisuals = true, AcceptedRevision = AppliedRevision = 0, Session = Ready. Gửi view đầu tiên rồi mở nút. Nếu một bước thất bại, tắt Tick, gọi Release cho cả ba Panel đã Acquire, đặt HasVerifiedVisuals = false, Session = Fault. Giao diện báo khởi tạo chưa hoàn thành và chỉ cho đóng phiên. Không tiếp tục với hai bảng đúng và một bảng sai.

### 8.3. Hàm thuần suy ra trạng thái

Tạo `ResolveState(Entry, InSelectedID)` dưới dạng hàm không ghi dữ liệu:

```text
if Entry.Available == false:
    return Unavailable
if Entry.ID == InSelectedID:
    return Focused
return Idle
```

`PresetFor(State)` trả về một ST_MuseumVisual trong bảng mục 5. Không đưa việc so sánh tên màu, độ sáng đọc từ MID hoặc chuỗi chữ đã dịch vào hàm ResolveState. DisplayName phục vụ người đọc; ID phục vụ định danh. Hai bảng có thể có tên hiển thị giống nhau mà vẫn cần ID khác nhau, dù phòng mẫu chọn tên khác để dễ quan sát.

### 8.4. Ba loại lệnh, không có toggle mơ hồ

Director cung cấp `RequestSelect(ID)`, `RequestClearSelection()` và `RequestSetAvailable(ID, NewAvailable)`. Nút “Đặt chưa mở B” luôn gửi false cho B, không gửi một lệnh đảo trạng thái phụ thuộc dữ liệu widget đang giữ. Mỗi lệnh bắt đầu bằng cùng một cổng:

1. Session phải Ready; WidgetRef và các Panel cần dùng phải hợp lệ.
2. Với lệnh có ID, ID phải có đúng một entry trong RunEntries.
3. Cả ba Panel phải CanWrite, HasVerifiedVisuals phải true.
4. Tạo bản sao CandidateEntries và CandidateSelected, chỉ sửa bản sao khi kiểm tra luật.
5. Nếu bị từ chối, không đổi logic, revision, đích hay MID. Chỉ cập nhật LastResultText phù hợp.

Quy tắc reducer của Candidate:

```text
Select(ID):
    if Available[ID] == false: reject UNAVAILABLE
    else CandidateSelected = ID
ClearSelection:
    CandidateSelected = None
SetAvailable(ID, NewAvailable):
    CandidateAvailable[ID] = NewAvailable
    if NewAvailable == false and CandidateSelected == ID:
        CandidateSelected = None
```

Nếu Candidate bằng dữ liệu hiện tại về cả lựa chọn và ba cờ Available, kết quả là `NO_CHANGE`. Không tăng AcceptedRevision, không khởi động lại chuyển tiếp, không gọi setter. Tuy nhiên cổng CanWrite vẫn chạy trước kết luận NO_CHANGE: một lệnh lặp không được che giấu việc slot vừa bị đổi ngoài hệ thống. Bấm lại “chọn A” trong Ready khi A đã chọn là NO_CHANGE. Bấm nó khi đang Blending là BUSY, vì artifact không nhận lệnh thay đổi trong chuyển tiếp.

Với Candidate hợp lệ và có thay đổi, tạo sẵn ba TargetVisuals bằng ResolveState và PresetFor; kiểm tra mọi bộ đều đúng miền. Không vừa suy trạng thái vừa ghi Material trong cùng vòng lặp. Nếu bước tạo bộ đích sai, không commit logic. Tới đây mới có thể bắt đầu một thay đổi được chấp nhận.

### 8.5. Điểm commit và sự trung thực khi trình bày lỗi

Điểm commit của lệnh là lúc gán CandidateEntries và CandidateSelected vào dữ liệu phiên, tăng AcceptedRevision đúng một, lưu FromVisuals = CurrentVisuals và lưu ba bộ đích. Từ thời điểm này, UI hiển thị trạng thái logic mới kèm dòng “Đang chuyển tiếp bề mặt, chưa xác minh hoàn tất”. Chữ của từng bảng không đợi màu đổi xong mới cập nhật.

Nếu ReducedMotion = true, đặt Session = Blending tạm thời để khóa tái nhập, gọi ApplyGroup với ba bộ đích, sau đó Complete nếu thành công. Không bật Tick trong tuyến đặt thẳng. Nếu false, đặt Elapsed = 0, Session = Blending, bật Tick. Cả hai tuyến có chung Complete và Fault; không viết hai bộ luật gameplay khác nhau.

Không thể bảo đảm bốn setter trên ba MID là một giao dịch nguyên tử. Nếu ghi A thành công mà ghi B thất bại, A có thể đã đổi trong khi C chưa được ghi. Artifact không cố giả vờ rollback hoàn hảo. Nó dừng tác vụ, giữ logic đã chấp nhận để chẩn đoán, đặt Session = Fault, giữ AppliedRevision ở lần hoàn tất trước và báo “Trạng thái đã nhận, bề mặt chưa được xác minh đồng bộ”. Người dùng chỉ có thể đóng phiên. Muốn thử lại phải đóng rồi mở phiên mới.

Đây là lựa chọn cố ý: lỗi presentation không sửa lén logic thành giá trị khác, nhưng cũng không được trình bày như một hoàn tất thành công. Trong một sản phẩm lớn hơn có thể chọn chính sách phục hồi khác; nếu đổi chính sách, cần viết lại cả trạng thái, thông báo và nghiệm thu tương ứng.

`EnterFault(Reason)` là hàm chung: tắt Tick, đặt Session=Fault, giữ dữ liệu logic và hai revision hiện có, đặt HasVerifiedVisuals=false, ghi lý do rồi RefreshView với các nút thay đổi bị khóa. Không gọi Complete hoặc tự phục hồi slot. Lỗi cấu hình trong OpenSession còn phải Release các Panel đã lấy như mục 8.2. Tại cổng Request, lỗi luật/ID/BUSY chỉ từ chối; riêng mất quyền slot hoặc thiếu bộ đã xác minh phải EnterFault. Complete cũng đi vào EnterFault nếu lần xác minh cuối thất bại. Mọi kết quả lệnh, kể cả NO_CHANGE và từ chối, đều gửi lại view để chữ phản ánh kết quả thật.

## 9. Nội suy có điểm dừng, không tạo vòng lặp hiệu ứng

### 9.1. Hàm ApplyGroup

`ApplyGroup(Values)` yêu cầu array dài ba, các bộ đúng miền và cả ba Panel CanWrite trước khi gọi setter đầu tiên. Chạy WriteVisual theo thứ tự A, B, C; nếu bất kỳ hàm nào false, ngừng vòng và trả false kèm ID. Chỉ sau khi cả ba hàm true mới gán CurrentVisuals = Values. Panel có thể đã cập nhật LastApplied riêng trước một lỗi ở bảng sau; CurrentVisuals của Director chỉ đại diện lần ghi đồng bộ đã xác minh gần nhất.

Không dùng ForEachLoop không ngắt nhưng vẫn gọi setter cho các phần tử còn lại sau khi có cờ lỗi. Có thể dùng ForEachLoopWithBreak và nhánh SuccessFlag, hoặc viết ba lời gọi nối tuần tự vì số bảng cố định. Dù chọn cách nào, đường Completed phải kiểm tra cờ toàn nhóm, không được hiểu Completed của vòng lặp là mọi lần ghi đều thành công.

### 9.2. Tick chỉ tiến tới bộ đích đã chốt

Tick của Director có cổng Session == Blending và ReducedMotion == false. Nếu không đúng, tắt Tick và không ghi. Không đọc nút hiện đang hover để thay bộ đích. Không dùng một Lerp mà A lấy từ giá trị vừa Lerp ở frame trước; cách ấy có thể tiến gần đích mãi thay vì hoàn tất theo thời lượng đã định.

Mã giả chuyển tiếp, với Delta là Delta Seconds của Tick:

```text
if Session != Blending or ReducedMotion:
    DisableTick; return
if not (Delta >= 0 and Delta <= 60):
    EnterFault("INVALID_DELTA"); return
if not (TransitionDuration >= 0.10 and TransitionDuration <= 2.00):
    EnterFault("INVALID_DURATION"); return
Elapsed = Min(Elapsed + Delta, TransitionDuration)
t = Clamp(Elapsed / TransitionDuration, 0, 1)
w = t * t * (3 - 2 * t)
for each index 0..2:
    V[index].Tint = Lerp(FromVisuals[index].Tint, TargetVisuals[index].Tint, w)
    V[index].Emission = Lerp(FromVisuals[index].Emission, TargetVisuals[index].Emission, w)
    V[index].Accent = Lerp(FromVisuals[index].Accent, TargetVisuals[index].Accent, w)
    V[index].Roughness = Lerp(FromVisuals[index].Roughness, TargetVisuals[index].Roughness, w)
if t >= 1:
    V = TargetVisuals
if ApplyGroup(V) == false:
    EnterFault("GROUP_WRITE_UNCONFIRMED"); return
if t >= 1:
    CompleteTransition()
```

Mốc 60 ở đây chỉ là hàng rào dữ liệu cho bài lab, không phải một đánh giá hiệu năng. Delta hợp lệ lớn hơn duration sẽ đưa thẳng tới đích; không chạy bù hàng trăm bước. Delta = 0 giữ bộ hiện tại. Thời lượng dựa trên Delta của game, không phải lời hứa 0.40 giây đồng hồ trong mọi điều kiện pause hoặc thay đổi tốc độ thời gian. Lab không hỗ trợ điều khiển time dilation, pause tùy biến hoặc replay.

Hàm trọng số `w = t²(3 − 2t)` đi từ 0 tới 1 khi t nằm trong [0,1]. Nó không vượt quá hai đầu, nên các bộ hợp lệ tạo ra bộ trung gian trong miền. Vẫn gọi IsVisualInRange để phát hiện lỗi triển khai. Tint được nội suy theo Linear Color, giữ alpha = 1; không nội suy tên trạng thái hoặc biến Available. Bảng đang không đổi giữa From và Target có thể nhận cùng bộ giá trị trong chuyển tiếp, nhưng không có mục đích làm nó nhấp nháy.

`CompleteTransition` kiểm tra lại Session và xác minh ba bộ đích, đặt CurrentVisuals = TargetVisuals, AppliedRevision = AcceptedRevision, Session = Ready, tắt Tick. UI đổi dòng chuyển tiếp thành “Giá trị bề mặt đã đối chiếu; kiểm tra hình ảnh theo bài test”. Không ghi “render đã đúng” chỉ từ getter. Cuối cùng mới mở lại các nút lệnh hợp lệ.

### 9.3. Vì sao chọn khóa lệnh thay vì chen ngang

Một giao diện sản phẩm khác có thể cho đổi lựa chọn liên tục và retarget từ bộ hiện tại. Bài này cố ý không làm vậy: trong tối đa một chuyển tiếp, các nút thay đổi bị khóa và Director vẫn kiểm tra BUSY nếu sự kiện cũ đến muộn. Không có queue, không giữ “lệnh cuối” để chạy sau, không tự gọi lại nút. Người dùng nhận một phản hồi rõ và có thể chọn tiếp khi Ready.

## 10. Nối giao diện và vòng đời phòng mẫu

### 10.1. Dựng level và gán tham chiếu

Đặt ba BP_MuseumStatusPanel trong `L_MuseumStatusLab`, đổi tên instance thành Panel_A, Panel_B, Panel_C. Trên mỗi StatusMesh chọn plane, gán MIC vào slot 0, xoay mặt trước về cùng một góc camera. Thêm ba nhãn tên tĩnh A/B/C bằng bố trí giao diện hoặc vật thể chữ độc lập; không vẽ chữ bằng chính màu Material cần kiểm tra. Dùng ánh sáng ổn định, không có chu kỳ ngày đêm hoặc hiệu ứng tự động đổi sáng trong lab.

Đặt một Director, gán Entries theo thứ tự A/B/C và Baseline. Không để Panel tự đăng ký bằng thứ tự tìm Actor trong world; thứ tự tìm không phải ID. Camera cố định chỉ cần nhìn đủ ba bảng, có nền tương phản để thấy viền plane. Cấu hình GameMode của level dùng BP_MuseumStatusController. Không cần thêm quyền điều khiển camera hoặc di chuyển cho người dùng trong bài này.

Controller có biến DirectorRef và WidgetRef. Tại BeginPlay, tìm các Actor thuộc lớp Director đúng một lần, yêu cầu kết quả đúng một phần tử. Nếu không, hiển thị một thông báo cấu hình tối thiểu và không gọi OpenSession. Khi hợp lệ, giữ DirectorRef, tạo WBP_MuseumStatus với Owning Player là chính Controller, gán DirectorRef cho widget, Add To Viewport, bật con trỏ và chế độ nhập UI phù hợp. Chọn camera phòng mẫu làm view target theo cấu hình level, rồi gọi OpenSession(WidgetRef). Đừng đặt logic khởi tạo phân tán ở cả Construction Script, Widget Construct và BeginPlay của ba Panel.

### 10.2. Widget là nơi gửi ý định, không giữ bản sao có quyền quyết định

Widget có ba hàng, mỗi hàng gồm tên khu vực, TextBlock trạng thái, nút Chọn, nút Đặt mở, nút Đặt chưa mở. Ngoài ra có nút Bỏ chọn, nút Đóng phòng mẫu và một TextBlock thông báo chung. Mỗi nút gọi đúng hàm Request và ID cố định của hàng ấy. Không suy ID bằng cách cắt chuỗi DisplayName.

Director tạo một view dữ liệu gồm Session, SelectedID, ba trạng thái đã suy, AcceptedRevision, AppliedRevision và LastResultText. Tạo hàm `RefreshView(View)` trong Widget, đặt trực tiếp Text cho từng TextBlock. Nếu View.Session không phải Ready, vô hiệu hóa các nút đổi trạng thái; nút đóng vẫn dùng được. Nếu Ready, có thể vô hiệu hóa nút Chọn của hàng chưa mở, nhưng RequestSelect vẫn kiểm tra lại để sự kiện đến muộn không vượt luật.

Hiển thị trạng thái toàn phòng bằng chữ rõ:

- Ready: “Sẵn sàng nhận lựa chọn”. Một dòng nhỏ phân biệt kiểm tra giá trị và kiểm tra hình ảnh.
- Blending: “Đang chuyển bề mặt; thao tác tiếp sẽ mở lại khi hoàn tất”.
- Fault sau commit: “Đã nhận thay đổi, chưa xác minh bề mặt đồng bộ. Hãy đóng phòng mẫu”.
- Fault lúc mở: “Không mở được bảng trạng thái. Chưa nhận thao tác chọn”.
- Closed: “Phòng mẫu đã đóng”. Không để chữ “đang chọn” cũ như thể phiên còn hoạt động.

Cho phép thao tác bàn phím qua thứ tự focus nhất quán A → B → C → Bỏ chọn → Đóng. Không dùng hover làm trigger đổi trạng thái. Dùng chữ đủ rõ và kiểm tra ở độ phân giải mục tiêu; màu chỉ bổ sung. ReducedMotion được chọn trước khi mở phiên, không phải một nút gây đổi luật giữa chuyển tiếp. Chế độ này đặt thẳng bộ đích, không tạo một hiệu ứng mờ khác thay thế.

### 10.3. Close và EndPlay

Tạo `CloseSession` trong Director với thứ tự bắt buộc:

1. Đặt Session = Closed ngay để mọi Request tới sau bị từ chối; tắt Tick và xóa cờ chuyển tiếp.
2. Gửi view đóng tới Widget còn hợp lệ, vô hiệu hóa nút, bỏ lựa chọn đang hiển thị như một trạng thái phiên hoạt động.
3. Gọi Release trên từng Panel hợp lệ. Không dereference Actor đã hết hiệu lực chỉ vì nó có trong RunEntries.
4. Xóa các mảng From/Target/Current, đặt HasVerifiedVisuals = false, SelectedID = None, xóa WidgetRef.
5. Controller gỡ widget khỏi viewport, xóa các tham chiếu giữ cho phiên này. Nếu còn một menu ngoài lab, việc quay lại menu do Controller xử lý theo thiết kế của dự án.

Controller EndPlay và Director EndPlay đều đi qua cùng đường đóng có tính lặp an toàn. Panel EndPlay gọi Release để bỏ quyền ghi của riêng nó; khi Actor đang bị loại khỏi world, kiểm tra IsValid trước mọi truy cập component. Không dùng EndPlay để tạo MID mới hoặc thử mở lại phòng. Nếu Panel biến mất giữa chuyển tiếp, lần CanWrite kế tiếp làm Director vào Fault; không tự lấy một Actor khác làm vật thay thế.

Nút đóng giữa Blending phải dừng việc ghi trước khi trả material về baseline. Không có timer hoặc latent action trong thiết kế này nên không cần “chờ hoạt ảnh xong”. Nếu sau này thêm chúng, Close phải hủy phần do phiên sở hữu và mọi callback vẫn phải kiểm tra phiên còn mở. Một đường đóng thiếu kiểm tra quyền sở hữu slot là rủi ro ghi đè một thay đổi độc lập, không chỉ là lỗi màu.

## Sản phẩm mẫu

### Kịch bản hoàn chỉnh: bàn giao bảng trạng thái bảo tàng

Đầu vào của ca mẫu là `L_MuseumStatusLab` với đúng ba Plane A/B/C, MIC nền ở slot 0, một Director và widget đã nối như mục 4–10. Cả ba khu vực mở, chưa chọn; dùng ReducedMotion=true cho lượt đầu để tách logic khỏi nội suy. Đầu ra bàn giao gồm bộ asset ở mục 4, hợp đồng tham số ở mục 5–6, các đường Acquire/Request/Complete/Close ở mục 7–10 và biên bản đối chiếu dưới đây. Đây là đặc tả để dựng và chạy kiểm chứng, không phải báo cáo đã chạy Unreal.

| Chặng | Đầu vào hoặc lệnh | Trạng thái và đầu ra phải ghi nhận |
|---|---|---|
| Mở | OpenSession với cấu hình hợp lệ | Ready, Selected=None, A/B/C đều Idle, revision 0/0; ba MID khác nhau và từng slot trỏ đúng MID |
| Chọn | RequestSelect(B) khi Ready | Logic chọn B, chữ B là “Có thể xem · đang chọn”; sau Complete, B nhận bộ Focused và revision 1/1; A/C giữ Idle |
| Đổi khả dụng | RequestSetAvailable(B, false) sau khi hoàn tất chọn | Selected=None, B Unavailable với Emission=0.04, Accent=0.28, Roughness=0.82; chữ “Tạm chưa mở”; revision 2/2 khi hoàn tất |
| Từ chối | RequestSelect(B) khi B chưa mở | REJECTED/UNAVAILABLE, giữ revision 2/2 và bộ tham số trước lệnh; UI giải thích lý do, không tự chọn bảng khác |
| Mở lại | RequestSetAvailable(B, true) | B về Idle nhưng vẫn Selected=None; sau Complete revision 3/3, không khôi phục lựa chọn cũ |
| Đóng | CloseSession rồi CloseSession lần nữa | Closed, Tick tắt, nút thay đổi khóa; slot còn sở hữu trở về material ban đầu; lần đóng thứ hai không ghi thêm |

Với ReducedMotion=false, giữ nguyên các lệnh và kết quả cuối, nhưng ở mỗi thay đổi được chấp nhận phải có chặng Blending: chữ phản ánh logic mới, AppliedRevision còn ở lần hoàn tất trước, và bộ tham số đi hữu hạn tới Target trong duration đã định. Khi ổn định, emission giữ nguyên; không thêm dao động, chớp sáng hay âm báo để thay cho chữ.

**Ba lý do thiết kế cần bảo vệ khi bàn giao:**

1. **Tách reducer khỏi Material:** ca “B chưa mở” phải bị từ chối ngay cả khi MID đang giữ màu cũ hoặc graph hiển thị sai. Vì vậy dữ liệu gameplay là nguồn quyết định, còn lỗi bề mặt được báo riêng.
2. **Một MID cho mỗi Panel, một schema chung:** dùng chung cha giữ giao diện tham số nhất quán, còn identity MID riêng tránh lệnh chọn B đổi A/C. Tạo thêm Material gốc không giải quyết đúng lỗi chia sẻ tham chiếu.
3. **Revision và quyền sở hữu có vòng đời:** chỉ nâng AppliedRevision khi cả nhóm được xác minh; chỉ trả slot nếu nó còn trỏ tới MID của phiên. Cặp quy tắc này tránh vừa báo hoàn tất giả vừa ghi đè tài sản do nơi khác quản lý.

**Nhánh ngoại lệ của cùng ca:** sau khi B hoàn tất chọn ở revision 1/1, một công cụ thử nghiệm thay slot B bằng material X. Lệnh đặt B chưa mở tiếp theo phải phát hiện mất quyền tại cổng CanWrite và vào Fault trước commit; AcceptedRevision/AppliedRevision vẫn 1/1, Selected vẫn B, UI chỉ cho đóng. Khi đóng, A/C được phục hồi nếu còn sở hữu; B giữ X. Nếu lỗi phát sinh sau commit thay vì tại cổng, áp dụng chính sách mục 8.5: giữ logic đã nhận, không nâng AppliedRevision và không hứa rollback hình ảnh. Hai thời điểm lỗi cần được ghi riêng, không gộp thành một kết quả.

### Bộ kiểm chứng end-to-end và tiêu chí chấp nhận

Chạy bộ kiểm chứng với ReducedMotion = true trước, sau đó lặp các ca liên quan với false. Đây là kế hoạch thực hành cần thực hiện, không phải nhật ký chạy thành công. Ghi phiên bản engine, level, chế độ hiển thị, cấu hình ReducedMotion, người thực hiện và ngày kiểm tra. Với mỗi ca, lưu trạng thái logic, bộ đích, revision, giá trị MID đọc lại và nhận xét hình ảnh riêng.

Dòng log có thể dùng định dạng tự đặt:

```text
Session=Ready; AcceptedRev=2; AppliedRev=2;
ID=B; Logic=Unavailable; Tint=(0.35,0.24,0.10,1);
Emission=0.04; Accent=0.28; Roughness=0.82;
SlotOwned=true; ValueReadback=PASS; VisualReview=NOT_CHECKED
```

Không ghi PASS cho VisualReview từ cùng một hàm getter. Nếu dùng Print String để chẩn đoán, không in một dòng mỗi Tick vô thời hạn; bản lab có thể ghi một dòng tại lệnh được chấp nhận, hoàn tất, lỗi và đóng. Không dùng log này làm khẳng định hiệu năng hay hành vi trong bản đóng gói.

| Ca | Thao tác/điều kiện | Kết quả cần đối chiếu |
|---|---|---|
| T01 | Mở cấu hình đúng | Ba MID khác nhau, cả ba Idle, revision 0/0, Ready |
| T02 | Chọn A | Selected=A, chỉ A Focused; revision tăng đúng một |
| T03 | Khi Ready, chọn A lần nữa | NO_CHANGE; không tạo MID, không tăng revision |
| T04 | Chọn B sau A | A về Idle, B Focused, C Idle; chữ và bộ đích nhất quán |
| T05 | Đặt B chưa mở khi B đang chọn | Selected=None, B Unavailable; A/C Idle |
| T06 | Gửi Select B khi B chưa mở | Bị từ chối; không đổi revision hoặc bộ tham số |
| T07 | Đặt B mở trở lại | B Idle, không tự khôi phục lựa chọn cũ |
| T08 | Bỏ chọn khi đã None | NO_CHANGE, trạng thái giữ nguyên |
| T09 | Gửi ID không có trong phiên | Bị từ chối bằng lý do; không chạm MID |
| T10 | Đổi A, đọc MID B/C | B/C không nhận bộ của A do chia sẻ nhầm MID |
| T11 | Chọn trong Blending | BUSY; không chen đích, không chạy lại sau khi Ready |
| T12 | Chờ hết một chuyển tiếp | Đặt chính xác Target, AppliedRev=AcceptedRev, Tick tắt |
| T13 | ReducedMotion=true | Không có chuỗi giá trị trung gian do Tick của bài |
| T14 | Đóng giữa Blending | Không còn ghi tiếp; slot còn sở hữu được phục hồi |
| T15 | Gọi Close lần hai | Không đổi thêm material và không báo hoàn tất giả |
| T16 | Thiếu PanelRef trước mở | Fault khởi tạo, nút thay đổi khóa, không mở một phần |
| T17 | Hai entry cùng một Panel | Bị loại trước Acquire; không coi đủ ba dòng là đủ |
| T18 | Thay slot A bằng tài sản khác khi Ready | Lệnh tiếp theo phát hiện mất quyền; không giành lại slot |
| T19 | Sau T18, Close | Không ghi Baseline đè lên tài sản bên ngoài ở A |
| T20 | Tên scalar sai trong bản thử nghiệm | Kiểm tra schema/readback/ảnh phát hiện; không duyệt chỉ vì setter chạy |
| T21 | Bảng quay mặt sau hoặc UV khác | Giá trị có thể khớp nhưng kiểm tra hình ảnh không đạt |
| T22 | Bật chuyển tiếp và quan sát sau khi ổn định | Mọi bảng đứng yên, không có nhấp nháy lặp hoặc thay đổi tự phát |

T18 là kiểm thử có chủ ý trong bản lab: dừng ở trạng thái ổn định, dùng một đường debug có kiểm soát để thay slot, rồi gửi lệnh. Không đưa đường debug ấy vào giao diện khách. T20 phải làm trên bản thử có thể trả lại dễ dàng; sau thử, phục hồi chính xác tên parameter và mở một phiên mới. Không coi việc đổi tên ở Widget là cách sửa tên parameter trong Material.

Nghiệm thu end-to-end yêu cầu tất cả bất biến logic được giữ, không có lỗi truy cập tham chiếu trong các ca vòng đời, dữ liệu MID khớp trong sai số, UI không dùng màu làm kênh duy nhất, và quan sát ảnh đạt trong cấu hình đã ghi. Nếu chưa chạy ca nào, đánh dấu NOT_RUN. Nếu chỉ kiểm tra editor preview, ghi rõ phạm vi ấy. Nếu cần đánh giá bản đóng gói hoặc nền tảng khác, tạo một vòng kiểm chứng riêng, không kéo kết luận từ lab sang đó.

## Lỗi thường gặp và cách sửa

1. **Cả ba bảng đổi cùng nhau.** Đối chiếu identity của MID A/B/C. Nếu cùng tham chiếu, sửa bước Acquire hoặc biến lưu; đừng bù bằng ba màu preset khác nhau. **Nguyên nhân/hệ quả:** ba Panel đang dùng chung một đối tượng MID nên setter của một bảng làm sai trạng thái nhìn thấy ở hai bảng còn lại. **Cách sửa và xác nhận:** giữ một MID riêng tại từng Panel, so sánh tham chiếu đôi một rồi chạy T10; chỉ A đổi khi chỉ A nhận lệnh.
2. **Setter chạy nhưng dải không đổi.** Mở Material cha, kiểm tra tên, loại parameter và dây nối tới đầu ra. Rồi kiểm tra đúng MID đang ở đúng slot, không bắt đầu bằng tăng Emission thật cao. **Nguyên nhân/hệ quả:** parameter sai tên/kiểu, dây không tới đầu ra hoặc ghi nhầm slot có thể không tạo lỗi execution nhưng làm UI và bề mặt lệch nhau. **Cách xác nhận bản sửa:** đối chiếu schema, đọc lại bộ probe và quan sát dải; không dùng một lớp bằng chứng thay hai lớp còn lại.
3. **Lấy nhầm biến float thay vì Name.** `Emission` là dữ liệu; `EmissionLevel` là tên đầu vào của Material. Kiểm tra pin Parameter Name và pin Value riêng. **Nguyên nhân/hệ quả:** nhầm định danh với dữ liệu làm ghi sai đầu vào hoặc không nối được pin đúng kiểu; giá trị emission mong muốn không đến đúng parameter. **Sai → Đúng:** giá trị tên không phải số 0.30; pin Parameter Name nhận Name `EmissionLevel`, pin Value nhận float 0.30.
4. **Tạo MID trong Tick hoặc mỗi click.** Đặt điểm dừng ở Acquire, xác nhận mỗi Panel chỉ đi qua một lần mỗi phiên. Sửa vòng đời trước khi tiếp tục thử nội suy. **Nguyên nhân/hệ quả:** coi tạo instance là thao tác đổi màu khiến slot bị thay nhiều lần, tham chiếu lưu có thể trỏ vào MID không còn được dùng và việc xác minh mất ý nghĩa. **Cách xác nhận bản sửa:** lưu Return Value tại Acquire, chỉ gọi setter khi đổi trạng thái; đếm số lượt Acquire bằng một trên mỗi Panel mỗi phiên.
5. **Bề mặt đen khi Emission=0.** Có thể Base Color chưa nối hoặc cảnh không đủ điều kiện nhìn bề mặt Lit. Kiểm tra nền trong Material preview và cảnh riêng, không biến emission thành ánh sáng toàn phòng. **Hệ quả:** tăng emission để bù làm che lỗi graph/chiếu sáng và phá miền thiết kế. **Cách xác nhận bản sửa:** nối Base Color độc lập, kiểm tra cấu hình Default Lit và ánh sáng cảnh, rồi thử lại Emission=0 mà nền vẫn nhìn thấy trong điều kiện đã ghi.
6. **Chuyển tiếp không kết thúc.** Kiểm tra From được chụp một lần, Elapsed tích lũy, nhánh t>=1 dùng Target chính xác và Complete tắt Tick. Không dùng phép Lerp đuổi theo đích thay cho thời lượng. **Nguyên nhân/hệ quả:** chụp lại From mỗi frame hoặc thiếu nhánh kết thúc khiến trạng thái cứ Blending, khóa nút và không nâng AppliedRevision. **Cách xác nhận bản sửa:** tại t=1 đặt Target nguyên bộ, xác minh rồi vào Ready; theo dõi không còn lượt Tick do chuyển tiếp sau đó.
7. **Vòng lặp báo Completed dù có bảng lỗi.** Kiểm tra SuccessFlag toàn nhóm. Completed chỉ nói vòng lặp kết thúc, không xác nhận từng WriteVisual. **Nguyên nhân/hệ quả:** coi completion của cấu trúc lặp là thành công nghiệp vụ làm AppliedRevision tăng dù một bảng chưa khớp. **Cách sửa cụ thể:** khởi tạo SuccessFlag=true, đặt false và Break khi WriteVisual lỗi; nhánh Completed kiểm tra cờ trước khi gọi Complete hoặc EnterFault.
8. **Bảng chưa mở vẫn được chọn.** Đọc reducer và thứ tự ưu tiên ResolveState. Khóa nút UI chỉ là trợ giúp, không thay kiểm tra trong Director. **Nguyên nhân/hệ quả:** chỉ khóa nút hoặc ưu tiên Selected trước Available khiến sự kiện cũ vẫn chọn bảng không hợp lệ và chữ mâu thuẫn dữ liệu. **Cách xác nhận bản sửa:** kiểm tra Available trong RequestSelect, ưu tiên Unavailable trong ResolveState; gửi trực tiếp lệnh T06 và đòi revision không đổi.
9. **Đóng rồi bề mặt lại đổi.** Tìm đường Tick hoặc callback chưa bị chặn. Session=Closed và tắt Tick phải xảy ra trước Release. **Nguyên nhân/hệ quả:** đường cập nhật cũ còn chạy sau thu hồi khiến bề mặt bị ghi muộn hoặc truy cập tham chiếu đã xóa. **Cách xác nhận bản sửa:** mọi đường ghi đi qua cổng phiên; chạy T14 và đối chiếu không có lần WriteVisual nào sau Close, không thêm Delay để che lỗi thứ tự.
10. **Phục hồi làm mất Material của hệ thống khác.** Release thiếu kiểm tra GetMaterial(0)==MID. Chỉ trả lại thứ mình còn sở hữu. **Hệ quả:** Set Material vô điều kiện lấy lại slot đã chuyển chủ và xóa X dù phiên không còn quyền ghi. **Cách xác nhận bản sửa:** trong T19, A/B còn sở hữu mới được phục hồi, slot đã đổi giữ nguyên X; xóa tham chiếu phiên sau khi kiểm tra, không tự Acquire lại.
11. **Struct trong array không cập nhật.** Ghi bản sao đã sửa về đúng index; đừng chỉ sửa một biến local rồi mong RunEntries đổi theo. **Nguyên nhân/hệ quả:** chỉnh field trên bản sao làm Candidate/RunEntries vẫn mang Available cũ, nên lần suy trạng thái sau cho kết quả không như UI. **Cách sửa cụ thể:** Break/Set Members trên bản sao rồi Set Array Elem về đúng index; đọc lại phần tử sau commit và đối chiếu với SelectedID.
12. **Lệnh lặp liên tục tăng revision.** So Candidate với dữ liệu hiện tại trước commit. NO_CHANGE không phải một chuyển tiếp mới. **Nguyên nhân/hệ quả:** commit trước kiểm tra dữ liệu tương đương làm thao tác không đổi gây chuyển tiếp mới và làm sai ý nghĩa revision. **Cách xác nhận bản sửa:** so cả Selected và ba cờ Available trước commit; T03 giữ nguyên hai revision và không gọi setter, nhưng vẫn phát hiện mất slot qua cổng CanWrite.

## Bài thực hành

Không mở phần đáp án trước khi viết dự đoán. Mỗi bài yêu cầu cả lý do lẫn dấu hiệu quan sát, không chỉ ảnh chụp bề mặt cuối. Các bài độc lập: dùng dữ kiện đầu đề của từng bài, không mang revision hoặc lỗi từ bài trước sang bài sau. Bài 1–2 luyện mô hình và tính toán; bài 3–5 xử lý triển khai/ngoại lệ; bài 6 tổng hợp một gói bàn giao.

### Bài tập 1: lập bảng trạng thái bằng tay

Bắt đầu cả ba bảng mở, Selected=None, revision 0. Thực hiện khi Ready lần lượt: chọn A; chọn A; đặt A chưa mở; chọn A; đặt A mở; chọn C; bỏ chọn. Hãy ghi sau mỗi lệnh: kết quả ACCEPTED/NO_CHANGE/REJECTED, Selected, trạng thái A/B/C và AcceptedRevision. Giả sử mỗi lệnh được chấp nhận đều hoàn tất trình bày trước lệnh tiếp theo.

### Bài tập 2: tính bộ giữa chuyển tiếp

Với duration 0.40 giây, chuyển A từ Idle tới Focused. Tại Elapsed=0.20 giây, tính t, w, Emission, Accent và Roughness. Nêu bộ ở cuối chuyển tiếp và giải thích tại sao phải đặt đúng Target ở nhánh kết thúc thay vì chỉ tiếp tục Lerp vô hạn.

### Bài tập 3: sửa một thiết kế chia sẻ sai

Một người tạo MID duy nhất trong Director rồi gắn cùng nó vào ba Panel. Khi A được chọn, cả ba đổi màu. Hãy mô tả bản sửa nhỏ nhất giữ được một Material cha chung, cách kiểm tra identity và nơi giữ tham chiếu. Không nhân ba Material gốc để che lỗi.

### Bài tập 4: phân tích lỗi sau commit

Lệnh chọn B đã commit revision 4. ApplyGroup ghi A xong, B báo mất quyền sở hữu slot; C chưa được ghi. AppliedRevision trước đó bằng 3. Hãy ghi Session, hai revision, nội dung thông báo và các thao tác còn được phép. Nêu vì sao không được ghi “đã hoàn tất” hoặc tự đặt lại Selected=None.

### Bài tập 5: đóng phiên đúng quyền sở hữu

A và B vẫn dùng MID của lab; slot của C đã được một hệ thống khác thay bằng material X. Mô tả kết quả Close và Close lần hai. Bổ sung một ca kiểm chứng cho trường hợp Panel B bị xóa trước khi đóng; không được truy cập một tham chiếu hết hiệu lực.

### Bài tập 6: phản hồi không phụ thuộc màu

Giữ nguyên logic ba trạng thái nhưng giả sử người xem không phân biệt được sắc xanh và vàng. Hãy viết ba câu trạng thái cho từng hàng và một câu khi đang chuyển tiếp. Nêu cách kiểm tra keyboard focus và lý do hover không nên tự chọn bảng trong lab này. Đầu ra bổ sung là bảng bàn giao bốn cột: lệnh, chữ phải hiển thị, điều kiện giá trị MID, bằng chứng hình ảnh còn cần thu. Chọn chuỗi mở phiên → chọn C → đặt C chưa mở → đóng; ghi ít nhất một tiêu chí đạt cho mỗi chặng và không tự đánh dấu PASS khi chưa chạy.

<details>
<summary>Đáp án định hướng cho sáu bài tập</summary>

**1.** Chọn A: ACCEPTED, Selected=A, A/B/C = Focused/Idle/Idle, revision 1. Chọn A lần nữa: NO_CHANGE, mọi dữ liệu giữ nguyên, revision 1. Đặt A chưa mở: ACCEPTED, Selected=None, Unavailable/Idle/Idle, revision 2. Chọn A: REJECTED, vẫn None và revision 2. Đặt A mở: ACCEPTED, None, Idle/Idle/Idle, revision 3. Chọn C: ACCEPTED, C, Idle/Idle/Focused, revision 4. Bỏ chọn: ACCEPTED, None, Idle/Idle/Idle, revision 5. AppliedRevision theo kịp sau mỗi lần hoàn tất theo giả định đề. Chỉ năm lệnh đổi dữ liệu được chấp nhận nên revision cuối bằng 5; lệnh lặp và lệnh chọn bảng chưa mở không tạo một phiên bản trạng thái mới.

**2.** t=0.5 và w=0.5. Emission=0.19, Accent=0.465, Roughness=0.65. Màu tuyến tính ở giữa là (0.15, 0.27, 0.405, 1). Tại cuối phải ghi nguyên bộ Focused rồi xác minh; điểm dừng hữu hạn giúp revision hoàn tất có nghĩa rõ, không phụ thuộc một chuỗi xấp xỉ không có ngưỡng kết thúc.

**3.** Mỗi Panel gọi Create Dynamic Material Instance trên Mesh của nó một lần khi mở, lưu MID riêng và ghi đúng đối tượng ấy. Director kiểm tra ba tham chiếu đôi một khác nhau; Material cha và MIC nền vẫn dùng chung. Kiểm tra tiếp slot của từng Mesh trỏ đúng MID đã lưu, không chỉ kiểm tra tên đối tượng.

**4.** Session=Fault, AcceptedRevision=4, AppliedRevision=3. Logic đã nhận vẫn giữ; bề mặt toàn nhóm chưa xác minh. UI nói rõ tình trạng ấy và chỉ cho đóng. A có thể đã đổi, nên không hứa rollback hoặc khớp hình ảnh. Xóa lựa chọn tự động sẽ là một thay đổi nghiệp vụ không có lệnh và làm mất dấu lỗi presentation.

**5.** Dừng ghi trước; A/B được phục hồi material ban đầu nếu còn hợp lệ và còn sở hữu, C giữ X. Xóa tham chiếu phiên; Close lần hai không thay slot nữa. Nếu B đã không hợp lệ, bỏ qua truy cập B và đóng phần còn lại; ghi nhận ca này thay vì ép đọc component của Actor đã mất.

**6.** Ví dụ: “Có thể xem · chưa chọn”, “Có thể xem · đang chọn”, “Tạm chưa mở”. Dòng chung: “Đang chuyển bề mặt, hãy chờ thao tác tiếp”. Đi bàn phím qua từng nút theo thứ tự đã định, xác nhận có dấu focus dễ nhận và Enter/Space gửi đúng lệnh. Hover chỉ phản hồi vị trí con trỏ, không đại diện một ý định chọn có xác nhận trong thiết kế này. Bảng bàn giao tương ứng: mở phiên có chữ sẵn sàng và ba bộ Idle; chọn C có chữ đang chọn ở C và bộ Focused riêng cho C; đặt C chưa mở có chữ tạm chưa mở, Selected=None và bộ Unavailable; đóng có chữ đã đóng và slot được trả theo ownership. Ở ba chặng đầu, cột hình ảnh yêu cầu quan sát nhãn, vị trí dải và trạng thái ổn định; ở chặng đóng yêu cầu xác nhận không còn ghi muộn. Ghi NOT_RUN cho bằng chứng chưa thu, vì dự đoán dữ liệu không thay được thao tác quan sát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không dùng màu đang đọc từ MID để suy ra Available?
2. Set Scalar Parameter Value có chân Boolean báo parameter tồn tại không?
3. Một lần getter khớp có đủ để kết luận dải nhấn đã xuất hiện đúng chỗ không?
4. NO_CHANGE khác BUSY ở điểm nào?
5. Khi nào AcceptedRevision khác AppliedRevision là hợp lệ?
6. Vì sao Release phải so sánh slot hiện tại với MID mình giữ?
7. Vì sao FromVisuals phải cố định trong một chuyển tiếp?
8. ReducedMotion có được làm thay đổi luật chọn bảng chưa mở không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Available là dữ liệu gameplay, còn màu chỉ là cách trình bày có thể đổi preset hoặc bị lỗi.
2. Không. Boolean của WriteVisual là hợp đồng tự xây từ kiểm tra và đọc lại, không phải kết quả setter của engine.
3. Không. Cần kiểm tra graph, UV, slot và quan sát ảnh trong cảnh đã ghi cấu hình.
4. NO_CHANGE là yêu cầu hợp lệ lúc Ready nhưng dữ liệu không đổi; BUSY là từ chối xử lý khi chuyển tiếp, không được giữ lại để tự chạy sau.
5. Khi lệnh đã commit nhưng chưa hoàn tất bề mặt, hoặc sau lỗi trình bày. UI phải phân biệt hai trường hợp bằng Session và thông báo.
6. Để không ghi đè một material đã được chủ sở hữu khác thay vào slot. Chỉ OwnsSlot=true chưa đủ: tham chiếu slot hiện tại phải còn bằng MID của phiên, nếu không Release bỏ quyền và giữ nguyên material bên ngoài.
7. Để thời lượng và đường đi có hai đầu xác định; không biến thành phép đuổi đích lấy kết quả trước làm đầu mới.
8. Không. Nó chỉ đổi tuyến trình bày từ nội suy sang đặt thẳng; reducer và quyền chọn giữ nguyên.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Tên bốn parameter, kiểu và dây nối trong Material đã được đối chiếu thủ công.
- [ ] Plane có UV và mặt trước phù hợp; slot 0 tồn tại và dùng đúng MIC nền.
- [ ] Mỗi Panel tạo một MID riêng mỗi phiên; không tạo trong Tick hoặc click.
- [ ] Có kiểm tra ownership trước ghi và trước trả slot; Close lặp an toàn.
- [ ] Reducer kiểm tra ID, chưa mở, lệnh lặp và khóa Blending độc lập với UI.
- [ ] Logic, bộ đích và giá trị đang trình bày được phân biệt bằng revision và Session.
- [ ] Chuyển tiếp có thời lượng, đích cố định và đường Complete tắt Tick.
- [ ] Lỗi giữa nhóm chuyển Fault, không báo thành công hoặc tự rollback giả.
- [ ] Mọi trạng thái đều có chữ; keyboard focus và ReducedMotion đã được thử.
- [ ] Không có vòng lặp đổi sáng, nhấp nháy hoặc phản hồi chỉ bằng màu.
- [ ] Các ca kiểm chứng ghi rõ PASS/FAIL/NOT_RUN, không trộn getter với bằng chứng ảnh.
- [ ] Hồ sơ nêu phiên bản engine và phạm vi kiểm tra, không khẳng định hiệu năng hoặc đóng gói khi chưa thử.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây đã được đối chiếu khi biên soạn; mỗi nguồn dùng cho một phần cụ thể, không phải xác nhận ca bảo tàng đã chạy:

1. [Epic Games — Material Instances, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6): tra quan hệ cha/con, scalar/vector parameter và phân biệt MIC với MID để thiết kế giao diện tham số của bảng.
2. [Epic Games — Using the Emissive Material Input, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-the-emissive-material-input-in-unreal-engine?application_version=5.6): tra cách nối màu và scalar tới Emissive Color, cùng ngữ cảnh Lit/Unlit; preset giới hạn của lab vẫn là lựa chọn riêng.
3. [Epic Games — UPrimitiveComponent::CreateDynamicMaterialInstance, Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/CreateDynamicMaterialInstance?application_version=5.5): đối chiếu ElementIndex, SourceMaterial và trường hợp index không hợp lệ để dựng nhánh Acquire thất bại.
4. [Epic Games — Actor Ticking, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): tra điều kiện bật/tắt Tick của Actor; chính sách chỉ cập nhật trong Blending là thiết kế của bài, không phải kết quả đo hiệu năng.

Các liên kết Epic được đặt cạnh khái niệm và API tương ứng: Instanced Materials ở mục 3; Emissive ở mục 6; tạo, ghi và đọc MID ở mục 7; Tick ở mục 8. Trang API được ghim 5.5, trang hướng dẫn ghim 5.6. Mở tài liệu đúng phiên bản dự án và xác nhận tên node trong editor, không suy ra mọi phiên bản giống hệt nhau. Preset, luật bảo tàng và kiến trúc phiên là thiết kế riêng của bài.

Điểm hoàn thành là chuỗi trách nhiệm có thể kiểm tra: lệnh rõ ý định → logic hợp lệ → preset hữu hạn → MID riêng đúng slot → đọc lại và quan sát → đóng đúng quyền sở hữu. Màu và ánh sáng chỉ là lớp cuối nhìn thấy của chuỗi ấy.
