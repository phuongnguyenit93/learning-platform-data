# Chọn loại đèn và mobility theo cách môi trường thay đổi

> **Trọng tâm:** Chọn **loại đèn** để diễn tả nguồn sáng; chọn **mobility** để diễn tả những gì nguồn sáng phải được phép thay đổi khi ứng dụng chạy. Hai quyết định này độc lập nhưng phải phù hợp với phương pháp GI, bóng, nền tảng đích và cách nội dung được kiểm chứng. Đừng bắt đầu bằng quy tắc “cứ Movable cho tiện” hoặc “đèn đứng yên thì luôn Static”.

Bài thực hành dựng một phòng trưng bày ảo nhỏ trong Unreal Editor. Các hiện vật chỉ là khối hình học, ánh sáng ổn định và các trạng thái chỉ được đổi theo từng thao tác chủ động. Không dùng hiệu ứng nhấp nháy, không mô phỏng thiết bị ngoài đời. Sản phẩm cần bàn giao là level có cấu trúc rõ, bảng quyết định cho từng đèn và hồ sơ kiểm tra có thể lặp lại; không phải một ảnh đẹp nhưng không giải thích được nguồn sáng.

**Ranh giới xác nhận:** nội dung dưới đây là thiết kế và quy trình để người học thực hiện. Không có phiên Unreal Editor, lần build lighting, Play In Editor, ảnh render hoặc phép đo GPU nào được thực thi trong tài liệu này. Các kết quả mô tả là **kỳ vọng cần kiểm tra**, không phải kết quả đã quan sát. Những ô chưa chạy phải để `NOT RUN`; chi phí chưa đo phải để `NOT MEASURED`.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt hình dạng chiếu sáng của Directional, Point, Spot, Rect và vai trò riêng của Sky Light.
- Chuyển yêu cầu “môi trường thay đổi” thành danh sách cụ thể: thay đổi transform đèn, tham số đèn, transform vật thể hay trạng thái renderer.
- Chọn Static, Stationary hoặc Movable bằng một lập luận có điều kiện, không suy ra từ tên Actor.
- Giải thích vì sao một đèn Static trong nhánh Lumen không phải cách hợp lệ để kiểm chứng lightmap.
- Dựng một phòng trưng bày bằng asset cơ bản, một nhánh baked và một nhánh dynamic tách biệt, kèm bộ trạng thái ánh sáng ổn định.
- Kiểm tra mobility của đèn và của mesh riêng rẽ, nhận diện lỗi dữ liệu baked cũ, overlap Stationary và exposure làm sai phép so sánh.
- Bàn giao kết quả có điều kiện chấp nhận, ghi rõ phần chưa chạy và không đưa ra tuyên bố hiệu năng khi chưa có số đo.

## 1. Đọc yêu cầu thay đổi trước khi mở bảng đèn

Câu “phòng này hầu như không thay đổi” chưa đủ để chọn mobility. Một phòng trưng bày có tường cố định nhưng hiện vật xoay giữa các phiên vẫn có yêu cầu khác với phòng không có vật thể động. Một đèn cố định trên trần nhưng cho phép người xem chọn ánh sáng ấm hoặc trung tính cũng không giống đèn hoàn toàn bất biến.

Ta tách yêu cầu thành bốn trục:

| Trục | Câu hỏi cần trả lời | Ví dụ trong phòng trưng bày |
|---|---|---|
| Transform nguồn sáng | Vị trí hoặc hướng đèn có đổi khi ứng dụng chạy không? | Đèn minh họa dịch từ vị trí A sang B |
| Tham số nguồn sáng | Cường độ, màu hoặc trạng thái bật có đổi không? | Hai preset ấm và trung tính cho cùng hiện vật |
| Transform vật được chiếu | Mesh có dịch chuyển hoặc xoay khi chạy không? | Quả cầu minh họa được chuyển sang đế bên cạnh |
| Phương pháp kết xuất | Dự án dùng baked lighting hay dynamic GI, bóng nào? | Nhánh Lightmass và nhánh Lumen tách riêng |

“Đổi trong Editor trước khi build” và “đổi khi ứng dụng chạy” là hai sự kiện khác nhau. Static không có nghĩa người thiết kế không được sắp lại đèn trong quá trình làm level. Nó có nghĩa dữ liệu chiếu sáng được tính trước phải phù hợp với cấu hình sẽ sử dụng khi chạy. Nếu sửa thiết kế sau build, phải xem dữ liệu baked có còn hợp lệ hay không.

Tương tự, mesh có tên `StaticMeshActor` không mặc nhiên bất động. Đó là loại Actor chứa mesh; thuộc tính Mobility của component mới là phần cần kiểm tra. Khi phân tích một lỗi, ghi riêng `Light Mobility` và `Receiver Mobility`, thay vì viết một từ “Static” không rõ đang nói về ai.

Một mẫu yêu cầu có thể dùng ngay:

```text
Nguồn sáng: đèn chiếu hiện vật B
Hình dạng mong muốn: vùng nhấn có hướng, không phủ cả phòng
Transform khi chạy: giữ nguyên
Tham số khi chạy: ấm/600 lm hoặc trung tính/900 lm
Vật thể được chiếu: đế và hiện vật đứng yên
GI dự kiến: baked cho phòng nền
Nền tảng: chưa xác nhận, không suy đoán tương thích
Ứng viên: Spot + Stationary
Điều phải kiểm: direct đổi; baked indirect không được giả định đổi theo
```

Đây là một quyết định thiết kế, chưa phải kết luận rằng cách đó đạt chất lượng hay ngân sách trên máy đích. Để trở thành quyết định được nghiệm thu, nó phải đi qua nhánh kiểm tra tương ứng.

## 2. Loại đèn trả lời câu hỏi “ánh sáng đến từ đâu?”

### 2.1. Directional: hướng chung từ nguồn rất xa

Directional Light phù hợp khi muốn mô tả các tia sáng gần song song, ví dụ ánh sáng trời đi qua một phần mái. Vị trí Actor không đóng vai trò như vị trí một bóng đèn cục bộ; hướng của nó mới là phần có ý nghĩa trực tiếp cho bố cục chiếu.

Trong phòng trưng bày kín của bài chính, ta không thêm Directional chỉ để “cho đủ sáng”. Làm vậy sẽ đưa vào một nguồn rộng khó tách khỏi các đèn cục bộ. Bài mở rộng dùng một level riêng có ô mái để nghiên cứu hướng sáng, giữ nguyên phòng chính làm đối chứng. Cách tổ chức này tránh việc thay nhiều nguyên nhân trong cùng một lần so sánh. [Epic: Directional Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/directional-lights-in-unreal-engine?application_version=5.6).

### 2.2. Point: nguồn cục bộ tỏa ra mọi hướng

Point Light là ứng viên khi nguồn sáng cần lan quanh một vị trí. Trong phòng mẫu, đèn ở khu A đại diện cho một nguồn treo cục bộ, không cần giới hạn thành chùm. Attenuation Radius giới hạn phạm vi ảnh hưởng; nó không phải nút “độ sáng” thay thế Intensity. Source Radius cũng không đồng nghĩa với phạm vi chiếu.

Nếu muốn chỉ nhấn vào một bảng trên tường, Point thường khiến yêu cầu khó kiểm soát hơn vì mô hình nguồn vốn tỏa mọi hướng. Chọn nó vì vai trò phát sáng quanh vị trí, không chỉ vì kéo thả nhanh. [Epic: Point Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6).

### 2.3. Spot: nguồn cục bộ có vùng chiếu theo hướng

Spot Light cho phép định hình vùng nhấn bằng Inner Cone Angle và Outer Cone Angle. Trong bài mẫu, cả khu B và khu C dùng Spot để việc so sánh tập trung vào nhu cầu thay đổi, không bị lẫn với việc đổi loại nguồn sáng.

Inner Cone là phần lõi, Outer Cone là giới hạn ngoài của vùng chuyển tiếp. Khi kiểm tra, xem hướng mũi tên của Actor và hình nón trong viewport, không đoán từ góc xoay đang hiển thị. Nếu đèn quay sai hướng thì tăng cường độ không sửa được nguyên nhân. [Epic: Spot Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/spot-lights-in-unreal-engine?application_version=5.6).

### 2.4. Rect: một mặt phát sáng chữ nhật, nhưng không phải lời hứa về mọi bóng

Rect Light hợp với nguồn có bề mặt chữ nhật, như một ô đèn trần trong mô hình. Source Width và Source Height mô tả kích thước nguồn, không thay thế Attenuation Radius.

Không được suy luận “nguồn chữ nhật thì mọi đường kết xuất đều tạo bóng diện tích giống nhau”. Tài liệu Epic phân biệt hành vi theo mobility, đặc biệt giữa tính toán Lightmass và trường hợp Movable. Vì vậy bài chính dùng Rect Static ở nhánh baked để minh họa một ô trần cố định; nếu đưa sang nhánh dynamic phải nghiệm thu lại hình dạng bóng trên renderer thực tế. [Epic: Rectangular Area Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/rectangular-area-lights-in-unreal-engine?application_version=5.6).

### 2.5. Sky Light không phải đèn sửa mọi vùng tối

Sky Light cung cấp thành phần môi trường, có quy trình capture và cập nhật riêng. Bài chính cố ý không dùng nó để không thêm một biến khó cô lập. Điều này không có nghĩa phòng trưng bày thực tế không cần Sky Light; chỉ có nghĩa bài kiểm tra hiện tại muốn nhìn được nguyên nhân của từng nguồn cục bộ.

Trong một sản phẩm thật, nếu thêm Sky Light, phải ghi nguồn môi trường, mobility, trạng thái capture, GI và thời điểm cập nhật. Không chụp hai ảnh khác capture rồi quy toàn bộ khác biệt cho mobility của Spot. Vai trò tổng quan của các loại đèn được Epic trình bày ở [Light Types and Their Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/light-types-and-their-mobility-in-unreal-engine?application_version=5.6).

## 3. Mobility trả lời câu hỏi “điều gì phải thay đổi khi chạy?”

### 3.1. Static: bất biến trong hợp đồng runtime, có điều kiện baked

Static là lựa chọn cần xét khi nguồn không phải đổi transform hoặc tham số trong ứng dụng và dự án thực sự dùng đường baked lighting phù hợp. Dữ liệu ánh sáng được Lightmass tính trước, lưu trong lightmap cho hình học thích hợp. Chất lượng còn phụ thuộc UV lightmap, độ phân giải và cấu hình build; gán Static không tự tạo ra dữ liệu đúng.

Không nói “Static miễn phí” theo nghĩa toàn bộ cảnh không có chi phí. Vẫn phải chứa, tải và sử dụng tài nguyên hình ảnh của cảnh. Trong bài này, cách diễn đạt chính xác hơn là không yêu cầu tính lại nguồn sáng bất biến theo kiểu đèn động, đổi lại quy trình phụ thuộc dữ liệu baked được quản lý đúng.

Lightmap độ phân giải lớn hơn cũng không phải đáp án mặc định: nó dùng thêm tài nguyên và thời gian build. Tăng có mục tiêu sau khi xác định lỗi do mật độ texel, không tăng hàng loạt để che UV hoặc thiết kế nguồn sai. [Epic: Static Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-light-mobility-in-unreal-engine?application_version=5.6).

### 3.2. Stationary: giữ transform, cho phép một số thay đổi

Stationary phù hợp cho nguồn giữ vị trí và hướng nhưng cần đổi màu hoặc cường độ. Trong đường baked cổ điển, thành phần direct có thể thay đổi, trong khi dữ liệu indirect đã bake không tự biến thành một nghiệm mới tương ứng với mọi preset.

Điều quan trọng không phải nhớ nhãn “lai”, mà là viết ra cái gì được cập nhật và cái gì được giữ từ lần build. Một preset direct ấm hơn có thể không đem lại toàn bộ ánh sáng phản xạ ấm như một lần bake mới. Đó là vấn đề thiết kế cần cân nhắc, không tự động là lỗi engine.

Stationary còn có giới hạn kênh overlap cho shadowing đã tính trước; bốn là trần cần hiểu trong đúng cơ chế, không phải cam kết rằng cứ bốn đèn bất kỳ thì luôn hợp lệ. Overlap có thể yêu cầu ít hơn do quan hệ phân bổ và nguồn Directional cũng có thể tham gia. Kiểm tra bằng view mode và cảnh báo, không chỉ đếm biểu tượng trong viewport. [Epic: Stationary Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/stationary-light-mobility-in-unreal-engine?application_version=5.6).

### 3.3. Movable: hợp đồng thay đổi rộng nhất, không phải lựa chọn “cao cấp”

Movable là ứng viên khi nguồn phải đổi vị trí, hướng hoặc được tạo và thay đổi linh hoạt trong runtime. Một đèn được phép di chuyển vẫn có thể đứng yên suốt một đoạn trải nghiệm; tên mobility mô tả khả năng cần hỗ trợ, không mô tả vận tốc hiện tại.

Với dynamic GI phù hợp như Lumen, Movable tham gia quy trình ánh sáng động. Chi phí thực tế còn phụ thuộc phạm vi, số mesh được tác động, cách tạo bóng và nội dung cảnh. Không xếp mọi đèn theo một con số cố định rồi quyết định chỉ từ nhãn mobility.

Trong bài mẫu, Spot khu C dùng Movable vì yêu cầu chuyển giữa hai vị trí trình bày cố định. Đây là yêu cầu hữu hạn, không phải chuyển động liên tục. [Epic: Movable Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/movable-light-mobility-in-unreal-engine?application_version=5.6).

### 3.4. Bảng quyết định nhỏ nhưng có điều kiện

| Yêu cầu nguồn sáng khi chạy | Ứng viên cần xét | Điều kiện không được bỏ qua |
|---|---|---|
| Không đổi transform, không đổi tham số | Static | Nhánh baked có hỗ trợ và dữ liệu build hợp lệ |
| Không đổi transform, chỉ đổi màu/cường độ | Stationary | Kiểm tra indirect và cơ chế shadow/overlap đang dùng |
| Đổi vị trí hoặc hướng | Movable | Kiểm tra bóng động, GI và khả năng nền tảng |
| Không đổi nhưng dự án dùng Lumen GI | Nguồn không Static thích hợp | Không kỳ vọng lightmap Static tham gia Lumen GI |
| Chưa biết hành vi runtime | Chưa chốt | Làm rõ yêu cầu trước khi tối ưu cấu hình |

Bảng là công cụ phân loại, không phải bộ luật có thể bỏ qua renderer. Ví dụ cùng yêu cầu đèn dim, một sản phẩm dùng baked và sản phẩm dùng dynamic GI có thể đưa ra hai lựa chọn khác nhau sau khi cân nhắc đường bóng đang dùng.

## 4. Chốt nhánh kết xuất trước khi so sánh

### 4.1. Vì sao phải tách hai nhánh?

Lumen GI không sử dụng đóng góp static lighting đã bake; lightmap bị ẩn khi bật Lumen theo cấu hình được tài liệu mô tả. Static Light vì thế không phải đối tượng phù hợp để kiểm chứng “đèn không đổi nhưng vẫn sáng” trong nhánh này. Không chữa bằng cách tăng Intensity lên một giá trị lớn tùy ý. [Epic: Lumen Global Illumination and Reflections](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6).

Bài dùng hai bản sao dự án thực hành độc lập về cấu hình:

- **Museum_Baked:** nghiên cứu Static và Stationary với dữ liệu baked.
- **Museum_Dynamic:** nghiên cứu yêu cầu đổi nguồn trong đường dynamic GI, chỉ thực hiện nếu máy và cấu hình hỗ trợ Lumen phù hợp.

Không cần hai dự án sản phẩm thật. Hai bản sao nhỏ là phương pháp học để không sửa setting toàn dự án rồi quên rằng kết quả đối chứng đã đổi nền tảng. Nếu không thể tạo nhánh dynamic trên máy đang dùng, ghi `BLOCKED_CONFIG`; vẫn hoàn thành phần phân tích và nhánh baked khi nhánh đó đủ điều kiện.

### 4.2. Phiên bản và renderer phải ghi bằng quan sát

Các liên kết kỹ thuật của bài được kiểm tra ở tài liệu **UE 5.6**. Đây là mốc tham chiếu, không phải thông tin về phiên bản cài trên máy người học. Ghi đúng số phiên bản từ Editor; nếu dùng bản khác, đối chiếu cùng trang tài liệu ở phiên bản đó trước khi làm theo nhãn UI.

Hồ sơ tối thiểu:

```text
Record: MuseumLighting-Config
EngineVersion: điền từ Editor
ProjectCopy: Museum_Baked hoặc Museum_Dynamic
TargetPlatform: chưa xác nhận
Renderer: ghi từ Project Settings
RHI: ghi từ cấu hình thực tế
DynamicGI: ghi giá trị thực tế
ReflectionMethod: ghi giá trị thực tế
ShadowMethod: ghi giá trị thực tế
AllowStaticLighting: ghi giá trị thực tế
ForceNoPrecomputedLighting: ghi giá trị của level
ScalabilityPreset: ghi giá trị thực tế
ViewportExposure: ghi phương pháp khóa
LightingBuild: NOT RUN
PIE: NOT RUN
GPUCost: NOT MEASURED
```

Đừng đổi `NOT RUN` thành PASS chỉ vì setting có thể được bật. Capability của cấu hình và kết quả thực nghiệm là hai bằng chứng khác nhau.

### 4.3. Một đường ra rõ khi cấu hình không phù hợp

Nếu tạo lightmap không được hỗ trợ bởi loại level hoặc thiết lập dự án, không tiếp tục với một bài baked giả. Tạo bản thực hành nhỏ dùng level cơ bản không World Partition theo quy trình của dự án học, xác minh các setting liên quan, hoặc đánh dấu nhánh bị chặn.

Nếu dự án hiện có bật Forward Shading hoặc đang nhắm nền tảng có tập tính năng khác, không mặc định Rect và mọi bóng động ở đây đều chạy giống nhau. Chọn môi trường thực hành desktop deferred đã xác nhận, hoặc thay bài thực nghiệm bằng một báo cáo thiết kế có điều kiện. Không sửa dự án sản phẩm đang dùng để phục vụ bài học mà chưa có bản sao an toàn.

```mermaid
flowchart TD
    A["Ghi yêu cầu của nguồn sáng"] --> B["Chọn hình dạng: Directional / Point / Spot / Rect"]
    B --> C{"Transform nguồn có đổi lúc chạy?"}
    C -- "Có" --> D["Ứng viên Movable"]
    C -- "Không" --> E{"Màu hoặc cường độ có đổi?"}
    E -- "Có" --> F["Ứng viên Stationary hoặc dynamic phù hợp"]
    E -- "Không" --> G{"Nhánh dùng baked lighting hợp lệ?"}
    G -- "Có" --> H["Ứng viên Static"]
    G -- "Không, dùng dynamic GI" --> I["Không dựa vào lightmap Static"]
    D --> J["Kiểm tra renderer, bóng và nền tảng"]
    F --> J
    H --> J
    I --> J
    J --> K["Dựng một ca và khóa exposure"]
    K --> L["Kiểm tra dữ liệu build, receiver và overlap"]
    L --> M["Chạy các trạng thái hữu hạn"]
    M --> N{"Có bằng chứng đạt yêu cầu?"}
    N -- "Chưa" --> O["Ghi NOT RUN / BLOCKED hoặc sửa giả thuyết"]
    O --> J
    N -- "Có" --> P["Lưu level, bảng quyết định và bằng chứng"]
```

## 5. Sản phẩm mẫu: phòng Museum Lighting Lab

### 5.1. Câu chuyện sử dụng nhỏ, không thêm hệ thống thừa

Phòng có ba khu hiện vật A, B, C:

- Khu A luôn giữ một bố cục và màu ánh sáng sau khi build.
- Khu B giữ vị trí đèn, cho phép chọn một trong hai preset màu/cường độ.
- Khu C cho phép chọn vị trí nguồn sáng A hoặc B, nhưng giữ ánh sáng ổn định sau mỗi lựa chọn.
- Một ô đèn trần cung cấp nền cố định cho nhánh baked.

Không có AI, mạng, thời gian trong ngày, fog, hiệu ứng hạt, chất liệu emissive hay vật liệu kính. Những yếu tố đó có thể hữu ích ở sản phẩm khác nhưng sẽ làm khó quy kết nguyên nhân trong bài này.

Mục đích của phòng không phải trưng bày mọi kỹ thuật ánh sáng. Nó là một **artifact kiểm định quyết định mobility**. Nếu người khác mở level và không tìm được đèn đang được nói đến, artifact chưa hoàn chỉnh dù ảnh tổng thể trông dễ chịu.

### 5.2. Bảng nguồn sáng dự kiến

| Actor label | Loại | Mobility nhánh baked | Vai trò | Thay đổi runtime hợp lệ trong đặc tả |
|---|---|---|---|---|
| L_A_Fixed_Point | Point | Static | Nguồn cố định khu A | Không |
| L_B_Preset_Spot | Spot | Stationary | Hai preset khu B | Màu, cường độ |
| L_C_Position_Spot | Spot | Movable | Hai vị trí khu C | Vị trí; hướng giữ xuống |
| L_Ceiling_Rect | Rect | Static | Ô trần cố định | Không |

Đây là lựa chọn xuất phát từ đề bài, không phải lời khuyên mọi bảo tàng phải dùng đúng bốn đèn này. Trong nhánh dynamic, cả hai nguồn Static được đổi sang Movable để có đóng góp runtime phù hợp đường thử; Spot B cũng đổi sang Movable trong bản thực hành này nhằm giữ đường dynamic rõ ràng. Vẫn ghi rằng yêu cầu của B chỉ cần thay tham số, không cần di chuyển. Lựa chọn ở nhánh dynamic là một quyết định cấu hình, không phải bằng chứng Stationary luôn sai khi có Lumen.

### 5.3. Ba quyết định thiết kế và điều kiện phải xét lại

1. **Giữ cùng loại Spot cho B và C để làm rõ mobility.** Hai khu có yêu cầu vùng chiếu theo hướng tương tự, nhưng chỉ C cần đổi transform; thay cả hình dạng nguồn lẫn mobility sẽ làm người học khó giải thích nguyên nhân. Nếu thiết kế đổi sang một ô phát sáng chữ nhật, phải xét Rect và nghiệm thu lại, không giữ Spot chỉ để bảng so sánh trông đơn giản.
2. **Tách bản baked và dynamic để bảo toàn đối chứng.** Cấu hình GI là điều kiện của cả phép thử, không phải một thuộc tính trang trí cho ảnh chụp. Hai bản có hồ sơ riêng giúp phát hiện việc dùng nhầm lightmap hoặc setting cũ. Đổi nhánh vẫn là so sánh chiến lược kết xuất tổng thể; không được gọi đó là phép đo riêng chi phí mobility.
3. **Dùng trạng thái chủ động và reset xác định để người khác tái kiểm.** B chỉ nhận hai preset, C chỉ nhận hai vị trí, không có chuỗi thay đổi tự động. Số trạng thái nhỏ làm bằng chứng đọc được và ngăn kết luận dựa vào một khoảnh khắc không tái tạo được. Nếu input không hoạt động, giữ trạng thái lỗi input và kiểm reference trước, không nâng mobility để chữa nhầm nguyên nhân.

Các quyết định này ưu tiên một bài học có thể giải thích, không tuyên bố đây là thiết kế có chất lượng hình ảnh hoặc hiệu năng tốt nhất. Ngoại lệ quan trọng là máy không hỗ trợ nhánh đã chọn: bàn giao phân tích cùng `BLOCKED_CONFIG` cho nhánh đó; không thay một ảnh tham khảo thành kết quả thực nghiệm.

## 6. Dựng phòng từ asset cơ bản theo một hệ tọa độ

### 6.1. Chuẩn bị bản thực hành

1. Tạo hoặc dùng một dự án Blueprint desktop dành riêng cho bài học, không làm trên dự án sản phẩm duy nhất.
2. Ghi engine version và renderer vào hồ sơ. Chỉ dùng các nhãn setting dưới đây khi bản cài có chúng hoặc có mục tương đương đã đối chiếu tài liệu.
3. Tạo một **Empty Level cơ bản**, không World Partition cho nhánh baked. Không chọn level template có sẵn hệ bầu trời và đèn rồi quên loại bỏ các nguồn đó.
4. Save As thành `/Game/MuseumLightingLab/Maps/L_Museum_LightingLab`.
5. Trong Outliner tạo các folder `01_Room`, `02_Exhibits`, `03_Lights`, `04_Review`.
6. Xác minh level không chứa Directional Light, Sky Light, HDRI Backdrop, fog hay nguồn emissive ngoài inventory. Nếu có, loại khỏi bản thực hành trước khi bắt đầu ca.
7. Đặt đơn vị quy ước: tọa độ và kích thước dưới đây dùng centimeter; transform scale dùng với Cube cơ bản cạnh 100 cm, Sphere đường kính 100 cm.

Nếu shape trong bản cài khác quy ước kích thước này, đo kích thước thực và chuyển scale để giữ kích thước cuối. Mục tiêu là kích thước phòng, không phải một con số scale áp dụng mù quáng cho asset khác.

### 6.2. Vật liệu trung tính để giảm biến gây nhiễu

Tạo ba Material dạng Surface, Opaque, Default Lit, không texture:

| Material | Base Color theo giá trị nhập tuyến tính của bài | Metallic | Roughness | Emissive |
|---|---|---:|---:|---:|
| M_Lab_Neutral | (0.45, 0.45, 0.45) | 0 | 0.75 | (0, 0, 0) |
| M_Lab_Exhibit | (0.25, 0.25, 0.25) | 0 | 0.45 | (0, 0, 0) |
| M_Lab_Panel | (0.65, 0.65, 0.65) | 0 | 0.85 | (0, 0, 0) |

Những giá trị này là lựa chọn thực hành, không phải vật liệu đã đo của hiện vật thật. Không đổi sang vật liệu bóng như gương khi đang so sánh direct và indirect. Nếu mắt chỉ theo highlight, người học có thể kết luận sai về thay đổi ánh sáng trên toàn bề mặt.

Mở Material Editor, nối các Constant hoặc Constant3Vector vào đúng input, Apply và Save. Nếu nhập màu bằng cửa sổ color picker, ghi giá trị kênh đã dùng, tránh nhập cùng một chuỗi ở ô sRGB khác rồi cho rằng hai máy có cùng material.

### 6.3. Vỏ phòng

Thêm các Cube bằng Place Actors, đổi label và nhập transform:

| Label | Location X,Y,Z | Scale X,Y,Z | Kích thước cuối dự kiến |
|---|---|---|---|
| SM_Room_Floor | (0, 0, -10) | (16, 12, 0.2) | 1600 × 1200 × 20 |
| SM_Room_Back | (0, 600, 200) | (16, 0.2, 4) | 1600 × 20 × 400 |
| SM_Room_Left | (-800, 0, 200) | (0.2, 12, 4) | 20 × 1200 × 400 |
| SM_Room_Right | (800, 0, 200) | (0.2, 12, 4) | 20 × 1200 × 400 |
| SM_Room_Ceiling | (0, 0, 410) | (16, 12, 0.2) | 1600 × 1200 × 20 |

Tất cả Rotation = (0, 0, 0), Mobility = Static, material = M_Lab_Neutral. Phía Y âm để mở để camera đánh giá nhìn vào phòng. Đây là phòng thử mở mặt trước, không phải mô phỏng quang học một phòng hoàn toàn kín.

Kiểm tra mặt trên sàn ở Z = 0 và mặt dưới trần ở Z = 400. Nếu lệch, sửa hình học trước khi chỉnh đèn. Bề mặt trùng khít hoặc xuyên nhau không nhất thiết làm bài không chạy, nhưng làm phân tích bóng và ánh sáng khó rõ ràng.

Không bật Nanite cho các shape trong bài. Ta giữ nhánh baked nhỏ và minh bạch, không đưa vào khác biệt giữa biểu diễn hình học, phiên bản renderer và cơ chế bóng. Điều này là quyết định giảm phạm vi bài, không phải khuyến cáo bỏ Nanite khỏi dự án thật.

### 6.4. Đế và hiện vật

Tạo ba đế Cube:

| Label | Location | Scale |
|---|---|---|
| SM_A_Plinth | (-480, 120, 50) | (1.6, 1.6, 1) |
| SM_B_Plinth | (0, 120, 50) | (1.6, 1.6, 1) |
| SM_C_Plinth | (450, 120, 50) | (1.6, 1.6, 1) |

Dùng material trung tính, Mobility Static. Mặt trên đế ở Z = 100. Thêm Sphere:

| Label | Location | Scale | Mobility ban đầu |
|---|---|---|---|
| SM_A_Exhibit | (-480, 120, 160) | (1.2, 1.2, 1.2) | Static |
| SM_B_Exhibit | (0, 120, 160) | (1.2, 1.2, 1.2) | Static |
| SM_C_Exhibit | (450, 120, 160) | (1.2, 1.2, 1.2) | Static |

Gán M_Lab_Exhibit. Đáy cầu ở Z = 100, vừa chạm đế. Khu C sau này có ca receiver động; chỉ khi ca đó yêu cầu mới đổi receiver Mobility, không sửa cùng lúc với đèn.

Thêm bảng Cube `SM_Review_Panel` tại (200, 500, 200), scale (4, 0.1, 2.4), M_Lab_Panel, Static. Nó là vùng quan sát nền, không được dùng để suy ra trực tiếp mọi thay đổi là indirect, vì còn có thể nhận direct từ nguồn khác. Muốn kết luận thành phần nào thay đổi, phải có ca cô lập nguồn và kiểm tra đường đi ánh sáng.

### 6.5. Camera và exposure

Thêm Camera Actor label `CAM_Review` tại (0, -1450, 280), Rotation xấp xỉ Pitch = -8, Yaw = 90, Roll = 0; hướng nhìn vào phía Y dương của phòng. Đặt field of view 60 độ. Nếu bố cục chưa bao đủ, dùng Pilot camera để chỉnh **một lần**, rồi ghi transform cuối và không chỉnh giữa các ca.

Thêm Post Process Volume label `PPV_Lab`, bật Infinite Extent (Unbound). Trong Exposure, chọn Manual; với quy trình không dùng mô hình camera vật lý, tắt Apply Physical Camera Exposure và dùng Exposure Compensation = 0 làm điểm bắt đầu. Nếu phải điều chỉnh để vùng quan sát đọc được, chỉ làm trong ca chuẩn bị rồi ghi giá trị khóa mới. Giữ Bloom và các thiết lập post-process khác không đổi.

Trong viewport, chọn dùng Game Settings cho exposure khi xem qua camera; không để một EV100 override của Editor âm thầm ghi đè setting của bài. Khi chạy PIE, kiểm tra view target thực sự là camera này. Cùng giá trị exposure nhưng khác đường xem vẫn chưa phải phép so sánh kiểm soát.

Manual exposure là cách giảm một biến trong thí nghiệm, không phải lựa chọn nghệ thuật bắt buộc cho trò chơi. Tài liệu Epic mô tả Manual và các điểm override cần đối chiếu ở [Auto Exposure](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6).

### 6.6. Đặt đèn theo bảng, chưa chỉnh đẹp

| Label | Location | Rotation Pitch,Yaw,Roll | Cấu hình nguồn khởi đầu |
|---|---|---|---|
| L_A_Fixed_Point | (-480, 120, 300) | (0, 0, 0) | 800 lm, radius 400 |
| L_B_Preset_Spot | (0, 120, 320) | (-90, 0, 0) | 600 lm, radius 450, inner 20°, outer 35° |
| L_C_Position_Spot | (450, 120, 320) | (-90, 0, 0) | 700 lm, radius 450, inner 20°, outer 35° |
| L_Ceiling_Rect | (0, -50, 340) | (-90, 0, 0) | 1500 lm, radius 650, width 240, height 100 |

Đây là **seed thiết kế**, không phải kết quả cân sáng đã được chạy. Đối với các đèn cục bộ, chọn Intensity Units = Lumens khi có trường này, giữ Use Inverse Squared Falloff ở trạng thái mặc định phù hợp và ghi lại. Bật Cast Shadows, Light Color trắng, Use Temperature tắt để ca chuẩn chưa có nhiều biến màu.

Trong Editor, xác minh Spot và Rect thực sự hướng xuống; nếu local axis hiển thị khác do cách tạo Actor, sửa dựa trên mũi tên/hình ảnh nguồn và ghi Rotation thực tế. Không lật hiện vật hoặc tăng công suất chỉ để bù một đèn đang quay lên trần.

Gán mobility theo inventory nhánh baked. Không parent đèn Movable dưới một cấu trúc Static rồi cố dịch chuyển cả nhóm khi chạy. Các đèn trong bài để Actor độc lập, folder Outliner chỉ để tổ chức, không phải hierarchy transform.

Giữ Source Radius, Source Length, các tùy chọn shadow nâng cao và indirect multiplier ở mặc định cho ca đầu; chụp hoặc ghi chúng khi lập hồ sơ. Nếu bản Editor có default khác, hồ sơ đó chính là phần cần thiết để người khác tái tạo.

## 7. Chuẩn bị nhánh baked và một lần build có bằng chứng

### 7.1. Gate cấu hình

Trong bản Museum_Baked:

1. Xác nhận renderer desktop deferred của bài.
2. Trong Project Settings, ghi trạng thái Allow Static Lighting; bật nếu bài thực hành cần và cấu hình cho phép.
3. Ghi Dynamic Global Illumination Method, đặt nhánh thử không dùng Lumen GI; có thể chọn None cho phòng kiểm soát này.
4. Chọn Reflection Method không dùng Lumen cho nhánh thử; ghi lựa chọn, chẳng hạn Screen Space nếu phù hợp bản cài.
5. Thực hiện restart khi Editor yêu cầu. Không bỏ qua rồi ghi rằng setting đã có hiệu lực.
6. Trong World Settings của level, bảo đảm Force No Precomputed Lighting không đang chặn dữ liệu baked.
7. Lưu level, đóng/mở lại nếu cần để xác minh đang ở đúng bản dự án và đúng level.
8. Ghi trạng thái các gate là PASS theo quan sát hoặc BLOCKED_CONFIG. Chưa build thì LightingBuild vẫn là NOT RUN.

Không cần sửa file cấu hình engine bằng tay. Nếu mục setting không xuất hiện, dừng nhánh đó và ghi version, loại level, renderer; đừng đoán tên console variable rồi thay một loạt giá trị ngoài phạm vi bài.

### 7.2. Chuẩn bị receiver cho lightmap

Với từng shape Static trong room và exhibits, kiểm tra Static Mesh Editor có UV lightmap thích hợp, Light Map Coordinate Index và Light Map Resolution hợp lệ. Shape cơ bản thường thuận tiện cho bài nhỏ, nhưng vẫn phải kiểm tra bản asset thực tế, không coi tên Cube là bằng chứng.

Đối với mesh dài như sàn và tường, ghi lightmap resolution được dùng và xem mật độ tương đối. Không bắt mọi object cùng resolution vì diện tích bề mặt khác nhau. Có thể đặt giá trị khởi đầu 128 cho đế/hiện vật và 256 cho vỏ phòng trong bản thực hành, rồi ghi đây là điểm thử chưa được nghiệm thu chất lượng.

Nếu nhận cảnh báo UV, không tăng resolution để bỏ qua. Phân loại cảnh báo là UV chồng lấn, UV thiếu, sai channel hay dữ liệu build cũ; sửa đúng nguyên nhân hoặc ghi blocker. Bài không yêu cầu tự tạo một asset phức tạp chỉ để chứng minh mobility.

### 7.3. Thực hiện build và giữ cấu hình tái tạo

Khi người học thực sự chạy, dùng Build > Build Lighting Only hoặc mục tương đương đã xác nhận trên bản cài. Ghi phương pháp build, quality được chọn, thời điểm và cảnh báo. Bắt đầu với chất lượng thực hành vừa phải; chất lượng build cuối phải được đánh giá theo mục tiêu của bài, không suy ra từ tên Preview hay Production.

Không trộn một lần CPU Lightmass với một lần GPU Lightmass trong so sánh mobility mà không ghi rõ. Bài này không yêu cầu cài plugin GPU Lightmass, không bắt buộc hardware ray tracing và không cam kết một máy bất kỳ có thể build theo mọi phương thức.

Sau build, làm ba việc độc lập:

- Đọc kết quả và cảnh báo build.
- Save level và dữ liệu được Editor yêu cầu lưu.
- Mở lại level rồi kiểm tra trạng thái thực sự, tránh chỉ nhìn preview của phiên trước.

Một lần build hoàn tất về mặt thao tác chưa đủ để đánh dấu mọi ca PASS. Còn phải kiểm chứng preset runtime, receiver và khả năng tái mở.

### 7.4. Hồ sơ build không bịa số đo

```text
Record: MuseumLighting-Build
ProjectCopy: Museum_Baked
Level: L_Museum_LightingLab
EngineVersion: chưa điền
BuildMethod: NOT RUN
Quality: chưa chọn
BuildStarted: NOT RUN
BuildFinished: NOT RUN
Warnings: NOT CHECKED
LevelSavedAfterBuild: NOT CHECKED
ReopenCheck: NOT RUN
Conclusion: chưa có dữ liệu thực nghiệm
```

Khi đã thực hiện, thay từng trường bằng quan sát thật. Nếu build thất bại, giữ kết quả thất bại cùng thông báo, không viết “đã tối ưu xong”. Đầu ra thất bại nhưng có bằng chứng và nguyên nhân là đầu ra học tập hữu ích hơn một ô PASS không truy được nguồn.

## 8. Graph trạng thái hữu hạn cho phần kiểm chứng runtime

### 8.1. Vì sao cần một graph nhỏ?

Sửa Intensity trong Editor cho thấy tác giả có thể chỉnh level, nhưng không chứng minh hợp đồng runtime. Để phân biệt Stationary và Movable theo yêu cầu, bài thêm một graph Level Blueprint rất nhỏ. Graph chỉ nhận ba phím chủ động và giữ trạng thái ổn định; không có Tick, Timeline, loop, nhấp nháy hay chuyển động tự động.

Không dùng `Affects World` làm công tắc runtime. Phần thử chỉ gọi thao tác tham số được nêu dưới đây. Các đèn Static được giữ nguyên sau build để không lẫn việc thử một hành vi ngoài hợp đồng.

### 8.2. Tạo reference và camera chuẩn

Trong level, chọn `L_B_Preset_Spot`, mở Level Blueprint, tạo reference tới Actor đang chọn. Làm tương tự với `L_C_Position_Spot` và `CAM_Review`. Đặt comment rõ ràng quanh graph. Từ Actor reference lấy Light Component tương ứng cho các node Set Intensity và Set Light Color.

Thêm:

```text
Event BeginPlay
  -> Get Player Controller (Player Index 0)
  -> Set View Target with Blend
       Target = controller vừa lấy
       New View Target = CAM_Review
       Blend Time = 0
```

Đây là chỉ dẫn dựng node, không phải mã có thể dán vào C++. Kiểm tra tên node, loại pin và Actor reference trong phiên bản Editor đang dùng; Compile Level Blueprint và lưu. Camera là view target của người chơi cục bộ trong phiên thử, không đòi hỏi hệ thống nhân vật riêng.

### 8.3. Hai preset cho Spot B

Tạo Custom Event `Apply_B_Warm`:

```text
Apply_B_Warm
  -> L_B_Preset_Spot / Light Component / Set Intensity
       New Intensity = 600
  -> cùng component / Set Light Color
       New Light Color = Linear Color (1.00, 0.80, 0.60, 1.00)
```

Tạo Custom Event `Apply_B_Neutral`:

```text
Apply_B_Neutral
  -> L_B_Preset_Spot / Light Component / Set Intensity
       New Intensity = 900
  -> cùng component / Set Light Color
       New Light Color = Linear Color (1.00, 1.00, 1.00, 1.00)
```

Không đưa các giá trị này thành “nhiệt độ màu đã hiệu chuẩn”. Đây chỉ là hai Linear Color khác nhau để kiểm thử yêu cầu. Nếu node có lựa chọn chuyển đổi màu sRGB, dùng giá trị tuyến tính tương ứng và ghi lựa chọn của phiên bản đang dùng.

Gắn Keyboard `1` Pressed vào Apply_B_Warm, Keyboard `2` Pressed vào Apply_B_Neutral. Bấm một lần cho một trạng thái, không giữ phím để tạo chuỗi thay đổi. Thử bằng PIE có focus bàn phím vào viewport. Nếu đội dùng Enhanced Input làm chuẩn và không nhận legacy key event trong cấu hình này, ánh xạ hai Input Action rời rạc tới đúng hai Custom Event; ghi cách ánh xạ, không thay nội dung thao tác.

### 8.4. Hai vị trí cho Spot C

Tạo biến Boolean `bCAlternate` mặc định false trong Level Blueprint. Tạo Custom Event `Apply_C_Default`:

```text
Apply_C_Default
  -> L_C_Position_Spot / Set Actor Location
       New Location = (450, 120, 320)
       Sweep = false
       Teleport = false
  -> Set bCAlternate = false
```

Keyboard `3` Pressed đi qua Branch với Condition = bCAlternate:

```text
bCAlternate == false:
  Set Actor Location of L_C_Position_Spot = (580, 120, 320)
  Set bCAlternate = true

bCAlternate == true:
  Call Apply_C_Default
```

Đèn không có chuyển động nội suy. Nó đến vị trí được chọn rồi đứng yên. Cả hai vị trí đều nằm trong phòng; hướng xuống giữ nguyên. Không dùng hai Actor đèn bật tắt thay thế vì bài đang cần chứng minh một nguồn Movable có thể đổi transform.

### 8.5. Reset phiên thử và không để dữ liệu ngầm

Nối BeginPlay sau khi gán camera tới Apply_B_Warm, rồi Apply_C_Default. Như vậy mọi lần PIE bắt đầu từ trạng thái B ấm, C vị trí mặc định. Không ghi trạng thái runtime ngược về default của level.

Thêm Keyboard `0` Pressed gọi lần lượt hai event reset. Kết quả reset là một cấu hình xác định, không dựa vào số lần bấm phím 3 trước đó. Để tách “phím không được nhận” khỏi “đèn không cập nhật”, có thể thêm Print String ngắn `B_Warm`, `B_Neutral`, `C_Default`, `C_Alternate` sau event tương ứng. Chúng chỉ báo graph được gọi, **không** tự chứng minh hình ảnh đúng.

Ở nhánh baked, graph không thay Point A hoặc Rect trần. Ở nhánh dynamic, graph vẫn chỉ thao tác B và C; A và Rect đã được đổi mobility trong Editor theo cấu hình nhánh, không cần runtime chuyển mobility.

### 8.6. Kiểm tra graph trước ca hình ảnh

- Compile không báo lỗi pin hoặc reference.
- Reference trỏ đúng Actor trong level hiện tại, không phải bản đã xóa rồi tạo lại.
- Graph có bốn phím 0, 1, 2, 3; không có Tick hoặc loop thay trạng thái.
- Cả hai nhánh của phím 3 có cập nhật Boolean đúng.
- Camera không bị một hệ thống khác giành view target.
- Reset luôn đưa B và C về cùng một trạng thái.
- Nếu input chưa chạy, kết quả ca hình ảnh là `BLOCKED_INPUT`, không suy ra đèn Stationary không cho đổi màu.

Graph này là một phần của artifact, vì vậy ảnh chụp graph hoặc mô tả node cùng phiên bản phải đi kèm level bàn giao. Chỉ gửi file level mà không ghi cách kích hoạt trạng thái khiến reviewer khó phân biệt lỗi cấu hình với thiếu thao tác.

## 9. Bộ ca kiểm tra: mỗi ca một giả thuyết

### 9.1. Chuẩn bị bảng ghi trước khi chạy

Dùng cùng camera, exposure, độ phân giải cửa sổ, scalability và bộ vật liệu. Ghi cả trạng thái nguồn không thuộc ca. Khi cần cô lập, thực hiện trên bản sao level thực nghiệm và bảo đảm dữ liệu baked tương ứng đã được làm mới; tắt một icon viewport không tự xóa đóng góp đã bake.

Mỗi ca cần: mã ca, nhánh, dữ liệu đầu vào, thao tác, kỳ vọng, quan sát, bằng chứng và kết luận. Không đặt “thấy khác” thành tiêu chí duy nhất vì auto exposure hoặc việc đổi camera cũng có thể tạo khác biệt.

### 9.2. Ca B01: cấu hình nền sau build

Điều kiện: nhánh baked đủ gate, build lighting hoàn tất, level đã lưu.

1. Mở level từ đầu.
2. Ghi inventory đèn và receiver.
3. Xem cùng CAM_Review, không đổi cường độ.
4. Chụp tổng thể và bảng Details của từng đèn.
5. Ghi cảnh báo build còn tồn tại hay không.

Kỳ vọng cần kiểm: các nguồn có đóng góp theo cấu hình baked đã thiết lập; không còn trạng thái preview bị nhầm với kết quả cuối. Ca này không chấm rằng ảnh phải giống một màu RGB cố định trên mọi GPU.

Nếu cả phòng tối, kiểm tra exposure, đúng level, renderer và trạng thái build trước. Nếu chỉ Point A không đóng góp trong bản đang bật Lumen, vấn đề là sai nhánh so sánh, không phải bằng chứng Point kém phù hợp.

### 9.3. Ca B02: chỉ thay tham số nguồn B

Điều kiện: B01 hợp lệ, graph input và camera được kiểm tra.

1. Chạy PIE, chờ cảnh ổn định theo thời gian quan sát thống nhất của nhóm.
2. Nhấn 1, ghi trạng thái warm và chụp hình.
3. Nhấn 2, ghi trạng thái neutral và chụp hình.
4. Nhấn 0, ghi trạng thái reset.
5. Kết thúc PIE, xác minh default Editor không bị sửa ngoài ý muốn.

Kỳ vọng cần kiểm: nguồn B thay direct theo hai preset, vị trí và hướng B không đổi. Không bắt baked indirect của nhánh này phải khớp một lần bake mới cho preset neutral. Nếu thiết kế sản phẩm yêu cầu indirect cũng cập nhật mạnh theo preset, ghi đây là lý do cần xét nhánh dynamic hoặc một giải pháp đã thiết kế riêng, không đánh PASS bằng cách bỏ qua phần yêu cầu đó.

### 9.4. Ca B03: thay vị trí nguồn C

Điều kiện: C là Movable, receiver giữ nguyên, exposure khóa.

1. Reset bằng phím 0.
2. Ghi vị trí C mặc định.
3. Nhấn 3 một lần, kiểm tra C ở vị trí alternate.
4. Nhấn 3 lần nữa, kiểm tra C trở về mặc định.
5. Chụp hai trạng thái cùng camera và ghi vị trí từ runtime khi có thể.

Kỳ vọng cần kiểm: vùng direct/bóng của C phản ánh vị trí nguồn mới theo renderer đang dùng. Không cam kết trong nhánh không có dynamic GI rằng toàn bộ bounce cũng được tính lại đúng như một phép bake khác.

Nếu Print String đổi nhưng đèn không đổi vị trí, kiểm tra reference và mobility của root/component. Không đổi camera để “thấy rõ hơn” giữa hai ảnh chính; nếu cần ảnh phụ, đặt tên khác và không dùng nó làm cặp đối chiếu chính.

### 9.5. Ca B04: receiver di chuyển không làm đèn tự cần Movable

Tạo bản sao level cho ca này để không phá B01. Chỉ đổi `SM_C_Exhibit` sang Movable; giữ Spot C ở vị trí mặc định. Có thể thêm một event rời rạc đưa hiện vật từ (450, 120, 160) sang (450, 250, 160), rồi reset về vị trí đầu.

Kỳ vọng phân tích: yêu cầu receiver chuyển động không đồng nghĩa nguồn bắt buộc đổi transform. Cần kiểm tra cách mesh động nhận ánh sáng và tạo bóng trong chính cấu hình đó. Nếu cùng bài muốn thử một nguồn Stationary chiếu receiver động, dùng một bản sao riêng với lựa chọn đó đã ghi rõ, build lại phần cần thiết và không trộn kết luận với ca C Movable gốc.

Đầu ra của ca là cặp trạng thái mobility của nguồn/receiver và quan sát. Không kết luận “mọi vật thể động đều tối dưới Static” hoặc “cứ Stationary là mọi bóng động đều hoàn hảo”.

### 9.6. Ca D01: nhánh dynamic với cấu hình đã xác nhận

Sao chép bản dự án thực hành bằng quy trình quản lý dự án của nhóm, đặt tên Museum_Dynamic. Không đổi setting trên bản baked rồi giữ cùng nhãn bằng chứng.

1. Ghi version, renderer, RHI, GI, reflections và shadow method của bản dynamic.
2. Chỉ bật Lumen theo đường cấu hình và yêu cầu phần cứng đã xác nhận cho bản cài.
3. Xác minh và xử lý dữ liệu precomputed cũ theo quy trình của bản engine, không chỉ nhìn việc đèn đang sáng.
4. Đổi Point A, Spot B và Rect trần thành Movable trong bản thực hành này; C vẫn Movable.
5. Kiểm tra lại các parameter còn lại, camera và exposure không thay.
6. Chạy lại B02 và B03 với mã D02, D03; ghi kết quả riêng.
7. Nếu không hỗ trợ, ghi BLOCKED_CONFIG cùng lý do, không giả lập một lần đo bằng số liệu tài liệu.

Kỳ vọng: có một nhánh đối chiếu hợp lệ để đánh giá nhu cầu ánh sáng thay đổi, không phải một bằng chứng rằng dynamic luôn đẹp hơn hoặc nhanh hơn baked. Việc đổi nhánh có thể thay nhiều thành phần kết xuất; vì vậy so sánh tổng thể hai nhánh không cô lập được một biến mobility duy nhất.

### 9.7. Ca O01: hiểu overlap mà không phá bố cục chính

Trên bản sao level baked, bố trí một vùng thử riêng với nhiều Stationary Light ảnh hưởng chung một mesh Static. Ghi radius và mobility, build khi cần, dùng Stationary Light Overlap view mode để nhận diện cảnh báo. Không biến level bàn giao chính thành một scene đầy overlap chỉ để giữ lại ví dụ lỗi.

Kỳ vọng học tập là phát hiện cơ chế giới hạn và lưu một ví dụ có cảnh báo, sau đó giảm phạm vi hoặc thay thiết kế để xử lý. Không yêu cầu tăng đèn đến một con số cố định rồi khẳng định engine sẽ luôn đánh dấu đúng Actor thứ năm. Quan hệ ảnh hưởng và cơ chế đang dùng mới quyết định kết quả quan sát.

Nếu phiên bản/renderer dùng cơ chế bóng khác làm ca không có biểu hiện như mô tả tài liệu Lightmass, ghi điều kiện đó và không coi nó là phản chứng cho mọi dự án Stationary.

### 9.8. Mẫu dòng bằng chứng

```text
CaseId: B02
ProjectCopy: Museum_Baked
EngineVersion: chưa điền
Camera: CAM_Review, transform ghi trong inventory
Exposure: Manual, giá trị đã khóa ghi trong config
Precondition: B01 chưa chạy
Action: 1 -> 2 -> 0, mỗi lần chụp sau khi cảnh ổn định
Expected: tham số/direct B đổi; B không di chuyển
Observed: NOT RUN
Evidence: chưa có
Result: NOT RUN
Performance: NOT MEASURED
```

Chỉ thay Result thành PASS nếu bằng chứng thực sự kiểm tra đúng kỳ vọng. Một ảnh duy nhất không chứng minh chu trình reset. Một ảnh graph không chứng minh runtime. Một ảnh runtime không tự chứng minh mobility nếu thiếu inventory đi cùng.

## 10. Nghiệm thu artifact bằng bằng chứng

| Mã | Tiêu chí | Bằng chứng cần có |
|---|---|---|
| AC01 | Đúng cấu trúc phòng và inventory | Level, label, transform, material |
| AC02 | Loại nguồn có lý do | Yêu cầu và lựa chọn cho từng đèn |
| AC03 | Mobility khớp hành vi | Bảng nguồn/receiver và graph |
| AC04 | Nhánh baked hợp lệ | Config, build, cảnh báo, reopen |
| AC05 | Preset B hoạt động khi chạy | Hai trạng thái và reset cùng camera |
| AC06 | C đổi vị trí đúng | Hai vị trí runtime và reset |
| AC07 | Không nhầm exposure | Hồ sơ exposure và view target |
| AC08 | Dynamic có điều kiện | Config và ca riêng hoặc blocker |
| AC09 | Không bịa hiệu năng | Số đo thật hoặc NOT MEASURED |
| AC10 | Mở lại được | Level, asset phụ thuộc, hướng dẫn input |

Baked và dynamic có thể được nghiệm thu ở trạng thái khác nhau. Nếu một nhánh đạt và nhánh kia bị chặn, không tổng hợp thành “mọi đường ánh sáng đã xác nhận”.

Bản quyết định cuối nên giải thích được lựa chọn lẫn giới hạn:

- **A — Point + Static trong baked:** nguồn cục bộ không đổi; cần lightmap hợp lệ, không dùng lựa chọn này làm bằng chứng cho Lumen GI.
- **B — Spot + Stationary trong baked:** vùng nhấn cố định với hai preset direct; nếu yêu cầu indirect khớp từng preset thì phải đánh giá lại.
- **C — Spot + Movable:** cùng nguồn phải chuyển giữa hai vị trí; bóng và GI vẫn phải kiểm tra trên renderer đích.
- **Rect trần — Static trong baked, Movable trong bản dynamic của bài:** giữ vai trò ô trần nhưng thay đường cung cấp ánh sáng; không hứa hình dạng bóng giống nhau.

Nếu yêu cầu đổi, quyết định cũng có thể đổi. Đừng giữ Static chỉ vì đã tốn công bake; cập nhật hợp đồng và lưu lý do thay đổi.

### 10.1. Bàn giao từ yêu cầu đến lần mở lại

Một hồ sơ đầy đủ nối được yêu cầu ban đầu với đúng level và đúng ca kiểm tra. Dùng bảng sau như mục lục bàn giao, không như bảng kết quả đã đạt:

| Chặng | Đầu vào và thao tác của người học | Đầu ra để reviewer kiểm | Khi chưa đủ bằng chứng |
|---|---|---|---|
| Chốt hợp đồng | Phân loại transform, tham số, receiver cho A/B/C/Rect | Inventory bốn nguồn, mobility và lý do; ghi riêng cấu hình hai nhánh | Chưa rõ yêu cầu thì chưa chốt lựa chọn |
| Dựng artifact | Tạo room, vật liệu, camera, đèn và graph theo mục 6–8 | Level đã lưu cùng asset phụ thuộc và hướng dẫn phím 0–3 | Có thiết kế nhưng chưa dựng thì ghi rõ phần chưa thực hiện |
| Kiểm chứng từng nhánh | Đối chiếu gate, rồi thực hiện các ca mục 9 khi đủ điều kiện | Hồ sơ config/build, từng dòng Expected–Observed–Evidence–Result và cặp ảnh cùng camera | Chưa chạy là `NOT RUN`; không hỗ trợ là `BLOCKED_CONFIG` |
| Mở lại và rà soát | Reviewer mở đúng bản, đối chiếu inventory, thử reset theo hướng dẫn | Ghi chú tái mở và bảng AC01–AC10 có liên kết bằng chứng | Reference hỏng hoặc thiếu asset thì chưa nghiệm thu phần phụ thuộc |

Trong bản thiết kế của tài liệu này, chưa có artifact Editor hay bằng chứng runtime được tạo ra. Vì vậy dòng mẫu B02 vẫn là `NOT RUN`; phần hiệu năng vẫn là `NOT MEASURED`. Khi người học thực sự bàn giao, mỗi kết luận chỉ được dựa trên ca đã chạy ở đúng nhánh; một bản baked đạt không chứng minh bản dynamic đạt và ngược lại.

## Lỗi thường gặp và cách sửa

### Lỗi 1. Static không thấy đóng góp

**Triệu chứng:** tăng Intensity nhưng nhánh Lumen không có kết quả mong đợi. **Nguyên nhân cần xét:** sai giả định về lightmap. **Hậu quả:** lưu cường độ quá lớn rồi làm hỏng cân sáng khi đổi nhánh. **Xử lý:** kiểm tra GI, build và đúng dự án; trả về seed, chọn đường thử phù hợp rồi kiểm tra lại.

### Lỗi 2. Đổi preset không thấy khác

**Triệu chứng:** bấm phím 2 nhưng ảnh không đổi. **Nguyên nhân cần xét:** input không có focus, reference sai hoặc camera khác. **Hậu quả:** đổi mobility để chữa lỗi graph. **Xử lý:** kiểm tra event và giá trị runtime trước, sau đó mới đánh giá hình ảnh. Print String chỉ chứng minh event được gọi.

### Lỗi 3. Direct đổi nhưng bounce gần màu cũ

**Triệu chứng:** hiện vật đổi màu, một phần nền không theo. **Nguyên nhân cần xét:** indirect baked vẫn thuộc cấu hình build. **Hậu quả:** đánh PASS dù yêu cầu toàn cảnh chưa đạt. **Xử lý:** tách kỳ vọng direct/indirect; nếu cần cập nhật toàn cảnh, xem lại chiến lược GI thay vì tăng Saturation để che.

### Lỗi 4. Tắt icon mà vẫn có sáng

**Triệu chứng:** nguồn “đã tắt” trong Editor nhưng vùng sáng còn. **Nguyên nhân cần xét:** dữ liệu baked, nguồn khác hoặc viewport visibility. **Hậu quả:** quy nhầm ánh sáng còn lại cho GI động. **Xử lý:** dùng bản sao cô lập và build tương ứng; không coi icon viewport là công tắc xóa dữ liệu baked.

### Lỗi 5. Receiver có bóng vụn sau build

**Triệu chứng:** mảng tối không giải thích được bằng hình học. **Nguyên nhân cần xét:** UV, channel, resolution hoặc build cũ. **Hậu quả:** chọn lại loại đèn dù nguồn không sai. **Xử lý:** đọc cảnh báo, kiểm tra receiver rồi mới tăng resolution có mục tiêu. Giữ ảnh trước/sau cùng điều kiện.

### Lỗi 6. Overlap bị bỏ qua như lỗi icon

**Triệu chứng:** Red X hoặc visualization cảnh báo. **Nguyên nhân cần xét:** quan hệ ảnh hưởng và phân bổ kênh. **Hậu quả:** đường bóng khác dự định. **Xử lý:** thu phạm vi theo nhu cầu thật, bố trí lại hoặc đổi giải pháp đã đánh giá; không chỉ ẩn icon rồi nghiệm thu.

## Bài thực hành

Làm trên bản sao level; mỗi bài nộp yêu cầu, quyết định, điều kiện kiểm tra và phần chưa chạy.

### Bài 1. Một bảng mới

Thêm bảng mờ ở sau phòng. Nguồn chiếu có hướng, không đổi sau phát hành; dự án dùng baked hợp lệ. Chọn loại đèn/mobility, giải thích hai phương án không chọn và hai điều phải kiểm sau build.

**Đầu ra:** một dòng quyết định gồm yêu cầu → loại nguồn → mobility → điều kiện hợp lệ, hai lý do loại phương án khác và hai phép kiểm có kết quả đang để `NOT RUN` nếu chưa thực hiện.

### Bài 2. Yêu cầu indirect thay đổi

Thiết kế mới yêu cầu màu ánh sáng phản xạ trên tường cũng đổi rõ theo preset B khi chạy. Vì sao Stationary+baked ban đầu chưa đủ để hứa đạt? Đề xuất nhánh thử có điều kiện và tiêu chí nghiệm thu, không đưa số FPS.

**Đầu ra:** một yêu cầu bổ sung, một cấu hình ứng viên, ca Given–When–Then kiểm tra vùng tường với camera/exposure khóa và cách ghi kết quả khi cấu hình không hỗ trợ.

### Bài 3. Receiver di chuyển

Hiện vật đổi giữa hai vị trí; Spot giữ transform và tham số. Lập hai phương án mobility nguồn/receiver có thể cân nhắc. Chọn một để thử, ghi cách nhận ánh sáng, bóng và giới hạn.

**Đầu ra:** bảng hai phương án, mỗi dòng có nhánh GI, mobility nguồn, mobility receiver, phần cần kiểm; sau đó mô tả một phép thử chỉ đổi vị trí receiver và cách reset.

### Bài 4. So sánh thiếu công bằng

Ảnh A dùng baked, camera gốc, exposure khóa; ảnh B dùng Lumen, camera gần, auto exposure. Nhận xét “B chứng minh Movable nhanh và sáng hơn” sai ở đâu? Nêu bốn vấn đề, thiết kế lại phép thử và liệt kê bằng chứng hiệu năng còn thiếu.

**Đầu ra:** bốn lý do bác bỏ kết luận, bảng biến giữ cố định/biến chủ động đổi, một kết luận giới hạn ở câu hỏi thực sự kiểm tra được và danh sách dữ liệu hiệu năng còn thiếu; không tự điền số đo.

### Bài 5. Giảm overlap

Một bản baked có cảnh báo Stationary overlap. Không tắt toàn bộ bóng chỉ để xóa cảnh báo. Đề xuất ba hướng điều chỉnh và cách giữ yêu cầu. Vì sao “nhìn thấy dưới bốn đèn trong mỗi khu” chưa đủ?

**Đầu ra:** bảng ba phương án với yêu cầu được giữ, rủi ro mới và ca kiểm lại; kèm một lý do phải xem quan hệ ảnh hưởng thay vì chỉ đếm icon trên màn hình.

<details>
<summary>Đáp án gợi ý cho năm bài tập</summary>

**1.** Dòng quyết định có thể là: nguồn cục bộ có hướng, bất biến → Spot → Static → baked được hỗ trợ và dữ liệu build hợp lệ. Point tỏa ra nhiều hướng nên không khớp yêu cầu nhấn bảng bằng chùm; Directional diễn tả nguồn rất xa nên không khớp vị trí cục bộ. Rect có thể đúng nếu thiết kế nguồn đổi, không loại bằng khẩu quyết. Hai phép kiểm là kiểm receiver/UV/channel phù hợp với lightmap và kiểm vùng chiếu sau build dưới camera/exposure đã khóa. Khi chưa dựng hoặc build, ghi `NOT RUN` vì một lập luận thiết kế chưa phải bằng chứng hình ảnh.

**2.** Indirect baked không tự trở thành nghiệm mới theo mỗi preset, nên yêu cầu mới vượt quá lời hứa của cấu hình ban đầu. Có thể xét bản dynamic với GI hỗ trợ: **Given** cấu hình hợp lệ, cùng vùng tường/camera/exposure và các nguồn khác giữ nguyên; **When** người học chọn lần lượt hai preset B và reset; **Then** kiểm tra cả đóng góp trên hiện vật lẫn vùng phản xạ được chỉ định, ghi từng quan sát và bằng chứng thay vì chỉ chụp hiện vật. Nếu không hỗ trợ thì `BLOCKED_CONFIG`; nếu chưa chạy thì `NOT RUN`. Không coi tên Lumen hay một đề xuất cấu hình là kết quả đã quan sát.

**3.** Receiver cần Movable cho thao tác đã định, không buộc nguồn phải di chuyển. Hai dòng có thể là baked/Stationary/Movable và dynamic/Movable/Movable, lần lượt ghi điều kiện hỗ trợ của nhánh và phần direct, bóng, indirect phải kiểm. Nguồn Movable ở phương án thứ hai không có nghĩa nó bắt buộc chuyển động. Chỉ đổi vị trí receiver giữa hai mốc đã ghi, giữ nguồn và camera, rồi reset receiver về mốc đầu; vì vậy có thể truy nguyên khác biệt theo ca đó. Không lấy lightmap của receiver bất động làm bằng chứng cho vật động.

**4.** Bốn vấn đề tối thiểu là đổi GI, đổi camera, đổi exposure và dùng ảnh tĩnh để suy ra tốc độ. Cơ chế bóng và cấu hình đích cũng chưa được xác nhận. Nếu thử preset, giữ cùng nhánh, camera, exposure, hình học và vật liệu; chỉ đổi trạng thái nguồn cần hỏi. Nếu so chiến lược, ghi là so toàn hệ thống. Kết luận hình ảnh chỉ được giới hạn theo ca có bằng chứng; nhận định hiệu năng còn thiếu cấu hình đích, phương pháp đo, điều kiện chạy tương đương và số đo thực tế. Khi chưa có chúng, vẫn là `NOT MEASURED`, không quy chênh lệch cho mobility.

**5.** Ba hướng là thu attenuation theo nhu cầu thật, bố trí lại để giảm quan hệ ảnh hưởng, hoặc chuyển nguồn bất biến sang phương án baked thích hợp sau khi xét yêu cầu. Rủi ro tương ứng là mất vùng cần chiếu, đổi bố cục bóng hoặc mất khả năng đổi tham số runtime; vì vậy mỗi dòng phải nêu cách giữ vùng chiếu/hành vi bắt buộc. Kiểm lại build, visualization/cảnh báo và các ca hình ảnh bị tác động. Overlap không được xác định từ số icon thấy qua camera: nguồn ngoài khung hình hoặc quan hệ phân bổ kênh vẫn có thể ảnh hưởng receiver.

</details>

## Câu hỏi tự kiểm tra

1. Tên StaticMeshActor có chứng minh hiện vật bất động không?
2. Đổi màu trong Editor có chứng minh khả năng runtime không?
3. Hai Spot có bắt buộc cùng mobility không?
4. Nguồn đứng yên trong Lumen có nên mặc định Static không?
5. Hiện vật đổi màu có chứng minh toàn bộ indirect cập nhật không?
6. Khi nào BLOCKED_CONFIG đúng hơn PASS?

<details>
<summary>Giải thích sáu câu tự kiểm tra</summary>

1. Không; phải kiểm tra component mobility và hành vi đã thiết kế.
2. Không; cần ca runtime đúng reference, cấu hình và hợp đồng nguồn.
3. Không; loại nguồn mô tả hình dạng, mobility mô tả khả năng thay đổi.
4. Không; phải xét đường GI, không dựa vào lightmap Static cho nhánh Lumen GI.
5. Không; direct và indirect có thể có cơ chế cập nhật khác nhau. Cần phép thử đúng mục tiêu.
6. Khi cấu hình, nền tảng hoặc loại level chặn phép thử. Báo đúng blocker tốt hơn một PASS không có bằng chứng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Ghi engine version thực tế, không nhầm với mốc tài liệu.
- [ ] Tách yêu cầu transform nguồn, tham số nguồn và receiver.
- [ ] Mỗi nguồn có label, loại, mobility và lý do.
- [ ] Baked/dynamic có hồ sơ và bằng chứng riêng.
- [ ] Phòng, hiện vật, vật liệu, camera đúng inventory.
- [ ] Exposure, view target và override được ghi rõ.
- [ ] Lightmap và build được kiểm thay vì chỉ xem preview.
- [ ] Graph là trạng thái rời rạc, không Tick hoặc loop.
- [ ] B đổi preset; C đổi vị trí; reset xác định.
- [ ] Ca receiver động ghi mobility nguồn/receiver riêng.
- [ ] Cảnh báo overlap được xử lý, không chỉ ẩn.
- [ ] Mỗi ca có kỳ vọng, quan sát và bằng chứng.
- [ ] Chưa chạy ghi NOT RUN; chưa đo ghi NOT MEASURED.
- [ ] Reviewer mở lại level và làm theo input được.

Khi yêu cầu đổi, cập nhật hợp đồng trước; khi hình ảnh sai, tách biến trước; khi nói về chi phí, đo trước.

## Tài liệu tham khảo

Các trang đã được đối chiếu ở tài liệu UE 5.6; chọn lại đúng phiên bản khi dùng engine khác.

- [Epic — Light Types and Their Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/light-types-and-their-mobility-in-unreal-engine?application_version=5.6).
  Tra vai trò của từng dạng nguồn và mối quan hệ giữa loại đèn với mobility.
- [Epic — Static Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-light-mobility-in-unreal-engine?application_version=5.6).
  Tra điều kiện ánh sáng tính trước và các yếu tố lightmap cần kiểm ở nhánh baked.
- [Epic — Stationary Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/stationary-light-mobility-in-unreal-engine?application_version=5.6).
  Tra phần direct/indirect, thay đổi tham số và giới hạn overlap của nguồn Stationary.
- [Epic — Movable Light Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/movable-light-mobility-in-unreal-engine?application_version=5.6).
  Tra khả năng đổi thuộc tính của nguồn động và các điều kiện tạo bóng cần cân nhắc.
- [Epic — Lumen Global Illumination and Reflections](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6).
  Tra cách bật Lumen, quan hệ với lightmap và điều kiện dùng nguồn không Static.
- [Epic — Directional Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/directional-lights-in-unreal-engine?application_version=5.6).
  Tra vai trò hướng của nguồn rất xa, tránh chọn theo vị trí một bóng đèn cục bộ.
- [Epic — Point Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6).
  Tra phạm vi ảnh hưởng, dạng tỏa quanh vị trí và các thuộc tính nguồn Point.
- [Epic — Spot Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/spot-lights-in-unreal-engine?application_version=5.6).
  Tra hướng chiếu cùng Inner/Outer Cone để kiểm soát vùng nhấn của Spot.
- [Epic — Rectangular Area Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/rectangular-area-lights-in-unreal-engine?application_version=5.6).
  Tra kích thước mặt nguồn và khác biệt theo mobility, không đồng nhất mọi đường tạo bóng.
- [Epic — Auto Exposure](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6).
  Tra Manual exposure, thông số camera và các override cần khóa khi so sánh.
