# Đánh giá khả năng quan sát, mất phương hướng và say chuyển động

> **Trọng tâm bài học:** Đánh giá camera bằng nhiệm vụ rõ ràng, chất lượng trình bày, quyền điều khiển và phản hồi tự nguyện thay vì một điểm tổng hợp. **Nguyên tắc cốt lõi:** Tách điều máy đo được khỏi điều người chơi nhận ra hoặc cảm nhận; luôn giữ quyền đổi thiết lập và dừng, báo cả dữ liệu thiếu lẫn giới hạn kết luận, không dùng telemetry để chẩn đoán hay chứng nhận an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vật thể nằm trong khung, vật thể đủ điều kiện quan sát và người chơi thực sự nhận ra thông tin.
2. Viết nhiệm vụ kiểm tra khả năng định hướng có điểm bắt đầu, tiêu chí thành công và quy tắc ghi nhận rõ ràng.
3. Đặt mẫu số đúng cho tỷ lệ quan sát, tỷ lệ hoàn thành và những lượt phải dừng sớm.
4. Thiết kế quyền giảm chuyển động, dừng và thoát trước khi mời người tham gia thử.
5. Phân tích nhật ký camera, nhiệm vụ và thời gian khung hình mà không biến chúng thành điểm sức khỏe.
6. Lập một quyết định sửa camera có bằng chứng, nêu giới hạn và xác nhận không làm hỏng các thiết lập hỗ trợ khác.

Camera đẹp khi xem đoạn giới thiệu chưa chắc là camera tốt khi phải tự tìm đường. Một cú xoay giúp khung cảnh trông sinh động có thể làm người chơi mất dấu cửa vừa đi qua. Góc nhìn rộng hơn đưa thêm vật thể vào ảnh nhưng làm biển chỉ dẫn nhỏ đi. Tắt rung giúp một người dễ theo dõi hơn, trong khi người khác vẫn cần giảm tốc độ quay hoặc bỏ chuyển động tự động.

Bài học này xây dựng một quy trình đánh giá camera cho trò chơi khám phá trên màn hình phẳng. Ta tách dữ liệu mà máy đo được, hành vi quan sát được và điều người tham gia tự nguyện phản hồi. Mục đích là tìm rào cản, sửa thiết kế và kiểm tra lại, không chẩn đoán bệnh, đo sức chịu đựng hay chứng nhận một cấu hình an toàn cho tất cả mọi người.

Ví dụ xuyên suốt là trò chơi chăm sóc khu vườn: người chơi tìm cổng có biểu tượng chiếc lá, đọc biển chỉ đường và mang bình tưới về nhà kính. Không có chiến đấu, chớp sáng hoặc yêu cầu cố chịu một hiệu ứng khó chịu. Chương trình cuối bài chỉ xử lý nhật ký giả lập bằng JavaScript; nó không hiển thị hình ảnh chuyển động và không thu dữ liệu của người thật.

## 1. Bối cảnh, phạm vi và kiến thức đầu vào

Cần biết vòng lặp cập nhật, thời gian khung hình, tọa độ thế giới/màn hình và ý nghĩa cơ bản của FOV, camera bám theo, vùng chết, che khuất. Không cần triển khai lại thuật toán camera hay có thiết bị theo dõi mắt.

Phạm vi không gồm thử nghiệm VR/XR, nghiên cứu lâm sàng, hướng dẫn điều trị hoặc phân tích an toàn chớp sáng chuyên biệt. Không lấy quy trình trên màn hình phẳng áp dụng nguyên xi cho kính đeo đầu. Kiểm tra chớp sáng là một công việc riêng, không thể thay bằng câu hỏi “có chóng mặt không”.

## 2. Năm câu hỏi không nên gộp thành một điểm

### 2.1. Camera có cung cấp thông tin không?

Máy có thể kiểm tra cổng đã được chiếu vào viewport, còn đủ diện tích, không bị tường hay HUD che. Đây là **điều kiện cung cấp thông tin**. Một cổng ở trong frustum nhưng chỉ rộng hai pixel không phải bằng chứng người chơi nhìn rõ biểu tượng.

Nên tách ít nhất ba trạng thái:

- **Có thể cần nhìn:** cổng thuộc nhiệm vụ đang mở.
- **Được trình bày đủ điều kiện kỹ thuật:** cổng hiện trong viewport, đủ kích thước theo tiêu chí dự án và không bị che theo phép đo đã chọn.
- **Đã được nhận ra:** người chơi có một phản hồi đúng, hoặc quan sát viên có bằng chứng hành vi theo quy ước trước.

Không suy “đã thấy” chỉ vì raycast không chạm vật cản. Raycast thường chỉ biểu diễn một đường; nó không tự kiểm tra toàn bộ biểu tượng, độ tương phản, lớp giao diện hay khả năng đọc.

### 2.2. Người chơi có hiểu vị trí và hướng đi không?

Người chơi có thể đọc rõ biển nhưng không biết biểu tượng trên đó liên quan đến cổng nào. Khả năng định hướng phụ thuộc cả camera, bố cục đường, mốc cố định, chỉ dẫn và kinh nghiệm điều khiển.

Một lần đi nhầm chưa đủ để kết luận camera gây mất phương hướng. Cần đánh dấu mốc thời gian và tìm sự kiện đi trước: camera tự xoay, mất mốc, đổi góc nhìn hay đơn giản là biển chưa rõ nghĩa.

### 2.3. Người chơi có điều khiển camera như mong đợi không?

Phải phân biệt điều khiển nhân vật với điều khiển góc nhìn. Có người không gặp khó khăn đọc cảnh nhưng thường xoay quá đà vì độ nhạy, đảo trục hoặc gia tốc. Ngược lại, camera tự bám có thể tước quyền giữ hướng nhìn mà người chơi đang cần.

Số lần bấm “đưa camera về sau nhân vật” là tín hiệu điều tra, không tự động là lỗi. Một lượt bấm chủ động để ngắm khu vườn khác với ba lần phải cứu góc nhìn sau khi camera bị cây che.

### 2.4. Trải nghiệm chuyển động có được người chơi chấp nhận không?

Đây là phản hồi cá nhân và quyền lựa chọn, không thể suy từ FPS, đường chạy hay số nhiệm vụ đúng. Không có phản hồi không đồng nghĩa không có khó chịu. Người chơi cũng có quyền không giải thích lý do dừng.

Trong bài, “say chuyển động” được dùng như tên một rào cản trải nghiệm có thể được người chơi mô tả. Bảng theo dõi không xác nhận nguyên nhân y khoa của bất kỳ phản ứng nào.

### 2.5. Hệ thống có trình bày chuyển động đều đặn không?

Thời gian khung hình không đều có thể làm bài kiểm tra camera bị nhiễu. Nhưng thời gian khung hình tốt không chứng minh người chơi thoải mái. Cũng không được dùng thời gian callback của CPU để khẳng định độ trễ từ nút bấm đến pixel đã được đo đầy đủ.

| Nhóm bằng chứng | Ví dụ đo hoặc ghi nhận | Không được suy ra chỉ từ dữ liệu đó |
|---|---|---|
| Hình học trình bày | Kích thước chiếu, tỷ lệ bị che, vị trí trên màn hình | Người chơi đã đọc và hiểu |
| Hành vi nhiệm vụ | Chọn đúng cổng, thời gian đến phản hồi, số lần quay về mốc | Tình trạng sức khỏe, năng lực cố định |
| Quyền điều khiển | Thay thiết lập, bấm recenter, giành quyền lại sau chuyển cảnh | Mọi lần can thiệp là lỗi |
| Phản hồi tự nguyện | Muốn giảm chuyển động, muốn dừng, không muốn trả lời | Chẩn đoán hoặc ngưỡng an toàn |
| Hiệu năng | Phân bố frame time với nguồn đo rõ ràng | GPU là thủ phạm, hoặc camera đã dễ chịu |

Một quyết định tốt thường cần nhiều cột cùng lúc. Không cộng chúng thành một “điểm camera” rồi để điểm cao che đi việc nút dừng không hoạt động.

## 3. Biến “nhìn thấy” thành một hợp đồng đo

### 3.1. Đơn vị và không gian tọa độ

Trước khi ghi log, xác định:

- Tọa độ chiếu thuộc viewport chơi, không gồm viền cửa sổ.
- Kích thước dùng pixel của ảnh chơi cuối cùng hay pixel nội bộ trước upscale.
- HUD có tính vào vùng che không, và kiểm tra ở bước nào.
- FOV đang ghi là ngang hay dọc, cùng tỷ lệ khung hình.
- Thời gian tính từ đầu lượt bằng cùng một đồng hồ; không trộn mốc tường của máy chủ với đồng hồ render.
- Phần nào là quan sát thực, phần nào là suy từ mô hình hoặc đánh dấu thủ công.

Trong ví dụ, `shortSidePx` là cạnh ngắn của hộp bao biểu tượng trong ảnh viewport cuối cùng. Ngưỡng 24 px chỉ là giả định của bài tập ở một viewport cố định. Nó không phải chuẩn đọc tối thiểu, không tự áp dụng cho chữ, màn hình khác hoặc người chơi khác.

Một biểu tượng có hộp bao 30 × 30 px nhưng nét chính chỉ còn một vệt mảnh vẫn có thể khó nhận ra. Phép đo hộp bao là bộ lọc kỹ thuật ban đầu; cần kiểm tra nội dung thực tế.

### 3.2. Tách cửa sổ nhiệm vụ khỏi toàn bộ lượt chơi

Giả sử nhiệm vụ mở ở 1.000 ms và hết cửa sổ kiểm tra ở 5.000 ms. Lượt chơi chạy đến 6.000 ms. Tỷ lệ quan sát phục vụ nhiệm vụ nên tính trong khoảng [1.000, 5.000), không chia cho toàn bộ sáu giây.

Quy ước khoảng nửa mở [a, b) giúp hai khoảng nối nhau không đếm trùng biên. Một phản hồi đúng tại đúng deadline vẫn được chấp nhận trong bài này; đây là quy ước sự kiện riêng, được viết rõ thay vì dựa vào làm tròn thời gian.

Đối với lượt dừng trước deadline, giữ cả:

- `plannedTaskMs`: cửa sổ nhiệm vụ theo kế hoạch.
- `observedTaskMs`: phần cửa sổ đã thực sự diễn ra trước khi dừng.
- `knownTaskMs`: phần thời gian có bản ghi trình bày hợp lệ.
- `unknownTaskMs`: phần đã diễn ra nhưng thiếu bản ghi.
- `usableTaskMs`: phần đã biết và đạt các điều kiện trình bày.

Không dùng thời gian sau khi dừng để giả lập tiếp trải nghiệm của người tham gia.

### 3.3. Tính theo thời lượng, không theo số dòng log

Tỷ lệ đếm số frame chỉ phù hợp khi ý nghĩa lấy mẫu và nhịp lấy mẫu đã được kiểm soát. Nếu một đoạn máy chạy nhanh được ghi nhiều dòng hơn đoạn chạy chậm, tỷ lệ số dòng có thể lệch khỏi tỷ lệ thời gian.

Với các khoảng quan sát không chồng lấn:

```text
knownTaskMs = tổng độ dài phần giao của mỗi khoảng đã ghi với cửa sổ đã diễn ra
usableTaskMs = tổng độ dài phần giao đạt tất cả điều kiện trình bày
coverage = knownTaskMs / observedTaskMs
usableOfKnown = usableTaskMs / knownTaskMs
unknownTaskMs = observedTaskMs - knownTaskMs
```

Nếu không có thời gian đã biết, `usableOfKnown` phải là `null` hoặc “chưa có dữ liệu”, không phải 0%. Nếu không có cửa sổ đã diễn ra, cả độ phủ thời gian cũng chưa xác định.

Có khoảng trống dữ liệu thì báo thêm giới hạn:

```text
cận dưới = usableTaskMs / observedTaskMs
cận trên = (usableTaskMs + unknownTaskMs) / observedTaskMs
```

Hai cận nói rằng phần chưa biết có thể đều không đạt hoặc đều đạt. Chúng **không phải khoảng tin cậy thống kê**. Độ phủ 50% mà `usableOfKnown` là 100% không đủ để nói toàn bộ lượt có khả năng quan sát 100%.

### 3.4. Đừng để một giá trị che mất nguyên nhân

Khi điều tra, giữ các nhánh không đạt riêng: ngoài khung, bị che, quá nhỏ, nằm sau HUD, chưa có dữ liệu. Một khoảng có thể vi phạm nhiều điều kiện cùng lúc. Nếu cộng tổng thời lượng từng nhánh, tổng có thể lớn hơn cửa sổ; cần chọn quy tắc gán nguyên nhân chính hoặc báo rõ các nhánh có giao nhau.

Chương trình minh họa chỉ tính điều kiện kết hợp:

`inView && unoccluded && shortSidePx >= minShortSidePx`

Nó không phân bổ nguyên nhân độc quyền, không tính độ tương phản và không giả làm hệ thống theo dõi mắt.

## 4. Đo mất phương hướng bằng nhiệm vụ có nghĩa

### 4.1. Chọn hành động có thể kiểm tra

“Đi dạo và cho ý kiến” có ích cho phát hiện mở nhưng khó so sánh. Hãy thêm một số nhiệm vụ cụ thể, không áp đặt việc phải chịu chuyển động:

- Từ bồn cây trung tâm, tìm cổng có biểu tượng chiếc lá.
- Sau khi đi qua một khúc rẽ, chỉ ra lối quay lại nhà kính.
- Mở bản đồ, đóng bản đồ rồi chọn đường đến giếng.
- Đổi từ góc nhìn bám theo sang góc nhìn người chơi điều khiển và xác nhận nhân vật đang hướng về đâu.
- Khi một vật trang trí tạm che nhân vật, dùng công cụ sẵn có để tiếp tục nhìn rõ mà không mất điều khiển.

Đưa hướng dẫn bằng định dạng người tham gia có thể sử dụng. Nếu phải đọc chữ nhỏ để hiểu nhiệm vụ, bài kiểm tra đã trộn lỗi giao diện vào lỗi camera.

### 4.2. Định nghĩa lỗi định hướng trước khi xem dữ liệu

Ví dụ quy tắc cho khu vườn:

- Một “chọn sai hướng” là kích hoạt một trong hai cổng không đúng sau khi đã có nhiệm vụ, không tính việc nhìn sang đó.
- Một “vòng quay không phục vụ nhiệm vụ” chỉ được ghi nếu quan sát viên có bằng chứng theo mẫu đã thống nhất; không suy ý định từ góc yaw.
- Một “mất mốc sau chuyển cảnh” là người chơi nói không biết đường về hoặc yêu cầu chỉ lại mốc, theo đúng hình thức ghi nhận đã được đồng ý.
- Một lần recenter được ghi như sự kiện trung tính. Chỉ gán nhãn “cứu camera” nếu có quy tắc và bằng chứng bổ sung.

Không đếm việc dừng để khám phá như thất bại. Không dùng deadline của bài thực hành để giới hạn quyền chơi thực tế của tất cả người dùng. Deadline ở đây phục vụ một phép so sánh thiết kế đã được định nghĩa; trò chơi có thể cho phép bỏ giới hạn thời gian.

### 4.3. Dùng cả mốc và lời giải thích của người chơi

Đánh dấu thời gian của chuyển cảnh, đổi FOV, camera tự xoay và lệnh recenter. Hỏi theo cách không dẫn dắt, chẳng hạn “Bạn đang tìm thông tin nào?” thay vì “Có phải camera quay làm bạn lạc không?”.

Có thể xem lại đoạn ghi hình nếu đã được đồng ý riêng. Người chơi không cần phải xem lại chuyển động họ không muốn xem. Một ảnh tĩnh hoặc bản đồ đánh dấu có thể đủ để xác nhận mốc đã mất.

Số lỗi giảm sau sửa camera là dấu hiệu đáng kiểm tra, không tự là bằng chứng nhân quả. Bản sửa có thể đồng thời làm đường sáng hơn, nhiệm vụ dễ hơn hoặc người chơi đã nhớ đường.

## 5. Thiết kế quyền giảm chuyển động trước khi đánh giá

[Xbox Accessibility Guideline 117](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-117-visual-distractions-motion) khuyến nghị khả năng tùy chỉnh các yếu tố như góc nhìn, chuyển động và độ nhạy camera; đây là cơ sở để rà soát quyền điều khiển chuyển động, không phải bảng chọn một FOV chung cho mọi người.

Trong nguyên mẫu khu vườn, ta đề xuất các lựa chọn thiết kế sau. Đây là các lựa chọn của ca học tập, không phải tuyên bố rằng mọi trò chơi phải dùng cùng danh sách hoặc cùng giá trị.

| Quyền cần kiểm tra | Hành vi mong đợi trong nguyên mẫu | Cách xác minh không cần gây khó chịu |
|---|---|---|
| Tắt rung trang trí | Không còn offset rung được cộng vào góc nhìn | Test số học offset bằng 0, xem trạng thái debug |
| Tắt nhấp nhô/đung đưa phụ | Di chuyển nhân vật không bắt buộc kéo theo lớp dao động | So sánh transform gốc và transform trình bày |
| Giảm/tắt camera tự xoay | Không tự giành hướng nhìn trong lúc người chơi đang quan sát | Kiểm tra quyền ưu tiên đầu vào |
| Điều chỉnh tốc độ camera | Giá trị được áp dụng và lưu, không nhân đôi với độ nhạy hệ điều hành | Kịch bản đầu vào đã ghi |
| Chọn FOV phù hợp | Ghi rõ trục và cho xem trước do người chơi chủ động bật | Kiểm tra số chiếu, dùng ảnh tĩnh trước |
| Đổi cách chuyển cảnh | Có lựa chọn ít chuyển động hơn mà không mất mốc cần thiết | Kiểm tra điểm đến, hướng nhân vật, landmark |
| Tắt hiệu ứng mờ chuyển động | Tắt đúng hiệu ứng, không chỉ đổi nhãn | Kiểm tra pipeline hoặc ảnh so sánh kỹ thuật |
| Dừng/thoát và đổi thiết lập | Truy cập được trước và trong lượt thử | Duyệt toàn bộ bằng phương thức nhập dự kiến |

**Giảm chuyển động không đồng nghĩa bỏ mọi chuyển động thiết yếu.** Nếu bỏ một cú lia giới thiệu thì thông tin về cổng vừa mở phải được cung cấp bằng cách khác: biểu tượng tĩnh, âm báo có nội dung tương đương hoặc nhật ký nhiệm vụ phù hợp. Không buộc người chơi chọn giữa dễ chịu hơn và hiểu luật chơi.

[WCAG 2.2, mục giải thích SC 2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) đề cập quyền tắt chuyển động không thiết yếu do tương tác trên web. Có thể tham khảo nguyên tắc này cho giao diện và chuyển cảnh; nó không tự chứng nhận toàn bộ trò chơi native tuân thủ WCAG hay giải quyết mọi chuyển động gameplay.

Đối với bản web, `prefers-reduced-motion` là tín hiệu người dùng đã yêu cầu giảm chuyển động không thiết yếu. `no-preference` không phải lời mời bật hiệu ứng mạnh nhất. Áp dụng lựa chọn này theo chính sách sản phẩm rõ ràng, vẫn để người chơi điều chỉnh trong trò chơi và giữ lựa chọn đã lưu. Không suy tình trạng sức khỏe hoặc gửi giá trị sở thích lên máy chủ chỉ vì có thể đọc được. Định nghĩa hai giá trị nằm trong [Media Queries Level 5](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion); khi triển khai, kiểm tra hỗ trợ của runtime thực tế.

FOV không phải nút “càng lớn càng tốt”. Nó thay đổi lượng cảnh và kích thước chiếu; cần xét cả khoảng cách xem và màn hình. [Game Accessibility Guidelines về tùy chỉnh FOV](https://gameaccessibilityguidelines.com/if-the-game-uses-field-of-view-3d-engine-only-allow-a-means-for-it-to-be-adjusted/) là một tham khảo cho quyền điều chỉnh, không đưa ra con số bảo đảm phù hợp với từng cá nhân.

## 6. Quy trình thử tự nguyện và có thể dừng

Sơ đồ dưới đây là luồng ra quyết định của nhóm phát triển, không phải một chuỗi thử mà mọi người phải hoàn thành. Nhánh dừng kết thúc phần thử ngay, không quay vòng để thuyết phục thử lại; chỉ giữ phần dữ liệu được phép giữ và báo rõ giới hạn.

```mermaid
flowchart TD
    A["Kiểm tra kỹ thuật thiết lập và đường thoát"] --> B{"Các quyền điều khiển hoạt động?"}
    B -->|Chưa| C["Sửa lỗi, chưa mời người tham gia"]
    C --> A
    B -->|Đạt| D["Giải thích nhiệm vụ, dữ liệu và quyền từ chối"]
    D --> E{"Người tham gia tự nguyện bắt đầu?"}
    E -->|Không| F["Kết thúc, không gây sức ép"]
    E -->|Có| G["Chạy nhiệm vụ với thiết lập đã chọn"]
    G --> H{"Muốn dừng hoặc không thoải mái?"}
    H -->|Có| I["Dừng phần thử, hỗ trợ thoát và ghi phần được phép"]
    H -->|Không| J{"Đổi thiết lập hoặc đã hết cửa sổ?"}
    J -->|Đổi thiết lập| K["Đánh dấu đoạn điều kiện mới"]
    K -->|Chỉ khi vẫn tự nguyện tiếp tục| G
    J -->|Chưa hết và vẫn muốn tiếp tục| G
    J -->|Đã hết| L["Chốt trạng thái nhiệm vụ và độ phủ dữ liệu"]
    I --> M["Báo số bắt đầu, dừng, khoảng thiếu và giới hạn"]
    L --> M
    M --> N["Chọn bản sửa và kiểm tra kỹ thuật lại"]
```

Có thể kết thúc ngay cả trước khi bắt đầu; khi không có lượt nhiệm vụ thì không tạo một lượt thành công hay thất bại giả. Với lượt đã bắt đầu, lý do kết thúc và kết quả nhiệm vụ là hai trường riêng: dừng sau một phản hồi sai không xóa phản hồi đó, còn dừng trước deadline khi chưa phản hồi không được biến thành sai hoặc 0 ms.

### 6.1. Loại bỏ rủi ro không cần thiết trước lượt thử

Trước khi mời người tham gia:

1. Kiểm tra kỹ thuật các tùy chọn giảm chuyển động bằng dữ liệu và test tự động.
2. Kiểm tra nút dừng, thoát, pause và đường về menu bằng các phương thức nhập liên quan.
3. Cho phép cấu hình trước khi cảnh chuyển động bắt đầu, không đặt menu hỗ trợ sau một đoạn mở đầu bắt buộc.
4. Mô tả trước loại nhiệm vụ, những chuyển động có thể xuất hiện và quyền từ chối.
5. Không tạo cấu hình cố ý gây khó chịu để “đo ngưỡng”; không yêu cầu chơi lâu hơn để dữ liệu đủ đẹp.
6. Không xem cảnh báo đầu màn hình là thay thế cho việc sửa nội dung.

Nhạy cảm với chớp sáng là phạm vi kiểm tra riêng. [XAG 118](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-118-photosensitivity) ưu tiên tránh nội dung có thể gây phản ứng bất lợi thay vì chỉ dựa vào cảnh báo. Bài này không hướng dẫn tạo kích thích để thử trên người; hãy kiểm tra nội dung và dùng quy trình chuyên trách thích hợp trước thử nghiệm có người tham gia.

### 6.2. Lời mời và quyền kiểm soát

Một lời giải thích ngắn cho ca học tập:

> Chúng tôi đang kiểm tra camera và chỉ dẫn, không kiểm tra khả năng của bạn. Bạn có thể đổi thiết lập, bỏ nhiệm vụ, tạm dừng hoặc kết thúc bất cứ lúc nào, không cần nêu lý do. Nếu thấy không thoải mái, hãy dừng; không cần hoàn thành lượt để giúp chúng tôi. Việc ghi hình hoặc ghi phản hồi sẽ được hỏi riêng.

Không yêu cầu người tham gia khai chẩn đoán. Chỉ hỏi sở thích và nhu cầu cần thiết cho trải nghiệm mà họ muốn thử, theo cách tự nguyện. Mã phiên tạm thời giúp tách log khỏi danh tính nhưng không tự làm dữ liệu thành vô danh nếu còn có thể liên kết lại.

Nếu tổ chức làm nghiên cứu chính thức hoặc thu dữ liệu nhạy cảm, cần quy trình đạo đức, bảo mật và chuyên môn phù hợp. Một bảng checklist trong bài học không thay thế các yêu cầu đó.

### 6.3. Trong lượt và khi dừng

Bắt đầu với thiết lập người tham gia lựa chọn, có thể là cấu hình ít chuyển động. Chỉ thử tùy chọn khác khi họ chủ động đồng ý và vẫn muốn tiếp tục. Không coi một thứ tự A rồi B bắt buộc là yêu cầu khoa học cao hơn quyền dừng.

Khi họ muốn dừng hoặc biểu thị không thoải mái:

- Ngừng phần thử chuyển động và hỗ trợ thoát/pause theo lựa chọn của họ.
- Không yêu cầu làm lại sự kiện để quay được bằng chứng.
- Không gây sức ép thử tiếp “một chút nữa” hoặc đưa ra khẳng định rằng một cấu hình khác chắc chắn không gây khó chịu.
- Ghi lượt đã dừng và phần dữ liệu được phép giữ; lý do có thể là “không cung cấp”.
- Không chấm thất bại hay quy trách nhiệm cho người tham gia.

Bài này không đưa hướng dẫn y tế. Nếu có vấn đề sức khỏe, người phụ trách cần tuân theo quy trình hỗ trợ thích hợp, không dùng công cụ đo camera để chẩn đoán.

### 6.4. Thiết kế so sánh mà không buộc thử cả hai bản

Với đánh giá khám phá nhỏ, có thể dùng nhóm độc lập hoặc để người tham gia tự chọn những cấu hình họ chấp nhận. Báo rõ hạn chế chọn mẫu. Nếu có so sánh trong cùng người, dùng đường đi tương đương và xem xét ảnh hưởng thứ tự, nhưng không bắt người đã dừng phải quay lại hoàn thành cặp.

Một nhóm thích cấu hình giảm chuyển động không phải “dữ liệu ngoại lệ” cần loại đi. Thiết kế sản phẩm có thể cần nhiều lựa chọn, thay vì tìm đúng một cấu hình thắng trung bình.

## 7. Sản phẩm mẫu: đánh giá biển cổng trong khu vườn

### 7.1. Câu hỏi, đầu vào và đầu ra

Nhóm phát triển nghi ngờ camera A khiến biểu tượng chiếc lá khó theo dõi khi đi qua một bụi cây và khi camera lùi ra. Camera B giữ biểu tượng lớn hơn trong cửa sổ nhiệm vụ. Câu hỏi đầu tiên là **dữ liệu kỹ thuật có phản ánh đúng khác biệt trình bày không**, chưa phải “B có làm mọi người thoải mái hơn không?”.

Đầu vào giả lập:

- Mỗi lượt dự kiến 6.000 ms.
- Nhiệm vụ chọn đúng cổng mở ở 1.000 ms, deadline 5.000 ms.
- Điều kiện đủ trình bày của bài: trong khung, không bị che, cạnh ngắn ít nhất 24 px.
- Các khoảng quan sát hợp lệ không chồng lấn; khoảng không có dữ liệu giữ là chưa biết.
- Nhật ký phản hồi ghi thời điểm và đúng/sai.
- Nhật ký có lý do kết thúc, số lỗi định hướng do giả lập và số lần recenter.
- Các frame giả lập dài 20 ms; dữ liệu này không phải benchmark máy thật.

Đầu ra cần tạo:

1. Bảng thời lượng đã biết, chưa biết và đủ trình bày cho từng lượt.
2. Trạng thái nhiệm vụ, không đánh đồng dừng sớm với phản hồi sai.
3. Độ trễ chỉ cho những phản hồi đúng đúng hạn.
4. Bảng số lượt bắt đầu, lượt thành công và lượt bị kiểm duyệt theo nghĩa phân tích dữ liệu.
5. Ghi chú giới hạn: các số này không cho kết luận sức khỏe hoặc suy rộng cho người chơi thật.

Ở đây **censored**, dịch là “chưa quan sát được kết quả do lượt bị kết thúc trước hạn”, không có nghĩa xóa lượt hoặc che giấu dữ liệu. Để tránh nhầm, báo cả số lượt này bằng chữ trong kết luận.

### 7.2. Ba nhật ký độc lập

| Lượt giả lập | Khoảng trình bày trong cửa sổ nhiệm vụ | Phản hồi và kết thúc | Kỳ vọng |
|---|---|---|---|
| SIM-A1 | 1.000–2.000 bị che; 2.000–4.000 đủ điều kiện; 4.000–5.000 quá nhỏ | Đúng tại 4.000; hoàn tất ở 6.000 | Đủ 2.000/4.000 ms, độ trễ 3.000 ms |
| SIM-B1 | 1.000–5.000 đủ điều kiện | Đúng tại 3.000; hoàn tất ở 6.000 | Đủ 4.000/4.000 ms, độ trễ 2.000 ms |
| SIM-B2 | 1.000–2.000 đủ điều kiện; 2.000–2.500 thiếu log | Không có phản hồi; dừng ở 2.500 với lý do giả lập discomfort | Chưa có kết quả nhiệm vụ; giữ khoảng trống 500 ms |

SIM-B2 là dữ liệu tổng hợp để kiểm tra cách xử lý dừng, **không phải kế hoạch làm ai khó chịu sau 2,5 giây**. Cả ba dòng đều do ta tạo để học lập trình và không đại diện cho ba người đã được khảo sát.

### 7.3. Vì sao thiết kế phép đo như vậy?

- **Cửa sổ nhiệm vụ cố định:** loại thời gian người chơi chưa được giao tìm cổng khỏi mẫu số trình bày; không thưởng cho camera chỉ hiện cổng rất lâu sau deadline.
- **Khoảng thời gian tường minh:** không cho nhịp ghi log làm lệch tỷ lệ; chia một khoảng thành nhiều dòng không được đổi kết quả.
- **Giữ dừng sớm riêng:** không gán thời gian phản hồi bằng 0 và không loại lượt khỏi báo cáo bắt đầu.
- **Giữ khoảng chưa biết:** không cho lỗi telemetry biến thành ưu điểm hoặc khuyết điểm chắc chắn của camera.
- **Không tạo điểm thoải mái tổng hợp:** phản hồi khó chịu và khả năng quan sát có ý nghĩa khác nhau; số liệu kỹ thuật không có quyền phủ quyết yêu cầu dừng.

### 7.4. Các nhánh ngoại lệ

Nếu bản ghi trùng thời gian hoặc ngoài phạm vi lượt, chương trình báo lỗi thay vì âm thầm cộng hai lần. Nếu thiếu toàn bộ frame time, p95 là `null`; nếu có một khoảng không có dữ liệu quan sát, khoảng đó vẫn nằm trong phần đã diễn ra nhưng chưa biết. Nếu phản hồi đến sau deadline thì là `late`, không biến thành thành công chỉ vì cuối cùng đã chọn đúng.

Nếu lượt dừng trước khi nhiệm vụ mở, thời gian nhiệm vụ đã diễn ra bằng 0, kết quả là chưa quan sát đủ; không chia cho 0. Nếu lượt đã qua hết deadline mà không có phản hồi, kết quả là `no_response`, khác với dừng trước deadline.

## 8. Hợp đồng nhật ký và giới hạn của telemetry

### 8.1. Dữ liệu tối thiểu

Mỗi lượt có một mã tạm, mã cấu hình, thời lượng kế hoạch/thực tế, lý do kết thúc, một nhiệm vụ, các khoảng trình bày và các frame đã đo. Phiên bản build, mức đồ họa, độ phân giải, loại đầu vào và thiết lập camera cũng cần được lưu trong hồ sơ thử thật; chương trình tối giản không triển khai toàn bộ hệ thống lưu trữ.

Log không cần tên thật, email, chẩn đoán, hình ảnh khuôn mặt hay âm thanh phòng để trả lời câu hỏi trong ví dụ. Nếu cần liên kết nhiều lượt, đặt mục đích và thời hạn lưu rõ ràng, không tự thu thêm vì “có thể hữu ích”.

Một thay đổi thiết lập giữa lượt phải mở một đoạn điều kiện mới hoặc đánh dấu lượt hỗn hợp. Không tiếp tục gắn nhãn A cho nửa sau đã dùng cấu hình B.

### 8.2. Ghi chuyển động camera ở tầng đúng

Khi cần điều tra thêm, có thể ghi riêng:

- Transform camera logic trước hiệu ứng.
- Transform trình bày sau rung/dao động.
- Loại chuyển tiếp và chủ sở hữu điều khiển.
- Yêu cầu đầu vào đã chuẩn hóa theo thời gian.
- Trạng thái vật cản và lý do co khoảng cách.
- Các mốc quan trọng đang được trình bày.

Độ thay đổi yaw giữa hai mẫu phải xử lý góc quấn và độ trễ lấy mẫu. Ví dụ từ 179° sang −179° có thể là quay 2°, không phải 358°. Tốc độ quay trung bình thấp vẫn có thể chứa một bước nhảy ngắn. Tuy vậy, đừng đặt một ngưỡng tốc độ góc rồi gọi nó là ngưỡng sức khỏe an toàn; đó chỉ có thể là giới hạn kỹ thuật dự án đã chọn để điều tra.

### 8.3. Thời gian khung hình không phải một con số FPS chung

Lưu nguồn đo: khoảng giữa hai lần trình bày dự kiến, CPU frame, GPU timestamp hay một phương thức khác. Mỗi loại trả lời câu hỏi khác nhau. Trong web, [Performance Timeline](https://www.w3.org/TR/performance-timeline/) cung cấp cơ chế lưu và quan sát mục thời gian hiệu năng; nó không tự biến một phép đo JavaScript thành thời điểm photon xuất hiện trên màn hình.

Đo ở môi trường đại diện, tránh so hai cấu hình trên hai máy khác nhau rồi quy mọi khác biệt cho camera. Giữ hitches và thay đổi focus của ứng dụng trong log; có thể phân loại theo quy tắc trước, không xóa các frame chậm chỉ để trung bình đẹp hơn.

Chương trình dùng p95 theo **nearest-rank**: sắp tăng dần, lấy phần tử thứ `ceil(0,95 × n)` với vị trí đếm từ 1. Với bốn mẫu, p95 là mẫu lớn nhất theo quy ước này. Đây là thống kê của mẫu đã ghi, không suy ra chất lượng toàn bộ phiên nếu độ phủ thấp.

## 9. Ví dụ chạy được: phân tích nhật ký giả lập

Lưu đoạn sau thành `camera-evaluation.cjs` trên máy học tập và chạy `node camera-evaluation.cjs` với Node.js có hỗ trợ JavaScript hiện đại. Không cần gói ngoài, trình duyệt hay engine.

Các timestamp của ví dụ là số nguyên mili giây để hợp đồng và bài tập dễ đối chiếu. Khi tích hợp nguồn timestamp số thực, cần chọn chính sách chính xác thời gian thay vì tự làm tròn từng khoảng một cách thiếu nhất quán.

Đoạn mã cố ý từ chối dữ liệu sai cấu trúc và giữ các khoảng trống là chưa biết. Hàm `analyzeTrial` kiểm tra một lượt; `summarize` nhóm các lượt độc lập theo cấu hình. Không có trường `safe` hoặc điểm chẩn đoán.

```javascript
"use strict";
let checks = 0;
function check(ok, label) {
  checks++;
  if (!ok) throw new Error(label);
}
function rejects(fn, label) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  check(failed, label);
}
function integer(x, name, min = 0) {
  if (!Number.isSafeInteger(x) || x < min) throw new Error(name);
}
function finitePositive(x, name) {
  if (!Number.isFinite(x) || x <= 0) throw new Error(name);
}
function ratio(n, d) { return d === 0 ? null : n / d; }
function overlap(a, b, c, d) {
  return Math.max(0, Math.min(b, d) - Math.max(a, c));
}
function nearestRank(values, q) {
  if (!(q > 0 && q <= 1)) throw new Error("quantile");
  if (values.length === 0) return null;
  if (values.some(x => !Number.isFinite(x))) throw new Error("values");
  const s = [...values].sort((a, b) => a - b);
  return s[Math.ceil(q * s.length) - 1];
}
function median(values) {
  if (values.length === 0) return null;
  const s = [...values].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}
function analyzeTrial(t, minShortSidePx = 24) {
  finitePositive(minShortSidePx, "minShortSidePx");
  if (typeof t.id !== "string" || t.id.length === 0 ||
      typeof t.condition !== "string" || t.condition.length === 0) {
    throw new Error("id/condition");
  }
  integer(t.plannedEndMs, "plannedEndMs", 1);
  integer(t.endMs, "endMs", 1);
  if (t.endMs > t.plannedEndMs) throw new Error("end after plan");
  const reasons = ["complete", "discomfort", "withdraw", "technical"];
  if (!reasons.includes(t.endReason)) throw new Error("endReason");
  if (t.endReason === "complete" && t.endMs !== t.plannedEndMs) {
    throw new Error("inconsistent completion");
  }
  const task = t.task;
  integer(task.openMs, "openMs");
  integer(task.deadlineMs, "deadlineMs", 1);
  if (!(task.openMs < task.deadlineMs &&
        task.deadlineMs <= t.plannedEndMs)) throw new Error("task window");
  if (task.responseMs === null) {
    if (task.correct !== null) throw new Error("answer without response");
  } else {
    integer(task.responseMs, "responseMs");
    if (task.responseMs < task.openMs || task.responseMs > t.endMs ||
        typeof task.correct !== "boolean") throw new Error("response");
  }
  integer(t.orientationErrors, "orientationErrors");
  integer(t.recenterCount, "recenterCount");
  if (!Array.isArray(t.view) || !Array.isArray(t.frames)) {
    throw new Error("arrays");
  }
  const observedTaskMs = Math.max(
    0, Math.min(task.deadlineMs, t.endMs) - task.openMs
  );
  let knownTaskMs = 0, usableTaskMs = 0, lastEnd = 0;
  for (const v of t.view) {
    integer(v.fromMs, "view.fromMs");
    integer(v.toMs, "view.toMs", 1);
    if (v.fromMs < lastEnd || v.fromMs >= v.toMs ||
        v.toMs > t.endMs) throw new Error("view order/range");
    if (typeof v.inView !== "boolean" ||
        typeof v.unoccluded !== "boolean" ||
        !Number.isFinite(v.shortSidePx) || v.shortSidePx < 0) {
      throw new Error("view payload");
    }
    lastEnd = v.toMs;
    const dt = overlap(v.fromMs, v.toMs,
                       task.openMs, Math.min(task.deadlineMs, t.endMs));
    knownTaskMs += dt;
    if (v.inView && v.unoccluded && v.shortSidePx >= minShortSidePx) {
      usableTaskMs += dt;
    }
  }
  let measuredFrameMs = 0, lastFrameEnd = 0;
  const frameDurations = [];
  for (const f of t.frames) {
    integer(f.endMs, "frame.endMs", 1);
    integer(f.durationMs, "frame.durationMs", 1);
    const start = f.endMs - f.durationMs;
    if (start < lastFrameEnd || f.endMs > t.endMs) {
      throw new Error("frame order/range");
    }
    lastFrameEnd = f.endMs;
    measuredFrameMs += f.durationMs;
    frameDurations.push(f.durationMs);
  }
  let outcome;
  if (task.responseMs !== null) {
    outcome = task.responseMs > task.deadlineMs ? "late"
      : task.correct ? "success" : "wrong";
  } else {
    outcome = t.endMs < task.deadlineMs ? "censored" : "no_response";
  }
  const unknownTaskMs = observedTaskMs - knownTaskMs;
  check(unknownTaskMs >= 0, "nonnegative unknown");
  check(usableTaskMs <= knownTaskMs, "usable subset");
  return {
    id: t.id,
    condition: t.condition,
    endReason: t.endReason,
    outcome,
    plannedTaskMs: task.deadlineMs - task.openMs,
    observedTaskMs, knownTaskMs, unknownTaskMs, usableTaskMs,
    coverage: ratio(knownTaskMs, observedTaskMs),
    usableOfKnown: ratio(usableTaskMs, knownTaskMs),
    usableLowerBound: ratio(usableTaskMs, observedTaskMs),
    usableUpperBound: ratio(usableTaskMs + unknownTaskMs, observedTaskMs),
    correctLatencyMs: outcome === "success"
      ? task.responseMs - task.openMs : null,
    orientationErrors: t.orientationErrors,
    recenterCount: t.recenterCount,
    frameCount: frameDurations.length,
    frameCoverage: measuredFrameMs / t.endMs,
    frameP95Ms: nearestRank(frameDurations, 0.95)
  };
}
function summarize(rows) {
  const byCondition = new Map();
  for (const r of rows) {
    if (!byCondition.has(r.condition)) byCondition.set(r.condition, []);
    byCondition.get(r.condition).push(r);
  }
  return [...byCondition].map(([condition, xs]) => {
    const successes = xs.filter(x => x.outcome === "success");
    const censored = xs.filter(x => x.outcome === "censored").length;
    const discomfortStops = xs.filter(
      x => x.endReason === "discomfort"
    ).length;
    return {
      condition, started: xs.length, successes: successes.length,
      censored, discomfortStops,
      successOfStarted: successes.length / xs.length,
      successOfResolved: ratio(successes.length, xs.length - censored),
      medianCorrectLatencyMs: median(
        successes.map(x => x.correctLatencyMs)
      )
    };
  });
}
function framesUntil(endMs) {
  const frames = [];
  for (let end = 20; end <= endMs; end += 20) {
    frames.push({endMs: end, durationMs: 20});
  }
  return frames;
}
function view(fromMs, toMs, inView, unoccluded, shortSidePx) {
  return {fromMs, toMs, inView, unoccluded, shortSidePx};
}
const trials = [
  {
    id: "SIM-A1", condition: "A", plannedEndMs: 6000, endMs: 6000,
    endReason: "complete", orientationErrors: 2, recenterCount: 3,
    task: {openMs: 1000, deadlineMs: 5000,
           responseMs: 4000, correct: true},
    view: [
      view(1000, 2000, true, false, 24),
      view(2000, 4000, true, true, 24),
      view(4000, 5000, true, true, 12)
    ],
    frames: framesUntil(6000)
  },
  {
    id: "SIM-B1", condition: "B", plannedEndMs: 6000, endMs: 6000,
    endReason: "complete", orientationErrors: 0, recenterCount: 1,
    task: {openMs: 1000, deadlineMs: 5000,
           responseMs: 3000, correct: true},
    view: [view(1000, 5000, true, true, 24)],
    frames: framesUntil(6000)
  },
  {
    id: "SIM-B2", condition: "B", plannedEndMs: 6000, endMs: 2500,
    endReason: "discomfort", orientationErrors: 0, recenterCount: 0,
    task: {openMs: 1000, deadlineMs: 5000,
           responseMs: null, correct: null},
    view: [view(1000, 2000, true, true, 24)],
    frames: framesUntil(2500)
  }
];
const rows = trials.map(t => analyzeTrial(t));
check(rows[0].coverage === 1, "A complete coverage");
check(rows[0].usableOfKnown === 0.5, "A usable");
check(rows[0].correctLatencyMs === 3000, "A latency");
check(rows[1].usableOfKnown === 1, "B usable");
check(rows[1].correctLatencyMs === 2000, "B latency");
check(rows[2].outcome === "censored", "stop is censored");
check(rows[2].observedTaskMs === 1500, "clipped observation");
check(rows[2].unknownTaskMs === 500, "gap retained");
check(rows[2].usableLowerBound === 2 / 3, "lower bound");
check(rows[2].usableUpperBound === 1, "upper bound");
check(rows[2].correctLatencyMs === null, "not zero latency");
const totals = summarize(rows);
check(totals[1].started === 2 && totals[1].censored === 1, "B denominator");
check(totals[1].successOfStarted === 0.5, "all started");
check(totals[1].successOfResolved === 1, "resolved only");
check(totals[1].discomfortStops === 1, "keep stop count");
check(totals[1].medianCorrectLatencyMs === 2000, "no imputation");
check(nearestRank([], 0.95) === null, "empty p95");
check(nearestRank([40, 10, 30, 20], 0.95) === 40, "p95 rank");
check(median([1, 9]) === 5, "even median");
check(median([]) === null, "empty median");
check(summarize([]).length === 0, "empty grouping");
const clone = x => JSON.parse(JSON.stringify(x));
let bad = clone(trials[0]);
bad.view[1].fromMs = 1500;
rejects(() => analyzeTrial(bad), "overlapping view rejected");
bad = clone(trials[0]); bad.task.correct = null;
rejects(() => analyzeTrial(bad), "missing correctness rejected");
bad = clone(trials[0]); bad.frames[0].durationMs = 21;
rejects(() => analyzeTrial(bad), "negative frame start rejected");
bad = clone(trials[0]); bad.view[0].shortSidePx = NaN;
rejects(() => analyzeTrial(bad), "NaN rejected");
bad = clone(trials[2]); bad.endReason = "complete";
rejects(() => analyzeTrial(bad), "false completion rejected");
bad = clone(trials[0]); bad.task.responseMs = 900;
rejects(() => analyzeTrial(bad), "response before task rejected");
bad = clone(trials[0]); bad.view = [];
check(analyzeTrial(bad).usableOfKnown === null, "no known visibility");
bad = clone(trials[0]); bad.task.responseMs = 5001;
check(analyzeTrial(bad).outcome === "late", "late response");
bad = clone(trials[0]); bad.task.responseMs = null; bad.task.correct = null;
check(analyzeTrial(bad).outcome === "no_response", "expired no response");
bad = clone(trials[0]); bad.task.correct = false;
check(analyzeTrial(bad).outcome === "wrong", "wrong response");
bad = clone(trials[0]); bad.frames = [];
check(analyzeTrial(bad).frameP95Ms === null, "no frame samples");
for (let split = 1001; split < 5000; split += 37) {
  const t = clone(trials[1]);
  t.view = [view(1000, split, true, true, 24),
            view(split, 5000, true, true, 24)];
  const r = analyzeTrial(t);
  check(r.usableTaskMs === 4000 && r.coverage === 1,
        "interval splitting invariance");
}
console.log(JSON.stringify({
  trials: rows.map(r => ({
    id: r.id, outcome: r.outcome, knownMs: r.knownTaskMs,
    usableMs: r.usableTaskMs, unknownMs: r.unknownTaskMs,
    correctLatencyMs: r.correctLatencyMs
  })),
  groups: totals,
  checks
}, null, 2));
```

### 9.1. Kết quả cần đối chiếu

Đầu ra JSON có các giá trị chính:

| Lượt | Kết quả | Biết trình bày | Đủ điều kiện | Chưa biết | Độ trễ phản hồi đúng |
|---|---|---:|---:|---:|---:|
| SIM-A1 | success | 4.000 ms | 2.000 ms | 0 ms | 3.000 ms |
| SIM-B1 | success | 4.000 ms | 4.000 ms | 0 ms | 2.000 ms |
| SIM-B2 | censored | 1.000 ms | 1.000 ms | 500 ms | null |

Nhóm A có 1 lượt bắt đầu, 1 thành công, không có lượt chưa quan sát đủ kết quả. Nhóm B có 2 lượt bắt đầu, 1 thành công, 1 lượt chưa quan sát đủ và 1 lần kết thúc mang lý do giả lập `discomfort`. Độ trễ trung vị của những phản hồi đúng trong nhóm B là 2.000 ms, chỉ từ một giá trị.

Bộ chạy tự kiểm tra in `"checks": 375`. Số này gồm cả kiểm tra bất biến bên trong `analyzeTrial` và các xác nhận trong harness, không phải 375 người, 375 tình huống người dùng độc lập hay chứng nhận chất lượng.

Dữ liệu frame time đều là 20 ms do hàm tạo dữ liệu tổng hợp sinh ra. Các lượt có độ phủ frame bằng 1 và p95 bằng 20 ms; đây không phải kết quả đo GPU hoặc kết quả chạy trò chơi thật.

### 9.2. Những chi tiết bảo vệ kết luận

**Không sửa dữ liệu sai theo cách im lặng.** Hai khoảng nhìn chồng nhau có thể làm thời gian đã biết vượt thời gian đã diễn ra. Hàm từ chối đầu vào này. Bộ thu log thật nên ghi lỗi và giữ bản gốc có kiểm soát để sửa pipeline, không chuyển lỗi thành một con số đã “làm sạch” không truy được.

**Không nhân bản frame để lấp khoảng trống.** Các frame có khoảng thời gian và kết thúc tường minh. Nếu thiếu mẫu, `frameCoverage` giảm. Không dùng một frame cũ để khẳng định đoạn chưa ghi tiếp theo cũng mượt.

**Không biến dừng thành phản hồi cực nhanh.** `null` có nghĩa không có độ trễ phản hồi đúng. Đưa nó thành 0 ms sẽ làm cấu hình có nhiều người dừng trông nhanh hơn. Ngôn ngữ hay thư viện thống kê có thể tự ép `null` thành số; giữ kiểu dữ liệu đến tận bước xuất báo cáo.

**Không để việc chia log đổi kết quả.** Vòng lặp cuối chia cùng một khoảng đủ điều kiện thành hai phần ở nhiều vị trí. Tổng thời lượng không được đổi. Đây là tính chất quan trọng hơn việc chỉ kiểm tra đúng ba dòng ví dụ.

**Không gọi mọi dừng là censored.** Nếu đã có phản hồi sai trước khi dừng, kết quả nhiệm vụ đã biết là sai. Nếu deadline đã qua mà không phản hồi, kết quả là không phản hồi trong cửa sổ đã định. `endReason` vẫn được giữ riêng ở cả hai trường hợp để không mất thông tin kết thúc.

### 9.3. Giới hạn cố ý của mô hình

Bộ phân tích không:

- Tự biết một biểu tượng đã được đọc hoặc một người đang nhìn vào vùng nào.
- Kiểm tra màu, độ tương phản, khoảng cách xem, âm thanh hoặc sự rõ nghĩa của hình.
- Tách nhiều nhiệm vụ trong một phiên; khi mở rộng, mỗi nhiệm vụ cần ID và quy tắc cửa sổ riêng.
- Kiểm tra toàn bộ chính sách đồng ý, bảo mật, xoá dữ liệu hoặc quyền truy cập.
- Ước lượng quan hệ nhân quả, độ tin cậy nghiên cứu hay chất lượng sức khỏe.
- Mô phỏng cảm nhận chuyển động, chạy camera, render đồ họa hoặc kiểm tra thiết bị thật.

Chính sự giới hạn này làm bài học dễ kiểm tra: ta biết chương trình tính gì và những câu hỏi nào phải dùng bằng chứng khác.

## 10. Đọc kết quả mà không chọn nhầm “bản thắng”

### 10.1. Kết luận được phép với dữ liệu giả lập

Có thể nói:

> Trong nhật ký tổng hợp, SIM-B1 cung cấp biểu tượng đủ điều kiện trong 4.000/4.000 ms, còn SIM-A1 trong 2.000/4.000 ms. Bộ phân tích giữ đúng một lượt B dừng trước deadline và không gán độ trễ cho lượt đó. Cần kiểm tra trên bản dựng thật và đánh giá tự nguyện trước khi suy về trải nghiệm.

Không thể nói:

> B an toàn hơn 50%, mọi người sẽ ít say hơn và nhanh hơn một giây.

Không có người thật, không có mẫu nghiên cứu và không có phép đo sức khỏe nào trong chương trình. Ngay cả nếu hai lượt là quan sát thật, một phản hồi ở mỗi cấu hình cũng không đủ để suy rộng.

### 10.2. Hai mẫu số đều có thể đúng nhưng trả lời khác nhau

Nhóm B có:

- Thành công trên tất cả lượt bắt đầu: 1/2 = 50%.
- Thành công trên lượt đã biết kết quả nhiệm vụ: 1/1 = 100%.
- Một lượt chưa biết kết quả vì dừng sớm.
- Một lượt kết thúc với lý do giả lập discomfort.

Cả 50% và 100% đều được tính đúng theo mẫu số tương ứng. Chỉ đưa 100% ra tiêu đề sẽ che mất thông tin quan trọng. Chỉ đưa 50% rồi gọi lượt dừng là “sai nhiệm vụ” cũng xuyên tạc dữ liệu.

Báo cả số đếm và ý nghĩa. Không cần chuyển mọi số đếm nhỏ thành phần trăm. Trong thử nghiệm khám phá, “một trong hai lượt đã dừng trước deadline” thường rõ hơn “tỷ lệ 50%”.

### 10.3. Lượt dừng có thể làm kết luận hiệu năng hành vi bị lệch

Trung vị độ trễ chỉ từ người hoàn thành là trung vị **có điều kiện đã thành công**. Nếu cấu hình khiến nhiều người không hoàn thành hoặc dừng, trung vị này có thể trông đẹp hơn vì đã bỏ những trường hợp khó nhất.

Đó là lý do giữ bảng trạng thái bên cạnh thời gian, không dùng một biểu đồ “thời gian trung bình” làm câu trả lời duy nhất. Với nghiên cứu lớn hơn, việc xử lý dữ liệu dừng và thiết kế thống kê cần chuyên môn thích hợp; không tự điền deadline hoặc 0 rồi gọi là sửa được thiên lệch.

### 10.4. Sửa ít thứ mỗi lần nhưng đừng trì hoãn quyền dừng

Để tìm nguyên nhân cổng khó nhìn, có thể tách:

1. Kiểm tra che khuất bằng playback kỹ thuật.
2. Giữ camera nhưng sửa kích thước/viền biểu tượng.
3. Giữ biểu tượng nhưng sửa hành vi lùi camera.
4. Kiểm tra ảnh hưởng ở các tỷ lệ khung hình.
5. Sau cùng đánh giá tổ hợp bằng nhiệm vụ thực tế.

Các lựa chọn an toàn cơ bản như thoát/pause hoặc tắt hiệu ứng trang trí không cần chờ thí nghiệm chứng minh “thắng thống kê” mới sửa. Một lỗi khiến người chơi không thể dừng là lỗi chức năng cần xử lý, không phải biến độc lập nên cố giữ lại để so sánh.

### 10.5. Quyết định sản phẩm có thể là giữ nhiều lựa chọn

Một camera top-down ổn định có thể làm định hướng dễ hơn nhưng không thay thế hoàn toàn camera bám theo cho trải nghiệm khám phá khác. Quyết định có thể là giữ cả hai, bổ sung mốc tương đương và kiểm tra lưu thiết lập, thay vì xoá một kiểu camera.

Phải kiểm tra chuyển giữa các lựa chọn: nhân vật còn hướng nào, FOV có đổi bất ngờ, UI có bị lệch và người chơi có thể quay lại không. Một menu có nhiều lựa chọn nhưng các lựa chọn không áp dụng đúng không tạo ra quyền kiểm soát thật.

## 11. Tích hợp vào engine và thiết kế ma trận kiểm tra

### 11.1. Đặt điểm ghi log sau bước cần đánh giá

Nếu muốn biết hình thực tế của camera sau vật cản và rung, ghi transform sau khi tất cả lớp đó đã cập nhật. Nếu muốn tìm nguyên nhân, ghi thêm transform logic trước hiệu ứng. Không dùng transform physics ở bước sớm rồi nói đó là khung người chơi đã thấy.

Với thông tin cổng:

1. Xác định mục tiêu đang thuộc nhiệm vụ nào.
2. Chiếu biểu tượng bằng camera/viewport đã dùng cho frame.
3. Kiểm tra clipping và vùng che theo chính sách công cụ.
4. Tách thời điểm kết quả occlusion có độ trễ nếu dùng GPU.
5. Ghi ID frame/đoạn thời gian để nối với trạng thái camera.
6. Đánh dấu mẫu không đáng tin cậy khi resize, chuyển camera hoặc mất đồng bộ.

Một truy vấn che khuất trả lời chậm một frame không nên bị gắn nhầm vào camera của frame hiện tại. Với raycast xấp xỉ, ghi nhãn “proxy raycast”, không đặt tên trường như thể đã biết chính xác tất cả pixel nhìn thấy.

### 11.2. Tách kiểm tra kỹ thuật khỏi buổi thử với người

Một ma trận nhỏ trước buổi thử có thể là:

| Tình huống kỹ thuật | Điều cần xác nhận | Bằng chứng phù hợp |
|---|---|---|
| Viewport 16:9 và 4:3 | Biểu tượng, HUD và tùy chọn vẫn trong vùng truy cập | Ảnh tĩnh, tọa độ, layout test |
| Resize trong lúc nhiệm vụ mở | Không đổi sai mẫu số hoặc lấy pixel cũ | Log mốc resize, cửa sổ dữ liệu riêng |
| Camera va vào vật trang trí | Hành vi khôi phục ổn định, không nhảy qua người chơi | Playback và transform trace |
| Đổi chế độ giảm chuyển động | Lớp hiệu ứng ngừng đúng, lựa chọn được lưu | State test, log trước/sau |
| Mất focus ứng dụng | Không tích luỹ một delta lớn gây nhảy khi quay lại | Test focus/clock, phân loại khoảng vắng |
| Frame chậm bất thường | Không xoá khỏi phân bố chỉ vì xấu | Log nguyên bản, profiler cùng mốc |
| Dừng ngay trước deadline | Không sinh phản hồi giả hoặc kéo dài lượt | Test sự kiện và trạng thái kết thúc |
| Tắt camera tự xoay | Nhiệm vụ vẫn cung cấp chỉ dẫn tương đương | Duyệt đường đi, kiểm tra cue tĩnh |
| Controller và chuột | Đơn vị độ nhạy, hướng trục và menu nhất quán | Trace đầu vào, kịch bản thao tác |
| Load lại hồ sơ | Không bật lại hiệu ứng người chơi đã tắt | Test lưu/khôi phục thiết lập |

Không cần bắt từng người tham gia đi qua mọi ô. Nhiều ô có thể và nên giải quyết bằng kiểm tra kỹ thuật.

### 11.3. Kiểm soát biến gây nhiễu

Giữ hoặc ghi rõ các yếu tố có thể ảnh hưởng:

- Build, scene, seed bố cục, đường đi và mục tiêu.
- Thiết bị nhập, tốc độ nhân vật và cài đặt camera.
- Độ phân giải/viewport, mức đồ họa và mức tải nền.
- Thời điểm hướng dẫn, ngôn ngữ biểu tượng và độ rõ của nhiệm vụ.
- Những thay đổi mà người chơi chủ động chọn.
- Nhiệm vụ đã quen hay đường đi chưa từng gặp.

Không giữ cứng một cài đặt mà người chơi cần thay để tiếp tục. Khi họ thay, đánh dấu điều kiện mới và điều chỉnh câu hỏi nghiên cứu. Quyền kiểm soát của họ quan trọng hơn bảng dữ liệu cân đối.

Đường đi tương đương không chỉ là cùng độ dài. Số khúc rẽ, chất lượng landmark, độ giống nhau giữa các cổng và điểm che khuất đều ảnh hưởng khả năng định hướng.

### 11.4. Ghi nhận phản hồi theo vấn đề có thể sửa

Thay vì nhãn “người chơi yếu camera”, ghi:

> Sau khi mở cửa nhà kính, camera xoay tự động trong lúc người chơi vẫn giữ hướng nhìn sang biển. Người chơi dùng recenter rồi hỏi lối về. Khi tắt xoay tự động, biển vẫn được cung cấp bằng marker tĩnh. Cần kiểm tra lại với đường đi chưa quen.

Cách ghi này tách quan sát, thay đổi và giả thuyết. Nó không tuyên bố đã chẩn đoán nguyên nhân duy nhất.

## 12. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân thường gặp | Hướng sửa và kiểm tra |
|---|---|---|
| “Trong khung 100%” nhưng nhiều người không nhận ra cổng | Dùng frustum test thay cho chất lượng trình bày | Thêm kích thước, che khuất, HUD và nhiệm vụ nhận biết |
| Tắt rung nhưng vẫn còn dao động | Có lớp chuyển động khác cộng sau thiết lập | Theo dõi camera logic/trình bày, kiểm tra từng chủ sở hữu |
| Bản camera nhiều lượt dừng lại có thời gian phản hồi tốt nhất | Chỉ thống kê người đã hoàn thành | Báo số bắt đầu, từng kết quả, dừng sớm và thời gian có điều kiện |
| Tỷ lệ quan sát thay đổi khi đổi tần suất log | Đếm dòng thay vì thời lượng | Tích phân khoảng không chồng lấn, test chia khoảng |
| Cấu hình có mất log lại đạt 100% | Mẫu số chỉ gồm phần dễ đo nhưng không nêu độ phủ | Báo thời gian chưa biết và cận dưới/cận trên |
| Đường yaw có bước nhảy gần 360° | Trừ góc quấn trực tiếp hoặc lấy mẫu quá thưa | Xử lý quấn theo hợp đồng và ghi chú khoảng không đủ dữ liệu |
| FPS trung bình cao nhưng thao tác vẫn giật | Trung bình che mất hitch, hoặc đo sai tầng | Xem phân bố frame time, nguồn đo và trace đồng bộ |
| Người chơi phải xem đoạn lia trước khi tới menu hỗ trợ | Quyền thay đổi nằm sau nội dung cần thay | Đưa cấu hình và thoát ra trước đoạn chuyển động |
| Bản giảm chuyển động làm mất thông tin mở cổng | Hiệu ứng trang trí mang cả thông báo nhiệm vụ | Cung cấp cue tương đương không buộc chuyển động |
| Số lỗi định hướng giảm chỉ ở lượt thứ hai | Hiệu ứng học đường bị nhầm thành cải thiện camera | Dùng đường tương đương/chưa quen, báo hạn chế thứ tự |
| Một lần recenter bị tính là một lần mất phương hướng | Suy ý định từ sự kiện đầu vào | Ghi trung tính, xác nhận bằng ngữ cảnh hoặc phản hồi |
| Người tham gia không muốn nói lý do dừng | Biểu mẫu bắt buộc thông tin riêng không cần thiết | Cho phép “không cung cấp”, giữ quyền rút lui |
| Bảng báo cáo ghi “an toàn” vì không ai báo khó chịu | Từ không quan sát được suy thành không tồn tại | Nêu phạm vi mẫu và điều chưa kiểm tra, không chứng nhận |
| Tùy chọn đã tắt tự bật lại sau load | Không lưu hoặc không khôi phục thiết lập đúng thứ tự | Test hồ sơ và các lần vào scene, không chỉ menu |

Khi kiểm tra một giả thuyết, thay điều phù hợp với câu hỏi. Ví dụ lỗi mất hướng sau camera cắt không nhất thiết cần tăng độ trễ bám. Có thể chỉ thiếu mốc cố định hoặc hướng nhân vật bị đổi khi trả quyền điều khiển.

## 13. Viết biên bản quyết định có thể theo lại

Một biên bản ngắn nên có sáu phần:

1. **Câu hỏi:** camera có khiến biểu tượng cổng không đủ điều kiện quan sát trong cửa sổ nhiệm vụ không?
2. **Điều kiện:** build, viewport, đầu vào, cấu hình và cách định nghĩa mẫu.
3. **Bằng chứng:** số lượt bắt đầu, kết quả nhiệm vụ, trình bày, khoảng thiếu và phản hồi được phép ghi.
4. **Giới hạn:** dữ liệu tổng hợp hay người thật, mẫu nhỏ, hiệu ứng học đường, phần chưa đo.
5. **Thay đổi:** một hành vi camera hoặc cue cụ thể, chủ sở hữu và hành vi dự phòng.
6. **Kiểm tra lại:** tình huống cần chạy, lựa chọn hỗ trợ không được thoái lui và tiêu chí kết thúc.

Ví dụ dựa **chỉ trên dữ liệu tổng hợp** của bài:

> Bộ phân tích cho thấy camera A chỉ đạt điều kiện trình bày biểu tượng trong 2.000/4.000 ms đã ghi; B1 đạt 4.000/4.000 ms. Một lượt B2 dừng trước deadline và có 500 ms thiếu log. Chưa có đánh giá người dùng hoặc kết luận về thoải mái. Giữ dừng và thiết lập giảm chuyển động, kiểm tra bản dựng thật với ảnh/trace che khuất, sau đó mời thử tự nguyện nếu phù hợp.

Đừng thay câu cuối bằng “sẵn sàng phát hành”. Kiểm tra một biển cổng không đại diện cho toàn bộ trò chơi, tất cả kiểu màn hình hay mọi lựa chọn camera.

## 14. Bài thực hành

Các bài độc lập trừ khi đề nói rõ dùng dữ liệu chương trình. Không cần thử chuyển động với người thật. Mọi dữ liệu phản hồi dưới đây đều là giả lập.

### Bài 1: Độ phủ không phải khả năng đọc

Dùng SIM-B2. Tính thời gian nhiệm vụ đã diễn ra, thời gian đã biết, chưa biết, độ phủ, tỷ lệ đủ điều kiện trên phần đã biết và hai cận trên phần đã diễn ra. Viết một câu được phép kết luận và một câu không được kết luận.

### Bài 2: Mẫu số của nhóm B

Từ hai lượt B, tính thành công trên lượt bắt đầu và trên lượt đã biết kết quả. Nêu những số đếm bắt buộc đặt cạnh hai tỷ lệ. Vì sao trung vị 2.000 ms không tự chứng minh cấu hình B dễ chịu hơn?

### Bài 3: Một lượt dừng khác

Tạo một lượt giả lập độc lập E với dữ kiện:

- `id = "SIM-E1"`, `condition = "E"`.
- `plannedEndMs = 6000`, `endMs = 4000`, `endReason = "withdraw"`.
- Nhiệm vụ mở 1.000, deadline 5.000, không phản hồi và không có giá trị đúng/sai.
- 1.000–2.500 đủ điều kiện với cạnh ngắn 24 px.
- 2.500–3.500 nằm ngoài khung, không bị che, cạnh ngắn 24 px.
- 3.500–4.000 không có log trình bày.
- Không có frame sample; số lỗi định hướng và recenter đều 0.

Tính kết quả nhiệm vụ, các thời lượng, độ phủ, tỷ lệ đủ trên phần đã biết, hai cận và p95 frame. Thêm lượt này vào bộ mã sau khi tạo dữ liệu thử, không sửa thuật toán để ép kết quả.

### Bài 4: Kiểm tra biên và dữ liệu sai

Mỗi xác nhận bắt đầu từ một bản sao mới của SIM-B1, không cộng dồn thay đổi giữa các xác nhận. Giữ mọi trường khác như SIM-B1; tất cả khoảng thay thế đều trong khung, không bị che và có cạnh ngắn 24 px.

Viết ba xác nhận độc lập:

1. Chia khoảng 1.000–5.000 đủ điều kiện thành bốn khoảng nối nhau không đổi tổng thời lượng.
2. Một phản hồi đúng ở đúng 5.000 ms của lượt đã chạy đến 6.000 ms là thành công theo quy ước bài.
3. Thay nhật ký trình bày bằng [1.000, 2.000) và [1.900, 5.000) ms. Hai khoảng chồng 100 ms phải bị từ chối, không tự cắt một khoảng.

Nêu một lỗi khác mà các xác nhận trên chưa kiểm tra.

### Bài 5: Sửa kế hoạch thử không phù hợp

Một đề xuất nội bộ viết: “Bắt mọi người chơi A rồi B, giữ camera rung cao để sự khác biệt rõ. Nếu muốn dừng thì thuyết phục hoàn thành cổng cuối. Xóa lượt không hoàn thành để so thời gian cho công bằng.”

Viết lại kế hoạch trong tối đa mười dòng, giữ mục tiêu so sánh thiết kế nhưng bảo đảm tự nguyện, giảm rủi ro, giữ dữ liệu dừng đúng ý nghĩa và không thu thông tin y tế không cần thiết.

### Bài 6: Quyền giảm chuyển động nhưng không mất nhiệm vụ

Cổng mới mở hiện chỉ được thông báo bằng một cú lia camera tự động. Thiết kế một phương án ít chuyển động hơn và một ma trận ít nhất bốn kiểm tra kỹ thuật. Đầu ra phải nói rõ người chơi biết cổng nào, hướng nào và có thể xem lại thông tin ra sao; không chỉ ghi “thêm nút tắt”.

<details>
<summary>Gợi ý và lời giải để tự đối chiếu</summary>

**Bài 1.** Cửa sổ đã diễn ra từ 1.000 đến 2.500 là 1.500 ms. Đã biết 1.000 ms, chưa biết 500 ms; độ phủ 2/3. Phần đã biết đủ điều kiện 100%. Cận dưới trên phần đã diễn ra là 1.000/1.500 = 2/3; cận trên là 1. Có thể nói “trong 1.000 ms đã ghi, biểu tượng đạt bộ điều kiện kỹ thuật”. Không thể nói “người chơi nhìn rõ 100% thời gian” hoặc “không có rào cản quan sát”. Cả nhận biết thực và 500 ms chưa biết đều chưa được xác nhận.

**Bài 2.** Trên bắt đầu: 1/2 = 50%. Trên kết quả đã biết: 1/1 = 100%. Phải kèm 2 bắt đầu, 1 thành công, 1 chưa biết do dừng trước deadline, cùng 1 lý do dừng giả lập discomfort. Một độ trễ thành công không có quyền mô tả người đã dừng; dữ liệu hoàn toàn tổng hợp cũng không đo thoải mái của con người.

**Bài 3.** Cửa sổ đã diễn ra 3.000 ms. Đã biết 2.500 ms, đủ điều kiện 1.500 ms, chưa biết 500 ms. Độ phủ 5/6; đủ trên phần biết 1.500/2.500 = 0,6. Cận dưới 0,5; cận trên 2.000/3.000 = 2/3. Kết quả `censored`, độ trễ phản hồi đúng `null`, p95 frame `null`. Không có frame sample thì không thể gọi hiệu năng kém bằng 0 ms hay suy rằng game chạy hoàn hảo.

**Bài 4.** Bốn khoảng [1.000,2.000), [2.000,3.000), [3.000,4.000), [4.000,5.000) đều đủ điều kiện sẽ cho `usableTaskMs = knownTaskMs = 4000`. Phản hồi đúng tại deadline không thỏa điều kiện “sau deadline”, nên là `success` và độ trễ 4.000 ms. Nếu khoảng thứ hai bắt đầu ở 1.900 khi khoảng đầu kết thúc ở 2.000, hàm phải ném lỗi. Các kiểm tra này chưa xác nhận dữ liệu hình học đúng với ảnh, chưa kiểm tra UI che biểu tượng và chưa kiểm tra xử lý một phiên có nhiều nhiệm vụ.

**Bài 5.** Một bản sửa hợp lý:
- Kiểm tra kỹ thuật các tùy chọn, nút dừng và đường thoát trước.
- Không dùng cấu hình cố ý làm khó chịu; bắt đầu từ lựa chọn người tham gia chấp nhận.
- Giải thích mục đích, hình thức ghi nhận và quyền dừng không cần lý do.
- Không buộc thử cả hai hoặc tiếp tục sau khi muốn dừng.
- Dùng nhóm/đường đi phù hợp, ghi rõ ảnh hưởng học đường và tự chọn.
- Đánh dấu thay đổi thiết lập trong lượt.
- Giữ số lượt bắt đầu, kết quả đã biết, dừng trước hạn và khoảng thiếu.
- Báo thời gian chỉ ở đúng nhóm dữ liệu có ý nghĩa.
- Không yêu cầu chẩn đoán; chỉ thu dữ liệu cần thiết đã được đồng ý.
- Nêu giới hạn, không tuyên bố cấu hình an toàn cho mọi người.

**Bài 6.** Ví dụ: khi cổng mở, hiện thẻ tĩnh “Cổng chiếc lá đã mở” kèm biểu tượng và dấu trên bản đồ; cho phép mở lại trong nhật ký. Nếu có cue âm thanh, không để âm thanh là kênh duy nhất. Các kiểm tra gồm: tắt lia nhưng nhiệm vụ vẫn cập nhật đúng ID; marker trỏ đúng cổng sau resize; đọc lại thông báo không kích hoạt lia; thiết lập vẫn tắt sau load; menu và đường thoát dùng được bằng controller; ảnh tĩnh kiểm tra không che văn bản quan trọng. Phương án không tự đạt yêu cầu chỉ vì không có camera chuyển động: thông tin vẫn phải rõ nghĩa và tiếp cận được.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao một vật thể nằm trong frustum không đồng nghĩa người chơi đã nhận ra nó?
2. Khác nhau giữa `usableOfKnown = 1` và `coverage = 1` là gì?
3. Khi nào một lượt không có phản hồi là `censored`, khi nào là `no_response` trong bộ mã?
4. Vì sao số lần recenter không thể tự động là số lỗi mất phương hướng?
5. Có thể gọi 24 px, p95 20 ms hoặc một mức FOV cụ thể là bảo đảm không say chuyển động không?
6. Nếu người chơi đổi thiết lập giữa lượt hoặc muốn dừng, điều gì quan trọng hơn việc giữ cặp A/B hoàn chỉnh?
7. Vì sao `prefers-reduced-motion: no-preference` không nên được hiểu thành đồng ý với chuyển động tối đa?
8. Một bảng tất cả lượt đều thành công còn thiếu bằng chứng gì trước kết luận rộng về camera?

<details>
<summary>Đáp án và giải thích</summary>

1. Frustum chỉ là điều kiện hình học. Vật có thể quá nhỏ, bị HUD che, thiếu tương phản hoặc chưa được chú ý; cần nhiệm vụ nhận biết và phép đo trình bày phù hợp.
2. Giá trị đầu nói mọi thời gian **đã biết** đều đạt điều kiện. Giá trị sau nói đã có dữ liệu cho toàn bộ cửa sổ **đã diễn ra**. Một cái không suy ra cái kia.
3. Không phản hồi và lượt kết thúc trước deadline thì chưa quan sát được kết quả đầy đủ. Nếu đã đi qua deadline mà không có phản hồi, cửa sổ kết quả đã kết thúc, nên là không phản hồi trong cửa sổ. Lý do kết thúc vẫn báo riêng.
4. Recenter có thể là lựa chọn chủ động thuận tiện. Muốn gán là lỗi cần ngữ cảnh và quy tắc quan sát; không suy ý định chỉ từ một nút bấm.
5. Không. 24 px là giả định bộ lọc trình bày; 20 ms là frame time tổng hợp; FOV là một tham số ảnh. Chúng không phải ngưỡng sức khỏe hoặc chứng nhận phù hợp mọi người.
6. Quyền kiểm soát và dừng của người tham gia. Ghi đoạn điều kiện mới hoặc lượt dừng, báo hạn chế so sánh; không ép tiếp để sửa bảng dữ liệu.
7. Nó chỉ không cung cấp yêu cầu giảm chuyển động cho hệ thống ở tín hiệu đó. Không thể suy sở thích chi tiết hoặc tình trạng cá nhân; vẫn cần lựa chọn trong game và mặc định có cân nhắc.
8. Thiếu phạm vi người/thiết bị, điều kiện thử, độ phủ dữ liệu, quyền hỗ trợ hoạt động, phản hồi được ghi, tình huống chưa kiểm tra và giới hạn chọn mẫu. Tỷ lệ đúng không tự chứng minh thoải mái hay an toàn.

</details>

## 16. Checklist nghiệm thu

- [ ] Nhiệm vụ kiểm tra có mục tiêu, cửa sổ và tiêu chí thành công rõ.
- [ ] Đã phân biệt cơ hội trình bày kỹ thuật với nhận biết thực tế.
- [ ] Pixel, viewport, trục FOV và nguồn thời gian được định nghĩa.
- [ ] Khoảng log không chồng lấn; khoảng thiếu không bị tự điền.
- [ ] Báo độ phủ cùng tỷ lệ quan sát, dùng `null` khi chưa có mẫu số.
- [ ] Trạng thái dừng trước deadline không bị biến thành phản hồi sai hoặc 0 ms.
- [ ] Số bắt đầu và số lượt chưa có kết quả xuất hiện cạnh thời gian thành công.
- [ ] Mọi con số ví dụ được nhận diện là dữ liệu tổng hợp.
- [ ] Nút dừng/thoát và tùy chọn hỗ trợ có trước nội dung cần thay đổi.
- [ ] Người tham gia có thể từ chối, đổi cấu hình và dừng không cần giải thích.
- [ ] Không thử kích thích cố ý gây khó chịu và không ép thử lại sau khi dừng.
- [ ] Giảm chuyển động không làm mất thông tin về mục tiêu hoặc quyền điều khiển.
- [ ] Dữ liệu cá nhân và bản ghi bổ sung chỉ thu theo mục đích, phạm vi đã đồng ý.
- [ ] Frame time được ghi đúng nguồn; không dùng FPS làm chứng nhận thoải mái.
- [ ] Kết luận nêu điều đã quan sát, giả thuyết sửa và giới hạn chưa kiểm tra.

## 17. Tài liệu tham khảo

Các nguồn sau được đối chiếu khi viết bài. Quy trình nhật ký, dữ liệu khu vườn, mã phân tích, ngưỡng 24 px và các bài tập là mô hình học tập tự xây dựng, không phải bộ kiểm định của những nguồn này. Tài liệu trực tuyến có thể đổi đường dẫn hoặc phiên bản; khi phát triển sản phẩm, đối chiếu bản hiện hành của nền tảng.

1. [Xbox Accessibility Guideline 117: Visual distractions and motion settings](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-117-visual-distractions-motion). Tham khảo quyền điều chỉnh chuyển động và các yếu tố gây phân tán trong trò chơi.
2. [Xbox Accessibility Guideline 118: Photosensitivity](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-118-photosensitivity). Phạm vi kiểm tra nhạy cảm với chớp sáng là riêng; không thay thế bằng phép phân tích camera.
3. [W3C: Understanding SC 2.3.3, Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html). Giải thích tiêu chí web về khả năng tắt chuyển động không thiết yếu do tương tác.
4. [W3C: Media Queries Level 5, prefers-reduced-motion](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion). Định nghĩa tín hiệu ưu tiên giảm chuyển động; toàn văn đang là tài liệu làm việc cần theo dõi trạng thái khi áp dụng.
5. [W3C: Performance Timeline](https://www.w3.org/TR/performance-timeline/). Cơ chế mục thời gian hiệu năng và quan sát trên web; không phải chứng nhận độ trễ hiển thị đầu cuối.
6. [Game Accessibility Guidelines: Allow field of view to be adjusted](https://gameaccessibilityguidelines.com/if-the-game-uses-field-of-view-3d-engine-only-allow-a-means-for-it-to-be-adjusted/). Tham khảo lựa chọn FOV phù hợp với bối cảnh xem thay vì ép một giá trị chung.
