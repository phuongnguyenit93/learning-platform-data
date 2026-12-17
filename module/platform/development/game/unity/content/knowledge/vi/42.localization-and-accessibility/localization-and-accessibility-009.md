# Kiểm thử hành trình chơi với các thiết lập tiếp cận khác nhau trong Unity

> **Chương:** Bản địa hóa và tiếp cận  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity với scene, GameObject, prefab, hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài tập trung vào **kiểm thử hành trình end-to-end**, không chỉ triển khai một nút đổi ngôn ngữ hoặc một thanh kéo cỡ chữ.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Thiết kế một **hành trình chơi đại diện** từ lần mở game đầu tiên đến checkpoint, chuyển scene, tạm dừng, kết thúc và chơi lại; xác định các điểm phải hoạt động với nhiều nhu cầu tiếp cận.
2. Phân biệt **cài đặt**, **kết quả có thể quan sát** và **tiêu chí nghiệm thu**, thay vì kết luận “có tùy chọn” là “dùng được”.
3. Xây ma trận kiểm thử cho **ngôn ngữ, phụ đề, mô tả âm thanh, kích thước chữ, tương phản, tín hiệu không chỉ dựa vào màu, giảm chuyển động, cấu hình điều khiển và trợ năng nhập liệu**.
4. Chọn tổ hợp kiểm thử theo **rủi ro và pairwise**, song vẫn giữ những hành trình bắt buộc; không thử mọi tổ hợp theo cách thiếu trọng tâm.
5. Áp dụng cấu hình tiếp cận xuyên **UI, gameplay, cutscene, prefab và các scene**, có persist và rollback khi thử đổi ngay lúc chơi.
6. Viết C# minh họa cho **nguồn cài đặt duy nhất** và một **subtitle presenter** có thể thay đổi cỡ chữ/caption trong runtime.
7. Báo lỗi với bước tái hiện, cấu hình, kỳ vọng và bằng chứng; đánh giá trên **PC và Android** và, khi có thể, cùng người chơi có nhu cầu tiếp cận thực tế.

## 1. Hành trình chơi mới là đơn vị kiểm thử

Một game Unity có thể có checkbox **Subtitles**, slider **Text Size** và nút **Reduced Motion** trông đúng trong menu Settings. Nhưng khi bắt đầu tutorial, chữ bị cắt; khi nhân vật lấy vật phẩm, popup chỉ báo bằng **màu đỏ/xanh**; sau khi chuyển scene, cỡ chữ trở về mặc định; đến đoạn cutscene, camera vẫn lắc dù người chơi đã bật giảm chuyển động.

Đó là lý do cần kiểm **toàn bộ hành trình**: không chỉ mỗi tính năng riêng mà còn **sự liên tục của cài đặt và khả năng hoàn thành nhiệm vụ** qua các trạng thái game.

**Hành trình chuẩn cho bài này:**

```text
Khởi động lần đầu
      |
Chọn ngôn ngữ và cấu hình tiếp cận
      |
Main Menu / Hướng dẫn thao tác
      |
Scene A: di chuyển -> mở cửa -> nhận vật phẩm
      |
Gặp nguy hiểm: nhận biết cảnh báo -> né/tương tác
      |
Đoạn hội thoại / cutscene / phụ đề
      |
Checkpoint -> Save -> Pause / đổi Settings
      |
Load Scene B -> tiếp tục bằng input scheme mới
      |
Hoàn thành nhiệm vụ -> màn kết quả
      |
Quit / mở lại -> Continue từ checkpoint
```

**Câu hỏi kiểm thử cốt lõi:** người chơi có **biết phải làm gì**, **thực hiện được**, **nhận ra kết quả**, và **tiếp tục được** trong cấu hình đã chọn không? Một tùy chọn chỉ có ý nghĩa khi ảnh hưởng **mọi nơi nó phải ảnh hưởng**.

### 1.1. Ba loại yêu cầu không nên trộn

| Loại | Ví dụ | Tiêu chí kiểm |
| --- | --- | --- |
| **Chức năng cài đặt** | Chọn `Text Size = 150%`, bật phụ đề. | Giá trị lưu đúng, UI phản hồi, có thể đổi lại. |
| **Khả năng sử dụng khi chơi** | Đọc hướng dẫn, nhận biết boss charge, bấm tương tác. | Người chơi hoàn thành mục tiêu, không mất thông tin vì tùy chọn. |
| **Tính bền qua vòng đời** | Pause/Continue, load scene, khởi động lại, đổi thiết bị nhập. | Cài đặt không bị reset hay áp sai đối tượng. |

**Lỗi thường bị bỏ sót:** game có phụ đề cho lời thoại nhưng **không có caption cho tiếng còi báo động** vốn là tín hiệu duy nhất trước khi cửa đóng. Đó không phải chỉ là lỗi “audio”: nó làm người không nghe được tín hiệu **không có đủ thông tin để hành động**.

### 1.2. Kiểm thử nhằm loại bỏ rào cản, không chấm điểm con người

Không dùng một “persona khiếm thính/khiếm thị” tưởng tượng để kết luận mọi người trong nhóm có trải nghiệm giống nhau. Người chơi có nhu cầu rất đa dạng; tùy chọn cho họ khả năng **cá nhân hóa**, không ép mọi người theo một preset dựa trên nhãn khuyết tật.

Nhóm nên kết hợp **kiểm tra kỹ thuật**, đánh giá thực tế bằng thiết bị/phương pháp đầu vào khác nhau, và khi có điều kiện là **nghiên cứu sử dụng có đồng ý** cùng người chơi có nhu cầu tiếp cận. Kính mờ, tắt âm hay chỉ điều khiển bằng một tay trong phòng QA là các phép thử tình huống hữu ích, **không thay thế phản hồi thực của người dùng**.

## 2. Xác định các chiều cài đặt cần phủ

### 2.1. Tập chiều kiểm thử đề xuất

| Chiều | Các trạng thái mẫu | Điểm rủi ro trong hành trình |
| --- | --- | --- |
| **Ngôn ngữ** | vi, en, de; thêm ngôn ngữ RTL/complex script nếu sản phẩm hỗ trợ. | Text expansion, xuống dòng, font fallback, tên nút và thứ tự câu. |
| **Kích thước chữ** | 100%, 150%, 200% (*mức bài tập, không phải chuẩn cho mọi game*). | Menu/tooltip/subtitle tràn, nút bị đè, text không cuộn. |
| **Phụ đề lời nói** | Bật/tắt, speaker labels khi cần. | Hội thoại, cutscene, tutorial voice, đổi ngôn ngữ giữa câu. |
| **Caption âm không lời** | Bật/tắt riêng hoặc gộp theo product policy. | Còi báo nguy, tiếng bước chân/sóng/rung không có tín hiệu hình. |
| **Tương phản** | Chế độ bình thường / tương phản tăng. | HUD trên nền sáng/tối, highlight/focus, outline mục tiêu. |
| **Tín hiệu không chỉ dựa màu** | Bật shape/icon/label; game nên có baseline rõ ràng. | Tín hiệu “đỏ = sai, xanh = đúng” không có hình/biểu tượng. |
| **Giảm chuyển động** | Camera shake, head bob, zoom/FOV, parallax và hiệu ứng màn hình. | Say chuyển động/khó đọc mục tiêu, cutscene không tôn trọng thiết lập. |
| **Điều khiển** | Keyboard/mouse, gamepad, touch; rebinding, inversion. | Gợi ý phím sai, dead end khi đổi thiết bị, mất thao tác Back/Confirm. |
| **Tương tác giữ/nhấn** | Hold, toggle, auto-hold theo thiết kế. | Thao tác kéo/giữ lâu, double tap, QTE, nhấn liên tục. |
| **Âm lượng kênh** | Music/SFX/Dialogue độc lập nếu game hỗ trợ. | SFX nhỏ kéo theo bỏ sót cue gameplay; captions vẫn cần hoạt động. |
| **Nhịp chơi** | Bỏ/đổi QTE, thêm thời gian, assist nếu có. | Deadline quá ngắn dù người chơi chọn chế độ dễ tiếp cận. |

Không mặc định trò chơi phải hỗ trợ **mọi** chiều trên. Hãy nêu **phạm vi hỗ trợ thật**, bỏ những chiều không áp dụng với lý do rõ, và lập test cho **mọi cài đặt đã công bố**. “Có reduced motion” phải đi kèm danh sách hiệu ứng được giảm và những ngoại lệ hợp lý; không hứa “không có bất kỳ chuyển động nào”.

### 2.2. Localization tương tác với accessibility

Ví dụ ở 100% cỡ chữ, nút tiếng Anh `Continue` dài vừa đủ. Khi đổi sang tiếng Đức và tăng chữ 200%, nút đó có thể dài quá một hàng. Một string nhiều dấu tiếng Việt có thể bị **thiếu glyph**, còn tiếng Nhật có thể dùng font fallback với độ rộng dòng khác. Với ngôn ngữ viết từ phải sang trái, nếu sản phẩm hỗ trợ, phải kiểm **directionality, punctuation, số, focus order và layout mirroring** theo giải pháp rendering thực tế; **Unity không tự bảo đảm đầy đủ RTL** cho mọi UI/TextMeshPro/version.

**Không kiểm accessibility chỉ ở tiếng Anh.** Chọn tổ hợp ngôn ngữ × cỡ chữ ở những màn hình nhiều rủi ro: onboarding, trang Settings, subtitle và màn lỗi mạng.

### 2.3. Thiết lập không chỉ là giá trị lưu

Một mục **Text Scale = 200%** cần:

1. Có control điều chỉnh được bằng keyboard/gamepad/touch.
2. Thay đổi hiển thị trong **màn đang mở**.
3. Không cắt text ở container, tooltip hoặc world-space UI.
4. Không làm biến mất nút Confirm/Cancel.
5. Duy trì trong scene mới và sau Continue từ save.
6. Có cách **khôi phục mặc định**, kể cả khi bản thân Settings bị lỗi layout.

Nếu bước 1 và 2 đạt nhưng bước 4 hỏng, không thể kết luận tùy chọn “pass” chỉ vì giá trị được serialize đúng.

## 3. Xây hợp đồng nghiệm thu trước khi chạy test

### 3.1. Từ tính năng sang tiêu chí quan sát

| Tính năng | Hợp đồng kỳ vọng | Điều kiện fail cụ thể |
| --- | --- | --- |
| Phụ đề | Mọi lời thoại thiết yếu đều có chữ đúng ngôn ngữ, đúng người nói/thứ tự và đủ thời gian đọc theo UX test. | Tutorial chỉ giải thích qua giọng đọc; người bật phụ đề vẫn không thấy. |
| Caption phi thoại | Âm thanh có ý nghĩa gameplay có cue bằng chữ/icon hoặc visual tương đương. | Báo động chỉ bằng âm, không có dấu hiệu nào khi tắt SFX. |
| High contrast | Cảnh báo, text/focus/reticle phân biệt được trên nền sáng và tối. | Focus indicator mất trên nền sương trắng hoặc màn đêm. |
| Tín hiệu màu | Trạng thái đúng/sai, đội, yếu/khỏe không chỉ truyền bằng màu. | Cả hai mục tiêu chỉ khác đỏ/xanh nhưng cùng hình và không label. |
| Text scale | Chữ lớn hơn, không cắt nội dung quan trọng, điều hướng được. | Nút Continue nằm ngoài safe area, không bấm được. |
| Reduced motion | Những chuyển động gây khó chịu đã công bố được giảm/tắt ở gameplay và cutscene. | Camera shake của boss vẫn chạy khi setting bật. |
| Remap input | Hành động bắt buộc có mapping hợp lệ và UI prompt cập nhật. | Remap Interact nhưng popup vẫn hiển thị phím cũ, không có đường Back. |
| Hold/toggle | Thao tác giữ lâu có đường thay thế tương đương khi bật toggle. | Player bị kẹt đang “giữ vật” sau đổi scene hoặc mất focus. |
| Persistence | Thiết lập được giữ qua pause, scene, checkpoint, restart như cam kết. | Màn hình kết quả quay về subtitle off dù đã lưu on. |

Các giá trị như **thời lượng subtitle, mức tương phản, cỡ chữ tối thiểu** cần có yêu cầu sản phẩm và test người dùng; không phát minh một con số rồi khẳng định đó là tiêu chuẩn bắt buộc cho mọi game Unity. Nếu dự án áp dụng WCAG hoặc yêu cầu của nền tảng phát hành, hãy **map từng tiêu chí có liên quan** và kiểm phiên bản tiêu chuẩn, không chỉ gắn nhãn “WCAG compliant” cho toàn game dựa vào một screenshot.

### 3.2. Mức độ ưu tiên lỗi

| Mức | Minh họa | Hành động |
| --- | --- | --- |
| **Blocker/P0** | Không thể hoàn thành tutorial vì nút tương tác không thể truy cập; cảnh báo nguy hiểm chỉ qua âm không có phương án thay thế đã hứa. | Chặn phát hành/hành trình tương ứng; sửa và chạy lại end-to-end. |
| **High/P1** | Text scale 200% cắt lựa chọn cốt truyện hoặc xác nhận giao dịch; gamepad không thể đóng menu. | Ưu tiên sửa trước release theo phạm vi người dùng bị ảnh hưởng. |
| **Medium/P2** | Phụ đề sai label nhân vật không đổi ý nghĩa câu, popup hơi chồng mép nhưng vẫn đọc được. | Sửa theo lịch, xác minh trên các locale/layout liên quan. |
| **Low/P3** | Khoảng cách trang trí trong một bảng không thống nhất nhưng không ảnh hưởng điều hướng/đọc. | Theo dõi và cải thiện UI polish. |

Mức ưu tiên cần dựa trên **mức ảnh hưởng tới khả năng hoàn thành và nguy cơ an toàn**, không tự hạ vì “chỉ xảy ra với một nhóm setting ít người dùng”.

## 4. Thiết kế hành trình thử nghiệm có checkpoint

### 4.1. Mô hình ca kiểm end-to-end

**Hành trình A — Khởi động và hướng dẫn:** vào game lần đầu, lựa chọn locale và cỡ chữ, tìm Settings bằng controller/touch, bắt đầu tutorial. Kiểm UI focus, hướng dẫn input đúng thiết bị, chữ và mô tả âm thanh.

**Hành trình B — Tương tác và nguy hiểm:** lấy chìa khóa, mở cửa, né một đòn có cảnh báo hình/âm, nhặt vật phẩm, đọc thông báo kết quả. Kiểm có thể hoàn thành bằng chế độ hold/toggle, không phụ thuộc màu/âm duy nhất.

**Hành trình C — Hội thoại/cutscene:** đến cảnh thoại, bật captions/non-speech captions, tắt nhạc/SFX, thay ngôn ngữ và bật reduced motion. Kiểm tên người nói, text clipping, subtitle timing, camera shake và skip control.

**Hành trình D — Lưu và chuyển scene:** lưu checkpoint, pause, đổi locale/text scale/input mapping, vào scene mới rồi trở lại. Kiểm các UI prefab mới được tạo vẫn dùng settings đã chọn.

**Hành trình E — Khởi động lại và Continue:** thoát ứng dụng đúng cách, mở lại, Continue, thử load khi controller/gamepad đang ngắt. Kiểm settings vẫn còn và Save Game **không ghi đè tùy chọn cá nhân** bằng cấu hình của checkpoint cũ.

### 4.2. Tại mỗi checkpoint ghi những gì?

| Giai đoạn | Tình trạng cần ghi | Bằng chứng |
| --- | --- | --- |
| Start/Menu | Locale, input device, settings hiện tại, control focus. | Screenshot + cấu hình build/device. |
| Tutorial | Người chơi đọc đủ chỉ dẫn và kích hoạt đúng action. | Video/ngắn clip, action log không chứa dữ liệu riêng tư. |
| Combat/Cue | Cue hình/âm/caption xuất hiện đúng lúc, đúng vị trí. | Video với mốc tình huống và expected timing. |
| Cutscene | Speaker label/subtitle và camera motion theo settings. | So video hai cấu hình trong cùng cutscene. |
| Scene transition | UI prefab, subtitles, icons được áp lại từ state owner. | State snapshot trước/sau chuyển scene. |
| Restart/Continue | Settings persist, resume không reset input/scale. | Bản ghi giá trị trước/khởi động lại và screenshot. |

**Ghi bước thao tác có thể tái hiện**, không chỉ “trông hơi khó nhìn”. Ví dụ: “Android 1080×2400, ngôn ngữ de, text scale 200%, Gamepad focus ở nút Continue, mở Pause > Settings, nút Apply nằm ngoài safe area khi chuyển Landscape” cung cấp thông tin hữu ích cho người sửa lỗi.

### 4.3. Đừng xem việc “hoàn thành level” là thước đo duy nhất

Một người chơi có thể vượt qua level nhờ **thử sai nhiều lần** dù cảnh báo không hiển thị. Bài test cần quan sát:

- Họ có nhận biết cảnh báo và hiểu phải hành động nào không?
- Thao tác đó có thể thực hiện bằng thiết lập nhập liệu đã chọn không?
- Có thể đọc kết quả, chọn tiếp hoặc rút lui không?
- Có phải ghi nhớ thông tin vừa nghe vì không có chữ/caption không?
- Sau đổi cảnh, lỗi có lặp lại không và người chơi có thể tự khôi phục cấu hình không?

Một hành trình “pass” cần cả **đạt mục tiêu** và **không gặp rào cản đã được xác định là không chấp nhận được**.

## 5. Ma trận cấu hình: đầy đủ về rủi ro, không bùng nổ tổ hợp

Giả sử trò chơi hỗ trợ:

| Chiều | Số lựa chọn |
| --- | ---: |
| Ngôn ngữ `vi/en/de` | 3 |
| Text scale `100/150/200%` | 3 |
| Subtitles `On/Off` | 2 |
| High Contrast `On/Off` | 2 |
| Reduced Motion `On/Off` | 2 |
| Input scheme `keyboard/gamepad/touch` | 3 |
| Thiết bị thử `PC/Android` | 2 |

Nếu thử **mọi tổ hợp**, ta có:

\[
N=3\times3\times2\times2\times2\times3\times2
=432\text{ cấu hình}.
\]

Đây mới là **số cấu hình**, chưa nhân các cảnh, checkpoint, cách restart, loại mạng và trạng thái input. Vì vậy không nên giao cho QA “chạy hết 432 cấu hình” mà không có ưu tiên.

### 5.1. Ba lớp bao phủ bổ sung cho nhau

1. **Smoke tests độc lập cho từng setting:** chọn cấu hình baseline, lần lượt bật/tắt từng tùy chọn, kiểm setting thực sự áp dụng và có cách khôi phục.
2. **Các tổ hợp bắt buộc theo rủi ro:** chọn các giao điểm được dự đoán có thể làm hành trình không hoàn thành, chẳng hạn `de + 200% text + gamepad`, `audio muted + captions off` để kiểm chính sách cue, và `reduced motion on + boss cutscene`.
3. **Pairwise/covering array:** chọn bộ cấu hình sao cho **mỗi cặp giá trị của hai chiều** được xuất hiện ít nhất một lần khi tập điều kiện cho phép. Đây là cách giảm số tổ hợp cần thử, **không bảo đảm phát hiện lỗi cần ba/bốn chiều cùng lúc**.

Không tự bịa rằng một bộ gồm “12 cases” chắc chắn bao phủ pairwise nếu chưa tính bằng công cụ hoặc kiểm bảng bao phủ. Mục tiêu của phương pháp là **tạo và xác nhận coverage**, không chọn một con số đẹp rồi tuyên bố đủ.

### 5.2. Những tổ hợp phải có dù pairwise đã bao phủ

| Mã | Tổ hợp | Lý do |
| --- | --- | --- |
| **R01** | `de + 200% text + gamepad` tại Settings/Pause. | Chuỗi dài, navigation focus, nút Apply bị tràn. |
| **R02** | `vi + 200% text + touch` trên màn Android nhỏ nhất hỗ trợ. | Dấu tiếng Việt, keyboard/cảm ứng, safe area. |
| **R03** | Subtitles Off + SFX muted + **non-speech cue còn được phép**. | Cảnh báo nguy hiểm không được chỉ tồn tại dưới dạng âm. |
| **R04** | Reduced Motion On + boss attack + cutscene. | Game code có thể gọi camera shake riêng ngoài setting owner. |
| **R05** | High Contrast On + cảnh nền sáng/tối + UI focus. | Màu nền thay đổi làm mất dấu focus/reticle. |
| **R06** | Gamepad remapped + load Scene B + pause/resume. | Action mappings và prompt có thể reset sau scene load. |
| **R07** | Toggle Interaction On + grab object + đổi device/focus loss. | Trạng thái đang giữ bị kẹt hoặc thả vật bất ngờ. |
| **R08** | Đổi locale ngay khi một dòng phụ đề đang hiển thị. | Subtitle có thể giữ chuỗi cũ, sai font/cắt dòng. |
| **R09** | Tăng Text Size từ Settings trong scene game, rồi restart ứng dụng. | Runtime update và persist độc lập, dễ chỉ đạt một trong hai. |
| **R10** | Tắt music/giảm SFX nhưng giữ dialogue captions và kết quả quest. | Cue/feedback không phụ thuộc một kênh âm thanh. |

**R03 cần hiểu đúng:** nếu sản phẩm có **phụ đề lời nói** và **caption âm thanh khác nhau**, việc tắt một loại không nhất thiết tắt loại kia. Nếu người chơi chủ động tắt cả caption lẫn âm, game vẫn nên có **tín hiệu gameplay thiết yếu bằng hình hoặc cơ chế thay thế**, không ép người chơi phải mở âm để hoàn thành.

### 5.3. Ràng buộc cấu hình không hợp lệ

Không phải mọi tổ hợp `input scheme × device` đều có thể thử: Android không phải lúc nào có bàn phím vật lý; PC không phải lúc nào có touch. Hãy đánh dấu **N/A vì không hỗ trợ**, không ghi Fail. Nhưng nếu game **công bố** hỗ trợ gamepad trên Android thì tổ hợp đó là phạm vi bắt buộc, không thể tự gạch bỏ vì phòng QA thiếu tay cầm.

**Bộ kiểm thử tốt có ba danh sách rõ:** trường hợp được hỗ trợ, trường hợp không được hỗ trợ, và trường hợp **chưa có thiết bị/phương tiện để xác minh**. Trường hợp thứ ba là **chưa kiểm chứng**, không phải Pass.

## 6. Kiểm thử ở thời điểm thay đổi setting

Một lỗi phổ biến là cài đặt chỉ được đọc tại `Start()` của scene đầu tiên, khiến thay đổi trong Settings **không được áp vào UI đang hiển thị**, hoặc prefab mới không nhận giá trị hiện tại.

### 6.1. Thời điểm cần kiểm

| Thời điểm thay đổi | Dấu hiệu phải kiểm |
| --- | --- |
| **Trước khi vào scene** | Player bắt đầu tutorial với setting đúng, không nháy layout mặc định trước khi nhận profile. |
| **Giữa scene đang chạy** | Captions, text scale, contrast hoặc motion effects phản hồi; không cần reload toàn level nếu đã hứa đổi ngay. |
| **Trong hội thoại/cutscene** | Chuỗi hiển thị được cập nhật lại hoặc policy yêu cầu áp từ câu kế tiếp có giải thích rõ. |
| **Trong lúc giữ nút/vật** | Đổi hold→toggle không để trạng thái input kẹt; thao tác đang diễn ra có quy tắc hoàn tất/hủy. |
| **Sau Pause/Resume** | Input focus không bị mất, cấu hình không quay về mặc định. |
| **Qua Scene A → Scene B** | UI prefab/VFX/camera mới đọc setting hiện tại, không tự dùng cấu hình xuất xưởng. |
| **Sau Save/Load** | Save Game không ghi đè accessibility profile trừ khi product có profile-per-save được thông báo. |
| **Sau Quit/Restart** | Settings được lưu và áp lại trước khi người dùng tương tác. |
| **Đổi locale và font fallback** | Asset localization/font cần nạp xong; không có missing glyph hoặc popup cũ. |

### 6.2. Thiết kế ownership trong dự án Unity

```text
            Settings UI / User Profile
                       |
               Validate + Persist
                       |
          AccessibilitySettingsService
                       |
            Changed / GetSnapshot()
            /            |           \
      Subtitle UI     Gameplay     Visual FX
      text scale      hold/toggle  reduced motion
            \            |           /
                Scene load/spawn
                       |
              Consumer OnEnable
              đọc giá trị hiện tại
```

**Một nguồn cài đặt duy nhất** giúp tránh ba nơi cùng ghi `CameraShake.enabled` hoặc `TMP_Text.fontSize`. Các scene/prefab là **consumer**, không được tự “khởi tạo mặc định” rồi ghi đè profile người chơi.

Để tránh lỗi missing callback, consumer cần:

1. Subscribe thay đổi khi được enable.
2. **Áp current snapshot ngay lúc enable** để xử lý scene load và prefab sinh mới.
3. Unsubscribe khi disable/destroy.
4. Chuyển đổi an toàn khi cài đặt được thay đổi giữa thao tác dở.
5. Tách **cài đặt người dùng** khỏi dữ liệu nhiệm vụ trong save game.

Với dự án dùng Unity Localization package, **đổi SelectedLocale có thể liên quan tải asset/string/font bất đồng bộ**. UI cần hiển thị trạng thái phù hợp trong thời gian chuyển, tránh báo đã áp hoàn tất khi text vẫn là bản cũ. Không dùng `SetText("English")` cứng trong 20 màn rồi coi đó là hệ localization.

### 6.3. Quy tắc rollback

Nếu người chơi chỉnh cỡ chữ cực lớn khiến menu bị tràn, vẫn phải có cách **Reset Accessibility Settings** hoặc thao tác quay lại. Với những cài đặt có thể gây khó nhìn (màu sắc, độ sắc nét), cân nhắc Apply/Cancel và timeout confirmation nếu phù hợp; **đừng bắt người dùng tìm nút đã bị đẩy ra khỏi màn** mới có thể sửa.

Khi user lưu setting nhưng bộ nhớ/PlayerPrefs ghi thất bại, UI cần báo rõ **đã áp tạm thời trong phiên** hay **đã lưu cho lần sau**, không tuyên bố thành công vĩnh viễn khi chưa kiểm kết quả persistence.

## 7. C# mẫu: nguồn cấu hình tiếp cận có kiểm tra dữ liệu

Ví dụ dưới đây dùng **MonoBehaviour** làm source of truth cho cấu hình nhỏ của ứng dụng, không phụ thuộc scene gameplay. Nó lưu JSON vào `PlayerPrefs` để minh họa hành vi persist, phát sự kiện khi setting thay đổi và cho phép consumer lấy **snapshot riêng**. Không lưu thông tin y tế hay đặc điểm cá nhân của người chơi.

**Phạm vi code mẫu:** phụ đề lời nói, caption phi thoại, cỡ chữ, tương phản, giảm chuyển động và chế độ toggle tương tác. **Locale và input rebinding** thuộc các service riêng (Unity Localization/Input System) vì chúng có asset/lifecycle riêng; QA vẫn phải kiểm chúng cùng profile trong hành trình.

Tạo file **`AccessibilityOptions.cs`**:

```csharp
using System;

[Serializable]
public sealed class AccessibilityOptions
{
    public int schemaVersion = 1;
    public bool subtitles = true;
    public bool nonSpeechCaptions = true;
    public float textScale = 1f;
    public bool highContrast = false;
    public bool reducedMotion = false;
    public bool toggleInteraction = false;
}
```

Tạo file **`AccessibilitySettingsService.cs`**:

```csharp
using System;
using UnityEngine;

public sealed class AccessibilitySettingsService : MonoBehaviour
{
    private const string SaveKey =
        "GAME_UNITY.Accessibility.Settings.V1";

    public static AccessibilitySettingsService Instance
        { get; private set; }

    public event Action<AccessibilityOptions> Changed;

    private AccessibilityOptions current;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
        current = LoadOrDefault();
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    // Trả về bản sao; caller không thể âm thầm
    // sửa current mà bỏ qua Changed.
    public AccessibilityOptions GetSnapshot()
    {
        return Copy(current ?? new AccessibilityOptions());
    }

    public bool ApplyAndSave(AccessibilityOptions requested)
    {
        if (requested == null)
            return false;

        current = Sanitize(requested);

        // Mỗi consumer nhận snapshot riêng, không cần
        // truy cập asset/scene root của service.
        Changed?.Invoke(GetSnapshot());

        try
        {
            PlayerPrefs.SetString(
                SaveKey, JsonUtility.ToJson(current));
            PlayerPrefs.Save();
            return true;
        }
        catch (Exception exception)
        {
            // Giá trị ĐÃ áp trong RAM nhưng lưu thất bại.
            Debug.LogWarning(
                "Accessibility settings not persisted: " +
                exception.Message, this);
            return false;
        }
    }

    public bool ResetToDefaults()
    {
        return ApplyAndSave(new AccessibilityOptions());
    }

    private static AccessibilityOptions LoadOrDefault()
    {
        if (!PlayerPrefs.HasKey(SaveKey))
            return new AccessibilityOptions();

        try
        {
            string json = PlayerPrefs.GetString(SaveKey);
            AccessibilityOptions saved =
                JsonUtility.FromJson<AccessibilityOptions>(json);

            if (saved == null || saved.schemaVersion != 1)
                return new AccessibilityOptions();

            return Sanitize(saved);
        }
        catch (Exception)
        {
            // JSON hỏng hoặc môi trường lưu có vấn đề.
            return new AccessibilityOptions();
        }
    }

    private static AccessibilityOptions Sanitize(
        AccessibilityOptions source)
    {
        AccessibilityOptions result = Copy(source);
        result.schemaVersion = 1;

        if (float.IsNaN(result.textScale)
            || float.IsInfinity(result.textScale))
            result.textScale = 1f;

        result.textScale =
            Mathf.Clamp(result.textScale, 1f, 2f);
        return result;
    }

    private static AccessibilityOptions Copy(
        AccessibilityOptions source)
    {
        return new AccessibilityOptions
        {
            schemaVersion = source.schemaVersion,
            subtitles = source.subtitles,
            nonSpeechCaptions = source.nonSpeechCaptions,
            textScale = source.textScale,
            highContrast = source.highContrast,
            reducedMotion = source.reducedMotion,
            toggleInteraction = source.toggleInteraction
        };
    }
}
```

### 7.1. Cách gắn và nguyên tắc sử dụng

1. Đặt một `AccessibilitySettingsService` trong bootstrap scene, khởi tạo **trước** những scene UI/gameplay cần đọc setting. Nếu bootstrap có nhiều lần load, instance trùng được hủy như code.
2. Settings UI lấy `GetSnapshot()`, sửa một trường trên **bản sao**, rồi gọi `ApplyAndSave()` khi người chơi xác nhận. Không sửa field của snapshot rồi chờ scene tự cập nhật.
3. Nếu hàm trả `false` do lưu thất bại, UI báo **“Cài đặt đã áp dụng tạm thời nhưng chưa lưu được”**, thay vì kết luận Save thành công.
4. Những input remappings và SelectedLocale nằm ở subsystem chuyên trách; chúng có thể có cách persist khác. QA phải test tổng thể, không chỉ kiểm khóa `SaveKey`.
5. Không để scene sau gọi `ResetToDefaults()` trong `Start()`. Nút Reset chỉ chạy khi người chơi chủ động yêu cầu.
6. Không gọi `ApplyAndSave` mỗi frame hoặc mỗi pixel kéo slider; dùng bản xem trước và commit theo nhịp hợp lý để tránh I/O liên tục. Mẫu không triển khai preview transaction.

**Giới hạn có chủ đích:** `PlayerPrefs` thuận tiện cho setting nhỏ, không phải kho an toàn/chống sửa dữ liệu, và `PlayerPrefs.Save` không phải bảo đảm chống mọi trường hợp OS kill. Nếu sản phẩm cần multi-profile/cloud sync hoặc migration giữa schema versions, dùng lớp lưu cấu hình và merge policy riêng. Code này cố ý **không** khẳng định đáp ứng toàn bộ accessibility bằng vài boolean.

## 8. C# consumer: phụ đề thay đổi trong lúc chơi

Một caption presenter phải đáp ứng cả **giá trị hiện tại** và **những thay đổi sau đó**. Ví dụ này dùng **TextMeshPro** và uGUI. Prefab chứa `AccessibleSubtitlePresenter` ở một **root luôn active**, còn `captionVisualRoot` là **GameObject con** được bật/tắt. Không để presenter gắn ngay lên root bị `SetActive(false)`, vì nó sẽ không nhận event bật lại.

Tạo file **`AccessibleSubtitlePresenter.cs`**:

```csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class AccessibleSubtitlePresenter : MonoBehaviour
{
    [SerializeField]
    private AccessibilitySettingsService settings;
    [SerializeField]
    private GameObject captionVisualRoot;
    [SerializeField]
    private TMP_Text captionLabel;
    [SerializeField]
    private Image backdrop;
    [SerializeField, Min(1f)]
    private float referenceFontSize = 32f;

    [Header("Use colors chosen and tested by design")]
    [SerializeField]
    private Color normalBackground =
        new Color(0f, 0f, 0f, 0.65f);
    [SerializeField]
    private Color contrastBackground =
        new Color(0f, 0f, 0f, 0.95f);

    private string visibleLocalizedText;
    private bool isNonSpeechCue;

    private void OnEnable()
    {
        if (settings == null)
            settings = AccessibilitySettingsService.Instance;

        if (settings != null)
            settings.Changed += OnSettingsChanged;

        Refresh();
    }

    private void OnDisable()
    {
        if (settings != null)
            settings.Changed -= OnSettingsChanged;
    }

    // Dialogue/localization owner đưa chuỗi ĐÃ được dịch
    // cùng loại cue tương ứng. Không hardcode tiếng Anh
    // trong chính caption presenter.
    public void ShowLine(string localizedText, bool soundCue)
    {
        visibleLocalizedText = localizedText;
        isNonSpeechCue = soundCue;
        Refresh();
    }

    public void ClearLine()
    {
        visibleLocalizedText = null;
        Refresh();
    }

    private void OnSettingsChanged(
        AccessibilityOptions options)
    {
        Refresh(options);
    }

    private void Refresh()
    {
        AccessibilityOptions options = settings != null
            ? settings.GetSnapshot()
            : new AccessibilityOptions();

        Refresh(options);
    }

    private void Refresh(AccessibilityOptions options)
    {
        if (captionVisualRoot == null
            || captionLabel == null)
            return;

        bool allowed = isNonSpeechCue
            ? options.nonSpeechCaptions
            : options.subtitles;

        bool show = allowed
            && !string.IsNullOrWhiteSpace(
                visibleLocalizedText);

        captionVisualRoot.SetActive(show);
        if (!show)
            return;

        captionLabel.text = visibleLocalizedText;
        captionLabel.enableAutoSizing = false;
        captionLabel.fontSize =
            referenceFontSize * options.textScale;

        if (backdrop != null)
            backdrop.color = options.highContrast
                ? contrastBackground
                : normalBackground;
    }
}
```

### 8.1. Điều gì đã được giải quyết?

- **Lời nói** và **sound cues** có cờ hiển thị riêng, cho phép kiểm thử âm không lời khi không có thoại.
- Khi tăng `textScale` hoặc bật contrast, subtitle đang hiển thị được vẽ lại ngay.
- Khi scene mới chứa một presenter được enable, `Refresh()` đọc **snapshot** chứ không chờ một event thay đổi chưa chắc sẽ tới.
- Khi presenter bị disable, nó hủy đăng ký để tránh callback lên object cũ hoặc nhân đôi listener khi pooling.
- Cỡ chữ dựa trên **reference size**, không lấy `captionLabel.fontSize` hiện tại nhân tiếp mỗi lần — tránh lỗi 150% → 200% → 150% làm chữ ngày càng to.

### 8.2. Điều gì phải kiểm bổ sung?

- Code chỉ đổi **font size** và độ tối nền; nó **không tự làm container cao hơn**, đặt vị trí safe area hoặc phân bổ thời gian đọc. Cần cấu hình `RectTransform`, layout, line wrapping, overflow behavior, subtitle duration và speaker labels đúng thiết kế.
- Nếu độ rộng container cố định, chữ 200% có thể bị cắt. Trong PlayMode test, kiểm `TMP_Text.isTextOverflowing` nếu phiên bản hỗ trợ, xem bounds và chụp screenshot; **một property không thay kiểm trực quan**.
- `enableAutoSizing=false` nhằm giữ cỡ chữ theo lựa chọn thay vì tự co xuống rồi làm mất ý nghĩa slider. Nếu sản phẩm dùng cơ chế responsive khác, phải bảo đảm chữ **không bị thu nhỏ vô hình** ngoài policy.
- `highContrast` ở đây chỉ minh họa nền subtitle. Không có nghĩa HUD/World-Space UI/GameObjects khác tự có contrast tốt; **mỗi hệ có consumer riêng**.
- Khi đổi locale **giữa câu thoại**, service localization phải lấy lại **localized string theo key và arguments**, rồi gọi `ShowLine`; đổi TextMeshPro.text sang bản cũ đã dịch không tạo ra bản dịch mới.
- Với voice-over, caption phải được đồng bộ với **thời điểm phát thực tế**, có thể bao gồm speaker, non-speech description, lựa chọn bỏ qua thoại và thay tốc độ đọc theo yêu cầu.
- Nếu `AccessibilitySettingsService` chưa khởi tạo khi consumer được enable, nó dùng giá trị mặc định. Với kiến trúc sản phẩm, **bootstrap service trước khi load gameplay scene**; đừng dựa vào thứ tự ngẫu nhiên của các MonoBehaviour.

### 8.3. Cách kiểm presenter end-to-end

1. Bật phụ đề, phát một câu tutorial và một cue `[Còi báo động]` riêng.
2. Tăng chữ 100% → 200% **ngay khi câu đang hiện**. Xác nhận text tăng thật, không clip và không bị đẩy ngoài vùng an toàn.
3. Tắt phụ đề lời nói: thoại ẩn theo policy, nhưng **caption phi thoại** vẫn xuất hiện nếu setting của nó đang bật.
4. Bật high contrast rồi thay background từ scene tối sang scene sáng; text/cue vẫn rõ.
5. Chuyển locale vi → de, gọi lại chuỗi dịch từ localization service; kiểm glyph/font, speaker labels và line breaks.
6. Chuyển Scene B có prefab subtitle mới; xác nhận nó đọc snapshot đúng và không hiện size mặc định trong frame đầu.
7. Quay lại Settings và Reset: giá trị đã trở về default, không còn listener cũ gây nhân đôi line.

**Trường hợp bắt buộc:** nếu caption âm báo **chỉ xuất hiện khi âm SFX cũng được phát**, việc tắt SFX có thể vô tình làm mất luôn caption. Tách **event gameplay** (“alarm triggered”) khỏi **AudioSource playback** và cho cả audio/caption consumer nhận event đó theo chính sách riêng.

## 9. Điều khiển tương tác: hold/toggle và đổi kiểu nhập liệu

Tính năng **Toggle Interaction** thường được yêu cầu khi người chơi không muốn hoặc không thể giữ nút trong thời gian dài. Đây là thay đổi **ngữ nghĩa tương tác**, không đơn giản chỉ thay một key binding.

| Kiểu nhập | Khi nhấn | Khi thả | Trạng thái cần reset |
| --- | --- | --- | --- |
| **Hold** | Bắt đầu giữ/tương tác. | Kết thúc giữ. | Mất focus, disable action map, despawn object. |
| **Toggle** | Nếu đang tắt thì bật; nếu đang bật thì tắt. | Không tự tắt khi thả. | Chuyển scene, đổi chế độ, mất object, reset/abort. |
| **Remapped key** | Hành động vẫn là Interact dù nút vật lý đã đổi. | Theo hold/toggle hiện tại. | UI hint phải hiển thị binding hiện hành. |

### 9.1. C# ví dụ chuyển hold/toggle an toàn

Script dưới chỉ **chuẩn hóa trạng thái input muốn giữ tương tác**, không trực tiếp nhặt vật/đổi damage. Hệ gameplay/interaction xác minh object, khoảng cách, ownership và rồi phản hồi theo `InteractionRequested`. Điều này giúp kiểm thử hold/toggle mà không trộn cùng logic vật lý.

Tạo file **`AccessibleInteractionInput.cs`**:

```csharp
using System;
using UnityEngine;

public sealed class AccessibleInteractionInput : MonoBehaviour
{
    [SerializeField]
    private AccessibilitySettingsService settings;

    public event Action<bool> InteractionRequested;

    private bool toggleMode;
    private bool active;

    private void OnEnable()
    {
        if (settings == null)
            settings = AccessibilitySettingsService.Instance;

        if (settings != null)
        {
            settings.Changed += OnSettingsChanged;
            toggleMode = settings
                .GetSnapshot().toggleInteraction;
        }
    }

    private void OnDisable()
    {
        if (settings != null)
            settings.Changed -= OnSettingsChanged;

        ResetInput();
    }

    // Input System/legacy adapter phải gọi khi đã
    // nhận sự kiện Press/Release thực sự.
    public void OnInteractPressed()
    {
        SetActive(toggleMode ? !active : true);
    }

    public void OnInteractReleased()
    {
        if (!toggleMode)
            SetActive(false);
    }

    public void ResetInput()
    {
        SetActive(false);
    }

    private void OnApplicationFocus(bool hasFocus)
    {
        if (!hasFocus)
            ResetInput();
    }

    private void OnApplicationPause(bool paused)
    {
        // Một số thiết bị có thể pause mà không phát
        // Focus(false) theo thứ tự kỳ vọng.
        if (paused)
            ResetInput();
    }

    private void OnSettingsChanged(
        AccessibilityOptions options)
    {
        if (toggleMode == options.toggleInteraction)
            return;

        // Không giữ trạng thái cũ khi đổi mode.
        ResetInput();
        toggleMode = options.toggleInteraction;
    }

    private void SetActive(bool value)
    {
        if (active == value)
            return;

        active = value;
        InteractionRequested?.Invoke(active);
    }
}
```

### 9.2. Trường hợp cần test thêm

1. Toggle bật khi đang giữ một vật, rồi game chuyển scene: hệ gameplay có thực sự **release/hủy grab** trước khi object cũ bị destroy không?
2. Bật hold mode, nhấn nút rồi mở System UI trên Android và thả tay khi app không có focus: khi quay lại, không được giữ input cũ.
3. Gamepad disconnect khi toggle đang bật: phải có **ResetInput/Cancel** rõ, không trông chờ `OnInteractReleased` từ thiết bị đã mất.
4. Gamepad remap `Interact` từ nút A sang X; tutorial prompt phải cập nhật đúng binding và action map hiện tại.
5. Nếu một thao tác yêu cầu **hai nút cùng lúc hoặc QTE spam**, có phương án thay thế đã công bố; toggle một nút không tự giải quyết mọi rào cản vận động.
6. Khi UI Settings mở, gameplay input cần bị khóa theo **UI/gameplay action map**; tránh việc bấm Confirm trong menu cũng kích hoạt Interact phía sau.

**Giới hạn ví dụ:** khi `InteractionRequested(false)` được phát lúc mất focus, game phải quyết định điều gì an toàn cho object đang tương tác (thả vào chỗ hợp lệ, giữ bằng server authority, hoặc hủy thao tác). Không dùng event này để bỏ qua xác minh vật lý/network. Các hệ input cần chặn action lúc pause/menu; script không tự phát hiện mọi trường hợp device unpair, app suspend hoặc input scheme switch. Triển khai production phải có một **input lifecycle owner** quản lý các tình huống đó.

## 10. Kiểm thử hệ thống theo thiết bị và cách trình bày

### 10.1. PC, Android và những khác biệt cần ghi

| Điều kiện | PC keyboard/mouse | PC gamepad | Android touch/gamepad |
| --- | --- | --- | --- |
| Điều hướng menu | Tab/arrow/Enter/Esc theo hỗ trợ. | D-pad/stick/focus/Confirm/Back. | Touch target, cuộn, safe area; gamepad nếu công bố. |
| Cỡ chữ 200% | Cửa sổ 720p/1080p, fullscreen/windowed. | Focus còn nhìn thấy khi layout rộng lên. | Màn hẹp, notch/safe area, portrait/landscape nếu hỗ trợ. |
| Input remap | Conflict, khóa phím bắt buộc, prompt cập nhật. | Gán nút, hold/toggle, controller disconnect. | On-screen controls, physical gamepad và input mode switch. |
| Caption | Trên màn hình/chế độ tương phản khác nhau. | Không đè UI hướng dẫn nút. | Không bị bàn phím ảo, system gesture che. |
| Pause/Resume | Alt-tab/window focus theo luật game. | Gamepad mất kết nối giữa menu. | Home, notification, lock screen, app background. |
| Cài đặt persist | Quit/relaunch, profile người dùng. | Profile controller/action binding. | Process kill, cold start, app data, cloud sync nếu có. |

Các phép thử UI trong Editor hữu ích để bắt lỗi logic, nhưng **không thay thế player build**: safe area, font rendering, gamepad focus, mobile OS interruption, memory và hiệu năng có thể khác. Nếu game hỗ trợ console, máy chơi cầm tay hoặc XR, phải có **ma trận nền tảng riêng** với navigation/comfort guidelines của nền tảng đó.

### 10.2. Phụ đề và caption: test nội dung lẫn thời điểm

Một cue thoại đạt yêu cầu không chỉ vì có text. Kiểm:

- **Nội dung:** câu đúng ngữ cảnh; speaker label/biểu tượng khi có nhiều người nói; không thiếu từ vì localization key sai.
- **Timing:** xuất hiện khi thông tin có ý nghĩa, không mất trước khi người chơi kịp xử lý theo UX goal; hỗ trợ skip/pause theo thiết kế.
- **Hiển thị:** có nền/outline phù hợp, không che reticle hoặc yếu tố tương tác quan trọng, không tràn safe area khi 200%.
- **Không phụ thuộc audio playback:** nếu SFX được mute, caption báo nguy còn xuất hiện từ **gameplay event**.
- **Đổi cấu hình lúc đang nói:** tắt/bật, đổi locale, đổi speaker hoặc text scale phải theo policy được test.
- **Độ ưu tiên:** hai lời thoại và một cảnh báo xuất hiện cùng lúc phải có queue/prioritization, không ghi đè cảnh báo.

**Ví dụ:** cảnh báo nổ kích hoạt khi còn 2,4 giây tới thời điểm nguy hiểm; caption chỉ xuất hiện sau 0,9 giây. Người chơi còn **1,5 giây** để đọc/hiểu/hành động. Nếu usability test của một hành trình cần **1,8 giây** để phản ứng trong điều kiện đó, ca thử **không đạt yêu cầu hành trình**, dù subtitle có hiển thị. Không tuyên bố 1,8 giây là thời gian phản ứng chung của tất cả người chơi.

### 10.3. Tương phản, hình dạng và hiện tượng nhấp nháy

- Đặt HUD/cue trên **nền sáng nhất**, **nền tối nhất**, scene cháy nổ và scene có post-processing.
- So hình khi có chế độ màu khác nhau, hoặc dùng mô phỏng phân biệt màu như **một công cụ hỗ trợ kiểm tra**; cần giữ **biểu tượng, hình dạng, chữ, âm hoặc animation hợp lý** để không chỉ dựa đỏ/xanh.
- Kiểm **focus ring/selected state/disabled state**; một icon đủ contrast khi đứng yên có thể biến mất dưới bloom hoặc motion blur.
- Với **flashing/strobing**, giảm hoặc loại bỏ hiệu ứng không cần thiết; dùng quy trình review an toàn và tiêu chí nền tảng có liên quan. **Không cố tình phát chuỗi flash mạnh cho người có nguy cơ nhạy cảm ánh sáng** chỉ để “test cho chắc”.
- Không mặc định “high contrast = tất cả màu trắng đen”. Team cần kiểm **độ phân biệt, dễ đọc và thông tin gameplay**, kể cả khi người dùng dùng bộ lọc màu của hệ điều hành.

### 10.4. Chuyển động và cảm giác điều khiển

Chế độ Reduced Motion có thể liên quan **camera shake, head bob, zoom nhanh, chuyển FOV, parallax background, hit flash, screen transitions**. Kiểm trong:

1. Menu mở/đóng, chuyển tab.
2. Tutorial camera hướng dẫn.
3. Nhân vật chạy/nhảy, bị đánh.
4. Boss cutscene hoặc explosion.
5. Teleport/fast travel và respawn.

Không xem reduced motion là “chặn mọi animation”: những animation cần truyền đạt **trạng thái game** vẫn phải có phương án ít chuyển động nhưng rõ. Với XR hoặc camera first-person, yêu cầu comfort có thể nghiêm hơn; phải test trên thiết bị và theo thiết kế locomotion cụ thể.

### 10.5. Screen reader, narration và menu accessibility

Unity uGUI/TextMeshPro hay UI Toolkit không tự bảo đảm **mọi yếu tố được Android TalkBack, iOS VoiceOver hoặc screen reader nền tảng đọc đúng** chỉ vì text đang thấy trên màn. Nếu game **công bố screen reader/narration support**, phải kiểm:

- Focusable controls có **accessible label**, role và state phù hợp với bridge/plugin/API đã chọn.
- Thứ tự focus và hành động Activate/Back hợp lý.
- Dynamic text, popup và thay đổi trạng thái được thông báo mà không spam.
- Bản dịch của accessible labels đồng bộ với locale.
- Focus không kẹt khi mở modal, chuyển scene hoặc đổi input scheme.

Nếu dự án **không có** lớp accessibility bridge/narration, đừng tuyên bố game đã hỗ trợ screen reader chỉ dựa trên việc có TMP text. Ghi rõ phạm vi chức năng thực và kế hoạch đánh giá cùng người dùng.

## 11. Kiểm thử tự động hỗ trợ, nhưng không thay playtest

### 11.1. Những kiểm tra nên tự động hóa

| Tầng | Điều kiện | Có thể tự động xác minh |
| --- | --- | --- |
| **EditMode/unit** | Lưu/khôi phục cấu hình. | Schema, clamp textScale 1–2, giá trị mặc định, sao chép không sửa nguồn. |
| **PlayMode** | Toggle setting khi subtitle đang hiển thị. | Root active đúng, fontSize theo baseline, event đăng ký/hủy đúng. |
| **PlayMode** | Spawn prefab mới sau khi đổi setting. | Consumer đọc current snapshot ngay lúc enable. |
| **PlayMode** | Load Scene B rồi quay lại. | Setting không bị reset; không có singleton/service thứ hai. |
| **Integration** | PlayerPrefs config đã lưu. | Khởi động lại test app hoặc tái khởi tạo service theo setup kiểm chứng. |
| **UI layout** | 200% text, locale dài, màn hình hẹp. | Phát hiện overflow/bounds/safe area, ghi screenshot để review. |
| **Input actions** | Hold/toggle/Cancel/Back. | State transitions không bị kẹt, callback không nhân đôi. |
| **Localization QA** | Mọi key UI bắt buộc có bản dịch/fallback chính sách. | Missing keys/glyph coverage theo asset/font được cung cấp. |

Không cần tạo tool tự động mới cho từng case: dùng **Unity Test Framework** (EditMode/PlayMode), công cụ test UI/input hiện có, screenshot capture và report gắn build ID. Nếu dùng `Canvas.ForceUpdateCanvases` để kiểm layout sau thay settings trong test harness, chỉ chạy ở điểm test, **không gọi mỗi frame trong game**.

**Kiểm thử screenshot diff cần thận trọng:** khác biệt pixel khi đổi locale, kích thước chữ, anti-aliasing và hiệu ứng động là **dự kiến**. Dùng so **vùng nội dung bắt buộc**, bounds, focus visibility và review thủ công; không đánh Fail chỉ vì mọi pixel không trùng golden image tiếng Anh.

### 11.2. Những việc phải có đánh giá thực tế

- Phụ đề có **đủ thời gian để đọc và hiểu** trong gameplay có áp lực thời gian không?
- Icon/outline/contrast có phân biệt được khi đang di chuyển, thay đổi ánh sáng?
- Remapped control có thực sự **thoải mái và hoàn thành được** hành trình, không chỉ nhận được một sự kiện `performed`?
- Text ở 200% có thể cuộn bằng gamepad/touch mà không mất context?
- Reduced Motion có làm mất thông tin gameplay hoặc vẫn gây khó chịu?
- Lời dẫn hướng/dynamic narration có hữu dụng với người dùng mục tiêu không?

**Sự hiện diện của một setting là điều kiện cần nhưng chưa đủ**. Các phép đánh giá trực quan/điều khiển và phản hồi của người chơi thực tế có thể phát hiện rào cản mà unit test không thấy.

### 11.3. Telemetry và quyền riêng tư

Nếu sản phẩm thu số liệu từ thử nghiệm thật, chỉ ghi **thông tin cần thiết và có sự đồng ý phù hợp**: build ID, locale, profile test, checkpoint nào bị fail, loại lỗi và thời điểm. Đừng thu suy đoán khuyết tật, thông tin sức khỏe hoặc gắn nhãn người chơi theo nhóm nhạy cảm chỉ vì họ bật một tùy chọn.

Với QA nội bộ, có thể dùng **test profile IDs không mang dữ liệu cá nhân**. Ảnh/video màn hình cần ẩn tên tài khoản, chat và thông tin người dùng. Báo completion rates theo **mẫu kiểm thử và phạm vi**, không tuyên bố đại diện toàn bộ người chơi khi chưa có nghiên cứu phù hợp.

## 12. Hệ thống hóa kết quả: báo lỗi có thể sửa được

### 12.1. Mẫu một bug report hữu dụng

```text
ID: ACC-027
Build: Android ARM64, Unity/Localization/Input System versions
Device: máy Android màn hình hẹp, landscape
Scene: Mission02 / Pause Settings
Profile: locale=de, text=200%, highContrast=On,
         reducedMotion=On, touch controls
Prerequisite: đã qua checkpoint, đang có tooltip nhiệm vụ

Steps:
  1. Mở Pause > Settings.
  2. Chọn ngôn ngữ de và Text 200%.
  3. Quay về Objective Panel.
  4. Mở tooltip nhiệm vụ bằng touch.

Expected:
  Nội dung dịch đọc được, có thể cuộn/đóng,
  nút Continue/Back trong safe area.

Actual:
  Nút Back bị đẩy ra ngoài màn, không thể đóng tooltip.

Evidence:
  video có timestamp + screenshot + localization key
Severity: P0 nếu chặn hành trình trong phạm vi hỗ trợ
Retest: bắt buộc trên de/vi/en với 100/150/200%,
        Android touch và ít nhất một input scheme khác.
```

Đừng viết “phụ đề lỗi” mà không nói **locale, line ID, thời điểm, setting, tỷ lệ cỡ chữ, device, scene và expected**. Với game có nhiều font fallbacks, báo luôn font asset/material đang active nếu có thể.

### 12.2. Trạng thái coverage rõ ràng

| Trạng thái test | Ý nghĩa | Không được hiểu là |
| --- | --- | --- |
| **Pass** | Thực thi và đạt tiêu chí trong môi trường ghi rõ. | Mọi thiết bị/locale đều đạt. |
| **Fail** | Có bước tái hiện và bằng chứng rào cản. | Một ý kiến mơ hồ không có điều kiện. |
| **Blocked** | Không thể kiểm vì thiếu build/thiết bị/tài nguyên/bug chặn trước. | Pass hoặc Fail tính năng chưa được xem. |
| **N/A** | Trường hợp ngoài phạm vi hỗ trợ đã được xác nhận. | Lý do tự ý bỏ tổ hợp khó thử. |
| **Not Run** | Chưa chạy hoặc chưa có kết quả. | Được tính là coverage đã đạt. |

Với một **P0**, khi sửa cần **retest tại chính cấu hình fail** và **regression** ở vài tổ hợp lân cận: ví dụ sửa cỡ chữ tiếng Đức có thể khiến tiếng Việt wrap sai hoặc làm mất focus trên gamepad. Không gộp mọi ngôn ngữ cùng một dòng Pass khi chưa chạy.

## 13. Bài thực hành: kiểm thử hành trình “Hải Đăng Tinh Tú”

**Bối cảnh giả định:** `Hải Đăng Tinh Tú` là game Unity chơi đơn, có scene Lobby, Mission01 và Mission02. Người chơi nhận chỉ dẫn bằng lời thoại, mở cửa bằng nút Interact, né một luồng sóng nguy hiểm nhờ âm còi/cảnh báo hình, xem cutscene và tiếp tục từ checkpoint. Dự án có **Unity Localization**, **TextMeshPro** và **Input System**. Phiên bản phát hành mục tiêu gồm **PC và Android**, cùng các lựa chọn dưới đây.

### 13.1. Dữ kiện của bài

| Thành phần | Dữ kiện cố định |
| --- | --- |
| Ngôn ngữ hỗ trợ trong bài | **vi, en, de** (3). |
| Cỡ chữ | **100%, 150%, 200%** (3). |
| Subtitles lời thoại | **On/Off** (2). |
| High Contrast | **On/Off** (2). |
| Reduced Motion | **On/Off** (2). |
| Input schemes hỗ trợ | **keyboard/mouse, gamepad, touch** (3; trên thiết bị có khả năng dùng tương ứng). |
| Target platforms | **PC, Android** (2). |
| Caption âm báo động | Có thể bật độc lập với phụ đề lời thoại. |
| Nút Back trong tooltip de ở 150% | Container cao **92 px**, văn bản chiếm **2 dòng**, line height ở 100% là **36 px/dòng**, giả định scale tuyến tính để tính sơ bộ. |
| Boss alarm | Nguy hiểm kích hoạt sau **2,4 giây**; caption bắt đầu trễ **0,9 giây**. |
| Điều kiện phản ứng trong test cụ thể | Một đường đi đã được đo cần **ít nhất 1,8 giây** để đọc và thực hiện thao tác né sau cue. |
| Checkpoint | Lưu mission progress, **không** thay thế hồ sơ accessibility của người chơi. |

**Phân biệt dữ liệu:** con số 1,8 giây là điều kiện thực hành đã đo cho **một bài test cụ thể**, không phải thời gian phản ứng tiêu chuẩn của mọi người; phép tính chiều cao chữ là **mô hình đơn giản**, không thay việc đo TMP/layout thật. Các ca PC/Android, các chế độ nhập và các lỗi cụ thể là **những thử nghiệm độc lập** trừ khi câu hỏi nêu rõ cần so sánh.

### 13.2. Nhiệm vụ

1. Tính số tổ hợp cấu hình nếu thử đầy đủ cả bảy chiều trong bảng. Vì sao không thể dùng riêng con số đó làm bằng chứng “đã kiểm đủ accessibility”?
2. Chọn **tối thiểu tám** tổ hợp rủi ro cao, trong đó phải có `de+200%+gamepad`, `vi+200%+Android touch`, `reducedMotion=On+cutscene` và **đổi input giữa hai scene**. Viết checkpoint mục tiêu và expected cho mỗi tổ hợp.
3. Với màn tooltip tiếng Đức ở **150%**, ước tính chiều cao hai dòng văn bản nếu line height scale tuyến tính. Có vừa container 92 px không? Cần xác minh gì trong Unity?
4. Nếu tăng cỡ chữ đó lên **200%**, tổng line height lý tưởng là bao nhiêu? Vì sao không được giải quyết lỗi bằng cách **auto-shrink chữ về 100%** mà vẫn nói người chơi đang dùng 200%?
5. Với boss alarm, người chơi còn bao nhiêu giây từ lúc caption xuất hiện tới lúc bị ảnh hưởng? So với điều kiện test cần 1,8 giây, hãy xác định Pass/Fail và đề xuất hai cách sửa.
6. Một game tắt SFX nhưng vẫn có caption phi thoại bật. Kiến trúc nào giúp `[Còi báo động]` xuất hiện dù AudioSource không phát? Nêu cách kiểm thử.
7. Đổi sang gamepad remap, load Mission02 rồi thấy popup hiện phím keyboard cũ. Viết bug report tối thiểu gồm cấu hình, bước tái hiện, expected/actual và mức ưu tiên.
8. Người chơi bật toggle để giữ vật, rồi nhấn Home trên Android khi tay đang thao tác. Tại sao khi resume không thể chỉ đợi `OnInteractReleased`? Viết chính sách reset an toàn.
9. Thiết kế test **Quit → mở lại → Continue**: kiểm những dữ liệu nào thuộc Save Game, dữ liệu nào thuộc accessibility settings và những UI prefab nào phải đọc lại profile?
10. Đề xuất kế hoạch phối hợp **unit/PlayMode/screenshot/manual playtest** và bảng Pass/Fail/Blocked/N/A cho một vòng QA trước release. Nêu cách retest khi lỗi P0 đã sửa.

### 13.3. Gợi ý tự đối chiếu

- Tổng tổ hợp **`3×3×2×2×2×3×2=432`** nếu mọi cặp device/input đều khả dụng. Số thực phải giảm những tổ hợp **không được hỗ trợ** có xác nhận; bù lại vẫn cần thêm scene/cutscene/restart và các tổ hợp rủi ro vượt pairwise.
- Ở **150%**, chiều cao sơ bộ `2×36×1,5=108 px`, lớn hơn container **92 px** ít nhất **16 px**, chưa tính padding, line spacing và các biến của TMP. Đây là **nguy cơ overflow**, cần PlayMode/layout/screenshot trên target.
- Ở **200%**, sơ bộ `2×36×2=144 px`, cao hơn **52 px**. Sửa bằng cách **cho container tăng chiều cao, cuộn, reflow hoặc chuyển bố cục**, không lặng lẽ giảm chữ trở về mặc định.
- Cảnh báo đến sau 0,9 giây trong cửa sổ 2,4 giây khiến còn `2,4−0,9=1,5 giây`. Điều kiện test cần **1,8 giây**, vậy **Fail** theo tiêu chí của bài. Có thể phát caption **ngay khi sự kiện bắt đầu**, tăng thời gian cảnh báo hoặc dùng cue hình chủ động sớm; test lại toàn hành trình để không thay đổi bất công gameplay.
- Caption cần lấy từ **gameplay alarm event**; AudioSource và subtitle/caption presenter là **hai consumer độc lập**. Tắt âm không được chặn event cảnh báo chung.
- Remap lỗi ở Mission02 có thể là **P0 nếu người chơi không còn biết/có thể dùng hành động bắt buộc** hoặc P1 nếu vẫn có phương án rõ; mức ưu tiên dựa tác động thực.
- Khi mất focus, hệ input phải **hủy/reset trạng thái held/toggle** theo policy, không trông chờ sự kiện Release từ thiết bị. Game cần xác định cách thả vật/rollback tương tác an toàn.
- Save Game chứa mission/checkpoint/item state; accessibility profile chứa subtitles/text scale/contrast/reduced motion/input preferences theo kiến trúc đã công bố. Khi tiếp tục, scene/prefab đọc settings hiện tại **trước khi người chơi phải điều hướng**.
- Unit tests kiểm sanitize/persist; PlayMode kiểm event/bindings/scene; screenshot kiểm layout/locale; playtest kiểm nhận biết cue, hiểu nhiệm vụ, thao tác và comfort. **P0 retest nguyên cấu hình lỗi và regression ở ngôn ngữ, text size, input khác liên quan**.

## 14. Những lỗi hay gặp khi kiểm thử nhiều cài đặt

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán và xử lý |
| --- | --- | --- |
| Có slider chữ nhưng tutorial không lớn lên | UI scene khác lấy giá trị mặc định, không subscribe profile. | Dùng một settings owner, consumer áp snapshot ở `OnEnable`. |
| Chữ German bị đẩy khỏi nút | String expansion + container cố định. | Reflow/vertical layout/scroll, kiểm 150/200% và focus. |
| Tiếng Việt mất dấu | TextMeshPro font/fallback thiếu glyph hoặc font import khác. | Kiểm atlas/fallback và localized text thực trên player build. |
| Locale đổi nhưng caption đang hiện vẫn tiếng cũ | Presenter giữ string đã dịch, không re-localize key hiện tại. | Localization owner lấy lại localized string rồi refresh. |
| Subtitle Off làm mất cảnh báo phi thoại | Dùng một flag cho mọi thông tin, không phân loại gameplay cue. | Cấu trúc dialogue/caption/cue riêng và giữ tín hiệu cốt lõi. |
| Khi tắt âm không có caption | Caption event chỉ bắn sau `AudioSource.Play`. | Phát gameplay event trước, audio/caption là consumer riêng. |
| High Contrast không thay HUD | Chỉ áp vào subtitle panel. | Áp profile tới từng consumer, kiểm HUD và popup mới. |
| Color setting vẫn chỉ khác đỏ/xanh | Shape/icon/label không tồn tại hoặc bị ẩn trong tier Low. | Thêm tín hiệu không chỉ màu, test qua cảnh và nền khác nhau. |
| Reduced Motion On nhưng boss vẫn rung camera | Cutscene/camera script tự gọi shake không đọc settings. | Một motion policy owner; kiểm tất cả nguồn motion. |
| Nút Confirm/Back biến mất khi 200% | Canvas/layout không responsive, thiếu ScrollRect hoặc safe area. | Reflow, scroll/focus, test màn hẹp và controller. |
| Gamepad không thể thoát Settings | Không còn action Back/Cancel sau remap hoặc focus loop. | Reserved fallback, validation bindings, flow test. |
| Toggle Interact kẹt sau Home | OS mất focus nên không có release event. | Reset input on lifecycle changes, gameplay cancel an toàn. |
| Scene mới quay về text 100% | Prefab chỉ đọc trong `Awake` trước bootstrap hoặc tự reset. | Khởi tạo service sớm; consumer đọc current snapshot khi enable. |
| Pause/Continue mất settings | Save Game ghi đè profile hoặc tạo singleton thứ hai. | Phân quyền lưu, kiểm bootstrap và scene transitions. |
| Game chỉ đạt khi test bằng chuột | Chưa thử focus/navigation bằng gamepad/touch. | Thêm input scheme vào risk matrix và end-to-end path. |
| Screenshot diff báo lỗi ở mọi locale | So pixel cứng thay vì layout/content và variation hợp lệ. | Dùng structural assertions + vùng screenshot + manual review. |
| Test 10 phút có đủ nhưng chơi lâu lỗi | Event subscription bị nhân đôi, memory leak, scene/cutscene đặc biệt. | So snapshots sau nhiều lần scene load, profiling listener/GC. |
| Team tuyên bố “screen reader pass” do thấy TMP text | UI chưa có accessibility semantics/bridge phù hợp. | Định rõ hỗ trợ thực, test narration/focus với công cụ/nền tảng. |
| Một lỗi P0 bị gắn “ít người dùng” | Đánh giá theo tỷ lệ bật setting thay vì khả năng hoàn thành. | Phân loại lại severity theo impact và accessibility commitment. |

## 15. Checklist nghiệm thu hành trình tiếp cận

- [ ] Có **một hành trình end-to-end** từ lần mở game đầu tiên đến Continue/ending, có expected cho từng checkpoint.
- [ ] Đã lập danh sách các accessibility settings **thật sự hỗ trợ** và ghi rõ các giới hạn/nền tảng.
- [ ] Có **smoke tests cho từng setting**, tổ hợp rủi ro bắt buộc và pairwise đã kiểm coverage; không coi pairwise thay thế mọi kết hợp ba chiều.
- [ ] Có kiểm localization `vi/en/de` hoặc locale thực tế cùng text scale và font fallback, không chỉ tiếng Anh.
- [ ] Text 150/200% không làm mất nội dung, focus, Back/Confirm hoặc khả năng cuộn trên màn hình nhỏ.
- [ ] Có phụ đề thoại và caption âm phi thoại theo chính sách; **thông tin gameplay thiết yếu** không chỉ phụ thuộc một kênh âm.
- [ ] Cue màu có biểu tượng/hình dạng/label tương ứng; high contrast được thử trên nền sáng, tối và VFX nặng.
- [ ] Reduced Motion áp cho nguồn camera/UI/cutscene đã công bố mà không làm mất tín hiệu quan trọng.
- [ ] Input remap, hold/toggle, focus loss, đổi thiết bị và chuyển scene không để trạng thái nút/interaction bị kẹt.
- [ ] Settings có **một owner**, được consumer áp ngay khi prefab/scene enable và hủy subscribe khi disable.
- [ ] Đổi setting giữa hội thoại/cutscene và khi gameplay đang diễn ra có policy rõ, có thể phục hồi/reset.
- [ ] Restart/Continue giữ settings cá nhân tách khỏi save game, không ghi đè profile người chơi.
- [ ] Test suite kết hợp EditMode, PlayMode, kiểm layout/screenshot và đánh giá thao tác/đọc hiểu thực tế.
- [ ] Các chức năng screen reader/narration **nếu được công bố** đã test với accessibility bridge và công cụ thực tế, không chỉ dựa TMP text.
- [ ] Đã thử PC, gamepad, Android touch và các thiết bị/độ phân giải thuộc phạm vi phát hành.
- [ ] Lỗi có build, device, locale, input scheme, settings, steps, expected/actual, video/screenshot và severity.
- [ ] Sau khi sửa lỗi P0/P1, đã retest ca lỗi và regression tổ hợp lân cận, không đánh Pass khi mới sửa trong Editor.
- [ ] Hoạt động test/telemetry bảo vệ quyền riêng tư, không suy đoán nhu cầu tiếp cận từ dữ liệu cá nhân.
- [ ] Có báo cáo Pass/Fail/Blocked/N/A/Not Run và quyết định release/rollback có lý do.

**Ghi nhớ:** Kiểm thử tiếp cận trong Unity không kết thúc ở việc có slider và checkbox. Phải chứng minh người chơi **nhận được thông tin, thực hiện được hành động, hiểu kết quả và tiếp tục được** trên cả hành trình — kể cả khi thay ngôn ngữ, cỡ chữ, phụ đề, tương phản, chuyển động và phương thức nhập liệu. Dùng ma trận theo rủi ro, một settings owner xuyên scene, kiểm thử trên thiết bị đích và phản hồi người chơi thực tế để biến tùy chọn thành trải nghiệm dùng được.

## Tài liệu tham khảo và hướng dẫn đối chiếu

- [Unity Localization package](https://docs.unity3d.com/Packages/com.unity.localization@1.5/manual/index.html): string tables, locale selection, localized assets và cập nhật nội dung.
- [Unity TextMeshPro](https://docs.unity3d.com/Packages/com.unity.textmeshpro@3.0/manual/index.html): font assets, fallback, wrapping và UI text.
- [Unity Input System](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/index.html): Input Actions, control schemes, action maps và rebinding.
- [Unity UI (uGUI)](https://docs.unity3d.com/Manual/UISystem.html): Canvas, RectTransform và layout trong UI.
- [Unity Scripting API — PlayerPrefs](https://docs.unity3d.com/ScriptReference/PlayerPrefs.html): lưu giá trị cài đặt nhỏ, giới hạn và persistence.
- [Unity Scripting API — Application.isFocused](https://docs.unity3d.com/ScriptReference/Application-isFocused.html): focus/lifecycle và thao tác nhập liệu.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/index.html): EditMode/PlayMode tests và automation.
- [Xbox Accessibility Guidelines (XAG)](https://learn.microsoft.com/en-us/gaming/accessibility/guidelines): hướng dẫn thực hành và cân nhắc thiết kế/kiểm thử trò chơi.
- [Game Accessibility Guidelines](https://gameaccessibilityguidelines.com/): các mẫu rào cản/giải pháp theo lĩnh vực thị giác, thính giác, vận động và nhận thức.
- [W3C WCAG](https://www.w3.org/WAI/standards-guidelines/wcag/): nguồn tiêu chuẩn tiếp cận web để đối chiếu khi có phần liên quan, **không tự động chứng nhận toàn game**.

> **Lưu ý về phiên bản và phạm vi:** Unity UI Toolkit/uGUI, TextMeshPro, Localization, Input System, phụ đề và các accessibility bridges khác nhau theo **Unity Editor, package version, PC/Android và thiết bị nhập**. Tên UI/callback, khả năng screen reader và pipeline localization phải được xác minh trong **bản build thực**. Các phép tính và ngưỡng trong bài thực hành chỉ là dữ kiện dạy học; không được dùng thay nghiên cứu người dùng hoặc tiêu chuẩn nghiệm thu của sản phẩm.
