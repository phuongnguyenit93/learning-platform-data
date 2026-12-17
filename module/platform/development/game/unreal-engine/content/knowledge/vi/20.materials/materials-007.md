# Dùng decal và kỹ thuật pha trộn bề mặt theo mục tiêu hình ảnh

> **Trọng tâm:** Chọn cách thêm chi tiết theo việc chi tiết đó phải làm gì trong hình ảnh: biển thông tin cần đọc rõ ở một vị trí, còn chuyển sắc và độ nhám của nền cần thuộc về chính vật liệu. Bài thực hành xây một góc trưng bày bảo tàng ảo bằng Material Editor và Decal Actor, không cần ảnh tải ngoài hay mã C++.
>
> **Nguyên tắc:** Tách ba câu hỏi “đặt ở đâu”, “tác động lên thuộc tính nào” và “pha trộn bằng phép gì”. Một biểu tượng nhìn mờ không đồng nghĩa với opacity sai; nó còn có thể bị sai hướng chiếu, sai kích thước, sai lớp tiếp nhận hoặc đơn giản quá nhỏ trong khung hình.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết một yêu cầu hình ảnh đủ rõ để lựa chọn decal chiếu, lớp pha trong material hoặc hình học riêng.
2. Phân biệt alpha dùng để trộn hai giá trị trong graph với Opacity của decal và Blend Mode của toàn material.
3. Dựng hai hàm mặt nạ hình học, ghép biểu tượng thông tin và một mảng bạc màu trang trí hoàn toàn bằng node.
4. Kết nối cùng một trọng số cho màu và độ nhám khi hai thuộc tính thuộc cùng một lớp bề mặt.
5. Đặt decal có hướng, phạm vi và mặt nhận xác định; cô lập được lỗi hình dạng khỏi lỗi projection.
6. So sánh ba mẫu nền bằng quy trình quan sát có đối chứng, xử lý chồng lớp theo yêu cầu chứ không theo cảm tính.
7. Bàn giao asset, giá trị tham số, ca nghiệm thu và giới hạn kiểm chứng mà không biến dự đoán thành kết quả chạy thật.

## 1. Bối cảnh, phiên bản và sản phẩm cần tạo

Trong một bảo tàng ảo, ba bệ trưng bày cùng kích thước cần được nhìn như một bộ thiết kế thống nhất. Bệ A là đối chứng màu trơn. Bệ B có mảng chuyển màu rộng và thay đổi độ nhám tương ứng. Bệ C dùng nền như B, thêm biểu tượng thông tin dạng vòng tròn có chữ “i” cách điệu và một mảng bạc màu trang trí ở cạnh. Không có mô phỏng va chạm, tổn hại, dấu vết bạo lực hay tương tác gameplay trong bài.

Sản phẩm là level `L_MuseumSurfaceLab` cùng bộ material nhỏ, đủ để người khác dựng lại từ hướng dẫn. Những con số dưới đây là **đặc tả do bài học chọn**, không phải thông số tối ưu do Epic công bố, không phải kết quả đo. Toàn bộ ảnh chụp và kết quả quan sát được yêu cầu đều do người học tạo khi thực hành; bài không khẳng định đã mở Editor, compile shader, render hay đo GPU.

Hướng dẫn lấy bộ tài liệu Epic **Unreal Engine 5.6** làm mốc giao diện và khái niệm. Chọn một project Desktop dùng đường dựng hình hỗ trợ DBuffer decals; không dùng nhánh mobile hay một cấu hình tùy biến chưa xác nhận hỗ trợ làm mốc đầu tiên. Dùng hệ material truyền thống, chưa bật Substrate cho phòng thí nghiệm này. Ghi phiên bản đầy đủ và cấu hình thực tế của máy vào biên bản. Nếu project đang dùng lựa chọn khác, tạo bản thử độc lập hoặc đối chiếu tài liệu đúng phiên bản trước, không tự đổi cấu hình toàn dự án sản xuất.

Ở đầu buổi, mở Project Settings, tìm “DBuffer Decals”, ghi lại trạng thái thay vì suy từ một project khác. Nếu phải đổi và Editor yêu cầu khởi động lại, lưu project rồi làm theo thông báo; chưa thấy lại cấu hình sau khởi động thì chưa bắt đầu so sánh. Tên mục có thể khác nhẹ theo bản Editor. Các bước còn lại giả định khả năng này đã được xác nhận.

### 1.1. Đầu ra cần giữ

A phải trơn; B có vùng pha; C thêm ký hiệu và trang trí riêng. Nộp ảnh chung, ảnh gần C, graph hai hàm, thông số Actor và bảng nghiệm thu. Biểu tượng mô phỏng này không thay hệ chữ hỗ trợ tiếp cận trong sản phẩm thật.

### 1.2. Quy trình từ ý đồ tới nghiệm thu

```mermaid
flowchart TD
    A[Viết yêu cầu hình ảnh] --> B[Chọn nền và chi tiết cục bộ]
    B --> C[Chốt phiên bản và hỗ trợ DBuffer]
    C --> D[Dựng hai hàm mặt nạ]
    D --> E[Kiểm tra mặt nạ đen trắng]
    E --> F[Tạo material nền có trọng số pha]
    F --> G[Tạo decal biểu tượng và trang trí]
    G --> H[Đặt ba bệ với cùng quy mô]
    H --> I[Hiệu chuẩn hướng UV và hộp chiếu]
    I --> J[Cô lập quyền nhận và kênh đáp ứng]
    J --> K[Quan sát gần trung và góc xiên]
    K --> L{Đạt tiêu chí đã ghi?}
    L -- Chưa --> M[Đổi một biến rồi kiểm tra lại]
    M --> I
    L -- Đạt --> N[Lưu asset và bằng chứng]
```

## 2. Chọn công cụ bằng trách nhiệm của chi tiết

Một lớp màu rộng lặp lại trên mọi bệ thuộc về “công thức bề mặt”. Đặt nó trong material giúp có cùng tham số màu, mask và độ nhám trên các bệ. Biểu tượng thông tin lại có vị trí riêng trong level. Chuyển biểu tượng sang material nền sẽ buộc mỗi bệ mang thêm quyết định bố cục mà chúng không cần. Đó là lý do bài dùng hai cơ chế, không phải vì một cơ chế luôn tốt hơn cơ chế kia.

| Nhu cầu | Lựa chọn khởi đầu | Câu hỏi kiểm chứng trước khi chốt |
|---|---|---|
| Mảng chuyển màu rộng, thuộc thiết kế của bệ | Pha trong material nền | Mask có ổn định khi dùng UV của mesh không? |
| Một ký hiệu cục bộ, gần mặt phẳng | Decal Actor | Hộp chiếu có chỉ chạm mặt cần nhận không? |
| Dải đồ họa ôm qua một cạnh cong | Cân nhắc mesh decal hoặc chỉnh hình học | Có mesh và cách bám mặt phù hợp không? |
| Tấm biển có mép, bề dày, hình bóng | Mesh biển với material riêng | Mép và bề dày có cần xuất hiện trong silhouette không? |
| Vùng pha được người làm cảnh tô thủ công | Có thể cân nhắc vertex color | Mật độ đỉnh và dữ liệu màu có đủ để biểu diễn ranh giới không? |

Epic mô tả mesh decals như lựa chọn cho chi tiết bám hình học thay vì chỉ chiếu phẳng; vì vậy đây là ứng viên để khảo sát cho dải ôm cạnh, không phải một cam kết rằng mọi đường cong sẽ tự đẹp. Bài chính không tạo mesh decal và không suy ra chi phí tương đối giữa các cách trên. Xem [Mesh Decals, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-mesh-decals-in-unreal-engine?application_version=5.6).

Màu đỉnh cũng có thể điều khiển Alpha của Lerp, như [hướng dẫn Vertex Weights của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-texture-blended-material-for-vertex-weights-painting-in-unreal-engine?application_version=5.6). Bài chọn mask UV để không thêm yêu cầu chuẩn bị lưới và tô thủ công vào phép so sánh.

## 3. Ba nghĩa khác nhau của “blend”

### 3.1. Trộn giá trị bên trong graph

Với trọng số `w` trong khoảng 0 đến 1, nội suy tuyến tính được viết:

```text
Lerp(A, B, w) = A * (1 - w) + B * w
w = 0    -> nhận A
w = 1    -> nhận B
w = 0.25 -> 75% A và 25% B
```

Đây là toán của công thức do ta thiết kế. Nó không nói gì về việc một Actor có nhận decal hay không. Với A = 0.20, B = 0.60, w = 0.25, kết quả là 0.30. Nếu đầu ra đang là một kênh màu tuyến tính thì đây là giá trị của kênh đó, không phải số đo độ sáng trên màn hình sau toàn bộ quá trình hiển thị.

Tên node và hành vi các phép toán cơ bản có trong [Math Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6). Các mạng node dưới đây là thiết kế riêng của bài, được ghi dưới dạng công thức và dây nối để có thể đối chiếu độc lập.

### 3.2. Alpha của decal

Mặt nạ hình “i” xác định phần nào của đồ họa được phép tham gia; tham số `OpacitySign` xác định cường độ chung. Bài đặt:

```text
OpacityOutput = Saturate(SymbolMask * OpacitySign)
```

Phép nhân này là quyết định tác giả. Không cần làm cho màu RGB cũng tối đi chỉ để làm decal mờ hơn trong cấu hình Translucent đang dùng. Ngược lại, đem cả nền xanh phủ kín hình vuông vào Base Color mà không đưa mask đúng vào Opacity sẽ làm mất phần trong suốt mong muốn.

### 3.3. Blend Mode không phải phép pha màu trong graph

Blend Mode là thiết lập ở cấp material. Hàm như Blend_Overlay xử lý màu trong graph, không tự tạo decal hay quyền nhận. Bài dùng Lerp để đầu A/B và trọng số rõ ràng; chỉ thay phép pha khi đã viết được mục tiêu và ca đối chứng.

## 4. Chuẩn bị asset và quy ước dữ liệu

Tạo các thư mục trong Content Browser của project thử: `MuseumSurface/Functions`, `MuseumSurface/Materials`, `MuseumSurface/Instances` và `MuseumSurface/Maps`. Đây là cấu trúc đề xuất trong project Unreal thực hành, không phải yêu cầu sửa thư mục dữ liệu bài học. Không chỉnh asset Engine Content; chỉ dùng mesh Cube sẵn có làm hình học tham chiếu.

| Asset cần tạo | Loại | Vai trò |
|---|---|---|
| `MF_Museum_Rect` | Material Function | Hình chữ nhật có viền mềm tính từ UV |
| `MF_Museum_Disk` | Material Function | Hình tròn có viền mềm |
| `M_Museum_Surface_CR` | Material | Nền pha, nhận màu và độ nhám của decal |
| `M_Museum_Surface_C` | Bản sao Material | Đối chứng chỉ nhận màu |
| `M_Museum_Sign` | Material | Decal biểu tượng thông tin |
| `M_Museum_Patina` | Material | Decal mảng bạc màu trang trí |
| `M_Museum_UVProbe` | Material | Decal hiệu chuẩn hai trục UV |
| `MI_Museum_A` | Material Instance | Nền trơn, con của Surface_CR |
| `MI_Museum_B` | Material Instance | Nền pha, con của Surface_CR |
| `MI_Museum_C` | Material Instance | Cùng cấu hình với B |
| `MI_Museum_Sign` | Material Instance | Màu và cường độ ký hiệu |
| `MI_Museum_Patina` | Material Instance | Màu và cường độ trang trí |
| `L_MuseumSurfaceLab` | Level | Nơi bố trí và quan sát |

Bản sao Surface_C chỉ cần khi làm ca kênh đáp ứng. UVProbe là dụng cụ hiệu chuẩn, không phải chi tiết cuối trong cảnh. Sau buổi thực hành có thể giữ nó trong thư mục thử, không để vô tình gán vào biểu tượng cuối.

Quy ước xuyên suốt:

- Đơn vị vị trí của level dùng centimet theo thiết lập thông thường của Unreal; kiểm tra project có thay quy ước đơn vị hay không.
- UV là cặp `(u,v)` không đơn vị; bài sử dụng miền 0–1. Số 0.10 trong mask không có nghĩa là 0.10 cm.
- Màu ghi dưới dạng bộ ba thành phần tuyến tính R, G, B trong khoảng 0–1. Nhập các ô số tuyến tính, không diễn giải các bộ số như mã sRGB hex.
- `HalfSize` là **nửa kích thước** của hình chữ nhật trong công thức của bài. Điều này không định nghĩa lại ý nghĩa của thuộc tính Decal Size trong Editor.
- `Softness` là bề rộng chuyển của công thức mask. Giá trị dương; mọi phép chia dùng mẫu số được chặn tối thiểu 0.001.
- Hình tròn dùng khoảng cách Euclid trong UV. Nếu miền chiếu thành hình chữ nhật ngoài đời, hình tròn UV có thể trông thành ellipse; đừng sửa bán kính để che lỗi tỷ lệ.

### 4.1. Tạo Material Function và cách gọi

Trong Content Browser, tạo Material Function bằng nhóm Materials của menu tạo asset. Thêm các node FunctionInput có đúng tên và loại ở các mục tiếp theo; thêm FunctionOutput tên `Mask`. Lưu sau khi Apply. Kéo asset hàm từ Content Browser vào graph material để có node gọi hàm và nối đủ đầu vào.

Đây là phạm vi sử dụng nhỏ của [Creating and Using Material Functions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-functions-in-unreal-engine?application_version=5.6). Hai hàm do bài tự định nghĩa, không sửa hàm thư viện chung. Với mỗi lần gọi, nối đầy đủ các Constant hoặc Parameter bên ngoài; không phụ thuộc vào giá trị preview bị quên trong hàm.

### 4.2. Kỷ luật nối dây

Trong bảng, X.A là pin A, không phải kênh alpha. RGB là màu; R/G của UV là u/v. Dựng từng nhóm rồi Apply, đừng chờ graph dài mới kiểm tra. Hết lỗi kiểu không chứng minh nối đúng Subtract hoặc Divide.

## 5. Hàm hình chữ nhật: từ đặc tả toán tới dây nối

`MF_Museum_Rect` nhận:

| Input | Loại FunctionInput | Ý nghĩa |
|---|---|---|
| `UV` | Vector2 | Tọa độ điểm đang xét |
| `Center` | Vector2 | Tâm hình |
| `HalfSize` | Vector2 | Khoảng từ tâm tới cạnh theo u, v |
| `Softness` | Scalar | Bề rộng chuyển biên |

Công thức của bài:

```text
delta = abs(UV - Center) - HalfSize
d = max(delta.x, delta.y)
safeSoft = max(Softness, 0.001)
Mask = saturate(0.5 - d / safeSoft)
```

Giá trị âm của `d` nằm phía trong cả hai cặp cạnh. Tại cạnh, d = 0 nên mask = 0.5. Đi vào phía trong một nửa safeSoft, mask đã đạt 1; đi ra ngoài một nửa safeSoft, mask về 0. Đây là chuyển tuyến tính quanh cạnh, không phải một đường biên có đơn vị pixel cố định.

### 5.1. Bảng node bắt buộc

| Mã | Node | Kết nối |
|---|---|---|
| R01 | Subtract | A = UV, B = Center |
| R02 | Abs | Input = R01 |
| R03 | Subtract | A = R02, B = HalfSize |
| R04 | ComponentMask R | Input = R03, chỉ chọn R |
| R05 | ComponentMask G | Input = R03, chỉ chọn G |
| R06 | Max | A = R04, B = R05 |
| R07 | Max | A = Softness, B = Constant 0.001 |
| R08 | Divide | A = R06, B = R07 |
| R09 | Subtract | A = Constant 0.5, B = R08 |
| R10 | Saturate | Input = R09 |
| Output | FunctionOutput Mask | Input = R10 |

Đừng dùng `OneMinus(d / safeSoft)` ở R09; nó tạo một biên khác với đặc tả 0.5 đang dùng. Đừng bật cả B trong ComponentMask của R04/R05. FunctionOutput phải nhận scalar để các phép thử số bên dưới còn đúng.

### 5.2. Ba điểm thử có thể tính trước

Cho Center = (0.5,0.5), HalfSize = (0.20,0.10), Softness = 0.04:

| UV | delta sau R03 | d | Mask kỳ vọng toán |
|---|---|---:|---:|
| (0.5,0.5) | (-0.20,-0.10) | -0.10 | 1 |
| (0.7,0.5) | (0,-0.10) | 0 | 0.5 |
| (0.75,0.5) | (0.05,-0.10) | 0.05 | 0 |

Các con số này là phép tính tay cho graph, không phải mẫu pixel thu từ Editor. Để kiểm tra nhanh, trong một material thử đặt Surface, Opaque, Unlit; gọi hàm bằng các Constant2Vector của bảng, nối Mask vào Emissive Color. Một mặt phẳng mang giá trị đồng nhất ở mỗi lần thử sẽ cho biết có đảo phép trừ hoặc chia không. Đừng dùng giá trị màu cuối sau tonemapping làm thiết bị đo mask 0.5; dùng phép tính để đối chiếu logic và hình để bắt lỗi thô.

Sau thử hằng số, thay UV bằng TextureCoordinate, Coordinate Index = 0, UTiling = VTiling = 1. Khi đó hình chữ nhật phải ở giữa miền. Tài liệu [Coordinates Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinates-material-expressions-in-unreal-engine?application_version=5.6) là điểm tra ý nghĩa các node tọa độ; hệ UV dùng cho decal được kiểm tra riêng ở mục đặt Actor.

## 6. Hàm hình tròn và cách xây biểu tượng

`MF_Museum_Disk` nhận `UV` Vector2, `Center` Vector2, `Radius` Scalar và `Softness` Scalar; đầu ra Mask là Scalar.

```text
delta = UV - Center
distance = length(delta)
d = distance - Radius
safeSoft = max(Softness, 0.001)
Mask = saturate(0.5 - d / safeSoft)
```

| Mã | Node | Kết nối |
|---|---|---|
| D01 | Subtract | A = UV, B = Center |
| D02a | DotProduct | A = D01, B = D01 |
| D02b | SquareRoot | Input = D02a |
| D03 | Subtract | A = D02b, B = Radius |
| D04 | Max | A = Softness, B = 0.001 |
| D05 | Divide | A = D03, B = D04 |
| D06 | Subtract | A = 0.5, B = D05 |
| D07 | Saturate | Input = D06 |
| Output | FunctionOutput Mask | Input = D07 |

Với Center = (0.5,0.5), Radius = 0.2, Softness = 0.04, tâm cho 1, điểm (0.7,0.5) cho 0.5 và điểm (0.75,0.5) cho 0. Đây cũng là các điểm thử logic, không phải kết quả thực nghiệm đã có.

### 6.1. Đặc tả đồ họa “i” không cần font

Biểu tượng gồm một vòng tròn, một chấm và một thân chữ. Ta quy ước trên bản thiết kế 2D rằng v nhỏ ở phía trên ảnh. Sau này hiệu chuẩn Actor sao cho quy ước này xuất hiện đúng ở góc quan sát đã chọn.

| Tên nhóm | Hàm | Center | Kích thước | Softness |
|---|---|---|---|---:|
| Outer | Disk | (0.5,0.5) | Radius 0.38 | 0.012 |
| Inner | Disk | (0.5,0.5) | Radius 0.33 | 0.012 |
| Dot | Disk | (0.5,0.35) | Radius 0.035 | 0.010 |
| Stem | Rect | (0.5,0.55) | HalfSize (0.025,0.115) | 0.010 |

Nối `Outer.Mask - Inner.Mask` qua Saturate thành `Ring`. Nối Max của Ring và Dot thành `RingDot`; Max của RingDot và Stem thành `SymbolMask`. Dùng Max để hợp vùng, không Add rồi hy vọng tổng chưa vượt 1. Cách này tạo một ký hiệu đồ họa tự thân, không cần bản quyền font hoặc ảnh.

Khe giữa Dot và Stem là một phần đặc tả: điểm cuối dưới của Dot gần v = 0.385, còn đầu trên của Stem ở v = 0.435, nên còn khoảng 0.05 UV giữa hai hình trước vùng chuyển mềm. Nếu thân dính chấm, kiểm tra sai Radius, HalfSize hoặc Softness trước khi đổ lỗi cho decal.

### 6.2. Giới hạn lấy mẫu

Mask thủ tục vẫn phải được lấy mẫu để hiển thị. Nét quá nhỏ trong khung có thể khó đọc dù công thức đúng. Kiểm tra gần/trung, kích thước và tương phản trước; không khẳng định một ảnh đẹp bảo đảm mọi cấu hình khử răng cưa.

## 7. Material nền: một trọng số, hai thuộc tính có chủ đích

Tạo `M_Museum_Surface_CR`. Đặt Material Domain = Surface, Blend Mode = Opaque, Shading Model = Default Lit, Use Material Attributes = tắt. Trong nhóm nâng cao tìm Decal Response và chọn **Color Roughness**. Bài không cần normal map. Những tên thuộc tính này có thể tra ở [Material Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6).

Tạo các tham số sau; dùng tên đúng để biên bản của người này đọc được trên project của người khác:

| Tên | Loại | Giá trị mặc định | Nhóm gợi ý |
|---|---|---|---|
| `BaseTint` | Vector Parameter, dùng RGB | (0.18,0.22,0.26) | Surface |
| `BlendTint` | Vector Parameter, dùng RGB | (0.28,0.32,0.34) | Surface |
| `BaseRough` | Scalar Parameter | 0.45 | Surface |
| `BlendRough` | Scalar Parameter | 0.80 | Surface |
| `BlendAmount` | Scalar Parameter | 0.60 | Blend |
| `BlendCenterU` | Scalar Parameter | 0.60 | Blend |
| `BlendCenterV` | Scalar Parameter | 0.50 | Blend |
| `BlendHalfU` | Scalar Parameter | 0.18 | Blend |
| `BlendHalfV` | Scalar Parameter | 0.30 | Blend |
| `BlendSoftness` | Scalar Parameter | 0.14 | Blend |

Thêm TextureCoordinate tên chú thích `UV0`, Coordinate Index 0, tiling hai chiều bằng 1. Dùng AppendVector ghép CenterU vào A và CenterV vào B để tạo Center. Ghép HalfU/HalfV tương tự thành HalfSize. Gọi MF_Museum_Rect, nối UV0, Center, HalfSize và BlendSoftness vào các input tương ứng.

Tạo Multiply nhận Mask và BlendAmount, đưa kết quả qua Saturate thành `Weight`. Tạo hai LinearInterpolate:

```text
ColorMix.A     = BaseTint.RGB
ColorMix.B     = BlendTint.RGB
ColorMix.Alpha = Weight

RoughMix.A     = BaseRough
RoughMix.B     = BlendRough
RoughMix.Alpha = Weight

Main.BaseColor = ColorMix
Main.Roughness = Saturate(RoughMix)
Main.Metallic  = Constant 0
Main.Specular  = Constant 0.5
```

Normal, Emissive Color, Ambient Occlusion và World Position Offset để không nối trong bài này. Không nối Weight vào Opacity của nền. Nền là khối đặc có hai vùng thuộc tính, không phải tấm kính.

### 7.1. Vì sao ghép cả màu và độ nhám?

Trong thiết kế này, vùng màu sáng hơn đại diện cho một lớp hoàn thiện mờ hơn của cùng bệ. Cùng mask cho cả hai là quyết định hình ảnh nhất quán. Nếu chỉ pha màu, ta sẽ có lớp mang màu khác nhưng phản xạ không đổi; điều đó có thể hợp với một lớp mực màu, nhưng không phải đặc tả đã chọn ở đây.

Độ nhám không phải “độ tối”. Hãy dùng ánh sáng và góc nhìn phù hợp để kiểm tra vùng phản xạ, không chỉ so RGB trong một ảnh nhìn thẳng. Khái niệm Base Color, Roughness và Metallic được Epic giải thích trong [Material Inputs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6). Các giá trị trong bài chỉ là khởi điểm nghệ thuật, không được quảng bá như số đo vật liệu ngoài đời.

Kiểm tra số: Rect.Mask = 1, BlendAmount = 0.60 cho Weight = 0.60, RoughMix = **0.66**, ColorMix = (0.24,0.28,0.308). Đây là giá trị công thức nền, không phải màu pixel cuối.

### 7.2. Tạo các instance đối chứng

Tạo Material Instance từ Surface_CR bằng menu của asset và đặt đúng tên A, B, C. Tham số của instance chỉ xuất hiện khi graph gốc đã dùng Parameter; bật ô override ở từng giá trị cần thay. Quan hệ cha/con và cách tham số hóa có ở [Material Instances, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6).

- A: override BlendAmount = 0; các giá trị khác theo mặc định.
- B: override BlendAmount = 0.60; các giá trị khác theo mặc định.
- C: giống B hoàn toàn ở thời điểm ban đầu.
- Không chỉnh BaseTint riêng cho C chỉ vì decal trên C trông chưa rõ; làm vậy sẽ phá đối chứng B/C.

Nếu muốn kiểm tra giới hạn trọng số, dùng bản thử của B: BlendAmount = 1 cho toàn bộ sức nặng của vùng mask, 0 cho nền thuần A. Đặt 2 không phải cách “tăng thêm lớp”: Weight đã Saturate. Ghi nhận quyết định chặn này để người chỉnh instance không tưởng tham số tăng vô hạn.

## 8. Hai decal riêng: biển thông tin và bạc màu trang trí

Theo [Decal Materials, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/decal-materials-in-unreal-engine?application_version=5.6), cấu hình cơ sở ở đây dùng Material Domain **Deferred Decal**, Blend Mode **Translucent**. Không chọn Modulate làm lối tắt cho phép nhân nền trong DBuffer. Không thêm custom DBuffer blending vào bài chính.

### 8.1. M_Museum_Sign

Tạo material mới, đặt hai thuộc tính trên rồi xây các nhóm Outer, Inner, Dot và Stem như mục 6. Tất cả cùng dùng một TextureCoordinate với tiling 1. Nối thành SymbolMask đúng thứ tự. Tạo:

| Parameter | Loại | Mặc định |
|---|---|---|
| `SignTint` | Vector, dùng RGB | (0.06,0.32,0.42) |
| `OpacitySign` | Scalar | 1.00 |
| `SignRough` | Scalar | 0.65 |

Nối SignTint.RGB vào Base Color. Nối Multiply(SymbolMask, OpacitySign) qua Saturate vào Opacity. Nối SignRough qua Saturate vào Roughness. Nối Constant 0 vào Metallic và Constant 0.5 vào Specular nếu các pin được cung cấp ở cấu hình đang dùng; không tìm cách ép bật một pin đã bị domain vô hiệu hóa. Không nối Normal, Emissive hay AO. Apply, Save, tạo MI_Museum_Sign và dùng các giá trị mặc định.

Lý do nối độ nhám một cách tường minh là để biểu tượng không có một thuộc tính nền ngầm mà người bàn giao không ghi lại. Nếu thiết kế chỉ cần màu, dùng receiver Color ở ca riêng bên dưới. Không suy rằng “không nối pin” đồng nghĩa “luôn giữ nguyên thuộc tính của mặt nhận” trên mọi cấu hình.

Giữ SymbolMask thành nhóm riêng để debug. OpacitySign = 0 phải loại tác động decal này mà không xóa mảng pha thuộc nền.

### 8.2. M_Museum_Patina

Đây là lớp bạc màu có tính trang trí trên bệ bảo tàng, không mô phỏng nguyên nhân gây hư hại. Tạo material decal mới với cấu hình giống Sign; không Duplicate rồi để sót các node biểu tượng không dùng. Gọi Disk hai lần:

| Nhóm | Center | Radius | Softness |
|---|---|---:|---:|
| PatchA | (0.36,0.48) | 0.19 | 0.09 |
| PatchB | (0.58,0.56) | 0.12 | 0.07 |

Dùng Max(PatchA.Mask, PatchB.Mask) thành `PatinaMask`. Đầu vào UV đều là TextureCoordinate 0, tiling 1. Tạo ba Parameter:

```text
PatinaTint  = Vector (0.34, 0.30, 0.24), dùng RGB
PatinaRough = Scalar 0.85
OpacityPatina = Scalar 0.22
```

Nối PatinaTint vào Base Color; Saturate(PatinaRough) vào Roughness; Saturate(PatinaMask × OpacityPatina) vào Opacity. Metallic = 0 và Specular = 0.5 khi pin khả dụng; các pin còn lại không nối. Tạo MI_Museum_Patina sau Apply và Save.

Ở đây PatinaMask quyết định đường bao, còn OpacityPatina quyết định cường độ. Muốn lớp này rộng hơn, đổi bán kính hoặc phạm vi chiếu. Tăng opacity không làm lớp rộng đúng nghĩa, chỉ làm các mẫu ở biên dễ thấy hơn. Muốn vùng trang trí mờ hơn mà vẫn giữ một số cạnh rõ, cần thay thiết kế mask, không tăng/giảm mọi thông số cùng lúc.

### 8.3. M_Museum_UVProbe

Tạo một decal material thử cùng domain/blend. TextureCoordinate đi qua ComponentMask R và G. AppendVector của R vào A, G vào B, sau đó AppendVector với Constant 0 để tạo bộ ba (u,v,0). Nối bộ ba vào Base Color. Opacity = 1, Roughness = 0.65. Probe tạo chuyển màu hai trục: hướng tăng đỏ là tăng u, hướng tăng xanh lá là tăng v.

Chụp Probe trước khi thay material trên cùng Actor thành MI_Museum_Sign. Không giữ một decal gradient chồng bên dưới trong ảnh cuối.

## 9. Dựng level có thể lặp lại

Tạo level mới với một sàn và ánh sáng cơ bản nhìn được các mặt trên của bệ; lưu vào Maps với tên đã định. Nếu dùng level mẫu có sẵn ánh sáng, ghi tên mẫu và không thay đèn giữa ảnh A/B/C. Không cần import environment, bật hệ mô phỏng hay tạo nhân vật.

Dùng mesh Cube chuẩn có cạnh gốc 100 cm. Kiểm tra asset đang chọn đúng Cube này; nếu mesh nguồn khác kích thước, thay scale cho đúng kích thước đích rồi ghi rõ thay đổi. Ba bệ dùng rotation (0,0,0), scale (4,4,0.2), vì vậy kích thước đích mỗi bệ là 400 × 400 × 20 cm.

| Actor | Location X,Y,Z | Material |
|---|---|---|
| `Plinth_A` | (-500,0,90) | MI_Museum_A |
| `Plinth_B` | (0,0,90) | MI_Museum_B |
| `Plinth_C` | (500,0,90) | MI_Museum_C |

Mặt trên của ba bệ ở z = 100 cm theo kích thước này. Không bắt buộc sàn chạm đáy bệ; hình học ở đây là mẫu thí nghiệm, không phải thiết kế nội thất hoàn thiện. Dùng một sàn rộng trung tính; tránh sàn có họa tiết mạnh gây nhiễu nhận xét về độ nhám.

### 9.1. Đèn và góc quan sát

Chọn một Directional Light chiếu xiên xuống các mặt trên, một Sky Light hoặc nguồn lấp phù hợp với project. Giá trị cường độ phụ thuộc hệ thống ánh sáng hiện có; ghi lại số thực dùng thay vì chép một con số rồi đảm bảo hình giống trên mọi máy. Không đưa nguồn Emissive vào biểu tượng để làm nó “luôn sáng” trong bài này.

Tạo ba bookmark hoặc Camera Actor chỉ dùng quan sát:

1. **Tổng thể:** thấy cả ba bệ cùng lúc, mặt trên đủ lớn để so vùng pha.
2. **Trung:** nhìn riêng bệ C, toàn bộ mặt trên và khoảng trống quanh ký hiệu.
3. **Xiên gần:** thấy mặt trên C dưới góc nghiêng để đánh giá biến dạng hình và sự khác biệt phản xạ.

Camera tổng thể có thể bắt đầu tại (0,-1400,1200), nhìn về (0,0,100). Điều chỉnh bố cục rồi ghi Location, Rotation, FOV và kích thước viewport; dùng cùng bookmark cho từng cặp trước/sau.

Giữ phơi sáng ổn định và ghi cấu hình. Không đổi đồng thời camera, đèn và phơi sáng rồi gán mọi khác biệt cho material.

## 10. Đặt Actor: vị trí, hướng chiếu và tỷ lệ là ba phép thử riêng

Tạo Decal Actor bằng Place Actors, tìm “Decal”. Đổi tên `Decal_Sign_C`. Điền Location = (450,-30,104), Rotation khởi đầu Pitch = -90, Yaw = 0, Roll = 0, Actor Scale = (1,1,1). Trong thành phần Decal, đặt Decal Size X = 12, Y = 80, Z = 80. Đây là **giá trị trường Editor** để bắt đầu, không phải một khẳng định rằng mỗi giá trị là kích thước đầy đủ hay nửa kích thước của mọi giao diện khác.

Gán M_Museum_UVProbe trước. Bật hiển thị bounds bằng việc chọn Actor, nhìn mũi tên và hộp dây. Điều kiện phải thỏa là mũi tên chỉ xuống mặt trên C, mặt đó đi qua bên trong hộp, không nằm đúng sát biên sâu. Nếu transform ban đầu không cho điều kiện đó trên Editor đang dùng, xoay theo mũi tên cho đúng và ghi transform cuối. Mốc hình học quan sát là quyết định, không phải học thuộc một dấu Pitch.

Ý nghĩa size và các trường fade có thể tra ở [UDecalComponent, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UDecalComponent?application_version=5.5). Tham chiếu API này là nhánh 5.5 để tra tên trường, còn quy trình chính bám tài liệu 5.6; không dùng nó làm bằng chứng project đang chạy bản 5.5.

### 10.1. Hiệu chuẩn UV bằng một phép đổi có thể giải thích

Từ camera trung, quan sát gradient Probe. Xác định hướng tăng đỏ và tăng xanh lá trên mặt bệ. Xoay decal quanh hướng chiếu từng bước 90 độ, luôn kiểm tra mũi tên vẫn hướng xuống, cho tới khi hướng tăng v đi về phía cạnh gần camera trung. Khi đó vùng v = 0.35 của chấm sẽ nằm phía trên thân trong bố cục camera đã chọn.

Không cần ép hướng u vì biểu tượng cuối đối xứng ngang; vẫn ghi hướng u để lần sau không đoán. Nếu camera trung nằm phía Y âm nhìn về bệ thì cạnh gần thường là cạnh Y âm, nhưng hãy dùng cạnh thấy trong khung hình làm chuẩn. “Trên” và “dưới” trong ảnh không tự đồng nhất với trục Z của thế giới khi decal nằm trên mặt bàn.

Thay Probe bằng MI_Museum_Sign trên cùng Actor. Không đổi scale khi thay. Kết quả mong đợi là vòng tròn chứa dấu chấm tách thân, không một ô vuông gradient. Nếu ký hiệu biến mất còn Probe từng hiện, phần cần soi trước là material Sign, mask, instance và dây Opacity; điều đó đã thu hẹp đáng kể phạm vi lỗi.

### 10.2. Tỷ lệ và chiều sâu

Giữ hai cạnh ngang của hộp chiếu bằng nhau để tránh biến vòng thành ellipse ngoài ý muốn. Kiểm tra bằng mặt nhìn vuông góc với bệ hoặc nhìn từ Top: ở camera xiên, vòng tròn phối cảnh vốn có thể trông dẹt. Đừng sửa sai một thứ chưa phải lỗi bằng cách kéo decal thành hình chữ nhật bù cho một góc máy.

Với vị trí tâm z = 104, mặt nhận z = 100 phải ở trong chiều sâu hộp. Chỉ tăng trục sâu khi bounds chứng minh nó chưa cắt mặt; không nới toàn bộ hộp hàng chục lần để “chắc ăn”. Bài muốn ký hiệu cục bộ ở vùng giữa của bệ, không chiếu xuyên khắp căn phòng.

Giá trị Decal Size được nhập tách với Actor Scale vì dễ lưu biên bản. Nếu vô tình Scale Actor = 2 rồi lại giảm size bằng một nửa, hình hiện tại có thể trông tương tự nhưng ý nghĩa tham số đã khác. Đưa Scale về 1 trước khi lập cấu hình chuẩn. Đừng diễn giải các raw size thành diện tích màn hình hoặc chi phí kết xuất.

### 10.3. Đặt lớp trang trí

Tạo `Decal_Patina_C` tại (610,90,104), Scale = 1, hướng chiếu xuống như Sign. Decal Size X = 12, Y = 55, Z = 55; gán MI_Museum_Patina. Giữ hai footprint tách nhau trong cấu hình gốc. Nếu chúng chạm do giao diện size hoặc transform khác, nhìn Top và dịch Patina nhẹ về góc trống của C; ghi lại tọa độ cuối trước ca nghiệm thu.

Bản chuẩn yêu cầu không chồng vùng mask của Patina và Symbol, nên hướng quay Patina không cần trùng Sign. Có thể dùng cùng hướng để giảm số biến ban đầu. Một vùng bạc màu nhẹ đủ xuất hiện ở ảnh gần; đừng tăng OpacityPatina ngay chỉ vì ảnh tổng thể chưa rõ. Nó không có nhiệm vụ tranh sự chú ý với ký hiệu thông tin.

### 10.4. Quyền nhận và kênh đáp ứng

Trên mesh của bệ C, bật **Receives Decals**. Tắt thuộc tính này trên những vật trang trí không muốn nhận nếu chúng đi vào thể tích chiếu. Trong material nền, **Decal Response** quyết định nhóm thuộc tính nhận; cấu hình Color Roughness còn liên quan specular/metallic, không chỉ riêng một thanh roughness. Bài dùng bề mặt phi kim và không có normal decal.

Đây là hai cửa khác nhau. Chụp Details đúng đối tượng; một mesh tắt nhận không chứng minh cả project không hỗ trợ decal.

## 11. Tạo đối chứng và nghiệm thu theo từng tầng

Không bắt đầu bằng câu “đẹp chưa?”. Bắt đầu bằng “mặt nạ đúng chưa?”, rồi “lớp có tới đúng mặt chưa?”, sau đó mới “nó có phục vụ bố cục không?”. Chỉ sửa tầng sau khi tầng trước đã có cơ sở. Các trạng thái dưới đây là **kỳ vọng**; chỉ đánh dấu Pass sau khi tự chạy trên project thực tế.

### 11.1. Tầng một: đúng công thức và đúng asset

Kiểm tra các hàm bằng các điểm thử đã cho. Kiểm tra graph Sign có đúng bốn hình sơ cấp và ba phép ghép: trừ vòng trong khỏi vòng ngoài, Max với chấm, Max với thân. Kiểm tra MI_Sign thực sự có parent M_Sign, không phải Probe hay Patina. Tên giống nhau không thay cho kiểm tra parent và slot.

Bệ A phải dùng instance riêng với BlendAmount = 0; B và C phải giống nhau nếu ẩn hai decal của C. Nếu C vẫn khác B khi decal đã ẩn, dừng thử decal và tìm khác biệt material, transform, ánh sáng hoặc góc nhìn. Một phép đối chứng thất bại không được “sửa” bằng bù màu cho C.

### 11.2. Tầng hai: đúng vị trí và phạm vi

Từ Top hoặc góc gần vuông góc, xác nhận vòng không kéo méo bởi footprint. Từ góc xiên, xác nhận đồ họa bám mặt, không là một tấm hình học có mép nổi. Chọn Actor để chụp bounds: dấu chiếu ở vùng an toàn trong bề mặt, không cắt mép.

Để thử quyền nhận một cách độc lập, đặt thêm một cube nhỏ thử nghiệm tên `Probe_Receiver` gần góc bệ C, không chặn toàn biểu tượng. Chỉ dùng nó cho ca kiểm tra: cho một phần cube giao vùng chiếu, bật rồi tắt Receives Decals trên chính cube; không động vào bệ C. Sau ca đó xóa cube thử hoặc ẩn khỏi cấu hình chuẩn và ghi việc phục hồi. Không lấy ảnh khi cube thử đang che hết ký hiệu làm ảnh bàn giao.

### 11.3. Tầng ba: đúng thứ bậc thị giác

Ở bookmark trung, ký hiệu phải có chấm và thân phân biệt, vòng còn liên tục, vùng bạc màu không lấn vào ký hiệu. Ở tổng thể, A/B/C phải đọc được như ba biến thể cùng họ vật liệu; C không trở thành một vật phát sáng hay một bức tranh màu tương phản không liên quan.

Ở góc xiên gần, tìm sự thay đổi bề mặt của vùng pha trong B và sự thay đổi cục bộ của Patina ở C. Nếu không thấy chênh độ nhám, trước tiên xem có vùng phản xạ phù hợp để quan sát không. Một mặt được chiếu rất đều, không có tín hiệu phản xạ rõ, không phải môi trường tốt để kết luận về khác biệt roughness.

### 11.4. Bảng ca nghiệm thu độc lập

| Mã | Chuẩn bị và thao tác duy nhất | Kỳ vọng cần đối chiếu | Nếu không đạt, kiểm tra trước |
|---|---|---|---|
| AC01 | Giữ A BlendAmount = 0, không gán decal cho A | A không có mảng pha hay biểu tượng | Instance và Actor material slot |
| AC02 | Trên B đổi BlendAmount 0 → 0.60 | Vùng mask có thay màu/nhám, ngoài mask giữ nền | Weight, Alpha và input A/B |
| AC03 | Ẩn cả hai decal C, so B/C cùng thiết lập | Hai nền có cùng công thức, không khác do tham số | Parent và override của C |
| AC04 | Bật Sign, Patina vẫn ẩn | Chỉ biểu tượng xuất hiện trong footprint Sign | Material Sign và Opacity |
| AC05 | Đổi OpacitySign 1 → 0 | Biểu tượng biến mất, vùng pha của C còn | Có đưa mask vào nền nhầm không |
| AC06 | Khôi phục Sign = 1; bật Patina = 0.22 | Trang trí chỉ ở vùng riêng đã chọn | Vị trí/bounds và mask Patina |
| AC07 | Tắt Receives Decals trên C rồi bật lại | Decal trên C bị loại khi tắt, nền pha không mất | Đúng mesh component được chọn |
| AC08 | Cho cube thử giao hộp chiếu, tắt nhận trên cube | Chỉ cube thử đổi hành vi, C vẫn nhận | Thuộc tính đối tượng và thể tích |
| AC09 | Dùng Surface_C chỉ nhận Color cho bản thử | Màu decal còn; đáp ứng roughness không như bản CR | Đã đổi đúng parent/receiver chưa |
| AC10 | Quan sát Top, trung và xiên đã lưu | Phân biệt méo do góc nhìn và do footprint | Scale và tỷ lệ các cạnh chiếu |
| AC11 | Lưu, đóng mở lại level thử | Asset reference và tham số không bị thất lạc | Save All, level đúng, reference đúng |

Với AC09, Duplicate M_Museum_Surface_CR thành M_Museum_Surface_C, chỉ đổi Decal Response từ Color Roughness sang Color. Tạo một instance thử từ bản C với đúng các giá trị của MI_Museum_C rồi gán tạm vào bệ C. Giữ nguyên tất cả đèn, Actor và decal. Kết thúc ca thì trả lại MI_Museum_C để ảnh chuẩn dùng CR. Không sửa chung material cha của A/B/C ngay giữa một ca.

Ca AC09 không yêu cầu màu ảnh cuối trùng từng pixel, vì thay đổi nhóm thuộc tính có thể tác động cách bề mặt được chiếu sáng. Mục tiêu là xác nhận quyền áp dụng các thuộc tính được cấu hình có chủ đích, bằng graph và quan sát phù hợp, không khẳng định một phép lấy màu ảnh đơn lẻ chứng minh toàn bộ pipeline.

## 12. Chồng lớp: thử có kiểm soát, không thiết kế bằng may rủi

Bản chuẩn tránh chồng ký hiệu và bạc màu vì nội dung thông tin có ưu tiên. Tuy nhiên, cần hiểu chuyện gì xảy ra khi người làm cảnh vô tình xếp chúng lên nhau. Tạo bản sao level thử riêng để không mất bố cục chuẩn; dịch Patina sang tâm Sign, không đổi material, màu và opacity cùng lúc.

Trên Decal Actor, Sort Order lớn hơn là lớp có ưu tiên hiển thị sau. Trong bản thử, đặt Patina = 0, Sign = 10; quan sát vùng giao. Sau đó đổi Sign = -10, giữ Patina = 0; chụp lại cùng camera. Đây là thử thứ tự, không phải lời hứa rằng mọi lớp sẽ cộng như bảng vẽ 2D với mọi đường dựng hình.

Nếu cả hai có cùng Sort Order, không dùng tình cờ của lần xem hiện tại làm quy tắc thiết kế. Đặt quan hệ ưu tiên rõ hoặc đưa hình vào cùng một graph để tự định nghĩa hợp vùng. Nhưng trước khi ghép, hỏi xem hai lớp có thật sự phải đi cùng nhau trên mọi vị trí không; ghép sẽ làm mất tính độc lập của hai Actor.

### 12.1. Khi nào gộp vào một decal?

Nếu biểu tượng và trang trí luôn đi cùng, có thể thiết kế một graph tổng hợp với ưu tiên rõ. Việc này cần công thức màu, alpha, roughness và ca biên riêng; nối Add hai màu chưa đủ. Giữ hai Actor khi chúng vẫn cần bố cục độc lập.

### 12.2. Không nhầm custom DBuffer với phép chồng lớp thông thường

Nếu khảo sát DBuffer Material Expressions và ApplyDBuffer, hãy đọc phần tương ứng trong tài liệu Epic: logic tùy biến nằm ở receiver và cần tránh áp dụng hai lần; ví dụ legacy có giới hạn overlap. Đó không phải cấu hình đang thực hành. Bài giữ receiver tiêu chuẩn để chỉ một biến khó xuất hiện ở mỗi ca thử. Không cài logic tùy biến rồi dùng kết quả của nó để bác bỏ ca baseline chưa được dựng đúng.

## Sản phẩm mẫu

### Kịch bản đầu-cuối: bàn giao góc bảo tàng cho người làm cảnh khác

Đầu vào là ba bệ 400 × 400 × 20 cm, bộ màu và tham số ở mục 7–8, cùng yêu cầu: A trơn, B có vùng pha màu/nhám, C dùng nền giống B nhưng có ký hiệu thông tin và một mảng bạc màu trang trí riêng. Người nhận cần mở đúng `L_MuseumSurfaceLab`, nhận ra trách nhiệm của từng lớp và lặp lại phép đối chứng mà không hỏi tác giả đã sửa ngầm gì. Đây là **đặc tả bàn giao và kế hoạch kiểm chứng**, không phải báo cáo một project đã chạy.

Đầu ra hoàn chỉnh của case gồm bộ asset ở mục 4, hai graph hàm theo bảng dây nối mục 5–6, material nền cùng hai decal ở mục 7–8, bố cục/transform mục 9–10 và bộ AC01–AC11. Các thành phần không phải những snippet thay thế cho nhau: thiếu graph thì không dựng lại được mask; thiếu transform cuối thì không biết hiệu chuẩn đã thay đổi gì; thiếu cấu hình receiver thì ảnh ký hiệu chưa nói được kênh nào được phép áp dụng.

| Chặng bàn giao | Thao tác theo đặc tả | Dấu vết phải có trong sản phẩm nộp | Điều kiện chuyển chặng |
|---|---|---|---|
| Chốt điều kiện đầu vào | Ghi phiên bản thực, đường dựng hình, trạng thái DBuffer; giữ bản thử độc lập | Dòng cấu hình trong biên bản, tên map chuẩn | Cấu hình hỗ trợ baseline đã được người học xác nhận; nếu chưa, dừng nhánh so sánh |
| Dựng công thức | Tạo Rect/Disk, đối chiếu điểm thử, nối Weight chung vào hai Lerp của nền | Graph đủ input/output; phép tính mask và roughness ghi riêng với quan sát | Không còn nhầm HalfSize, thứ tự Subtract/Divide và Alpha |
| Dựng cấu hình chuẩn | Gán A/B/C đúng instance, hiệu chuẩn Probe rồi thay bằng Sign, đặt Patina tách vùng | Ảnh tổng thể, Top, trung; Details hai decal; parent và override cuối | B/C cùng nền khi ẩn decal; ký hiệu chỉ nằm ở vùng được chọn |
| Thử từng biến | Thực hiện AC01–AC11 theo từng ca; thử overlap trên bản sao level | Mỗi mã ca có biến thay, kỳ vọng, quan sát, bằng chứng và kết luận riêng | Không suy kết quả ca chưa làm từ một ảnh của ca khác |
| Phục hồi và giao | Trả receiver CR, Sign = 1, Patina = 0.22; bỏ Probe/cube thử khỏi cấu hình chuẩn; lưu và kiểm tra mở lại | Biên bản cuối, ảnh cấu hình chuẩn, danh sách ca chưa thử | Người nhận phân biệt được baseline, bản thử và giới hạn bàn giao |

Giá trị trong bảng là đích của bài thực hành; chỉ điền Pass bằng quan sát do người học tạo. Trong một bàn giao chỉ có tài liệu thiết kế, cột kết luận phải giữ “Chưa thử” cho các ca Editor, dù công thức tay đã tính đúng.

### Phân tích các quyết định thiết kế

1. **Nền và ký hiệu có vòng đời chỉnh sửa khác nhau.** Nền pha nằm trong material để B/C dùng chung công thức; Sign đặt bằng Actor để người làm cảnh chỉnh vị trí mà không thay graph nền. Chọn cách này để sửa bố cục không làm mất phép đối chứng, không phải để tuyên bố nhanh hơn một kỹ thuật khác.
2. **Mask và cường độ được lưu tách biệt.** SymbolMask/PatinaMask mô tả đường bao; OpacitySign/OpacityPatina mô tả mức đóng góp. Nhờ vậy AC05 thử được việc bỏ Sign trong khi lớp pha vẫn còn, thay vì vô tình xóa cả chi tiết thuộc nền.
3. **Hai Lerp dùng cùng Weight theo ý đồ lớp hoàn thiện.** Với vùng pha của B/C, màu và roughness biểu diễn cùng một vùng thiết kế. Đầu vào cụ thể và phép tính 0.66 ở mục 7 là mốc kiểm logic; ảnh có ánh sáng là bằng chứng nhìn khác loại, không được tráo hai thứ.
4. **Baseline tách vùng trước, overlap thử sau.** Sign là thông tin nên Patina không được tranh chỗ trong cấu hình chuẩn. Bản sao overlap giữ nguyên baseline và cho phép giải thích thứ tự lớp; một số Sort Order không thay thế yêu cầu đọc được biểu tượng.

### Nhánh ngoại lệ và tiêu chí chấp nhận bàn giao

Nếu project không xác nhận được điều kiện DBuffer của bài, không tự bật/tắt nhiều thiết lập của project sản xuất để cố đạt ảnh mẫu. Lưu cấu hình đã quan sát, ghi nhánh chưa áp dụng và dùng project thử phù hợp hoặc tra đúng tài liệu phiên bản trước khi tiếp tục; bộ AC của baseline hiện tại vẫn là **Chưa thử**, không đổi sang Pass bằng suy luận. Nếu chỉ một ca như AC09 chưa có bằng chứng, giữ nguyên phần đã có nhưng gắn giới hạn riêng cho ca đó, không che thiếu hụt bằng ảnh tổng thể.

Một ngoại lệ về hình ảnh được xử lý khác: nếu Top cho vòng đúng nhưng góc xiên trông dẹt, quay lại đối chiếu hai bookmark trước khi đổi scale. Nếu Top cũng sai, sửa tỷ lệ footprint ở bản thử rồi ghi lại transform cuối. Nhánh này giữ nguyên công thức hình tròn; nó không cho phép bù UV để hợp duy nhất một camera.

Người nhận đánh giá **đạt về cấu trúc bàn giao** khi tìm được đủ asset/graph, bộ tham số và trạng thái từng AC; **đạt về kết quả thực hành** chỉ khi các ca bắt buộc đã có bằng chứng phù hợp. Hai kết luận phải ghi riêng. Không có bước nào trong case này tự chứng minh compile shader, bản đóng gói hay hiệu năng GPU.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Hệ quả nếu sửa nhầm | Cách xử lý tối thiểu |
|---|---|---|---|
| Cả Probe và Sign đều không hiện | Hướng/hộp chiếu, quyền nhận, hỗ trợ cấu hình | Tăng opacity không giải quyết được | Thử Probe trên một mặt phẳng nhận rõ, nhìn bounds |
| Probe hiện nhưng Sign không hiện | Sai asset, mask về 0, tham số OpacitySign | Đổi đèn che lấp lỗi graph | Giữ Actor, kiểm tra SymbolMask và instance |
| Hiện một ô vuông màu đặc | Opacity đang là Constant 1 thay vì mask | Giảm tint làm ô vuông nhạt chứ không mất | Nối mask × cường độ vào đúng Opacity |
| Chấm dính thân | Sai kích thước hình hoặc viền quá mềm | Tăng tương phản không phục hồi khe | Đối chiếu Center/Radius/HalfSize và thử mask |
| Vòng méo ngay khi nhìn Top | Tỷ lệ ngang của hộp hoặc Actor Scale | Bù UV làm mọi instance khác khó hiểu | Đưa Scale về 1 và kiểm tra footprint vuông |
| Vòng chỉ dẹt khi nhìn xiên | Hiệu ứng phối cảnh có thể bình thường | Kéo bù làm góc vuông bị méo | So với Top trước khi sửa |
| Biểu tượng quay ngược trong ảnh | Quy ước v chưa hiệu chuẩn | Đổi vị trí Dot trong hàm phá thiết kế 2D | Dùng Probe và xoay Actor quanh hướng chiếu |
| Bệ B thay cả ngoài vùng định pha | Mask hoặc trọng số sai | Đổi màu A để bù làm mất đối chứng | Kiểm tra UV, phép trừ và Alpha của Lerp |
| Bệ C khác B dù đã ẩn decal | Khác parent/override hoặc điều kiện nhìn | Kết luận decal thay toàn cảnh không có cơ sở | Phục hồi hai instance giống nhau rồi thử lại |
| Roughness không cho hiệu ứng như mong | Receiver Color, ánh sáng không phù hợp hoặc sai dây | Bật thêm normal tạo một bài toán khác | So CR/C, nhìn graph và góc phản xạ |
| Decal chạm vật không mong muốn | Vật ở trong thể tích chiếu và đang nhận | Thu nhỏ mask vẫn có thể còn vùng tương tác | Thu gọn bounds hoặc tắt nhận đúng vật |
| Sign và Patina tranh nhau khi chồng | Không có ưu tiên hoặc bố cục sai | Tăng Sort Order mãi mà không giải quyết thiết kế | Dùng hai lớp ưu tiên đơn giản hoặc tách vùng |
| Hình khác sau mở lại | Chưa lưu asset/level hoặc dùng nhầm map | Chụp ảnh mới che mất lỗi bàn giao | Kiểm tra reference, Save All và mở đúng level |
| Người khác không tái hiện được | Thiếu phiên bản, camera, override cuối | Gửi thêm ảnh vẫn thiếu cấu hình | Bổ sung manifest và đánh dấu điều chưa thử |

“Hình mờ” cần phân biệt mờ biên, nhạt màu, bị cắt hay quá nhỏ. Mỗi triệu chứng dẫn tới phép thử khác nhau; không chữa tất cả bằng tăng opacity.

## 13. Biên bản và giới hạn bàn giao

Phân biệt cấu hình chuẩn, thử lỗi và phần chưa kiểm tra. Đặt tên ảnh theo mã ca như `AC05_Opacity_0` và `AC05_Opacity_1`, để biết chúng khác biến nào.

Mẫu biên bản dưới đây là **để trống cho người học điền**, không là nhật ký của lần chạy đã diễn ra:

```text
Project / phiên bản Unreal đầy đủ:
Cấu hình nền tảng và đường dựng hình:
DBuffer Decals đã kiểm tra:
Map chuẩn:
Mesh tham chiếu và kích thước thực:
Material nền / parent instance:
Transform Sign cuối / Decal Size / Actor Scale:
Transform Patina cuối / Decal Size / Actor Scale:
Tham số khác mặc định:
Camera / FOV / kích thước viewport / phơi sáng:
Mã ca:
Biến đã thay:
Kỳ vọng:
Quan sát thực:
Bằng chứng:
Kết luận Pass / Fail / Chưa thử:
Đã phục hồi cấu hình chuẩn:
```

Phải giữ ít nhất ảnh tổng thể, ảnh C ở trung, ảnh Top kiểm tỷ lệ, ảnh graph hai hàm và ảnh Details của hai decal. Với AC07/AC09, giữ cặp ảnh và ghi biến thay đổi. Nếu một ca chưa làm, viết “Chưa thử”, không suy Pass từ một ca khác.

Bài không cung cấp ngân sách GPU hoặc kết luận tối ưu hóa. Không thể suy chi phí từ số Actor đơn thuần, từ việc không dùng texture ảnh, hay từ kích thước node graph nhìn gọn. Muốn kết luận hiệu năng phải có yêu cầu nền tảng, phương pháp đo và dữ liệu trên cấu hình thực; đó là một nhiệm vụ riêng. Trong phạm vi này chỉ cần tránh mở rộng hộp chiếu vô cớ và giữ bộ asset dễ kiểm tra.

Kết quả Editor không chứng minh bản đóng gói hay mọi cấu hình đích. Ghi đúng phạm vi đã thử; nếu chưa có project thực hành, chỉ bàn giao công thức và kế hoạch.

## Bài thực hành

Làm bài tập trên bản sao material hoặc level thử. Giữ baseline để có thể quay lại. Mỗi bài phải nộp lời giải thích và bằng chứng đúng loại, không chỉ một ảnh đẹp không rõ trạng thái.

### BT1. Một lớp mực màu, không đổi độ nhám nền

Đầu vào độc lập: dùng một bệ phẳng có nền Surface_CR, Sign theo bốn hình ở mục 6, OpacitySign = 1 và không có Patina; có bản sao receiver để đổi riêng nhóm đáp ứng. Giữ màu, mask và tham số roughness của nền cố định.

Yêu cầu: thiết kế ký hiệu trên C như lớp mực chỉ tác động màu. Không đổi hình dạng, vị trí hoặc nền pha. Chọn cấu hình receiver phù hợp, ghi thành phần nào của yêu cầu không thể chứng minh chỉ bằng ảnh màu cuối. Nộp graph/Details và một cặp quan sát cùng camera.

### BT2. Chuyển trọng số mà không đổi mask

Cho một điểm có Rect.Mask = 0.75. Trên nền, BaseRough = 0.30, BlendRough = 0.90, BlendAmount = 0.40. Tính Weight và roughness đầu ra. Sau đó dự đoán hai giới hạn khi BlendAmount bằng 0 và 1. Không dùng màu ảnh để thay cho phép tính.

### BT3. Biểu tượng rõ hơn mà không tăng cường độ

Đầu vào độc lập: Sign dùng Outer/Inner radius 0.38/0.33, Dot center (0.5,0.35) radius 0.035, Stem center (0.5,0.55) HalfSize (0.025,0.115); Softness theo bảng mục 6. Không cần kết quả BT1 hoặc BT2.

Giữ OpacitySign = 1 và SignTint không đổi. Ở một bookmark trung mới, khe Dot/Stem không rõ. Đề xuất hai cách sửa thuộc hai tầng khác nhau: một cách thuộc bố cục/kích thước, một cách thuộc graph mask. Chỉ thực hiện từng cách trên một bản thử; so sánh với baseline bằng điều kiện nhìn giống nhau.

### BT4. Không để trang trí lấn ký hiệu

Đầu vào độc lập: một bản sao bố cục C có Sign opacity 1, Patina opacity 0.22, cả hai nhận trên nền CR, camera/đèn giữ cố định. Không đổi graph mask khi thử ưu tiên lớp.

Cố ý chồng Patina lên Sign trong bản sao level. Hãy tạo hai phương án: tách lại vùng bố cục; hoặc duy trì chồng nhưng đặt ưu tiên Sign rõ ràng. Giải thích vì sao Sort Order không thay thế cho một mục tiêu hình ảnh. Phục hồi level chuẩn sau khi nộp bằng chứng.

### BT5. Đổi mô hình tài sản, không đổi mục tiêu hình ảnh

Một bệ mới có dải nhãn cần đi qua một cạnh bo tròn, còn ký hiệu thông tin vẫn nằm ở một mặt phẳng. Không cần dựng mesh mới trong bài này. Viết một quyết định ngắn: phần nào giữ Decal Actor, phần nào cần khảo sát mesh decal hoặc hình học biển, dữ liệu nào còn thiếu và ca nghiệm thu nào phải thêm. Không khẳng định đã tối ưu khi chưa đo. Đầu ra là bảng quyết định có các cột: chi tiết, lựa chọn tạm thời, lý do, dữ liệu còn thiếu và ca kiểm chứng; không phụ thuộc việc hoàn thành bốn bài trước.

<details>
<summary>Đáp án và tiêu chí tự đối chiếu cho BT1–BT5</summary>

**BT1:** Một hướng đáp ứng yêu cầu trong phạm vi phòng thí nghiệm là dùng receiver chỉ nhận Color, kiểm tra nó đúng trên bệ C và giữ nền không đổi. Cần đối chiếu cấu hình và phép thử chứ ảnh RGB cuối không tự cô lập thuộc tính roughness. Đừng đổi màu B/C để làm ảnh “trùng” sau khi thay receiver.

**BT2:** Weight = 0.75 × 0.40 = 0.30. Roughness = 0.30 × 0.70 + 0.90 × 0.30 = **0.48**. BlendAmount = 0 cho 0.30; BlendAmount = 1 cho Weight = 0.75 và roughness **0.75**. Không được trả 0.90 ở giới hạn thứ hai vì mask tại điểm đó không bằng 1.

**BT3:** Tầng bố cục có thể tăng footprint đồng đều hoặc chọn khoảng cách hiển thị phù hợp nếu yêu cầu cho phép. Tầng graph có thể tăng khoảng cách chấm/thân, giảm Softness hoặc điều chỉnh độ rộng nét sau khi kiểm tra lý do thật. Đúng là thay một biến, ghi giá trị trước/sau và không bù bằng Emissive. Không có một số pixel đọc được đảm bảo cho mọi đầu ra.

**BT4:** Tách vùng giải quyết trực tiếp yêu cầu thứ bậc thị giác, không cần thêm cơ chế. Nếu giữ overlap, thử Sign có ưu tiên cao hơn Patina, quan sát vùng giao và chấp nhận chỉ khi hình mong muốn đạt. Chỉ ghi một số Sort Order lớn không chứng minh hình đọc tốt; quá trình bàn giao cần ảnh, cấu hình và giới hạn.

**BT5:** Có thể ghi hai dòng quyết định riêng: ký hiệu phẳng → Decal Actor, đối chiếu vị trí/hướng/độ đọc; dải nhãn qua cạnh → khảo sát mesh decal hoặc hình học biển, chưa chốt khi thiếu hình học và khoảng cách nhìn. Tách hai dòng để không ép cả hai nhu cầu vào cùng một cơ chế. Giữ Decal Actor cho ký hiệu phẳng là phương án hợp lý ban đầu. Dải nhãn qua cạnh cần thông tin bán kính cong, UV, LOD, mức gần camera, yêu cầu silhouette và cách làm mesh. Khảo sát mesh decal hoặc mesh biển độc lập, không gán một tên kỹ thuật làm bằng chứng đã giải quyết. Thêm ca nhìn qua cạnh, nhìn gần/xa, kiểm tra chuyển LOD nếu có và so với yêu cầu đọc nhãn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao Lerp trong material nền không thể tự ngăn một Decal Actor chiếu lên một vật khác?
2. Rect.Mask = 1, BlendAmount = 0.60 cho roughness nền bằng bao nhiêu với tham số chuẩn?
3. Với công thức Rect, tại cạnh hình học d = 0, mask là 0 hay 0.5? Điều này ảnh hưởng cách hiểu HalfSize thế nào?
4. Nếu vòng tròn chỉ dẹt khi camera xiên nhưng đúng ở Top, nên kiểm tra điều gì trước khi kéo scale?
5. Vì sao cùng một biến opacity không giải quyết đồng thời vị trí, đường bao và độ dễ đọc của ký hiệu?
6. Khi nào nên thử Probe thay vì tiếp tục chỉnh SignTint?
7. Sự khác nhau giữa Receives Decals trên mesh và Decal Response trong receiver là gì?
8. Một ảnh Editor và một tài liệu Epic có đủ để tuyên bố asset đã chạy tốt trên mọi nền tảng không?

<details>
<summary>Lời giải tự kiểm tra 1–8</summary>

**1.** Lerp tính giá trị trong graph của material đang dùng nó. Phạm vi Actor chiếu và đối tượng nhận là một tầng khác. Muốn giới hạn mặt cần kiểm tra thể tích và quyền nhận, không thêm một Lerp không liên quan.

**2.** Weight = 0.60; roughness = 0.45 × 0.40 + 0.80 × 0.60 = **0.66**. Đó là giá trị của công thức nền, không phải độ sáng của ảnh.

**3.** Mask bằng **0.5** tại cạnh. HalfSize định vị đường giữa của chuyển biên; không phải toàn bộ vùng còn thấy đều nằm bên trong nó. Viền mềm còn có đóng góp ở phía ngoài một phần độ rộng chuyển.

**4.** Kiểm tra sự khác biệt góc nhìn và phối cảnh bằng bookmark Top. Không kéo méo footprint để sửa một biến dạng ảnh đúng về hình học. Nếu Top cũng dẹt, mới kiểm tra tỷ lệ chiếu và scale.

**5.** Opacity chỉ là một hệ số đóng góp theo graph đang thiết kế. Vị trí do Actor, đường bao do mask, độ đọc còn do kích cỡ trong khung và tương phản. Chẩn đoán sai tầng tạo nhiều thay đổi mà không giải quyết nguyên nhân.

**6.** Dùng Probe khi chưa biết projection có tới mặt hay không, khi hướng UV chưa rõ, hoặc khi Sign không hiện và cần tách lỗi Actor khỏi lỗi mask. Probe hiện đúng rồi mới trở lại graph Sign. Thay màu liên tục không làm rõ được tầng đang hỏng.

**7.** Receives Decals cho phép hoặc loại việc nhận trên đối tượng mesh liên quan. Decal Response quy định nhóm thuộc tính mà material nhận xử lý trong cấu hình DBuffer. Phải kiểm tra cả hai trên đúng đối tượng, không coi chúng là một công tắc duy nhất.

**8.** Không. Tài liệu xác nhận khái niệm và giới hạn của nhánh tham chiếu; ảnh xác nhận một điều kiện nhìn nhất định. Cần kiểm tra cấu hình đích thực tế và ghi phạm vi đã thử trước khi tuyên bố tương thích.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Đã ghi phiên bản Unreal đầy đủ và cấu hình dùng cho thử nghiệm.
- [ ] Đã xác nhận điều kiện hỗ trợ DBuffer trước khi dùng quy trình này.
- [ ] Hai hàm mask có đúng loại input và đầu ra scalar.
- [ ] Đã kiểm tra các điểm thử số, không nhầm chúng với số đo ảnh.
- [ ] Nền dùng cùng Weight cho màu và roughness đúng ý đồ.
- [ ] A trơn; B/C giống nhau khi chưa có decal.
- [ ] Sign gồm vòng, chấm và thân tách biệt; không cần ảnh/font ngoài.
- [ ] Patina là mảng bạc màu trang trí riêng, không lấn biểu tượng chuẩn.
- [ ] Đã hiệu chuẩn UV và ghi transform cuối thay vì chỉ đoán dấu rotation.
- [ ] Actor Scale và Decal Size đã được ghi tách biệt.
- [ ] Đã xác định đúng mesh có Receives Decals và material có Decal Response.
- [ ] Mỗi AC01–AC11 có biến thay, kỳ vọng, quan sát/bằng chứng và kết luận riêng; ca chưa chạy ghi Chưa thử, không dùng kết luận đó làm Pass.
- [ ] Đã phân biệt đạt cấu trúc bàn giao với đạt kết quả thực hành; giới hạn còn lại ghi ngay cạnh ca liên quan.
- [ ] Ảnh gần, trung, Top và xiên dùng điều kiện được mô tả.
- [ ] Probe/cube thử không còn làm nhiễu ảnh cấu hình chuẩn.
- [ ] Đã Apply, Save và thử mở lại map để kiểm tra reference.
- [ ] Bàn giao không tuyên bố compile/render/đo GPU khi chưa có thực nghiệm.

## Tài liệu tham khảo

Các liên kết Epic dưới đây được đối chiếu khi biên soạn; mốc hướng dẫn là UE 5.6, ngoại trừ API 5.5 đã ghi rõ. Kiểm tra bộ chọn phiên bản nếu trang tự chuyển sang nhánh khác. Các công thức mask, thông số bảo tàng, bố cục ba bệ và bộ ca AC là thiết kế học tập của bài, không phải ví dụ chính thức được Epic xác nhận đã chạy.

- [Decal Materials — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/decal-materials-in-unreal-engine?application_version=5.6): tra cấu hình decal, mặt nhận và giới hạn liên quan.
- [Material Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-properties?application_version=5.6): đối chiếu Domain, Blend Mode và thuộc tính receiver.
- [Material Inputs — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6): phân biệt ý nghĩa các đầu vào bề mặt.
- [Math Material Expressions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6): tra node toán khi dựng hai hàm và Lerp.
- [Coordinates Material Expressions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinates-material-expressions-in-unreal-engine?application_version=5.6): đối chiếu nguồn tọa độ và quy ước đầu vào.
- [Creating and Using Material Functions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-functions-in-unreal-engine?application_version=5.6): tạo hàm riêng và gọi từ material.
- [Material Instances — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6): tham số hóa và quan hệ material cha/con.
- [Mesh Decals — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-mesh-decals-in-unreal-engine?application_version=5.6): khảo sát khi projection phẳng không còn đúng nhu cầu.
- [UDecalComponent — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UDecalComponent?application_version=5.5): tra tên trường component; không dùng nhánh API này để suy phiên bản project.

**Kết luận:** Một bề mặt thuyết phục không đến từ việc thêm càng nhiều lớp càng tốt. Với góc bảo tàng này, nền giải quyết chuyển sắc rộng, decal giải quyết thông tin cục bộ, còn phép thử đối chứng giúp biết thay đổi nào thật sự đáp ứng yêu cầu. Giữ rõ trách nhiệm của từng lớp là cơ sở để mở rộng cảnh mà vẫn giải thích và tái hiện được kết quả.
