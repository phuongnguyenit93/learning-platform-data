# Dùng Post Process Volume để kiểm soát exposure, màu sắc và hiệu ứng

## Mục tiêu bài học

Trong Unreal Engine, cùng một màn chơi có thể trông quá tối khi nhân vật bước vào phòng, quá sáng khi nhìn ra cửa sổ, hoặc bị đổi tông màu đột ngột khi camera đi qua một vùng. **Post Process Volume** là công cụ điều khiển cách hình ảnh cuối cùng được trình bày: độ phơi sáng (*exposure*), cân bằng trắng, màu sắc, độ tương phản và nhiều hiệu ứng ống kính. Nó bổ sung cho hệ thống đèn, vật liệu và phương pháp kết xuất; nó không tạo ra ánh sáng vật lý để thay thế việc thiết kế ánh sáng trong level.

Sau bài này, người học có thể:

1. Tạo một Post Process Volume áp dụng toàn cảnh và một volume chỉ tác động trong khu vực nhất định; thiết lập cách chuyển tiếp khi hai vùng chồng lên nhau.
2. Chọn chế độ đo sáng phù hợp, kiểm soát *eye adaptation* và cố định exposure khi cần ảnh có độ sáng ổn định.
3. Hiệu chỉnh cân bằng trắng, độ bão hòa, tương phản và dải sáng/tối bằng các nhóm **Color Grading**.
4. Sử dụng Bloom, Vignette, Depth of Field, Motion Blur và các hiệu ứng khác có mục đích, đồng thời nhận biết tác động tới hiệu năng và khả năng đọc hình ảnh.
5. Kết hợp cấu hình trong Editor với Blueprint hoặc C++ cho chuyển đổi hiệu ứng lúc chơi, rồi kiểm tra bằng công cụ trực quan hóa và GPU profiling.

**Phạm vi:** quy trình thực hành cho Unreal Engine 5.x, áp dụng cho game dùng Blueprint hoặc C++. Tên trường và nơi đặt một số tùy chọn có thể khác giữa các phiên bản, renderer, cấu hình HDR và nền tảng đích. Trong bài, các con số minh họa là điểm khởi đầu để thử nghiệm, không phải preset tối ưu cho mọi cảnh.

## 1. Post Process Volume tác động lên hình ảnh như thế nào?

Một cảnh có thể được mô tả đơn giản theo luồng:

```text
Đèn + vật liệu + hình học
        ↓
Tạo hình ảnh cảnh (scene color, HDR)
        ↓
Exposure / chuyển đổi dải sáng / chỉnh màu / hiệu ứng hậu kỳ
        ↓
Hình ảnh hiển thị ở màn hình mục tiêu
```

Đây là sơ đồ khái niệm; thứ tự thực thi thật của từng hiệu ứng phụ thuộc pipeline kết xuất. Điểm quan trọng là **exposure thay đổi cách độ sáng được ánh xạ ra hình ảnh**, còn thay đổi cường độ Point Light, Directional Light hay vật liệu emissive sẽ thay đổi dữ liệu ánh sáng của cảnh. Ví dụ, tăng exposure có thể làm cả căn phòng sáng lên nhưng đồng thời khiến vùng cửa sổ cháy trắng; bố trí thêm đèn hợp lý có thể cải thiện ánh sáng trong phòng mà vẫn giữ độ tương phản mong muốn.

### Thêm và quản lý volume

Trong Level Editor, tìm **Post Process Volume** ở danh sách Actor (thường qua *Place Actors*), kéo vào level, chọn Actor và chỉnh ở bảng **Details**. Có hai cách dùng phổ biến:

- **Toàn cảnh:** bật **Infinite Extent (Unbound)**. Kích thước hộp của Actor không còn giới hạn phạm vi ảnh hưởng. Thích hợp làm hình ảnh nền thống nhất cho cả level.
- **Theo khu vực:** tắt **Infinite Extent (Unbound)** rồi thay đổi vị trí/kích thước volume để bao phủ phòng, hang động, đoạn hành lang hoặc khu vực có phong cách riêng.

| Thuộc tính | Ý nghĩa khi thực hành |
|---|---|
| **Enabled** | Cho phép volume tham gia vào kết quả hậu kỳ. Nếu tắt, các giá trị của volume không có tác dụng. |
| **Infinite Extent (Unbound)** | Bỏ giới hạn theo hình hộp, áp dụng trong toàn cảnh. |
| **Priority** | Xác định thứ tự ưu tiên khi nhiều volume cùng ảnh hưởng camera; volume có ưu tiên cao hơn được xử lý sau và có thể ghi đè/pha trộn với kết quả trước đó. Tránh dùng Priority bằng nhau cho các vùng chồng lấp vì thứ tự không được bảo đảm. |
| **Blend Radius** | Độ rộng vùng chuyển tiếp ở ranh giới của volume có giới hạn, tính theo đơn vị thế giới Unreal (thông thường 1 UU = 1 cm ở dự án mặc định). |
| **Blend Weight** | Mức tác động từ `0` (không tác động) đến `1` (đầy đủ); có thể nội suy để đổi hiệu ứng mượt. |

Trong **Post Process Settings**, nhiều thuộc tính có ô **override** ở bên cạnh. Chỉ những mục được bật override mới chủ động áp giá trị của volume đó khi pha trộn với thiết lập khác. Vì vậy, nhập một giá trị nhưng quên đánh dấu override thường khiến người học tưởng volume bị lỗi.

Ngoài Post Process Volume, **Camera/Cine Camera Actor**, **PostProcessComponent** và thiết lập mặc định của Project cũng có thể cung cấp thông số hậu kỳ. Khi kết quả khác dự kiến, cần kiểm tra toàn bộ các nguồn đang tác động lên camera hiện tại.

### Ví dụ bố cục hai lớp

```text
Level
├── PP_Global (Unbound = true, Priority = 0)
│   └── Thiết lập chung: exposure, độ tương phản, tông màu nền
└── PP_Interior (Unbound = false, Priority = 10)
    └── Chỉ quanh căn phòng: nhiệt độ màu ấm, vignette nhẹ

Camera ngoài phòng: chủ yếu nhận PP_Global
Camera đi vào phòng: dần pha thêm PP_Interior qua Blend Radius
Camera trong phòng: nhận đầy đủ các override của PP_Interior
```

Nếu mục tiêu là chuyển đổi mềm, chỉ bật override những thông số thật sự cần thay đổi ở `PP_Interior`; các thông số khác tiếp tục kế thừa hình ảnh nền.

## 2. Exposure: kiểm soát độ sáng của camera

*Exposure* là cơ chế điều chỉnh lượng ánh sáng được ánh xạ thành độ sáng hiển thị. Trong cảnh HDR, độ sáng thực của đèn hoặc bề mặt có thể vượt xa dải màn hình. Unreal dùng exposure cùng tonemapping để quyết định mức sáng/tối mà người chơi nhìn thấy.

**Eye adaptation** là trường hợp exposure được tính tự động theo ảnh camera nhìn thấy: đi từ nơi tối ra ngoài trời thì camera dần giảm exposure, còn vào nơi tối thì tăng exposure. Người chơi dễ thấy tác động này ở cửa ra vào, hành lang tối và khung cửa sổ sáng.

### 2.1. Chọn chế độ đo sáng (Metering Mode)

Mở phần **Lens → Exposure** (vị trí có thể thay đổi nhẹ theo phiên bản) của Post Process Volume, bật override của trường cần thử:

| Metering Mode | Cách hoạt động | Tình huống sử dụng |
|---|---|---|
| **Auto Exposure Histogram** | Phân tích phân bố độ chói của khung hình bằng histogram rồi xác định mức exposure mục tiêu. Có thể giới hạn các phần histogram tham gia đo sáng. | Cảnh thay đổi mạnh giữa tối và sáng; cần điều khiển eye adaptation rõ ràng. |
| **Auto Exposure Basic** | Ước lượng độ chói từ ảnh đã được thu nhỏ để tìm exposure mục tiêu, có ít tùy chọn phân tích hơn. | Dự án/phiên bản còn cung cấp chế độ này và cần thiết lập đơn giản. |
| **Manual** | Chọn exposure cố định, không tự chạy theo độ chói cảnh; có thể dùng thông số máy ảnh vật lý khi bật chức năng tương ứng. | Cinematic có ánh sáng được dàn dựng, ảnh đối chiếu cần tính lặp lại, hoặc quy trình dùng ISO/khẩu độ/tốc độ màn trập. |

Không phải cứ dùng auto là hình ảnh sẽ tốt hơn. Đối với game có nhiều vùng sáng tối, auto có thể hỗ trợ định hướng nhìn; đối với game đòi hỏi người chơi đọc rõ độ tối như một yếu tố gameplay, exposure dao động mạnh có thể làm mất chủ đích thiết kế.

### 2.2. Các tham số quan trọng

**Exposure Compensation** điều chỉnh độ sáng so với kết quả đo sáng. Đơn vị EV hoạt động theo bậc lũy thừa hai: trong điều kiện xử lý ảnh tương đương, tăng `+1 EV` làm độ sáng đầu vào tonemapper xấp xỉ gấp đôi; `-1 EV` làm độ sáng còn một nửa. Vì tonemapping và giới hạn dải sáng, thay đổi trên màn hình cuối không nhất thiết tỷ lệ tuyến tính tương ứng.

**Min EV100 / Max EV100** giới hạn phạm vi tự thích nghi của exposure trong cấu hình dùng dải EV100 mở rộng. Một số dự án hoặc phiên bản có thể hiển thị **Min Brightness / Max Brightness** thay cho cặp này. Đừng hoán đổi giá trị giữa hai hệ tên/đơn vị mà chưa kiểm tra *Project Settings → Rendering* và phiên bản Unreal hiện dùng.

- Cho phép `Min EV100 < Max EV100`: camera được thay đổi exposure trong khoảng quy định.
- Đặt `Min EV100 = Max EV100`: khóa quá trình tự thích nghi trong các chế độ auto, phù hợp khi cần kiểm tra ảnh cố định. Với giao diện dùng `Min Brightness`/`Max Brightness`, nguyên tắc khóa là đặt hai giới hạn bằng nhau.
- Dùng **Manual** là một cách khác để chủ động tạo exposure cố định, đặc biệt khi cần mô phỏng camera thực.

**Speed Up / Speed Down** quy định tốc độ thích nghi theo *f-stop mỗi giây* khi độ sáng mục tiêu thay đổi. `Speed Up` thường chi phối quá trình nhìn từ tối ra sáng và có thể lớn hơn `Speed Down` (từ sáng về tối) để mô phỏng việc mắt thích nghi vào bóng tối chậm hơn. Đây là tốc độ hội tụ trong thuật toán, không phải cam kết camera đổi đủ một khoảng EV sau đúng một số giây trong mọi tình huống.

**Low Percent / High Percent** (đối với histogram) chọn phần phân bố độ chói được dùng khi tính exposure; điểm sáng cực nhỏ như mặt trời hoặc một bảng đèn có thể bị giảm ảnh hưởng khi chọn percentile phù hợp. Đừng chỉnh hai tham số này theo cảm giác nếu chưa mở histogram để xem phân bố sáng/tối thực tế.

**Exposure Metering Mask** cho phép cung cấp một texture trọng số để ảnh hưởng tới vùng được dùng đo sáng. Ví dụ, mask sáng ở giữa và tối dần về mép có thể giảm hiện tượng một nguồn sáng ló vào mép khung hình làm exposure nhảy liên tục. Mask dùng cho việc **đo sáng**, không phải mask trực tiếp tô tối/sáng các pixel trên ảnh.

**Exposure Compensation Curve** có thể thay đổi compensation theo Average Scene EV100. Đây là công cụ nâng cao khi muốn camera tự phản ứng khác nhau giữa môi trường rất tối và rất sáng mà không cần viết logic đổi số mỗi frame.

### 2.3. Khóa exposure và mô phỏng camera vật lý

Khi cần so sánh vật liệu, bố trí đèn hoặc chụp ảnh trước/sau chỉnh màu, hãy cố định exposure trước khi kết luận rằng ánh sáng có vấn đề. Có thể làm như sau:

1. Đảm bảo cửa sổ viewport dùng cài đặt exposure của game (không đang bị EV100 slider của Editor ghi đè).
2. Chọn Auto Exposure Histogram rồi đặt **Min EV100 bằng Max EV100** nếu dự án hiển thị đơn vị này; nếu giao diện dùng Brightness, đặt cặp giới hạn tương ứng bằng nhau.
3. Chọn một giá trị cố định hợp với độ sáng cảnh, sau đó tinh chỉnh **Exposure Compensation** để có hình ảnh tham chiếu. Giá trị EV thích hợp cho ngoài trời nắng và phòng thiếu sáng có thể rất khác nhau.
4. Di chuyển camera giữa các hướng nhìn sáng/tối; xác nhận hình ảnh không còn tự thay đổi exposure theo thời gian. Các phản xạ, bloom và thay đổi ánh sáng do cảnh vẫn có thể thay đổi ảnh.

Với **Manual** và **Apply Physical Camera Exposure**, Unreal có thể dùng ISO, khẩu độ và tốc độ màn trập để suy ra EV100. Một công thức nhiếp ảnh cơ bản là:

\[
EV_{100}=\log_2\left(\frac{N^2}{t}\cdot\frac{100}{ISO}\right)
\]

Trong đó `N` là f-number, `t` là thời gian phơi sáng tính bằng giây và `ISO` là độ nhạy. Ví dụ `f/2.8`, `1/50 s`, `ISO 100` tương ứng `EV100 ≈ 8,61`. Công thức cho thấy giảm thời gian phơi sáng hoặc khép khẩu độ đều giảm độ sáng hình ảnh với cùng điều kiện cảnh. **Apply Physical Camera Exposure chỉ ảnh hưởng chế độ Manual**; không nên mong đợi đổi ISO sẽ thay thế thuật toán tự đo sáng Histogram.

### 2.4. Global Exposure khác Local Exposure

**Global Exposure** điều chỉnh ảnh theo một mức chung; nếu cùng một khung hình chứa bầu trời cực sáng và phòng cực tối, việc tăng exposure để thấy phòng có thể làm mất chi tiết vùng trời. **Local Exposure** là nhóm hiệu chỉnh tương phản theo vùng hình ảnh, có thể giúp giữ chi tiết vùng sáng và nâng khả năng đọc vùng tối. Nó **không** làm đèn trong phòng chiếu sáng vật thể mạnh hơn, và nếu đẩy quá mức có thể tạo viền sáng (*halo*), nhiễu hoặc hình ảnh thiếu tự nhiên. Quy trình hợp lý là thiết lập nguồn sáng và global exposure trước, sau đó mới cân nhắc local exposure cho cảnh có dải tương phản rất rộng.

## 3. Color Grading: thống nhất tông màu cho màn chơi

Exposure xử lý mức sáng chung; **Color Grading** chủ yếu kiểm soát sắc thái màu và cách các dải sáng/tối được diễn giải. Một cảnh kinh dị trong nhà kho có thể cần bóng tối hơi xanh nhưng nguồn đèn tungsten vẫn ấm; một khu rừng ban ngày có thể cần màu trung tính và tương phản vừa phải để nhận biết vật thể tương tác.

### 3.1. Thứ tự điều chỉnh gợi ý

1. **Chốt ánh sáng và exposure:** phân biệt vùng thực sự thiếu ánh sáng với vùng chỉ cần đổi tông màu. Nếu liên tục thay exposure khi grade màu, sẽ khó đánh giá nguyên nhân.
2. **White Balance (Temperature/Tint):** đưa vùng dự kiến trung tính về gần trung tính, hoặc tạo chủ đích nhiệt độ màu ấm/lạnh. Thử trên bề mặt trắng/xám trong cảnh để nhận biết lệch màu.
3. **Global:** điều chỉnh vừa phải Saturation, Contrast, Gamma, Gain và Offset để xây dựng nền hình ảnh chung.
4. **Shadows / Midtones / Highlights:** tinh chỉnh từng dải sáng để bóng tối, vật liệu ở vùng trung bình và các vùng sáng tạo được sự phân cấp. Đừng biến mọi dải thành cùng một màu hoặc làm mất tín hiệu gameplay.
5. **Kiểm tra vùng bão hòa và vùng tối:** nếu da nhân vật chuyển màu vô lý, đồ vật quan trọng biến mất hoặc vùng sáng bị trắng phẳng, quay lại các bước trên.

| Nhóm điều chỉnh | Vai trò điển hình | Lưu ý |
|---|---|---|
| **White Balance** | Chỉnh cảm nhận ấm/lạnh và lệch xanh lá/tím. | Không nên dùng để bù cho toàn bộ thiết lập màu đèn bị sai. |
| **Saturation** | Thay mức bão hòa màu. | Giảm quá nhiều làm khó nhận biết vật phẩm qua màu sắc. |
| **Contrast** | Thay độ tách biệt giữa dải tối và sáng. | Quá mạnh có thể làm mất chi tiết trong bóng tối và vùng highlight. |
| **Gamma / Gain / Offset** | Tinh chỉnh các thành phần chuyển đổi độ sáng/màu của ảnh. | Tương tác với exposure và tonemapper; luôn quan sát cả vật liệu tối lẫn sáng. |
| **Shadows / Midtones / Highlights** | Tạo sắc thái có chọn lọc theo độ sáng. | Chỉnh từ nhẹ đến mạnh; kiểm tra ranh giới giữa các dải. |
| **Film / Tonemapper** | Điều chỉnh cách nén dải sáng và tương phản phim như toe/shoulder ở cấu hình hỗ trợ. | Tránh thay đổi lớn chỉ để che lỗi ánh sáng hoặc chất lượng tài sản. |

**Ví dụ màu sắc có chủ đích:** trong `PP_Global`, giữ màu gần trung tính để không làm sai màu vật phẩm. Trong `PP_Interior`, tăng cảm giác ấm ở midtones, để shadows lạnh nhẹ; bật Blend Radius để không có đường chuyển màu gắt ngay cửa phòng. Tông màu cần được kiểm tra trên cả nhân vật, UI trong thế giới 3D và vật thể tương tác, không chỉ trên ảnh đẹp của môi trường.

### LUT có thay thế các điều khiển màu không?

*Look-Up Table (LUT)* có thể lưu một phong cách màu để thử nghiệm hoặc trao đổi giữa công cụ đồ họa và Unreal, nhưng LUT có giới hạn về dải dữ liệu và độ chính xác. Với các dự án HDR/ACES hoặc khi cần grade nhất quán qua nhiều mức sáng, nên ưu tiên **Color Grading** tích hợp và kiểm tra quy trình màu của dự án. Không nên đặt một LUT thiếu kiểm soát lên toàn bộ level rồi coi đó là cách sửa exposure.

## 4. Chọn hiệu ứng hậu kỳ theo mục đích

Post Process Volume chứa nhiều nhóm thiết lập; số mục được hỗ trợ và chi phí phụ thuộc renderer, feature level, scalability và nền tảng. Không cần bật tất cả. Hãy chọn hiệu ứng theo mục tiêu thị giác có thể kiểm chứng.

| Hiệu ứng | Tác dụng | Cách dùng và rủi ro |
|---|---|---|
| **Bloom** | Tạo quầng sáng quanh vùng có độ chói cao. | Hợp với bóng đèn, neon, nguồn emissive; cường độ quá cao làm chữ và vật phẩm bị nhòe. |
| **Vignette** | Làm rìa khung hình tối nhẹ. | Có thể hướng chú ý vào trung tâm; quá mạnh che bớt thông tin ở góc màn hình, nhất là trong game góc nhìn thứ nhất. |
| **Chromatic Aberration** | Tạo sai lệch kênh màu kiểu quang sai ống kính. | Phù hợp trạng thái đặc biệt như bị choáng; dùng liên tục dễ làm mỏi mắt và giảm độ nét. |
| **Depth of Field (DOF)** | Làm mờ vùng ngoài khoảng nét của camera. | Dùng có kiểm soát cho cinematic; với gameplay cần giữ vật thể và kẻ địch đủ rõ. Cine Camera có các điều khiển tiêu cự/khẩu độ riêng. |
| **Motion Blur** | Mô phỏng nhòe do chuyển động camera/vật thể. | Kiểm tra độ đọc hình, phản hồi điều khiển và cảm giác khó chịu khi quay camera nhanh. |
| **Lens Flares** | Giả lập quang học khi nguồn sáng mạnh đi vào ống kính. | Tăng tính điện ảnh nhưng dễ lấn át thông tin quan trọng. |
| **Ambient Occlusion / Reflections** | Bổ sung hiệu ứng tiếp xúc và phản xạ theo renderer đang hoạt động. | Các tùy chọn có thể bị giới hạn hoặc được xử lý theo cách khác khi dùng Lumen, ray tracing hoặc path tracing. Kiểm tra đường kết xuất thực tế trước khi đánh giá thay đổi. |

Khi dùng **Lumen**, không giả định mọi thiết lập Screen Space Reflections hay Ambient Occlusion trong volume đều hoạt động độc lập giống cấu hình không dùng Lumen. Đọc các tùy chọn renderer của dự án và quan sát kết quả ở chất lượng đích. Hiệu ứng hậu kỳ không thể khôi phục thông tin hình ảnh đã mất vì vật liệu sai, thiếu đèn hoặc cấu hình reflection không hỗ trợ.

## 5. Thực hành: hành lang chuyển từ ngoài trời vào phòng tối

### 5.1. Dàn cảnh tối thiểu

Tạo một level thử có ba khu vực liên thông: sân ngoài trời, cửa ra vào và một căn phòng có đèn bên trong. Đặt một camera hoặc dùng nhân vật để đi từ sân qua cửa vào phòng. Có thể dùng Directional Light + Sky Light cho ngoài trời và Point/Spot/Rect Light cho nội thất; nếu dùng Lumen, xác nhận Global Illumination và reflection đúng cấu hình dự án trước khi chỉnh post process.

Thêm ba vật mẫu để đánh giá: một bề mặt xám trung tính, một vật có màu bão hòa (ví dụ đỏ) và một vật phản xạ/kim loại. Chúng giúp phân biệt đổi màu do ánh sáng, do exposure hay do grading.

### 5.2. Cấu hình volume nền

1. Thêm `PP_Global` và bật **Infinite Extent (Unbound)**.
2. Đặt **Priority = 0**, **Blend Weight = 1**, **Enabled = true**.
3. Chọn **Auto Exposure Histogram** để thử eye adaptation. Bắt đầu với phạm vi Min/Max đủ rộng cho cả khu vực sáng và tối; điều chỉnh giới hạn dựa trên histogram, không sao chép mù quáng một giá trị EV100 bất kỳ.
4. Cho camera đi từ phòng ra sân rồi quay lại. Tăng/giảm **Speed Up**, **Speed Down** và quan sát tốc độ hội tụ. Nếu mặt trời ở sát mép màn hình gây thay đổi exposure khó chịu, cân nhắc **Exposure Metering Mask** ưu tiên trung tâm.
5. Ở Color Grading, giữ white balance tương đối trung tính và chỉ chỉnh nhẹ contrast/saturation làm chuẩn để so sánh.

**Thử nghiệm đối chứng:** ghi nhận hai lần đi qua cửa, một lần dùng auto và một lần khóa exposure bằng cặp Min/Max bằng nhau. Khi khóa exposure, bầu trời có thể rất sáng hoặc phòng rất tối; đây là bằng chứng về chênh lệch độ chói thật của cảnh, không phải lỗi của volume.

### 5.3. Cấu hình volume cho phòng

1. Thêm `PP_Interior`, tắt **Infinite Extent (Unbound)**, chỉnh kích thước bao quanh phòng và vùng cửa chuyển tiếp.
2. Đặt **Priority = 10**, **Blend Weight = 1**; thử **Blend Radius** khoảng `200 cm` ở dự án dùng tỷ lệ Unreal mặc định, rồi điều chỉnh theo vận tốc camera và kích thước cửa.
3. Bật override **White Balance** hoặc các tham số **Midtones/Shadows** cần thay đổi; tạo tông ấm vừa phải so với ngoài sân.
4. Thử **Bloom** nhẹ quanh đèn và **Vignette** rất nhẹ nếu phù hợp phong cách. Chỉ bật override của hai hiệu ứng này ở volume nội thất.
5. Cho camera tiến chậm và nhanh qua ranh giới. Quan sát xem màu có nhảy ở mép hộp, vùng sáng có bị cháy và vật thể ở cửa có bị đổi màu quá đột ngột không.

Đừng dùng `PP_Interior` để tăng exposure quá nhiều nếu mục đích là giải quyết một góc phòng thiếu đèn. Trước tiên hãy xem lại nguồn sáng, vật cản, cường độ và cách ánh sáng gián tiếp đi vào phòng; dùng local exposure khi chính sự chênh sáng trong cùng khung hình mới là khó khăn.

### 5.4. Bảng ghi nhận kết quả

| Vị trí/tình huống | Quan sát cần ghi | Kết quả mong đợi |
|---|---|---|
| Camera đứng ở sân | Độ chói nền trời, màu của vật mẫu, histogram | Tông nền nhất quán, vùng sáng không bị mất chi tiết vô cớ. |
| Camera nhìn vào cửa từ sân | Camera có đổi exposure quá nhanh không? | Thay đổi có chủ đích, không nhấp nháy theo các vật sáng ở mép ảnh. |
| Camera đi qua ngưỡng cửa | Màu ấm chuyển tiếp như thế nào? | Không có đường ranh màu rõ ràng khi Blend Radius được thiết lập thích hợp. |
| Camera đứng giữa phòng | Mức nhìn rõ của vật tương tác, đèn và góc tối | Người chơi đọc được mục tiêu gameplay mà vẫn nhận thấy không gian tối. |
| Camera quay nhanh trong phòng | DOF, motion blur, bloom ảnh hưởng tới vật thể ra sao? | Không che đối tượng cần phản ứng nhanh hoặc gây khó chịu quá mức. |

## 6. Điều khiển hậu kỳ lúc chạy game bằng Blueprint và C++

**Volume trong level** phù hợp cho khác biệt theo vị trí. **PostProcessComponent** gắn với Actor hoặc camera phù hợp cho một trạng thái gameplay thay đổi theo thời gian, ví dụ nhân vật bị choáng, bước vào chế độ nhìn đêm hoặc cinematic chuyển sang một tông màu khác.

### 6.1. Blueprint: nội suy hiệu ứng theo trạng thái

Ví dụ xây dựng hiệu ứng ngắn khi nhân vật bị choáng:

1. Thêm **PostProcessComponent** vào Actor quản lý hiệu ứng hoặc camera; cấu hình phạm vi phù hợp (Unbound nếu cần áp dụng dù camera ở bất cứ đâu).
2. Trong **Post Process Settings** của component, chỉ override những thứ cần thay, ví dụ Saturation, Vignette hoặc Chromatic Aberration. Đặt **Blend Weight = 0** ban đầu.
3. Khi nhận sự kiện gameplay `OnStunned`, chạy **Timeline** với giá trị float từ `0 → 1` trong một khoảng ngắn; dùng giá trị Timeline để cập nhật **Blend Weight**. Khi hết choáng, đảo Timeline về `0`.
4. Xác nhận sự kiện không tạo thêm volume/component mỗi lần kích hoạt; dùng lại component hiện có. Hạn chế cập nhật hàng chục trường PostProcessSettings mỗi Tick khi chỉ cần đổi một Blend Weight.

```text
OnStunned
    └── Timeline: Alpha 0 → 1
            └── PostProcessComponent.BlendWeight = Alpha

OnRecovered
    └── Reverse Timeline: Alpha 1 → 0
            └── PostProcessComponent.BlendWeight = Alpha
```

Trong Blueprint, có thể cập nhật struct **PostProcessSettings** thông qua các node thao tác struct và gán lại vào đối tượng tương ứng. Các trường được thay đổi phải bật override tương ứng. Nếu đã có một component chứa sẵn bộ hiệu ứng, nội suy Blend Weight đơn giản và ít có nguy cơ quên trường override hơn.

### 6.2. C++: điều chỉnh Exposure Compensation của volume

Đoạn mã sau minh họa một hàm tiện ích nhận tham chiếu đến `APostProcessVolume` đã được đặt và gán trong level. Nó chỉ thay đổi exposure compensation, không thay đèn hay chế độ đo sáng:

```cpp
#include "CoreMinimal.h"
#include "Engine/PostProcessVolume.h"

void SetExposureCompensation(APostProcessVolume* Volume, float BiasEV)
{
    if (!IsValid(Volume))
    {
        return;
    }

    FPostProcessSettings& Settings = Volume->Settings;
    Settings.bOverride_AutoExposureBias = true;
    Settings.AutoExposureBias = BiasEV;
}
```

`AutoExposureBias` là tên trường C++ tương ứng với **Exposure Compensation** trong giao diện. Khi triển khai trong lớp Actor/GameMode/Controller, khai báo hàm trong lớp tương ứng và giữ tham chiếu tới volume bằng `UPROPERTY` thích hợp, kiểm tra hợp lệ trước khi dùng. Nếu muốn đổi hiệu ứng từ Blueprint, có thể viết phương thức `UFUNCTION(BlueprintCallable)` trong một Actor/component quản lý hậu kỳ.

Đối với hiệu ứng kéo dài nhiều frame, nên tạo một phương thức điều khiển trạng thái rồi nội suy giá trị hoặc Blend Weight theo thời gian. Tránh thay đổi Priority, tạo/xóa Actor volume hoặc sao chép toàn bộ PostProcessSettings liên tục chỉ để xử lý một hiệu ứng chuyển cảnh.

## 7. Kiểm thử, chẩn đoán và đo hiệu năng

### 7.1. Khi thông số không có tác dụng

Kiểm tra theo thứ tự sau để tránh đổi hàng loạt giá trị vô ích:

1. **Volume có đang Enabled?** Camera đang ở bên trong phạm vi nếu Unbound tắt? Blend Weight có lớn hơn `0`?
2. **Override của trường có được bật?** Đổi số nhưng ô override không bật thường không tác động như mong đợi.
3. **Có volume khác Priority cao hơn không?** Camera hoặc PostProcessComponent có cài đặt ghi đè/pha trộn khác không?
4. **Viewport có đang ghi đè exposure?** Đặt về *Game Settings* hoặc trạng thái dùng cài đặt game để tránh EV100 slider thử nghiệm của Editor làm sai so sánh.
5. **Renderer/scalability/platform có hỗ trợ hiệu ứng đó?** Ví dụ cùng một tùy chọn reflection có thể cho kết quả khác giữa SSR, Lumen và các nền tảng.
6. **Có nhầm vấn đề chiếu sáng với post process?** Thử vô hiệu hậu kỳ bằng các tùy chọn hiển thị thích hợp để phân biệt lỗi vật liệu, ánh sáng và xử lý ảnh cuối.

### 7.2. Quan sát exposure bằng biểu đồ

Trong Level Viewport, mở **Show → Visualize → HDR (Eye Adaptation)** ở các phiên bản hỗ trợ. Chế độ này biểu diễn độ chói/histogram và các giá trị exposure liên quan. Khi dùng auto, theo dõi:

- **Target EV100:** mức exposure mà thuật toán đang hướng đến.
- **Actual EV100:** mức exposure hiện tại, có thể di chuyển dần về mục tiêu khi camera thay đổi góc nhìn.
- **Final exposure sau compensation:** mức kết quả sau các điều chỉnh exposure; cần đọc cùng compensation để không nhầm sai số đo sáng với thao tác chủ động của người thiết kế.

Nếu nhìn từ nền đen ra cửa sổ làm biểu đồ thay đổi cực mạnh, hãy thử chỉnh phạm vi đo sáng, histogram percentile, metering mask và tốc độ thích nghi. Khi so sánh hai cấu hình, đặt camera tại đúng vị trí, dùng cùng nguồn sáng, độ phân giải, chất lượng và khoảng thời gian ổn định sau chuyển cảnh.

### 7.3. Đánh giá hiệu năng ở đúng nền tảng

Sử dụng các công cụ như `stat gpu`, GPU Visualizer/`profilegpu` (nơi được hỗ trợ) và Unreal Insights để xác định nhóm pass tốn thời gian GPU. Đo tại các cảnh có cả vùng ngoài trời, nội thất và nhiều nguồn sáng mạnh; thay đổi một nhóm hiệu ứng mỗi lần để xác định tác nhân chính.

Đặc biệt kiểm tra Bloom, DOF, Motion Blur, Local Exposure, các hiệu ứng phản xạ và vật liệu post process tùy chỉnh. Chi phí tùy theo độ phân giải, công nghệ upscale như TSR, renderer, chất lượng hiệu ứng và GPU cụ thể. Hiệu ứng chạy đẹp ở viewport Editor không bảo đảm cùng hiệu năng/diện mạo khi đóng gói lên máy đích, thiết bị di động hay chế độ HDR của màn hình.

## 8. Những lỗi thiết kế phổ biến

| Triệu chứng | Nguyên nhân có khả năng | Hướng xử lý |
|---|---|---|
| Camera tối/sáng liên tục khi lia qua cửa sổ | Histogram bị chi phối bởi vùng quá sáng hoặc phạm vi auto quá rộng | Xem HDR (Eye Adaptation), cân nhắc Metering Mask, percentile, giới hạn EV và Speed Up/Down. |
| Đã đổi exposure trong volume nhưng ảnh không đổi | Chưa bật override, camera ngoài bounds hoặc viewport khóa exposure riêng | Kiểm tra Enabled, Unbound/bounds, Blend Weight, Priority, checkbox override và Game Settings. |
| Ảnh đẹp ở một góc nhìn nhưng cháy trắng khi sang góc khác | Cân chỉnh exposure/màu dựa trên một khung hình duy nhất | So sánh trong/ngoài trời, thử khóa exposure để chẩn đoán ánh sáng thực và tonemapping. |
| Màu thay đổi đột ngột tại cửa phòng | Volume khu vực có Blend Radius nhỏ hoặc thay đổi nhiều tham số cùng lúc | Tăng vùng chuyển tiếp phù hợp và chỉ override những giá trị cần thiết. |
| Nhân vật/đồ vật khó nhìn sau khi grade | Bóng tối bị nén, saturation/contrast cực đoan hoặc DOF, bloom quá mạnh | Dùng mẫu màu trung tính, kiểm tra đối tượng gameplay trong cả ba dải Shadows/Midtones/Highlights. |
| Hình ảnh có halo quanh đường biên vùng sáng/tối | Local Exposure đẩy quá mức trên cảnh tương phản cao | Giảm mức local correction, chỉnh đèn và global exposure trước. |
| Có tuỳ chọn nhưng kết quả khác so với video hướng dẫn | Khác phiên bản Unreal, renderer, scalability hoặc chế độ camera | Xác minh chức năng đang hoạt động ở cấu hình hiện tại; không áp preset mù quáng. |

## 9. Bài tập tự thực hành

**Đề bài:** Với level sân → hành lang → phòng tối đã dựng, tạo một hình ảnh nhất quán và cho camera chuyển tiếp tự nhiên. Không thêm effect chỉ vì muốn có nhiều effect.

**Yêu cầu thực hiện:**

1. Tạo một `PP_Global` Unbound dùng làm nền, một `PP_Interior` theo vùng có Priority cao hơn và Blend Radius rõ ràng.
2. Thử Auto Exposure Histogram khi đi vào/ra phòng, ghi lại việc thay đổi Speed Up/Speed Down; sau đó khóa exposure để đối chiếu với sự khác biệt ánh sáng thật của cảnh.
3. Áp màu ấm cho nội thất bằng White Balance hoặc Midtones nhưng giữ vật thể mục tiêu có thể nhận biết dễ dàng.
4. Chọn tối đa hai hiệu ứng bổ trợ từ Bloom, Vignette, DOF, Motion Blur hoặc Chromatic Aberration. Giải thích lý do chọn và ảnh hưởng tới khả năng quan sát.
5. Thêm một Blueprint Timeline điều khiển Blend Weight của PostProcessComponent để mô phỏng hiệu ứng bị choáng, hoặc viết đoạn logic C++ thay đổi Exposure Compensation theo sự kiện.
6. Chụp lại cùng một góc camera trước/sau điều chỉnh và kiểm tra ít nhất một cảnh có nguồn sáng ở mép khung hình; ghi nhận hiệu năng tại nền tảng mục tiêu nếu có sẵn.

**Tiêu chí tự đối chiếu:**

- [ ] Volume nền hoạt động toàn cảnh, volume nội thất chỉ tác động ở vùng mong muốn.
- [ ] Biết chỉ ra tác động của Enabled, Priority, Blend Radius, Blend Weight và override checkbox.
- [ ] Phân biệt exposure tự thích nghi, exposure cố định và chênh lệch cường độ ánh sáng thực.
- [ ] Không có cú nhảy màu không mong muốn khi camera đi qua cửa.
- [ ] Vật thể quan trọng vẫn đọc rõ sau khi áp color grading và hiệu ứng.
- [ ] Có quan sát HDR (Eye Adaptation) hoặc đo kiểm cụ thể để giải thích một quyết định tinh chỉnh.

## 10. Câu hỏi ôn tập

1. Nếu `PP_Interior` có `Priority = 10` nhưng camera ngoài bounds và **Unbound** tắt, các override của nó có còn tác động không? Vì sao?
2. Vì sao đặt `Min EV100 = Max EV100` hữu ích khi so sánh hai cấu hình ánh sáng? Điều gì vẫn có thể khiến hình ảnh thay đổi?
3. Khi một nguồn sáng nhỏ ló vào mép khung hình làm exposure đổi liên tục, bạn kiểm tra công cụ nào và có thể điều chỉnh những tham số nào?
4. Vì sao tăng Bloom hoặc Local Exposure không phải phương pháp thay thế cho bố trí nguồn sáng hợp lý?
5. Nếu muốn tạo hiệu ứng hình ảnh kéo dài nửa giây khi nhân vật bị trúng đòn, vì sao nội suy Blend Weight của một component có sẵn thường dễ quản lý hơn việc tạo volume mới liên tục?

**Gợi ý tự đối chiếu:** (1) Không, volume theo vùng cần camera nằm trong phạm vi tác động/chuyển tiếp. (2) Vì loại bỏ biến số eye adaptation; nguồn sáng, phản xạ, góc nhìn và các hiệu ứng khác vẫn có thể đổi ảnh. (3) Dùng HDR (Eye Adaptation), kiểm tra Metering Mask, Low/High Percent, min/max EV và tốc độ thích nghi. (4) Chúng xử lý ảnh cuối, không thay đổi đúng bản chất chiếu sáng, có thể tạo cháy sáng/halo. (5) Dễ nội suy, bật/tắt và tái sử dụng cấu hình, ít rủi ro tạo thêm Actor hoặc xung đột Priority.

## Tài liệu tham khảo

- Epic Games, [Post Process Effects in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/post-process-effects-in-unreal-engine): Volume settings, blending, Priority và các nhóm hiệu ứng.
- Epic Games, [Auto Exposure in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine): Metering Mode, EV100, Speed Up/Down, HDR (Eye Adaptation) và Exposure Metering Mask.

**Ghi nhớ khi triển khai:** xây dựng ánh sáng và vật liệu đúng trước; dùng Post Process Volume để kiểm soát cách khung hình được hiển thị; đo kiểm trên cả hành trình camera và cấu hình phần cứng của game. Một bộ hậu kỳ tốt giúp người chơi hiểu cảnh và hành động nhanh hơn, không chỉ làm ảnh chụp trong Editor trông ấn tượng.
