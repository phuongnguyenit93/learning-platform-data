# Lựa chọn Dynamic Material Instance hoặc dữ liệu theo instance cho nhiều đối tượng

> **Trọng tâm:** chọn nơi sở hữu dữ liệu trước khi chọn node. Một Dynamic Material Instance (MID) được dùng chung vẫn chỉ có một bộ giá trị tham số. Muốn nhiều bản sao của cùng mesh có hai giá trị độc lập, hãy cân nhắc Per Instance Custom Data trên Instanced Static Mesh (ISM), thay vì mặc định tạo một MID cho mỗi bản sao. Không suy ra hiệu năng hay độ đúng của hình ảnh chỉ từ số lượng object.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Material Instance Constant, MID, Custom Primitive Data (CPD), Per Instance Custom Data và Material Parameter Collection theo phạm vi dữ liệu.
- Dựng hai cách điều khiển cùng một bảng mẫu màu của bảo tàng ảo: MID riêng cho từng Static Mesh Component, hoặc hai float riêng cho từng instance trong một ISM.
- Thiết kế hợp đồng giữa Material và Blueprint: tên tham số, chỉ số custom data, miền giá trị, ánh xạ định danh và trách nhiệm cập nhật.
- Kiểm tra riêng bằng chứng phía ứng dụng, xác nhận setter và kết quả hình ảnh; không nhầm một bản sao dữ liệu trên CPU với việc đọc lại dữ liệu GPU.
- Chọn giải pháp dựa trên quyền tự do chỉnh sửa, cấu trúc scene, vòng đời và phép đo có kiểm soát.

Đây là thiết kế và hướng dẫn thực hành cho Unreal Engine, không phải báo cáo đã chạy dự án. Các kết quả dưới đây là điều kiện cần đạt khi người học thực hiện. Không có số đo thời gian khung hình, bộ nhớ hay draw call thực nghiệm được khẳng định.

## 1. Bài toán thật sự: phạm vi dữ liệu

Bảo tàng ảo có mười hai tấm mẫu. Khách chọn mã S00 đến S11, đặt độ pha màu và độ bóng tương đối của riêng tấm đó. Trạng thái giữ nguyên tới thao tác tiếp theo, không nhấp nháy hay chuyển màu tự động. Tên mẫu luôn hiện bằng chữ, không dùng màu làm kênh thông tin duy nhất.

Có hai cách tổ chức: mỗi mẫu là một Static Mesh Component giữ MID riêng, hoặc mười hai instance trong một ISM Component dùng chung mesh/material và khác dữ liệu số. Cả hai có thể tạo bề mặt mong muốn, nhưng khác cấu trúc object, vòng đời và chi phí. Gom component thành ISM là thay đổi kiến trúc scene, không chỉ đổi nơi lưu hai float.

### 1.1 “Instance” không có một nghĩa duy nhất

| Khái niệm | Đối tượng | Khác biệt được giữ |
|---|---|---|
| Material Instance Constant (MIC) | Asset kế thừa Material | Override do tác giả đặt trong editor |
| Dynamic Material Instance | Material object runtime | Tham số của chính object MID đó |
| Instance của ISM | Bản sao hình học trong component | Transform và custom data theo instance |
| Blueprint Actor instance | Actor trong world | Biến và component của Actor |

Một MID gán cho mười hai component không tự thành mười hai bộ tham số. Nếu A và B cùng tham chiếu MID_X, ghi DyeMix=0.8 lên MID_X tác động mọi nơi dùng nó. Muốn độc lập phải tạo MID khác nhau hoặc dùng đường dữ liệu có phạm vi phù hợp.

### 1.2 Ma trận lựa chọn ban đầu

| Nhu cầu | Ứng viên | Điều phải kiểm tra |
|---|---|---|
| Ít component, scalar/vector/texture riêng | MID riêng theo slot | Reference, tham số và số slot |
| Nhiều bản sao cùng mesh/material, khác vài float | ISM + custom data | Schema, dung lượng, định danh |
| Primitive riêng, cùng material, float riêng | Custom Primitive Data | Phạm vi component và batching thực tế |
| Giá trị chung cho nhiều material | Material Parameter Collection | Không biến trạng thái riêng thành toàn cục |
| Biến thể cố định | MIC | Có cần đổi runtime không |
| Khác blend mode hoặc cấu trúc shader | Asset/permutation phù hợp | Scalar MID không đổi mọi thuộc tính |

Đây không phải bảng xếp hạng tốc độ. Hãy hỏi “đơn vị nào sở hữu khác biệt?” trước, rồi đo theo renderer và nền tảng đích.

## 2. Hợp đồng dữ liệu trước Material Graph

Bài thực hành dùng hai đại lượng không có đơn vị:

- DyeMix, ký hiệu u, nằm trong [0, 1]: tỷ lệ pha từ màu C0 sang C1.
- FinishMix, ký hiệu v, nằm trong [0, 1]: tỷ lệ nội suy roughness từ 0.70 xuống 0.25.

Hai đại lượng không phải độ sáng màn hình, cũng không phải số phần trăm phản xạ được đo của vật liệu thật. Đây là thông số nghệ thuật có miền giá trị xác định cho mô hình trưng bày.

Công thức dùng chung cho cả hai nhánh:

```text
C0 = linear RGB (0.08, 0.16, 0.24)
C1 = linear RGB (0.72, 0.30, 0.08)

BaseColor = Lerp(C0, C1, Clamp(u, 0, 1))
Roughness = Lerp(0.70, 0.25, Clamp(v, 0, 1))
Metallic = 0
Specular = 0.5
Emissive = (0, 0, 0)
```

Material dùng Surface, Opaque, Default Lit; không dùng World Position Offset, opacity hoặc thay đổi ánh sáng phát xạ. Không thêm texture trong bài này, để tránh trộn vấn đề truyền dữ liệu với UV, sRGB texture hay sampling.

### 2.1 Bảng giao tiếp cố định

| Ý nghĩa | MID | Per Instance Custom Data |
|---|---|---|
| u | Scalar Parameter tên DyeMix | Custom Data Index 0 |
| v | Scalar Parameter tên FinishMix | Custom Data Index 1 |
| Dung lượng mỗi mẫu | Hai tham số đang dùng trong graph | Num Custom Data Floats = 2 |
| Giá trị mặc định | u = 0, v = 0 | Index 0 = 0, index 1 = 0 |
| Đơn vị sở hữu | MID gán vào một component | Một instance của RightISM |
| Cách định địa chỉ | Tham chiếu MID + tên tham số | Tham chiếu ISM + instance index + data index |

Hai trục chỉ số của ISM không được tráo nhau. Instance Index chọn tấm mẫu nào. Custom Data Index chọn thành phần dữ liệu nào của tấm đó. Với tấm S07 có instance index nhận từ Add Instance là k, muốn đổi roughness phải ghi (k, 1), không phải (1, k).

Đặt tên hợp đồng là SwatchDataV1 trong tài liệu dự án. Nếu sau này thêm dữ liệu thứ ba, thay đổi cả writer, Material và kiểm thử. Không dùng “index còn trống” làm cách quản lý schema. Đặc biệt, cấp lại số custom float có thể làm reset buffer; không coi đó là thao tác thêm cột vô hại lúc đang chạy.

### 2.2 Clamp phòng thủ khác với chấp nhận đầu vào sai

Material có Clamp để giới hạn đầu vào shader. Blueprint vẫn từ chối u hoặc v không hữu hạn, nhỏ hơn 0 hoặc lớn hơn 1. Nếu âm thầm clamp 1.6 thành 1 ở mọi nơi, lỗi giao diện có thể bị che và báo cáo không còn phản ánh yêu cầu ban đầu.

Một yêu cầu 0.75, 0.25 hợp lệ phải được lưu nguyên nghĩa đó. Một yêu cầu -0.1, 0.25 phải trả lỗi RangeInvalid trước khi gọi setter. Không coi pixel trông “ổn” là bằng chứng đầu vào đúng.

## 3. Sơ đồ kiến trúc và quyền sở hữu

```mermaid
flowchart TD
    A[Người dùng chọn mã mẫu và hai giá trị] --> B[Widget tạo yêu cầu có revision]
    B --> C[PlayerController đã đăng ký]
    C --> D[BP_SwatchLab kiểm tra trạng thái và caller]
    D --> E{Hợp lệ và còn sở hữu tài nguyên?}
    E -- Không --> F[Ghi lý do và không cập nhật]
    E -- Có --> G[Tra LogicalId trong bảng ánh xạ]
    G --> H[Đặt scalar trên MID của mẫu trái]
    H --> I[Đọc lại scalar MID]
    I --> J[Ghi custom float 0 và 1 của instance phải]
    J --> K{Hai setter xác nhận thành công?}
    K -- Không --> L[Fault và giữ dấu vết cập nhật dở]
    K -- Có --> M[Commit trạng thái mong đợi của ứng dụng]
    M --> N[Hiện giá trị và mã kết quả trên nhãn]
    N --> O[Đối chiếu hình ảnh hai mẫu cùng mã]
    O --> P[Lưu bằng chứng với giới hạn của từng loại]
```

Một BP_SwatchLab sở hữu toàn bộ mẫu. Controller chỉ chuyển yêu cầu, không tự giữ một bản đồ instance thứ hai. Widget không gọi thẳng Set Custom Data Value. Cách phân quyền này tránh ba nơi cùng có “sự thật” về index.

MID được giữ trong mảng tham chiếu của Lab, tạo một lần trong bootstrap. RightISM cũng thuộc Lab, không mượn component đang được hệ thống khác quản lý. Không tìm mọi mesh trong world rồi thay material hàng loạt. Chỉ những component có tên và tham chiếu được khai báo trong actor mới thuộc phạm vi bài.

Thao tác Apply là đồng bộ trên game thread trong graph Blueprint, không chứa Delay, async load hoặc latent action. Điều đó giúp thứ tự logic dễ theo dõi; nó không biến các lệnh cập nhật material thành một giao dịch nguyên tử đối với mọi frame được renderer quan sát.

## 4. Chuẩn bị scene và asset

### 4.1 Phạm vi phiên bản và dự án

Dùng dự án Unreal Engine có Blueprint, kiểm tra API tương ứng bản engine của bạn. Các API nền được đối chiếu với tài liệu Epic 5.5; các trang khái niệm có thể mặc định mở bản mới hơn. Chốt phiên bản trong biên bản thực hành trước khi dựng. Nếu node hoặc đường dữ liệu không compile trên cấu hình đích, dừng tại lỗi đó, không đổi tên node theo phỏng đoán.

Tạo map L_SwatchMuseum và thư mục nội dung riêng cho bài. Không cần plugin ngoài. Có thể dùng cube cơ bản được phân phối cùng editor; bảo đảm mesh chỉ có một material slot đang sử dụng. Nếu thay bằng mesh tự tạo, ghi rõ số section, slot, kích thước và thiết lập Nanite của nó, vì những thứ đó liên quan phép so sánh sau này.

### 4.2 Danh sách asset

| Asset | Trách nhiệm |
|---|---|
| M_Swatch_MID | Hai scalar parameter và công thức chung |
| M_Swatch_ISM | Hai PerInstanceCustomData expression và công thức chung |
| BP_SwatchLab | Sở hữu component, MID, bảng ánh xạ và nhật ký |
| BP_SwatchController | Giữ tham chiếu duy nhất đến Lab, nhận UI |
| W_SwatchPanel | Chọn mã, nhập u/v, Apply, Reset, Audit, Close |
| L_SwatchMuseum | Scene cố định, ánh sáng, camera và một Lab |

Không cần tạo mười hai asset MIC cho mười hai trạng thái runtime. Có thể dùng MIC làm parent cấu hình sẵn nếu dự án cần, nhưng bài cơ sở dùng trực tiếp hai Material để giảm số lớp kế thừa cần kiểm tra.

### 4.3 Bố cục có thể dựng lại

Tạo Scene Root không xoay, scale 1. Bên trái có mười hai Static Mesh Component đặt tên Left00 đến Left11; bên phải có một ISM Component tên RightISM. Collision của mẫu đặt NoCollision vì thao tác chọn dùng mã trong UI, không dùng va chạm hay raycast.

Với i từ 0 đến 11, c = i mod 4 và r = floor(i / 4):

```text
Left position  = (-650 + 130*c, 130*r, 80) cm
Right position = ( 260 + 130*c, 130*r, 80) cm
Rotation      = (0, 0, 0)
Scale         = (0.6, 0.6, 0.6) với cube cạnh gốc 100 cm
LogicalId     = S00 ... S11, định dạng hai chữ số
```

Đây là local transform tương đối với Lab. Add Instance của RightISM dùng local space trong bài. Nếu dùng overload có lựa chọn World Space, đặt false. Khi kiểm tra transform cũng đọc ở local space. Không ghi local rồi so với world mà thiếu chuyển đổi.

Đặt camera gần (0, -1400, 600), hướng nhìn vào khoảng (0, 130, 80), điều chỉnh khung để thấy đủ hai cụm. Dùng camera cố định trong các lần đối chiếu. Đặt một nguồn sáng ổn định và nền trung tính; khóa hoặc ghi rõ thiết lập exposure thay vì để độ phơi sáng thay đổi giữa hai ảnh. Ánh sáng không chuyển động và màu vật liệu chỉ đổi khi người dùng xác nhận.

Nhãn trái “MID riêng”, nhãn phải “ISM: 2 float/instance”. Mỗi vị trí có mã Sxx đặt ngoài mặt màu. UI hiện u/v bằng số cùng trạng thái TransportAcknowledged hoặc Fault. Roughness khó phân biệt trong một số điều kiện chiếu sáng, nên không dùng cảm nhận “bóng hơn” làm bài kiểm tra số học duy nhất.

### 4.4 Các điều kiện khởi đầu bắt buộc

- Level chỉ có một BP_SwatchLab và một controller được dùng cho bài.
- Left00…Left11 là mười hai tham chiếu khác nhau; không bị rỗng và không tự sinh qua thứ tự tìm kiếm world.
- Mỗi Left có đúng slot cần điều khiển ở Element Index 0 và Material ban đầu là M_Swatch_MID.
- RightISM dùng cùng static mesh với Left, Material slot 0 là M_Swatch_ISM.
- RightISM chưa có instance do editor đặt sẵn. Lab chỉ tạo và xóa các instance của chính nó.
- Component không có Construction Script khác ghi đè material, không có hệ thống bên ngoài đổi transform trong phiên.
- Tắt Tick cho Lab nếu không có lý do khác. Các thao tác trong bài chạy theo yêu cầu, không ghi lại cùng giá trị mỗi frame.

Giữ một ảnh cấu hình ban đầu, phiên bản engine và đường dẫn asset. Nếu một điều kiện không đúng, sửa cấu hình trước bootstrap; không “chữa” bằng cách xóa mọi thứ tìm thấy trong level.

## 5. Dựng hai Material có cùng hàm tạo bề mặt

### 5.1 Nhánh MID: tham số có tên

Trong M_Swatch_MID, tạo hai Scalar Parameter, đặt chính xác DyeMix và FinishMix, mặc định 0. Đưa từng giá trị qua Clamp 0…1. Dùng u cho Alpha của Lerp hai Constant3Vector C0 và C1. Dùng v cho Alpha của Lerp hai scalar 0.70 và 0.25. Nối lần lượt vào Base Color và Roughness; nối hằng cho các đầu vào còn lại theo mục 2.

Tên là một phần giao tiếp, kể cả cách viết. Một setter dùng DyeAmount trong khi Material chỉ có DyeMix có thể không mang lại tác động như mong muốn. Trước khi viết logic hàng loạt, kiểm tra danh sách parameter trong Material Editor và một trường hợp thử riêng.

Mỗi Left dùng component-level Create Dynamic Material Instance với Element Index 0, Source Material M_Swatch_MID. Giữ Return Value, kiểm tra Is Valid và xác nhận Get Material(0) trên component trả đúng object đó. Không dùng nhầm node tạo MID độc lập rồi quên Set Material. Bài này chọn biến thể node trên Primitive Component để gắn trách nhiệm tạo và slot rõ ràng.

### 5.2 Nhánh ISM: dữ liệu có chỉ số

Trong M_Swatch_ISM, tạo hai expression PerInstanceCustomData:

```text
Expression U:
  Data Index = 0
  Const Default Value = 0

Expression V:
  Data Index = 1
  Const Default Value = 0
```

Đưa mỗi expression qua VertexInterpolator khi cần chuyển giá trị từ miền vertex sang pixel trên phiên bản/material path đang dùng, rồi Clamp và nối vào cùng công thức. Dựng rõ đường PerInstanceCustomData → VertexInterpolator → Clamp → Lerp cho bài cơ sở; compile và kiểm tra trên renderer đích. Không nối trực tiếp một expression chỉ hợp lệ ở vertex vào pixel input rồi bỏ qua lỗi compile.

Giá trị ở đây là hằng cho mọi vertex của cùng một instance. Nội suy qua tam giác không có ý nghĩa tạo gradient mong muốn trong bài. Nếu sau này trộn thêm vertex color hoặc UV, đó là hàm bề mặt khác và phải tách khỏi phép đối chiếu dữ liệu hiện tại.

Bật hỗ trợ Instanced Static Mesh cho Material nếu bản engine cần usage flag đó và editor chưa tự thiết lập. Áp dụng Material, chờ compile hoàn tất, kiểm tra không rơi về default material. Xem giá trị mặc định chỉ là đường dự phòng của biểu thức, không phải bằng chứng buffer đã được cấp phát.

### 5.3 Kiểm chứng tương đương ở mức công thức

Tại u = 0.5, công thức cho BaseColor tuyến tính là (0.40, 0.23, 0.16). Tại v = 0.5, Roughness là 0.475. Đây là giá trị trước ánh sáng và tone mapping; không kỳ vọng lấy màu screenshot 8-bit rồi thấy đúng các số này.

Một người đọc khác phải chỉ ra được trong cả hai graph:

1. Hai nguồn u/v đúng phạm vi, không đảo nhau.
2. Cùng C0/C1 và cùng thứ tự A/B của Lerp.
3. Cùng đầu ra Roughness, không nối nhầm vào Metallic.
4. Không có nhánh phụ phụ thuộc vị trí world, thời gian hoặc random.
5. Cùng shading model và thiết lập tĩnh liên quan.

Lưu ảnh đầy đủ hai graph với tên node và chỉ số nhìn được. Hai graph compile là điều kiện cần, nhưng graph compile cũng không tự chứng minh writer đang gửi đúng giá trị.

## 6. Blueprint: dữ liệu, trạng thái và giao diện

Các khối mã trong phần này là đặc tả graph, không phải mã Blueprint dạng văn bản có thể dán vào editor. Tên hàm BootLab, ApplyPair và AuditOwnership là hàm tự tạo trong BP_SwatchLab; tên API engine được ghi riêng trong thao tác của chúng.

### 6.1 Kiểu dữ liệu của bài

Tạo enum ESwatchLabState với Cold, Booting, Ready, Applying, Fault, Closing và Closed. Tạo các struct sau; dùng biến kiểu float tương thích với phiên bản dự án, không lưu số thành chuỗi rồi chuyển đổi qua lại khi gọi setter.

| Struct | Các field chính |
|---|---|
| FSwatchValue | DyeMix: float; FinishMix: float |
| FSwatchBinding | LogicalId: Name; Left: StaticMeshComponent; MID: MaterialInstanceDynamic; OriginalMaterial: MaterialInterface; RightIndex: int; RightTransform: Transform |
| FSwatchRequest | LogicalId: Name; Value: FSwatchValue; ExpectedRevision: int; Caller: PlayerController |
| FSwatchEvidence | Serial: int; LogicalId: Name; Requested: FSwatchValue; LeftReadback: FSwatchValue; AckIndex0: bool; AckIndex1: bool; Result: Name; LastConfirmedStage: Name |
| FSwatchRow | Binding: FSwatchBinding; Baseline: FSwatchValue; CommittedExpected: FSwatchValue |

FSwatchRow là bản ghi ứng dụng. CommittedExpected không được đặt tên là RightGPUValue, vì nó không phải dữ liệu được đọc từ GPU. Tương tự, LeftReadback là giá trị scalar của MID trên phía CPU, không phải kết quả của pixel shader.

Biến của Lab gồm Rows, State, RegisteredController, Revision, RequestSerial, Reports và bHadPartialMutation. Khởi tạo Revision = 0, RequestSerial = 0; Reports có giới hạn 64 bản ghi. Mỗi Apply hợp lệ thành công hoặc lỗi trong lúc cập nhật chiếm một bản ghi. Các yêu cầu bị từ chối trước setter chỉ cập nhật LastReject và bộ đếm từ chối, tránh đầy báo cáo vì nhấn nút lặp.

Tạo hàm BuildLeftReferences trả mảng Make Array theo đúng thứ tự Left00, Left01, …, Left11. Đây là thứ tự tác giả công bố, không phải kết quả của Get All Actors Of Class hay tên object tình cờ được sắp xếp.

### 6.2 Định danh logic không phải index vật lý

LogicalId giữ nghĩa S07; RightIndex là địa chỉ hiện tại trong RightISM. Lưu Return Value của Add Instance, kiểm tra không âm, không trùng và transform khớp, không gán index từ hậu tố ID.

Bài không thêm/xóa instance hoặc thay mesh sau bootstrap. Nếu sản phẩm cần đổi cấu trúc, phải có tái ánh xạ hoặc handle phù hợp phiên bản; index đúng trước một lần xóa không bảo đảm còn trỏ đúng mẫu sau đó.

Tìm row bằng Map Name→int hoặc tìm tuyến tính trong Rows. Không tìm thấy thì trả UnknownLogicalId, tuyệt đối không mặc định row 0.

### 6.3 Controller và UI tối thiểu

Ở BeginPlay của controller, tìm Lab đúng một lần bằng Get All Actors Of Class cho BP_SwatchLab, kiểm tra số lượng bằng 1 rồi giữ tham chiếu. Nếu không đúng một actor, hiển thị ConfigurationError và không bật nút điều khiển.

Controller gọi RegisterController trên Lab. Lab chỉ nhận một controller hợp lệ; lần đăng ký khác bị từ chối. Widget thuộc controller đó, nhận Rows dưới dạng dữ liệu hiển thị và Revision hiện hành. Không trao tham chiếu MID hoặc RightISM cho widget.

W_SwatchPanel có danh sách S00…S11, hai ô số hoặc slider giới hạn 0…1, cùng các nút:

- Apply: gửi một FSwatchRequest cho mã đã chọn.
- Reset: yêu cầu đưa tất cả mẫu về Baseline đã công bố.
- Audit: kiểm tra quyền sở hữu và đọc scalar MID, không đổi màu.
- Close: kết thúc phiên, phục hồi tài nguyên thuộc Lab.

Apply chỉ chạy khi nhấn nút xác nhận. Không gắn setter vào mọi lần slider phát On Value Changed; có thể cho slider cập nhật phần xem trước bằng số trong widget. Cách này giữ thay đổi ổn định, dễ chụp bằng chứng và không biến bài thành bài đo tần suất UI.

### 6.4 Revision và điều kiện từ chối

Revision tăng sau mỗi yêu cầu cập nhật đã hoàn tất các kiểm tra ứng dụng. Widget phải gửi ExpectedRevision bằng revision đang hiển thị. Nếu đã có một cập nhật khác trước đó, trả StaleRevision, cập nhật giao diện và yêu cầu người dùng xác nhận lại.

Kiểm tra miền số bằng điều kiện dương:

```text
ValidValue(u, v) =
    (u >= 0 AND u <= 1) AND
    (v >= 0 AND v <= 1)
```

Điều kiện này cũng không chấp nhận vô cực hoặc NaN theo phép so sánh số thực thông thường; không dùng riêng “không nhỏ hơn 0 và không lớn hơn 1” như một cách diễn đạt thay thế thiếu cẩn thận. Đầu vào UI là số, còn mọi nguồn dữ liệu khác vẫn phải đi qua cùng validator.

Một lần kiểm tra thất bại trước mutation không thay Revision, không gọi setter và không thay CommittedExpected. Dùng mã lỗi cụ thể: WrongCaller, StateNotReady, UnknownLogicalId, StaleRevision, RangeInvalid hoặc OwnershipMismatch.

## 7. Bootstrap: tạo tài nguyên một lần và chứng minh ánh xạ

### 7.1 Thứ tự BootLab

BootLab chỉ chấp nhận State = Cold. Đặt Booting trước khi tạo MID hoặc instance. Nếu BeginPlay bị nối gọi hàm hai lần, lần sau phải trả AlreadyBooted, không tạo thêm tài nguyên.

```text
BootLab
  1. State = Booting; Rows rỗng; Reports rỗng
  2. Kiểm tra asset, 12 Left reference và RightISM rỗng
  3. Lưu OriginalMaterial của từng Left tại slot 0
  4. RightISM: Set Num Custom Data Floats(2), trước Add Instance
  5. Với i = 0..11:
       thêm row tạm với MID rỗng, RightIndex=-1, đủ ID/transform/baseline
       tạo MID cho Left[i] ở slot 0; lưu ngay vào row bằng Set Array Elem
       Add Instance(RightTransform, WorldSpace=false)
       lưu ngay Return Value làm RightIndex bằng Set Array Elem
       xác minh row trước khi sang i tiếp theo
  6. Xác minh số lượng, tham chiếu độc lập, slot và transform
  7. Ghi Baseline vào cả hai nhánh cho từng row
  8. Đọc scalar MID, kiểm tra ack của các custom-data setter
  9. Nếu mọi điều kiện đạt: State = Ready, Revision = 1
 10. Nếu lỗi: State = Fault, báo stage, không công bố Ready
```

Set Num Custom Data Floats có thể tái cấp phát và đưa các giá trị về 0. Chỉ gọi một lần khi component còn rỗng trong BootLab. Không gọi lại hàm này trước mỗi Apply; làm vậy có thể xóa trạng thái các mẫu không được chọn. Hành vi reset này được Epic mô tả trong API của hàm.

Nếu phiên bản cần cấu hình Num Custom Data Floats ở Details thay vì node đang dùng, phải chốt một cách cấu hình duy nhất, kiểm tra đúng API của phiên bản và ghi rõ trong bằng chứng. Không bỏ qua cấp phát rồi hy vọng Default Value của Material thay thế được dữ liệu cần ghi.

### 7.2 Bộ giá trị khởi đầu đầy đủ

Dùng c = i mod 4, r = floor(i/4), u = c/3 và v = r/2. Gán số thực, không dùng phép chia nguyên. Bảng là dữ liệu thiết kế mong đợi, chưa phải kết quả đã quan sát:

| LogicalId | u | v | Roughness theo công thức |
|---|---:|---:|---:|
| S00 | 0 | 0 | 0.700 |
| S01 | 1/3 | 0 | 0.700 |
| S02 | 2/3 | 0 | 0.700 |
| S03 | 1 | 0 | 0.700 |
| S04 | 0 | 0.5 | 0.475 |
| S05 | 1/3 | 0.5 | 0.475 |
| S06 | 2/3 | 0.5 | 0.475 |
| S07 | 1 | 0.5 | 0.475 |
| S08 | 0 | 1 | 0.250 |
| S09 | 1/3 | 1 | 0.250 |
| S10 | 2/3 | 1 | 0.250 |
| S11 | 1 | 1 | 0.250 |

Bốn màu BaseColor theo c lần lượt là (0.08, 0.16, 0.24), xấp xỉ (0.293333, 0.206667, 0.186667), (0.506667, 0.253333, 0.133333), và (0.72, 0.30, 0.08). Cho phép sai số làm tròn khi ghi số thập phân. Nguồn chuẩn vẫn là phép chia float và công thức Lerp, không phải chuỗi số hiển thị sáu chữ số.

Bảng cố tình có u và v không đồng nhất để phát hiện lỗi dùng chung trạng thái. Nếu mọi mẫu đều được khởi tạo cùng 0.5, việc dùng nhầm một MID chung có thể khó lộ ra trong lần kiểm tra đầu.

### 7.3 Kiểm tra tính độc lập của MID

Với mọi cặp row khác nhau, MID reference phải khác nhau. Với mỗi row:

- MID hợp lệ và Left vẫn hợp lệ.
- Get Material(0) trên Left bằng đúng MID của row.
- MID được tạo từ parent mong đợi trong cấu hình bài.
- Set Scalar Parameter Value dùng đúng target MID của row, không dùng biến LastCreatedMID toàn cục.
- Get Scalar Parameter Value của MID cho DyeMix và FinishMix khớp Baseline trong sai số 0.0001.

Getter nói trên tương ứng API K2_GetScalarParameterValue của UMaterialInstanceDynamic. Kéo node từ reference có kiểu MID để tránh chọn getter của Material Parameter Collection. Vì scalar setter không trả cờ thành công cho từng tên theo cách custom-data setter trả bool, kiểm tra graph/parameter trước khi chạy vẫn là điều bắt buộc.

Không kết luận “tên đúng” chỉ vì getter trả 0 và yêu cầu cũng bằng 0. Bài kiểm tra thay đổi sang giá trị không mặc định ở mục nghiệm thu giúp phát hiện lỗi im lặng mà một lần đọc mặc định có thể bỏ sót.

### 7.4 Kiểm tra ánh xạ ISM

Sau khi thêm đủ mẫu, Get Instance Count phải bằng 12. Mỗi RightIndex nằm trong khoảng hợp lệ và không trùng nhau. Dùng Get Instance Transform(RightIndex, WorldSpace=false), kiểm tra Return Value trước khi đọc transform đầu ra.

So local location với RightTransform đã ghi, cho sai số vị trí 0.1 cm; scale sai số 0.0001 và góc xoay sai số 0.01 độ là các ngưỡng kiểm tra của bài, không phải giới hạn bảo đảm của engine. Trường hợp này không xoay và scale đồng nhất nên dễ kiểm tra bằng thành phần transform.

Transform khớp chỉ chứng minh row trỏ đến đúng vị trí mong đợi trong fixture. Nó không đọc được hai float custom data. Hai lớp bằng chứng này phải được ghi riêng.

Gọi Set Custom Data Value hai lần cho mỗi instance: Data Index 0 nhận u, Data Index 1 nhận v. Đặt Mark Render State Dirty = true cho từng lệnh trong bài cơ sở và kiểm tra cả hai Return Value. Số lượng nhỏ, cách này ưu tiên dễ hiểu đường cập nhật; không dùng nó để tuyên bố tối ưu nhất.

Một tối ưu có thể là gom nhiều lệnh và chỉ đánh dấu cập nhật ở cuối, nhưng cần xử lý đúng đường lỗi giữa batch và xác minh API ở phiên bản đang dùng. Không chuyển tùy tiện mọi cờ thành false rồi coi việc dữ liệu chưa hiện là lỗi shader.

## 8. ApplyPair: cùng một yêu cầu, hai đường truyền khác nhau

### 8.1 Hàm ValidateRequest

ValidateRequest không có side effect vật liệu. Nó kiểm tra:

1. State là Ready, không đang Applying hoặc Closing.
2. Caller bằng RegisteredController và controller còn hợp lệ.
3. ExpectedRevision bằng Revision.
4. LogicalId tồn tại đúng một lần trong Rows.
5. Hai giá trị thỏa ValidValue.
6. Reports chưa đạt giới hạn 64.
7. AuditOwnership đạt cho toàn bộ fixture.

AuditOwnership kiểm tra component/MID/slot/count/index/transform như bootstrap, đồng thời kiểm tra RightISM vẫn dùng M_Swatch_ISM. Phạm vi toàn fixture giúp không bỏ qua việc một mẫu khác đã bị hệ thống ngoài thay vật liệu.

Nếu Reports đã đầy, đặt trạng thái không nhận mutation mới và yêu cầu Close; không xóa bản ghi cũ để giả vờ phiên chưa có lỗi. Với bài thực hành ngắn, 64 thao tác là đủ để hoàn thành ma trận thử. Có thể mở phiên mới bằng cách kết thúc PIE và bắt đầu lại, không tái khởi tạo lén trong actor cũ.

### 8.2 Graph theo thứ tự

```text
ApplyPair(Request)
  ValidateRequest
  nếu không hợp lệ:
      LastReject = lý do; trả Rejected

  State = Applying
  RequestSerial += 1
  Candidate = bản sao CommittedExpected của tất cả row
  Candidate[row] = Request.Value
  Evidence = bản ghi mới với Requested và LastConfirmedStage=Validated

  MID[row].SetScalarParameterValue("DyeMix", u)
  MID[row].SetScalarParameterValue("FinishMix", v)
  đọc lại hai scalar trên MID[row]
  nếu lệch quá 0.0001: kết thúc bằng Fault(MIDReadbackMismatch)

  Ack0 = RightISM.SetCustomDataValue(RightIndex, 0, u, true)
  ghi Ack0 và LastConfirmedStage
  nếu Ack0=false: kết thúc bằng Fault(CustomIndex0Rejected)

  Ack1 = RightISM.SetCustomDataValue(RightIndex, 1, v, true)
  ghi Ack1 và LastConfirmedStage
  nếu Ack1=false: kết thúc bằng Fault(CustomIndex1Rejected)

  AuditOwnership lần nữa
  nếu không đạt: kết thúc bằng Fault(PostMutationOwnershipMismatch)

  CommittedExpected = Candidate
  Revision += 1
  Evidence.Result = TransportAcknowledged
  thêm Evidence vào Reports
  State = Ready
  trả snapshot mới cho UI
```

Từ “commit” ở đây chỉ nói đến trạng thái báo cáo của ứng dụng. Nó không phải GPU fence, không phải xác nhận tất cả pixel đã xuất hiện và không phải giao dịch rollback của renderer. Hai setter scalar và hai setter custom data vẫn là các thao tác riêng biệt.

Nếu muốn biết frame nào đầu tiên thể hiện đủ trạng thái mới, cần thiết kế capture/đồng bộ quan sát riêng. Không thêm Delay(0) rồi đổi tên kết quả thành GPUVerified; độ trễ một graph hay một frame không tự biến thành phép đọc lại chính xác.

### 8.3 Trường hợp lỗi giữa chừng

Giả sử MID đã đổi, custom index 0 thành công nhưng index 1 trả false. Nhãn phải ghi Fault cùng LastConfirmedStage = CustomIndex0Acknowledged. CommittedExpected và Revision không được tiến, nhưng báo cáo phải nói rõ mutation có thể đã áp dụng một phần.

Không chỉ giữ CommittedExpected cũ rồi khẳng định scene vẫn ở trạng thái cũ. Biến ứng dụng chưa commit không đảo ngược những lời gọi engine đã thực hiện. Đặt bHadPartialMutation = true, khóa Apply/Reset và chỉ cho phép Audit hoặc Close.

Bài cơ sở không tự sửa lỗi bằng vòng lặp vô hạn hoặc thử lại cùng yêu cầu. Muốn rollback thật cần lưu trạng thái trước, thực hiện bù, xác minh từng bước bù và vẫn chấp nhận khả năng phục hồi thất bại. Đó là thiết kế bổ sung, không phải đặc tính có sẵn của MID hay custom data.

### 8.4 Reset về Baseline

Reset là một yêu cầu có caller và ExpectedRevision như Apply, nhưng tác động đến cả 12 row. Validate toàn bộ trước khi bắt đầu. Tạo Candidate từ Baseline, rồi thực hiện cùng thứ tự setter cho từng row theo LogicalId tăng dần.

Chỉ tăng Revision một lần khi tất cả row đạt kiểm tra. Ghi một bản báo cáo Reset với bảng con 12 kết quả; nếu lỗi ở row nào, lưu row đó và stage cuối, đặt Fault, không gọi tiếp các row còn lại. Không ghi “Reset thành công 12 mẫu” nếu chỉ vòng lặp chạy đến cuối mà bỏ qua Return Value.

Vì fixture nhỏ, có thể hiển thị bảng kết quả ngay trong widget hoặc Output Log. Nếu xuất CSV bằng chức năng riêng của dự án, phân biệt giá trị yêu cầu, giá trị MID đọc lại và cờ setter; không ghép cả ba thành một cột mang tên Actual.

## 9. Audit, đóng phiên và tài nguyên không còn thuộc mình

Audit không thay dữ liệu. Nó trả hai nhóm:

- Ownership: tham chiếu, slot, số instance, index và transform còn đúng không.
- MIDReadback: hai scalar hiện có trên từng MID so với CommittedExpected.

Audit không có getter Blueprint giả định để đọc custom float từng instance trong bài này. Phía phải có lịch sử setter và đường Material đã kiểm tra; muốn thêm readback độc lập phải bổ sung công cụ phù hợp phiên bản và ghi rõ đó là CPU buffer hay dữ liệu trên GPU. Không dùng mảng Expected của Lab rồi gọi đó là readback.

Không cần timer cập nhật màu hoặc Tick. Người dùng gọi Audit trước và sau các ca thử, Apply cũng audit trước/sau mutation. Điều đó không giám sát liên tục toàn bộ world giữa hai thao tác. Ràng buộc “không có writer bên ngoài” là điều kiện của fixture, không phải một khóa toàn engine.

### 9.1 CloseLab có thể gọi nhiều lần an toàn

CloseLab nhận Close từ controller hoặc được gọi trong EndPlay. Nếu đã Closing/Closed, trả ngay, không tạo report mới hoặc gọi setter lần nữa. Đặt State = Closing trước cleanup, gỡ binding của widget và ngăn yêu cầu đến muộn.

Với từng Left, chỉ phục hồi OriginalMaterial ở slot 0 nếu Left còn hợp lệ và Get Material(0) vẫn đúng MID mà Lab đã gắn. Nếu slot đang là một material khác, ghi OwnershipLost, không ghi đè thay đổi của hệ thống bên ngoài.

Với RightISM, chỉ Clear Instances khi component còn thuộc Lab, mesh/material và ánh xạ vẫn khớp fixture đã tạo. Nếu phát hiện count hoặc transform bất ngờ, bỏ thao tác phá hủy đó, ghi CleanupSkippedOwnershipMismatch. Trong scene thật, cần giao thức sở hữu mạnh hơn nếu cho phép nhiều writer; bài tránh tình huống đó bằng component riêng.

Sau cleanup, xóa tham chiếu MID khỏi Rows khi không còn cần điều khiển, bỏ RegisteredController và đặt Closed. Không gọi Destroy Object thủ công cho MID như thể nó là Actor. Giữ snapshot báo cáo dạng dữ liệu thuần nếu muốn xem sau khi đóng; object sống còn do tham chiếu khác và cơ chế quản lý bộ nhớ quyết định, không suy ra từ việc mảng đã rỗng.

### 9.2 Bootstrap dở dang

Nếu lỗi sau khi tạo 5 MID và 4 instance, báo cáo không được giả có 12 binding. Rows tạm lưu ngay những tài nguyên đã thực sự tạo; cleanup bỏ qua MID rỗng và index âm. Không chờ row hoàn chỉnh mới lưu reference. RightISM ban đầu phải rỗng, nên Lab biết phần nào do mình thêm. Nếu điều kiện rỗng đã sai ngay từ preflight, không được Clear Instances để ép nó thành đúng.

Nếu một tham chiếu mất hợp lệ trong EndPlay, bỏ qua lời gọi lên nó và ghi kết quả cleanup không đầy đủ khi còn nơi lưu báo cáo. Phiên đã đóng không tự Boot lại.

## 10. Bằng chứng: setter đúng chưa đủ để nói hình ảnh đúng

Tách hồ sơ thực hành thành ba tầng. Mỗi tầng trả lời một câu hỏi khác nhau:

| Tầng | Bằng chứng | Không chứng minh |
|---|---|---|
| Cấu hình | Graph Material, slot, schema 2 float, ánh xạ row/index | Runtime đã nhận đúng dữ liệu |
| Ứng dụng/API | MID getter, bool của custom-data setter, Revision, transform | Pixel shader đã dùng đúng đường hoặc frame đã hiển thị |
| Quan sát render | Ảnh/video ổn định từ camera cố định, cặp mẫu và mã | Giá trị float chính xác hay số đo hiệu năng |

Trong hồ sơ, trạng thái TransportAcknowledged chỉ đủ nghĩa: request hợp lệ, các thao tác được xác nhận theo khả năng API và kiểm tra ứng dụng đạt. Đặt thêm trường VisualReview = NotChecked/Matched/Different do người thực hành đánh giá, không tự gán Matched từ Ack0 && Ack1.

Chọn một cặp khác mặc định, chẳng hạn S05 đặt u = 0.75, v = 0.25. Công thức mong đợi cho BaseColor tuyến tính là (0.56, 0.265, 0.12), Roughness = 0.5875. Kiểm tra MID getter trả gần 0.75 và 0.25; phía ISM ghi index đúng và hai ack true. Sau khi hình ảnh ổn định, chụp cả nhãn S05 trái/phải, UI và hai mẫu lân cận không đổi.

Nếu cặp khác nhau, không lập tức thêm bù màu vào một Material cho “nhìn giống”. Trước tiên đối chiếu chỉ số, graph, transform, normal, ánh sáng, shadow và exposure. Hai mẫu ở vị trí khác nhau có thể nhận ánh sáng khác nhau dù BaseColor/Roughness giống nhau. Muốn so hình ảnh chặt hơn, dùng một vị trí kiểm tra chung trong hai lần chạy cùng camera/ánh sáng, hoặc kiểm tra kênh bề mặt bằng view mode phù hợp; vẫn ghi rõ giới hạn của phương pháp.

Một ảnh đẹp nhưng không thấy mã mẫu và dữ liệu yêu cầu không đủ truy vết. Một log đầy số đúng nhưng graph đọc index khác cũng không đủ. Mục tiêu là ghép đúng định danh, đường truyền và biểu hiện bề mặt, không chọn loại bằng chứng thuận tiện nhất rồi suy rộng.

## 11. Khi nào chọn CPD thay vì một MID cho mỗi component?

Custom Primitive Data là lựa chọn thứ ba: dữ liệu gắn theo primitive/component, Material đọc qua chỉ số. Với các Static Mesh Component riêng lẻ, mỗi component có thể giữ float riêng trong khi chia sẻ Material.

Một fixture CPD riêng có thể bật Use Custom Primitive Data cho hai scalar parameter, dùng Data Index 0 cho u, 1 cho v. Blueprint gọi Set Custom Primitive Data Float trên từng component. Không dùng setter scalar MID để ghi CPD. Nếu dùng vector RGBA, dành các phần tử liên tiếp và tránh chồng chỉ số; không mặc định một giới hạn dung lượng cho mọi phiên bản.

RightISM vẫn chỉ là một component. Ghi CPD lên nó không tự tạo mười hai giá trị riêng cho S00…S11. Muốn kết hợp hệ số chung của cụm với dữ liệu riêng từng instance, phải chỉ rõ hai nguồn và công thức kết hợp, không gọi cả hai là “tham số từng mẫu”.

| Nhu cầu | Ứng viên | Giới hạn cần nhớ |
|---|---|---|
| Texture riêng được nạp lúc chạy | MID với texture parameter | Hai custom float không chứa texture object |
| Nhiều bản sao cùng mesh, khác vài float | ISM + custom data | Cần schema và ánh xạ ID |
| Primitive riêng, cùng material, khác scalar | CPD | Phạm vi component, cần đo batching |
| Vài component có logic/slot riêng | MID | Quản lý từng reference và slot |

Atlas hoặc chọn lớp texture bằng số là một thiết kế tài nguyên/shader khác, không tương đương thay texture tùy ý. MIC phù hợp cho biến thể cố định; Material Parameter Collection phù hợp dữ liệu chung, không phải mảng trạng thái từng Sxx.

Ghi quyết định bằng ba ý: đơn vị sở hữu khác biệt, cơ chế khớp với cấu trúc scene, và điều còn phải đo. Không gọi MID “sai” chỉ vì ISM tồn tại, cũng không gọi CPD “nhanh hơn” trước khi đo.

## 12. Đánh giá hiệu năng mà không tự tạo kết luận

Mười hai mẫu chủ yếu kiểm tra tính đúng. Muốn khảo sát quy mô lớn, tạo fixture đo riêng ở các mức như 48 và 240 mẫu. Đây là quy mô thử dự kiến, không phải số đã đo hay điểm hòa vốn.

Giữ cùng mesh, số slot, material math, renderer, độ phân giải, scalability, camera, ánh sáng, Nanite và build configuration. Tách editor/PIE khỏi build trên nền tảng đích; không trộn compile shader lần đầu với cập nhật ổn định.

Đo riêng hai tải: sau khởi tạo không đổi trạng thái; và cập nhật cùng tập ID, cùng giá trị, cùng số yêu cầu. Không so một nhánh ghi mọi frame với nhánh chỉ ghi khi nhấn nút, hoặc chỉ bật log ở một bên.

| Nhóm cần ghi | Lưu ý |
|---|---|
| Khởi tạo | Tạo component/MID/instance và cấp phát tách khỏi steady state |
| Game thread | Chi phí gửi yêu cầu không phải toàn bộ frame |
| Render thread/GPU | Dùng profiling phù hợp, không suy từ Blueprint |
| Lệnh render | Không mặc định một ISM bằng đúng một draw |
| Bộ nhớ | Ghi phương pháp và các resource được tính |
| Độ đúng | Nhanh hơn nhưng sai không đạt |

Có thể dùng Unreal Insights và công cụ engine trên nền tảng đích, lặp nhiều lần và lưu phân bố. Hai giải pháp còn khác cả cấu trúc component, nên đây là phép so sánh kiến trúc tổng thể, không cô lập riêng custom data.

Với N=240, K=2, có 480 float; nếu float 32-bit thì phần dữ liệu thô là 1.920 byte. Đó không phải tổng RAM/VRAM: còn transform, object, alignment, buffer, metadata và các bản sao. MID cũng không chỉ tốn tám byte vì có hai scalar. Phép tính schema không thay phép đo.

## 13. Sản phẩm mẫu: bảng màu bảo tàng và hồ sơ bàn giao

### 13.1 Đầu vào, đầu ra và đường đi hoàn chỉnh

Sản phẩm gồm sáu asset ở mục 4.2, với map L_SwatchMuseum làm điểm mở, không phải một ảnh đổi màu rời rạc. Đầu vào cố định gồm S00–S11, SwatchDataV1 với hai float u/v, baseline mục 7.2 và yêu cầu mẫu S05=(0.75, 0.25). Bản dựng dùng các graph BootLab, ValidateRequest, ApplyPair, AuditOwnership, Reset và CloseLab đã đặc tả ở mục 6–9. Người nhận phải dựng được các graph đó từ cùng hợp đồng, không tự bổ sung writer hoặc timer.

Đường đi dưới đây mô tả **kết quả kỳ vọng để thực hành**, không phải biên bản đã chạy:

1. Kiểm tra scene, mesh một slot, hai Material và 12 Left reference; chỉ BootLab sau khi RightISM được xác nhận rỗng.
2. Bootstrap tạo và lưu đủ 12 MID riêng, 12 địa chỉ instance, baseline và bảng ánh xạ; nếu mọi kiểm tra đạt thì công bố Ready, Revision=1.
3. Từ controller đã đăng ký, gửi S05=(0.75, 0.25), ExpectedRevision=1. Nếu cả getter, hai ack và ownership đạt thì trả TransportAcknowledged, Revision=2, CommittedExpected của S05 đổi; các row khác giữ baseline.
4. Lưu công thức mong đợi BaseColor=(0.56, 0.265, 0.12), Roughness=0.5875 riêng với giá trị MID đọc lại và ack. VisualReview vẫn NotChecked cho tới khi người thực hành quan sát dưới điều kiện đã ghi.
5. Gửi lại yêu cầu với ExpectedRevision=1: phải nhận StaleRevision trước setter, Revision vẫn 2. Gửi S99 hoặc u=-0.1 trong ca độc lập để kiểm tra UnknownLogicalId và RangeInvalid, không lấy màu bề mặt làm bằng chứng từ chối.
6. Trong phiên sạch khác, bật cờ thử chặn ghi index 1 của S07 như mục 13.3. Ghi Fault và stage cuối, không gọi đây là rollback; Audit chỉ bổ sung bằng chứng rồi Close theo ownership.
7. Với phiên sạch hoàn tất ca dương, thực hiện Reset và kiểm tra từng row trước Close. Close lần hai không tạo tác động mới; hồ sơ giữ dữ liệu báo cáo, không cần giữ reference MID để giả duy trì phiên.

Sản phẩm bàn giao đủ gồm map/asset đúng trách nhiệm; ảnh graph đọc được tên tham số và data index; bảng ánh xạ 12 row; hồ sơ từng ca theo mẫu mục 13.4; cùng kết luận tách bạch “đường truyền đã xác nhận” và “hình ảnh đã/ chưa đối chiếu”. Thiếu ảnh hoặc log thực tế thì đánh dấu NotChecked ở phần tương ứng, không tự điền PASS.

### 13.2 Ma trận nghiệm thu end-to-end

Chạy các ca dương trong một phiên sạch. Các ca cố ý phá cấu hình nên chạy ở phiên riêng, giữ lại cấu hình gốc để quay lại; không dùng kết quả sau một lỗi dở dang để nghiệm thu các ca khác.

| Mã | Thiết lập hoặc thao tác | Điều kiện cần đạt |
|---|---|---|
| A01 | Boot với cấu hình chuẩn | 12 row, 12 MID khác nhau, 12 instance; State Ready, Revision 1 |
| A02 | Audit baseline | Getter MID khớp bảng; index/transform khớp; không tự gọi setter trong Audit |
| A03 | S05: u=0.75, v=0.25 | Getter và hai ack đạt; Revision tăng 1; chỉ cặp S05 đổi dữ liệu mong đợi |
| A04 | Giữ v của S05, chỉ đổi u về 0 | Roughness theo công thức không đổi; màu thay theo u |
| A05 | Giữ u, đổi v về 1 | BaseColor theo công thức không đổi; roughness mong đợi 0.25 |
| A06 | S03 và S08 đặt hai bộ khác nhau | Hai MID độc lập; hai địa chỉ ISM khác; các mẫu không được chọn giữ dữ liệu |
| A07 | Gửi u=-0.1 hoặc v=1.1 | RangeInvalid; không có setter; Revision không đổi |
| A08 | Gửi S99 | UnknownLogicalId; không rơi về S00 |
| A09 | Gửi ExpectedRevision cũ | StaleRevision; không mutation, UI nhận snapshot mới |
| A10 | Reset | Mọi row về baseline, xác nhận từng setter, chỉ tăng Revision một lần |
| A11 | Close rồi Close lần nữa | Không thao tác lặp; không còn nhận Apply |
| A12 | Kết thúc PIE trong lúc đang mở UI | EndPlay đóng đường nhận yêu cầu; không gọi vào reference mất hợp lệ |

Ca A03 không được đánh dấu hoàn tất chỉ bằng log. Cần thêm VisualReview và ghi điều kiện ánh sáng. A04/A05 là hai ca phân tách kênh: nếu cả màu lẫn roughness đều đổi khi chỉ một đầu vào đổi, phải kiểm tra schema hoặc graph trước khi tiếp tục.

### 13.3 Ca âm cấu hình

- Gán cùng một Left reference hai lần trong BuildLeftReferences: bootstrap phải dừng trước khi công bố Ready.
- Tạo một instance sẵn trong RightISM bằng editor: bootstrap phải từ chối, không tự xóa instance đó.
- Đổi material slot của một Left sau bootstrap: Apply bị chặn bởi ownership audit; Close không ghi đè material mới.
- Trên bản thử riêng, cố ý dùng Custom Data Index 2 khi chỉ có hai float: kiểm tra hành vi và Return Value của phiên bản, kỳ vọng cập nhật bị từ chối; không coi index 2 là float thứ hai.
- Đảo hai expression u/v trong bản Material thử: log setter có thể vẫn đạt, nhưng kiểm tra kênh/hình ảnh phải phát hiện sai. Ca này chứng minh giới hạn của ack.

Không chỉnh engine hay tạo môi trường phức tạp để ép lỗi giữa hai setter. Có thể thêm cờ TestRejectSecondWrite trong hàm wrapper của bài, chỉ dùng ở phiên kiểm thử: sau setter index 0, wrapper trả lỗi trước khi gọi setter index 1. Báo cáo phải ghi rõ đó là lỗi ứng dụng được mô phỏng, không phải lỗi engine tự xảy ra. Kiểm tra State Fault, Revision không tăng, CommittedExpected không đổi và stage cuối phản ánh index 0 đã được xác nhận.

### 13.4 Mẫu hồ sơ kết quả chưa điền

```text
RunId:
EngineVersion / platform / renderer:
Mesh / material paths / graph revision:
Lighting / camera / exposure:
CaseId / LogicalId / RequestSerial / ExpectedRevision:
Requested u,v:
MID object / getter u,v / tolerance:
RightIndex / DataIndex0 ack / DataIndex1 ack:
Ownership pre / post:
Result / LastConfirmedStage / Revision after:
VisualReview / capture reference / limitations:
Cleanup result:
```

Để trống trường chưa quan sát, hoặc ghi NotChecked. Không điền số kỳ vọng vào cột kết quả rồi gọi đó là lần chạy thành công. Biên bản có một lỗi được ghi chính xác có giá trị hơn biên bản “PASS tất cả” không có dấu vết.

### 13.5 Phân tích thiết kế và ranh giới áp dụng

- **Tách MID object theo row thay vì dùng lại một reference:** quyền sở hữu của MID khớp với phần khác biệt của mẫu trái. Nhờ đó phép thử S03/S08 có thể phát hiện chia sẻ nhầm, thay vì chỉ chứng minh cùng một object nhận được lệnh.
- **Giữ schema hai float và lưu RightIndex do Add Instance trả về:** Material và writer có một hợp đồng kiểm tra được, còn LogicalId giữ nghĩa trưng bày độc lập với địa chỉ hiện tại. Việc này tránh sửa giao diện theo thứ tự instance tình cờ; nó không cho phép xóa/thêm instance tùy ý trong phiên.
- **Tách TransportAcknowledged khỏi VisualReview:** getter MID và bool setter trả lời câu hỏi về dữ liệu/API, còn graph, camera và ánh sáng quyết định cách đối chiếu hình ảnh. Hai cột riêng ngăn người nhận suy ra pixel đúng chỉ vì log báo thành công.
- **Đóng phiên sau lỗi dở dang thay vì tự thử lại:** MID và custom data không tạo thành giao dịch nguyên tử của bài. Lưu stage cuối và kiểm tra ownership giúp biết thao tác nào đã xảy ra, đồng thời không ghi đè tài nguyên đã chuyển chủ khi Close.

**Nhánh biên phải công bố:** giới hạn Reports=64 là giới hạn phiên thực hành, không phải giới hạn engine. Khi đã dùng hết chỗ, ValidateRequest không được gửi thêm setter hoặc xóa lịch sử để nhận thao tác thứ 65; giữ hồ sơ, chặn mutation và yêu cầu Close. Phiên mới phải được bắt đầu lại theo quy trình đã mô tả, không tái Boot âm thầm actor Closed.

Người bàn giao nêu rõ ba giới hạn: không có getter GPU trong artifact này; không bảo đảm hai mẫu ở hai vị trí nhận ánh sáng như nhau; không có kết luận nhanh hơn hay ít bộ nhớ hơn khi chưa đo. Chỉ chấp nhận hồ sơ khi mã mẫu, schema, revision và loại bằng chứng đối chiếu được xuyên suốt. Nếu cần đổi texture tùy ý, thêm/xóa instance hoặc nhiều writer, ghi thành yêu cầu thiết kế mới; không kéo dài ngầm phạm vi hai float của bài.

## Lỗi thường gặp và cách sửa

| Triệu chứng / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Nhiều mẫu trái cùng đổi | Các row dùng chung một MID; ghi lên một mẫu làm mất tính độc lập của các mẫu còn lại. | So sánh MID reference từng cặp, tạo MID riêng trong bootstrap và lưu đúng row; thử hai mã với hai bộ u/v khác nhau. |
| Mẫu trái không đổi | Sai tên parameter, slot hoặc target; setter không chứng minh Material đang hiển thị nhận đúng giá trị. | Đối chiếu DyeMix/FinishMix trong graph, Get Material(0) và MID reference; dùng đầu vào khác mặc định rồi đọc lại hai scalar. |
| Mọi mẫu phải giống nhau dù yêu cầu khác | Material đọc scalar chung hoặc CPD của RightISM; khác biệt từng instance bị biến thành trạng thái chung của component. | Dùng PerInstanceCustomData index 0/1 trong graph phải, giữ CPD cho phạm vi primitive; đối chiếu hai instance khác mã. |
| Mẫu phải không cập nhật | Chưa cấp hai float hoặc instance/data index sai; bảng ứng dụng có thể đổi trong khi setter bị từ chối. | Cấp đúng schema trước Add Instance, tra RightIndex đã lưu, kiểm tra cả hai Return Value và dừng commit khi một cờ false. |
| Chỉ màu hoặc chỉ độ bóng đổi | Thiếu một setter/expression hoặc nối sai đầu vào Roughness; yêu cầu hai kênh chỉ được biểu hiện một phần. | Theo riêng từng đường u và v từ writer tới Lerp, sửa node thiếu hoặc pin sai rồi chạy A04/A05 với kênh kia giữ nguyên. |
| u làm độ bóng đổi | Writer và Material đảo data index 0/1; cả hai setter có thể true nhưng ý nghĩa dữ liệu sai. | Khôi phục SwatchDataV1 ở cả hai đầu, giữ v cố định khi đổi u rồi làm ngược lại; không sửa bằng cách đảo nhãn UI. |
| Một mã làm mẫu khác đổi | Bảng ID suy từ hậu tố thay vì Return Value Add Instance; bằng chứng của S04 có thể thực chất ghi vào mẫu khác. | Đối chiếu LogicalId, RightIndex và transform local từng row, sửa ánh xạ trước setter; ID lạ phải trả UnknownLogicalId. |
| Các mẫu khác mất trạng thái | Cấp lại Num Custom Data Floats trong Apply có thể reset buffer; một thao tác đơn làm mất dữ liệu ngoài mẫu được chọn. | Chỉ cấp schema ở bootstrap; nếu chủ động đổi schema thì đóng phiên, tái tạo và tái nạp toàn bộ baseline trước nghiệm thu mới. |
| Material báo lỗi miền shader | Đường expression không phù hợp miền vertex/pixel đang dùng; material thử không còn đại diện công thức cần so. | Dựng đường VertexInterpolator như mục 5.2, compile trên renderer đích và xử lý lỗi trước khi chấp nhận bằng chứng hiển thị. |
| Trái/phải khác dưới ánh sáng | Normal, vị trí, shadow hoặc exposure khác; bù màu vội có thể che sai lệch môi trường và làm hai công thức thật sự khác nhau. | Kiểm tra các điều kiện đó trước, dùng vị trí quan sát chung hoặc view mode phù hợp và ghi giới hạn, không tự sửa C0/C1 một nhánh. |
| Log thành công nhưng scene dở dang | Bỏ qua lỗi setter hoặc gọi CommittedExpected là trạng thái scene; người nhận có thể tiếp tục sửa trên trạng thái không xác định. | Lưu stage cuối, getter và từng ack; chuyển Fault, đánh dấu partial mutation, khóa Apply/Reset và chỉ Audit/Close có kiểm tra ownership. |
| Đóng phiên ghi đè dữ liệu nơi khác | Cleanup không xác minh ownership sau khi slot hoặc instance đổi chủ; tài nguyên ngoài phiên bị sửa nhầm. | So sánh slot với MID đã gắn và kiểm tra fixture RightISM trước cleanup; khi lệch thì bỏ thao tác đó, ghi OwnershipLost hoặc CleanupSkippedOwnershipMismatch. |

Kiểm tra theo thứ tự request → row → target → setter → graph → môi trường quan sát. Đổi shader và Blueprint cùng lúc làm mất dấu nguyên nhân. Không tạo MID mới mỗi Apply để che lỗi target; tài nguyên có điểm tạo ở BootLab và điểm kết thúc tham chiếu ở Close.

## Bài thực hành

Tự giải trước khi mở đáp án. Chỉ dùng các mẫu màu và nhãn bảo tàng.

### Bài 1 — Phạm vi MID

A, B, C cùng dùng MID_Gallery. Ba thao tác lần lượt đặt DyeMix=0.1, 0.5, 0.9 trên material hiện có của chúng. Giá trị cuối là gì? Nêu hai cách để giữ ba giá trị độc lập.

### Bài 2 — Hai trục chỉ số

S04 ánh xạ đến RightIndex 9. Để đặt u=0.2, v=0.8, người viết gọi (InstanceIndex=0, CustomDataIndex=9, Value=0.2). Chỉ ra lỗi, viết đúng hai lệnh và giải thích vì sao không suy index từ hậu tố 04.

### Bài 3 — Công thức và screenshot

Với u=0.25, v=0.75, tính BaseColor tuyến tính và Roughness. Screenshot không bằng bộ số đó có đủ chứng minh writer sai không? Cần bằng chứng gì?

### Bài 4 — Dữ liệu thô

Có 240 instance, mỗi instance cần bốn float 32-bit. Tính số phần tử và byte thô. Vì sao đó không phải tổng bộ nhớ? Vì sao tăng Num Custom Data Floats trong phiên cần kế hoạch tái nạp?

### Bài 5 — Cập nhật dở dang

S07 đã đổi MID và custom index 0; wrapper kiểm thử chặn trước index 1. Lập trình viên giữ Revision cũ rồi trả “Rejected, không thay đổi gì”. Đánh giá, chỉ ra trạng thái và thao tác tiếp theo.

### Bài 6 — Chọn cơ chế

Chọn giải pháp khởi đầu cho ba tình huống độc lập: biển thông tin thay texture runtime; hàng trăm tấm cùng mesh khác hai float; các primitive riêng dùng cùng material và scalar riêng. Nộp một bảng ba dòng ghi đơn vị sở hữu dữ liệu, cơ chế, lý do chọn và một điều kiện làm phải xét lại. Kèm kế hoạch bằng chứng cho một ca thành công và một ca từ chối của tình huống hai float; cuối cùng nêu cần đo gì trước khi nói nhanh hơn.

<details>
<summary>Đáp án và giải thích cho sáu bài tập</summary>

**Bài 1:** cả ba nhận 0.9 vì cùng tham chiếu một MID, lần ghi cuối thay bộ tham số chung. Có thể tạo MID riêng cho từng component, hoặc dùng CPD trên các component; nếu đủ điều kiện gom hình học, ISM + custom data cũng phù hợp. Đổi tên biến không nhân bản object.

**Bài 2:** instance phải là 9, không phải 0; schema chỉ có data index 0 và 1, không có 9. Gọi (9, 0, 0.2, true), rồi (9, 1, 0.8, true), target RightISM, kiểm tra cả hai bool. S04 là ID logic; 9 là địa chỉ từ Add Instance và bảng ánh xạ.

**Bài 3:** BaseColor=(0.24, 0.195, 0.20), Roughness=0.3625. Screenshot còn chịu ánh sáng, tone mapping và chuyển đổi màu. Cần request, getter MID, ack, ánh xạ, graph và điều kiện quan sát; pixel khác không tự chỉ ra lỗi ở writer.

**Bài 4:** 960 float, 3.840 byte thô. Chưa tính transform, object, resource, alignment hay bản sao. Cấp lại số float có thể reset buffer, nên cần schema mới, tái nạp và kiểm chứng mọi instance, không làm tùy tiện trong Apply.

**Bài 5:** câu trả lời sai vì đã có side effect. Chuyển Fault, lưu Requested, getter, ack index 0 và stage cuối; giữ Revision/CommittedExpected cũ nhưng ghi chúng là trạng thái đã commit trước, không phải snapshot scene hiện tại. Khóa mutation, cho Audit/Close có kiểm tra ownership; không tự nhận rollback.

**Bài 6:** lần lượt cân nhắc MID với texture parameter, ISM + custom data, và CPD. Đo cùng mesh/material, renderer, camera, số lượng và tải cập nhật trên nền tảng đích. Phạm vi dữ liệu đúng không thay số đo hiệu năng. Bảng đạt khi lần lượt chỉ ra material object, instance của ISM và primitive/component là đơn vị sở hữu; yêu cầu texture riêng không được giải bằng cách coi hai float là texture object. Với tình huống hai float, ca hợp lệ phải có ID/index, request, getter/ack và VisualReview riêng; ca ngoài miền phải bị chặn trước setter, revision không đổi. Nếu cấu trúc scene hoặc loại dữ liệu thay đổi, phải xét lại cơ chế chứ không giữ lựa chọn chỉ vì số lượng mẫu lớn.

</details>

## Câu hỏi tự kiểm tra

1. Hai component dùng cùng parent Material có nhất thiết dùng cùng MID không?
2. Set Custom Primitive Data trên RightISM có địa chỉ riêng cho từng Sxx không?
3. Vì sao cấp hai custom float trước Add Instance và không cấp lại trong Apply?
4. Getter scalar MID cùng hai ack true đã đủ để ghi VisualReview = Matched chưa?
5. Vì sao RightIndex không nên được coi là ID sản phẩm?
6. Khi nào Revision không tăng nhưng scene vẫn có thể đã đổi một phần?
7. Một ISM Component có luôn tương đương đúng một draw call không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Không. Parent có thể chung trong khi mỗi component giữ một MID riêng; điều quyết định chia sẻ trạng thái là cùng object MID hay không.
2. Không. CPD có phạm vi component/primitive; dữ liệu riêng của từng ISM instance cần đường per-instance thích hợp.
3. Cần schema và buffer trước khi ghi; cấp lại có thể reset dữ liệu của mọi instance, phá trạng thái ngoài mẫu đang chọn.
4. Chưa. Chúng kiểm tra các tầng ứng dụng/API, không xác nhận graph và pixel đã tạo hình ảnh mong muốn.
5. Nó là địa chỉ trong cấu trúc hiện tại; các thao tác thay đổi cấu trúc có thể làm ánh xạ cần cập nhật. ID logic giữ nghĩa độc lập.
6. Khi lỗi sau một hay nhiều setter nhưng trước commit ứng dụng. Phải lưu stage cuối và báo partial mutation.
7. Không. Số lệnh render còn phụ thuộc material section, pass, renderer, culling và nhiều điều kiện; phải đo đúng ngữ cảnh.

</details>

## Checklist nghiệm thu

- [ ] Chốt engine, renderer, mesh và nền tảng trong hồ sơ.
- [ ] Hai Material dùng cùng công thức, cùng thiết lập tĩnh cần thiết.
- [ ] MID có đúng DyeMix/FinishMix; ISM có schema index 0/1.
- [ ] Cấp hai custom float một lần trước khi thêm instance.
- [ ] Mười hai MID có reference riêng và đúng material slot.
- [ ] Mỗi LogicalId lưu Return Value của Add Instance và transform local.
- [ ] Validator chặn caller sai, revision cũ, ID lạ và số ngoài miền.
- [ ] Apply không có latent action và không chạy lặp mỗi frame.
- [ ] Kiểm tra riêng getter MID, ack, ownership và quan sát render.
- [ ] Lỗi dở dang tạo Fault, không tự nhận rollback.
- [ ] Reset kiểm tra từng row, không bỏ qua Return Value.
- [ ] Nhãn có mã và số; không chỉ dựa vào phân biệt màu.
- [ ] Close có kiểm tra ownership và gọi lặp không gây tác động mới.
- [ ] Bằng chứng chưa thu được ghi NotChecked, không điền giả kết quả.
- [ ] Mọi kết luận hiệu năng gắn với phép đo và điều kiện đã lưu.

Điều đáng giữ lại không chỉ là hai graph “đều đổi được màu”, mà là hợp đồng dữ liệu có thể kiểm tra. MID riêng tối ưu cho sự độc lập dễ quản lý ở cấp material object; dữ liệu theo instance tối ưu hóa cách biểu đạt khác biệt nhỏ trong một tập hình học đồng nhất. Chọn theo phạm vi sở hữu, rồi xác minh bằng chứng và đo chi phí, thay vì chọn theo tên công nghệ.

## Tài liệu tham khảo

Các liên kết dưới đây hỗ trợ API và khái niệm; kiến trúc bảo tàng, bảng giá trị, validator và ma trận nghiệm thu là thiết kế thực hành của bài. Kiểm tra bộ chọn phiên bản trên trang khi áp dụng cho dự án.

- [Instanced Materials](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine): phân biệt Material Instance và thay đổi tham số lúc chạy.
- [UPrimitiveComponent, Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent?application_version=5.5): chữ ký CreateDynamicMaterialInstance và phạm vi material element.
- [MID: K2_GetScalarParameterValue, 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Materials/UMaterialInstanceDynamic/K2_GetScalarParameterValue?application_version=5.5): đối chiếu getter scalar được dùng trong Blueprint.
- [Instanced Static Mesh Component](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-static-mesh-component-in-unreal-engine): mô hình nhiều bản sao, material dùng chung và dữ liệu tùy chỉnh.
- [Set Num Custom Data Floats, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/SetNumCustomData-?application_version=5.5): cấp số phần tử và tác động reset giá trị.
- [Set Custom Data Value](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Components/InstancedStaticMesh/SetCustomDataValue): các đầu vào instance index, custom data index, value, cờ dirty và kết quả.
- [Add Instance, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/AddInstance?application_version=5.5) và [Get Instance Transform, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5): địa chỉ trả về và không gian transform.
- [Storing Custom Data in Materials Per-Primitive](https://dev.epicgames.com/documentation/unreal-engine/storing-custom-data-in-unreal-engine-materials-per-primitive): phạm vi CPD, chỉ số và cách material đọc dữ liệu.
- [Hướng dẫn của Epic staff về PerInstanceCustomData và VertexInterpolator](https://dev.epicgames.com/community/learning/tutorials/wdMm/unreal-engine-deterministic-replacement-for-material-perinstancerandom-for-ndisplay): tham khảo đường chuyển dữ liệu từ material expression; bài hiện tại không dùng random.
- [Material Parameter Expressions](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-parameter-expressions-in-unreal-engine): phân biệt tham số runtime và lựa chọn tĩnh của material.
