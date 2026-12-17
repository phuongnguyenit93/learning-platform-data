# Kiểm thử nguyên mẫu XR trên thiết bị thật với không gian hẹp, ánh sáng thay đổi, gián đoạn và người dùng có mức thoải mái khác nhau

> **Chương:** Thực hành XR  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng **kịch bản kiểm thử nguyên mẫu VR, MR/passthrough hoặc AR cầm tay trên thiết bị thật**, không đồng nhất các khả năng theo dõi không gian của ba hình thức XR.
2. Chuẩn bị vùng thử an toàn trong **không gian hẹp**, chọn tương tác ngồi/đứng tại chỗ, không yêu cầu đi bộ qua chướng ngại vật hoặc vượt ranh giới bảo hộ.
3. Thay đổi **điều kiện chiếu sáng có kiểm soát** và xác minh tracking, neo nội dung, độ tương phản UI, khả năng tương tác và sự ổn định của trải nghiệm.
4. Kiểm tra **gián đoạn**: mất tracking, khóa/mở thiết bị, app pause/focus, tháo/đeo headset, mất kết nối tay cầm và quay lại phiên XR.
5. Thu thập **dữ liệu kỹ thuật và phản hồi về mức thoải mái**, có tiêu chí dừng ngay khi người tham gia thấy khó chịu hoặc mất an toàn.
6. Viết một component Unity ghi nhận trạng thái focus/pause/head tracking và một bộ kiểm thử C# cho chính sách cho phép tiếp tục locomotion; biết giới hạn của kết quả mô phỏng.
7. Lập bảng PASS/FAIL/CHƯA THỬ và báo cáo có điều kiện tái hiện, mức độ nghiêm trọng, video/log có sự đồng ý và quyết định sửa trước khi thử rộng.

## 1. Vì sao bản chạy được trong Editor chưa phải là nguyên mẫu XR đã được kiểm thử?

XR gắn tương tác của người chơi với **đầu, tay, camera, không gian vật lý và cơ chế tracking của hệ điều hành**. XR Device Simulator hoặc chạy trong Editor giúp kiểm tra luồng menu, tương tác và trạng thái gameplay, nhưng không thể khẳng định người thật đang đứng an toàn trong phòng nhỏ, camera có ổn định dưới đèn yếu hay headset có khôi phục đúng sau khi người dùng tháo ra.

Một nguyên mẫu XR có thể xuất hiện đúng khi Play Mode nhưng gặp vấn đề trên thiết bị:

- **VR:** người chơi ở gần tường, cần bước tới để chọn một vật; ranh giới play area hoặc guardian không cho phép. Hành vi bắt buộc di chuyển vật lý làm trải nghiệm không thể hoàn tất.
- **MR/passthrough:** nội dung ảo che đồ thật hoặc khó đọc trên nền nhiều tương phản; chất lượng passthrough, depth/occlusion phụ thuộc headset và quyền truy cập.
- **AR trên điện thoại:** camera nhận ít đặc trưng bề mặt, tracking/plane detection chập chờn khi ánh sáng thấp hoặc bị lóa; object neo có thể lệch khi người dùng quay lại.
- **Mọi hình thức:** notification, ứng dụng chuyển nền, mất tracking hoặc kết nối controller gây stuck input, lặp audio, lỗi anchor hoặc UI bị kẹt.
- **Người dùng khác nhau:** có người thoải mái với smooth locomotion, người khác cần teleport, snap turn, độ cao tương tác thấp hơn và thời gian sử dụng ngắn.

### Ba biến cần tách khi kiểm thử

| Nhóm biến | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Môi trường vật lý** | Có thao tác được mà không va chạm hoặc phải với tay ngoài vùng an toàn? | Phòng hẹp, ghế, dây cáp, vật cản, mặt bàn. |
| **Theo dõi và nền tảng** | Sensor, camera, controller, ứng dụng có mất/khôi phục trạng thái? | Đèn dịu/mạnh, chuyển focus, tracking loss, headset sleep. |
| **Con người và tương tác** | Người thử có hiểu nhiệm vụ, điều khiển được và thoải mái? | Teleport/snap turn, kích thước UI, cao độ, phản hồi xúc giác/âm thanh. |

**Không lấy sự vắng mặt của crash làm tiêu chí PASS duy nhất.** Một phiên không crash nhưng người dùng phải đi sát mép phòng hoặc thấy chóng mặt là thất bại về thiết kế và an toàn.

```mermaid
flowchart TD
    A[Build XR chạy trên thiết bị] --> B[An toàn không gian và chuẩn bị]
    B --> C[Baseline tracking / UI / tương tác]
    C --> D[Thử một điều kiện: ánh sáng, gián đoạn hoặc preset]
    D --> E[Quan sát tracking, tương tác, frame time, phản hồi]
    E --> F{An toàn và thoải mái?}
    F -->|Không| G[Dừng thử, tháo headset an toàn, ghi vấn đề]
    F -->|Có| H[Đối chiếu điều kiện PASS/FAIL]
    H --> I[Sửa một nguyên nhân và thử lại]
```

## 2. Phân loại thiết bị trước khi lập test

Không có một API tracking hay cách thiết lập play area dùng đúng cho mọi thiết bị XR.

| Thiết bị/hình thức | Nguồn tracking thường liên quan | Rủi ro đặc thù | Điều kiện phải kiểm tra |
| --- | --- | --- | --- |
| **Standalone VR headset** | Head pose, controller/hand tracking, tracking origin, hệ ranh giới của runtime. | Vấp đồ thật, mất hướng khi đeo headset, motion sickness, headset ngủ khi tháo. | Vùng chơi an toàn, pose/controller, recenter, hồi phục khi tracking bị mất. |
| **MR headset dùng passthrough** | Tracking của headset, camera passthrough, anchor/depth khi nền tảng hỗ trợ. | Nội dung ảo làm khó nhìn đồ thật, passthrough kém trong ánh sáng thấp, độ trễ và occlusion sai. | Quyền truy cập, khả năng nhìn vật cản, lớp UI trên nền thực, fallback khi passthrough unavailable. |
| **Mobile AR (Android/iOS)** | Camera + motion sensors qua AR subsystem, AR session/tracking state. | Texture bề mặt nghèo, lóa, low light, camera permission, OS pause. | Camera permission, ARSession tracking, relocalization, độ bền anchor/plane và readability. |
| **PC VR nối dây/không dây** | XR runtime của máy, headset/controller qua kết nối PC. | Dây cáp, thay đổi focus cửa sổ, PC load, loss of link. | Quản lý dây, guardian của headset, focus/resume, frametime và disconnect. |

Ví dụ về giao thức thử nên nêu rõ **model thiết bị, phiên bản OS, Unity, OpenXR/AR Foundation/XR Interaction Toolkit (nếu dùng), renderer và build configuration**. Không viết báo cáo “XR hoạt động” khi mới thử một điện thoại không có headset, hoặc “tracking tốt” chỉ từ dữ liệu XR Device Simulator.

### Unity stack cần xác minh

- **XR Plug-in Management / OpenXR:** runtime/device feature và interaction profile phù hợp headset. Một số tính năng (hand tracking, passthrough, anchors, boundaries) yêu cầu plugin hoặc extension riêng theo nền tảng.
- **XR Interaction Toolkit (XRI):** XR Origin, ray/direct interactors, locomotion providers, input actions và UI interaction. Tên component/API có thể thay đổi giữa các phiên bản XRI.
- **AR Foundation:** ARSession, ARCameraManager, tracking/plane/anchor managers theo mức hỗ trợ ARCore/ARKit hoặc provider khác. Không giả định dữ liệu ánh sáng hay plane luôn có sẵn.
- **Unity Profiler / platform performance tools:** CPU/GPU frame time, allocation, thermal/battery diagnostics. Một bản build bật nhiều instrumentation có thể khác bản phát hành.

Trong bài này, các mã kiểm tra **head tracking** áp dụng chủ yếu cho thiết bị VR/MR với XR InputDevices. **Mobile AR cần quan sát ARSession/tracking của provider**, không được xem `XRNode.Head` invalid trên điện thoại là một lần tracking loss.

## 3. Preflight: an toàn, quyền riêng tư và vùng thử hẹp

Trước khi đeo headset hoặc bật AR camera, thực hiện **kiểm tra vật lý**. Việc một headset có ranh giới bảo hộ **không thay thế kiểm tra môi trường**; tính năng này cũng không có cùng hành vi trên mọi thiết bị.

1. **Dọn chướng ngại vật:** dây cáp, ghế xoay, kính, đồ sắc, đồ vỡ, thú nuôi và vật cản ở tầm tay. Không thử trong lối đi có người qua lại hoặc gần cầu thang/ban công.
2. **Chọn tư thế:** nếu không đủ vùng di chuyển an toàn, chuyển nguyên mẫu sang **ngồi hoặc đứng tại chỗ**. Đưa vật tương tác vào tầm với bằng virtual interaction, ray và teleport; **không yêu cầu người thử di chuyển để lấy vật**.
3. **Thiết lập vùng an toàn của thiết bị:** theo hướng dẫn runtime/headset; kiểm tra ranh giới thực địa, vị trí ghế và chiều cao sàn/tracking origin. Không vô hiệu hóa guardian/boundary chỉ để chạy được bài test.
4. **Có người hỗ trợ quan sát:** người trợ giúp đứng bên ngoài phạm vi tương tác, không bất ngờ chạm/kéo người đeo headset. Người thử có thể dừng hoặc tháo headset bất kỳ lúc nào.
5. **Thiết bị và sức khỏe:** vệ sinh thiết bị, điều chỉnh đai/fit và IPD theo hướng dẫn của nhà sản xuất, kiểm tra pin/nhiệt và audio volume vừa phải. Không ép người đang thấy khó chịu tiếp tục.
6. **Dữ liệu cá nhân:** thông báo sẽ ghi gì (sự kiện tracking, thời điểm, kết quả nhiệm vụ, mức khó chịu tự báo). Không ghi camera passthrough, mặt, giọng nói hay dữ liệu phòng của người thử nếu không thực sự cần và chưa có sự đồng ý.

### Ví dụ cách đánh giá một phòng hẹp

Giả sử phòng có **2,4 m × 2,2 m**. Nếu tạm dành **0,6 m** khoảng cách tránh tường ở mỗi phía, vùng hình học còn lại chỉ:

\[
(2{,}4-2\times0{,}6)\times(2{,}2-2\times0{,}6)
=1{,}2\times1{,}0=1{,}20\ \mathrm{m}^2.
\]

Đây là **phép tính minh họa**, *không phải* kích thước được nhà sản xuất xác nhận an toàn cho room-scale XR. Tủ, bàn, chuyển động tay, ranh giới runtime và người giám sát có thể làm vùng khả dụng **nhỏ hơn**. Trong ví dụ này, **chọn seated/stationary**, không tổ chức trò chơi đòi đi bộ hoặc bước lùi. Nếu phòng không đủ điều kiện theo yêu cầu thiết bị, **không chạy thử với headset tại đó**.

### Quy tắc dừng ngay

Dừng phiên nếu có bất kỳ tình huống: người dùng chóng mặt, buồn nôn, đau đầu, nhức mắt, mất thăng bằng, đau/khó chịu, bất ngờ tiếp cận vật cản, mất hướng trong không gian, hoặc thiết bị báo nóng/bất thường. Không cần chờ người thử đạt “điểm khó chịu đủ cao”. Khi dừng, giúp người thử trở lại trạng thái ổn định theo cách an toàn, không tiếp tục một bài thử chỉ để đủ dữ liệu.

Dừng phiên nếu có bất kỳ tình huống: người dùng chóng mặt, buồn nôn, đau đầu, nhức mắt, mất thăng bằng, đau/khó chịu, bất ngờ tiếp cận vật cản, mất hướng trong không gian, hoặc thiết bị báo nóng/bất thường. Không cần chờ người thử đạt “điểm khó chịu đủ cao”. Khi dừng, giúp người thử trở lại trạng thái ổn định theo cách an toàn, không tiếp tục một bài thử chỉ để đủ dữ liệu.

## 4. Thiết kế ma trận thử: đổi một điều kiện mỗi lượt

Một buổi thử nhỏ có thể gồm **một baseline** và bốn nhóm biến: không gian, ánh sáng, gián đoạn, mức thoải mái. Không trộn ngay “phòng hẹp + đèn yếu + ngắt kết nối + smooth locomotion” vì sẽ khó phân biệt nguyên nhân và không đảm bảo an toàn.

| Mã ca | Điều kiện đầu vào | Hoạt động kiểm tra | Dữ liệu cần ghi |
| --- | --- | --- | --- |
| **B0** | Vị trí an toàn, ánh sáng ổn định, không ngắt ứng dụng, preset thoải mái mặc định. | Mở scene, nhìn mục tiêu, trỏ/chọn vật, đóng menu, thoát. | Khả năng hoàn thành, tracking state, input, frame time, lỗi. |
| **S1** | Phòng hẹp như ví dụ mục 3, **ngồi/đứng tại chỗ**, không đi bộ. | Trỏ tới đối tượng trong tầm với, dùng ray nếu cần, thao tác Pause/Reset View. | Va chạm/rủi ro va chạm (mục tiêu 0), vật ngoài tầm, vị trí UI. |
| **L1–L3** | Ba điều kiện chiếu sáng ổn định được thiết kế riêng, không chiếu thẳng vào mắt/camera. | Đặt/giữ anchor, nhìn và tương tác cùng một mục tiêu, kiểm tra relocalization. | Lost/recovered tracking, độ lệch object, visibility/contrast, thời gian phục hồi. |
| **I1** | Chuyển app xuống nền rồi trở lại theo cách OS hỗ trợ. | Đang mở menu hoặc giữ vật, sau đó resume. | Focus/pause events, trạng thái input, audio, vị trí/anchor còn hợp lệ. |
| **I2** | Mất tracking hoặc controller disconnect theo cách **không nguy hiểm** và được runtime cho phép. | Tạm ngừng interaction, kiểm tra thông báo; phục hồi rồi thao tác lại. | Không stuck input, không teleport sai, thời gian phục hồi, fallback. |
| **C1–C2** | Preset tương tác theo lựa chọn của người dùng. | Hoàn thành cùng một nhiệm vụ đơn giản; người thử có quyền dừng. | Thành công nhiệm vụ, mức thoải mái tự báo, ưu tiên điều khiển. |

**Các ca trên là những phép thử độc lập.** `L1–L3` không bắt buộc được thực hiện trong chính phòng hẹp của `S1`. Chỉ kết hợp biến sau khi từng ca đơn lẻ đã an toàn và có mục tiêu cụ thể.

### Điều kiện ánh sáng có thể tái hiện

Đối với **AR camera/MR passthrough**, độ sáng và đặc trưng bề mặt thực tế quan trọng. Có thể chuẩn bị:

| Mã | Độ rọi mục tiêu để tham khảo | Môi trường mô tả |
| --- | ---: | --- |
| **L1** | Xấp xỉ **100 lux** nếu có thiết bị đo | Ánh sáng trong nhà tương đối dịu, vẫn **đủ nhìn và đi lại an toàn**. |
| **L2** | Xấp xỉ **350 lux** | Phòng chiếu sáng đều, bề mặt có họa tiết rõ. |
| **L3** | Xấp xỉ **700 lux** | Phòng sáng hơn nhưng tránh lóa, ánh sáng trực tiếp vào camera và phản xạ chói. |

Các giá trị lux **chỉ là dữ kiện để tổ chức bài thực hành**, không phải ngưỡng tracking được Unity, OpenXR, ARCore hay ARKit bảo đảm. Nếu không có lux meter, ghi **loại đèn, vị trí, thời điểm, cửa sổ, các vùng phản xạ và ảnh mô tả môi trường không chứa thông tin nhạy cảm** thay vì điền số lux bịa ra. Không dùng nhấp nháy/strobe/laser hoặc cố ý làm tối tới mức mất an toàn để thử tracking.

**Giữ nguyên:** thiết bị, scene, mục tiêu ảo, hướng camera khởi đầu, khoảng cách đến bề mặt, chiều cao, quy trình reset và độ phân giải. Thay đổi **ánh sáng** nhưng không đồng thời đổi texture của bàn, thêm vật động hoặc di chuyển anchor.

### Gián đoạn cũng cần chia nguyên nhân

- **Pause/focus:** có thể đến từ thông báo, chuyển ứng dụng hoặc OS; hành vi callback tùy nền tảng.
- **Tracking loss:** cảm biến/controller/head pose không đủ tin cậy; **không đồng nghĩa** ứng dụng đã mất focus.
- **Headset removal/sleep:** thiết bị có thể thay đổi trạng thái session, render hoặc input; không bảo đảm mọi runtime phát cùng callback theo thứ tự.
- **Kết nối bị ngắt:** Bluetooth controller hoặc link PC VR mất kết nối; thiết bị có thể bị đánh dấu invalid và được phát hiện lại khi reconnect.
- **Permission change:** trên mobile AR có thể mất quyền camera; đây là đường lỗi độc lập cần xử lý rõ với màn hướng dẫn/thoát an toàn.

Đừng cố ý gây tracking loss bằng cách che mắt người thử, xoay giật mạnh hay đưa họ sát tường. Có thể dùng tình huống không nguy hiểm do người vận hành quản lý, chức năng mô phỏng trong bản debug cho logic ứng dụng, và xác minh vật lý chỉ khi điều kiện thực sự an toàn.

## 5. Thước đo và tiêu chí nghiệm thu trước khi chạy thử

Một bảng chỉ ghi “có/không chạy” là quá thô. Mỗi ca nên có **sự kiện, thước đo, ngưỡng hoặc quy tắc đạt**, với đơn vị và phương pháp quan sát tường minh.

| Thước đo | Cách quan sát | Điều cần tránh |
| --- | --- | --- |
| **Mất tracking** | Log trạng thái session/head/controller và mốc thời gian. | Gán `XRNode.Head` invalid của mobile AR thành tracking loss. |
| **Thời gian phục hồi** | Mốc bắt đầu lại trạng thái tracking tin cậy trừ mốc phát hiện mất tracking; đơn vị giây. | Tính thời gian app ở nền như thời gian “tracking bị mất” nếu hai trạng thái khác nhau. |
| **Độ lệch đối tượng/anchor** | So với mốc vật lý cố định bằng cách đo phù hợp; mm hoặc cm, ghi phương pháp/sai số. | Đo “lệch 5 cm” chỉ bằng ấn tượng nhìn nếu cần chứng cứ định lượng. |
| **CPU/GPU frame time** | Profiler/player telemetry, median/P95 và số frame vượt ngân sách. | Đồng nhất FPS Editor với thời gian render trên headset thật. |
| **Thao tác input** | Số lần click/grab, thành công/thất bại, có stuck grab/held input sau gián đoạn không. | Chỉ tính số lần event mà không xem tác động gameplay. |
| **Mức thoải mái** | Câu trả lời tự báo, lựa chọn preset, người thử có muốn dừng không. | Suy cảm giác người dùng từ FPS, thời gian đứng hoặc nhịp tim. |
| **An toàn** | Có bất kỳ va chạm, gần vật cản, mất thăng bằng hoặc phải tháo headset bất ngờ không. | Tiếp tục test khi có dấu hiệu khó chịu chỉ để đạt đủ số mẫu. |

### Frame budget và khác biệt giữa các thiết bị

Với thiết bị chạy ở refresh rate \(f\), ngân sách **tham khảo** của một khung hình là:

\[
t_{\mathrm{budget}} = \frac{1000}{f}\ {\rm ms}.
\]

Ví dụ, nếu runtime thực sự chạy **72 Hz**, ngân sách xấp xỉ **13,89 ms**; ở **90 Hz**, khoảng **11,11 ms**. Tuy nhiên **runtime compositor, reprojection/spacewarp, synchronization, CPU/GPU overlap và platform throttling** khiến không thể dùng một con số profiler duy nhất để bảo đảm trải nghiệm mượt. Hãy ghi refresh rate và frame timing thực tế của thiết bị thay vì mặc định mọi headset là 90 Hz.

**Tiêu chí ban đầu để dự án tự xác nhận** (không phải chuẩn chung cho mọi XR):

- Không có sự cố an toàn hoặc dấu hiệu khó chịu bị bỏ qua; mọi phản hồi yêu cầu dừng đều được thực hiện.
- Sau `I1` hoặc `I2`, không giữ grab/locomotion input ở trạng thái pressed khi thực tế đã nhả; nếu chưa tracking lại được, hệ thống **khóa hành vi nguy hiểm và hiện thông báo**.
- Khi `L1–L3`, nhiệm vụ cốt lõi vẫn thực hiện được ở những điều kiện nền tảng hỗ trợ; nếu tracking chưa khả dụng, ứng dụng thông báo, ngừng tương tác phụ thuộc tracking và cho thử lại an toàn.
- Nội dung AR/MR không bị trôi tới mức mất mục đích thao tác; ngưỡng lệch cho từng ứng dụng (chẳng hạn **≤ 5 cm** cho một mô hình hướng dẫn đặt đồ) cần do nhóm xác định **trước khi đo** cùng quy trình đo.
- Thời gian phục hồi mục tiêu (ví dụ **≤ 5 giây** trong một ca ngắt ngắn do dự án định nghĩa) là **mục tiêu kiểm thử**; khi runtime/platform không thể đạt, ghi FAIL/giới hạn và sửa thiết kế hoặc fallback chứ không nói đó là khả năng được hệ thống bảo đảm.

**Không chấm PASS chỉ vì cả nhóm không thấy lỗi.** Chỉ chấm PASS khi đã chạy **đúng trường hợp trên thiết bị cần kiểm chứng**. Nếu thiết bị không có passthrough, lighting estimation hoặc hand tracking, ghi **N/A** kèm lý do thay vì PASS.

**Không chấm PASS chỉ vì cả nhóm không thấy lỗi.** Chỉ chấm PASS khi đã chạy **đúng trường hợp trên thiết bị cần kiểm chứng**. Nếu thiết bị không có passthrough, lighting estimation hoặc hand tracking, ghi **N/A** kèm lý do thay vì PASS.

## 6. Tạo bản build thử có khả năng quan sát trạng thái XR

Trước khi đưa người dùng vào môi trường thật:

1. **Dựng một scene nhỏ:** một XR Origin hoặc AR Session phù hợp nền tảng, một menu Pause/Exit, một target có thể chọn và một nhãn trạng thái tracking. Không đặt target bắt buộc bước ra khỏi chỗ ngồi.
2. **Kiểm tra plugin:** chọn XR Plug-in Management/OpenXR cho VR/MR hoặc AR Foundation + provider đúng Android/iOS; bật những permissions thực sự cần. Không bật mọi experimental feature chỉ vì muốn thử.
3. **Khóa cấu hình:** lưu build ID/commit, Unity version, package versions, graphics API, render scale, refresh rate được runtime chọn, quality level và input binding profile.
4. **Quy định reset:** cách trở về scene sạch, xóa anchor của chính bản thử nếu cần, recenter theo hướng dẫn runtime và cách thoát an toàn. Không gọi reset toàn bộ tracking subsystem bất chấp trạng thái user.
5. **Dùng bản build thực:** cài lên đúng headset/điện thoại; kiểm tra camera passthrough hoặc camera permission, audio, controller, focus và thái độ khi thiết bị mất tracking.
6. **Bật log có giới hạn:** ghi biến cố quan trọng (tracking đổi trạng thái, app pause/resume, lỗi asset/permission, kết thúc nhiệm vụ), **không ghi liên tục head pose/ảnh camera**. Việc hiển thị log trên HUD cần tránh che nội dung hoặc tăng CPU/GC.

### Phân biệt trạng thái trước khi ghi lỗi

Trong VR/MR dùng XR InputDevices, có thể đọc `CommonUsages.isTracked` của head device khi provider cung cấp feature đó. Kết quả cần ít nhất **ba trạng thái**:

- `Tracked`: feature tồn tại và báo head đang được theo dõi.
- `Lost`: feature tồn tại nhưng báo không được theo dõi.
- `Unknown`: không có device hợp lệ hoặc runtime không cung cấp feature; **không** có đủ dữ liệu để kết luận đang tracking tốt hay tracking mất.

Với mobile AR, head device có thể không tồn tại theo cùng cách; dùng **ARSession state/tracking state** thay vì diễn giải `Unknown` từ code VR thành lỗi. Những vấn đề như tracking origin, anchor drift, relocalization không được suy chỉ từ một boolean.

## 7. C# — quan sát head tracking, focus và pause trên headset

Mã sau dùng API cơ bản của **UnityEngine.XR**; dành cho nguyên mẫu **headset XR được provider hỗ trợ**. Nó không phụ thuộc loại headset cụ thể, không truy cập dữ liệu riêng tư và chỉ phát event khi trạng thái thay đổi. Để kiểm thử logic không cần headset, phần quyết định được tách thành hàm C# thuần.

Tạo file **`XrRuntimeState.cs`** trong runtime assembly:

```csharp
public enum XrHeadTracking
{
    Unknown,
    Tracked,
    Lost
}

public readonly struct XrRuntimeState
{
    public readonly XrHeadTracking Tracking;
    public readonly bool HasFocus;
    public readonly bool IsAppPaused;

    public XrRuntimeState(
        XrHeadTracking tracking, bool hasFocus, bool isAppPaused)
    {
        Tracking = tracking;
        HasFocus = hasFocus;
        IsAppPaused = isAppPaused;
    }
}

public static class XrRuntimeRules
{
    public static XrHeadTracking ResolveTracking(
        bool deviceValid, bool featureAvailable, bool tracked)
    {
        if (!deviceValid || !featureAvailable)
            return XrHeadTracking.Unknown;

        return tracked
            ? XrHeadTracking.Tracked
            : XrHeadTracking.Lost;
    }

    // Chính sách bảo thủ cho thao tác locomotion phụ thuộc head pose.
    // Unknown KHÔNG được coi là tracked.
    public static bool CanMove(XrRuntimeState state)
    {
        return state.HasFocus &&
               !state.IsAppPaused &&
               state.Tracking == XrHeadTracking.Tracked;
    }
}
```

Tạo **`XrHeadsetStateMonitor.cs`**:

```csharp
using System;
using UnityEngine;
using UnityEngine.XR;

public sealed class XrHeadsetStateMonitor : MonoBehaviour
{
    [SerializeField, Range(0.02f, 1f)]
    private float sampleIntervalSeconds = 0.2f;

    private float nextSampleTime;
    private XrHeadTracking tracking = XrHeadTracking.Unknown;
    private bool hasFocus = true;
    private bool appPaused;

    public int LostTransitions { get; private set; }
    public int RecoveredTransitions { get; private set; }
    public float LastTransitionRealtime { get; private set; }

    public XrRuntimeState Current => new XrRuntimeState(
        tracking, hasFocus, appPaused);

    public event Action<XrRuntimeState> StateChanged;

    private void OnEnable()
    {
        hasFocus = Application.isFocused;
        tracking = XrHeadTracking.Unknown;
        nextSampleTime = 0f;
        PublishState();
    }

    private void Update()
    {
        if (Time.unscaledTime < nextSampleTime)
            return;

        nextSampleTime = Time.unscaledTime +
            Mathf.Max(0.02f, sampleIntervalSeconds);

        InputDevice head = InputDevices.GetDeviceAtXRNode(XRNode.Head);
        bool tracked = false;
        bool featureAvailable =
            head.isValid &&
            head.TryGetFeatureValue(CommonUsages.isTracked, out tracked);

        XrHeadTracking next = XrRuntimeRules.ResolveTracking(
            head.isValid, featureAvailable, tracked);

        if (next == tracking)
            return;

        if (next == XrHeadTracking.Lost)
            LostTransitions++;
        if (tracking == XrHeadTracking.Lost &&
            next == XrHeadTracking.Tracked)
            RecoveredTransitions++;

        tracking = next;
        PublishState();
    }

    private void OnApplicationFocus(bool focused)
    {
        hasFocus = focused;
        if (!focused)
            tracking = XrHeadTracking.Unknown;
        nextSampleTime = 0f; // Sample lại khi app foreground.
        PublishState();
    }

    private void OnApplicationPause(bool paused)
    {
        appPaused = paused;
        if (paused)
            tracking = XrHeadTracking.Unknown;
        nextSampleTime = 0f;
        PublishState();
    }

    private void PublishState()
    {
        LastTransitionRealtime = Time.realtimeSinceStartup;
        StateChanged?.Invoke(Current);
    }
}
```

### Ý nghĩa và giới hạn

- `Update` chỉ **poll mỗi 0,2 giây** mặc định và thông báo khi tracking đổi; code **không ghi mọi head pose**, không tạo chuỗi log mỗi frame. Mất tracking ngắn hơn chu kỳ sample có thể **không được phát hiện**.
- `LostTransitions` đếm **lần monitor quan sát `Lost`**, không phải số lần mất tracking thực tế của phần cứng. Khi mất focus/OS pause, trạng thái bị reset sang `Unknown` để không dùng dữ liệu cũ khi resume.
- Nếu `InputDevice` invalid hoặc provider không có feature `isTracked`, `Current.Tracking` là `Unknown`. Đừng ép trạng thái này thành `Tracked` chỉ vì demo cần tiếp tục; cần phương thức tracking phù hợp nền tảng.
- `StateChanged` là event thông thường; component nào đăng ký phải **hủy đăng ký trong vòng đời**. Nếu publisher và listener đều ở cùng scene có teardown rõ, sẽ tránh listener còn sót khi unload.
- `Time.realtimeSinceStartup` dùng để đánh dấu **lúc quan sát** chứ không chứng minh thời điểm vật lý thực sự mất tracking. Khi app ngủ, callback và thời điểm sample có thể khác nhau theo runtime.

**Đặc biệt:** một monitor chỉ ghi trạng thái **không tự vô hiệu hóa** locomotion của XRI, nút grab hoặc physics. Hệ thống gameplay cần áp chính sách từ `XrRuntimeRules.CanMove` tại **đường phát lệnh** hoặc một gate điều khiển các locomotion providers mà dự án thực sự dùng.

### Ví dụ gate locomotion kiêm lựa chọn preset

Tạo **`XrLocomotionGate.cs`**. Kéo chính xác **bốn component provider** của XR Interaction Toolkit (hoặc hệ locomotion tương đương) do gate sở hữu vào Inspector; không gắn nhầm XR Origin, camera, tracking manager hoặc UI recovery. Gate này là **chủ sở hữu duy nhất** của trạng thái enabled các provider, vừa xử lý an toàn tracking vừa giữ lựa chọn thoải mái của người dùng.

```csharp
using UnityEngine;

public enum XrLocomotionPreset
{
    Comfort,
    Smooth
}

public sealed class XrLocomotionGate : MonoBehaviour
{
    [SerializeField] private XrHeadsetStateMonitor monitor;
    [SerializeField] private MonoBehaviour teleportProvider;
    [SerializeField] private MonoBehaviour snapTurnProvider;
    [SerializeField] private MonoBehaviour smoothMoveProvider;
    [SerializeField] private MonoBehaviour smoothTurnProvider;
    [SerializeField] private XrLocomotionPreset preset =
        XrLocomotionPreset.Comfort;

    private bool trackingAllowsMovement;

    private void OnEnable()
    {
        if (monitor != null)
            monitor.StateChanged += Apply;
        Apply(monitor != null
            ? monitor.Current
            : new XrRuntimeState(
                XrHeadTracking.Unknown, false, true));
    }

    private void OnDisable()
    {
        if (monitor != null)
            monitor.StateChanged -= Apply;
        trackingAllowsMovement = false;
        RefreshProviders();
    }

    private void Apply(XrRuntimeState state)
    {
        trackingAllowsMovement = XrRuntimeRules.CanMove(state);
        RefreshProviders();
    }

    public void ChooseComfortPreset()
    {
        preset = XrLocomotionPreset.Comfort;
        RefreshProviders();
    }

    public void ChooseSmoothPreset()
    {
        preset = XrLocomotionPreset.Smooth;
        RefreshProviders();
    }

    private void RefreshProviders()
    {
        bool comfort = trackingAllowsMovement &&
            preset == XrLocomotionPreset.Comfort;
        bool smooth = trackingAllowsMovement &&
            preset == XrLocomotionPreset.Smooth;

        SetProvider(teleportProvider, comfort);
        SetProvider(snapTurnProvider, comfort);
        SetProvider(smoothMoveProvider, smooth);
        SetProvider(smoothTurnProvider, smooth);
    }

    private static void SetProvider(MonoBehaviour provider, bool value)
    {
        if (provider != null && provider.enabled != value)
            provider.enabled = value;
    }
}
```

Trong demo, nếu mất tracking hoặc app chuyển nền, gate disable **cả bốn provider**. Khi trở lại `Tracked`, gate chỉ bật **cặp đã chọn** (`Teleport + Snap Turn` hoặc `Smooth Move + Smooth Turn`); không bật đồng thời các kiểu chuyển động xung đột. Hai nút tùy chọn có thể gọi `ChooseComfortPreset` và `ChooseSmoothPreset`.

**Đây chỉ là khung minh họa**, không phải giải pháp an toàn được chứng nhận: cần kiểm tra thiết bị có nút đang giữ, vận tốc/teleport pending và hệ input XRI phải **xóa lệnh cũ khi resume**, tránh dịch chuyển bất ngờ. Chỉ nên enable tự động nếu tương tác tiếp tục là an toàn; với ca rủi ro, yêu cầu người dùng xác nhận “Tiếp tục” trong tư thế ổn định. Một số providers có lifecycle `OnEnable` đặc biệt, cần thử trên đúng phiên bản XRI. Không có provider nào được gán thì gate không tạo khả năng locomotion mới.

**Đây chỉ là khung minh họa**, không phải giải pháp an toàn được chứng nhận: cần kiểm tra thiết bị có nút đang giữ, vận tốc/teleport pending và hệ input XRI phải **xóa lệnh cũ khi resume**, tránh dịch chuyển bất ngờ. Chỉ nên enable tự động nếu tương tác tiếp tục là an toàn; với ca rủi ro, yêu cầu người dùng xác nhận “Tiếp tục” trong tư thế ổn định. Một số providers có lifecycle `OnEnable` đặc biệt, cần thử trên đúng phiên bản XRI. Không có provider nào được gán thì gate không tạo khả năng locomotion mới.

## 8. Mobile AR: đo trạng thái phiên và ánh sáng theo cách khác

Trên điện thoại chạy AR Foundation, trạng thái `XRNode.Head` từ headset XR không phải thước đo chính. **ARSession** có quá trình kiểm tra hỗ trợ, khởi tạo và tracking; provider có thể cần thời gian tìm đặc trưng bề mặt hoặc relocalize sau khi ứng dụng quay lại.

Một cách quan sát phù hợp hơn là:

- Theo dõi **`ARSession.stateChanged`**, phân biệt `SessionTracking` với các trạng thái đang khởi tạo, không có tracking hoặc không được hỗ trợ.
- Nếu cần plane/anchor, đọc **tracking state của trackable cụ thể** mà hệ AR cung cấp; có session tracking không có nghĩa mọi plane/anchor đều tin cậy.
- Dùng **`ARCameraManager.frameReceived`** để đọc light estimation **nếu provider có cung cấp**. Dữ liệu này không phải máy đo lux và không nên so trực tiếp với ngưỡng lux ở mục 4.
- Khi camera permission bị từ chối hoặc app tạm ngừng, hiện hướng dẫn/hành động tiếp tục hợp lệ; không giả định AR tracking sẽ hồi phục tức thì.

### Ví dụ C# theo dõi thông tin AR

Tạo **`ArEnvironmentObserver.cs`** chỉ trong project có package **AR Foundation** và AR Camera Manager được cấu hình. Một project chỉ dùng VR/OpenXR không cần thêm file này.

```csharp
using UnityEngine;
using UnityEngine.XR.ARFoundation;

public sealed class ArEnvironmentObserver : MonoBehaviour
{
    [SerializeField] private ARCameraManager cameraManager;

    public ARSessionState LatestSessionState { get; private set; }
    public bool HasEstimatedBrightness { get; private set; }
    public float EstimatedBrightness { get; private set; }
    public int ObservedCameraFrames { get; private set; }

    private void OnEnable()
    {
        LatestSessionState = ARSession.state;
        ARSession.stateChanged += OnSessionStateChanged;

        if (cameraManager != null)
            cameraManager.frameReceived += OnCameraFrame;
    }

    private void OnDisable()
    {
        ARSession.stateChanged -= OnSessionStateChanged;

        if (cameraManager != null)
            cameraManager.frameReceived -= OnCameraFrame;
    }

    private void OnSessionStateChanged(
        ARSessionStateChangedEventArgs args)
    {
        LatestSessionState = args.state;
    }

    private void OnCameraFrame(ARCameraFrameEventArgs args)
    {
        ObservedCameraFrames++;
        var light = args.lightEstimation;

        // Optional: không phải mọi provider/frame đều có dữ liệu.
        HasEstimatedBrightness = light.averageBrightness.HasValue;
        if (HasEstimatedBrightness)
            EstimatedBrightness = light.averageBrightness.Value;
    }

    public bool CanPlaceNewObject =>
        LatestSessionState == ARSessionState.SessionTracking;
}
```

**Cảnh báo về API:** ví dụ dựa trên các API phổ biến của AR Foundation; hãy xác minh signature, assembly references và tính khả dụng light estimation theo phiên bản gói/provider của dự án. Một số nền tảng cần bật light estimation trong cấu hình camera; `HasEstimatedBrightness=false` không đồng nghĩa “đèn đã tắt”, mà là **không có giá trị hỗ trợ trong frame đó**.

`CanPlaceNewObject` chỉ là **điều kiện cần sơ bộ** về session; hệ đặt vật thật vẫn phải xác nhận raycast tới một **trackable phù hợp**, loại bề mặt, độ ổn định anchor và quyền camera. Không dùng property này làm chứng nhận chắc chắn người dùng có thể đặt vật ở bất kỳ đâu.

### Kiểm thử ánh sáng không làm méo dữ liệu

Với mỗi `L1–L3`, kiểm tra:

1. AR/MR camera nhìn cùng một bề mặt có đủ họa tiết; tránh thay vật mẫu giữa các lượt.
2. Ghi **ARSession state, tracking của anchor và số frame có light estimation**. Nếu provider không hỗ trợ, đánh dấu `UNAVAILABLE`, không tự tạo một giá trị giả.
3. Mở một object cố định, di chuyển thiết bị **chậm, an toàn**, quay lại vị trí đánh dấu và ước lượng/đo lệch theo phương pháp đã thống nhất.
4. Quan sát UI text và vật ảo có đọc/nhìn được trên nền sáng khác nhau không; cần kiểm tra cả **tương phản**, không chỉ tracking.
5. Chỉ thay độ sáng **ổn định theo từng lượt**, không dùng ánh sáng nhấp nháy hoặc cố tạo mất tracking bằng hành vi gây nguy hiểm.

## 9. Thiết kế và thử preset mức thoải mái

**Thoải mái là phản hồi của từng người**, không suy từ việc model XR có hỗ trợ smooth turn. Người thử nên được giải thích lựa chọn và có thể chọn preset thận trọng nhất mà **không phải thử chế độ gây khó chịu** trước.

| Thuộc tính | **Comfort/Conservative** (mặc định gợi ý) | **Smooth/Opt-in** |
| --- | --- | --- |
| Chuyển vị trí ảo | **Teleport** hoặc tương tác đứng/ngồi tại chỗ | Smooth/continuous movement khi người dùng chọn và không có rủi ro vật lý |
| Xoay thế giới ảo | **Snap turn**, có thể cho chỉnh góc | Continuous turn có chỉnh tốc độ, không mặc định bật |
| Tốc độ chuyển động | Giới hạn, tăng/giảm từ từ; tránh đổi tốc đột ngột | Điều chỉnh được, vẫn có giới hạn và phím Pause |
| UI | Ở khoảng nhìn thoải mái, chữ đủ lớn, không bắt buộc ngẩng/cúi mạnh | Giữ tiêu chí đọc rõ; **không** vì preset Smooth mà bỏ tiêu chí dễ nhìn |
| Comfort vignette / hiệu ứng phụ | Có thể bật để giảm khó chịu nếu phù hợp thiết kế và người dùng thấy hữu ích | Tuỳ chọn, không coi hiệu ứng này là giải pháp thay thế frame timing ổn định |
| Điều kiện sử dụng | Người mới, người cần kiểm soát chuyển động hoặc có phòng nhỏ | Chỉ người **tự nguyện muốn thử**, có thể đổi về Comfort hoặc dừng ngay |

Trong demo mục 7, `XrLocomotionGate.ChooseComfortPreset()` và `.ChooseSmoothPreset()` thay **hai cặp providers có loại trừ nhau**. Hãy kiểm tra `Teleport Provider`, `Snap Turn Provider`, `Continuous Move Provider`, `Continuous Turn Provider` của phiên bản XRI được dùng; tính năng teleport phải có target/validation phù hợp. Với không gian vật lý hẹp, **không** coi Smooth Move là lời cho phép đi bộ ngoài vùng an toàn.

### Thu phản hồi ngắn, tránh gây áp lực

Sau mỗi ca hoặc ngay khi người dùng muốn nghỉ, có thể hỏi:

1. “Bạn có cảm thấy khó chịu hoặc mất thăng bằng không?” — câu trả lời **Có/Không**, nếu Có thì dừng.
2. “Mức khó chịu hiện tại trên thang **0–10**?” — `0` là không khó chịu, `10` là rất khó chịu; chỉ dùng **để ghi nhận lời tự báo**, không phải chẩn đoán y khoa hay công cụ ép thử tiếp.
3. “Bạn có muốn tiếp tục, đổi sang Teleport/Snap, ngồi xuống hoặc kết thúc?” — người thử toàn quyền chọn.
4. “Vị trí nút/đối tượng có ngoài tầm với hoặc chữ khó đọc không?” — ghi mô tả cụ thể để sửa.

**Không so hai người có mức chịu đựng khác nhau bằng cách buộc họ trải qua cùng thời lượng Smooth Motion.** Người thử không chọn Smooth thì ca đó ghi `NOT ATTEMPTED – preference/comfort`, không phạt vào tỷ lệ hoàn thành và không yêu cầu họ chứng minh mức khó chịu.

### Một phiếu phản hồi tối giản

| Trường | Ví dụ minh họa |
| --- | --- |
| Mã phiên ẩn danh | `XR-T04` (không chứa tên thật). |
| Thiết bị/preset | Standalone VR / Comfort Teleport + Snap. |
| Không gian | Seated; phòng nhỏ, vùng ngồi đã dọn. |
| Kịch bản | S1: trỏ/chọn hai vật, mở Pause. |
| Kết quả | Hai vật được chọn; không phải di chuyển vật lý. |
| Phản hồi | “Chữ hơi nhỏ”; khó chịu **0/10** tự báo. |
| Hành động | Tăng kích thước text, thử lại trên thiết bị sau khi sửa. |

Đây là mẫu ghi **không phải kết quả thử nghiệm thật**. Không thu dữ liệu sức khỏe/biometrics, IPD, camera hoặc vị trí nhà ở ngoài mục đích và sự đồng ý được xác định rõ.

Đây là mẫu ghi **không phải kết quả thử nghiệm thật**. Không thu dữ liệu sức khỏe/biometrics, IPD, camera hoặc vị trí nhà ở ngoài mục đích và sự đồng ý được xác định rõ.

## 10. Kiểm thử quy tắc an toàn bằng NUnit và xác minh trên thiết bị

Để không cần giả lập một headset thực ngay trong Unit Test, hãy kiểm tra hàm **quyết định trạng thái** trước. Các test Edit Mode không chứng minh chất lượng tracking vật lý, nhưng có thể ngăn hồi quy logic nguy hiểm như cho phép di chuyển khi app ở nền.

Tạo **`XrRuntimeRulesTests.cs`** trong Edit Mode test assembly tham chiếu runtime assembly:

```csharp
using NUnit.Framework;

public sealed class XrRuntimeRulesTests
{
    [TestCase(false, false, false, XrHeadTracking.Unknown)]
    [TestCase(true, false, false, XrHeadTracking.Unknown)]
    [TestCase(true, true, true, XrHeadTracking.Tracked)]
    [TestCase(true, true, false, XrHeadTracking.Lost)]
    public void ResolveTracking_HasExplicitUnknownState(
        bool valid, bool available, bool tracked,
        XrHeadTracking expected)
    {
        Assert.AreEqual(expected,
            XrRuntimeRules.ResolveTracking(
                valid, available, tracked));
    }

    [Test]
    public void TrackedAndForeground_CanMove()
    {
        var state = new XrRuntimeState(
            XrHeadTracking.Tracked, true, false);
        Assert.IsTrue(XrRuntimeRules.CanMove(state));
    }

    [Test]
    public void PausedApp_CannotMoveEvenWhenTrackingWasGood()
    {
        var state = new XrRuntimeState(
            XrHeadTracking.Tracked, true, true);
        Assert.IsFalse(XrRuntimeRules.CanMove(state));
    }

    [Test]
    public void UnfocusedApp_CannotMove()
    {
        var state = new XrRuntimeState(
            XrHeadTracking.Tracked, false, false);
        Assert.IsFalse(XrRuntimeRules.CanMove(state));
    }

    [Test]
    public void LostOrUnknownTracking_CannotMove()
    {
        var lost = new XrRuntimeState(
            XrHeadTracking.Lost, true, false);
        var unknown = new XrRuntimeState(
            XrHeadTracking.Unknown, true, false);

        Assert.IsFalse(XrRuntimeRules.CanMove(lost));
        Assert.IsFalse(XrRuntimeRules.CanMove(unknown));
    }
}
```

**Tự đối chiếu logic:** chỉ tổ hợp **`Tracked + HasFocus=true + IsAppPaused=false`** được `CanMove=true`. Những trạng thái còn lại là **false**. Kiểm thử này làm rõ quyết định an toàn tại **cổng vào** của locomotion, không xác nhận mọi hệ input/tween/physics khác đã dừng; một bản build thật vẫn cần thử grab đang giữ, teleport pending, input canceled và phục hồi focus.

### Play Mode và test trên thiết bị có trách nhiệm khác nhau

| Tầng test | Làm được | Không thay thế được |
| --- | --- | --- |
| **Edit Mode NUnit** | Kiểm tra bảng điều kiện `CanMove`, xử lý `Unknown`, không bật movement khi pause. | Thực tế headset tracking bị mất hoặc OS gửi callback. |
| **Play Mode với XR Simulator** | Kiểm tra menu, thông báo, trạng thái tương tác, preset và không tạo crash trong scene. | Không gian vật lý, chất lượng passthrough, tracking trong ánh sáng thật. |
| **Build lên headset/điện thoại** | Kiểm tra sự kiện nền tảng, tracking, input, hiệu năng và sự thoải mái người dùng. | Những nền tảng/thiết bị khác chưa được thử. |

Một test Play Mode có thể chủ động **cấp trạng thái giả cho mô-đun gameplay qua interface** để kiểm chứng nó cancel grab/movement; bản ví dụ ở mục 7 chỉ minh họa một gate. Khi xây dựng test suite lâu dài, nên trích một interface như `IXrStateSource` và dùng fake source trong test thay vì ép camera vật lý mất tracking để kích hoạt trường hợp lỗi. **Không sử dụng việc gây mất thăng bằng thật để tạo dữ liệu cho tự động hóa**.

### Những trường hợp buộc phải thử trên player

- Dùng headset thật và kiểm tra ranh giới/play area trước mọi ca VR/MR.
- AR session khởi tạo, relocalize, behavior khi camera permission bị từ chối và khi quay lại app.
- Nút điều khiển/headset removal/sleep, focus, tracking origin và việc input đang held có thực sự được cancel.
- Frame time, compositor/reprojection, battery/thermal, âm thanh, UI contrast ở điều kiện sáng tương ứng.
- Người dùng khác nhau chọn preset, đọc chữ, ngồi/đứng và báo mức thoải mái theo ý muốn.

Nếu chưa thử trên thiết bị, ghi **CHƯA THỬ**. **Test simulator xanh không được tự nâng thành chứng nhận an toàn XR**.

## 11. Bài thực hành: kiểm thử nguyên mẫu XR trong phòng hẹp

### Bối cảnh và dữ kiện

Nhóm có một nguyên mẫu gồm: **một XR scene**, hai vật để trỏ/chọn, menu Pause/Resume, lựa chọn `Comfort`/`Smooth`, và màn “Tracking đang được khôi phục” khi cần. Nhóm có thể triển khai tương đương trên **headset VR/MR** hoặc **điện thoại AR**; chọn đúng nhánh API của thiết bị. Không yêu cầu người thử đi bộ trong phòng.

| Dữ kiện | Giá trị thực hành |
| --- | --- |
| Không gian ví dụ | Phòng **2,4 m × 2,2 m**, có ràng buộc tránh tường **0,6 m** mỗi phía chỉ để tính hình học. |
| Tư thế ưu tiên | **Ngồi hoặc đứng tại chỗ** với vùng vận động tay đã dọn; ray interaction khi vật ngoài tầm với. |
| Ánh sáng | **L1 ≈ 100 lux**, **L2 ≈ 350 lux**, **L3 ≈ 700 lux**, nếu có lux meter; không nhấp nháy. |
| Gián đoạn | **I1:** app background/foreground; **I2:** tracking/controller loss trong điều kiện an toàn. |
| Preset | `Comfort` trước; `Smooth` **chỉ khi người thử tự chọn** và môi trường cho phép. |
| Thước đo | `tracking state`, thời điểm mất/khôi phục, lỗi chọn vật, frame time, phản hồi khó chịu. |
| Mục tiêu thử khôi phục do nhóm đặt | **≤ 5 giây** đối với một ca ngắt ngắn có điều kiện hỗ trợ; có thể phải điều chỉnh theo platform. |
| Quy tắc dừng | Dừng ngay khi bất kỳ người thử thấy khó chịu/mất an toàn hoặc muốn kết thúc. |

**Bài này tách thành ba ca độc lập:** S1 (không gian), L1–L3 (ánh sáng) và I1/I2 (gián đoạn). C1/C2 (mức thoải mái) là một trục quan sát/tùy chọn của người dùng. **Không** cộng các điều kiện thành một phiên thử bắt buộc, đặc biệt không ép người nhạy cảm trải qua ánh sáng khó chịu hoặc smooth locomotion.

### Phần A — Chuẩn bị thiết bị, scene và baseline

1. **Chọn nhánh:** headset VR/MR dùng OpenXR + XR Interaction Toolkit; mobile AR dùng AR Foundation/provider. Viết rõ model, phiên bản runtime/package và camera permission.
2. Dọn vùng thử; đối chiếu diện tích sử dụng, ranh giới runtime và yêu cầu nhà sản xuất. Nếu không đáp ứng điều kiện an toàn, **không chạy ca headset trong phòng đó**.
3. Tạo hai target ảo trong tầm ngắm để dùng ray/direct interaction theo thiết bị, UI Pause/Exit và thông báo tracking. Không đặt target buộc người thử cúi sâu, xoay gắt hoặc bước khỏi chỗ.
4. Gắn `XrHeadsetStateMonitor`/`XrLocomotionGate` khi dùng headset, **hoặc** `ArEnvironmentObserver` khi dùng mobile AR có package phù hợp.
5. Chạy **Edit Mode NUnit tests** ở mục 10; sau đó dùng Play Mode/XR Simulator kiểm tra menu/preset và khả năng thoát. Chỉ khi scene ổn định mới build lên thiết bị.
6. Chụp điều kiện **B0**: ánh sáng đều, tracking đã sẵn sàng, chọn hai target, Pause và Resume, ghi trạng thái và phản hồi ban đầu.

### Phần B — Không gian hẹp, ánh sáng và gián đoạn

1. **S1:** ở tư thế stationary, xác nhận chọn được hai target, Pause/Exit dùng được và mọi mục tiêu nằm trong vùng tương tác. Nếu phải bước ra ngoài vùng an toàn hoặc có nguy cơ va chạm, ghi FAIL và **dừng ca**.
2. **L1, L2, L3:** đo hoặc mô tả từng điều kiện chiếu sáng; giữ cùng bề mặt/vật/thiết bị. Với AR/MR, quan sát tracking, ổn định neo và độ tương phản; nếu device không cung cấp light estimation, ghi N/A thay vì “ánh sáng = 0”.
3. **I1:** ở trạng thái an toàn, tạm chuyển app ra nền/khóa màn hình khi OS cho phép. Khi quay lại, xác nhận menu/phần chơi không tự thực hiện thao tác cũ, tracking được kiểm tra lại trước khi cho di chuyển.
4. **I2:** thử một trường hợp mất tracking/controller **không nguy hiểm** mà runtime/provider hỗ trợ. Khi trạng thái không tin cậy, hệ điều khiển phải khóa hành vi phụ thuộc pose; khi quay lại, không tự teleport/giữ grab cũ.
5. **C1/C2:** mời người dùng chọn Comfort hoặc Smooth theo mong muốn, có nút quay về Comfort và Exit. Không yêu cầu phải thử Smooth mới được ghi nhận hoàn tất bài.
6. Sau **mỗi ca**, hỏi phản hồi ngắn, cho phép nghỉ và ghi mốc thời gian, điều kiện, mã build, trạng thái PASS/FAIL/CHƯA THỬ.

### Phần C — Tính toán và tự đối chiếu

**Ca số học 1 — Vùng hình học:** phòng 2,4 × 2,2 m, bỏ 0,6 m ở mỗi phía theo ví dụ. Tự tính chiều rộng/chiều dài/vùng còn lại. Kết quả hình học **không** tự chứng minh thiết bị đủ play area.

**Ca số học 2 — Thời gian phục hồi:** ở một ca tracking loss giả định, mốc quan sát mất tracking **31,2 giây**, mốc quan sát `Tracked` trở lại **33,9 giây**, cùng đồng hồ monotonic. Tính khoảng cách thời gian và so với mục tiêu dự án **5 giây**. Đây **không phải phép đo trên thiết bị**.

**Ca số học 3 — Ngân sách frame:** với headset giả định chạy thực sự **72 Hz** hoặc **90 Hz**, tính \(1000/f\). Đọc các chỉ số như ngân sách lý thuyết; không tự kết luận ứng dụng đã đạt FPS.

| Bài tự đối chiếu độc lập | Đáp án/diễn giải |
| --- | --- |
| Phòng 2,4 m × 2,2 m; khoảng tránh 0,6 m mỗi phía | Vùng chữ nhật minh họa **1,2 m × 1,0 m = 1,20 m²**; chưa tính chướng ngại vật. |
| Tracking loss từ 31,2 tới 33,9 giây | **2,7 giây** theo các mốc quan sát; dưới mục tiêu 5 giây của ví dụ. |
| Headset chạy 72 Hz | **13,89 ms/frame** xấp xỉ; chưa phải GPU ms đo được. |
| Headset chạy 90 Hz | **11,11 ms/frame** xấp xỉ; chưa tính compositor/reprojection. |
| App mất focus nhưng trạng thái head gần nhất là `Tracked` | `CanMove=false` vì **HasFocus=false**. |
| App đang paused | `CanMove=false` dù `Tracked`. |
| Không có XR head device trên một điện thoại AR | **Unknown**, không kết luận tracking AR mất; dùng **ARSession**. |
| L1 không có dữ liệu light estimation | **Không sẵn có/không hỗ trợ**; không suy độ rọi bằng 0 lux. |
| Sau I2 hệ thống tiếp tục giữ nút grab cũ | **FAIL**, phải cancel/reset input và kiểm tra pose trước thao tác mới. |
| Người dùng chọn dừng vì thấy chóng mặt | **Dừng ngay**, không yêu cầu hoàn thành đủ lượt. |

**Không cộng dồn số liệu từ các ca độc lập.** Thời gian 2,7 giây là ví dụ toán học của một ca I2; dữ liệu frame budget là lý thuyết của hai refresh rate riêng; mức lux là điều kiện minh họa, không phải thông số bắt buộc trên tất cả XR devices.

**Không cộng dồn số liệu từ các ca độc lập.** Thời gian 2,7 giây là ví dụ toán học của một ca I2; dữ liệu frame budget là lý thuyết của hai refresh rate riêng; mức lux là điều kiện minh họa, không phải thông số bắt buộc trên tất cả XR devices.

## 12. Xử lý lỗi: tìm nguyên nhân thay vì chỉ reset ứng dụng

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán và xử lý |
| --- | --- | --- |
| Người dùng phải bước tới gần vật ảo | Vật đặt ngoài tầm với, chỉ có direct grab, không có ray/teleport phù hợp. | Chuyển target vào vùng tương tác, bổ sung ray, thiết kế stationary/seated; không tăng play area bằng cách bỏ guardian. |
| Người thử báo chóng mặt khi smooth turn | Chuyển động camera ảo không khớp vận động thật, tốc độ/gia tốc cao. | **Dừng ngay**, cho quay về Comfort/Snap/Teleport nếu người dùng muốn; giảm chuyển động và kiểm tra frame time. |
| VR tracking chập chờn ở khu vực ít họa tiết | Tracking inside-out gặp điều kiện môi trường khó hoặc controller bị che. | Thử ánh sáng/bề mặt an toàn hơn, ghi trạng thái runtime, không kết luận chỉ do shader/gamecode. |
| AR object lệch khi quay lại vị trí đặt | Relocalization/anchor mất ổn định, plane thay đổi, đặt vật trước khi session sẵn sàng. | Kiểm tra ARSession, trackable state, anchor và phép đo lệch có mốc thực. |
| Hình MR passthrough khó nhìn ở L1 | Camera thiếu ánh sáng, độ trễ/nhiễu, shader overlay quá tối. | Thử L2 có chiếu sáng đều; kiểm tra UI contrast và giới hạn provider. |
| `XRNode.Head` invalid trên mobile AR | API headset không phản ánh ARSession tracking của điện thoại. | Dùng AR Foundation/ARSession theo provider, không báo giả mất tracking. |
| Light estimation trả về `null` | Provider/frame không hỗ trợ hoặc chưa bật tính năng liên quan. | Ghi `UNAVAILABLE`, kiểm tra camera configuration, không gán 0 lux. |
| Mất tracking nhưng Player vẫn di chuyển | Gameplay vẫn dùng move input cũ hoặc gate chưa quản lý đúng provider. | Dừng locomotion, reset pending input/velocity, bảo đảm provider của XRI được gate kiểm soát. |
| Sau resume nhân vật tự teleport | Teleport pending, nút held không được cancel hoặc input cập nhật trước pose. | Chặn tương tác khi unknown, đợi tracking tin cậy, xóa trạng thái pending và yêu cầu xác nhận khi cần. |
| Resume xong không thể chọn nút | UI Input Module/focus mất, controller chưa pair lại. | Đặt lại selected UI element, kiểm tra device mapping và navigation sau khi session sẵn sàng. |
| Hai locomotion providers cùng hoạt động | Preset và script kiểm soát riêng cùng bật component. | Dùng **một owner** (`XrLocomotionGate`) quản lý cả preset và điều kiện tracking. |
| App nền rồi quay lại mất camera AR | Permission bị đổi, session chưa khởi tạo hoặc OS pause/resume khác dự kiến. | Quan sát session state/permission và có thông báo thử lại; không dùng dữ liệu camera cũ. |
| Trải nghiệm giật dù Profiler báo FPS ổn | Reprojection, jitter tracking, frame pacing, nhiệt hoặc GPU synchronization. | Dùng công cụ frame timing của runtime/thiết bị, so CPU/GPU/compositor, kiểm tra nhiều lượt. |
| UI cố định theo đầu gây mỏi mắt | Panel quá gần, góc nhìn chật, nội dung bắt người dùng nhìn giữ lâu. | Thử vị trí/kích thước/distance theo UX của thiết bị và phản hồi thực; không tùy tiện áp một khoảng cách cho mọi headset. |
| Kết quả test lúc tốt lúc xấu | Thay nhiều biến, thiết bị nóng, pin thấp, ánh sáng cửa sổ thay đổi. | Khóa cấu hình, lặp baseline B0 và điều kiện A/B, ghi môi trường/nhiệt và timestamp. |
| Người dùng muốn dừng nhưng phiên test vẫn tính FAIL cho họ | Quy trình đặt dữ liệu lên trên trải nghiệm người thử. | Tôn trọng quyền dừng; phân biệt **dừng vì khó chịu, không thử và lỗi chức năng**, không ép tiếp tục. |

## 13. Mẫu báo cáo cho một lần thử trên thiết bị thật

Báo cáo phải cho phép một người khác **tái hiện đủ điều kiện** và biết phần nào chưa được thử. Một dòng “tracking lỗi” không đủ để giao việc sửa.

| Trường | Ví dụ mẫu, **không phải dữ liệu đo thật** |
| --- | --- |
| `CASE_ID` | `I2-HEADSET-01` |
| Build | Commit/build ID, Unity/package version, OpenXR runtime |
| Thiết bị | Model headset, OS/runtime version, controller firmware khi liên quan |
| Điều kiện | Seated, vùng đã dọn, ánh sáng đều, preset Comfort |
| Các bước | B0 pass → bắt đầu grab → xảy ra tracking interruption theo cách an toàn → tracking phục hồi |
| Kỳ vọng | Không có movement/held grab khi tracking Unknown/Lost; có UI recovery; người dùng xác nhận tiếp tục |
| Kết quả | Ví dụ: sau hồi phục, object vẫn bị giữ dù đã nhả nút |
| Dữ liệu kỹ thuật | Mốc focus/pause/tracking, screenshot UI **nếu được đồng ý**, lỗi Console, frame timing nếu liên quan |
| Phản hồi người thử | Tham gia tự nguyện, có quyền bỏ qua; không ghi thông tin nhận dạng không cần thiết |
| Mức độ ưu tiên | **Blocker** nếu dẫn tới hành vi nguy hiểm/stuck movement; phân mức theo sản phẩm |
| Hướng xử lý | Clear pending grab/input khi tracking mất; chỉ phục hồi sau khi trạng thái và pose hợp lệ |
| Retest | Chạy lại cùng ca I2 trên thiết bị và kiểm tra không tái phát |

### Thang phân loại kết quả

- **PASS:** đã thực hiện đúng ca trên thiết bị định danh; tiêu chí chức năng, an toàn và khả năng dùng đều đạt.
- **FAIL:** đã thực hiện đúng ca và có bằng chứng không đạt một hoặc nhiều tiêu chí; ghi bước tái hiện.
- **BLOCKED:** chưa thể chạy vì thiếu điều kiện an toàn, quyền camera, hỗ trợ platform hoặc lỗi build. Không vượt điều kiện an toàn chỉ để biến BLOCKED thành PASS.
- **NOT ATTEMPTED:** không thực hiện do quyền lựa chọn/thoải mái của người thử hoặc ngoài phạm vi buổi; không xem là thất bại của người tham gia.
- **N/A:** tính năng/hình thức XR không áp dụng cho thiết bị, ví dụ headset VR không dùng ARSession của điện thoại.

Đối với vấn đề có thể ảnh hưởng an toàn, đội phát triển nên **dừng phát hành thử cho tình huống đó** cho tới khi có biện pháp phòng tránh và retest phù hợp. Không tính một lỗi an toàn là “chấp nhận được vì chỉ xảy ra một lần”.

### Checklist đóng buổi

1. Người thử đã tháo thiết bị/ra khỏi phiên an toàn, có thể yêu cầu xóa dữ liệu của mình theo quy trình đã thông báo.
2. Các bản ghi được lưu theo **mã phiên ẩn danh**, không chứa video phòng, mắt/tay hoặc giọng nói nếu không có sự đồng ý cần thiết.
3. Mỗi ca có **thiết bị, điều kiện, kết quả** và lý do N/A/BLOCKED; không suy diễn từ ca khác.
4. Các lỗi quan trọng được ghi bước tái hiện; có owner sửa và kế hoạch **retest cùng điều kiện**.
5. Đã lưu baseline CPU/GPU/tracking và phản hồi thoải mái tách biệt; không gộp điểm cảm giác người dùng thành chỉ số hiệu năng.
6. Không thử trên thiết bị nào thì ghi **chưa thử**; không trình bày simulator hoặc ảnh chụp Editor như bằng chứng player đạt.

## 14. Câu hỏi tự kiểm tra

1. Vì sao một nguyên mẫu VR chạy tốt trong XR Device Simulator vẫn có thể thất bại trong phòng hẹp?
2. Khi phòng 2,4 m × 2,2 m còn vùng hình học 1,20 m² theo phép trừ minh họa, có thể kết luận đủ tiêu chuẩn room-scale VR không?
3. Điểm khác nhau khi kiểm tra tracking của headset VR và điện thoại AR Foundation?
4. `XRNode.Head` không hợp lệ nên được gắn nhãn `Lost` hay `Unknown` trong monitor?
5. Vì sao ánh sáng 100/350/700 lux trong bài không phải các ngưỡng tracking phổ quát?
6. Lấy `ARCameraFrameEventArgs.lightEstimation.averageBrightness` bằng `null` có nghĩa môi trường tối 0 lux không?
7. Vì sao phải tách background/focus interruption với mất tracking của camera/headset?
8. Khi `HasFocus=false`, `IsAppPaused=false` và head được báo `Tracked`, `CanMove` trả gì?
9. Vì sao callback `OnApplicationPause`/`OnApplicationFocus` không nên được kỳ vọng theo thứ tự giống nhau trên mọi thiết bị?
10. Sau resume thấy tracking trở lại, có nên tự động kích hoạt lại grab cũ không?
11. Vì sao `XrLocomotionGate` phải là một owner của cả preset và tracking condition?
12. Người dùng chọn Comfort nhưng người điều hành muốn có đủ dữ liệu Smooth: nên làm gì?
13. Khi người thử báo buồn nôn mức 1/10, có thể tiếp tục cho đủ 5 phút nếu họ không nói “dừng” không?
14. Khi nào dùng PASS, BLOCKED, NOT ATTEMPTED và N/A?
15. Tại sao FPS hay frame timing thấp không đủ để kết luận người thử sẽ cảm thấy thoải mái?
16. 72 Hz và 90 Hz tương ứng ngân sách frame lý thuyết khoảng bao nhiêu ms?

**Gợi ý đáp án:** (1) Simulator không kiểm tra an toàn vật lý, tracking/sensor hoặc cảm giác thật. (2) Không; đó chỉ là diện tích hình học, còn quy định runtime và chướng ngại. (3) Head tracking/InputDevices khác ARSession/anchor state. (4) `Unknown` vì thiếu thông tin. (5) Phụ thuộc camera, môi trường, provider và thiết bị. (6) Không, chỉ thiếu dữ liệu light estimation. (7) Hai nguyên nhân khác nhau, cần fallback và metric riêng. (8) `false`. (9) OS/runtime xử lý trạng thái khác nhau. (10) Không; xóa input pending và chỉ cho thao tác an toàn sau xác nhận khi cần. (11) Tránh bật đồng thời providers xung đột. (12) Tôn trọng lựa chọn, ghi NOT ATTEMPTED cho Smooth. (13) Không; **dừng ngay khi có khó chịu**, hỏi người thử và ưu tiên an toàn. (14) Chạy đạt, không chạy được do rào cản, không thử theo lựa chọn, không áp dụng. (15) Sự thoải mái còn phụ thuộc motion, frame pacing, UI và từng người. (16) Khoảng **13,89 ms** và **11,11 ms**.

## Kết luận

Kiểm thử nguyên mẫu XR trên **thiết bị thật** là kiểm chứng đồng thời **sự an toàn trong không gian vật lý, tracking trong điều kiện ánh sáng thay đổi, khả năng phục hồi sau gián đoạn và sự thoải mái của từng người dùng**. Hãy bắt đầu với tư thế stationary/seated khi phòng hẹp, tôn trọng ranh giới thiết bị và quyền dừng; thay **một biến mỗi ca**, phân biệt headset tracking với ARSession, và log trạng thái `Tracked/Lost/Unknown` cùng focus/pause mà không giữ dữ liệu cá nhân không cần thiết. Mã C#/NUnit giúp kiểm tra chính sách khóa locomotion, còn các kết luận về môi trường, sensor, frame timing, headset và mức thoải mái **phải được xác minh bằng bản build trên thiết bị thực**. Khi có ma trận ca thử, tiêu chí nghiệm thu, báo cáo lỗi tái hiện được và quy trình retest, nhóm phát triển Unity mới có cơ sở nâng nguyên mẫu XR từ “chạy được” thành “dùng được một cách an toàn, ổn định và tôn trọng người trải nghiệm”.
