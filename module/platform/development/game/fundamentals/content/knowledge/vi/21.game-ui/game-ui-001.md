# Thiết kế màn hình chính, chọn chế độ và màn hình kết quả

> **Trọng tâm bài học:** Thiết kế màn hình chính, chọn chế độ và kết quả bằng hợp đồng tuyến, focus và quyền sở hữu dữ liệu thay vì ghép các nút đổi cảnh rời rạc. **Nguyên tắc cốt lõi:** Một yêu cầu chỉ được chuyển sang chơi khi đúng token và giai đoạn đã được xác nhận; kết quả chỉ trình bày bản chốt của đúng lượt, còn hủy, lỗi và đường quay lại phải luôn có hành vi rõ ràng.

## Mục tiêu học tập

- Viết bảng tuyến màn hình, hành động hợp lệ, đường quay lại và điểm nhận focus của từng tuyến.
- Phân biệt focus, lựa chọn chế độ, khả dụng của chế độ và phiên chơi đang chạy.
- Thiết kế quá trình tải có hủy, thử lại, lỗi và mã định danh để bỏ qua phản hồi cũ.
- Nối màn hình kết quả với bản chốt bất biến, thay vì tính lại thành tích từ hiệu ứng giao diện.
- Kiểm tra chuỗi bàn phím hoặc tay cầm từ menu tới kết quả mà không cần chuột.
- Nêu được những gì kiểm thử mô hình đã chứng minh và những gì vẫn cần chạy trong engine, đọc màn hình và thử với người dùng.

Một nút **Chơi** không chỉ đổi cảnh. Nó nối ý định của người chơi với một phiên chơi thực sự đã sẵn sàng. Một màn hình kết quả cũng không phải nơi tự cộng điểm: nó trình bày bản chốt do phiên chơi xác nhận. Nếu hai đầu này không có hợp đồng rõ ràng, người chơi có thể bấm hai lần để mở hai phiên, bị đưa vào màn cũ sau khi đã hủy, mất vị trí khi quay lại menu, hoặc thấy thành tích không thuộc lượt vừa chơi.

Bài này xây dựng vỏ giao diện cho trò chơi **Vườn Nhỏ**. Người chơi đi từ màn hình chính tới chọn chế độ, chờ khởi tạo vườn, chơi một lượt và xem kết quả. Ví dụ tách phần quyết định khỏi phần vẽ để kiểm tra được điều hướng, quyền nhận đầu vào, focus, callback đến muộn và kết quả trùng. Mã JavaScript chạy độc lập bằng Node.js; nó không mở cửa sổ, không tải cảnh thực và không thay thế kiểm thử tiếp cận trên thiết bị.

## 1. Bối cảnh và phạm vi

Kiến thức đầu vào: sự kiện, trạng thái, hàm, đối tượng, mảng và vòng lặp cập nhật. Không cần biết thư viện UI cụ thể. Các khái niệm này áp dụng cho `Control` trong engine, UI retained-mode và giao diện web, nhưng API nhập liệu, trợ năng, thay cảnh và lưu dữ liệu của mỗi nền tảng khác nhau.

Phạm vi gồm **màn hình chính → chọn chế độ → tải/khởi tạo → chơi → kết quả** và một trang cài đặt chỉ để minh họa quay lại/focus. Bài không xây dựng gameplay, lưu đĩa, tài khoản, phòng nhiều người, màn tạm dừng hoàn chỉnh hay trình đọc màn hình. Không có giao dịch mua hay hành động ngoài trò chơi.

## 2. Ba màn hình trả lời ba câu hỏi khác nhau

### 2.1. Màn hình chính: tôi có thể bắt đầu bằng cách nào?

Màn hình chính cần cho biết tên trò chơi, hành động bắt đầu, cài đặt quan trọng và đường thoát nếu nền tảng cho phép. Trong Vườn Nhỏ, trang chính có **Chơi** và **Cài đặt**. Bản phát hành có chức năng tiếp tục thì phải phân biệt **Tiếp tục lượt đã lưu** với **Bắt đầu lượt mới**; không đổi ý nghĩa của cùng một nút tùy một cờ ngầm mà không đổi nhãn.

Đừng buộc người chơi đi qua video chuyển cảnh không bỏ được hoặc nhiều trang quảng bá trước khi tới thiết lập hỗ trợ. Nền hoạt họa chỉ là trang trí, không phải bằng chứng rằng trò chơi đã sẵn sàng. Người chơi cần điều khiển được menu ngay cả khi tắt nhạc, giảm chuyển động hoặc không dùng chuột.

### 2.2. Chọn chế độ: tôi sắp cam kết điều gì?

Một thẻ chế độ nên trả lời bằng lời ngắn gọn:

| Thuộc tính | Tham quan | Chăm vườn |
|---|---|---|
| Mã ổn định | `explore` | `care` |
| Nhịp chơi | Tự do, không giới hạn thời gian | Mục tiêu theo lượt |
| Mục tiêu | Khám phá khu vườn | Hoàn thành bốn công việc |
| Cảnh trong ví dụ | `garden_explore` | `garden_care` |
| Có thể chọn | Có, nếu tài nguyên khả dụng | Có, nếu tài nguyên khả dụng |
| Kết quả | Số điểm và việc đã xác nhận | Số điểm và tối đa bốn việc đã xác nhận |

Một thẻ **Hợp tác — chưa có trong bản này** có thể xuất hiện như thông tin nhưng không phát lệnh bắt đầu. Không dùng “bị khóa” khi thực chất tính năng chưa được triển khai, và không gợi ý phải trả tiền khi không có điều kiện đó.

**Focus** là phần tử nhận lệnh điều hướng/kích hoạt. **Lựa chọn** là chế độ sẽ được dùng khi bấm Bắt đầu. Người chơi có thể đưa focus tới Chăm vườn để đọc mô tả nhưng vẫn đang chọn Tham quan. Nếu sản phẩm muốn “focus tới đâu là chọn tới đó”, phải ghi rõ hợp đồng và kiểm tra tác dụng phụ; bài này cố ý dùng kích hoạt riêng để việc đọc không đổi cam kết.

### 2.3. Kết quả: điều gì đã thực sự xảy ra trong lượt đó?

Trang kết quả nhận một bản chốt gồm mã lượt, chế độ, số điểm, số công việc đã hoàn tất và thời lượng mô phỏng. Tên hiển thị lấy từ danh mục chế độ, không tin nhãn tùy ý trong sự kiện. Nút **Chơi lại** tạo lượt mới cùng chế độ, không sửa bản chốt cũ; **Đổi chế độ** trở về trang chọn; **Về màn hình chính** không tự bắt đầu lượt khác.

Một ví dụ tự chứa: hành động đóng nhãn hạt có các nhịp chuẩn bị 2–3, xác nhận điểm ở nhịp 4 và hồi phục 5–7. Trong tình huống ấy, UI giữ điểm 0 ở nhịp 2–3, hiện 1 sau xác nhận ở nhịp 4 và vẫn 1 ở nhịp 5–7. Sự kiện âm thanh hoặc hoạt ảnh kết thúc không cộng điểm lần nữa. Trang kết quả dùng số 1 từ bản chốt, kể cả khi người chơi bỏ qua hoạt ảnh tổng kết.

Không hiển thị “Kỷ lục đã lưu” nếu mới gửi yêu cầu lưu. Nếu chỉ có dữ liệu trong bộ nhớ phiên hiện tại, nhãn phù hợp là **Kết quả lượt vừa chơi**. Lưu thành công, đang lưu và lưu thất bại là các trạng thái khác nhau.

## 3. Thiết kế tuyến, đầu vào và quyền sở hữu

### 3.1. Bảng tuyến là hợp đồng, không chỉ là sơ đồ mỹ thuật

| Tuyến | Đầu vào do vỏ UI nhận | Focus ban đầu | Quay lại | Điều kiện rời tuyến |
|---|---|---|---|---|
| `main` | Chơi, Cài đặt, điều hướng | Chơi | Ở lại; thoát ứng dụng do adapter nền tảng xử lý | Chọn hành động |
| `modes` | Chọn chế độ khả dụng, Bắt đầu, Quay lại | Chế độ đã chọn còn khả dụng | Về `main`, focus Chơi | Bắt đầu hợp lệ |
| `settings` | Quay lại; các cài đặt thuộc hệ riêng | Quay lại trong mô hình tối giản | Về `main`, focus Cài đặt | Xong thao tác |
| `loading` | Hủy; điều hướng trong vùng tải | Hủy | Cùng nghĩa Hủy | Xác nhận gắn cảnh hoặc lỗi |
| `error` | Thử lại, Đổi chế độ | Thử lại | Về `modes` | Lệnh mới tạo token mới |
| `playing` | Không xử lý lệnh menu của vỏ này | Không có focus vỏ UI | Hệ tạm dừng của gameplay nhận, ngoài ví dụ | Bản chốt hợp lệ từ run manager |
| `results` | Chơi lại, Đổi chế độ, Về chính | Chơi lại | Về `main`, focus Chơi | Lựa chọn của người chơi |

`playing` không có nghĩa ứng dụng không có focus ở cấp hệ điều hành. Nó chỉ có nghĩa **vỏ menu trong mô hình** không có control đang nhận focus. HUD hoặc lớp tạm dừng có vùng và vòng đời riêng.

Đừng để cùng một sự kiện `Accept` vừa kích hoạt Bắt đầu, vừa đi qua tới cảnh mới thành thao tác gameplay. Adapter cần chặn sự kiện đã tiêu thụ, chuyển ngữ cảnh nhập liệu và, nếu cần, đợi nhả phím/nút xác nhận trước khi cho gameplay nhận lại. Mã lõi bên dưới chặn lệnh từ epoch màn hình cũ; nó không đọc được trạng thái phím vật lý nên không thay thế quy tắc nhả nút.

### 3.2. Một ý định đi qua một cổng xác nhận

Luồng đề nghị:

1. Input adapter chuyển click, phím hoặc nút tay cầm thành mã hành động ngữ nghĩa.
2. Controller kiểm tra tuyến, epoch giao diện và khả dụng của hành động.
3. Controller đổi trạng thái, phát effect có kiểu.
4. View dựng trạng thái mới, adapter chạy effect.
5. Kết quả bất đồng bộ trở lại controller với đúng token.

View không tự thay `route`, engine loader không tự ghi điểm và nút Chơi lại không trực tiếp gọi một tên cảnh hard-code khác danh mục. Một người sở hữu quyết định chuyển tuyến giúp tránh cảnh “nút đã ẩn nhưng vẫn còn listener”.

```mermaid
flowchart TD
    A["Khởi động vỏ giao diện"] --> B["Màn hình chính — focus Chơi"]
    B -->|"Chơi"| C["Chọn chế độ — lựa chọn tách khỏi focus"]
    B -->|"Cài đặt"| D["Trang cài đặt"]
    D -->|"Quay lại — trả focus Cài đặt"| B
    C -->|"Bắt đầu hợp lệ"| E["Tạo token tải mới"]
    E --> F["Đang tải — có Hủy"]
    F -->|"Hủy"| C
    F -->|"Lỗi hợp lệ của token hiện tại"| G["Lỗi có Thử lại và Đổi chế độ"]
    G -->|"Thử lại với token mới"| E
    G -->|"Đổi chế độ"| C
    F -->|"Tài nguyên sẵn sàng"| H["Yêu cầu gắn cảnh"]
    H -->|"Gắn cảnh được xác nhận"| I["Phiên chơi sở hữu gameplay"]
    I -->|"Bản chốt đúng runId"| J["Kết quả bất biến"]
    J -->|"Chơi lại"| E
    J -->|"Đổi chế độ"| C
    J -->|"Về chính"| B
    F -.->|"Callback cũ — không đổi tuyến"| K["Bỏ qua ở controller — adapter xử lý tài nguyên"]
```

Sơ đồ là mô hình bài học. Nhánh khởi tạo vẫn ở tuyến `loading`; người chơi có thể hủy cả lúc engine đang chuẩn bị gắn cảnh. Nếu engine không hỗ trợ hủy vật lý, adapter cần hoàn tất rồi hủy nhận kết quả, giải phóng phần không được nhận và không tự nhảy vào gameplay.

### 3.3. Hợp đồng Back cần rõ hơn “đóng màn hình hiện tại”

Back có thể đóng lớp phủ, hủy một tác vụ hoặc về trang cha, nhưng không được xóa dữ liệu ngoài ý muốn. Nếu có cửa sổ xác nhận rời lượt đang chơi, nó là một **modal riêng** với đường hủy rõ ràng. Trong mẫu web của WAI-ARIA APG, modal giữ focus bên trong và trả về phần tử mở nó khi đóng, hoặc một điểm hợp lý nếu phần tử cũ không còn. Đây là tham chiếu cho adapter web, không phải lời bảo đảm engine tự làm đủ. [W3C: Dialog Modal Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).

Đối với vỏ tối giản ở đây, không cần một dialog xác nhận chỉ để rời trang chọn chế độ vì chưa có tiến trình để mất. Hỏi xác nhận quá nhiều làm tăng số thao tác mà không tăng độ an toàn. Ngược lại, nhãn **Hủy tải** phải nói đúng việc nó làm; không gọi là “Quay lại” nhưng vẫn âm thầm tiếp tục vào lượt.

## 4. Focus và cách diễn đạt trạng thái cho nhiều loại đầu vào

### 4.1. Đồ thị focus phải tồn tại độc lập với con trỏ

Mỗi control có mã ổn định như `play`, `settings`, `mode:explore`, `start`. View có thể đổi ngôn ngữ hay co giãn mà controller không phải so sánh chuỗi nhãn.

Trong menu dọc nhỏ, bài dùng thứ tự tuyến tính và cho vòng từ cuối về đầu. Khi menu trở thành lưới hai chiều, cần đồ thị láng giềng phù hợp vị trí trực quan; không áp dụng wrap tuyến tính một cách mù quáng. Hướng dẫn Xbox về điều hướng UI nhấn mạnh thứ tự dễ đoán, nhiều phương thức nhập liệu và đường quay lại nhất quán. Các tùy chọn vòng menu và bố cục thay đổi cần được xét theo cấu trúc thực tế. [Xbox: XAG 112, UI navigation](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-112-ui-navigation).

Focus cần chỉ dấu có thể nhận biết ngoài thay đổi màu rất nhẹ: chẳng hạn viền rõ, hình đánh dấu và trạng thái có tên cho lớp trợ năng. Đừng làm viền focus dao động liên tục, và đừng để rung nền là cách duy nhất biết đang chọn nút nào. Chế độ được chọn nên có nhãn “Đã chọn” riêng, tránh nhầm với focus.

### 4.2. Khôi phục focus theo điểm gọi, không theo tọa độ cũ

Ví dụ: từ main, đưa focus xuống Cài đặt, mở trang rồi quay lại. Focus phải trở về nút Cài đặt nếu nó còn tồn tại. Không lưu chỉ số `1` rồi giả định control thứ hai luôn là Cài đặt. Khi locale hoặc quyền khả dụng làm thay danh sách, lấy ID cũ nếu vẫn hợp lệ, nếu không thì dùng điểm rơi của tuyến.

Khi quay từ lỗi tải về chọn chế độ, bài đưa focus về nút của chế độ liên quan. Khi hủy tải, focus trở về Bắt đầu để người chơi có thể thử lại nhưng không tự kích hoạt nó. Khi chế độ bị rút khả dụng, dùng một chế độ còn hợp lệ; nếu không còn chế độ nào, chỉ giữ nút Quay lại và thông báo lý do.

Trong Godot, cần thiết lập control có thể focus, gán focus lúc scene sẵn sàng và kiểm tra các láng giềng. Tài liệu cũng lưu ý node bị ẩn có thể mất focus và không nên dùng action điều hướng UI cho logic gameplay. Ví dụ bài không chạy Godot; khi tích hợp phải kiểm tra phiên bản và cây node của dự án. [Godot 4.6: Keyboard/Controller Navigation and Focus](https://docs.godotengine.org/en/4.6/tutorials/ui/gui_navigation.html).

### 4.3. Một thông báo không nhất thiết phải cướp focus

“Đang tải tài nguyên”, “Chế độ này tạm chưa sẵn sàng” và “Chưa lưu được kết quả” cần có chữ và đường hành động phù hợp. Không kéo focus về tiêu đề mỗi khi phần trăm tải đổi. Trên web, thông báo trạng thái không đổi ngữ cảnh có thể được công bố qua cơ chế trợ năng mà không nhận focus. Việc đổi sang trang kết quả lại là một thay đổi ngữ cảnh khác với cập nhật tiến độ. [W3C: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Mô hình trả `message`, còn adapter quyết định văn bản nào là tiêu đề, mô tả hay thông báo lịch sự. Đừng đọc mọi bước phần trăm hoặc lặp “Đang tải” mỗi frame. Quy tắc công bố nên gắn vào thay đổi có ý nghĩa và được kiểm thử cùng công nghệ trợ năng thật.

### 4.4. Nội dung tối thiểu đủ để quyết định

Mỗi nút cần nhãn xác định hành động: **Bắt đầu Chăm vườn**, **Chơi lại Chăm vườn**, **Đổi chế độ**, **Về màn hình chính** tốt hơn bốn biểu tượng không tên. Mô tả chế độ nên có cùng thứ tự: mục tiêu, thời lượng hoặc điều kiện kết thúc, cách điều khiển đặc biệt, dữ liệu sẽ lưu nếu có.

Một màn hình kết quả trong Vườn Nhỏ có thể viết:

- **Lượt Chăm vườn đã kết thúc**.
- **Đã hoàn thành 4/4 công việc; 12 điểm đã xác nhận**.
- **Thời lượng mô phỏng: 120 nhịp ở 60 nhịp/giây, tương đương 2 giây mô phỏng trong dữ liệu kiểm thử**.
- **Chơi lại**, **Đổi chế độ**, **Về màn hình chính**.

Số liệu trên là mẫu kiểm thử, không phải thời lượng thiết kế thực tế. Không trộn nhịp mô phỏng với số giây đồng hồ: khi pause, chậm máy hoặc tua lại, chúng có thể khác nhau. Nếu hiển thị thời gian ngoài đời, cần trường đo riêng do hệ phiên chơi cung cấp.

## 5. Tải, hủy và thử lại: đừng coi bất đồng bộ là một nút bấm dài

### 5.1. Bốn mốc khác nhau

`Ý định bắt đầu` không đồng nghĩa `tài nguyên xong`; `tài nguyên xong` không đồng nghĩa `cảnh đã gắn`; `cảnh đã gắn` cũng chưa tự xác nhận điểm hay kết quả.

Trong bài:

1. `LOAD(token, modeId, scene)` yêu cầu nạp tài nguyên.
2. `ready(token)` cho biết tài nguyên của yêu cầu đó đã sẵn sàng.
3. Controller phát `MOUNT(token, runId, modeId)` để adapter dựng lượt.
4. `mounted(token)` xác nhận engine đã nhận lượt và controller chuyển `playing`.

Lỗi tải và lỗi gắn cảnh dùng cùng trang lỗi, nhưng có mã nguyên nhân khác nhau. Gắn cảnh thất bại không được để controller ở `playing`. Điều này hữu ích cả khi dùng tải nền của engine: Godot phân biệt yêu cầu, kiểm tra trạng thái và lấy tài nguyên; lấy quá sớm có thể vẫn chặn luồng. [Godot 4.6: Background loading](https://docs.godotengine.org/en/4.6/tutorials/io/background_loading.html).

### 5.2. Token tải và epoch UI giải hai lỗi khác nhau

- **Token tải** định danh một lần bắt đầu. Hủy rồi thử lại tạo token mới; callback từ token cũ không được thay tuyến của token mới.
- **Epoch UI** định danh phiên bản vùng tương tác. Listener hoặc input đã xếp hàng từ màn cũ không được kích hoạt control trên màn mới dù trùng tên.
- **Run ID** định danh phiên gameplay đã được gắn. Kết quả phải thuộc đúng run đang hoạt động.

Các số này đơn điệu trong một instance của controller. Khởi động lại tiến trình cần namespace phiên ứng dụng hoặc giao thức do run manager quản lý; không tái dùng số nhỏ và nhận callback từ instance trước. Mô hình bộ nhớ đồng bộ không phải cơ chế bảo mật chống giả mạo.

Tại sao chỉ boolean `isLoading` không đủ? Vì chuỗi `tải A → hủy → tải B → A xong` vẫn gặp `isLoading = true` khi A trở về. Boolean không chứng minh A là B.

### 5.3. Hủy hợp lệ không nhất thiết dừng công việc vật lý

Có ba phần cần tách:

| Phần | Chủ sở hữu | Hủy có nghĩa gì? |
|---|---|---|
| Ý định UI | Controller | Không nhận kết quả yêu cầu đó để bắt đầu gameplay |
| Tác vụ I/O/giải mã | Loader | Dừng nếu API hỗ trợ; nếu không, hoàn tất nhưng không gắn vào run |
| Tài nguyên/cảnh đã cấp | Adapter/run manager | Giải phóng đúng lease hoặc instance không còn được nhận |

Code bên dưới chỉ mô phỏng quyết định và effect. Khi bỏ qua callback cũ, nó không tự giải phóng tài nguyên engine. Adapter phải biết instance/lease nào đã được nhận, instance nào là mồ côi và bảo đảm thao tác giải phóng là đúng chủ sở hữu. Không được giải phóng tài nguyên của một run đang chơi chỉ vì một callback cũ có cùng đường dẫn cảnh.

### 5.4. Tiến độ thật, lỗi có thể hành động

Nếu backend không biết tổng công việc, hiển thị trạng thái không xác định thay vì phần trăm giả. Trong một giai đoạn tải có giá trị xác định, mô hình nhận `0 ≤ p ≤ 1`, chỉ đi tới, không dùng `p = 1` để thay cho callback sẵn sàng. Sang giai đoạn gắn cảnh, hiển thị **Đang khởi tạo vườn** thay vì giữ 100% rồi im lặng.

Lỗi cần nói việc chưa làm được, và cho đường tiếp tục. Ví dụ: **Chưa mở được khu vườn. Thử lại hoặc chọn chế độ khác.** Chi tiết kỹ thuật vào log chứ không đưa nguyên stack trace, đường dẫn nội bộ hay mã tài khoản lên màn hình. Bài dùng ba mã `asset`, `mount`, `timeout`, không tin chuỗi tùy ý từ callback.

## 6. Ví dụ hoàn chỉnh: Vườn Nhỏ

### 6.1. Đầu vào và đầu ra

Đầu vào của controller gồm danh mục hai chế độ được triển khai, các ý định có epoch, tín hiệu khả dụng do ứng dụng cung cấp, callback tải có token và bản chốt do run manager phát. Mọi thao tác trong mã là đồng bộ; sự bất đồng bộ được mô phỏng bằng thứ tự gọi callback.

Đầu ra có hai nhóm:

- **View model**: route, epoch, danh sách control hoạt động, focus, mode đang chọn, thông báo, giai đoạn/tiến độ tải, mã run và bản chốt kết quả nếu đang ở trang kết quả.
- **Effects**: `LOAD`, `CANCEL`, `MOUNT`, `RUN_STARTED`, `RUN_ENDED`, `SAVE_RESULT`.

Sản phẩm hoàn chỉnh gồm controller tự chứa ở mục 7, bản view model và danh sách effect có thể kiểm tra mà không dựng engine. Với shell mới, chọn `care`, tải token 1, xác nhận gắn cảnh và kết thúc bằng score 12/tasks 4/ticks 120 phải cho trace `main → modes → loading → mounting → playing → results`, bản chốt `run-1` bất biến và đúng một yêu cầu SAVE_RESULT; hủy trước xác nhận thì không có RUN_STARTED. Đây là đầu ra nghiệm thu logic, không phải bằng chứng hình ảnh hoặc khả năng tiếp cận của menu đã render.

Các effect không tự thực thi. `SAVE_RESULT` chỉ nghĩa “yêu cầu lưu được phát một lần trong instance”, không chứng minh lưu bền, không bảo đảm exactly-once trước crash và không đồng nghĩa dữ liệu đã lên máy chủ. Sản phẩm thật nên dùng ID kết quả làm khóa idempotency trong lớp lưu và nhận trạng thái hoàn tất riêng.

### 6.2. Những quyết định thiết kế cần bảo vệ bằng lý do

**Lựa chọn được giữ khi Back**: người chơi đọc cài đặt hoặc gặp lỗi không phải chọn lại từ đầu. Nhưng bắt đầu luôn kiểm tra lại khả dụng, vì giữ lựa chọn không phải giữ quyền truy cập bất biến.

**Một vùng nhập liệu tại một thời điểm**: khi loading, chỉ Hủy thuộc đồ thị; khi playing, menu không nhận activation. Điều này ngăn click xuyên, không thay thế chặn sự kiện vật lý ở adapter.

**Xác nhận mount trước gameplay**: controller không đoán scene đã tồn tại từ việc asset tải xong. Backend có quyền từ chối gắn cảnh và phải dọn phần dựng dở.

**Bản chốt kết quả được sao chép, đóng băng**: thay đổi đối tượng đầu vào sau `finish` không thay kết quả trên màn. Không lưu tham chiếu tới actor vừa bị hủy.

**Không lưu lịch sử vô hạn trong controller**: chỉ giữ kết quả hiện tại, một pending load và một active run. Lịch sử lượt nếu cần thuộc hệ riêng có chính sách giới hạn, không phải một mảng log vô tận trong menu.

**Lỗi và đường lui có kiểm thử**: thành công không phải nhánh duy nhất. Ca hủy rồi retry, mất khả dụng giữa lúc tải, callback lặp và bản chốt sai phiên phải có kết quả xác định.

### 6.3. Hành vi ngoại lệ

| Tình huống | Hành vi trong mô hình | Việc adapter còn phải làm |
|---|---|---|
| Bấm Bắt đầu hai lần từ cùng view | Chỉ lần đầu nhận; epoch đổi | Chặn sự kiện phím/click đã tiêu thụ |
| Hủy rồi asset cũ xong | Không đổi route, không tạo MOUNT cũ | Thu hồi phần tài nguyên không được nhận |
| Tải xong nhưng gắn cảnh lỗi | Trang error, không có active run | Gỡ phần scene dựng dở |
| Chế độ mất khả dụng khi tải | Phát CANCEL, về chọn chế độ | Đảm bảo không gắn run bị hủy |
| Không còn chế độ khả dụng | Trang modes chỉ có Back, không Start | Công bố lý do bằng chữ phù hợp |
| Bản chốt sai runId | Bỏ qua | Điều tra định tuyến sai nếu lặp nhiều |
| Bản chốt đúng run nhưng trường sai | Ném lỗi lập trình trước thay trạng thái | Bắt lỗi ở ranh giới, không tự bịa kết quả |
| Duplicate finish sau khi đã hiện kết quả | Không phát SAVE_RESULT lần hai | Lớp lưu vẫn phải idempotent qua retry/crash |
| Người chơi bấm Back khi đang gameplay | Vỏ menu bỏ qua | Lớp gameplay/tạm dừng nhận riêng |

## 7. Ví dụ chạy được bằng JavaScript

Sao chép toàn bộ khối sau vào một tệp `.js` riêng của người học rồi chạy bằng Node.js hiện đại. Không có package ngoài, DOM, mạng hay tài nguyên engine. Chương trình tự kiểm thử bằng `check`/`same` và in một trace nhỏ cuối cùng. Đây là mô hình giáo dục một luồng, không mô phỏng hoàn toàn race đa luồng.

```javascript
"use strict";

const assert = require("node:assert/strict");
let checks = 0;
function check(value, message = "assertion failed") {
  checks += 1;
  assert.ok(value, message);
}
function same(actual, expected, message) {
  checks += 1;
  assert.deepEqual(actual, expected, message);
}
function rejects(fn) {
  checks += 1;
  assert.throws(fn);
}

const MODES = Object.freeze({
  explore: Object.freeze({
    id: "explore", label: "Tham quan", scene: "garden_explore", maxTasks: 100
  }),
  care: Object.freeze({
    id: "care", label: "Chăm vườn", scene: "garden_care", maxTasks: 4
  })
});
const MODE_ORDER = Object.freeze(["explore", "care"]);
const ROUTES = Object.freeze([
  "main", "modes", "settings", "loading", "error", "playing", "results"
]);
const ERRORS = Object.freeze({
  asset: "Chưa tải được khu vườn. Thử lại hoặc chọn chế độ khác.",
  mount: "Chưa khởi tạo được lượt chơi. Thử lại hoặc chọn chế độ khác.",
  timeout: "Tác vụ chưa hoàn tất trong thời hạn của ứng dụng. Bạn có thể thử lại."
});

function createShell() {
  const available = { explore: true, care: true };
  let nextToken = 0;
  let s = {
    route: "main", epoch: 1, selected: "explore", focus: "play",
    message: "", load: null, active: null, result: null, errorMode: null
  };

  function enabled(id) {
    return Object.hasOwn(MODES, id) && available[id] === true;
  }
  function enabledIds() {
    return MODE_ORDER.filter(enabled);
  }
  function controls() {
    switch (s.route) {
      case "main": return ["play", "settings"];
      case "settings": return ["back"];
      case "modes": return [
        ...enabledIds().map(id => "mode:" + id),
        ...(enabled(s.selected) ? ["start"] : []),
        "back"
      ];
      case "loading": return ["cancel"];
      case "error": return ["retry", "back"];
      case "results": return ["replay", "change", "home"];
      case "playing": return [];
      default: throw new Error("unknown route");
    }
  }
  function go(route, preferred, message = "") {
    if (!ROUTES.includes(route)) throw new Error("invalid route");
    if (!Number.isSafeInteger(s.epoch + 1)) throw new Error("epoch exhausted");
    s.route = route;
    s.epoch += 1;
    s.message = message;
    const ids = controls();
    s.focus = ids.includes(preferred) ? preferred : (ids[0] ?? null);
  }
  function chooseFallback() {
    if (!enabled(s.selected)) s.selected = enabledIds()[0] ?? null;
  }
  function toModes(preferred, message = "") {
    chooseFallback();
    go("modes", preferred ?? ("mode:" + s.selected), message);
  }
  function start(id, fx) {
    if (!enabled(id)) {
      toModes(undefined, "Chế độ đã chọn hiện chưa sẵn sàng.");
      return;
    }
    if (!Number.isSafeInteger(nextToken + 1)) throw new Error("token exhausted");
    const token = ++nextToken;
    s.selected = id;
    s.result = null;
    s.errorMode = null;
    s.active = null;
    s.load = { token, modeId: id, stage: "loading", progress: null };
    go("loading", "cancel", "Đang tải khu vườn. Có thể hủy.");
    fx.push({ type: "LOAD", token, modeId: id, scene: MODES[id].scene });
  }
  function cancel(fx) {
    if (!s.load) return;
    fx.push({ type: "CANCEL", token: s.load.token });
    s.load = null;
    s.errorMode = null;
    toModes("start", "Đã hủy yêu cầu bắt đầu.");
  }
  function copyResult(input, active) {
    // Only accepted for the currently active run, before any state mutation.
    if (!input || typeof input !== "object" || Array.isArray(input)) {
      throw new Error("invalid result");
    }
    const keys = Object.keys(input).sort();
    const wanted = ["modeId", "runId", "score", "tasks", "ticks", "version"].sort();
    if (JSON.stringify(keys) !== JSON.stringify(wanted)) {
      throw new Error("unexpected result fields");
    }
    if (input.version !== 1 || input.runId !== active.runId ||
        input.modeId !== active.modeId) throw new Error("result identity mismatch");
    for (const key of ["score", "tasks", "ticks"]) {
      if (!Number.isSafeInteger(input[key]) || input[key] < 0) {
        throw new Error("invalid metric: " + key);
      }
    }
    if (input.score > 1_000_000 || input.tasks > MODES[active.modeId].maxTasks) {
      throw new Error("result outside demo limits");
    }
    return Object.freeze({
      version: 1, runId: active.runId, modeId: active.modeId,
      score: input.score, tasks: input.tasks, ticks: input.ticks
    });
  }
  function view() {
    // No mutable internal object escapes this boundary.
    const modeRows = MODE_ORDER.map(id => Object.freeze({
      id, label: MODES[id].label, available: enabled(id), selected: s.selected === id
    }));
    return Object.freeze({
      route: s.route, epoch: s.epoch, selected: s.selected, focus: s.focus,
      controls: Object.freeze(controls()), modes: Object.freeze(modeRows),
      message: s.message,
      load: s.load ? Object.freeze({ ...s.load }) : null,
      active: s.active ? Object.freeze({ ...s.active }) : null,
      result: s.route === "results" ? s.result : null
    });
  }
  function invariant() {
    const ids = controls();
    if (!ROUTES.includes(s.route)) throw new Error("route invariant");
    if (new Set(ids).size !== ids.length) throw new Error("duplicate control");
    if ((ids.length === 0 && s.focus !== null) ||
        (ids.length > 0 && !ids.includes(s.focus))) throw new Error("focus invariant");
    if ((s.route === "loading") !== (s.load !== null)) throw new Error("load invariant");
    if ((s.route === "playing") !== (s.active !== null)) throw new Error("run invariant");
    if (s.route === "results" && !s.result) throw new Error("result invariant");
    if (s.load && !enabled(s.load.modeId)) throw new Error("availability invariant");
    if (s.load && !["loading", "mounting"].includes(s.load.stage)) {
      throw new Error("stage invariant");
    }
    return true;
  }
  function done(fx) {
    invariant();
    return fx.map(effect => Object.freeze(effect));
  }

  return Object.freeze({
    view,
    invariant,
    move(direction, epoch) {
      if (epoch !== s.epoch || ![-1, 1].includes(direction)) return [];
      const ids = controls();
      if (!ids.length) return [];
      const index = ids.indexOf(s.focus);
      s.focus = ids[(index + direction + ids.length) % ids.length];
      return done([]);
    },
    activate(id, epoch) {
      const fx = [];
      if (epoch !== s.epoch || !controls().includes(id)) return fx;
      if (s.route === "main") {
        if (id === "play") toModes();
        if (id === "settings") go("settings", "back");
      } else if (s.route === "settings") {
        go("main", "settings");
      } else if (s.route === "modes") {
        if (id.startsWith("mode:")) {
          const modeId = id.slice(5);
          if (enabled(modeId)) {
            s.selected = modeId;
            s.focus = id;
            s.message = "Đã chọn " + MODES[modeId].label + ".";
          }
        } else if (id === "start") start(s.selected, fx);
        else if (id === "back") go("main", "play");
      } else if (s.route === "loading") {
        cancel(fx);
      } else if (s.route === "error") {
        if (id === "retry") start(s.errorMode, fx);
        else {
          s.errorMode = null;
          toModes();
        }
      } else if (s.route === "results") {
        if (id === "replay") start(s.result.modeId, fx);
        if (id === "change") toModes();
        if (id === "home") go("main", "play");
      }
      return done(fx);
    },
    back(epoch) {
      if (epoch !== s.epoch) return [];
      const action = {
        settings: "back", modes: "back", loading: "cancel",
        error: "back", results: "home"
      }[s.route];
      return action ? this.activate(action, epoch) : [];
    },
    setAvailable(id, value) {
      if (!Object.hasOwn(MODES, id) || typeof value !== "boolean") {
        throw new Error("invalid availability update");
      }
      if (available[id] === value) return [];
      available[id] = value;
      const fx = [];
      if (s.load && !enabled(s.load.modeId)) {
        fx.push({ type: "CANCEL", token: s.load.token });
        s.load = null;
        s.errorMode = null;
        toModes(undefined, "Chế độ đang tải hiện không còn sẵn sàng.");
      } else if (s.route === "modes") {
        const oldFocus = s.focus;
        chooseFallback();
        go("modes", oldFocus,
          enabledIds().length ? "Danh sách chế độ đã thay đổi." : "Chưa có chế độ sẵn sàng.");
      }
      // Existing active runs/results remain valid; future starts revalidate.
      return done(fx);
    },
    progress(token, fraction) {
      if (!s.load || s.load.token !== token || s.load.stage !== "loading") return [];
      if (!Number.isFinite(fraction) || fraction < 0 || fraction > 1) return [];
      if (s.load.progress !== null && fraction < s.load.progress) return [];
      s.load.progress = fraction;
      return done([]);
    },
    ready(token) {
      if (!s.load || s.load.token !== token || s.load.stage !== "loading") return [];
      s.load.stage = "mounting";
      s.load.progress = null;
      s.message = "Đang khởi tạo khu vườn. Có thể hủy.";
      return done([{
        type: "MOUNT", token, modeId: s.load.modeId, runId: "run-" + token
      }]);
    },
    mounted(token) {
      if (!s.load || s.load.token !== token || s.load.stage !== "mounting") return [];
      s.active = { runId: "run-" + token, modeId: s.load.modeId };
      s.load = null;
      go("playing", null);
      return done([{ type: "RUN_STARTED", ...s.active }]);
    },
    fail(token, code) {
      if (!s.load || s.load.token !== token || !Object.hasOwn(ERRORS, code)) return [];
      const fx = [{ type: "CANCEL", token }];
      s.errorMode = s.load.modeId;
      s.load = null;
      go("error", "retry", ERRORS[code]);
      return done(fx);
    },
    finish(input) {
      if (s.route !== "playing" || !s.active || input?.runId !== s.active.runId) return [];
      const result = copyResult(input, s.active);
      const runId = s.active.runId;
      s.active = null;
      s.result = result;
      go("results", "replay", "Kết quả lượt vừa chơi đã được xác nhận.");
      return done([
        { type: "RUN_ENDED", runId },
        { type: "SAVE_RESULT", result }
      ]);
    }
  });
}

function activate(shell, id) {
  return shell.activate(id, shell.view().epoch);
}
function startMode(shell, modeId) {
  if (shell.view().route === "main") activate(shell, "play");
  if (shell.view().route === "results") activate(shell, "change");
  activate(shell, "mode:" + modeId);
  return activate(shell, "start");
}
function enterRun(shell, modeId) {
  const effects = startMode(shell, modeId);
  const load = effects.find(effect => effect.type === "LOAD");
  if (!load) throw new Error("test helper expected LOAD");
  same(shell.ready(load.token).map(x => x.type), ["MOUNT"]);
  same(shell.mounted(load.token).map(x => x.type), ["RUN_STARTED"]);
  return shell.view().active.runId;
}
function snapshot(runId, modeId = "care", score = 12, tasks = 4, ticks = 120) {
  return { version: 1, runId, modeId, score, tasks, ticks };
}

// A. Main/settings, logical focus order, selection is not mere focus.
{
  const shell = createShell();
  same(shell.view().focus, "play");
  same(shell.back(shell.view().epoch), []);
  shell.move(1, shell.view().epoch);
  same(shell.view().focus, "settings");
  activate(shell, "settings");
  same(shell.view().route, "settings");
  shell.back(shell.view().epoch);
  same(shell.view().focus, "settings");
  const oldEpoch = shell.view().epoch;
  activate(shell, "play");
  same(shell.activate("settings", oldEpoch), []);
  same(shell.view().route, "modes");
  same(shell.activate("mode:coop", shell.view().epoch), []);
  same(shell.view().selected, "explore");
  shell.move(1, shell.view().epoch);
  same(shell.view().focus, "mode:care");
  same(shell.view().selected, "explore");
  activate(shell, "mode:care");
  same(shell.view().selected, "care");
  same(shell.view().route, "modes");
  for (let cycle = 0; cycle < 100; cycle += 1) {
    const before = shell.view().focus;
    const count = shell.view().controls.length;
    for (let n = 0; n < count; n += 1) {
      shell.move(1, shell.view().epoch);
      check(shell.view().controls.includes(shell.view().focus));
    }
    same(shell.view().focus, before);
    check(shell.invariant());
  }
}

// B. Start once, cancel, stale callbacks, progress and mount confirmation.
{
  const shell = createShell();
  activate(shell, "play");
  const epoch = shell.view().epoch;
  const first = shell.activate("start", epoch)[0];
  same(first.type, "LOAD");
  same(shell.activate("start", epoch), []);
  same(shell.view().focus, "cancel");
  const loadingEpoch = shell.view().epoch;
  shell.progress(first.token, 0.4);
  same(shell.view().load.progress, 0.4);
  shell.progress(first.token, 0.2);
  same(shell.view().load.progress, 0.4);
  for (const bad of [-1, 2, NaN, Infinity, "0.5"]) {
    shell.progress(first.token, bad);
    same(shell.view().load.progress, 0.4);
  }
  same(shell.view().epoch, loadingEpoch);
  same(shell.back(loadingEpoch), [{ type: "CANCEL", token: first.token }]);
  same(shell.view().focus, "start");
  const second = activate(shell, "start")[0];
  check(second.token > first.token);
  same(shell.ready(first.token), []);
  same(shell.mounted(first.token), []);
  same(shell.fail(first.token, "asset"), []);
  same(shell.view().load.token, second.token);
  shell.progress(second.token, 1);
  same(shell.view().route, "loading");
  same(shell.ready(second.token).map(x => x.type), ["MOUNT"]);
  same(shell.ready(second.token), []);
  same(shell.view().load.stage, "mounting");
  same(shell.view().active, null);
  shell.progress(second.token, 0.5);
  same(shell.view().load.progress, null);
  shell.fail(second.token, "mount");
  same(shell.view().route, "error");
  same(shell.view().focus, "retry");
  const third = activate(shell, "retry")[0];
  check(third.token > second.token);
  same(shell.mounted(second.token), []);
  shell.ready(third.token);
  shell.mounted(third.token);
  same(shell.view().route, "playing");
  same(shell.view().focus, null);
  same(shell.back(shell.view().epoch), []);
  same(shell.ready(third.token), []);
  same(shell.fail(third.token, "timeout"), []);
  check(shell.invariant());
}

// C. Results from authoritative snapshot; no optimistic UI score updates.
{
  const shell = createShell();
  const runId = enterRun(shell, "care");
  same(shell.finish(snapshot("wrong-run")), []);
  same(shell.view().route, "playing");
  for (const patch of [
    { version: 2 }, { score: -1 }, { score: 1.5 }, { score: 1_000_001 },
    { tasks: 5 }, { ticks: Infinity }, { modeId: "explore" }, { extra: true }
  ]) {
    rejects(() => shell.finish({ ...snapshot(runId), ...patch }));
    same(shell.view().route, "playing");
    same(shell.view().active.runId, runId);
  }
  const input = snapshot(runId);
  const ended = shell.finish(input);
  same(ended.map(x => x.type), ["RUN_ENDED", "SAVE_RESULT"]);
  same(shell.view().result.score, 12);
  input.score = 999;
  same(shell.view().result.score, 12);
  check(Object.isFrozen(shell.view().result));
  same(shell.finish(snapshot(runId)), []);
  same(shell.finish(null), []);
  const resultEpoch = shell.view().epoch;
  const replay = shell.activate("replay", resultEpoch)[0];
  same(replay.modeId, "care");
  same(shell.activate("replay", resultEpoch), []);
  same(shell.view().result, null);
  same(shell.finish(snapshot(runId)), []);
  same(shell.view().route, "loading");
  shell.fail(replay.token, "asset");
  shell.back(shell.view().epoch);
  same(shell.view().selected, "care");
  same(shell.view().focus, "mode:care");
}

// D. Availability changes, no modes, retry and validation boundaries.
{
  const shell = createShell();
  const load = startMode(shell, "care")[0];
  shell.ready(load.token);
  same(shell.setAvailable("care", false), [{ type: "CANCEL", token: load.token }]);
  same(shell.view().route, "modes");
  same(shell.view().selected, "explore");
  same(shell.mounted(load.token), []);
  const epoch = shell.view().epoch;
  shell.setAvailable("explore", false);
  same(shell.view().selected, null);
  same(shell.view().controls, ["back"]);
  same(shell.view().focus, "back");
  same(shell.activate("start", epoch), []);
  same(activate(shell, "start"), []);
  shell.setAvailable("care", true);
  same(shell.view().selected, "care");
  same(shell.view().controls, ["mode:care", "start", "back"]);
  rejects(() => shell.setAvailable("coop", true));
  rejects(() => shell.setAvailable("care", 1));
  activate(shell, "start");
  const token = shell.view().load.token;
  shell.ready(token);
  shell.mounted(token);
  shell.setAvailable("care", false);
  same(shell.view().route, "playing");
  shell.finish(snapshot("run-" + token));
  same(shell.view().route, "results");
  same(activate(shell, "replay"), []);
  same(shell.view().route, "modes");
  same(shell.view().controls, ["back"]);
  check(shell.invariant());
}

// E. Repeated complete sessions: fresh IDs, one save request per accepted result.
{
  const shell = createShell();
  const seen = new Set();
  let saveRequests = 0;
  for (let n = 0; n < 120; n += 1) {
    const modeId = n % 2 ? "care" : "explore";
    const runId = enterRun(shell, modeId);
    check(!seen.has(runId));
    seen.add(runId);
    const packet = snapshot(runId, modeId, n, n % 5, n * 10);
    const fx = shell.finish(packet);
    saveRequests += fx.filter(x => x.type === "SAVE_RESULT").length;
    same(shell.finish(packet), []);
    same(shell.view().result.score, n);
    same(shell.view().active, null);
    same(shell.view().load, null);
    check(shell.invariant());
  }
  same(seen.size, 120);
  same(saveRequests, 120);
}

// F. Repeated cancelled/retried operations; all delayed callbacks stay harmless.
{
  const shell = createShell();
  activate(shell, "play");
  for (let n = 0; n < 160; n += 1) {
    const a = activate(shell, "start")[0];
    const oldEpoch = shell.view().epoch;
    shell.ready(a.token);
    shell.back(shell.view().epoch);
    same(shell.mounted(a.token), []);
    const b = activate(shell, "start")[0];
    same(shell.activate("cancel", oldEpoch), []);
    same(shell.ready(a.token), []);
    shell.progress(b.token, 0.75);
    same(shell.view().load.progress, 0.75);
    same(shell.fail(b.token, "unknown"), []);
    shell.fail(b.token, n % 2 ? "asset" : "timeout");
    same(shell.view().route, "error");
    same(shell.mounted(b.token), []);
    shell.back(shell.view().epoch);
    same(shell.view().route, "modes");
    check(shell.invariant());
  }
}

// G. Frozen view boundaries and exact documented trace.
{
  const shell = createShell();
  const original = shell.view();
  check(Object.isFrozen(original));
  check(Object.isFrozen(original.controls));
  check(Object.isFrozen(original.modes));
  rejects(() => original.controls.push("ghost"));
  rejects(() => { original.modes[0].label = "changed"; });
  const trace = [];
  trace.push(shell.view().route);
  activate(shell, "play"); trace.push(shell.view().route);
  activate(shell, "mode:care");
  const load = activate(shell, "start")[0]; trace.push(shell.view().route);
  shell.ready(load.token); trace.push(shell.view().load.stage);
  shell.mounted(load.token); trace.push(shell.view().route);
  shell.finish(snapshot("run-" + load.token)); trace.push(shell.view().route);
  same(trace, ["main", "modes", "loading", "mounting", "playing", "results"]);
  same(shell.view().result, snapshot("run-1"));
  console.log(JSON.stringify({ trace, result: shell.view().result }));
}
console.log("checks=" + checks);
```

### 7.1. Cách đọc mã và trace

Đầu ra đầy đủ của mã mẫu khi chạy thành công:

```text
{"trace":["main","modes","loading","mounting","playing","results"],"result":{"version":1,"runId":"run-1","modeId":"care","score":12,"tasks":4,"ticks":120}}
checks=3116
```

Trace cuối thể hiện thứ tự `main → modes → loading → mounting → playing → results`. `mounting` là giai đoạn bên trong tuyến loading chứ không phải một route tương tác mới. Kết quả cuối là `run-1`, mode `care`, score 12, tasks 4, ticks 120, version 1. Số checks phụ thuộc đúng phiên bản mã, không phải số lượt chơi thực hay số người đã kiểm thử.

Các cổng quan trọng:

- `controls()` quyết định phần tử nào thực sự được kích hoạt; một ID không thuộc danh sách không làm gì.
- `go()` đổi epoch và chọn focus hợp lệ; không đặt focus vào phần tử đã biến mất.
- `start()` tạo token mới, xóa kết quả đang hiển thị và phát LOAD đúng cấu hình mode.
- `ready()` chỉ phát MOUNT một lần cho token hiện tại ở giai đoạn loading.
- `mounted()` mới tạo active run và chuyển quyền gameplay.
- `copyResult()` xác thực toàn bộ trường trước khi `finish()` thay trạng thái.
- `finish()` chỉ nhận run hiện tại; duplicate sau khi đã chuyển results không phát effect mới.

`available` là trạng thái do ứng dụng tin cậy cập nhật, không phải input từ người chơi. Bài không dùng nó làm lớp phân quyền dịch vụ. Nếu chế độ thật cần quyền tài khoản, server vẫn kiểm tra độc lập; không giấu nút rồi coi là đã bảo mật.

### 7.2. Điều gì đã được chứng minh, điều gì chưa?

Các test cho thấy với những chuỗi đã liệt kê, controller giữ tuyến và focus hợp lệ, bỏ qua epoch/token cũ, không nhân đôi lượt khi kích hoạt lặp, xác thực bản chốt trước thay đổi và không phát yêu cầu lưu trùng cho cùng lượt được chấp nhận. Chuỗi lặp còn kiểm tra tính độc lập giữa nhiều lần tải/hủy/chơi lại.

Chúng **không** chứng minh:

- Nút có kích thước chạm đủ lớn, bố cục đúng khi đổi tỉ lệ hay font tiếng Việt hiển thị đủ dấu.
- Tay cầm thật không phát repeat ngoài dự kiến, engine thực sự chặn click xuyên hoặc phím giữ không rò sang gameplay.
- Trình đọc màn hình công bố đúng thứ tự, âm lượng và ngôn ngữ.
- Loader giải phóng lease đúng, scene thực sự gắn nguyên tử hoặc hủy vật lý thành công.
- SAVE_RESULT đã lưu bền, không trùng qua crash, hoặc đồng bộ mạng hoàn tất.
- Trò chơi tuân thủ mọi tiêu chuẩn tiếp cận hay có trải nghiệm tốt cho mọi người.

Tách giới hạn như vậy giúp người học tiếp tục kiểm chứng đúng lớp, không biến một số lượng assertion lớn thành chứng nhận sản phẩm.

## 8. Nối mô hình với engine và view thực

### 8.1. Đường ranh adapter

Một presenter nên giữ ID control và gọi controller thay vì nhét logic ở mỗi node. Khi route đổi, dựng hoặc hiện trang tương ứng, sau đó đặt focus vào ID trong view model sau khi layout sẵn sàng. Khi chỉ tiến độ đổi, cập nhật vùng trạng thái, không dựng lại toàn bộ cây để rồi mất focus.

Trong Godot, `Control` cung cấp focus, láng giềng và luồng GUI input; `accept_event()` liên quan việc không cho sự kiện tiếp tục tới lớp unhandled input. Engine có hành vi riêng khi control bị ẩn và khi phần tử trang trí nhận pointer, nên cần kiểm tra `mouse_filter` và cây Control thật. [Godot 4.6: Control](https://docs.godotengine.org/en/4.6/classes/class_control.html).

Mẫu tích hợp ở mức giả mã, **không phải** đoạn engine đã chạy:

```text
khi người chơi kích hoạt control:
    chụp id hành động + epoch của view hiện đang được gắn
    effects = controller.activate(id, epoch)
    đánh dấu sự kiện UI đã được xử lý
    trình bày controller.view()
    adapter thực thi từng effect, giữ token của effect đó

khi loader báo xong:
    effects = controller.ready(token ban đầu)
    nếu controller không nhận yêu cầu này:
        adapter dọn đúng tài nguyên chưa được nhận của lần hoàn tất đó
    trình bày view mới
    thực thi effects

khi scene manager gắn run xong:
    nếu controller.mounted(token) được chấp nhận:
        chuyển input context sang gameplay theo hợp đồng nhả nút
    nếu không:
        gỡ đúng scene instance mồ côi, không đụng run hiện tại
```

Controller trong ví dụ trả mảng effect; để nhận biết `mounted` được chấp nhận, kiểm tra có effect `RUN_STARTED` đúng run, không chỉ nhìn route `playing`, vì route đó có thể thuộc lượt khác. Tương tự, ready được chấp nhận khi có MOUNT cho đúng token. Dọn tài nguyên phải dựa vào handle do adapter giữ chứ không dựa một đường dẫn dùng chung.

### 8.2. Đừng hard-code một cảnh cho mọi nút

Danh mục mode liên kết `modeId → scene → luật khởi tạo`. Backend nhận cả token và modeId để trả lời đúng. Nếu mode có tham số bổ sung như seed, số người hoặc mức thử thách, chốt một **cấu hình lượt** bất biến trước LOAD và giữ nó suốt ready/mount/result. Không đọc lại giá trị thanh trượt đang bị người chơi chỉnh ở trang khác khi callback cũ trở về.

Khi mô tả mode và gameplay dùng hai nguồn, chúng dễ lệch: menu nói “không tính giờ” nhưng gameplay đặt bộ đếm. Có thể dùng cùng một định nghĩa đã xác thực để dựng mô tả và cấu hình run, đồng thời tách bản địa hóa khỏi giá trị luật. Đổi nhãn `Chăm vườn` không đổi modeId `care`.

### 8.3. Kết quả và side effect ngoài màn hình

Kết quả cần nguồn xác nhận rõ: với chơi đơn, run manager của mô phỏng có thể là chủ; với mạng, nguồn thẩm quyền có thể khác. Vỏ UI không lấy số cây đang còn trong scene đã dỡ để suy điểm. Sao chép dữ liệu cần thiết trước khi giải phóng actor.

Nếu có bảng kỷ lục hoặc phần thưởng, phân biệt kết quả gameplay, gửi yêu cầu và xác nhận ghi nhận. Nút Chơi lại không cần chờ một hoạt ảnh đếm từ 0 lên điểm thật, nhưng lớp dữ liệu phải có chính sách an toàn nếu hệ lưu đang bận. Có thể cho chơi tiếp và hiển thị đang lưu, hoặc chặn một thao tác cần dữ liệu đã lưu; chọn theo hậu quả sản phẩm và ghi hợp đồng, không âm thầm bỏ kết quả.

### 8.4. Trạng thái lỗi thuộc trình bày, chi tiết thuộc quan sát

Người chơi thấy một mã hỗ trợ ngắn nếu cần, lời giải thích và hành động. Log phát triển có token/runId/route/stage, không chứa dữ liệu cá nhân không cần thiết. Dùng log có giới hạn kích thước, mẫu lỗi và thời điểm, không ghi mỗi phần trăm mỗi frame vào mảng vô hạn.

Tách lỗi tải có thể thử lại với lỗi lập trình bản chốt sai schema. Mô hình ném lỗi cho packet đúng run nhưng sai dữ liệu để không giả vờ đã kết thúc bình thường. Trong ứng dụng thật, ranh giới gọi phải bắt, ghi lại và đưa vào trạng thái phục hồi an toàn; đừng để exception làm treo toàn bộ UI. Việc thiết kế màn phục hồi lỗi schema là phần mở rộng, không được mã ví dụ tự giải quyết.

## 9. Kiểm thử giao diện theo lớp bằng các thao tác cụ thể

### 9.1. Kiểm thử logic không phụ thuộc engine

Dùng test đã có và thêm chuỗi do người học dự đoán trước. Mỗi ca phải ghi route, focus, pending token, active run và effects. Chỉ kiểm tra hình cuối cùng là chưa đủ: một lần LOAD dư rồi bị hủy sau đó vẫn là lỗi tốn tài nguyên dù ảnh cuối trông đúng.

Đặc biệt kiểm tra giới hạn: 0/1 hoặc không xác định cho progress, nhận callback không đúng stage, cùng token gửi ready hai lần, dữ liệu tasks vượt luật, chế độ bị rút khi đang mounting và replay sau khi mode không còn khả dụng.

### 9.2. Kiểm thử adapter trên thiết bị

Một vòng ngắn không dùng chuột:

1. Mở trò chơi bằng bàn phím, xác định focus đầu mà chưa rê chuột.
2. Vào Cài đặt, quay lại và xác nhận focus Cài đặt được phục hồi.
3. Vào Chọn chế độ, di chuyển qua mọi control, xác nhận mô tả và lựa chọn khác focus.
4. Chọn Chăm vườn, Bắt đầu, Hủy trước khi hoàn tất và kiểm tra callback cũ không tự mở gameplay.
5. Tải lại, mô phỏng lỗi có kiểm soát, xác nhận Thử lại và Back đều dùng được.
6. Hoàn tất lượt và kiểm tra kết quả khớp dữ liệu thật của run.
7. Chơi lại, nhấn/giữ xác nhận theo các trường hợp hợp đồng cho phép và tìm thao tác gameplay bị rò.
8. Lặp bằng D-pad/tay cầm, sau đó đổi thiết bị khi đang ở trang chọn.

Không suy rằng bàn phím tốt thì tay cầm tốt: repeat, dead zone cần analog, mất kết nối và cách hiện prompt là các đường khác. Với menu có phương án digital hoàn chỉnh, người chơi không nên buộc phải dùng cần analog để chọn một nút bình thường.

### 9.3. Kiểm thử trình bày và trợ năng

Dùng chuỗi tiếng Việt có dấu như **Đã ghi 1 điểm — hạt giống đã được kiểm tra**. Kiểm tra font thực, dấu trên/dưới, cắt dòng, tiêu đề dài và scale UI lớn. Có thể dùng dấu gạch khác trong nội dung sản phẩm; quan trọng là kiểm tra bộ ký tự và chiều dài thật thay vì chỉ “ABC”.

Thử màn nhỏ, tỉ lệ rộng và cửa sổ thay kích thước; thứ tự focus phải còn hợp lý sau reflow. Kiểm tra khi tắt âm thanh và khi thông tin không thể dựa vào màu. Kiểm tra công bố tiêu đề tuyến, lựa chọn, trạng thái tải và lỗi bằng công nghệ trợ năng phù hợp nền tảng. Thử với người dùng có nhu cầu liên quan khi dự án có điều kiện; mô hình không dự đoán được mọi khác biệt nhận thức và thao tác.

Không dùng tự động chuyển trang sau một thời gian ngắn chỉ để làm menu có vẻ nhanh. Nếu màn kết quả tự chuyển vì luật sản phẩm, cần một thiết kế giới hạn thời gian thích hợp và đường đọc/giữ nội dung; ví dụ trong bài chỉ rời kết quả theo lựa chọn người chơi.

## 10. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc sửa |
|---|---|---|
| Bấm Chơi hai lần mở hai lượt | Không có cổng tuyến/epoch, listener lặp | Đếm LOAD và MOUNT trên cùng thao tác; chỉ nhận ý định hợp lệ của view hiện tại |
| Hủy xong vẫn vào vườn | Callback chỉ nhìn `isLoading` | Gắn token và kiểm tra cả stage; dọn đúng phần mồ côi ở adapter |
| Tải đạt 100% nhưng không làm được gì | Dùng phần trăm thay cho hoàn tất/mount | Phân biệt tải, chuẩn bị và run được nhận; có nhãn giai đoạn |
| Không điều hướng được nếu chưa click chuột | Chưa đặt focus đầu hoặc focus vào node ẩn | Kiểm tra view focus, control tồn tại và thời điểm sau layout |
| Focus nhảy về đầu khi progress đổi | Rebuild cây và khởi tạo focus mỗi update | Chỉ đổi vùng trạng thái; phục hồi theo ID khi tuyến thực sự đổi |
| Nút sáng nhưng vẫn bắt đầu mode khác | Nhầm focus với selected | Hiện hai trạng thái riêng; LOAD dùng cấu hình lựa chọn đã chốt |
| Mũi tên focus tới thẻ chưa triển khai | Không lọc control hoạt động | Thẻ thông tin không phát lệnh Start; giải thích lý do rõ |
| Chơi lại hiện kết quả lượt cũ | Không reset view result hoặc nhận finish cũ | Run ID mới; bản chốt chỉ cho active run; xóa phần hiển thị khi bắt đầu |
| Điểm kết quả tăng khi tua hoạt ảnh | UI/âm thanh tự sửa điểm | Dùng snapshot đã xác nhận, hoạt ảnh chỉ nội suy cách trình bày |
| SAVE_RESULT bị lặp khi mở lại trang | Side effect gắn vào render hoặc enter mỗi lần | Phát từ chuyển trạng thái được nhận; lớp lưu có idempotency riêng |
| Back ở trang con thoát ứng dụng | Mapping toàn cục không xét route | Quy định đường lui theo tuyến, chỉ nền tảng sở hữu thoát ứng dụng |
| Phím xác nhận làm nhân vật hành động ngay | Input cũ rò qua scene/context | Consume sự kiện, chuyển context, áp dụng release-to-rearm nếu cần |
| Mode bị rút khi tải vẫn vào được | Chỉ kiểm tra khả dụng ở lần chọn | Cập nhật khả dụng hủy pending; run manager cũng kiểm tra lúc nhận |
| Dòng lỗi chỉ là mã số | Không có nội dung và hành động | Nói việc chưa hoàn tất, cho thử lại/đổi chế độ, chi tiết vào log |
| Kết quả đúng ở bộ nhớ nhưng mất sau restart | Nhầm phát SAVE với lưu bền | Nhận ack lưu riêng, mô phỏng lỗi/crash, không hiển thị đã lưu sớm |
| Screen narration nói lặp mỗi frame | Gắn announcement vào render thay vì thay đổi ngữ nghĩa | Gộp thông báo theo sự kiện có nghĩa, kiểm thử với thiết bị thật |

Đừng chữa mọi lỗi bằng delay cố định 0,5 giây. Delay có thể che double-click trong một máy nhưng không chứng minh callback thuộc đúng yêu cầu hoặc cảnh đã sẵn sàng. Danh tính, giai đoạn và quyền sở hữu mới là điều kiện quyết định.

## 11. Bài thực hành

Các bài độc lập. Mỗi bài tự dựng controller mới trừ khi đề nêu chuỗi nối tiếp. Không cần sửa các file khác trong một dự án để hiểu đáp án; người học có thể dùng bản sao mã ví dụ ở môi trường riêng.

### Bài 1. Focus không phải lựa chọn

Khởi tạo shell. Kích hoạt `play`, dùng `move(1, epoch hiện tại)` đúng một lần, chưa kích hoạt thẻ mode. Sau đó kích hoạt `start` bằng epoch hiện tại.

Yêu cầu: ghi focus và selected ngay trước Start; ghi modeId của LOAD; giải thích vì sao một thẻ đang focus không tự đổi lượt. Sau đó lặp, nhưng kích hoạt `mode:care` trước Start; so sánh.

### Bài 2. Hai yêu cầu tải và một callback đến muộn

Chuỗi độc lập:

1. Vào modes, Start Tham quan nhận token `a`.
2. Hủy bằng epoch loading hiện tại.
3. Start lại nhận token `b`.
4. Gọi `ready(a)`, `mounted(a)`, `fail(a, "asset")` theo thứ tự.
5. Gọi `ready(b)`, rồi `mounted(b)`.

Yêu cầu: liệt kê effects ở bước 4 và 5, route sau mỗi bước, focus cuối và runId cuối. Nêu riêng việc controller bỏ qua callback không tự giải phóng tài nguyên ra sao.

### Bài 3. Chế độ biến mất trong lúc khởi tạo

Khởi tạo shell, chọn care và Start. Gọi `ready(token)` để vào stage mounting, chưa mounted. Gọi `setAvailable("care", false)`, rồi `setAvailable("explore", false)`, rồi callback `mounted(token)`. Cuối cùng bật lại explore.

Yêu cầu: ghi selected, controls, focus và route sau từng thay đổi khả dụng. Có run nào được bắt đầu không? Nêu cách tránh một scene mồ côi nếu backend đã tạo instance trước khi nhận hủy.

### Bài 4. Kết quả không đến từ hoạt ảnh

Một lượt care đang playing có `runId = run-1`. Nguồn có thẩm quyền chốt `{version:1, runId:"run-1", modeId:"care", score:1, tasks:1, ticks:7}`. Trước đó chỉ có hoạt ảnh chuẩn bị ở nhịp 2–3, xác nhận một điểm ở nhịp 4, hồi phục ở 5–7.

Yêu cầu: nêu điểm UI nên hiển thị ở các đoạn, số SAVE_RESULT khi gửi finish packet hai lần, và điểm trên trang kết quả sau khi đối tượng packet ban đầu bị sửa `score = 999`. Đừng gọi mã finish với snapshot ví dụ 12 điểm nếu đang giải bộ dữ kiện 1 điểm này.

### Bài 5. Packet sai nhưng đúng run

Dựng shell đang playing care với runId run-1. Gửi packet đủ trường version/runId/modeId nhưng `tasks:5`, score 12, ticks 120. Bắt lỗi trong test rồi gửi packet hợp lệ `tasks:4`.

Yêu cầu: kiểm tra route/active sau lỗi đầu, số effect của lần lỗi và số effect của lần hợp lệ. Nêu một chính sách ranh giới ứng dụng để lỗi schema không làm đóng băng menu. Phân biệt với packet `run-99`, vốn không thuộc run hiện tại.

### Bài 6. Thiết kế test adapter không cần chuột

Đầu vào là ba trang main/modes/results của Vườn Nhỏ, hai mode khả dụng và một loader có công tắc trì hoãn/lỗi. Viết bảng tối thiểu tám bước gồm thao tác, focus kỳ vọng, route kỳ vọng và dữ liệu/effect cần quan sát.

Bắt buộc có: vào/ra Cài đặt, focus khác lựa chọn, Hủy rồi callback cũ xong, lỗi rồi Thử lại, hoàn tất lượt có 1 điểm, Chơi lại và hiện thông báo với âm thanh tắt. Thêm một ca UI scale lớn với chuỗi tiếng Việt đã cho. Bài này không có một bố cục pixel duy nhất; đáp án phải chỉ ra tiêu chí pass cụ thể và điều gì cần người kiểm tra thật.

<details>
<summary>Đối chiếu bài tập và lời giải thích</summary>

**Bài 1.** Sau Play, focus là `mode:explore`, selected explore. Move một bước đưa focus tới `mode:care` nhưng selected vẫn explore. Start hợp lệ phát LOAD modeId explore. Ở lần lặp có Activate mode:care, selected đổi care và Start phát LOAD care. Đây là chính sách chọn có cam kết của bài, không phải quy luật mọi UI.

**Bài 2.** Token a=1, b=2 trong shell mới. Hủy phát CANCEL token1 và về modes focus start. Ba callback cũ đều trả mảng rỗng; route vẫn loading token2, không có active run. ready2 phát một MOUNT run-2, route còn loading và focus cancel; mounted2 phát RUN_STARTED run-2, route playing, focus vỏ menu null. Adapter vẫn phải dọn tài nguyên/instance cũ bằng handle đúng; không được giải phóng tài nguyên dùng chung của run2 theo đường dẫn.

**Bài 3.** Rút care: một CANCEL, route modes, selected explore, controls `[mode:explore,start,back]`, focus mode:explore. Rút explore: selected null, controls `[back]`, focus back, route modes. mounted token cũ trả rỗng, không tạo active run. Bật explore: selected explore; controls như trên; focus back vẫn hợp lệ nên được giữ, không tự focus Start. Adapter cần hủy nhận và gỡ đúng instance chưa được nhận, với thao tác lặp an toàn; controller không làm việc dọn engine.

**Bài 4.** 0 ở chuẩn bị; sau xác nhận nhịp4 là 1, giữ 1 qua hồi phục. Kết thúc hợp lệ phát một SAVE_RESULT; finish trùng trả rỗng nên tổng vẫn một trong instance này. Packet đầu vào bị sửa không đổi result.score=1 vì copyResult đã sao chép và đóng băng. Đây chưa phải bảo đảm lưu exactly-once qua crash. Hoạt ảnh có thể nội suy con số trang trí nhưng giá trị có thẩm quyền và thông tin tiếp cận cần tránh diễn đạt sai trạng thái.

**Bài 5.** tasks5 vượt maxTasks4 của care, copyResult ném lỗi trước thay đổi. Route còn playing, active vẫn run-1 và không effect nào được trả từ lần ném lỗi. Packet tasks4 phát hai effect RUN_ENDED và SAVE_RESULT, route results, focus replay. Adapter có thể bắt lỗi, ghi diagnostic có giới hạn và đưa thông báo phục hồi/đường quay lại theo chính sách sản phẩm, không bịa tasks4 để âm thầm chấp nhận packet sai. Packet run-99 trả rỗng mà không chấp nhận kết quả.

**Bài 6.** Một bảng đạt yêu cầu phải có ít nhất các bằng chứng: main focus play lúc mở; vào settings rồi back khôi phục settings; modes focus care nhưng selection chưa đổi; chỉ activate mới chọn; cancel thật sự về modes; callback cũ không tạo RUN_STARTED; error cho retry/back và retry token mới; finish score1 hiện 1 khi tắt âm; replay tạo run mới và không dùng lại result cũ. Ca scale lớn phải kiểm tra đủ dấu tiếng Việt, không cắt nút/hint quan trọng, focus còn thấy và thứ tự sau reflow hợp nghĩa. Thực thi bằng phím/tay cầm, công bố trợ năng và kiểm tra thị giác là phần adapter cần thử thật, không thay bằng assertion mảng ID.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao không dùng chính chuỗi nhãn “Chăm vườn” làm khóa tuyến và file cảnh?
2. Token, epoch và runId ngăn ba loại nhầm lẫn nào?
3. Tại sao progress đạt 1 chưa đủ để chuyển playing?
4. Vì sao bước hủy cần chính sách riêng cho ý định, tác vụ nền và tài nguyên?
5. Khi quay lại một trang, điều gì quyết định focus cũ còn dùng được?
6. Vì sao render một lần nữa không nên phát SAVE_RESULT?
7. Một bản chốt đúng run nhưng sai schema khác gì một packet của run cũ?
8. Chạy nhiều assertion có chứng minh menu dùng được với trình đọc màn hình hoặc font tiếng Việt không?

Một cách tự đánh giá hữu ích là giải thích được từng câu bằng một chuỗi sự kiện cụ thể trong mã, rồi chỉ ra lớp chưa được kiểm tra. Nếu chỉ nhớ tên pattern nhưng không dự đoán được callback cũ trở về sẽ làm gì, hợp đồng vẫn chưa đủ rõ.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Mã và nhãn có vòng đời khác nhau.** Nhãn có thể đổi theo ngôn ngữ hoặc quyết định nội dung, còn modeId phải định tuyến tới cùng định nghĩa. Dùng chuỗi “Chăm vườn” làm khóa sẽ khiến đổi chữ có thể làm hỏng ánh xạ hoặc dữ liệu cũ; giữ `care` ổn định và tra nhãn riêng.
2. **Ba danh tính chặn ba sự nhầm lẫn.** Token gắn callback với một lần tải, epoch gắn ý định với phiên bản view đang hiện, runId gắn bản chốt với phiên chơi được nhận. Token mới không tự loại sự kiện nút từ view cũ, và epoch không tự xác thực kết quả của run.
3. **Tiến độ không xác nhận khả năng chơi.** Fraction 1 chỉ là phép báo tiến độ trong giai đoạn nạp; còn cần ready để phát MOUNT và mounted để nhận RUN_STARTED. Nếu bỏ các bước này, tài nguyên đã có nhưng scene gắn thất bại vẫn có thể bị trình bày là đang chơi.
4. **Bỏ ý định không hủy được mọi cấp phát.** Controller có thể ngừng nhận callback ngay, I/O có thể không dừng được và scene có thể đã dựng một phần. Adapter phải dọn đúng handle/lease không được nhận, không suy từ tên đường dẫn rồi giải phóng tài nguyên đang dùng ở lượt mới.
5. **Focus cũ chỉ hợp lệ nếu control còn hoạt động trong tuyến mới.** Khôi phục theo ID, kiểm tra nó có trong controls sau thay đổi khả dụng/layout; nếu không, dùng điểm rơi có ý nghĩa của tuyến. Chỉ số hoặc tọa độ cũ không giữ được ý nghĩa khi danh sách thay đổi.
6. **Render là phép chiếu, không phải một lần hoàn tất gameplay.** Nếu SAVE_RESULT nằm trong render, mỗi thay đổi bố cục hoặc mở lại view có thể gửi lại yêu cầu. Phát từ chuyển trạng thái finish được nhận; lớp lưu vẫn cần khóa idempotency và xác nhận bền vững riêng.
7. **Đúng run nhưng sai schema là lỗi dữ liệu cần được phơi bày có kiểm soát.** Mô hình ném trước khi đổi playing/active, để ranh giới ứng dụng ghi diagnostic và chọn đường phục hồi; không tự sửa số liệu cho vừa luật. Packet run cũ chỉ được bỏ qua vì không còn thuộc giao dịch hiện tại, không dùng nó để thay kết quả.
8. **Không.** Assertion chỉ kiểm tra những hợp đồng logic được mô hình hóa; nó không chạy font, bố cục, lời đọc hay thiết bị đầu vào. Cần kiểm thử adapter với tiếng Việt thật, scale lớn, bàn phím/tay cầm và công nghệ trợ năng liên quan, rồi thử với người dùng phù hợp khi có điều kiện; không suy ra chứng nhận tuân thủ.

</details>

## 13. Checklist nghiệm thu

Trước khi coi ba màn hình đã nối được, kiểm tra:

- [ ] Có bảng route và Back cho mọi tuyến, không có ngõ cụt khi tải lỗi hoặc thiếu mode.
- [ ] Có focus đầu và focus phục hồi theo ID, không phụ thuộc một lần rê chuột.
- [ ] Lựa chọn mode hiển thị rõ và thống nhất với cấu hình gửi tới run manager.
- [ ] Chỉ một yêu cầu bắt đầu được nhận từ một view, có token và stage kiểm tra callback.
- [ ] Hủy không tự bật gameplay khi callback cũ về; adapter dọn phần không được nhận.
- [ ] Playing chỉ xuất hiện sau xác nhận gắn run, không do phần trăm hoặc timer giả.
- [ ] Kết quả sao chép từ run chính xác; duplicate finish không nhân side effect trong controller.
- [ ] Yêu cầu lưu và xác nhận lưu được diễn đạt khác nhau.
- [ ] Cài đặt hỗ trợ, đường quay lại và thông báo lỗi có thể dùng không cần âm thanh hoặc chuột.
- [ ] Có kiểm thử thiết bị, scale, locale và công nghệ trợ năng ngoài các test mô hình.

- [ ] Cập nhật progress không đổi epoch/focus; ready và mounted lặp không phát thêm MOUNT hoặc RUN_STARTED.
- [ ] Nhấn giữ xác nhận qua lần đổi màn không rò thành lệnh gameplay; kiểm tra trên adapter thiết bị thật.

Đây là tiêu chí kỹ thuật ban đầu của ví dụ, không phải chứng nhận tuân thủ. Khi sản phẩm thêm Continue, nhiều profile, nội dung tải thêm, quyền tài khoản hoặc nhiều người, cần mở rộng state và giao thức một cách tường minh thay vì bổ sung các cờ ngầm trong mỗi nút.

## 14. Tài liệu tham khảo

Các liên kết được kiểm tra khi soạn bài. Công thức trạng thái, dữ kiện Vườn Nhỏ, mã controller, số liệu và bài tập là ví dụ tự xây dựng; tài liệu tham khảo không xác nhận kết quả của các test này. Chọn đúng phiên bản engine và quy định nền tảng của dự án.

1. [Xbox: XAG 112 — UI navigation](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-112-ui-navigation): tham chiếu hiện hành về đường điều hướng, nhiều loại đầu vào và tính nhất quán. Trang Microsoft Learn cũ ghi đã lưu trữ, nên ưu tiên trang này.
2. [W3C: Dialog Modal Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): mẫu tương tác focus khi có modal trên web; không áp dụng vai trò dialog cho mọi trang menu.
3. [W3C: Understanding SC 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): phân biệt thông báo trạng thái với đổi ngữ cảnh và tránh cướp focus không cần thiết.
4. [Godot 4.6: Keyboard/Controller Navigation and Focus](https://docs.godotengine.org/en/4.6/tutorials/ui/gui_navigation.html): điểm nối focus, láng giềng và action UI vào engine cụ thể.
5. [Godot 4.6: Control](https://docs.godotengine.org/en/4.6/classes/class_control.html): tra luồng GUI input, `accept_event`, focus và thuộc tính control.
6. [Godot 4.6: Background loading](https://docs.godotengine.org/en/4.6/tutorials/io/background_loading.html): đối chiếu yêu cầu tải nền, kiểm tra trạng thái và thời điểm lấy tài nguyên.
