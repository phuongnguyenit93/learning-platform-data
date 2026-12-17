# Cân bằng độ khó và tài nguyên theo số người tham gia

> **Trọng tâm bài học:** Cân bằng khối lượng, tài nguyên và thời hạn theo số slot thực sự tham gia, đồng thời tính đến công đoạn dùng chung và chi phí phối hợp.
> **Nguyên tắc cốt lõi:** Tính kế hoạch từ roster đã chấp thuận rồi khóa theo vòng; mất điều khiển không được cấp lặp tài nguyên hoặc âm thầm đổi nghĩa vụ, và test mô hình không thay thế trải nghiệm người chơi.

## Mục tiêu học tập

1. Định nghĩa ai được tính vào quy mô nhóm, phân biệt slot, người quan sát và thiết bị.
2. Chọn đại lượng cố định, theo đầu người hoặc tăng dưới tuyến tính, ghi rõ đơn vị.
3. Phát hiện nút thắt dùng chung trước khi áp dụng hệ số khối lượng.
4. Lập bảng mục tiêu, tài nguyên và thời hạn cho một đến bốn người.
5. Khóa cấu hình theo vòng và xử lý mất điều khiển không tạo thêm tài nguyên.
6. Kiểm tra bảo toàn, deadline, đề xuất lỗi thời và thứ tự callback.

Một màn chăm vườn dành cho một người có thể trở nên quá ngắn khi bốn người chia nhau việc. Nhưng nhân mọi chỉ tiêu lên bốn cũng chưa chắc giải quyết được: bốn người vẫn có thể xếp hàng trước cùng một bàn dán nhãn, va vào nhau trên lối hẹp hoặc chờ thông tin mà chỉ một người nhìn thấy.

Câu hỏi không phải chỉ là “nhân độ khó với bao nhiêu”, mà là: **thêm một người làm thay đổi năng lực nào, tạo thêm chi phí phối hợp nào và cần thêm nguồn lực nào?** Cấu hình phải có ý nghĩa về trải nghiệm và có hợp đồng thực thi rõ khi người tham gia thay đổi.

Bài dùng trò chơi cục bộ phi bạo lực: một đến bốn người tưới các khay cây rồi dán nhãn. Công thức, mã và số liệu là mô hình học tập tự xây dựng, không phải thông số thương mại hay kết quả đo người thật. Tick là đơn vị mô phỏng, không tự đồng nghĩa với giây, khung hình hoặc thời gian phản ứng.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết vòng cập nhật, trạng thái hữu hạn, mảng/object và phép chia nguyên. Ví dụ không cần engine. Khi tích hợp, vẫn phải nối model với input, scene, UI, đồng hồ và bản dựng.

**Số người là đầu vào thiết kế, không phải phép đo khả năng hoặc nhu cầu tiếp cận cá nhân.** Không quy một người dùng thiết bị hỗ trợ thành “0,5 người”; cũng không coi người ít tạo input là không đóng góp.

## 2. Đếm đúng nhóm trước khi tính

### 2.1. Bốn số đếm khác nhau

| Đại lượng | Ví dụ | Dùng trực tiếp để tăng mục tiêu? |
|---|---|---|
| Thiết bị kết nối | Hai tay cầm và bàn phím | Không; một người có thể dùng nhiều thiết bị |
| Slot đã tham gia | P1, P2, P3 | Cần thêm vai trò và trạng thái sẵn sàng |
| Slot đủ điều kiện bắt đầu | Sẵn sàng, có điều khiển, không quan sát | Có, theo chính sách công bố |
| Slot phát input gần đây | P1 di chuyển, P2 đọc mục tiêu | Không; ít input không có nghĩa đã rời |

Roster trong ví dụ có `id`, `connected`, `ready`, `spectator`. `connected` là tín hiệu do adapter cung cấp, không tự xác thực người thật hay ánh xạ một-một với ID phần cứng.

\[
n=|\{p:p.connected\land p.ready\land\neg p.spectator\}|
\]

Miền hỗ trợ là \(1\le n\le4\). Nhóm rỗng bị từ chối trước phép chia. Năm người hợp lệ cũng bị từ chối thay vì âm thầm kẹp xuống bốn. Mở rộng nhóm cần thiết kế và kiểm thử mới.

P3 chưa sẵn sàng không được tính; P3 cũng chưa có quyền hành động trong vòng đó. Không vừa dùng mục tiêu hai người vừa cho ba người thao tác để tiện.

### 2.2. Tách ba quyết định

- **Ai thuộc nhóm?** Roster và luật tham gia.
- **Nhóm muốn chơi luật nào?** Chế độ và chấp thuận.
- **Máy nhận input từ đâu?** Adapter và ánh xạ thiết bị.

[Unity PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInputManager.html) cung cấp điểm tích hợp join/leave và giới hạn người chơi. Tạo một prefab không tự xác định slot là người quan sát, người chờ hay thành viên của vòng đã khóa.

### 2.3. Chính sách của bản mẫu

- Lập/đổi kế hoạch ở giữa các vòng.
- Mọi slot hợp lệ phải chấp thuận cùng đề xuất trước khi bắt đầu.
- Vòng giữ nguyên roster, khay, bể nước và thời hạn.
- Mất điều khiển thành viên làm tạm dừng, không giảm chỉ tiêu.
- Reconnect cần tuyến input hợp lệ và hành động tiếp tục rõ ràng.
- Đổi thành phần lâu dài cần bỏ vòng tạm thời rồi lập vòng mới.
- Model chỉ tạo kết quả vòng, không ghi thưởng chiến dịch hoặc tệp lưu.

Game cho tham gia giữa màn có thể dùng luật khác, nhưng phải định nghĩa chuyển phần việc, nước đã tiêu, quyền nhận thưởng và nghĩa vụ còn lại. “Tính lại `n`” không đủ.

## 3. Chọn cách tăng cho từng đại lượng

### 3.1. Giữ tuyệt đối

Một màn có thể giữ một bàn trung tâm hoặc một cửa ra dù thêm người. Nhân số bàn là đổi cấu trúc hoạt động, không chỉ tăng năng lực. Một bàn có thể tạo phân vai thú vị; cũng có thể gây chờ vô nghĩa. Chọn theo trải nghiệm cần có, không để mọi cột dùng cùng hệ số.

### 3.2. Cấp theo đầu người

Nước dự phòng có thể là `2 đơn vị/slot/vòng`, tổng \(2n\). Nhưng cần ghi rõ:

- Roster nào được chụp để tính?
- Cấp phần mới hay nhân lại số dư?
- Phần chưa dùng là bể chung hay quyền riêng?
- Làm tròn từng người hay sau khi cộng?

Nếu tài nguyên nguyên không chia đều, dùng bể chung hoặc phân phần dư luân phiên minh bạch. Không để slot nhỏ luôn hưởng phần dư chỉ vì vòng lặp xử lý trước.

### 3.3. Tăng dưới tuyến tính

Việc có thể chia không có nghĩa chia hoàn hảo. Với bốn quy mô, bảng thử nghiệm thường dễ hiểu hơn một hàm tùy ý. Bài chọn:

\[
B(n)=8n-n(n-1),\quad n\in\{1,2,3,4\}
\]

Số khay là `8,14,18,20`; người thêm lần lượt làm khối lượng tăng `6,4,2`. Đây là biểu thức cho miền nhỏ đã nêu, không được kéo sang \(n=10\).

Giữ số khay mà tăng chính xác, tốc độ, mật độ thông tin hay số việc đồng thời sẽ tác động khác nhau. Bài chỉ thay khối lượng và thời hạn tùy chọn; không tự giảm kích thước nút hay yêu cầu bấm nhanh hơn.

### 3.4. Ghi mốc và đơn vị

| Thông số | Mốc | Quy tắc |
|---|---|---|
| Khay | 8 khay/nhóm một người/vòng | Bảng 8,14,18,20 |
| Nước sử dụng | 2 đơn vị/khay bắt đầu tưới | \(2B\) nếu mỗi khay bắt đầu một lần |
| Nước dự phòng | 2 đơn vị/slot/vòng | \(2n\) |
| Bàn nhãn | 1 bàn/nhóm | Cố định |
| Tưới | 4 tick/khay | Không giảm theo nhóm |
| Nhãn | 1 tick/khay | Tuần tự ở một bàn |
| Hạn chuẩn | 48 tick/vòng | Cố định |
| Thao tác thay thế | Cùng ý định gameplay | Không âm thầm đổi kinh tế |

Cách nhấn bật/tắt thay giữ nút là đường tạo ý định, không tự tạo thêm nước. Hỗ trợ có ảnh hưởng luật phải mô tả riêng. [XAG 107](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input) là nguồn về input thay thế; bảng và hệ số này do bài tự thiết kế.

## 4. Kiểm tra nút thắt dùng chung

### 4.1. Hai nguồn công việc

Mỗi khay được tưới bốn tick, có thể làm song song. Sau đó khay cần một tick dán nhãn tại bàn duy nhất. Mỗi người chỉ giữ một việc cùng lúc.

Model bỏ qua đi lại, camera và thao tác UI. Vì vậy nó kiểm tra hợp đồng, chưa mô phỏng đầy đủ cảm giác chơi.

Một lịch hợp lệ dễ kiểm tra là tưới hết theo đợt tối đa \(n\) khay, rồi dán hết nhãn:

\[
T_{\text{hai pha}}=4\lceil B/n\rceil+B
\]

Đây là thời gian của **lịch cụ thể**, không phải chứng minh tối ưu. Chồng lấp tưới/nhãn có thể nhanh hơn, còn cản trở vật lý ngoài model có thể lâu hơn.

Một cận dưới khác:

\[
T_{\min}\ge\max(4\lceil B/n\rceil,\ B)
\]

Cận dưới chỉ nói không thể nhanh hơn số đó; nó không chứng minh có lịch đạt số đó. Lịch đã xây là bằng chứng tồn tại trong model; cận dưới là giới hạn cho mọi lịch theo giả định.

### 4.2. Phản ví dụ cho nhân thẳng

Nếu giao `8n` khay, bốn người nhận 32 khay. Lịch hai pha mất \(4\times8+32=64\) tick, quá hạn 48.

Điều này bác bỏ **lịch minh họa ấy**, chưa bác bỏ mọi lịch chồng lấp tốt hơn. Muốn chứng minh bất khả thi chỉ bằng bàn nhãn, một hạn dưới 32 tick là đủ: 32 nhãn tuần tự đã vượt hạn.

Với bảng bài học:

| Người | Khay | Nước đầu | Tưới theo đợt | Nhãn | Hai pha | Dư so với 48 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 8 | 18 | 32 | 8 | 40 | 8 |
| 2 | 14 | 32 | 28 | 14 | 42 | 6 |
| 3 | 18 | 42 | 24 | 18 | 42 | 6 |
| 4 | 20 | 48 | 20 | 20 | 40 | 8 |

Lịch hợp lệ nằm trong khoảng hẹp, không đồng nghĩa các nhóm có cùng độ khó. Nhóm một người phải đổi vai nhiều; nhóm bốn có thể chịu màn nhỏ và giao tiếp nhiều hơn. Cần bản dựng để đánh giá.

### 4.3. Tài nguyên không chữa mọi nút thắt

Tăng nước 48 lên 96 không làm bàn nhãn nhanh hơn. Thêm người không giúp một việc chỉ cho P1 làm.

Phân biệt:

- thiếu tồn kho: không đủ nước;
- thiếu không gian: có nước nhưng không tới khay;
- thiếu năng lực công đoạn: bàn luôn bận;
- thiếu thông tin: mọi người chờ một người hiểu mục tiêu;
- rào cản thao tác: không vận hành được nút.

Sửa tốt có thể là trạng thái bàn dễ đọc, vùng chờ hoặc đổi vai, thay vì cộng nước.

## 5. Ngân sách theo vòng, không theo callback

Bể đầu vòng:

\[
W_0(n)=2B(n)+2n
\]

Nước chỉ trừ khi khay khô được chấp nhận vào trạng thái đang tưới. Lệnh sai, cũ, tranh khay hoặc khi actor bận không tiêu nước.

\[
W_{\text{còn}}+W_{\text{đã dùng}}=W_0
\]
\[
W_{\text{đã dùng}}=2\times\text{số khay từng bắt đầu tưới}
\]

Hủy cả vòng không hoàn nước vào chiến dịch: bể chỉ tồn tại trong vòng. Vòng mới tạo bể mới, không cộng vào bể cũ. Thêm kinh tế dài hạn cần hợp đồng snapshot, tiêu/hoàn và ghi thưởng riêng.

### 5.1. Ý nghĩa của dự phòng

Model không có tưới hụt hay rò rỉ nên \(2n\) không được dùng. Nó minh họa cách giữ ngân sách, không chứng minh mức dự phòng phù hợp sản phẩm.

Nếu thêm thất thoát, định nghĩa sự kiện, lượng và giới hạn rồi sửa bất biến thành tổng nước còn + tưới + thất thoát = đầu vòng. Không vừa cho mất nước tùy ý vừa giữ test mỗi khay chỉ tiêu hai nước.

### 5.2. Ba lỗi cấp phát

**Cấp toàn bộ định mức mỗi reconnect:** bể tăng không giới hạn dù không vòng mới. Cấp một lần theo `roundId`.

**Co bể theo số online tức thời:** nhóm ba đã dùng 30/42 nước có thể bị đổi ngân sách thành 32 mà không biết khoản đang đặt chỗ. Bài không rescale giữa vòng.

**Giảm chỉ tiêu ở UI nhưng quên bộ xét thắng/thưởng:** ba nguồn cấu hình bắt đầu mâu thuẫn. Dùng một snapshot kế hoạch cho mọi nơi.

### 5.3. Phân biệt các mốc

1. Cấp bể: một lần lúc bắt đầu.
2. Chấp nhận tưới: trừ hai nước, khóa khay.
3. Đang tưới: tác vụ giữ khay và tiến theo tick.
4. Tưới xong: chờ nhãn.
5. Nhãn xong: tăng số khay hoàn thành.
6. Terminal: ngừng nhận gameplay.

Đã nhận nước chưa nghĩa đạt mục tiêu. UI có thể hiển thị từng công đoạn; thắng chỉ dựa vào `done`.

## 6. Khóa hợp đồng ở ranh giới an toàn

### 6.1. Đề xuất không phải bắt đầu

Đề xuất chứa phiên bản luật, tập slot, mode, khay/nước/hạn và revision roster. Mỗi slot chấp thuận cùng đề xuất. Thay roster làm phiếu cũ hết hiệu lực, dù nút bắt đầu cũ còn trên màn hình.

`approved` là tập ID, không phải số lần nhấn. P1 nhấn ba lần không thay P2/P3. Model giả định adapter đã xác định ai điều khiển slot nào; API tên slot không phải cơ chế chống giả mạo.

### 6.2. Giữ quy tắc giữa vòng

Sau bắt đầu, `roundId` gắn snapshot bất biến. Không `setRoster`, không đổi mode, không cấp thêm vì callback kết nối. View là bản sao đóng băng, sửa nó không sửa game.

Đừng dùng chính sách này để buộc người chơi chịu rào cản. Sản phẩm có thể cần áp dụng hỗ trợ ngay: tạm dừng, giữ việc đã làm, chuyển phần còn lại theo quy tắc rõ và trình bày trước khi tiếp tục. Đường đó cần đặc tả riêng. [XAG 108](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options) khuyến nghị lựa chọn độ khó linh hoạt, chi tiết và nhãn tôn trọng; ba mode trong bài chỉ là lát cắt kỹ thuật, không triển khai đầy đủ hướng dẫn.

### 6.3. Luồng điều phối

```mermaid
flowchart TD
  A["Roster giữa các vòng"] --> B["Lọc slot đủ điều kiện"]
  B --> C{"Từ 1 đến 4 người?"}
  C -- "Không" --> D["Từ chối, không cấp nước"]
  C -- "Có" --> E["Tính plan có phiên bản"]
  E --> F["Từng slot chấp thuận"]
  F --> G{"Roster vẫn khớp và đủ phiếu?"}
  G -- "Không còn khớp" --> A
  G -- "Có" --> H["Bắt đầu, khóa ngân sách"]
  H --> I["Xét lệnh theo tick"]
  I --> J{"Mất điều khiển?"}
  J -- "Có" --> K["Dừng tick, vô hiệu input cũ"]
  K --> L{"Nối lại và chủ động tiếp tục?"}
  L -- "Có" --> I
  L -- "Bỏ vòng" --> A
  J -- "Không" --> M{"Xong hoặc hết hạn?"}
  M -- "Chưa" --> I
  M -- "Rồi" --> N["Kết quả vòng"]
  N --> A
```

## 7. Mất điều khiển không phải thay đổi độ khó

[Unity PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html) có thông báo mất/nhận lại thiết bị tùy cấu hình notification. [Godot Input](https://docs.godotengine.org/en/4.5/classes/class_input.html) có `joy_connection_changed`. Engine không tự quyết giảm mục tiêu hay cấp thêm nước.

### 7.1. Giữ và vô hiệu đúng phần

Giữ tiến trình, nước, việc đang làm, thời gian còn, tick và thành viên vòng. Vô hiệu input chờ, held state ở adapter, panel tiếp tục cũ và tuyến thiết bị cũ.

Code dùng `epoch` chung và `generation` riêng slot. Mất/nhận lại kết nối tăng dấu phiên; `resume` tăng epoch. Input phải mang token **lúc xếp hàng**. Lấy token hiện tại lúc dequeue sẽ đóng dấu mới cho ý định cũ.

Reset held state và yêu cầu thả–nhấn lại thuộc adapter thiết bị, chưa được chương trình kiểm tra. Token chỉ nhận diện ngữ cảnh, không đọc được trạng thái vật lý của ngón tay.

### 7.2. Không chạy bù thời gian dừng

`advance` khi `PAUSED` trả view cũ, không giảm tác vụ hoặc tăng tick. Tiếp tục không chạy dồn số tick đã lỡ.

UI chờ có thể dùng thời gian thực, còn deadline vườn dùng thời gian mô phỏng. Không nhân `timeScale` theo số người để cân bằng. [Unity Time.timeScale](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale) mô tả ảnh hưởng đến thời gian và `FixedUpdate`; tích hợp phải kiểm tra riêng subsystem dùng unscaled time.

### 7.3. Khi người chơi rời hẳn

Bài cho bỏ vòng tạm thời rồi lập vòng mới. Không đổi \(n\), giữ thưởng cũ và cấp nước mới trong cùng vòng.

Với màn dài, có thể chuyển ở checkpoint, giữ khay đã xác nhận và tính phần còn lại. Đường ấy phải bảo toàn tiến trình và chống lặp thưởng; ví dụ nhỏ không triển khai nó. Một hệ thống chỉ có cửa “bỏ hết” không đủ cho mọi sản phẩm.

## 8. Sản phẩm mẫu: kế hoạch vòng chăm vườn

Mục tiêu kỹ thuật là có lịch hai pha chạy được ở mọi quy mô hỗ trợ và giữ hợp đồng khi ngắt điều khiển. Chưa có bằng chứng nhóm thấy vui hoặc công bằng.

### 8.1. Đầu vào, đầu ra và điều kiện biên

Roster tối đa tám slot, tối đa bốn đủ điều kiện. Các mode `calm/standard/brisk` có thời hạn `64/48/44` tick; số khay và nước không đổi giữa ba mode.

Đầu ra gồm bảng 1–4 người, snapshot plan, trạng thái khay/tác vụ, nước còn/tiêu và terminal `SUCCESS/EXPIRED/ABORTED`. Không có đồ họa, đi lại, âm thanh, hồ sơ hoặc tay cầm thật.

Các nhánh cần kiểm tra: nhóm rỗng; quá miền; đề xuất cũ; chưa đủ phiếu; actor tranh khay; malformed batch; mất điều khiển; reconnect; deadline đúng biên; terminal không nhận lệnh.

**Sản phẩm đầu-cuối:** chương trình tự chứa ở mục 10 nhận roster và mode, tạo đề xuất, kiểm tra đủ phiếu, chạy vòng theo tick và in bảng kết quả của cả bốn quy mô. Khi tự nghiệm thu riêng ca ba người, chạy `twoPhaseRun(3, "standard")` trên state mới: đầu vào là P1/P2/P3 đều sẵn sàng, không quan sát; đầu ra phải là `SUCCESS` ở tick 42, đủ 18 khay `done`, nước còn 6 và đã dùng 36. Không đưa số đo thời gian thật hay kết quả khảo sát vào đầu ra này.

**Tiêu chí ngoại lệ:** với cùng chương trình, lobby rỗng hoặc phiếu thiếu phải bị từ chối trước khi tạo vòng; ca hai người chờ bảy tick rồi chạy lịch hai pha kết thúc `EXPIRED` ở tick 48, không được chạy thêm để sửa kết quả. Ca mất điều khiển phải giữ nguyên plan và nước, chờ tuyến input hợp lệ rồi tiếp tục rõ ràng; phần Bài thực hành kiểm tra các điều kiện này theo dữ kiện độc lập.

### 8.2. Vì sao chọn cấu trúc này?

- **Khối lượng tăng dưới tuyến tính:** bù nút thắt bàn nhãn trong lịch chứng minh, không gán “năng lực” cá nhân.
- **Nước cần và dự phòng tách riêng:** thấy khoản theo khay và khoản theo thành viên, dễ phát hiện cấp lặp.
- **Chỉ nhãn xong mới tính hoàn thành:** tránh biến tiến trình đang làm thành kết quả đã xác nhận.
- **Thứ tự slot luân phiên:** xung đột cùng tick không lệ thuộc thứ tự callback. Đây chưa phải chứng minh công bằng dài hạn.
- **Chấp thuận trước vòng:** mọi người biết hợp đồng; phiếu cũ không dùng cho roster mới.
- **Pause khi mất điều khiển:** không dùng sự cố kỹ thuật làm thay đổi gánh nặng chưa thỏa thuận.

### 8.3. Hợp đồng tick

Ở mỗi `advance`: xét lệnh, giảm một tick các tác vụ, tăng tick vòng, rồi xét kết quả. Tưới bắt đầu tick 0 hoàn tất sau cập nhật thứ tư, khi tick thành 4.

Nhãn cuối xong đúng deadline được nhận: xét hoàn thành trước hết hạn. Nếu còn khay chưa xong ở deadline, kết thúc ngay. Đảo thứ tự sẽ đổi kết quả biên; phải đổi đặc tả và test tương ứng.

## 9. Cách đọc chương trình

`makePlan` thuần, `makeGame` giữ state trong closure, `view` sao chép và đóng băng.

`advance` có hai lớp:

1. Kiểm tra toàn bộ batch về shape, số lượng, slot trùng và miền số trước commit. Batch sai không tăng tick.
2. Với batch hợp lệ, xét token/sequence và điều kiện gameplay. Lệnh cũ hoặc không khả thi không tạo việc, nhưng tick mô phỏng hợp lệ vẫn trôi.

Request mới đúng token/sequence được tiêu sequence dù actor bận hoặc khay đã được nhận. Token cũ không tiêu sequence. Đừng dùng “nước không giảm” để suy lệnh chưa được xem.

`twoPhaseRun` là tác nhân kiểm thử thấy toàn bộ state, không phải AI người chơi. Thời gian nó đạt không phải thời gian người thật.

## 10. Ví dụ JavaScript tự chứa

Chạy trọn block trong Node.js có `Object.hasOwn`. Không cần thư viện hay tài nguyên engine; dữ liệu chỉ ở bộ nhớ.

```javascript
"use strict";
let checks = 0;
function ok(value, message = "assert") {
  checks++;
  if (!value) throw new Error(message);
}
function same(a, b, message = "same") {
  ok(JSON.stringify(a) === JSON.stringify(b), message);
}
function throws(fn, message = "must reject") {
  let rejected = false;
  try { fn(); } catch { rejected = true; }
  ok(rejected, message);
}
function demand(value, message) {
  if (!value) throw new TypeError(message);
}
function integer(n, min, max, name) {
  demand(Number.isSafeInteger(n) && n >= min && n <= max, name);
  return n;
}
function freeze(value) {
  if (value && typeof value === "object" && !Object.isFrozen(value)) {
    Object.values(value).forEach(freeze);
    Object.freeze(value);
  }
  return value;
}
const copy = x => JSON.parse(JSON.stringify(x));
const MODES = freeze({ calm: 64, standard: 48, brisk: 44 });
function rosterOf(rows) {
  demand(Array.isArray(rows) && rows.length <= 8, "roster length");
  const seen = new Set();
  const result = rows.map(row => {
    demand(row && typeof row === "object" && !Array.isArray(row), "row");
    sameKeys(row, ["id", "connected", "ready", "spectator"]);
    demand(typeof row.id === "string" &&
      /^[A-Z][A-Z0-9_-]{0,15}$/.test(row.id), "slot id");
    demand(!seen.has(row.id), "duplicate slot");
    seen.add(row.id);
    for (const k of ["connected", "ready", "spectator"]) {
      demand(typeof row[k] === "boolean", k);
    }
    return { ...row };
  });
  return result.sort((a, b) => a.id.localeCompare(b.id, "en"));
}
function sameKeys(object, keys) {
  demand(JSON.stringify(Object.keys(object).sort()) ===
    JSON.stringify([...keys].sort()), "object keys");
}
function makePlan(rows, mode) {
  const valid = rosterOf(rows);
  demand(Object.hasOwn(MODES, mode), "mode");
  const ids = valid.filter(r => r.connected && r.ready && !r.spectator)
    .map(r => r.id);
  const n = integer(ids.length, 1, 4, "eligible players");
  const beds = 8 * n - n * (n - 1);
  return freeze({
    rulesVersion: "greenhouse-group-v1",
    mode, ids, n, beds,
    waterPerBed: 2,
    waterBudget: 2 * beds + 2 * n,
    wateringTicks: 4, labelTicks: 1, labelStations: 1,
    deadlineTicks: MODES[mode],
    twoPhaseTicks: 4 * Math.ceil(beds / n) + beds
  });
}
function makeGame(initialRows) {
  let roster = rosterOf(initialRows), rosterRev = 1;
  let nextTicket = 1, nextRound = 1, proposal = null, round = null;
  const active = () => round &&
    (round.status === "RUNNING" || round.status === "PAUSED");
  function getProposal(id) {
    demand(proposal && proposal.id === id &&
      proposal.rosterRev === rosterRev, "stale proposal");
    return proposal;
  }
  function view() {
    if (!round) return freeze({ status: "LOBBY", rosterRev });
    return freeze(copy({
      roundId: round.id, epoch: round.epoch, status: round.status,
      tick: round.tick, plan: round.plan, water: round.water,
      spent: round.spent, beds: round.beds, station: round.station,
      actors: round.actors
    }));
  }
  return {
    view,
    setRoster(rows) {
      demand(!active(), "roster locked during round");
      const valid = rosterOf(rows);
      roster = valid;
      rosterRev++;
      proposal = null;
    },
    propose(mode) {
      demand(!active(), "round active");
      const plan = makePlan(roster, mode);
      proposal = {
        id: nextTicket++, rosterRev, plan, approved: new Set()
      };
      return freeze({ id: proposal.id, rosterRev, plan });
    },
    approve(id, slot) {
      const p = getProposal(id);
      demand(p.plan.ids.includes(slot), "not an eligible slot");
      p.approved.add(slot);
      return p.approved.size;
    },
    start(id) {
      demand(!active(), "round active");
      const p = getProposal(id);
      demand(p.plan.ids.every(id => p.approved.has(id)), "approval missing");
      const actors = Object.fromEntries(p.plan.ids.map(id => [id, {
        connected: true, generation: 1, lastSeq: 0, busy: null
      }]));
      round = {
        id: nextRound++, epoch: 1, status: "RUNNING", tick: 0,
        plan: p.plan, water: p.plan.waterBudget, spent: 0,
        beds: Array(p.plan.beds).fill("dry"), station: null, actors
      };
      proposal = null;
      return view();
    },
    token(slot) {
      demand(active() && Object.hasOwn(round.actors, slot), "actor token");
      return freeze({
        roundId: round.id, epoch: round.epoch,
        slot, generation: round.actors[slot].generation
      });
    },
    setConnected(slot, connected) {
      demand(typeof connected === "boolean", "connection boolean");
      const row = roster.find(r => r.id === slot);
      demand(row, "unknown roster slot");
      if (row.connected === connected) return view();
      roster = roster.map(r => r.id === slot ? { ...r, connected } : r);
      rosterRev++;
      proposal = null;
      if (active() && Object.hasOwn(round.actors, slot)) {
        const actor = round.actors[slot];
        actor.connected = connected;
        actor.generation++;
        round.epoch++;
        round.status = "PAUSED";
      }
      return view();
    },
    resume() {
      demand(round && round.status === "PAUSED", "not paused");
      demand(Object.values(round.actors).every(a => a.connected),
        "waiting for a participant");
      round.epoch++;
      round.status = "RUNNING";
      return view();
    },
    abort() {
      demand(active(), "no active round");
      round.status = "ABORTED";
      round.epoch++;
      round.station = null;
      for (const actor of Object.values(round.actors)) actor.busy = null;
      return view();
    },
    advance(commands = []) {
      demand(active(), "no active round");
      if (round.status === "PAUSED") return view();
      demand(Array.isArray(commands) &&
        commands.length <= round.plan.n, "command batch");
      const slots = new Set();
      for (const cmd of commands) {
        demand(cmd && typeof cmd === "object", "command");
        sameKeys(cmd, ["token", "seq", "kind", "bed"]);
        demand(cmd.token && typeof cmd.token === "object", "token shape");
        sameKeys(cmd.token, ["roundId", "epoch", "slot", "generation"]);
        integer(cmd.token.roundId, 1, 1e9, "roundId");
        integer(cmd.token.epoch, 1, 1e9, "epoch");
        integer(cmd.token.generation, 1, 1e9, "generation");
        demand(Object.hasOwn(round.actors, cmd.token.slot), "unknown actor");
        demand(!slots.has(cmd.token.slot), "two commands for one slot");
        slots.add(cmd.token.slot);
        integer(cmd.seq, 1, 1e9, "sequence");
        integer(cmd.bed, 0, round.plan.beds - 1, "bed");
        demand(cmd.kind === "water" || cmd.kind === "label", "kind");
      }
      const requests = new Map(commands.map(c => [c.token.slot, c]));
      const ids = round.plan.ids;
      const order = ids.slice(round.tick % ids.length)
        .concat(ids.slice(0, round.tick % ids.length));
      for (const slot of order) {
        const cmd = requests.get(slot);
        if (!cmd) continue;
        const a = round.actors[slot], t = cmd.token;
        if (t.roundId !== round.id || t.epoch !== round.epoch ||
            t.generation !== a.generation ||
            cmd.seq !== a.lastSeq + 1) continue;
        // A fresh well-formed request is consumed even if gameplay rejects it.
        a.lastSeq = cmd.seq;
        if (!a.connected || a.busy) continue;
        if (cmd.kind === "water" && round.beds[cmd.bed] === "dry" &&
            round.water >= round.plan.waterPerBed) {
          round.water -= round.plan.waterPerBed;
          round.spent += round.plan.waterPerBed;
          round.beds[cmd.bed] = "watering";
          a.busy = {
            kind: "water", bed: cmd.bed, left: round.plan.wateringTicks
          };
        } else if (cmd.kind === "label" &&
            round.beds[cmd.bed] === "wet" && round.station === null) {
          round.station = slot;
          round.beds[cmd.bed] = "labeling";
          a.busy = {
            kind: "label", bed: cmd.bed, left: round.plan.labelTicks
          };
        }
      }
      for (const [slot, actor] of Object.entries(round.actors)) {
        if (!actor.busy) continue;
        const task = actor.busy;
        task.left--;
        if (task.left === 0) {
          round.beds[task.bed] = task.kind === "water" ? "wet" : "done";
          if (task.kind === "label") {
            demand(round.station === slot, "station ownership");
            round.station = null;
          }
          actor.busy = null;
        }
      }
      round.tick++;
      // Work finishing exactly at the deadline is accepted.
      if (round.beds.every(s => s === "done")) round.status = "SUCCESS";
      else if (round.tick >= round.plan.deadlineTicks) round.status = "EXPIRED";
      return view();
    }
  };
}
function rows(n, spectators = 0) {
  return [
    ...Array.from({ length: n }, (_, i) => ({
      id: "P" + (i + 1), connected: true, ready: true, spectator: false
    })),
    ...Array.from({ length: spectators }, (_, i) => ({
      id: "S" + (i + 1), connected: true, ready: true, spectator: true
    }))
  ];
}
function started(n, mode = "standard", spectators = 0) {
  const game = makeGame(rows(n, spectators));
  const p = game.propose(mode);
  p.plan.ids.forEach(id => game.approve(p.id, id));
  game.start(p.id);
  return game;
}
function command(game, slot, kind, bed, token = game.token(slot)) {
  return { token, seq: game.view().actors[slot].lastSeq + 1, kind, bed };
}
function invariant(v) {
  same(v.water + v.spent, v.plan.waterBudget, "water conservation");
  ok(v.water >= 0 && v.spent >= 0, "nonnegative");
  const tasks = Object.values(v.actors).flatMap(a => a.busy ? [a.busy] : []);
  same(new Set(tasks.map(t => t.bed)).size, tasks.length, "one bed owner");
  same(tasks.filter(t => t.kind === "label").length,
    v.station === null ? 0 : 1, "one label station");
  same(v.spent, 2 * v.beds.filter(s => s !== "dry").length,
    "one charge per bed");
  ok(v.tick <= v.plan.deadlineTicks, "bounded clock");
}
function twoPhaseRun(n, mode = "standard", idleTicks = 0) {
  const game = started(n, mode);
  for (let i = 0; i < idleTicks; i++) game.advance([]);
  while (game.view().status === "RUNNING") {
    const v = game.view();
    const dry = v.beds.flatMap((s, i) => s === "dry" ? [i] : []);
    const watering = v.beds.includes("watering");
    const cmds = [];
    if (dry.length) {
      for (const slot of v.plan.ids) {
        if (!v.actors[slot].busy && dry.length) {
          cmds.push(command(game, slot, "water", dry.shift()));
        }
      }
    } else if (!watering && v.station === null) {
      const bed = v.beds.indexOf("wet");
      const slot = v.plan.ids.find(id => !v.actors[id].busy);
      if (bed >= 0 && slot) cmds.push(command(game, slot, "label", bed));
    }
    invariant(game.advance(cmds));
  }
  return game.view();
}
const table = [];
for (let n = 1; n <= 4; n++) {
  const p = makePlan(rows(n, 1), "standard");
  same(p.beds, [8, 14, 18, 20][n - 1]);
  same(p.waterBudget, [18, 32, 42, 48][n - 1]);
  for (const mode of Object.keys(MODES)) {
    const v = twoPhaseRun(n, mode);
    same(v.status, "SUCCESS");
    same(v.tick, p.twoPhaseTicks);
    same(v.water, 2 * n);
    same(v.beds.filter(s => s === "done").length, p.beds);
    if (mode === "standard") {
      table.push({ n, beds: p.beds, water: p.waterBudget,
        ticks: v.tick, reserve: v.water });
    }
  }
}
same(twoPhaseRun(2, "standard", 6).status, "SUCCESS");
same(twoPhaseRun(2, "standard", 6).tick, 48);
same(twoPhaseRun(2, "standard", 7).status, "EXPIRED");
throws(() => makePlan([], "standard"));
throws(() => makePlan(rows(5), "standard"));
throws(() => makePlan(rows(1), "unknown"));
throws(() => makePlan([...rows(1), ...rows(1)], "standard"));
const lobby = makeGame(rows(2));
const old = lobby.propose("standard");
lobby.approve(old.id, "P1");
throws(() => lobby.start(old.id));
lobby.setRoster(rows(3));
throws(() => lobby.start(old.id));
const fresh = lobby.propose("calm");
throws(() => lobby.approve(fresh.id, "GHOST"));
fresh.plan.ids.forEach(id => lobby.approve(fresh.id, id));
same(lobby.approve(fresh.id, "P1"), 3, "approval idempotent");
lobby.start(fresh.id);
const before = lobby.view();
throws(() => lobby.setRoster(rows(1)));
same(lobby.view(), before, "rejected roster change is atomic");
const frozen = lobby.view();
throws(() => { frozen.plan.n = 1; });
same(lobby.view().plan.n, 3);
const loss = started(2, "standard", 1);
const stale = loss.token("P1");
loss.advance([command(loss, "P1", "water", 0)]);
const active = loss.view();
loss.setConnected("S1", false);
same(loss.view(), active, "spectator loss does not pause participants");
loss.setConnected("P2", false);
const paused = loss.view();
same(paused.status, "PAUSED");
for (let i = 0; i < 20; i++) same(loss.advance([]), paused);
throws(() => loss.resume());
loss.setConnected("P2", true);
same(loss.view().status, "PAUSED", "no surprise auto-resume");
loss.resume();
const waterBefore = loss.view().water;
loss.advance([command(loss, "P1", "water", 1, stale)]);
same(loss.view().water, waterBefore, "old input cannot create work");
same(loss.view().plan, active.plan, "no mid-round rescale");
loss.abort();
loss.setRoster(rows(3));
const again = loss.propose("standard");
again.plan.ids.forEach(id => loss.approve(again.id, id));
loss.start(again.id);
same(loss.view().roundId, 2);
same(loss.view().plan.beds, 18);
same(loss.view().water, 42);
const conflict = started(2);
const c1 = command(conflict, "P1", "water", 0);
const c2 = command(conflict, "P2", "water", 0);
const cv = conflict.advance([c2, c1]);
same(cv.spent, 2, "one bed cannot spend twice");
ok(cv.actors.P1.busy && cv.actors.P2.busy === null);
const snap = conflict.view();
throws(() => conflict.advance([
  command(conflict, "P1", "water", 1),
  command(conflict, "P1", "water", 2)
]));
same(conflict.view(), snap, "bad batch no partial tick");
let seed = 123456789;
function pick(max) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed % max;
}
for (let n = 1; n <= 4; n++) {
  for (let script = 0; script < 24; script++) {
    const a = started(n), b = started(n);
    while (a.view().status === "RUNNING") {
      const v = a.view();
      const cmds = v.plan.ids.flatMap(slot => {
        if (pick(4) === 0) return [];
        return [command(a, slot, pick(2) ? "water" : "label",
          pick(v.plan.beds))];
      });
      a.advance(cmds);
      b.advance([...cmds].reverse());
      same(a.view(), b.view(), "callback order invariant");
      invariant(a.view());
    }
    ok(["SUCCESS", "EXPIRED"].includes(a.view().status));
  }
}
console.log(JSON.stringify({ table, checks }, null, 2));

```

Kết quả in ra của chương trình:

```json
{
  "table": [
    { "n": 1, "beds": 8, "water": 18, "ticks": 40, "reserve": 2 },
    { "n": 2, "beds": 14, "water": 32, "ticks": 42, "reserve": 4 },
    { "n": 3, "beds": 18, "water": 42, "ticks": 42, "reserve": 6 },
    { "n": 4, "beds": 20, "water": 48, "ticks": 40, "reserve": 8 }
  ],
  "checks": 36158
}
```

### 10.1. Những gì được kiểm tra

Chương trình chạy cả ba mode cho bốn quy mô; kiểm tra số khay, nước, kết thúc và phần dư. Nó thử nhóm rỗng, quá số người hỗ trợ, trùng slot, mode sai, phiếu cũ, thiếu phiếu, snapshot không sửa được, mất điều khiển, input cũ, tranh khay và batch sai.

Có 96 chuỗi lệnh tổng hợp, tạo bởi bộ sinh xác định trong test: mỗi quy mô 24 chuỗi. Mỗi bước được phát vào hai model với thứ tự mảng callback đảo ngược; snapshot phải giống nhau. Bất biến được kiểm tra sau từng bước.

**36.158 là số lần assertion chạy trong harness này**, gồm nhiều lần kiểm tra lặp trên cùng loại state. Nó không phải số người tham gia thử nghiệm, số kịch bản độc lập hay tỷ lệ bao phủ chứng minh không còn lỗi.

### 10.2. Những gì chưa được kiểm tra

- Không cắm/rút thiết bị thật, không kiểm tra mapping của Unity/Godot.
- Không đo hành vi giữ nút, rearm vật lý, UI hoặc hỗ trợ đọc màn hình.
- Không chạy scene, camera, va chạm, âm thanh hoặc hiệu năng render.
- Không gọi mạng, không lưu tệp, không cấp quyền người dùng hoặc chống giả mạo.
- Không thu thập ý kiến người chơi, thời gian phối hợp hay mức vui/công bằng.
- Không xác minh Mermaid bằng renderer trong engine.

Bảng thời gian là kết quả lịch tổng hợp của model. Tuyệt đối không trình bày nó như dữ liệu playtest thật.

## 11. Từ model sang nguyên mẫu có thể chơi

### 11.1. Ranh giới adapter

Đường đi hợp lý:

1. Input thiết bị ánh xạ tới slot theo chính sách chia sẻ thiết bị đã định.
2. Adapter biến thao tác thành ý định `water/label`, kèm token và sequence lúc đưa vào hàng đợi.
3. Vòng mô phỏng gom tối đa một ý định/slot/tick.
4. Model trả snapshot.
5. UI, animation và âm thanh trình bày snapshot mà không tự sửa nước hoặc tiến độ.

Hai nút khác nhau có thể tạo cùng ý định; chúng không được cùng cộng tài nguyên. Nếu một tick có nhiều ý định cùng slot, adapter cần chọn một theo luật rõ hoặc xếp sang tick sau; không ném nguyên batch trùng vào model rồi mong nó tự đoán.

Trạng thái `connected` phải phản ánh tuyến điều khiển mà nhóm đã chọn. Không coi việc bàn phím vẫn tồn tại là bằng chứng P2 có thể điều khiển, cũng không mặc định mất một tay cầm luôn làm mất toàn bộ slot nếu người đó đã có phương án thay thế phù hợp. Đường fallback phải rõ và không làm ý định cũ sống lại.

### 11.2. Màn hình thỏa thuận

Trước vòng, hiển thị ít nhất:

- ai chơi, ai quan sát, ai chưa sẵn sàng;
- số khay, bể nước chung, thời hạn và công đoạn dùng chung;
- mode được chọn và thay đổi so với đề xuất trước;
- ai đã chấp thuận;
- mất điều khiển sẽ dừng tiến trình, không cấp thêm;
- cách tiếp tục, bỏ vòng tạm thời và quay lại chọn luật.

Không chỉ dùng màu xanh/đỏ. Có thể thêm chữ, biểu tượng kèm nhãn, âm báo tùy chọn và mục tiêu mở lại được. [XAG 109](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity) là nguồn hướng dẫn về độ rõ của mục tiêu; nó không xác nhận giao diện chưa được dựng của bài đã đạt tiêu chuẩn.

Sự chấp thuận cần có ý nghĩa. Đừng tự đánh dấu P2 đồng ý chỉ vì P1 nhấn Start; đừng biến một hành động cần giữ lâu thành đường duy nhất để xác nhận. Dùng nhãn trung tính cho mode, tránh thông điệp khiến ai đó bị xem là gánh nặng.

### 11.3. Hỗ trợ và quy mô là hai trục

Quy mô nhóm trả lời có bao nhiêu slot nhận phần việc. Hỗ trợ trả lời nhóm cần điều kiện nào để tham gia được. Một người có thể muốn hạn rộng hơn, còn bốn người có thể chọn hạn ngắn; không tự suy từ một trục sang trục kia.

Bài giữ mọi mode cùng khay/nước để minh họa thay thời hạn. Sản phẩm có thể thêm lựa chọn không giới hạn thời gian hoặc trợ giúp thao tác. Cần quy tắc terminal khác và test riêng; không gán `Infinity` vào hàm đang dùng miền số nguyên rồi coi như xong.

Nếu cho đổi luật giữa màn để gỡ rào cản, hãy tạm dừng ở trạng thái xác định, công bố phần được giữ và tính lại phần còn lại mà không trừ phần đã đạt. Đây là một thiết kế bổ sung, không phải hành vi ngầm của `makeGame`.

## 12. Đánh giá cân bằng bằng ba lớp bằng chứng

### 12.1. Lớp toán và đơn vị

Tách số tuyệt đối khỏi số chuẩn hóa:

| Người | Khay/nhóm/vòng | Khay/slot/vòng | Nước/nhóm/vòng | Nước/slot/vòng |
|---:|---:|---:|---:|---:|
| 1 | 8 | 8 | 18 | 18 |
| 2 | 14 | 7 | 32 | 16 |
| 3 | 18 | 6 | 42 | 14 |
| 4 | 20 | 5 | 48 | 12 |

Nhóm bốn nhận nhiều nước tổng hơn nhóm một, nhưng ít nước tính trên mỗi slot hơn. Hai nhận xét cùng đúng vì khác mẫu số. Không thể chỉ nhìn “48 lớn hơn 18” để kết luận nhóm bốn được ưu ái.

Nếu báo hệ số theo mốc một người, khay nhóm bốn bằng `20/8 = 2,5 lần`, không phải tăng thêm 250%: mức tăng thêm là `(20−8)/8 = 150%`. Luôn ghi mốc, đơn vị và nói rõ “bằng bao nhiêu lần” hay “tăng bao nhiêu phần trăm”.

Đối chiếu trước:

- tính nguyên, dương và nằm trong miền;
- tổng ngân sách so với tổng chi phí bắt buộc;
- công đoạn tuần tự so với deadline;
- lịch có thể thực hiện theo số người/tác vụ;
- chi phí đi lại, chuyển vai hoặc giao tiếp nào đang bị bỏ qua.

### 12.2. Lớp hệ thống

Với mỗi `n`, thử thành công, hết hạn và ngắt điều khiển ở lúc tưới, chờ nhãn và sát deadline. Kiểm tra UI lấy cùng plan với xét thắng. Thử held input qua pause/reconnect trong bản dựng thay vì chỉ gọi `advance([])`.

Một test mất điều khiển tốt kiểm tra cả hai phía:

- tiến trình, nước và đồng hồ không thay đổi ngoài hợp đồng;
- input cũ, phiếu cũ và quyền điều khiển cũ không được dùng lại.

Dừng đồng hồ đúng mà vẫn cho animation gọi hoàn thành khay là sai. Dừng cả UI khiến người dùng không biết cách tiếp tục cũng sai theo mục tiêu trải nghiệm.

### 12.3. Lớp trải nghiệm, chưa có số liệu trong bài

Một kế hoạch thu thập dữ liệu có thể là so sánh từng quy mô với cùng phiên bản luật và trình bày lại điều kiện cho người thử. Ghi rõ vòng bị ngắt, lần học luật đầu và nhu cầu hỗ trợ được chọn. Chỉ ghi những thông tin cần thiết, với sự đồng ý phù hợp; không suy đặc điểm cá nhân từ số lần bấm.

Các chỉ số nên có mẫu số và bối cảnh:

| Câu hỏi | Chỉ số gợi ý | Điều cần tránh |
|---|---|---|
| Kịp hoàn thành? | Vòng thành công/vòng hợp lệ, tách theo `n` và mode | Trộn vòng thử menu với vòng chơi |
| Nút thắt ở đâu? | Tick bàn bận/tick đang chạy; tick chờ theo nguyên nhân | Coi mọi đứng yên là thiếu đóng góp |
| Có dư thời gian? | Deadline trừ tick hoàn thành, chỉ trên vòng thành công | Gán vòng thua bằng 0 rồi lấy trung bình chung |
| Có quyền tham gia? | Cơ hội nhận việc, đổi vai, phản hồi tự nguyện | Chỉ đếm số khay của mỗi người |
| Luật có rõ? | Nhóm có giải thích đúng thay đổi ở vòng kế tiếp? | Dùng số phiếu đồng ý để suy họ đã hiểu |
| Có rào cản thao tác? | Báo cáo và quan sát có đồng ý, theo bối cảnh | Gắn nhãn “yếu” từ thời gian phản ứng |

Ví dụ, nhóm bốn hoàn thành nhanh hơn chưa chứng minh hệ số sai. Họ có thể quen luật hơn hoặc được xếp sau các lượt luyện tập. Muốn nói thay hệ số gây thay đổi, phải cân nhắc thiết kế so sánh và các yếu tố đó. Không chỉnh tham số từ một tổng trung bình thiếu phân nhóm.

Mục tiêu không nhất thiết là mọi quy mô có tỷ lệ thắng y hệt. Có thể muốn thử thách tương đương, nhiều cơ hội phối hợp hoặc khoảng thời gian vòng gần nhau. Viết mục tiêu trước khi chọn chỉ số, và kết hợp bằng chứng định lượng với phản hồi tự nguyện của nhóm.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm tra |
|---|---|---|
| Cắm tay cầm thứ hai làm mục tiêu tăng ngay | Đếm thiết bị thay slot, làm mục tiêu đổi dù nhóm chưa chấp thuận | Lọc roster đã thỏa thuận trước vòng |
| Người quan sát làm cả nhóm khó hơn | Thiếu vai trò trong predicate, giao thêm phần việc chỉ vì có người quan sát | Test người quan sát không đổi plan |
| Người đọc hướng dẫn bị bỏ khỏi nhóm | Suy tham gia từ input gần đây, loại sai người đang phối hợp hoặc dùng đường thao tác khác | Chỉ đổi thành phần bằng hành động rõ |
| Reconnect làm đầy nước | Cấp bể trong callback, lặp kết nối tạo nước ngoài ngân sách | Cấp một lần lúc `start`; bảo toàn sau reconnect |
| Nhóm bốn chờ lâu dù dư nước | Nút thắt bàn dùng chung, thêm tồn kho không làm tăng năng lực công đoạn | Đo thời gian chờ; thử thiết kế công đoạn |
| Mode đổi trên UI nhưng luật không đổi | Có nhiều bản cấu hình, UI và xét thắng dùng hai hợp đồng khác nhau | UI và model cùng dùng plan có phiên bản |
| P1 nhấn nhiều lần làm đủ phiếu | Dùng bộ đếm thay tập ID, một slot có thể giả đủ phiếu của nhóm | Chấp thuận theo slot và ticket cụ thể |
| Roster mới dùng được phiếu cũ | Không ràng revision, chấp thuận cũ bị áp cho nhóm chưa được hỏi | Vô hiệu proposal khi roster đổi |
| Hai người cùng trả tiền cho một khay | Tiêu nước trước kiểm tra quyền nhận, hai request có thể trừ cho cùng một khay | Gán chủ khay và tiêu trong cùng bước model |
| Batch sai vẫn chạy nửa tick | Validate xen kẽ mutation, lỗi cuối batch để lại tiến trình hoặc tick đã đổi | Validate cả batch trước khi commit |
| Cứ slot nhỏ thắng tranh chấp | Phụ thuộc thứ tự callback cố định, tranh chấp lệch về tuyến được gọi trước | Luật thứ tự rõ; kiểm tra starvation riêng |
| Nối lại kích hoạt input cũ | Đóng token lúc dequeue, ý định cũ được gắn ngữ cảnh mới | Token lúc enqueue; xóa held/queue ở adapter |
| Pause không trừ giờ nhưng khay vẫn xong | Subsystem dùng đồng hồ khác, khay tiến khi cả nhóm đang chờ nối lại | Tách presentation và tiến trình có thẩm quyền |
| Nhãn cuối đúng hạn vẫn thua | Xét hết hạn trước hoàn thành, bác nhãn cuối vốn hợp lệ đúng deadline | Khóa thứ tự terminal và test biên |
| “Dễ” chỉ là nút nhỏ hơn/nhanh hơn | Nhầm độ khó với rào cản, lựa chọn mang tên dễ lại làm khó thao tác | Tách các tùy chọn hỗ trợ, kiểm tra khả năng sử dụng |
| Test xanh được báo là “công bằng” | Nhầm bất biến với trải nghiệm, kết luận vượt dữ liệu thực sự đã kiểm tra | Báo đúng phạm vi; cần playtest có bối cảnh |

Luân phiên thứ tự chỉ làm chính sách tranh chấp dễ kiểm tra hơn. Nó không đảm bảo mỗi người được số việc ngang nhau nếu họ gửi yêu cầu ở thời điểm khác hoặc luôn tranh cùng một việc. Thiết kế hàng đợi, đặt chỗ có thời hạn hoặc chia vai tự nguyện cần tiêu chí khác và tránh ép một vai lên người không đồng ý.

## Bài thực hành

Mỗi bài sau bắt đầu từ dữ kiện riêng. Không nối state của bài trước sang bài sau. Có thể dùng chương trình ở trên để đối chiếu, nhưng hãy dự đoán trước khi chạy.

### Bài 1. Ai được tính?

Roster có bốn slot:

| Slot | connected | ready | spectator |
|---|---|---|---|
| P1 | true | true | false |
| P2 | true | false | false |
| P3 | false | true | false |
| S1 | true | true | true |

Chọn `standard`. Tính `n`, khay, nước, thời gian lịch hai pha và dư so với hạn. P2 có được gửi lệnh gameplay của vòng này không?

<details>
<summary>Đáp án và cách tính bài 1</summary>

Chỉ P1 thỏa cả ba điều kiện nên `n=1`. Plan có `B=8`, `W0=2×8+2×1=18`, `T=4×ceil(8/1)+8=40`, dư `48−40=8 tick`.

P2 chưa sẵn sàng nên không có actor trong plan này. Lệnh mang slot P2 bị kiểm tra shape/actor từ chối, không phải một người giúp thêm miễn phí trong vòng một người. Muốn P2 chơi cần vòng mới hoặc một chính sách chuyển tiếp được thiết kế riêng.

</details>

### Bài 2. Nước hay bàn nhãn?

Một biến thể giao `8n` khay, vẫn tưới bốn tick/khay, một bàn nhãn một tick/khay và hạn 48. Xét bốn người.

1. Lịch tưới hết rồi nhãn hết mất bao lâu?
2. Bảng bài học mất bao lâu với cùng lịch?
3. Nhân đôi bể nước có rút ngắn công đoạn nhãn trong model không?
4. Kết quả lịch biến thể quá hạn có đủ chứng minh mọi lịch biến thể bất khả thi không?

<details>
<summary>Đáp án và lập luận bài 2</summary>

Biến thể có `B=32`; tưới theo tám đợt, tốn `4×8=32` tick; nhãn tốn 32. Tổng `64`.

Bảng bài học có `B=20`; tưới năm đợt, tốn 20; nhãn 20; tổng `40`.

Nước không thay tốc độ hoặc số bàn nên nhân đôi nó không rút ngắn công đoạn nhãn. Bể nhiều hơn chỉ giải quyết thiếu nước nếu có.

`64>48` chỉ bác bỏ lịch hai pha cụ thể. Chồng lấp có thể cho kết quả khác; chưa có chứng minh mọi lịch cần hơn 48. Riêng cận nhãn tuần tự là 32; hạn nhỏ hơn 32 chắc chắn không thể đáp ứng theo giả định. Không đảo một cận dưới thành lịch khả thi.

</details>

### Bài 3. Pause và token cũ

Bắt đầu vòng ba người `standard`. Giữ token P1 tại tick 0. Gửi P1 lệnh mới `water` cho khay 0, sequence 1, rồi chạy một `advance`.

P2 mất điều khiển. Gọi `advance([])` 20 lần, P2 nối lại, rồi chủ động `resume`. Gửi P1 lệnh tưới khay 1, sequence 2 nhưng mang **token lưu từ tick 0**, rồi `advance` một lần.

Hãy xác định tick, nước, nước đã dùng, tiến trình tưới P1, sequence cuối của P1 và số khay trong plan cuối tình huống.

<details>
<summary>Đáp án và truy vết bài 3</summary>

Vòng ba người bắt đầu với 18 khay, 42 nước. Lần advance đầu nhận tưới khay 0: tiêu hai nước, việc bốn tick giảm còn ba; `tick=1`, nước 40, đã dùng 2, sequence P1 bằng 1.

20 lần advance khi PAUSED không làm việc tiến hoặc tick tăng. Reconnect không tự resume và không hoàn nước.

Sau resume, epoch khác token tick 0. Request sequence 2 bị bỏ qua ở lớp token, không tiêu sequence và không bắt đầu khay 1. Tuy vậy đây là một tick RUNNING hợp lệ nên việc cũ tiến thêm một tick.

Kết quả: `tick=2`, nước `40`, đã dùng `2`, P1 còn `2 tick` tưới khay 0, `lastSeq=1`; khay 1 vẫn khô; plan vẫn 18 khay/ba người. Mất rồi nối lại không đổi khối lượng.

</details>

### Bài 4. Phiếu đồng ý cũ

Lobby hai người tạo đề xuất standard. P1 đồng ý. Chưa bắt đầu, roster được thay bằng ba người đều hợp lệ.

Gọi bắt đầu với ticket cũ; sau đó tạo đề xuất calm cho roster mới. Tính khay, nước và hạn của đề xuất mới. Cần ai chấp thuận? P1 nhấn đồng ý ba lần có đủ không? Lần bắt đầu bị từ chối trước đó đã tiêu nước chưa?

<details>
<summary>Đáp án và cách xử lý bài 4</summary>

`setRoster` làm proposal cũ hết hiệu lực; `start` với ticket cũ bị từ chối. Không có round được tạo nên chưa cấp hoặc tiêu bể gameplay nào cho ticket đó.

Đề xuất mới có `n=3`, `B=18`, `W0=42`, hạn calm `64 tick`. Cần cả P1, P2, P3 chấp thuận **ticket mới**. Tập phiếu chỉ lưu P1 một lần dù P1 nhấn ba lần; không thay P2/P3 và không kế thừa phiếu cho cấu hình cũ.

</details>

### Bài 5. Đúng deadline

Hai vòng độc lập, mỗi vòng hai người standard. Đều dùng đúng `twoPhaseRun`:

- Vòng A chờ không làm gì sáu tick rồi thực hiện lịch.
- Vòng B chờ bảy tick rồi thực hiện lịch.

Tìm status, tick kết thúc, khay done và nước còn. Có được chạy thêm một tick để hoàn thành vòng B không?

<details>
<summary>Đáp án và giải thích biên bài 5</summary>

Lịch hai người cần 42 tick, có 14 khay và bể 32.

A: `6+42=48`. Nhãn cuối hoàn tất đúng deadline; vì model xét xong trước hết hạn nên `SUCCESS`, tick 48, 14 khay done, nước còn `32−28=4`.

B: `7+42=49` là mốc lịch muốn đạt, nhưng vòng kết thúc ngay tick 48. Sau 28 tick tưới, còn thời gian cho 13 nhãn: `EXPIRED`, tick 48, 13 khay done, một khay wet, nước còn 4.

Không được advance tiếp sau terminal; model ném lỗi. Thay UI cho chạy thêm mà không đổi hợp đồng và test sẽ làm kết quả lệch.

</details>

### Bài 6. Tranh khay và batch hỏng

Bắt đầu vòng hai người standard, tick 0. P1 và P2 cùng gửi `water` khay 0, sequence 1, token mới. Mảng callback đặt P2 trước P1.

1. Sau advance, ai nhận việc, nước/tick/sequence thế nào?
2. Lượt sau gửi một batch có **hai lệnh cùng P1**. State có đổi không?
3. Sau đó chỉ gửi P2 `water` khay 1 với sequence 2. State nước, tick và việc đang làm ra sao?

<details>
<summary>Đáp án và phân biệt hai loại từ chối bài 6</summary>

Tại tick 0, thứ tự ưu tiên là P1 rồi P2, bất kể thứ tự mảng. P1 nhận khay 0, P2 không nhận. Cả hai request mới đều tiêu sequence 1; chỉ một request tiêu nước.

Sau bước 1: tick 1, nước `30`, đã dùng 2; P1 tưới còn ba tick; P2 rảnh; cả hai `lastSeq=1`.

Batch ở bước 2 có slot trùng nên sai cấu trúc toàn batch. Nó bị từ chối trước mutation: state giữ nguyên cả tick, nước và sequence. Đây khác với request gameplay hợp lệ bị tranh khay.

Bước 3: P2 sequence 2 là đúng, khay 1 khô nên nhận việc. Sau advance: tick 2, nước `28`, đã dùng 4; P1 còn hai tick, P2 còn ba tick. `lastSeq` của P2 bằng 2.

</details>

## Câu hỏi tự kiểm tra

1. Ba thiết bị có chắc là ba người không?
2. Một slot không tạo input vài giây có nên bị bỏ khỏi `n`?
3. Cận dưới thời gian khác một lịch chạy được ở điểm nào?
4. Vì sao reconnect không cấp lại nước?
5. Roster thay đổi nhưng số người vẫn bằng nhau có thể dùng phiếu cũ không?
6. Request mới tranh khay và request token cũ có cùng tiêu sequence không?
7. Bốn người có bắt buộc chọn hạn ngắn hơn một người không?
8. Test mô hình thành công có chứng minh chia việc công bằng ngoài bản dựng không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Thiết bị, slot và người hợp lệ là các khái niệm riêng.
2. Không. Người đó có thể đang quan sát, đọc, phối hợp hoặc dùng đường input khác; cần hành động tham gia/rời rõ ràng.
3. Cận dưới loại trừ thời gian quá ngắn; lịch chạy được chứng minh tồn tại cách hoàn thành trong giả định.
4. Bể thuộc hợp đồng vòng, không thuộc sự kiện kết nối. Cấp lại phá bảo toàn và tạo lặp tài nguyên.
5. Không trong model. P1/P2 khác P1/P3 dù cùng `n=2`; đề xuất phải khớp roster revision.
6. Không. Request mới đúng token/sequence tiêu sequence dù gameplay từ chối; token cũ không tiêu.
7. Không. Quy mô và nhu cầu/chọn lựa thử thách là hai trục riêng.
8. Không. Chưa có dữ liệu người thật, thao tác, không gian hoặc bản dựng; số assertion không thay thế các bằng chứng đó.

</details>

## Checklist nghiệm thu

- [ ] Có định nghĩa slot hợp lệ; không đếm thẳng số thiết bị hoặc input gần đây.
- [ ] Miền người chơi, trường hợp rỗng và quá miền đều có hành vi rõ.
- [ ] Mỗi đại lượng có đơn vị, mốc chuẩn và quy tắc tăng riêng.
- [ ] Năng lực chia song song và công đoạn dùng chung được phân biệt.
- [ ] Có ít nhất một lịch khả thi trong model cho mỗi quy mô hỗ trợ.
- [ ] Ngân sách cấp một lần/vòng; tiêu, giữ và terminal cùng một nguồn state.
- [ ] Người quan sát và mất kết nối không vô tình đổi hợp đồng giữa vòng.
- [ ] Đề xuất/phiếu có phiên bản; đổi roster làm đề xuất cũ hết hiệu lực.
- [ ] Luật hòa, tranh chấp, sequence và batch sai được mô tả, thử được.
- [ ] Pause giữ tiến trình; tiếp tục không chạy bù hoặc nhận input cũ.
- [ ] Có đường trình bày mục tiêu, đổi lựa chọn và hỗ trợ không mang tính ép buộc.
- [ ] Báo cáo tách bằng chứng toán, mô phỏng, tích hợp và trải nghiệm thật.

**Điểm chốt:** cân bằng theo số người không phải nhân tất cả theo `n`. Hãy chọn đơn vị đúng, mô hình hóa phần chia được và phần dùng chung, khóa một hợp đồng rõ cho từng vòng, rồi dùng đúng loại bằng chứng để điều chỉnh.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ việc tích hợp và thiết kế khả năng tiếp cận; công thức, thuật toán và test vườn trong bài là nội dung minh họa riêng, không phải trích từ engine hay tiêu chuẩn.

1. [Unity Input System 1.14: PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInputManager.html). Cơ chế tham gia/rời và quản lý nhiều PlayerInput; cần bổ sung luật roster của game.
2. [Unity Input System 1.14: PlayerInput API](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/api/UnityEngine.InputSystem.PlayerInput.html). Điểm tích hợp thông báo mất/nhận lại thiết bị theo cấu hình.
3. [Godot 4.5: Input](https://docs.godotengine.org/en/4.5/classes/class_input.html). Tín hiệu kết nối joypad và API input; không thay chính sách xác định thành viên vòng.
4. [Xbox Accessibility Guideline 107: Input](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-107-input). Nguồn về lựa chọn và phương thức thao tác thay thế.
5. [Xbox Accessibility Guideline 108: Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options). Nguồn về lựa chọn độ khó và hỗ trợ chi tiết, cần thích ứng với sản phẩm.
6. [Xbox Accessibility Guideline 109: Objective clarity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-109-objective-clarity). Nguồn về mục tiêu và thông tin tiến trình có thể hiểu, xem lại.
7. [Unity 6000.0: Time.timeScale](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale). Nguồn về scale thời gian; phải kiểm tra subsystem nào dùng thời gian mô phỏng hoặc unscaled time.

Phiên bản trang Unity/Godot được ghi trong liên kết để biết phạm vi API đang tham khảo. Khi dùng phiên bản khác, đối chiếu tài liệu của bản dựng thay vì giả định callback và tùy chọn giống hệt.
