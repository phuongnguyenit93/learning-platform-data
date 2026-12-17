# Thiết kế hành vi dễ đọc và mức thử thách công bằng

> **Trọng tâm bài học:** Thiết kế hành vi AI có tín hiệu ý định rõ, thông tin quan sát có giới hạn và cơ hội phản hồi kiểm chứng được trong một trò chơi không bạo lực.
> **Nguyên tắc cốt lõi:** Ý định đã thông báo phải ràng buộc lựa chọn, thời hạn và kết quả; xác nhận từ adapter chỉ chứng minh hợp đồng trình bày nội bộ, không chứng minh người chơi đã nhận ra hay hiểu tín hiệu.

## Mục tiêu học tập

1. Phân biệt độ khó, tính dễ đọc, tính nhất quán và cơ hội đối ứng, thay vì đánh đồng “khó” với “không công bằng”.
2. Viết hợp đồng quan sát của NPC, tách dữ liệu thế giới thật trong game khỏi thông tin mà bộ quyết định được phép dùng.
3. Thiết kế tín hiệu ý định có nội dung, thời hạn và định danh gắn với đúng hành động đã cam kết.
4. Tính ngân sách phản hồi theo tick, chỉ rõ mốc bắt đầu, biên kết thúc và các giả định chưa được chứng minh bằng thử nghiệm người chơi.
5. Điều chỉnh độ khó bằng cấu hình có giải thích, không âm thầm bẻ luật hoặc rút ngắn hành động đang diễn ra.
6. Kiểm thử nguyên mẫu quyết định, thông báo và chốt điểm bằng JavaScript; đọc đúng giới hạn của bằng chứng từ mô hình số.

Một robot đối thủ chọn giỏ hạt A, giơ bảng “Sắp lấy giỏ A”, rồi chờ trước khi xác nhận lượt lấy. Người chơi có thể bấm phím tương ứng để nhận giỏ trước. Luật nghe đơn giản. Nhưng nếu robot đổi sang giỏ B ngay khi người chơi bấm A, hoặc bộ đếm đã chạy khi bảng thông báo còn bị một cửa sổ che khuất, người chơi không còn đang giải cùng một bài toán mà giao diện đã hứa.

Bài học này xem AI như một bên tham gia **hợp đồng trải nghiệm**: nó được biết gì, được quyết định lúc nào, đã báo điều gì, cho người chơi cơ hội nào và giải thích kết quả ra sao. Mục tiêu không phải làm AI luôn nhường, cũng không phải tối đa hóa tỷ lệ thắng của AI. Mục tiêu là tạo một thử thách mà người chơi có thể quan sát, học quy luật, chủ động đáp lại và hiểu vì sao kết quả xảy ra.

Tất cả tình huống là mô hình trò chơi nhà kính không bạo lực. “Đối thủ” là robot thi nhặt hạt và tính điểm. Các ví dụ không mô tả cảm biến, điều khiển hay hoạt động ngoài đời thực.

## 1. Bối cảnh và kiến thức đầu vào

Kiến thức đầu vào:

- Hiểu vòng lặp cập nhật, tick cố định, trạng thái và sự kiện.
- Biết đọc hàm JavaScript, object, array và phép kiểm tra điều kiện.
- Phân biệt dữ liệu dùng để vẽ với dữ liệu có quyền thay đổi điểm số.
- Không cần biết engine cụ thể. Phần tích hợp hướng dẫn phân chia trách nhiệm; ví dụ chạy được là chương trình Node.js độc lập.

Đơn vị mặc định là **tick mô phỏng**, với quy ước minh họa 20 tick/giây. Con số này được chọn để dễ tính, không phải khuyến nghị về tần số vật lý, tốc độ làm tươi màn hình hay chuẩn khả năng phản ứng của con người.

## 2. Những câu hỏi khác nhau về một thử thách

### 2.1. Độ khó không giải thích thay cho lỗi

Một thử thách có thể đòi hỏi nhận biết nhiều tín hiệu, lựa chọn giữa các mục tiêu hoặc quản lý tài nguyên hạn chế. Những yêu cầu đó tạo độ khó. Nếu màn hình không hiện tín hiệu hoặc trạng thái cập nhật sai thứ tự, đó là lỗi thực thi hợp đồng, không phải một “mức khó cao hơn”.

| Trục | Câu hỏi cần trả lời | Ví dụ trong nhà kính |
| --- | --- | --- |
| Dễ nhận biết | Có phát hiện việc quan trọng đang xảy ra không? | Giỏ A có viền, biểu tượng và nhãn; không chỉ đổi màu |
| Dễ hiểu | Có biết tín hiệu mang nghĩa gì không? | “Robot sẽ chọn A” khác “A đã được nhận” |
| Có thể đáp lại | Có hành động hợp lệ còn thực hiện được sau tín hiệu không? | Nút nhận giỏ còn dùng được trước mốc chốt |
| Nhất quán | Cùng hoàn cảnh có tuân cùng quy tắc không? | Đúng biên kết thúc luôn từ chối, không phụ thuộc FPS |
| Có tính học được | Lần sau có thể cải thiện bằng hiểu biết vừa có không? | Lần bỏ lỡ giải thích bấm muộn, không đổ cho số ngẫu nhiên giấu kín |
| Vừa mức thử thách | Yêu cầu có phù hợp lựa chọn của người chơi không? | Giữ luật chọn giỏ nhưng tăng thời gian phản hồi |

Tăng độ khó trên một trục không nhất thiết làm hỏng trục khác. Có thể tăng số mẫu cần phân biệt mà vẫn giữ tín hiệu rõ. Có thể khiến robot lựa chọn hiệu quả hơn mà vẫn giữ giới hạn thông tin. Có thể giảm thời gian giữa các lượt, nhưng không để các lượt chồng đến mức không còn đáp án khả thi.

### 2.2. Công bằng không có nghĩa mọi bên giống nhau

NPC và người chơi không có cùng cách xử lý thông tin. NPC dùng quy tắc rời rạc; người chơi nhìn, hiểu và điều khiển. “NPC cũng chạy một hàm kiểm tra nút” chưa chứng minh tính công bằng.

Bất đối xứng được giải thích có thể tạo trải nghiệm tốt. Robot luôn báo giỏ sắp lấy, còn người chơi không phải công bố trước lựa chọn. Đây là ưu thế cố ý dành cho người chơi, bù lợi thế thực thi chính xác của máy. Điều cần bảo vệ là **hợp đồng đã công bố**, không phải đối xứng hình thức.

Robot khó hơn có thể nhớ giỏ nào đã hết hạt ở lần quan sát trước. Nếu thiết kế nói nó chỉ biết vùng đã quan sát, nó không được tự đọc giỏ đang ẩn chỉ vì object thế giới cho phép truy cập.

### 2.3. Tỷ lệ thắng không thay thế chẩn đoán

Người chơi thắng 50% lượt vẫn có thể là một nửa lượt không thể đáp lại và một nửa lượt robot đứng yên. Số tổng hợp trông cân bằng nhưng từng lượt không hợp lý.

Ngược lại, người đã luyện tập có thể thắng gần hết một ca cố định nhờ nắm luật. Điều đó không tự động cho thấy AI hỏng. Cần xét mục đích ca học, mức được chọn và loại quyết định mà thiết kế muốn người chơi thực hiện.

Không dùng “tỷ lệ thắng đạt mục tiêu” để che trường hợp đã xác định là không có tín hiệu hoặc không còn đầu vào hợp lệ.

## 3. Tách thế giới, bằng chứng, kế hoạch và biểu diễn

### 3.1. Bốn lớp có quyền khác nhau

1. **Thế giới có thẩm quyền:** giỏ còn hạt không, ai sở hữu lượt, điểm hiện tại.
2. **Bằng chứng của NPC:** giỏ vừa thấy, thời điểm quan sát, ký ức có giới hạn.
3. **Kế hoạch đã cam kết:** chọn giỏ nào, định danh hành động, đang chờ thông báo hay chờ chốt.
4. **Biểu diễn cho người chơi:** nhãn, biểu tượng, tín hiệu tương đương và tiến độ liên quan đến quyết định.

Lớp ghi điểm chỉ thay đổi sau khi luật có thẩm quyền chấp nhận kết quả. Nhãn “Robot sắp chọn A” không tự cộng điểm. Ngược lại, hệ thống ghi điểm không được chốt B khi nhãn A của cùng hành động vẫn còn hiệu lực.

Đừng truyền toàn bộ thế giới vào hàm chọn giỏ rồi trông chờ người viết “không dùng nhầm”. Tạo snapshot có các field được phép. Trong ví dụ, snapshot chỉ chứa thời điểm và các giỏ quan sát được, không chứa nút người chơi sắp bấm.

### 3.2. Dữ liệu cũ không tự trở thành tri thức hiện tại

Snapshot phải có tuổi. Robot có thể quyết định dựa trên ký ức cũ, nhưng đó phải là luật có tên, không phải vô tình tái dùng con trỏ từ khung trước.

Ca học cho bắt đầu bằng quan sát không quá bốn tick tuổi; cũ hơn bị từ chối. Trong game khác, NPC có thể đi tới giỏ từng thấy rồi phát hiện giỏ trống. Khi đó:

- Ký ức dẫn đường chỉ là giả thuyết.
- Quyền nhận hạt vẫn phải kiểm tra lúc thực hiện.
- Người chơi cần thấy phản hồi hợp lý khi robot đổi kế hoạch.
- Không cộng điểm chỉ vì NPC từng tin rằng giỏ còn hạt.

Code không triển khai thế giới giỏ động; giỏ trong một lượt được giả định luôn hợp lệ. Khi bỏ giả định này, phải thêm nhánh hủy hoặc chọn lại bằng thông báo mới.

### 3.3. Debug không phải tín hiệu chơi

Developer có thể cần điểm tiện ích của mọi lựa chọn, tuổi ký ức, nhánh quyết định và lý do từ chối. Người chơi thường cần điều liên quan đến lựa chọn của họ: “giỏ A”, “còn thời gian”, “đã giữ giỏ”, “lượt đã kết thúc”.

Đưa mọi field debug lên HUD gây nhiễu và có thể lộ thông tin thiết kế muốn giới hạn. Giấu mọi thứ vì “đó là bí mật AI” lại khiến người chơi không đọc được luật.

**Có thể giữ kín phương pháp suy nghĩ, nhưng không giấu điều kiện người chơi phải đáp lại ngay.** Vì sao robot chấm A cao nhất có thể là nội bộ; việc nó đã cam kết A không thể mơ hồ trong bài toán nhận đúng giỏ.

## 4. Tín hiệu ý định là lời hứa có vòng đời

### 4.1. Tín hiệu phải trả lời điều gì?

- Ai đang chuẩn bị thực hiện?
- Đối tượng liên quan là gì?
- Hành động chưa xảy ra hay đã xảy ra?
- Người chơi có thể làm gì?
- Khoảng cơ hội đã bắt đầu chưa?
- Dấu hiệu nào xóa lời hứa khi hủy?

“A!” không rõ bằng “Robot sẽ chọn giỏ A”. Nếu dùng biểu tượng gọn khi người chơi đã quen, cần bước dạy nghĩa và cách xem lại. Không bắt đọc đoạn văn mới ở mỗi lượt nhanh.

Định danh hành động gắn nhãn, đồng hồ, yêu cầu nhập và sự kiện chốt với cùng thực thể logic. Lượt 17 của scene 2 không được nhầm lượt 17 của scene trước. Callback phát âm báo muộn cũng phải kiểm tra định danh.

### 4.2. Giữ lời hứa về giỏ đã chọn

Sau khi báo A:

- Robot không đổi sang B dựa trên việc người chơi vừa bấm A.
- Nhãn lặp lại không khởi động lại đồng hồ.
- Yêu cầu bắt đầu khác không thay kế hoạch đang hoạt động.
- Nếu A mất hiệu lực theo luật thế giới, hủy lời hứa cũ; chọn lại là hành động mới.
- Nếu thiết kế có đổi ý, quy tắc phải có tín hiệu và cơ hội đáp lại riêng. Biến thể đó chưa có trong mã hiện tại.

Có thể tạo bất ngờ bằng nhiều kế hoạch hợp lệ **trước** cam kết. Không cần tạo bất ngờ bằng đổi đáp án sau khi người chơi hành động đúng.

### 4.3. Trình tự tối thiểu

```mermaid
flowchart TD
    A["Snapshot quan sát được phép"] --> B["Kiểm tra tuổi và tính hợp lệ"]
    B -->|"Hợp lệ"| C["Chọn giỏ và khóa định danh"]
    B -->|"Cũ hoặc sai"| R["Từ chối bắt đầu, không chốt điểm"]
    C --> D["Yêu cầu trình bày nhãn và tín hiệu tương đương"]
    D --> E{"Được xác nhận trong hạn?"}
    E -->|"Không"| F["Hủy lượt, không cộng điểm"]
    E -->|"Có"| G["Ghi mốc thông báo và thời điểm chốt"]
    G --> H["Nhận nút trong khoảng hợp lệ"]
    H --> I{"Đúng giỏ, đúng lượt, trước biên?"}
    I -->|"Có"| J["Giữ giỏ cho người chơi"]
    I -->|"Không"| K["Từ chối có lý do, không đổi kế hoạch"]
    J --> L["Đến mốc chốt: cập nhật điểm một lần"]
    K --> L
    L --> M["Nghỉ, rồi cho phép lượt mới"]
```

Sơ đồ là điều khiển logic, không chứng minh frame chứa nhãn đã tới mắt người chơi. Xác nhận trình bày trong ví dụ là điểm móc tích hợp và kiểm thử. Phải biết adapter xác nhận điều gì và độ trễ nào chưa được đo.

### 4.4. Khả năng tiếp cận không phải lớp trang trí

Chữ và hình dạng giảm phụ thuộc màu cố định, nhưng hai cách nhìn vẫn không thay kênh không thị giác. Tín hiệu quyết định lượt cần phương án tương đương phù hợp, như âm báo có nghĩa hoặc lời đọc; rung chỉ là bổ trợ tùy chọn. XAG 103 nhấn mạnh nhiều kênh cho thông tin quan trọng và không dùng màu làm dấu hiệu duy nhất. [XAG 103](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues)

Object có chữ và biểu tượng chưa chứng minh “hỗ trợ mọi người chơi”. Mã không có renderer, phát âm thanh hoặc đọc màn hình. Cần thử trên cấu hình đầu vào/đầu ra thực và với người chơi phù hợp.

## 5. Tính đúng khoảng cơ hội

### 5.1. Gọi tên các mốc

- **t_request:** tick yêu cầu tín hiệu.
- **t_ack:** tick adapter xác nhận theo hợp đồng trình bày.
- **W:** độ dài cửa sổ mô hình, tính bằng tick.
- **t_resolve = t_ack + W:** tick chốt kết quả.
- **t_input:** tick mô phỏng nhận nút đã chuẩn hóa.

Mã nhận nút đúng lượt và đúng giỏ khi:

**t_ack ≤ t_input < t_resolve**

Đây là khoảng nửa kín, nửa hở. Nút đúng tick chốt đã muộn. Không viết “trước khi hết giờ” mà bỏ ngỏ cách xử lý biên.

Nếu HUD hiện giây còn lại, phải lấy từ cùng thời hạn có thẩm quyền, không đếm độc lập. Nội suy có thể làm hình mượt nhưng không sửa thời hạn.

### 5.2. Ngân sách gồm nhiều phần

**B = N + D + E + Q + M**

- **N:** thời gian dành cho nhận ra tín hiệu.
- **D:** thời gian dành cho hiểu và chọn đáp án.
- **E:** thời gian dành cho thực hiện thao tác.
- **Q:** biên đường đi từ đầu vào tới tick xử lý.
- **M:** dự phòng, trong mô hình ít nhất một tick.

Điều kiện tĩnh là **W ≥ B**. Ví dụ N=2, D=3, E=2, Q=1, M=1 nên B=9. Đây là **giả định bộ kiểm thử**, không phải số đo người chơi hay chuẩn phản xạ phổ quát.

Vì sao M phải ít nhất 1? Nếu thời gian thực hiện tối đa là N+D+E+Q tick từ mốc tín hiệu, nút dự kiến tới ở t_ack+N+D+E+Q. Khoảng cuối bị loại trừ nên mốc này phải nhỏ hơn t_ack+W. Một tick dự phòng biểu đạt bất đẳng thức chặt bằng số nguyên. Cho M=0 rồi chỉ kiểm tra W≥B có thể chấp nhận cấu hình hoàn tất đúng biên đã bị từ chối.

Ví dụ t_ack=3, W=18, nên chốt ở tick 21. Nút tick 12 hợp lệ; tick 20 vẫn hợp lệ; tick 21 không hợp lệ. Ở 20 tick/giây, cửa sổ mô hình là 900 ms, nhưng tick nhập cuối hợp lệ nằm trước mốc chốt một tick.

### 5.3. Ba nghĩa của “đã hiện”

1. Tạo sự kiện yêu cầu tín hiệu.
2. Adapter đưa tín hiệu cần thiết vào trạng thái trình bày theo quy ước.
3. Người chơi đã nhận ra và hiểu.

Mã chỉ mô hình hóa nghĩa thứ hai bằng ack. Nó không quan sát nghĩa thứ ba. Xác nhận sau khi gửi lệnh vẽ cũng chưa chứng minh frame xuất hiện trên màn hình vật lý hoặc âm thanh đã được nghe.

Do đó, field modelWindow là bằng chứng về thời hạn nội bộ, không phải số đo “người chơi có 900 ms để hiểu”. Muốn đo trải nghiệm phải có mốc pipeline phù hợp và thiết bị mục tiêu. Không trừ timestamp thuộc hai đồng hồ chưa ánh xạ.

### 5.4. Nếu tín hiệu không được xác nhận

Quy tắc bảo thủ của ca: nếu chưa nhận ack trước t_request+ackTimeout, hủy và không cho robot điểm. Ở đúng biên timeout, ack bị từ chối. Robot nghỉ rồi mới thử lại.

Chính sách này không phạt người chơi vì tín hiệu chưa xác nhận, không treo vòng game vô hạn, không cho ack lặp kéo dài lượt. Nhưng nó cần giám sát: lỗi UI liên tiếp có thể làm game mất thử thách.

“Không ai bị trừ điểm” chưa đủ để kết luận hệ thống tốt. Hủy liên tục phải thành lỗi có thể điều tra, không là cơ chế bí mật để giữ tỷ lệ thắng.

### 5.5. Thời hạn UI khác luật thời gian cốt lõi

Hướng dẫn tự biến mất khi chưa đọc xong khác lượt chọn giỏ có thời gian trong luật chơi. XAG 116 áp dụng cho thời hạn tương tác UI không phải cơ chế chơi cốt lõi; không được lấy con số của trang đó làm ngưỡng bắt buộc cho mọi cửa sổ gameplay. [XAG 116](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits)

Hãy cho học luật không giới hạn thời gian, xem lại hướng dẫn và thử hỗ trợ trước khi vào lượt. Đừng đặt việc chọn hỗ trợ dưới một đồng hồ đếm ngược mới.

## 6. Cơ hội đối ứng phải thực sự tồn tại

### 6.1. Một nút còn sáng chưa đủ

Nút có thể còn sáng nhưng menu đang chiếm đầu vào. Người chơi có thể biết phải bấm A nhưng nhãn chưa cập nhật sau remap. Hai robot có thể cùng yêu cầu hai thao tác loại trừ nhau tại một tick.

Kiểm tra cơ hội đối ứng cần xét:

- Quyền nhập hiện tại, không chỉ màu nút.
- Thao tác có được phép trong trạng thái hiện tại không.
- Đầu vào remap được chuyển thành hành động logic gì.
- Các hành động đồng thời có làm tập đáp án chung rỗng không.
- Khoảng nghỉ có giúp chuẩn bị lượt sau theo mục tiêu thiết kế không.

Ca học giới hạn **một lượt thông báo cùng lúc**. Nó không chứng minh tính khả thi của nhiều NPC đồng thời.

### 6.2. Sai đáp án khác hệ thống không nhận đáp án

- Sai giỏ: lý do wrong_lane, được thử lại nếu còn thời gian.
- Đúng lượt nhưng hết hạn: too_late.
- ID lượt cũ: stale_token.
- Chưa vào giai đoạn thông báo: not_announced.
- Bấm lại sau giữ giỏ: already_reserved, không cộng thêm.

Đây là lý do debug, không nhất thiết đưa nguyên lên HUD. Có thể dùng câu “Chưa có lượt để nhận”, “Lượt đã kết thúc”, “Bạn đã giữ giỏ A”; bản ghi kỹ thuật vẫn cần đủ chi tiết.

Trong game có chi phí cho thao tác sai, phải nêu trước. Không thêm chi phí ngầm để chữa việc nguyên mẫu quá dễ.

### 6.3. Không dùng đoán trước để chữa cửa sổ bất khả thi

Người chơi có thể thuộc mẫu và bấm trước khi thấy nhãn. Đó có thể là kỹ năng hợp lệ. Nhưng nếu thiết kế hứa “xem tín hiệu rồi đáp lại”, không dùng các lượt đoán trước để chứng minh cửa sổ sau tín hiệu là đủ.

Tách dữ liệu: nhập trước khi tín hiệu khả dụng; nhập trong hạn; không nhập; nhập muộn; lượt có tín hiệu thiếu hoặc trễ. Code từ chối trước announced và chưa có buffer nút đoán trước. Thêm buffer cần quy tắc tuổi tối đa, ràng buộc lượt và giữ phím qua nhiều lượt.

## 7. Tăng thử thách mà không đổi luật ngầm

### 7.1. Các núm thay đổi những thứ khác nhau

| Núm | Thay đổi | Không dùng để che |
| --- | --- | --- |
| Cửa sổ | Áp lực thời gian | Tín hiệu mất hoặc tới muộn |
| Khoảng nghỉ | Nhịp độ | Người chơi bị khóa nhập |
| Số mẫu ý định | Nhu cầu nhận biết | Biểu tượng chưa được dạy |
| Chất lượng chọn của NPC | Thử thách chiến lược | Đọc thông tin ẩn hoặc nút tương lai |
| Giới hạn sai sót | Áp lực nguồn lực | Lỗi adapter giao tín hiệu |
| Hỗ trợ tự động | Yêu cầu thao tác | Tước quyền chọn không giải thích |

Mô tả kỳ vọng cụ thể: “Lượt nhanh hơn, vẫn báo trước một giỏ” tốt hơn nhãn đánh giá người chơi. Preset và điều chỉnh từng cơ chế giúp chọn yêu cầu phù hợp. XAG 108 nhấn mạnh nhiều lựa chọn và cách đặt tên tôn trọng. [XAG 108](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options)

### 7.2. Bộ preset minh họa

Các số này thuộc mô hình học tập, không phải dữ liệu cân bằng của game đã phát hành:

| Preset | Cửa sổ tick | Thời lượng ở 20 Hz | Ngân sách giả định | Giỏ sau thông báo |
| --- | --- | --- | --- | --- |
| Thư thả | 30 | 1.50 giây | 9 tick | Khóa |
| Làm quen | 24 | 1.20 giây | 9 tick | Khóa |
| Tiêu chuẩn | 18 | 0.90 giây | 9 tick | Khóa |
| Nhanh | 12 | 0.60 giây | 9 tick | Khóa |

Code dùng standard-v1. Có thể tạo profile khác bằng hàm profile và spec; chưa có menu chọn preset.

Nếu cấu hình đầu vào cần ngân sách mô hình 4+7+6+2+3=22 tick, cửa sổ 12 và 18 không đạt. Có thể tăng cửa sổ, thêm nhận giỏ không áp lực hoặc đổi tương tác. Không gắn nhãn “thiếu kỹ năng” khi rào cản thao tác chưa đáp ứng nhu cầu người chơi.

### 7.3. Thay cấu hình ở ranh giới nào?

Không rút thời hạn của lượt đã thông báo. Một chính sách đơn giản: chụp profile khi bắt đầu; thay đổi áp dụng từ lượt mới.

Nếu người chơi tăng thời gian hỗ trợ giữa lượt, có thể chủ động kéo dài ngay, nhưng phải là luật riêng đồng bộ HUD, thời hạn và bản ghi. Không dùng một hàm vừa có lúc kéo dài vừa có lúc rút ngắn bất ngờ.

Ví dụ giữ profile bất biến cho cả GardenRound. Muốn thay, kết thúc/hủy lượt theo luật rồi tạo controller mới với profile đã kiểm tra. Chưa có hot reload trong mã.

### 7.4. Ngẫu nhiên không cho phép kết quả vô lý

Ngẫu nhiên có thể chọn giữa phương án hợp lệ trước thông báo. Nó không được thay giỏ đã cam kết hoặc vượt hợp đồng cơ hội đối ứng.

Nếu thêm ngẫu nhiên: lọc tập hợp hợp lệ trước; ghi seed/state hoặc lựa chọn; tách luồng gameplay khỏi trang trí; khóa phiên bản thuật toán nếu cần replay; kiểm tra chuỗi bất lợi chứ không chỉ xác suất trung bình.

Godot có seed/state để tái lập chuỗi; tài liệu cũng cảnh báo thuật toán bên dưới là chi tiết triển khai. Một seed không bảo đảm replay qua mọi phiên bản engine. [Godot RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html)

Mã bên dưới dùng luân phiên xác định trên danh sách giỏ quan sát được đã sắp xếp. Không có số ngẫu nhiên, học tăng cường hoặc dự đoán người chơi.

## 8. Sản phẩm mẫu: robot tranh giỏ có báo trước

### 8.1. Đề bài, giả định và đầu ra

Có ba giỏ ảo A, B, C. Mỗi lượt tranh một điểm:

- Khi rảnh, nhận snapshot quan sát gồm at và lanes.
- Chọn một giỏ trong snapshot rồi giữ cố định.
- Yêu cầu hiện nhãn với giỏ và token.
- Chờ xác nhận trình bày trước hạn tám tick.
- Sau xác nhận mở cửa sổ 18 tick.
- Nút đúng giỏ và token trong cửa sổ giữ điểm cho người chơi.
- Đến tick chốt, cộng một điểm cho người đã giữ, hoặc robot nếu chưa ai giữ.
- Nếu tín hiệu không được xác nhận trong hạn, hủy và không cộng điểm.
- Sau chốt hoặc hủy, nghỉ mười tick.
- Reset scene hủy lượt cũ và đặt lại điểm; tick toàn cục vẫn tăng.

Giỏ không biến mất trong lượt. Chưa có chuyển động, vật lý, mạng hay nhiều robot cùng chạy. “Giữ giỏ” chỉ là cờ logic.

Đầu ra cần có: trace chốt tick 21, token 1/1, giỏ A, xác nhận ở 3, nút đúng ở 12, điểm người chơi tăng một. Ca bấm đúng tick 21 bị từ chối. Ca không giao được thông báo hủy mà không cho robot điểm.

### 8.2. Lý do chọn cấu trúc

**Khóa ý định:** tách lựa chọn trước tín hiệu khỏi phản ứng sau tín hiệu; kiểm tra được việc đổi đáp án ngầm.

**Token scene/lượt:** callback và nút trễ không tác động sang lượt khác. Đây là định danh tương quan, không phải chứng thực bảo mật.

**Thời hạn bắt đầu từ ack:** kiểm tra chính sách “chưa xác nhận thì chưa chốt”. Không đo nhận thức người chơi; chỉ tạo biên adapter rõ hơn.

**Từ chối nút sai nhưng không sửa kế hoạch:** tách hành vi người chơi khỏi quyền đổi luật của đối thủ. Cho thử lại sau bấm nhầm là luật riêng của ca.

**Log tối đa 64 sự kiện:** chẩn đoán không tăng vô hạn. Nó là lịch sử gần đây, không phải replay đầy đủ.

**Kiểm tra cú pháp trước khi chạy tick:** gói vừa có start hợp lệ vừa có lane sai không được tạo nửa hành động rồi ném lỗi. Từ chối gameplay như “đang bận” là sự kiện thường; dữ liệu sai cấu trúc là lỗi đầu vào.

### 8.3. Thứ tự mỗi tick

1. Kiểm tra tick liên tiếp và toàn bộ gói lệnh.
2. Kết thúc nghỉ nếu đến hạn.
3. Thử bắt đầu lượt.
4. Nhận xác nhận tín hiệu.
5. Hủy pending khi chạm timeout.
6. Nhận nút theo khoảng nửa hở.
7. Chốt announced khi đến hạn.

Mô hình có thể nhận start và ack trong cùng tick; điều này không nói renderer thật hoàn tất hiển thị trong cùng callback. Nút đúng tick chốt vẫn muộn dù bước nút đứng trước bước chốt. Chính điều kiện thời gian quyết định, không phải thứ tự ngẫu nhiên của component.

## 9. Ví dụ JavaScript chạy độc lập

Lưu khối sau thành readable-garden-ai.cjs trong khu thực hành của bạn và chạy bằng Node.js. Không cần package ngoài. Chương trình không ghi tệp, không mở mạng, không dùng đồng hồ thật. Mọi sự kiện trình bày đều là dữ liệu mô phỏng.

```javascript
"use strict";
const assert = require("node:assert/strict");
const LANES = ["A", "B", "C"];
const MAX_TICK = 1_000_000;
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function plain(o) {
  return o !== null && typeof o === "object" && !Array.isArray(o)
    && Object.getPrototypeOf(o) === Object.prototype;
}
function keys(o, expected) {
  if (!plain(o) || Object.keys(o).some(k => !expected.includes(k)))
    throw new TypeError("unknown fields");
}
function integer(n, lo, hi, name) {
  if (!Number.isSafeInteger(n) || n < lo || n > hi)
    throw new RangeError(name);
  return n;
}
function lane(x) {
  if (!LANES.includes(x)) throw new RangeError("lane");
  return x;
}
function token(x) {
  if (typeof x !== "string" || !/^[1-9]\d*\/[1-9]\d*$/.test(x))
    throw new TypeError("token");
  return x;
}
function copy(x) { return JSON.parse(JSON.stringify(x)); }
function profile(x) {
  keys(x, ["id", "window", "recovery", "ackTimeout", "maxAge", "budget"]);
  if (typeof x.id !== "string" || !/^[a-z0-9-]{1,32}$/.test(x.id))
    throw new TypeError("profile id");
  const window = integer(x.window, 1, 200, "window");
  const recovery = integer(x.recovery, 1, 200, "recovery");
  const ackTimeout = integer(x.ackTimeout, 1, 100, "ackTimeout");
  const maxAge = integer(x.maxAge, 0, 100, "maxAge");
  keys(x.budget, ["notice", "decide", "execute", "queue", "margin"]);
  const budget = {};
  for (const k of ["notice", "decide", "execute", "queue", "margin"])
    budget[k] = integer(x.budget[k], 0, 200, "budget." + k);
  if (budget.margin < 1) throw new RangeError("one-tick margin required");
  const required = Object.values(budget).reduce((a, b) => a + b, 0);
  if (required < 1 || window < required) throw new RangeError("infeasible window");
  return Object.freeze({
    id: x.id, window, recovery, ackTimeout, maxAge,
    budget: Object.freeze(budget), required
  });
}
function spec(p, changes = {}) {
  return { id: p.id, window: p.window, recovery: p.recovery,
    ackTimeout: p.ackTimeout, maxAge: p.maxAge, budget: copy(p.budget), ...changes };
}
const STANDARD = profile({
  id: "standard-v1", window: 18, recovery: 10, ackTimeout: 8, maxAge: 4,
  budget: { notice: 2, decide: 3, execute: 2, queue: 1, margin: 1 }
});
function input(x, t) {
  keys(x, ["start", "ack", "press"]);
  const out = {};
  if (own(x, "start")) {
    keys(x.start, ["at", "lanes"]);
    integer(x.start.at, 0, t, "observation tick");
    const a = x.start.lanes;
    if (!Array.isArray(a) || a.length < 1 || a.length > LANES.length)
      throw new RangeError("visible lanes");
    a.forEach(lane);
    if (new Set(a).size !== a.length) throw new RangeError("duplicate lane");
    out.start = { at: x.start.at, lanes: a.slice().sort() };
  }
  if (own(x, "ack")) out.ack = token(x.ack);
  if (own(x, "press")) {
    keys(x.press, ["token", "lane"]);
    out.press = { token: token(x.press.token), lane: lane(x.press.lane) };
  }
  return out;
}
class GardenRound {
  constructor(p = STANDARD) {
    // Recompile a copied contract rather than retaining mutable caller data.
    this.p = profile({
      id: p.id, window: p.window, recovery: p.recovery,
      ackTimeout: p.ackTimeout, maxAge: p.maxAge, budget: copy(p.budget)
    });
    this.now = -1;
    this.scene = 1;
    this.seq = 0;
    this.mode = "idle";
    this.action = null;
    this.readyAt = 0;
    this.history = [];
    this.points = { player: 0, npc: 0 };
  }
  emit(type, fields = {}) {
    const event = { tick: this.now, type, ...fields };
    this.events.push(event);
    this.history.push(copy(event));
    if (this.history.length > 64) this.history.shift();
  }
  tick(t, raw = {}) {
    integer(t, 0, MAX_TICK, "tick");
    if (t !== this.now + 1) throw new RangeError("sequential ticks required");
    const cmd = input(raw, t); // Complete syntax validation before mutation.
    this.events = [];
    this.now = t;
    if (this.mode === "recover" && t >= this.readyAt) {
      this.mode = "idle";
      this.emit("ready");
    }
    if (cmd.start) {
      if (this.mode !== "idle") this.emit("start_rejected", { why: "busy" });
      else if (t - cmd.start.at > this.p.maxAge)
        this.emit("start_rejected", { why: "stale_observation" });
      else {
        const chosen = cmd.start.lanes[this.seq % cmd.start.lanes.length];
        this.seq += 1;
        this.action = {
          token: this.scene + "/" + this.seq, lane: chosen,
          startedAt: t, ackBefore: t + this.p.ackTimeout,
          shownAt: null, resolveAt: null, inputAt: null, profile: this.p.id
        };
        this.mode = "pending";
        this.emit("notice_requested", {
          token: this.action.token, lane: chosen, ackBefore: this.action.ackBefore
        });
      }
    }
    const a = this.action;
    if (cmd.ack) {
      if (!a || cmd.ack !== a.token)
        this.emit("ack_rejected", { why: "stale_token" });
      else if (this.mode !== "pending")
        this.emit("ack_rejected", { why: "not_pending" });
      else if (t >= a.ackBefore)
        this.emit("ack_rejected", { why: "ack_timeout" });
      else {
        a.shownAt = t;
        a.resolveAt = t + this.p.window;
        this.mode = "announced";
        this.emit("notice_acknowledged", { token: a.token, resolveAt: a.resolveAt });
      }
    }
    if (this.mode === "pending" && t >= a.ackBefore) {
      this.emit("cancelled", { token: a.token, why: "not_presented" });
      this.action = null;
      this.mode = "recover";
      this.readyAt = t + this.p.recovery;
    }
    if (cmd.press) {
      const current = this.action;
      let why = null;
      if (!current || cmd.press.token !== current.token) why = "stale_token";
      else if (this.mode !== "announced") why = "not_announced";
      else if (t >= current.resolveAt) why = "too_late";
      else if (cmd.press.lane !== current.lane) why = "wrong_lane";
      else if (current.inputAt !== null) why = "already_reserved";
      if (why) this.emit("press_rejected", { why });
      else {
        current.inputAt = t;
        this.emit("reserved", { token: current.token, lane: current.lane });
      }
    }
    const current = this.action;
    if (this.mode === "announced" && t >= current.resolveAt) {
      const winner = current.inputAt !== null ? "player" : "npc";
      this.points[winner] += 1;
      this.emit("resolved", {
        token: current.token, lane: current.lane, winner,
        shownAt: current.shownAt, resolveAt: current.resolveAt,
        inputAt: current.inputAt,
        modelWindow: current.resolveAt - current.shownAt,
        profile: current.profile
      });
      this.action = null;
      this.mode = "recover";
      this.readyAt = t + this.p.recovery;
    }
    return copy(this.events);
  }
  request() {
    if (!this.action || !["pending", "announced"].includes(this.mode)) return null;
    return {
      token: this.action.token, lane: this.action.lane,
      text: "Robot sẽ chọn giỏ " + this.action.lane,
      symbol: "basket-" + this.action.lane
    };
  }
  playerView() {
    if (this.mode !== "announced") return { status: this.mode, intent: null };
    return {
      status: "announced", intent: this.request(),
      ticksRemaining: Math.max(0, this.action.resolveAt - this.now)
    };
  }
  debug() {
    return copy({
      now: this.now, scene: this.scene, seq: this.seq, mode: this.mode,
      action: this.action, readyAt: this.readyAt,
      points: this.points, history: this.history
    });
  }
  resetScene(nextScene) {
    integer(nextScene, this.scene + 1, MAX_TICK, "new scene");
    this.scene = nextScene;
    this.mode = "idle";
    this.action = null;
    this.readyAt = this.now + 1;
    this.points = { player: 0, npc: 0 };
    this.history = [];
    // Keep now and seq monotonic; no old action can become current again.
  }
}
function advance(g, t) {
  while (g.now < t) g.tick(g.now + 1);
}
function announce(g, at = 0, shown = 3, lanes = ["A", "B", "C"]) {
  advance(g, at - 1);
  if (shown === at) {
    const d = g.debug();
    g.tick(at, { start: { at, lanes }, ack: d.scene + "/" + (d.seq + 1) });
    return g.request();
  }
  g.tick(at, { start: { at, lanes } });
  const req = g.request();
  advance(g, shown - 1);
  g.tick(shown, { ack: req.token });
  return req;
}
let checks = 0;
function eq(a, b) { assert.deepEqual(a, b); checks += 1; }
function yes(a) { assert.ok(a); checks += 1; }
function bad(fn) { assert.throws(fn); checks += 1; }
const g = new GardenRound();
const req = announce(g);
eq(req.lane, "A");
eq(g.debug().action.resolveAt, 21);
g.tick(4, { ack: req.token }); // Duplicate acknowledgement cannot postpone.
eq(g.debug().action.resolveAt, 21);
advance(g, 11);
g.tick(12, { press: { token: req.token, lane: "A" } });
advance(g, 21);
const success = g.debug().history.find(e => e.type === "resolved");
eq(success.winner, "player");
eq(success.inputAt, 12);
eq(success.modelWindow, 18);
const boundary = new GardenRound();
const bReq = announce(boundary);
advance(boundary, 20);
const last = boundary.tick(21, { press: { token: bReq.token, lane: "A" } });
eq(last.filter(e => e.type === "press_rejected")[0].why, "too_late");
eq(boundary.debug().points, { player: 0, npc: 1 });
const unseen = new GardenRound();
unseen.tick(0, { start: { at: 0, lanes: ["B"] } });
const old = unseen.request();
advance(unseen, 7);
const timedOut = unseen.tick(8, { ack: old.token });
yes(timedOut.some(e => e.type === "cancelled"));
eq(unseen.debug().points, { player: 0, npc: 0 });
const scene = new GardenRound();
const sReq = announce(scene);
scene.resetScene(2);
const rejected = scene.tick(4, { ack: sReq.token, press: { token: sReq.token, lane: "A" } });
eq(rejected.map(e => e.why), ["stale_token", "stale_token"]);
eq(scene.debug().points, { player: 0, npc: 0 });
bad(() => profile(spec(STANDARD, { window: 8 })));
bad(() => profile(spec(STANDARD, { budget: { ...STANDARD.budget, notice: NaN } })));
bad(() => profile(spec(STANDARD, { surprise: true })));
bad(() => new GardenRound().tick(1));
const atomic = new GardenRound();
const before = atomic.debug();
bad(() => atomic.tick(0, {
  start: { at: 0, lanes: ["A"] }, press: { token: "1/1", lane: "D" }
}));
eq(atomic.debug(), before);
const aView = new GardenRound(), bView = new GardenRound();
aView.tick(0, { start: { at: 0, lanes: ["C", "A"] } });
bView.tick(0, { start: { at: 0, lanes: ["A", "C"] } });
eq(aView.request(), bView.request());
eq(aView.playerView().intent, null);
const detached = aView.request();
detached.lane = "B";
eq(aView.request().lane, "A");
const stale = new GardenRound();
advance(stale, 4);
eq(stale.tick(5, { start: { at: 0, lanes: ["B"] } })[0].why, "stale_observation");
eq(stale.request(), null);
for (let window = 9; window <= 45; window += 1) {
  for (let ackDelay = 0; ackDelay < 8; ackDelay += 1) {
    const p = profile(spec(STANDARD, { id: "sweep", window }));
    for (const offset of [0, window - 1, window]) {
      const c = new GardenRound(p);
      const r = announce(c, 0, ackDelay);
      const pressAt = ackDelay + offset;
      // For offset=0, ack and press share one simulation tick.
      if (offset === 0) {
        // announce already consumed that tick, so replay with a combined command.
        const d = new GardenRound(p);
        d.tick(0, {
          start: { at: 0, lanes: ["A"] },
          ...(ackDelay === 0 ? { ack: "1/1", press: { token: "1/1", lane: "A" } } : {})
        });
        if (ackDelay > 0) {
          advance(d, ackDelay - 1);
          d.tick(ackDelay, { ack: "1/1", press: { token: "1/1", lane: "A" } });
        }
        advance(d, ackDelay + window);
        eq(d.debug().points, { player: 1, npc: 0 });
      } else {
        advance(c, pressAt - 1);
        c.tick(pressAt, { press: { token: r.token, lane: "A" } });
        advance(c, ackDelay + window);
        eq(c.debug().points.player, offset < window ? 1 : 0);
        eq(c.debug().points.npc, offset < window ? 0 : 1);
      }
      const plan = c.debug().action;
      if (plan) eq(plan.lane, "A");
    }
  }
}
const wrong = new GardenRound();
const wr = announce(wrong, 0, 1);
wrong.tick(2, { press: { token: wr.token, lane: "C" } });
wrong.tick(3, { press: { token: wr.token, lane: "A" } });
wrong.tick(4, { start: { at: 4, lanes: ["B"] } });
eq(wrong.request().lane, "A"); // Committed intent cannot follow player input.
advance(wrong, 19);
eq(wrong.debug().points.player, 1);
const many = new GardenRound();
for (let round = 0; round < 100; round += 1) {
  const t = many.now + 1;
  const r = announce(many, t, t, ["A", "B", "C"]);
  many.tick(t + 1, { press: { token: r.token, lane: r.lane } });
  advance(many, t + STANDARD.window + STANDARD.recovery);
  yes(many.debug().history.length <= 64);
}
eq(many.debug().points, { player: 100, npc: 0 });
console.log(JSON.stringify({ checks, sample: success,
  deadline: boundary.debug().points, longRun: many.debug().points }, null, 2));
```


### 9.1. Kết quả mẫu và cách đọc

Đầu ra có 1.902 phép kiểm tra được đếm trong harness. Phần sample mô tả một lượt đã chốt, không phải hành động dự kiến. Các field quan trọng:

- tick và resolveAt đều là 21.
- winner là player.
- shownAt là 3, inputAt là 12.
- modelWindow là 18.
- profile là standard-v1.
- Ca deadline có player bằng 0, npc bằng 1.
- Chuỗi longRun có player bằng 100, npc bằng 0.

Chương trình chủ động bấm đúng trong chuỗi dài, nên kết quả 100/100 chỉ kiểm tra cộng điểm và giới hạn log. Nó không chứng minh người chơi thật sẽ thắng 100%, cũng không phải benchmark CPU.

Có hai loại từ chối:

- **Ném lỗi trước mutation:** cấu trúc field lạ, lane sai, tick nhảy cóc, ngân sách không hợp lệ. Người tích hợp phải sửa dữ liệu hoặc chặn yêu cầu trước khi đưa vào controller.
- **Sự kiện từ chối gameplay:** busy, stale_observation, wrong_lane, too_late. Đây có thể là điều bình thường trong phiên chơi và phải được xử lý mà không làm hỏng controller.

Đừng bắt mọi exception rồi im lặng đổi sang nhận điểm cho robot. Cách đó biến lỗi kỹ thuật thành kết quả gameplay khó giải thích.

### 9.2. Những gì bộ quét biên thực sự kiểm tra

Vòng lặp quét:

- 37 độ dài cửa sổ từ 9 đến 45 tick.
- 8 độ trễ ack từ 0 đến 7 tick.
- Nhập ở đầu cửa sổ, tick cuối hợp lệ và đúng biên cuối.
- Điểm người chơi hoặc robot theo điều kiện khoảng.
- Giỏ đã cam kết vẫn là A khi còn hành động.

Bộ quét không ước lượng phản xạ, độ tương phản hay hiệu quả lời đọc. Các giá trị tick là số được cung cấp trực tiếp. Nó hữu ích vì phát hiện nhiều tổ hợp lỗi một-tick, không phải vì mô phỏng con người chính xác.

Ca timeout còn kiểm tra ack tại tick 8 bị từ chối khi start ở 0. Đừng đổi một phía sang “nhỏ hơn hoặc bằng” mà quên sửa phía còn lại của hợp đồng.

### 9.3. Một vài quyết định cố ý đơn giản

**Không tiêu hao khi bấm nhầm:** làm rõ tác động của thời hạn, không trộn thêm hệ thống chi phí.

**Chốt điểm ở cuối cửa sổ:** sự kiện reserved chưa phải điểm. UI có thể báo “đã giữ”, nhưng điểm tổng chỉ nhận từ resolved. Nếu kết thúc scene giữa hai mốc, ca này không giữ điểm chưa chốt.

**Không nhận start khi đang bận:** một pending chưa được giao tín hiệu cũng giữ quyền sở hữu controller. Không có hàng đợi start ẩn sẽ bật ra ngay sau khi hết nghỉ.

**Tick phải liên tiếp:** không cho gọi một bước từ 0 sang 100 rồi giả vờ xử lý đủ cue, input và thời hạn. Engine thật cần chính sách cho backlog. Đây không phải hệ thống thời gian tùy ý.

**Giới hạn MAX_TICK:** bộ thử có chân trời hữu hạn. Game chạy lâu cần chiến lược số nguyên và vòng đời phiên phù hợp; không đặt tick về 0 trong khi còn callback của phiên cũ.

**Lớp và dữ liệu debug không phải biên bảo mật:** JavaScript trong ca cho đọc field để học và kiểm thử. Trong sản phẩm, API được phép sửa state phải được thu hẹp; replay và mạng cần cơ chế riêng.

## 10. Tích hợp vào engine mà không làm sai lời hứa

### 10.1. Chỉ một hệ thống quyết định thời hạn

Trong Godot, cập nhật theo frame và cập nhật vật lý cố định là các nhịp khác nhau; không mặc định số lần vẽ là số tick. Tài liệu xử lý giúp xác định chỗ tích hợp, nhưng không thay việc bạn định nghĩa thứ tự command và chốt kết quả. [Godot processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html)

Một cách phân chia:

1. Adapter input thu thao tác thiết bị, chuẩn hóa thành hành động logic.
2. Dispatcher gắn yêu cầu với tick nhận và token đang hiển thị.
3. Simulation xử lý đúng một bước cho mỗi tick.
4. Presentation đọc sự kiện và snapshot, không tự đổi điểm.
5. Kênh debug đọc lý do quyết định và kết quả chấp nhận/từ chối.

Không để animation event, UI timer và controller AI cùng gọi cộng điểm. Cả ba có thể nhìn thấy mốc chốt, nhưng chỉ một đường có thẩm quyền ghi kết quả.

### 10.2. Hợp đồng của adapter ack

Trước khi dùng ack thật, viết rõ điều kiện. Ví dụ:

- Nhãn đúng token đã được tạo và nằm trong vùng bố trí dự kiến.
- Trạng thái overlay không ngăn thông tin chính theo chính sách game.
- Kênh tương đương đang được người chơi chọn đã nhận yêu cầu.
- Không có lỗi thiết bị hoặc scene khiến thông báo thuộc phiên cũ.
- Adapter ghi được mốc nó xác nhận, không tự điền lại thời gian cũ cho đẹp số.

Các điều kiện này vẫn không chứng minh người chơi đã nhìn hoặc nghe. Chúng chỉ làm “đã gửi thông báo” bớt mơ hồ.

Không chờ toàn bộ kênh tùy chọn. Người đã tắt rung không nên bị treo lượt vì không có xác nhận từ tay cầm. Hãy định nghĩa tập kênh **bắt buộc cho cấu hình hiện tại**, có phương án thay thế khi một kênh không hoạt động, và cho biết trạng thái đó trong UI cài đặt.

Nếu kênh được chọn không đáp ứng được tốc độ, giải pháp có thể là tăng thời gian hoặc đổi nhịp chơi. Không đánh dấu ack sớm trước khi cung cấp nội dung cần thiết chỉ để vượt watchdog.

### 10.3. Tạm dừng và mất focus

Ví dụ không đọc đồng hồ thật, nên “pause” nghĩa là không gọi tick mới. Engine vẫn có thể chạy UI theo đồng hồ riêng. Khi tiếp tục:

- Không bù một loạt lượt đã chốt trong lúc người chơi không có quyền nhập.
- Không phát mọi âm báo tồn từ scene cũ.
- Khôi phục đúng token và thời hạn theo chính sách pause.
- Đưa tín hiệu còn hiệu lực về trạng thái rõ ràng nếu cần.
- Không coi nút đang giữ trong menu là một lần bấm nhận giỏ mới.

Nếu thiết kế không cho pause trong một chế độ cụ thể, đó là ràng buộc cần công bố và kiểm thử riêng. Ca đơn người chơi này không triển khai phiên trực tuyến và không giải quyết đồng hồ máy chủ.

Mất focus không nhất thiết là cố tình bỏ lượt. Với chế độ đơn người chơi, có thể tạm dừng trước khi mở lượt mới. Quyết định nào cũng phải nhất quán; đừng ở một màn hình thì pause, ở màn hình khác lại để NPC tiếp tục nhận điểm.

### 10.4. Frame hitch và trình bày bị trễ

Vòng game có thể chạy nhiều tick để bắt kịp sau một frame chậm. Nếu mở tín hiệu và chốt nó trong cùng frame vẽ cuối cùng, người chơi không hề thấy toàn bộ cửa sổ theo thời gian thực dù trace mô phỏng đủ 18 tick.

Chính sách cần phân biệt:

- Logic vẫn chạy nhưng không giao được tín hiệu: pending timeout có thể hủy.
- Đã giao tín hiệu, sau đó renderer chậm: mã hiện tại **không tự phát hiện**.
- Đã giao hình nhưng âm thanh quan trọng trễ: cần đo/giám sát kênh tương ứng.
- Thiết bị đầu vào được lấy mẫu trễ: cần biết khi nào command tới simulation, không tự sửa timestamp hồi tố.

Một cách xử lý trong nguyên mẫu là phát hiện điều kiện suy giảm và không bắt đầu lượt mới, hoặc hủy lượt theo luật hỗ trợ đã công bố. Đừng dùng “AI chờ thêm tùy cảm giác” mà không có định danh, lý do và dữ liệu tái hiện.

### 10.5. Thêm thế giới giỏ động

Mã giả định giỏ hợp lệ suốt lượt. Nếu người chơi hoặc hệ thống khác có thể lấy hạt:

1. Tách kế hoạch chọn giỏ khỏi giao dịch nhận giỏ.
2. Khi chốt, kiểm tra lại giỏ còn hợp lệ.
3. Nếu điều kiện không còn, phát cancelled với lý do có tên.
4. Xóa tín hiệu của token đó.
5. Không tự chuyển sang giỏ khác trong cùng lời hứa.
6. Chọn kế hoạch mới vào lượt sau, với thông báo mới.

Muốn cho nhiều người tranh cùng giỏ, phải quy định hòa và thứ tự nhận command. Không dựa vào thứ tự duyệt object trong scene để quyết định bên thắng.

## 11. Quan sát và cân bằng bằng bằng chứng phù hợp

### 11.1. Đặt câu hỏi trước khi thu số

Thay vì hỏi “AI có công bằng không?” quá rộng, hãy viết giả thuyết có thể kiểm tra:

- Người mới có phân biệt được “sắp chọn” và “đã nhận” mà không đọc debug không?
- Người tắt âm thanh có biết giỏ nào được chọn không?
- Người dùng kênh không thị giác đã cấu hình có nhận cùng nội dung quyết định không?
- Sau một lượt bỏ lỡ, họ có giải thích đúng nguyên nhân không?
- Có cấu hình nào liên tục hết giờ trước khi thao tác có thể tới simulation không?
- Nhận biết chậm do biểu tượng lạ hay do cửa sổ ngắn?
- Nhiều hiệu ứng trang trí có che tín hiệu chính không?

Một phép thử có ích phải cho thấy đường sửa. Chỉ biết “6/10 người thua” chưa nói nên đổi biểu tượng, thời gian, mapping phím hay chất lượng quyết định NPC.

### 11.2. Học luật, chơi và xem lại là ba bước khác nhau

Một quy trình cho ca nhà kính:

1. Cho xem và thử giỏ A không có thời hạn.
2. Hỏi người thử diễn giải nhãn bằng lời của họ.
3. Cho một số lượt có thời hạn với mức họ chọn.
4. Giữ log kỹ thuật vừa đủ để đối chiếu sự cố.
5. Xem lại một lượt cụ thể, hỏi “Bạn nghĩ robot định làm gì? Bạn định làm gì?”
6. Chỉ thay một nhóm biến chính rồi thử lại.

Không cần bắt người chơi đoán lý do code. Nếu họ không hiểu nhãn, sửa tín hiệu trước khi kết luận cần rèn phản xạ.

Cho phép tạm dừng hoặc kết thúc thử nghiệm và không biến bỏ cuộc thành thất bại cá nhân. Đoạn này là hướng dẫn xây dựng thử nghiệm tự nguyện trong phát triển game, không phải kết quả một nghiên cứu đã thực hiện.

### 11.3. Log tối thiểu và dữ liệu không cần thu

Một bản ghi lượt có thể chứa:

- Phiên bản build, profile và hợp đồng thời gian.
- Token, giỏ đã khóa và các tick request/ack/resolve.
- Kết quả đầu vào đã chuẩn hóa: đúng, sai, muộn, thiếu.
- Trạng thái pause/overlay hoặc adapter nếu cần để giải thích.
- Kết quả cuối và lý do hủy.

Không cần thu chuỗi phím của ứng dụng khác, âm thanh phòng, nội dung hội thoại hay dữ liệu cá nhân để phân tích bài toán này. Không thu nhiều hơn chỉ vì debug thuận tiện. Nếu ghi dữ liệu từ người thử thật, phải có thông báo/đồng ý và chính sách giữ dữ liệu phù hợp.

Snapshot trạng thái nội bộ có thể chứa thông tin không nên phát cho người chơi trong phiên thi. Tách đường lưu kỹ thuật khỏi giao diện trực tiếp.

### 11.4. Đếm đúng mẫu số

Các lượt bị hủy vì không giao tín hiệu không thể gộp vào “người chơi phản ứng chậm”. Lượt cửa sổ sai cấu hình không nên dùng để kết luận mức khó quá cao. Lượt nhập đúng nhưng UI đếm sai không phải lỗi nhận biết.

Có thể tách:

- Lượt hợp đồng được thực hiện đúng.
- Lượt hủy do trình bày.
- Lượt vi phạm cửa sổ đã hứa.
- Lượt có đầu vào hợp lệ.
- Lượt thiếu dữ liệu để kết luận.

Sau đó mới xem hành vi trong nhóm phù hợp. Báo cả số lượng và bối cảnh thay vì chỉ một phần trăm.

### 11.5. Không tối ưu một chỉ số đến mức phá trải nghiệm

Một AI có thể giảm tỷ lệ thua của người chơi bằng cách đứng yên vô cớ. Nó có thể giữ tỷ lệ thắng của mình bằng cách rút ngắn cửa sổ khi người chơi đang dẫn. Cả hai đều có thể phá cảm giác học được nếu không thuộc luật công bố.

Nếu dùng điều chỉnh độ khó động, cần chính sách rõ: thay biến gì, ở ranh giới nào, người chơi có quyền chọn hay tắt không, và có giữ các bất biến về tín hiệu/thời hạn không. Mẫu mã không triển khai điều chỉnh động.

Đừng suy ra “người chơi chán” chỉ từ một chuỗi thắng hoặc “cần giúp đỡ” chỉ từ một lần nghỉ. Các con số cần ngữ cảnh; không phải giấy phép thao túng trải nghiệm hoặc thay mục tiêu người chơi đã chọn.

## 12. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân cần kiểm tra | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Bảng báo A nhưng robot nhận B | Kế hoạch bị chọn lại sau input | Khóa lane trong action; test start/press sau thông báo không đổi lane |
| Nhãn xuất hiện khi đồng hồ gần hết | Bắt đầu đếm từ request, không xét pipeline | Định nghĩa ack và ghi riêng request/ack; kiểm tra cửa sổ từ mốc đúng |
| Nhận lại cùng thông báo làm kéo dài vô hạn | Ack không có giai đoạn hoặc ID | Chỉ pending nhận một ack của đúng token |
| Nút đúng biên đôi khi được, đôi khi không | Component tự chốt theo thứ tự cập nhật | Dùng một predicate thời hạn và một điểm chốt có thẩm quyền |
| Nút scene cũ cộng điểm scene mới | Không có danh tính phiên/hành động | Gắn scene/sequence, hủy callback và test stale token |
| Người chơi tắt âm thanh không biết phải làm gì | Dùng âm báo làm kênh duy nhất | Cung cấp nội dung tương đương bằng kênh phù hợp, thử cấu hình đó |
| Nhìn được nhãn nhưng không đọc được giỏ | Dùng màu hoặc icon lạ làm đáp án duy nhất | Thêm nhãn/hình dạng, dạy nghĩa và thử trên bố cục thật |
| Nút trong menu nhận nhầm giỏ | Không phân chia quyền nhập/focus | Chuẩn hóa action theo context; rearm sau đóng menu |
| Mức nhanh được nhận dù không đủ ngân sách | Bỏ margin hoặc dùng đơn vị khác | Kiểm tra W với các thành phần cùng tick và margin ít nhất 1 |
| Không hiện thông báo nhưng robot vẫn lấy điểm | Timeout bị xem như người chơi không bấm | Hủy pending không ghi điểm; giám sát tỷ lệ hủy |
| Snapshot đã cũ vẫn tạo quyết định mới | Không lưu tick quan sát | Kiểm tra tuổi theo luật; test đúng maxAge và quá một tick |
| Điểm tăng hai lần khi UI nhận sự kiện lại | UI có quyền ghi điểm hoặc không ràng buộc ID | Simulation chốt một lần; UI chỉ đọc kết quả có token |
| Hai NPC riêng lẻ đều “đủ thời gian” nhưng không thể xử lý cùng | Không xét tài nguyên thao tác chung | Giới hạn đồng thời hoặc giải lịch tổng; test phản ví dụ kết hợp |
| Tỷ lệ thắng đẹp nhưng nhiều lượt khó hiểu | Chỉ nhìn số tổng hợp | Xem từng trace, lý do từ chối và khả năng giải thích kết quả |
| Engine chậm làm mất cả lượt trong một frame | Catch-up simulation chạy hết cửa sổ trước khi vẽ | Theo dõi trình bày/hitch; có chính sách dừng mở hoặc hủy lượt |
| Replay lệch sau nâng cấp | Chỉ lưu seed, thiếu phiên bản luật/thuật toán | Khóa phiên bản và input/decision cần thiết; kiểm tra replay đúng phạm vi |

## 13. Bài thực hành

Mỗi bài là ca độc lập. Khi ghi số tick, dùng cùng định nghĩa cửa sổ loại trừ biên cuối. Không chuyển kết quả của một bài sang bài khác nếu đề không nói.

### Bài 1 — Mốc bắt đầu, biên cuối và timeout

Dùng profile tiêu chuẩn: window=18, ackTimeout=8, recovery=10, ngân sách 9.

Một lượt bắt đầu ở tick 10:

1. Nếu ack ở 13, thời hạn chốt và tick nhập cuối hợp lệ là bao nhiêu?
2. Nút đúng giỏ ở 30 và ở 31, xét trong hai bản chạy độc lập, cho kết quả gì?
3. Nếu ack ở 17, thời hạn mới là bao nhiêu?
4. Nếu ack ở 18, có mở cửa sổ không, lượt hủy lúc nào và sớm nhất khi nào controller rảnh trở lại?

Đầu ra: bảng bốn tình huống với mốc chốt/hủy, kết quả điểm và lý do. Không cho ack muộn giả mạo mốc 13.

### Bài 2 — Ngân sách theo cấu hình thao tác

Một cấu hình có các thành phần:

- notice=4 tick;
- decide=7 tick;
- execute=6 tick;
- queue=2 tick;
- margin=3 tick.

Hãy:

1. Tính required.
2. Phân loại cửa sổ 18, 22 và 24 tick theo validator.
3. Với shownAt=7 và cửa sổ nhỏ nhất hợp lệ, tính thời hạn và tick nhập dự kiến muộn nhất không tính margin.
4. Giải thích tại sao validator chấp nhận chưa chứng minh cấu hình phù hợp với mọi người.
5. Viết một test từ chối margin=0 bằng spec/profile, không chỉ thay một field sai không liên quan.

Đầu ra: ba dòng cấu hình, phép tính mốc thời gian và assertion có lý do.

### Bài 3 — Khóa ý định và giới hạn thông tin

Một GardenRound mới nhận start tại tick 0 với at=0, lanes=[C,A]. Không có thông tin nào khác về giỏ ẩn. Ack tại 3.

- Tick 4 gửi lại ack của cùng lượt.
- Tick 5 gửi start mới với chỉ giỏ B.
- Tick 6 người chơi bấm C.
- Tick 7 người chơi bấm A.
- Không có thêm input tới tick 21.

Hãy dự đoán giỏ đã chọn, mốc chốt, các lý do từ chối và điểm cuối. Viết test cho thấy đổi thứ tự đầu vào thành [A,C] không đổi lựa chọn của lượt đầu.

Nêu thêm một kiểm tra ngoài controller để đảm bảo snapshot không được sinh từ dữ liệu bị thiết kế cấm. Một hàm chỉ nhận object gọn chưa tự chứng minh bên tạo object tuân luật.

### Bài 4 — Tín hiệu không được giao và callback cũ

Controller mới bắt đầu tick 0 chỉ thấy giỏ B. Không có ack ở các tick 0–8. Tick 9, một callback cũ gửi ack cho token lượt đó. Sau đó không có yêu cầu mới.

1. Lượt hủy ở tick nào? Có bên nào được điểm không?
2. Callback tick 9 được xử lý thế nào?
3. Controller rảnh sớm nhất ở tick nào?
4. Tách rõ điều mà trace này chứng minh và điều chưa thể kết luận về renderer.
5. Thêm một test resetScene(2) sau một lượt đã được ack, rồi gửi token scene 1: điểm và state phải thế nào?

Đầu ra: trace ngắn và hai bất biến về không cộng điểm.

### Bài 5 — Hai cơ hội riêng lẻ nhưng không thể kết hợp

Đây là mô hình mới trên giấy, không có trong GardenRound:

- Một kênh thao tác duy nhất chỉ giữ được một nút tại một thời điểm.
- Thử thách A yêu cầu giữ A liên tục trong [0,4).
- Thử thách B yêu cầu giữ B liên tục trong [1,5).
- Hai tín hiệu đã rõ, không có độ trễ trình bày.
- Mỗi thử thách riêng lẻ đều có khoảng bốn tick và thao tác cần bốn tick.

Chứng minh không có lịch thỏa cả hai. Đề xuất chính sách scheduler không đổi thời hạn một hành động đã báo. Viết 6–10 dòng pseudocode có quyền sở hữu kênh, điều kiện mở lượt mới và cách thông báo sau khi lịch được chấp nhận.

Không giải bằng giả định người chơi bấm được hai nút loại trừ cùng lúc. Nếu chọn trì hoãn B, cho thời điểm bắt đầu mới và khoảng giữ mới cụ thể.

### Bài 6 — Đọc dữ liệu tổng hợp mà không che lỗi hợp đồng

Dữ liệu dưới là giả lập; preset hứa cửa sổ 18 tick. “Không nhập” nghĩa không ghi nhận command của lượt, không khẳng định người chơi không thử bấm.

| Lượt | Ack | Chốt/hủy | Input | Kết quả ghi lại |
| --- | --- | --- | --- | --- |
| A | 3 | Chốt 21 | Đúng ở 12 | Người chơi |
| B | 3 | Chốt 21 | Đúng ở 21 | Robot |
| C | 3 | Chốt 17 | Đúng ở 16 | Người chơi |
| D | Không có | Hủy 8 | Không nhập | Không điểm |
| E | 5 | Chốt 23 | Không nhập | Robot |

Hãy:

1. Chỉ ra lượt vi phạm cửa sổ và lượt không giao tín hiệu.
2. Tính tỷ lệ thắng trên các lượt đã chốt được ghi lại, nếu đếm mù mọi hàng.
3. Tính tỷ lệ thắng chỉ trên các lượt có cửa sổ đúng và đã chốt.
4. Nêu những kết luận chưa thể rút ra từ hai tỷ lệ.
5. Đề xuất hai thay đổi instrument để phân biệt không nhận ra tín hiệu với input bị adapter giữ lại, nhưng không thu âm phòng hay ghi phím ngoài game.

Đầu ra: phép tính mẫu số, hai nhãn lỗi và một kế hoạch điều tra ngắn.

## 14. Đáp án gợi ý cho Bài thực hành

<details>
<summary>Mở đáp án và lý do</summary>

### Bài 1

- Start 10, ack 13: resolveAt=13+18=31; nhận tick 13–30; tick cuối hợp lệ là 30.
- Input 30 đúng giỏ/token giữ giỏ, tới 31 người chơi được một điểm.
- Input 31 bị too_late; cùng tick robot được một điểm vì chưa có input hợp lệ khác.
- Ack 17 vẫn trước 10+8=18, nên hợp lệ; resolveAt=35.
- Ack 18 chạm biên ackBefore, bị ack_timeout. Lượt pending hủy ngay ở 18, không điểm. readyAt=18+10=28, nên ở đầu tick 28 có thể về idle và nhận start mới.

Hai bản chạy input 30 và 31 không được gộp: nếu đã giữ ở 30, điểm cuối vẫn thuộc người chơi; một nút muộn thêm không đảo kết quả đã giữ.

### Bài 2

required=4+7+6+2+3=22.

- W=18: từ chối vì nhỏ hơn required.
- W=22: hợp lệ về cấu hình.
- W=24: hợp lệ về cấu hình.

Với shownAt=7, cửa sổ tối thiểu 22 có resolveAt=29. Thời gian xử lý không tính margin là 4+7+6+2=19; input dự kiến muộn nhất ở tick 26. Nó còn cách biên cuối ba tick. Đây là hệ quả số học của giả định, không phải số đo người chơi.

Test nên dùng bản spec không chứa field derived required, giữ các field khác hợp lệ và chỉ đặt budget.margin=0. Hàm profile phải ném lỗi về dự phòng. Nếu vô tình truyền thêm field lạ, test có thể xanh vì sai nguyên nhân.

### Bài 3

Danh sách được sắp thành [A,C]; seq ban đầu 0 nên chọn A. Ack 3 đặt resolveAt=21. Ack lặp tick 4 bị not_pending, không đổi 21. Start tick 5 bị busy, không đổi A. Bấm C tick 6 bị wrong_lane. Bấm A tick 7 được reserved. Đến 21, điểm là player=1, npc=0.

So sánh hai controller mới chỉ khác thứ tự lanes. request của lượt đầu phải giống nhau. Bên tạo snapshot còn cần test kiểu “đổi nội dung giỏ bị che nhưng giữ bằng chứng được phép như cũ thì lựa chọn không đổi”, đồng thời kiểm tra đường lấy dữ liệu. Controller không đọc được nguồn gốc thật của object.

### Bài 4

Start 0 tạo ackBefore=8. Không có ack hợp lệ trước 8, nên hủy ở 8 và đặt readyAt=18. Điểm cả hai bằng 0.

Tick 9 không còn action nên ack cũ bị stale_token. Nó không mở lại cửa sổ. Ở tick 18 controller có thể về idle.

Trace chỉ chứng minh nhánh không có xác nhận đã hủy theo luật; nó không chứng minh renderer thực đã hỏng hay người chơi chưa hề thấy nhãn. Có thể adapter quên gửi ack.

Nếu reset scene 2 sau khi đã ack, action cũ phải bị xóa, điểm scene mới bằng 0. Gửi ack/press token scene 1 ở tick kế tiếp không được tạo điểm. Tick vẫn liên tiếp, không đặt về 0 chỉ vì reset scene.

### Bài 5

Hai khoảng giữ chồng trong [1,4), dài ba tick. Vì một kênh chỉ giữ A hoặc B, không thể thỏa cả hai. So sánh riêng cửa sổ với thời gian thao tác bỏ sót ràng buộc tài nguyên chung.

Chính sách đơn giản:

1. Giữ một owner cho kênh thao tác.
2. Khi có đề xuất thử thách mới, chưa phát tín hiệu ngay.
3. Nếu owner còn hiệu lực, giữ đề xuất ngoài active hoặc từ chối mở.
4. Chỉ cấp owner khi lịch không chồng yêu cầu đã cam kết.
5. Khi cấp, xác định start/deadline và ID mới.
6. Sau đó phát tín hiệu đúng lịch đã cấp.
7. Kết thúc/hủy mới giải phóng owner.
8. Không rút deadline của owner cũ để nhường chỗ.

Một cách biểu diễn pseudocode của chính sách trên; `reserve_nonoverlap` chỉ trả về một lịch đã kiểm tra không chồng lịch cam kết:

```text
owner := NONE
on request(p, now):
    if owner != NONE: queue_unannounced(p); return WAIT
    plan := reserve_nonoverlap(p, now)
    if plan == NONE: return WAIT
    owner := plan.id
    publish_intent(plan.id, plan.start, plan.end)
on complete_or_cancel(id):
    if owner == id: release(id); owner := NONE
    assert_existing_deadlines_unchanged()
```

Khi nhận sự kiện hoàn tất, scheduler mới thử lại yêu cầu đang chờ; không coi `WAIT` là một tín hiệu hành động đã được công bố.

Có thể giữ A trong [0,4), dời B sang [4,8), kèm tín hiệu và cửa sổ mới được quyết định trước khi B trở thành lời hứa có hiệu lực. Nếu trò chơi muốn báo B sớm dưới dạng “xếp hàng”, phải phân biệt với “đang diễn ra”.

### Bài 6

C có cửa sổ 17−3=14, không phải 18: lỗi hợp đồng dù người chơi vẫn thắng. D là lượt không có ack, được hủy không điểm.

Đếm mọi lượt đã chốt A,B,C,E: người chơi thắng A,C nên 2/4=50%. Chỉ giữ lượt đúng cửa sổ A,B,E: thắng A nên 1/3, khoảng 33.3%. D không phải lượt thua và không nằm mẫu số đó.

Không tỷ lệ nào chứng minh AI phù hợp hay người chơi có năng lực ra sao. Chỉ có năm hàng giả lập, không có đo nhận biết, không có thông tin cấu hình tiếp cận, input pipeline và bối cảnh học luật. 1/3 là thống kê mô tả đúng nhóm đã định nghĩa, không là ước lượng ổn định cho cả game.

Có thể bổ sung: event adapter đã nhận action chuẩn hóa kèm token/tick; mốc/ trạng thái kênh trình bày đã giao theo hợp đồng. Kết hợp xem lại lượt tự nguyện để biết người thử hiểu gì. Không thu dữ liệu ngoài game. Chỉ thêm timestamp cũng chưa tự đọc được ý định hoặc nhận thức của con người.

</details>

## 15. Câu hỏi tự kiểm tra

1. Tại sao AI dùng cùng luật ghi điểm với người chơi vẫn có thể tạo trải nghiệm thiếu công bằng?
2. Tại sao không được đổi giỏ sau tín hiệu dựa trên nút người chơi vừa bấm?
3. Sự khác nhau giữa request, ack và nhận ra tín hiệu là gì?
4. Với khoảng loại trừ biên cuối, margin=0 gây rủi ro logic nào?
5. Vì sao “người chơi có thể đoán trước” không chứng minh cửa sổ phản hồi là đủ?
6. Khi hết thời gian chờ ack, tại sao không ghi một điểm cho robot?
7. Những lợi ích nào của log debug không nên biến thành thông tin HUD trực tiếp?
8. Vì sao các test số học qua hết vẫn chưa xác nhận khả năng tiếp cận?

<details>
<summary>Mở đáp án Câu hỏi tự kiểm tra và lý do</summary>

1. Cùng luật cộng điểm không giải quyết chênh lệch thông tin, thời hạn hay việc NPC thực thi không có độ trễ của người.
2. Ý định đã báo ràng buộc đáp án. Đổi ngầm khiến hành động đúng bị vô hiệu bằng thông tin phát sinh sau lựa chọn.
3. Request là yêu cầu, ack là xác nhận của adapter theo hợp đồng, còn nhận ra là quá trình của người chơi chưa được mã đo.
4. Thời gian xử lý có thể chạm đúng deadline bị loại trừ dù phép kiểm tra lớn hơn hoặc bằng vẫn xanh.
5. Đoán trước thuộc loại kỹ năng khác với thấy rồi đáp lại.
6. Thiếu xác nhận là thất bại giao tín hiệu, không đủ bằng chứng người chơi bỏ lỡ một cơ hội hợp lệ.
7. Điểm tiện ích, nhánh nội bộ, tuổi ký ức giúp sửa lỗi; HUD nên ưu tiên ý định/trạng thái cần cho quyết định.
8. Test không vẽ, không phát âm thanh, không đo thiết bị hoặc thử với người; không chứng minh nội dung được nhận biết trong thực tế.

</details>

## 16. Checklist nghiệm thu

- [ ] Xác định rõ NPC được quan sát những field nào.
- [ ] Không đọc nút người chơi tương lai để đổi kế hoạch đã báo.
- [ ] Mỗi hành động có token không lẫn scene hoặc lượt.
- [ ] Nội dung ý định, thời hạn và kết quả chốt dùng cùng token.
- [ ] Mốc bắt đầu cửa sổ có nghĩa rõ và được ghi lại.
- [ ] Cửa sổ dùng một quy tắc biên nhất quán.
- [ ] Ngân sách có đơn vị và giả định; không gọi giả định là số đo.
- [ ] Nút cũ, callback cũ, ack lặp không kéo dài hoặc tạo lại lượt.
- [ ] Hủy vì tín hiệu chưa xác nhận không trở thành điểm cho robot.
- [ ] Pause, focus, remap và backlog có chính sách được thử riêng.
- [ ] Lượt đồng thời được đánh giá như bài toán kết hợp, không chỉ từng NPC riêng.
- [ ] Có phương án tín hiệu tương đương, không chỉ màu hoặc chỉ âm báo.
- [ ] Điểm chỉ được viết bởi đường chốt có thẩm quyền.
- [ ] Có thể xem lại một trace cụ thể và phân biệt lỗi nội dung, thời gian, input và luật.
- [ ] Báo cáo kiểm thử nêu rõ phần chưa chạy trên engine và chưa thử với người.

Đây là danh sách chuẩn bị cho ca học, không phải chứng nhận một sản phẩm đạt tiêu chuẩn tiếp cận hoặc đã cân bằng hoàn chỉnh.

## 17. Tài liệu tham khảo

Các nguồn dưới được kiểm tra khi soạn bài. Chúng hỗ trợ nguyên tắc hoặc API; bộ luật nhà kính, các con số tick, chương trình và bài tập là mô hình tự xây dựng. Chọn đúng phiên bản engine/tài liệu của dự án thay vì giả định đường dẫn stable luôn bất biến.

1. [Xbox Accessibility Guideline 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): hướng dẫn nhiều kênh cho thông tin quan trọng và tránh phụ thuộc màu. Trang hiện hành trên docs.xbox.com; bản Microsoft Learn cũ được lưu trữ.
2. [Xbox Accessibility Guideline 108 — Difficulty options](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-108-difficulty-options): preset, hỗ trợ theo cơ chế và cách mô tả lựa chọn tôn trọng người chơi. Không cung cấp các số cửa sổ của ca học.
3. [Xbox Accessibility Guideline 116 — Time limits](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-116-time-limits): phân biệt thời hạn UI không cốt lõi với thời gian thuộc cơ chế chơi; không suy diễn một ngưỡng phản hồi gameplay phổ quát.
4. [Godot — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): phân biệt nhịp cập nhật frame và vật lý. Mã Node.js không triển khai adapter Godot.
5. [Godot — RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html): seed/state và giới hạn phụ thuộc thuật toán triển khai khi cần tái lập chuỗi.
6. [W3C — WCAG 2.2, Use of Color](https://www.w3.org/TR/WCAG22/#use-of-color): tham khảo nguyên tắc không truyền ý nghĩa bằng màu đơn độc cho phần giao diện web. Việc tham khảo không đồng nghĩa bài hoặc game đã được đánh giá tuân thủ WCAG.

