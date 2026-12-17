# Chia logic dùng chung bằng Material Function

> **Trọng tâm:** Hai vật liệu cùng pha hai màu và hai mức nhám không nên chứa hai bản sao của cùng một quy tắc. Material Function giúp đặt quy tắc ấy vào một tài nguyên dùng chung. Tuy nhiên, giấu nhiều node vào một ô chưa đủ: người gọi phải biết kiểu dữ liệu, miền giá trị, ý nghĩa tham số và phạm vi ảnh hưởng khi sửa.
>
> **Nguyên tắc cốt lõi:** Dùng chung phép tính, không giấu quyền sở hữu dữ liệu. Function nhận đầu vào tường minh và trả kết quả có hợp đồng; Material quyết định cách nối vào bề mặt, còn Material Instance giữ cấu hình của từng mẫu trưng bày.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Material Function, Material, Material Instance và một cụm node sao chép.
- Thiết kế FunctionInput/FunctionOutput theo kiểu, miền và ý nghĩa, không chỉ theo hình dáng chân nối.
- Dựng hai function nhỏ để tạo mask dải và phối màu–độ nhám cho đồ trưng bày gốm, gỗ cách điệu.
- Gọi cùng một function từ hai Material, truyền tham số tại nơi gọi và giữ cấu hình các instance độc lập.
- Tách preview, phép tính oracle, compile và hình ảnh quan sát thành các loại bằng chứng khác nhau.
- Kiểm tác động của thay đổi dùng chung bằng danh sách consumer và một revision có phạm vi hữu hạn.
- Bàn giao một thư viện nhỏ có tài liệu, ca âm, giới hạn và đường phục hồi thay vì chỉ một ảnh đẹp.

Bài thuộc chương **Vật liệu**, trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Sản phẩm là một phòng mẫu vật liệu của bảo tàng ảo, dùng Material Editor và Material Instance Editor. Không cần Blueprint runtime, C++, texture tải ngoài hoặc công cụ đo tự động. “Gốm” và “gỗ” chỉ là nhãn mỹ thuật cho hai tập cấu hình, không phải phép mô phỏng hay chứng nhận vật liệu ngoài đời.

**Giới hạn xác nhận:** tài liệu là đặc tả để dựng lại. Chưa tạo asset, compile shader, chạy Unreal, chụp ảnh hoặc đo GPU của fixture. Toàn bộ Observed ban đầu là **NOT RUN**; chi phí là **NOT MEASURED**. Các giá trị tính tay dưới đây là oracle từ công thức, không phải dữ liệu đã đọc từ renderer. Ghi phiên bản engine thực tế trước khi làm; các nguồn chính được đối chiếu ở UE 5.6.

## 1. Chọn đúng ranh giới dùng chung

Một Material Function đóng gói một mạng biểu thức có thể đặt vào Material khác. Nó không phải vật liệu hoàn chỉnh để kéo thẳng lên mesh. [Creating and Using Material Functions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-functions-in-unreal-engine?application_version=5.6) mô tả cách tạo asset, đặt lời gọi và áp dụng thay đổi. Bài này tạo function riêng trong project, không sửa thư viện Engine.

Tình huống: nhóm bảo tàng có bảng màu men gốm và các dải màu gỗ trang trí. Cả hai cần cùng cách trộn hai palette, cùng chính sách giới hạn roughness và cùng cách truyền metallic. Riêng mask của men là một giá trị đều; mask của gỗ là sóng theo UV. Ranh giới thích hợp là “phối thuộc tính từ mask”, không phải “toàn bộ mọi vật liệu trong bảo tàng”.

| Đơn vị | Giữ điều gì trong fixture? | Không dùng để làm gì? |
|---|---|---|
| MF_MuseumWaveMask | Công thức tạo một scalar mask từ UV, số chu kỳ và pha | Không sở hữu màu gỗ hoặc mesh |
| MF_MuseumSurfaceMix | Phối hai màu và hai độ nhám theo một mask | Không chọn Blend Mode hoặc Shading Model |
| M_MuseumCeramic | Đưa mask đều cùng tham số vào SurfaceMix rồi nối bề mặt | Không sao chép graph bên trong function |
| M_MuseumWood | Tạo mask từ WaveMask rồi gọi cùng SurfaceMix | Không đổi công thức mix riêng để chữa một instance |
| MI_* | Màu, roughness, số chu kỳ và pha của mẫu cụ thể | Không thay sơ đồ kết nối của parent |
| M_Proof* | Trình bày sai khác so oracle trong ca hữu hạn | Không chứng nhận hình ảnh PBR hay hiệu năng |

Nếu chỉ muốn đổi màu một mẫu, sửa instance. Nếu muốn mọi consumer dùng cùng chính sách tính roughness mới, xem lại function và phạm vi tác động. Nếu cần Blend Mode khác, đó là trách nhiệm của Material phù hợp, không phải một pin màu tình cờ được đặt tên “Glass”.

Dùng chung ở đây là dùng chung **nguồn biểu thức**. Không suy rằng GPU chỉ tính function một lần cho cả phòng hay cho tất cả pixel. Một function được gọi hai nơi không tự tạo bộ nhớ đệm dùng chung giữa chúng. Mục tiêu của artifact là nhất quán và khả năng bảo trì; kết luận tối ưu phải có phép so riêng sau này.

## 2. Hợp đồng chân nối: kiểu đúng chưa chắc nghĩa đúng

Theo [Material Function Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-function-expressions-in-unreal-engine?application_version=5.6), FunctionInput định nghĩa đầu vào, FunctionOutput định nghĩa đầu ra và MaterialFunctionCall đưa các chân ấy tới graph người gọi. Kiểu được khai báo ở input là một phần giao diện. Đặt đúng tên, mô tả và thứ tự sẽ giảm nhu cầu mở graph để đoán.

Trong thiết kế này, dữ liệu được chia như sau:

| Loại | Ví dụ | Quy tắc |
|---|---|---|
| Float2 | UV | Hai thành phần tọa độ, không phải màu hai kênh |
| Float3 | ColorA, ColorB | RGB tuyến tính đã chọn cho bài, bỏ alpha tường minh |
| Scalar | MaskIn, RoughA, Repeats | Mỗi pin có miền và đơn vị riêng |
| Output scalar | RoughnessOut | Kết quả tính, không phải enum trạng thái |
| Output Float3 | BaseColorOut | Chưa phải pixel đã chịu ánh sáng/tone mapping |

Phân biệt ba dạng lỗi:

1. **Lỗi kiểu:** graph không chấp nhận hoặc cast không phù hợp.
2. **Lỗi miền:** RoughA=2 ngoài hợp đồng input thông thường dù biểu thức vẫn có thể tính.
3. **Lỗi ngữ nghĩa:** dữ liệu độ bóng được truyền như roughness, hoặc giá trị màu mã hóa bị gọi là màu tuyến tính.

### 2.1. Preview không phải default ngầm

Trong hai function của artifact, mọi input đều **bắt buộc**. Đặt Preview Value để đọc graph trong editor nhưng tắt **Use Preview Value As Default**. Như vậy người gọi phải nối đủ. Mô tả chân chứa cả miền, vai trò và chính sách giới hạn.

### 2.2. Tên, thứ tự và semantic revision

Input cùng tên nhưng đổi từ “số chu kỳ trên một miền U=0..1” thành “chiều rộng dải theo cm” là thay đổi phá nghĩa, kể cả giữ Scalar và không có dây bị đứt. Output đổi từ mask mềm sang mask nhị phân cũng có thể làm consumer sai mà compile vẫn qua.

Không xóa pin rồi tạo pin mới cùng tên để coi là không thay giao diện. Đối với thay đổi phá hợp đồng, tạo phiên bản function riêng và chuyển từng consumer có kiểm soát. Thử xóa chân chỉ ở bản sao disposable dành cho ca âm, không trên baseline cần dùng tiếp.

## 3. Quy trình từ công thức tới thư viện có thể bàn giao

```mermaid
flowchart TD
    A[Chốt phạm vi bảo tàng ảo] --> B[Viết hợp đồng input output]
    B --> C[Lập oracle số học]
    C --> D[Dựng WaveMask]
    C --> E[Dựng SurfaceMix]
    D --> F[Kiểm preview từng output]
    E --> F
    F --> G[Đặt lời gọi trong hai parent]
    G --> H[Truyền parameter tại caller]
    H --> I[Tạo bốn instance mẫu]
    I --> J[Dựng hai proof material]
    J --> K[Kiểm ca chuẩn và ca âm]
    K --> L{Đủ bằng chứng từng cổng?}
    L -->|Chưa| M[Giữ NOT RUN hoặc sai khác]
    L -->|Có| N[Chốt baseline R01]
    N --> O[Thử revision dùng chung riêng]
    O --> P[Đọc lại mọi consumer]
    P --> Q[Bàn giao hoặc phục hồi]
```

## 4. Sản phẩm mẫu: Museum Function Contract Lab

### 4.1. Danh mục tài nguyên và phạm vi

Tạo một thư mục bài tập riêng, chẳng hạn /Game/MuseumFunctionLab. Tên dưới đây là tên đề xuất cho fixture, không phải tài nguyên được engine cung cấp sẵn.

| Asset | Loại | Vai trò |
|---|---|---|
| MF_MuseumWaveMask | Material Function | Tạo sóng mask một chiều từ UV |
| MF_MuseumSurfaceMix | Material Function | Phối màu, nhám và metallic có giới hạn |
| M_MuseumCeramic | Material | Caller có mask đều |
| M_MuseumWood | Material | Caller có mask từ WaveMask |
| MI_CeramicBlue, MI_CeramicSand | Material Instance | Hai cấu hình của Ceramic |
| MI_WoodDark, MI_WoodWarm | Material Instance | Hai cấu hình của Wood |
| M_ProofSurface | Material Unlit | Sai khác SurfaceMix với expected |
| M_ProofWave | Material Unlit | Sai khác WaveMask với expected |
| MI_ProofSurface, MI_ProofWave | Material Instance | Thay đúng một ca số tại một thời điểm |
| L_FunctionGallery | Level | Bố trí mẫu/đối chứng và điều kiện ảnh |

Có hai function, bốn parent Material kể cả hai proof và sáu instance. Không tạo texture, parameter collection, Dynamic Material Instance hoặc mã runtime. Không sửa asset Engine; có thể dùng primitive Engine làm mesh hiển thị, nhưng tên/path và UV được kiểm riêng trong manifest.

Đầu vào artifact là schema R01, graph recipe, các số mẫu và mesh hiển thị đã chọn. Đầu ra bàn giao là mười hai asset vật liệu/function nêu trên, level quan sát, manifest, phiếu từng ca và ghi chú phần chưa làm. Đếm đủ asset không thay kiểm nội dung của chúng.

### 4.2. Quyết định thiết kế và đánh đổi

| Quyết định | Vì sao chọn? | Đổi lại và dấu vết kiểm |
|---|---|---|
| Tách mask khỏi surface mix | Cùng phép phối phục vụ cả men đều lẫn dải gỗ | Hai lời gọi ở Wood; kiểm mask riêng trước phối |
| Truyền mọi input tường minh | Không có màu/roughness ẩn trong function | Nhiều chân hơn, nhưng caller có thể audit |
| Không đặt Parameter trong function | Cấu hình mẫu thuộc parent/instance, không trộn vào thư viện | Cần tạo parameter tại hai parent |
| Không dùng texture | Cô lập function, loại nguồn lỗi sampler/color space | Chỉ là gỗ cách điệu, không tuyên bố ảnh thực |
| Có proof Unlit riêng | Đọc sai khác công thức không phụ thuộc đèn PBR | Proof không chứng minh phản xạ hay chất lượng mỹ thuật |
| Hai parent cùng gọi SurfaceMix | Tạo phạm vi ảnh hưởng có thể kiểm thật sự | Phải rà cả hai khi sửa shared asset |
| R02 chỉ thay một hệ số nội bộ | So được update không phá chữ ký | Vẫn là thay đổi hành vi cần quản lý consumer |

### 4.3. Manifest nguồn

Trước khi dựng, tạo phiếu ngoài graph trong hồ sơ học tập với các trường sau. Không bắt buộc công cụ đặc biệt; bảng trong tài liệu của người học là đủ.

```text
FixtureId=MFC-LAB
SourceRevision=R01
EngineVersion=<bản đang dùng>
RenderContext=<Editor viewport/feature level/RHI được ghi thực>
FunctionPaths=<hai asset đầy đủ>
ParentPaths=<bốn parent đầy đủ>
InstancePaths=<sáu instance và parent tương ứng>
PreviewDefaults=required inputs; default checkbox false
WavePeriod=1
UVContract=UV0, local domain 0..1 for the chosen display patch
ColorContract=explicit linear RGB numeric values
SchemaStatus=NOT RUN
CompileStatus=NOT RUN
VisualStatus=NOT RUN
CostStatus=NOT MEASURED
Unknowns=<chưa xác nhận>
```

## 5. Dựng function thứ nhất: mask dải có hợp đồng rõ

### 5.1. Schema của MF_MuseumWaveMask

Trong Content Browser, tạo Material Function mới trong thư mục bài tập, đặt tên **MF_MuseumWaveMask** và mở bằng Material Editor. Nếu menu khác theo bản engine, tìm loại tài nguyên Material Function thay vì tạo một Material rồi đổi tên. Tên giống nhau không chuyển được loại asset.

Tạo ba FunctionInput và một FunctionOutput theo bảng. Tất cả input tắt Use Preview Value As Default. Preview Value chỉ phục vụ xem trong function, còn người gọi sẽ nối đầy đủ.

| Pin | Kiểu input | Sort Priority | Preview | Hợp đồng R01 |
|---|---|---:|---|---|
| UV | Vector2 / Float2 | 0 | (0.25, 0) | Tọa độ UV0; U tăng trái sang phải của patch |
| Repeats | Scalar | 1 | 1 | Số chu kỳ trên khoảng U dài 1; cấu hình nghệ thuật dùng 1..16 |
| Phase | Scalar | 2 | 0 | Độ dời tính theo chu kỳ; cấu hình mẫu dùng 0..1 |
| Mask01 | Output scalar | 0 | Không áp dụng | Sóng mềm trong 0..1 |

Ghi description, chẳng hạn “Repeats: cycles per unit U, positive 1..16 in gallery presets; not centimeters”. Trong bài, UV thuộc miền kiểm 0..1, nhưng công thức vẫn có nghĩa với UV ngoài miền đó. Function không tự từ chối Repeats âm hay Phase lớn. Hợp đồng cấu hình nghệ thuật và chính sách số học là hai lớp riêng.

### 5.2. Danh sách node và dây nối chính xác

Tạo các node sau, đặt comment quanh nhóm “Wave R01: one-dimensional smooth mask”. Không cần node Time, texture, normal hoặc World Position.

| Mã đọc graph | Node | Thiết lập hoặc dây vào |
|---|---|---|
| W01 | FunctionInput UV | Vector2, thứ tự 0 |
| W02 | ComponentMask | Chỉ R; input từ W01 |
| W03 | FunctionInput Repeats | Scalar, thứ tự 1 |
| W04 | Multiply | A=W02, B=W03 |
| W05 | FunctionInput Phase | Scalar, thứ tự 2 |
| W06 | Add | A=W04, B=W05 |
| W07 | Sine | Input=W06; **Period=1** |
| W08 | Multiply | A=W07, B=Constant 0.5 |
| W09 | Add | A=W08, B=Constant 0.5 |
| W10 | Saturate | Input=W09 |
| W11 | FunctionOutput Mask01 | Input=W10, thứ tự 0 |

Công thức đọc độc lập với editor:

```text
u = UV.r
cycle = u * Repeats + Phase
wave = sin(2 * pi * cycle)        // tương ứng Sine với Period = 1
Mask01 = saturate(wave * 0.5 + 0.5)
saturate(x) = min(max(x, 0), 1)
```

Dòng sin là mô tả toán của node đã đặt Period, không phải đoạn HLSL cần dán vào Custom node. [Math Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6) xác định Sine theo chu kỳ của đầu vào; vì vậy ghi Period là một phần quan trọng của khả năng tái tạo. Không truyền góc radian vào một node đang được đặc tả theo chu kỳ rồi kỳ vọng cùng kết quả.

Saturate cuối giữ đầu ra trong miền mask dự định. Nó không biến sóng thành vạch nhị phân. Tại U=0 và Phase=0, mask là 0.5, không phải 0. Khi ảnh bắt đầu bằng màu trung gian, hãy đối chiếu công thức trước khi “sửa” Phase.

### 5.3. Oracle của mask

Bảng sau dùng Repeats=1, Phase=0 trừ khi nói khác. Đây là tính toán lý tưởng để nhập vào proof, không phải kết quả shader đã đo.

| Case | U | V | Repeats | Phase | Mask01 dự kiến |
|---|---:|---:|---:|---:|---:|
| W-A | 0 | 0 | 1 | 0 | 0.5 |
| W-B | 0.25 | 0 | 1 | 0 | 1 |
| W-C | 0.5 | 0 | 1 | 0 | 0.5 |
| W-D | 0.75 | 0 | 1 | 0 | 0 |
| W-E | 1 | 0 | 1 | 0 | 0.5 |
| W-F | 0.25 | 0.8 | 1 | 0 | 1 |
| W-G | 0 | 0 | 1 | 0.25 | 1 |
| W-H | 0.0625 | 0 | 4 | 0 | 1 |

W-F có giá trị bằng W-B vì graph bỏ V, không phải vì V luôn bằng 0. W-H giúp phát hiện bỏ quên Repeats. Một ảnh chỉ lấy U=0 không thể phân biệt Repeats=1 với Repeats=4 ở Phase=0; chọn ca phải đủ sức bắt lỗi.

Sine trên phần cứng dùng số hữu hạn. Giá trị gần 0.5 tại nửa chu kỳ không được biến thành tuyên bố bằng bit tuyệt đối. Nếu làm bước đo số riêng sau bài, khai báo cách lấy mẫu và ngưỡng trước khi đo. Proof màu dưới đây chỉ làm bộ chỉ thị trực quan, không thay numeric readback.

## 6. Dựng function thứ hai: phối bề mặt thuần dữ liệu

### 6.1. Schema của MF_MuseumSurfaceMix

Tạo Material Function thứ hai, cùng quy ước input bắt buộc. Function không chứa Scalar Parameter hoặc Vector Parameter; các node FunctionInput không phải instance override. Quyền chọn palette và nhám thuộc caller.

| Input | Kiểu | Thứ tự | Preview | Ý nghĩa |
|---|---|---:|---|---|
| ColorA | Vector3 / Float3 | 0 | (0.1, 0.3, 0.5) | Màu tuyến tính đầu A, từng kênh 0..1 |
| ColorB | Vector3 / Float3 | 1 | (0.9, 0.7, 0.1) | Màu tuyến tính đầu B, từng kênh 0..1 |
| MaskIn | Scalar | 2 | 0.25 | Trọng số hướng từ A sang B, sẽ giới hạn 0..1 |
| RoughA | Scalar | 3 | 0.2 | Roughness đầu A, giới hạn trước phối |
| RoughB | Scalar | 4 | 0.8 | Roughness đầu B, giới hạn trước phối |
| MetallicIn | Scalar | 5 | 0 | Metallic chung, giới hạn 0..1 |

Ba output theo thứ tự BaseColorOut, RoughnessOut, MetallicOut. FunctionOutput nhận kiểu suy ra từ dây; ghi mô tả kiểu/nghĩa trong description. Không đặt tên output chung chung như Result1 vì nhiều caller sẽ đọc nó mà không mở implementation.

Cả ColorA lẫn ColorB là giá trị RGB tuyến tính đã định nghĩa cho lab. Không lấy một mã hex từ web rồi gọi các số chia 255 là cùng dữ liệu mà không kiểm chuyển đổi màu. Với Vector Parameter, kiểm trường nhập Linear/Hex theo giao diện thực; nhập chính xác các thành phần tuyến tính và ghi lại. Màu hiển thị trên màn hình sau renderer không bằng các số RGB này.

### 6.2. Graph R01, không tráo vị trí clamp

| Mã | Node | Dây vào |
|---|---|---|
| S01 | FunctionInput ColorA | Vector3 |
| S02 | FunctionInput ColorB | Vector3 |
| S03 | FunctionInput MaskIn | Scalar |
| S04 | Saturate | Input=S03, đặt comment Mask clamp |
| S05 | Lerp | A=S01, B=S02, Alpha=S04 |
| S06 | FunctionOutput BaseColorOut | Input=S05 |
| S07 | FunctionInput RoughA | Scalar |
| S08 | Saturate | Input=S07 |
| S09 | FunctionInput RoughB | Scalar |
| S10 | Saturate | Input=S09 |
| S11 | Lerp | A=S08, B=S10, Alpha=S04 |
| S12 | FunctionOutput RoughnessOut | Input=S11 |
| S13 | FunctionInput MetallicIn | Scalar |
| S14 | Saturate | Input=S13 |
| S15 | FunctionOutput MetallicOut | Input=S14 |

Biểu thức duy nhất cần đọc khi review:

```text
a = saturate(MaskIn)
ra = saturate(RoughA)
rb = saturate(RoughB)
BaseColorOut = ColorA * (1 - a) + ColorB * a
RoughnessOut = ra * (1 - a) + rb * a
MetallicOut = saturate(MetallicIn)
```

Màu không được Saturate trong function này. Hai màu hợp lệ và alpha trong 0..1 tạo tổ hợp lồi trong miền màu đã chọn. Nếu consumer cố truyền màu ngoài hợp đồng, cần gắn cờ dữ liệu thay vì lặng lẽ che lỗi. Ngược lại, roughness và metallic có chính sách giới hạn rõ để minh họa miền biên. Đây không phải template áp dụng mù cho mọi attribute.

Lerp không phải phép cộng hai palette; với a=0 lấy A, a=1 lấy B. Với a=0.25, kết quả gần A hơn. Chính sách clamp **từng đầu roughness trước khi Lerp** là chủ đích. Chuyển Saturate xuống sau Lerp có thể trùng ở các input thông thường nhưng sai ca biên.

### 6.3. Oracle của surface

Giữ ColorA=(0.1, 0.3, 0.5), ColorB=(0.9, 0.7, 0.1), RoughA=0.2, RoughB=0.8, MetallicIn=0, ngoại trừ dòng S-F. Phép tính từng kênh là dữ liệu để người khác kiểm chéo.

| Case | MaskIn | BaseColorOut dự kiến | RoughnessOut dự kiến | MetallicOut |
|---|---:|---|---:|---:|
| S-A | 0 | (0.1, 0.3, 0.5) | 0.2 | 0 |
| S-B | 1 | (0.9, 0.7, 0.1) | 0.8 | 0 |
| S-C | 0.25 | (0.3, 0.4, 0.4) | 0.35 | 0 |
| S-D | -0.5 | (0.1, 0.3, 0.5) | 0.2 | 0 |
| S-E | 1.5 | (0.9, 0.7, 0.1) | 0.8 | 0 |
| S-F | 0.25 | (0.3, 0.4, 0.4) | 0.25 | 1 |

Ở S-F, đổi RoughA=-0.2, RoughB=1.2 và MetallicIn=1.7. Sau giới hạn, hai đầu nhám là 0 và 1, nên kết quả là 0.25. Nếu phối trước giới hạn, -0.2×0.75+1.2×0.25=0.15; đó là một implementation khác. Ca này kiểm được chính sách mà ảnh sphere thường khó chỉ ra.

Sau khi audit dây, Apply rồi Save từng function. Nếu compiler báo lỗi, ghi tên asset, node và thông báo thực; chưa chốt “function tốt”. Preview giá trị đúng chỉ là một cổng kiểm, không phải bằng chứng hai parent đã dùng đúng asset.

## 7. Hai caller, bốn cấu hình trưng bày

### 7.1. Parent gốm có mask đều

Tạo **M_MuseumCeramic**, đặt Material Domain=Surface, Blend Mode=Opaque, Shading Model=Default Lit. Tắt các tùy chọn ngoài nhu cầu bài; không bật Material Attributes trong fixture này. Nếu project dùng cấu hình shading khác làm UI thay đổi, ghi khác biệt và dựng fixture ở chế độ tương ứng trước khi so.

Tạo Vector Parameter ColorA, ColorB; mỗi parameter qua ComponentMask RGB. Tạo Scalar Parameter Blend, RoughA, RoughB và Metallic. Kéo MF_MuseumSurfaceMix từ Content Browser vào graph để có Material Function Call, xác nhận đúng asset path rồi nối:

```text
ColorA.RGB -> SurfaceMix.ColorA
ColorB.RGB -> SurfaceMix.ColorB
Blend -> SurfaceMix.MaskIn
RoughA -> SurfaceMix.RoughA
RoughB -> SurfaceMix.RoughB
Metallic -> SurfaceMix.MetallicIn
SurfaceMix.BaseColorOut -> Main.Base Color
SurfaceMix.RoughnessOut -> Main.Roughness
SurfaceMix.MetallicOut -> Main.Metallic
Constant 0.5 -> Main.Specular
Constant 0 -> Main.Emissive Color
```

Normal và World Position Offset để mặc định, không nối texture giả hay node tùy ý. Output nào bị xám do cấu hình Material không đúng phải sửa cấu hình, không đổi dây sang một pin khác cho hết lỗi. [Material Inputs, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6) giải thích các đầu vào của Material; một function không thay thế được lựa chọn domain/blend/shading của parent.

### 7.2. Parent gỗ có mask theo UV

Tạo **M_MuseumWood** với cùng cấu hình bề mặt. Tạo ColorA, ColorB, RoughA, RoughB, Metallic như trên, thêm Scalar Parameter Repeats và Phase. Thay Blend bằng lời gọi MF_MuseumWaveMask:

```text
TextureCoordinate, Coordinate Index 0, UTiling 1, VTiling 1 -> WaveMask.UV
Repeats -> WaveMask.Repeats
Phase -> WaveMask.Phase
WaveMask.Mask01 -> SurfaceMix.MaskIn
ColorA.RGB, ColorB.RGB -> các input màu SurfaceMix
RoughA, RoughB, Metallic -> các input tương ứng SurfaceMix
Ba output SurfaceMix -> Base Color, Roughness, Metallic của Main
Specular=0.5; Emissive=0; Normal và WPO mặc định
```

Chỉ có một lời gọi SurfaceMix trong mỗi parent. Không nối tắt Roughness từ parameter qua Main vì khi đó sửa function không tác động đúng dự kiến. Mở cả hai parent cạnh nhau, audit đường từ output function đến Main trước khi nhìn màu.

Trong graph Wood, hai function không gọi lẫn nhau. Nếu đóng gói một tầng nữa trong bài mở rộng, giữ dependency một chiều; không tạo vòng A gọi B rồi B gọi A. Hướng dẫn [Material Functions Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-functions-overview?application_version=5.6) lưu ý giới hạn circular dependency. Tầng bọc chỉ nên xuất hiện khi ý nghĩa và phạm vi thay đổi đủ rõ.

### 7.3. Cấu hình instance và số kiểm

Tạo Material Instance từ đúng parent bằng menu của asset. Kiểm mục Parent trước khi override. [Material Instances, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6) phân biệt tham số có thể chỉnh trong instance với graph của parent; artifact dùng Scalar/Vector Parameter, không dùng Static Switch hay Dynamic Material Instance.

| Instance | Parent | ColorA | ColorB | RoughA / RoughB | Mask hoặc sóng |
|---|---|---|---|---|---|
| MI_CeramicBlue | M_MuseumCeramic | (0.10, 0.35, 0.60) | (0.60, 0.20, 0.10) | 0.20 / 0.80 | Blend=0.25 |
| MI_CeramicSand | M_MuseumCeramic | (0.55, 0.42, 0.24) | (0.80, 0.70, 0.50) | 0.35 / 0.65 | Blend=0.40 |
| MI_WoodDark | M_MuseumWood | (0.08, 0.03, 0.01) | (0.40, 0.18, 0.06) | 0.55 / 0.80 | Repeats=4, Phase=0 |
| MI_WoodWarm | M_MuseumWood | (0.18, 0.06, 0.02) | (0.65, 0.32, 0.10) | 0.40 / 0.70 | Repeats=8, Phase=0.125 |

Metallic=0 ở cả bốn instance; bật override những tham số được bảng chỉ định. Alpha của Vector Parameter không sử dụng, ghi là 1 nhưng đã mask RGB tường minh. Parent default của Wood lấy MI_WoodDark. Tên “men” không có nghĩa phải Metallic=1: đây là các bề mặt phi kim trong fixture. [Physically Based Materials, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine?application_version=5.6) là nguồn tham chiếu các thuộc tính cơ bản; số mỹ thuật của lab không phải bảng đo mẫu thực.

Oracle riêng cho hai cấu hình kiểm nhanh: CeramicBlue có BaseColor=(0.225, 0.3125, 0.475), Roughness=0.35. CeramicSand có BaseColor=(0.65, 0.532, 0.344), Roughness=0.47. WoodDark tại U=0, Phase=0 có Mask=0.5, BaseColor=(0.24, 0.105, 0.035), Roughness=0.675. Đây vẫn là dữ liệu trước chiếu sáng, không phải màu screen cần dùng eyedropper để ép khớp.

## 8. Proof material: nhìn sai khác mà không giả làm phép đo số

Một sphere đẹp chỉ trả lời sơ bộ “vật liệu đã được gán và có hình”. Để tìm lỗi công thức, tạo hai Material Unlit tách khỏi bốn mẫu mỹ thuật. Proof vẫn chạy biểu thức của function qua shader; tuy vậy ảnh qua viewport, tone mapping và màn hình **không phải** numeric readback của từng output.

Mục tiêu hữu hạn là một chỉ thị sai khác, kèm ca cố ý sai để biết nó còn hoạt động. Kết hợp với audit graph và oracle, chỉ thị giúp kiểm bài có kỷ luật hơn ảnh thẩm mỹ đơn lẻ. Bài không cung cấp công cụ đo sai số GPU hoặc benchmark, vì vậy không viết “sai số nhỏ hơn 0.0001 đã được chứng minh”.

### 8.1. M_ProofSurface và ba kênh sai khác

Tạo M_ProofSurface: Surface, Opaque, Unlit. Gọi đúng MF_MuseumSurfaceMix R01. Tạo các parameter input giống schema ở mục 6, với ColorA/ColorB qua mask RGB. Tạo thêm Vector Parameter ExpectedColor qua RGB, Scalar Parameter ExpectedRough và ExpectedMetal. Các expected do người học nhập từ bảng oracle, không lấy từ output đang kiểm.

Dựng nhánh sai khác theo recipe sau:

| Mã | Phép toán Material node | Kết quả |
|---|---|---|
| P01 | Subtract(BaseColorOut, ExpectedColor.RGB) | Sai khác RGB có dấu |
| P02 | Abs(P01) | Sai khác tuyệt đối từng kênh |
| P03 | ComponentMask R, G, B riêng từ P02 | Ba scalar |
| P04 | Max(Max(P03.R, P03.G), P03.B) | ColorError |
| P05 | Abs(Subtract(RoughnessOut, ExpectedRough)) | RoughError |
| P06 | Abs(Subtract(MetallicOut, ExpectedMetal)) | MetalError |
| P07 | AppendVector(ColorError, RoughError), rồi AppendVector(kết quả, MetalError) | Vector3 lỗi |
| P08 | Multiply(P07, 10), Saturate | Lỗi đã khuếch đại và giới hạn |
| P09 | Multiply(P08, 0.9), Add với Constant3Vector(0.05, 0.05, 0.05) | ProofRGB |
| P10 | Nối P09 tới Emissive Color của Main | Chỉ thị Unlit |

Tạo MI_ProofSurface từ parent này. Chạy S-A..S-F bằng cách đổi đúng input và expected của từng hàng, Apply/Save instance rồi ghi phiếu. Với R01 và số học lý tưởng, cả ba lỗi bằng 0 nên ProofRGB=(0.05, 0.05, 0.05). Màu nền xám thấp thay vì đen giúp phân biệt phần nào với mất ảnh, nhưng vẫn phải có positive control.

**Ca cố ý sai bắt buộc:** từ S-C, giữ toàn bộ input và ExpectedColor=(0.3, 0.4, 0.4), ExpectedMetal=0, nhưng nhập ExpectedRough=0.45 thay vì 0.35. RoughError lý tưởng là 0.1, ProofRGB=(0.05, 0.95, 0.05). Nếu ảnh không đổi theo hướng kênh xanh lá, kiểm mesh đang gán MI nào, ô override, Apply, dây Emissive và exposure trước khi tuyên bố ca chuẩn khớp.

Sau ca âm, phục hồi ExpectedRough=0.35 và ghi lại. Không để expected sai tồn tại rồi chụp ảnh như bằng chứng R01. Trên mỗi ảnh có CaseId, revision và tên instance bằng chú thích ngoài ảnh hoặc hồ sơ kèm theo; một ô graph không lưu lịch sử tự động của các lần đổi số.

### 8.2. M_ProofWave dùng UV điểm, không phụ thuộc mesh

Tạo M_ProofWave: Surface, Opaque, Unlit. Tạo Scalar Parameter SampleU, SampleV; AppendVector chúng để thành Float2, nối tới WaveMask.UV. Repeats và Phase là Scalar Parameter nối đủ. Thêm ExpectedMask.

```text
PointUV = AppendVector(SampleU, SampleV)
ActualMask = MF_MuseumWaveMask(PointUV, Repeats, Phase)
Error = Abs(ActualMask - ExpectedMask)
ProofScalar = 0.05 + 0.9 * Saturate(Error * 10)
Emissive = AppendVector(AppendVector(ProofScalar, ProofScalar), ProofScalar)
```

Không dùng TextureCoordinate trong proof này. Mọi pixel của patch cùng nhận PointUV nên bề mặt proof là chỉ thị đều cho một ca số. Đây là khác biệt quan trọng với parent Wood, nơi UV thay đổi trên mesh. Nếu dùng UV theo bề mặt rồi nhập một ExpectedMask duy nhất, phần lớn patch tất nhiên khác expected dù function đúng.

Tạo MI_ProofWave và chạy W-A..W-H. Positive control: W-A nhưng ExpectedMask=0.6, lỗi lý tưởng 0.1 và chỉ thị lên mức 0.95 ở cả ba kênh. Phục hồi 0.5 sau khi ghi. Khi sine ở biên có sai khác số rất nhỏ, không đọc giá trị cuối bằng mắt rồi ghi thêm nhiều chữ số thập phân.

### 8.3. Những gì proof có và không chứng minh

| Bằng chứng | Có thể hỗ trợ kết luận | Không đủ kết luận |
|---|---|---|
| Ảnh graph và danh sách dây | Implementation hiển thị đúng schema và công thức đã audit | Shader thực thi trên mọi platform đều giống |
| Compile không lỗi ở cấu hình ghi lại | Graph hợp lệ trong cấu hình ấy | Oracle đúng, ảnh đúng hoặc nhanh hơn |
| Proof chuẩn kèm positive control | Chỉ thị có phản ứng và không thấy sai khác lớn ở ca đó | Sai số số học nhỏ hơn một epsilon cụ thể |
| Sphere gốm/gỗ trong level | Caller/instance và gán material hoạt động trong cảnh quan sát | Chất liệu ngoài đời chính xác |
| Manifest revision và path | Có thể truy dấu tài nguyên đã kiểm | Đã kiểm asset khác cùng tên |
| Không có phép đo thời gian | Chưa có dữ liệu chi phí | Không tốn chi phí, tối ưu hoặc regression-free |

Khi cần chứng minh số định lượng, bổ sung một quy trình lấy mẫu/render target/readback riêng cùng định dạng, dung sai và điều kiện nền tảng. Đó là công việc ngoài artifact hiện tại. Không thêm một ô “GPU PASS” dựa trên bảng tính tay.

## 9. Dựng phòng mẫu và quy ước UV

### 9.1. Bố trí đủ để so, không biến thành bài ánh sáng

Tạo level L_FunctionGallery trong project thử nghiệm. Có thể bắt đầu từ level trống có nền và một thiết lập đèn đơn giản phù hợp engine đang dùng. Tên đèn/cường độ không phải oracle của bài. Giữ một thiết lập cho cả bốn mẫu, ghi lại trước khi so; không chỉnh đèn riêng cho từng instance để che sai khác.

Đơn vị vị trí sau là Unreal unit của fixture. Bốn cột ở X=-300, -100, 100, 300; cùng Y=100, Z=100 cho sphere, Scale=(1,1,1). Dùng cùng một mesh sphere, ghi đầy đủ asset path thực tế trong manifest. Gán theo thứ tự CeramicBlue, CeramicSand, WoodDark, WoodWarm. Nếu sphere thực tế có bán kính khác dự kiến hoặc scale khác, ghi thay đổi thay vì xem tên primitive là kích thước đảm bảo.

Đặt camera quan sát ban đầu ở (0,-900,280), nhìn về (0,0,100), FOV=50 độ. Đây là gợi ý dựng khung, không phải điều kiện duy nhất đúng. Điều chỉnh một lần để đủ cả bốn cột, sau đó khóa cùng góc khi chụp so revision. Tắt các biến thiên tự động ảnh hưởng so sánh nếu dự án cho phép, hoặc ghi rõ chúng là yếu tố chưa kiểm soát.

Mỗi cột thêm một patch phẳng để đọc UV. Không dùng UV cầu làm oracle số dải: đường nối UV và độ méo cầu có thể làm kết quả khó đọc dù công thức đúng.

### 9.2. Patch có dữ kiện tái tạo

Tạo hoặc chọn một mặt phẳng vuông cạnh 100 với UV0 phủ đúng miền 0..1, không chồng đảo. Nếu tạo bằng Modeling Mode hoặc DCC, phần mềm được chọn không quan trọng bằng dữ kiện đầu ra. Patch phải có:

- Bốn góc hình học trong local XY: (-50,-50,0), (50,-50,0), (50,50,0), (-50,50,0).
- Hai tam giác có winding nhất quán, normal local +Z.
- UV0 tương ứng lần lượt (0,0), (1,0), (1,1), (0,1).
- Không thêm UV transform trong parent ngoài TextureCoordinate UV0 với tiling 1.
- Không có scale không đều hoặc modifier chưa áp dụng làm manifest khác thực tế.

Đặt patch ở cùng X của cột, Y=-120, Z=100, xoay 90 độ quanh local X để mặt trước hướng về camera phía -Y. Xác nhận hướng thực trong viewport; nếu công cụ import dùng quy ước khác thì sửa transform và ghi nó, không bật Two Sided như cách giấu mọi vấn đề mặt sau. Gán cùng instance với sphere trong cột.

Tại WoodDark, dọc U trên patch có bốn chu kỳ mask theo đặc tả. Màu trung gian tại U=0 không có nghĩa thiếu một nửa dải. Có thể đánh dấu các mốc U trong sơ đồ ngoài ảnh, nhưng không thêm logic tác động UV chỉ để làm ảnh giống hình minh họa tưởng tượng.

Đặt thêm một patch proof riêng, chẳng hạn ở (0,-120,300), dùng MI_ProofSurface hoặc MI_ProofWave lần lượt. Ghi rõ mỗi ảnh proof đang dùng instance nào và CaseId nào. Không thay instance đang gán giữa lúc chụp nhiều ảnh rồi đặt cùng nhãn.

### 9.3. Đi từ dấu hiệu tới nguyên nhân

Nếu dải đúng trên patch nhưng lệch trên sphere, kiểm UV mesh trước. Nếu cả hai cùng lệch số chu kỳ, kiểm Repeats, UTiling và node Sine. Nếu proof điểm đúng nhưng Wood sai màu, kiểm các input ColorA/ColorB, RGB mask và output tại caller. Nếu Ceramic cũng đổi khi chỉ sửa MI_WoodDark, kiểm bạn đang sửa instance hay parent/function và ô Parent thực.

## 10. Thay đổi dùng chung có kiểm soát: revision R02

### 10.1. Phạm vi thử nghiệm

Chỉ thực hiện sau khi R01 đã có hồ sơ đủ hoặc trong một bản project thử riêng. Lưu snapshot/copy asset và bảng manifest R01 bằng quy trình quản lý phiên bản mà người học đang có; không giả định Undo là bản backup bền vững. Nếu không có cách phục hồi xác định, dừng ở thiết kế revision, để ca này NOT RUN.

Bài thử R02: giữ nguyên toàn bộ input/output, giữ màu và metallic; thêm Multiply với hằng 0.8 **sau Lerp roughness** của SurfaceMix rồi nối vào RoughnessOut. WaveMask không thay đổi. Miền roughness đầu ra vẫn hữu hạn trong 0..1 vì R01 đã thuộc miền đó và hệ số là 0.8.

```text
R01: RoughnessOut = Lerp(Saturate(RoughA), Saturate(RoughB), Saturate(MaskIn))
R02: RoughnessOut = 0.8 * R01_RoughnessOut
BaseColorOut và MetallicOut: không đổi
```

“Không đổi chữ ký” không có nghĩa “không ảnh hưởng consumer”. R02 chủ ý làm mọi caller dùng SurfaceMix đổi nhám. Cần nói rõ thay đổi hành vi này trước khi Apply. Nếu chỉ muốn gốm đổi, shared function chưa phải đúng nơi sửa.

### 10.2. Danh sách ảnh hưởng hữu hạn

| Consumer trực tiếp | Đường dùng tiếp | Điều phải giữ |
|---|---|---|
| M_MuseumCeramic | MI_CeramicBlue, MI_CeramicSand | Override không đổi, nhám thay qua function |
| M_MuseumWood | MI_WoodDark, MI_WoodWarm | UV/mask/màu không đổi, nhám thay |
| M_ProofSurface | MI_ProofSurface | Expected của revision phải rõ, ca cũ có thể báo lỗi |
| M_ProofWave | MI_ProofWave | Không gọi SurfaceMix, phải không bị đổi graph |

Bảng cũng có consumer âm: ProofWave không thuộc đồ thị phụ thuộc của SurfaceMix. Nếu nó thay cùng lúc, kiểm thao tác khác hoặc điều kiện ảnh, đừng gán mọi thay đổi cho function vừa sửa.

Tài liệu [Material Functions Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-functions-overview?application_version=5.6) mô tả sự lan truyền thay đổi và việc cập nhật tài nguyên dùng function. Trong thực hành, Apply/Save xong vẫn phải mở đúng các consumer, chờ quá trình compile cần thiết và đọc lỗi thực tế. Không gọi toàn project “đã cập nhật an toàn” chỉ vì graph đang mở không đỏ.

### 10.3. Oracle và kiểm revision

| Điểm kiểm | R01 | R02 dự kiến | Bất biến |
|---|---:|---:|---|
| CeramicBlue roughness | 0.35 | 0.28 | BaseColor (0.225, 0.3125, 0.475) |
| CeramicSand roughness | 0.47 | 0.376 | BaseColor (0.65, 0.532, 0.344) |
| WoodDark tại U=0 roughness | 0.675 | 0.54 | Mask 0.5 và palette |
| S-C roughness | 0.35 | 0.28 | BaseColor (0.3, 0.4, 0.4), metallic 0 |
| S-F roughness | 0.25 | 0.20 | Color và metallic 1 |
| W-B mask | 1 | 1 | WaveMask không đổi |

Đầu tiên giữ ExpectedRough của S-C ở R01=0.35 trong proof sau khi sửa R02. Nhánh lỗi roughness lý tưởng là 0.07, chỉ thị G=0.05+0.9×0.7=0.68. Đây là ca phát hiện một thay đổi thật, không phải lỗi phải xóa ngay bằng cách nhập expected mới.

Sau khi ghi ảnh chuyển tiếp, cập nhật ExpectedRough=0.28, đổi nhãn SourceRevision/ExpectedRevision thành R02 và chạy lại. Không được chỉ sửa expected cho “xám lại” mà không có công thức và change record. Ca W-B phải giữ expected cũ vì function Wave không đổi.

### 10.4. Phục hồi và thay đổi phá hợp đồng

Nếu kết quả ngoài phạm vi, phục hồi asset SurfaceMix R01 từ snapshot đã chốt, Apply/Save, mở lại từng parent và phục hồi expected R01 trong proof. Ghi lý do rollback, asset path và những ca đã chạy lại. Không giữ ảnh R02 để đại diện R01 sau phục hồi.

Ca phá chữ ký chỉ nên làm ở bản sao tách biệt: nhân bản function và parent thử, xóa một input của function sao rồi quan sát liên kết/lỗi trên parent thử. Không thực hiện trên asset chuẩn đang dùng cho phòng mẫu. Mục tiêu là thấy compiler có thể bắt thiếu kết nối, còn đổi nghĩa cùng kiểu vẫn cần hợp đồng và oracle bắt.

## 11. Nghiệm thu theo cổng, không ký một nhãn cho mọi thứ

Dùng các trạng thái hồ sơ đơn giản: Draft → SchemaAudited → Compiled → Observed → AcceptedForFixture. Đây là quy trình thủ công của bài, không phải enum do Unreal tự quản lý. Từ Compiled có thể quay về Draft khi sửa dây; khi đổi function revision, các bằng chứng quan sát cũ không tự chuyển sang revision mới.

Một ca được chốt phải có CaseId, revision, input, expected, observed, điều kiện quan sát và bằng chứng. Với các cổng chưa làm, giữ NOT RUN. Nếu không đủ cấu hình để đánh giá, dùng UNQUALIFIED kèm lý do. Không đổi thành PASS để làm bảng trông trọn.

| ID | Thao tác kiểm | Điều kiện kỳ vọng | Observed ban đầu |
|---|---|---|---|
| A01 | Đối chiếu hai function đúng path | Không gọi nhầm bản sao cùng tên | NOT RUN |
| A02 | Audit input/output và description | Đúng kiểu, thứ tự, miền và ý nghĩa ở mục 5–6 | NOT RUN |
| A03 | Bỏ một input bắt buộc trên caller thử riêng | Không được xem là ca hợp lệ dùng preview ngầm | NOT RUN |
| A04 | Audit Sine | Period=1; UV chỉ lấy R | NOT RUN |
| A05 | Chạy W-A, W-B, W-D | Phân biệt tâm, đỉnh và đáy sóng | NOT RUN |
| A06 | Chạy W-F và W-H | V không tác động; Repeats có tác động đúng | NOT RUN |
| A07 | Chạy S-A, S-B, S-C | Hai đầu và phép phối 0.25 đúng oracle | NOT RUN |
| A08 | Chạy S-D, S-E | Mask ngoài miền bị giới hạn theo hợp đồng | NOT RUN |
| A09 | Chạy S-F | Clamp từng đầu nhám trước Lerp; metallic giới hạn | NOT RUN |
| A10 | Positive control Surface | ExpectedRough sai làm chỉ thị xanh lá đổi | NOT RUN |
| A11 | Positive control Wave | ExpectedMask sai làm chỉ thị đều đổi | NOT RUN |
| A12 | Đọc Parent của bốn MI mẫu | Hai MI đúng Ceramic, hai MI đúng Wood | NOT RUN |
| A13 | Thay MI_CeramicSand.RoughB trên bản thử | Không đổi override của MI_CeramicBlue | NOT RUN |
| A14 | Quan sát patch WoodDark UV0 | Dải theo U, không theo V, đúng số chu kỳ đặc tả | NOT RUN |
| A15 | Compile hai parent và hai proof | Không có lỗi ở cấu hình đã ghi | NOT RUN |
| A16 | Áp dụng R02 theo snapshot | Nhám đổi ở hai parent, màu/mask giữ nguyên | NOT RUN |
| A17 | Dùng expected R01 rồi R02 cho S-C | Thấy transition và đối chiếu revision đúng | NOT RUN |
| A18 | Phục hồi baseline khi kết thúc thử | Asset và expected cùng R01 hoặc cùng revision bàn giao | NOT RUN |

A03 chỉ chạy ở bản sao thử hoặc caller disposable được quản lý riêng, không phá tài nguyên sản phẩm. Nó kiểm tính bắt buộc của input, không yêu cầu một thông báo lỗi được bịa sẵn. Ghi thông báo thật của engine đang dùng. A13 phục hồi giá trị sau kiểm hoặc bỏ bản thử, không lẫn vào số mẫu ở mục 7.

Mẫu phiếu tối thiểu:

```text
CaseId=S-C
SourceRevision=R01
ExpectedRevision=R01
FunctionPath=<path thực>
CallerPath=<path thực>
Inputs=ColorA(...); ColorB(...); Mask=0.25; RoughA=0.2; RoughB=0.8; Metal=0
Expected=Color(0.3,0.4,0.4); Rough=0.35; Metal=0
EvidenceKind=graph audit + visual indicator, not numeric readback
Observed=NOT RUN
Conditions=<engine, RHI, viewport, exposure và patch thực>
Evidence=<ảnh/ghi chú sau khi chạy, hoặc empty>
Decision=NOT RUN
```

AcceptedForFixture chỉ dành cho phạm vi Editor đã ghi. Nó không đồng nghĩa đã QA toàn trò chơi, hỗ trợ mọi platform hoặc được phép phát hành. Nếu người học mới audit graph mà chưa có Unreal, bàn giao đặc tả và oracle vẫn hữu ích nhưng phải giữ cổng compile/observed chưa chạy.

### 11.1. Chốt hồ sơ mà không đánh đồng đặc tả với thực thi

Khi chuyển bài cho người dựng hoặc người rà soát tiếp theo, không chỉ gửi ảnh graph. Dùng sáu cổng dưới đây để nối danh mục tài nguyên, hợp đồng và 18 ca nghiệm thu thành một kết luận có thể kiểm lại. Đây là mẫu quản lý bằng chứng của fixture, không phải tính năng hay kết quả do Unreal tự cấp.

| Cổng | Hồ sơ phải nối được với nhau | Điều kiện chưa đủ và hành động tiếp |
|---|---|---|
| G0 — Định danh | Manifest ghi hai function, bốn parent, sáu instance; path đầy đủ, revision và snapshot phục hồi | Asset chỉ trùng tên nhưng khác path: chưa đủ xác nhận consumer; đọc lại tham chiếu trước mọi kết luận |
| G1 — Hợp đồng | A02–A04 gắn với pin thực, input bắt buộc, Sine Period=1 và UV chỉ lấy U | Chỉ có bảng schema, chưa mở graph: giữ audit graph NOT RUN, không dùng tài liệu thay ảnh/ghi chú kiểm thực |
| G2 — Oracle | W-B/W-F chứng minh kỳ vọng độc lập V; W-H nhạy Repeats; S-C/S-F tách phối thường với chính sách clamp biên | Expected lấy từ Actual hoặc thiếu phép tính: lập lại oracle độc lập trước khi dùng proof |
| G3 — Consumer và chỉ thị | A10–A15 nối ảnh/ghi chú compile thật với đúng parent, instance, CaseId và positive control đã phục hồi | Proof luôn xám hoặc compile chưa chạy: chưa chốt Observed; kiểm gán material, override và dây chỉ thị, không sửa expected để ép khớp |
| G4 — Thay đổi dùng chung | A16–A17 ghi R01→R02 của SurfaceMix, S-C roughness 0.35→0.28; W-B giữ mask 1 làm đối chứng không phụ thuộc | SourceRevision và ExpectedRevision lệch mà không ghi ca chuyển tiếp: tách hồ sơ, bỏ hiệu lực kết luận cũ cho revision mới |
| G5 — Đóng và bàn giao | A18 ghi revision cuối, snapshot, asset và expected cùng revision; liệt kê ca chưa làm cùng giới hạn Editor | Không có đường phục hồi xác định: không thử sửa baseline; bàn giao thiết kế revision, giữ thử nghiệm NOT RUN |

**Nhánh ngoại lệ khi nhận lại hồ sơ:** Nếu ảnh có nhãn R01 nhưng manifest đang bàn giao R02, không suy ảnh “vẫn gần giống nên dùng được”. Người nhận ghi rõ bằng chứng đó chỉ thuộc R01, yêu cầu bổ sung bằng chứng R02 hoặc phục hồi cả asset lẫn expected về R01. Nếu chưa có Unreal để làm bước ấy, giữ phần thực thi NOT RUN; nếu đã chạy nhưng thiếu điều kiện ảnh/path thì ghi UNQUALIFIED kèm phần thiếu. Không có nhánh nào tự biến thiếu bằng chứng thành PASS.

Phiếu kết luận cuối cần nêu: revision bàn giao; những cổng đã có bằng chứng thực; các cổng còn NOT RUN/UNQUALIFIED; sai khác chưa giải thích; người dựng cần làm tiếp ca nào. Với chính tài liệu hiện tại, schema và oracle là đặc tả có thể rà trên giấy, còn asset, compile và quan sát chưa thực hiện. Vì vậy chỉ bàn giao **đặc tả để dựng lại**, không ghi AcceptedForFixture, không suy sang đóng gói nền tảng hoặc hiệu năng GPU.

## Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân cần kiểm | Hậu quả nếu bỏ qua | Cách sửa có phạm vi |
|---|---|---|---|
| Function nhỏ gọn nhưng không ai hiểu pin | Đặt tên A/B/X thiếu description | Consumer truyền sai nghĩa vẫn compile | Ghi kiểu, miền, đơn vị, chính sách và ví dụ |
| Không nối input mà preview vẫn đẹp | Bật default vô tình hoặc đang nhìn preview function | Thiếu dữ liệu caller bị che | Audit checkbox, chạy ca thiếu input ở bản thử |
| Hai mẫu cùng đổi khi chỉ định đổi một | Sửa parent/function thay vì MI | Mất độc lập cấu hình mẫu | Đọc asset path và Parent trước chỉnh |
| Chỉ Wood không nhận chính sách nhám mới | Roughness nối tắt hoặc gọi function khác | Shared logic chỉ tồn tại trên sơ đồ tưởng tượng | Trace output tới Main ở từng caller |
| Sine ra nhịp khác bảng | Period hoặc đơn vị đầu vào khác | Repeats không còn nghĩa chu kỳ đã công bố | Ghi Period=1, bỏ chuyển radian thừa |
| Dải xoay hoặc nhảy trên sphere | UV mesh khác patch, seam hoặc tiling | Sửa công thức đúng để chữa dữ liệu mesh | Kiểm patch UV chuẩn rồi mới kiểm sphere |
| Ca thường đúng, ca S-F sai | Clamp đặt sau Lerp | Chính sách miền biên sai | Đưa Saturate về hai đầu nhám như hợp đồng |
| Màu không như số bảng | Nhập sRGB/hex như linear, alpha chưa bỏ | Khó phân biệt nguồn lỗi với ánh sáng | Nhập linear rõ, mask RGB, dùng proof màu |
| Proof luôn xám | Wrong material, expected tự lấy từ actual, override chưa bật | Một bộ kiểm không hoạt động được ký PASS | Bắt buộc positive control và path kiểm |
| Proof sai trên phần lớn patch | Dùng UV bề mặt cho oracle một điểm | Kết luận nhầm công thức lỗi | Dùng SampleU/SampleV cố định trong proof |
| Revision “không phá pin” vẫn làm hình đổi | Thay hành vi nhưng không quản consumer | Bằng chứng R01 bị dùng sai cho R02 | Ghi semantic revision, cập nhật ca có lý do |
| Xóa pin rồi tạo lại cùng tên gây đứt dây | Nhầm tên hiển thị với danh tính liên kết | Caller hỏng sau Apply | Version hoặc migrate có kiểm, không sửa baseline tùy tiện |
| Function trở thành hộp chứa hàng chục cờ | Gộp nhiều ý nghĩa thay đổi khác nhau | Tăng tải hiểu và phạm vi regression | Tách theo hợp đồng, không theo số node |
| Tuyên bố nhẹ GPU vì graph ít ô | Nhầm trừu tượng nguồn với chi phí shader | Quyết định kỹ thuật thiếu dữ liệu | Ghi NOT MEASURED; đo riêng nếu cần |
| Rollback xong proof vẫn báo sai | Expected còn ở revision mới | Lẫn lỗi asset với lỗi hồ sơ | Phục hồi asset và expected cùng revision |

Không có quy tắc “Material Function luôn tốt hơn copy”. Khi hai nhu cầu chỉ tình cờ giống vài node nhưng khác chính sách thay đổi, dùng chung quá sớm làm mỗi sửa nhỏ chạm nhiều consumer. Hãy giữ một API nhỏ có ý nghĩa ổn định, ghi các consumer đã biết và chấp nhận hai implementation độc lập khi đó là ranh giới thực.

Cũng không có quy tắc “không bao giờ có Parameter trong function”. Engine cho phép những kiểu tổ chức khác; bài chọn không đặt parameter ở đó để quyền sở hữu cấu hình hiện rõ. Khi đánh giá graph người khác, phân biệt quyết định của fixture với giới hạn nền tảng.

## Bài thực hành

Làm trên bản sao bài tập hoặc graph mới, không tra đáp án trước. Mỗi bài yêu cầu cả công thức, số đối chiếu và lý do đặt thay đổi ở đâu. Không cần thêm texture, code runtime hoặc plugin.

### Bài 1. Đổi palette nhưng không đổi quy tắc

Tạo một cấu hình Ceramic mới bằng cách tự ghi vào phiếu, chưa cần thêm asset ngoài phạm vi lab: ColorA=(0.2, 0.4, 0.6), ColorB=(0.6, 0.2, 0.1), Blend=0.75, RoughA=0.3, RoughB=0.7, Metallic=0. Tính ba output R01. Chỉ ra nơi sửa thích hợp nếu đây là một mẫu trưng bày riêng.

<details>
<summary>Tự đối chiếu bài 1</summary>

BaseColor=(0.5, 0.25, 0.225); Roughness=0.6; Metallic=0. Giá trị lấy trọng số A=0.25 và B=0.75, không đảo hai trọng số. Tạo/đổi Material Instance của parent Ceramic vì chỉ cấu hình mẫu thay đổi. Không sửa function, không nhân bản graph phối.

</details>

### Bài 2. Bắt sai chính sách clamp

Một người viết RoughnessOut=Saturate(Lerp(RoughA,RoughB,a)). Chọn RoughA=-0.4, RoughB=1.4, a=0.25. Tính kết quả của implementation ấy và hợp đồng R01, rồi giải thích vì sao ca đầu vào trong 0..1 không phát hiện vấn đề.

<details>
<summary>Tự đối chiếu bài 2</summary>

Phối trước giới hạn cho -0.4×0.75+1.4×0.25=0.05; giới hạn vẫn là 0.05. Hợp đồng giới hạn hai đầu thành 0 và 1 trước, nên được 0.25. Khi hai đầu đã trong 0..1, Lerp với alpha trong miền cũng nằm trong miền; hai graph có thể trùng ở tất cả các ca thông thường. Vì vậy ca biên được chọn từ chính sách, không chọn ngẫu nhiên cho đủ số hàng.

</details>

### Bài 3. Tách đơn vị của sóng

Với Period=1, Repeats=2, Phase=0.25 và UV=(0.125,0.9), tính cycle, mask. Nếu chỉ đổi V từ 0.9 về 0, output có đổi không? Viết một ca khác để chắc chắn Repeats không bị bỏ dây.

<details>
<summary>Tự đối chiếu bài 3</summary>

Cycle=0.125×2+0.25=0.5; sin(pi)=0 nên mask lý tưởng 0.5. V không tác động vì chỉ lấy R của UV. Có thể dùng U=0.125, Phase=0: Repeats=2 cho cycle=0.25 và mask=1, trong khi Repeats=1 cho cycle=0.125 và mask xấp xỉ 0.853553. Không dùng U=0 vì ở Phase=0 nhiều Repeats cùng cho mask 0.5.

</details>

### Bài 4. Một yêu cầu đổi nhám có hai cách hiểu

Người phụ trách trưng bày nói “mẫu gỗ ấm cần nhám hơn”, rồi lần khác nói “mọi vật liệu dùng công thức phối phải giảm 20% nhám”. Với từng câu, chỉ ra đơn vị sửa, những consumer cần kiểm và dữ liệu không được tự ý thay.

<details>
<summary>Tự đối chiếu bài 4</summary>

Câu thứ nhất thuộc MI_WoodWarm, chỉnh RoughA/RoughB theo yêu cầu và kiểm cấu hình ấy; không tác động function hay MI_WoodDark. Câu thứ hai là thay đổi hành vi shared SurfaceMix kiểu R02: kiểm Ceramic, Wood, các MI và ProofSurface; ProofWave là đối chứng không phụ thuộc. Không đổi palette, UV, metallic hoặc override để làm ảnh “đồng đều”. Cả hai trường hợp đều cần ghi giá trị cụ thể chứ không chỉ ghi “đã nhám hơn”.

</details>

### Bài 5. Thiết kế ca âm cho bộ proof

Bạn nhập ExpectedRough sai nhưng ảnh proof không đổi. Nêu ít nhất bốn giả thuyết khác nhau trước khi sửa function. Sau đó tính ProofRGB của S-C nếu ExpectedRough=0.40, các expected khác đúng, dùng R01.

<details>
<summary>Tự đối chiếu bài 5</summary>

Các giả thuyết: patch gán nhầm MI; ô override ExpectedRough chưa bật; nhánh RoughError không nối vào kênh G; Emissive đang dùng nhánh khác; expected lấy từ actual thay vì parameter; chưa áp dụng thay đổi đúng asset. Kiểm theo đường dữ liệu và path, không sửa phép Lerp trước. Sai khác nhám=0.05; nhân 10 được 0.5; chỉ thị lý tưởng là (0.05,0.50,0.05). Đây là oracle của chỉ thị, không phải bảo đảm mã màu pixel sau tone mapping.

</details>

### Bài 6. Bàn giao một cấu hình mới từ hợp đồng tới cổng kiểm

Lập phiếu cho một mẫu gỗ nghiên cứu độc lập tên WoodStudy, chỉ trên giấy, không thêm vào số asset của artifact chuẩn. Dùng hai function R01 với ColorA=(0.2, 0.1, 0.04), ColorB=(0.6, 0.3, 0.1), RoughA=0.25, RoughB=0.75, Metallic=0, Repeats=2, Phase=0.125. Điểm kiểm là UV=(0.0625, 0.8). Không có ảnh graph, log compile hoặc ảnh viewport nào được cung cấp.

Đầu ra phải gồm: (a) chuỗi caller→function và nơi sở hữu cấu hình; (b) cycle, Mask01 và ba output surface tại điểm kiểm; (c) một ca cố ý sai cho mỗi proof và giá trị chỉ thị lý tưởng; (d) quyết định đối với yêu cầu Repeats=0 theo hợp đồng preset của phòng mẫu; (e) phiếu G0–G5 phân biệt phần tính tay với phần chưa chạy. Giải thích vì sao không cần thay SurfaceMix và vì sao MI_CeramicBlue không thuộc phạm vi sửa cấu hình này.

<details>
<summary>Tự đối chiếu bài 6: rubric tổng hợp</summary>

- **Ranh giới:** cấu hình thuộc một instance nghiên cứu của parent Wood; caller Wood dùng WaveMask rồi SurfaceMix, không đặt palette vào function. Đây chỉ là phương án trên giấy, không khẳng định instance đã tồn tại. Không sửa function nên không chủ ý đổi CeramicBlue hay các preset chuẩn.
- **Oracle R01:** cycle=0.0625×2+0.125=0.25; Mask01=1. Với alpha bằng 1, BaseColorOut=(0.6, 0.3, 0.1), RoughnessOut=0.75, MetallicOut=0. Hai function hiện có đủ biểu đạt yêu cầu nên không cần revision shared mới.
- **Ca âm Wave:** giữ input, đặt ExpectedMask=0.9 thay vì 1; sai khác lý tưởng 0.1 nên ba kênh chỉ thị đều 0.95. **Ca âm Surface:** truyền MaskIn=1, giữ ExpectedColor và ExpectedMetal đúng, đặt ExpectedRough=0.65 thay vì 0.75; chỉ thị lý tưởng là (0.05, 0.95, 0.05). Sau mỗi ca, phục hồi expected chuẩn; các số này không phải pixel đã đo.
- **Biên preset:** Repeats=0 nằm ngoài miền cấu hình nghệ thuật 1..16 đã công bố. Phiếu preset phải trả lại để chọn giá trị hợp lệ hoặc đề xuất đổi hợp đồng riêng; không âm thầm clamp thành 1. Function toán học vẫn có thể cho mask hằng theo Phase khi Repeats=0, vì nó không có bộ từ chối input runtime. Phân biệt ngoài hợp đồng preset với lỗi compiler.
- **Kết luận bằng chứng:** G0 còn thiếu path/snapshot thực; G1 thiếu audit graph; G2 có phép tính expected trên giấy; G3 thiếu compile, gán material và positive control quan sát; G4 chỉ ghi “không đề xuất sửa function”, không giả đã thử R02; G5 bàn giao phiếu đặc tả cùng danh sách thiếu. Các cổng engine còn NOT RUN, chi phí NOT MEASURED. Không dùng G2 để tự nâng toàn mẫu thành AcceptedForFixture.

Một phiếu đạt phải giải thích đủ năm nhóm trên. Tính đúng số nhưng không chỉ ra giới hạn bằng chứng, hoặc sửa shared function chỉ để đổi một preset, vẫn chưa hoàn tất yêu cầu thiết kế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể gán Material Function trực tiếp lên sphere như một Material?
2. Kiểu Float3 đúng đã đủ bảo đảm ColorA có ý nghĩa đúng chưa?
3. Preview Value và default cho input chưa nối khác nhau thế nào trong fixture?
4. Vì sao function nên trả nhiều output riêng thay vì một pin Result mơ hồ?
5. Một graph compile sạch có chứng minh số oracle đúng không?
6. Vì sao proof Wave dùng PointUV còn parent Wood dùng TextureCoordinate?
7. Khi nào sửa shared function không phá pin nhưng vẫn cần kiểm mọi consumer?
8. Function dùng chung có đồng nghĩa GPU cache kết quả cho cả phòng mẫu không?

<details>
<summary>Gợi ý trả lời tự kiểm</summary>

1. Function là mạng biểu thức dùng bên trong graph; Material mới cung cấp ngữ cảnh bề mặt và các đầu vào Main. Caller của bài nối kết quả function tới Material.
2. Chưa. Còn miền, hệ màu, thứ tự thành phần và nghĩa. Một vector normal hoặc RGB nhập sai hệ màu vẫn có thể đúng số kênh.
3. Preview giúp quan sát khi sửa function; default cho phép lời gọi không nối dùng giá trị thay thế. Bài tắt default để bắt buộc caller truyền đủ.
4. Mỗi output có kiểu/nghĩa và đường dùng rõ, dễ trace BaseColor, Roughness, Metallic. Nhiều output không tự có nghĩa tốt nếu thiếu mô tả.
5. Không. Compile xác nhận tính hợp lệ trong cấu hình, không xác nhận yêu cầu nghiệp vụ hay công thức.
6. PointUV cô lập một ca số để expected duy nhất hợp lệ trên patch. TextureCoordinate thay đổi theo mesh để tạo dải trong hình trưng bày.
7. Khi thay công thức, đơn vị, miền, default hoặc nghĩa output. Không đứt dây không có nghĩa không đổi hành vi.
8. Không. Đây là tổ chức nguồn dùng chung; chưa có dữ liệu đo hoặc cam kết cache giữa pixel/consumer.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Hai function đúng asset path và không chỉnh tài nguyên Engine.
- [ ] H1 và mục tiêu phù hợp chia logic dùng chung, không lạc sang một thư viện shader tổng quát.
- [ ] Kiểu, tên, thứ tự, description và miền từng input/output được ghi.
- [ ] Mọi input của artifact bắt buộc; preview/default đã phân biệt.
- [ ] Sine đặt Period=1, UV lấy U, không lẫn radian với chu kỳ.
- [ ] SurfaceMix giới hạn mask, từng đầu roughness và metallic đúng chỗ.
- [ ] Caller chuyển màu qua RGB và nối output tới đúng Main input.
- [ ] Cả hai parent gọi đúng shared function, không có đường bypass.
- [ ] Bốn instance đúng Parent, số override và ý nghĩa phi kim.
- [ ] Patch có UV0 và transform được ghi; sphere không dùng làm oracle UV.
- [ ] Hai proof có expected độc lập, positive control và nhãn revision.
- [ ] Các ca chuẩn, biên và ca âm có expected/observed tách biệt.
- [ ] Compile, graph audit, quan sát và phép đo được báo riêng.
- [ ] R02 có danh sách consumer, oracle, snapshot và đường phục hồi.
- [ ] Tài liệu không tuyên bố đã chạy Unreal hoặc đo GPU khi chưa làm.
- [ ] Hồ sơ chỉ nghiệm thu fixture hữu hạn, không tự nâng thành QA/phát hành.

## Tổng kết / Ghi nhớ

**Kết luận:** Giá trị của Material Function nằm ở một quy tắc có tên, có hợp đồng và có phạm vi thay đổi đọc được. Trong phòng mẫu này, palette thuộc instance, cấu hình bề mặt thuộc parent, phép phối thuộc function và bằng chứng thuộc từng revision. Giữ bốn trách nhiệm ấy tách bạch giúp dùng chung mà không biến một lần sửa nhỏ thành hàng loạt thay đổi không ai giải thích được.

## Tài liệu tham khảo

Các liên kết sau là tài liệu Epic chính thức được đối chiếu cho UE 5.6. Khi dựng bằng bản khác, ghi version thực và kiểm lại tên UI/hành vi liên quan. Không dùng sự tồn tại của tài liệu làm bằng chứng project đã được thực thi.

- [Material Functions Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-functions-overview?application_version=5.6): khái niệm thư viện, đầu vào/đầu ra và tác động thay đổi.
- [Creating and Using Material Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-and-using-material-functions-in-unreal-engine?application_version=5.6): tạo tài nguyên và đưa lời gọi vào Material.
- [Material Function Expressions](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-function-expressions-in-unreal-engine?application_version=5.6): FunctionInput, FunctionOutput và cấu hình liên quan.
- [Math Material Expressions](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6): Lerp, Saturate, các phép toán và Sine.
- [Material Inputs](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-inputs-in-unreal-engine?application_version=5.6): các thuộc tính của parent Material.
- [Material Instances](https://dev.epicgames.com/documentation/en-us/unreal-engine/instanced-materials-in-unreal-engine?application_version=5.6): quan hệ parent, tham số và instance.
- [Physically Based Materials](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine?application_version=5.6): bối cảnh Base Color, Roughness, Metallic và Specular.
