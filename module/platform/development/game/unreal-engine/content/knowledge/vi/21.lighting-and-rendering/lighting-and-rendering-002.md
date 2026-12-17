# Phân biệt ánh sáng trực tiếp, gián tiếp và phản xạ

> **Trọng tâm:** Đừng phân loại ánh sáng chỉ bằng câu “chỗ sáng là trực tiếp, chỗ tối là gián tiếp”. Hãy xác định đường truyền năng lượng, loại đáp ứng của bề mặt và cách renderer xấp xỉ đường truyền đó. Bài thực hành dựng một góc bảo tàng ảo có thẻ màu nhám, một mái che và hai quả cầu phản chiếu, dưới nguồn sáng dịu cố định. Không có nhấp nháy hay điều khiển theo thời gian.
>
> **Nguyên tắc cốt lõi:** Trực tiếp/gián tiếp mô tả đường năng lượng tới bề mặt; khuếch tán/specular mô tả đáp ứng của bề mặt đó. Một cặp ảnh chỉ hỗ trợ kết luận trong những điều kiện đã kiểm soát, không tự tách định lượng các thành phần vật lý.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ đường đi nguồn → bề mặt → người quan sát và phân biệt đường có thêm một hoặc nhiều lần tương tác.
2. Giải thích vì sao highlight trực tiếp và ảnh môi trường phản chiếu đều là đáp ứng specular nhưng không đồng nghĩa.
3. Phân biệt màu vật liệu, màu ánh sáng và màu hắt từ một bề mặt khác.
4. Dựng một fixture Editor có thẻ được chiếu trực tiếp, thẻ bị chắn trực tiếp và cặp cầu có độ nhám khác nhau.
5. Tạo cặp đối chứng chỉ thay một biến, ghi lại điều kiện quan sát và biết lúc nào không được kết luận.
6. Nhận diện giới hạn của phép so sánh ảnh đã qua exposure, tonemapping và xấp xỉ Lumen.
7. Bàn giao level, vật liệu, bảng trạng thái và tiêu chí nghiệm thu mà người khác có thể dựng lại.

Trong phát triển trò chơi Unreal Engine với Blueprint và C++, ánh sáng giúp đọc hình khối và chất liệu. Nhưng ảnh đẹp chưa chứng minh người dựng hiểu thành phần tạo ra nó. Phân biệt đúng giúp kiểm tra cảnh và đặt câu hỏi đo hiệu năng ở bước sau.

**Phạm vi phiên bản:** quy trình được thiết kế cho Unreal Engine **5.6**, dự án desktop dùng deferred renderer và Lumen; đây không phải hướng dẫn mobile, VR, Path Tracer hay dựng ánh sáng bằng Lightmass. Các đường dẫn tài liệu cuối bài được ghim phiên bản 5.6. Khi dùng phiên bản khác, phải ghi rõ thay đổi giao diện và hỗ trợ tính năng trước khi đối chiếu.

**Trạng thái bằng chứng:** tài liệu là thiết kế bài thực hành, không kèm dự án Unreal đã được mở hay ảnh do engine kết xuất. Toàn bộ ca nghiệm thu hiện là **NOT RUN**; thời gian khung hình, bộ nhớ và chất lượng trên thiết bị là **NOT MEASURED**. Những mục ghi “kỳ vọng” là dự đoán để người học kiểm tra, không phải kết quả đã thu được.

## 1. Ba từ quen thuộc nhưng không nằm trên cùng một trục phân loại

### 1.1. Trực tiếp và gián tiếp nói về đường truyền

Gọi nguồn là L, bề mặt đang xét là X và mắt hoặc camera là E. Đường L → X → E là một mô hình trực tiếp: ánh sáng từ nguồn tới X mà chưa nảy trên một bề mặt trung gian. Trên X có thể có cả đáp ứng khuếch tán và đáp ứng gương. Một bức tường sơn sáng đều và một highlight nhỏ trên quả cầu có thể cùng nhận năng lượng trực tiếp từ một đèn.

Đường L → A → X → E có thêm bề mặt A trước khi năng lượng tới X. Đối với X, phần năng lượng đó là gián tiếp. A có thể làm đổi phân bố hướng và màu phổ của ánh sáng tới X. Trong diễn giải nhập môn này, mũi tên chỉ quan hệ truyền năng lượng, không phải các tia thật được vẽ hay đếm bởi Unreal.

Đếm tương tác phải nêu rõ **bề mặt đích**. Ánh sáng chiếu thẳng vào tấm màu là trực tiếp đối với tấm màu. Khi một phần năng lượng từ tấm màu tới thẻ trắng nằm dưới mái che, nó trở thành gián tiếp đối với thẻ. Cùng một nguồn ban đầu nhưng hai điểm nhận khác nhau.

### 1.2. Khuếch tán và specular nói về đáp ứng bề mặt

Sơn nhám phân bố ánh sáng rộng hơn; bề mặt bóng có đáp ứng tập trung nên dễ nhận hình nguồn hoặc môi trường. Đây là trực giác về mô hình, không chia mọi vật thật thành hai loại lý tưởng.

Từ “phản xạ” trong vật lý rộng hơn từ “reflection” thường dùng trong công việc dựng cảnh. Bức tường nhám cũng phản xạ ánh sáng. Nhưng trong giao tiếp đồ họa thời gian thực, “reflection” thường chỉ ảnh môi trường hoặc thành phần specular gián tiếp. Bài dùng **phản xạ môi trường** khi nói về nhóm thứ hai, để không biến khuếch tán thành một hiện tượng không liên quan tới phản xạ.

| Câu hỏi | Trục phân loại | Ví dụ trong fixture |
|---|---|---|
| Năng lượng tới thẻ có đi qua bề mặt khác không? | Trực tiếp / gián tiếp | Thẻ ngoài mái che so với thẻ dưới mái |
| Bề mặt phân bố năng lượng theo hướng ra thế nào? | Khuếch tán / specular | Thẻ nhám so với cầu bóng |
| Ảnh đang dùng kỹ thuật nào để xấp xỉ? | Renderer / thuật toán | Lumen GI, Lumen Reflections |
| Màn hình làm tín hiệu trông thế nào? | Hiển thị / hậu kỳ | Exposure cố định, tonemapper giữ nguyên |

Không được lấy một hàng làm câu trả lời cho hàng khác. “Dùng Lumen” không nói rằng mọi pixel là gián tiếp; “roughness cao” không chứng minh không có trực tiếp; “trông sáng hơn” không tự cho biết năng lượng tăng bao nhiêu.

### 1.3. Highlight không đủ để gọi là ảnh phản chiếu môi trường

Nếu nhìn thấy một mảng sáng hình chữ nhật trên cầu khi Rect Light tồn tại, đó có thể là highlight do chính nguồn gây ra. Nếu nhìn thấy tấm màu hoặc mảng tường trong cầu, đó là ứng viên cho phản xạ môi trường. Một pixel có thể chứa nhiều đóng góp, nên phân biệt này là cách đặt giả thuyết, không phải phương pháp tách tuyệt đối từng photon bằng mắt.

Ở góc nhìn khác, highlight thay đổi vị trí trên cầu là bình thường. Sự thay đổi theo góc không tự chứng minh lỗi SSR hay lỗi Lumen. Muốn quy trách nhiệm cho một kỹ thuật, cần đối chứng cài đặt và kiểm tra biểu diễn cảnh.

## 2. Mô hình đọc cảnh trước khi mở Details

Hãy đặt ba câu hỏi theo thứ tự:

- **Nguồn nào đang cấp năng lượng?** Kiểm tra đèn, môi trường trời và vật liệu phát sáng, thay vì chỉ đếm Actor có biểu tượng bóng đèn.
- **Vật nào nhìn thấy nhau về mặt hình học?** Một tấm chắn có thể cắt đường trực tiếp nhưng vẫn cho phép đường gián tiếp đi quanh mép.
- **Camera nhận đáp ứng nào của vật liệu?** Với một cầu bóng, hướng nhìn quan trọng; với thẻ nhám, vùng màu rộng dễ so sánh hơn nhưng vẫn chịu hậu kỳ.

Trong fixture, chúng ta cố ý loại bỏ nhiều nguồn phụ. Chỉ có một Rect Light Movable. Không có Sky Light, Directional Light, Sky Atmosphere, sương, vật liệu emissive hay Reflection Capture được thêm thủ công. Điều này không biến renderer thành mô phỏng quang học hoàn hảo. Nó chỉ giúp danh sách giả thuyết ngắn hơn.

Sơ đồ sau nối khái niệm, hành động và bằng chứng. Các nhánh cuối đều quay về bước khôi phục, tránh vô tình dùng trạng thái chẩn đoán làm sản phẩm bàn giao.

```mermaid
flowchart TD
    A["Nhận đề: ba loại đóng góp"] --> B["Chốt UE 5.6 và desktop deferred"]
    B --> C["Kiểm tra Lumen và distance fields"]
    C --> D{"Điều kiện có hợp lệ?"}
    D -- Không --> E["Ghi BLOCKED, không đổi renderer ngầm"]
    D -- Có --> F["Dựng phòng và một nguồn cố định"]
    F --> G["Tạo thẻ trực tiếp và thẻ dưới mái"]
    G --> H["Tạo tấm màu cùng hai cầu"]
    H --> I["Khóa camera, exposure, hậu kỳ"]
    I --> J["Lưu trạng thái nền S0"]
    J --> K["Quan sát thẻ A và B"]
    J --> L["Đối chứng màu tấm hắt"]
    J --> M["Đối chứng roughness cầu"]
    J --> N["Đối chứng phương thức reflection"]
    K --> O["Ghi kỳ vọng và quan sát riêng"]
    L --> O
    M --> O
    N --> O
    O --> P{"Đủ bằng chứng để kết luận?"}
    P -- Chưa --> Q["Kiểm tra hình học và biểu diễn Lumen"]
    Q --> O
    P -- Đủ --> R["Viết kết luận có giới hạn"]
    R --> S["Khôi phục S0"]
    S --> T["Lưu level, vật liệu và hồ sơ"]
    E --> T
```

## 3. Lumen trong bài này giải quyết phần nào?

Về thuật ngữ của Epic, Lumen GI xử lý chiếu sáng khuếch tán gián tiếp, trong đó có hiện tượng màu từ một bề mặt hắt sang bề mặt lân cận. Lumen Reflections xử lý phản xạ specular gián tiếp. Hai mục lựa chọn nằm riêng trong Rendering. Khi bật Lumen, đóng góp static đã tính sẵn không phải đường ánh sáng đang dùng cho bài này. [Lumen Global Illumination and Reflections, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6)

Điều đó dẫn tới một cách đọc thực dụng:

- Thẻ dưới mái che là nơi đặt câu hỏi về ánh sáng gián tiếp khuếch tán.
- Cầu bóng là nơi đặt câu hỏi về hình môi trường xuất hiện trong đáp ứng specular.
- Vùng sáng trên thẻ ngoài mái che là mốc giúp phát hiện nguồn chưa hoạt động hoặc exposure sai.
- Cả ba có thể cùng thay đổi khi tắt nguồn; thao tác đó không phải phép tách riêng ba thành phần.

Bài chọn nhánh software tracing cho một cảnh nhỏ chỉ dùng Static Mesh đục đơn giản, không đòi gương hoàn hảo. Không bật hardware ray tracing chỉ để “đẹp hơn” rồi so với ảnh software như thể chỉ roughness đã đổi. Nếu môi trường học chỉ hỗ trợ một cấu hình khác, lập hồ sơ biến thể riêng; không đánh dấu cùng một cấu hình nghiệm thu.

Một giới hạn cần biết trước khi dựng: Lumen có biểu diễn cảnh riêng và sử dụng thông tin trên màn hình. Các mặt thiếu phủ Surface Cache có thể gây vấn đề; một phòng gộp thành một mesh phức tạp không tương đương nhiều mảnh tường đơn giản. Các chế độ xem Lumen Scene, Surface Cache và Reflection View là công cụ đặt câu hỏi, không phải nhãn trực tiếp/gián tiếp cho từng pixel. [Lumen Technical Details, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.6)

Không suy ra “thấy đúng trong Lit là Lumen Scene chắc chắn đúng”. Cũng không suy ra “Surface Cache có màu khác ảnh Lit là sai”: hai chế độ có mục đích khác nhau. Ghi tên chế độ xem đi cùng ảnh là một phần của bằng chứng.

## 4. Sản phẩm mẫu: MuseumLightKinds

### 4.1. Đầu vào và đầu ra

**Đầu vào:** một dự án Blank desktop UE 5.6, không cần Starter Content, quyền chỉnh Project Settings trong dự án thực hành riêng, các Basic Shapes của engine. Không sửa dự án sản xuất chỉ để làm thí nghiệm này.

**Đầu ra bắt buộc:**

- Một level `/Game/MuseumLightKinds/Maps/L_MuseumLightKinds`.
- Một master material đục Default Lit và sáu material instance nêu ở phần sau.
- Hình học bảo tàng nhỏ được đặt bằng tọa độ, không cần mô hình tải từ ngoài.
- Một Rect Light và một Post Process Volume kiểm soát chung.
- Hai Camera Actor có danh tính và góc nhìn cố định.
- Hồ sơ trạng thái S0–S5, bảng ca nghiệm thu và kết luận giới hạn.
- Bản ghi những phép quan sát chưa chạy; không tự điền PASS bằng dự đoán.

Không cần Character, input mapping, C++, Blueprint Tick hay hệ thống UI cho sản phẩm này. Quy trình Editor là artifact hoàn chỉnh: nhận đầu vào, áp dụng cấu hình, quan sát theo ca, trả trạng thái về nền và lưu đầu ra. Thêm gameplay không làm phép phân biệt ánh sáng chính xác hơn.

### 4.2. Cây tài sản và danh tính

```text
/Game/MuseumLightKinds/
  Maps/
    L_MuseumLightKinds
  Materials/
    M_MLK_Surface
    MI_MLK_Neutral
    MI_MLK_Dark
    MI_MLK_Receiver
    MI_MLK_BounceBlue
    MI_MLK_MetalSmooth
    MI_MLK_MetalRough
  Evidence/          (quy ước nhóm nội dung bàn giao, không phải UAsset ảnh tự sinh)
```

Evidence chỉ là quy ước hồ sơ; ghi đường dẫn ảnh thật, không đổi đuôi ảnh thành `.uasset`. Bài không có script tự tạo tài sản.

Tên Actor là khóa nhận diện. Nếu đổi theo chuẩn nhóm, kèm bảng ánh xạ; không để bản duplicate gây nhầm vật thử.

### 4.3. Định nghĩa hoàn tất

Hoàn tất là dựng lại được điều kiện, xác định biến đổi, có quan sát thật và phục hồi S0. Không yêu cầu ảnh giống từng pixel, mức FPS hay tỷ lệ sáng cố định. Nền tảng không hỗ trợ thì ghi **BLOCKED kèm nguyên nhân**, không PASS thực hành.

### 4.4. Luồng đầu-cuối và cổng bàn giao

Người dựng nhận project trống, xác nhận cổng phiên bản/renderer, dựng hình học và vật liệu đúng bảng, khóa camera/hậu kỳ rồi tạo S0. Sau đó mỗi ca S1–S5 bắt đầu độc lập từ S0, tạo hồ sơ trước/thay đổi/khôi phục và quay lại S0 trước ca khác. Đầu ra được chuyển cho người kiểm tra gồm level, sáu instance, master material, manifest, bằng chứng có mã lượt và kết luận phân biệt đường truyền với tên thuật toán. Sáu lý do thiết kế và đánh đổi ở mục 11 giải thích vì sao không thay sản phẩm này bằng hai ảnh “đẹp hơn”.

Bảng dưới là **quy tắc quyết định đề xuất**, không phải kết quả chạy. Người nhận áp dụng theo hồ sơ thật; không tự đổi toàn bộ AC thành PASS chỉ vì đã nhận đủ file.

| Điều kiện đọc được từ hồ sơ | Quyết định | Việc cần làm trước bước tiếp |
|---|---|---|
| Chưa dựng hoặc chưa thực hiện ca | NOT RUN | Giữ cột quan sát chưa chạy; không kết luận chất lượng |
| Thiếu nhánh Lumen/renderer cần thiết hoặc không có lựa chọn Method yêu cầu | BLOCKED cho ca liên quan | Ghi bản engine, cấu hình, ảnh giao diện; giữ bài gốc và lập biến thể riêng nếu được thống nhất |
| Cặp ảnh đổi cả camera/exposure hoặc B không nhìn thấy | INCONCLUSIVE | Không dùng cặp để chứng minh đường năng lượng; sửa điều kiện và tạo mã lượt mới |
| Kiểm tra lưu lại cho thấy nguồn tắt hoặc method còn ở S4 | FAIL yêu cầu phục hồi | Đưa đúng field về S0, Save, mở lại và kiểm tra lại bước bàn giao |
| Đã kiểm tra mọi tiêu chí, đủ bằng chứng và S0 mở lại đúng | Chấp nhận artifact trong phạm vi đã ghi | Kèm giới hạn; không suy thành chứng nhận hiệu năng hay hỗ trợ mọi thiết bị |

**Nhánh biên cần giữ:** nếu S1 được làm đúng nhưng B không đổi rõ, bàn giao cặp đó dưới nhãn “chưa đủ tín hiệu để xác nhận tác động màu panel trong điều kiện này”. Không thêm đèn dưới mái, đổi exposure hay tăng cường độ rồi ghép với ảnh cũ. Người nhận chọn một kế hoạch thử bổ sung với baseline mới, không chỉnh lại lịch sử quan sát để hợp giả thuyết.

**Biên bản bàn giao tối thiểu:** ghi người dựng và người nhận thực tế, mã lượt, đường dẫn level/material, manifest đi kèm, danh sách AC đã kiểm tra, AC chưa chạy/bị chặn, trạng thái khôi phục và kết luận được phép sử dụng. Khi chưa có người chạy, các thông tin kết quả vẫn là NOT RUN; một hướng dẫn đầy đủ không thay thế một phiên nghiệm thu thật.

## 5. Chuẩn bị dự án và khóa biến quan sát

### 5.1. Cổng kiểm tra trước khi dựng

Tạo dự án thực hành Blank, chọn desktop và không thêm Starter Content. Mở Project Settings, tìm các mục sau bằng ô tìm kiếm nếu bố cục giao diện khác. Ghi lại giá trị thực tế vào hồ sơ, không chỉ ghi “mặc định”.

| Mục | Giá trị của fixture | Nếu không đạt |
|---|---|---|
| Engine | UE 5.6, ghi thêm số bản vá | Dừng đối chiếu phiên bản |
| Rendering path | Desktop deferred; Forward Shading tắt | Không dùng kết quả làm cùng fixture |
| Dynamic Global Illumination Method | Lumen | Sửa trong dự án thực hành, ghi thay đổi |
| Reflection Method | Lumen | Kiểm tra lại trước ca S0 |
| Generate Mesh Distance Fields | Bật | Khởi động lại khi Editor yêu cầu |
| Use Hardware Ray Tracing when available | Tắt cho nhánh bài này | Không trộn với kết quả nhánh khác |
| Scalability | Epic làm mốc cấu hình | Ghi giá trị thật, không suy ra tốc độ |
| Preview platform | Desktop đang dùng | Không chuyển sang mobile preview giữa ca |

Kiểm tra phần cứng/RHI phù hợp nhánh đã chọn. Không phải mọi máy mở được Editor đều đáp ứng fixture. Nếu thiếu hỗ trợ, ghi BLOCKED, không đổi phương thức ngầm. Lưu và restart khi được yêu cầu; chờ tác vụ nền hoàn tất, không dùng một số giây cố định cho mọi máy.

### 5.2. Tạo level sạch

Tạo Empty Level, lưu đúng tên và kiểm tra Outliner. Bỏ nguồn, bầu trời, volume của template khỏi level thực hành; không chỉ ẩn bằng con mắt rồi bỏ quên.

Thêm các Basic Shapes từ Place Actors. Cube chuẩn có cạnh 100 cm và Sphere chuẩn có đường kính 100 cm là giả định hình học của bảng dưới. Nếu nguồn mesh khác, dùng kích thước mong muốn ở cột cuối để tính lại scale; không giữ scale rồi mặc nhiên cho rằng kích thước giống nhau.

Mọi tọa độ tính bằng centimet. Trục Z hướng lên. Trong bảng quay, **RX, RY, RZ là các ô X, Y, Z trong Details**; chúng tương ứng roll, pitch, yaw, đơn vị độ. Tách rõ quy ước này để không nhập nhầm pitch vào ô X.

### 5.3. Camera và hậu kỳ không phải biến thử

Thêm một Post Process Volume tên `PP_MLK_Control`:

- Infinite Extent (Unbound) bật, Blend Weight bằng 1, Enabled bật.
- Priority bằng 100 trong level chỉ có một volume của bài.
- Exposure Metering Mode chọn Manual và đánh dấu override của mục đó.
- Apply Physical Camera Exposure tắt, Exposure Compensation đặt 0 và bật override tương ứng.
- Bloom Intensity, Vignette Intensity, Motion Blur Amount và Chromatic Aberration Intensity đặt 0 với override tương ứng nếu có.
- Không thêm LUT hoặc Post Process Material; không đổi Film/Color Grading giữa các ca.
- Giữ Local Exposure cùng một bộ giá trị trong toàn bộ ca và chép bộ giá trị thật vào hồ sơ. Không diễn giải RGB ảnh cuối là phép đo tuyến tính.
- Không đặt override GI/reflection ngoài những mục được nêu trong bảng trạng thái. Khi cần thử, dùng đúng mục Method trong volume này và ghi rõ override.

Exposure Manual không tự đuổi theo độ sáng cảnh. Kiểm tra cả tùy chọn vật lý camera và EV override của viewport để không dùng đường phơi sáng khác dự định. [Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6)

Viewport dùng cài đặt cảnh, không có EV100 override chưa ghi. Camera Actor có Post Process Blend Weight = 0; nếu dùng loại camera khác phải xác nhận mọi override.

Post Process Volume ảnh hưởng ngoài giới hạn hình học khi bật Unbound; nhiều volume có thể trộn hoặc ưu tiên lẫn nhau. Đây là lý do fixture chỉ có một volume kiểm soát và một danh mục Actor rõ ràng. [Post Process Effects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/post-process-effects-in-unreal-engine?application_version=5.6)

Nếu cần, hiệu chỉnh Exposure Compensation **một lần trước khi đóng băng S0**, ghi giá trị và giữ cho mọi ca. Đổi sau S0 làm mất hiệu lực cặp cũ; không chỉnh mỗi ca cho đẹp.

## 6. Dựng hình học: mỗi vật có một vai trò

### 6.1. Bảng transform đầy đủ

Tất cả Cube trong bảng có rotation bằng (0, 0, 0). Chúng là các Static Mesh Actor riêng, dùng vật liệu ở phần 7. Để Mobility của mesh là Static trong fixture Editor không chuyển động; điều này không đồng nghĩa dùng đèn Static hay lightmap.

| Actor | Mesh | Location XYZ | Scale XYZ | Kích thước mong muốn |
|---|---|---|---|---|
| SM_MLK_Floor | Cube | (0, 40, -10) | (10, 8, 0.2) | 1000 × 800 × 20 |
| SM_MLK_BackWall | Cube | (0, 360, 170) | (10, 0.2, 3.4) | 1000 × 20 × 340 |
| SM_MLK_LeftWall | Cube | (-510, 40, 170) | (0.2, 8, 3.4) | 20 × 800 × 340 |
| SM_MLK_Baffle | Cube | (0, 0, 160) | (3, 2, 0.2) | 300 × 200 × 20 |
| SM_MLK_Direct_A | Cube | (-260, -90, 25) | (1.2, 1.2, 0.1) | 120 × 120 × 10 |
| SM_MLK_Shaded_B | Cube | (0, 0, 25) | (1.2, 1, 0.1) | 120 × 100 × 10 |
| SM_MLK_BouncePanel | Cube | (0, 180, 110) | (2.6, 0.2, 1.8) | 260 × 20 × 180 |
| SM_MLK_Pedestal_Front | Cube | (250, -110, 10) | (1.2, 1.2, 0.2) | 120 × 120 × 20 |
| SM_MLK_Pedestal_Back | Cube | (250, 70, 10) | (1.2, 1.2, 0.2) | 120 × 120 × 20 |
| SM_MLK_Sphere_Front | Sphere | (250, -110, 70) | (1, 1, 1) | Đường kính 100 |
| SM_MLK_Sphere_Back | Sphere | (250, 70, 70) | (1, 1, 1) | Đường kính 100 |

Floor có mặt trên ở Z = 0; hai thẻ có mặt trên ở Z = 30; bệ cầu có mặt trên ở Z = 20. Cầu chạm bệ theo thiết kế, không lơ lửng. Mái che trải X từ -150 tới 150, Y từ -100 tới 100, Z từ 150 tới 170. Không đặt thêm chân bàn vì chúng tạo đường che khuất và vật hắt mới không cần cho câu hỏi của bài.

Hai vách chỉ tạo ngữ cảnh bảo tàng mở. Phía trước và bên phải để hở cho camera; không có trần. Đây không phải căn phòng kín, không nên mô tả mức sáng của nó như kết quả đo một phòng tiêu chuẩn.

### 6.2. Nguồn sáng cố định

Thêm Rect Light tên `RL_MLK_Key`:

| Thuộc tính | Giá trị khởi tạo |
|---|---|
| Location | (-120, -20, 300) |
| Rotation RX, RY, RZ | (0, -90, 0) |
| Mobility | Movable |
| Intensity Units | Lumens |
| Intensity | 600 |
| Light Color | Trắng, không tint |
| Use Temperature | Tắt |
| Attenuation Radius | 1000 cm |
| Source Width / Source Height | 80 / 50 cm |
| Cast Shadows | Bật |
| Indirect Lighting Intensity | 1 |
| Specular Scale | 1 |
| Source Texture / IES / Light Function | Không có |
| Animation / Sequencer / Blueprint điều khiển | Không có |

Với rotation trên, kiểm tra mũi tên hướng phát của Rect Light chỉ xuống theo -Z. Không suy hướng chỉ từ hình chữ nhật biểu tượng. Nguồn này không thay cường độ theo thời gian và không dùng hiệu ứng phát sáng nhấp nháy.

Rect Light có hướng phát theo local +X và kích thước hình chữ nhật ảnh hưởng highlight. Hành vi diện tích phụ thuộc Mobility; không được hứa rằng tăng Source Width sẽ luôn tạo đúng một bóng mềm vật lý theo cùng cách ở mọi cấu hình. Chọn Movable ở đây để không đưa light build vào bài, không phải để tuyên bố lựa chọn này nhanh nhất. [Rectangular Area Lights, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/rectangular-area-lights-in-unreal-engine?application_version=5.6)

600 lumen là **dữ kiện thiết kế fixture**, không phải mức sáng đã được kiểm định hay khuyến nghị đèn ngoài đời. Nếu cần đọc ảnh dễ hơn, dùng bước hiệu chỉnh exposure trước S0. Không bổ sung một đèn phụ dưới mái để “sửa” mục đang dùng để nghiên cứu gián tiếp.

### 6.3. Hai camera kiểm soát

| Actor | Location XYZ | Rotation RX, RY, RZ | Field of View | Vai trò |
|---|---|---|---|---|
| CAM_MLK_Overview | (600, -700, 300) | (0, -12.2, 130.6) | 60° | Toàn cảnh A, B, panel và cặp cầu |
| CAM_MLK_Low | (0, -600, 100) | (0, 0, 90) | 50° | Đọc thẻ B bên dưới mái |

Dùng Camera Actor thông thường. Đặt Aspect Ratio 16:9, chụp cùng kích thước viewport trong mỗi cặp. Pilot camera đúng tên, sau đó không kéo chuột để sửa bố cục giữa hai ảnh. Nếu phải đổi transform, lập một cặp thử mới có danh tính camera mới; không dùng ảnh camera mới làm “sau” của ảnh camera cũ.

Góc toàn cảnh là mốc tái lập, không phải cam kết mọi chữ trên một nhãn tưởng tượng đều nhìn thấy. Không cần thêm Text Render Actor vào đường ánh sáng. Người học có thể ghi A, B và P trên bản sao ảnh minh họa, đồng thời giữ bản gốc không chú thích trong hồ sơ.

### 6.4. Kiểm tra đường nhìn bằng tính toán giản lược

Xét tâm nguồn L = (-120, -20, 300), tâm mặt trên thẻ B = (0, 0, 30). Khi đoạn L → B đi qua Z = 170, nó có X xấp xỉ -62.2 và Y xấp xỉ -10.4. Cả hai nằm trong hình chữ nhật mái che. Đó là bằng chứng hình học giản lược rằng đường từ tâm nguồn tới tâm B bị mái chắn.

Với tâm thẻ A = (-260, -90, 30), tại Z = 170 đoạn từ L có X xấp xỉ -187.4, nằm ngoài biên X = -150 của mái. Đường tâm nguồn tới tâm A không bị chính mái này cắt. Vẫn phải kiểm tra không có vật khác chen vào trong level thực.

Chọn điểm P = (0, 170, 180) trên mặt trước vùng cao của tấm màu. Đoạn L → P nằm trên mái khi gần vùng mái; điểm P nằm cao hơn mặt trên mái. Đoạn P → B khi đi qua Y = 100 có Z xấp xỉ 118.2, thấp hơn đáy mái Z = 150. Vì thế tồn tại một đường ứng viên L → P → B không xuyên mái.

Đây là kiểm tra **khả năng hình học**, không dự đoán lượng năng lượng, màu pixel, số bounce Lumen thực hiện hay mức nhiễu. Bề mặt là vùng có diện tích, không chỉ một điểm; renderer cũng không chỉ dùng những đoạn thẳng vừa tính. Mục đích tính toán là bắt lỗi đặt mái sai chỗ trước khi tranh luận về GI.

Nếu B vẫn có vùng sáng bất thường, đừng bắt đầu bằng cách tăng chất lượng. Kiểm tra đường trực tiếp tới các góc thẻ, độ dày mái, transform thực và biểu diễn mesh. Một thẻ chỉ bị che tại tâm chưa đủ để nói toàn bộ diện tích thẻ không nhận trực tiếp.

## 7. Vật liệu: giữ graph nhỏ để đọc được nguyên nhân

### 7.1. Master material hoàn chỉnh

Tạo `M_MLK_Surface`, đặt Material Domain = Surface, Blend Mode = Opaque, Shading Model = Default Lit. Không dùng Unlit, Clear Coat, Two Sided, translucency, texture, normal map hoặc World Position Offset. Nếu dự án đang dùng một workflow vật liệu khác làm giao diện không tương ứng, ghi biến thể và dừng đối chiếu graph này thay vì đổi tên chân tùy ý.

Tạo và nối **toàn bộ** các node sau:

```text
Vector Parameter "SurfaceColor"   default (0.4, 0.4, 0.4)
    RGB output ------------------------------------> Base Color

Scalar Parameter "SurfaceMetallic" default 0.0
    output ----------------------------------------> Metallic

Scalar Parameter "SurfaceRoughness" default 0.8
    output ----------------------------------------> Roughness

Constant 0.5
    output ----------------------------------------> Specular

Constant3Vector (0.0, 0.0, 0.0)
    output ----------------------------------------> Emissive Color

Material Output:
    Material Domain = Surface
    Blend Mode = Opaque
    Shading Model = Default Lit
    Two Sided = false
    các input khác không nối, giữ mặc định của cấu hình này
```

Nhấn Apply và Save trong Material Editor; nếu có lỗi, lưu nguyên thông báo trong hồ sơ và không coi tài sản sẵn sàng. Tên parameter phân biệt đúng chính tả. Không tạo một node tên “Roughness” nhưng nối nhầm vào Metallic.

Trong bảng sau, màu là bộ RGB tuyến tính dùng làm dữ kiện thiết kế, không phải mẫu đo từ chất liệu bảo tàng thật. Nếu giao diện color picker hiển thị giá trị sRGB/hex, dùng phần nhập giá trị tuyến tính tương ứng và ghi lại cách nhập. Đừng trộn hex sRGB của một ca với số tuyến tính của ca khác.

### 7.2. Sáu material instance

Tạo mỗi instance từ cùng master, bật override ba parameter và điền bảng:

| Instance | SurfaceColor | SurfaceMetallic | SurfaceRoughness |
|---|---|---:|---:|
| MI_MLK_Neutral | (0.40, 0.40, 0.40) | 0 | 0.80 |
| MI_MLK_Dark | (0.06, 0.06, 0.06) | 0 | 0.85 |
| MI_MLK_Receiver | (0.50, 0.50, 0.50) | 0 | 0.90 |
| MI_MLK_BounceBlue | (0.08, 0.25, 0.50) | 0 | 0.80 |
| MI_MLK_MetalSmooth | (0.65, 0.65, 0.65) | 1 | 0.15 |
| MI_MLK_MetalRough | (0.65, 0.65, 0.65) | 1 | 0.70 |

Giữ Specular = 0.5 ở master. Không thêm parameter đổi nó trong các ca của bài. Roughness điều khiển độ rộng/sắc của đáp ứng, còn Metallic thay loại ứng xử vật liệu; tăng Metallic không phải công tắc tổng quát “làm đẹp phản chiếu”. Vật liệu phi kim nhám vẫn có đáp ứng specular, nên không đặt Specular = 0 chỉ để tạo vẻ matte. [Physically Based Materials, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine?application_version=5.6)

### 7.3. Gán slot vật liệu không nhập nhằng

- Floor, BackWall, LeftWall và hai Pedestal: `MI_MLK_Neutral`.
- Baffle: `MI_MLK_Dark`.
- Direct_A và Shaded_B: `MI_MLK_Receiver`.
- BouncePanel: `MI_MLK_BounceBlue`.
- Sphere_Front: `MI_MLK_MetalSmooth`.
- Sphere_Back: `MI_MLK_MetalRough`.

Kiểm tra từng Actor trong Details. Chọn một Actor, xem material slot, bấm tới đúng instance trong Content Browser để xác nhận đường dẫn. Chỉ nhìn màu trong viewport không đủ: hai instance khác nhau có thể tạm trông giống nhau.

Hai quả cầu đặt khác vị trí để bố cục dễ đọc. Vì chúng nhận môi trường và góc nhìn khác nhau, **ảnh đồng thời của chúng chỉ là minh họa**, không phải cặp đối chứng roughness sạch. Phép thử roughness hợp lệ ở phần sau đổi material trên **chính Sphere_Front**, còn transform và camera giữ nguyên.

### 7.4. Vì sao không cho tấm xanh tự phát sáng?

Emissive trên panel thêm một nguồn ứng viên, nên master khóa nó bằng 0. Nếu B có Base Color xanh, màu xanh không chứng minh color bleed; A/B cùng dùng Receiver trung tính. Đối chứng và kiểm kê nguồn vẫn cần thiết để xác nhận giả thuyết chiếu sáng.

## 8. Trạng thái nền và vòng đời một phép thử

### 8.1. Bảng trạng thái không phải nút bấm tự động

S0–S5 là quy ước thao tác Editor, không phải widget tự động. Đọc đúng Actor/volume, đổi field, quan sát rồi phục hồi bằng kiểm tra cụ thể; không dựa vào chuỗi Undo.

| Mã | Khác S0 ở đâu? | Mục đích | Cách quay về |
|---|---|---|---|
| S0 | Không khác; Lumen GI + Lumen Reflections, panel xanh, Front mượt, nguồn bật | Mốc nền | Kiểm tra toàn bộ manifest |
| S1 | Panel dùng MI_MLK_Neutral | Đối chứng vật liệu bề mặt hắt | Gán lại BounceBlue |
| S2 | Sphere_Front dùng MI_MLK_MetalRough | Đối chứng roughness cùng vị trí | Gán lại MetalSmooth |
| S3 | PP Reflection Method override = None; GI vẫn Lumen | Xem tác động lựa chọn phương thức reflection | Override Reflection Method về Lumen |
| S4 | PP GI Method = None và Reflection Method = None | Đối chứng gói phương thức động, không tách riêng GI | Đặt cả hai về Lumen |
| S5 | RL_MLK_Key có Affects World = false | Kiểm tra nguồn phụ ngoài danh mục | Đặt Affects World = true |

Ở S3, nếu bản Editor không cho chọn None ở mục dự định, ghi ca BLOCKED kèm ảnh giao diện, không thay bằng một console command đoán tên. Tương tự với S4. Không chuyển project sang Forward hoặc tắt một tính năng ở Project Settings cần restart chỉ để mô phỏng một thay đổi volume nhanh.

S3 không có nghĩa “mọi specular biến mất”. Highlight trực tiếp có thể vẫn còn; một số đóng góp thô cũng không nên được diễn giải như phép tắt tất cả phản xạ theo vật lý. Câu hỏi có giới hạn là: với **cấu hình đã ghi**, lựa chọn phương thức này ảnh hưởng vùng nào của ảnh?

S4 đổi một **gói hai cài đặt** có chủ đích. Không gán toàn bộ khác biệt S4 → S0 cho riêng GI. Muốn nghiên cứu riêng từng thuật toán phải thiết kế phép thử bổ sung tương thích cấu hình, ngoài phạm vi nghiệm thu cốt lõi này.

### 8.2. Vòng đời bắt buộc

```text
PRECHECK
  đọc Engine / renderer / nguồn / camera / material / PP
  thiếu hoặc không rõ -> BLOCKED, không thu cặp ảnh

BASELINE
  áp dụng S0 và xác nhận từng mục
  chờ cảnh và biểu diễn ổn định theo quan sát
  lưu ảnh nền + manifest

CHANGE
  chọn đúng một mã S1, S2, S3, S4 hoặc S5
  chỉ đổi các field được mã đó định nghĩa
  ghi lại giá trị trước và sau

OBSERVE
  dùng cùng camera và cùng điều kiện ảnh
  ghi Observed bằng lời mô tả, không chép Expected
  không đủ điều kiện -> INCONCLUSIVE

RESTORE
  đưa field đã đổi về S0
  kiểm tra lại panel / Front / GI / reflections / nguồn
  chụp ảnh khôi phục nếu cần xác nhận cặp

SAVE
  level lưu ở S0
  material instance giữ đúng bảng nền
  hồ sơ tách kỳ vọng khỏi quan sát
```

“Ổn định” ở đây không có nghĩa chờ một số khung hình đã được đo trước. Nếu ảnh còn biến đổi do cập nhật, đợi và ghi hiện tượng. Nếu không ổn định được, ghi INCONCLUSIVE và điều tra, không chọn riêng khung hình đẹp nhất làm bằng chứng.

## 9. Quy trình quan sát có kiểm soát

### 9.1. Trực tiếp: dùng A làm mốc

Từ S0, pilot Overview rồi Low nếu cần; xác nhận đang đọc mặt trên A chứ không phải cạnh thẻ. Kiểm tra A ngoài bóng mái theo transform thật.

**Kỳ vọng:** A có đường nhìn tới nguồn. Độ sáng cuối giữa A/B còn phụ thuộc khoảng cách, môi trường và hậu kỳ, không chỉ số tương tác. Nhận xét hợp lệ là “đường tâm nguồn tới tâm A không cắt mái”; không suy A sáng gấp một số lần B bằng mắt.

Nếu A tối, kiểm tra hướng đèn, Affects World, graph vật liệu và exposure trước. Chưa nên quy lỗi cho GI khi đường trực tiếp chưa được xác nhận.

### 9.2. Gián tiếp: dùng B dưới mái

Giữ S0, dùng Low để thấy mặt trên B. Phân biệt mái chắn nguồn với mái chắn camera: nếu camera không thấy B, pixel thuộc vật khác không phải dữ liệu của B.

Kiểm tra đường tới các góc B và danh mục nguồn. Phép tính tại tâm chỉ định hướng, không chứng minh toàn bộ diện tích bị chắn. **Kỳ vọng:** B có thể nhận đóng góp qua panel và môi trường dù một đường trực tiếp bị cắt; không yêu cầu màu xanh đậm hay mức sáng cố định.

Không viết “B nằm trong bóng nên chỉ có GI”. Cần loại các nguồn phụ, sai material và đường trực tiếp ngoài dự kiến trước khi dùng B làm bằng chứng.

### 9.3. S1: đổi vật liệu panel

Thu S0 bằng Low và Overview; chỉ gán panel sang Neutral, thu S1 cùng camera rồi phục hồi Blue. Xác nhận A/B vẫn dùng Receiver.

Cặp xanh/xám đổi cả màu lẫn phản xạ theo kênh, **không bảo toàn độ chói**. Kỳ vọng chỉ là vật liệu trung gian có thể ảnh hưởng tín hiệu trên B, không phải một tỷ lệ năng lượng định sẵn.

Nếu B không đổi nhận thấy được, ghi đúng hiện tượng đó. Tín hiệu yếu, hậu kỳ hoặc đóng góp từ các bề mặt khác có thể làm phép thử chưa đủ nhạy. Không kết luận gián tiếp bằng không và không tăng ánh sáng giữa cặp để ép kết quả.

### 9.4. S2: đổi roughness trên cùng Front

Chụp Front ở S0, chỉ thay slot Smooth thành Rough, giữ camera và transform. Không sửa master; không dùng Back làm ảnh “sau”.

**Kỳ vọng:** cấu trúc phản chiếu/highlight có thể rộng, kém sắc hơn; không hứa tổng độ sáng mọi pixel tăng hoặc giảm cùng chiều. Nếu cả hai cầu đổi, kiểm tra có sửa nhầm asset dùng chung không. Khôi phục Front về Smooth, Back vẫn Rough.

### 9.5. S3: phản xạ môi trường so với highlight

Từ S0, áp dụng Reflection Method = None trong volume, giữ GI Lumen. So chi tiết ứng viên của panel/tường với highlight ứng viên của nguồn. Ghi cả chi tiết còn lẫn chi tiết mất.

**Kỳ vọng:** một phần phản xạ môi trường có thể thay đổi, trong khi highlight trực tiếp không nhất thiết biến mất. Cầu còn sáng không tự chứng minh override thất bại. Ngược lại, không thấy khác biệt chưa đủ chứng minh phương thức không được dùng: cần đọc field có hiệu lực, material và camera.

Phản xạ screen-space có giới hạn dữ liệu khung nhìn hiện tại; không suy toàn bộ môi trường đã được biểu diễn từ một ảnh. Bài không đổi sang SSR trong nghiệm thu nền. [Post Process Effects — Screen Space Reflections, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/post-process-effects-in-unreal-engine?application_version=5.6)

### 9.6. S4/S5: đối chứng rộng, kết luận hẹp

S4 đối chiếu **gói hai method**, không đo riêng phần năng lượng GI. B tối hơn có thể phù hợp giả thuyết nhưng chưa định lượng được nguyên nhân từng phần.

S5 đặt Affects World false trong Editor, đợi cập nhật và chụp cùng camera. Nếu còn vùng sáng, kiểm tra nguồn phụ, emissive, chế độ xem và hậu kỳ; không hứa mọi pixel phải đen tuyệt đối. Tắt đèn có thể làm cả trực tiếp lẫn gián tiếp phụ thuộc nguồn thay đổi, nên không gọi mọi chênh lệch là trực tiếp.

Mỗi ca đều bắt đầu và kết thúc ở S0. Không chạy chuỗi S1 → S2 → S3 rồi dùng một ảnh S0 cũ để giải thích thay đổi gộp.

## 10. Hồ sơ bằng chứng để người khác kiểm tra được

### 10.1. Manifest phải được điền từ hiện trạng thật

Mẫu dưới là hồ sơ **chưa chạy**, không phải log do Editor xuất. Thay các trường mô tả bằng dữ kiện thực khi thực hiện. Không xóa NOT RUN để khiến hồ sơ trông như đã nghiệm thu.

```json
{
  "artifact": "MuseumLightKinds",
  "engine": "UE 5.6; patch NOT RECORDED",
  "level": "/Game/MuseumLightKinds/Maps/L_MuseumLightKinds",
  "renderingPath": "desktop deferred - TO VERIFY",
  "lumenTracingBranch": "software - TO VERIFY",
  "camera": "CAM_MLK_Overview",
  "state": "S0",
  "exposureMode": "Manual - TO VERIFY",
  "exposureCompensation": 0,
  "physicalCameraExposure": false,
  "viewportEVOverride": "TO VERIFY",
  "localExposureSettings": "COPY ACTUAL VALUES",
  "scalability": "Epic - TO VERIFY",
  "viewportSize": "NOT RECORDED",
  "expected": "Theo giả thuyết của ca được chọn",
  "observed": "NOT RUN",
  "result": "NOT RUN",
  "gpuFrameTime": "NOT MEASURED",
  "restoreS0": "NOT RUN"
}
```

Ghi GPU, hệ điều hành, RHI khi cần đối chiếu; bỏ thông tin tài khoản và đường dẫn riêng không cần thiết.

Tên ảnh gợi ý: `MLK_Low_S0_before`, `MLK_Low_S1_panel-neutral`, `MLK_Low_S0_restored`; thêm mã lượt khi làm lại, không ghi đè dữ liệu cũ.

### 10.2. Ghi nhận và phân loại kết quả

Một quan sát cần đủ **điều kiện → thao tác → vùng → hiện tượng → suy luận → giới hạn**. Ví dụ cách viết, không phải kết quả thực: “Nếu B đổi sắc sau khi chỉ đổi panel, hiện tượng phù hợp ảnh hưởng của vật liệu trung gian; chưa tách năng lượng từng đường và cặp màu không bảo toàn độ chói.”

Dùng **INCONCLUSIVE** khi camera không thấy đúng B, ảnh còn cập nhật hoặc không biết exposure thực. Sửa điều kiện rồi tạo lượt mới. Dùng **FAIL** khi một yêu cầu sản phẩm đã được kiểm tra và không đạt, như lưu level với nguồn tắt. Dùng **BLOCKED** khi thiếu nền tảng/tính năng cần thiết. Không thay PASS cho một dự đoán có vẻ hợp lý.

## 11. Các quyết định thiết kế và đánh đổi

1. **Một nguồn:** dễ truy vết năng lượng hơn, đổi lại không mô phỏng toàn bộ triển lãm thực. Không thêm đèn phụ trước khi xong đối chứng.
2. **Khối mái có độ dày:** đường che rõ hơn plane hai mặt, nhưng không bảo đảm mọi biểu diễn đều không rò sáng. Vẫn cần kiểm tra nếu ảnh bất thường.
3. **Cùng Actor cho S2:** kiểm soát vị trí tốt hơn cặp cầu ở hai chỗ, đổi lại phải lưu cặp ảnh thay vì kết luận từ bố cục minh họa.
4. **Vật liệu số tự chọn:** dễ dựng lại, nhưng không là mẫu vật lý đo thực và không được dùng như bảng thông số kim loại thật.
5. **Editor thủ công:** buộc đọc đúng thuộc tính, đổi lại có nguy cơ thao tác nhầm; manifest và bước phục hồi kiểm soát rủi ro đó.
6. **Hậu kỳ cố định:** gần quy trình Lit quen thuộc, nhưng ảnh cuối không phải phép đo năng lượng tuyến tính. Đo định lượng là một thiết kế riêng.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân ứng viên | Hậu quả nếu kết luận vội | Cách xử lý trong fixture |
|---|---|---|---|
| A và B đều rất tối | Đèn hướng sai, nguồn không ảnh hưởng cảnh, exposure không đúng | Đổ lỗi GI dù direct chưa đúng | Kiểm tra transform và Affects World trước, xác nhận S0 |
| B sáng như không có mái | Mái đặt sai, thẻ vượt mép, nguồn phụ, biểu diễn khác hình học | Gọi mọi vùng sáng là gián tiếp | Kiểm tra từng góc B, danh mục nguồn và các chế độ xem liên quan |
| Không thấy B trong ảnh | Camera bị mái che đường nhìn | Phân tích pixel thuộc mái như thuộc B | Dùng Low, xác nhận điểm ngắm và vị trí Actor |
| Panel đổi màu nhưng thẻ đổi vật liệu theo | Chọn nhầm nhiều Actor hoặc sửa instance dùng chung | Gán màu vật liệu thành color bleed | Kiểm tra slot Receiver ở A/B, phục hồi rồi tạo lượt mới |
| Hai cầu cùng đổi độ nhám | Sửa master hay instance chung thay vì slot Front | Mất đối chứng vị trí | Khôi phục sáu instance theo bảng và chỉ đổi slot Front |
| Cầu nhám vẫn có vùng sáng | Nhầm roughness với công tắc tắt specular | Làm Specular về 0 để che hiểu nhầm | Giữ Specular cố định, mô tả độ rộng và cấu trúc tín hiệu |
| Tắt Reflection Method mà highlight còn | Nhầm highlight nguồn với reflection môi trường | Tuyên bố cài đặt không có hiệu lực | Phân biệt chi tiết nguồn và hình môi trường, ghi giới hạn S3 |
| Đổi camera thấy reflection khác | Đáp ứng phụ thuộc góc hoặc thay đổi dữ liệu trên màn hình | Quy mọi thay đổi cho lỗi thuật toán | Khôi phục camera, chỉ so cặp cùng góc; lập ca khác nếu cần |
| S1 đẹp hơn nhưng không giải thích được | Đồng thời chỉnh exposure hoặc màu đèn | Không còn biết biến gây khác biệt | Hủy cặp, đóng băng lại S0 rồi đổi một biến |
| Tắt đèn vẫn còn vật sáng | Nguồn phụ, emissive, chế độ xem hoặc trạng thái chưa cập nhật | Khẳng định gián tiếp tự sinh năng lượng | Kiểm kê lại Actor/material, ghi INCONCLUSIVE nếu chưa xác định |
| Ảnh đầu và cuối không khớp | Quên phục hồi method, nguồn hoặc material | Bàn giao cảnh chẩn đoán thay cảnh nền | Đọc checklist S0 theo field, không dựa vào trí nhớ |
| Cảnh đổi sau khi mở lại | Lưu nhầm level, chưa Save material, mở bản duplicate | Người khác không tái lập được | Xác nhận đường dẫn asset và lưu lại đúng artifact |

Bảng là giả thuyết, không phải chẩn đoán một bước. Mảng tối trong cầu có thể là môi trường tối, chưa chứng minh lỗi Surface Cache. Đọc danh tính vật, hướng nhìn và trạng thái trước.

Khi cần kiểm tra biểu diễn Lumen, chụp riêng ảnh visualization có tên rõ, rồi quay lại Lit để hoàn tất cặp thử. Không dùng ảnh visualization làm ảnh “sau” của ảnh Lit và gọi chênh lệch màu là cải thiện ánh sáng.

## 12. Bộ ca nghiệm thu độc lập

Mỗi ca phải có người thực hiện, ngày giờ lượt chạy, manifest và bằng chứng tương ứng. Cột cuối dưới đây cố ý giữ **NOT RUN**. Các ca S1–S5 đều bắt đầu từ S0 và kết thúc bằng khôi phục S0.

| Mã | Thao tác / kiểm tra | Tiêu chí chấp nhận | Hiện trạng |
|---|---|---|---|
| AC01 | Kiểm tra phiên bản và renderer | Ghi được UE patch, deferred, nền tảng; không có chuyển đổi ngầm | NOT RUN |
| AC02 | Kiểm tra nhánh Lumen | Các field của cổng chuẩn bị khớp hoặc ghi BLOCKED rõ | NOT RUN |
| AC03 | Kiểm kê Outliner | Đúng hình học, một nguồn, một volume; không có nguồn phụ ngoài danh mục | NOT RUN |
| AC04 | Đọc transform mái và B | Mái dày 20 cm, B nằm dưới; kiểm tra đường tới vùng B thực | NOT RUN |
| AC05 | Đọc graph master | Đúng các chân nối, Opaque Default Lit, Emissive bằng 0 | NOT RUN |
| AC06 | Đọc sáu instance | Màu, Metallic và Roughness khớp bảng; không chỉnh Specular tùy tiện | NOT RUN |
| AC07 | Đọc material slot | A/B trung tính; panel xanh; Front mượt, Back nhám ở S0 | NOT RUN |
| AC08 | Kiểm tra nguồn | Rotation hướng xuống, Movable, cường độ cố định, không animation | NOT RUN |
| AC09 | Kiểm tra hậu kỳ | Manual và override được ghi; camera không chồng bộ hậu kỳ khác | NOT RUN |
| AC10 | Thu Overview và Low S0 | Đúng camera, cùng kích thước trong cặp, nhìn thấy đúng vật nhận | NOT RUN |
| AC11 | Phân tích đường tới A | Chỉ rõ đường ứng viên và vật có thể chắn; không suy tỷ lệ năng lượng | NOT RUN |
| AC12 | Phân tích đường tới B | Phân biệt chắn nguồn và chắn camera; ghi đường qua panel khả dĩ | NOT RUN |
| AC13 | Thực hiện S1 | Chỉ slot panel đổi; có trước/sau/khôi phục và nhận xét có giới hạn | NOT RUN |
| AC14 | Thực hiện S2 | Chính Front đổi Roughness qua instance; màu/Metallic/transform giữ nguyên | NOT RUN |
| AC15 | Thực hiện S3 | GI vẫn Lumen; ghi method reflection thật và chi tiết còn/mất | NOT RUN |
| AC16 | Thực hiện S4 | Ghi rõ gói hai method; không quy tất cả khác biệt cho riêng GI | NOT RUN |
| AC17 | Thực hiện S5 | Ghi thao tác nguồn và kiểm kê phần còn sáng; không hứa ảnh đen tuyệt đối | NOT RUN |
| AC18 | Kiểm tra phục hồi | Nguồn bật, panel xanh, Front mượt, GI/reflection Lumen trước khi Save | NOT RUN |
| AC19 | Mở lại artifact đã lưu | Đường dẫn level/material đúng, S0 và hồ sơ nhất quán | NOT RUN |
| AC20 | Đọc kết luận cuối | Tách Expected/Observed, ghi NOT MEASURED cho hiệu năng chưa đo | NOT RUN |

Không bắt buộc ảnh phải khác rõ. AC13 có thể đúng quy trình nhưng chưa đủ tín hiệu xác nhận màu B. Ghi cần lượt bổ sung, không sửa Expected cho khớp ảnh.

## Bài thực hành

Các bài dưới không nối kết quả số với nhau. Mỗi bài dùng một bản S0 đã xác nhận; luôn khôi phục sau khi làm. Không dùng đáp án ẩn làm Observed của mình.

### Bài 1 — Gắn nhãn đường truyền

Vẽ ba đường: L → A → E; L → P → B → E; L → một bề mặt môi trường → cầu → E. Với từng đường, nêu bề mặt đang xét, thành phần trực tiếp/gián tiếp và vì sao từ “phản xạ” có thể gây nhầm nếu không giải thích ngữ cảnh.

**Sản phẩm:** sơ đồ có nhãn và đoạn giải thích tối đa một trang. Không cần mở engine cho phần khái niệm này; ghi rõ đây là phân tích, không phải dữ liệu quan sát.

### Bài 2 — Tìm lỗi đối chứng

Một bạn chụp Front mượt ở Overview, sau đó chụp Back nhám ở Low và viết “roughness làm reflection biến mất”. Hãy liệt kê ít nhất bốn biến chưa kiểm soát, rồi viết lại kế hoạch so sánh dùng đúng một Actor.

**Sản phẩm:** kế hoạch trước/thay đổi/quan sát/khôi phục và một câu kết luận thận trọng phù hợp với dữ liệu giả định.

### Bài 3 — Màu hắt hay màu vẽ sẵn?

Nhận dữ kiện giả định: B trông xanh ở S0; sau khi đổi panel sang xám, B vẫn xanh; kiểm tra slot cho thấy B đang dùng BounceBlue. Chỉ ra vì sao dữ kiện này chưa chứng minh Lumen GI tạo màu xanh và sửa fixture mà không thêm nguồn.

**Sản phẩm:** bảng giả thuyết, kiểm tra có thể phân biệt chúng và các ảnh cần thu lại. Không diễn giải đây là kết quả thực của bài mẫu.

### Bài 4 — Thiết kế một ca âm tính

Bạn muốn kiểm tra danh mục chỉ có một nguồn. Thiết kế S5 đầy đủ, nêu vì sao ảnh còn sáng không thể được gán ngay cho một nguyên nhân duy nhất. Đưa ra quy tắc dừng nếu không xác định được nguồn còn lại.

**Sản phẩm:** checklist kiểm kê và mẫu ghi INCONCLUSIVE. Không thay nguồn sáng theo chu kỳ hay tạo bất kỳ nhấp nháy nào.

### Bài 5 — Giải thích highlight còn lại

Giả định S3 làm hình panel trên cầu khó nhận ra hơn nhưng một mảng sáng gắn với hướng đèn vẫn hiện. Viết một giải thích không mâu thuẫn giữa direct specular và indirect specular; nêu thêm hai kiểm tra trước khi tin rằng method override có hiệu lực.

**Sản phẩm:** chú thích ảnh dự kiến và đoạn phân tích. Không tuyên bố đây là ảnh engine đã tạo.

### Bài 6 — Bàn giao để người khác dựng lại

Một đồng đội chỉ nhận level và ảnh, không nhận manifest. Họ thấy ảnh khác nhưng không biết bạn dùng exposure nào. Hãy xây một gói bàn giao tối thiểu gồm danh tính tài sản, cài đặt, trình tự ca, bằng chứng và giới hạn. Nêu cách kiểm tra level không còn ở S4.

**Sản phẩm:** cấu trúc hồ sơ có thể dùng lại cho một lần chạy thật. Không điền số hiệu năng nếu chưa đo.

<details>
<summary>Đáp án gợi ý và giải thích bài tập</summary>

**Bài 1.** Với A là đích, L → A là trực tiếp trước khi đáp ứng trên A tới E. Với B là đích, đường qua P có bề mặt trung gian nên là gián tiếp. Đường qua môi trường tới cầu có thể được đọc là phản xạ môi trường ở đáp ứng specular trên cầu. Không được gọi A “không phản xạ”: người quan sát nhìn A nhờ ánh sáng ra từ nó. Điều cần tránh là dùng cùng một nghĩa hẹp của reflection cho cả phân loại vật lý lẫn tên tính năng renderer.

**Bài 2.** Ít nhất camera, vị trí cầu, hướng nhìn trên cầu và trường chiếu sáng quanh cầu đã đổi; có thể thêm kích thước ảnh và hậu kỳ nếu không ghi. Kế hoạch sạch dùng Front ở Overview, giữ mọi field S0, chỉ đổi slot Smooth sang Rough, thu cặp rồi gán lại Smooth. Nếu chi tiết mờ hơn, có thể nói phù hợp tác động roughness trong điều kiện đó; không khẳng định mọi phản xạ đã biến mất.

**Bài 3.** Slot sai là một lời giải trực tiếp cho màu xanh được vẽ lên B; nó làm phép suy luận về ánh sáng không có giá trị. Gán B về Receiver trung tính, xác nhận graph emissive bằng 0, khôi phục panel xanh rồi tạo lại cặp S0/S1 cùng camera. Kiểm tra tiếp nguồn phụ và cài đặt nếu màu vẫn khó giải thích. Không chỉ sửa câu kết luận trên ảnh cũ: phải tạo dữ liệu mới sau khi sửa điều kiện.

**Bài 4.** Bắt đầu S0, ghi nguồn đang bật và danh mục Actor/material; đặt Affects World false trong Editor, chờ cập nhật, thu ảnh cùng camera. Nếu còn sáng, kiểm tra nguồn khác, emissive, chế độ xem, override và trạng thái cập nhật. Không biết nguyên nhân thì ghi INCONCLUSIVE, phục hồi nguồn và dừng suy luận định lượng. Tắt một nguồn làm thay đổi nhiều đường phụ thuộc nó, không riêng trực tiếp.

**Bài 5.** Highlight từ nguồn tới cầu rồi camera không cần phải biến mất khi thay phương thức reflection môi trường. Hình panel và mảng sáng nguồn là hai ứng viên khác nhau. Trước khi kết luận, xác nhận đúng volume/override/Method và cùng camera; kiểm tra Front đúng material, GI không đổi. Nếu những điều kiện này chưa rõ, nhận xét phải giữ mức giả thuyết thay vì xác nhận hệ thống.

**Bài 6.** Gói tối thiểu có level và material đúng đường dẫn, transform, danh mục nguồn, branch renderer, exposure và Local Exposure thật, camera/viewport, bảng S0–S5, ảnh từng lượt, nhận xét Expected/Observed, trạng thái chạy và giới hạn. Để loại S4, mở volume đọc cả hai Method về Lumen, nguồn bật, slot panel/Front đúng, Save rồi mở lại. Một ảnh đẹp không thay thế việc đọc field đã lưu.

</details>

## Câu hỏi tự kiểm tra

1. Một bức tường nhám được đèn chiếu thẳng có “phản xạ” không? Vì sao cách nói này khác tên tính năng Reflections?
2. Vì sao bóng của mái không tự chứng minh mọi tín hiệu trên B chỉ là GI?
3. Khi tắt nguồn làm cả A lẫn B tối hơn, có thể gán toàn bộ chênh lệch cho trực tiếp không?
4. Tại sao Specular = 0 không phải cách mặc định để làm vật liệu trông nhám?
5. Vì sao ảnh của hai quả cầu ở hai chỗ không phải đối chứng roughness sạch?
6. Khi panel xanh đổi sang xám, phép thử có bảo toàn độ chói không?
7. S4 tắt hai phương thức cùng lúc trả lời câu hỏi nào và không trả lời câu hỏi nào?
8. Cần làm gì nếu giao diện không có đúng lựa chọn Method hoặc máy không hỗ trợ nhánh fixture?
9. Vì sao không đọc tỷ lệ năng lượng từ RGB của ảnh Lit cuối?
10. Bằng chứng nào cho thấy sản phẩm được lưu ở S0, không phải chỉ viewport đang trông giống S0?

<details>
<summary>Đáp án tự kiểm tra có giải thích</summary>

1. Có, ánh sáng ra từ tường gồm đáp ứng phản xạ của vật liệu. Trong giao tiếp renderer, Reflections thường nói hẹp về phản xạ specular môi trường; cần nêu nghĩa đang dùng.
2. Vì còn phải kiểm tra diện tích thẻ, đường nhìn camera, nguồn phụ, vật liệu và xấp xỉ biểu diễn. Bị che một đường không phải phép tách mọi đóng góp.
3. Không. Các đường gián tiếp khởi phát từ cùng nguồn cũng thay đổi. Ca đó chứng minh quan hệ phụ thuộc nguồn trong điều kiện ghi nhận, không tách năng lượng.
4. Vì độ nhám và mức đáp ứng specular là các thuộc tính khác nhau. Bài giữ Specular và đổi Roughness để tránh sửa hai trục cùng lúc.
5. Môi trường, hướng nhìn và khoảng cách tới nguồn khác nhau. Đổi trên cùng Actor giữ được nhiều điều kiện hơn.
6. Không có giả định đó. Bộ RGB và phản xạ theo kênh đã đổi; chỉ suy luận định tính có giới hạn nếu điều kiện hợp lệ.
7. Nó đối chiếu gói cấu hình động với mốc Lumen. Nó không đo riêng phần trăm GI hoặc độc lập chứng minh một thuật toán.
8. Ghi BLOCKED với phiên bản/giao diện/cấu hình thực; không đổi renderer hoặc dùng lệnh đoán tên rồi đánh dấu cùng ca PASS.
9. Exposure, tonemapping, hậu kỳ, lượng tử hóa và xấp xỉ làm ảnh cuối không phải đồng hồ năng lượng tuyến tính cho từng đường. Muốn đo phải lập pipeline riêng.
10. Đọc field đúng tài sản, Save, mở lại level và đối chiếu manifest/slot/nguồn/method. Trạng thái quan sát tạm thời không đủ chứng minh dữ liệu được lưu.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi Engine patch, renderer, nền tảng, nhánh tracing và scalability thật.
- [ ] Level thực hành không chứa nguồn hoặc volume ngoài danh mục chưa giải thích.
- [ ] Mái che và các thẻ khớp kích thước, không chỉ có tên giống bảng.
- [ ] Đã phân biệt đường nguồn tới vật với đường vật tới camera.
- [ ] Master material đúng graph; không có emissive hoặc texture ngầm.
- [ ] A/B dùng Receiver trung tính; panel và hai cầu gán đúng instance nền.
- [ ] Camera, exposure, hậu kỳ và kích thước ảnh của mỗi cặp được ghi.
- [ ] Phép thử roughness dùng cùng Front, không thay Front bằng Back.
- [ ] S3 không được diễn giải là tắt mọi specular theo vật lý.
- [ ] S4 được mô tả đúng là gói hai phương thức, không gán riêng cho GI.
- [ ] Expected, Observed và suy luận nằm ở các mục khác nhau.
- [ ] Các ca chưa chạy còn NOT RUN, số hiệu năng chưa đo còn NOT MEASURED.
- [ ] Mọi thay đổi được khôi phục S0 và kiểm tra bằng field cụ thể.
- [ ] Level/material đã Save và có bước mở lại, không chỉ dựa vào ảnh viewport.
- [ ] Hồ sơ ghi giới hạn và những trường hợp chưa đủ bằng chứng.
- [ ] Người nhận phân biệt ca chưa chạy, ca bị chặn, cặp chưa đủ bằng chứng và lỗi phục hồi; không nhận một ảnh minh họa làm kết quả chạy.

## 13. Kết luận

Phân biệt trực tiếp, gián tiếp và phản xạ bắt đầu bằng đường truyền và đáp ứng vật liệu, không bắt đầu bằng công tắc tăng chất lượng. Thẻ A, thẻ B, tấm màu và cặp cầu tạo bốn điểm tựa để đặt câu hỏi rõ: nguồn có tới vật không, vật trung gian có tác động không, roughness làm đáp ứng thay đổi thế nào và phương thức reflection đang ảnh hưởng tín hiệu nào.

Artifact cần điều kiện dựng lại, đối chứng có thể phản bác giả thuyết và hồ sơ phần chưa chạy. Khi đó đo hiệu năng hoặc tinh chỉnh nghệ thuật mới có câu hỏi cụ thể.

## Tài liệu tham khảo

Các trang dưới đã được kiểm tra truy cập trực tiếp với phiên bản UE 5.6 khi biên soạn; việc truy cập tài liệu không phải bằng chứng fixture đã chạy trong Unreal Editor.

1. [Epic Games — Lumen Global Illumination and Reflections, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-global-illumination-and-reflections-in-unreal-engine?application_version=5.6): đối chiếu thuật ngữ GI, reflections và cấu hình nền.
2. [Epic Games — Lumen Technical Details, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.6): đọc thêm biểu diễn cảnh, tracing và các chế độ xem phục vụ kiểm tra.
3. [Epic Games — Auto Exposure, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine?application_version=5.6): đối chiếu đường phơi sáng và điều kiện Manual.
4. [Epic Games — Physically Based Materials, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine?application_version=5.6): đối chiếu ý nghĩa các input vật liệu.
5. [Epic Games — Rectangular Area Lights, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/rectangular-area-lights-in-unreal-engine?application_version=5.6): kiểm tra thuộc tính và giới hạn theo Mobility của Rect Light.
6. [Epic Games — Post Process Effects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/post-process-effects-in-unreal-engine?application_version=5.6): đối chiếu volume, hậu kỳ và lựa chọn phương thức reflection.
7. [Epic Games — Screen Space Reflections, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/screen-space-reflections-in-unreal-engine?application_version=5.6): tham khảo các điều khiển SSR khi học biến thể riêng; không phải nhánh nghiệm thu của fixture này.
