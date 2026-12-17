# Đọc chi phí shader, overdraw và số biến thể khi thiết kế vật liệu

> **Trọng tâm:** Một vật liệu có thể gọn trong Material Graph nhưng đắt khi phủ nhiều màn hình; một vật liệu rẻ trên từng pixel vẫn có thể làm khung hình nặng khi chồng nhiều lớp. Hãy tách ba câu hỏi: chương trình shader làm gì, cảnh bắt GPU làm việc ở đâu, và dự án đang duy trì bao nhiêu cấu hình tĩnh. Màu trong chế độ chẩn đoán là đầu mối, không phải đồng hồ đo mili giây.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt số node, thống kê shader đã biên dịch, thời gian GPU của pass và thời gian toàn khung hình.
2. Thiết kế phép so sánh có kiểm soát cho vật liệu thẻ trưng bày trong một bảo tàng ảo, bao gồm lớp phủ trong suốt chồng nhau.
3. Dùng Material Editor Stats, Platform Stats và chế độ Shader Complexity để đặt giả thuyết, rồi yêu cầu bằng chứng GPU thích hợp trước khi kết luận.
4. Đếm các cấu hình static parameter thực sự được sử dụng mà không nhầm chúng với số Material Instance, số shader nhị phân hoặc số PSO.
5. Lập hồ sơ chấp nhận riêng cho hình ảnh, chi phí chạy và độ phức tạp duy trì biến thể; biết trả kết quả “chưa đủ dữ liệu” khi cần.

## 1. Bối cảnh và phạm vi

Đây là bài trong phần **Vật liệu** của lộ trình phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Tình huống chỉ sử dụng các tấm giới thiệu hiện vật, bảng màu và họa tiết hình học. Không cần tải nội dung bên ngoài, viết C++, tạo plugin hay thay đổi mã nguồn engine.

**Mốc hướng dẫn:** các thao tác vật liệu và lệnh chẩn đoán được đối chiếu với tài liệu Epic UE 5.6. Ghi phiên bản thực tế của dự án trước khi làm; giao diện, tên pass và mức hỗ trợ thay đổi theo phiên bản, RHI và nền tảng. Phần Material Analyzer là tiện ích bổ sung, được dẫn bằng trang tài liệu hiện hành, không giả định nó tồn tại ở cùng vị trí trong mọi bản UE.

**Trạng thái bằng chứng của bài:** đây là đặc tả thực hành có thể dựng lại, không phải báo cáo đã chạy Unreal Editor. Không có shader nào được khẳng định đã compile, không có ảnh chụp hay số mili giây đo thật được cung cấp. Các giá trị cấu hình là đầu vào của bài; các phép tính đại số là mô hình; mọi số liệu minh họa hiệu năng đều được đánh dấu giả lập. Khi công cụ không hỗ trợ, điền `UNAVAILABLE` cùng lý do thay vì điền 0.

## 2. Ba trục chi phí không được gộp làm một

### 2.1. Chương trình shader

Material Graph là mô tả của tác giả, không phải danh sách instruction cuối. Node không nối tới output liên quan có thể bị loại; hai graph khác nhau có thể cho thống kê giống nhau. Không tính “mỗi Multiply bằng một đơn vị, mỗi texture bằng một đơn vị”.

Một instruction count phải có nhãn loại shader/pass, platform, feature level, quality và trạng thái compile. Chi phí bộ nhớ, độ trễ và cách compiler hạ biểu thức không được biểu diễn đầy đủ bằng số node.

### 2.2. Công việc trên màn hình

Cùng vật liệu nhưng vùng phủ, số lớp nhìn xuyên, kích thước tam giác và các pass khác có thể tạo tải khác. Tám Actor cạnh nhau không giống tám Actor thẳng hàng trước camera. Overdraw liên quan công việc tại vùng màn hình trùng nhau, không phải chỉ số Actor.

```text
Vung phu × cong viec shader × muc chong lop
la mo hinh tu duy, KHONG la cong thuc du doan GPU ms.
```

Không suy ra gấp đôi lớp thì gấp đôi thời gian: depth test, loại bề mặt khuất, chi phí cố định và lịch thực thi đều cần xét.

### 2.3. Dữ liệu biến thể

Static switch có thể loại nhánh không cần nhưng tạo thêm tổ hợp tác giả phải quản lý. Ba MI khác màu không nhất thiết là ba cấu hình tĩnh. Hai thumbnail giống nhau cũng chưa chứng minh parent và override giống nhau.

| Câu hỏi | Bằng chứng cần |
| --- | --- |
| Shader thống kê khác nhau? | Stats cùng compile context |
| Vùng nào đáng điều tra? | Ảnh chẩn đoán cùng camera và thang màu |
| GPU time có giảm? | Capture cùng điều kiện, tổng và pass |
| Có bao nhiêu cấu hình tĩnh đang dùng? | Inventory đã giải quyết kế thừa |
| Có đáp ứng hình ảnh? | Tiêu chí và ảnh Lit, không chỉ số GPU |

## 3. Đọc đúng công cụ trước khi tối ưu

### 3.1. Material Editor Stats và Platform Stats

Trong Material Editor, bật **Stats** và **Platform Stats** qua menu Window hoặc nút tương ứng của phiên bản đang dùng. Stats cho ngữ cảnh xem hiện tại; Platform Stats giúp xem thông tin theo nền tảng/shader platform được cài và hỗ trợ. Nếu nền tảng yêu cầu thành phần compiler chưa cài, ghi thiếu công cụ; không dùng thống kê desktop giả làm thống kê thiết bị đó.

Mỗi lần chụp, ghi tên asset, static values, shader platform, feature level, quality và nguyên văn nhãn hàng đang đọc. Đợi tác vụ compile hoàn thành; trạng thái lỗi hoặc đang biên dịch làm lần ghi chưa hợp lệ. Không tự đặt tên một trường “tổng instruction” nếu UI thực tế đang hiển thị nhiều loại khác nhau.

Material Editor có thể dùng preview mesh và điều kiện preview riêng. Nó không thay thế cảnh game. Xem bảng Stats là kiểm tra chương trình ở một ngữ cảnh, không phải đo thời gian GPU của phòng bảo tàng. [Epic: Material Editor UI, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-editor-ui?application_version=5.6).

### 3.2. Shader Complexity

Trong Level Viewport, dùng menu View Mode hoặc lệnh `viewmode shadercomplexity`. Lưu ảnh cùng camera và cùng chú giải màu. Đây là chế độ định vị vùng đáng xem; không phải bộ đếm chính xác mọi nguồn chi phí trên GPU.

Tài liệu Epic mô tả phép biểu diễn dựa trên instruction count và lưu ý nó không phản ánh đầy đủ những thao tác có chi phí khác nhau. Vì thế, hai vùng cùng màu chưa chắc cùng thời gian thực thi. Không đổi thang hiển thị giữa ảnh trước và sau; nếu bắt buộc đổi, coi chúng là hai chuỗi ảnh khác nhau. [Epic: Viewport Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6).

### 3.3. Quad Overdraw là nhánh chẩn đoán bổ sung

Nếu bản Editor và đường dựng hình hỗ trợ, kiểm tra mục **Quad Overdraw** hoặc **Shader Complexity & Quads** trong các chế độ tối ưu hóa. Ghi đúng tên chế độ thực sự đã dùng. Chế độ liên quan quad giúp chú ý tới công việc theo nhóm pixel và hình học nhỏ, không phải chỉ đếm lớp trong suốt.

Không lấy số lớp tám trong bài rồi gọi đó là “quad overdraw bằng 8”. Hai đại lượng không tương đương. Nếu menu không có hoặc không cho kết quả đáng tin trong ngữ cảnh của bạn, đánh dấu nhánh này không hỗ trợ. Bài vẫn tiếp tục bằng ảnh Lit, Shader Complexity nếu có, và bằng chứng GPU. Không sửa cấu hình toàn dự án chỉ để ép một hình chẩn đoán xuất hiện.

### 3.4. Thời gian GPU

Dùng `stat unit` để có bối cảnh Frame, Game, Draw và GPU; `stat gpu` để xem nhóm thống kê GPU khi khả dụng. `ProfileGPU` chụp thông tin công việc GPU của view đang được dựng, rồi đọc các draw event/pass mà công cụ thực sự hiển thị. Không giả định tên pass giống nhau giữa mọi phiên bản.

Đo ở chế độ hiển thị bình thường, không đo Shader Complexity rồi gọi đó là chi phí vật liệu game. Overlay và capture cũng có overhead; giữ cách đo nhất quán, tránh lấy frame mở cửa sổ công cụ làm mẫu đại diện. Tài liệu Epic xác nhận vai trò của các lệnh này, không cung cấp một ngân sách vật liệu chung cho tất cả trò chơi. [Epic: Stat Commands, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6), [Epic: Graphics Programming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/graphics-programming-overview-for-unreal-engine?application_version=5.6).

## 4. Quy trình quyết định

```mermaid
flowchart TD
    A["Chốt yêu cầu bảng trưng bày"] --> B["Ghi engine, RHI, máy và camera"]
    B --> C["Dựng fixture có đối chứng"]
    C --> D["Kiểm tra hình ảnh trong Lit"]
    D --> E{"Đúng nội dung và độ phủ?"}
    E -- "Không" --> F["Sửa artifact, chưa đo để nghiệm thu"]
    F --> C
    E -- "Có" --> G["Ghi Stats và cấu hình static"]
    G --> H["Chụp view chẩn đoán cùng camera"]
    H --> I["Đặt giả thuyết về vùng hoặc pass"]
    I --> J["Trở lại Lit, làm nóng và đo GPU"]
    J --> K{"Dữ liệu có so sánh được?"}
    K -- "Không" --> L["Ghi inconclusive và nguyên nhân"]
    L --> B
    K -- "Có" --> M["Đọc tổng GPU cùng pass liên quan"]
    M --> N["Đối chiếu chất lượng và inventory"]
    N --> O{"Đủ cả ba cổng?"}
    O -- "Chưa" --> P["Giữ baseline hoặc thu thêm bằng chứng"]
    O -- "Đủ" --> Q["Lưu quyết định và phạm vi áp dụng"]
```

Giữ ba cổng riêng giúp tránh hai kiểu tối ưu sai: đạt tốc độ nhờ làm mất yêu cầu thị giác, hoặc giảm một chỉ số biên dịch nhưng đẩy gánh nặng sang pass khác. Không cần chờ một graph “hoàn hảo” mới đo; cần một thay đổi có giả thuyết rõ và một đối chứng đủ ổn định.

## 5. Sản phẩm mẫu: phòng thử thẻ trưng bày bảo tàng

### 5.1. Câu chuyện sản phẩm

Một bảo tàng ảo muốn các bảng giới thiệu hiện vật có hai màu nhận diện và họa tiết sọc. Phần lớn bảng là tấm đặc; một số tấm mô phỏng lớp mica màu. Người thiết kế đề nghị dùng một hệ vật liệu có thể bật họa tiết, đổi sắc màu và thử mức chồng lớp.

Sản phẩm của bài là **một level thử riêng**, ba parent material cùng sáu material instance và một bộ hồ sơ đo. Mục tiêu không phải chứng minh mica luôn đắt hơn mọi vật liệu đặc. Mục tiêu là tạo một thiết bị thí nghiệm đủ rõ để không gán nhầm nguyên nhân.

**Điều kiện đầu vào tự chọn cho bài:**

- Dự án thử Blueprint trống, đơn vị cm, một người dùng, không cần mạng.
- Dùng material Surface kiểu truyền thống; không chuyển dự án đang dùng Substrate chỉ vì bài này. Nếu dự án hiện tại không phù hợp, tạo dự án thử riêng.
- Renderer, RHI và quality được chọn trước và giữ nguyên suốt một đợt đo.
- Dùng mesh Plane tích hợp của engine có kích thước danh nghĩa 100 × 100 cm; xác minh bounds thực tế trước khi dựa vào transform dưới đây.
- Không cần texture bên ngoài, ánh sáng động, reflection, vật lý, hoạt ảnh hay hiệu ứng khác.
- Unlit là lựa chọn cô lập bài thử màu và lớp phủ, không phải khuyến nghị áp cho mọi bảng trong game thật.

Tạo thư mục `/Game/MuseumMaterialLab/` trong dự án thử của bạn. Mọi thao tác tạo asset dưới đây là hướng dẫn người học thực hiện; không có tài sản Unreal đã được tạo sẵn kèm bài.

### 5.2. Danh sách tài sản chính xác

```text
/Game/MuseumMaterialLab/
  Maps/L_MaterialEvidence
  Materials/M_Card_Opaque
  Materials/M_Card_Masked
  Materials/M_Card_Translucent
  Materials/M_Backdrop
  Instances/MI_O_00
  Instances/MI_O_01
  Instances/MI_O_10
  Instances/MI_O_11
  Instances/MI_M_00
  Instances/MI_T_00
```

Tên hai bit là `Pattern` rồi `Warm`, không đảo thứ tự. `MI_O_10` nghĩa là parent Opaque, bật Pattern và tắt Warm. `MI_O_01` có nền ấm nhưng không họa tiết. Các actor được đặt trong level, không cần Blueprint Construction Script tự sinh.

Bộ hồ sơ ngoài asset có thể là bảng tính hoặc văn bản do người học tự lưu: manifest, variant inventory, case matrix, Stats ledger, capture ledger và decision record. Dùng cùng `RunId` để nối chúng. Không chỉ gửi ảnh không tên rồi yêu cầu người khác đoán trạng thái.

### 5.3. Manifest trước khi dựng

```text
RunId: MuseumCards_<ngay>_<lan>
ExecutionStatus: NOT_RUN
EngineVersion: UNRECORDED
ProjectRevision: UNRECORDED
OS_GPU_Driver: UNRECORDED
RHI_FeatureLevel: UNRECORDED
Renderer: UNRECORDED
MaterialSystem: conventional Surface, Unlit
Quality_Scalability: UNRECORDED
OutputResolution: 1280x720 (muc tieu bai thu)
InternalResolution_ScreenPercentage: UNRECORDED
AA_Upscaler_DynamicResolution: UNRECORDED
VSync_FrameCap: UNRECORDED
RunMode: UNRECORDED
CameraTransform_FOV: theo muc 8, can xac minh
ShaderCompilation: UNRECORDED
BackgroundApplications: UNRECORDED
EvidenceFolder: UNRECORDED
```

1280 × 720 là kích thước đầu ra đề xuất của fixture, không tự bảo đảm kích thước nội bộ. Nếu upscaler hoặc dynamic resolution làm kích thước dựng nội bộ thay đổi, cố định chúng trong dự án thử hoặc ghi rõ và không dùng các capture khác nhau để kết luận trực tiếp. Không dùng `r.SetRes` trong Editor rồi giả định viewport đã đổi đúng; kiểm tra kích thước cửa sổ/view thực tế.

Trong báo cáo, `UNRECORDED` là trường còn thiếu; `NOT_RUN` là chưa thực thi; `UNAVAILABLE` là không hỗ trợ. Không thay các nhãn đó bằng 0, bởi 0 ms là một phát biểu định lượng hoàn toàn khác.

### 5.4. Lý do thiết kế và hợp đồng đầu-cuối

Ca mẫu bắt đầu bằng yêu cầu hai màu, sọc nhận diện và lớp mica; kết thúc bằng level cùng hồ sơ quyết định có thể truy nguyên, **không kết thúc bằng một con số ms tự điền**. Các mục 6–10 là đặc tả triển khai và thu bằng chứng; mục 11 là đầu ra nghiệm thu. Có bốn lựa chọn có chủ đích:

1. **Tách ba parent theo Blend Mode:** đặc, mặt nạ và bán trong suốt có yêu cầu hình ảnh khác nhau. Nhờ vậy inventory giữ được ngữ cảnh, tránh gộp hai bit giống nhau rồi mất thông tin mode.
2. **Dùng Unlit, màu và sọc từ UV:** giảm yếu tố ánh sáng và không cần texture ngoài để dựng lại ca. Đổi lại, kết luận chỉ thuộc fixture này, không tự áp dụng cho vật liệu có texture, chiếu sáng hoặc hiệu ứng khác.
3. **Tách cặp C1/C2 khỏi chuỗi C3/C4/C5:** cặp đầu khảo sát nhánh Pattern; chuỗi sau khảo sát mức chồng lớp với cùng MI. Trộn hai câu hỏi sẽ không biết thay đổi đến từ chương trình hay vùng công việc trên màn hình.
4. **Giữ cổng V, P và D độc lập:** một graph có ít cấu hình hơn vẫn có thể sai hình ảnh hoặc chưa có bằng chứng runtime. Hồ sơ buộc người nhận thấy rõ phần nào đạt, phần nào chưa đo.

| Đầu vào / sự kiện | Đầu ra phải bàn giao | Điều kiện chấp nhận |
| --- | --- | --- |
| Dựng fixture theo thông số đã chốt | Level, graph và sáu MI cùng manifest | Given camera và bounds đã xác minh, When áp từng C0–C7, Then ảnh Lit phải đáp ứng bảng mục 8.5; sai hình ảnh thì chưa xét hiệu năng |
| Đã có artifact đúng hình ảnh | Stats ledger, inventory và kế hoạch capture gắn RunId | Given cùng revision, When tra một dòng, Then xác định được asset, static values, context và bằng chứng hoặc nhãn chưa thực thi |
| Hoàn tất thu bằng chứng thực tế trong phạm vi đã khai báo | Decision record mục 11.4 | Given dữ liệu hợp lệ, When xét V/P/D, Then ghi kết luận có giới hạn; không tự nâng P-lab thành P-product |
| Công cụ target không hỗ trợ GPU timing hoặc Platform Stats | Hồ sơ ngoại lệ, giữ baseline và danh sách bằng chứng còn thiếu | Ghi `UNAVAILABLE` cùng lý do; có thể kiểm tra graph/inventory nhưng quyết định hiệu năng phải là chưa đủ dữ liệu, không lấy số desktop hay dữ liệu giả lập thay thế |

Các dòng trên là **hợp đồng để người học kiểm chứng**, chưa phải biên bản PASS. Ngoại lệ mất công cụ không làm hỏng sản phẩm dữ liệu: bàn giao manifest, inventory, phần đã xác minh và phần bị chặn, rồi lên kế hoạch đo trên cấu hình hỗ trợ. Dữ liệu tổng hợp ở mục 12 chỉ luyện cách đọc quyết định, không lấp chỗ trống của capture thực tế.

## 6. Dựng graph không phụ thuộc texture ngoài

### 6.1. Quy ước tham số

Tạo `M_Card_Opaque`, đặt Material Domain = Surface, Blend Mode = Opaque, Shading Model = Unlit, Two Sided = false. Không nối World Position Offset; giữ hình học phẳng. Trong graph, tạo các parameter sau, tên phân biệt chính xác:

| Tên | Loại | Giá trị mặc định | Ý nghĩa |
| --- | --- | --- | --- |
| ColdTint | Vector Parameter | RGB tuyến tính (0.05, 0.25, 0.40), A = 1 | Màu nền lạnh |
| WarmTint | Vector Parameter | RGB tuyến tính (0.40, 0.16, 0.04), A = 1 | Màu nền ấm |
| StripeTint | Vector Parameter | RGB tuyến tính (0.65, 0.65, 0.65), A = 1 | Màu sọc |
| PatternWeight | Scalar Parameter | 0.50 | Cường độ phối sọc |
| StripeCount | Scalar Parameter | 8.0 | Số chu kỳ theo trục U |
| MaskThreshold | Scalar Parameter | 0.50 | Ngưỡng của mặt nạ sọc |
| Alpha | Scalar Parameter | 0.35 | Độ đục của parent trong suốt |
| S_Pattern | Static Switch Parameter | false | Có dùng nhánh phối sọc không |
| S_Warm | Static Switch Parameter | false | Chọn màu nền ấm hay lạnh |

Đối với Vector Parameter, lấy kênh RGB bằng ComponentMask RGB trước khi dùng như màu float3 nếu cần. Khi nhập màu, dùng trường số tuyến tính tương ứng trong Color Picker; đừng chỉ kéo bộ chọn tới một màu “gần giống”. Việc nhập nhầm sRGB và tuyến tính làm đối chiếu ảnh khó hiểu.

Hai tham số Alpha và MaskThreshold không có tác dụng như nhau ở mọi parent. Đây là lý do bảng inventory phải ghi thuộc tính cơ sở, không chỉ hai static switch. Một parameter tồn tại trong danh sách không chứng minh nó đang tác động tới output hoạt động.

### 6.2. Công thức mục tiêu

Các công thức sau mô tả artifact; chúng không phải mã HLSL cần dán vào Custom node:

```text
u = TextureCoordinate[0].r
f = frac(u * StripeCount)

stripe = 1 khi f >= MaskThreshold, nguoc lai 0
base = WarmTint.rgb neu S_Warm=true, nguoc lai ColdTint.rgb
weight = saturate(PatternWeight)
painted = lerp(base, StripeTint.rgb, stripe * weight)

color = painted neu S_Pattern=true, nguoc lai base
```

Ở các điểm U đúng ranh giới, quy ước so sánh chọn nhánh `>=`. Chỉ dùng điểm nằm xa ranh giới để kiểm tra bằng tay; ảnh có thể chịu ảnh hưởng lấy mẫu và khử răng cưa. Sọc của fixture là hình học màu trên UV, không phải chứng cứ về chi phí texture.

### 6.3. Bảng nối node đầy đủ

Tạo và chú thích node theo mã dưới đây. Một mã có thể được đặt trong Comment để người đọc nhận ra dây nối.

| Mã | Node và thiết lập | Kết nối |
| --- | --- | --- |
| N01 | TextureCoordinate, Coordinate Index = 0, U/V Tiling = 1 | Output tới N02 |
| N02 | ComponentMask, chỉ R | Input = N01 |
| N03 | ScalarParameter StripeCount | Output tới N04.B |
| N04 | Multiply | A = N02, B = N03 |
| N05 | Frac | Input = N04 |
| N06 | ScalarParameter MaskThreshold | Output tới N07.B |
| N07 | If | A = N05, B = N06; A > B = Constant 1; A == B = Constant 1; A < B = Constant 0 |
| N08 | VectorParameter ColdTint + lấy RGB | Tới N10.False |
| N09 | VectorParameter WarmTint + lấy RGB | Tới N10.True |
| N10 | StaticSwitchParameter S_Warm | True = N09, False = N08 |
| N11 | ScalarParameter PatternWeight | Tới N12 |
| N12 | Saturate | Input = N11 |
| N13 | Multiply | A = N07, B = N12 |
| N14 | VectorParameter StripeTint + lấy RGB | Tới N15.B |
| N15 | LinearInterpolate | A = N10, B = N14, Alpha = N13 |
| N16 | StaticSwitchParameter S_Pattern | True = N15, False = N10 |
| OUT | Main Material | Emissive Color = N16 |

Tên cổng của Static Switch thường là True và False; nếu UI hiển thị theo thứ tự khác, kiểm tra tooltip, không nối theo vị trí trên ảnh. Giá trị nhánh của If là scalar 0 hoặc 1, không dùng màu RGB trong phép so sánh.

Không nối Base Color để mong Unlit nhận màu như Default Lit. Artifact chủ động đưa kết quả tới Emissive Color; giới hạn màu đầu vào dưới 1 không tự vô hiệu hóa mọi xử lý hậu kỳ. Vì vậy vẫn phải cố định exposure, bloom và tone mapping trong một đợt so sánh.

Các node toán học được giải thích trong tài liệu Epic. Ở đây If thể hiện điều kiện mặt nạ, Frac tạo lặp UV và LinearInterpolate phối hai màu theo hệ số; cách lắp chúng thành thẻ trưng bày là thiết kế của bài. [Epic: Math Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6).

### 6.4. Tạo hai parent còn lại

Từ graph đã dựng, tạo hai bản riêng và đặt tên:

- `M_Card_Masked`: Surface, Unlit, Blend Mode = Masked, Two Sided = false. Giữ Emissive Color = N16; nối N07 tới Opacity Mask; đặt Opacity Mask Clip Value = 0.5.
- `M_Card_Translucent`: Surface, Unlit, Blend Mode = Translucent, Two Sided = false. Giữ Emissive Color = N16; đưa ScalarParameter Alpha qua Saturate rồi tới Opacity. Không nối N07 vào Opacity.
- Trong cả ba parent, không bật Disable Depth Test, không thêm refraction và không bật thuộc tính phụ để làm kết quả “ấn tượng hơn”.

Như vậy Masked dùng sọc để bỏ những vùng mặt phẳng, còn Translucent có độ đục đều trên toàn tấm. Chúng **không phải cùng một hình ảnh thay bằng ba công nghệ tương đương**. Đây là ba lựa chọn chức năng để học cách đặt điều kiện so sánh. Đừng dùng chúng làm cuộc đua trực tiếp rồi công bố một blend mode luôn thắng.

Opaque không nhìn xuyên; Masked quyết định hiện/không hiện theo mặt nạ; Translucent cho mức độ nhìn xuyên liên tục. Chọn mode theo yêu cầu nội dung trước, rồi đo phương án đáp ứng yêu cầu đó. [Epic: Material Blend Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-blend-modes-in-unreal-engine?application_version=5.6).

Tạo `M_Backdrop` riêng: Surface, Opaque, Unlit, Two Sided = false, Constant3Vector (0.02, 0.02, 0.02) tới Emissive Color. Không dùng ba parent thẻ để làm nền, vì việc thay thông số thử sẽ vô tình đổi cả nền.

### 6.5. Tạo sáu instance

Tạo bốn instance từ parent Opaque, bật override hai static switch và gán đúng bảng. Tạo một instance từ Masked và một từ Translucent. Lưu asset, đợi compile hoàn tất và kiểm tra parent thực tế trong từng instance.

| Instance | Parent | S_Pattern | S_Warm | Override khác cho lần đầu |
| --- | --- | --- | --- | --- |
| MI_O_00 | M_Card_Opaque | false | false | Không |
| MI_O_01 | M_Card_Opaque | false | true | Không |
| MI_O_10 | M_Card_Opaque | true | false | Không |
| MI_O_11 | M_Card_Opaque | true | true | Không |
| MI_M_00 | M_Card_Masked | false | false | Không |
| MI_T_00 | M_Card_Translucent | false | false | Alpha = 0.35 |

Instance M_00 vẫn có lỗ sọc dù S_Pattern=false, vì N07 nối thẳng tới Opacity Mask. S_Pattern chỉ điều khiển nhánh **phối màu**, không điều khiển mặt nạ hình dạng. Đây là kiểm tra dây nối quan trọng: một tên switch chung chung không tự bao trùm mọi đường sử dụng dữ liệu trong graph.

Nếu tên parameter không hiện trong một instance do nhánh bị loại hoặc UI đang lọc, mở parent và kiểm tra graph; đừng tự thêm một parameter trùng tên ở nơi khác. Đối với thông số tĩnh, phải đọc giá trị được giải quyết qua kế thừa, không chỉ checkbox override.

### 6.6. Kiểm tra số học cục bộ trước khi đặt vào level

Ở U = 0.10 và StripeCount = 8, ta có `frac(0.8) = 0.8`, nên stripe = 1. Với nền lạnh và PatternWeight = 0.5:

```text
painted = 0.5 * (0.05, 0.25, 0.40)
        + 0.5 * (0.65, 0.65, 0.65)
        = (0.35, 0.45, 0.525)
```

Ở U = 0.02, `frac(0.16) = 0.16`, stripe = 0 nên painted bằng nền. Đây là giá trị tuyến tính trước đường hiển thị, không phải RGB 8-bit bảo đảm đọc được từ screenshot. Với O_00 và O_01, nhánh Pattern bị tắt nên cả hai điểm phải có cùng màu nền tương ứng.

Nếu một bản Unlit hiện đen, kiểm tra Emissive, hướng mặt, asset được gán, compile và camera trước. Đừng tăng cường độ màu lên hàng trăm để che một dây nối sai.

## 7. Đếm biến thể: phân biệt tập có thể và tập đang dùng

### 7.1. Static switch không phải nút điều khiển runtime

Static parameter được quyết định khi biên dịch; nhánh không chọn có thể bị loại khỏi chương trình của cấu hình đó. Scalar hoặc vector parameter thông thường phục vụ thay giá trị, không thay cùng kiểu quyết định biên dịch. Điều này giúp chọn đúng loại tham số cho yêu cầu sản phẩm. [Epic: Material Parameter Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-parameter-expressions-in-unreal-engine?application_version=5.6).

Đừng chuyển mọi slider thành static switch để cố “tiết kiệm”. Màu ấm/lạnh trong fixture là một biến tĩnh có chủ đích để học kiểm kê; trong sản phẩm thật, nếu chỉ cần đổi màu liên tục, Vector Parameter thường là mô hình dữ liệu phù hợp hơn. Muốn thay màu lúc chạy thì không thiết kế nó như lựa chọn static chỉ vì bài thực hành có hai ô kiểm.

### 7.2. Phép đếm có điều kiện

Hai switch Boolean độc lập có tối đa bốn tổ hợp giá trị:

```text
Pattern Warm
false   false
false   true
true    false
true    true
```

Con số 4 là số tổ hợp logic tối đa của hai biến, không tự bằng số shader binary được compile hay giữ trong bản đóng gói. Số shader thực còn phụ thuộc platform, pass, usages, quality, feature level, loại vertex factory, cấu hình cook và các yếu tố khác. Không nhân bừa một dãy hệ số rồi báo đó là số chính xác của engine.

Trong artifact ban đầu:

- Parent Opaque có bốn tổ hợp được gán cho bốn MI.
- Parent Masked có một tổ hợp được gán.
- Parent Translucent có một tổ hợp được gán.
- Tổng kiểm kê là **sáu khóa cấu hình tác giả đang sử dụng** khi khóa có chứa parent và hai giá trị switch.
- Nếu tạo đủ bốn tổ hợp dưới cả ba parent thì có 12 khóa theo quy ước kiểm kê đó; không gọi chúng là “12 shader”.

Đừng gộp M_00 với T_00 chỉ vì hai bit giống nhau. Blend Mode khác làm ngữ cảnh vật liệu khác; một bản kê chỉ có hai bit sẽ đánh mất thông tin cần thiết.

### 7.3. Khóa kiểm kê tối thiểu

```text
AuthoringVariantKey =
    ParentAsset
  + BasePropertyOverridesResolved
  + StaticParametersResolved

RuntimeParameterValues = thong tin bo sung, khong phai bit static moi
TargetCompileContext = bang rieng, khong suy ra tu so MI
```

“Resolved” nghĩa là đã xét cả giá trị thừa hưởng. Với hierarchy nhiều tầng, checkbox không bật ở instance con chỉ nói rằng nó không override ở tầng đó; không có nghĩa giá trị cuối cùng bằng false.

Trong bảng kê, ghi rõ là khóa tác giả, không khẳng định đây là cách engine nội bộ tính hash. Bài không phân tích cache key của engine và không dùng bảng này thay báo cáo cook.

### 7.4. Thử nghiệm thêm màu mà không thêm tổ hợp tĩnh

Tạm đổi ColdTint của MI_O_00 sang RGB tuyến tính (0.12, 0.30, 0.15), chụp ảnh kiểm tra, rồi khôi phục. Chỉ thay giá trị vector không tạo một tổ hợp static mới theo khóa trên. Ghi rằng bạn **chưa kiểm chứng số shader binary** bằng việc nhìn ảnh hay nhìn một ô thống kê.

Nếu tạo 20 MI chỉ khác ColdTint nhưng cùng parent và static values, inventory có thể có 20 dòng asset và một nhóm khóa cấu hình tác giả. Không kết luận chúng có một draw call; vật liệu instance và cơ chế gom draw là hai vấn đề khác nhau.

Tương tự, PatternWeight = 0 có thể làm hình ảnh giống như tắt Pattern ở một cấu hình. Nó không phải bằng chứng nhánh Pattern đã biến mất khỏi shader. Muốn đánh giá nhánh bị loại, so các cấu hình static và thống kê cùng ngữ cảnh; muốn đánh giá tốc độ, đo GPU.

### 7.5. Audit bổ sung

Nếu phiên bản có Material Analyzer, có thể đối chiếu nhóm static/base overrides. Công cụ này là tùy chọn; bản kê sáu instance vẫn là artifact bắt buộc. Không tự reparent hoặc xóa override chỉ vì thumbnail giống nhau. [Epic: Material Analyzer, tài liệu hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-analyzer-tool).

## 8. Dựng level và khóa điều kiện quan sát

### 8.1. Bố trí hình học

Tạo level trống `L_MaterialEvidence`. Đặt một Camera Actor nhìn theo chiều +X, tại vị trí (-600, 0, 150), Rotation Pitch = 0, Yaw = 0, Roll = 0, FOV ngang mục tiêu 60 độ, aspect 16:9. Dùng Camera Actor thường, không cần Cine Camera với thiết lập ống kính phức tạp. Kiểm tra chế độ aspect thực tế của viewport; ghi mọi khác biệt trong manifest.

Đặt tám Static Mesh Actor dùng Plane đã xác minh bounds. Tâm tấm ở cao độ Z = 150. Thứ tự i từ 0 đến 7:

```text
Ten: Card_00 ... Card_07
Location(i): (5*i, 0, 150) cm
Rotation: Pitch = 90, Yaw = 0, Roll = 0
Scale: X = 2, Y = 3, Z = 1
Material slot 0: theo case matrix
Collision: NoCollision
Cast Shadow: false
Mobility: Static
```

Với Plane 100 × 100 cm trong local XY, phép quay này đặt mặt phẳng đứng trước camera; chiều dài mục tiêu là 200 cm theo Z và 300 cm theo Y. **Xác minh mặt trước thực tế nhìn về phía camera (-X)** bằng một tấm Opaque, Two Sided=false. Nếu dùng asset Plane khác hướng hoặc khác kích thước, sửa transform cho đạt cùng hình học, ghi transform cuối; không bật Two Sided để giấu sai hướng.

Khoảng cách 5 cm giữa các tấm tránh đồng phẳng. Nó cũng làm tấm sau nhỏ hơn một chút trong phối cảnh; vì vậy vùng giao không phải tám hình chữ nhật có biên khít tuyệt đối. Ảnh chụp phải thể hiện chính hình học này, không tuyên bố phép thử giữ mọi pixel phủ giống hệt nhau.

Đặt `Backdrop` tại (100, 0, 150), cùng hướng mặt trước, scale (6, 10, 1), dùng M_Backdrop. Tắt collision và Cast Shadow. Nền nằm sau mọi card; không đặt một tấm Opaque khác vô tình che dãy trong suốt.

Sắp các card trong Outliner theo tên, không thay khoảng cách giữa case. Đừng dùng scale = 0 để tắt tấm; điều đó để lại một actor với trạng thái khó đọc và có thể gây nhầm khi khôi phục.

### 8.2. Cách bật/tắt case

Bài thử sơ bộ chạy trong **Level Viewport của Editor**, không tự nhận là dữ liệu bản đóng gói. Pilot Camera Actor hoặc khóa viewport theo camera, bật realtime, bỏ chọn actor để không có viền selection. Chỉ để một viewport realtime dùng cho đợt chụp; tắt các cửa sổ preview vật liệu đang tự cập nhật nếu chúng làm nhiễu công việc GPU.

Dùng biểu tượng hiển thị trong Outliner để chỉ hiện các card của case đang xét trong Editor. Kiểm tra ảnh Lit sau mỗi lần đổi. Editor visibility không phải cơ chế xác định visibility trong game; nếu sau này chuyển sang Standalone hoặc packaged build, phải triển khai trạng thái case tương ứng và kiểm chứng lại. Không dùng kết quả hai chế độ lẫn nhau trong một cặp A/B.

Một thủ tục thủ công tránh lỗi:

1. Ẩn cả Card_00 đến Card_07 bằng điều khiển visibility của Editor.
2. Gán cùng một instance được chỉ định cho đủ tám card.
3. Hiện đúng tập Card_00 đến Card_(N-1), hoặc không hiện card nào ở case nền.
4. Giữ Backdrop hiện và camera không đổi.
5. Xác minh số actor đang hiện bằng danh sách tên; chụp Lit và ghi case ID.
6. Chỉ sau kiểm tra hình ảnh mới chuyển sang phần chẩn đoán hoặc đo.

Các actor bị ẩn vẫn tồn tại trong level. Đây là fixture so sánh điều kiện nhìn thấy, không phải benchmark khởi tạo/xóa actor hay benchmark bộ nhớ.

### 8.3. Cấu hình hậu kỳ và camera

Dùng một Post Process Volume bao phủ toàn cảnh nếu cần khóa exposure của dự án thử. Thiết lập exposure cố định theo phiên bản bạn dùng, không có adaptation làm hình sáng dần sau khi chuyển case. Tắt bloom trong fixture nếu không cần nó; lưu các giá trị cuối thay vì chỉ viết “mặc định”.

Giữ nguyên AA, upscaler, screen percentage, độ phân giải, chất lượng và mọi show flag liên quan. Không đổi shadow quality giữa hai case, kể cả khi fixture đã tắt bóng trên card. Nếu đang dùng một map khác có ánh sáng hoặc sương, trở về level trống thay vì cố liệt kê một tập ảnh hưởng không kiểm soát được.

Để kiểm tra vùng màu, định nghĩa ROI là hình chữ nhật trung tâm chiếm 50% chiều rộng và 50% chiều cao của tấm trước trong ảnh. Đây là vùng đánh dấu bằng tay trên screenshot, không phải một bộ đếm GPU tự động. Với T_00 không có họa tiết, ROI tránh mép các tấm và thuận tiện để quan sát tích lũy opacity.

Không lấy trung bình màu ROI làm phép đo GPU; đó chỉ là kiểm tra nội dung. Không dùng screenshot đã nén hoặc thay exposure để kiểm định màu tuyến tính tuyệt đối.

### 8.4. Ma trận case bắt buộc

| Case | Instance trên các card hiện | Số card | Tập hiện | Câu hỏi |
| --- | --- | --- | --- | --- |
| C0 | Không áp dụng | 0 | Không | Nền và pipeline có ổn định không? |
| C1 | MI_O_00 | 1 | 00 | Đối chứng Opaque không sọc |
| C2 | MI_O_10 | 1 | 00 | Bật riêng nhánh Pattern thay đổi gì? |
| C3 | MI_T_00 | 1 | 00 | Lớp trong suốt đơn |
| C4 | MI_T_00 | 4 | 00–03 | Giữ shader, tăng chồng lớp |
| C5 | MI_T_00 | 8 | 00–07 | Tình huống lớp phủ dày nhất của fixture |
| C6 | MI_M_00 | 1 | 00 | Mặt nạ nhị phân đơn |
| C7 | MI_M_00 | 8 | 00–07 | Các mặt nạ thẳng hàng ở cùng camera |

C1/C2 chỉ đổi S_Pattern, cùng Warm=false và cùng geometry. C3/C4/C5 giữ thông số shader nhưng đổi số bề mặt tham gia, vì vậy delta của chúng là tác động **cấp cảnh** gồm cả các công việc phát sinh, không chỉ chi phí instruction của một lần chạy.

C6/C7 dùng mặt nạ giống nhau. Những phần đặc phía trước có thể che phần phía sau; không kỳ vọng chúng tạo đúng cùng mẫu tăng tải như Translucent. Mức lợi ích hoặc chi phí ròng phải đo trên cấu hình thực tế. Không viết “Masked không có overdraw” từ một ảnh dễ nhìn.

### 8.5. Kiểm tra hình ảnh trước đo

| Kiểm tra | Kỳ vọng do thiết kế | Nếu không đúng |
| --- | --- | --- |
| C0 | Chỉ thấy nền tối | Tìm card/đối tượng còn hiện |
| C1 | Tấm nền lạnh, không sọc | Kiểm tra S_Pattern, instance và slot |
| C2 | Nền lạnh có 8 chu kỳ sọc theo U | Kiểm tra UV, StripeCount và nhánh True |
| C3 | Nhìn thấy nền qua tấm màu đều | Kiểm tra parent, Alpha và Opacity |
| C4/C5 | Độ che nền tăng so với một tấm ở ROI | Kiểm tra số lớp, hướng và visibility |
| C6 | Có vùng lỗ sọc, không có mức bán trong suốt chủ ý | Kiểm tra N07 và Opacity Mask |
| O_01/O_11 khi xem riêng | Chỉ đổi sang nền ấm theo bit Warm | Kiểm tra thứ tự hai bit |

Tất cả là kỳ vọng cần người học kiểm tra, không phải kết quả đã được xác nhận trong engine. Nếu tiêu chí hình ảnh sai, dừng phần nghiệm thu hiệu năng; tối ưu một artifact dựng sai không trả lời câu hỏi ban đầu.

### 8.6. Mô hình opacity để giải thích, không để benchmark

Với alpha a = 0.35, cùng màu C, nền B và phép trộn alpha thông thường, mô hình lý tưởng cho n lớp là:

```text
Color(n) = [1 - (1-a)^n] * C + (1-a)^n * B
EffectiveOpacity(n) = 1 - (1-a)^n

n=1: 0.35
n=4: 0.82149375
n=8: xap xi 0.96813552
```

Phép tính này giải thích vì sao nhiều tấm cùng màu nhìn gần đặc hơn. Nó không bao gồm toàn bộ quá trình hiển thị và không dự đoán thời gian GPU. Nó cũng cho thấy loại sáu tấm rồi giữ nguyên alpha sẽ làm khác yêu cầu thị giác. Nếu cần giữ độ che phủ cuối, phải nêu phương án hình ảnh mới và qua cổng thị giác lại, không lén đổi đề để báo “nhanh hơn”.

## 9. Sổ Stats và inventory có thể bàn giao

### 9.1. Stats ledger

Với sáu instance, mở lần lượt và ghi bảng. Nếu UI chỉ cho xem thống kê qua parent/công cụ tương ứng, ghi cách lấy và xác minh cấu hình static mà thống kê đại diện. Không chụp parent mặc định rồi gán con số đó cho mọi MI.

```text
Asset,Parent,Pattern,Warm,Platform,FeatureLevel,Quality,
MetricLabel,MetricValue,CompileState,EvidenceId
MI_O_00,M_Card_Opaque,false,false,UNRECORDED,UNRECORDED,UNRECORDED,
UNRECORDED,UNRECORDED,NOT_RUN,none
```

Một asset có thể cần nhiều dòng nếu bảng hiển thị nhiều metric. Chẳng hạn instruction count, sampler và thông tin tài nguyên là các loại chỉ số khác nhau; không cộng chúng thành một tổng “điểm shader”.

Ghi `N/A` khi metric không áp dụng theo công cụ; ghi `UNAVAILABLE` nếu công cụ hoặc platform không có; ghi lỗi compile nguyên văn nếu xảy ra. Việc không thấy một hàng trên UI không chứng minh hàng đó bằng 0.

### 9.2. Inventory ledger

Tạo đúng sáu dòng ban đầu. Mẫu một dòng:

```text
Asset: MI_O_10
Parent: M_Card_Opaque
ResolvedBaseProperties: Surface / Opaque / Unlit / TwoSided=false
ResolvedStatic: S_Pattern=true; S_Warm=false
ExplicitOverrides: ca hai switch duoc bat override trong fixture
RuntimeValuesChangedFromParent: none
AuthoringVariantGroup: Opaque_P1_W0
UsedByCase: C2
ActualCompiledShaderCount: NOT_MEASURED
Evidence: pending
```

Trong dự án lớn, chỉ kiểm kê instance có sử dụng theo phạm vi đã chọn, hoặc phân tách nhóm “có dùng trong nội dung” với “tồn tại nhưng chưa có tham chiếu”. Không xóa dữ liệu chưa dùng khi bài chỉ yêu cầu kiểm kê. Muốn kiểm tra số shader nấu cho bản đích cần một quy trình cook/audit riêng, không tự gán kết luận đó cho inventory này.

### 9.3. Kiểm tra tính nhất quán

Ảnh Stats phải khớp asset, static values và compile context; tên hai bit phải khớp ô kiểm, ảnh Lit và ledger. Nếu đổi graph, tăng revision và không dùng ảnh cũ làm kết quả mới. Một trường chưa có dữ liệu không được thay bằng số mẫu.

## 10. Giao thức lấy bằng chứng GPU

### 10.1. Đặt giả thuyết trước capture

Chọn một câu có thể kiểm tra, ví dụ:

- H1: trong cấu hình thử, C2 có thống kê shader khác C1 khi bật riêng Pattern.
- H2: C5 làm tăng công việc GPU liên quan lớp phủ so với C3 tại camera cố định.
- H3: số khóa tĩnh tác giả vẫn là sáu dù đổi ColdTint của một MI rồi khôi phục.

H1 là câu về compile context, H2 là câu về cảnh đang chạy, H3 là câu về dữ liệu. Không dùng cùng một ảnh làm bằng chứng duy nhất cho cả ba. Đặc biệt, H2 chưa khẳng định mức tăng bao nhiêu hoặc pass tên gì.

### 10.2. Tách buổi chụp hình chẩn đoán và buổi đo

**Buổi chẩn đoán:** mỗi case có một ảnh Lit, một ảnh Shader Complexity nếu hỗ trợ, và ảnh Quad Overdraw nếu có. Chú thích camera, case, mode, resolution và revision. Không ghi GPU ms của view chẩn đoán vào bảng hiệu năng game.

**Buổi đo:** chuyển lại Lit, khôi phục show flags, đóng preview không cần thiết và đợi trạng thái ổn định. Đảm bảo không còn shader đang compile, tác vụ import/cook hoặc tải asset chủ động. Ghi thời gian làm nóng bạn thực sự dùng; mốc 30 giây có thể dùng làm quy ước lớp học, không bảo đảm mọi máy đã ổn định sau đúng 30 giây.

Nếu đổi case gây hitch khi compile hoặc tải lần đầu, ghi sự kiện riêng. Đừng vừa loại nó khỏi phép đo trạng thái ổn định vừa tuyên bố bài đã chứng minh “không có hitch lúc lần đầu sử dụng”.

### 10.3. Chuỗi đo hữu hạn cho fixture

Để buổi học có điểm kết thúc, dùng tám case và ba vòng:

```text
Vong 1: C0 C1 C2 C3 C4 C5 C6 C7
Vong 2: C7 C6 C5 C4 C3 C2 C1 C0
Vong 3: C0 C3 C5 C4 C1 C2 C6 C7
```

Mỗi lần đến một case:

1. Áp trạng thái theo bảng, kiểm tra Lit và camera.
2. Chờ điều kiện làm nóng đã chọn; ghi nếu có tác vụ nền bất thường.
3. Quan sát stat unit để có bối cảnh CPU/GPU, không chỉ FPS.
4. Chụp một ProfileGPU khi view đã ổn định; ghi tổng GPU và các event/pass liên quan mà công cụ thực sự hiển thị.
5. Lưu capture hoặc screenshot có nhãn, ghi nguyên văn tên pass và đơn vị.
6. Không lấy frame chuyển case, mở menu hoặc chuyển focus cửa sổ làm mẫu hợp lệ.

Như vậy có 24 capture dự kiến cho bước khám phá, không phải bảo đảm độ tin cậy thống kê cao. Nếu phân bố dao động lớn hoặc kết quả gần ngưỡng chấp nhận, cần đợt đo lặp độc lập trước khi phê duyệt. Đừng lấy một mẫu đẹp nhất trong 24 mẫu làm kết luận.

Số lần, thứ tự và quy tắc loại mẫu phải ghi trước. Nếu phải thay đổi giữa buổi, giữ cả log cũ và lý do. Không lặng lẽ bỏ mẫu xấu vì nó làm đồ thị kém đẹp.

### 10.4. Capture ledger

```text
RunId,Revision,Round,Case,Mode,VisibleCards,Instance,
GPU_ms,Frame_ms,Game_ms,Draw_ms,
RelatedPassLabel,RelatedPass_ms,
CaptureEvidence,Validity,InvalidReason
MuseumCards_example,r1,1,C5,Editor_Lit,8,MI_T_00,
NOT_RUN,NOT_RUN,NOT_RUN,NOT_RUN,
NOT_RECORDED,NOT_RUN,
none,NOT_RUN,none
```

Nếu đọc nhiều pass, tạo bảng con gắn cùng CaptureId thay vì nhét các pass vào một ô không rõ tổng. Với event dạng cây, xác định hàng cha/con trước; không cộng cả thời gian cha và tất cả con rồi gọi là tổng.

Chỉ ghi thời gian số khi có bằng chứng thực. Nếu công cụ không báo một pass mong đợi, ghi không tìm thấy trong capture và giữ ảnh cây event. Không tự thay nó bằng pass có tên gần giống.

### 10.5. Đọc delta một cách khiêm tốn

Với ba mẫu hợp lệ cho mỗi case, có thể báo median và min–max như mô tả sơ bộ. Ghi số mẫu n = 3; không gọi đây là khoảng tin cậy. Nếu một case có mẫu bị loại, lấy lại theo cùng quy tắc hoặc báo thiếu mẫu.

```text
Delta_GPU = median(GPU_case_B) - median(GPU_case_A)
Delta_Pass = median(Pass_case_B) - median(Pass_case_A)
```

Hai delta giúp mô tả thay đổi quan sát, không tự chứng minh quan hệ nhân quả. Nếu tổng GPU giảm nhưng pass dự kiến không đổi, kiểm tra pass khác và biến môi trường. Nếu pass giảm nhưng tổng không đổi, giới hạn có thể nằm nơi khác hoặc mức thay đổi quá nhỏ so với nhiễu.

Không trừ C0 khỏi C5 rồi gọi phần còn lại là “chi phí shader thuần của tám tấm”. Các công việc và lịch thực thi không phải lúc nào cũng cộng tuyến tính; phép trừ nền chỉ là đối chiếu mức hệ thống của fixture.

### 10.6. Khi phải trả “inconclusive”

Dừng kết luận định lượng khi một trong các điều kiện sau xảy ra:

- Độ phân giải nội bộ, camera, mode hoặc trạng thái case không khớp.
- Mẫu còn compile, có tác vụ nền hoặc throttling không kiểm soát.
- Capture không có GPU timing đáng tin trên nền tảng đang dùng.
- Dao động cùng cỡ hoặc lớn hơn delta định quảng bá.
- Không nối được một hàng số với bằng chứng gốc.
- Chỉ có số FPS bị khóa bởi cap/VSync và không có bối cảnh thời gian.
- Chỉ có dữ liệu Editor nhưng câu hỏi là ngân sách bản đóng gói trên thiết bị đích.

“Chưa đủ dữ liệu để khẳng định nhanh hơn” là kết luận có giá trị. Nó ngăn một con số ngẫu nhiên biến thành quy tắc thiết kế dài hạn.

## 11. Ba cổng nghiệm thu và hồ sơ quyết định

### 11.1. Cổng V: đúng yêu cầu thị giác

Cổng này đạt khi kiểm tra bằng tay xác nhận tất cả điều kiện:

- Đúng kích thước, hướng mặt, camera và danh sách card hiện của từng case.
- O_00/O_01 không sọc; O_10/O_11 có đúng thiết kế sọc và màu nền tương ứng.
- M_00 có phần bị bỏ theo mặt nạ; T_00 có opacity liên tục như thiết kế.
- Hình ảnh C3/C4/C5 không có tấm mất do quay lưng hoặc bị ẩn nhầm.
- Không có lỗi compile, vật liệu mặc định thay thế, nhấp nháy do đồng phẳng hoặc asset chưa lưu.
- Ảnh trước và sau của một ứng viên đáp ứng cùng yêu cầu sản phẩm đã chốt.

Nếu một tối ưu làm mất sọc vốn là nhận diện bắt buộc, không được cho V đạt chỉ vì màu tổng thể vẫn “khá giống”. Nếu chủ sản phẩm chấp nhận bỏ sọc, đó là thay đổi yêu cầu phải ghi thành revision khác.

### 11.2. Cổng P: bằng chứng chạy hợp lệ

Có hai mức không được nhầm:

**P-lab:** hồ sơ fixture đủ để giải thích phép thử. Có manifest đầy đủ, ba mẫu hợp lệ mỗi case, ảnh chẩn đoán tách khỏi capture Lit, Stats cùng compile context và kết luận giới hạn ở Editor/máy đã đo.

**P-product:** dữ liệu đáp ứng ngân sách của sản phẩm trên cấu hình chạy đích. Cần ghi riêng budget, build, máy, độ phân giải và điều kiện chạy. Không đạt mức này chỉ nhờ hoàn thành P-lab.

Bài không tự đặt ngưỡng instruction chung. Nếu dự án nhắm 60 FPS, `1000/60 ≈ 16.67 ms` là thời gian khung hình danh nghĩa, không phải ngân sách tự động cấp hết cho vật liệu hoặc một pass. Người phụ trách phải phân bổ và ghi ngân sách trước khi xét đạt.

Một hồ sơ thực hành có thể hoàn tất với P-lab = có dữ liệu nhưng P-product = chưa đánh giá. Với bài viết chưa thực thi này, cả hai vẫn là `NOT_RUN`; không có ngưỡng nào đã được đáp ứng.

### 11.3. Cổng D: dữ liệu biến thể có chủ đích

Cổng D đạt cho artifact ban đầu khi:

1. Có đủ sáu instance và parent đúng.
2. Mọi static value đã được giải quyết kế thừa, không suy từ tên.
3. Bảng phân biệt sáu khóa cấu hình tác giả với số shader nhị phân chưa đo.
4. Mọi thay đổi scalar/vector được ghi nhưng không bịa thêm một bit static.
5. Nếu thêm switch hoặc parent, bảng thay đổi được cập nhật cùng lý do.
6. Không có xóa/reparent dữ liệu ngoài phạm vi bài để làm số lượng nhỏ đi.

D không yêu cầu “càng ít MI càng tốt”. Nhiều MI có thể giúp tác giả quản lý các màu hợp lệ. Đích là tránh tổ hợp vô ý và chi phí duy trì không được hiểu, không phải ép mọi thứ vào một asset khổng lồ.

### 11.4. Decision record có thể sao chép

```text
DecisionId: MuseumCards_decision_01
Status: NOT_RUN
BaselineRevision: pending
CandidateRevision: pending
Question: pending
SingleChangedFactor: pending

VisualGate: NOT_RUN
VisualEvidence: none
StatsContextAndDifference: NOT_RUN
DiagnosticRegion: NOT_RUN
GPUCaseComparison: NOT_RUN
RawCaptureIds: none
AuthoringVariantKeysBeforeAfter: NOT_RUN

P_lab: NOT_RUN
ProductBudgetAndTarget: UNRECORDED
P_product: NOT_EVALUATED
Decision: CHUA CO KET LUAN HIEU NANG
Scope: fixture bao tang, khong suy rong sang moi vat lieu
NextEvidenceNeeded: manifest va capture thuc te
```

Đây là **kết quả hợp lệ của tài liệu chưa chạy**, không phải chỗ để dán một tuyên bố “PASS” nhằm hoàn tất biểu mẫu. Khi người học thực hiện, thay từng trường bằng bằng chứng và giữ lại lịch sử revision.

## 12. Ví dụ đọc báo cáo giả lập

**Toàn bộ số trong phần này là dữ liệu tổng hợp để học cách đọc, không phải benchmark Unreal Engine, không đại diện GPU hay máy cụ thể.**

Giả sử một ứng viên B đổi nhánh phối sọc của một case, giữ các điều kiện đo được khai báo như A. Người ghi cung cấp ba mẫu:

| Mẫu giả lập | Tổng GPU A (ms) | Tổng GPU B (ms) | Pass liên quan A (ms) | Pass liên quan B (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 9.4 | 9.3 | 1.1 | 0.9 |
| 2 | 9.5 | 9.5 | 1.2 | 1.0 |
| 3 | 9.6 | 9.7 | 1.3 | 1.1 |

Median tổng GPU của cả hai là 9.5 ms; delta tổng bằng 0.0 ms. Median pass liên quan từ 1.2 xuống 1.0 ms, delta = -0.2 ms. Không được viết “khung hình nhanh hơn 0.2 ms”, bởi đó là delta của một pass, không phải tổng.

Min–max tổng của A là 9.4–9.6, của B là 9.3–9.7. Với chỉ ba mẫu và độ dao động này, bằng chứng không đủ cho một tuyên bố cải thiện tổng GPU. Nếu ảnh B lại mất họa tiết bắt buộc, V còn thất bại dù pass có giảm.

Báo cáo đúng có thể là:

> Trong bộ số giả lập, pass được theo dõi có median thấp hơn 0.2 ms nhưng tổng GPU không thay đổi theo median. Ứng viên chưa đạt yêu cầu hình ảnh; không chấp nhận nó làm thay thế baseline. Cần sửa phương án và đo lại với cùng điều kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ít node chắc nhanh | Đếm graph của tác giả thay chương trình sau compile; có thể chọn shader ít node nhưng đắt hơn ở ngữ cảnh đích | Đọc Stats rồi đo cảnh thực; ghi cùng platform, quality và nhãn metric cho hai cấu hình trước khi so |
| Màu đỏ là một số ms | Nhầm thang instruction của view chẩn đoán với bộ đo thời gian; tạo ngân sách không có căn cứ | Dùng màu định vị, capture để đo; trở lại Lit, giữ camera và nối số GPU với capture có tên |
| Tám lớp chắc đắt đúng tám lần | Bỏ qua depth, vùng giao và công việc cố định; dự toán sai chi phí tăng lớp | So mẫu có kiểm soát, không áp tỷ lệ máy móc; dùng C3/C4/C5 cùng MI và điều kiện, báo delta cấp cảnh |
| Masked luôn miễn phí ở phần lỗ | Suy toàn bộ chi phí bằng phần không hiện mà bỏ qua việc đánh giá mặt nạ và pipeline; có thể phê duyệt phương án chưa đo | Xét công việc mặt nạ và pipeline bằng đo; dùng C6/C7, kiểm tra Lit và pass thực có thay vì gán chi phí 0 |
| Alpha = 0 nghĩa là không có chi phí | Đồng nhất không nhìn thấy với không gửi/xử lý bề mặt; bỏ sót công việc còn lại | So riêng với ẩn đối tượng; không suy từ ảnh. Giữ geometry, mode và camera như nhau, ghi alpha-zero là case riêng ngoài ma trận gốc |
| PatternWeight = 0 là static false | Giá trị phối màu bị nhầm với quyết định biên dịch; báo nhánh đã bị loại dù chưa chứng minh | Phân biệt giá trị runtime và quyết định compile; đối chiếu S_Pattern=false với cấu hình true trong Stats cùng context, rồi đo nếu hỏi tốc độ |
| Bốn MI bằng bốn shader hoặc draw call | Nhầm asset, cấu hình tác giả và công việc dựng hình; inventory mất ý nghĩa và báo cáo cook sai | Kiểm kê khóa tác giả; đo đại lượng khác riêng. Ghi bốn dòng MI, nhóm theo resolved key và để shader/draw count là chưa đo nếu thiếu công cụ |
| Cùng hai bit thì gộp mọi parent | Bỏ parent/base properties khỏi khóa; gộp nhầm Opaque và Translucent nên che mất khác biệt chức năng | Thêm parent/base overrides vào khóa; xác minh giá trị thừa hưởng trước khi nhóm, không tự reparent hay xóa asset |
| FPS không đổi nghĩa là GPU không đổi | Cap, VSync hoặc giới hạn CPU có thể che thay đổi GPU; loại nhầm ứng viên hoặc kết luận sai | Kiểm tra cap, VSync, CPU và thời gian; dùng stat unit cùng GPU capture, không chỉ ảnh FPS |
| Đổi resolution rồi so nhanh hơn | Đồng thời thay số pixel dựng và ứng viên vật liệu; không còn biết nguyên nhân delta | Đặt thành thí nghiệm riêng; lấy lại cặp cùng kích thước nội bộ, screen percentage và upscaler trước khi đánh giá vật liệu |
| Compile xong mới tính mọi hitch biến mất | Chỉ đo trạng thái đã làm nóng rồi suy sang lần dùng đầu; bỏ sót compile/tải ban đầu | Tách steady state và lần đầu sử dụng; ghi log hitch riêng và nêu rõ chuỗi capture hiện tại không chứng minh hết hitch |
| Bật Two Sided để giấu sai hướng plane | Thuộc tính vật liệu bị đổi để che lỗi transform; fixture khác đặc tả và có thể đổi công việc dựng hình | Sửa transform, giữ thuộc tính cố định; xác minh mặt trước bằng một tấm Opaque, Two Sided=false rồi mới khôi phục cả dãy |
| Dùng Editor eye để kết luận packaged | Visibility Editor không bảo đảm trạng thái trong game; capture build đích có thể hiện sai tập card | Dựng lại trạng thái trong mode đích; kiểm tra danh sách card/ảnh Lit và thu chuỗi bằng chứng mới, không trộn với Editor |
| Đổi graph nhưng giữ ảnh Stats cũ | Bằng chứng khác revision vẫn mang tên “after”; không truy được số liệu đại diện chương trình nào | Tăng revision và chụp lại; cập nhật graph, Stats, ảnh và ledger cùng revision trước khi cho dòng báo cáo hợp lệ |

Đặt tên bằng chứng có RunId, revision, case và mode; một ảnh tên “after.png” không đủ để truy nguyên.

## Bài thực hành

Làm bài trước khi mở phần đáp án. Các câu không yêu cầu dùng số liệu từ một máy chưa được cung cấp; nếu cần số đo, chỉ rõ bằng chứng phải thu thập.

### Bài 1. Hai loại slider

Một người muốn làm bảng trưng bày đổi màu mượt khi khách chọn chủ đề. Họ đề nghị thêm ba static switch cho ba màu và tạo đủ tổ hợp. Hãy:

1. Chọn loại parameter phù hợp hơn cho yêu cầu đổi màu liên tục.
2. Tính số tổ hợp Boolean tối đa của ba switch nếu độc lập.
3. Giải thích vì sao số đó không phải số shader binary được bảo đảm.
4. Nêu dữ liệu cần thêm nếu muốn kết luận về compile/cook.

<details>
<summary>Tự đối chiếu Bài 1</summary>

Vector Parameter hoặc một phép phối màu điều khiển bằng scalar/vector phù hợp hơn cho đổi màu liên tục; nếu thay lúc chạy, dùng cơ chế instance/runtime hợp lệ của dự án. Ba biến Boolean độc lập có tối đa 2³ = 8 tổ hợp logic. Tám không bằng số shader thực vì chưa biết tổ hợp nào được dùng, parent/base properties và các compile context. Muốn kết luận compile/cook cần phạm vi build đích, cấu hình platform/quality/usages và báo cáo từ công cụ tương ứng. Không suy ra tốc độ runtime chỉ từ số tổ hợp.

</details>

### Bài 2. So sánh nào có thể dùng?

Nhóm A chụp C3 ở 1280 × 720, Editor Lit, camera cố định. Nhóm B chụp C5 ở Shader Complexity, viewport được thu nhỏ và dùng screen percentage khác. B thấy “GPU thấp hơn” và kết luận tám lớp rẻ hơn một lớp.

Liệt kê ít nhất bốn vấn đề. Đề xuất phép đo lại tối thiểu có thể trả lời câu hỏi về chồng lớp trong fixture.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Các vấn đề gồm khác view mode, kích thước view, độ phân giải nội bộ và chưa xác nhận trạng thái/camera/capture cùng điều kiện. Chế độ chẩn đoán không đại diện phép dựng Lit thông thường. Đo lại C3/C5 ở cùng Lit, cùng resolution nội bộ, camera, RHI, quality và graph; xác minh chỉ khác tập card hiện, làm nóng như nhau và lấy các mẫu theo giao thức đã ghi. Đọc tổng GPU cùng các pass thực có, giữ ảnh chẩn đoán riêng. Chưa có dữ liệu hợp lệ thì kết luận cũ bị rút lại, không đảo sang khẳng định tám lớp chắc đắt hơn bao nhiêu.

</details>

### Bài 3. Inventory và kế thừa

Có hai parent P_Opaque và P_Translucent. P_Opaque có ba MI: A với (Pattern=false, Warm=false), B cùng hai giá trị nhưng đổi ColdTint, C với (true, false). P_Translucent có D với (false, false). Không có base override khác.

Hỏi: bao nhiêu asset MI, bao nhiêu nhóm khóa cấu hình tác giả theo quy ước bài? Có thể kết luận số draw call hoặc shader binary không?

<details>
<summary>Tự đối chiếu Bài 3</summary>

Có bốn asset MI. A và B chung một khóa; C là khóa thứ hai dưới P_Opaque; D là khóa thứ ba vì parent khác. Do đó có ba nhóm khóa tác giả. Không đủ dữ liệu cho draw call hoặc shader binary; còn thiếu cảnh, đường dựng hình, phạm vi compiler/cook và nhiều yếu tố khác. ColdTint khác làm khác dữ liệu tham số, không tự thêm một tổ hợp static theo khóa đã định nghĩa.

</details>

### Bài 4. Cổng thị giác và mô hình alpha

Một người bỏ bớt từ tám tấm T_00 xuống một tấm, giữ Alpha = 0.35, rồi nói đã giữ nguyên độ che nền. Dùng mô hình trong bài để kiểm tra phát biểu. Có thể dùng mô hình đó dự báo GPU ms tiết kiệm không? Nếu cho phép thay thiết kế thành một tấm, cần qua lại những bước nào?

<details>
<summary>Tự đối chiếu Bài 4</summary>

Theo mô hình, tám lớp có effective opacity khoảng 0.9681, một lớp là 0.35 nên không giữ nguyên độ che nền. Mô hình màu không dự báo mili giây. Nếu sản phẩm cho phép một tấm thay thế, phải ghi đây là phương án khác, xác định màu/độ đục và hành vi thị giác mong muốn, kiểm tra hình ảnh dưới các góc cần thiết rồi đo lại với baseline. Có thể tạo hình gần giống ở một view nhưng không tương đương mọi góc và mọi nội dung phía sau.

</details>



## Câu hỏi tự kiểm tra

1. Một ảnh Shader Complexity xanh hơn có đủ chứng minh tổng GPU giảm không?
2. Hai MI cùng static values nhưng khác màu có nhất thiết tăng số tổ hợp static?
3. Vì sao C1/C2 dùng Warm=false ở cả hai?
4. Tại sao M_00 vẫn có lỗ khi Pattern=false?
5. Cần làm gì nếu Platform Stats không có compiler cho target?
6. Kết quả Editor có tự đạt ngân sách bản đóng gói không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không; màu dựa vào mô hình instruction của view chẩn đoán, không phải tổng thời gian GPU. Cần phép đo GPU hợp lệ, cùng điều kiện, và kiểm tra chất lượng nên ảnh xanh hơn chỉ là đầu mối.
2. Không theo khóa tác giả của bài, vì đổi màu vector không thêm quyết định static khi parent/base properties giữ nguyên. Vẫn phải quản lý dữ liệu tham số và tài nguyên thực; điều đó không chứng minh shader binary hay draw call giữ nguyên.
3. Để chỉ đổi riêng yếu tố Pattern trong cặp so sánh; nếu Warm cũng đổi thì khác biệt có hai yếu tố và không còn quy được cho Pattern.
4. Vì mặt nạ N07 nối độc lập tới Opacity Mask; switch chỉ chọn phối màu. Tắt Pattern không cắt đường mặt nạ nên M_00 vẫn có lỗ theo đặc tả.
5. Ghi UNAVAILABLE cùng lý do, không thay bằng số desktop hoặc 0; mỗi target có compile context riêng nên dữ liệu thay thế không trả lời cùng câu hỏi. Chuẩn bị công cụ target trong quy trình riêng khi cần.
6. Không; Editor có môi trường và overhead khác build đích, còn P-lab chỉ xác nhận phạm vi thử. Phải đánh giá build, mode và thiết bị đích theo budget được giao để xét P-product.

</details>

## Checklist nghiệm thu

- [ ] Manifest nêu rõ phiên bản, máy, RHI, quality, mode và độ phân giải nội bộ.
- [ ] Asset, graph, hai bit và sáu instance khớp bảng.
- [ ] Plane đúng mặt trước; không bật Two Sided để sửa lỗi hướng.
- [ ] Các case có danh sách card hiện và ảnh Lit đúng trạng thái.
- [ ] Có Stats theo đúng context, hoặc nhãn không hỗ trợ có giải thích.
- [ ] Ảnh chẩn đoán có chú giải, không bị đổi thang giữa cặp so sánh.
- [ ] Capture GPU được lấy lại ở Lit, không còn compile và có nhãn nguồn.
- [ ] Không cộng đôi event cha/con; không gọi delta nền là shader thuần.
- [ ] Inventory phân biệt MI, khóa tác giả và shader count chưa đo.
- [ ] Các cổng V, P-lab, P-product, D có trạng thái trung thực.
- [ ] Mọi số tổng hợp trong phần giải bài vẫn mang nhãn giả lập.
- [ ] Quyết định nêu phạm vi, hạn chế và bước bằng chứng còn thiếu.

## Tổng kết

**Điểm cần giữ lại:** không tối ưu để làm một ảnh chẩn đoán đẹp hơn. Hãy giữ yêu cầu hình ảnh, thay một yếu tố có lý do, nối mọi con số với đúng bằng chứng và quản lý các biến thể theo phạm vi thật. Khi chưa đo, ghi chưa đo.

## Tài liệu tham khảo

Các nguồn Epic sau xác nhận cơ chế và công cụ, không xác nhận fixture đã chạy. Bảy nguồn đầu khóa mốc UE 5.6; Material Analyzer là tài liệu hiện hành, chỉ dùng khi bản engine thực tế hỗ trợ.

1. [Epic — Material Editor UI, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-editor-ui?application_version=5.6): tra vị trí Stats, Platform Stats và vùng giao diện dùng để ghi đúng ngữ cảnh shader.
2. [Epic — Viewport Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-modes-in-unreal-engine?application_version=5.6): tra chế độ Lit/Shader Complexity và giới hạn của cách dùng instruction count để tô màu.
3. [Epic — Stat Commands, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6): đối chiếu lệnh hiển thị thống kê, đặc biệt GPU và Unit, trước khi ghi ledger.
4. [Epic — Graphics Programming Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/graphics-programming-overview-for-unreal-engine?application_version=5.6): tra vai trò của profilegpu, stat unit và phạm vi r.SetRes; không lấy các lựa chọn RHI lịch sử trên trang làm cấu hình mặc định hiện tại.
5. [Epic — Math Material Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/math-material-expressions-in-unreal-engine?application_version=5.6): tra If, Frac, Multiply và LinearInterpolate để kiểm tra công thức sọc cùng dây nối.
6. [Epic — Material Blend Modes, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-blend-modes-in-unreal-engine?application_version=5.6): đối chiếu Opaque, Masked, Translucent, Opacity và ngưỡng mask theo yêu cầu hình ảnh.
7. [Epic — Material Parameter Expressions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/material-parameter-expressions-in-unreal-engine?application_version=5.6): phân biệt scalar/vector parameter với lựa chọn static khi thiết kế instance và inventory.
8. [Epic — Material Analyzer, tài liệu hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-analyzer-tool): tra nhóm instance và static/base overrides; kiểm tra phiên bản trước khi dùng, không tự reparent theo gợi ý công cụ.
